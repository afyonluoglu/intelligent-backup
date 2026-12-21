"""Toplu Yedekleme (Batch Backup) kalıcı profil/kural seçimi, sıralama ve kural anahtarı yardımcı modülü."""

import json
from typing import Any, Dict, List, Optional

from ib_core.ib_logger import get_logger

_logger = get_logger("ib_batch_prefs")

BATCH_SELECTED_PROFILES_KEY = "batch_backup_selected_profiles"
BATCH_WAIT_AFTER_EACH_KEY = "batch_backup_wait_after_each"


def get_rule_batch_key(rule: Dict[str, Any], fallback_index: int = 1) -> str:
    """Bir kural sözlüğünden toplu analiz seçimi ve kalıcılığı için kararlı kural adını/anahtarını üretir."""
    raw = str((rule or {}).get("rule_name") or "").strip()
    if raw:
        return raw
    src_parts = (rule or {}).get("source_path") or []
    parts: List[str] = []
    if isinstance(src_parts, (list, tuple)):
        for p in src_parts:
            parts.extend(s.strip() for s in str(p or "").replace("/", "\\").split("\\") if s.strip())
    elif isinstance(src_parts, str):
        parts = [s.strip() for s in src_parts.replace("/", "\\").split("\\") if s.strip()]
    if not parts:
        src_disp = str((rule or {}).get("source_display") or "").strip()
        parts = [s.strip() for s in src_disp.replace("/", "\\").split("\\") if s.strip()]
    if parts:
        last = parts[-1]
        return f"{last[0].upper()} Sürücüsü" if (len(last) == 2 and last.endswith(":")) else last
    return f"Kural {int(fallback_index or 1)}"


def _get_unique_rule_keys_for_profile(profile: Dict[str, Any]) -> List[str]:
    """Profilin tüm kuralları için sırasıyla benzersiz (büyük/küçük harf duyarsız) kural anahtar listesi döndürür."""
    keys: List[str] = []
    used = set()
    for idx, rule in enumerate(list((profile or {}).get("rules") or []), start=1):
        base = get_rule_batch_key(rule, fallback_index=idx)
        cand = base
        suffix = 2
        while cand.lower() in used:
            cand = f"{base} ({suffix})"
            suffix += 1
        used.add(cand.lower())
        keys.append(cand)
    return keys


def load_batch_preferences(db: Any, available_profiles: List[Dict[str, Any]]) -> Dict[str, Any]:
    """app_settings tablosundan son seçilen toplu yedekleme profillerini, kural seçimlerini, sıralamayı ve bekleme tercihini yükler."""
    canonical_by_lower: Dict[str, str] = {}
    profiles_by_lower: Dict[str, Dict[str, Any]] = {}
    default_order: List[str] = []
    for prof in (available_profiles or []):
        pname = str(prof.get("name") or "").strip()
        if pname and pname.lower() not in canonical_by_lower:
            canonical_by_lower[pname.lower()] = pname
            profiles_by_lower[pname.lower()] = prof
            default_order.append(pname)

    raw_saved = db.get_setting(BATCH_SELECTED_PROFILES_KEY, "") if db is not None else ""
    raw_wait = db.get_setting(BATCH_WAIT_AFTER_EACH_KEY, "0") if db is not None else "0"

    saved_order_raw: List[str] = []
    saved_selected_raw: List[str] = []
    saved_rules_raw: Dict[str, List[str]] = {}
    has_saved_rules_map = False
    if raw_saved:
        try:
            parsed = json.loads(raw_saved)
            if isinstance(parsed, dict):
                if isinstance(parsed.get("order"), list):
                    saved_order_raw = [str(x) for x in parsed["order"]]
                if isinstance(parsed.get("selected"), list):
                    saved_selected_raw = [str(x) for x in parsed["selected"]]
                if isinstance(parsed.get("selected_rules"), dict):
                    has_saved_rules_map = True
                    for k_prof, v_rules in parsed["selected_rules"].items():
                        k_low = str(k_prof or "").strip().lower()
                        if k_low and isinstance(v_rules, list):
                            saved_rules_raw[k_low] = [str(r) for r in v_rules if str(r or "").strip()]
            elif isinstance(parsed, list):
                saved_order_raw = [str(x) for x in parsed]
                saved_selected_raw = [str(x) for x in parsed]
        except (ValueError, TypeError):
            _logger.warning("Kayıtlı toplu yedekleme profil listesi ayrıştırılamadı; varsayılana dönülüyor.")

    ordered_names: List[str] = []
    seen_lower = set()
    for raw_name in saved_order_raw:
        key = raw_name.strip().lower()
        if key in canonical_by_lower and key not in seen_lower:
            ordered_names.append(canonical_by_lower[key])
            seen_lower.add(key)
    for cname in default_order:
        key = cname.lower()
        if key not in seen_lower:
            ordered_names.append(cname)
            seen_lower.add(key)

    selected_lower = {s.strip().lower() for s in saved_selected_raw if s.strip()}
    selected_names = [name for name in ordered_names if name.lower() in selected_lower]

    selected_rules_by_profile: Dict[str, List[str]] = {}
    for pname in ordered_names:
        plow = pname.lower()
        prof = profiles_by_lower.get(plow) or {}
        rules = list(prof.get("rules") or [])
        rule_keys = _get_unique_rule_keys_for_profile(prof)
        active_keys = [rk for rk, r in zip(rule_keys, rules) if r.get("is_active", True)]
        if plow in saved_rules_raw:
            wanted_lower = {r.strip().lower() for r in saved_rules_raw[plow] if r.strip()}
            matched = [rk for rk in active_keys if rk.lower() in wanted_lower]
            if matched:
                selected_rules_by_profile[pname] = matched
        elif not has_saved_rules_map and plow in selected_lower:
            if active_keys:
                selected_rules_by_profile[pname] = list(active_keys)
        elif has_saved_rules_map and plow in selected_lower and plow not in saved_rules_raw:
            if active_keys:
                selected_rules_by_profile[pname] = list(active_keys)

    for pname in ordered_names:
        if selected_rules_by_profile.get(pname) and pname not in selected_names:
            selected_names.append(pname)

    wait_after_each = str(raw_wait).strip().lower() in ("1", "true", "yes", "evet")
    return {
        "ordered_names": ordered_names,
        "selected_names": selected_names,
        "selected_rules_by_profile": selected_rules_by_profile,
        "wait_after_each": wait_after_each,
    }


def save_batch_preferences(
    db: Any,
    ordered_names: List[str],
    selected_names: List[str],
    wait_after_each: bool,
    selected_rules_by_profile: Optional[Dict[str, List[str]]] = None,
) -> None:
    """Toplu yedekleme profil sıralamasını, seçili profilleri, kural seçimlerini ve bekleme tercihini app_settings tablosuna kaydeder."""
    if db is None:
        return
    clean_order: List[str] = []
    seen = set()
    for raw in (ordered_names or []):
        name = str(raw or "").strip()
        if name and name.lower() not in seen:
            clean_order.append(name)
            seen.add(name.lower())

    clean_selected: List[str] = []
    seen_sel = set()
    for raw in (selected_names or []):
        name = str(raw or "").strip()
        if name and name.lower() not in seen_sel:
            clean_selected.append(name)
            seen_sel.add(name.lower())
            if name.lower() not in seen:
                clean_order.append(name)
                seen.add(name.lower())

    data: Dict[str, Any] = {"order": clean_order, "selected": clean_selected}
    if isinstance(selected_rules_by_profile, dict):
        clean_rules_map: Dict[str, List[str]] = {}
        for p_raw, r_list in selected_rules_by_profile.items():
            p_clean = str(p_raw or "").strip()
            if not p_clean or not isinstance(r_list, list):
                continue
            r_clean: List[str] = []
            r_seen = set()
            for r_item in r_list:
                rt = str(r_item or "").strip()
                if rt and rt.lower() not in r_seen:
                    r_clean.append(rt)
                    r_seen.add(rt.lower())
            if r_clean:
                clean_rules_map[p_clean] = r_clean
        data["selected_rules"] = clean_rules_map

    payload = json.dumps(data, ensure_ascii=False)
    db.set_setting(BATCH_SELECTED_PROFILES_KEY, payload)
    db.set_setting(BATCH_WAIT_AFTER_EACH_KEY, "1" if wait_after_each else "0")


def filter_profile_for_selected_rules(profile: Dict[str, Any], selected_rule_keys: List[str]) -> Dict[str, Any]:
    """Profilin yalnızca seçili kural anahtarlarına karşılık gelen aktif kurallarını içeren kopyasını döndürür."""
    wanted = {str(k or "").strip().lower() for k in (selected_rule_keys or []) if str(k or "").strip()}
    rules = list((profile or {}).get("rules") or [])
    rule_keys = _get_unique_rule_keys_for_profile(profile)
    filtered_rules = [
        dict(r) for r, rk in zip(rules, rule_keys)
        if r.get("is_active", True) and rk.lower() in wanted
    ]
    prof_copy = dict(profile or {})
    prof_copy["rules"] = filtered_rules
    return prof_copy
