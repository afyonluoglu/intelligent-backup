"""Ayarlar penceresi için 'Dosya Türleri' renk sekmesi, kural düzenleyici ve 'Kullanım' sekmesi yardımcıları."""

import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_menu_manager import compute_contrast_ratio
from ib_ui.explorer.ib_file_type_colors import (
    PRESET_FILE_TYPE_COLORS,
    clone_rules,
    export_rules_to_json,
    find_rule_conflicts,
    format_extensions,
    get_default_file_type_rules,
    import_rules_from_json,
    load_file_type_rules,
    normalize_hex,
    parse_extensions,
    save_file_type_rules,
    set_active_file_type_rules,
)
from ib_ui.explorer.ib_icons import _encode_rgba_png, apply_treeview_heading_style
from ib_ui.explorer.ib_table_style import TABLE_FONT_FAMILY, get_table_font_size
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import configure_modal_dialog, release_modal_grab


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """'#rrggbb' renk metnini (r, g, b, a) demetine dönüştürür."""
    norm = normalize_hex(hex_color, fallback="#cccccc")
    return (int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16), alpha)


def _make_swatch_photo(master: Any, hex_color: str, size: int = 14) -> Optional[tk.PhotoImage]:
    """Verilen renkte kenarlıklı küçük bir kare PhotoImage örneği üretir."""
    fill = _hex_to_rgba(hex_color)
    border = (20, 24, 30, 255)
    pixels = []
    for y in range(size):
        row = []
        for x in range(size):
            if x in (0, size - 1) or y in (0, size - 1):
                row.append(border)
            else:
                row.append(fill)
        pixels.append(row)
    try:
        png_bytes = _encode_rgba_png(size, size, pixels)
        return tk.PhotoImage(master=master, data=png_bytes, format="png")
    except Exception:
        return None


def _contrast_status(fg: str, bg: str) -> Tuple[str, str]:
    """Ön plan/arka plan renkleri için okunabilirlik metni ve etiket rengini döndürür."""
    ratio = compute_contrast_ratio(bg, fg)
    if ratio >= 4.5:
        return f"✅ Kontrast: {ratio:.2f}:1 (Okunabilir)", "#66bb6a"
    return f"⚠️ Düşük kontrast ({ratio:.2f}:1)", "#ffb74d"


class _FileTypeRuleDialog(ctk.CTkToplevel):
    """Tek bir dosya türü renk kuralını ekleme veya düzenleme iletişim kutusu."""

    def __init__(
        self,
        parent: Any,
        existing_rules: List[Dict[str, Any]],
        rule: Optional[Dict[str, Any]] = None,
        edit_index: Optional[int] = None,
    ) -> None:
        """Kural ekleme/düzenleme penceresini başlangıç değerleriyle açar."""
        super().__init__(parent)
        self._parent = parent
        self._existing_rules = existing_rules
        self._edit_index = edit_index
        self.result_rule: Optional[Dict[str, Any]] = None
        self.updated_existing: Optional[List[Dict[str, Any]]] = None

        src = rule or {"extensions": [], "fg": "#60a5fa", "bg": "", "bold": False, "italic": False, "enabled": True}
        self._fg = normalize_hex(src.get("fg"), fallback="#60a5fa")
        self._bg = normalize_hex(src.get("bg"), allow_empty=True, fallback="")
        self._theme = get_theme()

        self.title("Dosya Türü Rengi Düzenle" if rule is not None else "Yeni Dosya Türü Rengi Ekle")
        configure_modal_dialog(self, parent=parent, width=520, height=430, min_width=480, min_height=400, modal=True)
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda _e: self._on_cancel())

        self._build_ui(src)
        self._update_preview()

    def _build_ui(self, src: Dict[str, Any]) -> None:
        """Uzantı, yazı/arka plan rengi, hazır palet, stil ve canlı önizleme kontrollerini oluşturur."""
        body = ctk.CTkFrame(self, corner_radius=8)
        body.pack(fill="both", expand=True, padx=14, pady=(12, 6))

        ctk.CTkLabel(body, text="Uzantılar (ör. .pdf veya .jpg; .png; .webp):", anchor="w", font=ctk.CTkFont(size=12, weight="bold")).pack(fill="x", padx=14, pady=(12, 4))
        self.ext_entry = ctk.CTkEntry(body, height=30, placeholder_text="pdf; udf; bak")
        self.ext_entry.pack(fill="x", padx=14, pady=(0, 8))
        if src.get("extensions"):
            self.ext_entry.insert(0, format_extensions(src["extensions"]))

        # Yazı rengi
        fg_row = ctk.CTkFrame(body, fg_color="transparent")
        fg_row.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(fg_row, text="Yazı Rengi:", width=120, anchor="w").pack(side="left")
        self.fg_swatch = tk.Label(fg_row, width=4, relief="solid", bd=1, bg=self._fg)
        self.fg_swatch.pack(side="left", padx=(0, 6))
        self.fg_entry = ctk.CTkEntry(fg_row, width=96, height=28)
        self.fg_entry.insert(0, self._fg)
        self.fg_entry.pack(side="left", padx=(0, 6))
        self.fg_entry.bind("<FocusOut>", lambda _e: self._sync_hex_entries())
        self.fg_entry.bind("<Return>", lambda _e: self._sync_hex_entries())
        ctk.CTkButton(fg_row, text="Seç...", width=72, height=28, command=lambda: self._pick_color("fg")).pack(side="left")

        # Hazır renk kutucukları
        pal_row = ctk.CTkFrame(body, fg_color="transparent")
        pal_row.pack(fill="x", padx=14, pady=(4, 6))
        for _lbl, hex_col in PRESET_FILE_TYPE_COLORS:
            ctk.CTkButton(
                pal_row,
                text="",
                width=26,
                height=22,
                corner_radius=4,
                fg_color=hex_col,
                hover_color=hex_col,
                border_width=1,
                border_color="#475569",
                command=lambda c=hex_col: self._set_fg_color(c),
            ).pack(side="left", padx=2)

        # Arka plan rengi (isteğe bağlı)
        bg_row = ctk.CTkFrame(body, fg_color="transparent")
        bg_row.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(bg_row, text="Arka Plan (opsiyonel):", width=120, anchor="w").pack(side="left")
        self.bg_swatch = tk.Label(bg_row, width=4, relief="solid", bd=1, bg=self._bg or self._theme["tree_bg"])
        self.bg_swatch.pack(side="left", padx=(0, 6))
        self.bg_entry = ctk.CTkEntry(bg_row, width=96, height=28, placeholder_text="(Yok)")
        if self._bg:
            self.bg_entry.insert(0, self._bg)
        self.bg_entry.pack(side="left", padx=(0, 6))
        self.bg_entry.bind("<FocusOut>", lambda _e: self._sync_hex_entries())
        self.bg_entry.bind("<Return>", lambda _e: self._sync_hex_entries())
        ctk.CTkButton(bg_row, text="Seç...", width=72, height=28, command=lambda: self._pick_color("bg")).pack(side="left", padx=(0, 6))
        ctk.CTkButton(bg_row, text="Temizle", width=76, height=28, fg_color="#455a64", hover_color="#546e7a", command=self._clear_bg_color).pack(side="left")

        # Stil ve aktiflik
        opt_row = ctk.CTkFrame(body, fg_color="transparent")
        opt_row.pack(fill="x", padx=14, pady=(8, 4))
        self.bold_var = tk.BooleanVar(value=bool(src.get("bold", False)))
        self.italic_var = tk.BooleanVar(value=bool(src.get("italic", False)))
        self.enabled_var = tk.BooleanVar(value=bool(src.get("enabled", True)))
        ctk.CTkCheckBox(opt_row, text="Kalın (Bold)", variable=self.bold_var, width=116, command=self._update_preview).pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(opt_row, text="İtalik", variable=self.italic_var, width=82, command=self._update_preview).pack(side="left", padx=(0, 8))
        ctk.CTkCheckBox(opt_row, text="Aktif", variable=self.enabled_var, width=76).pack(side="left")

        # Canlı önizleme + kontrast
        pv_frame = tk.Frame(body, bg=self._theme["tree_bg"], relief="solid", bd=1, padx=8, pady=6)
        pv_frame.pack(fill="x", padx=14, pady=(10, 4))
        self.pv_lbl = tk.Label(pv_frame, text="ornek_dosya.ext   |   128 KB   |   29.12.2026", anchor="w", padx=6, pady=4)
        self.pv_lbl.pack(fill="x")
        self.contrast_lbl = ctk.CTkLabel(body, text="", anchor="w", font=ctk.CTkFont(size=12, weight="bold"))
        self.contrast_lbl.pack(fill="x", padx=14, pady=(2, 8))

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(4, 12))
        ctk.CTkButton(btn_bar, text="İptal", width=96, height=32, fg_color="#455a64", hover_color="#546e7a", command=self._on_cancel).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_bar, text="Kaydet", width=106, height=32, fg_color="#2e7d32", hover_color="#1b5e20", command=self._on_save).pack(side="right")

    def _set_fg_color(self, hex_col: str) -> None:
        """Hazır paletten seçilen rengi yazı rengi alanına uygular."""
        self._fg = normalize_hex(hex_col, fallback=self._fg)
        self.fg_entry.delete(0, "end")
        self.fg_entry.insert(0, self._fg)
        self._update_preview()

    def _clear_bg_color(self) -> None:
        """İsteğe bağlı arka plan rengini temizler."""
        self._bg = ""
        self.bg_entry.delete(0, "end")
        self._update_preview()

    def _sync_hex_entries(self) -> None:
        """Hex metin kutularındaki renk kodlarını doğrulayıp önizlemeyi günceller."""
        self._fg = normalize_hex(self.fg_entry.get(), fallback=self._fg)
        self.fg_entry.delete(0, "end")
        self.fg_entry.insert(0, self._fg)
        raw_bg = self.bg_entry.get().strip()
        self._bg = normalize_hex(raw_bg, allow_empty=True, fallback=self._bg) if raw_bg else ""
        self.bg_entry.delete(0, "end")
        if self._bg:
            self.bg_entry.insert(0, self._bg)
        self._update_preview()

    def _pick_color(self, target: str) -> None:
        """Sistem renk seçicisini açıp seçilen rengi ilgili alana yazar."""
        initial = self._fg if target == "fg" else (self._bg or self._theme["tree_bg"])
        _rgb, hex_code = colorchooser.askcolor(color=initial, title="Renk Seç", parent=self)
        if not hex_code:
            return
        if target == "fg":
            self._set_fg_color(hex_code)
        else:
            self._bg = normalize_hex(hex_code, allow_empty=True, fallback="")
            self.bg_entry.delete(0, "end")
            if self._bg:
                self.bg_entry.insert(0, self._bg)
            self._update_preview()

    def _update_preview(self) -> None:
        """Canlı örnek satırı ve WCAG kontrast bilgisini günceller."""
        eff_bg = self._bg or self._theme["tree_bg"]
        self.fg_swatch.configure(bg=self._fg)
        self.bg_swatch.configure(bg=eff_bg)
        weight = "bold" if self.bold_var.get() else "normal"
        slant = "italic" if self.italic_var.get() else "roman"
        self.pv_lbl.configure(
            bg=eff_bg,
            fg=self._fg,
            font=(TABLE_FONT_FAMILY, get_table_font_size(), weight, slant),
        )
        msg, color = _contrast_status(self._fg, eff_bg)
        self.contrast_lbl.configure(text=msg, text_color=color)

    def _on_save(self) -> None:
        """Uzantıları normalize eder, çakışmaları denetler ve kuralı onaylar."""
        self._sync_hex_entries()
        exts = parse_extensions(self.ext_entry.get())
        if not exts:
            messagebox.showwarning("Eksik Uzantı", "Lütfen en az bir dosya uzantısı girin (ör. .pdf).", parent=self)
            return

        conflicts = find_rule_conflicts(self._existing_rules, exts, exclude_index=self._edit_index)
        if conflicts:
            dup_list = ", ".join(sorted({ext for _i, ext in conflicts}))
            if not messagebox.askyesno(
                "Uzantı Çakışması",
                f"Şu uzantı(lar) başka bir kuralda zaten tanımlı: {dup_list}\n\n"
                "Eski kural(lar)dan çıkarılıp bu kurala taşınsın mı?",
                parent=self,
            ):
                return
            cleaned = clone_rules(self._existing_rules)
            conflict_set = {ext for _i, ext in conflicts}
            for idx, r in enumerate(cleaned):
                if self._edit_index is not None and idx == self._edit_index:
                    continue
                r["extensions"] = [e for e in r["extensions"] if e not in conflict_set]
            self.updated_existing = cleaned

        self.result_rule = {
            "extensions": exts,
            "fg": self._fg,
            "bg": self._bg,
            "bold": bool(self.bold_var.get()),
            "italic": bool(self.italic_var.get()),
            "enabled": bool(self.enabled_var.get()),
        }
        release_modal_grab(self, self._parent)
        self.destroy()

    def _on_cancel(self) -> None:
        """Değişiklik yapmadan iletişim kutusunu kapatır."""
        self.result_rule = None
        release_modal_grab(self, self._parent)
        self.destroy()


def init_file_type_colors_state(dialog: Any) -> None:
    """Ayarlar penceresi için dosya türü renk kurallarının başlangıç ve çalışma kopyalarını yükler."""
    initial = load_file_type_rules(getattr(dialog, "db", None))
    dialog._initial_file_type_rules = clone_rules(initial)
    dialog._working_file_type_rules = clone_rules(initial)
    dialog._ftype_swatches = []


def build_file_types_tab(dialog: Any, parent: Any) -> None:
    """Ayarlar penceresindeki 'Dosya Türleri' sekmesini (liste, renk kareleri, düğmeler ve önizleme) oluşturur."""
    card = ctk.CTkFrame(parent, corner_radius=8)
    card.pack(fill="both", expand=True, padx=8, pady=(8, 6))

    ctk.CTkLabel(
        card,
        text="Dosya Türüne Göre Tablo Satır Renkleri",
        font=ctk.CTkFont(size=13, weight="bold"),
        anchor="w",
    ).pack(fill="x", padx=14, pady=(10, 4))

    body = ctk.CTkFrame(card, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=14, pady=(2, 10))

    # Sol: Renk kareli tür listesi
    left = tk.Frame(body, bg=get_theme()["tree_bg"], relief="solid", bd=1)
    left.pack(side="left", fill="both", expand=True, padx=(0, 12))

    scroll = ttk.Scrollbar(left, orient="vertical")
    scroll.pack(side="right", fill="y")

    style = ttk.Style()
    apply_treeview_heading_style(style, "FileTypeRules.Treeview.Heading")
    tree = ttk.Treeview(
        left,
        columns=(),
        show="tree",
        selectmode="browse",
        style="FileTypeRules.Treeview",
        yscrollcommand=scroll.set,
    )
    tree.pack(side="left", fill="both", expand=True)
    scroll.config(command=tree.yview)
    tree.column("#0", width=360, anchor="w")
    dialog.ftype_tree = tree

    # Sağ: İşlem düğmeleri ve canlı önizleme
    right = ctk.CTkFrame(body, width=250, corner_radius=8)
    right.pack(side="right", fill="y")
    right.pack_propagate(False)

    ctk.CTkButton(right, text="Ekle", height=32, fg_color="#2e7d32", hover_color="#1b5e20", command=lambda: _add_rule(dialog)).pack(fill="x", padx=12, pady=(12, 4))
    ctk.CTkButton(right, text="Değiştir", height=32, fg_color="#1f538d", hover_color="#14375e", command=lambda: _edit_selected_rule(dialog)).pack(fill="x", padx=12, pady=4)
    ctk.CTkButton(right, text="Sil", height=32, fg_color="#b71c1c", hover_color="#7f0000", command=lambda: _delete_selected_rule(dialog)).pack(fill="x", padx=12, pady=4)
    ctk.CTkButton(right, text="Aktif / Pasif", height=30, fg_color="#455a64", hover_color="#546e7a", command=lambda: _toggle_selected_rule(dialog)).pack(fill="x", padx=12, pady=(8, 4))
    ctk.CTkButton(right, text="Varsayılanlara Sıfırla", height=30, fg_color="#455a64", hover_color="#546e7a", command=lambda: _reset_rules(dialog)).pack(fill="x", padx=12, pady=4)

    io_row = ctk.CTkFrame(right, fg_color="transparent")
    io_row.pack(fill="x", padx=12, pady=(8, 4))
    ctk.CTkButton(io_row, text="Dışa Aktar", width=108, height=28, fg_color="#37474f", hover_color="#455a64", command=lambda: _export_rules(dialog)).pack(side="left", padx=(0, 4))
    ctk.CTkButton(io_row, text="İçe Aktar", width=108, height=28, fg_color="#37474f", hover_color="#455a64", command=lambda: _import_rules(dialog)).pack(side="right")

    ctk.CTkLabel(right, text="Seçili Kural Önizlemesi", font=ctk.CTkFont(size=12, weight="bold")).pack(padx=12, pady=(14, 4))
    pv_box = tk.Frame(right, bg=get_theme()["tree_bg"], relief="solid", bd=1, padx=6, pady=6)
    pv_box.pack(fill="x", padx=12, pady=2)
    dialog.ftype_preview_lbl = tk.Label(pv_box, text="Örnek Dosya.ext", anchor="w", padx=6, pady=4, bg=get_theme()["tree_bg"], fg="#e2e8f0")
    dialog.ftype_preview_lbl.pack(fill="x")
    dialog.ftype_contrast_lbl = ctk.CTkLabel(right, text="", anchor="w", font=ctk.CTkFont(size=11, weight="bold"))
    dialog.ftype_contrast_lbl.pack(fill="x", padx=12, pady=(4, 6))

    tree.bind("<<TreeviewSelect>>", lambda _e: _update_selected_preview(dialog))
    tree.bind("<Double-1>", lambda _e: _edit_selected_rule(dialog))
    tree.bind("<Delete>", lambda _e: _delete_selected_rule(dialog))

    refresh_file_types_tree(dialog)


def _selected_rule_index(dialog: Any) -> Optional[int]:
    """Sol listeden seçili olan kuralın indeksini döndürür."""
    sel = dialog.ftype_tree.selection()
    if not sel:
        return None
    try:
        return int(str(sel[0]).replace("rule_", ""))
    except ValueError:
        return None


def refresh_file_types_tree(dialog: Any, select_index: Optional[int] = None) -> None:
    """Sol dosya türü listesini renk kareleri ve tanımlı yazı/arka plan/stil renkleriyle yeniden çizer."""
    tree = dialog.ftype_tree
    for iid in tree.get_children(""):
        tree.delete(iid)
    dialog._ftype_swatches = []
    theme = get_theme()
    base_size = get_table_font_size()

    for idx, rule in enumerate(dialog._working_file_type_rules):
        swatch = _make_swatch_photo(tree, rule["fg"])
        if swatch is not None:
            dialog._ftype_swatches.append(swatch)
        enabled = bool(rule.get("enabled", True))
        label = f" {format_extensions(rule['extensions'])}" + ("" if enabled else "  (Pasif)")
        tag = f"ft_preview_{idx}"
        fg_col = rule["fg"] if enabled else "#7f8c8d"
        opts: Dict[str, Any] = {"foreground": fg_col, "background": rule.get("bg") or theme["tree_bg"]}
        weight = "bold" if rule.get("bold") else "normal"
        slant = "italic" if rule.get("italic") else "roman"
        if rule.get("bold") or rule.get("italic"):
            opts["font"] = (TABLE_FONT_FAMILY, base_size, weight, slant)
        tree.tag_configure(tag, **opts)
        tree.insert("", "end", iid=f"rule_{idx}", text=label, image=swatch if swatch is not None else "", tags=(tag,))

    if select_index is not None and 0 <= select_index < len(dialog._working_file_type_rules):
        tree.selection_set(f"rule_{select_index}")
    elif dialog._working_file_type_rules:
        tree.selection_set("rule_0")
    _update_selected_preview(dialog)


def _update_selected_preview(dialog: Any) -> None:
    """Sağdaki önizleme etiketini ve kontrast uyarısını seçili kurala göre günceller."""
    idx = _selected_rule_index(dialog)
    theme = get_theme()
    if idx is None or idx >= len(dialog._working_file_type_rules):
        dialog.ftype_preview_lbl.configure(text="Kural seçilmedi", bg=theme["tree_bg"], fg="#90a4ae")
        dialog.ftype_contrast_lbl.configure(text="")
        return
    rule = dialog._working_file_type_rules[idx]
    eff_bg = rule.get("bg") or theme["tree_bg"]
    sample_ext = rule["extensions"][0] if rule["extensions"] else ".ext"
    weight = "bold" if rule.get("bold") else "normal"
    slant = "italic" if rule.get("italic") else "roman"
    dialog.ftype_preview_lbl.configure(
        text=f"ornek_dosya{sample_ext}",
        bg=eff_bg,
        fg=rule["fg"] if rule.get("enabled", True) else "#7f8c8d",
        font=(TABLE_FONT_FAMILY, get_table_font_size(), weight, slant),
    )
    msg, color = _contrast_status(rule["fg"], eff_bg)
    dialog.ftype_contrast_lbl.configure(text=msg, text_color=color)


def _add_rule(dialog: Any) -> None:
    """Yeni dosya türü renk kuralı ekleme penceresini açar."""
    dlg = _FileTypeRuleDialog(dialog, dialog._working_file_type_rules)
    dialog.wait_window(dlg)
    if dlg.result_rule is None:
        return
    if dlg.updated_existing is not None:
        dialog._working_file_type_rules = [r for r in dlg.updated_existing if r.get("extensions")]
    dialog._working_file_type_rules.append(dlg.result_rule)
    refresh_file_types_tree(dialog, select_index=len(dialog._working_file_type_rules) - 1)


def _edit_selected_rule(dialog: Any) -> None:
    """Seçili dosya türü renk kuralını düzenleme penceresinde açar."""
    idx = _selected_rule_index(dialog)
    if idx is None or idx >= len(dialog._working_file_type_rules):
        return
    dlg = _FileTypeRuleDialog(dialog, dialog._working_file_type_rules, rule=dialog._working_file_type_rules[idx], edit_index=idx)
    dialog.wait_window(dlg)
    if dlg.result_rule is None:
        return
    if dlg.updated_existing is not None:
        dialog._working_file_type_rules = dlg.updated_existing
    dialog._working_file_type_rules[idx] = dlg.result_rule
    dialog._working_file_type_rules = [r for r in dialog._working_file_type_rules if r.get("extensions")]
    refresh_file_types_tree(dialog, select_index=min(idx, max(0, len(dialog._working_file_type_rules) - 1)))


def _delete_selected_rule(dialog: Any) -> None:
    """Seçili dosya türü renk kuralını listeden kaldırır."""
    idx = _selected_rule_index(dialog)
    if idx is None or idx >= len(dialog._working_file_type_rules):
        return
    del dialog._working_file_type_rules[idx]
    refresh_file_types_tree(dialog, select_index=min(idx, max(0, len(dialog._working_file_type_rules) - 1)))


def _toggle_selected_rule(dialog: Any) -> None:
    """Seçili kuralın aktif/pasif durumunu değiştirir."""
    idx = _selected_rule_index(dialog)
    if idx is None or idx >= len(dialog._working_file_type_rules):
        return
    cur = bool(dialog._working_file_type_rules[idx].get("enabled", True))
    dialog._working_file_type_rules[idx]["enabled"] = not cur
    refresh_file_types_tree(dialog, select_index=idx)


def _reset_rules(dialog: Any) -> None:
    """Renk kurallarını varsayılan Python/Markdown/JSON/Word tanımlarına döndürür."""
    dialog._working_file_type_rules = get_default_file_type_rules()
    refresh_file_types_tree(dialog, select_index=0)


def _export_rules(dialog: Any) -> None:
    """Mevcut renk kurallarını JSON dosyasına dışa aktarır."""
    path = filedialog.asksaveasfilename(
        parent=dialog,
        title="Dosya Türü Renklerini Dışa Aktar",
        defaultextension=".json",
        filetypes=[("JSON Dosyası", "*.json")],
    )
    if not path:
        return
    try:
        export_rules_to_json(path, dialog._working_file_type_rules)
        messagebox.showinfo("Başarılı", "Renk kuralları JSON dosyasına kaydedildi.", parent=dialog)
    except Exception as exc:
        messagebox.showerror("Hata", f"Dışa aktarma başarısız: {exc}", parent=dialog)


def _import_rules(dialog: Any) -> None:
    """JSON dosyasından dosya türü renk kurallarını içe aktarır."""
    path = filedialog.askopenfilename(
        parent=dialog,
        title="Dosya Türü Renklerini İçe Aktar",
        filetypes=[("JSON Dosyası", "*.json")],
    )
    if not path:
        return
    try:
        loaded = import_rules_from_json(path)
        if not loaded:
            messagebox.showwarning("Uyarı", "Seçilen JSON dosyasında geçerli kural bulunamadı.", parent=dialog)
            return
        dialog._working_file_type_rules = loaded
        refresh_file_types_tree(dialog, select_index=0)
    except Exception as exc:
        messagebox.showerror("Hata", f"İçe aktarma başarısız: {exc}", parent=dialog)


def apply_file_type_colors_from_dialog(dialog: Any, persist: bool) -> None:
    """Ayarlar penceresindeki dosya türü renk kurallarını canlı uygular ve istenirse kaydeder."""
    set_active_file_type_rules(dialog._working_file_type_rules)
    if persist:
        save_file_type_rules(getattr(dialog, "db", None), dialog._working_file_type_rules)


def restore_file_type_colors_from_dialog(dialog: Any) -> None:
    """Ayarlar penceresi iptal edildiğinde ilk renk kurallarını geri yükler."""
    set_active_file_type_rules(dialog._initial_file_type_rules)


def build_usage_tab(dialog: Any, parent: Any) -> None:
    """Kullanım sekmesindeki dosya açma ve çift tıklama davranışı ayarlarını oluşturur."""
    card = ctk.CTkFrame(parent, corner_radius=8)
    card.pack(fill="x", padx=8, pady=(8, 10))

    ctk.CTkLabel(card, text="Dosya Açma Davranışı", font=ctk.CTkFont(size=13, weight="bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 8))

    dialog.double_click_own_viewer_var = tk.BooleanVar(value=dialog._working_double_click_own_viewer)
    dialog.double_click_own_viewer_chk = ctk.CTkCheckBox(
        card,
        text="Çift tıklama kendi göstericisini açsın",
        variable=dialog.double_click_own_viewer_var,
        font=ctk.CTkFont(size=13),
        command=dialog._on_double_click_setting_changed,
    )
    dialog.double_click_own_viewer_chk.pack(anchor="w", padx=14, pady=(2, 8))

    ctk.CTkLabel(
        card,
        text=(
            "İşaretli olduğunda ana ekranda Markdown (.md), Python (.py), JSON (.json/.jsonl), "
            "Word (.docx), PDF (.pdf), UDF (.udf), desteklenen görüntü dosyaları "
            "(.jpg, .png, .gif, .bmp, .webp, .tif, .ico) ve ses dosyalarına çift tıklandığında program "
            "dosyayı kendi yerleşik göstericisinde (okuyucu modunda) açar.\n"
            "İşaretli değilse tüm bu dosyalar çift tıklanınca Windows'un varsayılan uygulamasıyla açılır."
        ),
        font=ctk.CTkFont(size=12),
        text_color="#90a4ae",
        anchor="w",
        justify="left",
        wraplength=760,
    ).pack(fill="x", padx=36, pady=(0, 14))
