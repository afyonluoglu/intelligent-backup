"""Ek kütüphanesiz Word (.docx) -> UDF Belge Formatı (.udf) dönüştürücü motoru."""

import base64
import io
import os
import re
from typing import List, Optional, Tuple
from xml.sax.saxutils import quoteattr
import zipfile

from PIL import Image

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_models import (
    DocxRichCell,
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichTable,
)
from ib_core.ib_docx_rich_parser import parse_docx_rich_document

_INVALID_XML_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_MAX_UDF_IMAGE_WIDTH_PT = 460.0
_MAX_UDF_TABLE_WIDTH_PT = 480.0
_PX_TO_PT = 0.75


def hex_to_java_argb(hex_str: str) -> Optional[int]:
    """Onaltılık rengi (#RRGGBB veya #RGB) Java 32-bit imzalı ARGB tam sayısına dönüştürür."""
    val = str(hex_str or "").strip()
    m = _HEX_RE.match(val)
    if not m:
        return None
    raw = m.group(1)
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    rgb = int(raw, 16)
    argb = 0xFF000000 | rgb
    return argb - 0x100000000 if argb >= 0x80000000 else argb


def _sanitize_xml_text(text: str) -> str:
    """XML 1.0 geçersiz kontrol karakterlerini temizler ve satır sonlarını '\\n' yapar."""
    cleaned = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    return _INVALID_XML_CTRL_RE.sub("", cleaned)


def _escape_cdata(text: str) -> str:
    """Metin içindeki ']]>' dizisini CDATA bütünlüğünü ve karakter ofsetini bozmadan kaçışlar."""
    return text.replace("]]>", "]]]]><![CDATA[>")


def _align_to_udf(align: str) -> str:
    """Paragraf hizalama adını UDF Alignment sayısal koduna (0..3) çevirir."""
    return {
        "left": "0",
        "center": "1",
        "right": "2",
        "justify": "3",
    }.get(str(align or "left").lower(), "0")


def _encode_docx_image_for_udf(
    docx_path: str, media_path: str, w_px: int = 0, h_px: int = 0
) -> Optional[Tuple[str, float, float]]:
    """DOCX gömülü görselini PNG Base64 dizeye ve A4 uyumlu punto boyutlarına çevirir; bozuksa None verir."""
    if not docx_path or not media_path or not os.path.isfile(docx_path):
        return None
    try:
        raw = read_docx_media_bytes(docx_path, media_path)
        if not raw:
            return None
        with Image.open(io.BytesIO(raw)) as img:
            work = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
            orig_w, orig_h = work.size
            if orig_w <= 0 or orig_h <= 0:
                return None
            out_buf = io.BytesIO()
            work.save(out_buf, format="PNG", optimize=True)
            b64_data = base64.b64encode(out_buf.getvalue()).decode("ascii")
        target_w_pt = (float(w_px) * _PX_TO_PT) if w_px > 0 else (float(orig_w) * _PX_TO_PT)
        target_h_pt = (float(h_px) * _PX_TO_PT) if h_px > 0 else (float(orig_h) * _PX_TO_PT)
        if target_w_pt > _MAX_UDF_IMAGE_WIDTH_PT:
            scale = _MAX_UDF_IMAGE_WIDTH_PT / target_w_pt
            target_w_pt *= scale
            target_h_pt *= scale
        return b64_data, round(max(8.0, target_w_pt), 2), round(max(8.0, target_h_pt), 2)
    except Exception:
        return None


class _UdfContentBuilder:
    """CDATA metin akışını ve startOffset/length tabanlı UDF <elements> XML düğümlerini üretir."""

    def __init__(self, docx_path: str = ""):
        """Oluşturucuyu kaynak DOCX yolu (gömülü görsel okuması için) ve boş metin tamponuyla başlatır."""
        self.docx_path = str(docx_path or "")
        self.buf: List[str] = []
        self.cursor: int = 0

    def append(self, text: str) -> Tuple[int, int]:
        """Temizlenmiş metni akışa ekler ve (startOffset, length) ikilisini döndürür."""
        clean = _sanitize_xml_text(text)
        start = self.cursor
        length = len(clean)
        if length:
            self.buf.append(clean)
            self.cursor += length
        return start, length

    def full_cdata_text(self) -> str:
        """Biriken tüm düz metni birleştirilmiş halde döndürür."""
        return "".join(self.buf)

    @staticmethod
    def _build_content_tag(start: int, length: int, run=None) -> str:
        """Tek bir <content .../> XML öğesi üretir."""
        attrs = [f'startOffset="{start}"', f'length="{length}"']
        if run is not None:
            if getattr(run, "bold", False):
                attrs.append('bold="true"')
            if getattr(run, "italic", False):
                attrs.append('italic="true"')
            if getattr(run, "underline", False):
                attrs.append('underline="true"')
            fam = str(getattr(run, "font_family", "") or "").strip()
            if fam:
                attrs.append(f"family={quoteattr(fam)}")
            sz = float(getattr(run, "font_size_pt", 0.0) or 0.0)
            if sz > 0:
                sz_val = int(round(sz))
                if 6 <= sz_val <= 96:
                    attrs.append(f'size="{sz_val}"')
            fg = hex_to_java_argb(getattr(run, "color_hex", ""))
            if fg is not None:
                attrs.append(f'foreground="{fg}"')
            bg = hex_to_java_argb(getattr(run, "highlight_hex", ""))
            if bg is not None:
                attrs.append(f'background="{bg}"')
        return f'<content {" ".join(attrs)} />'

    def add_paragraph(self, para: DocxRichParagraph) -> str:
        """DocxRichParagraph nesnesini UDF <paragraph> XML düğümüne dönüştürür."""
        align_code = _align_to_udf(getattr(para, "align", "left"))
        children: List[str] = []

        prefix = _sanitize_xml_text(getattr(para, "list_prefix", "") or "")
        if prefix:
            s, ln = self.append(prefix)
            if ln:
                children.append(self._build_content_tag(s, ln))

        for run in (getattr(para, "runs", ()) or ()):
            if str(getattr(run, "rev_type", "") or "").lower() == "del":
                continue
            media_path = str(getattr(run, "image_media_path", "") or "").strip()
            if media_path:
                encoded = _encode_docx_image_for_udf(
                    self.docx_path,
                    media_path,
                    int(getattr(run, "image_w_px", 0) or 0),
                    int(getattr(run, "image_h_px", 0) or 0),
                )
                if encoded is not None:
                    b64_data, w_pt, h_pt = encoded
                    s, ln = self.append("\uFFFC")
                    children.append(
                        f'<image imageData="{b64_data}" width="{w_pt}" height="{h_pt}" '
                        f'startOffset="{s}" length="{ln}" />'
                    )
            txt = getattr(run, "text", "") or ""
            if txt:
                s, ln = self.append(txt)
                if ln:
                    children.append(self._build_content_tag(s, ln, run=run))

        nl_s, nl_ln = self.append("\n")
        children.append(self._build_content_tag(nl_s, nl_ln))
        return f'<paragraph Alignment="{align_code}">{"".join(children)}</paragraph>'

    def _flatten_cell_paragraphs(self, cell: DocxRichCell) -> List[DocxRichParagraph]:
        """Hücre içindeki paragrafları ve varsa iç içe tablo metinlerini düz paragraf listesine toplar."""
        result: List[DocxRichParagraph] = []
        blocks = getattr(cell, "blocks", None)
        if blocks:
            for blk in blocks:
                if isinstance(blk, DocxRichParagraph):
                    result.append(blk)
                elif isinstance(blk, DocxRichTable):
                    for sub_row in (getattr(blk, "rows", ()) or ()):
                        for sub_cell in sub_row:
                            result.extend(self._flatten_cell_paragraphs(sub_cell))
        else:
            result.extend(getattr(cell, "paragraphs", ()) or ())
        return result

    def add_table(self, tbl: DocxRichTable, table_idx: int) -> str:
        """DocxRichTable nesnesini UDF <table> XML düğümüne dönüştürür."""
        rows = getattr(tbl, "rows", ()) or ()
        if not rows:
            return ""
        col_count = max(1, max(len(r) for r in rows))
        dxa = list(getattr(tbl, "col_widths_dxa", ()) or ())
        if len(dxa) == col_count and sum(dxa) > 0:
            total_dxa = float(sum(dxa))
            spans = [max(24, int(round((float(w) / total_dxa) * _MAX_UDF_TABLE_WIDTH_PT))) for w in dxa]
        else:
            each = max(32, int(round(_MAX_UDF_TABLE_WIDTH_PT / col_count)))
            spans = [each] * col_count
        spans_str = ",".join(str(x) for x in spans)

        has_border = bool(
            getattr(tbl, "has_explicit_borders", False)
            or getattr(tbl, "border_hex", "")
            or any(
                getattr(c, "has_explicit_borders", False) or getattr(c, "border_hex", "")
                for r in rows
                for c in r
            )
        )
        border_attr = "borderCell" if has_border else "borderNone"

        row_xmls: List[str] = []
        for r_idx, row in enumerate(rows, start=1):
            cell_xmls: List[str] = []
            for c_idx in range(col_count):
                if c_idx < len(row):
                    paras = self._flatten_cell_paragraphs(row[c_idx])
                else:
                    paras = []
                if not paras:
                    cell_p_xml = self.add_paragraph(DocxRichParagraph())
                else:
                    cell_p_xml = "".join(self.add_paragraph(p) for p in paras)
                cell_xmls.append(f"<cell>{cell_p_xml}</cell>")
            row_xmls.append(f'<row rowName="row{r_idx}" rowType="dataRow">{"".join(cell_xmls)}</row>')

        return (
            f'<table tableName="Tablo{table_idx}" columnCount="{col_count}" '
            f'columnSpans="{spans_str}" border="{border_attr}">{"".join(row_xmls)}</table>'
        )


def build_udf_xml_from_docx_doc(rich_doc: DocxRichDocument, docx_path: str = "") -> bytes:
    """Ayrıştırılmış DocxRichDocument nesnesinden UDF 1.8 uyumlu content.xml baytları üretir."""
    builder = _UdfContentBuilder(docx_path=docx_path)
    header_xmls: List[str] = []
    body_xmls: List[str] = []
    footer_xmls: List[str] = []

    for aux in (getattr(rich_doc, "aux_items", ()) or ()):
        kind = str(getattr(aux, "kind", "") or "").lower()
        if kind == "header":
            inner = "".join(builder.add_paragraph(p) for p in (getattr(aux, "paragraphs", ()) or ()))
            if inner:
                header_xmls.append(f"<header>{inner}</header>")

    tbl_idx = 0
    for elem in (getattr(rich_doc, "elements", ()) or ()):
        if isinstance(elem, DocxRichParagraph):
            body_xmls.append(builder.add_paragraph(elem))
        elif isinstance(elem, DocxRichTable):
            tbl_idx += 1
            t_xml = builder.add_table(elem, tbl_idx)
            if t_xml:
                body_xmls.append(t_xml)

    if not body_xmls:
        body_xmls.append(builder.add_paragraph(DocxRichParagraph()))

    for aux in (getattr(rich_doc, "aux_items", ()) or ()):
        kind = str(getattr(aux, "kind", "") or "").lower()
        if kind == "footer":
            inner = "".join(builder.add_paragraph(p) for p in (getattr(aux, "paragraphs", ()) or ()))
            if inner:
                footer_xmls.append(f"<footer>{inner}</footer>")

    cdata_body = _escape_cdata(builder.full_cdata_text())
    elements_inner = "".join(header_xmls) + "".join(body_xmls) + "".join(footer_xmls)
    xml_str = (
        '<?xml version="1.0" encoding="UTF-8" ?>\n'
        '<template format_id="1.8">\n'
        f"<content><![CDATA[{cdata_body}]]></content>\n"
        "<properties>"
        '<pageFormat mediaSizeName="1" leftMargin="70.87" rightMargin="70.87" '
        'topMargin="70.87" bottomMargin="70.87" paperOrientation="1" '
        'headerFOffset="20.0" footerFOffset="20.0" />'
        "</properties>\n"
        f'<elements resolver="hvl-default">{elements_inner}</elements>\n'
        "<styles>"
        '<style name="default" description="Geçerli" family="Dialog" size="12" bold="false" italic="false" foreground="-13421773" />'
        '<style name="hvl-default" family="Times New Roman" size="12" description="Gövde" />'
        "</styles>\n"
        "</template>\n"
    )
    return xml_str.encode("utf-8")


def convert_docx_to_udf_file(
    docx_path: str, dest_udf_path: str, rich_doc: Optional[DocxRichDocument] = None
) -> str:
    """Word (.docx) dosyasını imzasız UDF (.udf) ZIP paketi olarak dest_udf_path konumuna kaydeder."""
    if rich_doc is None:
        if not docx_path or not os.path.isfile(docx_path):
            raise ValueError(f"Word dosyası bulunamadı: {docx_path}")
        rich_doc = parse_docx_rich_document(docx_path, include_media=True)
    if getattr(rich_doc, "error", ""):
        raise ValueError(f"Word belgesi okunamadı: {rich_doc.error}")

    content_xml_bytes = build_udf_xml_from_docx_doc(rich_doc, docx_path=docx_path)
    out_dir = os.path.dirname(os.path.abspath(dest_udf_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(dest_udf_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.xml", content_xml_bytes)
    return os.path.abspath(dest_udf_path)
