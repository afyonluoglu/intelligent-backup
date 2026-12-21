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

    def build_main_ui(self):
        """Ana ekranın 4 katmanlı modern kullanıcı arayüzünü oluşturur."""
        self.build_menu_bar()
        self.bind("<F5>", lambda _e: self.refresh_current_folder())
        self.bind("<F1>", lambda _e: self.open_shortcuts_dialog())
        self.bind("<Control-t>", lambda _e: self.tabs_bar.add_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-T>", lambda _e: self.tabs_bar.add_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-w>", lambda _e: self.tabs_bar.close_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-W>", lambda _e: self.tabs_bar.close_tab() if hasattr(self, "tabs_bar") else None)
        self.bind("<Control-q>", lambda _e: self._toggle_preview_shortcut())
        self.bind("<Control-Q>", lambda _e: self._toggle_preview_shortcut())
        self.bind("<Control-f>", self.focus_file_filter_entry)
        self.bind("<Control-F>", self.focus_file_filter_entry)
        self.bind("<Control-Shift-F>", lambda _e: self.open_advanced_search_dialog())
        self.bind("<Control-Shift-f>", lambda _e: self.open_advanced_search_dialog())
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.build_top_bar()
        self.build_bookmarks_bar()
        self.build_explorer_area()
        self.build_action_bar()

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
        """Ana pencerenin üst kısmında Genel, Görünüm, Araçlar ve Yardım menülerini oluşturur."""
        self.menubar = Menu(self)
        menu_opts = {
            "tearoff": 0,
            "background": "#40496D",
            "foreground": "white",
            "activebackground": "#2B6EBB",
            "activeforeground": "white",
            "font": ("Segoe UI", 13),
        }

        self.genel_menu = Menu(self.menubar, **menu_opts)
        self.genel_menu.add_command(label="Rapor", command=self.open_reports_dialog)
        self.genel_menu.add_command(label="Geri Dön / Versiyon Geçmişi", command=self.open_restore_dialog)
        self.genel_menu.add_separator()
        self.genel_menu.add_command(label="Çıkış", command=self.destroy)
        self.menubar.add_cascade(label="Genel", menu=self.genel_menu)

        self.show_bookmarks_var = tk.BooleanVar(value=True)
        self.show_preview_var = tk.BooleanVar(value=False)
        self.view_menu = Menu(self.menubar, **menu_opts)
        self.view_menu.add_checkbutton(
            label="Hızlı Ön İzleme (Ctrl+Q)", variable=self.show_preview_var,
            command=self.toggle_preview_pane
        )
        self.view_menu.add_checkbutton(
            label="Yer İmleri Çubuğu", variable=self.show_bookmarks_var,
            command=self.toggle_bookmarks_bar
        )
        self.view_menu.add_separator()
        self.theme_var = tk.StringVar(value="dark")
        self.theme_menu = Menu(self.view_menu, **menu_opts)
        for t_key in THEME_ORDER:
            self.theme_menu.add_radiobutton(
                label=THEMES[t_key]["label"],
                variable=self.theme_var,
                value=t_key,
                command=lambda k=t_key: self.apply_ui_theme(k),
            )
        self.view_menu.add_cascade(label="Tema", menu=self.theme_menu)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="Klasörü Yenile (F5)", command=self.refresh_current_folder)
        self.menubar.add_cascade(label="Görünüm", menu=self.view_menu)

        self.tools_menu = Menu(self.menubar, **menu_opts)
        self.tools_menu.add_command(label="Gelişmiş Arama... (Ctrl+Shift+F)", command=self.open_advanced_search_dialog)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label="Toplu Analiz...", command=self.open_batch_analysis_dialog)
        self.tools_menu.add_command(label="Seçili Klasör Özellikleri", command=self.show_file_properties)
        self.tools_menu.add_command(label="Yeni Yedekleme Profili", command=self.open_new_profile_dialog)
        self.tools_menu.add_command(label="Geri Dön / Versiyon Geçmişi", command=self.open_restore_dialog)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label="Profilleri Dışa Aktar (JSON)...", command=self.export_profiles_json_action)
        self.tools_menu.add_command(label="Profilleri İçe Aktar (JSON)...", command=self.import_profiles_json_action)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label="Panodaki Yola Git (Ctrl+V)", command=self.paste_path_from_clipboard)
        self.menubar.add_cascade(label="Araçlar", menu=self.tools_menu)

        self.editor_menu = Menu(self.menubar, **menu_opts)
        self.editor_menu.add_command(label="Python Editör", command=self.open_python_editor_dialog)
        self.editor_menu.add_command(label="Markdown (MD) Editör", command=self.open_markdown_editor_dialog)
        self.editor_menu.add_command(label="JSON Editör", command=self.open_json_editor_dialog)
        self.menubar.add_cascade(label="Editörler", menu=self.editor_menu)

        self.help_menu = Menu(self.menubar, **menu_opts)
        self.help_menu.add_command(label="Detay Yardım", command=self.open_detailed_help_html)
        self.help_menu.add_command(label="Klavye Kısayolları Rehberi (F1)", command=self.open_shortcuts_dialog)
        self.help_menu.add_command(label="Hata Günlüğünü Aç (ib_app.log)", command=self.open_app_log_file)
        self.help_menu.add_separator()
        self.help_menu.add_command(label="Program Hakkında", command=self.show_about_dialog)
        self.menubar.add_cascade(label="Yardım", menu=self.help_menu)

        self.configure(menu=self.menubar)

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
        self.profile_combo.pack(side="left", padx=6, pady=8)

        self.new_profile_btn = ctk.CTkButton(
            self.profile_card,
            text="➕ Yeni",
            width=72,
            height=30,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            command=self.open_new_profile_dialog
        )
        self.new_profile_btn.pack(side="left", padx=4, pady=8)

        self.edit_profile_btn = ctk.CTkButton(
            self.profile_card,
            text="✏️ Düzenle",
            width=86,
            height=30,
            command=self.open_edit_profile_dialog
        )
        self.edit_profile_btn.pack(side="left", padx=4, pady=8)

        self.del_profile_btn = ctk.CTkButton(
            self.profile_card,
            text="🗑️ Sil",
            width=66,
            height=30,
            fg_color="#b71c1c",
            hover_color="#7f0000",
            command=self.delete_current_profile
        )
        self.del_profile_btn.pack(side="left", padx=(4, 10), pady=8)

        # Sol Kart: Cihaz Seçimi ve Sabit Genişlikli Durum Kutusu
        self.device_card = ctk.CTkFrame(self.top_bar)
        self.device_card.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.label = ctk.CTkLabel(
            self.device_card,
            text="Cihaz Seçin:",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.label.pack(side="left", padx=(12, 6), pady=8)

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

        self.refresh_btn = ctk.CTkButton(
            self.device_card,
            text="🔄 Yenile",
            command=self.refresh_drives,
            width=84,
            height=30
        )
        self.refresh_btn.pack(side="left", padx=6, pady=8)

        self.status_label = ctk.CTkLabel(
            self.device_card,
            text="Cihaz bekleniyor...",
            width=285,
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1b3a24",
            text_color="#a5d6a7",
            corner_radius=12,
            padx=10,
            pady=4
        )
        self.status_label.pack(side="left", padx=8, pady=8)

    def set_status_text(self, text, max_chars=36):
        """Üstteki yeşil durum kutusunun genişliği değişmeden (kırpışma olmadan) metnini günceller."""
        clean_str = str(text or "").strip()
        if len(clean_str) > max_chars:
            clean_str = clean_str[:max_chars - 3] + "..."
        if hasattr(self, "status_label"):
            self.status_label.configure(text=clean_str)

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
        style.configure("Explorer.Treeview", font=("Segoe UI", 13))  # Sağ Tablo font boyutu

        self.folder_tree.bind("<<TreeviewSelect>>", self.on_folder_selected)
        self.folder_tree.bind("<<TreeviewOpen>>", self.on_folder_expanded)
        self.folder_tree.bind("<Button-1>", self.on_folder_tree_click)
        self.folder_tree.bind("<Button-3>", self.show_tree_context_menu)
        self.folder_tree.bind("<Control-v>", self.paste_path_from_clipboard)
        self.folder_tree.bind("<Control-V>", self.paste_path_from_clipboard)

        # Sağ Kenar: Hızlı Ön İzleme Bölmesi (varsayılan gizli, Ctrl+Q ile açılır)
        self.preview_pane = PreviewPane(self.explorer_frame, app=self)

        # Sağ Panel: Dosya ve Klasör Listesi
        self.file_list_frame = ctk.CTkFrame(self.explorer_frame)
        self.file_list_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))

        # Sekmeli Klasör Gezintisi Çubuğu
        self.tabs_bar = ExplorerTabsBar(self.file_list_frame, app=self)
        self.tabs_bar.pack(fill="x", padx=10, pady=(6, 0))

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
        self.file_filter_entry.bind("<Escape>", lambda e: self.clear_file_list_filter())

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

        self.select_all_btn = ctk.CTkButton(
            self.file_header,
            text="☑️ Tümünü Seç",
            width=115,
            height=28,
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.select_all_in_file_list
        )
        self.select_all_btn.pack(side="right", padx=4)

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

        self.file_list.tag_configure("row_python", foreground="#6BFD47")
        self.file_list.tag_configure("row_markdown", foreground="#67e8f9")
        self.file_list.tag_configure("row_json", foreground="#fbbf24")
        self.file_list.tag_configure("row_word", foreground="#c084fc")

        self.file_list.bind("<Double-1>", self.on_file_double_click)
        self.file_list.bind("<Return>", self.on_file_double_click)
        self.file_list.bind("<BackSpace>", lambda e: (self.navigate_up_folder(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Up>", lambda e: (self.navigate_up_folder(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Left>", lambda e: (self.navigate_history_back(keep_focus=True), "break")[1])
        self.file_list.bind("<Alt-Right>", lambda e: (self.navigate_history_forward(keep_focus=True), "break")[1])
        self.file_list.bind("<Control-a>", self.select_all_in_file_list)
        self.file_list.bind("<Control-A>", self.select_all_in_file_list)
        self.file_list.bind("<Control-v>", self.paste_path_from_clipboard)
        self.file_list.bind("<Control-V>", self.paste_path_from_clipboard)
        self.file_list.bind("<Button-3>", self.show_context_menu)
        self.file_list.bind("<<TreeviewSelect>>", self.on_file_selection_changed)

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
        self.copy_btn.pack(side="left", padx=(6, 0))

        badges_area = ctk.CTkFrame(self.action_bar, fg_color="transparent")
        badges_area.pack(side="left", fill="x", expand=True, padx=8, pady=6)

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
        self.context_menu.add_command(label="🔍 Seçilenleri Analiz Et", command=self.start_analysis)
        self.context_menu.add_command(label="📌 Klasörü Profile Ekle", command=self.add_selected_folder_to_profile)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="ℹ️ Özellikler", command=self.show_file_properties)
