"""UDF (.udf) şablonlu belgelerdeki <data> bloğunu, <field> alanlarını ve HTML imza tablolarını çözen modül."""

from dataclasses import dataclass, field
import html
import re
from typing import Dict, List, Optional

_HTML_TABLE_RE = re.compile(r"<table\b[^>]*>.*?</table>", re.DOTALL | re.IGNORECASE)
_HTML_TR_RE = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_HTML_TD_RE = re.compile(r"<t[dh]\b([^>]*)>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
_HTML_ALIGN_RE = re.compile(r'align\s*=\s*["\']?(left|center|right)["\']?', re.IGNORECASE)
_HTML_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


@dataclass
class UdfTemplateData:
    """content.xml içindeki <data> bloğundan çıkarılan skaler alanları ve tekrarlı tablo satırlarını taşır."""

    has_data: bool = False
    fields: Dict[str, str] = field(default_factory=dict)
    tables: Dict[str, List[Dict[str, str]]] = field(default_factory=dict)


def _local_tag(tag) -> str:
    """XML etiketinden ad alanı önekini temizleyerek yerel etiket adını döndürür."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _find_data_node(root):
    """Kök düğümün doğrudan çocukları arasında <data> düğümünü bulup döndürür."""
    if root is None:
        return None
    for child in root:
        if _local_tag(child.tag).lower() == "data":
            return child
    return None


def has_udf_template_data(root) -> bool:
    """Kök <template> düğümünde dolu bir <data> bloğu bulunup bulunmadığını döndürür."""
    node = _find_data_node(root)
    return node is not None and len(list(node)) > 0


def parse_udf_template_data(root) -> UdfTemplateData:
    """<template> altındaki <data> bloğunu skaler alanlar ve tablo veri kümelerine ayrıştırır."""
    data_node = _find_data_node(root)
    if data_node is None or len(list(data_node)) == 0:
        return UdfTemplateData(has_data=False)

    fields: Dict[str, str] = {}
    tables: Dict[str, List[Dict[str, str]]] = {}

    for child in data_node:
        tag = _local_tag(child.tag)
        if not tag:
            continue
        sub_nodes = list(child)
        if sub_nodes:
            # Örn: <Sabit><rowXb /><rowXc><sNo>1</sNo>...</rowXc></Sabit>
            row_dicts: List[Dict[str, str]] = []
            for row_node in sub_nodes:
                row_cols = list(row_node)
                if not row_cols:
                    continue
                row_map: Dict[str, str] = {}
                has_non_empty = False
                for col_node in row_cols:
                    col_tag = _local_tag(col_node.tag)
                    if not col_tag:
                        continue
                    val = str(col_node.text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
                    if val:
                        has_non_empty = True
                    row_map[col_tag] = val
                if has_non_empty:
                    row_dicts.append(row_map)
            if row_dicts:
                tables[tag] = row_dicts
        else:
            raw_val = str(child.text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
            # Aynı anahtar birden fazla geçerse (örn. mahkemeAdi), UDF ilk dolu değeri esas alır.
            if tag not in fields or (not fields[tag] and raw_val):
                fields[tag] = raw_val

    return UdfTemplateData(has_data=True, fields=fields, tables=tables)


def resolve_udf_field_value(
    field_name: str,
    data: Optional[UdfTemplateData],
    row_ctx: Optional[Dict[str, str]] = None,
    fallback: str = "",
) -> str:
    """Bir <field fieldName='...'> öğesinin gerçek metin değerini satır bağlamı veya <data> içinden çözer."""
    fname = str(field_name or "").strip()
    if row_ctx is not None and fname in row_ctx:
        return str(row_ctx.get(fname) or "")
    if data is not None and data.has_data:
        return str(data.fields.get(fname, "") or "")
    return fallback


def is_html_table_value(value: str) -> bool:
    """Değerin UDF <imza> alanı gibi bir HTML <table> parçası içerip içermediğini döndürür."""
    if not value:
        return False
    low = value.lower()
    return "<table" in low or "&lt;table" in low


def parse_html_signature_table(html_str: str, base_style: dict, para_cls, run_cls, table_cls):
    """HTML kaçışlı UDF <imza> tablosunu kenarlıksız (borderNone) UdfTable nesnesine dönüştürür."""
    if not html_str:
        return None
    unescaped = html.unescape(html_str)
    m_tbl = _HTML_TABLE_RE.search(unescaped)
    if not m_tbl:
        return None
    rows = []
    max_cols = 1
    fam = str((base_style or {}).get("family", "") or "")
    sz = int((base_style or {}).get("size", 0) or 0)
    fg = str((base_style or {}).get("fg_hex", "") or "")
    bg = str((base_style or {}).get("bg_hex", "") or "")
    bold = bool((base_style or {}).get("bold", False))
    italic = bool((base_style or {}).get("italic", False))
    underline = bool((base_style or {}).get("underline", False))

    for tr_match in _HTML_TR_RE.finditer(m_tbl.group(0)):
        row_cells = []
        for attrs, cell_html in _HTML_TD_RE.findall(tr_match.group(1)):
            m_al = _HTML_ALIGN_RE.search(attrs or "")
            align = m_al.group(1).lower() if m_al else "left"
            clean = _HTML_BR_RE.sub("\n", cell_html or "")
            clean = _HTML_TAG_RE.sub("", clean)
            clean = html.unescape(clean).replace("\r\n", "\n").replace("\r", "\n")
            lines = [ln.strip() for ln in clean.split("\n") if ln.strip()]
            if lines:
                cell_paras = [
                    para_cls(
                        runs=[
                            run_cls(
                                text=ln,
                                bold=bold,
                                italic=italic,
                                underline=underline,
                                size=sz,
                                family=fam,
                                fg_hex=fg,
                                bg_hex=bg,
                            )
                        ],
                        alignment=align,
                        section="body",
                    )
                    for ln in lines
                ]
            else:
                cell_paras = [para_cls(runs=[], alignment=align, section="body")]
            row_cells.append(cell_paras)
        if row_cells:
            max_cols = max(max_cols, len(row_cells))
            rows.append(row_cells)

    if not rows:
        return None
    return table_cls(rows=rows, border_style="borderNone", column_spans=[1.0] * max_cols)


def flatten_elements_to_raw_text(elements: list, para_cls, table_cls) -> str:
    """Çözümlenmiş UdfParagraph ve UdfTable öğelerinden arama ve analiz için temiz raw_text üretir."""
    lines: List[str] = []
    for elem in (elements or ()):
        if isinstance(elem, para_cls):
            lines.append(elem.plain_text)
        elif isinstance(elem, table_cls):
            for row in (getattr(elem, "rows", ()) or ()):
                cells_txt = [
                    " ".join(cp.plain_text.strip() for cp in cell if cp.plain_text.strip())
                    for cell in row
                ]
                line = "\t".join(cells_txt)
                if line.strip():
                    lines.append(line)
    return "\n".join(lines)
