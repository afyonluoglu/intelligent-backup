"""Word (.docx) Okuyucu Paket-2C (PanedWindow, 4 sekmeli gezinme paneli, hiyerarşik başlıklar ve Scroll-Spy) testleri."""

import base64
import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_sidebar_mixin import build_heading_hierarchy_items
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAADklEQVR4nGNg+M9AAAQAAQAA/wH/l2wAAAAASUVORK5CYII="
)


def _build_p2c_docx(out_path: str, mode: str = "rich") -> None:
    """Test senaryolarına göre çok düzeyli başlık, tablo, görsel, dipnot/yorum veya düz .docx üretir."""
    ct_extra = ""
    rels_extra = ""
    if mode == "full":
        ct_extra = (
            '<Default Extension="png" ContentType="image/png"/>'
            '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
            '<Override PartName="/word/comments.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"/>'
        )
        rels_extra = (
            '<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/sample.png"/>'
        )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.styles+xml"/>'
        f'{ct_extra}</Types>'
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
        f'{rels_extra}</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:pPr><w:outlineLvl w:val="2"/></w:pPr></w:style>'
        '</w:styles>'
    )

    body = []
    if mode == "empty":
        body.append('<w:p><w:r><w:t>Başlıksız ve tablosuz düz paragraf içeriği.</w:t></w:r></w:p>')
    elif mode == "table_only":
        body.append('<w:p><w:r><w:t>Başlıksız ama tablo içeren metin.</w:t></w:r></w:p>')
        body.append('<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Kolon A</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Kolon B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    elif mode == "long":
        body.append('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Birinci Ana Bölüm</w:t></w:r></w:p>')
        for i in range(60):
            body.append(f'<w:p><w:r><w:t>İlk bölüm paragraf satırı {i + 1} scroll spy testi için içerik.</w:t></w:r></w:p>')
        body.append('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>İkinci Ana Bölüm</w:t></w:r></w:p>')
        for i in range(40):
            body.append(f'<w:p><w:r><w:t>İkinci bölüm paragraf satırı {i + 1} devam metni.</w:t></w:r></w:p>')
    else:
        body.extend([
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Ana Bölüm</w:t></w:r></w:p>',
            '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Alt Konu Alpha</w:t></w:r></w:p>',
            '<w:p><w:pPr><w:pStyle w:val="Heading3"/></w:pPr><w:r><w:t>Detay İnceleme</w:t></w:r></w:p>',
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Sonuç</w:t></w:r></w:p>',
        ])
        if mode == "full":
            body.append(
                '<w:tbl>'
                '<w:tr><w:tc><w:p><w:r><w:t>Ad</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Tür</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Not</w:t></w:r></w:p></w:tc></w:tr>'
                '<w:tr><w:tc><w:p><w:r><w:t>Veri</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>X</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Tamam</w:t></w:r></w:p></w:tc></w:tr>'
                '</w:tbl>'
            )
            body.append(
                '<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
                '<wp:extent cx="914400" cy="457200"/>'
                '<a:blip xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rId9"/>'
                '</wp:inline></w:drawing></w:r></w:p>'
            )

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body)}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/document.xml", doc_xml)
        if mode == "full":
            zf.writestr("word/media/sample.png", _TINY_PNG)
            zf.writestr(
                "word/footnotes.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:footnote w:type="separator" w:id="0"><w:p><w:r><w:t>---</w:t></w:r></w:p></w:footnote>'
                '<w:footnote w:id="1"><w:p><w:r><w:t>Birinci dipnot açıklaması.</w:t></w:r></w:p></w:footnote>'
                '</w:footnotes>',
            )
            zf.writestr(
                "word/comments.xml",
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:comments xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:comment w:id="1" w:author="Ahmet" w:date="2026-12-12T10:00:00Z">'
                '<w:p><w:r><w:t>Bu tablo güncellenmeli.</w:t></w:r></w:p>'
                '</w:comment></w:comments>',
            )


class TestDocxViewerPaket2C(unittest.TestCase):
    """Paket-2C PanedWindow, hiyerarşik başlıklar, filtre, Scroll-Spy ve 4 sekmeli panel testleri."""

    def test_paned_window_sidebar_toggle_and_focus_mode_compatibility(self):
        """Sol panelin tk.PanedWindow içinde açılıp kapandığını ve odak moduyla uyumlu çalıştığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "paned.docx")
                _build_p2c_docx(docx_path, mode="rich")
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "paned.docx"})
                root.update()

                self.assertIsInstance(dlg.body_paned, tk.PanedWindow)
                self.assertEqual(len(dlg.body_paned.panes()), 2)
                dlg._toggle_toc_sidebar()
                root.update()
                self.assertFalse(dlg._toc_visible)
                self.assertEqual(len(dlg.body_paned.panes()), 1)

                dlg._toggle_toc_sidebar()
                root.update()
                self.assertTrue(dlg._toc_visible)
                self.assertEqual(len(dlg.body_paned.panes()), 2)

                dlg.toggle_focus_mode(True)
                self.assertEqual(len(dlg.body_paned.panes()), 1)
                dlg.toggle_focus_mode(False)
                self.assertEqual(len(dlg.body_paned.panes()), 2)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_hierarchical_headings_tree_and_live_filter(self):
        """H1→H2→H3 iç içe başlık yapısını ve anlık arama filtresini doğrular."""
        hier = build_heading_hierarchy_items([("B1", 1, "toc_h_1"), ("  B2", 2, "toc_h_2"), ("    B3", 3, "toc_h_3")])
        self.assertEqual([h["parent_idx"] for h in hier], [-1, 0, 1])

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "hiyerarsi.docx")
                _build_p2c_docx(docx_path, mode="rich")
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "hiyerarsi.docx"})
                root.update()

                top_ids = dlg.toc_tree.get_children("")
                self.assertEqual([dlg.toc_tree.item(i, "text") for i in top_ids], ["Ana Bölüm", "Sonuç"])
                lvl2_ids = dlg.toc_tree.get_children(top_ids[0])
                self.assertEqual([dlg.toc_tree.item(i, "text") for i in lvl2_ids], ["Alt Konu Alpha"])
                lvl3_ids = dlg.toc_tree.get_children(lvl2_ids[0])
                self.assertEqual([dlg.toc_tree.item(i, "text") for i in lvl3_ids], ["Detay İnceleme"])

                dlg._sidebar_filter_var.set("detay")
                dlg._apply_sidebar_filter()
                filtered_ids = dlg.toc_tree.get_children("")
                self.assertEqual([dlg.toc_tree.item(i, "text") for i in filtered_ids], ["Detay İnceleme"])

                dlg._sidebar_filter_var.set("")
                dlg._apply_sidebar_filter()
                self.assertEqual(len(dlg.toc_tree.get_children("")), 2)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_scroll_spy_and_top_aligned_heading_jump(self):
        """Belge kaydırınca Scroll-Spy'ın aktif başlığı vurguladığını ve tıklamanın başlığı üste hizaladığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "scroll_spy.docx")
                _build_p2c_docx(docx_path, mode="long")
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "scroll_spy.docx"})
                root.update()

                top_ids = dlg.toc_tree.get_children("")
                self.assertEqual(len(top_ids), 2)
                h2_line = int(str(dlg.doc_text.index("toc_h_62")).split(".")[0])
                dlg._sync_toc_scroll_spy(h2_line + 3)
                self.assertEqual(dlg.toc_tree.selection(), (top_ids[1],))

                dlg.doc_text.yview_moveto(0.75)
                root.update()
                dlg.toc_tree.selection_set(top_ids[0])
                dlg._on_toc_selected()
                root.update()
                self.assertLess(float(dlg.doc_text.yview()[0]), 0.15)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_tables_media_and_notes_sidebar_tabs(self):
        """Tablolar, Görseller ve Yorumlar/Dipnotlar sekmelerinin öğeleri listeleyip atlama yaptığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tam_sekmeler.docx")
                _build_p2c_docx(docx_path, mode="full")
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tam_sekmeler.docx"})
                root.update()

                tbl_labels = [dlg.tables_tree.item(i, "text") for i in dlg.tables_tree.get_children()]
                self.assertTrue(any("(2×3)" in lbl for lbl in tbl_labels))

                media_labels = [dlg.media_tree.item(i, "text") for i in dlg.media_tree.get_children()]
                self.assertTrue(any("sample.png" in lbl for lbl in media_labels))

                notes_labels = [dlg.notes_tree.item(i, "text") for i in dlg.notes_tree.get_children()]
                self.assertTrue(any("Dipnot" in lbl for lbl in notes_labels))
                self.assertTrue(any("Ahmet" in lbl and "2026-12-12" in lbl for lbl in notes_labels))

                self.assertEqual(set(dlg._sidebar_tab_btns.keys()), {"headings", "tables", "media", "notes"})
                for tab_btn in dlg._sidebar_tab_btns.values():
                    self.assertEqual(tab_btn.winfo_manager(), "grid")
                req_sum = sum(b.winfo_reqwidth() for b in dlg._sidebar_tab_btns.values())
                self.assertLessEqual(req_sum, dlg.SIDEBAR_DEFAULT_WIDTH)

                dlg.switch_sidebar_tab("tables")
                self.assertEqual(dlg._active_sidebar_tab, "tables")
                dlg.tables_tree.selection_set(dlg.tables_tree.get_children()[0])
                dlg._on_table_sidebar_selected()

                dlg.switch_sidebar_tab("media")
                dlg.media_tree.selection_set(dlg.media_tree.get_children()[0])
                dlg._on_media_sidebar_selected()

                dlg.switch_sidebar_tab("notes")
                dlg.notes_tree.selection_set(dlg.notes_tree.get_children()[0])
                dlg._on_note_sidebar_selected()

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_empty_sidebar_auto_hides_only_when_all_tabs_empty(self):
        """Başlık olmasa bile tablo varsa panelin açık kaldığını, tüm sekmeler boşsa gizlendiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                p_empty = os.path.join(tmp, "bos.docx")
                p_tbl = os.path.join(tmp, "sadece_tablo.docx")
                _build_p2c_docx(p_empty, mode="empty")
                _build_p2c_docx(p_tbl, mode="table_only")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg_empty = DocxViewerDialog(root, p_empty, {"name": "bos.docx"})
                root.update()
                self.assertFalse(dlg_empty._toc_visible)
                self.assertEqual(len(dlg_empty.body_paned.panes()), 1)
                dlg_empty.destroy()

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg_tbl = DocxViewerDialog(root, p_tbl, {"name": "sadece_tablo.docx"})
                root.update()
                self.assertTrue(dlg_tbl._toc_visible)
                self.assertEqual(len(dlg_tbl.body_paned.panes()), 2)
                dlg_tbl.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
