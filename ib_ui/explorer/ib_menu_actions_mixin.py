"""Ana pencere için dinamik menü yöneticisi, ilk açılış seçimi, Ayarlar, mod rozeti ve acil kurtarma Mixin'i."""


class MobileExplorerMenuActionsMixin:
    """MobileFileExplorer ana ekranında Ayarlar, ilk açılış seçimi ve canlı menü/toolbar yenilemesini sağlar."""

    def _init_menu_manager_state(self):
        """Ana ekran, editör ve belge okuyucu kataloglarını kaydeder, MenuManager'ı DB'den yükler ve ilk açılış penceresini planlar."""
        from ib_core.ib_menu_catalog_editors import register_editors_catalog
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_core.ib_menu_catalog_viewers import register_viewers_catalog
        from ib_core.ib_menu_manager import get_menu_manager

        mgr = get_menu_manager(db=self.db)
        register_main_screen_catalog(mgr.catalog)
        register_editors_catalog(mgr.catalog)
        register_viewers_catalog(mgr.catalog)
        register_subscreens_catalog(mgr.catalog)
        has_saved_mode = mgr.load_from_db(self.db)
        mgr.register_window(self, refresh_callback=self.refresh_dynamic_menus)
        self.menu_manager = mgr
        self._bind_main_toolbar_widgets()
        self.refresh_dynamic_menus()
        if not has_saved_mode or getattr(self, "_force_first_run", False):
            self.after(150, self._prompt_first_run_menu_mode)

    def _bind_main_toolbar_widgets(self):
        """Menü karşılığı bulunan ana ekran araç çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = getattr(self, "menu_manager", None)
        if mgr is None:
            return
        for item_id, attr_name in (
            ("main.tools.restore", "restore_btn"),
            ("main.tools.analyze", "analyze_btn"),
            ("main.tools.backup", "copy_btn"),
            ("main.view.preview", "preview_toggle_btn"),
        ):
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget)

    def show_profile_combo_context_menu(self, event=None):
        """Profil seçim açılır kutusuna sağ tıklandığında profil işlemleri bağlam menüsünü açar."""
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = getattr(self, "menu_manager", None) or get_menu_manager(db=getattr(self, "db", None))
        register_main_screen_catalog(mgr.catalog)
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "main", "profile_combo", theme_dict=get_theme()
        )
        if menu is None:
            return "break"
        x_pos = getattr(event, "x_root", self.winfo_pointerx())
        y_pos = getattr(event, "y_root", self.winfo_pointery())
        try:
            menu.tk_popup(x_pos, y_pos)
        finally:
            menu.grab_release()
        return "break"

    def _prompt_first_run_menu_mode(self):
        """İlk açılışta temel kullanım modu (Gelişmiş / Sade) seçim penceresini gösterir."""
        from ib_ui.dialogs.ib_first_run_mode_dialog import show_first_run_mode_dialog
        show_first_run_mode_dialog(self, getattr(self, "menu_manager", None))

    def open_settings_dialog(self):
        """Üst menüdeki 'Ayarlar' seçeneği tıklandığında sekmeli Ayarlar penceresini açar."""
        from ib_ui.dialogs.ib_settings_dialog import SettingsDialog
        return SettingsDialog(self, db=self.db, menu_manager=getattr(self, "menu_manager", None))

    def emergency_reset_menu_mode(self, _event=None):
        """Ctrl+Alt+Shift+R acil kurtarma kısayoluyla kullanım modunu Gelişmiş Kullanım'a sıfırlar."""
        from ib_core.ib_menu_manager import get_menu_manager
        mgr = getattr(self, "menu_manager", None) or get_menu_manager(db=self.db)
        mgr.reset_to_advanced(persist=True, notify=True)
        if hasattr(self, "set_status_text"):
            self.set_status_text("🔓 Kullanım modu Gelişmiş Kullanım'a sıfırlandı")
        return "break"

    def _update_custom_mode_badge(self):
        """Gelişmiş Kullanım dışında özel bir mod aktifken sekme çubuğu sağında rozet ve pencere başlığı gösterir."""
        from ib_ui.explorer.ib_theme import APP_TITLE

        badge = getattr(self, "custom_mode_badge", None)
        mgr = getattr(self, "menu_manager", None)
        if mgr is None:
            return
        if not mgr.is_advanced_mode():
            mode_name = mgr.get_active_mode_display_name()
            if badge is not None:
                badge.configure(text=f"🎛️ Mod: {mode_name}")
                if not badge.winfo_manager():
                    tabs_bar = getattr(self, "tabs_bar", None)
                    tabs_cont = getattr(tabs_bar, "tabs_container", None) if tabs_bar is not None else None
                    if tabs_cont is not None:
                        badge.pack(side="right", padx=(6, 8), pady=3, before=tabs_cont)
                    else:
                        badge.pack(side="right", padx=(6, 8), pady=3)
            if hasattr(self, "title"):
                self.title(f"{APP_TITLE} — [Mod: {mode_name}]")
        else:
            if badge is not None and badge.winfo_manager():
                badge.pack_forget()
            if hasattr(self, "title"):
                self.title(APP_TITLE)

    def refresh_dynamic_menus(self):
        """Ana pencere üst menüsünü, araç çubuğu düğmelerini ve mod rozetini canlı olarak yeniden inşa eder."""
        from ib_core.ib_menu_catalog_editors import register_editors_catalog
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_core.ib_menu_catalog_viewers import register_viewers_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = getattr(self, "menu_manager", None) or get_menu_manager(db=getattr(self, "db", None))
        register_main_screen_catalog(mgr.catalog)
        register_editors_catalog(mgr.catalog)
        register_viewers_catalog(mgr.catalog)
        register_subscreens_catalog(mgr.catalog)
        theme = get_theme()
        builder = MenuBuilder(manager=mgr, catalog=mgr.catalog)
        menubar, groups = builder.build_menubar(self, "main", theme_dict=theme, attach_to_window=True)
        self.menubar = menubar
        self.genel_menu = groups.get("Genel")
        self.view_menu = groups.get("Görünüm")
        self.tools_menu = groups.get("Araçlar")
        self.editor_menu = groups.get("Editörler")
        self.help_menu = groups.get("Yardım")

        style = mgr.get_menu_style(theme_dict=theme)
        for attr in ("context_menu", "file_ops_menu"):
            menu_obj = getattr(self, attr, None)
            if menu_obj is not None:
                try:
                    menu_obj.configure(
                        background=style["background"],
                        foreground=style["foreground"],
                        activebackground=style["activebackground"],
                        activeforeground=style["activeforeground"],
                        font=style["font"],
                    )
                except Exception:
                    pass

        mgr.toolbar_binder.apply_to_window(self, mgr.is_enabled)
        if hasattr(self, "set_analysis_results_visibility"):
            self.set_analysis_results_visibility(getattr(self, "_analysis_results_visible", False))
        self._update_custom_mode_badge()
