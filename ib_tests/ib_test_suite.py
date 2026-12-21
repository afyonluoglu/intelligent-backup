import gc
import os
import queue
import tempfile
import time
import types
import unittest
import warnings
from tkinter import Menu, ttk
from unittest.mock import MagicMock, patch
import zipfile
import customtkinter as ctk

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_db.ib_database import BackupDatabase
from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
from ib_ui.explorer.ib_file_operations import MobileExplorerFileOpsMixin
from ib_core.ib_mtp_service import MTPService
from ib_ui.reports.ib_report_dialog import ReportsDialog
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
from ib_ui.restore.ib_restore_tabs import RESTORE_TABLE_FONT_SIZE
from ib_ui.dialogs.ib_row_detail_dialog import show_treeview_row_details
from ib_tests.ib_py_test_phase3 import TestPyEditorPhase3
from ib_tests.ib_py_test_suite import TestPyEditorFeatures
from ib_tests.ib_restore_diff_test import TestRestoreSessionDiff
from ib_tests.ib_test_arch import TestPaket4BArchitectureAndCLI
from ib_tests.ib_test_feed_preview import TestSearchFeedPreview
from ib_tests.ib_test_markdown_editor import TestMarkdownEditorDialog
from ib_tests.ib_test_md_phase1 import TestMarkdownEditorPhase1
from ib_tests.ib_test_md_phase2 import TestMarkdownEditorPhase2
from ib_tests.ib_test_md_phase3 import TestMarkdownEditorPhase3
from ib_tests.ib_test_md_phase4 import TestMarkdownEditorPhase4
from ib_tests.ib_test_version_deleted import TestDeletedVersioningAndSmartQuota
from ib_tests.ib_test_profile_rename import TestProfileRenameIntegrity
from ib_tests.ib_test_properties_files import TestPropertiesDialogFiles
from ib_tests.ib_test_rule_name_batch import TestRuleNameAndBatchRuleSelection
from ib_tests.ib_test_type_sort import TestSharedTypeSorting
from ib_tests.ib_test_ui_actions import TestUiActionsDialogs
from ib_tests.ib_test_security import (
    TestPaket1ASecurityAndRaceFixes,
    TestPaket1BSafetyFixes,
    TestPaket1CAppAndPreviewSecurity,
    TestPaket2ADatabaseOptimizations,
    TestPaket2BVersionManagerFixes,
    TestPaket2CPerformanceAndCleanup,
    TestPaket3AUISmoothness,
    TestPaket3BCommonHelpers,
    TestPaket4AObservabilityAndDBVersion,
)
from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
from intelligent_backup_main import MobileFileExplorer


class _FakeCOMItem:
    """Gerçek Shell COM yerine yalnızca geçici test klasöründeki öğeleri temsil eden sahte öğe."""

    def __init__(self, full_path, display_name=None, is_folder=False, is_fs=True):
        """Sahte COM dosya/klasör öğesini başlatır."""
        self.Path = full_path
        self.Name = display_name if display_name is not None else os.path.basename(full_path)
        self.IsFolder = is_folder
        self.IsFileSystem = is_fs
        self.Size = 0 if is_folder else (os.path.getsize(full_path) if os.path.isfile(full_path) else 0)

    @property
    def GetFolder(self):
        """Klasör öğesi için sahte alt klasör nesnesi döndürür."""
        return _FakeCOMFolder(self.Path) if self.IsFolder else None


class _FakeCOMFolder:
    """Gerçek Shell COM yerine yalnızca verilen geçici test dizinini okuyan sahte klasör nesnesi."""

    def __init__(self, dir_path):
        """Sahte klasör nesnesini başlatır."""
        self.dir_path = dir_path
        self.Self = types.SimpleNamespace(Path=dir_path, Name=os.path.basename(dir_path) or dir_path)

    def Items(self):
        """Yalnızca geçici test klasörünün doğrudan alt öğelerini döndürür."""
        if not os.path.isdir(self.dir_path):
            return []
        out = []
        for entry in sorted(os.scandir(self.dir_path), key=lambda e: e.name.lower()):
            is_dir = entry.is_dir(follow_symlinks=False)
            disp = os.path.splitext(entry.name)[0] if (not is_dir and entry.name.lower().endswith((".url", ".lnk"))) else entry.name
            out.append(_FakeCOMItem(entry.path, display_name=disp, is_folder=is_dir, is_fs=True))
        return out


class _FakeShell:
    """Gerçek Windows Shell.Application yerine sadece izinli temp kökü altını açan sahte Shell."""

    def __init__(self, allowed_root):
        """Sahte Shell nesnesini yalnızca belirli geçici test köküyle sınırlar."""
        self.allowed_root = os.path.normcase(os.path.abspath(allowed_root))
        self.opened_paths = []

    def Namespace(self, target):
        """Yalnızca izinli geçici klasör altındaki dizinler için sahte klasör döndürür."""
        if isinstance(target, int):
            return _FakeCOMFolder("")
        norm = os.path.normpath(str(target))
        self.opened_paths.append(norm)
        if not os.path.normcase(norm).startswith(self.allowed_root):
            raise AssertionError(f"Sandbox ihlali! Test dışı yol açılmaya çalışıldı: {norm}")
        if os.path.isdir(norm):
            return _FakeCOMFolder(norm)
        return None


class TestMTPServiceSafety(unittest.TestCase):
    """MTPService yol çözümleme ve gizli uzantı adı okuma testleri."""

    def test_resolve_folder_object_unsplit_and_nonexistent_paths(self):
        """Bölünmemiş tam yolun alt klasörlere açıldığını ve yokken kök sürücüye düşmediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            sub_dir = os.path.join(tmp_dir, "Proj", "Sub")
            os.makedirs(sub_dir, exist_ok=True)
            fake_shell = _FakeShell(tmp_dir)

            res_unsplit = MTPService.resolve_folder_object(fake_shell, None, [sub_dir])
            self.assertIsNotNone(res_unsplit)
            self.assertEqual(os.path.normpath(res_unsplit.Self.Path), os.path.normpath(sub_dir))

            drive = os.path.splitdrive(tmp_dir)[0]
            rest = os.path.relpath(sub_dir, f"{drive}\\").split(os.sep)
            res_split = MTPService.resolve_folder_object(fake_shell, None, [drive] + rest)
            self.assertIsNotNone(res_split)
            self.assertEqual(os.path.normpath(res_split.Self.Path), os.path.normpath(sub_dir))

            missing = os.path.join(tmp_dir, "DoesNotExist", "Nested")
            res_missing = MTPService.resolve_folder_object(fake_shell, None, [missing])
            self.assertIsNone(res_missing)
            drive_root = f"{drive}\\"
            self.assertNotIn(drive_root, fake_shell.opened_paths)

    def test_get_item_real_name_preserves_url_and_lnk_extensions(self):
        """Dosya sistemi öğelerinde gizli .url/.lnk uzantılarının Path üzerinden korunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            url_p = os.path.join(tmp_dir, "video.url")
            with open(url_p, "w", encoding="utf-8") as fh:
                fh.write("[InternetShortcut]\nURL=https://example.com\n")
            fake_url = _FakeCOMItem(url_p, display_name="video", is_folder=False, is_fs=True)
            self.assertEqual(MTPService.get_item_real_name(fake_url), "video.url")

            fake_folder = _FakeCOMItem(os.path.join(tmp_dir, "Users"), display_name="Kullanıcılar", is_folder=True, is_fs=True)
            self.assertEqual(MTPService.get_item_real_name(fake_folder), "Kullanıcılar")


class TestExcludeMasksAndAnalysis(unittest.TestCase):
    """Hariç tutma maskeleri ve analiz motoru için izole birim testleri."""

    def test_nested_folder_exclude_masks_and_url_analysis(self):
        """Alt klasörlerdeki build/dist/outputs/gguf_*/venv desenlerinin atlandığını ve .url dosyalarının korunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "src")
            dst_dir = os.path.join(tmp_dir, "dst")
            os.makedirs(os.path.join(src_dir, "Games", "Brain_Stroop", "build", "st_main"), exist_ok=True)
            os.makedirs(os.path.join(src_dir, "Fine Tuning", "gguf_model_scratch_fixed"), exist_ok=True)
            os.makedirs(os.path.join(src_dir, "Fine Tuning", "outputs", "ckpt"), exist_ok=True)
            os.makedirs(os.path.join(src_dir, "Proj", ".venv", "Lib"), exist_ok=True)
            os.makedirs(os.path.join(src_dir, "Proj", "my_venv", "Lib"), exist_ok=True)
            os.makedirs(os.path.join(src_dir, "Games", "my_rebuild"), exist_ok=True)
            os.makedirs(dst_dir, exist_ok=True)

            with open(os.path.join(src_dir, "main.py"), "w", encoding="utf-8") as fh:
                fh.write("print(1)\n")
            with open(os.path.join(src_dir, "Games", "my_rebuild", "app.py"), "w", encoding="utf-8") as fh:
                fh.write("print(2)\n")
            with open(os.path.join(src_dir, "example.url"), "w", encoding="utf-8") as fh:
                fh.write("[InternetShortcut]\nURL=https://example.com\n")
            with open(os.path.join(src_dir, "Games", "Brain_Stroop", "build", "st_main", "st_main.pkg"), "w", encoding="utf-8") as fh:
                fh.write("pkg")
            with open(os.path.join(src_dir, "Fine Tuning", "gguf_model_scratch_fixed", "m.safetensors"), "w", encoding="utf-8") as fh:
                fh.write("gguf")
            with open(os.path.join(src_dir, "Fine Tuning", "outputs", "ckpt", "opt.pt"), "w", encoding="utf-8") as fh:
                fh.write("pt")
            with open(os.path.join(src_dir, "Proj", ".venv", "Lib", "site.py"), "w", encoding="utf-8") as fh:
                fh.write("dotvenv")
            with open(os.path.join(src_dir, "Proj", "my_venv", "Lib", "site.py"), "w", encoding="utf-8") as fh:
                fh.write("venv")

            fake_shell = _FakeShell(tmp_dir)
            drive = os.path.splitdrive(src_dir)[0]
            dev = {"name": f"Local Disk ({drive})", "path": f"{drive}\\", "type": "DISK"}
            exc = "*.zip; __pycache__\\*.*; *.pyc; dist\\*.*; build\\*.*; *.exe; *venv\\*.*; gguf_*\\*.*; outputs\\*.*"
            rules = [{
                "source_path": [src_dir],
                "target_dir": dst_dir,
                "include_mask": "*.*",
                "exclude_mask": exc,
                "include_subfolders": True,
                "is_active": True,
            }]

            summary = BackupAnalyzer.analyze_profile_rules(fake_shell, dev, rules)
            task_names = sorted(t["name"] for t in summary["tasks"])
            self.assertEqual(task_names, ["app.py", "example.url", "main.py"])
            self.assertEqual(summary["excluded_count"], 4)


def _destroy_tk_root(root):
    """Bekleyen tüm Tcl/Tk after zamanlayıcılarını iptal edip test root penceresini hatasız kapatır."""
    try:
        for after_id in root.tk.call("after", "info"):
            try:
                root.after_cancel(after_id)
            except Exception:
                pass
    except Exception:
        pass
    try:
        root.destroy()
    except Exception:
        pass


class TestFileOperationsAndUI(unittest.TestCase):
    """Dosya işlemleri, sürüm diff ve tablo satır detayları için izole testler."""

    def test_file_operations_in_temp_dir(self):
        """Sağ tablo Dosya İşlemleri menü kurallarını, yeniden adlandırma, kopyalama, taşıma, ZIP ve silmeyi doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            dest_dir = os.path.join(tmp_dir, "dest")
            sub_dir = os.path.join(tmp_dir, "sub_folder")
            os.makedirs(dest_dir, exist_ok=True)
            os.makedirs(sub_dir, exist_ok=True)
            f1 = os.path.join(tmp_dir, "a.txt")
            f2 = os.path.join(tmp_dir, "b.txt")
            with open(f1, "w", encoding="utf-8") as fh:
                fh.write("hello")
            with open(f2, "w", encoding="utf-8") as fh:
                fh.write("world")
            with open(os.path.join(sub_dir, "nested.txt"), "w", encoding="utf-8") as fh:
                fh.write("nested")

            root = ctk.CTk()
            root.withdraw()
            try:
                class _DummyExplorer(MobileExplorerFileOpsMixin):
                    def __init__(self):
                        self.tk = root.tk
                        self._w = root._w
                        self.current_folder_object = types.SimpleNamespace(Self=types.SimpleNamespace(Path=tmp_dir))
                        self.current_folder_parts = [tmp_dir]
                        self.current_device = {"type": "DISK", "name": "Test"}
                        self.current_items_data = {}
                        self.selected = []
                        self.file_ops_menu = Menu(root, tearoff=0)
                        self._ui_queue = queue.Queue()

                    def get_selected_right_panel_items(self):
                        return list(self.selected)

                    def refresh_current_folder(self):
                        pass

                    def invalidate_analysis(self):
                        pass

                    def set_status_text(self, _txt):
                        pass

                    def update_selected_count_label(self):
                        pass

                    def after(self, _ms, fn):
                        self._ui_queue.put(fn)

                    def drain_queue(self):
                        while True:
                            try:
                                fn = self._ui_queue.get_nowait()
                            except queue.Empty:
                                break
                            fn()

                app = _DummyExplorer()

                def _labels():
                    end = app.file_ops_menu.index("end")
                    if end is None:
                        return []
                    return [app.file_ops_menu.entrycget(i, "label") for i in range(end + 1) if app.file_ops_menu.type(i) == "command"]

                app.selected = [{"name": "a.txt", "is_folder": False}]
                MobileFileExplorer._populate_file_ops_menu(app, app.selected)
                self.assertEqual(_labels(), ["Yeniden Adlandır", "Sil", "Kopyala", "Taşı"])

                app.selected = [{"name": "sub_folder", "is_folder": True}]
                MobileFileExplorer._populate_file_ops_menu(app, app.selected)
                self.assertEqual(_labels(), ["Yeniden Adlandır"])

                app.selected = [{"name": "a.txt", "is_folder": False}, {"name": "sub_folder", "is_folder": True}]
                MobileFileExplorer._populate_file_ops_menu(app, app.selected)
                self.assertEqual(_labels(), ["🗜️ Sıkıştır"])

                app.selected = [{"name": "a.txt", "is_folder": False}]
                with patch.object(app, "_ask_text_input", return_value="a_renamed.txt"):
                    app.rename_selected_item()
                self.assertTrue(os.path.isfile(os.path.join(tmp_dir, "a_renamed.txt")))

                with patch("ib_ui.explorer.ib_file_operations.messagebox.showinfo"), patch("ib_ui.explorer.ib_file_operations.messagebox.showerror"):
                    app.selected = [{"name": "a_renamed.txt", "is_folder": False}]
                    with patch("ib_ui.explorer.ib_file_operations.filedialog.askdirectory", return_value=dest_dir) as m_dir:
                        app.copy_selected_files()
                        self.assertEqual(m_dir.call_args.kwargs["initialdir"], os.path.normpath(tmp_dir))
                    for _ in range(50):
                        app.drain_queue()
                        root.update()
                        if os.path.isfile(os.path.join(dest_dir, "a_renamed.txt")) and getattr(app, "_active_bg_ops", 0) == 0:
                            break
                        time.sleep(0.02)
                    self.assertTrue(os.path.isfile(os.path.join(dest_dir, "a_renamed.txt")))

                    app.selected = [{"name": "b.txt", "is_folder": False}, {"name": "sub_folder", "is_folder": True}]
                    with patch.object(app, "_ask_text_input", return_value="paket"):
                        app.compress_selected_items()
                    zip_p = os.path.join(tmp_dir, "paket.zip")
                    for _ in range(50):
                        app.drain_queue()
                        root.update()
                        if os.path.isfile(zip_p) and getattr(app, "_active_bg_ops", 0) == 0:
                            break
                        time.sleep(0.02)
                    self.assertTrue(os.path.isfile(zip_p))
                    with zipfile.ZipFile(zip_p, "r") as zf:
                        self.assertIn("b.txt", zf.namelist())
                        self.assertIn("sub_folder/nested.txt", zf.namelist())
            finally:
                app.drain_queue()
                _destroy_tk_root(root)

    def test_diff_dialog_and_row_details_with_temp_db(self):
        """Sürüm diff font ComboBox/Python renklendirme ile Raporlar/Geri Dön satır detaylarını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            old_py = os.path.join(tmp_dir, "old.py")
            new_py = os.path.join(tmp_dir, "new.py")
            with open(old_py, "w", encoding="utf-8") as fh:
                fh.write('def greet(x):\n    return "hi"\n')
            with open(new_py, "w", encoding="utf-8") as fh:
                fh.write('def greet(x, y=1):\n    return "hello"\n')

            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            root = ctk.CTk()
            root.withdraw()
            root.db = db
            try:
                entry = {
                    "file_name": "sample.py",
                    "source_copy_path": old_py,
                    "target_file_path": new_py,
                    "size_bytes": os.path.getsize(old_py),
                    "backup_at": "2026-11-18T12:00:00",
                }
                dlg = VersionDiffPreviewDialog(root, entry)
                self.assertEqual(list(dlg.font_size_combo.cget("values")), [str(i) for i in range(9, 17)])
                self.assertGreater(len(dlg._left_txt.tag_ranges("py_keyword")), 0)
                dlg._on_font_size_changed("14")
                self.assertEqual(db.get_setting("diff_viewer_font_size"), "14")
                dlg._on_diff_mode_switch("Birleşik Fark (Unified)")
                self.assertGreater(len(dlg._unified_txt.tag_ranges("py_keyword")), 0)
                self.assertIn("📍 Değişiklik Bloğu #1", dlg._unified_txt.get("1.0", "end-1c"))
                old_diff_tags = dlg._get_diff_tags_for_path(old_py)
                new_diff_tags = dlg._get_diff_tags_for_path(new_py)
                self.assertTrue(old_diff_tags)
                self.assertTrue(new_diff_tags)
                dlg.destroy()

                from ib_ui.viewers.ib_code_viewer_dialog import CodeViewerDialog
                from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
                from ib_ui.restore.ib_version_diff_helpers import DIFF_LINE_BG_COLORS
                cv = CodeViewerDialog(root, new_py, diff_line_tags=new_diff_tags)
                cv.update()
                has_diff_tag = any(
                    len(cv.code_text.tag_ranges(f"diff_{t}")) > 0
                    for t in ("ins", "chg", "del")
                )
                self.assertTrue(has_diff_tag)
                self.assertEqual(cv.code_text.tag_cget("diff_ins", "background"), DIFF_LINE_BG_COLORS["ins"])
                cv.destroy()

                md_p = os.path.join(tmp_dir, "n.md")
                with open(md_p, "w", encoding="utf-8") as fh:
                    fh.write("# Hi\nadded line\n")
                mv = MarkdownViewerDialog(root, md_p, diff_line_tags={2: "ins"})
                mv.update()
                self.assertTrue(mv.raw_mode)
                self.assertGreater(len(mv.doc_text.tag_ranges("diff_ins")), 0)
                self.assertEqual(mv.doc_text.tag_cget("diff_ins", "background"), DIFF_LINE_BG_COLORS["ins"])
                mv.destroy()

                new_only_entry = {
                    "file_name": "only_new.py",
                    "archive_reason": "NEW",
                    "version_id": None,
                    "source_copy_path": new_py,
                    "target_file_path": new_py,
                    "size_bytes": os.path.getsize(new_py),
                    "backup_at": "2026-11-21T14:00:00",
                }
                dlg_new = VersionDiffPreviewDialog(root, new_only_entry)
                self.assertIn("Dosyayı İzle", dlg_new.title())
                self.assertEqual(dlg_new._left_txt.get("1.0", "end-1c"), "")
                self.assertIn("def greet", dlg_new._right_txt.get("1.0", "end-1c"))
                with patch("ib_ui.restore.ib_version_diff_dialog.PyEditorDialog") as m_code, \
                        patch("ib_ui.restore.ib_version_diff_dialog.MarkdownViewerDialog") as m_md, \
                        patch("ib_ui.restore.ib_version_diff_dialog.os.startfile") as m_start:
                    txt_p = os.path.join(tmp_dir, "n.txt")
                    with open(txt_p, "w", encoding="utf-8") as fh:
                        fh.write("hi")
                    dlg_new._open_version_file_smart(new_py)
                    dlg_new._open_version_file_smart(md_p)
                    dlg_new._open_version_file_smart(txt_p)
                    m_code.assert_called_once_with(
                        dlg_new, new_py, diff_line_tags=None, source_context="backup_version"
                    )
                    m_md.assert_called_once_with(dlg_new, md_p, diff_line_tags=None)
                    m_start.assert_called_once_with(txt_p)
                dlg_new.destroy()

                self.assertEqual(RESTORE_TABLE_FONT_SIZE, 13)
                rst = RestoreVersionDialog(root, db)
                rst.update()
                self.assertEqual(rst.tabview.get(), "📅 Profil Yedekleme Tarih & Saatlerine Göre")
                self.assertEqual(rst.pit_mode_var.get(), "session_processed")
                st = ttk.Style()
                self.assertIn("13", str(st.lookup("Restore.Treeview", "font")))
                self.assertIn("13", str(st.lookup("StorageDash.Treeview", "font")))
                rid = rst.storage_tree.insert("", "end", values=("P1", "D:\\Y", "Takılı", "1", "1 KB", "-", "-"))
                det = show_treeview_row_details(rst, rst.storage_tree, rid, title="Detay")
                self.assertIn("Profil Adı: P1", det.detail_text.get("1.0", "end-1c"))
                det.on_close()
                rst.destroy()

                rep = ReportsDialog(root, db)
                rep.update()
                self.assertTrue(bool(rep.largest_tree.bind("<Double-1>")))
                self.assertTrue(bool(rep.session_files_tree.bind("<Double-1>")))
                rep.destroy()
            finally:
                try:
                    root.update_idletasks()
                    root.update()
                except Exception:
                    pass
                _destroy_tk_root(root)
                del db
                gc.collect()

    def test_sort_file_list_preserves_python_and_markdown_tags(self):
        """Sütun sıralaması sonrası .py ve .md satırlarının renk etiketlerinin korunduğunu doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            class _DummySortApp(MobileExplorerBrowserMixin, MobileExplorerActionsMixin):
                def __init__(self):
                    self.tk = root.tk
                    self._w = root._w
                    self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
                    self.file_list.tag_configure("row_python", foreground="#6BFD47")
                    self.file_list.tag_configure("row_markdown", foreground="#67e8f9")
                    self.current_items_data = {}
                    self.sort_col_key = None
                    self.sort_reverse = False

                def update_selected_count_label(self):
                    pass

            app = _DummySortApp()
            sample_items = [
                {"name": "z_script.py", "type": "Dosya", "size": "2 KB", "size_bytes": 2048, "date": "2026-11-20 10:00", "is_folder": False, "icon_key": "python"},
                {"name": "a_readme.md", "type": "Belge", "size": "1 KB", "size_bytes": 1024, "date": "2026-11-20 09:00", "is_folder": False, "icon_key": "markdown"},
                {"name": "m_notes.txt", "type": "Belge", "size": "3 KB", "size_bytes": 3072, "date": "2026-11-20 11:00", "is_folder": False, "icon_key": "file"},
            ]
            for it in sample_items:
                app._insert_file_list_row(it)

            for col in ("date", "size", "name"):
                app.sort_file_list_by_column(col)
                tags_by_name = {
                    app.current_items_data[rid]["name"]: tuple(app.file_list.item(rid, "tags") or ())
                    for rid in app.file_list.get_children()
                }
                self.assertEqual(tags_by_name["z_script.py"], ("row_python",))
                self.assertEqual(tags_by_name["a_readme.md"], ("row_markdown",))
                self.assertEqual(tags_by_name["m_notes.txt"], ())
        finally:
            _destroy_tk_root(root)

    def test_offline_target_drive_blocks_profile_and_analysis(self):
        """Kaynak cihaz takılı olsa bile hedef USB/disk takılı değilken profil seçiminin uyarı verip analizi engellediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = ctk.CTk()
            root.withdraw()
            try:
                offline_drive = "Z:"
                online_drive = os.path.splitdrive(os.path.abspath(tmp_dir))[0] or "C:"

                class _DummyTargetCheckApp(MobileExplorerActionsMixin):
                    def __init__(self):
                        self.tk = root.tk
                        self._w = root._w
                        self.is_analyzing = False
                        self.current_device = {"type": "DISK", "name": f"Local ({online_drive})"}
                        self.device_list = [self.current_device]
                        self.analyze_btn = ctk.CTkButton(root, text="Analiz Et")
                        self.status_msgs = []
                        self._profile = {
                            "name": "USB_Yedek",
                            "device_type": "DISK",
                            "device_name": f"Local ({online_drive})",
                            "rules": [
                                {"source_path": [online_drive, "Src"], "target_dir": f"{offline_drive}\\Backup\\Proj", "is_active": True},
                                {"source_path": [online_drive, "Src2"], "target_dir": os.path.join(tmp_dir, "Ok"), "is_active": True},
                                {"source_path": [online_drive, "Src3"], "target_dir": "Y:\\Disabled", "is_active": False},
                            ],
                        }
                        self.profile_var = ctk.StringVar(value="USB_Yedek (3 Kural)")
                        self.db = type("_Db", (), {
                            "get_profile_by_name": lambda _s, n: self._profile if n == "USB_Yedek" else None,
                            "set_setting": lambda _s, _k, _v: None,
                        })()

                    def invalidate_analysis(self):
                        pass

                    def set_status_text(self, text):
                        self.status_msgs.append(text)

                app = _DummyTargetCheckApp()
                with patch("ib_ui.explorer.ib_ui_actions.VersionManager.check_target_drive_online", side_effect=lambda p: not p.upper().startswith("Z:")), \
                        patch("ib_ui.explorer.ib_ui_actions.messagebox.showwarning") as m_warn:
                    app.on_profile_changed("USB_Yedek (3 Kural)", show_warning=True)
                    self.assertEqual(app.analyze_btn.cget("state"), "disabled")
                    self.assertEqual(m_warn.call_count, 1)
                    self.assertIn("Z:", m_warn.call_args[0][1])
                    self.assertFalse(app.ensure_target_drives_online([f"{offline_drive}\\Backup"], show_warning=False))
                    self.assertTrue(app.ensure_target_drives_online([os.path.join(tmp_dir, "Ok")], show_warning=False))
            finally:
                _destroy_tk_root(root)

    def test_py_editor_context_modes_and_swatches(self):
        """FAZ 1.1: PyEditorDialog bağlam koruması, mod geçişi, farklı kaydet-düzenle ve renk kutucuğu yönetimini doğrular."""
        import customtkinter as ctk
        from ib_core import ib_safety_utils
        from ib_ui.viewers.ib_code_viewer_dialog import CodeViewerDialog
        from ib_editor.ib_py_editor_dialog import PyEditorDialog, detect_source_context

        self.assertIs(CodeViewerDialog, PyEditorDialog)

        with tempfile.TemporaryDirectory() as tmp_dir:
            local_py = os.path.join(tmp_dir, "sample.py")
            copy_py = os.path.join(tmp_dir, "sample_copy.py")
            sample_code = 'COLOR = "#ff00aa"\nprint(COLOR)\n'
            with open(local_py, "w", encoding="utf-8") as f:
                f.write(sample_code)

            sess_dir = os.path.join(tmp_dir, "ib_preview_sess")
            os.makedirs(sess_dir, exist_ok=True)
            mtp_py = os.path.join(sess_dir, "phone_script.py")
            with open(mtp_py, "w", encoding="utf-8") as f:
                f.write(sample_code)

            with patch.object(ib_safety_utils, "_SESSION_PREVIEW_DIR", sess_dir):
                self.assertEqual(detect_source_context(mtp_py), "mtp_temp")
                self.assertEqual(detect_source_context(local_py), "local")
                self.assertEqual(detect_source_context(local_py, source_context="backup_version"), "backup_version")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, local_py, source_context="local")
                ed.update()
                self.assertFalse(ed.is_protected_context)
                self.assertFalse(ed.read_only)
                self.assertEqual(len(ed.code_text.dump("1.0", "end", image=True)), 0)

                ed.set_read_only(True)
                self.assertTrue(ed.read_only)
                self.assertGreater(len(ed.code_text.dump("1.0", "end", image=True)), 0)

                ed.set_read_only(False)
                self.assertFalse(ed.read_only)
                self.assertEqual(len(ed.code_text.dump("1.0", "end", image=True)), 0)
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), sample_code)
                ed.destroy()

                ed_prot = PyEditorDialog(root, local_py, source_context="backup_version")
                ed_prot.update()
                self.assertTrue(ed_prot.is_protected_context)
                self.assertTrue(ed_prot.read_only)
                ed_prot.set_read_only(False)
                self.assertTrue(ed_prot.read_only)

                with patch("ib_editor.ib_py_file_mixin.filedialog.asksaveasfilename", return_value=copy_py):
                    ok = ed_prot.save_copy_and_edit()
                self.assertTrue(ok)
                self.assertFalse(ed_prot.is_protected_context)
                self.assertFalse(ed_prot.read_only)
                self.assertEqual(ed_prot.source_context, "local")
                self.assertEqual(os.path.normpath(ed_prot.file_path), os.path.normpath(copy_py))
                self.assertTrue(os.path.isfile(copy_py))
                with open(copy_py, "r", encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), sample_code)
                ed_prot.destroy()
            finally:
                _destroy_tk_root(root)

    def test_py_editor_lifecycle_dirty_and_external_change(self):
        """FAZ 1.2: Dirty State, Ctrl+S/Farklı Kaydet/Yeniden Yükle, satır sonu koruma, _on_close ve dış değişiklik algılamayı doğrular."""
        import customtkinter as ctk
        from ib_editor.ib_py_editor_dialog import PyEditorDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "life.py")
            alt_path = os.path.join(tmp_dir, "life_as.py")
            with open(py_path, "wb") as f:
                f.write(b"x = 1\r\nprint(x)\r\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()
                self.assertFalse(ed.is_dirty)
                self.assertEqual(ed._line_ending, "\r\n")
                self.assertIsNotNone(ed._disk_mtime)
                self.assertIsNotNone(ed._disk_size)

                ed.code_text.insert("end", "y = 2\n")
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)
                self.assertIn("* life.py", ed.title())

                # İptal edilen kapatma pencereyi açık tutar
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=None):
                    ed._on_close()
                self.assertTrue(ed.winfo_exists())

                # Kaydetme satır sonunu (\r\n) korur ve dirty durumunu sıfırlar
                self.assertTrue(ed.save_file())
                self.assertFalse(ed.is_dirty)
                self.assertNotIn("* life.py", ed.title())
                with open(py_path, "rb") as fh:
                    raw_saved = fh.read()
                self.assertIn(b"\r\n", raw_saved)
                self.assertIn(b"y = 2", raw_saved)

                # Dış değişiklik algılama ve yeniden yükleme
                with open(py_path, "wb") as f:
                    f.write(b"z = 99\r\n")
                os.utime(py_path, (ed._disk_mtime + 10, ed._disk_mtime + 10))
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesno", return_value=True) as m_ext:
                    res = ed.check_external_change(for_save=False)
                self.assertEqual(res, "reloaded")
                m_ext.assert_called_once()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "z = 99\n")
                self.assertFalse(ed.is_dirty)

                # Dirty iken yeniden yükleme onayı (Hayır iptal eder, Evet yükler)
                ed.code_text.insert("end", "# unsaved\n")
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesno", return_value=False):
                    self.assertFalse(ed.reload_from_disk())
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesno", return_value=True):
                    self.assertTrue(ed.reload_from_disk())
                self.assertFalse(ed.is_dirty)

                # Farklı Kaydet yeni yola geçer
                with patch("ib_editor.ib_py_file_mixin.filedialog.asksaveasfilename", return_value=alt_path):
                    self.assertTrue(ed.save_file_as())
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(alt_path))
                self.assertTrue(os.path.isfile(alt_path))

                # Dirty iken "Kaydet ve Kapat" (True) kaydedip kapatır
                ed.code_text.insert("end", "# final\n")
                ed._on_text_modified()
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=True):
                    ed._on_close()
                self.assertFalse(ed.winfo_exists())
                with open(alt_path, "r", encoding="utf-8") as fh:
                    self.assertIn("# final", fh.read())
            finally:
                _destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
