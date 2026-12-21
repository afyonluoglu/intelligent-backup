"""Word (.docx) Okuyucu Paket-2A (A4/Akışkan düzen, okuma temaları ve F10 odak modu) testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_theme_mixin import (
    DOCX_THEMES,
    _contrast_ratio,
    _hex_to_rgb,
    _relative_luminance,
    adapt_docx_bg_for_theme,
    adapt_docx_fg_for_theme,
)
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


class _FakeSettingsDB:
    """Testlerde tema ve sayfa düzeni tercihlerini bellekte tutan sahte veritabanı."""

    def __init__(self, initial=None):
        """Başlangıç ayar sözlüğü ile sahte veritabanını başlatır."""
        self.settings = dict(initial or {})

    def get_setting(self, key, default=None):
        """Verilen ayar anahtarını veya yoksa varsayılan değeri döndürür."""
        return self.settings.get(key, default)

    def set_setting(self, key, val):
        """Verilen ayar anahtarını bellekte saklar."""
        self.settings[key] = val


def _build_p2a_docx(out_path: str) -> None:
    """Başlıklı, renkli yazılı ve tablolu örnek .docx dosyası oluşturur."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.styles+xml"/>'
        '</Types>'
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '</w:styles>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Tema ve Düzen Başlığı</w:t></w:r></w:p>'
        '<w:p><w:r><w:rPr><w:color w:val="1E3A8A"/></w:rPr><w:t>Koyu lacivert özel renkli paragraf metni aranan kelime içerir.</w:t></w:r></w:p>'
        '<w:tbl><w:tr>'
        '<w:tc><w:p><w:r><w:t>Sütun 1</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Sütun 2</w:t></w:r></w:p></w:tc>'
        '</w:tr></w:tbl>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/document.xml", doc_xml)


class TestDocxViewerPaket2A(unittest.TestCase):
    """Paket-2A A4/Akışkan düzen, okuma temaları ve Odak modu testleri."""

    def test_theme_color_contrast_adaptation(self):
        """Açık kağıt temasında renklerin korunduğunu, koyu/sepya temalarda kontrastın >= 4.5 olduğunu doğrular."""
        self.assertEqual(adapt_docx_bg_for_theme("#f8fafc", "white"), "#f8fafc")
        self.assertEqual(adapt_docx_fg_for_theme("#1e3a8a", "white"), "#1e3a8a")

        dark_bg = adapt_docx_bg_for_theme("#f8fafc", "dark")
        self.assertLess(_relative_luminance(_hex_to_rgb(dark_bg)), 0.35)

        dark_fg = adapt_docx_fg_for_theme("#1e3a8a", "dark", bg_hex=DOCX_THEMES["dark"]["paper_bg"])
        self.assertGreaterEqual(_contrast_ratio(_hex_to_rgb(dark_fg), _hex_to_rgb(DOCX_THEMES["dark"]["paper_bg"])), 4.5)

        sepia_fg = adapt_docx_fg_for_theme("#fef08a", "sepia", bg_hex=DOCX_THEMES["sepia"]["paper_bg"])
        self.assertGreaterEqual(_contrast_ratio(_hex_to_rgb(sepia_fg), _hex_to_rgb(DOCX_THEMES["sepia"]["paper_bg"])), 4.5)

    def test_reading_theme_switch_and_db_persistence(self):
        """Okuma temaları arası geçişin widget renklerini güncellediğini ve DB'de kalıcı olduğunu doğrular."""
        root = create_test_ctk_root()
        db = _FakeSettingsDB()
        root.db = db
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tema_test.docx")
                _build_p2a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tema_test.docx"})
                root.update()

                self.assertEqual(dlg._reading_theme, "white")
                self.assertEqual(str(dlg.doc_text.cget("bg")).lower(), DOCX_THEMES["white"]["paper_bg"])

                dlg.cycle_reading_theme()
                root.update()
                self.assertEqual(dlg._reading_theme, "sepia")
                self.assertEqual(str(dlg.doc_text.cget("bg")).lower(), DOCX_THEMES["sepia"]["paper_bg"])
                self.assertEqual(db.get_setting("docx_reading_theme"), "sepia")

                dlg.cycle_reading_theme()
                root.update()
                self.assertEqual(dlg._reading_theme, "dark")
                self.assertEqual(dlg._rich_renderer._theme_key, "dark")
                self.assertEqual(str(dlg.doc_text.cget("bg")).lower(), DOCX_THEMES["dark"]["paper_bg"])
                self.assertEqual(db.get_setting("docx_reading_theme"), "dark")
                pos = dlg.doc_text.search("Koyu lacivert", "1.0", "end")
                self.assertTrue(bool(pos))
                rr_tags = [t for t in dlg.doc_text.tag_names(pos) if t.startswith("rr_")]
                self.assertTrue(bool(rr_tags))
                fg_dark = dlg.doc_text.tag_cget(rr_tags[-1], "foreground")
                self.assertGreaterEqual(_contrast_ratio(_hex_to_rgb(fg_dark), _hex_to_rgb(DOCX_THEMES["dark"]["paper_bg"])), 4.5)
                dlg.destroy()

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg2 = DocxViewerDialog(root, docx_path, {"name": "tema_test.docx"})
                root.update()
                self.assertEqual(dlg2._reading_theme, "dark")
                self.assertEqual(str(dlg2.doc_text.cget("bg")).lower(), DOCX_THEMES["dark"]["paper_bg"])
                dlg2.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_page_layout_a4_and_fluid_persistence(self):
        """A4 ortalanmış (800px) ve Akışkan sayfa düzenleri arası geçişin DB ile korunduğunu doğrular."""
        root = create_test_ctk_root()
        db = _FakeSettingsDB()
        root.db = db
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "duzen_test.docx")
                _build_p2a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "duzen_test.docx"})
                root.update()

                self.assertEqual(dlg._page_layout, "a4")
                exp_w = dlg._effective_a4_width()
                p_info = dlg.doc_text.place_info()
                self.assertEqual(str(p_info.get("relwidth", "")), "")
                self.assertEqual(int(p_info.get("width")), exp_w)
                self.assertEqual(str(p_info.get("anchor")), "n")

                dlg.toggle_page_layout()
                root.update()
                self.assertEqual(dlg._page_layout, "fluid")
                self.assertEqual(db.get_setting("docx_page_layout"), "fluid")
                p_info_fluid = dlg.doc_text.place_info()
                self.assertEqual(str(p_info_fluid.get("width", "")), "")
                self.assertEqual(float(p_info_fluid.get("relwidth", 0.0)), 1.0)

                dlg.toggle_page_layout()
                root.update()
                self.assertEqual(dlg._page_layout, "a4")
                p_info_back = dlg.doc_text.place_info()
                self.assertEqual(str(p_info_back.get("relwidth", "")), "")
                self.assertEqual(int(p_info_back.get("width")), exp_w)

                dlg.toggle_page_layout()
                root.update()
                self.assertEqual(dlg._page_layout, "fluid")
                dlg.destroy()

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg2 = DocxViewerDialog(root, docx_path, {"name": "duzen_test.docx"})
                root.update()
                self.assertEqual(dlg2._page_layout, "fluid")
                dlg2.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_focus_mode_f10_and_esc_exit_without_closing(self):
        """Odak modunun araç çubuklarını/panelleri gizlediğini ve Esc'nin pencereyi kapatmadan moddan çıktığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "odak_test.docx")
                _build_p2a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "odak_test.docx"})
                root.update()

                dlg.search_var.set("aranan")
                dlg.perform_search()
                dlg.toggle_search_drawer(show=True)
                root.update()

                self.assertTrue(dlg._toc_visible)
                self.assertTrue(dlg._search_drawer_visible)

                dlg.toggle_focus_mode()
                root.update()
                self.assertTrue(dlg._focus_mode)
                for attr in ("toolbar_frame", "search_bar", "_meta_strip_frame", "toc_frame", "search_drawer_frame", "footer_frame"):
                    self.assertEqual(getattr(dlg, attr).winfo_manager(), "")
                self.assertEqual(dlg._focus_exit_bar.winfo_manager(), "pack")
                self.assertIn("F10", dlg._focus_exit_label.cget("text"))
                self.assertTrue(bool(dlg.bind("<F10>")))
                self.assertTrue(bool(dlg.bind("<F11>")))

                res = dlg._on_search_escape()
                root.update()
                self.assertEqual(res, "break")
                self.assertTrue(bool(dlg.winfo_exists()))
                self.assertFalse(dlg._focus_mode)
                self.assertEqual(dlg._focus_exit_bar.winfo_manager(), "")
                for attr in ("toolbar_frame", "search_bar", "_meta_strip_frame", "search_drawer_frame", "footer_frame"):
                    self.assertEqual(getattr(dlg, attr).winfo_manager(), "pack")
                self.assertIn(dlg.toc_frame.winfo_manager(), ("pack", "panedwindow"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_paper_frame_preserves_vertical_margins_with_zero_text_pady(self):
        """Üst/alt sayfa boşluklarının _paper_frame tarafından sağlandığını ve doc_text pady değerinin 0 olduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "paper_margins.docx")
                _build_p2a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "paper_margins.docx"})
                root.update()

                self.assertEqual(int(str(dlg.doc_text.cget("pady") or 0)), 0)
                self.assertEqual(dlg.doc_text.winfo_manager(), "place")
                p_info = dlg.doc_text.place_info()
                y_pad = int(p_info.get("y", 0))
                self.assertGreaterEqual(y_pad, 10)
                stage_h = int(dlg._doc_stage.winfo_height() or 0)
                if stage_h > 2 * y_pad + 40:
                    self.assertEqual(int(p_info.get("height", 0)), stage_h - 2 * y_pad)
                self.assertEqual(str(dlg._paper_frame.cget("bg")).lower(), "#ffffff")

                dlg.set_reading_theme("dark", persist=False, rerender=False)
                root.update()
                self.assertEqual(str(dlg._paper_frame.cget("bg")).lower(), "#181c24")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
