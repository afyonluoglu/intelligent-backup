from __future__ import annotations

import io
import os
import time
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any, List, Optional, Tuple
import zipfile
from PIL import Image, ImageOps, ImageTk

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_mtp_service import MTPService

try:
    from ib_ui.explorer.ib_window_utils import WidgetTooltip
except Exception:
    WidgetTooltip = None


def pil_image_to_cf_dib_bytes(pil_img: Image.Image) -> bytes:
    """PIL Image nesnesini Windows CF_DIB pano biçimi için BMP dosya başlığı atılmış bayt dizisine çevirir."""
    work = pil_img
    if work.mode in ("RGBA", "LA") or (work.mode == "P" and "transparency" in work.info):
        rgba = work.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        work = bg
    elif work.mode != "RGB":
        work = work.convert("RGB")
    buf = io.BytesIO()
    work.save(buf, format="BMP")
    bmp_bytes = buf.getvalue()
    return bmp_bytes[14:] if len(bmp_bytes) > 14 else bmp_bytes


def copy_image_bytes_to_clipboard(raw_bytes: bytes) -> bool:
    """Ham görsel baytlarını CF_DIB (Windows uyumlu bitmap) biçiminde sistem panosuna kopyalar."""
    if not raw_bytes:
        return False
    try:
        import win32clipboard
    except ImportError:
        return False
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im = ImageOps.exif_transpose(im)
            dib_bytes = pil_image_to_cf_dib_bytes(im)
    except Exception:
        return False
    if not dib_bytes:
        return False

    for attempt in range(3):
        opened = False
        try:
            win32clipboard.OpenClipboard()
            opened = True
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, dib_bytes)
            return True
        except Exception:
            if attempt < 2:
                time.sleep(0.05)
        finally:
            if opened:
                try:
                    win32clipboard.CloseClipboard()
                except Exception:
                    pass
    return False


def save_image_bytes_to_path(raw_bytes: bytes, dest_path: str) -> bool:
    """Görsel baytlarını hedef uzantıya uygun biçimde (gerektiğinde dönüştürerek) diske kaydeder."""
    if not raw_bytes or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    ext = os.path.splitext(dest_path)[1].lower().lstrip(".")
    ext_fmt_map = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "bmp": "BMP", "gif": "GIF", "webp": "WEBP"}
    target_fmt = ext_fmt_map.get(ext, "")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as im:
            src_fmt = str(im.format or "").upper()
            if not target_fmt or target_fmt == src_fmt:
                with open(dest_path, "wb") as fp:
                    fp.write(raw_bytes)
                return True
            out_im = ImageOps.exif_transpose(im)
            if target_fmt == "JPEG" and out_im.mode in ("RGBA", "LA", "P"):
                rgba = out_im.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[3])
                out_im = bg
            elif target_fmt == "BMP" and out_im.mode != "RGB":
                out_im = out_im.convert("RGB")
            out_im.save(dest_path, format=target_fmt)
            return True
    except Exception:
        return False


def extract_all_docx_media_to_dir(docx_path: str, dest_dir: str) -> Tuple[int, List[str]]:
    """Word (.docx) arşivindeki tüm word/media/* dosyalarını çakışmasız adlarla hedef klasöre çıkarır."""
    if not docx_path or not os.path.isfile(docx_path) or not dest_dir:
        return 0, []
    os.makedirs(dest_dir, exist_ok=True)
    saved_paths: List[str] = []
    used_names = set()
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            members = sorted(
                m for m in zf.namelist()
                if m.startswith("word/media/") and not m.endswith("/")
            )
            for member in members:
                base = os.path.basename(member).strip()
                if not base:
                    continue
                stem, ext = os.path.splitext(base)
                cand_name = base
                seq = 1
                out_path = os.path.join(dest_dir, cand_name)
                while cand_name.lower() in used_names or os.path.exists(out_path):
                    cand_name = f"{stem}_{seq}{ext}"
                    out_path = os.path.join(dest_dir, cand_name)
                    seq += 1
                used_names.add(cand_name.lower())
                raw = zf.read(member)
                with open(out_path, "wb") as fp:
                    fp.write(raw)
                saved_paths.append(out_path)
    except Exception:
        return len(saved_paths), saved_paths
    return len(saved_paths), saved_paths


class DocxImageLightbox(ctk.CTkToplevel):
    """Belge içi görseller için yakınlaştırma (%25-%400), 90° döndürme ve kaydet/kopyala penceresi."""

    MIN_ZOOM = 25
    MAX_ZOOM = 400
    ZOOM_STEP = 25

    def __init__(self, parent, filename: str, raw_bytes: bytes, owner_mixin=None, media_path: str = ""):
        """Lightbox inceleme penceresini görsel baytları ve yakınlaştırma/döndürme araç çubuğuyla açar."""
        super().__init__(parent)
        self._owner_mixin = owner_mixin
        self._filename = str(filename or "gorsel.png")
        self._media_path = str(media_path or "")
        self._raw_bytes = bytes(raw_bytes or b"")
        self._zoom_pct = 100
        self._rotation_deg = 0
        self._photo_ref: Optional[ImageTk.PhotoImage] = None
        self._base_img: Optional[Image.Image] = None
        self._orig_w = 0
        self._orig_h = 0
        self._orig_fmt = "IMG"
        self._size_bytes = len(self._raw_bytes)

        with Image.open(io.BytesIO(self._raw_bytes)) as im:
            self._orig_fmt = str(im.format or "IMG").upper()
            transposed = ImageOps.exif_transpose(im)
            self._base_img = transposed.copy()
            self._orig_w, self._orig_h = self._base_img.size

        self.title(f"🔍 {self._filename} — Görsel İnceleyici")
        self.geometry("920x680+180+80")
        self.minsize(640, 460)
        self.transient(parent)
        self.resizable(True, True)
        self._build_ui()
        self._bind_events()
        self._render_canvas_image()

    def _build_ui(self) -> None:
        """Üst kontrol çubuğunu, kaydırılabilir görsel tuvalini ve alt bilgi şeridini oluşturur."""
        top = ctk.CTkFrame(self, fg_color="#1d222b", corner_radius=8)
        top.pack(fill="x", padx=10, pady=(10, 6))

        ctk.CTkButton(top, text="🔍−", width=40, height=28, fg_color="#334155", command=self.zoom_out).pack(side="left", padx=(8, 3), pady=6)
        self._zoom_lbl = ctk.CTkLabel(top, text="%100", width=52, font=ctk.CTkFont(size=12, weight="bold"))
        self._zoom_lbl.pack(side="left", padx=2)
        ctk.CTkButton(top, text="🔍+", width=40, height=28, fg_color="#334155", command=self.zoom_in).pack(side="left", padx=(3, 4), pady=6)
        ctk.CTkButton(top, text="1:1", width=42, height=28, fg_color="#2d3748", command=self.reset_zoom).pack(side="left", padx=(0, 8), pady=6)

        ctk.CTkButton(top, text="↺ -90°", width=62, height=28, fg_color="#334155", command=self.rotate_ccw).pack(side="left", padx=3, pady=6)
        ctk.CTkButton(top, text="↻ +90°", width=62, height=28, fg_color="#334155", command=self.rotate_cw).pack(side="left", padx=(3, 8), pady=6)

        ctk.CTkButton(top, text="Kapat (Esc)", width=96, height=28, fg_color="#1f538d", command=self.destroy).pack(side="right", padx=(4, 8), pady=6)
        ctk.CTkButton(top, text="💾 Kaydet...", width=92, height=28, fg_color="#37474f", command=self._on_save_clicked).pack(side="right", padx=4, pady=6)
        ctk.CTkButton(top, text="📋 Kopyala", width=92, height=28, fg_color="#37474f", command=self._on_copy_clicked).pack(side="right", padx=4, pady=6)

        wrap = tk.Frame(self, bg="#11151c")
        wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        vbar = ttk.Scrollbar(wrap, orient="vertical")
        vbar.pack(side="right", fill="y")
        hbar = ttk.Scrollbar(wrap, orient="horizontal")
        hbar.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(wrap, bg="#11151c", highlightthickness=0, xscrollcommand=hbar.set, yscrollcommand=vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vbar.config(command=self.canvas.yview)
        hbar.config(command=self.canvas.xview)

        self._info_lbl = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=11), text_color="#cbd5e1", anchor="w")
        self._info_lbl.pack(fill="x", padx=12, pady=(0, 8))

    def _bind_events(self) -> None:
        """Klavye kısayolları ve fare sürükleme/yakınlaştırma olaylarını bağlar."""
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])
        self.bind("<plus>", lambda _e: self.zoom_in())
        self.bind("<equal>", lambda _e: self.zoom_in())
        self.bind("<KP_Add>", lambda _e: self.zoom_in())
        self.bind("<minus>", lambda _e: self.zoom_out())
        self.bind("<KP_Subtract>", lambda _e: self.zoom_out())
        self.bind("<Key-0>", lambda _e: self.reset_zoom())
        self.bind("<r>", lambda _e: self.rotate_cw())
        self.bind("<R>", lambda _e: self.rotate_cw())
        self.bind("<Control-c>", lambda _e: self._on_copy_clicked())
        self.bind("<Control-C>", lambda _e: self._on_copy_clicked())
        self.bind("<Control-s>", lambda _e: self._on_save_clicked())
        self.bind("<Control-S>", lambda _e: self._on_save_clicked())
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))

    def _on_mousewheel(self, event) -> str:
        """Fare tekerleği ile %25 adımlı yakınlaştırma veya uzaklaştırma uygular."""
        delta = getattr(event, "delta", 0)
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        return "break"

    def set_zoom(self, pct: int) -> None:
        """Yakınlaştırma yüzdesini %25-%400 sınırları içinde ayarlayıp görseli yeniler."""
        clamped = max(self.MIN_ZOOM, min(self.MAX_ZOOM, int(pct)))
        self._zoom_pct = clamped
        self._render_canvas_image()

    def zoom_in(self) -> str:
        """Görseli %25 yakınlaştırır."""
        self.set_zoom(self._zoom_pct + self.ZOOM_STEP)
        return "break"

    def zoom_out(self) -> str:
        """Görseli %25 uzaklaştırır."""
        self.set_zoom(self._zoom_pct - self.ZOOM_STEP)
        return "break"

    def reset_zoom(self) -> str:
        """Yakınlaştırmayı varsayılan %100 ölçeğine döndürür."""
        self.set_zoom(100)
        return "break"

    def set_rotation(self, deg: int) -> None:
        """Döndürme açısını 90 derece modunda ayarlar ve tuvali yeniler."""
        self._rotation_deg = int(deg) % 360
        self._render_canvas_image()

    def rotate_cw(self) -> str:
        """Görseli saat yönünde 90° döndürür."""
        self.set_rotation(self._rotation_deg + 90)
        return "break"

    def rotate_ccw(self) -> str:
        """Görseli saat yönünün tersine 90° döndürür."""
        self.set_rotation(self._rotation_deg - 90)
        return "break"

    def _render_canvas_image(self) -> None:
        """Mevcut yakınlaştırma ve döndürme değerleriyle görseli tuvalde çizer."""
        if self._base_img is None:
            return
        work = self._base_img
        if self._rotation_deg % 360 != 0:
            work = work.rotate(-self._rotation_deg, expand=True)
        rot_w, rot_h = work.size
        scale = self._zoom_pct / 100.0
        tgt_w = max(8, int(round(rot_w * scale)))
        tgt_h = max(8, int(round(rot_h * scale)))
        if (tgt_w, tgt_h) != work.size:
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
            work = work.resize((tgt_w, tgt_h), resample)
        if work.mode not in ("RGB", "RGBA", "L", "1"):
            work = work.convert("RGBA")
        self._photo_ref = ImageTk.PhotoImage(work, master=self.canvas)
        self.canvas.delete("all")
        self.canvas.create_image(max(20, tgt_w // 2 + 16), max(20, tgt_h // 2 + 16), image=self._photo_ref, anchor="center")
        self.canvas.configure(scrollregion=(0, 0, tgt_w + 32, tgt_h + 32))
        self._zoom_lbl.configure(text=f"%{self._zoom_pct}")
        sz_txt = MTPService.format_file_size(self._size_bytes)
        self._info_lbl.configure(
            text=f"🖼️ {self._filename}  •  {self._orig_w}×{self._orig_h} px  •  {self._orig_fmt}  •  {sz_txt}  •  Açı: {self._rotation_deg}°  •  Ölçek: %{self._zoom_pct}"
        )

    def _on_copy_clicked(self) -> str:
        """Görseli aktif döndürme haliyle panoya kopyalar ve bilgi etiketini günceller."""
        raw = self._raw_bytes
        if self._base_img is not None and self._rotation_deg % 360 != 0:
            buf = io.BytesIO()
            rotated = self._base_img.rotate(-self._rotation_deg, expand=True)
            rotated.save(buf, format="PNG")
            raw = buf.getvalue()
        ok = copy_image_bytes_to_clipboard(raw)
        if ok:
            self._info_lbl.configure(text=f"📋 Panoya kopyalandı: {self._filename}")
        else:
            self._info_lbl.configure(text="⚠️ Görsel panoya kopyalanamadı.")
        return "break"

    def _on_save_clicked(self) -> str:
        """Kullanıcıya kaydetme yolu sorup görseli diske kaydeder."""
        if self._owner_mixin is not None and self._media_path:
            self._owner_mixin.save_media_item_as(self._media_path)
            return "break"
        ext = os.path.splitext(self._filename)[1] or ".png"
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Görseli Farklı Kaydet",
            initialfile=self._filename,
            defaultextension=ext,
            filetypes=[("Görseller", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"), ("Tüm Dosyalar", "*.*")],
        )
        if dest:
            ok = save_image_bytes_to_path(self._raw_bytes, dest)
            self._info_lbl.configure(text=f"💾 Kaydedildi: {dest}" if ok else "⚠️ Görsel kaydedilemedi.")
        return "break"


class DocxMediaMixin:
    """DocxViewerDialog için çift tıkla görsel Lightbox, görsel sağ tık menüsü ve toplu medya dışa aktarma sağlar."""

    def _init_docx_media_state(self) -> None:
        """Görsel inceleme penceresi durumunu başlatır."""
        self._lightbox_win: Optional[DocxImageLightbox] = None

    def _build_ordered_media_paths(self) -> List[str]:
        """Belge içine yerleştirilmiş ve sondaki galeri görsellerinin çizim sırasındaki yol listesini döndürür."""
        doc = getattr(self, "_doc", None)
        if doc is None:
            return []
        ordered: List[str] = []
        for el in (getattr(doc, "elements", ()) or ()):
            for r in (getattr(el, "runs", ()) or ()):
                mp = getattr(r, "image_media_path", "")
                if mp:
                    ordered.append(mp)
            for row_cells in (getattr(el, "rows", ()) or ()):
                for cell in row_cells:
                    for cp in (getattr(cell, "paragraphs", ()) or ()):
                        for r in (getattr(cp, "runs", ()) or ()):
                            mp = getattr(r, "image_media_path", "")
                            if mp:
                                ordered.append(mp)
        inline_set = set(getattr(doc, "inline_media_paths", ()) or ())
        unplaced = [
            m for m in (getattr(doc, "media", ()) or ())
            if getattr(m, "is_previewable_image", False) and m.media_path not in inline_set
        ]
        for m_item in unplaced[:24]:
            ordered.append(m_item.media_path)
        return ordered

    def get_media_path_at_text_index(self, tk_index: str) -> str:
        """Verilen Tk metin konumunda veya aynı satırın bitişiğinde gömülü görsel varsa arşiv yolunu döndürür."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None or not tk_index:
            return ""
        ordered = self._build_ordered_media_paths()
        if not ordered:
            return ""
        try:
            target = str(doc_text.index(tk_index))
            t_ln, t_col = (int(x) for x in target.split("."))
            dumps = doc_text.dump("1.0", "end", image=True)
        except Exception:
            return ""
        for idx, (_kind, _name, pos) in enumerate(dumps):
            if idx >= len(ordered):
                break
            try:
                p_ln, p_col = (int(x) for x in str(pos).split("."))
            except ValueError:
                continue
            if p_ln == t_ln and abs(p_col - t_col) <= 1:
                return ordered[idx]
        return ""

    def _get_media_item_info(self, media_path: str) -> Tuple[str, Optional[bytes]]:
        """Belge içi görselin dosya adını ve ham baytlarını döndürür."""
        cleaned = str(media_path or "").strip()
        if not cleaned:
            return "", None
        fname = os.path.basename(cleaned)
        for m in (getattr(getattr(self, "_doc", None), "media", ()) or ()):
            if m.media_path == cleaned and getattr(m, "filename", ""):
                fname = m.filename
                break
        raw = None
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and hasattr(renderer, "_get_media_bytes"):
            raw = renderer._get_media_bytes(cleaned)
        if raw is None and getattr(self, "file_path", ""):
            raw = read_docx_media_bytes(self.file_path, cleaned)
        return fname, raw

    def open_image_lightbox(self, media_path: str) -> Optional[DocxImageLightbox]:
        """Seçilen gömülü görseli yakınlaştırma/döndürme destekli bağımsız Lightbox penceresinde açar."""
        fname, raw = self._get_media_item_info(media_path)
        if not raw:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="⚠️ Görsel içeriği okunamadı.")
            return None
        self._destroy_media_windows()
        if ctk is None:
            return None
        win = DocxImageLightbox(self, fname, raw, owner_mixin=self, media_path=media_path)
        self._lightbox_win = win
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"🔍 Görsel açıldı: {fname}")
        return win

    def save_media_item_as(self, media_path: str, dest_path: Optional[str] = None) -> bool:
        """Tekil gömülü görseli kullanıcının seçeceği konuma farklı kaydeder."""
        fname, raw = self._get_media_item_info(media_path)
        if not raw:
            return False
        target = dest_path
        if target is None:
            ext = os.path.splitext(fname)[1] or ".png"
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Görseli Farklı Kaydet",
                initialfile=fname,
                defaultextension=ext,
                filetypes=[("Görseller", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = save_image_bytes_to_path(raw, target)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"💾 Görsel kaydedildi: {os.path.basename(target)}" if ok else "⚠️ Görsel kaydedilemedi."
            )
        return ok

    def copy_media_item_to_clipboard(self, media_path: str) -> bool:
        """Gömülü görseli CF_DIB bitmap olarak sistem panosuna kopyalar."""
        fname, raw = self._get_media_item_info(media_path)
        if not raw:
            return False
        ok = copy_image_bytes_to_clipboard(raw)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"📋 Görsel panoya kopyalandı: {fname}" if ok else "⚠️ Görsel panoya kopyalanamadı."
            )
        return ok

    def extract_all_embedded_media(self, dest_dir: Optional[str] = None) -> int:
        """Belgedeki tüm gömülü medya dosyalarını seçilen klasöre topluca çıkarır."""
        target_dir = dest_dir
        if target_dir is None:
            target_dir = filedialog.askdirectory(parent=self, title="Tüm Gömülü Görsellerin Çıkarılacağı Klasör")
        if not target_dir:
            return 0
        count, _saved = extract_all_docx_media_to_dir(getattr(self, "file_path", ""), target_dir)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"📦 {count} gömülü medya dosyası klasöre çıkarıldı." if count > 0 else "⚠️ Çıkarılacak medya bulunamadı."
            )
        return count

    def _on_doc_double_click(self, event=None):
        """Belgede gömülü bir görsele çift tıklandığında Lightbox penceresini açar."""
        if event is None:
            return None
        try:
            idx = self.doc_text.index(f"@{event.x},{event.y}")
        except Exception:
            return None
        media_path = self.get_media_path_at_text_index(idx)
        if media_path:
            self.open_image_lightbox(media_path)
            return "break"
        return None

    def _show_media_context_menu(self, event, media_path: str) -> None:
        """Sol panel Görseller sekmesi için görsel odaklı sağ tık bağlam menüsünü açar."""
        menu = tk.Menu(self, 
            tearoff=0, 
            bg="#23272e",
            fg="#e0e0e0",
            activebackground="#1f538d",
            activeforeground="#ffffff",
            font=("Segoe UI", 12),
        
        )
        menu.add_command(label="Tam Boyutta Aç", command=lambda p=media_path: self.open_image_lightbox(p))
        menu.add_command(label="Görseli Farklı Kaydet...", command=lambda p=media_path: self.save_media_item_as(p))
        menu.add_command(label="Görseli Panoya Kopyala", command=lambda p=media_path: self.copy_media_item_to_clipboard(p))
        menu.add_separator()
        menu.add_command(label="Tüm Gömülü Görselleri Klasöre Çıkar...", command=self.extract_all_embedded_media)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _destroy_media_windows(self) -> None:
        """Açık Lightbox görsel inceleme penceresini güvenli biçimde kapatır."""
        win = getattr(self, "_lightbox_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass
            self._lightbox_win = None
