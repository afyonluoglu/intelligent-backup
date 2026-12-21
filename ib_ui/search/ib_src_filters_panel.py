"""Gelişmiş Arama penceresinin üst arama kartı ve katlanabilir sekmeli gelişmiş filtre paneli."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

from ib_core.ib_src_content import DEFAULT_MAX_CONTENT_MB, validate_content_query
from ib_core.ib_src_engine import (
    SearchConfig,
    compute_relative_date_range,
    is_valid_local_search_dir,
    parse_size_to_bytes,
)
from ib_core.ib_src_mask_parser import (
    FILE_TYPE_GROUPS,
    MAX_RECENT_MASKS,
    validate_mask_expression,
)
from ib_db.ib_src_db import MAX_FREQUENT_FOLDERS
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.search.ib_src_extra_tabs import SearchExtraTabsMixin

_DATE_PRESETS = [
    ("Tümü", "all"),
    ("Bugün", "today"),
    ("Son 24 Saat", "last_24h"),
    ("Son 7 Gün", "last_7d"),
    ("Son 30 Gün", "last_30d"),
    ("Son 1 Yıl", "last_1y"),
    ("X Günden Eski", "older_than_days"),
    ("Özel Aralık", "custom"),
]
_DATE_LABEL_TO_KEY = {lbl: key for lbl, key in _DATE_PRESETS}

_ATTR_MODES = [("Fark Etmez", "any"), ("Sadece Olanlar", "only"), ("Hariç Tut", "exclude")]
_ATTR_LABEL_TO_KEY = {lbl: key for lbl, key in _ATTR_MODES}

_TARGET_KINDS = [
    ("Yalnızca Dosyalar", "files"),
    ("Yalnızca Klasörler", "folders"),
    ("Her İkisi", "both"),
    ("Boş Klasör & 0 B Dosyalar", "empty_only"),
]
_TARGET_LABEL_TO_KEY = {lbl: key for lbl, key in _TARGET_KINDS}

_PREFIX_PIN = "📌 "
_SUFFIX_OFFLINE = " [Çevrimdışı]"


class SearchFiltersPanel(ctk.CTkFrame, SearchExtraTabsMixin):
    """Klasör seçimi, maske geçmişi, hızlı tür çipleri ve gelişmiş filtre sekmelerini yöneten bileşen."""

    def __init__(self, master, app, on_start, on_pause, on_stop, on_clear, on_filter_notice=None, **kwargs):
        """Arama filtre panelini ve tüm giriş değişkenlerini başlatır."""
        super().__init__(master, fg_color="transparent", **kwargs)
        self.app = app
        self._on_start = on_start
        self._on_pause = on_pause
        self._on_stop = on_stop
        self._on_clear = on_clear
        self._on_filter_notice = on_filter_notice
        self._advanced_visible = False
        self._type_buttons = {}
        self.active_type_group = "all"
        self._folder_display_to_raw = {}
        self._adv_tab_buttons = {}
        self._adv_tab_frames = {}
        self._active_adv_tab = "İsim & Dışlama"

        self._init_vars()
        self._build_top_card()
        self._build_advanced_card()
        self.load_initial_values()
        self._attach_preset_dirty_traces()

    def _init_vars(self):
        """Tüm Tkinter kontrol değişkenlerini varsayılan değerleriyle oluşturur."""
        self.folder_var = ctk.StringVar(value="")
        self.include_subfolders_var = ctk.BooleanVar(value=True)
        self.max_depth_var = ctk.StringVar(value="0")
        self.mask_var = ctk.StringVar(value="*.*")
        self.exclude_mask_var = ctk.StringVar(value="")
        self.exclude_folders_var = ctk.StringVar(value="")
        self.skip_noise_var = ctk.BooleanVar(value=True)
        self.turkish_ins_var = ctk.BooleanVar(value=True)
        self.auto_contains_var = ctk.BooleanVar(value=True)
        self.use_regex_var = ctk.BooleanVar(value=False)
        self.case_sensitive_var = ctk.BooleanVar(value=False)
        self.match_full_path_var = ctk.BooleanVar(value=False)
        self.follow_symlinks_var = ctk.BooleanVar(value=False)
        self.target_kind_var = ctk.StringVar(value="Yalnızca Dosyalar")

        self.min_size_var = ctk.StringVar(value="")
        self.min_unit_var = ctk.StringVar(value="KB")
        self.max_size_var = ctk.StringVar(value="")
        self.max_unit_var = ctk.StringVar(value="MB")

        self.date_field_var = ctk.StringVar(value="Değiştirme")
        self.date_preset_var = ctk.StringVar(value="Tümü")
        self.older_days_var = ctk.StringVar(value="30")
        self.custom_from_var = ctk.StringVar(value="")
        self.custom_to_var = ctk.StringVar(value="")

        self.attr_hidden_var = ctk.StringVar(value="Fark Etmez")
        self.attr_system_var = ctk.StringVar(value="Fark Etmez")
        self.attr_readonly_var = ctk.StringVar(value="Fark Etmez")
        self.attr_archive_var = ctk.StringVar(value="Fark Etmez")
        self._init_extra_vars()

    def _build_top_card(self):
        """Üstteki 2 satırlı ana arama kartını (Klasör + Maske + Eylem Düğmeleri) oluşturur."""
        self.top_card = ctk.CTkFrame(self, corner_radius=8)
        self.top_card.pack(fill="x", padx=4, pady=(2, 4))

        row1 = ctk.CTkFrame(self.top_card, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=(8, 4))

        # Sağdaki eylem düğmeleri önce yerleştirilir; dar pencerede 🔍 Ara asla kırpılmaz.
        self.clear_btn = ctk.CTkButton(row1, text="🧹", width=32, height=30, fg_color="#37474f", hover_color="#455a64", command=self._on_clear)
        self.clear_btn.pack(side="right", padx=(2, 0))
        attach_tooltip(self.clear_btn, "Sonuçları Temizle", "Sonuç tablosunu ve sayacı temizler.")

        self.stop_btn = ctk.CTkButton(
            row1, text="⏹ Durdur", width=78, height=30, fg_color="#b71c1c", hover_color="#7f0000", state="disabled", command=self._on_stop
        )
        self.stop_btn.pack(side="right", padx=2)

        self.pause_btn = ctk.CTkButton(
            row1, text="⏸ Duraklat", width=88, height=30, fg_color="#e65100", hover_color="#bf360c", state="disabled", command=self._on_pause
        )
        self.pause_btn.pack(side="right", padx=2)

        self.search_btn = ctk.CTkButton(
            row1, text="🔍 Ara", width=84, height=30, fg_color="#1f538d", hover_color="#14375e", font=ctk.CTkFont(size=13, weight="bold"), command=self._on_start
        )
        self.search_btn.pack(side="right", padx=(6, 2))

        ctk.CTkLabel(row1, text="Klasör:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(0, 6))

        self.folder_combo = ctk.CTkComboBox(
            row1, variable=self.folder_var, values=[], width=200, height=30, command=self._on_folder_combo_pick
        )
        self.folder_combo.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.pin_folder_btn = ctk.CTkButton(
            row1, text="📌", width=30, height=30, fg_color="#37474f", hover_color="#455a64", command=self._toggle_pin_current_folder
        )
        self.pin_folder_btn.pack(side="left", padx=2)
        attach_tooltip(self.pin_folder_btn, "Klasörü Sabitle / Kaldır", "Seçili klasörü sık kullanılan 10 klasör listesinin başına sabitler.")

        self.del_folder_btn = ctk.CTkButton(
            row1, text="✕", width=28, height=30, fg_color="#37474f", hover_color="#b71c1c", command=self._remove_current_folder_stat
        )
        self.del_folder_btn.pack(side="left", padx=(0, 4))
        attach_tooltip(self.del_folder_btn, "Geçmişten Çıkar", "Seçili klasörü sık arananlar listesinden kaldırır.")

        self.browse_btn = ctk.CTkButton(
            row1, text="📂 Gözat...", width=82, height=30, fg_color="#37474f", hover_color="#455a64", command=self._browse_folder
        )
        self.browse_btn.pack(side="left", padx=(0, 4))

        self.all_disks_btn = ctk.CTkButton(
            row1, text="💾", width=30, height=30, fg_color="#2b303b", hover_color="#37474f", command=lambda: self._fill_scope_drives("DISK")
        )
        self.all_disks_btn.pack(side="left", padx=2)
        attach_tooltip(self.all_disks_btn, "Tüm Yerel Diskler", "Takılı tüm yerel sabit disk sürücülerini (C:\\, D:\\ vb.) ';' ile klasör alanına doldurur (MTP hariç).")

        self.all_usb_btn = ctk.CTkButton(
            row1, text="🔌", width=30, height=30, fg_color="#2b303b", hover_color="#37474f", command=lambda: self._fill_scope_drives("USB")
        )
        self.all_usb_btn.pack(side="left", padx=(0, 6))
        attach_tooltip(self.all_usb_btn, "Takılı USB Sürücüler", "Takılı tüm USB bellek/HDD sürücülerini ';' ile klasör alanına doldurur (MTP hariç).")

        self.subfolders_chk = ctk.CTkCheckBox(
            row1, text="Alt klasörler", variable=self.include_subfolders_var, width=96, command=self._on_subfolders_toggle
        )
        self.subfolders_chk.pack(side="left", padx=(0, 6))

        ctk.CTkLabel(row1, text="Derinlik:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 4))
        self.depth_entry = ctk.CTkEntry(row1, textvariable=self.max_depth_var, width=44, height=28, justify="center")
        self.depth_entry.pack(side="left", padx=(0, 4))
        attach_tooltip(
            self.depth_entry,
            "Alt Klasör Derinliği",
            "0 girildiğinde sınırsız alt klasör derinliği taranır (üst sınır yoktur). Örn: 2 = en fazla 2 seviye alt klasör.",
        )

        # MTP Bilgilendirme Bandı (Yalnızca aktif cihaz MTP olduğunda gösterilir)
        self.mtp_banner = ctk.CTkLabel(
            self.top_card,
            text="ℹ️ Ana pencerede MTP cihaz seçili. MTP cihazları Gelişmiş Arama kapsamı dışındadır; yerel Disk veya USB klasörü seçildi.",
            fg_color="#332701",
            text_color="#fbbf24",
            corner_radius=6,
            font=ctk.CTkFont(size=12),
            anchor="w",
            padx=10,
            pady=4,
        )

        # Satır 2: Maske + Tür Çipleri + Gelişmiş Filtreler Aç/Kapa
        row2 = ctk.CTkFrame(self.top_card, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=(2, 8))

        ctk.CTkLabel(row2, text="Maske:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(0, 8))

        self.mask_combo = ctk.CTkComboBox(row2, variable=self.mask_var, values=["*.*"], width=270, height=30)
        self.mask_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
        attach_tooltip(
            self.mask_combo,
            "Dosya Maskesi ve Mantıksal İfadeler",
            "Wildcard (*, ?), noktalı virgül (;) veya mantıksal AND / OR / NOT ve parantez (...) ifadeleri desteklenir.",
            example="(*.py OR *.md) AND NOT *test*",
        )

        chips_frame = ctk.CTkFrame(row2, fg_color="transparent")
        chips_frame.pack(side="left", padx=(0, 8))
        for g_key, (g_label, _) in FILE_TYPE_GROUPS.items():
            btn = ctk.CTkButton(
                chips_frame,
                text=g_label,
                width=54,
                height=26,
                corner_radius=12,
                fg_color="#1f538d" if g_key == "all" else "#2b303b",
                hover_color="#2a67ad",
                font=ctk.CTkFont(size=11, weight="bold" if g_key == "all" else "normal"),
                command=lambda k=g_key: self.select_type_group(k),
            )
            btn.pack(side="left", padx=2)
            self._type_buttons[g_key] = btn

        self.adv_toggle_btn = ctk.CTkButton(
            row2,
            text="⚙️ Gelişmiş Filtreler ▸",
            width=155,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.toggle_advanced_panel,
        )
        self.adv_toggle_btn.pack(side="right")

    def _build_advanced_card(self):
        """Katlanabilir kompakt sekmeli Gelişmiş Filtreler kartını oluşturur (başlangıçta gizlidir)."""
        self.adv_card = ctk.CTkFrame(self, height=28, corner_radius=8)
        self.adv_tab_bar = ctk.CTkFrame(self.adv_card, height=28, fg_color="transparent")
        self.adv_tab_bar.pack(fill="x", padx=8, pady=(5, 2))
        self.adv_tab_body = ctk.CTkFrame(self.adv_card, height=28, fg_color="transparent")
        self.adv_tab_body.pack(fill="x", padx=8, pady=(2, 5))

        tab_names = (
            "İsim & Dışlama",
            "Boyut, Tarih & Öznitelik",
            "Dosya İçi Metin & ZIP",
            "Şablonlar",
        )
        for idx, name in enumerate(tab_names):
            btn = ctk.CTkButton(
                self.adv_tab_bar,
                text=name,
                height=26,
                corner_radius=6,
                fg_color="#1f538d" if idx == 0 else "#2b303b",
                hover_color="#2a67ad",
                font=ctk.CTkFont(size=12, weight="bold" if idx == 0 else "normal"),
                command=lambda n=name: self.select_advanced_tab(n),
            )
            btn.pack(side="left", padx=(0, 6))
            self._adv_tab_buttons[name] = btn
            self._adv_tab_frames[name] = ctk.CTkFrame(self.adv_tab_body, height=28, fg_color="transparent")

        t_name = self._adv_tab_frames["İsim & Dışlama"]
        t_meta = self._adv_tab_frames["Boyut, Tarih & Öznitelik"]
        t_content = self._adv_tab_frames["Dosya İçi Metin & ZIP"]
        t_presets = self._adv_tab_frames["Şablonlar"]

        # Sekme 1: İsim & Dışlama
        r1 = ctk.CTkFrame(t_name, height=28, fg_color="transparent")
        r1.pack(fill="x", padx=4, pady=(2, 3))
        ctk.CTkLabel(r1, text="Hariç Tut:").pack(side="left", padx=(0, 4))
        self.exclude_mask_combo = ctk.CTkComboBox(r1, variable=self.exclude_mask_var, values=[], width=230, height=28)
        self.exclude_mask_combo.pack(side="left", padx=(0, 10))
        attach_tooltip(
            self.exclude_mask_combo,
            "Hariç Tutma Maskesi ve Geçmişi",
            "Arama sonuçlarından dışlanacak dosya adlarını/desenlerini belirler; son kullanılan 15 hariç tutma maskesi burada saklanır.",
            example="*.tmp; ~*; *_bak.*",
        )
        ctk.CTkLabel(r1, text="Klasör Dışla:").pack(side="left", padx=(0, 4))
        ctk.CTkEntry(r1, textvariable=self.exclude_folders_var, width=200, height=28, placeholder_text="dist; build; temp").pack(side="left", padx=(0, 10))
        ctk.CTkCheckBox(r1, text="Gürültü klasörleri atla (.git, node_modules, __pycache__)", variable=self.skip_noise_var).pack(side="left")

        r2 = ctk.CTkFrame(t_name, height=28, fg_color="transparent")
        r2.pack(fill="x", padx=4, pady=(2, 2))
        ctk.CTkCheckBox(r2, text="Türkçe Duyarsız (ş=s, ğ=g...)", variable=self.turkish_ins_var).pack(side="left", padx=(0, 10))
        ctk.CTkCheckBox(r2, text="Joker yoksa içerenleri bul", variable=self.auto_contains_var).pack(side="left", padx=(0, 10))
        ctk.CTkCheckBox(r2, text="Regex", variable=self.use_regex_var, width=68).pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(r2, text="Aa (Büyük/Küçük)", variable=self.case_sensitive_var, width=130).pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(r2, text="Tam Yolda Ara", variable=self.match_full_path_var, width=110).pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(r2, text="Symlink", variable=self.follow_symlinks_var, width=78).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(r2, text="Hedef:").pack(side="left", padx=(4, 4))
        ctk.CTkOptionMenu(r2, variable=self.target_kind_var, values=[lbl for lbl, _ in _TARGET_KINDS], width=165, height=26).pack(side="left")

        # Sekme 2: Boyut, Tarih & Öznitelik
        m1 = ctk.CTkFrame(t_meta, height=28, fg_color="transparent")
        m1.pack(fill="x", padx=4, pady=(2, 3))
        ctk.CTkLabel(m1, text="En Az:").pack(side="left", padx=(0, 4))
        ctk.CTkEntry(m1, textvariable=self.min_size_var, width=64, height=26, placeholder_text="0").pack(side="left", padx=(0, 2))
        ctk.CTkOptionMenu(m1, variable=self.min_unit_var, values=["B", "KB", "MB", "GB"], width=64, height=26).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(m1, text="En Çok:").pack(side="left", padx=(0, 4))
        ctk.CTkEntry(m1, textvariable=self.max_size_var, width=64, height=26, placeholder_text="-").pack(side="left", padx=(0, 2))
        ctk.CTkOptionMenu(m1, variable=self.max_unit_var, values=["B", "KB", "MB", "GB"], width=64, height=26).pack(side="left", padx=(0, 8))

        for lbl, fn in (
            ("0 B", lambda: self._set_size_preset("0", "B", "0", "B")),
            ("< 1 MB", lambda: self._set_size_preset("", "B", "1", "MB")),
            ("1–100 MB", lambda: self._set_size_preset("1", "MB", "100", "MB")),
            ("> 100 MB", lambda: self._set_size_preset("100", "MB", "", "MB")),
            ("> 1 GB", lambda: self._set_size_preset("1", "GB", "", "GB")),
            ("Sıfırla", lambda: self._set_size_preset("", "KB", "", "MB")),
        ):
            ctk.CTkButton(m1, text=lbl, width=58, height=24, fg_color="#2b303b", hover_color="#37474f", font=ctk.CTkFont(size=11), command=fn).pack(side="left", padx=2)

        ctk.CTkLabel(m1, text="Tarih:").pack(side="left", padx=(10, 4))
        ctk.CTkOptionMenu(m1, variable=self.date_field_var, values=["Değiştirme", "Oluşturma", "Son Erişim"], width=105, height=26).pack(side="left", padx=(0, 4))
        ctk.CTkOptionMenu(m1, variable=self.date_preset_var, values=[lbl for lbl, _ in _DATE_PRESETS], width=122, height=26, command=self._on_date_preset_changed).pack(side="left", padx=(0, 4))

        self.date_extra_frame = ctk.CTkFrame(m1, width=1, height=26, fg_color="transparent")

        m2 = ctk.CTkFrame(t_meta, height=28, fg_color="transparent")
        m2.pack(fill="x", padx=4, pady=(2, 2))
        attr_vals = [lbl for lbl, _ in _ATTR_MODES]
        for lbl_txt, var in (
            ("Gizli:", self.attr_hidden_var),
            ("Sistem:", self.attr_system_var),
            ("Salt Okunur:", self.attr_readonly_var),
            ("Arşiv:", self.attr_archive_var),
        ):
            ctk.CTkLabel(m2, text=lbl_txt).pack(side="left", padx=(0, 4))
            ctk.CTkOptionMenu(m2, variable=var, values=attr_vals, width=118, height=26).pack(side="left", padx=(0, 12))

        self._build_content_zip_tab(t_content)
        self._build_presets_tab(t_presets)
        self.select_advanced_tab("İsim & Dışlama")

    def select_advanced_tab(self, tab_name):
        """Gelişmiş Filtreler içindeki aktif sekmeyi seçip diğer sekmelerin alanını gizler."""
        if tab_name not in self._adv_tab_frames:
            return
        self._active_adv_tab = tab_name
        for name, frame in self._adv_tab_frames.items():
            btn = self._adv_tab_buttons.get(name)
            is_sel = name == tab_name
            if is_sel:
                frame.pack(fill="x", pady=(2, 2))
            else:
                frame.pack_forget()
            if btn is not None:
                btn.configure(
                    fg_color="#1f538d" if is_sel else "#2b303b",
                    font=ctk.CTkFont(size=12, weight="bold" if is_sel else "normal"),
                )
        self._update_preset_tab_highlight()

    def _on_date_preset_changed(self, choice):
        """Göreli tarih veya özel tarih aralığı seçildiğinde ek giriş kutularını günceller."""
        for child in self.date_extra_frame.winfo_children():
            child.destroy()
        key = _DATE_LABEL_TO_KEY.get(choice, "all")
        if key == "older_than_days":
            self.date_extra_frame.pack(side="left")
            ctk.CTkEntry(self.date_extra_frame, textvariable=self.older_days_var, width=48, height=26).pack(side="left", padx=2)
            ctk.CTkLabel(self.date_extra_frame, text="gün").pack(side="left")
        elif key == "custom":
            self.date_extra_frame.pack(side="left")
            ctk.CTkEntry(self.date_extra_frame, textvariable=self.custom_from_var, width=92, height=26, placeholder_text="YYYY-AA-GG").pack(side="left", padx=2)
            ctk.CTkLabel(self.date_extra_frame, text="–").pack(side="left")
            ctk.CTkEntry(self.date_extra_frame, textvariable=self.custom_to_var, width=92, height=26, placeholder_text="YYYY-AA-GG").pack(side="left", padx=2)
        else:
            self.date_extra_frame.pack_forget()

    def _set_size_preset(self, min_v, min_u, max_v, max_u):
        """Hızlı boyut aralığı çiplerinden değerleri doldurur."""
        self.min_size_var.set(min_v)
        self.min_unit_var.set(min_u)
        self.max_size_var.set(max_v)
        self.max_unit_var.set(max_u)

    def _on_subfolders_toggle(self):
        """Alt klasörler onay kutusuna göre derinlik giriş kutusunu etkinleştirir/devre dışı bırakır."""
        self.depth_entry.configure(state="normal" if self.include_subfolders_var.get() else "disabled")

    def toggle_advanced_panel(self):
        """Katlanabilir Gelişmiş Filtreler panelini açar veya kapatır."""
        self._advanced_visible = not self._advanced_visible
        if self._advanced_visible:
            self.adv_card.pack(fill="x", padx=4, pady=(0, 4))
            self.adv_toggle_btn.configure(text="⚙️ Gelişmiş Filtreler ▾")
        else:
            self.adv_card.pack_forget()
            self.adv_toggle_btn.configure(text="⚙️ Gelişmiş Filtreler ▸")

    def select_type_group(self, group_key):
        """Tek tıkla dosya türü hızlı filtre çipini seçer."""
        if group_key not in FILE_TYPE_GROUPS:
            return
        self.active_type_group = group_key
        for k, btn in self._type_buttons.items():
            is_sel = k == group_key
            btn.configure(
                fg_color="#1f538d" if is_sel else "#2b303b",
                font=ctk.CTkFont(size=11, weight="bold" if is_sel else "normal"),
            )
        self._resolve_type_group_change(group_key)
        self._on_filter_value_changed()

    def _clean_folder_display(self, text):
        """Combobox içinde gösterilen sabit/çevrimdışı etiketli metinden ham klasör yolunu çözer."""
        val = str(text or "").strip()
        if val in self._folder_display_to_raw:
            return self._folder_display_to_raw[val]
        if val.startswith(_PREFIX_PIN):
            val = val[len(_PREFIX_PIN):]
        if val.endswith(_SUFFIX_OFFLINE):
            val = val[:-len(_SUFFIX_OFFLINE)]
        return val.strip()

    def _on_folder_combo_pick(self, choice):
        """Sık kullanılan klasörler combobox'undan seçim yapıldığında temiz yolu yazar."""
        raw = self._clean_folder_display(choice)
        self.folder_var.set(raw)
        if is_valid_local_search_dir(raw):
            self.mtp_banner.pack_forget()

    def _get_app_active_local_dir(self):
        """Ana penceredeki aktif klasör yerel/USB ise yolunu, MTP ise None döndürür."""
        if self.app is not None and hasattr(self.app, "_get_current_local_dir"):
            return self.app._get_current_local_dir()
        return None

    def load_initial_values(self):
        """Aktif klasör, sık aranan 10 klasör ve son 15 maske geçmişini combobox'lara yükler."""
        active_local = self._get_app_active_local_dir()
        cur_dev = getattr(self.app, "current_device", None) if self.app else None
        is_mtp = bool(cur_dev and cur_dev.get("type") == "MTP")

        self.refresh_folder_dropdown(preferred_path=active_local)
        self.refresh_mask_dropdown()
        self.refresh_exclude_mask_dropdown()
        self.refresh_presets_dropdown()

        if is_mtp or not active_local:
            if is_mtp:
                self.mtp_banner.pack(fill="x", padx=10, pady=(0, 4))
            else:
                self.mtp_banner.pack_forget()
        else:
            self.mtp_banner.pack_forget()

    def refresh_folder_dropdown(self, preferred_path=None):
        """Aktif klasörü ve DB'deki en sık aranan 10 klasörü combobox içine doldurur."""
        db = getattr(self.app, "db", None)
        freq_rows = db.get_frequent_search_folders(MAX_FREQUENT_FOLDERS) if db and hasattr(db, "get_frequent_search_folders") else []

        self._folder_display_to_raw = {}
        values = []
        seen_keys = set()

        pref_norm = os.path.normpath(preferred_path) if preferred_path and is_valid_local_search_dir(preferred_path) else ""
        if pref_norm:
            seen_keys.add(os.path.normcase(pref_norm))
            self._folder_display_to_raw[pref_norm] = pref_norm
            values.append(pref_norm)

        first_online = pref_norm
        for row in freq_rows:
            fp = str(row.get("folder_path") or "").strip()
            if not fp:
                continue
            key = os.path.normcase(os.path.normpath(fp))
            is_online = is_valid_local_search_dir(fp)
            if is_online and not first_online:
                first_online = fp
            if key in seen_keys:
                continue
            seen_keys.add(key)
            disp = f"{_PREFIX_PIN if row.get('is_pinned') else ''}{fp}{'' if is_online else _SUFFIX_OFFLINE}"
            self._folder_display_to_raw[disp] = fp
            values.append(disp)

        if not values:
            fallback = os.getcwd()
            self._folder_display_to_raw[fallback] = fallback
            values.append(fallback)
            first_online = first_online or fallback

        self.folder_combo.configure(values=values)
        current_raw = self._clean_folder_display(self.folder_var.get())
        if preferred_path and pref_norm:
            self.folder_var.set(pref_norm)
        elif current_raw and is_valid_local_search_dir(current_raw):
            self.folder_var.set(current_raw)
        elif first_online:
            self.folder_var.set(first_online)

    def refresh_mask_dropdown(self):
        """Veritabanındaki son kullanılan en fazla 15 maskeyi combobox'a yükler."""
        db = getattr(self.app, "db", None)
        recents = db.get_recent_search_masks(MAX_RECENT_MASKS) if db and hasattr(db, "get_recent_search_masks") else []
        values = list(recents)
        if "*.*" not in values:
            values.append("*.*")
        self.mask_combo.configure(values=values[:MAX_RECENT_MASKS])

    def refresh_exclude_mask_dropdown(self):
        """Veritabanındaki son kullanılan en fazla 15 hariç tutma maskesini combobox'a yükler."""
        if not hasattr(self, "exclude_mask_combo"):
            return
        db = getattr(self.app, "db", None)
        recents = (
            db.get_recent_search_exclude_masks(MAX_RECENT_MASKS)
            if db and hasattr(db, "get_recent_search_exclude_masks")
            else []
        )
        cur = self.exclude_mask_var.get()
        self.exclude_mask_combo.configure(values=list(recents[:MAX_RECENT_MASKS]))
        self.exclude_mask_var.set(cur)

    def _browse_folder(self):
        """Klasör seçme iletişim kutusunu açar ve yerel Disk/USB yolunu atar."""
        cur = self._clean_folder_display(self.folder_var.get())
        init_dir = cur if is_valid_local_search_dir(cur) else os.path.expanduser("~")
        chosen = filedialog.askdirectory(initialdir=init_dir, title="Aranacak Klasörü Seçin (Disk / USB)", parent=self.winfo_toplevel())
        if not chosen:
            return
        if not is_valid_local_search_dir(chosen):
            messagebox.showwarning("Geçersiz Klasör", "MTP veya sanal klasörler Gelişmiş Arama kapsamı dışındadır.", parent=self.winfo_toplevel())
            return
        self.folder_var.set(os.path.normpath(chosen))
        self.mtp_banner.pack_forget()

    def _toggle_pin_current_folder(self):
        """Seçili klasörün sık kullanılan 10 klasör içinde sabitlenme durumunu değiştirir."""
        db = getattr(self.app, "db", None)
        raw = self._clean_folder_display(self.folder_var.get())
        if db and hasattr(db, "toggle_pin_search_folder") and is_valid_local_search_dir(raw):
            db.toggle_pin_search_folder(raw)
            self.refresh_folder_dropdown()

    def _remove_current_folder_stat(self):
        """Seçili klasörü sık kullanılanlar geçmişinden siler."""
        db = getattr(self.app, "db", None)
        raw = self._clean_folder_display(self.folder_var.get())
        if db and hasattr(db, "remove_frequent_search_folder") and raw:
            db.remove_frequent_search_folder(raw)
            self.refresh_folder_dropdown()

    def build_search_config(self):
        """Formdaki değerleri doğrular ve (SearchConfig, hata_mesajı) döndürür."""
        raw_input = self._clean_folder_display(self.folder_var.get())
        candidates = [self._clean_folder_display(part) for part in raw_input.split(";") if part.strip()]
        valid_roots = []
        seen_roots = set()
        for c_dir in candidates:
            if is_valid_local_search_dir(c_dir):
                norm_d = os.path.normpath(c_dir)
                k = os.path.normcase(norm_d)
                if k not in seen_roots:
                    seen_roots.add(k)
                    valid_roots.append(norm_d)
        if not valid_roots:
            return None, "Seçili klasör(ler) erişilebilir bir Disk veya USB klasörü değil (MTP cihazlar kapsam dışıdır)."

        inc_mask = str(self.mask_var.get() or "*.*").strip() or "*.*"
        use_regex = bool(self.use_regex_var.get())
        ok_inc, err_inc = validate_mask_expression(inc_mask, use_regex=use_regex)
        if not ok_inc:
            return None, f"Geçersiz dosya maskesi: {err_inc}"

        exc_mask = str(self.exclude_mask_var.get() or "").strip()
        ok_exc, err_exc = validate_mask_expression(exc_mask, use_regex=use_regex)
        if not ok_exc:
            return None, f"Geçersiz hariç tutma maskesi: {err_exc}"

        content_q = str(self.content_query_var.get() or "")
        content_rx = bool(self.content_regex_var.get())
        ok_cq, err_cq = validate_content_query(content_q, use_regex=content_rx)
        if not ok_cq:
            return None, err_cq

        try:
            max_mb = float(str(self.content_max_mb_var.get() or DEFAULT_MAX_CONTENT_MB).strip().replace(",", "."))
            if max_mb <= 0:
                raise ValueError
        except ValueError:
            return None, "İçerik araması için Maks MB değeri 0'dan büyük bir sayı olmalıdır."

        try:
            depth_val = int(str(self.max_depth_var.get() or "0").strip())
            if depth_val < 0:
                raise ValueError
        except ValueError:
            return None, "Alt klasör derinliği 0 (sınırsız) veya pozitif bir tam sayı olmalıdır."

        try:
            min_bytes = parse_size_to_bytes(self.min_size_var.get(), self.min_unit_var.get())
            max_bytes = parse_size_to_bytes(self.max_size_var.get(), self.max_unit_var.get())
            if min_bytes is not None and max_bytes is not None and min_bytes > max_bytes:
                return None, "En az boyut, en çok boyuttan büyük olamaz."
        except ValueError as exc:
            return None, f"Boyut filtresi hatası: {exc}"

        date_key = _DATE_LABEL_TO_KEY.get(self.date_preset_var.get(), "all")
        try:
            date_from, date_to = compute_relative_date_range(
                date_key,
                older_than_days=int(str(self.older_days_var.get() or "0").strip() or "0"),
                custom_from=self.custom_from_var.get(),
                custom_to=self.custom_to_var.get(),
            )
        except ValueError as exc:
            return None, f"Tarih filtresi hatası: {exc} (Beklenen biçim: YYYY-AA-GG)"

        df_map = {"Değiştirme": "mtime", "Oluşturma": "ctime", "Son Erişim": "atime"}
        cfg = SearchConfig(
            root_dirs=valid_roots,
            include_mask=inc_mask,
            exclude_mask=exc_mask,
            exclude_folders=self.exclude_folders_var.get().strip(),
            skip_noise_folders=bool(self.skip_noise_var.get()),
            include_subfolders=bool(self.include_subfolders_var.get()),
            max_depth=depth_val,
            follow_symlinks=bool(self.follow_symlinks_var.get()),
            file_type_group=self.active_type_group,
            target_kind=_TARGET_LABEL_TO_KEY.get(self.target_kind_var.get(), "files"),
            use_regex=use_regex,
            case_sensitive=bool(self.case_sensitive_var.get()),
            turkish_insensitive=bool(self.turkish_ins_var.get()),
            auto_contains=bool(self.auto_contains_var.get()),
            match_full_path=bool(self.match_full_path_var.get()),
            min_size_bytes=min_bytes,
            max_size_bytes=max_bytes,
            date_field=df_map.get(self.date_field_var.get(), "mtime"),
            date_from_ts=date_from,
            date_to_ts=date_to,
            attr_hidden=_ATTR_LABEL_TO_KEY.get(self.attr_hidden_var.get(), "any"),
            attr_system=_ATTR_LABEL_TO_KEY.get(self.attr_system_var.get(), "any"),
            attr_readonly=_ATTR_LABEL_TO_KEY.get(self.attr_readonly_var.get(), "any"),
            attr_archive=_ATTR_LABEL_TO_KEY.get(self.attr_archive_var.get(), "any"),
            content_query=content_q,
            content_regex=content_rx,
            content_case_sensitive=bool(self.content_case_var.get()),
            content_whole_word=bool(self.content_whole_word_var.get()),
            content_invert_match=bool(self.content_invert_var.get()),
            content_max_mb=max_mb,
            search_in_zip=bool(self.search_in_zip_var.get()),
            search_in_docx=bool(self.search_in_docx_var.get()),
        )
        return cfg, ""

    def set_running_state(self, running, paused=False):
        """Arama durumuna göre Ara / Duraklat / Durdur düğmelerinin etkinliğini günceller."""
        if running:
            self.search_btn.configure(state="disabled")
            self.pause_btn.configure(state="normal", text="▶ Devam Et" if paused else "⏸ Duraklat")
            self.stop_btn.configure(state="normal")
        else:
            self.search_btn.configure(state="normal")
            self.pause_btn.configure(state="disabled", text="⏸ Duraklat")
            self.stop_btn.configure(state="disabled")
