import heapq
import os
import stat
import time
from datetime import datetime
from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_hidden_or_system_stat as _shared_hidden_stat, is_system_or_excluded_folder


class PropertiesScanner:
    """Klasör Özellikleri için yerel disk (os.scandir) ve MTP (Shell COM) taramasını tek geçişte yürüten motor."""

    TOP_FILES_LIMIT = 50
    HEALTH_LIST_CAP = 500
    SCANNED_FILES_CAP = 200_000

    @staticmethod
    def create_empty_stats():
        """Tüm özet, alt klasör, Top-N, uzantı, yaş/boyut grubu ve sağlık sayaçlarını başlatır."""
        return {
            "files": 0,
            "folders": 0,
            "bytes": 0,
            "excluded_dot_files": 0,
            "excluded_dot_bytes": 0,
            "excluded_hidden_files": 0,
            "excluded_hidden_bytes": 0,
            "types": {},
            "type_bytes": {},
            "min_date": None,
            "max_date": None,
            "current_folder": "",
            "errors": 0,
            "subfolders_map": {},
            "top_files_heap": [],
            "_tie_counter": 0,
            "ext_stats": {},
            "age_buckets": {
                "7d": [0, 0],
                "1_6m": [0, 0],
                "6_12m": [0, 0],
                "1_3y": [0, 0],
                "3y_plus": [0, 0],
            },
            "size_buckets": {
                "lt_1mb": [0, 0],
                "1_50mb": [0, 0],
                "gt_50mb": [0, 0],
            },
            "empty_folder_count": 0,
            "empty_folders": [],
            "zero_byte_count": 0,
            "zero_byte_files": [],
            "long_path_count": 0,
            "long_path_files": [],
            "sim_matched_files": 0,
            "sim_matched_bytes": 0,
            "sim_excluded_files": 0,
            "scanned_files": [],
            "scanned_files_truncated": False,
        }

    @staticmethod
    def is_backup_excluded_folder(folder_name):
        """Yedekleme analizinde atlanan nokta ile başlayan veya sistem klasörü olup olmadığını kontrol eder."""
        return is_system_or_excluded_folder(folder_name, skip_dot=True)

    @staticmethod
    def is_hidden_or_system_stat(st_obj):
        """Windows stat bilgisinden Hidden veya System özniteliğini kontrol eder."""
        return _shared_hidden_stat(st_obj)

    @classmethod
    def record_file_metrics(cls, stats, name, fsize, mtime_ts, d_str, rel_path, full_path,
                            top_sub="", in_excluded=False, in_hidden=False, ftype_override=None,
                            sim_cfg=None):
        """Tek bir dosyanın boyut, tür, uzantı, yaş, Top-50 ve sağlık metriklerini istatistiklere işler."""
        stats["files"] += 1
        stats["bytes"] += fsize
        if in_excluded:
            stats["excluded_dot_files"] += 1
            stats["excluded_dot_bytes"] += fsize
        elif in_hidden:
            stats["excluded_hidden_files"] += 1
            stats["excluded_hidden_bytes"] += fsize

        ext = os.path.splitext(name)[1].lower()
        ftype = ftype_override or MTPService.get_file_type(ext)
        stats["types"][ftype] = stats["types"].get(ftype, 0) + 1
        stats["type_bytes"][ftype] = stats["type_bytes"].get(ftype, 0) + fsize

        ext_key = ext if ext else "(uzantısız)"
        ex_entry = stats["ext_stats"].get(ext_key)
        if ex_entry is None:
            stats["ext_stats"][ext_key] = {"count": 1, "bytes": fsize}
        else:
            ex_entry["count"] += 1
            ex_entry["bytes"] += fsize

        if top_sub:
            sub_entry = stats["subfolders_map"].get(top_sub)
            if sub_entry is None:
                stats["subfolders_map"][top_sub] = {"files": 1, "bytes": fsize}
            else:
                sub_entry["files"] += 1
                sub_entry["bytes"] += fsize

        if d_str and d_str != "-":
            if stats["min_date"] is None or d_str < stats["min_date"]:
                stats["min_date"] = d_str
            if stats["max_date"] is None or d_str > stats["max_date"]:
                stats["max_date"] = d_str

        # Boyut grubu
        if fsize < 1024 * 1024:
            sb = stats["size_buckets"]["lt_1mb"]
        elif fsize <= 50 * 1024 * 1024:
            sb = stats["size_buckets"]["1_50mb"]
        else:
            sb = stats["size_buckets"]["gt_50mb"]
        sb[0] += 1
        sb[1] += fsize

        # Yaş grubu
        if mtime_ts is not None:
            age_days = max(0.0, (time.time() - mtime_ts) / 86400.0)
            if age_days <= 7:
                ab = stats["age_buckets"]["7d"]
            elif age_days <= 180:
                ab = stats["age_buckets"]["1_6m"]
            elif age_days <= 365:
                ab = stats["age_buckets"]["6_12m"]
            elif age_days <= 1095:
                ab = stats["age_buckets"]["1_3y"]
            else:
                ab = stats["age_buckets"]["3y_plus"]
            ab[0] += 1
            ab[1] += fsize

        # Top-N en büyük dosya min-heap
        stats["_tie_counter"] += 1
        heap = stats["top_files_heap"]
        item_tuple = (fsize, stats["_tie_counter"], name, rel_path, full_path, d_str or "-")
        if len(heap) < cls.TOP_FILES_LIMIT:
            heapq.heappush(heap, item_tuple)
        elif fsize > heap[0][0]:
            heapq.heapreplace(heap, item_tuple)

        # Sağlık kontrolleri
        if fsize == 0:
            stats["zero_byte_count"] += 1
            if len(stats["zero_byte_files"]) < cls.HEALTH_LIST_CAP:
                stats["zero_byte_files"].append((name, rel_path))
        if full_path and len(full_path) > 260:
            stats["long_path_count"] += 1
            if len(stats["long_path_files"]) < cls.HEALTH_LIST_CAP:
                stats["long_path_files"].append((len(full_path), rel_path))

        sim_matched = None
        if sim_cfg is not None:
            matched = cls._matches_sim_cfg(name, rel_path, fsize, mtime_ts, in_excluded, in_hidden, sim_cfg)
            sim_matched = bool(matched)
            if matched:
                stats["sim_matched_files"] += 1
                stats["sim_matched_bytes"] += fsize
            else:
                stats["sim_excluded_files"] += 1

        if len(stats["scanned_files"]) < cls.SCANNED_FILES_CAP:
            stats["scanned_files"].append(
                (top_sub or "", name, rel_path, full_path or "", fsize, ext_key, d_str or "-", sim_matched)
            )
        else:
            stats["scanned_files_truncated"] = True

    @staticmethod
    def _matches_sim_cfg(name, rel_path, fsize, mtime_ts, in_excluded, in_hidden, sim_cfg):
        """Dosyanın aktif profil veya manuel maske simülasyon kurallarına uyup uymadığını kontrol eder."""
        if sim_cfg.get("skip_dot", True) and in_excluded:
            return False
        if sim_cfg.get("skip_hidden", True) and in_hidden:
            return False
        if not BackupAnalyzer.should_include_file(
            rel_path, name, sim_cfg.get("include_mask", "*.*"), sim_cfg.get("exclude_mask", "")
        ):
            return False
        min_mb = sim_cfg.get("min_size_mb")
        max_mb = sim_cfg.get("max_size_mb")
        if min_mb is not None and fsize < int(float(min_mb) * 1024 * 1024):
            return False
        if max_mb is not None and fsize > int(float(max_mb) * 1024 * 1024):
            return False
        recent_days = sim_cfg.get("recent_days")
        if recent_days is not None:
            if mtime_ts is None or mtime_ts < (time.time() - int(recent_days) * 86400):
                return False
        return True

    @classmethod
    def scan_local_dir(cls, dir_path, stats, initial_excluded=False, initial_hidden=False,
                       cancel_check=None, progress_cb=None, root_label="", sim_cfg=None):
        """Yerel veya USB diskteki klasörü ve tüm alt klasörlerini özyinelemeli tarar."""
        stack = [(dir_path, initial_excluded, initial_hidden, root_label, "")]
        while stack and not (cancel_check and cancel_check()):
            curr_dir, in_excluded_dir, in_hidden_dir, rel_pref, top_sub = stack.pop()
            stats["current_folder"] = os.path.basename(curr_dir) or curr_dir
            has_entries = False
            try:
                with os.scandir(curr_dir) as entries:
                    for entry in entries:
                        if cancel_check and cancel_check():
                            return
                        has_entries = True
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                stats["folders"] += 1
                                child_excluded = in_excluded_dir or cls.is_backup_excluded_folder(entry.name)
                                child_hidden = in_hidden_dir
                                if not child_excluded and not child_hidden:
                                    try:
                                        child_hidden = cls.is_hidden_or_system_stat(
                                            entry.stat(follow_symlinks=False)
                                        )
                                    except Exception:
                                        child_hidden = False
                                child_rel = f"{rel_pref}\\{entry.name}".lstrip("\\") if rel_pref else entry.name
                                child_top = top_sub or entry.name
                                stack.append((entry.path, child_excluded, child_hidden, child_rel, child_top))
                            else:
                                st = entry.stat(follow_symlinks=False)
                                fsize = int(st.st_size)
                                mtime_ts = st.st_mtime
                                d_str = datetime.fromtimestamp(mtime_ts).strftime("%Y-%m-%d %H:%M")
                                file_hidden = in_hidden_dir or cls.is_hidden_or_system_stat(st)
                                rel_f = f"{rel_pref}\\{entry.name}".lstrip("\\") if rel_pref else entry.name
                                cls.record_file_metrics(
                                    stats, entry.name, fsize, mtime_ts, d_str,
                                    rel_f, entry.path, top_sub=top_sub,
                                    in_excluded=in_excluded_dir, in_hidden=file_hidden,
                                    sim_cfg=sim_cfg
                                )
                        except Exception:
                            stats["errors"] += 1
                        if progress_cb:
                            progress_cb(stats)
                if not has_entries and rel_pref:
                    stats["empty_folder_count"] += 1
                    if len(stats["empty_folders"]) < cls.HEALTH_LIST_CAP:
                        stats["empty_folders"].append(rel_pref)
            except Exception:
                stats["errors"] += 1

    @classmethod
    def scan_com_folder(cls, folder_obj, stats, initial_excluded=False,
                        cancel_check=None, progress_cb=None, root_label="", sim_cfg=None):
        """MTP (Windows Shell COM) klasörünü ve tüm alt klasörlerini özyinelemeli tarar."""
        stack = [(folder_obj, initial_excluded, root_label, "")]
        while stack and not (cancel_check and cancel_check()):
            curr_folder, in_excluded_dir, rel_pref, top_sub = stack.pop()
            stats["current_folder"] = getattr(getattr(curr_folder, "Self", None), "Name", "") or "Klasör"
            has_entries = False
            try:
                for item in curr_folder.Items():
                    if cancel_check and cancel_check():
                        return
                    has_entries = True
                    try:
                        if MTPService.is_real_folder(item):
                            stats["folders"] += 1
                            sub_folder = item.GetFolder
                            if sub_folder:
                                child_excluded = in_excluded_dir or cls.is_backup_excluded_folder(item.Name)
                                child_rel = f"{rel_pref}\\{item.Name}".lstrip("\\") if rel_pref else item.Name
                                child_top = top_sub or item.Name
                                stack.append((sub_folder, child_excluded, child_rel, child_top))
                        else:
                            fsize = int(MTPService.extract_item_size_bytes(item, curr_folder) or 0)
                            mtime_ts = MTPService.extract_item_mtime(item)
                            d_str = MTPService.extract_item_date_str(item, curr_folder)
                            rel_f = f"{rel_pref}\\{item.Name}".lstrip("\\") if rel_pref else item.Name
                            cls.record_file_metrics(
                                stats, item.Name, fsize, mtime_ts, d_str,
                                rel_f, "", top_sub=top_sub, in_excluded=in_excluded_dir,
                                sim_cfg=sim_cfg
                            )
                    except Exception:
                        stats["errors"] += 1
                    if progress_cb:
                        progress_cb(stats)
                if not has_entries and rel_pref:
                    stats["empty_folder_count"] += 1
                    if len(stats["empty_folders"]) < cls.HEALTH_LIST_CAP:
                        stats["empty_folders"].append(rel_pref)
            except Exception:
                stats["errors"] += 1
