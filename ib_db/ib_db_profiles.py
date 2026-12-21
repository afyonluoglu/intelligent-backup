import json
import sqlite3
from datetime import datetime
from ib_core.ib_safety_utils import normalize_rel_path, safe_normpath
from ib_core.ib_usb_identity import create_binding_from_identity
from ib_core.ib_usb_resolver import VALID_MULTI_USB_MODES, split_usb_path


class DatabaseProfilesMixin:
    """Yedekleme profillerinin kaydedilmesi, silinmesi ve JSON formatında dışa/içe aktarılmasını yöneten Mixin sınıfı."""

    @staticmethod
    def derive_default_rule_name(source_path, source_display="", fallback_index=1):
        """Kaynak klasör yolunun son anlamlı parçasından varsayılan kural adı üretir."""
        parts = []
        if isinstance(source_path, (list, tuple)):
            for p in source_path:
                for seg in str(p or "").replace("/", "\\").split("\\"):
                    seg = seg.strip()
                    if seg:
                        parts.append(seg)
        elif isinstance(source_path, str):
            parts = [s.strip() for s in source_path.replace("/", "\\").split("\\") if s.strip()]
        if not parts and source_display:
            parts = [s.strip() for s in str(source_display).replace("/", "\\").split("\\") if s.strip()]
        if parts:
            last = parts[-1]
            if len(last) == 2 and last.endswith(":"):
                return f"{last[0].upper()} Sürücüsü"
            return last
        return f"Kural {int(fallback_index or 1)}"

    @classmethod
    def _backfill_missing_rule_names(cls, cursor):
        """Şema geçişinde rule_name alanı boş olan mevcut kurallara kaynak klasör adından benzersiz ad atar."""
        rows = cursor.execute(
            """SELECT id, profile_id, rule_name, source_path_json, source_display
               FROM profile_rules
               ORDER BY profile_id ASC, sort_order ASC, id ASC"""
        ).fetchall()
        if not rows:
            return
        by_prof = {}
        for r in rows:
            by_prof.setdefault(r["profile_id"], []).append(r)

        updates = []
        for _pid, p_rows in by_prof.items():
            used_lower = {
                (r["rule_name"] or "").strip().lower()
                for r in p_rows
                if (r["rule_name"] or "").strip()
            }
            for idx, r in enumerate(p_rows, start=1):
                if (r["rule_name"] or "").strip():
                    continue
                try:
                    src_parts = json.loads(r["source_path_json"])
                except Exception:
                    src_parts = []
                base_name = cls.derive_default_rule_name(src_parts, r["source_display"], fallback_index=idx)
                candidate = base_name
                suffix = 2
                while candidate.lower() in used_lower:
                    candidate = f"{base_name} ({suffix})"
                    suffix += 1
                used_lower.add(candidate.lower())
                updates.append((candidate, r["id"]))

        if updates:
            cursor.executemany("UPDATE profile_rules SET rule_name = ? WHERE id = ?", updates)

    @staticmethod
    def _propagate_profile_rename(cursor, old_name, new_name, now_str):
        """Profil yeniden adlandırıldığında aynı SQLite işleminde oturum, sürüm ve ayar referanslarını yeni adla senkronlar."""
        old_clean = (old_name or "").strip()
        new_clean = (new_name or "").strip()
        if not old_clean or not new_clean or old_clean == new_clean:
            return
        old_low = old_clean.lower()

        cursor.execute(
            """UPDATE backup_sessions
               SET profile_name = ?
               WHERE lower(COALESCE(profile_name, '')) = lower(?)""",
            (new_clean, old_clean),
        )
        cursor.execute(
            """UPDATE file_versions
               SET profile_name = ?
               WHERE lower(COALESCE(profile_name, '')) = lower(?)""",
            (new_clean, old_clean),
        )

        last_row = cursor.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'last_selected_profile'"
        ).fetchone()
        if last_row and (last_row["setting_value"] or "").strip().lower() == old_low:
            cursor.execute(
                """UPDATE app_settings
                   SET setting_value = ?, updated_at = ?
                   WHERE setting_key = 'last_selected_profile'""",
                (new_clean, now_str),
            )

        batch_row = cursor.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'batch_backup_selected_profiles'"
        ).fetchone()
        if batch_row and batch_row["setting_value"]:
            try:
                parsed = json.loads(batch_row["setting_value"])
            except (TypeError, ValueError):
                parsed = None

            def _replace_list(items):
                out = []
                seen = set()
                modified = False
                for item in items:
                    txt = str(item or "").strip()
                    if not txt:
                        continue
                    if txt.lower() == old_low:
                        if txt != new_clean:
                            modified = True
                        txt = new_clean
                    key = txt.lower()
                    if key not in seen:
                        seen.add(key)
                        out.append(txt)
                return out, modified

            updated_payload = None
            if isinstance(parsed, dict):
                changed = False
                new_dict = dict(parsed)
                for field in ("order", "selected"):
                    if isinstance(parsed.get(field), list):
                        new_list, chg = _replace_list(parsed[field])
                        new_dict[field] = new_list
                        changed = changed or chg
                if isinstance(parsed.get("selected_rules"), dict):
                    new_sr = {}
                    for k_prof, v_rules in parsed["selected_rules"].items():
                        k_txt = str(k_prof or "").strip()
                        if not k_txt:
                            continue
                        if k_txt.lower() == old_low:
                            if k_txt != new_clean:
                                changed = True
                            new_sr[new_clean] = v_rules
                        else:
                            new_sr[k_txt] = v_rules
                    new_dict["selected_rules"] = new_sr
                if changed:
                    updated_payload = json.dumps(new_dict, ensure_ascii=False)
            elif isinstance(parsed, list):
                new_list, chg = _replace_list(parsed)
                if chg:
                    updated_payload = json.dumps(new_list, ensure_ascii=False)

            if updated_payload is not None:
                cursor.execute(
                    """UPDATE app_settings
                       SET setting_value = ?, updated_at = ?
                       WHERE setting_key = 'batch_backup_selected_profiles'""",
                    (updated_payload, now_str),
                )

    @staticmethod
    def _clean_rule_usb_bindings(raw_bindings):
        """Kural sözlüğündeki USB bağlama listesini geçerli ve benzersiz usb_key kayıtlarına normalize eder."""
        if not isinstance(raw_bindings, (list, tuple)):
            return []
        cleaned = []
        seen = set()
        for item in raw_bindings:
            if not isinstance(item, dict):
                continue
            b = create_binding_from_identity(item, alias=str(item.get("alias") or ""))
            ukey = b.get("usb_key", "")
            if not ukey or ukey in seen:
                continue
            seen.add(ukey)
            cleaned.append(b)
        return cleaned

    def save_profile(
        self,
        profile_name,
        rules,
        original_name=None,
        device_name="",
        device_type="MTP",
        options=None,
        device_usb_key="",
    ):
        """Yeni bir profil kaydeder veya mevcut profili cihaz bilgisi, USB bağlamaları, seçenekleri ve kurallarıyla günceller."""
        profile_name = profile_name.strip()
        if not profile_name:
            raise ValueError("Profil adı boş olamaz.")

        device_name = (device_name or "").strip()
        device_type = (device_type or "MTP").strip()
        device_usb_key = (device_usb_key or "").strip()
        options_str = json.dumps(options if isinstance(options, dict) else {}, ensure_ascii=False)
        now_str = datetime.now().isoformat(timespec="seconds")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            target_id = None
            old_actual_name = None

            if original_name:
                row = cursor.execute(
                    "SELECT id, profile_name FROM backup_profiles WHERE lower(profile_name) = lower(?)",
                    (original_name.strip(),)
                ).fetchone()
                if row:
                    target_id = row["id"]
                    old_actual_name = row["profile_name"]

            if target_id is None:
                row = cursor.execute(
                    "SELECT id, profile_name FROM backup_profiles WHERE lower(profile_name) = lower(?)",
                    (profile_name,)
                ).fetchone()
                if row:
                    target_id = row["id"]
                    old_actual_name = row["profile_name"]

            dup_row = cursor.execute(
                """SELECT id FROM backup_profiles
                   WHERE lower(profile_name) = lower(?) AND (? IS NULL OR id != ?)""",
                (profile_name, target_id, target_id),
            ).fetchone()
            if dup_row:
                raise ValueError(f"'{profile_name}' adında bir profil zaten mevcut.")

            try:
                if target_id is not None:
                    cursor.execute(
                        """UPDATE backup_profiles
                           SET profile_name = ?, device_name = ?, device_type = ?, device_usb_key = ?,
                               options_json = ?, updated_at = ?
                           WHERE id = ?""",
                        (profile_name, device_name, device_type, device_usb_key, options_str, now_str, target_id)
                    )
                    if old_actual_name and old_actual_name != profile_name:
                        self._propagate_profile_rename(cursor, old_actual_name, profile_name, now_str)
                else:
                    cursor.execute(
                        """INSERT INTO backup_profiles (
                               profile_name, device_name, device_type, device_usb_key,
                               options_json, created_at, updated_at
                           ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (profile_name, device_name, device_type, device_usb_key, options_str, now_str, now_str)
                    )
                    target_id = cursor.lastrowid
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"'{profile_name}' adında bir profil zaten mevcut.") from exc

            existing_rule_ids = {
                r["id"] for r in cursor.execute("SELECT id FROM profile_rules WHERE profile_id = ?", (target_id,)).fetchall()
            }
            kept_rule_ids = set()
            seen_rule_names = set()
            upsert_usb_fn = getattr(self, "_upsert_usb_device_cursor", None)

            for idx, rule in enumerate(rules):
                src_parts = rule.get("source_path", [])
                if isinstance(src_parts, str):
                    src_parts = [p.strip() for p in src_parts.replace("/", "\\").split("\\") if p.strip()]
                src_display = rule.get("source_display") or "\\".join(src_parts)
                raw_rname = str(rule.get("rule_name") or "").strip()
                if raw_rname:
                    if raw_rname.lower() in seen_rule_names:
                        raise ValueError(f"Aynı profilde '{raw_rname}' adında birden fazla kural bulunamaz.")
                    r_name = raw_rname
                else:
                    base_rname = self.derive_default_rule_name(src_parts, src_display, fallback_index=idx + 1)
                    r_name = base_rname
                    suffix = 2
                    while r_name.lower() in seen_rule_names:
                        r_name = f"{base_rname} ({suffix})"
                        suffix += 1
                seen_rule_names.add(r_name.lower())

                target_dir = safe_normpath(rule.get("target_dir", ""))
                inc_mask = (rule.get("include_mask") or "*.*").strip()
                exc_mask = (rule.get("exclude_mask") or "").strip()
                inc_sub = 1 if rule.get("include_subfolders", True) else 0
                is_act = 1 if rule.get("is_active", True) else 0
                rule_id = rule.get("id")

                src_usb_bindings = self._clean_rule_usb_bindings(rule.get("source_usb_bindings"))
                tgt_usb_bindings = self._clean_rule_usb_bindings(rule.get("target_usb_bindings"))

                raw_src_rel = rule.get("source_rel_path")
                if raw_src_rel is not None and str(raw_src_rel).strip() != "":
                    src_rel_path = normalize_rel_path(raw_src_rel)
                elif src_usb_bindings:
                    _, src_rel_path = split_usb_path(src_parts or src_display)
                else:
                    src_rel_path = ""

                raw_tgt_rel = rule.get("target_rel_path")
                if raw_tgt_rel is not None and str(raw_tgt_rel).strip() != "":
                    tgt_rel_path = normalize_rel_path(raw_tgt_rel)
                elif tgt_usb_bindings:
                    _, tgt_rel_path = split_usb_path(target_dir)
                else:
                    tgt_rel_path = ""

                multi_mode = str(rule.get("multi_usb_mode") or "ask").strip().lower()
                if multi_mode not in VALID_MULTI_USB_MODES:
                    multi_mode = "ask"

                if callable(upsert_usb_fn):
                    for b_item in src_usb_bindings + tgt_usb_bindings:
                        upsert_usb_fn(cursor, b_item, now_str=now_str)

                src_usb_json = json.dumps(src_usb_bindings, ensure_ascii=False)
                tgt_usb_json = json.dumps(tgt_usb_bindings, ensure_ascii=False)

                if rule_id in existing_rule_ids:
                    cursor.execute("""
                        UPDATE profile_rules
                        SET rule_name = ?, source_path_json = ?, source_display = ?, target_dir = ?,
                            include_mask = ?, exclude_mask = ?, include_subfolders = ?, is_active = ?, sort_order = ?,
                            source_usb_bindings_json = ?, target_usb_bindings_json = ?,
                            source_rel_path = ?, target_rel_path = ?, multi_usb_mode = ?
                        WHERE id = ? AND profile_id = ?
                    """, (
                        r_name, json.dumps(src_parts, ensure_ascii=False), src_display, target_dir,
                        inc_mask, exc_mask, inc_sub, is_act, idx,
                        src_usb_json, tgt_usb_json, src_rel_path, tgt_rel_path, multi_mode,
                        rule_id, target_id,
                    ))
                    kept_rule_ids.add(rule_id)
                else:
                    cursor.execute("""
                        INSERT INTO profile_rules (
                            profile_id, rule_name, source_path_json, source_display,
                            target_dir, include_mask, exclude_mask, include_subfolders, is_active, sort_order,
                            source_usb_bindings_json, target_usb_bindings_json,
                            source_rel_path, target_rel_path, multi_usb_mode, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        target_id, r_name, json.dumps(src_parts, ensure_ascii=False), src_display,
                        target_dir, inc_mask, exc_mask, inc_sub, is_act, idx,
                        src_usb_json, tgt_usb_json, src_rel_path, tgt_rel_path, multi_mode, now_str,
                    ))
                    kept_rule_ids.add(cursor.lastrowid)

            stale_ids = existing_rule_ids - kept_rule_ids
            if stale_ids:
                placeholders = ",".join("?" for _ in stale_ids)
                cursor.execute(f"DELETE FROM profile_rules WHERE profile_id = ? AND id IN ({placeholders})", (target_id, *stale_ids))
            conn.commit()
        return target_id

    def delete_profile(self, profile_name):
        """Belirtilen ada sahip yedekleme profilini ve kurallarını siler."""
        with self.get_connection() as conn:
            conn.execute(
                "DELETE FROM backup_profiles WHERE lower(profile_name) = lower(?)",
                (profile_name.strip(),)
            )
            conn.commit()

    def export_profiles_to_json(self, file_path, profile_names=None):
        """Kayıtlı yedekleme profillerini, kurallarını ve ilişkili USB donanım kimliklerini taşınabilir JSON v2 dosyasına dışa aktarır."""
        profiles = self.get_all_profiles()
        if profile_names:
            wanted = {str(n).strip().lower() for n in profile_names if str(n).strip()}
            profiles = [p for p in profiles if p["name"].lower() in wanted]

        usb_map = {}
        if hasattr(self, "get_all_usb_devices"):
            for dev in self.get_all_usb_devices():
                usb_map[dev["usb_key"]] = create_binding_from_identity(dev, alias=dev.get("alias", ""))

        referenced_usb = {}
        for p in profiles:
            p_ukey = str(p.get("device_usb_key") or "").strip()
            if p_ukey and p_ukey in usb_map:
                referenced_usb[p_ukey] = usb_map[p_ukey]
            for r in p.get("rules", []):
                for field_name in ("source_usb_bindings", "target_usb_bindings"):
                    for b in (r.get(field_name) or []):
                        if isinstance(b, dict) and b.get("usb_key"):
                            bk = str(b["usb_key"]).strip()
                            referenced_usb[bk] = usb_map.get(bk) or create_binding_from_identity(b, alias=b.get("alias", ""))

        payload = {
            "format": "intelligent_backup_profiles",
            "schema_version": 2,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "usb_devices": list(referenced_usb.values()),
            "profiles": [
                {
                    "name": p["name"],
                    "device_name": p.get("device_name", ""),
                    "device_type": p.get("device_type", "MTP"),
                    "device_usb_key": p.get("device_usb_key", ""),
                    "options": p.get("options", {}),
                    "rules": p.get("rules", []),
                }
                for p in profiles
            ],
        }
        with open(file_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
        return len(profiles)

    def import_profiles_from_json(self, file_path, overwrite=True, allow_python_rules=True):
        """JSON v1/v2 dosyasındaki USB kimliklerini ve yedekleme profillerini doğrulayıp veritabanına içe aktarır; (eklenen, atlanan) döndürür."""
        with open(file_path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        if not isinstance(payload, dict) or not isinstance(payload.get("profiles"), list):
            raise ValueError("Geçersiz profil JSON formatı ('profiles' listesi bulunamadı).")

        imported_usb_aliases = {}
        if isinstance(payload.get("usb_devices"), list) and hasattr(self, "upsert_usb_device"):
            for u_item in payload["usb_devices"]:
                if not isinstance(u_item, dict) or not str(u_item.get("usb_key") or "").strip():
                    continue
                u_alias = str(u_item.get("alias") or "").strip()
                saved = self.upsert_usb_device(u_item, alias=(u_alias or None))
                if saved and saved.get("usb_key"):
                    imported_usb_aliases[saved["usb_key"]] = saved.get("alias", "")

        existing_lower = {p["name"].lower() for p in self.get_all_profiles()}
        imported = 0
        skipped = 0
        for item in payload["profiles"]:
            if not isinstance(item, dict):
                continue
            pname = str(item.get("name", "") or "").strip()
            if not pname:
                skipped += 1
                continue
            if not overwrite and pname.lower() in existing_lower:
                skipped += 1
                continue
            raw_rules = item.get("rules") if isinstance(item.get("rules"), list) else []
            rules = []
            for r in raw_rules:
                if not isinstance(r, dict):
                    continue
                r_copy = dict(r)
                for field_name in ("source_usb_bindings", "target_usb_bindings"):
                    b_list = r_copy.get(field_name)
                    if isinstance(b_list, list):
                        synced = []
                        for b in b_list:
                            if not isinstance(b, dict):
                                continue
                            b_copy = dict(b)
                            bk = str(b_copy.get("usb_key") or "").strip()
                            if bk and bk in imported_usb_aliases and not str(b_copy.get("alias") or "").strip():
                                b_copy["alias"] = imported_usb_aliases[bk]
                            synced.append(b_copy)
                        r_copy[field_name] = synced
                rules.append(r_copy)

            opts = dict(item.get("options")) if isinstance(item.get("options"), dict) else {}
            if not allow_python_rules and (opts.get("template_mode") == "python" or opts.get("python_rule_code")):
                opts["template_mode"] = "off"
                opts.pop("python_rule_code", None)
            self.save_profile(
                profile_name=pname,
                rules=rules,
                device_name=str(item.get("device_name", "") or ""),
                device_type=str(item.get("device_type", "MTP") or "MTP"),
                options=opts,
                device_usb_key=str(item.get("device_usb_key", "") or ""),
            )
            existing_lower.add(pname.lower())
            imported += 1
        return imported, skipped
