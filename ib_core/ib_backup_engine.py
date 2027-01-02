import os
import time
from datetime import datetime
from ib_core.ib_backup_filters import BackupFilterMixin
from ib_core.ib_backup_scanner import BackupScannerMixin
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService

_logger = get_logger("ib_backup_engine")
from ib_core.ib_safety_utils import (
    is_reparse_or_symlink,
    is_system_or_excluded_folder,
    safe_normpath,
)
from ib_core.ib_template_engine import TemplateEngine
from ib_core.ib_usb_resolver import (
    extract_usb_template_vars,
    prepare_profile_rules_for_analysis,
)


class BackupAnalyzer(BackupFilterMixin, BackupScannerMixin):
    """Dosya ve klasörleri Include/Exclude maskelerine göre filtreleyen ve hedef dizinle karşılaştırarak analiz eden sınıf."""

    @staticmethod
    def _safe_fromtimestamp(ts, fallback=None):
        """Geçersiz/taşmış epoch zaman damgalarında çökmeden güvenli datetime döndürür."""
        if ts is None:
            return fallback
        try:
            return datetime.fromtimestamp(ts)
        except (ValueError, OverflowError, OSError, TypeError):
            return fallback

    @classmethod
    def classify_target_status(cls, source_item, parent_folder, target_file_path):
        """Kaynak dosyayı hedefteki dosya ile karşılaştırarak ('NEW', 'UPDATED', 'SKIPPED', size_bytes) döndürür."""
        src_size = MTPService.extract_item_size_bytes(source_item, parent_folder)

        if not os.path.exists(target_file_path):
            return "NEW", src_size

        try:
            dst_stat = os.stat(target_file_path)
            dst_size = dst_stat.st_size
            dst_mtime = dst_stat.st_mtime
        except OSError:
            return "UPDATED", src_size

        # Boyut karşılaştırması (yerel/kesin boyutta 0 baytlık kesilen dosyalar da dahil)
        is_exact_size = bool(getattr(source_item, "IsFileSystem", False)) or (parent_folder is None)
        if (is_exact_size or src_size > 0) and src_size != dst_size:
            return "UPDATED", src_size

        # Tarih karşılaştırması (Kaynak dosya hedeften 2 saniyeden daha yeniyse güncellenmiş kabul et)
        src_mtime = MTPService.extract_item_mtime(source_item)
        if src_mtime is not None and (src_mtime - dst_mtime) > 2.0:
            return "UPDATED", src_size if src_size > 0 else dst_size

        final_size = src_size if src_size > 0 else dst_size
        return "SKIPPED", final_size

    @classmethod
    def create_empty_summary(cls):
        """Boş analiz sonuç sözlüğü oluşturur."""
        return {
            "new_count": 0,
            "new_bytes": 0,
            "updated_count": 0,
            "updated_bytes": 0,
            "deleted_count": 0,
            "deleted_bytes": 0,
            "skipped_count": 0,
            "skipped_bytes": 0,
            "excluded_count": 0,
            "total_copy_count": 0,
            "total_copy_bytes": 0,
            "processed_count": 0,
            "scanned_folders": 0,
            "estimated_total": 0,
            "analysis_duration_ms": 0,
            "cancelled": False,
            "tasks": [],
            "skipped_items": [],
            "excluded_items": [],
            "target_dirs": []
        }

    @classmethod
    def register_file_analysis(cls, summary, source_item, parent_folder, file_name, rel_path,
                               source_path_parts, dest_folder, include_mask, exclude_mask,
                               profile_options=None, template_meta=None):
        """Tek bir dosyayı maske, gelişmiş filtreler, dinamik şablon ve hedef durumuna göre analiz özetine işler."""
        if not cls.should_include_file(rel_path, file_name, include_mask, exclude_mask):
            f_size = MTPService.extract_item_size_bytes(source_item, parent_folder)
            summary["excluded_count"] += 1
            summary["excluded_items"].append({
                "name": file_name,
                "rel_path": rel_path,
                "size_bytes": f_size,
                "size_str": MTPService.format_file_size(f_size),
                "reason": "Maske filtresi",
                "source_folder_parts": list(source_path_parts),
            })
            return
        if not cls.matches_advanced_filters(source_item, parent_folder, profile_options):
            f_size = MTPService.extract_item_size_bytes(source_item, parent_folder)
            if profile_options and profile_options.get("version_protect_deleted"):
                summary.setdefault("_seen_target_paths", set()).add(
                    os.path.normcase(os.path.normpath(os.path.join(dest_folder, file_name)))
                )
            summary["excluded_count"] += 1
            summary["excluded_items"].append({
                "name": file_name,
                "rel_path": rel_path,
                "size_bytes": f_size,
                "size_str": MTPService.format_file_size(f_size),
                "reason": "Gelişmiş filtre",
                "source_folder_parts": list(source_path_parts),
            })
            return

        rel_dir = os.path.dirname(rel_path).replace("/", "\\").strip("\\")
        rule_target_dir = dest_folder
        if rel_dir and dest_folder.lower().endswith(("\\" + rel_dir).lower()):
            rule_target_dir = dest_folder[:-(len(rel_dir) + 1)]

        effective_dest = dest_folder
        if profile_options and profile_options.get("template_mode", "off") in ("tokens", "python"):
            meta = template_meta or {}
            mtime_ts = MTPService.extract_item_mtime(source_item)
            fallback_dt = meta.get("run_dt", datetime.now())
            file_dt = cls._safe_fromtimestamp(mtime_ts, fallback_dt) if mtime_ts is not None else fallback_dt
            f_size = MTPService.extract_item_size_bytes(source_item, parent_folder)
            depth = len(rel_dir.split("\\")) if rel_dir else 0
            src_root_idx = max(0, len(source_path_parts) - 1 - depth)
            src_folder = source_path_parts[src_root_idx] if source_path_parts else ""
            ctx = TemplateEngine.build_context(
                file_name=file_name,
                size_bytes=f_size,
                dt=file_dt,
                device=meta.get("device", ""),
                device_type=meta.get("device_type", "MTP"),
                profile=meta.get("profile", ""),
                src_folder=src_folder,
                rel_path=rel_path,
                run_dt=meta.get("run_dt"),
                usb_name=meta.get("usb_name", ""),
                usb_serial=meta.get("usb_serial", ""),
            )
            effective_dest = TemplateEngine.resolve_dest_folder(
                dest_folder, rule_target_dir, ctx,
                profile_options=profile_options, compiled_py=meta.get("compiled_py")
            )

        norm_dest_folder = os.path.normpath(effective_dest)
        norm_rule_target_dir = os.path.normpath(rule_target_dir)
        target_file_path = os.path.join(norm_dest_folder, file_name)
        summary.setdefault("_seen_target_paths", set()).add(os.path.normcase(os.path.normpath(target_file_path)))
        status, size_bytes = cls.classify_target_status(source_item, parent_folder, target_file_path)

        if status in ("NEW", "UPDATED"):
            file_ext = os.path.splitext(file_name)[1].lower()
            file_category = MTPService.get_file_type(file_ext)
            src_date_str = MTPService.extract_item_date_str(source_item, parent_folder)
            if src_date_str == "-":
                src_date_str = ""

            source_type = MTPService.detect_source_type_from_parts(source_path_parts)

            prev_size = 0
            if status == "UPDATED" and os.path.exists(target_file_path):
                try:
                    prev_size = int(os.path.getsize(target_file_path))
                except OSError:
                    prev_size = 0

            if status == "NEW":
                summary["new_count"] += 1
                summary["new_bytes"] += size_bytes
            else:
                summary["updated_count"] += 1
                summary["updated_bytes"] += size_bytes

            summary["total_copy_count"] += 1
            summary["total_copy_bytes"] += size_bytes
            summary["tasks"].append({
                "name": file_name,
                "file_ext": file_ext,
                "file_category": file_category,
                "rel_path": rel_path,
                "size_bytes": size_bytes,
                "previous_size_bytes": prev_size,
                "source_modified_at": src_date_str,
                "size_str": MTPService.format_file_size(size_bytes),
                "action": status,
                "source_type": source_type,
                "source_folder_parts": list(source_path_parts),
                "source_display": "\\".join(source_path_parts),
                "dest_folder": norm_dest_folder,
                "rule_target_dir": norm_rule_target_dir,
                "target_file_path": target_file_path
            })
        else:
            file_ext = os.path.splitext(file_name)[1].lower()
            summary["skipped_count"] += 1
            summary["skipped_bytes"] += size_bytes
            summary["skipped_items"].append({
                "name": file_name,
                "rel_path": rel_path,
                "size_bytes": size_bytes,
                "size_str": MTPService.format_file_size(size_bytes),
                "reason": "Hedefte güncel mevcut",
                "source_folder_parts": list(source_path_parts),
                "target_file_path": target_file_path,
                "file_category": MTPService.get_file_type(file_ext),
            })

    @classmethod
    def process_file_queue(cls, file_queue, summary, progress_cb=None, cancel_check=None,
                           profile_options=None, template_meta=None, queue_rule_names=None,
                           queue_rule_meta=None):
        """Toplanan dosya kuyruğunu sabit toplam sayı üzerinden %0'dan %100'e doğrusal ilerleyerek analiz eder."""
        total_files = len(file_queue)
        summary["estimated_total"] = total_files
        if progress_cb and total_files > 0:
            progress_cb(f"Analiz başlıyor (0/{total_files})...", 0, total_files)

        for q_idx, (src_item, parent_fld, f_name, f_rel, src_parts, dst_dir, inc_m, exc_m) in enumerate(file_queue):
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                break
            t_len, s_len, e_len = len(summary["tasks"]), len(summary["skipped_items"]), len(summary["excluded_items"])
            r_meta = queue_rule_meta[q_idx] if (queue_rule_meta and q_idx < len(queue_rule_meta)) else None
            eff_tpl_meta = template_meta
            if r_meta and (r_meta.get("usb_name") or r_meta.get("usb_serial")):
                eff_tpl_meta = dict(template_meta or {})
                eff_tpl_meta["usb_name"] = r_meta.get("usb_name", "")
                eff_tpl_meta["usb_serial"] = r_meta.get("usb_serial", "")
            try:
                cls.register_file_analysis(
                    summary=summary, source_item=src_item, parent_folder=parent_fld, file_name=f_name,
                    rel_path=f_rel, source_path_parts=src_parts, dest_folder=dst_dir,
                    include_mask=inc_m, exclude_mask=exc_m, profile_options=profile_options, template_meta=eff_tpl_meta
                )
            except Exception as e:
                _logger.warning("Dosya analiz hatası (%s): %s", f_name, e)
            r_name = queue_rule_names[q_idx] if (queue_rule_names and q_idx < len(queue_rule_names)) else ""
            if r_name:
                for bucket, prev_len in ((summary["tasks"], t_len), (summary["skipped_items"], s_len), (summary["excluded_items"], e_len)):
                    for added in bucket[prev_len:]:
                        added["rule_name"] = r_name
            if r_meta:
                exp_src = r_meta.get("expected_source_usb_key", "")
                exp_tgt = r_meta.get("expected_target_usb_key", "")
                for added_task in summary["tasks"][t_len:]:
                    if exp_src:
                        added_task["expected_source_usb_key"] = exp_src
                    if exp_tgt:
                        added_task["expected_target_usb_key"] = exp_tgt
            summary["processed_count"] += 1
            if progress_cb:
                progress_cb(f"Analiz ediliyor: {f_name}", summary["processed_count"], total_files)

    @classmethod
    def analyze_manual_selection(cls, shell, current_device, current_folder_parts,
                                 selected_items, target_dir, include_mask, exclude_mask,
                                 progress_cb=None, cancel_check=None):
        """Sağ panelde seçilen dosya ve klasörleri hedef dizine göre analiz eder."""
        start_ts = time.monotonic()
        summary = cls.create_empty_summary()
        norm_target = safe_normpath(target_dir)
        if not norm_target:
            raise ValueError("Hedef dizin boş olamaz.")
        summary["target_dirs"].append(norm_target)

        parent_folder = MTPService.resolve_folder_object(shell, current_device, current_folder_parts)
        if not parent_folder:
            raise RuntimeError("Seçili kaynak klasöre erişilemedi.")

        # Yalnızca sağ listede seçili olan öğeleri eşleştir (tüm klasörü gereksiz tarama)
        wanted_names = {sel["name"] for sel in selected_items if sel.get("name")}
        item_map = {}
        for com_item in parent_folder.Items():
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
                return summary
            try:
                c_name = MTPService.get_item_real_name(com_item)
                if c_name in wanted_names:
                    item_map[c_name] = com_item
                    if len(item_map) >= len(wanted_names):
                        break
            except Exception:
                continue

        # 1. Aşama: Tüm seçili dosya ve alt klasörlerdeki dosyaları kuyruğa topla (kesin toplam sayı için)
        file_queue = []
        for sel in selected_items:
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
                return summary

            sel_name = sel["name"]
            is_folder = sel["is_folder"]
            com_item = item_map.get(sel_name)
            if not com_item:
                continue

            if is_folder:
                if cls.is_folder_excluded(sel_name, sel_name, exclude_mask):
                    summary["excluded_count"] += 1
                    continue
                if progress_cb:
                    progress_cb(f"Klasörler taranıyor ({len(file_queue)} dosya): {sel_name}", 0, 0)
                sub_dest = os.path.join(norm_target, sel_name)
                cls.scan_folder_recursive(
                    folder_obj=com_item.GetFolder,
                    source_path_parts=list(current_folder_parts) + [sel_name],
                    base_dest_dir=sub_dest,
                    rel_prefix="",
                    include_mask=include_mask,
                    exclude_mask=exclude_mask,
                    summary=summary,
                    progress_cb=progress_cb,
                    cancel_check=cancel_check,
                    file_queue=file_queue
                )
            else:
                file_queue.append((
                    com_item,
                    parent_folder,
                    sel_name,
                    sel_name,
                    list(current_folder_parts),
                    norm_target,
                    include_mask,
                    exclude_mask
                ))

        if summary["cancelled"]:
            summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
            return summary

        # 2. Aşama: Toplanan dosyaları %0'dan %100'e doğrusal ilerleyerek analiz et
        cls.process_file_queue(file_queue, summary, progress_cb=progress_cb, cancel_check=cancel_check)
        summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
        return summary

    @classmethod
    def analyze_profile_rules(cls, shell, current_device, rules, progress_cb=None, cancel_check=None,
                              profile_options=None, profile_name="", usb_selections=None,
                              connected_usb_snapshot=None):
        """Bir yedekleme profilindeki tüm kaynak-hedef kurallarını USB kimlik doğrulamasıyla sırayla analiz eder."""
        start_ts = time.monotonic()
        summary = cls.create_empty_summary()
        file_queue = []

        effective_rules, blocked_rules = prepare_profile_rules_for_analysis(
            rules, connected_snapshot=connected_usb_snapshot, usb_selections=usb_selections
        )
        if blocked_rules:
            summary["usb_blocked_rules"] = blocked_rules
            for br in blocked_rules:
                _logger.warning("USB kuralı engellendi (%s): %s", br.get("rule_name", ""), br.get("message", ""))

        compiled_py = None
        if profile_options and profile_options.get("template_mode") == "python":
            compiled_py = TemplateEngine.compile_python_rule(profile_options.get("python_rule_code", ""))
        template_meta = {
            "device": current_device.get("name", "") if current_device else "",
            "device_type": current_device.get("type", "MTP") if current_device else "MTP",
            "profile": profile_name or "",
            "run_dt": datetime.now(),
            "compiled_py": compiled_py,
        }

        # 1. Aşama: Tüm kuralların klasörlerini tarayarak analiz edilecek dosyaları kuyruğa topla
        resolved_rules = []
        queue_rule_names = []
        queue_rule_meta = []
        for rule in effective_rules:
            if not rule.get("is_active", True):
                continue
            if cancel_check and cancel_check():
                summary["cancelled"] = True
                summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
                return summary

            src_parts = rule.get("source_path", [])
            if isinstance(src_parts, str):
                src_parts = [p.strip() for p in src_parts.replace("/", "\\").split("\\") if p.strip()]
            target_dir = safe_normpath(rule.get("target_dir", ""))
            inc_mask = rule.get("include_mask", "*.*")
            exc_mask = rule.get("exclude_mask", "")
            inc_sub = bool(rule.get("include_subfolders", True))
            r_name = str(rule.get("rule_name") or "").strip()

            if not src_parts or not target_dir:
                continue

            if target_dir not in summary["target_dirs"]:
                summary["target_dirs"].append(target_dir)

            folder_obj = MTPService.resolve_folder_object(shell, current_device, src_parts)
            if not folder_obj:
                _logger.warning("Profil kaynak klasörü bulunamadı: %s", src_parts)
                summary.setdefault("unresolved_sources", []).append("\\".join(src_parts))
                continue
            resolved_rules.append(rule)

            if progress_cb:
                progress_cb(
                    f"Klasörler taranıyor ({len(file_queue)} dosya): {' → '.join(src_parts)}",
                    0,
                    0
                )

            q_start = len(file_queue)
            exc_start = len(summary["excluded_items"])
            cls.scan_folder_recursive(
                folder_obj=folder_obj,
                source_path_parts=src_parts,
                base_dest_dir=target_dir,
                rel_prefix="",
                include_mask=inc_mask,
                exclude_mask=exc_mask,
                summary=summary,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
                file_queue=file_queue,
                include_subfolders=inc_sub,
                profile_options=profile_options
            )
            added_cnt = len(file_queue) - q_start
            queue_rule_names.extend([r_name] * added_cnt)
            usb_name, usb_serial = extract_usb_template_vars(rule)
            r_meta = {
                "usb_name": usb_name,
                "usb_serial": usb_serial,
                "expected_source_usb_key": str(rule.get("expected_source_usb_key") or ""),
                "expected_target_usb_key": str(rule.get("expected_target_usb_key") or ""),
            }
            queue_rule_meta.extend([r_meta] * added_cnt)
            if r_name:
                for ex_item in summary["excluded_items"][exc_start:]:
                    ex_item["rule_name"] = r_name

        if summary["cancelled"]:
            summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
            return summary

        # 2. Aşama: Toplanan dosyaları %0'dan %100'e doğrusal ilerleyerek analiz et
        cls.process_file_queue(
            file_queue, summary, progress_cb=progress_cb, cancel_check=cancel_check,
            profile_options=profile_options, template_meta=template_meta,
            queue_rule_names=queue_rule_names, queue_rule_meta=queue_rule_meta
        )
        if not summary["cancelled"] and profile_options and profile_options.get("versioning_enabled", True) and profile_options.get("version_protect_deleted", False):
            seen_paths = summary.get("_seen_target_paths", set())
            for rule in resolved_rules:
                cls.detect_deleted_target_files(rule, seen_paths, summary, profile_options=profile_options)
        summary.pop("_seen_target_paths", None)
        summary.pop("_queued_deleted_paths", None)
        summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
        return summary

    @staticmethod
    def _is_reparse_or_symlink(path):
        """Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür."""
        return is_reparse_or_symlink(path)

    @staticmethod
    def is_rule_deleted_protected(rule, profile_options):
        """Verilen kural için kaynakta silinen dosyaların '_ib_versions/_deleted' altına taşınıp taşınmayacağını döndürür."""
        if not isinstance(profile_options, dict):
            return False
        if not profile_options.get("versioning_enabled", True) or not profile_options.get("version_protect_deleted", False):
            return False
        scope = str(profile_options.get("version_protect_deleted_scope") or "all").strip().lower()
        if scope != "selected":
            return True
        raw_rules = profile_options.get("version_protect_deleted_rules") or []
        if not isinstance(raw_rules, (list, tuple, set)):
            return False
        selected_lower = {
            str(name or "").strip().lower()
            for name in raw_rules
            if str(name or "").strip()
        }
        if not selected_lower:
            return False
        r_name = str((rule or {}).get("rule_name") or "").strip().lower()
        return bool(r_name and r_name in selected_lower)

    @classmethod
    def detect_deleted_target_files(cls, rule, seen_target_files_lower, summary, profile_options=None):
        """Kaynakta silinmiş olup hedef dizinde hâlâ duran dosyaları tespit eder ve DELETED görevi olarak ekler."""
        if not cls.is_rule_deleted_protected(rule, profile_options):
            return
        target_dir = safe_normpath(rule.get("target_dir"))
        if not target_dir or not os.path.isdir(target_dir):
            return
        inc_mask = rule.get("include_mask", "*.*")
        exc_mask = rule.get("exclude_mask", "")
        inc_sub = bool(rule.get("include_subfolders", True))
        skip_dot = bool(profile_options.get("skip_dot_folders", True))
        queued_set = summary.setdefault("_queued_deleted_paths", set())

        for root, dirs, files in os.walk(target_dir, followlinks=False):
            rel_root = os.path.relpath(root, target_dir)
            rel_root = "" if rel_root == "." else rel_root.replace("/", "\\")
            if not inc_sub:
                dirs[:] = []
            else:
                kept = []
                for d in dirs:
                    if is_system_or_excluded_folder(d, skip_dot=skip_dot):
                        continue
                    if cls._is_reparse_or_symlink(os.path.join(root, d)):
                        continue
                    sub_rel = f"{rel_root}\\{d}".lstrip("\\") if rel_root else d
                    if not cls.is_folder_excluded(sub_rel, d, exc_mask):
                        kept.append(d)
                dirs[:] = kept

            for fname in files:
                rel_path = f"{rel_root}\\{fname}".lstrip("\\") if rel_root else fname
                if not cls.should_include_file(rel_path, fname, inc_mask, exc_mask):
                    continue
                full_path = os.path.normpath(os.path.join(root, fname))
                if cls._is_reparse_or_symlink(full_path):
                    continue
                norm_key = os.path.normcase(full_path)
                if norm_key in seen_target_files_lower or norm_key in queued_set:
                    continue
                queued_set.add(norm_key)
                try:
                    st = os.stat(full_path)
                    f_size = int(st.st_size)
                    dt_mod = cls._safe_fromtimestamp(st.st_mtime, None)
                    mtime_str = dt_mod.strftime("%Y-%m-%d %H:%M:%S") if dt_mod else ""
                except OSError:
                    f_size, mtime_str = 0, ""
                ext = os.path.splitext(fname)[1].lower()
                summary["deleted_count"] += 1
                summary["deleted_bytes"] += f_size
                summary["total_copy_count"] += 1
                summary["total_copy_bytes"] += f_size
                del_task = {
                    "name": fname, "file_ext": ext, "file_category": MTPService.get_file_type(ext),
                    "rel_path": rel_path, "size_bytes": f_size, "previous_size_bytes": f_size,
                    "source_modified_at": mtime_str, "size_str": MTPService.format_file_size(f_size),
                    "action": "DELETED", "source_type": "TARGET_CLEANUP", "source_folder_parts": [],
                    "source_display": "(Kaynakta Silindi)", "dest_folder": os.path.dirname(full_path),
                    "rule_target_dir": target_dir, "target_file_path": full_path,
                    "rule_name": str(rule.get("rule_name") or "").strip(),
                }
                if rule.get("expected_target_usb_key"):
                    del_task["expected_target_usb_key"] = str(rule["expected_target_usb_key"])
                summary["tasks"].append(del_task)

