import os
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_theme import THEMES
from ib_ui.dialogs.ib_row_detail_dialog import bind_treeview_row_details
from ib_ui.restore.ib_version_diff_helpers import (
    DIFF_SUMMARY_EXTS,
    TreeviewPythonDiffRunner,
    compute_file_diff_summary,
    configure_file_type_treeview_tags,
    configure_py_diff_treeview_tags,
    format_total_diff_lines_summary,
    is_word_filename,
)
from ib_ui.explorer.ib_window_utils import Debouncer

RESTORE_TABLE_FONT_SIZE = 13
RESTORE_TABLE_HEADING_FONT_SIZE = 13
SESSION_NEW_PY_FG = "#69f0ae"
SESSION_NEW_WORD_FG = THEMES["dark"]["row_word_fg"]
SESSION_NEW_OTHER_FG = "#ffb74d"


class RestoreTabsMixin:
    """RestoreVersionDialog penceresinin sekmelerini ve alt aksiyon çubuklarını oluşturan Mixin."""

    def _build_files_tab(self, parent):
        """1. Sekme: Solda yedeklenmiş dosyalar kataloğu, sağda seçili dosyanın tüm yedeklenme tarih-saatleri."""
        filter_bar = ctk.CTkFrame(parent, fg_color="transparent")
        filter_bar.pack(fill="x", padx=6, pady=(4, 6))

        ctk.CTkLabel(
            filter_bar, text="🔎 Dosya / Klasör Ara:", font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left", padx=(4, 6))

        self.file_search_var = ctk.StringVar(value=self.initial_file_filter)
        self.file_search_entry = ctk.CTkEntry(
            filter_bar,
            textvariable=self.file_search_var,
            placeholder_text="Dosya adı veya klasör yolu yazın... (Hedef diski taramadan veritabanından listeler)",
            width=390,
            font=ctk.CTkFont(size=13)
        )
        self.file_search_entry.pack(side="left", padx=(0, 10))
        self._search_debouncer = Debouncer(self)
        self.file_search_entry.bind(
            "<KeyRelease>",
            lambda _e: self._search_debouncer.schedule("catalog_search", 220, self.refresh_catalog_files_table),
        )

        self.only_versioned_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            filter_bar,
            text="Sadece '_ib_versions' altında önceki sürümü olan dosyaları göster",
            variable=self.only_versioned_var,
            font=ctk.CTkFont(size=12),
            command=self.refresh_catalog_files_table
        ).pack(side="left", padx=8)

        panes = ctk.CTkFrame(parent, fg_color="transparent")
        panes.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        # Sol Panel: Profildeki Dosyalar
        left_card = ctk.CTkFrame(panes, width=470)
        left_card.pack(side="left", fill="both", expand=True, padx=(0, 5))

        ctk.CTkLabel(
            left_card,
            text="📂 Profilde Yedeklenmiş Dosyalar (Veritabanı Kataloğu)",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 4))

        left_tree_wrap = tk.Frame(left_card, bg="#2b2b2b")
        left_tree_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        l_scroll = ttk.Scrollbar(left_tree_wrap)
        l_scroll.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "Restore.Treeview",
            font=("Segoe UI", RESTORE_TABLE_FONT_SIZE),
            rowheight=max(30, RESTORE_TABLE_FONT_SIZE * 2 + 6),
        )
        apply_treeview_heading_style(
            style, "Restore.Treeview.Heading", font=("Segoe UI", RESTORE_TABLE_HEADING_FONT_SIZE, "bold")
        )

        self.catalog_tree = ttk.Treeview(
            left_tree_wrap,
            columns=("name", "rel_path", "versions", "backups"),
            show="headings",
            style="Restore.Treeview",
            selectmode="browse",
            yscrollcommand=l_scroll.set
        )
        self.catalog_tree.pack(side="left", fill="both", expand=True)
        l_scroll.config(command=self.catalog_tree.yview)
        configure_file_type_treeview_tags(self.catalog_tree)

        self.catalog_tree.heading("name", text="Dosya Adı")
        self.catalog_tree.heading("rel_path", text="Göreli Yol")
        self.catalog_tree.heading("versions", text="Eski Sürüm")
        self.catalog_tree.heading("backups", text="Yedek Sayısı")

        self.catalog_tree.column("name", width=165, anchor="w")
        self.catalog_tree.column("rel_path", width=185, anchor="w")
        self.catalog_tree.column("versions", width=85, anchor="center")
        self.catalog_tree.column("backups", width=90, anchor="center")
        self.catalog_tree.bind("<<TreeviewSelect>>", self.on_catalog_file_selected)
        bind_treeview_row_details(self.catalog_tree, self, title="Yedeklenmiş Dosya Detayı")

        # Sağ Panel: Seçili Dosyanın Yedeklenme Tarih ve Saatleri
        right_card = ctk.CTkFrame(panes)
        right_card.pack(side="right", fill="both", expand=True, padx=(5, 0))

        self.selected_file_title = ctk.CTkLabel(
            right_card,
            text="🕒 Seçili Dosyanın Yedeklenme Tarih ve Saatleri (Soldan bir dosya seçin)",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.selected_file_title.pack(anchor="w", padx=10, pady=(6, 4))

        right_tree_wrap = tk.Frame(right_card, bg="#2b2b2b")
        right_tree_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        r_scroll = ttk.Scrollbar(right_tree_wrap)
        r_scroll.pack(side="right", fill="y")

        self.timeline_tree = ttk.Treeview(
            right_tree_wrap,
            columns=("backup_at", "status", "size", "mtime", "location"),
            show="headings",
            style="Restore.Treeview",
            selectmode="extended",
            yscrollcommand=r_scroll.set
        )
        self.timeline_tree.pack(side="left", fill="both", expand=True)
        r_scroll.config(command=self.timeline_tree.yview)
        configure_file_type_treeview_tags(self.timeline_tree)

        self.timeline_tree.heading("backup_at", text="📅 Yedeklenme Tarihi & Saati")
        self.timeline_tree.heading("status", text="Sürüm Durumu")
        self.timeline_tree.heading("size", text="Boyut")
        self.timeline_tree.heading("mtime", text="Dosya Değiştirilme Tarihi")
        self.timeline_tree.heading("location", text="Muhafaza Konumu")

        self.timeline_tree.column("backup_at", width=165, anchor="center")
        self.timeline_tree.column("status", width=230, anchor="w")
        self.timeline_tree.column("size", width=95, anchor="e")
        self.timeline_tree.column("mtime", width=155, anchor="center")
        self.timeline_tree.column("location", width=240, anchor="w")
        self.timeline_tree.bind("<<TreeviewSelect>>", self.on_timeline_row_selected)
        bind_treeview_row_details(self.timeline_tree, self, title="Sürüm Geçmişi Satır Detayı")

    def _build_sessions_tab(self, parent):
        """2. Sekme: Solda profilin yedeklendiği tarih ve saat oturumları, sağda o tarihteki geri dönülebilir dosyalar."""
        panes = ctk.CTkFrame(parent, fg_color="transparent")
        panes.pack(fill="both", expand=True, padx=6, pady=6)

        left_card = ctk.CTkFrame(panes, width=430)
        left_card.pack(side="left", fill="both", expand=False, padx=(0, 5))
        left_card.pack_propagate(False)

        ctk.CTkLabel(
            left_card,
            text="📅 Profilin Yedeklendiği Tarih ve Saatler",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(6, 4))

        s_wrap = tk.Frame(left_card, bg="#2b2b2b")
        s_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        s_scroll = ttk.Scrollbar(s_wrap)
        s_scroll.pack(side="right", fill="y")

        self.sessions_tree = ttk.Treeview(
            s_wrap,
            columns=("dt", "copied", "versions", "size"),
            show="headings",
            style="Restore.Treeview",
            selectmode="browse",
            yscrollcommand=s_scroll.set
        )
        self.sessions_tree.pack(side="left", fill="both", expand=True)
        s_scroll.config(command=self.sessions_tree.yview)

        self.sessions_tree.heading("dt", text="Tarih & Saat")
        self.sessions_tree.heading("copied", text="Kopyalanan")
        self.sessions_tree.heading("versions", text="Korunan Sürüm")
        self.sessions_tree.heading("size", text="Boyut")

        self.sessions_tree.column("dt", width=155, anchor="center")
        self.sessions_tree.column("copied", width=85, anchor="center")
        self.sessions_tree.column("versions", width=95, anchor="center")
        self.sessions_tree.column("size", width=85, anchor="e")
        self.sessions_tree.bind("<<TreeviewSelect>>", self.on_session_selected)
        self.sessions_tree.bind("<Button-3>", self.show_sessions_context_menu)
        self.sessions_tree.bind("<Double-1>", self.on_session_row_double_click)

        right_card = ctk.CTkFrame(panes)
        right_card.pack(side="right", fill="both", expand=True, padx=(5, 0))

        self.session_note_banner = ctk.CTkFrame(right_card, fg_color="#14331d", corner_radius=6)
        self.session_note_banner_lbl = ctk.CTkLabel(
            self.session_note_banner,
            text="",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#69f0ae",
            anchor="w",
            cursor="hand2",
        )
        self.session_note_banner_lbl.pack(fill="x", padx=10, pady=5)
        self.session_note_banner.bind(
            "<Double-1>", lambda _e: self.open_selected_session_notes_dialog(force_preview=True)
        )
        self.session_note_banner_lbl.bind(
            "<Double-1>", lambda _e: self.open_selected_session_notes_dialog(force_preview=True)
        )

        hdr_row = ctk.CTkFrame(right_card, fg_color="transparent")
        self._session_hdr_row = hdr_row
        hdr_row.pack(fill="x", padx=10, pady=(6, 4))

        self.session_detail_title = ctk.CTkLabel(
            hdr_row,
            text="📋 Seçili Tarih ve Saatteki Geri Döndürülebilir Dosyalar",
            font=ctk.CTkFont(size=13, weight="bold")
        )
        self.session_detail_title.pack(side="left")

        ctk.CTkButton(
            hdr_row,
            text="☑️ Tümünü Seç",
            width=115,
            height=26,
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.select_all_session_items
        ).pack(side="right")

        pit_mode_row = ctk.CTkFrame(right_card, fg_color="#23272e", corner_radius=6)
        pit_mode_row.pack(fill="x", padx=8, pady=(0, 6))

        ctk.CTkLabel(
            pit_mode_row,
            text="🕰️ Görünüm Modu:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9"
        ).pack(side="left", padx=(10, 8), pady=5)

        self.pit_mode_var = ctk.StringVar(value="session_processed")
        ctk.CTkRadioButton(
            pit_mode_row,
            text="Tam Ayna (Tüm proje)",
            variable=self.pit_mode_var,
            value="exact_snapshot",
            font=ctk.CTkFont(size=12),
            command=lambda: self.on_session_selected(None)
        ).pack(side="left", padx=(0, 10), pady=5)

        ctk.CTkRadioButton(
            pit_mode_row,
            text="Değişen/Silinenler",
            variable=self.pit_mode_var,
            value="safe",
            font=ctk.CTkFont(size=12),
            command=lambda: self.on_session_selected(None)
        ).pack(side="left", padx=(0, 10), pady=5)

        ctk.CTkRadioButton(
            pit_mode_row,
            text="Oturumda Arşivlenenler",
            variable=self.pit_mode_var,
            value="session_archived",
            font=ctk.CTkFont(size=12),
            command=lambda: self.on_session_selected(None)
        ).pack(side="left", padx=(0, 10), pady=5)

        ctk.CTkRadioButton(
            pit_mode_row,
            text="Oturumda İşlenenler",
            variable=self.pit_mode_var,
            value="session_processed",
            font=ctk.CTkFont(size=12),
            command=lambda: self.on_session_selected(None)
        ).pack(side="left", pady=5)

        self.snapshot_include_all_var = ctk.BooleanVar(value=False)
        self.snapshot_scope_bar = ctk.CTkFrame(right_card, fg_color="#1f252d", corner_radius=6)
        self.snapshot_include_all_cb = ctk.CTkCheckBox(
            self.snapshot_scope_bar,
            text="Tüm hedef klasörleri dahil et (tek projeli profiller / takip dışı klasörler)",
            variable=self.snapshot_include_all_var,
            font=ctk.CTkFont(size=12),
            checkbox_width=18,
            checkbox_height=18,
            command=lambda: self.on_session_selected(None),
        )
        self.snapshot_include_all_cb.pack(side="left", padx=(10, 8), pady=5)
        self.snapshot_scope_hint_lbl = ctk.CTkLabel(
            self.snapshot_scope_bar,
            text="Varsayılan: Yalnızca bu oturumda yedeklenen/sürümü alınan klasörler",
            font=ctk.CTkFont(size=11),
            text_color="#90a4ae",
        )
        self.snapshot_scope_hint_lbl.pack(side="right", padx=(6, 10), pady=5)

        si_wrap = tk.Frame(right_card, bg="#2b2b2b")
        self._si_wrap = si_wrap
        si_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        si_scroll = ttk.Scrollbar(si_wrap)
        si_scroll.pack(side="right", fill="y")

        self.session_items_tree = ttk.Treeview(
            si_wrap,
            columns=("file", "rel_path", "size", "mtime", "status"),
            show="headings",
            style="Restore.Treeview",
            selectmode="extended",
            yscrollcommand=si_scroll.set
        )
        self.session_items_tree.pack(side="left", fill="both", expand=True)
        si_scroll.config(command=self.session_items_tree.yview)
        configure_py_diff_treeview_tags(self.session_items_tree)
        self.session_items_tree.tag_configure("session_new_py", foreground=SESSION_NEW_PY_FG)
        self.session_items_tree.tag_configure("session_new_word", foreground=SESSION_NEW_WORD_FG)
        self.session_items_tree.tag_configure("session_new_other", foreground=SESSION_NEW_OTHER_FG)
        self._session_diff_runner = TreeviewPythonDiffRunner(
            self, self.session_items_tree, "status", on_update=self._refresh_session_diff_totals_bar
        )

        self.session_diff_totals_frame = ctk.CTkFrame(right_card, fg_color="#1f252d", corner_radius=6)
        self.session_diff_totals_lbl = ctk.CTkLabel(
            self.session_diff_totals_frame,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#80cbc4",
            anchor="w",
        )
        self.session_diff_totals_lbl.pack(fill="x", padx=12, pady=5)

        self.session_items_tree.heading("file", text="Dosya Adı")
        self.session_items_tree.heading("rel_path", text="Göreli Klasör Yolu")
        self.session_items_tree.heading("size", text="Boyut")
        self.session_items_tree.heading("mtime", text="Dosya Tarihi")
        self.session_items_tree.heading("status", text="Geri Dönüş Durumu")

        self.session_items_tree.column("file", width=170, anchor="w")
        self.session_items_tree.column("rel_path", width=210, anchor="w")
        self.session_items_tree.column("size", width=95, anchor="e")
        self.session_items_tree.column("mtime", width=145, anchor="center")
        self.session_items_tree.column("status", width=250, anchor="w")
        self.session_items_tree.bind("<<TreeviewSelect>>", self.on_session_item_row_selected)
        bind_treeview_row_details(self.session_items_tree, self, title="Oturum Dosyası Satır Detayı")

    @staticmethod
    def _get_session_item_initial_tags(item, pit_mode):
        """Oturum tablosunda yeni eklenen ve Word (.docx/.doc) satırları için yazı rengi etiketini döndürür."""
        if not item:
            return ()
        fname = str(item.get("file_name") or "").lower()
        if pit_mode == "session_processed" and str(item.get("archive_reason") or "").upper() == "NEW":
            if fname.endswith((".py", ".pyw")):
                return ("session_new_py",)
            return ("session_new_word",) if is_word_filename(fname) else ("session_new_other",)
        return ("row_word",) if is_word_filename(fname) else ()

    def _find_session_row_id_for_item(self, item):
        """Oturum detay tablosunda verilen öğenin Treeview satır kimliğini O(1) ters sözlükten döndürür."""
        rev = getattr(self, "_session_item_id_to_rid", None)
        if rev is not None:
            rid = rev.get(id(item))
            if rid is not None:
                return rid
        for rid, mapped_item in self.session_items_map.items():
            if mapped_item is item:
                return rid
        return None

    def _refresh_session_diff_totals_bar(self, pit_mode=None):
        """Oturumda İşlenenler sekmesinde tablo altında Python ve DOCX toplam satır değişimi çubuğunu günceller."""
        frame = getattr(self, "session_diff_totals_frame", None)
        lbl = getattr(self, "session_diff_totals_lbl", None)
        if frame is None or lbl is None:
            return
        mode = pit_mode if pit_mode is not None else (
            self.pit_mode_var.get() if hasattr(self, "pit_mode_var") else ""
        )
        summary_txt = (
            format_total_diff_lines_summary(list(getattr(self, "session_items_map", {}).values()))
            if mode == "session_processed"
            else ""
        )
        lbl.configure(text=summary_txt)
        if summary_txt:
            if not frame.winfo_manager():
                frame.pack(fill="x", padx=8, pady=(0, 8))
        elif frame.winfo_manager():
            frame.pack_forget()

    def _start_session_python_diff_worker(self, items, pit_mode):
        """Oturumda İşlenenler modunda güncellenen Python ve Word (.docx) dosyalarının bir önceki versiyona göre farkını hesaplar."""
        if not hasattr(self, "_session_diff_runner"):
            return
        self._session_diff_runner.cancel()
        self._refresh_session_diff_totals_bar(pit_mode)
        if pit_mode != "session_processed":
            return
        tasks = []
        for it in (items or []):
            act = str(it.get("archive_reason") or "").upper()
            if act in ("NEW", "DELETED"):
                continue
            fname = str(it.get("file_name") or "").lower()
            if not fname.endswith(DIFF_SUMMARY_EXTS):
                continue
            old_p = it.get("source_copy_path") or ""
            new_p = it.get("session_new_path") or ""
            if old_p and new_p and os.path.normcase(os.path.normpath(old_p)) != os.path.normcase(os.path.normpath(new_p)):
                if os.path.isfile(old_p) and os.path.isfile(new_p):
                    tasks.append((it, new_p, old_p, it.get("status_label", "")))
        if tasks:
            self._session_diff_runner.start(tasks, self._find_session_row_id_for_item, compute_fn=compute_file_diff_summary)

    def _build_bottom_bars(self):
        """Alt kısımda Karşılaştırma Özeti, Tarih Bazlı Temizlik, Hedef Seçimi ve Geri Dön butonlarını oluşturur."""
        bottom_card = ctk.CTkFrame(self)
        bottom_card.pack(fill="x", padx=14, pady=(0, 10))

        # 0. Satır: Yan Yana Karşılaştırma ve Önizleme Özeti Çubuğu
        self.diff_summary_frame = ctk.CTkFrame(bottom_card, fg_color="#1d2733", corner_radius=8)
        self.diff_summary_frame.pack(fill="x", padx=10, pady=(8, 4))

        self.diff_summary_label = ctk.CTkLabel(
            self.diff_summary_frame,
            text="⚖️ Güncel Sürüm vs. Seçili Eski Sürüm: Karşılaştırmak için tablodan bir dosya sürümü seçin.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#e0e0e0",
            anchor="w"
        )
        self.diff_summary_label.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=6)

        self.open_ver_file_btn = ctk.CTkButton(
            self.diff_summary_frame,
            text="📂 Eski Sürümü Aç",
            width=135,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            state="disabled",
            command=self.open_selected_version_file_external
        )
        self.open_ver_file_btn.pack(side="right", padx=(4, 10), pady=6)

        self.open_diff_btn = ctk.CTkButton(
            self.diff_summary_frame,
            text="🔍 Yan Yana Karşılaştır & Önizle",
            width=225,
            height=28,
            fg_color="#1f538d",
            hover_color="#14375e",
            font=ctk.CTkFont(size=12, weight="bold"),
            state="disabled",
            command=self.open_selected_version_diff_dialog
        )
        self.open_diff_btn.pack(side="right", padx=4, pady=6)

        # 1. Satır: İstenilen Tarihten Önceki Versiyonları Silme Çubuğu
        purge_row = ctk.CTkFrame(bottom_card, fg_color="#23272e", corner_radius=8)
        purge_row.pack(fill="x", padx=10, pady=(2, 6))

        ctk.CTkLabel(
            purge_row,
            text="🧹 Eski Versiyonları Temizle (Bu Tarihten Öncesini Sil):",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#ffb74d"
        ).pack(side="left", padx=(12, 8), pady=8)

        self.cutoff_date_entry = ctk.CTkEntry(
            purge_row,
            placeholder_text="YYYY-AA-GG veya YYYY-AA-GG SS:DD",
            width=215,
            font=ctk.CTkFont(size=13)
        )
        self.cutoff_date_entry.pack(side="left", padx=4, pady=8)

        ctk.CTkButton(
            purge_row,
            text="📅 Seçili Satırın Tarihini Al",
            width=175,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.fill_cutoff_from_selection
        ).pack(side="left", padx=6, pady=8)

        ctk.CTkButton(
            purge_row,
            text="🗑️ Belirtilen Tarihten Önceki Versiyonları Sil",
            width=270,
            height=32,
            fg_color="#b71c1c",
            hover_color="#7f0000",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.delete_versions_before_cutoff_action
        ).pack(side="left", padx=8, pady=8)

        # 2. Satır: Geri Yükleme Hedef Seçenekleri (Orijinal Hedef / Başka Klasöre Çıkar)
        dest_row = ctk.CTkFrame(bottom_card, fg_color="#1f242c", corner_radius=8)
        dest_row.pack(fill="x", padx=10, pady=(0, 6))

        ctk.CTkLabel(
            dest_row,
            text="🎯 Geri Yükleme Hedefi:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9"
        ).pack(side="left", padx=(10, 8), pady=7)

        self.restore_dest_mode_var = ctk.StringVar(value="original")
        ctk.CTkRadioButton(
            dest_row,
            text="Orijinal Yedek Klasörünün Üzerine Geri Yükle (Geri Dön)",
            variable=self.restore_dest_mode_var,
            value="original",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.on_restore_dest_mode_changed
        ).pack(side="left", padx=(0, 14), pady=7)

        ctk.CTkRadioButton(
            dest_row,
            text="Seçtiğim Başka Bir Klasöre Çıkar (Mevcut Yedeğe Dokunma)",
            variable=self.restore_dest_mode_var,
            value="custom",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.on_restore_dest_mode_changed
        ).pack(side="left", padx=(0, 10), pady=7)

        self.custom_restore_dir_entry = ctk.CTkEntry(
            dest_row,
            placeholder_text="Çıkarılacak hedef klasör yolu...",
            width=220,
            font=ctk.CTkFont(size=12),
            state="disabled"
        )
        self.custom_restore_dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=7)

        self.browse_custom_restore_btn = ctk.CTkButton(
            dest_row,
            text="📂 Gözat",
            width=82,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.browse_custom_restore_dir
        )
        self.browse_custom_restore_btn.pack(side="right", padx=(0, 10), pady=7)

        # 3. Satır: Mevcut Dosyayı Koruma + Etki Önizleme & Geri Yükle
        action_row = ctk.CTkFrame(bottom_card, fg_color="transparent")
        action_row.pack(fill="x", padx=10, pady=(0, 8))

        self.protect_current_var = ctk.BooleanVar(value=True)
        self.protect_current_chk = ctk.CTkCheckBox(
            action_row,
            text="Geri dönmeden önce ana hedefteki mevcut dosyayı da '_ib_versions' içinde koru",
            variable=self.protect_current_var,
            font=ctk.CTkFont(size=12)
        )
        self.protect_current_chk.pack(side="left", padx=4)

        ctk.CTkButton(
            action_row,
            text="Kapat",
            width=100,
            height=36,
            fg_color="#555555",
            hover_color="#444444",
            command=self.destroy
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            action_row,
            text="⏪ Etki Önizleme & Geri Yükle...",
            width=260,
            height=36,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.execute_restore_action
        ).pack(side="right", padx=6)
