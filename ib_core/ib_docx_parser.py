"""Kütüphanesiz (stdlib zipfile + ElementTree) yapısal Word (.docx) OOXML ayrıştırıcısı."""

from dataclasses import dataclass, field
import hashlib
import io
import os
import re
from typing import List, Optional
import xml.etree.ElementTree as ET
import zipfile

DOCX_EXTS = (".docx",)
DEFAULT_MAX_DOCX_BYTES = 50 * 1024 * 1024
DEFAULT_MAX_XML_BYTES = 16 * 1024 * 1024
DEFAULT_MAX_MEDIA_ITEMS = 120
IMAGE_MEDIA_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff")
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

_SKIP_REVISION_TAGS = frozenset({"del", "delText", "moveFrom"})


@dataclass
class DocxBlock:
    """Word belgesi içindeki tek bir yapısal metin bloğunu (başlık, paragraf, tablo satırı vb.) temsil eder."""

    kind: str
    section_label: str
    text: str
    level: int = 0
    style_summary: str = ""
    table_index: int = 0
    row_index: int = 0


@dataclass
class DocxMediaItem:
    """Word belgesi içine gömülü tek bir medya dosyasının kimlik ve SHA-256 bilgisini taşır."""

    media_path: str
    filename: str
    ext: str
    size_bytes: int
    sha256: str
    is_previewable_image: bool = False


@dataclass
class DocxMetadata:
    """Word belgesinin yazar, başlık, kelime/paragraf/tablo sayıları ve revizyon özetini tutar."""

    title: str = ""
    author: str = ""
    last_modified_by: str = ""
    revision: str = ""
    pages: int = 0
    words: int = 0
    paragraph_count: int = 0
    table_count: int = 0
    media_count: int = 0
    has_tracked_changes: bool = False
    page_body_w_px: int = 602
    page_body_h_px: int = 930


@dataclass
class DocxDocument:
    """Ayrıştırılmış Word (.docx) belgesinin bloklarını, medya listesini, meta verisini ve varsa hatasını taşır."""

    blocks: List[DocxBlock] = field(default_factory=list)
    media: List[DocxMediaItem] = field(default_factory=list)
    metadata: DocxMetadata = field(default_factory=DocxMetadata)
    error: str = ""


def _local_tag(tag) -> str:
    """XML etiketinden ad alanı (namespace) önekini temizleyerek kısa etiket adını döndürür."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def is_encrypted_ole_docx(source) -> bool:
    """Dosya yolu veya bayt başlığında OLE2 şifreli/eski Word imzası bulunup bulunmadığını kontrol eder."""
    try:
        if isinstance(source, (bytes, bytearray)):
            return bytes(source[:8]) == OLE2_MAGIC
        if isinstance(source, str) and os.path.isfile(source):
            with open(source, "rb") as fh:
                return fh.read(8) == OLE2_MAGIC
    except OSError:
        return False
    return False


def _detect_heading_level(style_val: str) -> int:
    """Paragraf stil adından (Heading1, Title, Baslik2 vb.) 1-6 arası başlık düzeyini algılar."""
    raw = str(style_val or "").strip()
    if not raw:
        return 0
    low = raw.lower()
    if low == "title":
        return 1
    if low == "subtitle":
        return 2
    match = re.search(r"(?:heading|baslik|başlık|toc)\s*([1-6])", low)
    if match:
        return int(match.group(1))
    return 0


def _read_attr(elem, attr_local: str) -> str:
    """Namespace bağımsız olarak XML öğesinden belirtilen niteliğin değerini okur."""
    for k, v in (elem.attrib or {}).items():
        if _local_tag(k) == attr_local:
            return str(v or "")
    return ""


def _extract_paragraph_info(p_elem):
    """Paragraftan temiz metin, stil özeti, başlık düzeyi ve tracked-change durumunu çıkarır."""
    parts = []
    style_val = ""
    is_list = False
    has_bold = False
    has_italic = False
    has_tracked = False

    p_pr = None
    for child in p_elem:
        if _local_tag(child.tag) == "pPr":
            p_pr = child
            break

    if p_pr is not None:
        for pr_child in p_pr:
            lt = _local_tag(pr_child.tag)
            if lt == "pStyle":
                style_val = _read_attr(pr_child, "val")
            elif lt == "numPr":
                is_list = True
            elif lt == "rPr":
                for r_sub in pr_child:
                    rt = _local_tag(r_sub.tag)
                    if rt == "b":
                        has_bold = True
                    elif rt == "i":
                        has_italic = True

    def _walk_runs(node):
        nonlocal has_bold, has_italic, has_tracked
        for child in node:
            lt = _local_tag(child.tag)
            if lt == "p":
                continue
            if lt in _SKIP_REVISION_TAGS:
                has_tracked = True
                continue
            if lt in ("ins", "moveTo"):
                has_tracked = True
            if lt == "rPr":
                for sub in child:
                    st = _local_tag(sub.tag)
                    if st == "b":
                        has_bold = True
                    elif st == "i":
                        has_italic = True
                continue
            if lt == "t":
                if child.text:
                    parts.append(child.text)
            elif lt == "tab":
                parts.append("\t")
            elif lt in ("br", "cr"):
                parts.append(" ")
            _walk_runs(child)

    _walk_runs(p_elem)
    text = "".join(parts).strip()
    heading_level = _detect_heading_level(style_val)

    style_flags = []
    if heading_level > 0:
        style_flags.append(f"Başlık {heading_level}")
    elif is_list:
        style_flags.append("Liste")
    if has_bold:
        style_flags.append("K")
    if has_italic:
        style_flags.append("İ")
    return text, ", ".join(style_flags), heading_level, has_tracked


def _iter_body_container_children(container):
    """Belge gövdesi ve içerik denetimleri (<w:sdt>) altındaki paragraf ve tabloları sırayla üretir."""
    for child in container:
        lt = _local_tag(child.tag)
        if lt in ("p", "tbl"):
            yield child
        elif lt == "sdt":
            for sub in child:
                if _local_tag(sub.tag) == "sdtContent":
                    yield from _iter_body_container_children(sub)


def _extract_table_rows(tbl_elem, table_index: int):
    """Tek bir Word tablosundaki satırları hücre ayıracı (' | ') ile DocxBlock listesine çevirir."""
    blocks = []
    has_tracked = False
    row_idx = 0
    for child in tbl_elem:
        if _local_tag(child.tag) != "tr":
            continue
        row_idx += 1
        cell_texts = []
        for cell in child:
            if _local_tag(cell.tag) != "tc":
                continue
            para_lines = []
            for p_node in cell.iter():
                if _local_tag(p_node.tag) == "p":
                    txt, _st, _hl, trk = _extract_paragraph_info(p_node)
                    has_tracked = has_tracked or trk
                    if txt:
                        para_lines.append(txt)
            cell_texts.append(" / ".join(para_lines))
        row_text = " | ".join(cell_texts).strip()
        if row_text.replace("|", "").strip():
            blocks.append(
                DocxBlock(
                    kind="table_row",
                    section_label=f"Tablo {table_index} • Satır {row_idx}",
                    text=row_text,
                    table_index=table_index,
                    row_index=row_idx,
                )
            )
    return blocks, has_tracked


def _parse_body_blocks(xml_bytes: bytes):
    """Ana document.xml içeriğinden başlık, paragraf, liste ve tablo satır bloklarını sırayla çıkarır."""
    root = ET.fromstring(xml_bytes)
    body = None
    for child in root:
        if _local_tag(child.tag) == "body":
            body = child
            break
    if body is None:
        return [], 0, False

    blocks: List[DocxBlock] = []
    table_count = 0
    has_tracked = False
    for elem in _iter_body_container_children(body):
        lt = _local_tag(elem.tag)
        if lt == "p":
            txt, style_sum, h_level, trk = _extract_paragraph_info(elem)
            has_tracked = has_tracked or trk
            if not txt:
                continue
            if h_level > 0:
                kind = "heading"
                sec_lbl = f"Başlık {h_level}"
            elif "Liste" in style_sum:
                kind = "list_item"
                sec_lbl = "Liste"
            else:
                kind = "paragraph"
                sec_lbl = "Paragraf"
            blocks.append(
                DocxBlock(
                    kind=kind,
                    section_label=sec_lbl,
                    text=txt,
                    level=h_level,
                    style_summary=style_sum,
                )
            )
        elif lt == "tbl":
            table_count += 1
            t_blocks, trk = _extract_table_rows(elem, table_count)
            has_tracked = has_tracked or trk
            blocks.extend(t_blocks)
    return blocks, table_count, has_tracked


def _parse_aux_xml_blocks(xml_bytes: bytes, kind: str, section_label: str):
    """Üstbilgi, altbilgi, dipnot, sonnot veya yorum XML parçasından okunabilir bloklar üretir."""
    root = ET.fromstring(xml_bytes)
    blocks: List[DocxBlock] = []
    has_tracked = False

    if kind == "comment":
        for node in root:
            if _local_tag(node.tag) != "comment":
                continue
            author = _read_attr(node, "author")
            lbl = f"{section_label} ({author})" if author else section_label
            lines = []
            for p_elem in node.iter():
                if _local_tag(p_elem.tag) == "p":
                    txt, _st, _hl, trk = _extract_paragraph_info(p_elem)
                    has_tracked = has_tracked or trk
                    if txt:
                        lines.append(txt)
            if lines:
                blocks.append(DocxBlock(kind=kind, section_label=lbl, text=" / ".join(lines)))
        return blocks, has_tracked

    for p_elem in root.iter():
        if _local_tag(p_elem.tag) == "p":
            txt, style_sum, h_level, trk = _extract_paragraph_info(p_elem)
            has_tracked = has_tracked or trk
            if txt:
                blocks.append(
                    DocxBlock(
                        kind=kind,
                        section_label=section_label,
                        text=txt,
                        level=h_level,
                        style_summary=style_sum,
                    )
                )
    return blocks, has_tracked


def _read_zip_member_limited(zf: zipfile.ZipFile, name: str, max_bytes: int) -> Optional[bytes]:
    """ZIP üyesini boyut sınırını aşmadan güvenli biçimde okur; büyükse None döndürür."""
    info = zf.getinfo(name)
    if int(info.file_size or 0) > max_bytes:
        return None
    with zf.open(info, "r") as fh:
        raw = fh.read(max_bytes + 1)
    if len(raw) > max_bytes:
        return None
    return raw


def _parse_metadata(
    zf: zipfile.ZipFile,
    names: set,
    blocks: List[DocxBlock],
    table_count: int,
    media_items: List[DocxMediaItem],
    has_tracked_changes: bool,
) -> DocxMetadata:
    """Belgenin docProps/core.xml ve docProps/app.xml dosyalarından meta verileri okur."""
    meta = DocxMetadata(
        table_count=table_count,
        media_count=len(media_items),
        has_tracked_changes=has_tracked_changes,
    )
    meta.paragraph_count = sum(1 for b in blocks if b.kind in ("heading", "paragraph", "list_item"))

    if "docProps/core.xml" in names:
        raw_core = _read_zip_member_limited(zf, "docProps/core.xml", 512 * 1024)
        if raw_core:
            try:
                c_root = ET.fromstring(raw_core)
                for elem in c_root.iter():
                    lt = _local_tag(elem.tag)
                    val = (elem.text or "").strip()
                    if not val:
                        continue
                    if lt == "title":
                        meta.title = val
                    elif lt == "creator":
                        meta.author = val
                    elif lt == "lastModifiedBy":
                        meta.last_modified_by = val
                    elif lt == "revision":
                        meta.revision = val
            except ET.ParseError:
                pass

    if "docProps/app.xml" in names:
        raw_app = _read_zip_member_limited(zf, "docProps/app.xml", 512 * 1024)
        if raw_app:
            try:
                a_root = ET.fromstring(raw_app)
                for elem in a_root.iter():
                    lt = _local_tag(elem.tag)
                    val = (elem.text or "").strip()
                    if not val or not val.isdigit():
                        continue
                    if lt == "Pages":
                        meta.pages = int(val)
                    elif lt == "Words":
                        meta.words = int(val)
            except ET.ParseError:
                pass

    if meta.words <= 0 and blocks:
        meta.words = sum(len(re.findall(r"\w+", b.text)) for b in blocks)
    return meta


def _extract_media_items(zf: zipfile.ZipFile, names: set) -> List[DocxMediaItem]:
    """Word belgesi içindeki word/media/* gömülü görsellerini SHA-256 özetleriyle toplar."""
    media_names = sorted(n for n in names if n.startswith("word/media/") and not n.endswith("/"))
    items: List[DocxMediaItem] = []
    for m_name in media_names[:DEFAULT_MAX_MEDIA_ITEMS]:
        info = zf.getinfo(m_name)
        sz = int(info.file_size or 0)
        digest = ""
        if sz <= 20 * 1024 * 1024:
            try:
                h = hashlib.sha256()
                with zf.open(info, "r") as fh:
                    while True:
                        chunk = fh.read(65536)
                        if not chunk:
                            break
                        h.update(chunk)
                digest = h.hexdigest()
            except (RuntimeError, OSError, ValueError):
                digest = ""
        fname = os.path.basename(m_name)
        ext = os.path.splitext(fname)[1].lower()
        items.append(
            DocxMediaItem(
                media_path=m_name,
                filename=fname,
                ext=ext,
                size_bytes=sz,
                sha256=digest,
                is_previewable_image=(ext in IMAGE_MEDIA_EXTS),
            )
        )
    return items


def read_docx_media_bytes(source, media_path: str, max_bytes: int = 15 * 1024 * 1024) -> Optional[bytes]:
    """Verilen .docx kaynağı içinden belirtilen word/media/... dosyasının ham baytlarını döndürür."""
    if not media_path:
        return None
    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            if media_path not in zf.namelist():
                return None
            return _read_zip_member_limited(zf, media_path, max_bytes)
    except (zipfile.BadZipFile, OSError, RuntimeError, ValueError):
        return None


def parse_docx_document(
    source,
    include_media: bool = True,
    max_file_bytes: int = DEFAULT_MAX_DOCX_BYTES,
    max_xml_bytes: int = DEFAULT_MAX_XML_BYTES,
) -> DocxDocument:
    """Verilen .docx dosya yolunu veya bayt içeriğini yapısal bloklar, medya ve meta veriler halinde ayrıştırır."""
    if isinstance(source, str):
        if not source or not os.path.isfile(source):
            return DocxDocument(error="Word dosyası bulunamadı.")
        try:
            fsize = os.path.getsize(source)
        except OSError as err:
            return DocxDocument(error=f"Dosya boyutu okunamadı: {err}")
        if fsize > max_file_bytes:
            return DocxDocument(error="Word belgesi boyut sınırını aşıyor (>50 MB).")
    elif isinstance(source, (bytes, bytearray)):
        if len(source) > max_file_bytes:
            return DocxDocument(error="Word belgesi boyut sınırını aşıyor (>50 MB).")
    else:
        return DocxDocument(error="Geçersiz Word belge kaynağı.")

    if is_encrypted_ole_docx(source):
        return DocxDocument(error="Parolalı/şifreli veya eski biçimli Word belgesi (içerik okunamıyor).")

    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                return DocxDocument(error="Geçerli bir .docx belgesi değil (word/document.xml eksik).")

            doc_xml = _read_zip_member_limited(zf, "word/document.xml", max_xml_bytes)
            if doc_xml is None:
                return DocxDocument(error="Belge XML içeriği güvenlik sınırını aşıyor.")

            blocks, table_count, has_tracked = _parse_body_blocks(doc_xml)

            aux_specs = []
            for h_name in sorted(n for n in names if n.startswith("word/header") and n.endswith(".xml")):
                aux_specs.append((h_name, "header", "Üstbilgi"))
            for f_name in sorted(n for n in names if n.startswith("word/footer") and n.endswith(".xml")):
                aux_specs.append((f_name, "footer", "Altbilgi"))
            if "word/footnotes.xml" in names:
                aux_specs.append(("word/footnotes.xml", "footnote", "Dipnot"))
            if "word/endnotes.xml" in names:
                aux_specs.append(("word/endnotes.xml", "footnote", "Sonnot"))
            if "word/comments.xml" in names:
                aux_specs.append(("word/comments.xml", "comment", "Yorum"))

            for part_name, p_kind, p_label in aux_specs:
                raw_part = _read_zip_member_limited(zf, part_name, max_xml_bytes)
                if raw_part is None:
                    continue
                aux_blocks, aux_trk = _parse_aux_xml_blocks(raw_part, p_kind, p_label)
                has_tracked = has_tracked or aux_trk
                blocks.extend(aux_blocks)

            media_items = _extract_media_items(zf, names) if include_media else []
            metadata = _parse_metadata(zf, names, blocks, table_count, media_items, has_tracked)
            return DocxDocument(blocks=blocks, media=media_items, metadata=metadata, error="")
    except zipfile.BadZipFile:
        return DocxDocument(error="Bozuk veya geçersiz .docx arşivi.")
    except ET.ParseError:
        return DocxDocument(error="Word belgesi XML yapısı çözümlenemedi.")
    except (RuntimeError, OSError, KeyError, ValueError) as err:
        return DocxDocument(error=f"Word belgesi okunamadı: {err}")
