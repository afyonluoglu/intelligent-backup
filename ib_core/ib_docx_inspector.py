"""Word (.docx/.docm) belgeleri için OOXML meta verisi, SHA-256, güvenlik ve font denetim motoru."""

from dataclasses import dataclass, field
import hashlib
import os
import re
from typing import Dict, List, Optional
import xml.etree.ElementTree as ET
import zipfile

from ib_core.ib_docx_parser import _local_tag, _read_attr, _read_zip_member_limited
from ib_core.ib_docx_rich_parser import DocxRichDocument, DocxRichParagraph, DocxRichTable, parse_docx_rich_document


@dataclass
class DocxInspectionReport:
    """Belge Özellikleri ve Teknik Denetçi penceresinin tüm OOXML, güvenlik ve font verilerini taşır."""

    file_path: str = ""
    size_bytes: int = 0
    sha256: str = ""
    title: str = ""
    subject: str = ""
    keywords: str = ""
    author: str = ""
    last_modified_by: str = ""
    created: str = ""
    modified: str = ""
    revision: str = ""
    pages: int = 0
    words: int = 0
    chars_no_spaces: int = 0
    chars_with_spaces: int = 0
    paragraphs: int = 0
    tables: int = 0
    images: int = 0
    has_tracked_changes: bool = False
    has_comments: bool = False
    comment_count: int = 0
    has_ole_objects: bool = False
    ole_count: int = 0
    has_macros: bool = False
    font_families: List[str] = field(default_factory=list)
    error: str = ""


def _compute_file_sha256(file_path: str) -> str:
    """Dosyanın SHA-256 özetini 64 KB parçalar halinde belleği yormadan hesaplar."""
    if not file_path or not os.path.isfile(file_path):
        return ""
    digest = hashlib.sha256()
    try:
        with open(file_path, "rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()
    except OSError:
        return ""


def _safe_int(val: str) -> int:
    """Sayısal XML metnini güvenli biçimde pozitif tam sayıya dönüştürür."""
    try:
        return max(0, int(float(str(val or "0").strip())))
    except (TypeError, ValueError):
        return 0


def _format_iso_date(raw: str) -> str:
    """ISO tarih-saat dizesini okunabilir YYYY-AA-GG SS:DD biçimine kısaltır."""
    cleaned = str(raw or "").strip()
    if len(cleaned) >= 16 and "T" in cleaned:
        return cleaned[:16].replace("T", " ")
    return cleaned[:10] if len(cleaned) >= 10 else cleaned


def _parse_ooxml_extended_props(zf: zipfile.ZipFile, names: set) -> Dict[str, object]:
    """docProps/core.xml ve docProps/app.xml dosyalarından ayrıntılı meta verileri okur."""
    props: Dict[str, object] = {}
    if "docProps/core.xml" in names:
        raw_core = _read_zip_member_limited(zf, "docProps/core.xml", 2 * 1024 * 1024)
        if raw_core:
            try:
                root = ET.fromstring(raw_core)
                tag_map = {
                    "title": "title",
                    "subject": "subject",
                    "keywords": "keywords",
                    "creator": "author",
                    "lastmodifiedby": "last_modified_by",
                    "revision": "revision",
                }
                for node in root.iter():
                    lt = _local_tag(node.tag).lower()
                    txt = (node.text or "").strip()
                    if not txt:
                        continue
                    if lt in tag_map:
                        props[tag_map[lt]] = txt
                    elif lt in ("created", "modified"):
                        props[lt] = _format_iso_date(txt)
            except ET.ParseError:
                pass
    if "docProps/app.xml" in names:
        raw_app = _read_zip_member_limited(zf, "docProps/app.xml", 2 * 1024 * 1024)
        if raw_app:
            try:
                root = ET.fromstring(raw_app)
                int_map = {
                    "pages": "pages",
                    "words": "words",
                    "characters": "chars_no_spaces",
                    "characterswithspaces": "chars_with_spaces",
                    "paragraphs": "paragraphs",
                }
                for node in root.iter():
                    lt = _local_tag(node.tag).lower()
                    if lt in int_map and (node.text or "").strip():
                        props[int_map[lt]] = _safe_int(node.text or "0")
            except ET.ParseError:
                pass
    return props


def _collect_doc_fonts(
    doc: Optional[DocxRichDocument],
    zf: Optional[zipfile.ZipFile],
    names: set,
) -> List[str]:
    """Belge run'larından ve OOXML fontTable.xml/styles.xml kaynaklarından benzersiz yazı tipi adlarını toplar."""
    seen: Dict[str, str] = {}

    def _add(name: str) -> None:
        cleaned = str(name or "").strip()
        if cleaned and cleaned.lower() not in seen:
            seen[cleaned.lower()] = cleaned

    if doc is not None:
        for el in (getattr(doc, "elements", ()) or ()):
            if isinstance(el, DocxRichParagraph):
                for r in (el.runs or ()):
                    _add(getattr(r, "font_family", ""))
            elif isinstance(el, DocxRichTable):
                for row in (el.rows or ()):
                    for cell in row:
                        for cp in (cell.paragraphs or ()):
                            for r in (cp.runs or ()):
                                _add(getattr(r, "font_family", ""))

    if zf is not None and "word/fontTable.xml" in names:
        raw_ft = _read_zip_member_limited(zf, "word/fontTable.xml", 2 * 1024 * 1024)
        if raw_ft:
            try:
                root = ET.fromstring(raw_ft)
                for node in root.iter():
                    if _local_tag(node.tag) == "font":
                        _add(_read_attr(node, "name"))
            except ET.ParseError:
                pass
    if not seen:
        _add("Segoe UI")
    return list(seen.values())


def _fallback_text_counts(doc: Optional[DocxRichDocument]) -> tuple[int, int, int, int]:
    """app.xml eksikse belge gövdesinden kelime, boşluksuz/boşluklu karakter ve paragraf sayılarını hesaplar."""
    if doc is None:
        return 0, 0, 0, 0
    lines: List[str] = []
    para_cnt = 0
    for el in (getattr(doc, "elements", ()) or ()):
        if isinstance(el, DocxRichParagraph):
            if el.plain_text:
                lines.append(el.plain_text)
                para_cnt += 1
        elif isinstance(el, DocxRichTable):
            for row in (el.rows or ()):
                for cell in row:
                    for cp in (cell.paragraphs or ()):
                        if cp.plain_text:
                            lines.append(cp.plain_text)
    full = "\n".join(lines)
    words = len(re.findall(r"\w+", full))
    chars_with = len(full)
    chars_no = len(re.sub(r"\s+", "", full))
    return words, chars_no, chars_with, para_cnt


def inspect_docx_file(file_path: str, doc: Optional[DocxRichDocument] = None) -> DocxInspectionReport:
    """Belirtilen .docx/.docm dosyası için kapsamlı OOXML, SHA-256, güvenlik ve font raporu üretir."""
    norm_path = os.path.normpath(str(file_path or "")) if file_path else ""
    if not norm_path or not os.path.isfile(norm_path):
        return DocxInspectionReport(file_path=norm_path, error="Word dosyası diskte bulunamadı.")

    try:
        f_size = int(os.path.getsize(norm_path))
    except OSError as exc:
        return DocxInspectionReport(file_path=norm_path, error=f"Dosya bilgisi okunamadı: {exc}")

    rich_doc = doc if doc is not None else parse_docx_rich_document(norm_path, include_media=True)
    meta = getattr(rich_doc, "metadata", None)
    sha = _compute_file_sha256(norm_path)

    ext_props: Dict[str, object] = {}
    ole_files: List[str] = []
    has_macros = norm_path.lower().endswith(".docm")
    comment_count = sum(1 for a in (getattr(rich_doc, "aux_items", ()) or ()) if getattr(a, "kind", "") == "comment")
    fonts: List[str] = []

    try:
        with zipfile.ZipFile(norm_path, "r") as zf:
            names = set(zf.namelist())
            ext_props = _parse_ooxml_extended_props(zf, names)
            ole_files = [
                n for n in names
                if n.startswith("word/embeddings/") and not n.endswith("/")
            ]
            if any(
                n.endswith(("vbaProject.bin", "vbaData.xml")) or "vbaProject" in n
                for n in names
            ):
                has_macros = True
            if comment_count == 0 and "word/comments.xml" in names:
                raw_c = _read_zip_member_limited(zf, "word/comments.xml", 4 * 1024 * 1024)
                if raw_c:
                    try:
                        c_root = ET.fromstring(raw_c)
                        comment_count = sum(1 for ch in c_root.iter() if _local_tag(ch.tag) == "comment")
                    except ET.ParseError:
                        comment_count = 1
            fonts = _collect_doc_fonts(rich_doc, zf, names)
    except (zipfile.BadZipFile, OSError):
        fonts = _collect_doc_fonts(rich_doc, None, set())

    fb_words, fb_no_sp, fb_with_sp, fb_paras = _fallback_text_counts(rich_doc)
    words_val = int(ext_props.get("words") or getattr(meta, "words", 0) or fb_words)
    chars_no = int(ext_props.get("chars_no_spaces") or fb_no_sp)
    chars_with = int(ext_props.get("chars_with_spaces") or max(chars_no, fb_with_sp))
    paras_val = int(getattr(meta, "paragraph_count", 0) or ext_props.get("paragraphs") or fb_paras)

    return DocxInspectionReport(
        file_path=norm_path,
        size_bytes=f_size,
        sha256=sha,
        title=str(ext_props.get("title") or getattr(meta, "title", "") or ""),
        subject=str(ext_props.get("subject") or ""),
        keywords=str(ext_props.get("keywords") or ""),
        author=str(ext_props.get("author") or getattr(meta, "author", "") or ""),
        last_modified_by=str(ext_props.get("last_modified_by") or getattr(meta, "last_modified_by", "") or ""),
        created=str(ext_props.get("created") or ""),
        modified=str(ext_props.get("modified") or ""),
        revision=str(ext_props.get("revision") or getattr(meta, "revision", "") or ""),
        pages=int(ext_props.get("pages") or getattr(meta, "pages", 0) or 0),
        words=words_val,
        chars_no_spaces=chars_no,
        chars_with_spaces=chars_with,
        paragraphs=paras_val,
        tables=int(getattr(meta, "table_count", 0) or 0),
        images=int(getattr(meta, "media_count", 0) or 0),
        has_tracked_changes=bool(getattr(meta, "has_tracked_changes", False)),
        has_comments=bool(comment_count > 0),
        comment_count=comment_count,
        has_ole_objects=bool(ole_files),
        ole_count=len(ole_files),
        has_macros=bool(has_macros),
        font_families=fonts,
        error=str(getattr(rich_doc, "error", "") or ""),
    )
