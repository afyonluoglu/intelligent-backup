"""Word (.docx) belgeleri için salt-okunur tam ekran okuyucu, yakınlaştırma ve İçindekiler ağacı penceresi."""

import os
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_core.ib_safety_utils import safe_open_file
from ib_ui.explorer.ib_window_utils import Debouncer, WidgetTooltip, sync_window_to_parent
from ib_ui.viewers.ib_docx_export_mixin import DocxExportMixin
from ib_ui.viewers.ib_docx_media_mixin import DocxMediaMixin
from ib_ui.viewers.ib_docx_menu_mixin import DocxMenuMixin
from ib_ui.viewers.ib_docx_nav_mixin import DocxNavMixin
from ib_ui.viewers.ib_docx_rich_renderer import DocxRichRenderer, PAPER_BG, PAPER_FG
from ib_ui.viewers.ib_docx_search_mixin import DocxSearchMixin
from ib_ui.viewers.ib_docx_sidebar_mixin import DocxSidebarMixin, scroll_text_index_to_top
from ib_ui.viewers.ib_docx_table_ops import DocxTableOpsMixin
from ib_ui.viewers.ib_docx_theme_mixin import DocxThemeMixin
from ib_ui.viewers.ib_docx_ux_mixin import DocxUxMixin
from ib_ui.viewers.ib_docx_version_mixin import DocxVersionMixin
from ib_ui.viewers.ib_docx_viewer_helpers import (
    _collect_rich_plain_text,
    load_docx_sidebar_width,
    measure_docx_sidebar_width,
    open_docx_item_in_viewer,
    open_safe_hyperlink,
    render_docx_to_text,
    save_docx_sidebar_width,
)
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin

__all__ = [
    "DocxViewerDialog",
    "_collect_rich_plain_text",
    "open_docx_item_in_viewer",
    "render_docx_to_text",
]


class DocxViewerDialog(ctk.CTkToplevel, DocxSearchMixin, DocxUxMixin, DocxThemeMixin, DocxNavMixin, DocxSidebarMixin, DocxMediaMixin, DocxTableOpsMixin, DocxExportMixin, DocxVersionMixin, DocxMenuMixin, ViewerBaseMixin):
    """Word (.docx) dosyaları için İçindekiler ağacı, arama, yakınlaştırma ve görselli tam ekran okuyucu."""

    MIN_FONT_SIZE = 9
    MAX_FONT_SIZE = 22
    DEFAULT_FONT_SIZE = 11
    FONT_SIZE_SETTING_KEY = "docx_viewer_font_size"
    MIN_ZOOM_PERCENT = 50
    MAX_ZOOM_PERCENT = 300
    DEFAULT_ZOOM_PERCENT = 100
    ZOOM_STEP_PERCENT = 10
    ZOOM_DEBOUNCE_MS = 120
    ZOOM_SETTING_KEY = "docx_viewer_zoom_percent"

    @staticmethod
    def _resolve_parent_db(parent):
        """Üst pencere zincirinden (db / app_ref.db / app.db / master) veritabanı örneğini bulur."""
        cur = parent
        visited = set()
        while cur is not None and id(cur) not in visited:
            visited.add(id(cur))
            db = getattr(cur, "db", None)
            if db is not None:
                return db
            for attr in ("app_ref", "app"):
                ref = getattr(cur, attr, None)
                ref_db = getattr(ref, "db", None) if ref is not None else None
                if ref_db is not None:
                    return ref_db
            cur = getattr(cur, "master", None)
        return None

    def _load_saved_font_size(self):
        """Veritabanında kayıtlı Word okuyucu yazı boyutunu okur; yoksa varsayılan boyutu döndürür."""
        if not self.db:
            return self.DEFAULT_FONT_SIZE
        try:
            raw = self.db.get_setting(self.FONT_SIZE_SETTING_KEY, str(self.DEFAULT_FONT_SIZE))
            return max(self.MIN_FONT_SIZE, min(self.MAX_FONT_SIZE, int(raw)))
        except (TypeError, ValueError, Exception):
            return self.DEFAULT_FONT_SIZE

    def _save_font_size(self, size):
        """Seçilen Word okuyucu yazı boyutunu kalıcı ayar olarak veritabanına kaydeder."""
        if not self.db:
            return
        try:
            self.db.set_setting(self.FONT_SIZE_SETTING_KEY, str(int(size)))
        except Exception:
            pass

    def _load_saved_zoom_percent(self):
        """Veritabanında kayıtlı Word okuyucu zoom yüzdesini okur; yoksa varsayılanı döndürür."""
        if not self.db:
            return self.DEFAULT_ZOOM_PERCENT
        try:
            raw = self.db.get_setting(self.ZOOM_SETTING_KEY, str(self.DEFAULT_ZOOM_PERCENT))
            return max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, int(raw)))
        except (TypeError, ValueError, Exception):
            return self.DEFAULT_ZOOM_PERCENT

    def _save_zoom_percent(self, percent):
        """Seçilen Word okuyucu zoom yüzdesini kalıcı ayar olarak veritabanına kaydeder."""
        if not self.db:
            return
        try:
            self.db.set_setting(self.ZOOM_SETTING_KEY, str(int(percent)))
        except Exception:
            pass
    def __init__(self, parent, file_path, item_data=None):
        """Word okuyucu penceresini belirtilen .docx dosya yoluyla başlatır."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = self._resolve_parent_db(parent)
        self.file_path = os.path.normpath(str(file_path or ""))
        self.item_data = dict(item_data or {})
        self._photo_refs = []
        self._toc_marks = {}
        self._toc_visible = True
        self._font_size = self._load_saved_font_size()
        self._zoom_percent = self._load_saved_zoom_percent()
        self._init_docx_search_state()
        self._init_docx_ux_state()
        self._init_docx_theme_state()
        self._init_docx_nav_state()
        self._init_docx_sidebar_state()
        self._sidebar_saved_width = load_docx_sidebar_width(self.db, self.SIDEBAR_MIN_WIDTH, self.SIDEBAR_DEFAULT_WIDTH)
        self._init_docx_media_state()
        self._init_docx_version_state()
        self._search_debouncer = Debouncer(self)
        self._zoom_debouncer = Debouncer(self)
        self._ux_debouncer = Debouncer(self)
        self._pending_scroll_anchor = None
        self._base_status_text = "Salt-okunur Word okuyucu"

        self._doc = parse_docx_rich_document(self.file_path, include_media=True)
        self.full_text = _collect_rich_plain_text(self._doc)

        fname = self.item_data.get("name") or os.path.basename(self.file_path) or "Belge.docx"
        self.title(f"{fname} — Word Belge Okuyucu (Salt-Okunur)")
        sync_target = parent
        try:
            if parent is not None and hasattr(parent, "winfo_toplevel"):
                sync_target = parent.winfo_toplevel()
        except tk.TclError:
            sync_target = parent
        sync_window_to_parent(self, sync_target, fallback_geometry="1120x740+150+60")
        self.minsize(820, 520)
        self.transient(parent)

        self._build_ui()
        self._build_docx_menubar()
        sync_window_to_parent(self, sync_target, fallback_geometry="1120x740+150+60")
        self._bind_shortcuts()
        self._render_document_content(scroll_anchor=self._load_saved_reading_position())
        self.enable_window_maximize()

    def destroy(self):
        """Pencere kapatılırken son okuma konumunu kaydeder, zamanlayıcıları ve çizimi durdurur."""
        if hasattr(self, "_persist_sidebar_width"):
            self._persist_sidebar_width()
        if hasattr(self, "save_reading_position"):
            self.save_reading_position()
        try:
            self.withdraw()
        except tk.TclError:
            pass
        if hasattr(self, "_destroy_nav_windows"):
            self._destroy_nav_windows()
        if hasattr(self, "_destroy_media_windows"):
            self._destroy_media_windows()
        if getattr(self, "_zoom_debouncer", None) is not None:
            self._zoom_debouncer.cancel("docx_zoom")
        if getattr(self, "_search_debouncer", None) is not None:
            self._search_debouncer.cancel("docx_search")
        if getattr(self, "_ux_debouncer", None) is not None:
            self._ux_debouncer.cancel("docx_live_info")
        if hasattr(self, "_destroy_ux_windows"):
            self._destroy_ux_windows()
        if hasattr(self, "_destroy_version_windows"):
            self._destroy_version_windows()
        if getattr(self, "_rich_renderer", None) is not None:
            self._rich_renderer.cancel()
        super().destroy()

    def _build_ui(self):
        """Üst araç çubuğu, meta şerit, sol İçindekiler ağacı ve sağ metin okuyucusunu oluşturur."""
        toolbar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
        self.toolbar_frame = toolbar
        toolbar.pack(fill="x", padx=12, pady=(10, 6))

        self.toc_btn = ctk.CTkButton(
            toolbar, text="📑", width=36, height=30,
            fg_color="#37474f", hover_color="#455a64", command=self._toggle_toc_sidebar,
        )
        self.toc_btn.pack(side="left", padx=(10, 4), pady=7)

        self.reload_btn = ctk.CTkButton(
            toolbar, text="🔄", width=36, height=30,
            fg_color="#37474f", hover_color="#455a64", command=self.reload_document_from_disk,
        )
        self.reload_btn.pack(side="left", padx=(0, 4), pady=7)

        self.help_btn = ctk.CTkButton(
            toolbar, text="❓", width=34, height=30,
            fg_color="#2d3748", hover_color="#4a5568", command=self.show_docx_shortcuts_info,
        )
        self.help_btn.pack(side="left", padx=(0, 6), pady=7)
        self._build_docx_theme_controls(toolbar)

        self.word_open_btn = ctk.CTkButton(
            toolbar, text="📝 Word", width=84, height=30,
            fg_color="#1f538d", hover_color="#14375e",
            command=self._open_in_external_word,
        )
        self.word_open_btn.pack(side="right", padx=(4, 10), pady=7)

        self.folder_btn = ctk.CTkButton(
            toolbar, text="📁", width=36, height=30,
            fg_color="#37474f", hover_color="#455a64", command=self.open_containing_folder,
        )
        self.folder_btn.pack(side="right", padx=3, pady=7)

        self.copy_btn = ctk.CTkButton(
            toolbar, text="📋", width=36, height=30,
            fg_color="#37474f", hover_color="#455a64",
            command=lambda: self._copy_full_text_to_clipboard("Belge metni panoya kopyalandı."),
        )
        self.copy_btn.pack(side="right", padx=3, pady=7)
        self._build_docx_export_controls(toolbar)

        self.font_var = ctk.StringVar(value=str(self._font_size))
        self.font_combo = ctk.CTkComboBox(
            toolbar,
            values=[str(sz) for sz in range(self.MIN_FONT_SIZE, self.MAX_FONT_SIZE + 1)],
            variable=self.font_var,
            width=66,
            height=30,
            state="readonly",
            command=self._on_font_size_changed,
        )
        self.font_combo.pack(side="right", padx=(4, 8), pady=7)
        ctk.CTkLabel(toolbar, text="🔤", font=ctk.CTkFont(size=13)).pack(side="right", padx=(6, 0))

        self.zoom_in_btn = ctk.CTkButton(
            toolbar, text="🔍+", width=42, height=30,
            fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_in,
        )
        self.zoom_in_btn.pack(side="right", padx=(2, 6), pady=7)
        self.zoom_reset_btn = ctk.CTkButton(
            toolbar, text=f"%{self._zoom_percent}", width=58, height=30,
            fg_color="#1e293b", hover_color="#334155", command=self.reset_zoom,
        )
        self.zoom_reset_btn.pack(side="right", padx=2, pady=7)
        self.zoom_out_btn = ctk.CTkButton(
            toolbar, text="🔍−", width=42, height=30,
            fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_out,
        )
        self.zoom_out_btn.pack(side="right", padx=(8, 2), pady=7)
        WidgetTooltip(
            self.zoom_out_btn,
            "Uzaklaştır",
            description="Belge metnini ve görsellerini %10 küçültür.",
            shortcut="Ctrl + -  /  Ctrl + Fare Tekerleği (Aşağı)",
        )
        WidgetTooltip(
            self.zoom_reset_btn,
            "Yakınlaştırmayı Sıfırla",
            description="Görünümü varsayılan %100 ölçeğine döndürür.",
            shortcut="Ctrl + 0",
        )
        WidgetTooltip(
            self.zoom_in_btn,
            "Yakınlaştır",
            description="Belge metnini ve görsellerini %10 büyütür.",
            shortcut="Ctrl + +  /  Ctrl + Fare Tekerleği (Yukarı)",
        )

        self._build_docx_search_bar(self)
        self._build_docx_nav_controls(self.search_bar)
        self._build_meta_bar()
        self._build_external_change_banner(self)
        self._build_focus_exit_bar(self)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.body_frame = body

        self.body_paned = tk.PanedWindow(
            body, orient="horizontal", sashwidth=6, sashrelief="flat", bg="#161a22", bd=0,
        )
        self.body_paned.pack(fill="both", expand=True)
        self._build_docx_sidebar(self.body_paned)

        doc_wrap = tk.Frame(self.body_paned, bg="#2b303a", padx=10, pady=6)
        self.doc_wrap = doc_wrap
        self.toc_frame.configure(width=self._sidebar_saved_width)
        self.body_paned.add(
            self.toc_frame, minsize=self.SIDEBAR_MIN_WIDTH, width=self._sidebar_saved_width,
        )
        self.body_paned.add(doc_wrap, minsize=420, stretch="always")
        self.body_paned.bind("<ButtonRelease-1>", self._on_sidebar_sash_release)
        doc_scroll = ttk.Scrollbar(doc_wrap)
        doc_scroll.pack(side="right", fill="y")
        self._doc_vscroll = doc_scroll
        doc_scroll_x = ttk.Scrollbar(doc_wrap, orient="horizontal")
        doc_scroll_x.pack(side="bottom", fill="x")

        self._doc_stage = tk.Frame(doc_wrap, bg="#2b303a")
        self._doc_stage.pack(side="left", fill="both", expand=True)
        self._doc_stage.bind("<Configure>", self._sync_page_layout_geometry)
        self._paper_frame = tk.Frame(self._doc_stage, bg=PAPER_BG, bd=0, highlightthickness=0)

        self.doc_text = tk.Text(
            self._doc_stage,
            bg=PAPER_BG,
            fg=PAPER_FG,
            insertbackground=PAPER_FG,
            font=("Segoe UI", self._font_size),
            wrap="word",
            relief="flat",
            padx=32,
            pady=0,
            selectbackground="#bfdbfe",
            selectforeground=PAPER_FG,
            inactiveselectbackground="#bfdbfe",
            yscrollcommand=self._on_doc_yscroll,
            xscrollcommand=doc_scroll_x.set,
        )
        self._apply_theme_to_doc_widgets()
        self._apply_page_layout_geometry(force=True)
        self._rich_renderer = DocxRichRenderer(
            self,
            self.doc_text,
            docx_path=self.file_path,
            on_link_click=self._on_hyperlink_clicked,
            on_link_hover=self._on_hyperlink_hover,
            on_note_click=self._on_note_ref_clicked,
            on_note_hover=self._on_note_ref_hover,
            on_rev_hover=self._on_note_ref_hover,
        )
        doc_scroll.config(command=self.doc_text.yview)
        doc_scroll_x.config(command=self.doc_text.xview)
        self.doc_text.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.doc_text.bind("<Key>", self._on_readonly_key)
        self.doc_text.bind("<Button-1>", self._on_doc_click_position, add="+")
        self.doc_text.bind("<Double-Button-1>", self._on_doc_double_click)
        self.doc_text.bind("<<Selection>>", self._on_doc_selection_changed)
        self.doc_text.bind("<Button-3>", self._on_doc_context_menu)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        self.footer_frame = footer
        footer.pack(fill="x", padx=12, pady=(0, 10))
        self.status_lbl = ctk.CTkLabel(
            footer, text="Salt-okunur Word okuyucu", font=ctk.CTkFont(size=12), text_color="#90a4ae", anchor="w",
        )
        self.status_lbl.pack(side="left")
        self.close_btn = ctk.CTkButton(
            footer, text="Kapat (ESC)", width=116, height=30, fg_color="#1f538d", command=self.destroy,
        )
        self.close_btn.pack(side="right")
        self._build_live_status_widgets(footer)
        self._attach_docx_toolbar_tooltips()
        self._build_search_results_drawer(self)

    def _bind_shortcuts(self):
        """Pencere içi arama, TOC, yenileme, yardım, fare/klavye yakınlaştırma ve kapatma kısayollarını bağlar."""
        self.bind("<Control-f>", lambda _e: self._focus_search())
        self.bind("<Control-F>", lambda _e: self._focus_search())
        self.bind("<Control-w>", lambda _e: self.destroy())
        self.bind("<Control-W>", lambda _e: self.destroy())
        self.bind("<Control-r>", self.reload_document_from_disk)
        self.bind("<Control-R>", self.reload_document_from_disk)
        self.bind("<F5>", self.reload_document_from_disk)
        self.bind("<F1>", self.show_docx_shortcuts_info)
        self.bind("<FocusIn>", self._on_window_focus_in)
        self.bind("<Control-Shift-o>", lambda _e: self._toggle_toc_sidebar())
        self.bind("<Control-Shift-O>", lambda _e: self._toggle_toc_sidebar())
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<Control-plus>", self.zoom_in)
        self.bind("<Control-equal>", self.zoom_in)
        self.bind("<Control-KP_Add>", self.zoom_in)
        self.bind("<Control-minus>", self.zoom_out)
        self.bind("<Control-KP_Subtract>", self.zoom_out)
        self.bind("<Control-0>", self.reset_zoom)
        self.bind("<Control-KP_0>", self.reset_zoom)
        self.bind("<F3>", lambda _e: self.find_next())
        self.bind("<Shift-F3>", lambda _e: self.find_prev())
        self.bind("<Control-b>", self.toggle_bookmark_at_current_line)
        self.bind("<Control-B>", self.toggle_bookmark_at_current_line)
        self.bind("<F2>", self.jump_to_next_bookmark)
        self.bind("<Shift-F2>", self.jump_to_prev_bookmark)
        self.bind("<Control-g>", self.open_quick_jump_palette)
        self.bind("<Control-G>", self.open_quick_jump_palette)
        self.bind("<F10>", lambda _e: (self.toggle_focus_mode(), "break")[1])
        self._bind_docx_export_shortcuts()
        self.bind("<Escape>", lambda _e: self._on_search_escape())

    def _on_ctrl_mousewheel(self, event):
        """Ctrl + Fare tekerleği ile Word belgesini gecikmeli (debounced) olarak yakınlaştırır veya uzaklaştırır."""
        delta = getattr(event, "delta", 0)
        if delta:
            step = self.ZOOM_STEP_PERCENT if delta > 0 else -self.ZOOM_STEP_PERCENT
            self.change_zoom(step, debounce_render=True)
        return "break"

    def _on_doc_context_menu(self, event, media_path_override: str = ""):
        """Sağ tık konumundaki köprü (varsa) ve yakınlaştırma seçenekleriyle bağlam menüsünü açar."""
        link_url = ""
        media_path = str(media_path_override or "").strip()
        clicked_table = None
        if not media_path and getattr(self, "_rich_renderer", None) is not None and event is not None:
            try:
                click_idx = self.doc_text.index(f"@{event.x},{event.y}")
                link_url = self._rich_renderer.get_hyperlink_at_index(click_idx)
                media_path = self.get_media_path_at_text_index(click_idx)
                clicked_table = self.get_table_at_text_index(click_idx)
            except tk.TclError:
                link_url = ""
                media_path = ""
                clicked_table = None
        extra_cmds = []
        if clicked_table is not None:
            t_idx = int(clicked_table.table_index)
            extra_cmds.append((f"Tablo {t_idx} → Tüm Metnini Seç", lambda i=t_idx: self.select_table_in_document(i)))
            extra_cmds.append((f"Tablo {t_idx} → Excel'e Kopyala (TSV)", lambda i=t_idx: self.copy_table_as_tsv(i)))
            extra_cmds.append((f"Tablo {t_idx} → Markdown Kopyala", lambda i=t_idx: self.copy_table_as_markdown(i)))
            extra_cmds.append((f"Tablo {t_idx} → CSV Dışa Aktar...", lambda i=t_idx: self.export_table_as_csv(i)))
        if media_path:
            extra_cmds.append(("Tam Boyutta Aç", lambda p=media_path: self.open_image_lightbox(p)))
            extra_cmds.append(("Görseli Farklı Kaydet...", lambda p=media_path: self.save_media_item_as(p)))
            extra_cmds.append(("Görseli Panoya Kopyala", lambda p=media_path: self.copy_media_item_to_clipboard(p)))
        if any(getattr(m, "is_previewable_image", False) for m in (getattr(getattr(self, "_doc", None), "media", ()) or ())):
            extra_cmds.append(("Tüm Gömülü Görselleri Klasöre Çıkar...", self.extract_all_embedded_media))
        if link_url:
            extra_cmds.append(("Bağlantıyı Aç", lambda u=link_url: self._on_hyperlink_clicked(u)))
            extra_cmds.append(("Bağlantı Adresini Kopyala", lambda u=link_url: self._copy_hyperlink_url(u)))
        extra_cmds.extend(
            (
                ("Biçimli Kopyala (Ctrl + Shift + C)", self.copy_rich_html),
                ("HTML Olarak Dışa Aktar...", self.export_document_as_html),
                ("Markdown (.md) Olarak Dışa Aktar...", self.export_document_as_markdown),
                ("Yazdır... (Ctrl + P)", self.print_document),
                ("Belge Özellikleri ve Denetçi...", self.open_docx_inspector),
                ("Yedek Sürümler & Karşılaştır...", self.open_version_history_picker),
                ("Yakınlaştır (Ctrl + +)", self.zoom_in),
                ("Uzaklaştır (Ctrl + -)", self.zoom_out),
                ("Yakınlaştırmayı Sıfırla (%100 • Ctrl + 0)", self.reset_zoom),
                ("Yer İmi Ekle / Kaldır (Ctrl + B)", self.toggle_bookmark_at_current_line),
                ("Hızlı Atla... (Ctrl + G)", self.open_quick_jump_palette),
            )
        )
        self._show_standard_context_menu(
            event,
            "Tüm Metni Kopyala",
            lambda: self._copy_full_text_to_clipboard("Belge metni panoya kopyalandı."),
            extra_commands=tuple(extra_cmds),
        )

    def _open_in_external_word(self):
        """Açık belgeyi dış Microsoft Word veya varsayılan ilişkili uygulamada açar."""
        safe_open_file(self.file_path, parent=self)

    def _on_hyperlink_hover(self, url: str):
        """Fare köprü üzerindeyken durum çubuğunda URL önizlemesi gösterir; ayrılınca temel durumu geri yükler."""
        if getattr(self, "status_lbl", None) is None:
            return
        if url:
            self.status_lbl.configure(text=f"🔗 {url[:140]}")
        else:
            self.status_lbl.configure(text=self._base_status_text)

    def _on_hyperlink_clicked(self, url: str) -> bool:
        """Tıklanan Word köprüsünü güvenli şema denetimiyle açar ve durumu günceller."""
        opened = open_safe_hyperlink(url, parent=self)
        if opened and getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"🔗 Bağlantı açıldı: {url[:100]}")
        return opened

    def _copy_hyperlink_url(self, url: str):
        """Bağlantının hedef URL adresini panoya kopyalar."""
        cleaned = str(url or "").strip()
        if not cleaned:
            return
        self.clipboard_clear()
        self.clipboard_append(cleaned)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"Bağlantı adresi kopyalandı: {cleaned[:100]}")

    def _on_note_ref_hover(self, preview: str):
        """Fare dipnot/sonnot referansı üzerindeyken durum çubuğunda kısa not önizlemesini gösterir."""
        if getattr(self, "status_lbl", None) is None:
            return
        if preview:
            self.status_lbl.configure(text=str(preview)[:140])
        else:
            self.status_lbl.configure(text=self._base_status_text)

    def _on_note_ref_clicked(self, kind: str, note_id: str, mark_name: str):
        """Tıklanan dipnot veya sonnot referansına ait belge sonu not bölümüne kaydırır."""
        target = mark_name or f"docx_note_{kind}_{note_id}"
        scroll_text_index_to_top(self.doc_text, target)
        if getattr(self, "status_lbl", None) is not None:
            kind_lbl = "📌 Dipnot" if kind == "footnote" else "📎 Sonnot"
            self.status_lbl.configure(text=f"{kind_lbl} {note_id} konumuna atlandı.")

    def _capture_scroll_anchor(self) -> dict:
        """Yeniden çizim öncesi mevcut dikey kaydırma oranını ve üst satır çapasını yakalar."""
        y_frac = 0.0
        top_idx = "1.0"
        line_ratio = 0.0
        try:
            y_frac = max(0.0, min(1.0, float(self.doc_text.yview()[0])))
            top_idx = str(self.doc_text.index("@0,0"))
            total_lines = max(1, int(str(self.doc_text.index("end-1c")).split(".")[0]))
            cur_line = max(1, int(top_idx.split(".")[0]))
            line_ratio = max(0.0, min(1.0, (cur_line - 1) / total_lines))
        except Exception:
            pass
        return {"y_frac": y_frac, "top_index": top_idx, "line_ratio": line_ratio}

    def _restore_scroll_anchor(self, anchor: dict) -> None:
        """Asenkron çizim tamamlandığında kaydedilen dikey kaydırma konumunu güvenli biçimde geri yükler."""
        if not isinstance(anchor, dict):
            return
        try:
            if not self.doc_text.winfo_exists():
                return
            self.doc_text.update_idletasks()
            target_frac = float(anchor.get("y_frac") or 0.0)
            if target_frac <= 0.0:
                target_frac = float(anchor.get("line_ratio") or 0.0)
            if target_frac > 0.0:
                self.doc_text.yview_moveto(max(0.0, min(1.0, target_frac)))
        except Exception:
            pass

    def _render_document_content(self, scroll_anchor=None):
        """Word belgesini beyaz kağıt üzerinde zengin biçim, renk ve yerinde görsellerle çizer."""
        self._toc_marks = {}

        def _on_toc(entries):
            self._refresh_toc_tree(entries, hide_if_empty=False)

        def _on_progress(done_cnt, total_cnt):
            pct = int((done_cnt / max(1, total_cnt)) * 100)
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"Word belgesi işleniyor... %{pct} ({done_cnt}/{total_cnt})")

        def _on_done():
            self._photo_refs = self._rich_renderer.photo_refs
            self._refresh_toc_tree(self._rich_renderer._toc_entries, hide_if_empty=True)
            status_txt = (
                f"Salt-okunur Word okuyucu (Kağıt görünümü)  •  "
                f"Yazı boyutu: {self._font_size} pt  •  Yakınlaştırma: %{self._zoom_percent}"
            )
            self._base_status_text = status_txt
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=status_txt)
            self._reapply_bookmarks_after_render()
            if scroll_anchor is not None:
                self._restore_scroll_anchor(scroll_anchor)
            self._refresh_live_reading_info()
            if self.search_var.get().strip():
                self.perform_search()
                pending_ln = getattr(self, "_pending_bridge_line_no", None)
                if pending_ln is not None:
                    self._pending_bridge_line_no = None
                    if self._search_matches:
                        self._jump_to_match_near_line(pending_ln)

        self._rich_renderer.render(
            self._doc,
            font_size=self._font_size,
            max_img_w=660,
            on_toc_update=_on_toc,
            on_progress=_on_progress,
            on_done=_on_done,
            zoom_scale=(self._zoom_percent / 100.0),
            theme_key=self._reading_theme,
        )
        self._photo_refs = self._rich_renderer.photo_refs

    def _jump_to_match_near_line(self, target_ln: int) -> None:
        """Asenkron çizim bitiminde Gelişmiş Arama köprüsünden gelen hedef satıra en yakın eşleşmeye odaklanır."""
        try:
            tgt = max(1, int(target_ln))
        except (TypeError, ValueError):
            return
        exact_idx = None
        after_idx = None
        for idx, (s_pos, _e_pos) in enumerate(self._search_matches):
            try:
                m_ln = int(str(s_pos).split(".")[0])
            except (ValueError, IndexError):
                continue
            if m_ln == tgt and exact_idx is None:
                exact_idx = idx
                break
            if m_ln > tgt and after_idx is None:
                after_idx = idx
        best_idx = exact_idx if exact_idx is not None else (after_idx if after_idx is not None else 0)
        self._search_idx = best_idx
        self._highlight_current_match()

    def _apply_font_size(self, target_size):
        """Yazı boyutunu güvenli sınırlar içinde uygular, kaydeder ve kaydırma konumunu koruyarak çizer."""
        size = max(self.MIN_FONT_SIZE, min(self.MAX_FONT_SIZE, int(target_size)))
        self._font_size = size
        self._save_font_size(size)
        self.font_var.set(str(size))
        anchor = self._capture_scroll_anchor()
        self._base_status_text = (
            f"Salt-okunur Word okuyucu  •  Yazı boyutu: {size} pt  •  Yakınlaştırma: %{self._zoom_percent}"
        )
        self._render_document_content(scroll_anchor=anchor)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=self._base_status_text)

    def _flush_debounced_zoom_render(self):
        """Gecikmeli yakınlaştırma zamanlayıcısı dolduğunda saklanan konumu koruyarak belgeyi yeniden çizer."""
        anchor = (
            self._pending_scroll_anchor
            if self._pending_scroll_anchor is not None
            else self._capture_scroll_anchor()
        )
        self._pending_scroll_anchor = None
        self._render_document_content(scroll_anchor=anchor)

    def _apply_zoom(self, target_percent, debounce_render: bool = False):
        """Yakınlaştırma oranını güvenli sınırlar içinde uygular; isteğe bağlı gecikmeyle ve konum koruyarak çizer."""
        pct = max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, int(target_percent)))
        self._zoom_percent = pct
        self._save_zoom_percent(pct)
        if hasattr(self, "_apply_page_layout_geometry"):
            self._apply_page_layout_geometry(force=True)
        if getattr(self, "zoom_reset_btn", None) is not None:
            self.zoom_reset_btn.configure(text=f"%{pct}")
        self._base_status_text = (
            f"Salt-okunur Word okuyucu  •  Yazı boyutu: {self._font_size} pt  •  Yakınlaştırma: %{pct}"
        )
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=self._base_status_text)
        if debounce_render:
            if self._pending_scroll_anchor is None:
                self._pending_scroll_anchor = self._capture_scroll_anchor()
            self._zoom_debouncer.schedule("docx_zoom", self.ZOOM_DEBOUNCE_MS, self._flush_debounced_zoom_render)
            return
        if getattr(self, "_zoom_debouncer", None) is not None:
            self._zoom_debouncer.cancel("docx_zoom")
        anchor = (
            self._pending_scroll_anchor
            if self._pending_scroll_anchor is not None
            else self._capture_scroll_anchor()
        )
        self._pending_scroll_anchor = None
        self._render_document_content(scroll_anchor=anchor)

    def change_zoom(self, delta_percent, debounce_render: bool = False):
        """Belge yakınlaştırma oranını belirtilen yüzde adımı kadar artırır veya azaltır."""
        new_pct = max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, int(self._zoom_percent) + int(delta_percent)))
        if new_pct == self._zoom_percent:
            return
        self._apply_zoom(new_pct, debounce_render=debounce_render)

    def zoom_in(self, _event=None):
        """Belgeyi bir adım (%10) yakınlaştırır."""
        self.change_zoom(self.ZOOM_STEP_PERCENT)
        return "break"

    def zoom_out(self, _event=None):
        """Belgeyi bir adım (%10) uzaklaştırır."""
        self.change_zoom(-self.ZOOM_STEP_PERCENT)
        return "break"

    def reset_zoom(self, _event=None):
        """Yakınlaştırmayı varsayılan %100 ölçeğine sıfırlar."""
        self._apply_zoom(self.DEFAULT_ZOOM_PERCENT)
        return "break"

    def change_font_size(self, delta):
        """Belge yazı boyutunu belirtilen adım kadar artırır veya azaltır."""
        new_size = max(self.MIN_FONT_SIZE, min(self.MAX_FONT_SIZE, int(self._font_size) + int(delta)))
        if new_size == self._font_size:
            return
        self._apply_font_size(new_size)

    def reset_font_size(self, _event=None):
        """Belge yazı boyutunu varsayılan 11 pt değerine sıfırlar."""
        self._apply_font_size(self.DEFAULT_FONT_SIZE)
        return "break"

    def _on_font_size_changed(self, choice):
        """Yazı boyutu değiştirildiğinde belge görünümünü yeni boyuta göre yeniden çizer."""
        try:
            target = int(choice)
        except (TypeError, ValueError):
            return
        self._apply_font_size(target)

    def _persist_sidebar_width(self):
        """Sol gezinme panelinin mevcut genişliğini ölçüp veritabanına kaydeder."""
        w = measure_docx_sidebar_width(getattr(self, "body_paned", None), getattr(self, "toc_frame", None), self.SIDEBAR_MIN_WIDTH)
        if w >= self.SIDEBAR_MIN_WIDTH:
            self._sidebar_saved_width = save_docx_sidebar_width(self.db, w, self.SIDEBAR_MIN_WIDTH)

    def _on_sidebar_sash_release(self, _event=None):
        """Bölme çizgisi bırakıldığında sol panelin yeni genişliğini kalıcı olarak kaydeder."""
        self._persist_sidebar_width()
