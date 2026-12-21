"""Gelişmiş Arama ve FolderPropertiesDialog tekil dosya boyut/tarih/tür çözümleme testleri."""

from datetime import datetime
import os
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

from ib_core.ib_duplicate_finder import DuplicateFinder
from ib_core.ib_src_engine import SearchResultItem
from ib_ui.reports.ib_properties_dialog import FolderPropertiesDialog
from ib_ui.reports.ib_properties_tabs import PropertiesTabsMixin
from ib_ui.search.ib_src_actions import SearchActionsMixin


class _DummySearchActionsHost(SearchActionsMixin):
    """SearchActionsMixin.action_show_properties metodunu izole test etmek için sahte pencere."""

    def __init__(self, items):
        """Sahte sonuç paneli ve uygulama referansıyla host örneğini başlatır."""
        self.app = MagicMock()
        self.results_panel = MagicMock()
        self.results_panel.get_selected_items.return_value = list(items)


def _run_worker_in_memory(selected_items, base_local_path=""):
    """Pencere oluşturmadan FolderPropertiesDialog._scan_worker metodunu izole çalıştırır."""
    dlg = FolderPropertiesDialog.__new__(FolderPropertiesDialog)
    dlg.selected_items = list(selected_items)
    dlg.base_local_path = base_local_path
    dlg.parts_snapshot = []
    dlg.device_snapshot = None
    dlg.cancel_requested = False
    dlg.last_ui_update = 0.0
    dlg.local_scan_roots = []
    dlg.sim_cfg = {
        "label": "Varsayılan Maske",
        "include_mask": "*.*",
        "exclude_mask": "",
        "skip_dot": True,
        "skip_hidden": True,
    }
    captured = {}

    def _capture_progress(stats, force=False):
        if force:
            captured["stats"] = {
                **stats,
                "types": dict(stats["types"]),
                "type_bytes": dict(stats["type_bytes"]),
                "size_buckets": {k: list(v) for k, v in stats["size_buckets"].items()},
                "age_buckets": {k: list(v) for k, v in stats["age_buckets"].items()},
                "zero_byte_files": list(stats["zero_byte_files"]),
                "_local_scan_roots": list(dlg.local_scan_roots),
            }

    dlg._maybe_post_progress = _capture_progress
    with patch("ib_ui.reports.ib_properties_dialog.pythoncom"):
        dlg._scan_worker()
    return captured["stats"]


class TestPropertiesDialogFiles(unittest.TestCase):
    """Gelişmiş Arama'dan açılan Özellikler penceresinin tekil dosya metriklerini doğrulayan testler."""

    def test_search_action_show_properties_passes_full_file_metadata_and_scans_accurately(self):
        """5 dosyadan 3'ü 0 byte iken sadece 3 dosyanın 0 B sayıldığını ve toplam boyut/tarih/türün doğru hesaplandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            specs = [
                ("sample1.py", 929, time.time() - 3 * 86400),
                ("sample2.py", 3360, time.time() - 40 * 86400),
                ("sample3.py", 0, time.time() - 10 * 86400),
                ("sample4.py", 0, time.time() - 20 * 86400),
                ("sample5.py", 0, time.time() - 30 * 86400),
            ]
            search_items = []
            for fname, sz, mtime in specs:
                fpath = os.path.join(tmpdir, fname)
                with open(fpath, "wb") as fh:
                    fh.write(b"x" * sz)
                os.utime(fpath, (mtime, mtime))
                search_items.append(
                    SearchResultItem(
                        name=fname,
                        full_path=fpath,
                        parent_dir=tmpdir,
                        rel_dir=".\\",
                        rel_path=fname,
                        is_folder=False,
                        file_type="Dosya",
                        size_bytes=sz,
                        size_display=f"{sz} B",
                        mtime_ts=mtime,
                        date_display=datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M"),
                        ext=".py",
                    )
                )

            host = _DummySearchActionsHost(search_items)
            with patch("ib_ui.search.ib_src_actions.FolderPropertiesDialog") as mock_dlg:
                host.action_show_properties()
            mock_dlg.assert_called_once()
            passed_items = mock_dlg.call_args.args[2]
            passed_base = mock_dlg.call_args.kwargs["base_local_path_override"]
            self.assertEqual(passed_base, tmpdir)
            self.assertEqual(len(passed_items), 5)
            self.assertEqual(passed_items[0]["size_bytes"], 929)
            self.assertEqual(passed_items[1]["size_bytes"], 3360)
            self.assertEqual(passed_items[0]["type"], "Dosya")
            self.assertRegex(passed_items[0]["date"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

            stats = _run_worker_in_memory(passed_items, base_local_path=passed_base)
            self.assertEqual(stats["files"], 5)
            self.assertEqual(stats["bytes"], 929 + 3360)
            self.assertEqual(stats["zero_byte_count"], 3)
            self.assertEqual(
                [name for name, _rel in stats["zero_byte_files"]],
                ["sample3.py", "sample4.py", "sample5.py"],
            )
            self.assertEqual(stats["types"].get("Dosya"), 5)
            self.assertEqual(stats["type_bytes"].get("Dosya"), 929 + 3360)
            self.assertIsNotNone(stats["min_date"])
            self.assertIsNotNone(stats["max_date"])
            self.assertLess(stats["min_date"], stats["max_date"])
            self.assertEqual(sum(v[0] for v in stats["age_buckets"].values()), 5)

    def test_scan_worker_reads_local_stat_even_when_item_dict_lacks_size_and_date(self):
        """Sözlükte size/date/type yoksa bile yerel diskteki gerçek boyut, tarih ve uzantı türünün okunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            doc_path = os.path.join(tmpdir, "rapor.docx")
            empty_path = os.path.join(tmpdir, "bos.py")
            with open(doc_path, "wb") as fh:
                fh.write(b"a" * 2048)
            with open(empty_path, "wb") as fh:
                pass

            minimal_items = [
                {"name": "rapor.docx", "is_folder": False},
                {"name": "bos.py", "is_folder": False},
            ]
            stats = _run_worker_in_memory(minimal_items, base_local_path=tmpdir)
            self.assertEqual(stats["files"], 2)
            self.assertEqual(stats["bytes"], 2048)
            self.assertEqual(stats["zero_byte_count"], 1)
            self.assertEqual(stats["zero_byte_files"], [("bos.py", "bos.py")])
            self.assertEqual(stats["types"].get("Belge"), 1)
            self.assertEqual(stats["types"].get("Dosya"), 1)
            self.assertRegex(stats["min_date"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

    def test_resolve_file_metadata_multi_dir_and_turkish_date_fallback(self):
        """Farklı klasörlerden seçilen tüm dosyaların aktarıldığını ve diskte olmayan öğede boyut/tarih fallback'inin çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            dir_a = os.path.join(tmpdir, "A")
            dir_b = os.path.join(tmpdir, "B")
            os.makedirs(dir_a)
            os.makedirs(dir_b)
            f_a = os.path.join(dir_a, "a.py")
            f_b = os.path.join(dir_b, "b.py")
            with open(f_a, "wb") as fh:
                fh.write(b"1" * 100)
            with open(f_b, "wb") as fh:
                fh.write(b"2" * 200)

            now = time.time()
            items = [
                SearchResultItem("a.py", f_a, dir_a, "A", "A\\a.py", False, "Dosya", 100, "100 B", now, "-"),
                SearchResultItem("b.py", f_b, dir_b, "B", "B\\b.py", False, "Dosya", 200, "200 B", now, "-"),
            ]
            host = _DummySearchActionsHost(items)
            with patch("ib_ui.search.ib_src_actions.FolderPropertiesDialog") as mock_dlg:
                host.action_show_properties()
            passed_items = mock_dlg.call_args.args[2]
            self.assertEqual(mock_dlg.call_args.kwargs["base_local_path_override"], "")
            self.assertEqual(len(passed_items), 2)
            self.assertEqual(passed_items[0]["rel_path"], "A\\a.py")
            self.assertEqual(passed_items[1]["rel_path"], "B\\b.py")

        fsize, mtime_ts, d_str, rel_p, _full_p, ftype, in_hidden = FolderPropertiesDialog._resolve_file_item_metadata(
            {"name": "not.pdf", "is_folder": False, "size": "2 KB", "date": "24.11.2026 12:02", "type": "Belge"}
        )
        self.assertEqual(fsize, 2048)
        self.assertIsNotNone(mtime_ts)
        self.assertEqual(d_str, "2026-11-24 12:02")
        self.assertEqual(rel_p, "not.pdf")
        self.assertEqual(ftype, "Belge")
        self.assertFalse(in_hidden)

    def test_duplicate_scan_supports_selected_local_files_and_mixed_selection(self):
        """Seçili tekil yerel dosyaların ve karma klasör+dosya seçimlerinin çift dosya taramasında çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            sub_dir = os.path.join(tmpdir, "sub")
            os.makedirs(sub_dir)
            a1 = os.path.join(tmpdir, "a1.py")
            a2 = os.path.join(tmpdir, "a2.py")
            diff = os.path.join(tmpdir, "diff.py")
            empty1 = os.path.join(tmpdir, "empty1.py")
            empty2 = os.path.join(tmpdir, "empty2.py")
            a3 = os.path.join(sub_dir, "a3.py")

            same_payload = b"print('duplicate')\n" + (b"x" * (512 - 19))
            diff_payload = b"print('different')\n" + (b"y" * (512 - 19))
            with open(a1, "wb") as fh:
                fh.write(same_payload)
            with open(a2, "wb") as fh:
                fh.write(same_payload)
            with open(diff, "wb") as fh:
                fh.write(diff_payload)
            with open(empty1, "wb") as fh:
                pass
            with open(empty2, "wb") as fh:
                pass
            with open(a3, "wb") as fh:
                fh.write(same_payload)

            selected = [
                {"name": os.path.basename(p), "is_folder": False, "full_path": p}
                for p in (a1, a2, diff, empty1, empty2)
            ]
            stats = _run_worker_in_memory(selected, base_local_path=tmpdir)
            self.assertEqual(len(stats["_local_scan_roots"]), 5)

            groups, wasted = DuplicateFinder.find_duplicates(stats["_local_scan_roots"])
            self.assertEqual(len(groups), 1)
            self.assertEqual(wasted, 512)
            self.assertEqual(groups[0][1], 512)
            self.assertEqual(
                [os.path.normcase(p) for p in groups[0][2]],
                sorted([os.path.normcase(a1), os.path.normcase(a2)]),
            )

            mixed_groups, mixed_wasted = DuplicateFinder.find_duplicates([a1, sub_dir, a3])
            self.assertEqual(len(mixed_groups), 1)
            self.assertEqual(mixed_wasted, 512)
            self.assertEqual(
                [os.path.normcase(p) for p in mixed_groups[0][2]],
                sorted([os.path.normcase(a1), os.path.normcase(a3)]),
            )

    def test_start_duplicate_scan_handles_empty_and_single_file_roots(self):
        """Yerel kök yokken veya tek dosya seçiliyken tarama başlatılmayıp bilgilendirici mesaj yazıldığını doğrular."""
        class _FakeDupTab(PropertiesTabsMixin):
            def __init__(self, roots):
                self.local_scan_roots = roots
                self.dup_status_label = MagicMock()
                self.dup_scan_btn = MagicMock()
                self.dup_tree = MagicMock()
                self.dup_tree.get_children.return_value = []

        with patch("ib_ui.reports.ib_properties_tabs.Thread") as mock_thread:
            empty_host = _FakeDupTab([])
            empty_host._start_duplicate_scan()
            mock_thread.assert_not_called()
            empty_msg = empty_host.dup_status_label.configure.call_args.kwargs["text"]
            self.assertIn("yerel/USB klasör ve dosyalar", empty_msg)

            with tempfile.TemporaryDirectory() as tmpdir:
                single_f = os.path.join(tmpdir, "tek.py")
                with open(single_f, "wb") as fh:
                    fh.write(b"abc")
                single_host = _FakeDupTab([single_f])
                single_host._start_duplicate_scan()
                mock_thread.assert_not_called()
                single_msg = single_host.dup_status_label.configure.call_args.kwargs["text"]
                self.assertIn("en az 2 dosya veya bir klasör", single_msg)


if __name__ == "__main__":
    unittest.main()
