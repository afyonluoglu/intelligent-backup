"""Güncellenen Dosyalar ve Geri Dön -> Oturumda İşlenenler toplam Python/DOCX satır çubuğu izole testleri."""

import os
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
from ib_ui.restore.ib_version_diff_helpers import (
    PY_DIFF_PENDING_TEXT,
    format_total_diff_lines_summary,
    parse_diff_summary_line_counts,
)


def _create_minimal_docx(path, paragraphs):
    """Test için verilen paragraflarla izole ve geçerli bir .docx arşivi üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        '</Relationships>'
    )
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)


class TestDiffTotalsBar(unittest.TestCase):
    """Python ve DOCX toplam satır değişimi özet hesaplama ve arayüz çubuğu testleri."""

    def test_parse_and_format_total_diff_lines_summary(self):
        """Ayrıştırma ve 'Toplam Satırlar > Python: + xxx – xxx   DOCX: + xxx – xxx' biçimini doğrular."""
        self.assertEqual(parse_diff_summary_line_counts("+10 eklendi, -3 silindi/değişti"), (10, 3))
        self.assertEqual(parse_diff_summary_line_counts("+4 eklendi, -2 silindi • 1 tablo • +2/-1 görsel"), (4, 2))
        self.assertEqual(parse_diff_summary_line_counts("İçerik aynı (tarih farklı)"), (0, 0))
        self.assertEqual(parse_diff_summary_line_counts("~2 değişti"), (0, 0))
        self.assertIsNone(parse_diff_summary_line_counts(PY_DIFF_PENDING_TEXT))
        self.assertIsNone(parse_diff_summary_line_counts("Büyük dosya (sağ tık: Değişenler)"))
        self.assertIsNone(parse_diff_summary_line_counts("Şifreli Word belgesi"))

        items = [
            {"name": "a.py", "_py_diff_summary": "+10 eklendi, -3 silindi/değişti"},
            {"name": "b.pyw", "_py_diff_summary": "+5 eklendi, -2 silindi/değişti"},
            {"name": "rapor.docx", "_py_diff_summary": "+4 eklendi, -2 silindi • +1 görsel"},
            {"name": "skip.py", "_py_diff_summary": PY_DIFF_PENDING_TEXT},
            {"name": "buyuk.docx", "_py_diff_summary": "Büyük Word belgesi (sağ tık: Değişenler)"},
            {"name": "not.txt", "_py_diff_summary": "+99 eklendi, -99 silindi"},
        ]
        self.assertEqual(
            format_total_diff_lines_summary(items),
            "Toplam Satırlar > Python: + 15 – 5   DOCX: + 4 – 2",
        )
        self.assertEqual(
            format_total_diff_lines_summary([{"name": "only.py", "_py_diff_summary": "+7 eklendi"}]),
            "Toplam Satırlar > Python: + 7 – 0",
        )
        self.assertEqual(
            format_total_diff_lines_summary([{"name": "only.docx", "_py_diff_summary": "-3 silindi"}]),
            "Toplam Satırlar > DOCX: + 0 – 3",
        )
        self.assertEqual(
            format_total_diff_lines_summary([{"name": "note.txt"}]),
            "",
        )

    def test_analysis_updated_dialog_displays_total_diff_lines_bar(self):
        """Güncellenen Dosyalar penceresinde Python+DOCX toplam satır çubuğunun göründüğünü, Yeni penceresinde gizlendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "src")
            bak_dir = os.path.join(tmp_dir, "bak")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(bak_dir, exist_ok=True)

            py_old = os.path.join(bak_dir, "app.py")
            py_new = os.path.join(src_dir, "app.py")
            with open(py_old, "w", encoding="utf-8") as fh:
                fh.write("a = 1\nb = 2\n")
            with open(py_new, "w", encoding="utf-8") as fh:
                fh.write("a = 1\nb = 20\nc = 3\nd = 4\n")

            dx_old = os.path.join(bak_dir, "doc.docx")
            dx_new = os.path.join(src_dir, "doc.docx")
            _create_minimal_docx(dx_old, ["Paragraf 1", "Eski satir"])
            _create_minimal_docx(dx_new, ["Paragraf 1", "Yeni 1", "Yeni 2"])

            src_parts = [p for p in os.path.normpath(src_dir).split(os.sep) if p]
            items_upd = [
                {
                    "name": "app.py", "rel_path": "", "size_bytes": 30, "size_str": "30 B",
                    "action": "UPDATED", "is_folder": False,
                    "source_folder_parts": src_parts, "target_file_path": py_old,
                },
                {
                    "name": "doc.docx", "rel_path": "", "size_bytes": 1200, "size_str": "1.2 KB",
                    "action": "UPDATED", "is_folder": False,
                    "source_folder_parts": src_parts, "target_file_path": dx_old,
                },
            ]

            root = create_test_ctk_root()
            try:
                dlg = AnalysisCategoryDialog(root, "Güncellenen Dosyalar", items_upd, "UPDATED")
                ok = wait_until(
                    lambda: "Toplam Satırlar >" in str(dlg.diff_totals_lbl.cget("text"))
                    and "Python:" in str(dlg.diff_totals_lbl.cget("text"))
                    and "DOCX:" in str(dlg.diff_totals_lbl.cget("text")),
                    timeout_sec=4.0,
                    on_tick=root.update,
                )
                self.assertTrue(ok)
                self.assertEqual(dlg.diff_totals_frame.winfo_manager(), "pack")
                self.assertEqual(
                    dlg.diff_totals_lbl.cget("text"),
                    "Toplam Satırlar > Python: + 3 – 1   DOCX: + 1 – 0",
                )
                dlg.destroy()

                dlg_new = AnalysisCategoryDialog(root, "Yeni Dosyalar", [], "NEW")
                root.update()
                self.assertEqual(dlg_new.diff_totals_frame.winfo_manager(), "")
                dlg_new.destroy()
            finally:
                destroy_tk_root(root)

    def test_restore_session_processed_displays_and_hides_total_diff_lines_bar(self):
        """Geri Dön -> Oturumda İşlenenler sekmesinde toplam satır çubuğunun gösterilip diğer modlarda gizlendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "src")
            bak_dir = os.path.join(tmp_dir, "bak")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(bak_dir, exist_ok=True)

            py_old = os.path.join(bak_dir, "mod.py")
            py_new = os.path.join(src_dir, "mod.py")
            with open(py_old, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
            with open(py_new, "w", encoding="utf-8") as fh:
                fh.write("x = 1\ny = 2\nz = 3\n")

            dx_old = os.path.join(bak_dir, "rapor.docx")
            dx_new = os.path.join(src_dir, "rapor.docx")
            _create_minimal_docx(dx_old, ["Ortak", "Silinecek 1", "Silinecek 2"])
            _create_minimal_docx(dx_new, ["Ortak", "Eklenecek 1"])

            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            db.save_profile("ProfA", [{"source_path": [src_dir], "target_dir": bak_dir}])
            sid = db.start_backup_session("PROFILE", "ProfA", "Local", {"updated_count": 2}, device_type="DISK")
            db.finish_backup_session(sid, "COMPLETED", 2, 0, 1024)

            processed_items = [
                {
                    "file_name": "mod.py", "relative_path": "", "size_bytes": 20,
                    "file_modified_at": "2026-12-19 19:00", "status_label": "Güncellendi",
                    "archive_reason": "UPDATED", "source_copy_path": py_old, "session_new_path": py_new,
                },
                {
                    "file_name": "rapor.docx", "relative_path": "", "size_bytes": 900,
                    "file_modified_at": "2026-12-19 19:00", "status_label": "Güncellendi",
                    "archive_reason": "UPDATED", "source_copy_path": dx_old, "session_new_path": dx_new,
                },
            ]

            root = create_test_ctk_root()
            try:
                with patch("ib_ui.restore.ib_restore_dialog.VersionManager.get_session_restore_items", return_value=processed_items):
                    dlg = RestoreVersionDialog(root, db, initial_profile_name="ProfA")
                    dlg.pit_mode_var.set("session_processed")
                    dlg.on_session_selected(None)
                    ok = wait_until(
                        lambda: "Toplam Satırlar >" in str(dlg.session_diff_totals_lbl.cget("text"))
                        and "Python:" in str(dlg.session_diff_totals_lbl.cget("text"))
                        and "DOCX:" in str(dlg.session_diff_totals_lbl.cget("text")),
                        timeout_sec=4.0,
                        on_tick=root.update,
                    )
                    self.assertTrue(ok)
                    self.assertEqual(dlg.session_diff_totals_frame.winfo_manager(), "pack")
                    self.assertEqual(
                        dlg.session_diff_totals_lbl.cget("text"),
                        "Toplam Satırlar > Python: + 2 – 0   DOCX: + 0 – 1",
                    )

                    # Başka moda geçince çubuk gizlenmeli
                    dlg.pit_mode_var.set("safe")
                    dlg.on_session_selected(None)
                    root.update()
                    self.assertEqual(dlg.session_diff_totals_frame.winfo_manager(), "")
                    dlg.destroy()
            finally:
                destroy_tk_root(root)
                db = None


if __name__ == "__main__":
    unittest.main()
