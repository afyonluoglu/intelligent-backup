"""Ortak Tür -> Uzantı -> A-Z Ad sıralama algoritması ve Gelişmiş Arama sonuç tablosu testleri."""

import os
import unittest
import customtkinter as ctk

from ib_core.ib_format_utils import sort_items_by_type_and_extension
from ib_core.ib_src_engine import SearchResultItem
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.search.ib_src_results_panel import SearchResultsPanel


class TestSharedTypeSorting(unittest.TestCase):
    """Ortak tür/uzantı/harf sıralaması ve SearchResultsPanel entegrasyonu testleri."""

    def test_shared_sort_items_by_type_and_extension_asc_and_desc(self):
        """Ortak sıralama fonksiyonunun artan ve azalan yönde tür -> uzantı -> A-Z ad sırasını koruduğunu doğrular."""
        sample_items = [
            {"name": "arial.ttf", "type": "Dosya", "is_folder": False},
            {"name": "hava.py", "type": "Dosya", "is_folder": False},
            {"name": "help.html", "type": "Dosya", "is_folder": False},
            {"name": "qwen.py", "type": "Dosya", "is_folder": False},
            {"name": "Eksik.xlsx", "type": "Belge", "is_folder": False},
            {"name": "double.md", "type": "Belge", "is_folder": False},
            {"name": "Rusca.docx", "type": "Belge", "is_folder": False},
            {"name": "md_tut.pdf", "type": "Belge", "is_folder": False},
            {"name": "md_tut.md", "type": "Belge", "is_folder": False},
            {"name": "app.v2", "type": "Klasör", "is_folder": True},
            {"name": "alpha", "type": "Klasör", "is_folder": True},
        ]

        asc_items = list(sample_items)
        sort_items_by_type_and_extension(
            asc_items,
            get_type=lambda x: x["type"],
            get_name=lambda x: x["name"],
            get_is_folder=lambda x: x["is_folder"],
            reverse=False,
        )
        self.assertEqual(
            [x["name"] for x in asc_items],
            [
                "Rusca.docx", "double.md", "md_tut.md", "md_tut.pdf", "Eksik.xlsx",
                "help.html", "hava.py", "qwen.py", "arial.ttf",
                "alpha", "app.v2",
            ],
        )

        desc_items = list(sample_items)
        sort_items_by_type_and_extension(
            desc_items,
            get_type=lambda x: x["type"],
            get_name=lambda x: x["name"],
            get_is_folder=lambda x: x["is_folder"],
            reverse=True,
        )
        self.assertEqual(
            [x["name"] for x in desc_items],
            [
                "alpha", "app.v2",
                "arial.ttf", "hava.py", "qwen.py", "help.html",
                "Eksik.xlsx", "md_tut.pdf", "double.md", "md_tut.md", "Rusca.docx",
            ],
        )

    def test_search_results_panel_sorts_type_by_extension_and_az_name(self):
        """Gelişmiş Arama sonuç tablosunda Tür başlığına tıklanınca uzantıların gruplanıp A-Z sıralandığını doğrular."""
        root = ctk.CTk()
        root.withdraw()
        try:
            panel = SearchResultsPanel(
                root,
                app=None,
                on_feed_listbox=lambda: None,
                on_go_location=lambda: None,
                on_copy_paths=lambda: None,
            )
            raw_specs = [
                ("arial.ttf", "Dosya", False),
                ("hava.py", "Dosya", False),
                ("help.html", "Dosya", False),
                ("qwen.py", "Dosya", False),
                ("Eksik.xlsx", "Belge", False),
                ("double.md", "Belge", False),
                ("Rusca.docx", "Belge", False),
                ("md_tut.pdf", "Belge", False),
                ("md_tut.md", "Belge", False),
                ("app.v2", "Klasör", True),
                ("alpha", "Klasör", True),
            ]
            search_items = [
                SearchResultItem(
                    name=name,
                    full_path=os.path.join("C:\\Temp", name),
                    parent_dir="C:\\Temp",
                    rel_dir=".\\",
                    rel_path=name,
                    is_folder=is_dir,
                    file_type=ftype,
                    size_bytes=0 if is_dir else 100,
                    size_display="-" if is_dir else "100 B",
                    mtime_ts=1700000000.0,
                    date_display="01.01.2026 12:00",
                    ext="" if is_dir else os.path.splitext(name)[1].lower(),
                )
                for name, ftype, is_dir in raw_specs
            ]
            panel.add_results_batch(search_items)

            panel.sort_by_column("type")
            asc_names = [it.name for it in panel.get_all_items()]
            self.assertEqual(
                asc_names,
                [
                    "Rusca.docx", "double.md", "md_tut.md", "md_tut.pdf", "Eksik.xlsx",
                    "help.html", "hava.py", "qwen.py", "arial.ttf",
                    "alpha", "app.v2",
                ],
            )

            panel.sort_by_column("type")
            desc_names = [it.name for it in panel.get_all_items()]
            self.assertEqual(
                desc_names,
                [
                    "alpha", "app.v2",
                    "arial.ttf", "hava.py", "qwen.py", "help.html",
                    "Eksik.xlsx", "md_tut.pdf", "double.md", "md_tut.md", "Rusca.docx",
                ],
            )
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
