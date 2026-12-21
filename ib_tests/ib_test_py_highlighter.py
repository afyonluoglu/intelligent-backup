"""Büyük Python dosyalarında viewport renklendirme, token önbelleği ve hata sonrası toparlanma regresyon testleri."""

import tkinter as tk
import unittest
from unittest.mock import patch

from ib_editor import ib_syntax_highlighter as hl
from ib_tests.ib_test_helpers import destroy_tk_root


class TestPythonSyntaxHighlighter(unittest.TestCase):
    """Büyük dosya kaydırma, girinti düşüşü, çok satırlı docstring ve hatalı sözdizimi renklendirme testleri."""

    def test_large_file_viewport_highlighting_across_dedent_and_multiline_docstring(self):
        """1000+ satırlı dosyada metot içi (8 boşluk) başlangıçtan 4 boşluklu def satırına geçişte ve çok satırlı docstring içinde renklendirmenin bozulmadığını doğrular."""
        lines = ["class Browser:", "    def __init__(self):"]
        for i in range(3, 96):
            lines.append(f"        self.step_{i} = {i}")
        lines.append('        self.debug_print("✅ Uygulama başlatıldı!")')  # 96
        lines.append("")  # 97
        lines.append("    def create_widgets(self):")  # 98
        lines.append('        """Ana widgetleri olustur"""')  # 99
        lines.append("        # Ana cerceve")  # 100
        lines.append("        self.main_frame = 123")  # 101
        for i in range(102, 150):
            lines.append(f"        self.v_{i} = 'ok'")
        lines.append('        """')  # 150
        for i in range(151, 210):
            lines.append(f"        Cok satirli aciklama satiri {i}")
        lines.append('        """')  # 210
        lines.append("    def after_doc(self):")  # 211
        lines.append("        return True")  # 212
        for i in range(213, 1105):
            lines.append(f"        self.extra_{i} = {i}")
        full_code = "\n".join(lines) + "\n"

        root = tk.Tk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            tb.insert("1.0", full_code)
            hl.setup_python_syntax_tags(tb)

            # 34..180 aralığı: 34. satır __init__ içinde (8 boşluk), 98. satır def (4 boşluk)
            hl.highlight_python_syntax_range(tb, 34, 180, highlight_context_vars=False, full_document=True)

            self.assertIn("py_keyword", tb.tag_names("96.8"))
            self.assertIn("py_string", tb.tag_names("96.26"))
            self.assertIn("py_keyword", tb.tag_names("98.4"))   # def
            self.assertIn("py_builtin", tb.tag_names("98.8"))   # create_widgets
            self.assertIn("py_keyword", tb.tag_names("98.23"))  # self
            self.assertIn("py_comment", tb.tag_names("100.8"))  # # Ana cerceve
            self.assertIn("py_number", tb.tag_names("101.26"))  # 123
            self.assertIn("py_string", tb.tag_names("160.10"))  # çok satırlı docstring içi

            # Kaydırma sonrası aynı metinde token önbelleği yeniden tokenize yapmadan kullanılmalı
            with patch.object(hl, "_tokenize_python_resilient", side_effect=AssertionError("Önbellek kullanılmalıydı")):
                hl.highlight_python_syntax_range(tb, 165, 225, highlight_context_vars=False, full_document=True)

            self.assertIn("py_string", tb.tag_names("185.10"))   # 150'de başlayan docstring devamı
            self.assertIn("py_keyword", tb.tag_names("211.4"))   # def after_doc
            self.assertIn("py_control", tb.tag_names("212.8"))   # return
        finally:
            destroy_tk_root(root)

    def test_resilient_highlighting_recovers_after_indentation_or_token_error(self):
        """Girinti hatası veya kapatılmamış dize sonrası kalan satırların renklendirilmeye devam ettiğini doğrular."""
        broken_slice = (
            "        self.a = 1\n"
            "        self.b = 2\n"
            "    def next_func(self):\n"
            "        # yorum satiri\n"
            "        return 42\n"
        )
        root = tk.Tk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            tb.insert("1.0", broken_slice)
            hl.setup_python_syntax_tags(tb)

            # full_document=False (ör. Markdown kod bloğu veya yarım dilim) durumunda da toparlanmalı
            hl.highlight_python_syntax_range(tb, 1, 5, highlight_context_vars=False, full_document=False)

            self.assertIn("py_keyword", tb.tag_names("1.8"))   # self
            self.assertIn("py_keyword", tb.tag_names("3.4"))   # def (dedent sonrası)
            self.assertIn("py_builtin", tb.tag_names("3.8"))   # next_func
            self.assertIn("py_comment", tb.tag_names("4.8"))   # # yorum satiri
            self.assertIn("py_control", tb.tag_names("5.8"))   # return
            self.assertIn("py_number", tb.tag_names("5.15"))   # 42
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
