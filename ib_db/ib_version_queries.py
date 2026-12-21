import os
from datetime import datetime
from ib_db.ib_version_storage_queries import VersionStorageQueriesMixin


class VersionQueriesMixin(VersionStorageQueriesMixin):
    """Profillerin, yedekleme oturumlarının ve dosya versiyonlarının SQLite veritabanından çevrimdışı sorgulanmasını sağlayan Mixin."""

    @staticmethod
    def _format_archive_reason_label(archive_reason, default_label="⏪ Korunan Eski Sürüm (_ib_versions)"):
        """Arşivleme nedenine göre kullanıcı dostu durum etiketi döndürür."""
        reason = (archive_reason or "").strip().upper()
        if reason == "PRE_RESTORE":
            return "🛡️ Geri Dönüş Öncesi Yedek"
        if reason == "DELETED":
            return "🗑️ Kaynakta Silinen Dosya (_ib_versions)"
        if reason == "SNAPSHOT_CLEANUP":
            return "📸 Tam Ayna Koruması (Sonradan Eklenen)"
        return default_label

    @classmethod
    def get_profiles_version_overview(cls, db):
        """Tüm profillerin (ve manuel yedeklerin) veritabanındaki oturum ve versiyon özetlerini çevrimdışı döndürür."""
        profiles_map = {}
        for p in db.get_all_profiles():
            p_name = p["name"]
            roots = [r.get("target_dir", "") for r in p.get("rules", []) if r.get("target_dir")]
            profiles_map[p_name] = {
                "profile_name": p_name,
                "target_roots": roots,
                "session_count": 0,
                "version_count": 0,
                "version_bytes": 0,
                "last_backup_at": "",
            }

        with db.get_connection() as conn:
            sess_rows = conn.execute("""
                SELECT COALESCE(profile_name, '') AS pname,
                       COUNT(*) AS scnt,
                       MAX(started_at) AS last_at
                FROM backup_sessions
                WHERE status IN ('COMPLETED', 'CANCELLED', 'RUNNING')
                GROUP BY COALESCE(profile_name, '')
            """).fetchall()
            for r in sess_rows:
                pname = r["pname"] or ""
                if pname not in profiles_map:
                    profiles_map[pname] = {
                        "profile_name": pname,
                        "target_roots": [],
                        "session_count": 0,
                        "version_count": 0,
                        "version_bytes": 0,
                        "last_backup_at": "",
                    }
                profiles_map[pname]["session_count"] = int(r["scnt"] or 0)
                profiles_map[pname]["last_backup_at"] = r["last_at"] or ""

            ver_rows = conn.execute("""
                SELECT COALESCE(profile_name, '') AS pname,
                       COUNT(*) AS vcnt,
                       COALESCE(SUM(file_size_bytes), 0) AS vbytes,
                       MAX(rule_target_dir) AS sample_root
                FROM file_versions
                WHERE is_deleted = 0
                GROUP BY COALESCE(profile_name, '')
            """).fetchall()
            for r in ver_rows:
                pname = r["pname"] or ""
                if pname not in profiles_map:
                    profiles_map[pname] = {
                        "profile_name": pname,
                        "target_roots": [],
                        "session_count": 0,
                        "version_count": 0,
                        "version_bytes": 0,
                        "last_backup_at": "",
                    }
                profiles_map[pname]["version_count"] = int(r["vcnt"] or 0)
                profiles_map[pname]["version_bytes"] = int(r["vbytes"] or 0)
                if r["sample_root"] and r["sample_root"] not in profiles_map[pname]["target_roots"]:
                    profiles_map[pname]["target_roots"].append(r["sample_root"])

        results = []
        for pname, info in profiles_map.items():
            roots = info["target_roots"]
            online = any(cls.check_target_drive_online(rt) for rt in roots) if roots else False
            info["is_online"] = online
            results.append(info)
        results.sort(key=lambda x: (x["profile_name"] == "", x["profile_name"].lower()))
        return results

    @classmethod
    def get_profile_backup_sessions(cls, db, profile_name):
        """Seçili profilin yedekleme oturumlarını (tarih-saat listesini) veritabanından çevrimdışı döndürür."""
        pname = (profile_name or "").strip()
        with db.get_connection() as conn:
            rows = conn.execute("""
                SELECT s.id,
                       s.started_at,
                       s.completed_at,
                       s.status,
                       s.copied_files_count,
                       s.new_files_count,
                       s.updated_files_count,
                       s.total_copied_bytes,
                       COALESCE(s.notes_md, '') AS notes_md,
                       COALESCE(s.target_usb_info_json, '[]') AS target_usb_info_json,
                       COALESCE(
                           (SELECT fl.rule_target_dir FROM backup_file_logs fl
                            WHERE fl.session_id = s.id AND COALESCE(fl.rule_target_dir, '') <> '' LIMIT 1),
                           (SELECT fv2.target_folder FROM file_versions fv2
                            WHERE fv2.session_id = s.id AND COALESCE(fv2.target_folder, '') <> '' LIMIT 1),
                           ''
                       ) AS fallback_target_dir,
                       COALESCE(fv.archived_versions_count, 0) AS archived_versions_count,
                       COALESCE(fv.archived_versions_bytes, 0) AS archived_versions_bytes
                FROM backup_sessions s
                LEFT JOIN (
                    SELECT session_id,
                           COUNT(*) AS archived_versions_count,
                           COALESCE(SUM(file_size_bytes), 0) AS archived_versions_bytes
                    FROM file_versions
                    WHERE is_deleted = 0
                    GROUP BY session_id
                ) fv ON fv.session_id = s.id
                WHERE lower(COALESCE(s.profile_name, '')) = lower(?)
                  AND (s.copied_files_count > 0 OR COALESCE(fv.archived_versions_count, 0) > 0)
                ORDER BY s.started_at DESC, s.id DESC
            """, (pname,)).fetchall()
            return [dict(r) for r in rows]

    @classmethod
    def get_catalog_files_for_profile(cls, db, profile_name, search_text="", only_with_versions=False):
        """Hedef klasörü taramadan, profilde yedeklenmiş tüm dosyaları ve sürüm sayılarını veritabanından listeler."""
        pname = (profile_name or "").strip()
        files_dict = {}

        with db.get_connection() as conn:
            log_rows = conn.execute("""
                SELECT l.file_name,
                       l.relative_path,
                       l.target_folder,
                       l.rule_target_dir,
                       l.file_size_bytes,
                       l.source_modified_at,
                       l.copied_at,
                       l.action_type
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                WHERE lower(COALESCE(s.profile_name, '')) = lower(?)
                  AND l.status = 'SUCCESS'
                ORDER BY l.copied_at ASC, l.id ASC
            """, (pname,)).fetchall()

            for r in log_rows:
                rel = (r["relative_path"] or r["file_name"] or "").replace("/", "\\").lstrip("\\")
                t_folder = os.path.normpath(r["target_folder"] or "")
                key = (rel.lower(), t_folder.lower())
                entry = files_dict.get(key)
                if not entry:
                    entry = {
                        "file_name": r["file_name"],
                        "relative_path": rel,
                        "target_folder": t_folder,
                        "rule_target_dir": os.path.normpath(r["rule_target_dir"] or t_folder),
                        "backup_events_count": 0,
                        "archived_versions_count": 0,
                        "latest_size_bytes": 0,
                        "latest_modified_at": "",
                        "first_backed_up_at": r["copied_at"] or "",
                        "last_backed_up_at": r["copied_at"] or "",
                    }
                    files_dict[key] = entry
                entry["backup_events_count"] += 1
                entry["latest_size_bytes"] = int(r["file_size_bytes"] or 0)
                entry["latest_modified_at"] = r["source_modified_at"] or ""
                entry["last_backed_up_at"] = r["copied_at"] or ""

            ver_rows = conn.execute("""
                SELECT file_name,
                       relative_path,
                       target_folder,
                       rule_target_dir,
                       file_size_bytes,
                       file_modified_at,
                       backup_session_at
                FROM file_versions
                WHERE lower(COALESCE(profile_name, '')) = lower(?)
                  AND is_deleted = 0
                ORDER BY backup_session_at ASC, id ASC
            """, (pname,)).fetchall()

            for v in ver_rows:
                rel = (v["relative_path"] or v["file_name"] or "").replace("/", "\\").lstrip("\\")
                t_folder = os.path.normpath(v["target_folder"] or "")
                key = (rel.lower(), t_folder.lower())
                entry = files_dict.get(key)
                if not entry:
                    entry = {
                        "file_name": v["file_name"],
                        "relative_path": rel,
                        "target_folder": t_folder,
                        "rule_target_dir": os.path.normpath(v["rule_target_dir"] or t_folder),
                        "backup_events_count": 1,
                        "archived_versions_count": 0,
                        "latest_size_bytes": int(v["file_size_bytes"] or 0),
                        "latest_modified_at": v["file_modified_at"] or "",
                        "first_backed_up_at": v["backup_session_at"] or "",
                        "last_backed_up_at": v["backup_session_at"] or "",
                    }
                    files_dict[key] = entry
                entry["archived_versions_count"] += 1
                if (v["backup_session_at"] or "") > entry["last_backed_up_at"]:
                    entry["last_backed_up_at"] = v["backup_session_at"]

        results = list(files_dict.values())
        if only_with_versions:
            results = [x for x in results if x["archived_versions_count"] > 0]

        q = (search_text or "").strip().lower()
        if q:
            results = [
                x for x in results
                if q in x["file_name"].lower() or q in x["relative_path"].lower() or q in x["target_folder"].lower()
            ]

        results.sort(key=lambda x: (x["archived_versions_count"] > 0, x["last_backed_up_at"], x["relative_path"].lower()), reverse=True)
        return results

    @classmethod
    def get_file_version_timeline(cls, db, profile_name, relative_path, target_folder=""):
        """Tek bir dosyanın bugüne kadar yedeklendiği tüm tarih-saatleri ve _ib_versions sürümlerini veritabanından döndürür."""
        pname = (profile_name or "").strip()
        rel_norm = (relative_path or "").replace("/", "\\").lstrip("\\")
        tf_norm = os.path.normpath(target_folder) if target_folder else ""

        timeline = []
        with db.get_connection() as conn:
            ver_rows = conn.execute("""
                SELECT id, session_id, profile_name, rule_target_dir, target_folder,
                       relative_path, file_name, version_file_path, file_size_bytes,
                       file_modified_at, backup_session_at, archive_reason
                FROM file_versions
                WHERE lower(COALESCE(profile_name, '')) = lower(?)
                  AND lower(replace(relative_path, '/', '\\')) = lower(?)
                  AND is_deleted = 0
                ORDER BY backup_session_at DESC, id DESC
            """, (pname, rel_norm)).fetchall()

            for vr in ver_rows:
                if tf_norm and os.path.normpath(vr["target_folder"] or "").lower() != tf_norm.lower():
                    continue
                t_dir = os.path.normpath(vr["target_folder"] or "")
                t_file = os.path.join(t_dir, vr["file_name"])
                timeline.append({
                    "version_id": vr["id"],
                    "session_id": vr["session_id"],
                    "entry_type": "ARCHIVED_VERSION",
                    "archive_reason": vr["archive_reason"] or "UPDATED",
                    "status_label": cls._format_archive_reason_label(vr["archive_reason"]),
                    "backup_at": vr["backup_session_at"] or "",
                    "file_modified_at": vr["file_modified_at"] or "-",
                    "size_bytes": int(vr["file_size_bytes"] or 0),
                    "source_copy_path": os.path.normpath(vr["version_file_path"] or ""),
                    "target_file_path": t_file,
                    "target_folder": t_dir,
                    "rule_target_dir": os.path.normpath(vr["rule_target_dir"] or t_dir),
                    "relative_path": rel_norm,
                    "file_name": vr["file_name"],
                    "profile_name": pname,
                    "can_restore": True,
                })

            log_rows = conn.execute("""
                SELECT l.id, l.session_id, l.file_name, l.relative_path,
                       l.target_folder, l.rule_target_dir, l.file_size_bytes,
                       l.source_modified_at, l.copied_at, l.action_type
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                WHERE lower(COALESCE(s.profile_name, '')) = lower(?)
                  AND (lower(replace(l.relative_path, '/', '\\')) = lower(?) OR lower(l.file_name) = lower(?))
                  AND l.status = 'SUCCESS'
                ORDER BY l.copied_at DESC, l.id DESC
            """, (pname, rel_norm, rel_norm)).fetchall()

            first_live_added = False
            for lr in log_rows:
                lr_rel = (lr["relative_path"] or lr["file_name"] or "").replace("/", "\\").lstrip("\\")
                if lr_rel.lower() != rel_norm.lower():
                    continue
                t_dir = os.path.normpath(lr["target_folder"] or "")
                if tf_norm and t_dir.lower() != tf_norm.lower():
                    continue
                t_file = os.path.join(t_dir, lr["file_name"])
                act_type = (lr["action_type"] or "").upper()
                if not first_live_added:
                    first_live_added = True
                    if act_type == "DELETED":
                        timeline.append({
                            "version_id": None,
                            "session_id": lr["session_id"],
                            "entry_type": "BACKUP_LOG_EVENT",
                            "status_label": "🗑️ Kaynakta Silindiği Tespit Edildi (Arşive Taşındı)",
                            "backup_at": lr["copied_at"] or "",
                            "file_modified_at": lr["source_modified_at"] or "-",
                            "size_bytes": int(lr["file_size_bytes"] or 0),
                            "source_copy_path": "",
                            "target_file_path": t_file,
                            "target_folder": t_dir,
                            "rule_target_dir": os.path.normpath(lr["rule_target_dir"] or t_dir),
                            "relative_path": rel_norm,
                            "file_name": lr["file_name"],
                            "profile_name": pname,
                            "can_restore": False,
                        })
                    else:
                        timeline.insert(0, {
                            "version_id": None,
                            "session_id": lr["session_id"],
                            "entry_type": "CURRENT_LIVE",
                            "status_label": "🟢 Ana Hedefteki Güncel Kopya",
                            "backup_at": lr["copied_at"] or "",
                            "file_modified_at": lr["source_modified_at"] or "-",
                            "size_bytes": int(lr["file_size_bytes"] or 0),
                            "source_copy_path": t_file,
                            "target_file_path": t_file,
                            "target_folder": t_dir,
                            "rule_target_dir": os.path.normpath(lr["rule_target_dir"] or t_dir),
                            "relative_path": rel_norm,
                            "file_name": lr["file_name"],
                            "profile_name": pname,
                            "can_restore": True,
                        })
                else:
                    act_lbl = "İlk Yedek" if act_type == "NEW" else ("Silinen Arşivlendi" if act_type == "DELETED" else "Güncelleme")
                    timeline.append({
                        "version_id": None,
                        "session_id": lr["session_id"],
                        "entry_type": "BACKUP_LOG_EVENT",
                        "status_label": f"📅 Yedekleme Kaydı ({act_lbl})",
                        "backup_at": lr["copied_at"] or "",
                        "file_modified_at": lr["source_modified_at"] or "-",
                        "size_bytes": int(lr["file_size_bytes"] or 0),
                        "source_copy_path": "",
                        "target_file_path": t_file,
                        "target_folder": t_dir,
                        "rule_target_dir": os.path.normpath(lr["rule_target_dir"] or t_dir),
                        "relative_path": rel_norm,
                        "file_name": lr["file_name"],
                        "profile_name": pname,
                        "can_restore": False,
                    })

        return timeline

    @classmethod
    def get_session_restore_items(
        cls,
        db,
        profile_name,
        session_id,
        mode="point_in_time",
        include_later_new_files=False,
        include_all_target_folders=False,
    ):
        """Seçili yedekleme oturumu (tarih-saat) için geri döndürülebilecek dosyaların listesini veritabanından hesaplar."""
        pname = (profile_name or "").strip()
        items = []

        with db.get_connection() as conn:
            sess_row = conn.execute(
                "SELECT id, started_at, completed_at, COALESCE(target_usb_info_json, '[]') AS target_usb_info_json "
                "FROM backup_sessions WHERE id = ?",
                (int(session_id),),
            ).fetchone()
            if not sess_row:
                return []

            sess_cutoff = sess_row["completed_at"] or sess_row["started_at"] or ""

            if mode == "session_archived":
                rows = conn.execute("""
                    SELECT id, session_id, rule_target_dir, target_folder,
                           relative_path, file_name, version_file_path,
                           file_size_bytes, file_modified_at, backup_session_at, archive_reason
                    FROM file_versions
                    WHERE session_id = ? AND is_deleted = 0
                    ORDER BY relative_path ASC
                """, (int(session_id),)).fetchall()
                for r in rows:
                    t_dir = os.path.normpath(r["target_folder"] or "")
                    items.append({
                        "version_id": r["id"],
                        "session_id": r["session_id"],
                        "file_name": r["file_name"],
                        "relative_path": r["relative_path"],
                        "size_bytes": int(r["file_size_bytes"] or 0),
                        "file_modified_at": r["file_modified_at"] or "-",
                        "backup_at": r["backup_session_at"] or "",
                        "archive_reason": r["archive_reason"] or "UPDATED",
                        "status_label": cls._format_archive_reason_label(
                            r["archive_reason"], "⏪ Bu Oturumda Değişen Önceki Sürüm"
                        ),
                        "source_copy_path": os.path.normpath(r["version_file_path"] or ""),
                        "target_file_path": os.path.join(t_dir, r["file_name"]),
                        "target_folder": t_dir,
                        "rule_target_dir": os.path.normpath(r["rule_target_dir"] or t_dir),
                        "profile_name": pname,
                        "can_restore": True,
                    })
                return items

            if mode == "session_processed":
                ver_by_key = {}
                for vr in conn.execute("""
                    SELECT id, target_folder, relative_path, file_name, version_file_path, archive_reason
                    FROM file_versions
                    WHERE session_id = ? AND is_deleted = 0
                """, (int(session_id),)).fetchall():
                    rk = (vr["relative_path"] or vr["file_name"] or "").replace("/", "\\").lstrip("\\").lower()
                    tk_dir = os.path.normpath(vr["target_folder"] or "").lower()
                    ver_by_key[(rk, tk_dir)] = vr

                later_by_key = {}
                for lv in conn.execute("""
                    SELECT id, target_folder, relative_path, file_name, version_file_path
                    FROM file_versions
                    WHERE lower(COALESCE(profile_name, '')) = lower(?)
                      AND is_deleted = 0
                      AND (session_id > ? OR (session_id = 0 AND backup_session_at > ?))
                    ORDER BY backup_session_at ASC, id ASC
                """, (pname, int(session_id), sess_cutoff)).fetchall():
                    rk = (lv["relative_path"] or lv["file_name"] or "").replace("/", "\\").lstrip("\\").lower()
                    tk_dir = os.path.normpath(lv["target_folder"] or "").lower()
                    if (rk, tk_dir) not in later_by_key:
                        later_by_key[(rk, tk_dir)] = lv

                log_rows = conn.execute("""
                    SELECT session_id, file_name, relative_path, target_folder, rule_target_dir,
                           file_size_bytes, source_modified_at, copied_at, action_type
                    FROM backup_file_logs
                    WHERE session_id = ? AND status = 'SUCCESS'
                """, (int(session_id),)).fetchall()
                for lr in log_rows:
                    t_dir = os.path.normpath(lr["target_folder"] or "")
                    t_file = os.path.join(t_dir, lr["file_name"])
                    rel_k = (lr["relative_path"] or lr["file_name"] or "").replace("/", "\\").lstrip("\\").lower()
                    key = (rel_k, t_dir.lower())
                    act = (lr["action_type"] or "NEW").upper()
                    vr = ver_by_key.get(key)
                    if act == "NEW":
                        later_v = later_by_key.get(key)
                        src_copy = os.path.normpath(later_v["version_file_path"] or "") if later_v else t_file
                        status_lbl = "🆕 Yeni Eklendi"
                        ver_id = later_v["id"] if later_v else None
                    elif act == "DELETED":
                        src_copy = os.path.normpath(vr["version_file_path"] or "") if vr else ""
                        status_lbl = "🗑️ Silindi (Arşive Taşındı)"
                        ver_id = vr["id"] if vr else None
                    else:
                        later_v = later_by_key.get(key)
                        src_copy = os.path.normpath(vr["version_file_path"] or "") if vr else t_file
                        session_new_path = (
                            os.path.normpath(later_v["version_file_path"] or "")
                            if later_v else t_file
                        )
                        status_lbl = (
                            "⏪ Güncellendi (Önceki Sürüm Korundu)"
                            if vr else "🔄 Güncellendi"
                        )
                        ver_id = vr["id"] if vr else None
                    items.append({
                        "version_id": ver_id,
                        "session_id": lr["session_id"],
                        "file_name": lr["file_name"],
                        "relative_path": lr["relative_path"] or lr["file_name"],
                        "size_bytes": int(lr["file_size_bytes"] or 0),
                        "file_modified_at": lr["source_modified_at"] or "-",
                        "backup_at": lr["copied_at"] or sess_cutoff,
                        "archive_reason": act,
                        "status_label": status_lbl,
                        "source_copy_path": src_copy,
                        "session_new_path": session_new_path if act not in ("NEW", "DELETED") else "",
                        "target_file_path": t_file,
                        "target_folder": t_dir,
                        "rule_target_dir": os.path.normpath(lr["rule_target_dir"] or t_dir),
                        "profile_name": pname,
                        "can_restore": bool(src_copy),
                    })
                items.sort(
                    key=lambda x: (
                        (x.get("status_label") or "").lower(),
                        (x.get("file_name") or "").lower(),
                        (x.get("relative_path") or "").lower(),
                    )
                )
                return items

            session_drives, session_usb_keys, sess_usb_map, drive_remap = cls._resolve_session_scope_context(
                conn, pname, int(session_id), sess_row["target_usb_info_json"]
            )
            later_versions = conn.execute("""
                SELECT id, session_id, rule_target_dir, target_folder,
                       relative_path, file_name, version_file_path,
                       file_size_bytes, file_modified_at, backup_session_at, archive_reason
                FROM file_versions
                WHERE lower(COALESCE(profile_name, '')) = lower(?)
                  AND is_deleted = 0
                  AND (session_id > ? OR (session_id = 0 AND backup_session_at > ?))
                ORDER BY backup_session_at ASC, id ASC
            """, (pname, int(session_id), sess_cutoff)).fetchall()

            earliest_after_map = {}
            for lv in later_versions:
                if not cls._session_or_drive_matches(
                    lv["session_id"], lv["rule_target_dir"] or lv["target_folder"] or lv["version_file_path"],
                    session_drives, session_usb_keys, sess_usb_map,
                ):
                    continue
                rel_k = (lv["relative_path"] or lv["file_name"] or "").replace("/", "\\").lstrip("\\").lower()
                tf_k = os.path.normpath(lv["target_folder"] or "").lower()
                key = (rel_k, tf_k)
                if key not in earliest_after_map:
                    earliest_after_map[key] = lv

            state_at_target_map = {}
            deleted_at_or_before_keys = set()
            later_new_map = {}
            all_logs = conn.execute("""
                SELECT l.session_id, l.file_name, l.relative_path, l.target_folder,
                       l.rule_target_dir, l.file_size_bytes, l.source_modified_at,
                       l.copied_at, l.action_type
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                WHERE lower(COALESCE(s.profile_name, '')) = lower(?)
                  AND l.status = 'SUCCESS'
                ORDER BY l.copied_at ASC, l.id ASC
            """, (pname,)).fetchall()

            scoped_logs = []
            for lr in all_logs:
                if not cls._session_or_drive_matches(
                    lr["session_id"], lr["rule_target_dir"] or lr["target_folder"],
                    session_drives, session_usb_keys, sess_usb_map,
                ):
                    continue
                scoped_logs.append(lr)
                rel_k = (lr["relative_path"] or lr["file_name"] or "").replace("/", "\\").lstrip("\\").lower()
                tf_k = os.path.normpath(lr["target_folder"] or "").lower()
                key = (rel_k, tf_k)
                act = (lr["action_type"] or "").upper()
                if int(lr["session_id"] or 0) <= int(session_id):
                    if act == "DELETED":
                        state_at_target_map.pop(key, None)
                        deleted_at_or_before_keys.add(key)
                    else:
                        state_at_target_map[key] = lr
                        deleted_at_or_before_keys.discard(key)
                else:
                    if key not in state_at_target_map:
                        if act == "DELETED":
                            later_new_map.pop(key, None)
                        elif act == "NEW":
                            later_new_map[key] = lr

            for new_k in later_new_map:
                earliest_after_map.pop(new_k, None)

            for (_, _), lv in earliest_after_map.items():
                t_dir = cls._remap_path_drive(os.path.normpath(lv["target_folder"] or ""), drive_remap)
                reason = (lv["archive_reason"] or "UPDATED").upper()
                default_pit_lbl = (
                    "🗑️ O Tarihten Sonra Silindi (Arşivden Geri Getir)"
                    if reason == "DELETED"
                    else "🔄 O Tarihten Sonra Değişti (O Tarihteki Haline Dön)"
                )
                items.append({
                    "version_id": lv["id"],
                    "session_id": lv["session_id"],
                    "entry_type": "CHANGED_AFTER_SESSION",
                    "file_name": lv["file_name"],
                    "relative_path": lv["relative_path"],
                    "size_bytes": int(lv["file_size_bytes"] or 0),
                    "file_modified_at": lv["file_modified_at"] or "-",
                    "backup_at": sess_cutoff,
                    "archive_reason": reason,
                    "status_label": default_pit_lbl if reason in ("UPDATED", "DELETED") else cls._format_archive_reason_label(reason),
                    "source_copy_path": cls._remap_path_drive(os.path.normpath(lv["version_file_path"] or ""), drive_remap),
                    "target_file_path": os.path.join(t_dir, lv["file_name"]),
                    "target_folder": t_dir,
                    "rule_target_dir": cls._remap_path_drive(os.path.normpath(lv["rule_target_dir"] or t_dir), drive_remap),
                    "profile_name": pname,
                    "can_restore": True,
                })

            if include_later_new_files:
                for key, lr in state_at_target_map.items():
                    if key in earliest_after_map:
                        continue
                    t_dir = cls._remap_path_drive(os.path.normpath(lr["target_folder"] or ""), drive_remap)
                    r_dir = cls._remap_path_drive(os.path.normpath(lr["rule_target_dir"] or t_dir), drive_remap)
                    t_file = os.path.join(t_dir, lr["file_name"])
                    if cls.check_target_drive_online(r_dir or t_dir) and not os.path.isfile(t_file):
                        continue
                    sz = int(lr["file_size_bytes"] or 0)
                    mtime_str = lr["source_modified_at"] or "-"
                    if os.path.isfile(t_file):
                        try:
                            st = os.stat(t_file)
                            sz = int(st.st_size)
                            mtime_str = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                        except OSError:
                            pass
                    rel_clean = (lr["relative_path"] or lr["file_name"] or "").replace("/", "\\").lstrip("\\")
                    items.append({
                        "version_id": None,
                        "session_id": lr["session_id"],
                        "entry_type": "UNCHANGED_LIVE",
                        "file_name": lr["file_name"],
                        "relative_path": rel_clean,
                        "size_bytes": sz,
                        "file_modified_at": mtime_str,
                        "backup_at": lr["copied_at"] or sess_cutoff,
                        "archive_reason": "LIVE_CURRENT",
                        "status_label": "🟢 O Tarihte Mevcut (Değişmedi — Ana Yedekten)",
                        "source_copy_path": t_file,
                        "target_file_path": t_file,
                        "target_folder": t_dir,
                        "rule_target_dir": r_dir,
                        "profile_name": pname,
                        "can_restore": True,
                    })

                for (_, _), ln in later_new_map.items():
                    t_dir = cls._remap_path_drive(os.path.normpath(ln["target_folder"] or ""), drive_remap)
                    t_file = os.path.join(t_dir, ln["file_name"])
                    if cls.check_target_drive_online(ln["rule_target_dir"] or t_dir) and not os.path.isfile(t_file):
                        continue
                    sz = int(ln["file_size_bytes"] or 0)
                    if os.path.isfile(t_file):
                        try:
                            sz = int(os.path.getsize(t_file))
                        except OSError:
                            pass
                    items.append({
                        "version_id": None,
                        "session_id": ln["session_id"],
                        "entry_type": "LATER_NEW_FILE",
                        "restore_op": "ARCHIVE_NEW",
                        "file_name": ln["file_name"],
                        "relative_path": ln["relative_path"] or ln["file_name"],
                        "size_bytes": sz,
                        "file_modified_at": ln["source_modified_at"] or "-",
                        "backup_at": ln["copied_at"] or "",
                        "archive_reason": "SNAPSHOT_CLEANUP",
                        "status_label": "📸 O Tarihte Yoktu (_ib_versions Arşivine Taşınacak)",
                        "source_copy_path": t_file,
                        "target_file_path": t_file,
                        "target_folder": t_dir,
                        "rule_target_dir": cls._remap_path_drive(os.path.normpath(ln["rule_target_dir"] or t_dir), drive_remap),
                        "profile_name": pname,
                        "can_restore": True,
                    })

                tracked_scope = (
                    None
                    if include_all_target_folders
                    else cls._build_tracked_top_folders_scope(conn, pname, scoped_logs, session_id=int(session_id))
                )
                if tracked_scope is not None:
                    items = [
                        it for it in items
                        if cls._item_matches_tracked_scope(
                            it.get("relative_path") or it.get("file_name"),
                            it.get("rule_target_dir"),
                            it.get("target_folder"),
                            tracked_scope,
                        )
                    ]
                items.extend(
                    cls._collect_live_target_snapshot_items(
                        db=db,
                        profile_name=pname,
                        sess_cutoff=sess_cutoff,
                        earliest_after_map=earliest_after_map,
                        state_at_target_map=state_at_target_map,
                        later_new_map=later_new_map,
                        deleted_at_or_before_keys=deleted_at_or_before_keys,
                        tracked_scope=tracked_scope,
                        allowed_drives=session_drives,
                        drive_remap=drive_remap,
                    )
                )

            items.sort(key=lambda x: (x.get("restore_op") == "ARCHIVE_NEW", (x.get("relative_path") or x.get("file_name") or "").lower()))

        return items
