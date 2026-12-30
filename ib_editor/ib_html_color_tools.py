"""HTML Editör için satır içi renk seçici ve belge renk paleti yönetim penceresi."""

import tkinter as tk
from tkinter import colorchooser, ttk
from typing import Optional
import customtkinter as ctk

from ib_core.ib_menu_manager import compute_contrast_ratio
from ib_editor.ib_html_css_parser import (
    extract_document_color_palette,
    find_css_colors_in_text,
    normalize_css_color_to_hex,
    replace_color_in_document,
)
from ib_ui.explorer.ib_window_utils import configure_modal_dialog, release_modal_grab


def pick_and_apply_color_at_cursor(text_widget: tk.Text, parent=None, on_change=None) -> Optional[str]:
    """İmleç bir CSS rengi üzerindeyse onu renk penceresiyle değiştirir; değilse seçilen rengi imlece ekler."""
    source = text_widget.get("1.0", "end-1c")
    cursor_offset = len(text_widget.get("1.0", "insert"))
    target_match = None
    for match in find_css_colors_in_text(source):
        if match.start <= cursor_offset <= match.end:
            target_match = match
            break

    initial = (target_match.normalized_hex if target_match and target_match.normalized_hex else "#3b82f6")
    _rgb, hex_code = colorchooser.askcolor(color=initial, title="Renk Seç", parent=parent)
    if not hex_code:
        return None
    clean_hex = normalize_css_color_to_hex(hex_code) or hex_code

    if target_match is not None:
        start_idx = f"1.0 + {target_match.start} chars"
        end_idx = f"1.0 + {target_match.end} chars"
        text_widget.delete(start_idx, end_idx)
        text_widget.insert(start_idx, clean_hex)
    else:
        text_widget.insert("insert", clean_hex)

    if callable(on_change):
        on_change()
    return clean_hex


class HtmlColorPaletteDialog(ctk.CTkToplevel):
    """Belgedeki tüm CSS renklerini listeler ve tek tıkla toplu renk değişimi sağlar."""

    def __init__(self, parent, text_widget: tk.Text, on_change=None) -> None:
        """Renk paleti penceresini belgedeki benzersiz renklerle başlatır."""
        super().__init__(parent)
        self._parent = parent
        self._text = text_widget
        self._on_change = on_change
        self.title("Belge Renk Paleti")
        configure_modal_dialog(self, parent=parent, width=440, height=400, min_width=380, min_height=320, modal=True)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())

        self._build_ui()
        self._reload_palette()

    def _build_ui(self) -> None:
        """Renk tablosu ve toplu değiştirme düğmelerini oluşturur."""
        ctk.CTkLabel(
            self,
            text="Belgede Kullanılan Renkler (Çift tıkla → toplu değiştir)",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 6))

        wrap = tk.Frame(self, bg="#1e222a", relief="solid", bd=1)
        wrap.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        scroll = ttk.Scrollbar(wrap, orient="vertical")
        scroll.pack(side="right", fill="y")
        self.tree = ttk.Treeview(wrap, columns=("color", "count", "contrast"), show="headings", yscrollcommand=scroll.set)
        self.tree.heading("color", text="Renk")
        self.tree.heading("count", text="Kullanım")
        self.tree.heading("contrast", text="WCAG (Koyu Zemin)")
        self.tree.column("color", width=155, anchor="w")
        self.tree.column("count", width=75, anchor="center")
        self.tree.column("contrast", width=140, anchor="center")
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.tree.yview)
        self.tree.bind("<Double-1>", lambda _e: self._replace_selected())

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(bar, text="Seçili Rengi Toplu Değiştir...", width=200, command=self._replace_selected).pack(side="left")
        ctk.CTkButton(bar, text="Kapat", width=90, fg_color="#455a64", command=self._close).pack(side="right")

    def _reload_palette(self) -> None:
        """Aktif belgedeki renkleri yeniden tarayıp tabloya yükler."""
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        palette = extract_document_color_palette(self._text.get("1.0", "end-1c"))
        for idx, item in enumerate(palette):
            col = str(item["color"])
            tag = f"pal_{idx}"
            contrast_txt = "-"
            if col.startswith("#"):
                self.tree.tag_configure(tag, foreground=col)
                ratio = compute_contrast_ratio("#0f172a", col)
                contrast_txt = f"{ratio:.1f}:1 ✓" if ratio >= 4.5 else f"{ratio:.1f}:1 ⚠"
            self.tree.insert("", "end", iid=f"p_{idx}", values=(col, item["count"], contrast_txt), tags=(tag,))

    def _replace_selected(self) -> None:
        """Seçilen rengi belgedeki tüm eşleşmelerde yeni renkle değiştirir."""
        sel = self.tree.selection()
        if not sel:
            return
        old_color = str(self.tree.item(sel[0], "values")[0])
        initial = normalize_css_color_to_hex(old_color) or "#3b82f6"
        _rgb, new_hex = colorchooser.askcolor(color=initial, title=f"'{old_color}' Yerine Yeni Renk", parent=self)
        if not new_hex:
            return
        source = self._text.get("1.0", "end-1c")
        updated, count = replace_color_in_document(source, old_color, new_hex)
        if count > 0:
            self._text.delete("1.0", "end")
            self._text.insert("1.0", updated)
            if callable(self._on_change):
                self._on_change()
        self._reload_palette()

    def _close(self) -> None:
        """Pencereyi güvenli biçimde kapatır."""
        release_modal_grab(self, self._parent)
        self.destroy()
