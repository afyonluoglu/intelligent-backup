"""PDF okuyucu (PdfViewerDialog) için sol panel Notlar/Yer İmleri (Ctrl+B, F2) ve Ekler/Medya sekmeleri Mixin'i."""

import json
import os
import tkinter as tk
from tkinter import Menu, filedialog, ttk
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_pdf_assets import (
    PdfAnnotationInfo,
    PdfEmbeddedFileInfo,
    PdfImageAsset,
    extract_all_pdf_images_to_dir,
    extract_pdf_embedded_file_to_path,
    get_pdf_annotations,
    list_pdf_embedded_files,
    list_pdf_embedded_images,
)
from ib_core.ib_safety_utils import get_session_preview_dir, safe_open_file
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.viewers.ib_docx_media_mixin import (
    copy_image_bytes_to_clipboard,
    save_image_bytes_to_path,
)
from ib_ui.viewers.ib_udf_media_mixin import UdfLightboxDialog

PDF_BOOKMARKS_SETTING_KEY = "pdf_bookmarks_json"
_MAX_BOOKMARK_FILES = 100


class PdfSidebarTabsMixin:
    """PdfViewerDialog için Yer İmleri & Notlar sekmesi ile Ekler & Görseller sekmesi işlevleri."""

    def _init_pdf_sidebar_tabs_state(self) -> None:
        """Yer imi, açıklama, gömülü dosya, görsel ve Lightbox durum alanlarını başlatır."""
        self._bookmarks: List[Dict[str, Any]] = []
        self._bookmark_nav_idx = -1
        self._pdf_annotations: List[PdfAnnotationInfo] = []
        self._pdf_embedded_files: List[PdfEmbeddedFileInfo] = []
        self._pdf_images: List[PdfImageAsset] = []
        self._lightbox_wins: List[Any] = []
        self.load_pdf_bookmarks()

    def _bind_bookmark_shortcuts(self) -> None:
        """Ctrl+B (yer imi ekle/kaldır), F2 (sonraki) ve Shift+F2 (önceki) kısayollarını ShortcutGuard ile bağlar."""
        mgr = self._get_menu_manager()
        mgr.bind_guarded(self, ("<Control-b>", "<Control-B>"), "pdf.go.bookmark_toggle", lambda _e: (self.toggle_bookmark_current_page(), "break")[1])
        mgr.bind_guarded(self, "<F2>", "pdf.go.bookmark_next", lambda _e: (self.jump_next_bookmark(), "break")[1])
        mgr.bind_guarded(self, "<Shift-F2>", "pdf.go.bookmark_prev", lambda _e: (self.jump_prev_bookmark(), "break")[1])

    def _pdf_bookmark_path_key(self) -> str:
        """Yer imi ayarları için aktif PDF dosya yolundan normalize edilmiş anahtar üretir."""
        raw = str(getattr(self, "file_path", "") or "").strip()
        return os.path.normcase(os.path.normpath(raw)) if raw else ""

    def load_pdf_bookmarks(self) -> List[Dict[str, Any]]:
        """Veritabanından bu PDF dosyasına ait kalıcı yer imlerini yükler."""
        self._bookmarks = []
        db = getattr(self, "db", None)
        path_key = self._pdf_bookmark_path_key()
        if db is None or not path_key:
            return self._bookmarks
        try:
            raw = db.get_setting(PDF_BOOKMARKS_SETTING_KEY, "{}")
            data = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            items = data.get(path_key, []) if isinstance(data, dict) else []
            if isinstance(items, list):
                self._bookmarks = sorted(
                    [
                        {"page": max(0, int(x.get("page", 0))), "label": str(x.get("label") or "")}
                        for x in items
                        if isinstance(x, dict)
                    ],
                    key=lambda item: item["page"],
                )
        except Exception:
            self._bookmarks = []
        return self._bookmarks

    def save_pdf_bookmarks(self) -> None:
        """Bu PDF dosyasının yer imlerini veritabanına kalıcı olarak kaydeder."""
        db = getattr(self, "db", None)
        path_key = self._pdf_bookmark_path_key()
        if db is None or not path_key:
            return
        try:
            raw = db.get_setting(PDF_BOOKMARKS_SETTING_KEY, "{}")
            data = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            if not isinstance(data, dict):
                data = {}
            data[path_key] = list(self._bookmarks)
            while len(data) > _MAX_BOOKMARK_FILES:
                oldest = next(iter(data.keys()))
                data.pop(oldest, None)
            db.set_setting(PDF_BOOKMARKS_SETTING_KEY, json.dumps(data, ensure_ascii=False))
        except Exception:
            pass

    def toggle_bookmark_current_page(self, label: Optional[str] = None) -> bool:
        """Aktif sayfaya yer imi ekler veya zaten varsa kaldırır."""
        if self._page_count <= 0:
            return False
        cur = int(self._current_page)
        existing = next((i for i, b in enumerate(self._bookmarks) if b["page"] == cur), None)
        if existing is not None:
            self._bookmarks.pop(existing)
            self.save_pdf_bookmarks()
            self._populate_bookmarks_tree()
            self.status_lbl.configure(text=f"Yer imi kaldırıldı: Sayfa {cur + 1}.")
            return False
        bm_label = str(label or f"Sayfa {cur + 1}").strip()
        self._bookmarks.append({"page": cur, "label": bm_label})
        self._bookmarks.sort(key=lambda item: item["page"])
        self.save_pdf_bookmarks()
        self._populate_bookmarks_tree()
        self.status_lbl.configure(text=f"Yer imi eklendi: Sayfa {cur + 1} (F2/Shift+F2 ile gez).")
        return True

    def remove_selected_bookmark(self) -> bool:
        """Yer İmleri listesinden seçili öğeyi siler."""
        tree = getattr(self, "bookmark_tree", None)
        if tree is None:
            return False
        sel = tree.selection()
        if not sel:
            return False
        iid = str(sel[0])
        if not iid.startswith("bm_"):
            return False
        try:
            idx = int(iid[3:])
        except ValueError:
            return False
        if not (0 <= idx < len(self._bookmarks)):
            return False
        removed = self._bookmarks.pop(idx)
        self.save_pdf_bookmarks()
        self._populate_bookmarks_tree()
        self.status_lbl.configure(text=f"Yer imi silindi: Sayfa {removed['page'] + 1}.")
        return True

    def jump_next_bookmark(self) -> bool:
        """Bir sonraki yer imine döngüsel olarak atlar (F2)."""
        if not self._bookmarks:
            self.status_lbl.configure(text="Kayıtlı yer imi yok (Ctrl+B ile ekleyin).")
            return False
        self._bookmark_nav_idx = (self._bookmark_nav_idx + 1) % len(self._bookmarks)
        bm = self._bookmarks[self._bookmark_nav_idx]
        if hasattr(self, "_push_nav_history"):
            self._push_nav_history()
        self.go_to_page(bm["page"] + 1)
        return True

    def jump_prev_bookmark(self) -> bool:
        """Bir önceki yer imine döngüsel olarak atlar (Shift+F2)."""
        if not self._bookmarks:
            self.status_lbl.configure(text="Kayıtlı yer imi yok (Ctrl+B ile ekleyin).")
            return False
        self._bookmark_nav_idx = (self._bookmark_nav_idx - 1) % len(self._bookmarks)
        bm = self._bookmarks[self._bookmark_nav_idx]
        if hasattr(self, "_push_nav_history"):
            self._push_nav_history()
        self.go_to_page(bm["page"] + 1)
        return True

    def _build_notes_tab(self, parent) -> None:
        """Yer İmleri ve PDF Açıklamaları/Yorumları sekmesini oluşturur."""
        bm_hdr = tk.Frame(parent, bg="#1c212b")
        bm_hdr.pack(fill="x", padx=2, pady=(2, 2))
        tk.Label(bm_hdr, text="Yer İmleri (Ctrl+B)", bg="#1c212b", fg="#93c5fd", font=("Segoe UI", 9, "bold")).pack(
            side="left"
        )
        ctk.CTkButton(bm_hdr, text="Sil", width=34, height=22, fg_color="#37474f", command=self.remove_selected_bookmark).pack(
            side="right", padx=(2, 0)
        )
        ctk.CTkButton(bm_hdr, text="▼", width=26, height=22, fg_color="#37474f", command=self.jump_next_bookmark).pack(
            side="right", padx=1
        )
        ctk.CTkButton(bm_hdr, text="▲", width=26, height=22, fg_color="#37474f", command=self.jump_prev_bookmark).pack(
            side="right", padx=1
        )
        ctk.CTkButton(
            bm_hdr, text="+", width=26, height=22, fg_color="#1f538d", command=self.toggle_bookmark_current_page
        ).pack(side="right", padx=1)

        style = ttk.Style()
        style.configure(
            "PdfNotes.Treeview",
            font=("Segoe UI", 9),
            rowheight=22,
            background="#151921",
            fieldbackground="#151921",
            foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfNotes.Treeview.Heading", font=("Segoe UI", 9, "bold"))

        bm_wrap = tk.Frame(parent, bg="#151921", height=150)
        bm_wrap.pack(fill="x", padx=2, pady=(0, 6))
        bm_wrap.pack_propagate(False)
        bm_sy = ttk.Scrollbar(bm_wrap, orient="vertical")
        bm_sy.pack(side="right", fill="y")
        self.bookmark_tree = ttk.Treeview(
            bm_wrap,
            columns=("page", "label"),
            show="headings",
            style="PdfNotes.Treeview",
            selectmode="browse",
            yscrollcommand=bm_sy.set,
        )
        self.bookmark_tree.heading("page", text="Sayfa")
        self.bookmark_tree.heading("label", text="Etiket")
        self.bookmark_tree.column("page", width=52, stretch=False, anchor="center")
        self.bookmark_tree.column("label", width=160, stretch=True, anchor="w")
        self.bookmark_tree.pack(side="left", fill="both", expand=True)
        bm_sy.config(command=self.bookmark_tree.yview)
        self.bookmark_tree.bind("<<TreeviewSelect>>", self._on_bookmark_selected)

        tk.Label(
            parent,
            text="PDF Açıklamaları ve Yorumlar",
            bg="#1c212b",
            fg="#93c5fd",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill="x", padx=2, pady=(4, 2))

        an_wrap = tk.Frame(parent, bg="#151921")
        an_wrap.pack(fill="both", expand=True, padx=2, pady=(0, 2))
        an_sy = ttk.Scrollbar(an_wrap, orient="vertical")
        an_sy.pack(side="right", fill="y")
        self.annot_tree = ttk.Treeview(
            an_wrap,
            columns=("page", "type", "info"),
            show="headings",
            style="PdfNotes.Treeview",
            selectmode="browse",
            yscrollcommand=an_sy.set,
        )
        self.annot_tree.heading("page", text="S.")
        self.annot_tree.heading("type", text="Tür")
        self.annot_tree.heading("info", text="Yazar / İçerik")
        self.annot_tree.column("page", width=34, stretch=False, anchor="center")
        self.annot_tree.column("type", width=62, stretch=False, anchor="w")
        self.annot_tree.column("info", width=140, stretch=True, anchor="w")
        self.annot_tree.pack(side="left", fill="both", expand=True)
        an_sy.config(command=self.annot_tree.yview)
        self.annot_tree.bind("<<TreeviewSelect>>", self._on_annot_selected)

    def _refresh_notes_tab(self) -> None:
        """Yer imleri ve PDF açıklamaları listelerini yeniden yükler."""
        self.load_pdf_bookmarks()
        self._populate_bookmarks_tree()
        self._pdf_annotations = get_pdf_annotations(self._engine) if self._engine is not None else []
        tree = getattr(self, "annot_tree", None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        for idx, ann in enumerate(self._pdf_annotations):
            parts = []
            if ann.author:
                parts.append(ann.author)
            if ann.modified:
                parts.append(ann.modified)
            prefix = " • ".join(parts)
            summary = f"{prefix}: {ann.content}" if (prefix and ann.content) else (ann.content or prefix or ann.annot_type)
            tree.insert("", "end", iid=f"an_{idx}", values=(str(ann.page_index + 1), ann.annot_type, summary))

    def _populate_bookmarks_tree(self) -> None:
        """Bellekteki yer imi listesini Yer İmleri Treeview bileşenine yeniden yükler."""
        tree = getattr(self, "bookmark_tree", None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        for idx, bm in enumerate(self._bookmarks):
            tree.insert("", "end", iid=f"bm_{idx}", values=(str(bm["page"] + 1), bm["label"]))

    def _on_bookmark_selected(self, _event=None) -> None:
        """Seçilen yer iminin sayfasına geçmiş kaydederek atlar."""
        sel = self.bookmark_tree.selection()
        if not sel:
            return
        iid = str(sel[0])
        if not iid.startswith("bm_"):
            return
        try:
            idx = int(iid[3:])
        except ValueError:
            return
        if 0 <= idx < len(self._bookmarks):
            self._bookmark_nav_idx = idx
            if hasattr(self, "_push_nav_history"):
                self._push_nav_history()
            self.go_to_page(self._bookmarks[idx]["page"] + 1)

    def _on_annot_selected(self, _event=None) -> None:
        """Seçilen PDF açıklamasının sayfasına ve dikey konumuna geçmiş kaydederek gider."""
        sel = self.annot_tree.selection()
        if not sel:
            return
        iid = str(sel[0])
        if not iid.startswith("an_"):
            return
        try:
            idx = int(iid[3:])
        except ValueError:
            return
        if 0 <= idx < len(self._pdf_annotations):
            ann = self._pdf_annotations[idx]
            if hasattr(self, "_push_nav_history"):
                self._push_nav_history()
            if hasattr(self, "_scroll_canvas_to_page_y"):
                self._scroll_canvas_to_page_y(ann.page_index, ann.rect_pt[1])
            else:
                self.go_to_page(ann.page_index + 1)

    def _build_assets_tab(self, parent) -> None:
        """Gömülü ek dosyalar (EmbeddedFiles) ve belge içi görseller (Lightbox) sekmesini oluşturur."""
        ef_hdr = tk.Frame(parent, bg="#1c212b")
        ef_hdr.pack(fill="x", padx=2, pady=(2, 2))
        tk.Label(ef_hdr, text="Gömülü Dosyalar", bg="#1c212b", fg="#93c5fd", font=("Segoe UI", 9, "bold")).pack(
            side="left"
        )
        ctk.CTkButton(ef_hdr, text="Aç", width=36, height=22, fg_color="#37474f", command=self.open_selected_embedded_file).pack(
            side="right", padx=(2, 0)
        )
        ctk.CTkButton(
            ef_hdr, text="Kaydet", width=54, height=22, fg_color="#1f538d", command=self.save_selected_embedded_file
        ).pack(side="right", padx=1)

        ef_wrap = tk.Frame(parent, bg="#151921", height=130)
        ef_wrap.pack(fill="x", padx=2, pady=(0, 6))
        ef_wrap.pack_propagate(False)
        ef_sy = ttk.Scrollbar(ef_wrap, orient="vertical")
        ef_sy.pack(side="right", fill="y")
        self.embfile_tree = ttk.Treeview(
            ef_wrap,
            columns=("name", "size"),
            show="headings",
            style="PdfNotes.Treeview",
            selectmode="browse",
            yscrollcommand=ef_sy.set,
        )
        self.embfile_tree.heading("name", text="Dosya Adı")
        self.embfile_tree.heading("size", text="Boyut")
        self.embfile_tree.column("name", width=165, stretch=True, anchor="w")
        self.embfile_tree.column("size", width=65, stretch=False, anchor="e")
        self.embfile_tree.pack(side="left", fill="both", expand=True)
        ef_sy.config(command=self.embfile_tree.yview)
        self.embfile_tree.bind("<Double-1>", lambda _e: self.save_selected_embedded_file())

        im_hdr = tk.Frame(parent, bg="#1c212b")
        im_hdr.pack(fill="x", padx=2, pady=(4, 2))
        tk.Label(im_hdr, text="Belge Görselleri", bg="#1c212b", fg="#93c5fd", font=("Segoe UI", 9, "bold")).pack(
            side="left"
        )
        ctk.CTkButton(
            im_hdr, text="Tümünü Çıkar", width=84, height=22, fg_color="#37474f", command=self.extract_all_images_dialog
        ).pack(side="right", padx=(2, 0))
        ctk.CTkButton(im_hdr, text="Büyüt", width=46, height=22, fg_color="#1f538d", command=self.open_image_lightbox).pack(
            side="right", padx=1
        )

        im_wrap = tk.Frame(parent, bg="#151921")
        im_wrap.pack(fill="both", expand=True, padx=2, pady=(0, 2))
        im_sy = ttk.Scrollbar(im_wrap, orient="vertical")
        im_sy.pack(side="right", fill="y")
        self.pdf_images_tree = ttk.Treeview(
            im_wrap,
            columns=("id", "page", "dims", "size"),
            show="headings",
            style="PdfNotes.Treeview",
            selectmode="browse",
            yscrollcommand=im_sy.set,
        )
        self.pdf_images_tree.heading("id", text="Ad")
        self.pdf_images_tree.heading("page", text="S.")
        self.pdf_images_tree.heading("dims", text="Boyut")
        self.pdf_images_tree.heading("size", text="KB")
        self.pdf_images_tree.column("id", width=62, stretch=True, anchor="w")
        self.pdf_images_tree.column("page", width=32, stretch=False, anchor="center")
        self.pdf_images_tree.column("dims", width=72, stretch=False, anchor="center")
        self.pdf_images_tree.column("size", width=56, stretch=False, anchor="e")
        self.pdf_images_tree.pack(side="left", fill="both", expand=True)
        im_sy.config(command=self.pdf_images_tree.yview)
        self.pdf_images_tree.bind("<Double-1>", lambda _e: self.open_image_lightbox())
        self.pdf_images_tree.bind("<Button-3>", self._show_image_asset_context_menu)

    def _refresh_assets_tab(self) -> None:
        """Gömülü dosyaları ve belge görsellerini PDF motorundan okuyup listeleri doldurur."""
        self._pdf_embedded_files = list_pdf_embedded_files(self._engine) if self._engine is not None else []
        ef_tree = getattr(self, "embfile_tree", None)
        if ef_tree is not None:
            for iid in ef_tree.get_children():
                ef_tree.delete(iid)
            for idx, ef in enumerate(self._pdf_embedded_files):
                ef_tree.insert("", "end", iid=f"ef_{idx}", values=(ef.filename, MTPService.format_file_size(ef.size_bytes)))

        self._pdf_images = list_pdf_embedded_images(self._engine) if self._engine is not None else []
        im_tree = getattr(self, "pdf_images_tree", None)
        if im_tree is not None:
            for iid in im_tree.get_children():
                im_tree.delete(iid)
            for idx, asset in enumerate(self._pdf_images):
                dims = f"{asset.width}×{asset.height}"
                im_tree.insert(
                    "",
                    "end",
                    iid=f"im_{idx}",
                    values=(f"{asset.image_id}{asset.mime_ext}", str(asset.page_index + 1), dims, MTPService.format_file_size(asset.size_bytes)),
                )

    def _selected_embfile(self) -> Optional[PdfEmbeddedFileInfo]:
        """Gömülü dosyalar ağacında seçili olan PdfEmbeddedFileInfo kaydını döndürür."""
        tree = getattr(self, "embfile_tree", None)
        if tree is None:
            return None
        sel = tree.selection()
        if not sel:
            return None
        iid = str(sel[0])
        if not iid.startswith("ef_"):
            return None
        try:
            idx = int(iid[3:])
        except ValueError:
            return None
        return self._pdf_embedded_files[idx] if 0 <= idx < len(self._pdf_embedded_files) else None

    def save_selected_embedded_file(self, dest_path: Optional[str] = None) -> bool:
        """Seçili gömülü ek dosyayı hedef konuma kaydeder."""
        ef = self._selected_embfile()
        if ef is None or self._engine is None:
            return False
        target = dest_path
        if not target:
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Gömülü Ek Dosyayı Kaydet",
                initialfile=ef.filename,
                filetypes=[("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = extract_pdf_embedded_file_to_path(self._engine, ef.name, target)
        self.status_lbl.configure(
            text=f"💾 Ek kaydedildi: {os.path.basename(target)}" if ok else "⚠️ Ek dosya kaydedilemedi."
        )
        return ok

    def open_selected_embedded_file(self) -> bool:
        """Seçili gömülü ek dosyayı geçici önizleme klasörüne çıkarıp sistem uygulamasıyla açar."""
        ef = self._selected_embfile()
        if ef is None or self._engine is None:
            return False
        safe_name = os.path.basename(ef.filename or ef.name) or "ek_dosya"
        out_path = os.path.join(get_session_preview_dir(), safe_name)
        if not extract_pdf_embedded_file_to_path(self._engine, ef.name, out_path):
            self.status_lbl.configure(text="⚠️ Ek dosya açılamadı.")
            return False
        safe_open_file(out_path, parent=self)
        return True

    def _selected_image_asset(self, image_idx: Optional[int] = None) -> Optional[PdfImageAsset]:
        """Verilen indeksteki veya ağaçta seçili olan gömülü görsel varlığını döndürür."""
        if image_idx is not None:
            return self._pdf_images[image_idx] if 0 <= image_idx < len(self._pdf_images) else None
        tree = getattr(self, "pdf_images_tree", None)
        if tree is None:
            return None
        sel = tree.selection()
        if not sel:
            return self._pdf_images[0] if self._pdf_images else None
        iid = str(sel[0])
        if not iid.startswith("im_"):
            return None
        try:
            idx = int(iid[3:])
        except ValueError:
            return None
        return self._pdf_images[idx] if 0 <= idx < len(self._pdf_images) else None

    def open_image_lightbox(self, image_idx: Optional[int] = None):
        """Seçili belge görselini yakınlaştırma/döndürme destekli Lightbox penceresinde açar."""
        asset = self._selected_image_asset(image_idx)
        if asset is None:
            return None
        win = UdfLightboxDialog(self, asset)
        self._lightbox_wins.append(win)

        def _on_lightbox_destroy(event=None, target=win) -> None:
            if event is not None and event.widget is not target:
                return
            try:
                target._photo_ref = None
            except Exception:
                pass
            if target in self._lightbox_wins:
                self._lightbox_wins.remove(target)

        try:
            win.bind("<Destroy>", _on_lightbox_destroy, add="+")
        except tk.TclError:
            pass
        return win

    def extract_all_images_dialog(self, dest_dir: Optional[str] = None) -> int:
        """PDF belgesindeki tüm gömülü görselleri seçilen klasöre topluca çıkarır."""
        if self._engine is None:
            return 0
        target_dir = dest_dir or filedialog.askdirectory(parent=self, title="Görsellerin Çıkarılacağı Klasörü Seçin")
        if not target_dir:
            return 0
        count, _paths = extract_all_pdf_images_to_dir(self._engine, target_dir)
        self.status_lbl.configure(text=f"🖼️ {count} görsel çıkarıldı: {os.path.basename(target_dir)}")
        return count

    def _show_image_asset_context_menu(self, event) -> None:
        """Belge görselleri listesi için sağ tık menüsünü MenuBuilder ile açar."""
        asset = self._selected_image_asset()
        if asset is None:
            return
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_viewers import register_pdf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_pdf_viewer_catalog(mgr.catalog)
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self,
            "pdf_viewer",
            "asset_ctx",
            event,
            ctx=MenuContext(extra={"asset": asset}),
            theme_dict=get_theme(),
        )

    def _save_single_asset_dialog(self, asset: PdfImageAsset) -> bool:
        """Tek bir gömülü görseli dosya kaydetme penceresiyle diske kaydeder."""
        target = filedialog.asksaveasfilename(
            parent=self,
            title="Görseli Kaydet",
            initialfile=f"{asset.image_id}{asset.mime_ext}",
            defaultextension=asset.mime_ext,
            filetypes=[("Görsel", "*.png;*.jpg;*.jpeg;*.bmp;*.webp"), ("Tüm Dosyalar", "*.*")],
        )
        if not target:
            return False
        ok = save_image_bytes_to_path(asset.data_bytes, target)
        self.status_lbl.configure(text=f"💾 Görsel kaydedildi." if ok else "⚠️ Görsel kaydedilemedi.")
        return ok
