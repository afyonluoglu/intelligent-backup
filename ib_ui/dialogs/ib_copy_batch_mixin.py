"""CopyProgressDialog için tek pencerede kesintisiz Toplu Yedekleme (Batch Mode) Mixin'i ve Toplu Özet penceresi."""

from datetime import datetime
import time
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk

from ib_core.ib_batch_engine import (
    STATUS_CANCELLED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_SKIPPED,
    STATUS_UP_TO_DATE,
    BatchProfileRunResult,
)
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import clear_treeview, sync_window_to_parent

BATCH_NEXT_BTN_FG = "#e65100"
BATCH_NEXT_BTN_HOVER = "#bf360c"
BATCH_DONE_BTN_FG = "#2e7d32"
BATCH_DONE_BTN_HOVER = "#1b5e20"


class BatchCopySummaryDialog(ctk.CTkToplevel):
    """Toplu yedekleme sürecindeki tüm profillerin durum, kopyalanan/hatalı dosya, boyut ve süre özetini tablo halinde gösterir."""

    def __init__(self, parent, results):
        """Toplu yedekleme sonuç özet penceresini başlatır."""
        super().__init__(parent)
        self._results = list(results or [])
        self.title("📊 Toplu Yedekleme Sonuç Özeti")
        self.geometry("1000x480")
        self.minsize(820, 360)
        sync_window_to_parent(self, parent)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self._build_ui()
        self._populate_rows()

    def _build_ui(self):
        """Başlık, özet tablo ve alt kapatma çubuğunu oluşturur."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))

        ok_cnt = sum(1 for r in self._results if r.status == STATUS_COMPLETED)
        tot_files = sum(int(r.copied_count or 0) for r in self._results)
        tot_bytes = MTPService.format_file_size(sum(int(r.copied_bytes or 0) for r in self._results))
        ctk.CTkLabel(
            hdr,
            text=f"📊 Toplu Yedekleme Özeti — {ok_cnt} / {len(self._results)} Profil Tamamlandı  •  {tot_files:,} Dosya ({tot_bytes})",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#90caf9",
            anchor="w",
        ).pack(side="left")

        wrap = tk.Frame(self, bg="#222222")
        wrap.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        scroll_y = ttk.Scrollbar(wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("BatchCopySum.Treeview", font=("Segoe UI", 12), rowheight=32)
        apply_treeview_heading_style(
            style, "BatchCopySum.Treeview.Heading", font=("Segoe UI", 11, "bold"), foreground="#90caf9"
        )

        cols = ("profile", "status", "copied", "failed", "size", "duration", "detail")
        self.tree = ttk.Treeview(
            wrap, columns=cols, show="headings", style="BatchCopySum.Treeview", yscrollcommand=scroll_y.set
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)

        for cid, lbl, width, anc in (
            ("profile", "Profil Adı", 190, "w"),
            ("status", "Durum", 145, "center"),
            ("copied", "📄 Kopyalanan", 105, "e"),
            ("failed", "❌ Hatalı", 85, "e"),
            ("size", "📦 Boyut", 110, "e"),
            ("duration", "⏱️ Süre", 85, "e"),
            ("detail", "Detay / Açıklama", 240, "w"),
        ):
            self.tree.heading(cid, text=lbl, anchor=anc)
            self.tree.column(cid, width=width, anchor=anc)

        self.tree.tag_configure("st_ok", foreground="#a5d6a7")
        self.tree.tag_configure("st_up", foreground="#90a4ae")
        self.tree.tag_configure("st_warn", foreground="#ff9800")
        self.tree.tag_configure("st_err", foreground="#ef5350")
        self.tree.tag_configure("st_wait", foreground="#b0bec5")
        self.tree.tag_configure("st_total", foreground="#90caf9", font=("Segoe UI", 12, "bold"))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(2, 14))
        ctk.CTkButton(
            footer, text="Kapat (ESC)", width=120, height=34, fg_color="#1f538d", hover_color="#14375e",
            command=self.destroy,
        ).pack(side="right")

    def _populate_rows(self):
        """Tüm profil sonuçlarını ve en alta TOPLAM satırını yazar."""
        st_map = {
            STATUS_COMPLETED: ("✅ Tamamlandı", "st_ok"),
            STATUS_UP_TO_DATE: ("⚪ Güncel (Atlandı)", "st_up"),
            STATUS_SKIPPED: ("⚠️ Atlandı", "st_warn"),
            STATUS_CANCELLED: ("🛑 İptal Edildi", "st_warn"),
            STATUS_FAILED: ("❌ Hatalı", "st_err"),
            "PENDING": ("⏳ Bekliyor", "st_wait"),
        }
        tot_c = tot_f = tot_b = 0
        tot_dur = 0.0
        for res in self._results:
            lbl, tag = st_map.get(res.status, (res.status, "st_ok"))
            c = int(res.copied_count or 0)
            f = int(res.failed_count or 0)
            b = int(res.copied_bytes or 0)
            d = float(res.duration_sec or 0.0)
            tot_c += c
            tot_f += f
            tot_b += b
            tot_dur += d
            dur_str = f"{d:.1f} sn" if d > 0 else "-"
            self.tree.insert(
                "", "end",
                values=(res.profile_name, lbl, f"{c:,}", f"{f:,}", MTPService.format_file_size(b), dur_str, res.message or "-"),
                tags=(tag,),
            )

        self.tree.insert(
            "", "end",
            values=(
                "TOPLAM", f"{len(self._results)} Profil", f"{tot_c:,}", f"{tot_f:,}",
                MTPService.format_file_size(tot_b), f"{tot_dur:.1f} sn", "",
            ),
            tags=("st_total",),
        )


class CopyBatchMixin:
    """CopyProgressDialog penceresine çoklu profil kuyruğu, üst Toplu Şerit, iptal/hata izolasyonu ve Sonraki/Bitti/Kapat durum makinesini kazandırır."""

    def _init_batch_state(self, batch_config):
        """batch_config verilmişse toplu yedekleme kuyruk durum değişkenlerini ve ana pencere kapatma korumasını başlatır."""
        self.is_batch_mode = bool(isinstance(batch_config, dict) and batch_config.get("jobs"))
        self._batch_jobs = list(batch_config.get("jobs", [])) if self.is_batch_mode else []
        self._batch_pre_results = list(batch_config.get("pre_results", [])) if self.is_batch_mode else []
        self._batch_results = []
        self._batch_wait_after_each = bool(batch_config.get("wait_after_each", False)) if self.is_batch_mode else False
        self._batch_index = 0
        self._batch_waiting_next = False
        self._batch_all_done = False
        self._batch_abort_all = False
        self._batch_auto_after_id = None
        self._batch_auto_delay_ms = int(batch_config.get("auto_delay_ms", 600)) if self.is_batch_mode else 600
        self._batch_job_started_at = time.monotonic()
        self._batch_total_copied_files = 0
        self._batch_total_copied_bytes = 0
        self._batch_bg_op_held = False

        if self.is_batch_mode:
            first_job = self._batch_jobs[0]
            self.current_device = first_job.device
            self.summary = first_job.summary
            self.tasks = list(first_job.tasks)
            self.session_type = "PROFILE"
            self.profile_name = first_job.profile_name
            self.profile_options = dict(first_job.profile_options or {})
            self._acquire_batch_bg_op()
            self.bind("<Destroy>", self._on_batch_dialog_destroy, add="+")

    def _acquire_batch_bg_op(self):
        """Toplu yedekleme sürerken ana pencerenin yanlışlıkla kapatılmasını önlemek için _active_bg_ops sayacını artırır."""
        if self._batch_bg_op_held or self.app_ref is None:
            return
        cur = int(getattr(self.app_ref, "_active_bg_ops", 0) or 0)
        setattr(self.app_ref, "_active_bg_ops", cur + 1)
        self._batch_bg_op_held = True

    def _release_batch_bg_op(self):
        """Toplu yedekleme bittiğinde veya pencere kapandığında _active_bg_ops sayacını güvenli biçimde geri azaltır."""
        if not getattr(self, "_batch_bg_op_held", False) or self.app_ref is None:
            return
        cur = int(getattr(self.app_ref, "_active_bg_ops", 0) or 0)
        setattr(self.app_ref, "_active_bg_ops", max(0, cur - 1))
        self._batch_bg_op_held = False

    def _on_batch_dialog_destroy(self, event):
        """Pencere yok edilirken bekleyen zamanlayıcıyı ve _active_bg_ops kilidini temizler."""
        if event.widget is self:
            if self._batch_auto_after_id is not None:
                try:
                    self.after_cancel(self._batch_auto_after_id)
                except Exception:
                    pass
                self._batch_auto_after_id = None
            self._release_batch_bg_op()

    def _build_batch_banner(self):
        """Yalnızca toplu modda pencerenin en üstünde aktif profil, özet düğmesi ve genel kuyruk ilerleme şeridini oluşturur."""
        if not getattr(self, "is_batch_mode", False):
            return
        self.batch_banner = ctk.CTkFrame(self, fg_color="#1b263b", corner_radius=8)
        self.batch_banner.pack(fill="x", padx=15, pady=(12, 2))

        top_row = ctk.CTkFrame(self.batch_banner, fg_color="transparent")
        top_row.pack(fill="x", padx=12, pady=(8, 4))

        self.batch_profile_label = ctk.CTkLabel(
            top_row,
            text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#90caf9",
            anchor="w",
        )
        self.batch_profile_label.pack(side="left", fill="x", expand=True)

        self.batch_summary_btn = ctk.CTkButton(
            top_row,
            text="📊 Toplu Özet",
            width=112,
            height=26,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.open_batch_copy_summary_dialog,
        )
        self.batch_summary_btn.pack(side="right", padx=(10, 0))

        self.batch_counts_label = ctk.CTkLabel(
            top_row,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#e0e0e0",
            anchor="e",
        )
        self.batch_counts_label.pack(side="right", padx=(8, 0))

        self.batch_progress_bar = ctk.CTkProgressBar(self.batch_banner, height=10, progress_color="#fb8c00")
        self.batch_progress_bar.pack(fill="x", padx=12, pady=(0, 8))
        self.batch_progress_bar.set(0.0)

        self._update_batch_banner()

    def get_all_batch_summary_results(self):
        """Atlanan/güncel profiller, tamamlananlar ve henüz bekleyen profillerin birleşik sonuç listesini döndürür."""
        combined = list(self._batch_pre_results) + list(self._batch_results)
        done_names = {r.profile_name for r in self._batch_results}
        for job in self._batch_jobs[len(self._batch_results):]:
            if job.profile_name not in done_names:
                combined.append(BatchProfileRunResult(
                    profile_name=job.profile_name,
                    status="PENDING",
                    message=f"{job.total_copy_count} dosya bekliyor",
                ))
        return combined

    def open_batch_copy_summary_dialog(self):
        """Toplu yedekleme sonuç özeti penceresini açar."""
        dlg = BatchCopySummaryDialog(self, self.get_all_batch_summary_results())
        self._last_batch_copy_summary_dialog = dlg
        return dlg

    def _update_batch_banner(self):
        """Aktif profil sırası, pencere başlığı, kuyruk ilerleme çubuğu ve özet sayaçlarını günceller."""
        if not getattr(self, "is_batch_mode", False):
            return
        total_jobs = len(self._batch_jobs)
        cur_num = min(self._batch_index + 1, total_jobs)
        cur_name = self.profile_name or ""

        self.title(f"🚀 Toplu Yedekleme ({cur_num}/{total_jobs}) — {cur_name}")
        if hasattr(self, "batch_profile_label"):
            remaining = max(0, total_jobs - cur_num)
            rem_txt = f"  (⏳ {remaining} profil kaldı)" if remaining > 0 else "  (Son profil)"
            self.batch_profile_label.configure(
                text=f"📦 Toplu Yedekleme — Profil {cur_num} / {total_jobs}: {cur_name}{rem_txt}"
            )

        all_res = list(self._batch_pre_results) + list(self._batch_results)
        ok_cnt = sum(1 for r in all_res if r.status == STATUS_COMPLETED)
        up_cnt = sum(1 for r in all_res if r.status == STATUS_UP_TO_DATE)
        skip_cnt = sum(1 for r in all_res if r.status in (STATUS_SKIPPED, STATUS_CANCELLED))
        err_cnt = sum(1 for r in all_res if r.status == STATUS_FAILED)

        parts = [f"✅ {ok_cnt}"]
        if up_cnt > 0:
            parts.append(f"⚪ {up_cnt} Güncel")
        if skip_cnt > 0:
            parts.append(f"⚠️ {skip_cnt}")
        if err_cnt > 0:
            parts.append(f"❌ {err_cnt}")
        if hasattr(self, "batch_counts_label"):
            self.batch_counts_label.configure(text="   ".join(parts))

        if hasattr(self, "batch_progress_bar") and total_jobs > 0:
            done_jobs = len(self._batch_results)
            self.batch_progress_bar.set(min(max(done_jobs / total_jobs, 0.0), 1.0))

    def _configure_batch_primary_button_running(self):
        """Toplu modda aktif profil çalışırken sağ alt aksiyon düğmesini pasif duruma getirir."""
        if not getattr(self, "is_batch_mode", False) or not hasattr(self, "close_btn"):
            return
        has_next = (self._batch_index + 1) < len(self._batch_jobs)
        if self._batch_wait_after_each:
            lbl = "⏭️ Sonraki" if has_next else "✅ Bitti"
        else:
            lbl = "Kapat"
        self.close_btn.configure(
            text=lbl,
            state="disabled",
            fg_color="#4a4d52",
            hover_color="#4a4d52",
            width=120,
            command=self._on_batch_primary_action,
        )

    def _handle_batch_cancel_request(self):
        """Toplu modda İptal Et tıklandığında yalnızca aktif profili atlama veya tüm kuyruğu durdurma seçeneği sunar."""
        has_next = (self._batch_index + 1) < len(self._batch_jobs)
        if not has_next:
            self._batch_abort_all = True
            return True

        remaining = len(self._batch_jobs) - (self._batch_index + 1)
        ans = messagebox.askyesnocancel(
            "Toplu Yedeklemeyi Durdur",
            f"'{self.profile_name}' profili durdurulsun mu?\n\n"
            f"• Evet: Yalnızca bu profili iptal et, kalan {remaining} profile devam et\n"
            "• Hayır: Tüm toplu yedekleme kuyruğunu tamamen durdur\n"
            "• İptal: Vazgeç ve kopyalamaya devam et",
            icon="warning",
            parent=self,
        )
        if ans is None:
            return False
        self._batch_abort_all = not bool(ans)
        return True

    def _handle_batch_window_close(self):
        """Toplu modda pencere çarpı (X) ile kapatılmak istendiğinde bekleyen profiller için onay ister."""
        if self._batch_all_done:
            self.destroy()
            return True
        if self._batch_waiting_next or self._batch_auto_after_id is not None:
            if self._batch_auto_after_id is not None:
                try:
                    self.after_cancel(self._batch_auto_after_id)
                except Exception:
                    pass
                self._batch_auto_after_id = None
            remaining = max(0, len(self._batch_jobs) - (self._batch_index + 1))
            if remaining > 0:
                if not messagebox.askyesno(
                    "Toplu Yedeklemeyi Sonlandır",
                    f"Sırada bekleyen {remaining} profil daha var.\n\n"
                    "Kalan profilleri iptal edip pencereyi kapatmak istiyor musunuz?",
                    icon="warning",
                    parent=self,
                ):
                    if not self._batch_wait_after_each:
                        self._batch_auto_after_id = self.after(200, self.advance_to_next_batch_profile)
                    return True
                for rem_job in self._batch_jobs[self._batch_index + 1:]:
                    self._batch_results.append(BatchProfileRunResult(
                        profile_name=rem_job.profile_name,
                        status=STATUS_CANCELLED,
                        message="Pencere kapatıldığı için iptal edildi",
                    ))
            self._batch_all_done = True
            self._release_batch_bg_op()
            self.destroy()
            return True
        return False

    def _on_batch_primary_action(self):
        """Toplu moddaki sağ alt aksiyon düğmesine (Sonraki / Bitti / Kapat) tıklandığında ilgili geçişi yürütür."""
        if not getattr(self, "is_batch_mode", False):
            self.destroy()
            return
        if self._batch_waiting_next and not self._batch_all_done:
            self.advance_to_next_batch_profile()
            return
        self.destroy()

    def _finalize_all_batch_done(self):
        """Toplu kuyruk tamamen bittiğinde (veya tümü iptal edildiğinde) son düğmeyi, özeti ve ana ekranı günceller."""
        self._batch_waiting_next = False
        self._batch_all_done = True
        self._release_batch_bg_op()
        self._update_batch_banner()

        self.pause_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
        self.cancel_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
        if hasattr(self, "batch_summary_btn"):
            self.batch_summary_btn.configure(fg_color="#1f538d", hover_color="#14375e")
        final_btn_lbl = "✅ Bitti" if self._batch_wait_after_each else "Kapat"
        self.close_btn.configure(
            text=final_btn_lbl,
            state="normal",
            fg_color=BATCH_DONE_BTN_FG,
            hover_color=BATCH_DONE_BTN_HOVER,
            width=120,
            command=self._on_batch_primary_action,
        )
        if hasattr(self.app_ref, "on_backup_completed_callback"):
            self.app_ref.on_backup_completed_callback(
                self._batch_total_copied_files, self._batch_total_copied_bytes
            )
        if hasattr(self.app_ref, "set_status_text"):
            ok_cnt = sum(1 for r in self._batch_results if r.status == STATUS_COMPLETED)
            tot_p = len(self._batch_pre_results) + len(self._batch_results)
            sz_str = MTPService.format_file_size(self._batch_total_copied_bytes)
            self.app_ref.set_status_text(
                f"📦 Toplu Yedekleme Tamamlandı: {ok_cnt}/{tot_p} profil, {self._batch_total_copied_files:,} dosya ({sz_str})"
            )

    def _handle_batch_profile_finished(self, final_status, error_msg=""):
        """Toplu modda bir profil tamamlandığında sonucu kaydeder ve beklemeli/otomatik geçişi uygular."""
        elapsed = max(0.0, time.monotonic() - getattr(self, "_batch_job_started_at", time.monotonic()))
        if final_status == "FAILED":
            st = STATUS_FAILED
            msg = error_msg or "Kopyalama hatası"
        elif final_status == "CANCELLED":
            st = STATUS_CANCELLED
            msg = f"Durduruldu ({self.copied_files_count} kopyalandı)"
        else:
            st = STATUS_COMPLETED
            msg = (
                f"{self.copied_files_count} dosya kopyalandı ({self.failed_files_count} hatalı)"
                if self.failed_files_count > 0
                else f"{self.copied_files_count} dosya kopyalandı"
            )

        self._batch_results.append(BatchProfileRunResult(
            profile_name=self.profile_name,
            status=st,
            copied_count=self.copied_files_count,
            failed_count=self.failed_files_count,
            copied_bytes=self.copied_bytes_total,
            duration_sec=elapsed,
            session_id=self.session_id,
            message=msg,
        ))
        self._batch_total_copied_files += self.copied_files_count
        self._batch_total_copied_bytes += self.copied_bytes_total
        self._update_batch_banner()

        if self._batch_abort_all:
            for rem_job in self._batch_jobs[self._batch_index + 1:]:
                self._batch_results.append(BatchProfileRunResult(
                    profile_name=rem_job.profile_name,
                    status=STATUS_CANCELLED,
                    message="Toplu işlem kullanıcı tarafından iptal edildi",
                ))
            self._finalize_all_batch_done()
            return

        has_next = (self._batch_index + 1) < len(self._batch_jobs)
        if has_next:
            next_name = self._batch_jobs[self._batch_index + 1].profile_name
            if self._batch_wait_after_each:
                self._batch_waiting_next = True
                self.pause_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
                self.cancel_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
                self.close_btn.configure(
                    text="⏭️ Sonraki",
                    state="normal",
                    fg_color=BATCH_NEXT_BTN_FG,
                    hover_color=BATCH_NEXT_BTN_HOVER,
                    width=130,
                    command=self._on_batch_primary_action,
                )
                cur_msg = self.current_action_label.cget("text")
                self.current_action_label.configure(
                    text=f"{cur_msg}  —  Sıradaki: {next_name} (İsterseniz açıklama yazıp 'Sonraki' tuşuna basın)"
                )
            else:
                self._batch_waiting_next = False
                self.pause_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
                self.cancel_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
                self.close_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
                self.current_action_label.configure(
                    text=f"'{self.profile_name}' tamamlandı — sıradaki profile geçiliyor: {next_name}..."
                )
                delay = max(0, int(self._batch_auto_delay_ms))
                if delay == 0:
                    self.advance_to_next_batch_profile()
                else:
                    self._batch_auto_after_id = self.after(delay, self.advance_to_next_batch_profile)
            return

        self._finalize_all_batch_done()

    def advance_to_next_batch_profile(self):
        """Kuyruktaki bir sonraki profile geçer, tablo/sayaç/açıklama durumunu sıfırlar ve kopyalamayı başlatır."""
        if not getattr(self, "is_batch_mode", False) or not self.winfo_exists():
            return False
        if self._batch_auto_after_id is not None:
            try:
                self.after_cancel(self._batch_auto_after_id)
            except Exception:
                pass
            self._batch_auto_after_id = None

        next_idx = self._batch_index + 1
        if next_idx >= len(self._batch_jobs):
            self._batch_all_done = True
            return False

        self._batch_index = next_idx
        self._batch_waiting_next = False
        job = self._batch_jobs[self._batch_index]

        self.current_device = job.device
        self.summary = job.summary
        self.tasks = list(job.tasks)
        self.session_type = "PROFILE"
        self.profile_name = job.profile_name
        opts = dict(job.profile_options or {})
        self.profile_options = opts
        self.versioning_enabled = bool(opts.get("versioning_enabled", True))
        self.session_dt_str = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        try:
            self.retry_count = max(0, min(10, int(opts.get("retry_count", 2))))
        except (TypeError, ValueError):
            self.retry_count = 2
        try:
            self.retry_delay_sec = max(1, min(30, int(opts.get("retry_delay_sec", 2))))
        except (TypeError, ValueError):
            self.retry_delay_sec = 2

        self.total_files_planned = len(self.tasks)
        self.total_bytes_planned = int(job.total_copy_bytes or 0)
        self.copied_files_count = 0
        self.failed_files_count = 0
        self.copied_bytes_total = 0
        self.pause_started_at = None
        self.total_paused_seconds = 0.0
        self.pause_event.set()
        self.cancel_requested = False
        self.is_finished = False
        self.session_id = None
        self._batch_job_started_at = time.monotonic()

        while not self._ui_queue.empty():
            try:
                self._ui_queue.get_nowait()
            except Exception:
                break

        clear_treeview(self.copied_tree)
        self.progress_bar.set(0.0)
        self.percent_label.configure(text="%0")
        self.copied_count_label.configure(text=f"0 / {self.total_files_planned} Dosya")
        self.copied_size_label.configure(text=f"0 B / {MTPService.format_file_size(self.total_bytes_planned)}")
        self.current_action_label.configure(text=f"⏳ '{self.profile_name}' yedeklemesi hazırlanıyor...")

        self.session_notes_btn.configure(
            text="📝 Yedek için Açıklama Hazırla",
            fg_color="#37474f",
            hover_color="#455a64",
            state="normal",
        )
        self.pause_btn.configure(
            text="⏸️ Duraklat", state="normal", fg_color="#e65100", hover_color="#bf360c"
        )
        self.cancel_btn.configure(
            text="⏹️ İptal Et", state="normal", fg_color="#b71c1c", hover_color="#7f0000"
        )
        self._configure_batch_primary_button_running()
        self._update_batch_banner()
        self.start_copy_process()
        return True
