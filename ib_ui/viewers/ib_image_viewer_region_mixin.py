"""Görsel İnceleyici için fare ile bölge seçimi, sağ tık bağlam menüsü ve seçili bölge Türkçe OCR Mixin'i."""

import math
import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, Optional, Tuple

import customtkinter as ctk
from PIL import Image

from ib_core.ib_image_converter import export_image_ocr_to_text, save_pil_image_to_path
from ib_core.ib_pdf_ocr import PdfOcrResult, run_windows_ocr_on_image
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.viewers.ib_image_viewer_ocr_dialog import open_image_ocr_result_dialog

_MIN_REGION_PX = 4


class ImageViewerRegionMixin:
    """ImageViewerDialog üzerinde dikdörtgen bölge seçimi, kırpma ve sağ tık 'Metne Çevir' (OCR) işlemlerini yönetir."""

    def _init_region_selection_state(self) -> None:
        """Bölge seçimi, tuval koordinat eşlemesi, bağlam menüsü ve OCR penceresi durum alanlarını başlatır."""
        self._region_select_mode = False
        self._sel_img_rect: Optional[Tuple[int, int, int, int]] = None
        self._sel_drag_start_canvas: Optional[Tuple[float, float]] = None
        self._sel_drag_cur_canvas: Optional[Tuple[float, float]] = None
        self._img_canvas_bbox: Optional[Tuple[float, float, float, float]] = None
        self._img_draw_size: Tuple[int, int] = (0, 0)
        self._canvas_ctx_menu: Optional[tk.Menu] = None
        self._ocr_win: Optional[ctk.CTkToplevel] = None

    def _is_canvas_pannable(self) -> bool:
        """Çizilen görselin mevcut tuval görünür alanından büyük olup olmadığını döndürür."""
        draw_w, draw_h = self._img_draw_size
        if draw_w <= 0 or draw_h <= 0:
            return False
        try:
            cw = max(100, int(self._canvas.winfo_width() or 960))
            ch = max(100, int(self._canvas.winfo_height() or 600))
        except (tk.TclError, AttributeError):
            cw, ch = 960, 600
        return bool(draw_w > cw or draw_h > ch)

    def _should_start_region_selection(self, event: Any) -> bool:
        """Sol fare tuşunun kaydırma yerine bölge seçimi başlatıp başlatmayacağını belirler."""
        if self._transformed_pil is None or self._img_canvas_bbox is None:
            return False
        if self._region_select_mode:
            return True
        if bool(getattr(event, "state", 0) & 0x0001):
            return True
        return not self._is_canvas_pannable()

    def _clamp_canvas_point_to_image(self, cx: float, cy: float) -> Tuple[float, float]:
        """Verilen tuval koordinatını çizili görselin sınır dikdörtgeni içine sıkıştırır."""
        bbox = self._img_canvas_bbox
        if bbox is None:
            return cx, cy
        left, top, right, bottom = bbox
        return (
            max(left, min(right, float(cx))),
            max(top, min(bottom, float(cy))),
        )

    def _canvas_rect_to_image_rect(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
    ) -> Optional[Tuple[int, int, int, int]]:
        """Tuval koordinatlarındaki dikdörtgeni aktif görselin tam piksel koordinatlarına dönüştürür."""
        if self._transformed_pil is None or self._img_canvas_bbox is None:
            return None
        draw_w, draw_h = self._img_draw_size
        if draw_w <= 0 or draw_h <= 0:
            return None
        img_w, img_h = self._transformed_pil.size
        left, top, right, bottom = self._img_canvas_bbox

        cx0 = max(left, min(right, min(float(x0), float(x1))))
        cy0 = max(top, min(bottom, min(float(y0), float(y1))))
        cx1 = max(left, min(right, max(float(x0), float(x1))))
        cy1 = max(top, min(bottom, max(float(y0), float(y1))))
        if (cx1 - cx0) < 1.0 or (cy1 - cy0) < 1.0:
            return None

        scale_x = float(img_w) / float(draw_w)
        scale_y = float(img_h) / float(draw_h)
        px0 = max(0, min(img_w, int(math.floor((cx0 - left) * scale_x))))
        py0 = max(0, min(img_h, int(math.floor((cy0 - top) * scale_y))))
        px1 = max(0, min(img_w, int(math.ceil((cx1 - left) * scale_x))))
        py1 = max(0, min(img_h, int(math.ceil((cy1 - top) * scale_y))))
        if (px1 - px0) < _MIN_REGION_PX or (py1 - py0) < _MIN_REGION_PX:
            return None
        return (px0, py0, px1, py1)

    def _image_rect_to_canvas_rect(
        self,
        img_rect: Optional[Tuple[int, int, int, int]],
    ) -> Optional[Tuple[float, float, float, float]]:
        """Aktif görsel piksel dikdörtgenini güncel tuval koordinatlarına yansıtır."""
        if img_rect is None or self._transformed_pil is None or self._img_canvas_bbox is None:
            return None
        draw_w, draw_h = self._img_draw_size
        img_w, img_h = self._transformed_pil.size
        if draw_w <= 0 or draw_h <= 0 or img_w <= 0 or img_h <= 0:
            return None
        left, top, _right, _bottom = self._img_canvas_bbox
        scale_x = float(draw_w) / float(img_w)
        scale_y = float(draw_h) / float(img_h)
        px0, py0, px1, py1 = img_rect
        return (
            left + px0 * scale_x,
            top + py0 * scale_y,
            left + px1 * scale_x,
            top + py1 * scale_y,
        )

    def _is_canvas_point_in_selection(self, cx: float, cy: float, tolerance: float = 4.0) -> bool:
        """Verilen tuval koordinatının aktif seçili bölge dikdörtgeni içinde olup olmadığını döndürür."""
        rect = self._image_rect_to_canvas_rect(self._sel_img_rect)
        if rect is None:
            return False
        x0, y0, x1, y1 = rect
        tol = max(0.0, float(tolerance))
        return bool((x0 - tol) <= cx <= (x1 + tol) and (y0 - tol) <= cy <= (y1 + tol))

    def _update_canvas_cursor(self) -> None:
        """Aktif bölge seçme modu ve yakınlaştırma durumuna göre tuval imlecini günceller."""
        canvas = getattr(self, "_canvas", None)
        if canvas is None:
            return
        if self._region_select_mode or self._sel_drag_start_canvas is not None:
            cursor = "crosshair"
        elif self._is_canvas_pannable():
            cursor = "fleur"
        else:
            cursor = "arrow"
        try:
            canvas.configure(cursor=cursor)
        except tk.TclError:
            pass

    def _update_region_button_style(self, theme: Optional[Dict[str, Any]] = None) -> None:
        """Araç çubuğundaki 'Bölge Seç' düğmesinin aktif/pasif görünümünü aktif temayla yeniler."""
        btn = getattr(self, "_btn_select_region", None)
        if btn is None:
            return
        th = theme if theme is not None else get_theme()
        try:
            if self._region_select_mode:
                btn.configure(fg_color="#1f538d", hover_color="#14375e", text_color="#ffffff")
            else:
                btn.configure(
                    fg_color=th["btn_muted"],
                    hover_color=th["btn_muted_hover"],
                    text_color=th["text_primary"],
                )
        except tk.TclError:
            pass

    def toggle_region_select_mode(self, enabled: Optional[bool] = None) -> bool:
        """Görsel üzerinde bölge seçme modunu açar, kapatır veya tersine çevirir."""
        target = (not self._region_select_mode) if enabled is None else bool(enabled)
        self._region_select_mode = target
        self._update_region_button_style()
        self._update_canvas_cursor()
        self._update_status_bar()
        return self._region_select_mode

    def _draw_selection_overlay(
        self,
        canvas_rect: Optional[Tuple[float, float, float, float]] = None,
    ) -> None:
        """Tuval üzerinde çift katmanlı kesikli seçim çerçevesini ve boyut etiketini çizer."""
        canvas = getattr(self, "_canvas", None)
        if canvas is None:
            return
        try:
            canvas.delete("region_sel")
        except tk.TclError:
            return
        rect = canvas_rect if canvas_rect is not None else self._image_rect_to_canvas_rect(self._sel_img_rect)
        if rect is None:
            return
        x0, y0, x1, y1 = rect
        if abs(x1 - x0) < 2.0 or abs(y1 - y0) < 2.0:
            return
        left, top, right, bottom = min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

        img_rect = self._canvas_rect_to_image_rect(left, top, right, bottom)
        dim_txt = f"{img_rect[2] - img_rect[0]} × {img_rect[3] - img_rect[1]} px" if img_rect else ""
        try:
            canvas.create_rectangle(
                left, top, right, bottom,
                outline="#000000", width=3, dash=(6, 4), tags=("region_sel",),
            )
            canvas.create_rectangle(
                left, top, right, bottom,
                outline="#38bdf8", width=2, dash=(6, 4), tags=("region_sel",),
            )
            if dim_txt:
                lbl_y = top - 12.0 if top >= 24.0 else top + 12.0
                lbl_x = left + 4.0
                text_id = canvas.create_text(
                    lbl_x, lbl_y, text=dim_txt, anchor="w",
                    fill="#f8fafc", font=("Segoe UI", 9, "bold"), tags=("region_sel",),
                )
                tb = canvas.bbox(text_id)
                if tb:
                    bg_id = canvas.create_rectangle(
                        tb[0] - 4, tb[1] - 2, tb[2] + 4, tb[3] + 2,
                        fill="#0f172a", outline="#38bdf8", width=1, tags=("region_sel",),
                    )
                    canvas.tag_lower(bg_id, text_id)
        except tk.TclError:
            pass

    def clear_region_selection(self, update_status: bool = True) -> None:
        """Aktif bölge seçimini ve tuvaldeki seçim çerçevesini temizler."""
        self._sel_img_rect = None
        self._sel_drag_start_canvas = None
        self._sel_drag_cur_canvas = None
        canvas = getattr(self, "_canvas", None)
        if canvas is not None:
            try:
                canvas.delete("region_sel")
            except tk.TclError:
                pass
        self._update_canvas_cursor()
        if update_status:
            self._update_status_bar()

    def set_region_selection_pixels(
        self,
        rect: Optional[Tuple[int, int, int, int]],
    ) -> Optional[Tuple[int, int, int, int]]:
        """Aktif görsel piksel koordinatlarında programatik olarak bölge seçimi tanımlar."""
        if rect is None or self._transformed_pil is None:
            self.clear_region_selection()
            return None
        img_w, img_h = self._transformed_pil.size
        px0 = max(0, min(img_w, int(min(rect[0], rect[2]))))
        py0 = max(0, min(img_h, int(min(rect[1], rect[3]))))
        px1 = max(0, min(img_w, int(max(rect[0], rect[2]))))
        py1 = max(0, min(img_h, int(max(rect[1], rect[3]))))
        if (px1 - px0) < _MIN_REGION_PX or (py1 - py0) < _MIN_REGION_PX:
            self.clear_region_selection()
            return None
        self._sel_img_rect = (px0, py0, px1, py1)
        self._draw_selection_overlay()
        self._update_status_bar()
        return self._sel_img_rect

    def _on_canvas_left_press(self, event: Any) -> None:
        """Sol fare basıldığında aktif moda göre bölge seçimini veya kaydırmayı başlatır."""
        if self._should_start_region_selection(event):
            try:
                cx = float(self._canvas.canvasx(event.x))
                cy = float(self._canvas.canvasy(event.y))
            except tk.TclError:
                return
            clamped = self._clamp_canvas_point_to_image(cx, cy)
            self._sel_drag_start_canvas = clamped
            self._sel_drag_cur_canvas = clamped
            self._update_canvas_cursor()
            return
        self._on_pan_start(event)

    def _on_canvas_left_drag(self, event: Any) -> None:
        """Sol fare sürüklenirken bölge çerçevesini canlı çizer veya görseli kaydırır."""
        if self._sel_drag_start_canvas is not None:
            try:
                cx = float(self._canvas.canvasx(event.x))
                cy = float(self._canvas.canvasy(event.y))
            except tk.TclError:
                return
            cur = self._clamp_canvas_point_to_image(cx, cy)
            self._sel_drag_cur_canvas = cur
            sx, sy = self._sel_drag_start_canvas
            self._draw_selection_overlay((sx, sy, cur[0], cur[1]))
            return
        self._on_pan_drag(event)

    def _on_canvas_left_release(self, event: Any) -> None:
        """Sol fare bırakıldığında bölge seçimini tamamlar veya kaydırmayı bitirir."""
        if self._sel_drag_start_canvas is not None:
            sx, sy = self._sel_drag_start_canvas
            try:
                cx = float(self._canvas.canvasx(event.x))
                cy = float(self._canvas.canvasy(event.y))
            except tk.TclError:
                cx, cy = sx, sy
            ex, ey = self._clamp_canvas_point_to_image(cx, cy)
            self._sel_drag_start_canvas = None
            self._sel_drag_cur_canvas = None
            if abs(ex - sx) < 4.0 or abs(ey - sy) < 4.0:
                self.clear_region_selection(update_status=True)
                return
            img_rect = self._canvas_rect_to_image_rect(sx, sy, ex, ey)
            if img_rect is None:
                self.clear_region_selection(update_status=True)
                return
            self._sel_img_rect = img_rect
            self._draw_selection_overlay()
            self._update_canvas_cursor()
            self._update_status_bar()
            try:
                rw = img_rect[2] - img_rect[0]
                rh = img_rect[3] - img_rect[1]
                self._lbl_status_left.configure(
                    text=f"✂️ Seçili bölge: {rw} × {rh} px  •  Sağ tık → Metne Çevir  •  Esc: Temizle"
                )
            except tk.TclError:
                pass
            return
        self._on_pan_end(event)

    def _handle_escape_key(self, _event: Any = None) -> str:
        """Esc tuşuyla önce bölge seçimini, sonra bölge seçme modunu, ikisi de yoksa pencereyi kapatır."""
        if self._sel_img_rect is not None:
            self.clear_region_selection()
            return "break"
        if self._region_select_mode:
            self.toggle_region_select_mode(False)
            return "break"
        self._cleanup_and_destroy()
        return "break"

    def get_selected_region_pil(self) -> Optional[Image.Image]:
        """Seçili dikdörtgen bölgenin tam çözünürlüklü kırpılmış Pillow kopyasını döndürür."""
        if self._transformed_pil is None or self._sel_img_rect is None:
            return None
        img_w, img_h = self._transformed_pil.size
        px0, py0, px1, py1 = self._sel_img_rect
        px0 = max(0, min(img_w, int(px0)))
        py0 = max(0, min(img_h, int(py0)))
        px1 = max(0, min(img_w, int(px1)))
        py1 = max(0, min(img_h, int(py1)))
        if (px1 - px0) < _MIN_REGION_PX or (py1 - py0) < _MIN_REGION_PX:
            return None
        return self._transformed_pil.crop((px0, py0, px1, py1)).copy()

    def _destroy_canvas_context_menu(self) -> None:
        """Açık veya önceki tuval sağ tık menüsünü güvenli biçimde yok eder."""
        old_menu = getattr(self, "_canvas_ctx_menu", None)
        if old_menu is not None:
            try:
                old_menu.destroy()
            except tk.TclError:
                pass
        self._canvas_ctx_menu = None

    def _build_canvas_context_menu(self, inside_selection: bool) -> tk.Menu:
        """Sağ tık konumuna göre tema uyumlu tuval bağlam menüsünü oluşturur."""
        self._destroy_canvas_context_menu()
        menu_opts: Dict[str, Any] = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 11),
        }
        try:
            from ib_core.ib_menu_manager import get_menu_manager

            menu_opts.update(get_menu_manager().get_menu_style(theme_dict=get_theme()))
        except Exception:
            pass

        menu = tk.Menu(self, **menu_opts)
        has_sel = self._sel_img_rect is not None
        if inside_selection and has_sel:
            menu.add_command(label="📝 Metne Çevir", command=self.ocr_selected_region)
            menu.add_command(label="💾 Metne Çevir (.txt Kaydet)...", command=self.export_selected_region_ocr_txt)
            menu.add_separator()
            menu.add_command(
                label="✂️ Seçili Bölgeyi Görsel Olarak Kaydet...",
                command=self.export_selected_region_as_image,
            )
            menu.add_command(label="✕ Seçimi Temizle", command=self.clear_region_selection)
        else:
            if has_sel:
                menu.add_command(label="📝 Seçili Bölgeyi Metne Çevir", command=self.ocr_selected_region)
                menu.add_command(label="✕ Seçimi Temizle", command=self.clear_region_selection)
                menu.add_separator()
            menu.add_command(label="📝 Tüm Görseli Metne Çevir", command=self.ocr_current_image)
            menu.add_command(
                label="💾 Tüm Görseli Metne Çevir (.txt)...",
                command=self.export_current_image_ocr_txt,
            )
            menu.add_separator()
            mode_lbl = "✂️ Bölge Seç Modunu Kapat (S)" if self._region_select_mode else "✂️ Bölge Seç Modunu Aç (S)"
            menu.add_command(label=mode_lbl, command=self.toggle_region_select_mode)

        self._canvas_ctx_menu = menu
        return menu

    def _on_canvas_right_click(self, event: Any) -> str:
        """Tuvalde sağ tıklandığında konuma duyarlı 'Metne Çevir' bağlam menüsünü açar."""
        if self._transformed_pil is None:
            return "break"
        try:
            cx = float(self._canvas.canvasx(event.x))
            cy = float(self._canvas.canvasy(event.y))
        except tk.TclError:
            return "break"
        inside = self._is_canvas_point_in_selection(cx, cy)
        menu = self._build_canvas_context_menu(inside_selection=inside)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass
        return "break"

    def ocr_selected_region(self, show_dialog: bool = True) -> Optional[PdfOcrResult]:
        """Yalnızca seçili bölgenin kırpılmış görseli üzerinde Windows yerleşik Türkçe OCR çalıştırır."""
        cropped = self.get_selected_region_pil()
        if cropped is None:
            messagebox.showinfo(
                "Bölge Seçilmedi",
                "Lütfen önce görüntü üzerinde fare ile bir bölge işaretleyin.",
                parent=self,
            )
            return None
        try:
            self._lbl_status_left.configure(text="⏳ Seçili bölge metne çevriliyor...")
            self.update_idletasks()
        except tk.TclError:
            pass
        res = run_windows_ocr_on_image(cropped, preferred_lang="tr-TR")
        if res.ok:
            lang_info = f" [{res.language_tag}]" if res.language_tag else ""
            try:
                self._lbl_status_left.configure(
                    text=f"📝 Seçili bölge OCR tamamlandı{lang_info}: {res.char_count:,} karakter"
                )
            except tk.TclError:
                pass
            if show_dialog:
                self._show_image_ocr_result_dialog(
                    res, title_suffix=f"Seçili Bölge ({cropped.width} × {cropped.height} px)"
                )
        else:
            try:
                self._lbl_status_left.configure(text=f"⚠️ {res.error}")
            except tk.TclError:
                pass
            messagebox.showwarning("Metne Çevir (OCR)", res.error or "Metin tanıma başarısız oldu.", parent=self)
        return res

    def ocr_current_image(self, show_dialog: bool = True) -> Optional[PdfOcrResult]:
        """Aktif dönüşümlü görselin tamamı üzerinde Windows yerleşik Türkçe OCR çalıştırıp sonucu gösterir."""
        pil_img = getattr(self, "_transformed_pil", None)
        if pil_img is None:
            return None
        try:
            self._lbl_status_left.configure(text="⏳ Görsel metne çevriliyor...")
            self.update_idletasks()
        except tk.TclError:
            pass
        res = run_windows_ocr_on_image(pil_img, preferred_lang="tr-TR")
        if res.ok:
            lang_info = f" [{res.language_tag}]" if res.language_tag else ""
            try:
                self._lbl_status_left.configure(text=f"📝 OCR tamamlandı{lang_info}: {res.char_count:,} karakter")
            except tk.TclError:
                pass
            if show_dialog:
                self._show_image_ocr_result_dialog(res, title_suffix=os.path.basename(self.file_path))
        else:
            try:
                self._lbl_status_left.configure(text=f"⚠️ {res.error}")
            except tk.TclError:
                pass
            messagebox.showwarning("Metne Çevir (OCR)", res.error or "Metin tanıma başarısız oldu.", parent=self)
        return res

    def export_selected_region_ocr_txt(self, dest_path: Optional[str] = None) -> str:
        """Yalnızca seçili bölgenin OCR metnini UTF-8 .txt dosyasına kaydeder."""
        cropped = self.get_selected_region_pil()
        if cropped is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Seçili Bölge OCR Metnini Kaydet (.txt)",
                initialdir=os.path.dirname(getattr(self, "file_path", "") or ""),
                initialfile=f"{self._default_export_stem()}_bolge.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, char_cnt, lang_tag, err = export_image_ocr_to_text("", chosen, pil_image=cropped)
        if not ok:
            messagebox.showerror("OCR Hatası", err or "Metin tanıma başarısız oldu.", parent=self)
            return ""
        lang_info = f" ({lang_tag})" if lang_tag else ""
        try:
            self._lbl_status_left.configure(
                text=f"📝 Bölge OCR kaydedildi: {os.path.basename(chosen)} ({char_cnt:,} karakter{lang_info})"
            )
        except tk.TclError:
            pass
        return os.path.abspath(chosen)

    def export_selected_region_as_image(self, dest_path: Optional[str] = None) -> str:
        """Yalnızca seçili bölgeyi seçilen görsel veya PDF biçiminde diske kaydeder."""
        cropped = self.get_selected_region_pil()
        if cropped is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Seçili Bölgeyi Görsel Olarak Kaydet",
                initialdir=os.path.dirname(getattr(self, "file_path", "") or ""),
                initialfile=f"{self._default_export_stem()}_bolge.png",
                defaultextension=".png",
                filetypes=[
                    ("PNG Görseli", "*.png"),
                    ("JPEG Görseli", "*.jpg *.jpeg"),
                    ("WebP Görseli", "*.webp"),
                    ("BMP Görseli", "*.bmp"),
                    ("TIFF Görseli", "*.tif *.tiff"),
                    ("PDF Belgesi", "*.pdf"),
                    ("Tüm Dosyalar", "*.*"),
                ],
            )
        if not chosen:
            return ""
        ok, saved, err = save_pil_image_to_path(cropped, chosen)
        if not ok:
            messagebox.showerror("Kaydetme Hatası", err or "Seçili bölge kaydedilemedi.", parent=self)
            return ""
        try:
            self._lbl_status_left.configure(text=f"✂️ Bölge kaydedildi: {os.path.basename(saved)}")
        except tk.TclError:
            pass
        return saved

    def _show_image_ocr_result_dialog(self, res: PdfOcrResult, title_suffix: str) -> ctk.CTkToplevel:
        """OCR sonucunu Türkçe arama, kopyalama ve .txt kaydetme destekli ayrı pencerede gösterir."""
        return open_image_ocr_result_dialog(self, res, title_suffix=title_suffix)

    def _destroy_ocr_window(self) -> None:
        """Açık OCR sonuç penceresi varsa güvenli biçimde kapatır."""
        win = getattr(self, "_ocr_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        self._ocr_win = None

    def _cleanup_region_resources(self) -> None:
        """Bölge seçimi menüsü ve OCR penceresi kaynaklarını güvenli biçimde temizler."""
        self._destroy_canvas_context_menu()
        self._destroy_ocr_window()
