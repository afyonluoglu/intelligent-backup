"""Word (.docx) belgeleri için kendi kendine yeten HTML (base64 + @media print), Markdown ve MS Word COM yazdırma motoru."""

import base64
import html
import os
import re
from typing import List, Tuple

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_parser import DocxRichDocument, DocxRichParagraph, DocxRichRun, DocxRichTable
from ib_core.ib_word_com_compare import is_microsoft_word_installed


_VALID_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
}
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ margin: 0; padding: 24px 16px; background: #e2e8f0; color: #1e293b; font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 11pt; line-height: 1.5; }}
  .print-toolbar {{ max-width: 820px; margin: 0 auto 14px auto; padding: 8px 14px; background: #1e293b; color: #f8fafc; border-radius: 8px; display: flex; align-items: center; justify-content: space-between; }}
  .print-btn {{ background: #2563eb; color: #ffffff; border: 0; border-radius: 6px; padding: 6px 14px; font-weight: 600; cursor: pointer; }}
  .paper {{ max-width: 820px; margin: 0 auto; background: #ffffff; padding: 36px 46px; border-radius: 6px; box-shadow: 0 4px 18px rgba(15, 23, 42, 0.14); }}
  h1, h2, h3, h4, h5, h6 {{ color: #0f172a; margin: 14px 0 6px 0; }}
  p {{ margin: 4px 0 8px 0; }}
  table.docx-tbl {{ width: 100%; border-collapse: collapse; margin: 10px 0 14px 0; font-size: 10pt; }}
  table.docx-tbl th, table.docx-tbl td {{ border: 1px solid #cbd5e1; padding: 6px 9px; text-align: left; vertical-align: top; }}
  table.docx-tbl th {{ background: #f1f5f9; font-weight: 700; }}
  .note-ref {{ color: #1d4ed8; font-weight: 700; text-decoration: underline; }}
  .aux-sec {{ margin-top: 22px; padding-top: 12px; border-top: 2px solid #cbd5e1; font-size: 10pt; }}
  .aux-badge {{ font-weight: 700; color: #334155; }}
  .page-break {{ page-break-before: always; break-before: page; height: 1px; border-top: 1px dashed #cbd5e1; margin: 18px 0; }}
  img.docx-img {{ max-width: 100%; height: auto; display: inline-block; margin: 4px 0; }}
  @page {{ size: A4; margin: 18mm; }}
  @media print {{
    body {{ background: #ffffff; padding: 0; }}
    .print-toolbar {{ display: none !important; }}
    .paper {{ max-width: none; box-shadow: none; padding: 0; border-radius: 0; }}
    .page-break {{ border: 0; margin: 0; }}
  }}
</style>
{print_script}
</head>
<body>
<div class="print-toolbar"><span>{title}</span><button class="print-btn" onclick="window.print()">🖨️ Yazdır</button></div>
<div class="paper">{body}</div>
</body>
</html>
"""


def _guess_media_mime(media_path: str) -> str:
    """Görsel dosya uzantısına göre HTML data-URI için uygun MIME türünü döndürür."""
    ext = os.path.splitext(str(media_path or ""))[1].lower()
    return _MIME_BY_EXT.get(ext, "image/png")


def _safe_link_href(url: str) -> str:
    """Yalnızca güvenli http/https/mailto bağlantı şemalarına izin verir."""
    cleaned = str(url or "").strip()
    low = cleaned.lower()
    if low.startswith(("http://", "https://", "mailto:")):
        return cleaned
    return ""


def _valid_css_hex(raw: str) -> str:
    """Geçerli #RRGGBB renk kodunu döndürür, geçersizse boş string verir."""
    val = str(raw or "").strip()
    return val if _VALID_HEX_RE.match(val) else ""


def _render_rich_run_html(
    run: DocxRichRun,
    docx_path: str = "",
    embed_images: bool = True,
    max_img_bytes: int = 2 * 1024 * 1024,
) -> str:
    """Tek bir DocxRichRun öğesini inline stilli güvenli HTML parçasına dönüştürür."""
    if getattr(run, "is_page_break", False):
        return '<div class="page-break"></div>'

    parts: List[str] = []
    media_path = getattr(run, "image_media_path", "") or ""
    if media_path and embed_images and docx_path:
        raw = read_docx_media_bytes(docx_path, media_path)
        if raw and len(raw) <= max_img_bytes:
            mime = _guess_media_mime(media_path)
            b64 = base64.b64encode(raw).decode("ascii")
            w_px = int(getattr(run, "image_w_px", 0) or 0)
            style = f' style="max-width:100%;width:{w_px}px;"' if w_px > 0 else ""
            alt = html.escape(os.path.basename(media_path))
            parts.append(f'<img class="docx-img" src="data:{mime};base64,{b64}" alt="{alt}"{style}/>')

    txt = getattr(run, "text", "") or ""
    if txt:
        esc = html.escape(txt).replace("\n", "<br/>")
        styles: List[str] = []
        if getattr(run, "bold", False):
            styles.append("font-weight:700")
        if getattr(run, "italic", False):
            styles.append("font-style:italic")
        decor: List[str] = []
        if getattr(run, "underline", False):
            decor.append("underline")
        if getattr(run, "strike", False):
            decor.append("line-through")
        if decor:
            styles.append(f"text-decoration:{' '.join(decor)}")
        fg = _valid_css_hex(getattr(run, "color_hex", ""))
        if fg:
            styles.append(f"color:{fg}")
        bg = _valid_css_hex(getattr(run, "highlight_hex", ""))
        if bg:
            styles.append(f"background-color:{bg}")
        if getattr(run, "font_family", ""):
            styles.append(f"font-family:'{html.escape(run.font_family)}',sans-serif")
        if float(getattr(run, "font_size_pt", 0.0) or 0.0) > 0:
            styles.append(f"font-size:{run.font_size_pt:g}pt")

        va = str(getattr(run, "vert_align", "") or "").strip().lower()
        inner = f'<span style="{";".join(styles)}">{esc}</span>' if styles else esc
        if va == "superscript":
            inner = f"<sup>{inner}</sup>"
        elif va == "subscript":
            inner = f"<sub>{inner}</sub>"

        n_kind = str(getattr(run, "note_ref_kind", "") or "").strip()
        n_id = str(getattr(run, "note_ref_id", "") or "").strip()
        href = _safe_link_href(getattr(run, "hyperlink_url", ""))
        if n_kind and n_id:
            inner = f'<a class="note-ref" href="#note-{html.escape(n_kind)}-{html.escape(n_id)}">{inner}</a>'
        elif href:
            inner = f'<a href="{html.escape(href)}">{inner}</a>'
        parts.append(inner)
    return "".join(parts)


def _render_rich_para_html(
    para: DocxRichParagraph,
    docx_path: str = "",
    embed_images: bool = True,
    max_img_bytes: int = 2 * 1024 * 1024,
) -> str:
    """Tek bir DocxRichParagraph öğesini başlık, liste öneki ve paragraf biçimiyle HTML'e çevirir."""
    prefix = f'<div class="page-break"></div>' if getattr(para, "page_break_before", False) else ""
    runs_html = "".join(
        _render_rich_run_html(r, docx_path=docx_path, embed_images=embed_images, max_img_bytes=max_img_bytes)
        for r in (getattr(para, "runs", ()) or ())
    )
    list_pref = html.escape(getattr(para, "list_prefix", "") or "")
    content = f'<span class="list-pref">{list_pref}</span>{runs_html}' if list_pref else runs_html
    if not content.strip():
        return prefix + "<p>&nbsp;</p>"

    styles: List[str] = []
    if para.align in ("center", "right"):
        styles.append(f"text-align:{para.align}")
    if int(getattr(para, "indent_left_px", 0) or 0) > 0:
        styles.append(f"margin-left:{int(para.indent_left_px)}px")
    bg = _valid_css_hex(getattr(para, "bg_hex", ""))
    if bg:
        styles.append(f"background:{bg};padding:4px 8px")
    b_bot = _valid_css_hex(getattr(para, "border_bottom_hex", ""))
    if b_bot:
        styles.append(f"border-bottom:1px solid {b_bot};padding-bottom:3px")
    st_attr = f' style="{";".join(styles)}"' if styles else ""

    lvl = int(getattr(para, "heading_level", 0) or 0)
    if 1 <= lvl <= 6:
        return f"{prefix}<h{lvl}{st_attr}>{content}</h{lvl}>"
    return f"{prefix}<p{st_attr}>{content}</p>"


def _render_rich_table_html(
    tbl: DocxRichTable,
    docx_path: str = "",
    embed_images: bool = True,
    max_img_bytes: int = 2 * 1024 * 1024,
) -> str:
    """DocxRichTable öğesini colspan ve hücre stilleri korunmuş HTML tablosuna çevirir."""
    rows = getattr(tbl, "rows", ()) or ()
    if not rows:
        return ""
    is_multi = max((len(r) for r in rows), default=1) > 1
    row_htmls: List[str] = []
    for r_idx, row_cells in enumerate(rows):
        tag = "th" if (is_multi and r_idx == 0) else "td"
        cells_html: List[str] = []
        for cell in row_cells:
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            span_attr = f' colspan="{span}"' if span > 1 else ""
            c_bg = _valid_css_hex(getattr(cell, "bg_hex", "") or getattr(tbl, "bg_hex", ""))
            st_attr = f' style="background:{c_bg};"' if c_bg else ""
            inner_parts = [
                _render_rich_para_html(cp, docx_path=docx_path, embed_images=embed_images, max_img_bytes=max_img_bytes)
                for cp in (getattr(cell, "paragraphs", ()) or ())
            ]
            inner = "".join(inner_parts) or "&nbsp;"
            cells_html.append(f"<{tag}{span_attr}{st_attr}>{inner}</{tag}>")
        row_htmls.append(f"<tr>{''.join(cells_html)}</tr>")
    return f'<table class="docx-tbl">{"".join(row_htmls)}</table>'


def docx_rich_to_html_fragment(
    doc: DocxRichDocument,
    docx_path: str = "",
    embed_images: bool = True,
    max_img_bytes: int = 2 * 1024 * 1024,
) -> str:
    """DocxRichDocument içeriğini belge gövdesi, dipnot/sonnot/yorum ve medyasıyla HTML parçasına çevirir."""
    if doc is None or getattr(doc, "error", ""):
        return ""
    chunks: List[str] = []
    for el in (getattr(doc, "elements", ()) or ()):
        if isinstance(el, DocxRichParagraph):
            chunks.append(_render_rich_para_html(el, docx_path=docx_path, embed_images=embed_images, max_img_bytes=max_img_bytes))
        elif isinstance(el, DocxRichTable):
            chunks.append(_render_rich_table_html(el, docx_path=docx_path, embed_images=embed_images, max_img_bytes=max_img_bytes))

    aux_items = getattr(doc, "aux_items", ()) or ()
    if aux_items:
        aux_lines: List[str] = ['<div class="aux-sec"><h3>📌 Ek Bölümler</h3>']
        for aux in aux_items:
            kind = getattr(aux, "kind", "")
            note_id = str(getattr(aux, "note_id", "") or "").strip()
            anchor = f' id="note-{html.escape(kind)}-{html.escape(note_id)}"' if (kind in ("footnote", "endnote") and note_id) else ""
            badge = aux.section_label
            if kind == "comment":
                meta = " • ".join(b for b in (getattr(aux, "author", ""), getattr(aux, "date", "")) if b)
                if meta:
                    badge = f"{aux.section_label} • {meta}"
            elif kind in ("footnote", "endnote") and note_id:
                badge = f"{aux.section_label} {note_id}"
            for p in (aux.paragraphs or ()):
                txt_html = html.escape(getattr(p, "plain_text", "") or "")
                if txt_html:
                    aux_lines.append(f'<p{anchor}><span class="aux-badge">[{html.escape(badge)}]</span> {txt_html}</p>')
                    anchor = ""
        aux_lines.append("</div>")
        chunks.append("".join(aux_lines))

    if embed_images and docx_path:
        inline_set = set(getattr(doc, "inline_media_paths", ()) or ())
        unplaced = [
            m for m in (getattr(doc, "media", ()) or ())
            if getattr(m, "is_previewable_image", False) and m.media_path not in inline_set
        ]
        if unplaced:
            gal: List[str] = ['<div class="aux-sec"><h3>🖼️ Gömülü Görseller</h3>']
            for m_item in unplaced[:20]:
                raw = read_docx_media_bytes(docx_path, m_item.media_path)
                if raw and len(raw) <= max_img_bytes:
                    mime = _guess_media_mime(m_item.media_path)
                    b64 = base64.b64encode(raw).decode("ascii")
                    gal.append(f'<p><img class="docx-img" src="data:{mime};base64,{b64}" alt="{html.escape(m_item.filename)}"/></p>')
            gal.append("</div>")
            chunks.append("".join(gal))
    return "\n".join(chunks)


def docx_rich_to_standalone_html(
    doc: DocxRichDocument,
    title: str = "",
    docx_path: str = "",
    embed_images: bool = True,
    auto_print: bool = False,
) -> str:
    """Çevrimdışı ve yazdırılabilir A4 sayfa düzeninde tam HTML belgesi üretir."""
    safe_title = html.escape((title or "Word Belgesi").strip() or "Word Belgesi")
    body = docx_rich_to_html_fragment(doc, docx_path=docx_path, embed_images=embed_images)
    script = "<script>window.addEventListener('load', function(){ setTimeout(function(){ window.print(); }, 250); });</script>" if auto_print else ""
    return _HTML_TEMPLATE.format(title=safe_title, body=body, print_script=script)


def export_docx_to_html_file(
    doc: DocxRichDocument,
    dest_path: str,
    title: str = "",
    docx_path: str = "",
    auto_print: bool = False,
) -> str:
    """Zengin Word belgesini çevrimdışı base64 görselli HTML dosyasına UTF-8 olarak kaydeder."""
    html_str = docx_rich_to_standalone_html(
        doc, title=title or os.path.basename(dest_path), docx_path=docx_path, embed_images=True, auto_print=auto_print
    )
    out_dir = os.path.dirname(os.path.abspath(dest_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(html_str)
    return dest_path


def _run_to_markdown(run: DocxRichRun) -> str:
    """Tek bir DocxRichRun öğesini Markdown sözdizimine çevirir."""
    if getattr(run, "is_page_break", False):
        return "\n\n---\n\n"
    if getattr(run, "image_media_path", ""):
        name = os.path.basename(run.image_media_path)
        return f"![{name}]({run.image_media_path})"
    txt = getattr(run, "text", "") or ""
    if not txt:
        return ""

    n_kind = str(getattr(run, "note_ref_kind", "") or "").strip()
    n_id = str(getattr(run, "note_ref_id", "") or "").strip()
    if n_kind and n_id:
        tag = "fn" if n_kind == "footnote" else "en"
        return f"[^{tag}{n_id}]"

    va = str(getattr(run, "vert_align", "") or "").strip().lower()
    out = txt
    if getattr(run, "bold", False) and getattr(run, "italic", False):
        out = f"***{out}***"
    elif getattr(run, "bold", False):
        out = f"**{out}**"
    elif getattr(run, "italic", False):
        out = f"*{out}*"
    if getattr(run, "strike", False):
        out = f"~~{out}~~"
    if va == "superscript":
        out = f"<sup>{out}</sup>"
    elif va == "subscript":
        out = f"<sub>{out}</sub>"
    href = _safe_link_href(getattr(run, "hyperlink_url", ""))
    if href:
        out = f"[{out}]({href})"
    return out


def _table_to_markdown(tbl: DocxRichTable) -> str:
    """DocxRichTable nesnesini grid_span uyumlu GitHub Flavored Markdown tablosuna dönüştürür."""
    rows = getattr(tbl, "rows", ()) or ()
    if not rows:
        return ""
    matrix: List[List[str]] = []
    max_cols = 0
    for row in rows:
        flat: List[str] = []
        for cell in row:
            cell_txt = " ".join(
                "".join(_run_to_markdown(r) for r in (cp.runs or ())).strip()
                for cp in (getattr(cell, "paragraphs", ()) or ())
            ).strip()
            cell_txt = " ".join(cell_txt.splitlines()).replace("|", "\\|")
            flat.append(cell_txt)
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            for _ in range(span - 1):
                flat.append("")
        max_cols = max(max_cols, len(flat))
        matrix.append(flat)
    for flat in matrix:
        while len(flat) < max_cols:
            flat.append("")
    if max_cols == 0:
        return ""
    lines = [
        "| " + " | ".join(matrix[0]) + " |",
        "| " + " | ".join("---" for _ in matrix[0]) + " |",
    ]
    for row in matrix[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def docx_rich_to_markdown(doc: DocxRichDocument) -> str:
    """DocxRichDocument nesnesini başlıklar, listeler, tablolar, dipnot/sonnot ve yorumlarla Markdown'a çevirir."""
    if doc is None or getattr(doc, "error", ""):
        return ""
    blocks: List[str] = []
    for el in (getattr(doc, "elements", ()) or ()):
        if isinstance(el, DocxRichParagraph):
            inner = "".join(_run_to_markdown(r) for r in (el.runs or ())).strip()
            if not inner and not getattr(el, "list_prefix", ""):
                continue
            lvl = int(getattr(el, "heading_level", 0) or 0)
            if 1 <= lvl <= 6:
                blocks.append(f"{'#' * lvl} {inner}")
            elif getattr(el, "list_prefix", ""):
                indent = "  " * max(0, int(getattr(el, "list_level", 0) or 0))
                pref = str(el.list_prefix).strip()
                marker = "- " if pref in ("•", "-", "–", "—", "▪", "◦", "*") else f"{pref} "
                blocks.append(f"{indent}{marker}{inner}".rstrip())
            else:
                blocks.append(inner)
        elif isinstance(el, DocxRichTable):
            md_tbl = _table_to_markdown(el)
            if md_tbl:
                blocks.append(md_tbl)

    notes_md: List[str] = []
    comments_md: List[str] = []
    for aux in (getattr(doc, "aux_items", ()) or ()):
        txt = " ".join((p.plain_text or "").strip() for p in (aux.paragraphs or ()) if (p.plain_text or "").strip())
        if not txt:
            continue
        kind = getattr(aux, "kind", "")
        nid = str(getattr(aux, "note_id", "") or "").strip()
        if kind in ("footnote", "endnote") and nid:
            tag = "fn" if kind == "footnote" else "en"
            notes_md.append(f"[^{tag}{nid}]: {txt}")
        elif kind == "comment":
            meta = ", ".join(b for b in (getattr(aux, "author", ""), getattr(aux, "date", "")) if b)
            lbl = f"Yorum ({meta})" if meta else "Yorum"
            comments_md.append(f"> **💬 {lbl}:** {txt}")
    if notes_md:
        blocks.append("\n".join(notes_md))
    if comments_md:
        blocks.append("\n\n".join(comments_md))
    return "\n\n".join(blocks).strip()


def export_docx_to_markdown_file(doc: DocxRichDocument, dest_path: str) -> str:
    """DocxRichDocument içeriğini UTF-8 kodlamalı .md dosyasına kaydeder."""
    md_text = docx_rich_to_markdown(doc)
    out_dir = os.path.dirname(os.path.abspath(dest_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(md_text + ("\n" if md_text and not md_text.endswith("\n") else ""))
    return dest_path


def print_docx_via_word_com(docx_path: str) -> Tuple[bool, str]:
    """Microsoft Word COM üzerinden belgeyi salt-okunur açarak yerel Yazdır iletişim kutusunu başlatır."""
    if os.name != "nt":
        return False, "Microsoft Word ile yazdırma yalnızca Windows üzerinde desteklenir."
    if not docx_path or not os.path.isfile(docx_path):
        return False, "Yazdırılacak Word dosyası diskte bulunamadı."
    if not is_microsoft_word_installed():
        return False, "Bu bilgisayarda Microsoft Word yüklü değil."
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return False, "pywin32 COM bileşeni bulunamadı."

    pythoncom.CoInitialize()
    word = None
    doc = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = True
        doc = word.Documents.Open(
            os.path.abspath(docx_path),
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        try:
            word.Dialogs(88).Show()
        except Exception:
            doc.PrintOut(Background=False)
        return True, "Microsoft Word yazdırma iletişim kutusu açıldı."
    except Exception as exc:
        return False, f"Microsoft Word yazdırma başlatılamadı: {exc}"
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=0)
            except Exception:
                pass
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass
