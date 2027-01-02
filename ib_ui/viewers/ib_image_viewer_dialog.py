"""Görsel dosyaları için zoom, kaydırma, döndürme, aynalama ve klasör içi gezinmeli Görsel İnceleyici penceresi."""

import os
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_format_utils import IMAGE_EXTS, format_file_size
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import Debouncer, configure_modal_dialog, safe_after
from ib_ui.viewers.ib_image_viewer_ops_mixin import ImageViewerOpsMixin
from ib_ui.viewers.ib_image_viewer_region_mixin import ImageViewerRegionMixin
from ib_ui.viewers.ib_image_viewer_toolbar import (
    apply_image_viewer_toolbar_theme,
    build_image_viewer_toolbar,
)
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin, focus_child_dialog

VIEWABLE_IMAGE_EXTS = IMAGE_EXTS | frozenset({".tif", ".tiff", ".ico"})
_ANIMATED_FORMATS = frozenset({"GIF", "WEBP", "APNG"})
_MULTIPAGE_DOC_FORMATS = frozenset({"TIFF", "TIF"})

_RESAMPLE_LANCZOS = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)


def open_image_item_in_viewer(app: Any, item_info: Optional[Dict[str, Any]]) -> Any:
    """Ana tabloda seçilen yerel veya MTP cihazındaki görüntü dosyasını Görsel İnceleyici penceresinde açar."""
    if not app or not item_info or item_info.get("is_folder") or item_info.get("is_parent_nav"):
        return None
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        return ImageViewerDialog(app, local_path, item_info=item_info)

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"⏳ Görsel açılıyor: {name}")

        def _worker() -> None:
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: ImageViewerDialog(app, p, item_info=item_info))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından görsel okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return None

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte açılamadı.", parent=app)
    return None


class ImageViewerDialog(ctk.CTkToplevel, ViewerBaseMixin, ImageViewerOpsMixin, ImageViewerRegionMixin):
    """EXIF uyumlu, zoom/pan, döndürme, aynalama, animasyonlu GIF/WebP ve klasör gezinmeli Görsel İnceleyici."""

    def __init__(self, parent: Any, file_path: str, item_info: Optional[Dict[str, Any]] = None) -> None:
        """Görsel İnceleyici penceresini başlatır ve hedef dosyayı yükler."""
        super().__init__(parent)
        self.parent_app = parent
        self.item_info = dict(item_info or {})
        self.file_path = os.path.abspath(file_path)

        self._base_pil: Optional[Image.Image] = None
        self._transformed_pil: Optional[Image.Image] = None
        self._photo_ref: Optional[ImageTk.PhotoImage] = None
        self._canvas_img_id: Optional[int] = None
        self._image_format = ""
        self._image_mode = ""
        self._orig_size: Tuple[int, int] = (0, 0)
        self._file_size = 0
        self._load_error = ""

        self._anim_frames: List[Image.Image] = []
        self._anim_durations: List[int] = []
        self._anim_idx = 0
        self._anim_after_id = None
        self._page_count = 1
        self._page_idx = 0

        self._zoom = 1.0
        self._fit_mode = True
        self._rotation_deg = 0
        self._flip_h = False
        self._flip_v = False
        self._pan_start: Optional[Tuple[int, int]] = None
        self._destroyed = False
        self._debouncer = Debouncer(self)
        self._init_region_selection_state()

        self._siblings: List[str] = self._collect_sibling_images(self.file_path)
        self._sibling_idx = self._find_sibling_index(self.file_path)

        self.title(f"Görsel İnceleyici — {os.path.basename(self.file_path)}")
        configure_modal_dialog(
            self, parent=parent, width=1060, height=740, min_width=720, min_height=480, modal=False
        )
        self.protocol("WM_DELETE_WINDOW", self._cleanup_and_destroy)
        self.enable_window_maximize(bind_f11=True, start_maximized=False)

        self._build_ui()
        self._bind_shortcuts()
        self.apply_theme()
        self.load_image(self.file_path)
        focus_child_dialog(self)

    def _collect_sibling_images(self, target_path: str) -> List[str]:
        """Aktif klasördeki diğer yerel görüntü dosyalarını gezinme sırasına göre toplar."""
        norm_target = os.path.normcase(os.path.abspath(target_path))
        results: List[str] = []
        seen = set()

        folder_items = getattr(self.parent_app, "current_folder_all_items", None) or []
        for it in folder_items:
            if not isinstance(it, dict) or it.get("is_folder") or it.get("is_parent_nav"):
                continue
            fp = str(it.get("full_path") or "").strip()
            if not fp:
                continue
            if os.path.splitext(fp)[1].lower() not in VIEWABLE_IMAGE_EXTS:
                continue
            if not os.path.isfile(fp):
                continue
            abs_p = os.path.abspath(fp)
            key = os.path.normcase(abs_p)
            if key not in seen:
                seen.add(key)
                results.append(abs_p)

        if norm_target not in seen and os.path.isdir(os.path.dirname(target_path)):
            folder_dir = os.path.dirname(target_path)
            try:
                names = sorted(os.listdir(folder_dir), key=lambda s: s.lower())
            except OSError:
                names = []
            results = []
            for nm in names:
                if os.path.splitext(nm)[1].lower() not in VIEWABLE_IMAGE_EXTS:
                    continue
                full_p = os.path.join(folder_dir, nm)
                if os.path.isfile(full_p):
                    results.append(os.path.abspath(full_p))

        if not results and os.path.isfile(target_path):
            results.append(os.path.abspath(target_path))
        return results

    def _find_sibling_index(self, target_path: str) -> int:
        """Verilen dosya yolunun kardeş görsel listesindeki indeksini döndürür."""
        key = os.path.normcase(os.path.abspath(target_path))
        for idx, fp in enumerate(self._siblings):
            if os.path.normcase(os.path.abspath(fp)) == key:
                return idx
        return 0 if self._siblings else -1

    def _build_ui(self) -> None:
        """Üst araç çubuğu, merkez çizim tuvali ve alt teknik bilgi çubuğunu oluşturur."""
        build_image_viewer_toolbar(self)

        # Merkez tuval alanı
        self._canvas_wrap = ctk.CTkFrame(self, corner_radius=8)
        self._canvas_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))

        self._canvas = tk.Canvas(
            self._canvas_wrap,
            bg="#161922",
            highlightthickness=0,
            bd=0,
            cursor="arrow",
        )
        self._canvas.pack(fill="both", expand=True, padx=4, pady=4)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self._canvas.bind("<MouseWheel>", self._on_mouse_wheel)
        self._canvas.bind("<ButtonPress-1>", self._on_canvas_left_press)
        self._canvas.bind("<B1-Motion>", self._on_canvas_left_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_canvas_left_release)
        self._canvas.bind("<Button-3>", self._on_canvas_right_click)
        self._canvas.bind("<Double-1>", self._on_canvas_double_click)

        # Alt durum çubuğu
        self._statusbar = ctk.CTkFrame(self, corner_radius=8, height=30)
        self._statusbar.pack(fill="x", padx=10, pady=(0, 10))
        self._statusbar.pack_propagate(False)

        self._lbl_status_left = ctk.CTkLabel(
            self._statusbar, text="", font=ctk.CTkFont(size=11), anchor="w"
        )
        self._lbl_status_left.pack(side="left", padx=12, fill="x", expand=True)

        self._lbl_status_right = ctk.CTkLabel(
            self._statusbar, text="", font=ctk.CTkFont(size=11, weight="bold"), anchor="e"
        )
        self._lbl_status_right.pack(side="right", padx=12)

    def _bind_shortcuts(self) -> None:
        """Görsel İnceleyici klavye kısayollarını bağlar."""
        self.bind("<Escape>", self._handle_escape_key)
        self.bind("<s>", lambda _e: self.toggle_region_select_mode())
        self.bind("<S>", lambda _e: self.toggle_region_select_mode())
        self.bind("<Left>", lambda _e: self.step_image(-1))
        self.bind("<Right>", lambda _e: self.step_image(1))
        self.bind("<Prior>", lambda _e: self.step_page(-1))
        self.bind("<Next>", lambda _e: self.step_page(1))
        self.bind("<plus>", lambda _e: self.zoom_in())
        self.bind("<equal>", lambda _e: self.zoom_in())
        self.bind("<minus>", lambda _e: self.zoom_out())
        self.bind("<Key-0>", lambda _e: self.fit_to_window())
        self.bind("<Key-1>", lambda _e: self.actual_size())
        self.bind("<f>", lambda _e: self.fit_to_window())
        self.bind("<F>", lambda _e: self.fit_to_window())
        self.bind("<r>", lambda _e: self.rotate_by(90))
        self.bind("<R>", lambda _e: self.rotate_by(-90))
        self.bind("<h>", lambda _e: self.toggle_flip_horizontal())
        self.bind("<H>", lambda _e: self.toggle_flip_horizontal())
        self.bind("<v>", lambda _e: self.toggle_flip_vertical())
        self.bind("<V>", lambda _e: self.toggle_flip_vertical())

    def _stop_animation(self) -> None:
        """Aktif GIF/WebP kare animasyon zamanlayıcısını güvenli biçimde durdurur."""
        if self._anim_after_id is not None:
            try:
                self.after_cancel(self._anim_after_id)
            except (tk.TclError, RuntimeError):
                pass
            self._anim_after_id = None

    def load_image(self, file_path: str) -> bool:
        """Belirtilen yerel görüntü dosyasını yükler, animasyon karelerini çözer ve tuvale çizer."""
        self._stop_animation()
        self.clear_region_selection(update_status=False)
        self.file_path = os.path.abspath(file_path)
        self._sibling_idx = self._find_sibling_index(self.file_path)
        self._anim_frames.clear()
        self._anim_durations.clear()
        self._anim_idx = 0
        self._page_count = 1
        self._page_idx = 0
        self._rotation_deg = 0
        self._flip_h = False
        self._flip_v = False
        self._fit_mode = True
        self._load_error = ""
        self._base_pil = None
        self._transformed_pil = None
        self._orig_size = (0, 0)
        self._image_format = ""
        self._image_mode = ""

        try:
            self._file_size = os.path.getsize(self.file_path) if os.path.isfile(self.file_path) else 0
        except OSError:
            self._file_size = 0

        self.title(f"Görsel İnceleyici — {os.path.basename(self.file_path)}")
        self._update_nav_controls()

        try:
            with Image.open(self.file_path) as img:
                self._image_format = str(img.format or os.path.splitext(self.file_path)[1].lstrip(".").upper())
                self._image_mode = str(img.mode or "")
                fmt_upper = self._image_format.upper()
                n_frames = int(getattr(img, "n_frames", 1) or 1)
                is_mp_doc = fmt_upper in _MULTIPAGE_DOC_FORMATS and n_frames > 1
                is_anim = fmt_upper in _ANIMATED_FORMATS and bool(getattr(img, "is_animated", False)) and n_frames > 1
                if is_mp_doc:
                    self._page_count = n_frames
                    self._page_idx = 0
                    img.seek(0)
                    transposed = ImageOps.exif_transpose(img.copy())
                    self._orig_size = transposed.size
                    self._image_mode = str(transposed.mode or self._image_mode)
                    if transposed.mode not in ("RGB", "RGBA", "L", "1"):
                        transposed = transposed.convert("RGBA")
                    self._base_pil = transposed
                elif is_anim:
                    limit = min(n_frames, 120)
                    for i in range(limit):
                        img.seek(i)
                        frame = img.convert("RGBA").copy()
                        dur = int(img.info.get("duration", 100) or 100)
                        self._anim_frames.append(frame)
                        self._anim_durations.append(max(20, dur))
                    self._base_pil = self._anim_frames[0]
                    self._orig_size = self._base_pil.size
                else:
                    transposed = ImageOps.exif_transpose(img)
                    self._orig_size = transposed.size
                    self._image_mode = str(transposed.mode or self._image_mode)
                    if transposed.mode not in ("RGB", "RGBA", "L", "1"):
                        transposed = transposed.convert("RGBA")
                    self._base_pil = transposed.copy()
        except Exception as exc:
            self._load_error = str(exc) or "Desteklenmeyen veya bozuk görüntü dosyası."
            self._update_page_controls()
            self._render_error_canvas()
            self._update_status_bar()
            return False

        self._update_page_controls()
        self._rebuild_transformed_image()
        self._render_canvas()
        if self._anim_frames:
            self._schedule_next_anim_frame()
        return True

    def _load_multipage_frame(self, page_idx: int) -> bool:
        """Çok sayfalı TIFF belgesinin belirtilen sayfasını sabit görüntü olarak yükler."""
        if self._page_count <= 1:
            return False
        idx = max(0, min(self._page_count - 1, int(page_idx)))
        try:
            with Image.open(self.file_path) as img:
                img.seek(idx)
                transposed = ImageOps.exif_transpose(img.copy())
                self._orig_size = transposed.size
                self._image_mode = str(transposed.mode or self._image_mode)
                if transposed.mode not in ("RGB", "RGBA", "L", "1"):
                    transposed = transposed.convert("RGBA")
                self._base_pil = transposed
        except Exception as exc:
            self._load_error = str(exc) or "Sayfa yüklenemedi."
            self._render_error_canvas()
            self._update_status_bar()
            return False
        self._page_idx = idx
        self._load_error = ""
        self.clear_region_selection(update_status=False)
        self._update_page_controls()
        self._rebuild_transformed_image()
        self._render_canvas()
        return True

    def _update_page_controls(self) -> None:
        """Çok sayfalı TIFF gezinme şeridini görünür kılar/gizler ve sayaç ile düğmeleri günceller."""
        total = int(getattr(self, "_page_count", 1) or 1)
        idx = max(0, min(max(0, total - 1), int(getattr(self, "_page_idx", 0) or 0)))
        bar = getattr(self, "_page_bar", None)
        if bar is None:
            return
        try:
            if total > 1:
                if not bar.winfo_manager():
                    bar.pack(fill="x", padx=10, pady=(0, 6), before=self._canvas_wrap)
                self._lbl_page_counter.configure(text=f"Sayfa {idx + 1} / {total}")
                self._btn_page_prev.configure(state="normal" if idx > 0 else "disabled")
                self._btn_page_next.configure(state="normal" if idx < total - 1 else "disabled")
            else:
                if bar.winfo_manager():
                    bar.pack_forget()
        except tk.TclError:
            pass

    def _schedule_next_anim_frame(self) -> None:
        """Animasyonlu GIF/WebP için sonraki karenin gösterimini zamanlar."""
        if self._destroyed or len(self._anim_frames) <= 1:
            return
        delay = self._anim_durations[self._anim_idx] if self._anim_idx < len(self._anim_durations) else 100
        self._anim_after_id = safe_after(self, delay, self._advance_anim_frame)

    def _advance_anim_frame(self) -> None:
        """Animasyon karesini bir adım ilerletip tuvali günceller."""
        self._anim_after_id = None
        if self._destroyed or len(self._anim_frames) <= 1:
            return
        self._anim_idx = (self._anim_idx + 1) % len(self._anim_frames)
        self._base_pil = self._anim_frames[self._anim_idx]
        self._rebuild_transformed_image()
        self._render_canvas(update_status=False)
        self._schedule_next_anim_frame()

    def _apply_transforms_to_pil(self, img: Image.Image) -> Image.Image:
        """Aktif döndürme ve aynalama dönüşümlerini orijinal görseli bozmadan kopyaya uygular."""
        out = img
        rot = self._rotation_deg % 360
        if rot:
            out = out.rotate(-rot, expand=True)
        if self._flip_h:
            out = ImageOps.mirror(out)
        if self._flip_v:
            out = ImageOps.flip(out)
        return out

    def _rebuild_transformed_image(self) -> None:
        """Güncel temel görselden dönüşüm uygulanmış kopyayı hazırlar."""
        if self._base_pil is None:
            self._transformed_pil = None
            return
        self._transformed_pil = self._apply_transforms_to_pil(self._base_pil)

    def _compute_fit_zoom(self, img_w: int, img_h: int) -> float:
        """Görseli mevcut tuval boyutlarına sığdıracak yakınlaştırma oranını hesaplar."""
        try:
            cw = max(100, int(self._canvas.winfo_width() or 0))
            ch = max(100, int(self._canvas.winfo_height() or 0))
        except tk.TclError:
            cw, ch = 960, 600
        avail_w = max(40, cw - 20)
        avail_h = max(40, ch - 20)
        scale = min(avail_w / max(1, img_w), avail_h / max(1, img_h))
        return max(0.10, min(8.00, min(1.0, scale)))

    def _render_error_canvas(self) -> None:
        """Yüklenemeyen veya desteklenmeyen dosya için tuval ortasında açıklayıcı mesaj gösterir."""
        try:
            self._canvas.delete("all")
            self._canvas_img_id = None
            self._photo_ref = None
            self._img_canvas_bbox = None
            self._img_draw_size = (0, 0)
            cw = max(320, int(self._canvas.winfo_width() or 800))
            ch = max(200, int(self._canvas.winfo_height() or 500))
            msg = (
                "Bu görüntü dosyası yerleşik olarak açılamadı.\n\n"
                f"{self._load_error}\n\n"
                "Üst çubuktaki 'Varsayılan' düğmesi ile Windows uygulamasında açabilirsiniz."
            )
            self._canvas.create_text(
                cw // 2, ch // 2, text=msg, fill="#cbd5e1",
                font=("Segoe UI", 12), justify="center", width=max(260, cw - 80),
            )
        except tk.TclError:
            pass

    def _render_canvas(self, update_status: bool = True) -> None:
        """Dönüştürülmüş ve ölçeklenmiş görseli tuval merkezine çizer."""
        if self._destroyed or self._transformed_pil is None:
            return
        img_w, img_h = self._transformed_pil.size
        if self._fit_mode:
            self._zoom = self._compute_fit_zoom(img_w, img_h)

        draw_w = max(1, int(round(img_w * self._zoom)))
        draw_h = max(1, int(round(img_h * self._zoom)))
        if draw_w == img_w and draw_h == img_h:
            resized = self._transformed_pil
        else:
            resized = self._transformed_pil.resize((draw_w, draw_h), _RESAMPLE_LANCZOS)

        try:
            cw = max(100, int(self._canvas.winfo_width() or 960))
            ch = max(100, int(self._canvas.winfo_height() or 600))
            self._photo_ref = ImageTk.PhotoImage(resized, master=self._canvas)
            self._canvas.delete("all")
            cx = max(cw // 2, draw_w // 2)
            cy = max(ch // 2, draw_h // 2)
            self._canvas_img_id = self._canvas.create_image(cx, cy, image=self._photo_ref, anchor="center")
            img_left = cx - (draw_w / 2.0)
            img_top = cy - (draw_h / 2.0)
            self._img_canvas_bbox = (img_left, img_top, img_left + draw_w, img_top + draw_h)
            self._img_draw_size = (draw_w, draw_h)
            sr_w = max(cw, draw_w)
            sr_h = max(ch, draw_h)
            self._canvas.configure(scrollregion=(0, 0, sr_w, sr_h))
            self._update_canvas_cursor()
            if self._sel_img_rect is not None:
                self._draw_selection_overlay()
        except tk.TclError:
            pass

        if update_status:
            self._update_status_bar()

    def _update_nav_controls(self) -> None:
        """Önceki/Sonraki düğme durumlarını ve sayaç etiketini günceller."""
        total = len(self._siblings)
        idx = self._sibling_idx if total > 0 else -1
        try:
            self._lbl_counter.configure(text=f"{idx + 1} / {total}" if total > 0 else "0 / 0")
            state = "normal" if total > 1 else "disabled"
            self._btn_prev.configure(state=state)
            self._btn_next.configure(state=state)
        except tk.TclError:
            pass

    def _update_status_bar(self) -> None:
        """Alt durum çubuğundaki teknik görsel bilgilerini ve yakınlaştırma yüzdesini yeniler."""
        name = os.path.basename(self.file_path)
        if self._load_error:
            left_txt = f"{name} • Açılamadı"
            right_txt = "Hata"
            zoom_lbl = "—"
        else:
            ow, oh = self._orig_size
            mp = (ow * oh) / 1_000_000.0
            parts = [name, f"{ow} × {oh} px ({mp:.1f} MP)"]
            fmt_mode = " • ".join(p for p in (self._image_format, self._image_mode) if p)
            if fmt_mode:
                parts.append(fmt_mode)
            if self._file_size > 0:
                parts.append(format_file_size(self._file_size))
            if self._page_count > 1:
                parts.append(f"Sayfa {self._page_idx + 1} / {self._page_count}")
            if self._anim_frames:
                parts.append(f"Animasyon ({len(self._anim_frames)} kare)")
            if self._sel_img_rect is not None:
                rw = self._sel_img_rect[2] - self._sel_img_rect[0]
                rh = self._sel_img_rect[3] - self._sel_img_rect[1]
                parts.append(f"✂️ Seçili: {rw}×{rh} px")
            elif self._region_select_mode:
                parts.append("✂️ Bölge Seçim Modu")
            left_txt = "  •  ".join(parts)

            pct = int(round(self._zoom * 100))
            zoom_lbl = f"%{pct}"
            tx_parts = []
            if self._rotation_deg % 360:
                tx_parts.append(f"{self._rotation_deg % 360}°")
            if self._flip_h:
                tx_parts.append("Yatay Ayna")
            if self._flip_v:
                tx_parts.append("Dikey Ayna")
            mode_txt = f"%{pct} (Sığdır)" if self._fit_mode else f"%{pct}"
            right_txt = f"{mode_txt}  •  {', '.join(tx_parts)}" if tx_parts else mode_txt

        try:
            self._lbl_status_left.configure(text=left_txt)
            self._lbl_status_right.configure(text=right_txt)
            self._lbl_zoom.configure(text=zoom_lbl)
        except tk.TclError:
            pass

    def apply_theme(self, theme_key: Optional[str] = None) -> None:
        """Aktif uygulama temasını Görsel İnceleyici araç çubuğu ve durum çubuğuna uygular."""
        theme = get_theme(theme_key)
        bg = theme["bg_primary"]
        surface = theme["bg_surface"]
        text_main = theme["text_primary"]
        text_muted = theme["text_muted"]
        muted_btn = theme["btn_muted"]
        muted_hover = theme["btn_muted_hover"]
        canvas_bg = "#161922" if theme.get("appearance_mode") != "light" else "#e2e8f0"
        try:
            self.configure(fg_color=bg)
            self._canvas_wrap.configure(fg_color=surface)
            self._canvas.configure(bg=canvas_bg)
            self._statusbar.configure(fg_color=surface)
            self._lbl_status_left.configure(text_color=text_muted)
            self._lbl_status_right.configure(text_color=text_main)
        except tk.TclError:
            pass
        apply_image_viewer_toolbar_theme(self, theme)

    def _cleanup_and_destroy(self) -> None:
        """Zamanlayıcıları ve görsel bellek referanslarını temizleyip pencereyi kapatır."""
        if self._destroyed:
            return
        self._destroyed = True
        self._stop_animation()
        self._debouncer.cancel_all()
        self._cleanup_region_resources()
        self._anim_frames.clear()
        self._anim_durations.clear()
        self._base_pil = None
        self._transformed_pil = None
        self._photo_ref = None
        try:
            self.destroy()
        except tk.TclError:
            pass
