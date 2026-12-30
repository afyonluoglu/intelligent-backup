"""UDF (.udf) okuyucu için üst menü çubuğu ve kısayol bağlama Mixin'i."""

import tkinter as tk
from tkinter import Menu

from ib_ui.explorer.ib_window_utils import attach_tooltip


class UdfViewerMenuMixin:
    """UdfViewerDialog için Dosya, Düzen, Görünüm, Dışa Aktar ve Yardım menü çubuğunu kurar."""

    def _get_menu_manager(self):
        """UDF okuyucu penceresi için bağlı MenuManager örneğini döndürür."""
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

    def _bind_udf_toolbar_widgets(self) -> None:
        """UDF okuyucu araç çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = self._get_menu_manager()
        bindings = (
            ("udf.view.toc", "toc_btn"),
            ("udf.file.reload", "reload_btn"),
            ("udf.view.page_layout", "layout_btn"),
            ("udf.view.redaction", "_redaction_btn"),
            ("udf.help.inspector", "info_btn"),
            ("udf.file.open_external", "external_btn"),
            ("udf.file.open_folder", "folder_btn"),
            ("udf.edit.copy_all", "copy_btn"),
            ("udf.view.zoom_in", "zoom_in_btn"),
            ("udf.view.zoom_reset", "zoom_reset_btn"),
            ("udf.view.zoom_out", "zoom_out_btn"),
            ("udf.edit.find_prev", "find_prev_btn"),
            ("udf.edit.find_next", "find_next_btn"),
            ("udf.view.search_drawer", "_drawer_toggle_btn"),
            ("udf.help.signature", "sign_badge"),
            ("udf.tools.versions", "_version_badge_btn"),
        )
        for item_id, attr_name in bindings:
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget)

    def _build_menubar(self) -> None:
        """Üst menü çubuğunu MenuBuilder üzerinden oluşturur."""
        from ib_core.ib_menu_catalog_viewers import register_udf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_udf_viewer_catalog(mgr.catalog)
        menubar, groups = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_menubar(
            self, "udf_viewer", theme_dict=get_theme(), attach_to_window=True
        )
        self.menubar = menubar
        self.file_menu = groups.get("Dosya")
        self.edit_menu = groups.get("Düzen")
        self.view_menu = groups.get("Görünüm")
        self.export_menu = groups.get("Dışa Aktar")
        self.tools_menu = groups.get("Araçlar")
        self.help_menu = groups.get("Yardım")

    def refresh_dynamic_menus(self) -> None:
        """Kullanım modu veya görünüm ayarı değiştiğinde açık UDF okuyucu penceresini canlı yeniler."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._build_menubar()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            mgr.toolbar_binder.apply_to_window(self, mgr.is_enabled)

    def _copy_udf_image_to_clipboard(self, uimg) -> None:
        """Verilen UDF görselini CF_DIB olarak panoya kopyalayıp durum çubuğunu günceller."""
        from ib_ui.viewers.ib_udf_media_mixin import copy_image_bytes_to_clipboard
        self.status_lbl.configure(
            text="Görsel panoya kopyalandı." if copy_image_bytes_to_clipboard(uimg.data_bytes) else "Kopyalanamadı."
        )

    def _on_doc_text_mouse_press(self, _event=None) -> None:
        """Ana metne tıklandığında tablo hücre seçimlerini temizler ve Ctrl+C için odağı doc_text'e verir."""
        for c_tb in (getattr(self, "_table_cell_texts", None) or ()):
            try:
                if c_tb.winfo_exists():
                    c_tb.tag_remove("sel", "1.0", "end")
            except tk.TclError:
                pass
        self._active_table_cell_text = None
        tb = getattr(self, "doc_text", None)
        if tb is not None:
            try:
                tb.focus_set()
            except tk.TclError:
                pass

    def _update_selection_status(self, text_widget=None) -> None:
        """Verilen metin bileşenindeki seçili kelime ve karakter sayısını durum çubuğuna yazar."""
        lbl = getattr(self, "sel_info_lbl", None)
        if lbl is None:
            return
        sel = ""
        if text_widget is not None:
            try:
                sel = text_widget.get("sel.first", "sel.last")
            except tk.TclError:
                sel = ""
        lbl.configure(text=f"Seçim: {len(sel.split())} kelime, {len(sel)} karakter" if sel else "")

    def _get_table_cell_selection_text(self) -> str:
        """Görsel tablo hücrelerinden aktif veya ilk seçili metni döndürür."""
        active = getattr(self, "_active_table_cell_text", None)
        candidates = ([active] if active is not None else []) + list(getattr(self, "_table_cell_texts", None) or ())
        seen = set()
        for c_tb in candidates:
            if c_tb is None or id(c_tb) in seen:
                continue
            seen.add(id(c_tb))
            try:
                if c_tb.winfo_exists():
                    sel = c_tb.get("sel.first", "sel.last")
                    if sel:
                        return sel
            except tk.TclError:
                continue
        return ""

    def _on_viewer_copy_shortcut(self, _event=None):
        """UDF ana metin veya tablo hücresindeki seçili metni Ctrl+C ile panoya kopyalar."""
        try:
            foc = self.focus_get()
            if isinstance(foc, tk.Entry):
                return None
        except tk.TclError:
            pass
        mgr = self._get_menu_manager()
        if not mgr.is_enabled("udf.edit.copy"):
            return "break"
        sel = ""
        tb = getattr(self, "doc_text", None)
        if tb is not None:
            try:
                sel = tb.get("sel.first", "sel.last")
            except tk.TclError:
                sel = ""
        if not sel:
            sel = self._get_table_cell_selection_text()
        if sel:
            self.copy_selected_text()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="📋 Seçili metin panoya kopyalandı.")
            return "break"
        return None

    def _bind_table_cell_interactions(self) -> None:
        """Görsel tablo hücrelerine odaklanma, seçim, Ctrl+C kopyalama ve kaydırma olaylarını bağlar."""
        tb = getattr(self, "doc_text", None)
        cells = list(getattr(self, "_table_cell_texts", None) or ())
        self._active_table_cell_text = None

        def _on_cell_press(_ev, widget):
            if tb is not None:
                try:
                    tb.tag_remove("sel", "1.0", "end")
                except tk.TclError:
                    pass
            for other in cells:
                if other is not widget:
                    try:
                        if other.winfo_exists():
                            other.tag_remove("sel", "1.0", "end")
                    except tk.TclError:
                        pass
            self._active_table_cell_text = widget
            try:
                widget.focus_set()
            except tk.TclError:
                pass

        def _on_cell_wheel(ev):
            delta = int(getattr(ev, "delta", 0) or 0)
            if tb is not None and delta:
                step = -max(1, abs(delta) // 120) if delta > 0 else max(1, abs(delta) // 120)
                try:
                    tb.yview_scroll(step * 3, "units")
                except tk.TclError:
                    pass
            return "break"

        for c_tb in cells:
            c_tb.bind("<ButtonPress-1>", lambda ev, w=c_tb: _on_cell_press(ev, w), add="+")
            c_tb.bind("<<Selection>>", lambda _ev, w=c_tb: self._update_selection_status(w), add="+")
            c_tb.bind("<Control-c>", self._on_viewer_copy_shortcut)
            c_tb.bind("<Control-C>", self._on_viewer_copy_shortcut)
            c_tb.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
            c_tb.bind("<MouseWheel>", _on_cell_wheel)

    def _bind_shortcuts(self) -> None:
        """Klavye kısayollarını ShortcutGuard korumasıyla pencere ve arama kutusuna bağlar."""
        mgr = self._get_menu_manager()

        def _gbind(seqs, item_id, cb):
            mgr.bind_guarded(self, seqs, item_id, cb)

        self.bind("<Escape>", self._on_escape_pressed)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        if getattr(self, "doc_text", None) is not None:
            self.doc_text.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
            self.doc_text.bind("<ButtonPress-1>", self._on_doc_text_mouse_press, add="+")
            self.doc_text.bind("<Control-c>", self._on_viewer_copy_shortcut)
            self.doc_text.bind("<Control-C>", self._on_viewer_copy_shortcut)
        self.bind("<FocusIn>", self.check_external_file_change, add="+")

        _gbind(("<Control-c>", "<Control-C>"), "udf.edit.copy", self._on_viewer_copy_shortcut)
        _gbind(("<Control-f>", "<Control-F>"), "udf.edit.find", lambda _e: self._focus_search())
        _gbind("<F3>", "udf.edit.find_next", lambda _e: self.find_next())
        _gbind("<Shift-F3>", "udf.edit.find_prev", lambda _e: self.find_prev())
        _gbind("<F5>", "udf.file.reload", lambda _e: self.reload_document_from_disk())
        _gbind("<F1>", "udf.help.shortcuts", lambda _e: self.show_shortcuts_info())
        _gbind(("<Control-w>", "<Control-W>"), "udf.file.close", lambda _e: self.destroy())
        _gbind(("<Control-g>", "<Control-G>"), "udf.edit.quick_jump", self.open_quick_jump_palette)
        _gbind(("<Control-b>", "<Control-B>"), "udf.edit.bookmark_toggle", self.toggle_bookmark_at_cursor)
        _gbind("<F2>", "udf.edit.bookmark_next", self.jump_next_bookmark)
        _gbind("<Shift-F2>", "udf.edit.bookmark_prev", self.jump_prev_bookmark)
        _gbind("<F10>", "udf.view.focus", self.toggle_focus_mode)
        _gbind(("<Control-a>", "<Control-A>"), "udf.edit.select_all", lambda _e: self._select_all_text())
        _gbind(("<Control-Shift-O>", "<Control-Shift-o>"), "udf.view.toc", lambda _e: self._toggle_toc_sidebar())
        _gbind(("<Control-Shift-C>", "<Control-Shift-c>"), "udf.edit.copy_rich", self.copy_rich_html)
        _gbind(("<Control-p>", "<Control-P>"), "udf.file.print", self.print_document)
        _gbind(("<Control-plus>", "<Control-equal>"), "udf.view.zoom_in", lambda _e: self.zoom_in())
        _gbind("<Control-minus>", "udf.view.zoom_out", lambda _e: self.zoom_out())
        _gbind("<Control-0>", "udf.view.zoom_reset", lambda _e: self.reset_zoom())
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind(
            "<KeyRelease>",
            lambda ev: self._on_search_entry_key_release(
                ev, schedule_fn=lambda fn: self._search_debouncer.schedule("udf_search", 140, fn)
            ),
        )

    def _close_topmost_child_dialog(self) -> bool:
        """Açık görünür bir alt Toplevel penceresi varsa yalnızca en üsttekini kapatıp odağı ana pencereye döndürür."""
        for child in reversed(self.winfo_children()):
            if not isinstance(child, tk.Toplevel):
                continue
            try:
                if not child.winfo_exists():
                    continue
                if child.wm_overrideredirect():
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
        """Esc: önce açık alt pencereyi, sonra odak modunu veya arama çekmecesini kapatır; hiçbiri yoksa pencereyi kapatır."""
        if self._close_topmost_child_dialog():
            return "break"
        if getattr(self, "_focus_mode", False):
            self.toggle_focus_mode()
            return "break"
        if getattr(self, "_drawer_visible", False):
            self.close_search_drawer()
            return "break"
        self.destroy()
        return "break"

    def _attach_toolbar_tooltips(self) -> None:
        """Araç çubuğundaki tüm düğme, arama seçeneği ve rozetlere kısayollu zengin ipuçları bağlar."""
        specs = (
            (
                "toc_btn", getattr(self, "toc_btn", None), "Gezinme Paneli", "Ctrl+Shift+O",
                "Sol paneldeki Bölümler, Görseller ve Hukuk (künye/referans) sekmelerini açar veya gizler.", "",
            ),
            (
                "reload_btn", getattr(self, "reload_btn", None), "Diskten Yenile", "F5",
                "UDF (.udf) dosyasını diskten yeniden okur; içerik, imza ve hukuki analiz sonuçlarını tazeler.", "",
            ),
            (
                "theme_btn", getattr(self, "theme_btn", None), "Okuma Teması", "",
                "Beyaz Kağıt, Sepya ve Gece Modu arasında geçiş yapar. Seçiminiz sonraki açılışlar için kalıcı kaydedilir.", "",
            ),
            (
                "layout_btn", getattr(self, "layout_btn", None), "Sayfa Düzeni (A4 ↔ Akışkan)", "",
                "A4 sayfa kenar boşlukları ve tahmini sayfa sonları ile tam genişlikli akışkan görünüm arasında geçiş yapar.", "",
            ),
            (
                "redaction_btn", getattr(self, "_redaction_btn", None), "KVKK Maskeleme / Anonimleştirme", "",
                "TCKN, IBAN, telefon, e-posta, plaka, Ad Soyad ve özel isimleri salt-okunur maskeler; maskeli kopyalama ve HTML/TXT dışa aktarma sunar. Orijinal dosya değişmez.", "",
            ),
            (
                "info_btn", getattr(self, "info_btn", None), "Belge Özellikleri", "",
                "UDF biçim sürümü, elektronik imza özeti, kelime/paragraf/tablo sayıları, arşiv üyeleri ve belge özelliklerini gösterir.", "",
            ),
            (
                "search_entry", getattr(self, "search_entry", None), "Belgede Ara", "Ctrl+F",
                "Ana metin ve gömülü tablo hücrelerinde anlık arama yapar. Enter sonraki eşleşmeye (F3), Shift+Enter önceki eşleşmeye (Shift+F3) gider.", "",
            ),
            (
                "case_btn", getattr(self, "case_btn", None), "Büyük / Küçük Harf Duyarlı", "",
                "Açıkken yalnızca harf büyüklüğü birebir aynı olan eşleşmeleri bulur.", 'Örn: "Karar" ≠ "karar"',
            ),
            (
                "word_btn", getattr(self, "word_btn", None), "Tam Kelime Eşleşmesi", "",
                "Açıkken aranan ifade yalnızca bağımsız bir kelime olarak geçtiğinde eşleşir.", 'Örn: "hak" → "hakkında" hariç',
            ),
            (
                "find_prev_btn", getattr(self, "find_prev_btn", None), "Önceki Eşleşme", "Shift+F3",
                "Arama sonuçlarında bir önceki eşleşmeye gider (arama kutusunda Shift+Enter da kullanılabilir).", "",
            ),
            (
                "find_next_btn", getattr(self, "find_next_btn", None), "Sonraki Eşleşme", "F3",
                "Arama sonuçlarında bir sonraki eşleşmeye gider (arama kutusunda Enter da kullanılabilir).", "",
            ),
            (
                "zoom_out_btn", getattr(self, "zoom_out_btn", None), "Uzaklaştır", "Ctrl+-",
                "Belge yakınlaştırma ölçeğini %10 küçültür (%60 – %240 aralığında).", "",
            ),
            (
                "zoom_reset_btn", getattr(self, "zoom_reset_btn", None), "Yakınlaştırmayı Sıfırla", "Ctrl+0",
                "Belge yakınlaştırma ölçeğini %100 varsayılan değerine döndürür.", "",
            ),
            (
                "zoom_in_btn", getattr(self, "zoom_in_btn", None), "Yakınlaştır", "Ctrl++",
                "Belge yakınlaştırma ölçeğini %10 büyütür (%60 – %240 aralığında).", "",
            ),
            (
                "font_lbl", getattr(self, "font_lbl", None), "Yazı Tipi Boyutu", "",
                "Temel okuma yazı boyutunu punto (9 – 22 pt) cinsinden ayarlar.", "",
            ),
            (
                "font_combo", getattr(self, "font_combo", None), "Temel Yazı Boyutu (Punto)", "",
                "Belgenin temel yazı boyutunu 9 ile 22 punto arasında seçin. Tercihiniz kalıcı olarak kaydedilir.", "",
            ),
            (
                "copy_btn", getattr(self, "copy_btn", None), "Tüm Metni Kopyala", "Ctrl+C / Ctrl+Shift+C",
                "Belgenin tüm düz metnini panoya kopyalar. Seçili bölümü düz kopyalamak için Ctrl+C, Word/Outlook biçimli kopyalamak için Ctrl+Shift+C kullanın.", "",
            ),
            (
                "folder_btn", getattr(self, "folder_btn", None), "Bulunduğu Klasörü Aç", "",
                "Açık olan .udf dosyasının bulunduğu klasörü Windows Gezgini'nde seçili olarak açar.", "",
            ),
            (
                "external_btn", getattr(self, "external_btn", None), "Varsayılan Uygulamayla Aç", "",
                "Belgeyi sistemde tanımlı varsayılan uygulamayla (Harici UDF Editörü vb.) harici olarak açar.", "",
            ),
            (
                "sign_badge", getattr(self, "sign_badge", None), "Elektronik İmza ve Sertifika Detayı", "",
                "İmzalayan kişi, sertifika sağlayıcısı, geçerlilik tarihleri, zaman damgası (TSA) ve bütünlük doğrulama raporunu görmek için tıklayın.", "",
            ),
            (
                "version_badge_btn", getattr(self, "_version_badge_btn", None), "Yedek Sürüm Geçmişi", "",
                "Bu .udf dosyasının veritabanındaki önceki yedek sürümlerini listeler ve tek tıkla yan yana / satır içi karşılaştırma açar.", "",
            ),
            (
                "search_scope_combo", getattr(self, "_scope_combo", None), "Arama Kapsamı", "",
                "Aramanın tüm belgede, yalnızca başlıklarda veya yalnızca tablo hücrelerinde yapılmasını sağlar.", "",
            ),
            (
                "drawer_toggle_btn", getattr(self, "_drawer_toggle_btn", None), "Arama Sonuç Çekmecesi", "",
                "Tüm arama eşleşmelerini bağlam özetleriyle listeleyen alt çekmeceyi açar veya kapatır.", "",
            ),
        )
        self._toolbar_tooltips = {}
        for key, widget, title, shortcut, desc, example in specs:
            if widget is not None:
                self._toolbar_tooltips[key] = attach_tooltip(
                    widget, title=title, description=desc, example=example, shortcut=shortcut
                )
