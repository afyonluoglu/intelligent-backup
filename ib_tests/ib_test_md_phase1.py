import os
import tempfile
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_ui.viewers.ib_md_ops_mixin import compute_md_smart_enter, strip_markdown_inline_formatting


class TestMarkdownEditorPhase1(unittest.TestCase):
    """MD Editör Faz 1: Üst menü, Yeni/Aç, Bul-Değiştir (Ctrl+H), satır işlemleri, akıllı Enter/Tab, toggle ve görünüm testleri."""

    def test_menubar_new_document_and_open_markdown_file(self):
        """Üst menü çubuğunun moda göre güncellendiğini, Ctrl+N yeni belge ve Ctrl+O dosya açma akışlarını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            md1 = os.path.join(tmp_dir, "first.md")
            md2 = os.path.join(tmp_dir, "second.md")
            with open(md1, "w", encoding="utf-8") as fh:
                fh.write("# Birinci\nIcerik 1\n")
            with open(md2, "w", encoding="utf-8") as fh:
                fh.write("# Ikinci\nIcerik 2\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, md1)
                dlg.update()

                def _menu_labels():
                    end = dlg.menubar.index("end")
                    return [dlg.menubar.entrycget(i, "label") for i in range(end + 1)] if end is not None else []

                # Salt-okunur modda Biçim ve Ekle gizli
                ro_labels = _menu_labels()
                self.assertIn("Dosya", ro_labels)
                self.assertIn("Düzen", ro_labels)
                self.assertNotIn("Biçim", ro_labels)
                self.assertNotIn("Ekle", ro_labels)

                # Düzenleme modunda Biçim ve Ekle görünür
                dlg.set_read_only(False)
                dlg.update()
                ed_labels = _menu_labels()
                self.assertIn("Biçim", ed_labels)
                self.assertIn("Ekle", ed_labels)

                # Kirli durumda Yeni Belge iptal edilirse içerik korunur; Hayır ile sıfırlanır
                dlg.doc_text.insert("end", "\nEk satir")
                dlg._on_text_modified()
                self.assertTrue(dlg.is_dirty)

                with patch("ib_ui.viewers.ib_md_menu_mixin.messagebox.askyesnocancel", return_value=None):
                    dlg.new_document()
                self.assertEqual(os.path.normpath(dlg.file_path), os.path.normpath(md1))

                with patch("ib_ui.viewers.ib_md_menu_mixin.messagebox.askyesnocancel", return_value=False):
                    dlg.new_document()
                self.assertEqual(dlg.file_path, "")
                self.assertEqual(dlg.source_context, "local")
                self.assertEqual(dlg.get_content(), "")
                self.assertFalse(dlg.read_only)
                self.assertFalse(dlg.is_dirty)
                self.assertEqual(dlg.save_btn.cget("text"), "Kaydet")
                self.assertNotIn("Veritabanı", dlg.title())
                self.assertNotIn("Veritabanı", dlg.status_lbl.cget("text"))

                # Adsız yeni belgede Kaydet (Ctrl+S) dosya kaydetme diyaloğunu açıp diske kaydeder
                new_saved = os.path.join(tmp_dir, "yeni_belgem.md")
                dlg.doc_text.insert("1.0", "# Yeni icerik")
                dlg._on_text_modified()
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.filedialog.asksaveasfilename", return_value=new_saved):
                    self.assertTrue(dlg.save_document())
                self.assertEqual(os.path.normpath(dlg.file_path), os.path.normpath(new_saved))
                self.assertIn("yeni_belgem.md", dlg.title())
                with open(new_saved, "r", encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), "# Yeni icerik")

                # Toolbarda A+ / A- düğmeleri olmamalı ve Ctrl+MouseWheel yazı tipini büyütüp küçültmeli
                toolbar_texts = [
                    w.cget("text") for w in dlg.save_btn.master.winfo_children()
                    if isinstance(w, ctk.CTkButton)
                ]
                self.assertNotIn("A+", toolbar_texts)
                self.assertNotIn("A-", toolbar_texts)
                start_sz = dlg.base_size
                ev_up = type("_Ev", (), {"delta": 120})()
                ev_dn = type("_Ev", (), {"delta": -120})()
                self.assertEqual(dlg._on_ctrl_mousewheel(ev_up), "break")
                self.assertEqual(dlg.base_size, min(22, start_sz + 1))
                self.assertEqual(dlg._on_ctrl_mousewheel(ev_dn), "break")
                self.assertEqual(dlg.base_size, start_sz)

                # Dosyadan Aç (Ctrl+O)
                with patch("ib_ui.viewers.ib_md_menu_mixin.filedialog.askopenfilename", return_value=md2):
                    dlg.open_markdown_file()
                self.assertEqual(os.path.normpath(dlg.file_path), os.path.normpath(md2))
                self.assertIn("Icerik 2", dlg.get_content())
                dlg.destroy()

                # Gerçek DB oturumunda 'DB Kaydet' görünür; Yeni Boş Belge ve Dosyadan Aç menüde gizlenir
                db_dlg = MarkdownViewerDialog(
                    root, content="# Yedek Notu", document_title="Yedek #1",
                    source_context="database", on_save_callback=lambda _t: True, read_only=False,
                )
                db_dlg.update()
                self.assertEqual(db_dlg.save_btn.cget("text"), "DB Kaydet")
                db_file_items = [
                    db_dlg.file_menu.entrycget(i, "label")
                    for i in range((db_dlg.file_menu.index("end") or -1) + 1)
                    if db_dlg.file_menu.type(i) == "command"
                ]
                self.assertNotIn("🆕 Yeni Boş Belge", db_file_items)
                self.assertNotIn("📂 Dosyadan Aç / İçe Aktar...", db_file_items)
                self.assertEqual(db_dlg.new_document(), "break")
                self.assertEqual(db_dlg.source_context, "database")
                db_dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_find_replace_options_regex_and_single_undo(self):
        """Bul/Değiştir çubuğu (Aa, \\b, Regex), hatalı regex koruması, tek Undo bloğunda Tümünü Değiştir ve Esc davranışını doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="Alpha alpha alphabet\nALPHA beta\n", read_only=False)
            dlg.update()

            dlg.toggle_replace_bar(show=True)
            self.assertTrue(dlg.replace_bar_visible)

            # Varsayılan: büyük/küçük harf duyarsız -> 4 eşleşme
            dlg.search_var.set("alpha")
            dlg.perform_search()
            self.assertEqual(len(dlg._search_matches), 4)

            # Aa (case-sensitive) -> 2 eşleşme ("alpha", "alphabet")
            dlg.toggle_search_option("case_sensitive")
            self.assertEqual(len(dlg._search_matches), 2)

            # \b (tam kelime) -> 1 eşleşme ("alpha")
            dlg.toggle_search_option("whole_word")
            self.assertEqual(len(dlg._search_matches), 1)

            # Regex modu ve hatalı regex güvenliği
            dlg.toggle_search_option("whole_word")
            dlg.toggle_search_option("case_sensitive")
            dlg.toggle_search_option("use_regex")
            dlg.search_var.set("[bozuk")
            dlg.perform_search()
            self.assertEqual(dlg._search_matches, [])
            self.assertEqual(dlg.search_count_lbl.cget("text"), "Regex!")

            # Tümünü Değiştir + tek Undo ile geri alma
            dlg.search_var.set(r"\balpha\b")
            dlg.replace_var.set("OMEGA")
            replaced = dlg.replace_all_matches()
            self.assertEqual(replaced, 3)
            self.assertIn("OMEGA OMEGA alphabet\nOMEGA beta", dlg.get_content())

            dlg.undo_edit()
            self.assertEqual(dlg.doc_text.get("1.0", "end-1c"), "Alpha alpha alphabet\nALPHA beta\n")

            # Esc önce Değiştir çubuğunu kapatır, pencereyi kapatmaz
            dlg._on_escape_key()
            self.assertFalse(dlg.replace_bar_visible)
            self.assertTrue(dlg.winfo_exists())

            # İkinci Esc aramayı temizler, pencereyi kapatmaz
            dlg._on_escape_key()
            self.assertEqual(dlg.search_var.get(), "")
            self.assertTrue(dlg.winfo_exists())
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_line_navigation_and_manipulation_ops(self):
        """Satıra Git (Ctrl+G), satır çoğaltma (Ctrl+D), yukarı/aşağı taşıma (Alt+Up/Down) ve satır silmeyi (Ctrl+Shift+K) doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="Satir 1\nSatir 2\nSatir 3", read_only=False)
            dlg.update()

            with patch("ib_ui.viewers.ib_md_ops_mixin.simpledialog.askinteger", return_value=2):
                dlg.goto_line_dialog()
            self.assertEqual(dlg.doc_text.index("insert"), "2.0")

            # Satır 2'yi çoğalt
            dlg.duplicate_selection_or_line()
            self.assertEqual(dlg.get_content(), "Satir 1\nSatir 2\nSatir 2\nSatir 3")

            # Satır 3'teki kopyayı sil
            dlg.doc_text.mark_set("insert", "3.0")
            dlg.delete_current_line()
            self.assertEqual(dlg.get_content(), "Satir 1\nSatir 2\nSatir 3")

            # Satır 2'yi yukarı taşı -> Satır 1 olur
            dlg.doc_text.mark_set("insert", "2.0")
            dlg.move_lines_vertical(-1)
            self.assertEqual(dlg.get_content(), "Satir 2\nSatir 1\nSatir 3")

            # Satır 1'i aşağı taşı -> eski sıraya döner
            dlg.doc_text.mark_set("insert", "1.0")
            dlg.move_lines_vertical(1)
            self.assertEqual(dlg.get_content(), "Satir 1\nSatir 2\nSatir 3")
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_smart_enter_and_tab_dedent(self):
        """Akıllı Enter (madde/görev/numaralı/alıntı devamı ve sonlandırma) ile Tab/Shift+Tab girintilemesini doğrular."""
        self.assertEqual(compute_md_smart_enter("- Madde"), ("continue", "- "))
        self.assertEqual(compute_md_smart_enter("- "), ("clear_line", ""))
        self.assertEqual(compute_md_smart_enter("  - [x] Tamam"), ("continue", "  - [ ] "))
        self.assertEqual(compute_md_smart_enter("- [ ] "), ("clear_line", ""))
        self.assertEqual(compute_md_smart_enter("3. Ucuncu"), ("continue", "4. "))
        self.assertEqual(compute_md_smart_enter("3. "), ("clear_line", ""))
        self.assertEqual(compute_md_smart_enter("> Alinti"), ("continue", "> "))
        self.assertEqual(compute_md_smart_enter("> "), ("clear_line", ""))
        self.assertEqual(compute_md_smart_enter("Duz metin"), ("normal", ""))

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="1. Ilk madde", read_only=False)
            dlg.update()
            dlg.doc_text.mark_set("insert", "1.end")
            dlg._on_smart_enter()
            self.assertEqual(dlg.get_content(), "1. Ilk madde\n2. ")

            # Boş '2. ' satırında tekrar Enter listeyi bitirir
            dlg._on_smart_enter()
            self.assertEqual(dlg.get_content(), "1. Ilk madde\n")

            # Tab / Shift+Tab çoklu satır girinti
            dlg.set_content("- A\n- B", mark_clean=True)
            dlg.doc_text.tag_add("sel", "1.0", "2.end")
            dlg.indent_selection_or_line()
            self.assertEqual(dlg.get_content(), "  - A\n  - B")
            dlg.dedent_selection_or_line()
            self.assertEqual(dlg.get_content(), "- A\n- B")
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_smart_wrap_toggle_headings_clear_format_and_view_ops(self):
        """Akıllı biçim aç/kapat (toggle), H1–H6/başlık kaldırma, biçim temizleme, Word Wrap ve yazı tipi sıfırlamayı doğrular."""
        self.assertEqual(
            strip_markdown_inline_formatting("**kalın** *italik* ~~ciz~~ `kod` <u>alti</u> <span style='color:red'>renk</span>"),
            "kalın italik ciz kod alti renk",
        )

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="kelime\nBaslik satiri", read_only=False)
            dlg.update()

            # Akıllı toggle: kelime -> **kelime** -> ***kelime*** -> **kelime** -> kelime
            dlg.doc_text.tag_add("sel", "1.0", "1.6")
            dlg.md_wrap_selection("**", "**")
            self.assertEqual(dlg.doc_text.get("1.0", "1.end"), "**kelime**")
            dlg.md_wrap_selection("*", "*")
            self.assertEqual(dlg.doc_text.get("1.0", "1.end"), "***kelime***")
            dlg.md_wrap_selection("*", "*")
            self.assertEqual(dlg.doc_text.get("1.0", "1.end"), "**kelime**")
            dlg.md_wrap_selection("**", "**")
            self.assertEqual(dlg.doc_text.get("1.0", "1.end"), "kelime")

            # Başlık seviyesi H2 -> H4 -> H4 tekrar (kaldır) -> H1 -> 0 (kaldır)
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.mark_set("insert", "2.0")
            dlg.md_set_heading_level(2)
            self.assertEqual(dlg.doc_text.get("2.0", "2.end"), "## Baslik satiri")
            dlg.md_set_heading_level(4)
            self.assertEqual(dlg.doc_text.get("2.0", "2.end"), "#### Baslik satiri")
            dlg.md_set_heading_level(4)
            self.assertEqual(dlg.doc_text.get("2.0", "2.end"), "Baslik satiri")
            dlg.md_set_heading_level(1)
            dlg.md_set_heading_level(0)
            self.assertEqual(dlg.doc_text.get("2.0", "2.end"), "Baslik satiri")

            # Biçim temizleme
            dlg.doc_text.delete("1.0", "1.end")
            dlg.doc_text.insert("1.0", "**bold** `code` ~~del~~")
            dlg.doc_text.tag_add("sel", "1.0", "1.end")
            dlg.md_clear_formatting()
            self.assertEqual(dlg.doc_text.get("1.0", "1.end"), "bold code del")

            # Word Wrap (Alt+Z) ve Yazı Tipi Sıfırla (Ctrl+0)
            self.assertTrue(dlg.wrap_enabled)
            dlg.toggle_wrap()
            self.assertFalse(dlg.wrap_enabled)
            self.assertEqual(dlg.doc_text.cget("wrap"), "none")
            dlg.change_font_size(4)
            self.assertGreater(dlg.base_size, 12)
            dlg.reset_font_size()
            self.assertEqual(dlg.base_size, 12)
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_f3_navigation_in_search_entry_does_not_reset_match_index(self):
        """Arama kutusu odaktayken F3/Shift+F3/Enter bırakıldığında perform_search() ile 1/N konumuna sıfırlanmadığını doğrular."""
        sample_md = (
            "# Mimari\n\n"
            "- Analiz motoru (`ib_backup_engine.py`) dosyaları tarar.\n"
            "- Dosya ağacı: `ib_backup_engine.py` ana motor.\n\n"
            "### [ib_backup_engine.py](ib_backup_engine.py)\n"
        )
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content=sample_md, read_only=True)
            dlg.update()

            dlg.search_var.set("ib_backup_engine.py")
            dlg.perform_search()
            self.assertEqual(len(dlg._search_matches), 3)
            self.assertEqual(dlg._search_idx, 0)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "1/3")

            ev_f3 = type("_Ev", (), {"keysym": "F3"})()
            ev_shift = type("_Ev", (), {"keysym": "Shift_L"})()
            ev_ret = type("_Ev", (), {"keysym": "Return"})()
            ev_copy = type("_Ev", (), {"keysym": "c"})()
            ev_bs = type("_Ev", (), {"keysym": "BackSpace"})()

            scheduled = []
            sched_cb = lambda cb: scheduled.append(cb)

            # 1 -> 2 (F3 bas + bırak)
            dlg.find_next()
            dlg._on_search_entry_key_release(ev_f3, sched_cb)
            self.assertEqual(scheduled, [])
            self.assertEqual(dlg._search_idx, 1)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "2/3")

            # 2 -> 3 (F3 bas + bırak)
            dlg.find_next()
            dlg._on_search_entry_key_release(ev_f3, sched_cb)
            self.assertEqual(scheduled, [])
            self.assertEqual(dlg._search_idx, 2)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "3/3")

            # 3 -> 2 (Shift+F3) ve metni değiştirmeyen tuş (Ctrl+C -> 'c') indeksi korumalı
            dlg.find_prev()
            dlg._on_search_entry_key_release(ev_f3, sched_cb)
            dlg._on_search_entry_key_release(ev_shift, sched_cb)
            dlg._on_search_entry_key_release(ev_copy, sched_cb)
            self.assertEqual(scheduled, [])
            self.assertEqual(dlg._search_idx, 1)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "2/3")

            # Enter ile 2 -> 3 ve tekrar Enter ile 3 -> 1 döngüsü
            dlg.find_next()
            dlg._on_search_entry_key_release(ev_ret, sched_cb)
            self.assertEqual(scheduled, [])
            self.assertEqual(dlg._search_idx, 2)
            dlg.find_next()
            dlg._on_search_entry_key_release(ev_ret, sched_cb)
            self.assertEqual(dlg._search_idx, 0)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "1/3")

            # Gerçek metin değişikliğinde arama zamanlanmalı; F3 hemen basılırsa bekleyen zamanlayıcı iptal edilip yenilenmeli
            dlg.search_var.set("motor")
            dlg._on_search_entry_key_release(ev_bs, sched_cb)
            self.assertEqual(len(scheduled), 1)
            dlg._md_search_debouncer.schedule("md_search", 500, dlg.perform_search)
            self.assertIn("md_search", dlg._md_search_debouncer._jobs)
            dlg.find_next()
            self.assertNotIn("md_search", dlg._md_search_debouncer._jobs)
            self.assertEqual(len(dlg._search_matches), 2)
            self.assertEqual(dlg._search_idx, 0)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "1/2")
            dlg.find_next()
            self.assertEqual(dlg._search_idx, 1)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "2/2")
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_header_info_label_width_is_capped_and_tooltip_keeps_full_text(self):
        """header_info_lbl genişliğinin sabit üst sınırda kaldığını, uzun metnin '...' ile kısaltıldığını ve tooltip'te tam bilginin korunduğunu doğrular."""
        long_title = "cok_uzun_bir_yedekleme_raporu_ve_aciklama_belgesi.md"
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(
                root,
                content="satir\n" * 12345,
                document_title=long_title,
                item_data={"size": "1,245.67 KB"},
                read_only=True,
            )
            dlg.update()

            self.assertEqual(dlg.header_info_box.cget("width"), dlg.HEADER_INFO_MAX_WIDTH)
            self.assertFalse(dlg.header_info_box.pack_propagate())
            shown = dlg.header_info_lbl.cget("text")
            self.assertTrue(shown.endswith("..."))
            self.assertLessEqual(dlg._header_info_font.measure(shown), dlg.HEADER_INFO_MAX_WIDTH)
            self.assertIn(long_title, dlg._header_info_tooltip.description)
            self.assertIn("1,245.67 KB", dlg._header_info_tooltip.description)
            dlg.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
