"""Yedekleme oturumu hedef USB bilgisi kaydı ve Geri Dön alt bilgi şeridi regresyon testleri."""

import os
import tempfile
import unittest
from unittest import mock

from ib_core.ib_usb_resolver import build_session_target_banner, collect_session_target_usb_info
from ib_core.ib_version_manager import VersionManager
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog


class TestUsbSessionBanner(unittest.TestCase):
    """Oturum bazlı USB kaydı ve Geri Dön ekranındaki alt şerit renk/metin davranışını doğrular."""

    def test_collect_and_persist_session_target_usb_info(self):
        """start_backup_session ve get_profile_backup_sessions üzerinden hedef USB bilgisinin saklandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "test.db")
            db = BackupDatabase(db_path)
            tasks = [
                {
                    "name": "a.txt",
                    "rule_target_dir": "E:\\Yedekler",
                    "expected_target_usb_key": "usb_key_1",
                    "effective_target_usb": {
                        "usb_key": "usb_key_1",
                        "alias": "Kırmızı USB",
                        "label": "DISK_A",
                        "drive_letter": "E",
                        "hardware_serial": "SER123",
                    },
                }
            ]
            usb_info = collect_session_target_usb_info(tasks, db=db)
            self.assertEqual(len(usb_info), 1)
            self.assertTrue(usb_info[0]["is_usb"])
            self.assertEqual(usb_info[0]["alias"], "Kırmızı USB")
            self.assertEqual(usb_info[0]["serial"], "SER123")

            sid = db.start_backup_session(
                "PROFILE",
                "TestProfil",
                "Phone",
                {"new_count": 1, "copied_count": 1},
                target_usb_info=usb_info,
            )
            db.finish_backup_session(sid, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=100)
            sessions = VersionManager.get_profile_backup_sessions(db, "TestProfil")
            self.assertEqual(len(sessions), 1)
            self.assertIn("Kırmızı USB", sessions[0]["target_usb_info_json"])

    def test_build_session_target_banner_colors_for_disconnected_connected_and_local(self):
        """USB takılı değilken parlak kırmızı (#dc2626), takılıyken (#1b4332) ve yerel diskte koyu yeşil (#14532d) döndürür."""
        usb_sess = {
            "target_usb_info_json": (
                '[{"usb_key": "k1", "alias": "Mavi USB", "label": "B", '
                '"drive_letter": "F", "serial": "SN99", "target_dir": "F:\\\\Backup", "is_usb": true}]'
            )
        }
        res_off = build_session_target_banner(usb_sess, connected_snapshot={"by_key": {}, "by_letter": {}, "list": []})
        self.assertEqual(res_off["status"], "usb_disconnected")
        self.assertEqual(res_off["bg_color"], "#dc2626")
        self.assertIn("Takılı Değil", res_off["text"])
        self.assertIn("Mavi USB", res_off["text"])

        res_on = build_session_target_banner(
            usb_sess,
            connected_snapshot={"by_key": {"k1": {"usb_key": "k1", "drive_letter": "G"}}, "by_letter": {}, "list": []},
        )
        self.assertEqual(res_on["status"], "usb_connected")
        self.assertEqual(res_on["bg_color"], "#1b4332")
        self.assertIn("Takılı", res_on["text"])

        local_sess = {"target_usb_info_json": "[]", "fallback_target_dir": "D:\\LocalBackup"}
        res_local = build_session_target_banner(local_sess, connected_snapshot={"by_key": {}, "by_letter": {}, "list": []})
        self.assertEqual(res_local["status"], "local_drive")
        self.assertEqual(res_local["bg_color"], "#14532d")
        self.assertIn("D:\\LocalBackup", res_local["text"])

    def test_restore_dialog_shows_usb_banner_on_session_select(self):
        """Geri Dön penceresinde soldan oturum seçildiğinde alt şeridin parlak kırmızı USB uyarısı gösterdiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                db = BackupDatabase(os.path.join(tmp, "restore_ui.db"))
                usb_info = [
                    {
                        "usb_key": "k_missing",
                        "alias": "Yedek USB 2",
                        "label": "USB2",
                        "drive_letter": "H",
                        "serial": "SER777",
                        "target_dir": "H:\\Yedek",
                        "is_usb": True,
                    }
                ]
                sid = db.start_backup_session(
                    "PROFILE",
                    "P1",
                    "Phone",
                    {"new_count": 1},
                    target_usb_info=usb_info,
                )
                db.finish_backup_session(sid, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=50)
                with mock.patch(
                    "ib_core.ib_usb_resolver.scan_connected_usb_identities",
                    return_value={"by_key": {}, "by_letter": {}, "list": []},
                ):
                    dlg = RestoreVersionDialog(root, db, initial_profile_name="P1")
                    try:
                        dlg.tabview.set("📅 Profil Yedekleme Tarih & Saatlerine Göre")
                        dlg.on_restore_tab_changed()
                        root.update()
                        self.assertEqual(dlg.diff_summary_frame.cget("fg_color"), "#dc2626")
                        self.assertIn("Yedek USB 2", dlg.diff_summary_label.cget("text"))
                    finally:
                        dlg.destroy()
                        root.update()
        finally:
            destroy_tk_root(root)

    def test_v8_database_migrates_to_v9_with_target_usb_info_json(self):
        """Mevcut v8 veritabanı açıldığında target_usb_info_json sütununun otomatik eklendiğini doğrular."""
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "legacy_v8.db")
            db_init = BackupDatabase(db_path)
            with db_init.get_connection() as conn:
                conn.execute("PRAGMA user_version = 8")
                conn.execute("ALTER TABLE backup_sessions DROP COLUMN target_usb_info_json")
                conn.execute(
                    "INSERT INTO backup_sessions (session_type, profile_name, device_name, started_at, status, copied_files_count) "
                    "VALUES ('PROFILE', 'EskiProfil', 'Dev', '2026-01-01T10:00:00', 'COMPLETED', 1)"
                )
                conn.commit()

            migrated_db = BackupDatabase(db_path)
            with migrated_db.get_connection() as conn:
                ver = int(conn.execute("PRAGMA user_version").fetchone()[0])
                cols = {r["name"] for r in conn.execute("PRAGMA table_info(backup_sessions)").fetchall()}
            self.assertEqual(ver, BackupDatabase.SCHEMA_VERSION)
            self.assertIn("target_usb_info_json", cols)
            sessions = VersionManager.get_profile_backup_sessions(migrated_db, "EskiProfil")
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["target_usb_info_json"], "[]")

    def test_point_in_time_snapshot_scopes_to_selected_session_drive(self):
        """Tam Ayna sorgusunun yalnızca seçili oturumun hedef sürücüsündeki kayıtları getirdiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            db = BackupDatabase(os.path.join(tmp, "scoped_pit.db"))
            online_root = os.path.join(tmp, "online_disk")
            os.makedirs(os.path.join(online_root, "ProjA"), exist_ok=True)
            online_file = os.path.join(online_root, "ProjA", "main.py")
            with open(online_file, "w", encoding="utf-8") as fp:
                fp.write("print('ok')\n")

            s_old = db.start_backup_session(
                "PROFILE",
                "Python - 4TB",
                "PC",
                {"new_count": 1, "copied_count": 1},
                target_usb_info=[{"usb_key": "old_k", "drive_letter": "Z", "target_dir": "Z:\\OldBackup", "is_usb": True}],
            )
            db.log_copied_files_batch(s_old, [
                ({
                    "name": "legacy.py",
                    "rel_path": "OldProj\\legacy.py",
                    "dest_folder": "Z:\\OldBackup\\OldProj",
                    "rule_target_dir": "Z:\\OldBackup",
                    "size_bytes": 12,
                    "source_modified_at": "2026-12-14 21:53:40",
                    "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.finish_backup_session(s_old, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=12)

            s_new = db.start_backup_session(
                "PROFILE",
                "Python - 4TB",
                "PC",
                {"new_count": 1, "copied_count": 1},
                target_usb_info=[{"usb_key": "new_k", "drive_letter": os.path.splitdrive(online_root)[0].rstrip(":"), "target_dir": online_root, "is_usb": True}],
            )
            db.log_copied_files_batch(s_new, [
                ({
                    "name": "main.py",
                    "rel_path": "ProjA\\main.py",
                    "dest_folder": os.path.join(online_root, "ProjA"),
                    "rule_target_dir": online_root,
                    "size_bytes": 12,
                    "source_modified_at": "2026-12-16 17:16:05",
                    "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.finish_backup_session(s_new, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=12)

            def _fake_drive_online(path_str):
                drv, _ = os.path.splitdrive(os.path.normpath(path_str or ""))
                return drv.upper() != "Z:"

            with mock.patch.object(VersionManager, "check_target_drive_online", side_effect=_fake_drive_online):
                items_new = VersionManager.get_session_restore_items(
                    db, "Python - 4TB", s_new, mode="point_in_time", include_later_new_files=True
                )
                rels_new = {it["relative_path"].replace("/", "\\") for it in items_new}
                self.assertIn("ProjA\\main.py", rels_new)
                self.assertNotIn("OldProj\\legacy.py", rels_new)

                items_old = VersionManager.get_session_restore_items(
                    db, "Python - 4TB", s_old, mode="point_in_time", include_later_new_files=True
                )
                rels_old = {it["relative_path"].replace("/", "\\") for it in items_old}
                self.assertIn("OldProj\\legacy.py", rels_old)
                self.assertNotIn("ProjA\\main.py", rels_old)

    def test_execute_restore_action_ignores_stale_offline_entries_when_session_drive_online(self):
        """Seçili oturumun hedef USB'si takılıyken eski çevrimdışı kayıtların Etki Önizleme açılışını engellemediğini doğrular."""
        import types
        from ib_ui.restore.ib_restore_actions import RestoreActionsMixin

        class _DummyRestore(RestoreActionsMixin):
            def __init__(self, entries, sess_dict):
                self.db = None
                self._entries = entries
                self._sess = sess_dict
                self.tabview = types.SimpleNamespace(get=lambda: "📅 Profil Yedekleme Tarih & Saatlerine Göre")
                self.restore_dest_mode_var = types.SimpleNamespace(get=lambda: "custom")
                self.custom_restore_dir_entry = types.SimpleNamespace(get=lambda: "C:\\tmp\\out")
                self.protect_current_var = types.SimpleNamespace(get=lambda: True)

            def _collect_selected_restore_entries(self):
                return list(self._entries)

            def _get_selected_session_dict(self):
                return self._sess

            def _get_active_restore_context_label(self):
                return "2026-12-16 17:16:05"

        entries = [
            {"file_name": "ok.py", "source_copy_path": "D:\\Backup\\ok.py", "rule_target_dir": "D:\\Backup", "can_restore": True},
            {"file_name": "stale.py", "source_copy_path": "Z:\\Old\\stale.py", "rule_target_dir": "Z:\\Old", "can_restore": True},
        ]
        sess = {
            "target_usb_info_json": '[{"usb_key": "k4tb", "alias": "4TB Extreme", "drive_letter": "D", "target_dir": "D:\\\\Backup", "is_usb": true}]',
            "fallback_target_dir": "D:\\Backup",
        }
        dummy = _DummyRestore(entries, sess)

        def _fake_online(path_str):
            drv, _ = os.path.splitdrive(os.path.normpath(path_str or ""))
            return drv.upper() == "D:"

        with mock.patch("ib_ui.restore.ib_restore_actions.build_session_target_banner", return_value={"status": "usb_connected"}), \
             mock.patch.object(VersionManager, "check_target_drive_online", side_effect=_fake_online), \
             mock.patch("ib_ui.restore.ib_restore_actions.messagebox.showwarning") as m_warn, \
             mock.patch("ib_ui.restore.ib_restore_actions.RestorePreviewDialog") as m_preview:
            dummy.execute_restore_action()
            m_warn.assert_not_called()
            m_preview.assert_called_once()
            passed_entries = m_preview.call_args.kwargs["entries"]
            self.assertEqual([e["file_name"] for e in passed_entries], ["ok.py"])

    def test_execute_restore_action_warns_when_selected_session_usb_disconnected(self):
        """Seçili oturumun kendi hedef USB diski takılı değilse 'Hedef Disk Takılı Değil' uyarısı verdiğini doğrular."""
        import types
        from ib_ui.restore.ib_restore_actions import RestoreActionsMixin

        class _DummyRestore(RestoreActionsMixin):
            def __init__(self, entries, sess_dict):
                self.db = None
                self._entries = entries
                self._sess = sess_dict
                self.tabview = types.SimpleNamespace(get=lambda: "📅 Profil Yedekleme Tarih & Saatlerine Göre")

            def _collect_selected_restore_entries(self):
                return list(self._entries)

            def _get_selected_session_dict(self):
                return self._sess

        entries = [
            {"file_name": "ok.py", "source_copy_path": "Z:\\Old\\ok.py", "rule_target_dir": "Z:\\Old", "can_restore": True},
        ]
        sess = {
            "target_usb_info_json": '[{"usb_key": "k_off", "alias": "Eski USB", "drive_letter": "Z", "target_dir": "Z:\\\\Old", "is_usb": true}]',
            "fallback_target_dir": "Z:\\Old",
        }
        dummy = _DummyRestore(entries, sess)

        with mock.patch("ib_ui.restore.ib_restore_actions.build_session_target_banner", return_value={"status": "usb_disconnected"}), \
             mock.patch("ib_ui.restore.ib_restore_actions.messagebox.showwarning") as m_warn, \
             mock.patch("ib_ui.restore.ib_restore_actions.RestorePreviewDialog") as m_preview:
            dummy.execute_restore_action()
            m_warn.assert_called_once()
            self.assertEqual(m_warn.call_args.args[0], "Hedef Disk Takılı Değil")
            m_preview.assert_not_called()

    def test_point_in_time_default_scope_excludes_other_sessions_projects(self):
        """Varsayılan Tam Ayna modunun yalnızca seçili oturumdaki projelerin tüm dosyalarını kapsadığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            db = BackupDatabase(os.path.join(tmp, "session_scope.db"))
            dst_root = os.path.join(tmp, "target")
            for sub in ("ProjOld", "ProjCurrent", "ProjUntouched"):
                os.makedirs(os.path.join(dst_root, sub), exist_ok=True)
            with open(os.path.join(dst_root, "ProjOld", "old.py"), "w", encoding="utf-8") as fp:
                fp.write("old\n")
            with open(os.path.join(dst_root, "ProjCurrent", "changed.py"), "w", encoding="utf-8") as fp:
                fp.write("new\n")
            with open(os.path.join(dst_root, "ProjCurrent", "unchanged.py"), "w", encoding="utf-8") as fp:
                fp.write("keep\n")
            with open(os.path.join(dst_root, "ProjUntouched", "extra.py"), "w", encoding="utf-8") as fp:
                fp.write("extra\n")

            s1 = db.start_backup_session("PROFILE", "P", "PC", {"new_count": 1}, device_type="DISK")
            db.log_copied_files_batch(s1, [
                ({
                    "name": "old.py", "rel_path": "ProjOld\\old.py",
                    "dest_folder": os.path.join(dst_root, "ProjOld"), "rule_target_dir": dst_root,
                    "size_bytes": 4, "source_modified_at": "2026-12-14 10:00:00", "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.finish_backup_session(s1, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=4)

            s2 = db.start_backup_session("PROFILE", "P", "PC", {"new_count": 1}, device_type="DISK")
            db.log_copied_files_batch(s2, [
                ({
                    "name": "changed.py", "rel_path": "ProjCurrent\\changed.py",
                    "dest_folder": os.path.join(dst_root, "ProjCurrent"), "rule_target_dir": dst_root,
                    "size_bytes": 4, "source_modified_at": "2026-12-16 21:32:37", "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.finish_backup_session(s2, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=4)

            scoped = VersionManager.get_session_restore_items(
                db, "P", s2, mode="point_in_time", include_later_new_files=True, include_all_target_folders=False
            )
            scoped_rels = {it["relative_path"].replace("/", "\\") for it in scoped}
            self.assertEqual(scoped_rels, {"ProjCurrent\\changed.py", "ProjCurrent\\unchanged.py"})

            all_items = VersionManager.get_session_restore_items(
                db, "P", s2, mode="point_in_time", include_later_new_files=True, include_all_target_folders=True
            )
            all_rels = {it["relative_path"].replace("/", "\\") for it in all_items}
            self.assertEqual(
                all_rels,
                {"ProjOld\\old.py", "ProjCurrent\\changed.py", "ProjCurrent\\unchanged.py", "ProjUntouched\\extra.py"},
            )

    def test_point_in_time_snapshot_isolates_same_drive_letter_by_usb_key(self):
        """Aynı sürücü harfini paylaşan farklı USB'lerde Tam Ayna'nın usb_key ile doğru USB oturumlarını ayırdığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            db = BackupDatabase(os.path.join(tmp, "same_letter_usb.db"))
            drv_ch = os.path.splitdrive(tmp)[0].rstrip(":")
            usb_a_root = os.path.join(tmp, "USB_A_Root")
            os.makedirs(os.path.join(usb_a_root, "Proj"), exist_ok=True)
            ver_a = os.path.join(tmp, "ver_a_s3.py")
            with open(ver_a, "w", encoding="utf-8") as fp:
                fp.write("v1_from_usb_a\n")
            ver_b_missing = os.path.join(tmp, "ver_b_s2_missing.py")

            s1 = db.start_backup_session(
                "PROFILE", "P", "PC", {"new_count": 1},
                target_usb_info=[{"usb_key": "KEY_A", "drive_letter": drv_ch, "target_dir": usb_a_root, "is_usb": True}],
            )
            db.log_copied_files_batch(s1, [({
                "name": "app.py", "rel_path": "Proj\\app.py",
                "dest_folder": os.path.join(usb_a_root, "Proj"), "rule_target_dir": usb_a_root,
                "size_bytes": 10, "source_modified_at": "2026-12-16 10:00:00", "action": "NEW",
            }, "SUCCESS", "")])
            db.finish_backup_session(s1, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=10)

            s2 = db.start_backup_session(
                "PROFILE", "P", "PC", {"updated_count": 1},
                target_usb_info=[{"usb_key": "KEY_B", "drive_letter": drv_ch, "target_dir": usb_a_root, "is_usb": True}],
            )
            db.log_copied_files_batch(s2, [({
                "name": "app.py", "rel_path": "Proj\\app.py",
                "dest_folder": os.path.join(usb_a_root, "Proj"), "rule_target_dir": usb_a_root,
                "size_bytes": 12, "source_modified_at": "2026-12-16 12:00:00", "action": "UPDATED",
            }, "SUCCESS", "")])
            db.log_file_version({
                "session_id": s2, "profile_name": "P", "rule_target_dir": usb_a_root,
                "target_folder": os.path.join(usb_a_root, "Proj"), "relative_path": "Proj\\app.py",
                "file_name": "app.py", "file_ext": ".py", "version_file_path": ver_b_missing,
                "file_size_bytes": 10, "file_modified_at": "2026-12-16 10:00:00",
                "backup_session_at": "2026-12-16T12:00:00", "archive_reason": "UPDATED",
            })
            db.finish_backup_session(s2, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=12)

            s3 = db.start_backup_session(
                "PROFILE", "P", "PC", {"updated_count": 1},
                target_usb_info=[{"usb_key": "KEY_A", "drive_letter": drv_ch, "target_dir": usb_a_root, "is_usb": True}],
            )
            db.log_copied_files_batch(s3, [({
                "name": "app.py", "rel_path": "Proj\\app.py",
                "dest_folder": os.path.join(usb_a_root, "Proj"), "rule_target_dir": usb_a_root,
                "size_bytes": 14, "source_modified_at": "2026-12-16 15:00:00", "action": "UPDATED",
            }, "SUCCESS", "")])
            db.log_file_version({
                "session_id": s3, "profile_name": "P", "rule_target_dir": usb_a_root,
                "target_folder": os.path.join(usb_a_root, "Proj"), "relative_path": "Proj\\app.py",
                "file_name": "app.py", "file_ext": ".py", "version_file_path": ver_a,
                "file_size_bytes": 10, "file_modified_at": "2026-12-16 10:00:00",
                "backup_session_at": "2026-12-16T15:00:00", "archive_reason": "UPDATED",
            })
            db.finish_backup_session(s3, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=14)

            items = VersionManager.get_session_restore_items(
                db, "P", s1, mode="point_in_time", include_later_new_files=True
            )
            app_items = [it for it in items if it["file_name"] == "app.py"]
            self.assertEqual(len(app_items), 1)
            self.assertEqual(os.path.normpath(app_items[0]["source_copy_path"]), os.path.normpath(ver_a))

    def test_point_in_time_snapshot_remaps_drive_letter_when_usb_key_moves(self):
        """USB belleğin sürücü harfi değiştiğinde Tam Ayna yollarının usb_key üzerinden güncel sürücüye çevrildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            db = BackupDatabase(os.path.join(tmp, "remap_usb.db"))
            live_drv = os.path.splitdrive(tmp)[0].rstrip(":")
            tail = os.path.splitdrive(tmp)[1]
            old_root = "Z:" + tail
            live_proj = os.path.join(tmp, "Proj")
            os.makedirs(live_proj, exist_ok=True)
            with open(os.path.join(live_proj, "live.py"), "w", encoding="utf-8") as fp:
                fp.write("live\n")

            s1 = db.start_backup_session(
                "PROFILE", "P", "PC", {"new_count": 1},
                target_usb_info=[{"usb_key": "KEY_MOVED", "drive_letter": "Z", "target_dir": old_root, "is_usb": True}],
            )
            db.log_copied_files_batch(s1, [({
                "name": "live.py", "rel_path": "Proj\\live.py",
                "dest_folder": os.path.join(old_root, "Proj"), "rule_target_dir": old_root,
                "size_bytes": 5, "source_modified_at": "2026-12-16 10:00:00", "action": "NEW",
            }, "SUCCESS", "")])
            db.finish_backup_session(s1, "COMPLETED", copied_count=1, failed_count=0, copied_bytes=5)

            fake_snap = [{"usb_key": "KEY_MOVED", "drive_letter": live_drv, "label": "USB_A"}]
            with mock.patch("ib_core.ib_usb_resolver.scan_connected_usb_identities", return_value=fake_snap):
                items = VersionManager.get_session_restore_items(
                    db, "P", s1, mode="point_in_time", include_later_new_files=True
                )
            self.assertEqual(len(items), 1)
            self.assertEqual(
                os.path.normpath(items[0]["source_copy_path"]),
                os.path.normpath(os.path.join(live_proj, "live.py")),
            )


if __name__ == "__main__":
    unittest.main()
