import os
import re
import webbrowser
from pathlib import Path
from fnmatch import fnmatchcase
# from tkinter import filedialog, messagebox
from tkinter import messagebox
import customtkinter as ctk
from ib_core.ib_format_utils import sort_file_list_items
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_icons import IconProvider
from ib_core.ib_logger import get_log_file_path, get_logger
from ib_ui.dialogs.ib_profile_dialog import ProfileDialog
from ib_ui.dialogs.ib_profile_selection_bridge import open_profile_dialog_for_selected_items, resolve_selected_folder_for_profile
from ib_ui.reports.ib_report_dialog import ReportsDialog
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
from ib_ui.dialogs.ib_shortcuts_dialog import ShortcutsDialog
from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
from ib_ui.explorer.ib_breadcrumb_bar import render_breadcrumb_bar
from ib_ui.explorer.ib_theme import APP_TITLE, __version__, apply_theme_to_app, get_color
from ib_ui.explorer.ib_menu_actions_mixin import MobileExplorerMenuActionsMixin
from ib_ui.explorer.ib_usb_actions_mixin import MobileExplorerUsbMixin
from ib_ui.explorer.ib_wide_preview_mixin import MobileExplorerWidePreviewMixin
from ib_core.ib_version_manager import VersionManager

MANUAL_PROFILE_LABEL = "-- Anlık Seçim Modu (Manuel) --"


class MobileExplorerActionsMixin(MobileExplorerMenuActionsMixin, MobileExplorerUsbMixin, MobileExplorerWidePreviewMixin):
    """Ana ekranın profil, hedef dizin, maskeli seçim ve tablo sıralama etkileşimlerini yöneten Mixin sınıfı."""

    def load_saved_state(self):
        """Veritabanındaki son seçili profili, temayı, tablo font boyutunu, yer imi çubuğunu ve gezinti sekmelerini arayüze yükler."""
        from ib_ui.explorer.ib_file_type_colors import load_and_apply_file_type_rules
        from ib_ui.explorer.ib_table_style import load_and_apply_table_font_size
        load_and_apply_table_font_size(self.db)
        load_and_apply_file_type_rules(self.db)
        saved_theme = self.db.get_setting("ui_theme", "dark")
        self.apply_ui_theme(saved_theme, save=False)

        self.refresh_profiles_combo(show_warning=False)

        show_bm = self.db.get_setting("show_bookmarks_bar", "1") == "1"
        if hasattr(self, "show_bookmarks_var"):
            self.show_bookmarks_var.set(show_bm)
            self.toggle_bookmarks_bar()

        if hasattr(self, "tabs_bar"):
            self.tabs_bar.load_saved_tabs()

        if hasattr(self, "preview_pane") and hasattr(self.preview_pane, "reload_saved_widths"):
            self.preview_pane.reload_saved_widths()

        self._init_menu_manager_state()
        self.double_click_own_viewer_enabled = (
            self.db.get_setting("double_click_open_own_viewer", "0") == "1"
        )

        if hasattr(self, "restore_media_session_on_startup"):
            self.after(200, self.restore_media_session_on_startup)

    def apply_ui_theme(self, theme_key, save=True):
        """Seçilen temayı (dark, light, nord, dracula) canlı uygular ve isteğe bağlı veritabanına kaydeder."""
        theme = apply_theme_to_app(self, theme_key)
        if hasattr(self, "theme_var"):
            self.theme_var.set(theme["key"])
        adv_dlg = getattr(self, "_adv_search_dialog", None)
        if adv_dlg is not None and adv_dlg.winfo_exists():
            adv_dlg.apply_theme(theme["key"])
        media_ind = getattr(self, "_media_indicator", None)
        if media_ind is not None:
            media_ind.apply_theme(theme["key"])
        media_dlg = getattr(self, "_media_player_dialog", None)
        if media_dlg is not None:
            try:
                if media_dlg.winfo_exists():
                    media_dlg.apply_theme(theme["key"])
            except Exception:
                pass
        if save and hasattr(self, "db"):
            self.db.set_setting("ui_theme", theme["key"])
            if hasattr(self, "set_status_text"):
                self.set_status_text(f"🎨 Tema değiştirildi: {theme['label']}")

    def open_python_editor_dialog(self):
        """Boş bir Python editör penceresini düzenleme modunda açar."""
        from ib_editor.ib_py_editor_dialog import PyEditorDialog
        dlg = PyEditorDialog(self, file_path="", read_only=False)
        dlg.toggle_console_panel(show=True)
        return dlg

    def open_markdown_editor_dialog(self):
        """Boş bir Markdown editör penceresini düzenleme modunda açar."""
        from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
        return MarkdownViewerDialog(self, file_path="", read_only=False)

    def open_json_editor_dialog(self):
        """Boş bir JSON editör penceresini düzenleme modunda açar."""
        from ib_ui.viewers.ib_json_viewer_dialog import JsonViewerDialog
        return JsonViewerDialog(self, file_path="", read_only=False)

    def open_html_editor_dialog(self):
        """Boş bir HTML editör penceresini iki bölmeli düzenleme modunda açar."""
        from ib_editor.ib_html_editor_dialog import HtmlEditorDialog
        return HtmlEditorDialog(self, file_path="", read_only=False)

    def open_advanced_search_dialog(self):
        """Disk ve USB ortamları için bağımsız Gelişmiş Arama penceresini açar veya öne getirir."""
        existing = getattr(self, "_adv_search_dialog", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except Exception:
                pass
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog
        dlg = AdvancedSearchDialog(self)
        self._adv_search_dialog = dlg
        return dlg

    def refresh_profiles_combo(self, select_profile_name=None, show_warning=True):
        """Yedekleme profilleri açılır listesini SQLite veritabanından günceller."""
        profiles = self.db.get_all_profiles()
        values = [MANUAL_PROFILE_LABEL]
        selected_label = MANUAL_PROFILE_LABEL

        target_name = select_profile_name if select_profile_name is not None else self.db.get_setting("last_selected_profile", "")
        for p in profiles:
            label = f"{p['name']} ({len(p['rules'])} Kural)"
            values.append(label)
            if target_name and p["name"].lower() == target_name.lower():
                selected_label = label

        self.profile_combo.configure(values=values)
        self.profile_var.set(selected_label)
        self.on_profile_changed(selected_label, show_warning=show_warning)

    def get_active_profile_object(self):
        """ComboBox'ta seçili olan profili döndürür; Anlık Seçim Modu ise None döndürür."""
        choice = self.profile_var.get().strip()
        if not choice or choice == MANUAL_PROFILE_LABEL:
            return None
        prof_name = choice.rsplit(" (", 1)[0].strip() if " (" in choice else choice
        return self.db.get_profile_by_name(prof_name)

    def update_deleted_badge_visibility(self, prof=None, force_show=False):
        """Silinen sürüm koruması açık profilde veya silinen dosya bulunduğunda 5. rozeti gösterir, aksi halde gizler."""
        badge = getattr(self, "badge_deleted", None)
        if badge is None:
            return
        if prof is None and not force_show and hasattr(self, "get_active_profile_object"):
            prof = self.get_active_profile_object()
        opts = prof.get("options", {}) if isinstance(prof, dict) and isinstance(prof.get("options"), dict) else {}
        show = bool(force_show or (opts.get("versioning_enabled", True) and opts.get("version_protect_deleted", False)))
        if show:
            if not badge.winfo_manager():
                pbar = getattr(self, "analysis_progress_bar", None)
                if pbar is not None and pbar.master is badge.master:
                    badge.pack(side="left", padx=(0, 8), before=pbar)
                else:
                    badge.pack(side="left", padx=(0, 8))
        else:
            if badge.winfo_manager():
                badge.pack_forget()

    def on_profile_changed(self, choice, show_warning=True):
        """Kullanıcı üst bardan profil değiştirdiğinde ilgili cihazı seçer, bağlı değilse yerel diske geçip analizi kapatır."""
        self.invalidate_analysis()
        prof = self.get_active_profile_object()
        self.update_deleted_badge_visibility(prof)
        if prof is None:
            self.db.set_setting("last_selected_profile", "")
            if hasattr(self, "analyze_btn") and not self.is_analyzing:
                self.analyze_btn.configure(state="normal")
        else:
            self.db.set_setting("last_selected_profile", prof["name"])
            device_ok = self.ensure_profile_device_selected(prof)
            rules = prof.get("rules", [])
            p_dtype = prof.get("device_type") or "MTP"
            p_dname = (prof.get("device_name") or "").strip()
            if device_ok:
                usb_ok, active_targets, remapped_notes = self._evaluate_profile_usb_for_selection(prof, show_warning=show_warning)
                if not usb_ok:
                    return
                offline_drives = self.get_offline_target_drives(active_targets)
                if offline_drives:
                    drives_str = ", ".join(offline_drives)
                    if hasattr(self, "analyze_btn"):
                        self.analyze_btn.configure(state="disabled")
                    self.set_status_text(f"⚠️ '{prof['name']}' profilinin hedef diski/USB'si ({drives_str}) takılı değil")
                    if show_warning:
                        messagebox.showwarning(
                            "Hedef Disk / USB Takılı Değil",
                            f"'{prof['name']}' profilindeki hedef sürücü ({drives_str}) şu anda bilgisayara takılı değil.\n\n"
                            "Analiz işlemi devre dışı bırakıldı. Lütfen ilgili USB belleği / diski takın.",
                            parent=self
                        )
                else:
                    if hasattr(self, "analyze_btn") and not self.is_analyzing:
                        self.analyze_btn.configure(state="normal")
                    remap_suffix = f" • USB eşleşti: {', '.join(remapped_notes)}" if remapped_notes else ""
                    self.set_status_text(f"✅ Profil: {prof['name']} ({len(rules)} kural){remap_suffix}")
            else:
                if hasattr(self, "analyze_btn"):
                    self.analyze_btn.configure(state="disabled")
                missing_label = p_dname or p_dtype
                self.set_status_text(f"⚠️ '{prof['name']}' profilinin cihazı ({missing_label}) bağlı değil")
                if show_warning:
                    messagebox.showwarning(
                        "Cihaz Bağlı Değil",
                        f"'{prof['name']}' profilindeki kaynak cihaz ({missing_label}) şu anda bağlı değil.\n\n"
                        "Cihaz seçimi yerel diske alındı ve analiz işlemi devre dışı bırakıldı.",
                        parent=self
                    )

    def ensure_profile_device_selected(self, prof):
        """Profilde kayıtlı cihazı (USB ise donanım kimliğiyle) seçer; bağlı değilse yerel diske geçip False döndürür."""
        device_list = getattr(self, "device_list", None) or []
        if not device_list:
            return False
        target_dev = self._match_profile_device_by_usb_or_name(prof, device_list)

        if target_dev is not None:
            current_name = self.current_device["name"] if self.current_device else ""
            current_type = self.current_device.get("type", "") if self.current_device else ""
            if current_name.lower() != target_dev["name"].lower() or current_type != target_dev["type"]:
                combo_label = f"[{target_dev['type']}] {target_dev['name']}"
                self.drive_combo.set(combo_label)
                self.on_device_selected(combo_label)
            return True

        local_disk = next((d for d in device_list if d.get("type") == "DISK"), None)
        if local_disk is not None:
            current_name = self.current_device["name"] if self.current_device else ""
            current_type = self.current_device.get("type", "") if self.current_device else ""
            if current_name.lower() != local_disk["name"].lower() or current_type != "DISK":
                combo_label = f"[{local_disk['type']}] {local_disk['name']}"
                self.drive_combo.set(combo_label)
                self.on_device_selected(combo_label)
        return False

    @staticmethod
    def get_offline_target_drives(target_paths):
        """Verilen hedef dizinler arasında sürücüsü bilgisayara takılı olmayan benzersiz sürücü harflerini döndürür."""
        offline = []
        seen = set()
        for raw_path in (target_paths or []):
            txt = (raw_path or "").strip()
            if not txt:
                continue
            norm = os.path.normpath(txt)
            drive, _ = os.path.splitdrive(norm)
            if not drive:
                continue
            key = drive.upper()
            if key in seen:
                continue
            seen.add(key)
            if not VersionManager.check_target_drive_online(norm):
                offline.append(key)
        return offline

    def ensure_target_drives_online(self, target_paths, show_warning=True):
        """Hedef sürücülerden herhangi biri takılı değilse uyarı gösterir ve False döndürür."""
        offline_drives = self.get_offline_target_drives(target_paths)
        if not offline_drives:
            return True
        drives_str = ", ".join(offline_drives)
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"⚠️ Hedef disk/USB takılı değil: {drives_str}")
        if show_warning:
            messagebox.showwarning(
                "Hedef Disk / USB Takılı Değil",
                f"Hedef konumun bulunduğu sürücü ({drives_str}) şu anda bilgisayara takılı değil veya erişilemiyor.\n\n"
                "Lütfen ilgili USB belleği / harici diski taktıktan sonra tekrar deneyin.",
                parent=self
            )
        return False

    def open_reports_dialog(self):
        """Üst menüdeki 'Genel -> Rapor' seçeneği tıklandığında kapsamlı raporlama penceresini açar."""
        ReportsDialog(parent=self, db=self.db)

    def open_restore_dialog(self, initial_file_filter=""):
        """Yedeklenen profillerin ve dosyaların sürüm geçmişini listeleyen Geri Dön penceresini açar."""
        prof = self.get_active_profile_object()
        prof_name = prof["name"] if prof else ""
        RestoreVersionDialog(
            parent=self,
            db=self.db,
            initial_profile_name=prof_name,
            initial_file_filter=initial_file_filter
        )

    def open_selected_file_versions(self):
        """Sağ listede seçili olan dosya veya klasör adıyla Geri Dön / Versiyon Geçmişi penceresini açar."""
        sel_items = self.get_selected_right_panel_items()
        initial_q = sel_items[0].get("name", "") if sel_items else ""
        self.open_restore_dialog(initial_file_filter=initial_q)

    def open_new_profile_dialog(self):
        """Yeni yedekleme profili oluşturma penceresini açar."""
        ProfileDialog(
            parent=self,
            db=self.db,
            existing_profile=None,
            initial_source_parts=None,
            initial_target_dir="",
            on_saved_callback=lambda saved_name: self.refresh_profiles_combo(select_profile_name=saved_name)
        )

    def open_edit_profile_dialog(self):
        """Seçili yedekleme profilini düzenleme penceresini açar."""
        prof = self.get_active_profile_object()
        if not prof:
            messagebox.showinfo(
                "Bilgi",
                "Düzenlemek için lütfen sağ üstteki 'Profil' listesinden kayıtlı bir profil seçin veya sağ tıklayıp 'Yeni Yedekleme Profili...' seçeneğini kullanın."
            )
            return
        ProfileDialog(
            parent=self,
            db=self.db,
            existing_profile=prof,
            on_saved_callback=lambda saved_name: self.refresh_profiles_combo(select_profile_name=saved_name)
        )

    def delete_current_profile(self):
        """Seçili olan yedekleme profilini onay alarak veritabanından siler."""
        prof = self.get_active_profile_object()
        if not prof:
            messagebox.showinfo("Bilgi", "Silmek için önce kayıtlı bir yedekleme profili seçin.")
            return
        ans = messagebox.askyesno(
            "Profili Sil",
            f"'{prof['name']}' profilini ve içindeki {len(prof['rules'])} kuralı silmek istediğinize emin misiniz?"
        )
        if ans:
            self.db.delete_profile(prof["name"])
            self.refresh_profiles_combo(select_profile_name="")

    def add_selected_folder_to_profile(self, override_parts=None):
        """Gezginde veya sanal arama sekmesinde seçili olan klasörü mevcut veya yeni bir profile kural olarak ekler."""
        src_parts = resolve_selected_folder_for_profile(self, override_parts=override_parts)
        if not src_parts:
            messagebox.showwarning("Uyarı", "Lütfen önce bir klasör seçin.", parent=self)
            return

        prof = self.get_active_profile_object()
        ProfileDialog(
            parent=self,
            db=self.db,
            existing_profile=prof,
            initial_source_parts=src_parts,
            initial_target_dir=self.db.get_setting("last_target_dir", ""),
            on_saved_callback=lambda saved_name: self.refresh_profiles_combo(select_profile_name=saved_name)
        )

    def add_selected_items_to_profile(self):
        """Sağ listede seçili olan dosya veya klasörleri klasör bazlı kurallarla profile ekler."""
        open_profile_dialog_for_selected_items(self, self.get_selected_right_panel_items(), dialog_parent=self)

    def open_column_mask_dialog(self, col_id):
        """Sağ listedeki bir sütun başlığına sağ tıklandığında o sütuna göre maskeli seçim penceresini açar."""
        col_map = {
            "#0": ("name", "İsim", "Örn: a*.jpg; *.mp4"),
            "#1": ("type", "Tür", "Örn: Resim; Video"),
            "#2": ("size", "Boyut", "Örn: *MB; 4*"),
            "#3": ("date", "Tarih", "Örn: 2022-04*; *2026*")
        }
        if col_id not in col_map:
            return
        field_key, col_title, hint_text = col_map[col_id]
        dlg = ctk.CTkToplevel(self)
        dlg.title(f"🔎 Maskeli Seçim — {col_title}")
        dlg.geometry("430x165")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()
        ctk.CTkLabel(
            dlg, text=f"'{col_title}' sütununda seçilecek maskeyi girin (; ile çoklu):",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(padx=16, pady=(14, 6), anchor="w")
        mask_entry = ctk.CTkEntry(dlg, placeholder_text=hint_text, height=34, font=ctk.CTkFont(size=13))
        mask_entry.pack(fill="x", padx=16, pady=4)
        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(10, 10))
        on_ok = lambda e=None: (self.apply_column_mask_selection(field_key, col_title, mask_entry.get()), dlg.destroy())
        mask_entry.bind("<Return>", on_ok)
        ctk.CTkButton(btn_row, text="☑️ Uyanları Seç", width=140, fg_color="#1f538d", command=on_ok).pack(side="right", padx=(6, 0))
        ctk.CTkButton(btn_row, text="İptal", width=90, fg_color="#455a64", command=dlg.destroy).pack(side="right")
        dlg.after(80, mask_entry.focus_set)

    def apply_column_mask_selection(self, field_key, col_title, mask_str):
        """Girilen maske desenine göre sağ listedeki ilgili sütunda eşleşen kayıtları seçili hale getirir."""
        patterns = [p.strip().lower() for p in re.split(r'[;,]', str(mask_str or "")) if p.strip()]
        if not patterns:
            return
        matched_ids = []
        for row_id in self.file_list.get_children():
            item_info = self.current_items_data.get(row_id, {})
            if item_info.get("is_parent_nav"):
                continue
            val = str(item_info.get(field_key, "")).strip().lower()
            if any(fnmatchcase(val, pat if ("*" in pat or "?" in pat) else f"*{pat}*") for pat in patterns):
                matched_ids.append(row_id)
        if matched_ids:
            self.file_list.selection_set(matched_ids)
            self.file_list.see(matched_ids[0])
            self.invalidate_analysis()
            self.update_selected_count_label()
            self.set_status_text(f"✅ {len(matched_ids)} öğe seçildi ({col_title})")
        else:
            self.file_list.selection_remove(self.file_list.selection())
            self.invalidate_analysis()
            self.update_selected_count_label()
            messagebox.showinfo("Eşleşme Yok", f"'{col_title}' sütununda '{mask_str}' maskesine uyan kayıt bulunamadı.")

    def update_selected_count_label(self):
        """Sağ listede seçili gerçek öğe sayısını, toplam öğe sayısını ve seçilenlerin boyutunu etikette günceller."""
        if hasattr(self, "selected_count_label"):
            selected_ids = [
                rid for rid in self.file_list.selection()
                if not self.current_items_data.get(rid, {}).get("is_parent_nav")
            ]
            sel_count = len(selected_ids)
            total_count = sum(
                1 for rid in self.file_list.get_children()
                if not self.current_items_data.get(rid, {}).get("is_parent_nav")
            )
            total_bytes = sum(
                self.current_items_data.get(rid, {}).get("size_bytes", 0)
                for rid in selected_ids
            )
            size_str = MTPService.format_file_size(total_bytes)
            self.selected_count_label.configure(
                text=f"Seçilen: {sel_count} / {total_count} ({size_str})"
            )

    def set_content_path_label(self, path_str):
        """Sağ panelin üstündeki klasör içerik yolunu kaydeder ve tıklanabilir breadcrumb çubuğunu günceller."""
        self.full_content_path_text = str(path_str or "").strip()
        self.refresh_content_path_label()
        if hasattr(self, "tabs_bar"):
            self.tabs_bar.sync_active_tab()

    def refresh_content_path_label(self):
        """Klasör yolunu DPI uyumlu akıllı kısaltma ve tıklanabilir '...' açılır menüsüyle çubuğa çizer."""
        render_breadcrumb_bar(self)

    def show_full_content_path_dialog(self, event=None):
        """İçerik başlığına tıklandığında klasörün tam yolunu bir diyalog penceresinde gösterir."""
        path_arrow = getattr(self, "full_content_path_text", "") or " → ".join(getattr(self, "current_folder_parts", []))
        path_slash = "\\".join(getattr(self, "current_folder_parts", []))
        if not path_arrow:
            return
        messagebox.showinfo(
            "Tam Klasör Yolu",
            f"📂 Klasör Hiyerarşisi:\n{path_arrow}\n\n🔗 Tam Yol:\n{path_slash}"
        )

    def sort_file_list_by_column(self, col_key):
        """Sağdaki dosya listesini tıklanan sütun başlığına göre artan veya azalan sırada yeniden sıralar (Tür sütununda kategori içi uzantı ve ada göre)."""
        if not self.current_items_data:
            return
        if getattr(self, "sort_col_key", None) == col_key:
            self.sort_reverse = not getattr(self, "sort_reverse", False)
        else:
            self.sort_col_key = col_key
            self.sort_reverse = col_key in ("size", "date")

        selected_names = {
            (self.current_items_data[rid]["name"], self.current_items_data[rid]["is_folder"])
            for rid in self.file_list.selection()
            if rid in self.current_items_data
        }
        all_values = list(self.current_items_data.values())
        parent_nav_items = [x for x in all_values if x.get("is_parent_nav")]
        items = [x for x in all_values if not x.get("is_parent_nav")]
        sort_file_list_items(items, col_key, reverse=self.sort_reverse)
        ordered_items = parent_nav_items + items

        self.current_items_data.clear()
        for row_id in self.file_list.get_children():
            self.file_list.delete(row_id)

        new_sel = []
        for item in ordered_items:
            row_id = self._insert_file_list_row(item)
            if (item["name"], item["is_folder"]) in selected_names:
                new_sel.append(row_id)

        if new_sel:
            self.file_list.selection_set(new_sel)

        titles = {"name": ("#0", "İsim"), "type": ("type", "Tür"), "size": ("size", "Boyut"), "date": ("date", "Tarih")}
        arrow = " ▼" if self.sort_reverse else " ▲"
        for k, (cid, base_lbl) in titles.items():
            self.file_list.heading(cid, text=f"{base_lbl}{arrow}" if k == col_key else base_lbl)
        self.update_selected_count_label()

    def open_shortcuts_dialog(self):
        """Klavye kısayolları ve etkileşim rehberi penceresini açar (F1)."""
        ShortcutsDialog(self)

    def open_detailed_help_html(self):
        """Kapsamlı kullanım kılavuzu HTML dosyasını (ib_detay_yardim.html) varsayılan internet tarayıcısında açar."""
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        help_path = os.path.join(base_dir, "ib_detay_yardim.html")
        if not os.path.isfile(help_path):
            messagebox.showwarning(
                "Yardım Dosyası Bulunamadı",
                f"Detay yardım dosyası bulunamadı:\n{help_path}",
                parent=self
            )
            return
        try:
            webbrowser.open(Path(help_path).as_uri())
        except Exception:
            os.startfile(help_path)

    def open_app_log_file(self):
        """Uygulamanın teknik hata günlüğü dosyasını (ib_app.log) varsayılan metin düzenleyicide açar."""
        logger = get_logger()
        log_path = get_log_file_path()
        if not os.path.isfile(log_path):
            logger.info("Hata günlüğü kullanıcı tarafından açıldı.")
        try:
            os.startfile(log_path)
        except Exception as exc:
            messagebox.showerror("Günlük Açılamadı", f"Log dosyası açılamadı:\n{log_path}\n\n{exc}", parent=self)

    def show_about_dialog(self):
        """Program hakkında kısa bilgi penceresini gösterir."""
        messagebox.showinfo(
            "Program Hakkında",
            f"{APP_TITLE}\n\n"
            "• (c) Aralık 2026 - Dr. Mustafa Afyonluoğlu\n"
            "• Ankara - TÜRKİYE",
            parent=self
        )

    # def export_profiles_json_action(self):
    #     """Kayıtlı yedekleme profillerini kullanıcının seçtiği JSON dosyasına dışa aktarır."""
    #     out_path = filedialog.asksaveasfilename(
    #         title="Yedekleme Profillerini Dışa Aktar",
    #         defaultextension=".json",
    #         initialfile="ib_profiller.json",
    #         filetypes=[("JSON Dosyası", "*.json")],
    #         parent=self,
    #     )
    #     if not out_path:
    #         return
    #     try:
    #         count = self.db.export_profiles_to_json(out_path)
    #         messagebox.showinfo("Dışa Aktarım Tamamlandı", f"✅ {count} profil başarıyla dışa aktarıldı:\n{out_path}", parent=self)
    #     except Exception as exc:
    #         messagebox.showerror("Dışa Aktarım Hatası", f"Profiller dışa aktarılamadı:\n{exc}", parent=self)

    # def import_profiles_json_action(self):
    #     """JSON dosyasındaki yedekleme profillerini onay alarak veritabanına içe aktarır."""
    #     in_path = filedialog.askopenfilename(
    #         title="Yedekleme Profillerini İçe Aktar",
    #         filetypes=[("JSON Dosyası", "*.json")],
    #         parent=self,
    #     )
    #     if not in_path:
    #         return
    #     overwrite = messagebox.askyesno(
    #         "Çakışma Politikası",
    #         "Aynı ada sahip mevcut profiller varsa JSON dosyasındaki ayarlarla güncellensin mi?\n\n"
    #         "(Hayır derseniz mevcut profiller korunup yalnızca yeni profiller eklenir.)",
    #         parent=self,
    #     )
    #     try:
    #         from ib_core.ib_template_engine import inspect_profiles_json_python_rules
    #         py_rule_profiles = inspect_profiles_json_python_rules(in_path)
    #         allow_py = True
    #         if py_rule_profiles:
    #             listed = "\n".join(f"• {p}" for p in py_rule_profiles[:8])
    #             allow_py = bool(messagebox.askyesno(
    #                 "Güvenlik Uyarısı — Python Hedef Kuralı",
    #                 "İçe aktarılan JSON dosyasında dinamik Python kuralı içeren profiller bulundu:\n\n"
    #                 f"{listed}\n\n"
    #                 "Bu profillerin Python kurallarını etkin tutmak istiyor musunuz?\n"
    #                 "(Hayır derseniz profiller güvenli olarak Python kuralları devre dışı bırakılarak aktarılır.)",
    #                 icon="warning",
    #                 parent=self,
    #             ))
    #         imported, skipped = self.db.import_profiles_from_json(
    #             in_path, overwrite=overwrite, allow_python_rules=allow_py
    #         )
    #         self.refresh_profiles_combo(show_warning=False)
    #         messagebox.showinfo(
    #             "İçe Aktarım Tamamlandı",
    #             f"✅ İçe aktarılan profil: {imported}\n⚪ Atlanan profil: {skipped}",
    #             parent=self,
    #         )
    #     except Exception as exc:
    #         messagebox.showerror("İçe Aktarım Hatası", f"Profiller içe aktarılamadı:\n{exc}", parent=self)

    def toggle_bookmarks_bar(self):
        """Hızlı Yer İmleri çubuğunu gösterir veya gizler ve tercihi kaydeder."""
        if hasattr(self, "db") and hasattr(self, "show_bookmarks_var"):
            self.db.set_setting("show_bookmarks_bar", "1" if self.show_bookmarks_var.get() else "0")
        if getattr(self, "_wide_preview_active", False):
            if getattr(self, "_wide_preview_prev_state", None) is not None and hasattr(self, "show_bookmarks_var"):
                self._wide_preview_prev_state["bookmarks_visible"] = bool(self.show_bookmarks_var.get())
            return
        if hasattr(self, "bookmarks_bar"):
            if self.show_bookmarks_var.get():
                self.bookmarks_bar.pack(fill="x", padx=6, pady=(0, 4), before=self.explorer_frame)
            else:
                self.bookmarks_bar.pack_forget()
        if hasattr(self, "sync_media_indicator_placement"):
            self.sync_media_indicator_placement()

    def _toggle_preview_shortcut(self, event=None):
        """Ctrl+Q kısayolu ile ön izleme onay değişkenini tersine çevirip paneli açar/kapatır."""
        if event is not None and (getattr(event, "state", 0) & 0x0001):
            return None
        if getattr(self, "_wide_preview_active", False):
            if getattr(self, "_wide_preview_prev_state", None) is not None:
                self._wide_preview_prev_state["preview_open"] = False
            self.toggle_wide_preview_mode(force_state=False)
            return "break"
        if hasattr(self, "show_preview_var"):
            self.show_preview_var.set(not self.show_preview_var.get())
            self.toggle_preview_pane()
        return "break"

    def toggle_preview_pane(self):
        """Sağ kenardaki Hızlı Ön İzleme bölmesini açar veya kapatır (Ctrl+Q)."""
        is_open = bool(getattr(self, "show_preview_var", None) and self.show_preview_var.get())
        if getattr(self, "_wide_preview_active", False) and not is_open:
            if getattr(self, "_wide_preview_prev_state", None) is not None:
                self._wide_preview_prev_state["preview_open"] = False
            self.toggle_wide_preview_mode(force_state=False)
            return
        if hasattr(self, "preview_toggle_btn"):
            self.preview_toggle_btn.configure(fg_color="#1f538d" if is_open else "#37474f")
        if hasattr(self, "preview_pane"):
            if is_open:
                if hasattr(self.preview_pane, "set_wide_mode") and not getattr(self, "_wide_preview_active", False):
                    self.preview_pane.set_wide_mode(False)
                self.preview_pane.pack(side="right", fill="y", padx=(5, 0), before=self.file_list_frame)
                self.after(30, self.preview_pane.update_preview_now)
                if hasattr(self, "file_list"):
                    self.file_list.focus_set()
                    self.after(20, self.file_list.focus_set)
            else:
                self.preview_pane.pack_forget()

    def open_analysis_category_dialog(self, category_key):
        """Alt bardaki Yeni, Güncellenen, Atlanan veya Filtrelenen rozetine tıklandığında dosya listesini açar."""
        summary = getattr(self, "last_analysis_summary", None)
        if not summary:
            messagebox.showinfo("Bilgi", "Listeyi görmek için önce 'Analiz Et' düğmesine basın.", parent=self)
            return

        if category_key == "NEW":
            items = [t for t in summary.get("tasks", []) if t.get("action") == "NEW"]
            title = "🟢 Yeni Dosyalar"
        elif category_key == "UPDATED":
            items = [t for t in summary.get("tasks", []) if t.get("action") == "UPDATED"]
            title = "🟡 Güncellenen Dosyalar"
        elif category_key == "SKIPPED":
            items = summary.get("skipped_items", [])
            title = "⚪ Atlanan Dosyalar"
        elif category_key == "DELETED":
            items = [t for t in summary.get("tasks", []) if t.get("action") == "DELETED"]
            title = "🗑️ Silinen Dosyalar (_ib_versions Arşivine Taşınacak)"
        else:
            items = summary.get("excluded_items", [])
            title = "🚫 Filtrelenen Öğeler"

        AnalysisCategoryDialog(
            self,
            title=title,
            items=items,
            category_key=category_key,
            on_selection_changed=getattr(self, "_refresh_analysis_selection_counts", None)
        )

