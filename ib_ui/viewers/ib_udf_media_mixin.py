"""UDF (.udf) okuyucu için gömülü görsel Lightbox, CF_DIB kopyalama, Görseller sekmesi ve toplu çıkarma Mixin'i."""

import io
import os
import tkinter as tk
from tkinter import Menu, filedialog, messagebox, ttk
from typing import List, Tuple

import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_udf_parser import UdfDocument, UdfImage
from ib_ui.viewers.ib_docx_media_mixin import (
    copy_image_bytes_to_clipboard,
    save_image_bytes_to_path,
)
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


def extract_all_udf_images_to_dir(doc: UdfDocument, dest_dir: str) -> Tuple[int, List[str]]:
    """UDF belgesindeki tüm gömülü Base64 görsellerini çakışmasız dosya adlarıyla hedef klasöre çıkarır."""
    images = list(getattr(doc, "images", ()) or ())
    if not images or not dest_dir:
        return 0, []
    os.makedirs(dest_dir, exist_ok=True)
    saved_paths: List[str] = []
    for idx, uimg in enumerate(images, start=1):
        ext = uimg.mime_ext if str(uimg.mime_ext or "").startswith(".") else ".png"
        out_path = os.path.join(dest_dir, f"udf_gorsel_{idx:02d}{ext}")
        if save_image_bytes_to_path(uimg.data_bytes, out_path):
            saved_paths.append(out_path)
    return len(saved_paths), saved_paths


class UdfLightboxDialog(ctk.CTkToplevel):
    """UDF gömülü görselini yakınlaştırma, döndürme, CF_DIB kopyalama ve kaydetme destekli büyütme penceresi."""

    def __init__(self, parent, uimg: UdfImage):
        """Görsel Lightbox penceresini verilen UdfImage ile başlatır."""
        super().__init__(parent)
        self.uimg = uimg
        self._zoom = 1.0
        self._angle = 0
        self._photo_ref = None
        self._pil_src = None
        try:
            with Image.open(io.BytesIO(uimg.data_bytes)) as im:
                self._pil_src = ImageOps.exif_transpose(im).copy()
        except Exception:
            self._pil_src = None

        self.title(f"Görsel Önizleme — {uimg.image_id}{uimg.mime_ext}")
        self.geometry("760x600+220+90")
        self.minsize(480, 380)
        self.transient(parent)
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])
        self._build_ui()
        self._render_image()
        focus_child_dialog(self)

    def _build_ui(self) -> None:
        """Araç çubuğu, kaydırılabilir görsel tuvali ve alt bilgi şeridini oluşturur."""
        bar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
        bar.pack(fill="x", padx=10, pady=(10, 6))

        ctk.CTkButton(bar, text="🔍-", width=42, height=28, fg_color="#37474f", command=self.zoom_out).pack(
            side="left", padx=(8, 3), pady=6
        )
        self.zoom_lbl = ctk.CTkLabel(bar, text="%100", width=48, font=ctk.CTkFont(size=11))
        self.zoom_lbl.pack(side="left", padx=2)
        ctk.CTkButton(bar, text="🔍+", width=42, height=28, fg_color="#37474f", command=self.zoom_in).pack(
            side="left", padx=3, pady=6
        )
        ctk.CTkButton(bar, text="%100", width=48, height=28, fg_color="#37474f", command=self.reset_zoom).pack(
            side="left", padx=3, pady=6
        )
        ctk.CTkButton(bar, text="⟳ 90°", width=56, height=28, fg_color="#37474f", command=self.rotate_90).pack(
            side="left", padx=(8, 4), pady=6
        )

        ctk.CTkButton(
            bar, text="Kapat (ESC)", width=96, height=28, fg_color="#37474f", command=self.destroy
        ).pack(side="right", padx=(4, 8), pady=6)
        ctk.CTkButton(
            bar, text="💾 Kaydet...", width=92, height=28, fg_color="#1f538d", command=self.save_image
        ).pack(side="right", padx=3, pady=6)
        ctk.CTkButton(
            bar, text="📋 Panoya Kopyala", width=130, height=28, fg_color="#2d3748", command=self.copy_to_clipboard
        ).pack(side="right", padx=3, pady=6)

        wrap = tk.Frame(self, bg="#111827")
        wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        sy = ttk.Scrollbar(wrap, orient="vertical")
        sx = ttk.Scrollbar(wrap, orient="horizontal")
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(
            wrap, bg="#111827", highlightthickness=0, yscrollcommand=sy.set, xscrollcommand=sx.set
        )
        self.canvas.pack(fill="both", expand=True)
        sy.config(command=self.canvas.yview)
        sx.config(command=self.canvas.xview)

        self.info_lbl = ctk.CTkLabel(
            self, text="", font=ctk.CTkFont(size=11), text_color="#94a3b8", anchor="w"
        )
        self.info_lbl.pack(fill="x", padx=14, pady=(0, 8))

    def _render_image(self) -> None:
        """Aktif yakınlaştırma ve döndürme değerleriyle görseli canvas üzerinde çizer."""
        self.canvas.delete("all")
        if self._pil_src is None:
            self.info_lbl.configure(text="Görsel açılamadı.")
            return
        work = self._pil_src.rotate(-self._angle, expand=True) if self._angle else self._pil_src
        w, h = work.size
        nw = max(1, int(round(w * self._zoom)))
        nh = max(1, int(round(h * self._zoom)))
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
        disp = work.resize((nw, nh), resample) if (nw, nh) != (w, h) else work
        self._photo_ref = ImageTk.PhotoImage(disp, master=self.canvas)
        self.canvas.create_image(12, 12, anchor="nw", image=self._photo_ref)
        self.canvas.configure(scrollregion=(0, 0, nw + 24, nh + 24))
        self.zoom_lbl.configure(text=f"%{int(round(self._zoom * 100))}")
        self.info_lbl.configure(
            text=f"{self.uimg.image_id}{self.uimg.mime_ext}  •  {w}×{h} px  •  "
            f"{MTPService.format_file_size(self.uimg.size_bytes)}  •  Açı: {self._angle}°"
        )

    def zoom_in(self) -> None:
        """Görseli %25 yakınlaştırır."""
        self._zoom = min(4.0, round(self._zoom + 0.25, 2))
        self._render_image()

    def zoom_out(self) -> None:
        """Görseli %25 uzaklaştırır."""
        self._zoom = max(0.25, round(self._zoom - 0.25, 2))
        self._render_image()

    def reset_zoom(self) -> None:
        """Yakınlaştırmayı %100'e sıfırlar."""
        self._zoom = 1.0
        self._render_image()

    def rotate_90(self) -> None:
        """Görseli saat yönünde 90° döndürür."""
        self._angle = (self._angle + 90) % 360
        self._render_image()

    def copy_to_clipboard(self) -> bool:
        """Görseli CF_DIB biçiminde Windows panosuna kopyalar."""
        ok = copy_image_bytes_to_clipboard(self.uimg.data_bytes)
        self.info_lbl.configure(
            text="📋 Görsel panoya kopyalandı (CF_DIB)." if ok else "⚠️ Görsel panoya kopyalanamadı."
        )
        return ok

    def save_image(self, dest_path: str = None) -> str:
        """Görseli kullanıcının seçtiği dosya konumuna kaydeder."""
        chosen = dest_path or filedialog.asksaveasfilename(
            parent=self,
            title="Görseli Farklı Kaydet",
            defaultextension=self.uimg.mime_ext,
            initialfile=f"udf_{self.uimg.image_id}{self.uimg.mime_ext}",
            filetypes=[("Görsel", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen:
            return ""
        ok = save_image_bytes_to_path(self.uimg.data_bytes, chosen)
        if ok:
            self.info_lbl.configure(text=f"💾 Kaydedildi: {os.path.basename(chosen)}")
            return chosen
        self.info_lbl.configure(text="⚠️ Görsel kaydedilemedi.")
        return ""


class UdfMediaMixin:
    """UdfViewerDialog için sol panel Görseller sekmesi, Lightbox, CF_DIB kopyalama ve toplu çıkarma sağlar."""

    def _init_udf_media_state(self) -> None:
        """Görsel çizim referansları, mark sözlüğü ve Lightbox pencere takibini başlatır."""
        self._photo_refs = []
        self._image_marks = {}
        self._media_id_map = {}
        self._sidebar_active_tab = "toc"
        self._lightbox_wins = []
        self._toc_wrap = None
        self._media_wrap = None
        self.media_tree = None
        self._tab_toc_btn = None
        self._tab_media_btn = None
        self._sidebar_tab_bar = None
        self._sidebar_tabs = {}

    def _build_sidebar_tabs(self, toc_frame, toc_wrap) -> None:
        """Sol panelin üstüne 'Bölümler | Görseller' sekme çubuğunu ve Görseller listesini oluşturur."""
        self._toc_wrap = toc_wrap
        tab_bar = ctk.CTkFrame(toc_frame, fg_color="transparent")
        tab_bar.pack(fill="x", padx=8, pady=(8, 4), before=toc_wrap)
        self._sidebar_tab_bar = tab_bar
        tab_bar.grid_columnconfigure((0, 1, 2), weight=1, uniform="udf_tabs")

        self._tab_toc_btn = ctk.CTkButton(
            tab_bar, text="Bölümler", width=10, height=26, fg_color="#1f538d", hover_color="#2a67ad",
            font=ctk.CTkFont(size=10, weight="bold"), command=lambda: self._switch_sidebar_tab("toc"),
        )
        self._tab_toc_btn.grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self._tab_media_btn = ctk.CTkButton(
            tab_bar, text="Görseller (0)", width=10, height=26, fg_color="#2d3748", hover_color="#4a5568",
            font=ctk.CTkFont(size=10), command=lambda: self._switch_sidebar_tab("media"),
        )
        self._tab_media_btn.grid(row=0, column=1, sticky="ew", padx=(2, 2))

        self._media_wrap = tk.Frame(toc_frame, bg="#161b22")
        m_scroll = ttk.Scrollbar(self._media_wrap)
        m_scroll.pack(side="right", fill="y")
        self.media_tree = ttk.Treeview(
            self._media_wrap, show="tree", style="UdfToc.Treeview", yscrollcommand=m_scroll.set, selectmode="browse"
        )
        self.media_tree.pack(fill="both", expand=True)
        m_scroll.config(command=self.media_tree.yview)
        self.media_tree.bind("<<TreeviewSelect>>", self._on_media_tree_select)
        self.media_tree.bind("<Double-1>", self._on_media_tree_dblclick)
        self.media_tree.bind("<Button-3>", self._on_media_tree_rclick)

        ctk.CTkButton(
            self._media_wrap, text="📤 Tüm Görselleri Çıkar...", height=26,
            fg_color="#1f538d", hover_color="#14375e", font=ctk.CTkFont(size=11),
            command=self.extract_all_embedded_images,
        ).pack(fill="x", padx=4, pady=(6, 4))

        self._sidebar_tabs = {
            "toc": (self._tab_toc_btn, toc_wrap),
            "media": (self._tab_media_btn, self._media_wrap),
        }

    def register_sidebar_tab(self, tab_key: str, btn, wrap) -> None:
        """Sol panel sekme çubuğuna yeni bir sekme düğmesi ve içerik çerçevesi kaydeder."""
        if not hasattr(self, "_sidebar_tabs") or self._sidebar_tabs is None:
            self._sidebar_tabs = {}
        self._sidebar_tabs[tab_key] = (btn, wrap)

    def _switch_sidebar_tab(self, tab_key: str) -> None:
        """Sol panelde kayıtlı sekmeler ('toc', 'media', 'legal' vb.) arasında geçiş yapar."""
        tabs = getattr(self, "_sidebar_tabs", None) or {}
        if tab_key not in tabs:
            tab_key = "toc" if "toc" in tabs else (next(iter(tabs), tab_key))
        self._sidebar_active_tab = tab_key
        has_props = getattr(self, "props_frame", None) is not None and self.props_frame.winfo_manager() == "pack"
        for key, (btn, wrap) in tabs.items():
            if key == tab_key:
                if wrap is not None:
                    if has_props:
                        wrap.pack(fill="both", expand=True, padx=8, pady=(0, 6), before=self.props_frame)
                    else:
                        wrap.pack(fill="both", expand=True, padx=8, pady=(0, 6))
                if btn is not None:
                    btn.configure(fg_color="#1f538d")
            else:
                if wrap is not None:
                    wrap.pack_forget()
                if btn is not None:
                    btn.configure(fg_color="#2d3748")

    def _populate_media_sidebar(self, doc: UdfDocument) -> None:
        """Sol paneldeki Görseller listesini ve sekme sayacını günceller."""
        images = list(getattr(doc, "images", ()) or ())
        if self._tab_media_btn is not None:
            self._tab_media_btn.configure(text=f"Görseller ({len(images)})")
        if self.media_tree is None:
            return
        self._media_id_map.clear()
        for iid in self.media_tree.get_children(""):
            self.media_tree.delete(iid)
        if not images:
            self.media_tree.insert("", "end", text="Gömülü görsel yok")
            return
        for idx, uimg in enumerate(images, start=1):
            sz_txt = MTPService.format_file_size(uimg.size_bytes)
            iid = f"med_{idx}"
            self.media_tree.insert("", "end", iid=iid, text=f"🖼️ Görsel {idx}{uimg.mime_ext} ({sz_txt})")
            self._media_id_map[iid] = uimg

    def _on_media_tree_select(self, _event=None) -> None:
        """Görseller sekmesinde seçilen öğenin belge içindeki konumuna kaydırır."""
        sel = self.media_tree.selection()
        if not sel:
            return
        uimg = self._media_id_map.get(sel[0])
        if uimg is not None:
            mark = self._image_marks.get(uimg.image_id)
            if mark:
                try:
                    self.doc_text.see(mark)
                except tk.TclError:
                    pass

    def _on_media_tree_dblclick(self, _event=None) -> None:
        """Görseller sekmesinde çift tıklanan öğeyi Lightbox penceresinde açar."""
        sel = self.media_tree.selection()
        if sel and sel[0] in self._media_id_map:
            self.open_image_lightbox(self._media_id_map[sel[0]])

    def _on_media_tree_rclick(self, event) -> None:
        """Görseller sekmesinde sağ tıklanan öğe için bağlam menüsünü açar."""
        row = self.media_tree.identify_row(event.y)
        if row and row in self._media_id_map:
            self.media_tree.selection_set(row)
            self._show_image_context_menu(event, self._media_id_map[row])

    def open_image_lightbox(self, uimg: UdfImage) -> UdfLightboxDialog:
        """Verilen UdfImage için büyütme/döndürme Lightbox penceresi açar."""
        win = UdfLightboxDialog(self, uimg)
        self._lightbox_wins.append(win)
        return win

    def _show_image_context_menu(self, event, uimg: UdfImage) -> None:
        """Satır içi veya kenar çubuğundaki görsel için MenuBuilder sağ tık menüsünü açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_viewers import register_udf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_udf_viewer_catalog(mgr.catalog)
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self,
            "udf_viewer",
            "media_ctx",
            event,
            ctx=MenuContext(extra={"uimg": uimg}),
            theme_dict=get_theme(),
        )

    def _save_single_image(self, uimg: UdfImage) -> None:
        """Tek bir gömülü görseli dosya seçme penceresiyle kaydeder."""
        dest = filedialog.asksaveasfilename(
            parent=self, title="Görseli Farklı Kaydet", defaultextension=uimg.mime_ext,
            initialfile=f"udf_{uimg.image_id}{uimg.mime_ext}",
            filetypes=[("Görsel", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"), ("Tüm Dosyalar", "*.*")],
        )
        if dest and save_image_bytes_to_path(uimg.data_bytes, dest):
            self.status_lbl.configure(text=f"💾 Görsel kaydedildi: {os.path.basename(dest)}")

    def extract_all_embedded_images(self, dest_dir: str = None) -> int:
        """Belgedeki tüm gömülü görselleri kullanıcının seçtiği klasöre çıkarır."""
        if not getattr(self._doc, "images", None):
            messagebox.showinfo("Görsel Yok", "Bu UDF belgesinde gömülü görsel bulunmuyor.", parent=self)
            return 0
        chosen = dest_dir or filedialog.askdirectory(parent=self, title="Görsellerin Çıkarılacağı Klasörü Seçin")
        if not chosen:
            return 0
        count, _paths = extract_all_udf_images_to_dir(self._doc, chosen)
        self.status_lbl.configure(text=f"📤 {count} görsel klasöre çıkarıldı.")
        return count

    def _destroy_media_windows(self) -> None:
        """Açık Lightbox pencerelerini güvenli biçimde kapatır."""
        for win in list(getattr(self, "_lightbox_wins", ())):
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass
        self._lightbox_wins.clear()
