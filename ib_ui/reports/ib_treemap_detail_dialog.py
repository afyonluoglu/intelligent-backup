"""İnteraktif TreeMap kutusu detay penceresi ve saf veri hazırlama/filtreleme/sıralama yardımcıları."""

from fnmatch import fnmatchcase
import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Sequence, Tuple
import customtkinter as ctk

from ib_core.ib_format_utils import format_number_tr
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_theme import get_color
from ib_ui.explorer.ib_window_utils import Debouncer, sync_window_to_parent
from ib_ui.reports.ib_treemap_detail_actions import TreeMapDetailActionsMixin, format_sim_status
from ib_ui.reports.ib_treemap_detail_views import (
    DESC_DEFAULT_COLS,
    FILE_COLUMNS_SPEC,
    VIEW_EXTENSIONS,
    VIEW_FILES,
    VIEW_FOLDERS,
    VIEW_ORDER,
    get_columns_spec,
    group_records_by_extension,
    group_records_by_folder,
    sort_extension_groups,
    sort_folder_groups,
    summarize_selected_view_rows,
)

DISPLAY_ROW_LIMIT = 1000
COLUMNS_SPEC = FILE_COLUMNS_SPEC


def compute_folder_recursive_totals(file_tuples: Sequence[Tuple[str, int]]) -> Dict[str, int]:
    """Her göreli klasör için alt klasörleri dahil toplam dosya boyutunu (bayt) hesaplar."""
    totals: Dict[str, int] = {}
    for raw_folder, fsize in file_tuples:
        size_val = int(fsize or 0)
        norm = str(raw_folder or "").replace("/", "\\").strip("\\")
        if not norm:
            totals[""] = totals.get("", 0) + size_val
            continue
        parts = [p for p in norm.split("\\") if p]
        prefix = ""
        for part in parts:
            prefix = f"{prefix}\\{part}" if prefix else part
            totals[prefix] = totals.get(prefix, 0) + size_val
    return totals


def extract_treemap_box_files(stats: Dict[str, Any], node_info: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Tarama istatistiklerinden seçili TreeMap kutusunun kapsamındaki dosya kayıtlarını üretir."""
    scanned = stats.get("scanned_files") or []
    is_other = bool(node_info.get("is_other"))
    target_label = str(node_info.get("label") or "")
    top_sub_names = set(node_info.get("top_sub_names") or ())

    matched_rows = []
    folder_pairs: List[Tuple[str, int]] = []
    box_bytes_sum = 0

    for entry in scanned:
        top_sub, name, rel_path, full_path, fsize, ext_key, d_str, sim_matched = entry
        top_key = str(top_sub or "")
        if is_other:
            if top_key in top_sub_names:
                continue
        else:
            if top_key != target_label:
                continue
        size_val = int(fsize or 0)
        folder_rel = os.path.dirname(str(rel_path or "")).replace("/", "\\").strip("\\")
        folder_pairs.append((folder_rel, size_val))
        box_bytes_sum += size_val
        matched_rows.append((folder_rel, name, rel_path, full_path, size_val, ext_key, d_str, sim_matched))

    folder_totals = compute_folder_recursive_totals(folder_pairs)
    denom = box_bytes_sum or int(node_info.get("bytes") or 0)

    records: List[Dict[str, Any]] = []
    for folder_rel, name, rel_path, full_path, size_val, ext_key, d_str, sim_matched in matched_rows:
        folder_lbl = folder_rel if folder_rel else "(Kök)"
        folder_bytes = int(folder_totals.get(folder_rel, 0))
        folder_display = f"{folder_lbl} ({MTPService.format_file_size(folder_bytes)})"
        box_pct = (size_val / denom * 100.0) if denom > 0 else 0.0
        records.append({
            "name": str(name),
            "folder": folder_lbl,
            "folder_bytes": folder_bytes,
            "folder_display": folder_display,
            "rel_path": str(rel_path),
            "full_path": str(full_path),
            "ext": str(ext_key or "(uzantısız)"),
            "size_bytes": size_val,
            "box_pct": box_pct,
            "date": str(d_str or "-"),
            "sim_matched": sim_matched,
            "sim_status": format_sim_status(sim_matched),
        })
    return records


def build_extension_filter_options(records: Sequence[Dict[str, Any]]) -> Tuple[List[str], Dict[str, str]]:
    """Kutu içindeki uzantıları toplam boyuta göre sıralayıp ComboBox seçenek listesi ve eşleşme sözlüğü üretir."""
    ext_totals: Dict[str, List[int]] = {}
    for rec in records:
        ext = rec["ext"]
        entry = ext_totals.get(ext)
        if entry is None:
            ext_totals[ext] = [1, int(rec["size_bytes"])]
        else:
            entry[0] += 1
            entry[1] += int(rec["size_bytes"])

    values = ["Tümü"]
    label_to_ext: Dict[str, str] = {"Tümü": "ALL"}
    for ext, (cnt, tot_b) in sorted(ext_totals.items(), key=lambda kv: kv[1][1], reverse=True):
        label = f"{ext} ({format_number_tr(cnt)} • {MTPService.format_file_size(tot_b)})"
        values.append(label)
        label_to_ext[label] = ext
    return values, label_to_ext


def filter_and_sort_box_files(
    records: Sequence[Dict[str, Any]],
    query: str = "",
    ext_filter: str = "ALL",
    sort_col: str = "size_bytes",
    sort_reverse: bool = True,
) -> List[Dict[str, Any]]:
    """Dosya kayıtlarını uzantı filtresi ve arama sorgusuna göre süzüp belirtilen sütuna göre sıralar."""
    q = str(query or "").strip().lower()
    use_glob = any(ch in q for ch in ("*", "?"))
    terms = [] if use_glob else [t for t in q.split() if t]

    filtered: List[Dict[str, Any]] = []
    for rec in records:
        if ext_filter and ext_filter != "ALL" and rec["ext"] != ext_filter:
            continue
        if q:
            name_low = rec["name"].lower()
            rel_low = rec["rel_path"].lower()
            if use_glob:
                if not (fnmatchcase(name_low, q) or fnmatchcase(rel_low, q)):
                    continue
            else:
                hay = f"{name_low} {rec['folder'].lower()} {rel_low} {rec['ext'].lower()}"
                if not all(term in hay for term in terms):
                    continue
        filtered.append(rec)

    if sort_col == "name":
        key_fn = lambda r: r["name"].lower()
    elif sort_col == "folder":
        key_fn = lambda r: (r["folder"].lower(), -r["size_bytes"])
    elif sort_col == "ext":
        key_fn = lambda r: (r["ext"].lower(), -r["size_bytes"])
    elif sort_col == "box_pct":
        key_fn = lambda r: r["box_pct"]
    elif sort_col == "date":
        key_fn = lambda r: r["date"]
    elif sort_col == "sim_status":
        key_fn = lambda r: r.get("sim_status", "")
    else:
        key_fn = lambda r: r["size_bytes"]

    return sorted(filtered, key=key_fn, reverse=sort_reverse)


def summarize_box_records(
    all_records: Sequence[Dict[str, Any]],
    filtered_records: Sequence[Dict[str, Any]],
    selected_records: Sequence[Dict[str, Any]],
    box_total_bytes: int = 0,
) -> Dict[str, Any]:
    """Kutu geneli, filtrelenmiş ve seçili dosya kayıtları için KPI özet metriklerini hesaplar."""
    rec_total_bytes = sum(int(r["size_bytes"]) for r in all_records)
    denom = rec_total_bytes if rec_total_bytes > 0 else int(box_total_bytes or 0)

    ext_bytes: Dict[str, List[int]] = {}
    for rec in all_records:
        ext = rec["ext"]
        entry = ext_bytes.get(ext)
        if entry is None:
            ext_bytes[ext] = [1, int(rec["size_bytes"])]
        else:
            entry[0] += 1
            entry[1] += int(rec["size_bytes"])

    if ext_bytes:
        top_ext, (top_cnt, top_b) = max(ext_bytes.items(), key=lambda kv: kv[1][1])
    else:
        top_ext, top_cnt, top_b = "-", 0, 0

    filt_bytes = sum(int(r["size_bytes"]) for r in filtered_records)
    sel_bytes = sum(int(r["size_bytes"]) for r in selected_records)
    return {
        "total_files": len(all_records),
        "total_bytes": denom,
        "top_ext": top_ext,
        "top_ext_count": top_cnt,
        "top_ext_bytes": top_b,
        "filtered_files": len(filtered_records),
        "filtered_bytes": filt_bytes,
        "filtered_pct": (filt_bytes / denom * 100.0) if denom > 0 else 0.0,
        "selected_files": len(selected_records),
        "selected_bytes": sel_bytes,
        "selected_pct": (sel_bytes / denom * 100.0) if denom > 0 else 0.0,
    }


class TreeMapDetailDialog(ctk.CTkToplevel, TreeMapDetailActionsMixin):
    """Seçilen İnteraktif TreeMap kutusundaki dosyaları KPI özeti, filtreleme ve sıralamayla gösteren pencere."""

    def __init__(self, parent, node_info: Dict[str, Any], stats: Dict[str, Any]):
        """Detay penceresini başlatır, kutu dosyalarını çıkarır ve tabloyu doldurur."""
        super().__init__(parent)
        self.app_ref = getattr(parent, "app_ref", None)
        self._context_menu = None
        self.node_info = dict(node_info or {})
        self.stats = stats or {}
        self.box_label = str(self.node_info.get("label") or "Kutu")
        self.all_records = extract_treemap_box_files(self.stats, self.node_info)
        self.filtered_records: List[Dict[str, Any]] = []
        self.current_view_rows: List[Dict[str, Any]] = []
        self._row_record_map: Dict[str, Dict[str, Any]] = {}
        self.view_mode = VIEW_FILES
        self.sort_col = "size_bytes"
        self.sort_reverse = True
        self.show_all_rows = False
        self._filter_debouncer = Debouncer(self)

        self.ext_values, self._ext_label_map = build_extension_filter_options(self.all_records)
        self.ext_var = ctk.StringVar(value="Tümü")

        self.title(f"🗺️ TreeMap Detayı — {self.box_label}")
        sync_window_to_parent(self, parent, fallback_geometry="1060x680+140+60")
        self.minsize(840, 520)
        self.transient(parent)
        self.bind("<Escape>", self._on_escape)
        self.after(40, self.focus_set)

        self._build_ui()
        self._refresh_table()

    def _create_kpi_card(self, parent, title: str, default_val: str, bg_color: str, title_color: str):
        """Üst özet şeridinde tek bir KPI kartı oluşturur ve değer etiketini döndürür."""
        card = ctk.CTkFrame(parent, fg_color=bg_color, corner_radius=8)
        card.pack(side="left", fill="x", expand=True, padx=4)
        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color=title_color
        ).pack(padx=10, pady=(6, 1), anchor="w")
        lbl = ctk.CTkLabel(
            card, text=default_val, font=ctk.CTkFont(size=13, weight="bold"), text_color="#ffffff"
        )
        lbl.pack(padx=10, pady=(0, 7), anchor="w")
        return lbl

    def _build_ui(self):
        """Başlık, canlı KPI şeridi, arama/uzantı filtresi, sıralanabilir tablo ve alt barı oluşturur."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            header,
            text=f"📦 {self.box_label}",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).pack(side="left")

        pct = float(self.node_info.get("pct") or 0.0)
        ctk.CTkLabel(
            header,
            text=f"Genel taramadaki pay: %{pct:.1f}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=get_color("text_accent", "#90caf9"),
        ).pack(side="right")

        kpi_bar = ctk.CTkFrame(self, fg_color="transparent")
        kpi_bar.pack(fill="x", padx=10, pady=(2, 6))
        self.kpi_total_lbl = self._create_kpi_card(
            kpi_bar, "📦 Kutu Toplam Boyutu", "0 B (0 dosya)", "#17385c", "#90caf9"
        )
        self.kpi_top_ext_lbl = self._create_kpi_card(
            kpi_bar, "🧩 En Büyük Uzantı", "-", "#311b92", "#b39ddb"
        )
        self.kpi_filtered_lbl = self._create_kpi_card(
            kpi_bar, "🔍 Gösterilen (Filtre)", "0 dosya (0 B)", "#1b3a24", "#a5d6a7"
        )
        self.kpi_selected_lbl = self._create_kpi_card(
            kpi_bar, "☑️ Seçilen Öğeler", "0 dosya (0 B)", "#263238", "#b0bec5"
        )

        mode_bar = ctk.CTkFrame(self, fg_color="transparent")
        mode_bar.pack(fill="x", padx=14, pady=(0, 4))
        self.view_mode_seg = ctk.CTkSegmentedButton(
            mode_bar,
            values=list(VIEW_ORDER),
            command=self._on_view_mode_changed,
        )
        self.view_mode_seg.set(VIEW_FILES)
        self.view_mode_seg.pack(side="left")

        self.view_hint_lbl = ctk.CTkLabel(
            mode_bar,
            text="💡 Çift tık: Dosyayı aç  •  Sağ tık: Menü",
            font=ctk.CTkFont(size=12),
            text_color=get_color("text_accent", "#90caf9"),
            anchor="e",
        )
        self.view_hint_lbl.pack(side="right")

        filter_bar = ctk.CTkFrame(self, fg_color="transparent")
        filter_bar.pack(fill="x", padx=14, pady=(2, 6))

        self.search_entry = ctk.CTkEntry(
            filter_bar,
            placeholder_text="Dosya adı, klasör veya *.uzantı ara...",
            width=340,
            height=30,
            font=ctk.CTkFont(size=12),
        )
        self.search_entry.pack(side="left", padx=(0, 8))
        self.search_entry.bind(
            "<KeyRelease>",
            lambda _e: self._filter_debouncer.schedule("treemap_filter", 180, self._refresh_table),
        )

        ctk.CTkLabel(
            filter_bar, text="Uzantı:", font=ctk.CTkFont(size=12, weight="bold")
        ).pack(side="left", padx=(4, 6))

        self.ext_combo = ctk.CTkComboBox(
            filter_bar,
            variable=self.ext_var,
            values=self.ext_values,
            width=240,
            height=30,
            state="readonly",
            command=lambda _v: self._refresh_table(),
        )
        self.ext_combo.pack(side="left", padx=(0, 8))

        self.clear_filter_btn = ctk.CTkButton(
            filter_bar,
            text="✖ Temizle",
            width=96,
            height=30,
            fg_color=get_color("btn_muted", "#37474f"),
            hover_color=get_color("btn_muted_hover", "#455a64"),
            command=self.clear_filters,
        )
        self.clear_filter_btn.pack(side="left")

        table_wrap = tk.Frame(self, bg=get_color("bg_card", "#2b2b2b"))
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 6))

        scroll_y = ttk.Scrollbar(table_wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")
        scroll_x = ttk.Scrollbar(table_wrap, orient="horizontal")
        scroll_x.pack(side="bottom", fill="x")

        style = ttk.Style()
        style.configure(
            "TreeMapDetail.Treeview",
            background=get_color("tree_bg", "#222222"),
            foreground=get_color("tree_fg", "#ffffff"),
            fieldbackground=get_color("tree_bg", "#222222"),
            font=("Segoe UI", 11),
            rowheight=26,
        )
        style.map(
            "TreeMapDetail.Treeview",
            background=[("selected", get_color("tree_selected_bg", "#1f538d"))],
            foreground=[("selected", get_color("tree_selected_fg", "#ffffff"))],
        )
        apply_treeview_heading_style(
            style,
            "TreeMapDetail.Treeview.Heading",
            font=("Segoe UI", 11, "bold"),
            background=get_color("tree_heading_bg", "#2b2b2b"),
            foreground=get_color("tree_heading_fg", "#ffffff"),
            hover_bg=get_color("btn_muted_hover", "#455a64"),
            pressed_bg=get_color("accent_blue", "#1f538d"),
        )

        col_ids = [c[0] for c in COLUMNS_SPEC]
        self.tree = ttk.Treeview(
            table_wrap,
            columns=col_ids,
            show="headings",
            selectmode="extended",
            style="TreeMapDetail.Treeview",
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)
        scroll_x.config(command=self.tree.xview)

        for cid, title, width, anchor in COLUMNS_SPEC:
            self.tree.heading(cid, text=title, command=lambda c=cid: self.sort_by_column(c))
            self.tree.column(cid, width=width, anchor=anchor)

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_selection_kpi())
        self.tree.bind("<Double-1>", self._on_tree_double_click)
        self.tree.bind("<Button-3>", self._on_tree_right_click)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=14, pady=(0, 12))

        self.footer_info_lbl = ctk.CTkLabel(
            footer,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=get_color("text_muted", "#90a4ae"),
            anchor="w",
        )
        self.footer_info_lbl.pack(side="left")

        self.show_all_btn = ctk.CTkButton(
            footer,
            text="Tümünü Göster",
            width=124,
            height=28,
            fg_color=get_color("btn_muted", "#37474f"),
            hover_color=get_color("btn_muted_hover", "#455a64"),
            command=self._show_all_rows,
        )

        self.close_btn = ctk.CTkButton(
            footer,
            text="Kapat (ESC)",
            width=124,
            height=30,
            fg_color=get_color("accent_blue", "#1f538d"),
            hover_color=get_color("accent_blue_hover", "#14375e"),
            command=self.destroy,
        )
        self.close_btn.pack(side="right")

        self.export_csv_btn = ctk.CTkButton(
            footer,
            text="📊 CSV Dışa Aktar",
            width=140,
            height=30,
            fg_color=get_color("accent_green", "#2e7d32"),
            hover_color=get_color("accent_green_hover", "#1b5e20"),
            command=self._export_current_view_csv,
        )
        self.export_csv_btn.pack(side="right", padx=(0, 8))

    def _on_escape(self, _event=None):
        """Arama kutusu doluysa önce filtreyi temizler; aksi halde pencereyi kapatır."""
        if self.search_entry.get().strip():
            self.clear_filters()
            return "break"
        self.destroy()
        return "break"

    def clear_filters(self):
        """Arama metnini ve uzantı filtresini sıfırlayıp tabloyu yeniden doldurur."""
        self.search_entry.delete(0, "end")
        self.ext_var.set("Tümü")
        self.show_all_rows = False
        self._refresh_table()

    def _on_view_mode_changed(self, value: str):
        """Görünüm modunu (Dosyalar / Alt Klasörler / Uzantılar) değiştirip tabloyu yeniden kurar."""
        self.view_mode = value if value in VIEW_ORDER else VIEW_FILES
        self.sort_col = "size_bytes"
        self.sort_reverse = True
        self.show_all_rows = False
        if hasattr(self, "view_hint_lbl"):
            hint = (
                "💡 Çift tık: Dosyalara in  •  Sağ tık: Menü"
                if self.view_mode in (VIEW_FOLDERS, VIEW_EXTENSIONS)
                else "💡 Çift tık: Dosyayı aç  •  Sağ tık: Menü"
            )
            self.view_hint_lbl.configure(text=hint)
        self._apply_view_columns()
        self._refresh_table()

    def _apply_view_columns(self):
        """Aktif görünüm moduna göre tablo sütunlarını, genişliklerini ve hizalamalarını günceller."""
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        col_spec = get_columns_spec(self.view_mode)
        col_ids = [c[0] for c in col_spec]
        self.tree.configure(columns=col_ids, displaycolumns=col_ids)
        for cid, title, width, anchor in col_spec:
            self.tree.heading(cid, text=title, command=lambda c=cid: self.sort_by_column(c))
            self.tree.column(cid, width=width, anchor=anchor)

    def _on_tree_double_click(self, _event=None):
        """Dosyalarda dosyayı açar; alt klasör veya uzantı görünümünde grubun dosyalarına iner."""
        selected = self.tree.selection()
        if not selected:
            return
        rec = self._row_record_map.get(selected[0])
        if not rec:
            return
        if self.view_mode == VIEW_FILES:
            self._open_file_record(rec)
            return
        if self.view_mode == VIEW_FOLDERS:
            folder_val = str(rec.get("folder") or "")
            self.search_entry.delete(0, "end")
            if folder_val and folder_val != "(Kök)":
                self.search_entry.insert(0, folder_val)
            self.view_mode_seg.set(VIEW_FILES)
            self._on_view_mode_changed(VIEW_FILES)
        elif self.view_mode == VIEW_EXTENSIONS:
            ext_val = str(rec.get("ext") or "")
            for label, code in self._ext_label_map.items():
                if code == ext_val:
                    self.ext_var.set(label)
                    break
            self.view_mode_seg.set(VIEW_FILES)
            self._on_view_mode_changed(VIEW_FILES)

    def sort_by_column(self, col_key: str):
        """Tıklanan sütun başlığına göre artan/azalan sıralama yönünü değiştirip tabloyu yeniler."""
        if self.sort_col == col_key:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col_key
            self.sort_reverse = col_key in DESC_DEFAULT_COLS
        self._refresh_table()

    def _update_heading_arrows(self):
        """Aktif sıralama sütununun başlığına yön oku (▲/▼) ekler."""
        arrow = " ▼" if self.sort_reverse else " ▲"
        for cid, title, _w, _a in get_columns_spec(self.view_mode):
            text = f"{title}{arrow}" if cid == self.sort_col else title
            self.tree.heading(cid, text=text)

    def _show_all_rows(self):
        """Performans sınırını kaldırıp filtrelenmiş tüm satırları tabloda gösterir."""
        self.show_all_rows = True
        self._refresh_table()

    def _get_box_denom_bytes(self) -> int:
        """Pay yüzdesi hesabı için kutu toplam bayt değerini döndürür."""
        total = sum(int(r["size_bytes"]) for r in self.all_records)
        return total if total > 0 else int(self.node_info.get("bytes") or 0)

    def _refresh_table(self):
        """Aktif görünüm, arama, uzantı filtresi ve sıralamayı uygulayarak tabloyu ve KPI kartlarını günceller."""
        query = self.search_entry.get()
        ext_code = self._ext_label_map.get(self.ext_var.get(), "ALL")
        self.filtered_records = filter_and_sort_box_files(
            self.all_records,
            query=query,
            ext_filter=ext_code,
            sort_col=self.sort_col if self.view_mode == VIEW_FILES else "size_bytes",
            sort_reverse=self.sort_reverse if self.view_mode == VIEW_FILES else True,
        )
        box_denom = self._get_box_denom_bytes()

        if self.view_mode == VIEW_FOLDERS:
            groups = group_records_by_folder(self.filtered_records, box_total_bytes=box_denom, query=query)
            self.current_view_rows = sort_folder_groups(groups, self.sort_col, self.sort_reverse)
        elif self.view_mode == VIEW_EXTENSIONS:
            groups = group_records_by_extension(self.filtered_records, box_total_bytes=box_denom)
            self.current_view_rows = sort_extension_groups(groups, self.sort_col, self.sort_reverse)
        else:
            self.current_view_rows = self.filtered_records

        self._update_heading_arrows()

        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self._row_record_map.clear()

        visible_rows = (
            self.current_view_rows
            if self.show_all_rows
            else self.current_view_rows[:DISPLAY_ROW_LIMIT]
        )
        for rec in visible_rows:
            if self.view_mode == VIEW_FOLDERS:
                vals = (
                    rec["folder"],
                    format_number_tr(rec["file_count"]),
                    format_number_tr(rec["direct_count"]),
                    MTPService.format_file_size(rec["size_bytes"]),
                    f"%{rec['box_pct']:.1f}",
                    rec["top_ext"],
                )
            elif self.view_mode == VIEW_EXTENSIONS:
                vals = (
                    rec["ext"],
                    format_number_tr(rec["file_count"]),
                    MTPService.format_file_size(rec["size_bytes"]),
                    MTPService.format_file_size(rec["avg_bytes"]),
                    f"%{rec['box_pct']:.1f}",
                    rec["max_file"],
                )
            else:
                vals = (
                    rec["name"],
                    rec["folder_display"],
                    rec["ext"],
                    MTPService.format_file_size(rec["size_bytes"]),
                    f"%{rec['box_pct']:.1f}",
                    rec["date"],
                    rec.get("sim_status", "-"),
                )
            row_id = self.tree.insert("", "end", values=vals)
            self._row_record_map[row_id] = rec

        self._update_kpis(visible_count=len(visible_rows))

    def _update_kpis(self, visible_count: int):
        """Kutu toplamı, en büyük uzantı, filtrelenen ve seçili özet kartlarını ve alt barı günceller."""
        summary = summarize_box_records(
            self.all_records,
            self.filtered_records,
            [],
            box_total_bytes=int(self.node_info.get("bytes") or 0),
        )
        self.kpi_total_lbl.configure(
            text=f"{MTPService.format_file_size(summary['total_bytes'])} ({format_number_tr(summary['total_files'])} dosya)"
        )
        if summary["top_ext"] != "-":
            self.kpi_top_ext_lbl.configure(
                text=f"{summary['top_ext']} ({MTPService.format_file_size(summary['top_ext_bytes'])} • {format_number_tr(summary['top_ext_count'])} ds)"
            )
        else:
            self.kpi_top_ext_lbl.configure(text="-")

        total_rows = len(self.current_view_rows)
        if self.view_mode == VIEW_FOLDERS:
            filt_txt = (
                f"{format_number_tr(total_rows)} klasör • {format_number_tr(summary['filtered_files'])} dosya "
                f"({MTPService.format_file_size(summary['filtered_bytes'])} • %{summary['filtered_pct']:.1f})"
            )
            unit_lbl = "klasör"
        elif self.view_mode == VIEW_EXTENSIONS:
            filt_txt = (
                f"{format_number_tr(total_rows)} uzantı • {format_number_tr(summary['filtered_files'])} dosya "
                f"({MTPService.format_file_size(summary['filtered_bytes'])} • %{summary['filtered_pct']:.1f})"
            )
            unit_lbl = "uzantı"
        else:
            filt_txt = (
                f"{format_number_tr(summary['filtered_files'])} dosya "
                f"({MTPService.format_file_size(summary['filtered_bytes'])} • %{summary['filtered_pct']:.1f})"
            )
            unit_lbl = "dosya"
        self.kpi_filtered_lbl.configure(text=filt_txt)
        self._update_selection_kpi()

        if total_rows > visible_count:
            self.footer_info_lbl.configure(
                text=f"İlk {format_number_tr(visible_count)} / {format_number_tr(total_rows)} {unit_lbl} gösteriliyor (performans limiti)."
            )
            self.show_all_btn.pack(side="left", padx=(10, 0))
        else:
            trunc_note = (
                "  ⚠️ Çok büyük klasör olduğu için ilk 200.000 dosya belleğe alındı."
                if self.stats.get("scanned_files_truncated")
                else ""
            )
            self.footer_info_lbl.configure(
                text=f"Toplam {format_number_tr(visible_count)} {unit_lbl} listelendi.{trunc_note}"
            )
            self.show_all_btn.pack_forget()

    def _get_selected_records(self) -> List[Dict[str, Any]]:
        """Tabloda seçili satırlara karşılık gelen aktif görünüm kayıtlarını döndürür."""
        return [
            self._row_record_map[rid]
            for rid in self.tree.selection()
            if rid in self._row_record_map
        ]

    def _update_selection_kpi(self):
        """Tablo seçimi değiştikçe 'Seçilen Öğeler' KPI kartını (mükerrer saymadan) canlı günceller."""
        sel_cnt, sel_bytes, sel_pct = summarize_selected_view_rows(
            self.view_mode, self._get_selected_records(), self._get_box_denom_bytes()
        )
        self.kpi_selected_lbl.configure(
            text=f"{format_number_tr(sel_cnt)} dosya ({MTPService.format_file_size(sel_bytes)} • %{sel_pct:.1f})"
        )
