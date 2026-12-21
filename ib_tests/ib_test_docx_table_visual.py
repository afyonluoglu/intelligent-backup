"""Word (.docx) Okuyucu tablo stili (tblStylePr/tblLook) ve gerçek çok sütunlu görsel tablo ızgarası testleri."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock
import zipfile

from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


_GRID_TABLE_STYLES_XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:style w:type="table" w:styleId="GridTable4-Accent2">'
    '<w:name w:val="Grid Table 4 Accent 2"/>'
    '<w:tblPr><w:tblBorders>'
    '<w:top w:val="single" w:sz="4" w:color="F4B083"/>'
    '<w:bottom w:val="single" w:sz="4" w:color="F4B083"/>'
    '<w:insideH w:val="single" w:sz="4" w:color="F4B083"/>'
    '<w:insideV w:val="single" w:sz="4" w:color="F4B083"/>'
    '</w:tblBorders></w:tblPr>'
    '<w:tblStylePr w:type="firstRow">'
    '<w:rPr><w:b/><w:color w:val="FFFFFF"/></w:rPr>'
    '<w:tcPr><w:shd w:val="clear" w:fill="ED7D31"/></w:tcPr>'
    '</w:tblStylePr>'
    '<w:tblStylePr w:type="firstCol">'
    '<w:rPr><w:b/><w:color w:val="FFFFFF"/></w:rPr>'
    '<w:tcPr><w:shd w:val="clear" w:fill="ED7D31"/></w:tcPr>'
    '</w:tblStylePr>'
    '<w:tblStylePr w:type="band1Horz">'
    '<w:tcPr><w:shd w:val="clear" w:fill="FCE4D6"/></w:tcPr>'
    '</w:tblStylePr>'
    '<w:tblStylePr w:type="band2Horz">'
    '<w:tcPr><w:shd w:val="clear" w:fill="FFFFFF"/></w:tcPr>'
    '</w:tblStylePr>'
    '</w:style>'
    '</w:styles>'
)


def _write_styled_table_docx(out_path: str, body_xml: str) -> None:
    """GridTable4-Accent2 stili içeren izole .docx test belgesi üretir."""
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
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{body_xml}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/styles.xml", _GRID_TABLE_STYLES_XML)
        zf.writestr("word/document.xml", doc_xml)


def _sample_orange_table_xml(with_page_break: bool = False) -> str:
    """Turuncu başlıklı, turuncu ilk sütunlu ve zebra satırlı 3 sütunlu örnek tablo XML'i döndürür."""
    brk = '<w:lastRenderedPageBreak/>' if with_page_break else ''
    return (
        '<w:tbl>'
        '<w:tblPr>'
        '<w:tblStyle w:val="GridTable4-Accent2"/>'
        '<w:tblLook w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
        '</w:tblPr>'
        '<w:tr><w:trPr><w:tblHeader/></w:trPr>'
        '<w:tc><w:p><w:r><w:t>Özellik</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Açıklama</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Öncelik</w:t></w:r></w:p></w:tc>'
        '</w:tr>'
        '<w:tr>'
        '<w:tc><w:p><w:r><w:t>A4 Modu</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Okuma konforu sağlar ve uzun metinleri dengeler.</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Yüksek</w:t></w:r></w:p></w:tc>'
        '</w:tr>'
        '<w:tr>'
        f'<w:tc><w:p><w:r>{brk}<w:t>Okuma Teması</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Göz yormayan </w:t></w:r><w:r><w:rPr><w:b/><w:color w:val="1D4ED8"/></w:rPr><w:t>Sepya Kağıt</w:t></w:r><w:r><w:t> modu.</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Orta</w:t></w:r></w:p></w:tc>'
        '</w:tr>'
        '</w:tbl>'
    )


class TestDocxTableVisual(unittest.TestCase):
    """Word tablo stilleri ve görsel çok sütunlu tablo ızgarası testleri."""

    def test_tbl_style_pr_and_tbl_look_resolve_orange_header_first_col_and_zebra_bands(self):
        """tblStylePr ve tblLook ile turuncu başlık, ilk sütun ve zebra satır renklerinin çözümlendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "orange_tbl.docx")
            _write_styled_table_docx(docx_path, _sample_orange_table_xml())
            doc = parse_docx_rich_document(docx_path, include_media=False)
            tbl = doc.elements[0]
            self.assertTrue(tbl.has_header_row)
            self.assertEqual(tbl.rows[0][0].bg_hex, "#ed7d31")
            self.assertEqual(tbl.rows[0][1].bg_hex, "#ed7d31")
            self.assertEqual(tbl.rows[0][0].paragraphs[0].runs[0].color_hex, "#ffffff")
            self.assertTrue(tbl.rows[0][0].paragraphs[0].runs[0].bold)
            self.assertEqual(tbl.rows[1][0].bg_hex, "#ed7d31")
            self.assertEqual(tbl.rows[1][1].bg_hex, "#fce4d6")
            self.assertEqual(tbl.rows[2][1].bg_hex, "#ffffff")

    def test_visual_grid_embedded_with_colors_borders_and_page_break_split(self):
        """İç içe turuncu tablonun gerçek görsel ızgarayla çizildiğini ve sayfa kırılımında bölündüğünü doğrular."""
        body_xml = (
            '<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="DDF4FF"/></w:tcPr>'
            '<w:p><w:r><w:t>2. Kullanım Kolaylığı Önerileri</w:t></w:r></w:p>'
            f'{_sample_orange_table_xml(with_page_break=True)}'
            '</w:tc></w:tr></w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "nested_orange.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "nested_orange.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 2)
                bgs = [str(lbl.cget("bg")).lower() for lbl, _r, _ob in entries[0]["labels"]]
                self.assertIn("#ed7d31", bgs)
                self.assertIn("#fce4d6", bgs)
                self.assertIn("Sayfa 2", dlg.doc_text.get("1.0", "end"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_visual_grid_rich_cell_formatting_and_search_highlighting(self):
        """Zengin run içeren görsel tablo hücrelerinde arama vurgulamasının çalıştığını ve temizlendiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "search_grid.docx")
                _write_styled_table_docx(docx_path, _sample_orange_table_xml())
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "search_grid.docx"})
                root.update()

                dlg.search_var.set("Sepya")
                dlg.perform_search()
                root.update()
                self.assertGreaterEqual(len(dlg._search_matches), 1)
                cell_texts = [tb for tb, _h in dlg._rich_renderer._grid_entries[0]["texts"]]
                self.assertTrue(any(bool(tb.tag_ranges("cell_search_match")) for tb in cell_texts))

                dlg.search_var.set("")
                dlg.perform_search()
                root.update()
                self.assertFalse(any(bool(tb.tag_ranges("cell_search_match")) for tb in cell_texts))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_visual_grid_adapts_colors_for_dark_reading_theme(self):
        """Koyu okuma temasında görsel tablo hücresi arka planlarının koyu temaya uyarlandığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "dark_grid.docx")
                _write_styled_table_docx(docx_path, _sample_orange_table_xml())
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "dark_grid.docx"})
                dlg.set_reading_theme("dark")
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertTrue(bool(entries))
                bgs = [str(lbl.cget("bg")).lower() for lbl, _r, _ob in entries[0]["labels"]]
                self.assertNotIn("#ffffff", bgs)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_visual_grid_multi_cell_range_selection_and_ctrl_c_copy(self):
        """Görsel tabloda seçilen alt satır/sütun aralığının vurgulandığını ve yalnızca seçili hücrelerin kopyalandığını doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import apply_table_cell_selection, clear_table_cell_selection

        body_xml = (
            '<w:tbl>'
            '<w:tr><w:tc><w:p><w:r><w:t>H1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>H2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>H3</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>A1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>A2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>A3</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>B1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>B2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>B3</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sel_grid.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sel_grid.docx"})
                root.update()

                entry = dlg._rich_renderer._grid_entries[0]
                tsv = apply_table_cell_selection(dlg, entry, 1, 1, 2, 2)
                self.assertEqual(tsv, "A2\tA3\nB2\tB3")
                dlg.copy_selected_text()
                self.assertEqual(dlg.clipboard_get(), "A2\tA3\nB2\tB3")
                highlighted = [c for c in entry["cells"] if str(c["widget"].cget("bg")).lower() == "#bfdbfe"]
                self.assertEqual(len(highlighted), 4)

                clear_table_cell_selection(dlg)
                self.assertFalse(any(str(c["widget"].cget("bg")).lower() == "#bfdbfe" for c in entry["cells"]))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_select_single_column_box_table_and_multi_para_grid_cell(self):
        """Tek sütunlu büyük kutu tablosunun ve çok paragraflı hücrenin tek komutla seçilip kopyalandığını doğrular."""
        body_xml = (
            '<w:p><w:r><w:t>Öncesi</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc>'
            '<w:p><w:r><w:t>Kutu Paragraf 1</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Kutu Paragraf 2</w:t></w:r></w:p>'
            '</w:tc></w:tr></w:tbl>'
            '<w:tbl><w:tr>'
            '<w:tc><w:p><w:r><w:t>Hücre Satır 1</w:t></w:r></w:p><w:p><w:r><w:t>Hücre Satır 2</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Sağ Hücre</w:t></w:r></w:p></w:tc>'
            '</w:tr></w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "box_and_cell.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "box_and_cell.docx"})
                root.update()

                self.assertTrue(dlg.select_table_in_document(1))
                self.assertEqual(dlg.doc_text.tag_names()[-1], "sel")
                self.assertTrue(bool(dlg.doc_text.cget("inactiveselectbackground")))
                dlg.copy_selected_text()
                copied_box = dlg.clipboard_get()
                self.assertIn("Kutu Paragraf 1", copied_box)
                self.assertIn("Kutu Paragraf 2", copied_box)
                self.assertNotIn("Öncesi", copied_box)

                entry = dlg._rich_renderer._grid_entries[0]
                rich_cell = entry["cells"][0]
                dlg._last_right_clicked_cell = (entry, rich_cell)
                self.assertTrue(dlg._select_active_grid_cell())
                self.assertEqual(rich_cell["widget"].tag_names()[-1], "sel")
                self.assertTrue(bool(rich_cell["widget"].cget("selectbackground")))
                self.assertTrue(bool(rich_cell["widget"].cget("inactiveselectbackground")))
                dlg.copy_selected_text()
                copied_cell = dlg.clipboard_get()
                self.assertIn("Hücre Satır 1", copied_cell)
                self.assertIn("Hücre Satır 2", copied_cell)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_split_table_chunks_keep_exact_tblgrid_widths_and_fit_page(self):
        """Sayfa kırılımıyla bölünen tabloda iki parçanın da <w:tblGrid> oranlarını koruyup aynı genişlikte kaldığını ve dar tabloların genişlemediğini doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import sync_visual_table_grids

        split_tbl_xml = (
            '<w:tbl>'
            '<w:tblPr><w:tblStyle w:val="GridTable4-Accent2"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="1955"/><w:gridCol w:w="7999"/><w:gridCol w:w="809"/></w:tblGrid>'
            '<w:tr><w:trPr><w:tblHeader/></w:trPr>'
            '<w:tc><w:p><w:r><w:t>Özellik</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Açıklama ve Sağlayacağı Fayda</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Öncelik</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr>'
            '<w:tc><w:p><w:r><w:t>Okuma Temaları (Beyaz / Sepya / Gece)</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Varsayılan beyaz kağıda ek olarak göz yormayan </w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>Sepya Kağıt</w:t></w:r><w:r><w:t> modu.</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Yüksek</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr>'
            '<w:tc><w:p><w:r><w:lastRenderedPageBreak/><w:rPr><w:b/><w:color w:val="1D4ED8"/></w:rPr><w:t>Yenile</w:t></w:r><w:r><w:t> (F5)</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Kullanıcı </w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>Word ile Aç</w:t></w:r><w:r><w:t> düğmesiyle düzenleyebilir.</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Orta</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
            '<w:tbl>'
            '<w:tblGrid><w:gridCol w:w="1500"/><w:gridCol w:w="1500"/></w:tblGrid>'
            '<w:tr><w:tc><w:p><w:r><w:t>Dar 1</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Dar 2</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "split_grid_w.docx")
                _write_styled_table_docx(docx_path, split_tbl_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "split_grid_w.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 3)
                sync_visual_table_grids(entries, 760)
                root.update()

                mins_chunk1 = [int(entries[0]["frame"].grid_columnconfigure(i)["minsize"]) for i in range(3)]
                mins_chunk2 = [int(entries[1]["frame"].grid_columnconfigure(i)["minsize"]) for i in range(3)]
                self.assertEqual(mins_chunk1, mins_chunk2)
                self.assertLessEqual(sum(mins_chunk1), 760)
                self.assertGreater(mins_chunk1[1], mins_chunk1[0] * 3)
                self.assertGreater(mins_chunk1[0], mins_chunk1[2])

                narrow_mins = [int(entries[2]["frame"].grid_columnconfigure(i)["minsize"]) for i in range(2)]
                self.assertLess(sum(narrow_mins), 300)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_single_cell_narrow_centered_table_uses_defined_width(self):
        """Tek hücreli ve dar genişlikli ortalı tablonun sayfa genişliğine yayılmadan tanımlı genişlikte ve ortalı çizildiğini doğrular."""
        body_xml = (
            '<w:tbl>'
            '<w:tblPr><w:tblStyle w:val="GridTable4-Accent2"/><w:jc w:val="center"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="4500"/></w:tblGrid>'
            '<w:tr><w:tc><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>A</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "single_cell_narrow.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "single_cell_narrow.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 1)
                col_min = int(entries[0]["frame"].grid_columnconfigure(0)["minsize"])
                self.assertGreater(col_min, 200)
                self.assertLess(col_min, 450)
                win_dumps = dlg.doc_text.dump("1.0", "end", window=True)
                self.assertTrue(bool(win_dumps))
                rp_tags = [t for t in dlg.doc_text.tag_names(str(win_dumps[0][2])) if str(t).startswith("rp_")]
                self.assertTrue(bool(rp_tags))
                self.assertEqual(str(dlg.doc_text.tag_cget(rp_tags[0], "justify")), "center")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_empty_shaded_bordered_table_is_parsed_and_rendered(self):
        """İçinde hiç metin bulunmayan ancak dolgu rengi veya kenarlığı olan tablonun ayrıştırılıp çizildiğini doğrular."""
        body_xml = (
            '<w:tbl>'
            '<w:tblPr><w:jc w:val="center"/></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="4531"/><w:gridCol w:w="2552"/></w:tblGrid>'
            '<w:tr>'
            '<w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="BFBFBF"/></w:tcPr><w:p/></w:tc>'
            '<w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="F2CEED"/></w:tcPr><w:p/></w:tc>'
            '</w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "empty_colored_tbl.docx")
                _write_styled_table_docx(docx_path, body_xml)
                parsed = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(len(parsed.elements), 1)
                tbl = parsed.elements[0]
                self.assertEqual(len(tbl.rows), 1)
                self.assertEqual(len(tbl.rows[0]), 2)
                self.assertEqual(tbl.rows[0][0].bg_hex, "#bfbfbf")
                self.assertEqual(tbl.rows[0][1].bg_hex, "#f2ceed")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "empty_colored_tbl.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 1)
                bgs = [str(lbl.cget("bg")).lower() for lbl, _r, _ob in entries[0]["labels"]]
                self.assertIn("#bfbfbf", bgs)
                self.assertIn("#f2ceed", bgs)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_grid_per_cell_colored_and_thick_borders(self):
        """Izgara tablosunda kalın üst mavi kenarlığın ve hücre bazlı kırmızı iç/alt kenarlıkların kendi renk ve kalınlığında çizildiğini doğrular."""
        body_xml = (
            '<w:tbl>'
            '<w:tblPr>'
            '<w:jc w:val="center"/>'
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="18" w:color="4C94D8"/>'
            '<w:left w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/>'
            '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
            '</w:tblBorders>'
            '</w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="2689"/><w:gridCol w:w="4394"/></w:tblGrid>'
            '<w:tr>'
            '<w:tc><w:tcPr><w:tcBorders><w:bottom w:val="single" w:sz="4" w:color="EE0000"/></w:tcBorders>'
            '<w:shd w:val="clear" w:fill="BFBFBF"/></w:tcPr><w:p/></w:tc>'
            '<w:tc><w:tcPr><w:tcBorders><w:bottom w:val="single" w:sz="4" w:color="EE0000"/></w:tcBorders>'
            '<w:shd w:val="clear" w:fill="F2CEED"/></w:tcPr><w:p><w:r><w:t>C</w:t></w:r></w:p></w:tc>'
            '</w:tr>'
            '<w:tr>'
            '<w:tc><w:tcPr><w:tcBorders>'
            '<w:top w:val="single" w:sz="4" w:color="EE0000"/><w:left w:val="single" w:sz="4" w:color="EE0000"/>'
            '<w:bottom w:val="single" w:sz="4" w:color="EE0000"/><w:right w:val="single" w:sz="4" w:color="EE0000"/>'
            '</w:tcBorders><w:shd w:val="clear" w:fill="BFBFBF"/></w:tcPr><w:p/></w:tc>'
            '<w:tc><w:tcPr><w:tcBorders>'
            '<w:top w:val="single" w:sz="4" w:color="EE0000"/><w:left w:val="single" w:sz="4" w:color="EE0000"/>'
            '<w:bottom w:val="single" w:sz="4" w:color="EE0000"/><w:right w:val="single" w:sz="4" w:color="EE0000"/>'
            '</w:tcBorders><w:shd w:val="clear" w:fill="F2CEED"/></w:tcPr><w:p/></w:tc>'
            '</w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "per_cell_bdr.docx")
                _write_styled_table_docx(docx_path, body_xml)
                parsed = parse_docx_rich_document(docx_path, include_media=False)
                tbl = parsed.elements[0]
                self.assertEqual(tbl.rows[0][0].border_top_hex, "#4c94d8")
                self.assertGreaterEqual(tbl.rows[0][0].border_top_px, 3)
                self.assertEqual(tbl.rows[0][0].border_bottom_hex, "#ee0000")
                self.assertEqual(tbl.rows[0][0].border_left_hex, "")
                self.assertEqual(tbl.rows[1][0].border_top_hex, "#ee0000")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "per_cell_bdr.docx"})
                root.update()

                outer = dlg._rich_renderer._grid_entries[0]["frame"]
                strip_colors = []
                blue_heights = []
                for cf in outer.winfo_children():
                    for sub in cf.winfo_children():
                        if isinstance(sub, tk.Frame) and not sub.winfo_children():
                            bg = str(sub.cget("bg")).lower()
                            strip_colors.append(bg)
                            if bg == "#4c94d8":
                                blue_heights.append(int(sub.cget("height") or 0))
                self.assertIn("#4c94d8", strip_colors)
                self.assertIn("#ee0000", strip_colors)
                self.assertTrue(any(h >= 2 for h in blue_heights))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_grid_multiline_cell_with_trailing_empty_para_not_clipped(self):
        """Çok satırlı ve sonunda boş satır bulunan dar hücrenin yüksekliğinin tüm satırları gösterecek biçimde ayarlandığını doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import sync_visual_table_grids

        body_xml = (
            '<w:tbl>'
            '<w:tblPr><w:tblBorders>'
            '<w:top w:val="single" w:sz="18" w:color="4C94D8"/>'
            '<w:left w:val="single" w:sz="2" w:color="4C94D8"/>'
            '<w:bottom w:val="single" w:sz="2" w:color="4C94D8"/>'
            '<w:right w:val="single" w:sz="2" w:color="4C94D8"/>'
            '</w:tblBorders></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="5524"/></w:tblGrid>'
            '<w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:tcPr>'
            '<w:p><w:r><w:t xml:space="preserve"> </w:t></w:r></w:p>'
            '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>Bu tablonun sadece mavi bir üst çizgisi var</w:t></w:r></w:p>'
            '<w:p/>'
            '</w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "multiline_cell.docx")
                _write_styled_table_docx(docx_path, body_xml)
                parsed = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(len(parsed.elements[0].rows[0][0].paragraphs), 3)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "multiline_cell.docx"})
                dlg._apply_zoom(150)
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 1)
                sync_visual_table_grids(entries, 760)
                root.update()
                cell_tb = entries[0]["texts"][0][0]
                self.assertGreaterEqual(int(cell_tb.cget("height") or 1), 3)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_large_uniform_table_uses_lightweight_cells_and_seamless_chunks(self):
        """Tek tip kenarlıklı büyük tabloların 12 satırlık bitişik dilimlere bölündüğünü ve tek widget ile dilimler arası seçimi koruduğunu doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import apply_table_cell_selection

        rows_xml = "".join(
            f'<w:tr>'
            f'<w:tc><w:p><w:r><w:t>{r + 1}</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:r><w:t>Satir {r + 1} Kolon B</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:r><w:t>Satir {r + 1} Kolon C</w:t></w:r></w:p></w:tc>'
            f'</w:tr>'
            for r in range(30)
        )
        body_xml = (
            '<w:tbl><w:tblPr><w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '<w:insideV w:val="single" w:sz="4" w:color="CBD5E1"/>'
            '</w:tblBorders></w:tblPr>'
            f'{rows_xml}</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "large_uniform.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "large_uniform.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 3)
                first_cell = entries[0]["cells"][0]
                self.assertIs(first_cell["frame"], first_cell["widget"])

                tsv = apply_table_cell_selection(dlg, entries[0], 8, 0, 16, 2)
                self.assertEqual(len(tsv.splitlines()), 9)
                self.assertIn("9\tSatir 9 Kolon B\tSatir 9 Kolon C", tsv)
                self.assertIn("17\tSatir 17 Kolon B\tSatir 17 Kolon C", tsv)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_asymmetric_border_table_preserves_strip_borders(self):
        """Farklı renkli/kalınlıklı asimetrik kenarlıklarda şerit kenarlık yolunun korunduğunu doğrular."""
        body_xml = (
            '<w:tbl><w:tblPr><w:tblBorders>'
            '<w:top w:val="single" w:sz="12" w:color="2563EB"/>'
            '<w:bottom w:val="single" w:sz="8" w:color="DC2626"/>'
            '</w:tblBorders></w:tblPr>'
            '<w:tr><w:tc><w:p><w:r><w:t>A1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>B1</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>A2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>B2</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "asym_tbl.docx")
                _write_styled_table_docx(docx_path, body_xml)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "asym_tbl.docx"})
                root.update()

                entries = dlg._rich_renderer._grid_entries
                self.assertEqual(len(entries), 1)
                first_cell = entries[0]["cells"][0]
                self.assertIsNot(first_cell["frame"], first_cell["widget"])

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
