"""Word (.docx) Hızlı Ön İzleme ve Salt-Okunur Dahili Word Okuyucu için izole regresyon test paketi."""

import os
import tempfile
import types
import unittest
from unittest import mock

from ib_core.ib_docx_parser import OLE2_MAGIC
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_docx_diff import _create_test_docx, _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.search.ib_src_feed_bridge import open_local_item_in_builtin_editor
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


class TestDocxViewerAndPreview(unittest.TestCase):
    """DocxViewerDialog, PreviewPane (.docx) ve Gelişmiş Arama okuyucu köprüsü testleri."""

    def test_docx_viewer_renders_toc_tables_images_and_search(self):
        """Word okuyucunun başlık TOC ağacını, tabloları, görselleri, aramayı ve font değişimini çalıştırdığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sunum_rapor.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Genel Bakış"), (2, "Bütçe Detayı")],
                    paragraphs=["İlk bölümde proje hedefleri anlatılıyor.", "İkinci bölümde bütçe onaylandı."],
                    tables=[[["Kalem", "Tutar"], ["Yazılım", "5000 TL"]]],
                    comments=[("Ali", "Rakamlar doğrulandı")],
                    media_files={"image1.png": _make_png_bytes((40, 140, 220))},
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sunum_rapor.docx"})
                root.update()

                toc_ids = dlg.toc_tree.get_children()
                self.assertGreaterEqual(len(toc_ids), 1)
                total_sidebar_items = (
                    len(dlg._toc_marks)
                    + len(dlg.tables_tree.get_children())
                    + len(dlg.media_tree.get_children())
                    + len(dlg.notes_tree.get_children())
                )
                self.assertGreaterEqual(total_sidebar_items, 4)
                content_txt = dlg.doc_text.get("1.0", "end")
                self.assertIn("Genel Bakış", content_txt)
                self.assertIn("Yazılım", content_txt)
                self.assertIn("Rakamlar doğrulandı", content_txt)
                self.assertGreaterEqual(len(dlg._photo_refs), 1)

                dlg.toc_tree.selection_set(toc_ids[0])
                dlg._on_toc_selected()

                dlg.search_var.set("bütçe")
                dlg.perform_search()
                self.assertGreaterEqual(len(dlg._search_matches), 2)
                dlg.find_next()

                dlg._on_font_size_changed("14")
                self.assertEqual(dlg._font_size, 14)

                dlg._toggle_toc_sidebar()
                self.assertFalse(dlg._toc_visible)
                dlg._toggle_toc_sidebar()
                self.assertTrue(dlg._toc_visible)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_docx_viewer_handles_encrypted_file_gracefully(self):
        """Şifreli OLE2 .docx dosyasının okuyucuda çökmeden uyarı metni gösterdiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                enc_path = os.path.join(tmp, "korumali.docx")
                with open(enc_path, "wb") as fh:
                    fh.write(OLE2_MAGIC + b"\x00" * 32)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, enc_path, {"name": "korumali.docx"})
                root.update()

                self.assertIn("şifreli", dlg.doc_text.get("1.0", "end").lower())
                self.assertFalse(dlg._toc_visible)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_preview_pane_renders_docx_with_full_view_button(self):
        """Sağ kenar PreviewPane bileşeninin .docx dosyasını metin, görsel ve Tamamını Göster düğmesiyle çizdiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "onizleme.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Özet Başlık")],
                    paragraphs=["Sağ panel ön izleme metni burada görünür."],
                    tables=[[["Sütun", "Değer"], ["Test", "OK"]]],
                    media_files={"image1.png": _make_png_bytes((20, 180, 90))},
                )

                pane = PreviewPane(root, app=root)
                pane.pack(fill="both", expand=True)
                root.update()

                with mock.patch.object(pane, "winfo_ismapped", return_value=True):
                    pane.preview_file(
                        docx_path,
                        {"name": "onizleme.docx", "type": "Belge", "size": "2 KB", "date": "2026-12-08"},
                    )
                root.update()

                texts_found = []
                buttons_found = []

                def _walk(w):
                    if hasattr(w, "cget"):
                        try:
                            txt_val = str(w.cget("text") or "")
                            if txt_val:
                                buttons_found.append(txt_val)
                        except Exception:
                            pass
                    if hasattr(w, "get"):
                        try:
                            texts_found.append(w.get("1.0", "end"))
                        except Exception:
                            pass
                    for ch in w.winfo_children():
                        _walk(ch)

                _walk(pane.content_frame)
                joined = "\n".join(texts_found)
                self.assertIn("Tamamını Göster", buttons_found)
                self.assertIn("Özet Başlık", joined)
                self.assertIn("Sağ panel ön izleme metni burada görünür.", joined)
                self.assertGreaterEqual(len(pane._docx_photo_refs), 1)
                pane.destroy()
        finally:
            destroy_tk_root(root)

    def test_builtin_editor_bridge_opens_docx_viewer(self):
        """open_local_item_in_builtin_editor köprüsünün .docx dosyasında DocxViewerDialog açtığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "arama_sonuc.docx")
                _create_test_docx(docx_path, paragraphs=["Aranan kelime burada yer alıyor."])

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    opened = open_local_item_in_builtin_editor(
                        root,
                        docx_path,
                        {"name": "arama_sonuc.docx", "full_path": docx_path},
                        read_only=True,
                        search_opts={"query": "kelime", "invert_match": False},
                    )
                self.assertTrue(opened)
                root.update()
        finally:
            destroy_tk_root(root)

    def test_docx_viewer_ctrl_mousewheel_and_keyboard_font_zoom(self):
        """Word okuyucuda Ctrl+Fare tekerleği, düğmeler ve Ctrl+/-/0 ile yakınlaştırma ve yazı boyutu değişimini test eder."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "zoom_test.docx")
                _create_test_docx(docx_path, paragraphs=["Yakınlaştırma testi paragrafı."])

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "zoom_test.docx"})
                root.update()

                self.assertEqual(dlg._font_size, DocxViewerDialog.DEFAULT_FONT_SIZE)
                self.assertEqual(dlg._zoom_percent, DocxViewerDialog.DEFAULT_ZOOM_PERCENT)
                self.assertEqual(dlg.zoom_reset_btn.cget("text"), "%100")

                res_up = dlg._on_ctrl_mousewheel(types.SimpleNamespace(delta=120))
                self.assertEqual(res_up, "break")
                self.assertEqual(dlg._zoom_percent, 110)
                self.assertEqual(dlg.zoom_reset_btn.cget("text"), "%110")

                res_down = dlg._on_ctrl_mousewheel(types.SimpleNamespace(delta=-120))
                self.assertEqual(res_down, "break")
                self.assertEqual(dlg._zoom_percent, 100)
                self.assertEqual(dlg.zoom_reset_btn.cget("text"), "%100")

                self.assertEqual(dlg.zoom_in(), "break")
                self.assertEqual(dlg._zoom_percent, 110)
                self.assertEqual(dlg.zoom_out(), "break")
                self.assertEqual(dlg._zoom_percent, 100)

                dlg.change_zoom(500)
                self.assertEqual(dlg._zoom_percent, DocxViewerDialog.MAX_ZOOM_PERCENT)
                dlg.change_zoom(-500)
                self.assertEqual(dlg._zoom_percent, DocxViewerDialog.MIN_ZOOM_PERCENT)
                self.assertEqual(dlg.reset_zoom(), "break")
                self.assertEqual(dlg._zoom_percent, DocxViewerDialog.DEFAULT_ZOOM_PERCENT)

                dlg.change_font_size(100)
                self.assertEqual(dlg._font_size, DocxViewerDialog.MAX_FONT_SIZE)
                dlg.change_font_size(-100)
                self.assertEqual(dlg._font_size, DocxViewerDialog.MIN_FONT_SIZE)

                res_reset = dlg.reset_font_size()
                self.assertEqual(res_reset, "break")
                self.assertEqual(dlg._font_size, DocxViewerDialog.DEFAULT_FONT_SIZE)
                self.assertEqual(dlg.font_var.get(), str(DocxViewerDialog.DEFAULT_FONT_SIZE))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_docx_viewer_persists_font_size_in_db(self):
        """Word okuyucuda seçilen yazı boyutunun veritabanında saklanıp sonraki açılışta hatırlandığını test eder."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "kalici_font.docx")
                _create_test_docx(docx_path, paragraphs=["Kalıcı font boyutu testi."])
                db = BackupDatabase(db_path=os.path.join(tmp, "test_docx_font.db"))
                root.db = db

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg1 = DocxViewerDialog(root, docx_path, {"name": "kalici_font.docx"})
                root.update()
                self.assertEqual(dlg1._font_size, DocxViewerDialog.DEFAULT_FONT_SIZE)

                dlg1._on_font_size_changed("14")
                self.assertEqual(dlg1._font_size, 14)
                dlg1.destroy()
                root.update()

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg2 = DocxViewerDialog(root, docx_path, {"name": "kalici_font.docx"})
                root.update()
                self.assertEqual(dlg2._font_size, 14)
                self.assertEqual(dlg2.font_var.get(), "14")

                dlg2.reset_font_size()
                self.assertEqual(dlg2._font_size, DocxViewerDialog.DEFAULT_FONT_SIZE)
                dlg2.destroy()
                root.update()

                self.assertEqual(
                    db.get_setting(DocxViewerDialog.FONT_SIZE_SETTING_KEY),
                    str(DocxViewerDialog.DEFAULT_FONT_SIZE),
                )
        finally:
            if hasattr(root, "db"):
                delattr(root, "db")
            destroy_tk_root(root)

    def test_docx_viewer_zoom_scales_inline_image_and_restores_on_reset(self):
        """Word okuyucuda %200 yakınlaştırmanın metinle birlikte gömülü görseli büyüttüğünü ve sıfırlamada geri döndürdüğünü doğrular."""
        import io
        from PIL import Image

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "gorsel_zoom.docx")
                buf = io.BytesIO()
                Image.new("RGB", (300, 150), (30, 110, 200)).save(buf, format="PNG")
                _create_test_docx(
                    docx_path,
                    paragraphs=["Görsel ölçekleme testi."],
                    media_files={"image1.png": buf.getvalue()},
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "gorsel_zoom.docx"})
                root.update()

                self.assertGreaterEqual(len(dlg._photo_refs), 1)
                w_100 = dlg._photo_refs[0].width()

                dlg._apply_zoom(200)
                root.update()
                w_200 = dlg._photo_refs[0].width()
                self.assertGreater(w_200, w_100)

                dlg.reset_zoom()
                root.update()
                w_reset = dlg._photo_refs[0].width()
                self.assertEqual(w_reset, w_100)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_docx_viewer_applies_installed_and_theme_fonts_with_fallback(self):
        """Word okuyucunun tema fontlarını ve Windows'ta kurulu yazı tiplerini uygulayıp olmayanlarda yedek seçtiğini doğrular."""
        import tkinter.font as tkfont
        import zipfile
        from ib_core.ib_docx_rich_parser import parse_docx_rich_document
        from ib_ui.viewers.ib_docx_border_helpers import resolve_docx_font_family

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "font_test.docx")
                ct_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    '<Override PartName="/word/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
                    "</Types>"
                )
                rels_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                theme_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                    "<a:themeElements>"
                    '<a:clrScheme name="Office"><a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1></a:clrScheme>'
                    '<a:fontScheme name="Custom">'
                    '<a:majorFont><a:latin typeface="Trebuchet MS"/></a:majorFont>'
                    '<a:minorFont><a:latin typeface="Verdana"/></a:minorFont>'
                    "</a:fontScheme>"
                    "</a:themeElements></a:theme>"
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                    '<w:p><w:r><w:rPr><w:rFonts w:asciiTheme="majorHAnsi"/></w:rPr><w:t>Tema başlık fontu</w:t></w:r></w:p>'
                    '<w:p><w:r><w:rPr><w:rFonts w:ascii="Comic Sans MS"/></w:rPr><w:t>Kurulu ek font</w:t></w:r></w:p>'
                    '<w:p><w:r><w:rPr><w:rFonts w:ascii="NonExistentFakeMonoFont"/></w:rPr><w:t>Mono yedek</w:t></w:r></w:p>'
                    '<w:p><w:r><w:rPr><w:rFonts w:ascii="NonExistentFakeFont"/></w:rPr><w:t>Genel yedek</w:t></w:r></w:p>'
                    "</w:body></w:document>"
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", ct_xml)
                    zf.writestr("_rels/.rels", rels_xml)
                    zf.writestr("word/theme/theme1.xml", theme_xml)
                    zf.writestr("word/document.xml", doc_xml)

                doc = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(doc.elements[0].runs[0].font_family, "Trebuchet MS")
                self.assertEqual(doc.elements[1].runs[0].font_family, "Comic Sans MS")

                installed_low = {str(f).strip().lower() for f in tkfont.families(root=root)}
                self.assertEqual(resolve_docx_font_family("NonExistentFakeMonoFont", widget=root), "Consolas")
                self.assertEqual(resolve_docx_font_family("NonExistentFakeFont", widget=root), "Segoe UI")
                if "comic sans ms" in installed_low:
                    self.assertEqual(resolve_docx_font_family("Comic Sans MS", widget=root).lower(), "comic sans ms")

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "font_test.docx"})
                root.update()

                tag_fonts = " ".join(str(dlg.doc_text.tag_cget(t, "font")) for t in dlg.doc_text.tag_names() if t.startswith("rr_")).lower()
                if "trebuchet ms" in installed_low:
                    self.assertIn("trebuchet ms", tag_fonts)
                if "comic sans ms" in installed_low:
                    self.assertIn("comic sans ms", tag_fonts)
                self.assertIn("consolas", tag_fonts)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_ppr_rpr_does_not_leak_font_or_color_to_other_runs(self):
        """Paragraf işareti (<w:pPr>/<w:rPr>) biçiminin aynı satırdaki diğer koşulara sızmadığını doğrular."""
        import zipfile
        from ib_core.ib_docx_rich_parser import parse_docx_rich_document

        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "ppr_rpr_leak.docx")
            ct_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'
                '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.styles+xml"/>'
                "</Types>"
            )
            rels_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                "</Relationships>"
            )
            styles_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:docDefaults><w:rPrDefault><w:rPr>'
                '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
                "</w:rPr></w:rPrDefault></w:docDefaults>"
                "</w:styles>"
            )
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                "<w:p>"
                "<w:pPr><w:rPr>"
                '<w:rFonts w:ascii="FalconsFont" w:hAnsi="FalconsFont"/>'
                '<w:color w:val="4C94D8"/>'
                "</w:rPr></w:pPr>"
                '<w:r><w:t xml:space="preserve">BU YAPILDI </w:t></w:r>'
                '<w:r><w:rPr><w:b/><w:color w:val="EE0000"/></w:rPr><w:t xml:space="preserve">EKLEME </w:t></w:r>'
                '<w:r><w:rPr><w:rFonts w:ascii="FalconsFont" w:hAnsi="FalconsFont"/><w:color w:val="4C94D8"/></w:rPr><w:t>renklendirildi</w:t></w:r>'
                "</w:p>"
                "</w:body></w:document>"
            )
            with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("[Content_Types].xml", ct_xml)
                zf.writestr("_rels/.rels", rels_xml)
                zf.writestr("word/styles.xml", styles_xml)
                zf.writestr("word/document.xml", doc_xml)

            doc = parse_docx_rich_document(docx_path, include_media=False)
            runs = doc.elements[0].runs
            self.assertEqual(len(runs), 3)
            self.assertEqual(runs[0].font_family, "Calibri")
            self.assertEqual(runs[0].color_hex, "")
            self.assertEqual(runs[1].font_family, "Calibri")
            self.assertEqual(runs[1].color_hex, "#ee0000")
            self.assertEqual(runs[2].font_family, "FalconsFont")
            self.assertEqual(runs[2].color_hex, "#4c94d8")

    def test_resolve_docx_font_family_loads_office_cloud_font_on_demand(self):
        """Office CloudFonts klasöründeki yazı tipinin izole GDI çağrısıyla isteğe bağlı yüklendiğini doğrular."""
        from ib_ui.viewers import ib_docx_border_helpers as bh

        with tempfile.TemporaryDirectory() as tmp:
            cf_dir = os.path.join(tmp, "Microsoft", "FontCache", "4", "CloudFonts", "Forte Forward")
            os.makedirs(cf_dir, exist_ok=True)
            ttf_path = os.path.join(cf_dir, "sample.ttf")
            with open(ttf_path, "wb") as fp:
                fp.write(b"\x00\x01\x00\x00")

            called_paths = []

            def _fake_add(path: str) -> int:
                called_paths.append(path)
                return 1

            def _fake_families(root=None):
                return ("Segoe UI", "Forte Forward") if called_paths else ("Segoe UI",)

            env_patch = dict(os.environ)
            env_patch["LOCALAPPDATA"] = tmp
            with (
                mock.patch.object(bh, "_INSTALLED_FONTS_CACHE", None),
                mock.patch.object(bh, "_CLOUD_FONT_DIRS_CACHE", None),
                mock.patch.object(bh, "_LOADED_CLOUD_FONTS", set()),
                mock.patch.object(bh.os, "name", "nt"),
                mock.patch.dict(bh.os.environ, env_patch, clear=True),
                mock.patch.object(bh, "_add_private_font_file", side_effect=_fake_add),
                mock.patch.object(bh.tkfont, "families", side_effect=_fake_families),
            ):
                self.assertEqual(bh.resolve_docx_font_family("Forte Forward"), "Forte Forward")
                self.assertEqual(called_paths, [ttf_path])
                self.assertEqual(bh.resolve_docx_font_family("Segoe UI Bold"), "Segoe UI")

    def test_normal_style_zero_after_spacing_overrides_doc_defaults_and_renders_zero_gap(self):
        """Normal stilindeki w:after='0' ayarının docDefaults varsayılanını ezip sıfır satır arası boşluk ürettiğini doğrular."""
        import zipfile
        from ib_core.ib_docx_rich_diff import compute_docx_rich_diff
        from ib_core.ib_docx_rich_parser import parse_docx_rich_document
        from ib_ui.restore.ib_version_diff_docx_rich import DocxRichDiffRenderer

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "zero_spacing.docx")
                ct_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.styles+xml"/>'
                    "</Types>"
                )
                rels_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    "</Relationships>"
                )
                styles_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    '<w:docDefaults><w:pPrDefault><w:pPr>'
                    '<w:spacing w:after="160" w:line="259" w:lineRule="auto"/>'
                    "</w:pPr></w:pPrDefault></w:docDefaults>"
                    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
                    '<w:name w:val="Normal"/><w:pPr><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
                    "</w:style></w:styles>"
                )
                doc_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                    "<w:p><w:r><w:t>Satir 1</w:t></w:r></w:p>"
                    "<w:p><w:r><w:t>Satir 2</w:t></w:r></w:p>"
                    "</w:body></w:document>"
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", ct_xml)
                    zf.writestr("_rels/.rels", rels_xml)
                    zf.writestr("word/styles.xml", styles_xml)
                    zf.writestr("word/document.xml", doc_xml)

                doc = parse_docx_rich_document(docx_path, include_media=False)
                self.assertEqual(len(doc.elements), 2)
                for p in doc.elements:
                    self.assertEqual(p.space_before_px, 0)
                    self.assertEqual(p.space_after_px, 0)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "zero_spacing.docx"})
                root.update()
                try:
                    idx1 = dlg.doc_text.search("Satir 1", "1.0", "end")
                    self.assertTrue(idx1)
                    rp_tags = [t for t in dlg.doc_text.tag_names(idx1) if t.startswith("rp_")]
                    self.assertTrue(rp_tags)
                    self.assertEqual(int(str(dlg.doc_text.tag_cget(rp_tags[0], "spacing1") or 0)), 0)
                    self.assertEqual(int(str(dlg.doc_text.tag_cget(rp_tags[0], "spacing3") or 0)), 0)
                finally:
                    dlg.destroy()
                    root.update()

                diff_res = compute_docx_rich_diff(docx_path, docx_path)
                diff_renderer = DocxRichDiffRenderer(root)
                import tkinter as tk
                frm = tk.Frame(root)
                left_tb, right_tb = diff_renderer.create_side_by_side_widgets(frm, font_size=11)[1:]
                diff_renderer.render_side_by_side(left_tb, right_tb, diff_res, font_size=11, only_changed=False)
                root.update()
                d_idx = right_tb.search("Satir 1", "1.0", "end")
                self.assertTrue(d_idx)
                d_tags = [t for t in right_tb.tag_names(d_idx) if t.startswith("rp_")]
                self.assertTrue(d_tags)
                self.assertEqual(int(str(right_tb.tag_cget(d_tags[0], "spacing1") or 0)), 0)
                self.assertEqual(int(str(right_tb.tag_cget(d_tags[0], "spacing3") or 0)), 0)
                frm.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
