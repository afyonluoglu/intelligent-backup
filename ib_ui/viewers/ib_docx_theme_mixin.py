from __future__ import annotations

import colorsys
import re
import tkinter as tk
from typing import Any, Dict, Optional, Tuple

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

try:
    from ib_ui.explorer.ib_window_utils import WidgetTooltip
except Exception:
    WidgetTooltip = None


_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

DOCX_THEMES: Dict[str, Dict[str, str]] = {
    "white": {
        "key": "white",
        "label": "Açık (Kağıt)",
        "btn_text": "☀️ Kağıt",
        "paper_bg": "#ffffff",
        "paper_fg": "#111827",
        "stage_bg": "#2b303a",
        "muted_fg": "#475569",
        "link_fg": "#1d4ed8",
        "aux_hdr_fg": "#475569",
        "aux_badge_fg": "#4338ca",
        "aux_body_fg": "#334155",
        "err_fg": "#b45309",
        "err_bg": "#fef3c7",
        "search_match_bg": "#fde047",
        "search_match_fg": "#111827",
        "search_active_bg": "#f97316",
        "search_active_fg": "#ffffff",
        "select_bg": "#bfdbfe",
        "select_fg": "#111827",
        "tbl_hdr_bg": "#f1f5f9",
        "tbl_hdr_fg": "#0f172a",
        "tbl_alt_bg": "#f8fafc",
        "tbl_border": "#cbd5e1",
        "focus_bar_bg": "#1e293b",
        "focus_bar_fg": "#f8fafc",
    },
    "sepia": {
        "key": "sepia",
        "label": "Sepya",
        "btn_text": "📜 Sepya",
        "paper_bg": "#f4ecd8",
        "paper_fg": "#3e2723",
        "stage_bg": "#332c24",
        "muted_fg": "#6d5645",
        "link_fg": "#8b4513",
        "aux_hdr_fg": "#5c4333",
        "aux_badge_fg": "#7c2d12",
        "aux_body_fg": "#4e342e",
        "err_fg": "#92400e",
        "err_bg": "#fde68a",
        "search_match_bg": "#f59e0b",
        "search_match_fg": "#1f160f",
        "search_active_bg": "#b45309",
        "search_active_fg": "#fffbeb",
        "select_bg": "#d6c29f",
        "select_fg": "#2e1d12",
        "tbl_hdr_bg": "#e5d7bd",
        "tbl_hdr_fg": "#2e1d12",
        "tbl_alt_bg": "#efe5cf",
        "tbl_border": "#bfa98a",
        "focus_bar_bg": "#2b221a",
        "focus_bar_fg": "#f4ecd8",
    },
    "dark": {
        "key": "dark",
        "label": "Koyu (Gece)",
        "btn_text": "🌙 Gece",
        "paper_bg": "#181c24",
        "paper_fg": "#e5e7eb",
        "stage_bg": "#0f1218",
        "muted_fg": "#9ca3af",
        "link_fg": "#60a5fa",
        "aux_hdr_fg": "#cbd5e1",
        "aux_badge_fg": "#a5b4fc",
        "aux_body_fg": "#d1d5db",
        "err_fg": "#fcd34d",
        "err_bg": "#422006",
        "search_match_bg": "#ca8a04",
        "search_match_fg": "#ffffff",
        "search_active_bg": "#ea580c",
        "search_active_fg": "#ffffff",
        "select_bg": "#2563eb",
        "select_fg": "#ffffff",
        "tbl_hdr_bg": "#252b36",
        "tbl_hdr_fg": "#f3f4f6",
        "tbl_alt_bg": "#1f242e",
        "tbl_border": "#374151",
        "focus_bar_bg": "#0b0e14",
        "focus_bar_fg": "#e5e7eb",
    },
}


def normalize_hex_color(hex_str: str) -> str:
    """Onaltılık renk kodunu '#rrggbb' biçimine normalize eder, geçersizse boş dize döndürür."""
    val = str(hex_str or "").strip()
    if not val:
        return ""
    if not val.startswith("#"):
        val = "#" + val
    if not _HEX_COLOR_RE.match(val):
        return ""
    if len(val) == 4:
        val = "#" + "".join(ch * 2 for ch in val[1:])
    return val.lower()


def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    """Normalize edilmiş '#rrggbb' rengini (r, g, b) tam sayı üçlüsüne çevirir."""
    norm = normalize_hex_color(hex_str) or "#ffffff"
    return int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16)


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    """0-1 aralığındaki RGB bileşenlerini '#rrggbb' dizesine dönüştürür."""
    ri = max(0, min(255, int(round(r * 255.0))))
    gi = max(0, min(255, int(round(g * 255.0))))
    bi = max(0, min(255, int(round(b * 255.0))))
    return f"#{ri:02x}{gi:02x}{bi:02x}"


def _relative_luminance(rgb: Tuple[int, int, int]) -> float:
    """WCAG 2.1 bağıl parlaklık değerini 0.0-1.0 aralığında hesaplar."""
    channels = []
    for c in rgb:
        s = c / 255.0
        channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(rgb1: Tuple[int, int, int], rgb2: Tuple[int, int, int]) -> float:
    """İki RGB renk arasındaki WCAG kontrast oranını döndürür."""
    l1 = _relative_luminance(rgb1)
    l2 = _relative_luminance(rgb2)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def get_docx_theme_palette(theme_key: str) -> Dict[str, str]:
    """Verilen tema anahtarı için DOCX okuma teması renk sözlüğünü döndürür."""
    key = str(theme_key or "white").strip().lower()
    return dict(DOCX_THEMES.get(key, DOCX_THEMES["white"]))


def adapt_docx_bg_for_theme(hex_str: str, theme_key: str) -> str:
    """Belge içi arka plan/gölgeleme rengini aktif okuma temasına göre uyarlar."""
    norm = normalize_hex_color(hex_str)
    key = str(theme_key or "white").strip().lower()
    if not norm or key == "white":
        return norm
    r, g, b = _hex_to_rgb(norm)
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    if key == "dark":
        if l > 0.45:
            new_l = 0.16 + (1.0 - min(0.98, l)) * 0.30
            new_s = min(s, 0.55) if s > 0.12 else s * 0.65
            nr, ng, nb = colorsys.hls_to_rgb(h, new_l, new_s)
            return _rgb_to_hex(nr, ng, nb)
        return norm
    if key == "sepia":
        if l >= 0.95 and s <= 0.08:
            return DOCX_THEMES["sepia"]["paper_bg"]
        if l > 0.80 and s < 0.22:
            # Açık gri/beyaza yakın dolgu renklerini sıcak sepya tonuna harmanlar.
            sr, sg, sb = _hex_to_rgb(DOCX_THEMES["sepia"]["tbl_alt_bg"])
            mix_r = (r * 0.35 + sr * 0.65) / 255.0
            mix_g = (g * 0.35 + sg * 0.65) / 255.0
            mix_b = (b * 0.35 + sb * 0.65) / 255.0
            return _rgb_to_hex(mix_r, mix_g, mix_b)
        return norm
    return norm


def adapt_docx_fg_for_theme(hex_str: str, theme_key: str, bg_hex: str = "") -> str:
    """Belge içi yazı rengini arka plan kontrastını koruyacak şekilde aktif temaya uyarlar."""
    norm = normalize_hex_color(hex_str)
    key = str(theme_key or "white").strip().lower()
    if not norm or key == "white":
        return norm
    palette = get_docx_theme_palette(key)
    eff_bg = normalize_hex_color(bg_hex) or palette["paper_bg"]
    bg_rgb = _hex_to_rgb(eff_bg)
    fg_rgb = _hex_to_rgb(norm)
    if _contrast_ratio(fg_rgb, bg_rgb) >= 4.5:
        return norm

    r, g, b = fg_rgb
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    bg_lum = _relative_luminance(bg_rgb)
    # Koyu arka planda rengi aç, açık arka planda (sepya) rengi koyulaştır.
    if bg_lum < 0.45:
        if s < 0.12 and l < 0.28:
            return palette["paper_fg"]
        for step in range(1, 14):
            cand_l = min(0.93, max(l, 0.50) + step * 0.032)
            nr, ng, nb = colorsys.hls_to_rgb(h, cand_l, min(0.95, s))
            cand_rgb = (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)))
            if _contrast_ratio(cand_rgb, bg_rgb) >= 4.5:
                return _rgb_to_hex(nr, ng, nb)
        return palette["paper_fg"]

    if s < 0.15 and l < 0.30:
        return palette["paper_fg"]
    for step in range(1, 14):
        cand_l = max(0.10, min(l, 0.55) - step * 0.035)
        nr, ng, nb = colorsys.hls_to_rgb(h, cand_l, s)
        cand_rgb = (int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255)))
        if _contrast_ratio(cand_rgb, bg_rgb) >= 4.5:
            return _rgb_to_hex(nr, ng, nb)
    return palette["paper_fg"]


class DocxThemeMixin:
    """DocxViewerDialog için sayfa düzeni (A4/Akışkan), okuma teması ve odak modu davranışlarını sağlar."""

    _A4_PAGE_WIDTH = 800
    _THEME_ORDER = ("white", "sepia", "dark")
    _LAYOUT_MODES = ("a4", "fluid")

    def _init_docx_theme_state(self) -> None:
        """Veritabanı ayarlarından tema ve sayfa genişliği tercihlerini yükler."""
        db = getattr(self, "db", None)
        saved_theme = "white"
        saved_layout = "a4"
        if db is not None:
            try:
                saved_theme = str(db.get_setting("docx_reading_theme", "white") or "white").strip().lower()
                saved_layout = str(db.get_setting("docx_page_layout", "a4") or "a4").strip().lower()
            except Exception:
                pass
        self._reading_theme = saved_theme if saved_theme in DOCX_THEMES else "white"
        self._page_layout = saved_layout if saved_layout in self._LAYOUT_MODES else "a4"
        self._focus_mode = False
        self._focus_saved_chrome: Dict[str, bool] = {}
        self._focus_exit_bar = None
        self._focus_exit_label = None
        self._focus_exit_btn = None
        self._last_stage_w = 0
        self._last_layout_sig = None
        self._theme_btn = None
        self._layout_btn = None
        self._focus_btn = None

    def _build_docx_theme_controls(self, toolbar) -> None:
        """Araç çubuğuna A4/Akışkan düzen, okuma teması ve Odak modu düğmelerini ekler."""
        if ctk is None:
            return
        self._layout_btn = ctk.CTkButton(
            toolbar,
            text="📄 A4",
            width=72,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            font=("Segoe UI", 11),
            command=self.toggle_page_layout,
        )
        self._layout_btn.pack(side="left", padx=(2, 3), pady=7)

        self._theme_btn = ctk.CTkButton(
            toolbar,
            text="☀️ Kağıt",
            width=76,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            font=("Segoe UI", 11),
            command=self.cycle_reading_theme,
        )
        self._theme_btn.pack(side="left", padx=(0, 3), pady=7)

        self._focus_btn = ctk.CTkButton(
            toolbar,
            text="⛶ Odak",
            width=66,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            font=("Segoe UI", 11),
            command=self.toggle_focus_mode,
        )
        self._focus_btn.pack(side="left", padx=(0, 6), pady=7)

        self._update_theme_controls_ui()
        if WidgetTooltip is not None:
            WidgetTooltip(
                self._layout_btn,
                "Sayfa Genişliği Modu",
                "Ortalanmış A4 sayfa (800px) veya pencereye yayılan Akışkan görünüm arasında geçiş yapar.",
                "Tercihiniz sonraki açılışlarda da korunur.",
            )
            WidgetTooltip(
                self._theme_btn,
                "Okuma Teması",
                "Açık Kağıt, göz dostu Sepya ve Koyu Gece okuma temaları arasında geçiş yapar.",
                "Metin ve tablo renkleri kontrast korunarak uyarlanır.",
            )
            WidgetTooltip(
                self._focus_btn,
                "Odak Modu",
                "Üst araç çubuklarını ve panelleri gizleyerek yalnızca belgeye odaklanmanızı sağlar.",
                shortcut="F10 / Esc",
            )

    def _build_focus_exit_bar(self, parent) -> None:
        """Odak modu etkinken ekranın üstünde görünecek ince çıkış şeridini oluşturur."""
        palette = get_docx_theme_palette(self._reading_theme)
        self._focus_exit_bar = tk.Frame(parent, bg=palette["focus_bar_bg"], padx=14, pady=4)
        self._focus_exit_label = tk.Label(
            self._focus_exit_bar,
            text="Odak Okuma Modu — Çıkmak için F10 veya Esc tuşuna basın",
            bg=palette["focus_bar_bg"],
            fg=palette["focus_bar_fg"],
            font=("Segoe UI", 10),
        )
        self._focus_exit_label.pack(side="left")
        self._focus_exit_btn = tk.Button(
            self._focus_exit_bar,
            text="✕ Odaktan Çık (Esc)",
            bg="#334155",
            fg="#f8fafc",
            activebackground="#475569",
            activeforeground="#ffffff",
            relief="flat",
            padx=10,
            pady=2,
            font=("Segoe UI", 9, "bold"),
            command=lambda: self.toggle_focus_mode(False),
        )
        self._focus_exit_btn.pack(side="right")

    def _update_theme_controls_ui(self) -> None:
        """Tema, sayfa genişliği ve odak düğme etiketlerini mevcut duruma göre günceller."""
        palette = get_docx_theme_palette(self._reading_theme)
        if getattr(self, "_layout_btn", None) is not None:
            is_a4 = self._page_layout == "a4"
            self._layout_btn.configure(
                text="📄 A4" if is_a4 else "↔ Akışkan",
                fg_color="#1f538d" if is_a4 else "#37474f",
            )
        if getattr(self, "_theme_btn", None) is not None:
            self._theme_btn.configure(text=palette["btn_text"])
        if getattr(self, "_focus_btn", None) is not None:
            self._focus_btn.configure(fg_color="#1f538d" if self._focus_mode else "#37474f")

    def _apply_theme_to_doc_widgets(self) -> None:
        """Aktif temanın renklerini doc_text, sahne çerçevesi ve odak çubuğuna uygular."""
        palette = get_docx_theme_palette(self._reading_theme)
        if getattr(self, "doc_wrap", None) is not None:
            try:
                self.doc_wrap.configure(bg=palette["stage_bg"])
            except Exception:
                pass
        if getattr(self, "_doc_stage", None) is not None:
            try:
                self._doc_stage.configure(bg=palette["stage_bg"])
            except Exception:
                pass
        if getattr(self, "doc_text", None) is not None:
            try:
                if getattr(self, "_paper_frame", None) is not None:
                    self._paper_frame.configure(bg=palette["paper_bg"])
                self.doc_text.configure(
                    bg=palette["paper_bg"],
                    fg=palette["paper_fg"],
                    insertbackground=palette["paper_fg"],
                    selectbackground=palette["select_bg"],
                    selectforeground=palette["select_fg"],
                    inactiveselectbackground=palette["select_bg"],
                )
                self.doc_text.tag_raise("sel")
            except Exception:
                pass
        if getattr(self, "_focus_exit_bar", None) is not None:
            try:
                self._focus_exit_bar.configure(bg=palette["focus_bar_bg"])
                if self._focus_exit_label is not None:
                    self._focus_exit_label.configure(bg=palette["focus_bar_bg"], fg=palette["focus_bar_fg"])
            except Exception:
                pass

    def set_reading_theme(self, theme_key: str, persist: bool = True, rerender: bool = True) -> None:
        """Okuma temasını değiştirir, tercihi kaydeder ve belgeyi yeniden çizer."""
        key = str(theme_key or "white").strip().lower()
        if key not in DOCX_THEMES:
            key = "white"
        self._reading_theme = key
        if persist and getattr(self, "db", None) is not None:
            try:
                self.db.set_setting("docx_reading_theme", key)
            except Exception:
                pass
        self._apply_theme_to_doc_widgets()
        self._update_theme_controls_ui()
        if rerender and hasattr(self, "_render_document_content") and getattr(self, "_doc", None) is not None:
            anchor = self._capture_scroll_anchor() if hasattr(self, "_capture_scroll_anchor") else None
            self._render_document_content(scroll_anchor=anchor)

    def cycle_reading_theme(self) -> None:
        """Açık Kağıt, Sepya ve Koyu okuma temaları arasında sırayla geçiş yapar."""
        try:
            idx = self._THEME_ORDER.index(self._reading_theme)
        except ValueError:
            idx = 0
        next_key = self._THEME_ORDER[(idx + 1) % len(self._THEME_ORDER)]
        self.set_reading_theme(next_key, persist=True, rerender=True)

    def set_page_layout(self, mode: str, persist: bool = True) -> None:
        """Sayfa düzenini A4 (ortalanmış 800px) veya Akışkan moda geçirir."""
        norm = str(mode or "a4").strip().lower()
        if norm not in self._LAYOUT_MODES:
            norm = "a4"
        self._page_layout = norm
        if persist and getattr(self, "db", None) is not None:
            try:
                self.db.set_setting("docx_page_layout", norm)
            except Exception:
                pass
        self._update_theme_controls_ui()
        self._apply_page_layout_geometry(force=True)
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and getattr(renderer, "_border_mgr", None) is not None:
            renderer._border_mgr._last_base_w = 0
            renderer._border_mgr.schedule_sync(25)

    def toggle_page_layout(self) -> None:
        """A4 sayfa ve Akışkan sayfa düzenleri arasında geçiş yapar."""
        next_mode = "fluid" if self._page_layout == "a4" else "a4"
        self.set_page_layout(next_mode, persist=True)

    def _sync_page_layout_geometry(self, event=None) -> None:
        """Sahne çerçevesinin boyutu değiştiğinde doc_text yerleşimini günceller."""
        stage = getattr(self, "_doc_stage", None)
        if stage is None:
            return
        try:
            stage_w = int(getattr(event, "width", 0) or stage.winfo_width() or 0)
            stage_h = int(getattr(event, "height", 0) or stage.winfo_height() or 0)
        except Exception:
            stage_w, stage_h = 0, 0
        cur_sz = (stage_w, stage_h)
        if stage_w <= 20 or cur_sz == getattr(self, "_last_stage_size", (0, 0)):
            return
        self._last_stage_size = cur_sz
        self._last_stage_w = stage_w
        self._apply_page_layout_geometry(stage_w=stage_w, stage_h=stage_h)

    def _effective_a4_width(self) -> int:
        """DPI ölçeğine ve aktif yakınlaştırma oranına göre A4 sayfa genişliğini piksel cinsinden hesaplar."""
        scale = 1.0
        if hasattr(self, "_get_widget_scaling"):
            try:
                scale = max(1.0, min(2.0, float(self._get_widget_scaling())))
            except Exception:
                scale = 1.0
        zoom_scale = max(0.5, min(3.0, float(getattr(self, "_zoom_percent", 100) or 100) / 100.0))
        return max(320, int(round(self._A4_PAGE_WIDTH * scale * zoom_scale)))

    def _apply_page_layout_geometry(self, force: bool = False, stage_w: int = 0, stage_h: int = 0) -> None:
        """Aktif sayfa düzenine göre self.doc_text bileşenini sahne içinde konumlandırır."""
        doc_text = getattr(self, "doc_text", None)
        stage = getattr(self, "_doc_stage", None)
        if doc_text is None or stage is None:
            return
        try:
            stage_w = int(stage_w or stage.winfo_width() or 0)
            stage_h = int(stage_h or stage.winfo_height() or 0)
        except Exception:
            stage_w, stage_h = 0, 0

        target_w = self._effective_a4_width()
        zoom_scale = max(0.5, min(3.0, float(getattr(self, "_zoom_percent", 100) or 100) / 100.0))
        pad_x = max(12, min(80, int(round(32 * zoom_scale)))) if self._page_layout == "a4" else 32
        pad_y = max(10, min(56, int(round(22 * zoom_scale)))) if self._page_layout == "a4" else 22
        use_fluid = (self._page_layout == "fluid") or (stage_w > 20 and stage_w <= target_w)
        doc_h = (stage_h - 2 * pad_y) if stage_h > (2 * pad_y + 40) else 0
        sig = ("fluid", 0, pad_x, pad_y, doc_h) if use_fluid else ("a4", target_w, pad_x, pad_y, doc_h)
        if not force and sig == self._last_layout_sig:
            return
        self._last_layout_sig = sig

        try:
            doc_text.configure(padx=pad_x, pady=0)
            paper = getattr(self, "_paper_frame", None)
            if paper is not None:
                paper.place_forget()
                if use_fluid:
                    paper.place(relx=0.0, rely=0.0, anchor="nw", width="", relwidth=1.0, relheight=1.0)
                else:
                    paper.place(relx=0.5, rely=0.0, anchor="n", relwidth="", width=target_w, relheight=1.0)
                paper.lower(doc_text)
            doc_text.place_forget()
            h_kw = {"height": doc_h, "relheight": ""} if doc_h > 0 else {"height": "", "relheight": 1.0}
            if use_fluid:
                doc_text.place(relx=0.0, y=pad_y, anchor="nw", width="", relwidth=1.0, **h_kw)
            else:
                doc_text.place(relx=0.5, y=pad_y, anchor="n", relwidth="", width=target_w, **h_kw)
        except Exception:
            pass
        try:
            doc_text.xview_moveto(0.0)
        except Exception:
            pass

    def toggle_focus_mode(self, enable: Optional[bool] = None) -> None:
        """Odak (tam ekran) okuma modunu açar veya kapatır, çevre panelleri gizleyip geri yükler."""
        target = (not self._focus_mode) if enable is None else bool(enable)
        if target == self._focus_mode:
            return

        if target:
            self._focus_saved_chrome = {
                "toc_visible": bool(getattr(self, "_toc_visible", False)),
                "search_drawer_visible": bool(getattr(self, "_search_drawer_visible", False)),
                "external_banner_visible": bool(getattr(self, "_external_banner_visible", False)),
            }
            for attr in (
                "toolbar_frame",
                "search_bar",
                "_meta_strip_frame",
                "_external_change_banner",
                "search_drawer_frame",
                "footer_frame",
            ):
                widget = getattr(self, attr, None)
                if widget is not None:
                    try:
                        widget.pack_forget()
                    except Exception:
                        pass
            if hasattr(self, "_hide_sidebar_pane"):
                self._hide_sidebar_pane()
            if self._focus_exit_bar is not None and getattr(self, "body_frame", None) is not None:
                try:
                    self._focus_exit_bar.pack(fill="x", before=self.body_frame)
                except Exception:
                    self._focus_exit_bar.pack(fill="x")
            self._focus_mode = True
            try:
                self.attributes("-fullscreen", True)
            except Exception:
                pass
        else:
            try:
                self.attributes("-fullscreen", False)
            except Exception:
                pass
            if self._focus_exit_bar is not None:
                try:
                    self._focus_exit_bar.pack_forget()
                except Exception:
                    pass
            body = getattr(self, "body_frame", None)
            if getattr(self, "toolbar_frame", None) is not None:
                self.toolbar_frame.pack(fill="x", padx=12, pady=(10, 6), before=body)
            if getattr(self, "search_bar", None) is not None:
                self.search_bar.pack(fill="x", padx=12, pady=(0, 6), before=body)
            if getattr(self, "_meta_strip_frame", None) is not None:
                self._meta_strip_frame.pack(fill="x", padx=12, pady=(0, 6), before=body)
            if self._focus_saved_chrome.get("external_banner_visible") and getattr(self, "_external_change_banner", None) is not None:
                self._external_change_banner.pack(fill="x", padx=12, pady=(0, 6), before=body)
            if self._focus_saved_chrome.get("toc_visible") and getattr(self, "toc_frame", None) is not None:
                if hasattr(self, "_show_sidebar_pane"):
                    self._show_sidebar_pane()
                else:
                    self.toc_frame.pack(side="left", fill="y", padx=(0, 8), before=getattr(self, "doc_wrap", None))
            if getattr(self, "footer_frame", None) is not None:
                self.footer_frame.pack(fill="x", padx=12, pady=(0, 10))
            if self._focus_saved_chrome.get("search_drawer_visible") and getattr(self, "search_drawer_frame", None) is not None:
                drawer_kw = {"fill": "x", "padx": 12, "pady": (0, 6)}
                if getattr(self, "footer_frame", None) is not None:
                    drawer_kw["before"] = self.footer_frame
                self.search_drawer_frame.pack(**drawer_kw)
            self._focus_mode = False

        self._update_theme_controls_ui()
        self._apply_page_layout_geometry(force=True)
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and getattr(renderer, "_border_mgr", None) is not None:
            renderer._border_mgr._last_base_w = 0
            renderer._border_mgr.schedule_sync(25)


def _estimate_docx_element_weight(el) -> int:
    """Paragraf veya tablo öğesi için yaklaşık dikey görünüm yüksekliği ağırlığını döndürür."""
    if hasattr(el, "rows"):
        row_total = 0
        for row in getattr(el, "rows", ()) or ():
            cell_h = max(
                (
                    sum(max(24, (len(getattr(p, "plain_text", "") or "") // 55 + 1) * 20) for p in (getattr(c, "paragraphs", ()) or ()))
                    for c in row
                ),
                default=24,
            )
            row_total += cell_h + 12
        return max(36, row_total)
    txt = getattr(el, "plain_text", "") or ""
    h = 24 + (len(txt) // 70) * 20 + int(getattr(el, "space_before_px", 0) or 0) + int(getattr(el, "space_after_px", 0) or 0)
    for r in getattr(el, "runs", ()) or ():
        if getattr(r, "image_media_path", ""):
            h += max(48, int(getattr(r, "image_h_px", 0) or 120))
    return max(24, h)


def reset_docx_page_state(
    tb,
    page_state: dict,
    elements=None,
    meta_pages: int = 0,
    compact: bool = False,
) -> None:
    """Belge çizimi başında sayfa işaret haritasını sıfırlar ve açık kırılım yoksa tahmini sayfa sınırlarını hesaplar."""
    page_state["marks"] = {1: "docx_page_1"}
    page_state["num"] = 1
    page_state["just_broke"] = False
    page_state["est_breaks"] = {}
    page_state["est_total"] = 0
    try:
        tb.mark_set("docx_page_1", "1.0")
        tb.mark_gravity("docx_page_1", "left")
    except tk.TclError:
        pass
    if compact or not elements or int(meta_pages or 0) <= 1 or len(elements) < 2:
        return
    has_explicit = any(
        getattr(el, "page_break_before", False)
        or any(getattr(r, "is_page_break", False) for r in (getattr(el, "runs", ()) or ()))
        for el in elements
    )
    if has_explicit:
        return
    weights = [_estimate_docx_element_weight(el) for el in elements]
    total_w = max(1, sum(weights))
    target_pages = min(int(meta_pages), len(elements))
    est_breaks: Dict[int, int] = {}
    cum = 0
    next_page = 2
    n_elems = len(elements)
    for idx, w in enumerate(weights):
        if idx > 0 and next_page <= target_pages:
            threshold = total_w * (next_page - 1) / target_pages
            if cum >= threshold or (n_elems - idx) <= (target_pages - next_page + 1):
                est_breaks[idx] = next_page
                next_page += 1
        cum += w
    page_state["est_breaks"] = est_breaks
    page_state["est_total"] = target_pages


def maybe_emit_estimated_page_break(tb, page_state: dict, elem_idx: int, compact: bool) -> None:
    """Açık XML sayfa sonu içermeyen belgelerde hesaplanan öğe sınırında tahmini sayfa ayırıcısı ekler."""
    if compact:
        return
    p_num = (page_state.get("est_breaks") or {}).get(elem_idx)
    if not p_num:
        return
    page_state["num"] = p_num
    try:
        cur_col = int(str(tb.index("end-1c")).split(".")[1])
        if cur_col > 0:
            tb.insert("end", "\n")
    except Exception:
        pass
    mark = f"docx_page_{p_num}"
    try:
        pos = tb.index("end-1c")
        tb.mark_set(mark, pos)
        tb.mark_gravity(mark, "left")
    except tk.TclError:
        pass
    page_state.setdefault("marks", {})[p_num] = mark
    est_tot = int(page_state.get("est_total") or p_num)
    tb.insert("end", f"──────────  ~Sayfa {p_num} / {est_tot} (Tahmini)  ──────────\n", "rich_page_sep")
    page_state["just_broke"] = True


def emit_docx_page_break(tb, page_state: dict, compact: bool) -> None:
    """Ardışık tekrarı önleyerek görsel sayfa numarası ayırıcısı (Sayfa N) ve atlama işareti ekler."""
    if compact or page_state.get("just_broke"):
        return
    p_num = int(page_state.get("num") or 1) + 1
    page_state["num"] = p_num
    try:
        cur_col = int(str(tb.index("end-1c")).split(".")[1])
        if cur_col > 0:
            tb.insert("end", "\n")
    except Exception:
        pass
    mark = f"docx_page_{p_num}"
    try:
        pos = tb.index("end-1c")
        tb.mark_set(mark, pos)
        tb.mark_gravity(mark, "left")
    except tk.TclError:
        pass
    marks = page_state.setdefault("marks", {})
    marks[p_num] = mark
    tb.insert("end", f"──────────  Sayfa {p_num}  ──────────\n", "rich_page_sep")
    page_state["just_broke"] = True
