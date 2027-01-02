"""Görsel İnceleyici için gezinme, yakınlaştırma, döndürme, aynalama ve dönüştürme/dışa aktarma Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Optional
import customtkinter as ctk

from ib_core.ib_image_converter import (
    convert_images_to_pdf,
    export_image_ocr_to_text,
    save_pil_image_to_path,
)

_MIN_ZOOM = 0.10
_MAX_ZOOM = 8.00
_ZOOM_FACTOR = 1.15


class ImageViewerOpsMixin:
    """ImageViewerDialog için gezinme, zoom/pan, dönüşüm ve farklı biçim/PDF/OCR dışa aktarım metotları."""

    def step_image(self, delta: int) -> bool:
        """Klasördeki önceki (-1) veya sonraki (+1) görsele döngüsel olarak geçer."""
        if len(self._siblings) <= 1:
            return False
        new_idx = (self._sibling_idx + int(delta)) % len(self._siblings)
        return self.load_image(self._siblings[new_idx])

    def step_page(self, delta: int) -> bool:
        """Çok sayfalı TIFF belgesinde önceki (-1) veya sonraki (+1) sayfaya geçer."""
        total = int(getattr(self, "_page_count", 1) or 1)
        if total <= 1:
            return False
        cur = int(getattr(self, "_page_idx", 0) or 0)
        new_idx = max(0, min(total - 1, cur + int(delta)))
        if new_idx == cur:
            return True
        return bool(self._load_multipage_frame(new_idx))

    def set_zoom(self, zoom: float, fit_mode: bool = False) -> None:
        """Yakınlaştırma oranını sınırlar içinde ayarlar ve tuvali yeniden çizer."""
        self._fit_mode = bool(fit_mode)
        self._zoom = max(_MIN_ZOOM, min(_MAX_ZOOM, float(zoom)))
        self._render_canvas()

    def zoom_in(self) -> None:
        """Yakınlaştırma oranını bir adım artırır."""
        self.set_zoom(self._zoom * _ZOOM_FACTOR, fit_mode=False)

    def zoom_out(self) -> None:
        """Yakınlaştırma oranını bir adım azaltır."""
        self.set_zoom(self._zoom / _ZOOM_FACTOR, fit_mode=False)

    def fit_to_window(self) -> None:
        """Görseli mevcut pencere boyutlarına sığdırır."""
        self._fit_mode = True
        self._render_canvas()

    def actual_size(self) -> None:
        """Görseli %100 doğal piksel boyutunda gösterir."""
        self.set_zoom(1.0, fit_mode=False)

    def rotate_by(self, degrees: int) -> None:
        """Görünümü verilen derece kadar saat yönünde döndürür (orijinal dosyayı değiştirmez)."""
        self._rotation_deg = (self._rotation_deg + int(degrees)) % 360
        if hasattr(self, "clear_region_selection"):
            self.clear_region_selection(update_status=False)
        self._rebuild_transformed_image()
        self._render_canvas()

    def toggle_flip_horizontal(self) -> None:
        """Yatay aynalama durumunu tersine çevirir."""
        self._flip_h = not self._flip_h
        if hasattr(self, "clear_region_selection"):
            self.clear_region_selection(update_status=False)
        self._rebuild_transformed_image()
        self._render_canvas()

    def toggle_flip_vertical(self) -> None:
        """Dikey aynalama durumunu tersine çevirir."""
        self._flip_v = not self._flip_v
        if hasattr(self, "clear_region_selection"):
            self.clear_region_selection(update_status=False)
        self._rebuild_transformed_image()
        self._render_canvas()

    def reset_transforms(self) -> None:
        """Tüm döndürme ve aynalama dönüşümlerini sıfırlayıp pencereye sığdırır."""
        self._rotation_deg = 0
        self._flip_h = False
        self._flip_v = False
        self._fit_mode = True
        if hasattr(self, "clear_region_selection"):
            self.clear_region_selection(update_status=False)
        self._rebuild_transformed_image()
        self._render_canvas()

    def _on_canvas_configure(self, _event: Any = None) -> None:
        """Pencere yeniden boyutlandığında sığdır modundaysa görseli yumuşakça yeniden ölçekler."""
        if self._destroyed or not self._fit_mode or self._transformed_pil is None:
            return
        self._debouncer.schedule("img_fit", 60, self._render_canvas)

    def _on_mouse_wheel(self, event: Any) -> None:
        """Fare tekerleği ile yakınlaştırıp uzaklaştırır."""
        if self._transformed_pil is None:
            return
        delta = getattr(event, "delta", 0)
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()

    def _on_canvas_double_click(self, _event: Any = None) -> None:
        """Tuvale çift tıklandığında Sığdır ile %100 görünüm arasında geçiş yapar."""
        if self._fit_mode:
            self.actual_size()
        else:
            self.fit_to_window()

    def _on_pan_start(self, event: Any) -> None:
        """Fare ile sürükleyerek kaydırma başlangıcını kaydeder."""
        try:
            self._canvas.scan_mark(event.x, event.y)
            self._pan_start = (event.x, event.y)
        except tk.TclError:
            pass

    def _on_pan_drag(self, event: Any) -> None:
        """Yakınlaştırılmış görseli fare hareketiyle pürüzsüz kaydırır."""
        if self._pan_start is None:
            return
        try:
            self._canvas.scan_dragto(event.x, event.y, gain=1)
        except tk.TclError:
            pass

    def _on_pan_end(self, _event: Any = None) -> None:
        """Sürükleyerek kaydırmayı sonlandırır."""
        self._pan_start = None

    def _default_export_stem(self) -> str:
        """Dışa aktarma diyalogları için uzantısız temel dosya adını döndürür."""
        base = os.path.basename(getattr(self, "file_path", "") or "gorsel")
        return os.path.splitext(base)[0].strip() or "gorsel"

    def _open_image_export_menu(self) -> None:
        """Araç çubuğundaki Dönüştür düğmesi altında yerel, kararlı ve tema uyumlu biçim/PDF/OCR menüsünü açar."""
        btn = getattr(self, "_btn_export", None)
        if btn is None:
            return
        old_menu = getattr(self, "_export_popup_menu", None)
        if old_menu is not None:
            try:
                old_menu.destroy()
            except tk.TclError:
                pass
            self._export_popup_menu = None

        menu_opts = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 11),
        }
        try:
            from ib_core.ib_menu_manager import get_menu_manager
            from ib_ui.explorer.ib_theme import get_theme

            menu_opts.update(get_menu_manager().get_menu_style(theme_dict=get_theme()))
        except Exception:
            pass

        menu = tk.Menu(self, **menu_opts)
        total_pages = int(getattr(self, "_page_count", 1) or 1)
        cur_page_num = int(getattr(self, "_page_idx", 0) or 0) + 1
        if total_pages > 1:
            actions = (
                (f"Tüm Sayfaları PDF Olarak Kaydet ({total_pages} sayfa)...", self.export_all_pages_as_pdf),
                (f"Sadece Bu Sayfayı PDF Olarak Kaydet (Sayfa {cur_page_num})...", self.export_current_image_as_pdf),
                ("Sadece Bu Sayfayı Farklı Biçimde Kaydet (PNG/JPG/...)...", self.export_current_image_as),
                (f"Tüm Sayfaları Metne Çevir (OCR .txt — {total_pages} sayfa)...", self.export_all_pages_ocr_txt),
                ("Sadece Bu Sayfayı Metne Çevir (OCR .txt)...", self.export_current_image_ocr_txt),
            )
        else:
            actions = (
                ("Farklı Biçimde Kaydet (PNG/JPG/WEBP/BMP/TIFF/ICO)...", self.export_current_image_as),
                ("PDF Olarak Kaydet (.pdf)...", self.export_current_image_as_pdf),
                ("Metne Çevir (OCR .txt)...", self.export_current_image_ocr_txt),
            )
        for text, fn in actions:
            menu.add_command(label=text, command=fn)
        self._export_popup_menu = menu

        btn.update_idletasks()
        x_root = max(0, btn.winfo_rootx())
        y_root = btn.winfo_rooty() + btn.winfo_height() + 2
        try:
            menu.tk_popup(x_root, y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def export_current_image_as(self, dest_path: Optional[str] = None) -> str:
        """Aktif dönüşümlü görseli seçilen hedef görsel biçiminde (veya tek sayfa PDF) kaydeder."""
        pil_img = getattr(self, "_transformed_pil", None)
        if pil_img is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Görseli Farklı Biçimde Kaydet",
                initialdir=os.path.dirname(getattr(self, "file_path", "") or ""),
                initialfile=f"{self._default_export_stem()}.png",
                defaultextension=".png",
                filetypes=[
                    ("PNG Görseli", "*.png"),
                    ("JPEG Görseli", "*.jpg *.jpeg"),
                    ("WebP Görseli", "*.webp"),
                    ("BMP Görseli", "*.bmp"),
                    ("TIFF Görseli", "*.tif *.tiff"),
                    ("ICO İkonu", "*.ico"),
                    ("PDF Belgesi", "*.pdf"),
                    ("Tüm Dosyalar", "*.*"),
                ],
            )
        if not chosen:
            return ""
        ok, saved, err = save_pil_image_to_path(pil_img, chosen)
        if not ok:
            messagebox.showerror("Kaydetme Hatası", err or "Görsel kaydedilemedi.", parent=self)
            return ""
        try:
            self._lbl_status_left.configure(text=f"💾 Kaydedildi: {os.path.basename(saved)}")
        except tk.TclError:
            pass
        return saved

    def export_current_image_as_pdf(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Aktif dönüşümlü görseli tek sayfa A4 PDF olarak kaydeder; istenirse PDF Okuyucu'da açar."""
        pil_img = getattr(self, "_transformed_pil", None)
        if pil_img is None:
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="PDF Olarak Kaydet",
                initialdir=os.path.dirname(getattr(self, "file_path", "") or ""),
                initialfile=f"{self._default_export_stem()}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, saved, err = save_pil_image_to_path(pil_img, chosen)
        if not ok:
            messagebox.showerror("PDF Hatası", err or "PDF oluşturulamadı.", parent=self)
            return ""
        try:
            self._lbl_status_left.configure(text=f"📕 PDF kaydedildi: {os.path.basename(saved)}")
        except tk.TclError:
            pass
        if interactive and ask_preview:
            if messagebox.askyesno(
                "PDF Oluşturuldu",
                f"Görsel PDF olarak kaydedildi:\n{saved}\n\nPDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

                PdfViewerDialog(getattr(self, "parent_app", None) or self, saved, {"name": os.path.basename(saved), "full_path": saved})
        return saved

    def export_all_pages_as_pdf(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Çok sayfalı TIFF belgesindeki tüm sayfaları tek PDF dosyasında ayrı sayfalar olarak kaydeder."""
        src = getattr(self, "file_path", "") or ""
        if not src or not os.path.isfile(src):
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Tüm Sayfaları PDF Olarak Kaydet",
                initialdir=os.path.dirname(src),
                initialfile=f"{self._default_export_stem()}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, page_cnt, err = convert_images_to_pdf([src], chosen, fit_page="a4")
        if not ok:
            messagebox.showerror("PDF Hatası", err or "Çok sayfalı PDF oluşturulamadı.", parent=self)
            return ""
        try:
            self._lbl_status_left.configure(text=f"📕 PDF kaydedildi ({page_cnt} sayfa): {os.path.basename(chosen)}")
        except tk.TclError:
            pass
        if interactive and ask_preview:
            if messagebox.askyesno(
                "PDF Oluşturuldu",
                f"Tüm sayfalar ({page_cnt} sayfa) PDF olarak kaydedildi:\n{chosen}\n\nPDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

                PdfViewerDialog(getattr(self, "parent_app", None) or self, chosen, {"name": os.path.basename(chosen), "full_path": chosen})
        return os.path.abspath(chosen)

    def export_all_pages_ocr_txt(self, dest_path: Optional[str] = None) -> str:
        """Çok sayfalı TIFF belgesindeki tüm sayfaları Türkçe OCR ile tek UTF-8 .txt dosyasına kaydeder."""
        src = getattr(self, "file_path", "") or ""
        if not src or not os.path.isfile(src):
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Tüm Sayfaların OCR Metnini Kaydet (.txt)",
                initialdir=os.path.dirname(src),
                initialfile=f"{self._default_export_stem()}.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, char_cnt, lang_tag, err = export_image_ocr_to_text(src, chosen)
        if not ok:
            messagebox.showerror("OCR Hatası", err or "Metin tanıma başarısız oldu.", parent=self)
            return ""
        lang_info = f" ({lang_tag})" if lang_tag else ""
        try:
            self._lbl_status_left.configure(
                text=f"📝 OCR kaydedildi: {os.path.basename(chosen)} ({char_cnt:,} karakter{lang_info})"
            )
        except tk.TclError:
            pass
        return os.path.abspath(chosen)

    def export_current_image_ocr_txt(self, dest_path: Optional[str] = None) -> str:
        """Aktif dönüşümlü görsel üzerinde Windows yerleşik Türkçe OCR çalıştırıp UTF-8 .txt olarak kaydeder."""
        pil_img = getattr(self, "_transformed_pil", None)
        if pil_img is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="OCR Metni Kaydet (.txt)",
                initialdir=os.path.dirname(getattr(self, "file_path", "") or ""),
                initialfile=f"{self._default_export_stem()}.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, char_cnt, lang_tag, err = export_image_ocr_to_text("", chosen, pil_image=pil_img)
        if not ok:
            messagebox.showerror("OCR Hatası", err or "Metin tanıma başarısız oldu.", parent=self)
            return ""
        lang_info = f" ({lang_tag})" if lang_tag else ""
        try:
            self._lbl_status_left.configure(
                text=f"📝 OCR kaydedildi: {os.path.basename(chosen)} ({char_cnt:,} karakter{lang_info})"
            )
        except tk.TclError:
            pass
        return os.path.abspath(chosen)
