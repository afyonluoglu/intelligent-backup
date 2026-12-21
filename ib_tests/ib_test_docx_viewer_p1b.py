"""Word (.docx) Okuyucu Paket-1B (Aa, \\b, .*, İ/ı, kapsam filtresi, sonuç çekmecesi ve arama köprüsü) izole testleri."""

import os
import tempfile
import unittest
from unittest import mock

from ib_tests.ib_test_docx_diff import _create_test_docx, _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.search.ib_src_feed_bridge import apply_search_highlight_to_editor
from ib_ui.viewers.ib_docx_search_mixin import find_docx_text_matches, fold_turkish_text
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


class TestDocxViewerPaket1B(unittest.TestCase):
    """Paket-1B gelişmiş arama seçenekleri, kapsam filtresi, sonuç çekmecesi ve köprü uyumu testleri."""

    def test_fold_turkish_text_preserves_exact_length_and_matches(self):
        """Türkçe karakter katlamanın uzunluğu 1-1 koruduğunu ve Aa/\\b/Regex/İ-ı eşleşmelerini doğrular."""
        sample = "İstanbul Işık Şehir Öğrenci Üçgen Çiçek Ğ"
        folded_lower = fold_turkish_text(sample, case_sensitive=False)
        folded_cased = fold_turkish_text(sample, case_sensitive=True)
        self.assertEqual(len(folded_lower), len(sample))
        self.assertEqual(len(folded_cased), len(sample))
        self.assertEqual(folded_lower, "istanbul isik sehir ogrenci ucgen cicek g")

        src = "Bütçe planı ve plan 2026 bütçe Raporu"
        m_case, err = find_docx_text_matches(src, "Bütçe", case_sensitive=True)
        self.assertIsNone(err)
        self.assertEqual(len(m_case), 1)
        self.assertEqual(m_case[0][2], "Bütçe")

        m_word, err = find_docx_text_matches(src, "plan", whole_word=True)
        self.assertIsNone(err)
        self.assertEqual(len(m_word), 1)

        m_tr, err = find_docx_text_matches(src, "butce", turkish_insensitive=True)
        self.assertIsNone(err)
        self.assertEqual(len(m_tr), 2)

        m_tr_re, err = find_docx_text_matches(src, r"\bbutce\b", use_regex=True, turkish_insensitive=True)
        self.assertIsNone(err)
        self.assertEqual(len(m_tr_re), 2)

        m_bad, err_bad = find_docx_text_matches(src, "[unclosed", use_regex=True)
        self.assertEqual(m_bad, [])
        self.assertIsNotNone(err_bad)

    def test_search_options_scope_filter_and_shift_return_navigation(self):
        """Arama seçenekleri (Aa, \\b, .*, İ/ı), kapsam filtresi ve debouncer iptalli geri gezinmeyi doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "arama_paket1b.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Bütçe Özeti"), (2, "Teknik Plan")],
                    paragraphs=["Bütçe ve bütçe planı 2026 plan onaylandı."],
                    tables=[[["Kalem", "Bütçe"], ["Sunucu", "1000"]]],
                    comments=[("Ali", "Bütçe notu doğrulandı")],
                    media_files={"image1.png": _make_png_bytes((25, 130, 210))},
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "arama_paket1b.docx"})
                root.update()

                dlg.search_var.set("bütçe")
                dlg.perform_search()
                all_count = len(dlg._search_matches)
                self.assertEqual(all_count, 5)

                dlg.search_scope_var.set("Başlıklar")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 1)

                dlg.search_scope_var.set("Tablolar")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 1)

                dlg.search_scope_var.set("Dipnot & Yorumlar")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 1)

                dlg.search_scope_var.set("Tümü")
                dlg.search_var.set("Bütçe")
                dlg.toggle_search_option("case_sensitive")
                self.assertEqual(len(dlg._search_matches), 4)
                dlg.toggle_search_option("case_sensitive")

                dlg.search_var.set("plan")
                dlg.toggle_search_option("whole_word")
                self.assertEqual(len(dlg._search_matches), 2)
                dlg.toggle_search_option("whole_word")

                dlg.search_var.set(r"\d{4}")
                dlg.toggle_search_option("use_regex")
                self.assertEqual(len(dlg._search_matches), 2)

                dlg.search_var.set("[bozuk")
                dlg.perform_search()
                self.assertEqual(dlg._search_matches, [])
                self.assertIn("Regex", str(dlg.search_count_lbl.cget("text")))
                dlg.toggle_search_option("use_regex")

                dlg.search_var.set("butce")
                dlg.toggle_search_option("turkish_insensitive")
                self.assertEqual(len(dlg._search_matches), 5)

                dlg._search_debouncer.schedule("docx_search", 500, lambda: None)
                dlg.find_prev()
                self.assertNotIn("docx_search", dlg._search_debouncer._jobs)
                self.assertEqual(dlg._search_idx, len(dlg._search_matches) - 1)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_results_drawer_lists_headings_snippets_and_jumps_on_select(self):
        """Sonuç çekmecesinin başlık/bağlam özetlerini gösterdiğini, satır seçimiyle atladığını ve Esc ile kapandığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "cekmece_test.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Bütçe Özeti"), (2, "Genel Değerlendirme")],
                    paragraphs=["İlk paragrafta bütçe kalemleri yer alır.", "İkinci bölümde bütçe kapatıldı."],
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "cekmece_test.docx"})
                root.update()

                dlg.search_var.set("bütçe")
                dlg.perform_search()
                self.assertGreaterEqual(len(dlg._search_matches), 3)

                dlg.toggle_search_drawer(show=True)
                self.assertTrue(dlg._search_drawer_visible)
                rows = dlg.search_drawer_tree.get_children()
                self.assertEqual(len(rows), len(dlg._search_matches))
                first_vals = dlg.search_drawer_tree.item(rows[0], "values")
                self.assertIn("Bütçe Özeti", str(first_vals[1]))
                self.assertIn("«", str(first_vals[2]))

                dlg.search_drawer_tree.selection_set(rows[1])
                dlg._on_drawer_match_selected()
                self.assertEqual(dlg._search_idx, 1)
                self.assertEqual(str(dlg.search_count_lbl.cget("text")), f"2/{len(dlg._search_matches)}")

                res = dlg._on_search_escape()
                self.assertEqual(res, "break")
                self.assertEqual(dlg.search_var.get(), "")
                self.assertFalse(dlg._search_drawer_visible)
                self.assertEqual(dlg._search_matches, [])

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_src_feed_bridge_transfers_regex_case_whole_word_to_docx_viewer(self):
        """Gelişmiş Arama köprüsünün Aa/\\b/Regex ve Boolean seçeneklerini Word okuyucuya eksiksiz aktardığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "kopru_test.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Proje Takvimi")],
                    paragraphs=["Bütçe onay süreci 2026 yılında tamamlandı.", "bütçe 2025 arşive kaldırıldı."],
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "kopru_test.docx"})
                root.update()

                ok = apply_search_highlight_to_editor(
                    dlg,
                    {"query": r"Bütçe.*2026", "use_regex": True, "case_sensitive": True, "whole_word": False},
                )
                self.assertTrue(ok)
                self.assertTrue(dlg.search_use_regex)
                self.assertTrue(dlg.search_case_sensitive)
                self.assertFalse(dlg.search_whole_word)
                self.assertEqual(len(dlg._search_matches), 1)
                self.assertEqual(str(dlg.regex_btn.cget("fg_color")), "#1f538d")
                self.assertEqual(str(dlg.case_btn.cget("fg_color")), "#1f538d")

                ok_bool = apply_search_highlight_to_editor(
                    dlg,
                    {"query": "onay AND tamamlandı", "use_regex": False, "case_sensitive": False, "whole_word": False},
                )
                self.assertTrue(ok_bool)
                self.assertTrue(dlg.search_use_regex)
                self.assertGreaterEqual(len(dlg._search_matches), 1)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_turkish_search_and_drawer_sync_do_not_freeze_event_loop(self):
        """Türkçe İ/ı araması ve sonuç çekmecesi seçim senkronizasyonunun olay döngüsünü kilitlemediğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "cizim_kilit_test.docx")
                _create_test_docx(
                    docx_path,
                    headings=[(1, "Projeler")],
                    paragraphs=["3D Grafik Çizimi burada anlatılır.", "Çizim Modülü tamamlandı."],
                )

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "cizim_kilit_test.docx"})
                root.update()

                dlg.search_var.set("cizim")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 0)

                dlg.toggle_search_option("turkish_insensitive")
                self.assertEqual(len(dlg._search_matches), 2)

                dlg.toggle_search_drawer(show=True)
                with mock.patch.object(dlg, "_highlight_current_match", wraps=dlg._highlight_current_match) as m_hl:
                    for _ in range(15):
                        root.update()
                    self.assertEqual(m_hl.call_count, 0)

                    rows = dlg.search_drawer_tree.get_children()
                    dlg.search_drawer_tree.selection_set(rows[1])
                    for _ in range(10):
                        root.update()
                    self.assertEqual(dlg._search_idx, 1)
                    self.assertEqual(m_hl.call_count, 1)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
