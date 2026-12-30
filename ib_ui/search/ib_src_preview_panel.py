"""Gelişmiş Arama penceresi için gömülü Hızlı Ön İzleme ve Eşleşen Satır Bağlam bölmesi."""

import os
import tkinter as tk
import customtkinter as ctk

from ib_core.ib_src_content import read_zip_member_bytes
from ib_ui.explorer.ib_theme import THEMES
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.viewers.ib_preview_renderer import PreviewContentRenderer


class SearchPreviewPanel(ctk.CTkFrame):
    """Seçili arama sonucunun ön izlemesini ve metin araması eşleşme satırlarını gösteren yan bölme."""

    def __init__(self, master, on_close, on_open_editor, on_open_new_tab, **kwargs):
        """Ön izleme bölmesini, sürüklenebilir genişlik çubuğunu ve ortak çizim motorunu başlatır."""
        super().__init__(master, width=360, corner_radius=8, **kwargs)
        self.pack_propagate(False)
        self._on_close = on_close
        self._on_open_editor = on_open_editor
        self._on_open_new_tab = on_open_new_tab
        self._current_item = None
        self._current_pattern = None
        self._debounce_id = None
        self._logical_width = 360
        self._drag_start_x = 0
        self._drag_start_w = 360
        self._snippet_line_map = {}

        self._build_sash()
        self._build_header()
        self._build_body()
        self._build_footer()
        self._renderer = PreviewContentRenderer(
            self,
            self.content_wrap,
            get_width_fn=self._get_effective_width,
            on_before_render=None,
            require_mapped=False,
            text_bg="#161b22",
            text_fg="#e6edf3",
            image_bg="#161b22",
        )

    @property
    def _photo_ref(self):
        """Aktif görsel ön izlemesinin Tk PhotoImage referansını döndürür."""
        return self._renderer.photo_ref

    @property
    def _docx_preview_text(self):
        """Zengin Word ön izlemesi için kullanılan tk.Text bileşenini döndürür."""
        return self._renderer.docx_preview_text

    @property
    def _udf_preview_text(self):
        """UDF (.udf) ön izlemesi için kullanılan tk.Text bileşenini döndürür."""
        return self._renderer.udf_preview_text

    @property
    def _docx_photo_refs(self):
        """Zengin Word ön izlemesinde oluşturulan görsel referanslarını döndürür."""
        return self._renderer.docx_photo_refs

    @property
    def _docx_rich_renderer(self):
        """Aktif zengin Word çizici örneğini döndürür."""
        return self._renderer.docx_rich_renderer

    def _get_effective_width(self):
        """Ön izleme içerik genişliği için güncel mantıksal piksel değerini döndürür."""
        try:
            w = int(self.winfo_width() or 0)
            if w >= 200:
                return w
        except tk.TclError:
            pass
        return self._logical_width

    def _build_sash(self):
        """Sol kenarda panel genişliğini sürükleyerek değiştirmeyi sağlayan ayırıcı çubuğu oluşturur."""
        self._sash = tk.Frame(self, width=3, bg="#2b6ebb", cursor="sb_h_double_arrow")
        self._sash.pack(side="left", fill="y", padx=(0, 2))
        self._sash.bind("<Enter>", lambda _e: self._sash.configure(bg="#42a5f5"))
        self._sash.bind("<Leave>", lambda _e: self._sash.configure(bg="#2b6ebb"))
        self._sash.bind("<ButtonPress-1>", self._on_sash_press)
        self._sash.bind("<B1-Motion>", self._on_sash_drag)
        self._sash.bind("<ButtonRelease-1>", self._on_sash_release)

    def _on_sash_press(self, event):
        """Sürükleme başlangıç koordinatını ve genişliği kaydeder."""
        self._drag_start_x = event.x_root
        self._drag_start_w = max(240, int(self.winfo_width() or self._logical_width))

    def _on_sash_drag(self, event):
        """Fare sürüklendikçe panel genişliğini sınırlar içinde günceller."""
        delta = self._drag_start_x - event.x_root
        new_w = max(240, min(640, self._drag_start_w + delta))
        self._logical_width = new_w
        self.configure(width=new_w)

    def _on_sash_release(self, _event):
        """Sürükleme bittiğinde güncel görsel/metin ön izlemesini boyutlandırır."""
        if self._current_item is not None:
            self._render_item(self._current_item, self._current_pattern)

    def _build_header(self):
        """Üst başlık çubuğunu ve kapatma düğmesini oluşturur."""
        hdr = ctk.CTkFrame(self, fg_color="#232730", corner_radius=6, height=34)
        hdr.pack(fill="x", padx=6, pady=(6, 4))
        hdr.pack_propagate(False)

        self.title_lbl = ctk.CTkLabel(
            hdr, text="👁️ Hızlı Ön İzleme", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9", anchor="w"
        )
        self.title_lbl.pack(side="left", fill="x", expand=True, padx=8)

        self.close_btn = ctk.CTkButton(
            hdr, text="×", width=26, height=24, fg_color="transparent", hover_color="#b71c1c", command=self._on_close
        )
        self.close_btn.pack(side="right", padx=4)
        attach_tooltip(
            self.close_btn,
            "Ön İzlemeyi Kapat",
            "Gelişmiş Arama ön izleme bölmesini gizler.",
            shortcut="F3",
        )

    def _build_body(self):
        """Eşleşen satırlar kutusunu ve ana içerik ön izleme alanını oluşturur."""
        self.body_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.body_frame.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        self.matches_wrap = ctk.CTkFrame(self.body_frame, fg_color="#161b22", corner_radius=6)
        self.matches_hdr = ctk.CTkLabel(
            self.matches_wrap,
            text="🎯 Eşleşen Satırlar (Çift tıkla satıra git)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#fbbf24",
            anchor="w",
        )
        self.matches_hdr.pack(fill="x", padx=8, pady=(4, 2))
        self.matches_text = tk.Text(
            self.matches_wrap,
            height=6,
            wrap="none",
            bg="#161b22",
            fg="#e6edf3",
            font=("Consolas", 10),
            relief="flat",
            borderwidth=0,
            cursor="hand2",
        )
        self.matches_text.pack(fill="x", padx=6, pady=(0, 6))
        self.matches_text.tag_configure("ln", foreground="#79c0ff")
        self.matches_text.tag_configure("hit", background="#92400e", foreground="#fde047")
        self.matches_text.configure(state="disabled")
        self.matches_text.bind("<Double-1>", self._on_snippet_double_click)

        self.content_wrap = ctk.CTkFrame(self.body_frame, fg_color="#161b22", corner_radius=6)
        self.content_wrap.pack(fill="both", expand=True)

    def _build_footer(self):
        """Alt bölümde Editörde Aç ve Yeni Sekmede Aç düğmelerini oluşturur."""
        ftr = ctk.CTkFrame(self, fg_color="transparent")
        ftr.pack(fill="x", padx=6, pady=(0, 6))
        self.open_editor_btn = ctk.CTkButton(
            ftr,
            text="📝 Editörde Aç",
            height=28,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=lambda: self._open_selected_at_line(None),
        )
        self.open_editor_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        attach_tooltip(
            self.open_editor_btn,
            "Yerleşik Görüntüleyici / Editörde Aç",
            "Seçili dosyayı desteklenen yerleşik editör veya belge okuyucuda (varsa eşleşen satırda) açar.",
        )
        self.open_tab_btn = ctk.CTkButton(
            ftr,
            text="🗂️ Yeni Sekmede Aç",
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=lambda: self._on_open_new_tab(self._current_item),
        )
        self.open_tab_btn.pack(side="right", fill="x", expand=True, padx=(4, 0))
        attach_tooltip(
            self.open_tab_btn,
            "Ana Gezginde Yeni Sekmede Aç",
            "Seçili dosyanın bulunduğu klasörü ana pencerede yeni bir sekmede açar.",
        )

    def apply_theme(self, theme_dict):
        """Panel renklerini aktif uygulama temasıyla ve ortak çizim motoruyla günceller."""
        t = theme_dict or THEMES["dark"]
        self._renderer.apply_theme(t)
        try:
            self.configure(fg_color=t["bg_surface"])
            self.title_lbl.configure(text_color=t["text_accent"])
            self.matches_wrap.configure(fg_color=t["bg_code"])
            self.matches_text.configure(bg=t["bg_code"], fg=t["text_primary"])
            self.content_wrap.configure(fg_color=t["bg_code"])
        except tk.TclError:
            pass

    def clear(self):
        """Ön izleme alanını ve aktif arka plan çizimlerini sıfırlar, yer tutucu mesajı gösterir."""
        self._current_item = None
        self._renderer.cancel_active()
        self._snippet_line_map.clear()
        self.title_lbl.configure(text="👁️ Hızlı Ön İzleme")
        self.matches_wrap.pack_forget()
        self.open_editor_btn.configure(text="📝 Editörde Aç")
        self._show_message("Ön izleme için listeden bir öğe seçin.")

    def schedule_update(self, item, pattern=None):
        """Seçim değiştiğinde 120 ms gecikmeyle ön izleme yenilemesi planlar."""
        if self._debounce_id is not None:
            try:
                self.after_cancel(self._debounce_id)
            except tk.TclError:
                pass
        self._current_item = item
        self._current_pattern = pattern
        if item is None:
            self.clear()
            return
        self._debounce_id = self.after(120, lambda it=item, pat=pattern: self._render_item(it, pat))

    def _clear_content_wrap(self):
        """İçerik kutusundaki önceki widget'ları ortak motor üzerinden temizler."""
        self._renderer.clear_container()

    def _show_message(self, msg):
        """İçerik alanında sade bir bilgi veya uyarı mesajı gösterir."""
        self._renderer.show_message(msg)

    def _render_matches_box(self, item):
        """SearchResultItem içindeki eşleşen satırları satır numarası ve sarı vurguyla listeler."""
        lines = getattr(item, "match_lines", None) or []
        self._snippet_line_map.clear()
        if not lines:
            self.matches_wrap.pack_forget()
            return

        ext = (getattr(item, "ext", "") or os.path.splitext(getattr(item, "name", ""))[1]).lower()
        is_pdf = ext == ".pdf"
        is_doc_para = ext in (".docx", ".udf")
        if is_pdf:
            unit_title = "Sayfalar"
            tip = "Çift tıkla sayfaya git"
        elif is_doc_para:
            unit_title = "Paragraflar"
            tip = "Belge metni ön izlemede"
        else:
            unit_title = "Satırlar"
            tip = "Çift tıkla satıra git"
        self.matches_wrap.pack(fill="x", pady=(0, 4), before=self.content_wrap)
        self.matches_hdr.configure(text=f"🎯 Eşleşen {unit_title} ({getattr(item, 'match_count', len(lines))}) — {tip}")
        self.matches_text.configure(state="normal")
        self.matches_text.delete("1.0", "end")
        for idx, ml in enumerate(lines, start=1):
            if is_pdf:
                prefix = f"S{ml.line_no:>4} | "
            elif is_doc_para:
                prefix = f"P{ml.line_no:>4} | "
            else:
                prefix = f"{ml.line_no:>5} | "
            self.matches_text.insert("end", prefix, ("ln",))
            line_start_col = len(prefix)
            self.matches_text.insert("end", f"{ml.line_text}\n")
            for s, e in ml.spans:
                self.matches_text.tag_add("hit", f"{idx}.{line_start_col + s}", f"{idx}.{line_start_col + e}")
            self._snippet_line_map[idx] = ml.line_no
        self.matches_text.configure(state="disabled")

    def _on_snippet_double_click(self, event):
        """Eşleşen satır kutusunda çift tıklanan satır numarasına editörü atlatır."""
        try:
            pos = self.matches_text.index(f"@{event.x},{event.y}")
            widget_line = int(str(pos).split(".")[0])
            target_line = self._snippet_line_map.get(widget_line)
            if target_line:
                self._open_selected_at_line(target_line)
        except (tk.TclError, ValueError):
            pass

    def _open_selected_at_line(self, line_no):
        """Seçili öğeyi (varsa belirtilen satır veya PDF için eşleşen sayfa numarasına odaklayarak) editörde açar."""
        if self._current_item is not None and self._on_open_editor:
            target = line_no
            if target is None:
                m_lines = getattr(self._current_item, "match_lines", None) or []
                if m_lines:
                    ext = (getattr(self._current_item, "ext", "") or os.path.splitext(getattr(self._current_item, "name", ""))[1]).lower()
                    if ext == ".pdf":
                        target = m_lines[0].line_no
            self._on_open_editor(self._current_item, target)

    @staticmethod
    def _build_item_meta(item):
        """SearchResultItem nesnesinden ortak çiziciye aktarılacak meta veri sözlüğünü üretir."""
        return {
            "name": getattr(item, "name", ""),
            "type": getattr(item, "file_type", "") or "Dosya",
            "size": getattr(item, "size_display", "-") or "-",
            "date": getattr(item, "date_display", "-") or "-",
            "is_folder": bool(getattr(item, "is_folder", False)),
            "full_path": getattr(item, "full_path", "") or "",
        }

    def _render_item(self, item, pattern=None):
        """Seçili SearchResultItem öğesinin türüne göre ortak motorla görsel, Word, ZIP veya kod ön izlemesi çizer."""
        if not self.winfo_exists():
            return
        self._current_item = item
        self._current_pattern = pattern
        short_name = item.name if len(item.name) <= 34 else item.name[:31] + "..."
        self.title_lbl.configure(text=f"👁️ {short_name}")
        self._render_matches_box(item)

        if item.is_folder:
            self._renderer.cancel_active()
            self._show_message(f"📁 Klasör\n\n{item.full_path}\nTarih: {item.date_display}")
            return

        ext = (item.ext or os.path.splitext(item.name)[1]).lower()
        if ext == ".udf":
            self.open_editor_btn.configure(text="⚖️ UDF Okuyucuda Aç")
        elif ext == ".docx":
            self.open_editor_btn.configure(text="📖 Word Okuyucuda Aç")
        elif ext == ".pdf":
            self.open_editor_btn.configure(text="📕 PDF Okuyucuda Aç")
        else:
            self.open_editor_btn.configure(text="📝 Editörde Aç")
        item_data = self._build_item_meta(item)

        if item.is_archive_member:
            raw, err = read_zip_member_bytes(item.archive_path, item.member_name)
            if raw is None:
                self._renderer.cancel_active()
                self._show_message(f"📦 ZIP Üyesi Ön İzlenemedi\n\n{err}")
                return
            if ext == ".pdf":
                from ib_ui.viewers.ib_pdf_preview_helper import render_pdf_preview
                m_lines = getattr(item, "match_lines", None) or []
                first_page = max(0, int(m_lines[0].line_no) - 1) if m_lines else 0
                render_pdf_preview(
                    self._renderer, raw, item_data, req_id=self._renderer.next_request_id(), page_index=first_page
                )
                return
            self._renderer.render_bytes(
                raw,
                ext,
                item_data,
                highlight_pattern=pattern,
                binary_message=f"📦 İkili ZIP Üyesi\n\n{item.member_name}\nBoyut: {item.size_display}",
            )
            return

        if not os.path.isfile(item.full_path):
            self._renderer.cancel_active()
            self._show_message("⚠️ Dosya disk üzerinde bulunamadı.")
            return

        if ext == ".pdf":
            from ib_ui.viewers.ib_pdf_preview_helper import render_pdf_preview
            m_lines = getattr(item, "match_lines", None) or []
            first_page = max(0, int(m_lines[0].line_no) - 1) if m_lines else 0
            render_pdf_preview(
                self._renderer,
                item.full_path,
                item_data,
                req_id=self._renderer.next_request_id(),
                page_index=first_page,
            )
            return

        self._renderer.render_file(
            item.full_path,
            item_data,
            ext_override=ext,
            highlight_pattern=pattern,
            allow_text_sniff=True,
            binary_message=f"📄 {item.file_type}\n\n{item.name}\nBoyut: {item.size_display}\nTarih: {item.date_display}",
        )
