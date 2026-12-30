"""Word (.docx) okuyucu için biçimli CF_HTML kopyalama, HTML/Markdown dışa aktarma ve yazdırma Mixin'i."""

import html
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional, Tuple
import uuid
import webbrowser
import customtkinter as ctk

from ib_core.ib_docx_export import (
    docx_rich_to_html_fragment,
    export_docx_to_html_file,
    export_docx_to_markdown_file,
    print_docx_via_word_com,
)
from ib_core.ib_safety_utils import get_session_preview_dir
from ib_core.ib_word_com_compare import is_microsoft_word_installed
from ib_ui.viewers.ib_rich_clipboard import _adapt_color_for_white_bg, copy_rich_html_to_clipboard


def _build_span_css(
    tb,
    tag_set: set,
    link_urls: Dict[str, str],
    orig_pt_map: Optional[Dict[str, float]] = None,
) -> Tuple[str, str, str]:
    """Aktif Tkinter Text etiketlerinden inline CSS stili, sup/sub etiketi ve bağlantı URL'si üretir."""
    styles: List[str] = []
    vert = ""
    href = ""
    rr_tags = sorted(t for t in tag_set if str(t).startswith(("rr_", "rich_")))
    for tag in rr_tags:
        try:
            font_val = tb.tag_cget(tag, "font")
            fg_val = str(tb.tag_cget(tag, "foreground") or "").strip()
            bg_val = str(tb.tag_cget(tag, "background") or "").strip()
            off_val = str(tb.tag_cget(tag, "offset") or "").strip()
        except tk.TclError:
            continue
        if font_val:
            try:
                font_parts = list(tb.tk.splitlist(font_val))
                fam = font_parts[0] if len(font_parts) > 0 else ""
                sz = font_parts[1] if len(font_parts) > 1 else ""
                rest = font_parts[2:]
                if fam:
                    styles.append(f"font-family:'{html.escape(str(fam))}',sans-serif")
                orig_pt = orig_pt_map.get(tag) if orig_pt_map else None
                if orig_pt is not None and float(orig_pt) > 0:
                    styles.append(f"font-size:{float(orig_pt):g}pt")
                elif sz:
                    styles.append(f"font-size:{abs(int(float(sz)))}pt")
                style_toks = " ".join(str(x).lower() for x in rest)
                if "bold" in style_toks:
                    styles.append("font-weight:700")
                if "italic" in style_toks:
                    styles.append("font-style:italic")
                decor = []
                if "underline" in style_toks:
                    decor.append("underline")
                if "overstrike" in style_toks:
                    decor.append("line-through")
                if decor:
                    styles.append(f"text-decoration:{' '.join(decor)}")
            except Exception:
                pass
        adapted_fg = _adapt_color_for_white_bg(fg_val, tb) if fg_val else ""
        if adapted_fg:
            styles.append(f"color:{adapted_fg}")
        if bg_val and bg_val.lower() not in ("#ffffff", "white", "#12161e", "#f7efd9"):
            styles.append(f"background-color:{html.escape(bg_val)}")
        if off_val:
            try:
                off_num = int(float(off_val))
                if off_num > 0:
                    vert = "sup"
                elif off_num < 0:
                    vert = "sub"
            except ValueError:
                pass
    for tag in sorted(tag_set):
        if tag in link_urls:
            cand = str(link_urls[tag] or "").strip()
            if cand.lower().startswith(("http://", "https://", "mailto:")):
                href = cand
                break
    return ";".join(styles), vert, href


def _tk_selection_to_html_and_plain(
    text_widget,
    start_idx: str,
    end_idx: str,
    link_tag_urls: Optional[Dict[str, str]] = None,
    run_tag_orig_pt: Optional[Dict[str, float]] = None,
) -> Tuple[str, str]:
    """Tk Text üzerindeki seçili aralığı Word/Outlook uyumlu HTML parçasına ve düz metne dönüştürür."""
    tb = getattr(text_widget, "_textbox", text_widget)
    link_map = dict(link_tag_urls or {})
    orig_pt_map = dict(run_tag_orig_pt or {})
    active_tags = set(tb.tag_names(start_idx))
    dumped = tb.dump(start_idx, end_idx, text=True, tag=True)

    paragraphs_html: List[str] = []
    cur_spans: List[str] = []
    cur_align = "left"
    plain_parts: List[str] = []

    def _flush_para() -> None:
        inner = "".join(cur_spans) or "&nbsp;"
        align_css = f"text-align:{cur_align};" if cur_align in ("center", "right") else ""
        paragraphs_html.append(f'<p style="{align_css}margin:0 0 6pt 0;">{inner}</p>')
        cur_spans.clear()

    for key, val, _pos in dumped:
        if key == "tagon":
            active_tags.add(val)
            if str(val).startswith("rp_"):
                try:
                    j = str(tb.tag_cget(val, "justify") or "left").lower()
                    if j in ("left", "center", "right"):
                        cur_align = j
                except tk.TclError:
                    pass
        elif key == "tagoff":
            active_tags.discard(val)
        elif key == "text" and val:
            plain_parts.append(val)
            css, vert, href = _build_span_css(tb, active_tags, link_map, orig_pt_map=orig_pt_map)
            lines = val.split("\n")
            for idx, seg in enumerate(lines):
                if seg:
                    esc = html.escape(seg)
                    node = f'<span style="{css}">{esc}</span>' if css else esc
                    if vert in ("sup", "sub"):
                        node = f"<{vert}>{node}</{vert}>"
                    if href:
                        node = f'<a href="{html.escape(href)}">{node}</a>'
                    cur_spans.append(node)
                if idx < len(lines) - 1:
                    _flush_para()
    if cur_spans or not paragraphs_html:
        _flush_para()
    return "\n".join(paragraphs_html), "".join(plain_parts)


class DocxExportMixin:
    """DocxViewerDialog için CF_HTML biçimli kopyalama, HTML/MD dışa aktarma ve yazdırma işlemleri sağlar."""

    def _build_docx_export_controls(self, toolbar) -> None:
        """Üst araç çubuğuna Dışa Aktar ve Yazdır açılır menü düğmesini ekler."""
        self.export_menu_btn = ctk.CTkButton(
            toolbar,
            text="📤 ▾",
            width=54,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self._open_export_menu,
        )
        self.export_menu_btn.pack(side="right", padx=3, pady=7)

    def _open_export_menu(self) -> None:
        """Biçimli kopyala, HTML/Markdown dışa aktarma ve yazdırma seçeneklerini MenuBuilder ile açar."""
        btn = getattr(self, "export_menu_btn", None)
        if btn is None:
            return
        from ib_core.ib_menu_catalog_viewers import register_docx_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_docx_viewer_catalog(mgr.catalog)
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "docx_viewer", "export_ctx", theme_dict=get_theme()
        )
        if menu is None:
            return
        try:
            x_root = btn.winfo_rootx()
            y_root = btn.winfo_rooty() + btn.winfo_height() + 2
            menu.tk_popup(x_root, y_root)
        finally:
            menu.grab_release()

    def _bind_docx_export_shortcuts(self) -> None:
        """Biçimli kopyala (Ctrl+Shift+C) ve Yazdır (Ctrl+P) kısayollarını ShortcutGuard ile pencereye bağlar."""
        mgr = self._get_menu_manager()
        mgr.bind_guarded(self, ("<Control-Shift-c>", "<Control-Shift-C>"), "docx.edit.copy_rich", self.copy_rich_html)
        mgr.bind_guarded(self, ("<Control-p>", "<Control-P>"), "docx.file.print", self.print_document)

    def _default_export_stem(self) -> str:
        """Dışa aktarma kayıt penceresi için dosya uzantısız güvenli temel adı döndürür."""
        base = os.path.basename(getattr(self, "file_path", "") or "belge.docx")
        stem = os.path.splitext(base)[0].strip()
        return stem or "belge"

    def copy_rich_html(self, _event=None) -> str:
        """Seçili alanı veya tüm belgeyi Word/Outlook uyumlu CF_HTML biçiminde panoya kopyalar."""
        doc_text = getattr(self, "doc_text", None)
        sel_ranges = ()
        if doc_text is not None:
            try:
                sel_ranges = doc_text.tag_ranges("sel")
            except tk.TclError:
                sel_ranges = ()

        if sel_ranges:
            renderer = getattr(self, "_rich_renderer", None)
            link_urls = getattr(renderer, "_link_tag_urls", None)
            orig_pt_map = getattr(renderer, "_run_tag_orig_pt", None)
            frag_html, plain_txt = _tk_selection_to_html_and_plain(
                doc_text,
                str(sel_ranges[0]),
                str(sel_ranges[1]),
                link_tag_urls=link_urls,
                run_tag_orig_pt=orig_pt_map,
            )
            ok_msg = "✨ Seçili alan biçimli (HTML) olarak panoya kopyalandı."
        else:
            doc = getattr(self, "_doc", None)
            frag_html = docx_rich_to_html_fragment(doc, docx_path=getattr(self, "file_path", ""), embed_images=False)
            plain_txt = getattr(self, "full_text", "") or (doc_text.get("1.0", "end-1c") if doc_text is not None else "")
            ok_msg = "✨ Tüm belge biçimli (HTML) olarak panoya kopyalandı."

        ok, err = copy_rich_html_to_clipboard(frag_html, plain_txt, tk_widget=self)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=ok_msg if ok else f"📋 Düz metin panoya kopyalandı (HTML uyarısı: {err[:60]})")
        return "break"

    def export_document_as_html(self, dest_path: Optional[str] = None) -> str:
        """Belgeyi tüm stilleri ve görselleri gömülü tek HTML dosyasına aktarır."""
        doc = getattr(self, "_doc", None)
        if doc is None or getattr(doc, "error", ""):
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="HTML Olarak Dışa Aktar",
                defaultextension=".html",
                initialfile=f"{self._default_export_stem()}.html",
                filetypes=[("HTML Dosyası", "*.html"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_docx_to_html_file(
                doc, chosen, title=self._default_export_stem(), docx_path=getattr(self, "file_path", "")
            )
        except OSError as exc:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ HTML kaydedilemedi: {exc}")
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"🌐 HTML olarak dışa aktarıldı: {os.path.basename(saved)}")
        return saved

    def export_document_as_markdown(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Belgeyi Markdown (.md) olarak kaydeder; istenirse Markdown Önizleyici'de açar."""
        doc = getattr(self, "_doc", None)
        if doc is None or getattr(doc, "error", ""):
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Markdown Olarak Dışa Aktar",
                defaultextension=".md",
                initialfile=f"{self._default_export_stem()}.md",
                filetypes=[("Markdown Dosyası", "*.md"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_docx_to_markdown_file(doc, chosen)
        except OSError as exc:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ Markdown kaydedilemedi: {exc}")
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"📝 Markdown olarak dışa aktarıldı: {os.path.basename(saved)}")
        if interactive and ask_preview:
            open_now = messagebox.askyesno(
                "Markdown Önizleme",
                f"Dosya kaydedildi:\n{saved}\n\nUygulama içi Markdown Önizleyici'de açmak ister misiniz?",
                parent=self,
            )
            if open_now:
                self.open_markdown_preview(saved)
        return saved

    def open_markdown_preview(self, md_path: str) -> None:
        """Kaydedilen .md dosyasını uygulamanın salt-okunur MarkdownViewerDialog penceresinde açar."""
        if not md_path or not os.path.isfile(md_path):
            return
        from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

        MarkdownViewerDialog(self, md_path, {"name": os.path.basename(md_path)}, read_only=True)

    def export_document_as_udf(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Açık Word belgesini imzasız UDF (.udf) dosyasına dönüştürür; istenirse UDF Okuyucu'da açar."""
        from ib_core.ib_docx_to_udf import convert_docx_to_udf_file

        doc = getattr(self, "_doc", None)
        if doc is None or getattr(doc, "error", ""):
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="UDF (.udf) Olarak Dışa Aktar",
                defaultextension=".udf",
                initialfile=f"{self._default_export_stem()}.udf",
                filetypes=[("UDF Belgesi", "*.udf"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = convert_docx_to_udf_file(getattr(self, "file_path", ""), chosen, rich_doc=doc)
        except Exception as exc:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ UDF kaydedilemedi: {exc}")
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"⚖️ UDF (.udf) olarak dışa aktarıldı: {os.path.basename(saved)}")
        if interactive and ask_preview:
            open_now = messagebox.askyesno(
                "UDF Önizleme",
                f"Dosya imzasız UDF (.udf) olarak kaydedildi:\n{saved}\n\n"
                "Uygulama içi UDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            )
            if open_now:
                self.open_udf_preview(saved)
        return saved

    def export_document_as_pdf(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Açık Word belgesini MS Word gerekmeden yüksek sadakatli aranabilir A4 PDF olarak kaydeder."""
        from ib_core.ib_doc_pdf_export import export_docx_to_pdf_file

        doc = getattr(self, "_doc", None)
        if doc is None or getattr(doc, "error", ""):
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="PDF Olarak Dışa Aktar",
                defaultextension=".pdf",
                initialfile=f"{self._default_export_stem()}.pdf",
                filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        ok, page_count, err = export_docx_to_pdf_file(
            getattr(self, "file_path", ""), chosen, rich_doc=doc, title=self._default_export_stem()
        )
        if not ok:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ PDF kaydedilemedi: {err}")
            messagebox.showerror("PDF Oluşturma Hatası", err or "Word belgesi PDF'e dönüştürülemedi.", parent=self)
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"📕 PDF olarak dışa aktarıldı ({page_count} sayfa): {os.path.basename(chosen)}")
        if interactive and ask_preview:
            if messagebox.askyesno(
                "PDF Oluşturuldu",
                f"Aranabilir PDF başarıyla oluşturuldu ({page_count} sayfa):\n{chosen}\n\n"
                "PDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

                PdfViewerDialog(self, chosen, {"name": os.path.basename(chosen), "full_path": chosen})
        return os.path.abspath(chosen)

    def open_udf_preview(self, udf_path: str) -> None:
        """Kaydedilen .udf dosyasını uygulamanın salt-okunur UdfViewerDialog penceresinde açar."""
        if not udf_path or not os.path.isfile(udf_path):
            return
        from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog

        UdfViewerDialog(self, udf_path, {"name": os.path.basename(udf_path), "full_path": udf_path})

    def print_document(self, _event=None, mode: Optional[str] = None) -> str:
        """Microsoft Word COM veya tarayıcıda yazdırılabilir A4 HTML üzerinden belgeyi yazdırır."""
        doc = getattr(self, "_doc", None)
        if doc is None or getattr(doc, "error", ""):
            return "break"
        chosen_mode = mode
        has_disk_docx = bool(getattr(self, "file_path", "") and os.path.isfile(self.file_path))
        if chosen_mode is None:
            if has_disk_docx and is_microsoft_word_installed():
                ans = messagebox.askyesnocancel(
                    "Belgeyi Yazdır",
                    "Yazdırma yöntemini seçin:\n\n"
                    "• Evet: Microsoft Word ile doğrudan yazdır\n"
                    "• Hayır: Tarayıcıda yazdırılabilir A4 HTML olarak aç",
                    parent=self,
                )
                if ans is None:
                    return "break"
                chosen_mode = "word" if ans else "browser"
            else:
                chosen_mode = "browser"

        if chosen_mode == "word":
            ok, msg = print_docx_via_word_com(self.file_path)
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"🖨️ {msg}" if ok else f"⚠️ {msg}")
            return "break"

        tmp_html = os.path.join(get_session_preview_dir(), f"docx_print_{uuid.uuid4().hex[:8]}.html")
        export_docx_to_html_file(
            doc, tmp_html, title=self._default_export_stem(), docx_path=getattr(self, "file_path", ""), auto_print=True
        )
        webbrowser.open(Path(tmp_html).as_uri())
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text="🖨️ Yazdırılabilir A4 önizleme tarayıcıda açıldı.")
        return "break"
