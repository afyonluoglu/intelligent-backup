"""Gelişmiş Arama için sık kullanılan klasörler, maske geçmişi ve kayıtlı arama şablonları veritabanı Mixin'i."""

from datetime import datetime
import json
import os
import sqlite3
from ib_core.ib_src_mask_parser import MAX_RECENT_MASKS

MAX_FREQUENT_FOLDERS = 10
_MASK_HISTORY_TABLES = frozenset({"search_mask_history", "search_exclude_mask_history"})


class DatabaseSearchMixin:
    """BackupDatabase için Gelişmiş Arama klasör istatistikleri, maske geçmişi ve şablon işlemlerini sağlar."""

    @staticmethod
    def _init_search_schema(cursor):
        """Gelişmiş Arama için gerekli SQLite tablolarını ve indekslerini oluşturur."""
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_folder_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder_path TEXT UNIQUE NOT NULL,
                search_count INTEGER NOT NULL DEFAULT 1,
                last_used_at TEXT NOT NULL,
                is_pinned INTEGER NOT NULL DEFAULT 0
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_folder_rank ON search_folder_stats(is_pinned DESC, search_count DESC, last_used_at DESC)"
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_mask_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mask_text TEXT UNIQUE NOT NULL,
                use_count INTEGER NOT NULL DEFAULT 1,
                last_used_at TEXT NOT NULL
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_mask_recent ON search_mask_history(last_used_at DESC, id DESC)"
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_exclude_mask_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mask_text TEXT UNIQUE NOT NULL,
                use_count INTEGER NOT NULL DEFAULT 1,
                last_used_at TEXT NOT NULL
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_search_exclude_mask_recent ON search_exclude_mask_history(last_used_at DESC, id DESC)"
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS search_presets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                preset_name TEXT UNIQUE NOT NULL,
                config_json TEXT NOT NULL,
                is_builtin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

    @staticmethod
    def _normalize_search_folder(folder_path):
        """Arama klasörü yolunu tutarlı depolama için normalize eder; geçersiz/MTP yolları eler."""
        raw = str(folder_path or "").strip()
        if not raw or raw.startswith("::"):
            return ""
        norm = os.path.normpath(raw)
        if len(norm) == 2 and norm[1] == ":":
            norm += os.sep
        return norm

    def record_search_folder_usage(self, folder_path):
        """Arama başlatıldığında yerel/USB klasörün kullanım sayısını artırır ve son kullanım tarihini günceller."""
        norm = self._normalize_search_folder(folder_path)
        if not norm:
            return False
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO search_folder_stats (folder_path, search_count, last_used_at, is_pinned)
                VALUES (?, 1, ?, 0)
                ON CONFLICT(folder_path) DO UPDATE SET
                    search_count = search_folder_stats.search_count + 1,
                    last_used_at = excluded.last_used_at
            """, (norm, now_str))
            conn.commit()
        return True

    def get_frequent_search_folders(self, limit=MAX_FREQUENT_FOLDERS):
        """Sabitlenmiş ve en sık arama yapılan klasörleri sıralı sözlük listesi olarak döndürür."""
        max_rows = max(1, int(limit or MAX_FREQUENT_FOLDERS))
        with self.get_connection() as conn:
            rows = conn.execute("""
                SELECT folder_path, search_count, last_used_at, is_pinned
                FROM search_folder_stats
                ORDER BY is_pinned DESC, search_count DESC, last_used_at DESC, id DESC
                LIMIT ?
            """, (max_rows,)).fetchall()
        return [dict(r) for r in rows]

    def toggle_pin_search_folder(self, folder_path):
        """Belirtilen klasörün sık kullanılanlar listesinde sabitlenme durumunu değiştirir; yeni durumu döndürür."""
        norm = self._normalize_search_folder(folder_path)
        if not norm:
            return False
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT is_pinned FROM search_folder_stats WHERE folder_path = ?",
                (norm,),
            ).fetchone()
            if row is None:
                conn.execute("""
                    INSERT INTO search_folder_stats (folder_path, search_count, last_used_at, is_pinned)
                    VALUES (?, 1, ?, 1)
                """, (norm, now_str))
                new_state = True
            else:
                new_val = 0 if int(row["is_pinned"] or 0) else 1
                conn.execute(
                    "UPDATE search_folder_stats SET is_pinned = ? WHERE folder_path = ?",
                    (new_val, norm),
                )
                new_state = bool(new_val)
            conn.commit()
        return new_state

    def remove_frequent_search_folder(self, folder_path):
        """Belirtilen klasörü sık aranan klasörler istatistiğinden siler."""
        norm = self._normalize_search_folder(folder_path)
        if not norm:
            return False
        with self.get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM search_folder_stats WHERE folder_path = ?",
                (norm,),
            )
            conn.commit()
            return cur.rowcount > 0

    def _run_with_search_schema_retry(self, conn, op):
        """Arama geçmişi sorgusunu çalıştırır; eski veritabanında eksik tablo varsa oluşturup tek sefer yineler."""
        try:
            return op()
        except sqlite3.OperationalError as exc:
            if "no such table" not in str(exc).lower():
                raise
            self._init_search_schema(conn.cursor())
            conn.commit()
            return op()

    def _record_mask_history_row(self, table_name, mask_text, max_items=MAX_RECENT_MASKS):
        """Belirtilen maske geçmişi tablosuna maske kullanımını ekler/günceller ve en fazla max_items kayıt tutar."""
        if table_name not in _MASK_HISTORY_TABLES:
            raise ValueError(f"Geçersiz maske geçmişi tablosu: {table_name}")
        clean = str(mask_text or "").strip()
        if not clean:
            return False
        cap = max(1, int(max_items or MAX_RECENT_MASKS))
        now_str = datetime.now().isoformat()
        with self.get_connection() as conn:
            def _do_write():
                conn.execute(
                    f"""
                    INSERT INTO {table_name} (mask_text, use_count, last_used_at)
                    VALUES (?, 1, ?)
                    ON CONFLICT(mask_text) DO UPDATE SET
                        use_count = {table_name}.use_count + 1,
                        last_used_at = excluded.last_used_at
                    """,
                    (clean, now_str),
                )
                conn.execute(
                    f"""
                    DELETE FROM {table_name}
                    WHERE id NOT IN (
                        SELECT id FROM {table_name}
                        ORDER BY last_used_at DESC, id DESC
                        LIMIT ?
                    )
                    """,
                    (cap,),
                )
                conn.commit()

            self._run_with_search_schema_retry(conn, _do_write)
        return True

    def _get_recent_mask_history_rows(self, table_name, limit=MAX_RECENT_MASKS):
        """Belirtilen maske geçmişi tablosundan son kullanılan maskeleri en yeniden eskiye sıralı döndürür."""
        if table_name not in _MASK_HISTORY_TABLES:
            raise ValueError(f"Geçersiz maske geçmişi tablosu: {table_name}")
        max_rows = max(1, int(limit or MAX_RECENT_MASKS))
        with self.get_connection() as conn:
            rows = self._run_with_search_schema_retry(
                conn,
                lambda: conn.execute(
                    f"""
                    SELECT mask_text FROM {table_name}
                    ORDER BY last_used_at DESC, id DESC
                    LIMIT ?
                    """,
                    (max_rows,),
                ).fetchall(),
            )
        return [r["mask_text"] for r in rows]

    def _delete_mask_history_row(self, table_name, mask_text):
        """Belirtilen maske geçmişi tablosundan verilen maske kaydını siler; kayıt silindiyse True döndürür."""
        if table_name not in _MASK_HISTORY_TABLES:
            raise ValueError(f"Geçersiz maske geçmişi tablosu: {table_name}")
        clean = str(mask_text or "").strip()
        if not clean:
            return False
        with self.get_connection() as conn:
            def _do_delete():
                """Maske kaydını tablodan kaldırıp işlemi onaylar."""
                cur = conn.execute(
                    f"DELETE FROM {table_name} WHERE mask_text = ?",
                    (clean,),
                )
                conn.commit()
                return cur.rowcount > 0

            return self._run_with_search_schema_retry(conn, _do_delete)

    def record_search_mask_usage(self, mask_text, max_items=MAX_RECENT_MASKS):
        """Kullanılan maskeyi geçmişe ekler veya günceller; en fazla max_items (15) kayıt tutar."""
        return self._record_mask_history_row("search_mask_history", mask_text, max_items=max_items)

    def get_recent_search_masks(self, limit=MAX_RECENT_MASKS):
        """Son kullanılan arama maskelerini en yeniden eskiye doğru liste olarak döndürür."""
        return self._get_recent_mask_history_rows("search_mask_history", limit=limit)

    def delete_search_mask(self, mask_text):
        """Verilen arama maskesini geçmiş tablosundan siler."""
        return self._delete_mask_history_row("search_mask_history", mask_text)

    def record_search_exclude_mask_usage(self, mask_text, max_items=MAX_RECENT_MASKS):
        """Kullanılan hariç tutma maskesini geçmişe ekler veya günceller; en fazla max_items (15) kayıt tutar."""
        return self._record_mask_history_row("search_exclude_mask_history", mask_text, max_items=max_items)

    def get_recent_search_exclude_masks(self, limit=MAX_RECENT_MASKS):
        """Son kullanılan hariç tutma maskelerini en yeniden eskiye doğru liste olarak döndürür."""
        return self._get_recent_mask_history_rows("search_exclude_mask_history", limit=limit)

    def delete_search_exclude_mask(self, mask_text):
        """Verilen hariç tutma maskesini geçmiş tablosundan siler."""
        return self._delete_mask_history_row("search_exclude_mask_history", mask_text)

    def get_search_presets(self):
        """Kayıtlı Gelişmiş Arama şablonlarını listeler."""
        with self.get_connection() as conn:
            rows = conn.execute("""
                SELECT id, preset_name, config_json, is_builtin, created_at, updated_at
                FROM search_presets
                ORDER BY is_builtin DESC, preset_name COLLATE NOCASE ASC
            """).fetchall()
        presets = []
        for row in rows:
            item = dict(row)
            try:
                item["config"] = json.loads(item.get("config_json") or "{}")
            except (TypeError, ValueError):
                item["config"] = {}
            presets.append(item)
        return presets

    def save_search_preset(self, preset_name, config_dict, is_builtin=False):
        """Verilen isimle bir Gelişmiş Arama şablonunu kaydeder veya günceller."""
        clean_name = str(preset_name or "").strip()
        if not clean_name:
            raise ValueError("Şablon adı boş bırakılamaz.")
        now_str = datetime.now().isoformat(timespec="seconds")
        cfg_json = json.dumps(config_dict or {}, ensure_ascii=False)
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO search_presets (preset_name, config_json, is_builtin, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(preset_name) DO UPDATE SET
                    config_json = excluded.config_json,
                    updated_at = excluded.updated_at
            """, (clean_name, cfg_json, 1 if is_builtin else 0, now_str, now_str))
            conn.commit()
        return True

    def delete_search_preset(self, preset_name):
        """Yerleşik olmayan kullanıcı arama şablonunu siler."""
        clean_name = str(preset_name or "").strip()
        if not clean_name:
            return False
        with self.get_connection() as conn:
            cur = conn.execute(
                "DELETE FROM search_presets WHERE preset_name = ? AND is_builtin = 0",
                (clean_name,),
            )
            conn.commit()
            return cur.rowcount > 0
