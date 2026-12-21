import os
import tempfile
import unittest
import customtkinter as ctk

from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog


class TestMarkdownEditorPhase2(unittest.TestCase):
    """MD Editör Faz 2: Ham MD sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme testleri."""

    def test_raw_markdown_syntax_highlighting_tags(self):
        """Düzenleme modunda başlık, kalın, italik, üstü çizili, kod, kod bloğu, alıntı, uyarı, bağlantı ve görev listesi renklerini doğrular."""
        sample_md = (
            "# Ana Baslik\n"
            "## Alt Baslik\n"
            "Metin **kalin** *italik* ~~ciz~~ `kod` [link](https://example.com)\n"
            "> Normal alinti\n"
            "> [!WARNING] Dikkat mesaji\n"
            "- [ ] Yapilacak\n"
            "- [x] Tamamlandi\n"
            "- Normal madde\n"
            "```python\n"
            "**kod_ici_kalin_olmamali**\n"
            "```\n"
        )
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content=sample_md, read_only=False)
            dlg.update()

            for tag in (
                "md_syn_h1", "md_syn_h2", "md_syn_bold", "md_syn_italic",
                "md_syn_strike", "md_syn_code", "md_syn_link", "md_syn_quote",
                "md_syn_alert", "md_syn_check_todo", "md_syn_check_done",
                "md_syn_list", "md_syn_fence",
            ):
                self.assertGreater(len(dlg.doc_text.tag_ranges(tag)), 0, f"Eksik sözdizimi etiketi: {tag}")

            # Kod bloğu içindeki **...** metni md_syn_bold değil md_syn_fence olmalı
            fence_line_tags = dlg.doc_text.tag_names("10.2")
            self.assertIn("md_syn_fence", fence_line_tags)
            self.assertNotIn("md_syn_bold", fence_line_tags)
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_gutter_line_numbers_visibility_sync_and_toggle(self):
        """Satır numaralarının salt-okunurda gizli, düzenleme modunda dinamik güncel ve toggle ile açılıp kapanabilir olduğunu doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="Satir 1\nSatir 2\nSatir 3", read_only=True)
            dlg.update()
            self.assertFalse(dlg.gutter.winfo_ismapped())

            dlg.set_read_only(False)
            dlg.update()
            self.assertTrue(dlg.gutter.winfo_ismapped())
            self.assertEqual(dlg.gutter.get("1.0", "end-1c"), "1\n2\n3")

            dlg.doc_text.insert("end", "\nSatir 4\nSatir 5")
            dlg._on_text_modified()
            dlg.update()
            self.assertEqual(dlg.gutter.get("1.0", "end-1c"), "1\n2\n3\n4\n5")

            # Gutter kapat / aç
            dlg.toggle_md_gutter()
            dlg.update()
            self.assertFalse(dlg.gutter_visible)
            self.assertFalse(dlg.gutter.winfo_ismapped())

            dlg.toggle_md_gutter()
            dlg.update()
            self.assertTrue(dlg.gutter_visible)
            self.assertTrue(dlg.gutter.winfo_ismapped())
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_split_preview_live_render_and_protected_guard(self):
        """Bölünmüş Canlı Önizleme (Split View) açma/güncelleme/kapatma davranışını ve korumalı bağlam engelini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ver_dir = os.path.join(tmp_dir, "_ib_versions", "P1", "2026-11-27_S1")
            os.makedirs(ver_dir, exist_ok=True)
            ver_md = os.path.join(ver_dir, "ver.md")
            with open(ver_md, "w", encoding="utf-8") as fh:
                fh.write("# Surum\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, content="# Baslangic\n**onemli**", read_only=True)
                dlg.update()
                self.assertFalse(dlg.split_preview_visible)
                self.assertEqual(len(dlg.editor_paned.panes()), 1)

                # Önizlemedeyken Bölünmüş'e tıklamak düzenleme moduna geçip sağ paneli açar
                dlg.toggle_split_preview()
                dlg.update()
                self.assertFalse(dlg.read_only)
                self.assertTrue(dlg.split_preview_visible)
                self.assertEqual(len(dlg.editor_paned.panes()), 2)
                self.assertGreater(len(dlg.split_preview_text.tag_ranges("md_h1")), 0)
                self.assertGreater(len(dlg.split_preview_text.tag_ranges("md_bold")), 0)

                # Editörde metin eklenince canlı önizleme güncellenir
                dlg.doc_text.insert("end", "\n## Canli Eklendi\n")
                dlg._on_text_modified()
                dlg.refresh_split_preview_now()
                self.assertIn("Canli Eklendi", dlg.split_preview_text.get("1.0", "end-1c"))
                self.assertGreater(len(dlg.split_preview_text.tag_ranges("md_h2")), 0)

                # Önizleme moduna dönünce Split View otomatik kapanır
                dlg.set_read_only(True)
                dlg.update()
                self.assertFalse(dlg.split_preview_visible)
                self.assertEqual(len(dlg.editor_paned.panes()), 1)
                dlg.destroy()

                # Korumalı sürüm dosyasında Split View düzenleme açılmaz
                dlg_prot = MarkdownViewerDialog(root, ver_md)
                dlg_prot.update()
                dlg_prot.toggle_split_preview(show=True)
                self.assertTrue(dlg_prot.read_only)
                self.assertFalse(dlg_prot.split_preview_visible)
                dlg_prot.destroy()
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
