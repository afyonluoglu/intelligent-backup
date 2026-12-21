import os
import tkinter as tk
from tkinter import Menu, ttk
import customtkinter as ctk
from ib_ui.explorer.ib_window_utils import Debouncer, attach_tooltip, load_saved_font_size, save_font_size, sync_window_to_parent
from ib_ui.viewers.ib_markdown_editor_mixin import (
    MarkdownEditorMixin,
    PROTECTED_MD_CONTEXTS,
    detect_md_source_context,
)
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_md_insert_mixin import MarkdownInsertMixin
from ib_ui.viewers.ib_md_menu_mixin import MarkdownMenuMixin
from ib_ui.viewers.ib_md_ops_mixin import MarkdownOpsMixin
from ib_ui.viewers.ib_md_toolbar_mixin import MarkdownToolbarMixin
from ib_ui.viewers.ib_md_tools_mixin import MarkdownToolsMixin
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin


class MarkdownViewerDialog(
    ctk.CTkToplevel,
    MarkdownToolbarMixin,
    MarkdownMenuMixin,
    MarkdownOpsMixin,
    MarkdownInsertMixin,
    MarkdownToolsMixin,
    MarkdownEditorMixin,
    ViewerBaseMixin,
):
    """Markdown belgelerini dosya veya veritabanı içeriğinden biçimli görüntüleyen, düzenleyen ve kaydedebilen pencere."""

    def __init__(
        self,
        parent,
        file_path=None,
        item_data=None,
        diff_line_tags=None,
        *,
        content=None,
        document_title=None,
        read_only=None,
        source_context=None,
        on_save_callback=None,
        base_dir=None,
    ):
        """Markdown görüntüleyici/editör penceresini dosya veya veritabanı içeriğiyle başlatır."""
        super().__init__(parent)
        self.parent_app = parent
        self.db = getattr(parent, "db", None) or getattr(getattr(parent, "app_ref", None), "db", None)
        self.file_path = os.path.normpath(file_path) if file_path else ""
        self.item_data = item_data or {}
        self.diff_line_tags = diff_line_tags or {}
        self.document_title = (document_title or "").strip()
        self.on_save_callback = on_save_callback
        self.base_dir = base_dir if base_dir is not None else (os.path.dirname(self.file_path) if self.file_path else "")

        self.source_context = detect_md_source_context(
            self.file_path or None,
            source_context=source_context,
            has_memory_content=(content is not None),
        )
        self.is_protected_context = self.source_context in PROTECTED_MD_CONTEXTS
        if self.is_protected_context:
            self.read_only = True
        elif read_only is not None:
            self.read_only = bool(read_only)
        elif self.diff_line_tags:
            self.read_only = True
        elif self.source_context == "database" and not (content or "").strip():
            self.read_only = False
        else:
            self.read_only = True

        self.base_size = load_saved_font_size(self.db, "markdown_viewer_font_size", default=12, min_size=9, max_size=22)
        self.raw_mode = bool(self.diff_line_tags) or (not self.read_only)
        self.toc_visible = True
        self.is_dirty = False
        self.was_saved = False
        self.saved_content = None
        self.last_exported_path = ""
        self._saved_content_hash = ""
        self._disk_mtime = None
        self._disk_size = None
        self._line_ending = "\n"
        self._suppress_modified = False
        self._checking_external_change = False
        self._last_prompted_external_sig = None
        self._status_notice = ""
        self._toc_entries = []
        self._search_matches = []
        self._search_idx = -1
        self._md_search_debouncer = Debouncer(self)
        self._md_toc_debouncer = Debouncer(self)
        self._init_md_ops_state()
        self._init_md_visual_state()

        self._load_initial_content(initial_content=content)
        self._update_window_title()
        sync_window_to_parent(self, parent)

        self.minsize(780, 520)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._bind_window_shortcuts()
        self.enable_window_maximize()

        self.build_ui()
        self._build_md_menubar()
        self.render_document()
        self._refresh_mode_ui()
        self.after(40, self.doc_text.focus_set)

    def _bind_window_shortcuts(self):
        """Pencere düzeyindeki arama, değiştirme, kaydetme, dosya, mod geçişi ve görünüm kısayollarını bağlar."""
        self.bind("<Escape>", self._on_escape_key)
        self.bind("<Control-w>", lambda _e: self._on_close())
        self.bind("<Control-W>", lambda _e: self._on_close())
        self.bind("<Control-n>", self.new_document)
        self.bind("<Control-N>", self.new_document)
        self.bind("<Control-o>", self.open_markdown_file)
        self.bind("<Control-O>", self.open_markdown_file)
        self.bind("<Control-f>", lambda _e: self._focus_search())
        self.bind("<Control-F>", lambda _e: self._focus_search())
        self.bind("<Control-h>", lambda _e: self.toggle_replace_bar())
        self.bind("<Control-H>", lambda _e: self.toggle_replace_bar())
        self.bind("<Control-g>", self.goto_line_dialog)
        self.bind("<Control-G>", self.goto_line_dialog)
        self.bind("<F3>", lambda _e: (self.find_next(), "break")[1])
        self.bind("<Shift-F3>", lambda _e: (self.find_prev(), "break")[1])
        self.bind("<Control-s>", self._on_save_shortcut)
        self.bind("<Control-S>", self._on_save_shortcut)
        self.bind("<Control-Shift-s>", self._on_save_as_shortcut)
        self.bind("<Control-Shift-S>", self._on_save_as_shortcut)
        self.bind("<Control-e>", self._on_toggle_edit_shortcut)
        self.bind("<Control-E>", self._on_toggle_edit_shortcut)
        self.bind("<Control-r>", self._on_reload_shortcut)
        self.bind("<Control-R>", self._on_reload_shortcut)
        self.bind("<Control-Shift-o>", lambda _e: (self.toggle_toc(), "break")[1])
        self.bind("<Control-Shift-O>", lambda _e: (self.toggle_toc(), "break")[1])
        self.bind("<Control-Shift-p>", lambda _e: self.toggle_split_preview())
        self.bind("<Control-Shift-P>", lambda _e: self.toggle_split_preview())
        self.bind("<Control-Shift-b>", lambda _e: (self.preview_in_browser(), "break")[1])
        self.bind("<Control-Shift-B>", lambda _e: (self.preview_in_browser(), "break")[1])
        self.bind("<Control-Shift-c>", self.copy_rich_for_word)
        self.bind("<Control-Shift-C>", self.copy_rich_for_word)
        self.bind("<Alt-z>", self.toggle_wrap)
        self.bind("<Alt-Z>", self.toggle_wrap)
        self.bind("<Control-plus>", lambda _e: (self.change_font_size(1), "break")[1])
        self.bind("<Control-equal>", lambda _e: (self.change_font_size(1), "break")[1])
        self.bind("<Control-KP_Add>", lambda _e: (self.change_font_size(1), "break")[1])
        self.bind("<Control-minus>", lambda _e: (self.change_font_size(-1), "break")[1])
        self.bind("<Control-KP_Subtract>", lambda _e: (self.change_font_size(-1), "break")[1])
        self.bind("<Control-0>", self.reset_font_size)
        self.bind("<Control-KP_0>", self.reset_font_size)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<F1>", self.show_md_shortcuts_info)
        self.bind("<FocusIn>", self._on_window_focus_in)

    def _on_ctrl_mousewheel(self, event):
        """Ctrl + Fare tekerleği ile Markdown yazı tipi boyutunu büyütür veya küçültür."""
        delta = 1 if getattr(event, "delta", 0) > 0 else -1
        self.change_font_size(delta)
        return "break"

    def _on_save_shortcut(self, _event=None):
        """Ctrl+S kısayolu ile belgeyi dosyaya veya veritabanı geri-çağırımına kaydeder."""
        self.save_document()
        return "break"

    def _on_save_as_shortcut(self, _event=None):
        """Ctrl+Shift+S kısayolu ile mevcut içeriği bir .md dosyasına kaydeder."""
        self.save_file_as()
        return "break"

    def _on_toggle_edit_shortcut(self, _event=None):
        """Ctrl+E kısayolu ile salt-okunur önizleme ve düzenleme modu arasında geçiş yapar."""
        self.on_edit_mode_button_click()
        return "break"

    def _on_reload_shortcut(self, _event=None):
        """Ctrl+R kısayolu ile yerel dosyayı diskten yeniden yükler."""
        if self.file_path and self.source_context != "database":
            self.reload_from_disk()
        return "break"

    def _on_window_focus_in(self, event):
        """Pencere odaklandığında yerel dosyada dış değişiklik olup olmadığını denetler."""
        if event is not None and event.widget is not self:
            return
        self.check_external_change(for_save=False)

    def build_ui(self):
        """Üst araç çubuğunu, düzenleme biçimlendirme çubuğunu, İçindekiler panelini, belge alanını ve durum çubuğunu oluşturur."""
        toolbar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=6)
        toolbar.pack(fill="x", padx=10, pady=(10, 4))

        summary_info = self._format_header_info()
        size_str = self.item_data.get("size", "")
        full_tooltip_info = f"{self._get_document_display_name()}  ({self.line_count:,} satır" + (
            f", {size_str})" if size_str else ")"
        )
        self._header_info_font = ctk.CTkFont(size=13, weight="bold")
        self.header_info_box = ctk.CTkFrame(
            toolbar, width=self.HEADER_INFO_MAX_WIDTH, height=28, fg_color="transparent"
        )
        self.header_info_box.pack(side="left", padx=(12, 8), pady=6)
        self.header_info_box.pack_propagate(False)
        self.header_info_lbl = ctk.CTkLabel(
            self.header_info_box,
            text=self._fit_header_info_text(summary_info),
            font=self._header_info_font,
            text_color="#90caf9",
            anchor="w",
        )
        self.header_info_lbl.pack(fill="both", expand=True)
        self._header_info_tooltip = attach_tooltip(
            self.header_info_lbl, "Dosya Özeti", description=full_tooltip_info, shortcut="<Yok>"
        )

        self.edit_mode_btn = ctk.CTkButton(
            toolbar, text="Düzenle", width=128, height=28, fg_color="#455a64", hover_color="#546e7a",
            command=self.on_edit_mode_button_click,
        )
        self.edit_mode_btn.pack(side="left", padx=(0, 4), pady=6)

        self.save_btn = ctk.CTkButton(
            toolbar, text="Kaydet", width=86, height=28, fg_color="#37474f", hover_color="#455a64",
            command=self.save_document,
        )
        self.save_btn.pack(side="left", padx=(0, 4), pady=6)

        self.toc_btn = ctk.CTkButton(
            toolbar, text="İçindekiler", width=100, height=28, fg_color="#1f538d",
            command=self.toggle_toc,
        )
        self.toc_btn.pack(side="left", padx=3)

        self.split_btn = ctk.CTkButton(
            toolbar, text="◫ Bölünmüş", width=94, height=28, fg_color="#37474f", hover_color="#455a64",
            command=self.toggle_split_preview,
        )
        self.split_btn.pack(side="left", padx=2)

        self.mode_btn = ctk.CTkButton(
            toolbar,
            text="Biçimli MD" if self.raw_mode else "Ham Kaynak",
            width=102,
            height=28,
            fg_color="#1f538d" if self.raw_mode else "#37474f",
            command=self.toggle_raw_mode,
        )
        self.mode_btn.pack(side="left", padx=3)

        self.search_var = ctk.StringVar()
        self.search_entry = ctk.CTkEntry(
            toolbar, textvariable=self.search_var, placeholder_text="🔎 Belgede ara (Ctrl+F)...",
            width=175, height=28, font=ctk.CTkFont(size=12),
        )
        self.search_entry.pack(side="left", padx=(6, 4), pady=6)
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind(
            "<KeyRelease>",
            lambda e: self._on_search_entry_key_release(e, lambda cb: self._md_search_debouncer.schedule("md_search", 220, cb)),
        )

        btn_prev = ctk.CTkButton(toolbar, text="▲", width=26, height=28, fg_color="#37474f", command=self.find_prev)
        btn_prev.pack(side="left", padx=1)
        btn_next = ctk.CTkButton(toolbar, text="▼", width=26, height=28, fg_color="#37474f", command=self.find_next)
        btn_next.pack(side="left", padx=1)
        self.search_count_lbl = ctk.CTkLabel(toolbar, text="", width=48, font=ctk.CTkFont(size=11), text_color="#b0bec5")
        self.search_count_lbl.pack(side="left", padx=(3, 4))

        btn_close = ctk.CTkButton(
            toolbar, text="❌ Kapat", width=74, height=28, fg_color="#b71c1c", hover_color="#7f0000",
            command=self._on_close,
        )
        btn_close.pack(side="right", padx=(4, 10))
        self.folder_btn = ctk.CTkButton(
            toolbar, text="Klasör", width=74, height=28, fg_color="#455a64", command=self.open_containing_folder
        )
        if self.file_path:
            self.folder_btn.pack(side="right", padx=2)
        self.export_btn = ctk.CTkButton(
            toolbar, text="Farklı Kaydet", width=140, height=28, fg_color="#455a64", hover_color="#546e7a",
            command=self.save_file_as,
        )
        self.export_btn.pack(side="right", padx=2)
        btn_copy = ctk.CTkButton(toolbar, text="Kopyala", width=80, height=28, fg_color="#1f538d", command=self.copy_all_markdown)
        btn_copy.pack(side="right", padx=2)
        self.browser_btn = ctk.CTkButton(
            toolbar, text="🌐 Tarayıcı", width=94, height=28, fg_color="#37474f", hover_color="#455a64",
            command=self.preview_in_browser,
        )
        self.browser_btn.pack(side="right", padx=2)

        for w_btn, t_title, t_sc, t_desc in (
            (self.edit_mode_btn, "Düzenle / Önizleme Geçişi", "Ctrl+E", "Salt-okunur biçimli önizleme ile Markdown düzenleme modu arasında geçiş yapar."),
            (self.save_btn, "Belgeyi Kaydet", "Ctrl+S", "Yapılan değişiklikleri yerel dosyaya veya veritabanına kaydeder."),
            (self.toc_btn, "İçindekiler Paneli", "Ctrl+Shift+O", "Soldaki başlık ağacı (İçindekiler) panelini açar veya kapatır."),
            (self.split_btn, "Canlı Bölünmüş Önizleme", "Ctrl+Shift+P", "Solda ham Markdown, sağda canlı biçimli önizlemeyi yan yana gösterir."),
            (self.mode_btn, "Biçimli / Ham Kaynak", "", "Salt-okunur modda biçimli görünüm ile ham Markdown metni arasında geçer."),
            (btn_prev, "Önceki Eşleşme", "Shift+F3", "Aranan metnin bir önceki konumuna gider."),
            (btn_next, "Sonraki Eşleşme", "F3", "Aranan metnin bir sonraki konumuna gider."),
            (btn_copy, "Tümünü Kopyala", "", "Belgenin ham Markdown kaynağını panoya kopyalar."),
            (self.browser_btn, "Tarayıcıda Önizle", "Ctrl+Shift+B", "Belgeyi gömülü HTML ve rozetlerle birlikte varsayılan web tarayıcısında açar."),
            (self.export_btn, "Dosyaya Kaydet / Farklı Kaydet", "Ctrl+Shift+S", "İçeriği yeni bir .md dosyasına kaydeder."),
            (self.folder_btn, "Klasörü Aç", "", "Belgenin bulunduğu klasörü Windows Gezgini'nde açar."),
            (btn_close, "Pencereyi Kapat", "Ctrl+W", "Markdown Editör penceresini kapatır."),
        ):
            attach_tooltip(w_btn, t_title, description=t_desc, shortcut=t_sc)

        self._build_replace_bar()

        # Düzenleme Modu Markdown Biçimlendirme Çubuğu
        self.format_bar = ctk.CTkFrame(self, fg_color="#1e232c", corner_radius=6)
        self._build_md_format_bar_buttons()

        # Ana Alan: Sol İçindekiler + Sağ Markdown Belge Alanı
        self.body_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.body_frame.pack(fill="both", expand=True, padx=10, pady=(2, 4))

        self.toc_frame = ctk.CTkFrame(self.body_frame, width=250, fg_color="#1b1f27", corner_radius=8)
        self.toc_frame.pack(side="left", fill="y", padx=(0, 6))
        self.toc_frame.pack_propagate(False)

        ctk.CTkLabel(
            self.toc_frame, text="Başlıklar", font=ctk.CTkFont(size=13, weight="bold"), text_color="#90caf9"
        ).pack(anchor="w", padx=12, pady=(10, 4))

        self.toc_scroll = ctk.CTkScrollableFrame(self.toc_frame, fg_color="transparent")
        self.toc_scroll.pack(fill="both", expand=True, padx=4, pady=(0, 6))

        self.editor_paned = tk.PanedWindow(
            self.body_frame, orient="horizontal", bg="#232730", sashwidth=5, sashrelief="flat", bd=0
        )
        self.editor_paned.pack(side="right", fill="both", expand=True)

        self.doc_wrap = tk.Frame(self.editor_paned, bg="#181b20", bd=0)
        self.editor_paned.add(self.doc_wrap, minsize=260, stretch="always")
        self._build_split_preview_panel(self.editor_paned)

        self.v_scroll = ttk.Scrollbar(self.doc_wrap, orient="vertical", command=self._on_doc_v_scroll)
        self.v_scroll.pack(side="right", fill="y")
        self._build_md_gutter(self.doc_wrap)

        self.doc_text = tk.Text(
            self.doc_wrap,
            bg="#181b20",
            fg="#e6edf3",
            insertbackground="#ffffff",
            selectbackground="#264f78",
            font=("Segoe UI", self.base_size),
            wrap="word",
            undo=True,
            autoseparators=True,
            maxundo=-1,
            padx=20,
            pady=14,
            bd=0,
            highlightthickness=0,
            yscrollcommand=self._sync_doc_yscroll,
        )
        self.doc_text.pack(side="left", fill="both", expand=True)

        self.doc_text.tag_configure("search_match", background="#613214", foreground="#ffffff")
        self.doc_text.tag_configure("search_current", background="#a35d00", foreground="#ffffff")
        self.doc_text.tag_configure("search_active", background="#a35d00", foreground="#ffffff")

        self.doc_text.bind("<Key>", self._on_doc_key)
        self.doc_text.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.doc_text.bind("<<Modified>>", self._on_text_modified)
        self.doc_text.bind("<Control-z>", self.undo_edit)
        self.doc_text.bind("<Control-Z>", self.undo_edit)
        self.doc_text.bind("<Control-y>", self.redo_edit)
        self.doc_text.bind("<Control-Y>", self.redo_edit)
        self.doc_text.bind("<Control-Shift-z>", self.redo_edit)
        self.doc_text.bind("<Control-Shift-Z>", self.redo_edit)
        self.doc_text.bind("<Control-a>", self.select_all_text)
        self.doc_text.bind("<Control-A>", self.select_all_text)
        self.doc_text.bind("<Control-x>", self.cut_selected_text)
        self.doc_text.bind("<Control-X>", self.cut_selected_text)
        self.doc_text.bind("<Control-c>", self._on_doc_copy_shortcut)
        self.doc_text.bind("<Control-C>", self._on_doc_copy_shortcut)
        self.doc_text.bind("<Control-Shift-c>", self.copy_rich_for_word)
        self.doc_text.bind("<Control-Shift-C>", self.copy_rich_for_word)
        self.doc_text.bind("<Control-v>", self.paste_from_clipboard)
        self.doc_text.bind("<Control-V>", self.paste_from_clipboard)
        self.doc_text.bind("<Control-b>", lambda _e: self.md_wrap_selection("**", "**", "kalın") if not self.read_only else "break")
        self.doc_text.bind("<Control-B>", lambda _e: self.md_wrap_selection("**", "**", "kalın") if not self.read_only else "break")
        self.doc_text.bind("<Control-i>", lambda _e: self.md_wrap_selection("*", "*", "italik") if not self.read_only else "break")
        self.doc_text.bind("<Control-I>", lambda _e: self.md_wrap_selection("*", "*", "italik") if not self.read_only else "break")
        self.doc_text.bind("<Return>", self._on_smart_enter)
        self.doc_text.bind("<Tab>", self.indent_selection_or_line)
        self.doc_text.bind("<Shift-Tab>", self.dedent_selection_or_line)
        self.doc_text.bind("<ISO_Left_Tab>", self.dedent_selection_or_line)
        self.doc_text.bind("<Control-d>", self.duplicate_selection_or_line)
        self.doc_text.bind("<Control-D>", self.duplicate_selection_or_line)
        self.doc_text.bind("<Alt-Up>", lambda _e: self.move_lines_vertical(-1))
        self.doc_text.bind("<Alt-Down>", lambda _e: self.move_lines_vertical(1))
        self.doc_text.bind("<Control-Shift-k>", self.delete_current_line)
        self.doc_text.bind("<Control-Shift-K>", self.delete_current_line)
        self._bind_md_insert_shortcuts()
        self.doc_text.bind("<Button-1>", lambda _e: self.after(10, self._update_header_and_status))
        self.doc_text.bind("<KeyRelease>", lambda _e: self._update_header_and_status())
        self.doc_text.bind("<Button-3>", self.show_context_menu)

        self.context_menu = Menu(
            self, tearoff=0, background="#333842", foreground="white",
            activebackground="#1f538d", activeforeground="white", font=("Segoe UI", 11),
        )

        status_bar = ctk.CTkFrame(self, fg_color="#232730", height=26, corner_radius=6)
        status_bar.pack(fill="x", padx=10, pady=(0, 8))
        status_bar.pack_propagate(False)
        self.status_lbl = ctk.CTkLabel(
            status_bar,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#b0bec5",
            anchor="w",
        )
        self.status_lbl.pack(side="left", padx=10)
        self._update_header_and_status()

    def _on_doc_key(self, event):
        """Salt-okunur modda yazma tuşlarını engeller; F1/F3/Escape ve Alt kısayollarını pencereye iletir."""
        if self.read_only:
            if event.keysym in ("F1", "F3", "Escape") or (event.state & 0x20000):
                return None
            return self._on_readonly_key(event)
        return None

    def _on_doc_copy_shortcut(self, _event=None):
        """Biçimli salt-okunur modda gömülü renkli emojileri gerçek Unicode karakter olarak panoya kopyalar."""
        if self.read_only and not self.raw_mode:
            self.copy_selected_text()
            return "break"
        return None

    def on_edit_mode_button_click(self):
        """Düzenle/Önizleme düğmesine tıklandığında korumalı bağlamda farklı kaydetmeyi, aksi halde mod geçişini yürütür."""
        if self.is_protected_context:
            self.save_copy_and_edit()
            return
        self.set_read_only(not self.read_only)

    def set_read_only(self, read_only):
        """Salt-okunur görüntüleme ve Markdown düzenleme modları arasında kaydedilmemiş içeriği koruyarak geçiş yapar."""
        target = True if self.is_protected_context else bool(read_only)
        if target == self.read_only:
            return
        if target and getattr(self, "replace_bar_visible", False):
            self.toggle_replace_bar(show=False)
        if target and getattr(self, "split_preview_visible", False):
            self.toggle_split_preview(show=False)
        if not self.read_only and target:
            self.full_text = self.doc_text.get("1.0", "end-1c")
            self._recompute_text_stats(self.full_text)
            self.raw_mode = False
        elif self.read_only and not target:
            self.raw_mode = True
        self.read_only = target
        self._status_notice = ""
        self.render_document()
        self._refresh_mode_ui()
        if not self.read_only:
            self.doc_text.focus_set()

    def render_document(self):
        """Belgeyi aktif moda (Düzenleme, Ham Kaynak veya Biçimli Markdown) göre çizer ve İçindekiler listesini günceller."""
        prev_suppress = self._suppress_modified
        self._suppress_modified = True
        try:
            self.doc_text.configure(state="normal")
            self.doc_text.delete("1.0", "end")
            self._toc_entries = []

            if not self.read_only or self.raw_mode:
                self.doc_text.configure(font=("Consolas", self.base_size))
                self.doc_text.insert("1.0", self.full_text)
                self._apply_raw_md_highlight_now()
                if self.read_only and self.diff_line_tags:
                    self.apply_diff_line_tags(self.doc_text, self.diff_line_tags)
                self._toc_entries = self._extract_raw_toc_entries(self.full_text)
                if not self.read_only:
                    self.doc_text.edit_reset()
            else:
                self.doc_text.configure(font=("Segoe UI", self.base_size))
                render_markdown_to_text(
                    self.doc_text,
                    self.full_text,
                    base_size=self.base_size,
                    toc_out=self._toc_entries,
                    base_dir=self.base_dir or (os.path.dirname(self.file_path) if self.file_path else ""),
                    img_max_w=520,
                )

            self.doc_text.configure(state="disabled" if self.read_only else "normal")
            self.doc_text.edit_modified(False)
        finally:
            self._suppress_modified = prev_suppress

        self._refresh_gutter_visibility_and_numbers(force=True)
        if getattr(self, "split_preview_visible", False):
            self.refresh_split_preview_now()
        self._rebuild_toc()
        if self.search_var.get():
            self.perform_search()

    def _rebuild_toc(self):
        """Belgeden çıkarılan başlıkları sol İçindekiler paneline yerleştirir."""
        for child in self.toc_scroll.winfo_children():
            child.destroy()

        if not self._toc_entries:
            ctk.CTkLabel(
                self.toc_scroll,
                text="Başlık bulunamadı",
                font=ctk.CTkFont(size=11),
                text_color="#8a94a6",
            ).pack(anchor="w", padx=8, pady=6)
            return

        for lvl, title, idx in self._toc_entries:
            indent = (lvl - 1) * 10
            disp = title if len(title) <= 28 else title[:25] + "..."
            ctk.CTkButton(
                self.toc_scroll,
                text=disp,
                anchor="w",
                height=24,
                fg_color="transparent",
                hover_color="#2a3140",
                text_color="#90caf9" if lvl <= 2 else "#cfd8dc",
                font=ctk.CTkFont(size=12 if lvl <= 2 else 11, weight="bold" if lvl == 1 else "normal"),
                command=lambda target=idx: self._jump_to_toc_index(target),
            ).pack(fill="x", padx=(6 + indent, 4), pady=1)

    def _jump_to_toc_index(self, target_index):
        """İçindekiler başlığına tıklandığında belgeyi ilgili satıra kaydırır ve düzenleme modunda imleci taşır."""
        self.doc_text.see(target_index)
        if not self.read_only:
            self.doc_text.mark_set("insert", target_index)
            self.doc_text.focus_set()

    def toggle_toc(self):
        """Sol İçindekiler panelini gösterir veya gizler."""
        self.toc_visible = not self.toc_visible
        if self.toc_visible:
            before_target = getattr(self, "editor_paned", None) or self.doc_wrap
            self.toc_frame.pack(side="left", fill="y", padx=(0, 6), before=before_target)
        else:
            self.toc_frame.pack_forget()
        self.toc_btn.configure(fg_color="#1f538d" if self.toc_visible else "#37474f")

    def toggle_raw_mode(self):
        """Salt-okunur modda Biçimli Markdown görünümü ile ham kaynak metin görünümü arasında geçiş yapar."""
        if not self.read_only:
            self.set_read_only(True)
            return
        self.raw_mode = not self.raw_mode
        self._refresh_mode_ui()
        self.render_document()

    def change_font_size(self, delta):
        """Belge yazı tipi boyutunu artırır/azaltır ve tercihi veritabanına kaydeder."""
        if not self.read_only:
            self.full_text = self.doc_text.get("1.0", "end-1c")
        self.base_size = max(9, min(22, self.base_size + delta))
        save_font_size(self.db, "markdown_viewer_font_size", self.base_size)
        if not self.read_only:
            self.doc_text.configure(font=("Consolas", self.base_size))
            self._apply_raw_md_highlight_now()
            self._refresh_gutter_visibility_and_numbers(force=True)
            if getattr(self, "split_preview_visible", False):
                self.refresh_split_preview_now()
        else:
            self.render_document()

    def copy_all_markdown(self):
        """Markdown belgesinin güncel ham kaynak içeriğini panoya kopyalar."""
        self.full_text = self.get_content()
        self._copy_full_text_to_clipboard("Markdown içeriğinin tamamı panoya kopyalandı.")

    def show_context_menu(self, event):
        """Belge alanında sağ tıklandığında düzenleme, kaydetme, görünüm ve kopyalama bağlam menüsünü açar."""
        extra = []
        if not self.read_only:
            extra.extend((
                ("↩️ Geri Al (Ctrl+Z)", self.undo_edit),
                ("↪️ Yinele (Ctrl+Y)", self.redo_edit),
                ("✂️ Kes (Ctrl+X)", self.cut_selected_text),
                ("📥 Yapıştır (Ctrl+V)", self.paste_from_clipboard),
                ("💾 Kaydet (Ctrl+S)", self.save_document),
                ("📄 Dosyaya Kaydet (Ctrl+Shift+S)", self.save_file_as),
                ("👁️ Biçimli Önizleme (Ctrl+E)", self.on_edit_mode_button_click),
            ))
        else:
            if not self.is_protected_context:
                extra.append(("✏️ Düzenleme Moduna Geç (Ctrl+E)", self.on_edit_mode_button_click))
            else:
                extra.append(("🔒 Farklı Kaydet ve Düzenle", self.save_copy_and_edit))
            extra.append(("📄 Dosyaya Kaydet (Ctrl+Shift+S)", self.save_file_as))
            extra.append(("👁️ Biçimli / Ham Kaynak Geçişi", self.toggle_raw_mode))
        extra.append(("🎨 Biçimli Kopyala (Word) (Ctrl+Shift+C)", self.copy_rich_for_word))
        extra.append(("🌐 Tarayıcıda Önizle (Ctrl+Shift+B)", self.preview_in_browser))
        extra.append(("📑 İçindekiler Panelini Aç/Kapat", self.toggle_toc))

        self._show_standard_context_menu(
            event,
            copy_all_label="📑 Tüm Markdown Kaynağını Kopyala",
            copy_all_cmd=self.copy_all_markdown,
            extra_commands=tuple(extra),
        )
