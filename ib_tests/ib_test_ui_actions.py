"""ib_ui_actions iletişim kutuları için izole regresyon testleri."""

import os
import tempfile
import time
import types
import unittest
from unittest.mock import patch

from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_tests.ib_test_helpers import (
    create_test_ctk_root,
    destroy_tk_root,
    is_benign_ctk_after_error,
    schedule_escape_on_dialog,
)
from ib_ui.dialogs.ib_shortcuts_dialog import ShortcutsDialog
from ib_ui.explorer.ib_file_operations import MobileExplorerFileOpsMixin
from ib_ui.explorer.ib_theme import APP_NAME, __version__
from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin


class TestUiActionsDialogs(unittest.TestCase):
    """MobileExplorerActionsMixin iletişim kutusu yardımcıları için izole testler."""

    def test_show_about_dialog_uses_app_name_once_with_version(self):
        """Program Hakkında penceresinin NameError vermeden APP_NAME ve sürümü tekil gösterdiğini doğrular."""
        dummy = types.SimpleNamespace()
        with patch("ib_ui.explorer.ib_ui_actions.messagebox.showinfo") as mock_info:
            MobileExplorerActionsMixin.show_about_dialog(dummy)
        mock_info.assert_called_once()
        title, message = mock_info.call_args[0]
        self.assertEqual(title, "Program Hakkında")
        self.assertEqual(message.count(APP_NAME), 1)
        self.assertIn(f"v{__version__}", message)

    def test_window_maximize_and_py_editor_destroy_cancel_pending_after_timers(self):
        """PythonEditorDialog destroy() ve enable_window_maximize() zamanlayıcılarının yok edilme sonrası bgerror üretmediğini doğrular."""
        self.assertTrue(is_benign_ctk_after_error('invalid command name "12345_check_if_scrollbars_needed"'))
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                py_path = os.path.join(tmp_dir, "demo.py")
                with open(py_path, "w", encoding="utf-8") as fh:
                    fh.write("x = 1\nprint(x)\n")
                with patch("ib_ui.viewers.ib_viewer_common.enable_maximize_button"):
                    dlg = PyEditorDialog(root, py_path, {"name": "demo.py"})
                dlg._schedule_rehighlight(60)
                dlg._schedule_syntax_check(60)
                dlg.destroy()

                deadline = time.monotonic() + 0.16
                while time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.01)

                self.assertEqual(root._real_bg_errors, [])
        finally:
            destroy_tk_root(root)

    def test_delete_key_on_file_list_requires_confirmation_and_deletes_only_when_confirmed(self):
        """Delete tuşunun klasörlerde işlem yapmadığını, dosyada onay verilmezse silmediğini ve onaylanınca yalnızca hedef dosyayı sildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, "silinecek.txt")
            folder_path = os.path.join(tmp_dir, "alt_klasor")
            with open(file_path, "w", encoding="utf-8") as fh:
                fh.write("deneme icerik")
            os.makedirs(folder_path, exist_ok=True)

            class _Harness(MobileExplorerFileOpsMixin):
                def __init__(self, target_dir):
                    self._dir = target_dir
                    self._selected = []
                    self.status_updates = []
                    self.refresh_count = 0

                def get_selected_right_panel_items(self):
                    return list(self._selected)

                def _get_current_local_dir(self):
                    return self._dir

                def _refresh_after_file_op(self, **_kwargs):
                    self.refresh_count += 1

                def set_status_text(self, text):
                    self.status_updates.append(text)

            host = _Harness(tmp_dir)
            deleted_calls = []

            def _fake_recycle(path):
                deleted_calls.append(path)
                os.remove(path)
                return True

            with patch("ib_ui.explorer.ib_file_operations.send_to_recycle_bin", side_effect=_fake_recycle):
                # 1) Klasör seçiliyken onay penceresi açılmamalı ve silme yapılmamalı
                host._selected = [{"name": "alt_klasor", "is_folder": True, "size": 0}]
                with patch.object(host, "_confirm_delete_files_dialog") as m_confirm:
                    res_folder = host.on_file_list_delete_key()
                self.assertEqual(res_folder, "break")
                m_confirm.assert_not_called()
                self.assertTrue(os.path.isdir(folder_path))

                # 2) Dosyada kullanıcı Vazgeç derse dosya korunmalı
                host._selected = [{"name": "silinecek.txt", "is_folder": False, "size": 13}]
                with patch.object(host, "_confirm_delete_files_dialog", return_value=False) as m_confirm_no:
                    res_cancel = host.on_file_list_delete_key()
                self.assertEqual(res_cancel, "break")
                m_confirm_no.assert_called_once()
                self.assertTrue(os.path.isfile(file_path))
                self.assertEqual(deleted_calls, [])

                # 3) Dosyada kullanıcı Evet, Sil derse izole olarak silinmeli
                with patch.object(host, "_confirm_delete_files_dialog", return_value=True) as m_confirm_yes:
                    res_ok = host.on_file_list_delete_key()
                self.assertEqual(res_ok, "break")
                m_confirm_yes.assert_called_once()
                self.assertFalse(os.path.isfile(file_path))
                self.assertEqual(deleted_calls, [file_path])
                self.assertEqual(host.refresh_count, 1)

    def test_confirm_delete_files_dialog_defaults_safe_and_cancels_on_escape(self):
        """Dikkat çekici silme onay penceresinin Esc ile güvenli biçimde False döndürdüğünü ve Delete kısayolunun kayıtlı olduğunu doğrular."""
        self.assertIn(("Delete", "Sağ Tablo"), ShortcutsDialog.SHORTCUT_ITEM_IDS)
        self.assertEqual(ShortcutsDialog.SHORTCUT_ITEM_IDS[("Delete", "Sağ Tablo")], ("main.ctx.file.delete",))
        self.assertTrue(any(k == "Delete" and sc == "Sağ Tablo" for k, sc, _d in ShortcutsDialog.SHORTCUTS))

        root = create_test_ctk_root()
        try:
            class _DlgHost(MobileExplorerFileOpsMixin):
                def _get_current_local_dir(self):
                    return None

            host = _DlgHost()
            # wait_window ile açılan CTkToplevel görünür olunca Escape gönderip False döndüğünü doğrula
            esc_state = schedule_escape_on_dialog(root)
            # Mixin metotlarını root üzerinde çağırarak pencerenin gerçek olarak açılıp kapanmasını test et
            root._get_current_local_dir = host._get_current_local_dir
            root._resolve_local_item_path = host._resolve_local_item_path
            confirmed = MobileExplorerFileOpsMixin._confirm_delete_files_dialog(
                root,
                [{"name": "rapor.pdf", "size": 2048, "is_folder": False}],
                is_local=True,
            )
            self.assertFalse(confirmed)
            self.assertTrue(esc_state["sent"])
            self.assertFalse(esc_state["timed_out"])
        finally:
            destroy_tk_root(root)

    def test_confirm_delete_files_dialog_calculates_total_size_from_size_bytes_and_disk_fallback(self):
        """Silme onay penceresinin metin 'size' yerine 'size_bytes' (ve yerel disk yedeği) ile toplam boyutu doğru hesapladığını doğrular."""
        import customtkinter as ctk
        from ib_ui.explorer.ib_file_delete_dialog import _resolve_item_size_bytes, confirm_delete_files_dialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            disk_file = os.path.join(tmp_dir, "disk_only.bin")
            with open(disk_file, "wb") as fh:
                fh.write(b"x" * 512)

            self.assertEqual(_resolve_item_size_bytes({"size": "346.92 KB", "size_bytes": 355246}), 355246)
            self.assertEqual(_resolve_item_size_bytes({"size": 2048}), 2048)
            self.assertEqual(
                _resolve_item_size_bytes(
                    {"name": "disk_only.bin", "size": "0.50 KB"},
                    is_local=True,
                    local_dir=tmp_dir,
                    resolve_path_fn=lambda it, d: os.path.join(d, it["name"]),
                ),
                512,
            )

            root = create_test_ctk_root()
            captured = {}

            def _capture_summary():
                for child in root.winfo_children():
                    if child.winfo_class() == "Toplevel":
                        stack = list(child.winfo_children())
                        while stack:
                            w = stack.pop()
                            if isinstance(w, ctk.CTkLabel):
                                txt = str(w.cget("text") or "")
                                if "Toplam boyut:" in txt:
                                    captured["summary"] = txt
                                    return
                            stack.extend(w.winfo_children())
                if root.winfo_exists():
                    root.after(20, _capture_summary)

            try:
                root.after(20, _capture_summary)
                esc_state = schedule_escape_on_dialog(root)
                confirmed = confirm_delete_files_dialog(
                    root,
                    [
                        {"name": "a.udf", "size": "1.00 KB", "size_bytes": 1024, "is_folder": False},
                        {"name": "b.pdf", "size": "2.00 KB", "size_bytes": 2048, "is_folder": False},
                    ],
                    is_local=True,
                )
                self.assertFalse(confirmed)
                self.assertTrue(esc_state["sent"])
                self.assertFalse(esc_state["timed_out"])
                self.assertIn("3.00 KB", captured.get("summary", ""))
                self.assertNotIn("0 B", captured.get("summary", ""))
            finally:
                destroy_tk_root(root)

    def test_shortcuts_dialog_sorting_and_green_search_highlighting(self):
        """Klavye Kısayolları penceresinde sütun sıralama ve kısayol/açıklama yeşil arama vurgusunu doğrular."""
        from ib_core.ib_menu_manager import MenuCatalog, MenuManager
        from ib_ui.dialogs.ib_shortcuts_dialog import _fold_tr

        cat = MenuCatalog()
        mgr = MenuManager(catalog=cat)
        root = create_test_ctk_root()
        dlg = None
        try:
            dlg = ShortcutsDialog(root, menu_manager=mgr)
            dlg.update_idletasks()

            # 1) Her üç sütuna göre artan ve azalan sıralama çalışmalı
            for cid, col_idx in (("key", 0), ("scope", 1), ("desc", 2)):
                dlg.sort_by_column(cid)
                asc_vals = [_fold_tr(dlg.tree.item(iid, "values")[col_idx]) for iid in dlg.tree.get_children("")]
                self.assertEqual(asc_vals, sorted(asc_vals))
                self.assertIn("▲", dlg.tree.heading(cid, "text"))

                dlg.sort_by_column(cid)
                desc_vals = [_fold_tr(dlg.tree.item(iid, "values")[col_idx]) for iid in dlg.tree.get_children("")]
                self.assertEqual(desc_vals, sorted(desc_vals, reverse=True))
                self.assertIn("▼", dlg.tree.heading(cid, "text"))

            # 2) Kısayol sütununda arama -> yeşil arka plan etiketi
            dlg.search_var.set("Delete")
            hits_del = [iid for iid in dlg.tree.get_children("") if "search_match" in dlg.tree.item(iid, "tags")]
            self.assertEqual(len(hits_del), 1)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "1 eşleşme")
            bg = str(dlg.tree.tag_configure("search_match", "background")).lower()
            self.assertIn(bg, ("#1b5e20", "#bbf7d0"))

            # 3) Açıklama sütununda Türkçe arama
            dlg.search_var.set("ön izleme")
            hits_desc = [iid for iid in dlg.tree.get_children("") if "search_match" in dlg.tree.item(iid, "tags")]
            self.assertGreaterEqual(len(hits_desc), 2)

            # 4) Yalnızca 'Bölge' (scope) sütununda geçen ifade aranmamalı
            dlg.search_var.set("Ses Oynatıcı")
            hits_scope = [iid for iid in dlg.tree.get_children("") if "search_match" in dlg.tree.item(iid, "tags")]
            self.assertEqual(len(hits_scope), 0)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "Eşleşme yok")

            # 5) Arama temizlenince vurgu kalkmalı
            dlg._clear_search()
            hits_after = [iid for iid in dlg.tree.get_children("") if "search_match" in dlg.tree.item(iid, "tags")]
            self.assertEqual(len(hits_after), 0)
            self.assertEqual(dlg.search_count_lbl.cget("text"), "")
        finally:
            if dlg is not None:
                dlg.destroy()
            destroy_tk_root(root)

    @staticmethod
    def _collect_ctk_buttons(widget):
        """Verilen widget altındaki tüm CTkButton örneklerini özyinelemeli olarak toplar."""
        import customtkinter as ctk

        buttons = []
        stack = [widget]
        while stack:
            cur = stack.pop()
            if isinstance(cur, ctk.CTkButton):
                buttons.append(cur)
                continue
            try:
                stack.extend(cur.winfo_children())
            except Exception:
                pass
        return buttons

    def _assert_buttons_have_tooltips(self, buttons, context_label):
        """Listelenen tüm düğmelerde başlık ve açıklamalı _ib_tooltip bağlı olduğunu doğrular."""
        self.assertGreater(len(buttons), 0, f"{context_label}: hiç düğme bulunamadı.")
        missing = []
        for btn in buttons:
            tip = getattr(btn, "_ib_tooltip", None)
            label = str(btn.cget("text") or "").strip()
            if tip is None or not getattr(tip, "title", "") or not getattr(tip, "description", ""):
                missing.append(label or repr(btn))
        self.assertEqual(missing, [], f"{context_label}: tooltip eksik düğmeler: {missing}")

    def test_main_screen_buttons_have_tooltips(self):
        """Ana ekran düğmelerinin, yer imleri çubuğunun, sekmelerin ve ön izleme bölmesinin tamamında tooltip bulunduğunu doğrular."""
        import customtkinter as ctk
        from ib_db.ib_database import BackupDatabase
        from ib_ui.explorer.ib_bookmarks_bar import BookmarksBar
        from ib_ui.explorer.ib_explorer_tabs import ExplorerTabsBar
        from ib_ui.explorer.ib_preview_pane import PreviewPane
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(os.path.join(tmp_dir, "ib_test.db"))
            root = create_test_ctk_root()
            try:
                host = types.SimpleNamespace(db=db, drive_var=ctk.StringVar(value="C:\\"), current_folder_parts=["Belgeler"])
                host.nav_back_btn = ctk.CTkButton(root, text="⬅")
                host.nav_forward_btn = ctk.CTkButton(root, text="➡")
                host.nav_up_btn = ctk.CTkButton(root, text="⬆")
                host.preview_toggle_btn = ctk.CTkButton(root, text="Ön İzleme")
                host.restore_btn = ctk.CTkButton(root, text="Geri Dön")
                host.copy_btn = ctk.CTkButton(root, text="Yedekle")
                MobileExplorerUIMixin._attach_main_button_tooltips(host)

                main_buttons = [
                    host.nav_back_btn, host.nav_forward_btn, host.nav_up_btn,
                    host.preview_toggle_btn, host.restore_btn, host.copy_btn,
                ]
                self._assert_buttons_have_tooltips(main_buttons, "Ana ekran düğmeleri")

                bm_bar = BookmarksBar(root, app=host)
                bm_bar.bookmarks = [{"label": "Belgelerim", "device_label": "C:\\", "folder_parts": ["Users", "Belgeler"]}]
                bm_bar.render_bookmarks()
                self._assert_buttons_have_tooltips(self._collect_ctk_buttons(bm_bar), "Yer İmleri Çubuğu")

                tabs_bar = ExplorerTabsBar(root, app=host)
                tabs_bar.tabs = [
                    {"label": "Ana Sekme", "device_label": "C:\\", "folder_parts": ["Belgeler"]},
                    {"label": "Arama", "is_search_feed": True, "folder_parts": []},
                ]
                tabs_bar.active_tab_idx = 0
                tabs_bar._last_tab_sig = None
                tabs_bar.render_tabs()
                self._assert_buttons_have_tooltips(self._collect_ctk_buttons(tabs_bar), "Sekme Çubuğu")

                preview = PreviewPane(root, app=host)
                preview._render_info_card(
                    {"name": "rapor.py", "type": "Python", "size": "1 KB", "date": "-"},
                    full_view_callback=lambda: None,
                    fetch_callback=lambda: None,
                )
                self._assert_buttons_have_tooltips(
                    self._collect_ctk_buttons(preview) + [preview._header_full_view_btn],
                    "Hızlı Ön İzleme Bölmesi",
                )
            finally:
                destroy_tk_root(root)
                if hasattr(db, "close"):
                    db.close()

    def test_advanced_search_dialog_buttons_have_tooltips(self):
        """Gelişmiş Arama penceresindeki tüm CTkButton bileşenlerinde tooltip bulunduğunu doğrular."""
        from ib_db.ib_database import BackupDatabase
        from ib_ui.search.ib_src_dialog import AdvancedSearchDialog

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(os.path.join(tmp_dir, "ib_adv_test.db"))
            root = create_test_ctk_root()
            root.db = db
            root.drive_var = types.SimpleNamespace(get=lambda: tmp_dir)
            root.current_folder_parts = []
            dlg = None
            try:
                with (
                    patch("ib_ui.search.ib_src_dialog.enable_maximize_button"),
                    patch("ib_ui.search.ib_src_filters_panel.SearchFiltersPanel.load_initial_values"),
                ):
                    dlg = AdvancedSearchDialog(root)
                dlg.update_idletasks()
                all_buttons = self._collect_ctk_buttons(dlg)
                self._assert_buttons_have_tooltips(all_buttons, "Gelişmiş Arama penceresi")
            finally:
                if dlg is not None:
                    try:
                        dlg.on_close()
                    except Exception:
                        try:
                            dlg.destroy()
                        except Exception:
                            pass
                destroy_tk_root(root)
                if hasattr(db, "close"):
                    db.close()

    def test_status_label_tooltip_shows_full_untruncated_text(self):
        """Yeşil durum kutusunda kısaltılan uzun metnin tooltip açıldığında eksiksiz görüntülendiğini doğrular."""
        import tkinter as tk
        import customtkinter as ctk
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin
        from ib_ui.explorer.ib_window_utils import attach_tooltip

        root = create_test_ctk_root()
        try:
            lbl = ctk.CTkLabel(root, text="Cihaz bekleniyor...", width=285)
            lbl.pack()
            tip = attach_tooltip(lbl, "Durum Bilgisi", description="Cihaz bekleniyor...")
            host = types.SimpleNamespace(
                status_label=lbl,
                _status_tooltip=tip,
                _full_status_text="Cihaz bekleniyor...",
            )
            long_msg = "❚❚ Kaldığı yerden hazır: M.F.Ö. - Ele Güne Karşı Yapayalnız (01:24)"
            MobileExplorerUIMixin.set_status_text(host, long_msg, max_chars=36)

            shown_text = str(lbl.cget("text"))
            self.assertLessEqual(len(shown_text), 36)
            self.assertTrue(shown_text.endswith("..."))
            self.assertEqual(host._full_status_text, long_msg)
            self.assertEqual(lbl._ib_tooltip.description, long_msg)

            tw = lbl._ib_tooltip.show_now()
            self.assertIsNotNone(tw)
            label_texts = []
            stack = list(tw.winfo_children())
            while stack:
                w = stack.pop()
                if isinstance(w, tk.Label):
                    label_texts.append(str(w.cget("text")))
                stack.extend(w.winfo_children())
            self.assertIn(long_msg, label_texts)
            lbl._ib_tooltip.hide()
        finally:
            destroy_tk_root(root)

    def test_status_label_tooltip_keeps_last_15_newest_first_deduped(self):
        """Durum kutusu tooltip'inin ardışık tekrarları tekilleştirerek en yeni üstte olacak biçimde son 15 mesajı tuttuğunu doğrular."""
        import customtkinter as ctk
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin
        from ib_ui.explorer.ib_window_utils import attach_tooltip

        root = create_test_ctk_root()
        try:
            lbl = ctk.CTkLabel(root, text="", width=285)
            lbl.pack()
            tip = attach_tooltip(lbl, "Durum Bilgisi (Son 15 Mesaj)", description="")
            host = types.SimpleNamespace(
                status_label=lbl,
                _status_tooltip=tip,
                _full_status_text="",
                _status_history=[],
            )

            # 1) Ardışık aynı mesaj tek satırda kalmalı
            for _ in range(3):
                MobileExplorerUIMixin.set_status_text(host, "Tekrar")
            self.assertEqual(host._status_history, ["Tekrar"])
            self.assertEqual(tip.description, "Tekrar")

            # 2) Araya farklı mesaj girip tekrar gelirse en üste yeni kayıt olarak eklenmeli
            MobileExplorerUIMixin.set_status_text(host, "B")
            MobileExplorerUIMixin.set_status_text(host, "Tekrar")
            self.assertEqual(host._status_history, ["Tekrar", "B", "Tekrar"])

            # 3) Boş/boşluklu mesaj geçmişe eklenmemeli
            MobileExplorerUIMixin.set_status_text(host, "   ")
            self.assertEqual(host._status_history, ["Tekrar", "B", "Tekrar"])

            # 4) 20 farklı mesajda en yeni 15 kayıt en üstten aşağıya sıralanmalı
            for i in range(1, 21):
                MobileExplorerUIMixin.set_status_text(host, f"Mesaj {i}")
            self.assertEqual(len(host._status_history), 15)
            self.assertEqual(host._status_history[0], "Mesaj 20")
            self.assertEqual(host._status_history[-1], "Mesaj 6")

            lines = tip.description.splitlines()
            self.assertEqual(len(lines), 15)
            self.assertEqual(lines[0], "• Mesaj 20")
            self.assertEqual(lines[-1], "• Mesaj 6")
            self.assertNotIn("Mesaj 5", tip.description)
        finally:
            destroy_tk_root(root)

    def test_main_ui_removed_profile_and_select_all_buttons_and_profile_ctx_bound(self):
        """Ana ekranda profil ve Tümünü Seç düğmelerinin kalktığını ve profile_combo sağ tık bağını doğrular."""
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin

        class _Host(MobileExplorerUIMixin):
            pass

        root = create_test_ctk_root()
        try:
            host = _Host()
            host.main_frame = root
            host.on_profile_changed = lambda _v: None
            host.on_device_selected = lambda _v: None
            host.refresh_drives = lambda: None
            host.open_new_profile_dialog = lambda: None
            host.open_edit_profile_dialog = lambda: None
            host.delete_current_profile = lambda: None
            host.show_profile_combo_context_menu = lambda _e=None: "break"

            MobileExplorerUIMixin.build_top_bar(host)
            for removed_btn in ("new_profile_btn", "edit_profile_btn", "del_profile_btn"):
                self.assertFalse(hasattr(host, removed_btn), f"{removed_btn} kaldırılmış olmalı")
            self.assertTrue(bool(host.profile_combo._entry.bind("<Button-3>")))
            if getattr(host.profile_combo, "_canvas", None) is not None:
                self.assertTrue(bool(host.profile_combo._canvas.bind("<Button-3>")))

            # build_explorer_area içinde select_all_btn artık oluşturulmamalı
            import inspect
            src = inspect.getsource(MobileExplorerUIMixin.build_explorer_area)
            self.assertNotIn("self.select_all_btn", src)
        finally:
            destroy_tk_root(root)

    def test_device_label_click_refresh_and_analysis_results_visibility_lifecycle(self):
        """'Cihaz Seçin' tıklamasıyla yenilemeyi ve alt rozet/Yedekle bölümünün analiz yaşam döngüsünü doğrular."""
        from ib_core.ib_menu_catalog import MenuCatalog
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_manager import MenuManager
        from ib_ui.explorer.ib_ui_builder import MobileExplorerUIMixin
        from intelligent_backup_main import MobileFileExplorer

        class _Host(MobileExplorerUIMixin):
            set_analysis_results_visibility = MobileExplorerUIMixin.set_analysis_results_visibility
            invalidate_analysis = MobileFileExplorer.invalidate_analysis
            set_analyzing_ui_state = MobileFileExplorer.set_analyzing_ui_state
            on_analysis_completed = MobileFileExplorer.on_analysis_completed
            on_analysis_failed = MobileFileExplorer.on_analysis_failed
            on_backup_completed_callback = MobileFileExplorer.on_backup_completed_callback

            def _apply_batch_analysis_ui_state(self, _summary):
                pass

            def update_deleted_badge_visibility(self, prof=None, force_show=False):
                pass

            def set_status_text(self, text):
                self.last_status = text

        root = create_test_ctk_root()
        try:
            host = _Host()
            host.main_frame = root
            host.is_analyzing = False
            host.last_analysis_summary = None
            host.last_status = ""
            refresh_calls = []
            host.on_profile_changed = lambda _v: None
            host.on_device_selected = lambda _v: None
            host.refresh_drives = lambda: refresh_calls.append(True)
            host.show_profile_combo_context_menu = lambda _e=None: "break"
            host.open_restore_dialog = lambda: None
            host.start_analysis = lambda: None
            host.show_analyze_btn_context_menu = lambda _e=None: "break"
            host.start_copy_from_analysis = lambda: None
            host.open_analysis_category_dialog = lambda _c: None

            # Madde 1: Yenile düğmesi kaldırılmış, Cihaz Seçin etiketi tıklanabilir ve tooltip'li
            MobileExplorerUIMixin.build_top_bar(host)
            self.assertFalse(hasattr(host, "refresh_btn"))
            self.assertEqual(host.label.cget("cursor"), "hand2")
            tip = getattr(host.label, "_ib_tooltip", None)
            self.assertIsNotNone(tip)
            self.assertIn("yenile", (tip.title + " " + tip.description).lower())
            lbl_bind = host.label._label.bind("<Button-1>")
            cvs_bind = host.label._canvas.bind("<Button-1>")
            self.assertTrue(bool(lbl_bind))
            self.assertTrue(bool(cvs_bind))
            root.deiconify()
            root.update()
            host.label._label.event_generate("<Button-1>", x=5, y=5)
            root.update()
            self.assertEqual(len(refresh_calls), 1)
            root.withdraw()

            # Madde 2: Açılışta rozet alanı ve Yedekle düğmesi gizli, Geri Dön ve Analiz Et görünür
            MobileExplorerUIMixin.build_action_bar(host)
            root.update_idletasks()
            self.assertEqual(host.badges_area.winfo_manager(), "")
            self.assertEqual(host.copy_btn.winfo_manager(), "")
            self.assertEqual(host.restore_btn.winfo_manager(), "pack")
            self.assertEqual(host.analyze_btn.winfo_manager(), "pack")

            # Analiz tamamlandığında ikisi de görünür
            summary = {
                "new_count": 2,
                "new_bytes": 1024,
                "updated_count": 0,
                "updated_bytes": 0,
                "skipped_count": 1,
                "skipped_bytes": 512,
                "excluded_count": 0,
                "deleted_count": 0,
                "deleted_bytes": 0,
                "total_copy_count": 2,
                "total_copy_bytes": 1024,
                "processed_count": 3,
                "scanned_folders": 1,
                "analysis_duration_ms": 120,
                "tasks": [],
                "cancelled": False,
            }
            host.on_analysis_completed(summary)
            root.update_idletasks()
            self.assertEqual(host.badges_area.winfo_manager(), "pack")
            self.assertEqual(host.copy_btn.winfo_manager(), "pack")

            # Yedekleme tamamlandığında tekrar gizlenir
            host.on_backup_completed_callback(2, 1024)
            root.update_idletasks()
            self.assertEqual(host.badges_area.winfo_manager(), "")
            self.assertEqual(host.copy_btn.winfo_manager(), "")

            # Analiz devam ederken gizli kalır
            host.set_analyzing_ui_state(True)
            root.update_idletasks()
            self.assertEqual(host.badges_area.winfo_manager(), "")
            self.assertEqual(host.copy_btn.winfo_manager(), "")

            # Kullanım modunda main.tools.backup kapalıyken rozetler görünür ama Yedekle gizli kalır
            cat = register_main_screen_catalog(MenuCatalog())
            mgr = MenuManager(catalog=cat)
            mgr.set_active_mode("custom:NoBackup", disabled_item_ids={"main.tools.backup"}, notify=False)
            host.menu_manager = mgr
            host.on_analysis_completed(summary)
            root.update_idletasks()
            self.assertEqual(host.badges_area.winfo_manager(), "pack")
            self.assertEqual(host.copy_btn.winfo_manager(), "")
        finally:
            destroy_tk_root(root)
