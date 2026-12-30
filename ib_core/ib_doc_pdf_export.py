"""Ek kütüphanesiz (PyMuPDF Story) yüksek sadakatli DOCX, HTML ve Markdown -> A4 PDF dönüştürücü motoru."""

import base64
import html
import io
import os
import re
from typing import Any, List, Optional, Tuple
from urllib.parse import unquote, urlparse

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from PIL import Image

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_models import (
    DocxRichCell,
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichRun,
    DocxRichTable,
)
from ib_core.ib_docx_rich_parser import parse_docx_rich_document

_WIN_FONTS_DIR = r"C:\Windows\Fonts"
_MAX_STORY_PAGES = 5000
_PX_TO_PT = 0.75
_MAX_DOCX_IMAGE_WIDTH_PT = 485.0
_VALID_HEX_RE = re.compile(r"^#?[0-9a-fA-F]{3,6}$")
_IMG_SRC_RE = re.compile(r'(<img\b[^>]*?\bsrc\s*=\s*)(["\'])([^"\']+)\2', re.IGNORECASE)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)
_BODY_INNER_RE = re.compile(r"<body\b[^>]*>(.*?)</body>", re.IGNORECASE | re.DOTALL)
_DATA_URI_RE = re.compile(r"^data:image/([a-zA-Z0-9+.-]+);base64,(.+)$", re.IGNORECASE | re.DOTALL)

_FONT_FACE_SPECS = (
    ("IBTimes", "normal", "normal", "times.ttf"),
    ("IBTimes", "bold", "normal", "timesbd.ttf"),
    ("IBTimes", "normal", "italic", "timesi.ttf"),
    ("IBTimes", "bold", "italic", "timesbi.ttf"),
    ("IBArial", "normal", "normal", "arial.ttf"),
    ("IBArial", "bold", "normal", "arialbd.ttf"),
    ("IBArial", "normal", "italic", "ariali.ttf"),
    ("IBArial", "bold", "italic", "arialbi.ttf"),
    ("IBCalibri", "normal", "normal", "calibri.ttf"),
    ("IBCalibri", "bold", "normal", "calibrib.ttf"),
    ("IBCalibri", "normal", "italic", "calibrii.ttf"),
    ("IBCalibri", "bold", "italic", "calibriz.ttf"),
    ("IBSegoe", "normal", "normal", "segoeui.ttf"),
    ("IBSegoe", "bold", "normal", "segoeuib.ttf"),
    ("IBSegoe", "normal", "italic", "segoeuii.ttf"),
    ("IBSegoe", "bold", "italic", "segoeuiz.ttf"),
    ("IBConsolas", "normal", "normal", "consola.ttf"),
    ("IBConsolas", "bold", "normal", "consolab.ttf"),
    ("IBConsolas", "normal", "italic", "consolai.ttf"),
    ("IBConsolas", "bold", "italic", "consolaz.ttf"),
    ("IBGeorgia", "normal", "normal", "georgia.ttf"),
    ("IBGeorgia", "bold", "normal", "georgiab.ttf"),
    ("IBGeorgia", "normal", "italic", "georgiai.ttf"),
    ("IBGeorgia", "bold", "italic", "georgiaz.ttf"),
    ("IBCourier", "normal", "normal", "cour.ttf"),
    ("IBCourier", "bold", "normal", "courbd.ttf"),
)

_HEADING_DEFAULT_PT = {1: 18.0, 2: 15.0, 3: 13.0, 4: 11.5, 5: 10.5, 6: 10.0}


def _norm_hex(raw: str) -> str:
    """#RRGGBB veya #RGB renk değerini doğrular; geçersizse boş dize döndürür."""
    val = str(raw or "").strip()
    if not val or not _VALID_HEX_RE.match(val):
        return ""
    h = val.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return f"#{h.upper()}" if len(h) == 6 else ""


def _map_font_family(family_name: str, available_families: set) -> str:
    """Belge font ailesini kayıtlı Türkçe TrueType @font-face adına eşler."""
    low = str(family_name or "").strip().lower()
    checks = (
        (("consolas", "monospace"), "IBConsolas"),
        (("courier",), "IBCourier"),
        (("calibri", "aptos"), "IBCalibri"),
        (("arial", "helvetica", "liberation sans"), "IBArial"),
        (("segoe", "tahoma", "verdana", "system-ui"), "IBSegoe"),
        (("georgia",), "IBGeorgia"),
        (("times", "cambria", "serif", "palatino"), "IBTimes"),
    )
    for needles, target in checks:
        if any(n in low for n in needles):
            if target in available_families:
                return target
    for fallback in ("IBCalibri", "IBSegoe", "IBArial", "IBTimes"):
        if fallback in available_families:
            return fallback
    return sorted(available_families)[0] if available_families else "sans-serif"


def _build_font_archive(default_family: str = "IBCalibri") -> Tuple[Any, str, set]:
    """Windows TrueType Türkçe fontlarını fitz.Archive nesnesine ve @font-face CSS dizgesine yükler."""
    has_win_fonts = os.path.isdir(_WIN_FONTS_DIR)
    arch = fitz.Archive(_WIN_FONTS_DIR) if has_win_fonts else fitz.Archive()
    available_families: set = set()
    css_parts: List[str] = []

    if has_win_fonts:
        for fam, weight, style, fname in _FONT_FACE_SPECS:
            if os.path.isfile(os.path.join(_WIN_FONTS_DIR, fname)):
                available_families.add(fam)
                css_parts.append(
                    f"@font-face{{font-family:{fam};font-weight:{weight};"
                    f"font-style:{style};src:url({fname});}}"
                )

    base_fam = default_family if default_family in available_families else _map_font_family("", available_families)
    css_parts.append(f"body{{font-family:{base_fam},sans-serif;font-size:10.5pt;color:#111827;margin:0;padding:0;line-height:1.38;}}")
    return arch, "\n".join(css_parts), available_families


def _escape_story_text(text: str) -> str:
    """Metni HTML'e kaçışlar ve fitz.Story sekme sorununu önlemek için sekmeleri boşluğa çevirir."""
    return html.escape(str(text or "")).replace("\t", "&#160;&#160;&#160;&#160;").replace("\n", "<br/>")


def _safe_href(url: str) -> str:
    """Yalnızca güvenli bağlantı şemalarına (http, https, mailto) izin verir."""
    cleaned = str(url or "").strip()
    return cleaned if cleaned.lower().startswith(("http://", "https://", "mailto:")) else ""


def _normalize_image_bytes_for_story(raw: bytes, ext_hint: str = ".png") -> Tuple[bytes, str]:
    """Görsel baytlarını PyMuPDF Story ile tam uyumlu PNG veya JPEG formatına normalize eder."""
    ext = str(ext_hint or ".png").lower()
    if not ext.startswith("."):
        ext = "." + ext
    if ext in (".jpg", ".jpeg"):
        return raw, ".jpg"
    if ext == ".png":
        return raw, ".png"
    try:
        with Image.open(io.BytesIO(raw)) as img:
            work = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
            buf = io.BytesIO()
            work.save(buf, format="PNG")
            return buf.getvalue(), ".png"
    except Exception:
        return raw, ext if ext in (".gif", ".bmp") else ".png"


def _pack_html_images_for_story(html_str: str, arch: Any, base_dir: str = "") -> str:
    """HTML içindeki data-URI base64 ve yerel görsel yollarını fitz.Archive içine paketler."""
    counter = [0]

    def _add_bytes(raw: bytes, ext_hint: str) -> str:
        norm_bytes, norm_ext = _normalize_image_bytes_for_story(raw, ext_hint)
        name = f"story_img_{counter[0]}{norm_ext}"
        counter[0] += 1
        arch.add(norm_bytes, name)
        return name

    def _replace(match: re.Match) -> str:
        prefix, quote, src = match.group(1), match.group(2), match.group(3).strip()
        m_data = _DATA_URI_RE.match(src)
        if m_data:
            fmt = m_data.group(1).lower()
            ext = ".jpg" if fmt in ("jpeg", "jpg") else f".{fmt.split('+')[0]}"
            try:
                raw = base64.b64decode(m_data.group(2), validate=False)
                if raw:
                    return f"{prefix}{quote}{_add_bytes(raw, ext)}{quote}"
            except Exception:
                return match.group(0)

        low = src.lower()
        if low.startswith(("http://", "https://")):
            return match.group(0)

        local_path = ""
        if low.startswith("file://"):
            parsed = urlparse(src)
            p_raw = unquote(parsed.path or "")
            if os.name == "nt" and len(p_raw) >= 3 and p_raw[0] == "/" and p_raw[2] == ":":
                p_raw = p_raw[1:]
            local_path = os.path.normpath(p_raw)
        elif os.path.isabs(src):
            local_path = os.path.normpath(src)
        elif base_dir:
            cand = os.path.normpath(os.path.join(base_dir, unquote(src).replace("/", os.sep)))
            local_path = cand

        if local_path and os.path.isfile(local_path):
            try:
                with open(local_path, "rb") as fh:
                    raw = fh.read()
                if raw:
                    ext = os.path.splitext(local_path)[1].lower() or ".png"
                    return f"{prefix}{quote}{_add_bytes(raw, ext)}{quote}"
            except OSError:
                return match.group(0)
        return match.group(0)

    return _IMG_SRC_RE.sub(_replace, html_str or "")


def _render_story_to_pdf(
    html_pages: List[str],
    css_str: str,
    arch: Any,
    dest_path: str,
    title: str,
    creator: str,
    margins_pt: Tuple[float, float, float, float] = (46.0, 48.0, 46.0, 48.0),
) -> Tuple[bool, int, str]:
    """Bir veya daha fazla HTML bölümünü (açık sayfa sonlarıyla) PyMuPDF Story ile A4 PDF olarak kaydeder."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    if not dest_path:
        return False, 0, "Hedef PDF dosya yolu belirtilmedi."

    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    m_left, m_top, m_right, m_bottom = margins_pt
    pages = [p for p in (html_pages or []) if str(p or "").strip()] or ["<html><body><p>&#160;</p></body></html>"]
    try:
        out_buf = io.BytesIO()
        writer = fitz.DocumentWriter(out_buf)
        mediabox = fitz.paper_rect("a4")
        where = mediabox + (m_left, m_top, -m_right, -m_bottom)
        page_count = 0
        for html_str in pages:
            story = fitz.Story(html=html_str, user_css=css_str, archive=arch)
            more = 1
            while more and page_count < _MAX_STORY_PAGES:
                dev = writer.begin_page(mediabox)
                more, _ = story.place(where)
                story.draw(dev)
                writer.end_page()
                page_count += 1
        writer.close()

        pdf_doc = fitz.open(stream=out_buf.getvalue(), filetype="pdf")
        try:
            pdf_doc.set_metadata({"title": str(title or "Belge"), "creator": str(creator or "Intelligent Backup")})
            pdf_doc.save(dest_path, garbage=3, deflate=True)
            final_pages = int(pdf_doc.page_count or page_count)
        finally:
            pdf_doc.close()
        return True, final_pages, ""
    except Exception as exc:
        return False, 0, f"PDF oluşturulamadı: {exc}"


def _build_docx_pdf_css(font_css: str) -> str:
    """DOCX -> A4 PDF dönüşümü için baskıya uygun Word benzeri temel CSS tanımlarını döndürür."""
    return (
        font_css
        + "\n"
        + "p{margin-top:0;margin-bottom:5pt;}\n"
        + "h1,h2,h3,h4,h5,h6{margin-top:10pt;margin-bottom:4pt;color:#0f172a;font-weight:bold;page-break-after:avoid;}\n"
        + "h1{font-size:18pt;} h2{font-size:15pt;} h3{font-size:13pt;} h4{font-size:11.5pt;}\n"
        + "table{border-collapse:collapse;width:100%;margin:7pt 0;font-size:9.8pt;}\n"
        + "td,th{padding:4pt 6pt;vertical-align:top;text-align:left;}\n"
        + "img{max-width:100%;height:auto;}\n"
        + "a{color:#1d4ed8;text-decoration:underline;}\n"
        + ".hdr-box{border-bottom:0.75pt solid #cbd5e1;color:#475569;font-size:8.8pt;padding-bottom:4pt;margin-bottom:10pt;}\n"
        + ".aux-box{border-top:0.75pt solid #cbd5e1;margin-top:14pt;padding-top:6pt;font-size:9pt;color:#334155;}\n"
        + ".aux-tag{font-weight:bold;color:#1e293b;}\n"
    )


def _is_manual_page_break(run: DocxRichRun) -> bool:
    """Run öğesinin Word'ün geçici ipucu değil, gerçek (manuel) sayfa sonu olup olmadığını döndürür."""
    return bool(getattr(run, "is_page_break", False)) and str(getattr(run, "page_break_kind", "") or "manual").lower() != "rendered"


def _render_docx_run_for_pdf(
    run: DocxRichRun,
    docx_path: str,
    arch: Any,
    available_families: set,
    img_counter: List[int],
) -> str:
    """Tek bir DocxRichRun öğesini yüksek sadakatli Story HTML parçasına dönüştürür."""
    if str(getattr(run, "rev_type", "") or "").lower() == "del" or getattr(run, "is_page_break", False):
        return ""

    parts: List[str] = []
    media_path = str(getattr(run, "image_media_path", "") or "").strip()
    if media_path and docx_path and os.path.isfile(docx_path):
        raw = read_docx_media_bytes(docx_path, media_path)
        if raw:
            ext = os.path.splitext(media_path)[1].lower() or ".png"
            norm_bytes, norm_ext = _normalize_image_bytes_for_story(raw, ext)
            arc_name = f"docx_img_{img_counter[0]}{norm_ext}"
            img_counter[0] += 1
            try:
                arch.add(norm_bytes, arc_name)
                w_px = int(getattr(run, "image_w_px", 0) or 0)
                w_pt = min(_MAX_DOCX_IMAGE_WIDTH_PT, w_px * _PX_TO_PT) if w_px > 0 else 0.0
                style = f' style="width:{w_pt:.1f}pt;max-width:100%;height:auto;"' if w_pt >= 8.0 else ""
                parts.append(f'<img src="{arc_name}"{style}/>')
            except Exception:
                pass

    txt = str(getattr(run, "text", "") or "")
    if txt:
        seg = _escape_story_text(txt)
        css: List[str] = []
        fam = str(getattr(run, "font_family", "") or "").strip()
        if fam:
            css.append(f"font-family:{_map_font_family(fam, available_families)},sans-serif")
        sz = float(getattr(run, "font_size_pt", 0.0) or 0.0)
        if sz > 0:
            css.append(f"font-size:{max(6.0, min(72.0, sz)):g}pt")
        fg = _norm_hex(getattr(run, "color_hex", ""))
        if fg:
            css.append(f"color:{fg}")
        bg = _norm_hex(getattr(run, "highlight_hex", ""))
        if bg:
            css.append(f"background-color:{bg}")
        if css:
            seg = f'<span style="{";".join(css)}">{seg}</span>'
        if getattr(run, "strike", False):
            seg = f"<s>{seg}</s>"
        if getattr(run, "underline", False):
            seg = f"<u>{seg}</u>"
        if getattr(run, "italic", False):
            seg = f"<em>{seg}</em>"
        if getattr(run, "bold", False):
            seg = f"<strong>{seg}</strong>"
        va = str(getattr(run, "vert_align", "") or "").strip().lower()
        if va == "superscript":
            seg = f"<sup>{seg}</sup>"
        elif va == "subscript":
            seg = f"<sub>{seg}</sub>"
        n_kind = str(getattr(run, "note_ref_kind", "") or "").strip()
        n_id = str(getattr(run, "note_ref_id", "") or "").strip()
        href = _safe_href(getattr(run, "hyperlink_url", ""))
        if n_kind and n_id:
            seg = f"<sup>{seg}</sup>"
        elif href:
            seg = f'<a href="{html.escape(href)}">{seg}</a>'
        parts.append(seg)
    return "".join(parts)


def _render_docx_para_for_pdf(
    para: DocxRichParagraph,
    docx_path: str,
    arch: Any,
    available_families: set,
    img_counter: List[int],
    runs_override: Optional[List[DocxRichRun]] = None,
    include_prefix: bool = True,
) -> str:
    """DocxRichParagraph öğesini hizalama, girinti, aralık ve kenarlık ile Story HTML'e çevirir."""
    eff_runs = runs_override if runs_override is not None else (getattr(para, "runs", ()) or ())
    runs_html = "".join(
        _render_docx_run_for_pdf(r, docx_path, arch, available_families, img_counter)
        for r in eff_runs
    )
    list_pref = str(getattr(para, "list_prefix", "") or "") if include_prefix else ""
    content = (f"{_escape_story_text(list_pref)}{runs_html}") if list_pref else runs_html
    if not content:
        content = "&#160;"

    p_css: List[str] = []
    align = str(getattr(para, "align", "left") or "left").lower()
    if align in ("center", "right", "justify"):
        p_css.append(f"text-align:{align}")
    indent_px = int(getattr(para, "indent_left_px", 0) or 0)
    if indent_px > 0:
        p_css.append(f"margin-left:{indent_px * _PX_TO_PT:.1f}pt")
    sp_b = int(getattr(para, "space_before_px", 0) or 0)
    sp_a = int(getattr(para, "space_after_px", 0) or 0)
    if sp_b > 0:
        p_css.append(f"margin-top:{min(48.0, sp_b * _PX_TO_PT):.1f}pt")
    if sp_a > 0:
        p_css.append(f"margin-bottom:{min(48.0, sp_a * _PX_TO_PT):.1f}pt")
    bg = _norm_hex(getattr(para, "bg_hex", ""))
    if bg:
        p_css.append(f"background-color:{bg};padding:3pt 6pt")
    b_bot = _norm_hex(getattr(para, "border_bottom_hex", ""))
    if b_bot:
        bw = max(0.5, min(3.0, int(getattr(para, "border_bottom_px", 1) or 1) * 0.75))
        p_css.append(f"border-bottom:{bw:g}pt solid {b_bot};padding-bottom:2pt")

    lvl = int(getattr(para, "heading_level", 0) or 0)
    if 1 <= lvl <= 6:
        tag = f"h{lvl}"
        if not any("font-size:" in s for s in p_css):
            p_css.append(f"font-size:{_HEADING_DEFAULT_PT.get(lvl, 11.0):g}pt")
    else:
        tag = "p"
    style_attr = f' style="{";".join(p_css)};"' if p_css else ""
    return f"<{tag}{style_attr}>{content}</{tag}>"


def _cell_border_css(tbl: DocxRichTable, cell: DocxRichCell, has_borders: bool) -> str:
    """Tablo hücresinin gerçek kenarlık ve arka plan rengi CSS bildirimlerini üretir."""
    if not has_borders:
        css = ["border:none"]
    else:
        def_col = _norm_hex(getattr(tbl, "border_hex", "")) or _norm_hex(getattr(tbl, "border_inside_h_hex", "")) or "#94A3B8"
        sides = (
            ("top", _norm_hex(getattr(cell, "border_top_hex", "")) or _norm_hex(getattr(cell, "border_hex", "")) or def_col, getattr(cell, "border_top_px", 0) or getattr(tbl, "border_top_px", 1)),
            ("bottom", _norm_hex(getattr(cell, "border_bottom_hex", "")) or _norm_hex(getattr(cell, "border_hex", "")) or def_col, getattr(cell, "border_bottom_px", 0) or getattr(tbl, "border_bottom_px", 1)),
            ("left", _norm_hex(getattr(cell, "border_left_hex", "")) or _norm_hex(getattr(cell, "border_hex", "")) or def_col, getattr(cell, "border_left_px", 0) or getattr(tbl, "border_left_px", 1)),
            ("right", _norm_hex(getattr(cell, "border_right_hex", "")) or _norm_hex(getattr(cell, "border_hex", "")) or def_col, getattr(cell, "border_right_px", 0) or getattr(tbl, "border_right_px", 1)),
        )
        css = [f"border-{s}:{max(0.5, min(2.5, int(px or 1) * 0.6)):g}pt solid {c}" for s, c, px in sides]
    bg = _norm_hex(getattr(cell, "bg_hex", "")) or _norm_hex(getattr(tbl, "bg_hex", ""))
    if bg:
        css.append(f"background-color:{bg}")
    return ";".join(css)


def _render_docx_table_for_pdf(
    tbl: DocxRichTable,
    docx_path: str,
    arch: Any,
    available_families: set,
    img_counter: List[int],
) -> str:
    """DocxRichTable öğesini sütun genişlikleri, gridSpan, kenarlık ve iç içe tablolarla HTML'e çevirir."""
    rows = getattr(tbl, "rows", ()) or ()
    if not rows:
        return ""
    col_count = max(1, max(sum(max(1, int(getattr(c, "grid_span", 1) or 1)) for c in r) for r in rows))
    dxa = list(getattr(tbl, "col_widths_dxa", ()) or ())
    col_pcts: List[float] = []
    if len(dxa) == col_count and sum(dxa) > 0:
        tot = float(sum(dxa))
        col_pcts = [(float(w) / tot) * 100.0 for w in dxa]

    has_borders = bool(
        getattr(tbl, "has_explicit_borders", False)
        or getattr(tbl, "border_hex", "")
        or getattr(tbl, "border_inside_h_hex", "")
        or getattr(tbl, "border_inside_v_hex", "")
        or any(getattr(c, "has_explicit_borders", False) or getattr(c, "border_hex", "") for r in rows for c in r)
    )
    tbl_css = "border-collapse:collapse;width:100%;margin:7pt 0;"

    row_htmls: List[str] = []
    has_hdr = bool(getattr(tbl, "has_header_row", False))
    for r_idx, row in enumerate(rows):
        tag = "th" if (has_hdr and r_idx == 0) else "td"
        col_cursor = 0
        cells_html: List[str] = []
        for cell in row:
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            span_attr = f' colspan="{span}"' if span > 1 else ""
            w_css = ""
            if col_pcts and col_cursor < len(col_pcts):
                pct_sum = sum(col_pcts[col_cursor : col_cursor + span])
                w_css = f"width:{pct_sum:.1f}%;"
            col_cursor += span
            b_css = _cell_border_css(tbl, cell, has_borders)
            if tag == "th" and "background-color" not in b_css:
                b_css += ";background-color:#f1f5f9;font-weight:bold"
            inner_parts: List[str] = []
            blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
            for blk in blocks:
                if isinstance(blk, DocxRichParagraph):
                    inner_parts.append(_render_docx_para_for_pdf(blk, docx_path, arch, available_families, img_counter))
                elif isinstance(blk, DocxRichTable):
                    inner_parts.append(_render_docx_table_for_pdf(blk, docx_path, arch, available_families, img_counter))
            inner = "".join(inner_parts) or "&#160;"
            cells_html.append(f'<{tag}{span_attr} style="{b_css};{w_css}">{inner}</{tag}>')
        row_htmls.append(f"<tr>{''.join(cells_html)}</tr>")
    return f'<table style="{tbl_css}">{"".join(row_htmls)}</table>'


def _build_docx_story_pages(
    rich_doc: DocxRichDocument,
    docx_path: str,
    arch: Any,
    available_families: set,
) -> List[str]:
    """DocxRichDocument nesnesini yalnızca gerçek manuel sayfa sonlarından bölerek Story HTML listesi üretir."""
    img_counter = [0]
    pages: List[List[str]] = [[]]
    aux_items = list(getattr(rich_doc, "aux_items", ()) or ())

    headers = [a for a in aux_items if str(getattr(a, "kind", "")).lower() == "header"]
    if headers:
        h_inner = "".join(
            _render_docx_para_for_pdf(p, docx_path, arch, available_families, img_counter)
            for a in headers for p in (getattr(a, "paragraphs", ()) or ())
        )
        if h_inner:
            pages[-1].append(f'<div class="hdr-box">{h_inner}</div>')

    for el in (getattr(rich_doc, "elements", ()) or ()):
        if isinstance(el, DocxRichParagraph):
            if getattr(el, "page_break_before", False) and pages[-1]:
                pages.append([])
            runs = list(getattr(el, "runs", ()) or ())
            if any(_is_manual_page_break(r) for r in runs):
                segments: List[List[DocxRichRun]] = [[]]
                for r in runs:
                    if _is_manual_page_break(r):
                        segments.append([])
                    elif not getattr(r, "is_page_break", False):
                        segments[-1].append(r)
                for seg_idx, seg_runs in enumerate(segments):
                    if seg_idx > 0 and pages[-1]:
                        pages.append([])
                    has_content = any(
                        bool(str(getattr(r, "text", "") or "")) or bool(str(getattr(r, "image_media_path", "") or "").strip())
                        for r in seg_runs
                    ) or (seg_idx == 0 and bool(str(getattr(el, "list_prefix", "") or "")))
                    if has_content:
                        pages[-1].append(
                            _render_docx_para_for_pdf(
                                el, docx_path, arch, available_families, img_counter,
                                runs_override=seg_runs, include_prefix=(seg_idx == 0),
                            )
                        )
            else:
                pages[-1].append(_render_docx_para_for_pdf(el, docx_path, arch, available_families, img_counter))
            if getattr(el, "page_break_after", False) and pages[-1]:
                pages.append([])
        elif isinstance(el, DocxRichTable):
            pages[-1].append(_render_docx_table_for_pdf(el, docx_path, arch, available_families, img_counter))

    tail_aux = [a for a in aux_items if str(getattr(a, "kind", "")).lower() != "header"]
    if tail_aux:
        lines: List[str] = ['<div class="aux-box">']
        for aux in tail_aux:
            kind = str(getattr(aux, "kind", "") or "").lower()
            nid = str(getattr(aux, "note_id", "") or "").strip()
            badge = str(getattr(aux, "section_label", "") or kind.title())
            if kind == "comment":
                meta = " • ".join(b for b in (getattr(aux, "author", ""), getattr(aux, "date", "")) if b)
                badge = f"{badge} • {meta}" if meta else badge
            elif kind in ("footnote", "endnote") and nid:
                badge = f"{badge} {nid}"
            for p in (getattr(aux, "paragraphs", ()) or ()):
                txt = str(getattr(p, "plain_text", "") or "").strip()
                if txt:
                    lines.append(f'<p><span class="aux-tag">[{html.escape(badge)}]</span> {_escape_story_text(txt)}</p>')
        lines.append("</div>")
        if len(lines) > 2:
            pages[-1].append("".join(lines))

    inline_set = set(getattr(rich_doc, "inline_media_paths", ()) or ())
    unplaced = [m for m in (getattr(rich_doc, "media", ()) or ()) if getattr(m, "is_previewable_image", False) and m.media_path not in inline_set]
    if unplaced and docx_path and os.path.isfile(docx_path):
        gal: List[str] = ['<div class="aux-box"><p><span class="aux-tag">Gömülü Görseller</span></p>']
        for m_item in unplaced[:20]:
            raw = read_docx_media_bytes(docx_path, m_item.media_path)
            if raw:
                norm_bytes, norm_ext = _normalize_image_bytes_for_story(raw, m_item.ext or ".png")
                arc_name = f"docx_extra_{img_counter[0]}{norm_ext}"
                img_counter[0] += 1
                try:
                    arch.add(norm_bytes, arc_name)
                    gal.append(f'<p><img src="{arc_name}" style="max-width:100%;height:auto;"/></p>')
                except Exception:
                    continue
        gal.append("</div>")
        if len(gal) > 2:
            pages[-1].append("".join(gal))

    result = [
        "<html><head><meta charset='utf-8'></head><body>" + "\n".join(ch) + "</body></html>"
        for ch in pages if ch
    ]
    return result or ["<html><head><meta charset='utf-8'></head><body><p>&#160;</p></body></html>"]


def export_docx_to_pdf_file(
    docx_path: str,
    dest_pdf_path: str,
    rich_doc: Optional[DocxRichDocument] = None,
    title: str = "",
) -> Tuple[bool, int, str]:
    """Word (.docx) belgesini MS Word olmadan PyMuPDF Story ile yüksek sadakatli aranabilir A4 PDF'e çevirir."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    if rich_doc is None:
        if not docx_path or not os.path.isfile(docx_path):
            return False, 0, f"Word dosyası bulunamadı: {docx_path}"
        rich_doc = parse_docx_rich_document(docx_path, include_media=True)
    if getattr(rich_doc, "error", ""):
        return False, 0, f"Word belgesi okunamadı: {rich_doc.error}"

    arch, font_css, avail_fams = _build_font_archive(default_family="IBCalibri")
    html_pages = _build_docx_story_pages(rich_doc, docx_path, arch, avail_fams)
    css_str = _build_docx_pdf_css(font_css)
    doc_title = title or os.path.splitext(os.path.basename(docx_path or dest_pdf_path))[0] or "Word Belgesi"
    return _render_story_to_pdf(
        html_pages, css_str, arch, dest_pdf_path, title=doc_title, creator="Intelligent Backup DOCX-to-PDF"
    )


def _build_light_print_css(font_css: str) -> str:
    """HTML ve Markdown belgelerini koyu tema yerine temiz açık zeminli A4 PDF'e dökmek için CSS üretir."""
    return (
        font_css
        + "\n"
        + "body{background:#ffffff;color:#111827;font-size:10.5pt;line-height:1.45;}\n"
        + "h1,h2,h3,h4,h5,h6{color:#0f172a;border-bottom:0.75pt solid #cbd5e1;padding-bottom:2pt;margin-top:12pt;margin-bottom:5pt;}\n"
        + "h1{font-size:18pt;} h2{font-size:14.5pt;} h3{font-size:12.5pt;} h4{font-size:11pt;}\n"
        + "p{margin-top:0;margin-bottom:6pt;}\n"
        + "a{color:#1d4ed8;text-decoration:underline;}\n"
        + "code{font-family:IBConsolas,monospace;background:#f1f5f9;color:#0f172a;padding:1pt 3pt;font-size:9.2pt;}\n"
        + "pre{font-family:IBConsolas,monospace;background:#f8fafc;color:#0f172a;border:0.7pt solid #cbd5e1;padding:7pt 9pt;font-size:8.8pt;white-space:pre-wrap;}\n"
        + "pre code{background:none;border:0;padding:0;}\n"
        + "blockquote{border-left:3pt solid #2563eb;background:#f8fafc;color:#334155;margin:8pt 0;padding:5pt 10pt;}\n"
        + ".callout{border-left:3pt solid #2563eb;background:#eff6ff;color:#1e293b;margin:8pt 0;padding:6pt 10pt;}\n"
        + "table{border-collapse:collapse;width:100%;margin:8pt 0;font-size:9.5pt;}\n"
        + "th,td{border:0.7pt solid #cbd5e1;padding:4pt 6pt;text-align:left;vertical-align:top;}\n"
        + "th{background:#f1f5f9;color:#0f172a;font-weight:bold;}\n"
        + "img{max-width:100%;height:auto;}\n"
        + "hr{border:none;border-top:0.75pt solid #cbd5e1;margin:10pt 0;}\n"
        + "li.task{list-style:none;}\n"
    )


def export_html_to_pdf(
    html_str: str,
    dest_pdf_path: str,
    title: str = "HTML Belgesi",
    base_dir: str = "",
    force_light_print_css: bool = True,
) -> Tuple[bool, int, str]:
    """HTML metnini gömülü base64 veya yerel görselleriyle birlikte aranabilir A4 PDF olarak kaydeder."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    raw = str(html_str or "")
    m_body = _BODY_INNER_RE.search(raw)
    body_html = m_body.group(1) if m_body else raw
    if force_light_print_css:
        body_html = _STYLE_BLOCK_RE.sub("", body_html)
        # Koyu arka planlı callout inline stillerini baskı dostu açık görünüme yumuşat
        body_html = re.sub(r'background\s*:\s*#(?:1f3a5f|1b3a24|3b2354|4a3b10|4a1c1c)\s*;?', "background:#f1f5f9;", body_html, flags=re.I)
    body_html = body_html.replace("\t", "&#160;&#160;&#160;&#160;")

    arch, font_css, _avail = _build_font_archive(default_family="IBSegoe")
    packed_body = _pack_html_images_for_story(body_html, arch, base_dir=base_dir)
    final_html = f"<html><head><meta charset='utf-8'></head><body>{packed_body}</body></html>"
    css_str = _build_light_print_css(font_css)
    return _render_story_to_pdf(
        [final_html], css_str, arch, dest_pdf_path, title=title, creator="Intelligent Backup HTML-to-PDF"
    )


def export_html_file_to_pdf(html_path: str, dest_pdf_path: str, title: str = "") -> Tuple[bool, int, str]:
    """Diskteki bir .html/.htm dosyasını okuyup göreli görselleriyle aranabilir A4 PDF'e çevirir."""
    if not html_path or not os.path.isfile(html_path):
        return False, 0, f"HTML dosyası bulunamadı: {html_path}"
    try:
        with open(html_path, "r", encoding="utf-8", errors="replace") as fh:
            html_str = fh.read()
    except OSError as exc:
        return False, 0, f"HTML dosyası okunamadı: {exc}"
    base_dir = os.path.dirname(os.path.abspath(html_path))
    doc_title = title or os.path.splitext(os.path.basename(html_path))[0] or "HTML Belgesi"
    return export_html_to_pdf(html_str, dest_pdf_path, title=doc_title, base_dir=base_dir, force_light_print_css=True)


def export_markdown_text_to_pdf(
    md_text: str,
    dest_pdf_path: str,
    title: str = "Markdown Belgesi",
    base_dir: str = "",
) -> Tuple[bool, int, str]:
    """Markdown metnini açık tema baskı CSS'iyle aranabilir A4 PDF dosyasına dönüştürür."""
    from ib_ui.viewers.ib_md_productivity import convert_markdown_to_html

    html_doc = convert_markdown_to_html(str(md_text or ""), title=title, base_dir=base_dir)
    return export_html_to_pdf(html_doc, dest_pdf_path, title=title, base_dir=base_dir, force_light_print_css=True)


def export_markdown_file_to_pdf(md_path: str, dest_pdf_path: str, title: str = "") -> Tuple[bool, int, str]:
    """Diskteki bir .md/.markdown dosyasını okuyup göreli görselleriyle aranabilir A4 PDF'e çevirir."""
    if not md_path or not os.path.isfile(md_path):
        return False, 0, f"Markdown dosyası bulunamadı: {md_path}"
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as fh:
            md_text = fh.read()
    except OSError as exc:
        return False, 0, f"Markdown dosyası okunamadı: {exc}"
    base_dir = os.path.dirname(os.path.abspath(md_path))
    doc_title = title or os.path.splitext(os.path.basename(md_path))[0] or "Markdown Belgesi"
    return export_markdown_text_to_pdf(md_text, dest_pdf_path, title=doc_title, base_dir=base_dir)
