"""Sol ağaçta gizli (nokta ile başlayan) klasörlere sağ tablodan gezinmeyi doğrulayan izole regresyon testleri."""

import tkinter as tk
from tkinter import ttk
import types
import unittest
from unittest import mock

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
from ib_ui.explorer.ib_file_operations import MobileExplorerFileOpsMixin


class _FakeNavButton:
    """Gezinme butonu aktiflik durumunu izole ortamda kaydeden sahte düğme."""

    def __init__(self):
        """Sahte gezinme butonunu başlangıçta 'disabled' durumunda başlatır."""
        self.state = "disabled"

    def configure(self, **kwargs):
        """Düğmeye iletilen yapılandırma argümanları içindeki state değerini kaydeder."""
        if "state" in kwargs:
            self.state = kwargs["state"]


class _DummyHiddenFolderApp(MobileExplorerBrowserMixin, MobileExplorerFileOpsMixin):
    """Gerçek disk, DB ve COM kullanmadan ağaçta gizli klasör gezinmesini sınayan sahte ana ekran."""

    def __init__(self, root, folders_fs):
        """Bellek içi klasör haritası, sol/sağ Treeview bileşenleri ve sahte gezinme düğmeleriyle test uygulamasını kurar."""
        self.root = root
        self.folders_fs = {tuple(k): list(v) for k, v in folders_fs.items()}
        self.current_folder_parts = []
        self.current_folder_object = None
        self.current_items_data = {}
        self.current_folder_all_items = []
        self.nav_history = []
        self.nav_history_idx = -1
        self._navigating_history = False
        self._pending_focus_folder_name = None
        self._suppress_ui_pump = True
        self._ignore_next_tree_select_node = None
        self.sort_col_key = None
        self.sort_reverse = False
        self.status_messages = []
        self.path_labels = []
        self.file_filter_var = tk.StringVar(value="")

        self.folder_tree = ttk.Treeview(root, selectmode="browse", show="tree")
        self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
        for cid, lbl in (("#0", "İsim"), ("type", "Tür"), ("size", "Boyut"), ("date", "Tarih")):
            self.file_list.heading(cid, text=lbl)

        self.nav_up_btn = _FakeNavButton()
        self.nav_back_btn = _FakeNavButton()
        self.nav_forward_btn = _FakeNavButton()

    def after(self, _ms, cb=None):
        """Zamanlayıcı geri çağrısını test ortamında beklemeden senkron olarak çalıştırır."""
        if callable(cb):
            cb()

    def set_status_text(self, text, max_chars=36):
        """Durum çubuğuna gönderilen mesajı doğrulama için status_messages listesine kaydeder."""
        self.status_messages.append(str(text))

    def set_content_path_label(self, path_str):
        """İçerik yolu etiketine gönderilen metni doğrulama için path_labels listesine kaydeder."""
        self.path_labels.append(str(path_str))

    def invalidate_analysis(self):
        """Mixin çağrıları için analiz geçersizleştirme işlemini no-op olarak karşılar."""
        pass

    def update_selected_count_label(self):
        """Mixin çağrıları için seçili öğe sayacı güncellemesini no-op olarak karşılar."""
        pass

    def update_idletasks(self):
        """Mixin çağrıları için arayüz yenileme isteğini no-op olarak karşılar."""
        pass

    def get_folder_object(self, path_parts):
        """Verilen yol parçaları sanal dosya sisteminde mevcutsa ilgili klasör anahtarını döndürür."""
        key = tuple(path_parts)
        if key in self.folders_fs:
            return key
        return None

    def load_folder_contents(self, folder_obj):
        """Sanal dosya sistemindeki alt klasörleri sağ dosya listesi modeline yükleyip tabloyu yeniden çizer."""
        self.current_folder_object = folder_obj
        self.current_folder_all_items = [
            {
                "name": name,
                "type": "Klasör",
                "size": "-",
                "date": "-",
                "size_bytes": 0,
                "is_folder": True,
                "icon": "📁",
                "icon_key": "folder",
            }
            for name in self.folders_fs.get(folder_obj, [])
        ]
        self._render_file_list_items()

    def load_subfolders(self, folder_obj, parent_id):
        """Nokta ile başlamayan görünür alt klasörleri sol ağaçta ilgili üst düğüm altına ekler."""
        for name in self.folders_fs.get(folder_obj, []):
            if not name.startswith("."):
                self.folder_tree.insert(parent_id, "end", text=f" {name}", values=(name,))

    def _select_right_row_by_name(self, name):
        """Sağ dosya listesinde verilen ada sahip satırı seçip odaklayarak satır kimliğini döndürür."""
        for row_id, info in self.current_items_data.items():
            if not info.get("is_parent_nav") and info.get("name") == name:
                self.file_list.selection_set(row_id)
                self.file_list.focus(row_id)
                return row_id
        raise AssertionError(f"Sağ listede '{name}' satırı bulunamadı.")


class TestHiddenFolderNavigation(unittest.TestCase):
    """Sol ağaçta görünmeyen noktalı klasörlerde sağ tablodan gezinme ve koruma davranışlarını doğrular."""

    def _create_app_with_tree(self, root):
        """Gizli ve görünür klasörlerden oluşan örnek sanal dosya sistemi ile başlangıç ağaç düğümlerini oluşturur."""
        folders_fs = {
            ("DMAG (C:)",): [".root_cache", "Intelligent Backup"],
            ("DMAG (C:)", ".root_cache"): ["sub_hidden"],
            ("DMAG (C:)", ".root_cache", "sub_hidden"): [],
            ("DMAG (C:)", "Intelligent Backup"): [".ruff_cache", "ib_ui"],
            ("DMAG (C:)", "Intelligent Backup", "ib_ui"): [],
            ("DMAG (C:)", "Intelligent Backup", ".ruff_cache"): ["ib_ui", "0.11.0"],
            ("DMAG (C:)", "Intelligent Backup", ".ruff_cache", "ib_ui"): [],
            ("DMAG (C:)", "Intelligent Backup", ".ruff_cache", "0.11.0"): [],
        }
        app = _DummyHiddenFolderApp(root, folders_fs)
        n_root = app.folder_tree.insert("", "end", text=" DMAG (C:)", values=("DMAG (C:)",), open=True)
        n_proj = app.folder_tree.insert(
            n_root, "end", text=" Intelligent Backup", values=("Intelligent Backup",), open=True
        )
        n_ui = app.folder_tree.insert(n_proj, "end", text=" ib_ui", values=("ib_ui",))
        return app, {"root": n_root, "proj": n_proj, "ui": n_ui}

    def test_enter_hidden_folder_from_root_and_project_updates_nav_and_parent_row(self):
        """Sürücü kökündeki ve alt klasördeki noktalı klasöre çift tıkla girilince Üst Klasör ve nav_up_btn aktif kalır."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app, nodes = self._create_app_with_tree(root)

                app.folder_tree.selection_set(nodes["root"])
                app.on_folder_selected(None)
                self.assertEqual(app.nav_up_btn.state, "disabled")

                app._select_right_row_by_name(".root_cache")
                self.assertEqual(app.on_file_double_click(None), "break")
                self.assertEqual(app.current_folder_parts, ["DMAG (C:)", ".root_cache"])
                self.assertEqual(app.path_labels[-1], "DMAG (C:) → .root_cache")
                self.assertEqual(app.nav_up_btn.state, "normal")
                first_row = app.file_list.get_children()[0]
                self.assertTrue(app.current_items_data[first_row].get("is_parent_nav"))
                self.assertEqual(app.folder_tree.selection()[0], nodes["root"])
                self.assertFalse(any("bulunamadı" in m for m in app.status_messages))
        finally:
            destroy_tk_root(root)

    def test_nested_hidden_subfolder_with_same_name_as_visible_sibling_and_step_up(self):
        """Gizli klasör içindeki kardeşle aynı adlı alt klasöre girilirken görünür kardeşe sıçranmaz."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app, nodes = self._create_app_with_tree(root)

                app.folder_tree.selection_set(nodes["proj"])
                app.on_folder_selected(None)

                app._select_right_row_by_name(".ruff_cache")
                self.assertEqual(app.on_file_double_click(None), "break")
                self.assertEqual(
                    app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup", ".ruff_cache"]
                )

                app._select_right_row_by_name("ib_ui")
                self.assertEqual(app.on_file_double_click(None), "break")
                self.assertEqual(
                    app.current_folder_parts,
                    ["DMAG (C:)", "Intelligent Backup", ".ruff_cache", "ib_ui"],
                )
                self.assertEqual(app.folder_tree.selection()[0], nodes["proj"])

                app.navigate_up_folder(keep_focus=True)
                self.assertEqual(
                    app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup", ".ruff_cache"]
                )
                sel_row = app.file_list.selection()[0]
                self.assertEqual(app.current_items_data[sel_row]["name"], "ib_ui")

                app.navigate_up_folder(keep_focus=True)
                self.assertEqual(app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup"])
                sel_row = app.file_list.selection()[0]
                self.assertEqual(app.current_items_data[sel_row]["name"], ".ruff_cache")
        finally:
            destroy_tk_root(root)

    def test_history_breadcrumb_and_suppressed_async_tree_select(self):
        """Geri/İleri, breadcrumb ve navigate_to_path_parts gizli yollarda asenkron TreeviewSelect olayını bir kez yoksayar."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app, nodes = self._create_app_with_tree(root)

                app.folder_tree.selection_set(nodes["root"])
                app.on_folder_selected(None)

                hidden_path = ["DMAG (C:)", "Intelligent Backup", ".ruff_cache", "0.11.0"]
                app.navigate_to_path_parts(hidden_path)
                self.assertEqual(app.current_folder_parts, hidden_path)
                self.assertEqual(app.folder_tree.selection()[0], nodes["proj"])
                self.assertEqual(app._ignore_next_tree_select_node, nodes["proj"])

                app.on_folder_selected(object())
                self.assertEqual(app.current_folder_parts, hidden_path)
                self.assertIsNone(app._ignore_next_tree_select_node)

                app.navigate_history_back(keep_focus=True)
                self.assertEqual(app.current_folder_parts, ["DMAG (C:)"])
                self.assertEqual(app.nav_forward_btn.state, "normal")

                app.navigate_history_forward(keep_focus=True)
                self.assertEqual(app.current_folder_parts, hidden_path)

                app.navigate_to_breadcrumb_depth(2)
                self.assertEqual(
                    app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup", ".ruff_cache"]
                )
        finally:
            destroy_tk_root(root)

    def test_on_folder_tree_click_returns_to_selected_parent_only_when_needed(self):
        """Gizli klasördeyken seçili üst düğüme tıklanınca geri döner; ok tıklaması veya aynı düğüm yoksayılır."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app, nodes = self._create_app_with_tree(root)

                app.folder_tree.selection_set(nodes["proj"])
                app.on_folder_selected(None)
                app.navigate_to_path_parts(["DMAG (C:)", "Intelligent Backup", ".ruff_cache"])

                event = types.SimpleNamespace(x=40, y=50)
                with (
                    mock.patch.object(app.folder_tree, "identify_element", return_value="Treeitem.indicator"),
                    mock.patch.object(app.folder_tree, "identify_row", return_value=nodes["proj"]),
                ):
                    app.on_folder_tree_click(event)
                self.assertEqual(
                    app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup", ".ruff_cache"]
                )

                with (
                    mock.patch.object(app.folder_tree, "identify_element", return_value="Treeitem.text"),
                    mock.patch.object(app.folder_tree, "identify_row", return_value=nodes["proj"]),
                ):
                    app.on_folder_tree_click(event)
                self.assertEqual(app.current_folder_parts, ["DMAG (C:)", "Intelligent Backup"])

                with (
                    mock.patch.object(app.folder_tree, "identify_element", return_value="Treeitem.text"),
                    mock.patch.object(app.folder_tree, "identify_row", return_value=nodes["proj"]),
                    mock.patch.object(app, "on_folder_selected") as mock_sel,
                ):
                    app.on_folder_tree_click(event)
                mock_sel.assert_not_called()
        finally:
            destroy_tk_root(root)

    def test_rename_in_hidden_folder_does_not_rename_same_named_visible_sibling_in_tree(self):
        """Gizli alt klasörde yeniden adlandırma, sol ağaçtaki aynı adlı görünür düğümü değiştirmez."""
        root = create_test_ctk_root()
        try:
            with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                app, nodes = self._create_app_with_tree(root)

                app.folder_tree.selection_set(nodes["proj"])
                app.on_folder_selected(None)
                app.navigate_to_path_parts(["DMAG (C:)", "Intelligent Backup", ".ruff_cache"])

                app._update_tree_renamed_folder("ib_ui", "ib_ui_renamed")
                self.assertEqual(app.folder_tree.item(nodes["ui"])["values"][0], "ib_ui")

                app.on_folder_selected(None)
                app._update_tree_renamed_folder("ib_ui", "ib_ui_renamed")
                self.assertEqual(app.folder_tree.item(nodes["ui"])["values"][0], "ib_ui_renamed")
        finally:
            destroy_tk_root(root)


class TestClipboardPasteAndProfilePathNavigation(unittest.TestCase):
    """Ctrl+V pano yolu yapıştırma, kullanıcı profili adı (ASUS -> Mustafa) ve çift TreeviewSelect koruma testleri."""

    def test_build_device_path_parts_prefers_child_name_over_profile_self_name(self):
        """Shell Namespace().Self.Name 'Mustafa' dönse bile ParseName/Items üzerinden 'ASUS' adı korunur."""
        import os
        import tempfile
        from ib_ui.search.ib_src_feed_bridge import _build_device_path_parts

        with tempfile.TemporaryDirectory() as tmp_dir:
            users_dir = os.path.join(tmp_dir, "Users")
            asus_dir = os.path.join(users_dir, "ASUS")
            desktop_dir = os.path.join(asus_dir, "Desktop")
            archive_dir = os.path.join(desktop_dir, "Python Projects", "Intelligent Backup", "_Archive")
            os.makedirs(archive_dir, exist_ok=True)

            disp_by_seg = {
                "Users": "Kullanıcılar",
                "ASUS": "ASUS",
                "Desktop": "Masaüstü",
            }
            self_name_override = {
                os.path.normcase(os.path.normpath(users_dir)): "Kullanıcılar",
                os.path.normcase(os.path.normpath(asus_dir)): "Mustafa",
                os.path.normcase(os.path.normpath(desktop_dir)): "Masaüstü",
            }

            class _FakeItem:
                def __init__(self, path_str, disp_name, folder_factory):
                    self.Path = path_str
                    self.Name = disp_name
                    self._folder_factory = folder_factory

                @property
                def GetFolder(self):
                    return self._folder_factory(self.Path)

            class _FakeFolder:
                def __init__(self, path_str, shell_ref, parse_override=None):
                    self.path_str = path_str
                    self._shell_ref = shell_ref
                    self._parse_override = parse_override or {}
                    norm = os.path.normcase(os.path.normpath(path_str))
                    self.Self = types.SimpleNamespace(
                        Path=path_str,
                        Name=self_name_override.get(norm, os.path.basename(path_str) or path_str),
                    )

                def ParseName(self, seg):
                    child_p = os.path.join(self.path_str, seg)
                    if not os.path.isdir(child_p):
                        return None
                    disp = self._parse_override.get(seg, disp_by_seg.get(seg, seg))
                    return _FakeItem(child_p, disp, self._shell_ref.Namespace)

                def Items(self):
                    if not os.path.isdir(self.path_str):
                        return []
                    return [
                        _FakeItem(
                            entry.path,
                            disp_by_seg.get(entry.name, entry.name),
                            self._shell_ref.Namespace,
                        )
                        for entry in os.scandir(self.path_str)
                        if entry.is_dir(follow_symlinks=False)
                    ]

            class _FakeShell:
                def __init__(self, parse_override=None):
                    self._parse_override = parse_override or {}

                def Namespace(self, path_str):
                    norm = os.path.normpath(str(path_str))
                    return _FakeFolder(norm, self, parse_override=self._parse_override)

            dev = {"type": "DISK", "name": "DMAG (C:)", "path": tmp_dir}
            app_normal = types.SimpleNamespace(shell=_FakeShell())
            parts = _build_device_path_parts(app_normal, dev, archive_dir)
            self.assertEqual(
                parts,
                ["DMAG (C:)", "Kullanıcılar", "ASUS", "Masaüstü", "Python Projects", "Intelligent Backup", "_Archive"],
            )

            app_parse_profile = types.SimpleNamespace(shell=_FakeShell(parse_override={"ASUS": "Mustafa"}))
            parts_defensive = _build_device_path_parts(app_parse_profile, dev, archive_dir)
            self.assertEqual(
                parts_defensive,
                ["DMAG (C:)", "Kullanıcılar", "ASUS", "Masaüstü", "Python Projects", "Intelligent Backup", "_Archive"],
            )

    def test_paste_path_from_clipboard_same_drive_navigates_and_suppresses_duplicate_select(self):
        """Aynı sürücüdeki profil yolu Ctrl+V ile yapıştırılınca ağacı açar, durumu korur ve çift yüklemeyi engeller."""
        import os
        import tempfile

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                archive_dir = os.path.join(tmp_dir, "Users", "ASUS", "Desktop", "Intelligent Backup", "_Archive")
                os.makedirs(archive_dir, exist_ok=True)
                drive_str = os.path.splitdrive(tmp_dir)[0]
                dev_name = f"DMAG ({drive_str})"
                folders_fs = {
                    (dev_name,): ["Kullanıcılar"],
                    (dev_name, "Kullanıcılar"): ["ASUS"],
                    (dev_name, "Kullanıcılar", "ASUS"): ["Masaüstü"],
                    (dev_name, "Kullanıcılar", "ASUS", "Masaüstü"): ["Intelligent Backup"],
                    (dev_name, "Kullanıcılar", "ASUS", "Masaüstü", "Intelligent Backup"): ["_Archive"],
                    (dev_name, "Kullanıcılar", "ASUS", "Masaüstü", "Intelligent Backup", "_Archive"): [],
                }
                with mock.patch("ib_ui.explorer.ib_icons.IconProvider.get_icon", return_value=""):
                    app = _DummyHiddenFolderApp(root, folders_fs)
                    app._suppress_ui_pump = False
                    app.current_device = {"type": "DISK", "name": dev_name, "path": tmp_dir}
                    app.device_list = [app.current_device]
                    app.clipboard_get = lambda: f'"{archive_dir}"'
                    load_calls = []
                    orig_load = app.load_folder_contents

                    def _tracked_load(folder_obj):
                        load_calls.append(folder_obj)
                        return orig_load(folder_obj)

                    def _lazy_load_subfolders(folder_obj, parent_id):
                        for name in app.folders_fs.get(folder_obj, []):
                            if not name.startswith("."):
                                cid = app.folder_tree.insert(parent_id, "end", text=f" {name}", values=(name,))
                                if app.folders_fs.get(tuple(folder_obj) + (name,)):
                                    app.folder_tree.insert(cid, "end", text="...")

                    app.load_folder_contents = _tracked_load
                    app.load_subfolders = _lazy_load_subfolders
                    app.shell = mock.MagicMock()
                    app.shell.Namespace.return_value = types.SimpleNamespace(
                        Self=types.SimpleNamespace(Path=archive_dir, Name="_Archive")
                    )

                    n_root = app.folder_tree.insert("", "end", text=f" {dev_name}", values=(dev_name,), open=True)
                    n_users = app.folder_tree.insert(n_root, "end", text=" Kullanıcılar", values=("Kullanıcılar",))
                    app.folder_tree.insert(n_users, "end", text="...")
                    app.folder_tree.selection_set(n_root)
                    app.on_folder_selected(None)
                    load_calls.clear()
                    app.status_messages.clear()

                    expected_parts = [dev_name, "Kullanıcılar", "ASUS", "Masaüstü", "Intelligent Backup", "_Archive"]
                    with mock.patch("ib_ui.search.ib_src_feed_bridge._build_device_path_parts", return_value=expected_parts):
                        self.assertEqual(app.paste_path_from_clipboard(), "break")

                    self.assertEqual(app.current_folder_parts, expected_parts)
                    self.assertEqual(len(load_calls), 1)
                    self.assertEqual(app.status_messages[-1], "📂 Konuma gidildi: _Archive")
                    self.assertIsNone(app._pending_direct_folder_obj)

                    # Tk'nin kuyruğa aldığı <<TreeviewSelect>> olayı ikinci yükleme yapmamalı ve durumu ezmemeli
                    app.on_folder_selected(object())
                    self.assertEqual(len(load_calls), 1)
                    self.assertEqual(app.status_messages[-1], "📂 Konuma gidildi: _Archive")
        finally:
            destroy_tk_root(root)

    def test_paste_path_from_clipboard_reports_warning_when_navigation_fails(self):
        """Geçerli görünen yerel yol açılamazsa 'Konuma gidildi' yerine uyarı mesajı gösterilir."""
        import os
        import tempfile

        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                sub_dir = os.path.join(tmp_dir, "Hedef")
                os.makedirs(sub_dir, exist_ok=True)
                drive_str = os.path.splitdrive(tmp_dir)[0]
                dev_name = f"DMAG ({drive_str})"

                app = _DummyHiddenFolderApp(root, {})
                app.current_device = {"type": "DISK", "name": dev_name, "path": tmp_dir}
                app.device_list = [app.current_device]
                app.clipboard_get = lambda: sub_dir
                app.shell = None
                app.navigate_to_path_parts = lambda _parts: False

                with mock.patch("ib_ui.search.ib_src_feed_bridge.navigate_main_to_local_path", return_value=False):
                    self.assertEqual(app.paste_path_from_clipboard(), "break")

                self.assertFalse(any("Konuma gidildi" in msg for msg in app.status_messages))
                self.assertEqual(app.status_messages[-1], "⚠️ Panodaki yol açılamadı")
        finally:
            destroy_tk_root(root)


class TestFileListShiftRangeSelection(unittest.TestCase):
    """Sağ dosya listesinde Shift+Yukarı/Aşağı/Home/End aralık seçimi regresyon testleri."""

    def test_shift_arrows_home_end_and_anchor_sync(self):
        """Shift+ok tuşlarıyla aralık seçimi genişler/daralır, Üst Klasör atlanır ve çapa tekil seçimle güncellenir."""
        from intelligent_backup_main import MobileFileExplorer

        root = create_test_ctk_root()
        try:
            app = _DummyHiddenFolderApp(root, {})
            app.get_active_profile_object = lambda: None
            app.on_file_selection_changed = lambda ev: MobileFileExplorer.on_file_selection_changed(app, ev)

            r_up = app.file_list.insert("", "end", text=" Üst Klasör")
            r_a = app.file_list.insert("", "end", text=" a.txt")
            r_b = app.file_list.insert("", "end", text=" b.txt")
            r_c = app.file_list.insert("", "end", text=" c.txt")
            r_d = app.file_list.insert("", "end", text=" d.txt")
            app.current_items_data = {
                r_up: {"name": "Üst Klasör", "is_folder": True, "is_parent_nav": True},
                r_a: {"name": "a.txt", "is_folder": False},
                r_b: {"name": "b.txt", "is_folder": False},
                r_c: {"name": "c.txt", "is_folder": False},
                r_d: {"name": "d.txt", "is_folder": False},
            }

            # Üst Klasör odaktayken Shift+Down ilk gerçek dosyayı seçer ve çapayı ayarlar
            app.file_list.selection_set((r_up,))
            app.file_list.focus(r_up)
            self.assertEqual(app.extend_file_list_selection("down"), "break")
            self.assertEqual(app.file_list.selection(), (r_a,))
            self.assertEqual(app._file_list_sel_anchor, r_a)

            # b.txt tekil seçildiğinde çapa b.txt olarak güncellenir
            app.file_list.selection_set((r_b,))
            app.file_list.focus(r_b)
            app.on_file_selection_changed(None)
            self.assertEqual(app._file_list_sel_anchor, r_b)

            # Shift+Down ile aşağı doğru genişletme
            self.assertEqual(app.extend_file_list_selection("down"), "break")
            self.assertEqual(app.file_list.selection(), (r_b, r_c))
            self.assertEqual(app.file_list.focus(), r_c)

            self.assertEqual(app.extend_file_list_selection("down"), "break")
            self.assertEqual(app.file_list.selection(), (r_b, r_c, r_d))
            self.assertEqual(app.file_list.focus(), r_d)

            # Shift+Up ile daraltma ve çapa üstüne geçme (Üst Klasör asla seçilmemeli)
            self.assertEqual(app.extend_file_list_selection("up"), "break")
            self.assertEqual(app.file_list.selection(), (r_b, r_c))
            self.assertEqual(app.extend_file_list_selection("up"), "break")
            self.assertEqual(app.file_list.selection(), (r_b,))
            self.assertEqual(app.extend_file_list_selection("up"), "break")
            self.assertEqual(app.file_list.selection(), (r_a, r_b))
            self.assertEqual(app.extend_file_list_selection("up"), "break")
            self.assertEqual(app.file_list.selection(), (r_a, r_b))
            self.assertNotIn(r_up, app.file_list.selection())

            # Shift+End ve Shift+Home (çapa b.txt korunarak)
            self.assertEqual(app.extend_file_list_selection("end"), "break")
            self.assertEqual(app.file_list.selection(), (r_b, r_c, r_d))
            self.assertEqual(app.extend_file_list_selection("home"), "break")
            self.assertEqual(app.file_list.selection(), (r_a, r_b))
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
