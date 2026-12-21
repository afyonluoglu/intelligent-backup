"""Ana ekran sağ dosya listesi tablosunda sütun sıralamasının filtreleme sırasında korunmasını doğrulayan izole testler."""

import tkinter as tk
from tkinter import ttk
import unittest
from unittest import mock

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin


class _DummySortFilterApp(MobileExplorerBrowserMixin, MobileExplorerActionsMixin):
    """Disk, veritabanı ve COM bağlantısı olmadan sağ tablo sıralama ve filtrelemeyi sınayan sahte ana ekran."""

    def __init__(self, root):
        """Sahte ana ekranın ağaç/liste Treeview bileşenlerini, filtre değişkenini ve sıralama durum alanlarını başlatır."""
        self.root = root
        self.current_items_data = {}
        self.current_folder_all_items = []
        self.sort_col_key = None
        self.sort_reverse = False
        self.file_filter_var = tk.StringVar(value="")
        self.folder_tree = ttk.Treeview(root)
        self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
        for cid, lbl in (("#0", "İsim"), ("type", "Tür"), ("size", "Boyut"), ("date", "Tarih")):
            self.file_list.heading(cid, text=lbl)

    def update_selected_count_label(self):
        """Mixin çağrıları için seçili öğe sayacı güncellemesini no-op olarak karşılar."""
        pass


class TestFileListSortWithFilter(unittest.TestCase):
    """Ana ekran sağ tabloda aktif sütun sıralamasının filtre uygulandığında ve temizlendiğinde korunduğunu doğrular."""

    def _build_sample_items(self):
        """Farklı tür, boyut ve tarih değerlerine sahip örnek dosya kayıtları listesi üretir."""
        return [
            {"name": "alpha_report.py", "type": "Dosya", "size": "1 KB", "size_bytes": 1000, "date": "2026-01-01 10:00", "is_folder": False, "icon_key": "python"},
            {"name": "beta_report.py", "type": "Dosya", "size": "5 KB", "size_bytes": 5000, "date": "2026-03-01 10:00", "is_folder": False, "icon_key": "python"},
            {"name": "gamma_notes.txt", "type": "Belge", "size": "3 KB", "size_bytes": 3000, "date": "2026-02-01 10:00", "is_folder": False, "icon_key": "file"},
            {"name": "zeta_report.md", "type": "Belge", "size": "2 KB", "size_bytes": 2000, "date": "2026-04-01 10:00", "is_folder": False, "icon_key": "markdown"},
            {"name": "delta_report.py", "type": "Dosya", "size": "9 KB", "size_bytes": 9000, "date": "2025-12-01 10:00", "is_folder": False, "icon_key": "python"},
        ]

    def test_filter_preserves_active_size_and_date_sort(self):
        """Boyut ve Tarih sütunlarına göre sıralıyken filtre uygulanınca ve temizlenince sıralamanın bozulmadığını doğrular."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app = _DummySortFilterApp(root)
                app.current_folder_all_items = self._build_sample_items()
                app._render_file_list_items()

                app.sort_file_list_by_column("size")
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["delta_report.py", "beta_report.py", "gamma_notes.txt", "zeta_report.md", "alpha_report.py"],
                )

                app.file_filter_var.set("report")
                app.apply_file_list_filter()
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["delta_report.py", "beta_report.py", "zeta_report.md", "alpha_report.py"],
                )
                self.assertIn("▼", str(app.file_list.heading("size", "text")))

                app.sort_file_list_by_column("size")
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["alpha_report.py", "zeta_report.md", "beta_report.py", "delta_report.py"],
                )
                self.assertIn("▲", str(app.file_list.heading("size", "text")))

                app.clear_file_list_filter()
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["alpha_report.py", "zeta_report.md", "gamma_notes.txt", "beta_report.py", "delta_report.py"],
                )

                app.sort_file_list_by_column("date")
                app.file_filter_var.set("*.py")
                app.apply_file_list_filter()
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["beta_report.py", "alpha_report.py", "delta_report.py"],
                )
        finally:
            destroy_tk_root(root)

    def test_filter_preserves_type_sort(self):
        """Tür sütununa göre sıralıyken filtre uygulandığında tür+uzantı+ad sırasının korunduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app = _DummySortFilterApp(root)
                app.current_folder_all_items = self._build_sample_items()
                app._render_file_list_items()

                app.sort_file_list_by_column("type")
                app.file_filter_var.set("report")
                app.apply_file_list_filter()
                self.assertEqual(
                    [app.current_items_data[r]["name"] for r in app.file_list.get_children()],
                    ["zeta_report.md", "alpha_report.py", "beta_report.py", "delta_report.py"],
                )
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
