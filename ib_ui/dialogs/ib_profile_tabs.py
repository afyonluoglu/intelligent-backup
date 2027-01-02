import os
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.dialogs.ib_mask_list_dialog import (
    MaskListEditorDialog,
    format_mask_btn_label,
    parse_mask_items,
)
from ib_ui.dialogs.ib_profile_extra_tabs import ProfileExtraTabsMixin
from ib_ui.dialogs.ib_rule_test_dialog import RuleTestDialog


class ProfileTabsMixin(ProfileExtraTabsMixin):
    """Profil penceresinin 4 sekmeli arayüz iskeletini, kural aktif/pasif ve test işlevlerini yöneten Mixin."""

    def _build_profile_tabs(self):
        """4 sekmeli CTkTabview yapısını oluşturur ve ilgili sekmeleri doldurur."""
        self.tabview = ctk.CTkTabview(self, height=490)
        self.tabview.pack(fill="both", expand=True, padx=15, pady=(2, 6))

        self.tab_rules = self.tabview.add("📋 Kurallar")
        self.tab_filters = self.tabview.add("🎯 Gelişmiş Filtreler")
        self.tab_templates = self.tabview.add("🧩 Dinamik Hedef & Dayanıklılık")
        self.tab_versioning = self.tabview.add("⏪ Versiyonlama & Saklama Politikası")

        self._build_rules_tab(self.tab_rules)
        self._build_filters_tab(self.tab_filters)
        self._build_templates_tab(self.tab_templates)
        self._build_versioning_tab(self.tab_versioning)

    def _build_rules_tab(self, parent):
        """1. Sekme: Kaynak-Hedef kural formu ve kurallar tablosunu oluşturur."""
        form_card = ctk.CTkFrame(parent)
        form_card.pack(fill="x", padx=6, pady=(4, 6))

        ctk.CTkLabel(
            form_card,
            text="➕ Kaynak - Hedef ve Maske Kuralı Tanımla",
            font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=12, pady=(8, 4))

        ctk.CTkLabel(
            form_card, text="Kural Adı:", font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=1, column=0, sticky="w", padx=12, pady=5)

        self.rule_name_entry = ctk.CTkEntry(
            form_card,
            placeholder_text="Örn: Kamera Fotoğrafları, WhatsApp Medya, Belgelerim...",
            width=480,
            font=ctk.CTkFont(size=13)
        )
        self.rule_name_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(6, 12), pady=5)

        ctk.CTkLabel(
            form_card, text="Kaynak Klasör (Tel / PC):", font=ctk.CTkFont(size=13)
        ).grid(row=2, column=0, sticky="w", padx=12, pady=5)

        self.source_entry = ctk.CTkEntry(
            form_card,
            placeholder_text="Örn: Dahili depolama\\DCIM\\Camera veya C:\\Belgelerim",
            width=480,
            font=ctk.CTkFont(size=13)
        )
        self.source_entry.grid(row=2, column=1, sticky="ew", padx=6, pady=5)

        ctk.CTkButton(
            form_card, text="📂 Bilgisayardan Gözat", width=180, command=self.browse_source_folder
        ).grid(row=2, column=2, padx=4, pady=5)

        self.pick_tree_btn = ctk.CTkButton(
            form_card, text="Telefondan Seç", width=140, fg_color="#3b5998", command=self.open_phone_folder_picker
        )
        self.pick_tree_btn.grid(row=2, column=3, padx=(4, 12), pady=5)

        src_usb_bar = ctk.CTkFrame(form_card, fg_color="transparent")
        src_usb_bar.grid(row=3, column=1, columnspan=3, sticky="ew", padx=(6, 12), pady=(0, 2))
        self.source_usb_status_lbl = ctk.CTkLabel(
            src_usb_bar, text="", font=ctk.CTkFont(size=11, weight="bold"), anchor="w"
        )
        self.source_usb_status_lbl.pack(side="left", fill="x", expand=True)
        self.source_usb_manage_btn = ctk.CTkButton(
            src_usb_bar, text="🔌 USB Yönet", width=128, height=24, fg_color="#37474f",
            hover_color="#455a64", font=ctk.CTkFont(size=11),
            command=lambda: self.open_usb_binding_manager("source")
        )
        self.source_usb_manage_btn.pack(side="right")
        self.source_usb_bind_btn = ctk.CTkButton(
            src_usb_bar, text="🔒 Şimdi Bağla", width=112, height=24, fg_color="#e65100",
            hover_color="#bf360c", font=ctk.CTkFont(size=11),
            command=lambda: self.bind_current_side_usb_now("source")
        )

        ctk.CTkLabel(
            form_card, text="Hedef Klasör:", font=ctk.CTkFont(size=13)
        ).grid(row=4, column=0, sticky="w", padx=12, pady=5)

        self.target_entry = ctk.CTkEntry(
            form_card,
            placeholder_text="Örn: D:\\Yedekler\\Kamera",
            width=480,
            font=ctk.CTkFont(size=13)
        )
        self.target_entry.grid(row=4, column=1, sticky="ew", padx=6, pady=5)

        ctk.CTkButton(
            form_card, text="📂 Bilgisayardan Gözat", width=180, command=self.browse_target_folder
        ).grid(row=4, column=2, padx=4, pady=5)

        tgt_usb_bar = ctk.CTkFrame(form_card, fg_color="transparent")
        tgt_usb_bar.grid(row=5, column=1, columnspan=3, sticky="ew", padx=(6, 12), pady=(0, 2))
        self.target_usb_status_lbl = ctk.CTkLabel(
            tgt_usb_bar, text="", font=ctk.CTkFont(size=11, weight="bold"), anchor="w"
        )
        self.target_usb_status_lbl.pack(side="left", fill="x", expand=True)
        self.target_usb_manage_btn = ctk.CTkButton(
            tgt_usb_bar, text="🔌 USB Yönet", width=128, height=24, fg_color="#37474f",
            hover_color="#455a64", font=ctk.CTkFont(size=11),
            command=lambda: self.open_usb_binding_manager("target")
        )
        self.target_usb_manage_btn.pack(side="right")
        self.target_usb_bind_btn = ctk.CTkButton(
            tgt_usb_bar, text="🔒 Şimdi Bağla", width=112, height=24, fg_color="#e65100",
            hover_color="#bf360c", font=ctk.CTkFont(size=11),
            command=lambda: self.bind_current_side_usb_now("target")
        )

        ctk.CTkLabel(
            form_card, text="Kopyalanacak:", font=ctk.CTkFont(size=13)
        ).grid(row=6, column=0, sticky="w", padx=12, pady=5)

        mask_subframe = ctk.CTkFrame(form_card, fg_color="transparent")
        mask_subframe.grid(row=6, column=1, columnspan=3, sticky="ew", padx=6, pady=5)

        self.include_entry = ctk.CTkEntry(
            mask_subframe, placeholder_text="Örn: *.jpg; *.mp4",
            width=150, font=ctk.CTkFont(size=13)
        )
        self.include_entry.pack(side="left", padx=(0, 4))
        self.include_entry.insert(0, "*.*")

        self.include_list_btn = ctk.CTkButton(
            mask_subframe, text="Liste", width=84, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=12),
            command=lambda: self.open_mask_list_editor("include"),
        )
        self.include_list_btn.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(mask_subframe, text="Hariç Tutulan:", font=ctk.CTkFont(size=13)).pack(side="left", padx=(2, 6))
        self.exclude_entry = ctk.CTkEntry(
            mask_subframe, placeholder_text="Örn: *.tmp; cache\\*",
            width=150, font=ctk.CTkFont(size=13)
        )
        self.exclude_entry.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self.exclude_list_btn = ctk.CTkButton(
            mask_subframe, text="Liste", width=78, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=12),
            command=lambda: self.open_mask_list_editor("exclude"),
        )
        self.exclude_list_btn.pack(side="left", padx=(0, 10))

        self.include_subfolders_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            mask_subframe, text="Alt Klasörler", variable=self.include_subfolders_var,
            font=ctk.CTkFont(size=12), command=self._refresh_all_control_states
        ).pack(side="left", padx=(2, 8))

        self.rule_active_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            mask_subframe, text="Aktif", variable=self.rule_active_var,
            font=ctk.CTkFont(size=12), command=self._refresh_all_control_states
        ).pack(side="left", padx=(2, 4))

        self._default_entry_fg = self.source_entry.cget("fg_color")
        self._error_entry_fg = ("#f8d7da", "#5c2323")
        for entry in (self.rule_name_entry, self.source_entry, self.target_entry, self.include_entry, self.exclude_entry):
            entry.bind("<KeyRelease>", lambda _e: self._refresh_all_control_states())
            entry.bind("<FocusOut>", lambda _e: self._refresh_all_control_states())

        rule_btn_bar = ctk.CTkFrame(form_card, fg_color="transparent")
        rule_btn_bar.grid(row=7, column=0, columnspan=4, sticky="ew", padx=12, pady=(4, 8))

        self.add_rule_btn = ctk.CTkButton(
            rule_btn_bar, text="➕ Ekle", fg_color="#2e7d32", hover_color="#1b5e20",
            width=115, command=self.add_rule_to_list
        )
        self.add_rule_btn.pack(side="left", padx=(0, 6))

        self.update_rule_btn = ctk.CTkButton(
            rule_btn_bar, text="🔄 Seçili Kuralı Güncelle", fg_color="#1f538d",
            width=180, command=self.update_selected_rule
        )
        self.update_rule_btn.pack(side="left", padx=6)

        self.toggle_rule_btn = ctk.CTkButton(
            rule_btn_bar, text="⏯️ Aktif/Pasif", fg_color="#6a1b9a", hover_color="#4a148c",
            width=125, command=self.toggle_selected_rule_active
        )
        self.toggle_rule_btn.pack(side="left", padx=6)

        self.test_rule_btn = ctk.CTkButton(
            rule_btn_bar, text="🧪 Kuralı Test Et", fg_color="#555555", hover_color="#555555",
            width=135, state="disabled", command=self.open_rule_test_dialog
        )
        self.test_rule_btn.pack(side="left", padx=6)

        self.delete_rule_btn = ctk.CTkButton(
            rule_btn_bar, text="🗑️ Sil", fg_color="#b71c1c", hover_color="#7f0000",
            width=95, command=self.delete_selected_rule
        )
        self.delete_rule_btn.pack(side="left", padx=6)

        ctk.CTkButton(
            rule_btn_bar, text="🧹 Temizle", fg_color="#555555", hover_color="#444444",
            width=105, command=self.clear_rule_inputs
        ).pack(side="left", padx=6)

        self.pending_rule_notice_label = ctk.CTkLabel(
            form_card,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffb74d",
            anchor="w",
            height=18
        )
        self.pending_rule_notice_label.grid(row=8, column=0, columnspan=4, sticky="w", padx=12, pady=(0, 6))

        form_card.grid_columnconfigure(1, weight=1)

        table_card = ctk.CTkFrame(parent)
        table_card.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        ctk.CTkLabel(
            table_card,
            text="📋 Profildeki Kaynak - Hedef Kuralları (Düzenlemek için satıra tıklayın)",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=12, pady=(6, 4))

        tree_wrap = tk.Frame(table_card, bg="#2b2b2b")
        tree_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        scroll_y = ttk.Scrollbar(tree_wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("ProfileRules.Treeview", font=("Segoe UI", 13), rowheight=32)
        apply_treeview_heading_style(style, "ProfileRules.Treeview.Heading", font=("Segoe UI", 13, "bold"))

        self.rules_tree = ttk.Treeview(
            tree_wrap,
            columns=("rule_name", "source", "target", "usb", "include", "exclude", "subfolders", "active", "del_protect"),
            style="ProfileRules.Treeview",
            show="headings",
            yscrollcommand=scroll_y.set,
            selectmode="browse"
        )
        self.rules_tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.rules_tree.yview)

        self.rules_tree.heading("rule_name", text="🏷️ Kural Adı")
        self.rules_tree.heading("source", text="📂 Kaynak Klasör")
        self.rules_tree.heading("target", text="💻 Hedef Klasör")
        self.rules_tree.heading("usb", text="🔒 USB")
        self.rules_tree.heading("include", text="🎯 Kopyalanacak")
        self.rules_tree.heading("exclude", text="🚫 Hariç Tutulacak")
        self.rules_tree.heading("subfolders", text="📁 Alt Klasör")
        self.rules_tree.heading("active", text="Durum")
        self.rules_tree.heading("del_protect", text="🗑️ Silinen")

        self.rules_tree.column("rule_name", width=140, anchor="w")
        self.rules_tree.column("source", width=175, anchor="w")
        self.rules_tree.column("target", width=175, anchor="w")
        self.rules_tree.column("usb", width=90, anchor="center")
        self.rules_tree.column("include", width=105, anchor="w")
        self.rules_tree.column("exclude", width=120, anchor="w")
        self.rules_tree.column("subfolders", width=84, anchor="center")
        self.rules_tree.column("active", width=80, anchor="center")
        self.rules_tree.column("del_protect", width=92, anchor="center")
        self.rules_tree.bind("<<TreeviewSelect>>", self.on_rule_row_selected)
        self.rules_tree.bind("<Double-1>", self._on_rules_tree_double_click)

    def _build_filters_tab(self, parent):
        """2. Sekme: Gelişmiş Boyut, Tarih/Yaş ve Gizli/Nokta Klasör filtrelerini oluşturur."""
        opts = getattr(self, "profile_options", {}) or {}

        size_card = ctk.CTkFrame(parent)
        size_card.pack(fill="x", padx=8, pady=(8, 6))
        ctk.CTkLabel(
            size_card, text="📏 Dosya Boyutu Filtresi", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=14, pady=(10, 6))

        ctk.CTkLabel(size_card, text="Min Boyut (MB):", font=ctk.CTkFont(size=13)).grid(row=1, column=0, sticky="w", padx=14, pady=(4, 12))
        self.min_size_entry = ctk.CTkEntry(size_card, placeholder_text="Örn: 0.5 (Boş = Sınır yok)", width=180, font=ctk.CTkFont(size=13))
        self.min_size_entry.grid(row=1, column=1, sticky="w", padx=(6, 20), pady=(4, 12))
        if opts.get("min_size_mb") is not None:
            self.min_size_entry.insert(0, str(opts["min_size_mb"]))

        ctk.CTkLabel(size_card, text="Max Boyut (MB):", font=ctk.CTkFont(size=13)).grid(row=1, column=2, sticky="w", padx=8, pady=(4, 12))
        self.max_size_entry = ctk.CTkEntry(size_card, placeholder_text="Örn: 500 (Boş = Sınır yok)", width=180, font=ctk.CTkFont(size=13))
        self.max_size_entry.grid(row=1, column=3, sticky="w", padx=(6, 14), pady=(4, 12))
        if opts.get("max_size_mb") is not None:
            self.max_size_entry.insert(0, str(opts["max_size_mb"]))

        date_card = ctk.CTkFrame(parent)
        date_card.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            date_card, text="📅 Tarih / Yaş Filtresi", font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, columnspan=6, sticky="w", padx=14, pady=(10, 6))

        ctk.CTkLabel(date_card, text="Son X Gün:", font=ctk.CTkFont(size=13)).grid(row=1, column=0, sticky="w", padx=14, pady=(4, 12))
        self.recent_days_entry = ctk.CTkEntry(date_card, placeholder_text="Örn: 30", width=110, font=ctk.CTkFont(size=13))
        self.recent_days_entry.grid(row=1, column=1, sticky="w", padx=(6, 18), pady=(4, 12))
        if opts.get("recent_days") is not None:
            self.recent_days_entry.insert(0, str(opts["recent_days"]))

        ctk.CTkLabel(date_card, text="Başlangıç:", font=ctk.CTkFont(size=13)).grid(row=1, column=2, sticky="w", padx=6, pady=(4, 12))
        self.date_from_entry = ctk.CTkEntry(date_card, placeholder_text="YYYY-AA-GG", width=140, font=ctk.CTkFont(size=13))
        self.date_from_entry.grid(row=1, column=3, sticky="w", padx=(6, 18), pady=(4, 12))
        if opts.get("date_from"):
            self.date_from_entry.insert(0, str(opts["date_from"]))

        ctk.CTkLabel(date_card, text="Bitiş:", font=ctk.CTkFont(size=13)).grid(row=1, column=4, sticky="w", padx=6, pady=(4, 12))
        self.date_to_entry = ctk.CTkEntry(date_card, placeholder_text="YYYY-AA-GG", width=140, font=ctk.CTkFont(size=13))
        self.date_to_entry.grid(row=1, column=5, sticky="w", padx=(6, 14), pady=(4, 12))
        if opts.get("date_to"):
            self.date_to_entry.insert(0, str(opts["date_to"]))

        attr_card = ctk.CTkFrame(parent)
        attr_card.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(
            attr_card, text="🙈 Klasör ve Öznitelik Hariç Tutma", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=14, pady=(10, 6))

        self.skip_dot_folders_var = ctk.BooleanVar(value=bool(opts.get("skip_dot_folders", True)))
        ctk.CTkCheckBox(
            attr_card,
            text="Nokta ile başlayan klasörleri (.git, .venv, .vscode vb.) atla",
            variable=self.skip_dot_folders_var,
            font=ctk.CTkFont(size=13)
        ).pack(anchor="w", padx=18, pady=(4, 6))

        self.skip_hidden_system_var = ctk.BooleanVar(value=bool(opts.get("skip_hidden_system", True)))
        ctk.CTkCheckBox(
            attr_card,
            text="Gizli (Hidden) ve Sistem (System) öznitelikli öğeleri atla",
            variable=self.skip_hidden_system_var,
            font=ctk.CTkFont(size=13)
        ).pack(anchor="w", padx=18, pady=(2, 12))

        for ent in (
            self.min_size_entry, self.max_size_entry,
            self.recent_days_entry, self.date_from_entry, self.date_to_entry
        ):
            ent.bind("<KeyRelease>", lambda _e: self._refresh_all_control_states())
            ent.bind("<FocusOut>", lambda _e: self._refresh_all_control_states())

    def toggle_selected_rule_active(self):
        """Tabloda seçili kuralın aktif/pasif durumunu tek tıkla tersine çevirir."""
        sel = self.rules_tree.selection()
        if not sel:
            return
        idx = self.rules_tree.index(sel[0])
        if 0 <= idx < len(self.rules):
            new_state = not bool(self.rules[idx].get("is_active", True))
            self.rules[idx]["is_active"] = new_state
            self.rule_active_var.set(new_state)
            self.refresh_rules_table()
            children = self.rules_tree.get_children()
            if 0 <= idx < len(children):
                self.rules_tree.selection_set(children[idx])
            self._refresh_all_control_states()

    def _update_mask_list_buttons(self):
        """Kopyalanacak ve Hariç Tutulan liste butonlarının öğe sayısını ve vurgusunu günceller."""
        for btn_attr, entry_attr in (("include_list_btn", "include_entry"), ("exclude_list_btn", "exclude_entry")):
            btn = getattr(self, btn_attr, None)
            ent = getattr(self, entry_attr, None)
            if btn is None or ent is None:
                continue
            raw = ent.get()
            cnt = len(parse_mask_items(raw))
            btn.configure(
                text=format_mask_btn_label(raw),
                fg_color="#1f538d" if cnt > 1 else "#37474f",
                hover_color="#14375e" if cnt > 1 else "#455a64",
            )

    def open_mask_list_editor(self, target_kind="include"):
        """Kopyalanacak veya Hariç Tutulan maske için satır satır liste yönetim penceresini açar."""
        is_inc = (target_kind == "include")
        entry = self.include_entry if is_inc else self.exclude_entry
        title = "🎯 Kopyalanacak Dosya / Maske Listesi" if is_inc else "🚫 Hariç Tutulacak Dosya / Maske Listesi"
        default_empty = "*.*" if is_inc else ""
        src_dir = self.source_entry.get().strip() if hasattr(self, "source_entry") else ""

        def _on_apply(new_mask):
            entry.delete(0, "end")
            if new_mask:
                entry.insert(0, new_mask)
            self._update_mask_list_buttons()
            self._refresh_all_control_states()

        MaskListEditorDialog(
            parent=self,
            title=title,
            initial_mask=entry.get(),
            source_dir=src_dir,
            default_if_empty=default_empty,
            on_apply=_on_apply,
        )

    def _on_rules_tree_double_click(self, event):
        """Kurallar tablosunda Kopyalanacak (#5) veya Hariç Tutulacak (#6) hücresine çift tıkta liste düzenleyiciyi açar."""
        col_id = self.rules_tree.identify_column(event.x)
        row_id = self.rules_tree.identify_row(event.y)
        if not row_id or col_id not in ("#5", "#6"):
            return
        self.rules_tree.selection_set(row_id)
        self.on_rule_row_selected(None)
        self.open_mask_list_editor("include" if col_id == "#5" else "exclude")

    def _match_device_combo_to_path(self, path_str):
        """Verilen yerel klasör yolunun sürücü harfi device_combo'da varsa o cihazı seçer."""
        if not path_str or not hasattr(self, "device_combo"):
            return
        drive_prefix = os.path.splitdrive(os.path.normpath(str(path_str)))[0].upper()
        if not drive_prefix:
            return
        for val in self.device_combo.cget("values") or []:
            if f"({drive_prefix})" in val.upper():
                self.device_combo_var.set(val)
                break

    def _generate_unique_rule_name(self, source_path, exclude_index=None):
        """Kaynak yoldan profil kuralları arasında benzersiz bir varsayılan kural adı üretir."""
        derive_fn = getattr(self.db, "derive_default_rule_name", None) if getattr(self, "db", None) else None
        if callable(derive_fn):
            base = derive_fn(source_path, fallback_index=len(self.rules) + 1)
        else:
            parts = [p.strip() for p in str(source_path or "").replace("/", "\\").split("\\") if p.strip()]
            base = parts[-1] if parts else f"Kural {len(self.rules) + 1}"
        used_lower = {
            str(r.get("rule_name") or "").strip().lower()
            for idx, r in enumerate(self.rules)
            if idx != exclude_index and str(r.get("rule_name") or "").strip()
        }
        candidate = base
        suffix = 2
        while candidate.lower() in used_lower:
            candidate = f"{base} ({suffix})"
            suffix += 1
        return candidate

    def _append_initial_rules(self, initial_rules):
        """Çoklu klasör seçiminden gelen hazır kuralları profil listesine ekler ve ilkini formda seçer."""
        if not initial_rules:
            return
        first_new_idx = len(self.rules)
        first_src_disp = ""
        for raw_rule in initial_rules:
            rule = dict(raw_rule)
            src_disp = rule.get("source_display") or "\\".join(rule.get("source_path", []))
            if not first_src_disp and src_disp:
                first_src_disp = src_disp
            if not str(rule.get("rule_name") or "").strip():
                rule["rule_name"] = self._generate_unique_rule_name(rule.get("source_path") or src_disp)
            self._init_usb_form_state()
            if src_disp:
                self._auto_capture_usb_for_path("source", src_disp)
            if rule.get("target_dir"):
                self._auto_capture_usb_for_path("target", rule["target_dir"])
            rule = self._attach_form_usb_fields_to_rule(rule)
            self.rules.append(rule)

        if not getattr(self, "existing_profile", None) and first_src_disp:
            self._match_device_combo_to_path(first_src_disp)

        self.refresh_rules_table()
        children = self.rules_tree.get_children()
        if 0 <= first_new_idx < len(children):
            self.rules_tree.selection_set(children[first_new_idx])
            self.rules_tree.see(children[first_new_idx])
            self.on_rule_row_selected(None)
        self._refresh_placeholders()
        self._refresh_all_control_states()

    def open_rule_test_dialog(self):
        """Formdaki veya seçili kuraldaki maskeyi kaynak klasörde örnek dosyalarla test eder."""
        rule = self.read_rule_from_inputs(require_name=False)
        if not rule:
            return
        dev_name, dev_type = self.extract_selected_device_info()
        dev_obj = {"name": dev_name, "type": dev_type} if dev_name else getattr(self.app_ref, "current_device", None)
        RuleTestDialog(self, rule, current_device=dev_obj)
