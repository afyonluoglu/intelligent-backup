"""Ana ekran için Toplu Analiz sağ tık menüsü, profil seçim penceresi, arka plan toplu analiz ve sonuç özeti Mixin'i."""

from threading import Thread
from tkinter import Menu, messagebox

from ib_core.ib_batch_engine import prepare_batch_copy_queue, run_batch_analysis
from ib_core.ib_mtp_service import MTPService, com_shell
from ib_core.ib_safety_utils import check_disk_space_for_tasks
from ib_ui.dialogs.ib_batch_backup_dialog import BatchAnalysisSummaryDialog, BatchBackupDialog
from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog
from ib_ui.explorer.ib_theme import get_theme


class MobileExplorerBatchMixin:
    """Ana ekrandaki Analiz Et sağ tık menüsü ve çoklu profil Toplu Analiz iş akışını yöneten Mixin sınıfı."""

    def show_analyze_btn_context_menu(self, event=None):
        """Analiz Et düğmesine sağ tıklandığında aktif profil varsa 'Kural Bazında Analiz Yap' ve 'Toplu Analiz' menüsünü açar."""
        theme = get_theme()
        menu = Menu(
            self,
            tearoff=0,
            background=theme["menu_bg"],
            foreground=theme["menu_fg"],
            activebackground=theme["menu_active_bg"],
            activeforeground=theme["menu_active_fg"],
            font=("Segoe UI", 13),
        )
        active_prof = self.get_active_profile_object() if hasattr(self, "get_active_profile_object") else None
        if active_prof is not None:
            menu.add_command(
                label="🎯 Kural Bazında Analiz Yap...",
                command=self.open_rule_based_analysis_dialog,
            )
        menu.add_command(label="📦 Toplu Analiz...", command=self.open_batch_analysis_dialog)

        last_sum = getattr(self, "last_analysis_summary", None)
        if isinstance(last_sum, dict) and last_sum.get("is_batch"):
            menu.add_separator()
            sum_lbl = (
                "📊 Son Kural Bazlı Analiz Özeti"
                if last_sum.get("is_single_profile_rule_batch")
                else "📊 Son Toplu Analiz Özeti"
            )
            menu.add_command(
                label=sum_lbl,
                command=lambda s=last_sum: self.open_batch_analysis_summary_dialog(s),
            )

        x_pos = getattr(event, "x_root", self.winfo_pointerx())
        y_pos = getattr(event, "y_root", self.winfo_pointery())
        try:
            menu.tk_popup(x_pos, y_pos)
        finally:
            menu.grab_release()
        return "break"

    def open_rule_based_analysis_dialog(self):
        """Yalnızca aktif seçili profili kural detayında seçtirip analiz eden pencereyi açar."""
        if getattr(self, "is_analyzing", False):
            messagebox.showinfo(
                "Analiz Devam Ediyor",
                "Devam eden bir analiz işlemi var. Lütfen bitmesini bekleyin veya önce durdurun.",
                parent=self,
            )
            return None

        active_prof = self.get_active_profile_object() if hasattr(self, "get_active_profile_object") else None
        if not active_prof:
            messagebox.showinfo(
                "Aktif Profil Yok",
                "Kural bazında analiz yapabilmek için önce bir yedekleme profili seçmelisiniz.",
                parent=self,
            )
            return None

        if not getattr(self, "device_list", None):
            self.device_list = MTPService.get_available_drives()

        def _refresh_devices():
            self.device_list = MTPService.get_available_drives()
            return list(self.device_list)

        return BatchBackupDialog(
            parent=self,
            db=self.db,
            profiles=[active_prof],
            device_list=list(self.device_list or []),
            on_start_callback=lambda profs, wait: self.start_batch_analysis(
                profs, wait_after_each=wait, single_profile_mode=True
            ),
            refresh_devices_fn=_refresh_devices,
            single_profile_mode=True,
        )

    def open_batch_analysis_dialog(self):
        """Kayıtlı tüm profilleri listeleyen Toplu Analiz seçim penceresini açar."""
        if getattr(self, "is_analyzing", False):
            messagebox.showinfo(
                "Analiz Devam Ediyor",
                "Devam eden bir analiz işlemi var. Lütfen bitmesini bekleyin veya önce durdurun.",
                parent=self,
            )
            return None

        profiles = self.db.get_all_profiles() if getattr(self, "db", None) else []
        if not profiles:
            messagebox.showinfo(
                "Kayıtlı Profil Yok",
                "Toplu analiz yapabilmek için önce en az bir yedekleme profili oluşturmalısınız.",
                parent=self,
            )
            return None

        if not getattr(self, "device_list", None):
            self.device_list = MTPService.get_available_drives()

        def _refresh_devices():
            self.device_list = MTPService.get_available_drives()
            return list(self.device_list)

        return BatchBackupDialog(
            parent=self,
            db=self.db,
            profiles=profiles,
            device_list=list(self.device_list or []),
            on_start_callback=self.start_batch_analysis,
            refresh_devices_fn=_refresh_devices,
        )

    def start_batch_analysis(self, selected_profiles, wait_after_each=False, single_profile_mode=False):
        """Seçili profilleri (veya tek profil kural bazlı seçimini) arka planda sırayla analiz eden iş parçacığını başlatır."""
        if not selected_profiles:
            return False
        if getattr(self, "is_analyzing", False):
            return False

        self.invalidate_analysis()
        self.set_analyzing_ui_state(True)
        if single_profile_mode:
            pname = str(selected_profiles[0].get("name") or "Profil").strip()
            rcnt = len(selected_profiles[0].get("rules") or [])
            self.set_status_text(f"🔍 Kural bazında analiz başlatılıyor ({pname} — {rcnt} kural)...")
        else:
            self.set_status_text(f"🔍 Toplu analiz başlatılıyor ({len(selected_profiles)} profil)...")

        profiles_snapshot = list(selected_profiles)
        devices_snapshot = list(getattr(self, "device_list", []) or [])
        Thread(
            target=self.run_batch_analysis_thread,
            args=(profiles_snapshot, devices_snapshot, bool(wait_after_each), bool(single_profile_mode)),
            daemon=True,
        ).start()
        return True

    def run_batch_analysis_thread(self, selected_profiles, devices_snapshot, wait_after_each, single_profile_mode=False):
        """COM bağlamında seçili profillerin toplu/kural bazlı analizini yürütür ve sonucu ana UI iş parçacığına iletir."""
        try:
            with com_shell() as shell:
                summary = run_batch_analysis(
                    shell=shell,
                    profiles=selected_profiles,
                    device_list=devices_snapshot,
                    wait_after_each=wait_after_each,
                    progress_cb=self.handle_analysis_progress,
                    cancel_check=lambda: bool(getattr(self, "cancel_analysis_requested", False)),
                )
            if single_profile_mode:
                summary["is_single_profile_rule_batch"] = True
            self.after(0, self.on_analysis_completed, summary)
        except Exception as exc:
            self.after(0, self.on_analysis_failed, str(exc))

    def _apply_batch_analysis_ui_state(self, summary):
        """Toplu veya kural bazlı analiz tamamlandığında Yedekle tuşu metnini ve durum çubuğunu günceller, özet penceresini açar."""
        is_batch = bool(isinstance(summary, dict) and summary.get("is_batch"))
        is_single_rule = bool(isinstance(summary, dict) and summary.get("is_single_profile_rule_batch"))
        if hasattr(self, "copy_btn"):
            self.copy_btn.configure(text="🚀 Toplu Yedek" if (is_batch and not is_single_rule) else "🚀 Yedekle")
        if not is_batch:
            return
        prof_cnt = len(summary.get("batch_profiles", []))
        tot_c = int(summary.get("total_copy_count", 0) or 0)
        if is_single_rule:
            if tot_c > 0:
                self.set_status_text(f"🎯 Kural Bazlı Analiz Hazır: toplam {tot_c:,} dosya işlenecek")
            else:
                self.set_status_text("🎯 Kural Bazlı Analiz Tamamlandı: seçili kurallar güncel (yeni dosya yok)")
        else:
            if tot_c > 0:
                self.set_status_text(f"📦 Toplu Analiz Hazır: {prof_cnt} profilde toplam {tot_c:,} dosya işlenecek")
            else:
                self.set_status_text(f"📦 Toplu Analiz Tamamlandı: {prof_cnt} profil güncel (yeni dosya yok)")
        if getattr(self, "_auto_open_batch_summary", True):
            self.open_batch_analysis_summary_dialog(summary)

    def open_batch_analysis_summary_dialog(self, summary=None):
        """Toplu analiz sonrası profil bazlı özet tablo penceresini açar."""
        target_sum = summary if summary is not None else getattr(self, "last_analysis_summary", None)
        if not isinstance(target_sum, dict) or not target_sum.get("is_batch"):
            return None
        dlg = BatchAnalysisSummaryDialog(self, target_sum)
        self._last_batch_summary_dialog = dlg
        return dlg

    def start_batch_copy_from_analysis(self):
        """Toplu analiz sonucundaki işaretli görevler için 0-dosyalı profilleri atlayıp CopyProgressDialog'u toplu modda başlatır."""
        summary = getattr(self, "last_analysis_summary", None)
        if not isinstance(summary, dict) or not summary.get("is_batch"):
            return None

        queue_pkg = prepare_batch_copy_queue(summary)
        jobs = queue_pkg.get("jobs", [])
        if not jobs:
            messagebox.showinfo(
                "Kopyalanacak Dosya Yok",
                "Seçili profillerin tamamı güncel veya tüm dosyaların işareti kaldırıldı; kopyalanacak dosya bulunmuyor.",
                parent=self,
            )
            return None

        if hasattr(self, "ensure_target_drives_online"):
            if not self.ensure_target_drives_online(queue_pkg["all_target_paths"]):
                return None

        low_drives = check_disk_space_for_tasks(queue_pkg["disk_space_pairs"])
        if low_drives:
            lines = [
                f"• {d['drive']} — Gerekli (~%5 paylı): {MTPService.format_file_size(d['required_bytes'])}, "
                f"Boş: {MTPService.format_file_size(d['free_bytes'])}"
                for d in low_drives
            ]
            messagebox.showwarning(
                "Yetersiz Disk Alanı",
                "Toplu yedekleme için hedef sürücüde yeterli boş disk alanı bulunmuyor:\n\n" + "\n".join(lines),
                parent=self,
            )
            return None

        first_job = jobs[0]
        return CopyProgressDialog(
            parent=self,
            db=self.db,
            current_device=first_job.device,
            analysis_summary=first_job.summary,
            session_type="PROFILE",
            profile_name=first_job.profile_name,
            profile_options=first_job.profile_options,
            batch_config=queue_pkg,
        )
