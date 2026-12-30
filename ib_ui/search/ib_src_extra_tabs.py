"""Gelişmiş Arama için 'Dosya İçi Metin & ZIP', 'Şablonlar' sekmeleri ve çoklu Disk/USB kapsam yardımcıları."""

from tkinter import messagebox
import customtkinter as ctk

from ib_core.ib_src_engine import get_local_non_mtp_drives
from ib_core.ib_src_mask_parser import FILE_TYPE_GROUPS, adapt_mask_for_type_group, detect_mask_type_conflict
from ib_ui.explorer.ib_window_utils import attach_tooltip

SEKME_PASIF_RENK = "#4D556C"

_BUILTIN_PREFIX = "⭐ "
_DOC_SEARCH_PREF_KEYS = (
    ("search_in_docx_var", "adv_search_in_docx"),
    ("search_in_udf_var", "adv_search_in_udf"),
    ("search_in_pdf_var", "adv_search_in_pdf"),
)

BUILTIN_SEARCH_PRESETS = {
    "Son 7 Günde Değişen Python Dosyaları": {
        "include_mask": "*.py",
        "file_type_group": "code",
        "date_preset": "Son 7 Gün",
        "target_kind": "Yalnızca Dosyalar",
    },
    "100 MB Üzeri Büyük Dosyalar": {
        "include_mask": "*.*",
        "file_type_group": "all",
        "min_size": "100",
        "min_unit": "MB",
        "max_size": "",
        "target_kind": "Yalnızca Dosyalar",
    },
    "Boş Klasörler ve 0 Byte Dosyalar": {
        "include_mask": "*.*",
        "file_type_group": "all",
        "target_kind": "Boş Klasör & 0 B Dosyalar",
    },
    "Son 30 Günün Belgeleri": {
        "include_mask": "*.*",
        "file_type_group": "document",
        "date_preset": "Son 30 Gün",
        "target_kind": "Yalnızca Dosyalar",
    },
}


class SearchExtraTabsMixin:
    """SearchFiltersPanel için içerik arama, ZIP içi tarama, şablonlar ve çoklu sürücü seçimi Mixin'i."""

    def _read_doc_search_pref(self, setting_key, default=True):
        """Veritabanından belge içi arama onay kutusu tercihini okur."""
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "get_setting"):
            return bool(default)
        raw = db.get_setting(setting_key, "1" if default else "0")
        return str(raw).strip().lower() not in ("0", "false", "no", "off")

    def _save_doc_search_pref(self, setting_key, var):
        """Belge içi arama onay kutusu değişikliğini veritabanına kaydeder."""
        if getattr(self, "_loading_doc_search_prefs", False) or getattr(self, "_applying_preset_state", False):
            return
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "set_setting"):
            return
        db.set_setting(setting_key, "1" if var.get() else "0")

    def save_doc_search_prefs(self):
        """DOCX, UDF ve PDF içi arama onay kutularının güncel konumlarını veritabanına kaydeder."""
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "set_setting"):
            return
        for attr_name, setting_key in _DOC_SEARCH_PREF_KEYS:
            var = getattr(self, attr_name, None)
            if var is not None:
                db.set_setting(setting_key, "1" if var.get() else "0")

    def _init_extra_vars(self):
        """Dosya içi metin arama, ZIP tarama ve şablon seçimi değişkenlerini başlatır."""
        self.content_query_var = ctk.StringVar(value="")
        self.content_case_var = ctk.BooleanVar(value=False)
        self.content_whole_word_var = ctk.BooleanVar(value=False)
        self.content_invert_var = ctk.BooleanVar(value=False)
        self.content_max_mb_var = ctk.StringVar(value="40")
        self.search_in_zip_var = ctk.BooleanVar(value=False)
        self._loading_doc_search_prefs = True
        try:
            self.search_in_docx_var = ctk.BooleanVar(value=self._read_doc_search_pref("adv_search_in_docx", True))
            self.search_in_udf_var = ctk.BooleanVar(value=self._read_doc_search_pref("adv_search_in_udf", True))
            self.search_in_pdf_var = ctk.BooleanVar(value=self._read_doc_search_pref("adv_search_in_pdf", True))
        finally:
            self._loading_doc_search_prefs = False
        def _make_doc_pref_trace(sk, v):
            """Belirli bir belge içi arama değişkeni için kayıt geri çağırısı üretir."""
            def _on_change(*_args):
                """Değişken güncellendiğinde yeni tercihi veritabanına yazar."""
                self._save_doc_search_pref(sk, v)
            return _on_change

        for attr_name, setting_key in _DOC_SEARCH_PREF_KEYS:
            var = getattr(self, attr_name)
            var.trace_add("write", _make_doc_pref_trace(setting_key, var))
        self.preset_var = ctk.StringVar(value="")
        self._preset_display_map = {}
        self._loaded_preset_state = None
        self._loaded_preset_name = ""
        self._applying_preset_state = False
        self._target_auto_switched_for_folder = False

    def _build_content_zip_tab(self, tab_frame):
        """'Dosya İçi Metin & ZIP' sekmesinin giriş kutularını ve seçeneklerini oluşturur."""
        r1 = ctk.CTkFrame(tab_frame, fg_color="transparent")
        r1.pack(fill="x", padx=4, pady=(2, 4))

        ctk.CTkLabel(r1, text="İçerik Metni:").pack(side="left", padx=(0, 6))
        self.content_entry = ctk.CTkEntry(
            r1,
            textvariable=self.content_query_var,
            width=400,
            height=28,
            placeholder_text="Kelime veya mantıksal ifade (önceki AND hariç)...",
        )
        self.content_entry.pack(side="left",  padx=(0, 10))
        attach_tooltip(
            self.content_entry,
            "Dosya İçi Metin (Grep) ve Mantıksal Arama",
            "Word (.docx), UDF (.udf), metin/kod ve .zip içi dosyalarda AND / OR / NOT, parantez (...) ve tırnaklı \"tam ifade\" arar (farklı paragraflar arası çalışır).",
            example="(önceki OR sonraki) AND NOT taslak",
        )

        CHKBOX_WIDTH = 60
        ctk.CTkLabel(r1, text="Maks MB:").pack(side="left", padx=(0, 4))
        ctk.CTkEntry(r1, textvariable=self.content_max_mb_var, width=54, height=28, justify="center").pack(side="left", padx=(10, 20))
        
        self.zip_search_chk = ctk.CTkCheckBox(r1, text=".zip", variable=self.search_in_zip_var, width=CHKBOX_WIDTH)
        self.zip_search_chk.pack(side="left", padx=(50, 0))
        attach_tooltip(
            self.zip_search_chk,
            "ZIP İçi Metin Arama",
            ".zip içindeki dosyalardaki metinleri tarar; bozuk veya şifreli zip dosyalarını güvenli biçimde atlar.",
        )

        self.docx_search_chk = ctk.CTkCheckBox(r1, text=".docx", variable=self.search_in_docx_var, width=CHKBOX_WIDTH)
        self.docx_search_chk.pack(side="left", padx=(8, 0))
        attach_tooltip(
            self.docx_search_chk,
            "Word (.docx) İçi Metin Arama",
            ".docx belgelerindeki paragraf, tablo, üst/alt bilgi metinlerini tarar; bozuk veya şifreli dosyaları güvenli biçimde atlar.",
        )

        self.udf_search_chk = ctk.CTkCheckBox(r1, text=".udf", variable=self.search_in_udf_var, width=CHKBOX_WIDTH)
        self.udf_search_chk.pack(side="left", padx=(8, 0))
        attach_tooltip(
            self.udf_search_chk,
            "UDF (.udf) İçi Metin Arama",
            "UDF (.udf) belgelerinin metnini salt okunur tarar; e-imza bütünlüğüne dokunmaz ve bozuk veyaşifreli dosyaları atlar.",
        )
        
        self.pdf_search_chk = ctk.CTkCheckBox(r1, text=".pdf", variable=self.search_in_pdf_var, width=CHKBOX_WIDTH)
        self.pdf_search_chk.pack(side="left", padx=(8, 0))
        attach_tooltip(
            self.pdf_search_chk,
            "PDF (.pdf) İçi Metin Arama",
            "PDF belgelerinde sayfa bazlı metin/Boolean araması yapar; şifreli veya bozuk dosyaları atlar.",
        )

        r2 = ctk.CTkFrame(tab_frame, fg_color="transparent")
        r2.pack(fill="x", padx=4, pady=(2, 2))
        ctk.CTkCheckBox(r2, text="Aa (Büyük/Küçük)", variable=self.content_case_var, width=136).pack(side="left", padx=(0, 10))
        ctk.CTkCheckBox(r2, text="Tam Kelime (\\b)", variable=self.content_whole_word_var, width=130).pack(side="left", padx=(0, 10))
        ctk.CTkCheckBox(r2, text="Bu metni İÇERMEYENLER (Ters)", variable=self.content_invert_var).pack(side="left")

    def _build_presets_tab(self, tab_frame):
        """'Şablonlar' sekmesinin şablon yükleme, kaydetme ve silme arayüzünü oluşturur."""
        r1 = ctk.CTkFrame(tab_frame, fg_color="transparent")
        r1.pack(fill="x", padx=4, pady=(4, 4))

        ctk.CTkLabel(r1, text="Kayıtlı Şablon:").pack(side="left", padx=(0, 6))
        self.preset_combo = ctk.CTkComboBox(
            r1, variable=self.preset_var, values=[], width=320, height=28, state="readonly"
        )
        self.preset_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.load_preset_btn = ctk.CTkButton(
            r1, text="📂 Yükle", width=86, height=28, fg_color="#1f538d", hover_color="#14375e", command=self.load_selected_preset
        )
        self.load_preset_btn.pack(side="left", padx=3)
        attach_tooltip(
            self.load_preset_btn,
            "Şablonu Yükle",
            "Seçili kayıtlı arama şablonunun tüm filtre ayarlarını uygular.",
        )
        self.save_preset_btn = ctk.CTkButton(
            r1, text="💾 Mevcut Ayarı Kaydet", width=155, height=28, fg_color="#2e7d32", hover_color="#1b5e20", command=self.save_current_as_preset
        )
        self.save_preset_btn.pack(side="left", padx=3)
        attach_tooltip(
            self.save_preset_btn,
            "Mevcut Ayarları Şablon Olarak Kaydet",
            "Geçerli maske, boyut, tarih ve içerik filtrelerini yeniden kullanmak üzere şablon olarak kaydeder.",
        )
        self.delete_preset_btn = ctk.CTkButton(
            r1, text="🗑️ Sil", width=68, height=28, fg_color="#b71c1c", hover_color="#7f0000", command=self.delete_selected_preset
        )
        self.delete_preset_btn.pack(side="left", padx=(3, 0))
        attach_tooltip(
            self.delete_preset_btn,
            "Seçili Şablonu Sil",
            "Seçili kullanıcı şablonunu veritabanından siler (yerleşik ⭐ şablonlar silinemez).",
        )
        self.reset_filters_btn = ctk.CTkButton(
            r1, text="🔄 Filtreleri Sıfırla", width=136, height=28, fg_color="#455a64", hover_color="#37474f", command=self.reset_filters_to_defaults
        )
        self.reset_filters_btn.pack(side="left", padx=(6, 0))
        attach_tooltip(
            self.reset_filters_btn,
            "Filtreleri Açılış Ayarlarına Döndür",
            "Seçili klasörü koruyarak yüklü şablonu ve tüm arama filtrelerini varsayılan başlangıç değerlerine sıfırlar.",
        )

        ctk.CTkLabel(
            tab_frame,
            text="💡 İpucu: '⭐' ile işaretli yerleşik şablonlar silinemez; klasör kutusuna ';' ile birden fazla klasör yazabilirsiniz.",
            font=ctk.CTkFont(size=11),
            text_color="#90a4ae",
            anchor="w",
        ).pack(fill="x", padx=6, pady=(2, 0))

    def _attach_filter_panel_tooltips(self):
        """Arama üst çubuğu, tür çipleri, gelişmiş sekmeler ve boyut kısayol düğmelerine ipucu bağlar."""
        from ib_core.ib_src_mask_parser import FILE_TYPE_GROUPS

        direct_specs = (
            ("search_btn", "Aramayı Başlat / Durdur", "Seçili klasör ve filtre kriterlerine göre aramayı başlatır; tarama sürerken kırmızı 'Durdur' düğmesine dönüşür.", "Enter"),
            ("browse_btn", "Klasör Seç", "Arama yapılacak başlangıç klasörünü klasör seçici penceresinden seçer.", ""),
            ("adv_toggle_btn", "Gelişmiş Filtreler Paneli", "İsim/dışlama, boyut/tarih/öznitelik, dosya içi metin ve şablon filtrelerini açar veya kapatır.", ""),
        )
        for attr_name, title, desc, sc in direct_specs:
            btn = getattr(self, attr_name, None)
            if btn is not None:
                attach_tooltip(btn, title, description=desc, shortcut=sc)

        for g_key, (g_label, g_exts) in FILE_TYPE_GROUPS.items():
            btn = getattr(self, "_type_buttons", {}).get(g_key)
            if btn is None:
                continue
            if g_key == "all":
                desc = "Tüm dosya türlerini aramaya dahil eder."
            else:
                ext_list = list(g_exts)
                sample = ", ".join(ext_list[:10])
                suffix = " ..." if len(ext_list) > 10 else ""
                desc = f"Yalnızca şu uzantıları filtreler: {sample}{suffix}"
            attach_tooltip(btn, f"Tür Filtresi: {g_label}", desc)

        tab_descs = {
            "İsim & Dışlama": "Hariç tutma maskeleri, klasör dışlama, Türkçe duyarsız arama ve hedef türü ayarları.",
            "Boyut, Tarih & Öznitelik": "Dosya boyutu aralığı, değiştirme/oluşturma tarihi ve Gizli/Sistem/Salt Okunur öznitelik filtreleri.",
            "Dosya İçi Metin & ZIP": "Dosya içi metin (Grep/Boolean) araması ile .zip, .docx, .udf ve .pdf içi tarama ayarları.",
            "Şablonlar": "Hazır ve kullanıcı tanımlı arama şablonlarını yükleme, kaydetme, silme ve filtre sıfırlama araçları.",
        }
        for name, desc in tab_descs.items():
            btn = getattr(self, "_adv_tab_buttons", {}).get(name)
            if btn is not None:
                attach_tooltip(btn, name, desc)

        size_descs = {
            "0 B": "Boyut filtresini yalnızca boş (0 bayt) dosyaları bulacak şekilde ayarlar.",
            "< 1 MB": "Boyutu en fazla 1 MB olan küçük dosyaları filtreler.",
            "1–100 MB": "Boyutu 1 MB ile 100 MB arasındaki dosyaları filtreler.",
            "> 100 MB": "Boyutu 100 MB üzerindeki büyük dosyaları filtreler.",
            "> 1 GB": "Boyutu 1 GB üzerindeki çok büyük dosyaları filtreler.",
            "Sıfırla": "En az ve en çok dosya boyutu filtre alanlarını temizler.",
        }
        for lbl, desc in size_descs.items():
            btn = getattr(self, "_size_preset_buttons", {}).get(lbl)
            if btn is not None:
                attach_tooltip(btn, f"Boyut Kısayolu: {lbl}", desc)

    def refresh_presets_dropdown(self):
        """Yerleşik şablonları ve DB'deki kullanıcı şablonlarını açılır kutuya doldurur."""
        if not hasattr(self, "preset_combo"):
            return
        self._preset_display_map = {}
        values = []
        for name, cfg in BUILTIN_SEARCH_PRESETS.items():
            disp = f"{_BUILTIN_PREFIX}{name}"
            self._preset_display_map[disp] = {"name": name, "config": dict(cfg), "builtin": True}
            values.append(disp)

        db = getattr(self.app, "db", None)
        if db is not None and hasattr(db, "get_search_presets"):
            for row in db.get_search_presets():
                pname = str(row.get("preset_name") or "").strip()
                if not pname or pname in BUILTIN_SEARCH_PRESETS:
                    continue
                is_b = bool(row.get("is_builtin"))
                disp = f"{_BUILTIN_PREFIX if is_b else ''}{pname}"
                self._preset_display_map[disp] = {
                    "name": pname,
                    "config": dict(row.get("config") or {}),
                    "builtin": is_b,
                }
                values.append(disp)

        self.preset_combo.configure(values=values)
        if values and self.preset_var.get() not in self._preset_display_map:
            self.preset_var.set(values[0])

    def export_filter_state(self):
        """Mevcut formdaki tüm arama ayarlarını şablon olarak kaydedilebilir sözlüğe dönüştürür."""
        return {
            "include_mask": self.mask_var.get().strip() or "*.*",
            "exclude_mask": self.exclude_mask_var.get().strip(),
            "exclude_folders": self.exclude_folders_var.get().strip(),
            "skip_noise": bool(self.skip_noise_var.get()),
            "include_subfolders": bool(self.include_subfolders_var.get()),
            "file_type_group": self.active_type_group,
            "target_kind": self.target_kind_var.get(),
            "case_sensitive": bool(self.case_sensitive_var.get()),
            "turkish_insensitive": bool(self.turkish_ins_var.get()),
            "auto_contains": bool(self.auto_contains_var.get()),
            "match_full_path": bool(self.match_full_path_var.get()),
            "min_size": self.min_size_var.get().strip(),
            "min_unit": self.min_unit_var.get(),
            "max_size": self.max_size_var.get().strip(),
            "max_unit": self.max_unit_var.get(),
            "date_field": self.date_field_var.get(),
            "date_preset": self.date_preset_var.get(),
            "older_days": self.older_days_var.get().strip(),
            "custom_from": self.custom_from_var.get().strip(),
            "custom_to": self.custom_to_var.get().strip(),
            "attr_hidden": self.attr_hidden_var.get(),
            "attr_system": self.attr_system_var.get(),
            "attr_readonly": self.attr_readonly_var.get(),
            "attr_archive": self.attr_archive_var.get(),
            "content_query": self.content_query_var.get(),
            "content_case": bool(self.content_case_var.get()),
            "content_whole_word": bool(self.content_whole_word_var.get()),
            "content_invert": bool(self.content_invert_var.get()),
            "content_max_mb": self.content_max_mb_var.get().strip() or "20",
            "search_in_zip": bool(self.search_in_zip_var.get()),
            "search_in_docx": bool(self.search_in_docx_var.get()),
            "search_in_udf": bool(self.search_in_udf_var.get()),
            "search_in_pdf": bool(self.search_in_pdf_var.get()),
        }

    def apply_filter_state(self, cfg):
        """Verilen şablon sözlüğündeki tüm filtre değerlerini arayüz kontrollerine uygular."""
        if not isinstance(cfg, dict):
            return
        self._applying_preset_state = True
        try:
            if "folder" in cfg and cfg["folder"]:
                self.folder_var.set(str(cfg["folder"]))
            self.mask_var.set(str(cfg.get("include_mask", "*.*")))
            self.exclude_mask_var.set(str(cfg.get("exclude_mask", "")))
            self.exclude_folders_var.set(str(cfg.get("exclude_folders", "")))
            self.skip_noise_var.set(bool(cfg.get("skip_noise", True)))
            self.include_subfolders_var.set(bool(cfg.get("include_subfolders", True)))
            self.select_type_group(str(cfg.get("file_type_group", "all")))
            self.target_kind_var.set(str(cfg.get("target_kind", "Yalnızca Dosyalar")))
            self.case_sensitive_var.set(bool(cfg.get("case_sensitive", False)))
            self.turkish_ins_var.set(bool(cfg.get("turkish_insensitive", True)))
            self.auto_contains_var.set(bool(cfg.get("auto_contains", True)))
            self.match_full_path_var.set(bool(cfg.get("match_full_path", False)))
            self.min_size_var.set(str(cfg.get("min_size", "")))
            self.min_unit_var.set(str(cfg.get("min_unit", "KB")))
            self.max_size_var.set(str(cfg.get("max_size", "")))
            self.max_unit_var.set(str(cfg.get("max_unit", "MB")))
            self.date_field_var.set(str(cfg.get("date_field", "Değiştirme")))
            dp = str(cfg.get("date_preset", "Tümü"))
            self.date_preset_var.set(dp)
            self._on_date_preset_changed(dp)
            self.older_days_var.set(str(cfg.get("older_days", "30")))
            self.custom_from_var.set(str(cfg.get("custom_from", "")))
            self.custom_to_var.set(str(cfg.get("custom_to", "")))
            self.attr_hidden_var.set(str(cfg.get("attr_hidden", "Fark Etmez")))
            self.attr_system_var.set(str(cfg.get("attr_system", "Fark Etmez")))
            self.attr_readonly_var.set(str(cfg.get("attr_readonly", "Fark Etmez")))
            self.attr_archive_var.set(str(cfg.get("attr_archive", "Fark Etmez")))
            self.content_query_var.set(str(cfg.get("content_query", "")))
            self.content_case_var.set(bool(cfg.get("content_case", False)))
            self.content_whole_word_var.set(bool(cfg.get("content_whole_word", False)))
            self.content_invert_var.set(bool(cfg.get("content_invert", False)))
            self.content_max_mb_var.set(str(cfg.get("content_max_mb", "20")))
            self.search_in_zip_var.set(bool(cfg.get("search_in_zip", False)))
            self.search_in_docx_var.set(bool(cfg.get("search_in_docx", True)))
            self.search_in_udf_var.set(bool(cfg.get("search_in_udf", True)))
            self.search_in_pdf_var.set(bool(cfg.get("search_in_pdf", True)))
        finally:
            self._applying_preset_state = False

    def _attach_preset_dirty_traces(self):
        """Yüklü şablonun sonradan değiştirildiğini algılamak için filtre değişkenlerine izleyici bağlar."""
        tracked_vars = (
            self.mask_var, self.exclude_mask_var, self.exclude_folders_var,
            self.skip_noise_var, self.include_subfolders_var,
            self.target_kind_var,
            self.case_sensitive_var, self.turkish_ins_var, self.auto_contains_var,
            self.match_full_path_var, self.min_size_var, self.min_unit_var,
            self.max_size_var, self.max_unit_var, self.date_field_var,
            self.date_preset_var, self.older_days_var, self.custom_from_var,
            self.custom_to_var, self.attr_hidden_var, self.attr_system_var,
            self.attr_readonly_var, self.attr_archive_var, self.content_query_var,
            self.content_case_var, self.content_whole_word_var,
            self.content_invert_var, self.content_max_mb_var, self.search_in_zip_var,
            self.search_in_docx_var, self.search_in_udf_var, self.search_in_pdf_var,
        )
        for var in tracked_vars:
            var.trace_add("write", lambda *_: self._on_filter_value_changed())

    def _on_filter_value_changed(self):
        """Herhangi bir filtre değiştiğinde yüklü şablon artık birebir geçerli değilse yeşil vurguyu kaldırır."""
        if getattr(self, "_applying_preset_state", False) or self._loaded_preset_state is None:
            return
        if self.export_filter_state() != self._loaded_preset_state:
            self._loaded_preset_state = None
            self._loaded_preset_name = ""
            self._update_preset_tab_highlight()

    def _update_preset_tab_highlight(self):
        """Aktif şablon geçerliyken 'Şablonlar' sekme başlığını yeşil yapar; aksi durumda normal rengine döndürür."""
        btn = getattr(self, "_adv_tab_buttons", {}).get("Şablonlar")
        if btn is None:
            return
        if self._loaded_preset_state is not None:
            btn.configure(
                fg_color="#2e7d32",
                hover_color="#1b5e20",
                font=ctk.CTkFont(size=12, weight="bold"),
            )
            return
        is_sel = getattr(self, "_active_adv_tab", "") == "Şablonlar"
        btn.configure(
            fg_color="#1f538d" if is_sel else SEKME_PASIF_RENK,
            hover_color="#2a67ad",
            font=ctk.CTkFont(size=12, weight="bold" if is_sel else "normal"),
        )

    def reset_filters_to_defaults(self):
        """Seçili klasör yolunu koruyarak tüm arama filtrelerini açılış ayarlarına sıfırlar."""
        self.apply_filter_state({})
        self._loaded_preset_state = None
        self._loaded_preset_name = ""
        self._update_preset_tab_highlight()

    def load_selected_preset(self):
        """Seçili şablonun ayarlarını forma yükler."""
        entry = self._preset_display_map.get(self.preset_var.get())
        if not entry:
            return
        self.apply_filter_state(entry["config"])
        self._loaded_preset_state = self.export_filter_state()
        self._loaded_preset_name = entry["name"]
        self._update_preset_tab_highlight()

    def save_current_as_preset(self):
        """Mevcut arama ayarlarını kullanıcıdan isim alarak veritabanına şablon olarak kaydeder."""
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "save_search_preset"):
            return
        name = None
        if hasattr(self.app, "_ask_text_input"):
            name = self.app._ask_text_input("💾 Şablon Kaydet", "Arama şablonuna bir isim verin:")
        if not name or not name.strip():
            return
        clean = name.strip()
        if clean in BUILTIN_SEARCH_PRESETS:
            messagebox.showwarning("İsim Ayrılmış", "Yerleşik şablon adları üzerine yazılamaz.", parent=self.winfo_toplevel())
            return
        state = self.export_filter_state()
        db.save_search_preset(clean, state, is_builtin=False)
        self.refresh_presets_dropdown()
        self.preset_var.set(clean)
        self._loaded_preset_state = state
        self._loaded_preset_name = clean
        self._update_preset_tab_highlight()

    def delete_selected_preset(self):
        """Seçili kullanıcı şablonunu veritabanından siler (yerleşik şablonlar korunur)."""
        entry = self._preset_display_map.get(self.preset_var.get())
        if not entry:
            return
        if entry.get("builtin"):
            messagebox.showinfo("Bilgi", "Yerleşik varsayılan şablonlar silinemez.", parent=self.winfo_toplevel())
            return
        db = getattr(self.app, "db", None)
        if db is not None and hasattr(db, "delete_search_preset"):
            db.delete_search_preset(entry["name"])
            if self._loaded_preset_name == entry["name"]:
                self._loaded_preset_state = None
                self._loaded_preset_name = ""
                self._update_preset_tab_highlight()
            self.refresh_presets_dropdown()

    def _fill_scope_drives(self, target_type):
        """MTP hariç tüm yerel DISK veya takılı USB sürücü yollarını ';' ile birleştirip klasör kutusuna yazar."""
        drives = get_local_non_mtp_drives(getattr(self.app, "device_list", []))
        paths = [d["path"] for d in drives if d.get("type") == target_type and d.get("path")]
        if not paths:
            lbl = "yerel disk" if target_type == "DISK" else "takılı USB sürücüsü"
            messagebox.showinfo("Sürücü Bulunamadı", f"Erişilebilir bir {lbl} bulunamadı.", parent=self.winfo_toplevel())
            return
        self.folder_var.set("; ".join(paths))
        self.mtp_banner.pack_forget()

    def _resolve_type_group_change(self, group_key):
        """Tür çipi seçildiğinde çelişen uzantı maskesini veya hedef türünü otomatik düzeltip bilgi notu üretir."""
        if getattr(self, "_applying_preset_state", False):
            return ""
        notes = []

        if group_key == "folder" and self.target_kind_var.get() == "Yalnızca Dosyalar":
            self.target_kind_var.set("Yalnızca Klasörler")
            self._target_auto_switched_for_folder = True
            notes.append("hedef 'Yalnızca Klasörler' yapıldı")
        elif (
            group_key == "all"
            and getattr(self, "_target_auto_switched_for_folder", False)
            and self.target_kind_var.get() == "Yalnızca Klasörler"
        ):
            self.target_kind_var.set("Yalnızca Dosyalar")
            self._target_auto_switched_for_folder = False
            notes.append("hedef 'Yalnızca Dosyalar' yapıldı")
        elif group_key not in ("all", "folder") and self.target_kind_var.get() == "Yalnızca Klasörler":
            self.target_kind_var.set("Yalnızca Dosyalar")
            self._target_auto_switched_for_folder = False
            notes.append("hedef 'Yalnızca Dosyalar' yapıldı")

        cur_mask = str(self.mask_var.get() or "").strip() or "*.*"
        eff_target = "folders" if group_key == "folder" else "files"
        conflict = detect_mask_type_conflict(
            cur_mask,
            file_type_group=group_key,
            target_kind=eff_target,
            use_regex=False,
            auto_contains=bool(self.auto_contains_var.get()),
        )
        if conflict is not None and conflict["kind"] in ("mask_ext", "folder_ext"):
            adapted = adapt_mask_for_type_group(
                cur_mask,
                file_type_group=group_key,
                use_regex=False,
                auto_contains=bool(self.auto_contains_var.get()),
            )
            self.mask_var.set(adapted)
            notes.append(f"çelişen '{cur_mask}' maskesi '{adapted}' yapıldı")

        if notes:
            group_label = FILE_TYPE_GROUPS.get(group_key, (group_key, frozenset()))[0]
            notice = f"ℹ️ '{group_label}' türü seçildi: {', '.join(notes)}."
            cb = getattr(self, "_on_filter_notice", None)
            if callable(cb):
                cb(notice)
            return notice
        return ""

    def _delete_mask_history_value(self, value, delete_method_name, refresh_fn, var, default_value="", protected_values=()):
        """Seçili maske değerini geçmiş veritabanından siler, listeyi yeniler ve kutuyu varsayılana döndürür."""
        prev_menu = getattr(self, "_history_ctx_menu", None)
        if prev_menu is not None:
            self._history_ctx_menu = None
            try:
                prev_menu.unpost()
            except Exception:
                pass
        clean = str(value or "").strip()
        if not clean or clean in protected_values:
            return False
        db = getattr(self.app, "db", None)
        del_fn = getattr(db, delete_method_name, None) if db is not None else None
        deleted = bool(del_fn(clean)) if callable(del_fn) else False
        if callable(refresh_fn):
            refresh_fn()
        if var is not None and str(var.get() or "").strip() == clean:
            var.set(default_value)
        return deleted

    def _show_mask_history_context_menu(self, event, delete_method_name, refresh_fn, var, default_value="", protected_values=()):
        """Combobox üzerindeki seçili geçmiş değerini silmek için sağ tık bağlam menüsünü açar."""
        prev_menu = getattr(self, "_history_ctx_menu", None)
        if prev_menu is not None:
            self._history_ctx_menu = None
            try:
                prev_menu.unpost()
            except Exception:
                pass
        val = str(var.get() or "").strip() if var is not None else ""
        if not val or val in protected_values:
            return None
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = get_menu_manager()
        register_subscreens_catalog(mgr.catalog)
        ctx = MenuContext(
            extra={
                "value": val,
                "on_delete": lambda v=val: self._delete_mask_history_value(
                    v, delete_method_name, refresh_fn, var, default_value=default_value, protected_values=protected_values
                ),
            }
        )
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "advanced_search", "mask_history_ctx", ctx=ctx, theme_dict=get_theme()
        )
        if menu is None:
            return None
        self._history_ctx_menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return menu

    def _bind_mask_history_context_menu(self, combo, delete_method_name, refresh_fn, var, default_value="", protected_values=()):
        """Maske veya Hariç Tut combobox'ına ortak sağ tık geçmiş silme menüsünü tekil olarak bağlar."""
        if combo is None:
            return

        def _handler(e):
            self._show_mask_history_context_menu(
                e, delete_method_name, refresh_fn, var, default_value=default_value, protected_values=protected_values
            )
            return "break"

        combo.bind("<Button-3>", _handler)
