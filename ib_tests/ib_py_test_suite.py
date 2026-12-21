import os
import tempfile
import types
import unittest
from unittest.mock import patch
import customtkinter as ctk
from ib_editor.ib_py_editor_dialog import PyEditorDialog


def _destroy_py_test_root(root):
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


class TestPyEditorFeatures(unittest.TestCase):
    """Python Editör (ib_py_*) modülleri için izole regresyon testleri."""

    def test_py_editor_undo_redo_clipboard_and_context_menu(self):
        """FAZ 1.3: Undo/Redo yığını, Kes/Kopyala/Yapıştır/Tümünü Seç ve düzenleme bağlam menüsünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "edit_ops.py")
            initial = "a = 1\nb = 2\n"
            with open(py_path, "w", encoding="utf-8") as f:
                f.write(initial)

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Undo yapılandırması ve ilk yükleme koruması
                self.assertEqual(int(ed.code_text.cget("undo")), 1)
                self.assertEqual(int(ed.code_text.cget("autoseparators")), 1)
                self.assertEqual(int(ed.code_text.cget("maxundo")), -1)
                ed.undo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), initial)

                # Düzenleme, Geri Al (Undo) ve Yinele (Redo)
                ed.code_text.edit_separator()
                ed.code_text.insert("end", "c = 3\n")
                ed.code_text.edit_separator()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "a = 1\nb = 2\nc = 3\n")

                ed.undo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), initial)

                ed.redo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "a = 1\nb = 2\nc = 3\n")

                # Tümünü Seç, Kes ve Yapıştır
                ed.select_all_text()
                self.assertEqual(ed.code_text.get("sel.first", "sel.last"), "a = 1\nb = 2\nc = 3\n")

                ed.cut_selected_text()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "")

                ed.paste_from_clipboard()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "a = 1\nb = 2\nc = 3\n")

                # Düzenleme modunda sağ tık bağlam menüsü öğeleri
                ev = types.SimpleNamespace(x_root=10, y_root=10)
                with patch.object(ed, "_popup_context_menu"):
                    ed.show_context_menu(ev)
                end_idx = ed.context_menu.index("end")
                edit_labels = [
                    ed.context_menu.entrycget(i, "label")
                    for i in range(end_idx + 1)
                    if ed.context_menu.type(i) == "command"
                ]
                for expected in ("↩️ Geri Al (Ctrl+Z)", "↪️ Yinele (Ctrl+Y)", "✂️ Kes (Ctrl+X)",
                                 "📋 Kopyala (Ctrl+C)", "📥 Yapıştır (Ctrl+V)", "☑️ Tümünü Seç (Ctrl+A)"):
                    self.assertIn(expected, edit_labels)

                # Salt-okunur modda Undo/Kes/Yapıştır engellenir ve düzenleme menüleri gizlenir
                ed.set_read_only(True)
                ed.undo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "a = 1\nb = 2\nc = 3\n")
                with patch.object(ed, "_popup_context_menu"):
                    ed.show_context_menu(ev)
                end_ro = ed.context_menu.index("end")
                ro_labels = [
                    ed.context_menu.entrycget(i, "label")
                    for i in range(end_ro + 1)
                    if ed.context_menu.type(i) == "command"
                ]
                self.assertNotIn("✂️ Kes (Ctrl+X)", ro_labels)
                self.assertNotIn("📥 Yapıştır (Ctrl+V)", ro_labels)
                ed.destroy()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_debounced_viewport_highlight_and_dynamic_gutter(self):
        """FAZ 1.4: Debounced renklendirme, 1000+ satır viewport optimizasyonu ve dinamik gutter güncellemesini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            large_py = os.path.join(tmp_dir, "large.py")
            lines = [f"def fn_{i}():\n" if i % 2 == 0 else f"    return {i}\n" for i in range(1, 1101)]
            with open(large_py, "w", encoding="utf-8") as f:
                f.writelines(lines)

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, large_py, source_context="local")
                ed.update()

                # Büyük dosyada başlangıçta yalnızca görünür aralık + tampon boyanır, 1050. satır boyanmaz
                self.assertGreater(len(ed.code_text.tag_ranges("py_keyword")), 0)
                self.assertNotIn("py_keyword", ed.code_text.tag_names("1050.0"))

                # 1050. satıra kaydırılıp _run_rehighlight çalıştırıldığında o aralık boyanır
                ed.code_text.see("1050.0")
                ed.update()
                ed._run_rehighlight()
                self.assertIn("py_keyword", ed.code_text.tag_names("1050.0"))

                # Dinamik gutter: satır eklendiğinde satır sayısı ve gutter güncellenir, kaydırma korunur
                prev_gutter_count = ed._gutter_line_count
                ed.code_text.insert("end", "def fn_extra():\n    pass\n")
                ed._on_text_modified()
                self.assertGreater(ed._gutter_line_count, prev_gutter_count)
                self.assertIn(str(ed._gutter_line_count), ed.gutter.get("1.0", "end-1c"))

                # Debounce zamanlayıcısı planlanır ve ikinci çağrıda öncekini yeniler
                ed._schedule_rehighlight(delay_ms=200)
                first_id = ed._rehighlight_after_id
                self.assertIsNotNone(first_id)
                ed._schedule_rehighlight(delay_ms=200)
                self.assertIsNotNone(ed._rehighlight_after_id)
                self.assertNotEqual(first_id, ed._rehighlight_after_id)
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
                self.assertIsNone(ed._rehighlight_after_id)
            finally:
                _destroy_py_test_root(root)

    def test_py_runner_execution_stop_and_console_panel(self):
        """FAZ 1.5: İzole PythonCodeRunner stdout/stderr/exit, sonsuz döngü stop() ve bölünebilir alt konsolu doğrular."""
        import time
        from ib_editor.ib_py_runner import PythonCodeRunner

        with tempfile.TemporaryDirectory() as tmp_dir:
            ok_py = os.path.join(tmp_dir, "ok_script.py")
            with open(ok_py, "w", encoding="utf-8") as f:
                f.write('import sys\nprint("MERHABA_STDOUT")\nprint("HATA_STDERR", file=sys.stderr)\n')

            loop_py = os.path.join(tmp_dir, "loop_script.py")
            with open(loop_py, "w", encoding="utf-8") as f:
                f.write("import time\nwhile True:\n    time.sleep(0.05)\n")

            # Doğrudan PythonCodeRunner ile sonsuz döngü durdurma testi
            from ib_tests.ib_test_helpers import wait_until
            runner = PythonCodeRunner()
            self.assertTrue(runner.start(loop_py, cwd=tmp_dir))
            self.assertTrue(wait_until(lambda: runner.is_running, timeout_sec=2.0))
            self.assertTrue(runner.stop())
            events = []
            for _ in range(40):
                events.extend(runner.drain_events())
                if any(ev[0] == "exit" for ev in events):
                    break
                time.sleep(0.03)
            exit_evs = [ev for ev in events if ev[0] == "exit"]
            self.assertEqual(len(exit_evs), 1)
            self.assertTrue(exit_evs[0][3])  # stopped == True

            # PyEditorDialog üzerinde alt konsol aç/kapat ve F5 ile betik çalıştırma
            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, ok_py, source_context="local")
                ed.update()
                self.assertFalse(ed.console_visible)
                self.assertTrue(ed.run_current_script())
                self.assertTrue(ed.console_visible)

                for _ in range(60):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code: 0" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)

                out_txt = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn("MERHABA_STDOUT", out_txt)
                self.assertIn("HATA_STDERR", out_txt)
                self.assertIn("Exit Code: 0", ed.console_panel.exit_badge.cget("text"))

                ed.toggle_console_panel(show=False)
                self.assertFalse(ed.console_visible)
                ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_find_and_replace_options_and_single_undo(self):
        """FAZ 2.1: Bul/Değiştir (Ctrl+H), Aa/\\b/Regex seçenekleri, hatalı regex koruması ve tek Undo bloğunda Tümünü Değiştir."""
        from ib_editor.ib_py_editor_ops import find_text_matches

        # Saf arama motoru testleri (Aa, \b, Regex ve geçersiz regex koruması)
        sample = "foo Foo foobar\nfoo_1 = 10\nfoo = 20\n"
        m_ci, err = find_text_matches(sample, "foo", case_sensitive=False)
        self.assertIsNone(err)
        self.assertEqual(len(m_ci), 5)

        m_cs, _ = find_text_matches(sample, "Foo", case_sensitive=True)
        self.assertEqual(len(m_cs), 1)

        m_ww, _ = find_text_matches(sample, "foo", case_sensitive=True, whole_word=True)
        self.assertEqual(len(m_ww), 2)

        m_rx, _ = find_text_matches(sample, r"foo(?:_\d+)?", case_sensitive=True, use_regex=True, whole_word=True)
        self.assertEqual(len(m_rx), 3)

        m_bad, bad_err = find_text_matches(sample, r"[unclosed", use_regex=True)
        self.assertEqual(m_bad, [])
        self.assertIsNotNone(bad_err)

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "find_rep.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write(sample)

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                ed.toggle_replace_bar(show=True)
                self.assertTrue(ed.replace_bar_visible)

                # Hatalı regex çökmeden uyarı gösterir
                ed.toggle_search_option("use_regex")
                ed.search_var.set("[bad(")
                ed.perform_search()
                self.assertEqual(ed.search_count_lbl.cget("text"), "⚠️ Regex")
                self.assertIn("Hatalı regex", ed.replace_status_lbl.cget("text"))
                ed.toggle_search_option("use_regex")

                # Case-sensitive + Whole Word tekli değiştirme
                ed.toggle_search_option("case_sensitive")
                ed.toggle_search_option("whole_word")
                ed.search_var.set("foo")
                ed.replace_var.set("bar")
                ed.perform_search()
                self.assertEqual(len(ed._search_matches), 2)
                self.assertTrue(ed.replace_current_match())
                self.assertEqual(len(ed._search_matches), 1)
                self.assertIn("bar Foo foobar", ed.code_text.get("1.0", "end-1c"))

                # Tümünü Değiştir tek Undo bloğu içinde geri alınabilir
                ed.toggle_search_option("case_sensitive")
                ed.toggle_search_option("whole_word")
                ed.search_var.set("foo")
                ed.replace_var.set("baz")
                before_all = ed.code_text.get("1.0", "end-1c")
                replaced = ed.replace_all_matches()
                self.assertEqual(replaced, 4)
                self.assertNotIn("foo", ed.code_text.get("1.0", "end-1c").lower())

                ed.undo_edit()
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), before_all)

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_smart_indentation(self):
        """FAZ 2.2: Akıllı Enter (+4/-4), Tab/Shift-Tab blok kaydırma ve akıllı Backspace davranışlarını doğrular."""
        from ib_editor.ib_py_editor_ops import compute_smart_newline_indent

        self.assertEqual(compute_smart_newline_indent("def foo():"), "    ")
        self.assertEqual(compute_smart_newline_indent("    if x == '#':  # yorum"), "        ")
        self.assertEqual(compute_smart_newline_indent("        return 42"), "    ")
        self.assertEqual(compute_smart_newline_indent("        pass"), "    ")
        self.assertEqual(compute_smart_newline_indent("    x = 1"), "    ")

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "indent.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("def demo():\n    x = 1\n    y = 2\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # ':' sonrası Enter +4 boşluk ekler
                ed.code_text.mark_set("insert", "1.end")
                ed._on_smart_return()
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "    ")

                # Satır başında 4 boşluk varken Backspace tek seferde 4 boşluğu siler
                ed.code_text.mark_set("insert", "2.4")
                res = ed._on_smart_backspace()
                self.assertEqual(res, "break")
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "")

                # Çoklu satır seçiminde Tab sağa, Shift+Tab sola kaydırır
                ed.code_text.tag_remove("sel", "1.0", "end")
                ed.code_text.tag_add("sel", "3.0", "4.end")
                ed._on_smart_tab()
                self.assertEqual(ed.code_text.get("3.0", "3.end"), "        x = 1")
                self.assertEqual(ed.code_text.get("4.0", "4.end"), "        y = 2")

                ed._on_smart_shift_tab()
                self.assertEqual(ed.code_text.get("3.0", "3.end"), "    x = 1")
                self.assertEqual(ed.code_text.get("4.0", "4.end"), "    y = 2")

                # Tek imleçte Tab 4 boşluk ekler
                ed.code_text.tag_remove("sel", "1.0", "end")
                ed.code_text.mark_set("insert", "2.0")
                ed._on_smart_tab()
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "    ")

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_auto_pair_wrap_and_bracket_matching(self):
        """FAZ 2.3: Otomatik parantez/tırnak kapatma, overtype, seçim sarmalama ve eşleşen parantez vurgulamayı doğrular."""
        from ib_editor.ib_py_editor_ops import find_matching_bracket

        self.assertEqual(find_matching_bracket("fn(a, [1, 2])", 3), (2, 12))
        self.assertEqual(find_matching_bracket("fn(a, [1, 2])", 13), (2, 12))
        self.assertEqual(find_matching_bracket("fn(a, [1, 2])", 7), (6, 11))
        self.assertIsNone(find_matching_bracket("fn(a", 3))

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "pairs.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("val = x\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Seçili metni '(' ile sarmalama -> (x)
                ed.code_text.tag_add("sel", "1.6", "1.7")
                ev_open = types.SimpleNamespace(char="(", state=0)
                self.assertEqual(ed._on_auto_pair_key(ev_open), "break")
                self.assertEqual(ed.code_text.get("1.0", "1.end"), "val = (x)")

                # Otomatik kapatma ve overtype atlama
                ed.code_text.tag_remove("sel", "1.0", "end")
                ed.code_text.mark_set("insert", "1.end")
                ed.code_text.insert("insert", "\n")
                ev_sq = types.SimpleNamespace(char="[", state=0)
                self.assertEqual(ed._on_auto_pair_key(ev_sq), "break")
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "[]")
                self.assertEqual(ed.code_text.index("insert"), "2.1")

                ev_sq_close = types.SimpleNamespace(char="]", state=0)
                self.assertEqual(ed._on_auto_pair_key(ev_sq_close), "break")
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "[]")
                self.assertEqual(ed.code_text.index("insert"), "2.2")

                # Eşleşen parantez vurgusu (bracket_match)
                ed.code_text.mark_set("insert", "1.9")
                ed._update_cursor_status()
                ranges = [str(r) for r in ed.code_text.tag_ranges("bracket_match")]
                self.assertEqual(ranges, ["1.6", "1.7", "1.8", "1.9"])

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_editor_line_manipulations(self):
        """FAZ 2.4: Ctrl+/ yorum aç-kapat, Ctrl+D çoğaltma, Alt+Up/Down satır taşıma ve Ctrl+Shift+K satır silmeyi doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "lines.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write("    a = 1\n    b = 2\n    c = 3")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Çoklu satır yorum ekle ve kaldır (Ctrl+/)
                ed.code_text.tag_add("sel", "1.0", "2.end")
                ed.toggle_comment_lines()
                self.assertEqual(ed.code_text.get("1.0", "1.end"), "    # a = 1")
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "    # b = 2")
                ed.toggle_comment_lines()
                self.assertEqual(ed.code_text.get("1.0", "1.end"), "    a = 1")
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "    b = 2")

                # Satır çoğaltma (Ctrl+D)
                ed.code_text.tag_remove("sel", "1.0", "end")
                ed.code_text.mark_set("insert", "1.5")
                ed.duplicate_selection_or_line()
                self.assertEqual(ed.code_text.get("1.0", "2.end"), "    a = 1\n    a = 1")

                # Satır aşağı/yukarı taşıma (Alt+Down / Alt+Up)
                ed.code_text.mark_set("insert", "1.4")
                ed.move_lines_vertical(1)
                ed.move_lines_vertical(1)
                self.assertEqual(ed.code_text.get("3.0", "3.end"), "    a = 1")
                ed.move_lines_vertical(-1)
                self.assertEqual(ed.code_text.get("2.0", "2.end"), "    a = 1")

                # Aktif satır silme ve sütun hizasını koruma (Ctrl+Shift+K)
                ed.code_text.mark_set("insert", "2.6")
                ed.delete_current_line()
                self.assertEqual(ed.code_text.index("insert"), "2.6")
                self.assertEqual(ed.code_text.get("1.0", "end-1c"), "    a = 1\n    b = 2\n    c = 3")

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_runner_clickable_traceback_and_interactive_stdin(self):
        """FAZ 2.5: Tıklanabilir Traceback ayrıştırma/satıra zıplama ve etkileşimli input() (stdin) desteğini doğrular."""
        import time
        from ib_editor.ib_py_runner import parse_traceback_links

        tb_sample = '  File "C:\\demo\\app.py", line 42, in main\nZeroDivisionError: division by zero\n'
        links = parse_traceback_links(tb_sample)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0][2], "C:\\demo\\app.py")
        self.assertEqual(links[0][3], 42)

        with tempfile.TemporaryDirectory() as tmp_dir:
            err_py = os.path.join(tmp_dir, "err_script.py")
            with open(err_py, "w", encoding="utf-8") as f:
                f.write("x = 1\ny = 2\nz = 1 / 0\n")

            inp_py = os.path.join(tmp_dir, "inp_script.py")
            with open(inp_py, "w", encoding="utf-8") as f:
                f.write('ad = input("Ad: ")\nprint("SELAM_" + ad)\n')

            root = ctk.CTk()
            root.withdraw()
            try:
                # Tıklanabilir Traceback testi
                ed = PyEditorDialog(root, err_py, source_context="local")
                ed.update()
                ed.run_current_script()
                for _ in range(60):
                    ed._poll_runner_queue()
                    root.update()
                    if not ed.runner.is_running and "Exit Code:" in ed.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)
                self.assertGreater(len(ed.console_panel.console_text.tag_ranges("tb_link")), 0)
                self.assertEqual(ed._on_traceback_link_click(err_py, 3), "same_file")
                self.assertEqual(ed.code_text.index("insert"), "3.0")
                self.assertGreater(len(ed.code_text.tag_ranges("error_jump_line")), 0)
                ed._on_close()

                # Etkileşimli input() (stdin) testi
                from ib_tests.ib_test_helpers import wait_until
                ed_in = PyEditorDialog(root, inp_py, source_context="local")
                ed_in.update()
                ed_in.run_current_script()
                self.assertTrue(wait_until(lambda: ed_in.runner.is_running, timeout_sec=2.0, on_tick=root.update))
                ed_in.console_panel.stdin_var.set("Antigravity")
                self.assertTrue(ed_in.console_panel._submit_stdin())
                for _ in range(60):
                    ed_in._poll_runner_queue()
                    root.update()
                    if not ed_in.runner.is_running and "Exit Code: 0" in ed_in.console_panel.exit_badge.cget("text"):
                        break
                    time.sleep(0.03)
                out_txt = ed_in.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn(">>> Antigravity", out_txt)
                self.assertIn("SELAM_Antigravity", out_txt)
                ed_in._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_diagnostics_syntax_status_bar_and_line_guide(self):
        """FAZ 2.6: Canlı ast.parse kontrolü, gutter hata işareti, gelişmiş durum çubuğu ve 80/100/120 kılavuzunu doğrular."""
        from ib_editor.ib_py_diagnostics import check_python_syntax

        ok_res = check_python_syntax("def f(x):\n    return x + 1\n")
        self.assertTrue(ok_res["valid"])

        bad_res = check_python_syntax("def f(x)\n    return x\n")
        self.assertFalse(bad_res["valid"])
        self.assertEqual(bad_res["line"], 1)
        self.assertIsNotNone(bad_res["col"])

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "diag.py")
            long_line = "x = '" + ("a" * 90) + "'\n"
            with open(py_path, "wb") as f:
                f.write(("def ok():\r\n    return 1\r\n" + long_line).encode("utf-8"))

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                # Geçerli kodda yeşil durum, CRLF ve seçili karakter sayısı gösterimi
                self.assertIn("Sözdizimi Geçerli", ed.syntax_status_lbl.cget("text"))
                self.assertIn("CRLF", ed.meta_status_lbl.cget("text"))
                self.assertIn("UTF-8", ed.meta_status_lbl.cget("text"))
                self.assertIn("4 Boşluk", ed.meta_status_lbl.cget("text"))
                ed.code_text.tag_add("sel", "1.0", "1.6")
                ed._update_cursor_status()
                self.assertIn("Seçili: 6 krk", ed.status_lbl.cget("text"))

                # Satır uzunluğu kılavuzu (80) 90+ karakterlik 3. satırı vurgular
                ed.set_line_length_guide(80)
                self.assertIn("80", ed.guide_status_lbl.cget("text"))
                self.assertGreater(len(ed.code_text.tag_ranges("line_guide_overflow")), 0)

                # Hatalı kod girildiğinde syntax_error_line, gutter '●' ve zıplama çalışır
                ed.code_text.insert("2.end", " +\n")
                res = ed.run_syntax_check()
                self.assertFalse(res["valid"])
                self.assertIn("1 Hata", ed.syntax_status_lbl.cget("text"))
                self.assertGreater(len(ed.code_text.tag_ranges("syntax_error_line")), 0)
                self.assertIn("●", ed.gutter.get("1.0", "end-1c"))

                ed.code_text.mark_set("insert", "1.0")
                ed.jump_to_syntax_error()
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), res["line"])

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_diagnostics_ast_outline_panel_and_cache(self):
        """FAZ 3.1: AST Outline çıkarımı, filtreleme, satıra zıplama ve sözdizimi hatasında son önbellek korumasını doğrular."""
        from ib_editor.ib_py_diagnostics import extract_code_outline

        sample = (
            "class Alpha:\n"
            "    def method_one(self):\n"
            "        pass\n"
            "    async def fetch_data(self):\n"
            "        return 1\n"
            "\n"
            "def helper_fn():\n"
            "    return True\n"
        )
        items = extract_code_outline(sample)
        self.assertEqual([i["name"] for i in items], ["Alpha", "method_one", "fetch_data", "helper_fn"])
        self.assertEqual([i["kind"] for i in items], ["class", "def", "async_def", "def"])
        self.assertEqual([i["depth"] for i in items], [0, 1, 1, 0])
        self.assertIsNone(extract_code_outline("def broken(:\n"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "outline.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write(sample)

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                self.assertFalse(ed.outline_visible)
                ed.toggle_outline_panel(show=True)
                self.assertTrue(ed.outline_visible)
                self.assertEqual(ed.outline_listbox.size(), 4)

                # Filtreleme ve tıklayınca ilgili satıra zıplama
                ed.outline_filter_var.set("helper")
                ed._render_outline_list()
                self.assertEqual(ed.outline_listbox.size(), 1)
                ed.outline_listbox.selection_set(0)
                ed._on_outline_select()
                self.assertEqual(ed.code_text.index("insert"), "7.0")

                # Sözdizimi hatasında son geçerli outline önbelleği korunur
                ed.outline_filter_var.set("")
                ed.code_text.insert("end", "\ndef broken(:\n")
                ed.refresh_outline_panel()
                self.assertEqual(len(ed._outline_items), 4)

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_py_diagnostics_autocomplete_candidates_and_popup(self):
        """FAZ 3.2: keyword/builtins/import/AST tamamlama adaylarını ve Ctrl+Space öneri penceresini doğrular."""
        from ib_editor.ib_py_diagnostics import collect_completion_candidates

        code = (
            "import pathlib as plib\n"
            "from datetime import datetime\n"
            "class SampleWorker:\n"
            "    def process_item(self, my_param):\n"
            "        my_local_val = 42\n"
            "        return my_local_val\n"
        )
        cands_my = collect_completion_candidates(code, prefix="my_")
        self.assertIn("my_param", cands_my)
        self.assertIn("my_local_val", cands_my)
        self.assertIn("plib", collect_completion_candidates(code, prefix="pl"))
        self.assertIn("datetime", collect_completion_candidates(code, prefix="date"))
        self.assertIn("return", collect_completion_candidates(code, prefix="ret"))
        self.assertIn("enumerate", collect_completion_candidates(code, prefix="enum"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "ac.py")
            with open(py_path, "w", encoding="utf-8") as f:
                f.write(code + "my_")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_path, source_context="local")
                ed.update()

                ed.code_text.mark_set("insert", "end-1c")
                ed.show_autocomplete_popup()
                self.assertIsNotNone(ed._ac_popup)
                self.assertGreaterEqual(ed._ac_listbox.size(), 2)

                # Aşağı ok ile seçim değiştirip uygula
                first_item = ed._ac_listbox.get(0)
                ed._ac_move_selection(1)
                second_item = ed._ac_listbox.get(int(ed._ac_listbox.curselection()[0]))
                self.assertNotEqual(first_item, second_item)

                ed.apply_autocomplete_selection()
                self.assertIsNone(ed._ac_popup)
                self.assertTrue(ed.code_text.get("1.0", "end-1c").endswith(second_item))

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                _destroy_py_test_root(root)

    def test_atomic_text_undo_groups_edits_and_restores_on_error(self):
        """Merkezi atomic_text_undo bağlam yöneticisinin tek Undo bloğu kurduğunu ve hata halinde autoseparators'ı koruduğunu doğrular."""
        import tkinter as tk
        from ib_editor.ib_py_editor_ops import atomic_text_undo

        root = ctk.CTk()
        root.withdraw()
        try:
            txt = tk.Text(root, undo=True, autoseparators=True)
            txt.insert("1.0", "a\nb\nc")
            txt.edit_reset()

            with atomic_text_undo(txt):
                txt.delete("3.0", "3.end")
                txt.insert("3.0", "C")
                txt.delete("1.0", "1.end")
                txt.insert("1.0", "A")

            self.assertEqual(txt.get("1.0", "end-1c"), "A\nb\nC")
            self.assertTrue(bool(txt.cget("autoseparators")))
            txt.edit_undo()
            self.assertEqual(txt.get("1.0", "end-1c"), "a\nb\nc")

            with self.assertRaises(RuntimeError):
                with atomic_text_undo(txt):
                    self.assertFalse(bool(txt.cget("autoseparators")))
                    raise RuntimeError("beklenen test hatası")
            self.assertTrue(bool(txt.cget("autoseparators")))
        finally:
            _destroy_py_test_root(root)


if __name__ == "__main__":
    unittest.main()
