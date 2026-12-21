"""Zengin OOXML ayrıştırıcısı ve her zaman beyaz kağıt görünümlü Word Okuyucu Faz-W1 izole testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_core.ib_docx_rich_diff import compute_docx_rich_diff
from ib_core.ib_docx_rich_parser import (
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichRun,
    DocxRichTable,
    parse_docx_rich_document,
)
from ib_tests.ib_test_docx_diff import _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.restore.ib_version_diff_docx_rich import DocxRichDiffRenderer
from ib_ui.viewers.ib_docx_rich_renderer import TABLE_BORDER_THICKNESS_PX
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _build_rich_sample_docx(out_path: str) -> None:
    """Renkli şerit başlık, run içi kırmızı kelime, mor alt çizgi, mavi kutu tablo ve yerinde görsel içeren .docx üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
        '<Override PartName="/word/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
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
        '<Relationship Id="rIdImg1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>'
        '</Relationships>'
    )
    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:themeElements><a:clrScheme name="Office">'
        '<a:dk1><a:srgbClr val="111111"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        '<a:dk2><a:srgbClr val="1F497D"/></a:dk2><a:lt2><a:srgbClr val="EEECE1"/></a:lt2>'
        '<a:accent1><a:srgbClr val="0070C0"/></a:accent1>'
        '</a:clrScheme></a:themeElements></a:theme>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
        '</w:styles>'
    )
    numbering_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/></w:lvl></w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
        '</w:numbering>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<w:body>'
        '<w:p><w:pPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:pPr>'
        '<w:r><w:rPr><w:b/><w:color w:val="38761D"/><w:sz w:val="32"/></w:rPr><w:t>INTELLIGENT BACKUP</w:t></w:r></w:p>'
        '<w:p>'
        '<w:r><w:t xml:space="preserve">BU </w:t></w:r>'
        '<w:r><w:rPr><w:b/><w:color w:val="FF0000"/></w:rPr><w:t>EKLEME</w:t></w:r>'
        '<w:r><w:t xml:space="preserve"> YAPILDI</w:t></w:r>'
        '</w:p>'
        '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:color="A855F7"/></w:pBdr></w:pPr>'
        '<w:r><w:rPr><w:b/><w:u w:val="single"/><w:color w:val="A855F7"/></w:rPr><w:t>Mor alt çizgili başlık</w:t></w:r></w:p>'
        '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:color="334155"/></w:tblBorders></w:tblPr>'
        '<w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="D9F2FF"/></w:tcPr>'
        '<w:p><w:r><w:t>Kutu giriş paragrafı.</w:t></w:r></w:p>'
        '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
        '<w:r><w:rPr><w:b/></w:rPr><w:t>README.md</w:t></w:r><w:r><w:t xml:space="preserve"> güncellendi</w:t></w:r></w:p>'
        '</w:tc></w:tr></w:tbl>'
        '<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="457200"/>'
        '<a:graphic><a:graphicData><a:blip r:embed="rIdImg1"/></a:graphicData></a:graphic>'
        '</wp:inline></w:drawing></w:r></w:p>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/theme/theme1.xml", theme_xml)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/numbering.xml", numbering_xml)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/media/image1.png", _make_png_bytes((20, 120, 220)))


class TestDocxRichViewerPhaseW1(unittest.TestCase):
    """Zengin OOXML ayrıştırma, beyaz kağıt çizimi ve parçalı yükleme izole testleri."""

    def test_rich_parser_runs_shading_borders_numbering_tables_and_inline_image(self):
        """Ayrıştırıcının şerit, run rengi, alt çizgi, mavi kutu tablo ve yerinde görseli koruduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "zengin.docx")
            _build_rich_sample_docx(docx_path)

            doc = parse_docx_rich_document(docx_path, include_media=True)
            self.assertEqual(doc.error, "")
            self.assertGreaterEqual(len(doc.elements), 5)

            hdr_p = doc.elements[0]
            self.assertIsInstance(hdr_p, DocxRichParagraph)
            self.assertEqual(hdr_p.bg_hex, "#d9f2d0")
            self.assertTrue(hdr_p.is_visual_heading)
            self.assertEqual(hdr_p.runs[0].color_hex, "#38761d")

            inline_p = doc.elements[1]
            self.assertEqual(len(inline_p.runs), 3)
            self.assertEqual(inline_p.runs[1].text, "EKLEME")
            self.assertEqual(inline_p.runs[1].color_hex, "#ff0000")
            self.assertTrue(inline_p.runs[1].bold)
            self.assertEqual(inline_p.runs[0].color_hex, "")

            bdr_p = doc.elements[2]
            self.assertEqual(bdr_p.border_bottom_hex, "#a855f7")
            self.assertTrue(bdr_p.runs[0].underline)

            tbl = doc.elements[3]
            self.assertIsInstance(tbl, DocxRichTable)
            cell = tbl.rows[0][0]
            self.assertEqual(cell.bg_hex, "#d9f2ff")
            self.assertEqual(len(cell.paragraphs), 2)
            self.assertEqual(cell.paragraphs[1].list_prefix, "• ")
            self.assertTrue(cell.paragraphs[1].runs[0].bold)

            img_p = doc.elements[4]
            self.assertEqual(img_p.runs[0].image_media_path, "word/media/image1.png")
            self.assertIn("word/media/image1.png", doc.inline_media_paths)

    def test_docx_viewer_white_paper_background_and_rich_tags(self):
        """Word okuyucunun beyaz kağıt zemin, renkli run tag'leri, akıllı TOC ve aramayı uyguladığını test eder."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "gorunum.docx")
                _build_rich_sample_docx(docx_path)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "gorunum.docx"})
                root.update()

                self.assertEqual(dlg.doc_text.cget("bg").lower(), "#ffffff")
                self.assertGreaterEqual(len(dlg._photo_refs), 1)
                toc_labels = [dlg.toc_tree.item(i, "text") for i in dlg.toc_tree.get_children()]
                self.assertTrue(any("INTELLIGENT BACKUP" in lbl for lbl in toc_labels))

                tag_fg_colors = {str(dlg.doc_text.tag_cget(t, "foreground")).lower() for t in dlg.doc_text.tag_names()}
                tag_bg_colors = {str(dlg.doc_text.tag_cget(t, "background")).lower() for t in dlg.doc_text.tag_names()}
                self.assertIn("#ff0000", tag_fg_colors)
                self.assertIn("#d9f2d0", tag_bg_colors)
                self.assertIn("#d9f2ff", tag_bg_colors)

                dlg.search_var.set("README.md")
                dlg.perform_search()
                self.assertGreaterEqual(len(dlg._search_matches), 1)
                self.assertNotIn(" / ", dlg.doc_text.get("1.0", "end"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_rich_renderer_chunked_large_document_and_cancel(self):
        """120 blok üstü belgelerde parçalı yüklemenin kalan satırları çizdiğini ve cancel() durdurmasını doğrular."""
        root = create_test_ctk_root()
        try:
            elements = [
                DocxRichParagraph(runs=[DocxRichRun(text=f"Paragraf satırı #{idx}")], plain_text=f"Paragraf satırı #{idx}")
                for idx in range(1, 161)
            ]
            big_doc = DocxRichDocument(elements=elements)
            with tempfile.TemporaryDirectory() as tmp:
                dummy_docx = os.path.join(tmp, "bos.docx")
                _build_rich_sample_docx(dummy_docx)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, dummy_docx, {"name": "buyuk.docx"})
                dlg._doc = big_doc
                dlg._render_document_content()

                # İlk 120 öğe anında çizilmiş olmalı
                self.assertIn("Paragraf satırı #120", dlg.doc_text.get("1.0", "end"))
                ok = wait_until(
                    lambda: "Paragraf satırı #160" in dlg.doc_text.get("1.0", "end"),
                    timeout_sec=4.0,
                    on_tick=root.update,
                )
                self.assertTrue(ok)
                dlg._rich_renderer.cancel()
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_preview_pane_renders_white_paper_rich_docx_and_truncation(self):
        """Sağ ön izleme panelinin beyaz kağıt zemin, renkli şerit/kutu, görsel ve kırpılma uyarısı ürettiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sag_onizleme.docx")
                _build_rich_sample_docx(docx_path)

                trunc_doc = parse_docx_rich_document(docx_path, include_media=True, max_elements=2)
                self.assertEqual(len(trunc_doc.elements), 2)
                self.assertGreaterEqual(trunc_doc.truncated_elements, 3)

                pane = PreviewPane(root, app=root)
                pane.pack(fill="both", expand=True)
                root.update()

                with mock.patch.object(pane, "winfo_ismapped", return_value=True):
                    pane.preview_file(
                        docx_path,
                        {"name": "sag_onizleme.docx", "type": "Belge", "size": "4 KB", "date": "2026-12-08"},
                    )
                root.update()

                txt = pane._docx_preview_text
                self.assertIsNotNone(txt)
                self.assertEqual(txt.cget("bg").lower(), "#ffffff")
                self.assertGreaterEqual(len(pane._docx_photo_refs), 1)
                self.assertNotIn(" / ", txt.get("1.0", "end"))

                fg_colors = {str(txt.tag_cget(t, "foreground")).lower() for t in txt.tag_names()}
                bg_colors = {str(txt.tag_cget(t, "background")).lower() for t in txt.tag_names()}
                self.assertIn("#ff0000", fg_colors)
                self.assertIn("#d9f2d0", bg_colors)
                self.assertIn("#d9f2ff", bg_colors)

                pane._docx_rich_renderer.render(trunc_doc, font_size=10, max_elements=2, compact=True)
                self.assertIn("Tamamını Göster", txt.get("1.0", "end"))
                pane.destroy()
        finally:
            destroy_tk_root(root)

    def test_empty_paragraphs_preserved_between_blocks_and_trimmed_at_end(self):
        """ENTER ile bırakılan boş satırların gövde ve tablo hücresinde korunup sondaki artık boşlukların temizlendiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "enter_aralari.docx")
                body_xml = (
                    "<w:p><w:r><w:t>İlk paragraf</w:t></w:r></w:p>"
                    "<w:p/>"
                    "<w:p><w:r><w:t>İkinci paragraf</w:t></w:r></w:p>"
                    "<w:p/><w:p/>"
                    '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:color="3B82F6"/></w:tblBorders></w:tblPr>'
                    "<w:tr><w:tc>"
                    "<w:p><w:r><w:t>Hücre satırı 1</w:t></w:r></w:p>"
                    "<w:p/><w:p/>"
                    "<w:p><w:r><w:t>Hücre satırı 2</w:t></w:r></w:p>"
                    "<w:p/>"
                    "</w:tc></w:tr></w:tbl>"
                    "<w:p/>"
                    '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:color="3B82F6"/></w:tblBorders></w:tblPr>'
                    "<w:tr><w:tc><w:p><w:r><w:t>İkinci tablo</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
                    "<w:p/>"
                )
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    "</Types>"
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    f"<w:body>{body_xml}</w:body></w:document>"
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                doc = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(doc.error, "")
                # P1 + 1 boş + P2 + 2 boş + T1 + 1 boş + T2 = 8 öğe (T2 sonrası boş paragraf kırpılmış)
                self.assertEqual(len(doc.elements), 8)
                self.assertEqual(doc.metadata.paragraph_count, 2)
                self.assertIsInstance(doc.elements[1], DocxRichParagraph)
                self.assertEqual(doc.elements[1].plain_text, "")
                self.assertIsInstance(doc.elements[3], DocxRichParagraph)
                self.assertIsInstance(doc.elements[4], DocxRichParagraph)
                self.assertIsInstance(doc.elements[5], DocxRichTable)
                self.assertIsInstance(doc.elements[6], DocxRichParagraph)
                self.assertIsInstance(doc.elements[7], DocxRichTable)

                cell_paras = doc.elements[5].rows[0][0].paragraphs
                self.assertEqual(len(cell_paras), 5)
                self.assertEqual(cell_paras[0].plain_text, "Hücre satırı 1")
                self.assertEqual(cell_paras[1].plain_text, "")
                self.assertEqual(cell_paras[2].plain_text, "")
                self.assertEqual(cell_paras[3].plain_text, "Hücre satırı 2")
                self.assertEqual(cell_paras[4].plain_text, "")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "enter_aralari.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("İlk paragraf\n\nİkinci paragraf", rendered)
                self.assertIn("Hücre satırı 1\n\n\nHücre satırı 2", rendered)
                toc_labels = [dlg.toc_tree.item(i, "text") for i in dlg.toc_tree.get_children()]
                self.assertTrue(all(str(lbl).strip() for lbl in toc_labels))
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_table_border_rule_line_uses_thin_configurable_pixel_thickness(self):
        """Tablo çerçeve çizgilerinin ince (1 px) ve TABLE_BORDER_THICKNESS_PX ile yapılandırılabilir olduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "ince_cerceve.docx")
                body_xml = (
                    '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:color="3B82F6"/></w:tblBorders></w:tblPr>'
                    "<w:tr><w:tc><w:p><w:r><w:t>Tek sütunlu kutu</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
                    "<w:tbl>"
                    "<w:tr><w:tc><w:p><w:r><w:t>A1</w:t></w:r></w:p></w:tc>"
                    "<w:tc><w:p><w:r><w:t>B1</w:t></w:r></w:p></w:tc></w:tr>"
                    "<w:tr><w:tc><w:p><w:r><w:t>A2</w:t></w:r></w:p></w:tc>"
                    "<w:tc><w:p><w:r><w:t>B2</w:t></w:r></w:p></w:tc></w:tr>"
                    "</w:tbl>"
                )
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    "</Types>"
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    f"<w:body>{body_xml}</w:body></w:document>"
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                self.assertEqual(TABLE_BORDER_THICKNESS_PX, 1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "ince_cerceve.docx"})
                root.update()

                rule_frames = [f for f, _lm, _rm in dlg._rich_renderer._rule_frames]
                self.assertGreater(len(rule_frames), 0)
                self.assertTrue(all(f.winfo_reqheight() == TABLE_BORDER_THICKNESS_PX for f in rule_frames))
                self.assertTrue(any(str(f.cget("bg")).lower() == "#3b82f6" for f in rule_frames))

                dlg.doc_text.configure(state="normal")
                dlg._rich_renderer._insert_rule_line("#111111", thickness_px=2)
                dlg.doc_text.configure(state="disabled")
                root.update()
                custom_frame = dlg._rich_renderer._rule_frames[-1][0]
                self.assertEqual(custom_frame.winfo_reqheight(), 2)
                self.assertEqual(int(custom_frame.cget("height")), 2)

                old_frame = rule_frames[0]
                dlg._apply_font_size(13)
                root.update()
                self.assertFalse(old_frame.winfo_exists())
                self.assertGreater(len(dlg._rich_renderer._rule_frames), 0)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_left_only_table_border_renders_left_vertical_bar_without_top_bottom_rules(self):
        """Yalnızca sol kırmızı kenarlıklı tablonun alt/üst yatay çizgi yerine sol dikey çizgiyle çizildiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sol_kirmizi_tablo.docx")
                body_xml = (
                    '<w:tbl><w:tblPr><w:tblBorders>'
                    '<w:top w:val="none" w:sz="0" w:color="auto"/>'
                    '<w:left w:val="single" w:sz="12" w:color="EE0000"/>'
                    '<w:bottom w:val="none" w:sz="0" w:color="auto"/>'
                    '<w:right w:val="none" w:sz="0" w:color="auto"/>'
                    '<w:insideH w:val="single" w:sz="12" w:color="EE0000"/>'
                    '<w:insideV w:val="single" w:sz="12" w:color="EE0000"/>'
                    '</w:tblBorders></w:tblPr>'
                    '<w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="A5C9EB"/></w:tcPr>'
                    '<w:p/><w:p><w:r><w:rPr><w:b/></w:rPr><w:t>TABLO EKLENDİ</w:t></w:r></w:p><w:p/>'
                    '</w:tc></w:tr></w:tbl>'
                )
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    "</Types>"
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    f"<w:body>{body_xml}</w:body></w:document>"
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                doc = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(doc.error, "")
                tbl = doc.elements[0]
                self.assertIsInstance(tbl, DocxRichTable)
                self.assertTrue(tbl.has_explicit_borders)
                self.assertEqual(tbl.border_left_hex, "#ee0000")
                self.assertEqual(tbl.border_top_hex, "")
                self.assertEqual(tbl.border_bottom_hex, "")
                self.assertEqual(tbl.border_right_hex, "")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sol_kirmizi_tablo.docx"})
                root.update()

                self.assertEqual(len(dlg._rich_renderer._rule_frames), 0)
                side_borders = dlg._rich_renderer._side_borders
                self.assertEqual(len(side_borders), 1)
                frame, side, _sm, _em, _w = side_borders[0]
                self.assertEqual(side, "left")
                self.assertEqual(str(frame.cget("bg")).lower(), "#ee0000")

                mgr = dlg._rich_renderer._border_mgr
                with (
                    mock.patch.object(dlg.doc_text, "winfo_width", return_value=500),
                    mock.patch.object(dlg.doc_text, "winfo_height", return_value=300),
                    mock.patch.object(dlg.doc_text, "dlineinfo", return_value=(32, 50, 100, 24, 18)),
                ):
                    mgr.sync_side_borders()
                    p_info = frame.place_info()
                    exp_inset_y = (
                        int(str(dlg.doc_text.cget("pady") or 0))
                        + int(str(dlg.doc_text.cget("borderwidth") or 0))
                        + int(str(dlg.doc_text.cget("highlightthickness") or 0))
                    )
                    self.assertEqual(int(p_info["y"]), 50 - exp_inset_y)
                    self.assertEqual(int(p_info["height"]), 24)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_comparison_renderer_shares_thin_borders_left_only_border_and_blank_lines(self):
        """Karşılaştırma penceresinin ortak ince çizgi, yön bazlı sol kenarlık ve ENTER boş satırlarını koruduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_path = os.path.join(tmp, "eski.docx")
                new_path = os.path.join(tmp, "yeni.docx")
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    "</Types>"
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                common_head = (
                    '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:color="A855F7"/></w:pBdr></w:pPr>'
                    "<w:r><w:rPr><w:b/></w:rPr><w:t>Başlık</w:t></w:r></w:p>"
                )
                common_tail = (
                    "<w:p><w:r><w:t>Satır A</w:t></w:r></w:p>"
                    "<w:p/>"
                    "<w:p><w:r><w:t>Satır B</w:t></w:r></w:p>"
                )
                left_tbl = (
                    '<w:tbl><w:tblPr><w:tblBorders>'
                    '<w:top w:val="none" w:sz="0" w:color="auto"/>'
                    '<w:left w:val="single" w:sz="12" w:color="EE0000"/>'
                    '<w:bottom w:val="none" w:sz="0" w:color="auto"/>'
                    '<w:right w:val="none" w:sz="0" w:color="auto"/>'
                    '</w:tblBorders></w:tblPr>'
                    '<w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="A5C9EB"/></w:tcPr>'
                    '<w:p><w:r><w:t>TABLO EKLENDİ</w:t></w:r></w:p>'
                    "</w:tc></w:tr></w:tbl>"
                )
                for out_p, b_xml in ((old_path, common_head + common_tail), (new_path, common_head + left_tbl + common_tail)):
                    d_xml = (
                        '<?xml version="1.0" encoding="UTF-8"?>'
                        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                        f"<w:body>{b_xml}</w:body></w:document>"
                    )
                    with zipfile.ZipFile(out_p, "w", zipfile.ZIP_DEFLATED) as zf:
                        zf.writestr("[Content_Types].xml", content_types)
                        zf.writestr("_rels/.rels", rels_root)
                        zf.writestr("word/document.xml", d_xml)

                diff_res = compute_docx_rich_diff(old_path, new_path, include_media=False)
                self.assertEqual(diff_res.error, "")
                self.assertEqual(diff_res.added_blocks, 1)
                self.assertEqual(diff_res.deleted_blocks, 0)
                self.assertEqual(diff_res.changed_blocks, 0)

                renderer = DocxRichDiffRenderer(root)
                body_sbs, left_txt, right_txt = renderer.create_side_by_side_widgets(root, font_size=11)
                renderer.render_side_by_side(left_txt, right_txt, diff_res, font_size=11, only_changed=False)
                root.update()

                self.assertIn("Satır A\n\nSatır B", left_txt.get("1.0", "end"))
                self.assertIn("Satır A\n\nSatır B", right_txt.get("1.0", "end"))

                r_mgr = right_txt._ib_border_manager
                self.assertEqual(len(r_mgr._rule_frames), 1)
                self.assertEqual(r_mgr._rule_frames[0][0].winfo_reqheight(), TABLE_BORDER_THICKNESS_PX)
                self.assertEqual(str(r_mgr._rule_frames[0][0].cget("bg")).lower(), "#a855f7")
                self.assertEqual(len(r_mgr._side_borders), 1)
                self.assertEqual(r_mgr._side_borders[0][1], "left")
                self.assertEqual(str(r_mgr._side_borders[0][0].cget("bg")).lower(), "#ee0000")

                body_u, uni_txt = renderer.create_unified_widget(root, font_size=11)
                renderer.render_unified(uni_txt, diff_res, font_size=11, only_changed=False)
                root.update()
                self.assertIn("Satır A\n\nSatır B", uni_txt.get("1.0", "end"))
                u_mgr = uni_txt._ib_border_manager
                self.assertEqual(len(u_mgr._rule_frames), 1)
                self.assertEqual(len(u_mgr._side_borders), 1)
                self.assertEqual(u_mgr._side_borders[0][1], "left")

                body_sbs.destroy()
                body_u.destroy()
        finally:
            destroy_tk_root(root)

    def test_border_sz_thickness_applied_to_table_and_paragraph_in_viewer_and_diff(self):
        """Word w:sz kenarlık kalınlıklarının Okuyucu ve Karşılaştırma pencerelerine piksel olarak yansıdığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_path = os.path.join(tmp, "bos_eski.docx")
                new_path = os.path.join(tmp, "kalin_yeni.docx")
                ct_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    "</Types>"
                )
                rels_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                body_xml = (
                    '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="24" w:color="A855F7"/></w:pBdr></w:pPr>'
                    "<w:r><w:rPr><w:b/></w:rPr><w:t>Kalın alt çizgi</w:t></w:r></w:p>"
                    '<w:tbl><w:tblPr><w:tblBorders>'
                    '<w:top w:val="single" w:sz="6" w:color="3B82F6"/>'
                    '<w:left w:val="single" w:sz="24" w:color="EE0000"/>'
                    '<w:bottom w:val="single" w:sz="18" w:color="10B981"/>'
                    '<w:right w:val="single" w:sz="12" w:color="059669"/>'
                    '</w:tblBorders></w:tblPr>'
                    "<w:tr><w:tc><w:p><w:r><w:t>Kutu</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
                )
                for p, b_str in ((old_path, "<w:p><w:r><w:t>Boş</w:t></w:r></w:p>"), (new_path, body_xml)):
                    d_xml = (
                        '<?xml version="1.0" encoding="UTF-8"?>'
                        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                        f"<w:body>{b_str}</w:body></w:document>"
                    )
                    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as zf:
                        zf.writestr("[Content_Types].xml", ct_xml)
                        zf.writestr("_rels/.rels", rels_xml)
                        zf.writestr("word/document.xml", d_xml)

                doc = parse_docx_rich_document(new_path, include_media=False)
                self.assertEqual(doc.elements[0].border_bottom_px, 4)
                tbl = doc.elements[1]
                self.assertEqual((tbl.border_top_px, tbl.border_bottom_px, tbl.border_left_px, tbl.border_right_px), (1, 3, 4, 2))

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, new_path, {"name": "kalin_yeni.docx"})
                root.update()
                self.assertEqual([f.winfo_reqheight() for f, _lm, _rm in dlg._rich_renderer._rule_frames], [4, 1, 3])
                self.assertEqual([(side, w) for _f, side, _sm, _em, w in dlg._rich_renderer._side_borders], [("left", 4), ("right", 2)])
                dlg.destroy()

                diff_res = compute_docx_rich_diff(old_path, new_path, include_media=False)
                renderer = DocxRichDiffRenderer(root)
                body_sbs, left_txt, right_txt = renderer.create_side_by_side_widgets(root, font_size=11)
                renderer.render_side_by_side(left_txt, right_txt, diff_res, font_size=11, only_changed=False)
                root.update()
                r_mgr = right_txt._ib_border_manager
                self.assertEqual([f.winfo_reqheight() for f, _lm, _rm in r_mgr._rule_frames], [4, 1, 3])
                self.assertEqual([(side, w) for _f, side, _sm, _em, w in r_mgr._side_borders], [("left", 4), ("right", 2)])
                body_sbs.destroy()
        finally:
            destroy_tk_root(root)

    def test_alternate_content_and_grouped_multi_pic_drawings_rendered_inline(self):
        """<mc:AlternateContent> (<mc:Choice>) ve tek <w:drawing> içindeki çoklu <pic:pic> görsellerinin yerinde çizilip 'Gömülü Görseller' çıkarmadığını doğrular."""
        from PIL import Image
        import io
        import zipfile

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "alt_multi_pic.docx")
                img_bytes_list = []
                for clr in ((200, 40, 40), (40, 140, 200), (80, 180, 80)):
                    buf = io.BytesIO()
                    Image.new("RGB", (48, 32), clr).save(buf, format="PNG")
                    img_bytes_list.append(buf.getvalue())

                ct_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Default Extension="png" ContentType="image/png"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    '</Types>'
                )
                rels_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    '</Relationships>'
                )
                doc_rels_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId10" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>'
                    '<Relationship Id="rId11" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image2.png"/>'
                    '<Relationship Id="rId12" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image3_fallback.png"/>'
                    '</Relationships>'
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
                    ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                    ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
                    ' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
                    ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                    ' xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                    '<w:body><w:p><w:r>'
                    '<mc:AlternateContent>'
                    '<mc:Choice Requires="wpg">'
                    '<w:drawing><wp:inline><wp:extent cx="914400" cy="609600"/>'
                    '<a:graphic><a:graphicData>'
                    '<pic:pic><pic:blipFill><a:blip r:embed="rId10"/></pic:blipFill><pic:spPr><a:xfrm><a:ext cx="457200" cy="304800"/></a:xfrm></pic:spPr></pic:pic>'
                    '<pic:pic><pic:blipFill><a:blip r:embed="rId11"/></pic:blipFill><pic:spPr><a:xfrm><a:ext cx="457200" cy="304800"/></a:xfrm></pic:spPr></pic:pic>'
                    '</a:graphicData></a:graphic></wp:inline></w:drawing>'
                    '</mc:Choice>'
                    '<mc:Fallback><w:drawing><wp:inline><wp:extent cx="914400" cy="609600"/><a:graphic><a:graphicData>'
                    '<pic:pic><pic:blipFill><a:blip r:embed="rId12"/></pic:blipFill></pic:pic>'
                    '</a:graphicData></a:graphic></wp:inline></w:drawing></mc:Fallback>'
                    '</mc:AlternateContent>'
                    '</w:r></w:p></w:body></w:document>'
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", ct_xml)
                    zf.writestr("_rels/.rels", rels_xml)
                    zf.writestr("word/_rels/document.xml.rels", doc_rels_xml)
                    zf.writestr("word/document.xml", doc_xml)
                    zf.writestr("word/media/image1.png", img_bytes_list[0])
                    zf.writestr("word/media/image2.png", img_bytes_list[1])
                    zf.writestr("word/media/image3_fallback.png", img_bytes_list[2])

                doc = parse_docx_rich_document(docx_path, include_media=True)
                self.assertEqual(doc.inline_media_paths, {"word/media/image1.png", "word/media/image2.png", "word/media/image3_fallback.png"})
                img_runs = [r for r in doc.elements[0].runs if r.image_media_path]
                self.assertEqual([r.image_media_path for r in img_runs], ["word/media/image1.png", "word/media/image2.png"])

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "alt_multi_pic.docx"})
                root.update()
                rendered = dlg.doc_text.get("1.0", "end")
                self.assertNotIn("Gömülü Görseller", rendered)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
