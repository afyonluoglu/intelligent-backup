"""Word (.docx) Okuyucu Paket-2B (görsel sayfa ayırıcıları, son konum hatırlama, yer imleri ve Hızlı Atla) testleri."""

import os
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_nav_mixin import DocxNavMixin, parse_quick_jump_query
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


class _FakeNavDB:
    """Testlerde son okuma konumu ve pencere tercihlerini bellekte tutan sahte veritabanı."""

    def __init__(self, initial=None):
        """Başlangıç ayar sözlüğü ile sahte veritabanını başlatır."""
        self.settings = dict(initial or {})

    def get_setting(self, key, default=None):
        """Verilen ayar anahtarını veya yoksa varsayılan değeri döndürür."""
        return self.settings.get(key, default)

    def set_setting(self, key, val):
        """Verilen ayar anahtarını bellekte saklar."""
        self.settings[key] = val


def _build_p2b_docx(out_path: str, long_body: bool = False) -> None:
    """Sayfa kırılımları (<w:br>, lastRenderedPageBreak, pageBreakBefore), başlıklar ve tablo içeren .docx üretir."""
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
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>'
        '</w:styles>'
    )
    body_parts = [
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Birinci Sayfa Başlığı</w:t></w:r></w:p>',
        '<w:p><w:r><w:t>İlk sayfa örnek gövde paragrafı.</w:t></w:r></w:p>',
    ]
    if long_body:
        for i in range(90):
            body_parts.append(f'<w:p><w:r><w:t>Uzun belge satırı {i + 1} okuma konumu ve yer imi testi için içerik.</w:t></w:r></w:p>')
    else:
        body_parts.extend([
            '<w:p><w:r><w:br w:type="page"/><w:lastRenderedPageBreak/></w:r></w:p>',
            '<w:p><w:r><w:t>İkinci sayfa metin paragrafı burada başlar.</w:t></w:r></w:p>',
            '<w:p><w:pPr><w:pageBreakBefore/><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Üçüncü Sayfa Başlığı</w:t></w:r></w:p>',
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Tablo Hücresi 1</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Değer 1</w:t></w:r></w:p></w:tc></w:tr></w:tbl>',
        ])
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/document.xml", doc_xml)


class TestDocxViewerPaket2B(unittest.TestCase):
    """Paket-2B sayfa ayırıcıları, son okuma konumu, yer imleri ve Hızlı Atla paleti testleri."""

    def test_page_breaks_parsed_and_rendered_with_separators(self):
        """Sayfa kırılımlarının ayrıştırılıp ardışık tekrarsız Sayfa N ayırıcısı olarak çizildiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sayfa_kirilim.docx")
                _build_p2b_docx(docx_path, long_body=False)

                doc = parse_docx_rich_document(docx_path, include_media=False)
                self.assertTrue(any(getattr(r, "is_page_break", False) for el in doc.elements for r in getattr(el, "runs", [])))
                self.assertTrue(any(getattr(el, "page_break_before", False) for el in doc.elements))

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sayfa_kirilim.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("Sayfa 2", rendered)
                self.assertIn("Sayfa 3", rendered)
                self.assertNotIn("Sayfa 4", rendered)
                self.assertEqual(sorted(dlg._rich_renderer.page_marks.keys()), [1, 2, 3])
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_last_reading_position_persisted_and_restored(self):
        """Kapanışta kaydedilen dikey okuma konumunun aynı dosya yeniden açıldığında geri yüklendiğini doğrular."""
        root = create_test_ctk_root()
        db = _FakeNavDB()
        root.db = db
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "konum_hatirla.docx")
                _build_p2b_docx(docx_path, long_body=True)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "konum_hatirla.docx"})
                root.update()
                dlg.doc_text.yview_moveto(0.45)
                root.update()
                self.assertGreater(float(dlg.doc_text.yview()[0]), 0.20)
                dlg.destroy()
                root.update()

                self.assertIn(DocxNavMixin.LAST_POS_SETTING_KEY, db.settings)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg2 = DocxViewerDialog(root, docx_path, {"name": "konum_hatirla.docx"})
                root.update()
                self.assertGreater(float(dlg2.doc_text.yview()[0]), 0.15)
                dlg2.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_bookmarks_toggle_navigation_and_survive_rerender(self):
        """Yer imlerinin eklendiğini, F2/Shift+F2 ile gezildiğini, yeniden çizimde korunduğunu ve kaldırıldığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "yer_imleri.docx")
                _build_p2b_docx(docx_path, long_body=True)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "yer_imleri.docx"})
                root.update()

                dlg.doc_text.mark_set("insert", "5.0")
                dlg.doc_text.see("5.0")
                dlg.toggle_bookmark_at_current_line()

                dlg.doc_text.mark_set("insert", "35.0")
                dlg.doc_text.see("35.0")
                dlg.toggle_bookmark_at_current_line()
                root.update()

                self.assertEqual([b["line"] for b in dlg._bookmarks], [5, 35])
                self.assertTrue(bool(dlg.doc_text.tag_ranges("docx_bookmark_line")))

                dlg.jump_to_next_bookmark()
                self.assertEqual(dlg._bookmark_nav_idx, 0)
                dlg.jump_to_prev_bookmark()
                self.assertEqual(dlg._bookmark_nav_idx, 1)

                dlg.cycle_reading_theme()
                root.update()
                self.assertEqual([b["line"] for b in dlg._bookmarks], [5, 35])
                self.assertTrue(bool(dlg.doc_text.tag_ranges("docx_bookmark_line")))

                dlg.doc_text.mark_set("insert", "5.0")
                dlg.doc_text.see("5.0")
                dlg.toggle_bookmark_at_current_line()
                self.assertEqual([b["line"] for b in dlg._bookmarks], [35])

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_quick_jump_palette_queries_and_navigation(self):
        """Hızlı Atla sorgu ayrıştırıcısını (S/T/Y/metin) ve tekil palet penceresi atlamalarını doğrular."""
        self.assertEqual(parse_quick_jump_query("S12"), ("page", 12, ""))
        self.assertEqual(parse_quick_jump_query("15"), ("page", 15, ""))
        self.assertEqual(parse_quick_jump_query("T3"), ("table", 3, ""))
        self.assertEqual(parse_quick_jump_query("Y2"), ("bookmark", 2, ""))
        self.assertEqual(parse_quick_jump_query("Üçüncü Sayfa"), ("text", None, "Üçüncü Sayfa"))

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "hizli_atla.docx")
                _build_p2b_docx(docx_path, long_body=False)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "hizli_atla.docx"})
                root.update()

                dlg.doc_text.mark_set("insert", "2.0")
                dlg.toggle_bookmark_at_current_line()

                self.assertEqual(dlg.open_quick_jump_palette(), "break")
                win1 = dlg._quick_jump_win
                self.assertIsNotNone(win1)
                self.assertTrue(bool(win1.winfo_exists()))
                dlg.open_quick_jump_palette()
                self.assertIs(dlg._quick_jump_win, win1)

                for q, exp_kind in (("S2", "page"), ("T1", "table"), ("Y1", "bookmark"), ("Üçüncü", "heading")):
                    matched = dlg._filter_quick_jump_items(q)
                    self.assertTrue(bool(matched))
                    self.assertEqual(matched[0]["kind"], exp_kind)
                    self.assertTrue(dlg._execute_quick_jump_item(matched[0]))

                dlg.destroy()
                root.update()
                self.assertFalse(bool(win1.winfo_exists()))
        finally:
            destroy_tk_root(root)

    def test_estimated_page_breaks_when_xml_has_no_explicit_breaks(self):
        """Açık XML sayfa sonu olmayan belgelerde app.xml Pages değerine göre tahmini sayfa ayırıcısı çizildiğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tahmini_sayfa.docx")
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
                app_xml = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
                    '<Pages>3</Pages><Words>300</Words></Properties>'
                )
                paras = "".join(
                    f'<w:p><w:r><w:t>Tahmini sayfa bölme paragrafı {i + 1} uzun örnek içerik metni.</w:t></w:r></w:p>'
                    for i in range(15)
                )
                doc_xml = f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{paras}</w:body></w:document>'
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("docProps/app.xml", app_xml)
                    zf.writestr("word/document.xml", doc_xml)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tahmini_sayfa.docx"})
                root.update()

                rendered = dlg.doc_text.get("1.0", "end")
                self.assertIn("~Sayfa 2 / 3 (Tahmini)", rendered)
                self.assertIn("~Sayfa 3 / 3 (Tahmini)", rendered)
                self.assertEqual(sorted(dlg._rich_renderer.page_marks.keys()), [1, 2, 3])
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_readonly_key_allows_f2_and_ctrl_b_and_bookmark_tag_above_runs(self):
        """doc_text odaklıyken F2/Ctrl+B tuşlarının yutulmadığını ve yer imi vurgusunun metin üstünde göründüğünü doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "f2_yer_imi.docx")
                _build_p2b_docx(docx_path, long_body=True)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "f2_yer_imi.docx"})
                root.update()

                for ks in ("F1", "F2", "F5", "F10", "F11"):
                    ev = mock.Mock(keysym=ks, state=0)
                    self.assertIsNone(dlg._on_readonly_key(ev))
                for ks in ("b", "r", "g", "o"):
                    ev = mock.Mock(keysym=ks, state=0x4)
                    self.assertIsNone(dlg._on_readonly_key(ev))
                self.assertEqual(dlg._on_readonly_key(mock.Mock(keysym="x", state=0)), "break")

                bbox = dlg.doc_text.bbox("3.0")
                if bbox:
                    dlg._on_doc_click_position(mock.Mock(x=bbox[0] + 1, y=bbox[1] + 1))
                    dlg.toggle_bookmark_at_current_line()
                    self.assertEqual([b["line"] for b in dlg._bookmarks], [3])

                dlg.doc_text.mark_set("insert", "8.0")
                dlg._last_clicked_line = 8
                dlg.toggle_bookmark_at_current_line()
                all_tags = list(dlg.doc_text.tag_names())
                rr_idx = max((i for i, t in enumerate(all_tags) if t.startswith("rr_")), default=-1)
                self.assertGreater(all_tags.index("docx_bookmark_line"), rr_idx)
                self.assertGreater(all_tags.index("docx_bookmark_active"), all_tags.index("docx_bookmark_line"))
                self.assertGreater(all_tags.index("search_match"), all_tags.index("docx_bookmark_active"))

                dlg.jump_to_next_bookmark()
                self.assertTrue(bool(dlg.doc_text.tag_ranges("docx_bookmark_active")))
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_toolbar_page_navigation_controls_and_indicator(self):
        """Araç çubuğundaki '< cur / total >' sayfa gezinti düğmelerini ve Yer İmi düğmesinin solundaki konumunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sayfa_nav.docx")
                _build_p2b_docx(docx_path, long_body=False)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sayfa_nav.docx"})
                root.update()

                self.assertEqual(dlg._page_prev_btn.cget("text"), "<")
                self.assertEqual(dlg._page_next_btn.cget("text"), ">")
                self.assertEqual(dlg._page_info_lbl.cget("text"), "1 / 3")
                self.assertEqual(dlg._page_prev_btn.cget("state"), "disabled")
                self.assertEqual(dlg._page_next_btn.cget("state"), "normal")
                self.assertLess(dlg._page_nav_frame.winfo_x(), dlg._bookmark_btn.winfo_x())

                self.assertTrue(dlg.jump_to_next_page())
                root.update()
                dlg._refresh_page_indicator()
                self.assertEqual(dlg._page_info_lbl.cget("text"), "2 / 3")
                self.assertEqual(dlg._page_prev_btn.cget("state"), "normal")
                self.assertEqual(dlg._page_next_btn.cget("state"), "normal")

                self.assertTrue(dlg.jump_to_next_page())
                self.assertEqual(dlg._page_info_lbl.cget("text"), "3 / 3")
                self.assertEqual(dlg._page_next_btn.cget("state"), "disabled")

                self.assertTrue(dlg.jump_to_prev_page())
                self.assertEqual(dlg._page_info_lbl.cget("text"), "2 / 3")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_table_row_bookmark_toggle_highlight_and_jump(self):
        """Çok sütunlu tablo satırında Ctrl+B ile yalnızca o satıra yer imi eklenip kaldırıldığını doğrular."""
        from ib_ui.viewers.ib_docx_table_grid import apply_table_cell_selection

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "tbl_yer_imi.docx")
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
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
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                    '<w:tbl>'
                    '<w:tr><w:tc><w:p><w:r><w:t>No</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Cumle</w:t></w:r></w:p></w:tc></w:tr>'
                    '<w:tr><w:tc><w:p><w:r><w:t>14</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Ogul okulda okuyor.</w:t></w:r></w:p></w:tc></w:tr>'
                    '<w:tr><w:tc><w:p><w:r><w:t>15</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Kiz evlat ev ciziyor.</w:t></w:r></w:p></w:tc></w:tr>'
                    '</w:tbl>'
                    '</w:body></w:document>'
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "tbl_yer_imi.docx"})
                root.update()

                grid_entry = dlg._rich_renderer._grid_entries[0]
                row0_cells = [c for c in grid_entry["cells"] if c["row"] == 0]
                row1_cells = [c for c in grid_entry["cells"] if c["row"] == 1]
                row2_cells = [c for c in grid_entry["cells"] if c["row"] == 2]
                orig_r1_bg = row1_cells[0]["orig_bg"]

                apply_table_cell_selection(dlg, grid_entry, 1, 0, 1, 0)
                dlg.toggle_bookmark_at_current_line()

                self.assertEqual(len(dlg._bookmarks), 1)
                self.assertEqual(dlg._bookmarks[0]["kind"], "table_row")
                self.assertEqual(dlg._bookmarks[0]["row_index"], 1)
                self.assertNotEqual(row1_cells[0]["widget"].cget("bg"), orig_r1_bg)
                self.assertEqual(row0_cells[0]["widget"].cget("bg"), row0_cells[0]["orig_bg"])
                self.assertEqual(row2_cells[0]["widget"].cget("bg"), row2_cells[0]["orig_bg"])
                with mock.patch.object(dlg.doc_text, "yview_scroll") as mock_yscroll:
                    self.assertTrue(dlg.jump_to_next_bookmark())
                mock_yscroll.assert_not_called()

                dlg.toggle_bookmark_at_current_line()
                self.assertEqual(len(dlg._bookmarks), 0)
                self.assertEqual(row1_cells[0]["widget"].cget("bg"), orig_r1_bg)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_wrapped_paragraph_bookmark_highlights_only_single_display_line(self):
        """Uzun sarılmış paragrafta Ctrl+B yapıldığında tüm paragraf yerine yalnızca aktif görsel satırın boyandığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sarilmis_satir.docx")
                long_para = " ".join(f"kelime{i}" for i in range(1, 90))
                content_types = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/>'
                    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                    '</Types>'
                )
                rels_root = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                    '</Relationships>'
                )
                doc_xml = (
                    f'<?xml version="1.0" encoding="UTF-8"?>'
                    f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                    f'<w:p><w:r><w:t>{long_para}</w:t></w:r></w:p>'
                    f'</w:body></w:document>'
                )
                with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("[Content_Types].xml", content_types)
                    zf.writestr("_rels/.rels", rels_root)
                    zf.writestr("word/document.xml", doc_xml)

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sarilmis_satir.docx"})
                root.update()

                second_line_idx = dlg.doc_text.index("1.0 display lineend + 5c")
                dlg.doc_text.mark_set("insert", second_line_idx)
                dlg.doc_text.see(second_line_idx)
                root.update()
                dlg.toggle_bookmark_at_current_line()

                ranges = dlg.doc_text.tag_ranges("docx_bookmark_line")
                self.assertEqual(len(ranges), 2)
                self.assertTrue(dlg.doc_text.compare(str(ranges[0]), ">", "1.0"))
                self.assertTrue(dlg.doc_text.compare(str(ranges[1]), "<", "1.end"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
