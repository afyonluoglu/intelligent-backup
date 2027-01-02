import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
from ib_core.ib_mtp_service import MTPService
from ib_ui.dialogs.ib_phone_picker_dialog import PhoneFolderPickerDialog
from ib_ui.dialogs.ib_mask_list_dialog import format_mask_summary
from ib_ui.dialogs.ib_profile_tabs import ProfileTabsMixin
from ib_ui.dialogs.ib_profile_usb_mixin import ProfileUsbMixin
from ib_ui.dialogs.ib_profile_validators import ProfileValidationMixin
from ib_core.ib_safety_utils import is_circular_backup_path

PROFILE_TABLE_FONT_SIZE = 14
PROFILE_TABLE_HEADING_FONT_SIZE = 14


class ProfileDialog(ctk.CTkToplevel, ProfileTabsMixin, ProfileUsbMixin, ProfileValidationMixin):
    """Yedekleme profillerini ve çoklu Kaynak-Hedef + Maske kurallarını oluşturma/düzenleme penceresi."""

    def __init__(self, parent, db, existing_profile=None, initial_source_parts=None,
                 initial_target_dir="", on_saved_callback=None,
                 initial_include_mask=None, initial_include_subfolders=None, initial_rules=None):
        """Profil yönetim penceresini başlatır."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = db
        self.existing_profile = existing_profile
        self.original_name = existing_profile["name"] if existing_profile else None
        self.profile_options = dict(existing_profile.get("options", {})) if existing_profile else {}
        self.on_saved_callback = on_saved_callback

        self.rules = []
        if existing_profile and "rules" in existing_profile:
            for r in existing_profile["rules"]:
                self.rules.append(dict(r))
        self._init_usb_form_state()

        self.title("🗂️ Yedekleme Profili Oluştur / Düzenle")
        self.geometry("1080x850+200+10")
        self.minsize(960, 640)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.on_cancel_close)
        self.bind("<Escape>", lambda _e: self.tabview.set("📋 Kurallar") if hasattr(self, "tabview") else None)

        self.build_ui()

        if existing_profile:
            self.profile_name_entry.insert(0, existing_profile["name"])
            self.refresh_rules_table()

        if initial_source_parts:
            self.set_source_path_parts(initial_source_parts)
            if not existing_profile:
                self._match_device_combo_to_path("\\".join(initial_source_parts))
        if initial_target_dir:
            self.target_entry.delete(0, "end")
            self.target_entry.insert(0, initial_target_dir)
            self._auto_capture_usb_for_path("target", initial_target_dir)
        if initial_include_mask is not None:
            self.include_entry.delete(0, "end")
            self.include_entry.insert(0, str(initial_include_mask or "*.*"))
        if initial_include_subfolders is not None:
            self.include_subfolders_var.set(bool(initial_include_subfolders))

        self._refresh_usb_form_badges()
        self._capture_initial_state()
        if initial_rules:
            self._append_initial_rules(initial_rules)
        else:
            self._refresh_all_control_states()
        self.after(50, self._refresh_placeholders)

    def build_ui(self):
        """Profil düzenleme penceresinin tüm arayüz bileşenlerini oluşturur."""
        # 1. Üst Bölüm: Profil Adı ve Kaynak Cihaz Seçimi
        top_card = ctk.CTkFrame(self)
        top_card.pack(fill="x", padx=15, pady=(12, 6))

        ctk.CTkLabel(
            top_card,
            text="🗂️ Profil Adı:",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(12, 6), pady=10)

        self.profile_name_entry = ctk.CTkEntry(
            top_card,
            placeholder_text="Örn: Aylık Telefon Yedeğim...",
            width=300,
            font=ctk.CTkFont(size=13)
        )
        self.profile_name_entry.pack(side="left", padx=6, pady=10)

        ctk.CTkLabel(
            top_card,
            text="📱 Kaynak Cihaz:",
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(18, 6), pady=10)

        self.device_combo_var = ctk.StringVar()
        self.device_combo = ctk.CTkComboBox(
            top_card,
            variable=self.device_combo_var,
            values=[],
            width=320,
            font=ctk.CTkFont(size=13),
            command=lambda _val: self._refresh_all_control_states()
        )
        self.device_combo.pack(side="left", padx=6, pady=10)
        self.device_combo_var.trace_add("write", lambda *_: self._refresh_all_control_states())
        self.populate_device_combo()

        # 2. Orta Bölüm: 3 Sekmeli Profil Yönetimi
        self._build_profile_tabs()

        # 3. En Alt Bar: Profili Kopyala, Kaydet ve Kapat
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=15, pady=(4, 12))

        ctk.CTkButton(
            footer,
            text="📋 Profili Kopyala",
            fg_color="#37474f",
            hover_color="#455a64",
            width=160,
            height=38,
            command=self.open_clone_profile_dialog
        ).pack(side="left")

        cancel_btn = ctk.CTkButton(
            footer,
            text="İptal",
            fg_color="#555555",
            hover_color="#444444",
            width=120,
            height=38,
            command=self.on_cancel_close
        )
        cancel_btn.pack(side="right", padx=(8, 0))

        save_btn = ctk.CTkButton(
            footer,
            text="💾 Profili Kaydet ve Kapat",
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=230,
            height=38,
            command=self.save_profile_and_close
        )
        save_btn.pack(side="right")

    def populate_device_combo(self):
        """Ana ekrandaki cihaz listesini ve varsa profilin kayıtlı cihazını açılır listeye doldurur."""
        device_labels = []
        for dev in getattr(self.app_ref, "device_list", []):
            device_labels.append(f"[{dev['type']}] {dev['name']}")

        saved_dev_name = ""
        saved_dev_type = "MTP"
        if self.existing_profile:
            saved_dev_name = (self.existing_profile.get("device_name") or "").strip()
            saved_dev_type = (self.existing_profile.get("device_type") or "MTP").strip()

        selected_label = ""
        if saved_dev_name:
            saved_label = f"[{saved_dev_type}] {saved_dev_name}"
            for lbl in device_labels:
                if saved_dev_name.lower() in lbl.lower():
                    selected_label = lbl
                    break
            if not selected_label:
                device_labels.insert(0, saved_label)
                selected_label = saved_label
        else:
            main_choice = self.app_ref.drive_var.get().strip() if hasattr(self.app_ref, "drive_var") else ""
            if main_choice and main_choice in device_labels:
                selected_label = main_choice
            elif device_labels:
                selected_label = device_labels[0]

        self.device_combo.configure(values=device_labels if device_labels else ["[MTP] Cihaz Seçilmedi"])
        self.device_combo_var.set(selected_label or (device_labels[0] if device_labels else ""))

    def extract_selected_device_info(self):
        """Cihaz ComboBox'ında seçili olan etiketten (device_name, device_type) çiftini döndürür."""
        raw = self.device_combo_var.get().strip()
        if not raw or "Cihaz Seçilmedi" in raw:
            return "", "MTP"
        if raw.startswith("[") and "]" in raw:
            right_bracket = raw.find("]")
            dev_type = raw[1:right_bracket].strip() or "MTP"
            dev_name = raw[right_bracket + 1:].strip()
            return dev_name, dev_type
        return raw, "MTP"

    def _auto_suggest_rule_name_if_empty(self, source_path):
        """Kural adı kutusu boşsa seçilen kaynak klasörün son adından benzersiz bir varsayılan ad önerir."""
        if not hasattr(self, "rule_name_entry") or self.rule_name_entry.get().strip():
            return
        sel = self.rules_tree.selection() if hasattr(self, "rules_tree") else ()
        sel_idx = self.rules_tree.index(sel[0]) if sel else None
        candidate = self._generate_unique_rule_name(source_path, exclude_index=sel_idx)
        self.rule_name_entry.delete(0, "end")
        self.rule_name_entry.insert(0, candidate)

    def set_source_path_parts(self, path_parts):
        """Kaynak klasör giriş kutusuna klasör yolu dizisini yazar ve boşsa kural adı önerir."""
        if not path_parts:
            return
        display_str = "\\".join(path_parts)
        self.source_entry.delete(0, "end")
        self.source_entry.insert(0, display_str)
        self._auto_suggest_rule_name_if_empty(path_parts)
        self._auto_capture_usb_for_path("source", display_str)
        self._refresh_all_control_states()

    def browse_source_folder(self):
        """Bilgisayardaki yerel disk veya USB bellekten kaynak klasör seçme penceresini açar."""
        current_src = self.source_entry.get().strip()
        initial_dir = current_src if current_src and os.path.isdir(current_src) else None

        chosen = filedialog.askdirectory(
            title="Yedeklenecek Kaynak Bilgisayar / Disk Klasörünü Seçin",
            initialdir=initial_dir,
            parent=self
        )
        if chosen:
            norm_chosen = os.path.normpath(chosen)
            self.source_entry.delete(0, "end")
            self.source_entry.insert(0, norm_chosen)
            self._auto_suggest_rule_name_if_empty(norm_chosen)
            self._auto_capture_usb_for_path("source", norm_chosen)

            # Seçilen klasör bir yerel sürücüdeyse (Örn: C:\) ve cihaz listesinde bu disk varsa otomatik eşleştir
            drive_prefix = os.path.splitdrive(norm_chosen)[0].upper()
            if drive_prefix:
                for val in self.device_combo.cget("values") or []:
                    if f"({drive_prefix})" in val.upper():
                        self.device_combo_var.set(val)
                        break
            self._refresh_all_control_states()

    def open_phone_folder_picker(self):
        """Kaynak Cihaz kutusunda seçili olan MTP telefon cihazından klasör seçme penceresini açar."""
        dev_name, dev_type = self.extract_selected_device_info()
        if not dev_name or dev_type != "MTP":
            messagebox.showwarning(
                "Uyarı",
                "Lütfen 'Kaynak Cihaz' kutusundan bir telefon ([MTP]) cihazı seçin.",
                parent=self
            )
            return

        devices = getattr(self.app_ref, "device_list", []) or []
        mtp_device = next(
            (d for d in devices if d.get("type") == "MTP" and d.get("name", "").lower() == dev_name.lower()),
            None
        )
        if not mtp_device:
            mtp_device = next(
                (d for d in MTPService.get_mtp_devices() if d.get("name", "").lower() == dev_name.lower()),
                None
            )
        if not mtp_device:
            mtp_device = {"name": dev_name, "path": f"\\\\{dev_name}", "type": "MTP"}

        PhoneFolderPickerDialog(self, self.app_ref, self.set_source_path_parts, mtp_device=mtp_device)

    def browse_target_folder(self):
        """Bilgisayardan hedef klasör seçme penceresini açar."""
        initial_dir = self.target_entry.get().strip()
        if not initial_dir or not os.path.isdir(initial_dir):
            recents = self.db.get_recent_destinations()
            initial_dir = recents[0] if recents else ""

        chosen = filedialog.askdirectory(
            title="Hedef Bilgisayar Klasörünü Seçin",
            initialdir=initial_dir if initial_dir and os.path.isdir(initial_dir) else None,
            parent=self
        )
        if chosen:
            norm_chosen = os.path.normpath(chosen)
            self.target_entry.delete(0, "end")
            self.target_entry.insert(0, norm_chosen)
            self._auto_capture_usb_for_path("target", norm_chosen)
            self._refresh_all_control_states()

    def read_rule_from_inputs(self, require_name=True, exclude_index=None):
        """Formdaki giriş kutularını doğrulayarak (zorunlu ve benzersiz kural adı dahil) kural sözlüğü döndürür."""
        rule_name = self.rule_name_entry.get().strip() if hasattr(self, "rule_name_entry") else ""
        src_text = self.source_entry.get().strip().replace("/", "\\")
        target_text = self.target_entry.get().strip()
        inc_text = self.include_entry.get().strip() or "*.*"
        exc_text = self.exclude_entry.get().strip()

        if require_name:
            if not rule_name:
                messagebox.showwarning("Eksik Bilgi", "Lütfen bu kural için bir Kural Adı girin.", parent=self)
                if hasattr(self, "rule_name_entry"):
                    self.rule_name_entry.focus_set()
                return None
            for i, existing in enumerate(self.rules):
                if exclude_index is not None and i == exclude_index:
                    continue
                if str(existing.get("rule_name") or "").strip().lower() == rule_name.lower():
                    messagebox.showwarning(
                        "Yinelenen Kural Adı",
                        f"Bu profilde '{rule_name}' adında bir kural zaten mevcut.\nLütfen farklı bir kural adı girin.",
                        parent=self,
                    )
                    if hasattr(self, "rule_name_entry"):
                        self.rule_name_entry.focus_set()
                    return None

        if not src_text:
            messagebox.showwarning("Eksik Bilgi", "Lütfen telefondaki veya bilgisayardaki kaynak klasörü belirtin.", parent=self)
            return None
        if not target_text:
            messagebox.showwarning("Eksik Bilgi", "Lütfen hedef klasörü belirtin.", parent=self)
            return None

        src_parts = [p.strip() for p in src_text.split("\\") if p.strip()]
        display_str = "\\".join(src_parts)
        if len(src_parts) == 1 and src_parts[0].endswith(":"):
            display_str = src_parts[0] + "\\"
        norm_target = os.path.normpath(target_text)
        if is_circular_backup_path(display_str, norm_target):
            messagebox.showwarning(
                "Döngüsel Yedekleme Engellendi",
                "Hedef klasör, kaynak klasörle aynı veya kaynak klasörün alt klasörü olamaz.\n\n"
                f"Kaynak: {display_str}\nHedef: {norm_target}",
                parent=self
            )
            return None
        return self._attach_form_usb_fields_to_rule({
            "rule_name": rule_name,
            "source_path": src_parts,
            "source_display": display_str,
            "target_dir": norm_target,
            "include_mask": inc_text,
            "exclude_mask": exc_text,
            "include_subfolders": bool(self.include_subfolders_var.get()),
            "is_active": bool(self.rule_active_var.get())
        })

    def add_rule_to_list(self):
        """Formdaki bilgileri yeni bir kural olarak tabloya ekler."""
        rule = self.read_rule_from_inputs(require_name=True)
        if not rule:
            return
        self.rules.append(rule)
        self.refresh_rules_table()
        self.clear_rule_inputs()

    def update_selected_rule(self):
        """Tabloda seçili olan kuralı formdaki yeni bilgilerle günceller."""
        sel = self.rules_tree.selection()
        if not sel:
            messagebox.showwarning("Uyarı", "Lütfen tablodan güncellenecek kuralı seçin.", parent=self)
            return
        idx = self.rules_tree.index(sel[0])
        rule = self.read_rule_from_inputs(require_name=True, exclude_index=idx)
        if not rule:
            return
        old_rname = str(self.rules[idx].get("rule_name") or "").strip()
        if "id" in self.rules[idx]:
            rule["id"] = self.rules[idx]["id"]
        self.rules[idx] = rule
        self._sync_deleted_rule_rename(old_rname, rule.get("rule_name", ""))
        self.refresh_rules_table()
        children = self.rules_tree.get_children()
        if 0 <= idx < len(children):
            self.rules_tree.selection_set(children[idx])
        self._refresh_all_control_states()

    def delete_selected_rule(self):
        """Tabloda seçili olan kuralı listeden kaldırır."""
        sel = self.rules_tree.selection()
        if not sel:
            messagebox.showwarning("Uyarı", "Lütfen tablodan silinecek kuralı seçin.", parent=self)
            return
        idx = self.rules_tree.index(sel[0])
        if 0 <= idx < len(self.rules):
            removed_rname = str(self.rules[idx].get("rule_name") or "").strip()
            del self.rules[idx]
            self._sync_deleted_rule_remove(removed_rname)
            self.refresh_rules_table()
            self.clear_rule_inputs()

    def _refresh_placeholders(self):
        """Boş olan giriş kutularında placeholder metinlerini görünür hale getirir."""
        self.focus_set()
        for entry in (
            self.profile_name_entry,
            getattr(self, "rule_name_entry", None),
            self.source_entry,
            self.target_entry,
            self.include_entry,
            self.exclude_entry,
            getattr(self, "min_size_entry", None),
            getattr(self, "max_size_entry", None),
            getattr(self, "recent_days_entry", None),
            getattr(self, "date_from_entry", None),
            getattr(self, "date_to_entry", None),
            getattr(self, "template_pattern_entry", None),
            getattr(self, "version_max_count_entry", None),
            getattr(self, "version_retention_days_entry", None),
            getattr(self, "version_deleted_retention_days_entry", None),
            getattr(self, "version_max_file_mb_entry", None),
            getattr(self, "version_max_quota_gb_entry", None),
        ):
            if entry is not None and not entry.get() and hasattr(entry, "_activate_placeholder"):
                entry._activate_placeholder()

    def clear_rule_inputs(self):
        """Kural giriş kutularını varsayılan değerlere sıfırlar."""
        if hasattr(self, "rule_name_entry"):
            self.rule_name_entry.delete(0, "end")
        self.source_entry.delete(0, "end")
        self.target_entry.delete(0, "end")
        self.include_entry.delete(0, "end")
        self.include_entry.insert(0, "*.*")
        self.exclude_entry.delete(0, "end")
        self.include_subfolders_var.set(True)
        self.rule_active_var.set(True)
        self._init_usb_form_state()
        self._refresh_usb_form_badges()
        for item in self.rules_tree.selection():
            self.rules_tree.selection_remove(item)
        self._refresh_placeholders()
        self._refresh_all_control_states()

    def refresh_rules_table(self):
        """Profildeki kurallar tablosunu yeniden doldurur."""
        for item in self.rules_tree.get_children():
            self.rules_tree.delete(item)

        for rule in self.rules:
            src_disp = rule.get("source_display") or "\\".join(rule.get("source_path", []))
            inc_sub_txt = "✅ Evet" if rule.get("include_subfolders", True) else "❌ Hayır"
            active_txt = "✅ Aktif" if rule.get("is_active", True) else "⏸️ Pasif"
            self.rules_tree.insert(
                "",
                "end",
                values=(
                    rule.get("rule_name", ""),
                    src_disp,
                    rule.get("target_dir", ""),
                    self._format_rule_usb_badge(rule),
                    format_mask_summary(rule.get("include_mask", "*.*")),
                    format_mask_summary(rule.get("exclude_mask", "")),
                    inc_sub_txt,
                    active_txt,
                    self._format_rule_deleted_badge(rule)
                )
            )

    def on_rule_row_selected(self, event):
        """Tablodan bir kural seçildiğinde bilgileri düzenleme kutularına doldurur."""
        sel = self.rules_tree.selection()
        if not sel:
            return
        idx = self.rules_tree.index(sel[0])
        if 0 <= idx < len(self.rules):
            rule = self.rules[idx]
            if hasattr(self, "rule_name_entry"):
                self.rule_name_entry.delete(0, "end")
                self.rule_name_entry.insert(0, rule.get("rule_name", ""))
            src_disp = rule.get("source_display") or "\\".join(rule.get("source_path", []))
            self.source_entry.delete(0, "end")
            self.source_entry.insert(0, src_disp)

            self.target_entry.delete(0, "end")
            self.target_entry.insert(0, rule.get("target_dir", ""))

            self.include_entry.delete(0, "end")
            self.include_entry.insert(0, rule.get("include_mask", "*.*"))

            self.exclude_entry.delete(0, "end")
            self.exclude_entry.insert(0, rule.get("exclude_mask", ""))

            self.include_subfolders_var.set(bool(rule.get("include_subfolders", True)))
            self.rule_active_var.set(bool(rule.get("is_active", True)))
            self._load_rule_usb_into_form(rule)
        self._refresh_all_control_states()

    def collect_profile_options(self):
        """Sekmelerdeki gelişmiş filtre ve profil seçeneklerini sözlük olarak toplar."""
        opts = dict(getattr(self, "profile_options", {}))

        def _parse_float(ent):
            txt = ent.get().strip().replace(",", ".") if ent else ""
            if not txt:
                return None
            try:
                val = float(txt)
                return val if val >= 0 else None
            except ValueError:
                return None

        def _parse_int(ent):
            txt = ent.get().strip() if ent else ""
            if not txt:
                return None
            try:
                val = int(txt)
                return val if val >= 0 else None
            except ValueError:
                return None

        if hasattr(self, "min_size_entry"):
            opts["min_size_mb"] = _parse_float(self.min_size_entry)
            opts["max_size_mb"] = _parse_float(self.max_size_entry)
            opts["recent_days"] = _parse_int(self.recent_days_entry)
            opts["date_from"] = self.date_from_entry.get().strip()
            opts["date_to"] = self.date_to_entry.get().strip()
            opts["skip_dot_folders"] = bool(self.skip_dot_folders_var.get())
            opts["skip_hidden_system"] = bool(self.skip_hidden_system_var.get())
        if hasattr(self, "template_mode_var"):
            opts["template_mode"] = self.template_mode_var.get()
            opts["template_pattern"] = self.template_pattern_entry.get().strip()
            opts["python_rule_code"] = getattr(self, "_python_rule_code", "")
        if hasattr(self, "retry_count_entry"):
            rc = _parse_int(self.retry_count_entry)
            rd = _parse_int(self.retry_delay_entry)
            opts["retry_count"] = max(0, min(10, rc if rc is not None else 2))
            opts["retry_delay_sec"] = max(1, min(30, rd if rd is not None else 2))
        if hasattr(self, "versioning_enabled_var"):
            opts["versioning_enabled"] = bool(self.versioning_enabled_var.get())
            opts["version_protect_deleted"] = (
                bool(self.version_protect_deleted_var.get())
                if hasattr(self, "version_protect_deleted_var")
                else False
            )
            self._apply_deleted_scope_options(opts)
            vmc = _parse_int(self.version_max_count_entry)
            vrd = _parse_int(self.version_retention_days_entry)
            vdrd = _parse_int(getattr(self, "version_deleted_retention_days_entry", None))
            vmf = _parse_float(getattr(self, "version_max_file_mb_entry", None))
            vmq = _parse_float(getattr(self, "version_max_quota_gb_entry", None))
            opts["version_max_count"] = vmc if (vmc is not None and vmc >= 1) else None
            opts["version_retention_days"] = vrd if (vrd is not None and vrd >= 1) else None
            opts["version_deleted_retention_days"] = vdrd if (vdrd is not None and vdrd >= 1) else None
            opts["version_max_file_mb"] = vmf if (vmf is not None and vmf > 0) else None
            opts["version_max_quota_gb"] = vmq if (vmq is not None and vmq > 0) else None
        return opts

    def _form_matches_any_rule(self):
        """Form kutularındaki değerlerin mevcut kurallardan biriyle birebir eşleşip eşleşmediğini döndürür."""
        rname = self.rule_name_entry.get().strip().lower() if hasattr(self, "rule_name_entry") else ""
        src = self.source_entry.get().strip().replace("/", "\\").lower()
        tgt = os.path.normpath(self.target_entry.get().strip()).lower()
        inc = self.include_entry.get().strip() or "*.*"
        exc = self.exclude_entry.get().strip()
        sub = bool(self.include_subfolders_var.get())
        act = bool(self.rule_active_var.get())
        for r in self.rules:
            if (
                str(r.get("rule_name", "")).strip().lower() == rname
                and str(r.get("source_display", "")).strip().lower() == src
                and os.path.normpath(str(r.get("target_dir", ""))).lower() == tgt
                and (r.get("include_mask", "*.*") or "*.*") == inc
                and (r.get("exclude_mask", "") or "") == exc
                and bool(r.get("include_subfolders", True)) == sub
                and bool(r.get("is_active", True)) == act
            ):
                return True
        return False

    def save_profile_and_close(self):
        """Profili ve kurallarını SQLite veritabanına kaydeder ve pencereyi kapatır."""
        prof_name = self.profile_name_entry.get().strip()
        if not prof_name:
            messagebox.showwarning("Eksik Bilgi", "Lütfen bir Profil Adı girin.", parent=self)
            return

        # 1) Seçili kuralda uygulanmamış değişiklik varsa kullanıcıyı uyar
        if self._is_selected_rule_modified():
            ans = messagebox.askyesnocancel(
                "Uygulanmamış Kural Değişikliği",
                "Seçili kuralın form alanlarında değişiklik yaptınız ancak 'Seçili Kuralı Güncelle' düğmesine basmadınız.\n\n"
                "• EVET: Formdaki değişiklikleri seçili kurala uygular ve profili kaydeder.\n"
                "• HAYIR: Formdaki değişiklikleri yoksayar, kuralı eski haliyle koruyarak profili kaydeder.\n"
                "• İPTAL: Kaydetmeden düzenleme ekranına döner.",
                parent=self
            )
            if ans is None:
                return
            if ans is True:
                sel = self.rules_tree.selection()
                idx = self.rules_tree.index(sel[0]) if sel else None
                updated_rule = self.read_rule_from_inputs(require_name=True, exclude_index=idx)
                if not updated_rule:
                    return
                if idx is not None and 0 <= idx < len(self.rules):
                    old_rname = str(self.rules[idx].get("rule_name") or "").strip()
                    if "id" in self.rules[idx]:
                        updated_rule["id"] = self.rules[idx]["id"]
                    self.rules[idx] = updated_rule
                    self._sync_deleted_rule_rename(old_rname, updated_rule.get("rule_name", ""))
                    self.refresh_rules_table()

        # 2) Tablo boş değilken seçimsiz formda mevcut kurallarla eşleşmeyen yeni bir kural doldurulup '+ Ekle' unutulduysa uyar
        elif (
            not self.rules_tree.selection()
            and self.rules
            and self.source_entry.get().strip()
            and self.target_entry.get().strip()
            and not self._form_matches_any_rule()
        ):
            ans = messagebox.askyesnocancel(
                "Listeye Eklenmemiş Kural",
                "Form kutularında tabloya henüz eklenmemiş yeni bir kural bilgisi var ('+ Ekle' düğmesine basılmadı).\n\n"
                "• EVET: Bu yeni kuralı da listeye ekler ve profili kaydeder.\n"
                "• HAYIR: Formdaki bu kuralı eklemeden yalnızca tablodaki mevcut kuralları kaydeder.\n"
                "• İPTAL: Kaydetmeden düzenleme ekranına döner.",
                parent=self
            )
            if ans is None:
                return
            if ans is True:
                new_rule = self.read_rule_from_inputs()
                if not new_rule:
                    return
                self.rules.append(new_rule)
                self.refresh_rules_table()

        # Eğer tablo tamamen boşken kullanıcı kutuları doldurmuş ama "+ Ekle"ye basmayı unutmuşsa otomatik ekle
        if not self.rules and self.source_entry.get().strip() and self.target_entry.get().strip():
            auto_rule = self.read_rule_from_inputs()
            if auto_rule:
                self.rules.append(auto_rule)

        if not self.rules:
            messagebox.showwarning(
                "Kural Yok",
                "Lütfen profile en az bir Kaynak-Hedef kuralı ekleyin.",
                parent=self
            )
            return

        validation_err = self.validate_profile_before_save()
        if validation_err:
            messagebox.showwarning(
                "Geçersiz Profil Ayarları",
                "Aşağıdaki alanları düzeltmeden profil kaydedilemez:\n\n" + validation_err,
                parent=self
            )
            return

        profile_options = self.collect_profile_options()
        if not self._confirm_multi_source_usb_deleted_risk(profile_options):
            return
        if not self._confirm_profile_rename_if_needed(prof_name, profile_options):
            return

        try:
            dev_name, dev_type = self.extract_selected_device_info()
            dev_usb_key = self._resolve_profile_device_usb_key(dev_name, dev_type)
            self.db.save_profile(
                prof_name,
                self.rules,
                original_name=self.original_name,
                device_name=dev_name,
                device_type=dev_type,
                options=profile_options,
                device_usb_key=dev_usb_key,
            )
            for r in self.rules:
                if r.get("target_dir"):
                    self.db.add_recent_destination(r["target_dir"])
            if self.on_saved_callback:
                self.on_saved_callback(prof_name)
            self.destroy()
        except Exception as e:
            messagebox.showerror("Kaydetme Hatası", f"Profil kaydedilemedi:\n{e}", parent=self)

