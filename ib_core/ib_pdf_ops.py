"""PDF belgeleri için salt-okunur işlem motoru: tablo çıkarımı, sayfa ayırma, birleştirme ve çoklu dışa aktarma."""

import csv
from dataclasses import dataclass, field
import os
import re
import statistics
from typing import Callable, Dict, List, Optional, Tuple

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI
from ib_core.ib_udf_redactor import RedactionOptions, _RedactionContext, _TYPE_TITLES

_ALL_PAGE_TOKENS = {"", "tümü", "tumu", "all", "*"}
_RANGE_PART_RE = re.compile(r"^(\d+)\s*(?:-\s*(\d+))?$")


@dataclass(frozen=True)
class PdfExtractedTable:
    """Bir PDF sayfasından otomatik algılanan tek bir tablonun verilerini temsil eder."""

    page_index: int
    table_index: int
    rows: List[List[str]]
    bbox: Tuple[float, float, float, float]

    @property
    def row_count(self) -> int:
        """Tablodaki toplam satır sayısını döndürür."""
        return len(self.rows)

    @property
    def col_count(self) -> int:
        """Tablodaki en geniş sütun sayısını döndürür."""
        return max((len(r) for r in self.rows), default=0)


def parse_pdf_page_ranges(range_spec: str, page_count: int) -> List[int]:
    """1-tabanlı sayfa aralığı dizgesini (ör. '1-3, 7, 12-15') tekilleştirilmiş 0-tabanlı indekslere çevirir."""
    total = int(page_count or 0)
    if total <= 0:
        raise ValueError("PDF belgesinde geçerli sayfa bulunmuyor.")

    raw = str(range_spec or "").strip()
    if raw.lower() in _ALL_PAGE_TOKENS:
        return list(range(total))

    tokens = [t.strip() for t in re.split(r"[,;]+", raw) if t.strip()]
    if not tokens:
        return list(range(total))

    result: List[int] = []
    seen = set()
    for tok in tokens:
        m = _RANGE_PART_RE.match(tok)
        if not m:
            raise ValueError(f"Geçersiz sayfa aralığı: '{tok}'. Örnek kullanım: 1-3, 7, 12-15")
        start_1 = int(m.group(1))
        end_1 = int(m.group(2)) if m.group(2) is not None else start_1
        if start_1 < 1 or start_1 > total or end_1 < 1 or end_1 > total:
            raise ValueError(f"Sayfa numarası 1–{total} aralığında olmalıdır: '{tok}'")
        step = 1 if end_1 >= start_1 else -1
        for p1 in range(start_1, end_1 + step, step):
            idx = p1 - 1
            if idx not in seen:
                seen.add(idx)
                result.append(idx)

    if not result:
        raise ValueError("En az bir geçerli sayfa seçilmelidir.")
    return result


def _clean_table_cell(value) -> str:
    """Tablo hücresindeki satır sonu ve fazla boşlukları tek boşluğa normalize eder."""
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def _normalize_table_rows(raw_rows) -> List[List[str]]:
    """Boş satırları temizleyip tüm satırları aynı sütun sayısına tamamlar."""
    cleaned: List[List[str]] = []
    for row in raw_rows or []:
        cells = [_clean_table_cell(c) for c in (row or [])]
        if any(cells):
            cleaned.append(cells)
    if not cleaned:
        return []
    width = max(len(r) for r in cleaned)
    return [r + [""] * (width - len(r)) for r in cleaned]


def extract_pdf_page_tables(engine, page_index: int) -> List[PdfExtractedTable]:
    """Belirtilen sayfadaki tabloları PyMuPDF find_tables() ile otomatik algılayıp döndürür."""
    if fitz is None or engine is None:
        return []
    idx = int(page_index)
    results: List[PdfExtractedTable] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return []
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return []
        if not (0 <= idx < int(doc.page_count or 0)):
            return []
        page = doc.load_page(idx)
        finder = page.find_tables()
        tables = list(getattr(finder, "tables", None) or [])
        for t_idx, tbl in enumerate(tables):
            rows = _normalize_table_rows(tbl.extract())
            if not rows:
                continue
            raw_bbox = getattr(tbl, "bbox", (0.0, 0.0, 0.0, 0.0)) or (0.0, 0.0, 0.0, 0.0)
            bbox = (float(raw_bbox[0]), float(raw_bbox[1]), float(raw_bbox[2]), float(raw_bbox[3]))
            results.append(
                PdfExtractedTable(
                    page_index=idx,
                    table_index=len(results),
                    rows=rows,
                    bbox=bbox,
                )
            )
    return results


def format_table_as_tsv(rows: List[List[str]]) -> str:
    """Tablo satırlarını Excel'e doğrudan yapıştırılabilir TSV (sekme ayrımlı) biçimine çevirir."""
    normalized = _normalize_table_rows(rows)
    if not normalized:
        return ""
    lines = ["\t".join(_clean_table_cell(c) for c in row) for row in normalized]
    return "\n".join(lines)


def _escape_md_cell(value: str) -> str:
    """Markdown tablo hücresi içindeki dikey çizgi karakterlerini kaçırır."""
    return _clean_table_cell(value).replace("|", "\\|")


def format_table_as_markdown(rows: List[List[str]]) -> str:
    """Tablo satırlarını GFM Markdown tablo biçimine dönüştürür."""
    normalized = _normalize_table_rows(rows)
    if not normalized:
        return ""
    header = normalized[0]
    col_cnt = len(header)
    lines = [
        "| " + " | ".join(_escape_md_cell(c) for c in header) + " |",
        "| " + " | ".join("---" for _ in range(col_cnt)) + " |",
    ]
    for row in normalized[1:]:
        lines.append("| " + " | ".join(_escape_md_cell(c) for c in row) + " |")
    return "\n".join(lines)


def export_table_to_csv(rows: List[List[str]], dest_path: str) -> bool:
    """Tablo satırlarını Excel Türkçe uyumlu UTF-8 BOM (utf-8-sig) CSV dosyası olarak kaydeder."""
    normalized = _normalize_table_rows(rows)
    if not normalized or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    try:
        with open(dest_path, "w", encoding="utf-8-sig", newline="") as fp:
            writer = csv.writer(fp, delimiter=",", quoting=csv.QUOTE_MINIMAL)
            writer.writerows(normalized)
        return True
    except OSError:
        return False


def _same_abs_path(path_a: str, path_b: str) -> bool:
    """İki dosya yolunun aynı fiziksel konumu gösterip göstermediğini kontrol eder."""
    if not path_a or not path_b:
        return False
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))


def split_pdf_pages_to_file(engine, page_indices: List[int], dest_path: str) -> Tuple[bool, int]:
    """Seçili sayfaları orijinal dosyaya dokunmadan yeni bir PDF dosyasına kaydeder."""
    if fitz is None or engine is None or not dest_path:
        return False, 0
    src_path = str(getattr(engine, "file_path", "") or getattr(engine, "_file_path", "") or "")
    if src_path and _same_abs_path(src_path, dest_path):
        return False, 0

    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    with engine._lock:
        src_doc = getattr(engine, "_doc", None)
        if src_doc is None or getattr(engine, "_closed", False):
            return False, 0
        if src_doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return False, 0
        total = int(src_doc.page_count or 0)
        valid_indices = [int(i) for i in (page_indices or []) if 0 <= int(i) < total]
        if not valid_indices:
            return False, 0
        new_doc = fitz.open()
        try:
            for idx in valid_indices:
                new_doc.insert_pdf(src_doc, from_page=idx, to_page=idx)
            new_doc.save(dest_path, garbage=3, deflate=True)
            return True, len(valid_indices)
        except Exception:
            return False, 0
        finally:
            try:
                new_doc.close()
            except Exception:
                pass


def merge_pdf_files(source_paths: List[str], dest_path: str) -> Tuple[bool, int, str]:
    """En az iki PDF dosyasını belirtilen sırada yeni bir PDF dosyasında birleştirir."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    if not dest_path:
        return False, 0, "Hedef dosya yolu belirtilmedi."

    cleaned_sources = [str(p or "").strip() for p in (source_paths or []) if str(p or "").strip()]
    if len(cleaned_sources) < 2:
        return False, 0, "Birleştirme için en az 2 PDF dosyası seçilmelidir."

    for src in cleaned_sources:
        if _same_abs_path(src, dest_path):
            return False, 0, "Hedef dosya kaynak dosyalardan biriyle aynı olamaz."
        if not os.path.isfile(src):
            return False, 0, f"Dosya bulunamadı: {os.path.basename(src)}"

    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    out_doc = fitz.open()
    total_pages = 0
    try:
        for src in cleaned_sources:
            in_doc = None
            try:
                in_doc = fitz.open(src)
                if getattr(in_doc, "needs_pass", False):
                    return False, 0, f"Şifreli PDF doğrudan birleştirilemez: {os.path.basename(src)}"
                out_doc.insert_pdf(in_doc)
                total_pages += int(in_doc.page_count or 0)
            except Exception as exc:
                return False, 0, f"PDF okunamadı ({os.path.basename(src)}): {exc}"
            finally:
                if in_doc is not None:
                    try:
                        in_doc.close()
                    except Exception:
                        pass
        if total_pages <= 0:
            return False, 0, "Birleştirilecek sayfa bulunamadı."
        out_doc.save(dest_path, garbage=3, deflate=True)
        return True, total_pages, ""
    except Exception as exc:
        return False, 0, f"Birleştirilmiş PDF kaydedilemedi: {exc}"
    finally:
        try:
            out_doc.close()
        except Exception:
            pass


def _sanitize_file_stem(name: str) -> str:
    """Dosya adı kökündeki geçersiz Windows karakterlerini alt çizgiyle değiştirir."""
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", str(name or "sayfa")).strip(" ._")
    return stem or "sayfa"


def export_pdf_pages_to_images(
    engine,
    page_indices: List[int],
    dest_dir: str,
    dpi: int = 150,
    fmt: str = "PNG",
    base_name: str = "sayfa",
    rotation_fn: Optional[Callable[[int], int]] = None,
    theme_key: str = "white",
) -> Tuple[int, List[str]]:
    """Seçilen PDF sayfalarını 150/300 DPI PNG veya JPEG dosyaları olarak klasöre kaydeder."""
    if engine is None or not dest_dir or not page_indices:
        return 0, []
    os.makedirs(dest_dir, exist_ok=True)

    norm_fmt = str(fmt or "PNG").strip().upper()
    if norm_fmt == "JPG":
        norm_fmt = "JPEG"
    if norm_fmt not in ("PNG", "JPEG"):
        norm_fmt = "PNG"
    ext = "jpg" if norm_fmt == "JPEG" else "png"

    eff_dpi = max(72.0, min(400.0, float(dpi or 150)))
    zoom_f = eff_dpi / float(DEFAULT_PDF_BASE_DPI)
    safe_stem = _sanitize_file_stem(base_name)

    saved: List[str] = []
    for raw_idx in page_indices:
        idx = int(raw_idx)
        rot = int(rotation_fn(idx)) if callable(rotation_fn) else 0
        img = engine.render_page_image(
            idx,
            zoom=zoom_f,
            rotation=rot,
            theme_key=theme_key,
            use_cache=False,
        )
        out_path = os.path.join(dest_dir, f"{safe_stem}_s{idx + 1:03d}.{ext}")
        if norm_fmt == "JPEG":
            img.convert("RGB").save(out_path, format="JPEG", quality=92)
        else:
            img.save(out_path, format="PNG")
        saved.append(out_path)
    return len(saved), saved


def export_pdf_to_text(engine, dest_path: str, page_indices: Optional[List[int]] = None) -> bool:
    """Seçilen veya tüm PDF sayfalarının düz metnini sayfa başlıklarıyla UTF-8 .txt olarak kaydeder."""
    if engine is None or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    sections: List[str] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return False
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return False
        total = int(doc.page_count or 0)
        targets = list(range(total)) if page_indices is None else [int(i) for i in page_indices if 0 <= int(i) < total]
        for idx in targets:
            page_txt = str(doc.load_page(idx).get_text("text") or "").rstrip()
            sections.append(f"=== Sayfa {idx + 1} ===\n{page_txt}")

    try:
        with open(dest_path, "w", encoding="utf-8") as fp:
            fp.write("\n\n".join(sections) + ("\n" if sections else ""))
        return True
    except OSError:
        return False


def _extract_page_markdown_blocks(page) -> List[str]:
    """Tek bir PDF sayfasının metin bloklarını font boyutuna göre başlık/paragraf Markdown satırlarına çevirir."""
    raw_dict = page.get_text("dict") or {}
    blocks = raw_dict.get("blocks") or []

    parsed_blocks: List[Tuple[str, float, bool]] = []
    body_sizes: List[float] = []

    for blk in blocks:
        if blk.get("type") != 0:
            continue
        lines_txt: List[str] = []
        block_sizes: List[float] = []
        block_bold = True
        has_span = False
        for ln in blk.get("lines") or []:
            spans = ln.get("spans") or []
            row_parts: List[str] = []
            for sp in spans:
                txt = str(sp.get("text") or "")
                if not txt.strip():
                    continue
                has_span = True
                row_parts.append(txt)
                sz = float(sp.get("size") or 0.0)
                if sz > 0:
                    block_sizes.append(sz)
                flags = int(sp.get("flags") or 0)
                if not (flags & 16):
                    block_bold = False
            joined_line = re.sub(r"\s+", " ", "".join(row_parts)).strip()
            if joined_line:
                lines_txt.append(joined_line)
        if not lines_txt or not has_span:
            continue
        full_txt = " ".join(lines_txt).strip()
        avg_sz = sum(block_sizes) / len(block_sizes) if block_sizes else 11.0
        parsed_blocks.append((full_txt, avg_sz, block_bold))
        if len(full_txt) >= 35:
            body_sizes.append(avg_sz)

    if not parsed_blocks:
        return []

    if body_sizes:
        base_size = float(statistics.median(body_sizes))
    else:
        all_sizes = [b[1] for b in parsed_blocks]
        base_size = float(statistics.median(all_sizes)) if all_sizes else 11.0

    md_blocks: List[str] = []
    for txt, sz, is_bold in parsed_blocks:
        is_short = len(txt) <= 120
        if is_short and sz >= base_size * 1.45:
            md_blocks.append(f"### {txt}")
        elif is_short and (sz >= base_size * 1.18 or (is_bold and sz >= base_size * 1.05 and len(txt) <= 80)):
            md_blocks.append(f"#### {txt}")
        else:
            md_blocks.append(txt)
    return md_blocks


def export_pdf_to_markdown(engine, dest_path: str, page_indices: Optional[List[int]] = None) -> bool:
    """Başlık ve paragraf yapısını koruyarak PDF içeriğini UTF-8 .md dosyası olarak kaydeder."""
    if engine is None or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    parts: List[str] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return False
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return False
        meta = doc.metadata or {}
        src_path = str(getattr(engine, "file_path", "") or getattr(engine, "_file_path", "") or "")
        doc_title = str(meta.get("title") or "").strip() or os.path.splitext(os.path.basename(src_path))[0] or "PDF Belgesi"
        parts.append(f"# {doc_title}")

        total = int(doc.page_count or 0)
        targets = list(range(total)) if page_indices is None else [int(i) for i in page_indices if 0 <= int(i) < total]
        for idx in targets:
            page = doc.load_page(idx)
            parts.append(f"## Sayfa {idx + 1}")
            md_blocks = _extract_page_markdown_blocks(page)
            if md_blocks:
                parts.extend(md_blocks)

    try:
        with open(dest_path, "w", encoding="utf-8") as fp:
            fp.write("\n\n".join(parts) + "\n")
        return True
    except OSError:
        return False


# ---------- F5.6: Gerçek KVKK Maskeleme / Anonimleştirme (True Redaction) ----------

_TR_ASCII_LABEL_MAP = str.maketrans({
    "Ç": "C", "ç": "c",
    "Ğ": "G", "ğ": "g",
    "İ": "I", "ı": "i",
    "Ö": "O", "ö": "o",
    "Ş": "S", "ş": "s",
    "Ü": "U", "ü": "u",
})


@dataclass(frozen=True)
class PdfRedactionReport:
    """PDF KVKK tarama veya fiziksel maskeleme (True Redaction) işlem sonucunu taşır."""

    ok: bool
    dest_path: str = ""
    pages_affected: int = 0
    redacted_rect_count: int = 0
    total_replacements: int = 0
    total_unique: int = 0
    counts_by_type: Dict[str, int] = field(default_factory=dict)
    mapping: Dict[str, str] = field(default_factory=dict)
    redacted_text: str = ""
    summary_text: str = ""
    error: str = ""


def _format_pdf_redaction_summary(
    total_replacements: int,
    total_unique: int,
    counts_by_type: Dict[str, int],
) -> str:
    """PDF maskeleme sonucunu UDF ile birebir uyumlu kısa Türkçe özete dönüştürür."""
    if total_replacements <= 0:
        return "Seçilen ölçütlere göre maskelenecek hassas veri bulunamadı."
    parts = [
        f"{title}: {counts_by_type[key]}"
        for key, title in _TYPE_TITLES
        if counts_by_type.get(key, 0) > 0
    ]
    return f"{total_replacements} eşleşme ({total_unique} benzersiz) maskelendi — " + ", ".join(parts)


def _to_ascii_redact_label(label: str) -> str:
    """PDF Base14 Helvetica font uyumu için kutu içi etiketteki Türkçe harfleri ASCII'ye çevirir."""
    return str(label or "").translate(_TR_ASCII_LABEL_MAP)


def _norm_word_token(text: str) -> str:
    """Kelime eşleştirme için noktalama işaretlerini kenardan temizleyip küçültür."""
    return str(text or "").strip(".,;:()[]{}\"'").translate(_TR_ASCII_LABEL_MAP).lower()


def _find_page_match_rects(page, raw_text: str) -> List["fitz.Rect"]:
    """Metnin PDF sayfasındaki tüm dikdörtgen koordinatlarını search_for ve words fallback'i ile bulur."""
    needle = re.sub(r"\s+", " ", str(raw_text or "")).strip()
    if not needle or fitz is None:
        return []

    rects: List["fitz.Rect"] = []
    try:
        hits = page.search_for(needle) or []
        for r in hits:
            rects.append(fitz.Rect(r.x0 - 0.5, r.y0 - 0.5, r.x1 + 0.5, r.y1 + 0.5))
    except Exception:
        rects = []

    if rects:
        return rects

    # Yedek: satır bölünmesi veya boşluk farkında ardışık kelime kutularından birleştir
    target_tokens = [_norm_word_token(t) for t in needle.split() if _norm_word_token(t)]
    if not target_tokens:
        return []
    words = page.get_text("words") or []
    n_tok = len(target_tokens)
    for i in range(0, len(words) - n_tok + 1):
        window = words[i : i + n_tok]
        if all(_norm_word_token(w[4]) == target_tokens[k] for k, w in enumerate(window)):
            x0 = min(float(w[0]) for w in window) - 0.5
            y0 = min(float(w[1]) for w in window) - 0.5
            x1 = max(float(w[2]) for w in window) + 0.5
            y1 = max(float(w[3]) for w in window) + 0.5
            rects.append(fitz.Rect(x0, y0, x1, y1))
    return rects


def _build_redaction_report_from_ctx(
    ctx: _RedactionContext,
    ok: bool,
    dest_path: str = "",
    pages_affected: int = 0,
    redacted_rect_count: int = 0,
    redacted_text: str = "",
    error: str = "",
) -> PdfRedactionReport:
    """Maskeleme bağlamındaki sayaç ve eşleme verilerinden PdfRedactionReport özeti oluşturur."""
    total_unique = len(ctx.mapping)
    counts = dict(ctx.counts_by_type)
    summary = _format_pdf_redaction_summary(ctx.total_replacements, total_unique, counts)
    return PdfRedactionReport(
        ok=ok,
        dest_path=dest_path,
        pages_affected=pages_affected,
        redacted_rect_count=redacted_rect_count,
        total_replacements=ctx.total_replacements,
        total_unique=total_unique,
        counts_by_type=counts,
        mapping=dict(ctx.mapping),
        redacted_text=redacted_text,
        summary_text=summary,
        error=error,
    )


def analyze_pdf_kvkk_matches(engine, options: Optional[RedactionOptions] = None) -> PdfRedactionReport:
    """Açık PDF üzerinde diske yazmadan iki geçişli KVKK hassas veri taraması yapar."""
    if engine is None:
        return PdfRedactionReport(ok=False, error="Açık PDF belgesi bulunamadı.")
    opts = options or RedactionOptions()
    ctx = _RedactionContext(opts)
    page_texts: List[str] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return PdfRedactionReport(ok=False, error="PDF belgesi açık değil.")
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return PdfRedactionReport(ok=False, error="Şifreli PDF belgesi henüz açılmadı.")
        for idx in range(int(doc.page_count or 0)):
            page_texts.append(str(doc.load_page(idx).get_text("text") or "").replace("\xa0", " ").replace("\xad", "-"))

    if opts.mask_person_name:
        for txt in page_texts:
            ctx.prescan_person_names(txt)

    pages_affected = 0
    redacted_parts: List[str] = []
    for idx, txt in enumerate(page_texts):
        before = ctx.total_replacements
        masked = ctx.apply_to_text(txt)
        if ctx.total_replacements > before:
            pages_affected += 1
        redacted_parts.append(f"=== Sayfa {idx + 1} ===\n{masked.rstrip()}")

    return _build_redaction_report_from_ctx(
        ctx,
        ok=True,
        pages_affected=pages_affected,
        redacted_text="\n\n".join(redacted_parts),
    )


def redact_pdf_to_file(
    engine,
    dest_path: str,
    options: Optional[RedactionOptions] = None,
    show_labels: bool = True,
) -> PdfRedactionReport:
    """Hassas verileri PDF içerik akışından fiziksel olarak silip yeni *_maskeli.pdf dosyasına kaydeder."""
    if fitz is None or engine is None:
        return PdfRedactionReport(ok=False, error="PDF motoru kullanılamıyor.")
    if not dest_path:
        return PdfRedactionReport(ok=False, error="Hedef dosya yolu belirtilmedi.")
    src_path = str(getattr(engine, "file_path", "") or getattr(engine, "_file_path", "") or "")
    if src_path and _same_abs_path(src_path, dest_path):
        return PdfRedactionReport(ok=False, error="Hedef dosya açık orijinal PDF ile aynı olamaz.")

    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    opts = options or RedactionOptions()
    ctx = _RedactionContext(opts)
    out_doc = fitz.open()
    try:
        with engine._lock:
            src_doc = getattr(engine, "_doc", None)
            if src_doc is None or getattr(engine, "_closed", False):
                return PdfRedactionReport(ok=False, error="PDF belgesi açık değil.")
            if src_doc.needs_pass and not getattr(engine, "is_authenticated", False):
                return PdfRedactionReport(ok=False, error="Şifreli PDF belgesi henüz açılmadı.")
            out_doc.insert_pdf(src_doc)
            raw_meta = dict(src_doc.metadata or {})

        page_texts = [str(out_doc.load_page(i).get_text("text") or "").replace("\xa0", " ").replace("\xad", "-") for i in range(out_doc.page_count)]
        if opts.mask_person_name:
            for txt in page_texts:
                ctx.prescan_person_names(txt)

        pages_affected = 0
        total_rects = 0
        for idx, txt in enumerate(page_texts):
            spans = ctx.find_spans(txt)
            if not spans:
                continue
            page = out_doc.load_page(idx)
            seen_pairs = set()
            page_annots = 0
            for s, e, label in spans:
                raw_val = txt[s:e]
                norm_key = (re.sub(r"\s+", " ", raw_val).strip(), label)
                if not norm_key[0] or norm_key in seen_pairs:
                    continue
                seen_pairs.add(norm_key)
                box_text = _to_ascii_redact_label(label) if show_labels else ""
                for rect in _find_page_match_rects(page, raw_val):
                    page.add_redact_annot(
                        rect,
                        text=box_text,
                        fill=(0, 0, 0),
                        text_color=(1, 1, 1),
                        fontsize=8,
                    )
                    page_annots += 1
            if page_annots > 0:
                page.apply_redactions()
                pages_affected += 1
                total_rects += page_annots

        clean_meta = {}
        for key in ("title", "author", "subject", "keywords", "creator"):
            val = raw_meta.get(key)
            if val:
                clean_meta[key] = ctx.apply_to_text(str(val))
        if clean_meta:
            out_doc.set_metadata(clean_meta)

        out_doc.save(dest_path, garbage=4, deflate=True)
        return _build_redaction_report_from_ctx(
            ctx,
            ok=True,
            dest_path=dest_path,
            pages_affected=pages_affected,
            redacted_rect_count=total_rects,
        )
    except Exception as exc:
        return PdfRedactionReport(ok=False, error=f"Maskeli PDF kaydedilemedi: {exc}")
    finally:
        try:
            out_doc.close()
        except Exception:
            pass
