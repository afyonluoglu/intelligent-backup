"""Genişleyebilir sekmeli Ayarlar penceresi ve canlı önizlemeli Arayüz sekmesi."""

import tkinter as tk
from tkinter import colorchooser, messagebox
from typing import Any, Dict, List, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_menu_manager import (
    ADVANCED_MODE_LABEL,
    CUSTOM_MODE_PREFIX,
    DEFAULT_MENU_BG,
    DEFAULT_MENU_FG,
    MAX_MENU_FONT_SIZE,
    MIN_MENU_FONT_SIZE,
    MODE_ADVANCED,
    MODE_SIMPLE,
    PRESET_MENU_PALETTES,
    SIMPLE_MODE_LABEL,
    SIMPLE_MODE_NOTICE,
    MenuAppearance,
    MenuManager,
    compute_contrast_ratio,
    derive_hover_colors,
    get_menu_manager,
    normalize_hex_color,
)
from ib_ui.dialogs.ib_settings_defaults_tab import (
    DEFAULT_UDF_MIN_LEFT_MARGIN_CM,
    SETTING_UDF_MIN_LEFT_MARGIN_CM,
    build_defaults_tab,
    format_cm_value,
    load_udf_min_left_margin_cm,
    parse_udf_min_left_margin_cm,
    save_udf_min_left_margin_cm,
)
from ib_ui.dialogs.ib_settings_file_types_tab import (
    apply_file_type_colors_from_dialog,
    build_file_types_tab,
    build_usage_tab,
    init_file_type_colors_state,
    restore_file_type_colors_from_dialog,
)
from ib_ui.explorer.ib_table_style import (
    apply_table_font_from_dialog, build_table_font_row, init_table_font_state, restore_table_font_from_dialog,
)
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import attach_tooltip, configure_modal_dialog, release_modal_grab

_SIMPLE_COMBO_LABEL = f"{SIMPLE_MODE_LABEL} (Yakında)"
_PRESET_LABEL_PREFIX = "📦 "
_CUSTOM_LABEL_PREFIX = "★ "
SETTING_DOUBLE_CLICK_OWN_VIEWER = "double_click_open_own_viewer"


class SettingsDialog(ctk.CTkToplevel):
    """Genişleyebilir sekmeli Ayarlar penceresi; ilk aktif sekme 'Arayüz'dür."""

    def __init__(self, parent: Any, db: Any = None, menu_manager: Optional[MenuManager] = None) -> None:
        """Ayarlar penceresini başlangıç durumu anlık görüntüsü (snapshot) ile açar."""
        super().__init__(parent)
        self.parent_app = parent
        self.db = db if db is not None else getattr(parent, "db", None)
        self.menu_manager: MenuManager = menu_manager if menu_manager is not None else get_menu_manager(db=self.db)
        if self.db is not None and self.menu_manager.db is None:
            self.menu_manager.db = self.db

        # İptal basıldığında geri dönülebilmesi için başlangıç durumunu sakla
        self._initial_appearance = MenuAppearance.from_dict(self.menu_manager.appearance.to_dict())
        self._initial_mode_key = self.menu_manager.active_mode_key
        self._initial_mode_name = self.menu_manager.custom_mode_name
        self._initial_disabled_ids = set(self.menu_manager.disabled_item_ids)
        self._initial_double_click_own_viewer = self._load_double_click_own_viewer_setting()
        self._initial_udf_min_left_margin_cm = load_udf_min_left_margin_cm(self.db, self.parent_app)
        init_table_font_state(self)
        init_file_type_colors_state(self)

        self._working_appearance = MenuAppearance.from_dict(self.menu_manager.appearance.to_dict())
        self._working_mode_key = self.menu_manager.active_mode_key
        self._working_mode_name = self.menu_manager.custom_mode_name
        self._working_disabled_ids = set(self.menu_manager.disabled_item_ids)
        self._working_double_click_own_viewer = self._initial_double_click_own_viewer
        self._working_udf_min_left_margin_cm = self._initial_udf_min_left_margin_cm
        self._mode_label_map: Dict[str, Tuple[str, str]] = {}
        self._last_valid_mode_label = ADVANCED_MODE_LABEL
        self._applied_live = False

        self.title("⚙️ Ayarlar")
        configure_modal_dialog(
            self,
            parent=parent,
            width=860,
            height=610,
            min_width=760,
            min_height=540,
            modal=True,
        )
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda _e: self._on_cancel())

        self._build_ui()
        self._reload_mode_combo(select_key=self._working_mode_key)
        self._sync_appearance_controls()
        self._update_preview_card()

    def _load_double_click_own_viewer_setting(self) -> bool:
        """Çift tıklamanın yerleşik göstericiyi açma tercihini veritabanından veya ana pencereden okur."""
        if self.db is not None and hasattr(self.db, "get_setting"):
            raw = str(self.db.get_setting(SETTING_DOUBLE_CLICK_OWN_VIEWER, "") or "").strip()
            if raw != "":
                return raw == "1"
        return bool(getattr(self.parent_app, "double_click_own_viewer_enabled", False))

    def _build_ui(self) -> None:
        """CTkTabview sekme iskeletini, Arayüz/Kullanım sekmelerini ve alt Uygula/Tamam/İptal çubuğunu oluşturur."""
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=14, pady=(10, 6))
        self.interface_tab = self.tabview.add("Arayüz")
        self.file_types_tab = self.tabview.add("Dosya Türleri")
        self.usage_tab = self.tabview.add("Kullanım")
        self.defaults_tab = self.tabview.add("Ön Değerler")
        self.tabview.set("Arayüz")

        self._build_usage_mode_section(self.interface_tab)
        self._build_appearance_section(self.interface_tab)
        build_file_types_tab(self, self.file_types_tab)
        build_usage_tab(self, self.usage_tab)
        build_defaults_tab(self, self.defaults_tab)

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(4, 14))

        self.cancel_btn = ctk.CTkButton(
            btn_bar,
            text="İptal",
            width=100,
            height=34,
            fg_color="#455a64",
            hover_color="#546e7a",
            command=self._on_cancel,
        )
        self.cancel_btn.pack(side="right", padx=(8, 0))

        self.apply_btn = ctk.CTkButton(
            btn_bar,
            text="Uygula",
            width=100,
            height=34,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self._on_apply,
        )
        self.apply_btn.pack(side="right", padx=(8, 0))

        self.ok_btn = ctk.CTkButton(
            btn_bar,
            text="Tamam",
            width=110,
            height=34,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_ok,
        )
        self.ok_btn.pack(side="right")

    def _build_usage_mode_section(self, parent: Any) -> None:
        """Arayüz sekmesinin üst kısmındaki Kullanım Modu seçici ve özet alanını oluşturur."""
        card = ctk.CTkFrame(parent, corner_radius=8)
        card.pack(fill="x", padx=8, pady=(8, 10))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            row,
            text="Kullanım Modu:",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left", padx=(0, 10))

        self.usage_mode_var = tk.StringVar(value=ADVANCED_MODE_LABEL)
        self.usage_mode_combo = ctk.CTkComboBox(
            row,
            variable=self.usage_mode_var,
            values=[ADVANCED_MODE_LABEL, _SIMPLE_COMBO_LABEL],
            width=280,
            state="readonly",
            command=self._on_usage_mode_selected,
        )
        self.usage_mode_combo.pack(side="left", padx=(0, 10))

        self.manage_modes_btn = ctk.CTkButton(
            row,
            text="Kullanım İşlemleri",
            width=165,
            height=32,
            command=self._open_usage_mode_editor,
        )
        self.manage_modes_btn.pack(side="left")

        self.mode_summary_lbl = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#90caf9",
            anchor="w",
        )
        self.mode_summary_lbl.pack(fill="x", padx=14, pady=(2, 10))

    def _build_appearance_section(self, parent: Any) -> None:
        """Ortak menü yazı boyutu, renk kaynakları, hazır paletler ve canlı önizleme kartını oluşturur."""
        card = ctk.CTkFrame(parent, corner_radius=8)
        card.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        header_row = ctk.CTkFrame(card, fg_color="transparent")
        header_row.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            header_row,
            text="Ortak Menü Görünümü (Açılır & Sağ Tık Menüleri)",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).pack(side="left")

        dwm_lbl = ctk.CTkLabel(
            header_row,
            text="ℹ️ Windows üst şerit notu",
            font=ctk.CTkFont(size=11),
            text_color="#90a4ae",
            cursor="question_arrow",
        )
        dwm_lbl.pack(side="right")
        attach_tooltip(
            dwm_lbl,
            "Windows Üst Menü Şeridi (DWM)",
            description=(
                "Windows'ta pencerenin en üstündeki başlık şeridi işletim sistemi teması tarafından çizilir.\n"
                "Bu bölümdeki yazı boyutu ve renk ayarları tüm açılır alt menülerde ve tüm sağ tık "
                "bağlam menülerinde %100 geçerlidir."
            ),
        )

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=14, pady=(4, 12))

        # Sol taraf: Kontroller
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))

        # Font boyutu
        font_row = ctk.CTkFrame(left, fg_color="transparent")
        font_row.pack(fill="x", pady=(4, 8))
        ctk.CTkLabel(font_row, text="Menü Font Boyutu:", width=140, anchor="w").pack(side="left")
        ctk.CTkButton(font_row, text="−", width=30, height=28, command=lambda: self._step_font_size(-1)).pack(side="left", padx=(0, 6))
        self.font_slider = ctk.CTkSlider(
            font_row,
            from_=MIN_MENU_FONT_SIZE,
            to=MAX_MENU_FONT_SIZE,
            number_of_steps=MAX_MENU_FONT_SIZE - MIN_MENU_FONT_SIZE,
            width=180,
            command=self._on_font_slider_changed,
        )
        self.font_slider.pack(side="left", padx=(0, 6))
        ctk.CTkButton(font_row, text="+", width=30, height=28, command=lambda: self._step_font_size(1)).pack(side="left", padx=(0, 8))
        self.font_size_lbl = ctk.CTkLabel(font_row, text="13 pt", width=48, font=ctk.CTkFont(size=12, weight="bold"))
        self.font_size_lbl.pack(side="left")
        build_table_font_row(self, left)

        # Renk kaynağı anahtarı
        src_row = ctk.CTkFrame(left, fg_color="transparent")
        src_row.pack(fill="x", pady=(4, 6))
        self.color_source_var = tk.StringVar(value="theme")
        ctk.CTkRadioButton(
            src_row,
            text="Menü renklerini aktif temadan al",
            variable=self.color_source_var,
            value="theme",
            command=self._on_color_source_changed,
        ).pack(side="left", padx=(0, 14))
        ctk.CTkRadioButton(
            src_row,
            text="Özel menü renkleri kullan",
            variable=self.color_source_var,
            value="custom",
            command=self._on_color_source_changed,
        ).pack(side="left")

        # Özel renk seçiciler
        bg_row = ctk.CTkFrame(left, fg_color="transparent")
        bg_row.pack(fill="x", pady=4)
        ctk.CTkLabel(bg_row, text="Arka Plan Rengi:", width=140, anchor="w").pack(side="left")
        self.bg_swatch = tk.Label(bg_row, width=4, relief="solid", bd=1, bg=DEFAULT_MENU_BG)
        self.bg_swatch.pack(side="left", padx=(0, 6))
        self.bg_entry = ctk.CTkEntry(bg_row, width=100, height=28)
        self.bg_entry.pack(side="left", padx=(0, 6))
        self.bg_entry.bind("<FocusOut>", lambda _e: self._on_hex_entry_changed())
        self.bg_entry.bind("<Return>", lambda _e: self._on_hex_entry_changed())
        self.bg_pick_btn = ctk.CTkButton(bg_row, text="Seç...", width=72, height=28, command=lambda: self._pick_color("bg"))
        self.bg_pick_btn.pack(side="left", padx=(0, 10))
        self.reset_theme_btn = ctk.CTkButton(
            bg_row,
            text="Temaya Sıfırla",
            width=110,
            height=28,
            fg_color="#455a64",
            hover_color="#546e7a",
            command=self._reset_colors_to_theme,
        )
        self.reset_theme_btn.pack(side="left")

        fg_row = ctk.CTkFrame(left, fg_color="transparent")
        fg_row.pack(fill="x", pady=4)
        ctk.CTkLabel(fg_row, text="Yazı Rengi:", width=140, anchor="w").pack(side="left")
        self.fg_swatch = tk.Label(fg_row, width=4, relief="solid", bd=1, bg=DEFAULT_MENU_FG)
        self.fg_swatch.pack(side="left", padx=(0, 6))
        self.fg_entry = ctk.CTkEntry(fg_row, width=100, height=28)
        self.fg_entry.pack(side="left", padx=(0, 6))
        self.fg_entry.bind("<FocusOut>", lambda _e: self._on_hex_entry_changed())
        self.fg_entry.bind("<Return>", lambda _e: self._on_hex_entry_changed())
        self.fg_pick_btn = ctk.CTkButton(fg_row, text="Seç...", width=72, height=28, command=lambda: self._pick_color("fg"))
        self.fg_pick_btn.pack(side="left")

        # Hazır renk paletleri (swatches)
        ctk.CTkLabel(left, text="Hazır Renk Paletleri:", anchor="w", font=ctk.CTkFont(size=12, weight="bold")).pack(fill="x", pady=(10, 4))
        pal_grid = ctk.CTkFrame(left, fg_color="transparent")
        pal_grid.pack(fill="x")
        for idx, pal in enumerate(PRESET_MENU_PALETTES):
            btn = ctk.CTkButton(
                pal_grid,
                text=pal["label"],
                width=118,
                height=26,
                fg_color=pal["bg_color"],
                text_color=pal["fg_color"],
                hover_color=pal["active_bg_color"],
                border_width=1,
                border_color="#607d8b",
                font=ctk.CTkFont(size=11),
                command=lambda p=pal: self._apply_preset_palette(p),
            )
            btn.grid(row=idx // 4, column=idx % 4, padx=3, pady=3, sticky="ew")

        # WCAG Kontrast uyarısı
        self.contrast_lbl = ctk.CTkLabel(left, text="", anchor="w", font=ctk.CTkFont(size=12, weight="bold"))
        self.contrast_lbl.pack(fill="x", pady=(10, 0))

        # Sağ taraf: Canlı Menü Önizleme Kartı
        right = ctk.CTkFrame(body, width=250, corner_radius=8)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        ctk.CTkLabel(
            right,
            text="Canlı Menü Önizlemesi",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(padx=10, pady=(10, 6))

        self.preview_box = tk.Frame(right, relief="solid", bd=1, padx=2, pady=4)
        self.preview_box.pack(fill="x", padx=14, pady=4)

        self.pv_normal = tk.Label(self.preview_box, text="  Raporlar", anchor="w", padx=6, pady=4)
        self.pv_normal.pack(fill="x")

        self.pv_hover = tk.Label(self.preview_box, text="  Analiz Et              F5", anchor="w", padx=6, pady=4)
        self.pv_hover.pack(fill="x")

        self.pv_sep = tk.Frame(self.preview_box, height=1, bg="#6c757d")
        self.pv_sep.pack(fill="x", padx=6, pady=4)

        self.pv_normal2 = tk.Label(self.preview_box, text="  Özellikler", anchor="w", padx=6, pady=4)
        self.pv_normal2.pack(fill="x")

        self.pv_disabled = tk.Label(self.preview_box, text="  Pasif Seçenek", anchor="w", padx=6, pady=4)
        self.pv_disabled.pack(fill="x")

    def _reload_mode_combo(self, select_key: Optional[str] = None) -> None:
        """Combobox seçeneklerini sistem modları, hazır paketler ve özel DB modlarıyla yeniler."""
        self._mode_label_map.clear()
        has_simple = self.menu_manager.has_simple_preset()
        simple_disp = SIMPLE_MODE_LABEL if has_simple else _SIMPLE_COMBO_LABEL
        values: List[str] = [ADVANCED_MODE_LABEL, simple_disp]
        self._mode_label_map[ADVANCED_MODE_LABEL] = (MODE_ADVANCED, "")
        self._mode_label_map[simple_disp] = (MODE_SIMPLE, SIMPLE_MODE_LABEL if has_simple else "")
        target_label = ADVANCED_MODE_LABEL
        target_key = select_key if select_key is not None else self._working_mode_key
        if target_key == MODE_SIMPLE and has_simple:
            target_label = simple_disp

        for preset in self.menu_manager.list_other_presets():
            disp = f"{_PRESET_LABEL_PREFIX}{preset.mode_name}"
            values.append(disp)
            self._mode_label_map[disp] = (preset.mode_key, preset.mode_name)
            if target_key.lower() == preset.mode_key.lower():
                target_label = disp

        modes = self.db.list_menu_modes() if self.db is not None and hasattr(self.db, "list_menu_modes") else []
        for rec in modes:
            m_name = str(rec.get("mode_name") or "").strip()
            if not m_name:
                continue
            disp = f"{_CUSTOM_LABEL_PREFIX}{m_name}"
            values.append(disp)
            key = f"{CUSTOM_MODE_PREFIX}{m_name}"
            self._mode_label_map[disp] = (key, m_name)
            if target_key.lower() == key.lower():
                target_label = disp

        if target_key == MODE_ADVANCED:
            target_label = ADVANCED_MODE_LABEL

        self.usage_mode_combo.configure(values=values)
        self.usage_mode_var.set(target_label)
        self._last_valid_mode_label = target_label
        self._update_mode_summary()

    def _update_mode_summary(self) -> None:
        """Combobox altındaki tek satırlık aktif mod özet metnini günceller."""
        total = len(self.menu_manager.catalog.get_all_selectable_ids(include_context=False))
        if self._working_mode_key == MODE_ADVANCED:
            if total > 0:
                txt = f"Aktif Mod: {ADVANCED_MODE_LABEL} — Tüm menü ve kısayollar açık ({total} / {total})"
            else:
                txt = f"Aktif Mod: {ADVANCED_MODE_LABEL} — Tüm menü ve kısayollar açık"
        else:
            locked = self.menu_manager.catalog.get_locked_item_ids()
            closed = sum(1 for i in self.menu_manager.catalog.get_all_selectable_ids(include_context=False) if i in self._working_disabled_ids and i not in locked)
            opened = max(0, total - closed)
            pct = int(round((opened / total) * 100)) if total > 0 else 100
            txt = f"Aktif Mod: {self._working_mode_name} — {opened} / {total} öğe açık (%{pct})"
        self.mode_summary_lbl.configure(text=txt)

    def _on_usage_mode_selected(self, choice: str) -> None:
        """Kullanım Modu combobox seçimi değiştiğinde hazır paket, Sade uyarısı ve özel modu yönetir."""
        key, m_name = self._mode_label_map.get(choice, (MODE_ADVANCED, ""))
        if key == MODE_SIMPLE and not self.menu_manager.has_simple_preset():
            messagebox.showinfo("Geliştirme Aşamasında", SIMPLE_MODE_NOTICE, parent=self)
            self.usage_mode_var.set(self._last_valid_mode_label)
            return
        disabled_ids, resolved_name, ok = self.menu_manager.resolve_mode_definition(key)
        if not ok:
            self.usage_mode_var.set(self._last_valid_mode_label)
            return
        self._last_valid_mode_label = choice
        self._working_mode_key = key
        self._working_mode_name = resolved_name or m_name
        self._working_disabled_ids = set(disabled_ids or ())
        self._update_mode_summary()

    def _open_usage_mode_editor(self) -> None:
        """Kullanım İşlemleri penceresini açar ve kapanışta combobox ile görünüm ayarlarını günceller."""
        from ib_ui.dialogs.ib_menu_editor_dialog import MenuEditorDialog
        dlg = MenuEditorDialog(
            self,
            db=self.db,
            menu_manager=self.menu_manager,
            initial_appearance=self._working_appearance,
            initial_mode_name=self._working_mode_name,
        )
        self.wait_window(dlg)
        if getattr(dlg, "applied_appearance", None) is not None:
            self._working_appearance = MenuAppearance.from_dict(dlg.applied_appearance.to_dict())
            self._sync_appearance_controls()
            self._update_preview_card()
        target_key = self._working_mode_key
        if getattr(dlg, "last_saved_mode_name", ""):
            target_key = f"{CUSTOM_MODE_PREFIX}{dlg.last_saved_mode_name}"
            self._working_mode_key = target_key
            self._working_mode_name = dlg.last_saved_mode_name
            if self.db is not None and hasattr(self.db, "get_menu_mode"):
                rec = self.db.get_menu_mode(dlg.last_saved_mode_name)
                self._working_disabled_ids = set(rec.get("disabled_item_ids", []) if isinstance(rec, dict) else [])
        self._reload_mode_combo(select_key=target_key)

    def _sync_appearance_controls(self) -> None:
        """Çalışma kopyası görünüm ayarlarını form kontrollerine yansıtır."""
        app = self._working_appearance
        self.font_slider.set(app.font_size)
        self.font_size_lbl.configure(text=f"{app.font_size} pt")
        self.color_source_var.set("theme" if app.use_theme_colors else "custom")
        self.bg_entry.delete(0, "end")
        self.bg_entry.insert(0, app.bg_color)
        self.fg_entry.delete(0, "end")
        self.fg_entry.insert(0, app.fg_color)
        self.bg_swatch.configure(bg=app.bg_color)
        self.fg_swatch.configure(bg=app.fg_color)
        state = "disabled" if app.use_theme_colors else "normal"
        self.bg_entry.configure(state=state)
        self.fg_entry.configure(state=state)
        self.bg_pick_btn.configure(state=state)
        self.fg_pick_btn.configure(state=state)

    def _effective_preview_style(self) -> Dict[str, Any]:
        """Canlı önizleme kartı için aktif çalışma kopyasına göre menü stil sözlüğünü üretir."""
        app = self._working_appearance
        if app.use_theme_colors:
            theme = get_theme()
            bg = normalize_hex_color(theme.get("menu_bg"), DEFAULT_MENU_BG)
            fg = normalize_hex_color(theme.get("menu_fg"), DEFAULT_MENU_FG)
            abg = normalize_hex_color(theme.get("menu_active_bg"), "")
            afg = normalize_hex_color(theme.get("menu_active_fg"), "")
            if not abg or not afg:
                abg, afg = derive_hover_colors(bg, fg)
        else:
            bg, fg = app.bg_color, app.fg_color
            dabg, dafg = derive_hover_colors(bg, fg)
            abg = app.active_bg_color or dabg
            afg = app.active_fg_color or dafg
        return {"bg": bg, "fg": fg, "abg": abg, "afg": afg, "font": (app.font_family, app.font_size)}

    def _update_preview_card(self) -> None:
        """Canlı menü önizleme kartını ve WCAG 4.5:1 kontrast uyarısını günceller."""
        st = self._effective_preview_style()
        self.preview_box.configure(bg=st["bg"])
        self.pv_normal.configure(bg=st["bg"], fg=st["fg"], font=st["font"])
        self.pv_normal2.configure(bg=st["bg"], fg=st["fg"], font=st["font"])
        self.pv_hover.configure(bg=st["abg"], fg=st["afg"], font=st["font"])
        self.pv_disabled.configure(bg=st["bg"], fg="#7f8c8d", font=st["font"])
        ratio = compute_contrast_ratio(st["bg"], st["fg"])
        if ratio >= 4.5:
            self.contrast_lbl.configure(text=f"✅ Kontrast oranı: {ratio:.2f}:1 (Okunabilir)", text_color="#66bb6a")
        else:
            self.contrast_lbl.configure(
                text=f"⚠️ Düşük kontrast ({ratio:.2f}:1) — okunurluk zayıf olabilir",
                text_color="#ffb74d",
            )

    def _step_font_size(self, delta: int) -> None:
        """Menü font boyutunu 1 pt artırır veya azaltır."""
        new_size = max(MIN_MENU_FONT_SIZE, min(MAX_MENU_FONT_SIZE, self._working_appearance.font_size + delta))
        self._working_appearance.font_size = new_size
        self.font_slider.set(new_size)
        self.font_size_lbl.configure(text=f"{new_size} pt")
        self._update_preview_card()

    def _on_font_slider_changed(self, value: float) -> None:
        """Font boyutu kaydırıcısı hareket ettirildiğinde önizlemeyi günceller."""
        new_size = max(MIN_MENU_FONT_SIZE, min(MAX_MENU_FONT_SIZE, int(round(value))))
        self._working_appearance.font_size = new_size
        self.font_size_lbl.configure(text=f"{new_size} pt")
        self._update_preview_card()

    def _on_color_source_changed(self) -> None:
        """Tema/özel renk kaynağı değişimini uygular."""
        self._working_appearance.use_theme_colors = (self.color_source_var.get() == "theme")
        self._sync_appearance_controls()
        self._update_preview_card()

    def _reset_colors_to_theme(self) -> None:
        """Renk tercihini tek tıkla aktif temadan almaya sıfırlar."""
        self._working_appearance.use_theme_colors = True
        self._sync_appearance_controls()
        self._update_preview_card()

    def _apply_preset_palette(self, palette: Dict[str, str]) -> None:
        """Seçilen hazır renk paletini özel menü renkleri olarak uygular."""
        self._working_appearance.use_theme_colors = False
        self._working_appearance.bg_color = normalize_hex_color(palette["bg_color"], DEFAULT_MENU_BG)
        self._working_appearance.fg_color = normalize_hex_color(palette["fg_color"], DEFAULT_MENU_FG)
        self._working_appearance.active_bg_color = normalize_hex_color(palette["active_bg_color"], "")
        self._working_appearance.active_fg_color = normalize_hex_color(palette["active_fg_color"], "")
        self._sync_appearance_controls()
        self._update_preview_card()

    def _on_hex_entry_changed(self) -> None:
        """Hex giriş alanlarındaki renk kodlarını doğrulayıp önizlemeye yansıtır."""
        if self._working_appearance.use_theme_colors:
            return
        self._working_appearance.bg_color = normalize_hex_color(self.bg_entry.get(), self._working_appearance.bg_color)
        self._working_appearance.fg_color = normalize_hex_color(self.fg_entry.get(), self._working_appearance.fg_color)
        self._working_appearance.active_bg_color = ""
        self._working_appearance.active_fg_color = ""
        self._sync_appearance_controls()
        self._update_preview_card()

    def _pick_color(self, target: str) -> None:
        """Windows renk seçicisi ile arka plan veya yazı rengi seçtirir."""
        if self._working_appearance.use_theme_colors:
            return
        initial = self._working_appearance.bg_color if target == "bg" else self._working_appearance.fg_color
        _rgb, hex_code = colorchooser.askcolor(color=initial, title="Renk Seç", parent=self)
        if not hex_code:
            return
        if target == "bg":
            self._working_appearance.bg_color = normalize_hex_color(hex_code, initial)
        else:
            self._working_appearance.fg_color = normalize_hex_color(hex_code, initial)
        self._working_appearance.active_bg_color = ""
        self._working_appearance.active_fg_color = ""
        self._sync_appearance_controls()
        self._update_preview_card()

    def _sync_udf_min_left_margin_from_entry(self) -> None:
        """Ön Değerler sekmesindeki giriş kutusundan minimum sol kenar boşluğunu (cm) doğrular."""
        raw = self.udf_min_left_margin_var.get() if hasattr(self, "udf_min_left_margin_var") else ""
        val = parse_udf_min_left_margin_cm(raw, self._working_udf_min_left_margin_cm)
        self._working_udf_min_left_margin_cm = val
        if hasattr(self, "udf_min_left_margin_var"):
            self.udf_min_left_margin_var.set(format_cm_value(val))

    def _step_udf_min_left_margin(self, delta_cm: float) -> None:
        """Minimum sol kenar boşluğunu (cm) belirtilen adım kadar artırır veya azaltır."""
        self._sync_udf_min_left_margin_from_entry()
        new_val = parse_udf_min_left_margin_cm(self._working_udf_min_left_margin_cm + delta_cm)
        self._working_udf_min_left_margin_cm = new_val
        self.udf_min_left_margin_var.set(format_cm_value(new_val))

    def _reset_udf_min_left_margin(self) -> None:
        """Minimum sol kenar boşluğunu varsayılan 2.5 cm değerine sıfırlar."""
        self._working_udf_min_left_margin_cm = DEFAULT_UDF_MIN_LEFT_MARGIN_CM
        self.udf_min_left_margin_var.set(format_cm_value(DEFAULT_UDF_MIN_LEFT_MARGIN_CM))

    def _on_double_click_setting_changed(self) -> None:
        """Çift tıklama checkbox durumu değiştiğinde çalışma kopyasını günceller."""
        self._working_double_click_own_viewer = bool(self.double_click_own_viewer_var.get())

    def _apply_working_state(self, persist: bool) -> None:
        """Çalışma kopyasındaki mod, görünüm ve kullanım ayarlarını uygular."""
        self.menu_manager.set_appearance(self._working_appearance, persist=persist, notify=False)
        self.menu_manager.set_active_mode(
            self._working_mode_key,
            disabled_item_ids=self._working_disabled_ids,
            mode_name=self._working_mode_name,
            persist=persist,
            notify=True,
        )
        if self.parent_app is not None:
            self.parent_app.double_click_own_viewer_enabled = bool(self._working_double_click_own_viewer)
            self.parent_app.udf_min_left_margin_cm = float(self._working_udf_min_left_margin_cm)
        if persist and self.db is not None and hasattr(self.db, "set_setting"):
            self.db.set_setting(
                SETTING_DOUBLE_CLICK_OWN_VIEWER,
                "1" if self._working_double_click_own_viewer else "0",
            )
            save_udf_min_left_margin_cm(self.db, self._working_udf_min_left_margin_cm)
        apply_table_font_from_dialog(self, persist=persist)
        apply_file_type_colors_from_dialog(self, persist=persist)

    def _on_apply(self) -> None:
        """Pencereyi kapatmadan değişiklikleri açık tüm ekranlarda canlı uygular."""
        self._on_hex_entry_changed()
        self._sync_udf_min_left_margin_from_entry()
        self._apply_working_state(persist=False)
        self._applied_live = True

    def _on_ok(self) -> None:
        """Değişiklikleri veritabanına kalıcı olarak kaydeder, canlı uygular ve pencereyi kapatır."""
        self._on_hex_entry_changed()
        self._sync_udf_min_left_margin_from_entry()
        self._apply_working_state(persist=True)
        self._applied_live = False
        self._release_and_destroy()

    def _on_cancel(self) -> None:
        """Uygula ile yapılan canlı denemeleri geri alarak pencereyi kapatır."""
        if self._applied_live:
            self.menu_manager.set_appearance(self._initial_appearance, persist=False, notify=False)
            self.menu_manager.set_active_mode(
                self._initial_mode_key,
                disabled_item_ids=self._initial_disabled_ids,
                mode_name=self._initial_mode_name,
                persist=False,
                notify=True,
            )
            if self.parent_app is not None:
                self.parent_app.double_click_own_viewer_enabled = bool(self._initial_double_click_own_viewer)
                self.parent_app.udf_min_left_margin_cm = float(self._initial_udf_min_left_margin_cm)
            restore_table_font_from_dialog(self)
            restore_file_type_colors_from_dialog(self)
        self._release_and_destroy()

    def _release_and_destroy(self) -> None:
        """Modal grab kilidini serbest bırakıp pencereyi kapatır."""
        release_modal_grab(self, self.parent_app)
        try:
            self.destroy()
        except Exception:
            pass
