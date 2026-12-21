"""Word (.docx) okuyucu için 7 başlıklı düzenli üst menü çubuğu (Dosya | Düzen | Görünüm | Git | Araçlar | Dışa Aktar | Yardım) Mixin'i."""

import tkinter as tk
from tkinter import Menu


class DocxMenuMixin:
    """DocxViewerDialog için MarkdownViewerDialog deseninde düzenli üst menü çubuğu kurar."""

    def _select_all_doc_text(self, _event=None) -> str:
        """Belge metin alanındaki tüm içeriği seçer."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is not None:
            try:
                doc_text.tag_add("sel", "1.0", "end-1c")
                doc_text.focus_set()
                if hasattr(self, "_on_doc_selection_changed"):
                    self._on_doc_selection_changed()
            except tk.TclError:
                pass
        return "break"

    def _copy_selected_doc_text(self, _event=None) -> str:
        """Seçili metni (yoksa tüm belgeyi) düz metin olarak panoya kopyalar."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return "break"
        try:
            sel = doc_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel = ""
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="📋 Seçili metin panoya kopyalandı.")
        elif hasattr(self, "_copy_full_text_to_clipboard"):
            self._copy_full_text_to_clipboard("Belge metni panoya kopyalandı.")
        return "break"

    def _build_docx_menubar(self) -> None:
        """7 düzenli üst menüyü oluşturur ve pencereye bağlar (Hariç: Başka Word Aç, TXT, PDF)."""
        menu_cfg = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 13),
        }
        self.menubar = Menu(self, tearoff=0)

        # 1. Dosya
        self.file_menu = Menu(self.menubar, **menu_cfg)
        self.file_menu.add_command(label="Diskten Yenile", accelerator="F5", command=self.reload_document_from_disk)
        self.file_menu.add_command(label="Bulunduğu Klasörü Aç", command=self.open_containing_folder)
        self.file_menu.add_command(label="Microsoft Word ile Aç", command=self._open_in_external_word)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Yazdır...", accelerator="Ctrl+P", command=self.print_document)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Kapat", accelerator="Ctrl+W", command=self.destroy)
        self.menubar.add_cascade(label="Dosya", menu=self.file_menu)

        # 2. Düzen
        self.edit_menu = Menu(self.menubar, **menu_cfg)
        self.edit_menu.add_command(label="Seçili Metni Kopyala", accelerator="Ctrl+C", command=self._copy_selected_doc_text)
        self.edit_menu.add_command(label="Biçimli Kopyala (Word / HTML)", accelerator="Ctrl+Shift+C", command=self.copy_rich_html)
        self.edit_menu.add_command(
            label="Tüm Metni Kopyala",
            command=lambda: self._copy_full_text_to_clipboard("Belge metni panoya kopyalandı."),
        )
        self.edit_menu.add_command(label="Tümünü Seç", accelerator="Ctrl+A", command=self._select_all_doc_text)
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="Belgede Bul...", accelerator="Ctrl+F", command=self._focus_search)
        self.edit_menu.add_command(label="Sonraki Eşleşme", accelerator="F3", command=self.find_next)
        self.edit_menu.add_command(label="Önceki Eşleşme", accelerator="Shift+F3", command=self.find_prev)
        self.menubar.add_cascade(label="Düzen", menu=self.edit_menu)

        # 3. Görünüm
        self.view_menu = Menu(self.menubar, **menu_cfg)
        self.view_menu.add_command(
            label="Gezinme Panelini Aç / Gizle", accelerator="Ctrl+Shift+O", command=self._toggle_toc_sidebar
        )
        self.view_menu.add_command(label="Sayfa Düzeni (A4 ↔ Akışkan)", command=self.toggle_page_layout)
        self.theme_submenu = Menu(self.view_menu, **menu_cfg)
        self.theme_submenu.add_command(label="Beyaz Kağıt", command=lambda: self.set_reading_theme("white"))
        self.theme_submenu.add_command(label="Sepya", command=lambda: self.set_reading_theme("sepia"))
        self.theme_submenu.add_command(label="Gece Modu", command=lambda: self.set_reading_theme("dark"))
        self.view_menu.add_cascade(label="Okuma Teması", menu=self.theme_submenu)
        self.view_menu.add_command(label="Odak Modu", accelerator="F10", command=self.toggle_focus_mode)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="Yakınlaştır", accelerator="Ctrl++", command=self.zoom_in)
        self.view_menu.add_command(label="Uzaklaştır", accelerator="Ctrl+-", command=self.zoom_out)
        self.view_menu.add_command(label="Yakınlaştırmayı Sıfırla (%100)", accelerator="Ctrl+0", command=self.reset_zoom)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="Revizyonları Göster / Gizle", command=self.toggle_revisions_mode)
        self.menubar.add_cascade(label="Görünüm", menu=self.view_menu)

        # 4. Git
        self.go_menu = Menu(self.menubar, **menu_cfg)
        self.go_menu.add_command(label="Hızlı Atla...", accelerator="Ctrl+G", command=self.open_quick_jump_palette)
        self.go_menu.add_separator()
        self.go_menu.add_command(label="Yer İmi Ekle / Kaldır", accelerator="Ctrl+B", command=self.toggle_bookmark_at_current_line)
        self.go_menu.add_command(label="Sonraki Yer İmi", accelerator="F2", command=self.jump_to_next_bookmark)
        self.go_menu.add_command(label="Önceki Yer İmi", accelerator="Shift+F2", command=self.jump_to_prev_bookmark)
        self.go_menu.add_separator()
        self.go_menu.add_command(label="Başlıklar Sekmesi", command=lambda: self.switch_sidebar_tab("headings"))
        self.go_menu.add_command(label="Tablolar Sekmesi", command=lambda: self.switch_sidebar_tab("tables"))
        self.go_menu.add_command(label="Görseller Sekmesi", command=lambda: self.switch_sidebar_tab("media"))
        self.go_menu.add_command(label="Notlar Sekmesi", command=lambda: self.switch_sidebar_tab("notes"))
        self.menubar.add_cascade(label="Git", menu=self.go_menu)

        # 5. Araçlar
        self.tools_menu = Menu(self.menubar, **menu_cfg)
        self.tools_menu.add_command(label="Belge Özellikleri ve Teknik Denetçi...", command=self.open_docx_inspector)
        self.tools_menu.add_command(label="Tüm Gömülü Görselleri Klasöre Çıkar...", command=self.extract_all_embedded_media)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label="Yedek Sürümler ve Karşılaştır...", command=self.open_version_history_picker)
        self.tools_menu.add_command(
            label="Diskten Başka .docx ile Karşılaştır (Dahili)...",
            command=lambda: self.compare_with_disk_docx(use_word_com=False),
        )
        self.tools_menu.add_command(
            label="Diskten Başka .docx ile Karşılaştır (MS Word)...",
            command=lambda: self.compare_with_disk_docx(use_word_com=True),
        )
        self.menubar.add_cascade(label="Araçlar", menu=self.tools_menu)

        # 6. Dışa Aktar (Hariç: Düz Metin TXT ve PDF)
        self.export_menu = Menu(self.menubar, **menu_cfg)
        self.export_menu.add_command(
            label="HTML Olarak Dışa Aktar (Çevrimdışı / Base64)...", command=self.export_document_as_html
        )
        self.export_menu.add_command(
            label="Markdown (.md) Olarak Dışa Aktar...", command=self.export_document_as_markdown
        )
        self.menubar.add_cascade(label="Dışa Aktar", menu=self.export_menu)

        # 7. Yardım
        self.help_menu = Menu(self.menubar, **menu_cfg)
        self.help_menu.add_command(label="Klavye Kısayolları ve İpuçları", accelerator="F1", command=self.show_docx_shortcuts_info)
        self.menubar.add_cascade(label="Yardım", menu=self.help_menu)

        self.configure(menu=self.menubar)
