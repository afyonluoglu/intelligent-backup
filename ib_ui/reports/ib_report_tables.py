import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_core.ib_mtp_service import MTPService
from ib_ui.dialogs.ib_row_detail_dialog import bind_treeview_row_details

REPORT_TABLE_FONT_SIZE = 13
REPORT_TABLE_HEADING_FONT_SIZE = 13


class ReportTablesMixin:
    """Rapor penceresinin tablosal rapor sekmelerini oluşturan ve verilerle dolduran Mixin sınıfı."""

    def _create_styled_treeview(self, parent, columns_spec, height=8):
        """Verilen sütun tanımlarına göre kaydırma çubuklu bir Treeview tablosu oluşturur."""
        wrap = tk.Frame(parent, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=8, pady=(2, 8))

        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("ReportTable.Treeview", font=("Segoe UI", REPORT_TABLE_FONT_SIZE))
        apply_treeview_heading_style(
            style, "ReportTable.Treeview.Heading", font=("Segoe UI", REPORT_TABLE_HEADING_FONT_SIZE, "bold")
        )

        col_ids = [c[0] for c in columns_spec]
        tree = ttk.Treeview(
            wrap,
            columns=col_ids,
            show="headings",
            height=height,
            style="ReportTable.Treeview",
            yscrollcommand=scroll_y.set,
            selectmode="browse"
        )
        tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=tree.yview)

        for cid, title, width, anchor in columns_spec:
            tree.heading(cid, text=title)
            tree.column(cid, width=width, anchor=anchor)

        return tree

    def _build_tab_sessions_table(self):
        """Sekme 4: Yedekleme oturumları geçmişini ve seçilen oturumun dosya detaylarını (Master-Detail) oluşturur."""
        top_box = ctk.CTkFrame(self.tab_sessions)
        top_box.pack(fill="both", expand=True, padx=6, pady=(6, 4))

        ctk.CTkLabel(
            top_box,
            text="📋 Yedekleme Oturumları Geçmişi (Detaylı dosya listesini görmek için bir oturuma tıklayın)",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 2))

        sess_cols = [
            ("id", "ID", 50, "center"),
            ("started", "Tarih / Saat", 135, "center"),
            ("mode", "Mod / Profil", 150, "w"),
            ("device", "Kaynak Cihaz", 160, "w"),
            ("dtype", "Tür", 70, "center"),
            ("new_info", "Yeni", 110, "e"),
            ("upd_info", "Güncel", 105, "e"),
            ("skp_info", "Atlanan (Tasarruf)", 135, "e"),
            ("copied_info", "Toplam Kopyalanan", 140, "e"),
            ("duration", "Net Süre", 80, "e"),
            ("speed", "Ort. Hız", 95, "e"),
            ("status", "Durum", 95, "center")
        ]
        self.sessions_tree = self._create_styled_treeview(top_box, sess_cols, height=8)
        self.sessions_tree.bind("<<TreeviewSelect>>", self.on_session_row_selected)

        bot_box = ctk.CTkFrame(self.tab_sessions)
        bot_box.pack(fill="both", expand=True, padx=6, pady=(4, 6))

        self.session_detail_label = ctk.CTkLabel(
            bot_box,
            text="📄 Seçili Oturumda Kopyalanan Dosyalar:",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.session_detail_label.pack(anchor="w", padx=10, pady=(6, 2))

        file_cols = [
            ("no", "#", 45, "center"),
            ("name", "Dosya Adı", 220, "w"),
            ("cat", "Kategori", 80, "center"),
            ("ext", "Uzantı", 65, "center"),
            ("size", "Boyut", 95, "e"),
            ("delta", "Önceki / Delta", 125, "e"),
            ("stype", "Kaynak", 65, "center"),
            ("src_date", "Orijinal Tarih", 125, "center"),
            ("ms", "Süre", 75, "e"),
            ("action", "İşlem", 90, "center"),
            ("target", "Hedef Klasör", 260, "w")
        ]
        self.session_files_tree = self._create_styled_treeview(bot_box, file_cols, height=7)
        bind_treeview_row_details(self.session_files_tree, self, title="Oturumda Kopyalanan Dosya Detayı")

    def _build_tab_matrix_and_health(self):
        """Sekme 5: Kaynak->Hedef Veri Akış Matrisi, Hedef Disk Güncellik/Doluluk ve Profil Sağlığı tablolarını oluşturur."""
        # 1. Tablo: Kaynak -> Hedef Sürücü Veri Akış Matrisi
        box1 = ctk.CTkFrame(self.tab_matrix)
        box1.pack(fill="both", expand=True, padx=6, pady=4)

        ctk.CTkLabel(
            box1,
            text="🔄 Kaynak → Hedef Veri Akış Matrisi (Sürücü Eşleşme ve Net Disk Artışı Raporu)",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(5, 2))

        flow_cols = [
            ("stype", "Ortam", 75, "center"),
            ("src_root", "Kaynak Sürücü / Cihaz Kökü", 230, "w"),
            ("arrow", "➔", 40, "center"),
            ("dst_drive", "Hedef Sürücü", 110, "center"),
            ("files", "Toplam Dosya (Yeni / Güncel)", 175, "center"),
            ("total_size", "Toplam Aktarılan Veri", 145, "e"),
            ("delta_size", "Net Disk Artışı (Delta)", 145, "e"),
            ("speed", "Ort. Hız", 105, "e"),
            ("last_at", "Son Aktarım Tarihi", 145, "center")
        ]
        self.flow_tree = self._create_styled_treeview(box1, flow_cols, height=4)

        # 2. Tablo: Hedef Disk / USB Sürücü Doluluk Katkısı ve Güncellik Durumu
        box2 = ctk.CTkFrame(self.tab_matrix)
        box2.pack(fill="both", expand=True, padx=6, pady=4)

        ctk.CTkLabel(
            box2,
            text="🔌 Hedef Disk / USB Bellek Doluluk Katkısı ve Güncellik Durumu",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(5, 2))

        target_cols = [
            ("drive", "Hedef Sürücü", 100, "center"),
            ("online", "Sürücü Durumu", 120, "center"),
            ("root_dir", "Hedef Ana Klasör", 270, "w"),
            ("files", "Yedeklenen Dosya", 125, "e"),
            ("total_size", "Toplam Yedek Boyutu", 145, "e"),
            ("delta_size", "Net Disk Büyümesi", 145, "e"),
            ("last_at", "Son Yedekleme Tarihi", 145, "center"),
            ("freshness", "Güncellik / Sağlık Durumu", 190, "center")
        ]
        self.target_health_tree = self._create_styled_treeview(box2, target_cols, height=4)

        # 3. Tablo: Profil Aktivite ve Sağlık Özeti Tablosu
        box3 = ctk.CTkFrame(self.tab_matrix)
        box3.pack(fill="both", expand=True, padx=6, pady=4)

        ctk.CTkLabel(
            box3,
            text="🗂️ Yedekleme Profilleri Aktivite ve Sağlık Özeti Tablosu",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(5, 2))

        prof_cols = [
            ("name", "Profil Adı", 200, "w"),
            ("device", "Kayıtlı Kaynak Cihaz", 190, "w"),
            ("dtype", "Tür", 70, "center"),
            ("rules", "Kural Sayısı", 90, "center"),
            ("runs", "Çalışma Sayısı", 105, "center"),
            ("files", "Kopyalanan Dosya", 125, "e"),
            ("bytes", "Yedeklenen Veri", 130, "e"),
            ("saved", "Kazanılan (Atlanan)", 130, "e"),
            ("last_run", "Son Çalışma Tarihi", 145, "center"),
            ("health", "Profil Güncellik Durumu", 175, "center")
        ]
        self.profile_health_tree = self._create_styled_treeview(box3, prof_cols, height=4)

    def _build_tab_largest_files(self):
        """Sekme 6: Bugüne kadar yedeklenen en büyük 100 dosyanın tablosunu oluşturur."""
        box = ctk.CTkFrame(self.tab_largest)
        box.pack(fill="both", expand=True, padx=6, pady=6)

        ctk.CTkLabel(
            box,
            text="🏆 Bugüne Kadar Yedeklenen En Büyük 100 Dosya",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 2))

        largest_cols = [
            ("rank", "Sıra", 50, "center"),
            ("name", "Dosya Adı", 240, "w"),
            ("cat", "Kategori", 85, "center"),
            ("ext", "Uzantı", 70, "center"),
            ("size", "Dosya Boyutu", 115, "e"),
            ("stype", "Kaynak Türü", 85, "center"),
            ("src_date", "Orijinal Tarihi", 130, "center"),
            ("copied_at", "Yedeklenme Tarihi", 135, "center"),
            ("src_folder", "Kaynak Klasör", 220, "w"),
            ("dst_folder", "Hedef Klasör", 220, "w")
        ]
        self.largest_tree = self._create_styled_treeview(box, largest_cols, height=18)
        bind_treeview_row_details(self.largest_tree, self, title="En Büyük Dosya Detayı")

    def _populate_sessions_table(self, dev_code):
        """Sekme 4'teki oturumlar tablosunu doldurur ve ilk oturumu otomatik seçer."""
        for item in self.sessions_tree.get_children():
            self.sessions_tree.delete(item)
        for item in self.session_files_tree.get_children():
            self.session_files_tree.delete(item)

        sessions = self.query_service.get_sessions_table(dev_code)
        for s in sessions:
            sid = s["id"]
            started = str(s.get("started_at") or "").replace("T", " ")[:16]
            mode_str = f"🗂️ {s['profile_name']}" if s.get("session_type") == "PROFILE" and s.get("profile_name") else "⚡ Manuel"
            dev_str = s.get("device_name") or "-"
            dtype = s.get("device_type") or "MTP"

            new_str = f"{s.get('new_files_count', 0):,} ({MTPService.format_file_size(s.get('new_files_bytes', 0))})"
            upd_str = f"{s.get('updated_files_count', 0):,} ({MTPService.format_file_size(s.get('updated_files_bytes', 0))})"
            skp_str = f"{s.get('skipped_files_count', 0):,} ({MTPService.format_file_size(s.get('skipped_files_bytes', 0))})"
            cp_str = f"{s.get('copied_files_count', 0):,} ({MTPService.format_file_size(s.get('total_copied_bytes', 0))})"

            dur_str = f"{s.get('net_duration_sec', 0):.1f} sn"
            spd_str = f"{s.get('speed_mbps', 0):.2f} MB/s"
            st = s.get("status", "")
            st_lbl = "✅ Tamam" if st == "COMPLETED" else ("⚠️ İptal" if st == "CANCELLED" else f"❌ {st}")

            self.sessions_tree.insert(
                "", "end", iid=str(sid),
                values=(sid, started, mode_str, dev_str, dtype, new_str, upd_str, skp_str, cp_str, dur_str, spd_str, st_lbl)
            )

        children = self.sessions_tree.get_children()
        if children:
            self.sessions_tree.selection_set(children[0])
            self.on_session_row_selected(None)

    def on_session_row_selected(self, event):
        """Oturum tablosundan bir satır seçildiğinde alt tabloda o oturumun dosyalarını listeler."""
        sel = self.sessions_tree.selection()
        if not sel:
            return
        session_id = int(sel[0])
        self.session_detail_label.configure(text=f"📄 Oturum #{session_id} İçinde Kopyalanan Dosyalar:")

        for item in self.session_files_tree.get_children():
            self.session_files_tree.delete(item)

        files = self.query_service.get_session_files_detail(session_id)
        for idx, f in enumerate(files, 1):
            sz = int(f.get("file_size_bytes") or 0)
            prev_sz = int(f.get("previous_size_bytes") or 0)
            act = f.get("action_type") or "NEW"
            if act == "DELETED":
                delta_str = "0 B"
            elif act == "UPDATED" and prev_sz > 0:
                diff = sz - prev_sz
                sign = "+" if diff >= 0 else "-"
                delta_str = f"{sign}{MTPService.format_file_size(abs(diff))}"
            else:
                delta_str = f"+{MTPService.format_file_size(sz)}"

            ext = f.get("file_ext") or ""
            cat = f.get("file_category") or MTPService.get_file_type(ext)
            stype = f.get("source_type") or "MTP"
            src_dt = f.get("source_modified_at") or "-"
            ms_str = f"{int(f.get('copy_duration_ms') or 0)} ms"
            if act == "DELETED":
                act_lbl = "🗑️ Silinen"
            elif act == "NEW":
                act_lbl = "🆕 Yeni"
            else:
                act_lbl = "🔄 Güncel"
            if f.get("status") != "SUCCESS":
                act_lbl = "❌ Hata"

            self.session_files_tree.insert(
                "", "end",
                values=(
                    idx,
                    f.get("file_name", ""),
                    cat,
                    ext or "-",
                    MTPService.format_file_size(sz),
                    delta_str,
                    stype,
                    src_dt,
                    ms_str,
                    act_lbl,
                    f.get("target_folder", "")
                )
            )

    def _populate_matrix_and_health_tables(self):
        """Sekme 5'teki Veri Akış Matrisi, Hedef Sürücü Güncellik ve Profil Sağlığı tablolarını doldurur."""
        # 1. Veri Akış Matrisi
        for item in self.flow_tree.get_children():
            self.flow_tree.delete(item)

        flows = self.query_service.get_source_to_target_flow_matrix()
        for fl in flows:
            t_ms = fl["total_ms"]
            t_bytes = fl["total_bytes"]
            spd = (t_bytes / (1024 * 1024)) / (t_ms / 1000.0) if t_ms > 0 else 0.0
            spd_str = f"{spd:.2f} MB/sn" if spd > 0 else "-"
            files_str = f"{fl['file_count']:,} ({fl['new_count']} Yeni, {fl['updated_count']} Güncel)"
            last_dt = fl["last_copied_at"].replace("T", " ")[:16] if fl["last_copied_at"] else "-"

            stype_lbl = "📱 MTP" if fl["source_type"] == "MTP" else ("🔌 USB" if fl["source_type"] == "USB" else "💻 DISK")
            self.flow_tree.insert(
                "", "end",
                values=(
                    stype_lbl,
                    fl["source_root"],
                    "➔",
                    fl["target_drive"],
                    files_str,
                    MTPService.format_file_size(t_bytes),
                    MTPService.format_file_size(fl["net_delta_bytes"]),
                    spd_str,
                    last_dt
                )
            )

        # 2. Hedef Disk / USB Sürücü Güncellik ve Doluluk
        for item in self.target_health_tree.get_children():
            self.target_health_tree.delete(item)

        targets = self.query_service.get_target_drive_freshness_and_contribution()
        for tg in targets:
            online_str = "🟢 Takılı (Aktif)" if tg["drive_online"] else "⚪ Çıkarılmış (USB/Harici)"
            days = tg["days_ago"]
            if days < 0:
                fresh_str = "Bilinmiyor"
            elif days == 0:
                fresh_str = "✅ Bugün Yedeklendi"
            elif days <= 7:
                fresh_str = f"🟢 Güncel ({days} gün önce)"
            elif days <= 30:
                fresh_str = f"🟡 {days} gün önce yedeklendi"
            else:
                fresh_str = f"⚠️ {days} gündür yedeklenmedi!"

            last_dt = tg["last_backup_at"].replace("T", " ")[:16] if tg["last_backup_at"] else "-"
            self.target_health_tree.insert(
                "", "end",
                values=(
                    tg["target_drive"],
                    online_str,
                    tg["target_root"],
                    f"{tg['file_count']:,}",
                    MTPService.format_file_size(tg["total_bytes"]),
                    MTPService.format_file_size(tg["net_delta_bytes"]),
                    last_dt,
                    fresh_str
                )
            )

        # 3. Profil Aktivite ve Sağlık Özeti
        for item in self.profile_health_tree.get_children():
            self.profile_health_tree.delete(item)

        prof_health = self.query_service.get_profile_health_summary()
        for ph in prof_health:
            days = ph["days_ago"]
            if days is None:
                h_str = "⚪ Hiç Çalıştırılmadı"
            elif days == 0:
                h_str = "✅ Bugün Çalıştırıldı"
            elif days <= 7:
                h_str = f"🟢 Güncel ({days} gün önce)"
            elif days <= 30:
                h_str = f"🟡 {days} gün önce"
            else:
                h_str = f"⚠️ {days} gündür çalıştırılmadı"

            self.profile_health_tree.insert(
                "", "end",
                values=(
                    ph["profile_name"],
                    ph["device_name"],
                    ph["device_type"],
                    ph["rule_count"],
                    ph["run_count"],
                    f"{ph['total_files']:,}",
                    MTPService.format_file_size(ph["total_bytes"]),
                    MTPService.format_file_size(ph["saved_bytes"]),
                    ph["last_run_at"],
                    h_str
                )
            )

    def _populate_largest_files_table(self, dev_code):
        """Sekme 6'daki En Büyük 100 Dosya tablosunu doldurur."""
        for item in self.largest_tree.get_children():
            self.largest_tree.delete(item)

        largest = self.query_service.get_top_largest_files(limit=100, device_type_filter=dev_code)
        for rank, f in enumerate(largest, 1):
            ext = f.get("file_ext") or ""
            cat = f.get("file_category") or MTPService.get_file_type(ext)
            sz_str = MTPService.format_file_size(f.get("file_size_bytes", 0))
            raw_stype = f.get("source_type") or "MTP"
            stype = "📱 MTP" if raw_stype == "MTP" else ("🔌 USB" if raw_stype == "USB" else "💻 DISK")
            src_dt = f.get("source_modified_at") or "-"
            cp_dt = str(f.get("copied_at") or "").replace("T", " ")[:16]

            self.largest_tree.insert(
                "", "end",
                values=(
                    rank,
                    f.get("file_name", ""),
                    cat,
                    ext or "-",
                    sz_str,
                    stype,
                    src_dt,
                    cp_dt,
                    f.get("source_folder", ""),
                    f.get("target_folder", "")
                )
            )

