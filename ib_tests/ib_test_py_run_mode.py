"""Python Editör 'Temp Run (Klasöründe)' çalıştırma modu için izole regresyon testleri."""

import json
import os
import tempfile
import time
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_db.ib_database import BackupDatabase
from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_editor.ib_py_run_config import RUN_MODE_TEMP_IN_PLACE, VALID_RUN_MODES
from ib_tests.ib_test_helpers import destroy_tk_root


class TestPythonEditorInPlaceTempRun(unittest.TestCase):
    """Temp Run (Klasöründe) modunun orijinal dosyayı bozmadan kendi klasöründe çalıştığını ve geçici dosyayı sildiğini doğrular."""

    @staticmethod
    def _wait_for_runner_exit(root, ed, timeout_sec=5.0):
        """Alt sürecin bitip çıkış olayının konsola işlenmesini bekler."""
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            ed._poll_runner_queue()
            root.update()
            if not ed.runner.is_running and "Çalışıyor" not in ed.console_panel.exit_badge.cget("text"):
                return True
            time.sleep(0.03)
        return False

    def test_temp_run_in_place_dirty_preserves_original_reads_local_settings_and_cleans_up(self):
        """Kaydedilmemiş değişiklikler varken Temp Run (Klasöründe) kendi klasöründeki ayar dosyasını okur, orijinal dosyayı değiştirmez ve geçici dosyayı siler."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "test.db"))
            proj_dir = os.path.join(tmp_dir, "my_app")
            os.makedirs(proj_dir, exist_ok=True)

            settings_path = os.path.join(proj_dir, "app_settings.json")
            with open(settings_path, "w", encoding="utf-8") as fh:
                json.dump({"theme": "forest"}, fh)

            script_path = os.path.join(proj_dir, "demo_app.py")
            orig_code = (
                "import json, os\n"
                "cfg_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app_settings.json')\n"
                "print('ORIG_MODE:', json.load(open(cfg_p, encoding='utf-8'))['theme'])\n"
            )
            with open(script_path, "w", encoding="utf-8") as fh:
                fh.write(orig_code)

            root = ctk.CTk()
            root.withdraw()
            root.db = db
            try:
                ed = PyEditorDialog(root, script_path, read_only=False, source_context="local")
                ed.update()

                cfg = ed.console_panel.config_bar
                self.assertIn(RUN_MODE_TEMP_IN_PLACE, VALID_RUN_MODES)
                self.assertTrue(cfg.set_run_mode(RUN_MODE_TEMP_IN_PLACE))
                self.assertEqual(cfg.get_run_mode(), RUN_MODE_TEMP_IN_PLACE)
                self.assertEqual(db.get_setting("py_editor_run_mode"), RUN_MODE_TEMP_IN_PLACE)

                # 1) Değişiklik yokken doğrudan orijinal dosya çalışır (geçici dosya üretmez)
                self.assertFalse(ed.is_dirty)
                self.assertTrue(ed.run_current_script())
                self.assertIsNone(ed._last_run_temp_path)
                self.assertTrue(self._wait_for_runner_exit(root, ed))
                out_clean = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn("[Temp Run • Klasöründe]", out_clean)
                self.assertIn("ORIG_MODE: forest", out_clean)

                # 2) Kaydedilmemiş değişiklik varken orijinal klasörde geçici kopya çalışır, orijinal dosya değişmez
                edited_code = orig_code.replace("ORIG_MODE:", "DIRTY_IN_PLACE:")
                ed.code_text.delete("1.0", "end")
                ed.code_text.insert("1.0", edited_code)
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)

                self.assertTrue(ed.run_current_script())
                tmp_used = ed._last_run_temp_path
                self.assertIsNotNone(tmp_used)
                self.assertEqual(os.path.normcase(os.path.dirname(tmp_used)), os.path.normcase(proj_dir))
                self.assertTrue(self._wait_for_runner_exit(root, ed))

                out_dirty = ed.console_panel.console_text.get("1.0", "end-1c")
                self.assertIn("DIRTY_IN_PLACE: forest", out_dirty)
                self.assertTrue(ed.is_dirty)
                self.assertFalse(os.path.exists(tmp_used))
                with open(script_path, "r", encoding="utf-8") as fh:
                    self.assertIn("ORIG_MODE:", fh.read())

                # 3) Yazılamayan klasörde otomatik olarak güvenli sistem Temp klasörüne düşer
                orig_ntf = tempfile.NamedTemporaryFile
                def _fail_in_proj(*args, **kwargs):
                    if kwargs.get("dir") and os.path.normcase(kwargs["dir"]) == os.path.normcase(proj_dir):
                        raise PermissionError("read-only dir")
                    return orig_ntf(*args, **kwargs)

                with patch("ib_editor.ib_py_runner.tempfile.NamedTemporaryFile", side_effect=_fail_in_proj):
                    fallback_path, used_in_place = ed._create_temp_run_script("print(1)\n", in_place=True)
                self.assertFalse(used_in_place)
                self.assertNotEqual(os.path.normcase(os.path.dirname(fallback_path)), os.path.normcase(proj_dir))
                if os.path.isfile(fallback_path):
                    os.remove(fallback_path)

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
