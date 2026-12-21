"""Profil maske liste yöneticisi ve arama/gezgin seçimlerini profile ekleme test paketi."""

import os
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from ib_core.ib_backup_filters import BackupFilterMixin
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_core.ib_src_engine import SearchResultItem
from ib_ui.dialogs.ib_mask_list_dialog import (
    MaskListEditorDialog,
    classify_mask_item_status,
    format_mask_btn_label,
    format_mask_summary,
    join_mask_items,
    parse_mask_items,
)
from ib_ui.dialogs.ib_profile_selection_bridge import (
    build_folder_grouped_rules,
    extract_item_records_for_profile,
    open_profile_dialog_for_selected_items,
    resolve_selected_folder_for_profile,
)
from ib_ui.dialogs.ib_profile_validators import ProfileValidationMixin


class ProfileMaskListTests(unittest.TestCase):
    """Maske ayrıştırma, özetleme, klasör bazlı kural gruplama ve sanal sekme çözümlerini test eder."""

    def test_mask_parsing_joining_and_summary_helpers(self):
        """Virgüllü dosya adlarını bozmadan noktalı virgül öncelikli ayrıştırma ve özetlemeyi doğrular."""
        self.assertEqual(parse_mask_items("*.jpg, *.png"), ["*.jpg", "*.png"])
        self.assertEqual(
            parse_mask_items("Rapor, 2026.docx; Ozet.docx"),
            ["Rapor, 2026.docx", "Ozet.docx"],
        )
        self.assertEqual(
            join_mask_items(["Rapor, 2026.docx"], default_if_empty="*.*"),
            "Rapor, 2026.docx;",
        )
        self.assertEqual(
            join_mask_items(["a.docx", "A.DOCX", "b.pdf"], default_if_empty="*.*"),
            "a.docx; b.pdf",
        )
        self.assertEqual(join_mask_items([], default_if_empty="*.*"), "*.*")
        self.assertEqual(format_mask_summary("a.docx; b.docx"), "a.docx; b.docx")
        self.assertEqual(
            format_mask_summary("a.docx; b.docx; c.docx; d.docx"),
            "📋 4 öğe (a.docx, b.docx...)",
        )
        self.assertEqual(format_mask_btn_label("a.docx"), "📋 Liste")
        self.assertEqual(format_mask_btn_label("a.docx; b.docx; c.docx"), "📋 3 öğe")

    def test_backup_filters_and_validator_with_comma_and_bracket_filenames(self):
        """Yedekleme filtresi ve doğrulayıcı virgül ve köşeli parantez içeren birebir dosya adlarını desteklemelidir."""
        self.assertTrue(
            BackupFilterMixin.should_include_file(
                "Rapor, 2026.docx", "Rapor, 2026.docx", "Rapor, 2026.docx;", ""
            )
        )
        self.assertFalse(
            BackupFilterMixin.should_include_file(
                "Baska.docx", "Baska.docx", "Rapor, 2026.docx;", ""
            )
        )
        self.assertTrue(
            BackupFilterMixin.should_include_file(
                "Not [1].docx", "Not [1].docx", "Not [1].docx; Ozet.docx", ""
            )
        )
        self.assertTrue(
            BackupFilterMixin.should_include_file(
                "foto.JPG", "foto.JPG", "*.jpg, *.png", ""
            )
        )
        self.assertTrue(
            ProfileValidationMixin._is_valid_mask_text("Rapor, 2026.docx; Not [1].docx")
        )
        self.assertFalse(ProfileValidationMixin._is_valid_mask_text("bad<name>.docx"))

    def test_classify_mask_item_status_in_temp_dir(self):
        """Kaynak klasörde mevcut/eksik dosya ve joker maske durumlarını doğru sınıflandırmalıdır."""
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "mevcut.docx"), "w", encoding="utf-8") as fh:
                fh.write("x")
            self.assertEqual(classify_mask_item_status("*.docx", tmp), "🔎 Maske")
            self.assertEqual(classify_mask_item_status("mevcut.docx", tmp), "✅ Mevcut")
            self.assertEqual(classify_mask_item_status("silinmis.docx", tmp), "⚠️ Kaynakta yok")
            self.assertEqual(classify_mask_item_status("mevcut.docx", ""), "📄 Dosya")

    def test_extract_records_and_build_folder_grouped_rules_option_a(self):
        """Farklı alt klasörlerden seçilen öğeler her klasör için ayrı kural (Seçenek A) üretmelidir."""
        with tempfile.TemporaryDirectory() as tmp:
            doc_dir = os.path.join(tmp, "DOC")
            sub_dir = os.path.join(doc_dir, "Alt")
            extra_dir = os.path.join(doc_dir, "YedekKlasor")
            os.makedirs(sub_dir, exist_ok=True)
            os.makedirs(extra_dir, exist_ok=True)
            f1 = os.path.join(doc_dir, "a,1.docx")
            f2 = os.path.join(doc_dir, "b.docx")
            f3 = os.path.join(sub_dir, "c.pdf")
            arc = os.path.join(doc_dir, "arsiv.zip")
            for fp in (f1, f2, f3, arc):
                with open(fp, "w", encoding="utf-8") as fh:
                    fh.write("ok")

            raw = [
                SearchResultItem(
                    name="a,1.docx", full_path=f1, parent_dir=doc_dir,
                    rel_dir=".", rel_path="a,1.docx", is_folder=False,
                    file_type="DOCX", size_bytes=2, size_display="2 B",
                    mtime_ts=0.0, date_display="-",
                ),
                SearchResultItem(
                    name="b.docx", full_path=f2, parent_dir=doc_dir,
                    rel_dir=".", rel_path="b.docx", is_folder=False,
                    file_type="DOCX", size_bytes=2, size_display="2 B",
                    mtime_ts=0.0, date_display="-",
                ),
                SearchResultItem(
                    name="c.pdf", full_path=f3, parent_dir=sub_dir,
                    rel_dir="Alt", rel_path="Alt\\c.pdf", is_folder=False,
                    file_type="PDF", size_bytes=2, size_display="2 B",
                    mtime_ts=0.0, date_display="-",
                ),
                SearchResultItem(
                    name="ic.txt", full_path=f"{arc}::ic.txt", parent_dir=doc_dir,
                    rel_dir=".", rel_path="arsiv.zip::ic.txt", is_folder=False,
                    file_type="ZIP", size_bytes=2, size_display="2 B",
                    mtime_ts=0.0, date_display="-",
                    is_archive_member=True, archive_path=arc, member_name="ic.txt",
                ),
                {
                    "name": "YedekKlasor",
                    "full_path": extra_dir,
                    "parent_dir": doc_dir,
                    "is_folder": True,
                },
            ]
            recs = extract_item_records_for_profile(raw)
            rules = build_folder_grouped_rules(recs, target_dir="D:\\Yedek")

            self.assertEqual(len(rules), 3)
            folder_rule = next(r for r in rules if r["source_display"] == extra_dir)
            self.assertEqual(folder_rule["include_mask"], "*.*")
            self.assertTrue(folder_rule["include_subfolders"])

            doc_rule = next(r for r in rules if r["source_display"] == doc_dir)
            self.assertEqual(doc_rule["include_mask"], "a,1.docx; b.docx; arsiv.zip")
            self.assertFalse(doc_rule["include_subfolders"])

            sub_rule = next(r for r in rules if r["source_display"] == sub_dir)
            self.assertEqual(sub_rule["include_mask"], "c.pdf")
            self.assertFalse(sub_rule["include_subfolders"])

    def test_resolve_selected_folder_for_profile_uses_search_feed_item_not_stale_tree(self):
        """Sanal arama sekmesinde 'Klasörü Profile Ekle' eski sol ağaç yerine seçili öğenin klasörünü almalıdır."""
        with tempfile.TemporaryDirectory() as tmp:
            doc_dir = os.path.join(tmp, "DOC")
            tools_dir = os.path.join(tmp, "Tools")
            os.makedirs(doc_dir, exist_ok=True)
            os.makedirs(tools_dir, exist_ok=True)
            f1 = os.path.join(doc_dir, "belge.docx")
            with open(f1, "w", encoding="utf-8") as fh:
                fh.write("ok")

            fake_tab = {"is_search_feed": True}
            fake_app = types.SimpleNamespace(
                tabs_bar=types.SimpleNamespace(tabs=[fake_tab], active_tab_idx=0),
                get_selected_right_panel_items=lambda: [
                    {"name": "belge.docx", "full_path": f1, "parent_dir": doc_dir, "is_folder": False}
                ],
                get_selected_or_current_folder_parts=lambda: [tools_dir],
                current_device={"type": "DISK", "name": "C"},
                shell=None,
            )
            resolved = resolve_selected_folder_for_profile(fake_app)
            self.assertEqual(resolved, [os.path.normpath(doc_dir)])

    def test_open_profile_dialog_for_single_and_multi_folder_selections(self):
        """Tek klasör seçimi form alanlarıyla, çoklu klasör seçimi ise hedef seçimi + initial_rules ile açılmalıdır."""
        with tempfile.TemporaryDirectory() as tmp:
            d1 = os.path.join(tmp, "K1")
            d2 = os.path.join(tmp, "K2")
            dst = os.path.join(tmp, "Hedef")
            os.makedirs(d1, exist_ok=True)
            os.makedirs(d2, exist_ok=True)
            os.makedirs(dst, exist_ok=True)
            p1 = os.path.join(d1, "bir.docx")
            p2 = os.path.join(d2, "iki.docx")
            for fp in (p1, p2):
                with open(fp, "w", encoding="utf-8") as fh:
                    fh.write("x")

            fake_app = types.SimpleNamespace(
                db=MagicMock(),
                get_active_profile_object=lambda: None,
                refresh_profiles_combo=MagicMock(),
                current_folder_object=None,
                get_current_selected_folder_parts=lambda: [],
            )
            fake_app.db.get_setting.return_value = dst

            with patch("ib_ui.dialogs.ib_profile_dialog.ProfileDialog") as mock_dlg:
                ok_single = open_profile_dialog_for_selected_items(
                    fake_app,
                    [{"name": "bir.docx", "full_path": p1, "parent_dir": d1, "is_folder": False}],
                )
                self.assertTrue(ok_single)
                kw = mock_dlg.call_args.kwargs
                self.assertEqual(kw["initial_source_parts"], [d1])
                self.assertEqual(kw["initial_include_mask"], "bir.docx")
                self.assertFalse(kw["initial_include_subfolders"])

            with (
                patch("ib_ui.dialogs.ib_profile_selection_bridge.filedialog.askdirectory", return_value=dst),
                patch("ib_ui.dialogs.ib_profile_dialog.ProfileDialog") as mock_dlg_multi,
            ):
                ok_multi = open_profile_dialog_for_selected_items(
                    fake_app,
                    [
                        {"name": "bir.docx", "full_path": p1, "parent_dir": d1, "is_folder": False},
                        {"name": "iki.docx", "full_path": p2, "parent_dir": d2, "is_folder": False},
                    ],
                )
                self.assertTrue(ok_multi)
                kw2 = mock_dlg_multi.call_args.kwargs
                self.assertEqual(len(kw2["initial_rules"]), 2)
                self.assertEqual(kw2["initial_rules"][0]["target_dir"], os.path.normpath(dst))
                self.assertEqual(kw2["initial_rules"][1]["include_mask"], "iki.docx")

    def test_mask_list_editor_dialog_crud_and_apply(self):
        """MaskListEditorDialog ekleme, sıralama, filtreleme, silme ve Uygula akışını doğru çalıştırmalıdır."""
        import customtkinter as ctk

        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "b.docx"), "w", encoding="utf-8") as fh:
                fh.write("x")
            root = ctk.CTk()
            root.withdraw()
            applied = []
            dlg = None
            try:
                dlg = MaskListEditorDialog(
                    root,
                    title="Test",
                    initial_mask="z.docx; b.docx; B.DOCX",
                    source_dir=tmp,
                    default_if_empty="*.*",
                    on_apply=lambda res: applied.append(res),
                )
                dlg.deduplicate_items()
                dlg.add_items(["a,1.docx"])
                dlg.sort_items()
                self.assertEqual(dlg._items, ["a,1.docx", "b.docx", "z.docx"])

                dlg.filter_var.set("b.docx")
                dlg._refresh_tree()
                visible_ids = dlg.tree.get_children()
                self.assertEqual(len(visible_ids), 1)
                dlg.tree.selection_set(visible_ids[0])
                dlg.remove_selected_items()
                self.assertEqual(dlg._items, ["a,1.docx", "z.docx"])

                dlg.apply_and_close()
                dlg = None
                self.assertEqual(applied, ["a,1.docx; z.docx"])
            finally:
                if dlg is not None:
                    try:
                        dlg.destroy()
                    except Exception:
                        pass
                destroy_tk_root(root)

    def test_navigate_to_path_parts_expands_collapsed_ancestors_even_when_focus_is_elsewhere(self):
        """navigate_to_path_parts başka düğümde takılı focus() olsa bile kapalı ata klasörleri doğru açmalıdır."""
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin

        children_map = {
            "": ["n_root"],
            "n_root": ["n_users"],
            "n_users": ["d_users"],
            "n_asus": ["d_asus"],
            "n_desktop": ["d_desktop"],
            "n_py": [],
        }
        items_meta = {
            "n_root": {"text": " DMAG (C:)", "values": ("DMAG (C:)",)},
            "n_users": {"text": " Kullanıcılar", "values": ("Kullanıcılar",)},
            "d_users": {"text": "...", "values": ()},
            "n_asus": {"text": " ASUS", "values": ("ASUS",)},
            "d_asus": {"text": "...", "values": ()},
            "n_desktop": {"text": " Masaüstü", "values": ("Masaüstü",)},
            "d_desktop": {"text": "...", "values": ()},
            "n_py": {"text": " Python Projects", "values": ("Python Projects",)},
        }
        lazy_subfolders = {
            ("DMAG (C:)", "Kullanıcılar"): [("n_asus", "ASUS")],
            ("DMAG (C:)", "Kullanıcılar", "ASUS"): [("n_desktop", "Masaüstü")],
            ("DMAG (C:)", "Kullanıcılar", "ASUS", "Masaüstü"): [("n_py", "Python Projects")],
        }
        parents = {
            "n_root": "",
            "n_users": "n_root",
            "n_asus": "n_users",
            "n_desktop": "n_asus",
            "n_py": "n_desktop",
        }
        selection_calls = []
        focus_calls = []
        selected_events = []

        fake_tree = MagicMock()
        fake_tree.focus.side_effect = lambda nid=None: (focus_calls.append(nid) if nid is not None else "stale_other_node")
        fake_tree.get_children.side_effect = lambda nid="": list(children_map.get(nid, []))
        fake_tree.item.side_effect = lambda nid, **kw: items_meta[nid]
        fake_tree.parent.side_effect = lambda nid: parents.get(nid, "")
        fake_tree.delete.side_effect = lambda cid: [v.remove(cid) for v in children_map.values() if cid in v]
        fake_tree.selection_set.side_effect = lambda nid: selection_calls.append(nid)

        dummy = types.SimpleNamespace(
            folder_tree=fake_tree,
            _suppress_ui_pump=False,
            set_status_text=lambda _s: None,
            get_folder_path_from_tree=lambda nid: MobileExplorerBrowserMixin.get_folder_path_from_tree(dummy, nid),
            get_folder_object=lambda parts: tuple(parts),
            load_subfolders=lambda f_obj, pid: children_map[pid].extend(
                cid for cid, _nm in lazy_subfolders.get(f_obj, [])
            ),
            on_folder_expanded=lambda ev=None, target_item_id=None: MobileExplorerBrowserMixin.on_folder_expanded(
                dummy, ev, target_item_id=target_item_id
            ),
            on_folder_selected=lambda _e: selected_events.append(list(selection_calls)),
        )

        MobileExplorerBrowserMixin.navigate_to_path_parts(
            dummy, ["DMAG (C:)", "Kullanıcılar", "ASUS", "Masaüstü", "Python Projects"]
        )
        self.assertEqual(selection_calls, ["n_py"])
        self.assertEqual(focus_calls, ["n_py"])
        self.assertEqual(len(selected_events), 1)

    def test_on_file_double_click_expands_collapsed_current_node_despite_stale_focus(self):
        """Sağ listede klasöre çift tıkta focus() başka düğümde takılı olsa da aktif klasör açılmalıdır."""
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin

        children_map = {
            "n_asus": ["d_asus"],
            "n_desktop": [],
        }
        items_meta = {
            "n_asus": {"text": " ASUS", "values": ("ASUS",)},
            "d_asus": {"text": "...", "values": ()},
            "n_desktop": {"text": " Masaüstü", "values": ("Masaüstü",)},
        }
        selection_calls = []
        focus_calls = []
        status_msgs = []
        selected_events = []

        fake_tree = MagicMock()
        fake_tree.selection.return_value = ("n_asus",)
        fake_tree.focus.side_effect = lambda nid=None: (focus_calls.append(nid) if nid is not None else "stale_other_node")
        fake_tree.get_children.side_effect = lambda nid="": list(children_map.get(nid, []))
        fake_tree.item.side_effect = lambda nid, **kw: items_meta[nid]
        fake_tree.parent.side_effect = lambda nid: "n_users" if nid == "n_asus" else "n_asus"
        fake_tree.delete.side_effect = lambda cid: [v.remove(cid) for v in children_map.values() if cid in v]
        fake_tree.selection_set.side_effect = lambda nid: selection_calls.append(nid)

        fake_file_list = MagicMock()
        fake_file_list.selection.return_value = ("row_desktop",)

        dummy = types.SimpleNamespace(
            folder_tree=fake_tree,
            file_list=fake_file_list,
            current_items_data={"row_desktop": {"name": "Masaüstü", "is_folder": True}},
            current_folder_object=("DMAG (C:)", "Kullanıcılar", "ASUS"),
            _suppress_ui_pump=True,
            after=lambda _ms, cb=None: cb() if callable(cb) else None,
            set_status_text=lambda s: status_msgs.append(s),
            get_folder_path_from_tree=lambda nid: ["DMAG (C:)", "Kullanıcılar", "ASUS"],
            get_folder_object=lambda parts: tuple(parts),
            load_subfolders=lambda _obj, pid: children_map[pid].append("n_desktop"),
            on_folder_expanded=lambda ev=None, target_item_id=None: MobileExplorerBrowserMixin.on_folder_expanded(
                dummy, ev, target_item_id=target_item_id
            ),
            on_folder_selected=lambda _e: selected_events.append(True),
        )

        res = MobileExplorerBrowserMixin.on_file_double_click(dummy, None)
        self.assertEqual(res, "break")
        self.assertEqual(selection_calls, ["n_desktop"])
        self.assertEqual(focus_calls, ["n_desktop"])
        self.assertTrue(selected_events)
        self.assertFalse(any("bulunamadı" in m for m in status_msgs))

    def test_bookmark_click_from_search_feed_tab_opens_normal_tab_before_navigating(self):
        """Sanal arama sekmesindeyken yer imine tıklanırsa önce normal sekme açılıp ardından konuma gidilmelidir."""
        from ib_ui.explorer.ib_bookmarks_bar import BookmarksBar

        call_order = []
        fake_tabs_bar = types.SimpleNamespace(
            tabs=[{"is_search_feed": True}],
            active_tab_idx=0,
            add_tab=lambda: call_order.append("add_tab"),
        )
        fake_drive_var = MagicMock()
        fake_drive_var.get.return_value = "[DISK] DMAG (C:)"
        fake_tree = MagicMock()
        fake_tree.get_children.return_value = ("n_root",)
        fake_app = types.SimpleNamespace(
            tabs_bar=fake_tabs_bar,
            device_list=[{"type": "DISK", "name": "DMAG (C:)"}],
            drive_var=fake_drive_var,
            folder_tree=fake_tree,
            on_device_selected=lambda *_a, **_kw: call_order.append("on_device_selected"),
            navigate_to_path_parts=lambda parts: call_order.append(("navigate", list(parts))),
        )
        dummy_bar = types.SimpleNamespace(app=fake_app)
        bm = {
            "label": "Python Projects",
            "device": "[DISK] DMAG (C:)",
            "parts": ["DMAG (C:)", "Kullanıcılar", "ASUS", "Masaüstü", "Python Projects"],
        }
        BookmarksBar.on_bookmark_click(dummy_bar, bm)
        self.assertEqual(call_order[0], "add_tab")
        self.assertEqual(call_order[-1], ("navigate", bm["parts"]))

    def test_ctrl_f_focuses_file_filter_entry_and_ignores_shift_modifier(self):
        """Ctrl+F dosya filtre kutusuna odaklanıp seçmeli, Shift tuşu basılıyken Ctrl+Shift+F akışını engellememelidir."""
        from ib_ui.dialogs.ib_shortcuts_dialog import ShortcutsDialog
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin

        fake_entry = MagicMock()
        fake_entry.get.return_value = "rapor"
        dummy = types.SimpleNamespace(file_filter_entry=fake_entry)

        res_shift = MobileExplorerUIMixin.focus_file_filter_entry(dummy, types.SimpleNamespace(state=0x0001))
        self.assertIsNone(res_shift)
        fake_entry.focus_set.assert_not_called()

        res_ctrl_f = MobileExplorerUIMixin.focus_file_filter_entry(dummy, types.SimpleNamespace(state=0x0004))
        self.assertEqual(res_ctrl_f, "break")
        fake_entry.focus_set.assert_called_once()
        fake_entry.select_range.assert_called_once_with(0, "end")
        fake_entry.icursor.assert_called_once_with("end")

        empty_entry = MagicMock()
        empty_entry.get.return_value = ""
        res_empty = MobileExplorerUIMixin.focus_file_filter_entry(
            types.SimpleNamespace(file_filter_entry=empty_entry),
            types.SimpleNamespace(state=0x0004),
        )
        self.assertEqual(res_empty, "break")
        empty_entry.focus_set.assert_called_once()
        empty_entry.select_range.assert_not_called()

        self.assertTrue(any(row[0] == "Ctrl + F" for row in ShortcutsDialog.SHORTCUTS))

    def test_entry_placeholder_var_keeps_placeholder_visible_and_syncs_value(self):
        """EntryPlaceholderVar kullanıldığında placeholder_text aktif kalmalı ve get/set çağrıları senkron çalışmalıdır."""
        import customtkinter as ctk
        from ib_ui.explorer.ib_window_utils import EntryPlaceholderVar

        root = ctk.CTk()
        root.withdraw()
        try:
            changes = []
            ent = ctk.CTkEntry(root, placeholder_text="🔎 Klasörde filtrele... (Ctrl+F / Esc)")
            proxy = EntryPlaceholderVar(ent, on_change=lambda: changes.append(proxy.get()))
            self.assertTrue(getattr(ent, "_placeholder_text_active", False))
            self.assertEqual(proxy.get(), "")

            proxy.set("rapor")
            self.assertFalse(getattr(ent, "_placeholder_text_active", False))
            self.assertEqual(proxy.get(), "rapor")

            proxy.set("")
            self.assertTrue(getattr(ent, "_placeholder_text_active", False))
            self.assertEqual(proxy.get(), "")
            self.assertEqual(changes, ["rapor", ""])
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
