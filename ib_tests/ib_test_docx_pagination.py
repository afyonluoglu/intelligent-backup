"""Word (.docx) Okuyucu sayfalama motoru (tablo içi bölme, A4 tahmini, hibrit kırılım ve sectPr) regresyon testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _write_paginated_docx(out_path: str, body_xml: str, pages_meta: int = 0) -> None:
    """Testler için isteğe bağlı docProps/app.xml <Pages> değeriyle izole .docx dosyası üretir."""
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


class TestDocxPagination(unittest.TestCase):
    """Word Okuyucu sayfa tahmini ve sayfa geçiş ayırıcılarının regresyon testleri."""

    def test_no_consecutive_estimated_page_breaks_after_tall_table(self):
        """Çok paragraflı 1 sütunlu kutu tablosu sonrası arka arkaya boş sayfa ayırıcılarının yığılmadığını doğrular."""
        cell_paras = "".join(
            f'<w:p><w:r><w:t>Kutu içi uzun madde {i + 1}: bu satır tablo hücresi içinde yer alır ve A4 yüksekliğini doldurur.</w:t></w:r></w:p>'
            for i in range(45)
        )
        body_xml = (
            f'<w:tbl><w:tr><w:tc>{cell_paras}</w:tc></w:tr></w:tbl>'
            '<w:p/><w:p/><w:p/><w:p/>'
            '<w:p><w:r><w:t>Tablo sonrası ana başlık metni.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Sonuç paragrafı burada devam eder.</w:t></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tall_box.docx")
                _write_paginated_docx(docx_path, body_xml, pages_meta=5)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tall_box.docx"})
                root.update()

                lines = dlg.doc_text.get("1.0", "end").splitlines()
                sep_indices = [idx for idx, ln in enumerate(lines) if "~Sayfa " in ln or "Sayfa " in ln and "──" in ln]
                self.assertGreaterEqual(len(sep_indices), 2)
                for a, b in zip(sep_indices, sep_indices[1:]):
                    between = [ln.strip() for ln in lines[a + 1 : b] if ln.strip()]
                    self.assertTrue(bool(between), f"Ardışık iki sayfa ayıracı arasında içerik yok: {lines[a]} -> {lines[b]}")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_long_doc_with_missing_or_one_meta_pages_still_estimates_a4_pages(self):
        """app.xml <Pages>1</Pages> içeren uzun belgede ve diskten yenilemede A4 tahmininin çalıştığını doğrular."""
        paras = "".join(
            f'<w:p><w:r><w:t>Uzun belge paragrafı {i + 1}: A4 sayfa yüksekliği hesabını tetiklemek için yeterli uzunlukta örnek cümle içeriği.</w:t></w:r></w:p>'
            for i in range(85)
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "long_one_meta.docx")
                _write_paginated_docx(docx_path, paras, pages_meta=1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "long_one_meta.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("~Sayfa 2 /", rendered)
                self.assertGreaterEqual(len(dlg._rich_renderer.page_marks), 3)

                dlg.reload_document_from_disk()
                root.update()
                reloaded = dlg.doc_text.get("1.0", "end")
                self.assertIn("~Sayfa 2 /", reloaded)
                self.assertGreaterEqual(len(dlg._rich_renderer.page_marks), 3)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_hybrid_mode_single_late_break_in_long_doc_not_labeled_page_2(self):
        """Uzun belgenin sonuna yakın tek bir açık kırılımın Sayfa 2 diye etiketlenmediğini doğrular."""
        parts = [
            f'<w:p><w:r><w:t>Uzun rapor paragrafı {i + 1}: hibrit sayfalama sırasında ara sayfaların tahmin edilmesi için içerik.</w:t></w:r></w:p>'
            for i in range(70)
        ]
        parts.append('<w:p><w:r><w:br w:type="page"/><w:t>Geç gelen açık sayfa başlangıcı.</w:t></w:r></w:p>')
        for i in range(5):
            parts.append(f'<w:p><w:r><w:t>Son sayfa içeriği {i + 1}.</w:t></w:r></w:p>')
        body_xml = "".join(parts)

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "hybrid_late.docx")
                _write_paginated_docx(docx_path, body_xml, pages_meta=4)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "hybrid_late.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("~Sayfa 2 /", rendered)
                self.assertGreaterEqual(len(dlg._rich_renderer.page_marks), 3)
                late_pos = dlg.doc_text.search("Geç gelen açık sayfa başlangıcı.", "1.0", "end")
                self.assertTrue(bool(late_pos))
                before_late = dlg.doc_text.get("1.0", late_pos)
                self.assertIn("~Sayfa 2 /", before_late)
                self.assertNotIn("──  Sayfa 2  ──", rendered)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_exact_breaks_inside_tables_and_section_breaks_preserved(self):
        """Tek/çok sütunlu tablo içindeki lastRenderedPageBreak ve paragraf sectPr kırılımlarının korunduğunu doğrular."""
        body_xml = (
            '<w:p><w:r><w:t>İlk sayfa giriş paragrafı.</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc>'
            '<w:p><w:r><w:t>Tek sütun kutu 1. sayfa.</w:t></w:r></w:p>'
            '<w:p><w:r><w:lastRenderedPageBreak/><w:t>Tek sütun kutu 2. sayfa.</w:t></w:r></w:p>'
            '</w:tc></w:tr></w:tbl>'
            '<w:tbl>'
            '<w:tr><w:tc><w:p><w:r><w:t>Sol 1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Sağ 1</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:lastRenderedPageBreak/><w:t>Sol 2</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Sağ 2</w:t></w:r></w:p></w:tc></w:tr>'
            '</w:tbl>'
            '<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/></w:sectPr></w:pPr><w:r><w:t>Bölüm sonu öncesi paragraf.</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Yeni bölüm başlangıcı.</w:t></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "exact_tbl_sect.docx")
                _write_paginated_docx(docx_path, body_xml, pages_meta=4)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "exact_tbl_sect.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("Sayfa 2", rendered)
                self.assertIn("Sayfa 3", rendered)
                self.assertIn("Sayfa 4", rendered)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_short_single_page_doc_emits_no_spurious_breaks(self):
        """Gerçek tek sayfalık kısa belgede hiç sayfa ayıracı üretilmediğini doğrular."""
        paras = "".join(f'<w:p><w:r><w:t>Kısa paragraf {i + 1}.</w:t></w:r></w:p>' for i in range(5))
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "short_one.docx")
                _write_paginated_docx(docx_path, paras, pages_meta=1)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "short_one.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertNotIn("Sayfa 2", rendered)
                self.assertNotIn("~Sayfa ", rendered)
                self.assertEqual(sorted(dlg._rich_renderer.page_marks.keys()), [1])

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_gap_fill_inserts_estimated_break_on_empty_para_when_word_omits_last_rendered_break(self):
        """Word'ün boş paragrafa lastRenderedPageBreak yazmadığı aralıkta araya tahmini kırılım eklenip paragraf ortası XML kırılımlarının korunduğunu doğrular."""
        page2_top = "".join(
            f'<w:p><w:r><w:t>Tablo içi sayfa 2 satır {i + 1}: A4 sayfa yüksekliğini doldurmak için uzun örnek metin içeriği.</w:t></w:r></w:p>'
            for i in range(44)
        )
        page3_top = "".join(
            f'<w:p><w:r><w:t>Tablo içi sayfa 3 satır {i + 1}: ikinci yarının devamı için örnek metin içeriği.</w:t></w:r></w:p>'
            for i in range(42)
        )
        body_xml = (
            '<w:p><w:r><w:t>Birinci sayfa giriş paragrafı.</w:t></w:r></w:p>'
            '<w:p><w:r><w:lastRenderedPageBreak/><w:t>İkinci sayfa başlangıcı.</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc>'
            f'{page2_top}'
            '<w:p/>'
            '<w:p><w:r><w:t>09.12.2026 12:19:20</w:t></w:r></w:p>'
            f'{page3_top}'
            '</w:tc></w:tr></w:tbl>'
            '<w:p><w:r><w:t xml:space="preserve">Microsoft Word\'de </w:t></w:r><w:r><w:lastRenderedPageBreak/><w:t>karşılaştırma gibi özelliklerin tamamı.</w:t></w:r></w:p>'
        )
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "gap_fill_empty_para.docx")
                _write_paginated_docx(docx_path, body_xml, pages_meta=4)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "gap_fill_empty_para.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("──  Sayfa 2  ──", rendered)
                self.assertIn("~Sayfa 3 / 4 (Tahmini)", rendered)
                self.assertIn("──  Sayfa 4  ──", rendered)

                target_pos = dlg.doc_text.search("09.12.2026 12:19:20", "1.0", "end")
                self.assertTrue(bool(target_pos))
                self.assertIn("~Sayfa 3 / 4 (Tahmini)", dlg.doc_text.get("1.0", target_pos))

                mid_pos = dlg.doc_text.search("karşılaştırma gibi özelliklerin tamamı.", "1.0", "end")
                self.assertTrue(bool(mid_pos))
                before_mid = dlg.doc_text.get("1.0", mid_pos)
                self.assertIn("Microsoft Word'de", before_mid)
                self.assertIn("──  Sayfa 4  ──", before_mid)
                self.assertGreater(before_mid.index("──  Sayfa 4  ──"), before_mid.index("Microsoft Word'de"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
