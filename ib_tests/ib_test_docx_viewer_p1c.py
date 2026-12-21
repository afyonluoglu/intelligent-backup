"""Word (.docx) Okuyucu Paket-1C (zengin meta şerit, canlı durum çubuğu, dış değişiklik yenileme ve F1 yardımı) testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_ux_mixin import compute_reading_progress_percent, estimate_reading_minutes
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _build_p1c_docx(
    out_path: str,
    title: str = "Strateji Raporu",
    revision: str = "7",
    pages: int = 12,
    words: int = 620,
    paragraphs=None,
) -> None:
    """Meta verili (docProps/core.xml ve app.xml) ve çok başlıklı örnek .docx dosyası üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        '</Types>'
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        '</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '</w:styles>'
    )
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:title>{title}</dc:title>'
        '<dc:creator>Test Yazar</dc:creator>'
        f'<cp:revision>{revision}</cp:revision>'
        '</cp:coreProperties>'
    )
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f'<Pages>{pages}</Pages><Words>{words}</Words>'
        '</Properties>'
    )
    body_items = []
    if paragraphs is None:
        body_items.append('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Giriş Bölümü</w:t></w:r></w:p>')
        for i in range(45):
            body_items.append(f'<w:p><w:r><w:t>Birinci bölüm satırı {i + 1} örnek metin içeriği.</w:t></w:r></w:p>')
        body_items.append('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Finansal Özet</w:t></w:r></w:p>')
        for i in range(45):
            body_items.append(f'<w:p><w:r><w:t>İkinci bölüm satırı {i + 1} bütçe ve plan verisi.</w:t></w:r></w:p>')
    else:
        for p_txt in paragraphs:
            body_items.append(f'<w:p><w:r><w:t>{p_txt}</w:t></w:r></w:p>')

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body_items)}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("docProps/app.xml", app_xml)


class TestDocxViewerPaket1C(unittest.TestCase):
    """Paket-1C meta şerit, canlı okuma bilgisi, dış değişiklik yenileme, tooltip ve F1 yardımı testleri."""

    def test_meta_bar_displays_pages_title_revision_and_reading_time(self):
        """Meta şeridin sayfa sayısı, belge başlığı, revizyon numarası ve tahmini okuma süresini gösterdiğini doğrular."""
        self.assertEqual(estimate_reading_minutes(0), 0)
        self.assertEqual(estimate_reading_minutes(620), 3)
        self.assertEqual(compute_reading_progress_percent(0.0, 0.5), 0)
        self.assertEqual(compute_reading_progress_percent(0.5, 1.0), 100)

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "meta_test.docx")
                _build_p1c_docx(docx_path, title="Strateji Raporu", revision="7", pages=12, words=620)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "meta_test.docx"})
                root.update()

                meta_txt = str(dlg._meta_bar_lbl.cget("text") or "")
                self.assertIn("Strateji Raporu", meta_txt)
                self.assertIn("12 sayfa", meta_txt)
                self.assertIn("~3 dk", meta_txt)
                self.assertIn("Rev. 7", meta_txt)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_live_status_bar_updates_reading_percent_breadcrumb_and_selection_stats(self):
        """Alt durum çubuğunun canlı okuma yüzdesi, aktif başlık yolu ve seçili metin istatistiklerini güncellediğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "canli_durum.docx")
                _build_p1c_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "canli_durum.docx"})
                dlg.geometry("960x480")
                root.update()

                dlg.doc_text.yview_moveto(0.65)
                root.update()
                dlg._refresh_live_reading_info()
                live_txt = str(dlg._live_info_lbl.cget("text") or "")
                self.assertIn("📖 %", live_txt)
                self.assertGreater(dlg._reading_pct, 0)
                self.assertIn("📍", live_txt)

                dlg.doc_text.tag_add("sel", "2.0", "2.18")
                dlg._on_doc_selection_changed()
                sel_live = str(dlg._live_info_lbl.cget("text") or "")
                self.assertIn("✂️ Seçim:", sel_live)
                self.assertIn("kelime", sel_live)
                self.assertIn("karakter", sel_live)

                dlg.doc_text.tag_remove("sel", "1.0", "end")
                dlg._on_doc_selection_changed()
                cleared_live = str(dlg._live_info_lbl.cget("text") or "")
                self.assertNotIn("✂️ Seçim:", cleared_live)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_external_file_change_detection_banner_and_reload_preserves_scroll(self):
        """Diskte değişen Word dosyası için uyarı şeridinin açıldığını ve F5 yenilemenin güncel içeriği yüklediğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "dis_degisim.docx")
                _build_p1c_docx(docx_path, paragraphs=["İlk sürüm metni burada."])
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "dis_degisim.docx"})
                root.update()

                self.assertFalse(dlg._external_banner_visible)
                self.assertIn("İlk sürüm", dlg.doc_text.get("1.0", "end"))

                _build_p1c_docx(docx_path, revision="9", paragraphs=["Güncellenmiş yeni içerik eklendi."])
                st = os.stat(docx_path)
                os.utime(docx_path, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))

                changed = dlg.check_external_file_change()
                self.assertTrue(changed)
                self.assertTrue(dlg._external_banner_visible)

                with mock.patch.object(dlg._rich_renderer, "clear_media_cache", wraps=dlg._rich_renderer.clear_media_cache) as m_clr:
                    res = dlg.reload_document_from_disk()
                root.update()
                self.assertEqual(res, "break")
                self.assertEqual(m_clr.call_count, 1)
                self.assertFalse(dlg._external_banner_visible)
                self.assertIn("Güncellenmiş yeni içerik", dlg.doc_text.get("1.0", "end"))
                self.assertIn("Rev. 9", str(dlg._meta_bar_lbl.cget("text") or ""))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_toolbar_tooltips_and_f1_shortcuts_dialog(self):
        """Araç çubuğu yenileme/yardım düğmelerinin bulunduğunu ve F1 kısayol penceresinin tekil açılıp kapandığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "yardim_test.docx")
                _build_p1c_docx(docx_path, paragraphs=["Kısayol yardımı testi."])
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "yardim_test.docx"})
                root.update()

                for attr in ("toc_btn", "reload_btn", "help_btn", "font_combo", "copy_btn", "folder_btn", "word_open_btn", "close_btn"):
                    self.assertIsNotNone(getattr(dlg, attr, None))

                res = dlg.show_docx_shortcuts_info()
                self.assertEqual(res, "break")
                win1 = dlg._shortcuts_win
                self.assertIsNotNone(win1)
                self.assertTrue(bool(win1.winfo_exists()))

                dlg.show_docx_shortcuts_info()
                self.assertIs(dlg._shortcuts_win, win1)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
