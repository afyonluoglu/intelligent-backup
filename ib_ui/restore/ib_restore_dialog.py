import os
from threading import Thread
from tkinter import filedialog, messagebox
import customtkinter as ctk
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_usb_resolver import build_session_target_banner
from ib_ui.restore.ib_restore_actions import RestoreActionsMixin
from ib_ui.restore.ib_restore_tabs import RestoreTabsMixin
from ib_core.ib_safety_utils import confirm_open_executable
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog, compute_version_comparison_summary
from ib_ui.restore.ib_version_diff_helpers import get_file_type_row_tags
from ib_core.ib_version_manager import VersionManager
from ib_ui.restore.ib_version_storage_tab import VersionStorageTabMixin
from ib_ui.explorer.ib_window_utils import safe_after, sync_window_to_parent

MANUAL_RESTORE_LABEL = "-- Manuel Yedeklemeler --"


class RestoreVersionDialog(ctk.CTkToplevel, RestoreTabsMixin, RestoreActionsMixin, VersionStorageTabMixin):
    """Profillerin ve dosyaların yedeklendiği tarih-saatleri veritabanından listeleyen, kopyalayarak geri döndüren ve eski sürümleri temizleyen pencere."""

    def __init__(self, parent, db, initial_profile_name="", initial_file_filter=""):
        """Geri Dön / Versiyon Yönetimi penceresini başlatır."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = db
        self.initial_profile_name = (initial_profile_name or "").strip()
        self.initial_file_filter = (initial_file_filter or "").strip()

        self.profiles_overview = []
        self.catalog_files = []
        self.file_row_map = {}
        self.timeline_row_map = {}
        self.sessions_list = []
        self.session_row_map = {}
        self.session_items_map = {}
        self._exact_snapshot_items = []
        self._prefer_usb_banner = False

        self.title("⏪ Geri Dön & Dosya Versiyon Geçmişi (Zaman Makinesi)")
        sync_window_to_parent(self, parent, fallback_geometry="1260x800+100+40")
        self.minsize(1100, 680)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e=None: self.destroy())
        self.bind(
            "<Destroy>",
            lambda e=None: self._session_diff_runner.cancel()
            if (e is None or getattr(e, "widget", None) is self) and hasattr(self, "_session_diff_runner")
            else None,
            add="+",
        )

        self.build_ui()
        self.reload_profiles_and_data()
        self.on_restore_tab_changed()

    def build_ui(self):
        """Üst profil/durum çubuğunu, Çift Modlu (Dosya & Tarih-Saat) sekmeleri ve alt Tarih Bazlı Silme / Geri Dönüş barını oluşturur."""
        top_card = ctk.CTkFrame(self)
        top_card.pack(fill="x", padx=14, pady=(10, 6))

        ctk.CTkLabel(
            top_card, text="🗂️ Profil:", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(12, 6), pady=10)

        self.profile_var = ctk.StringVar()
        self.profile_combo = ctk.CTkComboBox(
            top_card,
            variable=self.profile_var,
            values=[MANUAL_RESTORE_LABEL],
            width=260,
            state="readonly",
            font=ctk.CTkFont(size=13),
            command=lambda _v: self.on_profile_selection_changed()
        )
        self.profile_combo.pack(side="left", padx=6, pady=10)

        self.drive_status_badge = ctk.CTkLabel(
            top_card,
            text="🔌 Disk durumu kontrol ediliyor...",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#1b3a24",
            text_color="#a5d6a7",
            corner_radius=10,
            padx=12,
            pady=4
        )
        self.drive_status_badge.pack(side="left", padx=10, pady=10)

        self.stats_label = ctk.CTkLabel(
            top_card,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9"
        )
        self.stats_label.pack(side="left", padx=8, pady=10)

        ctk.CTkButton(
            top_card,
            text="🔄 Yenile",
            width=90,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.reload_profiles_and_data
        ).pack(side="right", padx=12, pady=10)

        # Orta Alan: Sekmeli Görünüm
        self.tabview = ctk.CTkTabview(self, command=self.on_restore_tab_changed)
        self.tabview.pack(fill="both", expand=True, padx=14, pady=(0, 6))

        self.tab_files = self.tabview.add("📄 Dosya Bazlı Versiyon Geçmişi")
        self.tab_sessions = self.tabview.add("📅 Profil Yedekleme Tarih & Saatlerine Göre")
        self.tab_storage = self.tabview.add("📊 Versiyon Depolama Yöneticisi")

        self._build_files_tab(self.tab_files)
        self._build_sessions_tab(self.tab_sessions)
        self._build_storage_tab(self.tab_storage)

        # Alt Bar: Tarihten Önceki Versiyonları Silme + Geri Dönüş Butonları
        self._build_bottom_bars()
        if not self.initial_file_filter:
            self.tabview.set("📅 Profil Yedekleme Tarih & Saatlerine Göre")

    def get_selected_profile_name(self):
        """ComboBox'ta seçili olan profil adını döndürür (Manuel mod ise boş dize)."""
        raw = self.profile_var.get().strip()
        if not raw or raw == MANUAL_RESTORE_LABEL:
            return ""
        return raw.rsplit(" (", 1)[0].strip() if " (" in raw else raw

    def reload_profiles_and_data(self):
        """Profilleri ve versiyon özetlerini veritabanından çevrimdışı yükler."""
        self.profiles_overview = VersionManager.get_profiles_version_overview(self.db)
        combo_vals = []
        selected_val = ""

        for p_info in self.profiles_overview:
            pname = p_info["profile_name"]
            v_cnt = p_info["version_count"]
            s_cnt = p_info["session_count"]
            label = MANUAL_RESTORE_LABEL if not pname else f"{pname} ({v_cnt} sürüm, {s_cnt} oturum)"
            combo_vals.append(label)
            if self.initial_profile_name and pname.lower() == self.initial_profile_name.lower():
                selected_val = label

        if not combo_vals:
            combo_vals = [MANUAL_RESTORE_LABEL]

        if not selected_val:
            with_ver = next((p for p in self.profiles_overview if p["version_count"] > 0), None)
            if with_ver:
                pname = with_ver["profile_name"]
                selected_val = MANUAL_RESTORE_LABEL if not pname else f"{pname} ({with_ver['version_count']} sürüm, {with_ver['session_count']} oturum)"
            else:
                selected_val = combo_vals[0]

        self.profile_combo.configure(values=combo_vals)
        self.profile_var.set(selected_val)
        self.on_profile_selection_changed()
        self.refresh_storage_dashboard()

    def on_profile_selection_changed(self):
        """Profil seçimi değiştiğinde disk durum rozetini, dosya kataloğunu ve oturum listesini günceller."""
        pname = self.get_selected_profile_name()
        p_info = next((x for x in self.profiles_overview if x["profile_name"].lower() == pname.lower()), None)

        if p_info:
            v_cnt = p_info["version_count"]
            v_str = MTPService.format_file_size(p_info["version_bytes"])
            s_cnt = p_info["session_count"]
            self.stats_label.configure(
                text=f"📦 Korunan Eski Sürüm: {v_cnt} Dosya ({v_str})  •  📅 Yedekleme Oturumu: {s_cnt}"
            )
            if p_info.get("is_online"):
                self.drive_status_badge.configure(
                    text="🟢 Hedef Disk Takılı (Geri Dönüşe Hazır)",
                    fg_color="#1b3a24",
                    text_color="#a5d6a7"
                )
            else:
                self.drive_status_badge.configure(
                    text="Yedeğin alındığı USB, Takılı Değil (Çevrimdışı Görünüm)",
                    fg_color="#4a3b10",
                    text_color="#ffe082"
                )
        else:
            self.stats_label.configure(text="📦 Korunan Eski Sürüm: 0 Dosya")
            self.drive_status_badge.configure(
                text="ℹ️ Veritabanı Görünümü",
                fg_color="#37474f",
                text_color="#e0e0e0"
            )

        self.refresh_catalog_files_table()
        self.refresh_sessions_table()

    def refresh_catalog_files_table(self):
        """Soldaki yedeklenmiş dosyalar tablosunu veritabanından filtreleyerek doldurur."""
        pname = self.get_selected_profile_name()
        search_q = self.file_search_var.get().strip() if hasattr(self, "file_search_var") else ""
        only_ver = bool(self.only_versioned_var.get()) if hasattr(self, "only_versioned_var") else False

        self.catalog_files = VersionManager.get_catalog_files_for_profile(
            self.db, pname, search_text=search_q, only_with_versions=only_ver
        )
        self.file_row_map.clear()
        for rid in self.catalog_tree.get_children():
            self.catalog_tree.delete(rid)

        for item in self.catalog_files:
            v_cnt = item["archived_versions_count"]
            v_txt = f"⏪ {v_cnt} Sürüm" if v_cnt > 0 else "Yok"
            b_txt = f"{item['backup_events_count']} kez"
            rid = self.catalog_tree.insert(
                "",
                "end",
                values=(item["file_name"], item["relative_path"], v_txt, b_txt),
                tags=get_file_type_row_tags(item.get("file_name")),
            )
            self.file_row_map[rid] = item

        children = self.catalog_tree.get_children()
        if children:
            self.catalog_tree.selection_set(children[0])
            self.on_catalog_file_selected(None)
        else:
            self.clear_timeline_table()

    def clear_timeline_table(self):
        """Sağdaki dosya zaman çizelgesi tablosunu temizler."""
        self.timeline_row_map.clear()
        for rid in self.timeline_tree.get_children():
            self.timeline_tree.delete(rid)
        self.selected_file_title.configure(
            text="🕒 Seçili Dosyanın Yedeklenme Tarih ve Saatleri (Kayıt bulunamadı)"
        )
        self.update_diff_summary_bar()

    def on_catalog_file_selected(self, _event):
        """Soldan bir dosya seçildiğinde o dosyanın bugüne kadar yedeklendiği tüm tarih ve saatleri listeler."""
        self._prefer_usb_banner = True
        sel = self.catalog_tree.selection()
        if not sel or sel[0] not in self.file_row_map:
            self.clear_timeline_table()
            return

        f_info = self.file_row_map[sel[0]]
        pname = self.get_selected_profile_name()
        self.selected_file_title.configure(
            text=f"🕒 '{f_info['file_name']}' Dosyasının Yedeklenme Tarih ve Saatleri ({f_info['relative_path']})"
        )

        timeline = VersionManager.get_file_version_timeline(
            self.db, pname, f_info["relative_path"], f_info["target_folder"]
        )
        self.timeline_row_map.clear()
        for rid in self.timeline_tree.get_children():
            self.timeline_tree.delete(rid)

        f_tags = get_file_type_row_tags(f_info.get("file_name"))
        for entry in timeline:
            dt_disp = (entry.get("backup_at") or "").replace("T", " ")
            sz_str = MTPService.format_file_size(entry.get("size_bytes", 0))
            loc_str = entry.get("source_copy_path") or entry.get("target_file_path") or "-"
            rid = self.timeline_tree.insert(
                "",
                "end",
                values=(
                    dt_disp,
                    entry.get("status_label", ""),
                    sz_str,
                    entry.get("file_modified_at", "-"),
                    loc_str
                ),
                tags=f_tags,
            )
            self.timeline_row_map[rid] = entry
        self.update_diff_summary_bar()

    def on_timeline_row_selected(self, _event):
        """Dosya sürüm satırı seçildiğinde yan yana karşılaştırma özet çubuğunu günceller."""
        self._prefer_usb_banner = False
        self.update_diff_summary_bar()

    def refresh_sessions_table(self):
        """2. sekmedeki profil yedekleme oturumlarını (tarih ve saatleri) veritabanından doldurur."""
        pname = self.get_selected_profile_name()
        self.sessions_list = VersionManager.get_profile_backup_sessions(self.db, pname)
        self.session_row_map.clear()
        for rid in self.sessions_tree.get_children():
            self.sessions_tree.delete(rid)

        for s in self.sessions_list:
            dt_str = (s.get("started_at") or "").replace("T", " ")
            has_notes = bool((s.get("notes_md") or "").strip())
            dt_disp = f"📝 {dt_str}" if has_notes else dt_str
            cop_cnt = int(s.get("copied_files_count") or 0)
            ver_cnt = int(s.get("archived_versions_count") or 0)
            sz_str = MTPService.format_file_size(int(s.get("total_copied_bytes") or 0))
            rid = self.sessions_tree.insert(
                "",
                "end",
                values=(dt_disp, f"{cop_cnt} dosya", f"⏪ {ver_cnt} sürüm", sz_str)
            )
            self.session_row_map[rid] = s

        children = self.sessions_tree.get_children()
        if children:
            self.sessions_tree.selection_set(children[0])
            self.on_session_selected(None)
        else:
            self.session_items_map.clear()
            self._session_item_id_to_rid = {}
            for rid in self.session_items_tree.get_children():
                self.session_items_tree.delete(rid)
            if hasattr(self, "_update_session_note_banner"):
                self._update_session_note_banner(None)
            self.update_diff_summary_bar()

    def _populate_session_items_tree(self, items, dt_str, pit_mode):
        """Hesaplanan oturum dosya listesini sağdaki tabloya doldurur (Tam Ayna modunda tek özet satır gösterir)."""
        self.session_items_map.clear()
        self._session_item_id_to_rid = {}
        self._exact_snapshot_items = []
        for rid in self.session_items_tree.get_children():
            self.session_items_tree.delete(rid)

        if pit_mode == "exact_snapshot":
            self._exact_snapshot_items = list(items or [])
            total_cnt = len(self._exact_snapshot_items)
            actionable = [it for it in self._exact_snapshot_items if it.get("can_restore", True) and it.get("restore_op") != "ARCHIVE_NEW"]
            total_bytes = sum(int(it.get("size_bytes", 0) or 0) for it in actionable)
            root_dirs = set()
            for it in actionable:
                rel = (it.get("relative_path") or "").replace("/", "\\").lstrip("\\")
                root_dirs.add(rel.split("\\", 1)[0].lower() if "\\" in rel else "__root__")
            folder_info = f"{len(root_dirs)} kök klasör / proje" if root_dirs else "Kayıt yok"
            self.session_detail_title.configure(
                text=f"📸 {dt_str} Oturumu — Tam Ayna Kapsamı ({total_cnt} Dosya)"
            )
            if total_cnt > 0:
                summary_status = (
                    f"Toplam {len(actionable)} dosya ({total_cnt} kayıt) geri dönüş kapsamında — "
                    f"'Etki Önizleme & Geri Yükle' ile klasör/proje seçin"
                )
                rid = self.session_items_tree.insert(
                    "",
                    "end",
                    values=(
                        f"📸 Tam Ayna Özeti ({total_cnt} Dosya)",
                        folder_info,
                        MTPService.format_file_size(total_bytes),
                        dt_str,
                        summary_status,
                    ),
                )
                self.session_items_map[rid] = {
                    "entry_type": "SNAPSHOT_SUMMARY",
                    "can_restore": False,
                    "file_name": f"Tam Ayna Özeti ({total_cnt} Dosya)",
                }
                self.session_items_tree.selection_set((rid,))
                self.session_items_tree.focus(rid)
            if hasattr(self, "_session_diff_runner"):
                self._session_diff_runner.cancel()
            if hasattr(self, "_refresh_session_diff_totals_bar"):
                self._refresh_session_diff_totals_bar(pit_mode)
            self.update_diff_summary_bar()
            return

        self.session_detail_title.configure(
            text=f"📋 {dt_str} Oturumu — Geri Döndürülebilir Sürümler ({len(items)} Dosya)"
        )

        for it in items:
            sz_str = MTPService.format_file_size(it.get("size_bytes", 0))
            row_tags = self._get_session_item_initial_tags(it, pit_mode) if hasattr(self, "_get_session_item_initial_tags") else ()
            rid = self.session_items_tree.insert(
                "",
                "end",
                values=(
                    it.get("file_name", ""),
                    it.get("relative_path", ""),
                    sz_str,
                    it.get("file_modified_at", "-"),
                    it.get("status_label", "")
                ),
                tags=row_tags,
            )
            self.session_items_map[rid] = it
            self._session_item_id_to_rid[id(it)] = rid

        all_rows = self.session_items_tree.get_children()
        if all_rows and pit_mode != "session_processed":
            self._suppress_item_banner_reset = True
            self.session_items_tree.selection_set(all_rows)
            self.session_items_tree.focus(all_rows[0])
        self._start_session_python_diff_worker(items, pit_mode)
        self.update_diff_summary_bar()

    def _update_snapshot_scope_bar_visibility(self, pit_mode):
        """Tam Ayna kapsam onay kutusunu yalnızca 'exact_snapshot' görünüm modunda görünür yapar."""
        scope_bar = getattr(self, "snapshot_scope_bar", None)
        if scope_bar is None:
            return
        if pit_mode == "exact_snapshot":
            if not scope_bar.winfo_manager():
                si_wrap = getattr(self, "_si_wrap", None)
                if si_wrap is not None:
                    scope_bar.pack(fill="x", padx=8, pady=(0, 6), before=si_wrap)
                else:
                    scope_bar.pack(fill="x", padx=8, pady=(0, 6))
        else:
            if scope_bar.winfo_manager():
                scope_bar.pack_forget()

    def on_session_selected(self, _event):
        """Bir yedekleme oturumu (tarih ve saat) seçildiğinde o tarihe geri döndürülebilecek dosyaları listeler."""
        self._prefer_usb_banner = True
        self._session_load_seq = getattr(self, "_session_load_seq", 0) + 1
        req_seq = self._session_load_seq
        sel = self.sessions_tree.selection()
        self.session_items_map.clear()
        self._session_item_id_to_rid = {}
        self._exact_snapshot_items = []
        for rid in self.session_items_tree.get_children():
            self.session_items_tree.delete(rid)

        pit_mode = self.pit_mode_var.get() if hasattr(self, "pit_mode_var") else "exact_snapshot"
        if hasattr(self, "_update_snapshot_scope_bar_visibility"):
            self._update_snapshot_scope_bar_visibility(pit_mode)

        if not sel or sel[0] not in self.session_row_map:
            if hasattr(self, "_update_session_note_banner"):
                self._update_session_note_banner(None)
            if hasattr(self, "_refresh_session_diff_totals_bar"):
                self._refresh_session_diff_totals_bar(pit_mode)
            return

        sess = self.session_row_map[sel[0]]
        if hasattr(self, "_update_session_note_banner"):
            self._update_session_note_banner(sess)
        pname = self.get_selected_profile_name()
        dt_str = (sess.get("started_at") or "").replace("T", " ")
        include_all_folders = bool(self.snapshot_include_all_var.get()) if hasattr(self, "snapshot_include_all_var") else False

        if pit_mode == "exact_snapshot" and hasattr(self, "after") and hasattr(self, "winfo_exists"):
            if hasattr(self, "_session_diff_runner"):
                self._session_diff_runner.cancel()
            if hasattr(self, "_refresh_session_diff_totals_bar"):
                self._refresh_session_diff_totals_bar(pit_mode)
            self.session_detail_title.configure(
                text=f"⏳ {dt_str} Oturumu — Tam ayna dosyaları hesaplanıyor..."
            )
            self.update_diff_summary_bar()
            sess_id = sess["id"]

            def _load_snapshot_worker():
                try:
                    loaded = VersionManager.get_session_restore_items(
                        self.db,
                        pname,
                        sess_id,
                        mode="point_in_time",
                        include_later_new_files=True,
                        include_all_target_folders=include_all_folders,
                    )
                except Exception:
                    loaded = []

                def _apply_loaded():
                    if not self.winfo_exists() or getattr(self, "_session_load_seq", 0) != req_seq:
                        return
                    RestoreVersionDialog._populate_session_items_tree(self, loaded, dt_str, pit_mode)

                safe_after(self, 0, _apply_loaded)

            Thread(target=_load_snapshot_worker, daemon=True).start()
            return

        if pit_mode == "session_archived":
            items = VersionManager.get_session_restore_items(
                self.db, pname, sess["id"], mode="session_archived"
            )
        elif pit_mode == "session_processed":
            items = VersionManager.get_session_restore_items(
                self.db, pname, sess["id"], mode="session_processed"
            )
        else:
            items = VersionManager.get_session_restore_items(
                self.db,
                pname,
                sess["id"],
                mode="point_in_time",
                include_later_new_files=(pit_mode == "exact_snapshot"),
                include_all_target_folders=include_all_folders,
            )
        RestoreVersionDialog._populate_session_items_tree(self, items, dt_str, pit_mode)

    def on_session_item_row_selected(self, _event):
        """Oturum detay tablosunda bir satır seçildiğinde karşılaştırma özetini günceller."""
        if getattr(self, "_suppress_item_banner_reset", False):
            self._suppress_item_banner_reset = False
            return
        self._prefer_usb_banner = False
        self.update_diff_summary_bar()

    def on_restore_tab_changed(self):
        """Sekme değiştiğinde alt karşılaştırma özet çubuğunu aktif sekmeye göre yeniler."""
        self.update_diff_summary_bar()

    def _get_focused_version_entry(self):
        """Aktif sekmede odaklanılan veya seçili ilk sürüm kaydını döndürür."""
        active_tab = self.tabview.get() if hasattr(self, "tabview") else ""
        if "Dosya" in active_tab:
            foc = self.timeline_tree.focus()
            if foc and foc in self.timeline_row_map:
                return self.timeline_row_map[foc]
            sel = self.timeline_tree.selection()
            if sel and sel[0] in self.timeline_row_map:
                return self.timeline_row_map[sel[0]]
        elif "Tarih" in active_tab:
            foc = self.session_items_tree.focus()
            if foc and foc in self.session_items_map:
                return self.session_items_map[foc]
            sel = self.session_items_tree.selection()
            if sel and sel[0] in self.session_items_map:
                return self.session_items_map[sel[0]]
        return None

    def _get_selected_session_dict(self):
        """Aktif sekmede soldaki listeden seçili oturum veya dosya hedef bilgisini döndürür."""
        active_tab = self.tabview.get() if hasattr(self, "tabview") else ""
        if "Tarih" in active_tab and hasattr(self, "sessions_tree"):
            sel = self.sessions_tree.selection()
            if sel and sel[0] in self.session_row_map:
                return self.session_row_map[sel[0]]
        elif "Dosya" in active_tab and hasattr(self, "catalog_tree"):
            sel = self.catalog_tree.selection()
            if sel and sel[0] in self.file_row_map:
                f_info = self.file_row_map[sel[0]]
                return {"fallback_target_dir": f_info.get("target_folder") or ""}
        return None

    def _apply_target_usb_banner(self, session_dict):
        """Alt şeride seçili oturumun hedef USB/sürücü bilgisi ve durum rengini uygular."""
        info = build_session_target_banner(session_dict, db=self.db)
        if hasattr(self, "diff_summary_frame"):
            self.diff_summary_frame.configure(fg_color=info["bg_color"])
        self.diff_summary_label.configure(text=info["text"], text_color=info["text_color"])

    def update_diff_summary_bar(self):
        """Alt bardaki karşılaştırma özetini veya soldaki seçim için hedef USB/sürücü şeridini günceller."""
        if not hasattr(self, "diff_summary_label"):
            return
        entry = self._get_focused_version_entry()
        if not entry or entry.get("entry_type") in ("BACKUP_LOG_EVENT", "SNAPSHOT_SUMMARY"):
            self.open_diff_btn.configure(state="disabled", text="🔍 Yan Yana Karşılaştır & Önizle")
            self.open_ver_file_btn.configure(state="disabled")
            sess_dict = self._get_selected_session_dict()
            if sess_dict is not None:
                self._apply_target_usb_banner(sess_dict)
                return
            if hasattr(self, "diff_summary_frame"):
                self.diff_summary_frame.configure(fg_color="#1d2733")
            self.diff_summary_label.configure(
                text="⚖️ Güncel Sürüm vs. Seçili Eski Sürüm: Karşılaştırmak için tablodan bir sürüm satırı seçin.",
                text_color="#e0e0e0",
            )
            return

        cmp = compute_version_comparison_summary(entry, db=self.db)
        diff_btn_txt = "👁️ Dosyayı İzle" if cmp.get("is_new_only") else "🔍 Yan Yana Karşılaştır & Önizle"
        self.open_diff_btn.configure(state="normal", text=diff_btn_txt)
        self.open_ver_file_btn.configure(state="normal" if cmp["old_exists"] else "disabled")
        if getattr(self, "_prefer_usb_banner", False):
            sess_dict = self._get_selected_session_dict()
            if sess_dict is not None:
                self._apply_target_usb_banner(sess_dict)
                return
        if hasattr(self, "diff_summary_frame"):
            self.diff_summary_frame.configure(fg_color="#1d2733")
        self.diff_summary_label.configure(
            text=(
                f"🟢 Güncel: {cmp['new_size_str']} ({cmp['new_mtime_str']})  ⇄  "
                f"⏪ Seçili: {cmp['old_size_str']} ({cmp['old_mtime_str']})   |   "
                f"📏 {cmp['size_diff_txt']}   •   ⏱️ {cmp['date_diff_txt']}"
            ),
            text_color="#e0e0e0",
        )

    def open_selected_version_diff_dialog(self):
        """Seçili eski sürüm ile ana hedefteki güncel sürüm için yan yana karşılaştırma ve önizleme penceresini açar."""
        entry = self._get_focused_version_entry()
        if not entry or entry.get("entry_type") in ("BACKUP_LOG_EVENT", "SNAPSHOT_SUMMARY"):
            messagebox.showinfo(
                "Sürüm Seçilmedi",
                "Lütfen karşılaştırmak ve önizlemek için tablodan bir dosya sürümü satırı seçin.",
                parent=self
            )
            return
        VersionDiffPreviewDialog(self, entry)

    def open_selected_version_file_external(self):
        """Seçili sürüm dosyasını Windows varsayılan uygulamasıyla tek tıkla açar."""
        entry = self._get_focused_version_entry()
        if not entry or entry.get("entry_type") == "SNAPSHOT_SUMMARY":
            return
        path_str = os.path.normpath(entry.get("source_copy_path") or entry.get("target_file_path") or "")
        if not path_str or not os.path.isfile(path_str):
            messagebox.showwarning(
                "Dosya Bulunamadı",
                f"Seçili sürüm dosyası diskte bulunamadı (disk takılı olmayabilir):\n{path_str}",
                parent=self
            )
            return
        if not confirm_open_executable(path_str, parent=self):
            return
        try:
            os.startfile(path_str)
        except Exception as err:
            messagebox.showerror("Açma Hatası", f"Dosya açılamadı:\n{err}", parent=self)

    def on_restore_dest_mode_changed(self):
        """Geri yükleme hedef modu (orijinal veya başka klasör) değiştiğinde ilgili kontrolleri günceller."""
        is_custom = bool(hasattr(self, "restore_dest_mode_var") and self.restore_dest_mode_var.get() == "custom")
        if hasattr(self, "custom_restore_dir_entry"):
            self.custom_restore_dir_entry.configure(state="normal" if is_custom else "disabled")
        if hasattr(self, "protect_current_chk"):
            self.protect_current_chk.configure(state="normal")
        if is_custom and hasattr(self, "pit_mode_var") and self.pit_mode_var.get() == "safe":
            self.pit_mode_var.set("exact_snapshot")
            self.on_session_selected(None)

    def browse_custom_restore_dir(self):
        """Farklı konuma geri yükleme için hedef klasör seçtirir ve modu otomatik özel konuma geçirir."""
        cur_dir = self.custom_restore_dir_entry.get().strip() if hasattr(self, "custom_restore_dir_entry") else ""
        chosen = filedialog.askdirectory(
            title="Seçili Sürümlerin Çıkarılacağı Klasörü Seçin",
            initialdir=cur_dir if cur_dir and os.path.isdir(cur_dir) else None,
            parent=self
        )
        if not chosen:
            return
        if hasattr(self, "restore_dest_mode_var"):
            self.restore_dest_mode_var.set("custom")
        self.on_restore_dest_mode_changed()
        if hasattr(self, "custom_restore_dir_entry"):
            self.custom_restore_dir_entry.delete(0, "end")
            self.custom_restore_dir_entry.insert(0, os.path.normpath(chosen))

    def select_all_session_items(self):
        """Oturum detay tablosundaki tüm dosyaları seçer."""
        rows = self.session_items_tree.get_children()
        if rows:
            self.session_items_tree.selection_set(rows)

    def fill_cutoff_from_selection(self):
        """Seçili olan sürüm veya yedekleme oturumu satırındaki tarih-saati silme kutusuna otomatik yazar."""
        active_tab = self.tabview.get()
        dt_val = ""
        if "Dosya" in active_tab:
            sel = self.timeline_tree.selection()
            if sel and sel[0] in self.timeline_row_map:
                dt_val = (self.timeline_row_map[sel[0]].get("backup_at") or "").replace("T", " ")
        elif "Tarih" in active_tab:
            sel = self.sessions_tree.selection()
            if sel and sel[0] in self.session_row_map:
                dt_val = (self.session_row_map[sel[0]].get("started_at") or "").replace("T", " ")

        if not dt_val:
            messagebox.showinfo(
                "Tarih Seçilmedi",
                "Lütfen önce tablodan bir yedekleme oturumu veya dosya sürümü satırı seçin.",
                parent=self
            )
            return

        self.cutoff_date_entry.delete(0, "end")
        self.cutoff_date_entry.insert(0, dt_val[:16])
