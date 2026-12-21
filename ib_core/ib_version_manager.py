import os
import re
import shutil
from datetime import datetime, timedelta
from ib_core.ib_safety_utils import atomic_copy_file, is_windows_reserved_name, safe_normpath, validate_windows_path_length
from ib_db.ib_version_queries import VersionQueriesMixin

VERSION_FOLDER_NAME = "_ib_versions"
DELETED_SUBFOLDER_NAME = "_deleted"


class VersionManager(VersionQueriesMixin):
    """Değişen dosyaları _ib_versions klasöründe saklayan, veritabanından çevrimdışı sorgulayan ve kopyalayarak geri yükleyen sınıf."""

    @staticmethod
    def sanitize_folder_name(name):
        """Profil adını dosya sistemi için güvenli klasör adına dönüştürür."""
        raw = (name or "").strip()
        if not raw:
            return "Manuel_Yedek"
        cleaned = re.sub(r'[<>:"/\\|?*]+', "_", raw)
        cleaned = cleaned.strip(". ")
        if not cleaned:
            return "Manuel_Yedek"
        if is_windows_reserved_name(cleaned):
            return f"_{cleaned}"
        return cleaned

    @classmethod
    def is_version_folder_name(cls, folder_name):
        """Verilen klasör adının versiyon muhafaza klasörü olup olmadığını döndürür."""
        low = (folder_name or "").strip().lower()
        return low in (VERSION_FOLDER_NAME.lower(), ".ib_versions")

    @staticmethod
    def _safe_join_under_root(root_dir, *parts):
        """Göreli yol parçalarını kök dizin altında realpath tabanlı güvenli şekilde birleştirir; kök dışına kaçışı engeller."""
        clean_root = safe_normpath(root_dir)
        if not clean_root:
            raise ValueError("Kök dizin boş olamaz.")
        root_real = os.path.realpath(os.path.abspath(clean_root))
        clean_segs = []
        for raw_part in parts:
            text = str(raw_part or "").replace("/", "\\").strip()
            if not text:
                continue
            drv, tail = os.path.splitdrive(text)
            if drv:
                raise ValueError(f"Geçersiz sürücü öneki içeren göreli yol: {raw_part}")
            for seg in tail.split("\\"):
                seg = seg.strip()
                if not seg or seg == ".":
                    continue
                if seg == "..":
                    raise ValueError(f"Üst dizin geçişi ('..') engellendi: {raw_part}")
                clean_segs.append(seg)
        candidate = os.path.abspath(os.path.normpath(os.path.join(root_real, *clean_segs)))
        candidate_real = os.path.realpath(candidate)
        try:
            common = os.path.commonpath([root_real, candidate_real])
        except ValueError as exc:
            raise ValueError(f"Hedef yol kök dizin dışında: {candidate}") from exc
        if os.path.normcase(common) != os.path.normcase(root_real):
            raise ValueError(f"Hedef yol kök dizin dışına taşamaz: {candidate}")
        return candidate

    @classmethod
    def build_version_file_path(
        cls,
        rule_target_dir,
        profile_name,
        session_id,
        session_dt_str,
        rel_path,
        file_name,
        archive_reason="UPDATED",
    ):
        """Değişen veya silinen dosyanın _ib_versions altında saklanacağı görünür hedef yolunu üretir."""
        base_root = safe_normpath(rule_target_dir)
        prof_folder = cls.sanitize_folder_name(profile_name)
        dt_clean = (session_dt_str or datetime.now().strftime("%Y-%m-%d_%H-%M-%S")).replace(":", "-").replace("T", "_")
        session_folder = f"{dt_clean}_S{int(session_id or 0)}"

        rel_clean = (rel_path or "").replace("/", "\\").lstrip("\\")
        rel_dir = os.path.dirname(rel_clean)
        reason_upper = (archive_reason or "UPDATED").strip().upper()
        if reason_upper == "DELETED":
            session_root = os.path.normpath(
                os.path.join(base_root, VERSION_FOLDER_NAME, prof_folder, DELETED_SUBFOLDER_NAME, session_folder)
            )
        else:
            session_root = os.path.normpath(
                os.path.join(base_root, VERSION_FOLDER_NAME, prof_folder, session_folder)
            )
        safe_name = os.path.basename(str(file_name or "").replace("/", "\\"))
        return cls._safe_join_under_root(session_root, rel_dir, safe_name)

    @classmethod
    def archive_before_overwrite(cls, task, session_id, profile_name, session_dt_str="", archive_reason="UPDATED"):
        """Hedefteki mevcut dosyayı üzerine yazılmadan (veya silinme arşivlemesinde) önce _ib_versions klasörüne taşır ve kayıt bilgisini döndürür."""
        target_file_path = os.path.normpath(task.get("target_file_path", "") or "")
        if not target_file_path or not os.path.isfile(target_file_path):
            return None

        dest_folder = os.path.normpath(task.get("dest_folder", "") or os.path.dirname(target_file_path))
        rule_target_dir = os.path.normpath(task.get("rule_target_dir", "") or dest_folder)
        file_name = task.get("name") or os.path.basename(target_file_path)
        rel_path = (task.get("rel_path") or file_name).replace("/", "\\").lstrip("\\")

        try:
            st = os.stat(target_file_path)
            old_size = int(st.st_size)
            old_mtime_str = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        except OSError:
            old_size = int(task.get("previous_size_bytes", 0) or 0)
            old_mtime_str = ""

        now_iso = datetime.now().isoformat(timespec="seconds")
        dt_folder_stamp = session_dt_str or datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        version_file_path = cls.build_version_file_path(
            rule_target_dir=rule_target_dir,
            profile_name=profile_name,
            session_id=session_id,
            session_dt_str=dt_folder_stamp,
            rel_path=rel_path,
            file_name=file_name,
            archive_reason=archive_reason,
        )

        path_ok, path_err = validate_windows_path_length(version_file_path)
        if not path_ok:
            raise OSError(path_err)
        os.makedirs(os.path.dirname(version_file_path), exist_ok=True)
        try:
            os.replace(target_file_path, version_file_path)
        except OSError:
            shutil.copy2(target_file_path, version_file_path)
            try:
                os.remove(target_file_path)
            except OSError:
                pass

        return {
            "session_id": int(session_id or 0),
            "profile_name": profile_name or "",
            "rule_target_dir": rule_target_dir,
            "target_folder": dest_folder,
            "target_file_path": target_file_path,
            "relative_path": rel_path,
            "file_name": file_name,
            "file_ext": os.path.splitext(file_name)[1].lower(),
            "version_file_path": version_file_path,
            "file_size_bytes": old_size,
            "file_modified_at": old_mtime_str,
            "backup_session_at": now_iso,
            "archive_reason": archive_reason or "UPDATED",
        }

    @classmethod
    def rollback_archived_file(cls, version_record):
        """Yeni kopyalama başarısız olursa _ib_versions klasörüne taşınan eski dosyayı ana hedefe geri koyar."""
        if not version_record:
            return
        v_path = version_record.get("version_file_path", "")
        t_path = version_record.get("target_file_path", "")
        if v_path and t_path and os.path.isfile(v_path) and not os.path.isfile(t_path):
            try:
                os.makedirs(os.path.dirname(t_path), exist_ok=True)
                os.replace(v_path, t_path)
            except OSError:
                pass

    @classmethod
    def check_target_drive_online(cls, path_str):
        """Verilen hedef yolun bulunduğu sürücünün/diskin o an bilgisayara takılı olup olmadığını kontrol eder."""
        if not path_str:
            return False
        norm = os.path.normpath(path_str)
        drive, _ = os.path.splitdrive(norm)
        if drive:
            return os.path.exists(drive + "\\")
        return os.path.exists(norm)

    @classmethod
    def restore_version_entries_by_copy(cls, db, entries, custom_dest_root=None, protect_current=True):
        """Seçilen versiyon dosyalarını _ib_versions klasöründen silmeden/taşımadan ana hedefe (veya özel klasöre) KOPYALAR."""
        restored_count = 0
        failed_list = []
        now_stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        now_iso = datetime.now().isoformat(timespec="seconds")

        for item in entries:
            if not item.get("can_restore", True):
                continue
            if item.get("restore_op") == "ARCHIVE_NEW":
                if custom_dest_root:
                    continue
                t_path = os.path.normpath(item.get("target_file_path", "") or "")
                if not t_path or not os.path.isfile(t_path):
                    continue
                try:
                    archived = cls.archive_before_overwrite(
                        task={
                            "target_file_path": t_path,
                            "dest_folder": item.get("target_folder") or os.path.dirname(t_path),
                            "rule_target_dir": item.get("rule_target_dir") or os.path.dirname(t_path),
                            "name": item.get("file_name") or os.path.basename(t_path),
                            "rel_path": item.get("relative_path") or item.get("file_name") or "",
                        },
                        session_id=0,
                        profile_name=item.get("profile_name", ""),
                        session_dt_str=f"{now_stamp}_SNAPSHOT",
                        archive_reason="SNAPSHOT_CLEANUP",
                    )
                    if archived:
                        db.log_file_version(archived)
                    restored_count += 1
                except Exception as err:
                    failed_list.append((item.get("file_name", ""), str(err)))
                continue

            src_path = os.path.normpath(item.get("source_copy_path", "") or "")
            if not src_path or not os.path.isfile(src_path):
                failed_list.append((item.get("file_name", ""), f"Kaynak sürüm dosyası bulunamadı: {src_path}"))
                continue

            rel_path = (item.get("relative_path") or item.get("file_name") or "").replace("/", "\\").lstrip("\\")
            file_name = item.get("file_name") or os.path.basename(src_path)

            if custom_dest_root:
                try:
                    dst_path = cls._safe_join_under_root(custom_dest_root, rel_path)
                except ValueError as path_err:
                    failed_list.append((file_name, str(path_err)))
                    continue
            else:
                dst_path = safe_normpath(item.get("target_file_path", ""))
                rule_root_chk = safe_normpath(item.get("rule_target_dir") or item.get("target_folder") or "")
                if not dst_path:
                    failed_list.append((file_name, "Hedef dosya yolu belirlenemedi."))
                    continue
                if not rule_root_chk:
                    failed_list.append((file_name, "Kural hedef kök dizini tanımlı olmadığı için geri yükleme engellendi."))
                    continue
                try:
                    root_real = os.path.realpath(os.path.abspath(rule_root_chk))
                    dst_real = os.path.realpath(os.path.abspath(dst_path))
                    if os.path.normcase(os.path.commonpath([root_real, dst_real])) != os.path.normcase(root_real):
                        failed_list.append((file_name, f"Hedef dosya yolu kural kök dizini dışında: {dst_path}"))
                        continue
                except ValueError:
                    failed_list.append((file_name, f"Hedef dosya yolu kural kök dizini dışında: {dst_path}"))
                    continue

            if not dst_path:
                failed_list.append((file_name, "Hedef dosya yolu belirlenemedi."))
                continue

            try:
                if os.path.normcase(src_path) == os.path.normcase(dst_path):
                    restored_count += 1
                    continue

                if protect_current and os.path.isfile(dst_path):
                    rule_root = custom_dest_root or item.get("rule_target_dir") or item.get("target_folder") or os.path.dirname(dst_path)
                    prof_name = item.get("profile_name", "")
                    pre_ver_path = cls.build_version_file_path(
                        rule_target_dir=rule_root,
                        profile_name=prof_name,
                        session_id=0,
                        session_dt_str=f"{now_stamp}_RESTORE",
                        rel_path=rel_path,
                        file_name=file_name,
                    )
                    os.makedirs(os.path.dirname(pre_ver_path), exist_ok=True)
                    st_cur = os.stat(dst_path)
                    shutil.copy2(dst_path, pre_ver_path)
                    db.log_file_version({
                        "session_id": 0,
                        "profile_name": prof_name,
                        "rule_target_dir": rule_root,
                        "target_folder": os.path.dirname(dst_path),
                        "relative_path": rel_path,
                        "file_name": file_name,
                        "file_ext": os.path.splitext(file_name)[1].lower(),
                        "version_file_path": pre_ver_path,
                        "file_size_bytes": int(st_cur.st_size),
                        "file_modified_at": datetime.fromtimestamp(st_cur.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                        "backup_session_at": now_iso,
                        "archive_reason": "PRE_RESTORE",
                    })

                path_ok, path_err = validate_windows_path_length(dst_path)
                if not path_ok:
                    raise OSError(path_err)
                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                atomic_copy_file(src_path, dst_path)
                restored_count += 1
            except Exception as err:
                failed_list.append((file_name, str(err)))

        return restored_count, failed_list

    @classmethod
    def normalize_cutoff_datetime(cls, date_text):
        """Kullanıcının girdiği YYYY-AA-GG veya YYYY-AA-GG SS:DD metnini standart ISO karşılaştırma metnine dönüştürür."""
        raw = (date_text or "").strip().replace("/", "-")
        if not raw:
            raise ValueError("Lütfen geçerli bir tarih girin (Örn: 2026-11-18 veya 2026-11-18 14:30).")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(raw, fmt)
                return dt.isoformat(timespec="seconds")
            except ValueError:
                continue
        raise ValueError("Tarih formatı geçersiz. Lütfen 'YYYY-AA-GG' veya 'YYYY-AA-GG SS:DD' formatında girin.")

    @classmethod
    def preview_versions_before_date(cls, db, profile_name, cutoff_text, reason_scope="ALL"):
        """Belirtilen tarihten önceki versiyonların sayısını, toplam boyutunu ve kayıt listesini döndürür."""
        cutoff_iso = cls.normalize_cutoff_datetime(cutoff_text)
        pname = (profile_name or "").strip()
        scope = (reason_scope or "ALL").strip().upper()
        reason_clause = ""
        if scope == "DELETED":
            reason_clause = " AND upper(COALESCE(archive_reason, '')) = 'DELETED'"
        elif scope == "NON_DELETED":
            reason_clause = " AND upper(COALESCE(archive_reason, 'UPDATED')) != 'DELETED'"
        with db.get_connection() as conn:
            if pname == "__ALL__":
                rows = conn.execute(f"""
                    SELECT id, profile_name, file_name, relative_path, version_file_path,
                           file_size_bytes, backup_session_at, rule_target_dir, archive_reason
                    FROM file_versions
                    WHERE is_deleted = 0 AND backup_session_at < ?{reason_clause}
                    ORDER BY backup_session_at ASC
                """, (cutoff_iso,)).fetchall()
            else:
                rows = conn.execute(f"""
                    SELECT id, profile_name, file_name, relative_path, version_file_path,
                           file_size_bytes, backup_session_at, rule_target_dir, archive_reason
                    FROM file_versions
                    WHERE is_deleted = 0
                      AND lower(COALESCE(profile_name, '')) = lower(?)
                      AND backup_session_at < ?{reason_clause}
                    ORDER BY backup_session_at ASC
                """, (pname, cutoff_iso)).fetchall()
            records = [dict(r) for r in rows]
            total_bytes = sum(int(r.get("file_size_bytes", 0) or 0) for r in records)
            return cutoff_iso, records, total_bytes

    @classmethod
    def _resolve_versions_boundary(cls, version_path, rule_target_dir=""):
        """Versiyon dosyasının gerçekten _ib_versions kökü altında olduğunu doğrular ve (geçerli_mi, stop_root) döndürür."""
        clean_v = safe_normpath(version_path)
        if not clean_v:
            return False, ""
        v_real = os.path.realpath(os.path.abspath(clean_v))
        clean_rule = safe_normpath(rule_target_dir)
        if clean_rule:
            expected_root = os.path.realpath(os.path.abspath(os.path.join(clean_rule, VERSION_FOLDER_NAME)))
            try:
                common = os.path.commonpath([expected_root, v_real])
                if os.path.normcase(common) == os.path.normcase(expected_root) and os.path.normcase(v_real) != os.path.normcase(expected_root):
                    return True, expected_root
            except ValueError:
                return False, ""
            return False, ""
        cur = os.path.dirname(v_real)
        while cur:
            if os.path.basename(cur).lower() == VERSION_FOLDER_NAME.lower():
                return True, cur
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent
        return False, ""

    @classmethod
    def _delete_version_records(cls, db, records, clean_missing_online=False, chunk_size=500):
        """Verilen versiyon kayıtlarının diskteki dosyalarını _ib_versions sınırı içinde doğrular, siler ve DB'yi günceller."""
        deleted_count = 0
        freed_bytes = 0
        deleted_ids = []
        touched_dirs = {}

        for rec in (records or []):
            v_path = safe_normpath(rec["version_file_path"])
            f_size = int(rec["file_size_bytes"] or 0)
            rule_dir = rec.get("rule_target_dir") if isinstance(rec, dict) else (rec["rule_target_dir"] if "rule_target_dir" in rec.keys() else "")
            in_bounds, stop_root = cls._resolve_versions_boundary(v_path, rule_target_dir=rule_dir)
            removed = False
            if in_bounds and v_path and os.path.isfile(v_path):
                try:
                    os.remove(v_path)
                    removed = True
                    touched_dirs[os.path.dirname(v_path)] = stop_root
                except OSError:
                    removed = False
            elif clean_missing_online and in_bounds and v_path and not os.path.exists(v_path):
                if cls.check_target_drive_online(rule_dir or v_path):
                    removed = True

            if removed:
                deleted_count += 1
                freed_bytes += f_size
                deleted_ids.append(int(rec["id"]))

        for d_path in sorted(touched_dirs.keys(), key=len, reverse=True):
            cls._cleanup_empty_version_dirs(d_path, stop_root=touched_dirs[d_path])

        if deleted_ids:
            now_iso = datetime.now().isoformat(timespec="seconds")
            step = max(1, int(chunk_size or 500))
            with db.get_connection() as conn:
                for i in range(0, len(deleted_ids), step):
                    batch = deleted_ids[i:i + step]
                    placeholders = ",".join("?" for _ in batch)
                    conn.execute(
                        f"UPDATE file_versions SET is_deleted = 1, deleted_at = ? WHERE id IN ({placeholders})",
                        [now_iso] + batch,
                    )
                conn.commit()

        return deleted_count, freed_bytes

    @classmethod
    def delete_versions_before_date(cls, db, profile_name, cutoff_text, reason_scope="ALL"):
        """Belirtilen tarihten önceki versiyon dosyalarını _ib_versions klasöründen siler ve veritabanını günceller."""
        cutoff_iso, records, _ = cls.preview_versions_before_date(
            db, profile_name, cutoff_text, reason_scope=reason_scope
        )
        deleted_count, freed_bytes = cls._delete_version_records(db, records, clean_missing_online=True)
        return deleted_count, freed_bytes, cutoff_iso

    @classmethod
    def _cleanup_empty_version_dirs(cls, start_dir, stop_root=None):
        """Silinen versiyon dosyalarından sonra boş kalan alt klasörleri yalnızca _ib_versions kök sınırına kadar temizler."""
        clean_start = safe_normpath(start_dir)
        if not clean_start:
            return
        cur = os.path.realpath(os.path.abspath(clean_start))
        stop_real = os.path.realpath(os.path.abspath(stop_root)) if safe_normpath(stop_root) else ""
        if not stop_real:
            ok_bound, stop_real = cls._resolve_versions_boundary(os.path.join(cur, "_probe"))
            if not ok_bound or not stop_real:
                return
        while cur and os.path.isdir(cur):
            if os.path.normcase(cur) == os.path.normcase(stop_real):
                break
            if os.path.basename(cur).lower() == VERSION_FOLDER_NAME.lower():
                break
            try:
                if os.path.normcase(os.path.commonpath([stop_real, cur])) != os.path.normcase(stop_real):
                    break
                if not os.listdir(cur):
                    os.rmdir(cur)
                    parent = os.path.dirname(cur)
                    if parent == cur:
                        break
                    cur = parent
                else:
                    break
            except (OSError, ValueError):
                break

    @classmethod
    def apply_profile_retention_policy(cls, db, profile_name, profile_options):
        """Profilde maksimum sürüm sayısı, genel/silinen saklama günü veya kota tanımlıysa eski sürümleri otomatik temizler."""
        if not isinstance(profile_options, dict):
            return
        pname = (profile_name or "").strip()

        def _parse_positive_int(raw_val):
            if raw_val is None or raw_val == "":
                return None
            try:
                num = int(raw_val)
                return num if num > 0 else None
            except (TypeError, ValueError):
                return None

        retention_days = _parse_positive_int(profile_options.get("version_retention_days"))
        deleted_retention_days = _parse_positive_int(profile_options.get("version_deleted_retention_days"))

        if retention_days is not None:
            cutoff_dt = (datetime.now() - timedelta(days=retention_days)).strftime("%Y-%m-%d %H:%M:%S")
            scope = "NON_DELETED" if deleted_retention_days is not None else "ALL"
            cls.delete_versions_before_date(db, pname, cutoff_dt, reason_scope=scope)

        if deleted_retention_days is not None:
            del_cutoff_dt = (datetime.now() - timedelta(days=deleted_retention_days)).strftime("%Y-%m-%d %H:%M:%S")
            cls.delete_versions_before_date(db, pname, del_cutoff_dt, reason_scope="DELETED")

        max_count = _parse_positive_int(profile_options.get("version_max_count"))
        if max_count is not None:
            cls._enforce_max_versions_per_file(db, pname, max_count)

        max_quota_gb = profile_options.get("version_max_quota_gb")
        if max_quota_gb is not None:
            try:
                quota_bytes = int(float(max_quota_gb) * 1024 * 1024 * 1024)
                if quota_bytes > 0:
                    cls._enforce_max_quota_bytes(db, pname, quota_bytes)
            except (TypeError, ValueError):
                pass

    @classmethod
    def _enforce_max_versions_per_file(cls, db, profile_name, max_versions):
        """Her dosya için en son N versiyonu koruyup daha eski olan fazlalık versiyonları siler."""
        pname = (profile_name or "").strip()
        with db.get_connection() as conn:
            rows = conn.execute("""
                SELECT id, relative_path, target_folder, version_file_path, file_size_bytes
                FROM file_versions
                WHERE is_deleted = 0 AND lower(COALESCE(profile_name, '')) = lower(?)
                ORDER BY backup_session_at DESC, id DESC
            """, (pname,)).fetchall()

        grouped = {}
        to_delete = []
        for r in rows:
            key = (
                (r["relative_path"] or "").replace("/", "\\").lstrip("\\").lower(),
                os.path.normpath(r["target_folder"] or "").lower(),
            )
            grouped[key] = grouped.get(key, 0) + 1
            if grouped[key] > max_versions:
                to_delete.append(dict(r))

        cls._delete_version_records(db, to_delete, clean_missing_online=False)

    @classmethod
    def _enforce_max_quota_bytes(cls, db, profile_name, max_quota_bytes):
        """Profilin _ib_versions toplam boyutu kotayı aşarsa önce UPDATED ara sürümlerini silip DELETED dosyalarını en sona bırakarak kotanın altına indirir."""
        pname = (profile_name or "").strip()
        with db.get_connection() as conn:
            rows = conn.execute("""
                SELECT id, rule_target_dir, target_folder, relative_path,
                       version_file_path, file_size_bytes, backup_session_at, archive_reason
                FROM file_versions
                WHERE is_deleted = 0 AND lower(COALESCE(profile_name, '')) = lower(?)
                ORDER BY backup_session_at ASC, id ASC
            """, (pname,)).fetchall()

        total_bytes = sum(int(r["file_size_bytes"] or 0) for r in rows)
        if total_bytes <= max_quota_bytes:
            return

        latest_deleted_id_by_file = {}
        for r in rows:
            reason = (r["archive_reason"] or "UPDATED").strip().upper()
            if reason == "DELETED":
                file_key = (
                    (r["relative_path"] or "").replace("/", "\\").lstrip("\\").lower(),
                    os.path.normpath(r["target_folder"] or "").lower(),
                )
                latest_deleted_id_by_file[file_key] = int(r["id"])

        def _eviction_priority(row):
            reason = (row["archive_reason"] or "UPDATED").strip().upper()
            if reason in ("", "UPDATED"):
                tier = 0
            elif reason != "DELETED":
                tier = 1
            else:
                file_key = (
                    (row["relative_path"] or "").replace("/", "\\").lstrip("\\").lower(),
                    os.path.normpath(row["target_folder"] or "").lower(),
                )
                tier = 3 if int(row["id"]) == latest_deleted_id_by_file.get(file_key) else 2
            return (tier, row["backup_session_at"] or "", int(row["id"]))

        prioritized_rows = sorted(rows, key=_eviction_priority)

        to_delete = []
        for r in prioritized_rows:
            if total_bytes <= max_quota_bytes:
                break
            sz = int(r["file_size_bytes"] or 0)
            to_delete.append(dict(r))
            total_bytes -= sz

        cls._delete_version_records(db, to_delete, clean_missing_online=False)

    @classmethod
    def _get_active_version_totals(cls, db, profile_name=None):
        """Veritabanındaki aktif (silinmemiş) versiyonların toplam sayısını ve toplam baytını döndürür."""
        with db.get_connection() as conn:
            if profile_name is None or profile_name == "__ALL__":
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt, COALESCE(SUM(file_size_bytes), 0) AS total_b FROM file_versions WHERE is_deleted = 0"
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT COUNT(*) AS cnt, COALESCE(SUM(file_size_bytes), 0) AS total_b FROM file_versions WHERE is_deleted = 0 AND lower(COALESCE(profile_name, '')) = lower(?)",
                    ((profile_name or "").strip(),),
                ).fetchone()
            return int(row["cnt"] or 0), int(row["total_b"] or 0)

    @classmethod
    def run_retention_cleanup_with_report(cls, db, profile_name=None):
        """Belirtilen profil veya tüm profiller için kayıtlı saklama politikalarını çalıştırıp temizlenen adet ve boyutu döndürür."""
        target_key = "__ALL__" if profile_name is None else profile_name
        before_cnt, before_bytes = cls._get_active_version_totals(db, target_key)

        profiles = db.get_all_profiles()
        for prof in profiles:
            pname = prof.get("name", "")
            if profile_name is not None and profile_name != "__ALL__":
                if pname.lower() != (profile_name or "").strip().lower():
                    continue
            opts = prof.get("options", {}) if isinstance(prof.get("options"), dict) else {}
            if opts.get("versioning_enabled", True):
                cls.apply_profile_retention_policy(db, pname, opts)

        after_cnt, after_bytes = cls._get_active_version_totals(db, target_key)
        return max(0, before_cnt - after_cnt), max(0, before_bytes - after_bytes)

    @classmethod
    def purge_all_versions_for_profile(cls, db, profile_name):
        """Seçili profilin (veya __ALL__ için tümünün) _ib_versions altındaki tüm eski sürümlerini güncel yedeğe dokunmadan siler."""
        pname = (profile_name or "").strip()
        with db.get_connection() as conn:
            if pname == "__ALL__":
                rows = conn.execute("""
                    SELECT id, version_file_path, file_size_bytes, rule_target_dir
                    FROM file_versions WHERE is_deleted = 0
                """).fetchall()
            else:
                rows = conn.execute("""
                    SELECT id, version_file_path, file_size_bytes, rule_target_dir
                    FROM file_versions
                    WHERE is_deleted = 0 AND lower(COALESCE(profile_name, '')) = lower(?)
                """, (pname,)).fetchall()

        return cls._delete_version_records(db, [dict(r) for r in rows], clean_missing_online=True)
