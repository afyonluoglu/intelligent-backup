"""JSON Editör için üst menü çubuğu, 1. satır komut çubuğu ve 2. satır 6 gruplu ikonlu araç çubuğu Mixin'i."""

import os
import pprint
import tkinter as tk
from tkinter import Menu, filedialog, messagebox
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.viewers.ib_json_engine import minify_json_text, validate_json_text


class JsonToolbarMixin:
    """JSON editörü için üst menü, komut çubuğu, 6 gruplu ikon çubuğu ve salt-okunur mod filtrelemesi sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _build_json_menubar(self):
        """Aktif moda göre (salt-okunurda düzenleme öğeleri gizli) JSON Editör üst menü çubuğunu oluşturur."""
        menu_cfg: dict[str, Any] = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 12),
        }
        is_ro = bool(getattr(self, "read_only", False))
        self.menubar = Menu(cast(Any, self), tearoff=0)

        # 1. Dosya
        self.file_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.file_menu.add_command(label="📄 Yeni JSON", accelerator="Ctrl+N", command=self.new_json_document)
            self.file_menu.add_command(label="📂 Dosya Aç...", accelerator="Ctrl+O", command=self.open_json_file_dialog)
            self.file_menu.add_separator()
            self.file_menu.add_command(label="💾 Kaydet", accelerator="Ctrl+S", command=self.save_file)
            self.file_menu.add_command(label="📄 Farklı Kaydet...", accelerator="Ctrl+Shift+S", command=self.save_file_as)
        self.file_menu.add_command(label="🔄 Diskten Yeniden Yükle", accelerator="Ctrl+R", command=self.reload_from_disk)
        self.file_menu.add_separator()
        mode_lbl = (
            "🔒 Farklı Kaydet & Düzenle"
            if getattr(self, "is_protected_context", False)
            else ("✏️ Düzenleme Moduna Geç" if is_ro else "🔒 Salt-Okunur Moda Geç")
        )
        self.file_menu.add_command(label=mode_lbl, accelerator="Ctrl+E", command=self.on_mode_button_click)
        self.file_menu.add_command(label="📂 Dosya Klasörünü Aç", command=self.open_containing_folder)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="❌ Kapat", accelerator="Ctrl+W", command=self._on_close)
        self.menubar.add_cascade(label="Dosya", menu=self.file_menu)

        # 2. Düzen
        self.edit_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.edit_menu.add_command(label="↩️ Geri Al", accelerator="Ctrl+Z", command=self.undo_edit)
            self.edit_menu.add_command(label="↪️ Yinele", accelerator="Ctrl+Y", command=self.redo_edit)
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="✂️ Kes", accelerator="Ctrl+X", command=self.cut_selected_text)
        self.edit_menu.add_command(label="📋 Kopyala", accelerator="Ctrl+C", command=self.copy_selected_text)
        if not is_ro:
            self.edit_menu.add_command(label="📥 Yapıştır", accelerator="Ctrl+V", command=self.paste_from_clipboard)
        self.edit_menu.add_command(label="☑️ Tümünü Seç", accelerator="Ctrl+A", command=self.select_all_text)
        self.edit_menu.add_command(label="📑 Tüm JSON'ı Kopyala", command=self.copy_all_json)
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="🔎 Bul", accelerator="Ctrl+F", command=self._focus_search)
        if not is_ro:
            self.edit_menu.add_command(label="🔁 Bul ve Değiştir", accelerator="Ctrl+H", command=self.toggle_replace_bar)
        self.edit_menu.add_command(label="📍 Satıra Git...", accelerator="Ctrl+G", command=self.goto_line_dialog)
        self.menubar.add_cascade(label="Düzen", menu=self.edit_menu)

        # 3. Biçim & Doğrula
        self.format_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.format_menu.add_command(label="✨ Güzel Biçimlendir (Pretty Print)", accelerator="Ctrl+Shift+F", command=lambda: self.format_pretty_json())
            self.format_menu.add_command(label="🗜️ Sıkıştır (Minify)", accelerator="Ctrl+Shift+M", command=self.minify_current_json)
            self.format_menu.add_command(label="🔤 Anahtarları Sırala (A→Z)", command=lambda: self.format_pretty_json(sort_keys=True))
            self.format_menu.add_command(label="🩹 Hızlı JSON Onarım", command=self.repair_current_json)
            self._indent_menu_var = tk.IntVar(value=int(getattr(self, "json_indent", 2)))
            self.indent_submenu = Menu(self.format_menu, **menu_cfg)
            for sp in (2, 4):
                self.indent_submenu.add_radiobutton(
                    label=f"{sp} Boşluk", value=sp, variable=self._indent_menu_var,
                    command=lambda s=sp: self.set_json_indent(s),
                )
            self.format_menu.add_cascade(label="📏 Girinti Genişliği", menu=self.indent_submenu)
            self.format_menu.add_separator()
        self.format_menu.add_command(label="✅ Sözdizimini Şimdi Denetle", accelerator="F7", command=lambda: self.run_json_validation(interactive=True))
        self.format_menu.add_command(label="📋 Seçili JSONPath'i Kopyala", command=self.copy_selected_jsonpath)
        self.format_menu.add_command(label="🧬 Seçili Alt Ağacı Kopyala", command=self.copy_selected_subtree_json)
        self.menubar.add_cascade(label="Biçim & Doğrula", menu=self.format_menu)

        # 4. Görünüm
        self.view_menu = Menu(self.menubar, **menu_cfg)
        self.view_menu.add_command(label="◫ Bölünmüş Mod (Ağaç + Kod)", command=lambda: self.set_view_mode("split"))
        self.view_menu.add_command(label="🌳 Yalnızca Ağaç Görünümü", command=lambda: self.set_view_mode("tree"))
        self.view_menu.add_command(label="📝 Yalnızca Ham Kod", command=lambda: self.set_view_mode("code"))
        self.view_menu.add_command(label="📊 Tablo Görünümü", command=lambda: self.set_view_mode("table"))
        self.view_menu.add_separator()
        self.view_menu.add_command(label="⊞ Tüm Ağaç Düğümlerini Aç", command=self.expand_all_tree_nodes)
        self.view_menu.add_command(label="⊟ Tüm Ağaç Düğümlerini Kapat", command=self.collapse_all_tree_nodes)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="⏎ Satır Kaydırma (Word Wrap)", accelerator="Alt+Z", command=self.toggle_wrap)
        self.view_menu.add_command(label="🔎 Yazı Tipini Büyüt", accelerator="Ctrl++", command=lambda: self.change_font_size(1))
        self.view_menu.add_command(label="🔎 Yazı Tipini Küçült", accelerator="Ctrl+-", command=lambda: self.change_font_size(-1))
        self.view_menu.add_command(label="🔁 Yazı Tipini Sıfırla (13)", accelerator="Ctrl+0", command=lambda: self.change_font_size(13 - self.font_size))
        self.menubar.add_cascade(label="Görünüm", menu=self.view_menu)

        # 5. Yedekleme
        self.backup_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.backup_menu.add_command(label="🔍 Canlı Disk Farkı", accelerator="Ctrl+Shift+D", command=self.toggle_json_live_diff)
            self.backup_menu.add_command(label="🛡️ Kayıt Öncesi .bak Yedeği", command=self.toggle_json_pre_save_backup)
        self.backup_menu.add_command(label="⏪ Yedek Sürümleriyle Karşılaştır", accelerator="Ctrl+Shift+V", command=self.open_json_version_compare)
        self.menubar.add_cascade(label="Yedekleme", menu=self.backup_menu)

        # 6. Yardım
        self.help_menu = Menu(self.menubar, **menu_cfg)
        self.help_menu.add_command(label="📖 JSON Editör Yardımı", accelerator="F1", command=self.open_json_help)
        self.menubar.add_cascade(label="Yardım", menu=self.help_menu)

        self.config(menu=self.menubar)

    def _build_top_command_bar(self):
        """1. satır üst komut çubuğunu (Mod, Dosya, 4 Görünüm Modu, Bul/Fark/Yardım) ve tooltiplerini oluşturur."""
        self._top_bar_tooltips = []
        toolbar = ctk.CTkFrame(cast(Any, self), fg_color="#232730", corner_radius=6)
        toolbar.pack(fill="x", padx=10, pady=(10, 4))
        self.top_toolbar = toolbar

        def _tip(widget, title, desc, example="", shortcut=""):
            self._top_bar_tooltips.append(
                attach_tooltip(widget, title=title, description=desc, example=example, shortcut=shortcut)
            )

        # Sol: Mod + Dosya
        self.mode_btn = ctk.CTkButton(
            toolbar, text="🔒 Salt-Okunur", width=142, height=28,
            fg_color="#455a64", hover_color="#546e7a", command=self.on_mode_button_click,
        )
        self.mode_btn.pack(side="left", padx=(8, 4), pady=5)
        _tip(self.mode_btn, "Düzenleme / Salt-Okunur Modu", "JSON düzenleme ile korumalı okuma modu arasında geçer.", "Salt-Okunur ↔ Düzenleme", "Ctrl+E")

        self._file_toolbar_group = ctk.CTkFrame(toolbar, fg_color="transparent")
        self._file_toolbar_group.pack(side="left", pady=5)
        tk.Frame(self._file_toolbar_group, width=1, height=20, bg="#3b4454").pack(side="left", padx=(2, 6), pady=4)

        self.tb_new_btn = ctk.CTkButton(
            self._file_toolbar_group, text="📄", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.new_json_document,
        )
        self.tb_new_btn.pack(side="left", padx=2)
        _tip(self.tb_new_btn, "Yeni JSON Belgesi", "Boş bir JSON belgesi başlatır.", "{\n  \n}", "Ctrl+N")

        self.tb_open_btn = ctk.CTkButton(
            self._file_toolbar_group, text="📂", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.open_json_file_dialog,
        )
        self.tb_open_btn.pack(side="left", padx=2)
        _tip(self.tb_open_btn, "JSON Dosyası Aç", "Diskten başka bir .json veya .jsonl dosyasını bu pencerede açar.", "ayarlar.json", "Ctrl+O")

        self.save_btn = ctk.CTkButton(
            self._file_toolbar_group, text="💾 Kaydet", width=92, height=28,
            fg_color="#37474f", hover_color="#455a64", command=self.save_file,
        )
        self.save_btn.pack(side="left", padx=(2, 4))
        _tip(self.save_btn, "Dosyayı Kaydet", "JSON dosyasını atomik olarak kaydeder; sözdizimi hatalıysa onay ister.", "Kaydedilmemişse: 💾 Kaydet *", "Ctrl+S")

        # Orta: Görünüm Modu Düğmeleri
        self._view_toolbar_group = ctk.CTkFrame(toolbar, fg_color="transparent")
        self._view_toolbar_group.pack(side="left", pady=5)
        tk.Frame(self._view_toolbar_group, width=1, height=20, bg="#3b4454").pack(side="left", padx=(4, 6), pady=4)

        self.tb_tree_btn = ctk.CTkButton(
            self._view_toolbar_group, text="🌳 Ağaç", width=76, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_view_mode("tree"),
        )
        self.tb_tree_btn.pack(side="left", padx=2)
        _tip(self.tb_tree_btn, "Ağaç Görünümü", "JSON yapısını yalnızca katlanabilir hiyerarşik ağaç olarak gösterir.", "▾ {} root → [] profiles")

        self.tb_code_btn = ctk.CTkButton(
            self._view_toolbar_group, text="📝 Kod", width=70, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_view_mode("code"),
        )
        self.tb_code_btn.pack(side="left", padx=2)
        _tip(self.tb_code_btn, "Ham Kod Görünümü", "JSON dosyasını tam genişlikte sözdizimi renkli ham metin olarak düzenler.", '{\n  "key": "value"\n}')

        self.tb_split_btn = ctk.CTkButton(
            self._view_toolbar_group, text="◫ Bölünmüş", width=96, height=28,
            fg_color="#1f538d", hover_color="#2a67ad", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_view_mode("split"),
        )
        self.tb_split_btn.pack(side="left", padx=2)
        _tip(self.tb_split_btn, "Bölünmüş Mod (Ağaç + Kod)", "Solda etkileşimli ağaç, sağda renkli ham JSON kodunu senkronize gösterir.", "Ağaç tıkla → Kod satırına atla")

        self.tb_table_btn = ctk.CTkButton(
            self._view_toolbar_group, text="📊 Tablo", width=74, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.set_view_mode("table"),
        )
        self.tb_table_btn.pack(side="left", padx=2)
        _tip(self.tb_table_btn, "Tablo Görünümü", "Nesne dizilerini ([{...}, ...]) sıralanabilir tablo olarak görüntüler.", '[{"id": 1, "ad": "A"}]')

        # Sağ: Bul, Fark, Yardım (Kapat düğmesi yok)
        self.tb_help_btn = ctk.CTkButton(
            toolbar, text="📖", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.open_json_help,
        )
        self.tb_help_btn.pack(side="right", padx=(2, 8), pady=5)
        _tip(self.tb_help_btn, "JSON Editör Yardımı", "JSON Editör kullanım kılavuzunu ve kısayol listesini açar.", "ib_json_yardim.html", "F1")

        self.tb_diff_btn = ctk.CTkButton(
            toolbar, text="🔍 Fark", width=68, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=self.toggle_json_live_diff,
        )
        self.tb_diff_btn.pack(side="right", padx=2, pady=5)
        _tip(self.tb_diff_btn, "Canlı Disk Farkı", "Diskteki kayıtlı JSON ile bellek içeriği arasındaki satır farklarını vurgular.", "+eklenen / ~değişen / -silinen", "Ctrl+Shift+D")

        self.tb_find_btn = ctk.CTkButton(
            toolbar, text="🔎", width=32, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.toggle_find_bar,
        )
        self.tb_find_btn.pack(side="right", padx=2, pady=5)
        _tip(self.tb_find_btn, "Bul ve Değiştir", "Açılır-kapanır Bul/Değiştir şeridini (Tümü / Anahtarlar / Değerler) açar.", "Aa · \\b · .* · Kapsam", "Ctrl+F")

    def _build_coding_toolbar(self):
        """2. satır 6 mantıksal gruplu, 5 dikey ayraçlı ve zengin tooltipli ikon araç çubuğunu oluşturur."""
        self.coding_toolbar = ctk.CTkFrame(cast(Any, self), fg_color="#1d222b", corner_radius=6)
        self.coding_toolbar.pack(fill="x", padx=10, pady=(0, 4))
        self._coding_bar_tooltips = []
        self._coding_bar_separators = []
        self._coding_bar_items = []

        btn_font = ctk.CTkFont(family="Segoe UI", size=12, weight="bold")
        mono_font = ctk.CTkFont(family="Consolas", size=12, weight="bold")

        # (icon, width, is_mono, edit_only, attr_name, cmd, title, shortcut, desc, example)
        groups = [
            # Grup 1: Geçmiş & Ağaç Gezintisi
            [
                ("↩", 30, False, True, None, self.undo_edit,
                 "Geri Al", "Ctrl+Z", "Son yapılan JSON metin değişikliğini geri alır.", "Adım adım Undo"),
                ("↪", 30, False, True, None, self.redo_edit,
                 "Yinele", "Ctrl+Y", "Geri alınan değişikliği yeniden uygular.", "Adım adım Redo"),
                ("⊞", 30, False, False, None, self.expand_all_tree_nodes,
                 "Tümünü Aç (Expand All)", "", "Ağaç görünümündeki tüm nesne ve dizileri açar.", "▾ {} root → tüm alt dallar"),
                ("⊟", 30, False, False, None, self.collapse_all_tree_nodes,
                 "Tümünü Kapat (Collapse All)", "", "Kök düğümü açık bırakıp tüm alt dalları kapatır.", "▸ {} dalları toplar"),
                ("📍", 30, False, False, None, self.goto_line_dialog,
                 "Satıra Git", "Ctrl+G", "Girilen satır numarasına doğrudan atlar.", "Satır No → 120"),
            ],
            # Grup 2: Biçimlendirme & Onarım
            [
                ("✨", 30, False, True, None, lambda: self.format_pretty_json(),
                 "Güzel Biçimlendir (Pretty Print)", "Ctrl+Shift+F", "JSON içeriğini seçili girintiyle okunaklı biçimlendirir.", '{\n  "ad": "deger"\n}'),
                ("🗜️", 30, False, True, None, self.minify_current_json,
                 "Sıkıştır (Minify)", "Ctrl+Shift+M", "Gereksiz tüm boşluk ve satır sonlarını kaldırır.", '{"ad":"deger"}'),
                ("🔤", 30, False, True, None, lambda: self.format_pretty_json(sort_keys=True),
                 "Anahtarları Sırala (A→Z)", "", "Tüm iç içe nesne anahtarlarını alfabetik sıraya dizer.", '"a": 1, "b": 2'),
                ("🩹", 30, False, True, None, self.repair_current_json,
                 "Hızlı JSON Onarım", "", "Sondaki fazla virgülleri, // yorumlarını ve tek tırnakları temizler.", '{"a": 1,} → {"a": 1}'),
            ],
            # Grup 3: Düğüm & Veri İşlemleri
            [
                ("➕", 30, False, True, None, self.add_tree_node_action,
                 "Düğüm / Anahtar Ekle", "", "Seçili nesneye yeni anahtar veya diziye yeni öğe ekler.", '"yeni_anahtar": "deger"'),
                ("✏️", 30, False, True, None, self.edit_tree_node_action,
                 "Seçili Değeri Düzenle", "", "Ağaçta seçili düğümün değerini veya anahtarını düzenler.", "Tip korumalı düzenleme"),
                ("🗑", 30, False, True, None, self.delete_tree_node_action,
                 "Düğümü Sil", "", "Ağaçta seçili anahtarı veya dizi elemanını kaldırır.", "Seçili düğümü siler"),
                ("📋", 30, False, False, None, self.copy_selected_jsonpath,
                 "JSONPath Kopyala", "", "Seçili düğümün standart JSONPath ifadesini panoya kopyalar.", "$.profiles[0].name"),
                ("🧬", 30, False, False, None, self.copy_selected_subtree_json,
                 "Alt Ağacı JSON Kopyala", "", "Seçili düğümün (veya kökün) biçimli JSON karşılığını kopyalar.", "Seçili dal → Pano"),
            ],
            # Grup 4: Sorgu & Dışa Aktarma
            [
                ("🎯", 30, False, False, "tb_filter_btn", self.open_jsonpath_filter_action,
                 "JSONPath / Anahtar Filtresi", "", "JSONPath veya anahtar parçasına göre düğümleri arar ve listeler.", "*.target_dir"),
                ("⇄", 34, True, False, "tb_export_btn", self._show_export_menu,
                 "Dışa Aktar / Dönüştür", "", "CSV dışa aktarma, sıkıştırılmış JSON kaydetme veya Python dict kopyalama.", "CSV | Minify | dict"),
            ],
            # Grup 5: Görünüm
            [
                ("⏎", 30, False, False, "tb_wrap_btn", self.toggle_wrap,
                 "Satır Kaydırma (Word Wrap)", "Alt+Z", "Uzun JSON satırlarını pencere genişliğine göre sarar.", "Açık / Kapalı"),
                ("A-", 32, False, False, None, lambda: self.change_font_size(-1),
                 "Yazı Boyutunu Küçült", "Ctrl+-", "Kod alanı ve satır numaralarının yazı boyutunu küçültür.", "13pt → 12pt"),
                ("A+", 32, False, False, None, lambda: self.change_font_size(1),
                 "Yazı Boyutunu Büyüt", "Ctrl++", "Kod alanı ve satır numaralarının yazı boyutunu büyütür.", "13pt → 14pt"),
            ],
            # Grup 6: Yedekleme
            [
                ("🛡️", 30, False, True, "tb_bak_btn", self.toggle_json_pre_save_backup,
                 "Kayıt Öncesi .bak Yedeği", "", "Açıkken kaydetmeden önce otomatik '.bak' yedeği alır.", "dosya.json → dosya.json.bak"),
                ("⏪", 30, False, False, "tb_versions_btn", self.open_json_version_compare,
                 "Yedek Sürümleriyle Karşılaştır", "Ctrl+Shift+V", "Dosyanın yedek sürümüyle yan yana farkını açar.", "Sürüm farkı"),
            ],
        ]

        for g_idx, grp in enumerate(groups):
            if g_idx > 0:
                sep = tk.Frame(self.coding_toolbar, width=1, height=18, bg="#3b4454")
                sep.pack(side="left", padx=(4, 4), pady=4)
                self._coding_bar_separators.append((sep, g_idx))
            for lbl, w, is_mono, edit_only, attr_name, cmd, title, shortcut, desc, example in grp:
                btn = ctk.CTkButton(
                    self.coding_toolbar, text=lbl, width=w, height=26,
                    fg_color="#2a313d", hover_color="#3b4659", corner_radius=5,
                    font=mono_font if is_mono else btn_font, command=cmd,
                )
                btn.pack(side="left", padx=2, pady=4)
                if attr_name:
                    setattr(self, attr_name, btn)
                self._coding_bar_items.append((btn, edit_only, g_idx))
                self._coding_bar_tooltips.append(
                    attach_tooltip(btn, title=title, description=desc, example=example, shortcut=shortcut)
                )

    def _refresh_toolbars_for_mode(self):
        """Salt-okunur / düzenleme moduna göre üst komut barı, 2. satır ikonları ve Bul şeridini filtreler."""
        is_ro = bool(getattr(self, "read_only", False))
        if hasattr(self, "_file_toolbar_group"):
            if is_ro:
                self._file_toolbar_group.pack_forget()
            elif not self._file_toolbar_group.winfo_ismapped():
                self._file_toolbar_group.pack(side="left", pady=5, after=self.mode_btn)
        if hasattr(self, "tb_diff_btn"):
            if is_ro:
                self.tb_diff_btn.pack_forget()
            elif not self.tb_diff_btn.winfo_ismapped():
                self.tb_diff_btn.pack(side="right", padx=2, pady=5, after=self.tb_help_btn)

        if hasattr(self, "coding_toolbar") and hasattr(self, "_coding_bar_items"):
            for child in list(self.coding_toolbar.winfo_children()):
                child.pack_forget()
            sep_map = {g_idx: sep for sep, g_idx in getattr(self, "_coding_bar_separators", [])}
            shown_any = False
            last_group = None
            for btn, edit_only, g_idx in self._coding_bar_items:
                if is_ro and edit_only:
                    continue
                if shown_any and g_idx != last_group and g_idx in sep_map:
                    sep_map[g_idx].pack(side="left", padx=(4, 4), pady=4)
                btn.pack(side="left", padx=2, pady=4)
                shown_any = True
                last_group = g_idx

        if hasattr(self, "_replace_expand_btn"):
            if is_ro:
                self._replace_expand_btn.pack_forget()
            elif not self._replace_expand_btn.winfo_ismapped():
                self._replace_expand_btn.pack(side="left", padx=(6, 2), pady=4, before=self._find_icon_lbl)
        self._sync_toolbar_toggle_states()

    def _sync_toolbar_toggle_states(self):
        """Aktif görünüm modu, Bul şeridi ve toggle düğmelerinin mavi vurgu rengini senkronlar."""
        active_bg, active_hv = "#1f538d", "#2a67ad"
        top_idle, top_hv = "#37474f", "#455a64"
        row2_idle, row2_hv = "#2a313d", "#3b4659"

        vm = getattr(self, "view_mode", "split")
        top_toggles = (
            ("tb_tree_btn", vm == "tree"),
            ("tb_code_btn", vm == "code"),
            ("tb_split_btn", vm == "split"),
            ("tb_table_btn", vm == "table"),
            ("tb_find_btn", bool(getattr(self, "find_bar_visible", False))),
            ("tb_diff_btn", bool(getattr(self, "live_diff_enabled", False))),
        )
        for attr, is_on in top_toggles:
            btn = getattr(self, attr, None)
            if btn is not None:
                try:
                    btn.configure(fg_color=active_bg if is_on else top_idle, hover_color=active_hv if is_on else top_hv)
                except tk.TclError:
                    pass

        row2_toggles = (
            ("tb_filter_btn", bool(getattr(self, "jsonpath_bar_visible", False))),
            ("tb_wrap_btn", bool(getattr(self, "wrap_enabled", False))),
            ("tb_bak_btn", bool(getattr(self, "pre_save_backup_enabled", False))),
        )
        for attr, is_on in row2_toggles:
            btn = getattr(self, attr, None)
            if btn is not None:
                try:
                    btn.configure(fg_color=active_bg if is_on else row2_idle, hover_color=active_hv if is_on else row2_hv)
                except tk.TclError:
                    pass

    def _show_export_menu(self):
        """⇄ düğmesinin altında dışa aktarma ve dönüştürme açılır menüsünü gösterir."""
        if not hasattr(self, "tb_export_btn"):
            return
        menu = Menu(
            cast(Any, self), tearoff=0, background="#232730", foreground="#e6edf3",
            activebackground="#1f538d", activeforeground="#ffffff", font=("Segoe UI", 11),
        )
        menu.add_command(label="🐍 Python dict Olarak Panoya Kopyala", command=self.copy_as_python_dict)
        menu.add_command(label="🗜️ Sıkıştırılmış JSON Olarak Kaydet...", command=self.export_minified_json_file)
        menu.add_command(label="📊 CSV Olarak Dışa Aktar...", command=self.export_table_to_csv_file)
        try:
            bx = self.tb_export_btn.winfo_rootx()
            by = self.tb_export_btn.winfo_rooty() + self.tb_export_btn.winfo_height() + 2
            menu.tk_popup(bx, by)
        finally:
            menu.grab_release()

    def copy_as_python_dict(self):
        """Geçerli JSON verisini Python dict/list biçiminde (True/False/None) panoya kopyalar."""
        res = validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res["valid"]:
            self.run_json_validation(interactive=True)
            return False
        formatted = pprint.pformat(res["data"], indent=2, sort_dicts=False)
        self.clipboard_clear()
        self.clipboard_append(formatted)
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text="🐍 Python dict biçiminde panoya kopyalandı")
        return True

    def export_minified_json_file(self):
        """Geçerli JSON içeriğini tek satırlık sıkıştırılmış .json dosyası olarak kaydeder."""
        minified, err = minify_json_text(self.code_text.get("1.0", "end-1c"))
        if err is not None:
            self.run_json_validation(interactive=True)
            return False
        init_dir = os.path.dirname(os.path.abspath(self.file_path)) if self.file_path else os.getcwd()
        base = os.path.splitext(os.path.basename(self.file_path))[0] if self.file_path else "data"
        chosen = filedialog.asksaveasfilename(
            parent=cast(Any, self),
            title="Sıkıştırılmış JSON Olarak Kaydet",
            initialdir=init_dir if os.path.isdir(init_dir) else None,
            initialfile=f"{base}.min.json",
            defaultextension=".json",
            filetypes=[("JSON Dosyaları", "*.json"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen:
            return False
        self._write_text_to_path(chosen, minified)
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"🗜️ Sıkıştırılmış JSON kaydedildi: {os.path.basename(chosen)}")
        return True

    def _notify_upcoming_phase(self, feature_name, phase_no):
        """Henüz uygulanmamış Faz 3/4 düğmeleri için kullanıcıya net bilgi mesajı gösterir."""
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"ℹ️ {feature_name} özelliği Faz {phase_no} kapsamında eklenecektir.")

    # Faz 3 & Faz 4 kancaları (sonraki fazlarda gerçek uygulamalarla doldurulacak)
    def repair_current_json(self):
        """Hızlı JSON onarım kancası (Faz 3'te uygulanacaktır)."""
        self._notify_upcoming_phase("Hızlı JSON Onarım", 3)

    def add_tree_node_action(self):
        """Ağaç düğümü ekleme kancası (Faz 3'te uygulanacaktır)."""
        self._notify_upcoming_phase("Düğüm Ekleme", 3)

    def edit_tree_node_action(self):
        """Ağaç düğümü düzenleme kancası (Faz 3'te uygulanacaktır)."""
        self._notify_upcoming_phase("Düğüm Düzenleme", 3)

    def delete_tree_node_action(self):
        """Ağaç düğümü silme kancası (Faz 3'te uygulanacaktır)."""
        self._notify_upcoming_phase("Düğüm Silme", 3)

    def open_jsonpath_filter_action(self):
        """JSONPath/anahtar filtresi kancası (Faz 3'te uygulanacaktır)."""
        self._notify_upcoming_phase("JSONPath Filtreleme", 3)

    def toggle_json_live_diff(self):
        """Canlı disk farkı kancası (Faz 4'te uygulanacaktır)."""
        self._notify_upcoming_phase("Canlı Disk Farkı", 4)

    def toggle_json_pre_save_backup(self):
        """Kayıt öncesi .bak yedeği kancası (Faz 4'te uygulanacaktır)."""
        self._notify_upcoming_phase("Kayıt Öncesi .bak Yedeği", 4)

    def open_json_version_compare(self):
        """Yedek sürüm karşılaştırma kancası (Faz 4'te uygulanacaktır)."""
        self._notify_upcoming_phase("Yedek Sürümleriyle Karşılaştırma", 4)

    def open_json_help(self):
        """JSON Editör yardımı kancası (Faz 4'te ib_json_yardim.html ile bağlanacaktır)."""
        self._notify_upcoming_phase("JSON Editör Yardımı (F1)", 4)
