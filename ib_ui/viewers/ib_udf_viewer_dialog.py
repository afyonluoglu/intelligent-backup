"""UDF (.udf) belgeleri için salt-okunur tam ekran okuyucu, arama, tema ve gezinme penceresi."""

import bisect
import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk

from ib_core.ib_safety_utils import safe_open_file
from ib_core.ib_udf_parser import parse_udf_document
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import Debouncer, sync_window_to_parent
from ib_ui.viewers.ib_docx_search_mixin import find_docx_text_matches
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES
from ib_ui.viewers.ib_udf_export_mixin import UdfExportMixin
from ib_ui.viewers.ib_udf_layout_mixin import UdfLayoutMixin
from ib_ui.viewers.ib_udf_legal_mixin import UdfLegalMixin
from ib_ui.viewers.ib_udf_media_mixin import UdfMediaMixin
from ib_ui.viewers.ib_udf_nav_mixin import UdfNavMixin
from ib_ui.viewers.ib_udf_redaction_mixin import UdfRedactionMixin
from ib_ui.viewers.ib_udf_search_drawer_mixin import UdfSearchDrawerMixin
from ib_ui.viewers.ib_udf_version_mixin import UdfVersionMixin
from ib_ui.viewers.ib_udf_rich_renderer import run_udf_combined_search
from ib_ui.viewers.ib_udf_signature_dialog import UdfSignatureDialog
from ib_ui.viewers.ib_udf_viewer_helpers import (
    UDF_FONT_SIZE_SETTING_KEY,
    UDF_THEME_SETTING_KEY,
    UDF_ZOOM_SETTING_KEY,
    export_udf_as_html,
    export_udf_as_txt,
    open_udf_item_in_viewer,
    render_udf_to_text,
)
from ib_ui.viewers.ib_udf_viewer_menu_mixin import UdfViewerMenuMixin
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin, step_search_match_index

__all__ = ["UdfViewerDialog", "open_udf_item_in_viewer", "render_udf_to_text"]

_THEME_ORDER = ("white", "sepia", "dark")


class UdfViewerDialog(ctk.CTkToplevel, UdfViewerMenuMixin, UdfExportMixin, UdfSearchDrawerMixin, UdfNavMixin, UdfMediaMixin, UdfLegalMixin, UdfRedactionMixin, UdfVersionMixin, UdfLayoutMixin, ViewerBaseMixin):
    """UDF (.udf) belgeleri için gezinme paneli, gelişmiş arama, tema, yakınlaştırma ve dışa aktarma okuyucusu."""

    MIN_FONT_SIZE = 9
    MAX_FONT_SIZE = 22
    DEFAULT_FONT_SIZE = 11
    MIN_ZOOM_PERCENT = 60
    MAX_ZOOM_PERCENT = 240
    DEFAULT_ZOOM_PERCENT = 100
    ZOOM_STEP_PERCENT = 10

    @staticmethod
    def _resolve_parent_db(parent):
        """Üst pencere zincirinden veritabanı örneğini bulur."""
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

    def _load_int_setting(self, key: str, default_val: int, min_val: int, max_val: int) -> int:
        """Veritabanından tam sayı ayarı güvenli aralıkta okur."""
        if not self.db:
            return default_val
        try:
            raw = self.db.get_setting(key, str(default_val))
            return max(min_val, min(max_val, int(float(raw))))
        except Exception:
            return default_val

    def _save_setting(self, key: str, value) -> None:
        """Ayar değerini veritabanına kalıcı olarak yazar."""
        if not self.db:
            return
        try:
            self.db.set_setting(key, str(value))
        except Exception:
            pass

    def _load_theme_key(self) -> str:
        """Veritabanından kayıtlı okuma temasını döndürür."""
        if not self.db:
            return "white"
        try:
            val = str(self.db.get_setting(UDF_THEME_SETTING_KEY, "white") or "white").strip().lower()
            return val if val in DOCX_THEMES else "white"
        except Exception:
            return "white"

    def __init__(self, parent, file_path: str, item_data=None):
        """UDF okuyucu penceresini belirtilen .udf dosya yoluyla başlatır."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = self._resolve_parent_db(parent)
        self.file_path = os.path.normpath(str(file_path or ""))
        self.item_data = dict(item_data or {})
        self._font_size = self._load_int_setting(
            UDF_FONT_SIZE_SETTING_KEY, self.DEFAULT_FONT_SIZE, self.MIN_FONT_SIZE, self.MAX_FONT_SIZE
        )
        self._zoom_percent = self._load_int_setting(
            UDF_ZOOM_SETTING_KEY, self.DEFAULT_ZOOM_PERCENT, self.MIN_ZOOM_PERCENT, self.MAX_ZOOM_PERCENT
        )
        self._theme_key = self._load_theme_key()
        self._toc_visible = True
        self._toc_marks = {}
        self._init_udf_media_state()
        self._init_udf_layout_state()
        self._init_udf_legal_state()
        self._init_udf_redaction_state()
        self._init_udf_version_state()
        self._init_udf_search_drawer_state()
        self._init_udf_nav_state()
        self._load_saved_bookmarks()
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.search_turkish_insensitive = True
        self._search_matches = []
        self._search_idx = -1
        self._last_search_query = ""
        self._search_debouncer = Debouncer(self)
        self._base_status_text = "Salt-okunur UDF (.udf) okuyucu"

        self._doc = parse_udf_document(self.file_path, include_rich=True)
        self.full_text = self._doc.raw_text or ""

        fname = self.item_data.get("name") or os.path.basename(self.file_path) or "Belge.udf"
        self.title(f"{fname} — UDF Belge Okuyucu (Salt-Okunur)")
        sync_target = parent
        try:
            if parent is not None and hasattr(parent, "winfo_toplevel"):
                sync_target = parent.winfo_toplevel()
        except tk.TclError:
            sync_target = parent
        sync_window_to_parent(self, sync_target, fallback_geometry="1120x740+150+60")
        self.minsize(820, 520)
        self.transient(parent)

        self._get_menu_manager()
        self._build_ui()
        self._bind_udf_toolbar_widgets()
        self._build_menubar()
        self.menu_manager.register_window(self, refresh_callback=self.refresh_dynamic_menus)
        self._bind_shortcuts()
        self._render_document_content()
        self._restore_reading_position()
        self._schedule_external_change_poll()
        self._schedule_min_left_margin_check()
        self.enable_window_maximize()

    def destroy(self):
        """Pencere kapatılırken bekleyen arama zamanlayıcılarını iptal eder."""
        self._capture_and_save_sidebar_width()
        try:
            self.withdraw()
        except tk.TclError:
            pass
        if getattr(self, "_search_debouncer", None) is not None:
            self._search_debouncer.cancel("udf_search")
        self._destroy_media_windows()
        self._destroy_version_windows()
        self._cleanup_udf_nav_on_destroy()
        self._cancel_min_left_margin_check()
        super().destroy()

    def _effective_font_size(self) -> int:
        """Temel yazı boyutu ile zoom yüzdesinden etkin punto boyutunu hesaplar."""
        return max(7, min(40, int(round(self._font_size * (self._zoom_percent / 100.0)))))

    def _build_ui(self) -> None:
        """Üst araç çubuğu, meta şerit, sol gezinme paneli, sağ belge alanı ve durum çubuğunu oluşturur."""
        toolbar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
        toolbar.pack(fill="x", padx=12, pady=(10, 6))
        self._toolbar = toolbar

        self.toc_btn = ctk.CTkButton(
            toolbar, text="📑", width=36, height=30, fg_color="#37474f", hover_color="#455a64", command=self._toggle_toc_sidebar
        )
        self.toc_btn.pack(side="left", padx=(10, 4), pady=7)

        self.reload_btn = ctk.CTkButton(
            toolbar, text="🔄", width=36, height=30, fg_color="#37474f", hover_color="#455a64", command=self.reload_document_from_disk
        )
        self.reload_btn.pack(side="left", padx=(0, 4), pady=7)

        self.theme_btn = ctk.CTkButton(
            toolbar,
            text=DOCX_THEMES[self._theme_key]["btn_text"],
            width=82,
            height=30,
            fg_color="#2d3748",
            hover_color="#4a5568",
            command=self.cycle_reading_theme,
        )
        self.theme_btn.pack(side="left", padx=(0, 4), pady=7)
        self._build_layout_button(toolbar)
        self._build_redaction_button(toolbar)

        self.info_btn = ctk.CTkButton(
            toolbar, text="ℹ️", width=34, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.show_document_info
        )
        self.info_btn.pack(side="left", padx=(0, 8), pady=7)

        # Sağ eylem düğmeleri
        self.external_btn = ctk.CTkButton(
            toolbar, text="⚖️ UYAP Editör", width=86, height=30, fg_color="#1f538d", hover_color="#14375e", command=self._open_in_external_app
        )
        self.external_btn.pack(side="right", padx=(4, 10), pady=7)

        self.folder_btn = ctk.CTkButton(
            toolbar, text="📁", width=36, height=30, fg_color="#37474f", hover_color="#455a64", command=self.open_containing_folder
        )
        self.folder_btn.pack(side="right", padx=3, pady=7)

        self.copy_btn = ctk.CTkButton(
            toolbar,
            text="📋",
            width=36,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=lambda: self._copy_full_text_to_clipboard("UDF belge metni panoya kopyalandı."),
        )
        self.copy_btn.pack(side="right", padx=3, pady=7)

        self.font_var = ctk.StringVar(value=str(self._font_size))
        self.font_combo = ctk.CTkComboBox(
            toolbar,
            values=[str(sz) for sz in range(self.MIN_FONT_SIZE, self.MAX_FONT_SIZE + 1)],
            variable=self.font_var,
            width=64,
            height=30,
            state="readonly",
            command=self._on_font_size_changed,
        )
        self.font_combo.pack(side="right", padx=(4, 6), pady=7)
        self.font_lbl = ctk.CTkLabel(toolbar, text="🔤", font=ctk.CTkFont(size=13))
        self.font_lbl.pack(side="right", padx=(4, 0))

        self.zoom_in_btn = ctk.CTkButton(
            toolbar, text="🔍+", width=40, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_in
        )
        self.zoom_in_btn.pack(side="right", padx=2, pady=7)
        self.zoom_reset_btn = ctk.CTkButton(
            toolbar, text=f"%{self._zoom_percent}", width=52, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.reset_zoom
        )
        self.zoom_reset_btn.pack(side="right", padx=2, pady=7)
        self.zoom_out_btn = ctk.CTkButton(
            toolbar, text="🔍-", width=40, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_out
        )
        self.zoom_out_btn.pack(side="right", padx=(6, 2), pady=7)

        # Orta arama bölümü
        self.search_var = ctk.StringVar(value="")
        self.search_entry = ctk.CTkEntry(
            toolbar, textvariable=self.search_var, width=190, height=30, placeholder_text="Belgede ara (Ctrl+F)..."
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(2, 4), pady=7)

        self.case_btn = ctk.CTkButton(
            toolbar, text="Aa", width=32, height=28, fg_color="#37474f", hover_color="#455a64", command=self._toggle_case_sensitive
        )
        self.case_btn.pack(side="left", padx=1, pady=7)
        self.word_btn = ctk.CTkButton(
            toolbar, text="\\b", width=32, height=28, fg_color="#37474f", hover_color="#455a64", command=self._toggle_whole_word
        )
        self.word_btn.pack(side="left", padx=(1, 4), pady=7)

        self.find_prev_btn = ctk.CTkButton(
            toolbar, text="◀", width=28, height=28, fg_color="#37474f", hover_color="#455a64", command=self.find_prev
        )
        self.find_prev_btn.pack(side="left", padx=1, pady=7)
        self.find_next_btn = ctk.CTkButton(
            toolbar, text="▶", width=28, height=28, fg_color="#37474f", hover_color="#455a64", command=self.find_next
        )
        self.find_next_btn.pack(side="left", padx=1, pady=7)
        self.search_count_lbl = ctk.CTkLabel(toolbar, text="", width=52, font=ctk.CTkFont(size=11), text_color="#90a4ae")
        self.search_count_lbl.pack(side="left", padx=(4, 4))
        self._build_search_scope_controls(toolbar)

        # Meta şerit
        self.meta_bar = ctk.CTkFrame(self, fg_color="#1e222a", corner_radius=6, height=30)
        self.meta_bar.pack(fill="x", padx=12, pady=(0, 6))
        self.meta_bar.pack_propagate(False)
        self.meta_lbl = ctk.CTkLabel(self.meta_bar, text="", font=ctk.CTkFont(size=11), text_color="#cbd5e1", anchor="w")
        self.meta_lbl.pack(side="left", fill="x", expand=True, padx=10)
        self.sign_badge = ctk.CTkLabel(
            self.meta_bar, text="", corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"), padx=8, pady=2, cursor="hand2"
        )
        self.sign_badge.pack(side="right", padx=10, pady=4)
        self.sign_badge.bind("<Button-1>", lambda _e: (self.show_signature_details(), "break")[1])
        self._build_version_badge_control(self.meta_bar)
        self._attach_toolbar_tooltips()

        # Ana gövde (PanedWindow)
        self.paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=5, bg="#2b303a", bd=0)
        self.paned.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        self._build_external_change_banner()

        self.toc_frame = ctk.CTkFrame(self.paned, fg_color="#1f242e", corner_radius=8, width=self._sidebar_width)
        style = ttk.Style(self)
        apply_treeview_heading_style(style, "UdfToc.Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("UdfToc.Treeview", background="#161b22", fieldbackground="#161b22", foreground="#e6edf3", rowheight=26, borderwidth=0)
        style.map("UdfToc.Treeview", background=[("selected", "#1f538d")], foreground=[("selected", "#ffffff")])

        toc_wrap = tk.Frame(self.toc_frame, bg="#161b22")
        toc_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self._build_sidebar_tabs(self.toc_frame, toc_wrap)
        self._build_legal_sidebar_tab(self.toc_frame)
        toc_scroll = ttk.Scrollbar(toc_wrap)
        toc_scroll.pack(side="right", fill="y")
        self.toc_tree = ttk.Treeview(
            toc_wrap, show="tree", style="UdfToc.Treeview", yscrollcommand=toc_scroll.set, selectmode="browse"
        )
        self.toc_tree.pack(side="left", fill="both", expand=True)
        toc_scroll.config(command=self.toc_tree.yview)
        self.toc_tree.bind("<<TreeviewSelect>>", self._on_toc_selected)
        self.toc_tree.bind("<Button-3>", self._on_toc_tree_rclick)

        self.props_frame = ctk.CTkFrame(self.toc_frame, fg_color="#161b22", corner_radius=6)
        self.props_lbl = ctk.CTkLabel(
            self.props_frame, text="", font=ctk.CTkFont(size=10), text_color="#94a3b8", justify="left", anchor="w", wraplength=220
        )
        self.props_lbl.pack(fill="x", padx=8, pady=6)

        self.paned.add(self.toc_frame, minsize=210, width=self._sidebar_width)
        self._bind_sidebar_width_persistence()

        self._build_doc_stage(self.paned, DOCX_THEMES[self._theme_key])

        self.doc_text.bind("<Key>", self._on_readonly_key)
        self.doc_text.bind("<Button-3>", self._show_doc_context_menu)
        self.doc_text.bind("<<Selection>>", self._on_doc_selection_changed)

        # Alt durum çubuğu
        status_bar = ctk.CTkFrame(self, fg_color="#1e222a", corner_radius=6, height=28)
        status_bar.pack(fill="x", padx=12, pady=(0, 8))
        status_bar.pack_propagate(False)
        self._status_bar = status_bar
        self.status_lbl = ctk.CTkLabel(status_bar, text=self._base_status_text, font=ctk.CTkFont(size=11), text_color="#90a4ae", anchor="w")
        self.status_lbl.pack(side="left", padx=10)
        self._build_progress_indicator(status_bar)
        self.sel_info_lbl = ctk.CTkLabel(status_bar, text="", font=ctk.CTkFont(size=11), text_color="#79c0ff", anchor="e")
        self.sel_info_lbl.pack(side="right", padx=10)
        self._build_search_drawer()

    def _render_document_content(self) -> None:
        """Belgeyi aktif tema ve yazı boyutuyla çizer; meta şeridi ve sol gezinme ağacını günceller."""
        doc = self._get_active_render_document()
        palette = DOCX_THEMES.get(self._theme_key, DOCX_THEMES["white"])
        self.stage_frame.configure(bg=palette["stage_bg"])
        self.theme_btn.configure(text=palette["btn_text"])
        self.zoom_reset_btn.configure(text=f"%{self._zoom_percent}")

        try:
            prev_y = float(self.doc_text.yview()[0])
        except Exception:
            prev_y = 0.0
        self._photo_refs = []
        self._image_marks = {}
        self._table_cell_texts = []
        p_stats = {}
        max_img_w = self._effective_max_image_width()
        toc_entries = render_udf_to_text(
            doc, self.doc_text, font_size=self._effective_font_size(), theme_palette=palette,
            max_img_w=max_img_w, photo_refs=self._photo_refs, image_marks=self._image_marks,
            on_image_dblclick=self.open_image_lightbox, on_image_rclick=self._show_image_context_menu,
            theme_key=self._theme_key, zoom_percent=self._zoom_percent,
            show_page_breaks=(self._page_layout == "a4"), page_stats_out=p_stats,
            cell_texts_out=self._table_cell_texts, justify_width_px=self._effective_justify_width_px(),
            on_table_rclick=self._show_udf_table_context_menu,
        )
        self._bind_table_cell_interactions()
        self._estimated_pages = int(p_stats.get("page_count", 1) or 1)
        self._apply_page_layout(force=True)
        if prev_y > 0.0:
            try:
                self.doc_text.yview_moveto(prev_y)
            except tk.TclError:
                pass
        self._populate_toc(toc_entries)
        self._populate_media_sidebar(doc)
        self._populate_legal_sidebar(doc)
        self._apply_bookmark_tags()

        fmt = f" (UDF {doc.format_id})" if doc.format_id else ""
        tbl_part = f"  •  ▦ {doc.table_count} tablo" if doc.table_count else ""
        img_part = f"  •  🖼️ {doc.image_count} görsel" if getattr(doc, "image_count", 0) else ""
        read_min = max(1, int(math.ceil(doc.word_count / 220.0))) if doc.word_count else 0
        read_part = f"  •  ⏱️ ~{read_min} dk" if read_min else ""
        mask_part = "  •  🛡️ KVKK Maskeli Önizleme" if getattr(self, "_redaction_active", False) else ""
        self.meta_lbl.configure(
            text=f"⚖️ UDF Belgesi{fmt}  •  📝 {doc.word_count:,} kelime  •  ¶ {doc.paragraph_count}{tbl_part}{img_part}{read_part}{mask_part}"
        )
        sig_rep = getattr(doc, "signature_report", None)
        if sig_rep is not None and sig_rep.has_signature:
            first_name = sig_rep.signers[0].signer_name if sig_rep.signers else ""
            short_n = (first_name[:22] + "…") if len(first_name) > 24 else first_name
            extra = f" +{len(sig_rep.signers) - 1}" if len(sig_rep.signers) > 1 else ""
            if sig_rep.integrity_status == "tampered":
                self.sign_badge.configure(text="🚨 İmza Uyarısı (Değiştirilmiş)", fg_color="#5c1616", text_color="#fca5a5")
            elif sig_rep.integrity_status in ("verified", "digest_ok"):
                who = f" • {short_n}{extra}" if short_n else ""
                self.sign_badge.configure(text=f"✅ E-İmzalı{who}", fg_color="#1b3a24", text_color="#86efac")
            else:
                self.sign_badge.configure(text="⚠️ E-İmzalı (Detay)", fg_color="#422006", text_color="#fde68a")
        elif doc.is_signed:
            self.sign_badge.configure(text="✍️ E-İmzalı", fg_color="#1b3a24", text_color="#86efac")
        else:
            self.sign_badge.configure(text="📄 İmzasız", fg_color="#2d3748", text_color="#cbd5e1")

        if doc.properties:
            lines = [f"{k}: {v}" for k, v in list(doc.properties.items())[:8]]
            self.props_lbl.configure(text="Özellikler:\n" + "\n".join(lines))
            self.props_frame.pack(fill="x", padx=8, pady=(0, 8))
        else:
            self.props_frame.pack_forget()

        if self.search_var.get():
            self.perform_search()

    def _populate_toc(self, toc_entries: list) -> None:
        """Sol gezinme ağacını başlık ve tablo mark'larıyla doldurur."""
        self._toc_marks.clear()
        self._toc_table_indices = {}
        tbl_seq = 0
        for iid in self.toc_tree.get_children(""):
            self.toc_tree.delete(iid)
        if not toc_entries:
            self.toc_tree.insert("", "end", text="Başlık veya tablo bulunamadı")
            return
        for idx, (label, mark_name, kind) in enumerate(toc_entries):
            prefix = "" if kind == "table" else "› "
            iid = f"toc_{idx}"
            self.toc_tree.insert("", "end", iid=iid, text=f"{prefix}{label}")
            self._toc_marks[iid] = mark_name
            if kind == "table":
                tbl_seq += 1
                self._toc_table_indices[iid] = tbl_seq

    def _on_toc_selected(self, _event=None) -> None:
        """Sol gezinme ağacında seçilen başlığa veya tabloya kaydırır."""
        sel = self.toc_tree.selection()
        if not sel:
            return
        mark_name = self._toc_marks.get(sel[0])
        if mark_name:
            try:
                self.doc_text.see(mark_name)
                self.doc_text.mark_set("insert", mark_name)
            except tk.TclError:
                pass

    def _toggle_toc_sidebar(self) -> None:
        """Sol gezinme panelini gösterir veya gizler."""
        if self._toc_visible:
            self._capture_and_save_sidebar_width()
        self._toc_visible = not self._toc_visible
        try:
            if self._toc_visible:
                self.paned.add(self.toc_frame, before=self.stage_frame, minsize=210, width=self._sidebar_width)
                self._apply_saved_sidebar_width()
            else:
                self.paned.forget(self.toc_frame)
        except tk.TclError:
            pass

    def _select_all_text(self) -> str:
        """Belgedeki tüm metni seçer."""
        try:
            self.doc_text.tag_add("sel", "1.0", "end-1c")
            self.doc_text.focus_set()
            self._on_doc_selection_changed()
        except tk.TclError:
            pass
        return "break"

    def _on_doc_selection_changed(self, _event=None) -> None:
        """Seçili metnin kelime ve karakter sayısını durum çubuğunda gösterir."""
        try:
            sel = self.doc_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel = ""
        if sel:
            self.sel_info_lbl.configure(text=f"Seçim: {len(sel.split())} kelime, {len(sel)} karakter")
        else:
            self.sel_info_lbl.configure(text="")

    def _show_doc_context_menu(self, event) -> None:
        """Belge alanı için MenuBuilder sağ tık bağlam menüsünü gösterir."""
        from ib_core.ib_menu_catalog_viewers import register_udf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_udf_viewer_catalog(mgr.catalog)
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "udf_viewer", "doc_ctx", theme_dict=get_theme()
        )
        if menu is not None:
            self.context_menu = menu
            self._popup_context_menu(event)

    def perform_search(self) -> None:
        """Belge metninde ve görsel tablo hücrelerinde Aa, \\b, Regex ve Türkçe duyarsız arama yapar."""
        self.perform_udf_scoped_search()

    def _highlight_current_match(self) -> None:
        """Aktif arama eşleşmesini öne çıkarır ve görünür alana kaydırır."""
        if not self._search_matches or not (0 <= self._search_idx < len(self._search_matches)):
            return
        self.doc_text.tag_remove("search_active", "1.0", "end")
        s_pos, e_pos = self._search_matches[self._search_idx]
        self.doc_text.tag_add("search_active", s_pos, e_pos)
        self.doc_text.see(s_pos)
        self.search_count_lbl.configure(text=f"{self._search_idx + 1}/{len(self._search_matches)}")

    def find_next(self) -> None:
        """Bir sonraki arama eşleşmesine atlar."""
        if not self._search_matches:
            self.perform_search()
            return
        self._search_idx = step_search_match_index(self._search_idx, len(self._search_matches), 1)
        self._highlight_current_match()

    def find_prev(self) -> None:
        """Bir önceki arama eşleşmesine atlar."""
        if not self._search_matches:
            self.perform_search()
            return
        self._search_idx = step_search_match_index(self._search_idx, len(self._search_matches), -1)
        self._highlight_current_match()

    def _toggle_case_sensitive(self) -> None:
        """Büyük/küçük harf duyarlılığını değiştirir."""
        self.search_case_sensitive = not self.search_case_sensitive
        self.case_btn.configure(fg_color="#1f538d" if self.search_case_sensitive else "#37474f")
        self.perform_search()

    def _toggle_whole_word(self) -> None:
        """Tam kelime eşleşmesini değiştirir."""
        self.search_whole_word = not self.search_whole_word
        self.word_btn.configure(fg_color="#1f538d" if self.search_whole_word else "#37474f")
        self.perform_search()

    def _on_font_size_changed(self, value: str) -> None:
        """Yazı boyutu açılır kutusundan seçilen değeri kaydedip belgeyi yeniden çizer."""
        try:
            sz = max(self.MIN_FONT_SIZE, min(self.MAX_FONT_SIZE, int(value)))
        except (TypeError, ValueError):
            return
        self._font_size = sz
        self._save_setting(UDF_FONT_SIZE_SETTING_KEY, sz)
        self._render_document_content()

    def set_reading_theme(self, theme_key: str) -> None:
        """Okuma temasını ('white', 'sepia', 'dark') değiştirir ve kalıcı kaydeder."""
        if theme_key not in DOCX_THEMES:
            return
        self._theme_key = theme_key
        self._save_setting(UDF_THEME_SETTING_KEY, theme_key)
        self._render_document_content()

    def cycle_reading_theme(self) -> None:
        """Okuma temasını Kağıt → Sepya → Gece sırasıyla değiştirir."""
        idx = _THEME_ORDER.index(self._theme_key) if self._theme_key in _THEME_ORDER else 0
        self.set_reading_theme(_THEME_ORDER[(idx + 1) % len(_THEME_ORDER)])

    def zoom_in(self) -> None:
        """Belge görünümünü yakınlaştırır."""
        self._zoom_percent = min(self.MAX_ZOOM_PERCENT, self._zoom_percent + self.ZOOM_STEP_PERCENT)
        self._save_setting(UDF_ZOOM_SETTING_KEY, self._zoom_percent)
        self._render_document_content()

    def zoom_out(self) -> None:
        """Belge görünümünü uzaklaştırır."""
        self._zoom_percent = max(self.MIN_ZOOM_PERCENT, self._zoom_percent - self.ZOOM_STEP_PERCENT)
        self._save_setting(UDF_ZOOM_SETTING_KEY, self._zoom_percent)
        self._render_document_content()

    def reset_zoom(self) -> None:
        """Belge yakınlaştırmasını %100 değerine sıfırlar."""
        self._zoom_percent = self.DEFAULT_ZOOM_PERCENT
        self._save_setting(UDF_ZOOM_SETTING_KEY, self._zoom_percent)
        self._render_document_content()

    def reload_document_from_disk(self) -> None:
        """UDF dosyasını diskten yeniden okuyup görünümü günceller."""
        self._doc = parse_udf_document(self.file_path, include_rich=True)
        self.full_text = self._doc.raw_text or ""
        self._render_document_content()
        self._refresh_backup_versions()
        self._reset_external_change_state()
        self._schedule_min_left_margin_check()
        self.status_lbl.configure(text="🔄 Belge diskten yenilendi.")

    def _open_in_external_app(self) -> None:
        """Dosyayı sistemde tanımlı varsayılan uygulamayla (Harici UDF Editörü vb.) açar."""
        if self.file_path and os.path.isfile(self.file_path):
            safe_open_file(self.file_path)

    def export_as_txt(self) -> None:
        """UDF belgesini düz metin (.txt) dosyası olarak dışa aktarır."""
        stem = os.path.splitext(os.path.basename(self.file_path))[0] or "udf_belgesi"
        dest = filedialog.asksaveasfilename(
            parent=self, title="Düz Metin Olarak Kaydet", defaultextension=".txt",
            initialfile=f"{stem}.txt", filetypes=[("Metin Dosyası", "*.txt")],
        )
        if not dest:
            return
        try:
            export_udf_as_txt(self._doc, dest)
            self.status_lbl.configure(text=f"💾 TXT kaydedildi: {os.path.basename(dest)}")
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)

    def export_as_html(self) -> None:
        """UDF belgesini biçimli çevrimdışı HTML (.html) dosyası olarak dışa aktarır."""
        stem = os.path.splitext(os.path.basename(self.file_path))[0] or "udf_belgesi"
        dest = filedialog.asksaveasfilename(
            parent=self, title="HTML Olarak Kaydet", defaultextension=".html",
            initialfile=f"{stem}.html", filetypes=[("HTML Belgesi", "*.html")],
        )
        if not dest:
            return
        try:
            export_udf_as_html(self._doc, dest, title=os.path.basename(self.file_path) or "UDF Belgesi")
            self.status_lbl.configure(text=f"💾 HTML kaydedildi: {os.path.basename(dest)}")
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)

    def show_signature_details(self) -> None:
        """Elektronik imza, sertifika ve zaman damgası detay penceresini açar."""
        from ib_core.ib_udf_signature import UdfSignatureReport

        rep = getattr(self._doc, "signature_report", None) or UdfSignatureReport(
            has_signature=bool(self._doc.is_signed),
            integrity_status="unparseable" if self._doc.is_signed else "unsigned",
            status_summary="E-İmza Detayı Hazır Değil" if self._doc.is_signed else "İmzasız Belge",
        )
        dlg = UdfSignatureDialog(self, rep, self.file_path)
        self._last_signature_dialog = dlg
        return dlg

    def show_document_info(self):
        """Gelişmiş 4 sekmeli UDF Teknik Denetçi ve Belge Özellikleri penceresini açar."""
        return self.open_technical_inspector()

    def show_shortcuts_info(self) -> None:
        """Klavye kısayolları listesini bilgi penceresinde gösterir."""
        messagebox.showinfo(
            "UDF Okuyucu Kısayolları",
            "Ctrl+F : Belgede Ara\nF3 / Shift+F3 : Sonraki / Önceki Eşleşme\n"
            "Ctrl+Shift+O : Gezinme Panelini Aç / Gizle\nCtrl+G : Hızlı Atla Paleti (S/T/Y/Başlık)\n"
            "Ctrl+B : Yer İmi Ekle / Kaldır  •  F2 / Shift+F2 : Sonraki / Önceki Yer İmi\n"
            "F10 : Odak Modu  •  Ctrl+Fare Tekerleği / Ctrl++ / Ctrl+- / Ctrl+0 : Yakınlaştır\n"
            "F5 : Diskten Yenile\nF11 : Tam Ekran\nCtrl+C / Ctrl+A : Kopyala / Tümünü Seç\n"
            "Ctrl+Shift+C : Biçimli Kopyala (Word/Outlook)\nCtrl+P : Yazdır / PDF Çıktısı\nCtrl+W / Esc : Kapat",
            parent=self,
        )
