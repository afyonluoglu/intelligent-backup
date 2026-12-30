"""PDF okuyucu (PdfViewerDialog) için 4 sekmeli ikonsuz sol panel: Sayfalar (Thumbnails) ve İçindekiler (TOC) Mixin'i."""

import os
import tkinter as tk
from tkinter import Menu, filedialog, ttk
from typing import Dict, List, Optional, Tuple
import customtkinter as ctk
from PIL import ImageTk

from ib_core.ib_pdf_assets import (
    export_pdf_page_to_png,
    extract_pdf_page_to_file,
    render_pdf_thumbnail,
)
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_search_mixin import fold_turkish_text

PDF_SIDEBAR_WIDTH_KEY = "pdf_viewer_sidebar_width"
DEFAULT_PDF_SIDEBAR_WIDTH = 280
MIN_PDF_SIDEBAR_WIDTH = 210
MAX_PDF_SIDEBAR_WIDTH = 560

# Kullanıcı tercihi: sol panel sekme başlıkları ikonsuz ve sade
PDF_SIDEBAR_TABS = (
    ("pages", "Sayfalar"),
    ("toc", "İçindekiler"),
    ("notes", "Notlar"),
    ("assets", "Ekler"),
    ("legal", "Künye"),
)
_TAB_WEIGHTS = {"pages": 6, "toc": 8, "notes": 5, "assets": 4, "legal": 5}


class PdfSidebarMixin:
    """PdfViewerDialog için sürüklenebilir 4 sekmeli ikonsuz sol gezinme paneli (Sayfalar + TOC + Scroll-Spy)."""

    def _init_pdf_sidebar_state(self) -> None:
        """Sol panel görünürlük, genişlik, sekme ve küçük resim önbellek durumunu başlatır."""
        self._sidebar_visible = True
        self._sidebar_width = self._load_saved_sidebar_width()
        self._sidebar_active_tab = "pages"
        self._sidebar_tab_btns: Dict[str, ctk.CTkButton] = {}
        self._sidebar_tab_frames: Dict[str, tk.Frame] = {}
        self._thumb_photo_refs: Dict[int, ImageTk.PhotoImage] = {}
        self._thumb_card_frames: Dict[int, tk.Frame] = {}
        self._thumb_img_labels: Dict[int, tk.Label] = {}
        self._thumb_text_labels: Dict[int, tk.Label] = {}
        self._toc_entries: List[Tuple[int, str, int]] = []
        self._toc_iid_to_page: Dict[str, int] = {}
        self._toc_filter_var = ctk.StringVar()
        self._syncing_sidebar_sel = False

    def _load_saved_sidebar_width(self) -> int:
        """Veritabanından kayıtlı sol panel genişliğini güvenli aralıkta okur."""
        db = getattr(self, "db", None)
        if db is None:
            return DEFAULT_PDF_SIDEBAR_WIDTH
        try:
            raw = db.get_setting(PDF_SIDEBAR_WIDTH_KEY, str(DEFAULT_PDF_SIDEBAR_WIDTH))
            val = int(float(raw))
            return max(MIN_PDF_SIDEBAR_WIDTH, min(MAX_PDF_SIDEBAR_WIDTH, val))
        except Exception:
            return DEFAULT_PDF_SIDEBAR_WIDTH

    def _bind_sidebar_width_persistence(self) -> None:
        """PanedWindow ayırıcısı bırakıldığında genişliği kaydeder ve açılışta kayıtlı genişliği uygular."""
        paned = getattr(self, "paned", None)
        if paned is not None:
            paned.bind("<ButtonRelease-1>", self._on_sidebar_sash_released, add="+")
        safe_after(self, 40, self._apply_saved_sidebar_width)

    def _apply_saved_sidebar_width(self) -> None:
        """Kayıtlı sol panel genişliğini aktif PanedWindow ayırıcısına uygular."""
        if not getattr(self, "_sidebar_visible", True):
            return
        paned = getattr(self, "paned", None)
        if paned is None:
            return
        try:
            if paned.winfo_exists() and paned.winfo_ismapped():
                paned.sash_place(0, int(self._sidebar_width), 0)
        except tk.TclError:
            pass

    def _capture_and_save_sidebar_width(self) -> int:
        """Görünür sol panelin güncel genişliğini okuyup veritabanına kalıcı olarak kaydeder."""
        if not getattr(self, "_sidebar_visible", True):
            return int(getattr(self, "_sidebar_width", DEFAULT_PDF_SIDEBAR_WIDTH))
        paned = getattr(self, "paned", None)
        if paned is None:
            return int(getattr(self, "_sidebar_width", DEFAULT_PDF_SIDEBAR_WIDTH))
        try:
            if not paned.winfo_ismapped():
                return int(getattr(self, "_sidebar_width", DEFAULT_PDF_SIDEBAR_WIDTH))
            width = int(paned.sash_coord(0)[0])
        except (tk.TclError, IndexError, ValueError, TypeError):
            return int(getattr(self, "_sidebar_width", DEFAULT_PDF_SIDEBAR_WIDTH))
        if width < MIN_PDF_SIDEBAR_WIDTH:
            return int(getattr(self, "_sidebar_width", DEFAULT_PDF_SIDEBAR_WIDTH))
        clamped = max(MIN_PDF_SIDEBAR_WIDTH, min(MAX_PDF_SIDEBAR_WIDTH, width))
        self._sidebar_width = clamped
        self._save_setting(PDF_SIDEBAR_WIDTH_KEY, clamped)
        return clamped

    def _on_sidebar_sash_released(self, _event=None) -> None:
        """Ayırıcı çubuğu bırakıldığında sol panel genişliğini kaydeder."""
        self._capture_and_save_sidebar_width()

    def _build_pdf_sidebar(self, paned_parent) -> None:
        """4 ikonsuz sekmeli (Sayfalar, İçindekiler, Notlar, Ekler) sol gezinme panelini oluşturur."""
        self.sidebar_frame = tk.Frame(paned_parent, bg="#1c212b", width=self._sidebar_width)
        self.sidebar_frame.pack_propagate(False)

        tab_bar = ctk.CTkFrame(self.sidebar_frame, fg_color="#232730", corner_radius=6, height=32)
        tab_bar.pack(fill="x", padx=6, pady=(6, 4))
        tab_bar.pack_propagate(False)
        self._sidebar_tab_bar = tab_bar

        for col, (key, title) in enumerate(PDF_SIDEBAR_TABS):
            tab_bar.grid_columnconfigure(col, weight=_TAB_WEIGHTS.get(key, 5))
            btn = ctk.CTkButton(
                tab_bar,
                text=title,
                width=10,
                height=24,
                corner_radius=4,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color="#1f538d" if key == self._sidebar_active_tab else "transparent",
                hover_color="#334155",
                text_color="#f8fafc",
                command=lambda k=key: self.select_sidebar_tab(k),
            )
            btn.grid(row=0, column=col, sticky="ew", padx=1, pady=4)
            self._sidebar_tab_btns[key] = btn

        self._sidebar_body = tk.Frame(self.sidebar_frame, bg="#1c212b")
        self._sidebar_body.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        pages_f = tk.Frame(self._sidebar_body, bg="#1c212b")
        toc_f = tk.Frame(self._sidebar_body, bg="#1c212b")
        notes_f = tk.Frame(self._sidebar_body, bg="#1c212b")
        assets_f = tk.Frame(self._sidebar_body, bg="#1c212b")
        legal_f = tk.Frame(self._sidebar_body, bg="#1c212b")
        self._sidebar_tab_frames = {
            "pages": pages_f,
            "toc": toc_f,
            "notes": notes_f,
            "assets": assets_f,
            "legal": legal_f,
        }

        self._build_pages_tab(pages_f)
        self._build_toc_tab(toc_f)
        self._build_notes_tab(notes_f)
        self._build_assets_tab(assets_f)
        if hasattr(self, "_build_legal_tab"):
            self._build_legal_tab(legal_f)
        self.select_sidebar_tab(self._sidebar_active_tab)

        paned_parent.add(self.sidebar_frame, minsize=MIN_PDF_SIDEBAR_WIDTH, width=self._sidebar_width)

    def select_sidebar_tab(self, tab_key: str) -> None:
        """Aktif sol panel sekmesini ('pages', 'toc', 'notes', 'assets') değiştirir."""
        target = str(tab_key or "pages")
        if target not in self._sidebar_tab_frames:
            return
        self._sidebar_active_tab = target
        for key, frame in self._sidebar_tab_frames.items():
            if key == target:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for key, btn in self._sidebar_tab_btns.items():
            try:
                btn.configure(fg_color="#1f538d" if key == target else "transparent")
            except tk.TclError:
                pass
        if target == "pages":
            self._render_visible_thumbnails()

    def toggle_sidebar(self, show: Optional[bool] = None) -> None:
        """Sol gezinme panelini gösterir veya gizler."""
        paned = getattr(self, "paned", None)
        sf = getattr(self, "sidebar_frame", None)
        if paned is None or sf is None:
            return
        target = (not self._sidebar_visible) if show is None else bool(show)
        if target == self._sidebar_visible:
            return
        if not target:
            self._capture_and_save_sidebar_width()
            try:
                paned.forget(sf)
            except tk.TclError:
                pass
            self._sidebar_visible = False
        else:
            try:
                right_pane = getattr(self, "stage_frame", None)
                if right_pane is not None:
                    paned.add(sf, before=right_pane, minsize=MIN_PDF_SIDEBAR_WIDTH, width=self._sidebar_width)
                else:
                    paned.add(sf, minsize=MIN_PDF_SIDEBAR_WIDTH, width=self._sidebar_width)
            except tk.TclError:
                pass
            self._sidebar_visible = True
            safe_after(self, 30, self._apply_saved_sidebar_width)

    def _build_pages_tab(self, parent) -> None:
        """Kaydırılabilir küçük sayfa ön izlemeleri (Thumbnails) sekmesini oluşturur."""
        scroll_y = ttk.Scrollbar(parent, orient="vertical")
        scroll_y.pack(side="right", fill="y")
        self.thumb_canvas = tk.Canvas(
            parent,
            bg="#151921",
            highlightthickness=0,
            bd=0,
            yscrollcommand=scroll_y.set,
        )
        self.thumb_canvas.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self._on_thumb_scrollbar_y)
        self.thumb_inner = tk.Frame(self.thumb_canvas, bg="#151921")
        self._thumb_window_id = self.thumb_canvas.create_window((0, 0), window=self.thumb_inner, anchor="nw")
        self.thumb_inner.bind("<Configure>", self._on_thumb_inner_configure)
        self.thumb_canvas.bind("<Configure>", self._on_thumb_canvas_configure)
        self.thumb_canvas.bind("<MouseWheel>", self._on_thumb_mousewheel)

    def _on_thumb_scrollbar_y(self, *args) -> None:
        """Küçük resim kaydırma çubuğu hareketini tuvale iletir ve görünür kartları çizdirir."""
        self.thumb_canvas.yview(*args)
        self._debouncer.schedule("pdf_thumbs", 40, self._render_visible_thumbnails)

    def _on_thumb_inner_configure(self, _event=None) -> None:
        """İç küçük resim çerçevesi değiştiğinde tuval kaydırma bölgesini günceller."""
        try:
            self.thumb_canvas.configure(scrollregion=self.thumb_canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_thumb_canvas_configure(self, event) -> None:
        """Küçük resim tuvali yeniden boyutlandığında iç çerçeve genişliğini eşitler."""
        try:
            self.thumb_canvas.itemconfigure(self._thumb_window_id, width=max(120, int(event.width)))
        except tk.TclError:
            pass
        self._debouncer.schedule("pdf_thumbs", 40, self._render_visible_thumbnails)

    def _on_thumb_mousewheel(self, event) -> str:
        """Küçük resim panelinde fare tekerleğiyle kaydırma yapıp tembel çizimi tetikler."""
        delta = int(getattr(event, "delta", 0) or 0)
        if delta:
            step = -2 if delta > 0 else 2
            self.thumb_canvas.yview_scroll(step, "units")
            self._debouncer.schedule("pdf_thumbs", 40, self._render_visible_thumbnails)
        return "break"

    def _refresh_thumbnails_tab(self) -> None:
        """Tüm sayfalar için küçük resim kartlarını yeniden oluşturur ve görünür olanları çizer."""
        inner = getattr(self, "thumb_inner", None)
        if inner is None:
            return
        for child in inner.winfo_children():
            child.destroy()
        self._thumb_photo_refs.clear()
        self._thumb_card_frames.clear()
        self._thumb_img_labels.clear()
        self._thumb_text_labels.clear()

        for p_idx in range(self._page_count):
            card = tk.Frame(
                inner,
                bg="#151921",
                highlightbackground="#334155",
                highlightthickness=2,
                padx=4,
                pady=4,
                cursor="hand2",
            )
            card.pack(fill="x", padx=14, pady=6)
            img_lbl = tk.Label(card, bg="#232936", width=16, height=9, text="...", fg="#64748b", cursor="hand2")
            img_lbl.pack(anchor="center")
            txt_lbl = tk.Label(
                card,
                text=f"Sayfa {p_idx + 1}",
                bg="#151921",
                fg="#cbd5e1",
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            txt_lbl.pack(pady=(3, 0))
            for w in (card, img_lbl, txt_lbl):
                w.bind("<Button-1>", lambda _e, i=p_idx: self.go_to_page(i + 1))
                w.bind("<Button-3>", lambda e, i=p_idx: self._show_thumb_context_menu(i, e))
                w.bind("<MouseWheel>", self._on_thumb_mousewheel)
            self._thumb_card_frames[p_idx] = card
            self._thumb_img_labels[p_idx] = img_lbl
            self._thumb_text_labels[p_idx] = txt_lbl

        self._render_visible_thumbnails()
        self._highlight_active_thumbnail()

    def _render_visible_thumbnails(self) -> None:
        """Aktif ve yakın sayfa küçük resimlerini tembel (lazy) olarak çizer."""
        if self._engine is None or not self._thumb_img_labels:
            return
        center = max(0, min(max(0, self._page_count - 1), int(self._current_page)))
        start = max(0, center - 6)
        end = min(self._page_count, center + 7)
        for p_idx in range(start, end):
            if p_idx in self._thumb_photo_refs:
                continue
            self._render_single_thumbnail(p_idx)

    def _render_single_thumbnail(self, page_index: int) -> None:
        """Belirtilen sayfanın küçük ön izleme görselini günceller."""
        lbl = self._thumb_img_labels.get(page_index)
        if lbl is None or self._engine is None:
            return
        try:
            pil_img = render_pdf_thumbnail(
                self._engine,
                page_index,
                max_width=124,
                rotation=self._effective_rotation(page_index),
                theme_key=self._theme_key,
            )
            photo = ImageTk.PhotoImage(pil_img, master=self.thumb_canvas)
            self._thumb_photo_refs[page_index] = photo
            lbl.configure(image=photo, text="", width=pil_img.width, height=pil_img.height, bg="#0f172a")
        except Exception:
            pass

    def _highlight_active_thumbnail(self) -> None:
        """Aktif sayfanın küçük resim kartını mavi kenarlıkla vurgular."""
        for p_idx, card in self._thumb_card_frames.items():
            is_active = p_idx == self._current_page
            try:
                card.configure(highlightbackground="#3b82f6" if is_active else "#334155")
                txt_lbl = self._thumb_text_labels.get(p_idx)
                if txt_lbl is not None:
                    txt_lbl.configure(fg="#93c5fd" if is_active else "#cbd5e1")
            except tk.TclError:
                continue

    def _show_thumb_context_menu(self, page_index: int, event) -> None:
        """Küçük resim sağ tık menüsünü (döndür, PNG kaydet, ayrı PDF çıkar) MenuBuilder ile açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_viewers import register_pdf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_pdf_viewer_catalog(mgr.catalog)
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self,
            "pdf_viewer",
            "thumb_ctx",
            event,
            ctx=MenuContext(extra={"page_index": page_index}),
            theme_dict=get_theme(),
        )

    def rotate_specific_page(self, page_index: int, delta_deg: int = 90) -> None:
        """Belirtilen tek sayfayı salt-okunur döndürür ve küçük resmini yeniler."""
        idx = int(page_index)
        cur = self._page_rotations.get(idx, 0)
        self._page_rotations[idx] = (cur + int(delta_deg)) % 360
        self._thumb_photo_refs.pop(idx, None)
        self._rebuild_page_layout(preserve_page=self._current_page)
        self._render_single_thumbnail(idx)

    def export_page_as_png_dialog(self, page_index: int, dest_path: Optional[str] = None) -> bool:
        """Belirtilen sayfayı yüksek DPI PNG dosyası olarak kaydeder."""
        if self._engine is None:
            return False
        target = dest_path
        if not target:
            base = os.path.splitext(os.path.basename(self.file_path or "belge"))[0]
            target = filedialog.asksaveasfilename(
                parent=self,
                title=f"Sayfa {page_index + 1} — PNG Kaydet",
                initialfile=f"{base}_sayfa_{page_index + 1}.png",
                defaultextension=".png",
                filetypes=[("PNG Görseli", "*.png"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = export_pdf_page_to_png(
            self._engine,
            page_index,
            target,
            dpi=200.0,
            rotation=self._effective_rotation(page_index),
            theme_key=self._theme_key,
        )
        self.status_lbl.configure(
            text=f"💾 Sayfa {page_index + 1} PNG olarak kaydedildi." if ok else "⚠️ Sayfa PNG olarak kaydedilemedi."
        )
        return ok

    def extract_page_as_pdf_dialog(self, page_index: int, dest_path: Optional[str] = None) -> bool:
        """Belirtilen sayfayı orijinal dosyaya dokunmadan ayrı bir PDF dosyası olarak çıkarır."""
        if self._engine is None:
            return False
        target = dest_path
        if not target:
            base = os.path.splitext(os.path.basename(self.file_path or "belge"))[0]
            target = filedialog.asksaveasfilename(
                parent=self,
                title=f"Sayfa {page_index + 1} — Ayrı PDF Çıkar",
                initialfile=f"{base}_sayfa_{page_index + 1}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = extract_pdf_page_to_file(self._engine, page_index, target)
        self.status_lbl.configure(
            text=f"📄 Sayfa {page_index + 1} ayrı PDF olarak çıkarıldı." if ok else "⚠️ Sayfa çıkarılamadı."
        )
        return ok

    def _build_toc_tab(self, parent) -> None:
        """Türkçe duyarsız filtre kutulu hiyerarşik İçindekiler (TOC) sekmesini oluşturur."""
        self.toc_filter_entry = ctk.CTkEntry(
            parent,
            textvariable=self._toc_filter_var,
            placeholder_text="Başlıklarda filtrele...",
            height=28,
        )
        self.toc_filter_entry.pack(fill="x", padx=2, pady=(2, 4))
        self.toc_filter_entry.bind("<KeyRelease>", lambda _e: self._populate_toc_tree())

        wrap = tk.Frame(parent, bg="#151921")
        wrap.pack(fill="both", expand=True)
        yscroll = ttk.Scrollbar(wrap, orient="vertical")
        yscroll.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "PdfToc.Treeview",
            font=("Segoe UI", 10),
            rowheight=24,
            background="#151921",
            fieldbackground="#151921",
            foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfToc.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.toc_tree = ttk.Treeview(
            wrap,
            columns=("page",),
            show="tree",
            style="PdfToc.Treeview",
            selectmode="browse",
            yscrollcommand=yscroll.set,
        )
        self.toc_tree.column("#0", width=180, stretch=True, anchor="w")
        self.toc_tree.column("page", width=42, stretch=False, anchor="e")
        self.toc_tree.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.toc_tree.yview)
        self.toc_tree.bind("<<TreeviewSelect>>", self._on_toc_selected)

    def _refresh_toc_tab(self) -> None:
        """Açık PDF motorundan hiyerarşik Outline (dahili içindekiler) verisini yükleyip ağacı doldurur."""
        self._toc_entries = self._engine.get_toc() if self._engine is not None else []
        self._populate_toc_tree()

    def _populate_toc_tree(self) -> None:
        """İçindekiler ağacını aktif Türkçe duyarsız filtre metnine göre yeniden çizer."""
        tree = getattr(self, "toc_tree", None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        self._toc_iid_to_page.clear()
        filt = fold_turkish_text(self._toc_filter_var.get().strip())

        if not self._toc_entries:
            tree.insert("", "end", iid="toc_empty", text="Bu PDF dahili içindekiler (Outline) içermiyor", values=("",))
            return

        if filt:
            matched = 0
            for idx, (_lvl, title, page_num) in enumerate(self._toc_entries):
                if filt in fold_turkish_text(title):
                    iid = f"toc_{idx}"
                    tree.insert("", "end", iid=iid, text=title, values=(str(page_num),))
                    self._toc_iid_to_page[iid] = max(1, int(page_num))
                    matched += 1
            if matched == 0:
                tree.insert("", "end", iid="toc_none", text="Eşleşen başlık bulunamadı", values=("",))
            return

        stack: List[Tuple[int, str]] = []
        for idx, (lvl, title, page_num) in enumerate(self._toc_entries):
            level = max(1, int(lvl))
            while stack and stack[-1][0] >= level:
                stack.pop()
            parent_iid = stack[-1][1] if stack else ""
            iid = f"toc_{idx}"
            tree.insert(parent_iid, "end", iid=iid, text=title, values=(str(page_num),), open=True)
            self._toc_iid_to_page[iid] = max(1, int(page_num))
            stack.append((level, iid))

    def _on_toc_selected(self, _event=None) -> None:
        """Seçili İçindekiler başlığının sayfasına geçmiş kaydederek atlar."""
        if self._syncing_sidebar_sel:
            return
        sel = self.toc_tree.selection()
        if not sel:
            return
        page_num = self._toc_iid_to_page.get(str(sel[0]))
        if page_num:
            if hasattr(self, "_push_nav_history"):
                self._push_nav_history()
            self.go_to_page(page_num)

    def _update_status_and_controls(self) -> None:
        """Durum çubuğunu güncelledikten sonra sol panel Scroll-Spy vurgusunu senkronlar."""
        super()._update_status_and_controls()
        self._sync_sidebar_scroll_spy()

    def _sync_sidebar_scroll_spy(self) -> None:
        """Aktif sayfanın küçük resim kartını ve karşılık gelen İçindekiler başlığını vurgular."""
        self._highlight_active_thumbnail()
        if self._sidebar_active_tab == "pages":
            self._render_visible_thumbnails()
        tree = getattr(self, "toc_tree", None)
        if tree is None or not self._toc_iid_to_page:
            return
        cur_1 = self._current_page + 1
        # Kullanıcı aynı sayfadaki bir başlığı zaten seçmişse Scroll-Spy bu seçimi ezmemeli
        cur_sel = tree.selection()
        if cur_sel:
            sel_iid = str(cur_sel[0])
            if self._toc_iid_to_page.get(sel_iid) == cur_1 and tree.exists(sel_iid):
                return

        best_iid = None
        # Önce aktif sayfadaki İLK başlığı ara
        for iid, p_num in self._toc_iid_to_page.items():
            if p_num == cur_1 and tree.exists(iid):
                best_iid = iid
                break
        # Aktif sayfada başlık yoksa önceki sayfalardaki SON başlığı seç
        if best_iid is None:
            best_page = -1
            for iid, p_num in self._toc_iid_to_page.items():
                if p_num < cur_1 and p_num >= best_page and tree.exists(iid):
                    best_page = p_num
                    best_iid = iid
        if best_iid is None:
            return
        if tree.selection() != (best_iid,):
            try:
                self._syncing_sidebar_sel = True
                tree.selection_set(best_iid)
                tree.see(best_iid)
            except tk.TclError:
                pass
            finally:
                self._syncing_sidebar_sel = False

    def _refresh_all_sidebar_tabs(self) -> None:
        """Sol paneldeki tüm sekmeleri (Sayfalar, İçindekiler, Notlar, Ekler, Künye) yeniden doldurur."""
        self._refresh_thumbnails_tab()
        self._refresh_toc_tab()
        if hasattr(self, "_refresh_notes_tab"):
            self._refresh_notes_tab()
        if hasattr(self, "_refresh_assets_tab"):
            self._refresh_assets_tab()
        if hasattr(self, "_refresh_legal_tab"):
            self._refresh_legal_tab()
