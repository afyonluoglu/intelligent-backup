import os
import re
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_ui.viewers.ib_md_productivity import convert_markdown_to_html
from ib_ui.viewers.ib_md_insert_mixin import (
    build_markdown_table,
    build_shields_badge_markdown,
    compute_next_footnote_number,
    find_hex_color_at_cursor_or_selection,
    normalize_hex_color_for_picker,
    resolve_safe_relative_image_path,
    toggle_checklist_line,
)


class TestMarkdownEditorPhase3(unittest.TestCase):
    """MD Editör Faz 3: Uyarı kutuları, görev listesi, ek biçimler, renkli metin, kod dili, tablo/görsel, dipnot, emoji/rozet ve tarih damgası testleri."""

    def test_callouts_checklist_and_extended_text_styles(self):
        """Uyarı kutuları, görev listesi geçişi, üstü/altı çizili, alt/üst simge ve renkli metin işlevlerini doğrular."""
        self.assertEqual(toggle_checklist_line("Gorev"), "- [ ] Gorev")
        self.assertEqual(toggle_checklist_line("- [ ] Gorev"), "- [x] Gorev")
        self.assertEqual(toggle_checklist_line("  - [x] Tamam"), "  - [ ] Tamam")

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="Satir A\nSatir B\nkelime", read_only=False)
            dlg.update()

            # Çoklu satır görev listesi ekle ve tamamla
            dlg.doc_text.tag_add("sel", "1.0", "2.end")
            dlg.md_toggle_checklist()
            self.assertEqual(dlg.doc_text.get("1.0", "2.end"), "- [ ] Satir A\n- [ ] Satir B")
            dlg.doc_text.tag_add("sel", "1.0", "2.end")
            dlg.md_toggle_checklist()
            self.assertEqual(dlg.doc_text.get("1.0", "2.end"), "- [x] Satir A\n- [x] Satir B")

            # Üstü çizili, altı çizili, alt/üst simge + akıllı toggle
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.tag_add("sel", "3.0", "3.6")
            dlg.md_wrap_selection("~~", "~~")
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), "~~kelime~~")
            dlg.md_wrap_selection("~~", "~~")
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), "kelime")

            dlg.md_wrap_selection("<u>", "</u>")
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), "<u>kelime</u>")
            dlg.md_wrap_selection("<u>", "</u>")
            dlg.md_wrap_selection("<sub>", "</sub>")
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), "<sub>kelime</sub>")
            dlg.md_wrap_selection("<sub>", "</sub>")
            dlg.md_wrap_selection("<sup>", "</sup>")
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), "<sup>kelime</sup>")

            # Renkli metin (colorchooser mock)
            dlg.doc_text.delete("3.0", "3.end")
            dlg.doc_text.insert("3.0", "vurgulu")
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.tag_add("sel", "3.0", "3.7")
            with patch("ib_ui.viewers.ib_md_insert_mixin.colorchooser.askcolor", return_value=((255, 85, 0), "#ff5500")):
                dlg.md_insert_colored_text()
            self.assertEqual(dlg.doc_text.get("3.0", "3.end"), '<span style="color:#ff5500">vurgulu</span>')

            # Uyarı kutusu (WARNING)
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.mark_set("insert", "end")
            dlg.md_insert_callout("WARNING")
            self.assertIn("> [!WARNING]\n> Açıklama metni", dlg.get_content())
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_code_lang_table_builder_and_image_boundary_security(self):
        """Dil seçimli kod bloğu, hizalamalı tablo üretici ve base_dir görsel yolu güvenliğini doğrular."""
        tbl_c = build_markdown_table(2, 3, "center")
        self.assertIn("| Sütun 1 | Sütun 2 | Sütun 3 |", tbl_c)
        self.assertIn("| :---: | :---: | :---: |", tbl_c)
        self.assertIn("| Değer 2.3 |", tbl_c)
        self.assertIn("| ---: | ---: |", build_markdown_table(1, 2, "right"))

        with tempfile.TemporaryDirectory() as tmp_dir:
            doc_dir = os.path.join(tmp_dir, "Docs")
            img_dir = os.path.join(doc_dir, "assets")
            os.makedirs(img_dir, exist_ok=True)
            doc_p = os.path.join(doc_dir, "guide.md")
            safe_img = os.path.join(img_dir, "diagram.png")
            outside_img = os.path.join(tmp_dir, "secret.png")
            for p in (doc_p, safe_img, outside_img):
                with open(p, "wb") as fh:
                    fh.write(b"x")

            self.assertEqual(resolve_safe_relative_image_path(safe_img, doc_dir), ("assets/diagram.png", True))
            self.assertEqual(resolve_safe_relative_image_path(outside_img, doc_dir), (None, False))

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, doc_p, read_only=False)
                dlg.update()

                dlg.md_insert_code_block_lang("sql")
                self.assertIn("```sql\n# kod\n```", dlg.get_content())

                dlg.doc_text.mark_set("insert", "end")
                dlg.md_insert_image(image_path=safe_img)
                self.assertIn("![diagram](assets/diagram.png)", dlg.get_content())

                before_outside = dlg.get_content()
                with patch("ib_ui.viewers.ib_md_insert_mixin.messagebox.showwarning") as m_warn:
                    dlg.md_insert_image(image_path=outside_img)
                m_warn.assert_called_once()
                self.assertEqual(dlg.get_content(), before_outside)
                dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_footnotes_emoji_badge_and_timestamp(self):
        """Otomatik artan dipnot, emoji kısayolu, shields.io rozet üretimi ve F5 tarih-saat damgasını doğrular."""
        self.assertEqual(compute_next_footnote_number("Metin"), 1)
        self.assertEqual(compute_next_footnote_number("A [^1] ve B [^4]"), 5)
        badge = build_shields_badge_markdown("Durum", "Hazir", "#2e7d32")
        self.assertIn("https://img.shields.io/badge/Durum-Hazir-2e7d32", badge)

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="Baslangic metni ", read_only=False)
            dlg.update()
            dlg.doc_text.mark_set("insert", "1.end")

            dlg.md_insert_footnote(note_text="Birinci kaynak")
            dlg.doc_text.mark_set("insert", "1.end")
            dlg.md_insert_footnote(note_text="Ikinci kaynak")
            txt = dlg.get_content()
            self.assertIn("[^1]", txt)
            self.assertIn("[^1]: Birinci kaynak", txt)
            self.assertIn("[^2]", txt)
            self.assertIn("[^2]: Ikinci kaynak", txt)

            dlg.doc_text.mark_set("insert", "end")
            dlg.md_insert_emoji(":rocket:")
            dlg.md_insert_badge("Build", "OK", "1f538d")
            dlg.md_insert_timestamp()
            final_txt = dlg.get_content()
            self.assertIn(":rocket:", final_txt)
            self.assertIn("https://img.shields.io/badge/Build-OK-1f538d", final_txt)
            self.assertRegex(final_txt, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}")
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_smart_hex_color_in_place_update_and_editor_highlighting(self):
        """Mevcut #hex kodunda imleç/kısmi seçim/tam seçimle renk güncellemeyi ve editörde kendi font rengiyle vurgulamayı doğrular."""
        line = '> JSON <span style="color:#ffc600">veri</span> ve #000000'
        idx_hex = line.index("#ffc600")
        self.assertEqual(normalize_hex_color_for_picker("#fc0"), "#ffcc00")
        # 1. İmleç renk kodunun içinde (ortasında ve sınırlarında)
        self.assertEqual(find_hex_color_at_cursor_or_selection(line, idx_hex + 3), (idx_hex, idx_hex + 7, "#ffc600"))
        self.assertEqual(find_hex_color_at_cursor_or_selection(line, idx_hex), (idx_hex, idx_hex + 7, "#ffc600"))
        self.assertEqual(find_hex_color_at_cursor_or_selection(line, idx_hex + 7), (idx_hex, idx_hex + 7, "#ffc600"))
        # 2. Kısmi seçim (sadece "c60") ve kapsayan seçim ('"color:#ffc600">')
        self.assertEqual(find_hex_color_at_cursor_or_selection(line, idx_hex + 6, idx_hex + 3, idx_hex + 6), (idx_hex, idx_hex + 7, "#ffc600"))
        self.assertEqual(find_hex_color_at_cursor_or_selection(line, idx_hex + 8, line.index('"color:'), idx_hex + 9), (idx_hex, idx_hex + 7, "#ffc600"))
        # 3. Renk koduna dokunmayan normal metin seçimi -> None
        idx_veri = line.index("veri")
        self.assertIsNone(find_hex_color_at_cursor_or_selection(line, idx_veri + 2, idx_veri, idx_veri + 4))

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content=line, read_only=False)
            dlg.update()
            dlg._apply_raw_md_highlight_now()

            # Editörde #ffc600 kendi renginde, #000000 ise okunabilir açık zeminli siyah fontla vurgulanmalı
            self.assertIn("md_syn_hex_ffc600", dlg.doc_text.tag_names(f"1.{idx_hex + 2}"))
            self.assertEqual(str(dlg.doc_text.tag_cget("md_syn_hex_ffc600", "foreground")).lower(), "#ffc600")
            self.assertEqual(str(dlg.doc_text.tag_cget("md_syn_hex_ffc600", "background")), "")

            idx_blk = line.index("#000000")
            self.assertIn("md_syn_hex_000000", dlg.doc_text.tag_names(f"1.{idx_blk + 2}"))
            self.assertEqual(str(dlg.doc_text.tag_cget("md_syn_hex_000000", "foreground")).lower(), "#000000")
            self.assertNotEqual(str(dlg.doc_text.tag_cget("md_syn_hex_000000", "background")), "")

            # A. İmleç #ffc600 içindeyken renk seçici initialcolor="#ffc600" ile açılıp yerinde güncellenmeli
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.mark_set("insert", f"1.{idx_hex + 4}")
            with patch(
                "ib_ui.viewers.ib_md_insert_mixin.colorchooser.askcolor",
                return_value=((34, 197, 94), "#22c55e"),
            ) as m_ask:
                dlg.md_insert_colored_text()
            self.assertEqual(m_ask.call_args.kwargs.get("initialcolor"), "#ffc600")
            self.assertIn('<span style="color:#22c55e">veri</span>', dlg.doc_text.get("1.0", "1.end"))
            self.assertIn("md_syn_hex_22c55e", dlg.doc_text.tag_names(f"1.{idx_hex + 2}"))

            # B. Kısmi seçim ('"color:#22c55e">') ile renk değiştirme (ekran görüntüsü senaryosu)
            cur_line = dlg.doc_text.get("1.0", "1.end")
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.tag_add("sel", f"1.{cur_line.index('color:')}", f"1.{cur_line.index('>veri') + 1}")
            with patch(
                "ib_ui.viewers.ib_md_insert_mixin.colorchooser.askcolor",
                return_value=((56, 189, 248), "#38bdf8"),
            ) as m_ask2:
                dlg.md_insert_colored_text()
            self.assertEqual(m_ask2.call_args.kwargs.get("initialcolor"), "#22c55e")
            self.assertIn('<span style="color:#38bdf8">veri</span>', dlg.doc_text.get("1.0", "1.end"))

            # C. Renk kodu dışındaki normal metin seçiliyken klasik yeni <span> sarma korunmalı
            cur_line2 = dlg.doc_text.get("1.0", "1.end")
            v_pos = cur_line2.index("veri")
            dlg.doc_text.tag_remove("sel", "1.0", "end")
            dlg.doc_text.tag_add("sel", f"1.{v_pos}", f"1.{v_pos + 4}")
            with patch(
                "ib_ui.viewers.ib_md_insert_mixin.colorchooser.askcolor",
                return_value=((244, 63, 94), "#f43f5e"),
            ):
                dlg.md_insert_colored_text()
            self.assertIn('<span style="color:#f43f5e">veri</span>', dlg.doc_text.get("1.0", "1.end"))
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_wildcard_stars_do_not_break_colored_spans_or_inline_italics(self):
        """Dosya maskelerindeki yıldızların renkli <span> etiketlerini bölmediğini ve normal italik/kalını koruduğunu doğrular."""
        md_sample = (
            "> [!NOTE]\n"
            "> t*.docx gibi başında isim şartı da olan bir ifadede hepsini birden *.* yapıyordu.\n"
            ">\n"
            '> Şimdi artık maske kutusunda <span style="color:#ffe1b0">t*.docx</span> '
            'yazılıyken program baştaki t* ("t ile başlasın") şartınızı koruyacak ve '
            'kutuyu <span style="color:#ffe1b0"> t*.*</span> yapacaktır. '
            "Klasör seçerseniz t* kalacak, *.docx maskelerde *.* olacaktır.\n\n"
            "Normal *italik*, **kalın**, _altçizgi_ ve ib_src_dialog.py."
        )
        root = ctk.CTk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            render_markdown_to_text(tb, md_sample)
            rendered = tb.get("1.0", "end-1c")

            self.assertNotIn("<span", rendered)
            self.assertNotIn("</span>", rendered)
            self.assertIn("t*.docx", rendered)
            self.assertIn("t*.*", rendered)
            self.assertIn('t* ("t ile başlasın")', rendered)
            self.assertIn("*.docx", rendered)
            self.assertIn("*.*", rendered)
            self.assertIn("ib_src_dialog.py", rendered)

            ffe1b0_texts = []
            for tname in tb.tag_names():
                if tname.startswith("md_dyn_") and tb.tag_cget(tname, "foreground") == "#ffe1b0":
                    ranges = tb.tag_ranges(tname)
                    for idx_r in range(0, len(ranges), 2):
                        ffe1b0_texts.append(tb.get(ranges[idx_r], ranges[idx_r + 1]))
            self.assertEqual(ffe1b0_texts, ["t*.docx", " t*.*"])

            italic_texts = [
                tb.get(tb.tag_ranges("md_italic")[i], tb.tag_ranges("md_italic")[i + 1])
                for i in range(0, len(tb.tag_ranges("md_italic")), 2)
            ]
            self.assertEqual(italic_texts, ["italik", "altçizgi"])
            bold_texts = [
                tb.get(tb.tag_ranges("md_bold")[i], tb.tag_ranges("md_bold")[i + 1])
                for i in range(0, len(tb.tag_ranges("md_bold")), 2)
            ]
            self.assertEqual(bold_texts, ["kalın"])
            tb.destroy()
        finally:
            destroy_tk_root(root)

        html_out = convert_markdown_to_html(md_sample)
        self.assertIn('<span style="color:#ffe1b0">t*.docx</span>', html_out)
        self.assertIn('<span style="color:#ffe1b0"> t*.*</span>', html_out)
        self.assertIn("<em>italik</em>", html_out)
        self.assertIn("<strong>kalın</strong>", html_out)


if __name__ == "__main__":
    unittest.main()
