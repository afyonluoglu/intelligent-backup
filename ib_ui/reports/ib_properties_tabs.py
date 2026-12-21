import os
from threading import Thread
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_core.ib_duplicate_finder import DuplicateFinder
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import confirm_open_executable
from ib_ui.reports.ib_properties_charts import PropertiesChartRenderer

PROPERTIES_TABLE_FONT_SIZE = 13
PROPERTIES_TABLE_HEADING_FONT_SIZE = 13


class PropertiesTabsMixin:
    """Klasör Özellikleri penceresinin 4 sekmeli arayüzünü oluşturan ve güncelleyen Mixin sınıfı."""

    def _build_properties_tabs(self):
        """4 sekmeli CTkTabview yapısını oluşturur ve sekmeleri yerleştirir."""
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        self.tab_summary = self.tabview.add("⭐ Genel Özet")
        self.tab_charts = self.tabview.add("⭐ Grafikler")
        self.tab_largest = self.tabview.add("⭐ En Büyükler & Alt Klasörler")
        self.tab_ext = self.tabview.add("⭐ Uzantılar & Sağlık")

        self._build_summary_tab(self.tab_summary)
        self._build_charts_tab(self.tab_charts)
        self._build_largest_tab(self.tab_largest)
        self._build_extensions_tab(self.tab_ext)

    def _build_summary_tab(self, parent):
        """1. Sekme: Temel istatistik kartı, yaş/boyut grupları ve sağlık sayaçları."""
        info_card = ctk.CTkFrame(parent)
        info_card.pack(fill="both", expand=True, padx=6, pady=6)
        info_card.grid_columnconfigure(1, weight=1)

        rows = [
            ("Konum:", "path_val"),
            ("Toplam Dosya Sayısı:", "files_val"),
            ("Alt Klasör Sayısı:", "folders_val"),
            ("Toplam Boyut:", "size_val"),
            ("Yedeklenebilir Dosya:", "backupable_val"),
            ("Yedekleme Dışı:", "excluded_dot_val"),
            ("İçerik Türleri:", "types_val"),
            ("Tarih Aralığı:", "dates_val"),
            ("Boyut Grupları:", "size_buckets_val"),
            ("Yaş Dağılımı:", "age_buckets_val"),
            ("Sağlık Kontrolleri:", "health_val"),
            ("Profil / Maske Simülasyonu:", "sim_val"),
            ("İlk Tarih / Boyut Durumu:", "extra_val"),
        ]
        self.value_labels = {}
        for idx, (lbl_text, key) in enumerate(rows):
            ctk.CTkLabel(
                info_card,
                text=lbl_text,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#b0bec5",
                anchor="w"
            ).grid(row=idx, column=0, sticky="nw", padx=(14, 12), pady=5)

            val_lbl = ctk.CTkLabel(
                info_card,
                text="Hesaplanıyor...",
                font=ctk.CTkFont(size=13),
                anchor="w",
                justify="left",
                wraplength=610
            )
            val_lbl.grid(row=idx, column=1, sticky="ew", padx=(0, 14), pady=5)
            self.value_labels[key] = val_lbl

        loc_str = " → ".join(self.parts_snapshot) if self.parts_snapshot else "-"
        self.value_labels["path_val"].configure(text=loc_str)

    def _build_charts_tab(self, parent):
        """2. Sekme: Halka, Yatay Bar, Dosya Yaşı grafikleri ve İnteraktif Treemap görünümünü oluşturur."""
        ctrl_bar = ctk.CTkFrame(parent, fg_color="transparent")
        ctrl_bar.pack(fill="x", padx=8, pady=(6, 4))

        self.chart_mode_seg = ctk.CTkSegmentedButton(
            ctrl_bar,
            values=["⭐ Özet Grafikler", "⭐ İnteraktif Treemap"],
            command=self._on_chart_mode_changed
        )
        self.chart_mode_seg.set("⭐ Özet Grafikler")
        self.chart_mode_seg.pack(side="left")

        self.charts_grid_frame = ctk.CTkFrame(parent, fg_color="transparent")
        self.charts_grid_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.charts_grid_frame.grid_columnconfigure(0, weight=1)
        self.charts_grid_frame.grid_columnconfigure(1, weight=1)
        self.charts_grid_frame.grid_rowconfigure(0, weight=1)
        self.charts_grid_frame.grid_rowconfigure(1, weight=1)

        self.type_donut_canvas = tk.Canvas(self.charts_grid_frame, bg="#23272e", highlightthickness=0)
        self.type_donut_canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=(0, 4))

        self.subfolders_bar_canvas = tk.Canvas(self.charts_grid_frame, bg="#23272e", highlightthickness=0)
        self.subfolders_bar_canvas.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=(0, 4))

        self.age_bar_canvas = tk.Canvas(self.charts_grid_frame, bg="#23272e", highlightthickness=0)
        self.age_bar_canvas.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(4, 0))

        self.treemap_frame = ctk.CTkFrame(parent, fg_color="transparent")
        self.treemap_canvas = tk.Canvas(self.treemap_frame, bg="#23272e", highlightthickness=0)
        self.treemap_canvas.pack(fill="both", expand=True, padx=2, pady=(2, 4))

        self.treemap_info_label = ctk.CTkLabel(
            self.treemap_frame,
            text="Fareyi kutuların üzerine getirin; kapsamındaki dosyaları görmek için bir kutuya tıklayın.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9",
            anchor="w"
        )
        self.treemap_info_label.pack(fill="x", padx=6, pady=(0, 4))

        self._chart_redraw_after_id = None
        for cvs in (self.type_donut_canvas, self.subfolders_bar_canvas, self.age_bar_canvas, self.treemap_canvas):
            cvs.bind("<Configure>", lambda _e: self._schedule_chart_redraw())

    def _on_chart_mode_changed(self, value):
        """Grafik alt görünümünü (Özet Grafikler / Treemap) değiştirir ve yeniden çizer."""
        if value == "⭐ İnteraktif Treemap":
            self.charts_grid_frame.pack_forget()
            self.treemap_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        else:
            self.treemap_frame.pack_forget()
            self.charts_grid_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self._schedule_chart_redraw()

    def _schedule_chart_redraw(self):
        """Pencere yeniden boyutlandırmasında grafik çizimini kısa gecikmeyle tek seferde tetikler."""
        if getattr(self, "_chart_redraw_after_id", None):
            try:
                self.after_cancel(self._chart_redraw_after_id)
            except Exception:
                pass
        self._chart_redraw_after_id = self.after(60, self._redraw_active_charts)

    def _redraw_active_charts(self):
        """Son tarama verisi mevcutsa aktif grafik sekmesini yeniden çizer."""
        self._chart_redraw_after_id = None
        stats = getattr(self, "final_stats", None)
        if stats:
            self._render_properties_charts(stats)

    def _render_properties_charts(self, stats):
        """Tarama istatistiklerini 2. sekmedeki tüm Canvas grafiklerine çizer."""
        if not hasattr(self, "type_donut_canvas") or not self.winfo_exists():
            return
        if self.chart_mode_seg.get() == "⭐ İnteraktif Treemap":
            PropertiesChartRenderer.draw_treemap(
                self.treemap_canvas, stats,
                hover_cb=lambda msg: self.treemap_info_label.configure(text=msg),
                click_cb=self._on_treemap_box_clicked
            )
        else:
            PropertiesChartRenderer.draw_type_donut(
                self.type_donut_canvas, stats.get("type_bytes", {}), stats.get("bytes", 0)
            )
            PropertiesChartRenderer.draw_subfolders_bar(
                self.subfolders_bar_canvas, stats.get("subfolders_map", {}), stats.get("bytes", 0)
            )
            PropertiesChartRenderer.draw_age_bar(
                self.age_bar_canvas, stats.get("age_buckets", {})
            )

    def _on_treemap_box_clicked(self, node_info):
        """İnteraktif TreeMap kutusuna tıklandığında o kutunun dosyalarını gösteren detay penceresini açar."""
        stats = getattr(self, "final_stats", None)
        if not stats or not node_info:
            return
        from ib_ui.reports.ib_treemap_detail_dialog import TreeMapDetailDialog
        TreeMapDetailDialog(self, node_info, stats)

    def _create_prop_treeview(self, parent, cols_spec, height=7):
        """Klasör özellikleri sekmeleri için koyu temalı kaydırılabilir Treeview üretir."""
        wrap = tk.Frame(parent, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "PropTable.Treeview",
            font=("Segoe UI", PROPERTIES_TABLE_FONT_SIZE),
            rowheight=max(28, PROPERTIES_TABLE_FONT_SIZE + 16)
        )
        apply_treeview_heading_style(
            style, "PropTable.Treeview.Heading",
            font=("Segoe UI", PROPERTIES_TABLE_HEADING_FONT_SIZE, "bold")
        )

        col_ids = [c[0] for c in cols_spec]
        tree = ttk.Treeview(
            wrap, columns=col_ids, show="headings", height=height,
            style="PropTable.Treeview", yscrollcommand=scroll_y.set, selectmode="browse"
        )
        tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=tree.yview)
        for cid, title, width, anchor in cols_spec:
            tree.heading(cid, text=title)
            tree.column(cid, width=width, anchor=anchor)
        return tree

    def _build_largest_tab(self, parent):
        """3. Sekme: Doğrudan alt klasörler ve Top 50 En Büyük Dosya tablolarını oluşturur."""
        sub_card = ctk.CTkFrame(parent)
        sub_card.pack(fill="both", expand=True, padx=6, pady=(6, 4))
        ctk.CTkLabel(
            sub_card, text="📁 En Çok Yer Kaplayan Alt Klasörler",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 2))
        self.subfolders_tree = self._create_prop_treeview(
            sub_card,
            [("name", "Alt Klasör", 360, "w"), ("files", "Dosya Sayısı", 120, "e"),
             ("size", "Toplam Boyut", 140, "e"), ("pct", "Pay %", 90, "e")],
            height=5
        )

        top_card = ctk.CTkFrame(parent)
        top_card.pack(fill="both", expand=True, padx=6, pady=(4, 6))
        ctk.CTkLabel(
            top_card, text="🏆 En Büyük 50 Dosya (Yerel dosyayı açmak için çift tıklayın)",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 2))
        self.top_files_tree = self._create_prop_treeview(
            top_card,
            [("name", "Dosya Adı", 240, "w"), ("path", "Göreli Yol", 330, "w"),
             ("size", "Boyut", 120, "e"), ("date", "Tarih", 140, "center")],
            height=7
        )
        self._top_file_paths = {}
        self.top_files_tree.bind("<Double-1>", self._on_top_file_double_click)

    def _build_extensions_tab(self, parent):
        """4. Sekme: Uzantı kırılımı, Sağlık detayları ve Çift Dosya tarama alt görünümlerini oluşturur."""
        top_bar = ctk.CTkFrame(parent, fg_color="transparent")
        top_bar.pack(fill="x", padx=8, pady=(6, 4))

        self.ext_sub_seg = ctk.CTkSegmentedButton(
            top_bar,
            values=["🧩 Uzantılar", "🩺 Sağlık Detayları", "👯 Çift Dosyalar"],
            command=self._on_ext_sub_changed
        )
        self.ext_sub_seg.set("🧩 Uzantılar")
        self.ext_sub_seg.pack(side="left")

        # 1) Uzantılar
        self.ext_panel = ctk.CTkFrame(parent)
        self.ext_panel.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.extensions_tree = self._create_prop_treeview(
            self.ext_panel,
            [("ext", "Uzantı", 150, "w"), ("count", "Dosya Adedi", 130, "e"),
             ("size", "Toplam Boyut", 160, "e"), ("avg", "Ortalama Boyut", 140, "e"),
             ("pct", "Pay %", 100, "e")],
            height=13
        )

        # 2) Sağlık Detayları
        self.health_panel = ctk.CTkFrame(parent)
        h_bar = ctk.CTkFrame(self.health_panel, fg_color="transparent")
        h_bar.pack(fill="x", padx=8, pady=(6, 2))
        ctk.CTkLabel(h_bar, text="Filtre:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=(0, 6))
        self.health_filter_var = ctk.StringVar(value="Tümü")
        ctk.CTkComboBox(
            h_bar, variable=self.health_filter_var,
            values=["Tümü", "0 B Dosyalar", "Boş Klasörler", ">260 Krk Yollar"],
            state="readonly", width=170, command=lambda _v: self._refresh_health_table()
        ).pack(side="left")

        self.health_tree = self._create_prop_treeview(
            self.health_panel,
            [("kind", "Sorun Türü", 150, "w"), ("path", "Göreli Yol / Öğe", 470, "w"), ("detail", "Detay", 130, "center")],
            height=12
        )

        # 3) Çift Dosyalar
        self.dup_panel = ctk.CTkFrame(parent)
        d_bar = ctk.CTkFrame(self.dup_panel, fg_color="transparent")
        d_bar.pack(fill="x", padx=8, pady=(6, 2))
        self.dup_scan_btn = ctk.CTkButton(
            d_bar, text="🔍 Çift Dosyaları Tara", width=180, fg_color="#1f538d",
            command=self._start_duplicate_scan
        )
        self.dup_scan_btn.pack(side="left", padx=(0, 10))
        self.dup_status_label = ctk.CTkLabel(
            d_bar, text="Aynı boyuttaki dosyalar SHA-256 ile karşılaştırılır (yerel/USB klasör ve dosyalar).",
            font=ctk.CTkFont(size=12), text_color="#b0bec5"
        )
        self.dup_status_label.pack(side="left", fill="x", expand=True)

        self.dup_tree = self._create_prop_treeview(
            self.dup_panel,
            [("grp", "Grup", 90, "center"), ("name", "Dosya Adı", 200, "w"),
             ("size", "Boyut", 110, "e"), ("copies", "Kopya", 80, "center"),
             ("path", "Tam Dosya Yolu", 340, "w")],
            height=12
        )

    def _on_ext_sub_changed(self, value):
        """4. sekmedeki alt görünümü (Uzantılar / Sağlık / Çift Dosyalar) değiştirir."""
        for pnl in (self.ext_panel, self.health_panel, self.dup_panel):
            pnl.pack_forget()
        if value == "🩺 Sağlık Detayları":
            self.health_panel.pack(fill="both", expand=True, padx=6, pady=(0, 6))
            self._refresh_health_table()
        elif value == "👯 Çift Dosyalar":
            self.dup_panel.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        else:
            self.ext_panel.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def _refresh_health_table(self):
        """Sağlık detayları tablosunu seçili filtreye göre doldurur."""
        if not hasattr(self, "health_tree"):
            return
        for rid in self.health_tree.get_children():
            self.health_tree.delete(rid)
        stats = getattr(self, "final_stats", None)
        if not stats:
            return

        flt = self.health_filter_var.get()
        if flt in ("Tümü", "0 B Dosyalar"):
            for fname, rel_p in stats.get("zero_byte_files", []):
                self.health_tree.insert("", "end", values=("0 B Dosya", rel_p or fname, "0 bayt"))
        if flt in ("Tümü", "Boş Klasörler"):
            for rel_d in stats.get("empty_folders", []):
                self.health_tree.insert("", "end", values=("Boş Klasör", rel_d, "0 öğe"))
        if flt in ("Tümü", ">260 Krk Yollar"):
            for plen, rel_p in stats.get("long_path_files", []):
                self.health_tree.insert("", "end", values=(">260 Krk Yol", rel_p, f"{plen:,} krk".replace(",", ".")))

    def _start_duplicate_scan(self):
        """Seçili yerel klasör ve dosyalarda çift dosya taramasını arka planda başlatır."""
        roots = list(getattr(self, "local_scan_roots", []) or [])
        if not roots:
            self.dup_status_label.configure(
                text="⚠️ Çift dosya taraması yalnızca yerel/USB klasör ve dosyalar için desteklenir.",
                text_color="#ffab91"
            )
            return
        if len(roots) == 1 and os.path.isfile(roots[0]):
            self.dup_status_label.configure(
                text="ℹ️ Çift dosya karşılaştırması için en az 2 dosya veya bir klasör seçilmelidir.",
                text_color="#ffab91"
            )
            return
        self.dup_scan_btn.configure(state="disabled", text="⏳ Taranıyor...")
        self.dup_status_label.configure(text="⏳ Çift dosyalar taranıyor...", text_color="#90caf9")
        for rid in self.dup_tree.get_children():
            self.dup_tree.delete(rid)

        def _worker():
            groups, wasted = DuplicateFinder.find_duplicates(
                roots,
                cancel_check=lambda: self.cancel_requested,
                progress_cb=lambda msg: self.after(0, lambda m=msg: self.dup_status_label.configure(text=m) if self.winfo_exists() else None)
            )
            if not self.cancel_requested and self.winfo_exists():
                self.after(0, lambda: self._populate_duplicate_results(groups, wasted))

        Thread(target=_worker, daemon=True).start()

    @staticmethod
    def _fmt_size_tr(size_bytes):
        """Bayt boyutunu binlik (.) ve 2 basamak ondalık (,) ayracıyla biçimlendirir (Örn: 1.545,90 MB)."""
        from ib_core.ib_format_utils import format_file_size
        return format_file_size(size_bytes, turkish_locale=True)

    @staticmethod
    def _fmt_pct_tr(pct):
        """Yüzde değerini 2 basamak kuruş ayracıyla biçimlendirir (Örn: %12,34)."""
        return f"%{pct:.2f}".replace(".", ",")

    def _populate_duplicate_results(self, groups, wasted_bytes):
        """Bulunan çift dosya gruplarını tabloya ve durum etiketine yazar."""
        if not self.winfo_exists():
            return
        self.dup_scan_btn.configure(state="normal", text="🔍 Çift Dosyaları Tara")
        self.duplicate_groups = groups
        self.duplicate_wasted_bytes = wasted_bytes
        for g_idx, (hash_short, fsize, paths) in enumerate(groups, start=1):
            sz_str = self._fmt_size_tr(fsize)
            copies_fmt = f"{len(paths):,}".replace(",", ".")
            for p in paths:
                self.dup_tree.insert(
                    "", "end",
                    values=(f"#{g_idx} ({hash_short})", os.path.basename(p), sz_str, copies_fmt, p)
                )
        grp_fmt = f"{len(groups):,}".replace(",", ".")
        self.dup_status_label.configure(
            text=f"✅ {grp_fmt} çift grup bulundu — Gereksiz alan: {self._fmt_size_tr(wasted_bytes)}",
            text_color="#a5d6a7" if groups else "#b0bec5"
        )

    def _on_top_file_double_click(self, _event=None):
        """En büyük dosyalar tablosunda yerel bir dosyaya çift tıklandığında varsayılan uygulamayla açar."""
        sel = self.top_files_tree.selection()
        if not sel:
            return
        full_path = self._top_file_paths.get(sel[0], "")
        if full_path and os.path.isfile(full_path):
            if not confirm_open_executable(full_path, parent=self):
                return
            try:
                os.startfile(full_path)
            except Exception:
                pass

    def _populate_detail_tables(self, stats):
        """Tarama tamamlandığında Alt Klasörler, Top 50 Dosya ve Uzantılar tablolarını doldurur."""
        total_bytes = max(1, stats.get("bytes", 0))

        for tree in (self.subfolders_tree, self.top_files_tree, self.extensions_tree):
            for rid in tree.get_children():
                tree.delete(rid)
        self._top_file_paths.clear()

        sub_items = sorted(
            stats.get("subfolders_map", {}).items(),
            key=lambda kv: kv[1]["bytes"],
            reverse=True
        )
        for name, info in sub_items:
            pct = (info["bytes"] / total_bytes) * 100.0 if stats.get("bytes", 0) > 0 else 0.0
            cnt_fmt = f"{info['files']:,}".replace(",", ".")
            self.subfolders_tree.insert(
                "", "end",
                values=(name, cnt_fmt, self._fmt_size_tr(info["bytes"]), self._fmt_pct_tr(pct))
            )

        top_sorted = sorted(stats.get("top_files", []), key=lambda x: x[0], reverse=True)
        for fsize, _tie, fname, rel_p, full_p, d_str in top_sorted:
            rid = self.top_files_tree.insert(
                "", "end",
                values=(fname, rel_p, self._fmt_size_tr(fsize), d_str)
            )
            if full_p:
                self._top_file_paths[rid] = full_p

        ext_sorted = sorted(
            stats.get("ext_stats", {}).items(),
            key=lambda kv: kv[1]["bytes"],
            reverse=True
        )
        for ext_k, info in ext_sorted:
            cnt = info["count"]
            b_tot = info["bytes"]
            avg_b = int(b_tot / cnt) if cnt > 0 else 0
            pct = (b_tot / total_bytes) * 100.0 if stats.get("bytes", 0) > 0 else 0.0
            cnt_fmt = f"{cnt:,}".replace(",", ".")
            self.extensions_tree.insert(
                "", "end",
                values=(
                    ext_k, cnt_fmt, self._fmt_size_tr(b_tot),
                    self._fmt_size_tr(avg_b), self._fmt_pct_tr(pct)
                )
            )
