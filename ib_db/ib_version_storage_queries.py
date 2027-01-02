import json
import os
from datetime import datetime
from ib_core.ib_safety_utils import (
    is_hidden_or_system_stat,
    is_reparse_or_symlink,
    is_system_or_excluded_folder,
    safe_normpath,
)


class VersionStorageQueriesMixin:
    """_ib_versions depolama alanı kullanımı ve saklama politikası özet sorgularını sağlayan Mixin."""

    @staticmethod
    def _parse_iso_cutoff_timestamp(cutoff_str):
        """ISO/tarih metnini (YYYY-MM-DD[T ]HH:MM:SS) epoch saniyesine dönüştürür; geçersizse None döndürür."""
        raw = (cutoff_str or "").strip().replace("T", " ")
        if not raw:
            return None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                return datetime.strptime(raw[:19] if len(raw) >= 19 else raw, fmt).timestamp()
            except ValueError:
                continue
        return None

    @staticmethod
    def _build_tracked_top_folders_scope(conn, profile_name, all_logs, session_id=None):
        """Seçili oturumda (veya session_id yoksa profil geçmişinde) işlem görmüş üst klasör kapsamını döndürür."""
        by_root = {}
        global_dirs = set()
        root_files_roots = set()
        global_root_files = False

        def _register(rel_path, rule_target_dir, target_folder):
            nonlocal global_root_files
            clean_rel = (rel_path or "").replace("/", "\\").lstrip("\\")
            if not clean_rel:
                return
            r_dir = safe_normpath(rule_target_dir or "")
            if not r_dir:
                r_dir = safe_normpath(target_folder or "")
            root_k = os.path.normcase(r_dir) if r_dir else ""
            if "\\" in clean_rel:
                top_k = os.path.normcase(clean_rel.split("\\", 1)[0])
                if not top_k:
                    return
                global_dirs.add(top_k)
                if root_k:
                    by_root.setdefault(root_k, set()).add(top_k)
            else:
                global_root_files = True
                if root_k:
                    root_files_roots.add(root_k)

        for lr in all_logs or ():
            if session_id is not None and int(lr["session_id"] or 0) != int(session_id):
                continue
            _register(lr["relative_path"] or lr["file_name"], lr["rule_target_dir"], lr["target_folder"])

        if session_id is not None:
            ver_rows = conn.execute(
                """
                SELECT DISTINCT rule_target_dir, target_folder, relative_path, file_name
                FROM file_versions
                WHERE session_id = ?
                  AND is_deleted = 0
                """,
                (int(session_id),),
            ).fetchall()
        else:
            ver_rows = conn.execute(
                """
                SELECT DISTINCT rule_target_dir, target_folder, relative_path, file_name
                FROM file_versions
                WHERE lower(COALESCE(profile_name, '')) = lower(?)
                  AND is_deleted = 0
                """,
                ((profile_name or "").strip(),),
            ).fetchall()
        for vr in ver_rows:
            _register(vr["relative_path"] or vr["file_name"], vr["rule_target_dir"], vr["target_folder"])

        return {
            "by_root": by_root,
            "global_dirs": global_dirs,
            "root_files_roots": root_files_roots,
            "global_root_files": global_root_files,
        }

    @staticmethod
    def _item_matches_tracked_scope(rel_path, rule_target_dir, target_folder, tracked_scope):
        """Bir dosyanın tracked_scope içindeki takip edilen üst klasör veya kök dosya kapsamında olup olmadığını döndürür."""
        if tracked_scope is None:
            return True
        clean_rel = (rel_path or "").replace("/", "\\").lstrip("\\")
        if not clean_rel:
            return False
        r_dir = safe_normpath(rule_target_dir or target_folder or "")
        root_k = os.path.normcase(r_dir) if r_dir else ""
        by_root = tracked_scope.get("by_root") or {}
        root_file_set = tracked_scope.get("root_files_roots") or set()
        if root_k and (root_k in by_root or root_k in root_file_set):
            allowed_dirs = by_root.get(root_k, set())
            allow_root_files = root_k in root_file_set
        else:
            allowed_dirs = tracked_scope.get("global_dirs") or set()
            allow_root_files = bool(tracked_scope.get("global_root_files", False))

        if "\\" in clean_rel:
            top_k = os.path.normcase(clean_rel.split("\\", 1)[0])
            return top_k in allowed_dirs
        return allow_root_files

    @staticmethod
    def _get_session_target_drives(conn, session_id, target_usb_info_json=""):
        """Seçili yedekleme oturumunun hedef sürücü harflerini (örn. {'D:'}) küme olarak döndürür."""
        drives = set()

        def _add_drive(path_or_letter, is_letter=False):
            raw = str(path_or_letter or "").strip()
            if not raw:
                return
            if is_letter:
                ch = raw.rstrip(":\\").upper()
                if len(ch) == 1 and ch.isalpha():
                    drives.add(f"{ch}:")
                return
            drv, _ = os.path.splitdrive(os.path.normpath(raw))
            if drv:
                drives.add(drv.upper())

        parsed_usb = []
        if isinstance(target_usb_info_json, list):
            parsed_usb = target_usb_info_json
        elif isinstance(target_usb_info_json, str) and target_usb_info_json.strip():
            try:
                val = json.loads(target_usb_info_json)
                if isinstance(val, list):
                    parsed_usb = val
            except Exception:
                parsed_usb = []

        for item in parsed_usb:
            if not isinstance(item, dict):
                continue
            _add_drive(item.get("target_dir"))
            _add_drive(item.get("drive_letter"), is_letter=True)

        for sql in (
            "SELECT DISTINCT rule_target_dir, target_folder FROM backup_file_logs WHERE session_id = ? AND status = 'SUCCESS'",
            "SELECT DISTINCT rule_target_dir, target_folder FROM file_versions WHERE session_id = ? AND is_deleted = 0",
        ):
            for row in conn.execute(sql, (int(session_id),)).fetchall():
                _add_drive(row["rule_target_dir"])
                _add_drive(row["target_folder"])

        return drives

    @staticmethod
    def _parse_usb_info_items(target_usb_info_json):
        """Oturumun target_usb_info_json alanını sözlük listesi olarak ayrıştırır."""
        if isinstance(target_usb_info_json, list):
            return [x for x in target_usb_info_json if isinstance(x, dict)]
        if isinstance(target_usb_info_json, str) and target_usb_info_json.strip():
            try:
                val = json.loads(target_usb_info_json)
                if isinstance(val, list):
                    return [x for x in val if isinstance(x, dict)]
            except Exception:
                pass
        return []

    @classmethod
    def _extract_session_usb_keys(cls, target_usb_info_json):
        """Seçili oturumun target_usb_info_json kaydından USB donanım anahtarlarını (usb_key) küme olarak döndürür."""
        keys = set()
        for item in cls._parse_usb_info_items(target_usb_info_json):
            ukey = str(item.get("usb_key") or "").strip()
            if ukey and (item.get("is_usb") or ukey):
                keys.add(ukey)
        return keys

    @classmethod
    def _get_profile_sessions_usb_map(cls, conn, profile_name):
        """Profildeki tüm oturumların usb_key kümelerini ve kayıtlı sürücü harflerini session_id bazında döndürür."""
        sess_usb_keys = {}
        usb_recorded_drives = {}
        rows = conn.execute(
            "SELECT id, COALESCE(target_usb_info_json, '[]') AS target_usb_info_json "
            "FROM backup_sessions WHERE lower(COALESCE(profile_name, '')) = lower(?)",
            ((profile_name or "").strip(),),
        ).fetchall()
        for row in rows:
            sid = int(row["id"] or 0)
            keys = set()
            for item in cls._parse_usb_info_items(row["target_usb_info_json"]):
                ukey = str(item.get("usb_key") or "").strip()
                if not ukey:
                    continue
                keys.add(ukey)
                raw_drv = str(item.get("drive_letter") or "").strip().rstrip(":\\").upper()
                if len(raw_drv) == 1 and raw_drv.isalpha():
                    usb_recorded_drives.setdefault(ukey, set()).add(f"{raw_drv}:")
                tgt = str(item.get("target_dir") or "").strip()
                if tgt:
                    drv, _ = os.path.splitdrive(os.path.normpath(tgt))
                    if drv:
                        usb_recorded_drives.setdefault(ukey, set()).add(drv.upper())
            if keys:
                sess_usb_keys[sid] = keys
        return sess_usb_keys, usb_recorded_drives

    @classmethod
    def _session_or_drive_matches(cls, session_id, path_str, allowed_drives, allowed_usb_keys, sess_usb_map):
        """Kayıtlı oturumun usb_key veya sürücü harfi bazında seçili oturumun hedef diskiyle eşleşip eşleşmediğini döndürür."""
        if allowed_usb_keys:
            sid = int(session_id or 0)
            other_keys = sess_usb_map.get(sid) if sid > 0 else None
            if other_keys:
                return bool(allowed_usb_keys & other_keys)
        return cls._path_matches_target_drives(path_str, allowed_drives)

    @classmethod
    def _resolve_live_usb_drive_remap(cls, allowed_usb_keys, usb_recorded_drives):
        """Takılı USB donanım kimliğine göre değişen sürücü harfleri için eski->yeni sürücü eşleme tablosu döndürür."""
        if not allowed_usb_keys:
            return {}
        try:
            from ib_core.ib_usb_resolver import (
                _normalize_connected_snapshot,
                extract_drive_letter_usb,
                scan_connected_usb_identities,
            )
            snap = _normalize_connected_snapshot(scan_connected_usb_identities(fresh=False))
        except Exception:
            return {}
        by_key = snap.get("by_key") or {}
        remap = {}
        for ukey in allowed_usb_keys:
            live = by_key.get(ukey)
            if not live:
                continue
            live_ch = extract_drive_letter_usb(live.get("drive_letter"))
            if not live_ch:
                continue
            live_colon = f"{live_ch.upper()}:"
            for rec_colon in usb_recorded_drives.get(ukey, ()):
                if rec_colon and rec_colon.upper() != live_colon:
                    remap[rec_colon.upper()] = live_colon
        return remap

    @staticmethod
    def _remap_path_drive(path_str, drive_remap):
        """Verilen yolun sürücü harfini drive_remap sözlüğüne göre güncel takılı sürücü harfine çevirir."""
        if not path_str or not drive_remap:
            return path_str
        norm = os.path.normpath(path_str)
        drv, tail = os.path.splitdrive(norm)
        if drv:
            new_drv = drive_remap.get(drv.upper())
            if new_drv:
                return new_drv + tail
        return path_str

    @classmethod
    def _resolve_session_scope_context(cls, conn, profile_name, session_id, target_usb_info_json=""):
        """Seçili oturumun hedef sürücü, usb_key haritası ve canlı sürücü eşleme bilgilerini döndürür."""
        allowed_drives = cls._get_session_target_drives(conn, int(session_id), target_usb_info_json)
        allowed_usb_keys = cls._extract_session_usb_keys(target_usb_info_json)
        if allowed_usb_keys:
            sess_usb_map, usb_recorded_drives = cls._get_profile_sessions_usb_map(conn, profile_name)
            drive_remap = cls._resolve_live_usb_drive_remap(allowed_usb_keys, usb_recorded_drives)
        else:
            sess_usb_map, drive_remap = {}, {}
        return allowed_drives, allowed_usb_keys, sess_usb_map, drive_remap

    @staticmethod
    def _path_matches_target_drives(path_str, allowed_drives):
        """Verilen yolun sürücü harfinin izin verilen hedef sürücüler kümesinde olup olmadığını döndürür."""
        if not allowed_drives:
            return True
        drv, _ = os.path.splitdrive(os.path.normpath(path_str or ""))
        if drv:
            return drv.upper() in allowed_drives
        return True

    @classmethod
    def _collect_live_target_snapshot_items(
        cls,
        db,
        profile_name,
        sess_cutoff,
        earliest_after_map,
        state_at_target_map,
        later_new_map,
        deleted_at_or_before_keys=None,
        tracked_scope=None,
        allowed_drives=None,
        drive_remap=None,
    ):
        """Tam Ayna modunda veritabanı kaydı bulunmayan (önceden mevcut / SKIPPED) canlı hedef dosyalarını diskten tamamlar."""
        from ib_core.ib_backup_filters import BackupFilterMixin

        pname = (profile_name or "").strip()
        deleted_keys = deleted_at_or_before_keys or set()
        cutoff_ts = cls._parse_iso_cutoff_timestamp(sess_cutoff)

        scan_rules = []
        seen_roots = set()
        profile_opts = {}
        try:
            for prof in db.get_all_profiles():
                if (prof.get("name") or "").strip().lower() == pname.lower():
                    profile_opts = prof.get("options", {}) if isinstance(prof.get("options"), dict) else {}
                    for rule in prof.get("rules", []) or []:
                        t_root = safe_normpath(rule.get("target_dir", ""))
                        if not t_root:
                            continue
                        norm_k = os.path.normcase(t_root)
                        if norm_k in seen_roots:
                            continue
                        seen_roots.add(norm_k)
                        scan_rules.append({
                            "target_dir": t_root,
                            "include_mask": rule.get("include_mask", "*.*"),
                            "exclude_mask": rule.get("exclude_mask", ""),
                            "include_subfolders": bool(rule.get("include_subfolders", True)),
                        })
                    break
        except Exception:
            pass

        if not scan_rules:
            for src_map in (state_at_target_map, earliest_after_map, later_new_map):
                for row in (src_map or {}).values():
                    t_root = safe_normpath(row["rule_target_dir"] or row["target_folder"])
                    if not t_root:
                        continue
                    norm_k = os.path.normcase(t_root)
                    if norm_k in seen_roots:
                        continue
                    seen_roots.add(norm_k)
                    scan_rules.append({
                        "target_dir": t_root,
                        "include_mask": "*.*",
                        "exclude_mask": "",
                        "include_subfolders": True,
                    })

        skip_dot = bool(profile_opts.get("skip_dot_folders", True))
        skip_hidden = bool(profile_opts.get("skip_hidden_system", True)) if profile_opts else False
        extra_items = []
        added_keys = set()
        known_keys = set()
        for src_map in (earliest_after_map, state_at_target_map, later_new_map):
            for rk, tk in (src_map or {}):
                known_keys.add((rk, cls._remap_path_drive(tk, drive_remap).lower()))
        for rk, tk in deleted_keys:
            known_keys.add((rk, cls._remap_path_drive(tk, drive_remap).lower()))

        effective_drives = set(allowed_drives or ()) | set((drive_remap or {}).values())
        for rule in scan_rules:
            raw_root = rule["target_dir"]
            if effective_drives and not cls._path_matches_target_drives(raw_root, effective_drives):
                continue
            target_root = cls._remap_path_drive(raw_root, drive_remap)
            if not cls.check_target_drive_online(target_root) or not os.path.isdir(target_root):
                continue
            allowed_top_dirs = None
            allow_root_files = True
            if tracked_scope is not None:
                root_k = os.path.normcase(raw_root)
                by_root = tracked_scope.get("by_root") or {}
                root_file_set = tracked_scope.get("root_files_roots") or set()
                if root_k in by_root or root_k in root_file_set:
                    allowed_top_dirs = by_root.get(root_k, set())
                    allow_root_files = root_k in root_file_set
                else:
                    allowed_top_dirs = tracked_scope.get("global_dirs") or set()
                    allow_root_files = bool(tracked_scope.get("global_root_files", False))
                if not allowed_top_dirs and not allow_root_files:
                    continue
            inc_mask = rule["include_mask"]
            exc_mask = rule["exclude_mask"]
            inc_sub = rule["include_subfolders"]
            stack = [(target_root, "")]

            while stack:
                curr_dir, curr_rel = stack.pop()
                try:
                    with os.scandir(curr_dir) as entries:
                        for entry in entries:
                            try:
                                item_name = entry.name
                                if entry.is_dir(follow_symlinks=False):
                                    if not inc_sub:
                                        continue
                                    if not curr_rel and allowed_top_dirs is not None:
                                        if os.path.normcase(item_name) not in allowed_top_dirs:
                                            continue
                                    if is_system_or_excluded_folder(item_name, skip_dot=skip_dot):
                                        continue
                                    if is_reparse_or_symlink(entry.path):
                                        continue
                                    if skip_hidden and is_hidden_or_system_stat(entry.stat(follow_symlinks=False)):
                                        continue
                                    sub_rel = f"{curr_rel}\\{item_name}".lstrip("\\") if curr_rel else item_name
                                    if BackupFilterMixin.is_folder_excluded(sub_rel, item_name, exc_mask):
                                        continue
                                    stack.append((entry.path, sub_rel))
                                else:
                                    if not curr_rel and not allow_root_files:
                                        continue
                                    if is_reparse_or_symlink(entry.path):
                                        continue
                                    file_rel = f"{curr_rel}\\{item_name}".lstrip("\\") if curr_rel else item_name
                                    if not BackupFilterMixin.should_include_file(file_rel, item_name, inc_mask, exc_mask):
                                        continue
                                    t_dir = os.path.normpath(curr_dir)
                                    key = (file_rel.lower(), t_dir.lower())
                                    if key in known_keys or key in added_keys:
                                        continue
                                    st = entry.stat(follow_symlinks=False)
                                    if skip_hidden and is_hidden_or_system_stat(st):
                                        continue
                                    if cutoff_ts is not None and st.st_mtime > (cutoff_ts + 2.0):
                                        continue
                                    added_keys.add(key)
                                    try:
                                        mtime_str = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                                    except (ValueError, OverflowError, OSError):
                                        mtime_str = "-"
                                    full_path = os.path.normpath(entry.path)
                                    extra_items.append({
                                        "version_id": None,
                                        "session_id": None,
                                        "entry_type": "UNCHANGED_LIVE",
                                        "file_name": item_name,
                                        "relative_path": file_rel,
                                        "size_bytes": int(st.st_size),
                                        "file_modified_at": mtime_str,
                                        "backup_at": sess_cutoff,
                                        "archive_reason": "LIVE_PREEXISTING",
                                        "status_label": "🟢 O Tarihte Mevcut (Değişmedi — Ana Yedekten)",
                                        "source_copy_path": full_path,
                                        "target_file_path": full_path,
                                        "target_folder": t_dir,
                                        "rule_target_dir": target_root,
                                        "profile_name": pname,
                                        "can_restore": True,
                                    })
                            except OSError:
                                continue
                except OSError:
                    continue

        return extra_items

    @staticmethod
    def _build_policy_summary(options):
        """Profil seçeneklerinden okunabilir saklama politikası özeti üretir."""
        opts = options if isinstance(options, dict) else {}
        if not opts.get("versioning_enabled", True):
            return "⛔ Versiyonlama Kapalı"
        parts = []
        if opts.get("version_max_count"):
            parts.append(f"Maks {opts['version_max_count']} sürüm")
        if opts.get("version_retention_days"):
            parts.append(f"{opts['version_retention_days']} gün")
        if opts.get("version_deleted_retention_days"):
            parts.append(f"Silinen {opts['version_deleted_retention_days']} gün")
        if opts.get("version_max_quota_gb"):
            parts.append(f"{opts['version_max_quota_gb']} GB kota")
        if opts.get("version_max_file_mb"):
            parts.append(f"Maks dosya {opts['version_max_file_mb']} MB")
        if opts.get("version_protect_deleted"):
            scope = str(opts.get("version_protect_deleted_scope") or "all").strip().lower()
            if scope == "selected":
                sel_cnt = len([n for n in (opts.get("version_protect_deleted_rules") or []) if str(n or "").strip()])
                parts.append(f"Silinen Koruma ({sel_cnt} kural)")
            else:
                parts.append("Silinen Koruma")
        return " • ".join(parts) if parts else "Sınırsız Saklama"

    @classmethod
    def get_storage_dashboard_rows(cls, db):
        """Tüm profiller ve manuel yedeklemeler için _ib_versions disk kullanımı ve saklama politikası özetini döndürür."""
        profiles_map = {}
        for p in db.get_all_profiles():
            pname = p["name"]
            roots = []
            for r in p.get("rules", []):
                td = os.path.normpath((r.get("target_dir") or "").strip())
                if td and td not in roots:
                    roots.append(td)
            opts = p.get("options", {}) if isinstance(p.get("options"), dict) else {}
            profiles_map[pname.lower()] = {
                "profile_name": pname,
                "profile_display": pname,
                "target_roots": roots,
                "version_count": 0,
                "version_bytes": 0,
                "session_count": 0,
                "oldest_version_at": "",
                "newest_version_at": "",
                "deleted_reason_count": 0,
                "profile_options": opts,
                "policy_summary": cls._build_policy_summary(opts),
                "has_policy_limits": bool(
                    opts.get("versioning_enabled", True)
                    and (
                        opts.get("version_max_count")
                        or opts.get("version_retention_days")
                        or opts.get("version_deleted_retention_days")
                        or opts.get("version_max_quota_gb")
                    )
                ),
            }

        with db.get_connection() as conn:
            ver_rows = conn.execute("""
                SELECT COALESCE(profile_name, '') AS pname,
                       COUNT(*) AS vcnt,
                       COALESCE(SUM(file_size_bytes), 0) AS vbytes,
                       MIN(backup_session_at) AS oldest_at,
                       MAX(backup_session_at) AS newest_at,
                       SUM(CASE WHEN upper(COALESCE(archive_reason, '')) = 'DELETED' THEN 1 ELSE 0 END) AS del_cnt
                FROM file_versions
                WHERE is_deleted = 0
                GROUP BY COALESCE(profile_name, '')
            """).fetchall()

            root_rows = conn.execute("""
                SELECT DISTINCT COALESCE(profile_name, '') AS pname, rule_target_dir
                FROM file_versions
                WHERE is_deleted = 0 AND COALESCE(rule_target_dir, '') != ''
            """).fetchall()

            sess_rows = conn.execute("""
                SELECT COALESCE(profile_name, '') AS pname, COUNT(*) AS scnt
                FROM backup_sessions
                WHERE status IN ('COMPLETED', 'CANCELLED', 'RUNNING')
                GROUP BY COALESCE(profile_name, '')
            """).fetchall()

        for vr in ver_rows:
            pname = vr["pname"] or ""
            key = pname.lower()
            if key not in profiles_map:
                profiles_map[key] = {
                    "profile_name": pname,
                    "profile_display": "-- Manuel Yedeklemeler --" if not pname else pname,
                    "target_roots": [],
                    "version_count": 0,
                    "version_bytes": 0,
                    "session_count": 0,
                    "oldest_version_at": "",
                    "newest_version_at": "",
                    "deleted_reason_count": 0,
                    "profile_options": {},
                    "policy_summary": "Manuel / Özel Politika Yok" if not pname else "Kayıtsız Profil",
                    "has_policy_limits": False,
                }
            profiles_map[key]["version_count"] += int(vr["vcnt"] or 0)
            profiles_map[key]["version_bytes"] += int(vr["vbytes"] or 0)
            profiles_map[key]["deleted_reason_count"] += int(vr["del_cnt"] or 0)
            old_v = vr["oldest_at"] or ""
            new_v = vr["newest_at"] or ""
            if old_v and (not profiles_map[key]["oldest_version_at"] or old_v < profiles_map[key]["oldest_version_at"]):
                profiles_map[key]["oldest_version_at"] = old_v
            if new_v and new_v > profiles_map[key]["newest_version_at"]:
                profiles_map[key]["newest_version_at"] = new_v

        for rr in root_rows:
            key = (rr["pname"] or "").lower()
            rt = os.path.normpath((rr["rule_target_dir"] or "").strip())
            if key in profiles_map and rt and rt not in profiles_map[key]["target_roots"]:
                profiles_map[key]["target_roots"].append(rt)

        for sr in sess_rows:
            key = (sr["pname"] or "").lower()
            if key in profiles_map:
                profiles_map[key]["session_count"] += int(sr["scnt"] or 0)

        results = []
        for info in profiles_map.values():
            roots = info["target_roots"]
            info["is_online"] = any(cls.check_target_drive_online(rt) for rt in roots) if roots else False
            results.append(info)

        results.sort(key=lambda x: (x["profile_name"] == "", -x["version_bytes"], x["profile_display"].lower()))
        return results
