"""Ana ekranda profil seçimi, analiz ve kopyalama öncesinde USB donanım doğrulama ve çoklu USB seçim akışı Mixin'i."""

from tkinter import messagebox

from ib_core.ib_safety_utils import is_circular_backup_path
from ib_core.ib_usb_identity import format_usb_display_name, scan_connected_usb_identities
from ib_core.ib_usb_resolver import (
    USB_RULE_AMBIGUOUS_MULTI,
    USB_RULE_CIRCULAR,
    USB_RULE_OFFLINE,
    USB_RULE_OK,
    USB_RULE_WRONG_USB_ON_DRIVE,
    match_device_by_usb_key,
    resolve_rule_usb_endpoints,
    verify_task_usb_identities_live,
)
from ib_ui.dialogs.ib_usb_binding_dialog import MultiUsbSelectDialog


class MobileExplorerUsbMixin:
    """Ana pencere için profil USB kimlik kontrolü, çoklu USB seçim diyaloğu ve kopyalama öncesi canlı USB koruması."""

    @staticmethod
    def _match_profile_device_by_usb_or_name(prof, device_list):
        """Profil cihazını varsa device_usb_key ile kesin eşleştirir, yoksa mevcut tür/ad eşleştirmesini kullanır."""
        if not device_list or not isinstance(prof, dict):
            return None
        if str(prof.get("device_usb_key") or "").strip():
            return match_device_by_usb_key(prof, device_list)
        prof_dev_name = (prof.get("device_name") or "").strip()
        prof_dev_type = (prof.get("device_type") or "MTP").strip()
        if prof_dev_name:
            return next(
                (d for d in device_list if d.get("type") == prof_dev_type and d["name"].lower() == prof_dev_name.lower()),
                None,
            ) or next(
                (d for d in device_list if d.get("type") == prof_dev_type and prof_dev_name.lower() in d["name"].lower()),
                None,
            )
        return next((d for d in device_list if d.get("type") == prof_dev_type), None)

    def _evaluate_profile_usb_for_selection(self, prof, show_warning=True):
        """Profil seçildiğinde kuralların USB donanım durumunu kontrol eder; (ok, hedef_listesi, remapped_notlar) döndürür."""
        rules = [r for r in (prof.get("rules") or []) if r.get("is_active", True)]
        has_usb_rules = any(r.get("source_usb_bindings") or r.get("target_usb_bindings") for r in rules)
        if not has_usb_rules:
            targets = [r.get("target_dir", "") for r in rules if r.get("target_dir")]
            return True, targets, []

        snap = scan_connected_usb_identities(fresh=True)
        effective_targets = []
        remapped_notes = []
        wrong_msgs = []
        offline_msgs = []

        for rule in rules:
            if not (rule.get("source_usb_bindings") or rule.get("target_usb_bindings")):
                if rule.get("target_dir"):
                    effective_targets.append(rule["target_dir"])
                continue
            res = resolve_rule_usb_endpoints(rule, connected_snapshot=snap)
            st = res["status"]
            if st == USB_RULE_WRONG_USB_ON_DRIVE:
                wrong_msgs.append(f"• {rule.get('rule_name', 'Kural')}: {res['message']}")
            elif st == USB_RULE_OFFLINE:
                offline_msgs.append(f"• {rule.get('rule_name', 'Kural')}: {res['message']}")
            elif st == USB_RULE_OK:
                for er in res["expanded_rules"]:
                    if er.get("target_dir"):
                        effective_targets.append(er["target_dir"])
                    if er.get("usb_drive_remapped"):
                        u = er.get("effective_source_usb") or er.get("effective_target_usb")
                        if u:
                            remapped_notes.append(f"{format_usb_display_name(u)} ({u.get('drive_letter', '')}:)")

        if wrong_msgs:
            if hasattr(self, "analyze_btn"):
                self.analyze_btn.configure(state="disabled")
            self.set_status_text(f"⚠️ '{prof['name']}' için yanlış USB takılı — analiz engellendi")
            if show_warning:
                messagebox.showwarning(
                    "Yanlış USB Algılandı",
                    f"'{prof['name']}' profilindeki USB kuralı için farklı bir USB takılı:\n\n"
                    + "\n".join(wrong_msgs[:5])
                    + "\n\nYanlış işlem yapılmaması için analiz devre dışı bırakıldı.",
                    parent=self,
                )
            return False, [], []

        if offline_msgs and not effective_targets:
            if hasattr(self, "analyze_btn"):
                self.analyze_btn.configure(state="disabled")
            self.set_status_text(f"⚠️ '{prof['name']}' profilinin beklediği USB takılı değil")
            if show_warning:
                messagebox.showwarning(
                    "Beklenen USB Takılı Değil",
                    f"'{prof['name']}' profilindeki kurallar için beklenen USB sürücüsü takılı değil:\n\n"
                    + "\n".join(offline_msgs[:5]),
                    parent=self,
                )
            return False, [], []

        return True, effective_targets, sorted(set(remapped_notes))

    def _prompt_multi_usb_selection(self, rule_name, side_label, candidates):
        """Çoklu takılı USB durumunda kullanıcıdan seçim penceresiyle usb_key listesi alır."""
        dlg = MultiUsbSelectDialog(self, rule_name=rule_name, side_label=side_label, candidates=candidates)
        self.wait_window(dlg)
        return dlg.selected_keys

    def _prepare_profile_rules_for_ui_analysis(self, active_profile):
        """Analiz Et öncesinde profilin kurallarını USB donanım doğrulaması, çoklu USB seçimi ve yol güvenliğinden geçirir."""
        rules = [r for r in (active_profile.get("rules") or []) if r.get("is_active", True)]
        if not rules:
            messagebox.showwarning("Kural Yok", "Seçili profilde aktif kaynak-hedef kuralı bulunamadı.", parent=self)
            return None

        has_usb_rules = any(r.get("source_usb_bindings") or r.get("target_usb_bindings") for r in rules)
        snap = scan_connected_usb_identities(fresh=True) if has_usb_rules else None
        resolved_rules = []

        for rule in rules:
            if not (rule.get("source_usb_bindings") or rule.get("target_usb_bindings")):
                resolved_rules.append(rule)
                continue

            res = resolve_rule_usb_endpoints(rule, connected_snapshot=snap)
            st = res["status"]

            if st == USB_RULE_AMBIGUOUS_MULTI:
                sel_src = None
                sel_tgt = None
                r_name = rule.get("rule_name") or "Kural"
                if res.get("ambiguous_side") in ("source", "both"):
                    sel_src = self._prompt_multi_usb_selection(r_name, "Kaynak", res.get("source_candidates") or [])
                    if sel_src is None:
                        return None
                if res.get("ambiguous_side") in ("target", "both"):
                    sel_tgt = self._prompt_multi_usb_selection(r_name, "Hedef", res.get("target_candidates") or [])
                    if sel_tgt is None:
                        return None
                res = resolve_rule_usb_endpoints(
                    rule, connected_snapshot=snap, selected_source_keys=sel_src, selected_target_keys=sel_tgt
                )
                st = res["status"]

            if st == USB_RULE_WRONG_USB_ON_DRIVE:
                messagebox.showwarning("Yanlış USB Algılandı", res["message"], parent=self)
                return None
            if st == USB_RULE_OFFLINE:
                messagebox.showwarning("Beklenen USB Takılı Değil", res["message"], parent=self)
                return None
            if st == USB_RULE_CIRCULAR:
                messagebox.showwarning("Döngüsel Yedekleme Engellendi", res["message"], parent=self)
                return None
            resolved_rules.extend(res["expanded_rules"])

        active_targets = [r.get("target_dir", "") for r in resolved_rules if r.get("target_dir")]
        if not self.ensure_target_drives_online(active_targets):
            return None

        for rule in resolved_rules:
            src_disp = rule.get("source_display") or "\\".join(rule.get("source_path") or [])
            tgt_dir = rule.get("target_dir", "")
            if is_circular_backup_path(src_disp, tgt_dir):
                messagebox.showwarning(
                    "Döngüsel Yedekleme Engellendi",
                    "Profilde hedefi kaynağın içinde veya aynı konumda olan bir kural tespit edildi:\n\n"
                    f"Kaynak: {src_disp}\nHedef: {tgt_dir}",
                    parent=self,
                )
                return None

        return resolved_rules, snap

    def _verify_copy_tasks_usb_live_ui(self, selected_tasks):
        """Yedekle tıklandığında kopyalama penceresi açılmadan önce görevlerin beklediği USB'leri canlı doğrular."""
        ok, _violations, err_msg = verify_task_usb_identities_live(selected_tasks)
        if not ok:
            if hasattr(self, "set_status_text"):
                self.set_status_text("🛡️ USB kimliği uyuşmuyor — kopyalama engellendi")
            messagebox.showwarning(
                "USB Değişimi Algılandı — İşlem Engellendi",
                f"{err_msg}\n\nLütfen doğru USB'yi takıp yeniden 'Analiz Et' işlemini çalıştırın.",
                parent=self,
            )
            return False
        return True
