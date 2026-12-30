"""Aktif kullanım modu, ortak menü görünümü, WCAG kontrast, WeakRef bildirim, ShortcutGuard ve ToolbarBinder yöneticisi."""

from dataclasses import dataclass
import json
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union
import weakref

from ib_core.ib_menu_catalog import MenuCatalog, fold_turkish_search, get_menu_catalog
from ib_core.ib_menu_guards import BLOCKED_SHORTCUT_NOTICE, ShortcutGuard, ToolbarBinder

MODE_ADVANCED = "advanced"
MODE_SIMPLE = "simple"
PRESET_MODE_PREFIX = "preset:"
CUSTOM_MODE_PREFIX = "custom:"

ADVANCED_MODE_LABEL = "Gelişmiş Kullanım"
SIMPLE_MODE_LABEL = "Sade Kullanım"
SIMPLE_MODE_NOTICE = "Bu seçenek henüz geliştirme aşamasındadır"

RESERVED_MODE_NAMES = frozenset({
    fold_turkish_search(ADVANCED_MODE_LABEL),
    fold_turkish_search(SIMPLE_MODE_LABEL),
    MODE_ADVANCED,
    MODE_SIMPLE,
})

DEFAULT_MENU_FONT_FAMILY = "Segoe UI"
DEFAULT_MENU_FONT_SIZE = 13
MIN_MENU_FONT_SIZE = 9
MAX_MENU_FONT_SIZE = 20

DEFAULT_MENU_BG = "#40496D"
DEFAULT_MENU_FG = "#ffffff"
DEFAULT_MENU_ACTIVE_BG = "#2B6EBB"
DEFAULT_MENU_ACTIVE_FG = "#ffffff"

PRESET_MENU_PALETTES: Tuple[Dict[str, str], ...] = (
    {"key": "indigo", "label": "Klasik Lacivert", "bg_color": "#40496D", "fg_color": "#ffffff", "active_bg_color": "#2B6EBB", "active_fg_color": "#ffffff"},
    {"key": "slate", "label": "Koyu Arduvaz", "bg_color": "#232730", "fg_color": "#e6edf3", "active_bg_color": "#1f538d", "active_fg_color": "#ffffff"},
    {"key": "graphite", "label": "Grafit", "bg_color": "#333333", "fg_color": "#f5f5f5", "active_bg_color": "#1F6AA5", "active_fg_color": "#ffffff"},
    {"key": "light", "label": "Açık Beyaz", "bg_color": "#f1f5f9", "fg_color": "#0f172a", "active_bg_color": "#2563eb", "active_fg_color": "#ffffff"},
    {"key": "cream", "label": "Sıcak Krem", "bg_color": "#eee8d5", "fg_color": "#073642", "active_bg_color": "#2aa198", "active_fg_color": "#fdf6e3"},
    {"key": "gruvbox", "label": "Gruvbox Kehribar", "bg_color": "#3c3836", "fg_color": "#ebdbb2", "active_bg_color": "#d79921", "active_fg_color": "#1d2021"},
    {"key": "forest", "label": "Everforest Yeşil", "bg_color": "#243a30", "fg_color": "#e6f2ec", "active_bg_color": "#2e8b57", "active_fg_color": "#ffffff"},
    {"key": "rose", "label": "Rosé Pine Bordo", "bg_color": "#422439", "fg_color": "#f7e8f0", "active_bg_color": "#c94a6a", "active_fg_color": "#ffffff"},
)

SETTING_ACTIVE_MENU_MODE = "active_menu_mode"
SETTING_USE_THEME_COLORS = "menu_use_theme_colors"
SETTING_MENU_FONT_SIZE = "menu_font_size"
SETTING_MENU_BG_COLOR = "menu_bg_color"
SETTING_MENU_FG_COLOR = "menu_fg_color"
SETTING_MENU_ACTIVE_BG = "menu_active_bg_color"
SETTING_MENU_ACTIVE_FG = "menu_active_fg_color"

_HEX_COLOR_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def normalize_hex_color(color: Any, fallback: str = DEFAULT_MENU_BG) -> str:
    """Renk değerini küçük harfli '#rrggbb' biçimine getirir; geçersizse fallback değerini döndürür."""
    raw = str(color or "").strip()
    match = _HEX_COLOR_RE.match(raw)
    if not match:
        return fallback
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return f"#{digits.lower()}"


def hex_to_rgb(color: str) -> Tuple[int, int, int]:
    """Hex renk kodunu (R, G, B) tam sayı demetine dönüştürür."""
    norm = normalize_hex_color(color)
    return int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    """(R, G, B) tam sayı değerlerini 0..255 aralığına sabitleyip '#rrggbb' olarak döndürür."""
    cr = max(0, min(255, int(round(r))))
    cg = max(0, min(255, int(round(g))))
    cb = max(0, min(255, int(round(b))))
    return f"#{cr:02x}{cg:02x}{cb:02x}"


def _linearize_channel(val: int) -> float:
    """sRGB renk kanalını (0..255) WCAG bağıl parlaklık hesabı için doğrusallaştırır."""
    c = val / 255.0
    if c <= 0.03928:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(color: str) -> float:
    """Bir hex rengin WCAG 2.1 bağıl parlaklık değerini (0.0 – 1.0) hesaplar."""
    r, g, b = hex_to_rgb(color)
    return (
        0.2126 * _linearize_channel(r)
        + 0.7152 * _linearize_channel(g)
        + 0.0722 * _linearize_channel(b)
    )


def compute_contrast_ratio(bg_color: str, fg_color: str) -> float:
    """İki hex renk arasındaki WCAG 2.1 kontrast oranını (1.0 – 21.0) hesaplar."""
    lum1 = relative_luminance(bg_color)
    lum2 = relative_luminance(fg_color)
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def is_contrast_accessible(bg_color: str, fg_color: str, min_ratio: float = 4.5) -> bool:
    """İki rengin kontrast oranının verilen WCAG eşiğine (varsayılan 4.5:1) ulaşıp ulaşmadığını döndürür."""
    return compute_contrast_ratio(bg_color, fg_color) >= float(min_ratio)


def derive_hover_colors(bg_color: str, fg_color: str = DEFAULT_MENU_FG) -> Tuple[str, str]:
    """Seçilen arka plan renginden okunabilir hover arka plan (activebackground) ve yazı rengini türetir."""
    r, g, b = hex_to_rgb(bg_color)
    lum = relative_luminance(bg_color)
    if lum < 0.35:
        hover_bg = rgb_to_hex(r + (255 - r) * 0.24, g + (255 - g) * 0.24, b + (255 - b) * 0.28)
    else:
        hover_bg = rgb_to_hex(r * 0.80, g * 0.80, b * 0.84)
    cand_fg = normalize_hex_color(fg_color, DEFAULT_MENU_FG)
    if is_contrast_accessible(hover_bg, cand_fg, min_ratio=3.5):
        hover_fg = cand_fg
    else:
        dark_ratio = compute_contrast_ratio(hover_bg, "#0f172a")
        light_ratio = compute_contrast_ratio(hover_bg, "#ffffff")
        hover_fg = "#ffffff" if light_ratio >= dark_ratio else "#0f172a"
    return hover_bg, hover_fg


def clamp_menu_font_size(value: Any, default: int = DEFAULT_MENU_FONT_SIZE) -> int:
    """Menü font boyutunu geçerli tam sayı aralığına (9–20 pt) sabitler."""
    try:
        size = int(round(float(value)))
    except (TypeError, ValueError):
        size = default
    return max(MIN_MENU_FONT_SIZE, min(MAX_MENU_FONT_SIZE, size))


@dataclass
class MenuAppearance:
    """Tüm ekranların açılır menü ve sağ tık menülerinde kullanılan ortak görünüm ayarları."""

    use_theme_colors: bool = True
    font_size: int = DEFAULT_MENU_FONT_SIZE
    font_family: str = DEFAULT_MENU_FONT_FAMILY
    bg_color: str = DEFAULT_MENU_BG
    fg_color: str = DEFAULT_MENU_FG
    active_bg_color: str = ""
    active_fg_color: str = ""

    def __post_init__(self) -> None:
        """Görünüm alanlarını güvenli aralığa ve geçerli hex biçimine normalize eder."""
        self.use_theme_colors = bool(self.use_theme_colors)
        self.font_size = clamp_menu_font_size(self.font_size)
        self.font_family = str(self.font_family or DEFAULT_MENU_FONT_FAMILY).strip() or DEFAULT_MENU_FONT_FAMILY
        self.bg_color = normalize_hex_color(self.bg_color, DEFAULT_MENU_BG)
        self.fg_color = normalize_hex_color(self.fg_color, DEFAULT_MENU_FG)
        self.active_bg_color = normalize_hex_color(self.active_bg_color, "") if str(self.active_bg_color or "").strip() else ""
        self.active_fg_color = normalize_hex_color(self.active_fg_color, "") if str(self.active_fg_color or "").strip() else ""

    def to_dict(self) -> Dict[str, Any]:
        """Görünüm ayarlarını JSON ve veritabanı için sözlüğe dönüştürür."""
        hover_bg, hover_fg = derive_hover_colors(self.bg_color, self.fg_color)
        return {
            "use_theme_colors": bool(self.use_theme_colors),
            "font_size": int(self.font_size),
            "font_family": self.font_family,
            "bg_color": self.bg_color,
            "fg_color": self.fg_color,
            "active_bg_color": self.active_bg_color or hover_bg,
            "active_fg_color": self.active_fg_color or hover_fg,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "MenuAppearance":
        """Sözlük verisinden güvenli ve normalize edilmiş MenuAppearance nesnesi üretir."""
        src = data if isinstance(data, dict) else {}
        return cls(
            use_theme_colors=bool(src.get("use_theme_colors", True)),
            font_size=clamp_menu_font_size(src.get("font_size", DEFAULT_MENU_FONT_SIZE)),
            font_family=str(src.get("font_family") or DEFAULT_MENU_FONT_FAMILY),
            bg_color=normalize_hex_color(src.get("bg_color"), DEFAULT_MENU_BG),
            fg_color=normalize_hex_color(src.get("fg_color"), DEFAULT_MENU_FG),
            active_bg_color=str(src.get("active_bg_color") or ""),
            active_fg_color=str(src.get("active_fg_color") or ""),
        )


class MenuManager:
    """Aktif kullanım modunu, ortak menü görünümünü ve açık pencere bildirimlerini yöneten merkezi sınıf."""

    def __init__(
        self,
        catalog: Optional[MenuCatalog] = None,
        db: Optional[Any] = None,
        presets_dirs: Optional[Sequence[str]] = None,
    ) -> None:
        """MenuManager örneğini verilen katalog, veritabanı ve isteğe bağlı paket dizinleriyle başlatır."""
        self.catalog: MenuCatalog = catalog if catalog is not None else get_menu_catalog()
        self.db = db
        self._presets_dirs: Optional[Tuple[str, ...]] = tuple(presets_dirs) if presets_dirs is not None else None
        self._preset_registry: Optional[Any] = None
        self.active_mode_key: str = MODE_ADVANCED
        self.custom_mode_name: str = ""
        self.disabled_item_ids: Set[str] = set()
        self.appearance: MenuAppearance = MenuAppearance()
        self.toolbar_binder: ToolbarBinder = ToolbarBinder()
        self.shortcut_guard: ShortcutGuard = ShortcutGuard(self)
        self._windows: "weakref.WeakSet[Any]" = weakref.WeakSet()
        self._refresh_callbacks: "weakref.WeakKeyDictionary[Any, Callable[[], Any]]" = weakref.WeakKeyDictionary()

    def get_preset_registry(self, reload: bool = False) -> Any:
        """Yerleşik ön ayar paketleri (ib_presets/) kayıt yöneticisini döndürür; reload=True ise yeniden tarar."""
        from ib_core.ib_menu_presets import MenuPresetRegistry

        if self._preset_registry is None:
            self._preset_registry = MenuPresetRegistry(catalog=self.catalog, search_dirs=self._presets_dirs)
        elif reload:
            self._preset_registry.reload(catalog=self.catalog)
        return self._preset_registry

    def is_simple_mode(self) -> bool:
        """Aktif kullanım modunun yerleşik Sade Kullanım olup olmadığını döndürür."""
        return self.active_mode_key == MODE_SIMPLE

    def is_preset_mode(self) -> bool:
        """Aktif kullanım modunun ib_presets/ kaynaklı bir ek paket olup olmadığını döndürür."""
        return self.active_mode_key.startswith(PRESET_MODE_PREFIX)

    def get_active_mode_display_name(self) -> str:
        """Aktif kullanım modunun kullanıcıya gösterilecek tam adını döndürür."""
        if self.active_mode_key == MODE_ADVANCED:
            return ADVANCED_MODE_LABEL
        if self.active_mode_key == MODE_SIMPLE:
            return SIMPLE_MODE_LABEL
        if self.is_preset_mode() or self.is_custom_mode():
            return self.custom_mode_name
        return ADVANCED_MODE_LABEL

    def has_simple_preset(self) -> bool:
        """Geçerli bir yerleşik Sade Kullanım paketinin yüklü olup olmadığını döndürür."""
        return bool(self.get_preset_registry().has_simple_preset())

    def list_other_presets(self) -> List[Any]:
        """Açılış ve Ayarlar ekranlarında gösterilecek ek yerleşik kullanım paketlerini döndürür."""
        return list(self.get_preset_registry().list_other_presets())

    def resolve_mode_definition(self, mode_key: str) -> Tuple[Optional[Set[str]], str, bool]:
        """Verilen mod anahtarı için (disabled_item_ids, görünen_ad, geçerli_mi) üçlüsünü çözümler."""
        raw_key = str(mode_key or MODE_ADVANCED).strip()
        if raw_key == MODE_ADVANCED:
            return set(), ADVANCED_MODE_LABEL, True
        if raw_key == MODE_SIMPLE:
            preset = self.get_preset_registry().get_simple_preset()
            if preset is None:
                return None, SIMPLE_MODE_LABEL, False
            return set(preset.resolve_disabled_ids(self.catalog)), SIMPLE_MODE_LABEL, True
        if raw_key.startswith(PRESET_MODE_PREFIX):
            preset = self.get_preset_registry().get_preset_by_mode_key(raw_key)
            if preset is None:
                return None, "", False
            return set(preset.resolve_disabled_ids(self.catalog)), preset.mode_name, True
        if raw_key.startswith(CUSTOM_MODE_PREFIX):
            m_name = raw_key[len(CUSTOM_MODE_PREFIX):].strip()
            if self.db is not None and hasattr(self.db, "get_menu_mode"):
                rec = self.db.get_menu_mode(m_name)
                if isinstance(rec, dict):
                    raw_disabled = rec.get("disabled_item_ids")
                    if raw_disabled is None and rec.get("disabled_ids_json"):
                        try:
                            raw_disabled = json.loads(rec["disabled_ids_json"])
                        except (TypeError, ValueError):
                            raw_disabled = ()
                    return {str(i) for i in (raw_disabled or ()) if str(i)}, str(rec.get("mode_name") or m_name), True
            return None, m_name, False
        return set(), ADVANCED_MODE_LABEL, True

    @staticmethod
    def is_reserved_mode_name(name: str) -> bool:
        """Verilen mod adının sistem tarafından ayrılmış (Gelişmiş/Sade Kullanım) olup olmadığını döndürür."""
        return fold_turkish_search(name) in RESERVED_MODE_NAMES

    def is_advanced_mode(self) -> bool:
        """Aktif kullanım modunun Gelişmiş Kullanım olup olmadığını döndürür."""
        return self.active_mode_key == MODE_ADVANCED

    def is_custom_mode(self) -> bool:
        """Aktif kullanım modunun kullanıcı tanımlı özel bir mod olup olmadığını döndürür."""
        return self.active_mode_key.startswith(CUSTOM_MODE_PREFIX)

    def get_custom_mode_name(self) -> str:
        """Aktif özel kullanım modunun temiz adını, değilse boş dize döndürür."""
        return self.custom_mode_name if self.is_custom_mode() else ""

    def set_active_mode(
        self,
        mode_key: str,
        *,
        disabled_item_ids: Optional[Iterable[str]] = None,
        mode_name: Optional[str] = None,
        persist: bool = False,
        notify: bool = True,
    ) -> bool:
        """Aktif kullanım modunu değiştirir; geçersiz veya yüklü olmayan paket seçilirse False döndürür."""
        raw_key = str(mode_key or MODE_ADVANCED).strip()
        locked_ids = self.catalog.get_locked_item_ids()
        applied_preset = None

        if raw_key == MODE_SIMPLE:
            preset = self.get_preset_registry().get_simple_preset()
            if disabled_item_ids is None and preset is None:
                return False
            effective_ids = (
                disabled_item_ids
                if disabled_item_ids is not None
                else preset.resolve_disabled_ids(self.catalog)
            )
            self.active_mode_key = MODE_SIMPLE
            self.custom_mode_name = SIMPLE_MODE_LABEL
            self.disabled_item_ids = {
                str(i) for i in (effective_ids or ()) if str(i) and str(i) not in locked_ids
            }
            applied_preset = preset
        elif raw_key.startswith(PRESET_MODE_PREFIX):
            preset = self.get_preset_registry().get_preset_by_mode_key(raw_key)
            if disabled_item_ids is None and preset is None:
                return False
            effective_ids = (
                disabled_item_ids
                if disabled_item_ids is not None
                else preset.resolve_disabled_ids(self.catalog)
            )
            clean_name = str(
                mode_name
                if mode_name is not None
                else (preset.mode_name if preset is not None else raw_key[len(PRESET_MODE_PREFIX):])
            ).strip()
            self.active_mode_key = preset.mode_key if preset is not None else raw_key
            self.custom_mode_name = clean_name
            self.disabled_item_ids = {
                str(i) for i in (effective_ids or ()) if str(i) and str(i) not in locked_ids
            }
            applied_preset = preset
        elif raw_key.startswith(CUSTOM_MODE_PREFIX):
            clean_name = str(mode_name if mode_name is not None else raw_key[len(CUSTOM_MODE_PREFIX):]).strip()
            if not clean_name or self.is_reserved_mode_name(clean_name):
                return False
            self.active_mode_key = f"{CUSTOM_MODE_PREFIX}{clean_name}"
            self.custom_mode_name = clean_name
            self.disabled_item_ids = {
                str(i) for i in (disabled_item_ids or ()) if str(i) and str(i) not in locked_ids
            }
        else:
            self.active_mode_key = MODE_ADVANCED
            self.custom_mode_name = ""
            self.disabled_item_ids = set()

        if applied_preset is not None and applied_preset.apply_appearance:
            self.appearance = MenuAppearance.from_dict(applied_preset.appearance.to_dict())
            if persist:
                self.save_appearance_to_db()

        if persist and self.db is not None and hasattr(self.db, "set_setting"):
            self.db.set_setting(SETTING_ACTIVE_MENU_MODE, self.active_mode_key)
        if notify:
            self.notify_all_windows()
        return True

    def reset_to_advanced(self, *, persist: bool = True, notify: bool = True) -> None:
        """Aktif kullanım modunu güvenli biçimde Gelişmiş Kullanım moduna sıfırlar."""
        self.set_active_mode(MODE_ADVANCED, disabled_item_ids=(), persist=persist, notify=notify)

    def is_enabled(self, item_id: str) -> bool:
        """Belirtilen menü öğesinin aktif kullanım modunda erişilebilir olup olmadığını döndürür."""
        if not item_id:
            return True
        spec = self.catalog.get_item(item_id)
        if spec is not None and spec.locked:
            return True
        if self.is_advanced_mode():
            return True
        if item_id in self.disabled_item_ids:
            return False
        if spec is not None and spec.linked_item_id:
            linked_spec = self.catalog.get_item(spec.linked_item_id)
            if linked_spec is not None and linked_spec.locked:
                return True
            if spec.linked_item_id in self.disabled_item_ids:
                return False
        return True

    def get_mode_stats(self, include_context: bool = False) -> Tuple[int, int]:
        """Katalogdaki seçilebilir öğeler için (açık_öğe_sayısı, toplam_öğe_sayısı) döndürür."""
        all_ids = self.catalog.get_all_selectable_ids(include_context=include_context)
        total = len(all_ids)
        enabled = sum(1 for item_id in all_ids if self.is_enabled(item_id))
        return enabled, total

    def set_appearance(
        self,
        appearance: Union[MenuAppearance, Dict[str, Any]],
        *,
        persist: bool = False,
        notify: bool = True,
    ) -> MenuAppearance:
        """Ortak menü görünümünü günceller; isteğe bağlı veritabanına kaydeder ve açık pencerelere uygular."""
        self.appearance = (
            appearance if isinstance(appearance, MenuAppearance) else MenuAppearance.from_dict(appearance)
        )
        if persist:
            self.save_appearance_to_db()
        if notify:
            self.notify_all_windows()
        return self.appearance

    def get_menu_style(self, theme_dict: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Tkinter Menu bileşenlerine doğrudan verilebilecek ortak font ve renk sözlüğünü döndürür."""
        app = self.appearance
        if app.use_theme_colors:
            theme = theme_dict if isinstance(theme_dict, dict) else {}
            bg = normalize_hex_color(theme.get("menu_bg"), DEFAULT_MENU_BG)
            fg = normalize_hex_color(theme.get("menu_fg"), DEFAULT_MENU_FG)
            active_bg = normalize_hex_color(theme.get("menu_active_bg"), "")
            active_fg = normalize_hex_color(theme.get("menu_active_fg"), "")
            if not active_bg or not active_fg:
                derived_bg, derived_fg = derive_hover_colors(bg, fg)
                active_bg = active_bg or derived_bg
                active_fg = active_fg or derived_fg
        else:
            bg = app.bg_color
            fg = app.fg_color
            derived_bg, derived_fg = derive_hover_colors(bg, fg)
            active_bg = app.active_bg_color or derived_bg
            active_fg = app.active_fg_color or derived_fg
        return {
            "tearoff": 0,
            "background": bg,
            "foreground": fg,
            "activebackground": active_bg,
            "activeforeground": active_fg,
            "font": (app.font_family, app.font_size),
        }

    def get_appearance_contrast(self, theme_dict: Optional[Dict[str, str]] = None) -> Tuple[float, bool]:
        """Aktif menü stilinin WCAG kontrast oranını ve 4.5:1 erişilebilirlik durumunu döndürür."""
        style = self.get_menu_style(theme_dict=theme_dict)
        ratio = compute_contrast_ratio(style["background"], style["foreground"])
        return ratio, ratio >= 4.5

    def save_appearance_to_db(self, db: Optional[Any] = None) -> None:
        """Ortak menü görünümü ayarlarını veritabanındaki app_settings tablosuna kaydeder."""
        target_db = db if db is not None else self.db
        if target_db is None or not hasattr(target_db, "set_setting"):
            return
        data = self.appearance.to_dict()
        target_db.set_setting(SETTING_USE_THEME_COLORS, "1" if data["use_theme_colors"] else "0")
        target_db.set_setting(SETTING_MENU_FONT_SIZE, str(data["font_size"]))
        target_db.set_setting(SETTING_MENU_BG_COLOR, data["bg_color"])
        target_db.set_setting(SETTING_MENU_FG_COLOR, data["fg_color"])
        target_db.set_setting(SETTING_MENU_ACTIVE_BG, data["active_bg_color"])
        target_db.set_setting(SETTING_MENU_ACTIVE_FG, data["active_fg_color"])

    def load_from_db(self, db: Optional[Any] = None) -> bool:
        """Veritabanından kullanım modu ve menü görünümünü yükler; ilk açılışta (kayıt yoksa) False döndürür."""
        target_db = db if db is not None else self.db
        if target_db is None or not hasattr(target_db, "get_setting"):
            return False
        self.db = target_db

        use_theme_raw = target_db.get_setting(SETTING_USE_THEME_COLORS, "1")
        self.appearance = MenuAppearance(
            use_theme_colors=str(use_theme_raw) != "0",
            font_size=clamp_menu_font_size(target_db.get_setting(SETTING_MENU_FONT_SIZE, DEFAULT_MENU_FONT_SIZE)),
            bg_color=target_db.get_setting(SETTING_MENU_BG_COLOR, DEFAULT_MENU_BG) or DEFAULT_MENU_BG,
            fg_color=target_db.get_setting(SETTING_MENU_FG_COLOR, DEFAULT_MENU_FG) or DEFAULT_MENU_FG,
            active_bg_color=target_db.get_setting(SETTING_MENU_ACTIVE_BG, "") or "",
            active_fg_color=target_db.get_setting(SETTING_MENU_ACTIVE_FG, "") or "",
        )

        saved_mode = str(target_db.get_setting(SETTING_ACTIVE_MENU_MODE, "") or "").strip()
        self.get_preset_registry(reload=True)
        if not saved_mode:
            self.set_active_mode(MODE_ADVANCED, disabled_item_ids=(), persist=False, notify=False)
            return False

        if saved_mode == MODE_SIMPLE or saved_mode.startswith(PRESET_MODE_PREFIX):
            if self.set_active_mode(saved_mode, persist=False, notify=False):
                return True
            self.set_active_mode(MODE_ADVANCED, disabled_item_ids=(), persist=False, notify=False)
            return True

        if saved_mode.startswith(CUSTOM_MODE_PREFIX):
            mode_name = saved_mode[len(CUSTOM_MODE_PREFIX):].strip()
            disabled_ids: Iterable[str] = ()
            if hasattr(target_db, "get_menu_mode"):
                rec = target_db.get_menu_mode(mode_name)
                if isinstance(rec, dict):
                    raw_disabled = rec.get("disabled_item_ids")
                    if raw_disabled is None and rec.get("disabled_ids_json"):
                        try:
                            raw_disabled = json.loads(rec["disabled_ids_json"])
                        except (TypeError, ValueError):
                            raw_disabled = ()
                    disabled_ids = raw_disabled or ()
                    self.set_active_mode(saved_mode, disabled_item_ids=disabled_ids, mode_name=mode_name, persist=False, notify=False)
                    return True
            self.set_active_mode(MODE_ADVANCED, disabled_item_ids=(), persist=False, notify=False)
            return True

        self.set_active_mode(MODE_ADVANCED, disabled_item_ids=(), persist=False, notify=False)
        return True

    def register_window(self, window: Any, refresh_callback: Optional[Callable[[], Any]] = None) -> None:
        """Açık bir pencereyi canlı mod/görünüm bildirimleri için zayıf referansla kaydeder."""
        if window is None:
            return
        self._windows.add(window)
        if callable(refresh_callback):
            self._refresh_callbacks[window] = refresh_callback

    def unregister_window(self, window: Any) -> None:
        """Pencereyi canlı bildirim ve araç çubuğu kayıtlarından kaldırır."""
        if window is None:
            return
        self._windows.discard(window)
        self._refresh_callbacks.pop(window, None)
        self.toolbar_binder.unregister_window(window)

    def notify_all_windows(self) -> int:
        """Kayıtlı ve hâlâ açık olan tüm pencerelerde menü, görünüm ve toolbar yenilemesi tetikler."""
        updated = 0
        for win in list(self._windows):
            if hasattr(win, "winfo_exists"):
                try:
                    if not win.winfo_exists():
                        self.unregister_window(win)
                        continue
                except Exception:
                    self.unregister_window(win)
                    continue
            self.toolbar_binder.apply_to_window(win, self.is_enabled)
            cb = self._refresh_callbacks.get(win)
            if callable(cb):
                cb()
                updated += 1
            elif hasattr(win, "refresh_dynamic_menus"):
                win.refresh_dynamic_menus()
                updated += 1
        return updated

    def bind_guarded(
        self,
        window: Any,
        sequence: Union[str, Sequence[str]],
        item_id: str,
        callback: Callable[..., Any],
        *,
        widget: Any = None,
        add: str = "",
        blocked_message: str = BLOCKED_SHORTCUT_NOTICE,
    ) -> Callable[..., Any]:
        """ShortcutGuard üzerinden korunan kısayol bağlar."""
        return self.shortcut_guard.bind_guarded(
            window,
            sequence,
            item_id,
            callback,
            widget=widget,
            add=add,
            blocked_message=blocked_message,
        )

    def register_toolbar_widget(
        self,
        window: Any,
        item_id: str,
        widget: Any,
        *,
        group_widget: Any = None,
        separator_widget: Any = None,
    ) -> None:
        """ToolbarBinder üzerinden araç çubuğu düğmesini menü öğesiyle ilişkilendirir."""
        self.toolbar_binder.register_widget(
            window,
            item_id,
            widget,
            group_widget=group_widget,
            separator_widget=separator_widget,
        )


_DEFAULT_MANAGER: Optional[MenuManager] = None


def get_menu_manager(catalog: Optional[MenuCatalog] = None, db: Optional[Any] = None) -> MenuManager:
    """Uygulama genelindeki varsayılan MenuManager singleton örneğini döndürür."""
    global _DEFAULT_MANAGER
    if _DEFAULT_MANAGER is None:
        _DEFAULT_MANAGER = MenuManager(catalog=catalog, db=db)
    elif db is not None and _DEFAULT_MANAGER.db is None:
        _DEFAULT_MANAGER.db = db
    return _DEFAULT_MANAGER


def reset_default_menu_manager() -> None:
    """Varsayılan MenuManager singleton örneğini sıfırlar (özellikle izole testler için)."""
    global _DEFAULT_MANAGER
    _DEFAULT_MANAGER = None
