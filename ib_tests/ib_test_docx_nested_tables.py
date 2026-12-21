"""Word (.docx) Okuyucu iç içe tablo (tablo içinde tablo) ayrıştırma, çizim, sayfalama ve dışa aktarım testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _write_nested_docx(out_path: str, body_xml: str, pages_meta: int = 0) -> None:
    """Testler için geçici dizinde iç içe tablolu izole .docx dosyası üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        '</Types>'
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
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
        if pages_meta > 0:
            app_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                f'<Pages>{int(pages_meta)}</Pages>'
                '</Properties>'
            )
            zf.writestr("docProps/app.xml", app_xml)
        zf.writestr("word/document.xml", doc_xml)


class TestDocxNestedTables(unittest.TestCase):
    """Tablo içinde tablo yapılarının görünürlük, sayfalama ve etkileşim testleri."""

    def test_nested_multicolumn_table_inside_single_column_box_rendered_and_searchable(self):
        """Tek sütunlu kutu içindeki 3 sütunlu iç tablonun çizildiğini, arandığını ve yan panelde listelendiğini doğrular."""
        inner_tbl = (
            '<w:tbl>'
            '<w:tr>'
            '<w:tc><w:p><w:r><w:t>Özellik</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Açıklama ve Fayda</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Öncelik</w:t></w:r></w:p></w:tc>'
            '</w:tr>'
            '<w:tr>'
            '<w:tc><w:p><w:r><w:t>A4 Sayfa Genişliği</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Okuma konforu sağlar.</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Yüksek</w:t></w:r></w:p></w:tc>'
            '</w:tr>'
            '</w:tbl>'
        )
        body_xml = (
            '<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="E0F2FE"/></w:tcPr>'
            '<w:p><w:r><w:t>2. Kullanım Kolaylığı Önerileri</w:t></w:r></w:p>'
            f'{inner_tbl}'
            '<w:p><w:r><w:t>Kutu sonu devam notu.</w:t></w:r></w:p>'
            '</w:tc></w:tr></w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "nested_box.docx")
                _write_nested_docx(docx_path, body_xml, pages_meta=1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "nested_box.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("2. Kullanım Kolaylığı Önerileri", rendered)
                self.assertIn("A4 Sayfa Genişliği", rendered)
                self.assertIn("Okuma konforu sağlar.", rendered)
                self.assertIn("Kutu sonu devam notu.", rendered)
                self.assertLess(rendered.index("2. Kullanım Kolaylığı Önerileri"), rendered.index("A4 Sayfa Genişliği"))
                self.assertLess(rendered.index("A4 Sayfa Genişliği"), rendered.index("Kutu sonu devam notu."))
                self.assertIn("A4 Sayfa Genişliği", dlg.full_text)

                pos = dlg.doc_text.search("A4 Sayfa Genişliği", "1.0", "end", elide=True)
                self.assertTrue(bool(pos))
                resolved_tbl = dlg.get_table_at_text_index(pos)
                self.assertIsNotNone(resolved_tbl)
                self.assertEqual(resolved_tbl.table_index, 2)

                self.assertEqual(len(dlg.tables_tree.get_children("")), 2)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_nested_table_pagination_height_and_mid_table_page_break(self):
        """İç tablo satırlarının sayfa yüksekliği hesabına katıldığını ve iç tablo içi sayfa kırılımının korunduğunu doğrular."""
        long_rows = "".join(
            f'<w:tr><w:tc><w:p><w:r><w:t>Özellik {i + 1}</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:r><w:t>İç tablo uzun açıklama satırı {i + 1}: sayfalama motorunun yüksekliği doğru ölçmesi için içerik.</w:t></w:r></w:p></w:tc>'
            f'<w:tc><w:p><w:r><w:t>Orta</w:t></w:r></w:p></w:tc></w:tr>'
            for i in range(45)
        )
        body_long = (
            '<w:tbl><w:tr><w:tc>'
            '<w:p><w:r><w:t>Dış kutu başlığı</w:t></w:r></w:p>'
            f'<w:tbl>{long_rows}</w:tbl>'
            '</w:tc></w:tr></w:tbl>'
        )

        exact_inner = (
            '<w:tbl>'
            '<w:tr><w:tc><w:p><w:r><w:t>Satır 1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Değer 1</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:lastRenderedPageBreak/><w:t>Satır 2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Değer 2</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        body_exact = f'<w:tbl><w:tr><w:tc>{exact_inner}</w:tc></w:tr></w:tbl>'

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                p_long = os.path.join(tmp, "nested_long.docx")
                _write_nested_docx(p_long, body_long, pages_meta=1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg_long = DocxViewerDialog(root, p_long, {"name": "nested_long.docx"})
                root.update()

                rendered_long = dlg_long.doc_text.get("1.0", "end")
                self.assertIn("~Sayfa 2 /", rendered_long)
                lines = rendered_long.splitlines()
                seps = [idx for idx, ln in enumerate(lines) if "~Sayfa " in ln]
                self.assertGreaterEqual(len(seps), 1)
                for a, b in zip(seps, seps[1:]):
                    self.assertTrue(any(ln.strip() for ln in lines[a + 1 : b]))
                dlg_long.destroy()
                root.update()

                p_exact = os.path.join(tmp, "nested_exact.docx")
                _write_nested_docx(p_exact, body_exact, pages_meta=2)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg_exact = DocxViewerDialog(root, p_exact, {"name": "nested_exact.docx"})
                root.update()
                self.assertIn("Sayfa 2", dlg_exact.doc_text.get("1.0", "end"))
                dlg_exact.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_nested_table_inside_multicolumn_cell_not_dropped(self):
        """Çok sütunlu bir tablo hücresinin içindeki alt tablonun metninin kaybolmadığını doğrular."""
        sub_tbl = (
            '<w:tbl>'
            '<w:tr><w:tc><w:p><w:r><w:t>Alt A</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Alt B</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
        )
        body_xml = (
            '<w:tbl><w:tr>'
            '<w:tc><w:p><w:r><w:t>Ana Hücre</w:t></w:r></w:p></w:tc>'
            f'<w:tc>{sub_tbl}</w:tc>'
            '</w:tr></w:tbl>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "nested_multi.docx")
                _write_nested_docx(docx_path, body_xml, pages_meta=1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "nested_multi.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("Ana Hücre", rendered)
                self.assertIn("Alt A", rendered)
                self.assertIn("Alt B", rendered)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
