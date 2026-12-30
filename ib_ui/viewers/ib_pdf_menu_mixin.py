"""PDF okuyucu (PdfViewerDialog) için üst menü çubuğu, kısayollar, ESC koruması ve ipuçları Mixin'i."""

import tkinter as tk
from tkinter import Menu, messagebox

from ib_ui.explorer.ib_window_utils import attach_tooltip


class PdfViewerMenuMixin:
    """PdfViewerDialog için Dosya, Görünüm, Git ve Yardım menü çubuğunu ve kısayollarını kurar."""

    def _get_menu_manager(self):
        """PDF okuyucu penceresi için bağlı MenuManager örneğini döndürür."""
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

    def _is_pdf_toolbar_item_visible(self, item_id: str) -> bool:
        """Kapı 1 (düzen koşulu) AND Kapı 2 (kullanım modu yetkisi) ile PDF toolbar görünürlüğünü belirler."""
        if item_id == "pdf.view.cover_single" and getattr(self, "_layout_mode", "continuous") != "two_page":
            return False
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None and not mgr.is_enabled(item_id):
            return False
        return True

    def _bind_pdf_toolbar_widgets(self) -> None:
        """PDF okuyucu araç çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = self._get_menu_manager()
        bindings = (
            ("pdf.view.sidebar", "sidebar_btn"),
            ("pdf.file.reload", "reload_btn"),
            ("pdf.view.cover_single", "cover_btn"),
            ("pdf.view.rot_doc_left", "rot_left_btn"),
            ("pdf.view.rot_doc_right", "rot_right_btn"),
            ("pdf.edit.tool_select", "tool_select_btn"),
            ("pdf.edit.tool_pan", "tool_pan_btn"),
            ("pdf.edit.tool_snapshot", "tool_snap_btn"),
            ("pdf.go.prev_page", "prev_page_btn"),
            ("pdf.go.next_page", "next_page_btn"),
            ("pdf.file.open_external", "external_btn"),
            ("pdf.file.open_folder", "folder_btn"),
            ("pdf.view.zoom_in", "zoom_in_btn"),
            ("pdf.view.zoom_reset", "zoom_reset_btn"),
            ("pdf.view.zoom_out", "zoom_out_btn"),
            ("pdf.view.fit_page", "fit_page_btn"),
            ("pdf.view.fit_width", "fit_width_btn"),
            ("pdf.edit.find_prev", "search_prev_btn"),
            ("pdf.edit.find_next", "search_next_btn"),
            ("pdf.go.nav_back", "nav_back_btn"),
            ("pdf.go.nav_forward", "nav_fwd_btn"),
            ("pdf.edit.search_drawer", "search_drawer_btn"),
            ("pdf.tools.versions", "_version_badge_btn"),
        )
        for item_id, attr_name in bindings:
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget)

    def _build_menubar(self) -> None:
        """Üst menü çubuğunu MenuBuilder üzerinden oluşturur."""
        from ib_core.ib_menu_catalog_viewers import register_pdf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_pdf_viewer_catalog(mgr.catalog)
        menubar, groups = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_menubar(
            self, "pdf_viewer", theme_dict=get_theme(), attach_to_window=True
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
        """Kullanım modu veya görünüm ayarı değiştiğinde açık PDF okuyucu penceresini canlı yeniler."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._build_menubar()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            mgr.toolbar_binder.apply_to_window(self, self._is_pdf_toolbar_item_visible)

    def _copy_pdf_image_bytes(self, png_bytes: bytes) -> None:
        """Yakalanan veya ekli PDF görsel baytlarını panoya (CF_DIB) kopyalar."""
        from ib_ui.viewers.ib_udf_media_mixin import copy_image_bytes_to_clipboard
        copy_image_bytes_to_clipboard(png_bytes)

    def _bind_shortcuts(self) -> None:
        """Klavye ve fare kısayollarını ShortcutGuard korumasıyla pencere ve sayfa tuvaline bağlar."""
        mgr = self._get_menu_manager()

        def _gbind(seqs, item_id, cb):
            mgr.bind_guarded(self, seqs, item_id, cb)

        self.bind("<Escape>", self._on_escape_pressed)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        if getattr(self, "pdf_canvas", None) is not None:
            self.pdf_canvas.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
            self.pdf_canvas.bind("<MouseWheel>", self._on_canvas_mousewheel)

        _gbind("<F5>", "pdf.file.reload", lambda _e: self.reload_document_from_disk())
        _gbind("<F1>", "pdf.help.shortcuts", lambda _e: self.show_shortcuts_info())
        _gbind(("<Control-w>", "<Control-W>"), "pdf.file.close", lambda _e: self.destroy())
        _gbind(("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"), "pdf.view.zoom_in", lambda _e: self.zoom_in())
        _gbind(("<Control-minus>", "<Control-KP_Subtract>"), "pdf.view.zoom_out", lambda _e: self.zoom_out())
        _gbind(("<Control-0>", "<Control-KP_0>"), "pdf.view.zoom_reset", lambda _e: self.reset_zoom())
        _gbind(("<Control-r>", "<Control-R>"), "pdf.view.rot_doc_right", self._on_rotate_shortcut)
        _gbind(("<Control-i>", "<Control-I>"), "pdf.tools.inspector", lambda _e: (self.open_technical_inspector(), "break")[1])
        _gbind(("<Control-p>", "<Control-P>"), "pdf.file.print", lambda _e: (self.print_document(), "break")[1])
        _gbind(("<Left>", "<Prior>"), "pdf.go.prev_page", self._on_nav_prev_key)
        _gbind(("<Right>", "<Next>"), "pdf.go.next_page", self._on_nav_next_key)
        _gbind("<Home>", "pdf.go.first_page", self._on_home_key)
        _gbind("<End>", "pdf.go.last_page", self._on_end_key)

    def _is_text_entry_focused(self) -> bool:
        """Klavye odağının bir metin giriş kutusunda olup olmadığını döndürür."""
        try:
            focused = self.focus_get()
        except (tk.TclError, KeyError):
            return False
        if focused is None:
            return False
        page_entry = getattr(self, "page_entry", None)
        if page_entry is not None and (focused is page_entry or getattr(focused, "master", None) is page_entry):
            return True
        search_entry = getattr(self, "search_entry", None)
        if search_entry is not None and (focused is search_entry or getattr(focused, "master", None) is search_entry):
            return True
        toc_filter = getattr(self, "toc_filter_entry", None)
        if toc_filter is not None and (focused is toc_filter or getattr(focused, "master", None) is toc_filter):
            return True
        return focused.winfo_class() in ("Entry", "TEntry", "Text")

    def _on_rotate_shortcut(self, event=None) -> str:
        """Ctrl+R ile tüm belgeyi 90° sağa, Ctrl+Shift+R ile 90° sola döndürür."""
        is_shift = bool(event is not None and (getattr(event, "state", 0) & 0x0001))
        self.rotate_document(-90 if is_shift else 90)
        return "break"

    def _on_nav_prev_key(self, _event=None):
        """Giriş kutusu odakta değilse önceki sayfaya geçer veya sürekli modda yukarı kaydırır."""
        if self._is_text_entry_focused():
            return None
        if getattr(self, "_layout_mode", "continuous") == "continuous":
            self.pdf_canvas.yview_scroll(-3, "units")
            self._schedule_visible_render()
            return "break"
        self.prev_page()
        return "break"

    def _on_nav_next_key(self, _event=None):
        """Giriş kutusu odakta değilse sonraki sayfaya geçer veya sürekli modda aşağı kaydırır."""
        if self._is_text_entry_focused():
            return None
        if getattr(self, "_layout_mode", "continuous") == "continuous":
            self.pdf_canvas.yview_scroll(3, "units")
            self._schedule_visible_render()
            return "break"
        self.next_page()
        return "break"

    def _on_home_key(self, _event=None):
        """Giriş kutusu odakta değilse ilk sayfaya gider."""
        if self._is_text_entry_focused():
            return None
        self.go_to_page(1)
        return "break"

    def _on_end_key(self, _event=None):
        """Giriş kutusu odakta değilse son sayfaya gider."""
        if self._is_text_entry_focused():
            return None
        self.go_to_page(self._page_count)
        return "break"

    def _close_topmost_child_dialog(self) -> bool:
        """Açık bir alt Toplevel penceresi varsa yalnızca en üsttekini kapatıp odağı okuyucuya döndürür."""
        for child in reversed(self.winfo_children()):
            if not isinstance(child, tk.Toplevel):
                continue
            try:
                if not child.winfo_exists() or child.wm_overrideredirect():
                    continue
                child.destroy()
                try:
                    self.focus_set()
                except tk.TclError:
                    pass
                return True
            except tk.TclError:
                continue
        return False

    def _on_escape_pressed(self, _event=None) -> str:
        """Esc: alt pencere → odak modu → metin seçimi → arama/çekmece → snapshot → pencere kapat."""
        if self._close_topmost_child_dialog():
            return "break"
        if getattr(self, "_focus_mode", False):
            self.toggle_focus_mode(force=False)
            return "break"
        if getattr(self, "_sel_word_rects", None):
            self.clear_text_selection()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="Metin seçimi temizlendi.")
            return "break"
        has_search = False
        if getattr(self, "search_var", None) is not None and self.search_var.get().strip():
            has_search = True
        if has_search or getattr(self, "_search_drawer_visible", False):
            self.clear_pdf_search()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="Arama temizlendi.")
            return "break"
        if getattr(self, "_tool_mode", "select") == "snapshot":
            self.set_tool_mode("select")
            return "break"
        self.destroy()
        return "break"

    def _attach_toolbar_tooltips(self) -> None:
        """Araç çubuğundaki tüm düğme ve kontrollere kısayollu zengin ipuçları bağlar."""
        specs = (
            ("sidebar_btn", getattr(self, "sidebar_btn", None), "Sol Gezinme Paneli", "", "Sayfalar, İçindekiler, Notlar ve Ekler panelini açar veya gizler."),
            ("reload_btn", getattr(self, "reload_btn", None), "Diskten Yenile", "F5", "PDF belgesini diskten yeniden okur."),
            ("theme_btn", getattr(self, "theme_btn", None), "Okuma Teması", "", "Beyaz Kağıt, Sepya ve Gece Modu arasında geçiş yapar."),
            ("layout_combo", getattr(self, "layout_combo", None), "Sayfa Düzeni", "", "Sürekli akış, Tek Sayfa ve Çift Sayfa (Kitap) düzenini seçer."),
            ("cover_btn", getattr(self, "cover_btn", None), "Kapak Tek", "", "Çift sayfa düzeninde ilk sayfayı kapak olarak tek başına gösterir."),
            ("rot_left_btn", getattr(self, "rot_left_btn", None), "90° Sola Döndür", "Ctrl+Shift+R", "Tüm belge görünümünü 90° saat yönünün tersine döndürür."),
            ("rot_right_btn", getattr(self, "rot_right_btn", None), "90° Sağa Döndür", "Ctrl+R", "Tüm belge görünümünü 90° saat yönünde döndürür."),
            ("tool_select_btn", getattr(self, "tool_select_btn", None), "Metin Seçim Aracı", "Ctrl+C", "Sayfa üzerinde sürükleyerek metin seçin; çift tıkla kelime, üçlü tıkla satır seçilir."),
            ("tool_pan_btn", getattr(self, "tool_pan_btn", None), "El / Kaydırma Aracı", "Space", "Sayfayı sürükleyerek gezmenizi sağlar (geçici kullanım için Space basılı tutun)."),
            ("tool_snap_btn", getattr(self, "tool_snap_btn", None), "Bölge Yakalama (Snapshot)", "", "Sayfada bir dikdörtgen çizerek yüksek çözünürlüklü görseli panoya/PNG'ye alın."),
            ("prev_page_btn", getattr(self, "prev_page_btn", None), "Önceki Sayfa", "← / PgUp", "Bir önceki sayfaya veya sayfa çiftine gider."),
            ("page_entry", getattr(self, "page_entry", None), "Sayfa Numarası", "", "Gitmek istediğiniz sayfa numarasını yazıp Enter'a basın."),
            ("next_page_btn", getattr(self, "next_page_btn", None), "Sonraki Sayfa", "→ / PgDn", "Bir sonraki sayfaya veya sayfa çiftine gider."),
            ("fit_width_btn", getattr(self, "fit_width_btn", None), "Genişliğe Sığdır", "", "Sayfa genişliğini pencere alanına tam sığdırır."),
            ("fit_page_btn", getattr(self, "fit_page_btn", None), "Sayfaya Sığdır", "", "Tüm sayfayı pencere içine tek bakışta sığdırır."),
            ("zoom_out_btn", getattr(self, "zoom_out_btn", None), "Uzaklaştır", "Ctrl+-", "Görünümü %10 küçültür (%25 – %400)."),
            ("zoom_reset_btn", getattr(self, "zoom_reset_btn", None), "Gerçek Boyut", "Ctrl+0", "Yakınlaştırmayı %100 varsayılan ölçeğine sıfırlar."),
            ("zoom_in_btn", getattr(self, "zoom_in_btn", None), "Yakınlaştır", "Ctrl++", "Görünümü %10 büyütür (%25 – %400)."),
            ("folder_btn", getattr(self, "folder_btn", None), "Bulunduğu Klasörü Aç", "", "PDF dosyasının bulunduğu klasörü Gezgin'de açar."),
            ("external_btn", getattr(self, "external_btn", None), "Varsayılan Uygulamayla Aç", "", "PDF dosyasını sistemdeki varsayılan görüntüleyicide açar."),
        )
        self._toolbar_tooltips = {}
        for key, widget, title, shortcut, desc in specs:
            if widget is not None:
                self._toolbar_tooltips[key] = attach_tooltip(
                    widget, title=title, description=desc, shortcut=shortcut
                )

    def show_shortcuts_info(self) -> None:
        """Klavye ve fare kısayolları listesini bilgi penceresinde gösterir."""
        messagebox.showinfo(
            "PDF Okuyucu Kısayolları",
            "Ctrl+F : Belgede Gelişmiş Ara (Aa, \\b, .*, İ/ı)\n"
            "F3 / Shift+F3 / Enter / Shift+Enter : Sonraki / Önceki Eşleşme\n"
            "Alt+← / Alt+→ : Bağlantı Gezinti Geçmişinde Geri / İleri\n"
            "Ctrl+G : Hızlı Atla Paleti (S#, Y#, başlık)\n"
            "F10 : Odak Modu (dikkat dağıtmayan okuma)\n"
            "Ctrl+B / F2 / Shift+F2 : Yer İmi Ekle-Kaldır / Sonraki / Önceki Yer İmi\n"
            "Ctrl+Fare Tekerleği / Ctrl++ / Ctrl+- / Ctrl+0 : Yakınlaştır / Uzaklaştır / %100\n"
            "Çift Tık / Üçlü Tık / Sürükle + Ctrl+C : Kelime / Satır / Aralık Seç ve Kopyala\n"
            "Space (basılı tut) + Sürükle : Geçici El (Kaydırma) Aracı\n"
            "Bölge Yakalama (✂️) : Dikdörtgen çizip panoya (CF_DIB) veya PNG olarak kaydet\n"
            "← / → / PgUp / PgDn : Önceki / Sonraki Sayfa\n"
            "Home / End : İlk / Son Sayfa\n"
            "Ctrl+R / Ctrl+Shift+R : Tüm Belgeyi 90° Sağa / Sola Döndür\n"
            "Ctrl+I : Teknik Denetçi ve Belge Özellikleri\n"
            "Ctrl+P : Yazdır (Windows Varsayılan)\n"
            "F5 : Diskten Yenile\n"
            "F11 : Tam Ekran\n"
            "Ctrl+W / Esc : Kapat",
            parent=self,
        )
