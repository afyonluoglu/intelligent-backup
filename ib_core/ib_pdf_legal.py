"""Hukuki ve UDF kaynaklı PDF belgeleri için künye ve sayfa eşlemeli referans analiz adaptörü."""

from bisect import bisect_right
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from ib_core.ib_udf_legal_analyzer import (
    LegalCaseSummary,
    analyze_udf_legal_document,
    format_legal_summary_text,
)


@dataclass(frozen=True)
class PdfLegalReference:
    """PDF içindeki bir hukuki referansı (kanun, tutar, tarih, TCKN/IBAN) sayfa indeksiyle taşır."""

    page_index: int
    category: str
    label: str
    match_text: str


@dataclass(frozen=True)
class PdfLegalAnalysis:
    """PDF belgesinin dava künyesi özetini ve sayfa eşlemeli hukuki referans listesini taşır."""

    summary: LegalCaseSummary
    references: Tuple[PdfLegalReference, ...]
    has_legal_content: bool


def analyze_pdf_legal_document(
    engine,
    file_path: str = "",
    ocr_texts: Optional[Dict[int, str]] = None,
) -> PdfLegalAnalysis:
    """Açık PDF sayfalarını (gerekirse OCR önbelleğiyle) analiz edip hukuki künye ve referansları çıkarır."""
    empty = PdfLegalAnalysis(summary=LegalCaseSummary(), references=(), has_legal_content=False)
    if engine is None:
        return empty

    ocr_map = dict(ocr_texts or {})
    page_texts: List[str] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return empty
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return empty
        total_pages = int(doc.page_count or 0)
        for idx in range(total_pages):
            raw = str(doc.load_page(idx).get_text("text") or "").replace("\xa0", " ").replace("\xad", "-")
            if len(raw.strip()) < 5 and idx in ocr_map:
                raw = str(ocr_map[idx] or "")
            page_texts.append(raw)

    if not page_texts:
        return empty

    page_starts: List[int] = []
    chunks: List[str] = []
    cursor = 0
    for idx, p_txt in enumerate(page_texts):
        if idx > 0:
            chunks.append("\n\n")
            cursor += 2
        page_starts.append(cursor)
        chunks.append(p_txt)
        cursor += len(p_txt)

    full_text = "".join(chunks)
    summary = analyze_udf_legal_document(full_text)

    mapped_refs: List[PdfLegalReference] = []
    for ref in summary.references:
        pos = bisect_right(page_starts, int(ref.start_offset)) - 1
        p_idx = max(0, min(len(page_texts) - 1, pos))
        mapped_refs.append(
            PdfLegalReference(
                page_index=p_idx,
                category=ref.category,
                label=ref.label,
                match_text=ref.match_text,
            )
        )

    has_content = bool(summary.has_header_info() or mapped_refs)
    return PdfLegalAnalysis(
        summary=summary,
        references=tuple(mapped_refs),
        has_legal_content=has_content,
    )


def format_pdf_legal_summary(analysis: Optional[PdfLegalAnalysis], file_path: str = "") -> str:
    """PDF hukuki analiz sonucunu panoya kopyalanabilir düzenli Türkçe künye metnine çevirir."""
    summary = analysis.summary if analysis is not None else None
    return format_legal_summary_text(summary, file_path=file_path)
