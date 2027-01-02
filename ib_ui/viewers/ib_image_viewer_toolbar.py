"""Görsel İnceleyici için kompakt 2 satırlı araç çubuğu ve çok sayfalı TIFF sayfa şeridi oluşturucu."""

import tkinter as tk
from typing import Any, Dict

import customtkinter as ctk

from ib_core.ib_safety_utils import reveal_in_explorer, safe_open_file
from ib_ui.explorer.ib_window_utils import attach_tooltip


def build_image_viewer_toolbar(viewer: Any) -> None:
    """Görsel İnceleyici üst araç çubuğunu 2 kompakt satır ve çok sayfalı TIFF gezinme şeridi olarak oluşturur."""
    viewer._toolbar = ctk.CTkFrame(viewer, corner_radius=8)
    viewer._toolbar.pack(fill="x", padx=10, pady=(10, 6))

    # 1. Satır: Klasör içi gezinme (sol) ve dosya/dönüştürme işlemleri (sağ)
    viewer._toolbar_row1 = ctk.CTkFrame(viewer._toolbar, fg_color="transparent", height=36)
    viewer._toolbar_row1.pack(fill="x", padx=6, pady=(6, 2))
    viewer._toolbar_row1.pack_propagate(False)

    viewer._btn_prev = ctk.CTkButton(
        viewer._toolbar_row1, text="◀ Önceki", width=84, height=28, corner_radius=6,
        command=lambda: viewer.step_image(-1),
    )
    viewer._btn_prev.pack(side="left", padx=(2, 4), pady=4)
    attach_tooltip(viewer._btn_prev, "Önceki Görsel", "Klasördeki önceki görseli açar.", shortcut="←")

    viewer._lbl_counter = ctk.CTkLabel(
        viewer._toolbar_row1, text="1 / 1", width=60, font=ctk.CTkFont(size=12, weight="bold")
    )
    viewer._lbl_counter.pack(side="left", padx=2)

    viewer._btn_next = ctk.CTkButton(
        viewer._toolbar_row1, text="Sonraki ▶", width=86, height=28, corner_radius=6,
        command=lambda: viewer.step_image(1),
    )
    viewer._btn_next.pack(side="left", padx=(4, 8), pady=4)
    attach_tooltip(viewer._btn_next, "Sonraki Görsel", "Klasördeki sonraki görseli açar.", shortcut="→")

    viewer._btn_open_ext = ctk.CTkButton(
        viewer._toolbar_row1, text="Varsayılan", width=90, height=28, corner_radius=6,
        command=lambda: safe_open_file(viewer.file_path, parent=viewer),
    )
    viewer._btn_open_ext.pack(side="right", padx=(4, 2), pady=4)
    attach_tooltip(viewer._btn_open_ext, "Varsayılan Uygulama", "Görseli Windows varsayılan görüntüleyicisinde açar.")

    viewer._btn_export = ctk.CTkButton(
        viewer._toolbar_row1, text="Dönüştür ▾", width=96, height=28, corner_radius=6,
        command=viewer._open_image_export_menu,
    )
    viewer._btn_export.pack(side="right", padx=4, pady=4)
    attach_tooltip(viewer._btn_export, "Dönüştür / Dışa Aktar", "Farklı görsel biçimi, PDF veya OCR (.txt) olarak kaydeder.")

    viewer._btn_reveal = ctk.CTkButton(
        viewer._toolbar_row1, text="Klasörde Göster", width=112, height=28, corner_radius=6,
        command=lambda: reveal_in_explorer(viewer.file_path),
    )
    viewer._btn_reveal.pack(side="right", padx=4, pady=4)
    attach_tooltip(viewer._btn_reveal, "Klasörde Göster", "Dosyayı Windows Gezgini içinde seçili açar.")

    # 2. Satır: Zoom ve döndürme/aynalama kontrolleri
    viewer._toolbar_row2 = ctk.CTkFrame(viewer._toolbar, fg_color="transparent", height=36)
    viewer._toolbar_row2.pack(fill="x", padx=6, pady=(2, 6))
    viewer._toolbar_row2.pack_propagate(False)

    viewer._btn_zoom_out = ctk.CTkButton(
        viewer._toolbar_row2, text="−", width=32, height=28, corner_radius=6,
        font=ctk.CTkFont(size=14, weight="bold"), command=viewer.zoom_out,
    )
    viewer._btn_zoom_out.pack(side="left", padx=(2, 2), pady=4)
    attach_tooltip(viewer._btn_zoom_out, "Uzaklaştır", "Görseli küçültür.", shortcut="Fare Tekerleği / -")

    viewer._lbl_zoom = ctk.CTkLabel(
        viewer._toolbar_row2, text="%100", width=54, font=ctk.CTkFont(size=12, weight="bold")
    )
    viewer._lbl_zoom.pack(side="left", padx=2)

    viewer._btn_zoom_in = ctk.CTkButton(
        viewer._toolbar_row2, text="+", width=32, height=28, corner_radius=6,
        font=ctk.CTkFont(size=14, weight="bold"), command=viewer.zoom_in,
    )
    viewer._btn_zoom_in.pack(side="left", padx=2, pady=4)
    attach_tooltip(viewer._btn_zoom_in, "Yakınlaştır", "Görseli büyütür.", shortcut="Fare Tekerleği / +")

    viewer._btn_fit = ctk.CTkButton(
        viewer._toolbar_row2, text="Sığdır", width=64, height=28, corner_radius=6, command=viewer.fit_to_window
    )
    viewer._btn_fit.pack(side="left", padx=(6, 2), pady=4)
    attach_tooltip(viewer._btn_fit, "Pencereye Sığdır", "Görseli mevcut pencere boyutuna sığdırır.", shortcut="F / 0")

    viewer._btn_actual = ctk.CTkButton(
        viewer._toolbar_row2, text="%100", width=54, height=28, corner_radius=6, command=viewer.actual_size
    )
    viewer._btn_actual.pack(side="left", padx=(2, 12), pady=4)
    attach_tooltip(viewer._btn_actual, "Gerçek Boyut", "Görseli %100 doğal çözünürlüğünde gösterir.", shortcut="1")

    viewer._btn_rot_left = ctk.CTkButton(
        viewer._toolbar_row2, text="↺ 90°", width=60, height=28, corner_radius=6,
        command=lambda: viewer.rotate_by(-90),
    )
    viewer._btn_rot_left.pack(side="left", padx=2, pady=4)
    attach_tooltip(viewer._btn_rot_left, "Sola Döndür", "Görünümü saat yönünün tersine 90° döndürür.", shortcut="Shift+R")

    viewer._btn_rot_right = ctk.CTkButton(
        viewer._toolbar_row2, text="↻ 90°", width=60, height=28, corner_radius=6,
        command=lambda: viewer.rotate_by(90),
    )
    viewer._btn_rot_right.pack(side="left", padx=2, pady=4)
    attach_tooltip(viewer._btn_rot_right, "Sağa Döndür", "Görünümü saat yönünde 90° döndürür.", shortcut="R")

    viewer._btn_flip_h = ctk.CTkButton(
        viewer._toolbar_row2, text="⇄ Ayna", width=66, height=28, corner_radius=6, command=viewer.toggle_flip_horizontal
    )
    viewer._btn_flip_h.pack(side="left", padx=2, pady=4)
    attach_tooltip(viewer._btn_flip_h, "Yatay Aynala", "Görünümü yatay eksende çevirir.", shortcut="H")

    viewer._btn_flip_v = ctk.CTkButton(
        viewer._toolbar_row2, text="⇅ Dikey", width=64, height=28, corner_radius=6, command=viewer.toggle_flip_vertical
    )
    viewer._btn_flip_v.pack(side="left", padx=2, pady=4)
    attach_tooltip(viewer._btn_flip_v, "Dikey Aynala", "Görünümü dikey eksende çevirir.", shortcut="V")

    viewer._btn_reset_tx = ctk.CTkButton(
        viewer._toolbar_row2, text="Sıfırla", width=60, height=28, corner_radius=6, command=viewer.reset_transforms
    )
    viewer._btn_reset_tx.pack(side="left", padx=(4, 2), pady=4)
    attach_tooltip(viewer._btn_reset_tx, "Dönüşümleri Sıfırla", "Döndürme ve aynalama etkilerini temizler.")

    viewer._btn_select_region = ctk.CTkButton(
        viewer._toolbar_row2, text="✂️ Bölge Seç", width=104, height=28, corner_radius=6,
        command=viewer.toggle_region_select_mode,
    )
    viewer._btn_select_region.pack(side="left", padx=(10, 2), pady=4)
    attach_tooltip(
        viewer._btn_select_region,
        "Bölge Seç (OCR)",
        "Görselde fareyle bölge işaretleyip sağ tık → 'Metne Çevir' ile yalnızca o bölgedeki metni okuyun.",
        shortcut="S / Shift+Sürükle",
    )

    # Çok sayfalı belge (TIFF) gezinme şeridi (yalnızca n_frames > 1 olduğunda görünür)
    viewer._page_bar = ctk.CTkFrame(viewer, corner_radius=8, height=34)
    viewer._page_bar.pack_propagate(False)
    viewer._lbl_page_title = ctk.CTkLabel(
        viewer._page_bar, text="📄 Çok Sayfalı Belge", font=ctk.CTkFont(size=11, weight="bold")
    )
    viewer._lbl_page_title.pack(side="left", padx=(12, 8))
    viewer._btn_page_prev = ctk.CTkButton(
        viewer._page_bar, text="◀ Önceki Sayfa", width=106, height=24, corner_radius=6,
        command=lambda: viewer.step_page(-1),
    )
    viewer._btn_page_prev.pack(side="left", padx=4, pady=5)
    viewer._lbl_page_counter = ctk.CTkLabel(
        viewer._page_bar, text="Sayfa 1 / 1", width=96, font=ctk.CTkFont(size=12, weight="bold")
    )
    viewer._lbl_page_counter.pack(side="left", padx=6)
    viewer._btn_page_next = ctk.CTkButton(
        viewer._page_bar, text="Sonraki Sayfa ▶", width=108, height=24, corner_radius=6,
        command=lambda: viewer.step_page(1),
    )
    viewer._btn_page_next.pack(side="left", padx=4, pady=5)


def apply_image_viewer_toolbar_theme(viewer: Any, theme: Dict[str, Any]) -> None:
    """Aktif temayı Görsel İnceleyici araç çubuğu ve çok sayfalı TIFF sayfa şeridine uygular."""
    surface = theme["bg_surface"]
    text_main = theme["text_primary"]
    text_muted = theme["text_muted"]
    muted_btn = theme["btn_muted"]
    muted_hover = theme["btn_muted_hover"]
    try:
        viewer._toolbar.configure(fg_color=surface)
        viewer._page_bar.configure(fg_color=surface)
        viewer._lbl_counter.configure(text_color=text_main)
        viewer._lbl_page_title.configure(text_color=text_muted)
        viewer._lbl_page_counter.configure(text_color=text_main)
        viewer._lbl_zoom.configure(text_color=text_main)
        for btn in (
            viewer._btn_prev, viewer._btn_next, viewer._btn_page_prev, viewer._btn_page_next,
            viewer._btn_zoom_out, viewer._btn_zoom_in,
            viewer._btn_fit, viewer._btn_actual, viewer._btn_rot_left, viewer._btn_rot_right,
            viewer._btn_flip_h, viewer._btn_flip_v, viewer._btn_reset_tx,
            viewer._btn_reveal, viewer._btn_export, viewer._btn_open_ext,
        ):
            btn.configure(fg_color=muted_btn, hover_color=muted_hover, text_color=text_main)
        if hasattr(viewer, "_update_region_button_style"):
            viewer._update_region_button_style(theme)
        elif getattr(viewer, "_btn_select_region", None) is not None:
            viewer._btn_select_region.configure(fg_color=muted_btn, hover_color=muted_hover, text_color=text_main)
    except tk.TclError:
        pass
