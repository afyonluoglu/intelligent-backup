"""UDF (.udf) belgelerinden ek kütüphanesiz (PyMuPDF Story) doğrudan aranabilir Türkçe A4 PDF üretir."""

import html
import io
import os
from typing import Any, Dict, List, Tuple

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from ib_core.ib_udf_parser import UdfDocument, UdfParagraph, UdfTable

_WIN_FONTS_DIR = r"C:\Windows\Fonts"
_MAX_STORY_PAGES = 500

_FONT_FACE_SPECS = (
    ("IBTimes", "normal", "normal", "times.ttf"),
    ("IBTimes", "bold", "normal", "timesbd.ttf"),
    ("IBTimes", "normal", "italic", "timesi.ttf"),
    ("IBTimes", "bold", "italic", "timesbi.ttf"),
    ("IBArial", "normal", "normal", "arial.ttf"),
    ("IBArial", "bold", "normal", "arialbd.ttf"),
    ("IBArial", "normal", "italic", "ariali.ttf"),
    ("IBArial", "bold", "italic", "arialbi.ttf"),
    ("IBSegoe", "normal", "normal", "segoeui.ttf"),
    ("IBSegoe", "bold", "normal", "segoeuib.ttf"),
)


def _map_udf_font_family(family_name: str, available_families: set) -> str:
    """UDF font adını kayıtlı @font-face ailesine eşler."""
    low = str(family_name or "").strip().lower()
    if "arial" in low or "helvetica" in low or "calibri" in low:
        if "IBArial" in available_families:
            return "IBArial"
    if "segoe" in low or "tahoma" in low or "verdana" in low:
        if "IBSegoe" in available_families:
            return "IBSegoe"
    if "IBTimes" in available_families:
        return "IBTimes"
    if available_families:
        return sorted(available_families)[0]
    return "serif"


def _build_story_archive_and_font_css(doc: UdfDocument) -> Tuple[Any, str, set, Dict[str, str]]:
    """Windows TrueType fontlarını ve gömülü UDF görsellerini fitz.Archive nesnesine ekler."""
    has_win_fonts = os.path.isdir(_WIN_FONTS_DIR)
    arch = fitz.Archive(_WIN_FONTS_DIR) if has_win_fonts else fitz.Archive()
    available_families = set()
    css_parts: List[str] = []

    if has_win_fonts:
        for fam, weight, style, fname in _FONT_FACE_SPECS:
            if os.path.isfile(os.path.join(_WIN_FONTS_DIR, fname)):
                available_families.add(fam)
                css_parts.append(
                    f"@font-face{{font-family:{fam};font-weight:{weight};"
                    f"font-style:{style};src:url({fname});}}"
                )

    img_name_map: Dict[str, str] = {}
    for idx, img_obj in enumerate(getattr(doc, "images", ()) or ()):
        img_id = str(getattr(img_obj, "image_id", "") or "")
        raw = getattr(img_obj, "data_bytes", b"") or b""
        if not img_id or not raw:
            continue
        ext = str(getattr(img_obj, "mime_ext", ".png") or ".png").lower()
        if not ext.startswith("."):
            ext = "." + ext
        safe_name = f"udf_img_{idx}{ext}"
        try:
            arch.add(raw, safe_name)
            img_name_map[img_id] = safe_name
        except Exception:
            continue

    base_fam = _map_udf_font_family("Times New Roman", available_families)
    css_parts.extend([
        f"body{{font-family:{base_fam},serif;font-size:11pt;color:#111827;margin:0;padding:0;line-height:1.35;}}",
        "p{margin-top:0;margin-bottom:5pt;white-space:pre-wrap;}",
        "table{border-collapse:collapse;width:100%;margin:8pt 0;font-size:10pt;}",
        "td,th{padding:4pt 5pt;vertical-align:top;text-align:left;}",
        "img{max-width:100%;height:auto;}",
    ])
    return arch, "\n".join(css_parts), available_families, img_name_map


def _escape_story_text(text: str) -> str:
    """Metindeki sekmeleri ve HTML özel karakterlerini düzeni bozmadan kaçırır."""
    escaped = html.escape(str(text or ""))
    # Sekme durakları için güvenli boşluk genişletmesi (fitz.Story tab çökmesini önler)
    return escaped.replace("\t", "&#160;&#160;&#160;&#160;")


def _render_story_paragraph(
    para: UdfParagraph,
    available_families: set,
    img_name_map: Dict[str, str],
) -> str:
    """Tek bir UdfParagraph öğesini hizalama, girinti ve run biçimleriyle HTML paragrafa çevirir."""
    align = str(getattr(para, "alignment", "left") or "left").lower()
    if align not in ("left", "center", "right", "justify"):
        align = "left"

    p_css: List[str] = []
    if align != "left":
        p_css.append(f"text-align:{align}")
    l_ind = float(getattr(para, "left_indent_pt", 0.0) or 0.0)
    r_ind = float(getattr(para, "right_indent_pt", 0.0) or 0.0)
    f_ind = float(getattr(para, "first_line_indent_pt", 0.0) or 0.0)
    hanging = float(getattr(para, "hanging_pt", 0.0) or 0.0)
    eff_first = f_ind - hanging
    sp_above = float(getattr(para, "space_above_pt", 0.0) or 0.0)
    sp_below = float(getattr(para, "space_below_pt", 0.0) or 0.0)
    ln_sp = float(getattr(para, "line_spacing", 0.0) or 0.0)

    if l_ind > 0:
        p_css.append(f"margin-left:{l_ind:g}pt")
    if r_ind > 0:
        p_css.append(f"margin-right:{r_ind:g}pt")
    if abs(eff_first) >= 0.5:
        p_css.append(f"text-indent:{eff_first:g}pt")
    if sp_above > 0:
        p_css.append(f"margin-top:{sp_above:g}pt")
    p_css.append(f"margin-bottom:{max(0.0, sp_below) if sp_below > 0 else 4.0:g}pt")
    if 0.8 <= ln_sp <= 3.0:
        p_css.append(f"line-height:{ln_sp:.2f}")

    parts: List[str] = []
    for r in (getattr(para, "runs", ()) or ()):
        img_id = str(getattr(r, "image_id", "") or "")
        if img_id:
            arc_name = img_name_map.get(img_id)
            if arc_name:
                parts.append(f'<img src="{arc_name}"/>')
            continue

        raw_txt = str(getattr(r, "text", "") or "")
        if not raw_txt:
            continue
        seg = _escape_story_text(raw_txt)
        r_css: List[str] = []
        fam = str(getattr(r, "family", "") or "").strip()
        if fam:
            r_css.append(f"font-family:{_map_udf_font_family(fam, available_families)},serif")
        sz = int(getattr(r, "size", 0) or 0)
        if sz > 0:
            r_css.append(f"font-size:{sz}pt")
        fg = str(getattr(r, "fg_hex", "") or "").strip()
        if fg:
            r_css.append(f"color:{html.escape(fg)}")
        bg = str(getattr(r, "bg_hex", "") or "").strip()
        if bg:
            r_css.append(f"background-color:{html.escape(bg)}")
        if r_css:
            seg = f'<span style="{";".join(r_css)}">{seg}</span>'
        if getattr(r, "underline", False):
            seg = f"<u>{seg}</u>"
        if getattr(r, "italic", False):
            seg = f"<em>{seg}</em>"
        if getattr(r, "bold", False):
            seg = f"<strong>{seg}</strong>"
        parts.append(seg)

    inner = "".join(parts) or "&#160;"
    style_attr = f' style="{";".join(p_css)};"' if p_css else ""
    return f"<p{style_attr}>{inner}</p>"


def _render_story_table(
    tbl: UdfTable,
    available_families: set,
    img_name_map: Dict[str, str],
) -> str:
    """UdfTable öğesini kenarlık stili ve oransal sütun genişlikleriyle HTML tabloya çevirir."""
    b_style = str(getattr(tbl, "border_style", "borderCell") or "borderCell")
    if b_style == "borderNone":
        tbl_css = "border:none;"
        cell_border = "border:none;"
    elif b_style == "borderRow":
        tbl_css = ""
        cell_border = "border-top:0.8pt solid #94a3b8;border-bottom:0.8pt solid #94a3b8;"
    elif b_style == "borderTable":
        tbl_css = "border:0.8pt solid #64748b;"
        cell_border = "border:none;"
    else:
        tbl_css = ""
        cell_border = "border:0.8pt solid #94a3b8;"

    col_spans = list(getattr(tbl, "column_spans", ()) or ())
    total_w = float(sum(col_spans)) if col_spans else 0.0

    rows_html: List[str] = []
    for row in (getattr(tbl, "rows", ()) or ()):
        tds: List[str] = []
        for c_idx, cell_paras in enumerate(row):
            w_css = ""
            if total_w > 0 and c_idx < len(col_spans) and col_spans[c_idx] > 0:
                w_css = f"width:{(float(col_spans[c_idx]) / total_w) * 100.0:.1f}%;"
            inner = "".join(
                _render_story_paragraph(cp, available_families, img_name_map)
                for cp in (cell_paras or ())
            ) or "&#160;"
            tds.append(f'<td style="{cell_border}{w_css}">{inner}</td>')
        rows_html.append(f"<tr>{''.join(tds)}</tr>")

    style_attr = f' style="{tbl_css}"' if tbl_css else ""
    return f"<table{style_attr}>{''.join(rows_html)}</table>"


def _build_udf_story_html(
    doc: UdfDocument,
    available_families: set,
    img_name_map: Dict[str, str],
) -> str:
    """UdfDocument içeriğini PyMuPDF Story düzen motoru için tam HTML belgesine dönüştürür."""
    parts: List[str] = []
    elements = getattr(doc, "elements", None)
    if elements:
        for elem in elements:
            if isinstance(elem, UdfParagraph):
                parts.append(_render_story_paragraph(elem, available_families, img_name_map))
            elif isinstance(elem, UdfTable):
                parts.append(_render_story_table(elem, available_families, img_name_map))
    else:
        for line in str(getattr(doc, "raw_text", "") or "").splitlines():
            parts.append(f"<p>{_escape_story_text(line) or '&#160;'}</p>")
    return "<html><head><meta charset='utf-8'></head><body>" + "\n".join(parts) + "</body></html>"


def _clamp_margin(val: Any, default_pt: float = 42.0) -> float:
    """PDF sayfa kenar boşluğunu güvenli aralıkta (18–140 pt) sınırlar."""
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default_pt
    if num <= 0:
        return default_pt
    return max(18.0, min(140.0, num))


def export_udf_to_pdf(
    doc: UdfDocument,
    dest_path: str,
    title: str = "UDF Belgesi",
) -> Tuple[bool, int, str]:
    """UDF belgesini PyMuPDF Story ile doğrudan seçilebilir/aranabilir Türkçe A4 PDF'e kaydeder."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    if doc is None:
        return False, 0, "Dışa aktarılacak UDF belgesi bulunamadı."
    if not dest_path:
        return False, 0, "Hedef PDF dosya yolu belirtilmedi."

    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    pf = getattr(doc, "page_format", None)
    m_top = _clamp_margin(getattr(pf, "top_margin_pt", 42.0) if pf is not None else 42.0)
    m_right = _clamp_margin(getattr(pf, "right_margin_pt", 42.0) if pf is not None else 42.0)
    m_bottom = _clamp_margin(getattr(pf, "bottom_margin_pt", 42.0) if pf is not None else 42.0)
    m_left = _clamp_margin(getattr(pf, "left_margin_pt", 42.0) if pf is not None else 42.0)

    try:
        arch, css_str, avail_fams, img_map = _build_story_archive_and_font_css(doc)
        html_str = _build_udf_story_html(doc, avail_fams, img_map)
        story = fitz.Story(html=html_str, user_css=css_str, archive=arch)

        out_buf = io.BytesIO()
        writer = fitz.DocumentWriter(out_buf)
        mediabox = fitz.paper_rect("a4")
        where = mediabox + (m_left, m_top, -m_right, -m_bottom)

        more = 1
        page_count = 0
        while more and page_count < _MAX_STORY_PAGES:
            dev = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(dev)
            writer.end_page()
            page_count += 1
        writer.close()

        pdf_doc = fitz.open(stream=out_buf.getvalue(), filetype="pdf")
        try:
            pdf_doc.set_metadata({
                "title": str(title or "UDF Belgesi"),
                "creator": "Intelligent Backup UDF-to-PDF",
            })
            pdf_doc.save(dest_path, garbage=3, deflate=True)
            final_pages = int(pdf_doc.page_count or page_count)
        finally:
            pdf_doc.close()

        return True, final_pages, ""
    except Exception as exc:
        return False, 0, f"PDF oluşturulamadı: {exc}"
