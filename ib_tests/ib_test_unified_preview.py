"""Ortak ön izleme motoru, Gelişmiş Arama JSON/Word/Markdown/Python uyumu ve .zip içerik ön izleme testleri."""

import io
import os
import re
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import customtkinter as ctk

from ib_core.ib_src_engine import SearchResultItem
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.search.ib_src_preview_panel import SearchPreviewPanel
from ib_ui.viewers.ib_preview_renderer import inspect_zip_archive


def _collect_textboxes(widget):
    """Verilen kapsayıcı altındaki tüm CTkTextbox bileşenlerini özyinelemeli olarak döndürür."""
    found = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkTextbox):
            found.append(child)
        found.extend(_collect_textboxes(child))
    return found


def _collect_labels_text(widget):
    """Verilen kapsayıcı altındaki tüm CTkLabel metinlerini özyinelemeli olarak toplar."""
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkLabel):
            try:
                texts.append(str(child.cget("text") or ""))
            except Exception:
                pass
        texts.extend(_collect_labels_text(child))
    return texts


def _build_minimal_rich_docx_bytes(paragraph_text="Merhaba Dünya", color_hex="FF0000"):
    """Belirtilen metin ve yazı rengiyle geçerli bir .docx arşivi bayt dizisi üretir."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            f'<w:p><w:r><w:rPr><w:color w:val="{color_hex}"/><w:b/></w:rPr>'
            f"<w:t>{paragraph_text}</w:t></w:r></w:p>"
            "</w:body></w:document>",
        )
    return buf.getvalue()


def _make_search_item(full_path, name=None, ext=None, is_archive_member=False, archive_path="", member_name=""):
    """Testler için yalın SearchResultItem nesnesi üretir."""
    actual_name = name or os.path.basename(full_path or member_name)
    actual_ext = ext if ext is not None else os.path.splitext(actual_name)[1].lower()
    return SearchResultItem(
        name=actual_name,
        full_path=full_path,
        parent_dir=os.path.dirname(full_path) if full_path else "",
        rel_dir=".\\",
        rel_path=actual_name,
        is_folder=False,
        file_type="Arşiv" if actual_ext == ".zip" else "Dosya",
        size_bytes=128,
        size_display="128 B",
        mtime_ts=1700000000.0,
        date_display="09.12.2026 17:00",
        ext=actual_ext,
        is_archive_member=is_archive_member,
        archive_path=archive_path,
        member_name=member_name,
    )


class TestZipInspection(unittest.TestCase):
    """inspect_zip_archive fonksiyonunun normal, boş, bozuk ve sınırlandırılmış arşiv davranışlarını doğrular."""

    def test_inspect_zip_archive_normal_implicit_dirs_and_bytes(self):
        """Örtük alt klasörler içeren ZIP dosyasını ve bellek içi baytları hatasız çözümler."""
        with tempfile.TemporaryDirectory() as tmpdir:
            zp = os.path.join(tmpdir, "ornek.zip")
            with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("src/main.py", "print('ok')\n" * 10)
                zf.writestr("README.md", "# Başlık\n")

            info = inspect_zip_archive(zp)
            self.assertEqual(info["error"], "")
            self.assertEqual(info["file_count"], 2)
            self.assertEqual(info["dir_count"], 1)
            self.assertEqual(info["truncated_count"], 0)
            names = [e["name"] for e in info["entries"]]
            self.assertIn("src/", names)
            self.assertIn("src/main.py", names)
            self.assertIn("README.md", names)

            with open(zp, "rb") as fh:
                raw_info = inspect_zip_archive(fh.read())
            self.assertEqual(raw_info["error"], "")
            self.assertEqual(raw_info["file_count"], 2)

    def test_inspect_zip_archive_empty_corrupt_and_limit(self):
        """Boş arşiv, bozuk arşiv ve max_entries kesme sınırını güvenli biçimde yönetir."""
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_zip = os.path.join(tmpdir, "bos.zip")
            with zipfile.ZipFile(empty_zip, "w"):
                pass
            res_empty = inspect_zip_archive(empty_zip)
            self.assertEqual(res_empty["error"], "")
            self.assertEqual(res_empty["file_count"], 0)
            self.assertEqual(res_empty["entries"], [])

            bad_zip = os.path.join(tmpdir, "bozuk.zip")
            with open(bad_zip, "wb") as fh:
                fh.write(b"not-a-zip-archive")
            res_bad = inspect_zip_archive(bad_zip)
            self.assertTrue(bool(res_bad["error"]))

            many_zip = os.path.join(tmpdir, "coklu.zip")
            with zipfile.ZipFile(many_zip, "w") as zf:
                for i in range(12):
                    zf.writestr(f"dosya_{i:02d}.txt", f"icerik {i}")
            res_lim = inspect_zip_archive(many_zip, max_entries=5)
            self.assertEqual(res_lim["file_count"], 12)
            self.assertEqual(len(res_lim["entries"]), 5)
            self.assertEqual(res_lim["truncated_count"], 7)


class TestUnifiedPreviewPanels(unittest.TestCase):
    """PreviewPane ve SearchPreviewPanel pencerelerinin ortak motor üzerinden tutarlı çalıştığını doğrular."""

    def test_search_preview_json_formats_highlights_and_disables(self):
        """Gelişmiş Arama ön izlemesi tek satırlık JSON dosyasını biçimlendirir, renklendirir ve aramayı vurgular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = os.path.join(tmpdir, "ayar.json")
            with open(json_path, "w", encoding="utf-8") as fh:
                fh.write('{"hedef_anahtar":"deger_42","aktif":true,"sayi":123}')

            root = create_test_ctk_root()
            try:
                panel = SearchPreviewPanel(
                    root,
                    on_close=lambda: None,
                    on_open_editor=lambda *_a: None,
                    on_open_new_tab=lambda *_a: None,
                )
                panel.pack(fill="both", expand=True)
                root.update()

                item = _make_search_item(json_path)
                pat = re.compile(r"deger_42")
                panel._render_item(item, pat)
                root.update()

                boxes = _collect_textboxes(panel.content_wrap)
                self.assertEqual(len(boxes), 1)
                box = boxes[0]
                tb = box._textbox
                rendered = box.get("1.0", "end-1c")
                self.assertIn('\n  "hedef_anahtar"', rendered)
                self.assertEqual(str(tb.cget("state")), "disabled")
                self.assertGreater(len(tb.tag_ranges("json_key")), 0)
                self.assertGreater(len(tb.tag_ranges("json_string")), 0)
                self.assertGreater(len(tb.tag_ranges("json_number")), 0)
                self.assertGreater(len(tb.tag_ranges("search_hit")), 0)
                self.assertEqual(getattr(root, "_real_bg_errors", []), [])
            finally:
                destroy_tk_root(root)

    def test_search_preview_docx_local_and_zip_member_render_rich_white_paper(self):
        """Gelişmiş Arama hem yerel hem ZIP içi .docx dosyalarını zengin beyaz kağıtta çizer ve eşleşmeyi vurgular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            docx_path = os.path.join(tmpdir, "rapor.docx")
            docx_bytes = _build_minimal_rich_docx_bytes("ArananKelime burada yer alir", color_hex="FF0000")
            with open(docx_path, "wb") as fh:
                fh.write(docx_bytes)

            zip_path = os.path.join(tmpdir, "arsiv.zip")
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr("belgeler/ic_rapor.docx", docx_bytes)

            root = create_test_ctk_root()
            try:
                panel = SearchPreviewPanel(
                    root,
                    on_close=lambda: None,
                    on_open_editor=lambda *_a: None,
                    on_open_new_tab=lambda *_a: None,
                )
                panel.pack(fill="both", expand=True)
                root.update()

                pat = re.compile(r"ArananKelime")
                panel._render_item(_make_search_item(docx_path), pat)
                root.update()

                txt = panel._docx_preview_text
                self.assertIsNotNone(txt)
                self.assertEqual(txt.cget("bg").lower(), "#ffffff")
                self.assertIn("ArananKelime", txt.get("1.0", "end"))
                fg_colors = {str(txt.tag_cget(t, "foreground")).lower() for t in txt.tag_names()}
                self.assertIn("#ff0000", fg_colors)
                self.assertGreater(len(txt.tag_ranges("search_match")), 0)

                zip_member_item = _make_search_item(
                    "",
                    name="ic_rapor.docx",
                    ext=".docx",
                    is_archive_member=True,
                    archive_path=zip_path,
                    member_name="belgeler/ic_rapor.docx",
                )
                panel._render_item(zip_member_item, pat)
                root.update()

                txt2 = panel._docx_preview_text
                self.assertIsNotNone(txt2)
                self.assertEqual(txt2.cget("bg").lower(), "#ffffff")
                self.assertIn("ArananKelime", txt2.get("1.0", "end"))
                self.assertGreater(len(txt2.tag_ranges("search_match")), 0)
            finally:
                destroy_tk_root(root)

    def test_zip_preview_works_in_both_main_and_search_panels(self):
        """Hem PreviewPane hem SearchPreviewPanel .zip dosyası seçildiğinde içerik listesini ve özeti gösterir."""
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = os.path.join(tmpdir, "yedek_paketi.zip")
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("uygulama/kod.py", "def f():\n    return 1\n")
                zf.writestr("notlar.md", "# Plan\n")

            root = create_test_ctk_root()
            try:
                main_pane = PreviewPane(root, app=root)
                main_pane.pack(fill="both", expand=True)
                root.update()

                with patch.object(main_pane, "winfo_ismapped", return_value=True):
                    main_pane.preview_file(
                        zip_path,
                        {"name": "yedek_paketi.zip", "type": "Arşiv", "size": "1 KB", "date": "09.12.2026"},
                    )
                root.update()

                main_boxes = _collect_textboxes(main_pane.content_frame)
                self.assertEqual(len(main_boxes), 1)
                main_text = main_boxes[0].get("1.0", "end-1c")
                self.assertIn("uygulama/", main_text)
                self.assertIn("kod.py", main_text)
                self.assertIn("notlar.md", main_text)
                main_labels = " ".join(_collect_labels_text(main_pane.content_frame))
                self.assertIn("2 dosya", main_labels)

                search_panel = SearchPreviewPanel(
                    root,
                    on_close=lambda: None,
                    on_open_editor=lambda *_a: None,
                    on_open_new_tab=lambda *_a: None,
                )
                search_panel.pack(fill="both", expand=True)
                root.update()

                search_panel._render_item(_make_search_item(zip_path), re.compile(r"kod\.py"))
                root.update()

                src_boxes = _collect_textboxes(search_panel.content_wrap)
                self.assertEqual(len(src_boxes), 1)
                src_text = src_boxes[0].get("1.0", "end-1c")
                self.assertIn("kod.py", src_text)
                self.assertIn("notlar.md", src_text)
                self.assertGreater(len(src_boxes[0]._textbox.tag_ranges("search_hit")), 0)
            finally:
                destroy_tk_root(root)

    def test_search_preview_markdown_and_python_highlights(self):
        """Gelişmiş Arama ön izlemesinin Markdown ve Python dosyalarını biçimlendirip arama terimini vurguladığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = os.path.join(tmpdir, "belge.md")
            with open(md_path, "w", encoding="utf-8") as fh:
                fh.write("# Ana Baslik\n\nBu satirda **HedefTerim** geciyor.\n")

            py_path = os.path.join(tmpdir, "renkli.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write('RENK = "#336699"\ndef selamla():\n    return RENK\n')

            root = create_test_ctk_root()
            try:
                panel = SearchPreviewPanel(
                    root,
                    on_close=lambda: None,
                    on_open_editor=lambda *_a: None,
                    on_open_new_tab=lambda *_a: None,
                )
                panel.pack(fill="both", expand=True)
                root.update()

                panel._render_item(_make_search_item(md_path), re.compile(r"HedefTerim"))
                root.update()
                md_boxes = _collect_textboxes(panel.content_wrap)
                self.assertEqual(len(md_boxes), 1)
                self.assertGreater(len(md_boxes[0]._textbox.tag_ranges("md_h1")), 0)
                self.assertGreater(len(md_boxes[0]._textbox.tag_ranges("search_hit")), 0)

                panel._render_item(_make_search_item(py_path), re.compile(r"selamla"))
                root.update()
                py_boxes = _collect_textboxes(panel.content_wrap)
                self.assertEqual(len(py_boxes), 1)
                self.assertGreater(len(py_boxes[0]._textbox.tag_ranges("search_hit")), 0)
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
