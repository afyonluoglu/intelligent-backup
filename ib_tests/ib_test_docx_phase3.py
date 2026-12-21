"""Word (.docx/.doc) Faz-3 HTML Fark Raporu, Word COM Karşılaştırma ve .doc Desteği İzole Testleri."""

import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from ib_core.ib_docx_diff import compute_docx_diff
from ib_core.ib_docx_html_diff import build_docx_diff_html, export_docx_diff_html_report
from ib_core.ib_docx_parser import OLE2_MAGIC
from ib_core.ib_word_com_compare import (
    WD_COMPARE_DESTINATION_NEW,
    WD_DO_NOT_SAVE_CHANGES,
    WD_GRANULARITY_WORD_LEVEL,
    is_microsoft_word_installed,
    open_word_com_comparison,
)
from ib_tests.ib_test_docx_diff import _create_test_docx, _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
from ib_ui.explorer.ib_icons import IconProvider
from ib_ui.explorer.ib_theme import THEMES
from ib_ui.restore.ib_restore_tabs import SESSION_NEW_WORD_FG, RestoreTabsMixin
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
from ib_ui.restore.ib_version_diff_helpers import get_file_type_row_tags, get_py_diff_row_tags


class TestDocxPhase3HtmlAndWordCom(unittest.TestCase):
    """Faz-3 çevrimdışı HTML raporu, Microsoft Word COM otomasyonu ve .doc görünümü testleri."""

    def test_html_diff_report_generation_tables_media_and_xss(self):
        """HTML raporunun kelime vurgusunu, tabloyu, base64 görseli ve XSS kaçışını doğru ürettiğini test eder."""
        with tempfile.TemporaryDirectory() as tmp:
            old_p = os.path.join(tmp, "eski.docx")
            new_p = os.path.join(tmp, "guncel.docx")
            out_html = os.path.join(tmp, "rapor.html")

            _create_test_docx(
                old_p,
                headings=[(1, "Başlık")],
                paragraphs=["Sabit satır.", "Eski fiyat 100 TL ve <script>alert(1)</script> metni."],
                tables=[[["Ürün", "Durum"], ["Sunucu", "Bekliyor"]]],
                media_files={"image1.png": _make_png_bytes((20, 40, 220))},
            )
            _create_test_docx(
                new_p,
                headings=[(1, "Başlık")],
                paragraphs=["Sabit satır.", "Yeni fiyat 250 TL ve <script>alert(1)</script> metni."],
                tables=[[["Ürün", "Durum"], ["Sunucu", "Aktif"]]],
                media_files={"image1.png": _make_png_bytes((220, 40, 20))},
            )

            diff_res = compute_docx_diff(old_p, new_p, include_media=True)
            saved_path = export_docx_diff_html_report(
                diff_res,
                old_path=old_p,
                new_path=new_p,
                output_path=out_html,
                file_name="teklif.docx",
                meta_info={"old_label": "Yedek 1", "new_label": "Güncel"},
            )
            self.assertEqual(saved_path, os.path.normpath(out_html))
            self.assertTrue(os.path.isfile(saved_path))

            with open(saved_path, "r", encoding="utf-8") as fh:
                content = fh.read()

            self.assertIn("<del>", content)
            self.assertIn("<ins>", content)
            self.assertIn("data:image/png;base64,", content)
            self.assertIn("row-equal", content)
            self.assertIn("Sadece Değişenleri Göster", content)
            self.assertIn("window.print()", content)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", content)
            self.assertNotIn("<script>alert(1)</script>", content)

            raw_only = build_docx_diff_html(diff_res, file_name="teklif.docx")
            self.assertIn("teklif.docx", raw_only)

    def test_is_microsoft_word_installed_mocked_registry(self):
        """Windows kayıt defteri sorgusunun kurulu ve kurulu değil durumlarını doğru döndürdüğünü test eder."""
        fake_winreg = types.SimpleNamespace(HKEY_CLASSES_ROOT=1)
        ctx = mock.MagicMock()
        ctx.__enter__.return_value = object()
        ctx.__exit__.return_value = False
        fake_winreg.OpenKey = mock.Mock(return_value=ctx)

        with mock.patch("ib_core.ib_word_com_compare.os.name", "nt"), mock.patch.dict(
            sys.modules, {"winreg": fake_winreg}
        ):
            self.assertTrue(is_microsoft_word_installed())

        fake_winreg.OpenKey = mock.Mock(side_effect=FileNotFoundError("yok"))
        with mock.patch("ib_core.ib_word_com_compare.os.name", "nt"), mock.patch.dict(
            sys.modules, {"winreg": fake_winreg}
        ):
            self.assertFalse(is_microsoft_word_installed())

    def test_open_word_com_comparison_success_and_cleanup(self):
        """Word COM karşılaştırmasının izole geçici kopyalar kullandığını ve hata anında Word'ü kapattığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_p = os.path.join(tmp, "eski.docx")
            new_p = os.path.join(tmp, "guncel.docx")
            preview_dir = os.path.join(tmp, "preview_tmp")
            os.makedirs(preview_dir, exist_ok=True)
            _create_test_docx(old_p, paragraphs=["Eski belge"])
            _create_test_docx(new_p, paragraphs=["Yeni belge"])

            orig_doc = mock.MagicMock()
            rev_doc = mock.MagicMock()
            cmp_doc = mock.MagicMock()
            word_app = mock.MagicMock()
            word_app.Documents.Open.side_effect = [orig_doc, rev_doc]
            word_app.CompareDocuments.return_value = cmp_doc

            fake_pythoncom = types.SimpleNamespace(CoInitialize=mock.Mock(), CoUninitialize=mock.Mock())
            fake_win32_client = types.SimpleNamespace(DispatchEx=mock.Mock(return_value=word_app))
            fake_win32com = types.SimpleNamespace(client=fake_win32_client)

            with mock.patch("ib_core.ib_word_com_compare.os.name", "nt"), mock.patch(
                "ib_core.ib_word_com_compare.is_microsoft_word_installed", return_value=True
            ), mock.patch(
                "ib_core.ib_word_com_compare.get_session_preview_dir", return_value=preview_dir
            ), mock.patch.dict(
                sys.modules, {"pythoncom": fake_pythoncom, "win32com": fake_win32com, "win32com.client": fake_win32_client}
            ):
                ok, msg = open_word_com_comparison(old_p, new_p, display_name="Sozlesme.docx")

            self.assertTrue(ok, msg)
            self.assertEqual(word_app.Documents.Open.call_count, 2)
            first_open_path = word_app.Documents.Open.call_args_list[0].args[0]
            second_open_path = word_app.Documents.Open.call_args_list[1].args[0]
            self.assertNotEqual(os.path.normpath(first_open_path), os.path.normpath(old_p))
            self.assertNotEqual(os.path.normpath(second_open_path), os.path.normpath(new_p))
            self.assertTrue(os.path.basename(first_open_path).startswith("Eski_"))
            self.assertTrue(os.path.basename(second_open_path).startswith("Guncel_"))
            for c_obj in word_app.Documents.Open.call_args_list:
                self.assertTrue(c_obj.kwargs["ReadOnly"])
                self.assertFalse(c_obj.kwargs["AddToRecentFiles"])
                self.assertFalse(c_obj.kwargs["Visible"])

            cmp_kwargs = word_app.CompareDocuments.call_args.kwargs
            self.assertEqual(cmp_kwargs["Destination"], WD_COMPARE_DESTINATION_NEW)
            self.assertEqual(cmp_kwargs["Granularity"], WD_GRANULARITY_WORD_LEVEL)
            orig_doc.Close.assert_called_once_with(SaveChanges=WD_DO_NOT_SAVE_CHANGES)
            rev_doc.Close.assert_called_once_with(SaveChanges=WD_DO_NOT_SAVE_CHANGES)
            self.assertTrue(word_app.Visible)
            fake_pythoncom.CoInitialize.assert_called_once()
            fake_pythoncom.CoUninitialize.assert_called_once()

            # Hata senaryosunda Word.Quit çağrıldığını doğrula
            err_word = mock.MagicMock()
            err_orig = mock.MagicMock()
            err_rev = mock.MagicMock()
            err_word.Documents.Open.side_effect = [err_orig, err_rev]
            err_word.CompareDocuments.side_effect = RuntimeError("COM Hatası")
            fake_pythoncom2 = types.SimpleNamespace(CoInitialize=mock.Mock(), CoUninitialize=mock.Mock())
            fake_win32_client2 = types.SimpleNamespace(DispatchEx=mock.Mock(return_value=err_word))
            fake_win32com2 = types.SimpleNamespace(client=fake_win32_client2)

            with mock.patch("ib_core.ib_word_com_compare.os.name", "nt"), mock.patch(
                "ib_core.ib_word_com_compare.is_microsoft_word_installed", return_value=True
            ), mock.patch(
                "ib_core.ib_word_com_compare.get_session_preview_dir", return_value=preview_dir
            ), mock.patch.dict(
                sys.modules,
                {"pythoncom": fake_pythoncom2, "win32com": fake_win32com2, "win32com.client": fake_win32_client2},
            ):
                ok2, msg2 = open_word_com_comparison(old_p, new_p, display_name="Sozlesme.docx")

            self.assertFalse(ok2)
            self.assertIn("COM Hatası", msg2)
            err_word.Quit.assert_called_once_with(SaveChanges=WD_DO_NOT_SAVE_CHANGES)
            fake_pythoncom2.CoUninitialize.assert_called_once()

    def test_version_diff_dialog_docx_html_and_word_buttons(self):
        """VersionDiffPreviewDialog'da .docx için HTML Raporu ve Word'de Karşılaştır düğmelerini test eder."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_p = os.path.join(tmp, "eski.docx")
                new_p = os.path.join(tmp, "guncel.docx")
                _create_test_docx(old_p, paragraphs=["İlk sürüm metni."])
                _create_test_docx(new_p, paragraphs=["İkinci sürüm metni."])
                entry = {
                    "file_name": "rapor.docx",
                    "relative_path": "Belgeler\\rapor.docx",
                    "source_copy_path": old_p,
                    "target_file_path": new_p,
                    "live_source_path": new_p,
                    "backup_at": "2026-12-08 11:00:00",
                    "size_bytes": os.path.getsize(old_p),
                    "file_modified_at": "2026-12-08 11:00:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"), mock.patch(
                    "ib_ui.restore.ib_version_diff_docx.is_microsoft_word_installed", return_value=True
                ):
                    dlg = VersionDiffPreviewDialog(root, entry)
                root.update()

                self.assertIsNotNone(dlg._docx_html_btn)
                self.assertIsNotNone(dlg._word_cmp_btn)

                with mock.patch("ib_ui.restore.ib_version_diff_docx.webbrowser.open") as m_open:
                    out_path = dlg._open_docx_html_report()
                self.assertTrue(out_path and os.path.isfile(out_path))
                m_open.assert_called_once()
                self.assertTrue(m_open.call_args.args[0].startswith("file:///"))

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_version_diff_dialog_legacy_doc_view(self):
        """Eski .doc dosyaları için açıklayıcı banner ve Microsoft Word karşılaştırma düğmesini test eder."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_doc = os.path.join(tmp, "eski.doc")
                new_doc = os.path.join(tmp, "guncel.doc")
                with open(old_doc, "wb") as fh:
                    fh.write(OLE2_MAGIC + b"old-binary-content")
                with open(new_doc, "wb") as fh:
                    fh.write(OLE2_MAGIC + b"new-binary-content")

                entry = {
                    "file_name": "arsiv.doc",
                    "relative_path": "Belgeler\\arsiv.doc",
                    "source_copy_path": old_doc,
                    "target_file_path": new_doc,
                    "live_source_path": new_doc,
                    "backup_at": "2026-12-08 11:15:00",
                    "size_bytes": os.path.getsize(old_doc),
                    "file_modified_at": "2026-12-08 11:15:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"), mock.patch(
                    "ib_ui.restore.ib_version_diff_docx.is_microsoft_word_installed", return_value=True
                ):
                    dlg = VersionDiffPreviewDialog(root, entry)
                root.update()

                self.assertIsNotNone(dlg._legacy_word_cmp_btn)
                self.assertIn("Word'de Karşılaştır", dlg._legacy_word_cmp_btn.cget("text"))
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_word_row_color_constants_and_tables(self):
        """Word dosyası renk sabitinin 6 temada, ikonda, Güncellenen Dosyalar ve Geri Dön tablolarında uygulandığını doğrular."""
        for tkey, pal in THEMES.items():
            self.assertIn("row_word_fg", pal, f"{tkey} temasında row_word_fg eksik")
            w_fg = pal["row_word_fg"].lower()
            for other_k in ("row_python_fg", "row_markdown_fg", "row_json_fg", "tree_fg"):
                self.assertNotEqual(w_fg, pal[other_k].lower(), f"{tkey}: row_word_fg {other_k} ile aynı")

        self.assertEqual(IconProvider.get_icon_key_for_filename("rapor.docx"), "word")
        self.assertEqual(IconProvider.get_icon_key_for_filename("arsiv.doc"), "word")
        self.assertEqual(get_file_type_row_tags("rapor.docx"), ("row_word",))
        self.assertEqual(get_file_type_row_tags("arsiv.doc"), ("row_word",))
        self.assertEqual(get_py_diff_row_tags("+1 eklendi", "rapor.docx"), ("word_diff_done",))
        self.assertEqual(get_py_diff_row_tags(None, "arsiv.doc"), ("row_word",))
        self.assertEqual(SESSION_NEW_WORD_FG.lower(), THEMES["dark"]["row_word_fg"].lower())
        self.assertEqual(
            RestoreTabsMixin._get_session_item_initial_tags({"file_name": "yeni.docx", "archive_reason": "NEW"}, "session_processed"),
            ("session_new_word",),
        )
        self.assertEqual(
            RestoreTabsMixin._get_session_item_initial_tags({"file_name": "eski.doc", "archive_reason": "UPDATED"}, "safe"),
            ("row_word",),
        )

        root = create_test_ctk_root()
        try:
            icon_img = IconProvider.get_icon(root, "word")
            self.assertIsNotNone(icon_img)
            with tempfile.TemporaryDirectory() as tmp:
                src_dir = os.path.join(tmp, "src")
                bak_dir = os.path.join(tmp, "bak")
                os.makedirs(src_dir, exist_ok=True)
                os.makedirs(bak_dir, exist_ok=True)
                old_docx = os.path.join(bak_dir, "teklif.docx")
                new_docx = os.path.join(src_dir, "teklif.docx")
                _create_test_docx(old_docx, paragraphs=["Eski teklif."])
                _create_test_docx(new_docx, paragraphs=["Yeni teklif."])

                items = [
                    {
                        "name": "teklif.docx",
                        "rel_path": "teklif.docx",
                        "size_bytes": os.path.getsize(new_docx),
                        "size_str": "2 KB",
                        "action": "UPDATED",
                        "reason": "Hedefte farklı/eski",
                        "is_folder": False,
                        "source_folder_parts": [src_dir],
                        "target_file_path": old_docx,
                    },
                    {
                        "name": "eski.doc",
                        "rel_path": "eski.doc",
                        "size_bytes": 120,
                        "size_str": "120 B",
                        "action": "UPDATED",
                        "reason": "Hedefte farklı/eski",
                        "is_folder": False,
                    },
                ]
                with mock.patch("ib_ui.dialogs.ib_analysis_list_dialog._resolve_local_dir_from_parts", return_value=src_dir):
                    dlg = AnalysisCategoryDialog(root, "🟡 Güncellenen Dosyalar", items, "UPDATED")
                    ok = wait_until(
                        lambda: "değişti" in str(items[0].get("_py_diff_summary") or ""),
                        timeout_sec=4.0,
                        on_tick=root.update,
                    )
                    self.assertTrue(ok)
                    tags_by_name = {}
                    for rid in dlg.tree.get_children():
                        vals = dlg.tree.item(rid, "values")
                        tags_by_name[vals[0]] = tuple(dlg.tree.item(rid, "tags"))
                    self.assertEqual(tags_by_name["teklif.docx"], ("word_diff_done",))
                    self.assertEqual(tags_by_name["eski.doc"], ("row_word",))
                    dlg.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
