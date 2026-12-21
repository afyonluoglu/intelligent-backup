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


if __name__ == "__main__":
    unittest.main()
