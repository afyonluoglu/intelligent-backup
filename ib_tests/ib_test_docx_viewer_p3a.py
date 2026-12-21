"""Word (.docx) Okuyucu Paket-3A (görsel Lightbox, CF_DIB pano kopyalama, kaydetme ve toplu medya çıkarma) testleri."""

import io
import os
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock
import zipfile
from PIL import Image

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_media_mixin import (
    copy_image_bytes_to_clipboard,
    extract_all_docx_media_to_dir,
    pil_image_to_cf_dib_bytes,
    save_image_bytes_to_path,
)
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _make_sample_png_bytes(width: int = 24, height: int = 16, rgba: bool = False) -> bytes:
    """Testler için bellekte örnek PNG görsel baytları üretir."""
    mode = "RGBA" if rgba else "RGB"
    clr = (30, 120, 220, 180) if rgba else (30, 120, 220)
    im = Image.new(mode, (width, height), clr)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _build_p3a_docx(out_path: str) -> None:
    """Satır içi PNG ve ek medya görselleri içeren örnek .docx oluşturur."""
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
        '<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/sample.png"/>'
        '</Relationships>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>'
        '<w:p><w:r><w:t>Görsel üstü düz metin satırı.</w:t></w:r></w:p>'
        '<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        '<wp:extent cx="457200" cy="304800"/>'
        '<a:blip xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rId9"/>'
        '</wp:inline></w:drawing></w:r></w:p>'
        '</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/media/sample.png", _make_sample_png_bytes(48, 32))
        zf.writestr("word/media/extra.png", _make_sample_png_bytes(18, 12))


class TestDocxViewerPaket3A(unittest.TestCase):
    """Paket-3A Lightbox, CF_DIB pano kopyalama, kaydetme ve toplu medya çıkarma testleri."""

    def test_cf_dib_conversion_and_mocked_clipboard_copy(self):
        """RGBA görselin CF_DIB başlığına dönüştürüldüğünü ve win32clipboard çağrılarını doğrular."""
        raw_png = _make_sample_png_bytes(20, 12, rgba=True)
        with Image.open(io.BytesIO(raw_png)) as im:
            dib = pil_image_to_cf_dib_bytes(im)
        self.assertGreater(len(dib), 40)
        self.assertNotEqual(dib[:2], b"BM")
        self.assertEqual(struct.unpack("<I", dib[:4])[0], 40)

        calls = []
        fake_w32 = types.SimpleNamespace(
            CF_DIB=8,
            OpenClipboard=lambda: calls.append("open"),
            EmptyClipboard=lambda: calls.append("empty"),
            SetClipboardData=lambda fmt, data: calls.append(("set", fmt, len(data))),
            CloseClipboard=lambda: calls.append("close"),
        )
        with mock.patch.dict(sys.modules, {"win32clipboard": fake_w32}):
            ok = copy_image_bytes_to_clipboard(raw_png)
        self.assertTrue(ok)
        self.assertEqual(calls[0], "open")
        self.assertEqual(calls[1], "empty")
        self.assertEqual(calls[2][0], "set")
        self.assertEqual(calls[2][1], 8)
        self.assertGreater(calls[2][2], 40)
        self.assertEqual(calls[-1], "close")

    def test_extract_all_docx_media_to_dir_and_save_single_image(self):
        """Tekil görsel kaydetmeyi (PNG→JPG dönüşümü dahil) ve toplu medya çıkarmayı doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "medya.docx")
            _build_p3a_docx(docx_path)
            raw_png = _make_sample_png_bytes(30, 20)

            out_png = os.path.join(tmp, "tek.png")
            out_jpg = os.path.join(tmp, "tek.jpg")
            self.assertTrue(save_image_bytes_to_path(raw_png, out_png))
            self.assertTrue(save_image_bytes_to_path(raw_png, out_jpg))
            self.assertTrue(os.path.isfile(out_png))
            self.assertTrue(os.path.isfile(out_jpg))
            with Image.open(out_jpg) as saved_im:
                self.assertEqual(saved_im.format, "JPEG")

            out_dir = os.path.join(tmp, "disa_aktar")
            cnt1, paths1 = extract_all_docx_media_to_dir(docx_path, out_dir)
            self.assertEqual(cnt1, 2)
            self.assertTrue(all(os.path.isfile(p) for p in paths1))

            cnt2, paths2 = extract_all_docx_media_to_dir(docx_path, out_dir)
            self.assertEqual(cnt2, 2)
            self.assertTrue(any(p.endswith("_1.png") for p in paths2))

    def test_get_media_path_at_text_index_and_double_click_lightbox(self):
        """Görsel konum tespitini ve çift tıkla Lightbox açılmasını (düz metinde açılmadığını) doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "cift_tik.docx")
                _build_p3a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "cift_tik.docx"})
                root.update()

                dumps = dlg.doc_text.dump("1.0", "end", image=True)
                self.assertGreaterEqual(len(dumps), 1)
                img_pos = str(dumps[0][2])
                self.assertEqual(dlg.get_media_path_at_text_index(img_pos), "word/media/sample.png")
                self.assertEqual(dlg.get_media_path_at_text_index("1.0"), "")

                with mock.patch.object(dlg.doc_text, "index", return_value="1.0"):
                    self.assertIsNone(dlg._on_doc_double_click(mock.Mock(x=5, y=5)))
                self.assertIsNone(dlg._lightbox_win)

                with mock.patch.object(dlg.doc_text, "index", return_value=img_pos):
                    res = dlg._on_doc_double_click(mock.Mock(x=10, y=10))
                root.update()
                self.assertEqual(res, "break")
                self.assertIsNotNone(dlg._lightbox_win)
                self.assertTrue(bool(dlg._lightbox_win.winfo_exists()))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_lightbox_zoom_bounds_rotation_and_info_label(self):
        """Lightbox penceresinin %25-%400 yakınlaştırma, 90° döndürme ve bilgi şeridini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "lightbox.docx")
                _build_p3a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "lightbox.docx"})
                root.update()

                lb = dlg.open_image_lightbox("word/media/sample.png")
                root.update()
                self.assertIsNotNone(lb)

                lb.set_zoom(10)
                self.assertEqual(lb._zoom_pct, 25)
                lb.set_zoom(999)
                self.assertEqual(lb._zoom_pct, 400)
                lb.reset_zoom()
                self.assertEqual(lb._zoom_pct, 100)

                lb.rotate_cw()
                self.assertEqual(lb._rotation_deg, 90)
                lb.rotate_cw()
                self.assertEqual(lb._rotation_deg, 180)
                lb.rotate_ccw()
                self.assertEqual(lb._rotation_deg, 90)

                info_txt = str(lb._info_lbl.cget("text") or "")
                self.assertIn("sample.png", info_txt)
                self.assertIn("48×32 px", info_txt)
                self.assertIn("90°", info_txt)
                self.assertIn("%100", info_txt)

                dlg.destroy()
                root.update()
                self.assertFalse(bool(lb.winfo_exists()))
        finally:
            destroy_tk_root(root)

    def test_sidebar_media_tab_double_click_and_bulk_extract(self):
        """Sol Görseller sekmesinden çift tıkla Lightbox açılmasını ve toplu medya çıkarmayı doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "kenar_medya.docx")
                _build_p3a_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "kenar_medya.docx"})
                root.update()

                m_children = dlg.media_tree.get_children()
                self.assertEqual(len(m_children), 2)
                dlg.media_tree.selection_set(m_children[0])
                res = dlg._on_media_sidebar_double_click()
                root.update()
                self.assertEqual(res, "break")
                self.assertIsNotNone(dlg._lightbox_win)

                out_dir = os.path.join(tmp, "toplu_gorseller")
                cnt = dlg.extract_all_embedded_media(dest_dir=out_dir)
                self.assertEqual(cnt, 2)
                self.assertTrue(os.path.isfile(os.path.join(out_dir, "sample.png")))
                self.assertTrue(os.path.isfile(os.path.join(out_dir, "extra.png")))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
