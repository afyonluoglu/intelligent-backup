"""Word / Yazdırma (Açık Sayfa) CF_HTML pano dışa aktarımı için izole regresyon test paketi."""

import os
import re
import tempfile
import tkinter as tk
import types
import unittest
from unittest.mock import MagicMock, patch
from PIL import Image

from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_rich_clipboard import (
    _adapt_color_for_white_bg,
    build_cf_html_bytes,
    build_markdown_preview_rich_html,
    build_python_selection_rich_html,
    copy_rich_html_to_clipboard,
)


class RichClipboardTests(unittest.TestCase):
    """CF_HTML bayt ofsetleri, Light+ Python kodu ve Biçimli Markdown Word çıktısını doğrular."""

    def test_cf_html_header_byte_offsets_with_turkish_and_emoji(self):
        """UTF-8 çok baytlı Türkçe karakter ve emojilerde CF_HTML bayt ofsetleri birebir dilimi göstermelidir."""
        frag = '<p style="color:#1F2328;">🎨 ŞğİöüÇ Örnek</p>'
        payload = build_cf_html_bytes(frag)
        header_txt = payload.decode("utf-8", errors="strict")

        offsets = {}
        for key in ("StartHTML", "EndHTML", "StartFragment", "EndFragment"):
            m = re.search(rf"{key}:(\d+)", header_txt)
            self.assertIsNotNone(m)
            offsets[key] = int(m.group(1))

        self.assertEqual(offsets["EndHTML"], len(payload))
        self.assertEqual(
            payload[offsets["StartFragment"]:offsets["EndFragment"]].decode("utf-8"),
            frag,
        )
        html_part = payload[offsets["StartHTML"]:offsets["EndHTML"]].decode("utf-8")
        self.assertTrue(html_part.startswith("<html>"))
        self.assertTrue(html_part.endswith("</html>"))

    def test_python_selection_and_full_rich_html_light_palette(self):
        """Python editöründen tam veya kısmi seçim açık sayfa Light+ renkleri ve font boyutuyla HTML üretmelidir."""
        root = tk.Tk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            sample = 'def hesapla(x):\n    # Türkçe yorum\n    return "merhaba" + str(42)\n'
            tb.insert("1.0", sample)

            frag_full, plain_full, partial_full = build_python_selection_rich_html(
                tb, font_size=15, use_selection=True
            )
            self.assertFalse(partial_full)
            self.assertIn("def hesapla", plain_full)
            self.assertIn("font-size:15pt", frag_full)
            self.assertIn("Consolas", frag_full)
            self.assertIn("#F6F8FA", frag_full)
            self.assertIn("#0000FF", frag_full)
            self.assertIn("#008000", frag_full)
            self.assertIn("#A31515", frag_full)
            self.assertIn("#098658", frag_full)

            tb.tag_add("sel", "2.4", "3.13")
            frag_sel, plain_sel, partial_sel = build_python_selection_rich_html(
                tb, font_size=14, use_selection=True
            )
            self.assertTrue(partial_sel)
            self.assertEqual(plain_sel, '# Türkçe yorum\n    return "m')
            self.assertIn("font-size:14pt", frag_sel)
            self.assertIn("#008000", frag_sel)
        finally:
            destroy_tk_root(root)

    def test_markdown_preview_rich_html_partial_and_full_with_table_image_code(self):
        """Biçimli MD önizlemesi başlık, tablo, callout, yerel görsel ve Python bloğunu Word HTML olarak üretmelidir."""
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = os.path.join(tmpdir, "ornek.png")
            Image.new("RGB", (24, 24), "#2b6ebb").save(img_path)

            md_doc = (
                "# Rapor Başlığı\n\n"
                'Normal ve **kalın** ile <span style="color:#ffffff">parlak metin</span> '
                've <span style="color:#f5c542">sarı</span>.\n\n'
                "> [!NOTE]\n"
                "> Önemli açıklama satırı\n\n"
                "| Ad | Değer |\n"
                "| --- | --- |\n"
                "| Hız | 100 |\n\n"
                "![Örnek Resim](ornek.png)\n\n"
                "```python\n"
                "def selam():\n"
                '    return "ok"\n'
                "```\n"
            )

            root = tk.Tk()
            root.withdraw()
            try:
                tb = tk.Text(root)
                render_markdown_to_text(tb, md_doc, base_size=12, base_dir=tmpdir, img_max_w=420)

                frag_all, plain_all, is_part_all = build_markdown_preview_rich_html(
                    tb, base_size=12, use_selection=True
                )
                self.assertFalse(is_part_all)
                self.assertIn("Rapor Başlığı", plain_all)
                self.assertIn("<h1", frag_all)
                self.assertIn('<font face="Segoe UI" color="#0F3D75">', frag_all)
                self.assertIn("font-weight:bold", frag_all)
                self.assertNotIn("color:#ffffff;\">parlak metin", frag_all.lower())
                yellow_adapted = _adapt_color_for_white_bg("#f5c542", tb)
                self.assertIn(yellow_adapted, frag_all)
                self.assertIn("#EEF5FC", frag_all)
                self.assertIn("#F8FAFC", frag_all)
                self.assertIn("<i>", frag_all)
                self.assertIn("<table", frag_all)
                self.assertIn("#1F4E79", frag_all)
                self.assertIn("<img src=\"file:///", frag_all)
                self.assertIn("ornek.png", frag_all)
                self.assertIn("#0000FF", frag_all)

                tb.tag_add("sel", "1.2", "1.13")
                frag_part, plain_part, is_part = build_markdown_preview_rich_html(
                    tb, base_size=12, use_selection=True
                )
                self.assertTrue(is_part)
                self.assertEqual(plain_part, "por Başlığı")
                self.assertIn("<h1", frag_part)
            finally:
                try:
                    root.destroy()
                except Exception:
                    pass

    def test_copy_rich_html_to_clipboard_writes_cf_html_and_unicode_via_mock(self):
        """copy_rich_html_to_clipboard win32clipboard panosuna hem HTML Format hem CF_UNICODETEXT yazmalıdır."""
        fake_w32 = types.SimpleNamespace(
            CF_UNICODETEXT=13,
            RegisterClipboardFormat=MagicMock(return_value=49152),
            OpenClipboard=MagicMock(),
            EmptyClipboard=MagicMock(),
            SetClipboardData=MagicMock(),
            CloseClipboard=MagicMock(),
        )
        with patch.dict("sys.modules", {"win32clipboard": fake_w32}):
            ok, err = copy_rich_html_to_clipboard("<p>Merhaba</p>", "Merhaba")
        self.assertTrue(ok)
        self.assertEqual(err, "")
        fake_w32.EmptyClipboard.assert_called_once()
        fake_w32.CloseClipboard.assert_called_once()
        self.assertEqual(fake_w32.SetClipboardData.call_count, 2)
        first_call, second_call = fake_w32.SetClipboardData.call_args_list
        self.assertEqual(first_call.args[0], 49152)
        self.assertIsInstance(first_call.args[1], bytes)
        self.assertIn(b"StartFragment:", first_call.args[1])
        self.assertTrue(first_call.args[1].endswith(b"\x00"))
        self.assertEqual(second_call.args, (13, "Merhaba"))

    def test_adapt_color_for_white_bg_preserves_yellow_green_and_darkens_white(self):
        """Parlak renkler (sarı/yeşil/isimli) tonunu koruyarak beyaz kağıda koyulaştırılmalı, beyaz koyu mürekkebe dönmelidir."""
        def _lum(hx):
            h = hx.lstrip("#")
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return r, g, b, (0.299 * r + 0.587 * g + 0.114 * b)

        y_col = _adapt_color_for_white_bg("#f5c542")
        yr, yg, yb, y_lum = _lum(y_col)
        self.assertLessEqual(y_lum, 145)
        self.assertGreater(yr, yb)
        self.assertGreater(yg, yb)

        g_col = _adapt_color_for_white_bg("#6BFD47")
        gr, gg, gb, g_lum = _lum(g_col)
        self.assertLessEqual(g_lum, 145)
        self.assertGreater(gg, gr)
        self.assertGreater(gg, gb)

        self.assertEqual(_adapt_color_for_white_bg("#ffffff"), "#1F2328")

        root = tk.Tk()
        root.withdraw()
        try:
            o_col = _adapt_color_for_white_bg("orange", root)
            orr, _og, ob, o_lum = _lum(o_col)
            self.assertLessEqual(o_lum, 145)
            self.assertGreater(orr, ob)
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
