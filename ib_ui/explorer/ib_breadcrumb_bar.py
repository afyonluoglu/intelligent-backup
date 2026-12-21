"""Breadcrumb çubuğu için DPI uyumlu akıllı kısaltma ve tıklanabilir '...' açılır menü modülü."""

from dataclasses import dataclass
import math
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, List, Optional, Sequence, Tuple
import customtkinter as ctk
from ib_ui.explorer.ib_theme import get_color
from ib_ui.explorer.ib_window_utils import WidgetTooltip

BREADCRUMB_FONT_SIZE = 12
BTN_PAD_LOGICAL = 16
BTN_MIN_LOGICAL_W = 24
ELLIPSIS_TEXT = "..."
ELLIPSIS_MIN_LOGICAL_W = 28
SEP_LOGICAL_W = 12
PACK_PADX_TOTAL = 2
FRAME_MARGIN_LOGICAL = 14
DEFAULT_MAX_SEG_CHARS = 22


@dataclass
class BreadcrumbItem:
    """Breadcrumb çubuğunda çizilecek tek bir klasör segmentini veya '...' açılır butonunu temsil eder."""

    kind: str
    index: Optional[int]
    full_text: str
    display_text: str
    is_last: bool
    is_truncated: bool
    logical_width: int
    phys_width: int


@dataclass
class BreadcrumbLayout:
    """Hesaplanan breadcrumb öğelerini, gizlenen klasör indekslerini ve toplam fiziksel genişliği tutar."""

    items: List[BreadcrumbItem]
    hidden_indices: List[int]
    total_phys_width: int


def truncate_segment_label(text: str, max_chars: int) -> Tuple[str, bool]:
    """Klasör adını verilen karakter sınırını aşıyorsa sonuna '…' ekleyerek kısaltır."""
    clean = str(text or "")
    limit = max(5, int(max_chars))
    if len(clean) <= limit:
        return clean, False
    cut = max(4, limit - 1)
    return clean[:cut].rstrip() + "…", True


def calc_button_widths(
    text: str,
    is_bold: bool,
    measure_text: Callable[[str, bool], int],
    scaling: float,
    min_logical: int = BTN_MIN_LOGICAL_W,
) -> Tuple[int, int]:
    """Metin piksel genişliği ve DPI ölçeğine göre CTkButton mantıksal ve fiziksel genişliğini döndürür."""
    text_px = max(0, int(measure_text(text, is_bold)))
    logical_w = max(min_logical, int(math.ceil(text_px / scaling)) + BTN_PAD_LOGICAL)
    phys_w = int(math.ceil(logical_w * scaling)) + PACK_PADX_TOTAL
    return logical_w, phys_w


def fit_label_to_phys_width(
    text: str,
    max_phys_w: int,
    is_bold: bool,
    measure_text: Callable[[str, bool], int],
    scaling: float,
) -> Tuple[str, bool, int, int]:
    """Etiketi verilen fiziksel genişliğe sığacak şekilde korur veya ikili arama ile '…' ekleyerek kısaltır."""
    clean = str(text or "")
    full_lw, full_pw = calc_button_widths(clean, is_bold, measure_text, scaling)
    if full_pw <= max_phys_w or len(clean) <= 1:
        return clean, False, full_lw, full_pw

    lo = 1
    hi = len(clean) - 1
    best_text = clean[:1] + "…"
    best_lw, best_pw = calc_button_widths(best_text, is_bold, measure_text, scaling)

    while lo <= hi:
        mid = (lo + hi) // 2
        cand = clean[:mid].rstrip() + "…"
        c_lw, c_pw = calc_button_widths(cand, is_bold, measure_text, scaling)
        if c_pw <= max_phys_w:
            best_text, best_lw, best_pw = cand, c_lw, c_pw
            lo = mid + 1
        else:
            hi = mid - 1

    return best_text, True, best_lw, best_pw


def _make_segment_item(
    idx: int,
    full_text: str,
    display_text: str,
    is_last: bool,
    is_truncated: bool,
    logical_w: int,
    phys_w: int,
) -> BreadcrumbItem:
    """Klasör segmenti için standart BreadcrumbItem nesnesi oluşturur."""
    return BreadcrumbItem(
        kind="segment",
        index=idx,
        full_text=full_text,
        display_text=display_text,
        is_last=is_last,
        is_truncated=is_truncated,
        logical_width=logical_w,
        phys_width=phys_w,
    )


def _calc_total_phys_width(items: Sequence[BreadcrumbItem], sep_phys_w: int) -> int:
    """Görünür öğeler ve aralarındaki ayırıcıların toplam fiziksel genişliğini hesaplar."""
    if not items:
        return 0
    return sum(it.phys_width for it in items) + sep_phys_w * (len(items) - 1)


def compute_breadcrumb_layout(
    parts: Sequence[str],
    avail_width: int,
    measure_text: Callable[[str, bool], int],
    scaling: float = 1.0,
    max_seg_chars: int = DEFAULT_MAX_SEG_CHARS,
) -> BreadcrumbLayout:
    """Klasör yolu parçalarını verilen genişliğe göre akıllı kısaltma ve orta '...' ile yerleştirir."""
    part_list = [str(p) for p in (parts or [])]
    if not part_list:
        return BreadcrumbLayout(items=[], hidden_indices=[], total_phys_width=0)

    eff_scale = max(0.5, float(scaling or 1.0))
    safe_avail = max(60, int(avail_width) - int(math.ceil(FRAME_MARGIN_LOGICAL * eff_scale)))
    sep_phys_w = int(math.ceil(SEP_LOGICAL_W * eff_scale)) + PACK_PADX_TOTAL
    ellipsis_lw, ellipsis_pw = calc_button_widths(
        ELLIPSIS_TEXT, True, measure_text, eff_scale, min_logical=ELLIPSIS_MIN_LOGICAL_W
    )
    ellipsis_item = BreadcrumbItem(
        kind="ellipsis",
        index=None,
        full_text=ELLIPSIS_TEXT,
        display_text=ELLIPSIS_TEXT,
        is_last=False,
        is_truncated=False,
        logical_width=ellipsis_lw,
        phys_width=ellipsis_pw,
    )

    last_idx = len(part_list) - 1

    # 1) Tüm parçalar orijinal metinleriyle sığıyorsa doğrudan göster.
    full_items: List[BreadcrumbItem] = []
    for idx, text in enumerate(part_list):
        is_last = idx == last_idx
        lw, pw = calc_button_widths(text, is_last, measure_text, eff_scale)
        full_items.append(_make_segment_item(idx, text, text, is_last, False, lw, pw))
    full_total = _calc_total_phys_width(full_items, sep_phys_w)
    if full_total <= safe_avail:
        return BreadcrumbLayout(items=full_items, hidden_indices=[], total_phys_width=full_total)

    # 2) Tek klasör varsa mevcut alana sığacak şekilde kısalt.
    if len(part_list) == 1:
        disp, trunc, lw, pw = fit_label_to_phys_width(part_list[0], safe_avail, True, measure_text, eff_scale)
        item = _make_segment_item(0, part_list[0], disp, True, trunc, lw, pw)
        return BreadcrumbLayout(items=[item], hidden_indices=[], total_phys_width=pw)

    # 3) İki klasör varsa önce kökü karakter limitiyle kısalt, hâlâ sığmazsa aktif klasöre öncelik ver.
    if len(part_list) == 2:
        root_disp, root_trunc = truncate_segment_label(part_list[0], max_seg_chars)
        r_lw, r_pw = calc_button_widths(root_disp, False, measure_text, eff_scale)
        c_lw, c_pw = calc_button_widths(part_list[1], True, measure_text, eff_scale)
        if r_pw + sep_phys_w + c_pw <= safe_avail:
            items = [
                _make_segment_item(0, part_list[0], root_disp, False, root_trunc, r_lw, r_pw),
                _make_segment_item(1, part_list[1], part_list[1], True, False, c_lw, c_pw),
            ]
            return BreadcrumbLayout(
                items=items, hidden_indices=[], total_phys_width=_calc_total_phys_width(items, sep_phys_w)
            )
        inner_budget = max(40, safe_avail - sep_phys_w)
        cur_budget = min(c_pw, max(int(inner_budget * 0.65), inner_budget - r_pw))
        c_disp, c_trunc, c_lw, c_pw = fit_label_to_phys_width(
            part_list[1], cur_budget, True, measure_text, eff_scale
        )
        root_budget = max(24, inner_budget - c_pw)
        r_disp, r_trunc, r_lw, r_pw = fit_label_to_phys_width(
            part_list[0], root_budget, False, measure_text, eff_scale
        )
        items = [
            _make_segment_item(0, part_list[0], r_disp, False, r_trunc, r_lw, r_pw),
            _make_segment_item(1, part_list[1], c_disp, True, c_trunc, c_lw, c_pw),
        ]
        return BreadcrumbLayout(
            items=items, hidden_indices=[], total_phys_width=_calc_total_phys_width(items, sep_phys_w)
        )

    # 4) Üç veya daha fazla klasörde önce aktif olmayan uzun isimleri kısaltarak '...' olmadan dene.
    short_items: List[BreadcrumbItem] = []
    for idx, text in enumerate(part_list):
        is_last = idx == last_idx
        if is_last:
            disp, trunc = text, False
        else:
            disp, trunc = truncate_segment_label(text, max_seg_chars)
        lw, pw = calc_button_widths(disp, is_last, measure_text, eff_scale)
        short_items.append(_make_segment_item(idx, text, disp, is_last, trunc, lw, pw))
    short_total = _calc_total_phys_width(short_items, sep_phys_w)
    if short_total <= safe_avail:
        return BreadcrumbLayout(items=short_items, hidden_indices=[], total_phys_width=short_total)

    # 5) Akıllı Orta Kısaltma: [kök] › [...] › [sığan son üst klasörler] › [aktif klasör]
    root_item = short_items[0]
    current_item = short_items[last_idx]
    keep_root = True
    base_cost = root_item.phys_width + sep_phys_w + ellipsis_pw + sep_phys_w + current_item.phys_width

    if base_cost > safe_avail:
        min_root_w = int(72 * eff_scale)
        avail_for_root = safe_avail - (sep_phys_w + ellipsis_pw + sep_phys_w + current_item.phys_width)
        if avail_for_root >= min_root_w:
            r_disp, r_trunc, r_lw, r_pw = fit_label_to_phys_width(
                part_list[0], avail_for_root, False, measure_text, eff_scale
            )
            root_item = _make_segment_item(0, part_list[0], r_disp, False, r_trunc, r_lw, r_pw)
            base_cost = root_item.phys_width + sep_phys_w + ellipsis_pw + sep_phys_w + current_item.phys_width
        else:
            keep_root = False
            base_cost = ellipsis_pw + sep_phys_w + current_item.phys_width
            if base_cost > safe_avail:
                cur_budget = max(24, safe_avail - (ellipsis_pw + sep_phys_w))
                c_disp, c_trunc, c_lw, c_pw = fit_label_to_phys_width(
                    part_list[last_idx], cur_budget, True, measure_text, eff_scale
                )
                current_item = _make_segment_item(
                    last_idx, part_list[last_idx], c_disp, True, c_trunc, c_lw, c_pw
                )
                base_cost = ellipsis_pw + sep_phys_w + current_item.phys_width

    remaining = max(0, safe_avail - base_cost)
    tail_items: List[BreadcrumbItem] = []
    min_walk_idx = 1 if keep_root else 0

    for idx in range(last_idx - 1, min_walk_idx, -1):
        cand = short_items[idx]
        need = cand.phys_width + sep_phys_w
        if need <= remaining:
            tail_items.append(cand)
            remaining -= need
        else:
            break
    tail_items.reverse()

    tail_start = tail_items[0].index if tail_items else last_idx
    hidden_start = 1 if keep_root else 0
    hidden_indices = list(range(hidden_start, tail_start))

    # Tek bir ara klasör gizlenecekse ve '...' yerine kendisi sığıyorsa doğrudan göster.
    if len(hidden_indices) == 1:
        only_idx = hidden_indices[0]
        only_item = short_items[only_idx]
        if only_item.phys_width <= ellipsis_pw + remaining:
            prefix = [root_item] if keep_root else []
            items = prefix + [only_item] + tail_items + [current_item]
            return BreadcrumbLayout(
                items=items, hidden_indices=[], total_phys_width=_calc_total_phys_width(items, sep_phys_w)
            )

    prefix = [root_item] if keep_root else []
    items = prefix + [ellipsis_item] + tail_items + [current_item]
    return BreadcrumbLayout(
        items=items,
        hidden_indices=hidden_indices,
        total_phys_width=_calc_total_phys_width(items, sep_phys_w),
    )


def _get_measure_func(frame, scaling: float) -> Callable[[str, bool], int]:
    """Önbellekli piksel tabanlı Tk font ölçüm fonksiyonu döndürür; hata halinde güvenli yedek kullanır."""
    eff_scale = max(0.5, float(scaling or 1.0))
    px_size = -max(8, int(round(BREADCRUMB_FONT_SIZE * eff_scale)))
    cache = getattr(frame, "_bc_measure_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        try:
            frame._bc_measure_cache = cache
        except Exception:
            pass

    def _measure(text: str, is_bold: bool) -> int:
        """Verilen metnin belirtilen kalınlıktaki gerçek piksel genişliğini döndürür."""
        weight = "bold" if is_bold else "normal"
        key = (px_size, weight)
        try:
            fnt = cache.get(key)
            if fnt is None:
                fnt = tkfont.Font(root=frame, family="Segoe UI", size=px_size, weight=weight)
                cache[key] = fnt
            return int(fnt.measure(text))
        except Exception:
            return int(math.ceil(len(str(text)) * 7.5 * eff_scale))

    return _measure


def _destroy_overflow_menu(app) -> None:
    """Açık veya önceki breadcrumb açılır menüsünü güvenli biçimde yok eder."""
    old_menu = getattr(app, "_breadcrumb_overflow_menu", None)
    if old_menu is not None:
        try:
            old_menu.destroy()
        except Exception:
            pass
        try:
            app._breadcrumb_overflow_menu = None
        except Exception:
            pass


def show_breadcrumb_overflow_menu(app, anchor_widget, parts: Sequence[str], hidden_indices: Sequence[int]) -> None:
    """Gizlenen ara klasörleri tema uyumlu açılır menüde listeler ve tek tıkla geçiş sağlar."""
    if not hidden_indices or anchor_widget is None:
        return
    WidgetTooltip.hide_all()
    _destroy_overflow_menu(app)

    menu = tk.Menu(
        app.breadcrumb_frame,
        tearoff=0,
        background=get_color("menu_bg", "#333333"),
        foreground=get_color("menu_fg", "#ffffff"),
        activebackground=get_color("menu_active_bg", "#1f538d"),
        activeforeground=get_color("menu_active_fg", "#ffffff"),
        font=("Segoe UI", 11),
    )
    app._breadcrumb_overflow_menu = menu

    for depth_idx in hidden_indices:
        if 0 <= depth_idx < len(parts):
            label_text = f"📁  {parts[depth_idx]}"
            menu.add_command(
                label=label_text,
                command=lambda d=depth_idx: app.navigate_to_breadcrumb_depth(d),
            )

    if hasattr(app, "show_full_content_path_dialog"):
        menu.add_separator()
        menu.add_command(
            label="ℹ️  Tam Klasör Yolunu Göster",
            command=app.show_full_content_path_dialog,
        )

    try:
        x = anchor_widget.winfo_rootx()
        y = anchor_widget.winfo_rooty() + anchor_widget.winfo_height() + 2
        menu.tk_popup(x, y)
    finally:
        try:
            menu.grab_release()
        except Exception:
            pass


def render_breadcrumb_bar(app) -> None:
    """Breadcrumb çubuğunu gerçek piksel ölçümü, akıllı kısaltma ve tıklanabilir '...' menüsüyle yeniden çizer."""
    if not hasattr(app, "breadcrumb_frame"):
        return

    frame = app.breadcrumb_frame
    parts = list(getattr(app, "current_folder_parts", []) or [])
    avail_w = frame.winfo_width()
    if avail_w < 120:
        avail_w = 520

    sig = (tuple(parts), avail_w)
    if sig == getattr(app, "_last_breadcrumb_sig", None):
        return
    app._last_breadcrumb_sig = sig

    WidgetTooltip.hide_all()
    _destroy_overflow_menu(app)

    for child in frame.winfo_children():
        child.destroy()

    if not parts:
        ctk.CTkLabel(
            frame,
            text="📄 Dosyalar ve Klasörler",
            font=ctk.CTkFont(size=BREADCRUMB_FONT_SIZE, weight="bold"),
            anchor="w",
        ).pack(side="left", padx=8)
        return

    try:
        scaling = float(frame._get_widget_scaling())
    except Exception:
        scaling = 1.0

    measure_fn = _get_measure_func(frame, scaling)
    layout = compute_breadcrumb_layout(parts, avail_w, measure_fn, scaling=scaling)

    normal_font = ctk.CTkFont(size=BREADCRUMB_FONT_SIZE, weight="normal")
    bold_font = ctk.CTkFont(size=BREADCRUMB_FONT_SIZE, weight="bold")
    sep_font = ctk.CTkFont(size=13, weight="bold")
    sep_color = get_color("text_muted", "#78909c")

    for i, item in enumerate(layout.items):
        if i > 0:
            ctk.CTkLabel(
                frame,
                text="›",
                width=SEP_LOGICAL_W,
                height=22,
                text_color=sep_color,
                font=sep_font,
            ).pack(side="left", padx=1)

        if item.kind == "ellipsis":
            hidden_names = " › ".join(parts[d] for d in layout.hidden_indices if 0 <= d < len(parts))
            btn = ctk.CTkButton(
                frame,
                text=item.display_text,
                height=22,
                width=item.logical_width,
                corner_radius=4,
                fg_color=get_color("btn_muted", "#37474f"),
                hover_color=get_color("btn_muted_hover", "#455a64"),
                text_color=get_color("text_primary", "#e6edf3"),
                font=bold_font,
            )
            btn.configure(
                command=lambda b=btn, p=tuple(parts), h=tuple(layout.hidden_indices): show_breadcrumb_overflow_menu(
                    app, b, p, h
                )
            )
            btn.pack(side="left", padx=1, pady=3)
            WidgetTooltip(
                btn,
                title=f"Gizlenen Klasörler ({len(layout.hidden_indices)})",
                description=f"{hidden_names}\nGitmek için tıklayın.",
            )
        else:
            is_last = item.is_last
            btn = ctk.CTkButton(
                frame,
                text=item.display_text,
                height=22,
                width=item.logical_width,
                corner_radius=4,
                fg_color="transparent" if not is_last else get_color("accent_blue"),
                hover_color=get_color("btn_muted") if not is_last else get_color("accent_blue_hover"),
                text_color=get_color("text_primary") if not is_last else "#ffffff",
                font=bold_font if is_last else normal_font,
                command=lambda d=item.index: app.navigate_to_breadcrumb_depth(d),
            )
            btn.pack(side="left", padx=1, pady=3)
            if item.is_truncated:
                desc = (
                    " › ".join(parts)
                    if is_last
                    else "Bu klasöre gitmek için tıklayın."
                )
                WidgetTooltip(btn, title=item.full_text, description=desc)
