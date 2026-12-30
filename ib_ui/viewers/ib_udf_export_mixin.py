"""UDF (.udf) okuyucu için CF_HTML biçimli kopyalama, tablo dışa aktarma (TSV/CSV/MD) ve yazdırma Mixin'i."""

import html
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import List, Optional, Tuple
import uuid
import webbrowser

from ib_core.ib_safety_utils import get_session_preview_dir
from ib_core.ib_udf_export import (
    export_udf_as_docx,
    export_udf_as_markdown,
    export_udf_printable_html,
    export_udf_table_to_csv,
    format_udf_table_as_markdown,
    format_udf_table_as_tsv,
    iter_udf_tables,
    udf_document_to_html_fragment,
)
from ib_core.ib_udf_parser import UdfTable
from ib_core.ib_udf_pdf_export import export_udf_to_pdf
from ib_ui.viewers.ib_rich_clipboard import _adapt_color_for_white_bg, copy_rich_html_to_clipboard
from ib_ui.viewers.ib_udf_justify import strip_justify_spacers


def _build_udf_span_css(tb: tk.Text, tag_set: set) -> str:
    """Aktif UDF Tk Text etiketlerinden inline CSS stili üretir."""
    styles: List[str] = []
    for tag in sorted(t for t in tag_set if str(t).startswith("udf_r_")):
        try:
            font_val = tb.tag_cget(tag, "font")
            fg_val = str(tb.tag_cget(tag, "foreground") or "").strip()
            bg_val = str(tb.tag_cget(tag, "background") or "").strip()
        except tk.TclError:
            continue
        if font_val:
            try:
                parts = list(tb.tk.splitlist(font_val))
                fam = parts[0] if len(parts) > 0 else ""
                sz = parts[1] if len(parts) > 1 else ""
                rest = " ".join(str(x).lower() for x in parts[2:])
                if fam:
                    styles.append(f"font-family:'{html.escape(str(fam))}',sans-serif")
                if sz:
                    styles.append(f"font-size:{abs(int(float(sz)))}pt")
                if "bold" in rest:
                    styles.append("font-weight:700")
                if "italic" in rest:
                    styles.append("font-style:italic")
                if "underline" in rest:
                    styles.append("text-decoration:underline")
            except Exception:
                pass
        if fg_val:
            adapted = _adapt_color_for_white_bg(fg_val, tb)
            if adapted:
                styles.append(f"color:{adapted}")
        if bg_val and bg_val.lower() not in ("#ffffff", "white", "#12161e", "#f4ecd8"):
            styles.append(f"background-color:{html.escape(bg_val)}")
    return ";".join(styles)


def _udf_tk_selection_to_html_and_plain(tb: tk.Text, start_idx: str, end_idx: str) -> Tuple[str, str]:
    """UDF okuyucusundaki seçili aralığı Word/Outlook uyumlu HTML parçasına ve düz metne çevirir."""
    active_tags = set(tb.tag_names(start_idx))
    dumped = tb.dump(start_idx, end_idx, text=True, tag=True)
    paragraphs_html: List[str] = []
    cur_spans: List[str] = []
    cur_align = "left"
    plain_parts: List[str] = []

    def _flush() -> None:
        inner = "".join(cur_spans) or "&nbsp;"
        al_css = f"text-align:{cur_align};" if cur_align in ("center", "right") else ""
        paragraphs_html.append(f'<p style="{al_css}margin:0 0 6pt 0;">{inner}</p>')
        cur_spans.clear()

    for key, val, _pos in dumped:
        if key == "tagon":
            active_tags.add(val)
            if str(val).startswith("udf_p_"):
                try:
                    j = str(tb.tag_cget(val, "justify") or "left").lower()
                    if j in ("left", "center", "right"):
                        cur_align = j
                except tk.TclError:
                    pass
        elif key == "tagoff":
            active_tags.discard(val)
        elif key == "text" and val:
            clean_val = strip_justify_spacers(val)
            plain_parts.append(clean_val)
            css = _build_udf_span_css(tb, active_tags)
            lines = clean_val.split("\n")
            for idx, seg in enumerate(lines):
                if seg:
                    esc = html.escape(seg)
                    cur_spans.append(f'<span style="{css}">{esc}</span>' if css else esc)
                if idx < len(lines) - 1:
                    _flush()
    if cur_spans or not paragraphs_html:
        _flush()
    return "\n".join(paragraphs_html), "".join(plain_parts)


class UdfExportMixin:
    """UdfViewerDialog için CF_HTML biçimli kopyalama, tablo işlemleri ve tarayıcı A4 yazdırma/PDF sağlar."""

    def _active_export_doc(self):
        """KVKK maskeleme önizlemesi açıksa maskeli kopyayı, değilse orijinal belgeyi döndürür."""
        getter = getattr(self, "_get_active_render_document", None)
        if callable(getter):
            return getter()
        return getattr(self, "_doc", None)

    def copy_rich_html(self, _event=None) -> str:
        """Seçili alanı veya tüm UDF belgesini Word/Outlook uyumlu CF_HTML biçiminde panoya kopyalar."""
        tb = getattr(self, "doc_text", None)
        sel_ranges = ()
        if tb is not None:
            try:
                sel_ranges = tb.tag_ranges("sel")
            except tk.TclError:
                sel_ranges = ()

        if sel_ranges:
            frag_html, plain_txt = _udf_tk_selection_to_html_and_plain(tb, str(sel_ranges[0]), str(sel_ranges[1]))
            ok_msg = "✨ Seçili alan biçimli (Word/HTML) olarak panoya kopyalandı."
        else:
            doc = self._active_export_doc()
            frag_html = udf_document_to_html_fragment(doc, embed_images=False)
            plain_txt = getattr(doc, "raw_text", "") or (tb.get("1.0", "end-1c") if tb is not None else "")
            ok_msg = "✨ Tüm UDF belgesi biçimli (Word/HTML) olarak panoya kopyalandı."

        ok, err = copy_rich_html_to_clipboard(frag_html, plain_txt, tk_widget=self)
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=ok_msg if ok else f"📋 Düz metin kopyalandı (HTML uyarısı: {err[:60]})")
        return "break"

    def print_document(self, _event=None, open_browser: bool = True) -> str:
        """A4 @page baskı CSS'li geçici HTML oluşturarak tarayıcı yazdırma/PDF önizlemesinde açar."""
        doc = self._active_export_doc()
        if doc is None:
            return "break"
        stem = os.path.splitext(os.path.basename(getattr(self, "file_path", "") or "udf"))[0] or "udf"
        tmp_html = os.path.join(get_session_preview_dir(), f"udf_print_{uuid.uuid4().hex[:8]}.html")
        export_udf_printable_html(doc, tmp_html, title=stem, auto_print=True)
        self._last_print_html_path = tmp_html
        if open_browser:
            webbrowser.open(Path(tmp_html).as_uri())
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text="🖨️ A4 yazdırma / PDF önizlemesi tarayıcıda açıldı.")
        return "break"

    def export_as_pdf(self, dest_path: str = "", open_after: Optional[bool] = None) -> str:
        """UDF belgesini (veya aktif KVKK maskeli önizlemesini) doğrudan aranabilir A4 PDF olarak kaydeder."""
        doc = self._active_export_doc()
        if doc is None:
            return ""
        stem = os.path.splitext(os.path.basename(getattr(self, "file_path", "") or "udf_belgesi"))[0] or "udf_belgesi"
        is_masked = bool(getattr(self, "_redaction_active", False))
        target = dest_path
        interactive = not target
        if not target:
            suffix = "_maskeli.pdf" if is_masked else ".pdf"
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Doğrudan PDF Olarak Kaydet",
                initialfile=f"{stem}{suffix}",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf")],
            )
        if not target:
            return ""
        ok, page_count, err = export_udf_to_pdf(doc, target, title=f"{stem} (KVKK Maskeli)" if is_masked else stem)
        if not ok:
            messagebox.showerror("PDF Oluşturma Hatası", err, parent=self)
            return ""
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=f"📕 Doğrudan PDF oluşturuldu ({page_count} sayfa): {os.path.basename(target)}")
        should_ask = interactive if open_after is None else bool(open_after)
        if interactive and should_ask:
            if messagebox.askyesno(
                "PDF Oluşturuldu",
                f"Aranabilir PDF başarıyla oluşturuldu ({page_count} sayfa):\n{target}\n\n"
                "Oluşturulan PDF'i şimdi PDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

                PdfViewerDialog(getattr(self, "master", None) or self, target)
        elif open_after is True:
            from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

            PdfViewerDialog(getattr(self, "master", None) or self, target)
        return target

    def _get_udf_table_by_index(self, table_index: int = 1) -> Optional[UdfTable]:
        """Aktif belgedeki 1-tabanlı sıra numarasına sahip UdfTable nesnesini döndürür."""
        tables = iter_udf_tables(self._active_export_doc())
        if not tables or table_index < 1 or table_index > len(tables):
            return None
        return tables[table_index - 1]

    def _copy_udf_table_text(self, payload: str, ok_msg: str) -> bool:
        """Verilen tablo metnini panoya kopyalar ve durum çubuğunu günceller."""
        if not payload:
            return False
        try:
            self.clipboard_clear()
            self.clipboard_append(payload)
            self.update_idletasks()
        except Exception:
            return False
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=ok_msg)
        return True

    def copy_table_as_tsv(self, table_index: int = 1) -> bool:
        """Belirtilen (1-tabanlı) UDF tablosunu Excel'e yapıştırılabilir TSV biçiminde panoya kopyalar."""
        tbl = self._get_udf_table_by_index(table_index)
        if tbl is None:
            return False
        return self._copy_udf_table_text(
            format_udf_table_as_tsv(tbl),
            f"📊 Tablo {table_index} Excel (TSV) olarak panoya kopyalandı.",
        )

    def copy_table_as_markdown(self, table_index: int = 1) -> bool:
        """Belirtilen (1-tabanlı) UDF tablosunu Markdown biçiminde panoya kopyalar."""
        tbl = self._get_udf_table_by_index(table_index)
        if tbl is None:
            return False
        return self._copy_udf_table_text(
            format_udf_table_as_markdown(tbl),
            f"📝 Tablo {table_index} Markdown olarak panoya kopyalandı.",
        )

    def export_table_as_csv(self, table_index: int = 1, dest_path: Optional[str] = None) -> str:
        """Belirtilen (1-tabanlı) UDF tablosunu UTF-8 BOM CSV dosyası olarak kaydeder."""
        tbl = self._get_udf_table_by_index(table_index)
        if tbl is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title=f"Tablo {table_index} - CSV Olarak Kaydet",
                defaultextension=".csv",
                initialfile=f"tablo_{table_index}.csv",
                filetypes=[("CSV Dosyası", "*.csv"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_udf_table_to_csv(tbl, chosen)
        except OSError as exc:
            messagebox.showerror("CSV Kayıt Hatası", str(exc), parent=self)
            return ""
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=f"💾 Tablo {table_index} CSV kaydedildi: {os.path.basename(saved)}")
        return saved

    def export_table_as_markdown_file(self, table_index: int = 1, dest_path: Optional[str] = None) -> str:
        """Belirtilen (1-tabanlı) UDF tablosunu Markdown (.md) dosyası olarak kaydeder."""
        tbl = self._get_udf_table_by_index(table_index)
        if tbl is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title=f"Tablo {table_index} - Markdown Olarak Kaydet",
                defaultextension=".md",
                initialfile=f"tablo_{table_index}.md",
                filetypes=[("Markdown Dosyası", "*.md"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        md_txt = format_udf_table_as_markdown(tbl)
        try:
            out_dir = os.path.dirname(chosen)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            with open(chosen, "w", encoding="utf-8") as fh:
                fh.write(md_txt)
        except OSError as exc:
            messagebox.showerror("Markdown Kayıt Hatası", str(exc), parent=self)
            return ""
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=f"📝 Tablo {table_index} Markdown kaydedildi: {os.path.basename(chosen)}")
        return chosen

    def _show_udf_table_context_menu(self, event, table_index: int) -> None:
        """Sağ tıklanan tablo için MenuBuilder dışa aktarma bağlam menüsünü açar."""
        if event is None or self._get_udf_table_by_index(table_index) is None:
            return
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_viewers import register_udf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_udf_viewer_catalog(mgr.catalog)
        has_sel = bool(self._get_table_cell_selection_text())
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self,
            "udf_viewer",
            "table_ctx",
            event,
            ctx=MenuContext(extra={"table_index": table_index, "has_sel": has_sel}),
            theme_dict=get_theme(),
        )

    def _on_toc_tree_rclick(self, event) -> None:
        """Sol panel Bölümler ağacında bir tablo öğesine sağ tıklandığında tablo menüsünü açar."""
        tree = getattr(self, "toc_tree", None)
        if tree is None:
            return
        iid = tree.identify_row(event.y)
        if not iid:
            return
        t_idx = (getattr(self, "_toc_table_indices", None) or {}).get(iid)
        if not t_idx:
            return
        tree.selection_set(iid)
        self._show_udf_table_context_menu(event, t_idx)

    def export_as_markdown(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Açık UDF belgesini Markdown (.md) olarak kaydeder; istenirse Markdown Önizleyici'de açar."""
        doc = self._active_export_doc()
        if doc is None:
            return ""
        interactive = dest_path is None
        chosen = dest_path
        if not chosen:
            stem = os.path.splitext(os.path.basename(getattr(self, "file_path", "") or "udf"))[0] or "udf"
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Markdown Olarak Dışa Aktar",
                defaultextension=".md",
                initialfile=f"{stem}.md",
                filetypes=[("Markdown Dosyası", "*.md"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_udf_as_markdown(doc, chosen)
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)
            return ""
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=f"📝 Markdown kaydedildi: {os.path.basename(saved)}")
        if interactive and ask_preview:
            if messagebox.askyesno(
                "Markdown Önizleme",
                f"Dosya kaydedildi:\n{saved}\n\nMarkdown Önizleyici'de açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

                MarkdownViewerDialog(self, saved, {"name": os.path.basename(saved)}, read_only=True)
        return saved

    def export_as_docx(self, dest_path: Optional[str] = None, ask_preview: bool = True) -> str:
        """Açık UDF belgesini saf stdlib OOXML ile Word (.docx) dosyası olarak dışa aktarır."""
        doc = self._active_export_doc()
        if doc is None:
            return ""
        interactive = dest_path is None
        stem = os.path.splitext(os.path.basename(getattr(self, "file_path", "") or "udf"))[0] or "udf"
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title="Word (.docx) Olarak Dışa Aktar",
                defaultextension=".docx",
                initialfile=f"{stem}.docx",
                filetypes=[("Word Belgesi", "*.docx"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_udf_as_docx(doc, chosen, title=stem)
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)
            return ""
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text=f"📘 Word (.docx) kaydedildi: {os.path.basename(saved)}")
        if interactive and ask_preview:
            if messagebox.askyesno(
                "Word Önizleme",
                f"Dosya Word (.docx) olarak kaydedildi:\n{saved}\n\nWord Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog

                DocxViewerDialog(self, saved, {"name": os.path.basename(saved), "full_path": saved})
        return saved

    def open_technical_inspector(self):
        """Gelişmiş 4 sekmeli UDF Teknik Denetçi penceresini açar."""
        from ib_ui.viewers.ib_udf_inspector_dialog import UdfInspectorDialog

        dlg = UdfInspectorDialog(self, getattr(self, "file_path", ""), doc=getattr(self, "_doc", None))
        self._last_inspector_dialog = dlg
        return dlg
