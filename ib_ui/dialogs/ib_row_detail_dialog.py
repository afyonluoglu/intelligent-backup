import tkinter as tk
from tkinter import ttk
import customtkinter as ctk


def extract_treeview_row_pairs(tree, row_id):
    """Verilen Treeview satırının tüm sütun başlıklarını ve hücre değerlerini (Başlık, Değer) listesi olarak döndürür."""
    if not tree or not row_id or not tree.exists(row_id):
        return []
    pairs = []
    show_opt = str(tree.cget("show") or "")
    if "tree" in show_opt:
        root_hdr = (tree.heading("#0", "text") or "Öğe").strip()
        root_val = str(tree.item(row_id, "text") or "").strip()
        pairs.append((root_hdr, root_val))

    columns = list(tree["columns"] or ())
    values = list(tree.item(row_id, "values") or ())
    for idx, cid in enumerate(columns):
        hdr_txt = (tree.heading(cid, "text") or str(cid)).strip()
        val_txt = str(values[idx]) if idx < len(values) else ""
        pairs.append((hdr_txt, val_txt))
    return pairs


class RowDetailDialog(ctk.CTkToplevel):
    """Bir tablo satırındaki tüm alanları okunabilir şekilde 'Başlık: Değer' biçiminde satır satır gösteren pencere."""

    def __init__(self, parent, pairs, title="Satır Detayları"):
        """Satır detayı penceresini başlatır ve alan-değer çiftlerini ekrana yerleştirir."""
        super().__init__(parent)
        self.parent_win = parent
        self.pairs = list(pairs or [])
        self.title(f"📋 {title}")
        self.minsize(520, 320)
        self.transient(parent)

        w, h = 700, 440
        try:
            parent.update_idletasks()
            px = parent.winfo_rootx() + max((parent.winfo_width() - w) // 2, 0)
            py = parent.winfo_rooty() + max((parent.winfo_height() - h) // 2, 0)
            self.geometry(f"{w}x{h}+{px}+{py}")
        except Exception:
            self.geometry(f"{w}x{h}")

        self.bind("<Escape>", lambda _e: self.on_close())
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_ui(title)
        self.grab_set()
        self.after(50, self.focus_set)

    def _build_ui(self, title):
        """Başlık, kaydırılabilir 'Başlık: Değer' metin alanı ve kopyala/kapat butonlarını oluşturur."""
        ctk.CTkLabel(
            self,
            text=f"📋 {title}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#90caf9",
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 6))

        wrap = tk.Frame(self, bg="#1a1d24", bd=0)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        scroll_y = ttk.Scrollbar(wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        self.detail_text = tk.Text(
            wrap,
            bg="#1a1d24",
            fg="#e2e8f0",
            selectbackground="#264f78",
            font=("Segoe UI", 13),
            wrap="word",
            relief="flat",
            padx=12,
            pady=10,
            spacing1=3,
            spacing3=3,
            yscrollcommand=scroll_y.set,
        )
        self.detail_text.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.detail_text.yview)

        self.detail_text.tag_configure("hdr", foreground="#90caf9", font=("Segoe UI", 13, "bold"))
        self.detail_text.tag_configure("val", foreground="#f1f5f9", font=("Segoe UI", 13))

        self._plain_lines = []
        for idx, (hdr, val) in enumerate(self.pairs):
            if idx > 0:
                self.detail_text.insert("end", "\n")
            self.detail_text.insert("end", f"{hdr}:", "hdr")
            self.detail_text.insert("end", f" {val}", "val")
            self._plain_lines.append(f"{hdr}: {val}")

        self.detail_text.config(state="disabled")

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btn_bar,
            text="📋 Tümünü Kopyala",
            width=145,
            height=34,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self._copy_all_to_clipboard,
        ).pack(side="left")

        self.copy_status_lbl = ctk.CTkLabel(
            btn_bar, text="", font=ctk.CTkFont(size=12), text_color="#a5d6a7"
        )
        self.copy_status_lbl.pack(side="left", padx=10)

        ctk.CTkButton(
            btn_bar,
            text="Kapat (ESC)",
            width=120,
            height=34,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self.on_close,
        ).pack(side="right")

    def _copy_all_to_clipboard(self):
        """Görüntülenen tüm 'Başlık: Değer' satırlarını panoya kopyalar."""
        try:
            self.clipboard_clear()
            self.clipboard_append("\n".join(self._plain_lines))
            self.copy_status_lbl.configure(text="✅ Panoya kopyalandı")
        except Exception:
            pass

    def on_close(self):
        """Pencereyi kapatır ve varsa üst modal pencerenin odağını güvenli biçimde geri verir."""
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        try:
            if self.parent_win and self.parent_win.winfo_exists():
                self.parent_win.grab_set()
                self.parent_win.focus_set()
        except Exception:
            pass


def show_treeview_row_details(parent_window, tree, row_id, title="Satır Detayları"):
    """Seçili Treeview satırının tüm sütun başlık ve değerlerini detay penceresinde gösterir."""
    pairs = extract_treeview_row_pairs(tree, row_id)
    if not pairs:
        return None
    return RowDetailDialog(parent_window, pairs, title=title)


def bind_treeview_row_details(tree, parent_window, title="Satır Detayları"):
    """Bir Treeview tablosunun veri satırlarına çift tıklandığında satır detay penceresini açar."""
    def _on_double_click(event):
        region = tree.identify_region(event.x, event.y)
        row_id = tree.identify_row(event.y)
        if region not in ("cell", "tree") or not row_id:
            return
        show_treeview_row_details(parent_window, tree, row_id, title=title)

    tree.bind("<Double-1>", _on_double_click)
