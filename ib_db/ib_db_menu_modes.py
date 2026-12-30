"""Kullanıcı tanımlı menü kullanım modlarının SQLite veritabanındaki CRUD işlemlerini yöneten Mixin."""

from datetime import datetime
import json
from typing import Any, Dict, Iterable, List, Optional

from ib_core.ib_menu_manager import (
    CUSTOM_MODE_PREFIX,
    MODE_ADVANCED,
    SETTING_ACTIVE_MENU_MODE,
    MenuManager,
)


def _validate_custom_mode_name(mode_name: str) -> str:
    """Özel kullanım modu adını temizler; boş veya ayrılmış sistem adıysa ValueError fırlatır."""
    clean = str(mode_name or "").strip()
    if not clean:
        raise ValueError("Kullanım modu adı boş olamaz.")
    if MenuManager.is_reserved_mode_name(clean):
        raise ValueError(f"'{clean}' sistem tarafından ayrılmış bir mod adıdır, kullanılamaz.")
    return clean


def _normalize_disabled_ids(disabled_item_ids: Optional[Iterable[str]]) -> List[str]:
    """Kapatılan menü öğesi kimliklerini tekrarsız ve sıralı liste olarak normalize eder."""
    cleaned = {str(i).strip() for i in (disabled_item_ids or ()) if str(i or "").strip()}
    return sorted(cleaned)


def _deserialize_menu_mode_row(row: Any) -> Dict[str, Any]:
    """SQLite menu_usage_modes satırını JSON alanları çözümlenmiş sözlüğe dönüştürür."""
    try:
        disabled_ids = json.loads(row["disabled_ids_json"] or "[]")
        if not isinstance(disabled_ids, list):
            disabled_ids = []
    except (TypeError, ValueError):
        disabled_ids = []

    try:
        appearance = json.loads(row["appearance_json"] or "{}")
        if not isinstance(appearance, dict):
            appearance = {}
    except (TypeError, ValueError):
        appearance = {}

    return {
        "id": int(row["id"]),
        "mode_name": str(row["mode_name"]),
        "description": str(row["description"] or ""),
        "policy_mode": str(row["policy_mode"] or "blacklist"),
        "customize_context_menus": bool(row["customize_context_menus"]),
        "disabled_item_ids": [str(x) for x in disabled_ids if str(x)],
        "disabled_ids_json": str(row["disabled_ids_json"] or "[]"),
        "appearance": appearance,
        "appearance_json": str(row["appearance_json"] or "{}"),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
    }


class DatabaseMenuModesMixin:
    """BackupDatabase için menu_usage_modes tablosunu ve sınırsız özel mod CRUD işlemlerini sağlar."""

    def _init_menu_modes_schema(self, cursor: Any) -> None:
        """menu_usage_modes tablosunu, eksik sütunlarını ve indeksini oluşturur."""
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS menu_usage_modes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mode_name TEXT UNIQUE NOT NULL,
                description TEXT DEFAULT '',
                policy_mode TEXT DEFAULT 'blacklist',
                customize_context_menus INTEGER DEFAULT 0,
                disabled_ids_json TEXT DEFAULT '[]',
                appearance_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self._ensure_columns(cursor, "menu_usage_modes", [
            ("description", "TEXT DEFAULT ''"),
            ("policy_mode", "TEXT DEFAULT 'blacklist'"),
            ("customize_context_menus", "INTEGER DEFAULT 0"),
            ("disabled_ids_json", "TEXT DEFAULT '[]'"),
            ("appearance_json", "TEXT DEFAULT '{}'"),
        ])
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_menu_usage_modes_name_lower ON menu_usage_modes(lower(mode_name))"
        )

    def _sync_active_mode_setting_on_rename(self, cursor: Any, old_name: str, new_name: str, now_str: str) -> None:
        """Aktif kullanım modu yeniden adlandırıldığında app_settings kaydını yeni ada atomik olarak taşır."""
        if not old_name or not new_name or old_name == new_name:
            return
        row = cursor.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = ?",
            (SETTING_ACTIVE_MENU_MODE,),
        ).fetchone()
        if not row:
            return
        cur_val = str(row["setting_value"] or "")
        if cur_val.lower() == f"{CUSTOM_MODE_PREFIX}{old_name}".lower():
            cursor.execute(
                """UPDATE app_settings
                   SET setting_value = ?, updated_at = ?
                   WHERE setting_key = ?""",
                (f"{CUSTOM_MODE_PREFIX}{new_name}", now_str, SETTING_ACTIVE_MENU_MODE),
            )

    def list_menu_modes(self) -> List[Dict[str, Any]]:
        """Veritabanındaki tüm kullanıcı tanımlı kullanım modlarını ada göre sıralı döndürür."""
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM menu_usage_modes ORDER BY lower(mode_name) ASC"
            ).fetchall()
            return [_deserialize_menu_mode_row(r) for r in rows]

    def get_menu_mode(self, mode_name: str) -> Optional[Dict[str, Any]]:
        """Belirtilen ada (büyük/küçük harf duyarsız) sahip kullanım modunu döndürür."""
        clean = str(mode_name or "").strip()
        if not clean:
            return None
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM menu_usage_modes WHERE lower(mode_name) = lower(?)",
                (clean,),
            ).fetchone()
            return _deserialize_menu_mode_row(row) if row else None

    def get_menu_mode_by_id(self, mode_id: int) -> Optional[Dict[str, Any]]:
        """Belirtilen birincil anahtar kimliğine (id) sahip kullanım modunu döndürür."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM menu_usage_modes WHERE id = ?",
                (int(mode_id),),
            ).fetchone()
            return _deserialize_menu_mode_row(row) if row else None

    def save_menu_mode(
        self,
        mode_name: str,
        disabled_item_ids: Optional[Iterable[str]] = (),
        *,
        description: str = "",
        policy_mode: str = "blacklist",
        customize_context_menus: bool = False,
        appearance: Optional[Dict[str, Any]] = None,
        mode_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Özel kullanım modunu oluşturur veya günceller (mode_id verilirse yerinde günceller/yeniden adlandırır)."""
        clean_name = _validate_custom_mode_name(mode_name)
        disabled_json = json.dumps(_normalize_disabled_ids(disabled_item_ids), ensure_ascii=False)
        appearance_json = json.dumps(appearance if isinstance(appearance, dict) else {}, ensure_ascii=False)
        clean_desc = str(description or "").strip()
        clean_policy = str(policy_mode or "blacklist").strip() or "blacklist"
        ctx_flag = 1 if customize_context_menus else 0
        now_str = datetime.now().isoformat(timespec="seconds")

        with self.get_connection() as conn:
            cursor = conn.cursor()
            if mode_id is not None:
                existing = cursor.execute(
                    "SELECT * FROM menu_usage_modes WHERE id = ?",
                    (int(mode_id),),
                ).fetchone()
                if not existing:
                    raise ValueError(f"Güncellenecek kullanım modu bulunamadı (id={mode_id}).")
                conflict = cursor.execute(
                    "SELECT id FROM menu_usage_modes WHERE lower(mode_name) = lower(?) AND id != ?",
                    (clean_name, int(mode_id)),
                ).fetchone()
                if conflict:
                    raise ValueError(f"'{clean_name}' adında başka bir kullanım modu zaten mevcut.")
                old_name = str(existing["mode_name"])
                cursor.execute(
                    """UPDATE menu_usage_modes
                       SET mode_name = ?, description = ?, policy_mode = ?,
                           customize_context_menus = ?, disabled_ids_json = ?,
                           appearance_json = ?, updated_at = ?
                       WHERE id = ?""",
                    (clean_name, clean_desc, clean_policy, ctx_flag, disabled_json, appearance_json, now_str, int(mode_id)),
                )
                self._sync_active_mode_setting_on_rename(cursor, old_name, clean_name, now_str)
                saved_id = int(mode_id)
            else:
                existing = cursor.execute(
                    "SELECT id FROM menu_usage_modes WHERE lower(mode_name) = lower(?)",
                    (clean_name,),
                ).fetchone()
                if existing:
                    saved_id = int(existing["id"])
                    cursor.execute(
                        """UPDATE menu_usage_modes
                           SET mode_name = ?, description = ?, policy_mode = ?,
                               customize_context_menus = ?, disabled_ids_json = ?,
                               appearance_json = ?, updated_at = ?
                           WHERE id = ?""",
                        (clean_name, clean_desc, clean_policy, ctx_flag, disabled_json, appearance_json, now_str, saved_id),
                    )
                else:
                    cursor.execute(
                        """INSERT INTO menu_usage_modes (
                               mode_name, description, policy_mode, customize_context_menus,
                               disabled_ids_json, appearance_json, created_at, updated_at
                           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (clean_name, clean_desc, clean_policy, ctx_flag, disabled_json, appearance_json, now_str, now_str),
                    )
                    saved_id = int(cursor.lastrowid)
            conn.commit()
            row = cursor.execute("SELECT * FROM menu_usage_modes WHERE id = ?", (saved_id,)).fetchone()
            return _deserialize_menu_mode_row(row)

    def rename_or_overwrite_menu_mode(
        self,
        source_mode_name: str,
        target_mode_name: str,
        *,
        disabled_item_ids: Optional[Iterable[str]] = (),
        description: str = "",
        policy_mode: str = "blacklist",
        customize_context_menus: bool = False,
        appearance: Optional[Dict[str, Any]] = None,
        overwrite_existing: bool = True,
    ) -> Dict[str, Any]:
        """Mevcut modun adını değiştirerek yerinde üzerine yazar veya aynı ayarlarla yeni bir mod olarak ekler."""
        clean_target = _validate_custom_mode_name(target_mode_name)
        if overwrite_existing:
            src = self.get_menu_mode(source_mode_name)
            if not src:
                raise ValueError(f"Güncellenecek kaynak mod bulunamadı: {source_mode_name}")
            return self.save_menu_mode(
                clean_target,
                disabled_item_ids=disabled_item_ids,
                description=description,
                policy_mode=policy_mode,
                customize_context_menus=customize_context_menus,
                appearance=appearance,
                mode_id=src["id"],
            )
        if self.get_menu_mode(clean_target) is not None:
            raise ValueError(f"'{clean_target}' adında bir kullanım modu zaten mevcut.")
        return self.save_menu_mode(
            clean_target,
            disabled_item_ids=disabled_item_ids,
            description=description,
            policy_mode=policy_mode,
            customize_context_menus=customize_context_menus,
            appearance=appearance,
            mode_id=None,
        )

    def delete_menu_mode(self, mode_name: str) -> bool:
        """Kullanıcı tanımlı modu siler; silinen mod o an aktifse aktif ayarı Gelişmiş Kullanım'a sıfırlar."""
        clean = str(mode_name or "").strip()
        if not clean:
            return False
        if MenuManager.is_reserved_mode_name(clean):
            raise ValueError(f"'{clean}' sistem modu silinemez.")
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cur = cursor.execute(
                "DELETE FROM menu_usage_modes WHERE lower(mode_name) = lower(?)",
                (clean,),
            )
            deleted = cur.rowcount > 0
            if deleted:
                row = cursor.execute(
                    "SELECT setting_value FROM app_settings WHERE setting_key = ?",
                    (SETTING_ACTIVE_MENU_MODE,),
                ).fetchone()
                if row and str(row["setting_value"] or "").lower() == f"{CUSTOM_MODE_PREFIX}{clean}".lower():
                    cursor.execute(
                        """UPDATE app_settings
                           SET setting_value = ?, updated_at = ?
                           WHERE setting_key = ?""",
                        (MODE_ADVANCED, now_str, SETTING_ACTIVE_MENU_MODE),
                    )
            conn.commit()
            return deleted
