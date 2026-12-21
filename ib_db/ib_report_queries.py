import os
from datetime import datetime
from ib_core.ib_mtp_service import MTPService


class ReportQueryService:
    """Veritabanındaki yedekleme oturumları, dosya logları ve profillerden tablo ve grafik rapor verilerini üreten servis sınıfı."""

    VALID_DEVICE_TYPES = frozenset({"ALL", "MTP", "USB", "DISK", "HYBRID"})
    VALID_GROUP_BY = frozenset({"DAY", "MONTH"})

    def __init__(self, db):
        """Rapor sorgu servisini veritabanı referansıyla başlatır."""
        self.db = db

    @classmethod
    def _normalize_device_filter(cls, device_type_filter):
        """Cihaz türü filtresini beyaz liste (whitelist) üzerinden güvenli değere normalize eder."""
        val = str(device_type_filter or "ALL").strip().upper()
        return val if val in cls.VALID_DEVICE_TYPES else "ALL"

    @staticmethod
    def _parse_iso_dt(dt_str):
        """ISO 8601 tarih metnini güvenli şekilde datetime nesnesine dönüştürür."""
        if not dt_str:
            return None
        try:
            return datetime.fromisoformat(str(dt_str).strip())
        except Exception:
            return None

    @classmethod
    def calc_net_duration_sec(cls, started_at, completed_at, paused_sec=0.0):
        """Başlangıç, bitiş ve duraklatma süresinden net çalışma süresini (saniye) hesaplar."""
        dt_start = cls._parse_iso_dt(started_at)
        dt_end = cls._parse_iso_dt(completed_at)
        if not dt_start or not dt_end:
            return 0.0
        raw_sec = max((dt_end - dt_start).total_seconds(), 0.0)
        net_sec = max(raw_sec - float(paused_sec or 0.0), 0.1) if raw_sec > 0 else 0.0
        return net_sec

    @staticmethod
    def extract_drive_or_root(folder_path, source_type="MTP"):
        """Bir klasör yolundan sürücü harfini (Örn: D:) veya MTP kök adını döndürür."""
        if not folder_path:
            return "Bilinmeyen"
        norm = str(folder_path).strip().replace("/", "\\")
        drive, _ = os.path.splitdrive(norm)
        if drive:
            return drive.upper()
        parts = [p for p in norm.split("\\") if p]
        if parts:
            return f"📱 {parts[0]}" if source_type == "MTP" else parts[0]
        return norm

    def get_kpi_overview(self, device_type_filter="ALL"):
        """Üst özet kartları için genel KPI istatistiklerini hesaplar ve döndürür."""
        where_clause = ""
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause = "WHERE s.device_type = ?"
            params.append(device_type_filter)

        with self.db.get_connection() as conn:
            row = conn.execute(f"""
                SELECT
                    COUNT(*) AS total_sessions,
                    COALESCE(SUM(s.copied_files_count), 0) AS total_copied_files,
                    COALESCE(SUM(s.total_copied_bytes), 0) AS total_copied_bytes,
                    COALESCE(SUM(s.skipped_files_count), 0) AS total_skipped_files,
                    COALESCE(SUM(s.skipped_files_bytes), 0) AS total_skipped_bytes,
                    COALESCE(SUM(s.new_files_bytes), 0) AS total_new_bytes,
                    COALESCE(SUM(s.updated_files_bytes), 0) AS total_updated_bytes
                FROM backup_sessions s
                {where_clause}
            """, params).fetchone()

            sess_rows = conn.execute(f"""
                SELECT started_at, completed_at, paused_duration_sec, total_copied_bytes
                FROM backup_sessions s
                {where_clause}
            """, params).fetchall()

            log_where = "WHERE l.status = 'SUCCESS'"
            log_params = []
            if device_type_filter and device_type_filter != "ALL":
                log_where += " AND s.device_type = ?"
                log_params.append(device_type_filter)

            delta_row = conn.execute(f"""
                SELECT
                    COALESCE(SUM(
                        CASE
                            WHEN l.action_type = 'DELETED' THEN 0
                            WHEN l.action_type = 'UPDATED' AND l.previous_size_bytes > 0
                            THEN (l.file_size_bytes - l.previous_size_bytes)
                            ELSE l.file_size_bytes
                        END
                    ), 0) AS net_disk_growth_bytes
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {log_where}
            """, log_params).fetchone()

        total_net_sec = 0.0
        total_speed_bytes = 0
        for sr in sess_rows:
            c_bytes = int(sr["total_copied_bytes"] or 0)
            if c_bytes > 0 and sr["completed_at"]:
                net_s = self.calc_net_duration_sec(sr["started_at"], sr["completed_at"], sr["paused_duration_sec"])
                if net_s > 0:
                    total_net_sec += net_s
                    total_speed_bytes += c_bytes

        avg_speed_mbps = (total_speed_bytes / (1024 * 1024)) / total_net_sec if total_net_sec > 0 else 0.0

        return {
            "total_sessions": int(row["total_sessions"] or 0),
            "total_copied_files": int(row["total_copied_files"] or 0),
            "total_copied_bytes": int(row["total_copied_bytes"] or 0),
            "total_skipped_files": int(row["total_skipped_files"] or 0),
            "total_skipped_bytes": int(row["total_skipped_bytes"] or 0),
            "total_new_bytes": int(row["total_new_bytes"] or 0),
            "total_updated_bytes": int(row["total_updated_bytes"] or 0),
            "net_disk_growth_bytes": int(delta_row["net_disk_growth_bytes"] or 0),
            "avg_speed_mbps": round(avg_speed_mbps, 2)
        }

    def get_volume_over_time(self, group_by="DAY", limit=14, device_type_filter="ALL"):
        """Zamana göre (Günlük veya Aylık) yedeklenen toplam bayt ve dosya sayılarını döndürür."""
        grp = str(group_by or "DAY").strip().upper()
        if grp not in self.VALID_GROUP_BY:
            grp = "DAY"
        date_expr = "substr(started_at, 1, 10)" if grp == "DAY" else "substr(started_at, 1, 7)"
        dev_filter = self._normalize_device_filter(device_type_filter)
        where_clause = ""
        params = []
        if dev_filter != "ALL":
            where_clause = "WHERE device_type = ?"
            params.append(dev_filter)
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT
                    {date_expr} AS period,
                    COALESCE(SUM(total_copied_bytes), 0) AS copied_bytes,
                    COALESCE(SUM(copied_files_count), 0) AS copied_files,
                    COUNT(*) AS session_count
                FROM backup_sessions
                {where_clause}
                GROUP BY period
                ORDER BY period DESC
                LIMIT ?
            """, params).fetchall()

        result = [dict(r) for r in reversed(rows) if r["period"]]
        return result

    def get_session_outcome_breakdown(self, device_type_filter="ALL"):
        """Oturumlardaki Yeni, Güncellenen, Atlanan ve Filtrelenen dosya sayılarını ve boyutlarını döndürür."""
        where_clause = ""
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause = "WHERE device_type = ?"
            params.append(device_type_filter)

        with self.db.get_connection() as conn:
            row = conn.execute(f"""
                SELECT
                    COALESCE(SUM(new_files_count), 0) AS new_count,
                    COALESCE(SUM(updated_files_count), 0) AS updated_count,
                    COALESCE(SUM(skipped_files_count), 0) AS skipped_count,
                    COALESCE(SUM(excluded_files_count), 0) AS excluded_count,
                    COALESCE(SUM(new_files_bytes), 0) AS new_bytes,
                    COALESCE(SUM(updated_files_bytes), 0) AS updated_bytes,
                    COALESCE(SUM(skipped_files_bytes), 0) AS skipped_bytes
                FROM backup_sessions
                {where_clause}
            """, params).fetchone()
            return dict(row) if row else {}

    def get_session_status_counts(self, device_type_filter="ALL"):
        """Oturumların bitiş durumlarına (COMPLETED, CANCELLED, FAILED) göre dağılımını döndürür."""
        where_clause = ""
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause = "WHERE device_type = ?"
            params.append(device_type_filter)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT status, COUNT(*) AS cnt
                FROM backup_sessions
                {where_clause}
                GROUP BY status
            """, params).fetchall()
            return {r["status"]: int(r["cnt"]) for r in rows}

    def get_file_category_and_ext_stats(self, device_type_filter="ALL"):
        """Kopyalanan dosyaların kategori (Resim, Video, Belge vb.) ve uzantı bazlı dağılımını SQL GROUP BY ile döndürür."""
        dev_filter = self._normalize_device_filter(device_type_filter)
        where_clause = "WHERE l.status = 'SUCCESS'"
        params = []
        if dev_filter != "ALL":
            where_clause += " AND s.device_type = ?"
            params.append(dev_filter)

        with self.db.get_connection() as conn:
            cat_rows = conn.execute(f"""
                SELECT
                    COALESCE(NULLIF(trim(l.file_category), ''), 'Dosya') AS category,
                    COUNT(*) AS count,
                    COALESCE(SUM(l.file_size_bytes), 0) AS bytes
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {where_clause}
                GROUP BY category
                ORDER BY bytes DESC
            """, params).fetchall()

            ext_rows = conn.execute(f"""
                SELECT
                    COALESCE(NULLIF(lower(trim(l.file_ext)), ''), '(uzantısız)') AS ext,
                    COUNT(*) AS count,
                    COALESCE(SUM(l.file_size_bytes), 0) AS bytes
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {where_clause}
                GROUP BY ext
                ORDER BY bytes DESC
                LIMIT 12
            """, params).fetchall()

        categories = [{"category": r["category"], "count": int(r["count"]), "bytes": int(r["bytes"])} for r in cat_rows]
        extensions = [{"ext": r["ext"], "count": int(r["count"]), "bytes": int(r["bytes"])} for r in ext_rows]
        return {"categories": categories, "extensions": extensions}

    def get_top_source_folders(self, limit=10, device_type_filter="ALL"):
        """En çok veri yedeklenen ilk N kaynak klasörü döndürür."""
        where_clause = "WHERE l.status = 'SUCCESS'"
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause += " AND s.device_type = ?"
            params.append(device_type_filter)
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT
                    COALESCE(NULLIF(l.source_folder, ''), 'Kök Klasör') AS source_folder,
                    l.source_type,
                    COUNT(*) AS file_count,
                    COALESCE(SUM(l.file_size_bytes), 0) AS total_bytes
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {where_clause}
                GROUP BY l.source_folder
                ORDER BY total_bytes DESC
                LIMIT ?
            """, params).fetchall()
        return [dict(r) for r in rows]

    def get_media_year_timeline(self, device_type_filter="ALL"):
        """Dosyaların kaynaktaki orijinal oluşturulma/değiştirilme yılına göre dağılımını SQL GROUP BY ile döndürür."""
        dev_filter = self._normalize_device_filter(device_type_filter)
        where_clause = "WHERE l.status = 'SUCCESS'"
        params = []
        if dev_filter != "ALL":
            where_clause += " AND s.device_type = ?"
            params.append(dev_filter)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT
                    CASE
                        WHEN length(trim(COALESCE(l.source_modified_at, ''))) >= 4
                             AND substr(trim(l.source_modified_at), 1, 4) GLOB '[0-9][0-9][0-9][0-9]'
                        THEN substr(trim(l.source_modified_at), 1, 4)
                        WHEN length(trim(COALESCE(l.copied_at, ''))) >= 4
                             AND substr(trim(l.copied_at), 1, 4) GLOB '[0-9][0-9][0-9][0-9]'
                        THEN substr(trim(l.copied_at), 1, 4) || '*'
                        ELSE ''
                    END AS year,
                    COUNT(*) AS count,
                    COALESCE(SUM(l.file_size_bytes), 0) AS bytes
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {where_clause}
                GROUP BY year
                HAVING year != ''
                ORDER BY year ASC
            """, params).fetchall()

        return [{"year": r["year"], "count": int(r["count"]), "bytes": int(r["bytes"])} for r in rows]

    def get_device_and_profile_shares(self):
        """Cihaz bazlı ve profil bazlı toplam yedekleme hacimlerini döndürür."""
        with self.db.get_connection() as conn:
            dev_rows = conn.execute("""
                SELECT
                    CASE
                        WHEN device_name IS NULL OR trim(device_name) = '' THEN 'Belirtilmeyen Cihaz'
                        ELSE device_name
                    END AS label,
                    device_type,
                    COUNT(*) AS sessions,
                    COALESCE(SUM(copied_files_count), 0) AS files,
                    COALESCE(SUM(total_copied_bytes), 0) AS bytes
                FROM backup_sessions
                GROUP BY label
                ORDER BY bytes DESC
            """).fetchall()

            prof_rows = conn.execute("""
                SELECT
                    CASE
                        WHEN session_type = 'MANUAL' OR profile_name IS NULL OR trim(profile_name) = ''
                        THEN '⚡ Manuel (Anlık Seçim)'
                        ELSE '🗂️ ' || profile_name
                    END AS label,
                    COUNT(*) AS sessions,
                    COALESCE(SUM(copied_files_count), 0) AS files,
                    COALESCE(SUM(total_copied_bytes), 0) AS bytes
                FROM backup_sessions
                GROUP BY label
                ORDER BY bytes DESC
            """).fetchall()

        return {
            "devices": [dict(r) for r in dev_rows],
            "profiles": [dict(r) for r in prof_rows]
        }

    def get_speed_and_environment_comparison(self):
        """MTP (Telefon), USB (USB Disk) ve DISK (Yerel Disk) ortamlarının hızlarını ve son oturumların hız trendini döndürür."""
        with self.db.get_connection() as conn:
            sess_rows = conn.execute("""
                SELECT
                    id, session_type, profile_name, device_name, device_type,
                    started_at, completed_at, paused_duration_sec,
                    copied_files_count, total_copied_bytes
                FROM backup_sessions
                WHERE total_copied_bytes > 0 AND completed_at IS NOT NULL
                ORDER BY id DESC
                LIMIT 15
            """).fetchall()

            env_rows = conn.execute("""
                SELECT
                    COALESCE(NULLIF(source_type, ''), 'MTP') AS src_type,
                    COUNT(*) AS file_count,
                    COALESCE(SUM(file_size_bytes), 0) AS total_bytes,
                    COALESCE(SUM(copy_duration_ms), 0) AS total_ms,
                    COALESCE(AVG(CASE WHEN copy_duration_ms > 0 THEN copy_duration_ms END), 0) AS avg_file_ms
                FROM backup_file_logs
                WHERE status = 'SUCCESS'
                GROUP BY src_type
            """).fetchall()

        session_trends = []
        env_session_speed = {
            "MTP": {"bytes": 0, "sec": 0.0},
            "USB": {"bytes": 0, "sec": 0.0},
            "DISK": {"bytes": 0, "sec": 0.0}
        }

        for r in reversed(sess_rows):
            net_sec = self.calc_net_duration_sec(r["started_at"], r["completed_at"], r["paused_duration_sec"])
            c_bytes = int(r["total_copied_bytes"] or 0)
            mbps = (c_bytes / (1024 * 1024)) / net_sec if net_sec > 0 else 0.0
            dt_short = str(r["started_at"] or "")[5:16].replace("T", " ")
            dtype = r["device_type"] or "MTP"
            session_trends.append({
                "id": r["id"],
                "label": f"#{r['id']} ({dt_short})",
                "device_type": dtype,
                "speed_mbps": round(mbps, 2),
                "bytes": c_bytes,
                "files": int(r["copied_files_count"] or 0)
            })
            if dtype in env_session_speed and net_sec > 0:
                env_session_speed[dtype]["bytes"] += c_bytes
                env_session_speed[dtype]["sec"] += net_sec

        env_summary = {}
        for er in env_rows:
            stype = er["src_type"]
            t_bytes = int(er["total_bytes"] or 0)
            t_ms = int(er["total_ms"] or 0)
            if t_ms > 0:
                speed_mbps = (t_bytes / (1024 * 1024)) / (t_ms / 1000.0)
            else:
                fb = env_session_speed.get(stype, {"bytes": 0, "sec": 0.0})
                speed_mbps = (fb["bytes"] / (1024 * 1024)) / fb["sec"] if fb["sec"] > 0 else 0.0

            env_summary[stype] = {
                "source_type": stype,
                "file_count": int(er["file_count"] or 0),
                "total_bytes": t_bytes,
                "avg_speed_mbps": round(speed_mbps, 2),
                "avg_file_ms": int(er["avg_file_ms"] or 0)
            }

        return {"session_trends": session_trends, "environments": env_summary}

    def get_sessions_table(self, device_type_filter="ALL"):
        """Master-Detail sekmesi için tüm yedekleme oturumlarını detaylı hesaplamalarıyla döndürür."""
        where_clause = ""
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause = "WHERE device_type = ?"
            params.append(device_type_filter)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT *
                FROM backup_sessions
                {where_clause}
                ORDER BY id DESC
            """, params).fetchall()

        results = []
        for r in rows:
            d = dict(r)
            net_sec = self.calc_net_duration_sec(d.get("started_at"), d.get("completed_at"), d.get("paused_duration_sec"))
            c_bytes = int(d.get("total_copied_bytes") or 0)
            speed_mbps = (c_bytes / (1024 * 1024)) / net_sec if net_sec > 0 and c_bytes > 0 else 0.0
            d["net_duration_sec"] = round(net_sec, 1)
            d["speed_mbps"] = round(speed_mbps, 2)
            results.append(d)
        return results

    def get_session_files_detail(self, session_id):
        """Seçilen oturuma ait kopyalanan dosyaların tam listesini döndürür."""
        with self.db.get_connection() as conn:
            rows = conn.execute("""
                SELECT *
                FROM backup_file_logs
                WHERE session_id = ?
                ORDER BY id ASC
            """, (session_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_source_to_target_flow_matrix(self):
        """Kaynak (MTP/Yerel Sürücü) -> Hedef Sürücü veri akış matrisini SQL GROUP BY ile hesaplayıp döndürür."""
        with self.db.get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    l.source_folder,
                    l.source_type,
                    l.target_folder,
                    COUNT(*) AS file_count,
                    SUM(CASE WHEN COALESCE(l.action_type, 'NEW') = 'NEW' THEN 1 ELSE 0 END) AS new_count,
                    SUM(CASE WHEN l.action_type = 'UPDATED' THEN 1 ELSE 0 END) AS updated_count,
                    SUM(CASE WHEN l.action_type = 'DELETED' THEN 1 ELSE 0 END) AS deleted_count,
                    COALESCE(SUM(l.file_size_bytes), 0) AS total_bytes,
                    COALESCE(SUM(
                        CASE
                            WHEN l.action_type = 'DELETED' THEN 0
                            WHEN l.action_type = 'UPDATED' AND l.previous_size_bytes > 0
                            THEN (l.file_size_bytes - l.previous_size_bytes)
                            ELSE l.file_size_bytes
                        END
                    ), 0) AS net_delta_bytes,
                    COALESCE(SUM(l.copy_duration_ms), 0) AS total_ms,
                    MAX(COALESCE(l.copied_at, '')) AS last_copied_at
                FROM backup_file_logs l
                WHERE l.status = 'SUCCESS'
                GROUP BY l.source_folder, l.source_type, l.target_folder
            """).fetchall()

        flow_map = {}
        for r in rows:
            stype = r["source_type"] or "MTP"
            src_root = self.extract_drive_or_root(r["source_folder"], stype)
            dst_drive = self.extract_drive_or_root(r["target_folder"], "DISK")
            key = (stype, src_root, dst_drive)

            if key not in flow_map:
                flow_map[key] = {
                    "source_type": stype,
                    "source_root": src_root,
                    "target_drive": dst_drive,
                    "file_count": 0,
                    "new_count": 0,
                    "updated_count": 0,
                    "deleted_count": 0,
                    "total_bytes": 0,
                    "net_delta_bytes": 0,
                    "total_ms": 0,
                    "last_copied_at": ""
                }

            entry = flow_map[key]
            entry["file_count"] += int(r["file_count"] or 0)
            entry["new_count"] += int(r["new_count"] or 0)
            entry["updated_count"] += int(r["updated_count"] or 0)
            entry["deleted_count"] += int(r["deleted_count"] or 0)
            entry["total_bytes"] += int(r["total_bytes"] or 0)
            entry["net_delta_bytes"] += int(r["net_delta_bytes"] or 0)
            entry["total_ms"] += int(r["total_ms"] or 0)
            cp_at = str(r["last_copied_at"] or "")
            if cp_at > entry["last_copied_at"]:
                entry["last_copied_at"] = cp_at

        return sorted(flow_map.values(), key=lambda x: x["total_bytes"], reverse=True)

    def get_target_drive_freshness_and_contribution(self):
        """Hedef sürücü/klasör doluluk katkısını ve son yedeklemeden bu yana geçen gün sayısını SQL GROUP BY ile döndürür."""
        with self.db.get_connection() as conn:
            rows = conn.execute("""
                SELECT
                    target_folder,
                    COUNT(*) AS file_count,
                    COALESCE(SUM(file_size_bytes), 0) AS total_bytes,
                    COALESCE(SUM(
                        CASE
                            WHEN action_type = 'DELETED' THEN 0
                            WHEN action_type = 'UPDATED' AND previous_size_bytes > 0
                            THEN (file_size_bytes - previous_size_bytes)
                            ELSE file_size_bytes
                        END
                    ), 0) AS net_delta_bytes,
                    MAX(COALESCE(copied_at, '')) AS last_backup_at
                FROM backup_file_logs
                WHERE status = 'SUCCESS'
                GROUP BY target_folder
            """).fetchall()

        target_map = {}
        now = datetime.now()
        for r in rows:
            tfolder = r["target_folder"] or ""
            tdrive = self.extract_drive_or_root(tfolder, "DISK")
            parts = [p for p in tfolder.replace("/", "\\").split("\\") if p]
            root_dir = "\\".join(parts[:2]) if len(parts) >= 2 else tfolder

            if root_dir not in target_map:
                target_map[root_dir] = {
                    "target_drive": tdrive,
                    "target_root": root_dir,
                    "file_count": 0,
                    "total_bytes": 0,
                    "net_delta_bytes": 0,
                    "last_backup_at": ""
                }

            item = target_map[root_dir]
            item["file_count"] += int(r["file_count"] or 0)
            item["total_bytes"] += int(r["total_bytes"] or 0)
            item["net_delta_bytes"] += int(r["net_delta_bytes"] or 0)
            cp_at = str(r["last_backup_at"] or "")
            if cp_at > item["last_backup_at"]:
                item["last_backup_at"] = cp_at

        results = []
        for item in target_map.values():
            dt_last = self._parse_iso_dt(item["last_backup_at"])
            days_ago = (now - dt_last).days if dt_last else -1
            item["days_ago"] = days_ago
            item["drive_online"] = os.path.exists(item["target_drive"] + "\\") if ":" in item["target_drive"] else False
            results.append(item)

        results.sort(key=lambda x: x["total_bytes"], reverse=True)
        return results

    def get_profile_health_summary(self):
        """Kayıtlı profillerin çalışma geçmişini, toplam yedeklediği veriyi ve güncellik durumunu tek toplu sorguda döndürür."""
        profiles = self.db.get_all_profiles()
        now = datetime.now()
        results = []

        with self.db.get_connection() as conn:
            agg_rows = conn.execute("""
                SELECT
                    lower(COALESCE(profile_name, '')) AS pkey,
                    COUNT(*) AS run_count,
                    COALESCE(SUM(copied_files_count), 0) AS total_files,
                    COALESCE(SUM(total_copied_bytes), 0) AS total_bytes,
                    COALESCE(SUM(skipped_files_bytes), 0) AS saved_bytes,
                    MAX(started_at) AS last_run_at
                FROM backup_sessions
                GROUP BY pkey
            """).fetchall()
        stats_by_prof = {r["pkey"]: r for r in agg_rows}

        for prof in profiles:
            pname = prof["name"]
            stat_row = stats_by_prof.get(pname.lower())
            last_run = (stat_row["last_run_at"] or "") if stat_row else ""
            dt_last = self._parse_iso_dt(last_run)
            days_ago = (now - dt_last).days if dt_last else None

            results.append({
                "profile_name": pname,
                "device_name": prof.get("device_name") or "-",
                "device_type": prof.get("device_type") or "MTP",
                "rule_count": len(prof.get("rules", [])),
                "run_count": int(stat_row["run_count"] or 0) if stat_row else 0,
                "total_files": int(stat_row["total_files"] or 0) if stat_row else 0,
                "total_bytes": int(stat_row["total_bytes"] or 0) if stat_row else 0,
                "saved_bytes": int(stat_row["saved_bytes"] or 0) if stat_row else 0,
                "last_run_at": last_run.replace("T", " ")[:16] if last_run else "Hiç Çalıştırılmadı",
                "days_ago": days_ago
            })

        return results

    def get_top_largest_files(self, limit=100, device_type_filter="ALL"):
        """Bugüne kadar yedeklenen en büyük boyutlu ilk N dosyayı döndürür."""
        where_clause = "WHERE l.status = 'SUCCESS'"
        params = []
        if device_type_filter and device_type_filter != "ALL":
            where_clause += " AND s.device_type = ?"
            params.append(device_type_filter)
        params.append(limit)

        with self.db.get_connection() as conn:
            rows = conn.execute(f"""
                SELECT
                    l.file_name,
                    l.file_ext,
                    l.file_category,
                    l.file_size_bytes,
                    l.source_type,
                    l.source_folder,
                    l.target_folder,
                    l.source_modified_at,
                    l.copied_at,
                    s.profile_name,
                    s.device_name
                FROM backup_file_logs l
                JOIN backup_sessions s ON s.id = l.session_id
                {where_clause}
                ORDER BY l.file_size_bytes DESC
                LIMIT ?
            """, params).fetchall()
        return [dict(r) for r in rows]

