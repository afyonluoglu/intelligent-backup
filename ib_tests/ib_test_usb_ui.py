"""Faz 4 ProfileDialog USB yakalama, UsbBindingDialog, MultiUsbSelectDialog ve ana ekran USB koruması izole UI testleri."""

import os
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch
import customtkinter as ctk

from ib_core.ib_usb_identity import build_usb_key, create_binding_from_identity
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import cancel_tk_after_jobs, destroy_tk_root, install_tk_bgerror_filter
from ib_ui.dialogs.ib_profile_dialog import ProfileDialog
from ib_ui.dialogs.ib_usb_binding_dialog import MultiUsbSelectDialog, UsbBindingDialog
from ib_ui.explorer.ib_usb_actions_mixin import MobileExplorerUsbMixin


def _fake_usb(letter="D", vendor="SanDisk", product="Extreme 55AE", serial="2504B7404885", label="USB-A", alias=""):
    """UI testleri için standart sahte USB donanım kimliği sözlüğü üretir."""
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
    """Sahte USB kimliklerinden snapshot sözlüğü üretir."""
    return {
        "by_key": {i["usb_key"]: i for i in idents},
        "by_letter": {i["drive_letter"]: i for i in idents},
        "list": list(idents),
    }


class TestUsbUiPhase4(unittest.TestCase):
    """Faz 4 arayüz bileşenleri için tamamen izole (gizli CTk root + mock) regresyon testleri."""

    @classmethod
    def setUpClass(cls):
        """Test sınıfı için gizli bir CustomTkinter kök penceresi oluşturur."""
        cls.root = ctk.CTk()
        cls.root.withdraw()
        install_tk_bgerror_filter(cls.root)

    @classmethod
    def tearDownClass(cls):
        """Test sınıfı tamamlandığında gizli kök penceresini güvenle kapatır."""
        destroy_tk_root(cls.root)

    def tearDown(self):
        """Her test sonrasında paylaşımlı gizli kök penceredeki bekleyen after görevlerini temizler."""
        cancel_tk_after_jobs(self.root)

    def test_profile_dialog_auto_captures_usb_and_warns_multi_source_deleted_risk(self):
        """ProfileDialog USB yolundan donanım kimliğini otomatik yakalamalı ve çoklu kaynak USB + silme koruması uyarısını göstermeli."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db = BackupDatabase(db_path=os.path.join(tmpdir, "ui.db"))
            usb_a = _fake_usb(letter="D", serial="2504B7404885", label="USB-A")
            usb_b = _fake_usb(letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")
            self.root.device_list = [
                {"name": "Local Disk (C:)", "path": "C:\\", "type": "DISK"},
                {"name": "USB-A (D:)", "path": "D:\\", "type": "USB", "usb_key": usb_a["usb_key"], "usb_identity": usb_a},
            ]
            self.root.drive_var = ctk.StringVar(value="[USB] USB-A (D:)")

            def _fake_get_id(path_or_ltr, fresh=False):
                s = str(path_or_ltr or "").upper()
                return usb_a if s.startswith("D") else None

            with patch("ib_ui.dialogs.ib_profile_usb_mixin.get_drive_usb_identity", side_effect=_fake_get_id):
                dlg = ProfileDialog(self.root, db=db, initial_source_parts=["D:", "Belgeler"], initial_target_dir="C:\\Yedek")
                try:
                    self.assertEqual(len(dlg._form_source_usb_bindings), 1)
                    self.assertEqual(dlg._form_source_usb_bindings[0]["usb_key"], usb_a["usb_key"])
                    self.assertIn("🔒 Kaynak USB", dlg.source_usb_status_lbl.cget("text"))

                    rule = dlg.read_rule_from_inputs(require_name=False)
                    self.assertEqual(len(rule["source_usb_bindings"]), 1)
                    self.assertEqual(rule["source_rel_path"], "Belgeler")
                    self.assertEqual(dlg._format_rule_usb_badge(rule), "🔒 K:1 USB")

                    # 2 kaynak USB + silinen dosya koruması (şablonda {USB_NAME} yok) -> uyarı sormalı
                    rule["source_usb_bindings"].append(create_binding_from_identity(usb_b))
                    dlg.rules = [rule]
                    with patch("ib_ui.dialogs.ib_profile_usb_mixin.messagebox.askyesno", return_value=False) as mock_warn:
                        ok_risky = dlg._confirm_multi_source_usb_deleted_risk({
                            "versioning_enabled": True,
                            "version_protect_deleted": True,
                            "template_mode": "off",
                        })
                        self.assertFalse(ok_risky)
                        mock_warn.assert_called_once()

                    # Şablonda {USB_NAME} varsa uyarı sormadan geçmeli
                    with patch("ib_ui.dialogs.ib_profile_usb_mixin.messagebox.askyesno") as mock_warn2:
                        ok_safe = dlg._confirm_multi_source_usb_deleted_risk({
                            "versioning_enabled": True,
                            "version_protect_deleted": True,
                            "template_mode": "tokens",
                            "template_pattern": "{USB_NAME}\\{REL_PATH}",
                        })
                        self.assertTrue(ok_safe)
                        mock_warn2.assert_not_called()
                finally:
                    dlg.destroy()

    def test_usb_binding_dialog_adds_second_usb_and_applies_policy(self):
        """UsbBindingDialog ikinci USB'yi ekleyip çoklu USB politikasını 'all' olarak döndürmeli."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db = BackupDatabase(db_path=os.path.join(tmpdir, "bind.db"))
            usb_a = _fake_usb(letter="D", serial="2504B7404885", label="USB-A")
            usb_b = _fake_usb(letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")
            captured = {}

            with patch("ib_ui.dialogs.ib_usb_binding_dialog.scan_connected_usb_identities", return_value=_snap(usb_a, usb_b)):
                dlg = UsbBindingDialog(
                    self.root, db=db, side="target",
                    bindings=[create_binding_from_identity(usb_a, alias="AnaDisk")],
                    rel_path="Yedek\\Belgeler", multi_usb_mode="ask",
                    on_applied_callback=lambda res: captured.update(res),
                )
                try:
                    conn_rows = dlg.connected_tree.get_children()
                    self.assertEqual(len(conn_rows), 2)
                    dlg.connected_tree.selection_set(conn_rows[1])
                    dlg.add_selected_connected_usb()
                    self.assertEqual(len(dlg.bindings), 2)
                    dlg.multi_mode_var.set("all")
                    dlg._apply_and_close()
                finally:
                    if dlg.winfo_exists():
                        dlg.destroy()

            self.assertEqual(len(captured.get("bindings", [])), 2)
            self.assertEqual(captured.get("multi_usb_mode"), "all")

    def test_multi_usb_select_dialog_returns_checked_keys(self):
        """MultiUsbSelectDialog işaretli USB anahtarlarını döndürmeli."""
        usb_a = _fake_usb(letter="D", serial="2504B7404885", label="USB-A")
        usb_b = _fake_usb(letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B")
        dlg = MultiUsbSelectDialog(self.root, rule_name="Foto", side_label="Hedef", candidates=[usb_a, usb_b])
        try:
            dlg._vars[0][0].set(False)
            dlg._confirm()
            self.assertEqual(dlg.selected_keys, [usb_b["usb_key"]])
        finally:
            if dlg.winfo_exists():
                dlg.destroy()

    def test_explorer_usb_mixin_blocks_wrong_usb_and_prompts_multi_usb(self):
        """MobileExplorerUsbMixin yanlış USB'yi engellemeli, çoklu USB'de seçim sormalı ve swap yakalamalı."""
        usb_a = _fake_usb(letter="D", serial="2504B7404885", label="USB-A", alias="Disk1")
        usb_b = _fake_usb(letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B", alias="Disk2")
        usb_c = _fake_usb(letter="D", vendor="Toshiba", product="TM", serial="TOSH77778888", label="USB-C")

        class _DummyExplorer(MobileExplorerUsbMixin):
            def __init__(self):
                self.analyze_btn = MagicMock()
                self.status_text = ""

            def set_status_text(self, txt):
                self.status_text = txt

            def ensure_target_drives_online(self, paths):
                return True

        app = _DummyExplorer()
        prof = {
            "name": "USB_Test",
            "rules": [{
                "rule_name": "Belgeler",
                "source_path": ["C:", "Belgeler"],
                "source_display": "C:\\Belgeler",
                "target_dir": "D:\\Yedek",
                "target_rel_path": "Yedek",
                "is_active": True,
                "source_usb_bindings": [],
                "target_usb_bindings": [
                    create_binding_from_identity(usb_a, alias="Disk1"),
                    create_binding_from_identity(usb_b, alias="Disk2"),
                ],
                "multi_usb_mode": "ask",
            }],
        }

        # Yanlış USB (USB-C) D: üzerinde takılı -> engellenmeli
        with patch("ib_ui.explorer.ib_usb_actions_mixin.scan_connected_usb_identities", return_value=_snap(usb_c)), \
             patch("ib_ui.explorer.ib_usb_actions_mixin.messagebox.showwarning") as mock_w:
            ok, _tgts, _notes = app._evaluate_profile_usb_for_selection(prof, show_warning=True)
            self.assertFalse(ok)
            mock_w.assert_called_once()

        # İki tanıtılmış USB aynı anda takılı -> seçim diyaloğu çağrılıp yalnızca Disk2 çözümlenmeli
        with patch("ib_ui.explorer.ib_usb_actions_mixin.scan_connected_usb_identities", return_value=_snap(usb_a, usb_b)), \
             patch.object(app, "_prompt_multi_usb_selection", return_value=[usb_b["usb_key"]]) as mock_prompt:
            prepared = app._prepare_profile_rules_for_ui_analysis(prof)
            self.assertIsNotNone(prepared)
            resolved_rules, _snap_out = prepared
            mock_prompt.assert_called_once()
            self.assertEqual(len(resolved_rules), 1)
            self.assertEqual(resolved_rules[0]["target_dir"], "F:\\Yedek")

        # Kopyalama öncesi canlı USB değişim yakalama
        with patch(
            "ib_ui.explorer.ib_usb_actions_mixin.verify_task_usb_identities_live",
            return_value=(False, [{"reason": "USB_SWAPPED"}], "USB değiştirilmiş."),
        ), patch("ib_ui.explorer.ib_usb_actions_mixin.messagebox.showwarning") as mock_swap_warn:
            self.assertFalse(app._verify_copy_tasks_usb_live_ui([{"expected_target_usb_key": usb_a["usb_key"]}]))
            mock_swap_warn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
