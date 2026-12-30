"""Dosya içi metin (Grep) arama, kodlama algılama, .zip arşivi içi arama ve kopya gruplama yardımcıları."""

from dataclasses import dataclass, field
from datetime import datetime
import io
import os
import xml.etree.ElementTree as ET
import zipfile

from ib_core.ib_duplicate_finder import DuplicateFinder
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_src_content_query import (
    CompiledContentQuery,
    compile_content_pattern,
    validate_content_query,
)
from ib_core.ib_udf_parser import extract_udf_text

DEFAULT_MAX_CONTENT_MB = 20.0
MAX_ZIP_MEMBER_BYTES = 10 * 1024 * 1024
_DOCX_XML_MAX_BYTES = 16 * 1024 * 1024
_BINARY_PROBE_BYTES = 4096


@dataclass
class ContentMatchLine:
    """Dosya içi metin aramasında eşleşen tek bir satırı ve karakter aralıklarını tutar."""

    line_no: int
    line_text: str
    spans: list = field(default_factory=list)


@dataclass
class ContentSearchResult:
    """Tek bir dosya veya arşiv üyesi için içerik arama sonucunu temsil eder."""

    matched: bool
    match_count: int = 0
    lines: list = field(default_factory=list)
    encoding: str = ""
    skipped_too_large: bool = False


@dataclass
class ContentSearchOptions:
    """Dosya içi metin arama seçeneklerini taşır."""

    query: str = ""
    use_regex: bool = False
    case_sensitive: bool = False
    whole_word: bool = False
    invert_match: bool = False
    max_file_mb: float = DEFAULT_MAX_CONTENT_MB
    max_snippet_lines: int = 25
    search_in_docx: bool = True
    search_in_udf: bool = True
    search_in_pdf: bool = True


def is_binary_bytes(sample):
    """Örnek bayt dizisinin ikili (binary) dosya içeriği olup olmadığını null-byte kontrolüyle belirler."""
    if not sample:
        return False
    probe = sample[:_BINARY_PROBE_BYTES]
    if probe.startswith((b"\xff\xfe", b"\xfe\xff")):
        return False
    return b"\x00" in probe


def decode_text_bytes(raw):
    """Ham bayt dizisini Türkçe Windows (CP1254) ve UTF kodlamalarıyla güvenli biçimde çözer."""
    if not raw:
        return "", "utf-8"
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8", "cp1254", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8"


def search_text_content(text, pattern, invert_match=False, max_snippet_lines=25):
    """Çözülmüş metin içinde (mantıksal ifade veya Regex ile) eşleşmeleri bulur ve ContentSearchResult döndürür."""
    if pattern is None:
        return ContentSearchResult(matched=True, match_count=0, lines=[])

    if isinstance(pattern, CompiledContentQuery):
        doc_matched = pattern.evaluate_text(text)
        if invert_match:
            return ContentSearchResult(matched=(not doc_matched), match_count=0, lines=[])
        if not doc_matched:
            return ContentSearchResult(matched=False, match_count=0, lines=[])

    matched_lines = []
    total_hits = 0
    for idx, line in enumerate(text.splitlines(), start=1):
        spans = [m.span() for m in pattern.finditer(line)]
        if spans:
            total_hits += len(spans)
            if len(matched_lines) < max_snippet_lines:
                clean_line = line if len(line) <= 320 else line[:317] + "..."
                clipped_spans = [(s, min(e, len(clean_line))) for s, e in spans if s < len(clean_line)]
                matched_lines.append(ContentMatchLine(line_no=idx, line_text=clean_line, spans=clipped_spans))

    if isinstance(pattern, CompiledContentQuery):
        return ContentSearchResult(matched=True, match_count=total_hits, lines=matched_lines)
    if invert_match:
        return ContentSearchResult(matched=(total_hits == 0), match_count=0, lines=[])
    return ContentSearchResult(matched=(total_hits > 0), match_count=total_hits, lines=matched_lines)


def _collect_docx_xml_paragraphs(xml_bytes):
    """Word XML baytlarından (<w:p> düğümleri üzerinden) temiz paragraf metinlerini sırayla çıkarır."""
    root = ET.fromstring(xml_bytes)

    def _extract_runs(node, out_parts):
        for child in node:
            tag = child.tag if isinstance(child.tag, str) else ""
            local = tag.rsplit("}", 1)[-1]
            if local == "p":
                continue
            if local == "t":
                if child.text:
                    out_parts.append(child.text)
            elif local == "tab":
                out_parts.append("\t")
            elif local in ("br", "cr"):
                out_parts.append(" ")
            _extract_runs(child, out_parts)

    paragraphs = []
    for elem in root.iter():
        tag = elem.tag if isinstance(elem.tag, str) else ""
        if tag.rsplit("}", 1)[-1] == "p":
            parts = []
            _extract_runs(elem, parts)
            line = "".join(parts).strip()
            if line:
                paragraphs.append(line)
    return paragraphs


def extract_docx_paragraphs(source, max_xml_bytes=_DOCX_XML_MAX_BYTES):
    """Kütüphanesiz stdlib zipfile + ElementTree ile .docx gövde, tablo, üst/alt bilgi paragraflarını okur."""
    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                return None

            parts = ["word/document.xml"]
            parts.extend(sorted(n for n in names if n.startswith("word/header") and n.endswith(".xml")))
            parts.extend(sorted(n for n in names if n.startswith("word/footer") and n.endswith(".xml")))
            for extra in ("word/footnotes.xml", "word/endnotes.xml"):
                if extra in names:
                    parts.append(extra)

            paragraphs = []
            for part_name in parts:
                zinfo = zf.getinfo(part_name)
                if int(zinfo.file_size or 0) > max_xml_bytes:
                    continue
                with zf.open(zinfo, "r") as fh:
                    xml_bytes = fh.read(max_xml_bytes + 1)
                if len(xml_bytes) > max_xml_bytes:
                    continue
                paragraphs.extend(_collect_docx_xml_paragraphs(xml_bytes))
            return paragraphs
    except (zipfile.BadZipFile, RuntimeError, OSError, KeyError, ET.ParseError, ValueError):
        return None


def extract_docx_text(source, max_xml_bytes=_DOCX_XML_MAX_BYTES):
    """Verilen .docx dosya yolu veya bayt içeriğinden birleştirilmiş düz metin döndürür; bozuksa None verir."""
    paragraphs = extract_docx_paragraphs(source, max_xml_bytes=max_xml_bytes)
    if paragraphs is None:
        return None
    return "\n".join(paragraphs)


def search_pdf_content(source, pattern, invert_match=False, max_snippet_lines=25, cancel_event=None):
    """PDF dosyası veya bellek baytlarında sayfa bazlı (Boolean/Regex) metin araması yapar; line_no 1-tabanlı sayfa no'dur."""
    if pattern is None:
        return ContentSearchResult(matched=True, match_count=0, lines=[], encoding="pdf-text")
    from ib_core.ib_pdf_engine import PdfEngineDocument

    page_texts = []
    try:
        with PdfEngineDocument(source, cache_max_items=1, cache_max_mb=8) as doc:
            if doc.error or doc.needs_password or doc.page_count <= 0:
                return ContentSearchResult(matched=False)
            for p_idx in range(doc.page_count):
                if cancel_event is not None and cancel_event.is_set():
                    return ContentSearchResult(matched=False)
                page_texts.append(doc.get_page_text(p_idx))
    except Exception:
        return ContentSearchResult(matched=False)

    full_text = "\n".join(page_texts)
    if isinstance(pattern, CompiledContentQuery):
        doc_matched = pattern.evaluate_text(full_text)
        if invert_match:
            return ContentSearchResult(matched=(not doc_matched), match_count=0, lines=[], encoding="pdf-text")
        if not doc_matched:
            return ContentSearchResult(matched=False, encoding="pdf-text")

    matched_lines = []
    total_hits = 0
    for page_no, p_text in enumerate(page_texts, start=1):
        if cancel_event is not None and cancel_event.is_set():
            return ContentSearchResult(matched=False)
        for line in p_text.splitlines():
            spans = [m.span() for m in pattern.finditer(line)]
            if spans:
                total_hits += len(spans)
                if len(matched_lines) < max_snippet_lines:
                    clean_line = line if len(line) <= 320 else line[:317] + "..."
                    clipped_spans = [(s, min(e, len(clean_line))) for s, e in spans if s < len(clean_line)]
                    matched_lines.append(ContentMatchLine(line_no=page_no, line_text=clean_line, spans=clipped_spans))

    if isinstance(pattern, CompiledContentQuery):
        return ContentSearchResult(matched=True, match_count=total_hits, lines=matched_lines, encoding="pdf-text")
    if invert_match:
        return ContentSearchResult(matched=(total_hits == 0), match_count=0, lines=[], encoding="pdf-text")
    return ContentSearchResult(matched=(total_hits > 0), match_count=total_hits, lines=matched_lines, encoding="pdf-text")


def search_file_content(file_path, options, pattern=None, cancel_event=None):
    """Yerel dosyayı boyut ve ikili dosya korumalarıyla okuyup düz metin, .docx, .udf veya .pdf içi metin araması yapar."""
    if cancel_event is not None and cancel_event.is_set():
        return ContentSearchResult(matched=False)
    low_path = str(file_path or "").lower()
    is_docx = low_path.endswith(".docx")
    is_udf = low_path.endswith(".udf")
    is_pdf = low_path.endswith(".pdf")
    if is_docx and not getattr(options, "search_in_docx", True):
        return ContentSearchResult(matched=False)
    if is_udf and not getattr(options, "search_in_udf", True):
        return ContentSearchResult(matched=False)
    if is_pdf and not getattr(options, "search_in_pdf", True):
        return ContentSearchResult(matched=False)
    try:
        max_bytes = int(max(0.1, float(options.max_file_mb or DEFAULT_MAX_CONTENT_MB)) * 1024 * 1024)
        fsize = os.path.getsize(file_path)
        if fsize > max_bytes:
            return ContentSearchResult(matched=False, skipped_too_large=True)
        if is_pdf:
            compiled = pattern or compile_content_pattern(options)
            return search_pdf_content(
                file_path,
                compiled,
                invert_match=bool(options.invert_match),
                max_snippet_lines=int(options.max_snippet_lines or 25),
                cancel_event=cancel_event,
            )
        if is_docx:
            text = extract_docx_text(file_path)
            if text is None:
                return ContentSearchResult(matched=False)
            enc = "docx-xml"
        elif is_udf:
            text = extract_udf_text(file_path)
            if text is None:
                return ContentSearchResult(matched=False)
            enc = "udf-xml"
        else:
            with open(file_path, "rb") as fh:
                head = fh.read(_BINARY_PROBE_BYTES)
                if is_binary_bytes(head):
                    return ContentSearchResult(matched=False)
                rest = fh.read()
            raw = head + rest
            text, enc = decode_text_bytes(raw)
    except OSError:
        return ContentSearchResult(matched=False)

    if cancel_event is not None and cancel_event.is_set():
        return ContentSearchResult(matched=False)

    compiled = pattern or compile_content_pattern(options)
    res = search_text_content(
        text,
        compiled,
        invert_match=bool(options.invert_match),
        max_snippet_lines=int(options.max_snippet_lines or 25),
    )
    res.encoding = enc
    return res


def _matches_archive_member_filters(zinfo, config):
    """ZIP arşiv üyesinin boyut ve değiştirme tarihi filtrelerine uyup uymadığını kontrol eder."""
    if config.target_kind == "folders":
        return False
    fsize = int(zinfo.file_size or 0)
    if config.target_kind == "empty_only" and fsize != 0:
        return False
    if config.min_size_bytes is not None and fsize < config.min_size_bytes:
        return False
    if config.max_size_bytes is not None and fsize > config.max_size_bytes:
        return False
    if config.date_from_ts is not None or config.date_to_ts is not None:
        try:
            dt = datetime(*zinfo.date_time)
            ts = dt.timestamp()
        except (ValueError, OSError, OverflowError):
            ts = 0.0
        if config.date_from_ts is not None and ts < config.date_from_ts:
            return False
        if config.date_to_ts is not None and ts > config.date_to_ts:
            return False
    return True


def search_zip_archive(
    zip_path,
    root_dir,
    matcher,
    config,
    content_options=None,
    pattern=None,
    cancel_event=None,
    skipped_large_out=None,
):
    """Tek bir .zip arşivinin içindeki dosyaları maske, metadata ve isteğe bağlı metin içeriğine göre tarar."""
    from ib_core.ib_src_engine import SearchResultItem

    results = []
    zip_name = os.path.basename(zip_path)
    zip_parent = os.path.dirname(zip_path)
    rel_dir = os.path.relpath(zip_parent, root_dir) if root_dir else "."
    if rel_dir == ".":
        rel_dir = ".\\"

    max_content_bytes = MAX_ZIP_MEMBER_BYTES
    if content_options is not None:
        max_content_bytes = min(
            MAX_ZIP_MEMBER_BYTES,
            int(max(0.1, float(content_options.max_file_mb or DEFAULT_MAX_CONTENT_MB)) * 1024 * 1024),
        )

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for zinfo in zf.infolist():
                if cancel_event is not None and cancel_event.is_set():
                    break
                if zinfo.is_dir():
                    continue
                member_norm = zinfo.filename.replace("/", "\\").lstrip("\\")
                member_base = os.path.basename(member_norm)
                if not member_base:
                    continue
                if not _matches_archive_member_filters(zinfo, config):
                    continue
                if not matcher.matches(member_base, member_norm, is_folder=False):
                    continue

                match_lines = []
                match_count = 0
                summary = "ZIP Üyesi"
                if pattern is not None and content_options is not None:
                    low_member = member_base.lower()
                    is_docx_member = low_member.endswith(".docx")
                    is_udf_member = low_member.endswith(".udf")
                    is_pdf_member = low_member.endswith(".pdf")
                    if is_docx_member and not getattr(content_options, "search_in_docx", True):
                        continue
                    if is_udf_member and not getattr(content_options, "search_in_udf", True):
                        continue
                    if is_pdf_member and not getattr(content_options, "search_in_pdf", True):
                        continue
                    member_size = int(zinfo.file_size or 0)
                    if member_size > max_content_bytes:
                        if skipped_large_out is not None:
                            skipped_large_out.append((f"{zip_path} → {zinfo.filename}", member_size))
                        continue
                    try:
                        with zf.open(zinfo, "r") as mf:
                            if is_docx_member or is_udf_member or is_pdf_member:
                                raw = mf.read(max_content_bytes + 1)
                            else:
                                head = mf.read(_BINARY_PROBE_BYTES)
                                if is_binary_bytes(head):
                                    continue
                                raw = head + mf.read(max_content_bytes - len(head) + 1)
                        if len(raw) > max_content_bytes:
                            if skipped_large_out is not None:
                                skipped_large_out.append((f"{zip_path} → {zinfo.filename}", len(raw)))
                            continue
                    except (RuntimeError, zipfile.BadZipFile, OSError):
                        continue

                    if is_pdf_member:
                        cres = search_pdf_content(
                            raw,
                            pattern,
                            invert_match=bool(content_options.invert_match),
                            max_snippet_lines=int(content_options.max_snippet_lines or 25),
                            cancel_event=cancel_event,
                        )
                    else:
                        if is_docx_member:
                            text = extract_docx_text(io.BytesIO(raw))
                            if text is None:
                                continue
                        elif is_udf_member:
                            text = extract_udf_text(io.BytesIO(raw))
                            if text is None:
                                continue
                        else:
                            text, _enc = decode_text_bytes(raw)
                        cres = search_text_content(
                            text,
                            pattern,
                            invert_match=bool(content_options.invert_match),
                            max_snippet_lines=int(content_options.max_snippet_lines or 25),
                        )
                    if not cres.matched:
                        continue
                    match_lines = cres.lines
                    match_count = cres.match_count
                    if content_options.invert_match:
                        summary = "İçermiyor"
                    elif not match_lines:
                        summary = "Eşleşti"
                    elif is_pdf_member:
                        summary = f"{len({ml.line_no for ml in match_lines})} sayfa"
                    elif is_docx_member or is_udf_member:
                        summary = f"{len(match_lines)} paragraf"
                    else:
                        summary = f"{len(match_lines)} satır"

                try:
                    dt = datetime(*zinfo.date_time)
                    mtime_ts = dt.timestamp()
                    date_disp = dt.strftime("%d.%m.%Y %H:%M")
                except (ValueError, OSError, OverflowError):
                    mtime_ts = 0.0
                    date_disp = "-"

                ext = os.path.splitext(member_base)[1].lower()
                inner_type = MTPService.get_file_type(ext)
                fsize = int(zinfo.file_size or 0)
                results.append(
                    SearchResultItem(
                        name=f"{zip_name} → {zinfo.filename}",
                        full_path=zip_path,
                        parent_dir=zip_parent,
                        rel_dir=rel_dir,
                        rel_path=f"{os.path.relpath(zip_path, root_dir)} → {zinfo.filename}",
                        is_folder=False,
                        file_type=f"ZIP / {inner_type}",
                        size_bytes=fsize,
                        size_display=MTPService.format_file_size(fsize),
                        mtime_ts=mtime_ts,
                        date_display=date_disp,
                        match_summary=summary,
                        ext=ext,
                        match_lines=match_lines,
                        match_count=match_count,
                        is_archive_member=True,
                        archive_path=zip_path,
                        member_name=zinfo.filename,
                    )
                )
    except (zipfile.BadZipFile, OSError, RuntimeError):
        return []
    return results


def read_zip_member_bytes(zip_path, member_name, max_bytes=2 * 1024 * 1024):
    """Ön izleme veya çıkarma için bir ZIP arşiv üyesinin ham baytlarını güvenli sınırla okur."""
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zinfo = zf.getinfo(member_name)
            if int(zinfo.file_size or 0) > max_bytes:
                return None, f"Arşiv üyesi ön izleme sınırını ({MTPService.format_file_size(max_bytes)}) aşıyor."
            with zf.open(zinfo, "r") as fh:
                return fh.read(max_bytes), ""
    except (KeyError, zipfile.BadZipFile, RuntimeError, OSError) as exc:
        return None, str(exc)


def find_duplicates_in_paths(file_paths, cancel_check=None):
    """Verilen yerel dosya yolu listesinde DuplicateFinder hash motoruyla kopya gruplarını ve tasarruf baytını bulur."""
    size_groups = {}
    seen = set()
    for fp in file_paths or []:
        if cancel_check and cancel_check():
            return [], 0
        if not fp or not os.path.isfile(fp):
            continue
        key = os.path.normcase(os.path.abspath(fp))
        if key in seen:
            continue
        seen.add(key)
        try:
            sz = int(os.path.getsize(fp))
        except OSError:
            continue
        if sz > 0:
            size_groups.setdefault(sz, []).append(fp)

    partial_groups = {}
    for sz, paths in size_groups.items():
        if len(paths) < 2:
            continue
        for p in paths:
            if cancel_check and cancel_check():
                return [], 0
            try:
                ph = DuplicateFinder._partial_hash(p, sz)
                partial_groups.setdefault((sz, ph), []).append(p)
            except OSError:
                continue

    dup_groups = []
    wasted_bytes = 0
    for (sz, _ph), paths in partial_groups.items():
        if len(paths) < 2:
            continue
        if sz <= DuplicateFinder.CHUNK_SIZE * 2:
            dup_groups.append((sz, paths))
            wasted_bytes += sz * (len(paths) - 1)
            continue
        full_groups = {}
        for p in paths:
            if cancel_check and cancel_check():
                return [], 0
            fh = DuplicateFinder._full_hash(p, cancel_check=cancel_check)
            if fh:
                full_groups.setdefault(fh, []).append(p)
        for g_paths in full_groups.values():
            if len(g_paths) > 1:
                dup_groups.append((sz, g_paths))
                wasted_bytes += sz * (len(g_paths) - 1)

    dup_groups.sort(key=lambda item: item[0] * (len(item[1]) - 1), reverse=True)
    return dup_groups, wasted_bytes
