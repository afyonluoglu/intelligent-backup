"""Word (.docx) Okuyucu Paket-4B (Track Changes revizyon inceleme modu ve Belge Özellikleri / Teknik Denetçi) testleri."""

import hashlib
import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_core.ib_docx_inspector import inspect_docx_file
from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _build_p4b_docx(out_path: str) -> None:
    """Track Changes, OOXML core/app meta, yorum, OLE nesnesi, VBA makrosu ve fontTable içeren .docx üretir."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    cp_ns = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
    dc_ns = "http://purl.org/dc/elements/1.1/"
    dcterms_ns = "http://purl.org/dc/terms/"
    ep_ns = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="bin" ContentType="application/vnd.openxmlformats-officedocument.oleObject"/>'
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
        f'<w:p>'
        f'<w:r><w:rPr><w:rFonts w:ascii="Calibri"/></w:rPr><w:t>Temel metin </w:t></w:r>'
        f'<w:ins w:id="1" w:author="Ali Veli" w:date="2026-12-09T11:20:00Z">'
        f'<w:r><w:t>yeni eklenen</w:t></w:r>'
        f'</w:ins>'
        f'<w:r><w:t> </w:t></w:r>'
        f'<w:del w:id="2" w:author="Ayse Can" w:date="2026-12-10T14:00:00Z">'
        f'<w:r><w:delText>eski silinen</w:delText></w:r>'
        f'</w:del>'
        f'</w:p>'
        f'</w:body></w:document>'
    )
    core_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<cp:coreProperties xmlns:cp="{cp_ns}" xmlns:dc="{dc_ns}" xmlns:dcterms="{dcterms_ns}">'
        f'<dc:title>Denetim Raporu</dc:title>'
        f'<dc:subject>Guvenlik Incelemesi</dc:subject>'
        f'<cp:keywords>docx, revizyon, sha256</cp:keywords>'
        f'<dc:creator>Mustafa</dc:creator>'
        f'<cp:lastModifiedBy>Ayse Can</cp:lastModifiedBy>'
        f'<cp:revision>14</cp:revision>'
        f'<dcterms:created>2026-12-01T08:30:00Z</dcterms:created>'
        f'<dcterms:modified>2026-12-10T14:05:00Z</dcterms:modified>'
        f'</cp:coreProperties>'
    )
    app_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<Properties xmlns="{ep_ns}">'
        f'<Pages>3</Pages><Words>420</Words><Characters>2500</Characters>'
        f'<CharactersWithSpaces>2910</CharactersWithSpaces><Paragraphs>18</Paragraphs>'
        f'</Properties>'
    )
    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:comments xmlns:w="{w_ns}">'
        f'<w:comment w:id="1" w:author="Ayse" w:date="2026-12-10T09:00:00Z">'
        f'<w:p><w:r><w:t>Denetim notu.</w:t></w:r></w:p></w:comment>'
        f'</w:comments>'
    )
    font_table_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:fonts xmlns:w="{w_ns}">'
        f'<w:font w:name="Calibri"/>'
        f'<w:font w:name="HayaliOzelYaziTipi"/>'
        f'</w:fonts>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("docProps/app.xml", app_xml)
        zf.writestr("word/comments.xml", comments_xml)
        zf.writestr("word/fontTable.xml", font_table_xml)
        zf.writestr("word/embeddings/oleObject1.bin", b"\xd0\xcf\x11\xe0dummy")
        zf.writestr("word/vbaProject.bin", b"VBA_DUMMY")


class TestDocxViewerPaket4B(unittest.TestCase):
    """Paket-4B Track Changes inceleme modu ve Belge Özellikleri / Teknik Denetçi testleri."""

    def test_parse_revisions_clean_vs_include_revisions(self):
        """include_revisions=False temiz son halini, True ise ins/del yazar/tarih bilgilerini korur."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "p4b_rev.docx")
            _build_p4b_docx(docx_path)

            clean_doc = parse_docx_rich_document(docx_path, include_revisions=False)
            self.assertEqual(clean_doc.error, "")
            self.assertTrue(clean_doc.metadata.has_tracked_changes)
            clean_txt = clean_doc.elements[0].plain_text
            self.assertIn("yeni eklenen", clean_txt)
            self.assertNotIn("eski silinen", clean_txt)

            rev_doc = parse_docx_rich_document(docx_path, include_revisions=True)
            runs = rev_doc.elements[0].runs
            ins_runs = [r for r in runs if r.rev_type == "ins"]
            del_runs = [r for r in runs if r.rev_type == "del"]
            self.assertEqual(len(ins_runs), 1)
            self.assertEqual(ins_runs[0].text, "yeni eklenen")
            self.assertEqual((ins_runs[0].rev_author, ins_runs[0].rev_date), ("Ali Veli", "2026-12-09"))
            self.assertEqual(len(del_runs), 1)
            self.assertEqual(del_runs[0].text, "eski silinen")
            self.assertEqual((del_runs[0].rev_author, del_runs[0].rev_date), ("Ayse Can", "2026-12-10"))

    def test_inspector_report_metadata_sha256_security_and_fonts(self):
        """inspect_docx_file raporunun OOXML, SHA-256, OLE, makro ve font listesini doğru çıkardığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "p4b_inspect.docx")
            _build_p4b_docx(docx_path)
            with open(docx_path, "rb") as fh:
                expected_sha = hashlib.sha256(fh.read()).hexdigest()

            rep = inspect_docx_file(docx_path)
            self.assertEqual(rep.error, "")
            self.assertEqual(rep.sha256, expected_sha)
            self.assertEqual(rep.title, "Denetim Raporu")
            self.assertEqual(rep.subject, "Guvenlik Incelemesi")
            self.assertEqual(rep.keywords, "docx, revizyon, sha256")
            self.assertEqual(rep.author, "Mustafa")
            self.assertEqual(rep.last_modified_by, "Ayse Can")
            self.assertEqual(rep.revision, "14")
            self.assertEqual((rep.pages, rep.words, rep.chars_no_spaces, rep.chars_with_spaces), (3, 420, 2500, 2910))
            self.assertTrue(rep.has_tracked_changes)
            self.assertTrue(rep.has_comments)
            self.assertEqual(rep.comment_count, 1)
            self.assertTrue(rep.has_ole_objects)
            self.assertEqual(rep.ole_count, 1)
            self.assertTrue(rep.has_macros)
            self.assertIn("Calibri", rep.font_families)
            self.assertIn("HayaliOzelYaziTipi", rep.font_families)

    def test_viewer_toggle_revisions_rendering_and_hover(self):
        """DocxViewerDialog üzerinde Temiz <-> Revizyon geçişini, ins/del stilini ve hover bilgisini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p4b_ui_rev.docx")
                _build_p4b_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p4b_ui_rev.docx"})
                root.update()

                self.assertTrue(bool(dlg._rev_toggle_btn.winfo_manager()))
                self.assertNotIn("eski silinen", dlg.doc_text.get("1.0", "end"))

                self.assertTrue(dlg.toggle_revisions_mode())
                root.update()
                full_txt = dlg.doc_text.get("1.0", "end")
                self.assertIn("yeni eklenen", full_txt)
                self.assertIn("eski silinen", full_txt)

                ins_pos = dlg.doc_text.search("yeni eklenen", "1.0", "end")
                del_pos = dlg.doc_text.search("eski silinen", "1.0", "end")
                self.assertEqual(dlg._rich_renderer.get_revision_at_index(ins_pos), ("ins", "Ali Veli", "2026-12-09"))
                self.assertEqual(dlg._rich_renderer.get_revision_at_index(del_pos), ("del", "Ayse Can", "2026-12-10"))

                del_rr = [t for t in dlg.doc_text.tag_names(del_pos) if str(t).startswith("rr_")][0]
                self.assertIn("overstrike", str(dlg.doc_text.tag_cget(del_rr, "font")))
                ins_rr = [t for t in dlg.doc_text.tag_names(ins_pos) if str(t).startswith("rr_")][0]
                self.assertIn("underline", str(dlg.doc_text.tag_cget(ins_rr, "font")))

                dlg._on_note_ref_hover("➖ Silinen (Ayse Can • 2026-12-10)")
                self.assertIn("Ayse Can", dlg.status_lbl.cget("text"))

                self.assertFalse(dlg.toggle_revisions_mode())
                root.update()
                self.assertNotIn("eski silinen", dlg.doc_text.get("1.0", "end"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_inspector_dialog_opens_and_populates_font_table(self):
        """Belge Özellikleri & Teknik Denetçi penceresinin SHA-256 ve font eşleştirme tablosunu doldurduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p4b_insp_ui.docx")
                _build_p4b_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p4b_insp_ui.docx"})
                root.update()

                insp = dlg.open_docx_inspector()
                root.update()
                self.assertIsNotNone(insp)
                self.assertTrue(bool(insp.winfo_exists()))
                self.assertEqual(insp.report.title, "Denetim Raporu")
                font_rows = [insp.font_tree.item(iid, "values") for iid in insp.font_tree.get_children()]
                self.assertTrue(any(row[0] == "HayaliOzelYaziTipi" and "Yedek" in row[2] for row in font_rows))

                dlg.destroy()
                root.update()
                self.assertIsNone(dlg._inspector_win)
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
