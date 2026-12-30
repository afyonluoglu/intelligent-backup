"""Komut satırı (--run-profile) zamanlanmış yedekleme ve tek örnekli GUI başlatıcı modülü."""

import argparse
import sys
from typing import Any, List, Optional

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_copy_engine import BackupCopyEngine
from ib_db.ib_database import BackupDatabase
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService, com_shell
from ib_core.ib_safety_utils import (
    SingleInstanceLock,
    check_disk_space_for_tasks,
    cleanup_session_preview_dir,
    is_circular_backup_path,
)
from ib_core.ib_usb_identity import scan_connected_usb_identities
from ib_core.ib_usb_resolver import collect_session_target_usb_info, match_device_by_usb_key, prepare_profile_rules_for_analysis
from ib_ui.explorer.ib_theme import __version__
from ib_core.ib_version_manager import VersionManager

_logger = get_logger("ib_cli_runner")


def parse_cli_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Komut satırı argümanlarını (--run-profile, --dry-run, --db, --version, --reset-menu-mode, --first-run) ayrıştırır."""
    parser = argparse.ArgumentParser(prog="intelligent_backup_main.py")
    parser.add_argument("--run-profile", dest="run_profile", default="", help="Belirtilen yedekleme profilini arayüzsüz çalıştırır.")
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", help="Yalnızca analiz yapar, dosya kopyalamaz.")
    parser.add_argument("--db", dest="db_path", default=None, help="Opsiyonel SQLite veritabanı yolu.")
    parser.add_argument("--version", action="store_true", help="Uygulama sürüm numarasını gösterir.")
    parser.add_argument("--reset-menu-mode", dest="reset_menu_mode", action="store_true", help="Aktif kullanım modunu Gelişmiş Kullanım'a sıfırlar.")
    parser.add_argument("--first-run", dest="force_first_run", action="store_true", help="İlk açılış Kullanım Modu Seçimi penceresini test amacıyla zorla açar.")
    return parser.parse_args(argv)


def reset_menu_mode_in_db(db_path: Optional[str] = None) -> None:
    """Acil kurtarma için veritabanındaki aktif kullanım modunu Gelişmiş Kullanım olarak sıfırlar."""
    from ib_core.ib_menu_manager import MODE_ADVANCED, SETTING_ACTIVE_MENU_MODE
    db = BackupDatabase(db_path=db_path)
    db.set_setting(SETTING_ACTIVE_MENU_MODE, MODE_ADVANCED)
    _logger.info("CLI: Aktif kullanım modu --reset-menu-mode ile Gelişmiş Kullanım'a sıfırlandı.")


def _resolve_rule_source_path_for_check(rule):
    """Döngüsel yedekleme kontrolü için kural kaynak yolundan gerçek yerel sürücü yolunu çözümler."""
    src_parts = rule.get("source_path") or []
    if isinstance(src_parts, str):
        src_parts = [p.strip() for p in src_parts.replace("/", "\\").split("\\") if p.strip()]
    resolved = MTPService.resolve_local_dir_from_parts(src_parts) if src_parts else None
    if resolved:
        return resolved
    if src_parts:
        drv = MTPService.extract_drive_letter(src_parts[0])
        if drv:
            import os
            return os.path.normpath(os.path.join(f"{drv}:\\", *src_parts[1:]))
    return rule.get("source_display") or "\\".join(src_parts)


def run_profile_headless(profile_name: str, db_path: Optional[str] = None, dry_run: bool = False, acquire_lock: bool = True) -> int:
    """Belirtilen yedekleme profilini GUI açmadan analiz eder ve (dry_run değilse) BackupCopyEngine ile kopyalar."""
    instance_lock = SingleInstanceLock() if acquire_lock else None
    if instance_lock is not None and not instance_lock.acquire():
        _logger.error("CLI: Uygulama zaten çalışıyor; eşzamanlı çakışmayı önlemek için profil çalıştırılmadı.")
        return 2
    try:
        return _run_profile_headless_locked(profile_name, db_path=db_path, dry_run=dry_run)
    finally:
        if instance_lock is not None:
            instance_lock.release()


def _resolve_cli_device(prof: dict) -> Optional[dict]:
    """Profildeki USB donanım anahtarına veya cihaz adına/tipine göre bağlı sürücüleri tarayıp gerçek cihazı çözümler."""
    dev_name = str(prof.get("device_name", "") or "").strip()
    dev_type = str(prof.get("device_type", "MTP") or "MTP").strip()
    dev_usb_key = str(prof.get("device_usb_key", "") or "").strip()
    fallback = {"name": dev_name, "type": dev_type, "path": ""}
    try:
        available = MTPService.get_available_drives() or []
    except Exception as err:
        _logger.warning("CLI: Bağlı cihazlar taranamadı: %s", err)
        return None if dev_usb_key else fallback
    if dev_usb_key:
        return match_device_by_usb_key(prof, available)
    for drv in available:
        if dev_name and str(drv.get("name", "")).strip().lower() == dev_name.lower():
            return dict(drv)
    if dev_name:
        for drv in available:
            if dev_name.lower() in str(drv.get("name", "")).strip().lower():
                return dict(drv)
    return fallback


def _parse_cli_int_option(opts: dict, key: str, default: int, lo: int, hi: int) -> int:
    """Profil seçeneklerinden tam sayı değeri (0 dahil) güvenli aralıkta ayrıştırır."""
    raw = opts.get(key)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except (TypeError, ValueError):
        return default


def _run_profile_headless_locked(profile_name: str, db_path: Optional[str] = None, dry_run: bool = False) -> int:
    """Tek örnek kilidi altında belirtilen profili analiz eder ve çalıştırır."""
    db = BackupDatabase(db_path=db_path)
    prof = db.get_profile_by_name(profile_name)
    if not prof:
        _logger.error("CLI: Profil bulunamadı: %s", profile_name)
        return 1

    rules = [r for r in (prof.get("rules") or []) if r.get("is_active", True)]
    if not rules:
        _logger.warning("CLI: '%s' profilinde aktif kural yok.", prof["name"])
        return 0

    has_usb_rules = any(r.get("source_usb_bindings") or r.get("target_usb_bindings") for r in rules)
    connected_usb_snap = scan_connected_usb_identities(fresh=True) if has_usb_rules else None
    effective_rules, blocked_rules = prepare_profile_rules_for_analysis(
        rules, connected_snapshot=connected_usb_snap
    )
    if blocked_rules:
        for br in blocked_rules:
            _logger.error("CLI: USB doğrulaması engellendi (%s): %s", br.get("rule_name", ""), br.get("message", ""))
        return 1

    device = _resolve_cli_device(prof)
    if device is None:
        _logger.error("CLI: '%s' profilinin beklediği USB cihazı takılı değil veya farklı USB takılı.", prof["name"])
        return 1

    for rule in effective_rules:
        src_check = _resolve_rule_source_path_for_check(rule)
        tgt_dir = rule.get("target_dir", "")
        if is_circular_backup_path(src_check, tgt_dir):
            _logger.error("CLI: Döngüsel yedekleme engellendi: %s -> %s", src_check, tgt_dir)
            return 1
        if tgt_dir and not VersionManager.check_target_drive_online(tgt_dir):
            _logger.error("CLI: Hedef sürücü takılı değil: %s", tgt_dir)
            return 1

    with com_shell() as shell:
        summary = BackupAnalyzer.analyze_profile_rules(
            shell=shell, current_device=device, rules=effective_rules,
            profile_options=prof.get("options", {}), profile_name=prof["name"],
            connected_usb_snapshot=connected_usb_snap,
        )

    unresolved = summary.get("unresolved_sources") or []
    if unresolved:
        _logger.error("CLI: Kaynak klasör(ler) bulunamadı veya cihaz bağlı değil: %s", unresolved)
        return 1

    tasks = list(summary.get("tasks") or [])
    _logger.info("CLI: '%s' analizi tamamlandı — %d görev (%s).", prof["name"], len(tasks), MTPService.format_file_size(summary.get("total_copy_bytes", 0)))
    if dry_run or not tasks:
        return 0

    low_drives = check_disk_space_for_tasks([
        (t.get("dest_folder") or t.get("rule_target_dir"), int(t.get("size_bytes", 0) or 0))
        for t in tasks if t.get("action") != "DELETED"
    ])
    if low_drives:
        _logger.error("CLI: Yetersiz disk alanı: %s", low_drives)
        return 1

    usb_info = collect_session_target_usb_info(tasks, db=db)
    sid = db.start_backup_session(
        session_type="PROFILE", profile_name=prof["name"],
        device_name=device["name"], summary_stats=summary, device_type=device["type"],
        target_usb_info=usb_info,
    )
    opts = prof.get("options", {}) if isinstance(prof.get("options"), dict) else {}
    res = BackupCopyEngine.run(
        db=db, current_device=device, tasks=tasks, session_id=sid,
        profile_name=prof["name"], profile_options=opts,
        retry_count=_parse_cli_int_option(opts, "retry_count", 2, 0, 10),
        retry_delay_sec=_parse_cli_int_option(opts, "retry_delay_sec", 2, 1, 30),
    )
    _logger.info("CLI: '%s' tamamlandı — durum=%s, kopyalanan=%d, hatalı=%d", prof["name"], res.status, res.copied_count, res.failed_count)
    return 0 if res.status == "COMPLETED" and res.failed_count == 0 else 1


def launch_application(app_cls: Any, argv: Optional[List[str]] = None) -> int:
    """Argümanlara göre UI'sız 'convert' modunu, zamanlanmış yedekleme modunu veya GUI uygulamasını başlatır."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] == "convert":
        from ib_core.ib_converter_cli import run_convert_cli

        return run_convert_cli(raw_argv[1:])

    args = parse_cli_args(raw_argv)
    if args.version:
        print(f"Intelligent Backup v{__version__}")
        return 0
    if args.run_profile:
        return run_profile_headless(args.run_profile, db_path=args.db_path, dry_run=args.dry_run)
    if args.reset_menu_mode:
        reset_menu_mode_in_db(db_path=args.db_path)

    instance_lock = SingleInstanceLock()
    if not instance_lock.acquire():
        from tkinter import messagebox
        import customtkinter as ctk

        warn_root = ctk.CTk()
        warn_root.withdraw()
        messagebox.showwarning(
            "Uygulama Zaten Açık",
            "Intelligent Backup zaten çalışıyor.\nAynı veritabanı üzerinde eşzamanlı çakışmayı önlemek için ikinci örnek başlatılmadı.",
        )
        warn_root.destroy()
        return 0

    try:
        app = app_cls(force_first_run=True) if args.force_first_run else app_cls()
        app.mainloop()
    finally:
        cleanup_session_preview_dir()
        instance_lock.release()
    return 0
