"""Breadcrumb akıllı kısaltma ve tıklanabilir '...' açılır menüsü için izole regresyon testleri."""

import tkinter as tk
import types
import unittest
from unittest.mock import patch

import customtkinter as ctk

from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root
from ib_ui.explorer.ib_breadcrumb_bar import (
    compute_breadcrumb_layout,
    render_breadcrumb_bar,
)

DEEP_PARTS = [
    "DMAG (C:)",
    "Kullanıcılar",
    "ASUS",
    "Masaüstü",
    "Python Projects",
    "Intelligent Backup",
    "ib-venv",
    "Lib",
    "site-packages",
]


def _fake_measure(scale=1.0):
    """Testler için deterministik ve DPI ölçekli metin genişliği ölçüm fonksiyonu döndürür."""
    def _measure(text, is_bold):
        factor = 7.6 if is_bold else 7.0
        return int(round(len(text) * factor * scale))
    return _measure


class TestBreadcrumbLayout(unittest.TestCase):
    """compute_breadcrumb_layout saf yerleşim algoritması için birim testleri."""

    def test_empty_parts_returns_empty_layout(self):
        """Boş klasör listesinde boş yerleşim döndürüldüğünü doğrular."""
        layout = compute_breadcrumb_layout([], 600, _fake_measure(1.0), scaling=1.0)
        self.assertEqual(layout.items, [])
        self.assertEqual(layout.hidden_indices, [])
        self.assertEqual(layout.total_phys_width, 0)

    def test_short_path_keeps_all_segments_without_ellipsis(self):
        """Geniş alana sığan kısa klasör yolunda '...' oluşturulmadığını doğrular."""
        parts = ["DMAG (C:)", "Lib", "site-packages"]
        layout = compute_breadcrumb_layout(parts, 600, _fake_measure(1.0), scaling=1.0)
        self.assertEqual(layout.hidden_indices, [])
        self.assertEqual([it.display_text for it in layout.items], parts)
        self.assertTrue(layout.items[-1].is_last)
        self.assertLessEqual(layout.total_phys_width, 600)

    def test_deep_path_collapses_middle_and_never_overflows_across_dpi_scales(self):
        """9 kademeli derin yolda kökün ve aktif klasörün korunup ara klasörlerin gizlendiğini ve taşmadığını doğrular."""
        for scale in (1.0, 1.25, 1.5):
            for avail_w in (420, 520, 640):
                with self.subTest(scale=scale, avail_w=avail_w):
                    layout = compute_breadcrumb_layout(
                        DEEP_PARTS, avail_w, _fake_measure(scale), scaling=scale
                    )
                    self.assertLessEqual(layout.total_phys_width, avail_w)
                    self.assertEqual(layout.items[0].index, 0)
                    self.assertEqual(layout.items[1].kind, "ellipsis")
                    self.assertEqual(layout.items[-1].full_text, "site-packages")
                    self.assertEqual(layout.items[-1].display_text, "site-packages")
                    self.assertTrue(layout.items[-1].is_last)
                    self.assertTrue(layout.hidden_indices)
                    self.assertNotIn(0, layout.hidden_indices)
                    self.assertNotIn(len(DEEP_PARTS) - 1, layout.hidden_indices)

    def test_very_narrow_width_hides_root_and_truncates_current_safely(self):
        """Çok dar genişlikte kökün gizlenip ultra dar genişlikte aktif klasörün kısaltılarak sığdırıldığını doğrular."""
        layout_root_hidden = compute_breadcrumb_layout(
            DEEP_PARTS, 200, _fake_measure(1.0), scaling=1.0
        )
        self.assertLessEqual(layout_root_hidden.total_phys_width, 200)
        self.assertEqual(layout_root_hidden.items[0].kind, "ellipsis")
        self.assertIn(0, layout_root_hidden.hidden_indices)

        layout_ultra = compute_breadcrumb_layout(
            DEEP_PARTS, 110, _fake_measure(1.0), scaling=1.0
        )
        self.assertEqual(layout_ultra.items[0].kind, "ellipsis")
        self.assertTrue(layout_ultra.items[-1].is_truncated)
        self.assertTrue(layout_ultra.items[-1].display_text.endswith("…"))

    def test_long_parent_name_is_truncated_with_flag(self):
        """Çok uzun bir ara klasör adının karakter sınırına göre kısaltılıp işaretlendiğini doğrular."""
        parts = ["DMAG (C:)", "Cok_Uzun_Ara_Klasor_Adi_Ornek_Test", "son"]
        layout = compute_breadcrumb_layout(
            parts, 320, _fake_measure(1.0), scaling=1.0, max_seg_chars=18
        )
        self.assertEqual(layout.hidden_indices, [])
        self.assertTrue(layout.items[1].is_truncated)
        self.assertTrue(layout.items[1].display_text.endswith("…"))
        self.assertEqual(layout.items[1].full_text, parts[1])

    def test_single_short_hidden_folder_is_not_hidden_behind_ellipsis(self):
        """Tek bir kısa ara klasörün '...' arkasına gizlenmeyip doğrudan gösterildiğini doğrular."""
        parts = ["DMAG (C:)", "a", "Lib", "site-packages"]
        # Sadece bu 4 öğe tam sığacak genişliği verip '...' kullanılmadığını kontrol et.
        tight_full = compute_breadcrumb_layout(parts, 400, _fake_measure(1.0), scaling=1.0)
        self.assertEqual(tight_full.hidden_indices, [])
        self.assertEqual([it.display_text for it in tight_full.items], parts)


class TestBreadcrumbWidgetAndMenu(unittest.TestCase):
    """render_breadcrumb_bar ve '...' açılır menüsü için gerçek CTk widget testleri."""

    def _make_dummy_app(self, frame, parts):
        """Breadcrumb çizimi ve menü etkileşimi için hafif sahte uygulama nesnesi oluşturur."""
        navigated = []
        shown_dialog = []
        app = types.SimpleNamespace(
            breadcrumb_frame=frame,
            current_folder_parts=list(parts),
            _last_breadcrumb_sig=None,
            _breadcrumb_overflow_menu=None,
            navigate_to_breadcrumb_depth=lambda d: navigated.append(d),
            show_full_content_path_dialog=lambda: shown_dialog.append(True),
        )
        return app, navigated, shown_dialog

    def test_render_deep_path_creates_clickable_ellipsis_and_overflow_menu(self):
        """Dar CTkFrame içinde '...' butonunun oluştuğunu ve açılır menüden tıklamanın doğru seviyeye gittiğini doğrular."""
        root = create_test_ctk_root()
        try:
            frame = ctk.CTkFrame(root, width=480, height=30)
            frame.pack_propagate(False)
            frame.pack()
            root.update_idletasks()

            app, navigated, shown_dialog = self._make_dummy_app(frame, DEEP_PARTS)
            with patch.object(frame, "winfo_width", return_value=480):
                render_breadcrumb_bar(app)

            buttons = [w for w in frame.winfo_children() if isinstance(w, ctk.CTkButton)]
            texts = [b.cget("text") for b in buttons]
            self.assertIn("...", texts)
            self.assertEqual(texts[-1], "site-packages")

            ellipsis_btn = next(b for b in buttons if b.cget("text") == "...")
            with patch.object(tk.Menu, "tk_popup") as mock_popup:
                ellipsis_btn._command()
                mock_popup.assert_called_once()

            menu = app._breadcrumb_overflow_menu
            self.assertIsNotNone(menu)
            # İlk gizlenen öğe index 1 ('Kullanıcılar') olmalı.
            first_label = menu.entrycget(0, "label")
            self.assertIn("Kullanıcılar", first_label)
            menu.invoke(0)
            self.assertEqual(navigated, [1])

            last_idx = menu.index("end")
            menu.invoke(last_idx)
            self.assertEqual(shown_dialog, [True])
        finally:
            destroy_tk_root(root)

    def test_render_caches_signature_and_rebuilds_when_cleared(self):
        """Aynı imza için yeniden çizim yapılmadığını, _last_breadcrumb_sig=None sonrası yeniden çizildiğini doğrular."""
        root = create_test_ctk_root()
        try:
            frame = ctk.CTkFrame(root, width=520, height=30)
            frame.pack()
            root.update_idletasks()

            app, _nav, _dlg = self._make_dummy_app(frame, ["DMAG (C:)", "Test"])
            with patch.object(frame, "winfo_width", return_value=520):
                render_breadcrumb_bar(app)
                first_children = list(frame.winfo_children())
                render_breadcrumb_bar(app)
                second_children = list(frame.winfo_children())
                self.assertEqual(first_children, second_children)

                app._last_breadcrumb_sig = None
                render_breadcrumb_bar(app)
                third_children = list(frame.winfo_children())
                self.assertNotEqual(first_children, third_children)
        finally:
            destroy_tk_root(root)

    def test_render_empty_parts_shows_default_label(self):
        """Klasör yolu boşken varsayılan 'Dosyalar ve Klasörler' etiketinin çizildiğini doğrular."""
        root = create_test_ctk_root()
        try:
            frame = ctk.CTkFrame(root, width=520, height=30)
            frame.pack()
            root.update_idletasks()

            app, _nav, _dlg = self._make_dummy_app(frame, [])
            with patch.object(frame, "winfo_width", return_value=520):
                render_breadcrumb_bar(app)

            labels = [w for w in frame.winfo_children() if isinstance(w, ctk.CTkLabel)]
            self.assertEqual(len(labels), 1)
            self.assertIn("Dosyalar ve Klasörler", labels[0].cget("text"))
        finally:
            destroy_tk_root(root)
