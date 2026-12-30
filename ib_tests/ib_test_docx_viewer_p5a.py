"""Word (.docx) Okuyucu Paket-5A (yedek sürüm geçmişi, karşılaştırma, 7 başlıklı üst menü ve sade araç çubuğu) testleri."""

from contextlib import contextmanager
import os
import sqlite3
import tempfile
import unittest
from unittest import mock
import zipfile

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.viewers.ib_docx_version_mixin import build_version_diff_entry, query_docx_backup_versions
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog


def _write_minimal_docx(out_path: str, text: str = "Paket 5A ornek metin.") -> None:
    """Testler için en az boyutlu geçerli .docx dosyası üretir."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>'
    )
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/document.xml", doc_xml)


class _FakeVersionDb:
    """Sürüm geçmişi sorguları için geçici SQLite veritabanı sarmalayıcısı."""

    def __init__(self, db_path: str, profiles=None):
        self.db_path = db_path
        self._profiles = list(profiles or [])
        self._settings = {}
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS file_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER,
                    profile_name TEXT,
                    rule_target_dir TEXT,
                    target_folder TEXT,
                    relative_path TEXT,
                    file_name TEXT,
                    version_file_path TEXT,
                    file_size_bytes INTEGER,
                    file_modified_at TEXT,
                    backup_session_at TEXT,
                    archive_reason TEXT,
                    is_deleted INTEGER DEFAULT 0
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    @contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def get_all_profiles(self):
        return list(self._profiles)

    def get_setting(self, key, default=None):
        return self._settings.get(key, default)

    def set_setting(self, key, val):
        self._settings[key] = str(val)


def _seed_versions(db: _FakeVersionDb, src_root: str, tgt_root: str, ver1: str, ver2: str, live_doc: str) -> None:
    """Örnek iki yedek sürüm ve bir kendisiyle çakışan satırı veritabanına ekler."""
    with db.get_connection() as conn:
        conn.executemany(
            """
            INSERT INTO file_versions (
                session_id, profile_name, rule_target_dir, target_folder,
                relative_path, file_name, version_file_path, file_size_bytes,
                file_modified_at, backup_session_at, archive_reason, is_deleted
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            [
                (10, "IsBelgeleri", tgt_root, tgt_root, "Rapor\\sozlesme.docx", "sozlesme.docx", ver1, 1024, "2026-12-01 10:00", "2026-12-01 10:05", "UPDATED"),
                (11, "IsBelgeleri", tgt_root, tgt_root, "Rapor\\sozlesme.docx", "sozlesme.docx", ver2, 2048, "2026-12-05 14:00", "2026-12-05 14:05", "PRE_RESTORE"),
                (12, "IsBelgeleri", tgt_root, tgt_root, "Rapor\\sozlesme.docx", "sozlesme.docx", live_doc, 2200, "2026-12-06 09:00", "2026-12-06 09:05", "UPDATED"),
            ],
        )
        conn.commit()


def _collect_menu_labels(menu) -> list:
    """Tkinter Menu altındaki tüm komut/altmenü etiketlerini düz liste olarak toplar."""
    end_idx = menu.index("end")
    if end_idx is None:
        return []
    out = []
    for i in range(end_idx + 1):
        mtype = menu.type(i)
        if mtype in ("command", "cascade", "checkbutton", "radiobutton"):
            out.append(str(menu.entrycget(i, "label")))
    return out


class TestDocxViewerPaket5A(unittest.TestCase):
    """Paket-5A sürüm geçmişi, karşılaştırma, üst menü çubuğu ve sade araç çubuğu testleri."""

    def test_query_docx_backup_versions_and_diff_entry(self):
        """file_versions sorgusunun önceki sürümleri en yeniden eskiye döndürdüğünü ve self-match elediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            src_root = os.path.join(tmp, "Kaynak")
            tgt_root = os.path.join(tmp, "Hedef")
            ver_dir = os.path.join(tgt_root, "_ib_versions")
            os.makedirs(os.path.join(src_root, "Rapor"), exist_ok=True)
            os.makedirs(ver_dir, exist_ok=True)

            live_doc = os.path.join(src_root, "Rapor", "sozlesme.docx")
            ver1 = os.path.join(ver_dir, "sozlesme_v1.docx")
            ver2 = os.path.join(ver_dir, "sozlesme_v2.docx")
            _write_minimal_docx(live_doc, "Guncel surum")
            _write_minimal_docx(ver1, "Eski surum 1")
            _write_minimal_docx(ver2, "Eski surum 2")

            db = _FakeVersionDb(
                os.path.join(tmp, "test.db"),
                profiles=[{"name": "IsBelgeleri", "rules": [{"source_dir": src_root, "target_dir": tgt_root}]}],
            )
            _seed_versions(db, src_root, tgt_root, ver1, ver2, live_doc)

            versions = query_docx_backup_versions(db, live_doc)
            self.assertEqual(len(versions), 2)
            self.assertEqual(versions[0]["version_file_path"], os.path.normpath(ver2))
            self.assertEqual(versions[1]["version_file_path"], os.path.normpath(ver1))
            self.assertTrue(all(v["exists_on_disk"] for v in versions))

            entry = build_version_diff_entry(ver2, live_doc, meta=versions[0])
            self.assertEqual(entry["source_copy_path"], os.path.normpath(ver2))
            self.assertEqual(entry["live_source_path"], os.path.normpath(live_doc))
            self.assertEqual(entry["file_name"], "sozlesme.docx")

    def test_viewer_version_badge_and_comparison_dispatch(self):
        """Meta şeritte yedek sürüm rozetini, seçici penceresini ve dahili / MS Word karşılaştırmasını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                src_root = os.path.join(tmp, "Kaynak")
                tgt_root = os.path.join(tmp, "Hedef")
                os.makedirs(os.path.join(src_root, "Rapor"), exist_ok=True)
                os.makedirs(tgt_root, exist_ok=True)

                live_doc = os.path.join(src_root, "Rapor", "sozlesme.docx")
                ver1 = os.path.join(tgt_root, "sozlesme_v1.docx")
                ver2 = os.path.join(tgt_root, "sozlesme_v2.docx")
                disk_other = os.path.join(tmp, "referans.docx")
                _write_minimal_docx(live_doc, "Guncel")
                _write_minimal_docx(ver1, "V1")
                _write_minimal_docx(ver2, "V2")
                _write_minimal_docx(disk_other, "Referans")

                db = _FakeVersionDb(
                    os.path.join(tmp, "ui.db"),
                    profiles=[{"name": "IsBelgeleri", "rules": [{"source_dir": src_root, "target_dir": tgt_root}]}],
                )
                _seed_versions(db, src_root, tgt_root, ver1, ver2, live_doc)
                root.db = db

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, live_doc, {"name": "sozlesme.docx"})
                root.update()

                self.assertEqual(dlg._version_badge_btn.cget("text"), "🕒 2 Yedek Sürüm")
                self.assertTrue(bool(dlg._version_badge_btn.winfo_manager()))

                picker = dlg.open_version_history_picker()
                root.update()
                self.assertEqual(len(picker.version_tree.get_children()), 2)

                with mock.patch("ib_ui.restore.ib_version_diff_dialog.VersionDiffPreviewDialog") as mock_diff:
                    ok_int = dlg.compare_with_backup_version(dlg._backup_versions[0], use_word_com=False)
                self.assertTrue(ok_int)
                mock_diff.assert_called_once()
                self.assertEqual(mock_diff.call_args[0][1]["source_copy_path"], os.path.normpath(ver2))

                with mock.patch("ib_ui.viewers.ib_docx_version_mixin.open_word_com_comparison", return_value=(True, "Word açıldı.")) as mock_word:
                    self.assertTrue(dlg.compare_with_disk_docx(other_path=disk_other, use_word_com=True))
                mock_word.assert_called_once_with(os.path.normpath(disk_other), os.path.normpath(live_doc), display_name="sozlesme.docx")

                dlg.destroy()
                root.update()
                self.assertIsNone(dlg._version_picker_win)
        finally:
            destroy_tk_root(root)

    def test_docx_menubar_structure_and_exclusions(self):
        """7 düzenli üst menüyü ve kullanıcı kararıyla hariç tutulan öğelerin yokluğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "menu.docx")
                _write_minimal_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "menu.docx"})
                root.update()

                top_labels = _collect_menu_labels(dlg.menubar)
                self.assertEqual(top_labels, ["Dosya", "Düzen", "Görünüm", "Git", "Araçlar", "Dışa Aktar", "Yardım"])

                all_sub_labels = (
                    _collect_menu_labels(dlg.file_menu)
                    + _collect_menu_labels(dlg.edit_menu)
                    + _collect_menu_labels(dlg.view_menu)
                    + _collect_menu_labels(dlg.go_menu)
                    + _collect_menu_labels(dlg.tools_menu)
                    + _collect_menu_labels(dlg.export_menu)
                    + _collect_menu_labels(dlg.help_menu)
                )
                joined = " | ".join(all_sub_labels).lower()
                self.assertNotIn("başka word dosyası aç", joined)
                self.assertNotIn("düz metin", joined)
                self.assertNotIn(".txt", joined)
                self.assertIn("pdf olarak dışa aktar (.pdf)...", joined)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_simplified_toolbar_preserves_controls(self):
        """Sadeleştirilmiş araç çubuğunda tüm düğme özniteliklerinin kompakt genişlikle korunduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "toolbar.docx")
                _write_minimal_docx(docx_path)
                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "toolbar.docx"})
                root.update()

                for attr in ("toc_btn", "reload_btn", "help_btn", "font_combo", "copy_btn", "export_menu_btn", "folder_btn", "word_open_btn", "close_btn"):
                    self.assertIsNotNone(getattr(dlg, attr, None))
                self.assertLessEqual(int(dlg.toc_btn.cget("width")), 40)
                self.assertLessEqual(int(dlg.reload_btn.cget("width")), 40)
                self.assertLessEqual(int(dlg.copy_btn.cget("width")), 40)

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_compare_two_past_backup_versions_internal_and_word_com(self):
        """Sürüm seçicide 2 geçmiş sürüm seçildiğinde kronolojik sırayla kendi aralarında karşılaştırıldığını doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                src_root = os.path.join(tmp, "Kaynak")
                tgt_root = os.path.join(tmp, "Hedef")
                os.makedirs(os.path.join(src_root, "Rapor"), exist_ok=True)
                os.makedirs(tgt_root, exist_ok=True)

                live_doc = os.path.join(src_root, "Rapor", "sozlesme.docx")
                ver1 = os.path.join(tgt_root, "sozlesme_v1.docx")
                ver2 = os.path.join(tgt_root, "sozlesme_v2.docx")
                _write_minimal_docx(live_doc, "Guncel")
                _write_minimal_docx(ver1, "V1")
                _write_minimal_docx(ver2, "V2")

                db = _FakeVersionDb(
                    os.path.join(tmp, "two_ver.db"),
                    profiles=[{"name": "IsBelgeleri", "rules": [{"source_dir": src_root, "target_dir": tgt_root}]}],
                )
                _seed_versions(db, src_root, tgt_root, ver1, ver2, live_doc)
                root.db = db

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, live_doc, {"name": "sozlesme.docx"})
                root.update()

                picker = dlg.open_version_history_picker()
                root.update()
                iids = picker.version_tree.get_children()
                self.assertEqual(len(iids), 2)
                picker.version_tree.selection_set((iids[0], iids[1]))
                picker.version_tree.event_generate("<<TreeviewSelect>>")
                root.update()
                self.assertEqual(picker._internal_compare_btn.cget("text"), "⚖️ Seçili 2 Sürümü Karşılaştır")

                with mock.patch("ib_ui.restore.ib_version_diff_dialog.VersionDiffPreviewDialog") as mock_diff:
                    picker._internal_compare_btn.invoke()
                mock_diff.assert_called_once()
                entry = mock_diff.call_args[0][1]
                self.assertEqual(entry["source_copy_path"], os.path.normpath(ver1))
                self.assertEqual(entry["live_source_path"], os.path.normpath(ver2))
                self.assertEqual(entry["left_title"], "⏪ Seçili Eski Yedek Sürüm")
                self.assertEqual(entry["right_title"], "⏩ Seçili Yeni Yedek Sürüm")

                with mock.patch("ib_ui.viewers.ib_docx_version_mixin.open_word_com_comparison", return_value=(True, "Word açıldı.")) as mock_word:
                    ok_w = dlg.compare_two_backup_versions(dlg._backup_versions[0], dlg._backup_versions[1], use_word_com=True)
                self.assertTrue(ok_w)
                mock_word.assert_called_once_with(os.path.normpath(ver1), os.path.normpath(ver2), display_name="sozlesme.docx")

                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_viewer_remembers_sidebar_width_in_db(self):
        """Word okuyucunun sol panel genişliğini ayarlardan yükleyip sash değişiminde kalıcı kaydettiğini doğrular."""
        class _SettingsDb:
            def __init__(self, initial=None):
                self.store = dict(initial or {})

            def get_setting(self, key, default=""):
                return self.store.get(key, default)

            def set_setting(self, key, value):
                self.store[key] = str(value)

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                docx_path = os.path.join(tmp, "sidebar_w.docx")
                _write_minimal_docx(docx_path, "Baslik")
                db = _SettingsDb({"docx_viewer_sidebar_width": "360"})
                root.db = db

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = DocxViewerDialog(root, docx_path, {"name": "sidebar_w.docx"})
                root.update()
                self.assertEqual(dlg._sidebar_saved_width, 360)

                with mock.patch("ib_ui.viewers.ib_docx_viewer_dialog.measure_docx_sidebar_width", return_value=415):
                    dlg._on_sidebar_sash_release()
                self.assertEqual(db.store.get("docx_viewer_sidebar_width"), "415")

                dlg.destroy()
                root.update()

                with mock.patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg2 = DocxViewerDialog(root, docx_path, {"name": "sidebar_w.docx"})
                root.update()
                self.assertEqual(dlg2._sidebar_saved_width, 415)
                dlg2.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
