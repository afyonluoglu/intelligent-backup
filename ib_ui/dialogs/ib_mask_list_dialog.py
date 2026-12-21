"""Yedekleme kuralları için çoklu dosya adı/maske listesi yönetim penceresi ve yardımcı fonksiyonları."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import EntryPlaceholderVar


def parse_mask_items(mask_str):
    """Maske metnini ';' öncelikli (yoksa ',') ayırıp boşluklardan arındırılmış öğe listesi döndürür."""
    raw = str(mask_str or "")
    if not raw.strip():
        return []
    parts = raw.split(";") if ";" in raw else raw.split(",")
    return [p.strip() for p in parts if p.strip()]


def join_mask_items(items, default_if_empty=""):
    """Öğe listesini büyük/küçük harf duyarsız yinelenenlerden arındırıp maske metnine birleştirir."""
    unique = []
    seen = set()
    for raw in (items or []):
        tok = str(raw or "").strip()
        if not tok:
            continue
        key = tok.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(tok)
    if not unique:
        return default_if_empty
    if len(unique) == 1 and "," in unique[0]:
        return f"{unique[0]};"
    return "; ".join(unique)


def format_mask_summary(mask_str, max_inline=2):
    """Kurallar tablosunda uzun dosya/maske listelerini okunaklı kısa özet biçiminde döndürür."""
    items = parse_mask_items(mask_str)
    if len(items) <= max_inline:
        return str(mask_str or "").strip()
    preview = ", ".join(items[:max_inline])
    return f"📋 {len(items)} öğe ({preview}...)"


def format_mask_btn_label(mask_str):
    """Maske liste yöneticisi butonunda gösterilecek dinamik etiketi döndürür."""
    items = parse_mask_items(mask_str)
    if len(items) > 1:
        return f"📋 {len(items)} öğe"
    return "📋 Liste"


def classify_mask_item_status(item, source_dir=""):
    """Öğe türünü ve yerel kaynak klasörü geçerliyse disk üzerindeki varlık durumunu döndürür."""
    tok = str(item or "").strip()
    if not tok:
        return ""
    if "*" in tok or "?" in tok:
        return "🔎 Maske"
    src_root = str(source_dir or "").strip()
    if src_root and os.path.isdir(src_root):
        rel = tok.replace("/", os.sep).lstrip("\\/")
        candidate = os.path.join(src_root, rel)
        return "✅ Mevcut" if os.path.exists(candidate) else "⚠️ Kaynakta yok"
    return "📄 Dosya"


class MaskListEditorDialog(ctk.CTkToplevel):
    """Kopyalanacak veya hariç tutulacak dosya/maske listesini satır satır yönetme penceresi."""

    def __init__(self, parent, title, initial_mask, source_dir="", default_if_empty="*.*", on_apply=None):
        """Liste düzenleme penceresini başlangıç maskesi ve kaynak klasör bilgisiyle oluşturur."""
        super().__init__(parent)
        self._source_dir = str(source_dir or "").strip()
        self._default_if_empty = str(default_if_empty if default_if_empty is not None else "")
        self._on_apply = on_apply
        self._items = parse_mask_items(initial_mask)

        self.title(title or "📋 Dosya / Maske Listesi")
        self.geometry("700x540")
        self.minsize(560, 420)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())

        self._build_ui()
        self._refresh_tree()

    def _build_ui(self):
        """Pencerenin arama, tablo, hızlı ekleme ve aksiyon çubuğu bileşenlerini oluşturur."""
        top_card = ctk.CTkFrame(self)
        top_card.pack(fill="x", padx=12, pady=(10, 6))

        if self._source_dir:
            ctk.CTkLabel(
                top_card,
                text=f"📂 Kaynak: {self._source_dir}",
                font=ctk.CTkFont(size=12),
                anchor="w",
            ).pack(fill="x", padx=12, pady=(8, 2))

        filter_row = ctk.CTkFrame(top_card, fg_color="transparent")
        filter_row.pack(fill="x", padx=12, pady=(4, 8))

        self.count_label = ctk.CTkLabel(
            filter_row,
            text="Toplam: 0 öğe",
            font=ctk.CTkFont(size=13, weight="bold"),
            width=145,
            anchor="w",
        )
        self.count_label.pack(side="left")

        self.filter_entry = ctk.CTkEntry(
            filter_row,
            placeholder_text="🔎 Listede ara...",
            font=ctk.CTkFont(size=12),
        )
        self.filter_entry.pack(side="left", fill="x", expand=True, padx=(8, 4))
        self.filter_var = EntryPlaceholderVar(self.filter_entry, on_change=self._refresh_tree)
        self.filter_entry.bind("<KeyRelease>", lambda _e: self._refresh_tree())

        ctk.CTkButton(
            filter_row,
            text="✕",
            width=32,
            height=28,
            fg_color="#455a64",
            hover_color="#37474f",
            command=lambda: self.filter_var.set(""),
        ).pack(side="left")

        table_card = ctk.CTkFrame(self)
        table_card.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        tree_wrap = tk.Frame(table_card, bg="#2b2b2b")
        tree_wrap.pack(fill="both", expand=True, padx=8, pady=8)
        scroll_y = ttk.Scrollbar(tree_wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("MaskList.Treeview", font=("Segoe UI", 12), rowheight=28)
        apply_treeview_heading_style(style, "MaskList.Treeview.Heading", font=("Segoe UI", 12, "bold"))

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("item", "status"),
            style="MaskList.Treeview",
            show="headings",
            yscrollcommand=scroll_y.set,
            selectmode="extended",
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)

        self.tree.heading("item", text="📄 Dosya Adı / Maske")
        self.tree.heading("status", text="Durum")
        self.tree.column("item", width=460, anchor="w")
        self.tree.column("status", width=140, anchor="center", stretch=False)
        self.tree.bind("<Delete>", lambda _e: self.remove_selected_items())

        add_card = ctk.CTkFrame(self)
        add_card.pack(fill="x", padx=12, pady=(0, 6))

        add_row = ctk.CTkFrame(add_card, fg_color="transparent")
        add_row.pack(fill="x", padx=10, pady=(8, 4))

        self.new_item_entry = ctk.CTkEntry(
            add_row,
            placeholder_text="Örn: *.docx veya dosya_adi.pdf (; ile birden fazla)",
            font=ctk.CTkFont(size=12),
        )
        self.new_item_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.new_item_entry.bind("<Return>", lambda _e: self._on_add_entry())

        ctk.CTkButton(
            add_row,
            text="➕ Ekle",
            width=90,
            height=28,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            command=self._on_add_entry,
        ).pack(side="left")

        action_row = ctk.CTkFrame(add_card, fg_color="transparent")
        action_row.pack(fill="x", padx=10, pady=(4, 8))

        ctk.CTkButton(
            action_row,
            text="📂 Dosya Ekle...",
            width=130,
            height=28,
            fg_color="#1f538d",
            command=self.browse_and_add_files,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            action_row,
            text="🗑️ Seçilenleri Çıkar",
            width=145,
            height=28,
            fg_color="#b71c1c",
            hover_color="#7f0000",
            command=self.remove_selected_items,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            action_row,
            text="🔤 A-Z Sırala",
            width=110,
            height=28,
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.sort_items,
        ).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            action_row,
            text="🧹 Yinelenenleri Temizle",
            width=170,
            height=28,
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.deduplicate_items,
        ).pack(side="left")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=12, pady=(2, 10))

        ctk.CTkButton(
            footer,
            text="İptal",
            width=100,
            height=34,
            fg_color="#555555",
            hover_color="#444444",
            command=self.destroy,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            footer,
            text="✅ Uygula",
            width=130,
            height=34,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.apply_and_close,
        ).pack(side="right")

    def _refresh_tree(self):
        """Arama filtresini uygulayarak listedeki satırları ve sayaç etiketini yeniler."""
        if not hasattr(self, "tree"):
            return
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        query = self.filter_var.get().strip().lower() if hasattr(self, "filter_var") else ""
        shown = 0
        for idx, item in enumerate(self._items):
            if query and query not in item.lower():
                continue
            status = classify_mask_item_status(item, self._source_dir)
            self.tree.insert("", "end", iid=f"row_{idx}", values=(item, status))
            shown += 1

        if hasattr(self, "count_label"):
            total = len(self._items)
            text = f"Gösterilen: {shown} / {total}" if query else f"Toplam: {total} öğe"
            self.count_label.configure(text=text)

    def _on_add_entry(self):
        """Hızlı ekleme kutusundaki öğeleri listeye ekler ve kutuyu temizler."""
        raw = self.new_item_entry.get().strip()
        if not raw:
            return
        added = self.add_items(parse_mask_items(raw))
        self.new_item_entry.delete(0, "end")
        if added == 0:
            messagebox.showinfo("Bilgi", "Girilen öğe(ler) zaten listede mevcut.", parent=self)

    def add_items(self, new_items):
        """Verilen öğeleri büyük/küçük harf duyarsız tekillikle listeye ekler ve eklenen sayıyı döndürür."""
        existing_low = {it.lower() for it in self._items}
        added = 0
        for raw in (new_items or []):
            tok = str(raw or "").strip()
            if not tok or tok.lower() in existing_low:
                continue
            existing_low.add(tok.lower())
            self._items.append(tok)
            added += 1
        if added:
            self._refresh_tree()
        return added

    def browse_and_add_files(self):
        """Dosya seçme penceresi açıp seçilen dosyaları (mümkünse kaynak göreli yol olarak) listeye ekler."""
        init_dir = self._source_dir if (self._source_dir and os.path.isdir(self._source_dir)) else None
        chosen = filedialog.askopenfilenames(
            title="Listeye Eklenecek Dosyaları Seçin",
            initialdir=init_dir,
            parent=self,
        )
        if not chosen:
            return

        to_add = []
        src_norm = os.path.normpath(self._source_dir) if (self._source_dir and os.path.isdir(self._source_dir)) else ""
        for fp in chosen:
            norm_fp = os.path.normpath(fp)
            entry_val = os.path.basename(norm_fp)
            if src_norm:
                try:
                    if os.path.commonpath([src_norm, norm_fp]).lower() == src_norm.lower():
                        rel = os.path.relpath(norm_fp, src_norm)
                        entry_val = os.path.basename(norm_fp) if os.path.dirname(rel) == "" else rel
                except ValueError:
                    pass
            to_add.append(entry_val)
        self.add_items(to_add)

    def remove_selected_items(self):
        """Tabloda seçili satırlara karşılık gelen öğeleri listeden çıkarır."""
        sel = self.tree.selection()
        if not sel:
            return
        indices = set()
        for iid in sel:
            if iid.startswith("row_"):
                try:
                    indices.add(int(iid[4:]))
                except ValueError:
                    pass
        if not indices:
            return
        self._items = [it for idx, it in enumerate(self._items) if idx not in indices]
        self._refresh_tree()

    def sort_items(self):
        """Liste öğelerini büyük/küçük harf duyarsız olarak A-Z sıralar."""
        self._items.sort(key=lambda s: s.lower())
        self._refresh_tree()

    def deduplicate_items(self):
        """Listedeki yinelenen öğeleri sırasını koruyarak temizler."""
        self._items = parse_mask_items(join_mask_items(self._items, default_if_empty=""))
        self._refresh_tree()

    def apply_and_close(self):
        """Güncel listeyi maske metnine birleştirir, geri çağrıyı tetikler ve pencereyi kapatır."""
        result_mask = join_mask_items(self._items, default_if_empty=self._default_if_empty)
        if callable(self._on_apply):
            self._on_apply(result_mask)
        self.destroy()
