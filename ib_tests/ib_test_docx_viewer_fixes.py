"""Word (.docx) Okuyucu 4 hata düzeltmesi (TOC Scroll-Spy kilidi, pencere geometrisi eşitleme, tablo ve görsel hizalama) için izole regresyon testleri."""

import io
import os
import tempfile
import unittest
from unittest import mock
import zipfile
from PIL import Image

from ib_core.ib_docx_rich_parser import DocxRichCell, DocxRichParagraph, DocxRichRun, DocxRichTable
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_table_ops import compute_aligned_row_tabstops, compute_table_column_widths
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _make_png_bytes(width: int = 40, height: int = 24) -> bytes:
    """Bellekte örnek PNG baytları üretir."""
    im = Image.new("RGB", (width, height), (55, 125, 215))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _write_minimal_docx(out_path: str, body_xml: str, with_media: bool = False) -> None:
    """Testler için geçici dizinde izole .docx dosyası oluşturur."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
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
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/sample.png"/>'
        '</Relationships>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<w:body>{body_xml}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        if with_media:
            zf.writestr("word/_rels/document.xml.rels", doc_rels)
            zf.writestr("word/media/sample.png", _make_png_bytes(48, 30))
        zf.writestr("word/document.xml", doc_xml)


def _inline_drawing_xml(rid: str = "rId5", cx: int = 457200, cy: int = 285750) -> str:
    """Test belgesi için inline görsel XML düğümü üretir."""
    return (
        f'<w:r><w:drawing><wp:inline><wp:extent cx="{cx}" cy="{cy}"/>'
        f'<a:blip r:embed="{rid}"/></wp:inline></w:drawing></w:r>'
    )


class TestDocxViewerFixes(unittest.TestCase):
    """Word Viewer için bildirilen 4 hata düzeltmesinin kalıcı regresyon testleri."""

    def test_toc_click_selection_stays_on_clicked_heading(self):
        """Başlıklar ağacında bir satıra tıklandıktan sonra Scroll-Spy seçiminin bir üst başlığa sıçramadığını doğrular."""
        filler = "".join("<w:p><w:r><w:t>Doldurma satırı içeriği burada yer alır.</w:t></w:r></w:p>" for _ in range(36))
        body_xml = (
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Bölüm 1</w:t></w:r></w:p>'
            f'{filler}'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Bölüm 2</w:t></w:r></w:p>'
            f'{filler}'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Son Bölüm</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Belge sonu kısa metin.</w:t></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "toc_jump.docx")
                _write_minimal_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "toc_jump.docx"})
                root.update()

                iids = dlg.toc_tree.get_children("")
                self.assertEqual(len(iids), 3)

                for target_iid in (iids[1], iids[2]):
                    dlg.toc_tree.selection_set(target_iid)
                    dlg._on_toc_selected(None)
                    root.update()
                    dlg._refresh_live_reading_info()
                    top_ln = int(str(dlg.doc_text.index("@0,0")).split(".")[0])
                    dlg._sync_toc_scroll_spy(top_ln)
                    self.assertEqual(dlg.toc_tree.selection(), (target_iid,))

                # Manuel yukarı kaydırmada (kilit süresi dolunca) Scroll-Spy tekrar ilk başlığı seçmelidir.
                dlg._toc_click_lock_until = 0.0
                dlg.doc_text.yview_moveto(0.0)
                root.update()
                top_ln = int(str(dlg.doc_text.index("@0,0")).split(".")[0])
                dlg._sync_toc_scroll_spy(top_ln)
                self.assertEqual(dlg.toc_tree.selection(), (iids[0],))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_docx_viewer_syncs_geometry_to_parent_window(self):
        """Word Viewer penceresinin sabit geometri yerine ana pencerenin konum ve boyutuna eşitlendiğini doğrular."""
        root = create_test_ctk_root()
        try:
            root.geometry("940x610+120+85")
            root.update_idletasks()
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "geom_sync.docx")
                _write_minimal_docx(docx_path, '<w:p><w:r><w:t>Geometri testi</w:t></w:r></w:p>')
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"), mock.patch(
                    "ib_ui.viewers.ib_docx_viewer_dialog.sync_window_to_parent",
                    wraps=__import__("ib_ui.explorer.ib_window_utils", fromlist=["sync_window_to_parent"]).sync_window_to_parent,
                ) as spy_sync:
                    dlg = DocxViewerDialog(root, docx_path, {"name": "geom_sync.docx"})
                    root.update_idletasks()
                    self.assertGreaterEqual(spy_sync.call_count, 2)
                    self.assertIs(spy_sync.call_args[0][0], dlg)
                    self.assertIs(spy_sync.call_args[0][1], root.winfo_toplevel())
                    self.assertNotEqual(dlg.geometry(), "1120x740+150+60")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_multicolumn_table_cell_text_and_image_alignment(self):
        """Çok sütunlu tabloda orta/sağ hizalı metin ve görsel hücrelerinin hizalı tab durakları aldığını doğrular."""
        tbl = DocxRichTable(
            table_index=1,
            rows=[[
                DocxRichCell(paragraphs=[DocxRichParagraph(runs=[DocxRichRun(text="Sol")], align="left", plain_text="Sol")]),
                DocxRichCell(paragraphs=[DocxRichParagraph(runs=[DocxRichRun(text="Orta")], align="center", plain_text="Orta")]),
                DocxRichCell(paragraphs=[DocxRichParagraph(runs=[DocxRichRun(text="Sağ")], align="right", plain_text="Sağ")]),
            ]],
        )
        widths = compute_table_column_widths(tbl, avail_px=600)
        stops, aligns, aligned_mode = compute_aligned_row_tabstops(tbl.rows[0], widths, base_left_px=24)
        self.assertTrue(aligned_mode)
        self.assertEqual(aligns, ["left", "center", "right"])
        positions = [stops[i] for i in range(0, len(stops), 2)]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(len(set(positions)), len(positions))
        self.assertIn("center", stops)
        self.assertIn("right", stops)

        body_xml = (
            '<w:tbl>'
            '<w:tr>'
            '<w:tc><w:p><w:pPr><w:jc w:val="left"/></w:pPr><w:r><w:t>Sol Hücre</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>Orta Hücre</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:pPr><w:jc w:val="end"/></w:pPr><w:r><w:t>Sağ Hücre</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:pPr><w:jc w:val="center"/></w:pPr>{_inline_drawing_xml()}</w:p></w:tc>'
            '</w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tbl_align.docx")
                _write_minimal_docx(docx_path, body_xml, with_media=True)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tbl_align.docx"})
                root.update()

                pos = dlg.doc_text.search("Orta Hücre", "1.0", "end", elide=True)
                self.assertTrue(bool(pos))
                rp_tags = [t for t in dlg.doc_text.tag_names(pos) if str(t).startswith("rp_")]
                self.assertTrue(bool(rp_tags))
                tab_raw = str(dlg.doc_text.tag_cget(rp_tags[0], "tabs"))
                self.assertIn("center", tab_raw)
                self.assertIn("right", tab_raw)

                dumps = dlg.doc_text.dump("1.0", "end", image=True)
                self.assertEqual(len(dumps), 1)
                img_tags = dlg.doc_text.tag_names(str(dumps[0][2]))
                self.assertIn(rp_tags[0], img_tags)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_body_inline_and_anchored_image_alignment(self):
        """Belge içi ortalı/sağa dayalı (w:jc ve wp:anchor) görsellerin doğru justify etiketiyle çizildiğini doğrular."""
        body_xml = (
            f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr>{_inline_drawing_xml()}</w:p>'
            f'<w:p><w:pPr><w:jc w:val="end"/></w:pPr>{_inline_drawing_xml()}</w:p>'
            '<w:p><w:r><w:drawing><wp:anchor>'
            '<wp:positionH relativeFrom="column"><wp:align>right</wp:align></wp:positionH>'
            '<wp:extent cx="457200" cy="285750"/>'
            '<a:blip r:embed="rId5"/>'
            '</wp:anchor></w:drawing></w:r></w:p>'
            '<w:p><w:r><w:drawing><wp:anchor>'
            '<wp:positionH relativeFrom="column"><wp:posOffset>2700000</wp:posOffset></wp:positionH>'
            '<wp:extent cx="457200" cy="285750"/>'
            '<a:blip r:embed="rId5"/>'
            '</wp:anchor></w:drawing></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "img_align.docx")
                _write_minimal_docx(docx_path, body_xml, with_media=True)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "img_align.docx"})
                root.update()

                dumps = dlg.doc_text.dump("1.0", "end", image=True)
                self.assertEqual(len(dumps), 4)
                justifies = []
                for _kind, _name, idx in dumps:
                    rp_tags = [t for t in dlg.doc_text.tag_names(str(idx)) if str(t).startswith("rp_")]
                    self.assertTrue(bool(rp_tags))
                    justifies.append(str(dlg.doc_text.tag_cget(rp_tags[0], "justify")))
                self.assertEqual(justifies, ["center", "right", "right", "center"])

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_centered_table_aligns_grid_frame_center(self):
        """<w:jc w:val="center"/> ve <w:tblGrid> içeren çok sütunlu tablonun viewer içinde ortalandığını doğrular."""
        from ib_core.ib_docx_rich_parser import parse_docx_rich_document

        body_xml = (
            '<w:tbl>'
            '<w:tblPr><w:jc w:val="center"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="2200"/><w:gridCol w:w="1500"/><w:gridCol w:w="1500"/></w:tblGrid>'
            '<w:tr><w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>S1</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>S2</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "centered_tbl.docx")
                _write_minimal_docx(docx_path, body_xml)
                parsed = parse_docx_rich_document(docx_path, include_media=False)
                tbl = parsed.elements[0]
                self.assertEqual(tbl.align, "center")
                self.assertEqual(tbl.col_widths_dxa, [2200, 1500, 1500])

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "centered_tbl.docx"})
                root.update()

                win_dumps = dlg.doc_text.dump("1.0", "end", window=True)
                self.assertTrue(bool(win_dumps))
                grid_idx = str(win_dumps[0][2])
                rp_tags = [t for t in dlg.doc_text.tag_names(grid_idx) if str(t).startswith("rp_")]
                self.assertTrue(bool(rp_tags))
                self.assertEqual(str(dlg.doc_text.tag_cget(rp_tags[0], "justify")), "center")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_grid_cell_image_height_not_clipped_after_sync(self):
        """Görsel tablo hücresindeki resmin sync_visual_table_grids sonrasında yüksekliğinin 1 satıra sıkışıp kesilmediğini doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import _get_text_line_height_px, sync_visual_table_grids

        body_xml = (
            '<w:tbl>'
            '<w:tr><w:tc><w:p><w:r><w:t>Başlık</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Görsel</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>Öğe</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:pPr><w:jc w:val="center"/></w:pPr>{_inline_drawing_xml(cx=914400, cy=914400)}</w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "cell_img_clip.docx")
                _write_minimal_docx(docx_path, body_xml, with_media=True)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "cell_img_clip.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertTrue(bool(entries))
                sync_visual_table_grids(entries, 640)
                root.update()
                cell_texts = [tb for tb, _est in entries[0]["texts"]]
                self.assertEqual(len(cell_texts), 1)
                cell_tb = cell_texts[0]
                img_min_px = int(getattr(cell_tb, "_ib_img_min_px", 0) or 0)
                self.assertGreater(img_min_px, 40)
                line_px = _get_text_line_height_px(cell_tb)
                h_lines = int(cell_tb.cget("height") or 1)
                self.assertGreater(h_lines, 1)
                self.assertGreaterEqual(h_lines * line_px, img_min_px)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_single_column_table_preserves_leading_and_trailing_empty_paragraphs(self):
        """Tek sütunlu kutu tablosunun başındaki ve sonundaki boş paragrafların (üst/alt boşluk) korunduğunu doğrular."""
        from ib_core.ib_docx_rich_parser import parse_docx_rich_document

        body_xml = (
            '<w:tbl><w:tr><w:tc>'
            '<w:tcPr><w:shd w:val="clear" w:fill="A5C9EB"/></w:tcPr>'
            '<w:p/>'
            '<w:p><w:r><w:t>Akıllı Yedekleme</w:t></w:r></w:p>'
            '<w:p/>'
            '</w:tc></w:tr></w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "box_pad.docx")
                _write_minimal_docx(docx_path, body_xml)
                parsed = parse_docx_rich_document(docx_path, include_media=False)
                cell = parsed.elements[0].rows[0][0]
                self.assertEqual(len(cell.paragraphs), 3)
                self.assertEqual(cell.paragraphs[0].plain_text, "")
                self.assertEqual(cell.paragraphs[1].plain_text, "Akıllı Yedekleme")
                self.assertEqual(cell.paragraphs[2].plain_text, "")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "box_pad.docx"})
                root.update()

                lines = dlg.doc_text.get("1.0", "end-1c").splitlines()
                idx_txt = next(i for i, ln in enumerate(lines) if "Akıllı Yedekleme" in ln)
                self.assertGreater(idx_txt, 0)
                self.assertEqual(lines[idx_txt - 1].strip(), "")
                self.assertLess(idx_txt + 1, len(lines))
                self.assertEqual(lines[idx_txt + 1].strip(), "")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_floating_wrap_none_image_renders_as_overlay_without_pushing_text(self):
        """<wp:wrapNone/> yüzen görselin metin akışını itmeden floating overlay olarak yerleştiğini doğrular."""
        body_xml = (
            '<w:p><w:pPr><w:jc w:val="right"/></w:pPr>'
            '<w:r><w:drawing><wp:anchor>'
            '<wp:positionH relativeFrom="column"><wp:posOffset>3796030</wp:posOffset></wp:positionH>'
            '<wp:positionV relativeFrom="paragraph"><wp:posOffset>-119062</wp:posOffset></wp:positionV>'
            '<wp:extent cx="1848495" cy="866630"/>'
            '<wp:wrapNone/>'
            '<a:blip r:embed="rId5"/>'
            '</wp:anchor></w:drawing></w:r></w:p>'
            '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>2026 Projeler</w:t></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "floating_img.docx")
                _write_minimal_docx(docx_path, body_xml, with_media=True)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "floating_img.docx"})
                root.update()

                self.assertEqual(len(dlg.doc_text.dump("1.0", "end", image=True)), 0)
                overlays = dlg._rich_renderer._border_mgr._floating_overlays
                self.assertEqual(len(overlays), 1)
                self.assertIn("2026 Projeler", dlg.doc_text.get("1.0", "2.end"))

                flt_lbl = overlays[0][0]
                with mock.patch.object(dlg, "_popup_context_menu") as spy_popup, mock.patch.object(
                    dlg, "open_image_lightbox"
                ) as spy_lb:
                    flt_lbl.event_generate("<Button-3>", x=10, y=10)
                    flt_lbl.event_generate("<ButtonPress-1>", x=10, y=10, time=100)
                    flt_lbl.event_generate("<ButtonRelease-1>", x=10, y=10, time=110)
                    flt_lbl.event_generate("<ButtonPress-1>", x=10, y=10, time=150)
                    flt_lbl.event_generate("<ButtonRelease-1>", x=10, y=10, time=160)
                    root.update()
                    spy_popup.assert_called_once()
                    end_i = dlg.context_menu.index("end")
                    menu_labels = [
                        str(dlg.context_menu.entrycget(i, "label"))
                        for i in range(end_i + 1)
                        if dlg.context_menu.type(i) == "command"
                    ]
                    self.assertIn("Tam Boyutta Aç", menu_labels)
                    self.assertIn("Görseli Farklı Kaydet...", menu_labels)
                    self.assertIn("Görseli Panoya Kopyala", menu_labels)
                    self.assertIn("Yazdır... (Ctrl + P)", menu_labels)
                    spy_lb.assert_called_once_with("word/media/sample.png")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_a4_mode_zoom_scales_paper_width_and_margins(self):
        """A4 modunda yakınlaştırma değiştiğinde kağıt genişliği ve iç kenar boşluklarının orantılı ölçeklendiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "a4_zoom.docx")
                _write_minimal_docx(docx_path, '<w:p><w:r><w:t>A4 Sayfa Zoom Testi</w:t></w:r></w:p>')
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "a4_zoom.docx"})
                dlg.set_page_layout("a4")
                dlg._apply_zoom(100)
                root.update()

                w_100 = dlg._effective_a4_width()
                px_100 = int(dlg.doc_text.cget("padx"))

                dlg._apply_zoom(140)
                root.update()
                w_140 = dlg._effective_a4_width()
                px_140 = int(dlg.doc_text.cget("padx"))
                self.assertGreater(w_140, w_100)
                self.assertAlmostEqual(w_140 / float(w_100), 1.4, delta=0.05)
                self.assertGreater(px_140, px_100)

                dlg._apply_zoom(70)
                root.update()
                w_70 = dlg._effective_a4_width()
                px_70 = int(dlg.doc_text.cget("padx"))
                self.assertLess(w_70, w_100)
                self.assertAlmostEqual(w_70 / float(w_100), 0.7, delta=0.05)
                self.assertLess(px_70, px_100)

                dlg.set_page_layout("fluid")
                root.update()
                self.assertEqual(int(dlg.doc_text.cget("padx")), 32)
                self.assertEqual(str(dlg.doc_text.place_info().get("relwidth")), "1")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
