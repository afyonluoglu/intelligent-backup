"""UDF (.udf) belgeleri için biçimli HTML (CF_HTML), A4 baskı/PDF HTML ve tablo (TSV/CSV/MD) dışa aktarım motoru."""

import base64
import csv
import html
import os
import re
from typing import Dict, List
from xml.sax.saxutils import escape as xml_escape
import zipfile

from ib_core.ib_udf_parser import UdfDocument, UdfParagraph, UdfTable

_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _image_mime_from_ext(ext: str) -> str:
    """Görsel dosya uzantısına karşılık gelen MIME türünü döndürür."""
    low = str(ext or ".png").lower()
    if low in (".jpg", ".jpeg"):
        return "image/jpeg"
    if low == ".gif":
        return "image/gif"
    if low == ".bmp":
        return "image/bmp"
    if low == ".webp":
        return "image/webp"
    return "image/png"


def _render_paragraph_html(para: UdfParagraph, image_map: Dict[str, object], embed_images: bool) -> str:
    """UdfParagraph öğesini satır içi CSS ve isteğe bağlı gömülü görsellerle HTML paragrafına çevirir."""
    align = para.alignment if para.alignment in ("left", "center", "right") else "left"
    p_css: List[str] = []
    if align != "left":
        p_css.append(f"text-align:{align}")
    l_ind = float(getattr(para, "left_indent_pt", 0.0) or 0.0)
    f_ind = float(getattr(para, "first_line_indent_pt", 0.0) or 0.0)
    if l_ind > 0:
        p_css.append(f"margin-left:{l_ind:g}pt")
    if f_ind != 0:
        p_css.append(f"text-indent:{f_ind:g}pt")
    p_css.append("margin-top:0;margin-bottom:6pt")

    parts: List[str] = []
    for r in (para.runs or ()):
        if getattr(r, "image_id", ""):
            if embed_images and r.image_id in image_map:
                img_obj = image_map[r.image_id]
                raw = getattr(img_obj, "data_bytes", b"") or b""
                if raw:
                    mime = _image_mime_from_ext(getattr(img_obj, "mime_ext", ".png"))
                    b64 = base64.b64encode(raw).decode("ascii")
                    w_pt = float(getattr(img_obj, "width_pt", 0.0) or 0.0)
                    style_w = f' style="max-width:100%;width:{w_pt:g}pt;height:auto;"' if w_pt > 0 else ' style="max-width:100%;height:auto;"'
                    parts.append(f'<img src="data:{mime};base64,{b64}"{style_w} alt="Görsel">')
            continue

        txt = str(getattr(r, "text", "") or "")
        if not txt:
            continue
        seg = html.escape(txt)
        css: List[str] = []
        fam = str(getattr(r, "family", "") or "").strip()
        if fam:
            css.append(f"font-family:'{html.escape(fam)}',sans-serif")
        sz = int(getattr(r, "size", 0) or 0)
        if sz > 0:
            css.append(f"font-size:{sz}pt")
        fg = str(getattr(r, "fg_hex", "") or "").strip()
        if fg:
            css.append(f"color:{html.escape(fg)}")
        bg = str(getattr(r, "bg_hex", "") or "").strip()
        if bg:
            css.append(f"background-color:{html.escape(bg)}")
        if css:
            seg = f'<span style="{";".join(css)}">{seg}</span>'
        if getattr(r, "underline", False):
            seg = f"<u>{seg}</u>"
        if getattr(r, "italic", False):
            seg = f"<em>{seg}</em>"
        if getattr(r, "bold", False):
            seg = f"<strong>{seg}</strong>"
        parts.append(seg)

    inner = "".join(parts) or "&nbsp;"
    return f'<p style="{";".join(p_css)};">{inner}</p>'


def _render_table_html(tbl: UdfTable, image_map: Dict[str, object], embed_images: bool) -> str:
    """UdfTable öğesini kenarlık stili ve sütun genişlikleriyle HTML tablosuna çevirir."""
    border_style = str(getattr(tbl, "border_style", "borderCell") or "borderCell")
    if border_style == "borderNone":
        tbl_css = "border-collapse:collapse;width:100%;margin:10pt 0;border:none;"
        cell_border = "border:none;"
    elif border_style == "borderRow":
        tbl_css = "border-collapse:collapse;width:100%;margin:10pt 0;"
        cell_border = "border-top:1px solid #94a3b8;border-bottom:1px solid #94a3b8;"
    elif border_style == "borderTable":
        tbl_css = "border-collapse:collapse;width:100%;margin:10pt 0;border:1px solid #64748b;"
        cell_border = "border:none;"
    else:
        tbl_css = "border-collapse:collapse;width:100%;margin:10pt 0;"
        cell_border = "border:1px solid #94a3b8;"

    col_spans = list(getattr(tbl, "column_spans", ()) or ())
    total_w = float(sum(col_spans)) if col_spans else 0.0

    rows_html: List[str] = []
    for r_idx, row in enumerate(tbl.rows or ()):
        tag = "th" if r_idx == 0 else "td"
        th_bg = "background:#f1f5f9;font-weight:700;" if tag == "th" else ""
        tds: List[str] = []
        for c_idx, cell_paras in enumerate(row):
            w_css = ""
            if total_w > 0 and c_idx < len(col_spans) and col_spans[c_idx] > 0:
                pct = (float(col_spans[c_idx]) / total_w) * 100.0
                w_css = f"width:{pct:.1f}%;"
            c_inner = "".join(_render_paragraph_html(cp, image_map, embed_images) for cp in (cell_paras or ()))
            tds.append(
                f'<{tag} style="{cell_border}{th_bg}{w_css}padding:5pt 6pt;text-align:left;vertical-align:top;">'
                f"{c_inner or '&nbsp;'}</{tag}>"
            )
        rows_html.append(f"<tr>{''.join(tds)}</tr>")
    return f'<table style="{tbl_css}">{"".join(rows_html)}</table>'


def udf_document_to_html_fragment(doc: UdfDocument, embed_images: bool = False) -> str:
    """UDF belgesini Word, Outlook ve yazdırma uyumlu temiz HTML parçasına dönüştürür."""
    if doc is None:
        return ""
    image_map = {img.image_id: img for img in (getattr(doc, "images", ()) or ()) if getattr(img, "image_id", "")}
    parts: List[str] = []
    if getattr(doc, "elements", None):
        for elem in doc.elements:
            if isinstance(elem, UdfParagraph):
                parts.append(_render_paragraph_html(elem, image_map, embed_images))
            elif isinstance(elem, UdfTable):
                parts.append(_render_table_html(elem, image_map, embed_images))
    else:
        for line in (getattr(doc, "raw_text", "") or "").splitlines():
            esc = html.escape(line) or "&nbsp;"
            parts.append(f'<p style="margin-top:0;margin-bottom:6pt;">{esc}</p>')
    return "\n".join(parts)


def export_udf_printable_html(
    doc: UdfDocument,
    dest_path: str,
    title: str = "UDF Belgesi",
    auto_print: bool = True,
) -> str:
    """UDF belgesini A4 @page baskı CSS'li HTML dosyası olarak kaydeder (tarayıcıdan yazdırma / PDF)."""
    pf = getattr(doc, "page_format", None)
    if pf is not None:
        m_top = f"{max(12.0, float(getattr(pf, 'top_margin_pt', 42.0) or 42.0)):g}pt"
        m_right = f"{max(12.0, float(getattr(pf, 'right_margin_pt', 42.0) or 42.0)):g}pt"
        m_bottom = f"{max(12.0, float(getattr(pf, 'bottom_margin_pt', 42.0) or 42.0)):g}pt"
        m_left = f"{max(12.0, float(getattr(pf, 'left_margin_pt', 42.0) or 42.0)):g}pt"
        page_margin = f"{m_top} {m_right} {m_bottom} {m_left}"
    else:
        page_margin = "20mm"

    body_html = udf_document_to_html_fragment(doc, embed_images=True)
    print_script = (
        "<script>window.addEventListener('load',function(){setTimeout(function(){window.print();},180);});</script>"
        if auto_print
        else ""
    )
    html_doc = (
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>"
        f"<title>{html.escape(str(title or 'UDF Belgesi'))}</title>"
        "<style>"
        f"@page{{size:A4;margin:{page_margin};}}"
        "body{font-family:'Segoe UI',Arial,sans-serif;background:#e5e7eb;color:#111827;"
        "margin:0;padding:24px;line-height:1.45;font-size:11pt;}"
        ".sheet{max-width:210mm;min-height:297mm;margin:0 auto;background:#ffffff;"
        "padding:18mm 18mm;box-shadow:0 2px 14px rgba(0,0,0,.14);box-sizing:border-box;}"
        "p{white-space:pre-wrap;}"
        "table{font-size:10pt;}"
        "tr{page-break-inside:avoid;}"
        "@media print{body{background:#fff;padding:0;}"
        ".sheet{max-width:none;min-height:0;padding:0;box-shadow:none;}}"
        "</style></head><body>"
        f"<div class='sheet'>{body_html}</div>{print_script}</body></html>"
    )
    out_dir = os.path.dirname(dest_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(html_doc)
    return dest_path


def iter_udf_tables(doc: UdfDocument) -> List[UdfTable]:
    """UDF belgesindeki tüm UdfTable öğelerini belge sırasıyla döndürür."""
    if doc is None:
        return []
    return [el for el in (getattr(doc, "elements", ()) or ()) if isinstance(el, UdfTable)]


def udf_table_to_matrix(tbl: UdfTable) -> List[List[str]]:
    """UdfTable hücrelerini tek satırlık temiz metinlerden oluşan satır×sütun matrisine çevirir."""
    if tbl is None:
        return []
    matrix: List[List[str]] = []
    for row in (getattr(tbl, "rows", ()) or ()):
        out_row: List[str] = []
        for cell_paras in row:
            parts = [p.plain_text.strip() for p in (cell_paras or ()) if getattr(p, "plain_text", "").strip()]
            joined = " ".join(" ".join(parts).replace("\t", " ").splitlines()).strip()
            out_row.append(joined)
        matrix.append(out_row)
    return matrix


def format_udf_table_as_tsv(tbl: UdfTable) -> str:
    """UdfTable içeriğini Excel'e doğrudan yapıştırılabilir TSV (sekme ayrılmış) metnine çevirir."""
    matrix = udf_table_to_matrix(tbl)
    return "\n".join("\t".join(row) for row in matrix)


def format_udf_table_as_markdown(tbl: UdfTable) -> str:
    """UdfTable içeriğini boru (|) karakterleri kaçışlı GFM Markdown tablosuna çevirir."""
    matrix = udf_table_to_matrix(tbl)
    if not matrix:
        return ""
    col_cnt = max(len(r) for r in matrix)
    if col_cnt == 0:
        return ""

    def _esc_md(val: str) -> str:
        return str(val or "").replace("|", r"\|").replace("\n", " ")

    norm = [r + [""] * (col_cnt - len(r)) for r in matrix]
    header = "| " + " | ".join(_esc_md(c) for c in norm[0]) + " |"
    sep = "| " + " | ".join("---" for _ in range(col_cnt)) + " |"
    body = ["| " + " | ".join(_esc_md(c) for c in row) + " |" for row in norm[1:]]
    return "\n".join([header, sep] + body)


def export_udf_table_to_csv(tbl: UdfTable, dest_path: str) -> str:
    """UdfTable içeriğini Excel uyumlu UTF-8 BOM (utf-8-sig) CSV dosyası olarak kaydeder."""
    matrix = udf_table_to_matrix(tbl)
    out_dir = os.path.dirname(dest_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerows(matrix)
    return dest_path


def _xml_clean(text: str) -> str:
    """Metindeki geçersiz XML kontrol karakterlerini temizleyip XML kaçışlaması uygular."""
    return xml_escape(_XML_CTRL_RE.sub("", str(text or "")))


def _is_md_heading_para(para: UdfParagraph) -> bool:
    """Paragrafın Markdown başlığı olarak işaretlenmeye uygun kısa kalın veya ortalı başlık olup olmadığını döndürür."""
    plain = (para.plain_text or "").strip()
    if not plain or len(plain) > 110 or "\n" in plain:
        return False
    non_empty = [r for r in (para.runs or ()) if getattr(r, "text", "").strip()]
    if not non_empty:
        return False
    return all(getattr(r, "bold", False) for r in non_empty) or para.alignment == "center"


def export_udf_as_markdown(doc: UdfDocument, dest_path: str) -> str:
    """UDF belgesini başlık, biçim ve GFM tablolarını koruyarak Markdown (.md) olarak kaydeder."""
    blocks: List[str] = []
    if doc is not None and getattr(doc, "elements", None):
        for elem in doc.elements:
            if isinstance(elem, UdfParagraph):
                plain = (elem.plain_text or "").strip()
                if not plain:
                    continue
                if _is_md_heading_para(elem):
                    blocks.append(f"## {plain}")
                    continue
                run_parts: List[str] = []
                for r in (elem.runs or ()):
                    t = str(getattr(r, "text", "") or "")
                    if not t:
                        continue
                    core = t.strip()
                    if not core:
                        run_parts.append(t)
                        continue
                    lead = t[: len(t) - len(t.lstrip())]
                    trail = t[len(t.rstrip()) :]
                    seg = core
                    if getattr(r, "underline", False):
                        seg = f"<u>{seg}</u>"
                    if getattr(r, "italic", False):
                        seg = f"*{seg}*"
                    if getattr(r, "bold", False):
                        seg = f"**{seg}**"
                    run_parts.append(f"{lead}{seg}{trail}")
                joined = "".join(run_parts).strip()
                if joined:
                    blocks.append(joined)
            elif isinstance(elem, UdfTable):
                md_tbl = format_udf_table_as_markdown(elem)
                if md_tbl:
                    blocks.append(md_tbl)
    elif doc is not None and getattr(doc, "raw_text", ""):
        for line in doc.raw_text.splitlines():
            if line.strip():
                blocks.append(line.strip())

    out_dir = os.path.dirname(dest_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write("\n\n".join(blocks) + ("\n" if blocks else ""))
    return dest_path


def _udf_para_to_ooxml(para: UdfParagraph) -> str:
    """UdfParagraph öğesini OOXML <w:p> paragraf XML parçasına dönüştürür."""
    align = para.alignment if para.alignment in ("left", "center", "right") else "left"
    ppr_parts: List[str] = []
    if align != "left":
        ppr_parts.append(f'<w:jc w:val="{align}"/>')
    l_ind = float(getattr(para, "left_indent_pt", 0.0) or 0.0)
    f_ind = float(getattr(para, "first_line_indent_pt", 0.0) or 0.0)
    if l_ind > 0 or f_ind != 0:
        ind_attrs = []
        if l_ind > 0:
            ind_attrs.append(f'w:left="{int(round(l_ind * 20))}"')
        if f_ind > 0:
            ind_attrs.append(f'w:firstLine="{int(round(f_ind * 20))}"')
        elif f_ind < 0:
            ind_attrs.append(f'w:hanging="{int(round(abs(f_ind) * 20))}"')
        ppr_parts.append(f'<w:ind {" ".join(ind_attrs)}/>')
    ppr_xml = f'<w:pPr>{"".join(ppr_parts)}</w:pPr>' if ppr_parts else ""

    runs_xml: List[str] = []
    for r in (para.runs or ()):
        if getattr(r, "image_id", "") and not getattr(r, "text", ""):
            continue
        txt = str(getattr(r, "text", "") or "")
        if not txt:
            continue
        rpr_parts: List[str] = []
        fam = str(getattr(r, "family", "") or "").strip()
        if fam:
            efam = _xml_clean(fam)
            rpr_parts.append(f'<w:rFonts w:ascii="{efam}" w:hAnsi="{efam}"/>')
        if getattr(r, "bold", False):
            rpr_parts.append("<w:b/>")
        if getattr(r, "italic", False):
            rpr_parts.append("<w:i/>")
        if getattr(r, "underline", False):
            rpr_parts.append('<w:u w:val="single"/>')
        fg = str(getattr(r, "fg_hex", "") or "").strip().lstrip("#")
        if len(fg) == 6 and all(c in "0123456789abcdefABCDEF" for c in fg):
            rpr_parts.append(f'<w:color w:val="{fg.upper()}"/>')
        sz = int(getattr(r, "size", 0) or 0)
        if sz > 0:
            hp = sz * 2
            rpr_parts.append(f'<w:sz w:val="{hp}"/><w:szCs w:val="{hp}"/>')
        rpr_xml = f'<w:rPr>{"".join(rpr_parts)}</w:rPr>' if rpr_parts else ""
        runs_xml.append(f'<w:r>{rpr_xml}<w:t xml:space="preserve">{_xml_clean(txt)}</w:t></w:r>')

    return f'<w:p>{ppr_xml}{"".join(runs_xml)}</w:p>'


def _udf_table_to_ooxml(tbl: UdfTable) -> str:
    """UdfTable öğesini OOXML <w:tbl> tablo XML parçasına dönüştürür."""
    b_style = str(getattr(tbl, "border_style", "borderCell") or "borderCell").lower()
    if b_style == "bordernone":
        b_xml = (
            "<w:tblBorders>"
            '<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            "</w:tblBorders>"
        )
    else:
        b_xml = (
            "<w:tblBorders>"
            '<w:top w:val="single" w:sz="4" w:color="64748B"/>'
            '<w:left w:val="single" w:sz="4" w:color="64748B"/>'
            '<w:bottom w:val="single" w:sz="4" w:color="64748B"/>'
            '<w:right w:val="single" w:sz="4" w:color="64748B"/>'
            '<w:insideH w:val="single" w:sz="4" w:color="94A3B8"/>'
            '<w:insideV w:val="single" w:sz="4" w:color="94A3B8"/>'
            "</w:tblBorders>"
        )

    rows_xml: List[str] = []
    for row in (getattr(tbl, "rows", ()) or ()):
        cells_xml: List[str] = []
        for cell_paras in row:
            p_list = [_udf_para_to_ooxml(cp) for cp in (cell_paras or ())]
            if not p_list:
                p_list = ["<w:p/>"]
            cells_xml.append(f'<w:tc><w:tcPr/>{"".join(p_list)}</w:tc>')
        rows_xml.append(f'<w:tr>{"".join(cells_xml)}</w:tr>')
    return f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>{b_xml}</w:tblPr>{"".join(rows_xml)}</w:tbl>'


def export_udf_as_docx(doc: UdfDocument, dest_path: str, title: str = "UDF Belgesi") -> str:
    """Saf Python stdlib (zipfile + OOXML) ile UDF belgesini geçerli Word (.docx) dosyası olarak kaydeder."""
    body_xml_parts: List[str] = []
    if doc is not None and getattr(doc, "elements", None):
        for elem in doc.elements:
            if isinstance(elem, UdfParagraph):
                body_xml_parts.append(_udf_para_to_ooxml(elem))
            elif isinstance(elem, UdfTable):
                body_xml_parts.append(_udf_table_to_ooxml(elem))
    elif doc is not None and getattr(doc, "raw_text", ""):
        for line in doc.raw_text.splitlines():
            body_xml_parts.append(f'<w:p><w:r><w:t xml:space="preserve">{_xml_clean(line)}</w:t></w:r></w:p>')
    else:
        body_xml_parts.append("<w:p/>")

    pf = getattr(doc, "page_format", None)
    m_top = int(round((float(getattr(pf, "top_margin_pt", 56.7) or 56.7)) * 20))
    m_right = int(round((float(getattr(pf, "right_margin_pt", 56.7) or 56.7)) * 20))
    m_bottom = int(round((float(getattr(pf, "bottom_margin_pt", 56.7) or 56.7)) * 20))
    m_left = int(round((float(getattr(pf, "left_margin_pt", 56.7) or 56.7)) * 20))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body_xml_parts)}'
        f'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        f'<w:pgMar w:top="{m_top}" w:right="{m_right}" w:bottom="{m_bottom}" w:left="{m_left}"/>'
        "</w:sectPr></w:body></w:document>"
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" '
        'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        "</Types>"
    )
    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        "</Relationships>"
    )
    doc_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style></w:styles>'
    )
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{_xml_clean(title or 'UDF Belgesi')}</dc:title>"
        "</cp:coreProperties>"
    )

    out_dir = os.path.dirname(dest_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(dest_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels_xml.encode("utf-8"))
        zf.writestr("word/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("docProps/core.xml", core_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
    return dest_path
