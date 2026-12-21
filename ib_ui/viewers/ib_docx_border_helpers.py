"""Word okuyucu, ön izleme paneli ve karşılaştırma penceresi için ortak yatay ve dikey tablo kenarlığı yöneticisi."""

import ctypes
import os
import tkinter as tk
import tkinter.font as tkfont
from typing import Dict, List, Optional, Set, Tuple

from ib_ui.explorer.ib_window_utils import safe_after

PAPER_BORDER_FG = "#cbd5e1"
TABLE_BORDER_THICKNESS_PX = 1       # Yatay tablo ve paragraf çerçeve çizgisi kalınlığı (piksel)
TABLE_SIDE_BORDER_THICKNESS_PX = 2  # Sol/sağ dikey tablo kenarlığı kalınlığı (piksel)
PARAGRAPH_EXTRA_SPACING_PX = 0      # Normal paragraflara eklenecek ek alt boşluk (piksel); 0 = Word belgesindeki gerçek değer

_FR_PRIVATE = 0x10
_FONT_STYLE_SUFFIXES = (
    " regular", " bold", " italic", " oblique", " light", " semibold", " semi bold",
    " medium", " black", " heavy", " thin", " narrow", " condensed", " display", " mt",
)

_FALLBACK_SAFE_FONTS = (
    "Calibri", "Segoe UI", "Arial", "Times New Roman", "Georgia",
    "Cambria", "Consolas", "Courier New", "Tahoma", "Verdana",
)

_FONT_FALLBACK_ALIASES = {
    "aptos": ("Aptos", "Calibri", "Segoe UI"),
    "aptos display": ("Aptos Display", "Calibri Light", "Segoe UI"),
    "calibri light": ("Calibri Light", "Calibri", "Segoe UI"),
    "helvetica": ("Helvetica", "Arial", "Segoe UI"),
    "helvetica neue": ("Helvetica Neue", "Arial", "Segoe UI"),
    "times": ("Times", "Times New Roman", "Georgia"),
    "courier": ("Courier", "Courier New", "Consolas"),
    "menlo": ("Menlo", "Consolas", "Courier New"),
    "monaco": ("Monaco", "Consolas", "Courier New"),
    "inter": ("Inter", "Segoe UI", "Arial"),
    "roboto": ("Roboto", "Segoe UI", "Arial"),
}

_INSTALLED_FONTS_CACHE: Optional[Dict[str, str]] = None
_CLOUD_FONT_DIRS_CACHE: Optional[Dict[str, str]] = None
_LOADED_CLOUD_FONTS: Set[str] = set()


def _get_installed_font_map(widget=None) -> Dict[str, str]:
    """Sistemde kurulu yazı tipi ailelerini küçük harf -> gerçek ad sözlüğü olarak önbellekli döndürür."""
    global _INSTALLED_FONTS_CACHE
    if _INSTALLED_FONTS_CACHE is not None:
        return _INSTALLED_FONTS_CACHE
    try:
        fams = tkfont.families(root=widget) if widget is not None else tkfont.families()
        mapped = {str(f).strip().lower(): str(f).strip() for f in (fams or ()) if str(f).strip()}
        if mapped:
            _INSTALLED_FONTS_CACHE = mapped
            return mapped
    except (tk.TclError, RuntimeError):
        pass
    return {f.lower(): f for f in _FALLBACK_SAFE_FONTS}


def _get_office_cloud_font_dirs() -> Dict[str, str]:
    """Windows üzerinde Office CloudFonts önbellek klasöründeki font ailelerini döndürür."""
    global _CLOUD_FONT_DIRS_CACHE
    if os.name != "nt":
        return {}
    if _CLOUD_FONT_DIRS_CACHE is not None:
        return _CLOUD_FONT_DIRS_CACHE
    result: Dict[str, str] = {}
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "FontCache", "4", "CloudFonts")
    if base and os.path.isdir(base):
        try:
            with os.scandir(base) as it:
                for entry in it:
                    name = str(entry.name or "").strip()
                    if name and entry.is_dir():
                        result[name.lower()] = entry.path
        except OSError:
            pass
    _CLOUD_FONT_DIRS_CACHE = result
    return result


def _add_private_font_file(font_path: str) -> int:
    """Bir font dosyasını yalnızca mevcut uygulama sürecine özel (diske dokunmadan) GDI ile yükler."""
    if os.name != "nt" or not font_path:
        return 0
    try:
        gdi32 = ctypes.windll.gdi32
        gdi32.AddFontResourceExW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        gdi32.AddFontResourceExW.restype = ctypes.c_int
        return int(gdi32.AddFontResourceExW(font_path, _FR_PRIVATE, 0) or 0)
    except (AttributeError, OSError, ValueError):
        return 0


def _try_load_office_cloud_font(family_lower: str, widget=None) -> Optional[str]:
    """İstenen font Office CloudFonts içinde varsa sürece yükleyip Tkinter ailesini döndürür."""
    global _INSTALLED_FONTS_CACHE
    if os.name != "nt" or not family_lower:
        return None
    dir_path = _get_office_cloud_font_dirs().get(family_lower)
    if not dir_path:
        return None
    before_keys = set(_get_installed_font_map(widget=widget).keys())
    if family_lower not in _LOADED_CLOUD_FONTS:
        _LOADED_CLOUD_FONTS.add(family_lower)
        added = 0
        try:
            with os.scandir(dir_path) as it:
                for entry in it:
                    if entry.is_file() and entry.name.lower().endswith((".ttf", ".otf")):
                        added += _add_private_font_file(entry.path)
        except OSError:
            pass
        if added > 0:
            _INSTALLED_FONTS_CACHE = None
    installed = _get_installed_font_map(widget=widget)
    if family_lower in installed:
        return installed[family_lower]
    norm_target = family_lower.replace(" ", "").replace("-", "")
    for key in set(installed.keys()) - before_keys:
        if key.replace(" ", "").replace("-", "") == norm_target:
            return installed[key]
    return None


def inspect_docx_font_resolution(raw_family: str, widget=None) -> Tuple[str, str]:
    """Belgeden gelen yazı tipini çözümleyip (eşlenen_font_adı, eşleşme_kaynağı) demeti döndürür."""
    fam = str(raw_family or "").strip()
    if not fam:
        return "Segoe UI", "Varsayılan"
    low = fam.lower()
    installed = _get_installed_font_map(widget=widget)
    if low in installed:
        return installed[low], "Sistem Fontu"
    cloud_exact = _try_load_office_cloud_font(low, widget=widget)
    if cloud_exact:
        return cloud_exact, "Office CloudFont"
    installed = _get_installed_font_map(widget=widget)
    for suf in _FONT_STYLE_SUFFIXES:
        if low.endswith(suf):
            base = low[:-len(suf)].strip()
            if base:
                if base in installed:
                    return installed[base], "Sistem Fontu"
                cloud_base = _try_load_office_cloud_font(base, widget=widget)
                if cloud_base:
                    return cloud_base, "Office CloudFont"
    for alias in _FONT_FALLBACK_ALIASES.get(low, ()):
        a_low = alias.lower()
        if a_low in installed:
            return installed[a_low], "Yedek (Fallback)"
        cloud_alias = _try_load_office_cloud_font(a_low, widget=widget)
        if cloud_alias:
            return cloud_alias, "Office CloudFont"
    if any(tok in low for tok in ("mono", "code", "console", "courier")):
        return installed.get("consolas", "Consolas"), "Yedek (Fallback)"
    if any(tok in low for tok in ("serif", "garamond", "palatino", "times", "cambria", "georgia")):
        return installed.get("georgia", "Georgia"), "Yedek (Fallback)"
    return installed.get("segoe ui", "Segoe UI"), "Yedek (Fallback)"


def resolve_docx_font_family(raw_family: str, widget=None) -> str:
    """Belgeden gelen yazı tipini sistem fontları, Office CloudFonts veya uyumlu yedeklerle eşleştirir."""
    return inspect_docx_font_resolution(raw_family, widget=widget)[0]


def _read_widget_px_opt(widget, name: str) -> int:
    """Tkinter bileşeninden piksel tabanlı bir yapılandırma seçeneğini güvenli biçimde okur."""
    try:
        raw = widget.cget(name)
        if isinstance(raw, (tuple, list)):
            raw = raw[0] if raw else 0
        return int(str(raw or 0))
    except (tk.TclError, TypeError, ValueError):
        return 0


class DocxBorderManager:
    """tk.Text üzerinde ince piksel kalınlıklı yatay çizgileri ve kaydırmaya duyarlı sol/sağ dikey kenarlıkları yönetir."""

    def __init__(self, owner, text_widget, fallback_width: int = 600):
        """Kenarlık yöneticisini sahip pencere, hedef Text bileşeni ve varsayılan genişlikle başlatır."""
        self.owner = owner
        self.tb = getattr(text_widget, "_textbox", text_widget)
        self._fallback_width = max(120, int(fallback_width))
        self._rule_frames: List[Tuple[tk.Frame, int, int]] = []
        self._side_borders: List[Tuple[tk.Frame, str, str, str, int]] = []
        self._floating_overlays: List[Tuple[tk.Widget, str, str, int, int, int, int]] = []
        self._marks: List[str] = []
        self._tag_cache: Dict[str, str] = {}
        self._width_sync_callbacks: List = []
        self._last_base_w = 0
        self._sync_after_id = None
        self._bound_configure = False
        self._scroll_hooked = False
        self._mark_seq = 0
        self.ensure_hooks()

    def ensure_hooks(self) -> None:
        """Pencere yeniden boyutlandırma ve dikey kaydırma olaylarına bir defalık kanca kurar."""
        if not self._bound_configure:
            try:
                self.tb.bind("<Configure>", self.sync_all, add="+")
                self.tb.bind("<Destroy>", lambda _e: self.cancel(), add="+")
                self._bound_configure = True
            except tk.TclError:
                pass
        if not self._scroll_hooked:
            try:
                orig_cmd = str(self.tb.cget("yscrollcommand") or "").strip()

                def _wrapped_yscroll(first, last, _orig=orig_cmd):
                    if _orig:
                        try:
                            parts = self.tb.tk.splitlist(_orig)
                            if parts:
                                self.tb.tk.call(*parts, first, last)
                        except tk.TclError:
                            pass
                    self.sync_side_borders()
                    self.sync_floating_overlays()

                self.tb.configure(yscrollcommand=_wrapped_yscroll)
                self._scroll_hooked = True
            except tk.TclError:
                pass

    def cancel(self) -> None:
        """Bekleyen zamanlanmış kenarlık eşitleme çağrısını iptal eder."""
        if self._sync_after_id is not None and self.owner is not None:
            try:
                self.owner.after_cancel(self._sync_after_id)
            except (tk.TclError, RuntimeError):
                pass
            self._sync_after_id = None

    def clear(self) -> None:
        """Tüm yatay/dikey kenarlık çerçevelerini, işaretleri ve etiket önbelleğini temizler."""
        self.cancel()
        for frame, _lm, _rm in self._rule_frames:
            try:
                if frame.winfo_exists():
                    frame.destroy()
            except tk.TclError:
                pass
        for frame, _side, _sm, _em, _wp in self._side_borders:
            try:
                if frame.winfo_exists():
                    frame.destroy()
            except tk.TclError:
                pass
        for widget, _mk, _al, _wp, _hp, _ph, _pv in self._floating_overlays:
            try:
                if widget.winfo_exists():
                    widget.destroy()
            except tk.TclError:
                pass
        if self._marks:
            try:
                if self.tb.winfo_exists():
                    for mk in self._marks:
                        try:
                            self.tb.mark_unset(mk)
                        except tk.TclError:
                            pass
            except tk.TclError:
                pass
        self._rule_frames = []
        self._side_borders = []
        self._floating_overlays = []
        self._marks = []
        self._tag_cache = {}
        self._last_base_w = 0

    def register_width_sync_callback(self, cb) -> None:
        """Genişlik eşitlemesi sırasında çağrılacak harici geri bildirim fonksiyonunu kaydeder."""
        if cb is not None and cb not in self._width_sync_callbacks:
            self._width_sync_callbacks.append(cb)

    def calc_rule_width(self, lmargin: int = 0, rmargin: int = 0) -> int:
        """Metin bileşeninin iç genişliğine ve kenar boşluklarına göre yatay çizgi genişliğini (px) hesaplar."""
        try:
            w = int(self.tb.winfo_width() or 0)
        except tk.TclError:
            w = 0
        if w > 1:
            inset_x = (
                _read_widget_px_opt(self.tb, "padx")
                + _read_widget_px_opt(self.tb, "borderwidth")
                + _read_widget_px_opt(self.tb, "highlightthickness")
            )
            base_w = max(80, w - 2 * inset_x + 2)
        else:
            base_w = self._fallback_width
        return max(40, base_w - max(0, int(lmargin)) - max(0, int(rmargin)))

    def insert_rule_line(
        self,
        color_hex: str,
        lmargin: int = 0,
        rmargin: int = 0,
        sp1: int = 2,
        sp3: int = 4,
        thickness_px: Optional[int] = None,
        align: str = "center",
    ) -> tk.Frame:
        """Tam genişlikte net piksel kalınlıklı yatay renkli çizgi ekler ve oluşturulan çerçeveyi döndürür."""
        clr = color_hex or PAPER_BORDER_FG
        key = f"{lmargin}:{rmargin}:{sp1}:{sp3}"
        if key not in self._tag_cache:
            t_name = f"rb_{len(self._tag_cache)}"
            self.tb.tag_configure(
                t_name,
                font=("Courier New", -1),
                lmargin1=lmargin,
                lmargin2=lmargin,
                rmargin=rmargin,
                spacing1=sp1,
                spacing3=sp3,
            )
            self._tag_cache[key] = t_name
        t_name = self._tag_cache[key]
        h_px = max(1, int(TABLE_BORDER_THICKNESS_PX if thickness_px is None else thickness_px))
        w_px = self.calc_rule_width(lmargin, rmargin)
        rule_frame = tk.Frame(self.tb, height=h_px, width=w_px, bg=clr, bd=0, highlightthickness=0)
        rule_frame.pack_propagate(False)
        line_start = self.tb.index("end-1c")
        self.tb.window_create("end", window=rule_frame, align=align)
        self.tb.insert("end", "\n")
        self.tb.tag_add(t_name, line_start, "end-1c")
        self._rule_frames.append((rule_frame, lmargin, rmargin))
        return rule_frame

    def begin_side_border_span(self) -> str:
        """Sol veya sağ dikey kenarlık için metin başlangıç işaretini yerleştirip adını döndürür."""
        self._mark_seq += 1
        mark_name = f"ib_sb_s_{self._mark_seq}"
        self.tb.mark_set(mark_name, "end-1c")
        self.tb.mark_gravity(mark_name, "left")
        self._marks.append(mark_name)
        return mark_name

    def end_side_border_span(
        self,
        start_mark: str,
        left_hex: str = "",
        right_hex: str = "",
        thickness_px: Optional[int] = None,
        left_px: Optional[int] = None,
        right_px: Optional[int] = None,
    ) -> None:
        """Başlangıç işareti ile mevcut son satır arasına sol ve/veya sağ dikey kenarlık çizgisi ekler."""
        if not start_mark or (not left_hex and not right_hex):
            return
        self._mark_seq += 1
        end_mark = f"ib_sb_e_{self._mark_seq}"
        self.tb.mark_set(end_mark, "end-2c")
        self.tb.mark_gravity(end_mark, "left")
        self._marks.append(end_mark)
        default_w = TABLE_SIDE_BORDER_THICKNESS_PX if thickness_px is None else thickness_px
        l_w = max(1, int(default_w if left_px is None else left_px))
        r_w = max(1, int(default_w if right_px is None else right_px))
        for side, clr, w_px in (("left", left_hex, l_w), ("right", right_hex, r_w)):
            if not clr:
                continue
            frame = tk.Frame(self.tb, width=w_px, height=1, bg=clr, bd=0, highlightthickness=0)
            self._side_borders.append((frame, side, start_mark, end_mark, w_px))

    def sync_rule_widths(self) -> None:
        """Mevcut yatay çizgi çerçevelerinin genişliğini metin alanı genişliğine göre günceller."""
        try:
            if not self.tb.winfo_exists():
                return
        except tk.TclError:
            return
        base_w = self.calc_rule_width(0, 0)
        if base_w <= 0 or (base_w == self._last_base_w and self._last_base_w > 0):
            return
        self._last_base_w = base_w
        alive: List[Tuple[tk.Frame, int, int]] = []
        for frame, lm, rm in self._rule_frames:
            try:
                if frame.winfo_exists():
                    frame.configure(width=max(40, base_w - max(0, lm) - max(0, rm)))
                    alive.append((frame, lm, rm))
            except tk.TclError:
                pass
        self._rule_frames = alive
        for cb in list(self._width_sync_callbacks):
            try:
                cb(base_w)
            except Exception:
                pass

    def sync_side_borders(self) -> None:
        """Dikey sol/sağ kenarlık çerçevelerini görünür satır konumlarına göre yeniden konumlandırır."""
        if not self._side_borders:
            return
        try:
            if not self.tb.winfo_exists():
                return
            tb_w = int(self.tb.winfo_width() or 0)
            tb_h = int(self.tb.winfo_height() or 0)
        except tk.TclError:
            return
        if tb_w <= 1 or tb_h <= 1:
            return

        bd_hl = _read_widget_px_opt(self.tb, "borderwidth") + _read_widget_px_opt(self.tb, "highlightthickness")
        inset_x = _read_widget_px_opt(self.tb, "padx") + bd_hl
        inset_y = _read_widget_px_opt(self.tb, "pady") + bd_hl
        inner_w = max(40, tb_w - 2 * inset_x)
        inner_h = max(1, tb_h - 2 * inset_y)

        alive: List[Tuple[tk.Frame, str, str, str, int]] = []
        for frame, side, start_mark, end_mark, w_px in self._side_borders:
            try:
                if not frame.winfo_exists():
                    continue
                d1 = self.tb.dlineinfo(start_mark)
                d2 = self.tb.dlineinfo(end_mark)
                if d1 is None and d2 is None:
                    above = self.tb.compare(start_mark, "<", "@0,0")
                    below = self.tb.compare(end_mark, ">", f"@0,{tb_h}")
                    if above and below:
                        top_y, bot_y = 0, inner_h
                    else:
                        frame.place_forget()
                        alive.append((frame, side, start_mark, end_mark, w_px))
                        continue
                else:
                    top_y = 0 if d1 is None else max(0, d1[1] - inset_y)
                    bot_y = inner_h if d2 is None else min(inner_h, (d2[1] + d2[3]) - inset_y)
                if bot_y <= top_y:
                    frame.place_forget()
                else:
                    x_pos = 0 if side == "left" else max(0, inner_w - w_px)
                    frame.place(x=x_pos, y=top_y, width=w_px, height=max(1, bot_y - top_y))
                alive.append((frame, side, start_mark, end_mark, w_px))
            except tk.TclError:
                pass
        self._side_borders = alive

    def add_floating_overlay(
        self,
        widget: tk.Widget,
        anchor_mark: str,
        align: str,
        w_px: int,
        h_px: int,
        pos_h_px: int = 0,
        pos_v_px: int = 0,
    ) -> None:
        """Çapa metin işaretine göre kaydırmayla senkronize yüzen görsel katmanı kaydeder."""
        if widget is None or not anchor_mark:
            return
        self._floating_overlays.append((widget, anchor_mark, align, max(1, int(w_px)), max(1, int(h_px)), int(pos_h_px), int(pos_v_px)))
        if anchor_mark not in self._marks:
            self._marks.append(anchor_mark)

    def sync_floating_overlays(self) -> None:
        """Yüzen görsel katmanlarını çapa paragraflarının görünür konumuna göre yerleştirir."""
        if not self._floating_overlays:
            return
        try:
            if not self.tb.winfo_exists():
                return
            tb_w = int(self.tb.winfo_width() or 0)
            tb_h = int(self.tb.winfo_height() or 0)
        except tk.TclError:
            return
        if tb_w <= 1 or tb_h <= 1:
            return
        bd_hl = _read_widget_px_opt(self.tb, "borderwidth") + _read_widget_px_opt(self.tb, "highlightthickness")
        inset_x = _read_widget_px_opt(self.tb, "padx") + bd_hl
        inset_y = _read_widget_px_opt(self.tb, "pady") + bd_hl
        inner_w = max(40, tb_w - 2 * inset_x)
        inner_h = max(1, tb_h - 2 * inset_y)

        alive: List[Tuple[tk.Widget, str, str, int, int, int, int]] = []
        for widget, anchor_mark, align, w_px, h_px, pos_h_px, pos_v_px in self._floating_overlays:
            try:
                if not widget.winfo_exists():
                    continue
                d1 = self.tb.dlineinfo(anchor_mark)
                if d1 is None:
                    widget.place_forget()
                    alive.append((widget, anchor_mark, align, w_px, h_px, pos_h_px, pos_v_px))
                    continue
                y_pos = d1[1] - inset_y + pos_v_px
                if align == "right":
                    x_pos = max(0, inner_w - w_px)
                elif align == "center":
                    x_pos = max(0, (inner_w - w_px) // 2)
                elif pos_h_px > 0:
                    x_pos = min(max(0, inner_w - w_px), pos_h_px)
                else:
                    x_pos = 0
                if y_pos + h_px <= 0 or y_pos >= inner_h:
                    widget.place_forget()
                else:
                    widget.place(x=x_pos, y=y_pos, width=w_px, height=h_px)
                alive.append((widget, anchor_mark, align, w_px, h_px, pos_h_px, pos_v_px))
            except tk.TclError:
                pass
        self._floating_overlays = alive

    def sync_all(self, _event=None) -> None:
        """Yatay çizgi genişliklerini, dikey kenarlıkları ve yüzen görselleri birlikte günceller."""
        self.sync_rule_widths()
        self.sync_side_borders()
        self.sync_floating_overlays()

    def schedule_sync(self, delay_ms: int = 20) -> None:
        """İlk yerleşim sonrası kenarlık boyut ve konumlarını güvenli biçimde zamanlar."""
        self.cancel()
        self._sync_after_id = safe_after(self.owner, delay_ms, self.sync_all)


def get_or_create_border_manager(owner, text_widget, fallback_width: int = 600) -> DocxBorderManager:
    """Aynı tk.Text bileşenine ikinci kez olay kancası takmadan paylaşımlı DocxBorderManager döndürür."""
    tb = getattr(text_widget, "_textbox", text_widget)
    existing = getattr(tb, "_ib_border_manager", None)
    if existing is not None:
        existing.owner = owner
        existing._fallback_width = max(120, int(fallback_width))
        existing.ensure_hooks()
        return existing
    mgr = DocxBorderManager(owner, tb, fallback_width=fallback_width)
    try:
        setattr(tb, "_ib_border_manager", mgr)
    except Exception:
        pass
    return mgr


def apply_grid_cell_borders(
    cell_frame: tk.Frame,
    cell,
    tbl,
    local_r: int,
    col_start: int,
    eff_bg: str,
    zoom_scale: float,
    theme_key: str,
    pal: dict,
    prev_row_bottom_hex: str = "",
    prev_col_right_hex: str = "",
) -> tk.Frame:
    """Görsel tablo hücresinin 4 kenarına kendi renk ve piksel kalınlığında kenarlık şeritleri yerleştirir."""
    from ib_ui.viewers.ib_docx_theme_mixin import adapt_docx_fg_for_theme

    has_exp = bool(getattr(cell, "has_explicit_borders", False) or getattr(tbl, "has_explicit_borders", False))
    fallback_clr = "" if has_exp else pal.get("tbl_border", PAPER_BORDER_FG)

    def _side_spec(hex_attr: str, px_attr: str) -> Tuple[str, int]:
        raw_clr = str(getattr(cell, hex_attr, "") or "").strip()
        if not raw_clr:
            raw_clr = fallback_clr
        if not raw_clr:
            return "", 0
        eff_clr = adapt_docx_fg_for_theme(raw_clr, theme_key, bg_hex=pal.get("paper_bg", "#ffffff")) or raw_clr
        raw_px = int(getattr(cell, px_attr, 0) or 0)
        eff_px = max(1, min(10, int(round((raw_px if raw_px > 0 else 1) * float(zoom_scale or 1.0)))))
        return eff_clr, eff_px

    top_clr, top_px = _side_spec("border_top_hex", "border_top_px")
    bot_clr, bot_px = _side_spec("border_bottom_hex", "border_bottom_px")
    left_clr, left_px = _side_spec("border_left_hex", "border_left_px")
    right_clr, right_px = _side_spec("border_right_hex", "border_right_px")

    if local_r > 0 and top_clr and prev_row_bottom_hex == str(getattr(cell, "border_top_hex", "") or ""):
        top_px = 0
    if col_start > 0 and left_clr and prev_col_right_hex == str(getattr(cell, "border_left_hex", "") or ""):
        left_px = 0

    for side, clr, px in (
        ("top", top_clr, top_px),
        ("bottom", bot_clr, bot_px),
        ("left", left_clr, left_px),
        ("right", right_clr, right_px),
    ):
        if px > 0 and clr:
            fill_axis = "x" if side in ("top", "bottom") else "y"
            kw = {"height": px} if side in ("top", "bottom") else {"width": px}
            strip = tk.Frame(cell_frame, bg=clr, bd=0, highlightthickness=0, **kw)
            strip.pack(side=side, fill=fill_axis)

    content_frame = tk.Frame(cell_frame, bg=eff_bg, bd=0, highlightthickness=0)
    content_frame.pack(fill="both", expand=True)
    return content_frame


def detect_uniform_grid_border(
    tbl,
    row_indices: List[int],
    zoom_scale: float,
    theme_key: str,
    pal: dict,
) -> Optional[Tuple[str, int, bool, bool, bool, bool]]:
    """Tablo dilimindeki tüm kenarlıklar tek renk/kalınlıktaysa (renk, px, üst, alt, sol, sağ) döndürür; değilse None verir."""
    from ib_ui.viewers.ib_docx_theme_mixin import adapt_docx_fg_for_theme

    rows = getattr(tbl, "rows", ()) or ()
    if not row_indices or not rows:
        return None
    tbl_has_exp = bool(getattr(tbl, "has_explicit_borders", False))
    paper_bg = pal.get("paper_bg", "#ffffff")
    fallback_clr = pal.get("tbl_border", PAPER_BORDER_FG)

    def _side_spec(cell, hex_attr: str, px_attr: str) -> Tuple[str, int]:
        has_exp = bool(getattr(cell, "has_explicit_borders", False) or tbl_has_exp)
        raw_clr = str(getattr(cell, hex_attr, "") or "").strip()
        if not raw_clr:
            raw_clr = "" if has_exp else fallback_clr
        if not raw_clr:
            return "", 0
        eff_clr = adapt_docx_fg_for_theme(raw_clr, theme_key, bg_hex=paper_bg) or raw_clr
        raw_px = int(getattr(cell, px_attr, 0) or 0)
        eff_px = max(1, min(10, int(round((raw_px if raw_px > 0 else 1) * float(zoom_scale or 1.0)))))
        return eff_clr, eff_px

    specs = set()
    edge_flags = []
    last_local = len(row_indices) - 1
    for local_r, r_idx in enumerate(row_indices):
        row_cells = rows[r_idx]
        last_c = len(row_cells) - 1
        for c_idx, cell in enumerate(row_cells):
            st = _side_spec(cell, "border_top_hex", "border_top_px")
            sb = _side_spec(cell, "border_bottom_hex", "border_bottom_px")
            sl = _side_spec(cell, "border_left_hex", "border_left_px")
            sr = _side_spec(cell, "border_right_hex", "border_right_px")
            for sp in (st, sb, sl, sr):
                if sp[1] > 0 and sp[0]:
                    specs.add(sp)
            if len(specs) > 1:
                return None
            edge_flags.append((local_r, c_idx, last_c, bool(st[1]), bool(sb[1]), bool(sl[1]), bool(sr[1])))

    if not specs:
        return paper_bg, 0, False, False, False, False

    u_clr, u_px = next(iter(specs))
    top_vals = {ft for lr, _ci, _lc, ft, _fb, _fl, _fr in edge_flags if lr == 0}
    bot_vals = {fb for lr, _ci, _lc, _ft, fb, _fl, _fr in edge_flags if lr == last_local}
    left_vals = {fl for _lr, ci, _lc, _ft, _fb, fl, _fr in edge_flags if ci == 0}
    right_vals = {fr for _lr, ci, lc, _ft, _fb, _fl, fr in edge_flags if ci == lc}
    if len(top_vals) != 1 or len(bot_vals) != 1 or len(left_vals) != 1 or len(right_vals) != 1:
        return None
    for lr, ci, lc, ft, fb, fl, fr in edge_flags:
        if lr > 0 and not ft:
            return None
        if lr < last_local and not fb:
            return None
        if ci > 0 and not fl:
            return None
        if ci < lc and not fr:
            return None
    return u_clr, u_px, next(iter(top_vals)), next(iter(bot_vals)), next(iter(left_vals)), next(iter(right_vals))
