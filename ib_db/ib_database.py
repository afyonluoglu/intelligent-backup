import os
import json
import sqlite3
from datetime import datetime
from ib_db.ib_db_profiles import DatabaseProfilesMixin
from ib_db.ib_db_menu_modes import DatabaseMenuModesMixin
from ib_db.ib_db_usb import DatabaseUsbMixin
from ib_db.ib_src_db import DatabaseSearchMixin
from ib_core.ib_logger import get_app_data_dir
from ib_core.ib_safety_utils import ensure_sqlite_db_healthy, safe_normpath


class _ClosingConnection(sqlite3.Connection):
    """Bağlam yöneticisi (with) çıkışında işlemi tamamlayıp SQLite bağlantısını otomatik kapatan bağlantı alt sınıfı."""

    def __exit__(self, exc_type, exc_val, exc_tb):
        """İşlemi commit/rollback ettikten sonra dosya tanıtıcısını serbest bırakmak için bağlantıyı kapatır."""
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


class BackupDatabase(DatabaseProfilesMixin, DatabaseMenuModesMixin, DatabaseUsbMixin, DatabaseSearchMixin):
    """Yedekleme profillerini, kuralları, kayıtlı USB kimliklerini ve kopyalama geçmişini SQLite veritabanında yöneten sınıf."""

    SCHEMA_VERSION = 10

    def __init__(self, db_path=None):
        """Veritabanı bağlantısını başlatır ve tabloları oluşturur."""
        if db_path is None:
            base_dir = get_app_data_dir()
            os.makedirs(base_dir, exist_ok=True)
            db_path = os.path.join(base_dir, "ib_backup_data.db")
        self.db_path = db_path
        self.init_database()

    def get_connection(self):
        """SQLite veritabanı bağlantısı döndürür."""
        conn = sqlite3.connect(self.db_path, timeout=30.0, factory=_ClosingConnection)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def backup_database_file(self, suffix=".bak"):
        """Mevcut SQLite veritabanının WAL-uyumlu tutarlı bir yedeğini oluşturur ve yedek yolunu döndürür."""
        if not self.db_path or self.db_path == ":memory:" or not os.path.isfile(self.db_path):
            return None
        if os.path.getsize(self.db_path) <= 0:
            return None
        bak_path = f"{self.db_path}{suffix}"
        with self.get_connection() as src_conn:
            with sqlite3.connect(bak_path, timeout=30.0, factory=_ClosingConnection) as dst_conn:
                src_conn.backup(dst_conn)
        return bak_path

    def optimize_database(self):
        """SQLite sorgu planlayıcı istatistiklerini PRAGMA optimize ile günceller."""
        with self.get_connection() as conn:
            conn.execute("PRAGMA optimize")

    @staticmethod
    def _ensure_columns(cursor, table_name, migrations):
        """Belirtilen tabloda eksik olan sütunları tek seferde ALTER TABLE ile ekler."""
        existing_cols = {
            row["name"] for row in cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        for col_name, col_def in migrations:
            if col_name not in existing_cols:
                cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}")

    def init_database(self):
        """Raporlama, profil, kural ve geçmiş tablolarını oluşturur; tek-seferlik şema migrasyonu ve kurtarma yapar."""
        if self.db_path and self.db_path != ":memory:" and os.path.isfile(self.db_path) and os.path.getsize(self.db_path) > 0:
            ensure_sqlite_db_healthy(self.db_path)
            if os.path.isfile(self.db_path) and os.path.getsize(self.db_path) > 0:
                with self.get_connection() as check_conn:
                    cur_ver = int(check_conn.execute("PRAGMA user_version").fetchone()[0] or 0)
                if cur_ver == self.SCHEMA_VERSION:
                    return
                if cur_ver < self.SCHEMA_VERSION:
                    self.backup_database_file(suffix=f".v{cur_ver}.bak")

        with self.get_connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS app_settings (
                    setting_key TEXT PRIMARY KEY,
                    setting_value TEXT,
                    updated_at TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS recent_destinations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    target_path TEXT UNIQUE NOT NULL,
                    last_used_at TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backup_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_name TEXT UNIQUE NOT NULL,
                    device_name TEXT DEFAULT '',
                    device_type TEXT DEFAULT 'MTP',
                    device_usb_key TEXT DEFAULT '',
                    options_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            self._ensure_columns(cursor, "backup_profiles", [
                ("device_name", "TEXT DEFAULT ''"),
                ("device_type", "TEXT DEFAULT 'MTP'"),
                ("device_usb_key", "TEXT DEFAULT ''"),
                ("options_json", "TEXT DEFAULT '{}'"),
            ])

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS profile_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL,
                    rule_name TEXT DEFAULT '',
                    source_path_json TEXT NOT NULL,
                    source_display TEXT NOT NULL,
                    target_dir TEXT NOT NULL,
                    include_mask TEXT DEFAULT '*.*',
                    exclude_mask TEXT DEFAULT '',
                    include_subfolders INTEGER DEFAULT 1,
                    is_active INTEGER DEFAULT 1,
                    sort_order INTEGER DEFAULT 0,
                    source_usb_bindings_json TEXT DEFAULT '[]',
                    target_usb_bindings_json TEXT DEFAULT '[]',
                    source_rel_path TEXT DEFAULT '',
                    target_rel_path TEXT DEFAULT '',
                    multi_usb_mode TEXT DEFAULT 'ask',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (profile_id) REFERENCES backup_profiles(id) ON DELETE CASCADE
                )
            """)

            self._ensure_columns(cursor, "profile_rules", [
                ("rule_name", "TEXT DEFAULT ''"),
                ("include_subfolders", "INTEGER DEFAULT 1"),
                ("is_active", "INTEGER DEFAULT 1"),
                ("source_usb_bindings_json", "TEXT DEFAULT '[]'"),
                ("target_usb_bindings_json", "TEXT DEFAULT '[]'"),
                ("source_rel_path", "TEXT DEFAULT ''"),
                ("target_rel_path", "TEXT DEFAULT ''"),
                ("multi_usb_mode", "TEXT DEFAULT 'ask'"),
            ])
            self._backfill_missing_rule_names(cursor)
            self._init_usb_schema(cursor)
            self._init_search_schema(cursor)
            self._init_menu_modes_schema(cursor)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backup_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_type TEXT NOT NULL,
                    profile_name TEXT,
                    device_name TEXT,
                    device_type TEXT DEFAULT 'MTP',
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL,
                    new_files_count INTEGER DEFAULT 0,
                    updated_files_count INTEGER DEFAULT 0,
                    skipped_files_count INTEGER DEFAULT 0,
                    excluded_files_count INTEGER DEFAULT 0,
                    copied_files_count INTEGER DEFAULT 0,
                    failed_files_count INTEGER DEFAULT 0,
                    new_files_bytes INTEGER DEFAULT 0,
                    updated_files_bytes INTEGER DEFAULT 0,
                    skipped_files_bytes INTEGER DEFAULT 0,
                    total_planned_bytes INTEGER DEFAULT 0,
                    total_copied_bytes INTEGER DEFAULT 0,
                    analysis_duration_ms INTEGER DEFAULT 0,
                    paused_duration_sec REAL DEFAULT 0,
                    notes_md TEXT DEFAULT '',
                    target_usb_info_json TEXT DEFAULT '[]'
                )
            """)

            self._ensure_columns(cursor, "backup_sessions", [
                ("device_type", "TEXT DEFAULT 'MTP'"),
                ("new_files_bytes", "INTEGER DEFAULT 0"),
                ("updated_files_bytes", "INTEGER DEFAULT 0"),
                ("skipped_files_bytes", "INTEGER DEFAULT 0"),
                ("analysis_duration_ms", "INTEGER DEFAULT 0"),
                ("paused_duration_sec", "REAL DEFAULT 0"),
                ("notes_md", "TEXT DEFAULT ''"),
                ("target_usb_info_json", "TEXT DEFAULT '[]'"),
            ])

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backup_file_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,
                    file_name TEXT NOT NULL,
                    file_ext TEXT DEFAULT '',
                    file_category TEXT DEFAULT '',
                    relative_path TEXT,
                    source_folder TEXT,
                    source_type TEXT DEFAULT 'MTP',
                    target_folder TEXT NOT NULL,
                    rule_target_dir TEXT DEFAULT '',
                    file_size_bytes INTEGER DEFAULT 0,
                    previous_size_bytes INTEGER DEFAULT 0,
                    source_modified_at TEXT DEFAULT '',
                    copy_duration_ms INTEGER DEFAULT 0,
                    action_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    copied_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES backup_sessions(id) ON DELETE CASCADE
                )
            """)

            self._ensure_columns(cursor, "backup_file_logs", [
                ("file_ext", "TEXT DEFAULT ''"),
                ("file_category", "TEXT DEFAULT ''"),
                ("source_type", "TEXT DEFAULT 'MTP'"),
                ("previous_size_bytes", "INTEGER DEFAULT 0"),
                ("source_modified_at", "TEXT DEFAULT ''"),
                ("copy_duration_ms", "INTEGER DEFAULT 0"),
                ("rule_target_dir", "TEXT DEFAULT ''"),
            ])

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL DEFAULT 0,
                    profile_name TEXT DEFAULT '',
                    rule_target_dir TEXT NOT NULL,
                    target_folder TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    file_ext TEXT DEFAULT '',
                    version_file_path TEXT NOT NULL,
                    file_size_bytes INTEGER DEFAULT 0,
                    file_modified_at TEXT DEFAULT '',
                    backup_session_at TEXT NOT NULL,
                    archive_reason TEXT DEFAULT 'UPDATED',
                    is_deleted INTEGER DEFAULT 0,
                    deleted_at TEXT DEFAULT ''
                )
            """)
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_file_versions_prof_rel ON file_versions(profile_name, relative_path)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_file_versions_date ON file_versions(backup_session_at)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_file_versions_session_del ON file_versions(session_id, is_deleted)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_backup_file_logs_session ON backup_file_logs(session_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_backup_file_logs_status_size ON backup_file_logs(status, file_size_bytes DESC)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_profile_rules_profile_sort ON profile_rules(profile_id, sort_order, id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_backup_sessions_profile_start ON backup_sessions(profile_name COLLATE NOCASE, started_at DESC)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_backup_sessions_device_type ON backup_sessions(device_type)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_backup_sessions_prof_lower ON backup_sessions(lower(COALESCE(profile_name, '')), started_at DESC)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_file_versions_del_prof_date ON file_versions(is_deleted, lower(COALESCE(profile_name, '')), backup_session_at DESC)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_file_versions_prof_rel_lower ON file_versions(lower(COALESCE(profile_name, '')), lower(replace(relative_path, '/', '\\')))"
            )
            cursor.execute(f"PRAGMA user_version = {int(self.SCHEMA_VERSION)}")
            cursor.execute("PRAGMA optimize")
            conn.commit()

    def get_setting(self, key, default_value=""):
        """Veritabanından belirtilen anahtara ait ayar değerini okur."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT setting_value FROM app_settings WHERE setting_key = ?",
                (key,)
            ).fetchone()
            return row["setting_value"] if row else default_value

    def set_setting(self, key, value):
        """Veritabanına belirtilen anahtar-değer ayarını kaydeder."""
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO app_settings (setting_key, setting_value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET
                    setting_value = excluded.setting_value,
                    updated_at = excluded.updated_at
            """, (key, str(value), now_str))
            conn.commit()

    def get_json_setting(self, key, expected_type, default_factory):
        """Veritabanındaki JSON ayarını doğrulanmış tipte okur; bozuk/eksikse varsayılan değer döndürür."""
        raw = self.get_setting(key, "")
        if not raw:
            return default_factory()
        try:
            data = json.loads(raw)
            return data if isinstance(data, expected_type) else default_factory()
        except (TypeError, ValueError):
            return default_factory()

    def set_json_setting(self, key, value, expected_type, default_factory):
        """Verilen Python nesnesini doğrulayıp veritabanına JSON formatında kaydeder."""
        clean = value if isinstance(value, expected_type) else default_factory()
        self.set_setting(key, json.dumps(clean, ensure_ascii=False))

    def get_bookmarks(self):
        """Veritabanında kayıtlı hızlı yer imleri listesini JSON olarak okur."""
        return self.get_json_setting("main_bookmarks", list, list)

    def save_bookmarks(self, bookmarks):
        """Hızlı yer imleri listesini veritabanına JSON formatında kaydeder."""
        self.set_json_setting("main_bookmarks", bookmarks, list, list)

    def get_explorer_tabs(self):
        """Veritabanında kayıtlı gezinti sekmelerini ve aktif sekme indeksini okur."""
        return self.get_json_setting("explorer_tabs", dict, dict)

    def save_explorer_tabs(self, tabs_state):
        """Gezinti sekmelerini ve aktif sekme indeksini veritabanına JSON formatında kaydeder."""
        self.set_json_setting("explorer_tabs", tabs_state, dict, dict)

    def add_recent_destination(self, target_path, max_items=10):
        """Son kullanılan hedef dizini kaydeder ve geçmiş sınırını korur."""
        if not target_path:
            return
        norm_path = os.path.normpath(target_path.strip())
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO recent_destinations (target_path, last_used_at)
                VALUES (?, ?)
                ON CONFLICT(target_path) DO UPDATE SET
                    last_used_at = excluded.last_used_at
            """, (norm_path, now_str))

            conn.execute("""
                DELETE FROM recent_destinations
                WHERE id NOT IN (
                    SELECT id FROM recent_destinations
                    ORDER BY last_used_at DESC
                    LIMIT ?
                )
            """, (max_items,))
            conn.commit()
        self.set_setting("last_target_dir", norm_path)

    def get_recent_destinations(self):
        """Son kullanılan hedef dizinleri en yeniden eskiye doğru döndürür."""
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT target_path FROM recent_destinations ORDER BY last_used_at DESC"
            ).fetchall()
            return [r["target_path"] for r in rows]

    @staticmethod
    def _parse_rule_row(r):
        """Veritabanından okunan bir profile_rules satırını standart kural sözlüğüne dönüştürür."""
        keys = set(r.keys())
        try:
            src_parts = json.loads(r["source_path_json"])
        except Exception:
            src_parts = [p for p in r["source_display"].split("\\") if p]
        inc_sub = bool(r["include_subfolders"]) if r["include_subfolders"] is not None else True
        is_act = bool(r["is_active"]) if r["is_active"] is not None else True
        r_name = (r["rule_name"] or "").strip() if "rule_name" in keys else ""
        if not r_name:
            r_name = BackupDatabase.derive_default_rule_name(src_parts, r["source_display"])
        try:
            src_usb = json.loads(r["source_usb_bindings_json"] or "[]") if "source_usb_bindings_json" in keys else []
            src_usb = src_usb if isinstance(src_usb, list) else []
        except Exception:
            src_usb = []
        try:
            tgt_usb = json.loads(r["target_usb_bindings_json"] or "[]") if "target_usb_bindings_json" in keys else []
            tgt_usb = tgt_usb if isinstance(tgt_usb, list) else []
        except Exception:
            tgt_usb = []
        multi_mode = ((r["multi_usb_mode"] or "ask").strip().lower() if "multi_usb_mode" in keys else "ask") or "ask"
        return {
            "id": r["id"],
            "rule_name": r_name,
            "source_path": src_parts,
            "source_display": r["source_display"],
            "target_dir": r["target_dir"],
            "include_mask": r["include_mask"] or "*.*",
            "exclude_mask": r["exclude_mask"] or "",
            "include_subfolders": inc_sub,
            "is_active": is_act,
            "source_usb_bindings": src_usb,
            "target_usb_bindings": tgt_usb,
            "source_rel_path": (r["source_rel_path"] or "") if "source_rel_path" in keys else "",
            "target_rel_path": (r["target_rel_path"] or "") if "target_rel_path" in keys else "",
            "multi_usb_mode": multi_mode,
        }

    @staticmethod
    def _build_profile_dict(p_row, rules):
        """Veritabanından okunan backup_profiles satırını ve kurallarını standart profil sözlüğüne dönüştürür."""
        p_keys = set(p_row.keys())
        try:
            options = json.loads(p_row["options_json"] or "{}")
            if not isinstance(options, dict):
                options = {}
        except Exception:
            options = {}
        return {
            "id": p_row["id"],
            "name": p_row["profile_name"],
            "device_name": p_row["device_name"] or "",
            "device_type": p_row["device_type"] or "MTP",
            "device_usb_key": (p_row["device_usb_key"] or "") if "device_usb_key" in p_keys else "",
            "options": options,
            "created_at": p_row["created_at"],
            "updated_at": p_row["updated_at"],
            "rules": rules,
        }

    def get_all_profiles(self):
        """Tüm yedekleme profillerini cihaz bilgileri ve kurallarıyla birlikte tek toplu sorguda döndürür."""
        with self.get_connection() as conn:
            prof_rows = conn.execute(
                """SELECT id, profile_name, device_name, device_type, device_usb_key, options_json, created_at, updated_at
                   FROM backup_profiles
                   ORDER BY profile_name COLLATE NOCASE"""
            ).fetchall()
            rule_rows = conn.execute(
                """SELECT id, profile_id, rule_name, source_path_json, source_display, target_dir,
                          include_mask, exclude_mask, include_subfolders, is_active, sort_order,
                          source_usb_bindings_json, target_usb_bindings_json,
                          source_rel_path, target_rel_path, multi_usb_mode
                   FROM profile_rules
                   ORDER BY profile_id ASC, sort_order ASC, id ASC"""
            ).fetchall()

        rules_by_prof = {}
        for r in rule_rows:
            rules_by_prof.setdefault(r["profile_id"], []).append(self._parse_rule_row(r))

        return [
            self._build_profile_dict(p_row, rules_by_prof.get(p_row["id"], []))
            for p_row in prof_rows
        ]

    def get_profile_by_name(self, profile_name):
        """Profil adına göre yalnızca ilgili profilin detaylarını ve kurallarını doğrudan SQL ile döndürür."""
        pname = (profile_name or "").strip()
        if not pname:
            return None
        with self.get_connection() as conn:
            p_row = conn.execute(
                """SELECT id, profile_name, device_name, device_type, device_usb_key, options_json, created_at, updated_at
                   FROM backup_profiles
                   WHERE lower(profile_name) = lower(?)""",
                (pname,)
            ).fetchone()
            if not p_row:
                return None
            rule_rows = conn.execute(
                """SELECT id, rule_name, source_path_json, source_display, target_dir,
                          include_mask, exclude_mask, include_subfolders, is_active, sort_order,
                          source_usb_bindings_json, target_usb_bindings_json,
                          source_rel_path, target_rel_path, multi_usb_mode
                   FROM profile_rules
                   WHERE profile_id = ?
                   ORDER BY sort_order ASC, id ASC""",
                (p_row["id"],)
            ).fetchall()
        return self._build_profile_dict(p_row, [self._parse_rule_row(r) for r in rule_rows])

    def start_backup_session(self, session_type, profile_name, device_name, summary_stats, device_type="MTP", target_usb_info=None):
        """Yeni bir yedekleme oturumu başlatır ve session_id döndürür."""
        now_str = datetime.now().isoformat(timespec="seconds")
        usb_json = json.dumps(target_usb_info or [], ensure_ascii=False)
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO backup_sessions (
                    session_type, profile_name, device_name, device_type, started_at, status,
                    new_files_count, updated_files_count, skipped_files_count,
                    excluded_files_count, new_files_bytes, updated_files_bytes,
                    skipped_files_bytes, total_planned_bytes, analysis_duration_ms,
                    target_usb_info_json
                ) VALUES (?, ?, ?, ?, ?, 'RUNNING', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session_type,
                profile_name or "",
                device_name or "",
                device_type or "MTP",
                now_str,
                summary_stats.get("new_count", 0),
                summary_stats.get("updated_count", 0),
                summary_stats.get("skipped_count", 0),
                summary_stats.get("excluded_count", 0),
                int(summary_stats.get("new_bytes", 0)),
                int(summary_stats.get("updated_bytes", 0)),
                int(summary_stats.get("skipped_bytes", 0)),
                int(summary_stats.get("total_copy_bytes", 0)),
                int(summary_stats.get("analysis_duration_ms", 0)),
                usb_json
            ))
            conn.commit()
            return cursor.lastrowid

    def log_copied_files_batch(self, session_id, log_entries):
        """Birden fazla kopyalanan veya hata alan dosya logunu tek SQLite işleminde toplu (batch) kaydeder."""
        if not session_id or not log_entries:
            return
        rows = []
        for file_info, status, error_message in log_entries:
            now_str = file_info.get("copied_at") or datetime.now().isoformat(timespec="seconds")
            file_name = file_info.get("name", "")
            file_ext = file_info.get("file_ext") or os.path.splitext(file_name)[1].lower()
            rule_tgt = file_info.get("rule_target_dir") or file_info.get("dest_folder", "")
            rows.append((
                session_id,
                file_name,
                file_ext,
                file_info.get("file_category", ""),
                file_info.get("rel_path", ""),
                file_info.get("source_display", ""),
                file_info.get("source_type", "MTP"),
                file_info.get("dest_folder", ""),
                rule_tgt,
                int(file_info.get("size_bytes", 0)),
                int(file_info.get("previous_size_bytes", 0)),
                file_info.get("source_modified_at", ""),
                int(file_info.get("copy_duration_ms", 0)),
                file_info.get("action", "NEW"),
                status,
                error_message or "",
                now_str,
            ))
        with self.get_connection() as conn:
            conn.executemany("""
                INSERT INTO backup_file_logs (
                    session_id, file_name, file_ext, file_category, relative_path,
                    source_folder, source_type, target_folder, rule_target_dir, file_size_bytes,
                    previous_size_bytes, source_modified_at, copy_duration_ms,
                    action_type, status, error_message, copied_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows)
            conn.commit()

    def log_copied_file(self, session_id, file_info, status="SUCCESS", error_message=""):
        """Kopyalanan (veya hata alan) tekil bir dosyayı tüm meta verileriyle veritabanına kaydeder."""
        self.log_copied_files_batch(session_id, [(file_info, status, error_message)])

    def log_file_versions_batch(self, version_records):
        """Birden fazla arşivlenen dosya sürümünü tek SQLite işleminde toplu (batch) kaydeder."""
        if not version_records:
            return
        rows = []
        for version_info in version_records:
            if not version_info:
                continue
            now_str = version_info.get("backup_session_at") or datetime.now().isoformat(timespec="seconds")
            file_name = version_info.get("file_name", "")
            file_ext = version_info.get("file_ext") or os.path.splitext(file_name)[1].lower()
            rows.append((
                int(version_info.get("session_id", 0) or 0),
                version_info.get("profile_name", "") or "",
                safe_normpath(version_info.get("rule_target_dir", "")),
                safe_normpath(version_info.get("target_folder", "")),
                (version_info.get("relative_path", "") or "").replace("/", "\\").lstrip("\\"),
                file_name,
                file_ext,
                safe_normpath(version_info.get("version_file_path", "")),
                int(version_info.get("file_size_bytes", 0) or 0),
                version_info.get("file_modified_at", "") or "",
                now_str,
                version_info.get("archive_reason", "UPDATED") or "UPDATED",
            ))
        if not rows:
            return
        with self.get_connection() as conn:
            conn.executemany("""
                INSERT INTO file_versions (
                    session_id, profile_name, rule_target_dir, target_folder,
                    relative_path, file_name, file_ext, version_file_path,
                    file_size_bytes, file_modified_at, backup_session_at,
                    archive_reason, is_deleted, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '')
            """, rows)
            conn.commit()

    def log_file_version(self, version_info):
        """Arşivlenen (_ib_versions klasörüne alınan) bir dosya sürümünü veritabanına kaydeder."""
        if not version_info:
            return None
        now_str = version_info.get("backup_session_at") or datetime.now().isoformat(timespec="seconds")
        file_name = version_info.get("file_name", "")
        file_ext = version_info.get("file_ext") or os.path.splitext(file_name)[1].lower()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO file_versions (
                    session_id, profile_name, rule_target_dir, target_folder,
                    relative_path, file_name, file_ext, version_file_path,
                    file_size_bytes, file_modified_at, backup_session_at,
                    archive_reason, is_deleted, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '')
            """, (
                int(version_info.get("session_id", 0) or 0),
                version_info.get("profile_name", "") or "",
                safe_normpath(version_info.get("rule_target_dir", "")),
                safe_normpath(version_info.get("target_folder", "")),
                (version_info.get("relative_path", "") or "").replace("/", "\\").lstrip("\\"),
                file_name,
                file_ext,
                safe_normpath(version_info.get("version_file_path", "")),
                int(version_info.get("file_size_bytes", 0) or 0),
                version_info.get("file_modified_at", "") or "",
                now_str,
                version_info.get("archive_reason", "UPDATED") or "UPDATED",
            ))
            conn.commit()
            return cursor.lastrowid

    def finish_backup_session(self, session_id, status, copied_count, failed_count, copied_bytes, paused_duration_sec=0.0):
        """Yedekleme oturumunu tamamlandı veya iptal edildi olarak günceller."""
        if not session_id:
            return
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            conn.execute("""
                UPDATE backup_sessions
                SET completed_at = ?,
                    status = ?,
                    copied_files_count = ?,
                    failed_files_count = ?,
                    total_copied_bytes = ?,
                    paused_duration_sec = ?
                WHERE id = ?
            """, (
                now_str,
                status,
                copied_count,
                failed_count,
                int(copied_bytes),
                float(paused_duration_sec or 0.0),
                session_id
            ))
            conn.commit()

    def get_session_notes(self, session_id):
        """Belirtilen yedekleme oturumuna ait Markdown açıklamasını veritabanından döndürür."""
        if not session_id:
            return ""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(notes_md, '') AS notes_md FROM backup_sessions WHERE id = ?",
                (int(session_id),),
            ).fetchone()
            return (row["notes_md"] or "") if row else ""

    def save_session_notes(self, session_id, notes_md):
        """Belirtilen yedekleme oturumuna ait Markdown açıklamasını veritabanına kaydeder."""
        if not session_id:
            return False
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE backup_sessions SET notes_md = ? WHERE id = ?",
                (str(notes_md or ""), int(session_id)),
            )
            conn.commit()
            return cur.rowcount > 0

