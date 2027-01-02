import tkinter as tk
from tkinter import ttk, Menu
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_batch_actions_mixin import MobileExplorerBatchMixin
from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin, MANUAL_PROFILE_LABEL
from ib_ui.explorer.ib_bookmarks_bar import BookmarksBar
from ib_ui.explorer.ib_explorer_tabs import ExplorerTabsBar
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.explorer.ib_theme import THEME_ORDER, THEMES
from ib_ui.explorer.ib_window_utils import EntryPlaceholderVar, attach_tooltip


class MobileExplorerUIMixin(MobileExplorerBatchMixin, MobileExplorerActionsMixin):
    """MobileFileExplorer ana ekranının 4 katmanlı arayüz bileşenlerini oluşturan Mixin sınıfı."""

    STATUS_HISTORY_LIMIT = 25

    def build_main_ui(self):
        """Ana ekranın 4 katmanlı modern kullanıcı arayüzünü oluşturur."""
        self.build_main_ui_menus_and_shortcuts()
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.build_top_bar()
        self.build_bookmarks_bar()
        self.build_explorer_area()
        self.build_action_bar()
        self._attach_main_button_tooltips()

    def _attach_main_button_tooltips(self):
        """Ana ekrandaki düğmelere başlık, açıklama ve kısayol bilgisi içeren zengin hover ipuçlarını bağlar."""
        specs = (
            ("nav_back_btn", "Önceki Klasör", "Klasör gezinme geçmişinde bir önceki klasöre geri döner.", "Alt + Sol"),
            ("nav_forward_btn", "Sonraki Klasör", "Klasör gezinme geçmişinde bir sonraki klasöre ilerler.", "Alt + Sağ"),
            ("nav_up_btn", "Üst Klasör", "Mevcut klasörün bir üst dizinine çıkar.", "Backspace"),
            ("preview_toggle_btn", "Hızlı Ön İzleme Bölmesi", "Sağ kenardaki Hızlı Ön İzleme bölmesini açar veya kapatır.\nCtrl+Shift+Q ile geniş ön izleme moduna geçebilirsiniz.", "Ctrl + Q"),
            ("restore_btn", "Versiyonlama ve Geri Dönüş", "Yedeklenmiş eski dosya sürümlerini incelemek, karşılaştırmak ve geri yüklemek için Zaman Makinesi penceresini açar.", ""),
            ("copy_btn", "Yedeklemeyi Başlat", "Analiz sonucunda tespit edilen yeni ve güncellenen dosyaları hedef klasöre yedekler (önce 'Analiz Et' çalıştırılmalıdır).", ""),
        )
        for attr_name, title, desc, shortcut in specs:
            btn = getattr(self, attr_name, None)
            if btn is not None:
                attach_tooltip(btn, title, description=desc, shortcut=shortcut)

    def build_main_ui_menus_and_shortcuts(self):
        """Ana pencere üst menüsünü ve ShortcutGuard korumalı klavye kısayollarını bağlar."""
        from ib_core.ib_menu_manager import MenuManager, get_menu_manager
        mgr = getattr(self, "menu_manager", None)
        if not isinstance(mgr, MenuManager):
            mgr = get_menu_manager(db=getattr(self, "db", None))
        self.build_menu_bar()
        mgr.bind_guarded(self, "<F5>", "main.view.refresh", lambda _e: self.refresh_current_folder())
        mgr.bind_guarded(self, "<F1>", "main.help.shortcuts", lambda _e: self.open_shortcuts_dialog())
        self.bind("<Control-t>", lambda _e: self.tabs_bar.add_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-T>", lambda _e: self.tabs_bar.add_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-w>", lambda _e: self.tabs_bar.close_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-W>", lambda _e: self.tabs_bar.close_tab() if hasattr(self, "tabs_bar") else None)
        mgr.bind_guarded(self, ("<Control-q>", "<Control-Q>"), "main.view.preview", self._toggle_preview_shortcut)
        mgr.bind_guarded(self, ("<Control-Shift-Q>", "<Control-Shift-q>"), "main.view.wide_preview", self._toggle_wide_preview_shortcut)
        self.bind("<Escape>", self._on_main_escape_pressed)
        self.bind("<Control-f>", self.focus_file_filter_entry)
        self.bind("<Control-F>", self.focus_file_filter_entry)
        mgr.bind_guarded(self, ("<Control-Shift-F>", "<Control-Shift-f>"), "main.tools.advanced_search", lambda _e: self.open_advanced_search_dialog())
        self.bind("<Control-Alt-Shift-R>", self.emergency_reset_menu_mode)
        self.bind("<Control-Alt-Shift-r>", self.emergency_reset_menu_mode)

    def focus_file_filter_entry(self, event=None):
        """Ctrl+F kısayolunda odağı sağ tablodaki hızlı klasör içi filtre kutusuna taşır."""
        if event is not None and (getattr(event, "state", 0) & 0x0001):
            return None
        entry = getattr(self, "file_filter_entry", None)
        if entry is None:
            return None
        entry.focus_set()
        if entry.get():
            if hasattr(entry, "select_range"):
                entry.select_range(0, "end")
            if hasattr(entry, "icursor"):
                entry.icursor("end")
        return "break"

    def build_menu_bar(self):
        """Ana pencerenin üst menü çubuğunu merkezi katalog ve MenuBuilder üzerinden oluşturur."""
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_manager import MenuManager, get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        self.show_bookmarks_var = tk.BooleanVar(value=True)
        self.show_preview_var = tk.BooleanVar(value=False)
        self.wide_preview_var = tk.BooleanVar(value=False)
        self.theme_var = tk.StringVar(value="dark")

        mgr = getattr(self, "menu_manager", None)
        if not isinstance(mgr, MenuManager):
            mgr = get_menu_manager(db=getattr(self, "db", None))
        register_main_screen_catalog(mgr.catalog)
        builder = MenuBuilder(manager=mgr, catalog=mgr.catalog)
        menubar, groups = builder.build_menubar(self, "main", theme_dict=get_theme(), attach_to_window=True)
        self.menubar = menubar
        self.genel_menu = groups.get("Genel")
        self.view_menu = groups.get("Görünüm")
        self.theme_menu = None
        self.tools_menu = groups.get("Araçlar")
        self.editor_menu = groups.get("Editörler")
        self.help_menu = groups.get("Yardım")

    def build_top_bar(self):
        """Üst bardaki Cihaz Seçimi (sol) ve Yedekleme Profili Yönetimi (sağ) panellerini oluşturur."""
        self.top_bar = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.top_bar.pack(fill="x", padx=6, pady=(4, 6))

        # Önce Sağ Kartı yerleştir (böylece sol kart genişlese bile sağdaki butonlar asla taşmaz)
        self.profile_card = ctk.CTkFrame(self.top_bar)
        self.profile_card.pack(side="right", padx=(6, 0))

        ctk.CTkLabel(
            self.profile_card,
            text="Profil:",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left", padx=(12, 6), pady=8)

        self.profile_var = ctk.StringVar(value=MANUAL_PROFILE_LABEL)
        self.profile_combo = ctk.CTkComboBox(
            self.profile_card,
            variable=self.profile_var,
            values=[MANUAL_PROFILE_LABEL],
            width=245,
            state="readonly",
            command=self.on_profile_changed
        )
        self.profile_combo.pack(side="left", padx=(6, 10), pady=8)
        self.profile_combo.bind("<Button-3>", self.show_profile_combo_context_menu, add="+")
        if getattr(self.profile_combo, "_canvas", None) is not None:
            self.profile_combo._canvas.bind("<Button-3>", self.show_profile_combo_context_menu, add="+")
        attach_tooltip(
            self.profile_combo,
            "Yedekleme Profili",
            "Kayıtlı yedekleme profilini seçin. Yeni profil oluşturmak, düzenlemek veya silmek için sağ tıklayın.",
        )

        # Sol Kart: Cihaz Seçimi ve Sabit Genişlikli Durum Kutusu
        self.device_card = ctk.CTkFrame(self.top_bar)
        self.device_card.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.label = ctk.CTkLabel(
            self.device_card,
            text="Cihaz Seçin:",
            font=ctk.CTkFont(size=13, weight="bold"),
            cursor="hand2",
        )
        self.label.pack(side="left", padx=(12, 6), pady=8)
        self.label.bind("<Button-1>", lambda _e: self.refresh_drives())
        attach_tooltip(
            self.label,
            "Cihazları Yenile",
            "Tıklayarak bağlı yerel disk, USB ve MTP cihaz listesini yeniden tarar ve aktif klasörü yeniler.",
            shortcut="F5",
        )

        self.drive_var = ctk.StringVar()
        self.drive_combo = ctk.CTkComboBox(
            self.device_card,
            variable=self.drive_var,
            values=[],
            width=220,
            state="readonly",
            command=self.on_device_selected
        )
        self.drive_combo.pack(side="left", padx=6, pady=8)

        self.status_label = ctk.CTkLabel(
            self.device_card,
            text="Cihaz bekleniyor...",
            width=385,
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1b3a24",
            text_color="#a5d6a7",
            corner_radius=12,
            padx=10,
            pady=4
        )
        self.status_label.pack(side="left", padx=8, pady=8)
        self._full_status_text = "Cihaz bekleniyor..."
        self._status_history = [self._full_status_text]
        self._status_tooltip = attach_tooltip(
            self.status_label,
            "Durum Bilgisi (Son 15 Mesaj)",
            description=self._full_status_text,
        )

    def set_status_text(self, text, max_chars=36):
        """Üstteki yeşil durum kutusunu kısaltarak günceller ve son 15 tekil ardışık mesajı en yenisi üstte olacak şekilde tooltip'e yansıtır."""
        full_str = str(text or "").strip()
        self._full_status_text = full_str
        history = getattr(self, "_status_history", None)
        if history is None:
            history = []
            self._status_history = history
        limit = int(getattr(self, "STATUS_HISTORY_LIMIT", 15) or 15)
        if full_str and (not history or history[0] != full_str):
            history.insert(0, full_str)
            del history[limit:]
        clean_str = full_str
        if len(clean_str) > max_chars:
            clean_str = clean_str[:max_chars - 3] + "..."
        if hasattr(self, "status_label"):
            self.status_label.configure(text=clean_str)
        tip = getattr(self, "_status_tooltip", None)
        if tip is None and hasattr(self, "status_label"):
            tip = getattr(self.status_label, "_ib_tooltip", None)
        if tip is not None:
            if len(history) > 1:
                tip.description = "\n".join(f"• {msg}" for msg in history)
            elif len(history) == 1:
                tip.description = history[0]
            else:
                tip.description = ""
            if getattr(tip, "_tip_win", None) is not None:
                tip.hide()

    def _schedule_breadcrumb_refresh(self):
        """Pencere yeniden boyutlandırılırken yol çubuğunun kırpışmasını önlemek için 60 ms gecikmeli yeniler."""
        if getattr(self, "_breadcrumb_cfg_id", None) is not None:
            try:
                self.after_cancel(self._breadcrumb_cfg_id)
            except tk.TclError:
                pass
        self._breadcrumb_cfg_id = self.after(60, self.refresh_content_path_label)

    def build_bookmarks_bar(self):
        """Üst barın hemen altında Hızlı Yer İmleri çubuğunu oluşturur."""
        self.bookmarks_bar = BookmarksBar(self.main_frame, app=self)
        if getattr(self, "show_bookmarks_var", None) is None or self.show_bookmarks_var.get():
            self.bookmarks_bar.pack(fill="x", padx=6, pady=(0, 4))

    def build_explorer_area(self):
        """Orta alandaki Klasör Ağacı (sol) ve Dosya/Klasör Tablosu (sağ) panellerini oluşturur."""
        self.explorer_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.explorer_frame.pack(fill="both", expand=True, padx=6, pady=4)

        # Sol Panel: Klasör Ağacı
        self.tree_frame = ctk.CTkFrame(self.explorer_frame, width=360)
        self.tree_frame.pack(side="left", fill="both", expand=False, padx=(0, 5))
        self.tree_frame.pack_propagate(False)

        tree_header = ctk.CTkFrame(self.tree_frame, fg_color="transparent")
        tree_header.pack(fill="x", padx=8, pady=(6, 2))

        self.tree_label = ctk.CTkLabel(
            tree_header,
            text="📁 Klasör Ağacı",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.tree_label.pack(side="left", padx=4)

        self.tree_container = tk.Frame(self.tree_frame, bg="#2b2b2b")
        self.tree_container.pack(fill="both", expand=True, padx=8, pady=(2, 8))

        self.tree_scroll = ttk.Scrollbar(self.tree_container)
        self.tree_scroll.pack(side="right", fill="y")

        self.folder_tree = ttk.Treeview(
            self.tree_container,
            yscrollcommand=self.tree_scroll.set,
            selectmode="browse",
            show="tree",
            style="Explorer.Treeview"
        )
        self.folder_tree.pack(side="left", fill="both", expand=True)
        self.tree_scroll.config(command=self.folder_tree.yview)

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#222222",
            foreground="white",
            fieldbackground="#222222",
            font=("Segoe UI", 12),
            rowheight=32
        )
        apply_treeview_heading_style(style, "Treeview.Heading", font=("Segoe UI", 11, "bold"))
        style.map("Treeview", background=[("selected", "#1f538d")])
        from ib_ui.explorer.ib_table_style import compute_table_rowheight, get_table_body_font
        style.configure("Explorer.Treeview", font=get_table_body_font(), rowheight=compute_table_rowheight())

        self.folder_tree.bind("<<TreeviewSelect>>", self.on_folder_selected)
        self.folder_tree.bind("<<TreeviewOpen>>", self.on_folder_expanded)
        self.folder_tree.bind("<Button-1>", self.on_folder_tree_click)
        self.folder_tree.bind("<Button-3>", self.show_tree_context_menu)
        from ib_core.ib_menu_manager import MenuManager, get_menu_manager
        _mgr = getattr(self, "menu_manager", None)
        if not isinstance(_mgr, MenuManager):
            _mgr = get_menu_manager(db=getattr(self, "db", None))
        _mgr.bind_guarded(self, ("<Control-v>", "<Control-V>"), "main.tools.paste_path", self.handle_ctrl_v_shortcut, widget=self.folder_tree)
        self.folder_tree.bind("<Control-c>", self.copy_selected_tree_folder_to_clipboard)
        self.folder_tree.bind("<Control-C>", self.copy_selected_tree_folder_to_clipboard)
        self.folder_tree.bind("<Control-x>", self.cut_selected_tree_folder_to_clipboard)
        self.folder_tree.bind("<Control-X>", self.cut_selected_tree_folder_to_clipboard)

        # Sağ Kenar: Hızlı Ön İzleme Bölmesi (varsayılan gizli, Ctrl+Q ile açılır)
        self.preview_pane = PreviewPane(self.explorer_frame, app=self)

        # Sağ Panel: Dosya ve Klasör Listesi
        self.file_list_frame = ctk.CTkFrame(self.explorer_frame)
        self.file_list_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))

        # Sekmeli Klasör Gezintisi Çubuğu
        self.tabs_bar = ExplorerTabsBar(self.file_list_frame, app=self)
        self.tabs_bar.pack(fill="x", padx=10, pady=(6, 0))

        self.custom_mode_badge = ctk.CTkLabel(
            self.tabs_bar,
            text="",
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#5e35b1",
            text_color="#ffffff",
            corner_radius=10,
            padx=10,
            pady=2,
            cursor="hand2",
        )
        self.custom_mode_badge.bind("<Button-1>", lambda _e: self.open_settings_dialog())
        attach_tooltip(
            self.custom_mode_badge,
            "Aktif Kullanım Modu",
            description="Şu anda özel bir kullanım modu aktiftir.\nModu değiştirmek veya Ayarlar penceresini açmak için tıklayın.",
        )

        # Üst Gezinme Çubuğu: Geri / İleri / Yukarı + Tıklanabilir Yol Çubuğu (Breadcrumb)
        self.file_nav_bar = ctk.CTkFrame(self.file_list_frame, fg_color="transparent")
        self.file_nav_bar.pack(fill="x", padx=10, pady=(4, 2))
        self.full_content_path_text = ""

        self.nav_back_btn = ctk.CTkButton(
            self.file_nav_bar, text="⬅", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", state="disabled",
            command=self.navigate_history_back
        )
        self.nav_back_btn.pack(side="left", padx=(0, 3))

        self.nav_forward_btn = ctk.CTkButton(
            self.file_nav_bar, text="➡", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", state="disabled",
            command=self.navigate_history_forward
        )
        self.nav_forward_btn.pack(side="left", padx=(0, 3))

        self.nav_up_btn = ctk.CTkButton(
            self.file_nav_bar, text="⬆", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", state="disabled",
            command=self.navigate_up_folder
        )
        self.nav_up_btn.pack(side="left", padx=(0, 8))

        self.breadcrumb_frame = ctk.CTkFrame(self.file_nav_bar, fg_color="#23272e", corner_radius=6, height=30)
        self.breadcrumb_frame.pack(side="left", fill="x", expand=True)
        self.breadcrumb_frame.pack_propagate(False)
        self._breadcrumb_cfg_id = None
        self.breadcrumb_frame.bind("<Configure>", lambda _e: self._schedule_breadcrumb_refresh())
        self.breadcrumb_frame.bind("<Button-1>", self.show_full_content_path_dialog)

        self.file_header = ctk.CTkFrame(self.file_list_frame, fg_color="transparent")
        self.file_header.pack(fill="x", padx=10, pady=(2, 2))

        self.file_filter_entry = ctk.CTkEntry(
            self.file_header,
            placeholder_text="Klasörde filtrele... (Ctrl+F / Esc)",
            width=240,
            height=28,
            font=ctk.CTkFont(size=12)
        )
        self.file_filter_var = EntryPlaceholderVar(self.file_filter_entry)
        self.file_filter_entry.pack(side="left", padx=(0, 8))
        from ib_ui.explorer.ib_window_utils import Debouncer
        self._filter_debouncer = Debouncer(self)
        self.file_filter_entry.bind(
            "<KeyRelease>",
            lambda _e: self._filter_debouncer.schedule("file_filter", 220, self.apply_file_list_filter),
        )
        def _on_filter_escape(_e=None):
            had_text = bool(self.file_filter_var.get().strip()) if hasattr(self, "file_filter_var") else False
            self.clear_file_list_filter()
            return "break" if had_text else None

        self._on_file_filter_escape = _on_filter_escape
        self.file_filter_entry.bind("<Escape>", self._on_file_filter_escape)

        # Öncelik sağdaki butonlarda ve 'Seçilen: ...' bilgisinde olması için önce sağdakileri pack et
        self.preview_toggle_btn = ctk.CTkButton(
            self.file_header,
            text="👁️ Ön İzleme",
            width=96,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self._toggle_preview_shortcut
        )
        self.preview_toggle_btn.pack(side="right", padx=(4, 0))

        self.selected_count_label = ctk.CTkLabel(
            self.file_header,
            text="Seçilen: 0 / 0 (0 B)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9"
        )
        self.selected_count_label.pack(side="right", padx=(8, 8))

        self.file_container = tk.Frame(self.file_list_frame, bg="#2b2b2b")
        self.file_container.pack(fill="both", expand=True, padx=8, pady=(2, 8))

        self.file_scroll = ttk.Scrollbar(self.file_container)
        self.file_scroll.pack(side="right", fill="y")

        self.file_list = ttk.Treeview(
            self.file_container,
            columns=("type", "size", "date"),
            show="tree headings",
            selectmode="extended",
            style="Explorer.Treeview",
            yscrollcommand=self.file_scroll.set
        )
        self.file_list.pack(side="left", fill="both", expand=True)
        self.file_scroll.config(command=self.file_list.yview)

        self.file_list.heading("#0", text="İsim", command=lambda: self.sort_file_list_by_column("name"))
        self.file_list.heading("type", text="Tür", command=lambda: self.sort_file_list_by_column("type"))
        self.file_list.heading("size", text="Boyut", command=lambda: self.sort_file_list_by_column("size"))
        self.file_list.heading("date", text="Tarih", command=lambda: self.sort_file_list_by_column("date"))

        self.file_list.column("#0", width=420, anchor="w")
        self.file_list.column("type", width=110, anchor="center")
        self.file_list.column("size", width=130, anchor="e")
        self.file_list.column("date", width=155, anchor="center")

        from ib_ui.explorer.ib_file_type_colors import reapply_tree_tags_from_map, register_file_type_tree
        register_file_type_tree(
            self.file_list,
            reapply_cb=lambda: reapply_tree_tags_from_map(self.file_list, self.current_items_data),
        )

        self.file_list.bind("<Double-1>", self.on_file_double_click)
        self.file_list.bind("<Return>", self.on_file_double_click)
        self.file_list.bind("<BackSpace>", lambda e: (self.navigate_up_folder(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Up>", lambda e: (self.navigate_up_folder(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Left>", lambda e: (self.navigate_history_back(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Right>", lambda e: (self.navigate_history_forward(keep_focus=True), "break")[1])
        self.file_list.bind("<Control-a>", self.select_all_in_file_list)
        self.file_list.bind("<Control-A>", self.select_all_in_file_list)
        _mgr.bind_guarded(self, ("<Control-v>", "<Control-V>"), "main.tools.paste_path", self.handle_ctrl_v_shortcut, widget=self.file_list)
        self.file_list.bind("<Control-c>", self.copy_selected_to_clipboard)
        self.file_list.bind("<Control-C>", self.copy_selected_to_clipboard)
        self.file_list.bind("<Control-x>", self.cut_selected_to_clipboard)
        self.file_list.bind("<Control-X>", self.cut_selected_to_clipboard)
        _mgr.bind_guarded(self, ("<Delete>",), "main.ctx.file.delete", self.on_file_list_delete_key, widget=self.file_list)
        self.file_list.bind("<Button-3>", self.show_context_menu)
        self.file_list.bind("<<TreeviewSelect>>", self.on_file_selection_changed)
        self.file_list.bind("<Shift-Up>", lambda _e: self.extend_file_list_selection("up"))
        self.file_list.bind("<Shift-Down>", lambda _e: self.extend_file_list_selection("down"))
        self.file_list.bind("<Shift-Home>", lambda _e: self.extend_file_list_selection("home"))
        self.file_list.bind("<Shift-End>", lambda _e: self.extend_file_list_selection("end"))
        self.file_list.bind("<Shift-Prior>", lambda _e: self._scroll_preview_from_file_list(pages=-1))
        self.file_list.bind("<Shift-Next>", lambda _e: self._scroll_preview_from_file_list(pages=1))
        self.file_list.bind("<Control-Up>", lambda _e: self._scroll_preview_from_file_list(units=-4))
        self.file_list.bind("<Control-Down>", lambda _e: self._scroll_preview_from_file_list(units=4))
        self.file_list.bind("<space>", lambda _e: self._scroll_preview_from_file_list(pages=1, wide_only=True))
        self.file_list.bind("<Shift-space>", lambda _e: self._scroll_preview_from_file_list(pages=-1, wide_only=True))

    def build_action_bar(self):
        """En alt bardaki Analiz Sonuç Rozetleri ve Geri Dön / Analiz Et / Yedekle butonlarını oluşturur."""
        self.action_bar = ctk.CTkFrame(self.main_frame)
        self.action_bar.pack(fill="x", padx=6, pady=(4, 4))

        # Önce sağdaki buton alanını yerleştir (böylece soldaki etiketler uzun olsa bile butonlar asla sıkışmaz)
        buttons_area = ctk.CTkFrame(self.action_bar, fg_color="transparent")
        buttons_area.pack(side="right", padx=10, pady=8)

        self.restore_btn = ctk.CTkButton(
            buttons_area,
            text="⏪ Geri Dön",
            font=ctk.CTkFont(size=15, weight="bold"),
            width=140,
            height=46,
            fg_color="#6a1b9a",
            hover_color="#4a148c",
            command=self.open_restore_dialog
        )
        self.restore_btn.pack(side="left", padx=(0, 6))

        self.analyze_btn = ctk.CTkButton(
            buttons_area,
            text="🔍 Analiz Et",
            font=ctk.CTkFont(size=15, weight="bold"),
            width=150,
            height=46,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self.start_analysis
        )
        self.analyze_btn.pack(side="left", padx=6)
        self.analyze_btn.bind("<Button-3>", self.show_analyze_btn_context_menu)
        attach_tooltip(
            self.analyze_btn,
            "Analiz Et / Toplu Analiz",
            description="Sol tık: Aktif profili veya seçili öğeleri analiz eder.\nSağ tık: Çoklu profil Toplu Analiz penceresini açar.",
        )

        self._analysis_results_visible = False

        self.copy_btn = ctk.CTkButton(
            buttons_area,
            text="🚀 Yedekle",
            font=ctk.CTkFont(size=15, weight="bold"),
            width=150,
            height=46,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            state="disabled",
            command=self.start_copy_from_analysis
        )

        self.badges_area = ctk.CTkFrame(self.action_bar, fg_color="transparent")
        badges_area = self.badges_area

        top_badges = ctk.CTkFrame(badges_area, fg_color="transparent")
        top_badges.pack(fill="x", pady=(0, 4))

        self.badge_new = ctk.CTkLabel(
            top_badges,
            text="🟢 Yeni Dosya: 0 (0 B)",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1b3a24",
            text_color="#a5d6a7",
            corner_radius=12,
            padx=12,
            pady=4,
            cursor="hand2"
        )
        self.badge_new.pack(side="left", padx=(0, 6))
        self.badge_new.bind("<Button-1>", lambda _e: self.open_analysis_category_dialog("NEW"))

        self.badge_updated = ctk.CTkLabel(
            top_badges,
            text="🟡 Güncellenen: 0 (0 B)",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#4a3b10",
            text_color="#ffe082",
            corner_radius=12,
            padx=12,
            pady=4,
            cursor="hand2"
        )
        self.badge_updated.pack(side="left", padx=6)
        self.badge_updated.bind("<Button-1>", lambda _e: self.open_analysis_category_dialog("UPDATED"))

        self.badge_skipped = ctk.CTkLabel(
            top_badges,
            text="⚪ Atlanan: 0 (0 B)",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#373737",
            text_color="#e0e0e0",
            corner_radius=12,
            padx=12,
            pady=4,
            cursor="hand2"
        )
        self.badge_skipped.pack(side="left", padx=6)
        self.badge_skipped.bind("<Button-1>", lambda _e: self.open_analysis_category_dialog("SKIPPED"))

        self.badge_excluded = ctk.CTkLabel(
            top_badges,
            text="🚫 Filtrelenen: 0",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#4a1c1c",
            text_color="#ef9a9a",
            corner_radius=12,
            padx=12,
            pady=4,
            cursor="hand2"
        )
        self.badge_excluded.pack(side="left", padx=6)
        self.badge_excluded.bind("<Button-1>", lambda _e: self.open_analysis_category_dialog("EXCLUDED"))

        bottom_badges = ctk.CTkFrame(badges_area, fg_color="transparent")
        bottom_badges.pack(fill="x")

        self.badge_total = ctk.CTkLabel(
            bottom_badges,
            text="📦 Toplam Kopyalanacak: 0 Dosya (0 B) — Başlamak için 'Analiz Et' düğmesine basın",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color="#17385c",
            text_color="#bbdefb",
            corner_radius=12,
            padx=12,
            pady=5
        )
        self.badge_total.pack(side="left", padx=(0, 8))

        self.badge_deleted = ctk.CTkLabel(
            bottom_badges,
            text="Silinen: 0 (0 B)",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#3f1d38",
            text_color="#F7B1C8",
            corner_radius=12,
            padx=10,
            pady=5,
            cursor="hand2"
        )
        self.badge_deleted.bind("<Button-1>", lambda _e=None: self.open_analysis_category_dialog("DELETED"))

        self.analysis_progress_bar = ctk.CTkProgressBar(
            bottom_badges,
            width=150,
            height=16,
            progress_color="#42a5f5"
        )
        self.analysis_progress_bar.pack(side="left", padx=(4, 6))
        self.analysis_progress_bar.set(0.0)

        self.analysis_progress_label = ctk.CTkLabel(
            bottom_badges,
            text="%0",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9",
            width=78,
            anchor="w"
        )
        self.analysis_progress_label.pack(side="left")

        self.analysis_details_label = ctk.CTkLabel(
            badges_area,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            anchor="w"
        )
        self.analysis_details_label.pack(fill="x", pady=(4, 0))

    def set_analysis_results_visibility(self, visible):
        """Alt bardaki analiz rozetleri bilgi bölümünü ve Yedekle düğmesini görünür yapar veya gizler."""
        self._analysis_results_visible = bool(visible)
        badges = getattr(self, "badges_area", None)
        if badges is not None:
            try:
                if self._analysis_results_visible:
                    if not badges.winfo_manager():
                        badges.pack(side="left", fill="x", expand=True, padx=8, pady=6)
                else:
                    if badges.winfo_manager():
                        badges.pack_forget()
            except Exception:
                pass
        copy_btn = getattr(self, "copy_btn", None)
        if copy_btn is not None:
            mgr = getattr(self, "menu_manager", None)
            backup_allowed = True if mgr is None else bool(mgr.is_enabled("main.tools.backup"))
            should_show_copy = bool(self._analysis_results_visible and backup_allowed)
            try:
                if should_show_copy:
                    if not copy_btn.winfo_manager():
                        copy_btn.pack(side="left", padx=(6, 0))
                else:
                    if copy_btn.winfo_manager():
                        copy_btn.pack_forget()
            except Exception:
                pass

    def create_context_menu(self):
        """Sağ tıklama context menüsünü ve 'Dosya İşlemleri' alt menüsünü oluşturur."""
        menu_opts = dict(
            tearoff=0,
            background="#333333",
            foreground="white",
            activebackground="#1F6AA5",
            font=("Segoe UI", 14)
        )
        self.context_menu = Menu(self, **menu_opts)
        self.file_ops_menu = Menu(self.context_menu, **menu_opts)
        self.context_menu.add_command(label="Seçilenleri Analiz Et", command=self.start_analysis)
        self.context_menu.add_command(label="Klasörü Profile Ekle", command=self.add_selected_folder_to_profile)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Özellikler", command=self.show_file_properties)
