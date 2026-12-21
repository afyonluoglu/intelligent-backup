"""Gelişmiş Arama sonuç tablosu, sonuç içi anlık süzgeç, sütun sıralama ve hızlı aksiyon çubuğu."""

import os
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_format_utils import sort_items_by_type_and_extension
from ib_ui.explorer.ib_icons import IconProvider, apply_treeview_heading_style
from ib_ui.explorer.ib_theme import THEMES
from ib_ui.explorer.ib_window_utils import Debouncer, attach_tooltip, bind_treeview_column_widths


class SearchResultsPanel(ctk.CTkFrame):
    """Arama sonuçlarını listeleyen, filtreleyen ve sıralayan panel bileşeni."""

    _COL_WIDTHS_SETTING_KEY = "adv_search_results_col_widths"

    _COL_LABELS = {
        "#0": "Dosya Adı",
        "location": "Konum",
        "type": "Tür",
        "size": "Boyut",
        "date": "Değiştirme Tarihi",
        "match": "Eşleşme",
    }

    def __init__(
        self,
        master,
        app,
        on_feed_listbox,
        on_go_location,
        on_copy_paths,
        on_toggle_preview=None,
        on_find_duplicates=None,
        on_selection_changed=None,
        **kwargs,
    ):
        """Sonuç araç çubuğunu ve Treeview sonuç tablosunu oluşturur."""
        super().__init__(master, corner_radius=8, **kwargs)
        self.app = app
        self._all_items = []
        self._row_item_map = {}
        self._sort_col = None
        self._sort_desc = False
        self._debouncer = Debouncer(self)
        self._on_selection_changed_cb = on_selection_changed

        self._build_toolbar(on_feed_listbox, on_go_location, on_copy_paths, on_toggle_preview, on_find_duplicates)
        self._build_table()

    def _build_toolbar(self, on_feed_listbox, on_go_location, on_copy_paths, on_toggle_preview, on_find_duplicates):
        """Tablo üstündeki sonuç içi süzgeç kutusunu ve hızlı aksiyon düğmelerini oluşturur."""
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=8, pady=(6, 4))

        self.quick_filter_var = ctk.StringVar(value="")
        self.quick_filter_entry = ctk.CTkEntry(
            bar,
            textvariable=self.quick_filter_var,
            placeholder_text="🔎 Sonuçlarda filtrele... (Esc temizler)",
            width=230,
            height=28,
        )
        self.quick_filter_entry.pack(side="left", padx=(0, 8))
        self.quick_filter_entry.bind("<KeyRelease>", lambda _e: self._debouncer.schedule("res_filter", 180, self._rerender_filtered))
        self.quick_filter_entry.bind("<Escape>", lambda _e: self.clear_quick_filter())

        self.only_dups_var = ctk.BooleanVar(value=False)
        self.only_dups_chk = ctk.CTkCheckBox(
            bar, text="Yalnız Kopyalar", variable=self.only_dups_var, width=118, command=self._rerender_filtered
        )

        self.preview_btn = ctk.CTkButton(
            bar,
            text="👁️ Ön İzleme",
            width=98,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=on_toggle_preview,
        )
        self.preview_btn.pack(side="right", padx=(4, 0))
        attach_tooltip(self.preview_btn, "Hızlı Ön İzleme (F3)", "Sağ tarafta dosya ve eşleşen satır ön izleme bölmesini açar/kapatır.")

        self.dup_btn = ctk.CTkButton(
            bar,
            text="♊ Kopyaları Bul",
            width=112,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=on_find_duplicates,
        )
        self.dup_btn.pack(side="right", padx=4)
        attach_tooltip(self.dup_btn, "Sonuç İçi Kopya (Duplicate) Analizi", "Listedeki dosyalar arasında birebir aynı içeriğe sahip kopyaları SHA-256 ile gruplar.")

        self.feed_btn = ctk.CTkButton(
            bar,
            text="📋 Listeye Aktar",
            width=120,
            height=28,
            fg_color="#1f538d",
            hover_color="#14375e",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=on_feed_listbox,
        )
        self.feed_btn.pack(side="right", padx=4)
        attach_tooltip(
            self.feed_btn,
            "Listeye Aktar (Feed to Listbox)",
            "Bulunan sonuçları (veya seçili satırları) ana penceredeki gezgin listesine yeni bir sanal sekme olarak aktarır.",
        )

        self.copy_path_btn = ctk.CTkButton(
            bar, text="📋 Yol Kopyala", width=98, height=28, fg_color="#37474f", hover_color="#455a64", command=on_copy_paths
        )
        self.copy_path_btn.pack(side="right", padx=4)

        self.goto_btn = ctk.CTkButton(
            bar, text="📂 Konuma Git", width=106, height=28, fg_color="#37474f", hover_color="#455a64", command=on_go_location
        )
        self.goto_btn.pack(side="right", padx=4)

        self.sel_info_label = ctk.CTkLabel(bar, text="Seçilen: 0", font=ctk.CTkFont(size=12), text_color="#90caf9")
        self.sel_info_label.pack(side="right", padx=6)

    def _build_table(self):
        """Sonuçları gösteren Treeview tablosunu ve kaydırma çubuklarını oluşturur."""
        self.table_wrap = tk.Frame(self, bg="#222222")
        self.table_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        self.scroll_y = ttk.Scrollbar(self.table_wrap, orient="vertical")
        self.scroll_y.pack(side="right", fill="y")
        self.scroll_x = ttk.Scrollbar(self.table_wrap, orient="horizontal")
        self.scroll_x.pack(side="bottom", fill="x")

        style = ttk.Style()
        style.configure("AdvSearch.Treeview", background="#222222", foreground="#ffffff", fieldbackground="#222222", font=("Segoe UI", 13), rowheight=32)
        apply_treeview_heading_style(style, "AdvSearch.Treeview.Heading", font=("Segoe UI", 11, "bold"))
        style.map("AdvSearch.Treeview", background=[("selected", "#1f538d")], foreground=[("selected", "#ffffff")])

        self.tree = ttk.Treeview(
            self.table_wrap,
            columns=("location", "type", "size", "date", "match"),
            show="tree headings",
            selectmode="extended",
            style="AdvSearch.Treeview",
            yscrollcommand=self.scroll_y.set,
            xscrollcommand=self.scroll_x.set,
        )
        self.tree.pack(side="left", fill="both", expand=True)
        self.scroll_y.config(command=self.tree.yview)
        self.scroll_x.config(command=self.tree.xview)

        for cid, title in self._COL_LABELS.items():
            self.tree.heading(cid, text=title, command=lambda c=cid: self.sort_by_column(c))

        self.tree.column("#0", width=250, minwidth=160, anchor="w")
        self.tree.column("location", width=270, minwidth=150, anchor="w")
        self.tree.column("type", width=60, minwidth=40, stretch=False, anchor="center")
        self.tree.column("size", width=60, minwidth=40, stretch=False, anchor="e")
        self.tree.column("date", width=140, minwidth=120, stretch=False, anchor="center")
        self.tree.column("match", width=85, minwidth=65, stretch=False, anchor="center")

        self.tree.tag_configure("row_python", foreground="#6BFD47")
        self.tree.tag_configure("row_markdown", foreground="#67e8f9")
        self.tree.tag_configure("row_json", foreground="#fbbf24")
        self.tree.tag_configure("row_word", foreground="#c084fc")
        bind_treeview_column_widths(self.tree, getattr(self.app, "db", None), self._COL_WIDTHS_SETTING_KEY)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_selection_label())

    def apply_theme(self, theme_dict):
        """Tablo ve sarmalayıcı renklerini aktif uygulama temasıyla günceller."""
        t = theme_dict or THEMES["dark"]
        self.table_wrap.configure(bg=t["tree_bg"])
        style = ttk.Style()
        style.configure("AdvSearch.Treeview", background=t["tree_bg"], foreground=t["tree_fg"], fieldbackground=t["tree_bg"])
        apply_treeview_heading_style(
            style, "AdvSearch.Treeview.Heading", background=t["tree_heading_bg"], foreground=t["tree_heading_fg"], font=("Segoe UI", 11, "bold")
        )
        style.map("AdvSearch.Treeview", background=[("selected", t["tree_selected_bg"])], foreground=[("selected", t["tree_selected_fg"])])
        self.tree.tag_configure("row_python", foreground=t["row_python_fg"])
        self.tree.tag_configure("row_markdown", foreground=t["row_markdown_fg"])
        self.tree.tag_configure("row_json", foreground=t["row_json_fg"])
        self.tree.tag_configure("row_word", foreground=t["row_word_fg"])
        self.sel_info_label.configure(text_color=t["text_accent"])

    def clear(self):
        """Tüm arama sonuçlarını ve tablo satırlarını temizler."""
        self._all_items.clear()
        self._row_item_map.clear()
        self.only_dups_var.set(False)
        self.only_dups_chk.pack_forget()
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        self._update_selection_label()

    def clear_quick_filter(self):
        """Sonuç içi anlık süzgeci temizler ve odağı tabloya taşır."""
        self.quick_filter_var.set("")
        self._rerender_filtered()
        self.tree.focus_set()
        return "break"

    def _matches_quick_filter(self, item):
        """Öğenin sonuç tablosu üzerindeki anlık metin ve kopya filtresine uyup uymadığını döndürür."""
        if self.only_dups_var.get() and not getattr(item, "duplicate_group_id", 0):
            return False
        q = self.quick_filter_var.get().strip().lower()
        if not q:
            return True
        return (
            q in item.name.lower()
            or q in item.rel_dir.lower()
            or q in item.parent_dir.lower()
            or q in item.file_type.lower()
        )

    def _insert_row(self, item):
        """Tek bir SearchResultItem nesnesini ikonu ve renk etiketiyle Treeview'a ekler."""
        ik = "folder" if item.is_folder else IconProvider.get_icon_key_for_filename(item.name)
        tags = {"python": ("row_python",), "markdown": ("row_markdown",), "json": ("row_json",), "word": ("row_word",)}.get(ik, ())
        loc_text = item.rel_dir if item.rel_dir and item.rel_dir != ".\\" else item.parent_dir
        icon_img = IconProvider.get_icon(self.app, ik) if self.app is not None else ""
        iid = self.tree.insert(
            "",
            "end",
            text=f" {item.name}",
            image=icon_img,
            values=(loc_text, item.file_type, item.size_display, item.date_display, item.match_summary),
            tags=tags,
        )
        self._row_item_map[iid] = item

    def add_results_batch(self, items):
        """Arka plan kuyruğundan gelen sonuç kümesini topluca kaydeder ve görünürse tabloya ekler."""
        if not items:
            return
        for item in items:
            self._all_items.append(item)
            if self._matches_quick_filter(item):
                self._insert_row(item)

    def _rerender_filtered(self):
        """Mevcut sonuç listesini aktif süzgeç ve sıralamayla yeniden çizer."""
        self._row_item_map.clear()
        for iid in self.tree.get_children(""):
            self.tree.delete(iid)
        for item in self._all_items:
            if self._matches_quick_filter(item):
                self._insert_row(item)
        if self._sort_col:
            self._apply_current_sort()
        self._update_selection_label()

    def sort_by_column(self, col_id):
        """Seçili sütuna göre sayısal/tarihsel/alfabetik sıralama uygular (Tür sütununda kategori içi uzantı ve ada göre)."""
        if self._sort_col == col_id:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_col = col_id
            self._sort_desc = False
        self._apply_current_sort()

    def _apply_current_sort(self):
        """Aktif sıralama sütununa ve yönüne göre tablo satırlarını yeniden sıralar."""
        col = self._sort_col
        if not col:
            return

        def _key_fn(iid):
            it = self._row_item_map.get(iid)
            if it is None:
                return (1, "")
            if col == "#0":
                return (0 if it.is_folder else 1, it.name.lower())
            if col == "location":
                return (it.rel_dir.lower(), it.parent_dir.lower(), it.name.lower())
            if col == "size":
                return (-1 if it.is_folder else it.size_bytes, it.name.lower())
            if col == "date":
                return (it.mtime_ts, it.name.lower())
            return (it.match_summary.lower(), it.name.lower())

        rows = list(self.tree.get_children(""))
        if col == "type":
            row_map = self._row_item_map
            sort_items_by_type_and_extension(
                rows,
                get_type=lambda iid: (row_map[iid].file_type if iid in row_map else ""),
                get_name=lambda iid: (row_map[iid].name if iid in row_map else ""),
                get_is_folder=lambda iid: (row_map[iid].is_folder if iid in row_map else False),
                reverse=self._sort_desc,
            )
        else:
            rows.sort(key=_key_fn, reverse=self._sort_desc)
        for idx, iid in enumerate(rows):
            self.tree.move(iid, "", idx)

        for cid, title in self._COL_LABELS.items():
            arrow = (" ▼" if self._sort_desc else " ▲") if cid == col else ""
            self.tree.heading(cid, text=f"{title}{arrow}")

    def _update_selection_label(self):
        """Seçili satır sayısını araç çubuğu etiketinde günceller ve ön izleme geri çağırmasını tetikler."""
        cnt = len(self.tree.selection())
        self.sel_info_label.configure(text=f"Seçilen: {cnt}")
        if self._on_selection_changed_cb is not None:
            self._on_selection_changed_cb()

    def apply_duplicate_groups(self, dup_groups):
        """Bulunan kopya dosya gruplarını sonuç öğelerine işler ve 'Yalnız Kopyalar' filtresini görünür kılar."""
        path_to_group = {}
        for g_idx, (_sz, paths) in enumerate(dup_groups or [], start=1):
            for p in paths:
                path_to_group[os.path.normcase(os.path.abspath(p))] = (g_idx, len(paths))

        for it in self._all_items:
            if it.is_folder or getattr(it, "is_archive_member", False):
                it.duplicate_group_id = 0
                continue
            key = os.path.normcase(os.path.abspath(it.full_path))
            g_info = path_to_group.get(key)
            if g_info:
                it.duplicate_group_id = g_info[0]
                it.match_summary = f"♊ Grup #{g_info[0]} ({g_info[1]})"
            else:
                it.duplicate_group_id = 0

        if dup_groups:
            if not self.only_dups_chk.winfo_manager():
                self.only_dups_chk.pack(side="left", padx=(0, 6), after=self.quick_filter_entry)
        else:
            self.only_dups_var.set(False)
            self.only_dups_chk.pack_forget()
        self._rerender_filtered()

    def get_selected_items(self):
        """Seçili satırlara karşılık gelen SearchResultItem listesini döndürür."""
        return [self._row_item_map[iid] for iid in self.tree.selection() if iid in self._row_item_map]

    def get_all_items(self):
        """Şu an tabloda görünür (süzülmüş) SearchResultItem listesini döndürür."""
        return [self._row_item_map[iid] for iid in self.tree.get_children("") if iid in self._row_item_map]

    def remove_paths(self, full_paths):
        """Silinen veya taşınan dosya yollarını sonuç önbelleğinden ve tablodan çıkarır."""
        rm_set = {os.path.normcase(os.path.normpath(p)) for p in (full_paths or []) if p}
        if not rm_set:
            return
        self._all_items = [
            it for it in self._all_items if os.path.normcase(os.path.normpath(it.full_path)) not in rm_set
        ]
        self._rerender_filtered()

    def update_renamed_path(self, old_path, new_path):
        """Yeniden adlandırılan bir öğenin sonuç kaydını ve tablo satırını günceller."""
        old_key = os.path.normcase(os.path.normpath(old_path))
        new_norm = os.path.normpath(new_path)
        for it in self._all_items:
            if os.path.normcase(os.path.normpath(it.full_path)) == old_key:
                it.full_path = new_norm
                it.name = os.path.basename(new_norm)
                it.parent_dir = os.path.dirname(new_norm)
        self._rerender_filtered()
