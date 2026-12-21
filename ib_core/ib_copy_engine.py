"""Arayüzden bağımsız (headless) dosya kopyalama, versiyonlama ve yeniden deneme motoru."""

from datetime import datetime
import os
import time
from threading import Event
from typing import Any, Callable, Dict, List, Optional
import pythoncom
import win32com.client

from ib_core.ib_logger import get_logger
from ib_core.ib_models import CopySessionResult
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import atomic_copy_file, sanitize_single_filename, validate_windows_path_length
from ib_core.ib_usb_resolver import verify_task_usb_identities_live
from ib_core.ib_version_manager import VersionManager

_logger = get_logger("ib_copy_engine")


class BackupCopyEngine:
    """Analiz görevlerini yerel/USB (atomik) veya MTP (Shell COM) üzerinden arayüzden bağımsız yürüten motor."""

    @staticmethod
    def resolve_local_source_dir(
        src_parts: tuple,
        get_shell: Callable[[], Any],
        local_dir_cache: Dict[tuple, Optional[str]],
        current_device: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Yerel/USB disk görevleri için kaynak klasörün gerçek dosya sistemi yolunu önbellekli döndürür."""
        if src_parts in local_dir_cache:
            return local_dir_cache[src_parts]
        real_dir = MTPService.resolve_local_dir_from_parts(
            src_parts, shell=get_shell(), current_device=current_device
        )
        local_dir_cache[src_parts] = real_dir
        return real_dir

    @classmethod
    def _resolve_task_source(
        cls,
        task: Dict[str, Any],
        src_parts: tuple,
        file_name: str,
        get_shell: Callable[[], Any],
        local_dir_cache: Dict[tuple, Optional[str]],
        folder_cache: Dict[tuple, Any],
        folder_items_cache: Dict[tuple, Dict[str, Any]],
        current_device: Optional[Dict[str, Any]],
    ):
        """Kopyalama görevi için (local_dir, src_file_path, source_item) üçlüsünü çözümler."""
        is_mtp_task = (task.get("source_type") == "MTP")
        local_dir = None if is_mtp_task else cls.resolve_local_source_dir(
            src_parts, get_shell, local_dir_cache, current_device=current_device
        )
        if local_dir:
            src_file_path = os.path.join(local_dir, file_name)
            if not os.path.isfile(src_file_path):
                raise FileNotFoundError(f"Kaynak dosya bulunamadı: {file_name}")
            return local_dir, src_file_path, None

        if src_parts not in folder_cache or folder_cache[src_parts] is None:
            folder_cache[src_parts] = MTPService.resolve_folder_object(
                get_shell(), current_device, list(src_parts)
            )
        folder_obj = folder_cache[src_parts]
        if src_parts not in folder_items_cache:
            item_dict = {}
            if folder_obj:
                for com_item in folder_obj.Items():
                    try:
                        if not MTPService.is_real_folder(com_item):
                            item_dict[MTPService.get_item_real_name(com_item)] = com_item
                    except Exception:
                        continue
            folder_items_cache[src_parts] = item_dict
        source_item = folder_items_cache.get(src_parts, {}).get(file_name)
        if not source_item:
            raise FileNotFoundError(f"Kaynak dosya bulunamadı: {file_name}")
        return None, None, source_item

    @classmethod
    def run(
        cls,
        db: Any,
        current_device: Optional[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        session_id: int,
        profile_name: str = "",
        profile_options: Optional[Dict[str, Any]] = None,
        session_dt_str: str = "",
        retry_count: int = 2,
        retry_delay_sec: int = 2,
        pause_event: Optional[Event] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
        paused_seconds_fn: Optional[Callable[[], float]] = None,
        status_cb: Optional[Callable[[str], None]] = None,
        row_cb: Optional[Callable[[Dict[str, Any], bool, str], None]] = None,
    ) -> CopySessionResult:
        """Görev listesini sırayla kopyalar, sürümleri arşivler, toplu log yazar ve CopySessionResult döndürür."""
        opts = profile_options if isinstance(profile_options, dict) else {}
        versioning_enabled = bool(opts.get("versioning_enabled", True))
        dt_stamp = session_dt_str or datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        total_planned = len(tasks)
        is_cancelled = cancel_check or (lambda: False)
        get_paused_sec = paused_seconds_fn or (lambda: 0.0)

        pythoncom.CoInitialize()
        worker_copied = 0
        worker_failed = 0
        worker_bytes = 0
        pending_log_batch: List[tuple] = []
        pending_version_batch: List[Dict[str, Any]] = []

        def flush_version_batch() -> None:
            if pending_version_batch:
                if hasattr(db, "log_file_versions_batch"):
                    db.log_file_versions_batch(pending_version_batch)
                else:
                    for rec in pending_version_batch:
                        db.log_file_version(rec)
                pending_version_batch.clear()

        def enqueue_version(rec: Dict[str, Any]) -> None:
            pending_version_batch.append(rec)
            if len(pending_version_batch) >= 50:
                flush_version_batch()

        def flush_log_batch() -> None:
            flush_version_batch()
            if pending_log_batch:
                db.log_copied_files_batch(session_id, pending_log_batch)
                pending_log_batch.clear()

        def enqueue_log(task_obj: Dict[str, Any], status_str: str, err_msg: str = "") -> None:
            task_obj["copied_at"] = datetime.now().isoformat(timespec="seconds")
            pending_log_batch.append((dict(task_obj), status_str, err_msg))
            if len(pending_log_batch) >= 50:
                flush_log_batch()

        try:
            usb_ok, _usb_violations, usb_err_msg = verify_task_usb_identities_live(tasks)
            if not usb_ok:
                _logger.error("Kopyalama öncesi USB kimlik doğrulaması başarısız: %s", usb_err_msg)
                if status_cb:
                    status_cb(f"🛡️ USB güvenlik engeli: {usb_err_msg}")
                db.finish_backup_session(
                    session_id=session_id, status="FAILED",
                    copied_count=0, failed_count=0, copied_bytes=0,
                    paused_duration_sec=round(get_paused_sec(), 2),
                )
                return CopySessionResult(
                    session_id=session_id, status="FAILED",
                    copied_count=0, failed_count=0, copied_bytes=0,
                    error_message=usb_err_msg,
                )

            shell_holder: List[Any] = [None]

            def get_shell() -> Any:
                if shell_holder[0] is None:
                    shell_holder[0] = win32com.client.Dispatch("Shell.Application")
                return shell_holder[0]

            folder_cache: Dict[tuple, Any] = {}
            folder_items_cache: Dict[tuple, Dict[str, Any]] = {}
            local_dir_cache: Dict[tuple, Optional[str]] = {}
            dest_ns_cache: Dict[str, Any] = {}

            for idx, task in enumerate(tasks, 1):
                if is_cancelled():
                    break
                if pause_event is not None:
                    while not pause_event.is_set() and not is_cancelled():
                        pause_event.wait(timeout=0.5)
                if is_cancelled():
                    break

                file_name = task["name"]
                src_parts = tuple(task.get("source_folder_parts") or ())
                dest_folder = os.path.normpath(task["dest_folder"])
                if status_cb:
                    status_cb(f"📥 Kopyalanıyor ({idx}/{total_planned}): {file_name}")
                file_t0 = time.monotonic()

                if task.get("action") == "DELETED":
                    try:
                        archived_rec = None
                        if versioning_enabled:
                            archived_rec = VersionManager.archive_before_overwrite(
                                task=task, session_id=session_id, profile_name=profile_name,
                                session_dt_str=dt_stamp, archive_reason="DELETED",
                            )
                        task["copy_duration_ms"] = int((time.monotonic() - file_t0) * 1000)
                        if archived_rec is not None:
                            enqueue_version(archived_rec)
                            task["versioned"] = True
                        enqueue_log(task, "SUCCESS")
                        worker_copied += 1
                        worker_bytes += int(task.get("size_bytes", 0))
                        if row_cb:
                            row_cb(dict(task), True, "")
                    except Exception as err:
                        if not is_cancelled():
                            task["copy_duration_ms"] = int((time.monotonic() - file_t0) * 1000)
                            err_txt = str(err or "Silinen dosya arşivleme hatası")
                            enqueue_log(task, "ERROR", err_txt)
                            worker_failed += 1
                            if row_cb:
                                row_cb(dict(task), False, err_txt)
                    continue

                last_err = None
                copied_ok = False
                archived_version_rec = None
                drive_disconnected = False
                for attempt in range(retry_count + 1):
                    if is_cancelled():
                        break
                    try:
                        file_name = sanitize_single_filename(file_name)
                        local_dir, src_file_path, source_item = cls._resolve_task_source(
                            task, src_parts, file_name, get_shell,
                            local_dir_cache, folder_cache, folder_items_cache, current_device,
                        )

                        target_file_path = os.path.join(dest_folder, file_name)
                        path_ok, path_err = validate_windows_path_length(target_file_path)
                        if not path_ok:
                            raise OSError(path_err)
                        os.makedirs(dest_folder, exist_ok=True)

                        if (
                            archived_version_rec is None
                            and task.get("action") == "UPDATED"
                            and versioning_enabled
                            and os.path.isfile(target_file_path)
                        ):
                            max_file_mb = opts.get("version_max_file_mb")
                            allow_ver = True
                            if max_file_mb is not None:
                                try:
                                    if os.path.getsize(target_file_path) > int(float(max_file_mb) * 1024 * 1024):
                                        allow_ver = False
                                except (OSError, TypeError, ValueError):
                                    pass
                            if allow_ver:
                                archived_version_rec = VersionManager.archive_before_overwrite(
                                    task=task, session_id=session_id, profile_name=profile_name,
                                    session_dt_str=dt_stamp,
                                )

                        expected_sz = int(task.get("size_bytes", 0) or 0)
                        if local_dir:
                            atomic_copy_file(src_file_path, target_file_path)
                        else:
                            dest_folder_obj = dest_ns_cache.get(dest_folder)
                            if dest_folder_obj is None:
                                dest_folder_obj = get_shell().Namespace(dest_folder)
                                if dest_folder_obj is not None:
                                    dest_ns_cache[dest_folder] = dest_folder_obj
                            if not dest_folder_obj:
                                raise RuntimeError(f"Hedef klasör açılamadı: {dest_folder}")
                            ok_copy, _ = MTPService.copy_item_reliable(
                                dest_folder_obj, source_item, dest_folder, file_name,
                                expected_size=(expected_sz if expected_sz > 0 else None),
                            )
                            if not ok_copy:
                                raise IOError(f"MTP dosya aktarımı doğrulanamadı: {file_name}")

                        if not os.path.isfile(target_file_path):
                            raise IOError(f"Hedef dosya doğrulanamadı: {file_name}")
                        if not local_dir and expected_sz > 0 and os.path.getsize(target_file_path) == 0:
                            raise IOError(f"Hedef dosya eksik veya boş kopyalandı: {file_name}")

                        copied_ok = True
                        break
                    except Exception as err:
                        last_err = err
                        if task.get("expected_source_usb_key") or task.get("expected_target_usb_key"):
                            t_usb_ok, _t_viols, t_usb_msg = verify_task_usb_identities_live([task])
                            if not t_usb_ok:
                                drive_disconnected = True
                                last_err = OSError(t_usb_msg)
                                break
                        if not VersionManager.check_target_drive_online(dest_folder):
                            drive_disconnected = True
                            last_err = OSError(f"Hedef sürücü bağlantısı kesildi: {dest_folder}")
                            break
                        if attempt < retry_count and not is_cancelled():
                            folder_cache.pop(src_parts, None)
                            folder_items_cache.pop(src_parts, None)
                            local_dir_cache.pop(src_parts, None)
                            dest_ns_cache.pop(dest_folder, None)
                            if status_cb:
                                status_cb(f"⏳ Yeniden deneniyor ({attempt + 1}/{retry_count}): {file_name}")
                            waited = 0.0
                            while waited < retry_delay_sec and not is_cancelled():
                                time.sleep(0.2)
                                waited += 0.2

                if copied_ok:
                    task["copy_duration_ms"] = int((time.monotonic() - file_t0) * 1000)
                    actual_size = int(task.get("size_bytes", 0))
                    try:
                        disk_size = os.path.getsize(os.path.join(dest_folder, file_name))
                        if disk_size > 0:
                            actual_size = disk_size
                    except OSError:
                        pass
                    task["size_bytes"] = actual_size
                    task["size_str"] = MTPService.format_file_size(actual_size)
                    if archived_version_rec is not None:
                        enqueue_version(archived_version_rec)
                        task["versioned"] = True
                    enqueue_log(task, "SUCCESS")
                    worker_copied += 1
                    worker_bytes += actual_size
                    if row_cb:
                        row_cb(dict(task), True, "")
                else:
                    if archived_version_rec is not None:
                        VersionManager.rollback_archived_file(archived_version_rec)
                    if not is_cancelled():
                        task["copy_duration_ms"] = int((time.monotonic() - file_t0) * 1000)
                        err_txt = str(last_err or "Kopyalama hatası")
                        enqueue_log(task, "ERROR", err_txt)
                        worker_failed += 1
                        if row_cb:
                            row_cb(dict(task), False, err_txt)
                    if drive_disconnected:
                        _logger.error("Hedef sürücü çevrimdışı oldu; kalan kopyalama görevleri durduruluyor.")
                        if status_cb:
                            status_cb("🔌 Hedef sürücü bağlantısı kesildi; işlem erken sonlandırılıyor.")
                        break

            flush_log_batch()
            final_status = "CANCELLED" if is_cancelled() else "COMPLETED"
            db.finish_backup_session(
                session_id=session_id, status=final_status,
                copied_count=worker_copied, failed_count=worker_failed,
                copied_bytes=worker_bytes, paused_duration_sec=round(get_paused_sec(), 2),
            )
            if versioning_enabled:
                try:
                    VersionManager.apply_profile_retention_policy(db, profile_name, opts)
                except Exception as ret_err:
                    _logger.warning("Sürüm saklama politikası uygulanırken hata (oturum tamamlandı): %s", ret_err)
            return CopySessionResult(
                session_id=session_id, status=final_status,
                copied_count=worker_copied, failed_count=worker_failed, copied_bytes=worker_bytes,
            )
        except Exception as fatal_err:
            _logger.error("Kopyalama motoru kritik hata: %s", fatal_err)
            try:
                flush_log_batch()
            except Exception:
                pass
            try:
                db.finish_backup_session(
                    session_id=session_id, status="FAILED",
                    copied_count=worker_copied, failed_count=worker_failed,
                    copied_bytes=worker_bytes, paused_duration_sec=round(get_paused_sec(), 2),
                )
            except Exception as fin_err:
                _logger.error("Oturum FAILED olarak kapatılamadı: %s", fin_err)
            return CopySessionResult(
                session_id=session_id, status="FAILED",
                copied_count=worker_copied, failed_count=worker_failed,
                copied_bytes=worker_bytes, error_message=str(fatal_err),
            )
        finally:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass
