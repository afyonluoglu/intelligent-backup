"""Ana ekran tablosu için iki yönlü sürükle-bırak (Windows ↔ Tablo, daima Kopyala) Mixin'i."""

import os
import queue
import shutil
import time
from threading import Thread
from tkinter import messagebox
from typing import Any, List, Optional, Tuple

from ib_core.ib_file_clipboard import normalize_local_clipboard_paths
from ib_core.ib_logger import get_logger
from ib_core.ib_safety_utils import is_circular_backup_path
from ib_core.ib_win_dragdrop import (
    WinDropTargetHook,
    is_left_mouse_button_down,
    start_ole_file_drag,
)
from ib_ui.explorer.ib_window_utils import safe_after

_logger = get_logger("ib_file_dragdrop_ops")
_DRAG_THRESHOLD_PX = 9
_SELF_DROP_GRACE_SEC = 0.35
_DROP_QUEUE_POLL_MS = 60


class MobileExplorerDragDropMixin:
    """Ana ekrandaki dosya tablosunda yerel/USB klasörler için her iki yönde salt-kopyalama sürükle-bırak."""

    def setup_file_drag_and_drop(self) -> None:
        """Tablo fare olaylarını bağlar ve Windows dosya bırakma (WM_DROPFILES) kancalarını planlar."""
        self._dnd_hooks: List[WinDropTargetHook] = []
        self._dnd_drop_queue: queue.SimpleQueue = queue.SimpleQueue()
        self._dnd_drain_after_id: Any = None
        self._dnd_stopped = False
        self._drag_press_pos: Optional[Tuple[int, int]] = None
        self._drag_started = False
        self._drag_deferred_click_row: Optional[str] = None
        self._internal_drag_active = False
        self._internal_drag_ended_at = 0.0
        self._internal_drag_source_dir: Optional[str] = None

        file_list = getattr(self, "file_list", None)
        if file_list is not None:
            file_list.bind("<ButtonPress-1>", self._on_file_list_drag_press, add="+")
            file_list.bind("<B1-Motion>", self._on_file_list_drag_motion, add="+")
            file_list.bind("<ButtonRelease-1>", self._on_file_list_drag_release, add="+")
        safe_after(self, 80, self._install_win_drop_hooks)

    def _schedule_dnd_queue_drain(self) -> None:
        """Ana iş parçacığında sürükle-bırak kuyruğu kontrol zamanlayıcısını planlar."""
        if getattr(self, "_dnd_stopped", False):
            return
        self._dnd_drain_after_id = safe_after(self, _DROP_QUEUE_POLL_MS, self._drain_dnd_drop_queue)

    def _drain_dnd_drop_queue(self) -> None:
        """WM_DROPFILES geri çağrısının kuyruğa bıraktığı dosya yollarını ana iş parçacığında işler."""
        self._dnd_drain_after_id = None
        if getattr(self, "_dnd_stopped", False):
            return
        drop_q = getattr(self, "_dnd_drop_queue", None)
        if drop_q is not None:
            while True:
                try:
                    paths = drop_q.get_nowait()
                except queue.Empty:
                    break
                if paths:
                    try:
                        self.handle_external_files_dropped(paths)
                    except Exception as exc:
                        _logger.warning("Bırakılan dosyalar işlenirken hata: %s", exc)
        if not getattr(self, "_dnd_stopped", False) and getattr(self, "_dnd_hooks", None):
            self._schedule_dnd_queue_drain()

    def _install_win_drop_hooks(self) -> None:
        """file_list ve file_container HWND pencerelerine SetWindowSubclass WM_DROPFILES kancalarını takar."""
        self.shutdown_file_drag_and_drop()
        self._dnd_stopped = False
        if not hasattr(self, "_dnd_drop_queue") or self._dnd_drop_queue is None:
            self._dnd_drop_queue = queue.SimpleQueue()
        try:
            self.update_idletasks()
        except Exception:
            pass
        for attr in ("file_list", "file_container"):
            widget = getattr(self, attr, None)
            if widget is None:
                continue
            try:
                if widget.winfo_exists():
                    self._dnd_hooks.append(
                        WinDropTargetHook(
                            widget,
                            self.handle_external_files_dropped,
                            drop_queue=self._dnd_drop_queue,
                        )
                    )
            except Exception as exc:
                _logger.warning("Sürükle-bırak kancası kurulamadı (%s): %s", attr, exc)
        if self._dnd_hooks:
            self._schedule_dnd_queue_drain()

    def shutdown_file_drag_and_drop(self) -> None:
        """Kayıtlı tüm Windows sürükle-bırak kancalarını ve kuyruk zamanlayıcısını temiz biçimde kaldırır."""
        self._dnd_stopped = True
        drain_id = getattr(self, "_dnd_drain_after_id", None)
        self._dnd_drain_after_id = None
        if drain_id is not None:
            try:
                self.after_cancel(drain_id)
            except Exception:
                pass
        hooks = list(getattr(self, "_dnd_hooks", []) or [])
        self._dnd_hooks = []
        for hook in hooks:
            try:
                hook.unhook()
            except Exception:
                pass

    def _on_file_list_drag_press(self, event: Any) -> Optional[str]:
        """Sol fare basıldığında çoklu seçimi koruyarak sürükleme başlangıç noktasını kaydeder."""
        file_list = getattr(self, "file_list", None)
        if file_list is None:
            return None
        try:
            if file_list.identify_region(event.x, event.y) == "heading":
                self._drag_press_pos = None
                self._drag_deferred_click_row = None
                return None
            row_id = file_list.identify_row(event.y)
        except Exception:
            return None
        if not row_id or (getattr(self, "current_items_data", {}) or {}).get(row_id, {}).get("is_parent_nav"):
            self._drag_press_pos = None
            self._drag_deferred_click_row = None
            return None

        self._drag_press_pos = (int(event.x), int(event.y))
        self._drag_started = False
        self._drag_deferred_click_row = None

        state = int(getattr(event, "state", 0) or 0)
        ctrl_or_shift = bool(state & (0x0001 | 0x0004))
        cur_sel = file_list.selection()
        if not ctrl_or_shift and len(cur_sel) > 1 and row_id in cur_sel:
            self._drag_deferred_click_row = row_id
            return "break"
        return None

    def _on_file_list_drag_motion(self, event: Any) -> None:
        """Fare eşik mesafesini geçtiğinde OLE sürüklemesini olay dışına erteleyerek başlatır."""
        press_pos = getattr(self, "_drag_press_pos", None)
        if press_pos is None or getattr(self, "_drag_started", False):
            return
        sx, sy = press_pos
        if max(abs(int(event.x) - sx), abs(int(event.y) - sy)) < _DRAG_THRESHOLD_PX:
            return

        self._drag_started = True
        self._drag_deferred_click_row = None
        paths = self._get_selected_local_clipboard_paths()
        if not paths:
            if hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Sürükle-bırak şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            self._drag_press_pos = None
            self._drag_started = False
            return

        safe_after(self, 1, self._launch_deferred_ole_drag, paths)

    def _launch_deferred_ole_drag(self, paths: List[str]) -> None:
        """Tk <B1-Motion> tamamlandıktan sonra sol tuş hâlâ basılıysa OLE sürüklemesini güvenle başlatır."""
        if not getattr(self, "_drag_started", False):
            return
        if not is_left_mouse_button_down():
            self._drag_press_pos = None
            self._drag_started = False
            return
        try:
            self._start_ole_drag_out(paths)
        finally:
            self._drag_press_pos = None
            self._drag_started = False

    def _on_file_list_drag_release(self, _event: Any = None) -> None:
        """Sürükleme başlamadan fare bırakıldıysa ertelenmiş tekil satır seçimini uygular."""
        deferred = getattr(self, "_drag_deferred_click_row", None)
        started = getattr(self, "_drag_started", False)
        self._drag_press_pos = None
        self._drag_started = False
        self._drag_deferred_click_row = None

        if deferred and not started:
            file_list = getattr(self, "file_list", None)
            if file_list is not None:
                try:
                    file_list.selection_set(deferred)
                    file_list.focus(deferred)
                except Exception:
                    pass

    def _start_ole_drag_out(self, paths: List[str]) -> Tuple[bool, str]:
        """Verilen yerel dosya ve klasörleri yalnızca KOPYALA etkisiyle OLE sürüklemesinde başlatır."""
        self._internal_drag_active = True
        self._internal_drag_source_dir = self._get_current_local_dir()
        try:
            ok, status = start_ole_file_drag(paths)
        finally:
            self._internal_drag_active = False
            self._internal_drag_ended_at = time.monotonic()

        if ok and hasattr(self, "set_status_text"):
            self.set_status_text(f"📤 Sürükle-bırak ile {len(paths)} öğe kopyalandı")
        return ok, status

    def _is_self_drop_into_same_dir(self, dest_dir: Optional[str]) -> bool:
        """Tablodan başlayan sürüklemenin yine aynı açık klasöre düşüp düşmediğini kontrol eder."""
        if not dest_dir:
            return False
        src_dir = getattr(self, "_internal_drag_source_dir", None)
        if not src_dir:
            return False
        recently_ended = (time.monotonic() - float(getattr(self, "_internal_drag_ended_at", 0.0) or 0.0)) < _SELF_DROP_GRACE_SEC
        if not (getattr(self, "_internal_drag_active", False) or recently_ended):
            return False
        return os.path.normcase(os.path.normpath(src_dir)) == os.path.normcase(os.path.normpath(dest_dir))

    def handle_external_files_dropped(self, raw_paths: List[str]) -> bool:
        """Windows'tan bırakılan dosya/klasörleri daima açık olan yerel/USB klasöre kopyalar ve görünümü yeniler."""
        dest_dir = self._get_current_local_dir()
        if self._is_self_drop_into_same_dir(dest_dir):
            if hasattr(self, "set_status_text"):
                self.set_status_text("ℹ️ Aynı klasöre sürükleme iptal edildi")
            return False

        if getattr(self, "_active_bg_ops", 0) > 0:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Devam eden bir dosya aktarımı veya sıkıştırma işlemi var.\n"
                "Lütfen mevcut işlemin tamamlanmasını bekleyin.",
                parent=self,
            )
            return False

        if not dest_dir or not os.path.isdir(dest_dir):
            if hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Dosya bırakma şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            return False

        src_paths = normalize_local_clipboard_paths(raw_paths)
        if not src_paths:
            return False

        plan: List[Tuple[str, str, str, bool]] = []
        circular_skipped: List[str] = []
        for src_p in src_paths:
            if not os.path.exists(src_p):
                continue
            is_dir = os.path.isdir(src_p)
            name = os.path.basename(src_p.rstrip("\\/")) or src_p
            if is_dir and is_circular_backup_path(src_p, dest_dir):
                circular_skipped.append(name)
                continue
            same_dir = os.path.normcase(os.path.dirname(src_p)) == os.path.normcase(dest_dir)
            if same_dir:
                dst_p = self._build_unique_clipboard_copy_path(dest_dir, name, is_dir=is_dir)
            else:
                dst_p = os.path.join(dest_dir, name)
                if os.path.exists(dst_p):
                    if is_dir:
                        msg = (
                            f"Hedefte '{name}' klasörü zaten mevcut.\n\n"
                            "İçerikleri birleştirilip çakışan dosyaların üzerine yazılsın mı?"
                        )
                    else:
                        msg = f"Hedefte '{name}' dosyası zaten mevcut.\n\nÜzerine yazılsın mı?"
                    if not messagebox.askyesno("Öğe Mevcut", msg, parent=self):
                        continue
            plan.append((src_p, dst_p, name, is_dir))

        if circular_skipped:
            messagebox.showwarning(
                "Döngüsel Kopyalama Engellendi",
                "Bir klasör kendi içine veya alt klasörüne kopyalanamaz:\n\n"
                + "\n".join(f"• {nm}" for nm in circular_skipped[:8]),
                parent=self,
            )
        if not plan:
            return False

        self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"⏳ Sürükle-bırak kopyalanıyor: {len(plan)} öğe...")

        result_q: queue.SimpleQueue = queue.SimpleQueue()

        def _worker() -> None:
            ok_count = 0
            errors: List[str] = []
            for src_p, dst_p, name, is_dir in plan:
                try:
                    if is_dir:
                        shutil.copytree(src_p, dst_p, dirs_exist_ok=True)
                    else:
                        shutil.copy2(src_p, dst_p)
                    ok_count += 1
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
            result_q.put((ok_count, errors))

        def _poll_done() -> None:
            try:
                ok_count, errors = result_q.get_nowait()
            except queue.Empty:
                safe_after(self, 30, _poll_done)
                return
            self._on_external_drop_finished(dest_dir, ok_count, errors)

        Thread(target=_worker, daemon=True).start()
        safe_after(self, 30, _poll_done)
        return True

    def _on_external_drop_finished(self, dest_dir: str, ok_count: int, errors: List[str]) -> None:
        """Arka plan sürükle-bırak kopyalama tamamlandığında klasör görünümünü yeniler ve durum bilgisini günceller."""
        self._active_bg_ops = max(0, getattr(self, "_active_bg_ops", 0) - 1)
        if hasattr(self, "_refresh_after_file_op"):
            self._refresh_after_file_op()
        _logger.info(
            "AUDIT DROP_COPY: %d öğe -> '%s' (hata=%d)",
            ok_count,
            dest_dir,
            len(errors),
        )
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"📥 Sürükle-bırak ile {ok_count} öğe kopyalandı")
        if errors:
            messagebox.showerror(
                "Sürükle-Bırak Kopyalama Hatası",
                f"{ok_count} öğe kopyalandı, ancak bazı hatalar oluştu:\n\n" + "\n".join(errors[:10]),
                parent=self,
            )
