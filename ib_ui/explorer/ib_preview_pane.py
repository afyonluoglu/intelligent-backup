import os
import threading
import tkinter as tk
import customtkinter as ctk
from ib_core.ib_docx_parser import DOCX_EXTS
from ib_core.ib_pdf_engine import PDF_EXTS
from ib_core.ib_udf_parser import UDF_EXTS
from ib_core.ib_mtp_service import MTPService, IMAGE_EXTS, TEXT_EXTS
from ib_core.ib_format_utils import AUDIO_EXTS
from ib_editor.ib_py_editor_dialog import PyEditorDialog, detect_source_context
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog
from ib_ui.viewers.ib_image_preview_helper import step_image_preview_page
from ib_ui.viewers.ib_pdf_preview_helper import step_pdf_preview_page
from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog
from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_ui.viewers.ib_json_engine import JSON_FILE_EXTENSIONS, detect_json_source_context
from ib_ui.viewers.ib_json_viewer_dialog import JsonViewerDialog
from ib_ui.viewers.ib_preview_renderer import PreviewContentRenderer, ZIP_PREVIEW_EXTS
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_core.ib_safety_utils import get_session_preview_dir


PREVIEW_WIDTH_NORMAL_KEY = "preview_pane_width_normal"
PREVIEW_WIDTH_WIDE_KEY = "preview_pane_width_wide"
DEFAULT_NORMAL_PREVIEW_WIDTH = 320
DEFAULT_WIDE_PREVIEW_WIDTH = 760


class PreviewPane(ctk.CTkFrame):
    """Seçili dosya veya klasörün içeriğini harici uygulama açmadan gösteren sağ ön izleme bölmesi."""

    def __init__(self, master, app, close_callback=None, **kwargs):
        """Hızlı ön izleme panelini, başlık çubuğunu ve ortak içerik çizim motorunu oluşturur."""
        super().__init__(master, width=DEFAULT_NORMAL_PREVIEW_WIDTH, corner_radius=8, **kwargs)
        self.pack_propagate(False)
        self.app = app
        self._close_callback = close_callback
        self._debounce_after_id = None
        self._wide_mode = False
        self._current_preview_has_content = False
        self._normal_width = DEFAULT_NORMAL_PREVIEW_WIDTH
        self._wide_width = None
        self._current_logical_width = DEFAULT_NORMAL_PREVIEW_WIDTH
        self._drag_start_x = 0
        self._drag_start_width = DEFAULT_NORMAL_PREVIEW_WIDTH

        self._resize_sash = tk.Frame(
            self,
            width=3,
            bg="#2b6ebb",
            cursor="sb_h_double_arrow"
        )
        self._resize_sash.pack(side="left", fill="y", padx=(0, 2))
        self._resize_sash.bind("<Enter>", lambda _e: self._resize_sash.configure(bg="#42a5f5"))
        self._resize_sash.bind("<Leave>", lambda _e: self._resize_sash.configure(bg="#2b6ebb"))
        self._resize_sash.bind("<ButtonPress-1>", self._on_sash_press)
        self._resize_sash.bind("<B1-Motion>", self._on_sash_drag)
        self._resize_sash.bind("<ButtonRelease-1>", self._on_sash_release)

        header = ctk.CTkFrame(self, fg_color="#232730", corner_radius=6, height=34)
        header.pack(fill="x", padx=6, pady=(6, 4))
        header.pack_propagate(False)
        self._header = header

        self._header_title_lbl = ctk.CTkLabel(
            header,
            text="👁️ Hızlı Ön İzleme",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#90caf9",
            anchor="w",
        )
        self._header_title_lbl.pack(side="left", padx=8, fill="x", expand=True)

        self._header_close_btn = ctk.CTkButton(
            header,
            text="×",
            width=26,
            height=24,
            fg_color="transparent",
            hover_color="#b71c1c",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._close_callback or self.close_pane
        )
        self._header_close_btn.pack(side="right", padx=4)
        attach_tooltip(
            self._header_close_btn,
            "Ön İzlemeyi Kapat",
            "Hızlı Ön İzleme bölmesini gizler.",
            shortcut="Ctrl + Q",
        )

        self._header_full_view_btn = ctk.CTkButton(
            header,
            text="Tamamını Göster",
            width=108,
            height=24,
            corner_radius=6,
            fg_color="#1f538d",
            hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"),
        )
        attach_tooltip(
            self._header_full_view_btn,
            "Tam Ekran Görüntüleyicide Aç",
            "Seçili dosyayı yerleşik tam ekran okuyucu veya editör penceresinde açar.",
        )

        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self._renderer = PreviewContentRenderer(
            self,
            self.content_frame,
            get_width_fn=lambda: self._current_logical_width,
            on_before_render=self._render_info_card,
            require_mapped=True,
            is_wide_fn=lambda: self._wide_mode,
        )
        self.reload_saved_widths()
        self._show_placeholder("Ön izleme için listeden bir öğe seçin.")

    @property
    def _req_id(self):
        """Ortak ön izleme motorundaki güncel istek kimliğini döndürür."""
        return self._renderer._req_id

    @_req_id.setter
    def _req_id(self, value):
        """Ortak ön izleme motorundaki istek kimliğini günceller."""
        self._renderer._req_id = int(value)

    @property
    def _photo_ref(self):
        """Aktif görsel ön izlemesinin Tk PhotoImage referansını döndürür."""
        return self._renderer.photo_ref

    @property
    def _docx_photo_refs(self):
        """Zengin Word ön izlemesinde oluşturulan görsel referanslarını döndürür."""
        return self._renderer.docx_photo_refs

    @property
    def _docx_rich_renderer(self):
        """Aktif zengin Word çizici örneğini döndürür."""
        return self._renderer.docx_rich_renderer

    @property
    def _docx_preview_text(self):
        """Zengin Word ön izlemesi için kullanılan tk.Text bileşenini döndürür."""
        return self._renderer.docx_preview_text

    @property
    def _udf_preview_text(self):
        """UDF (.udf) ön izlemesi için kullanılan tk.Text bileşenini döndürür."""
        return self._renderer.udf_preview_text

    def reload_saved_widths(self):
        """Veritabanından normal ve geniş ön izleme panel genişliklerini ayrı ayrı yükler."""
        db = getattr(self.app, "db", None)
        normal_w = DEFAULT_NORMAL_PREVIEW_WIDTH
        wide_w = None
        if db is not None:
            try:
                raw_n = db.get_setting(PREVIEW_WIDTH_NORMAL_KEY, "")
                if raw_n:
                    normal_w = max(240, min(760, int(float(raw_n))))
            except Exception:
                normal_w = DEFAULT_NORMAL_PREVIEW_WIDTH
            try:
                raw_w = db.get_setting(PREVIEW_WIDTH_WIDE_KEY, "")
                if raw_w:
                    wide_w = max(320, min(1600, int(float(raw_w))))
            except Exception:
                wide_w = None
        self._normal_width = normal_w
        self._wide_width = wide_w
        target_w = (wide_w if wide_w is not None else self._compute_default_wide_width()) if self._wide_mode else normal_w
        self._current_logical_width = int(target_w)
        try:
            self.configure(width=self._current_logical_width)
        except tk.TclError:
            pass

    def _save_width_for_current_mode(self):
        """Aktif modun (normal veya geniş) ön izleme genişliğini veritabanına kalıcı olarak kaydeder."""
        w = int(self._current_logical_width)
        if self._wide_mode:
            self._wide_width = w
            key = PREVIEW_WIDTH_WIDE_KEY
        else:
            self._normal_width = w
            key = PREVIEW_WIDTH_NORMAL_KEY
        db = getattr(self.app, "db", None)
        if db is not None:
            try:
                db.set_setting(key, str(w))
            except Exception:
                pass

    def _get_app_logical_width(self):
        """Ana pencerenin DPI ölçeğinden arındırılmış mantıksal genişliğini döndürür."""
        scale = self._get_widget_scaling() if hasattr(self, "_get_widget_scaling") else 1.0
        scale = scale if scale and scale > 0 else 1.0
        if hasattr(self.app, "winfo_width"):
            try:
                raw_w = int(self.app.winfo_width() or 0)
                if raw_w > 400:
                    return int(raw_w / scale)
            except tk.TclError:
                pass
        return 0

    def _compute_default_wide_width(self):
        """Kayıtlı genişlik yoksa pencere genişliğine göre varsayılan geniş ön izleme genişliğini hesaplar."""
        win_w = self._get_app_logical_width()
        min_w, max_w = self._get_width_bounds(wide_override=True)
        if win_w > 400:
            return max(560 if max_w >= 560 else min_w, min(max_w, int(win_w * 0.66)))
        return DEFAULT_WIDE_PREVIEW_WIDTH

    def _get_width_bounds(self, wide_override=None):
        """Aktif moda göre ön izleme paneli için (min_genişlik, max_genişlik) sınırlarını döndürür."""
        is_wide = self._wide_mode if wide_override is None else bool(wide_override)
        win_w = self._get_app_logical_width()
        if is_wide:
            if win_w > 400:
                max_allowed = max(520, min(1600, int(win_w - 260), int(win_w * 0.80)))
            else:
                max_allowed = 960
            return 320, max_allowed
        if win_w > 400:
            max_allowed = max(360, min(760, int(win_w * 0.58)))
        else:
            max_allowed = 720
        return 240, max_allowed

    def set_wide_mode(self, enabled: bool):
        """Ön izleme panelini geniş veya normal moda geçirir ve moda özel kayıtlı genişliği uygular."""
        self._wide_mode = bool(enabled)
        min_w, max_w = self._get_width_bounds()
        if self._wide_mode:
            target_w = self._wide_width if self._wide_width is not None else self._compute_default_wide_width()
        else:
            target_w = self._normal_width
        clamped = max(min_w, min(max_w, int(target_w)))
        self._current_logical_width = clamped
        try:
            self.configure(width=clamped)
            self._header.configure(fg_color="#1b3554" if self._wide_mode else "#232730")
        except tk.TclError:
            pass
        self._update_header_for_item(None, None)

    def _update_header_for_item(self, item_data=None, full_view_callback=None):
        """Geniş modda başlık çubuğunda seçili dosya adını ve 'Tamamını Göster' düğmesini yönetir."""
        if not self._wide_mode:
            try:
                self._header_title_lbl.configure(text="👁️ Hızlı Ön İzleme")
                self._header_full_view_btn.pack_forget()
            except tk.TclError:
                pass
            return
        name = str((item_data or {}).get("name") or "").strip()
        if name:
            icon = "📁" if (item_data or {}).get("is_folder") else "📄"
            short_n = (name[:51] + "…") if len(name) > 52 else name
            title_txt = f"{icon} {short_n}"
        else:
            title_txt = "👁️ Geniş Ön İzleme (Esc)"
        try:
            self._header_title_lbl.configure(text=title_txt)
            if callable(full_view_callback):
                self._header_full_view_btn.configure(command=full_view_callback)
                self._header_full_view_btn.pack(side="right", padx=(4, 2))
            else:
                self._header_full_view_btn.pack_forget()
        except tk.TclError:
            pass

    def _find_scrollable_text_widget(self):
        """Ön izleme alanındaki etkin kaydırılabilir metin widget'ını döndürür."""
        for candidate in (self._renderer.docx_preview_text, self._renderer.udf_preview_text):
            if candidate is not None:
                try:
                    if candidate.winfo_exists():
                        return candidate
                except tk.TclError:
                    pass
        stack = list(self.content_frame.winfo_children())
        while stack:
            w = stack.pop(0)
            if isinstance(w, (ctk.CTkTextbox, tk.Text)):
                return w
            try:
                stack.extend(w.winfo_children())
            except tk.TclError:
                pass
        return None

    def scroll_content(self, units: int = 0, pages: int = 0) -> bool:
        """Etkin ön izleme metin içeriğini satır/sayfa bazında kaydırır veya PDF/TIFF sayfaları arasında geçer."""
        widget = self._find_scrollable_text_widget()
        if widget is None:
            if getattr(self._renderer, "_pdf_preview_state", None):
                delta = 1 if (pages > 0 or units > 0) else -1
                return step_pdf_preview_page(self._renderer, delta)
            if getattr(self._renderer, "_image_preview_state", None):
                delta = 1 if (pages > 0 or units > 0) else -1
                return step_image_preview_page(self._renderer, delta)
            return False
        tb = getattr(widget, "_textbox", widget)
        try:
            if pages:
                tb.yview_scroll(int(pages), "pages")
            elif units:
                tb.yview_scroll(int(units), "units")
            return True
        except tk.TclError:
            return False

    def close_pane(self):
        """Paneli kapatır ve Görünüm menüsündeki onay kutusunu günceller."""
        if getattr(self.app, "_wide_preview_active", False) and hasattr(self.app, "toggle_wide_preview_mode"):
            self.app.toggle_wide_preview_mode(force_state=False)
            return
        if hasattr(self.app, "show_preview_var"):
            self.app.show_preview_var.set(False)
        if hasattr(self.app, "toggle_preview_pane"):
            self.app.toggle_preview_pane()

    def _on_sash_press(self, event):
        """Sol kenar sürgüsüne basıldığında başlangıç X konumunu ve panel genişliğini kaydeder."""
        self._drag_start_x = event.x_root
        self._drag_start_width = self._current_logical_width
        self._resize_sash.configure(bg="#64b5f6")

    def _on_sash_drag(self, event):
        """Sol kenar sürgüsü sürüklendikçe ön izleme paneli genişliğini dinamik günceller."""
        scale = self._get_widget_scaling() if hasattr(self, "_get_widget_scaling") else 1.0
        scale = scale if scale and scale > 0 else 1.0
        delta_logical = (self._drag_start_x - event.x_root) / scale
        min_allowed, max_allowed = self._get_width_bounds()
        new_w = max(min_allowed, min(max_allowed, int(self._drag_start_width + delta_logical)))
        if new_w != self._current_logical_width:
            self._current_logical_width = new_w
            self.configure(width=new_w)

    def _on_sash_release(self, _event):
        """Sürükleme bittiğinde genişliği kaydeder ve ön izleme içeriğini yeni boyuta göre yeniden ölçekler."""
        self._resize_sash.configure(bg="#2b6ebb")
        self._save_width_for_current_mode()
        self.schedule_update(delay_ms=40)

    def schedule_update(self, delay_ms=120):
        """Tablo seçimi değiştiğinde 120 ms gecikmeyle (debounce) ön izlemeyi günceller."""
        if not self.winfo_ismapped():
            return
        if self._debounce_after_id is not None:
            try:
                self.after_cancel(self._debounce_after_id)
            except tk.TclError:
                pass
        self._debounce_after_id = self.after(delay_ms, self.update_preview_now)

    def preview_file(self, file_path, item_data, mtp_fetch_callback=None):
        """Verilen yerel dosya yolu ve meta veri sözlüğüne göre ön izleme içeriğini genel olarak çizer."""
        if not self.winfo_ismapped():
            return
        req_id = self._renderer.next_request_id()

        if not item_data or item_data.get("is_parent_nav"):
            self._current_preview_has_content = False
            self._show_placeholder("Ön izleme için bir dosya veya klasör seçin.")
            return

        if item_data.get("is_folder"):
            self._current_preview_has_content = False
            self._render_info_card(item_data, extra_note="Klasör ön izleme özeti")
            return

        name = str(item_data.get("name") or os.path.basename(file_path or ""))
        ext = os.path.splitext(name)[1].lower()

        if file_path and os.path.isfile(file_path):
            if ext in IMAGE_EXTS:
                self._current_preview_has_content = True
                self._load_local_image_async(file_path, item_data, req_id)
                return
            if ext in DOCX_EXTS:
                self._current_preview_has_content = True
                self._render_docx_preview(file_path, item_data, req_id=req_id)
                return
            if ext in UDF_EXTS:
                self._current_preview_has_content = True
                self._render_udf_preview(file_path, item_data, req_id=req_id)
                return
            if ext in PDF_EXTS:
                self._current_preview_has_content = True
                self._render_pdf_preview(file_path, item_data, req_id=req_id)
                return
            if ext in ZIP_PREVIEW_EXTS:
                self._current_preview_has_content = True
                self._render_zip_preview(file_path, item_data, req_id=req_id)
                return
            if ext in AUDIO_EXTS:
                self._current_preview_has_content = True
                self._render_audio_preview(file_path, item_data)
                return
            if ext in (".html", ".htm"):
                self._current_preview_has_content = True
                self._render_html_preview(file_path, item_data, req_id=req_id)
                return
            if ext in TEXT_EXTS or ext in JSON_FILE_EXTENSIONS or ext in (".py", ".pyw", ".md", ".markdown"):
                self._current_preview_has_content = True
                self._render_text_preview(file_path, item_data)
                return
            self._current_preview_has_content = False
            self._render_info_card(item_data)
            return

        if mtp_fetch_callback:
            self._current_preview_has_content = False
            self._render_info_card(
                item_data,
                extra_note="MTP cihazındaki dosya",
                fetch_callback=lambda: mtp_fetch_callback(item_data, req_id)
            )
            return

        self._current_preview_has_content = False
        self._render_info_card(item_data, extra_note="Dosya ön izleme için yerel diskte bulunamadı")

    def update_preview_now(self):
        """Sağ listedeki aktif seçili öğeye göre ön izleme içeriğini hemen yeniler."""
        self._debounce_after_id = None
        if not self.winfo_ismapped():
            return

        sel = self.app.file_list.selection() if hasattr(self.app, "file_list") else ()
        if not sel:
            self._show_placeholder("Ön izleme için listeden bir öğe seçin.")
            return

        item_data = self.app.current_items_data.get(sel[0])
        if not item_data or item_data.get("is_parent_nav"):
            self._show_placeholder("Ön izleme için bir dosya veya klasör seçin.")
            return

        name = str(item_data.get("name") or "")
        ext = os.path.splitext(name)[1].lower()
        dev = getattr(self.app, "current_device", None)
        local_path = self._resolve_local_path(dev, name, item_data=item_data)
        is_direct_local = bool(str(item_data.get("full_path") or "").strip() or item_data.get("is_search_feed_item"))
        can_fetch = bool(
            not is_direct_local
            and dev
            and dev.get("type") == "MTP"
            and (ext in IMAGE_EXTS or ext in TEXT_EXTS or ext in DOCX_EXTS or ext in UDF_EXTS or ext in PDF_EXTS or ext in ZIP_PREVIEW_EXTS or ext in JSON_FILE_EXTENSIONS or ext in AUDIO_EXTS)
        )
        self.preview_file(
            local_path,
            item_data,
            mtp_fetch_callback=(self._fetch_mtp_preview_async if can_fetch else None)
        )

    def _resolve_local_path(self, device, item_name, item_data=None):
        """Öğe sözlüğündeki tam yerel yolu (örn. sanal arama sekmesi) veya aktif yerel/USB klasördeki dosya yolunu döndürür."""
        direct_path = str((item_data or {}).get("full_path") or "").strip()
        if direct_path:
            return direct_path
        from ib_core.ib_safety_utils import resolve_app_local_file_path
        return resolve_app_local_file_path(self.app, item_name, device=device)

    def _clear_content(self):
        """İçerik alanındaki mevcut widget'ları ortak motor üzerinden temizler."""
        self._renderer.clear_container()

    def _show_placeholder(self, msg):
        """Seçim olmadığında ortalanmış bilgilendirme metni gösterir."""
        self._update_header_for_item(None, None)
        self._clear_content()
        ctk.CTkLabel(
            self.content_frame,
            text=msg,
            wraplength=max(180, int(self._current_logical_width - 40)),
            text_color="#8a94a6",
            font=ctk.CTkFont(size=12)
        ).pack(expand=True, padx=12)

    def _render_info_card(self, item_data, extra_note=None, fetch_callback=None, full_view_callback=None):
        """Dosya veya klasör için ad, tür, boyut ve tarih özet kartını çizer; geniş içerik modunda alanı içeriğe bırakır."""
        self._update_header_for_item(item_data, full_view_callback=full_view_callback)
        self._clear_content()
        if self._wide_mode and self._current_preview_has_content and fetch_callback is None:
            note_txt = str(extra_note or "").strip()
            if note_txt.startswith(("⏳", "⚠️")):
                ctk.CTkLabel(
                    self.content_frame,
                    text=note_txt,
                    anchor="w",
                    text_color="#90a4ae",
                    font=ctk.CTkFont(size=11),
                ).pack(fill="x", padx=6, pady=(2, 2))
            return
        card = ctk.CTkFrame(self.content_frame, fg_color="#232730", corner_radius=8)
        card.pack(fill="x", padx=2, pady=4)

        icon = "📁" if item_data.get("is_folder") else "📄"
        title_row = ctk.CTkFrame(card, fg_color="transparent")
        title_row.pack(fill="x", padx=10, pady=(10, 6))

        if full_view_callback and not self._wide_mode:
            full_btn = ctk.CTkButton(
                title_row,
                text="Tamamını Göster",
                width=108,
                height=24,
                corner_radius=6,
                fg_color="#1f538d",
                hover_color="#2a67ad",
                font=ctk.CTkFont(size=11, weight="bold"),
                command=full_view_callback
            )
            full_btn.pack(side="right", padx=(6, 0))
            attach_tooltip(
                full_btn,
                "Tam Ekran Görüntüleyicide Aç",
                "Seçili dosyayı yerleşik tam ekran okuyucu veya editör penceresinde açar.",
            )

        wrap_w = max(140, int(self._current_logical_width - (160 if full_view_callback else 44)))
        ctk.CTkLabel(
            title_row,
            text=f"{icon} {item_data.get('name', '')}",
            wraplength=wrap_w,
            anchor="w",
            justify="left",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left", fill="x", expand=True)

        rows = [
            ("Tür:", item_data.get("type", "-")),
            ("Boyut:", item_data.get("size", "-")),
            ("Tarih:", item_data.get("date", "-")),
        ]
        for label, val in rows:
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=2)
            ctk.CTkLabel(row, text=label, width=52, anchor="w", text_color="#90a4ae", font=ctk.CTkFont(size=11)).pack(side="left")
            ctk.CTkLabel(row, text=str(val), anchor="w", font=ctk.CTkFont(size=11)).pack(side="left", fill="x", expand=True)

        if extra_note:
            ctk.CTkLabel(
                card,
                text=extra_note,
                text_color="#8a94a6",
                font=ctk.CTkFont(size=11)
            ).pack(anchor="w", padx=10, pady=(6, 10))

        if fetch_callback:
            fetch_btn = ctk.CTkButton(
                self.content_frame,
                text="📥 Önizleme Getir",
                height=30,
                fg_color="#1f538d",
                hover_color="#2a67ad",
                command=fetch_callback
            )
            fetch_btn.pack(fill="x", padx=2, pady=(6, 0))
            attach_tooltip(
                fetch_btn,
                "Ön İzleme İçeriğini Getir",
                "Seçili cihaz dosyasını geçici olarak indirip ön izleme alanında görüntüler.",
            )

    def _build_full_view_callback(self, file_path, item_data):
        """Dosya uzantısına göre Tamamını Göster düğmesi için uygun görüntüleyici çağrısını oluşturur."""
        lower_path = file_path.lower()
        if lower_path.endswith((".py", ".pyw")):
            src_ctx = detect_source_context(file_path)
            return lambda p=file_path, d=item_data, c=src_ctx: PyEditorDialog(
                self.app, p, d, read_only=True, source_context=c
            )
        if lower_path.endswith((".md", ".markdown")):
            return lambda p=file_path, d=item_data: MarkdownViewerDialog(self.app, p, d)
        if lower_path.endswith(JSON_FILE_EXTENSIONS):
            j_ctx = detect_json_source_context(file_path)
            return lambda p=file_path, d=item_data, c=j_ctx: JsonViewerDialog(
                self.app, p, d, read_only=True, source_context=c
            )
        return None

    def _render_text_preview(self, file_path, item_data):
        """Metin, kod, JSON veya Markdown dosyasını ortak ön izleme motoruyla biçimli gösterir."""
        full_cb = self._build_full_view_callback(file_path, item_data)
        self._renderer.render_text_file(file_path, item_data, full_view_callback=full_cb)

    def _render_docx_preview(self, file_path, item_data, req_id=None):
        """Word (.docx) belgesini ortak motor üzerinden senkron veya arka planda zengin beyaz kağıt olarak çizer."""
        full_cb = lambda p=file_path, d=item_data: DocxViewerDialog(self.app, p, d)
        self._renderer.render_docx(file_path, item_data, full_view_callback=full_cb, req_id=req_id)

    def _render_udf_preview(self, file_path, item_data, req_id=None):
        """UDF (.udf) belgesini ortak motor üzerinden senkron veya arka planda beyaz kağıt olarak çizer."""
        full_cb = lambda p=file_path, d=item_data: UdfViewerDialog(self.app, p, d)
        self._renderer.render_udf(file_path, item_data, full_view_callback=full_cb, req_id=req_id)

    def _render_html_preview(self, file_path, item_data, req_id=None):
        """HTML dosyasını gömülü Edge WebView2 ön izleme motoruyla (JS varsayılan kapalı) çizer."""
        from ib_editor.ib_html_editor_dialog import HtmlEditorDialog
        from ib_ui.viewers.ib_html_preview_helper import render_html_preview

        full_cb = lambda p=file_path: HtmlEditorDialog(self.app, file_path=p, read_only=True)
        render_html_preview(self._renderer, file_path, item_data=item_data, full_view_callback=full_cb, req_id=req_id)

    def _render_pdf_preview(self, file_path, item_data, req_id=None):
        """PDF belgesini ortak motor üzerinden senkron veya arka planda ön izleme olarak çizer."""
        full_cb = lambda p=file_path, d=item_data: PdfViewerDialog(self.app, p, d)
        self._renderer.render_pdf(file_path, item_data, full_view_callback=full_cb, req_id=req_id)

    def _render_zip_preview(self, file_path, item_data, req_id=None):
        """ZIP arşivinin içerik listesini ve özet istatistiklerini ortak ön izleme motoruyla gösterir."""
        self._renderer.render_zip_preview(file_path, item_data, req_id=req_id)

    def _render_audio_preview(self, file_path, item_data):
        """Ses dosyası için kapak görselli, etiketli ve oynatma düğmeli zengin ön izleme kartını çizer."""
        from ib_ui.viewers.ib_media_preview_card import render_audio_preview_card
        self._clear_content()
        res = render_audio_preview_card(
            self.content_frame, file_path, item_data, self.app, logical_width=self._current_logical_width
        )
        self._audio_cover_ref = res.get("cover_ref")

    def _load_local_image_async(self, file_path, item_data, req_id):
        """Yerel görseli ortak motor üzerinden Pillow ile arka planda ölçekleyip gösterir."""
        self._renderer.render_image_source(file_path, item_data, req_id=req_id)

    def _fetch_mtp_preview_async(self, item_data, req_id):
        """MTP cihazındaki seçili dosyayı geçici klasöre kopyalayıp ön izlemesini gösterir."""
        self._render_info_card(item_data, extra_note="⏳ MTP cihazından getiriliyor...")
        dev = getattr(self.app, "current_device", None)
        parts = list(getattr(self.app, "current_folder_parts", []) or [])
        file_name = str(item_data.get("name") or "")
        ext = os.path.splitext(file_name)[1].lower()

        def _worker():
            try:
                dest_file = MTPService.fetch_item_to_temp(
                    dev, parts, file_name, get_session_preview_dir(),
                    timeout_sec=8.0, poll_interval=0.2
                )
                if ext in IMAGE_EXTS:
                    self.after(0, lambda: self._load_local_image_async(dest_file, item_data, req_id))
                elif ext in DOCX_EXTS:
                    self.after(0, lambda: self._render_docx_preview(dest_file, item_data, req_id=req_id))
                elif ext in UDF_EXTS:
                    self.after(0, lambda: self._render_udf_preview(dest_file, item_data, req_id=req_id))
                elif ext in PDF_EXTS:
                    self.after(0, lambda: self._render_pdf_preview(dest_file, item_data, req_id=req_id))
                elif ext in ZIP_PREVIEW_EXTS:
                    self.after(0, lambda: self._render_zip_preview(dest_file, item_data, req_id=req_id))
                elif ext in AUDIO_EXTS:
                    self.after(0, lambda: self._render_audio_preview(dest_file, item_data))
                elif ext in TEXT_EXTS or ext in JSON_FILE_EXTENSIONS:
                    self.after(0, lambda: self._render_text_preview(dest_file, item_data))
                return
            except Exception:
                pass
            self.after(0, lambda: self._renderer._show_image_error(item_data, req_id))

        threading.Thread(target=_worker, daemon=True).start()
