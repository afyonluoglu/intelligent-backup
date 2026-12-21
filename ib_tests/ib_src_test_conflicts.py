"""Maske, dosya türü çipi ve hedef türü arasındaki çelişki önleme mekanizmasının izole test paketi."""

import io
import os
import tempfile
import unittest
from unittest.mock import patch

import customtkinter as ctk

from ib_core.ib_src_mask_parser import adapt_mask_for_type_group, detect_mask_type_conflict
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, is_benign_ctk_after_error
from ib_ui.search.ib_src_dialog import AdvancedSearchDialog


class TestMaskTypeConflictPrevention(unittest.TestCase):
    """Maske-tür çelişkisi algılama, çip otomatik düzeltme ve arama öncesi onay akışı testleri."""

    def test_detect_mask_type_conflict_cases(self):
        """Çelişen uzantı/hedef kombinasyonlarını yakalayıp isim tabanlı ve uyumlu maskelere izin verdiğini doğrular."""
        self.assertEqual(detect_mask_type_conflict("*.docx", "code")["kind"], "mask_ext")
        self.assertEqual(detect_mask_type_conflict("*.docx; *.pdf", "code")["kind"], "mask_ext")
        self.assertEqual(detect_mask_type_conflict("*.docx AND *rapor*", "code")["kind"], "mask_ext")
        self.assertEqual(detect_mask_type_conflict("readme.md", "code")["kind"], "mask_ext")
        self.assertEqual(detect_mask_type_conflict("*.*", "folder", target_kind="files")["kind"], "folder_target")
        self.assertEqual(detect_mask_type_conflict("*.docx", "folder", target_kind="folders")["kind"], "folder_ext")
        self.assertEqual(
            detect_mask_type_conflict("*.*", "code", target_kind="folders")["kind"],
            "file_group_folders_target",
        )

        self.assertIsNone(detect_mask_type_conflict("*.py", "code"))
        self.assertIsNone(detect_mask_type_conflict("*.py; *.docx", "code"))
        self.assertIsNone(detect_mask_type_conflict("*test*", "code"))
        self.assertIsNone(detect_mask_type_conflict("rapor", "code"))
        self.assertIsNone(detect_mask_type_conflict("v2.1", "code"))
        self.assertIsNone(detect_mask_type_conflict("NOT *.docx", "code"))
        self.assertIsNone(detect_mask_type_conflict("*.py AND NOT *test*", "code"))
        self.assertIsNone(detect_mask_type_conflict("*.docx", "document"))
        self.assertIsNone(detect_mask_type_conflict("*.docx", "all"))
        self.assertIsNone(detect_mask_type_conflict(r".*\.docx$", "code", use_regex=True))

    def test_adapt_mask_for_type_group_preserves_name_parts(self):
        """Karma maskelerde çelişen uzantı uyarlanırken isim kısmının ve NOT dışlamalarının korunduğunu doğrular."""
        self.assertEqual(adapt_mask_for_type_group("*.docx", "code"), "*.*")
        self.assertEqual(adapt_mask_for_type_group("t*.docx", "code"), "t*.*")
        self.assertEqual(adapt_mask_for_type_group("*rapor*.pdf", "code"), "*rapor*.*")
        self.assertEqual(adapt_mask_for_type_group("readme.md", "code"), "readme.*")
        self.assertEqual(adapt_mask_for_type_group("t*.docx", "folder"), "t*")
        self.assertEqual(adapt_mask_for_type_group("*.docx", "folder"), "*.*")
        self.assertEqual(adapt_mask_for_type_group("*.docx; *.pdf", "code"), "*.*")
        self.assertEqual(adapt_mask_for_type_group("t*.docx; t*.pdf", "code"), "t*.*")
        self.assertEqual(adapt_mask_for_type_group("t*.docx; a*.pdf", "code"), "t*.*; a*.*")
        self.assertEqual(adapt_mask_for_type_group("*.docx AND *rapor*", "code"), "*rapor*")
        self.assertEqual(adapt_mask_for_type_group("t*.docx AND NOT *.tmp", "code"), "t*.* AND NOT *.tmp")
        self.assertEqual(
            adapt_mask_for_type_group("(t*.docx OR a*.pdf) AND NOT *.tmp", "code"),
            "(t*.* OR a*.*) AND NOT *.tmp",
        )
        self.assertEqual(adapt_mask_for_type_group("t*.docx", "document"), "t*.docx")

    def test_chip_selection_auto_resets_conflicting_mask_and_preserves_name_mask(self):
        """Tür çipi seçildiğinde çelişen uzantı maskesinin sıfırlandığını, isim/uyumlu maskenin korunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = create_test_ctk_root(withdraw=True)
            dlg = None
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "conflict_chip.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel

                fp.mask_var.set("*.docx")
                fp.select_type_group("code")
                self.assertEqual(fp.mask_var.get(), "*.*")
                notice = dlg.size_limit_banner_lbl.cget("text")
                self.assertIn("*.docx", notice)
                self.assertIn("*.*", notice)
                dlg.update_idletasks()
                self.assertEqual(dlg.size_limit_banner.winfo_manager(), "pack")
                self.assertEqual(dlg.size_limit_details_btn.winfo_manager(), "")

                fp.select_type_group("all")
                fp.mask_var.set("t*.docx")
                fp.select_type_group("code")
                self.assertEqual(fp.mask_var.get(), "t*.*")
                self.assertIn("t*.*", dlg.size_limit_banner_lbl.cget("text"))

                fp.mask_var.set("t*.docx")
                fp.select_type_group("folder")
                self.assertEqual(fp.mask_var.get(), "t*")
                self.assertEqual(fp.target_kind_var.get(), "Yalnızca Klasörler")
                fp.select_type_group("all")
                self.assertEqual(fp.target_kind_var.get(), "Yalnızca Dosyalar")

                fp.mask_var.set("*test*")
                fp.select_type_group("document")
                self.assertEqual(fp.mask_var.get(), "*test*")

                fp.mask_var.set("*.py")
                fp.select_type_group("code")
                self.assertEqual(fp.mask_var.get(), "*.py")

                fp.select_type_group("folder")
                self.assertEqual(fp.mask_var.get(), "*.*")
                self.assertEqual(fp.target_kind_var.get(), "Yalnızca Klasörler")
                fp.select_type_group("all")
                self.assertEqual(fp.target_kind_var.get(), "Yalnızca Dosyalar")

                dlg.on_close()
                dlg = None
            finally:
                if dlg is not None:
                    dlg.on_close()
                destroy_tk_root(root)

    def test_pre_search_conflict_dialog_yes_no_cancel(self):
        """Sonradan oluşturulan çelişkide arama öncesi Evet/Hayır/İptal seçeneklerinin doğru işlediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = create_test_ctk_root(withdraw=True)
            dlg = None
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "conflict_dialog.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel
                fp.select_type_group("code")
                fp.mask_var.set("*.docx")
                cfg, err = fp.build_search_config()
                self.assertEqual(err, "")

                with patch("ib_ui.search.ib_src_dialog.messagebox.askyesnocancel", return_value=None) as mock_cancel:
                    self.assertIsNone(dlg._resolve_pre_search_conflict(cfg))
                mock_cancel.assert_called_once()
                self.assertEqual(fp.mask_var.get(), "*.docx")
                self.assertEqual(fp.active_type_group, "code")

                with patch("ib_ui.search.ib_src_dialog.messagebox.askyesnocancel", return_value=True):
                    res_yes = dlg._resolve_pre_search_conflict(cfg)
                self.assertIsNotNone(res_yes)
                self.assertEqual(res_yes.include_mask, "*.*")
                self.assertEqual(res_yes.file_type_group, "code")

                fp.mask_var.set("*.docx")
                cfg2, _ = fp.build_search_config()
                with patch("ib_ui.search.ib_src_dialog.messagebox.askyesnocancel", return_value=False):
                    res_no = dlg._resolve_pre_search_conflict(cfg2)
                self.assertIsNotNone(res_no)
                self.assertEqual(res_no.include_mask, "*.docx")
                self.assertEqual(res_no.file_type_group, "all")

                fp.select_type_group("code")
                fp.mask_var.set("t*.docx")
                cfg3, _ = fp.build_search_config()
                with patch("ib_ui.search.ib_src_dialog.messagebox.askyesnocancel", return_value=True) as mock_smart:
                    res_smart = dlg._resolve_pre_search_conflict(cfg3)
                self.assertIsNotNone(res_smart)
                self.assertEqual(res_smart.include_mask, "t*.*")
                self.assertIn("'t*.*'", mock_smart.call_args[0][1])

                dlg.on_close()
                dlg = None
            finally:
                if dlg is not None:
                    dlg.on_close()
                destroy_tk_root(root)

    def test_tk_bgerror_filter_ignores_benign_and_preserves_real_errors(self):
        """Seçici bgerror filtresinin zararsız CTk after gürültüsünü bastırıp gerçek hataları stderr'a yazmaya devam ettiğini doğrular."""
        self.assertTrue(is_benign_ctk_after_error('invalid command name "123456_windows_set_titlebar_icon"'))
        self.assertTrue(
            is_benign_ctk_after_error('invalid command name "987654_revert_withdraw_after_windows_set_titlebar_color"')
        )
        self.assertTrue(is_benign_ctk_after_error('invalid command name "111222check_dpi_scaling"'))
        self.assertFalse(is_benign_ctk_after_error('invalid command name "gercek_olmayan_komut"'))
        self.assertFalse(is_benign_ctk_after_error("AttributeError: 'NoneType' object has no attribute 'foo'"))

        root = create_test_ctk_root(withdraw=True)
        try:
            with patch("sys.stderr", new_callable=io.StringIO) as buf_benign:
                root.tk.eval('bgerror {invalid command name "123456_windows_set_titlebar_icon"}')
            self.assertEqual(len(root._ignored_ctk_after_errors), 1)
            self.assertEqual(root._real_bg_errors, [])
            self.assertEqual(buf_benign.getvalue(), "")

            with patch("sys.stderr", new_callable=io.StringIO) as buf_real:
                root.tk.eval('bgerror {invalid command name "gercek_hata_komutu"}')
            self.assertEqual(len(root._real_bg_errors), 1)
            self.assertIn("gercek_hata_komutu", buf_real.getvalue())

            root.after(5000, lambda: None)
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
