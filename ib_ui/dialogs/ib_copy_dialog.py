import os
import queue
import shutil
import time
from threading import Thread, Event
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk
import pythoncom
import win32com.client
from datetime import datetime
from ib_core.ib_copy_engine import BackupCopyEngine
from ib_core.ib_usb_resolver import collect_session_target_usb_info
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService

_logger = get_logger("ib_copy_dialog")
from ib_ui.dialogs.ib_copy_batch_mixin import CopyBatchMixin
from ib_ui.dialogs.ib_row_detail_dialog import bind_treeview_row_details
from ib_core.ib_safety_utils import atomic_copy_file
from ib_core.ib_version_manager import VersionManager
from ib_ui.explorer.ib_window_utils import bind_treeview_column_widths
from ib_ui.viewers.ib_md_menu_mixin import open_session_notes_editor


class CopyProgressDialog(ctk.CTkToplevel, CopyBatchMixin):
    """Analizde tespit edilen dosyaları canlı ilerleme, toplam sayı/boyut sayaçları ve Duraklat/İptal desteğiyle kopyalayan pencere."""

    def __init__(
        self,
        parent,
        db,
        current_device,
        analysis_summary,
        session_type="MANUAL",
        profile_name="",
        profile_options=None,
        batch_config=None,
    ):
        """Kopyalama ilerleme penceresini (tekil veya toplu modda) başlatır ve kopyalama iş parçacığını tetikler."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = db
        self.current_device = current_device
        self.summary = analysis_summary
        self.tasks = list(analysis_summary.get("tasks", []))
        self.session_type = session_type
        self.profile_name = profile_name
        opts = profile_options if isinstance(profile_options, dict) else {}
        self.profile_options = dict(opts)
        self._init_batch_state(batch_config)
        opts = self.profile_options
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
        self.total_bytes_planned = int(self.summary.get("total_copy_bytes", 0))
        self.copied_files_count = 0
        self.failed_files_count = 0
        self.copied_bytes_total = 0

        self.pause_event = Event()
        self.pause_event.set()  # Başlangıçta duraklatılmamış (çalışır durumda)
        self.pause_started_at = None
        self.total_paused_seconds = 0.0
        self._cancel_event = Event()
        self.is_finished = False
        self.session_id = None
        self._ui_queue = queue.Queue()
        self._ui_poll_after_id = None

        self.title("🚀 Dosya Kopyalama ve Yedekleme İlerlemesi")
        self.geometry("1020x650")
        self.minsize(900, 560)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.on_window_close)

        self.build_ui()
        self.start_copy_process()

    @property
    def cancel_requested(self):
        """İş parçacığı güvenli iptal bayrağının (threading.Event) durumunu döndürür."""
        return self._cancel_event.is_set()

    @cancel_requested.setter
    def cancel_requested(self, value):
        """İş parçacığı güvenli iptal bayrağını ayarlar veya temizler."""
        if value:
            self._cancel_event.set()
        else:
            self._cancel_event.clear()

    def build_ui(self):
        """Kopyalama penceresinin (toplu moddaysa üst şeridini) sayaç kartlarını, ilerleme çubuğunu, canlı listeyi ve kontrol butonlarını oluşturur."""
        self._build_batch_banner()

        # 1. Üst Durum ve İlerleme Kartı
        top_card = ctk.CTkFrame(self)
        top_card.pack(fill="x", padx=15, pady=(8 if self.is_batch_mode else 12, 6))

        self.current_action_label = ctk.CTkLabel(
            top_card,
            text="⏳ Kopyalama işlemi hazırlanıyor...",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w"
        )
        self.current_action_label.pack(fill="x", padx=14, pady=(10, 6))

        prog_row = ctk.CTkFrame(top_card, fg_color="transparent")
        prog_row.pack(fill="x", padx=14, pady=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(prog_row, height=18)
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self.progress_bar.set(0.0)

        self.percent_label = ctk.CTkLabel(
            prog_row,
            text="%0",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=55
        )
        self.percent_label.pack(side="right")

        # 2. Sayaç Kartları (Kopyalanan Toplam Dosya Sayısı & Kopyalanan Toplam Boyut)
        stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        stats_frame.pack(fill="x", padx=15, pady=6)

        # Sol Kart: Toplam Kopyalanan Dosya Sayısı
        count_card = ctk.CTkFrame(stats_frame, fg_color="#1b3a24", corner_radius=10)
        count_card.pack(side="left", fill="x", expand=True, padx=(0, 6))

        ctk.CTkLabel(
            count_card,
            text="📄 Şu Ana Kadar Kopyalanan Toplam Dosya Sayısı",
            font=ctk.CTkFont(size=12),
            text_color="#a5d6a7"
        ).pack(padx=12, pady=(8, 2))

        self.copied_count_label = ctk.CTkLabel(
            count_card,
            text=f"0 / {self.total_files_planned} Dosya",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#ffffff"
        )
        self.copied_count_label.pack(padx=12, pady=(0, 10))

        # Sağ Kart: Toplam Kopyalanan Dosya Boyutu
        size_card = ctk.CTkFrame(stats_frame, fg_color="#17385c", corner_radius=10)
        size_card.pack(side="left", fill="x", expand=True, padx=(6, 0))

        ctk.CTkLabel(
            size_card,
            text="📦 Şu Ana Kadar Kopyalanan Toplam Dosya Boyutu",
            font=ctk.CTkFont(size=12),
            text_color="#90caf9"
        ).pack(padx=12, pady=(8, 2))

        planned_size_str = MTPService.format_file_size(self.total_bytes_planned)
        self.copied_size_label = ctk.CTkLabel(
            size_card,
            text=f"0 B / {planned_size_str}",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#ffffff"
        )
        self.copied_size_label.pack(padx=12, pady=(0, 10))

        # 3. Orta Bölüm: Kopyalanan Dosyalar Canlı Tablosu
        list_card = ctk.CTkFrame(self)
        list_card.pack(fill="both", expand=True, padx=15, pady=6)

        ctk.CTkLabel(
            list_card,
            text="📋 Kopyalanan Dosyalar Listesi:",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=12, pady=(8, 4))

        tree_container = tk.Frame(list_card, bg="#2b2b2b")
        tree_container.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        scroll_y = ttk.Scrollbar(tree_container)
        scroll_y.pack(side="right", fill="y")


        style = ttk.Style()
        style.configure(
            "CopyDialog.Treeview",
            font=("Segoe UI", 14),
            rowheight=34  # 14 pt yazı için satır yüksekliği (isteğe bağlı)
        )

        apply_treeview_heading_style(
            style, "CopyDialog.Treeview.Heading", font=("Segoe UI", 14, "bold"), foreground="#90caf9"
        )

        self.copied_tree = ttk.Treeview(
            tree_container,
            columns=("no", "filename", "size", "action", "target"),
            show="headings",
            style="CopyDialog.Treeview",
            yscrollcommand=scroll_y.set
        )
        self.copied_tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.copied_tree.yview)

        self.copied_tree.heading("no", text="#")
        self.copied_tree.heading("filename", text="Dosya Adı")
        self.copied_tree.heading("size", text="Boyut")
        self.copied_tree.heading("action", text="Durum")
        self.copied_tree.heading("target", text="Hedef Klasör")

        self.copied_tree.column("no", width=55, anchor="center")
        self.copied_tree.column("filename", width=320, anchor="w")
        self.copied_tree.column("size", width=110, anchor="e")
        self.copied_tree.column("action", width=130, anchor="center")
        self.copied_tree.column("target", width=330, anchor="w")
        bind_treeview_column_widths(self.copied_tree, self.db, "copy_dialog_col_widths")
        bind_treeview_row_details(self.copied_tree, self, title="Kopyalanan Dosya Detayı")

        # 4. Alt Kontrol Barı (Duraklat, İptal Et, Klasörü Aç, Kapat)
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=15, pady=(4, 12))

        self.open_target_btn = ctk.CTkButton(
            footer,
            text="📂 Hedef Klasörü Aç",
            fg_color="#1f538d",
            hover_color="#14375e",
            width=165,
            command=self.open_target_in_explorer
        )
        self.open_target_btn.pack(side="left", padx=4)

        self.session_notes_btn = ctk.CTkButton(
            footer,
            text="📝 Yedek için Açıklama Hazırla",
            fg_color="#37474f",
            hover_color="#455a64",
            width=210,
            command=self.open_session_notes_dialog
        )
        self.session_notes_btn.pack(side="left", padx=6)

        self.close_btn = ctk.CTkButton(
            footer,
            text="Kapat",
            fg_color="#4a4d52",
            hover_color="#4a4d52",
            width=110,
            state="disabled",
            command=self.destroy
        )
        self.close_btn.pack(side="right", padx=(8, 0))
        if self.is_batch_mode:
            self._configure_batch_primary_button_running()

        self.cancel_btn = ctk.CTkButton(
            footer,
            text="⏹️ İptal Et",
            fg_color="#b71c1c",
            hover_color="#7f0000",
            width=130,
            command=self.request_cancel
        )
        self.cancel_btn.pack(side="right", padx=6)

        self.pause_btn = ctk.CTkButton(
            footer,
            text="⏸️ Duraklat",
            fg_color="#e65100",
            hover_color="#bf360c",
            width=140,
            command=self.toggle_pause
        )
        self.pause_btn.pack(side="right", padx=6)

    def toggle_pause(self):
        """Kopyalama işlemini duraklatır veya kaldığı yerden devam ettirir."""
        if self.is_finished:
            return
        if self.pause_event.is_set():
            self.pause_started_at = time.monotonic()
            self.pause_event.clear()
            self.pause_btn.configure(text="▶️ Devam Et", fg_color="#2e7d32", hover_color="#1b5e20")
            self.current_action_label.configure(text="⏸️ İşlem duraklatıldı. Devam etmek için 'Devam Et' tuşuna basın.")
        else:
            if self.pause_started_at is not None:
                self.total_paused_seconds += max(time.monotonic() - self.pause_started_at, 0.0)
                self.pause_started_at = None
            self.pause_event.set()
            self.pause_btn.configure(text="⏸️ Duraklat", fg_color="#e65100", hover_color="#bf360c")
            self.current_action_label.configure(text="▶️ Kopyalama işlemine devam ediliyor...")

    def request_cancel(self):
        """Kopyalama işlemini güvenli şekilde iptal etmek için işaretler."""
        if self.is_finished:
            if not self.is_batch_mode:
                self.destroy()
            return
        if self.is_batch_mode and not self._handle_batch_cancel_request():
            return
        if self.pause_started_at is not None:
            self.total_paused_seconds += max(time.monotonic() - self.pause_started_at, 0.0)
            self.pause_started_at = None
        self.cancel_requested = True
        self.pause_event.set()
        self.cancel_btn.configure(state="disabled", text="İptal Ediliyor...")
        self.current_action_label.configure(text="🛑 Mevcut dosya tamamlandıktan sonra işlem iptal edilecek...")

    def on_window_close(self):
        """Pencere çarpı tuşuyla kapatılmak istendiğinde çalışır; iptal askıda kalırsa zorla kapatma seçeneği sunar."""
        if self.is_batch_mode and self._handle_batch_window_close():
            return
        if not self.is_finished:
            if self.cancel_requested:
                if messagebox.askyesno(
                    "Pencereyi Zorla Kapat",
                    "İptal isteği zaten gönderildi ancak mevcut dosya/MTP aktarımı henüz yanıt vermedi.\n\n"
                    "Pencereyi zorla kapatmak istiyor musunuz?",
                    parent=self,
                ):
                    self.is_finished = True
                    self.destroy()
                return
            self.request_cancel()
        else:
            self.destroy()

    def start_copy_process(self):
        """Veritabanında yedekleme oturumu açar ve arka plan kopyalama iş parçacığını başlatır."""
        dev_name = self.current_device["name"] if self.current_device else ""
        base_dev_type = self.current_device.get("type", "MTP") if self.current_device else "MTP"
        src_types = {
            t.get("source_type")
            for t in self.tasks
            if t.get("source_type") and t.get("source_type") != "TARGET_CLEANUP"
        }
        if len(src_types) > 1:
            dev_type = "HYBRID"
        elif len(src_types) == 1:
            dev_type = next(iter(src_types))
        else:
            dev_type = base_dev_type

        try:
            usb_info = collect_session_target_usb_info(self.tasks, db=self.db)
            self.session_id = self.db.start_backup_session(
                session_type=self.session_type,
                profile_name=self.profile_name,
                device_name=dev_name,
                summary_stats=self.summary,
                device_type=dev_type,
                target_usb_info=usb_info,
            )
            self._schedule_ui_drain()
            worker = Thread(target=self.copy_worker_thread, daemon=True)
            worker.start()
        except Exception as exc:
            self.after(0, self.on_copy_fatal_error, str(exc))

    def _resolve_local_source_dir(self, src_parts, get_shell, local_dir_cache):
        """Yerel/USB disk görevleri için kaynak klasörün gerçek dosya sistemi yolunu döndürür; MTP ise None döner."""
        return BackupCopyEngine.resolve_local_source_dir(
            src_parts, get_shell, local_dir_cache, current_device=self.current_device
        )

    def copy_worker_thread(self):
        """Arka plan kopyalama işlemini arayüzden bağımsız BackupCopyEngine üzerinden yürütür."""
        res = BackupCopyEngine.run(
            db=self.db,
            current_device=self.current_device,
            tasks=self.tasks,
            session_id=self.session_id,
            profile_name=self.profile_name,
            profile_options=self.profile_options,
            session_dt_str=self.session_dt_str,
            retry_count=self.retry_count,
            retry_delay_sec=self.retry_delay_sec,
            pause_event=self.pause_event,
            cancel_check=lambda: self.cancel_requested,
            paused_seconds_fn=lambda: self.total_paused_seconds,
            status_cb=lambda msg: self._ui_queue.put(("STATUS", msg)),
            row_cb=lambda task, ok, err: self._ui_queue.put(("ROW", task, ok, err)),
        )
        if res.status == "FAILED":
            self.after(0, self.on_copy_fatal_error, res.error_message)
        else:
            self.after(0, self.on_copy_all_finished, res.status)

    def _schedule_ui_drain(self):
        """Kopyalama kuyruğundaki arayüz güncellemelerini 60 ms aralıklarla toplu işler."""
        if not self.winfo_exists():
            return
        self._drain_ui_queue(max_items=50)
        if not self.is_finished:
            self._ui_poll_after_id = self.after(60, self._schedule_ui_drain)

    def _drain_ui_queue(self, max_items=50, drain_all=False):
        """Arka plan kopyalama kuyruğundan gelen durum ve satır kayıtlarını arayüze topluca yansıtır."""
        if not self.winfo_exists():
            return
        latest_status = None
        last_row_id = None
        processed_rows = 0
        limit = None if drain_all else max(1, int(max_items))

        while limit is None or processed_rows < limit:
            try:
                item = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            kind = item[0]
            if kind == "STATUS":
                latest_status = item[1]
            elif kind == "ROW":
                _, task, success, error_msg = item
                if success:
                    self.copied_files_count += 1
                    self.copied_bytes_total += int(task.get("size_bytes", 0))
                    if task.get("action") == "NEW":
                        action_label = "🆕 Yeni Kopyalandı"
                    elif task.get("action") == "DELETED":
                        action_label = "🗑️ Silinen Korundu (_ib_versions)"
                    else:
                        action_label = "🔄 Güncellendi (Sürüm Korundu)" if task.get("versioned") else "🔄 Güncellendi"
                else:
                    self.failed_files_count += 1
                    action_label = f"❌ Hata: {error_msg[:25]}"
                processed = self.copied_files_count + self.failed_files_count
                last_row_id = self.copied_tree.insert(
                    "", "end",
                    values=(processed, task.get("name", ""), task.get("size_str", "0 B"), action_label, task.get("dest_folder", ""))
                )
                processed_rows += 1

        if latest_status and not self.is_finished:
            self.current_action_label.configure(text=latest_status)
        if processed_rows > 0:
            processed = self.copied_files_count + self.failed_files_count
            ratio = (processed / self.total_files_planned) if self.total_files_planned > 0 else 1.0
            self.progress_bar.set(min(max(ratio, 0.0), 1.0))
            self.percent_label.configure(text=f"%{int(ratio * 100)}")
            self.copied_count_label.configure(text=f"{self.copied_files_count} / {self.total_files_planned} Dosya")
            copied_str = MTPService.format_file_size(self.copied_bytes_total)
            planned_str = MTPService.format_file_size(max(self.total_bytes_planned, self.copied_bytes_total))
            self.copied_size_label.configure(text=f"{copied_str} / {planned_str}")
            if last_row_id:
                self.copied_tree.see(last_row_id)

    def _finalize_action_buttons(self):
        """İşlem sonlandığında Duraklat/İptal Et butonlarını griye çevirir ve yalnızca Kapat butonunu aktif yeşil bırakır."""
        self.pause_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
        self.cancel_btn.configure(state="disabled", fg_color="#4a4d52", hover_color="#4a4d52")
        self.close_btn.configure(state="normal", fg_color="#2e7d32", hover_color="#1b5e20")

    def on_copy_all_finished(self, final_status):
        """Tüm kopyalama işlemi tamamlandığında arayüzü günceller ve hedef klasörü Windows Gezgini'nde açar."""
        if not self.winfo_exists():
            return
        self._drain_ui_queue(drain_all=True)
        self.is_finished = True
        self._finalize_action_buttons()

        if final_status == "CANCELLED":
            msg = f"⚠️ İşlem kullanıcı tarafından durduruldu. ({self.copied_files_count} dosya kopyalandı)"
            self.current_action_label.configure(text=msg)
        else:
            self.progress_bar.set(1.0)
            self.percent_label.configure(text="%100")
            msg = (
                f"Tamamlandı! Toplam {self.copied_files_count} dosya "
                f"({MTPService.format_file_size(self.copied_bytes_total)}) başarıyla kopyalandı."
            )
            if self.failed_files_count > 0:
                msg += f" ({self.failed_files_count} hatalı)"
            self.current_action_label.configure(text=msg)

        if self.is_batch_mode:
            self._handle_batch_profile_finished(final_status)
            return

        if hasattr(self.app_ref, "on_backup_completed_callback"):
            self.app_ref.on_backup_completed_callback(self.copied_files_count, self.copied_bytes_total)

    def on_copy_fatal_error(self, err_text):
        """Beklenmeyen genel bir hata oluştuğunda kullanıcıyı bilgilendirir."""
        if not self.winfo_exists():
            return
        self._drain_ui_queue(drain_all=True)
        self.is_finished = True
        self._finalize_action_buttons()
        self.current_action_label.configure(text=f"❌ Kopyalama hatası: {err_text}")
        if self.is_batch_mode:
            self._handle_batch_profile_finished("FAILED", error_msg=err_text)

    def open_session_notes_dialog(self):
        """Aktif yedekleme oturumu için MD Editör üzerinden açıklama hazırlama/görüntüleme penceresini açar."""
        def _on_saved(new_md):
            if hasattr(self, "session_notes_btn") and self.session_notes_btn.winfo_exists():
                has_txt = bool((new_md or "").strip())
                self.session_notes_btn.configure(
                    text="📝 Yedek Açıklaması (Kaydedildi)" if has_txt else "📝 Yedek için Açıklama Hazırla",
                    fg_color="#2e7d32" if has_txt else "#37474f",
                    hover_color="#1b5e20" if has_txt else "#455a64",
                )

        return open_session_notes_editor(
            self,
            self.db,
            self.session_id,
            profile_name=self.profile_name,
            session_dt=self.session_dt_str.replace("_", " "),
            on_saved_cb=_on_saved,
        )

    def open_target_in_explorer(self):
        """Kopyalama yapılan hedef klasörü (veya klasörleri) Windows Gezgini'nde açar."""
        target_dirs = self.summary.get("target_dirs", [])
        if not target_dirs and self.tasks:
            target_dirs = [self.tasks[0].get("dest_folder", "")]

        opened = set()
        for t_dir in target_dirs:
            if not t_dir:
                continue
            norm_dir = os.path.normpath(t_dir)
            if not os.path.isdir(norm_dir):
                try:
                    os.makedirs(norm_dir, exist_ok=True)
                except Exception:
                    pass
            if os.path.isdir(norm_dir) and norm_dir not in opened:
                try:
                    os.startfile(norm_dir)
                    opened.add(norm_dir)
                except Exception as e:
                    _logger.warning("Hedef klasör Windows Gezgini'nde açılamadı: %s", e)

