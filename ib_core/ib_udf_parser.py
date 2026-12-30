"""Kütüphanesiz (stdlib zipfile + ElementTree) UDF Doküman Formatı (.udf) ayrıştırıcısı."""

import base64
from dataclasses import dataclass, field
import hashlib
import io
import os
import re
import xml.etree.ElementTree as ET
import zipfile

from ib_core.ib_udf_data_binder import (
    flatten_elements_to_raw_text,
    has_udf_template_data,
    is_html_table_value,
    parse_html_signature_table,
    parse_udf_template_data,
    resolve_udf_field_value,
)
from ib_core.ib_udf_signature import UdfSignatureReport, inspect_udf_signature_bytes
from ib_core.ib_udf_styles import (
    parse_udf_page_format,
    parse_udf_styles_map,
    resolve_paragraph_style,
    resolve_run_style,
)

UDF_EXTS = (".udf",)
DEFAULT_MAX_UDF_XML_BYTES = 16 * 1024 * 1024
_MAX_UDF_IMAGE_BYTES = 16 * 1024 * 1024
_MAX_UDF_IMAGES = 120

_INVALID_XML_CTRL_RE = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_CONTENT_CDATA_RE = re.compile(rb"<content\b[^>]*>(.*?)</content>", re.DOTALL | re.IGNORECASE)
_CDATA_WRAP_RE = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.DOTALL)


@dataclass
class UdfImage:
    """UDF content.xml içine Base64 olarak gömülü tek bir görselin ham bayt ve boyut bilgilerini taşır."""

    image_id: str
    data_bytes: bytes
    mime_ext: str = ".png"
    width_pt: float = 0.0
    height_pt: float = 0.0
    start_offset: int = -1
    size_bytes: int = 0


@dataclass
class UdfTextRun:
    """UDF belgesi içindeki tek bir biçimli metin veya satır içi görsel parçasını (run) temsil eder."""

    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    size: int = 0
    family: str = ""
    image_id: str = ""
    fg_hex: str = ""
    bg_hex: str = ""


@dataclass
class UdfParagraph:
    """UDF belgesindeki hizalı ve biçimli tek bir paragrafı temsil eder."""

    runs: list = field(default_factory=list)
    alignment: str = "left"
    section: str = "body"
    first_line_indent_pt: float = 0.0
    hanging_pt: float = 0.0
    tab_stops: tuple = ()
    left_indent_pt: float = 0.0
    right_indent_pt: float = 0.0
    line_spacing: float = 0.0
    space_above_pt: float = 0.0
    space_below_pt: float = 0.0

    @property
    def plain_text(self) -> str:
        """Paragraftaki tüm run metinlerini birleştirerek düz metin olarak döndürür."""
        return "".join(r.text for r in self.runs)


@dataclass
class UdfTable:
    """UDF belgesindeki tablo satır ve hücrelerini (list[list[list[UdfParagraph]]]) temsil eder."""

    rows: list = field(default_factory=list)
    border_style: str = "borderCell"
    column_spans: list = field(default_factory=list)


@dataclass
class UdfDocument:
    """Ayrıştırılmış UDF (.udf) belgesinin metnini, paragraflarını, özet bilgilerini ve varsa hatasını taşır."""

    raw_text: str = ""
    paragraphs: list = field(default_factory=list)
    word_count: int = 0
    paragraph_count: int = 0
    table_count: int = 0
    is_signed: bool = False
    format_id: str = ""
    error: str = ""
    elements: list = field(default_factory=list)
    properties: dict = field(default_factory=dict)
    archive_files: list = field(default_factory=list)
    signature_report: object = None
    images: list = field(default_factory=list)
    image_count: int = 0
    page_format: object = None
    styles: dict = field(default_factory=dict)


def _local_tag(tag) -> str:
    """XML etiketinden ad alanı (namespace) önekini temizleyerek küçük harfli yerel adı döndürür."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _find_content_xml_info(zf: zipfile.ZipFile):
    """ZIP arşivinde content.xml üyesini ve elektronik imza (sign.sgn) varlığını tespit eder."""
    infos = zf.infolist()
    exact = None
    lower_match = None
    base_match = None
    is_signed = False

    for zi in infos:
        raw_name = str(zi.filename or "").replace("\\", "/")
        low_name = raw_name.lower()
        base_name = low_name.rsplit("/", 1)[-1]
        if base_name == "sign.sgn":
            is_signed = True
        if raw_name == "content.xml":
            exact = zi
        elif low_name == "content.xml" and lower_match is None:
            lower_match = zi
        elif base_name == "content.xml" and base_match is None:
            base_match = zi

    return (exact or lower_match or base_match), is_signed


def _extract_content_from_xml_bytes(xml_bytes: bytes):
    """UDF content.xml baytlarından ana metin, format sürümü ve tablo sayısını çıkarır; geçersizse None döndürür."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        cleaned = _INVALID_XML_CTRL_RE.sub(b"", xml_bytes)
        try:
            root = ET.fromstring(cleaned)
        except ET.ParseError:
            return None

    direct_content = None
    for child in root:
        if _local_tag(child.tag) == "content":
            direct_content = child
            break

    if _local_tag(root.tag) != "template" and direct_content is None:
        return None

    target_node = direct_content
    if target_node is None:
        for elem in root.iter():
            if _local_tag(elem.tag) == "content" and (elem.text or "").strip():
                target_node = elem
                break
    if target_node is None:
        return None

    raw_text = (target_node.text or "").replace("\r\n", "\n").replace("\r", "\n")
    table_count = sum(1 for elem in root.iter() if _local_tag(elem.tag) == "table")
    format_id = str(root.attrib.get("format_id", "") or "")
    return raw_text, format_id, table_count, root


def _attr_is_true(val) -> bool:
    """XML öznitelik değerinin 'true'/'1'/'yes' olup olmadığını döndürür."""
    return str(val or "").strip().lower() in ("true", "1", "yes")


def _safe_int(val, default: int = 0) -> int:
    """Metin veya sayı değerini hata fırlatmadan tam sayıya çevirir."""
    try:
        return int(float(str(val).strip()))
    except (TypeError, ValueError):
        return default


def _parse_java_properties_xml(xml_bytes: bytes) -> dict:
    """UDF documentproperties.xml (Java XML properties) dosyasındaki anahtar-değer çiftlerini okur."""
    props = {}
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        cleaned = _INVALID_XML_CTRL_RE.sub(b"", xml_bytes)
        try:
            root = ET.fromstring(cleaned)
        except ET.ParseError:
            return props
    for elem in root.iter():
        if _local_tag(elem.tag) == "entry":
            key = str(elem.attrib.get("key", "") or "").strip()
            if key:
                props[key] = str(elem.text or "").strip()
    return props


def _safe_float(val, default: float = 0.0) -> float:
    """Metin veya sayı değerini hata fırlatmadan ondalık sayıya çevirir."""
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return default


def _detect_image_ext(raw_bytes: bytes) -> str:
    """Görsel magic byte başlığından uygun dosya uzantısını döndürür."""
    if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if raw_bytes.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if raw_bytes.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if raw_bytes.startswith(b"BM"):
        return ".bmp"
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP":
        return ".webp"
    return ".png"


def _decode_udf_image_node(img_node, images_out: list) -> str:
    """Bir <image imageData='...'> düğümünü çözüp images_out listesine ekler ve image_id döndürür."""
    if images_out is None or len(images_out) >= _MAX_UDF_IMAGES:
        return ""
    b64_val = img_node.attrib.get("imageData") or img_node.attrib.get("imagedata") or ""
    if not b64_val:
        return ""
    try:
        raw_bytes = base64.b64decode(b64_val, validate=False)
    except Exception:
        return ""
    if not raw_bytes or len(raw_bytes) > _MAX_UDF_IMAGE_BYTES:
        return ""
    img_id = f"img_{len(images_out) + 1}"
    images_out.append(
        UdfImage(
            image_id=img_id,
            data_bytes=raw_bytes,
            mime_ext=_detect_image_ext(raw_bytes),
            width_pt=_safe_float(img_node.attrib.get("width"), 0.0),
            height_pt=_safe_float(img_node.attrib.get("height"), 0.0),
            start_offset=_safe_int(img_node.attrib.get("startOffset"), -1),
            size_bytes=len(raw_bytes),
        )
    )
    return img_id


def _parse_udf_paragraph_node(
    para_node,
    raw_text: str,
    section: str = "body",
    images_out=None,
    styles_map=None,
    root_resolver: str = "hvl-default",
    template_data=None,
    row_ctx=None,
    extra_elements_out=None,
) -> UdfParagraph:
    """Bir <paragraph> düğümünü startOffset/length dilimleri, <data> alanları, görseller ve biçimle çevirir."""
    align_map = {"0": "left", "1": "center", "2": "right", "3": "justify"}
    alignment = align_map.get(str(para_node.attrib.get("Alignment", "0") or "0"), "left")
    s_map = styles_map or {}
    p_style = resolve_paragraph_style(para_node.attrib, s_map, root_resolver=root_resolver)
    runs = []
    text_len = len(raw_text)
    for child in para_node:
        tag = _local_tag(child.tag)
        if tag == "image":
            img_id = _decode_udf_image_node(child, images_out)
            if img_id:
                runs.append(UdfTextRun(text="", image_id=img_id))
            continue
        if tag not in ("content", "field", "space", "tab"):
            continue
        start = _safe_int(child.attrib.get("startOffset"), -1)
        length = _safe_int(child.attrib.get("length"), 0)
        chunk = ""
        if tag == "tab":
            chunk = "\t"
        elif start >= 0 and length > 0 and start < text_len:
            chunk = raw_text[start : min(text_len, start + length)]
        r_style = resolve_run_style(child.attrib, para_node.attrib, s_map, root_resolver=root_resolver)
        if tag == "field" and ((template_data is not None and template_data.has_data) or row_ctx is not None):
            fname = str(child.attrib.get("fieldName", "") or "").strip()
            val = resolve_udf_field_value(fname, template_data, row_ctx=row_ctx, fallback=chunk)
            if is_html_table_value(val) and extra_elements_out is not None:
                sig_tbl = parse_html_signature_table(val, r_style, UdfParagraph, UdfTextRun, UdfTable)
                if sig_tbl is not None:
                    extra_elements_out.append(sig_tbl)
                    continue
            chunk = val
        if not chunk:
            continue
        runs.append(
            UdfTextRun(
                text=chunk,
                bold=bool(r_style.get("bold", False)),
                italic=bool(r_style.get("italic", False)),
                underline=bool(r_style.get("underline", False)),
                size=int(r_style.get("size", 0) or 0),
                family=str(r_style.get("family", "") or ""),
                fg_hex=str(r_style.get("fg_hex", "") or ""),
                bg_hex=str(r_style.get("bg_hex", "") or ""),
            )
        )
    if runs and not runs[-1].image_id and runs[-1].text.endswith("\n"):
        trimmed = runs[-1].text[:-1]
        if trimmed:
            last = runs[-1]
            runs[-1] = UdfTextRun(
                text=trimmed, bold=last.bold, italic=last.italic, underline=last.underline,
                size=last.size, family=last.family, fg_hex=last.fg_hex, bg_hex=last.bg_hex,
            )
        else:
            runs.pop()
    return UdfParagraph(
        runs=runs,
        alignment=alignment,
        section=section,
        first_line_indent_pt=float(p_style.get("first_line_indent_pt", 0.0) or 0.0),
        hanging_pt=float(p_style.get("hanging_pt", 0.0) or 0.0),
        tab_stops=tuple(p_style.get("tab_stops", ()) or ()),
        left_indent_pt=float(p_style.get("left_indent_pt", 0.0) or 0.0),
        right_indent_pt=float(p_style.get("right_indent_pt", 0.0) or 0.0),
        line_spacing=float(p_style.get("line_spacing", 0.0) or 0.0),
        space_above_pt=float(p_style.get("space_above_pt", 0.0) or 0.0),
        space_below_pt=float(p_style.get("space_below_pt", 0.0) or 0.0),
    )


def _row_has_field_tag(row_node) -> bool:
    """Tablo satırı düğümünde <field> etiketi bulunup bulunmadığını döndürür."""
    return any(_local_tag(el.tag) == "field" for el in row_node.iter())


def _parse_udf_table_node(
    table_node,
    raw_text: str,
    images_out=None,
    styles_map=None,
    root_resolver: str = "hvl-default",
    template_data=None,
) -> UdfTable:
    """Bir <table> düğümünün satır, hücre, tekrarlı <data> satırları ve sütun oranlarını UdfTable'a çevirir."""
    border_style = str(table_node.attrib.get("border", "borderCell") or "borderCell")
    spans_raw = str(table_node.attrib.get("columnSpans", "") or "")
    col_spans = [_safe_float(x, 0.0) for x in spans_raw.split(",") if x.strip()]
    table_name = str(table_node.attrib.get("tableName", "") or "").strip()
    data_rows = (
        template_data.tables.get(table_name)
        if (template_data is not None and template_data.has_data and table_name)
        else None
    )
    rows = []
    row_spans_candidate = []
    for row_node in table_node:
        if _local_tag(row_node.tag) != "row":
            continue
        r_spans_raw = str(row_node.attrib.get("columnSpans", "") or "")
        if r_spans_raw and not row_spans_candidate:
            row_spans_candidate = [_safe_float(x, 0.0) for x in r_spans_raw.split(",") if x.strip()]
        contexts = data_rows if (data_rows and _row_has_field_tag(row_node)) else [None]
        for row_ctx in contexts:
            row_cells = []
            for cell_node in row_node:
                if _local_tag(cell_node.tag) != "cell":
                    continue
                cell_paras = [
                    _parse_udf_paragraph_node(
                        sub, raw_text, section="body", images_out=images_out,
                        styles_map=styles_map, root_resolver=root_resolver,
                        template_data=template_data, row_ctx=row_ctx,
                    )
                    for sub in cell_node
                    if _local_tag(sub.tag) == "paragraph"
                ]
                row_cells.append(cell_paras)
            if row_cells:
                rows.append(row_cells)
    if rows and row_spans_candidate and len(row_spans_candidate) == len(rows[0]):
        col_spans = row_spans_candidate
    return UdfTable(rows=rows, border_style=border_style, column_spans=col_spans)


def _parse_rich_elements(root, raw_text: str):
    """Kök <template> içindeki <elements> düğümünü <data> bağlamasıyla (elements, images, has_data) olarak çevirir."""
    elements_node = None
    for child in root:
        if _local_tag(child.tag) == "elements":
            elements_node = child
            break
    if elements_node is None:
        return [], [], False

    template_data = parse_udf_template_data(root)
    styles_map = parse_udf_styles_map(root)
    root_resolver = str(elements_node.attrib.get("resolver", "hvl-default") or "hvl-default")
    parsed = []
    images_out = []
    has_text = False
    for child in elements_node:
        tag = _local_tag(child.tag)
        if tag == "paragraph":
            extras = []
            p = _parse_udf_paragraph_node(
                child, raw_text, section="body", images_out=images_out,
                styles_map=styles_map, root_resolver=root_resolver,
                template_data=template_data, extra_elements_out=extras,
            )
            if p.plain_text.strip():
                has_text = True
            if extras:
                if p.plain_text.strip() or any(r.image_id for r in p.runs):
                    parsed.append(p)
                parsed.extend(extras)
                has_text = True
            else:
                parsed.append(p)
        elif tag == "table":
            tbl = _parse_udf_table_node(
                child, raw_text, images_out=images_out,
                styles_map=styles_map, root_resolver=root_resolver,
                template_data=template_data,
            )
            if tbl.rows:
                has_text = True
                parsed.append(tbl)
        elif tag in ("header", "footer"):
            for sub in child:
                if _local_tag(sub.tag) == "paragraph":
                    p = _parse_udf_paragraph_node(
                        sub, raw_text, section=tag, images_out=images_out,
                        styles_map=styles_map, root_resolver=root_resolver,
                        template_data=template_data,
                    )
                    if p.plain_text.strip():
                        has_text = True
                    parsed.append(p)
    return (parsed if (has_text or images_out) else []), images_out, template_data.has_data


def _extract_content_prefix_fallback(xml_prefix_bytes: bytes):
    """Çok büyük content.xml dosyalarında ilk blok içindeki <content>...</content> metnini güvenli biçimde kurtarır."""
    match = _CONTENT_CDATA_RE.search(xml_prefix_bytes)
    if not match:
        return None
    raw_block = match.group(1)
    decoded = None
    for enc in ("utf-8", "cp1254", "latin-1"):
        try:
            decoded = raw_block.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        decoded = raw_block.decode("utf-8", errors="replace")

    cdata_parts = _CDATA_WRAP_RE.findall(decoded)
    text = "".join(cdata_parts) if cdata_parts else decoded
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _find_sign_info(zf: zipfile.ZipFile):
    """ZIP arşivinde sign.sgn üyesini (büyük/küçük harf duyarsız) döndürür."""
    for zi in zf.infolist():
        base_name = str(zi.filename or "").replace("\\", "/").lower().rsplit("/", 1)[-1]
        if base_name == "sign.sgn":
            return zi
    return None


def _build_udf_document(
    raw_text: str,
    format_id: str = "",
    table_count: int = 0,
    is_signed: bool = False,
    elements: list = None,
    properties: dict = None,
    archive_files: list = None,
    signature_report=None,
    images: list = None,
    page_format=None,
    styles: dict = None,
) -> UdfDocument:
    """Çıkarılmış düz metinden istatistikleri hesaplanmış UdfDocument nesnesi üretir."""
    paragraphs = [ln.strip() for ln in raw_text.split("\n") if ln.strip()]
    img_list = list(images or [])
    return UdfDocument(
        raw_text=raw_text,
        paragraphs=paragraphs,
        word_count=len(raw_text.split()),
        paragraph_count=len(paragraphs),
        table_count=int(table_count or 0),
        is_signed=bool(is_signed),
        format_id=format_id,
        elements=list(elements or []),
        properties=dict(properties or {}),
        archive_files=list(archive_files or []),
        signature_report=signature_report,
        images=img_list,
        image_count=len(img_list),
        page_format=page_format,
        styles=dict(styles or {}),
    )


def _read_plain_xml_fallback(source, max_xml_bytes: int, include_rich: bool = False) -> UdfDocument:
    """ZIP olmayan (sıkıştırılmamış XML) eski veya şablon .udf dosyalarını güvenli sınırla ayrıştırır."""
    try:
        if isinstance(source, (bytes, bytearray)):
            raw = bytes(source[: max_xml_bytes + 1])
        elif hasattr(source, "seek") and hasattr(source, "read"):
            source.seek(0)
            raw = source.read(max_xml_bytes + 1)
        elif isinstance(source, str) and os.path.isfile(source):
            with open(source, "rb") as fh:
                raw = fh.read(max_xml_bytes + 1)
        else:
            return UdfDocument(error="Geçerli bir UDF (.udf) belgesi değil.")
    except (OSError, ValueError):
        return UdfDocument(error="UDF (.udf) dosyası okunamadı.")

    if len(raw) > max_xml_bytes:
        return UdfDocument(error="UDF XML boyutu güvenli sınırı aşıyor.")

    head = raw.lstrip(b"\xef\xbb\xbf").lstrip()
    head_low = head[:32].lower()
    if not (head_low.startswith(b"<?xml") or head_low.startswith(b"<template")):
        return UdfDocument(error="Geçerli bir UDF (.udf) belgesi değil.")

    parsed = _extract_content_from_xml_bytes(raw)
    if parsed is None:
        return UdfDocument(error="Geçerli UDF XML içeriği okunamadı.")
    raw_text, format_id, table_count, root = parsed
    need_elements = include_rich or has_udf_template_data(root)
    elements, images, has_data = _parse_rich_elements(root, raw_text) if need_elements else ([], [], False)
    if has_data and elements:
        raw_text = flatten_elements_to_raw_text(elements, UdfParagraph, UdfTable)
    pf = parse_udf_page_format(root) if include_rich else None
    st_map = parse_udf_styles_map(root) if include_rich else {}
    return _build_udf_document(
        raw_text, format_id=format_id, table_count=table_count, is_signed=False,
        elements=(elements if include_rich else []), images=(images if include_rich else []), page_format=pf, styles=st_map,
    )


def parse_udf_document(source, max_xml_bytes: int = DEFAULT_MAX_UDF_XML_BYTES, include_rich: bool = False) -> UdfDocument:
    """Verilen .udf dosya yolu veya bayt kaynağını ayrıştırarak UdfDocument döndürür; hataları güvenle yakalar."""
    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            archive_files = sorted(zf.namelist()) if include_rich else []
            content_info, is_signed = _find_content_xml_info(zf)
            if content_info is None:
                return UdfDocument(error="Geçerli UDF content.xml bulunamadı.")

            properties = {}
            if include_rich:
                for zi in zf.infolist():
                    if str(zi.filename or "").replace("\\", "/").lower().rsplit("/", 1)[-1] == "documentproperties.xml":
                        if int(zi.file_size or 0) <= 1024 * 1024:
                            try:
                                with zf.open(zi, "r") as pf:
                                    properties = _parse_java_properties_xml(pf.read(1024 * 1024))
                            except (RuntimeError, OSError, KeyError):
                                pass
                        break

            declared_size = int(content_info.file_size or 0)
            if declared_size > max_xml_bytes:
                with zf.open(content_info, "r") as fh:
                    prefix = fh.read(max_xml_bytes)
                recovered = _extract_content_prefix_fallback(prefix)
                if recovered is None:
                    return UdfDocument(error="UDF XML boyutu güvenli sınırı aşıyor.")
                return _build_udf_document(
                    recovered, is_signed=is_signed, properties=properties, archive_files=archive_files
                )

            with zf.open(content_info, "r") as fh:
                xml_bytes = fh.read(max_xml_bytes + 1)
            if len(xml_bytes) > max_xml_bytes:
                recovered = _extract_content_prefix_fallback(xml_bytes[:max_xml_bytes])
                if recovered is None:
                    return UdfDocument(error="UDF XML boyutu güvenli sınırı aşıyor.")
                return _build_udf_document(
                    recovered, is_signed=is_signed, properties=properties, archive_files=archive_files
                )

            parsed = _extract_content_from_xml_bytes(xml_bytes)
            if parsed is None:
                return UdfDocument(error="Geçerli UDF XML içeriği okunamadı.")
            raw_text, format_id, table_count, root = parsed
            need_elements = include_rich or has_udf_template_data(root)
            elements, images, has_data = _parse_rich_elements(root, raw_text) if need_elements else ([], [], False)
            if has_data and elements:
                raw_text = flatten_elements_to_raw_text(elements, UdfParagraph, UdfTable)
            if not include_rich:
                elements = []
                images = []
            pf = parse_udf_page_format(root) if include_rich else None
            st_map = parse_udf_styles_map(root) if include_rich else {}
            sig_report = None
            if include_rich:
                sign_info = _find_sign_info(zf)
                if sign_info is not None and int(sign_info.file_size or 0) <= 4 * 1024 * 1024:
                    try:
                        with zf.open(sign_info, "r") as sf:
                            sign_bytes = sf.read(4 * 1024 * 1024 + 1)
                        sig_report = inspect_udf_signature_bytes(sign_bytes, xml_bytes)
                    except (RuntimeError, OSError, KeyError) as exc:
                        sig_report = UdfSignatureReport(
                            has_signature=True,
                            content_sha256=hashlib.sha256(xml_bytes).hexdigest(),
                            integrity_status="unparseable",
                            status_summary="İmza Dosyası Okunamadı",
                            error=str(exc),
                        )
                elif sign_info is not None:
                    sig_report = UdfSignatureReport(
                        has_signature=True,
                        sign_size_bytes=int(sign_info.file_size or 0),
                        content_sha256=hashlib.sha256(xml_bytes).hexdigest(),
                        integrity_status="unparseable",
                        status_summary="İmza Dosyası Çok Büyük",
                    )
                else:
                    sig_report = UdfSignatureReport(
                        has_signature=False,
                        content_sha256=hashlib.sha256(xml_bytes).hexdigest(),
                        integrity_status="unsigned",
                        status_summary="İmzasız Belge",
                    )
            return _build_udf_document(
                raw_text,
                format_id=format_id,
                table_count=table_count,
                is_signed=is_signed,
                elements=elements,
                properties=properties,
                archive_files=archive_files,
                signature_report=sig_report,
                images=images,
                page_format=pf,
                styles=st_map,
            )
    except zipfile.BadZipFile:
        return _read_plain_xml_fallback(source, max_xml_bytes=max_xml_bytes, include_rich=include_rich)
    except (RuntimeError, OSError, KeyError, ET.ParseError, ValueError) as exc:
        return UdfDocument(error=f"UDF (.udf) belgesi okunamadı: {exc}")


def extract_udf_paragraphs(source, max_xml_bytes: int = DEFAULT_MAX_UDF_XML_BYTES):
    """UDF (.udf) kaynağından boş olmayan paragraf listesini döndürür; geçersiz veya bozuksa None verir."""
    doc = parse_udf_document(source, max_xml_bytes=max_xml_bytes)
    if doc.error:
        return None
    return doc.paragraphs


def extract_udf_text(source, max_xml_bytes: int = DEFAULT_MAX_UDF_XML_BYTES):
    """Verilen .udf dosya yolu veya bayt içeriğinden birleştirilmiş düz metin döndürür; bozuksa None verir."""
    paragraphs = extract_udf_paragraphs(source, max_xml_bytes=max_xml_bytes)
    if paragraphs is None:
        return None
    return "\n".join(paragraphs)
