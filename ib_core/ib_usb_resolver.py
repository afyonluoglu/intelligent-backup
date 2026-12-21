"""Kural bazlı kaynak/hedef USB doğrulama, dinamik sürücü harfi çözümleme ve çoklu USB genişletme motoru."""

import json
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ib_core.ib_safety_utils import is_circular_backup_path, normalize_rel_path, safe_normpath
from ib_core.ib_usb_identity import (
    extract_drive_letter_usb,
    format_usb_display_name,
    match_usb_binding,
    scan_connected_usb_identities,
)

USB_RULE_OK = "OK"
USB_RULE_NO_USB_BINDING = "NO_USB_BINDING"
USB_RULE_OFFLINE = "USB_OFFLINE"
USB_RULE_WRONG_USB_ON_DRIVE = "WRONG_USB_ON_DRIVE"
USB_RULE_AMBIGUOUS_MULTI = "AMBIGUOUS_MULTI_USB"
USB_RULE_CIRCULAR = "CIRCULAR_PATH"

VALID_MULTI_USB_MODES = frozenset({"ask", "all", "first"})


def split_usb_path(path_or_parts: Any) -> Tuple[Optional[str], str]:
    """Yerel/USB yolundan veya parça listesinden (sürücü_harfi, göreli_yol) çiftini ayrıştırır."""
    if not path_or_parts:
        return None, ""
    if isinstance(path_or_parts, (list, tuple)):
        parts = [str(p).strip() for p in path_or_parts if str(p or "").strip()]
        if not parts:
            return None, ""
        first = parts[0].replace("/", "\\")
        letter = extract_drive_letter_usb(first)
        if not letter:
            return None, ""
        tail_segments: List[str] = []
        if len(first) > 2 and first[1] == ":":
            tail_segments.extend(seg.strip() for seg in first[2:].split("\\") if seg.strip())
        for seg_raw in parts[1:]:
            tail_segments.extend(seg.strip() for seg in seg_raw.replace("/", "\\").split("\\") if seg.strip())
        return letter, normalize_rel_path("\\".join(tail_segments))

    raw = str(path_or_parts).strip().replace("/", "\\")
    letter = extract_drive_letter_usb(raw)
    if not letter:
        return None, ""
    if len(raw) >= 2 and raw[1] == ":":
        return letter, normalize_rel_path(raw[2:])
    parts = [p.strip() for p in raw.split("\\") if p.strip()]
    return letter, normalize_rel_path("\\".join(parts[1:]))


def build_path_on_drive(drive_letter: str, rel_path: str = "") -> str:
    """Verilen sürücü harfi ve göreli yoldan normalize edilmiş tam Windows dizin yolunu oluşturur."""
    letter = extract_drive_letter_usb(drive_letter)
    if not letter:
        return ""
    clean_rel = normalize_rel_path(rel_path)
    if not clean_rel:
        return f"{letter}:\\"
    return os.path.normpath(os.path.join(f"{letter}:\\", clean_rel))


def build_source_parts_on_drive(drive_letter: str, rel_path: str = "") -> List[str]:
    """Verilen sürücü harfi ve göreli yoldan MTPService uyumlu kaynak yol parça listesi üretir."""
    letter = extract_drive_letter_usb(drive_letter)
    if not letter:
        return []
    clean_rel = normalize_rel_path(rel_path)
    if not clean_rel:
        return [f"{letter}:"]
    segments = [seg.strip() for seg in clean_rel.split("\\") if seg.strip()]
    return [f"{letter}:"] + segments


def _normalize_bindings_list(raw_bindings: Any) -> List[Dict[str, Any]]:
    """Kuraldaki USB bağlama listesini geçerli sözlük öğelerinden oluşan temiz listeye dönüştürür."""
    if not isinstance(raw_bindings, (list, tuple)):
        return []
    cleaned: List[Dict[str, Any]] = []
    seen_keys = set()
    for item in raw_bindings:
        if not isinstance(item, dict):
            continue
        key = str(item.get("usb_key") or "").strip()
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        cleaned.append(dict(item))
    return cleaned


def _normalize_connected_snapshot(connected_snapshot: Any) -> Dict[str, Any]:
    """Bağlı USB haritasını by_key, by_letter ve list anahtarlı standart yapıya dönüştürür."""
    if connected_snapshot is None:
        return scan_connected_usb_identities(fresh=False)
    if isinstance(connected_snapshot, dict) and "by_key" in connected_snapshot and "by_letter" in connected_snapshot:
        return connected_snapshot
    items: List[Dict[str, Any]] = []
    if isinstance(connected_snapshot, dict):
        items = [v for v in connected_snapshot.values() if isinstance(v, dict)]
    elif isinstance(connected_snapshot, (list, tuple)):
        items = [v for v in connected_snapshot if isinstance(v, dict)]
    by_key: Dict[str, Dict[str, Any]] = {}
    by_letter: Dict[str, Dict[str, Any]] = {}
    for ident in items:
        ukey = str(ident.get("usb_key") or "").strip()
        drv = extract_drive_letter_usb(ident.get("drive_letter") or ident.get("last_drive_letter"))
        if ukey:
            by_key[ukey] = ident
        if drv:
            by_letter[drv] = ident
    return {"by_key": by_key, "by_letter": by_letter, "list": items}


def _collect_expected_letters(bindings: Sequence[Dict[str, Any]], fallback_letter: Optional[str]) -> List[str]:
    """Kural yolundan ve bağlı USB kayıtlarından kontrol edilecek eski sürücü harflerini sırayla toplar."""
    letters: List[str] = []
    if fallback_letter:
        letters.append(fallback_letter.upper())
    for b in bindings:
        drv = extract_drive_letter_usb(b.get("last_drive_letter"))
        if drv and drv not in letters:
            letters.append(drv)
    return letters


def _enrich_matched_identity(binding: Dict[str, Any], matched_ident: Dict[str, Any]) -> Dict[str, Any]:
    """Canlı eşleşen USB kimliğini kuralda kayıtlı kullanıcı takma adıyla zenginleştirir."""
    enriched = dict(matched_ident)
    alias = str(binding.get("alias") or "").strip()
    if alias and not str(enriched.get("alias") or "").strip():
        enriched["alias"] = alias
    return enriched


def _resolve_side_bindings(
    bindings: List[Dict[str, Any]],
    fallback_letter: Optional[str],
    connected_snap: Dict[str, Any],
    multi_usb_mode: str,
    selected_keys: Optional[Iterable[str]],
    side_name: str,
) -> Dict[str, Any]:
    """Tek bir taraf (kaynak veya hedef) için USB bağlama listesini takılı USB'lerle eşleştirir."""
    if not bindings:
        return {"status": USB_RULE_NO_USB_BINDING, "matched": [], "candidates": [], "wrong_usb_info": None, "message": ""}

    matched: List[Dict[str, Any]] = []
    seen_keys = set()
    for binding in bindings:
        hit = match_usb_binding(binding, connected_snap)
        if hit is not None:
            ukey = str(hit.get("usb_key") or "")
            if ukey and ukey not in seen_keys:
                seen_keys.add(ukey)
                matched.append(_enrich_matched_identity(binding, hit))

    expected_names = [format_usb_display_name(b) for b in bindings]
    expected_str = ", ".join(expected_names)
    side_tr = "Kaynak" if side_name == "source" else "Hedef"

    if not matched:
        by_letter = connected_snap.get("by_letter") or {}
        for check_letter in _collect_expected_letters(bindings, fallback_letter):
            wrong_dev = by_letter.get(check_letter)
            if wrong_dev is not None:
                wrong_name = format_usb_display_name(wrong_dev)
                return {
                    "status": USB_RULE_WRONG_USB_ON_DRIVE,
                    "matched": [],
                    "candidates": [],
                    "wrong_usb_info": {
                        "side": side_name,
                        "drive_letter": check_letter,
                        "actual_usb": dict(wrong_dev),
                        "expected_usbs": list(bindings),
                    },
                    "message": (
                        f"{side_tr} sürücüsünde ({check_letter}:) yanlış USB takılı: '{wrong_name}'. "
                        f"Beklenen USB: {expected_str}."
                    ),
                }
        return {
            "status": USB_RULE_OFFLINE,
            "matched": [],
            "candidates": [],
            "wrong_usb_info": None,
            "message": f"{side_tr} için beklenen USB takılı değil: {expected_str}.",
        }

    if selected_keys is not None:
        wanted = {str(k or "").strip() for k in selected_keys if str(k or "").strip()}
        chosen = [m for m in matched if str(m.get("usb_key") or "").strip() in wanted]
        if not chosen:
            return {
                "status": USB_RULE_OFFLINE,
                "matched": [],
                "candidates": matched,
                "wrong_usb_info": None,
                "message": f"{side_tr} için seçilen USB takılı değil.",
            }
        return {"status": USB_RULE_OK, "matched": chosen, "candidates": matched, "wrong_usb_info": None, "message": ""}

    if len(matched) == 1:
        return {"status": USB_RULE_OK, "matched": matched, "candidates": matched, "wrong_usb_info": None, "message": ""}

    mode = str(multi_usb_mode or "ask").strip().lower()
    if mode not in VALID_MULTI_USB_MODES:
        mode = "ask"
    if mode == "all":
        return {"status": USB_RULE_OK, "matched": matched, "candidates": matched, "wrong_usb_info": None, "message": ""}
    if mode == "first":
        return {"status": USB_RULE_OK, "matched": [matched[0]], "candidates": matched, "wrong_usb_info": None, "message": ""}
    return {
        "status": USB_RULE_AMBIGUOUS_MULTI,
        "matched": [],
        "candidates": matched,
        "wrong_usb_info": None,
        "message": f"{side_tr} için birden fazla tanıtılmış USB aynı anda takılı ({len(matched)} USB).",
    }


def _build_expanded_rule(
    base_rule: Dict[str, Any],
    src_usb: Optional[Dict[str, Any]],
    tgt_usb: Optional[Dict[str, Any]],
    src_rel: str,
    tgt_rel: str,
    orig_src_letter: Optional[str],
    orig_tgt_letter: Optional[str],
    add_usb_tag: bool,
) -> Tuple[Dict[str, Any], bool]:
    """Eşleşen kaynak/hedef USB çiftinden dinamik sürücü harfli yürütme kuralı oluşturur ve döngü kontrolü yapar."""
    eff = dict(base_rule)
    remapped = False

    if src_usb is not None:
        cur_src_letter = extract_drive_letter_usb(src_usb.get("drive_letter"))
        eff_src_parts = build_source_parts_on_drive(cur_src_letter or "", src_rel)
        eff_src_path = build_path_on_drive(cur_src_letter or "", src_rel)
        eff["source_path"] = eff_src_parts
        eff["source_display"] = eff_src_path
        eff["effective_source_usb"] = dict(src_usb)
        eff["expected_source_usb_key"] = str(src_usb.get("usb_key") or "")
        if orig_src_letter and cur_src_letter and orig_src_letter.upper() != cur_src_letter.upper():
            remapped = True
    else:
        eff_src_path = str(base_rule.get("source_display") or "\\".join(base_rule.get("source_path") or []))

    if tgt_usb is not None:
        cur_tgt_letter = extract_drive_letter_usb(tgt_usb.get("drive_letter"))
        eff_tgt_dir = build_path_on_drive(cur_tgt_letter or "", tgt_rel)
        eff["target_dir"] = eff_tgt_dir
        eff["effective_target_usb"] = dict(tgt_usb)
        eff["expected_target_usb_key"] = str(tgt_usb.get("usb_key") or "")
        if orig_tgt_letter and cur_tgt_letter and orig_tgt_letter.upper() != cur_tgt_letter.upper():
            remapped = True
    else:
        eff_tgt_dir = safe_normpath(base_rule.get("target_dir", ""))

    eff["usb_drive_remapped"] = remapped
    eff["_usb_resolved"] = True

    if add_usb_tag:
        tag_parts = []
        if src_usb is not None:
            tag_parts.append(format_usb_display_name(src_usb))
        if tgt_usb is not None:
            tgt_name = format_usb_display_name(tgt_usb)
            if tgt_name not in tag_parts:
                tag_parts.append(tgt_name)
        if tag_parts:
            base_name = str(base_rule.get("rule_name") or "").strip()
            tag_str = " → ".join(tag_parts)
            eff["rule_name"] = f"{base_name} [{tag_str}]" if base_name else f"[{tag_str}]"

    same_physical_usb = (
        src_usb is not None
        and tgt_usb is not None
        and str(src_usb.get("usb_key") or "") == str(tgt_usb.get("usb_key") or "")
    )
    circular = bool(is_circular_backup_path(eff_src_path, eff_tgt_dir))
    if same_physical_usb and not circular:
        if normalize_rel_path(src_rel).lower() == normalize_rel_path(tgt_rel).lower():
            circular = True

    return eff, circular


def resolve_rule_usb_endpoints(
    rule: Dict[str, Any],
    connected_snapshot: Any = None,
    selected_source_keys: Optional[Iterable[str]] = None,
    selected_target_keys: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Bir kuralın kaynak ve hedef USB bağlamalarını takılı USB'lere göre doğrulayıp dinamik yürütme kurallarına çözer."""
    if isinstance(rule, dict) and rule.get("_usb_resolved"):
        return {
            "status": USB_RULE_OK,
            "expanded_rules": [dict(rule)],
            "message": "",
            "source_status": USB_RULE_OK,
            "target_status": USB_RULE_OK,
            "ambiguous_side": None,
            "source_candidates": [],
            "target_candidates": [],
            "wrong_usb_info": None,
            "expected_usbs": [],
        }

    src_bindings = _normalize_bindings_list((rule or {}).get("source_usb_bindings"))
    tgt_bindings = _normalize_bindings_list((rule or {}).get("target_usb_bindings"))

    if not src_bindings and not tgt_bindings:
        return {
            "status": USB_RULE_NO_USB_BINDING,
            "expanded_rules": [dict(rule)],
            "message": "",
            "source_status": USB_RULE_NO_USB_BINDING,
            "target_status": USB_RULE_NO_USB_BINDING,
            "ambiguous_side": None,
            "source_candidates": [],
            "target_candidates": [],
            "wrong_usb_info": None,
            "expected_usbs": [],
        }

    connected_snap = _normalize_connected_snapshot(connected_snapshot)
    orig_src_letter, parsed_src_rel = split_usb_path(rule.get("source_path") or rule.get("source_display"))
    orig_tgt_letter, parsed_tgt_rel = split_usb_path(rule.get("target_dir"))
    src_rel = normalize_rel_path(rule.get("source_rel_path") if rule.get("source_rel_path") is not None else parsed_src_rel)
    if not src_rel and parsed_src_rel and not rule.get("source_rel_path"):
        src_rel = parsed_src_rel
    tgt_rel = normalize_rel_path(rule.get("target_rel_path") if rule.get("target_rel_path") is not None else parsed_tgt_rel)
    if not tgt_rel and parsed_tgt_rel and not rule.get("target_rel_path"):
        tgt_rel = parsed_tgt_rel

    multi_mode = str(rule.get("multi_usb_mode") or "ask").strip().lower()
    src_res = _resolve_side_bindings(src_bindings, orig_src_letter, connected_snap, multi_mode, selected_source_keys, "source")
    tgt_res = _resolve_side_bindings(tgt_bindings, orig_tgt_letter, connected_snap, multi_mode, selected_target_keys, "target")

    expected_all = list(src_bindings) + list(tgt_bindings)
    for res_side in (src_res, tgt_res):
        if res_side["status"] == USB_RULE_WRONG_USB_ON_DRIVE:
            return {
                "status": USB_RULE_WRONG_USB_ON_DRIVE,
                "expanded_rules": [],
                "message": res_side["message"],
                "source_status": src_res["status"],
                "target_status": tgt_res["status"],
                "ambiguous_side": None,
                "source_candidates": src_res["candidates"],
                "target_candidates": tgt_res["candidates"],
                "wrong_usb_info": res_side["wrong_usb_info"],
                "expected_usbs": expected_all,
            }

    for res_side in (src_res, tgt_res):
        if res_side["status"] == USB_RULE_OFFLINE:
            return {
                "status": USB_RULE_OFFLINE,
                "expanded_rules": [],
                "message": res_side["message"],
                "source_status": src_res["status"],
                "target_status": tgt_res["status"],
                "ambiguous_side": None,
                "source_candidates": src_res["candidates"],
                "target_candidates": tgt_res["candidates"],
                "wrong_usb_info": None,
                "expected_usbs": expected_all,
            }

    src_amb = src_res["status"] == USB_RULE_AMBIGUOUS_MULTI
    tgt_amb = tgt_res["status"] == USB_RULE_AMBIGUOUS_MULTI
    if src_amb or tgt_amb:
        amb_side = "both" if (src_amb and tgt_amb) else ("source" if src_amb else "target")
        msg = src_res["message"] if src_amb else tgt_res["message"]
        if src_amb and tgt_amb:
            msg = f"{src_res['message']} {tgt_res['message']}"
        return {
            "status": USB_RULE_AMBIGUOUS_MULTI,
            "expanded_rules": [],
            "message": msg,
            "source_status": src_res["status"],
            "target_status": tgt_res["status"],
            "ambiguous_side": amb_side,
            "source_candidates": src_res["candidates"],
            "target_candidates": tgt_res["candidates"],
            "wrong_usb_info": None,
            "expected_usbs": expected_all,
        }

    src_list: List[Optional[Dict[str, Any]]] = src_res["matched"] if src_bindings else [None]
    tgt_list: List[Optional[Dict[str, Any]]] = tgt_res["matched"] if tgt_bindings else [None]
    total_pairs = len(src_list) * len(tgt_list)
    expanded: List[Dict[str, Any]] = []
    skipped_circular = 0

    for s_usb in src_list:
        for t_usb in tgt_list:
            eff_rule, is_circ = _build_expanded_rule(
                base_rule=rule,
                src_usb=s_usb,
                tgt_usb=t_usb,
                src_rel=src_rel,
                tgt_rel=tgt_rel,
                orig_src_letter=orig_src_letter,
                orig_tgt_letter=orig_tgt_letter,
                add_usb_tag=(total_pairs > 1),
            )
            if is_circ:
                skipped_circular += 1
                continue
            expanded.append(eff_rule)

    if not expanded:
        return {
            "status": USB_RULE_CIRCULAR,
            "expanded_rules": [],
            "message": "Döngüsel yedekleme engellendi: Kaynak ve hedef aynı USB üzerinde çakışıyor.",
            "source_status": src_res["status"],
            "target_status": tgt_res["status"],
            "ambiguous_side": None,
            "source_candidates": src_res["candidates"],
            "target_candidates": tgt_res["candidates"],
            "wrong_usb_info": None,
            "expected_usbs": expected_all,
        }

    return {
        "status": USB_RULE_OK,
        "expanded_rules": expanded,
        "message": (
            f"{skipped_circular} çakışan (döngüsel) USB çifti güvenlik nedeniyle atlandı."
            if skipped_circular > 0 else ""
        ),
        "source_status": src_res["status"],
        "target_status": tgt_res["status"],
        "ambiguous_side": None,
        "source_candidates": src_res["candidates"],
        "target_candidates": tgt_res["candidates"],
        "wrong_usb_info": None,
        "expected_usbs": expected_all,
    }


def verify_task_usb_identities_live(
    tasks: Sequence[Dict[str, Any]],
    connected_snapshot: Any = None,
) -> Tuple[bool, List[Dict[str, Any]], str]:
    """Kopyalama öncesi veya sırasında görevlerin beklediği USB donanım kimliklerini canlı (önbelleksiz) doğrular."""
    checks: List[Tuple[str, str, str]] = []
    seen = set()

    for task in (tasks or []):
        if not isinstance(task, dict):
            continue
        exp_src_key = str(task.get("expected_source_usb_key") or "").strip()
        if exp_src_key and task.get("action") != "DELETED":
            src_letter, _ = split_usb_path(task.get("source_folder_parts") or task.get("source_display"))
            if src_letter:
                sig = ("source", src_letter, exp_src_key)
                if sig not in seen:
                    seen.add(sig)
                    checks.append(sig)

        exp_tgt_key = str(task.get("expected_target_usb_key") or "").strip()
        if exp_tgt_key:
            tgt_letter, _ = split_usb_path(task.get("rule_target_dir") or task.get("dest_folder"))
            if tgt_letter:
                sig = ("target", tgt_letter, exp_tgt_key)
                if sig not in seen:
                    seen.add(sig)
                    checks.append(sig)

    if not checks:
        return True, [], ""

    snap = (
        scan_connected_usb_identities(fresh=True)
        if connected_snapshot is None
        else _normalize_connected_snapshot(connected_snapshot)
    )
    by_letter = snap.get("by_letter") or {}
    violations: List[Dict[str, Any]] = []

    for role, letter, expected_key in checks:
        current_usb = by_letter.get(letter)
        role_tr = "Kaynak" if role == "source" else "Hedef"
        if current_usb is None:
            violations.append({
                "role": role,
                "drive_letter": letter,
                "expected_usb_key": expected_key,
                "actual_usb_key": "",
                "reason": "USB_DISCONNECTED",
                "message": f"{role_tr} USB ({letter}:) çıkarılmış veya erişilemiyor.",
            })
        elif str(current_usb.get("usb_key") or "").strip() != expected_key:
            actual_name = format_usb_display_name(current_usb)
            violations.append({
                "role": role,
                "drive_letter": letter,
                "expected_usb_key": expected_key,
                "actual_usb_key": str(current_usb.get("usb_key") or ""),
                "actual_usb": dict(current_usb),
                "reason": "USB_SWAPPED",
                "message": (
                    f"{role_tr} sürücüsünde ({letter}:) USB değiştirilmiş ('{actual_name}' algılandı). "
                    "Yanlış diske işlem yapılmaması için kopyalama engellendi."
                ),
            })

    if not violations:
        return True, [], ""
    return False, violations, "\n".join(v["message"] for v in violations)


def extract_usb_template_vars(rule: Optional[Dict[str, Any]]) -> Tuple[str, str]:
    """Çözümlenmiş bir kuraldaki etkin kaynak veya hedef USB bilgisinden (usb_name, usb_serial) çiftini döndürür."""
    if not isinstance(rule, dict):
        return "", ""
    usb = rule.get("effective_source_usb") or rule.get("effective_target_usb")
    if not isinstance(usb, dict):
        return "", ""
    alias = str(usb.get("alias") or "").strip()
    label = str(usb.get("label") or usb.get("last_label") or "").strip()
    usb_name = alias or label or format_usb_display_name(usb)
    usb_serial = str(usb.get("hardware_serial") or usb.get("volume_serial") or "").strip()
    return usb_name, usb_serial


def match_device_by_usb_key(profile: Optional[Dict[str, Any]], device_list: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Profilde device_usb_key tanımlıysa bağlı cihaz listesinde yalnızca donanım kimliği eşleşen USB'yi döndürür."""
    if not isinstance(profile, dict) or not device_list:
        return None
    want_key = str(profile.get("device_usb_key") or "").strip()
    if not want_key:
        return None
    for dev in device_list:
        if not isinstance(dev, dict):
            continue
        dev_key = str(dev.get("usb_key") or (dev.get("usb_identity") or {}).get("usb_key") or "").strip()
        if dev_key == want_key:
            return dev
    return None


def prepare_profile_rules_for_analysis(
    rules: Sequence[Dict[str, Any]],
    connected_snapshot: Any = None,
    usb_selections: Optional[Dict[str, Dict[str, Iterable[str]]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Aktif profil kurallarını USB donanım kimliklerine göre çözer ve (yürütülecek_kurallar, engellenen_kurallar) döndürür."""
    active_rules = [r for r in (rules or []) if isinstance(r, dict) and r.get("is_active", True)]
    if not active_rules:
        return [], []

    has_any_usb_binding = any(
        _normalize_bindings_list(r.get("source_usb_bindings"))
        or _normalize_bindings_list(r.get("target_usb_bindings"))
        for r in active_rules
    )
    snap = _normalize_connected_snapshot(connected_snapshot) if has_any_usb_binding else None
    sel_map = usb_selections if isinstance(usb_selections, dict) else {}

    effective_rules: List[Dict[str, Any]] = []
    blocked_rules: List[Dict[str, Any]] = []

    for rule in active_rules:
        r_name = str(rule.get("rule_name") or "").strip()
        r_sel = sel_map.get(r_name) or sel_map.get(str(rule.get("id") or "")) or {}
        res = resolve_rule_usb_endpoints(
            rule=rule,
            connected_snapshot=snap,
            selected_source_keys=r_sel.get("source") if isinstance(r_sel, dict) else None,
            selected_target_keys=r_sel.get("target") if isinstance(r_sel, dict) else None,
        )
        if res["status"] in (USB_RULE_OK, USB_RULE_NO_USB_BINDING):
            effective_rules.extend(res["expanded_rules"])
        else:
            blocked_rules.append({
                "rule_name": r_name,
                "status": res["status"],
                "message": res["message"],
                "wrong_usb_info": res.get("wrong_usb_info"),
                "ambiguous_side": res.get("ambiguous_side"),
                "source_candidates": res.get("source_candidates") or [],
                "target_candidates": res.get("target_candidates") or [],
            })
    return effective_rules, blocked_rules


def collect_session_target_usb_info(
    tasks: Sequence[Dict[str, Any]],
    db: Any = None,
    connected_snapshot: Any = None,
) -> List[Dict[str, Any]]:
    """Yedekleme görevlerindeki hedef USB donanım ve sürücü bilgilerini tekil özet listesi olarak toplar."""
    snap = _normalize_connected_snapshot(connected_snapshot) if connected_snapshot is not None else None
    results: List[Dict[str, Any]] = []
    seen = set()
    for task in (tasks or []):
        if not isinstance(task, dict) or task.get("action") == "TARGET_CLEANUP":
            continue
        tgt_dir = str(task.get("rule_target_dir") or task.get("dest_folder") or "").strip()
        usb_key = str(task.get("expected_target_usb_key") or "").strip()
        eff_usb = task.get("effective_target_usb") if isinstance(task.get("effective_target_usb"), dict) else None
        if not usb_key and eff_usb:
            usb_key = str(eff_usb.get("usb_key") or "").strip()
        letter, _ = split_usb_path(tgt_dir)
        sig = (usb_key, (letter or "").upper(), tgt_dir.lower())
        if sig in seen or (not usb_key and not tgt_dir):
            continue
        seen.add(sig)
        if usb_key:
            usb_rec = eff_usb or (snap["by_key"].get(usb_key) if snap else None)
            if not usb_rec and db is not None and hasattr(db, "get_usb_device_by_key"):
                usb_rec = db.get_usb_device_by_key(usb_key)
            usb_rec = usb_rec or {}
            alias = str(usb_rec.get("alias") or "").strip()
            label = str(usb_rec.get("label") or usb_rec.get("last_label") or "").strip()
            serial = str(usb_rec.get("hardware_serial") or usb_rec.get("volume_serial") or "").strip()
            drv = extract_drive_letter_usb(usb_rec.get("drive_letter") or usb_rec.get("last_drive_letter") or letter) or ""
            results.append({
                "usb_key": usb_key,
                "alias": alias,
                "label": label,
                "drive_letter": drv,
                "serial": serial,
                "target_dir": tgt_dir,
                "is_usb": True,
            })
        else:
            results.append({
                "usb_key": "",
                "alias": "",
                "label": "",
                "drive_letter": letter or "",
                "serial": "",
                "target_dir": tgt_dir,
                "is_usb": False,
            })
    return results


def build_session_target_banner(
    session_dict: Optional[Dict[str, Any]],
    db: Any = None,
    connected_snapshot: Any = None,
) -> Dict[str, Any]:
    """Seçili yedekleme oturumunun hedef USB/sürücü durumuna göre alt şerit metni ve rengini üretir."""
    sess = session_dict or {}
    raw_json = sess.get("target_usb_info_json")
    items: List[Dict[str, Any]] = []
    if isinstance(raw_json, list):
        items = [x for x in raw_json if isinstance(x, dict)]
    elif isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                items = [x for x in parsed if isinstance(x, dict)]
        except Exception:
            items = []

    fallback_dir = str(sess.get("fallback_target_dir") or "").strip()
    if not items and fallback_dir:
        letter, _ = split_usb_path(fallback_dir)
        items = [{"usb_key": "", "alias": "", "label": "", "drive_letter": letter or "", "serial": "", "target_dir": fallback_dir, "is_usb": False}]

    usb_items = [it for it in items if it.get("is_usb") and str(it.get("usb_key") or "").strip()]
    if usb_items:
        snap = _normalize_connected_snapshot(connected_snapshot if connected_snapshot is not None else scan_connected_usb_identities(fresh=True))
        by_key = snap.get("by_key") or {}
        parts_txt = []
        any_missing = False
        for u in usb_items:
            ukey = str(u.get("usb_key") or "").strip()
            live = by_key.get(ukey)
            if not live and db is not None and hasattr(db, "get_usb_device_by_key"):
                saved = db.get_usb_device_by_key(ukey) or {}
            else:
                saved = {}
            name = str(u.get("alias") or saved.get("alias") or u.get("label") or saved.get("last_label") or format_usb_display_name(live or saved or u) or ukey).strip()
            serial = str(u.get("serial") or saved.get("hardware_serial") or saved.get("volume_serial") or "").strip()
            drv = extract_drive_letter_usb((live or {}).get("drive_letter") or u.get("drive_letter") or saved.get("last_drive_letter")) or ""
            tgt = str(u.get("target_dir") or "").strip()
            meta = f"{drv}: • Seri: {serial}" if (drv and serial) else (f"{drv}:" if drv else (f"Seri: {serial}" if serial else ""))
            info_seg = f"{name} ({meta})" if meta else name
            if tgt:
                info_seg = f"{info_seg} — {tgt}"
            if live is None:
                any_missing = True
                parts_txt.append(f"⚠️ TAKILI DEĞİL: {info_seg}")
            else:
                parts_txt.append(f"💾 Takılı: {info_seg}")
        joined = "  |  ".join(parts_txt)
        if any_missing:
            return {"status": "usb_disconnected", "bg_color": "#dc2626", "text_color": "#ffffff", "text": f"⚠️ Hedef USB Takılı Değil — {joined}"}
        return {"status": "usb_connected", "bg_color": "#1b4332", "text_color": "#e8f5e9", "text": f"💾 Hedef USB — {joined}"}

    first_dir = str((items[0].get("target_dir") if items else "") or fallback_dir).strip()
    drv = extract_drive_letter_usb((items[0].get("drive_letter") if items else "") or first_dir) or ""
    if first_dir and drv:
        txt = f"💽 Hedef Sürücü ({drv}: • Yerel / USB Tanımsız): {first_dir}"
    elif first_dir:
        txt = f"💽 Hedef Sürücü (Yerel / USB Tanımsız): {first_dir}"
    else:
        txt = "💽 Hedef Sürücü: Yerel Disk (USB Tanımlı Değil)"
    return {"status": "local_drive", "bg_color": "#14532d", "text_color": "#ffffff", "text": txt}

