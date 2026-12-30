"""PDF belgeleri için salt-okunur, önbellekli, 3 düzen modlu ve temalı tam ekran okuyucu penceresi."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_pdf_engine import PdfEngineDocument, PdfPageInfo
from ib_core.ib_pdf_inspector import scan_pdf_engine_active_risks
from ib_core.ib_safety_utils import resolve_app_local_file_path, safe_open_file
from ib_ui.explorer.ib_window_utils import Debouncer, sync_window_to_parent
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES
from ib_ui.viewers.ib_pdf_interact_mixin import PdfInteractMixin
from ib_ui.viewers.ib_pdf_legal_mixin import PdfLegalMixin
from ib_ui.viewers.ib_pdf_links_mixin import PdfLinksMixin
from ib_ui.viewers.ib_pdf_layout_mixin import (
    PDF_COVER_SINGLE_KEY,
    PDF_LAYOUT_SETTING_KEY,
    PDF_THEME_SETTING_KEY,
    PDF_ZOOM_SETTING_KEY,
    PdfLayoutMixin,
    _LABEL_TO_LAYOUT,
    _LAYOUT_LABELS,
    _THEME_ORDER,
    compute_pdf_spreads,
)
from ib_ui.viewers.ib_pdf_menu_mixin import PdfViewerMenuMixin
from ib_ui.viewers.ib_pdf_nav_mixin import PdfNavMixin
from ib_ui.viewers.ib_pdf_ocr_mixin import PdfOcrMixin
from ib_ui.viewers.ib_pdf_password_dialog import open_pdf_with_password_prompt
from ib_ui.viewers.ib_pdf_search_mixin import PdfSearchMixin
from ib_ui.viewers.ib_pdf_security_dialog import (
    build_pdf_security_banner,
    confirm_open_risky_pdf_dialog,
    open_pdf_script_inspector_dialog,
    refresh_pdf_security_banner,
)
from ib_ui.viewers.ib_pdf_sidebar_mixin import PdfSidebarMixin
from ib_ui.viewers.ib_pdf_sidebar_tabs_mixin import PdfSidebarTabsMixin
from ib_ui.viewers.ib_pdf_tools_mixin import PdfToolsMixin
from ib_ui.viewers.ib_pdf_version_mixin import PdfVersionMixin
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin

__all__ = [
    "PDF_THEME_SETTING_KEY",
    "PDF_ZOOM_SETTING_KEY",
    "PDF_LAYOUT_SETTING_KEY",
    "PDF_COVER_SINGLE_KEY",
    "_THEME_ORDER",
    "_LAYOUT_LABELS",
    "_LABEL_TO_LAYOUT",
    "compute_pdf_spreads",
    "open_pdf_item_in_viewer",
    "PdfViewerDialog",
]


def open_pdf_item_in_viewer(parent, item_data, password: str = "", allow_risky: bool = False):
    """Gezgin veya arama öğesini çözümleyip salt-okunur PdfViewerDialog penceresinde açar."""
    data = dict(item_data or {})
    if data.get("is_folder") or data.get("is_parent_nav"):
        return None
    full_path = str(data.get("full_path") or "").strip()
    if not full_path:
        name = str(data.get("name") or "")
        full_path = resolve_app_local_file_path(parent, name) if name else ""
    if not full_path or not os.path.isfile(full_path):
        return None
    return PdfViewerDialog(parent, full_path, item_data=data, password=password, allow_risky=allow_risky)


class PdfViewerDialog(
    ctk.CTkToplevel,
    PdfNavMixin,
    PdfVersionMixin,
    PdfToolsMixin,
    PdfOcrMixin,
    PdfLegalMixin,
    PdfSidebarMixin,
    PdfSidebarTabsMixin,
    PdfSearchMixin,
    PdfLinksMixin,
    PdfInteractMixin,
    PdfLayoutMixin,
    PdfViewerMenuMixin,
    ViewerBaseMixin,
):
    """Sürekli/Tek/Çift sayfa düzeni, zoom/sığdır, döndürme ve okuma temaları sunan salt-okunur PDF okuyucu."""

    MIN_ZOOM_PERCENT = 25
    MAX_ZOOM_PERCENT = 400
    DEFAULT_ZOOM_PERCENT = 100
    ZOOM_STEP_PERCENT = 10
    ZOOM_DEBOUNCE_MS = 120
    _PAGE_GAP = 16
    _CANVAS_PAD = 20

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

    def _load_setting(self, key: str, default_val: str) -> str:
        """Veritabanından ayar metnini güvenli biçimde okur."""
        if not self.db:
            return default_val
        try:
            raw = self.db.get_setting(key, default_val)
            return str(raw if raw is not None else default_val)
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

    def _load_preferences(self) -> None:
        """Tema, yakınlaştırma, sayfa düzeni ve kapak tercihlerini veritabanından yükler."""
        t_val = self._load_setting(PDF_THEME_SETTING_KEY, "white").strip().lower()
        self._theme_key = t_val if t_val in DOCX_THEMES else "white"
        try:
            z_val = int(float(self._load_setting(PDF_ZOOM_SETTING_KEY, str(self.DEFAULT_ZOOM_PERCENT))))
        except (TypeError, ValueError):
            z_val = self.DEFAULT_ZOOM_PERCENT
        self._zoom_percent = max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, z_val))
        l_val = self._load_setting(PDF_LAYOUT_SETTING_KEY, "continuous").strip().lower()
        self._layout_mode = l_val if l_val in _LAYOUT_LABELS else "continuous"
        self._cover_single = self._load_setting(PDF_COVER_SINGLE_KEY, "1").strip() not in ("0", "false", "False")

    def __init__(
        self,
        parent,
        file_path: str,
        item_data=None,
        password: str = "",
        engine: Optional[PdfEngineDocument] = None,
        allow_risky: bool = False,
    ):
        """PDF okuyucu penceresini başlatır; şifreli dosya ise gerekirse parola sorar."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = self._resolve_parent_db(parent)
        self.file_path = os.path.normpath(str(file_path or ""))
        self.item_data = dict(item_data or {})
        self._cancelled = False
        self._engine: Optional[PdfEngineDocument] = None
        self._debouncer = Debouncer(self)
        self._load_preferences()
        self._init_pdf_interaction_state()
        self._init_pdf_search_state()
        self._init_pdf_links_state()
        self._init_pdf_sidebar_state()
        self._init_pdf_sidebar_tabs_state()
        self._init_pdf_nav_state()
        self._init_pdf_version_state()
        self._init_pdf_tools_state()
        self._init_pdf_ocr_state()
        self._init_pdf_legal_state()

        self._zoom_mode = "custom"
        self._current_page = 0
        self._page_count = 0
        self._global_rotation = 0
        self._page_rotations: Dict[int, int] = {}
        self._page_infos: List[PdfPageInfo] = []
        self._page_slots: List[Tuple[int, int, int, int, int]] = []
        self._canvas_photo_refs: Dict[int, Any] = {}
        self._canvas_img_ids: Dict[int, int] = {}
        self._canvas_box_ids: Dict[int, int] = {}
        self._pending_zoom_anchor: Optional[Tuple[int, float]] = None
        self._inspector_win = None
        self._script_inspector_win = None
        self._security_risks = []
        self._security_banner_dismissed = False
        self._base_status_text = "Salt-okunur PDF okuyucu"

        if engine is not None:
            self._engine = engine
        elif password:
            self._engine = PdfEngineDocument(self.file_path, password=password)
        else:
            self._engine = open_pdf_with_password_prompt(parent, self.file_path)

        if self._engine is None:
            self._cancelled = True
            super().destroy()
            return

        fname = self.item_data.get("name") or os.path.basename(self.file_path) or "Belge.pdf"
        self._security_risks = scan_pdf_engine_active_risks(self._engine)
        if self._security_risks and not allow_risky:
            if not confirm_open_risky_pdf_dialog(
                parent, fname, self._security_risks, mode="viewer", source=self.file_path, engine=self._engine
            ):
                try:
                    self._engine.close()
                except Exception:
                    pass
                self._engine = None
                self._cancelled = True
                super().destroy()
                return

        self._load_engine_metadata()
        self.title(f"{fname} — PDF Belge Okuyucu (Salt-Okunur)")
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
        self._build_external_change_banner()
        self._build_scanned_pdf_banner()
        build_pdf_security_banner(self)
        self._bind_pdf_toolbar_widgets()
        self._build_menubar()
        self.menu_manager.register_window(self, refresh_callback=self.refresh_dynamic_menus)
        self._bind_shortcuts()
        self._bind_canvas_interaction_events()
        self._bind_pdf_search_events()
        self._bind_pdf_link_events()
        self._bind_bookmark_shortcuts()
        self._bind_pdf_nav_shortcuts()
        self._attach_toolbar_tooltips()
        self.set_tool_mode("select")
        self._rebuild_page_layout(preserve_page=0)
        self._refresh_scanned_pdf_banner()
        refresh_pdf_security_banner(self)
        self._refresh_all_sidebar_tabs()
        self._restore_reading_position()
        self._bind_sidebar_width_persistence()
        self._schedule_external_change_poll()
        self.enable_window_maximize()
        try:
            self.pdf_canvas.focus_set()
        except tk.TclError:
            pass

    def _load_engine_metadata(self) -> None:
        """Açık PDF motorundan belge meta verilerini ve sayfa boyut listesini yükler."""
        if self._engine is None:
            self._page_count = 0
            self._page_infos = []
            self._meta = None
            return
        self._meta = self._engine.get_metadata()
        if not self._engine.error and not self._engine.needs_password:
            self._page_count = self._engine.page_count
            self._page_infos = self._engine.get_all_page_infos()
        else:
            self._page_count = 0
            self._page_infos = []

    def destroy(self) -> None:
        """Pencere kapatılırken zamanlayıcıları iptal eder, görselleri ve PDF motorunu serbest bırakır."""
        try:
            self._destroy_version_windows()
        except Exception:
            pass
        try:
            self._destroy_tools_windows()
        except Exception:
            pass
        try:
            self._destroy_ocr_windows()
        except Exception:
            pass
        insp = getattr(self, "_inspector_win", None)
        if insp is not None:
            try:
                if insp.winfo_exists():
                    insp.destroy()
            except Exception:
                pass
            self._inspector_win = None
        scr_insp = getattr(self, "_script_inspector_win", None)
        if scr_insp is not None:
            try:
                if scr_insp.winfo_exists():
                    scr_insp.destroy()
            except Exception:
                pass
            self._script_inspector_win = None
        try:
            self._cleanup_pdf_nav_on_destroy()
        except Exception:
            pass
        try:
            self._capture_and_save_sidebar_width()
        except Exception:
            pass
        try:
            self.withdraw()
        except tk.TclError:
            pass
        if getattr(self, "_debouncer", None) is not None:
            self._debouncer.cancel_all()
        self._canvas_photo_refs.clear()
        self._canvas_img_ids.clear()
        self._canvas_box_ids.clear()
        if hasattr(self, "_thumb_photo_refs"):
            self._thumb_photo_refs.clear()
        if hasattr(self, "_lightbox_wins"):
            for lb_win in list(self._lightbox_wins):
                try:
                    lb_win._photo_ref = None
                except Exception:
                    pass
            self._lightbox_wins.clear()
        if getattr(self, "_engine", None) is not None:
            try:
                self._engine.close()
            except Exception:
                pass
            self._engine = None
        super().destroy()

    def _build_ui(self) -> None:
        """Üst araç çubuğu, meta şerit, kaydırılabilir sayfa tuvali ve durum çubuğunu oluşturur."""
        palette = DOCX_THEMES.get(self._theme_key, DOCX_THEMES["white"])
        self._cover_single_var = tk.BooleanVar(value=self._cover_single)
        self._layout_var = ctk.StringVar(value=_LAYOUT_LABELS.get(self._layout_mode, "Sürekli"))

        toolbar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
        toolbar.pack(fill="x", padx=12, pady=(10, 6))
        self._toolbar = toolbar
        self._build_pdf_search_bar(self)

        self.sidebar_btn = ctk.CTkButton(
            toolbar, text="◧", width=34, height=30, fg_color="#37474f", hover_color="#455a64", command=self.toggle_sidebar
        )
        self.sidebar_btn.pack(side="left", padx=(10, 4), pady=7)

        self.reload_btn = ctk.CTkButton(
            toolbar, text="🔄", width=36, height=30, fg_color="#37474f", hover_color="#455a64", command=self.reload_document_from_disk
        )
        self.reload_btn.pack(side="left", padx=(0, 4), pady=7)

        self.theme_btn = ctk.CTkButton(
            toolbar, text=palette["btn_text"], width=82, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.cycle_reading_theme
        )
        self.theme_btn.pack(side="left", padx=(0, 4), pady=7)

        self.layout_combo = ctk.CTkComboBox(
            toolbar,
            values=list(_LAYOUT_LABELS.values()),
            variable=self._layout_var,
            width=102,
            height=30,
            state="readonly",
            command=lambda lbl: self.set_layout_mode(_LABEL_TO_LAYOUT.get(lbl, "continuous")),
        )
        self.layout_combo.pack(side="left", padx=(0, 4), pady=7)

        self.cover_btn = ctk.CTkButton(
            toolbar,
            text="📖 Kapak",
            width=72,
            height=30,
            fg_color="#1f538d" if self._cover_single else "#37474f",
            hover_color="#455a64",
            command=self.toggle_cover_single,
        )
        if self._layout_mode == "two_page":
            self.cover_btn.pack(side="left", padx=(0, 4), pady=7)

        self.rot_left_btn = ctk.CTkButton(
            toolbar, text="⟲", width=32, height=30, fg_color="#37474f", hover_color="#455a64", command=lambda: self.rotate_document(-90)
        )
        self.rot_left_btn.pack(side="left", padx=(4, 2), pady=7)
        self.rot_right_btn = ctk.CTkButton(
            toolbar, text="⟳", width=32, height=30, fg_color="#37474f", hover_color="#455a64", command=lambda: self.rotate_document(90)
        )
        self.rot_right_btn.pack(side="left", padx=(0, 4), pady=7)

        self._build_tool_mode_buttons(toolbar)

        # Sayfa gezinti kontrolleri
        self.prev_page_btn = ctk.CTkButton(
            toolbar, text="◀", width=30, height=28, fg_color="#37474f", hover_color="#455a64", command=self.prev_page
        )
        self.prev_page_btn.pack(side="left", padx=(4, 2), pady=7)
        self.page_entry = ctk.CTkEntry(toolbar, width=48, height=28, justify="center")
        self.page_entry.pack(side="left", padx=2, pady=7)
        self.page_entry.bind("<Return>", lambda _e: (self._on_page_entry_submit(), "break")[1])
        self.page_total_lbl = ctk.CTkLabel(toolbar, text=f"/ {self._page_count}", font=ctk.CTkFont(size=12), text_color="#cbd5e1")
        self.page_total_lbl.pack(side="left", padx=(2, 4))
        self.next_page_btn = ctk.CTkButton(
            toolbar, text="▶", width=30, height=28, fg_color="#37474f", hover_color="#455a64", command=self.next_page
        )
        self.next_page_btn.pack(side="left", padx=(0, 6), pady=7)

        # Sağ eylem ve yakınlaştırma düğmeleri
        self.external_btn = ctk.CTkButton(
            toolbar, text="📕 Harici", width=82, height=30, fg_color="#1f538d", hover_color="#14375e", command=self._open_in_external_app
        )
        self.external_btn.pack(side="right", padx=(4, 10), pady=7)
        self.folder_btn = ctk.CTkButton(
            toolbar, text="📁", width=36, height=30, fg_color="#37474f", hover_color="#455a64", command=self.open_containing_folder
        )
        self.folder_btn.pack(side="right", padx=3, pady=7)
        self.zoom_in_btn = ctk.CTkButton(
            toolbar, text="🔍+", width=40, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_in
        )
        self.zoom_in_btn.pack(side="right", padx=2, pady=7)
        self.zoom_reset_btn = ctk.CTkButton(
            toolbar, text=f"%{self._zoom_percent}", width=54, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.reset_zoom
        )
        self.zoom_reset_btn.pack(side="right", padx=2, pady=7)
        self.zoom_out_btn = ctk.CTkButton(
            toolbar, text="🔍−", width=40, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.zoom_out
        )
        self.zoom_out_btn.pack(side="right", padx=2, pady=7)
        self.fit_page_btn = ctk.CTkButton(
            toolbar, text="⊡", width=34, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.fit_to_page
        )
        self.fit_page_btn.pack(side="right", padx=2, pady=7)
        self.fit_width_btn = ctk.CTkButton(
            toolbar, text="↔", width=34, height=30, fg_color="#2d3748", hover_color="#4a5568", command=self.fit_to_width
        )
        self.fit_width_btn.pack(side="right", padx=(6, 2), pady=7)

        # Meta şerit
        self.meta_bar = ctk.CTkFrame(self, fg_color="#1e222a", corner_radius=6, height=30)
        self.meta_bar.pack(fill="x", padx=12, pady=(0, 6))
        self.meta_bar.pack_propagate(False)
        self.meta_lbl = ctk.CTkLabel(self.meta_bar, text="", font=ctk.CTkFont(size=11), text_color="#cbd5e1", anchor="w")
        self.meta_lbl.pack(side="left", fill="x", expand=True, padx=10)
        self.enc_badge = ctk.CTkLabel(
            self.meta_bar, text="", corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"), padx=8, pady=2, cursor="hand2"
        )
        self.enc_badge.pack(side="right", padx=10, pady=4)
        self.enc_badge.bind("<Button-1>", self.open_technical_inspector)
        self._build_version_badge_control(self.meta_bar)
        self._update_meta_bar()

        # Sürüklenebilir sol panel + kaydırılabilir sayfa tuvali
        self.paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, sashwidth=5, bg="#2b3340", bd=0)
        self.paned.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        self._build_pdf_sidebar(self.paned)

        self.stage_frame = tk.Frame(self.paned, bg=palette["stage_bg"])
        self.paned.add(self.stage_frame, minsize=420)
        self._scroll_y = ttk.Scrollbar(self.stage_frame, orient="vertical")
        self._scroll_y.pack(side="right", fill="y")
        self._scroll_x = ttk.Scrollbar(self.stage_frame, orient="horizontal")
        self._scroll_x.pack(side="bottom", fill="x")
        self.pdf_canvas = tk.Canvas(
            self.stage_frame,
            bg=palette["stage_bg"],
            highlightthickness=0,
            bd=0,
            takefocus=True,
            yscrollcommand=self._on_canvas_yscroll,
            xscrollcommand=self._scroll_x.set,
        )
        self.pdf_canvas.pack(side="left", fill="both", expand=True)
        self._scroll_y.config(command=self._on_scrollbar_y)
        self._scroll_x.config(command=self.pdf_canvas.xview)
        self.pdf_canvas.bind("<Configure>", self._on_canvas_configure)

        # Durum çubuğu
        status_bar = ctk.CTkFrame(self, fg_color="#1e222a", corner_radius=6, height=28)
        status_bar.pack(fill="x", padx=12, pady=(0, 8))
        status_bar.pack_propagate(False)
        self._status_bar = status_bar
        self.status_lbl = ctk.CTkLabel(status_bar, text=self._base_status_text, font=ctk.CTkFont(size=11), text_color="#90a4ae", anchor="w")
        self.status_lbl.pack(side="left", padx=10)
        self.page_status_lbl = ctk.CTkLabel(status_bar, text="", font=ctk.CTkFont(size=11, weight="bold"), text_color="#93c5fd", anchor="e")
        self.page_status_lbl.pack(side="right", padx=10)
        self._build_pdf_search_drawer(self)

    def _update_meta_bar(self) -> None:
        """Üst meta şeridinde sayfa sayısı, boyut, PDF sürümü ve şifreleme rozetini günceller."""
        meta = self._meta
        if meta is None or meta.error:
            err = meta.error if meta is not None else "PDF yüklenemedi."
            self.meta_lbl.configure(text=f"⚠️ {err}")
            self.enc_badge.configure(text="⚠️ Hata", fg_color="#5c1616", text_color="#fca5a5")
            return
        sz_txt = MTPService.format_file_size(meta.file_size_bytes) if meta.file_size_bytes else "-"
        ver_txt = f"  •  {meta.pdf_version}" if meta.pdf_version else ""
        paper_txt = f"  •  {self._page_infos[0].paper_label}" if self._page_infos else ""
        self.meta_lbl.configure(text=f"📕 PDF Belgesi{ver_txt}  •  {self._page_count} sayfa{paper_txt}  •  {sz_txt}")
        if meta.is_encrypted:
            self.enc_badge.configure(text="🔒 Şifreli (Açık)", fg_color="#1e3a5f", text_color="#bfdbfe")
        else:
            self.enc_badge.configure(text="📄 Salt-Okunur", fg_color="#2d3748", text_color="#cbd5e1")

    def reload_document_from_disk(self) -> None:
        """PDF dosyasını diskten yeniden açıp mevcut sayfa ve düzeni koruyarak yeniler."""
        prev_page = self._current_page
        self.clear_text_selection()
        if self._engine is not None:
            self._engine.close()
        self._engine = open_pdf_with_password_prompt(self, self.file_path)
        if self._engine is None:
            return
        self._load_engine_metadata()
        self._update_meta_bar()
        self._refresh_backup_versions()
        self._hovered_link = None
        self._reset_external_change_state()
        self._scanned_banner_dismissed = False
        self._security_risks = scan_pdf_engine_active_risks(self._engine)
        self._security_banner_dismissed = False
        self._rebuild_page_layout(preserve_page=min(prev_page, max(0, self._page_count - 1)))
        self._refresh_scanned_pdf_banner()
        refresh_pdf_security_banner(self)
        self._refresh_all_sidebar_tabs()
        if self.search_var.get().strip():
            self.perform_search()
        self.status_lbl.configure(text="🔄 PDF diskten yenilendi.")

    def open_technical_inspector(self, _event=None):
        """4 sekmeli PDF Teknik Denetçi ve Belge Özellikleri penceresini açar (Ctrl+I)."""
        existing = getattr(self, "_inspector_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass
        from ib_ui.viewers.ib_pdf_inspector_dialog import PdfInspectorDialog

        win = PdfInspectorDialog(self, self.file_path, engine=self._engine)
        self._inspector_win = win
        return win

    def open_script_inspector(self, _event=None):
        """PDF içindeki script/aktif kod metinlerini salt-okunur ortak pencerede açar."""
        existing = getattr(self, "_script_inspector_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass
        fname = self.item_data.get("name") or os.path.basename(self.file_path) or "Belge.pdf"
        win = open_pdf_script_inspector_dialog(
            self, fname, source=self.file_path, engine=self._engine
        )
        self._script_inspector_win = win
        return win

    def _open_in_external_app(self) -> None:
        """PDF dosyasını işletim sistemindeki varsayılan PDF uygulamasıyla (risk varsa onay alarak) açar."""
        if not (self.file_path and os.path.isfile(self.file_path)):
            return
        risks = list(getattr(self, "_security_risks", None) or [])
        if risks:
            fname = self.item_data.get("name") or os.path.basename(self.file_path) or "Belge.pdf"
            if not confirm_open_risky_pdf_dialog(
                self, fname, risks, mode="external", source=self.file_path, engine=self._engine
            ):
                return
        safe_open_file(self.file_path, parent=self)
