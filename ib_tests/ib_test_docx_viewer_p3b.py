"""Word (.docx) Okuyucu Paket-3B (akıllı çok sütunlu tablo hizalama, hücre içi görsel, grid_span, tablo TSV/Markdown/CSV ve medya düğmesi yerleşimi) testleri."""

import io
import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock
import zipfile
from PIL import Image

from ib_core.ib_docx_rich_parser import DocxRichCell, DocxRichParagraph, DocxRichRun, DocxRichTable
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_table_ops import (
    compute_row_tabstops,
    compute_table_column_widths,
    docx_table_to_matrix,
    export_docx_table_to_csv,
    format_docx_table_as_markdown,
    format_docx_table_as_tsv,
)
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _make_png_bytes(width: int = 32, height: int = 24) -> bytes:
    """Bellekte örnek PNG baytları üretir."""
    im = Image.new("RGB", (width, height), (45, 130, 210))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _cell(text: str, span: int = 1, img_path: str = "", img_w: int = 0, img_h: int = 0) -> DocxRichCell:
    """Testler için tek paragraflı örnek tablo hücresi üretir."""
    runs = []
    if img_path:
        runs.append(DocxRichRun(image_media_path=img_path, image_w_px=img_w, image_h_px=img_h))
    if text:
        runs.append(DocxRichRun(text=text))
    para = DocxRichParagraph(runs=runs, plain_text=text)
    return DocxRichCell(paragraphs=[para], grid_span=span)


def _build_p3b_docx(out_path: str) -> None:
    """Çok sütunlu, hücre içi görselli ve gridSpan birleşik hücreli örnek .docx oluşturur."""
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
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/cell_icon.png"/>'
        '</Relationships>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        '<w:p><w:r><w:t>Tablo öncesi giriş paragrafı.</w:t></w:r></w:p>'
        '<w:tbl>'
        '<w:tr>'
        '<w:tc><w:p><w:r><w:t>Öğe | Tür</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Açıklama</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Durum</w:t></w:r></w:p></w:tc>'
        '</w:tr>'
        '<w:tr>'
        '<w:tc><w:p>'
        '<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        '<wp:extent cx="304800" cy="228600"/>'
        '<a:blip xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rId5"/>'
        '</wp:inline></w:drawing></w:r>'
        '<w:r><w:t>Simge Hücre</w:t></w:r>'
        '</w:p></w:tc>'
        '<w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr>'
        '<w:p><w:r><w:t>İki sütunu kaplayan birleşik açıklama</w:t></w:r></w:p></w:tc>'
        '</w:tr>'
        '</w:tbl>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/media/cell_icon.png", _make_png_bytes(32, 24))


class TestDocxViewerPaket3B(unittest.TestCase):
    """Paket-3B tablo hizalama, hücre içi görsel, birleşik hücre ve dışa aktarım testleri."""

    def test_dynamic_column_tabstops_and_grid_span(self):
        """Dinamik sütun genişliklerinin ve grid_span tab duraklarının hizalandığını doğrular."""
        tbl = DocxRichTable(
            table_index=1,
            rows=[
                [_cell("Ad"), _cell("Geniş Açıklama Metni Buraya Gelir"), _cell("Not")],
                [_cell("Birleşik Başlık", span=2), _cell("Sağ")],
            ],
        )
        widths = compute_table_column_widths(tbl, avail_px=600)
        self.assertEqual(len(widths), 3)
        self.assertGreater(widths[1], widths[0])
        stops_normal = compute_row_tabstops(tbl.rows[0], widths, base_left_px=24)
        stops_merged = compute_row_tabstops(tbl.rows[1], widths, base_left_px=24)
        self.assertEqual(len(stops_normal), 2)
        self.assertEqual(len(stops_merged), 1)
        self.assertEqual(stops_merged[0], stops_normal[1])

    def test_table_export_tsv_markdown_and_csv(self):
        """grid_span uyumlu TSV, Markdown (pipe kaçışlı) ve UTF-8 BOM CSV dışa aktarımını doğrular."""
        tbl = DocxRichTable(
            table_index=1,
            rows=[
                [_cell("Öğe | Tür"), _cell("Açıklama"), _cell("Durum")],
                [_cell("Şifre"), _cell("Birleşik Not", span=2)],
            ],
        )
        matrix = docx_table_to_matrix(tbl)
        self.assertEqual(matrix[0], ["Öğe | Tür", "Açıklama", "Durum"])
        self.assertEqual(matrix[1], ["Şifre", "Birleşik Not", ""])

        tsv = format_docx_table_as_tsv(tbl)
        self.assertEqual(tsv, "Öğe | Tür\tAçıklama\tDurum\nŞifre\tBirleşik Not\t")

        md = format_docx_table_as_markdown(tbl)
        self.assertIn("| Öğe \\| Tür | Açıklama | Durum |", md)
        self.assertIn("| --- | --- | --- |", md)
        self.assertIn("| Şifre | Birleşik Not |  |", md)

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "cikti.csv")
            saved = export_docx_table_to_csv(tbl, csv_path)
            self.assertEqual(saved, csv_path)
            self.assertTrue(os.path.isfile(csv_path))
            with open(csv_path, "rb") as fh:
                raw_bytes = fh.read()
            self.assertTrue(raw_bytes.startswith(b"\xef\xbb\xbf"))
            decoded = raw_bytes.decode("utf-8-sig")
            self.assertIn("Öğe | Tür,Açıklama,Durum", decoded)
            self.assertIn("Şifre,Birleşik Not,", decoded)

    def test_multicolumn_cell_inline_image_tabstops_and_button_layout(self):
        """Çok sütunlu tabloda hücre görseli, tab durakları, tablo etiketi ve medya çıkarma düğmesi yerleşimini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p3b_tablo.docx")
                _build_p3b_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p3b_tablo.docx"})
                root.update()

                dumps = dlg.doc_text.dump("1.0", "end", image=True)
                self.assertEqual(len(dumps), 1)
                img_pos = str(dumps[0][2])
                self.assertEqual(dlg.get_media_path_at_text_index(img_pos), "word/media/cell_icon.png")

                tbl_ranges = dlg.doc_text.tag_ranges("docx_tbl_idx_1")
                self.assertTrue(bool(tbl_ranges))
                resolved_tbl = dlg.get_table_at_text_index(str(tbl_ranges[0]))
                self.assertIsNotNone(resolved_tbl)
                self.assertEqual(resolved_tbl.table_index, 1)

                first_row_pos = dlg.doc_text.search("Öğe | Tür", str(tbl_ranges[0]), str(tbl_ranges[1]), elide=True)
                self.assertTrue(bool(first_row_pos))
                first_tags = dlg.doc_text.tag_names(first_row_pos)
                rp_tags = [t for t in first_tags if str(t).startswith("rp_")]
                self.assertTrue(bool(rp_tags))
                tab_cfg = dlg.doc_text.tag_cget(rp_tags[0], "tabs")
                self.assertEqual(len(str(tab_cfg).split()), 2)

                merged_pos = dlg.doc_text.search("İki sütunu kaplayan birleşik açıklama", str(tbl_ranges[0]), str(tbl_ranges[1]), elide=True)
                self.assertTrue(bool(merged_pos))
                merged_rp = [t for t in dlg.doc_text.tag_names(merged_pos) if str(t).startswith("rp_")]
                self.assertTrue(bool(merged_rp))
                merged_tabs = dlg.doc_text.tag_cget(merged_rp[0], "tabs")
                self.assertEqual(len(str(merged_tabs).split()), 1)

                media_holder = dlg._sidebar_tab_frames["media"]
                children = list(media_holder.pack_slaves())
                self.assertIs(children[0], dlg._extract_media_btn)
                self.assertEqual(dlg._extract_media_btn.pack_info().get("side"), "bottom")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_viewer_table_clipboard_csv_and_sidebar_menu(self):
        """TSV/Markdown pano kopyalama, CSV dışa aktarma ve Tablolar yan panel sağ tık menüsünü doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "p3b_actions.docx")
                out_csv = os.path.join(tmp, "disa_tablo.csv")
                _build_p3b_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "p3b_actions.docx"})
                root.update()

                captured = []
                with mock.patch.object(dlg, "clipboard_clear"), mock.patch.object(
                    dlg, "clipboard_append", side_effect=lambda txt: captured.append(txt)
                ), mock.patch.object(dlg, "update_idletasks"):
                    self.assertTrue(dlg.copy_table_as_tsv(1))
                    self.assertTrue(dlg.copy_table_as_markdown(1))

                self.assertEqual(len(captured), 2)
                self.assertIn("Öğe | Tür\tAçıklama\tDurum", captured[0])
                self.assertIn("Simge Hücre\tİki sütunu kaplayan birleşik açıklama\t", captured[0])
                self.assertIn("| Öğe \\| Tür | Açıklama | Durum |", captured[1])

                with mock.patch("ib_ui.viewers.ib_docx_table_ops.filedialog.asksaveasfilename", return_value=out_csv):
                    saved_path = dlg.export_table_as_csv(1)
                self.assertEqual(saved_path, out_csv)
                self.assertTrue(os.path.isfile(out_csv))

                iids = dlg.tables_tree.get_children()
                self.assertEqual(len(iids), 1)
                dlg.tables_tree.selection_set(iids[0])
                fake_evt = mock.Mock(y=4, x_root=100, y_root=100)
                with mock.patch.object(dlg.tables_tree, "identify_row", return_value=iids[0]), mock.patch.object(
                    dlg, "_show_table_context_menu"
                ) as mock_menu:
                    dlg._on_table_sidebar_context_menu(fake_evt)
                mock_menu.assert_called_once_with(fake_evt, 1)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
