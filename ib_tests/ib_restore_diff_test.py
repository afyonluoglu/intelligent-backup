import os
import tempfile
import threading
import time
import unittest
from tkinter import ttk
from unittest.mock import patch
import customtkinter as ctk

from ib_db.ib_database import BackupDatabase
from ib_ui.restore.ib_restore_tabs import RestoreTabsMixin
from ib_ui.restore.ib_version_diff_helpers import (
    TreeviewPythonDiffRunner,
    compute_python_line_diff_summary,
    configure_py_diff_treeview_tags,
)
from ib_core.ib_version_manager import VersionManager


def _destroy_restore_test_root(root):
    """Test penceresindeki bekleyen Tcl after görevlerini temizleyip kökü güvenle kapatır."""
    try:
        for aid in root.tk.call("after", "info"):
            try:
                root.after_cancel(aid)
            except Exception:
                pass
    except Exception:
        pass
    try:
        root.destroy()
    except Exception:
        pass


class TestRestoreSessionDiff(unittest.TestCase):
    """Geri Dön > Oturumda İşlenenler tablosundaki ortak Python satır farkı motorunu doğrulayan izole testler."""

    def test_restore_session_processed_python_diff_vs_previous_version(self):
        """Oturumda İşlenenler tablosunda Python satırı bir önceki versiyona göre hesaplanır ve renklendirilir."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            dst_dir = os.path.join(tmp_dir, "backup")
            ver_dir = os.path.join(dst_dir, "_ib_versions")
            os.makedirs(ver_dir, exist_ok=True)
            v1_path = os.path.join(ver_dir, "v1_mod.py")
            v2_path = os.path.join(ver_dir, "v2_mod.py")
            v3_path = os.path.join(dst_dir, "mod.py")
            with open(v1_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("a = 1\nb = 2\n")
            with open(v2_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("a = 1\nb = 20\nc = 3\n")
            with open(v3_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("a = 99\n")

            s1 = db.start_backup_session("PROFILE", "P1", "C:", {"updated_count": 1}, device_type="DISK")
            s2 = db.start_backup_session("PROFILE", "P1", "C:", {"updated_count": 1}, device_type="DISK")
            db.log_copied_files_batch(s1, [(
                {
                    "name": "mod.py", "rel_path": "mod.py", "dest_folder": dst_dir,
                    "rule_target_dir": dst_dir, "size_bytes": 20,
                    "source_modified_at": "2026-11-24 10:00:00", "action": "UPDATED",
                },
                "SUCCESS",
                "",
            )])
            db.log_file_version({
                "session_id": s1, "profile_name": "P1", "rule_target_dir": dst_dir, "target_folder": dst_dir,
                "relative_path": "mod.py", "file_name": "mod.py", "file_ext": ".py",
                "version_file_path": v1_path, "file_size_bytes": 12, "file_modified_at": "2026-11-24 09:00:00",
                "backup_session_at": "2026-11-24T10:00:00", "archive_reason": "UPDATED",
            })
            db.log_file_version({
                "session_id": s2, "profile_name": "P1", "rule_target_dir": dst_dir, "target_folder": dst_dir,
                "relative_path": "mod.py", "file_name": "mod.py", "file_ext": ".py",
                "version_file_path": v2_path, "file_size_bytes": 20, "file_modified_at": "2026-11-24 10:00:00",
                "backup_session_at": "2026-11-24T11:00:00", "archive_reason": "UPDATED",
            })

            items = VersionManager.get_session_restore_items(db, "P1", s1, mode="session_processed")
            self.assertEqual(len(items), 1)
            self.assertEqual(os.path.normpath(items[0]["source_copy_path"]), os.path.normpath(v1_path))
            self.assertEqual(os.path.normpath(items[0]["session_new_path"]), os.path.normpath(v2_path))

            root = ctk.CTk()
            root.withdraw()
            try:
                tree = ttk.Treeview(root, columns=("file", "status"), show="headings")
                configure_py_diff_treeview_tags(tree)
                rid = tree.insert("", "end", values=("mod.py", items[0]["status_label"]))
                gate = threading.Event()
                orig_fn = compute_python_line_diff_summary

                class _DummyHost(RestoreTabsMixin):
                    pass

                host = _DummyHost()
                host.session_items_map = {rid: items[0]}
                host._session_diff_runner = TreeviewPythonDiffRunner(root, tree, "status")

                with patch(
                    "ib_ui.restore.ib_version_diff_helpers.compute_python_line_diff_summary",
                    side_effect=lambda n, o: (gate.wait(2.0), orig_fn(n, o))[1],
                ):
                    host._start_session_python_diff_worker(items, "session_processed")
                    root.update()
                    self.assertEqual(tree.set(rid, "status"), "Hesaplanıyor...")
                    self.assertEqual(tuple(tree.item(rid, "tags")), ("py_diff_pending",))
                    gate.set()
                    for _ in range(60):
                        root.update()
                        if tree.set(rid, "status") != "Hesaplanıyor...":
                            break
                        time.sleep(0.02)
                self.assertEqual(tree.set(rid, "status"), "+2 eklendi, -1 silindi/değişti")
                self.assertEqual(tuple(tree.item(rid, "tags")), ("py_diff_done",))
                host._session_diff_runner.cancel()
            finally:
                _destroy_restore_test_root(root)

    def test_session_processed_does_not_preselect_all_rows(self):
        """Oturumda İşlenenler modunda satır renklerinin görünmesi için tüm satırlar otomatik seçili gelmez."""
        import types
        from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog

        root = ctk.CTk()
        root.withdraw()
        try:
            sessions_tree = ttk.Treeview(root, columns=("dt",), show="headings")
            s_rid = sessions_tree.insert("", "end", values=("2026-11-24 10:00:00",))
            sessions_tree.selection_set(s_rid)
            items_tree = ttk.Treeview(root, columns=("file", "rel_path", "size", "mtime", "status"), show="headings")

            fake_items = [
                {"file_name": "a.py", "relative_path": "a.py", "size_bytes": 10, "file_modified_at": "-", "status_label": "Güncellendi", "archive_reason": "UPDATED"},
                {"file_name": "new_mod.py", "relative_path": "new_mod.py", "size_bytes": 15, "file_modified_at": "-", "status_label": "🆕 Yeni Eklendi", "archive_reason": "NEW"},
                {"file_name": "new_doc.txt", "relative_path": "new_doc.txt", "size_bytes": 20, "file_modified_at": "-", "status_label": "🆕 Yeni Eklendi", "archive_reason": "NEW"},
            ]
            dummy = types.SimpleNamespace(
                sessions_tree=sessions_tree,
                session_items_tree=items_tree,
                session_row_map={s_rid: {"id": 1, "started_at": "2026-11-24T10:00:00"}},
                session_items_map={},
                db=None,
                pit_mode_var=types.SimpleNamespace(get=lambda: "session_processed"),
                session_detail_title=types.SimpleNamespace(configure=lambda **_kw: None),
                get_selected_profile_name=lambda: "P1",
                _get_session_item_initial_tags=RestoreTabsMixin._get_session_item_initial_tags,
                _start_session_python_diff_worker=lambda *_a, **_kw: None,
                update_diff_summary_bar=lambda: None,
            )
            with patch("ib_ui.restore.ib_restore_dialog.VersionManager.get_session_restore_items", return_value=fake_items):
                RestoreVersionDialog.on_session_selected(dummy, None)
            self.assertEqual(len(items_tree.get_children()), 3)
            self.assertEqual(items_tree.selection(), ())
            tags_by_file = {
                items_tree.item(rid, "values")[0]: tuple(items_tree.item(rid, "tags") or ())
                for rid in items_tree.get_children()
            }
            self.assertEqual(tags_by_file["a.py"], ())
            self.assertEqual(tags_by_file["new_mod.py"], ("session_new_py",))
            self.assertEqual(tags_by_file["new_doc.txt"], ("session_new_other",))
        finally:
            _destroy_restore_test_root(root)

    def test_exact_snapshot_includes_preexisting_skipped_files_and_excludes_future_files(self):
        """Tam Ayna modu ilk yedekten önce mevcut SKIPPED dosyaları dahil eder, gelecek/hariç dosyaları eler."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            dst_root = os.path.join(tmp_dir, "backup_root")
            proj_a = os.path.join(dst_root, "ProjA")
            proj_a_sub = os.path.join(proj_a, "sub")
            proj_b = os.path.join(dst_root, "ProjB")
            ver_dir = os.path.join(dst_root, "_ib_versions", "P1", "S2", "ProjA")
            for d in (proj_a, proj_a_sub, proj_b, ver_dir):
                os.makedirs(d, exist_ok=True)

            db.save_profile(
                profile_name="P1",
                device_name="C:",
                rules=[{
                    "source_path": ["C:", "Src"],
                    "source_display": "C:\\Src",
                    "target_dir": dst_root,
                    "include_mask": "*.*",
                    "exclude_mask": "*.pyc",
                    "include_subfolders": True,
                    "is_active": True,
                }],
                options={"skip_dot_folders": True, "skip_hidden_system": False},
            )

            pre_a = os.path.join(proj_a, "preexisting_skipped.py")
            pre_b = os.path.join(proj_b, "other_preexisting.py")
            changed_live = os.path.join(proj_a, "changed.py")
            changed_v1 = os.path.join(ver_dir, "changed.py")
            future_file = os.path.join(proj_a, "manual_future.py")
            moved_later = os.path.join(proj_a_sub, "moved_later.py")
            deleted_before = os.path.join(proj_a, "deleted_before.py")
            ignored_pyc = os.path.join(proj_a, "ignored.pyc")

            for p, content in [
                (pre_a, "x = 1\n"),
                (pre_b, "y = 2\n"),
                (changed_live, "v = 2\n"),
                (changed_v1, "v = 1\n"),
                (future_file, "f = 9\n"),
                (moved_later, "m = 1\n"),
                (deleted_before, "d = 0\n"),
                (ignored_pyc, "pyc"),
            ]:
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(content)

            t_old = time.mktime((2026, 11, 20, 10, 0, 0, 0, 0, -1))
            t_future = time.mktime((2026, 11, 26, 14, 0, 0, 0, 0, -1))
            for p in (pre_a, pre_b, moved_later, deleted_before, ignored_pyc):
                os.utime(p, (t_old, t_old))
            os.utime(future_file, (t_future, t_future))

            s1 = db.start_backup_session("PROFILE", "P1", "C:", {"new_count": 2}, device_type="DISK")
            s2 = db.start_backup_session("PROFILE", "P1", "C:", {"updated_count": 1, "new_count": 1}, device_type="DISK")
            with db.get_connection() as conn:
                conn.execute(
                    "UPDATE backup_sessions SET started_at = ?, completed_at = ?, status = 'COMPLETED' WHERE id = ?",
                    ("2026-11-26T12:25:21", "2026-11-26T12:25:22", s1),
                )
                conn.execute(
                    "UPDATE backup_sessions SET started_at = ?, completed_at = ?, status = 'COMPLETED' WHERE id = ?",
                    ("2026-11-26T15:50:14", "2026-11-26T15:50:16", s2),
                )
                conn.commit()

            db.log_copied_files_batch(s1, [
                ({
                    "name": "changed.py", "rel_path": "ProjA\\changed.py", "dest_folder": proj_a,
                    "rule_target_dir": dst_root, "size_bytes": 6,
                    "source_modified_at": "2026-11-26 12:20:00", "action": "NEW",
                }, "SUCCESS", ""),
                ({
                    "name": "deleted_before.py", "rel_path": "ProjA\\deleted_before.py", "dest_folder": proj_a,
                    "rule_target_dir": dst_root, "size_bytes": 6,
                    "source_modified_at": "2026-11-20 10:00:00", "action": "DELETED",
                }, "SUCCESS", ""),
            ])
            db.log_copied_files_batch(s2, [
                ({
                    "name": "changed.py", "rel_path": "ProjA\\changed.py", "dest_folder": proj_a,
                    "rule_target_dir": dst_root, "size_bytes": 6,
                    "source_modified_at": "2026-11-26 15:40:00", "action": "UPDATED",
                }, "SUCCESS", ""),
                ({
                    "name": "moved_later.py", "rel_path": "ProjA\\sub\\moved_later.py", "dest_folder": proj_a_sub,
                    "rule_target_dir": dst_root, "size_bytes": 6,
                    "source_modified_at": "2026-11-20 10:00:00", "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.log_file_version({
                "session_id": s2, "profile_name": "P1", "rule_target_dir": dst_root, "target_folder": proj_a,
                "relative_path": "ProjA\\changed.py", "file_name": "changed.py", "file_ext": ".py",
                "version_file_path": changed_v1, "file_size_bytes": 6, "file_modified_at": "2026-11-26 12:20:00",
                "backup_session_at": "2026-11-26T15:50:14", "archive_reason": "UPDATED",
            })

            items = VersionManager.get_session_restore_items(
                db, "P1", s1, mode="point_in_time", include_later_new_files=True
            )
            by_rel = {it["relative_path"].replace("/", "\\"): it for it in items}

            self.assertIn("ProjA\\preexisting_skipped.py", by_rel)
            self.assertEqual(by_rel["ProjA\\preexisting_skipped.py"]["entry_type"], "UNCHANGED_LIVE")
            self.assertNotIn("ProjB\\other_preexisting.py", by_rel)
            self.assertIn("ProjA\\changed.py", by_rel)
            self.assertEqual(
                os.path.normpath(by_rel["ProjA\\changed.py"]["source_copy_path"]),
                os.path.normpath(changed_v1),
            )
            self.assertNotIn("ProjA\\manual_future.py", by_rel)
            self.assertNotIn("ProjA\\ignored.pyc", by_rel)
            self.assertNotIn("ProjA\\deleted_before.py", by_rel)
            self.assertIn("ProjA\\sub\\moved_later.py", by_rel)
            self.assertEqual(by_rel["ProjA\\sub\\moved_later.py"].get("restore_op"), "ARCHIVE_NEW")

            items_all = VersionManager.get_session_restore_items(
                db,
                "P1",
                s1,
                mode="point_in_time",
                include_later_new_files=True,
                include_all_target_folders=True,
            )
            by_rel_all = {it["relative_path"].replace("/", "\\"): it for it in items_all}
            self.assertIn("ProjB\\other_preexisting.py", by_rel_all)

    def test_restore_preview_root_folder_filter_and_disk_check(self):
        """Etki Önizleme penceresi kök klasör filtresiyle yalnızca seçili projeyi işaretler ve disk kontrolünü onayda yapar."""
        from ib_ui.restore.ib_restore_preview_dialog import RestorePreviewDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            src_root = os.path.join(tmp_dir, "src")
            out_root = os.path.join(tmp_dir, "out")
            os.makedirs(os.path.join(src_root, "ProjA"), exist_ok=True)
            os.makedirs(os.path.join(src_root, "ProjB"), exist_ok=True)
            os.makedirs(os.path.join(src_root, "ProjC"), exist_ok=True)
            os.makedirs(out_root, exist_ok=True)

            files = [
                ("ProjA\\a1.py", "a1.py", 100, None),
                ("ProjA\\a2.py", "a2.py", 150, None),
                ("ProjB\\b1.py", "b1.py", 200, None),
                ("root_note.txt", "root_note.txt", 50, None),
                ("ProjC\\later_only.py", "later_only.py", 90, "ARCHIVE_NEW"),
            ]
            entries = []
            for rel, fn, sz, rop in files:
                full = os.path.join(src_root, rel)
                with open(full, "wb") as fh:
                    fh.write(b"x" * sz)
                ent = {
                    "file_name": fn,
                    "relative_path": rel,
                    "size_bytes": sz,
                    "backup_at": "2026-11-26T12:25:21",
                    "source_copy_path": full,
                    "target_file_path": full,
                    "target_folder": os.path.dirname(full),
                    "rule_target_dir": src_root,
                    "can_restore": True,
                }
                if rop:
                    ent["restore_op"] = rop
                entries.append(ent)

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = RestorePreviewDialog(
                    root, db=None, entries=entries, restore_mode="custom", custom_dest_root=out_root
                )
                root.update()
                combo_vals = list(dlg._root_folder_label_to_key.keys())
                self.assertEqual(len(combo_vals), 4)
                self.assertTrue(any("ProjA (2 dosya)" in v for v in combo_vals))
                self.assertTrue(any("ProjB (1 dosya)" in v for v in combo_vals))
                self.assertFalse(any("ProjC" in v for v in combo_vals))
                self.assertEqual(dlg.root_folder_var.get(), "")
                self.assertEqual(len(dlg.preview_tree.get_children()), 0)
                self.assertEqual(len(dlg.row_items), 0)
                self.assertEqual(dlg.confirm_btn.cget("state"), "disabled")

                proj_a_lbl = next(v for v in combo_vals if "ProjA (2 dosya)" in v)
                dlg._on_root_folder_changed(proj_a_lbl)
                self.assertEqual(len(dlg.preview_tree.get_children()), 2)
                self.assertEqual(dlg.confirm_btn.cget("state"), "normal")
                checked_rels = [it["rel_path"] for it in dlg.row_items if it["checked"]]
                self.assertEqual(checked_rels, ["ProjA\\a1.py", "ProjA\\a2.py"])

                seen_tasks = []

                def _fake_disk_check(tasks):
                    seen_tasks.extend(tasks)
                    return [{"drive": "C:", "required_bytes": 999, "free_bytes": 10}]

                with patch("ib_ui.restore.ib_restore_preview_dialog.check_disk_space_for_tasks", side_effect=_fake_disk_check), \
                     patch("ib_ui.restore.ib_restore_preview_dialog.messagebox.showwarning") as mock_warn:
                    dlg._execute_confirmed_restore()
                    self.assertEqual(len(seen_tasks), 2)
                    self.assertEqual(sum(sz for _, sz in seen_tasks), 250)
                    mock_warn.assert_called_once()
                    self.assertFalse(getattr(dlg, "_is_restoring", False))

                dlg.destroy()
            finally:
                _destroy_restore_test_root(root)

    def test_exact_snapshot_renders_single_summary_row_and_collects_all_items(self):
        """Tam Ayna modunda sağ tabloda yalnızca tek özet satır gösterilir ama geri dönüşte tüm dosyalar iletilir."""
        import types
        from ib_ui.restore.ib_restore_actions import RestoreActionsMixin
        from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog

        root = ctk.CTk()
        root.withdraw()
        try:
            items_tree = ttk.Treeview(root, columns=("file", "rel_path", "size", "mtime", "status"), show="headings")
            fake_items = [
                {"file_name": "a.py", "relative_path": "ProjA\\a.py", "size_bytes": 100, "can_restore": True},
                {"file_name": "b.py", "relative_path": "ProjB\\b.py", "size_bytes": 200, "can_restore": True},
                {"file_name": "c.py", "relative_path": "ProjC\\c.py", "size_bytes": 50, "can_restore": True, "restore_op": "ARCHIVE_NEW"},
            ]
            title_texts = []
            dummy = types.SimpleNamespace(
                session_items_tree=items_tree,
                session_items_map={},
                _exact_snapshot_items=[],
                pit_mode_var=types.SimpleNamespace(get=lambda: "exact_snapshot"),
                tabview=types.SimpleNamespace(get=lambda: "📅 Tarih"),
                session_detail_title=types.SimpleNamespace(configure=lambda **kw: title_texts.append(kw.get("text", ""))),
                update_diff_summary_bar=lambda: None,
            )
            RestoreVersionDialog._populate_session_items_tree(dummy, fake_items, "2026-11-26 12:25:21", "exact_snapshot")
            rows = items_tree.get_children()
            self.assertEqual(len(rows), 1)
            self.assertIn("3 Dosya", items_tree.item(rows[0], "values")[0])
            self.assertEqual(dummy.session_items_map[rows[0]]["entry_type"], "SNAPSHOT_SUMMARY")

            collected = RestoreActionsMixin._collect_selected_restore_entries(dummy)
            self.assertEqual(len(collected), 3)
        finally:
            _destroy_restore_test_root(root)

    def test_version_diff_dialog_syncs_position_to_parent(self):
        """Yan Yana Karşılaştır penceresi rastgele konumda değil, üst pencereye hizalanarak açılır."""
        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            f_old = os.path.join(tmp_dir, "old.py")
            f_new = os.path.join(tmp_dir, "new.py")
            with open(f_old, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
            with open(f_new, "w", encoding="utf-8") as fh:
                fh.write("x = 2\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                entry = {
                    "file_name": "mod.py",
                    "source_copy_path": f_old,
                    "target_file_path": f_new,
                    "size_bytes": 6,
                }
                with patch("ib_ui.restore.ib_version_diff_dialog.sync_window_to_parent") as mock_sync:
                    dlg = VersionDiffPreviewDialog(root, entry)
                    mock_sync.assert_called_once()
                    self.assertIs(mock_sync.call_args[0][0], dlg)
                    self.assertIs(mock_sync.call_args[0][1], root)
                    dlg.destroy()
            finally:
                _destroy_restore_test_root(root)

    def test_python_code_runner_closes_stdin_pipe_without_resource_warning(self):
        """PythonCodeRunner alt süreç bittiğinde proc.stdin borusunu kapatır ve ResourceWarning üretmez."""
        import gc
        import warnings
        from ib_editor.ib_py_runner import PythonCodeRunner

        with tempfile.TemporaryDirectory() as tmp_dir:
            script = os.path.join(tmp_dir, "ok.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write("print('ok')\n")

            runner = PythonCodeRunner()
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ResourceWarning)
                self.assertTrue(runner.start(script))
                deadline = time.monotonic() + 5.0
                while runner.is_running and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertFalse(runner.is_running)
                gc.collect()
            res_warns = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(res_warns, [])

    def test_editor_window_shortcut_lambdas_accept_optional_event(self):
        """PyEditorMenuMixin._bind_window_shortcuts içindeki tüm lambda geri çağrıları argümansız da çağrılabilir."""
        from ib_editor.ib_py_menu_mixin import PyEditorMenuMixin

        bound = []

        def _noop(*_a, **_kw):
            return None

        class _DummyEditor(PyEditorMenuMixin):
            font_size = 13
            read_only = False
            console_panel = type("_C", (), {"clear_output": staticmethod(_noop)})()

            def bind(self, seq, fn):
                bound.append((seq, fn))

            def __getattr__(self, _name):
                return _noop

        _DummyEditor()._bind_window_shortcuts()
        handlers = [(seq, fn) for seq, fn in bound if getattr(fn, "__name__", "") in ("<lambda>", "_guarded_handler")]
        self.assertGreater(len(handlers), 20)
        for _seq, fn in handlers:
            fn()

    def test_deleted_analysis_badge_visibility_and_checkbox_dialog(self):
        """Silinen analiz rozeti yalnızca version_protect_deleted açıkken görünür ve tıklanınca onay kutulu açılır."""
        import types
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
        from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin

        root = ctk.CTk()
        root.withdraw()
        try:
            wrap = ctk.CTkFrame(root)
            wrap.pack()
            badge = ctk.CTkLabel(wrap, text="Silinen: 0 (0 B)")
            dummy = types.SimpleNamespace(
                badge_deleted=badge,
                last_analysis_summary={
                    "tasks": [
                        {"name": "new.py", "rel_path": "new.py", "size_bytes": 10, "size_str": "10 B", "action": "NEW"},
                        {"name": "old.py", "rel_path": "old.py", "size_bytes": 25, "size_str": "25 B", "action": "DELETED"},
                    ]
                },
            )
            MobileExplorerActionsMixin.update_deleted_badge_visibility(dummy, prof=None)
            self.assertEqual(badge.winfo_manager(), "")
            MobileExplorerActionsMixin.update_deleted_badge_visibility(
                dummy, prof={"options": {"versioning_enabled": True, "version_protect_deleted": False}}
            )
            self.assertEqual(badge.winfo_manager(), "")
            MobileExplorerActionsMixin.update_deleted_badge_visibility(
                dummy, prof={"options": {"versioning_enabled": True, "version_protect_deleted": True}}
            )
            self.assertEqual(badge.winfo_manager(), "pack")
            MobileExplorerActionsMixin.update_deleted_badge_visibility(dummy, prof=None)
            self.assertEqual(badge.winfo_manager(), "")

            dlg = AnalysisCategoryDialog(
                root,
                title="🗑️ Silinen Dosyalar",
                items=[dummy.last_analysis_summary["tasks"][1]],
                category_key="DELETED",
            )
            self.assertTrue(dlg._has_checkboxes)
            self.assertEqual(len(dlg.tree.get_children()), 1)
            self.assertEqual(dlg.select_all_btn.cget("text"), "+")
            self.assertEqual(dlg.clear_all_btn.cget("text"), "−")
            dlg.set_all_visible(False)
            self.assertFalse(dummy.last_analysis_summary["tasks"][1]["selected"])
            dlg.set_all_visible(True)
            self.assertTrue(dummy.last_analysis_summary["tasks"][1]["selected"])
            dlg.destroy()
        finally:
            _destroy_restore_test_root(root)

    def test_exact_snapshot_tracked_scope_checkbox_and_case_insensitive_groups(self):
        """Tam Ayna varsayılan olarak logs ∪ versions projelerini kapsar, onay kutusu görünürlüğü ve harf duyarsız gruplama çalışır."""
        import types
        from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
        from ib_ui.restore.ib_restore_preview_dialog import RestorePreviewDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "scope.db"))
            dst_root = os.path.join(tmp_dir, "backup_root")
            for sub in ("LogOnlyProj", "VerOnlyProj", "UntrackedProj", "_ib_versions\\P2\\S1\\VerOnlyProj"):
                os.makedirs(os.path.join(dst_root, sub), exist_ok=True)
            db.save_profile(
                profile_name="P2",
                device_name="C:",
                rules=[{
                    "source_path": ["C:", "Src"], "source_display": "C:\\Src",
                    "target_dir": dst_root, "include_mask": "*.*", "exclude_mask": "",
                    "include_subfolders": True, "is_active": True,
                }],
                options={"skip_dot_folders": True, "skip_hidden_system": False},
            )
            t_old = time.mktime((2026, 11, 20, 10, 0, 0, 0, 0, -1))
            files_to_create = [
                os.path.join(dst_root, "LogOnlyProj", "first.py"),
                os.path.join(dst_root, "LogOnlyProj", "preexisting.py"),
                os.path.join(dst_root, "VerOnlyProj", "keep.py"),
                os.path.join(dst_root, "UntrackedProj", "external.py"),
                os.path.join(dst_root, "_ib_versions", "P2", "S1", "VerOnlyProj", "old.py"),
            ]
            for fp in files_to_create:
                with open(fp, "w", encoding="utf-8") as fh:
                    fh.write("x = 1\n")
                os.utime(fp, (t_old, t_old))

            s1 = db.start_backup_session("PROFILE", "P2", "C:", {"new_count": 1}, device_type="DISK")
            with db.get_connection() as conn:
                conn.execute(
                    "UPDATE backup_sessions SET started_at = ?, completed_at = ?, status = 'COMPLETED' WHERE id = ?",
                    ("2026-11-26T12:00:00", "2026-11-26T12:00:01", s1),
                )
                conn.commit()
            db.log_copied_files_batch(s1, [
                ({
                    "name": "first.py", "rel_path": "LogOnlyProj\\first.py",
                    "dest_folder": os.path.join(dst_root, "LogOnlyProj"),
                    "rule_target_dir": dst_root, "size_bytes": 6,
                    "source_modified_at": "2026-11-20 10:00:00", "action": "NEW",
                }, "SUCCESS", ""),
            ])
            db.log_file_version({
                "session_id": s1, "profile_name": "P2", "rule_target_dir": dst_root,
                "target_folder": os.path.join(dst_root, "VerOnlyProj"),
                "relative_path": "VerOnlyProj\\old.py", "file_name": "old.py", "file_ext": ".py",
                "version_file_path": os.path.join(dst_root, "_ib_versions", "P2", "S1", "VerOnlyProj", "old.py"),
                "file_size_bytes": 6, "file_modified_at": "2026-11-20 10:00:00",
                "backup_session_at": "2026-11-26T12:00:00", "archive_reason": "UPDATED",
            })

            tracked = VersionManager.get_session_restore_items(
                db, "P2", s1, mode="point_in_time", include_later_new_files=True, include_all_target_folders=False
            )
            tracked_rels = {it["relative_path"].replace("/", "\\") for it in tracked}
            self.assertIn("LogOnlyProj\\preexisting.py", tracked_rels)
            self.assertIn("VerOnlyProj\\keep.py", tracked_rels)
            self.assertNotIn("UntrackedProj\\external.py", tracked_rels)

            all_items = VersionManager.get_session_restore_items(
                db, "P2", s1, mode="point_in_time", include_later_new_files=True, include_all_target_folders=True
            )
            all_rels = {it["relative_path"].replace("/", "\\") for it in all_items}
            self.assertIn("UntrackedProj\\external.py", all_rels)

            root = ctk.CTk()
            root.withdraw()
            try:
                wrap = ctk.CTkFrame(root)
                wrap.pack()
                scope_bar = ctk.CTkFrame(wrap)
                si_wrap = ctk.CTkFrame(wrap)
                si_wrap.pack()
                dummy_ui = types.SimpleNamespace(snapshot_scope_bar=scope_bar, _si_wrap=si_wrap)
                RestoreVersionDialog._update_snapshot_scope_bar_visibility(dummy_ui, "session_processed")
                self.assertEqual(scope_bar.winfo_manager(), "")
                RestoreVersionDialog._update_snapshot_scope_bar_visibility(dummy_ui, "exact_snapshot")
                self.assertEqual(scope_bar.winfo_manager(), "pack")
                RestoreVersionDialog._update_snapshot_scope_bar_visibility(dummy_ui, "safe")
                self.assertEqual(scope_bar.winfo_manager(), "")

                out_dir = os.path.join(tmp_dir, "out")
                os.makedirs(out_dir, exist_ok=True)
                entries = [
                    {
                        "file_name": "a.py", "relative_path": "python_program_manager\\a.py",
                        "source_copy_path": files_to_create[0], "target_file_path": files_to_create[0],
                        "rule_target_dir": dst_root, "size_bytes": 6, "backup_at": "2026-11-26 12:00:00",
                    },
                    {
                        "file_name": "b.py", "relative_path": "Python_program_manager\\b.py",
                        "source_copy_path": files_to_create[1], "target_file_path": files_to_create[1],
                        "rule_target_dir": dst_root, "size_bytes": 6, "backup_at": "2026-11-26 12:00:00",
                    },
                    {
                        "file_name": "c.py", "relative_path": "Timer\\c.py",
                        "source_copy_path": files_to_create[2], "target_file_path": files_to_create[2],
                        "rule_target_dir": dst_root, "size_bytes": 6, "backup_at": "2026-11-26 12:00:00",
                    },
                ]
                dlg = RestorePreviewDialog(root, db, entries, restore_mode="custom", custom_dest_root=out_dir)
                labels = list(dlg._root_folder_label_to_key.keys())
                self.assertEqual(len(labels), 3)
                self.assertTrue(any("📁 Python_program_manager (2 dosya)" == lbl for lbl in labels))
                dlg.destroy()
            finally:
                _destroy_restore_test_root(root)

    def test_restore_dialog_destroy_binding_handles_zero_arg_callback(self):
        """RestoreVersionDialog açılış ve Destroy bağlamasının argümansız callback dahil TypeError üretmediğini doğrular."""
        from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test_destroy.db"))
            root = ctk.CTk()
            root.withdraw()
            try:
                captured = {}
                orig_bind = RestoreVersionDialog.bind

                def _spy_bind(self_w, sequence=None, func=None, add=None):
                    if sequence == "<Destroy>" and callable(func):
                        captured["destroy_cb"] = func
                    return orig_bind(self_w, sequence, func, add)

                with patch.object(RestoreVersionDialog, "bind", _spy_bind):
                    rst = RestoreVersionDialog(root, db)
                root.update()
                self.assertIn("destroy_cb", captured)
                with patch.object(rst._session_diff_runner, "cancel") as m_cancel:
                    captured["destroy_cb"]()
                    m_cancel.assert_called_once()
                rst.destroy()
                root.update()
            finally:
                _destroy_restore_test_root(root)


if __name__ == "__main__":
    unittest.main()
