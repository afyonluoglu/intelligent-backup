"""Python Editör üst komut çubuğu, 6 gruplu ikon araç çubuğu, kod şablonları ve açılır-kapanır Bul/Değiştir testleri."""

import os
import tempfile
import unittest
import customtkinter as ctk

from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_editor.ib_py_run_config import RUN_MODE_TEMP_IN_PLACE
from ib_editor.ib_py_toolbar_mixin import PYTHON_SNIPPETS, build_python_snippet_text
from ib_tests.ib_test_helpers import destroy_tk_root


class TestPyEditorToolbarAndFindBar(unittest.TestCase):
    """Python Editör yeni araç çubuğu, kod şablonları, salt-okunur filtreleme ve birleşik arama şeridi testleri."""

    def test_build_python_snippet_text_variants_and_selection_wrapping(self):
        """Tüm Python kod şablonlarının girintiyi koruduğunu ve try/print şablonlarının seçimi akıllıca işlediğini doğrular."""
        for key, _lbl, _desc in PYTHON_SNIPPETS:
            out = build_python_snippet_text(key, base_indent="    ")
            self.assertTrue(out.startswith("    "), f"'{key}' şablonu temel girintiyi korumadı")

        wrapped_try = build_python_snippet_text(
            "try", base_indent="    ", selected_text="    x = 1\n    y = 2 / x"
        )
        self.assertIn("    try:\n        x = 1\n        y = 2 / x\n    except Exception as exc:", wrapped_try)

        dbg_print = build_python_snippet_text("print", base_indent="        ", selected_text="dosya_yolu")
        self.assertEqual(dbg_print, '        print(f"{dosya_yolu=}")\n')

    def test_toolbar_groups_tooltips_readonly_hiding_and_unified_find_bar(self):
        """Üst bar, 6 gruplu 2. satır ikon çubuğu, salt-okunur gizleme, kod şablonu ekleme ve birleşik Bul/Değiştir akışını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_path = os.path.join(tmp_dir, "demo.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("alpha = 10\nbeta = alpha + 5\nprint(beta)\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = PyEditorDialog(root, py_path, read_only=False)
                dlg.update()

                # 1. Üst bar ve 2. satır ikon çubuğu + 5 grup ayracı + zengin tooltipler
                self.assertEqual(len(dlg._coding_bar_separators), 5)
                self.assertEqual(len(dlg._coding_bar_tooltips), 23)
                self.assertGreaterEqual(len(dlg._top_bar_tooltips), 10)
                for tip in dlg._coding_bar_tooltips + dlg._top_bar_tooltips:
                    self.assertTrue(tip.title)
                    self.assertTrue(tip.description)

                # Kapat düğmesinin üst bardan kaldırıldığını doğrula
                top_texts = [
                    str(w.cget("text")) for w in dlg.top_toolbar.winfo_children()
                    if isinstance(w, ctk.CTkButton)
                ]
                self.assertFalse(any("Kapat" in t for t in top_texts))

                # 2. Birleşik Bul/Değiştir şeridi başlangıçta gizli olmalı
                self.assertFalse(dlg.find_bar_visible)
                self.assertFalse(dlg.replace_bar_visible)
                self.assertFalse(dlg.find_bar.winfo_ismapped())

                # Seçili kelimeyle Ctrl+F açıldığında otomatik doldurma ve eşleşme vurgusu
                dlg.code_text.tag_add("sel", "1.0", "1.5")  # "alpha"
                dlg._focus_search()
                dlg.update()
                self.assertTrue(dlg.find_bar_visible)
                self.assertEqual(dlg.search_var.get(), "alpha")
                self.assertEqual(len(dlg._search_matches), 2)

                # Ctrl+H ile aynı şerit içinde Değiştir satırını aç ve Esc ile tamamen kapat
                dlg.toggle_replace_bar(show=True)
                dlg.update()
                self.assertTrue(dlg.replace_bar_visible)
                dlg._on_escape_key()
                dlg.update()
                self.assertFalse(dlg.find_bar_visible)
                self.assertFalse(dlg.replace_bar_visible)

                # 3. Canlı kod şablonu ekleme: print(f"{var=}") seçili değişkeni silmeden alt satıra eklemeli
                dlg.code_text.tag_remove("sel", "1.0", "end")
                dlg.code_text.tag_add("sel", "1.0", "1.5")  # "alpha"
                self.assertTrue(dlg.insert_python_snippet("print"))
                content_after_print = dlg.code_text.get("1.0", "end-1c")
                self.assertIn("alpha = 10", content_after_print)
                self.assertIn('print(f"{alpha=}")', content_after_print)

                # try/except şablonu seçili satırı sarmalı
                dlg.code_text.tag_remove("sel", "1.0", "end")
                dlg.code_text.tag_add("sel", "1.0", "1.end")
                self.assertTrue(dlg.insert_python_snippet("try"))
                content_after_try = dlg.code_text.get("1.0", "end-1c")
                self.assertIn("try:\n    alpha = 10\nexcept Exception as exc:", content_after_try)

                # 4. Üst bar çalıştırma modu seçicisi alt konsol config_bar ile senkron olmalı
                dlg._on_toolbar_run_mode_changed(RUN_MODE_TEMP_IN_PLACE)
                self.assertEqual(dlg.console_panel.config_bar.get_run_mode(), RUN_MODE_TEMP_IN_PLACE)

                # 5. Salt-okunur modda düzenleme/çalıştırma grupları gizlenmeli, Değiştir engellenmeli
                dlg.set_read_only(True)
                dlg.update()
                self.assertFalse(dlg._file_toolbar_group.winfo_ismapped())
                self.assertFalse(dlg._run_toolbar_group.winfo_ismapped())
                dlg.toggle_replace_bar(show=True)
                self.assertFalse(dlg.replace_bar_visible)
                dlg.toggle_find_bar(show=True, prefill_selection=False)
                self.assertTrue(dlg.find_bar_visible)

                # Düzenleme moduna dönünce dosya ve çalıştırma grupları geri gelmeli
                dlg.set_read_only(False)
                dlg.update()
                self.assertTrue(dlg._file_toolbar_group.winfo_ismapped())
                self.assertTrue(dlg._run_toolbar_group.winfo_ismapped())

                dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_readonly_escape_closes_all_editors_while_edit_mode_stays_open(self):
        """Python, JSON, Markdown ve Word editörlerinde Esc'in kirli düzenlemede açık kalıp temiz/salt-okunurda kapattığını doğrular."""
        from unittest import mock
        from ib_tests.ib_test_docx_diff import _create_test_docx
        from ib_tests.ib_test_helpers import create_test_ctk_root
        from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog
        from ib_ui.viewers.ib_json_viewer_dialog import JsonViewerDialog
        from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_p = os.path.join(tmp_dir, "ro_esc.py")
            js_p = os.path.join(tmp_dir, "ro_esc.json")
            md_p = os.path.join(tmp_dir, "ro_esc.md")
            dx_p = os.path.join(tmp_dir, "ro_esc.docx")
            with open(py_p, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
            with open(js_p, "w", encoding="utf-8") as fh:
                fh.write('{"hello": 1}\n')
            with open(md_p, "w", encoding="utf-8") as fh:
                fh.write("# Hello\nText line\n")
            _create_test_docx(dx_p, headings=[(1, "Hello")], paragraphs=["hello world"])

            root = create_test_ctk_root()
            try:
                # 1. Python Editör: değişiklik varken Esc kapatmaz; temiz düzenlemede ve salt-okunurda kapatır
                py_dlg = PyEditorDialog(root, py_p, read_only=False)
                py_dlg.update()
                py_dlg.code_text.insert("end", "# dirty\n")
                py_dlg._on_text_modified()
                self.assertTrue(py_dlg.is_dirty)
                py_dlg._on_escape_key()
                self.assertTrue(py_dlg.winfo_exists())
                py_dlg.destroy()

                py_clean = PyEditorDialog(root, py_p, read_only=False)
                py_clean.update()
                py_clean._on_escape_key()
                self.assertFalse(py_clean.winfo_exists())

                py_ro = PyEditorDialog(root, py_p, read_only=True)
                py_ro.update()
                py_ro.toggle_find_bar(show=True, prefill_selection=False)
                py_ro._on_escape_key()
                self.assertFalse(py_ro.find_bar_visible)
                self.assertTrue(py_ro.winfo_exists())
                py_ro._on_escape_key()
                self.assertFalse(py_ro.winfo_exists())

                # 2. JSON Editör: değişiklik varken Esc kapatmaz; temiz düzenlemede ve salt-okunurda kapatır
                js_dlg = JsonViewerDialog(root, js_p, read_only=False, source_context="local")
                js_dlg.update()
                js_dlg.code_text.insert("end", " ")
                js_dlg._on_text_modified()
                self.assertTrue(js_dlg.is_dirty)
                js_dlg._on_escape_key()
                self.assertTrue(js_dlg.winfo_exists())
                js_dlg.destroy()

                js_clean = JsonViewerDialog(root, js_p, read_only=False, source_context="local")
                js_clean.update()
                js_clean._on_escape_key()
                self.assertFalse(js_clean.winfo_exists())

                js_ro = JsonViewerDialog(root, js_p, read_only=True, source_context="local")
                js_ro.update()
                js_ro.toggle_find_bar(show=True, prefill_selection=False)
                js_ro._on_escape_key()
                self.assertFalse(js_ro.find_bar_visible)
                self.assertTrue(js_ro.winfo_exists())
                js_ro._on_escape_key()
                self.assertFalse(js_ro.winfo_exists())

                # 3. Markdown Editör: değişiklik varken Esc kapatmaz; temiz düzenlemede ve salt-okunurda kapatır
                md_edit = MarkdownViewerDialog(root, md_p, read_only=False)
                md_edit.update()
                md_edit.doc_text.insert("end", "x")
                md_edit._on_text_modified()
                self.assertTrue(md_edit.is_dirty)
                md_edit._on_escape_key()
                self.assertTrue(md_edit.winfo_exists())
                md_edit.destroy()

                md_clean = MarkdownViewerDialog(root, md_p, read_only=False)
                md_clean.update()
                md_clean._on_escape_key()
                self.assertFalse(md_clean.winfo_exists())

                md_ro = MarkdownViewerDialog(root, md_p, read_only=True)
                md_ro.update()
                md_ro._on_escape_key()
                self.assertFalse(md_ro.winfo_exists())

                # 4. Word Okuyucu: arama metni varsa önce temizler, boşsa pencereyi kapatır
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dx_dlg = DocxViewerDialog(root, dx_p, {"name": "ro_esc.docx"})
                dx_dlg.update()
                dx_dlg.search_var.set("hello")
                dx_dlg._on_search_escape()
                self.assertEqual(dx_dlg.search_var.get(), "")
                self.assertTrue(dx_dlg.winfo_exists())
                dx_dlg._on_search_escape()
                self.assertFalse(dx_dlg.winfo_exists())
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
