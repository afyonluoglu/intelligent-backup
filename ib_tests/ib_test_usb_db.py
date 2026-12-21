"""Faz 2 SQLite v5→v6 migrasyon, merkezi USB havuzu, çoklu USB kural kaydı ve JSON v1/v2 izole testleri."""

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

from ib_core.ib_logger import get_app_data_dir

from ib_core.ib_models import BackupProfile, ProfileRule, UsbIdentity
from ib_core.ib_usb_identity import build_usb_key, create_binding_from_identity
from ib_db.ib_database import BackupDatabase


def _sample_usb(letter="D", vendor="SanDisk", product="Extreme 55AE", serial="2504B7404885", label="4TB Extreme", alias=""):
    """Testler için standart USB kimlik bağlama sözlüğü üretir."""
    ukey, mode = build_usb_key(
        vendor=vendor,
        product=product,
        hardware_serial=serial,
        partition_number=1,
        volume_guid="\\\\?\\Volume{531adb01-b880-4da7-9fde-42b136c59823}\\",
        volume_serial="2AF6D96F",
        total_bytes=4000751516160,
    )
    ident = {
        "usb_key": ukey,
        "match_mode": mode,
        "hardware_serial": serial,
        "vendor": vendor,
        "product": product,
        "partition_number": 1,
        "volume_guid": "\\\\?\\Volume{531adb01-b880-4da7-9fde-42b136c59823}\\",
        "volume_serial": "2AF6D96F",
        "total_bytes": 4000751516160,
        "drive_letter": letter,
        "last_drive_letter": letter,
        "label": label,
        "last_label": label,
    }
    return create_binding_from_identity(ident, alias=alias)


class TestUsbDatabasePhase2(unittest.TestCase):
    """BackupDatabase v5→v6 migrasyon, DatabaseUsbMixin ve JSON v1/v2 taşınabilirlik testleri."""

    def test_v5_to_v6_migration_creates_backup_and_preserves_legacy_profiles(self):
        """Eski v5 veritabanı açıldığında .v5.bak yedeği almalı, v6 sütun/tablolarını eklemeli ve eski profili korumalı."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "legacy_v5.db")
            conn = sqlite3.connect(db_path)
            conn.executescript("""
                CREATE TABLE app_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT, updated_at TEXT);
                CREATE TABLE recent_destinations (id INTEGER PRIMARY KEY AUTOINCREMENT, target_path TEXT UNIQUE NOT NULL, last_used_at TEXT NOT NULL);
                CREATE TABLE backup_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_name TEXT UNIQUE NOT NULL,
                    device_name TEXT DEFAULT '',
                    device_type TEXT DEFAULT 'MTP',
                    options_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE profile_rules (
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
                    created_at TEXT NOT NULL
                );
                INSERT INTO backup_profiles (profile_name, device_name, device_type, options_json, created_at, updated_at)
                VALUES ('Eski Profil', '4TB Extreme (D:)', 'USB', '{}', '2026-01-01T10:00:00', '2026-01-01T10:00:00');
                INSERT INTO profile_rules (profile_id, rule_name, source_path_json, source_display, target_dir, created_at)
                VALUES (1, 'Belgeler', '["D:", "Belgeler"]', 'D:\\Belgeler', 'C:\\Yedek', '2026-01-01T10:00:00');
                PRAGMA user_version = 5;
            """)
            conn.commit()
            conn.close()

            db = BackupDatabase(db_path=db_path)
            self.assertTrue(os.path.isfile(f"{db_path}.v5.bak"))
            with db.get_connection() as check_conn:
                ver = check_conn.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(ver, BackupDatabase.SCHEMA_VERSION)
                tables = {r[0] for r in check_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                self.assertIn("usb_devices", tables)

            prof = db.get_profile_by_name("Eski Profil")
            self.assertIsNotNone(prof)
            self.assertEqual(prof["device_usb_key"], "")
            self.assertEqual(len(prof["rules"]), 1)
            r0 = prof["rules"][0]
            self.assertEqual(r0["source_usb_bindings"], [])
            self.assertEqual(r0["target_usb_bindings"], [])
            self.assertEqual(r0["source_rel_path"], "")
            self.assertEqual(r0["target_rel_path"], "")
            self.assertEqual(r0["multi_usb_mode"], "ask")

    def test_usb_device_registry_crud_alias_propagation_and_delete_protection(self):
        """Merkezi usb_devices ekleme/güncelleme, takma ad senkronu ve kullanımda silme korumasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db = BackupDatabase(db_path=os.path.join(tmpdir, "test.db"))
            usb_a = _sample_usb(letter="D", serial="2504B7404885", label="4TB Extreme", alias="Ana SanDisk")
            saved = db.upsert_usb_device(usb_a)
            self.assertIsNotNone(saved)
            self.assertEqual(saved["alias"], "Ana SanDisk")

            # Takma ad verilmeden yeni sürücü harfiyle tekrar görüldüğünde mevcut takma ad korunmalı
            usb_a_g = dict(usb_a, last_drive_letter="G", last_label="YeniEtiket", alias="")
            updated = db.upsert_usb_device(usb_a_g)
            self.assertEqual(updated["alias"], "Ana SanDisk")
            self.assertEqual(updated["last_drive_letter"], "G")
            self.assertEqual(updated["last_label"], "YeniEtiket")

            # Profile kural olarak bağla
            db.save_profile(
                profile_name="USB Yedek",
                rules=[{
                    "rule_name": "İş",
                    "source_path": ["C:", "Projeler"],
                    "target_dir": "D:\\Yedek\\Projeler",
                    "target_usb_bindings": [usb_a],
                    "multi_usb_mode": "all",
                }],
                device_name="Local Disk (C:)",
                device_type="DISK",
            )

            # Kullanımda olan USB force=False iken silinememeli
            with self.assertRaises(ValueError):
                db.delete_usb_device(usb_a["usb_key"], force=False)

            # Takma ad değiştirildiğinde kural JSON'una da yansımalı
            self.assertTrue(db.rename_usb_alias(usb_a["usb_key"], "Mavi SanDisk 4TB"))
            self.assertEqual(db.get_usb_device_by_key(usb_a["usb_key"])["alias"], "Mavi SanDisk 4TB")
            prof = db.get_profile_by_name("USB Yedek")
            self.assertEqual(prof["rules"][0]["target_usb_bindings"][0]["alias"], "Mavi SanDisk 4TB")
            self.assertEqual(prof["rules"][0]["target_rel_path"], "Yedek\\Projeler")
            self.assertEqual(prof["rules"][0]["multi_usb_mode"], "all")

            # Profil silindikten sonra USB güvenle silinebilmeli
            db.delete_profile("USB Yedek")
            self.assertTrue(db.delete_usb_device(usb_a["usb_key"], force=False))
            self.assertIsNone(db.get_usb_device_by_key(usb_a["usb_key"]))

    def test_multi_usb_profile_save_and_json_v2_and_v1_import_export(self):
        """Çoklu USB kural kaydı, JSON v2 dışa/içe aktarımı ve eski v1 JSON uyumluluğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db1 = BackupDatabase(db_path=os.path.join(tmpdir, "src.db"))
            usb_a = _sample_usb(letter="D", serial="2504B7404885", label="USB-A", alias="Yedek-1")
            usb_b = _sample_usb(
                letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B", alias="Yedek-2",
            )

            db1.save_profile(
                profile_name="İkili USB Profili",
                rules=[{
                    "rule_name": "Belgeler",
                    "source_path": ["D:", "Belgeler"],
                    "target_dir": "F:\\Yedek\\Belgeler",
                    "source_usb_bindings": [usb_a],
                    "target_usb_bindings": [usb_a, usb_b],
                    "multi_usb_mode": "all",
                }],
                device_name="USB-A (D:)",
                device_type="USB",
                device_usb_key=usb_a["usb_key"],
            )
            self.assertEqual(len(db1.get_all_usb_devices()), 2)

            json_v2 = os.path.join(tmpdir, "export_v2.json")
            exported_cnt = db1.export_profiles_to_json(json_v2)
            self.assertEqual(exported_cnt, 1)
            with open(json_v2, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            self.assertEqual(payload["schema_version"], 2)
            self.assertEqual(len(payload["usb_devices"]), 2)
            self.assertEqual(payload["profiles"][0]["device_usb_key"], usb_a["usb_key"])

            # Temiz ikinci veritabanına içe aktar
            db2 = BackupDatabase(db_path=os.path.join(tmpdir, "dst.db"))
            imp, skp = db2.import_profiles_from_json(json_v2)
            self.assertEqual((imp, skp), (1, 0))
            self.assertEqual(len(db2.get_all_usb_devices()), 2)
            self.assertEqual(db2.get_usb_device_by_key(usb_b["usb_key"])["alias"], "Yedek-2")

            p2 = db2.get_profile_by_name("İkili USB Profili")
            self.assertEqual(p2["device_usb_key"], usb_a["usb_key"])
            self.assertEqual(len(p2["rules"][0]["target_usb_bindings"]), 2)
            self.assertEqual(p2["rules"][0]["source_rel_path"], "Belgeler")
            self.assertEqual(p2["rules"][0]["target_rel_path"], "Yedek\\Belgeler")

            # Eski v1 JSON formatı da hatasız içe aktarılmalı
            json_v1 = os.path.join(tmpdir, "legacy_v1.json")
            with open(json_v1, "w", encoding="utf-8") as fh:
                json.dump({
                    "format": "intelligent_backup_profiles",
                    "schema_version": 1,
                    "profiles": [{
                        "name": "Eski V1",
                        "device_name": "Telefon",
                        "device_type": "MTP",
                        "options": {},
                        "rules": [{
                            "rule_name": "Kamera",
                            "source_path": ["DCIM", "Camera"],
                            "target_dir": "C:\\Yedek\\Kamera",
                        }],
                    }],
                }, fh)
            imp1, skp1 = db2.import_profiles_from_json(json_v1)
            self.assertEqual((imp1, skp1), (1, 0))
            p_v1 = db2.get_profile_by_name("Eski V1")
            self.assertEqual(p_v1["device_usb_key"], "")
            self.assertEqual(p_v1["rules"][0]["target_usb_bindings"], [])

    def test_models_usb_identity_and_profile_rule_roundtrip(self):
        """UsbIdentity, ProfileRule ve BackupProfile dataclass modellerinin sözlük dönüşümünü doğrular."""
        usb_a = _sample_usb(alias="Mavi Disk")
        u_obj = UsbIdentity.from_dict(usb_a)
        self.assertEqual(u_obj.usb_key, usb_a["usb_key"])
        self.assertEqual(u_obj.alias, "Mavi Disk")

        prof = BackupProfile.from_dict({
            "name": "Model Test",
            "device_name": "4TB (D:)",
            "device_type": "USB",
            "device_usb_key": u_obj.usb_key,
            "rules": [{
                "rule_name": "Kural 1",
                "source_path": ["D:", "İş"],
                "target_dir": "C:\\Yedek",
                "source_usb_bindings": [u_obj.to_dict()],
                "source_rel_path": "İş",
                "multi_usb_mode": "first",
            }],
        })
        dumped = prof.to_dict()
        self.assertEqual(dumped["device_usb_key"], u_obj.usb_key)
        self.assertIsInstance(prof.rules[0], ProfileRule)
        self.assertEqual(dumped["rules"][0]["source_usb_bindings"][0]["alias"], "Mavi Disk")
        self.assertEqual(dumped["rules"][0]["multi_usb_mode"], "first")

    def test_get_app_data_dir_uses_localappdata_when_frozen(self):
        """Derlenmiş (.exe / frozen) modda uygulama veri dizininin LOCALAPPDATA\\IntelligentBackup olarak döndürüldüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": tmp, "IB_DATA_DIR": "", "IB_USE_LOCALAPPDATA": ""}, clear=False):
                with mock.patch.object(sys, "frozen", True, create=True):
                    self.assertEqual(
                        os.path.normpath(get_app_data_dir()),
                        os.path.normpath(os.path.join(tmp, "IntelligentBackup")),
                    )

    def test_backup_database_default_path_uses_app_data_dir_when_frozen(self):
        """db_path=None ile BackupDatabase() başlatıldığında frozen modda veritabanının LOCALAPPDATA altında oluşturulduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": tmp, "IB_DATA_DIR": "", "IB_USE_LOCALAPPDATA": ""}, clear=False):
                with mock.patch.object(sys, "frozen", True, create=True):
                    db = BackupDatabase()
                    expected = os.path.normpath(os.path.join(tmp, "IntelligentBackup", "ib_backup_data.db"))
                    self.assertEqual(os.path.normpath(db.db_path), expected)
                    self.assertTrue(os.path.isfile(expected))


if __name__ == "__main__":
    unittest.main()
