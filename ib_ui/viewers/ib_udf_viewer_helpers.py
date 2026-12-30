"""UDF (.udf) okuyucu için çizim, TOC çıkarma, HTML/TXT dışa aktarma ve dosya açma yardımcıları."""

import base64
import html
import io
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageOps, ImageTk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path
from ib_core.ib_udf_parser import UdfDocument, UdfParagraph, UdfTable
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES
from ib_ui.viewers.ib_udf_rich_renderer import render_udf_elements_rich

UDF_FONT_SIZE_SETTING_KEY = "udf_viewer_font_size"
UDF_THEME_SETTING_KEY = "udf_viewer_theme"
UDF_ZOOM_SETTING_KEY = "udf_viewer_zoom_percent"


def _run_style_tag(bold: bool, italic: bool, underline: bool) -> str:
    """Kalın, italik ve altı çizili bayraklarından karşılık gelen Tk tag adını döndürür."""
    if bold and italic and underline:
        return "run_biu"
    if bold and italic:
        return "run_bi"
    if bold and underline:
        return "run_bu"
    if italic and underline:
        return "run_iu"
    if bold:
        return "run_b"
    if italic:
        return "run_i"
    if underline:
        return "run_u"
    return ""


def _configure_udf_tags(tb: tk.Text, font_size: int, palette: dict) -> None:
    """UDF metin alanı için hizalama, biçim, bölüm, tablo ve arama etiketlerini ayarlar."""
    sz = max(7, int(font_size or 11))
    fg = palette["paper_fg"]
    muted = palette["muted_fg"]
    tbl_hdr_bg = palette["tbl_hdr_bg"]
    tbl_hdr_fg = palette["tbl_hdr_fg"]
    tbl_alt_bg = palette["tbl_alt_bg"]
    tbl_border = palette["tbl_border"]

    tb.tag_configure("align_left", justify="left", spacing3=3)
    tb.tag_configure("align_center", justify="center", spacing1=4, spacing3=4)
    tb.tag_configure("align_right", justify="right", spacing3=3)

    tb.tag_configure("run_b", font=("Segoe UI", sz, "bold"), foreground=fg)
    tb.tag_configure("run_i", font=("Segoe UI", sz, "italic"), foreground=fg)
    tb.tag_configure("run_u", font=("Segoe UI", sz, "underline"), foreground=fg)
    tb.tag_configure("run_bi", font=("Segoe UI", sz, "bold italic"), foreground=fg)
    tb.tag_configure("run_bu", font=("Segoe UI", sz, "bold underline"), foreground=fg)
    tb.tag_configure("run_iu", font=("Segoe UI", sz, "italic underline"), foreground=fg)
    tb.tag_configure("run_biu", font=("Segoe UI", sz, "bold italic underline"), foreground=fg)

    tb.tag_configure("section_badge", font=("Segoe UI", max(8, sz - 2), "italic"), foreground=muted, spacing1=4)
    tb.tag_configure("tbl_hdr", font=("Consolas", max(8, sz - 1), "bold"), background=tbl_hdr_bg, foreground=tbl_hdr_fg)
    tb.tag_configure("tbl_row", font=("Consolas", max(8, sz - 1)), foreground=fg)
    tb.tag_configure("tbl_row_alt", font=("Consolas", max(8, sz - 1)), background=tbl_alt_bg, foreground=fg)
    tb.tag_configure("tbl_sep", font=("Consolas", max(8, sz - 1)), foreground=tbl_border)
    tb.tag_configure("err_box", font=("Segoe UI", sz, "bold"), foreground=palette["err_fg"], background=palette["err_bg"])

    tb.tag_configure("search_match", background=palette["search_match_bg"], foreground=palette["search_match_fg"])
    tb.tag_configure("search_active", background=palette["search_active_bg"], foreground=palette["search_active_fg"])
    try:
        tb.tag_raise("search_match")
        tb.tag_raise("search_active")
        tb.tag_raise("sel")
    except tk.TclError:
        pass


def _is_heading_candidate(para: UdfParagraph) -> bool:
    """Paragrafın ortalı veya tamamı kalın kısa bir bölüm başlığı olup olmadığını belirler."""
    text = para.plain_text.strip()
    if not (3 <= len(text) <= 110) or "\n" in text:
        return False
    non_empty = [r for r in para.runs if r.text.strip()]
    if not non_empty:
        return False
    all_bold = all(r.bold for r in non_empty)
    return all_bold or para.alignment == "center"


def _render_udf_table(tb: tk.Text, table: UdfTable) -> None:
    """UdfTable nesnesini hizalı ve kopyalanabilir metin tablosu olarak tk.Text içine yazar."""
    grid = []
    for row in table.rows:
        cells = []
        for cell_paras in row:
            joined = " / ".join(p.plain_text.strip() for p in cell_paras if p.plain_text.strip())
            cells.append(joined.replace("\n", " "))
        grid.append(cells)
    if not grid:
        return

    col_count = max(len(r) for r in grid)
    col_widths = [6] * col_count
    for r in grid:
        for i, cell in enumerate(r):
            col_widths[i] = min(48, max(col_widths[i], len(cell)))

    sep = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+\n"
    tb.insert("end", "\n", "align_left")
    tb.insert("end", sep, "tbl_sep")
    for r_idx, r in enumerate(grid):
        padded = []
        for i in range(col_count):
            val = r[i] if i < len(r) else ""
            if len(val) > col_widths[i]:
                val = val[: col_widths[i] - 1] + "…"
            padded.append(f" {val.ljust(col_widths[i])} ")
        line = "|" + "|".join(padded) + "|\n"
        tag = "tbl_hdr" if r_idx == 0 else ("tbl_row_alt" if r_idx % 2 == 0 else "tbl_row")
        tb.insert("end", line, tag)
        if r_idx == 0:
            tb.insert("end", sep, "tbl_sep")
    tb.insert("end", sep + "\n", "tbl_sep")


def _insert_inline_udf_image(
    tb,
    uimg,
    palette,
    max_img_w,
    photo_refs,
    image_marks,
    on_dblclick,
    on_rclick,
    zoom_percent: int = 100,
) -> None:
    """Tek bir UdfImage nesnesini DPI ve yakınlaştırmaya göre ölçekleyip çerçevesiz tk.Text içine yerleştirir."""
    if image_marks is not None:
        mark_name = f"udf_img_{uimg.image_id}"
        tb.mark_set(mark_name, tb.index("end-1c"))
        tb.mark_gravity(mark_name, tk.LEFT)
        image_marks[uimg.image_id] = mark_name
    try:
        try:
            base_pt_px = max(1.0, float(tb.winfo_fpixels("1p")))
        except Exception:
            base_pt_px = 96.0 / 72.0
        zoom_factor = max(0.5, float(zoom_percent or 100) / 100.0)
        with Image.open(io.BytesIO(uimg.data_bytes)) as im:
            work = ImageOps.exif_transpose(im)
            if work.mode not in ("RGB", "RGBA", "L"):
                work = work.convert("RGBA")
            ow, oh = work.size
            target_w = int(round(uimg.width_pt * base_pt_px * zoom_factor)) if uimg.width_pt > 0 else int(round(ow * zoom_factor))
            target_w = max(16, min(int(max_img_w or 680), target_w))
            scale = target_w / max(1, ow)
            target_h = max(16, int(round(oh * scale)))
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
            resized = work.resize((target_w, target_h), resample) if (target_w, target_h) != (ow, oh) else work.copy()
        photo = ImageTk.PhotoImage(resized, master=tb)
        if photo_refs is not None:
            photo_refs.append(photo)
        lbl = tk.Label(tb, image=photo, bg=palette["paper_bg"], bd=0, relief="flat", highlightthickness=0, cursor="hand2")
        if callable(on_dblclick):
            lbl.bind("<Double-1>", lambda _e, img=uimg: on_dblclick(img))
        if callable(on_rclick):
            lbl.bind("<Button-3>", lambda ev, img=uimg: on_rclick(ev, img))
        tb.window_create("end", window=lbl, padx=0, pady=4)
    except Exception:
        tb.insert("end", f"[Görsel: {uimg.image_id}{uimg.mime_ext}]", "section_badge")


def render_udf_to_text(
    doc: UdfDocument,
    text_widget: tk.Text,
    font_size: int = 11,
    theme_palette: dict = None,
    max_img_w: int = 540,
    photo_refs: list = None,
    image_marks: dict = None,
    on_image_dblclick=None,
    on_image_rclick=None,
    theme_key: str = "white",
    zoom_percent: int = 100,
    show_page_breaks: bool = False,
    page_stats_out: dict = None,
    cell_texts_out: list = None,
    on_table_rclick=None,
    justify_width_px: int = 0,
) -> list:
    """Ayrıştırılmış UdfDocument içeriğini biçimli olarak tk.Text içine çizer ve TOC listesini döndürür."""
    palette = theme_palette or DOCX_THEMES["white"]
    tb = getattr(text_widget, "_textbox", text_widget)
    tb.configure(
        state="normal",
        bg=palette["paper_bg"],
        fg=palette["paper_fg"],
        insertbackground=palette["paper_fg"],
        selectbackground=palette["select_bg"],
        selectforeground=palette["select_fg"],
        inactiveselectbackground=palette["select_bg"],
        exportselection=True,
        cursor="xterm",
        font=("Segoe UI", max(7, int(font_size or 11))),
    )
    tb.delete("1.0", "end")
    for mk in list(tb.mark_names()):
        if str(mk).startswith("udf_toc_"):
            tb.mark_unset(mk)
    _configure_udf_tags(tb, font_size, palette)

    if doc is None or doc.error:
        msg = doc.error if doc is not None else "UDF belgesi yüklenemedi."
        tb.insert("end", f"⚠️ {msg}\n", "err_box")
        tb.configure(state="disabled")
        return []

    toc_entries = []
    if doc.elements:
        toc_entries = render_udf_elements_rich(
            doc, tb, font_size, theme_key, palette, max_img_w,
            photo_refs, image_marks, on_image_dblclick, on_image_rclick,
            _is_heading_candidate, _insert_inline_udf_image, _render_udf_table,
            zoom_percent=zoom_percent, show_page_breaks=show_page_breaks,
            page_stats_out=page_stats_out, cell_texts_out=cell_texts_out,
            on_table_rclick=on_table_rclick, justify_width_px=justify_width_px,
        )
    elif doc.raw_text:
        for line in doc.raw_text.split("\n"):
            tb.insert("end", line + "\n", ("align_left",))
    else:
        tb.insert("end", "(Boş UDF belgesi)\n", ("section_badge",))

    try:
        tb.tag_raise("search_match")
        tb.tag_raise("search_active")
        tb.tag_raise("sel")
    except tk.TclError:
        pass
    tb.configure(state="disabled")
    return toc_entries


def export_udf_as_txt(doc: UdfDocument, dest_path: str) -> None:
    """UDF belgesinin düz metin içeriğini UTF-8 olarak verilen dosya yoluna kaydeder."""
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(doc.raw_text or "")


def export_udf_as_html(doc: UdfDocument, dest_path: str, title: str = "UDF Belgesi") -> None:
    """UDF belgesini biçimlendirme ve tabloları koruyarak çevrimdışı tek HTML dosyası olarak dışa aktarır."""
    body_parts = []
    img_by_id = {u.image_id: u for u in (getattr(doc, "images", ()) or ())}
    if doc.elements:
        for elem in doc.elements:
            if isinstance(elem, UdfParagraph):
                align = elem.alignment if elem.alignment in ("left", "center", "right", "justify") else "left"
                run_html = []
                for r in elem.runs:
                    if getattr(r, "image_id", "") and r.image_id in img_by_id:
                        uimg = img_by_id[r.image_id]
                        mime = "jpeg" if uimg.mime_ext in (".jpg", ".jpeg") else uimg.mime_ext.lstrip(".")
                        b64 = base64.b64encode(uimg.data_bytes).decode("ascii")
                        run_html.append(f'<img src="data:image/{mime};base64,{b64}" style="max-width:100%;height:auto;"/>')
                        continue
                    seg = html.escape(r.text)
                    css = []
                    if getattr(r, "fg_hex", ""):
                        css.append(f"color:{html.escape(r.fg_hex)}")
                    if getattr(r, "bg_hex", ""):
                        css.append(f"background-color:{html.escape(r.bg_hex)}")
                    if css:
                        seg = f'<span style="{";".join(css)}">{seg}</span>'
                    if r.underline:
                        seg = f"<u>{seg}</u>"
                    if r.italic:
                        seg = f"<em>{seg}</em>"
                    if r.bold:
                        seg = f"<strong>{seg}</strong>"
                    run_html.append(seg)
                inner = "".join(run_html) or "&nbsp;"
                body_parts.append(f'<p style="text-align:{align};">{inner}</p>')
            elif isinstance(elem, UdfTable):
                tr_list = []
                for r_idx, row in enumerate(elem.rows):
                    tag = "th" if r_idx == 0 else "td"
                    tds = []
                    for cell_paras in row:
                        c_txt = "<br>".join(html.escape(p.plain_text) for p in cell_paras if p.plain_text)
                        tds.append(f"<{tag}>{c_txt or '&nbsp;'}</{tag}>")
                    tr_list.append(f"<tr>{''.join(tds)}</tr>")
                body_parts.append(f"<table>{''.join(tr_list)}</table>")
    else:
        for line in (doc.raw_text or "").split("\n"):
            body_parts.append(f"<p>{html.escape(line) or '&nbsp;'}</p>")

    signed_badge = "✍️ E-İmzalı" if doc.is_signed else "İmzasız"
    html_doc = (
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title>"
        "<style>"
        "body{font-family:'Segoe UI',Arial,sans-serif;max-width:820px;margin:24px auto;padding:28px;"
        "background:#f3f4f6;color:#111827;line-height:1.55;}"
        ".paper{background:#ffffff;padding:36px 44px;border-radius:8px;box-shadow:0 2px 12px rgba(0,0,0,.08);}"
        ".meta{font-size:12px;color:#475569;border-bottom:1px solid #e2e8f0;padding-bottom:10px;margin-bottom:18px;}"
        "p{margin:0 0 8px 0;white-space:pre-wrap;}"
        "table{border-collapse:collapse;width:100%;margin:12px 0;font-size:13px;}"
        "th,td{border:1px solid #cbd5e1;padding:6px 8px;text-align:left;vertical-align:top;}"
        "th{background:#f1f5f9;}"
        "</style></head><body><div class='paper'>"
        f"<div class='meta'><strong>{html.escape(title)}</strong> &bull; {signed_badge} &bull; "
        f"{doc.word_count:,} kelime &bull; {doc.paragraph_count} paragraf</div>"
        f"{''.join(body_parts)}</div></body></html>"
    )
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(html_doc)


def open_udf_item_in_viewer(app, item_info) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki UDF (.udf) dosyasını dahili okuyucuda açar."""
    from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog

    if not app or not item_info or item_info.get("is_folder"):
        return
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        UdfViewerDialog(app, local_path, item_info)
        return

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"📥 UDF belgesi açılıyor: {name}")

        def _worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: UdfViewerDialog(app, p, item_info))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından UDF belgesi okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte açılamadı.", parent=app)


def convert_docx_path_to_udf_ui(parent, docx_path: str, ask_preview: bool = True) -> str:
    """Verilen .docx dosyasını kayıt konumu sorarak UDF (.udf) biçimine dönüştürür; istenirse okuyucuda açar."""
    from ib_core.ib_docx_to_udf import convert_docx_to_udf_file
    from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog

    if not docx_path or not os.path.isfile(docx_path):
        messagebox.showwarning("Dosya Bulunamadı", f"Word dosyası bulunamadı:\n{docx_path}", parent=parent)
        return ""
    stem = os.path.splitext(os.path.basename(docx_path))[0] or "belge"
    dest = filedialog.asksaveasfilename(
        parent=parent,
        title="UDF (.udf) Olarak Kaydet",
        defaultextension=".udf",
        initialdir=os.path.dirname(docx_path),
        initialfile=f"{stem}.udf",
        filetypes=[("UDF Belgesi", "*.udf"), ("Tüm Dosyalar", "*.*")],
    )
    if not dest:
        return ""
    try:
        saved = convert_docx_to_udf_file(docx_path, dest)
    except Exception as exc:
        messagebox.showerror("Dönüştürme Hatası", f"Word dosyası UDF formatına çevrilemedi:\n{exc}", parent=parent)
        return ""

    if ask_preview:
        open_now = messagebox.askyesno(
            "Dönüştürme Tamamlandı",
            f"Dosya imzasız UDF (.udf) olarak kaydedildi:\n{saved}\n\n"
            "UDF Okuyucu'da açmak ister misiniz?",
            parent=parent,
        )
        if open_now:
            UdfViewerDialog(parent, saved, {"name": os.path.basename(saved), "full_path": saved})
    return saved


def convert_docx_item_to_udf_ui(app, item_info) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki .docx dosyasını UDF (.udf) biçimine dönüştürür."""
    if not app or not item_info or item_info.get("is_folder"):
        return
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        convert_docx_path_to_udf_ui(app, local_path)
        return

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"📥 Word dönüştürme için getiriliyor: {name}")

        def _worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: convert_docx_path_to_udf_ui(app, p))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından Word belgesi okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte bulunamadı.", parent=app)


def convert_udf_path_to_pdf_ui(parent, udf_path: str, dest_path: str = "", ask_preview: bool = True) -> str:
    """Verilen .udf dosyasını viewer açmadan doğrudan aranabilir Türkçe A4 PDF olarak kaydeder."""
    from ib_core.ib_udf_parser import parse_udf_document
    from ib_core.ib_udf_pdf_export import export_udf_to_pdf
    from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

    if not udf_path or not os.path.isfile(udf_path):
        messagebox.showwarning("Dosya Bulunamadı", f"UDF dosyası bulunamadı:\n{udf_path}", parent=parent)
        return ""
    stem = os.path.splitext(os.path.basename(udf_path))[0] or "belge"
    target = str(dest_path or "").strip()
    if not target:
        target = filedialog.asksaveasfilename(
            parent=parent,
            title="PDF olarak Kaydet",
            defaultextension=".pdf",
            initialdir=os.path.dirname(udf_path),
            initialfile=f"{stem}.pdf",
            filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
        )
    if not target:
        return ""

    doc = parse_udf_document(udf_path, include_rich=True)
    if getattr(doc, "error", ""):
        messagebox.showerror("PDF Oluşturma Hatası", f"UDF dosyası okunamadı:\n{doc.error}", parent=parent)
        return ""

    ok, page_count, err = export_udf_to_pdf(doc, target, title=stem)
    if not ok:
        messagebox.showerror("PDF Oluşturma Hatası", err or "PDF oluşturulamadı.", parent=parent)
        return ""

    if hasattr(parent, "set_status_text"):
        parent.set_status_text(f"📕 PDF olarak kaydedildi ({page_count} sayfa): {os.path.basename(target)}")

    if ask_preview:
        open_now = messagebox.askyesno(
            "PDF Oluşturuldu",
            f"Aranabilir PDF başarıyla oluşturuldu ({page_count} sayfa):\n{target}\n\n"
            "Oluşturulan PDF'i PDF Okuyucu'da açmak ister misiniz?",
            parent=parent,
        )
        if open_now:
            PdfViewerDialog(parent, target, {"name": os.path.basename(target), "full_path": target})
    return target


def convert_udf_item_to_pdf_ui(app, item_info) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki .udf dosyasını viewer açmadan PDF olarak kaydeder."""
    if not app or not item_info or item_info.get("is_folder"):
        return
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        convert_udf_path_to_pdf_ui(app, local_path)
        return

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"📥 PDF oluşturmak için UDF belgesi getiriliyor: {name}")

        def _worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: convert_udf_path_to_pdf_ui(app, p))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından UDF belgesi okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte bulunamadı.", parent=app)
