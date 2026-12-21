"""Sanal arama sekmesi (Feed to Listbox) öğeleri için ana pencere Hızlı Ön İzleme testleri."""

import os
import tempfile
from tkinter import ttk
import types
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_core.ib_src_engine import SearchResultItem
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.search.ib_src_feed_bridge import build_explorer_item_from_search_result


def _collect_textbox_texts(widget):
    """Ön izleme içerik çerçevesi altındaki tüm CTkTextbox metinlerini toplar."""
    texts = []
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkTextbox):
            texts.append(child.get("1.0", "end-1c"))
        texts.extend(_collect_textbox_texts(child))
    return texts


class TestSearchFeedPreview(unittest.TestCase):
    """Listeye Aktar ile aktarılan dosyaların PreviewPane içinde doğru açıldığını doğrulayan testler."""

    def test_preview_pane_resolves_search_feed_item_full_path_even_with_empty_folder_context(self):
        """current_folder_object=None ve current_folder_parts=[] iken full_path üzerinden ön izlemenin çalıştığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            py_path = os.path.join(tmpdir, "örnek.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write('print("merhaba")\n')

            res_item = SearchResultItem(
                name="örnek.py",
                full_path=py_path,
                parent_dir=tmpdir,
                rel_dir=".\\",
                rel_path="örnek.py",
                is_folder=False,
                file_type="Dosya",
                size_bytes=17,
                size_display="17 B",
                mtime_ts=1700000000.0,
                date_display="01.01.2026 12:00",
                ext=".py",
            )
            feed_dict = build_explorer_item_from_search_result(res_item)

            root = ctk.CTk()
            root.withdraw()
            try:
                tree = ttk.Treeview(root)
                rid = tree.insert("", "end", text=" örnek.py")
                tree.selection_set(rid)

                fake_app = types.SimpleNamespace(
                    file_list=tree,
                    current_items_data={rid: feed_dict},
                    current_device={"type": "DISK", "name": "C:", "path": "C:\\"},
                    current_folder_object=None,
                    current_folder_parts=[],
                )
                pane = PreviewPane(root, app=fake_app)
                self.assertEqual(pane._resolve_local_path(fake_app.current_device, "örnek.py", feed_dict), py_path)

                with patch.object(pane, "winfo_ismapped", return_value=True):
                    with patch.object(pane, "_render_text_preview", wraps=pane._render_text_preview) as spy_render:
                        pane.update_preview_now()
                        spy_render.assert_called_once_with(py_path, feed_dict)

                rendered = "\n".join(_collect_textbox_texts(pane.content_frame))
                self.assertIn("merhaba", rendered)
                self.assertNotIn("yerel diskte bulunamadı", rendered)
            finally:
                destroy_tk_root(root)

    def test_preview_pane_search_feed_item_does_not_fallback_to_mtp_when_mtp_device_active(self):
        """Ana pencerede MTP cihazı seçiliyken bile sanal arama öğesinin MTP indirme akışına düşmediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            py_path = os.path.join(tmpdir, "notlar.py")
            with open(py_path, "w", encoding="utf-8") as fh:
                fh.write("x = 42\n")

            existing_item = {
                "name": "notlar.py",
                "full_path": py_path,
                "type": "Dosya",
                "size": "7 B",
                "date": "01.01.2026 12:00",
                "is_folder": False,
                "is_search_feed_item": True,
            }
            missing_item = {
                "name": "silinmis.py",
                "full_path": os.path.join(tmpdir, "silinmis.py"),
                "type": "Dosya",
                "size": "7 B",
                "date": "01.01.2026 12:00",
                "is_folder": False,
                "is_search_feed_item": True,
            }

            root = ctk.CTk()
            root.withdraw()
            try:
                tree = ttk.Treeview(root)
                r1 = tree.insert("", "end", text=" notlar.py")
                r2 = tree.insert("", "end", text=" silinmis.py")
                fake_app = types.SimpleNamespace(
                    file_list=tree,
                    current_items_data={r1: existing_item, r2: missing_item},
                    current_device={"type": "MTP", "name": "Phone"},
                    current_folder_object=None,
                    current_folder_parts=[],
                )
                pane = PreviewPane(root, app=fake_app)

                with patch.object(pane, "winfo_ismapped", return_value=True):
                    tree.selection_set(r1)
                    with patch.object(pane, "preview_file", wraps=pane.preview_file) as spy_preview:
                        pane.update_preview_now()
                        self.assertEqual(spy_preview.call_args.args[0], py_path)
                        self.assertIsNone(spy_preview.call_args.kwargs["mtp_fetch_callback"])

                    tree.selection_set(r2)
                    with patch.object(pane, "preview_file", wraps=pane.preview_file) as spy_preview:
                        pane.update_preview_now()
                        self.assertIsNone(spy_preview.call_args.kwargs["mtp_fetch_callback"])
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
