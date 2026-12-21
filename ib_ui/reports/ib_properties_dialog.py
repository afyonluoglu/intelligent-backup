import os
import time
from datetime import datetime
from threading import Thread
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pythoncom
import win32com.client
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_properties_export import PropertiesExporter
from ib_core.ib_properties_scanner import PropertiesScanner
from ib_ui.reports.ib_properties_tabs import PropertiesTabsMixin


class FolderPropertiesDialog(ctk.CTkToplevel, PropertiesTabsMixin):
    """Seçili klasör(ler) ve tüm alt klasörleri için 4 sekmeli canlı ilerlemeli özellikler penceresi."""

    def __init__(self, parent, app_ref, selected_items, parent_parts_override=None, base_local_path_override=None):
        """Klasör özellikleri penceresini başlatır ve arka plan taramasını tetikler."""
        super().__init__(parent)
        self.app_ref = app_ref
        self.selected_items = list(selected_items)
        self.cancel_requested = False
        self.last_ui_update = 0.0
        self.final_stats = None
        self.local_scan_roots = []
        self.duplicate_groups = []
        self.duplicate_wasted_bytes = 0
        self.sim_cfg = self._build_simulation_config()

        self.device_snapshot = dict(app_ref.current_device) if app_ref.current_device else None
        if parent_parts_override is not None:
            self.parts_snapshot = list(parent_parts_override)
            self.base_local_path = base_local_path_override or ""
        else:
            self.parts_snapshot = list(getattr(app_ref, "current_folder_parts", []))
            self.base_local_path = getattr(
                getattr(getattr(app_ref, "current_folder_object", None), "Self", None), "Path", ""
            )

        self.title("Dosya/Klasör Özellikleri & Analiz")
        self.geometry("920x720+200+10")
        self.minsize(800, 560)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind("<Escape>", lambda _e: self.on_close())
        self.after(50, self.focus_set)

        self.build_ui()
        self.start_scan()

    def build_ui(self):
        """Pencere başlığı, ilerleme çubuğu, 4 sekmeli gövde ve kapat butonunu oluşturur."""
        if len(self.selected_items) == 1:
            is_folder = bool(self.selected_items[0].get("is_folder", True))
            icon = "📁" if is_folder else "📄"
            default_lbl = "Klasör" if is_folder else "Dosya"
            header_title = f"{icon} {self.selected_items[0].get('name', default_lbl)}"
        else:
            header_title = f"Seçili Öğeler ({len(self.selected_items)} Öğe)"

        ctk.CTkLabel(
            self, text=header_title, font=ctk.CTkFont(size=16, weight="bold"), anchor="w"
        ).pack(fill="x", padx=18, pady=(12, 4))

        self.status_label = ctk.CTkLabel(
            self,
            text="Alt klasörler ve dosyalar taranıyor...",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#90caf9",
            anchor="w"
        )
        self.status_label.pack(fill="x", padx=18, pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(self, mode="indeterminate", height=10)
        self.progress_bar.pack(fill="x", padx=18, pady=(0, 10))
        self.progress_bar.start()

        self._build_properties_tabs()

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=18, pady=(0, 12))

        self.copy_summary_btn = ctk.CTkButton(
            btn_bar, text="Özeti Kopyala", width=135, fg_color="#37474f",
            hover_color="#455a64", state="disabled", command=self._copy_summary_to_clipboard
        )
        self.copy_summary_btn.pack(side="left", padx=(0, 6))

        self.export_csv_btn = ctk.CTkButton(
            btn_bar, text="CSV Dışa Aktar", width=145, fg_color="#2e7d32",
            hover_color="#1b5e20", state="disabled", command=self._export_properties_csv
        )
        self.export_csv_btn.pack(side="left", padx=6)

        self.export_html_btn = ctk.CTkButton(
            btn_bar, text="HTML Rapor", width=135, fg_color="#6a1b9a",
            hover_color="#4a148c", state="disabled", command=self._export_properties_html
        )
        self.export_html_btn.pack(side="left", padx=6)

        self.close_btn = ctk.CTkButton(
            btn_bar, text="Kapat (ESC)", width=130, fg_color="#1f538d", command=self.on_close
        )
        self.close_btn.pack(side="right")

    def on_close(self):
        """Pencere kapatılırken devam eden taramayı durdurur ve pencereyi kapatır."""
        self.cancel_requested = True
        try:
            self.progress_bar.stop()
        except Exception:
            pass
        self.destroy()

    def start_scan(self):
        """Klasör taramasını arka plan iş parçacığında başlatır."""
        Thread(target=self._scan_worker, daemon=True).start()

    def _maybe_post_progress(self, stats, force=False):
        """Arayüzü yormadan belirli aralıklarla canlı istatistik güncellemesi gönderir."""
        now = time.time()
        if not force and (now - self.last_ui_update) < 0.12:
            return
        self.last_ui_update = now
        snapshot = {
            "files": stats["files"],
            "folders": stats["folders"],
            "bytes": stats["bytes"],
            "excluded_dot_files": stats["excluded_dot_files"],
            "excluded_dot_bytes": stats["excluded_dot_bytes"],
            "excluded_hidden_files": stats["excluded_hidden_files"],
            "excluded_hidden_bytes": stats["excluded_hidden_bytes"],
            "types": dict(stats["types"]),
            "min_date": stats["min_date"],
            "max_date": stats["max_date"],
            "current_folder": stats["current_folder"],
            "errors": stats["errors"],
            "size_buckets": {k: list(v) for k, v in stats["size_buckets"].items()},
            "age_buckets": {k: list(v) for k, v in stats["age_buckets"].items()},
            "empty_folder_count": stats["empty_folder_count"],
            "zero_byte_count": stats["zero_byte_count"],
            "long_path_count": stats["long_path_count"],
            "sim_matched_files": stats["sim_matched_files"],
            "sim_matched_bytes": stats["sim_matched_bytes"],
            "sim_excluded_files": stats["sim_excluded_files"],
        }
        if force:
            snapshot["type_bytes"] = dict(stats["type_bytes"])
            snapshot["subfolders_map"] = {k: dict(v) for k, v in stats["subfolders_map"].items()}
            snapshot["top_files"] = list(stats["top_files_heap"])
            snapshot["ext_stats"] = {k: dict(v) for k, v in stats["ext_stats"].items()}
            snapshot["empty_folders"] = list(stats["empty_folders"])
            snapshot["zero_byte_files"] = list(stats["zero_byte_files"])
            snapshot["long_path_files"] = list(stats["long_path_files"])
            snapshot["scanned_files"] = list(stats.get("scanned_files", []))
            snapshot["scanned_files_truncated"] = bool(stats.get("scanned_files_truncated", False))
        if not self.cancel_requested:
            self.after(0, lambda s=snapshot: self._apply_stats_to_ui(s, finished=force))

    def _build_simulation_config(self):
        """Ana ekrandaki aktif profil veya manuel maskeden simülasyon ayar sözlüğü oluşturur."""
        prof = None
        if hasattr(self.app_ref, "get_active_profile_object"):
            try:
                prof = self.app_ref.get_active_profile_object()
            except Exception:
                prof = None
        if prof:
            opts = prof.get("options", {}) or {}
            rules = [r for r in prof.get("rules", []) if r.get("is_active", True)]
            inc = ";".join(r.get("include_mask", "*.*") for r in rules) if rules else "*.*"
            exc = ";".join(r.get("exclude_mask", "") for r in rules if r.get("exclude_mask"))
            return {
                "label": f"Profil: {prof['name']}",
                "include_mask": inc or "*.*",
                "exclude_mask": exc,
                "skip_dot": bool(opts.get("skip_dot_folders", True)),
                "skip_hidden": bool(opts.get("skip_hidden_system", True)),
                "min_size_mb": opts.get("min_size_mb"),
                "max_size_mb": opts.get("max_size_mb"),
                "recent_days": opts.get("recent_days"),
            }
        return {
            "label": "Varsayılan Maske",
            "include_mask": "*.*",
            "exclude_mask": "",
            "skip_dot": True,
            "skip_hidden": True,
        }

    @staticmethod
    def _parse_item_date(raw_date, mtime_ts=None):
        """Öğe zaman damgasını veya tarih metnini (mtime_ts, 'YYYY-AA-GG SS:DD') çiftine dönüştürür."""
        if mtime_ts is not None:
            try:
                ts_val = float(mtime_ts)
                if ts_val > 0:
                    dt = datetime.fromtimestamp(ts_val)
                    return ts_val, dt.strftime("%Y-%m-%d %H:%M")
            except (OSError, OverflowError, TypeError, ValueError):
                pass
        raw_txt = str(raw_date or "").strip()
        if raw_txt and raw_txt != "-":
            for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d"):
                try:
                    dt = datetime.strptime(raw_txt, fmt)
                    return dt.timestamp(), dt.strftime("%Y-%m-%d %H:%M")
                except (OSError, OverflowError, ValueError):
                    continue
        return None, "-"

    @classmethod
    def _resolve_file_item_metadata(cls, item, base_local_path=""):
        """Tekil dosya öğesinin boyut, tarih, tür, gizlilik ve yol bilgilerini yerel disk (os.stat) öncelikli çözümler."""
        name = item.get("name", "")
        rel_path = item.get("rel_path") or name
        item_full = item.get("full_path") or ""
        full_p = item_full if item_full else (os.path.join(base_local_path, name) if base_local_path else "")
        raw_type = str(item.get("type") or "").strip()
        ftype_override = None if raw_type in ("", "-", "Klasör") else raw_type

        if full_p and os.path.isfile(full_p):
            try:
                st = os.stat(full_p)
                fsize = int(st.st_size)
                mtime_ts, d_str = cls._parse_item_date("-", st.st_mtime)
                in_hidden = PropertiesScanner.is_hidden_or_system_stat(st)
                return fsize, mtime_ts, d_str, rel_path, full_p, ftype_override, in_hidden
            except OSError:
                pass

        if "size_bytes" in item and item.get("size_bytes") is not None:
            fsize = int(item.get("size_bytes") or 0)
        elif item.get("size"):
            fsize = MTPService.parse_size_string(item.get("size"))
        else:
            fsize = 0
        mtime_ts, d_str = cls._parse_item_date(item.get("date", "-"), item.get("mtime_ts"))
        return fsize, mtime_ts, d_str, rel_path, full_p, ftype_override, False

    def _scan_worker(self):
        """Seçili klasör ve dosyaları tarayıp sonuçları arayüze gönderir."""
        pythoncom.CoInitialize()
        stats = PropertiesScanner.create_empty_stats()
        cancel_fn = lambda: self.cancel_requested
        prog_fn = lambda st: self._maybe_post_progress(st)
        self.local_scan_roots = []
        try:
            shell = None
            multi = len(self.selected_items) > 1
            for item in self.selected_items:
                if self.cancel_requested:
                    break
                name = item.get("name", "")
                root_lbl = name if multi else ""
                if item.get("is_folder"):
                    is_excl = PropertiesScanner.is_backup_excluded_folder(name)
                    item_full = item.get("full_path") or ""
                    local_sub = (
                        item_full
                        if (item_full and os.path.isdir(item_full))
                        else (
                            os.path.join(self.base_local_path, name)
                            if self.base_local_path and os.path.isdir(self.base_local_path)
                            else ""
                        )
                    )
                    if local_sub and os.path.isdir(local_sub):
                        self.local_scan_roots.append(local_sub)
                        is_hidden_root = False
                        try:
                            is_hidden_root = PropertiesScanner.is_hidden_or_system_stat(os.stat(local_sub))
                        except Exception:
                            pass
                        PropertiesScanner.scan_local_dir(
                            local_sub, stats, initial_excluded=is_excl, initial_hidden=is_hidden_root,
                            cancel_check=cancel_fn, progress_cb=prog_fn, root_label=root_lbl, sim_cfg=self.sim_cfg
                        )
                    else:
                        if shell is None:
                            shell = win32com.client.Dispatch("Shell.Application")
                        folder_obj = MTPService.resolve_folder_object(
                            shell, self.device_snapshot, self.parts_snapshot + [name]
                        )
                        if folder_obj:
                            PropertiesScanner.scan_com_folder(
                                folder_obj, stats, initial_excluded=is_excl,
                                cancel_check=cancel_fn, progress_cb=prog_fn, root_label=root_lbl, sim_cfg=self.sim_cfg
                            )
                        else:
                            stats["errors"] += 1
                else:
                    fsize, mtime_ts, d_str, rel_p, full_p, ftype_override, in_hidden = (
                        self._resolve_file_item_metadata(item, self.base_local_path)
                    )
                    if full_p and os.path.isfile(full_p):
                        self.local_scan_roots.append(full_p)
                    PropertiesScanner.record_file_metrics(
                        stats, name, fsize, mtime_ts, d_str, rel_p, full_p,
                        in_hidden=in_hidden, ftype_override=ftype_override, sim_cfg=self.sim_cfg
                    )
                    self._maybe_post_progress(stats)
        finally:
            pythoncom.CoUninitialize()

        if not self.cancel_requested:
            self._maybe_post_progress(stats, force=True)

    @staticmethod
    def _fmt_num(val):
        """Sayıyı binlik ayıracı nokta olacak şekilde biçimlendirir."""
        from ib_core.ib_format_utils import format_number_tr
        return format_number_tr(val)

    def _apply_stats_to_ui(self, stats, finished=False):
        """Hesaplanan istatistikleri penceredeki etiketlere, ilerleme çubuğuna ve tablolara yazar."""
        if self.cancel_requested or not self.winfo_exists():
            return

        total_bytes = stats["bytes"]
        excl_dot_files = stats["excluded_dot_files"]
        excl_dot_bytes = stats["excluded_dot_bytes"]
        excl_hid_files = stats["excluded_hidden_files"]
        excl_hid_bytes = stats["excluded_hidden_bytes"]

        backupable_files = max(0, stats["files"] - excl_dot_files - excl_hid_files)
        backupable_bytes = max(0, total_bytes - excl_dot_bytes - excl_hid_bytes)

        self.value_labels["files_val"].configure(text=f"{self._fmt_num(stats['files'])} dosya")
        self.value_labels["folders_val"].configure(text=f"{self._fmt_num(stats['folders'])} alt klasör")
        self.value_labels["size_val"].configure(
            text=f"{MTPService.format_file_size(total_bytes)} ({self._fmt_num(total_bytes)} bayt)"
        )
        self.value_labels["backupable_val"].configure(
            text=f"{self._fmt_num(backupable_files)} dosya ({MTPService.format_file_size(backupable_bytes)})"
        )
        self.value_labels["excluded_dot_val"].configure(
            text=(
                f".Klasör: {self._fmt_num(excl_dot_files)} ({MTPService.format_file_size(excl_dot_bytes)})"
                f"  |  Gizli/Sistem: {self._fmt_num(excl_hid_files)} ({MTPService.format_file_size(excl_hid_bytes)})"
            )
        )

        if stats["types"]:
            top_types = sorted(stats["types"].items(), key=lambda kv: kv[1], reverse=True)[:4]
            types_str = ", ".join(f"{k}: {self._fmt_num(v)}" for k, v in top_types)
            if len(stats["types"]) > 4:
                types_str += f" (+{len(stats['types']) - 4} tür)"
        else:
            types_str = "-"
        self.value_labels["types_val"].configure(text=types_str)

        if stats["min_date"] and stats["max_date"]:
            d_txt = (
                stats["min_date"]
                if stats["min_date"] == stats["max_date"]
                else f"{stats['min_date']}  →  {stats['max_date']}"
            )
        else:
            d_txt = "-"
        self.value_labels["dates_val"].configure(text=d_txt)

        sb = stats["size_buckets"]
        self.value_labels["size_buckets_val"].configure(
            text=(
                f"<1 MB: {self._fmt_num(sb['lt_1mb'][0])}  |  "
                f"1–50 MB: {self._fmt_num(sb['1_50mb'][0])}  |  "
                f"50 MB+: {self._fmt_num(sb['gt_50mb'][0])}"
            )
        )
        ab = stats["age_buckets"]
        self.value_labels["age_buckets_val"].configure(
            text=(
                f"≤7 gün: {self._fmt_num(ab['7d'][0])}  |  "
                f"1–6 ay: {self._fmt_num(ab['1_6m'][0])}  |  "
                f"6–12 ay: {self._fmt_num(ab['6_12m'][0])}  |  "
                f"1–3 yıl: {self._fmt_num(ab['1_3y'][0])}  |  "
                f"3+ yıl: {self._fmt_num(ab['3y_plus'][0])}"
            )
        )
        self.value_labels["health_val"].configure(
            text=(
                f"Boş Klasör: {self._fmt_num(stats['empty_folder_count'])}  |  "
                f"0 B Dosya: {self._fmt_num(stats['zero_byte_count'])}  |  "
                f">260 Krk Yol: {self._fmt_num(stats['long_path_count'])}"
            )
        )
        sim_lbl = self.sim_cfg.get("label", "Maske")
        self.value_labels["sim_val"].configure(
            text=(
                f"[{sim_lbl}] Eşleşen: {self._fmt_num(stats['sim_matched_files'])} dosya "
                f"({MTPService.format_file_size(stats['sim_matched_bytes'])})  |  "
                f"Elenen: {self._fmt_num(stats['sim_excluded_files'])}"
            )
        )

        err_txt = (
            f"Erişilemeyen öğe: {self._fmt_num(stats['errors'])}"
            if stats["errors"]
            else "Tüm öğeler okundu"
        )
        self.value_labels["extra_val"].configure(text=err_txt)

        if finished:
            self.final_stats = stats
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
            self.progress_bar.set(1.0)
            self.status_label.configure(text="✅ Tarama tamamlandı", text_color="#a5d6a7")
            self._populate_detail_tables(stats)
            self._render_properties_charts(stats)
            self._refresh_health_table()
            for btn in (self.copy_summary_btn, self.export_csv_btn, self.export_html_btn):
                btn.configure(state="normal")
        else:
            curr = stats["current_folder"]
            self.status_label.configure(
                text=f"⏳ Taranıyor: {curr} ({self._fmt_num(stats['files'])} dosya)...",
                text_color="#90caf9"
            )

    def _get_export_meta(self):
        """Dışa aktarım için klasör başlığı ve konum metnini döndürür."""
        title = (
            self.selected_items[0].get("name", "Klasör")
            if len(self.selected_items) == 1
            else f"Seçili Öğeler ({len(self.selected_items)} Öğe)"
        )
        loc_str = " → ".join(self.parts_snapshot) if self.parts_snapshot else (self.base_local_path or "-")
        return title, loc_str

    def _copy_summary_to_clipboard(self):
        """Tarama özetini Windows panosuna kopyalar."""
        if not self.final_stats:
            return
        title, loc_str = self._get_export_meta()
        txt = PropertiesExporter.build_clipboard_summary(title, loc_str, self.final_stats)
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.status_label.configure(text="📋 Özet panoya kopyalandı", text_color="#a5d6a7")

    def _export_properties_csv(self):
        """Tarama sonuçlarını CSV dosyasına kaydeder."""
        if not self.final_stats:
            return
        title, loc_str = self._get_export_meta()
        out_path = filedialog.asksaveasfilename(
            title="CSV Raporunu Kaydet", defaultextension=".csv",
            initialfile=f"{title}_ozellikler.csv",
            filetypes=[("CSV Dosyası", "*.csv")], parent=self
        )
        if not out_path:
            return
        PropertiesExporter.export_csv(
            out_path, title, loc_str, self.final_stats,
            duplicate_groups=self.duplicate_groups, wasted_bytes=self.duplicate_wasted_bytes
        )
        self.status_label.configure(text=f"✅ CSV kaydedildi: {os.path.basename(out_path)}", text_color="#a5d6a7")

    def _export_properties_html(self):
        """Tarama sonuçlarını HTML raporuna kaydeder ve kullanıcı isterse tarayıcıda açar."""
        if not self.final_stats:
            return
        title, loc_str = self._get_export_meta()
        out_path = filedialog.asksaveasfilename(
            title="HTML Raporunu Kaydet", defaultextension=".html",
            initialfile=f"{title}_rapor.html",
            filetypes=[("HTML Dosyası", "*.html")], parent=self
        )
        if not out_path:
            return
        PropertiesExporter.export_html(
            out_path, title, loc_str, self.final_stats,
            duplicate_groups=self.duplicate_groups, wasted_bytes=self.duplicate_wasted_bytes
        )
        self.status_label.configure(text=f"✅ HTML kaydedildi: {os.path.basename(out_path)}", text_color="#a5d6a7")
        if messagebox.askyesno("Rapor Hazır", "HTML raporu kaydedildi.\nTarayıcıda açmak ister misiniz?", parent=self):
            from ib_core.ib_safety_utils import safe_open_file
            safe_open_file(out_path, parent=self, show_errors=False)
