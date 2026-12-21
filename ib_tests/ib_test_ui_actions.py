"""ib_ui_actions iletişim kutuları için izole regresyon testleri."""

import os
import tempfile
import time
import types
import unittest
from unittest.mock import patch

from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, is_benign_ctk_after_error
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
