"""Faz 3 Analiz, Kopyalama USB Değişim Kilidi, Toplu Yedekleme, Şablon ve CLI izole regresyon testleri."""

import os
import tempfile
import types
import unittest
from unittest.mock import patch

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_batch_engine import (
    STATUS_READY,
    evaluate_profile_readiness,
    match_device_for_profile,
)
from ib_core.ib_cli_runner import run_profile_headless
from ib_core.ib_copy_engine import BackupCopyEngine
from ib_core.ib_template_engine import TemplateEngine
from ib_core.ib_usb_identity import build_usb_key, create_binding_from_identity
from ib_core.ib_usb_resolver import (
    USB_RULE_WRONG_USB_ON_DRIVE,
    prepare_profile_rules_for_analysis,
)
from ib_db.ib_database import BackupDatabase


def _usb_ident(letter="D", vendor="SanDisk", product="Extreme 55AE", serial="2504B7404885", label="USB-A", alias=""):
    """Testler için standart USB donanım kimliği sözlüğü üretir."""
    ukey, mode = build_usb_key(
        vendor=vendor, product=product, hardware_serial=serial, partition_number=1,
        volume_guid=f"\\\\?\\Volume{{00000000-0000-0000-0000-{serial[-12:].ljust(12, '0')}}}\\",
        volume_serial="2AF6D96F", total_bytes=128 * (1024 ** 3),
    )
    return {
        "usb_key": ukey,
        "alias": alias,
        "match_mode": mode,
        "hardware_serial": serial,
        "vendor": vendor,
        "product": product,
        "partition_number": 1,
        "volume_guid": f"\\\\?\\Volume{{00000000-0000-0000-0000-{serial[-12:].ljust(12, '0')}}}\\",
        "volume_serial": "2AF6D96F",
        "total_bytes": 128 * (1024 ** 3),
        "drive_letter": letter.upper(),
        "last_drive_letter": letter.upper(),
        "label": label,
        "last_label": label,
    }


def _snap(*idents):
    """Bağlı USB kimliklerinden standart snapshot haritası üretir."""
    return {
        "by_key": {i["usb_key"]: i for i in idents},
        "by_letter": {i["drive_letter"]: i for i in idents},
        "list": list(idents),
    }


class TestUsbTemplateAndAnalyzerPhase3(unittest.TestCase):
    """Faz 3.1 ve 3.2: Şablon {USB_NAME}/{USB_SERIAL} belirteçleri ve BackupAnalyzer USB doğrulaması testleri."""

    def test_template_engine_usb_tokens_and_python_vars(self):
        """Dinamik şablonda {USB_NAME}/{USB_SERIAL} ve Python kuralında usb_name/usb_serial çözümlenmeli."""
        ctx = TemplateEngine.build_context(
            file_name="rapor.pdf",
            size_bytes=2048,
            device="4TB Extreme (D:)",
            device_type="USB",
            usb_name="Mavi SanDisk",
            usb_serial="2504B7404885",
        )
        rendered = TemplateEngine.render_tokens("{USB_NAME}/{USB_SERIAL}/{CATEGORY}", ctx)
        self.assertEqual(rendered, os.path.join("Mavi SanDisk", "2504B7404885", "Belge"))

        compiled = TemplateEngine.compile_python_rule('result = f"{usb_name}/{usb_serial[-4:]}"')
        py_out, _ = TemplateEngine.run_python_rule(compiled, ctx)
        self.assertEqual(py_out, os.path.join("Mavi SanDisk", "4885"))

    def test_analyze_profile_rules_blocks_wrong_usb_and_stamps_usb_keys_and_template(self):
        """Yanlış USB engellenmeli; doğru USB dinamik çözümlenip görevlere expected_*_usb_key ve {USB_NAME} basılmalı."""
        with tempfile.TemporaryDirectory() as tmpdir:
            src_dir = os.path.join(tmpdir, "src_usb_folder")
            dst_dir = os.path.join(tmpdir, "dst_pc_folder")
            os.makedirs(src_dir)
            os.makedirs(dst_dir)
            with open(os.path.join(src_dir, "belge.txt"), "w", encoding="utf-8") as fh:
                fh.write("merhaba")
            with open(os.path.join(dst_dir, "eski_silinen.txt"), "w", encoding="utf-8") as fh:
                fh.write("silinecek")

            usb_a_orig = _usb_ident(letter="D", serial="2504B7404885", label="USB-A", alias="MaviDisk")
            usb_a_remapped = _usb_ident(letter="G", serial="2504B7404885", label="USB-A", alias="MaviDisk")
            usb_b_wrong = _usb_ident(letter="D", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")

            rule = {
                "rule_name": "Belgeler",
                "source_path": ["D:", "Belgeler"],
                "source_display": "D:\\Belgeler",
                "source_rel_path": "Belgeler",
                "target_dir": dst_dir,
                "include_mask": "*.*",
                "exclude_mask": "",
                "include_subfolders": True,
                "is_active": True,
                "source_usb_bindings": [create_binding_from_identity(usb_a_orig, alias="MaviDisk")],
                "target_usb_bindings": [],
            }

            # 1) D: üzerinde yanlış USB (USB-B) takılıyken analiz engellenmeli
            summary_wrong = BackupAnalyzer.analyze_profile_rules(
                shell=None,
                current_device={"name": "USB-A (D:)", "type": "USB"},
                rules=[rule],
                connected_usb_snapshot=_snap(usb_b_wrong),
            )
            self.assertEqual(summary_wrong["total_copy_count"], 0)
            self.assertEqual(len(summary_wrong.get("usb_blocked_rules", [])), 1)
            self.assertEqual(summary_wrong["usb_blocked_rules"][0]["status"], USB_RULE_WRONG_USB_ON_DRIVE)

            # 2) Doğru USB G: harfinde takılıyken dinamik çözümleme + {USB_NAME} + task USB damgası
            fake_folder = types.SimpleNamespace(Self=types.SimpleNamespace(Path=src_dir))
            with patch("ib_core.ib_backup_engine.MTPService.resolve_folder_object", return_value=fake_folder) as mock_res:
                summary_ok = BackupAnalyzer.analyze_profile_rules(
                    shell=None,
                    current_device={"name": "USB-A (G:)", "type": "USB"},
                    rules=[rule],
                    profile_options={
                        "template_mode": "tokens",
                        "template_pattern": "{USB_NAME}",
                        "versioning_enabled": True,
                        "version_protect_deleted": True,
                    },
                    connected_usb_snapshot=_snap(usb_a_remapped),
                )
            # resolve_folder_object G: harfiyle çağrılmış olmalı
            called_parts = mock_res.call_args[0][2]
            self.assertEqual(called_parts, ["G:", "Belgeler"])
            self.assertNotIn("usb_blocked_rules", summary_ok)

            new_tasks = [t for t in summary_ok["tasks"] if t["action"] == "NEW"]
            self.assertEqual(len(new_tasks), 1)
            self.assertEqual(new_tasks[0]["expected_source_usb_key"], usb_a_orig["usb_key"])
            self.assertTrue(new_tasks[0]["dest_folder"].endswith("MaviDisk"))

    def test_prepare_profile_rules_is_idempotent_for_multi_usb_all_mode(self):
        """Çoklu USB (all) ile çözümlenmiş kurallar ikinci kez çözümlendiğinde çift genişlememeli."""
        usb_a = _usb_ident(letter="D", serial="2504B7404885", label="USB-A")
        usb_b = _usb_ident(letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")
        rule = {
            "rule_name": "İkili",
            "source_path": ["C:", "Foto"],
            "target_dir": "D:\\Yedek\\Foto",
            "target_rel_path": "Yedek\\Foto",
            "target_usb_bindings": [create_binding_from_identity(usb_a), create_binding_from_identity(usb_b)],
            "multi_usb_mode": "all",
            "is_active": True,
        }
        snap = _snap(usb_a, usb_b)
        eff1, blk1 = prepare_profile_rules_for_analysis([rule], connected_snapshot=snap)
        self.assertEqual(blk1, [])
        self.assertEqual(len(eff1), 2)
        eff2, blk2 = prepare_profile_rules_for_analysis(eff1, connected_snapshot=snap)
        self.assertEqual(blk2, [])
        self.assertEqual(len(eff2), 2)


class TestCopyEngineBatchAndCliPhase3(unittest.TestCase):
    """Faz 3.3, 3.4 ve 3.5: Kopyalama USB değişim kilidi, Toplu Yedekleme ve CLI testleri."""

    def test_copy_engine_aborts_before_writing_when_usb_swapped_after_analysis(self):
        """Analiz sonrası USB-A çıkarılıp USB-B takıldıysa BackupCopyEngine tek dosya bile kopyalamadan FAILED dönmeli."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db = BackupDatabase(db_path=os.path.join(tmpdir, "copy.db"))
            src_dir = os.path.join(tmpdir, "src")
            dst_dir = os.path.join(tmpdir, "dst")
            os.makedirs(src_dir)
            os.makedirs(dst_dir)
            src_file = os.path.join(src_dir, "gizli.txt")
            with open(src_file, "w", encoding="utf-8") as fh:
                fh.write("veri")

            usb_a = _usb_ident(letter="D", serial="2504B7404885", label="USB-A")
            sid = db.start_backup_session("PROFILE", "TestProf", "USB-A", {"new_count": 1, "total_copy_bytes": 4}, "USB")
            tasks = [{
                "name": "gizli.txt",
                "action": "NEW",
                "size_bytes": 4,
                "source_type": "DISK",
                "source_folder_parts": [src_dir],
                "dest_folder": dst_dir,
                "rule_target_dir": "D:\\Yedek",
                "expected_target_usb_key": usb_a["usb_key"],
            }]

            with patch(
                "ib_core.ib_copy_engine.verify_task_usb_identities_live",
                return_value=(False, [{"reason": "USB_SWAPPED"}], "Hedef sürücüsünde (D:) USB değiştirilmiş."),
            ):
                res = BackupCopyEngine.run(
                    db=db, current_device={"name": "PC", "type": "DISK"},
                    tasks=tasks, session_id=sid, profile_name="TestProf",
                )

            self.assertEqual(res.status, "FAILED")
            self.assertEqual(res.copied_count, 0)
            self.assertIn("USB değiştirilmiş", res.error_message)
            self.assertFalse(os.path.exists(os.path.join(dst_dir, "gizli.txt")))

    def test_batch_engine_device_match_and_wrong_usb_lock_and_remapped_ready(self):
        """Toplu yedekleme device_usb_key ile eşleşmeli, yanlış USB'yi kilitlemeli ve harfi değişmiş doğru USB'yi Hazır göstermeli."""
        usb_a_orig = _usb_ident(letter="D", serial="2504B7404885", label="USB-A", alias="AnaDisk")
        usb_a_g = _usb_ident(letter="G", serial="2504B7404885", label="USB-A", alias="AnaDisk")
        usb_b_d = _usb_ident(letter="D", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")

        prof = {
            "name": "USB Profil",
            "device_name": "USB-A (D:)",
            "device_type": "USB",
            "device_usb_key": usb_a_orig["usb_key"],
            "rules": [{
                "rule_name": "İş",
                "source_path": ["D:", "İş"],
                "source_display": "D:\\İş",
                "source_rel_path": "İş",
                "target_dir": "C:\\Yedek\\Is",
                "is_active": True,
                "source_usb_bindings": [create_binding_from_identity(usb_a_orig, alias="AnaDisk")],
                "target_usb_bindings": [],
            }],
        }

        # Yanlış USB D: üzerinde takılı -> device_usb_key eşleşmemeli!
        dev_list_wrong = [
            {"name": "Local Disk (C:)", "path": "C:\\", "type": "DISK"},
            {"name": "USB-B (D:)", "path": "D:\\", "type": "USB", "usb_key": usb_b_d["usb_key"], "usb_identity": usb_b_d},
        ]
        self.assertIsNone(match_device_for_profile(prof, dev_list_wrong))

        # Doğru USB G: harfine geçmiş -> donanım anahtarından eşleşmeli ve Hazır olmalı!
        dev_list_g = [
            {"name": "Local Disk (C:)", "path": "C:\\", "type": "DISK"},
            {"name": "USB-A (G:)", "path": "G:\\", "type": "USB", "usb_key": usb_a_g["usb_key"], "usb_identity": usb_a_g},
        ]
        matched = match_device_for_profile(prof, dev_list_g)
        self.assertIsNotNone(matched)
        self.assertEqual(matched["path"], "G:\\")

        ready_ok = evaluate_profile_readiness(prof, dev_list_g, drive_check_fn=lambda p: True)
        self.assertTrue(ready_ok.ready)
        self.assertEqual(ready_ok.status_code, STATUS_READY)

        # Hedef USB kuralında D:'de yanlış USB takılıysa WRONG_USB ile kilitlenmeli
        tgt_prof = {
            "name": "PC->USB",
            "device_name": "Local Disk (C:)",
            "device_type": "DISK",
            "rules": [{
                "rule_name": "HedefUSB",
                "source_path": ["C:", "Projeler"],
                "source_display": "C:\\Projeler",
                "target_dir": "D:\\Yedek\\Projeler",
                "target_rel_path": "Yedek\\Projeler",
                "is_active": True,
                "source_usb_bindings": [],
                "target_usb_bindings": [create_binding_from_identity(usb_a_orig, alias="AnaDisk")],
            }],
        }
        ready_wrong = evaluate_profile_readiness(tgt_prof, dev_list_wrong, drive_check_fn=lambda p: True)
        self.assertFalse(ready_wrong.ready)
        self.assertEqual(ready_wrong.status_code, "WRONG_USB")
        self.assertIn("Yanlış USB", ready_wrong.status_label)

    def test_cli_runner_rejects_wrong_usb_with_exit_code_1(self):
        """CLI --run-profile yanlış USB takılıyken dosya kopyalamadan çıkış kodu 1 ile sonlanmalı."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "cli.db")
            db = BackupDatabase(db_path=db_path)
            usb_a = _usb_ident(letter="D", serial="2504B7404885", label="USB-A", alias="AnaDisk")
            usb_b = _usb_ident(letter="D", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")
            db.save_profile(
                profile_name="CLI_USB",
                rules=[{
                    "rule_name": "HedefUSB",
                    "source_path": ["C:", "Projeler"],
                    "target_dir": "D:\\Yedek",
                    "target_usb_bindings": [create_binding_from_identity(usb_a, alias="AnaDisk")],
                }],
                device_name="Local Disk (C:)",
                device_type="DISK",
            )

            with patch("ib_core.ib_cli_runner.scan_connected_usb_identities", return_value=_snap(usb_b)):
                rc = run_profile_headless("CLI_USB", db_path=db_path, dry_run=False, acquire_lock=False)
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
