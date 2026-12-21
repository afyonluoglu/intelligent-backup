import json
import os
import tempfile
import unittest
from unittest.mock import patch

from ib_core.ib_batch_engine import BATCH_SELECTED_PROFILES_KEY, load_batch_preferences, save_batch_preferences
from ib_core.ib_version_manager import VersionManager
from ib_db.ib_database import BackupDatabase
from ib_db.ib_report_queries import ReportQueryService
from ib_ui.dialogs.ib_profile_validators import ProfileValidationMixin
from ib_ui.restore.ib_version_storage_tab import VersionStorageTabMixin


class _DummyValidatorHost(ProfileValidationMixin):
    """ProfileValidationMixin onay ve şablon tespit metotlarını GUI açmadan test etmek için hafif taşıyıcı."""

    def __init__(self, original_name=None):
        """Test taşıyıcısını başlangıç profil adıyla oluşturur."""
        self.original_name = original_name


class _DummyStorageHost(VersionStorageTabMixin):
    """VersionStorageTabMixin sürüm klasörü tespit metodunu GUI açmadan test etmek için hafif taşıyıcı."""

    def __init__(self, db):
        """Test taşıyıcısını izole veritabanı bağlantısıyla oluşturur."""
        self.db = db


class TestProfileRenameIntegrity(unittest.TestCase):
    """Profil yeniden adlandırma sırasında veritabanı, ayarlar, sürüm yönetimi ve UI uyarı bütünlüğü testleri."""

    def test_rename_profile_propagates_across_db_tables_and_settings(self):
        """Profil adı değiştiğinde oturum, sürüm, rapor, ayar ve toplu yedekleme tercihlerinin atomik güncellendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "test_rename.db")
            target_root = os.path.join(tmp_dir, "Hedef")
            old_ver_dir_1 = os.path.join(target_root, "_ib_versions", "EskiProfil", "2026-01-01_10-00-00_S1")
            old_ver_dir_2 = os.path.join(target_root, "_ib_versions", "EskiProfil", "2026-01-02_10-00-00_S2")
            os.makedirs(old_ver_dir_1, exist_ok=True)
            os.makedirs(old_ver_dir_2, exist_ok=True)
            ver_file_1 = os.path.join(old_ver_dir_1, "not.txt")
            ver_file_2 = os.path.join(old_ver_dir_2, "not.txt")
            with open(ver_file_1, "w", encoding="utf-8") as fh:
                fh.write("v1")
            with open(ver_file_2, "w", encoding="utf-8") as fh:
                fh.write("v2")

            db = BackupDatabase(db_path=db_path)
            rules = [{
                "source_path": ["C:", "Kaynak"],
                "source_display": "C:\\Kaynak",
                "target_dir": target_root,
                "include_mask": "*.*",
                "exclude_mask": "",
                "include_subfolders": True,
                "is_active": True,
            }]
            old_id = db.save_profile("EskiProfil", rules, device_name="Yerel Disk (C:)", device_type="DISK")
            db.save_profile("DigerProfil", rules, device_name="Yerel Disk (C:)", device_type="DISK")

            sess_id = db.start_backup_session("PROFILE", "EskiProfil", "Yerel Disk (C:)", {"new_count": 1}, device_type="DISK")
            db.log_copied_file(sess_id, {
                "name": "not.txt",
                "rel_path": "not.txt",
                "dest_folder": target_root,
                "rule_target_dir": target_root,
                "size_bytes": 2,
                "action": "UPDATED",
            })
            db.finish_backup_session(sess_id, "COMPLETED", 1, 0, 2)

            db.log_file_version({
                "session_id": sess_id,
                "profile_name": "EskiProfil",
                "rule_target_dir": target_root,
                "target_folder": target_root,
                "relative_path": "not.txt",
                "file_name": "not.txt",
                "version_file_path": ver_file_1,
                "file_size_bytes": 2,
                "backup_session_at": "2026-01-01T10:00:00",
            })
            db.log_file_version({
                "session_id": sess_id,
                "profile_name": "EskiProfil",
                "rule_target_dir": target_root,
                "target_folder": target_root,
                "relative_path": "not.txt",
                "file_name": "not.txt",
                "version_file_path": ver_file_2,
                "file_size_bytes": 2,
                "backup_session_at": "2026-01-02T10:00:00",
            })

            db.set_setting("last_selected_profile", "EskiProfil")
            save_batch_preferences(db, ["EskiProfil", "DigerProfil"], ["EskiProfil"], wait_after_each=False)

            new_id = db.save_profile(
                "YeniProfil",
                rules,
                original_name="EskiProfil",
                device_name="Yerel Disk (C:)",
                device_type="DISK",
            )
            self.assertEqual(old_id, new_id)
            self.assertIsNone(db.get_profile_by_name("EskiProfil"))
            renamed_prof = db.get_profile_by_name("YeniProfil")
            self.assertIsNotNone(renamed_prof)
            self.assertEqual(len(renamed_prof["rules"]), 1)

            self.assertEqual(db.get_setting("last_selected_profile"), "YeniProfil")
            batch_prefs = load_batch_preferences(db, db.get_all_profiles())
            self.assertEqual(batch_prefs["ordered_names"], ["YeniProfil", "DigerProfil"])
            self.assertEqual(batch_prefs["selected_names"], ["YeniProfil"])

            health = {h["profile_name"]: h for h in ReportQueryService(db).get_profile_health_summary()}
            self.assertEqual(health["YeniProfil"]["run_count"], 1)

            overview = {o["profile_name"]: o for o in VersionManager.get_profiles_version_overview(db)}
            self.assertNotIn("EskiProfil", overview)
            self.assertEqual(overview["YeniProfil"]["session_count"], 1)
            self.assertEqual(overview["YeniProfil"]["version_count"], 2)

            sessions = VersionManager.get_profile_backup_sessions(db, "YeniProfil")
            self.assertEqual(len(sessions), 1)
            timeline = VersionManager.get_file_version_timeline(db, "YeniProfil", "not.txt", target_root)
            archived_entries = [t for t in timeline if t.get("version_id") is not None]
            self.assertEqual(len(archived_entries), 2)
            self.assertEqual(len(timeline), 3)
            # Fiziksel sürüm dosya yolları korunmuş olmalı
            self.assertTrue(any(os.path.normcase(t["source_copy_path"]) == os.path.normcase(ver_file_1) for t in archived_entries))

            # Saklama politikası yeni profil adıyla eski klasördeki fazlalık sürümü silebilmeli
            VersionManager.apply_profile_retention_policy(db, "YeniProfil", {"version_max_count": 1})
            self.assertFalse(os.path.exists(ver_file_1))
            self.assertTrue(os.path.exists(ver_file_2))

    def test_rename_profile_case_only_change_syncs_references(self):
        """Yalnızca büyük/küçük harf değiştiğinde ilişkili tablo ve ayarların yeni yazımla senkronlandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test_case.db"))
            rules = [{"source_path": ["C:", "Src"], "source_display": "C:\\Src", "target_dir": tmp_dir}]
            db.save_profile("yedek", rules)
            db.start_backup_session("PROFILE", "yedek", "C:", {}, device_type="DISK")
            db.log_file_version({
                "session_id": 1,
                "profile_name": "yedek",
                "rule_target_dir": tmp_dir,
                "target_folder": tmp_dir,
                "relative_path": "a.txt",
                "file_name": "a.txt",
                "version_file_path": os.path.join(tmp_dir, "_ib_versions", "yedek", "S1", "a.txt"),
                "file_size_bytes": 10,
            })
            db.set_setting("last_selected_profile", "yedek")
            db.set_setting(BATCH_SELECTED_PROFILES_KEY, json.dumps(["yedek"]))

            db.save_profile("Yedek", rules, original_name="yedek")

            self.assertEqual(db.get_profile_by_name("Yedek")["name"], "Yedek")
            self.assertEqual(db.get_setting("last_selected_profile"), "Yedek")
            self.assertEqual(json.loads(db.get_setting(BATCH_SELECTED_PROFILES_KEY)), ["Yedek"])
            with db.get_connection() as conn:
                s_name = conn.execute("SELECT profile_name FROM backup_sessions").fetchone()["profile_name"]
                v_name = conn.execute("SELECT profile_name FROM file_versions").fetchone()["profile_name"]
            self.assertEqual(s_name, "Yedek")
            self.assertEqual(v_name, "Yedek")

    def test_rename_profile_case_insensitive_collision_raises_and_rolls_back(self):
        """Başka bir profille yalnızca harf büyüklüğü farklı olan ada yeniden adlandırmanın engellendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test_dup.db"))
            rules = [{"source_path": ["C:", "Src"], "source_display": "C:\\Src", "target_dir": tmp_dir}]
            db.save_profile("ProfilA", rules)
            db.save_profile("profilb", rules)
            db.start_backup_session("PROFILE", "ProfilA", "C:", {}, device_type="DISK")

            with self.assertRaises(ValueError):
                db.save_profile("ProfilB", rules, original_name="ProfilA")

            self.assertIsNotNone(db.get_profile_by_name("ProfilA"))
            with db.get_connection() as conn:
                s_name = conn.execute("SELECT profile_name FROM backup_sessions").fetchone()["profile_name"]
            self.assertEqual(s_name, "ProfilA")

    def test_version_storage_fallback_finds_old_folder_after_rename(self):
        """Yeniden adlandırma sonrası _ib_versions altındaki eski profil klasörünün fallback ile bulunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test_fb.db"))
            old_prof_ver_dir = os.path.join(tmp_dir, "Hedef", "_ib_versions", "EskiAd")
            sess_dir = os.path.join(old_prof_ver_dir, "2026-01-01_S1")
            os.makedirs(sess_dir, exist_ok=True)
            v_file = os.path.join(sess_dir, "rapor.txt")
            with open(v_file, "w", encoding="utf-8") as fh:
                fh.write("x")

            rules = [{"source_path": ["C:", "Src"], "source_display": "C:\\Src", "target_dir": os.path.join(tmp_dir, "Hedef")}]
            db.save_profile("EskiAd", rules)
            db.log_file_version({
                "session_id": 1,
                "profile_name": "EskiAd",
                "rule_target_dir": os.path.join(tmp_dir, "Hedef"),
                "target_folder": os.path.join(tmp_dir, "Hedef"),
                "relative_path": "rapor.txt",
                "file_name": "rapor.txt",
                "version_file_path": v_file,
                "file_size_bytes": 1,
            })
            db.save_profile("YeniAd", rules, original_name="EskiAd")

            host = _DummyStorageHost(db)
            dirs = host._find_existing_version_profile_dirs("YeniAd")
            self.assertEqual(len(dirs), 1)
            self.assertEqual(os.path.normcase(dirs[0]), os.path.normcase(old_prof_ver_dir))

    def test_template_profile_variable_detection_and_confirm_dialog(self):
        """Şablonda {PROFILE} / Python profile tespitini ve yeniden adlandırma onay mesajını doğrular."""
        self.assertTrue(ProfileValidationMixin._uses_profile_name_in_template({
            "template_mode": "tokens",
            "template_pattern": "{PROFILE}/{YYYY}",
        }))
        self.assertFalse(ProfileValidationMixin._uses_profile_name_in_template({
            "template_mode": "tokens",
            "template_pattern": "{YYYY}/{MM}",
        }))
        self.assertTrue(ProfileValidationMixin._uses_profile_name_in_template({
            "template_mode": "python",
            "python_rule_code": 'result = f"{profile}/{category}"',
        }))
        self.assertFalse(ProfileValidationMixin._uses_profile_name_in_template({
            "template_mode": "python",
            "python_rule_code": 'result = f"{category}"',
        }))
        self.assertFalse(ProfileValidationMixin._uses_profile_name_in_template({"template_mode": "none"}))

        host = _DummyValidatorHost(original_name="EskiAd")
        with patch("ib_ui.dialogs.ib_profile_validators.messagebox.askyesno", return_value=True) as mock_ask:
            # Aynı ad veya sadece büyük/küçük harf değişikliğinde uyarı açılmamalı
            self.assertTrue(host._confirm_profile_rename_if_needed("eskiad", {}))
            mock_ask.assert_not_called()

            # Normal yeniden adlandırma -> question ikonu
            self.assertTrue(host._confirm_profile_rename_if_needed("YeniAd", {"template_mode": "none"}))
            self.assertEqual(mock_ask.call_args.kwargs.get("icon"), "question")

            # {PROFILE} kullanan şablonda yeniden adlandırma -> warning ikonu ve şablon uyarısı
            self.assertTrue(host._confirm_profile_rename_if_needed(
                "YeniAd",
                {"template_mode": "tokens", "template_pattern": "{PROFILE}/{YYYY}"},
            ))
            self.assertEqual(mock_ask.call_args.kwargs.get("icon"), "warning")
            self.assertIn("{PROFILE}", mock_ask.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
