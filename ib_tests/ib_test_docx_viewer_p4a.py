"""Word (.docx) Okuyucu Paket-4A (CF_HTML biçimli kopyala, base64 görselli HTML + @media print, Markdown .md ve yazdırma) testleri."""

import io
import os
import tempfile
import unittest
from unittest import mock
import zipfile
from PIL import Image

from ib_core.ib_docx_export import (
    docx_rich_to_markdown,
    docx_rich_to_standalone_html,
    export_docx_to_html_file,
    export_docx_to_markdown_file,
)
from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _make_sample_png() -> bytes:
    """Testler için bellekte küçük PNG görseli üretir."""
    img = Image.new("RGB", (28, 18), (22, 110, 195))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _build_p4a_docx(out_path: str) -> None:
    """Başlık, liste, kalın/italik/üstü çizili/üst-alt simge, köprü, birleşik tablo, görsel ve notlar içeren .docx üretir."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
        '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
        '</Types>'
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/logo.png"/>'
        '<Relationship Id="rId6" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com/rapor" TargetMode="External"/>'
        '</Relationships>'
    )
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{w_ns}" xmlns:r="{r_ns}"><w:body>'
        f'<w:p><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:r><w:t>Proje Raporu</w:t></w:r></w:p>'
        f'<w:p>'
        f'<w:r><w:rPr><w:b/><w:color w:val="CC0000"/></w:rPr><w:t>Kalin uyari</w:t></w:r>'
        f'<w:r><w:t> ve </w:t></w:r>'
        f'<w:r><w:rPr><w:i/><w:strike/></w:rPr><w:t>eski not</w:t></w:r>'
        f'<w:r><w:t> ile x</w:t></w:r>'
        f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:t>2</w:t></w:r>'
        f'<w:r><w:footnoteReference w:id="1"/></w:r>'
        f'<w:hyperlink r:id="rId6"><w:r><w:t>Site</w:t></w:r></w:hyperlink>'
        f'</w:p>'
        f'<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        f'<wp:extent cx="304800" cy="228600"/>'
        f'<a:blip xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" r:embed="rId5"/>'
        f'</wp:inline></w:drawing></w:r></w:p>'
        f'<w:tbl>'
        f'<w:tr><w:tc><w:p><w:r><w:t>Ad | Kod</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Deger</w:t></w:r></w:p></w:tc></w:tr>'
        f'<w:tr><w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr><w:p><w:r><w:t>Birlesik satir</w:t></w:r></w:p></w:tc></w:tr>'
        f'</w:tbl>'
        f'</w:body></w:document>'
    )
    footnotes_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:footnotes xmlns:w="{w_ns}">'
        f'<w:footnote w:id="1"><w:p><w:r><w:t>Dipnot kaynagi.</w:t></w:r></w:p></w:footnote>'
        f'</w:footnotes>'
    )
    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:comments xmlns:w="{w_ns}">'
        f'<w:comment w:id="3" w:author="Zeynep" w:date="2026-12-11T10:00:00Z">'
        f'<w:p><w:r><w:t>Onaylandi.</w:t></w:r></w:p>'
        f'</w:comment></w:comments>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/footnotes.xml", footnotes_xml)
        zf.writestr("word/comments.xml", comments_xml)
        zf.writestr("word/media/logo.png", _make_sample_png())


class TestDocxViewerPaket4A(unittest.TestCase):
    """Paket-4A biçimli kopyala, HTML/Markdown dışa aktarma ve yazdırma testleri."""

    def test_docx_to_standalone_html_and_base64_images(self):
        """Başlık, tablo, üst simge, köprü, yorum, dipnot ve base64 görsel gömülü HTML çıktısını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "p4a.docx")
            _build_p4a_docx(docx_path)
            doc = parse_docx_rich_document(docx_path)
            html_out = docx_rich_to_standalone_html(doc, title="Test Rapor", docx_path=docx_path, auto_print=True)

            self.assertIn("@media print", html_out)
            self.assertIn("window.print()", html_out)
            self.assertIn("<h1>Proje Raporu</h1>", html_out)
            self.assertIn("data:image/png;base64,", html_out)
            self.assertIn('href="https://example.com/rapor"', html_out)
            self.assertIn("<sup>", html_out)
            self.assertIn('colspan="2"', html_out)
            self.assertIn('id="note-footnote-1"', html_out)
            self.assertIn("Yorum • Zeynep • 2026-12-11", html_out)

            saved_html = export_docx_to_html_file(doc, os.path.join(tmp, "cikti.html"), docx_path=docx_path)
            self.assertTrue(os.path.isfile(saved_html))

    def test_docx_to_markdown_conversion_and_export(self):
        """Başlık, run biçimleri, grid_span GFM tablosu, dipnot ve yorumların Markdown dönüşümünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "p4a_md.docx")
            _build_p4a_docx(docx_path)
            doc = parse_docx_rich_document(docx_path)
            md_txt = docx_rich_to_markdown(doc)

            self.assertIn("# Proje Raporu", md_txt)
            self.assertIn("**Kalin uyari**", md_txt)
            self.assertIn("~~*eski not*~~", md_txt)
            self.assertIn("<sup>2</sup>", md_txt)
            self.assertIn("[^fn1]", md_txt)
            self.assertIn("[Site](https://example.com/rapor)", md_txt)
            self.assertIn("| Ad \\| Kod | Deger |", md_txt)
            self.assertIn("| Birlesik satir |  |", md_txt)
            self.assertIn("[^fn1]: Dipnot kaynagi.", md_txt)
            self.assertIn("> **💬 Yorum (Zeynep, 2026-12-11):** Onaylandi.", md_txt)

            saved_md = export_docx_to_markdown_file(doc, os.path.join(tmp, "rapor.md"))
            self.assertTrue(os.path.isfile(saved_md))
            with open(saved_md, "r", encoding="utf-8") as fh:
                self.assertIn("# Proje Raporu", fh.read())

    def test_viewer_rich_copy_full_and_selection(self):
        """Tam belge ve seçili aralık için CF_HTML biçimli kopyalamanın HTML ve düz metin ürettiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p4a_copy.docx")
                _build_p4a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p4a_copy.docx"})
                root.update()

                calls = []
                with mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.copy_rich_html_to_clipboard",
                    side_effect=lambda h, p, tk_widget=None: (calls.append((h, p)), (True, ""))[1],
                ):
                    res_full = dlg.copy_rich_html()
                    pos = dlg.doc_text.search("Kalin uyari", "1.0", "end")
                    self.assertTrue(bool(pos))
                    dlg.doc_text.tag_add("sel", pos, f"{pos}+11c")
                    res_sel = dlg.copy_rich_html()

                self.assertEqual(res_full, "break")
                self.assertEqual(res_sel, "break")
                self.assertEqual(len(calls), 2)
                self.assertIn("<h1>Proje Raporu</h1>", calls[0][0])
                self.assertIn("Proje Raporu", calls[0][1])
                self.assertIn("font-weight:700", calls[1][0])
                self.assertEqual(calls[1][1], "Kalin uyari")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_viewer_html_md_export_and_print_flows(self):
        """UI üzerinden HTML, Markdown (.md + önizleme) ve Word COM / Tarayıcı yazdırma akışlarını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p4a_io.docx")
                html_dest = os.path.join(tmp, "belge.html")
                md_dest = os.path.join(tmp, "belge.md")
                _build_p4a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p4a_io.docx"})
                root.update()

                with mock.patch("ib_ui.viewers.ib_docx_export_mixin.filedialog.asksaveasfilename", return_value=html_dest):
                    saved_h = dlg.export_document_as_html()
                self.assertEqual(saved_h, html_dest)
                self.assertTrue(os.path.isfile(html_dest))

                with mock.patch("ib_ui.viewers.ib_docx_export_mixin.filedialog.asksaveasfilename", return_value=md_dest), mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.messagebox.askyesno", return_value=True
                ), mock.patch.object(dlg, "open_markdown_preview") as mock_prev:
                    saved_m = dlg.export_document_as_markdown()
                self.assertEqual(saved_m, md_dest)
                self.assertTrue(os.path.isfile(md_dest))
                mock_prev.assert_called_once_with(md_dest)

                with mock.patch("ib_ui.viewers.ib_docx_export_mixin.get_session_preview_dir", return_value=tmp), mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.webbrowser.open"
                ) as mock_web:
                    self.assertEqual(dlg.print_document(mode="browser"), "break")
                mock_web.assert_called_once()
                opened_uri = mock_web.call_args[0][0]
                self.assertTrue(opened_uri.startswith("file:///"))

                with mock.patch("ib_ui.viewers.ib_docx_export_mixin.is_microsoft_word_installed", return_value=True), mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.messagebox.askyesnocancel", return_value=True
                ), mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.print_docx_via_word_com", return_value=(True, "Word açıldı.")
                ) as mock_word:
                    self.assertEqual(dlg.print_document(), "break")
                mock_word.assert_called_once_with(docx_path)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_viewer_selection_rich_copy_preserves_original_font_size_under_zoom(self):
        """Okuyucu yazı boyutu ve yakınlaştırma artırıldığında bile seçimli kopyalamanın orijinal puntoyu koruduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p4a_orig_pt.docx")
                w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    '</Types>'
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    '</Relationships>'
                )
                doc_xml = (
                    f'<?xml version="1.0" encoding="UTF-8"?>'
                    f'<w:document xmlns:w="{w_ns}"><w:body>'
                    f'<w:p><w:r>'
                    f'<w:rPr><w:rFonts w:ascii="Aptos" w:hAnsi="Aptos"/><w:sz w:val="20"/><w:szCs w:val="28"/></w:rPr>'
                    f'<w:t>Orijinal 10pt metin</w:t>'
                    f'</w:r></w:p>'
                    f'</w:body></w:document>'
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p4a_orig_pt.docx"})
                dlg._font_size = 16
                dlg._zoom_percent = 130
                dlg._render_document_content()
                root.update()

                calls = []
                with mock.patch(
                    "ib_ui.viewers.ib_docx_export_mixin.copy_rich_html_to_clipboard",
                    side_effect=lambda h, p, tk_widget=None: (calls.append((h, p)), (True, ""))[1],
                ):
                    pos = dlg.doc_text.search("Orijinal 10pt metin", "1.0", "end")
                    self.assertTrue(bool(pos))
                    dlg.doc_text.tag_add("sel", pos, f"{pos}+19c")
                    res = dlg.copy_rich_html()

                self.assertEqual(res, "break")
                self.assertEqual(len(calls), 1)
                self.assertIn("font-size:10pt", calls[0][0])
                self.assertNotIn("font-size:19pt", calls[0][0])
                self.assertNotIn("font-size:14pt", calls[0][0])
                self.assertEqual(calls[0][1], "Orijinal 10pt metin")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
