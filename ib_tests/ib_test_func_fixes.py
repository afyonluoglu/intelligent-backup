"""Paket 2B (Faz 2.4): 10 somut fonksiyonel hata düzeltmesi için izole regresyon testleri."""

import csv
import os
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from ib_tests.ib_test_helpers import destroy_tk_root


class TestPaket2BFunctionalFixes(unittest.TestCase):
    """Faz 2.4 kapsamında düzeltilen 10 fonksiyonel hatayı izole ortamda doğrulayan test paketi."""

    def test_1_mtp_open_python_editor_uses_correct_fetch_signature(self):
        """open_python_item_in_editor MTP yolunda MTPService.fetch_item_to_temp(device, parts, name, dir) çağırır."""
        from ib_editor import ib_py_editor_dialog
        from ib_editor import ib_py_menu_mixin

        captured = {}

        def _fake_fetch(dev, parts, fname, dest_dir):
            captured["args"] = (dev, parts, fname, dest_dir)
            fp = os.path.join(dest_dir, fname)
            with open(fp, "w", encoding="utf-8") as fh:
                fh.write("print(1)\n")
            return fp

        with tempfile.TemporaryDirectory() as tmp_dir:
            app = types.SimpleNamespace(
                current_device={"name": "Phone", "type": "MTP", "path": "::MTP"},
                current_folder_parts=["Internal", "Scripts"],
                current_folder_object=None,
                after=lambda _ms, fn: fn(),
                set_status_text=lambda _t: None,
            )
            with patch.object(ib_py_menu_mixin, "get_session_preview_dir", return_value=tmp_dir), \
                 patch.object(ib_py_menu_mixin.MTPService, "fetch_item_to_temp", side_effect=_fake_fetch), \
                 patch.object(ib_py_editor_dialog, "PyEditorDialog") as mock_dlg, \
                 patch.object(ib_py_menu_mixin.threading, "Thread", side_effect=lambda target, daemon=True: types.SimpleNamespace(start=target)):
                ok = ib_py_menu_mixin.open_python_item_in_editor(app, {"name": "demo.py", "is_folder": False})

            self.assertTrue(ok)
            self.assertEqual(captured["args"][0]["name"], "Phone")
            self.assertEqual(captured["args"][1], ["Internal", "Scripts"])
            self.assertEqual(captured["args"][2], "demo.py")
            self.assertEqual(captured["args"][3], tmp_dir)
            mock_dlg.assert_called_once()

    def test_2_sha256_badge_allows_digest_starting_with_50_and_handles_oversize(self):
        """SHA-256 özeti '50...' ile başladığında atlanmaz; OVERSIZE sentinel ayrı işlenir."""
        import ib_ui.restore.ib_version_diff_dialog as vdd

        lbl = MagicMock()
        dummy = types.SimpleNamespace(
            cmp={"is_new_only": False, "old_path": "a", "new_path": "b", "new_exists": True},
            hash_status_label=lbl,
            _compute_file_sha256=lambda p, max_mb=50: vdd.VersionDiffPreviewDialog._compute_file_sha256(dummy, p, max_mb),
            _apply_hash_badge_result=lambda *a: vdd.VersionDiffPreviewDialog._apply_hash_badge_result(dummy, *a),
        )
        with patch.object(vdd, "compute_file_sha256", side_effect=["50abc123", "50abc123"]):
            vdd.VersionDiffPreviewDialog._update_hash_badge(dummy)
        lbl.configure.assert_called_with(text="✅ İçerik Birebir Aynı (SHA-256)", text_color="#81c784")

        lbl.reset_mock()
        with patch.object(vdd, "compute_file_sha256", side_effect=["OVERSIZE", "abc"]):
            vdd.VersionDiffPreviewDialog._update_hash_badge(dummy)
        lbl.configure.assert_called_with(text="ℹ️ Büyük Dosya (SHA-256 atlandı)", text_color="#b0bec5")

    def test_3_catalog_sort_puts_versioned_files_first(self):
        """get_catalog_files_for_profile versiyonu olan dosyaları 0 versiyonlu dosyalardan önce sıralar."""
        from ib_db.ib_database import BackupDatabase
        from ib_core.ib_version_manager import VersionManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "cat.db"))
            sid = db.start_backup_session("PROFILE", "P1", "Disk", {"new_count": 2}, "DISK")
            db.log_copied_files_batch(sid, [
                ({"name": "no_ver.txt", "rel_path": "no_ver.txt", "dest_folder": tmp_dir, "rule_target_dir": tmp_dir, "size_bytes": 10, "copied_at": "2026-11-26T12:00:00"}, "SUCCESS", ""),
                ({"name": "has_ver.txt", "rel_path": "has_ver.txt", "dest_folder": tmp_dir, "rule_target_dir": tmp_dir, "size_bytes": 10, "copied_at": "2026-11-25T12:00:00"}, "SUCCESS", ""),
            ])
            db.log_file_version({
                "session_id": sid, "profile_name": "P1", "rule_target_dir": tmp_dir,
                "target_folder": tmp_dir, "relative_path": "has_ver.txt", "file_name": "has_ver.txt",
                "version_file_path": os.path.join(tmp_dir, "_ib_versions", "has_ver.txt"),
                "file_size_bytes": 10, "backup_session_at": "2026-11-25T12:00:00",
            })
            cat = VersionManager.get_catalog_files_for_profile(db, "P1")
            self.assertEqual([c["file_name"] for c in cat], ["has_ver.txt", "no_ver.txt"])

    def test_4_reports_exclude_deleted_from_new_and_growth(self):
        """Rapor sorguları DELETED kayıtlarını NEW veya pozitif disk büyümesine eklemez."""
        from ib_db.ib_database import BackupDatabase
        from ib_db.ib_report_queries import ReportQueryService

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "rep.db"))
            sid = db.start_backup_session("PROFILE", "P1", "Disk", {"new_count": 1}, "DISK")
            db.log_copied_files_batch(sid, [
                ({"name": "a.txt", "rel_path": "a.txt", "dest_folder": tmp_dir, "rule_target_dir": tmp_dir, "size_bytes": 100, "action": "NEW"}, "SUCCESS", ""),
                ({"name": "old.txt", "rel_path": "old.txt", "dest_folder": tmp_dir, "rule_target_dir": tmp_dir, "size_bytes": 500, "action": "DELETED"}, "SUCCESS", ""),
            ])
            rq = ReportQueryService(db)
            kpi = rq.get_kpi_overview()
            self.assertEqual(kpi["net_disk_growth_bytes"], 100)
            flows = rq.get_source_to_target_flow_matrix()
            self.assertEqual(flows[0]["new_count"], 1)
            self.assertEqual(flows[0]["deleted_count"], 1)
            self.assertEqual(flows[0]["net_delta_bytes"], 100)

    def test_5_treeview_open_prefers_focus_over_selection(self):
        """on_folder_expanded ve on_node_expand odaklanan (focus) düğümü seçili düğüme tercih eder."""
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
        from ib_ui.dialogs.ib_phone_picker_dialog import PhoneFolderPickerDialog

        expanded_ids = []
        fake_tree = MagicMock()
        fake_tree.focus.return_value = "focused_node"
        fake_tree.selection.return_value = ("selected_node",)
        fake_tree.get_children.side_effect = lambda nid: (expanded_ids.append(nid) or [])

        dummy_exp = types.SimpleNamespace(folder_tree=fake_tree)
        MobileExplorerBrowserMixin.on_folder_expanded(dummy_exp, None)
        dummy_pick = types.SimpleNamespace(picker_tree=fake_tree)
        PhoneFolderPickerDialog.on_node_expand(dummy_pick, None)
        self.assertEqual(expanded_ids, ["focused_node", "focused_node"])

    def test_6_markdown_toc_packs_before_doc_wrap(self):
        """MarkdownViewerDialog.toggle_toc paneli doc_wrap öncesine pack eder."""
        from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

        toc_frame = MagicMock()
        doc_wrap = MagicMock()
        dummy = types.SimpleNamespace(
            toc_visible=False, toc_frame=toc_frame, doc_wrap=doc_wrap, toc_btn=MagicMock()
        )
        MarkdownViewerDialog.toggle_toc(dummy)
        toc_frame.pack.assert_called_once_with(side="left", fill="y", padx=(0, 6), before=doc_wrap)

    def test_7_csv_duplicate_columns_aligned(self):
        """export_csv çift dosya başlık ve satır sütunlarını birebir hizalar."""
        from ib_core.ib_properties_export import PropertiesExporter

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_csv = os.path.join(tmp_dir, "out.csv")
            stats = {"files": 2, "folders": 0, "bytes": 200, "subfolders_map": {}, "top_files": [], "ext_stats": {}}
            PropertiesExporter.export_csv(
                out_csv, "Test", tmp_dir, stats,
                duplicate_groups=[("abcd1234", 100, ["a.txt", "b.txt"])], wasted_bytes=100
            )
            with open(out_csv, "r", encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.reader(fh, delimiter=";"))
            hdr_idx = next(i for i, r in enumerate(rows) if r and r[0] == "Çift Dosyalar")
            self.assertEqual(rows[hdr_idx][2], "Dosya Yolu")
            self.assertEqual(rows[hdr_idx][3], "Boyut")
            self.assertEqual(rows[hdr_idx + 1][2], "a.txt")
            self.assertIn("100", rows[hdr_idx + 1][3])

    def test_8_altgr_and_triple_quote_auto_pair(self):
        """_on_auto_pair_key Türkçe Q AltGr (Ctrl+Alt) '[' karakterini ve üçlü tırnak '\"\"\"' çiftini doğru işler."""
        import tkinter as tk
        from ib_editor.ib_py_editor_ops import PyEditorOpsMixin

        root = tk.Tk()
        root.withdraw()
        try:
            txt = tk.Text(root)
            dummy = types.SimpleNamespace(
                read_only=False, code_text=txt, _update_cursor_status=lambda: None
            )
            ev_altgr = types.SimpleNamespace(state=0x4 | 0x20000, char="[")
            res = PyEditorOpsMixin._on_auto_pair_key(dummy, ev_altgr)
            self.assertEqual(res, "break")
            self.assertEqual(txt.get("1.0", "end-1c"), "[]")

            txt.delete("1.0", "end")
            txt.insert("1.0", '""')
            txt.mark_set("insert", "1.2")
            ev_q3 = types.SimpleNamespace(state=0, char='"')
            res3 = PyEditorOpsMixin._on_auto_pair_key(dummy, ev_q3)
            self.assertEqual(res3, "break")
            self.assertEqual(txt.get("1.0", "end-1c"), '""""""')
            self.assertEqual(txt.index("insert"), "1.3")
        finally:
            destroy_tk_root(root)

    def test_9_zero_byte_truncated_file_is_updated_not_skipped(self):
        """0 bayta kesilen yerel dosya classify_target_status tarafından UPDATED olarak işaretlenir."""
        from ib_core.ib_backup_engine import BackupAnalyzer

        with tempfile.TemporaryDirectory() as tmp_dir:
            tgt = os.path.join(tmp_dir, "doc.txt")
            with open(tgt, "wb") as fh:
                fh.write(b"x" * 100)
            src_item = types.SimpleNamespace(Name="doc.txt", Size=0, IsFileSystem=True, ModifyDate=None)
            status, sz = BackupAnalyzer.classify_target_status(src_item, None, tgt)
            self.assertEqual(status, "UPDATED")
            self.assertEqual(sz, 0)

    def test_10_corrupt_timestamp_does_not_crash(self):
        """_safe_fromtimestamp bozuk/taşmış zaman damgalarında çökmeden fallback döndürür."""
        from ib_core.ib_backup_engine import BackupAnalyzer

        self.assertIsNone(BackupAnalyzer._safe_fromtimestamp(-999999999999, None))
        self.assertIsNone(BackupAnalyzer._safe_fromtimestamp(1e20, None))
        self.assertEqual(BackupAnalyzer._safe_fromtimestamp("bad", "fb"), "fb")


class TestPaket3APerformanceOptimizations(unittest.TestCase):
    """Paket 3A (Faz 3.1): IOCTL önbelleği, tek-geçiş meta veri, şablon önbelleği ve toplu sürüm yazımı testleri."""

    def test_is_usb_drive_caches_per_letter(self):
        """MTPService.is_usb_drive aynı sürücü harfi için Win32 çağrısını önbellekler."""
        from ib_core import ib_mtp_service
        from ib_core.ib_mtp_service import MTPService

        MTPService.clear_usb_drive_cache()
        fake_k32 = MagicMock()
        fake_k32.GetDriveTypeW.return_value = 2
        with patch.object(ib_mtp_service, "_get_typed_kernel32", return_value=fake_k32):
            self.assertTrue(MTPService.is_usb_drive("E:\\"))
            self.assertTrue(MTPService.is_usb_drive("E:\\folder\\a.txt"))
            self.assertEqual(fake_k32.GetDriveTypeW.call_count, 1)
        MTPService.clear_usb_drive_cache()

    def test_local_proxy_fast_metadata_avoids_disk_syscalls(self):
        """Yerel proxy öğesi için extract_item_size_bytes, extract_item_mtime ve _file_attrs ekstra I/O yapmaz."""
        from ib_core.ib_backup_filters import BackupFilterMixin
        from ib_core.ib_mtp_service import MTPService

        proxy = types.SimpleNamespace(
            Name="empty.txt", Path=r"C:\nonexistent\empty.txt", Size=0,
            IsFileSystem=True, _is_local_proxy=True, _mtime_ts=1700000000.0, _file_attrs=0x2,
        )
        with patch("os.path.getsize", side_effect=AssertionError("getsize çağrılmamalı")), \
             patch("os.path.getmtime", side_effect=AssertionError("getmtime çağrılmamalı")):
            self.assertEqual(MTPService.extract_item_size_bytes(proxy), 0)
            self.assertEqual(MTPService.extract_item_mtime(proxy), 1700000000.0)
        self.assertFalse(BackupFilterMixin.matches_advanced_filters(proxy, None, {"skip_hidden_system": True}))

    def test_template_engine_caches_user_and_hostname(self):
        """TemplateEngine.build_context getpass.getuser() ve socket.gethostname() değerlerini önbellekler."""
        from ib_core import ib_template_engine
        from ib_core.ib_template_engine import TemplateEngine

        if hasattr(TemplateEngine, "_cached_user_pc"):
            delattr(TemplateEngine, "_cached_user_pc")
        with patch.object(ib_template_engine.getpass, "getuser", return_value="tester") as m_user, \
             patch.object(ib_template_engine.socket, "gethostname", return_value="TESTPC") as m_pc:
            c1 = TemplateEngine.build_context("a.jpg")
            c2 = TemplateEngine.build_context("b.jpg")
        self.assertEqual((c1["user"], c1["pc"]), ("tester", "TESTPC"))
        self.assertEqual((c2["user"], c2["pc"]), ("tester", "TESTPC"))
        self.assertEqual(m_user.call_count, 1)
        self.assertEqual(m_pc.call_count, 1)
        delattr(TemplateEngine, "_cached_user_pc")

    def test_log_file_versions_batch_inserts_multiple_records(self):
        """BackupDatabase.log_file_versions_batch birden fazla sürüm kaydını tek işlemde yazar."""
        from ib_db.ib_database import BackupDatabase

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "vbatch.db"))
            recs = [
                {
                    "session_id": 1, "profile_name": "P1", "rule_target_dir": tmp_dir,
                    "target_folder": tmp_dir, "relative_path": f"f{i}.txt", "file_name": f"f{i}.txt",
                    "version_file_path": os.path.join(tmp_dir, "_ib_versions", f"f{i}.txt"),
                    "file_size_bytes": 10 * i,
                }
                for i in (1, 2, 3)
            ]
            db.log_file_versions_batch(recs)
            with db.get_connection() as conn:
                cnt = conn.execute("SELECT COUNT(*) FROM file_versions").fetchone()[0]
            self.assertEqual(cnt, 3)


class TestFaz32DatabaseAndQueryOptimizations(unittest.TestCase):
    """Faz 3.2: PRAGMA synchronous=NORMAL, yeni indeksler, tek-seferlik migrasyon, save_profile ID koruma, LEFT JOIN, GROUP BY ve dirty-check testleri."""

    def test_db_synchronous_normal_indexes_and_skip_migration_when_current(self):
        """get_connection synchronous=NORMAL uygular, yeni indeksler oluşur ve güncel şemada migrasyon atlanır."""
        from ib_db.ib_database import BackupDatabase

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "opt.db")
            db = BackupDatabase(db_path=db_path)
            with db.get_connection() as conn:
                sync_val = conn.execute("PRAGMA synchronous").fetchone()[0]
                self.assertEqual(int(sync_val), 1)  # 1 = NORMAL
                idx_names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()}
            self.assertIn("idx_backup_sessions_device_type", idx_names)
            self.assertIn("idx_file_versions_del_prof_date", idx_names)

            with patch.object(BackupDatabase, "_ensure_columns", side_effect=AssertionError("Güncel şemada çağrılmamalı")):
                BackupDatabase(db_path=db_path)

    def test_save_profile_preserves_rule_ids_and_handles_duplicate_name(self):
        """save_profile mevcut kural kimliklerini (id) korur ve isim çakışmasında açıklayıcı ValueError verir."""
        from ib_db.ib_database import BackupDatabase

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "prof.db"))
            db.save_profile("P1", [{"source_path": ["C:", "a"], "target_dir": tmp_dir}])
            p1 = db.get_profile_by_name("P1")
            orig_rule_id = p1["rules"][0]["id"]

            p1["rules"][0]["include_mask"] = "*.jpg"
            db.save_profile("P1", p1["rules"], original_name="P1")
            p1_after = db.get_profile_by_name("P1")
            self.assertEqual(p1_after["rules"][0]["id"], orig_rule_id)
            self.assertEqual(p1_after["rules"][0]["include_mask"], "*.jpg")

            db.save_profile("P2", [{"source_path": ["C:", "b"], "target_dir": tmp_dir}])
            with self.assertRaises(ValueError):
                db.save_profile("P1", p1_after["rules"], original_name="P2")

    def test_left_join_sessions_and_sql_group_by_reports(self):
        """get_profile_backup_sessions (LEFT JOIN) ve SQL GROUP BY rapor sorguları doğru toplamları döndürür."""
        from ib_db.ib_database import BackupDatabase
        from ib_db.ib_report_queries import ReportQueryService
        from ib_core.ib_version_manager import VersionManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "join.db"))
            sid = db.start_backup_session("PROFILE", "P1", "Disk", {"new_count": 1}, "DISK")
            db.finish_backup_session(sid, "COMPLETED", 1, 0, 250)
            db.log_copied_files_batch(sid, [
                ({"name": "a.txt", "rel_path": "a.txt", "source_folder": "C:\\Src", "source_type": "DISK",
                  "dest_folder": tmp_dir, "rule_target_dir": tmp_dir, "size_bytes": 250, "action": "NEW"}, "SUCCESS", ""),
            ])
            db.log_file_version({
                "session_id": sid, "profile_name": "P1", "rule_target_dir": tmp_dir,
                "target_folder": tmp_dir, "relative_path": "a.txt", "file_name": "a.txt",
                "version_file_path": os.path.join(tmp_dir, "_ib_versions", "a.txt"), "file_size_bytes": 120,
            })
            sessions = VersionManager.get_profile_backup_sessions(db, "P1")
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["archived_versions_count"], 1)
            self.assertEqual(sessions[0]["archived_versions_bytes"], 120)

            rq = ReportQueryService(db)
            freshness = rq.get_target_drive_freshness_and_contribution()
            self.assertEqual(freshness[0]["total_bytes"], 250)
            self.assertEqual(freshness[0]["net_delta_bytes"], 250)

    def test_treeview_column_widths_dirty_check_skips_unchanged_writes(self):
        """bind_treeview_column_widths genişlik değişmediyse db.set_setting çağırmaz."""
        from ib_ui.explorer.ib_window_utils import bind_treeview_column_widths

        bound_cb = {}
        fake_tree = MagicMock()
        fake_tree.cget.side_effect = lambda k: ("a", "b") if k == "columns" else "headings"
        fake_tree.column.side_effect = lambda cid, opt=None, **kw: 100 if opt == "width" else None
        fake_tree.bind.side_effect = lambda ev, fn, add=None: bound_cb.__setitem__(ev, fn)

        fake_db = MagicMock()
        fake_db.get_setting.return_value = '{"a": 100, "b": 100}'
        bind_treeview_column_widths(fake_tree, fake_db, "k1")
        bound_cb["<ButtonRelease-1>"](None)
        fake_db.set_setting.assert_not_called()

        fake_tree.column.side_effect = lambda cid, opt=None, **kw: 150 if (cid == "a" and opt == "width") else (100 if opt == "width" else None)
        bound_cb["<ButtonRelease-1>"](None)
        fake_db.set_setting.assert_called_once()


class TestPaket3BUIAndViewerOptimizations(unittest.TestCase):
    """Paket 3B (Faz 3.3): Markdown doğrudan renklendirme/tag temizliği, sınırlı runner kuyruğu, timeout wait, O(1) arama ve diff paylaşımı."""

    def test_markdown_renderer_cleans_dynamic_tags_and_highlights_without_temp_text(self):
        """render_markdown_into_text geçici tk.Text oluşturmadan Python bloğunu boyar ve eski md_dyn/md_box tag'larını temizler."""
        import tkinter as tk
        import ib_ui.viewers.ib_markdown_renderer as mdr

        root = tk.Tk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            tb.tag_configure("md_lnk_99", foreground="blue")
            tb.tag_configure("md_box_99", background="gray")
            md = "```python\ndef foo():\n    return 42\n```\n"
            with patch.object(mdr.tk, "Text", side_effect=AssertionError("Geçici tk.Text oluşturulmamalı")):
                mdr.render_markdown_to_text(tb, md)
            self.assertNotIn("md_lnk_99", tb.tag_names())
            self.assertNotIn("md_box_99", tb.tag_names())
            self.assertTrue(len(tb.tag_ranges("py_keyword")) > 0)
        finally:
            destroy_tk_root(root)

    def test_runner_queue_has_maxsize_and_clear_output_deletes_tb_link_tags(self):
        """PythonCodeRunner kuyruğu üst sınırlıdır ve clear_output dinamik tb_link_* tag'larını temizler."""
        import tkinter as tk
        from ib_editor.ib_py_runner import PyConsolePanel, PythonCodeRunner

        runner = PythonCodeRunner()
        self.assertGreater(runner.output_queue.maxsize, 0)

        root = tk.Tk()
        root.withdraw()
        try:
            txt = tk.Text(root)
            txt.tag_configure("tb_link_1", underline=True)
            dummy = types.SimpleNamespace(console_text=txt, _tb_link_counter=1)
            PyConsolePanel.clear_output(dummy)
            self.assertNotIn("tb_link_1", txt.tag_names())
            self.assertEqual(dummy._tb_link_counter, 0)
        finally:
            destroy_tk_root(root)

    def test_formatter_timeout_calls_proc_wait(self):
        """run_external_formatter zaman aşımında proc.kill() sonrası proc.wait() çağırır."""
        import subprocess
        import ib_editor.ib_py_formatter as fmt

        fake_proc = MagicMock()
        fake_proc.communicate.side_effect = subprocess.TimeoutExpired(cmd=["ruff"], timeout=1)
        with patch.object(fmt.subprocess, "Popen", return_value=fake_proc):
            res = fmt.run_external_formatter("ruff", "ruff", "x=1\n", timeout_sec=1)
        self.assertFalse(res["ok"])
        fake_proc.kill.assert_called_once()
        fake_proc.wait.assert_called_once()

    def test_reverse_id_lookup_o1_in_restore_tabs_and_analysis_dialog(self):
        """_find_session_row_id_for_item ve _find_row_id_for_item ters sözlükten O(1) satır kimliği döndürür."""
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
        from ib_ui.restore.ib_restore_tabs import RestoreTabsMixin

        item = {"name": "a.py"}
        d1 = types.SimpleNamespace(session_items_map={}, _session_item_id_to_rid={id(item): "row42"})
        self.assertEqual(RestoreTabsMixin._find_session_row_id_for_item(d1, item), "row42")

        d2 = types.SimpleNamespace(_row_item_map={}, _item_id_to_rid={id(item): "row99"})
        self.assertEqual(AnalysisCategoryDialog._find_row_id_for_item(d2, item), "row99")


class TestPaket4ADeduplicationAndCleanup(unittest.TestCase):
    """Paket 4A (Faz 4.1 + 4.2): Ortak yardımcılar, JSON ayarları, viewer arama ve ölü kod temizliği testleri."""

    def test_resolve_app_local_file_path_and_json_settings(self):
        """resolve_app_local_file_path yerel/USB yolunu çözümler; get/set_json_setting tip güvenli çalışır."""
        from ib_db.ib_database import BackupDatabase
        from ib_core.ib_safety_utils import resolve_app_local_file_path

        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_app = types.SimpleNamespace(
                current_device={"type": "DISK", "path": tmp_dir},
                current_folder_object=types.SimpleNamespace(Self=types.SimpleNamespace(Path=tmp_dir)),
                current_folder_parts=["Disk"],
            )
            self.assertEqual(resolve_app_local_file_path(fake_app, "demo.py"), os.path.join(tmp_dir, "demo.py"))
            self.assertIsNone(resolve_app_local_file_path(fake_app, "demo.py", device={"type": "MTP"}))

            db = BackupDatabase(db_path=os.path.join(tmp_dir, "js.db"))
            db.set_json_setting("k_list", [1, 2], list, list)
            self.assertEqual(db.get_json_setting("k_list", list, list), [1, 2])
            self.assertEqual(db.get_json_setting("k_list", dict, dict), {})

    def test_viewer_common_search_and_dead_parse_mask_removed(self):
        """ib_viewer_common arama eşleşmesi/adım hesaplar ve ölü parse_mask_list kaldırılmıştır."""
        import tkinter as tk
        from ib_core.ib_backup_filters import BackupFilterMixin
        from ib_ui.viewers.ib_viewer_common import highlight_text_search_matches, step_search_match_index

        self.assertFalse(hasattr(BackupFilterMixin, "parse_mask_list"))
        self.assertEqual(step_search_match_index(-1, 3, 1), 0)
        self.assertEqual(step_search_match_index(0, 3, -1), 2)

        root = tk.Tk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            tb.insert("1.0", "alpha beta alpha")
            matches = highlight_text_search_matches(tb, "alpha")
            self.assertEqual(len(matches), 2)
        finally:
            destroy_tk_root(root)


class TestPaket4BAuditThreadAndTheme(unittest.TestCase):
    """Paket 4B (Faz 4.3 + 4.4): threading.Event iptal bayrağı, genişletilmiş tema ve BackupCopyEngine._resolve_task_source testleri."""

    def test_copy_dialog_cancel_requested_uses_threading_event(self):
        """CopyProgressDialog.cancel_requested özelliği threading.Event üzerinde çalışır."""
        from threading import Event
        from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog

        class _FakeDlg:
            cancel_requested = CopyProgressDialog.cancel_requested
            def __init__(self):
                self._cancel_event = Event()

        d = _FakeDlg()
        self.assertFalse(d.cancel_requested)
        d.cancel_requested = True
        self.assertTrue(d._cancel_event.is_set())
        self.assertTrue(d.cancel_requested)
        d.cancel_requested = False
        self.assertFalse(d._cancel_event.is_set())

    def test_apply_theme_updates_bookmarks_tabs_preview_and_status(self):
        """apply_theme_to_app bookmarks_bar, tabs_bar, preview_pane ve status_label bileşenlerini günceller."""
        from ib_ui.explorer.ib_theme import apply_theme_to_app

        app = types.SimpleNamespace(
            bookmarks_bar=MagicMock(),
            tabs_bar=MagicMock(),
            preview_pane=MagicMock(),
            status_label=MagicMock(),
        )
        theme = apply_theme_to_app(app, "dark")
        app.bookmarks_bar.configure.assert_called_with(fg_color=theme["bg_surface"])
        app.tabs_bar.configure.assert_called_with(fg_color=theme["bg_surface"])
        app.preview_pane.configure.assert_called_with(fg_color=theme["bg_surface"])
        app.status_label.configure.assert_called_with(text_color=theme["text_muted"])

    def test_copy_engine_resolve_task_source_local(self):
        """BackupCopyEngine._resolve_task_source yerel dosyayı çözümler ve eksik dosyada FileNotFoundError fırlatır."""
        from ib_core.ib_copy_engine import BackupCopyEngine

        with tempfile.TemporaryDirectory() as tmp_dir:
            fp = os.path.join(tmp_dir, "ok.txt")
            with open(fp, "w", encoding="utf-8") as fh:
                fh.write("hi")
            with patch.object(BackupCopyEngine, "resolve_local_source_dir", return_value=tmp_dir):
                ldir, sfp, sit = BackupCopyEngine._resolve_task_source(
                    {"source_type": "DISK"}, (tmp_dir,), "ok.txt", lambda: None, {}, {}, {}, None
                )
                self.assertEqual((ldir, sfp, sit), (tmp_dir, fp, None))
                with self.assertRaises(FileNotFoundError):
                    BackupCopyEngine._resolve_task_source(
                        {"source_type": "DISK"}, (tmp_dir,), "missing.txt", lambda: None, {}, {}, {}, None
                    )

    def test_refresh_drives_preserves_open_folder_when_device_still_available(self):
        """Yenile sonrası aktif cihaz hâlâ bağlıysa yalnızca cihaz listesi güncellenir; sol/sağ tablo resetlenmez."""
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin

        class _FakeVar:
            def __init__(self, val):
                self._v = val
            def get(self):
                return self._v
            def set(self, val):
                self._v = val

        class _FakeCombo:
            def __init__(self, var):
                self.values = []
                self._var = var
            def configure(self, values=None, **_kw):
                if values is not None:
                    self.values = list(values)
            def set(self, val):
                self._var.set(val)

        dev_c = {"type": "DISK", "name": "Local Disk (C:)", "path": "C:\\"}
        dev_e = {"type": "USB", "name": "USB Drive (E:)", "path": "E:\\"}
        drive_var = _FakeVar("[DISK] Local Disk (C:)")
        dummy = types.SimpleNamespace(
            device_list=[dev_c], current_device=dev_c,
            current_folder_parts=["Local Disk (C:)", "Projects"],
            drive_var=drive_var, drive_combo=_FakeCombo(drive_var),
            status_msg="", on_device_selected=MagicMock(),
            set_status_text=lambda msg: setattr(dummy, "status_msg", msg),
        )
        MobileExplorerBrowserMixin._apply_refreshed_drives(dummy, [dev_c, dev_e])
        self.assertEqual(dummy.drive_combo.values, ["[DISK] Local Disk (C:)", "[USB] USB Drive (E:)"])
        dummy.on_device_selected.assert_not_called()

        dummy.drive_var.set("[USB] USB Drive (E:)")
        dummy.current_device = dev_e
        MobileExplorerBrowserMixin._apply_refreshed_drives(dummy, [dev_c])
        dummy.on_device_selected.assert_called_once_with("[DISK] Local Disk (C:)")

    def test_python_rule_friendly_error_formatting(self):
        """Python kural editöründe import, yazım hatası, sözdizimi, eksik result ve sıfıra bölme hatalarının traceback olmadan sade Türkçe formatlandığını doğrular."""
        from ib_core.ib_template_engine import TemplateEngine

        ctx = TemplateEngine.build_context(file_name="demo.jpg", size_bytes=2 * 1024 * 1024)

        def _eval_and_format(code_str):
            try:
                comp = TemplateEngine.compile_python_rule(code_str)
                TemplateEngine.run_python_rule(comp, ctx, capture_output=True)
                self.fail(f"Hata bekleniyordu ama kod çalıştı: {code_str}")
            except Exception as exc:
                return exc, TemplateEngine.format_python_rule_error(exc, code_str=code_str)

        exc_imp, msg_imp = _eval_and_format("import os\nresult = 'x'")
        self.assertTrue(getattr(exc_imp, "__suppress_context__", False))
        self.assertIn("🛡️ Güvenlik Engeli (Satır 1):", msg_imp)
        self.assertIn("'import'", msg_imp)
        self.assertNotIn("Traceback", msg_imp)

        _, msg_name = _eval_and_format('prin("merhaba")\nresult = "x"')
        self.assertIn("❌ Tanımsız İsim Hatası (Satır 1):", msg_name)
        self.assertIn("'prin'", msg_name)
        self.assertIn("'print'", msg_name)
        self.assertNotIn("Traceback", msg_name)

        _, msg_syn = _eval_and_format('if size_mb >= 100\n    result = "buyuk"')
        self.assertIn("⚠️ Sözdizimi Hatası (Satır 1", msg_syn)
        self.assertIn("^", msg_syn)
        self.assertNotIn("Traceback", msg_syn)

        _, msg_res = _eval_and_format("x = 42")
        self.assertIn("ℹ️ Eksik Çıktı:", msg_res)
        self.assertIn("result =", msg_res)
        self.assertNotIn("Traceback", msg_res)

        _, msg_div = _eval_and_format("result = str(1 / 0)")
        self.assertIn("❌ Matematik Hatası (Satır 1):", msg_div)
        self.assertNotIn("Traceback", msg_div)

    def test_sort_file_list_by_type_groups_by_extension_within_category(self):
        """Tür sütunu sıralamasının aynı kategori içinde önce uzantıya, sonra dosya adına göre grupladığını ve noktalı klasör adlarını bölmediğini doğrular."""
        from tkinter import ttk
        import customtkinter as ctk
        from ib_tests.ib_test_helpers import destroy_tk_root
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
        from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin

        root = ctk.CTk()
        root.withdraw()
        try:
            class _DummyTypeSortApp(MobileExplorerBrowserMixin, MobileExplorerActionsMixin):
                def __init__(self):
                    self.tk = root.tk
                    self._w = root._w
                    self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
                    self.current_items_data = {}
                    self.sort_col_key = None
                    self.sort_reverse = False

                def update_selected_count_label(self):
                    pass

            app = _DummyTypeSortApp()
            sample_items = [
                {"name": "arial.ttf", "type": "Dosya", "size": "1 MB", "size_bytes": 1000, "date": "2026-04-01 15:06", "is_folder": False, "icon_key": "file"},
                {"name": "hava.py", "type": "Dosya", "size": "7 KB", "size_bytes": 700, "date": "2025-09-17 20:10", "is_folder": False, "icon_key": "python"},
                {"name": "help.html", "type": "Dosya", "size": "27 KB", "size_bytes": 2700, "date": "2025-12-06 21:45", "is_folder": False, "icon_key": "file"},
                {"name": "qwen.py", "type": "Dosya", "size": "6 KB", "size_bytes": 600, "date": "2026-04-22 18:14", "is_folder": False, "icon_key": "python"},
                {"name": "Eksik.xlsx", "type": "Belge", "size": "35 KB", "size_bytes": 3500, "date": "2026-01-29 20:46", "is_folder": False, "icon_key": "file"},
                {"name": "double.md", "type": "Belge", "size": "879 B", "size_bytes": 879, "date": "2026-11-17 18:21", "is_folder": False, "icon_key": "markdown"},
                {"name": "Rusca.docx", "type": "Belge", "size": "520 KB", "size_bytes": 5200, "date": "2026-01-29 19:49", "is_folder": False, "icon_key": "file"},
                {"name": "md_tut.pdf", "type": "Belge", "size": "349 KB", "size_bytes": 3490, "date": "2026-11-17 15:43", "is_folder": False, "icon_key": "file"},
                {"name": "md_tut.md", "type": "Belge", "size": "3 KB", "size_bytes": 300, "date": "2026-06-08 20:56", "is_folder": False, "icon_key": "markdown"},
                {"name": "app.v2", "type": "Klasör", "size": "-", "size_bytes": 0, "date": "2026-06-08 20:00", "is_folder": True, "icon_key": "folder"},
                {"name": "alpha", "type": "Klasör", "size": "-", "size_bytes": 0, "date": "2026-06-08 20:00", "is_folder": True, "icon_key": "folder"},
            ]
            for it in sample_items:
                app._insert_file_list_row(it)

            app.sort_file_list_by_column("type")
            asc_names = [app.current_items_data[rid]["name"] for rid in app.file_list.get_children()]
            self.assertEqual(
                asc_names,
                [
                    "Rusca.docx", "double.md", "md_tut.md", "md_tut.pdf", "Eksik.xlsx",
                    "help.html", "hava.py", "qwen.py", "arial.ttf",
                    "alpha", "app.v2",
                ],
            )

            app.sort_file_list_by_column("type")
            desc_names = [app.current_items_data[rid]["name"] for rid in app.file_list.get_children()]
            self.assertEqual(
                desc_names,
                [
                    "alpha", "app.v2",
                    "arial.ttf", "hava.py", "qwen.py", "help.html",
                    "Eksik.xlsx", "md_tut.pdf", "double.md", "md_tut.md", "Rusca.docx",
                ],
            )
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
