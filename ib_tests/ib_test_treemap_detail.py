"""İnteraktif TreeMap kutusu detay penceresi (Faz 1) için izole regresyon testleri."""

import os
import tempfile
import tkinter as tk
import types
import unittest
from unittest.mock import patch

from ib_core.ib_properties_scanner import PropertiesScanner
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.reports.ib_properties_charts import PropertiesChartRenderer
from ib_ui.reports.ib_treemap_detail_actions import (
    build_exclude_mask_for_row,
    export_rows_to_csv,
    format_sim_status,
    resolve_folder_local_path,
)
from ib_ui.reports.ib_treemap_detail_dialog import (
    TreeMapDetailDialog,
    build_extension_filter_options,
    compute_folder_recursive_totals,
    extract_treemap_box_files,
    filter_and_sort_box_files,
    summarize_box_records,
)
from ib_ui.reports.ib_treemap_detail_views import (
    EXT_COLUMNS_SPEC,
    FOLDER_COLUMNS_SPEC,
    VIEW_EXTENSIONS,
    VIEW_FILES,
    VIEW_FOLDERS,
    group_records_by_extension,
    group_records_by_folder,
    sort_extension_groups,
    sort_folder_groups,
    summarize_selected_view_rows,
)


def _scan_sample_tree(tmpdir):
    """İç içe klasörlerden oluşan geçici bir dizin ağacı kurar ve PropertiesScanner ile tarar."""
    files = {
        "root.bin": 300,
        os.path.join("src", "core", "a.py"): 1024,
        os.path.join("src", "core", "b.log"): 512,
        os.path.join("src", "ui", "c.py"): 2048,
        os.path.join("docs", "readme.md"): 400,
    }
    for rel, size in files.items():
        full = os.path.join(tmpdir, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(b"x" * size)

    stats = PropertiesScanner.create_empty_stats()
    PropertiesScanner.scan_local_dir(tmpdir, stats)
    return stats


class TestTreeMapDetailLogic(unittest.TestCase):
    """Saf dosya çıkarma, klasör toplam boyutu, filtreleme, sıralama ve KPI testleri."""

    def test_scanner_and_extract_box_files_with_recursive_folder_totals(self):
        """Tarama kayıtlarından seçili kutu dosyalarının ve özyinelemeli klasör toplamlarının doğru üretildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            stats = _scan_sample_tree(tmpdir)
            self.assertEqual(len(stats["scanned_files"]), 5)
            self.assertFalse(stats["scanned_files_truncated"])

            src_node = {
                "label": "src",
                "bytes": stats["subfolders_map"]["src"]["bytes"],
                "files": stats["subfolders_map"]["src"]["files"],
                "total_bytes": stats["bytes"],
                "pct": stats["subfolders_map"]["src"]["bytes"] / stats["bytes"] * 100.0,
                "is_other": False,
                "top_sub_names": {"src"},
            }
            src_records = extract_treemap_box_files(stats, src_node)
            self.assertEqual(len(src_records), 3)
            by_name = {r["name"]: r for r in src_records}
            # src\core toplamı: 1024 + 512 = 1536 bayt
            self.assertEqual(by_name["a.py"]["folder"], "src\\core")
            self.assertEqual(by_name["a.py"]["folder_bytes"], 1536)
            self.assertIn("src\\core (", by_name["a.py"]["folder_display"])
            self.assertEqual(by_name["c.py"]["folder_bytes"], 2048)

            # "Kök / Diğer Öğeler": top_sub_names={"src"} dışındaki root.bin ve docs\readme.md
            other_node = {
                "label": "Kök / Diğer Öğeler",
                "bytes": stats["bytes"] - src_node["bytes"],
                "files": 2,
                "total_bytes": stats["bytes"],
                "pct": 0.0,
                "is_other": True,
                "top_sub_names": {"src"},
            }
            other_records = extract_treemap_box_files(stats, other_node)
            self.assertEqual({r["name"] for r in other_records}, {"root.bin", "readme.md"})
            root_rec = next(r for r in other_records if r["name"] == "root.bin")
            self.assertEqual(root_rec["folder"], "(Kök)")
            self.assertEqual(root_rec["folder_bytes"], 300)

    def test_compute_folder_recursive_totals_accumulates_ancestors(self):
        """Alt klasör boyutlarının tüm üst klasörlere eksiksiz eklendiğini doğrular."""
        totals = compute_folder_recursive_totals([
            ("a\\b\\c", 100),
            ("a\\b", 50),
            ("a\\d", 200),
            ("", 25),
        ])
        self.assertEqual(totals[""], 25)
        self.assertEqual(totals["a\\b\\c"], 100)
        self.assertEqual(totals["a\\b"], 150)
        self.assertEqual(totals["a\\d"], 200)
        self.assertEqual(totals["a"], 350)

    def test_filter_sort_extensions_and_summary(self):
        """Arama (alt metin & glob), uzantı filtresi, sütun sıralaması ve KPI özet hesaplarını doğrular."""
        records = [
            {
                "name": "alpha.py",
                "folder": "src\\core",
                "folder_bytes": 1500,
                "folder_display": "src\\core (1.5 KB)",
                "rel_path": "src\\core\\alpha.py",
                "full_path": "",
                "ext": ".py",
                "size_bytes": 1000,
                "box_pct": 25.0,
                "date": "2026-12-01 10:00",
            },
            {
                "name": "beta.log",
                "folder": "src\\core",
                "folder_bytes": 1500,
                "folder_display": "src\\core (1.5 KB)",
                "rel_path": "src\\core\\beta.log",
                "full_path": "",
                "ext": ".log",
                "size_bytes": 500,
                "box_pct": 12.5,
                "date": "2026-12-05 12:00",
            },
            {
                "name": "gamma.py",
                "folder": "src\\ui",
                "folder_bytes": 2500,
                "folder_display": "src\\ui (2.4 KB)",
                "rel_path": "src\\ui\\gamma.py",
                "full_path": "",
                "ext": ".py",
                "size_bytes": 2500,
                "box_pct": 62.5,
                "date": "2026-12-03 08:00",
            },
        ]

        ext_vals, ext_map = build_extension_filter_options(records)
        self.assertEqual(ext_vals[0], "Tümü")
        self.assertEqual(ext_map[ext_vals[1]], ".py")
        self.assertEqual(ext_map[ext_vals[2]], ".log")

        by_glob = filter_and_sort_box_files(records, query="*.py", sort_col="size_bytes", sort_reverse=True)
        self.assertEqual([r["name"] for r in by_glob], ["gamma.py", "alpha.py"])

        by_text = filter_and_sort_box_files(records, query="core beta")
        self.assertEqual([r["name"] for r in by_text], ["beta.log"])

        by_ext = filter_and_sort_box_files(records, ext_filter=".log")
        self.assertEqual([r["name"] for r in by_ext], ["beta.log"])

        by_name_asc = filter_and_sort_box_files(records, sort_col="name", sort_reverse=False)
        self.assertEqual([r["name"] for r in by_name_asc], ["alpha.py", "beta.log", "gamma.py"])

        by_date_desc = filter_and_sort_box_files(records, sort_col="date", sort_reverse=True)
        self.assertEqual([r["name"] for r in by_date_desc], ["beta.log", "gamma.py", "alpha.py"])

        summary = summarize_box_records(records, by_glob, [records[2]])
        self.assertEqual(summary["total_files"], 3)
        self.assertEqual(summary["total_bytes"], 4000)
        self.assertEqual(summary["top_ext"], ".py")
        self.assertEqual(summary["top_ext_bytes"], 3500)
        self.assertEqual(summary["filtered_files"], 2)
        self.assertEqual(summary["selected_files"], 1)
        self.assertAlmostEqual(summary["selected_pct"], 62.5)


class TestTreeMapClickAndDialogUI(unittest.TestCase):
    """draw_treemap tek tıklama bağlantısı ve TreeMapDetailDialog CTk arayüz testleri."""

    def test_draw_treemap_binds_single_click_callback(self):
        """draw_treemap ile çizilen kutulara <Button-1> olayının bağlandığını ve doğru node_info döndüğünü doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                stats = _scan_sample_tree(tmpdir)
                canvas = tk.Canvas(root, width=600, height=320)
                canvas.pack()
                root.update_idletasks()

                clicked = []
                captured_callbacks = {}
                orig_tag_bind = canvas.tag_bind

                def _spy_tag_bind(tag, sequence=None, func=None, add=None):
                    if sequence == "<Button-1>" and func is not None:
                        captured_callbacks[tag] = func
                    return orig_tag_bind(tag, sequence, func, add)

                with unittest.mock.patch.object(canvas, "tag_bind", side_effect=_spy_tag_bind):
                    PropertiesChartRenderer.draw_treemap(
                        canvas, stats, click_cb=lambda info: clicked.append(info)
                    )
                self.assertIn("tm_0", captured_callbacks)
                captured_callbacks["tm_0"](None)
                self.assertEqual(len(clicked), 1)
                self.assertEqual(clicked[0]["label"], "src")
                self.assertFalse(clicked[0]["is_other"])
        finally:
            destroy_tk_root(root)

    def test_detail_dialog_populates_sorts_filters_and_updates_kpis(self):
        """TreeMapDetailDialog penceresinin tabloyu sıralı doldurduğunu, klasör toplamını gösterdiğini ve canlı filtrelediğini doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                stats = _scan_sample_tree(tmpdir)
                src_node = {
                    "label": "src",
                    "bytes": stats["subfolders_map"]["src"]["bytes"],
                    "files": stats["subfolders_map"]["src"]["files"],
                    "total_bytes": stats["bytes"],
                    "pct": stats["subfolders_map"]["src"]["bytes"] / stats["bytes"] * 100.0,
                    "is_other": False,
                    "top_sub_names": {"src"},
                }
                dlg = TreeMapDetailDialog(root, src_node, stats)
                root.update_idletasks()

                rows = dlg.tree.get_children()
                self.assertEqual(len(rows), 3)
                first_vals = dlg.tree.item(rows[0], "values")
                self.assertEqual(first_vals[0], "c.py")
                self.assertIn("src\\ui (", first_vals[1])

                # Sıralamayı Boyut artan yap -> en küçük dosya (b.log) üste gelmeli.
                dlg.sort_by_column("size_bytes")
                rows_asc = dlg.tree.get_children()
                self.assertEqual(dlg.tree.item(rows_asc[0], "values")[0], "b.log")

                # Canlı arama uygula.
                dlg.search_entry.insert(0, "core")
                dlg._refresh_table()
                rows_filt = dlg.tree.get_children()
                self.assertEqual(len(rows_filt), 2)
                self.assertIn("2 dosya", dlg.kpi_filtered_lbl.cget("text"))

                # Filtreyi temizle -> 3 dosya geri gelmeli.
                dlg.clear_filters()
                self.assertEqual(len(dlg.tree.get_children()), 3)
                dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_detail_dialog_view_switching_and_drill_down(self):
        """Görünüm geçişi (Alt Klasörler / Uzantılar) ve çift tıklamayla Dosyalar görünümüne inişi doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                stats = _scan_sample_tree(tmpdir)
                src_node = {
                    "label": "src",
                    "bytes": stats["subfolders_map"]["src"]["bytes"],
                    "files": stats["subfolders_map"]["src"]["files"],
                    "total_bytes": stats["bytes"],
                    "pct": stats["subfolders_map"]["src"]["bytes"] / stats["bytes"] * 100.0,
                    "is_other": False,
                    "top_sub_names": {"src"},
                }
                dlg = TreeMapDetailDialog(root, src_node, stats)
                root.update_idletasks()

                # Alt Klasörlere Göre geçiş
                dlg.view_mode_seg.set(VIEW_FOLDERS)
                dlg._on_view_mode_changed(VIEW_FOLDERS)
                self.assertEqual(
                    tuple(dlg.tree["columns"]), tuple(c[0] for c in FOLDER_COLUMNS_SPEC)
                )
                folder_rows = {
                    dlg.tree.item(rid, "values")[0]: (rid, dlg.tree.item(rid, "values"))
                    for rid in dlg.tree.get_children()
                }
                self.assertIn("src", folder_rows)
                self.assertIn("src\\core", folder_rows)
                self.assertEqual(folder_rows["src"][1][1], "3")

                # src\core satırına çift tıklayarak dosyalara in (drill-down)
                dlg.tree.selection_set(folder_rows["src\\core"][0])
                dlg._on_tree_double_click()
                self.assertEqual(dlg.view_mode, VIEW_FILES)
                self.assertEqual(len(dlg.tree.get_children()), 2)

                # Filtreyi temizle ve Uzantılara Göre geç
                dlg.clear_filters()
                dlg.view_mode_seg.set(VIEW_EXTENSIONS)
                dlg._on_view_mode_changed(VIEW_EXTENSIONS)
                self.assertEqual(
                    tuple(dlg.tree["columns"]), tuple(c[0] for c in EXT_COLUMNS_SPEC)
                )
                ext_rows = {
                    dlg.tree.item(rid, "values")[0]: (rid, dlg.tree.item(rid, "values"))
                    for rid in dlg.tree.get_children()
                }
                self.assertIn(".py", ext_rows)
                self.assertIn(".log", ext_rows)

                # .log satırına çift tıklayarak dosyalara in (uzantı filtresiyle)
                dlg.tree.selection_set(ext_rows[".log"][0])
                dlg._on_tree_double_click()
                self.assertEqual(dlg.view_mode, VIEW_FILES)
                self.assertEqual(len(dlg.tree.get_children()), 1)
                self.assertEqual(dlg.tree.item(dlg.tree.get_children()[0], "values")[0], "b.log")
                dlg.destroy()
        finally:
            destroy_tk_root(root)


class TestTreeMapDetailViewsLogic(unittest.TestCase):
    """Alt klasör/uzantı gruplama, sıralama ve mükerrer sayım korumalı seçim özeti testleri."""

    def test_folder_grouping_sorting_and_deduped_selection(self):
        """group_records_by_folder ve summarize_selected_view_rows üst+alt klasör mükerrer sayımını önler."""
        records = [
            {"name": "a.py", "folder": "src\\core", "ext": ".py", "size_bytes": 1000},
            {"name": "b.log", "folder": "src\\core", "ext": ".log", "size_bytes": 500},
            {"name": "c.py", "folder": "src\\ui", "ext": ".py", "size_bytes": 2000},
            {"name": "r.bin", "folder": "(Kök)", "ext": ".bin", "size_bytes": 300},
        ]
        groups = group_records_by_folder(records, box_total_bytes=3800)
        by_folder = {g["folder"]: g for g in groups}
        self.assertEqual(by_folder["src"]["file_count"], 3)
        self.assertEqual(by_folder["src"]["direct_count"], 0)
        self.assertEqual(by_folder["src"]["size_bytes"], 3500)
        self.assertEqual(by_folder["src"]["top_ext"], ".py")
        self.assertEqual(by_folder["src\\core"]["direct_count"], 2)
        self.assertEqual(by_folder["(Kök)"]["size_bytes"], 300)

        # Klasör araması doğrudan eşleşen klasörü döndürmeli
        core_only = group_records_by_folder(records, box_total_bytes=3800, query="core")
        self.assertEqual([g["folder"] for g in core_only], ["src\\core"])

        sorted_by_cnt = sort_folder_groups(groups, sort_col="file_count", sort_reverse=True)
        self.assertEqual(sorted_by_cnt[0]["folder"], "src")

        # Hem 'src' hem 'src\core' seçilirse toplam 3500 bayt (5000 değil!) olmalı
        cnt, total_b, pct = summarize_selected_view_rows(
            VIEW_FOLDERS, [by_folder["src"], by_folder["src\\core"]], denom_bytes=3800
        )
        self.assertEqual(cnt, 3)
        self.assertEqual(total_b, 3500)
        self.assertAlmostEqual(pct, 3500 / 3800 * 100.0)

    def test_extension_grouping_and_sorting(self):
        """group_records_by_extension ve sort_extension_groups metriklerini doğrular."""
        records = [
            {"name": "a.py", "folder": "src", "ext": ".py", "size_bytes": 1000},
            {"name": "c.py", "folder": "src", "ext": ".py", "size_bytes": 3000},
            {"name": "b.log", "folder": "src", "ext": ".log", "size_bytes": 500},
        ]
        groups = group_records_by_extension(records, box_total_bytes=4500)
        by_ext = {g["ext"]: g for g in groups}
        self.assertEqual(by_ext[".py"]["file_count"], 2)
        self.assertEqual(by_ext[".py"]["avg_bytes"], 2000)
        self.assertEqual(by_ext[".py"]["max_file_name"], "c.py")
        self.assertIn("c.py (", by_ext[".py"]["max_file"])

        sorted_ext = sort_extension_groups(groups, sort_col="max_file", sort_reverse=True)
        self.assertEqual([g["ext"] for g in sorted_ext], [".py", ".log"])

        cnt, tot_b, _pct = summarize_selected_view_rows(
            VIEW_EXTENSIONS, [by_ext[".py"], by_ext[".log"]], denom_bytes=4500
        )
        self.assertEqual(cnt, 3)
        self.assertEqual(tot_b, 4500)


class TestTreeMapDetailActionsLogic(unittest.TestCase):
    """Faz 3 saf aksiyon, maske, yerel klasör çözümleme ve CSV dışa aktarım testleri."""

    def test_format_sim_status_and_exclude_mask(self):
        """Yedekleme durum rozeti ve görünüm bazlı hariç tutma maskesi üretimini doğrular."""
        self.assertEqual(format_sim_status(True), "✅ Dahil")
        self.assertEqual(format_sim_status(False), "⛔ Hariç")
        self.assertEqual(format_sim_status(None), "-")

        self.assertEqual(build_exclude_mask_for_row(VIEW_FOLDERS, {"folder": "src\\cache"}), "src\\cache\\*")
        self.assertEqual(build_exclude_mask_for_row(VIEW_FOLDERS, {"folder": "(Kök)"}), "")
        self.assertEqual(build_exclude_mask_for_row(VIEW_EXTENSIONS, {"ext": ".tmp"}), "*.tmp")
        self.assertEqual(build_exclude_mask_for_row(VIEW_EXTENSIONS, {"ext": "(uzantısız)"}), "")
        self.assertEqual(build_exclude_mask_for_row(VIEW_FILES, {"ext": ".log", "name": "a.log"}), "*.log")
        self.assertEqual(build_exclude_mask_for_row(VIEW_FILES, {"ext": "(uzantısız)", "name": "Makefile"}), "Makefile")

    def test_resolve_folder_local_path_for_direct_and_parent_folders(self):
        """Doğrudan dosya içeren ve yalnızca alt klasörü olan klasörlerde yerel yolun doğru çözüldüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            nested = os.path.join(tmpdir, "src", "core", "a.py")
            os.makedirs(os.path.dirname(nested), exist_ok=True)
            with open(nested, "wb") as fh:
                fh.write(b"abc")
            records = [{"folder": "src\\core", "full_path": nested}]
            self.assertEqual(
                os.path.normpath(resolve_folder_local_path(records, "src\\core")),
                os.path.normpath(os.path.join(tmpdir, "src", "core")),
            )
            self.assertEqual(
                os.path.normpath(resolve_folder_local_path(records, "src")),
                os.path.normpath(os.path.join(tmpdir, "src")),
            )
            self.assertEqual(resolve_folder_local_path(records, "missing"), "")

    def test_export_rows_to_csv_all_views_and_formula_sanitization(self):
        """3 görünüm için UTF-8 BOM, ';' ayırıcı ve formül enjeksiyonu korumalı CSV üretimini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            file_csv = os.path.join(tmpdir, "files.csv")
            cnt = export_rows_to_csv(
                file_csv,
                VIEW_FILES,
                [{
                    "name": "=CMD()",
                    "folder": "src",
                    "folder_bytes": 100,
                    "ext": ".py",
                    "size_bytes": 100,
                    "box_pct": 100.0,
                    "date": "2026-12-20 12:00",
                    "sim_status": "✅ Dahil",
                    "full_path": "C:\\demo\\a.py",
                }],
            )
            self.assertEqual(cnt, 1)
            with open(file_csv, "rb") as raw:
                self.assertTrue(raw.read().startswith(b"\xef\xbb\xbf"))
            with open(file_csv, "r", encoding="utf-8-sig") as txt:
                content = txt.read()
            self.assertIn("Dosya Adı;Klasör;Klasör Toplam Boyutu", content)
            self.assertIn("'=CMD()", content)

            fld_csv = os.path.join(tmpdir, "folders.csv")
            self.assertEqual(
                export_rows_to_csv(fld_csv, VIEW_FOLDERS, [{
                    "folder": "src", "file_count": 2, "direct_count": 1,
                    "size_bytes": 500, "box_pct": 50.0, "top_ext": ".py",
                }]),
                1,
            )
            ext_csv = os.path.join(tmpdir, "exts.csv")
            self.assertEqual(
                export_rows_to_csv(ext_csv, VIEW_EXTENSIONS, [{
                    "ext": ".py", "file_count": 2, "size_bytes": 500,
                    "avg_bytes": 250, "box_pct": 50.0, "max_file": "a.py (300 B)",
                }]),
                1,
            )

    def test_detail_dialog_double_click_right_click_and_csv_export(self):
        """Dosya çift tıkla açma, sağ tık menüsü, Yedekleme sütunu ve CSV aktarımını CTk penceresinde doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                stats = _scan_sample_tree(tmpdir)
                src_node = {
                    "label": "src",
                    "bytes": stats["subfolders_map"]["src"]["bytes"],
                    "files": stats["subfolders_map"]["src"]["files"],
                    "total_bytes": stats["bytes"],
                    "pct": stats["subfolders_map"]["src"]["bytes"] / stats["bytes"] * 100.0,
                    "is_other": False,
                    "top_sub_names": {"src"},
                }
                dlg = TreeMapDetailDialog(root, src_node, stats)
                root.update_idletasks()

                rows = dlg.tree.get_children()
                self.assertEqual(len(rows), 3)
                # 7. sütun (Yedekleme) mevcut olmalı.
                self.assertEqual(len(dlg.tree.item(rows[0], "values")), 7)

                # Çift tık: önce yerleşik editör denenmeli, False dönerse OS açma çağrılmalı.
                dlg.tree.selection_set(rows[0])
                with patch(
                    "ib_ui.reports.ib_treemap_detail_actions.open_local_item_in_builtin_editor",
                    return_value=False,
                ) as mock_builtin, patch(
                    "ib_ui.reports.ib_treemap_detail_actions.open_local_file_with_os",
                    return_value=True,
                ) as mock_os:
                    dlg._on_tree_double_click()
                    mock_builtin.assert_called_once()
                    mock_os.assert_called_once()

                # Sağ tık menüsü öğelerini doğrula.
                fake_event = types.SimpleNamespace(y=10, x_root=100, y_root=100)
                with patch.object(dlg.tree, "identify_row", return_value=rows[0]), patch.object(
                    tk.Menu, "tk_popup"
                ) as mock_popup:
                    dlg._on_tree_right_click(fake_event)
                    mock_popup.assert_called_once()
                menu = dlg._context_menu
                self.assertIsNotNone(menu)
                labels = [
                    menu.entrycget(i, "label")
                    for i in range((menu.index("end") or 0) + 1)
                    if menu.type(i) == "command"
                ]
                self.assertTrue(any("Aç" in lbl for lbl in labels))
                self.assertTrue(any("Ana Pencerede Konuma Git" in lbl for lbl in labels))
                self.assertTrue(any("Windows Gezgini" in lbl for lbl in labels))
                self.assertTrue(any("Tam Yolu Kopyala" in lbl for lbl in labels))
                self.assertTrue(any("CSV" in lbl for lbl in labels))

                # CSV Dışa Aktar akışını doğrula.
                out_csv = os.path.join(tmpdir, "export.csv")
                with patch(
                    "ib_ui.reports.ib_treemap_detail_actions.filedialog.asksaveasfilename",
                    return_value=out_csv,
                ):
                    ok = dlg._export_current_view_csv(only_selected=False)
                self.assertTrue(ok)
                self.assertTrue(os.path.isfile(out_csv))
                self.assertIn("CSV kaydedildi", dlg.footer_info_lbl.cget("text"))
                dlg.destroy()
        finally:
            destroy_tk_root(root)
