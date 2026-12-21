import gc
import os
import tempfile
import types
import unittest
from unittest.mock import patch

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog
from ib_db.ib_database import BackupDatabase
from ib_core.ib_duplicate_finder import DuplicateFinder
from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
from ib_ui.explorer.ib_file_operations import MobileExplorerFileOpsMixin
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService
from ib_ui.reports.ib_properties_charts import PropertiesChartRenderer
from ib_core.ib_properties_export import PropertiesExporter
from ib_db.ib_report_queries import ReportQueryService
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin
from ib_core.ib_safety_utils import (
    SingleInstanceLock,
    atomic_copy_file,
    check_disk_space_for_tasks,
    cleanup_session_preview_dir,
    confirm_open_executable,
    get_session_preview_dir,
    is_circular_backup_path,
    is_dangerous_executable,
    is_windows_reserved_name,
    validate_windows_path_length,
)
from ib_core.ib_template_engine import TemplateEngine
from ib_core.ib_version_manager import VersionManager


class TestPaket1ASecurityAndRaceFixes(unittest.TestCase):
    """Paket 1A: Path Traversal, CSV enjeksiyonu, reparse/symlink ve MTP ZIP yarış durumu regresyon testleri."""

    def test_version_manager_blocks_path_traversal(self):
        """build_version_file_path ve restore_version_entries_by_copy metotlarının kök dışına kaçışı engellediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            rule_root = os.path.join(tmp_dir, "BackupRoot")
            custom_root = os.path.join(tmp_dir, "CustomRestore")
            os.makedirs(rule_root, exist_ok=True)
            os.makedirs(custom_root, exist_ok=True)

            with self.assertRaises(ValueError):
                VersionManager.build_version_file_path(
                    rule_root, "Prof", 1, "2026-11-22_12-00-00", "..\\..\\evil.txt", "evil.txt"
                )
            with self.assertRaises(ValueError):
                VersionManager.build_version_file_path(
                    rule_root, "Prof", 1, "2026-11-22_12-00-00", "C:\\Windows\\evil.txt", "evil.txt"
                )

            ver_src = os.path.join(tmp_dir, "archived_sample.txt")
            with open(ver_src, "w", encoding="utf-8") as fh:
                fh.write("secret")

            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            entries_custom = [{
                "can_restore": True,
                "source_copy_path": ver_src,
                "relative_path": "..\\outside.txt",
                "file_name": "outside.txt",
                "rule_target_dir": rule_root,
                "target_file_path": os.path.join(rule_root, "outside.txt"),
            }]
            cnt_c, failed_c = VersionManager.restore_version_entries_by_copy(
                db, entries_custom, custom_dest_root=custom_root, protect_current=False
            )
            self.assertEqual(cnt_c, 0)
            self.assertEqual(len(failed_c), 1)
            self.assertFalse(os.path.exists(os.path.join(tmp_dir, "outside.txt")))

            outside_target = os.path.join(tmp_dir, "escaped.txt")
            entries_orig = [{
                "can_restore": True,
                "source_copy_path": ver_src,
                "relative_path": "normal.txt",
                "file_name": "normal.txt",
                "rule_target_dir": rule_root,
                "target_file_path": outside_target,
            }]
            cnt_o, failed_o = VersionManager.restore_version_entries_by_copy(
                db, entries_orig, custom_dest_root=None, protect_current=False
            )
            self.assertEqual(cnt_o, 0)
            self.assertEqual(len(failed_o), 1)
            self.assertFalse(os.path.exists(outside_target))
            db = None
            gc.collect()

    def test_properties_exporter_sanitizes_csv_formula_injection(self):
        """CSV dışa aktarımında tehlikeli formül öneklerinin tek tırnakla etkisizleştirildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            csv_path = os.path.join(tmp_dir, "report.csv")
            stats = {
                "files": 2,
                "folders": 1,
                "bytes": 1024,
                "min_date": None,
                "max_date": None,
                "subfolders_map": {"+SubDir": {"files": 1, "bytes": 512}},
                "top_files": [(512, 1, "=cmd|' /C calc'!A0.txt", "@rel\\=evil.txt", "", "-")],
                "ext_stats": {".txt": {"count": 2, "bytes": 1024}},
            }
            PropertiesExporter.export_csv(csv_path, "=Title", "D:\\Root", stats)
            with open(csv_path, "r", encoding="utf-8-sig") as fh:
                content = fh.read()
            self.assertIn("'=Title", content)
            self.assertIn("'+SubDir", content)
            self.assertIn("'=cmd|' /C calc'!A0.txt", content)
            self.assertIn("'@rel\\=evil.txt", content)

    def test_reparse_point_skipped_in_deleted_scan(self):
        """detect_deleted_target_files metodunun symlink/reparse point olarak işaretlenen klasör ve dosyaları atladığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            normal_file = os.path.join(tmp_dir, "keep_me.txt")
            link_file = os.path.join(tmp_dir, "fake_link.txt")
            link_dir = os.path.join(tmp_dir, "fake_junction")
            os.makedirs(link_dir, exist_ok=True)
            inside_link = os.path.join(link_dir, "nested.txt")
            for p in (normal_file, link_file, inside_link):
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write("data")

            summary = BackupAnalyzer.create_empty_summary()
            rule = {"target_dir": tmp_dir, "include_mask": "*.*", "exclude_mask": "", "include_subfolders": True}
            opts = {"versioning_enabled": True, "version_protect_deleted": True}

            def _fake_reparse(path):
                norm = os.path.normcase(os.path.normpath(path))
                return norm in (
                    os.path.normcase(os.path.normpath(link_file)),
                    os.path.normcase(os.path.normpath(link_dir)),
                )

            with patch.object(BackupAnalyzer, "_is_reparse_or_symlink", side_effect=_fake_reparse):
                BackupAnalyzer.detect_deleted_target_files(rule, set(), summary, profile_options=opts)

            queued_names = [t["name"] for t in summary["tasks"]]
            self.assertEqual(queued_names, ["keep_me.txt"])

    def test_mtp_zip_staging_and_copy_wait_helpers(self):
        """MTP ZIP staging stabilizasyon ve hedef aktarım tamamlama yardımcılarının beklenen şekilde çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            f1 = os.path.join(tmp_dir, "a.txt")
            with open(f1, "w", encoding="utf-8") as fh:
                fh.write("hello world")
            self.assertTrue(
                MobileExplorerFileOpsMixin._wait_for_staging_stable(
                    tmp_dir, expected_count=1, timeout_sec=2.0, poll_interval=0.02, stable_rounds=2
                )
            )

            calls = {"n": 0}

            class _FakeMtpFolder:
                def Items(self):
                    calls["n"] += 1
                    if calls["n"] < 2:
                        return []
                    return [types.SimpleNamespace(Name="arsiv.zip", Size=2048)]

            ok = MobileExplorerFileOpsMixin._wait_for_mtp_copy_complete(
                _FakeMtpFolder(), "arsiv.zip", expected_size=2048, timeout_sec=2.0, poll_interval=0.02
            )
            self.assertTrue(ok)
            self.assertGreaterEqual(calls["n"], 2)

            class _EmptyMtpFolder:
                def Items(self):
                    return []

            timed_out = MobileExplorerFileOpsMixin._wait_for_mtp_copy_complete(
                _EmptyMtpFolder(), "missing.zip", expected_size=1024, timeout_sec=0.1, poll_interval=0.02
            )
            self.assertFalse(timed_out)


class TestPaket1BSafetyFixes(unittest.TestCase):
    """Paket 1B: Döngüsel yedekleme, boş disk alanı, atomik kopyalama, rezerve adlar ve uzun yol regresyon testleri."""

    def test_circular_backup_path_detection(self):
        """Aynı dizin ve alt dizin hedeflerinin döngüsel olarak yakalandığını, kardeş/farklı dizinlerin geçtiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src = os.path.join(tmp_dir, "Veriler")
            sub = os.path.join(src, "Yedek")
            sibling = os.path.join(tmp_dir, "Veriler_Yedek")
            self.assertTrue(is_circular_backup_path(src, src))
            self.assertTrue(is_circular_backup_path(src, sub))
            self.assertFalse(is_circular_backup_path(src, sibling))
            self.assertFalse(is_circular_backup_path("Dahili Depolama\\DCIM", src))

    def test_disk_space_check_detects_insufficient_drive(self):
        """Boş disk alanı planlanan boyut + güvenlik payının altındayken yetersiz sürücünün raporlandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_usage = types.SimpleNamespace(total=1000, used=900, free=100)
            with patch("ib_core.ib_safety_utils.shutil.disk_usage", return_value=fake_usage):
                low = check_disk_space_for_tasks([(tmp_dir, 200)], safety_margin=0.05)
                self.assertEqual(len(low), 1)
                self.assertEqual(low[0]["free_bytes"], 100)
                self.assertEqual(low[0]["required_bytes"], 210)

                ok = check_disk_space_for_tasks([(tmp_dir, 50)], safety_margin=0.05)
                self.assertEqual(ok, [])

    def test_atomic_copy_file_success_and_cleanup_on_mismatch(self):
        """atomic_copy_file fonksiyonunun başarılı kopyalamada hedefi oluşturduğunu ve boyut uyuşmazlığında geçici dosyayı sildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src = os.path.join(tmp_dir, "source.bin")
            dst = os.path.join(tmp_dir, "out", "target.bin")
            with open(src, "wb") as fh:
                fh.write(b"0123456789ABCDEF")

            atomic_copy_file(src, dst)
            self.assertTrue(os.path.isfile(dst))
            with open(dst, "rb") as fh:
                self.assertEqual(fh.read(), b"0123456789ABCDEF")

            dst_bad = os.path.join(tmp_dir, "out", "bad.bin")

            def _partial_copy(_s, tmp_p):
                with open(tmp_p, "wb") as fh:
                    fh.write(b"123")

            with patch("ib_core.ib_safety_utils.shutil.copy2", side_effect=_partial_copy):
                with self.assertRaises(IOError):
                    atomic_copy_file(src, dst_bad)
            self.assertFalse(os.path.exists(dst_bad))
            leftovers = [f for f in os.listdir(os.path.join(tmp_dir, "out")) if f.startswith(".ib_tmp_")]
            self.assertEqual(leftovers, [])

    def test_windows_reserved_names_and_long_path_validation(self):
        """Windows rezerve adlarının dosya işlemlerinde reddedildiğini, şablonda güvenli hale getirildiğini ve >260 yolun yakalandığını doğrular."""
        self.assertTrue(is_windows_reserved_name("CON"))
        self.assertTrue(is_windows_reserved_name("nul.txt"))
        self.assertTrue(is_windows_reserved_name("COM1.log"))
        self.assertFalse(is_windows_reserved_name("console.txt"))

        ok_res, _ = MobileExplorerFileOpsMixin._validate_entry_name("AUX.txt")
        self.assertFalse(ok_res)

        sanitized = TemplateEngine.sanitize_rel_path("2026/CON/NUL/normal")
        self.assertEqual(sanitized, os.path.join("2026", "_CON", "_NUL", "normal"))

        long_p = "C:\\" + ("a" * 265) + ".txt"
        ok_len, err_len = validate_windows_path_length(long_p)
        self.assertFalse(ok_len)
        self.assertIn("260", err_len)


class TestPaket1CAppAndPreviewSecurity(unittest.TestCase):
    """Paket 1C: Geçici önizleme klasörü temizliği, çalıştırılabilir dosya onayı ve tek örnek kilidi testleri."""

    def test_session_preview_dir_created_and_cleaned(self):
        """Oturuma özel önizleme klasörünün izole geçici dizinde oluşturulup temizlendiğini doğrular."""
        cleanup_session_preview_dir()
        with tempfile.TemporaryDirectory() as sandbox_root:
            fake_preview = os.path.join(sandbox_root, "ib_preview_isolated")

            def _fake_mkdtemp(prefix=""):
                os.makedirs(fake_preview, exist_ok=True)
                return fake_preview

            with patch("ib_core.ib_safety_utils.tempfile.mkdtemp", side_effect=_fake_mkdtemp):
                pdir = get_session_preview_dir()
                self.assertEqual(pdir, fake_preview)
                self.assertTrue(os.path.isdir(pdir))
                sample = os.path.join(pdir, "secret_photo.jpg")
                with open(sample, "wb") as fh:
                    fh.write(b"IMG")
                self.assertEqual(get_session_preview_dir(), pdir)
                cleanup_session_preview_dir()
                self.assertFalse(os.path.exists(pdir))

    def test_executable_open_requires_user_confirmation(self):
        """Tehlikeli uzantıların tespit edilip onay iptalinde engellendiğini, zararsız uzantıların doğrudan geçtiğini doğrular."""
        self.assertTrue(is_dangerous_executable("C:\\Downloads\\setup.exe"))
        self.assertTrue(is_dangerous_executable("script.PS1"))
        self.assertTrue(is_dangerous_executable("shortcut.lnk"))
        self.assertFalse(is_dangerous_executable("photo.jpg"))
        self.assertFalse(is_dangerous_executable("notes.txt"))

        with patch("ib_core.ib_safety_utils.messagebox.askyesno", return_value=False) as m_ask:
            self.assertFalse(confirm_open_executable("C:\\tmp\\run.bat"))
            self.assertEqual(m_ask.call_count, 1)
            self.assertTrue(confirm_open_executable("C:\\tmp\\readme.md"))
            self.assertEqual(m_ask.call_count, 1)

    def test_single_instance_lock_prevents_second_acquire(self):
        """Aynı mutex adıyla ikinci SingleInstanceLock örneğinin kilit alamadığını, serbest bırakılınca alabildiğini doğrular."""
        mutex_name = f"Local\\IB_Test_Mutex_{os.getpid()}"
        lock1 = SingleInstanceLock(mutex_name=mutex_name)
        lock2 = SingleInstanceLock(mutex_name=mutex_name)
        try:
            self.assertTrue(lock1.acquire())
            self.assertFalse(lock2.acquire())
            lock1.release()
            self.assertTrue(lock2.acquire())
        finally:
            lock1.release()
            lock2.release()


class TestPaket2ADatabaseOptimizations(unittest.TestCase):
    """Paket 2A: SQLite WAL modu, indeksler, N+1 profil sorgusu ve toplu dosya log yazımı regresyon testleri."""

    def test_database_wal_mode_and_indexes_created(self):
        """Veritabanı başlatıldığında WAL modunun ve performans indekslerinin oluşturulduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "opt.db"))
            with db.get_connection() as conn:
                j_mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
                idx_names = {
                    r[0] for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='index'"
                    ).fetchall()
                }
            self.assertEqual(j_mode, "wal")
            for expected_idx in (
                "idx_file_versions_session_del",
                "idx_backup_file_logs_session",
                "idx_backup_file_logs_status_size",
                "idx_profile_rules_profile_sort",
                "idx_backup_sessions_profile_start",
            ):
                self.assertIn(expected_idx, idx_names)
            db = None
            gc.collect()

    def test_profiles_batch_load_and_direct_lookup_by_name(self):
        """get_all_profiles ve get_profile_by_name metotlarının kuralları doğru sırayla döndürdüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "prof.db"))
            db.save_profile("Alpha", [
                {"source_path": ["C:", "A1"], "target_dir": "D:\\A1"},
                {"source_path": ["C:", "A2"], "target_dir": "D:\\A2"},
            ])
            db.save_profile("Beta", [
                {"source_path": ["C:", "B1"], "target_dir": "D:\\B1"},
            ])
            all_p = db.get_all_profiles()
            self.assertEqual([p["name"] for p in all_p], ["Alpha", "Beta"])
            self.assertEqual(len(all_p[0]["rules"]), 2)
            self.assertEqual(len(all_p[1]["rules"]), 1)

            single = db.get_profile_by_name("alpha")
            self.assertIsNotNone(single)
            self.assertEqual([r["target_dir"] for r in single["rules"]], ["D:\\A1", "D:\\A2"])
            self.assertIsNone(db.get_profile_by_name("NonExistent"))
            db = None
            gc.collect()

    def test_log_copied_files_batch_inserts_all_rows(self):
        """log_copied_files_batch metodunun çoklu dosya kaydını tek işlemde eksiksiz yazdığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch.db"))
            sid = db.start_backup_session("MANUAL", "", "Local", {"new_count": 30})
            entries = [
                ({"name": f"f_{i}.txt", "dest_folder": "D:\\Out", "size_bytes": 100 + i, "action": "NEW"}, "SUCCESS", "")
                for i in range(30)
            ]
            db.log_copied_files_batch(sid, entries)
            with db.get_connection() as conn:
                cnt = conn.execute("SELECT COUNT(*) FROM backup_file_logs WHERE session_id = ?", (sid,)).fetchone()[0]
            self.assertEqual(cnt, 30)
            db = None
            gc.collect()


class TestPaket2BVersionManagerFixes(unittest.TestCase):
    """Paket 2B: Versiyon silme tekilleştirmesi, SQLite IN parçalama ve sürüm klasörü filtresi testleri."""

    def test_delete_version_records_chunks_over_1200_ids(self):
        """1.200'den fazla versiyon kaydı silindiğinde 500'lük SQLite IN parçalamasıyla hatasız güncellendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "ver_chunk.db"))
            now_iso = "2026-11-20T10:00:00"
            rows = [
                (
                    1, "BulkProf", tmp_dir, tmp_dir, f"f_{i}.txt", f"f_{i}.txt", ".txt",
                    os.path.join(tmp_dir, "_ib_versions", f"f_{i}.txt"), 10, "", now_iso, "UPDATED",
                )
                for i in range(1205)
            ]
            with db.get_connection() as conn:
                conn.executemany("""
                    INSERT INTO file_versions (
                        session_id, profile_name, rule_target_dir, target_folder,
                        relative_path, file_name, file_ext, version_file_path,
                        file_size_bytes, file_modified_at, backup_session_at,
                        archive_reason, is_deleted, deleted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '')
                """, rows)
                conn.commit()

            deleted_cnt, freed_b = VersionManager.purge_all_versions_for_profile(db, "BulkProf")
            self.assertEqual(deleted_cnt, 1205)
            self.assertEqual(freed_b, 12050)
            with db.get_connection() as conn:
                rem = conn.execute("SELECT COUNT(*) FROM file_versions WHERE is_deleted = 0").fetchone()[0]
            self.assertEqual(rem, 0)
            db = None
            gc.collect()

    def test_backup_filter_delegates_version_folder_check(self):
        """is_folder_excluded metodunun _ib_versions ve .ib_versions klasörlerini VersionManager üzerinden dışladığını doğrular."""
        self.assertTrue(BackupAnalyzer.is_folder_excluded("_ib_versions", "_ib_versions", ""))
        self.assertTrue(BackupAnalyzer.is_folder_excluded("sub\\.ib_versions", ".ib_versions", ""))
        self.assertFalse(BackupAnalyzer.is_folder_excluded("sub\\normal_dir", "normal_dir", ""))


class TestPaket2CPerformanceAndCleanup(unittest.TestCase):
    """Paket 2C: DuplicateFinder <=64KB/seen_paths, ReportQueryService SQL GROUP BY/whitelist ve MTP EXT_METADATA testleri."""

    def test_duplicate_finder_deduplicates_overlapping_roots_and_skips_small_full_hash(self):
        """Örtüşen kök klasörlerde aynı dosyanın iki kez sayılmadığını ve <=64KB dosyalarda _full_hash çağrılmadığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            sub = os.path.join(tmp_dir, "Sub")
            os.makedirs(sub, exist_ok=True)
            f1 = os.path.join(sub, "a.txt")
            f2 = os.path.join(sub, "b.txt")
            f3 = os.path.join(tmp_dir, "unique.txt")
            for p, content in ((f1, b"SAME_CONTENT"), (f2, b"SAME_CONTENT"), (f3, b"UNIQUE_ONLY")):
                with open(p, "wb") as fh:
                    fh.write(content)

            with patch.object(DuplicateFinder, "_full_hash", side_effect=AssertionError("<=64KB için _full_hash çağrılmamalı")):
                groups, wasted = DuplicateFinder.find_duplicates([tmp_dir, sub])

            self.assertEqual(len(groups), 1)
            self.assertEqual(len(groups[0][2]), 2)
            self.assertEqual(wasted, len(b"SAME_CONTENT"))

    def test_report_queries_sql_group_by_and_whitelist(self):
        """ReportQueryService kategori, uzantı, yıl ve profil sağlık sorgularının SQL GROUP BY ve whitelist ile çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "rep.db"))
            db.save_profile("Foto", [{"source_path": ["C:", "Src"], "target_dir": "D:\\Dst"}])
            sid = db.start_backup_session("PROFILE", "Foto", "Local", {"new_count": 2}, device_type="DISK")
            db.log_copied_files_batch(sid, [
                ({"name": "a.jpg", "file_ext": ".jpg", "file_category": "Resim", "dest_folder": "D:\\Dst",
                  "size_bytes": 500, "source_modified_at": "2025-06-01 10:00", "action": "NEW"}, "SUCCESS", ""),
                ({"name": "b.jpg", "file_ext": ".jpg", "file_category": "Resim", "dest_folder": "D:\\Dst",
                  "size_bytes": 700, "source_modified_at": "", "action": "NEW"}, "SUCCESS", ""),
            ])
            db.finish_backup_session(sid, "COMPLETED", 2, 0, 1200)

            svc = ReportQueryService(db)
            self.assertEqual(svc._normalize_device_filter("INVALID; DROP TABLE"), "ALL")
            stats = svc.get_file_category_and_ext_stats(device_type_filter="DISK")
            self.assertEqual(stats["categories"][0]["category"], "Resim")
            self.assertEqual(stats["categories"][0]["bytes"], 1200)
            self.assertEqual(stats["extensions"][0]["ext"], ".jpg")

            years = svc.get_media_year_timeline(device_type_filter="DISK")
            self.assertTrue(any(y["year"] == "2025" and y["bytes"] == 500 for y in years))

            health = svc.get_profile_health_summary()
            self.assertEqual(len(health), 1)
            self.assertEqual(health[0]["run_count"], 1)
            self.assertEqual(health[0]["total_bytes"], 1200)
            db = None
            gc.collect()

    def test_mtp_ext_metadata_and_fast_local_scan(self):
        """MTPService EXT_METADATA eşlemesini ve BackupAnalyzer.scan_local_folder_fast taramasını doğrular."""
        self.assertEqual(MTPService.get_file_type(".mp4"), "Video")
        self.assertEqual(MTPService.get_file_icon(".mp4"), "🎬")
        self.assertEqual(MTPService.get_file_type(".unknown"), "Dosya")
        self.assertEqual(MTPService.get_file_icon(".unknown"), "📄")

        with tempfile.TemporaryDirectory() as tmp_dir:
            src = os.path.join(tmp_dir, "Src")
            dst = os.path.join(tmp_dir, "Dst")
            os.makedirs(os.path.join(src, ".git"), exist_ok=True)
            os.makedirs(dst, exist_ok=True)
            with open(os.path.join(src, "doc.txt"), "w", encoding="utf-8") as fh:
                fh.write("ok")
            with open(os.path.join(src, ".git", "HEAD"), "w", encoding="utf-8") as fh:
                fh.write("ref")

            summary = BackupAnalyzer.create_empty_summary()
            queue = []
            BackupAnalyzer.scan_local_folder_fast(
                src, ["C:", "Src"], dst, "", "*.*", "", summary, file_queue=queue
            )
            self.assertEqual([q[2] for q in queue], ["doc.txt"])


class TestPaket3AUISmoothness(unittest.TestCase):
    """Paket 3A: CopyProgressDialog kuyruk tabanlı UI güncellemesi, ölü parametre temizliği ve asenkron sürücü yenileme testleri."""

    def test_copy_dialog_resolve_local_dir_without_folder_cache_param(self):
        """_resolve_local_source_dir metodunun ölü folder_cache parametresi olmadan yerel yolu önbelleklediğini doğrular."""
        import inspect
        params = list(inspect.signature(CopyProgressDialog._resolve_local_source_dir).parameters.keys())
        self.assertEqual(params, ["self", "src_parts", "get_shell", "local_dir_cache"])

        dummy = types.SimpleNamespace(current_device=None)
        cache = {}
        with tempfile.TemporaryDirectory() as tmp_dir:
            drive, rest = os.path.splitdrive(tmp_dir)
            parts = tuple([drive] + [p for p in rest.split(os.sep) if p])
            resolved = CopyProgressDialog._resolve_local_source_dir(dummy, parts, lambda: None, cache)
            self.assertEqual(os.path.normpath(resolved), os.path.normpath(tmp_dir))
            self.assertIn(parts, cache)

    def test_copy_dialog_drain_ui_queue_batches_rows(self):
        """_drain_ui_queue metodunun kuyruktaki ROW ve STATUS mesajlarını sayaç ve tabloya topluca işlediğini doğrular."""
        import queue as _q

        inserted = []

        class _FakeWidget:
            def __init__(self):
                self.last_cfg = {}
                self.val = None

            def configure(self, **kw):
                self.last_cfg.update(kw)

            def set(self, v):
                self.val = v

        class _FakeTree:
            def insert(self, _p, _idx, values=()):
                rid = f"r{len(inserted)}"
                inserted.append(values)
                return rid

            def see(self, _rid):
                pass

        dummy = types.SimpleNamespace(
            _ui_queue=_q.Queue(),
            is_finished=False,
            copied_files_count=0,
            failed_files_count=0,
            copied_bytes_total=0,
            total_files_planned=2,
            total_bytes_planned=300,
            current_action_label=_FakeWidget(),
            progress_bar=_FakeWidget(),
            percent_label=_FakeWidget(),
            copied_count_label=_FakeWidget(),
            copied_size_label=_FakeWidget(),
            copied_tree=_FakeTree(),
            winfo_exists=lambda: True,
        )
        dummy._ui_queue.put(("STATUS", "Kopyalanıyor..."))
        dummy._ui_queue.put(("ROW", {"name": "a.txt", "size_bytes": 100, "size_str": "100 B", "action": "NEW", "dest_folder": "D:\\Out"}, True, ""))
        dummy._ui_queue.put(("ROW", {"name": "b.txt", "size_bytes": 200, "size_str": "200 B", "action": "UPDATED", "dest_folder": "D:\\Out"}, False, "Disk hatası"))

        CopyProgressDialog._drain_ui_queue(dummy, drain_all=True)
        self.assertEqual(dummy.copied_files_count, 1)
        self.assertEqual(dummy.failed_files_count, 1)
        self.assertEqual(dummy.copied_bytes_total, 100)
        self.assertEqual(len(inserted), 2)
        self.assertEqual(dummy.percent_label.last_cfg.get("text"), "%100")

    def test_refresh_drives_async_scan_schedules_apply(self):
        """refresh_drives(async_scan=True) çağrısının arka plan taraması yapıp sonucu after(0, ...) ile uyguladığını doğrular."""
        from threading import Event
        done = Event()
        applied = []

        class _DummyExplorer(MobileExplorerBrowserMixin):
            def set_status_text(self, _t):
                pass

            def update_idletasks(self):
                pass

            def after(self, _ms, fn):
                fn()
                done.set()

            def _apply_refreshed_drives(self, devices):
                applied.extend(devices)

        fake_devs = [{"type": "DISK", "name": "Local (C:)", "path": "C:\\"}]
        with patch("ib_ui.explorer.ib_explorer_browser.MTPService.get_available_drives", return_value=fake_devs):
            _DummyExplorer().refresh_drives(async_scan=True)
            self.assertTrue(done.wait(timeout=3.0))
        self.assertEqual(applied, fake_devs)


class TestPaket3BCommonHelpers(unittest.TestCase):
    """Paket 3B: ViewerBaseMixin ortak dosya yükleme ve fmt_num tekilleştirme regresyon testleri."""

    def test_viewer_base_mixin_loads_file_content_and_counts(self):
        """ViewerBaseMixin._load_file_content metodunun satır ve kelime sayılarını doğru hesapladığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            fp = os.path.join(tmp_dir, "sample.md")
            with open(fp, "w", encoding="utf-8") as fh:
                fh.write("# Baslik\nBir iki uc")
            dummy = types.SimpleNamespace(file_path=fp)
            ViewerBaseMixin._load_file_content(dummy)
            self.assertEqual(dummy.line_count, 2)
            self.assertEqual(dummy.word_count, 5)

    def test_fmt_num_shared_between_charts_and_exporter(self):
        """PropertiesChartRenderer.fmt_num ile PropertiesExporter.fmt_num fonksiyonlarının tekilleştirildiğini doğrular."""
        self.assertIs(PropertiesChartRenderer.fmt_num, PropertiesExporter.fmt_num)
        self.assertEqual(PropertiesChartRenderer.fmt_num(1234567), "1.234.567")


class TestPaket4AObservabilityAndDBVersion(unittest.TestCase):
    """Paket 4A: Merkezi RotatingFileHandler loglama ve SQLite user_version otomatik yedekleme testleri."""

    def test_logger_writes_to_rotating_file(self):
        """get_logger fonksiyonunun belirtilen geçici log dosyasına tekil kök handler ile kayıt yazdığını doğrular."""
        from ib_core.ib_logger import close_logger_handlers
        with tempfile.TemporaryDirectory() as tmp_dir:
            log_file = os.path.join(tmp_dir, "ib_test_app.log")
            logger_a = get_logger("ib_unit_test_a", log_path=log_file)
            logger_b = get_logger("ib_unit_test_b", log_path=log_file)
            try:
                self.assertEqual(logger_a.handlers, [])
                self.assertEqual(logger_b.handlers, [])
                self.assertIs(logger_a.parent, logger_b.parent)
                self.assertEqual(len(logger_a.parent.handlers), 1)
                logger_a.warning("Deneme uyari mesaji")
                logger_b.info("Ikinci modul mesaji")
                for h in logger_a.parent.handlers:
                    h.flush()
                self.assertTrue(os.path.isfile(log_file))
                with open(log_file, "r", encoding="utf-8") as fh:
                    content = fh.read()
                self.assertIn("Deneme uyari mesaji", content)
                self.assertIn("Ikinci modul mesaji", content)
                self.assertIn("[WARNING]", content)
            finally:
                close_logger_handlers(log_file)

    def test_paket_0a_centralized_safety_and_logger_helpers(self):
        """Paket 0A: get_app_data_dir, safe_normpath, normalize_rel_path, compute_file_sha256 ve safe_open_file testleri."""
        from ib_core.ib_logger import get_app_data_dir
        from ib_core.ib_safety_utils import (
            compute_file_sha256,
            is_dangerous_executable,
            normalize_rel_path,
            safe_normpath,
            safe_open_file,
        )
        with patch("ib_core.ib_logger._is_dir_writable", return_value=False), patch.dict(os.environ, {"LOCALAPPDATA": r"C:\FakeLocal"}, clear=False):
            self.assertEqual(get_app_data_dir(), os.path.join(r"C:\FakeLocal", "IntelligentBackup"))
        self.assertEqual(safe_normpath(""), "")
        self.assertEqual(safe_normpath("   "), "")
        self.assertEqual(normalize_rel_path("/a/b/c.txt"), r"a\b\c.txt")
        self.assertTrue(is_dangerous_executable("script.py"))
        self.assertTrue(is_dangerous_executable("doc.docm"))
        with tempfile.TemporaryDirectory() as tmp_dir:
            fp = os.path.join(tmp_dir, "demo.txt")
            with open(fp, "wb") as fh:
                fh.write(b"hello")
            digest = compute_file_sha256(fp)
            self.assertEqual(len(digest), 64)
            self.assertEqual(compute_file_sha256(fp, max_mb=0), "OVERSIZE")
            with patch("ib_core.ib_safety_utils.os.startfile") as m_start:
                self.assertTrue(safe_open_file(fp, show_errors=False))
                m_start.assert_called_once_with(os.path.normpath(fp))
            exe_fp = os.path.join(tmp_dir, "run.ps1")
            with open(exe_fp, "wb") as fh:
                fh.write(b"echo 1")
            with patch("ib_core.ib_safety_utils.messagebox.askyesno", return_value=False), patch("ib_core.ib_safety_utils.os.startfile") as m_start2:
                self.assertFalse(safe_open_file(exe_fp, show_errors=False))
                m_start2.assert_not_called()

    def test_database_schema_version_and_auto_backup_on_upgrade(self):
        """Eski user_version değerine sahip veritabanı yükseltilirken .v1.bak yedeğinin otomatik alındığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "upgrade.db")
            db = BackupDatabase(db_path=db_path)
            with db.get_connection() as conn:
                conn.execute("PRAGMA user_version = 1")
                conn.commit()

            db_upgraded = BackupDatabase(db_path=db_path)
            bak_path = f"{db_path}.v1.bak"
            self.assertTrue(os.path.isfile(bak_path))
            with db_upgraded.get_connection() as conn:
                ver = conn.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(ver, BackupDatabase.SCHEMA_VERSION)
            db_upgraded.optimize_database()
