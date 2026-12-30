"""Uygulama sürüm bilgisi, 6 farklı hazır tema paleti ve canlı tema geçiş motoru."""

from tkinter import ttk
from typing import Any, Dict, Optional
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style

__version__ = "2.2.0"
APP_NAME = "MTP Dosya Gezgini & Intelligent Backup"
APP_TITLE = f"{APP_NAME} v{__version__}"

THEME_ORDER = ("dark", "light", "solarized_light", "gruvbox", "forest", "rose_pine")

THEMES: Dict[str, Dict[str, str]] = {
    "dark": {
        "key": "dark",
        "label": "Koyu (Klasik)",
        "appearance_mode": "dark",
        "bg_primary": "#181b20",
        "bg_surface": "#232730",
        "bg_card": "#2b2b2b",
        "bg_code": "#161b22",
        "breadcrumb_bg": "#23272e",
        "menu_bg": "#40496D",
        "menu_fg": "#ffffff",
        "menu_active_bg": "#2B6EBB",
        "menu_active_fg": "#ffffff",
        "tree_bg": "#222222",
        "tree_fg": "#ffffff",
        "tree_heading_bg": "#2b2b2b",
        "tree_heading_fg": "#ffffff",
        "tree_selected_bg": "#1f538d",
        "tree_selected_fg": "#ffffff",
        "row_python_fg": "#6BFD47",
        "row_markdown_fg": "#67e8f9",
        "row_json_fg": "#fbbf24",
        "row_word_fg": "#c084fc",
        "accent_blue": "#1f538d",
        "accent_blue_hover": "#14375e",
        "accent_green": "#2e7d32",
        "accent_green_hover": "#1b5e20",
        "accent_danger": "#b71c1c",
        "accent_danger_hover": "#7f0000",
        "accent_warn": "#e65100",
        "accent_warn_hover": "#bf360c",
        "btn_muted": "#37474f",
        "btn_muted_hover": "#455a64",
        "btn_disabled": "#4a4d52",
        "text_primary": "#e6edf3",
        "text_muted": "#90a4ae",
        "text_accent": "#90caf9",
        "text_success": "#a5d6a7",
        "card_green_bg": "#1b3a24",
        "card_blue_bg": "#17385c",
    },
    "light": {
        "key": "light",
        "label": "Açık (Modern)",
        "appearance_mode": "light",
        "bg_primary": "#f3f6fa",
        "bg_surface": "#e7edf5",
        "bg_card": "#ffffff",
        "bg_code": "#f8fafc",
        "breadcrumb_bg": "#e2e8f0",
        "menu_bg": "#f1f5f9",
        "menu_fg": "#0f172a",
        "menu_active_bg": "#2563eb",
        "menu_active_fg": "#ffffff",
        "tree_bg": "#ffffff",
        "tree_fg": "#1e293b",
        "tree_heading_bg": "#e2e8f0",
        "tree_heading_fg": "#0f172a",
        "tree_selected_bg": "#2563eb",
        "tree_selected_fg": "#ffffff",
        "row_python_fg": "#15803d",
        "row_markdown_fg": "#0369a1",
        "row_json_fg": "#b45309",
        "row_word_fg": "#7e22ce",
        "accent_blue": "#2563eb",
        "accent_blue_hover": "#1d4ed8",
        "accent_green": "#15803d",
        "accent_green_hover": "#166534",
        "accent_danger": "#dc2626",
        "accent_danger_hover": "#b91c1c",
        "accent_warn": "#d97706",
        "accent_warn_hover": "#b45309",
        "btn_muted": "#cbd5e1",
        "btn_muted_hover": "#94a3b8",
        "btn_disabled": "#cbd5e1",
        "text_primary": "#0f172a",
        "text_muted": "#475569",
        "text_accent": "#1d4ed8",
        "text_success": "#15803d",
        "card_green_bg": "#dcfce7",
        "card_blue_bg": "#dbeafe",
    },
    "solarized_light": {
        "key": "solarized_light",
        "label": "Solarized Light (Sıcak Krem)",
        "appearance_mode": "light",
        "bg_primary": "#eee8d5",
        "bg_surface": "#f5efdc",
        "bg_card": "#fdf6e3",
        "bg_code": "#fdf6e3",
        "breadcrumb_bg": "#e4ddc8",
        "menu_bg": "#eee8d5",
        "menu_fg": "#073642",
        "menu_active_bg": "#2aa198",
        "menu_active_fg": "#fdf6e3",
        "tree_bg": "#fdf6e3",
        "tree_fg": "#073642",
        "tree_heading_bg": "#e4ddc8",
        "tree_heading_fg": "#b58900",
        "tree_selected_bg": "#2aa198",
        "tree_selected_fg": "#fdf6e3",
        "row_python_fg": "#5c7a00",
        "row_markdown_fg": "#1e6fa8",
        "row_json_fg": "#cb4b16",
        "row_word_fg": "#6c71c4",
        "accent_blue": "#2aa198",
        "accent_blue_hover": "#20817a",
        "accent_green": "#859900",
        "accent_green_hover": "#6b7b00",
        "accent_danger": "#dc322f",
        "accent_danger_hover": "#b52624",
        "accent_warn": "#cb4b16",
        "accent_warn_hover": "#a63d11",
        "btn_muted": "#d9d0b8",
        "btn_muted_hover": "#c8be9f",
        "btn_disabled": "#d9d0b8",
        "text_primary": "#073642",
        "text_muted": "#586e75",
        "text_accent": "#b58900",
        "text_success": "#5c7a00",
        "card_green_bg": "#e8eed2",
        "card_blue_bg": "#d8ece9",
    },
    "gruvbox": {
        "key": "gruvbox",
        "label": "Gruvbox (Toprak & Kehribar)",
        "appearance_mode": "dark",
        "bg_primary": "#1d2021",
        "bg_surface": "#282828",
        "bg_card": "#32302f",
        "bg_code": "#1d2021",
        "breadcrumb_bg": "#3c3836",
        "menu_bg": "#3c3836",
        "menu_fg": "#ebdbb2",
        "menu_active_bg": "#d79921",
        "menu_active_fg": "#1d2021",
        "tree_bg": "#282828",
        "tree_fg": "#ebdbb2",
        "tree_heading_bg": "#3c3836",
        "tree_heading_fg": "#fabd2f",
        "tree_selected_bg": "#b57614",
        "tree_selected_fg": "#fbf1c7",
        "row_python_fg": "#b8bb26",
        "row_markdown_fg": "#fe8019",
        "row_json_fg": "#d3869b",
        "row_word_fg": "#83a598",
        "accent_blue": "#d79921",
        "accent_blue_hover": "#b57614",
        "accent_green": "#98971a",
        "accent_green_hover": "#79740e",
        "accent_danger": "#cc241d",
        "accent_danger_hover": "#9d0006",
        "accent_warn": "#d65d0e",
        "accent_warn_hover": "#af3a03",
        "btn_muted": "#504945",
        "btn_muted_hover": "#665c54",
        "btn_disabled": "#504945",
        "text_primary": "#ebdbb2",
        "text_muted": "#bdae93",
        "text_accent": "#fabd2f",
        "text_success": "#b8bb26",
        "card_green_bg": "#32361a",
        "card_blue_bg": "#3c321e",
    },
    "forest": {
        "key": "forest",
        "label": "Everforest (Zümrüt Yeşil)",
        "appearance_mode": "dark",
        "bg_primary": "#19241f",
        "bg_surface": "#22312a",
        "bg_card": "#273931",
        "bg_code": "#16201b",
        "breadcrumb_bg": "#2d4238",
        "menu_bg": "#243a30",
        "menu_fg": "#e6f2ec",
        "menu_active_bg": "#2e8b57",
        "menu_active_fg": "#ffffff",
        "tree_bg": "#1d2b24",
        "tree_fg": "#e6f2ec",
        "tree_heading_bg": "#273d33",
        "tree_heading_fg": "#83c092",
        "tree_selected_bg": "#2e8b57",
        "tree_selected_fg": "#ffffff",
        "row_python_fg": "#a7c080",
        "row_markdown_fg": "#7fbbb3",
        "row_json_fg": "#dbbc7f",
        "row_word_fg": "#d699b6",
        "accent_blue": "#2e8b57",
        "accent_blue_hover": "#236b43",
        "accent_green": "#3a9d64",
        "accent_green_hover": "#2b7a4d",
        "accent_danger": "#c95353",
        "accent_danger_hover": "#a63d3d",
        "accent_warn": "#db9d47",
        "accent_warn_hover": "#b88032",
        "btn_muted": "#344e41",
        "btn_muted_hover": "#426353",
        "btn_disabled": "#344e41",
        "text_primary": "#e6f2ec",
        "text_muted": "#a7c4b5",
        "text_accent": "#83c092",
        "text_success": "#a7c080",
        "card_green_bg": "#1f3a2c",
        "card_blue_bg": "#1f3836",
    },
    "rose_pine": {
        "key": "rose_pine",
        "label": "Rosé Pine (Bordo & Gül)",
        "appearance_mode": "dark",
        "bg_primary": "#1f151d",
        "bg_surface": "#2b1d28",
        "bg_card": "#33222f",
        "bg_code": "#1a1118",
        "breadcrumb_bg": "#3c2737",
        "menu_bg": "#422439",
        "menu_fg": "#f7e8f0",
        "menu_active_bg": "#c94a6a",
        "menu_active_fg": "#ffffff",
        "tree_bg": "#241822",
        "tree_fg": "#f7e8f0",
        "tree_heading_bg": "#382233",
        "tree_heading_fg": "#f4a4b8",
        "tree_selected_bg": "#b83b5e",
        "tree_selected_fg": "#ffffff",
        "row_python_fg": "#f6c177",
        "row_markdown_fg": "#ebbcba",
        "row_json_fg": "#9ccfd8",
        "row_word_fg": "#c4a7e7",
        "accent_blue": "#c94a6a",
        "accent_blue_hover": "#a33652",
        "accent_green": "#4e9a78",
        "accent_green_hover": "#3a785c",
        "accent_danger": "#e04868",
        "accent_danger_hover": "#b5334e",
        "accent_warn": "#e69f5c",
        "accent_warn_hover": "#c28044",
        "btn_muted": "#4a3044",
        "btn_muted_hover": "#5e3d57",
        "btn_disabled": "#4a3044",
        "text_primary": "#f7e8f0",
        "text_muted": "#cda9be",
        "text_accent": "#f4a4b8",
        "text_success": "#f6c177",
        "card_green_bg": "#32242c",
        "card_blue_bg": "#3e2236",
    },
}

DARK_THEME = THEMES["dark"]
LIGHT_THEME = THEMES["light"]

_ACTIVE_THEME_KEY = "dark"


def normalize_theme_key(theme_key: Optional[str]) -> str:
    """Verilen tema anahtarını geçerli 6 temadan birine (varsayılan 'dark') normalize eder."""
    key = str(theme_key or "dark").strip().lower()
    return key if key in THEMES else "dark"


def get_active_theme_key() -> str:
    """Aktif olarak seçili tema anahtarını döndürür."""
    return _ACTIVE_THEME_KEY


def get_theme(theme_key: Optional[str] = None) -> Dict[str, str]:
    """İstenen veya aktif tema palet sözlüğünü döndürür."""
    key = normalize_theme_key(theme_key) if theme_key is not None else _ACTIVE_THEME_KEY
    return THEMES[key]


def set_active_theme(theme_key: str) -> Dict[str, str]:
    """Aktif tema anahtarını günceller ve CustomTkinter görünüm modunu (dark/light) ayarlar."""
    global _ACTIVE_THEME_KEY
    key = normalize_theme_key(theme_key)
    _ACTIVE_THEME_KEY = key
    theme = THEMES[key]
    try:
        ctk.set_appearance_mode(theme["appearance_mode"])
    except Exception:
        pass
    return theme


def get_color(key: str, default: str = "#1f538d", theme_key: Optional[str] = None) -> str:
    """Aktif veya belirtilen tema paletinden renk değerini döndürür."""
    return get_theme(theme_key).get(key, default)


def apply_theme_to_app(app: Any, theme_key: str) -> Dict[str, str]:
    """Seçilen temayı ana penceredeki CTk, ttk.Treeview, Menu ve kapsayıcı bileşenlere canlı olarak uygular."""
    theme = set_active_theme(theme_key)

    try:
        if hasattr(app, "configure"):
            app.configure(fg_color=theme["bg_primary"])
    except Exception:
        pass

    for frame_attr, color_key in (
        ("main_frame", "bg_primary"),
        ("tree_frame", "bg_surface"),
        ("file_list_frame", "bg_surface"),
        ("action_bar", "bg_surface"),
        ("device_card", "bg_surface"),
        ("profile_card", "bg_surface"),
        ("breadcrumb_frame", "breadcrumb_bg"),
        ("bookmarks_bar", "bg_surface"),
        ("tabs_bar", "bg_surface"),
        ("preview_pane", "bg_surface"),
    ):
        widget = getattr(app, frame_attr, None)
        if widget is not None:
            try:
                widget.configure(fg_color=theme[color_key])
            except Exception:
                pass

    status_lbl = getattr(app, "status_label", None)
    if status_lbl is not None:
        try:
            status_lbl.configure(text_color=theme["text_muted"])
        except Exception:
            pass

    try:
        style = ttk.Style()
        style.configure(
            "Treeview",
            background=theme["tree_bg"],
            foreground=theme["tree_fg"],
            fieldbackground=theme["tree_bg"],
        )
        style.map(
            "Treeview",
            background=[("selected", theme["tree_selected_bg"])],
            foreground=[("selected", theme["tree_selected_fg"])],
        )
        apply_treeview_heading_style(
            style, "Treeview.Heading",
            font=("Segoe UI", 11, "bold"),
            background=theme["tree_heading_bg"],
            foreground=theme["tree_heading_fg"],
            hover_bg=theme["btn_muted_hover"],
            pressed_bg=theme["accent_blue"],
        )
    except Exception:
        pass

    for container_attr in ("tree_container", "file_container"):
        cont = getattr(app, container_attr, None)
        if cont is not None:
            try:
                cont.configure(bg=theme["bg_card"])
            except Exception:
                pass

    if hasattr(app, "file_list") and app.file_list is not None:
        try:
            from ib_ui.explorer.ib_file_type_colors import configure_tree_file_type_tags
            configure_tree_file_type_tags(app.file_list)
        except Exception:
            pass

    if hasattr(app, "refresh_dynamic_menus"):
        try:
            app.refresh_dynamic_menus()
        except Exception:
            pass
    else:
        for menu_attr in ("genel_menu", "view_menu", "theme_menu", "tools_menu", "editor_menu", "help_menu", "context_menu", "file_ops_menu"):
            menu_obj = getattr(app, menu_attr, None)
            if menu_obj is not None:
                try:
                    menu_obj.configure(
                        background=theme["menu_bg"],
                        foreground=theme["menu_fg"],
                        activebackground=theme["menu_active_bg"],
                        activeforeground=theme["menu_active_fg"],
                    )
                except Exception:
                    pass

    if hasattr(app, "selected_count_label") and app.selected_count_label is not None:
        try:
            app.selected_count_label.configure(text_color=theme["text_accent"])
        except Exception:
            pass
    if hasattr(app, "refresh_content_path_label"):
        try:
            app._last_breadcrumb_sig = None
            app.refresh_content_path_label()
        except Exception:
            pass

    bookmarks_bar = getattr(app, "bookmarks_bar", None)
    if bookmarks_bar is not None and hasattr(bookmarks_bar, "apply_theme"):
        try:
            bookmarks_bar.apply_theme(theme["key"])
        except Exception:
            pass

    return theme
