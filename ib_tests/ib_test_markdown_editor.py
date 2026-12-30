import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_core import ib_safety_utils
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_markdown_editor_mixin import detect_md_source_context
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_ui.viewers.ib_md_productivity import convert_markdown_to_html
from ib_ui.viewers.ib_md_tools_mixin import apply_raw_markdown_syntax_highlighting


class TestMarkdownEditorDialog(unittest.TestCase):
    """MarkdownViewerDialog düzenleme modu, dosya kaydı, veritabanı içeriği/geri-çağırımı ve korumalı bağlam testleri."""

    def test_file_mode_edit_preview_save_and_line_endings(self):
        """Yerel .md dosyasında düzenleme, MD biçimlendirme, önizlemede kirli durum koruma, CRLF ile kayıt ve dış değişiklik algılamayı doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = os.path.join(tmp_dir, "readme.md")
            copy_path = os.path.join(tmp_dir, "readme_as.md")
            with open(md_path, "wb") as fh:
                fh.write(b"# Baslik\r\nIlk satir\r\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, md_path)
                dlg.update()
                self.assertEqual(dlg.source_context, "local")
                self.assertFalse(dlg.is_protected_context)
                self.assertTrue(dlg.read_only)
                self.assertFalse(dlg.is_dirty)

                # TOC aç/kapat (doc_wrap niteliği hatasız çalışmalı)
                dlg.toggle_toc()
                self.assertFalse(dlg.toc_visible)
                dlg.toggle_toc()
                self.assertTrue(dlg.toc_visible)

                # Düzenleme moduna geç
                dlg.set_read_only(False)
                dlg.update()
                self.assertFalse(dlg.read_only)
                self.assertEqual(dlg.doc_text.cget("state"), "normal")
                self.assertEqual(len(dlg._toc_entries), 1)

                # Metin ekle + MD biçimlendirme yardımcıları
                dlg.doc_text.mark_set("insert", "end")
                dlg.md_prefix_lines("## ")
                dlg.doc_text.insert("end", "Alt Baslik\n")
                dlg.md_wrap_selection("**", "**", "vurgu")
                dlg.md_insert_table()
                dlg._on_text_modified()

                self.assertTrue(dlg.is_dirty)
                self.assertIn("* readme.md", dlg.title())
                self.assertIn("**vurgu**", dlg.get_content())
                self.assertIn("| Sütun 1 | Sütun 2 |", dlg.get_content())

                # Önizlemeye geçiş kaydedilmemiş içeriği ve is_dirty durumunu korur
                dlg.set_read_only(True)
                dlg.update()
                self.assertTrue(dlg.read_only)
                self.assertTrue(dlg.is_dirty)
                self.assertIn("vurgu", dlg.get_content())

                # Kaydet: CRLF satır sonunu korur ve dirty sıfırlanır
                self.assertTrue(dlg.save_document())
                self.assertFalse(dlg.is_dirty)
                self.assertTrue(dlg.was_saved)
                with open(md_path, "rb") as fh:
                    raw_saved = fh.read()
                self.assertIn(b"\r\n", raw_saved)
                self.assertIn(b"**vurgu**", raw_saved)

                # Dış değişiklik algılama ve yeniden yükleme
                with open(md_path, "wb") as fh:
                    fh.write(b"# Disardan Guncellendi\r\n")
                os.utime(md_path, (dlg._disk_mtime + 10, dlg._disk_mtime + 10))
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.messagebox.askyesno", return_value=True) as m_ext:
                    res = dlg.check_external_change(for_save=False)
                self.assertEqual(res, "reloaded")
                m_ext.assert_called_once()
                self.assertIn("Disardan Guncellendi", dlg.get_content())

                # Farklı Kaydet yeni yerel dosya yoluna geçer
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.filedialog.asksaveasfilename", return_value=copy_path):
                    self.assertTrue(dlg.save_file_as())
                self.assertEqual(os.path.normpath(dlg.file_path), os.path.normpath(copy_path))
                self.assertTrue(os.path.isfile(copy_path))
                dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_database_mode_load_edit_callback_and_export_to_file(self):
        """Veritabanı içeriğiyle açılan pencerenin düzenleme, dosyaya aktarım ve DB geri-çağırım kaydını doğru yürüttüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            export_path = os.path.join(tmp_dir, "db_note.md")
            saved_payloads = []
            allow_save = {"ok": False}

            def _db_save_cb(new_md):
                if not allow_save["ok"]:
                    return False
                saved_payloads.append(new_md)
                return True

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(
                    root,
                    content="# DB Notu\nIlk icerik\n",
                    document_title="Not #42",
                    on_save_callback=_db_save_cb,
                )
                dlg.update()
                self.assertEqual(dlg.source_context, "database")
                self.assertEqual(dlg.file_path, "")
                self.assertTrue(dlg.read_only)
                self.assertEqual(dlg.get_content(), "# DB Notu\nIlk icerik\n")

                # Düzenleme moduna geçip içeriği değiştir
                dlg.on_edit_mode_button_click()
                self.assertFalse(dlg.read_only)
                dlg.doc_text.insert("end", "\n- Yeni madde\n")
                dlg._on_text_modified()
                self.assertTrue(dlg.is_dirty)

                # Mevcut içeriği .md dosyasına dışa aktar; DB bağlamı bozulmamalı
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.filedialog.asksaveasfilename", return_value=export_path):
                    self.assertTrue(dlg.save_file_as())
                self.assertTrue(os.path.isfile(export_path))
                self.assertEqual(dlg.source_context, "database")
                self.assertEqual(dlg.file_path, "")
                with open(export_path, "r", encoding="utf-8") as fh:
                    self.assertIn("- Yeni madde", fh.read())

                # DB callback False döndürürse dirty korunur
                self.assertFalse(dlg.save_document())
                self.assertTrue(dlg.is_dirty)
                self.assertEqual(saved_payloads, [])

                # DB callback True döndürürse düzenlenen içerik programa sunulur
                allow_save["ok"] = True
                self.assertTrue(dlg.save_document())
                self.assertFalse(dlg.is_dirty)
                self.assertTrue(dlg.was_saved)
                self.assertEqual(len(saved_payloads), 1)
                self.assertIn("- Yeni madde", saved_payloads[0])
                self.assertEqual(dlg.saved_content, saved_payloads[0])

                # Programdan yeni içerik yükleme (set_content)
                dlg.set_content("# Guncel DB\nTaze veri", mark_clean=True)
                self.assertFalse(dlg.is_dirty)
                self.assertEqual(dlg.get_content(), "# Guncel DB\nTaze veri")
                dlg.destroy()

                # Boş DB içeriği doğrudan düzenleme modunda açılır
                dlg_empty = MarkdownViewerDialog(root, content="", document_title="Yeni Not")
                dlg_empty.update()
                self.assertEqual(dlg_empty.source_context, "database")
                self.assertFalse(dlg_empty.read_only)
                dlg_empty.destroy()
            finally:
                destroy_tk_root(root)

    def test_protected_context_and_dirty_close_prompt(self):
        """_ib_versions ve MTP geçici yollarında korumalı salt-okunur modu, farklı kaydet-düzenle ve kirli kapatma onayını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ver_dir = os.path.join(tmp_dir, "_ib_versions", "P1", "2026-11-27_S1")
            sess_dir = os.path.join(tmp_dir, "mtp_preview")
            os.makedirs(ver_dir, exist_ok=True)
            os.makedirs(sess_dir, exist_ok=True)

            ver_md = os.path.join(ver_dir, "old.md")
            mtp_md = os.path.join(sess_dir, "phone.md")
            local_copy = os.path.join(tmp_dir, "editable_copy.md")
            for p in (ver_md, mtp_md):
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write("# Korunan Belge\n")

            with patch.object(ib_safety_utils, "_SESSION_PREVIEW_DIR", sess_dir):
                self.assertEqual(detect_md_source_context(mtp_md), "mtp_temp")
                self.assertEqual(detect_md_source_context(ver_md), "backup_version")
                self.assertEqual(detect_md_source_context(None, has_memory_content=True), "database")

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, ver_md)
                dlg.update()
                self.assertEqual(dlg.source_context, "backup_version")
                self.assertTrue(dlg.is_protected_context)
                self.assertTrue(dlg.read_only)
                dlg.set_read_only(False)
                self.assertTrue(dlg.read_only)

                # Farklı kaydet ve düzenle: yerel kopyaya geçer ve edit modu açılır
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.filedialog.asksaveasfilename", return_value=local_copy):
                    self.assertTrue(dlg.save_copy_and_edit())
                self.assertFalse(dlg.is_protected_context)
                self.assertEqual(dlg.source_context, "local")
                self.assertFalse(dlg.read_only)

                # Kirli durumda kapatma onayı: İptal açık tutar, Evet kaydedip kapatır
                dlg.doc_text.insert("end", "\nSon ekleme\n")
                dlg._on_text_modified()
                self.assertTrue(dlg.is_dirty)
                with patch("ib_ui.viewers.ib_markdown_editor_mixin.messagebox.askyesnocancel", return_value=None):
                    dlg._on_close()
                self.assertTrue(dlg.winfo_exists())

                with patch("ib_ui.viewers.ib_markdown_editor_mixin.messagebox.askyesnocancel", return_value=True):
                    dlg._on_close()
                self.assertFalse(dlg.winfo_exists())
                with open(local_copy, "r", encoding="utf-8") as fh:
                    self.assertIn("Son ekleme", fh.read())
            finally:
                destroy_tk_root(root)

    def test_table_with_inline_code_image_syntax_renders_as_grid_table(self):
        """Tablo hücresinde backtick içi görsel sözdizimi (`![alt](yol)`) geçse bile normal grid tablonun çizildiğini, saf görsel tablosunun galeri modunu koruduğunu ve ham vurguda backtick içi bağın etkilenmediğini doğrular."""
        md_text_table = (
            "| # | Islev | Durum |\n"
            "|---|---|---|\n"
            "| 1 | Normal satir | [x] |\n"
            "| 2 | Gorsel Ekle (`![alt](goreli_yol)`) — aciklama | [x] |\n"
            "| 3 | Son satir | [x] |\n"
        )
        md_gallery_table = (
            "| Ekran 1 | Ekran 2 |\n"
            "|---|---|\n"
            "| ![Ana](a.png) | ![Ayar](b.png) |\n"
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = ctk.CTk()
            root.withdraw()
            try:
                tb = ctk.CTkTextbox(root)
                with patch("ib_ui.viewers.ib_markdown_renderer._render_image_gallery_row") as m_gal:
                    render_markdown_to_text(tb, md_text_table, base_dir=tmp_dir)
                m_gal.assert_not_called()
                inner_tb = tb._textbox
                embedded_frames = [
                    inner_tb.nametowidget(w_name)
                    for w_name in inner_tb.window_names()
                ]
                self.assertEqual(len(embedded_frames), 1)
                cell_texts = [w.cget("text") for w in embedded_frames[0].winfo_children()]
                self.assertIn("Normal satir", cell_texts)
                self.assertIn("Son satir", cell_texts)
                self.assertTrue(any("![alt](goreli_yol)" in t for t in cell_texts))

                # Saf görsel tablosu yine galeri satırı olarak çizilmeli
                tb_gal = ctk.CTkTextbox(root)
                with patch("ib_ui.viewers.ib_markdown_renderer._render_image_gallery_row") as m_gal2:
                    render_markdown_to_text(tb_gal, md_gallery_table, base_dir=tmp_dir)
                m_gal2.assert_called_once()
                self.assertEqual(len(m_gal2.call_args.args[1]), 2)

                # Ham editör sözdizimi vurgusunda backtick içi ![alt](goreli_yol) link değil code olmalı
                raw_tb = ctk.CTkTextbox(root)
                raw_line = "Gorsel Ekle (`![alt](goreli_yol)`)"
                raw_tb.insert("1.0", raw_line)
                apply_raw_markdown_syntax_highlighting(raw_tb._textbox)
                inner_idx = f"1.{raw_line.index('![alt]') + 2}"
                tags_at_code = raw_tb._textbox.tag_names(inner_idx)
                self.assertIn("md_syn_code", tags_at_code)
                self.assertNotIn("md_syn_link", tags_at_code)
            finally:
                destroy_tk_root(root)

    def test_md_toolbar_rich_tooltips_and_group_separators(self):
        """MD Editör biçimlendirme çubuğundaki 24 düğmenin zengin ipuçlarına ve 5 dikey grup ayırıcısına sahip olduğunu, tooltip açma/kapamanın hatasız çalıştığını doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="# Baslik\nMetin", read_only=False)
            dlg.update()

            self.assertEqual(len(dlg._format_bar_tooltips), 24)
            self.assertEqual(len(dlg._format_bar_separators), 5)
            for tip in dlg._format_bar_tooltips:
                self.assertTrue(tip.title)
                self.assertTrue(tip.description)
                self.assertTrue(tip.example)

            # Örnek bir ipucunu anında açıp sabit font boyutunu, arka plan rengini, tekil pencere kuralını ve otomatik kapanmayı doğrula
            from ib_ui.explorer.ib_window_utils import TOOLTIP_BG_COLOR, TOOLTIP_FONT_SIZE, WidgetTooltip
            self.assertIsInstance(TOOLTIP_FONT_SIZE, int)
            self.assertGreaterEqual(TOOLTIP_FONT_SIZE, 8)
            footnote_tip = next(t for t in dlg._format_bar_tooltips if "Dipnot" in t.title)
            table_tip = next(t for t in dlg._format_bar_tooltips if "Tablo" in t.title)
            tw1 = footnote_tip.show_now()
            self.assertIsNotNone(tw1)
            self.assertTrue(tw1.winfo_exists())
            card_frame = tw1.winfo_children()[0]
            self.assertEqual(str(card_frame.cget("bg")).lower(), TOOLTIP_BG_COLOR.lower())
            labels = []
            stack = list(tw1.winfo_children())
            while stack:
                w = stack.pop()
                if isinstance(w, tk.Label):
                    labels.append(w)
                stack.extend(w.winfo_children())
            self.assertGreaterEqual(len(labels), 3)
            for lbl in labels:
                self.assertIn(str(TOOLTIP_FONT_SIZE), str(lbl.cget("font")))

            # İkinci bir ipucu açıldığında ilkinin otomatik kapandığını (tekil kural) doğrula
            tw2 = table_tip.show_now()
            self.assertIsNone(footnote_tip._tip_win)
            self.assertFalse(tw1.winfo_exists())
            self.assertTrue(tw2.winfo_exists())
            self.assertIs(WidgetTooltip._active_tooltip, table_tip)

            # İmleç düğme dışındayken gecikmeli gösterimin açılmadığını ve watchdog'un açık ipucunu kapattığını doğrula
            with patch.object(footnote_tip, "_is_pointer_inside_widget", return_value=False):
                footnote_tip._show_if_hovered()
                self.assertIsNone(footnote_tip._tip_win)
            with patch.object(table_tip, "_is_pointer_inside_widget", return_value=False):
                table_tip._watch_pointer()
                self.assertIsNone(table_tip._tip_win)
            self.assertIsNone(WidgetTooltip._active_tooltip)

            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_inline_html_tags_bold_italic_code_br_and_nested_sub_render_cleanly(self):
        """Satır içi HTML etiketlerinin (<b>, <strong>, <i>, <em>, <del>, <code>, <kbd>, <br/>, iç içe <sub>) hem ön izlemede hem HTML dışa aktarımda düzgün işlendiğini ve backtick içi HTML'in ham kod kaldığını doğrular."""
        from PIL import Image

        md_doc = (
            '<div align="center">\n'
            '  <img src="shot.png" width="92%" alt="Önizleme" /><br/>\n'
            '  <b>Geniş Ön İzleme (<code>Ctrl+Shift+Q</code>) &amp; Test</b><br/>\n'
            '  <sub>Alt satır (<i>italik</i> ve <code>F1</code>)</sub>\n'
            '</div>\n\n'
            '<strong>kalın</strong> <em>eğik</em> <del>silik</del> <kbd>Esc</kbd> '
            '<code>_ib_versions</code> Satır 1<br/>Satır 2 `<b>ham</b>` `<br/>`\n'
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            Image.new("RGB", (32, 16), color=(30, 120, 200)).save(os.path.join(tmp_dir, "shot.png"))
            root = ctk.CTk()
            root.withdraw()
            try:
                tb = ctk.CTkTextbox(root)
                render_markdown_to_text(tb, md_doc, base_dir=tmp_dir, img_max_w=420)
                inner_tb = tb._textbox
                rendered = inner_tb.get("1.0", "end-1c")

                def _tag_text(tag_name):
                    rngs = inner_tb.tag_ranges(tag_name)
                    return "".join(inner_tb.get(rngs[i], rngs[i + 1]) for i in range(0, len(rngs), 2))

                self.assertGreaterEqual(len(inner_tb.image_names()), 1)
                self.assertNotIn("<b>Geniş", rendered)
                self.assertNotIn("<strong>", rendered)
                self.assertNotIn("<em>", rendered)
                self.assertNotIn("<del>", rendered)
                self.assertNotIn("<code>", rendered)
                self.assertNotIn("<kbd>", rendered)
                self.assertNotIn("<sub>", rendered)
                self.assertNotIn("&amp;", rendered)
                self.assertIn("& Test", rendered)
                self.assertIn("Satır 1\nSatır 2", rendered)

                bold_txt = _tag_text("md_bold")
                italic_txt = _tag_text("md_italic")
                strike_txt = _tag_text("md_strike")
                code_txt = _tag_text("md_code_inline")
                sub_txt = _tag_text("md_sub")
                center_txt = _tag_text("md_center")

                self.assertIn("Geniş Ön İzleme", bold_txt)
                self.assertIn("kalın", bold_txt)
                self.assertIn("italik", italic_txt)
                self.assertIn("eğik", italic_txt)
                self.assertIn("silik", strike_txt)
                self.assertIn("Ctrl+Shift+Q", code_txt)
                self.assertIn("F1", code_txt)
                self.assertIn("Esc", code_txt)
                self.assertIn("_ib_versions", code_txt)
                self.assertIn("<b>ham</b>", code_txt)
                self.assertIn("<br/>", code_txt)
                self.assertIn("Alt satır", sub_txt)
                self.assertIn("Geniş Ön İzleme", center_txt)

                html_out = convert_markdown_to_html(md_doc, title="Test", base_dir=tmp_dir)
                self.assertIn("<b>", html_out)
                self.assertIn("<code>Ctrl+Shift+Q</code>", html_out)
                self.assertIn("<i>italik</i>", html_out)
                self.assertIn("<code>_ib_versions</code>", html_out)
                self.assertIn("<kbd>Esc</kbd>", html_out)
                self.assertIn("<br>", html_out)
                self.assertIn("<code>&lt;b&gt;ham&lt;/b&gt;</code>", html_out)
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
