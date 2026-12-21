import gc
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from ib_core.ib_version_manager import DELETED_SUBFOLDER_NAME, VERSION_FOLDER_NAME, VersionManager
from ib_db.ib_database import BackupDatabase


class TestDeletedVersioningAndSmartQuota(unittest.TestCase):
    """_deleted klasör ayrımı, akıllı kota temizliği, silinen saklama günü ve geriye dönük uyumluluk testleri."""

    def test_deleted_archive_stored_under_deleted_subfolder(self):
        """archive_reason='DELETED' dosyalarının _ib_versions\\<Profil>\\_deleted altına, UPDATED dosyalarının normal klasöre yazıldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            rule_root = os.path.join(tmp_dir, "BackupTarget")
            sub_dir = os.path.join(rule_root, "Docs", "2026")
            os.makedirs(sub_dir, exist_ok=True)

            del_target = os.path.join(sub_dir, "removed.txt")
            upd_target = os.path.join(sub_dir, "changed.txt")
            with open(del_target, "w", encoding="utf-8") as fh:
                fh.write("deleted-body")
            with open(upd_target, "w", encoding="utf-8") as fh:
                fh.write("updated-body")

            p_del = VersionManager.build_version_file_path(
                rule_root, "İş Profili", 7, "2026-11-27_10-00-00", "Docs\\2026\\removed.txt", "removed.txt",
                archive_reason="DELETED",
            )
            p_upd = VersionManager.build_version_file_path(
                rule_root, "İş Profili", 7, "2026-11-27_10-00-00", "Docs\\2026\\changed.txt", "changed.txt",
            )
            expected_del = os.path.normpath(os.path.join(
                rule_root, VERSION_FOLDER_NAME, "İş Profili", DELETED_SUBFOLDER_NAME,
                "2026-11-27_10-00-00_S7", "Docs", "2026", "removed.txt",
            ))
            expected_upd = os.path.normpath(os.path.join(
                rule_root, VERSION_FOLDER_NAME, "İş Profili",
                "2026-11-27_10-00-00_S7", "Docs", "2026", "changed.txt",
            ))
            self.assertEqual(os.path.normcase(p_del), os.path.normcase(expected_del))
            self.assertEqual(os.path.normcase(p_upd), os.path.normcase(expected_upd))

            with self.assertRaises(ValueError):
                VersionManager.build_version_file_path(
                    rule_root, "İş Profili", 7, "2026-11-27_10-00-00", "..\\escape.txt", "escape.txt",
                    archive_reason="DELETED",
                )

            rec_del = VersionManager.archive_before_overwrite(
                task={
                    "target_file_path": del_target,
                    "dest_folder": sub_dir,
                    "rule_target_dir": rule_root,
                    "name": "removed.txt",
                    "rel_path": "Docs\\2026\\removed.txt",
                },
                session_id=7,
                profile_name="İş Profili",
                session_dt_str="2026-11-27_10-00-00",
                archive_reason="DELETED",
            )
            rec_upd = VersionManager.archive_before_overwrite(
                task={
                    "target_file_path": upd_target,
                    "dest_folder": sub_dir,
                    "rule_target_dir": rule_root,
                    "name": "changed.txt",
                    "rel_path": "Docs\\2026\\changed.txt",
                },
                session_id=7,
                profile_name="İş Profili",
                session_dt_str="2026-11-27_10-00-00",
                archive_reason="UPDATED",
            )

            self.assertIsNotNone(rec_del)
            self.assertEqual(rec_del["archive_reason"], "DELETED")
            self.assertEqual(os.path.normcase(rec_del["version_file_path"]), os.path.normcase(expected_del))
            self.assertTrue(os.path.isfile(expected_del))
            self.assertFalse(os.path.exists(del_target))

            self.assertIsNotNone(rec_upd)
            self.assertEqual(rec_upd["archive_reason"], "UPDATED")
            self.assertEqual(os.path.normcase(rec_upd["version_file_path"]), os.path.normcase(expected_upd))
            self.assertTrue(os.path.isfile(expected_upd))
            self.assertFalse(os.path.exists(upd_target))

    def test_smart_quota_prioritizes_updated_before_deleted_and_protects_sole_deleted(self):
        """_enforce_max_quota_bytes metodunun önce UPDATED, sonra diğer ara kopyalar, sonra mükerrer DELETED, en son tek DELETED kopyalarını sildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "quota.db"))

            def _make_ver(sid, rel_path, fname, size_b, ts_iso, reason):
                v_path = VersionManager.build_version_file_path(
                    tmp_dir, "SmartProf", sid, ts_iso.replace(":", "-").replace("T", "_"),
                    rel_path, fname, archive_reason=reason,
                )
                os.makedirs(os.path.dirname(v_path), exist_ok=True)
                with open(v_path, "wb") as fh:
                    fh.write(b"x" * size_b)
                db.log_file_version({
                    "session_id": sid,
                    "profile_name": "SmartProf",
                    "rule_target_dir": tmp_dir,
                    "target_folder": tmp_dir,
                    "relative_path": rel_path,
                    "file_name": fname,
                    "version_file_path": v_path,
                    "file_size_bytes": size_b,
                    "backup_session_at": ts_iso,
                    "archive_reason": reason,
                })
                return v_path

            # Toplam 2100 B:
            # En eski olan solo_del.bin (400B, DELETED) sonuna kadar korunmalı.
            f_solo_del = _make_ver(1, "solo_del.bin", "solo_del.bin", 400, "2026-01-01T10:00:00", "DELETED")
            f_dup_del_old = _make_ver(2, "recreated.bin", "recreated.bin", 300, "2026-01-02T10:00:00", "DELETED")
            f_upd_1 = _make_ver(3, "a.bin", "a.bin", 400, "2026-01-03T10:00:00", "UPDATED")
            f_upd_2 = _make_ver(4, "b.bin", "b.bin", 400, "2026-01-04T10:00:00", "UPDATED")
            f_pre = _make_ver(5, "c.bin", "c.bin", 300, "2026-01-05T10:00:00", "PRE_RESTORE")
            f_dup_del_new = _make_ver(6, "recreated.bin", "recreated.bin", 300, "2026-01-06T10:00:00", "DELETED")

            # 1. Aşama: Kota 1400 B -> yalnızca 2 UPDATED (800 B) silinir (kalan 1300 B)
            VersionManager._enforce_max_quota_bytes(db, "SmartProf", max_quota_bytes=1400)
            self.assertFalse(os.path.exists(f_upd_1))
            self.assertFalse(os.path.exists(f_upd_2))
            self.assertTrue(os.path.exists(f_pre))
            self.assertTrue(os.path.exists(f_dup_del_old))
            self.assertTrue(os.path.exists(f_dup_del_new))
            self.assertTrue(os.path.exists(f_solo_del))

            # 2. Aşama: Kota 900 B -> PRE_RESTORE (300 B) ve mükerrer eski DELETED (300 B) silinir (kalan 700 B)
            VersionManager._enforce_max_quota_bytes(db, "SmartProf", max_quota_bytes=900)
            self.assertFalse(os.path.exists(f_pre))
            self.assertFalse(os.path.exists(f_dup_del_old))
            self.assertTrue(os.path.exists(f_solo_del))
            self.assertTrue(os.path.exists(f_dup_del_new))

            # 3. Aşama: Kota 350 B -> tek kopyası kalan DELETED'lardan en eski olanı (solo_del) silinir (kalan 300 B)
            VersionManager._enforce_max_quota_bytes(db, "SmartProf", max_quota_bytes=350)
            self.assertFalse(os.path.exists(f_solo_del))
            self.assertTrue(os.path.exists(f_dup_del_new))

            db = None
            gc.collect()

    def test_separate_deleted_retention_days_and_legacy_fallback(self):
        """version_deleted_retention_days seçeneğinin DELETED kayıtları için ayrı süre uyguladığını ve tanımsızken genel süreye düştüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "ret.db"))
            now = datetime.now()

            def _add(prof, sid, fname, days_ago, reason):
                ts = (now - timedelta(days=days_ago)).isoformat(timespec="seconds")
                v_path = VersionManager.build_version_file_path(
                    tmp_dir, prof, sid, ts.replace(":", "-").replace("T", "_"),
                    fname, fname, archive_reason=reason,
                )
                os.makedirs(os.path.dirname(v_path), exist_ok=True)
                with open(v_path, "wb") as fh:
                    fh.write(b"1234")
                db.log_file_version({
                    "session_id": sid,
                    "profile_name": prof,
                    "rule_target_dir": tmp_dir,
                    "target_folder": tmp_dir,
                    "relative_path": fname,
                    "file_name": fname,
                    "version_file_path": v_path,
                    "file_size_bytes": 4,
                    "backup_session_at": ts,
                    "archive_reason": reason,
                })
                return v_path

            # Senaryo 1: Genel=30 gün, Silinen=180 gün
            p1_upd_old = _add("P_Both", 1, "u_old.txt", 60, "UPDATED")
            p1_upd_new = _add("P_Both", 2, "u_new.txt", 10, "UPDATED")
            p1_del_mid = _add("P_Both", 3, "d_mid.txt", 60, "DELETED")
            p1_del_old = _add("P_Both", 4, "d_old.txt", 200, "DELETED")
            VersionManager.apply_profile_retention_policy(
                db, "P_Both", {"version_retention_days": 30, "version_deleted_retention_days": 180}
            )
            self.assertFalse(os.path.exists(p1_upd_old))
            self.assertTrue(os.path.exists(p1_upd_new))
            self.assertTrue(os.path.exists(p1_del_mid))
            self.assertFalse(os.path.exists(p1_del_old))

            # Senaryo 2: Yalnızca Silinen=45 gün (Genel sınırsız)
            p2_upd_old = _add("P_DelOnly", 1, "u_very_old.txt", 120, "UPDATED")
            p2_del_old = _add("P_DelOnly", 2, "d_old.txt", 60, "DELETED")
            p2_del_new = _add("P_DelOnly", 3, "d_new.txt", 15, "DELETED")
            VersionManager.apply_profile_retention_policy(
                db, "P_DelOnly", {"version_retention_days": None, "version_deleted_retention_days": 45}
            )
            self.assertTrue(os.path.exists(p2_upd_old))
            self.assertFalse(os.path.exists(p2_del_old))
            self.assertTrue(os.path.exists(p2_del_new))

            # Senaryo 3: Geriye dönük uyumluluk — yalnızca Genel=30 gün (Silinen boş)
            p3_upd_old = _add("P_Legacy", 1, "u_old.txt", 60, "UPDATED")
            p3_del_old = _add("P_Legacy", 2, "d_old.txt", 60, "DELETED")
            VersionManager.apply_profile_retention_policy(
                db, "P_Legacy", {"version_retention_days": 30}
            )
            self.assertFalse(os.path.exists(p3_upd_old))
            self.assertFalse(os.path.exists(p3_del_old))

            # Depolama özeti kontrolü
            summary_txt = VersionManager._build_policy_summary({
                "versioning_enabled": True,
                "version_retention_days": 30,
                "version_deleted_retention_days": 180,
            })
            self.assertIn("30 gün", summary_txt)
            self.assertIn("Silinen 180 gün", summary_txt)

            db.save_profile(
                "P_DelPolicyOnly",
                [{"source_path": [tmp_dir], "target_dir": tmp_dir}],
                options={"versioning_enabled": True, "version_deleted_retention_days": 90},
            )
            rows = VersionManager.get_storage_dashboard_rows(db)
            row_map = {r["profile_name"]: r for r in rows}
            self.assertTrue(row_map["P_DelPolicyOnly"]["has_policy_limits"])
            self.assertIn("Silinen 90 gün", row_map["P_DelPolicyOnly"]["policy_summary"])

            db = None
            gc.collect()

    def test_legacy_db_records_backward_compatibility(self):
        """Eski yol düzenindeki (_deleted öncesi) ve boş/NULL archive_reason'lı DB kayıtlarının kota, sorgu, geri yükleme ve temizlikte sorunsuz çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "legacy.db"))
            rule_root = os.path.join(tmp_dir, "Root")
            restore_out = os.path.join(tmp_dir, "RestoreOut")
            os.makedirs(rule_root, exist_ok=True)
            os.makedirs(restore_out, exist_ok=True)

            # Eski (legacy) yolda saklanan DELETED dosya (_deleted ara klasörü olmadan)
            legacy_del_path = os.path.join(
                rule_root, VERSION_FOLDER_NAME, "OldProf", "2025-05-01_10-00-00_S1", "sub", "legacy_del.txt"
            )
            os.makedirs(os.path.dirname(legacy_del_path), exist_ok=True)
            with open(legacy_del_path, "wb") as fh:
                fh.write(b"L" * 500)

            # Eski kayıt: archive_reason NULL olarak doğrudan DB'ye yazılır
            legacy_null_path = os.path.join(
                rule_root, VERSION_FOLDER_NAME, "OldProf", "2025-06-01_10-00-00_S2", "sub", "legacy_null.txt"
            )
            os.makedirs(os.path.dirname(legacy_null_path), exist_ok=True)
            with open(legacy_null_path, "wb") as fh:
                fh.write(b"N" * 500)

            with db.get_connection() as conn:
                conn.execute("""
                    INSERT INTO file_versions (
                        session_id, profile_name, rule_target_dir, target_folder,
                        relative_path, file_name, file_ext, version_file_path,
                        file_size_bytes, file_modified_at, backup_session_at,
                        archive_reason, is_deleted, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '')
                """, (
                    1, "OldProf", rule_root, os.path.join(rule_root, "sub"),
                    "sub\\legacy_del.txt", "legacy_del.txt", ".txt", legacy_del_path,
                    500, "", "2025-05-01T10:00:00", "DELETED",
                ))
                conn.execute("""
                    INSERT INTO file_versions (
                        session_id, profile_name, rule_target_dir, target_folder,
                        relative_path, file_name, file_ext, version_file_path,
                        file_size_bytes, file_modified_at, backup_session_at,
                        archive_reason, is_deleted, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 0, '')
                """, (
                    2, "OldProf", rule_root, os.path.join(rule_root, "sub"),
                    "sub\\legacy_null.txt", "legacy_null.txt", ".txt", legacy_null_path,
                    500, "", "2025-06-01T10:00:00",
                ))
                conn.commit()

            # Akıllı kota: NULL archive_reason UPDATED sayılır ve daha yeni olmasına rağmen legacy DELETED yerine ilk o silinir
            VersionManager._enforce_max_quota_bytes(db, "OldProf", max_quota_bytes=600)
            self.assertFalse(os.path.exists(legacy_null_path))
            self.assertTrue(os.path.exists(legacy_del_path))

            # Timeline sorgusu ve geri yükleme eski yoldaki DELETED dosyayı sorunsuz okur ve kopyalar
            timeline = VersionManager.get_file_version_timeline(db, "OldProf", "sub\\legacy_del.txt")
            self.assertEqual(len(timeline), 1)
            self.assertEqual(timeline[0]["archive_reason"], "DELETED")
            restored_cnt, failed_list = VersionManager.restore_version_entries_by_copy(
                db, timeline, custom_dest_root=restore_out, protect_current=False
            )
            self.assertEqual(restored_cnt, 1)
            self.assertEqual(failed_list, [])
            self.assertTrue(os.path.isfile(os.path.join(restore_out, "sub", "legacy_del.txt")))

            # Tarih bazlı silme eski yoldaki DELETED kaydı temizler ve _ib_versions kökünü korur
            del_cnt, freed_b, _ = VersionManager.delete_versions_before_date(
                db, "OldProf", "2026-01-01", reason_scope="DELETED"
            )
            self.assertEqual(del_cnt, 1)
            self.assertEqual(freed_b, 500)
            self.assertFalse(os.path.exists(legacy_del_path))
            self.assertTrue(os.path.isdir(os.path.join(rule_root, VERSION_FOLDER_NAME)))

            db = None
            gc.collect()


if __name__ == "__main__":
    unittest.main()
