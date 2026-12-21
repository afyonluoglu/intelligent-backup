"""Gelişmiş Arama (Faz 1) modülleri için izole birim ve entegrasyon test paketi."""

from datetime import datetime, timedelta
import os
import queue
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch
import zipfile

from ib_core.ib_src_content import extract_docx_paragraphs, extract_docx_text

from ib_core.ib_src_engine import (
    AdvancedSearchEngine,
    SearchConfig,
    SearchResultItem,
    compute_relative_date_range,
    get_local_non_mtp_drives,
    is_valid_local_search_dir,
)
from ib_core.ib_src_mask_parser import (
    MAX_RECENT_MASKS,
    CompiledMaskExpression,
    MaskMatcher,
    MaskSyntaxError,
    normalize_turkish_text,
    validate_mask_expression,
)
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root, install_tk_bgerror_filter
from ib_db.ib_src_db import MAX_FREQUENT_FOLDERS
from ib_ui.search.ib_src_feed_bridge import (
    feed_results_to_main_listbox,
    is_active_search_feed_tab,
    refresh_search_feed_tab,
)


class TestMaskParser(unittest.TestCase):
    """Mantıksal maske ifadeleri, Türkçe duyarsızlık ve Regex doğrulama testleri."""

    def test_max_recent_masks_constant(self):
        """MAX_RECENT_MASKS sabitinin 15 olduğunu doğrular."""
        self.assertEqual(MAX_RECENT_MASKS, 15)

    def test_boolean_and_or_not_with_parentheses(self):
        """AND, OR, NOT ve parantezli mantıksal maskelerin doğru değerlendirildiğini test eder."""
        expr = CompiledMaskExpression("(*.py OR *.md) AND NOT *test*")
        self.assertTrue(expr.matches("ib_database.py"))
        self.assertTrue(expr.matches("README.md"))
        self.assertFalse(expr.matches("ib_src_test_suite.py"))
        self.assertFalse(expr.matches("notes.txt"))

    def test_semicolon_backward_compatibility(self):
        """Klasik noktalı virgül ve virgül ayırıcılarının OR olarak çalıştığını doğrular."""
        expr = CompiledMaskExpression("*.py; *.json, *.md")
        self.assertTrue(expr.matches("app.py"))
        self.assertTrue(expr.matches("cfg.json"))
        self.assertFalse(expr.matches("photo.jpg"))

    def test_turkish_diacritic_insensitive(self):
        """Türkçe karakter duyarsız modda ş/ğ/ı/ö/ü/ç dönüşümünü doğrular."""
        self.assertEqual(normalize_turkish_text("Çalışma_Öğrenci_Şablon_İzin"), "calisma_ogrenci_sablon_izin")
        expr = CompiledMaskExpression("*ogrenci*sablon*", turkish_insensitive=True)
        self.assertTrue(expr.matches("Öğrenci_Şablon_2026.pdf"))

    def test_regex_and_syntax_validation(self):
        """Regex eşleşmesini ve hatalı parantez/regex sözdizimi uyarılarını test eder."""
        expr = CompiledMaskExpression(r"^rapor_202[56]\.pdf$", use_regex=True)
        self.assertTrue(expr.matches("rapor_2026.pdf"))
        self.assertFalse(expr.matches("rapor_2024.pdf"))

        ok_paren, err_paren = validate_mask_expression("(*.py OR *.md")
        self.assertFalse(ok_paren)
        self.assertIn("parantez", err_paren.lower())

        ok_rx, err_rx = validate_mask_expression("[unclosed", use_regex=True)
        self.assertFalse(ok_rx)
        self.assertIn("regex", err_rx.lower())
        with self.assertRaises(MaskSyntaxError):
            CompiledMaskExpression("*.py AND", use_regex=False)

    def test_mask_matcher_with_type_group_and_exclude(self):
        """MaskMatcher'ın tür grubu ve hariç tutma maskesini birlikte uyguladığını doğrular."""
        matcher = MaskMatcher(include_mask="*.*", exclude_mask="*_temp*", file_type_group="code")
        self.assertTrue(matcher.matches("ib_src_engine.py", is_folder=False))
        self.assertFalse(matcher.matches("ib_src_temp.py", is_folder=False))
        self.assertFalse(matcher.matches("tatil.jpg", is_folder=False))


class TestSearchDatabase(unittest.TestCase):
    """BackupDatabase Gelişmiş Arama şeması ve geçmiş sınırları testleri."""

    def test_schema_version_frequent_folders_and_15_masks(self):
        """SCHEMA_VERSION>=8, en sık 10 klasör sıralama/pinleme ve 15 maske kırpmasını test eder."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_search.db")
            db = BackupDatabase(db_path=db_path)
            self.assertGreaterEqual(db.SCHEMA_VERSION, 8)
            self.assertEqual(MAX_FREQUENT_FOLDERS, 10)

            # 12 farklı klasör kaydet: birini sabitle, birini 5 kez kullan
            for idx in range(12):
                p = os.path.join(tmpdir, f"dir_{idx}")
                db.record_search_folder_usage(p)
            top_dir = os.path.join(tmpdir, "dir_3")
            for _ in range(4):
                db.record_search_folder_usage(top_dir)
            pinned_dir = os.path.join(tmpdir, "dir_1")
            self.assertTrue(db.toggle_pin_search_folder(pinned_dir))

            freq = db.get_frequent_search_folders()
            self.assertEqual(len(freq), 10)
            self.assertEqual(os.path.normcase(freq[0]["folder_path"]), os.path.normcase(pinned_dir))
            self.assertEqual(os.path.normcase(freq[1]["folder_path"]), os.path.normcase(top_dir))
            self.assertEqual(freq[1]["search_count"], 5)

            self.assertTrue(db.remove_frequent_search_folder(pinned_dir))
            freq_after = db.get_frequent_search_folders()
            self.assertFalse(any(os.path.normcase(r["folder_path"]) == os.path.normcase(pinned_dir) for r in freq_after))

            # 20 maske ekle -> yalnızca en son 15 tanesi kalmalı
            for idx in range(20):
                db.record_search_mask_usage(f"*.ext{idx}")
            masks = db.get_recent_search_masks()
            self.assertEqual(len(masks), 15)
            self.assertEqual(masks[0], "*.ext19")
            self.assertNotIn("*.ext0", masks)

            # Preset CRUD
            db.save_search_preset("Python Son 7 Gün", {"include_mask": "*.py"})
            presets = db.get_search_presets()
            self.assertEqual(len(presets), 1)
            self.assertEqual(presets[0]["config"]["include_mask"], "*.py")
            self.assertTrue(db.delete_search_preset("Python Son 7 Gün"))

    def test_exclude_mask_history_15_cap_and_combobox_recall(self):
        """Hariç tut maske geçmişinin v7->v8 göçü dahil MAX_RECENT_MASKS (15) sınırıyla kaydedilip combobox'ta hatırlandığını doğrular."""
        import sqlite3
        import time
        import customtkinter as ctk
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog

        with tempfile.TemporaryDirectory() as tmpdir:
            # 1) Eski user_version=7 DB (search_exclude_mask_history olmadan) v8'e göç etmeli ve .v7.bak almalı
            v7_db_path = os.path.join(tmpdir, "legacy_v7.db")
            raw_conn = sqlite3.connect(v7_db_path)
            try:
                raw_conn.execute("CREATE TABLE app_settings (setting_key TEXT PRIMARY KEY, setting_value TEXT, updated_at TEXT)")
                raw_conn.execute("PRAGMA user_version = 7")
                raw_conn.commit()
            finally:
                raw_conn.close()
            migrated_db = BackupDatabase(db_path=v7_db_path)
            with migrated_db.get_connection() as check_conn:
                self.assertEqual(int(check_conn.execute("PRAGMA user_version").fetchone()[0]), BackupDatabase.SCHEMA_VERSION)
            self.assertTrue(os.path.isfile(f"{v7_db_path}.v7.bak"))
            self.assertEqual(migrated_db.get_recent_search_exclude_masks(), [])
            self.assertTrue(migrated_db.record_search_exclude_mask_usage("*.tmp"))

            db = BackupDatabase(db_path=os.path.join(tmpdir, "exc_hist.db"))
            self.assertFalse(db.record_search_exclude_mask_usage("   "))
            for idx in range(MAX_RECENT_MASKS + 5):
                self.assertTrue(db.record_search_exclude_mask_usage(f"*.skip{idx}"))

            recent = db.get_recent_search_exclude_masks()
            self.assertEqual(len(recent), MAX_RECENT_MASKS)
            self.assertEqual(recent[0], f"*.skip{MAX_RECENT_MASKS + 4}")
            self.assertNotIn("*.skip0", recent)

            # Var olan bir hariç tut maskesi yeniden kullanılınca en başa taşınmalı
            time.sleep(0.02)
            db.record_search_exclude_mask_usage("*.skip5")
            recent_reordered = db.get_recent_search_exclude_masks()
            self.assertEqual(recent_reordered[0], "*.skip5")
            self.assertEqual(len(recent_reordered), MAX_RECENT_MASKS)

            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1040x680+50+50")
                root.db = db
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel
                self.assertEqual(fp.exclude_mask_var.get(), "")
                self.assertEqual(list(fp.exclude_mask_combo.cget("values")), recent_reordered)

                db.record_search_exclude_mask_usage("*_backup_old.*")
                fp.refresh_exclude_mask_dropdown()
                self.assertEqual(fp.exclude_mask_combo.cget("values")[0], "*_backup_old.*")
                self.assertEqual(fp.exclude_mask_var.get(), "")
                dlg.on_close()
            finally:
                destroy_tk_root(root)


class TestSearchEngine(unittest.TestCase):
    """os.scandir() tarama motoru, derinlik 0 sınırsız ve MTP dışlama testleri."""

    def test_mtp_exclusion_and_valid_local_paths(self):
        """MTP cihazların ve shell yollarının kapsam dışı bırakıldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertTrue(is_valid_local_search_dir(tmpdir))
            self.assertFalse(is_valid_local_search_dir("::{20D04FE0-3AEA-1069-A2D8-08002B30309D}"))
            self.assertFalse(is_valid_local_search_dir("MTP:\\Galaxy S25"))
            self.assertFalse(is_valid_local_search_dir(os.path.join(tmpdir, "missing_folder")))

            drives = get_local_non_mtp_drives([
                {"type": "MTP", "name": "Samsung Galaxy", "path": ""},
                {"type": "DISK", "name": "Local", "path": tmpdir},
                {"type": "USB", "name": "Flash", "path": tmpdir},
            ])
            self.assertEqual([d["type"] for d in drives], ["DISK", "USB"])

    def test_unlimited_depth_zero_and_fixed_depth(self):
        """max_depth=0 değerinin sınırsız derinlik, max_depth=2 değerinin 2 seviye sınırı uyguladığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            deep = tmpdir
            for lvl in range(1, 6):
                deep = os.path.join(deep, f"lvl{lvl}")
                os.makedirs(deep, exist_ok=True)
                with open(os.path.join(deep, f"f_{lvl}.py"), "w", encoding="utf-8") as fh:
                    fh.write("print('ok')\n")
            # Gürültü klasörü hariç tutulmalı
            noise_dir = os.path.join(tmpdir, "__pycache__")
            os.makedirs(noise_dir, exist_ok=True)
            with open(os.path.join(noise_dir, "ignored.py"), "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")

            # max_depth=0 -> 5 seviye birden bulunmalı, __pycache__ hariç
            q_unlim = queue.Queue()
            cfg_unlim = SearchConfig(root_dirs=[tmpdir], include_mask="*.py", include_subfolders=True, max_depth=0)
            st_unlim = AdvancedSearchEngine.run(cfg_unlim, result_queue=q_unlim)
            names_unlim = sorted(item.name for item in list(q_unlim.queue))
            self.assertEqual(names_unlim, ["f_1.py", "f_2.py", "f_3.py", "f_4.py", "f_5.py"])
            self.assertEqual(st_unlim.matched_count, 5)

            # max_depth=2 -> yalnızca lvl1 ve lvl2
            q_d2 = queue.Queue()
            cfg_d2 = SearchConfig(root_dirs=[tmpdir], include_mask="*.py", include_subfolders=True, max_depth=2)
            AdvancedSearchEngine.run(cfg_d2, result_queue=q_d2)
            self.assertEqual(sorted(item.name for item in list(q_d2.queue)), ["f_1.py", "f_2.py"])

            # include_subfolders=False -> yalnızca kök
            with open(os.path.join(tmpdir, "root.py"), "w", encoding="utf-8") as fh:
                fh.write("pass\n")
            q_root = queue.Queue()
            cfg_root = SearchConfig(root_dirs=[tmpdir], include_mask="*.py", include_subfolders=False, max_depth=0)
            AdvancedSearchEngine.run(cfg_root, result_queue=q_root)
            self.assertEqual([item.name for item in list(q_root.queue)], ["root.py"])

    def test_size_date_empty_and_cancel(self):
        """Boyut, tarih, boş klasör/0 byte dosya filtreleri ve iptal mekanizmasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            small_f = os.path.join(tmpdir, "empty.txt")
            big_f = os.path.join(tmpdir, "big.bin")
            empty_dir = os.path.join(tmpdir, "bos_klasor")
            os.makedirs(empty_dir, exist_ok=True)
            with open(small_f, "wb") as fh:
                fh.write(b"")
            with open(big_f, "wb") as fh:
                fh.write(b"x" * 2048)

            old_ts = (datetime.now() - timedelta(days=20)).timestamp()
            os.utime(big_f, (old_ts, old_ts))

            q_empty = queue.Queue()
            cfg_empty = SearchConfig(root_dirs=[tmpdir], target_kind="empty_only")
            AdvancedSearchEngine.run(cfg_empty, result_queue=q_empty)
            self.assertEqual(sorted(it.name for it in list(q_empty.queue)), ["bos_klasor", "empty.txt"])

            from_ts, _ = compute_relative_date_range("last_7d")
            q_recent = queue.Queue()
            cfg_recent = SearchConfig(root_dirs=[tmpdir], min_size_bytes=1024, date_from_ts=from_ts)
            AdvancedSearchEngine.run(cfg_recent, result_queue=q_recent)
            self.assertEqual(q_recent.qsize(), 0)

            cancel_ev = threading.Event()
            cancel_ev.set()
            st_cancel = AdvancedSearchEngine.run(SearchConfig(root_dirs=[tmpdir]), cancel_event=cancel_ev)
            self.assertTrue(st_cancel.cancelled)


class TestFeedBridge(unittest.TestCase):
    """Feed to Listbox sanal sekme köprüsü ve DB kalıcılık koruması testleri."""

    def test_feed_to_listbox_and_refresh(self):
        """Arama sonuçlarının sanal sekme olarak aktarıldığını ve DB'ye kalıcı yazılmadığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            f1 = os.path.join(tmpdir, "a.py")
            f2 = os.path.join(tmpdir, "b.md")
            for fp in (f1, f2):
                with open(fp, "w", encoding="utf-8") as fh:
                    fh.write("ok")

            app = MagicMock()
            app.current_folder_all_items = []
            app.file_filter_var = MagicMock()
            app.file_filter_var.get.return_value = ""
            tabs_bar = MagicMock()
            tabs_bar.tabs = [{"label": "Ana", "device_label": "[DISK] C", "folder_parts": ["C"]}]
            tabs_bar.active_tab_idx = 0
            app.tabs_bar = tabs_bar

            items = [
                SearchResultItem("a.py", f1, tmpdir, ".\\", "a.py", False, "Python", 2, "2 B", 0.0, "04.12.2026 19:00"),
                SearchResultItem("b.md", f2, tmpdir, ".\\", "b.md", False, "Markdown", 2, "2 B", 0.0, "04.12.2026 19:00"),
            ]
            ok = feed_results_to_main_listbox(app, items, root_label=tmpdir, mask_label="*.*")
            self.assertTrue(ok)
            self.assertEqual(len(tabs_bar.tabs), 2)
            self.assertEqual(tabs_bar.active_tab_idx, 1)
            self.assertTrue(is_active_search_feed_tab(app))
            self.assertEqual(len(app.current_folder_all_items), 2)
            self.assertEqual(app.current_folder_all_items[0]["full_path"], f1)

            # Yeniden adlandırma sonrası sanal sekme senkronizasyonu
            f1_new = os.path.join(tmpdir, "a_yeni.py")
            os.rename(f1, f1_new)
            refresh_search_feed_tab(app, renamed_map={f1: f1_new})
            self.assertEqual(app.current_folder_all_items[0]["name"], "a_yeni.py")

            # Silme sonrası sanal sekmeden düşme
            os.remove(f2)
            refresh_search_feed_tab(app, removed_paths=[f2])
            self.assertEqual(len(app.current_folder_all_items), 1)


class TestDialogGeometryAndShortcut(unittest.TestCase):
    """Kısayol rehberi, non-modal pencere ve ana ekran geometri senkronizasyonu testleri."""

    def test_shortcut_dialog_contains_ctrl_shift_f(self):
        """ShortcutsDialog tablosunda Ctrl + Shift + F kısayolunun yer aldığını doğrular."""
        from ib_ui.dialogs.ib_shortcuts_dialog import ShortcutsDialog
        keys = [row[0] for row in ShortcutsDialog.SHORTCUTS]
        self.assertIn("Ctrl + Shift + F", keys)

    def test_advanced_search_dialog_non_modal_and_geometry_sync(self):
        """AdvancedSearchDialog açılışında grab_set çağrılmadığını ve ana ekran koordinat/boyutuna hizalandığını doğrular."""
        import customtkinter as ctk
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog

        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("980x640+120+80")
                root.update_idletasks()
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "ui.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                with patch.object(AdvancedSearchDialog, "grab_set") as mock_grab:
                    dlg = AdvancedSearchDialog(root)
                    dlg.update_idletasks()
                    self.assertFalse(mock_grab.called)
                    self.assertIsNone(dlg.grab_current())
                    self.assertEqual(dlg.winfo_width(), root.winfo_width())
                    self.assertEqual(dlg.winfo_height(), root.winfo_height())
                    dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_reveal_in_explorer_spaces_and_fallback_quoting(self):
        """reveal_in_explorer'ın boşluklu/virgüllü yollarda SHOpenFolderAndSelectItems ve doğru /select,\"...\" yedeğini kullandığını doğrular."""
        from ib_core import ib_safety_utils

        with tempfile.TemporaryDirectory() as tmpdir:
            spaced_file = os.path.join(tmpdir, "AI Prompts, 2026.docx")
            with open(spaced_file, "wb") as fh:
                fh.write(b"ok")

            # 1) SHOpenFolderAndSelectItems başarılıysa subprocess açılmadan True döner
            with patch.object(ib_safety_utils.ctypes.windll.shell32, "SHOpenFolderAndSelectItems", return_value=0) as mock_sh, \
                 patch.object(ib_safety_utils.subprocess, "Popen") as mock_popen:
                self.assertTrue(ib_safety_utils.reveal_in_explorer(spaced_file))
                self.assertTrue(mock_sh.called)
                self.assertFalse(mock_popen.called)

            # 2) Shell32 yedeğe düşerse komut '/select,"..."' biçiminde olmalı (başında tırnak olmamalı)
            with patch.object(ib_safety_utils.ctypes.windll.shell32, "SHOpenFolderAndSelectItems", return_value=-1), \
                 patch.object(ib_safety_utils.subprocess, "Popen") as mock_popen:
                self.assertTrue(ib_safety_utils.reveal_in_explorer(spaced_file))
                self.assertTrue(mock_popen.called)
                cmd_arg = mock_popen.call_args[0][0]
                self.assertIsInstance(cmd_arg, str)
                self.assertTrue(cmd_arg.startswith('explorer /select,"'))
                self.assertIn(os.path.abspath(spaced_file), cmd_arg)


class TestDocxContentSearch(unittest.TestCase):
    """Faz 3: Kütüphanesiz .docx paragraf/tablo/üst-alt bilgi çıkarımı, motor, UI ve ön izleme testleri."""

    @staticmethod
    def _write_synthetic_docx(path, body_paragraphs, table_rows=None, header_text="", footer_text=""):
        """Python stdlib zipfile kullanarak geçerli sentetik .docx arşivi oluşturur."""
        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

        def _p_xml(text):
            return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'

        body_parts = [_p_xml(p) for p in body_paragraphs]
        if table_rows:
            rows_xml = []
            for row in table_rows:
                cells = "".join(f"<w:tc>{_p_xml(cell)}</w:tc>" for cell in row)
                rows_xml.append(f"<w:tr>{cells}</w:tr>")
            body_parts.append(f"<w:tbl>{''.join(rows_xml)}</w:tbl>")

        doc_xml = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{w_ns}"><w:body>{"".join(body_parts)}</w:body></w:document>'
        )
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
            if header_text:
                hdr_xml = (
                    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    f'<w:hdr xmlns:w="{w_ns}">{_p_xml(header_text)}</w:hdr>'
                )
                zf.writestr("word/header1.xml", hdr_xml.encode("utf-8"))
            if footer_text:
                ftr_xml = (
                    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    f'<w:ftr xmlns:w="{w_ns}">{_p_xml(footer_text)}</w:ftr>'
                )
                zf.writestr("word/footer1.xml", ftr_xml.encode("utf-8"))

    def test_docx_extract_body_table_header_footer_and_corrupt_skip(self):
        """Gövde, tablo, üst/alt bilgi Türkçe metin çıkarımını ve bozuk/eksik XML .docx atlamasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ok_docx = os.path.join(tmpdir, "rapor.docx")
            bad_zip = os.path.join(tmpdir, "bozuk.docx")
            no_doc = os.path.join(tmpdir, "eksik.docx")
            bad_xml = os.path.join(tmpdir, "bozuk_xml.docx")

            self._write_synthetic_docx(
                ok_docx,
                body_paragraphs=["Giriş paragrafı", "Şifre şğüöçıİ yedekleme raporu"],
                table_rows=[["Hücre A1", "TabloDeğeri"]],
                header_text="ÜstBilgi Başlık",
                footer_text="Sayfa AltBilgi",
            )
            with open(bad_zip, "wb") as fh:
                fh.write(b"not a zip binary")
            with zipfile.ZipFile(no_doc, "w") as zf:
                zf.writestr("other.txt", "no document xml")
            with zipfile.ZipFile(bad_xml, "w") as zf:
                zf.writestr("word/document.xml", b"<w:document><unclosed>")

            paras = extract_docx_paragraphs(ok_docx)
            self.assertEqual(
                paras,
                [
                    "Giriş paragrafı",
                    "Şifre şğüöçıİ yedekleme raporu",
                    "Hücre A1",
                    "TabloDeğeri",
                    "ÜstBilgi Başlık",
                    "Sayfa AltBilgi",
                ],
            )
            full_txt = extract_docx_text(ok_docx)
            self.assertIn("TabloDeğeri", full_txt)
            self.assertIsNone(extract_docx_text(bad_zip))
            self.assertIsNone(extract_docx_text(no_doc))
            self.assertIsNone(extract_docx_text(bad_xml))

    def test_docx_content_search_engine_toggle_invert_and_zip_member(self):
        """Motorun search_in_docx açık/kapalı, ters eşleşme ve .zip içi .docx taramasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            hit_docx = os.path.join(tmpdir, "eslesen.docx")
            miss_docx = os.path.join(tmpdir, "temiz.docx")
            bad_docx = os.path.join(tmpdir, "bozuk.docx")
            zip_p = os.path.join(tmpdir, "arsiv.zip")

            self._write_synthetic_docx(hit_docx, ["Birinci satır", "ArananSözcük burada"])
            self._write_synthetic_docx(miss_docx, ["Burada alakasız içerik var"])
            with open(bad_docx, "wb") as fh:
                fh.write(b"corrupt docx")
            with zipfile.ZipFile(zip_p, "w") as zf:
                zf.write(hit_docx, arcname="belgeler/ic_eslesen.docx")

            # 1) Normal arama (search_in_docx=True): yalnızca eslesen.docx eşleşir ve '1 paragraf' özeti alır
            q1 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.docx", content_query="ArananSözcük", search_in_docx=True),
                result_queue=q1,
            )
            hits1 = list(q1.queue)
            self.assertEqual([it.name for it in hits1], ["eslesen.docx"])
            self.assertEqual(hits1[0].match_summary, "1 paragraf")
            self.assertEqual(hits1[0].match_lines[0].line_no, 2)

            # 2) search_in_docx=False iken içerik aramasında .docx atlanır
            q2 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.docx", content_query="ArananSözcük", search_in_docx=False),
                result_queue=q2,
            )
            self.assertEqual(list(q2.queue), [])

            # 3) Ters eşleşme (invert_match=True): temiz.docx eşleşir, bozuk.docx güvenli atlanır
            q3 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(
                    root_dirs=[tmpdir],
                    include_mask="*.docx",
                    content_query="ArananSözcük",
                    content_invert_match=True,
                    search_in_docx=True,
                ),
                result_queue=q3,
            )
            self.assertEqual([it.name for it in list(q3.queue)], ["temiz.docx"])

            # 4) .zip içinde .docx araması
            q4 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(
                    root_dirs=[tmpdir],
                    include_mask="*.docx",
                    content_query="ArananSözcük",
                    search_in_zip=True,
                    search_in_docx=True,
                ),
                result_queue=q4,
            )
            zip_members = [it for it in list(q4.queue) if it.is_archive_member]
            self.assertEqual(len(zip_members), 1)
            self.assertEqual(zip_members[0].member_name, "belgeler/ic_eslesen.docx")
            self.assertEqual(zip_members[0].match_summary, "1 paragraf")

    def test_docx_ui_checkbox_preset_and_preview_panel(self):
        """Arayüzdeki '.docx içinde ara' kutusunu, şablon durumunu ve ön izleme panelinde .docx metin gösterimini doğrular."""
        import customtkinter as ctk
        from ib_core.ib_src_content import ContentSearchOptions, compile_content_pattern
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog

        with tempfile.TemporaryDirectory() as tmpdir:
            docx_file = os.path.join(tmpdir, "onizleme.docx")
            self._write_synthetic_docx(docx_file, ["Başlık Paragrafı", "ÖnİzlemeHedefi metni burada"])

            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "docx_ui.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel
                self.assertTrue(fp.search_in_docx_var.get())

                state = fp.export_filter_state()
                self.assertIn("search_in_docx", state)
                self.assertTrue(state["search_in_docx"])

                fp.search_in_docx_var.set(False)
                cfg_off, err_off = fp.build_search_config()
                self.assertEqual(err_off, "")
                self.assertFalse(cfg_off.search_in_docx)

                fp.apply_filter_state(state)
                self.assertTrue(fp.search_in_docx_var.get())

                q = queue.Queue()
                cfg_on, _ = fp.build_search_config()
                cfg_on.content_query = "ÖnİzlemeHedefi"
                AdvancedSearchEngine.run(cfg_on, result_queue=q)
                items = list(q.queue)
                self.assertEqual(len(items), 1)

                pat = compile_content_pattern(ContentSearchOptions(query="ÖnİzlemeHedefi"))
                dlg.preview_panel._render_item(items[0], pat)
                self.assertIn("Paragraflar", dlg.preview_panel.matches_hdr.cget("text"))
                self.assertEqual(dlg.preview_panel._snippet_line_map.get(1), 2)
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_preset_green_tab_highlight_reset_and_dirty_clear(self):
        """Şablon yüklendiğinde Şablonlar sekmesi yeşil olur; ayar değişince veya sıfırlanınca normal rengine döner."""
        import customtkinter as ctk
        from ib_db.ib_database import BackupDatabase
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog

        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            dlg = None
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "preset_ui.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel
                preset_btn = fp._adv_tab_buttons["Şablonlar"]

                fp.select_advanced_tab("Şablonlar")
                self.assertEqual(preset_btn.cget("fg_color"), "#1f538d")

                fp.preset_var.set("⭐ Son 7 Günde Değişen Python Dosyaları")
                fp.load_selected_preset()
                self.assertEqual(fp.mask_var.get(), "*.py")
                self.assertEqual(fp.active_type_group, "code")
                self.assertIsNotNone(fp._loaded_preset_state)
                self.assertEqual(preset_btn.cget("fg_color"), "#2e7d32")

                fp.select_advanced_tab("İsim & Dışlama")
                self.assertEqual(preset_btn.cget("fg_color"), "#2e7d32")

                fp.mask_var.set("*.txt")
                self.assertIsNone(fp._loaded_preset_state)
                self.assertEqual(preset_btn.cget("fg_color"), "#2b303b")

                fp.select_advanced_tab("Şablonlar")
                fp.preset_var.set("⭐ 100 MB Üzeri Büyük Dosyalar")
                fp.load_selected_preset()
                self.assertEqual(preset_btn.cget("fg_color"), "#2e7d32")
                fp.select_type_group("document")
                self.assertIsNone(fp._loaded_preset_state)
                self.assertEqual(preset_btn.cget("fg_color"), "#1f538d")

                fp.preset_var.set("⭐ Son 7 Günde Değişen Python Dosyaları")
                fp.load_selected_preset()
                self.assertEqual(preset_btn.cget("fg_color"), "#2e7d32")
                fp.folder_var.set(tmpdir)
                fp.reset_filters_to_defaults()

                self.assertEqual(fp.folder_var.get(), tmpdir)
                self.assertEqual(fp.mask_var.get(), "*.*")
                self.assertEqual(fp.active_type_group, "all")
                self.assertEqual(fp.date_preset_var.get(), "Tümü")
                self.assertEqual(fp.min_size_var.get(), "")
                self.assertEqual(fp.content_query_var.get(), "")
                self.assertTrue(fp.search_in_docx_var.get())
                self.assertFalse(fp.search_in_zip_var.get())
                self.assertIsNone(fp._loaded_preset_state)
                self.assertEqual(preset_btn.cget("fg_color"), "#1f538d")

                dlg.on_close()
                dlg = None
            finally:
                if dlg is not None:
                    try:
                        dlg.on_close()
                    except Exception:
                        pass
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
