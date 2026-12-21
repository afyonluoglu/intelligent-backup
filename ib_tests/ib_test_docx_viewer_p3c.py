"""Word (.docx) Okuyucu Paket-3C (endnotes.xml, yorum yazar/tarih, w:vertAlign üst/alt simge ve tıklanabilir dipnot/sonnot referansları) testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _build_p3c_docx(out_path: str) -> None:
    """Üst/alt simge, dipnot/sonnot referansı, endnotes.xml ve yazarlı/tarihli yorum içeren geçici .docx üretir."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
        '<Override PartName="/word/endnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.endnotes+xml"/>'
        '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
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
        f'<w:p><w:r><w:t>Alan birimi m</w:t></w:r>'
        f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:t>2</w:t></w:r>'
        f'<w:r><w:rPr><w:vertAlign w:val="baseline"/></w:rPr><w:t> ve su formulu H</w:t></w:r>'
        f'<w:r><w:rPr><w:vertAlign w:val="subscript"/></w:rPr><w:t>2</w:t></w:r>'
        f'<w:r><w:t>O seklindedir.</w:t></w:r></w:p>'
        f'<w:p><w:r><w:t>Ana metinde dipnot</w:t></w:r>'
        f'<w:r><w:footnoteReference w:id="1"/></w:r>'
        f'<w:r><w:t> ve sonnot</w:t></w:r>'
        f'<w:r><w:endnoteReference w:id="2"/></w:r>'
        f'<w:r><w:t> atfi bulunur.</w:t></w:r></w:p>'
        f'</w:body></w:document>'
    )
    footnotes_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:footnotes xmlns:w="{w_ns}">'
        f'<w:footnote w:type="separator" w:id="0"><w:p><w:r><w:t>---</w:t></w:r></w:p></w:footnote>'
        f'<w:footnote w:id="1"><w:p><w:r><w:t>Birinci dipnot aciklama metni.</w:t></w:r></w:p></w:footnote>'
        f'</w:footnotes>'
    )
    endnotes_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:endnotes xmlns:w="{w_ns}">'
        f'<w:endnote w:type="separator" w:id="0"><w:p><w:r><w:t>---</w:t></w:r></w:p></w:endnote>'
        f'<w:endnote w:id="2"><w:p><w:r><w:t>Ikinci sonnot ozel kaynakca notudur.</w:t></w:r></w:p></w:endnote>'
        f'</w:endnotes>'
    )
    comments_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:comments xmlns:w="{w_ns}">'
        f'<w:comment w:id="7" w:author="Ahmet Kaya" w:date="2026-12-10T09:30:00Z">'
        f'<w:p><w:r><w:t>Bu formul kontrol edildi.</w:t></w:r></w:p>'
        f'</w:comment></w:comments>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/footnotes.xml", footnotes_xml)
        zf.writestr("word/endnotes.xml", endnotes_xml)
        zf.writestr("word/comments.xml", comments_xml)


class TestDocxViewerPaket3C(unittest.TestCase):
    """Paket-3C endnotes.xml, yorum yazar/tarih, üst/alt simge ve tıklanabilir referans testleri."""

    def test_parse_endnotes_comments_vertalign_and_note_refs(self):
        """endnotes.xml, yazar/tarihli yorum, w:vertAlign ve dipnot/sonnot referans ayrıştırmasını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "p3c_notlar.docx")
            _build_p3c_docx(docx_path)
            doc = parse_docx_rich_document(docx_path)
            self.assertEqual(doc.error, "")

            sup_runs = [r for p in doc.elements for r in p.runs if r.vert_align == "superscript" and not r.note_ref_kind]
            sub_runs = [r for p in doc.elements for r in p.runs if r.vert_align == "subscript"]
            self.assertTrue(any(r.text == "2" for r in sup_runs))
            self.assertTrue(any(r.text == "2" for r in sub_runs))

            fn_refs = [r for p in doc.elements for r in p.runs if r.note_ref_kind == "footnote"]
            en_refs = [r for p in doc.elements for r in p.runs if r.note_ref_kind == "endnote"]
            self.assertEqual([(r.note_ref_id, r.text, r.vert_align) for r in fn_refs], [("1", "1", "superscript")])
            self.assertEqual([(r.note_ref_id, r.text, r.vert_align) for r in en_refs], [("2", "2", "superscript")])

            by_kind = {a.kind: a for a in doc.aux_items}
            self.assertEqual(by_kind["footnote"].note_id, "1")
            self.assertEqual(by_kind["endnote"].section_label, "Sonnot")
            self.assertEqual(by_kind["endnote"].note_id, "2")
            self.assertEqual(by_kind["comment"].author, "Ahmet Kaya")
            self.assertEqual(by_kind["comment"].date, "2026-12-10")
            self.assertEqual(by_kind["comment"].note_id, "7")

    def test_vertalign_rendering_badges_scope_search_and_sidebar_notes(self):
        """Üst/alt simge offset çizimini, yorum yazar/tarih rozetini, sonnot kapsam aramasını ve Notlar sekmesini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p3c_ui.docx")
                _build_p3c_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p3c_ui.docx"})
                root.update()

                sup_pos = dlg.doc_text.search("m2", "1.0", "end")
                self.assertTrue(bool(sup_pos))
                sup_char_pos = f"{sup_pos}+1c"
                sup_rr = [t for t in dlg.doc_text.tag_names(sup_char_pos) if str(t).startswith("rr_")]
                self.assertTrue(bool(sup_rr))
                self.assertGreater(int(dlg.doc_text.tag_cget(sup_rr[0], "offset") or 0), 0)

                sub_pos = dlg.doc_text.search("H2O", "1.0", "end")
                self.assertTrue(bool(sub_pos))
                sub_char_pos = f"{sub_pos}+1c"
                sub_rr = [t for t in dlg.doc_text.tag_names(sub_char_pos) if str(t).startswith("rr_")]
                self.assertTrue(bool(sub_rr))
                self.assertLess(int(dlg.doc_text.tag_cget(sub_rr[0], "offset") or 0), 0)

                full_txt = dlg.doc_text.get("1.0", "end")
                self.assertIn("[Dipnot 1]", full_txt)
                self.assertIn("[Sonnot 2]", full_txt)
                self.assertIn("[Yorum • Ahmet Kaya • 2026-12-10]", full_txt)

                dlg.search_var.set("ozel kaynakca")
                dlg.search_scope_var.set("Dipnot & Yorumlar")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 1)

                note_items = [dlg.notes_tree.item(i, "text") for i in dlg.notes_tree.get_children()]
                self.assertTrue(any("📌 Dipnot 1" in lbl for lbl in note_items))
                self.assertTrue(any("📎 Sonnot 2" in lbl for lbl in note_items))
                self.assertTrue(any("Ahmet Kaya" in lbl and "2026-12-10" in lbl for lbl in note_items))
                self.assertIn("docx_note_endnote_2", dlg._notes_tree_targets.values())

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_clickable_footnote_and_endnote_hover_and_jump(self):
        """Dipnot/sonnot referanslarına üzerine gelmede önizleme ve tıklandığında atlama davranışını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p3c_jump.docx")
                _build_p3c_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p3c_jump.docx"})
                root.update()

                fn_pos = dlg.doc_text.search("dipnot1", "1.0", "end")
                en_pos = dlg.doc_text.search("sonnot2", "1.0", "end")
                self.assertTrue(bool(fn_pos))
                self.assertTrue(bool(en_pos))

                self.assertEqual(dlg._rich_renderer.get_note_ref_at_index(f"{fn_pos}+6c"), ("footnote", "1"))
                self.assertEqual(dlg._rich_renderer.get_note_ref_at_index(f"{en_pos}+6c"), ("endnote", "2"))
                self.assertEqual(dlg._rich_renderer.get_note_ref_at_index("1.0"), ("", ""))

                preview = dlg._rich_renderer._note_previews.get(("endnote", "2"), "")
                self.assertIn("Sonnot 2", preview)
                self.assertIn("Ikinci sonnot", preview)
                dlg._on_note_ref_hover(preview)
                self.assertIn("Sonnot 2", dlg.status_lbl.cget("text"))
                dlg._on_note_ref_hover("")
                self.assertEqual(dlg.status_lbl.cget("text"), dlg._base_status_text)

                with mock.patch("ib_ui.viewers.ib_docx_viewer_dialog.scroll_text_index_to_top") as mock_scroll:
                    jumped = dlg._rich_renderer.jump_to_note("endnote", "2")
                self.assertTrue(jumped)
                mock_scroll.assert_called_once_with(dlg.doc_text, "docx_note_endnote_2")
                self.assertIn("Sonnot 2 konumuna atlandı", dlg.status_lbl.cget("text"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
