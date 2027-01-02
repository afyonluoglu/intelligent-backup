import os
import re
from datetime import datetime
from tkinter import messagebox
from ib_core.ib_safety_utils import is_circular_backup_path
from ib_core.ib_template_engine import TemplateEngine


class ProfileValidationMixin:
    """Profil düzenleme penceresi için kural doğrulama, buton durumu ve kaydedilmemiş değişiklik kontrolleri."""

    @staticmethod
    def _normalize_rule_for_compare(rule):
        """Kural sözlüğünü değişiklik karşılaştırması için standart demete dönüştürür."""
        src_disp = (rule.get("source_display") or "\\".join(rule.get("source_path", []))).strip()
        src_usb = tuple(
            str(b.get("usb_key") or "")
            for b in (rule.get("source_usb_bindings") or [])
            if isinstance(b, dict) and b.get("usb_key")
        )
        tgt_usb = tuple(
            str(b.get("usb_key") or "")
            for b in (rule.get("target_usb_bindings") or [])
            if isinstance(b, dict) and b.get("usb_key")
        )
        return (
            (rule.get("rule_name") or "").strip(),
            src_disp,
            (rule.get("target_dir") or "").strip(),
            (rule.get("include_mask") or "*.*").strip() or "*.*",
            (rule.get("exclude_mask") or "").strip(),
            bool(rule.get("include_subfolders", True)),
            bool(rule.get("is_active", True)),
            src_usb,
            tgt_usb,
            str(rule.get("multi_usb_mode") or "ask").strip().lower(),
        )

    def _capture_initial_state(self):
        """Pencere ilk açıldığında kaydedilmemiş değişiklik kontrolü için başlangıç durumunu saklar."""
        self._initial_profile_name = self.profile_name_entry.get().strip()
        self._initial_device_selection = (
            self.device_combo_var.get().strip() if hasattr(self, "device_combo_var") else ""
        )
        self._initial_rules_snapshot = [self._normalize_rule_for_compare(r) for r in self.rules]
        self._initial_options_snapshot = dict(self.collect_profile_options())

    def _is_selected_rule_modified(self):
        """Tabloda seçili kuralın form alanlarında değiştirilmiş olup olmadığını döndürür."""
        sel = self.rules_tree.selection()
        if not sel:
            return False
        idx = self.rules_tree.index(sel[0])
        if not (0 <= idx < len(self.rules)):
            return False
        orig = self._normalize_rule_for_compare(self.rules[idx])
        cur = (
            self.rule_name_entry.get().strip() if hasattr(self, "rule_name_entry") else "",
            self.source_entry.get().strip().replace("/", "\\"),
            self.target_entry.get().strip(),
            self.include_entry.get().strip() or "*.*",
            self.exclude_entry.get().strip(),
            bool(self.include_subfolders_var.get()),
            bool(self.rule_active_var.get()),
            tuple(str(b.get("usb_key") or "") for b in (getattr(self, "_form_source_usb_bindings", []) or []) if isinstance(b, dict) and b.get("usb_key")),
            tuple(str(b.get("usb_key") or "") for b in (getattr(self, "_form_target_usb_bindings", []) or []) if isinstance(b, dict) and b.get("usb_key")),
            str(getattr(self, "_form_multi_usb_mode", "ask") or "ask").strip().lower(),
        )
        return cur != orig

    def _has_unsaved_changes(self):
        """Profil adı, cihaz seçimi, kurallar, eklenmemiş form girişi veya seçeneklerde değişiklik olup olmadığını kontrol eder."""
        if self.profile_name_entry.get().strip() != getattr(self, "_initial_profile_name", ""):
            return True
        if hasattr(self, "device_combo_var"):
            if self.device_combo_var.get().strip() != getattr(self, "_initial_device_selection", ""):
                return True
        cur_snapshot = [self._normalize_rule_for_compare(r) for r in self.rules]
        if cur_snapshot != getattr(self, "_initial_rules_snapshot", []):
            return True
        if self._is_selected_rule_modified():
            return True
        if (
            not self.rules_tree.selection()
            and (self.source_entry.get().strip() or self.target_entry.get().strip())
            and (not hasattr(self, "_form_matches_any_rule") or not self._form_matches_any_rule())
        ):
            return True
        if self.collect_profile_options() != getattr(self, "_initial_options_snapshot", {}):
            return True
        return False

    def validate_profile_before_save(self):
        """Kaydetmeden önce sayısal, tarih, maske ve şablon alanlarını doğrular; hata varsa açıklayıcı mesaj döndürür."""
        errors = []

        if hasattr(self, "min_size_entry"):
            min_val = None
            max_val = None
            min_txt = self.min_size_entry.get().strip().replace(",", ".")
            if min_txt:
                try:
                    min_val = float(min_txt)
                    if min_val < 0:
                        errors.append("• Min. Dosya Boyutu (MB) negatif olamaz.")
                except ValueError:
                    errors.append(f"• Min. Dosya Boyutu (MB) geçersiz sayı: '{min_txt}'")
            max_txt = self.max_size_entry.get().strip().replace(",", ".")
            if max_txt:
                try:
                    max_val = float(max_txt)
                    if max_val < 0:
                        errors.append("• Maks. Dosya Boyutu (MB) negatif olamaz.")
                except ValueError:
                    errors.append(f"• Maks. Dosya Boyutu (MB) geçersiz sayı: '{max_txt}'")
            if min_val is not None and max_val is not None and min_val >= 0 and max_val >= 0 and min_val > max_val:
                errors.append("• Min. Dosya Boyutu, Maks. Dosya Boyutundan büyük olamaz.")

            rd_txt = self.recent_days_entry.get().strip()
            if rd_txt:
                try:
                    if int(rd_txt) < 0:
                        errors.append("• Son N Gün değeri negatif olamaz.")
                except ValueError:
                    errors.append(f"• Son N Gün değeri geçersiz tam sayı: '{rd_txt}'")

            dt_from = None
            dt_to = None
            df_txt = self.date_from_entry.get().strip()
            if df_txt:
                try:
                    dt_from = datetime.strptime(df_txt, "%Y-%m-%d")
                except ValueError:
                    errors.append(f"• Başlangıç Tarihi YYYY-AA-GG formatında olmalıdır: '{df_txt}'")
            dt_txt = self.date_to_entry.get().strip()
            if dt_txt:
                try:
                    dt_to = datetime.strptime(dt_txt, "%Y-%m-%d")
                except ValueError:
                    errors.append(f"• Bitiş Tarihi YYYY-AA-GG formatında olmalıdır: '{dt_txt}'")
            if dt_from is not None and dt_to is not None and dt_from > dt_to:
                errors.append("• Başlangıç Tarihi, Bitiş Tarihinden sonra olamaz.")

        if hasattr(self, "retry_count_entry"):
            rc_txt = self.retry_count_entry.get().strip()
            try:
                rc_val = int(rc_txt)
                if not (0 <= rc_val <= 10):
                    errors.append("• Yeniden Deneme Sayısı 0 ile 10 arasında olmalıdır.")
            except ValueError:
                errors.append(f"• Yeniden Deneme Sayısı geçersiz tam sayı: '{rc_txt}'")

            rdelay_txt = self.retry_delay_entry.get().strip()
            try:
                rdelay_val = int(rdelay_txt)
                if not (1 <= rdelay_val <= 30):
                    errors.append("• Deneme Arası Bekleme (sn) 1 ile 30 arasında olmalıdır.")
            except ValueError:
                errors.append(f"• Deneme Arası Bekleme (sn) geçersiz tam sayı: '{rdelay_txt}'")

        if hasattr(self, "version_max_count_entry"):
            for ent, label in (
                (self.version_max_count_entry, "Dosya Başına Maks. Sürüm"),
                (self.version_retention_days_entry, "Sürüm Saklama Süresi (Gün)"),
                (getattr(self, "version_deleted_retention_days_entry", None), "Silinen Dosya Saklama Süresi (Gün)"),
            ):
                if ent is None:
                    continue
                vt = ent.get().strip()
                if vt:
                    try:
                        if int(vt) < 1:
                            errors.append(f"• {label} en az 1 olmalıdır.")
                    except ValueError:
                        errors.append(f"• {label} geçersiz tam sayı: '{vt}'")

            for attr_name, label in (
                ("version_max_file_mb_entry", "Sürümleme Maks. Dosya Boyutu (MB)"),
                ("version_max_quota_gb_entry", "Sürümleme Toplam Kota (GB)"),
            ):
                vf_ent = getattr(self, attr_name, None)
                if vf_ent is not None:
                    ft = vf_ent.get().strip().replace(",", ".")
                    if ft:
                        try:
                            if float(ft) <= 0:
                                errors.append(f"• {label} 0'dan büyük olmalıdır.")
                        except ValueError:
                            errors.append(f"• {label} geçersiz sayı: '{ft}'")

        if (
            hasattr(self, "versioning_enabled_var")
            and hasattr(self, "version_protect_deleted_var")
            and hasattr(self, "version_protect_deleted_scope_var")
            and bool(self.versioning_enabled_var.get())
            and bool(self.version_protect_deleted_var.get())
            and str(self.version_protect_deleted_scope_var.get() or "all").strip().lower() == "selected"
            and not self._get_effective_deleted_protected_rules()
        ):
            errors.append(
                "• Silinen dosya koruması 'Yalnızca seçilen kurallar için uygula' seçili ancak hiç kural işaretlenmedi. "
                "'Kuralları Seç...' düğmesinden en az bir kural seçin veya 'Tüm kurallar için uygula' seçeneğini kullanın."
            )

        seen_rule_names = set()
        for idx, rule in enumerate(getattr(self, "rules", []), start=1):
            r_name = str(rule.get("rule_name") or "").strip()
            if not r_name:
                errors.append(f"• Kural #{idx} için Kural Adı girilmelidir.")
            elif r_name.lower() in seen_rule_names:
                errors.append(f"• '{r_name}' kural adı aynı profilde birden fazla kez kullanılamaz.")
            else:
                seen_rule_names.add(r_name.lower())
            if not self._is_valid_mask_text(rule.get("include_mask", "")):
                errors.append(f"• Kural #{idx} için Dahil Etme Maskesi geçersiz.")
            if not self._is_valid_mask_text(rule.get("exclude_mask", "")):
                errors.append(f"• Kural #{idx} için Hariç Tutma Maskesi geçersiz.")

        if hasattr(self, "template_mode_var"):
            mode = (self.template_mode_var.get() or "none").strip().lower()
            if mode == "tokens":
                pat = self.template_pattern_entry.get().strip() if hasattr(self, "template_pattern_entry") else ""
                if not pat:
                    errors.append("• Şablon modu 'Özel Şablon' seçili ancak şablon deseni boş.")
                elif pat.count("{") != pat.count("}"):
                    errors.append("• Şablon desenindeki süslü parantezler ('{' / '}') dengesiz.")
            elif mode == "python":
                code = (getattr(self, "_python_rule_code", "") or "").strip()
                if not code:
                    errors.append("• Şablon modu 'Python Kuralı' seçili ancak Python kodu boş.")
                else:
                    try:
                        TemplateEngine.compile_python_rule(code)
                    except Exception as exc:
                        errors.append(f"• Python kural kodu geçersiz: {exc}")

        return "\n".join(errors) if errors else None

    @staticmethod
    def _uses_profile_name_in_template(options):
        """Profilin dinamik hedef şablonunda {PROFILE} veya Python kuralında profile değişkeni kullanılıp kullanılmadığını döndürür."""
        if not isinstance(options, dict):
            return False
        mode = str(options.get("template_mode") or "none").strip().lower()
        if mode == "tokens":
            pattern = str(options.get("template_pattern") or "")
            return "{PROFILE}" in pattern
        if mode == "python":
            code = str(options.get("python_rule_code") or "")
            return bool(re.search(r"\bprofile\b", code))
        return False

    def _confirm_profile_rename_if_needed(self, new_name, options):
        """Mevcut profilin adı değiştiriliyorsa veri aktarımı ve şablon/CLI etkileri hakkında kullanıcıdan onay alır."""
        old_name = (getattr(self, "original_name", None) or "").strip()
        clean_new = (new_name or "").strip()
        if not old_name or not clean_new or old_name.lower() == clean_new.lower():
            return True

        uses_tpl = self._uses_profile_name_in_template(options)
        lines = [
            f"Profil adı '{old_name}' → '{clean_new}' olarak değiştirilecek.",
            "",
            "• Geçmiş yedekleme oturumları, sürüm kayıtları ve toplu yedekleme tercihleri otomatik olarak yeni profil adına aktarılacaktır.",
            "• Diskteki mevcut '_ib_versions' eski sürüm klasörlerine dokunulmaz; tüm eski sürümleriniz yeni ad altında erişilebilir kalır.",
        ]
        if uses_tpl:
            lines.append(
                "• ⚠️ DİKKAT: Bu profilin dinamik hedef şablonunda '{PROFILE}' / 'profile' değişkeni kullanılıyor. "
                "Sonraki yedeklemeler yeni profil adıyla açılacak farklı bir hedef alt klasöre yazılacaktır."
            )
        lines.append(
            "• Varsa Windows Görev Zamanlayıcı (CLI) komutları ve önceden dışa aktarılmış JSON profil dosyaları elle güncellenmelidir."
        )
        lines.append("")
        lines.append("Profil adını değiştirmek istediğinize emin misiniz?")
        return bool(
            messagebox.askyesno(
                "Profil Adı Değiştirilecek",
                "\n".join(lines),
                icon="warning" if uses_tpl else "question",
                parent=self,
            )
        )

    def on_cancel_close(self):
        """Kaydedilmemiş değişiklik varsa onay aldıktan sonra pencereyi kapatır."""
        if self._has_unsaved_changes():
            if not messagebox.askyesno(
                "Kaydedilmemiş Değişiklikler",
                "Profilde kaydedilmemiş değişiklikler var.\nKaydetmeden çıkmak istediğinize emin misiniz?",
                parent=self
            ):
                return
        self.destroy()

    @staticmethod
    def _is_source_path_valid_for_test(src_text, dev_type="MTP"):
        """Kaynak klasör yolunun test için geçerli olup olmadığını (yerelde varlık, MTP'de geçerli yol) döndürür."""
        raw = str(src_text or "").strip().replace("/", "\\")
        if not raw:
            return False
        is_local = (
            dev_type in ("DISK", "USB")
            or (len(raw) >= 2 and raw[1] == ":")
            or raw.startswith("\\\\")
        )
        if is_local:
            drive, tail = os.path.splitdrive(raw)
            if any(ch in tail for ch in '<>:"|?*'):
                return False
            if ".." in [s.strip() for s in tail.split("\\")]:
                return False
            return bool(drive or raw.startswith("\\\\")) and os.path.isdir(raw)
        if any(ch in raw for ch in '<>:"|?*'):
            return False
        parts = [p.strip() for p in raw.split("\\") if p.strip()]
        if not parts or any(p == ".." for p in parts):
            return False
        return True

    @staticmethod
    def _is_target_path_valid_for_test(target_text):
        """Hedef klasör yolunun sürücüsü takılı ve geçerli Windows yol formatında olup olmadığını döndürür."""
        raw = str(target_text or "").strip().replace("/", "\\")
        if not raw:
            return False
        drive, tail = os.path.splitdrive(raw)
        if any(ch in tail for ch in '<>:"|?*'):
            return False
        if ".." in [s.strip() for s in tail.split("\\")]:
            return False
        if drive:
            is_drive_letter = len(drive) == 2 and drive[0].isalpha() and drive[1] == ":"
            is_unc = drive.startswith("\\\\")
            if not (is_drive_letter or is_unc):
                return False
            return os.path.isdir(drive + "\\") if is_drive_letter else os.path.isdir(drive)
        return os.path.isdir(raw)

    @classmethod
    def _evaluate_rule_test_readiness(cls, src_text, target_text, dev_type="MTP", inc_mask="*.*", exc_mask=""):
        """Kaynak, hedef, maske ve döngüsel yol kontrollerine göre 'Kuralı Test Et' düğmesinin aktif olabilirliğini döndürür."""
        if not cls._is_valid_mask_text(inc_mask) or not cls._is_valid_mask_text(exc_mask):
            return False
        if not cls._is_source_path_valid_for_test(src_text, dev_type=dev_type):
            return False
        if not cls._is_target_path_valid_for_test(target_text):
            return False
        if is_circular_backup_path(src_text, target_text):
            return False
        return True

    def _set_test_rule_btn_state(self, enabled):
        """'Kuralı Test Et' düğmesinin aktif/pasif durumunu ve rengini günceller."""
        btn = getattr(self, "test_rule_btn", None)
        if btn is None:
            return
        ok = bool(enabled)
        btn.configure(
            state="normal" if ok else "disabled",
            fg_color="#00695c" if ok else "#555555",
            hover_color="#004d40" if ok else "#555555",
        )

    def _schedule_dir_existence_check(self, src_path, tgt_path, raw_src="", dev_type="MTP", masks_ok=True):
        """Kaynak/hedef klasör varlığını ve Kuralı Test Et uygunluğunu UI thread'ini bloklamadan arka planda doğrular."""
        if not src_path:
            self.source_entry.configure(fg_color=self._default_entry_fg)
        if not tgt_path:
            self.target_entry.configure(fg_color=self._default_entry_fg)
        can_quick_test = bool(
            masks_ok
            and raw_src
            and tgt_path
            and not is_circular_backup_path(raw_src, tgt_path)
        )
        if not can_quick_test:
            self._set_test_rule_btn_state(False)
        if not src_path and not tgt_path and not can_quick_test:
            return
        if not hasattr(self, "_dir_check_debouncer"):
            from ib_ui.explorer.ib_window_utils import Debouncer
            self._dir_check_debouncer = Debouncer(self)
        self._dir_check_seq = getattr(self, "_dir_check_seq", 0) + 1
        seq = self._dir_check_seq

        def _kickoff():
            from threading import Thread
            from ib_ui.explorer.ib_window_utils import safe_after

            def _worker():
                s_ok = True if not src_path else os.path.isdir(src_path)
                t_ok = True if not tgt_path else self._is_target_path_valid_for_test(tgt_path)
                test_ok = (
                    can_quick_test
                    and self._is_source_path_valid_for_test(raw_src, dev_type=dev_type)
                    and t_ok
                )

                def _apply():
                    if getattr(self, "_dir_check_seq", 0) != seq:
                        return
                    self.source_entry.configure(fg_color=self._default_entry_fg if s_ok else self._error_entry_fg)
                    self.target_entry.configure(fg_color=self._default_entry_fg if t_ok else self._error_entry_fg)
                    self._set_test_rule_btn_state(test_ok)

                safe_after(self, 0, _apply)

            Thread(target=_worker, daemon=True).start()

        self._dir_check_debouncer.schedule("dir_exists", 180, _kickoff)

    @staticmethod
    def _is_valid_mask_text(mask_text):
        """Maske metninin BackupAnalyzer tarafından anlaşılabilir geçerli bir desen olup olmadığını doğrular."""
        raw = (mask_text or "").strip()
        if not raw:
            return True
        tokens = [t.strip() for t in (raw.split(";") if ";" in raw else raw.split(","))]
        non_empty = [t for t in tokens if t]
        if not non_empty:
            return False
        for tok in non_empty:
            if any(ch in tok for ch in '<>"|:'):
                return False
            if tok in ("\\", "/"):
                return False
            if tok.count("[") != tok.count("]") or "[]" in tok:
                return False
            if re.search(r'\*\S*\s+\*', tok):
                return False
        return True

    def _refresh_all_control_states(self):
        """Buton aktiflik/renk durumlarını ve giriş kutusu doğrulama renklerini günceller."""
        if not hasattr(self, "pick_tree_btn"):
            return
        raw_dev = self.device_combo_var.get().strip()
        _, dev_type = self.extract_selected_device_info()
        is_mtp = (dev_type == "MTP" and "Cihaz Seçilmedi" not in raw_dev and bool(raw_dev))
        self.pick_tree_btn.configure(
            state="normal" if is_mtp else "disabled",
            fg_color="#3b5998" if is_mtp else "#555555",
            hover_color="#2d4373" if is_mtp else "#555555",
        )

        has_sel = bool(self.rules_tree.selection())
        self.delete_rule_btn.configure(
            state="normal" if has_sel else "disabled",
            fg_color="#b71c1c" if has_sel else "#555555",
            hover_color="#7f0000" if has_sel else "#555555",
        )
        if hasattr(self, "toggle_rule_btn"):
            self.toggle_rule_btn.configure(
                state="normal" if has_sel else "disabled",
                fg_color="#6a1b9a" if has_sel else "#555555",
                hover_color="#4a148c" if has_sel else "#555555",
            )

        can_update = self._is_selected_rule_modified()
        self.update_rule_btn.configure(
            state="normal" if can_update else "disabled",
            fg_color="#e65100" if can_update else "#555555",
            hover_color="#bf360c" if can_update else "#555555",
        )
        if hasattr(self, "pending_rule_notice_label"):
            self.pending_rule_notice_label.configure(
                text="⚠️ Seçili kuralda uygulanmamış değişiklik var — 'Seçili Kuralı Güncelle'ye basın."
                if can_update else ""
            )

        src_txt = self.source_entry.get().strip()
        is_local_src = bool(src_txt) and (
            dev_type in ("DISK", "USB") or (len(src_txt) >= 2 and src_txt[1] == ":") or src_txt.startswith("\\\\")
        )
        tgt_txt = self.target_entry.get().strip()

        inc_ok = self._is_valid_mask_text(self.include_entry.get())
        self.include_entry.configure(fg_color=self._default_entry_fg if inc_ok else self._error_entry_fg)

        exc_ok = self._is_valid_mask_text(self.exclude_entry.get())
        self.exclude_entry.configure(fg_color=self._default_entry_fg if exc_ok else self._error_entry_fg)

        if hasattr(self, "rule_name_entry"):
            cur_rname = self.rule_name_entry.get().strip().lower()
            sel_now = self.rules_tree.selection()
            sel_idx = self.rules_tree.index(sel_now[0]) if sel_now else None
            rname_dup = bool(cur_rname) and any(
                i != sel_idx and str(r.get("rule_name") or "").strip().lower() == cur_rname
                for i, r in enumerate(getattr(self, "rules", []))
            )
            self.rule_name_entry.configure(fg_color=self._error_entry_fg if rname_dup else self._default_entry_fg)

        self._schedule_dir_existence_check(
            src_txt if is_local_src else "",
            tgt_txt,
            raw_src=src_txt,
            dev_type=dev_type,
            masks_ok=(inc_ok and exc_ok),
        )

        if hasattr(self, "min_size_entry"):
            for ent in (self.min_size_entry, self.max_size_entry):
                t = ent.get().strip().replace(",", ".")
                ok = True
                if t:
                    try:
                        ok = float(t) >= 0
                    except ValueError:
                        ok = False
                ent.configure(fg_color=self._default_entry_fg if ok else self._error_entry_fg)

            rd_txt = self.recent_days_entry.get().strip()
            rd_ok = True
            if rd_txt:
                try:
                    rd_ok = int(rd_txt) >= 0
                except ValueError:
                    rd_ok = False
            self.recent_days_entry.configure(fg_color=self._default_entry_fg if rd_ok else self._error_entry_fg)

            for d_ent in (self.date_from_entry, self.date_to_entry):
                dt_txt = d_ent.get().strip()
                dt_ok = True
                if dt_txt:
                    try:
                        datetime.strptime(dt_txt, "%Y-%m-%d")
                    except ValueError:
                        dt_ok = False
                d_ent.configure(fg_color=self._default_entry_fg if dt_ok else self._error_entry_fg)

        if hasattr(self, "retry_count_entry"):
            for r_ent, lo, hi in ((self.retry_count_entry, 0, 10), (self.retry_delay_entry, 1, 30)):
                rt = r_ent.get().strip()
                r_ok = False
                if rt:
                    try:
                        val = int(rt)
                        r_ok = (lo <= val <= hi)
                    except ValueError:
                        r_ok = False
                r_ent.configure(fg_color=self._default_entry_fg if r_ok else self._error_entry_fg)

        if hasattr(self, "version_protect_deleted_chk") and hasattr(self, "versioning_enabled_var"):
            ver_on = bool(self.versioning_enabled_var.get())
            self.version_protect_deleted_chk.configure(state="normal" if ver_on else "disabled")
            del_on = ver_on and (
                bool(self.version_protect_deleted_var.get()) if hasattr(self, "version_protect_deleted_var") else False
            )
            scope_sel = (
                hasattr(self, "version_protect_deleted_scope_var")
                and str(self.version_protect_deleted_scope_var.get() or "all").strip().lower() == "selected"
            )
            for rb_attr in ("version_scope_all_rb", "version_scope_selected_rb"):
                rb = getattr(self, rb_attr, None)
                if rb is not None:
                    rb.configure(state="normal" if del_on else "disabled")
            sel_btn = getattr(self, "version_select_rules_btn", None)
            if sel_btn is not None:
                btn_on = del_on and scope_sel
                sel_btn.configure(
                    state="normal" if btn_on else "disabled",
                    fg_color="#1f538d" if btn_on else "#555555",
                    hover_color="#14375e" if btn_on else "#555555",
                )
            if hasattr(self, "_refresh_deleted_rules_summary"):
                self._refresh_deleted_rules_summary()
            if hasattr(self, "_refresh_rules_deleted_badges"):
                self._refresh_rules_deleted_badges()

        if hasattr(self, "version_max_count_entry"):
            for v_ent in (
                self.version_max_count_entry,
                self.version_retention_days_entry,
                getattr(self, "version_deleted_retention_days_entry", None),
            ):
                if v_ent is None:
                    continue
                vt = v_ent.get().strip()
                v_ok = True
                if vt:
                    try:
                        v_ok = int(vt) >= 1
                    except ValueError:
                        v_ok = False
                v_ent.configure(fg_color=self._default_entry_fg if v_ok else self._error_entry_fg)

            for vf_ent in (
                getattr(self, "version_max_file_mb_entry", None),
                getattr(self, "version_max_quota_gb_entry", None),
            ):
                if vf_ent is not None:
                    ft = vf_ent.get().strip().replace(",", ".")
                    f_ok = True
                    if ft:
                        try:
                            f_ok = float(ft) > 0
                        except ValueError:
                            f_ok = False
                    vf_ent.configure(fg_color=self._default_entry_fg if f_ok else self._error_entry_fg)

        if hasattr(self, "_update_mask_list_buttons"):
            self._update_mask_list_buttons()
