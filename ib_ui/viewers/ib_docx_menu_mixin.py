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

    def _get_menu_manager(self):
        """Word okuyucu penceresi için bağlı MenuManager örneğini döndürür."""
        from ib_core.ib_menu_manager import get_menu_manager

        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            return mgr
        parent = getattr(self, "app_ref", None) or getattr(self, "master", None)
        mgr = getattr(parent, "menu_manager", None) or getattr(
            getattr(parent, "app_ref", None), "menu_manager", None
        )
        if mgr is None:
            mgr = get_menu_manager(db=getattr(self, "db", None))
        self.menu_manager = mgr
        return mgr

    def _bind_docx_toolbar_widgets(self) -> None:
        """Word okuyucu araç çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = self._get_menu_manager()
        bindings = (
            ("docx.view.toc", "toc_btn"),
            ("docx.file.reload", "reload_btn"),
            ("docx.help.shortcuts", "help_btn"),
            ("docx.view.page_layout", "_layout_btn"),
            ("docx.view.focus", "_focus_btn"),
            ("docx.file.open_word", "word_open_btn"),
            ("docx.file.open_folder", "folder_btn"),
            ("docx.edit.copy_all", "copy_btn"),
            ("docx.view.zoom_in", "zoom_in_btn"),
            ("docx.view.zoom_reset", "zoom_reset_btn"),
            ("docx.view.zoom_out", "zoom_out_btn"),
            ("docx.go.quick_jump", "_quick_jump_btn"),
            ("docx.go.bookmark_toggle", "_bookmark_btn"),
            ("docx.file.close", "close_btn"),
        )
        for item_id, attr_name in bindings:
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget)

    def _build_docx_menubar(self) -> None:
        """7 düzenli üst menüyü MenuBuilder üzerinden oluşturur ve pencereye bağlar (Hariç: Başka Word Aç, TXT, PDF)."""
        from ib_core.ib_menu_catalog_viewers import register_docx_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_docx_viewer_catalog(mgr.catalog)
        menubar, groups = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_menubar(
            self, "docx_viewer", theme_dict=get_theme(), attach_to_window=True
        )
        self.menubar = menubar
        self.file_menu = groups.get("Dosya")
        self.edit_menu = groups.get("Düzen")
        self.view_menu = groups.get("Görünüm")
        self.go_menu = groups.get("Git")
        self.tools_menu = groups.get("Araçlar")
        self.export_menu = groups.get("Dışa Aktar")
        self.help_menu = groups.get("Yardım")

    def refresh_dynamic_menus(self) -> None:
        """Kullanım modu veya görünüm ayarı değiştiğinde açık Word okuyucu penceresini canlı yeniler."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._build_docx_menubar()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            mgr.toolbar_binder.apply_to_window(self, mgr.is_enabled)

    def _bind_shortcuts(self) -> None:
        """Pencere içi arama, TOC, yenileme, yardım, fare/klavye yakınlaştırma ve kapatma kısayollarını ShortcutGuard ile bağlar."""
        mgr = self._get_menu_manager()

        def _gbind(seqs, item_id, cb):
            mgr.bind_guarded(self, seqs, item_id, cb)

        self.bind("<FocusIn>", self._on_window_focus_in)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<Escape>", lambda _e: self._on_search_escape())

        _gbind(("<Control-f>", "<Control-F>"), "docx.edit.find", lambda _e: self._focus_search())
        _gbind(("<Control-w>", "<Control-W>"), "docx.file.close", lambda _e: self.destroy())
        _gbind(("<Control-r>", "<Control-R>", "<F5>"), "docx.file.reload", self.reload_document_from_disk)
        _gbind("<F1>", "docx.help.shortcuts", self.show_docx_shortcuts_info)
        _gbind(("<Control-Shift-o>", "<Control-Shift-O>"), "docx.view.toc", lambda _e: self._toggle_toc_sidebar())
        _gbind(("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"), "docx.view.zoom_in", self.zoom_in)
        _gbind(("<Control-minus>", "<Control-KP_Subtract>"), "docx.view.zoom_out", self.zoom_out)
        _gbind(("<Control-0>", "<Control-KP_0>"), "docx.view.zoom_reset", self.reset_zoom)
        _gbind("<F3>", "docx.edit.find_next", lambda _e: self.find_next())
        _gbind("<Shift-F3>", "docx.edit.find_prev", lambda _e: self.find_prev())
        _gbind(("<Control-b>", "<Control-B>"), "docx.go.bookmark_toggle", self.toggle_bookmark_at_current_line)
        _gbind("<F2>", "docx.go.bookmark_next", self.jump_to_next_bookmark)
        _gbind("<Shift-F2>", "docx.go.bookmark_prev", self.jump_to_prev_bookmark)
        _gbind(("<Control-g>", "<Control-G>"), "docx.go.quick_jump", self.open_quick_jump_palette)
        _gbind("<F10>", "docx.view.focus", lambda _e: (self.toggle_focus_mode(), "break")[1])
        self._bind_docx_export_shortcuts()
