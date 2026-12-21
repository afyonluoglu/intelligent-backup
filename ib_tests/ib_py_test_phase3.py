import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import customtkinter as ctk
from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_editor.ib_py_run_config import discover_python_interpreters, parse_cli_args_safe
from ib_tests.ib_py_test_suite import _destroy_py_test_root


class TestPyEditorPhase3(unittest.TestCase):
    """Python Editör Faz 3 (Run Config, Temizleme/Biçimlendirme, Intelligent Backup entegrasyonu) regresyon testleri."""

    def test_py_run_config_venv_args_temp_run_and_f9_selection(self):
        """FAZ 3.3: .venv algılama, sys.argv ayrıştırma, Temp Run (diski koruma) ve F9 seçili kod çalıştırmayı doğrular."""
        args, err = parse_cli_args_safe('--flag "hello world" 42')
        self.assertIsNone(err)
        self.assertEqual(args, ["--flag", "hello world", "42"])
        bad_args, bad_err = parse_cli_args_safe('"unclosed')
        self.assertIsNone(bad_args)
        self.assertIsNotNone(bad_err)

        with tempfile.TemporaryDirectory() as tmp_dir:
            venv_scripts = os.path.join(tmp_dir, ".venv", "Scripts")
            os.makedirs(venv_scripts, exist_ok=True)
            fake_venv_py = os.path.join(venv_scripts, "python.exe")
            with open(fake_venv_py, "w", encoding="utf-8") as fh:
                fh.write("")

            sub_dir = os.path.join(tmp_dir, "src")
            os.makedirs(sub_dir, exist_ok=True)
            py_path = os.path.join(sub_dir, "cfg_test.py")
            orig_code = 'import os, sys\nprint("ARGS:", sys.argv[1:])\nprint("CWD:", os.getcwd())\n'
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write(orig_code)

            found_interps = discover_python_interpreters(file_path=py_path)
            self.assertIn(os.path.normpath(fake_venv_py), found_interps)
            self.assertIn(os.path.normpath(sys.executable), found_interps)

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()
                cfg = ed.console_panel.config_bar
                cfg.interp_var.set(sys.executable)
                cfg.cwd_var.set(tmp_dir)
                cfg.args_var.set('--mode "fast run" 7')
                cfg.run_mode_var.set("Temp Run")

                # Temp Run: editördeki kaydedilmemiş değişiklik çalışır ama diskteki orijinal dosya değişmez
                ed.code_text.insert("end", 'print("TEMP_ONLY_MARKER")\n')
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)
                self.assertTrue(ed.run_current_script())
                for _ in range(60):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code: 0" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)

                out_txt = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn("['--mode', 'fast run', '7']", out_txt)
                self.assertIn("TEMP_ONLY_MARKER", out_txt)
                self.assertIn(os.path.normpath(tmp_dir), out_txt)
                with open(py_path, "r", encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), orig_code)

                # F9: yalnızca seçili kod bloğunu çalıştırır
                ed.code_text.insert("end", '    print("F9_SELECTED_OK")\n')
                last_ln = int(ed.code_text.index("end-1c").split(".")[0]) - 1
                ed.code_text.tag_remove("sel", "1.0", "end")
                ed.code_text.tag_add("sel", f"{last_ln}.0", f"{last_ln}.end")
                self.assertTrue(ed.run_selected_code())
                for _ in range(60):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code: 0" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)
                self.assertIn("F9_SELECTED_OK", ed.console_panel.console_text.get("1.0", "end-1c"))

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_formatter_builtin_clean_and_optional_external_tool(self):
        """FAZ 3.4: Yerleşik clean_python_code (trailing space, Tab->4 boşluk, tek newline) ve opsiyonel harici aracı doğrular."""
        from ib_editor.ib_py_formatter import clean_python_code

        messy = "def demo():   \r\n\tx = 1  \t\r\n\t\treturn x   \r\n\r\n"
        cleaned = clean_python_code(messy)
        self.assertEqual(cleaned, "def demo():\n    x = 1\n        return x\n")

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "fmt.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("def demo():   \n\tx = 1  \n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()
                before = ed.code_text.get("1.0", "end-1c")

                # Harici araç yokken yerleşik temizleyici tek Undo bloğunda çalışır
                with patch("ib_editor.ib_py_formatter.detect_external_formatter", return_value=(None, None)):
                    ed.format_or_clean_code()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "def demo():\n    x = 1\n")
                self.assertIn("Yerleşik temizleyici", ed.status_lbl.cget("text"))

                # Tek Ctrl+Z ile temizleme tamamen geri alınır
                ed.undo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), before)

                # Harici ruff algılandığında çıktıyı arka plan iş parçacığından uygular
                with patch("ib_editor.ib_py_formatter.detect_external_formatter", return_value=("ruff", "/fake/ruff")), \
                        patch("ib_editor.ib_py_formatter.run_external_formatter", return_value={"ok": True, "mode": "format", "code": "def demo():\n    return 42\n", "messages": ""}):
                    ed.format_or_clean_code()
                    t_end = time.monotonic() + 3.0
                    while getattr(ed, "_is_formatting_async", False) and time.monotonic() < t_end:
                        root.update(); time.sleep(0.01)
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "def demo():\n    return 42\n")
                self.assertIn("ruff", ed.status_lbl.cget("text"))

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_backup_live_diff_snapshot_and_version_compare(self):
        """FAZ 3.5: Canlı Disk Farkı (Live Diff), Kayıt Öncesi .bak Snapshot ve geçmiş yedek sürümü karşılaştırmayı doğrular."""
        from ib_db.ib_database import BackupDatabase
        from ib_editor.ib_py_backup_mixin import compute_live_disk_diff_tags, find_latest_backup_version_entry

        tags, counts = compute_live_disk_diff_tags("a = 1\nb = 2\n", "a = 1\nb = 99\nc = 3\n")
        self.assertEqual(tags.get(2), "chg")
        self.assertEqual(tags.get(3), "ins")
        self.assertEqual(counts["chg"], 1)
        self.assertEqual(counts["ins"], 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test_py_bk.db"))
            py_path = os.path.join(tmp_dir, "bk_demo.py")
            ver_path = os.path.join(tmp_dir, "bk_demo_v1.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("x = 1\ny = 2\n")
            with open(ver_path, "w", encoding="utf-8") as fh:
                fh.write("x = 0\ny = 2\n")

            with db.get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO file_versions
                        (session_id, profile_name, rule_target_dir, target_folder,
                         relative_path, file_name, file_ext, version_file_path,
                         file_size_bytes, backup_session_at, archive_reason, is_deleted)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (1, "P1", tmp_dir, tmp_dir, "bk_demo.py", "bk_demo.py", ".py", ver_path, 12, "2026-11-23T12:00:00", "UPDATED"),
                )
                conn.commit()

            entry = find_latest_backup_version_entry(db, py_path)
            self.assertIsNotNone(entry)
            self.assertEqual(entry["source_copy_path"], ver_path)

            root = ctk.CTk()
            root.withdraw()
            root.db = db
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Geçmiş sürüm bulunduğundan Yedekleme menüsündeki Sürümler öğesi aktif olur
                self.assertEqual(ed.backup_menu.entrycget(ed._versions_menu_index, "state"), "normal")

                # Canlı Disk Farkı vurgusu
                ed.code_text.insert("end", "z = 3\n")
                ed._on_text_modified()
                diff_counts = ed.toggle_live_diff_preview(show=True)
                self.assertGreaterEqual(diff_counts.get("ins", 0), 1)
                self.assertGreater(len(ed.code_text.tag_ranges("diff_ins")), 0)
                t_order = list(ed.code_text.tag_names())
                self.assertGreater(t_order.index("diff_ins"), t_order.index("active_line"))
                self.assertLess(t_order.index("diff_ins"), t_order.index("sel"))
                ed.toggle_live_diff_preview(show=False)

                # Kayıt Öncesi Yedek Al (.bak) aktif edilip Ctrl+S ile kaydedilir
                ed.toggle_pre_save_backup()
                self.assertTrue(ed.pre_save_backup_enabled)
                self.assertEqual(db.get_setting("py_editor_pre_save_backup"), "1")
                self.assertTrue(ed.save_file())
                bak_path = f"{py_path}.bak"
                self.assertTrue(os.path.isfile(bak_path))
                with open(bak_path, "r", encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "x = 1\ny = 2\n")

                # Eski sürümle karşılaştırma penceresi açma çağrısı
                with patch("ib_ui.restore.ib_version_diff_dialog.VersionDiffPreviewDialog") as m_vdiff:
                    ed.open_backup_version_compare()
                    m_vdiff.assert_called_once()

                ed._on_close()
            finally:
                _destroy_py_test_root(root)
                del db

    def test_py_editor_menubar_f1_help_and_context_menu_open(self):
        """Üst menü çubuğu, F1 ile ib_edit_yardim.html açma ve sağ tık Göster/Düzenle akışını doğrular."""
        import types
        from ib_editor.ib_py_menu_mixin import EDITOR_HELP_FILENAME, open_python_item_in_editor

        help_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), EDITOR_HELP_FILENAME)
        self.assertTrue(os.path.isfile(help_file))

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "ctx_demo.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("print('ok')\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Menü çubuğunda 6 ana menü mevcut ve araç çubuğunda Run düğmesi var
                menu_labels = [ed.menubar.entrycget(i, "label") for i in range(ed.menubar.index("end") + 1)]
                self.assertEqual(menu_labels, ["Dosya", "Düzen", "Görünüm", "Çalıştır", "Yedekleme", "Yardım"])
                self.assertTrue(hasattr(ed, "toolbar_run_btn"))

                # F1 / open_editor_help tarayıcıda ib_edit_yardim.html dosyasını açar
                with patch("ib_editor.ib_py_menu_mixin.webbrowser.open") as m_open:
                    self.assertEqual(ed.open_editor_help(), "break")
                    m_open.assert_called_once()
                    self.assertIn(EDITOR_HELP_FILENAME, m_open.call_args[0][0])

                ed._on_close()

                # Sağ tık "Düzenle" yerel .py dosyasını doğrudan PyEditorDialog ile açar
                fake_app = types.SimpleNamespace(
                    current_device={"type": "DISK", "path": tmp_dir},
                    current_folder_object=types.SimpleNamespace(Self=types.SimpleNamespace(Path=tmp_dir)),
                    current_folder_parts=[tmp_dir],
                )
                with patch("ib_editor.ib_py_editor_dialog.PyEditorDialog") as m_dlg:
                    self.assertTrue(open_python_item_in_editor(fake_app, {"name": "ctx_demo.py", "is_folder": False}))
                    m_dlg.assert_called_once()
                    self.assertEqual(os.path.normpath(m_dlg.call_args[0][1]), os.path.normpath(py_path))
                    self.assertEqual(m_dlg.call_args.kwargs["source_context"], "local")
                    self.assertFalse(open_python_item_in_editor(fake_app, {"name": "notes.txt", "is_folder": False}))
                    self.assertFalse(open_python_item_in_editor(fake_app, {"name": "src", "is_folder": True}))
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_font_sync_smart_esc_and_interactive_syntax(self):
        """Font boyutu eşitleme, akıllı Esc (kaydedilmemiş değişiklikte açık kalma), Ctrl+J/F7 kısayolları ve etkileşimli sözdizimi mesajını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "ux_check.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("x = 10\nprint(x)\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Font büyütme kod, konsol, outline ve durum çubuğunu aynı boyuta getirir
                ed.change_font_size(2)
                expected_sz = ed.font_size
                self.assertIn(str(expected_sz), str(ed.code_text.cget("font")))
                self.assertIn(str(expected_sz), str(ed.console_panel.console_text.cget("font")))
                self.assertIn(str(expected_sz), str(ed.outline_listbox.cget("font")))
                self.assertEqual(ed.status_lbl.cget("font").cget("size"), max(9, expected_sz - 3))

                # Akıllı Esc: Bul/Değiştir açıkken Esc sadece çubuğu kapatır, pencereyi kapatmaz
                ed.toggle_replace_bar(show=True)
                self.assertTrue(ed.replace_bar_visible)
                ed._on_escape_key()
                self.assertFalse(ed.replace_bar_visible)
                self.assertTrue(ed.winfo_exists())

                # Kaydedilmemiş değişiklik ve açık konsol varken Esc konsolu ve pencereyi kapatmaz
                ed.code_text.insert("end", "# edit\n")
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)
                ed._on_console_shortcut()
                self.assertTrue(ed.console_visible)
                ed._on_escape_key()
                self.assertTrue(ed.console_visible)
                self.assertTrue(ed.winfo_exists())

                # Salt-okunur moda geçildiğinde açık konsol kapanır ve düzenleme menüleri gizlenir
                ed.set_read_only(True)
                self.assertFalse(ed.console_visible)
                ro_menus = [ed.menubar.entrycget(i, "label") for i in range(ed.menubar.index("end") + 1)]
                self.assertNotIn("Çalıştır", ro_menus)
                ro_edit_items = [
                    ed.edit_menu.entrycget(i, "label")
                    for i in range(ed.edit_menu.index("end") + 1)
                    if ed.edit_menu.type(i) == "command"
                ]
                self.assertNotIn("✂️ Kes", ro_edit_items)
                self.assertNotIn("🔁 Bul ve Değiştir", ro_edit_items)
                ed.set_read_only(False)

                # F7 etkileşimli sözdizimi denetimi geçerli kodda showinfo, tanımsız isimde (prin) showwarning gösterir
                with patch("ib_editor.ib_py_diagnostics.messagebox.showinfo") as m_ok:
                    ed._on_syntax_check_shortcut()
                    m_ok.assert_called_once()

                ed.code_text.insert("end", "prin\n")
                with patch("ib_editor.ib_py_diagnostics.messagebox.showwarning") as m_err:
                    res_undef = ed.run_syntax_check(interactive=True)
                    m_err.assert_called_once()
                    self.assertFalse(res_undef["valid"])
                    self.assertIn("prin", res_undef["message"])
                    self.assertGreater(len(ed.code_text.tag_ranges("syntax_error_line")), 0)

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_preview_readonly_ctrl_e_and_selection_zorder(self):
        """Ön izleme salt-okunur açılışı, salt-okunurda Ctrl+E geçişi ve çoklu satır seçim z-order'ını doğrular."""
        import types

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "ro_check.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("a = 1\nb = 2\nc = 3\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, read_only=True, source_context="local")
                ed.update()
                self.assertTrue(ed.read_only)

                # Salt-okunur modda code_text içindeyken Ctrl+E engellenmez (None döner)
                ev_ctrl_e = types.SimpleNamespace(state=0x4, keysym="e")
                self.assertIsNone(ed._on_code_key(ev_ctrl_e))
                ed._on_mode_shortcut()
                self.assertFalse(ed.read_only)

                # Çoklu satır seçiminde 'sel' etiketi 'active_line' üstünde önceliklidir
                tag_order = list(ed.code_text.tag_names())
                self.assertLess(tag_order.index("active_line"), tag_order.index("sel"))

                # Salt-okunur modda Kaydet düğmesi gizlenir, save_file() ve run_current_script() engellenir
                ed.set_read_only(True)
                ed.update()
                self.assertFalse(ed.save_btn.winfo_ismapped())
                self.assertFalse(ed.save_file())
                self.assertFalse(ed.run_current_script())

                # Düzenleme moduna geçince Kaydet düğmesi geri gelir ve arka arkaya F5 çift çıktı üretmez
                ed.set_read_only(False)
                ed.update()
                self.assertTrue(ed.save_btn.winfo_ismapped())

                ed.runner.output_queue.put(("stdout", "STALE_OLD_OUTPUT\n"))
                self.assertTrue(ed.run_current_script())
                for _ in range(60):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code: 0" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)
                out_txt = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertNotIn("STALE_OLD_OUTPUT", out_txt)
                self.assertIn("Exit Code: 0", ed.console_panel.exit_badge.cget("text"))
                ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_analysis_updated_diff_entry_and_comparison(self):
        """Güncellenen Dosyalar listesindeki herhangi bir dosya için sağ tık Değişenler karşılaştırma kaydı üretilir."""
        import types
        from unittest import mock
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
        from ib_ui.restore.ib_version_diff_helpers import compute_version_comparison_summary

        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "src")
            dst_dir = os.path.join(tmp_dir, "backup")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(dst_dir, exist_ok=True)

            for fname, old_txt, new_txt in (
                ("sample.py", "x = 1\n", "x = 2\nprint(x)\n"),
                ("notes.txt", "eski not\n", "yeni not satiri\n"),
            ):
                src_file = os.path.join(src_dir, fname)
                dst_file = os.path.join(dst_dir, fname)
                with open(dst_file, "w", encoding="utf-8") as fh:
                    fh.write(old_txt)
                with open(src_file, "w", encoding="utf-8") as fh:
                    fh.write(new_txt)

                item = {
                    "name": fname,
                    "rel_path": fname,
                    "source_folder_parts": [src_dir],
                    "target_file_path": dst_file,
                    "action": "UPDATED",
                }
                dummy = types.SimpleNamespace()
                dummy._resolve_item_source_and_backup_paths = (
                    lambda it, _d=dummy: AnalysisCategoryDialog._resolve_item_source_and_backup_paths(_d, it)
                )
                with mock.patch("ib_ui.dialogs.ib_analysis_list_dialog._resolve_local_dir_from_parts", return_value=src_dir):
                    entry, s_path, b_path = AnalysisCategoryDialog._build_diff_entry_for_item(dummy, item)
                self.assertIsNotNone(entry)
                self.assertEqual(os.path.normpath(s_path), os.path.normpath(src_file))
                self.assertEqual(os.path.normpath(b_path), os.path.normpath(dst_file))

                cmp_summary = compute_version_comparison_summary(entry, db=None)
                self.assertTrue(cmp_summary["using_live_source"])
                self.assertTrue(cmp_summary["old_exists"])
                self.assertTrue(cmp_summary["new_exists"])
                self.assertEqual(os.path.normpath(cmp_summary["old_path"]), os.path.normpath(dst_file))
                self.assertEqual(os.path.normpath(cmp_summary["new_path"]), os.path.normpath(src_file))

            # Üst pencere zincirinden db bağlantısı çözülerek diff font boyutunun hatırlanması sağlanır
            fake_db = object()
            root_app = types.SimpleNamespace(db=fake_db, master=None)
            mid_dialog = types.SimpleNamespace(master=root_app)
            self.assertIs(AnalysisCategoryDialog._resolve_parent_db(mid_dialog), fake_db)

    def test_line_length_guide_ruler_and_shortcut(self):
        """Alt+G, Ctrl+Alt+G manuel değer ve kalıcı kılavuz tercihi dikey çizgi ile taşma vurgusunu günceller."""
        from unittest import mock
        import customtkinter as ctk
        from ib_editor.ib_py_editor_dialog import PyEditorDialog

        class _MemDB:
            def __init__(self):
                self.settings = {}
            def get_setting(self, key, default=""):
                return self.settings.get(key, default)
            def set_setting(self, key, value):
                self.settings[key] = str(value)

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "guide_test.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("x = '" + ("a" * 95) + "'\n")

            root = ctk.CTk()
            root.withdraw()
            root.db = _MemDB()
            try:
                ed = PyEditorDialog(root, py_path, read_only=False, source_context="local")
                ed.update()
                self.assertEqual(ed.line_guide_limit, 0)
                self.assertEqual(ed._line_guide_ruler.winfo_manager(), "")

                # Alt+G döngüsü: 0 -> 80 -> 100 -> 120 -> 0
                ed._on_line_guide_shortcut()
                ed.update()
                self.assertEqual(ed.line_guide_limit, 80)
                self.assertEqual(ed._line_guide_ruler.winfo_manager(), "place")
                self.assertTrue(len(ed.code_text.tag_ranges("line_guide_overflow")) >= 2)
                tag_order = list(ed.code_text.tag_names())
                self.assertLess(tag_order.index("active_line"), tag_order.index("line_guide_overflow"))

                # Ctrl+Alt+G ile manuel 92 değeri girilir ve DB'ye kaydedilir
                with mock.patch("ib_editor.ib_py_diagnostics.simpledialog.askinteger", return_value=92):
                    ed._on_custom_line_guide_shortcut()
                ed.update()
                self.assertEqual(ed.line_guide_limit, 92)
                self.assertEqual(root.db.get_setting("py_editor_line_guide_limit"), "92")

                # Manuel 92 değerinden Alt+G bir sonraki ön ayar olan 100'e geçer
                ed._on_line_guide_shortcut()
                self.assertEqual(ed.line_guide_limit, 100)
                ed._on_line_guide_shortcut()
                self.assertEqual(ed.line_guide_limit, 120)
                ed._on_line_guide_shortcut()
                self.assertEqual(ed.line_guide_limit, 0)
                self.assertEqual(ed._line_guide_ruler.winfo_manager(), "")

                # Yeniden açılışta kaydedilen 92 değeri otomatik hatırlanır
                ed.set_line_length_guide(92)
                ed._on_close()

                ed2 = PyEditorDialog(root, py_path, read_only=False, source_context="local")
                ed2.update()
                self.assertEqual(ed2.line_guide_limit, 92)
                self.assertEqual(ed2._line_guide_ruler.winfo_manager(), "place")
                self.assertIn("92", ed2.guide_status_lbl.cget("text"))
                ed2._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_python_line_diff_summary_and_analysis_dialog(self):
        """Güncellenen Python dosyaları için satır farkı özeti doğru hesaplanır ve tabloda önbelleklenir."""
        from unittest import mock
        import customtkinter as ctk
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog, compute_python_line_diff_summary

        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "src")
            dst_dir = os.path.join(tmp_dir, "usb_backup")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(dst_dir, exist_ok=True)

            # 1. Saf algoritma testleri: ekleme, silme, değişiklik, aynı içerik, CRLF farkı, büyük dosya
            py_old = os.path.join(dst_dir, "app.py")
            py_new = os.path.join(src_dir, "app.py")
            with open(py_old, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("a = 1\nb = 2\nc = 3\nd = 4\n")
            with open(py_new, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("a = 1\nb = 20\nd = 4\ne = 5\nf = 6\n")
            summary = compute_python_line_diff_summary(py_new, py_old)
            self.assertEqual(summary, "+3 eklendi, -2 silindi/değişti")

            self.assertEqual(compute_python_line_diff_summary(py_old, py_old), "İçerik aynı (tarih farklı)")
            self.assertEqual(compute_python_line_diff_summary(py_new, py_old, max_bytes=5), "Büyük dosya (sağ tık: Değişenler)")

            eol_old = os.path.join(dst_dir, "eol.py")
            eol_new = os.path.join(src_dir, "eol.py")
            with open(eol_old, "wb") as fh:
                fh.write(b"x = 1\ny = 2\n")
            with open(eol_new, "wb") as fh:
                fh.write(b"x = 1\r\ny = 2\r\n")
            self.assertEqual(compute_python_line_diff_summary(eol_new, eol_old), "Satır sonu farkı (CRLF/LF)")

            # 2. AnalysisCategoryDialog: sadece .py satırı güncellenir, .txt satırı değişmeden kalır
            txt_old = os.path.join(dst_dir, "readme.txt")
            txt_new = os.path.join(src_dir, "readme.txt")
            with open(txt_old, "w", encoding="utf-8") as fh:
                fh.write("v1\n")
            with open(txt_new, "w", encoding="utf-8") as fh:
                fh.write("v2\n")

            items = [
                {
                    "name": "app.py",
                    "rel_path": "app.py",
                    "size_bytes": 30,
                    "size_str": "30 B",
                    "source_folder_parts": [src_dir],
                    "target_file_path": py_old,
                    "action": "UPDATED",
                },
                {
                    "name": "readme.txt",
                    "rel_path": "readme.txt",
                    "size_bytes": 10,
                    "size_str": "10 B",
                    "source_folder_parts": [src_dir],
                    "target_file_path": txt_old,
                    "action": "UPDATED",
                },
            ]
            root = ctk.CTk()
            root.withdraw()
            try:
                import threading
                gate = threading.Event()
                orig_compute = compute_python_line_diff_summary

                def _gated_compute(s_p, b_p):
                    gate.wait(timeout=2.0)
                    return orig_compute(s_p, b_p)

                with mock.patch("ib_ui.dialogs.ib_analysis_list_dialog._resolve_local_dir_from_parts", return_value=src_dir), \
                        mock.patch("ib_ui.dialogs.ib_analysis_list_dialog.compute_python_line_diff_summary", side_effect=_gated_compute):
                    dlg = AnalysisCategoryDialog(root, "Güncellenen Dosyalar", items, "UPDATED")
                    root.update()
                    pending_by_name = {
                        dlg.tree.item(rid, "values")[0]: (
                            dlg.tree.item(rid, "values")[3],
                            tuple(dlg.tree.item(rid, "tags") or ()),
                        )
                        for rid in dlg.tree.get_children()
                    }
                    self.assertEqual(pending_by_name["app.py"], ("Hesaplanıyor...", ("py_diff_pending",)))
                    self.assertEqual(pending_by_name["readme.txt"], ("Hedefte farklı/eski", ()))
                    gate.set()
                    for _ in range(60):
                        root.update()
                        if items[0].get("_py_diff_summary") and items[0].get("_py_diff_summary") != "Hesaplanıyor...":
                            break
                        time.sleep(0.02)
                    root.update()
                self.assertEqual(items[0].get("_py_diff_summary"), "+3 eklendi, -2 silindi/değişti")
                self.assertIsNone(items[1].get("_py_diff_summary"))
                reasons_by_name = {
                    dlg.tree.item(rid, "values")[0]: (
                        dlg.tree.item(rid, "values")[3],
                        tuple(dlg.tree.item(rid, "tags") or ()),
                    )
                    for rid in dlg.tree.get_children()
                }
                self.assertEqual(reasons_by_name["app.py"], ("+3 eklendi, -2 silindi/değişti", ("py_diff_done",)))
                self.assertEqual(reasons_by_name["readme.txt"], ("Hedefte farklı/eski", ()))
                dlg.destroy()
            finally:
                _destroy_py_test_root(root)

    def test_updated_analysis_dialog_defaults_to_rel_path_sort(self):
        """Güncellenen Dosyalar penceresinin varsayılan olarak Göreli Yol sütununa göre artan sırada açıldığını doğrular."""
        import customtkinter as ctk
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog

        items = [
            {"name": "a.txt", "rel_path": "z_dir\\a.txt", "size_bytes": 5000, "size_str": "5 KB", "action": "UPDATED"},
            {"name": "z.txt", "rel_path": "a_dir\\z.txt", "size_bytes": 100, "size_str": "100 B", "action": "UPDATED"},
            {"name": "b.txt", "rel_path": "a_dir\\b.txt", "size_bytes": 900, "size_str": "900 B", "action": "UPDATED"},
        ]
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = AnalysisCategoryDialog(root, "🟡 Güncellenen Dosyalar", items, "UPDATED")
            root.update()
            self.assertEqual(dlg._sort_col, "rel_path")
            self.assertFalse(dlg._sort_desc)
            self.assertEqual(dlg.tree.heading("rel_path", "text"), "Göreli Yol ▲")
            ordered_paths = [dlg.tree.item(rid, "values")[1] for rid in dlg.tree.get_children()]
            self.assertEqual(ordered_paths, ["a_dir\\b.txt", "a_dir\\z.txt", "z_dir\\a.txt"])

            dlg.sort_by("rel_path")
            self.assertEqual(dlg.tree.heading("rel_path", "text"), "Göreli Yol ▼")
            desc_paths = [dlg.tree.item(rid, "values")[1] for rid in dlg.tree.get_children()]
            self.assertEqual(desc_paths, ["z_dir\\a.txt", "a_dir\\z.txt", "a_dir\\b.txt"])
            dlg.destroy()

            dlg_new = AnalysisCategoryDialog(root, "🟢 Yeni Dosyalar", items, "NEW")
            root.update()
            self.assertEqual(dlg_new._sort_col, "size")
            self.assertTrue(dlg_new._sort_desc)
            dlg_new.destroy()
        finally:
            _destroy_py_test_root(root)

    def test_temp_run_default_preserves_original_file_and_dirty_state(self):
        """F5 varsayılan olarak Temp Run ile çalışır: orijinal dosyayı değiştirmez ve is_dirty durumunu korur."""
        import customtkinter as ctk
        from ib_editor.ib_py_editor_dialog import PyEditorDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "demo.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("print('ESKI_DEGER')\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, read_only=False, source_context="local")
                ed.update()
                self.assertEqual(ed.console_panel.config_bar.get_run_mode(), "Temp Run")

                ed.code_text.delete("1.0", "end")
                ed.code_text.insert("1.0", "print('YENI_DENEME')\n")
                ed.is_dirty = True

                self.assertTrue(ed.run_current_script())
                for _ in range(80):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code: 0" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)

                out_txt = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn("YENI_DENEME", out_txt)
                self.assertTrue(ed.is_dirty)
                with open(py_path, "r", encoding="utf-8") as fh:
                    disk_txt = fh.read()
                self.assertEqual(disk_txt, "print('ESKI_DEGER')\n")
                self.assertIsNone(ed.runner._temp_script_path)
                ed.is_dirty = False
                ed._on_close()
            finally:
                _destroy_py_test_root(root)


if __name__ == "__main__":
    unittest.main()
