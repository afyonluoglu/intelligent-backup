import os
import time
from threading import Thread
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pythoncom
import win32com.client

from ib_db.ib_database import BackupDatabase
from ib_core.ib_mtp_service import MTPService, com_shell
from ib_core.ib_backup_engine import BackupAnalyzer
from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog
from ib_ui.reports.ib_properties_dialog import FolderPropertiesDialog
from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin
from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
from ib_ui.explorer.ib_file_operations import MobileExplorerFileOpsMixin
from ib_core.ib_cli_runner import launch_application
from ib_editor.ib_py_menu_mixin import open_python_item_in_editor
from ib_ui.viewers.ib_md_menu_mixin import open_markdown_item_in_editor
from ib_ui.viewers.ib_json_viewer_dialog import open_json_item_in_editor
from ib_ui.viewers.ib_docx_viewer_dialog import open_docx_item_in_viewer
from ib_core.ib_safety_utils import (
    check_disk_space_for_tasks,
    cleanup_session_preview_dir,
    is_circular_backup_path,
)
from ib_ui.explorer.ib_theme import APP_TITLE


class MobileFileExplorer(ctk.CTk, MobileExplorerUIMixin, MobileExplorerBrowserMixin, MobileExplorerFileOpsMixin):
    """Mobil cihazları (MTP) ve yerel diskleri görüntüleyen, analiz eden ve yedekleyen ana uygulama sınıfı."""

    def __init__(self):
        """Uygulama penceresini, veritabanı bağlantısını ve tüm arayüz bileşenlerini başlatır."""
        super().__init__()

        self.title(APP_TITLE)
        self.geometry("1300x860+200+50")
        self.minsize(1200, 740)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Veritabanı ve durum değişkenleri
        self.db = BackupDatabase()
        self.shell = None
        self.current_device = None
        self.device_list = []
        self.current_folder_object = None
        self.current_folder_parts = []
        self.current_items_data = {}
        self.current_folder_all_items = []
        self.nav_history = []
        self.nav_history_idx = -1
        self._navigating_history = False
        self._pending_focus_folder_name = None
        self.last_analysis_summary = None
        self.is_analyzing = False
        self.cancel_analysis_requested = False
        self.last_ui_progress_time = 0.0

        self.build_main_ui()
        self.create_context_menu()
        self.protocol("WM_DELETE_WINDOW", self.on_app_close)
        self.refresh_drives()
        self.load_saved_state()

    def on_app_close(self):
        """Ana pencere kapatılırken aktif analiz veya arka plan işlemi varsa onay alır ve geçici önizlemeleri temizler."""
        has_active_work = bool(self.is_analyzing or getattr(self, "_active_bg_ops", 0) > 0)
        if has_active_work:
            if not messagebox.askyesno(
                "Aktif İşlem Devam Ediyor",
                "Arka planda devam eden bir analiz veya dosya işlemi bulunuyor.\n\n"
                "Uygulamayı şimdi kapatmak istediğinize emin misiniz?",
                icon="warning",
                parent=self,
            ):
                return
        self.cancel_analysis_requested = True
        cleanup_session_preview_dir()
        self.destroy()

    def show_context_menu(self, event):
        """Sağ tıklama menüsünü aktif moda göre dinamik olarak günceller veya sütun başlığında maskeli seçim açar."""
        if self.file_list.identify_region(event.x, event.y) == "heading":
            self.open_column_mask_dialog(self.file_list.identify_column(event.x))
            return
        item = self.file_list.identify_row(event.y)
        if item:
            if self.current_items_data.get(item, {}).get("is_parent_nav"):
                return
            if item not in self.file_list.selection():
                self.file_list.selection_set(item)
            self.context_menu.delete(0, "end")
            selected_items = self.get_selected_right_panel_items()
            sel_count = len(selected_items)
            if sel_count == 1 and not selected_items[0].get("is_folder"):
                low_name = str(selected_items[0].get("name") or "").lower()
                if low_name.endswith((".py", ".pyw")):
                    self.context_menu.add_command(
                        label="Düzenle",
                        command=lambda it=selected_items[0]: open_python_item_in_editor(self, it),
                    )
                    self.context_menu.add_separator()
                elif low_name.endswith((".md", ".markdown")):
                    self.context_menu.add_command(
                        label="MD Düzenle",
                        command=lambda it=selected_items[0]: open_markdown_item_in_editor(self, it, read_only=False),
                    )
                    preview_open = bool(getattr(self, "show_preview_var", None) and self.show_preview_var.get())
                    if not preview_open:
                        self.context_menu.add_command(
                            label="MD Göster",
                            command=lambda it=selected_items[0]: open_markdown_item_in_editor(self, it, read_only=True),
                        )
                    self.context_menu.add_separator()
                elif low_name.endswith((".json", ".jsonl", ".ndjson")):
                    self.context_menu.add_command(
                        label="JSON Düzenle",
                        command=lambda it=selected_items[0]: open_json_item_in_editor(self, it),
                    )
                    self.context_menu.add_separator()
                elif low_name.endswith(".docx"):
                    self.context_menu.add_command(
                        label="Göster (Word Okuyucu)",
                        command=lambda it=selected_items[0]: open_docx_item_in_viewer(self, it),
                    )
                    self.context_menu.add_separator()
            if self.get_active_profile_object() is None:
                self.context_menu.add_command(label="Seçilenleri Analiz Et", command=self.start_analysis)
            self.context_menu.add_command(label="Klasörü Profile Ekle", command=self.add_selected_folder_to_profile)
            if sel_count >= 1:
                sel_prof_lbl = f"Seçilen Dosyaları Profile Ekle ({sel_count})..." if sel_count > 1 else "Seçili Öğeyi Profile Ekle..."
                add_items_cmd = getattr(self, "add_selected_items_to_profile", self.add_selected_folder_to_profile)
                self.context_menu.add_command(label=sel_prof_lbl, command=add_items_cmd)
            self.context_menu.add_command(label="Yedek Versiyonları / Geri Dön", command=self.open_selected_file_versions)

            if sel_count >= 1:
                self._populate_file_ops_menu(selected_items)
                if self.file_ops_menu.index("end") is not None:
                    self.context_menu.add_cascade(label="Dosya İşlemleri", menu=self.file_ops_menu)

            self.context_menu.add_separator()
            prop_label = f"Seçili Öğelerin Özellikleri ({sel_count})" if sel_count > 1 else "Özellikler"
            self.context_menu.add_command(label=prop_label, command=self.show_file_properties)
            try:
                self.context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.context_menu.grab_release()

    def _populate_file_ops_menu(self, selected_items):
        """Sağ tablo seçimine göre 'Dosya İşlemleri' alt menüsünü dinamik olarak doldurur."""
        self.file_ops_menu.delete(0, "end")
        sel_count = len(selected_items)
        has_folder = any(it.get("is_folder") for it in selected_items)

        if sel_count == 1:
            self.file_ops_menu.add_command(label="Yeniden Adlandır", command=self.rename_selected_item)
            if not has_folder:
                self.file_ops_menu.add_command(label="Sil", command=self.delete_selected_files)
                self.file_ops_menu.add_command(label="Kopyala", command=self.copy_selected_files)
                self.file_ops_menu.add_command(label="Taşı", command=self.move_selected_files)
        elif sel_count > 1:
            if not has_folder:
                self.file_ops_menu.add_command(label="Sil", command=self.delete_selected_files)
                self.file_ops_menu.add_command(label="Kopyala", command=self.copy_selected_files)
                self.file_ops_menu.add_command(label="Taşı", command=self.move_selected_files)
                self.file_ops_menu.add_separator()
            self.file_ops_menu.add_command(label="🗜️ Sıkıştır", command=self.compress_selected_items)

    def show_tree_context_menu(self, event):
        """Soldaki klasör ağacında sağ tıklanan klasör için Özellikler ve Profile Ekle menüsünü açar."""
        item = self.folder_tree.identify_row(event.y)
        if not item or self.folder_tree.item(item).get("text") == "...":
            return
        self.folder_tree.selection_set(item)
        tree_parts = self.get_folder_path_from_tree(item)
        if not tree_parts:
            return

        self.context_menu.delete(0, "end")
        self.context_menu.add_command(
            label="Klasörü Profile Ekle",
            command=lambda p=tree_parts: self.add_selected_folder_to_profile(override_parts=p)
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(
            label="ℹ️ Özellikler",
            command=lambda p=tree_parts: self.show_tree_folder_properties(p)
        )
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def show_tree_folder_properties(self, folder_parts):
        """Soldaki klasör ağacından seçilen klasör için canlı özellikler penceresini açar."""
        if not folder_parts:
            return
        parent_parts = folder_parts[:-1]
        folder_name = folder_parts[-1]
        base_local = ""
        if parent_parts and getattr(self, "shell", None) and self.current_device:
            parent_obj = MTPService.resolve_folder_object(self.shell, self.current_device, parent_parts)
            base_local = getattr(getattr(parent_obj, "Self", None), "Path", "") if parent_obj else ""
        FolderPropertiesDialog(
            self,
            self,
            [{"name": folder_name, "is_folder": True}],
            parent_parts_override=parent_parts,
            base_local_path_override=base_local
        )

    def select_all_in_file_list(self, event=None):
        """Sağ paneldeki tüm gerçek dosya ve klasörleri seçer (Üst Klasör satırı hariç)."""
        real_items = [
            rid for rid in self.file_list.get_children()
            if not self.current_items_data.get(rid, {}).get("is_parent_nav")
        ]
        if real_items:
            self.file_list.selection_set(real_items)
            self.update_selected_count_label()
            self.invalidate_analysis()
        return "break"

    def on_file_selection_changed(self, event):
        """Sağ listedeki dosya/klasör seçimi değiştiğinde seçili sayısını günceller ve manuel moddaysa analizi sıfırlar."""
        self.update_selected_count_label()
        if self.get_active_profile_object() is None:
            self.invalidate_analysis()
        if hasattr(self, "preview_pane"):
            self.preview_pane.schedule_update()

    def invalidate_analysis(self):
        """Analiz parametreleri değiştiğinde veya yedekleme bittiğinde Kopyala düğmesini, ilerleme çubuğunu ve sayaç rozetlerini sıfırlar."""
        self.last_analysis_summary = None
        if hasattr(self, "copy_btn"):
            self.copy_btn.configure(state="disabled", text="🚀 Yedekle")
        # Yedek sonrası rozetler sıfırlanır
        if not self.is_analyzing:
            if hasattr(self, "analysis_progress_bar"):
                self.analysis_progress_bar.set(0.0)
                self.analysis_progress_label.configure(text="%0")
            if hasattr(self, "analysis_details_label"):
                self.analysis_details_label.configure(text="")
            if hasattr(self, "badge_new"):
                self.badge_new.configure(text="🟢 Yeni Dosya: 0 (0 B)")
            if hasattr(self, "badge_updated"):
                self.badge_updated.configure(text="🟡 Güncellenen: 0 (0 B)")
            if hasattr(self, "badge_skipped"):
                self.badge_skipped.configure(text="⚪ Atlanan: 0 (0 B)")
            if hasattr(self, "badge_excluded"):
                self.badge_excluded.configure(text="🚫 Filtrelenen: 0")
            if hasattr(self, "badge_deleted"):
                self.badge_deleted.configure(text="Silinen: 0 (0 B)")
            if hasattr(self, "badge_total"):
                self.badge_total.configure(
                    text="Toplam Kopyalanacak: 0 Dosya (0 B) — Başlamak için 'Analiz Et'"
                )

    def get_current_selected_folder_parts(self):
        """Soldaki klasör ağacında seçili olan klasörün yol dizisini döndürür."""
        if self.current_folder_parts:
            return list(self.current_folder_parts)
        sel = self.folder_tree.selection()
        if sel:
            return self.get_folder_path_from_tree(sel[0])
        return []

    def get_selected_or_current_folder_parts(self):
        """Sağ listede bir klasör seçiliyse onun yolunu, değilse soldaki aktif klasörün yolunu döndürür."""
        base_parts = self.get_current_selected_folder_parts()
        right_sel = self.file_list.selection()
        if len(right_sel) == 1:
            info = self.current_items_data.get(right_sel[0])
            if info and info.get("is_folder") and not info.get("is_parent_nav"):
                return base_parts + [info["name"]]
        return base_parts

    def get_selected_right_panel_items(self):
        """Sağdaki listede seçili olan gerçek dosya ve klasörlerin temizlenmiş bilgilerini döndürür."""
        selected_ids = self.file_list.selection()
        results = []
        for item_id in selected_ids:
            info = self.current_items_data.get(item_id)
            if info and not info.get("is_parent_nav"):
                results.append(dict(info))
        return results

    def start_analysis(self):
        """Seçili profil veya sağ panelde seçilen öğeler için analizi başlatır; analiz çalışıyorsa durdurur."""
        if self.is_analyzing:
            self.cancel_analysis_requested = True
            self.analyze_btn.configure(state="disabled", text="🛑 Durduruluyor...")
            self.set_status_text("🛑 Analiz durduruluyor...")
            return

        active_profile = self.get_active_profile_object()
        if active_profile is not None:
            self.ensure_profile_device_selected(active_profile)

        if not self.current_device:
            self.refresh_drives()
            if active_profile is not None:
                self.ensure_profile_device_selected(active_profile)

        if not self.current_device and active_profile is None:
            messagebox.showwarning("Cihaz Yok", "Lütfen önce üst kısımdan bir cihaz seçin.")
            return

        if active_profile is None:
            selected_items = self.get_selected_right_panel_items()
            if not selected_items:
                all_children = self.file_list.get_children()
                if not all_children:
                    messagebox.showwarning("Klasör Boş", "Analiz edilecek dosya veya klasör bulunamadı.")
                    return
                ans = messagebox.askyesno(
                    "Seçim Yapılmadı",
                    "Sağdaki listeden herhangi bir dosya veya klasör seçmediniz.\n\n"
                    "Bu klasördeki TÜM dosya ve alt klasörleri analiz etmek ister misiniz?"
                )
                if not ans:
                    return
                self.file_list.selection_set(all_children)
                selected_items = self.get_selected_right_panel_items()

            last_target = self.db.get_setting("last_target_dir", "")
            chosen_dir = filedialog.askdirectory(
                title="Dosyaların Kopyalanacağı Hedef Dizini Seçin",
                initialdir=last_target if last_target and os.path.isdir(last_target) else None
            )
            if not chosen_dir:
                return
            target_dir = os.path.normpath(chosen_dir)
            if not self.ensure_target_drives_online([target_dir]):
                return
            folder_parts = self.get_current_selected_folder_parts()
            local_src = MTPService.resolve_local_dir_from_parts(folder_parts, current_device=self.current_device)
            if local_src and is_circular_backup_path(local_src, target_dir):
                messagebox.showwarning(
                    "Döngüsel Yedekleme Engellendi",
                    "Hedef klasör, kaynak klasörle aynı veya kaynak klasörün alt klasörü olamaz.\n\n"
                    f"Kaynak: {local_src}\nHedef: {target_dir}",
                    parent=self
                )
                return
            self.db.add_recent_destination(target_dir)

            inc_mask = "*.*"
            exc_mask = ""

            self.set_analyzing_ui_state(True)
            Thread(
                target=self.run_manual_analysis_thread,
                args=(folder_parts, selected_items, target_dir, inc_mask, exc_mask),
                daemon=True
            ).start()
        else:
            prepared = self._prepare_profile_rules_for_ui_analysis(active_profile)
            if not prepared:
                return
            resolved_rules, usb_snap = prepared
            self.set_analyzing_ui_state(True)
            Thread(
                target=self.run_profile_analysis_thread,
                args=(resolved_rules, active_profile.get("options", {}), active_profile.get("name", ""), usb_snap),
                daemon=True
            ).start()

    def set_analyzing_ui_state(self, running):
        """Analiz çalışırken butonları, ilerleme çubuğunu ve durum etiketlerini günceller."""
        self.is_analyzing = running
        if running:
            self.cancel_analysis_requested = False
            self.last_ui_progress_time = 0.0
            self.analyze_btn.configure(
                state="normal",
                text="⏹️ Analizi Durdur",
                fg_color="#b71c1c",
                hover_color="#7f0000"
            )
            self.copy_btn.configure(state="disabled")
            self.analysis_progress_bar.set(0.0)
            self.analysis_progress_label.configure(text="%0")
            self.set_status_text("🔍 Analiz yapılıyor...")
            self.badge_total.configure(text="⏳ Dosyalar ve klasörler hedef dizinle karşılaştırılıyor, lütfen bekleyin...")
        else:
            self.analyze_btn.configure(
                state="normal",
                text="🔍 Analiz Et",
                fg_color="#1f538d",
                hover_color="#14375e"
            )

    def handle_analysis_progress(self, msg, current_count, total_count):
        """Arka plan analiz iş parçacığından gelen ilerleme bilgisini kırpışma olmadan arayüze yansıtır."""
        now = time.monotonic()
        is_final = (total_count > 0 and current_count >= total_count)
        if (now - self.last_ui_progress_time) < 0.07 and not is_final:
            return
        self.last_ui_progress_time = now

        self.after(0, self.update_analysis_progress_ui, msg, current_count, total_count)

    def update_analysis_progress_ui(self, msg, current_count, total_count):
        """Ana iş parçacığında sabit genişlikli durum kutusunu ve alt ilerleme çubuğunu günceller."""
        if not self.is_analyzing:
            return
        self.set_status_text(msg)
        if total_count > 0:
            ratio = min(max(current_count / total_count, 0.0), 1.0)
            self.analysis_progress_bar.set(ratio)
            pct = int(ratio * 100)
            self.analysis_progress_label.configure(text=f"%{pct} ({current_count}/{total_count})")
        else:
            self.analysis_progress_bar.set(0.0)
            self.analysis_progress_label.configure(text="%0")

    def run_manual_analysis_thread(self, folder_parts, selected_items, target_dir, inc_mask, exc_mask):
        """Arka planda sağ listedeki seçili öğelerin analizini gerçekleştirir."""
        try:
            with com_shell() as shell:
                summary = BackupAnalyzer.analyze_manual_selection(
                    shell=shell,
                    current_device=self.current_device,
                    current_folder_parts=folder_parts,
                    selected_items=selected_items,
                    target_dir=target_dir,
                    include_mask=inc_mask,
                    exclude_mask=exc_mask,
                    progress_cb=self.handle_analysis_progress,
                    cancel_check=lambda: self.cancel_analysis_requested
                )
            self.after(0, self.on_analysis_completed, summary)
        except Exception as e:
            self.after(0, self.on_analysis_failed, str(e))

    def run_profile_analysis_thread(self, rules, profile_options=None, profile_name="", connected_usb_snapshot=None):
        """Arka planda seçili profilin tüm kurallarının analizini gerçekleştirir."""
        try:
            with com_shell() as shell:
                summary = BackupAnalyzer.analyze_profile_rules(
                    shell=shell,
                    current_device=self.current_device,
                    rules=rules,
                    progress_cb=self.handle_analysis_progress,
                    cancel_check=lambda: self.cancel_analysis_requested,
                    profile_options=profile_options,
                    profile_name=profile_name,
                    connected_usb_snapshot=connected_usb_snapshot,
                )
            self.after(0, self.on_analysis_completed, summary)
        except Exception as e:
            self.after(0, self.on_analysis_failed, str(e))

    def on_analysis_completed(self, summary):
        """Analiz tamamlandığında (veya durdurulduğunda) alt bardaki rozetleri ve ilerleme çubuğunu günceller."""
        self.set_analyzing_ui_state(False)
        self.last_analysis_summary = summary

        new_c = summary["new_count"]
        new_b = MTPService.format_file_size(summary["new_bytes"])
        upd_c = summary["updated_count"]
        upd_b = MTPService.format_file_size(summary["updated_bytes"])
        skp_c = summary["skipped_count"]
        skp_b = MTPService.format_file_size(summary["skipped_bytes"])
        exc_c = summary["excluded_count"]
        tot_c = summary["total_copy_count"]
        tot_b = MTPService.format_file_size(summary["total_copy_bytes"])
        was_cancelled = summary.get("cancelled", False)

        del_c = summary.get("deleted_count", 0)
        del_b = MTPService.format_file_size(summary.get("deleted_bytes", 0))
        self.badge_new.configure(text=f"🟢 Yeni Dosya: {new_c:,} ({new_b})")
        self.badge_updated.configure(text=f"🟡 Güncellenen: {upd_c:,} ({upd_b})")
        self.badge_skipped.configure(text=f"⚪ Atlanan: {skp_c:,} ({skp_b})")
        self.badge_excluded.configure(text=f"🚫 Filtrelenen: {exc_c:,}")
        if hasattr(self, "badge_deleted"):
            self.badge_deleted.configure(text=f"Silinen: {del_c:,} ({del_b})")
            self.update_deleted_badge_visibility(force_show=(del_c > 0))

        if was_cancelled:
            self.badge_total.configure(
                text=f"⚠️ Analiz Durduruldu — Kısmi Sonuç: {tot_c} Dosya ({tot_b})"
            )
            self.set_status_text(f"⚠️ Analiz durduruldu ({tot_c} dosya)")
            self.copy_btn.configure(state="normal" if tot_c > 0 else "disabled")
            self._apply_batch_analysis_ui_state(summary)
            return

        self.analysis_progress_bar.set(1.0)
        proc_total = summary.get("processed_count", 0)
        self.analysis_progress_label.configure(text=f"%100 ({proc_total})")
        if del_c > 0:
            self.badge_total.configure(text=f"📦 Toplam İşlem: {tot_c:,} Dosya ({tot_b})")
        else:
            self.badge_total.configure(text=f"📦 Toplam Kopyalanacak: {tot_c:,} Dosya ({tot_b})")

        if hasattr(self, "analysis_details_label"):
            dur_sec = summary.get("analysis_duration_ms", 0) / 1000.0
            dur_str = f"{dur_sec:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            folders_c = summary.get("scanned_folders", 0)
            scan_part = f"⏱️ {dur_str} sn  •  📁 {folders_c:,} klasör, {proc_total:,} öğe tarandı"

            cat_stats = {}
            for t in summary.get("tasks", []):
                cat = t.get("file_category") or "Dosya"
                cnt, sz = cat_stats.get(cat, (0, 0))
                cat_stats[cat] = (cnt + 1, sz + int(t.get("size_bytes", 0) or 0))

            if cat_stats:
                cat_icons = {
                    "Resim": "📷",
                    "Video": "🎬",
                    "Ses": "🎵",
                    "Belge": "📄",
                    "Arşiv": "🗜️",
                    "Dosya": "📦",
                }
                sorted_cats = sorted(cat_stats.items(), key=lambda kv: (kv[1][1], kv[1][0]), reverse=True)
                cat_part = " • ".join(
                    f"{cat_icons.get(c, '📦')} {cnt:,} {c} ({MTPService.format_file_size(sz)})"
                    for c, (cnt, sz) in sorted_cats[:5]
                )
            else:
                cat_part = "Kopyalanacak yeni/güncel dosya yok"

            self.analysis_details_label.configure(text=f"{scan_part}   |   {cat_part}")

        if tot_c > 0:
            self.copy_btn.configure(state="normal")
            self.set_status_text(f"Hazır: {tot_c} dosya kopyalanacak")
        else:
            self.copy_btn.configure(state="disabled")
            self.set_status_text("Tamamlandı (Yeni dosya yok)")
        self._apply_batch_analysis_ui_state(summary)

    def on_analysis_failed(self, error_msg):
        """Analiz sırasında hata oluştuğunda kullanıcıyı bilgilendirir."""
        self.set_analyzing_ui_state(False)
        self.set_status_text("❌ Analiz hatası")
        messagebox.showerror("Analiz Hatası", f"Analiz sırasında hata oluştu:\n{error_msg}")

    def _refresh_analysis_selection_counts(self):
        """Analiz listesi pencerelerinde checkbox seçimi değiştiğinde rozetleri ve Yedekle butonunu günceller."""
        summary = getattr(self, "last_analysis_summary", None)
        if not summary:
            return
        tasks = summary.get("tasks", [])
        sel_new = [t for t in tasks if t.get("action") == "NEW" and t.get("selected", True)]
        sel_upd = [t for t in tasks if t.get("action") == "UPDATED" and t.get("selected", True)]
        sel_del = [t for t in tasks if t.get("action") == "DELETED" and t.get("selected", True)]
        sel_all = [t for t in tasks if t.get("selected", True)]

        new_b = MTPService.format_file_size(sum(int(t.get("size_bytes", 0) or 0) for t in sel_new))
        upd_b = MTPService.format_file_size(sum(int(t.get("size_bytes", 0) or 0) for t in sel_upd))
        tot_b = MTPService.format_file_size(sum(int(t.get("size_bytes", 0) or 0) for t in sel_all))

        self.badge_new.configure(text=f"🟢 Yeni Dosya: {len(sel_new):,} ({new_b})")
        self.badge_updated.configure(text=f"🟡 Güncellenen: {len(sel_upd):,} ({upd_b})")
        del_b = MTPService.format_file_size(sum(int(t.get("size_bytes", 0) or 0) for t in sel_del))
        if hasattr(self, "badge_deleted"):
            self.badge_deleted.configure(text=f"Silinen: {len(sel_del):,} ({del_b})")
        if sel_del:
            self.badge_total.configure(text=f"📦 Toplam İşlem: {len(sel_all):,} Dosya ({tot_b})")
        else:
            self.badge_total.configure(text=f"📦 Toplam Kopyalanacak: {len(sel_all):,} Dosya ({tot_b})")
        self.copy_btn.configure(state="normal" if sel_all else "disabled")

    def start_copy_from_analysis(self):
        """Analiz aşamasında tespit edilen ve işaretli olan dosyaları kopyalamak üzere canlı ilerleme penceresini açar."""
        if isinstance(self.last_analysis_summary, dict) and self.last_analysis_summary.get("is_batch"):
            return self.start_batch_copy_from_analysis()
        if not self.last_analysis_summary or not self.last_analysis_summary.get("tasks"):
            messagebox.showinfo("Bilgi", "Kopyalanacak dosya bulunmuyor. Lütfen önce 'Analiz Et' tuşuna basın.")
            return

        selected_tasks = [t for t in self.last_analysis_summary.get("tasks", []) if t.get("selected", True)]
        if not selected_tasks:
            messagebox.showinfo("Bilgi", "Kopyalanacak işaretli dosya bulunmuyor.")
            return

        target_paths = [
            t.get("rule_target_dir") or t.get("dest_folder")
            for t in selected_tasks
            if (t.get("rule_target_dir") or t.get("dest_folder"))
        ]
        if not self.ensure_target_drives_online(target_paths):
            return
        if not self._verify_copy_tasks_usb_live_ui(selected_tasks):
            return

        low_drives = check_disk_space_for_tasks([
            (t.get("dest_folder") or t.get("rule_target_dir"), int(t.get("size_bytes", 0) or 0))
            for t in selected_tasks
            if t.get("action") != "DELETED"
        ])
        if low_drives:
            lines = [
                f"• {d['drive']} — Gerekli (~%5 paylı): {MTPService.format_file_size(d['required_bytes'])}, "
                f"Boş: {MTPService.format_file_size(d['free_bytes'])}"
                for d in low_drives
            ]
            messagebox.showwarning(
                "Yetersiz Disk Alanı",
                "Hedef sürücüde kopyalama için yeterli boş disk alanı bulunmuyor:\n\n" + "\n".join(lines),
                parent=self
            )
            return

        filtered_summary = dict(self.last_analysis_summary)
        filtered_summary["tasks"] = selected_tasks
        filtered_summary["total_copy_count"] = len(selected_tasks)
        filtered_summary["total_copy_bytes"] = sum(int(t.get("size_bytes", 0) or 0) for t in selected_tasks)

        prof = self.get_active_profile_object()
        session_type = "PROFILE" if prof else "MANUAL"
        prof_name = prof["name"] if prof else ""

        CopyProgressDialog(
            parent=self,
            db=self.db,
            current_device=self.current_device,
            analysis_summary=filtered_summary,
            session_type=session_type,
            profile_name=prof_name,
            profile_options=(prof.get("options", {}) if prof else {})
        )

    def on_backup_completed_callback(self, copied_count, copied_bytes):
        """Kopyalama penceresi işlemi bitirdiğinde ana ekran durumunu günceller."""
        size_str = MTPService.format_file_size(copied_bytes)
        self.set_status_text(f"✅ {copied_count} dosya ({size_str}) kopyalandı")
        self.invalidate_analysis()

    def show_file_properties(self):
        """Seçili dosya ve/veya klasörler için canlı Özellikler & Analiz penceresini açar."""
        selected = [
            item_id for item_id in self.file_list.selection()
            if not self.current_items_data.get(item_id, {}).get("is_parent_nav")
        ]
        if not selected:
            self.set_status_text("⚠️ Lütfen en az bir öğe seçin")
            return

        selected_items = [self.current_items_data.get(item_id, {}) for item_id in selected]
        FolderPropertiesDialog(self, self, selected_items)

if __name__ == "__main__":
    raise SystemExit(launch_application(MobileFileExplorer))
