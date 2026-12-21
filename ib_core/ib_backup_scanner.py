"""Yerel/USB disk ve Shell COM klasör tarama metotlarını barındıran BackupScannerMixin modülü."""

import os
import types

from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import (
    is_hidden_or_system_path,
    is_hidden_or_system_stat,
    is_system_or_excluded_folder,
    sanitize_single_filename,
)

_logger = get_logger("ib_backup_scanner")


class BackupScannerMixin:
    """BackupAnalyzer için yerel/USB (os.scandir) ve Shell COM özyinelemeli klasör tarama Mixin sınıfı."""

    @classmethod
    def scan_local_folder_fast(cls, local_dir, source_path_parts, base_dest_dir, rel_prefix,
                               include_mask, exclude_mask, summary, progress_cb=None,
                               cancel_check=None, file_queue=None, include_subfolders=True,
                               profile_options=None):
        """Yerel/USB disk klasörlerini Shell COM yerine doğrudan os.scandir() ile yüksek hızda tarar."""
        skip_dot = True if not profile_options else bool(profile_options.get("skip_dot_folders", True))
        skip_hidden = bool(profile_options.get("skip_hidden_system", True)) if profile_options else False
        stack = [(local_dir, list(source_path_parts), base_dest_dir, rel_prefix)]

        while stack:
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                return
            curr_dir, curr_parts, curr_dest, curr_rel = stack.pop()
            summary["scanned_folders"] = summary.get("scanned_folders", 0) + 1
            try:
                with os.scandir(curr_dir) as entries:
                    for entry in entries:
                        if cancel_check and cancel_check():
                            summary["cancelled"] = True
                            return
                        try:
                            item_name = entry.name
                            if entry.is_dir(follow_symlinks=False):
                                if not include_subfolders:
                                    continue
                                if is_system_or_excluded_folder(item_name, skip_dot=skip_dot):
                                    continue
                                if cls._is_reparse_or_symlink(entry.path):
                                    continue
                                if skip_hidden and is_hidden_or_system_stat(entry.stat(follow_symlinks=False)):
                                    continue
                                sub_rel = f"{curr_rel}\\{item_name}".lstrip("\\") if curr_rel else item_name
                                if cls.is_folder_excluded(sub_rel, item_name, exclude_mask):
                                    summary["excluded_count"] += 1
                                    summary["excluded_items"].append({
                                        "name": f"📁 {item_name}",
                                        "rel_path": sub_rel,
                                        "size_bytes": 0,
                                        "size_str": "-",
                                        "reason": "Klasör hariç tutuldu",
                                        "is_folder": True,
                                    })
                                    continue
                                if progress_cb:
                                    found_cnt = len(file_queue) if file_queue is not None else summary["processed_count"]
                                    progress_cb(f"Klasörler taranıyor ({found_cnt} dosya): {sub_rel}", 0, 0)
                                stack.append((
                                    entry.path,
                                    curr_parts + [item_name],
                                    os.path.join(curr_dest, item_name),
                                    sub_rel,
                                ))
                            else:
                                if cls._is_reparse_or_symlink(entry.path):
                                    continue
                                st = entry.stat(follow_symlinks=False)
                                proxy = types.SimpleNamespace(
                                    Name=item_name, Path=entry.path, Size=int(st.st_size),
                                    ModifyDate=cls._safe_fromtimestamp(st.st_mtime, None),
                                    IsFileSystem=True, IsFolder=False, _is_local_proxy=True,
                                    _mtime_ts=float(st.st_mtime), _file_attrs=getattr(st, "st_file_attributes", 0),
                                )
                                file_rel = f"{curr_rel}\\{item_name}".lstrip("\\") if curr_rel else item_name
                                if file_queue is not None:
                                    file_queue.append((
                                        proxy, None, item_name, file_rel, list(curr_parts),
                                        curr_dest, include_mask, exclude_mask
                                    ))
                                    if progress_cb and len(file_queue) % 25 == 0:
                                        progress_cb(f"Klasörler taranıyor ({len(file_queue)} dosya bulundu)...", 0, 0)
                                else:
                                    cls.register_file_analysis(
                                        summary=summary, source_item=proxy, parent_folder=None,
                                        file_name=item_name, rel_path=file_rel, source_path_parts=curr_parts,
                                        dest_folder=curr_dest, include_mask=include_mask,
                                        exclude_mask=exclude_mask, profile_options=profile_options
                                    )
                                    summary["processed_count"] += 1
                        except OSError:
                            continue
            except OSError:
                continue

    @classmethod
    def scan_folder_recursive(cls, folder_obj, source_path_parts, base_dest_dir,
                              rel_prefix, include_mask, exclude_mask, summary,
                              progress_cb=None, cancel_check=None,
                              file_queue=None, include_subfolders=True, profile_options=None):
        """Bir COM klasörünü (yerel diskse os.scandir ile hızlı) ve aktifse alt klasörlerini tarar."""
        if folder_obj is None:
            return
        local_root = getattr(getattr(folder_obj, "Self", None), "Path", "")
        if local_root and not str(local_root).startswith("::") and os.path.isdir(local_root):
            cls.scan_local_folder_fast(
                local_dir=local_root, source_path_parts=source_path_parts, base_dest_dir=base_dest_dir,
                rel_prefix=rel_prefix, include_mask=include_mask, exclude_mask=exclude_mask,
                summary=summary, progress_cb=progress_cb, cancel_check=cancel_check,
                file_queue=file_queue, include_subfolders=include_subfolders, profile_options=profile_options
            )
            return

        summary["scanned_folders"] = summary.get("scanned_folders", 0) + 1
        if cancel_check and cancel_check():
            summary["cancelled"] = True
            return

        try:
            items = folder_obj.Items()
        except Exception:
            return

        for item in items:
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                return
            try:
                if getattr(item, "IsFileSystem", False) and cls._is_reparse_or_symlink(getattr(item, "Path", "")):
                    continue
                item_name = sanitize_single_filename(MTPService.get_item_real_name(item))
                if MTPService.is_real_folder(item):
                    if not include_subfolders:
                        continue
                    skip_dot = True if not profile_options else bool(profile_options.get("skip_dot_folders", True))
                    if is_system_or_excluded_folder(item_name, skip_dot=skip_dot):
                        continue
                    if profile_options and profile_options.get("skip_hidden_system", True):
                        if getattr(item, "IsFileSystem", False) and is_hidden_or_system_path(getattr(item, "Path", "")):
                            continue
                    sub_rel = f"{rel_prefix}\\{item_name}".lstrip("\\") if rel_prefix else item_name
                    if cls.is_folder_excluded(sub_rel, item_name, exclude_mask):
                        summary["excluded_count"] += 1
                        summary["excluded_items"].append({
                            "name": f"📁 {item_name}",
                            "rel_path": sub_rel,
                            "size_bytes": 0,
                            "size_str": "-",
                            "reason": "Klasör hariç tutuldu",
                            "is_folder": True,
                        })
                        continue

                    if progress_cb:
                        found_cnt = len(file_queue) if file_queue is not None else summary["processed_count"]
                        progress_cb(f"Klasörler taranıyor ({found_cnt} dosya): {sub_rel}", 0, 0)

                    sub_folder_obj = item.GetFolder
                    sub_dest_dir = os.path.join(base_dest_dir, item_name)
                    cls.scan_folder_recursive(
                        sub_folder_obj,
                        list(source_path_parts) + [item_name],
                        sub_dest_dir,
                        sub_rel,
                        include_mask,
                        exclude_mask,
                        summary,
                        progress_cb=progress_cb,
                        cancel_check=cancel_check,
                        file_queue=file_queue,
                        include_subfolders=include_subfolders,
                        profile_options=profile_options
                    )
                else:
                    file_rel = f"{rel_prefix}\\{item_name}".lstrip("\\") if rel_prefix else item_name
                    if file_queue is not None:
                        file_queue.append((
                            item,
                            folder_obj,
                            item_name,
                            file_rel,
                            list(source_path_parts),
                            base_dest_dir,
                            include_mask,
                            exclude_mask
                        ))
                        if progress_cb and len(file_queue) % 25 == 0:
                            progress_cb(f"Klasörler taranıyor ({len(file_queue)} dosya bulundu)...", 0, 0)
                    else:
                        cls.register_file_analysis(
                            summary=summary,
                            source_item=item,
                            parent_folder=folder_obj,
                            file_name=item_name,
                            rel_path=file_rel,
                            source_path_parts=source_path_parts,
                            dest_folder=base_dest_dir,
                            include_mask=include_mask,
                            exclude_mask=exclude_mask,
                            profile_options=profile_options
                        )
                        summary["processed_count"] += 1
            except Exception as e:
                _logger.warning("Öğeyi analiz etme hatası: %s", e)
                continue
