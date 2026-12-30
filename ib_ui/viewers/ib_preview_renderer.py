"""Ana ekran, Güncellenen Dosyalar ve Gelişmiş Arama ön izleme panelleri için ortak içerik çizim motoru."""

import io
import os
import threading
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_parser import DOCX_EXTS
from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_core.ib_pdf_engine import PDF_EXTS
from ib_core.ib_udf_parser import UDF_EXTS
from ib_core.ib_mtp_service import IMAGE_EXTS, MTPService, TEXT_EXTS
from ib_core.ib_src_content import decode_text_bytes, is_binary_bytes
from ib_editor.ib_syntax_highlighter import (
    highlight_python_syntax,
    insert_python_color_swatches,
    setup_python_syntax_tags,
)
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_rich_renderer import DocxRichRenderer, PAPER_BG, PAPER_FG
from ib_ui.viewers.ib_image_preview_helper import render_image_preview
from ib_ui.viewers.ib_json_code_mixin import highlight_json_syntax_range, setup_json_syntax_tags
from ib_ui.viewers.ib_json_engine import JSON_FILE_EXTENSIONS, format_json_text
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_pdf_preview_helper import render_pdf_preview
from ib_ui.viewers.ib_udf_preview_helper import render_udf_preview
from ib_ui.viewers.ib_preview_helpers import (
    ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES,
    PREVIEW_DOCX_MAX_ELEMENTS,
    PREVIEW_DOCX_MAX_IMAGES,
    PREVIEW_UDF_MAX_CHARS,
    SEARCH_TEXT_PREVIEW_BYTES,
    ZIP_PREVIEW_EXTS,
    ZIP_PREVIEW_MAX_ENTRIES,
    apply_pattern_highlight_to_text_widget,
    format_zip_summary_note,
    inspect_zip_archive,
)


class PreviewContentRenderer:
    """Tüm ön izleme pencereleri için Word, JSON, Python, Markdown, Görsel, ZIP ve Metin çizimini merkezileştirir."""

    def __init__(
        self,
        owner,
        container,
        get_width_fn=None,
        on_before_render=None,
        require_mapped=False,
        text_bg=None,
        text_fg=None,
        image_bg="#1a1d24",
        is_wide_fn=None,
    ):
        """Ortak içerik çiziciyi sahip widget, hedef kapsayıcı ve isteğe bağlı başlık/tema kancalarıyla başlatır."""
        self.owner = owner
        self.container = container
        self._get_width_fn = get_width_fn
        self._on_before_render = on_before_render
        self._require_mapped = bool(require_mapped)
        self._is_wide_fn = is_wide_fn
        self._text_bg = text_bg
        self._text_fg = text_fg
        self._image_bg = image_bg or "#1a1d24"
        self._req_id = 0
        self.photo_ref = None
        self.docx_photo_refs = []
        self.docx_rich_renderer = None
        self.docx_preview_text = None
        self.udf_preview_text = None
        self.udf_photo_refs = []
        self._html_preview_host = None
        self._html_preview_engine = None

    def _is_wide(self) -> bool:
        """Ön izleme panelinin geniş modda olup olmadığını döndürür."""
        return bool(callable(self._is_wide_fn) and self._is_wide_fn())

    def next_request_id(self):
        """Eşzamanlı arka plan ön izleme yarışlarını önlemek için yeni bir istek kimliği üretir."""
        self._req_id += 1
        return self._req_id

    def apply_theme(self, theme_dict):
        """Metin ve görsel kutusu zemin renklerini aktif tema sözlüğüyle günceller."""
        if not isinstance(theme_dict, dict):
            return
        if theme_dict.get("bg_code"):
            self._text_bg = theme_dict["bg_code"]
            self._image_bg = theme_dict["bg_code"]
        if theme_dict.get("text_primary"):
            self._text_fg = theme_dict["text_primary"]

    def is_active(self, req_id=None):
        """İsteğin hâlâ güncel olduğunu ve sahip/kapsayıcı bileşenlerin ekranda geçerli kaldığını denetler."""
        if req_id is not None and req_id != self._req_id:
            return False
        try:
            if not self.owner.winfo_exists() or not self.container.winfo_exists():
                return False
            if self._require_mapped and not self.owner.winfo_ismapped():
                return False
        except tk.TclError:
            return False
        return True

    def cancel_active(self):
        """Devam eden arka plan çizimlerini geçersiz kılar ve tutulan görsel/renderer referanslarını temizler."""
        self._req_id += 1
        if self.docx_rich_renderer is not None:
            self.docx_rich_renderer.cancel()
            self.docx_rich_renderer = None
        self.docx_preview_text = self.udf_preview_text = self._pdf_preview_state = self._image_preview_state = None
        self.photo_ref = None
        self.docx_photo_refs = []
        self.udf_photo_refs = []
        from ib_ui.viewers.ib_html_preview_helper import cleanup_html_preview_state
        cleanup_html_preview_state(self)

    def clear_container(self):
        """Aktif zengin çizimi iptal edip içerik kapsayıcısındaki tüm alt widget'ları yok eder."""
        if self.docx_rich_renderer is not None:
            self.docx_rich_renderer.cancel()
            self.docx_rich_renderer = None
        self.docx_preview_text = self.udf_preview_text = self._pdf_preview_state = self._image_preview_state = None
        self.photo_ref = None
        self.docx_photo_refs = []
        self.udf_photo_refs = []
        from ib_ui.viewers.ib_html_preview_helper import cleanup_html_preview_state
        cleanup_html_preview_state(self)
        try:
            for child in self.container.winfo_children():
                child.destroy()
        except tk.TclError:
            pass

    def _logical_width(self):
        """İçerik genişliği hesaplamalarında kullanılacak güncel mantıksal genişliği döndürür."""
        if callable(self._get_width_fn):
            try:
                w = int(self._get_width_fn() or 0)
                if w > 0:
                    return w
            except (TypeError, ValueError):
                pass
        try:
            w = int(self.container.winfo_width() or 0)
            if w > 40:
                return w
        except tk.TclError:
            pass
        return 320

    def _prepare_header(self, item_data, extra_note=None, fetch_callback=None, full_view_callback=None):
        """Ana panel bilgi kartını çağırır veya gömülü modda içerik alanını temizleyip kompakt bilgi şeridi gösterir."""
        if callable(self._on_before_render):
            self._on_before_render(
                item_data,
                extra_note=extra_note,
                fetch_callback=fetch_callback,
                full_view_callback=full_view_callback,
            )
            return
        self.clear_container()
        if extra_note:
            ctk.CTkLabel(
                self.container,
                text=str(extra_note),
                anchor="w",
                justify="left",
                wraplength=max(180, self._logical_width() - 28),
                text_color="#90a4ae",
                font=ctk.CTkFont(size=11),
            ).pack(fill="x", padx=8, pady=(6, 2))

    def show_message(self, msg):
        """Kapsayıcı içinde ortalanmış sade bilgilendirme veya hata mesajı gösterir."""
        self.clear_container()
        ctk.CTkLabel(
            self.container,
            text=msg,
            wraplength=max(180, self._logical_width() - 40),
            text_color="#8a94a6",
            font=ctk.CTkFont(size=12),
            justify="center",
        ).pack(expand=True, padx=12, pady=12)

    def _create_textbox(self, font_family):
        """Metin, kod, Markdown ve ZIP listeleri için ortak stil ayarlı salt-okunur CTkTextbox oluşturur."""
        kw = {
            "font": ctk.CTkFont(family=font_family, size=11),
            "wrap": "word",
        }
        if self._text_bg:
            kw["fg_color"] = self._text_bg
        if self._text_fg:
            kw["text_color"] = self._text_fg
        box = ctk.CTkTextbox(self.container, **kw)
        box.pack(fill="both", expand=True, padx=2, pady=(4, 2))
        return box

    def render_text_content(
        self,
        snippet,
        ext,
        item_data,
        base_dir=None,
        highlight_pattern=None,
        full_view_callback=None,
        is_truncated=False,
    ):
        """Metin, Python, Markdown veya JSON içeriğini tek ortak akışla renklendirip isteğe bağlı arama vurgusu uygular."""
        norm_ext = str(ext or "").lower()
        is_py = norm_ext in (".py", ".pyw")
        is_md = norm_ext in (".md", ".markdown")
        is_json = norm_ext in JSON_FILE_EXTENSIONS

        self._prepare_header(item_data, full_view_callback=full_view_callback)

        if is_json and snippet and not is_truncated:
            pretty_preview, pretty_err = format_json_text(snippet, indent=2)
            if pretty_err is None and pretty_preview:
                snippet = pretty_preview

        box = self._create_textbox("Segoe UI" if is_md else "Consolas")
        if is_md and snippet:
            render_markdown_to_text(
                box,
                snippet,
                base_dir=base_dir,
                img_max_w=max(180, self._logical_width() - 60),
            )
        else:
            box.insert("1.0", snippet or "(Boş dosya)")
            if is_py and snippet:
                setup_python_syntax_tags(box)
                highlight_python_syntax(box, highlight_context_vars=False)
                insert_python_color_swatches(box)
            elif is_json and snippet:
                setup_json_syntax_tags(box)
                highlight_json_syntax_range(box)

        if highlight_pattern is not None:
            apply_pattern_highlight_to_text_widget(box, highlight_pattern, tag_name="search_hit", is_light_bg=False)
        box.configure(state="disabled")

    def render_text_file(
        self,
        file_path,
        item_data,
        ext=None,
        highlight_pattern=None,
        full_view_callback=None,
    ):
        """Yerel diskteki metin, kod, Markdown veya JSON dosyasını güvenli sınırla okuyup ön izleme olarak çizer."""
        norm_ext = (ext or os.path.splitext(file_path)[1]).lower()
        is_md = norm_ext in (".md", ".markdown")
        is_json = norm_ext in JSON_FILE_EXTENSIONS
        if highlight_pattern is not None:
            read_limit = SEARCH_TEXT_PREVIEW_BYTES
        elif is_md or is_json:
            read_limit = 32768
        else:
            read_limit = 32768 if self._is_wide() else 4096

        file_size = 0
        try:
            file_size = os.path.getsize(file_path)
            with open(file_path, "rb") as fh:
                raw = fh.read(read_limit)
            # dosya read_limit (32K) sınırından kesildiyse sondaki yarım kalmış UTF-8 karakterini temizler
            if file_size > read_limit and raw:
                try:
                    raw.decode("utf-8")
                except UnicodeDecodeError as ude:
                    if ude.reason == "unexpected end of data" and ude.start >= len(raw) - 3:
                        raw = raw[:ude.start]
            snippet, _enc = decode_text_bytes(raw)
        except OSError as exc:
            snippet = f"Dosya okunamadı: {exc}"

        self.render_text_content(
            snippet,
            norm_ext,
            item_data,
            base_dir=os.path.dirname(file_path),
            highlight_pattern=highlight_pattern,
            full_view_callback=full_view_callback,
            is_truncated=(file_size > read_limit),
        )

    def render_docx(
        self,
        source,
        item_data,
        highlight_pattern=None,
        full_view_callback=None,
        req_id=None,
    ):
        """Word (.docx) dosya yolunu veya ham baytlarını boyutuna göre senkron veya arka planda zengin beyaz kağıt çizer."""
        active_req_id = self._req_id if req_id is None else req_id
        if isinstance(source, str):
            try:
                file_size = os.path.getsize(source)
            except OSError:
                file_size = 0
        elif isinstance(source, (bytes, bytearray)):
            file_size = len(source)
        else:
            file_size = 0

        if file_size > ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES:
            self._prepare_header(
                item_data,
                extra_note="⏳ Word belgesi ön izleniyor...",
                full_view_callback=full_view_callback,
            )

            def _worker():
                rich_doc = parse_docx_rich_document(
                    source,
                    include_media=True,
                    max_elements=PREVIEW_DOCX_MAX_ELEMENTS,
                )
                safe_after(
                    self.owner,
                    0,
                    self._display_rich_docx,
                    rich_doc,
                    source,
                    item_data,
                    active_req_id,
                    highlight_pattern,
                    full_view_callback,
                )

            threading.Thread(target=_worker, daemon=True).start()
            return

        rich_doc = parse_docx_rich_document(
            source,
            include_media=True,
            max_elements=PREVIEW_DOCX_MAX_ELEMENTS,
        )
        self._display_rich_docx(
            rich_doc,
            source,
            item_data,
            active_req_id,
            highlight_pattern=highlight_pattern,
            full_view_callback=full_view_callback,
        )

    def _display_rich_docx(
        self,
        doc,
        source,
        item_data,
        req_id,
        highlight_pattern=None,
        full_view_callback=None,
    ):
        """Ayrıştırılmış zengin Word belgesini beyaz kağıt zeminde çizer ve varsa arama terimini vurgular."""
        if not self.is_active(req_id):
            return
        if doc.error:
            self._prepare_header(
                item_data,
                extra_note=f"⚠️ {doc.error}",
                full_view_callback=full_view_callback,
            )
            return

        m = doc.metadata
        meta_note = (
            f"📝 {m.words:,} kelime  •  ¶ {m.paragraph_count}  •  "
            f"▦ {m.table_count} tablo  •  🖼️ {m.media_count} görsel"
        )
        self._prepare_header(item_data, extra_note=meta_note, full_view_callback=full_view_callback)

        paper_wrap = tk.Frame(self.container, bg="#2b303a", padx=4, pady=4)
        paper_wrap.pack(fill="both", expand=True, padx=2, pady=(4, 2))
        scroll_y = ttk.Scrollbar(paper_wrap)
        scroll_y.pack(side="right", fill="y")

        font_sz = 11 if self._is_wide() else 10
        txt = tk.Text(
            paper_wrap,
            bg=PAPER_BG,
            fg=PAPER_FG,
            insertbackground=PAPER_FG,
            font=("Segoe UI", font_sz),
            wrap="word",
            relief="flat",
            padx=12,
            pady=10,
            selectbackground="#bfdbfe",
            selectforeground=PAPER_FG,
            yscrollcommand=scroll_y.set,
        )
        txt.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=txt.yview)
        self.docx_preview_text = txt

        def _on_docx_done():
            if highlight_pattern is None or not self.is_active(req_id):
                return
            try:
                txt.configure(state="normal")
                apply_pattern_highlight_to_text_widget(
                    txt,
                    highlight_pattern,
                    tag_name="search_match",
                    is_light_bg=True,
                )
                txt.configure(state="disabled")
            except tk.TclError:
                pass

        renderer = DocxRichRenderer(self.owner, txt, docx_path=source)
        self.docx_rich_renderer = renderer
        renderer.render(
            doc,
            font_size=font_sz,
            max_img_w=max(160, self._logical_width() - 54),
            max_elements=PREVIEW_DOCX_MAX_ELEMENTS,
            max_images=PREVIEW_DOCX_MAX_IMAGES,
            compact=True,
            on_done=_on_docx_done,
        )
        self.docx_photo_refs = renderer.photo_refs

    def render_udf(self, source, item_data, highlight_pattern=None, full_view_callback=None, req_id=None):
        """UDF (.udf) belgesini ortak zengin UDF Okuyucu motoruyla ön izleme panelinde çizer."""
        render_udf_preview(
            self,
            source,
            item_data,
            highlight_pattern=highlight_pattern,
            full_view_callback=full_view_callback,
            req_id=req_id,
        )

    def render_pdf(self, source, item_data, full_view_callback=None, req_id=None, page_index=0):
        """PDF dosyasını veya ham baytlarını ortak yardımcı üzerinden ön izleme olarak çizer."""
        render_pdf_preview(self, source, item_data, full_view_callback=full_view_callback, req_id=req_id, page_index=page_index)

    def render_zip_preview(self, source, item_data, highlight_pattern=None, req_id=None):
        """ZIP arşivinin klasör/dosya yapısını ve sıkıştırma özetini çıkarmadan ön izleme paneline çizer."""
        if req_id is not None and not self.is_active(req_id):
            return
        info = inspect_zip_archive(source, max_entries=ZIP_PREVIEW_MAX_ENTRIES)
        if info["error"]:
            self._prepare_header(item_data, extra_note=f"⚠️ {info['error']}")
            return

        self._prepare_header(item_data, extra_note=format_zip_summary_note(info))
        box = self._create_textbox("Consolas")
        tb = getattr(box, "_textbox", box)
        tb.tag_configure("zip_dir", foreground="#64b5f6")
        tb.tag_configure("zip_file", foreground="#e6edf3")
        tb.tag_configure("zip_size", foreground="#90a4ae")
        tb.tag_configure("zip_enc", foreground="#fbbf24")
        tb.tag_configure("zip_note", foreground="#8a94a6")

        entries = info["entries"]
        if not entries:
            box.insert("end", "(Boş ZIP arşivi)\n", "zip_note")
        else:
            for ent in entries:
                norm_name = ent["name"].rstrip("/")
                depth = norm_name.count("/")
                indent = "  " * min(depth, 8)
                base_name = norm_name.rsplit("/", 1)[-1]
                if ent["is_dir"]:
                    box.insert("end", f"{indent}📁 {base_name}/\n", "zip_dir")
                else:
                    ext = os.path.splitext(base_name)[1].lower()
                    icon = MTPService.get_file_icon(ext)
                    sz_txt = MTPService.format_file_size(ent["size"])
                    box.insert("end", f"{indent}{icon} {base_name}", "zip_file")
                    if ent["encrypted"]:
                        box.insert("end", " 🔒", "zip_enc")
                    box.insert("end", f"  ({sz_txt})\n", "zip_size")

            if info["truncated_count"] > 0:
                box.insert(
                    "end",
                    f"\n⋯ +{info['truncated_count']:,} öğe daha var (ilk {ZIP_PREVIEW_MAX_ENTRIES} gösteriliyor) ⋯\n",
                    "zip_note",
                )

        if highlight_pattern is not None:
            apply_pattern_highlight_to_text_widget(box, highlight_pattern, tag_name="search_hit", is_light_bg=False)
        box.configure(state="disabled")

    def render_image_source(self, source, item_data, req_id=None, page_index=0):
        """Yerel görsel yolunu veya bellek baytlarını ortak yardımcı üzerinden ön izleme olarak çizer."""
        render_image_preview(self, source, item_data, req_id=req_id, page_index=page_index)

    def render_bytes(
        self,
        raw_bytes,
        ext,
        item_data,
        highlight_pattern=None,
        binary_message=None,
        req_id=None,
    ):
        """Bellek içi ham baytları (ör. ZIP arşivi üyesi) uzantısına göre ilgili ortak ön izleyiciye yönlendirir."""
        active_req_id = self.next_request_id() if req_id is None else req_id
        norm_ext = str(ext or "").lower()
        if norm_ext in IMAGE_EXTS:
            self.render_image_source(raw_bytes, item_data, req_id=active_req_id)
            return
        if norm_ext in DOCX_EXTS:
            self.render_docx(raw_bytes, item_data, highlight_pattern=highlight_pattern, req_id=active_req_id)
            return
        if norm_ext in UDF_EXTS:
            self.render_udf(raw_bytes, item_data, highlight_pattern=highlight_pattern, req_id=active_req_id)
            return
        if norm_ext in PDF_EXTS:
            self.render_pdf(raw_bytes, item_data, req_id=active_req_id)
            return
        if norm_ext in ZIP_PREVIEW_EXTS:
            self.render_zip_preview(raw_bytes, item_data, highlight_pattern=highlight_pattern, req_id=active_req_id)
            return
        if is_binary_bytes(raw_bytes):
            self.show_message(binary_message or f"📦 İkili Dosya\n\n{(item_data or {}).get('name', '')}")
            return
        text, _enc = decode_text_bytes(raw_bytes[:SEARCH_TEXT_PREVIEW_BYTES])
        self.render_text_content(
            text,
            norm_ext,
            item_data,
            highlight_pattern=highlight_pattern,
            is_truncated=(len(raw_bytes) > SEARCH_TEXT_PREVIEW_BYTES),
        )

    def render_file(
        self,
        file_path,
        item_data,
        ext_override=None,
        highlight_pattern=None,
        full_view_callback=None,
        allow_text_sniff=False,
        binary_message=None,
        req_id=None,
    ):
        """Yerel diskteki dosyayı uzantısına göre ortak görsel, Word, ZIP veya metin ön izlemesine yönlendirir."""
        active_req_id = self.next_request_id() if req_id is None else req_id
        norm_ext = (ext_override or os.path.splitext(file_path)[1]).lower()
        if norm_ext in IMAGE_EXTS:
            self.render_image_source(file_path, item_data, req_id=active_req_id)
            return
        if norm_ext in DOCX_EXTS:
            self.render_docx(
                file_path,
                item_data,
                highlight_pattern=highlight_pattern,
                full_view_callback=full_view_callback,
                req_id=active_req_id,
            )
            return
        if norm_ext in UDF_EXTS:
            self.render_udf(
                file_path,
                item_data,
                highlight_pattern=highlight_pattern,
                full_view_callback=full_view_callback,
                req_id=active_req_id,
            )
            return
        if norm_ext in PDF_EXTS:
            self.render_pdf(file_path, item_data, full_view_callback=full_view_callback, req_id=active_req_id)
            return
        if norm_ext in ZIP_PREVIEW_EXTS:
            self.render_zip_preview(file_path, item_data, highlight_pattern=highlight_pattern, req_id=active_req_id)
            return
        if norm_ext in TEXT_EXTS or norm_ext in JSON_FILE_EXTENSIONS or norm_ext in (".py", ".pyw", ".md", ".markdown"):
            self.render_text_file(
                file_path,
                item_data,
                ext=norm_ext,
                highlight_pattern=highlight_pattern,
                full_view_callback=full_view_callback,
            )
            return
        if allow_text_sniff:
            try:
                file_size = os.path.getsize(file_path)
                with open(file_path, "rb") as fh:
                    raw = fh.read(SEARCH_TEXT_PREVIEW_BYTES)
            except OSError as exc:
                self.show_message(f"Dosya okunamadı:\n{exc}")
                return
            if is_binary_bytes(raw):
                self.show_message(binary_message or f"📄 {(item_data or {}).get('name', '')}")
                return
            text, _enc = decode_text_bytes(raw)
            self.render_text_content(
                text,
                norm_ext,
                item_data,
                base_dir=os.path.dirname(file_path),
                highlight_pattern=highlight_pattern,
                full_view_callback=full_view_callback,
                is_truncated=(file_size > SEARCH_TEXT_PREVIEW_BYTES),
            )
            return
        self._prepare_header(item_data)
