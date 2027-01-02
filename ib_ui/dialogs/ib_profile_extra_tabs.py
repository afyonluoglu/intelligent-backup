import os
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk
from ib_ui.dialogs.ib_python_rule_dialog import PythonRuleEditorDialog
from ib_core.ib_template_engine import TemplateEngine, DEFAULT_PYTHON_RULE_CODE
from ib_ui.dialogs.ib_template_help_dialog import TemplateHelpDialog


class ProfileExtraTabsMixin:
    """Profil penceresinin Dinamik Hedef, Versiyonlama sekmelerini ve Profil Kopyalama diyalogunu yöneten Mixin."""

    def _build_templates_tab(self, parent):
        """3. Sekme: Dinamik Hedef Şablonu, Çok Satırlı Python Editörü, Canlı Önizleme ve Yardım."""
        opts = getattr(self, "profile_options", {}) or {}
        self._python_rule_code = opts.get("python_rule_code", "") or DEFAULT_PYTHON_RULE_CODE

        tmpl_card = ctk.CTkFrame(parent)
        tmpl_card.pack(fill="x", padx=8, pady=(8, 6))

        hdr = ctk.CTkFrame(tmpl_card, fg_color="transparent")
        hdr.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(
            hdr, text="🧩 Hedef Klasör Dinamik Şablonu", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left")
        ctk.CTkButton(
            hdr, text="❓ Şablon ve Python Yardımı", width=200, fg_color="#37474f",
            hover_color="#455a64", command=self.open_template_help_dialog
        ).pack(side="right")

        mode_row = ctk.CTkFrame(tmpl_card, fg_color="transparent")
        mode_row.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(mode_row, text="Mod:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(0, 10))
        self.template_mode_var = ctk.StringVar(value=opts.get("template_mode", "off"))
        for val, lbl in (
            ("off", "Kapalı (Kaynak Yapısını Koru)"),
            ("tokens", "Değişken Şablonu"),
            ("python", "Python Kodu"),
        ):
            ctk.CTkRadioButton(
                mode_row, text=lbl, variable=self.template_mode_var, value=val,
                font=ctk.CTkFont(size=12), command=self._on_template_inputs_changed
            ).pack(side="left", padx=(0, 16))

        tok_row = ctk.CTkFrame(tmpl_card, fg_color="transparent")
        tok_row.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(tok_row, text="Şablon:", font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 8))
        self.template_pattern_entry = ctk.CTkEntry(
            tok_row, placeholder_text="Örn: {DEVICE}\\{YYYY}\\{YYYY-MM}\\{CATEGORY}", font=ctk.CTkFont(size=13)
        )
        self.template_pattern_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if opts.get("template_pattern"):
            self.template_pattern_entry.insert(0, str(opts["template_pattern"]))
        self.template_pattern_entry.bind("<KeyRelease>", lambda _e: self._on_template_inputs_changed())

        ctk.CTkButton(
            tok_row, text="🐍 Python Kodu Yaz / Test Et...", width=215, fg_color="#1f538d",
            hover_color="#14375e", command=self.open_python_rule_editor
        ).pack(side="right")

        quick_row = ctk.CTkFrame(tmpl_card, fg_color="transparent")
        quick_row.pack(fill="x", padx=14, pady=(2, 6))
        ctk.CTkLabel(quick_row, text="Hızlı Ekle:", font=ctk.CTkFont(size=12), text_color="#b0bec5").pack(side="left", padx=(0, 6))
        for tok in ("{YYYY}", "{MM}", "{YYYY-MM}", "{DEVICE}", "{USB_NAME}", "{USB_SERIAL}", "{CATEGORY}", "{EXT}", "{SIZE_BUCKET}", "{REL_PATH}"):
            ctk.CTkButton(
                quick_row, text=tok, width=68, height=24, fg_color="#2c3e50", hover_color="#3b5166",
                font=ctk.CTkFont(size=11), command=lambda t=tok: self._insert_template_token(t)
            ).pack(side="left", padx=2)

        prev_box = ctk.CTkFrame(tmpl_card, fg_color="#1e242b")
        prev_box.pack(fill="x", padx=14, pady=(4, 12))
        self.template_preview_label = ctk.CTkLabel(
            prev_box, text="Önizleme...", font=ctk.CTkFont(family="Consolas", size=12),
            anchor="w", justify="left", wraplength=920
        )
        self.template_preview_label.pack(fill="x", padx=10, pady=8)

        retry_card = ctk.CTkFrame(parent)
        retry_card.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            retry_card,
            text="🔁 Bozuk / Kilitli Dosya Yönetimi (Yeniden Deneme)",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            retry_card, text="Tekrar Deneme Sayısı (0–10):", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=0, sticky="w", padx=14, pady=(4, 12))
        self.retry_count_entry = ctk.CTkEntry(retry_card, width=90, font=ctk.CTkFont(size=13))
        self.retry_count_entry.grid(row=1, column=1, sticky="w", padx=(6, 24), pady=(4, 12))
        self.retry_count_entry.insert(0, str(opts.get("retry_count", 2)))

        ctk.CTkLabel(
            retry_card, text="Denemeler Arası Bekleme (sn):", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=2, sticky="w", padx=6, pady=(4, 12))
        self.retry_delay_entry = ctk.CTkEntry(retry_card, width=90, font=ctk.CTkFont(size=13))
        self.retry_delay_entry.grid(row=1, column=3, sticky="w", padx=(6, 14), pady=(4, 12))
        self.retry_delay_entry.insert(0, str(opts.get("retry_delay_sec", 2)))

        for r_ent in (self.retry_count_entry, self.retry_delay_entry):
            r_ent.bind("<KeyRelease>", lambda _e: self._refresh_all_control_states())
            r_ent.bind("<FocusOut>", lambda _e: self._refresh_all_control_states())

        self._update_template_preview()

    def _build_versioning_tab(self, parent):
        """4. Sekme: Profil Bazlı Dosya Versiyonlama ve Saklama Politikası (Retention Policy) ayarlarını oluşturur."""
        opts = getattr(self, "profile_options", {}) or {}

        enable_card = ctk.CTkFrame(parent)
        enable_card.pack(fill="x", padx=8, pady=(8, 6))
        ctk.CTkLabel(
            enable_card,
            text="⏪ Profil Bazlı Dosya Versiyonlama ('_ib_versions' Klasörü)",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=14, pady=(10, 4))

        self.versioning_enabled_var = ctk.BooleanVar(value=bool(opts.get("versioning_enabled", True)))
        ctk.CTkCheckBox(
            enable_card,
            text="Değişen (Güncellenen) dosyaların önceki şekillerini hedef klasördeki '_ib_versions' altında muhafaza et",
            variable=self.versioning_enabled_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._refresh_all_control_states
        ).pack(anchor="w", padx=16, pady=(4, 6))

        self.version_protect_deleted_var = ctk.BooleanVar(value=bool(opts.get("version_protect_deleted", False)))
        self.version_protect_deleted_chk = ctk.CTkCheckBox(
            enable_card,
            text="Kaynakta silinen dosyaları hedeften tespit et ve '_ib_versions' altına 'Silinen (DELETED)' sürüm olarak taşı",
            variable=self.version_protect_deleted_var,
            font=ctk.CTkFont(size=12),
            command=self._refresh_all_control_states
        )
        self.version_protect_deleted_chk.pack(anchor="w", padx=32, pady=(0, 6))

        raw_scope = str(opts.get("version_protect_deleted_scope") or "all").strip().lower()
        self.version_protect_deleted_scope_var = ctk.StringVar(
            value="selected" if raw_scope == "selected" else "all"
        )
        self._version_protect_deleted_rules = self._dedupe_rule_names(
            opts.get("version_protect_deleted_rules") or []
        )

        scope_box = ctk.CTkFrame(enable_card, fg_color="transparent")
        scope_box.pack(fill="x", padx=(52, 16), pady=(0, 10))
        scope_row = ctk.CTkFrame(scope_box, fg_color="transparent")
        scope_row.pack(fill="x")

        self.version_scope_all_rb = ctk.CTkRadioButton(
            scope_row,
            text="Tüm kurallar için uygula",
            variable=self.version_protect_deleted_scope_var,
            value="all",
            font=ctk.CTkFont(size=12),
            command=self._on_deleted_scope_changed,
        )
        self.version_scope_all_rb.pack(side="left", padx=(0, 16))

        self.version_scope_selected_rb = ctk.CTkRadioButton(
            scope_row,
            text="Yalnızca seçilen kurallar için uygula",
            variable=self.version_protect_deleted_scope_var,
            value="selected",
            font=ctk.CTkFont(size=12),
            command=self._on_deleted_scope_changed,
        )
        self.version_scope_selected_rb.pack(side="left", padx=(0, 12))

        self.version_select_rules_btn = ctk.CTkButton(
            scope_row,
            text="📋 Kuralları Seç...",
            width=145,
            height=28,
            fg_color="#1f538d",
            hover_color="#14375e",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.open_deleted_rules_picker_dialog,
        )
        self.version_select_rules_btn.pack(side="left")

        self.version_selected_rules_summary_lbl = ctk.CTkLabel(
            scope_box,
            text="",
            font=ctk.CTkFont(size=12),
            anchor="w",
            justify="left",
            wraplength=880,
        )
        self.version_selected_rules_summary_lbl.pack(fill="x", pady=(4, 0))

        ret_card = ctk.CTkFrame(parent)
        ret_card.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            ret_card,
            text="📅 Sürüm Sayısı ve Süre Bazlı Saklama Politikası (Retention Policy)",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            ret_card, text="Dosya Başına Maksimum Sürüm Sayısı:", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=0, sticky="w", padx=14, pady=(4, 12))
        self.version_max_count_entry = ctk.CTkEntry(
            ret_card, placeholder_text="Örn: 10 (Boş = Sınırsız)", width=190, font=ctk.CTkFont(size=13)
        )
        self.version_max_count_entry.grid(row=1, column=1, sticky="w", padx=(6, 24), pady=(4, 12))
        if opts.get("version_max_count"):
            self.version_max_count_entry.insert(0, str(opts["version_max_count"]))

        ctk.CTkLabel(
            ret_card, text="Maksimum Saklama Süresi (Gün):", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=2, sticky="w", padx=8, pady=(4, 12))
        self.version_retention_days_entry = ctk.CTkEntry(
            ret_card, placeholder_text="Örn: 90 (Boş = Sınırsız)", width=190, font=ctk.CTkFont(size=13)
        )
        self.version_retention_days_entry.grid(row=1, column=3, sticky="w", padx=(6, 14), pady=(4, 8))
        if opts.get("version_retention_days"):
            self.version_retention_days_entry.insert(0, str(opts["version_retention_days"]))

        ctk.CTkLabel(
            ret_card, text="Silinen Dosya Saklama Süresi (Gün):", font=ctk.CTkFont(size=13)
        ).grid(row=2, column=0, sticky="w", padx=14, pady=(0, 12))
        self.version_deleted_retention_days_entry = ctk.CTkEntry(
            ret_card, placeholder_text="Örn: 180 (Boş = Genel süre)", width=190, font=ctk.CTkFont(size=13)
        )
        self.version_deleted_retention_days_entry.grid(row=2, column=1, sticky="w", padx=(6, 24), pady=(0, 12))
        if opts.get("version_deleted_retention_days"):
            self.version_deleted_retention_days_entry.insert(0, str(opts["version_deleted_retention_days"]))

        quota_card = ctk.CTkFrame(parent)
        quota_card.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            quota_card,
            text="📦 Dosya Boyutu Sınırı ve Toplam Versiyon Klasörü Kotası",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            quota_card, text="Maks. Tekil Dosya Boyutu (MB):", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=0, sticky="w", padx=14, pady=(4, 12))
        self.version_max_file_mb_entry = ctk.CTkEntry(
            quota_card, placeholder_text="Örn: 500 (Boş = Sınır yok)", width=190, font=ctk.CTkFont(size=13)
        )
        self.version_max_file_mb_entry.grid(row=1, column=1, sticky="w", padx=(6, 24), pady=(4, 12))
        if opts.get("version_max_file_mb") is not None:
            self.version_max_file_mb_entry.insert(0, str(opts["version_max_file_mb"]))

        ctk.CTkLabel(
            quota_card, text="Maks. Versiyon Klasörü Kotası (GB):", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=2, sticky="w", padx=8, pady=(4, 12))
        self.version_max_quota_gb_entry = ctk.CTkEntry(
            quota_card, placeholder_text="Örn: 10 (Boş = Sınır yok)", width=190, font=ctk.CTkFont(size=13)
        )
        self.version_max_quota_gb_entry.grid(row=1, column=3, sticky="w", padx=(6, 14), pady=(4, 12))
        if opts.get("version_max_quota_gb") is not None:
            self.version_max_quota_gb_entry.insert(0, str(opts["version_max_quota_gb"]))

        info_box = ctk.CTkFrame(parent, fg_color="#1e242b")
        info_box.pack(fill="x", padx=8, pady=(6, 6))
        ctk.CTkLabel(
            info_box,
            text=(
                "ℹ️ Nasıl Çalışır?\n"
                "• Yedekleme sırasında güncellenen dosyaların eski halleri kuralın hedef klasörü içindeki görünür '_ib_versions' klasörüne taşınır.\n"
                "• Yukarıdaki sınırları doldurursanız her yedekleme sonunda fazla veya süresi dolmuş eski sürümler otomatik temizlenir.\n"
                "• Ana ekrandaki '⏪ Geri Dön' butonundan tüm sürümleri çevrimdışı inceleyebilir ve istediğiniz tarihten öncesini silebilirsiniz."
            ),
            font=ctk.CTkFont(size=13),
            text_color="#b0bec5",
            justify="left",
            anchor="w"
        ).pack(fill="x", padx=14, pady=10)

        for v_ent in (
            self.version_max_count_entry,
            self.version_retention_days_entry,
            self.version_deleted_retention_days_entry,
            self.version_max_file_mb_entry,
            self.version_max_quota_gb_entry,
        ):
            v_ent.bind("<KeyRelease>", lambda _e: self._refresh_all_control_states())
            v_ent.bind("<FocusOut>", lambda _e: self._refresh_all_control_states())

    def _insert_template_token(self, token):
        """Seçili şablon token'ını şablon giriş kutusunun sonuna ekler."""
        cur = self.template_pattern_entry.get().strip()
        new_val = f"{cur}\\{token}" if cur and not cur.endswith(("\\", "/")) else f"{cur}{token}"
        self.template_pattern_entry.delete(0, "end")
        self.template_pattern_entry.insert(0, new_val)
        if self.template_mode_var.get() == "off":
            self.template_mode_var.set("tokens")
        self._on_template_inputs_changed()

    def _on_template_inputs_changed(self):
        """Şablon modu veya metni değiştiğinde önizlemeyi ve form durumunu günceller."""
        self._update_template_preview()
        self._refresh_all_control_states()

    def _update_template_preview(self):
        """Örnek dosya üzerinden dinamik hedef klasör canlı önizlemesini günceller."""
        if not hasattr(self, "template_preview_label"):
            return
        mode = self.template_mode_var.get()
        if mode == "off":
            self.template_preview_label.configure(
                text="ℹ️ Mod: Kapalı — Dosyalar kaynaktaki alt klasör yapısıyla birebir kopyalanır.",
                text_color="#b0bec5"
            )
            return

        dev_name, dev_type = self.extract_selected_device_info()
        sample_ctx = TemplateEngine.build_context(
            file_name="IMG_20261116_142011.jpg",
            size_bytes=int(4.25 * 1024 * 1024),
            dt=datetime(2026, 11, 16, 14, 20),
            device=dev_name or "Galaxy S26 Ultra",
            device_type=dev_type,
            profile=self.profile_name_entry.get().strip() or "Profil",
            src_folder="Camera",
            rel_path="DCIM\\Camera\\IMG_20261116_142011.jpg",
        )
        try:
            if mode == "tokens":
                pat = self.template_pattern_entry.get().strip()
                if not pat:
                    self.template_preview_label.configure(
                        text="⚠️ Değişken şablonu boş — lütfen yukarıya bir şablon girin veya 'Hızlı Ekle' kullanın.",
                        text_color="#ffcc80"
                    )
                    return
                sub = TemplateEngine.render_tokens(pat, sample_ctx)
            else:
                if not getattr(self, "_allow_python_rule_preview", False):
                    self.template_preview_label.configure(
                        text="🔒 Python kuralı güvenlik gereği otomatik çalıştırılmadı — test etmek için '🐍 Python Kuralını Düzenle & Test Et' düğmesini kullanın.",
                        text_color="#ffcc80"
                    )
                    return
                comp = TemplateEngine.compile_python_rule(self._python_rule_code)
                sub, _ = TemplateEngine.run_python_rule(comp, sample_ctx, capture_output=False)
            full_ex = f"<Hedef Klasör>\\{sub}\\IMG_20261116_142011.jpg" if sub else "<Hedef Klasör>\\IMG_20261116_142011.jpg"
            self.template_preview_label.configure(
                text=f"✅ Canlı Önizleme (Örnek Dosya: IMG_20261116_142011.jpg, 4.25 MB):\n{full_ex}",
                text_color="#7BE4FC"
            )
        except Exception as exc:
            self.template_preview_label.configure(
                text=f"❌ Şablon / Python Hatası: {exc}",
                text_color="#ef9a9a"
            )

    def open_python_rule_editor(self):
        """Çok satırlı Python kural editörünü ve canlı test penceresini açar."""
        def _on_apply(new_code):
            self._python_rule_code = new_code
            self._allow_python_rule_preview = True
            self.template_mode_var.set("python")
            self._on_template_inputs_changed()

        PythonRuleEditorDialog(self, initial_code=self._python_rule_code, on_apply_callback=_on_apply)

    def open_template_help_dialog(self):
        """Dinamik değişkenler ve Python kuralı yardım penceresini açar."""
        TemplateHelpDialog(self)

    def open_clone_profile_dialog(self):
        """Mevcut profili yeni bir ad ve yeni hedef kök klasörle kopyalayıp kaydeder."""
        if not self.rules:
            messagebox.showwarning("Kural Yok", "Kopyalamak için profilde en az bir kural olmalıdır.", parent=self)
            return

        dlg = ctk.CTkToplevel(self)
        dlg.title("📋 Profili Kopyala (Hedef Diski Değiştir)")
        dlg.geometry("540x240")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        base_name = self.profile_name_entry.get().strip() or "Profil"
        ctk.CTkLabel(dlg, text="Yeni Profil Adı:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=16, pady=(14, 4))
        name_ent = ctk.CTkEntry(dlg, width=480, font=ctk.CTkFont(size=13))
        name_ent.pack(fill="x", padx=16, pady=(0, 10))
        name_ent.insert(0, f"{base_name} (Kopya)")

        ctk.CTkLabel(
            dlg, text="Yeni Hedef Sürücü / Kök Klasör (Opsiyonel — Örn: E:\\Yedekler):",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=16, pady=(2, 4))
        tgt_row = ctk.CTkFrame(dlg, fg_color="transparent")
        tgt_row.pack(fill="x", padx=16, pady=(0, 14))
        tgt_ent = ctk.CTkEntry(tgt_row, placeholder_text="Boş bırakılırsa mevcut hedef yollar korunur", font=ctk.CTkFont(size=13))
        tgt_ent.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def _pick_root():
            chosen = filedialog.askdirectory(title="Yeni Hedef Kök Klasörü Seçin", parent=dlg)
            if chosen:
                tgt_ent.delete(0, "end")
                tgt_ent.insert(0, os.path.normpath(chosen))

        ctk.CTkButton(tgt_row, text="📂 Gözat", width=90, command=_pick_root).pack(side="right")

        def _do_clone():
            new_name = name_ent.get().strip()
            if not new_name:
                messagebox.showwarning("Eksik Bilgi", "Lütfen yeni profil adı girin.", parent=dlg)
                return
            if self.db.get_profile_by_name(new_name):
                messagebox.showwarning("Mevcut Profil", f"'{new_name}' adında bir profil zaten var.", parent=dlg)
                return
            new_root = tgt_ent.get().strip()
            cloned_rules = []
            for r in self.rules:
                rc = dict(r)
                if new_root:
                    old_tgt = os.path.normpath(rc.get("target_dir", ""))
                    _, tail = os.path.splitdrive(old_tgt)
                    tail_clean = tail.lstrip("\\/")
                    rc["target_dir"] = os.path.normpath(os.path.join(new_root, tail_clean)) if tail_clean else os.path.normpath(new_root)
                cloned_rules.append(rc)
            dev_name, dev_type = self.extract_selected_device_info()
            self.db.save_profile(
                new_name, cloned_rules, original_name=None,
                device_name=dev_name, device_type=dev_type, options=self.collect_profile_options()
            )
            if self.on_saved_callback:
                self.on_saved_callback(new_name)
            dlg.destroy()
            messagebox.showinfo("Kopyalandı", f"'{new_name}' profili başarıyla oluşturuldu.", parent=self)

        btn_bar = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(btn_bar, text="✅ Kopyala ve Oluştur", fg_color="#2e7d32", width=165, command=_do_clone).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_bar, text="İptal", fg_color="#555555", width=90, command=dlg.destroy).pack(side="right")

    @staticmethod
    def _dedupe_rule_names(names):
        """Kural adları listesini boşlukları temizleyip büyük/küçük harf duyarsız tekilleştirerek döndürür."""
        result = []
        seen = set()
        for raw in (names or []):
            clean = str(raw or "").strip()
            key = clean.lower()
            if clean and key not in seen:
                seen.add(key)
                result.append(clean)
        return result

    def _get_effective_deleted_protected_rules(self):
        """Profildeki mevcut kurallar arasında silinen dosya korumasına seçili olanların güncel ad listesini döndürür."""
        selected_lower = {
            str(n or "").strip().lower()
            for n in (getattr(self, "_version_protect_deleted_rules", []) or [])
            if str(n or "").strip()
        }
        matched = []
        for rule in getattr(self, "rules", []) or []:
            r_name = str(rule.get("rule_name") or "").strip()
            if r_name and r_name.lower() in selected_lower:
                matched.append(r_name)
        return matched

    def _apply_deleted_scope_options(self, opts):
        """Profil seçenek sözlüğüne silinen dosya koruması kapsamını ve seçili kural listesini kopyalayarak yazar."""
        if not hasattr(self, "version_protect_deleted_scope_var"):
            return
        raw_scope = str(self.version_protect_deleted_scope_var.get() or "all").strip().lower()
        opts["version_protect_deleted_scope"] = "selected" if raw_scope == "selected" else "all"
        opts["version_protect_deleted_rules"] = list(self._get_effective_deleted_protected_rules())

    def _sync_deleted_rule_rename(self, old_name, new_name):
        """Bir kural yeniden adlandırıldığında silinen koruma seçili listesini yeni adla eşleştirir."""
        old_key = str(old_name or "").strip().lower()
        clean_new = str(new_name or "").strip()
        if not old_key or not clean_new:
            return
        current = list(getattr(self, "_version_protect_deleted_rules", []) or [])
        updated = [clean_new if str(n or "").strip().lower() == old_key else n for n in current]
        self._version_protect_deleted_rules = self._dedupe_rule_names(updated)

    def _sync_deleted_rule_remove(self, rule_name):
        """Bir kural silindiğinde adını silinen koruma seçili listesinden kaldırır."""
        rem_key = str(rule_name or "").strip().lower()
        if not rem_key:
            return
        current = list(getattr(self, "_version_protect_deleted_rules", []) or [])
        self._version_protect_deleted_rules = [
            n for n in current if str(n or "").strip().lower() != rem_key
        ]

    def _format_rule_deleted_badge(self, rule):
        """Kurallar tablosundaki 'Silinen' sütunu için kural bazlı koruma rozeti döndürür."""
        if not hasattr(self, "versioning_enabled_var") or not hasattr(self, "version_protect_deleted_var"):
            return "-"
        if not (bool(self.versioning_enabled_var.get()) and bool(self.version_protect_deleted_var.get())):
            return "-"
        scope = str(
            self.version_protect_deleted_scope_var.get()
            if hasattr(self, "version_protect_deleted_scope_var")
            else "all"
        ).strip().lower()
        if scope != "selected":
            return "✅ Korumalı"
        r_name = str((rule or {}).get("rule_name") or "").strip().lower()
        matched_lower = {n.lower() for n in self._get_effective_deleted_protected_rules()}
        return "✅ Korumalı" if (r_name and r_name in matched_lower) else "-"

    def _refresh_rules_deleted_badges(self):
        """Kurallar tablosundaki yalnızca 'Silinen' sütunu hücrelerini seçimi bozmadan yerinde günceller."""
        tree = getattr(self, "rules_tree", None)
        if tree is None:
            return
        cols = tree.cget("columns") or ()
        if "del_protect" not in cols:
            return
        children = tree.get_children()
        rules = getattr(self, "rules", []) or []
        for idx, item_id in enumerate(children):
            if idx < len(rules):
                tree.set(item_id, "del_protect", self._format_rule_deleted_badge(rules[idx]))

    def _refresh_deleted_rules_summary(self):
        """Versiyonlama sekmesindeki silinen koruma kapsam özet etiketini ve rengini günceller."""
        lbl = getattr(self, "version_selected_rules_summary_lbl", None)
        if lbl is None:
            return
        ver_on = bool(self.versioning_enabled_var.get()) if hasattr(self, "versioning_enabled_var") else True
        del_on = ver_on and (
            bool(self.version_protect_deleted_var.get()) if hasattr(self, "version_protect_deleted_var") else False
        )
        if not del_on:
            lbl.configure(
                text="Kapalı — Kaynakta silinen dosyalar hedef klasörde aynen kalır.",
                text_color="#90a4ae",
            )
            return
        total_cnt = len(getattr(self, "rules", []) or [])
        scope = str(
            self.version_protect_deleted_scope_var.get()
            if hasattr(self, "version_protect_deleted_scope_var")
            else "all"
        ).strip().lower()
        if scope != "selected":
            lbl.configure(
                text=f"Kapsam: Profildeki tüm kurallar ({total_cnt} kural)",
                text_color="#80cbc4",
            )
            return
        if total_cnt == 0:
            lbl.configure(
                text="⚠️ Henüz kural eklenmedi — önce 'Kurallar' sekmesinden kural ekleyin.",
                text_color="#ffb74d",
            )
            return
        matched = self._get_effective_deleted_protected_rules()
        if not matched:
            lbl.configure(
                text="⚠️ Hiç kural seçilmedi — kaydetmeden önce 'Kuralları Seç...' ile en az 1 kural seçin.",
                text_color="#ef9a9a",
            )
            return
        preview = ", ".join(matched[:4])
        if len(matched) > 4:
            preview += f" (+{len(matched) - 4} diğer)"
        lbl.configure(
            text=f"Seçili ({len(matched)} / {total_cnt} kural): {preview}",
            text_color="#81c784",
        )

    def _on_deleted_scope_changed(self):
        """Silinen dosya koruması kapsamı değiştiğinde buton durumlarını, özeti ve tablo rozetlerini yeniler."""
        self._refresh_all_control_states()

    def open_deleted_rules_picker_dialog(self):
        """Silinen dosya koruması uygulanacak kuralları işaretlemek için modal seçim penceresini açar."""
        rules = list(getattr(self, "rules", []) or [])
        if not rules:
            messagebox.showinfo(
                "Kural Bulunamadı",
                "Seçim yapabilmek için önce 'Kurallar' sekmesinden profile en az bir kural ekleyin.",
                parent=self,
            )
            return

        dlg = ctk.CTkToplevel(self)
        dlg.title("🗑️ Silinen Dosya Koruması — Kuralları Seç")
        dlg.geometry("640x460")
        dlg.minsize(520, 340)
        dlg.transient(self)
        dlg.grab_set()
        dlg.bind("<Escape>", lambda _e: dlg.destroy())

        ctk.CTkLabel(
            dlg,
            text=(
                "Kaynakta silinen dosyaların hedef klasörden '_ib_versions/_deleted' altına "
                "taşınmasını istediğiniz kuralları işaretleyin.\n"
                "İşaretlemediğiniz kurallarda kaynakta silinen dosyalar hedef klasörde aynen kalır."
            ),
            font=ctk.CTkFont(size=12),
            text_color="#cfd8dc",
            justify="left",
            anchor="w",
            wraplength=590,
        ).pack(fill="x", padx=16, pady=(14, 8))

        ctrl_row = ctk.CTkFrame(dlg, fg_color="transparent")
        ctrl_row.pack(fill="x", padx=16, pady=(0, 6))

        count_lbl = ctk.CTkLabel(ctrl_row, text="", font=ctk.CTkFont(size=12, weight="bold"), text_color="#80cbc4")
        count_lbl.pack(side="right")

        list_frame = ctk.CTkScrollableFrame(dlg, fg_color="#1e242b")
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        preselected_lower = {
            str(n or "").strip().lower()
            for n in self._get_effective_deleted_protected_rules()
        }
        row_vars = []
        total_rules = len(rules)

        def _update_count():
            sel_n = sum(1 for _rn, v in row_vars if v.get())
            count_lbl.configure(text=f"Seçili: {sel_n} / {total_rules} kural")

        for idx, rule in enumerate(rules):
            r_name = str(rule.get("rule_name") or "").strip() or f"Kural {idx + 1}"
            src_disp = rule.get("source_display") or "\\".join(rule.get("source_path", []))
            active_suffix = "" if rule.get("is_active", True) else " (Pasif)"
            var = ctk.BooleanVar(value=(r_name.lower() in preselected_lower))
            row_vars.append((r_name, var))

            item_box = ctk.CTkFrame(list_frame, fg_color="#263238", corner_radius=6)
            item_box.pack(fill="x", padx=6, pady=4)
            ctk.CTkCheckBox(
                item_box,
                text=f"{r_name}{active_suffix}",
                variable=var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=_update_count,
            ).pack(anchor="w", padx=10, pady=(6, 1))
            ctk.CTkLabel(
                item_box,
                text=f"Kaynak: {src_disp}",
                font=ctk.CTkFont(size=11),
                text_color="#b0bec5",
                anchor="w",
            ).pack(anchor="w", padx=36, pady=(0, 6))

        def _select_all():
            for _rn, v in row_vars:
                v.set(True)
            _update_count()

        def _clear_all():
            for _rn, v in row_vars:
                v.set(False)
            _update_count()

        def _apply_selection():
            chosen = [rn for rn, v in row_vars if v.get()]
            self._version_protect_deleted_rules = self._dedupe_rule_names(chosen)
            self.version_protect_deleted_scope_var.set("selected")
            dlg.destroy()
            self._refresh_all_control_states()

        ctk.CTkButton(
            ctrl_row, text="Tümünü Seç", width=110, height=28,
            fg_color="#37474f", hover_color="#455a64", command=_select_all
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            ctrl_row, text="Seçimi Temizle", width=120, height=28,
            fg_color="#37474f", hover_color="#455a64", command=_clear_all
        ).pack(side="left")

        btn_bar = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(
            btn_bar, text="✅ Tamam", width=120, height=34,
            fg_color="#2e7d32", hover_color="#1b5e20", command=_apply_selection
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            btn_bar, text="İptal", width=100, height=34,
            fg_color="#555555", hover_color="#444444", command=dlg.destroy
        ).pack(side="right")

        _update_count()
