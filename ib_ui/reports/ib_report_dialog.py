import tkinter as tk
import customtkinter as ctk
from ib_core.ib_mtp_service import MTPService
from ib_db.ib_report_queries import ReportQueryService
from ib_ui.reports.ib_report_charts import ReportChartRenderer
from ib_ui.reports.ib_report_tables import ReportTablesMixin
from ib_ui.explorer.ib_window_utils import Debouncer, sync_window_to_parent


class ReportsDialog(ctk.CTkToplevel, ReportTablesMixin):
    """Veritabanındaki yedekleme geçmişinden grafiksel ve tablosal analiz raporları sunan pencere."""

    def __init__(self, parent, db):
        """Rapor penceresini başlatır ve verileri yükler."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = db
        self.query_service = ReportQueryService(db)

        self.title("📊 Intelligent Backup — Kapsamlı Raporlar ve İstatistikler")
        sync_window_to_parent(self, parent, fallback_geometry="1320x840+80+30")
        self.minsize(1160, 720)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.focus_set)

        self.filter_device_var = ctk.StringVar(value="Tümü (MTP + Disk + USB)")
        self.time_group_var = ctk.StringVar(value="Günlük (Son 14 Gün)")

        self.build_ui()
        self.after(80, self.refresh_all_reports)

    def get_active_device_filter_code(self):
        """Filtre açılır listesindeki seçimi veritabanı sorgu koduna ('ALL', 'MTP', 'USB', 'DISK', 'HYBRID') çevirir."""
        val = self.filter_device_var.get()
        if "MTP" in val and "Tümü" not in val:
            return "MTP"
        if "(USB)" in val:
            return "USB"
        if "(DISK)" in val:
            return "DISK"
        if "HYBRID" in val:
            return "HYBRID"
        return "ALL"

    def build_ui(self):
        """Üst filtre/KPI barını ve 6 rapor sekmesini oluşturur."""
        # 1. Üst Filtre ve Kontrol Barı
        top_bar = ctk.CTkFrame(self)
        top_bar.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            top_bar,
            text="📊 Yedekleme Analitik ve Raporlama Merkezi",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(side="left", padx=(12, 18), pady=8)

        ctk.CTkLabel(
            top_bar, text="🔍 Kaynak Türü Filtresi:", font=ctk.CTkFont(size=12, weight="bold")
        ).pack(side="left", padx=(8, 6))

        self.device_filter_combo = ctk.CTkComboBox(
            top_bar,
            variable=self.filter_device_var,
            values=[
                "Tümü (MTP + Disk + USB)",
                "📱 Sadece Telefon (MTP)",
                "🔌 Sadece USB Disk (USB)",
                "💻 Sadece Yerel Disk (DISK)",
                "🔄 Karma Oturumlar (HYBRID)"
            ],
            width=225,
            command=lambda _: self.refresh_all_reports()
        )
        self.device_filter_combo.pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(
            top_bar, text="📅 Zaman Periyodu:", font=ctk.CTkFont(size=12, weight="bold")
        ).pack(side="left", padx=(14, 6))

        self.time_group_combo = ctk.CTkComboBox(
            top_bar,
            variable=self.time_group_var,
            values=["Günlük (Son 14 Gün)", "Aylık (Son 12 Ay)"],
            width=175,
            command=lambda _: self.refresh_all_reports()
        )
        self.time_group_combo.pack(side="left", padx=4, pady=8)

        refresh_btn = ctk.CTkButton(
            top_bar,
            text="🔄 Raporları Yenile",
            width=145,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self.refresh_all_reports
        )
        refresh_btn.pack(side="right", padx=12, pady=8)

        # 2. KPI Özet Kartları Barı
        kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        kpi_frame.pack(fill="x", padx=14, pady=4)

        self.kpi_copied_lbl = self._create_kpi_card(
            kpi_frame, "📦 Toplam Yedeklenen Veri", "0 B (0 Dosya)", "#17385c", "#90caf9"
        )
        self.kpi_saved_lbl = self._create_kpi_card(
            kpi_frame, "🛡️ Akıllı Yedekleme Tasarrufu (Atlanan)", "0 B (0 Dosya)", "#1b3a24", "#a5d6a7"
        )
        self.kpi_delta_lbl = self._create_kpi_card(
            kpi_frame, "📈 Net Disk Büyümesi (Delta Boyut)", "0 B", "#3e2723", "#ffcc80"
        )
        self.kpi_speed_lbl = self._create_kpi_card(
            kpi_frame, "⚡ Ortalama Net Aktarım Hızı", "0.00 MB/sn", "#311b92", "#b39ddb"
        )
        self.kpi_sessions_lbl = self._create_kpi_card(
            kpi_frame, "🗂️ Toplam Yedekleme Oturumu", "0 Oturum", "#263238", "#b0bec5"
        )

        # 3. Sekmeli Rapor Alanı (tembel/lazy sekme yükleme destekli)
        self._loaded_tabs = set()
        self._chart_cache = {}
        self._resize_debouncer = Debouncer(self)
        self.tabview = ctk.CTkTabview(self, command=self._on_report_tab_changed)
        self.tabview.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        self.tab_time = self.tabview.add("📈 1. Genel & Zaman Grafikleri")
        self.tab_cat = self.tabview.add("🗂️ 2. Kategori, Klasör & Yıl Grafikleri")
        self.tab_speed = self.tabview.add("⚡ 3. Cihaz, Profil & Hız Grafikleri")
        self.tab_sessions = self.tabview.add("📋 4. Oturum Geçmişi")
        self.tab_matrix = self.tabview.add("🔄 5. Veri Akışı, Hedef Disk & Profil Sağlığı")
        self.tab_largest = self.tabview.add("🏆 6. En Büyük Dosyalar (Top 100)")

        self._build_tab_time_charts()
        self._build_tab_category_charts()
        self._build_tab_speed_charts()
        self._build_tab_sessions_table()
        self._build_tab_matrix_and_health()
        self._build_tab_largest_files()

    def _create_kpi_card(self, parent, title, default_val, bg_color, title_color):
        """Üst barda tek bir KPI özet kartı oluşturur ve değer etiketini döndürür."""
        card = ctk.CTkFrame(parent, fg_color=bg_color, corner_radius=10)
        card.pack(side="left", fill="x", expand=True, padx=4)

        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color=title_color
        ).pack(padx=10, pady=(6, 1))

        val_lbl = ctk.CTkLabel(
            card, text=default_val, font=ctk.CTkFont(size=16, weight="bold"), text_color="#ffffff"
        )
        val_lbl.pack(padx=10, pady=(0, 8))
        return val_lbl

    def _create_canvas_card(self, parent, row, col, columnspan=1):
        """Grid yerleşimi içinde koyu temalı bir Tkinter Canvas grafik kartı oluşturur."""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=row, column=col, columnspan=columnspan, sticky="nsew", padx=6, pady=6)
        canvas = tk.Canvas(frame, bg="#222222", highlightthickness=0)
        canvas.pack(fill="both", expand=True, padx=6, pady=6)
        return canvas

    def _build_tab_time_charts(self):
        """Sekme 1: Zamana göre hacim, işlem başarı oranı ve akıllı yedekleme tasarrufu grafiklerini oluşturur."""
        self.tab_time.grid_columnconfigure(0, weight=3)
        self.tab_time.grid_columnconfigure(1, weight=2)
        self.tab_time.grid_rowconfigure(0, weight=3)
        self.tab_time.grid_rowconfigure(1, weight=2)

        self.canvas_volume_time = self._create_canvas_card(self.tab_time, 0, 0)
        self.canvas_status_donut = self._create_canvas_card(self.tab_time, 0, 1)
        self.canvas_stacked_savings = self._create_canvas_card(self.tab_time, 1, 0, columnspan=2)

        self.tab_time.bind(
            "<Configure>",
            lambda _e: self._resize_debouncer.schedule("tab_time", 120, self._redraw_tab_time_charts, True),
        )

    def _build_tab_category_charts(self):
        """Sekme 2: Dosya kategorisi, uzantı, en aktif kaynak klasörler ve medya yılı grafiklerini oluşturur."""
        self.tab_cat.grid_columnconfigure(0, weight=1)
        self.tab_cat.grid_columnconfigure(1, weight=1)
        self.tab_cat.grid_rowconfigure(0, weight=1)
        self.tab_cat.grid_rowconfigure(1, weight=1)

        self.canvas_cat_donut = self._create_canvas_card(self.tab_cat, 0, 0)
        self.canvas_ext_bars = self._create_canvas_card(self.tab_cat, 0, 1)
        self.canvas_top_folders = self._create_canvas_card(self.tab_cat, 1, 0)
        self.canvas_media_years = self._create_canvas_card(self.tab_cat, 1, 1)

        self.tab_cat.bind(
            "<Configure>",
            lambda _e: self._resize_debouncer.schedule("tab_cat", 120, self._redraw_tab_category_charts, True),
        )

    def _build_tab_speed_charts(self):
        """Sekme 3: MTP vs Disk hız karşılaştırması, oturum hız trendi, cihaz ve profil payı grafiklerini oluşturur."""
        self.tab_speed.grid_columnconfigure(0, weight=1)
        self.tab_speed.grid_columnconfigure(1, weight=1)
        self.tab_speed.grid_rowconfigure(0, weight=1)
        self.tab_speed.grid_rowconfigure(1, weight=1)

        self.canvas_env_compare = self._create_canvas_card(self.tab_speed, 0, 0)
        self.canvas_speed_trend = self._create_canvas_card(self.tab_speed, 0, 1)
        self.canvas_device_share = self._create_canvas_card(self.tab_speed, 1, 0)
        self.canvas_profile_share = self._create_canvas_card(self.tab_speed, 1, 1)

        self.tab_speed.bind(
            "<Configure>",
            lambda _e: self._resize_debouncer.schedule("tab_speed", 120, self._redraw_tab_speed_charts, True),
        )

    def refresh_all_reports(self):
        """Tüm KPI kartlarını, grafikleri ve tabloları güncel veritabanı verileriyle yeniler."""
        dev_code = self.get_active_device_filter_code()

        # 1. KPI Kartları
        kpi = self.query_service.get_kpi_overview(dev_code)
        self.kpi_copied_lbl.configure(
            text=f"{MTPService.format_file_size(kpi['total_copied_bytes'])} ({kpi['total_copied_files']:,} Dosya)"
        )
        self.kpi_saved_lbl.configure(
            text=f"{MTPService.format_file_size(kpi['total_skipped_bytes'])} ({kpi['total_skipped_files']:,} Dosya)"
        )
        self.kpi_delta_lbl.configure(
            text=MTPService.format_file_size(kpi["net_disk_growth_bytes"])
        )
        self.kpi_speed_lbl.configure(text=f"{kpi['avg_speed_mbps']:.2f} MB/sn")
        self.kpi_sessions_lbl.configure(text=f"{kpi['total_sessions']:,} Oturum")

        # 2. Yalnızca aktif sekmeyi tembel (lazy) olarak yükle; diğer sekmeler açıldığında yüklenecek
        self._loaded_tabs = set()
        self._chart_cache = {}
        self._ensure_tab_loaded(self.tabview.get())

    def _on_report_tab_changed(self):
        """Kullanıcı başka bir rapor sekmesine geçtiğinde sekme verisini tembel (lazy) olarak yükler."""
        self._ensure_tab_loaded(self.tabview.get())

    def _ensure_tab_loaded(self, tab_name):
        """Belirtilen rapor sekmesi henüz yüklenmediyse ilgili grafik veya tabloyu doldurur."""
        if not tab_name or tab_name in getattr(self, "_loaded_tabs", set()):
            return
        dev_code = self.get_active_device_filter_code()
        self._loaded_tabs.add(tab_name)
        if "1." in tab_name:
            self._redraw_tab_time_charts()
        elif "2." in tab_name:
            self._redraw_tab_category_charts()
        elif "3." in tab_name:
            self._redraw_tab_speed_charts()
        elif "4." in tab_name:
            self._populate_sessions_table(dev_code)
        elif "5." in tab_name:
            self._populate_matrix_and_health_tables()
        elif "6." in tab_name:
            self._populate_largest_files_table(dev_code)

    def _redraw_tab_time_charts(self, use_cache=False):
        """Sekme 1'deki zaman ve oturum sonuç grafiklerini (boyutlandırmada önbellekten) yeniden çizer."""
        dev_code = self.get_active_device_filter_code()
        grp = "DAY" if "Günlük" in self.time_group_var.get() else "MONTH"
        limit = 14 if grp == "DAY" else 12
        cache_key = ("time", dev_code, grp)
        cached = self._chart_cache.get(cache_key) if use_cache else None
        if cached is not None:
            vol_data, status_counts, outcome = cached
        else:
            vol_data = self.query_service.get_volume_over_time(group_by=grp, limit=limit, device_type_filter=dev_code)
            status_counts = self.query_service.get_session_status_counts(dev_code)
            outcome = self.query_service.get_session_outcome_breakdown(dev_code)
            self._chart_cache[cache_key] = (vol_data, status_counts, outcome)
        chart_items = [
            {
                "label": r["period"],
                "value": r["copied_bytes"],
                "sub": f"{r['copied_files']} ds"
            }
            for r in vol_data
        ]
        ReportChartRenderer.draw_vertical_bar_chart(
            self.canvas_volume_time,
            chart_items,
            title="📅 Zamana Göre Yedekleme Hacmi (Boyut ve Dosya Sayısı)",
            value_key="value",
            label_key="label",
            sub_key="sub",
            value_formatter=MTPService.format_file_size,
            bar_color="#42a5f5"
        )

        status_slices = [
            {"label": "Tamamlandı", "value": status_counts.get("COMPLETED", 0), "color": "#4caf50"},
            {"label": "İptal Edildi", "value": status_counts.get("CANCELLED", 0), "color": "#ffb300"},
            {"label": "Hatalı/Kesildi", "value": status_counts.get("FAILED", 0) + status_counts.get("RUNNING", 0), "color": "#e53935"}
        ]
        tot_sess = sum(s["value"] for s in status_slices)
        ReportChartRenderer.draw_donut_chart(
            self.canvas_status_donut,
            status_slices,
            title="🎯 Oturum Başarı / İptal Oranı",
            center_title=f"{tot_sess}\nOturum",
            value_formatter=lambda v: f"{int(v)} Oturum"
        )

        ReportChartRenderer.draw_stacked_savings_chart(
            self.canvas_stacked_savings,
            outcome,
            title="🛡️ Oturum Sonuç Dağılımı ve Akıllı Yedekleme Sayesinde Kazanılan Veri"
        )

    def _redraw_tab_category_charts(self, use_cache=False):
        """Sekme 2'deki kategori, uzantı, kaynak klasör ve medya yılı grafiklerini (boyutlandırmada önbellekten) çizer."""
        dev_code = self.get_active_device_filter_code()
        cache_key = ("cat", dev_code)
        cached = self._chart_cache.get(cache_key) if use_cache else None
        if cached is not None:
            cat_ext, top_folders, years_data = cached
        else:
            cat_ext = self.query_service.get_file_category_and_ext_stats(dev_code)
            top_folders = self.query_service.get_top_source_folders(limit=10, device_type_filter=dev_code)
            years_data = self.query_service.get_media_year_timeline(dev_code)
            self._chart_cache[cache_key] = (cat_ext, top_folders, years_data)

        cat_colors = {
            "Video": "#ab47bc",
            "Resim": "#42a5f5",
            "Ses": "#ffa726",
            "Belge": "#66bb6a",
            "Arşiv": "#ec407a",
            "Dosya": "#78909c"
        }
        cat_slices = [
            {
                "label": c["category"],
                "value": c["bytes"],
                "extra": f"{c['count']:,} ds",
                "color": cat_colors.get(c["category"], "#26c6da")
            }
            for c in cat_ext["categories"]
        ]
        ReportChartRenderer.draw_donut_chart(
            self.canvas_cat_donut,
            cat_slices,
            title="🗂️ Dosya Türü / Kategori Dağılımı (Boyut & Adet)",
            value_formatter=MTPService.format_file_size
        )

        ext_items = [
            {"label": e["ext"], "bytes": e["bytes"], "count": e["count"]}
            for e in cat_ext["extensions"]
        ]
        ReportChartRenderer.draw_horizontal_bar_chart(
            self.canvas_ext_bars,
            ext_items,
            title="🧩 En Çok Yer Kaplayan Dosya Uzantıları (Top 10)",
            value_key="bytes",
            label_key="label",
            count_key="count"
        )

        folder_items = [
            {
                "label": f["source_folder"],
                "bytes": f["total_bytes"],
                "count": f["file_count"],
                "color": (
                    "#ffa726" if f.get("source_type") == "USB"
                    else ("#26a69a" if f.get("source_type") == "DISK" else "#42a5f5")
                )
            }
            for f in top_folders
        ]
        ReportChartRenderer.draw_horizontal_bar_chart(
            self.canvas_top_folders,
            folder_items,
            title="📂 En Çok Veri Üreten Kaynak Klasörler (Top 10)",
            value_key="bytes",
            label_key="label",
            count_key="count"
        )

        year_items = [
            {
                "label": y["year"],
                "value": y["bytes"],
                "sub": f"{y['count']} ds",
                "color": "#7e57c2"
            }
            for y in years_data
        ]
        ReportChartRenderer.draw_vertical_bar_chart(
            self.canvas_media_years,
            year_items,
            title="🕰️ Dosyaların Orijinal Oluşturulma / Çekim Yılı Zaman Tüneli",
            value_key="value",
            label_key="label",
            sub_key="sub",
            value_formatter=MTPService.format_file_size,
            bar_color="#7e57c2"
        )

    def _redraw_tab_speed_charts(self, use_cache=False):
        """Sekme 3'teki MTP vs USB vs Disk hız karşılaştırması, oturum hız trendi, cihaz ve profil payı grafiklerini çizer."""
        cache_key = ("speed",)
        cached = self._chart_cache.get(cache_key) if use_cache else None
        if cached is not None:
            speed_info, shares = cached
        else:
            speed_info = self.query_service.get_speed_and_environment_comparison()
            shares = self.query_service.get_device_and_profile_shares()
            self._chart_cache[cache_key] = (speed_info, shares)

        ReportChartRenderer.draw_environment_comparison_chart(
            self.canvas_env_compare,
            speed_info["environments"],
            title="⚡ Ortam Bazlı Performans: Mobil (MTP) vs. USB Disk (USB) vs. Yerel Disk (DISK)"
        )

        trend_items = [
            {
                "label": t["label"],
                "value": t["speed_mbps"],
                "sub": t["device_type"],
                "color": (
                    "#fb8c00" if t["device_type"] == "USB"
                    else ("#43a047" if t["device_type"] == "DISK" else "#1e88e5")
                )
            }
            for t in speed_info["session_trends"]
        ]
        ReportChartRenderer.draw_vertical_bar_chart(
            self.canvas_speed_trend,
            trend_items,
            title="🚀 Oturum Bazlı Net Aktarım Hızı Trendi (MB/sn)",
            value_key="value",
            label_key="label",
            sub_key="sub",
            value_formatter=lambda v: f"{v:.1f} MB/s"
        )

        dev_items = [
            {"label": f"[{d['device_type']}] {d['label']}", "bytes": d["bytes"], "count": d["files"]}
            for d in shares["devices"]
        ]
        ReportChartRenderer.draw_horizontal_bar_chart(
            self.canvas_device_share,
            dev_items,
            title="📱 Kaynak Cihaz / Sürücü Bazlı Yedekleme Payı",
            value_key="bytes",
            label_key="label",
            count_key="count"
        )

        prof_items = [
            {"label": p["label"], "bytes": p["bytes"], "count": p["files"]}
            for p in shares["profiles"]
        ]
        ReportChartRenderer.draw_horizontal_bar_chart(
            self.canvas_profile_share,
            prof_items,
            title="🗂️ Profil ve Manuel Mod Yedekleme Payı",
            value_key="bytes",
            label_key="label",
            count_key="count"
        )
