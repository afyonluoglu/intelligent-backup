"""Profil düzenleme penceresinde kaynak/hedef USB otomatik yakalama, rozet güncelleme ve güvenlik kontrolleri Mixin'i."""

import re
from tkinter import messagebox

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_usb_identity import (
    create_binding_from_identity,
    format_usb_display_name,
    get_drive_usb_identity,
)
from ib_core.ib_usb_resolver import VALID_MULTI_USB_MODES, split_usb_path
from ib_ui.dialogs.ib_usb_binding_dialog import UsbBindingDialog


class ProfileUsbMixin:
    """ProfileDialog için kural formundaki kaynak/hedef USB donanım kimliği yönetimi ve uyarı kontrolleri."""

    def _init_usb_form_state(self):
        """Kural formunun aktif kaynak/hedef USB bağlama listelerini ve çoklu USB modunu başlatır."""
        self._form_source_usb_bindings = []
        self._form_target_usb_bindings = []
        self._form_multi_usb_mode = "ask"

    def _get_side_bindings(self, side):
        """Belirtilen taraf ('source' veya 'target') için aktif form USB bağlama listesini döndürür."""
        if side == "target":
            return list(getattr(self, "_form_target_usb_bindings", []) or [])
        return list(getattr(self, "_form_source_usb_bindings", []) or [])

    def _set_side_bindings(self, side, bindings):
        """Belirtilen taraf ('source' veya 'target') için form USB bağlama listesini günceller."""
        clean = [dict(b) for b in (bindings or []) if isinstance(b, dict) and b.get("usb_key")]
        if side == "target":
            self._form_target_usb_bindings = clean
        else:
            self._form_source_usb_bindings = clean

    def _auto_capture_usb_for_path(self, side, path_str):
        """Seçilen kaynak/hedef klasör bir USB sürücüdeyse donanım kimliğini otomatik yakalayıp forma bağlar."""
        ident = get_drive_usb_identity(path_str) if path_str else None
        if not ident:
            self._refresh_usb_form_badges()
            return False

        ukey = str(ident.get("usb_key") or "")
        alias = ""
        if getattr(self, "db", None) is not None and hasattr(self.db, "get_usb_device_by_key"):
            reg = self.db.get_usb_device_by_key(ukey)
            if reg:
                alias = str(reg.get("alias") or "").strip()
        binding = create_binding_from_identity(ident, alias=alias)

        current = self._get_side_bindings(side)
        if not any(str(b.get("usb_key") or "") == ukey for b in current):
            current.append(binding)
            self._set_side_bindings(side, current)
        self._refresh_usb_form_badges()
        return True

    def bind_current_side_usb_now(self, side):
        """Eski/bağlanmamış bir USB kuralında giriş kutusundaki sürücüyü tek tıkla donanım kimliğine bağlar."""
        entry = self.target_entry if side == "target" else self.source_entry
        raw_path = entry.get().strip() if entry else ""
        if not self._auto_capture_usb_for_path(side, raw_path):
            messagebox.showinfo(
                "USB Algılanmadı",
                "Bu alandaki sürücü şu an takılı bir USB cihazı olarak algılanmadı.\n"
                "İlgili USB'yi taktıktan sonra tekrar deneyin veya 'USB'leri Yönet' penceresini kullanın.",
                parent=self,
            )
            return
        self._refresh_all_control_states()

    def open_usb_binding_manager(self, side):
        """Kaynak veya hedef tarafı için çoklu USB tanıtma ve yönetim penceresini (UsbBindingDialog) açar."""
        entry = self.target_entry if side == "target" else self.source_entry
        raw_path = entry.get().strip() if entry else ""
        _, rel_path = split_usb_path(raw_path)

        def _on_applied(res):
            self._set_side_bindings(side, res.get("bindings", []))
            mode = str(res.get("multi_usb_mode") or "ask").strip().lower()
            self._form_multi_usb_mode = mode if mode in VALID_MULTI_USB_MODES else "ask"
            self._refresh_usb_form_badges()
            self._refresh_all_control_states()

        UsbBindingDialog(
            self,
            db=getattr(self, "db", None),
            side=side,
            bindings=self._get_side_bindings(side),
            rel_path=rel_path,
            multi_usb_mode=getattr(self, "_form_multi_usb_mode", "ask"),
            on_applied_callback=_on_applied,
        )

    def _refresh_usb_form_badges(self):
        """Kaynak ve hedef satırlarının altındaki kompakt USB kimlik şeritlerini güncel durumla yeniler."""
        if not hasattr(self, "source_usb_status_lbl") or not hasattr(self, "target_usb_status_lbl"):
            return
        for side, entry, lbl_w, bind_btn, mgr_btn in (
            ("source", self.source_entry, self.source_usb_status_lbl, self.source_usb_bind_btn, self.source_usb_manage_btn),
            ("target", self.target_entry, self.target_usb_status_lbl, self.target_usb_bind_btn, self.target_usb_manage_btn),
        ):
            side_tr = "Kaynak" if side == "source" else "Hedef"
            bindings = self._get_side_bindings(side)
            raw_path = entry.get().strip() if entry else ""
            if bindings:
                if len(bindings) == 1:
                    b0 = bindings[0]
                    ser = str(b0.get("hardware_serial") or b0.get("volume_serial") or "")
                    ser_tail = f" • Seri: ...{ser[-6:]}" if ser else ""
                    txt = f"🔒 {side_tr} USB: {format_usb_display_name(b0)}{ser_tail}"
                else:
                    names = ", ".join(format_usb_display_name(b) for b in bindings[:2])
                    extra = f" +{len(bindings) - 2}" if len(bindings) > 2 else ""
                    txt = f"🔒 {side_tr} USB: {len(bindings)} USB Tanıtıldı ({names}{extra})"
                lbl_w.configure(text=txt, text_color="#81c784")
                mgr_btn.configure(text=f"⚙️ USB Yönet ({len(bindings)})")
                if bind_btn.winfo_manager():
                    bind_btn.pack_forget()
            else:
                live_usb = get_drive_usb_identity(raw_path) if raw_path else None
                if live_usb:
                    lbl_w.configure(
                        text=f"⚠️ {side_tr} USB henüz donanım kimliğine kilitli değil ({live_usb.get('drive_letter', '')}:)",
                        text_color="#ffb74d",
                    )
                    if not bind_btn.winfo_manager():
                        bind_btn.pack(side="right", padx=(4, 4))
                else:
                    lbl_w.configure(text="", text_color="#90a4ae")
                    if bind_btn.winfo_manager():
                        bind_btn.pack_forget()
                mgr_btn.configure(text="🔌 USB Yönet")

    def _load_rule_usb_into_form(self, rule):
        """Tablodan seçilen kuralın USB bağlamalarını form durumuna yükler ve rozetleri yeniler."""
        self._set_side_bindings("source", (rule or {}).get("source_usb_bindings") or [])
        self._set_side_bindings("target", (rule or {}).get("target_usb_bindings") or [])
        mode = str((rule or {}).get("multi_usb_mode") or "ask").strip().lower()
        self._form_multi_usb_mode = mode if mode in VALID_MULTI_USB_MODES else "ask"
        self._refresh_usb_form_badges()

    def _attach_form_usb_fields_to_rule(self, rule_dict):
        """read_rule_from_inputs ile üretilen kural sözlüğüne kaynak/hedef USB bağlamalarını ve göreli yolları ekler."""
        src_disp = rule_dict.get("source_display", "")
        tgt_dir = rule_dict.get("target_dir", "")
        src_bindings = self._get_side_bindings("source")
        tgt_bindings = self._get_side_bindings("target")

        if not src_bindings and src_disp and get_drive_usb_identity(src_disp):
            self._auto_capture_usb_for_path("source", src_disp)
            src_bindings = self._get_side_bindings("source")
        if not tgt_bindings and tgt_dir and get_drive_usb_identity(tgt_dir):
            self._auto_capture_usb_for_path("target", tgt_dir)
            tgt_bindings = self._get_side_bindings("target")

        _, src_rel = split_usb_path(rule_dict.get("source_path") or src_disp)
        _, tgt_rel = split_usb_path(tgt_dir)
        rule_dict["source_usb_bindings"] = src_bindings
        rule_dict["target_usb_bindings"] = tgt_bindings
        rule_dict["source_rel_path"] = src_rel if src_bindings else ""
        rule_dict["target_rel_path"] = tgt_rel if tgt_bindings else ""
        rule_dict["multi_usb_mode"] = getattr(self, "_form_multi_usb_mode", "ask") or "ask"
        return rule_dict

    @staticmethod
    def _format_rule_usb_badge(rule):
        """Kurallar tablosundaki USB sütunu için kompakt kilit/adet rozet metni döndürür."""
        src_n = len([b for b in ((rule or {}).get("source_usb_bindings") or []) if isinstance(b, dict) and b.get("usb_key")])
        tgt_n = len([b for b in ((rule or {}).get("target_usb_bindings") or []) if isinstance(b, dict) and b.get("usb_key")])
        if src_n and tgt_n:
            return f"🔒 K:{src_n} / H:{tgt_n}"
        if src_n:
            return f"🔒 K:{src_n} USB"
        if tgt_n:
            return f"🔒 H:{tgt_n} USB"
        return "-"

    def _resolve_profile_device_usb_key(self, dev_name, dev_type):
        """Seçili profil cihazı bir USB ise bağlı cihaz listesinden veya mevcut profilden device_usb_key döndürür."""
        if str(dev_type or "").upper() != "USB":
            return ""
        devices = getattr(getattr(self, "app_ref", None), "device_list", []) or []
        for dev in devices:
            if dev.get("type") == "USB" and str(dev.get("name", "")).lower() == str(dev_name or "").lower():
                ukey = str(dev.get("usb_key") or (dev.get("usb_identity") or {}).get("usb_key") or "").strip()
                if ukey:
                    return ukey
        existing = getattr(self, "existing_profile", None) or {}
        if str(existing.get("device_type") or "").upper() == "USB":
            return str(existing.get("device_usb_key") or "").strip()
        return ""

    @staticmethod
    def _template_separates_by_usb(options):
        """Dinamik hedef şablonunda veya Python kuralında USB ayrımı ({USB_NAME}/{USB_SERIAL}) kullanılıp kullanılmadığını döndürür."""
        if not isinstance(options, dict):
            return False
        mode = str(options.get("template_mode") or "off").strip().lower()
        if mode == "tokens":
            pat = str(options.get("template_pattern") or "")
            return any(tok in pat for tok in ("{USB_NAME}", "{USB_SERIAL}"))
        if mode == "python":
            code = str(options.get("python_rule_code") or "")
            return bool(re.search(r"\b(usb_name|usb_serial)\b", code))
        return False

    def _confirm_multi_source_usb_deleted_risk(self, profile_options):
        """Çoklu kaynak USB + Silinen Dosya Koruması birlikte kullanılıyor ve USB şablon ayrımı yoksa kullanıcıdan onay alır."""
        if not isinstance(profile_options, dict):
            return True
        if not (profile_options.get("versioning_enabled", True) and profile_options.get("version_protect_deleted", False)):
            return True
        if self._template_separates_by_usb(profile_options):
            return True
        risky_rules = [
            str(r.get("rule_name") or "Kural")
            for r in getattr(self, "rules", [])
            if r.get("is_active", True)
            and len(r.get("source_usb_bindings") or []) >= 2
            and BackupAnalyzer.is_rule_deleted_protected(r, profile_options)
        ]
        if not risky_rules:
            return True
        return bool(messagebox.askyesno(
            "Güvenlik Uyarısı — Çoklu Kaynak USB ve Silinen Dosya Koruması",
            "Şu kurallarda birden fazla Kaynak USB tanıtılmış ve profilde 'Kaynakta Silinen Dosyaları Koru' açık:\n\n"
            + "\n".join(f"• {rn}" for rn in risky_rules[:6])
            + "\n\nİki farklı USB aynı hedef klasöre yedeklendiğinde, yalnızca diğer USB'de bulunan dosyalar "
            "'kaynakta silindi' sanılıp '_ib_versions' arşivine taşınabilir.\n\n"
            "💡 Öneri: 'Dinamik Hedef' sekmesinde şablona '{USB_NAME}' ekleyin (ör. {USB_NAME}\\{REL_PATH}).\n\n"
            "Profili yine de bu ayarlarla kaydetmek istiyor musunuz?",
            icon="warning",
            parent=self,
        ))
