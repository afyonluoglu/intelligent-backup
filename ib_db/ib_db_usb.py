"""Kayıtlı USB donanım kimliklerini ve kullanıcı takma adlarını SQLite'da yöneten Mixin sınıfı."""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional


class DatabaseUsbMixin:
    """Merkezi usb_devices tablosu şeması, kayıt, takma ad güncelleme ve silme koruması işlemlerini yöneten Mixin."""

    @staticmethod
    def _init_usb_schema(cursor) -> None:
        """usb_devices tablosunu ve donanım seri numarası indeksini oluşturur."""
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usb_devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usb_key TEXT UNIQUE NOT NULL,
                alias TEXT DEFAULT '',
                match_mode TEXT DEFAULT 'HARDWARE_SERIAL',
                hardware_serial TEXT DEFAULT '',
                vendor TEXT DEFAULT '',
                product TEXT DEFAULT '',
                partition_number INTEGER DEFAULT 1,
                volume_guid TEXT DEFAULT '',
                volume_serial TEXT DEFAULT '',
                total_bytes INTEGER DEFAULT 0,
                last_label TEXT DEFAULT '',
                last_drive_letter TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            )
        """)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_usb_devices_serial ON usb_devices(hardware_serial)"
        )

    @staticmethod
    def _row_to_usb_dict(row) -> Dict[str, Any]:
        """SQLite usb_devices satırını standart USB cihaz sözlüğüne dönüştürür."""
        return {
            "id": row["id"],
            "usb_key": row["usb_key"],
            "alias": row["alias"] or "",
            "match_mode": row["match_mode"] or "HARDWARE_SERIAL",
            "hardware_serial": row["hardware_serial"] or "",
            "vendor": row["vendor"] or "",
            "product": row["product"] or "",
            "partition_number": int(row["partition_number"] if row["partition_number"] is not None else 1),
            "volume_guid": row["volume_guid"] or "",
            "volume_serial": row["volume_serial"] or "",
            "total_bytes": int(row["total_bytes"] or 0),
            "last_label": row["last_label"] or "",
            "last_drive_letter": row["last_drive_letter"] or "",
            "created_at": row["created_at"] or "",
            "last_seen_at": row["last_seen_at"] or "",
        }

    @classmethod
    def _upsert_usb_device_cursor(
        cls,
        cursor,
        identity_dict: Optional[Dict[str, Any]],
        alias: Optional[str] = None,
        now_str: Optional[str] = None,
    ) -> Optional[str]:
        """Açık SQLite cursor üzerinde USB cihaz kaydını ekler veya mevcut kaydı günceller; usb_key döndürür."""
        if not isinstance(identity_dict, dict):
            return None
        usb_key = str(identity_dict.get("usb_key") or "").strip()
        if not usb_key:
            return None

        ts = now_str or datetime.now().isoformat(timespec="seconds")
        explicit_alias = str(alias).strip() if alias is not None else None
        fallback_alias = str(identity_dict.get("alias") or "").strip()
        insert_alias = explicit_alias if explicit_alias is not None else fallback_alias

        match_mode = str(identity_dict.get("match_mode") or "HARDWARE_SERIAL").strip()
        hw_serial = str(identity_dict.get("hardware_serial") or "").strip()
        vendor = str(identity_dict.get("vendor") or "").strip()
        product = str(identity_dict.get("product") or "").strip()
        part_no = int(identity_dict.get("partition_number", 1) or 0)
        vol_guid = str(identity_dict.get("volume_guid") or "").strip()
        vol_serial = str(identity_dict.get("volume_serial") or "").strip().upper()
        total_bytes = int(identity_dict.get("total_bytes", 0) or 0)
        last_label = str(identity_dict.get("last_label") or identity_dict.get("label") or "").strip()
        last_letter = str(identity_dict.get("last_drive_letter") or identity_dict.get("drive_letter") or "").strip().upper()

        existing = cursor.execute(
            "SELECT id, alias FROM usb_devices WHERE usb_key = ?",
            (usb_key,),
        ).fetchone()
        if existing:
            if explicit_alias is not None:
                final_alias = explicit_alias
            else:
                final_alias = (existing["alias"] or "").strip() or fallback_alias
            cursor.execute("""
                UPDATE usb_devices
                SET alias = ?,
                    match_mode = CASE WHEN ? != '' THEN ? ELSE match_mode END,
                    hardware_serial = CASE WHEN ? != '' THEN ? ELSE hardware_serial END,
                    vendor = CASE WHEN ? != '' THEN ? ELSE vendor END,
                    product = CASE WHEN ? != '' THEN ? ELSE product END,
                    partition_number = ?,
                    volume_guid = CASE WHEN ? != '' THEN ? ELSE volume_guid END,
                    volume_serial = CASE WHEN ? != '' THEN ? ELSE volume_serial END,
                    total_bytes = CASE WHEN ? > 0 THEN ? ELSE total_bytes END,
                    last_label = CASE WHEN ? != '' THEN ? ELSE last_label END,
                    last_drive_letter = CASE WHEN ? != '' THEN ? ELSE last_drive_letter END,
                    last_seen_at = ?
                WHERE usb_key = ?
            """, (
                final_alias,
                match_mode, match_mode,
                hw_serial, hw_serial,
                vendor, vendor,
                product, product,
                part_no,
                vol_guid, vol_guid,
                vol_serial, vol_serial,
                total_bytes, total_bytes,
                last_label, last_label,
                last_letter, last_letter,
                ts,
                usb_key,
            ))
        else:
            cursor.execute("""
                INSERT INTO usb_devices (
                    usb_key, alias, match_mode, hardware_serial, vendor, product,
                    partition_number, volume_guid, volume_serial, total_bytes,
                    last_label, last_drive_letter, created_at, last_seen_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                usb_key, insert_alias, match_mode, hw_serial, vendor, product,
                part_no, vol_guid, vol_serial, total_bytes,
                last_label, last_letter, ts, ts,
            ))
        return usb_key

    def upsert_usb_device(self, identity_dict: Dict[str, Any], alias: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Bir USB donanım kimliğini merkezi usb_devices tablosuna kaydeder veya son görülme/etiket bilgisini günceller."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            saved_key = self._upsert_usb_device_cursor(cursor, identity_dict, alias=alias)
            if not saved_key:
                return None
            conn.commit()
            row = cursor.execute("SELECT * FROM usb_devices WHERE usb_key = ?", (saved_key,)).fetchone()
            return self._row_to_usb_dict(row) if row else None

    def get_all_usb_devices(self) -> List[Dict[str, Any]]:
        """Merkezi usb_devices tablosunda kayıtlı tüm USB cihazlarını okunabilir ada göre sıralı döndürür."""
        with self.get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM usb_devices
                ORDER BY COALESCE(NULLIF(alias, ''), NULLIF(last_label, ''), usb_key) COLLATE NOCASE
            """).fetchall()
            return [self._row_to_usb_dict(r) for r in rows]

    def get_usb_device_by_key(self, usb_key: str) -> Optional[Dict[str, Any]]:
        """Verilen usb_key değerine sahip kayıtlı USB cihazını döndürür; yoksa None döner."""
        clean_key = str(usb_key or "").strip()
        if not clean_key:
            return None
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM usb_devices WHERE usb_key = ?", (clean_key,)).fetchone()
            return self._row_to_usb_dict(row) if row else None

    def get_usb_device_usage(self, usb_key: str) -> List[Dict[str, str]]:
        """Belirtilen usb_key değerinin hangi profil ve kurallarda kullanıldığını listeler."""
        clean_key = str(usb_key or "").strip()
        if not clean_key:
            return []
        usages: List[Dict[str, str]] = []
        with self.get_connection() as conn:
            prof_rows = conn.execute(
                "SELECT profile_name FROM backup_profiles WHERE device_usb_key = ?",
                (clean_key,),
            ).fetchall()
            for pr in prof_rows:
                usages.append({"profile_name": pr["profile_name"], "rule_name": "", "role": "profile"})

            rule_rows = conn.execute("""
                SELECT bp.profile_name, pr.rule_name, pr.source_usb_bindings_json, pr.target_usb_bindings_json
                FROM profile_rules pr
                JOIN backup_profiles bp ON bp.id = pr.profile_id
            """).fetchall()
            for rr in rule_rows:
                for col, role in (
                    ("source_usb_bindings_json", "source"),
                    ("target_usb_bindings_json", "target"),
                ):
                    try:
                        bindings = json.loads(rr[col] or "[]")
                    except (TypeError, ValueError):
                        bindings = []
                    if any(isinstance(b, dict) and str(b.get("usb_key") or "").strip() == clean_key for b in bindings):
                        usages.append({
                            "profile_name": rr["profile_name"],
                            "rule_name": rr["rule_name"] or "",
                            "role": role,
                        })
        return usages

    def rename_usb_alias(self, usb_key: str, new_alias: str) -> bool:
        """Kayıtlı USB cihazının kullanıcı takma adını günceller ve profil kurallarındaki bağlama kopyalarını senkronlar."""
        clean_key = str(usb_key or "").strip()
        if not clean_key:
            return False
        clean_alias = str(new_alias or "").strip()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cur = cursor.execute(
                "UPDATE usb_devices SET alias = ? WHERE usb_key = ?",
                (clean_alias, clean_key),
            )
            if cur.rowcount <= 0:
                return False

            rule_rows = cursor.execute(
                "SELECT id, source_usb_bindings_json, target_usb_bindings_json FROM profile_rules"
            ).fetchall()
            for rr in rule_rows:
                changed = False
                new_vals = {}
                for col in ("source_usb_bindings_json", "target_usb_bindings_json"):
                    try:
                        items = json.loads(rr[col] or "[]")
                    except (TypeError, ValueError):
                        items = []
                    if isinstance(items, list):
                        col_changed = False
                        for item in items:
                            if isinstance(item, dict) and str(item.get("usb_key") or "").strip() == clean_key:
                                if item.get("alias", "") != clean_alias:
                                    item["alias"] = clean_alias
                                    col_changed = True
                        if col_changed:
                            new_vals[col] = json.dumps(items, ensure_ascii=False)
                            changed = True
                if changed:
                    cursor.execute("""
                        UPDATE profile_rules
                        SET source_usb_bindings_json = COALESCE(?, source_usb_bindings_json),
                            target_usb_bindings_json = COALESCE(?, target_usb_bindings_json)
                        WHERE id = ?
                    """, (
                        new_vals.get("source_usb_bindings_json"),
                        new_vals.get("target_usb_bindings_json"),
                        rr["id"],
                    ))
            conn.commit()
            return True

    def delete_usb_device(self, usb_key: str, force: bool = False) -> bool:
        """USB cihazını merkezi havuzdan siler; aktif kurallarda kullanılıyorsa force=False iken ValueError fırlatır."""
        clean_key = str(usb_key or "").strip()
        if not clean_key:
            return False
        if not force:
            usages = self.get_usb_device_usage(clean_key)
            if usages:
                refs = sorted({
                    f"{u['profile_name']} / {u['rule_name']}" if u["rule_name"] else u["profile_name"]
                    for u in usages
                })
                raise ValueError(
                    "Bu USB cihazı şu profil/kurallarda kullanıldığı için silinemez: "
                    + ", ".join(refs)
                )
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM usb_devices WHERE usb_key = ?", (clean_key,))
            conn.commit()
            return cur.rowcount > 0
