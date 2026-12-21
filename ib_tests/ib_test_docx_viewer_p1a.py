"""Word (.docx) Okuyucu Paket-1A (ZIP medya önbelleği, zoom debounce, konum koruma ve tıklanabilir köprüler) izole testleri."""

import os
import tempfile
import types
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_docx_diff import _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.viewers import ib_docx_rich_renderer as rich_rend_mod
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog
from ib_ui.viewers.ib_docx_viewer_helpers import is_safe_hyperlink_url, open_safe_hyperlink


def _build_p1a_docx(out_path: str, para_count: int = 4, with_media: bool = False) -> None:
    """Paragraf ve çok sütunlu tablo içinde köprüler, isteğe bağlı medya ve çok sayıda paragraf içeren .docx üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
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
        '<Relationship Id="rIdImg1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>'
        '<Relationship Id="rIdLnkSafe" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com/rapor" TargetMode="External"/>'
        '<Relationship Id="rIdLnkMail" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="mailto:destek@example.com" TargetMode="External"/>'
        '<Relationship Id="rIdLnkBad" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="javascript:alert(1)" TargetMode="External"/>'
        '</Relationships>'
    )
    body_parts = [
        '<w:p><w:r><w:t xml:space="preserve">Bağlantı testi: </w:t></w:r>'
        '<w:hyperlink r:id="rIdLnkSafe"><w:r><w:t>Güvenli Rapor</w:t></w:r></w:hyperlink>'
        '<w:r><w:t xml:space="preserve"> ve </w:t></w:r>'
        '<w:hyperlink r:id="rIdLnkBad"><w:r><w:t>Zararlı Link</w:t></w:r></w:hyperlink></w:p>',
        '<w:tbl><w:tr>'
        '<w:tc><w:p><w:hyperlink r:id="rIdLnkMail"><w:r><w:t>Eposta Destek</w:t></w:r></w:hyperlink></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>Durum</w:t></w:r></w:p></w:tc>'
        '</w:tr></w:tbl>',
    ]
    if with_media:
        body_parts.append(
            '<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="457200"/>'
            '<a:graphic><a:graphicData><a:blip r:embed="rIdImg1"/></a:graphicData></a:graphic>'
            '</wp:inline></w:drawing></w:r></w:p>'
        )
    for idx in range(para_count):
        body_parts.append(f"<w:p><w:r><w:t>Uzun belge satır numarası {idx + 1} örnek metin.</w:t></w:r></w:p>")

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f'<w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        if with_media:
            zf.writestr("word/media/image1.png", _make_png_bytes((20, 120, 220)))


class TestDocxViewerPaket1A(unittest.TestCase):
    """Paket-1A ZIP medya önbelleği, zoom debounce, konum koruma ve köprü testleri."""

    def test_media_bytes_cache_avoids_reopening_zip_on_zoom(self):
        """Yakınlaştırma ve yazı boyutu değişimlerinde gömülü görsellerin ZIP arşivinden tekrar okunmadığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "medya_cache.docx")
                _build_p1a_docx(docx_path, para_count=4, with_media=True)
                orig_read = rich_rend_mod.read_docx_media_bytes
                with (
                    mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"),
                    mock.patch.object(rich_rend_mod, "read_docx_media_bytes", side_effect=orig_read) as m_read,
                ):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "medya_cache.docx"})
                    root.update()
                    self.assertEqual(
                        m_read.call_count,
                        1,
                        msg=f"doc_error={dlg._doc.error!r}, inline={dlg._doc.inline_media_paths!r}, photos={len(dlg._photo_refs)}",
                    )

                    dlg._apply_zoom(150)
                    dlg._apply_zoom(200)
                    dlg._on_font_size_changed("14")
                    root.update()
                    self.assertEqual(m_read.call_count, 1)

                    dlg._rich_renderer.clear_media_cache()
                    dlg._apply_zoom(100)
                    root.update()
                    self.assertEqual(m_read.call_count, 2)
                    dlg.destroy()
                    root.update()
        finally:
            destroy_tk_root(root)

    def test_ctrl_mousewheel_zoom_debounces_renders_and_updates_label_immediately(self):
        """Hızlı Ctrl+Fare tekerleği olaylarının etiketi anında güncelleyip çizimi tek seferde gecikmeli çalıştırdığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "zoom_debounce.docx")
                _build_p1a_docx(docx_path, para_count=5, with_media=False)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "zoom_debounce.docx"})
                root.update()

                with mock.patch.object(dlg._rich_renderer, "render", wraps=dlg._rich_renderer.render) as m_render:
                    for _ in range(4):
                        res = dlg._on_ctrl_mousewheel(types.SimpleNamespace(delta=120))
                        self.assertEqual(res, "break")

                    self.assertEqual(dlg._zoom_percent, 140)
                    self.assertEqual(dlg.zoom_reset_btn.cget("text"), "%140")
                    self.assertEqual(m_render.call_count, 0)

                    done = wait_until(
                        lambda: m_render.call_count == 1,
                        timeout_sec=1.5,
                        on_tick=root.update,
                    )
                    self.assertTrue(done)
                    self.assertEqual(m_render.call_count, 1)
                    self.assertAlmostEqual(m_render.call_args.kwargs.get("zoom_scale", 0.0), 1.4, places=2)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_async_zoom_restores_scroll_position_after_chunked_render(self):
        """Parçalı asenkron çizim kullanan uzun belgede yakınlaştırma sonrası kaydırma konumunun korunduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "uzun_konum.docx")
                _build_p1a_docx(docx_path, para_count=180, with_media=False)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "uzun_konum.docx"})
                dlg.geometry("960x520")
                initial_done = wait_until(
                    lambda: "180" in dlg.doc_text.get("1.0", "end"),
                    timeout_sec=3.0,
                    on_tick=root.update,
                )
                self.assertTrue(initial_done)
                root.update_idletasks()
                dlg.doc_text.yview_moveto(0.45)
                root.update_idletasks()
                before_y = float(dlg.doc_text.yview()[0])
                self.assertGreater(before_y, 0.25)

                dlg._apply_zoom(130)
                zoom_done = wait_until(
                    lambda: "%130" in str(dlg.status_lbl.cget("text") or "") and "Kağıt görünümü" in str(dlg.status_lbl.cget("text") or ""),
                    timeout_sec=3.0,
                    on_tick=root.update,
                )
                self.assertTrue(zoom_done)
                root.update_idletasks()
                after_y = float(dlg.doc_text.yview()[0])
                self.assertGreater(after_y, 0.25)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_hyperlinks_safe_validation_hover_click_table_and_context_menu(self):
        """Köprü URL doğrulaması, paragraf/tablo içi bağlantı çözümleme, hover, tıklama ve sağ tık menüsünü doğrular."""
        self.assertTrue(is_safe_hyperlink_url("https://example.com/a?x=1"))
        self.assertTrue(is_safe_hyperlink_url("http://localhost:8000"))
        self.assertTrue(is_safe_hyperlink_url("mailto:destek@example.com"))
        self.assertFalse(is_safe_hyperlink_url("javascript:alert(1)"))
        self.assertFalse(is_safe_hyperlink_url("file:///C:/Windows/System32/cmd.exe"))
        self.assertFalse(is_safe_hyperlink_url(""))

        with (
            mock.patch("ib_ui.viewers.ib_docx_viewer_helpers.webbrowser.open", return_value=True) as m_open,
            mock.patch("ib_ui.viewers.ib_docx_viewer_helpers.messagebox.showwarning") as m_warn,
        ):
            self.assertFalse(open_safe_hyperlink("javascript:alert(1)", parent=object()))
            m_open.assert_not_called()
            m_warn.assert_called_once()
            self.assertTrue(open_safe_hyperlink("https://example.com/ok"))
            m_open.assert_called_once_with("https://example.com/ok")

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "kopruler.docx")
                _build_p1a_docx(docx_path, para_count=2, with_media=False)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "kopruler.docx"})
                root.update()

                safe_idx = dlg.doc_text.search("Güvenli Rapor", "1.0", "end")
                mail_idx = dlg.doc_text.search("Eposta Destek", "1.0", "end", elide=True)
                bad_idx = dlg.doc_text.search("Zararlı Link", "1.0", "end")
                self.assertTrue(mail_idx)
                self.assertEqual(dlg._rich_renderer.get_hyperlink_at_index(safe_idx), "https://example.com/rapor")
                self.assertEqual(dlg._rich_renderer.get_hyperlink_at_index(mail_idx), "mailto:destek@example.com")
                self.assertEqual(dlg._rich_renderer.get_hyperlink_at_index(bad_idx), "javascript:alert(1)")

                dlg._on_hyperlink_hover("https://example.com/rapor")
                self.assertIn("https://example.com/rapor", str(dlg.status_lbl.cget("text")))
                dlg._on_hyperlink_hover("")
                self.assertEqual(str(dlg.status_lbl.cget("text")), dlg._base_status_text)

                with (
                    mock.patch("ib_ui.viewers.ib_docx_viewer_helpers.webbrowser.open", return_value=True) as m_open,
                    mock.patch("ib_ui.viewers.ib_docx_viewer_helpers.messagebox.showwarning") as m_warn,
                ):
                    self.assertTrue(dlg._rich_renderer._trigger_link_click("https://example.com/rapor"))
                    m_open.assert_called_once_with("https://example.com/rapor")
                    self.assertFalse(dlg._rich_renderer._trigger_link_click("javascript:alert(1)"))
                    self.assertEqual(m_open.call_count, 1)
                    m_warn.assert_called_once()

                dlg._copy_hyperlink_url("mailto:destek@example.com")
                self.assertEqual(dlg.clipboard_get(), "mailto:destek@example.com")

                with (
                    mock.patch.object(dlg.doc_text, "index", return_value=safe_idx),
                    mock.patch.object(dlg, "_popup_context_menu"),
                ):
                    dlg._on_doc_context_menu(types.SimpleNamespace(x=10, y=10, x_root=100, y_root=100))
                menu_labels = []
                end_i = dlg.context_menu.index("end")
                for i in range((end_i or 0) + 1):
                    try:
                        menu_labels.append(str(dlg.context_menu.entrycget(i, "label")))
                    except Exception:
                        pass
                self.assertIn("Bağlantıyı Aç", menu_labels)
                self.assertIn("Bağlantı Adresini Kopyala", menu_labels)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
