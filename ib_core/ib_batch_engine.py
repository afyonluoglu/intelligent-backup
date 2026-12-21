"""Toplu Analiz ve Toplu Yedekleme (Batch Backup) çekirdek kuyruk, ön doğrulama ve kalıcı tercih motoru."""

from dataclasses import dataclass, field
import os
import time
from typing import Any, Callable, Dict, List, Optional

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_batch_prefs import (
    BATCH_SELECTED_PROFILES_KEY,
    BATCH_WAIT_AFTER_EACH_KEY,
    _get_unique_rule_keys_for_profile,
    filter_profile_for_selected_rules,
    get_rule_batch_key,
    load_batch_preferences,
    save_batch_preferences,
)
from ib_core.ib_logger import get_logger
from ib_core.ib_safety_utils import is_circular_backup_path, safe_normpath
from ib_core.ib_usb_resolver import (
    USB_RULE_AMBIGUOUS_MULTI,
    USB_RULE_CIRCULAR,
    USB_RULE_NO_USB_BINDING,
    USB_RULE_OFFLINE,
    USB_RULE_OK,
    USB_RULE_WRONG_USB_ON_DRIVE,
    match_device_by_usb_key,
    resolve_rule_usb_endpoints,
)
from ib_core.ib_version_manager import VersionManager

_logger = get_logger("ib_batch_engine")

STATUS_READY = "READY"
STATUS_ANALYZED = "ANALYZED"
STATUS_UP_TO_DATE = "UP_TO_DATE"
STATUS_COMPLETED = "COMPLETED"
STATUS_SKIPPED = "SKIPPED"
STATUS_FAILED = "FAILED"
STATUS_CANCELLED = "CANCELLED"


@dataclass
class BatchRuleReadiness:
    """Tek bir profil kuralının toplu analiz öncesindeki aktiflik, hedef disk ve yol hazırlık durumu."""

    rule_key: str
    rule_name: str
    rule_index: int
    ready: bool
    status_code: str
    status_label: str
    is_active: bool = True
    offline_drives: List[str] = field(default_factory=list)


@dataclass
class BatchProfileReadiness:
    """Tek bir profilin toplu analiz/yedekleme öncesindeki cihaz, disk, kural ve yol hazırlık durumu."""

    profile_name: str
    ready: bool
    status_code: str
    status_label: str
    matched_device: Optional[Dict[str, Any]] = None
    offline_drives: List[str] = field(default_factory=list)
    active_rules_count: int = 0
    total_rules_count: int = 0
    ready_rules_count: int = 0
    rule_readiness: List[BatchRuleReadiness] = field(default_factory=list)


@dataclass
class BatchProfileCopyJob:
    """Kopyalama penceresine aktarılacak tek bir profilin süzülmüş görev ve bağlam paketi."""

    profile_name: str
    device: Optional[Dict[str, Any]]
    profile_options: Dict[str, Any]
    summary: Dict[str, Any]
    tasks: List[Dict[str, Any]]
    total_copy_count: int
    total_copy_bytes: int


@dataclass
class BatchProfileRunResult:
    """Toplu yedekleme sonunda her profil için özet tabloya işlenen durum kaydı."""

    profile_name: str
    status: str
    copied_count: int = 0
    failed_count: int = 0
    copied_bytes: int = 0
    duration_sec: float = 0.0
    session_id: Optional[int] = None
    message: str = ""


def _build_usb_snapshot_from_devices(device_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Cihaz listesindeki usb_identity kayıtlarından bağlı USB haritası oluşturur."""
    by_key: Dict[str, Dict[str, Any]] = {}
    by_letter: Dict[str, Dict[str, Any]] = {}
    items: List[Dict[str, Any]] = []
    for dev in (device_list or []):
        if not isinstance(dev, dict):
            continue
        ident = dev.get("usb_identity")
        if isinstance(ident, dict) and ident.get("usb_key"):
            by_key[ident["usb_key"]] = ident
            ltr = str(ident.get("drive_letter") or ident.get("last_drive_letter") or "").strip().upper()
            if ltr:
                by_letter[ltr] = ident
            items.append(ident)
    return {"by_key": by_key, "by_letter": by_letter, "list": items}


def match_device_for_profile(profile: Dict[str, Any], device_list: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Profilin USB donanım anahtarına veya cihaz türü/adına göre sistemdeki bağlı cihaz listesinden eşleşen cihazı döndürür."""
    devices = list(device_list or [])
    if not devices or not isinstance(profile, dict):
        return None
    if str(profile.get("device_usb_key") or "").strip():
        return match_device_by_usb_key(profile, devices)

    prof_dev_name = str(profile.get("device_name") or "").strip()
    prof_dev_type = str(profile.get("device_type") or "MTP").strip()

    if prof_dev_name:
        exact = next(
            (d for d in devices if d.get("type") == prof_dev_type and str(d.get("name", "")).lower() == prof_dev_name.lower()),
            None,
        )
        if exact is not None:
            return exact
        partial = next(
            (d for d in devices if d.get("type") == prof_dev_type and prof_dev_name.lower() in str(d.get("name", "")).lower()),
            None,
        )
        return partial
    return next((d for d in devices if d.get("type") == prof_dev_type), None)


def get_offline_drives_for_paths(
    target_paths: List[str],
    drive_check_fn: Optional[Callable[[str], bool]] = None,
) -> List[str]:
    """Hedef dizin listesinde sürücüsü bilgisayara takılı/erişilebilir olmayan benzersiz sürücü harflerini döndürür."""
    checker = drive_check_fn or VersionManager.check_target_drive_online
    offline: List[str] = []
    seen = set()
    for raw_path in (target_paths or []):
        txt = str(raw_path or "").strip()
        if not txt:
            continue
        norm = safe_normpath(txt)
        drive, _ = os.path.splitdrive(norm)
        if not drive:
            continue
        key = drive.upper()
        if key in seen:
            continue
        seen.add(key)
        if not checker(norm):
            offline.append(key)
    return offline


def evaluate_rule_readiness(
    rule: Dict[str, Any],
    rule_key: str,
    rule_index: int,
    device_ready: bool,
    missing_device_label: str = "",
    drive_check_fn: Optional[Callable[[str], bool]] = None,
    connected_usb_snapshot: Any = None,
) -> BatchRuleReadiness:
    """Tek bir kuralın aktiflik, kaynak cihaz, USB kimliği, hedef disk çevrimiçi ve döngüsel yol hazırlık durumunu değerlendirir."""
    r_name = str((rule or {}).get("rule_name") or rule_key).strip() or rule_key
    is_act = bool((rule or {}).get("is_active", True))
    if not is_act:
        return BatchRuleReadiness(
            rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
            ready=False, status_code="INACTIVE", status_label="⏸️ Pasif Kural", is_active=False,
        )
    if not device_ready:
        return BatchRuleReadiness(
            rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
            ready=False, status_code="DEVICE_OFFLINE",
            status_label=f"⚠️ Kaynak Cihaz Bağlı Değil ({missing_device_label})", is_active=True,
        )
    tgt_dir = str((rule or {}).get("target_dir") or "").strip()
    if not tgt_dir:
        return BatchRuleReadiness(
            rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
            ready=False, status_code="NO_TARGET", status_label="⚠️ Hedef Klasör Tanımsız", is_active=True,
        )

    effective_targets = [tgt_dir]
    effective_pairs = [(
        (rule or {}).get("source_display") or "\\".join((rule or {}).get("source_path") or []),
        tgt_dir,
    )]

    has_usb_bindings = bool(
        (rule or {}).get("source_usb_bindings") or (rule or {}).get("target_usb_bindings")
    )
    if has_usb_bindings:
        usb_res = resolve_rule_usb_endpoints(rule, connected_snapshot=connected_usb_snapshot)
        u_status = usb_res["status"]
        if u_status == USB_RULE_WRONG_USB_ON_DRIVE:
            w_info = usb_res.get("wrong_usb_info") or {}
            w_drv = w_info.get("drive_letter") or "?"
            return BatchRuleReadiness(
                rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
                ready=False, status_code="WRONG_USB",
                status_label=f"⚠️ Yanlış USB ({w_drv}: sürücüsünde farklı USB takılı)",
                is_active=True,
            )
        if u_status == USB_RULE_OFFLINE:
            return BatchRuleReadiness(
                rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
                ready=False, status_code="USB_OFFLINE",
                status_label=f"⚠️ {usb_res['message']}",
                is_active=True,
            )
        if u_status == USB_RULE_CIRCULAR:
            return BatchRuleReadiness(
                rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
                ready=False, status_code="CIRCULAR_PATH",
                status_label="⛔ Döngüsel Yedekleme Yolu",
                is_active=True,
            )
        if u_status == USB_RULE_OK and usb_res.get("expanded_rules"):
            effective_targets = [
                str(er.get("target_dir") or "").strip()
                for er in usb_res["expanded_rules"]
                if str(er.get("target_dir") or "").strip()
            ]
            effective_pairs = [
                (
                    er.get("source_display") or "\\".join(er.get("source_path") or []),
                    str(er.get("target_dir") or "").strip(),
                )
                for er in usb_res["expanded_rules"]
            ]
        elif u_status == USB_RULE_AMBIGUOUS_MULTI:
            return BatchRuleReadiness(
                rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
                ready=True, status_code=STATUS_READY, status_label="🟢 Hazır (Çoklu USB)", is_active=True,
            )

    offline_drives = get_offline_drives_for_paths(effective_targets, drive_check_fn=drive_check_fn)
    if offline_drives:
        return BatchRuleReadiness(
            rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
            ready=False, status_code="TARGET_OFFLINE",
            status_label=f"⚠️ Hedef Disk Çevrimdışı ({', '.join(offline_drives)})",
            is_active=True, offline_drives=offline_drives,
        )
    for eff_src, eff_tgt in effective_pairs:
        if eff_src and is_circular_backup_path(eff_src, eff_tgt):
            return BatchRuleReadiness(
                rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
                ready=False, status_code="CIRCULAR_PATH", status_label="⛔ Döngüsel Yedekleme Yolu", is_active=True,
            )
    return BatchRuleReadiness(
        rule_key=rule_key, rule_name=r_name, rule_index=rule_index,
        ready=True, status_code=STATUS_READY, status_label="🟢 Hazır", is_active=True,
    )


def evaluate_profile_readiness(
    profile: Dict[str, Any],
    device_list: List[Dict[str, Any]],
    drive_check_fn: Optional[Callable[[str], bool]] = None,
    connected_usb_snapshot: Any = None,
) -> BatchProfileReadiness:
    """Profilin ve içindeki her bir kuralın cihaz, USB kimliği, hedef disk ve döngüsel yol hazırlık durumunu değerlendirir."""
    pname = str((profile or {}).get("name") or "").strip()
    rules = list((profile or {}).get("rules") or [])
    rule_keys = _get_unique_rule_keys_for_profile(profile)
    active_rules = [r for r in rules if r.get("is_active", True)]
    matched_dev = match_device_for_profile(profile, device_list)
    p_dname = str((profile or {}).get("device_name") or "").strip()
    p_dtype = str((profile or {}).get("device_type") or "MTP").strip()
    missing_lbl = p_dname or p_dtype

    usb_snap = (
        connected_usb_snapshot
        if connected_usb_snapshot is not None
        else _build_usb_snapshot_from_devices(device_list)
    )

    rule_readiness = [
        evaluate_rule_readiness(
            rule=r, rule_key=rk, rule_index=idx,
            device_ready=(matched_dev is not None), missing_device_label=missing_lbl,
            drive_check_fn=drive_check_fn, connected_usb_snapshot=usb_snap,
        )
        for idx, (r, rk) in enumerate(zip(rules, rule_keys))
    ]

    if not active_rules:
        return BatchProfileReadiness(
            profile_name=pname, ready=False, status_code="NO_RULES", status_label="⚠️ Aktif Kural Yok",
            active_rules_count=0, total_rules_count=len(rules), ready_rules_count=0, rule_readiness=rule_readiness,
        )

    if matched_dev is None:
        return BatchProfileReadiness(
            profile_name=pname, ready=False, status_code="DEVICE_OFFLINE",
            status_label=f"⚠️ Kaynak Cihaz Bağlı Değil ({missing_lbl})", matched_device=None,
            active_rules_count=len(active_rules), total_rules_count=len(rules),
            ready_rules_count=0, rule_readiness=rule_readiness,
        )

    ready_rr = [rr for rr in rule_readiness if rr.ready]
    all_offline_drives: List[str] = []
    for rr in rule_readiness:
        for drv in rr.offline_drives:
            if drv not in all_offline_drives:
                all_offline_drives.append(drv)

    if not ready_rr:
        wrong_usb_rr = next((rr for rr in rule_readiness if rr.is_active and rr.status_code == "WRONG_USB"), None)
        if wrong_usb_rr is not None:
            return BatchProfileReadiness(
                profile_name=pname, ready=False, status_code="WRONG_USB",
                status_label=wrong_usb_rr.status_label, matched_device=matched_dev,
                active_rules_count=len(active_rules), total_rules_count=len(rules),
                ready_rules_count=0, rule_readiness=rule_readiness,
            )
        usb_off_rr = next((rr for rr in rule_readiness if rr.is_active and rr.status_code == "USB_OFFLINE"), None)
        if usb_off_rr is not None:
            return BatchProfileReadiness(
                profile_name=pname, ready=False, status_code="USB_OFFLINE",
                status_label=usb_off_rr.status_label, matched_device=matched_dev,
                active_rules_count=len(active_rules), total_rules_count=len(rules),
                ready_rules_count=0, rule_readiness=rule_readiness,
            )
        if all_offline_drives:
            return BatchProfileReadiness(
                profile_name=pname, ready=False, status_code="TARGET_OFFLINE",
                status_label=f"⚠️ Hedef Disk Çevrimdışı ({', '.join(all_offline_drives)})",
                matched_device=matched_dev, offline_drives=all_offline_drives,
                active_rules_count=len(active_rules), total_rules_count=len(rules),
                ready_rules_count=0, rule_readiness=rule_readiness,
            )
        if any(rr.status_code == "CIRCULAR_PATH" for rr in rule_readiness if rr.is_active):
            return BatchProfileReadiness(
                profile_name=pname, ready=False, status_code="CIRCULAR_PATH",
                status_label="⛔ Döngüsel Yedekleme Yolu", matched_device=matched_dev,
                active_rules_count=len(active_rules), total_rules_count=len(rules),
                ready_rules_count=0, rule_readiness=rule_readiness,
            )
        return BatchProfileReadiness(
            profile_name=pname, ready=False, status_code="NO_RULES", status_label="⚠️ Hazır Kural Yok",
            matched_device=matched_dev, active_rules_count=len(active_rules), total_rules_count=len(rules),
            ready_rules_count=0, rule_readiness=rule_readiness,
        )

    if len(ready_rr) < len(active_rules):
        status_lbl = f"🟡 Kısmen Hazır ({len(ready_rr)}/{len(active_rules)} Kural)"
    else:
        status_lbl = "🟢 Hazır"

    return BatchProfileReadiness(
        profile_name=pname, ready=True, status_code=STATUS_READY, status_label=status_lbl,
        matched_device=matched_dev, offline_drives=all_offline_drives,
        active_rules_count=len(active_rules), total_rules_count=len(rules),
        ready_rules_count=len(ready_rr), rule_readiness=rule_readiness,
    )


def _stamp_profile_name_on_items(summary: Dict[str, Any], profile_name: str) -> None:
    """Profil analiz özetindeki tüm görev, atlanan ve filtrelenen öğelere profile_name ve varsayılan selected damgası ekler."""
    for task in summary.get("tasks", []):
        task["profile_name"] = profile_name
        task.setdefault("selected", True)
    for skp in summary.get("skipped_items", []):
        skp["profile_name"] = profile_name
    for exc in summary.get("excluded_items", []):
        exc["profile_name"] = profile_name


def _merge_profile_summary_into_batch(batch_summary: Dict[str, Any], prof_summary: Dict[str, Any]) -> None:
    """Tek bir profilin analiz sayı, boyut ve öğe listelerini ana ekranın birleşik toplu analiz özetine ekler."""
    for key in (
        "new_count", "new_bytes",
        "updated_count", "updated_bytes",
        "deleted_count", "deleted_bytes",
        "skipped_count", "skipped_bytes",
        "excluded_count",
        "total_copy_count", "total_copy_bytes",
        "processed_count", "scanned_folders", "estimated_total",
    ):
        batch_summary[key] = int(batch_summary.get(key, 0) or 0) + int(prof_summary.get(key, 0) or 0)

    batch_summary["tasks"].extend(prof_summary.get("tasks", []))
    batch_summary["skipped_items"].extend(prof_summary.get("skipped_items", []))
    batch_summary["excluded_items"].extend(prof_summary.get("excluded_items", []))
    for t_dir in prof_summary.get("target_dirs", []):
        if t_dir and t_dir not in batch_summary["target_dirs"]:
            batch_summary["target_dirs"].append(t_dir)


def run_batch_analysis(
    shell: Any,
    profiles: List[Dict[str, Any]],
    device_list: List[Dict[str, Any]],
    wait_after_each: bool = False,
    progress_cb: Optional[Callable[[str, int, int], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
    analyzer_cls: Any = BackupAnalyzer,
    drive_check_fn: Optional[Callable[[str], bool]] = None,
) -> Dict[str, Any]:
    """Seçili profilleri sırayla analiz eder, her öğeye profile_name ekler ve birleşik toplu analiz özeti döndürür."""
    start_ts = time.monotonic()
    batch_summary = BackupAnalyzer.create_empty_summary()
    batch_summary["is_batch"] = True
    batch_summary["batch_wait_after_each"] = bool(wait_after_each)
    batch_summary["batch_profiles"] = []
    batch_summary["batch_total_profiles"] = len(profiles or [])
    batch_summary["batch_ready_profiles"] = 0
    batch_summary["batch_skipped_profiles"] = 0
    batch_summary["batch_failed_profiles"] = 0

    total_profiles = len(profiles or [])
    for idx, prof in enumerate((profiles or []), start=1):
        pname = str((prof or {}).get("name") or f"Profil {idx}").strip()
        if cancel_check and cancel_check():
            batch_summary["cancelled"] = True
            break

        readiness = evaluate_profile_readiness(prof, device_list, drive_check_fn=drive_check_fn)
        if not readiness.ready:
            batch_summary["batch_skipped_profiles"] += 1
            batch_summary["batch_profiles"].append({
                "profile_name": pname,
                "device": readiness.matched_device,
                "profile_options": dict(prof.get("options") or {}),
                "summary": None,
                "status": STATUS_SKIPPED,
                "error": readiness.status_label,
                "readiness_label": readiness.status_label,
            })
            continue

        batch_summary["batch_ready_profiles"] += 1
        prof_opts = dict(prof.get("options") or {})
        all_prof_rules = list(prof.get("rules") or [])
        ready_indices = {rr.rule_index for rr in readiness.rule_readiness if rr.ready}
        prof_rules = [r for i, r in enumerate(all_prof_rules) if i in ready_indices] if readiness.rule_readiness else all_prof_rules

        if progress_cb:
            progress_cb(f"Toplu Analiz ({idx}/{total_profiles}) [{pname}]: Başlatılıyor...", idx - 1, total_profiles)

        def _scoped_progress(msg, proc=0, est=0, _i=idx, _tot=total_profiles, _pn=pname):
            if progress_cb:
                progress_cb(f"Toplu Analiz ({_i}/{_tot}) [{_pn}]: {msg}", proc, est)

        try:
            prof_summary = analyzer_cls.analyze_profile_rules(
                shell=shell,
                current_device=readiness.matched_device,
                rules=prof_rules,
                progress_cb=_scoped_progress,
                cancel_check=cancel_check,
                profile_options=prof_opts,
                profile_name=pname,
            )
        except Exception as exc:
            _logger.warning("Toplu analizde '%s' profili hata verdi: %s", pname, exc)
            batch_summary["batch_failed_profiles"] += 1
            batch_summary["batch_profiles"].append({
                "profile_name": pname,
                "device": readiness.matched_device,
                "profile_options": prof_opts,
                "summary": None,
                "status": STATUS_FAILED,
                "error": str(exc),
                "readiness_label": readiness.status_label,
            })
            continue

        _stamp_profile_name_on_items(prof_summary, pname)
        _merge_profile_summary_into_batch(batch_summary, prof_summary)

        if prof_summary.get("cancelled"):
            p_status = STATUS_CANCELLED
            batch_summary["cancelled"] = True
        elif int(prof_summary.get("total_copy_count", 0) or 0) == 0:
            p_status = STATUS_UP_TO_DATE
        else:
            p_status = STATUS_ANALYZED

        batch_summary["batch_profiles"].append({
            "profile_name": pname,
            "device": readiness.matched_device,
            "profile_options": prof_opts,
            "summary": prof_summary,
            "status": p_status,
            "error": "",
            "readiness_label": readiness.status_label,
            "analyzed_rules": [get_rule_batch_key(r, i) for i, r in enumerate(prof_rules, start=1)],
        })
        if batch_summary["cancelled"]:
            break

    batch_summary["analysis_duration_ms"] = int((time.monotonic() - start_ts) * 1000)
    return batch_summary


def _build_filtered_profile_summary(raw_summary: Dict[str, Any], selected_tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Bir profilin yalnızca selected=True kalan görevleriyle güncellenmiş özet kopyasını üretir."""
    filtered = dict(raw_summary)
    filtered["tasks"] = list(selected_tasks)
    new_t = [t for t in selected_tasks if t.get("action") == "NEW"]
    upd_t = [t for t in selected_tasks if t.get("action") == "UPDATED"]
    del_t = [t for t in selected_tasks if t.get("action") == "DELETED"]

    filtered["new_count"] = len(new_t)
    filtered["new_bytes"] = sum(int(t.get("size_bytes", 0) or 0) for t in new_t)
    filtered["updated_count"] = len(upd_t)
    filtered["updated_bytes"] = sum(int(t.get("size_bytes", 0) or 0) for t in upd_t)
    filtered["deleted_count"] = len(del_t)
    filtered["deleted_bytes"] = sum(int(t.get("size_bytes", 0) or 0) for t in del_t)
    filtered["total_copy_count"] = len(selected_tasks)
    filtered["total_copy_bytes"] = sum(int(t.get("size_bytes", 0) or 0) for t in selected_tasks)

    t_dirs = []
    for t in selected_tasks:
        d = t.get("rule_target_dir") or t.get("dest_folder")
        if d and d not in t_dirs:
            t_dirs.append(d)
    filtered["target_dirs"] = t_dirs or list(raw_summary.get("target_dirs", []))
    return filtered


def prepare_batch_copy_queue(batch_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Birleşik toplu analiz özetinden yalnızca seçili görevi kalan profilleri kopyalama kuyruğuna, 0 dosyalıları Güncel (Atlandı) listesine ayırır."""
    jobs: List[BatchProfileCopyJob] = []
    pre_results: List[BatchProfileRunResult] = []
    all_target_paths: List[str] = []
    disk_space_pairs = []

    for entry in (batch_summary or {}).get("batch_profiles", []):
        pname = str(entry.get("profile_name") or "")
        status = str(entry.get("status") or STATUS_SKIPPED)
        raw_sum = entry.get("summary")

        if status == STATUS_SKIPPED:
            pre_results.append(BatchProfileRunResult(
                profile_name=pname,
                status=STATUS_SKIPPED,
                message=entry.get("error") or "Hazır olmadığı için atlandı",
            ))
            continue
        if status == STATUS_FAILED:
            pre_results.append(BatchProfileRunResult(
                profile_name=pname,
                status=STATUS_FAILED,
                message=f"Analiz hatası: {entry.get('error') or 'Bilinmeyen hata'}",
            ))
            continue
        if status == STATUS_CANCELLED:
            pre_results.append(BatchProfileRunResult(
                profile_name=pname,
                status=STATUS_CANCELLED,
                message="Analiz kullanıcı tarafından durduruldu",
            ))
            continue

        all_tasks = list((raw_sum or {}).get("tasks") or [])
        selected_tasks = [t for t in all_tasks if t.get("selected", True)]

        if not selected_tasks:
            msg = (
                "Kullanıcı tüm dosyaları hariç tuttu (Atlandı)"
                if all_tasks
                else "Güncel — kopyalanacak yeni/değişen dosya yok (Atlandı)"
            )
            pre_results.append(BatchProfileRunResult(
                profile_name=pname,
                status=STATUS_UP_TO_DATE,
                message=msg,
            ))
            continue

        filtered_sum = _build_filtered_profile_summary(raw_sum, selected_tasks)
        jobs.append(BatchProfileCopyJob(
            profile_name=pname,
            device=entry.get("device"),
            profile_options=dict(entry.get("profile_options") or {}),
            summary=filtered_sum,
            tasks=selected_tasks,
            total_copy_count=filtered_sum["total_copy_count"],
            total_copy_bytes=filtered_sum["total_copy_bytes"],
        ))
        for t in selected_tasks:
            tp = t.get("rule_target_dir") or t.get("dest_folder")
            if tp:
                all_target_paths.append(tp)
                if t.get("action") != "DELETED":
                    disk_space_pairs.append((tp, int(t.get("size_bytes", 0) or 0)))

    return {
        "jobs": jobs,
        "pre_results": pre_results,
        "wait_after_each": bool((batch_summary or {}).get("batch_wait_after_each", False)),
        "total_selected_files": sum(j.total_copy_count for j in jobs),
        "total_selected_bytes": sum(j.total_copy_bytes for j in jobs),
        "all_target_paths": all_target_paths,
        "disk_space_pairs": disk_space_pairs,
    }
