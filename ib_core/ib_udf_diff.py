"""UDF (.udf) ↔ UDF (.udf) ve UDF (.udf) ↔ Word (.docx) paragraf/kelime düzeyinde fark (diff) motoru."""

from dataclasses import dataclass, field
import difflib
import os
import re
from typing import List, Optional, Tuple

from ib_core.ib_docx_parser import parse_docx_document
from ib_core.ib_udf_parser import UdfParagraph, UdfTable, parse_udf_document

_TOKEN_RE = re.compile(r"\S+|\s+")


@dataclass
class WordDiffSpan:
    """Satır veya paragraf içindeki tek bir kelime/boşluk fark parçasını temsil eder."""

    tag: str
    text: str


@dataclass
class UdfDiffRow:
    """İki belge arasındaki tek bir hizalanmış paragraf/tablo karşılaştırma satırını tutar."""

    tag: str
    left_no: int = 0
    right_no: int = 0
    left_text: str = ""
    right_text: str = ""
    left_kind: str = "paragraph"
    right_kind: str = "paragraph"
    left_spans: List[WordDiffSpan] = field(default_factory=list)
    right_spans: List[WordDiffSpan] = field(default_factory=list)


@dataclass
class UdfDiffSideInfo:
    """Karşılaştırılan sol veya sağ belgenin biçim, imza ve boyut özet bilgilerini taşır."""

    path: str = ""
    ext: str = ""
    format_label: str = ""
    word_count: int = 0
    paragraph_count: int = 0
    table_count: int = 0
    is_signed: bool = False
    signer_summary: str = ""
    error: str = ""


@dataclass
class UdfDiffReport:
    """Tamamlanmış UDF ↔ UDF veya UDF ↔ DOCX karşılaştırma raporunu ve istatistiklerini tutar."""

    left_info: UdfDiffSideInfo = field(default_factory=UdfDiffSideInfo)
    right_info: UdfDiffSideInfo = field(default_factory=UdfDiffSideInfo)
    rows: List[UdfDiffRow] = field(default_factory=list)
    added_count: int = 0
    deleted_count: int = 0
    modified_count: int = 0
    unchanged_count: int = 0
    similarity_ratio: float = 1.0
    error: str = ""

    @property
    def has_changes(self) -> bool:
        """Belgeler arasında eklenen, silinen veya değişen en az bir blok olup olmadığını döndürür."""
        return (self.added_count + self.deleted_count + self.modified_count) > 0


def _merge_spans(spans: List[WordDiffSpan]) -> List[WordDiffSpan]:
    """Ardışık aynı etiketli kelime fark parçalarını tek bir span içinde birleştirir."""
    merged: List[WordDiffSpan] = []
    for sp in spans:
        if not sp.text:
            continue
        if merged and merged[-1].tag == sp.tag:
            merged[-1].text += sp.text
        else:
            merged.append(WordDiffSpan(tag=sp.tag, text=sp.text))
    return merged


def compute_word_diff_spans(old_text: str, new_text: str) -> Tuple[List[WordDiffSpan], List[WordDiffSpan]]:
    """İki metin arasındaki farkları boşlukları koruyarak sol ve sağ kelime bazlı span listelerine çevirir."""
    if old_text == new_text:
        eq = [WordDiffSpan("equal", old_text)] if old_text else []
        return eq, list(eq)
    old_toks = _TOKEN_RE.findall(old_text or "")
    new_toks = _TOKEN_RE.findall(new_text or "")
    sm = difflib.SequenceMatcher(None, old_toks, new_toks)
    left_spans: List[WordDiffSpan] = []
    right_spans: List[WordDiffSpan] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        l_chunk = "".join(old_toks[i1:i2])
        r_chunk = "".join(new_toks[j1:j2])
        if tag == "equal":
            if l_chunk:
                left_spans.append(WordDiffSpan("equal", l_chunk))
            if r_chunk:
                right_spans.append(WordDiffSpan("equal", r_chunk))
        elif tag == "delete":
            if l_chunk:
                left_spans.append(WordDiffSpan("delete", l_chunk))
        elif tag == "insert":
            if r_chunk:
                right_spans.append(WordDiffSpan("insert", r_chunk))
        elif tag == "replace":
            if l_chunk:
                left_spans.append(WordDiffSpan("delete", l_chunk))
            if r_chunk:
                right_spans.append(WordDiffSpan("insert", r_chunk))
    return _merge_spans(left_spans), _merge_spans(right_spans)


def extract_document_blocks_for_diff(file_path: str) -> Tuple[List[Tuple[str, str]], UdfDiffSideInfo]:
    """UDF (.udf), Word (.docx) veya düz metin dosyasını karşılaştırılabilir (tür, metin) bloklarına ayırır."""
    norm_path = os.path.normpath(str(file_path)) if file_path else ""
    ext = os.path.splitext(norm_path)[1].lower() if norm_path else ""
    if not norm_path:
        return [], UdfDiffSideInfo(path="", ext="", format_label="Yok")
    if not os.path.isfile(norm_path):
        return [], UdfDiffSideInfo(path=norm_path, ext=ext, error="Dosya diskte bulunamadı.")

    if ext == ".udf":
        doc = parse_udf_document(norm_path, include_rich=True)
        if doc.error:
            return [], UdfDiffSideInfo(path=norm_path, ext=ext, format_label="UDF (.udf)", error=doc.error)
        blocks: List[Tuple[str, str]] = []
        if doc.elements:
            for elem in doc.elements:
                if isinstance(elem, UdfParagraph):
                    txt = elem.plain_text.strip()
                    if txt:
                        blocks.append(("paragraph", txt))
                elif isinstance(elem, UdfTable):
                    for row in elem.rows:
                        c_txts = [
                            " ".join(cp.plain_text.strip() for cp in cell if cp.plain_text.strip())
                            for cell in row
                        ]
                        row_line = " | ".join(c for c in c_txts if c)
                        if row_line:
                            blocks.append(("table", row_line))
        else:
            for line in (doc.raw_text or "").splitlines():
                txt = line.strip()
                if txt:
                    blocks.append(("paragraph", txt))

        sig_rep = getattr(doc, "signature_report", None)
        if sig_rep is not None and sig_rep.has_signature:
            first_n = sig_rep.signers[0].signer_name if sig_rep.signers else ""
            sig_sum = f"E-İmzalı ({first_n})" if first_n else "E-İmzalı"
        elif doc.is_signed:
            sig_sum = "E-İmzalı"
        else:
            sig_sum = "İmzasız"

        info = UdfDiffSideInfo(
            path=norm_path,
            ext=ext,
            format_label="UDF (.udf)",
            word_count=doc.word_count,
            paragraph_count=doc.paragraph_count,
            table_count=doc.table_count,
            is_signed=bool(doc.is_signed),
            signer_summary=sig_sum,
        )
        return blocks, info

    if ext == ".docx":
        doc = parse_docx_document(norm_path, include_media=False)
        if doc.error:
            return [], UdfDiffSideInfo(path=norm_path, ext=ext, format_label="Word (.docx)", error=doc.error)
        blocks = []
        for blk in doc.blocks:
            txt = str(blk.text or "").strip()
            if txt:
                blocks.append((blk.kind or "paragraph", txt))
        meta = doc.metadata
        info = UdfDiffSideInfo(
            path=norm_path,
            ext=ext,
            format_label="Word (.docx)",
            word_count=int(getattr(meta, "words", 0) or 0),
            paragraph_count=int(getattr(meta, "paragraph_count", 0) or len(blocks)),
            table_count=int(getattr(meta, "table_count", 0) or 0),
            is_signed=False,
            signer_summary="Word Belgesi",
        )
        return blocks, info

    if ext in (".txt", ".md"):
        try:
            with open(norm_path, "r", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError as exc:
            return [], UdfDiffSideInfo(path=norm_path, ext=ext, format_label=ext.upper(), error=str(exc))
        blocks = [("paragraph", ln.strip()) for ln in raw.splitlines() if ln.strip()]
        info = UdfDiffSideInfo(
            path=norm_path,
            ext=ext,
            format_label=f"Metin ({ext})",
            word_count=len(raw.split()),
            paragraph_count=len(blocks),
        )
        return blocks, info

    return [], UdfDiffSideInfo(
        path=norm_path,
        ext=ext,
        format_label=ext.upper() or "Bilinmeyen",
        error=f"Desteklenmeyen karşılaştırma dosya türü: {ext or 'uzantısız'}",
    )


def compute_udf_diff(old_path: str, new_path: str) -> UdfDiffReport:
    """İki belgeyi (UDF ↔ UDF veya UDF ↔ DOCX) paragraf ve kelime düzeyinde karşılaştırır."""
    left_blocks, left_info = extract_document_blocks_for_diff(old_path)
    right_blocks, right_info = extract_document_blocks_for_diff(new_path)

    if left_info.error and right_info.error:
        return UdfDiffReport(
            left_info=left_info,
            right_info=right_info,
            similarity_ratio=0.0,
            error=f"Her iki belge de okunamadı: {left_info.error} | {right_info.error}",
        )
    if (left_info.path and left_info.error) and not right_blocks:
        return UdfDiffReport(left_info=left_info, right_info=right_info, similarity_ratio=0.0, error=left_info.error)
    if (right_info.path and right_info.error) and not left_blocks:
        return UdfDiffReport(left_info=left_info, right_info=right_info, similarity_ratio=0.0, error=right_info.error)

    left_texts = [t for _k, t in left_blocks]
    right_texts = [t for _k, t in right_blocks]

    sm = difflib.SequenceMatcher(None, left_texts, right_texts)
    rows: List[UdfDiffRow] = []
    added = deleted = modified = unchanged = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                lk, lt = left_blocks[i1 + offset]
                rk, rt = right_blocks[j1 + offset]
                rows.append(
                    UdfDiffRow(
                        tag="equal",
                        left_no=i1 + offset + 1,
                        right_no=j1 + offset + 1,
                        left_text=lt,
                        right_text=rt,
                        left_kind=lk,
                        right_kind=rk,
                        left_spans=[WordDiffSpan("equal", lt)],
                        right_spans=[WordDiffSpan("equal", rt)],
                    )
                )
                unchanged += 1
        elif tag == "delete":
            for i in range(i1, i2):
                lk, lt = left_blocks[i]
                rows.append(
                    UdfDiffRow(
                        tag="delete",
                        left_no=i + 1,
                        left_text=lt,
                        left_kind=lk,
                        left_spans=[WordDiffSpan("delete", lt)],
                    )
                )
                deleted += 1
        elif tag == "insert":
            for j in range(j1, j2):
                rk, rt = right_blocks[j]
                rows.append(
                    UdfDiffRow(
                        tag="insert",
                        right_no=j + 1,
                        right_text=rt,
                        right_kind=rk,
                        right_spans=[WordDiffSpan("insert", rt)],
                    )
                )
                added += 1
        elif tag == "replace":
            l_cnt = i2 - i1
            r_cnt = j2 - j1
            pair_cnt = min(l_cnt, r_cnt)
            for k in range(pair_cnt):
                lk, lt = left_blocks[i1 + k]
                rk, rt = right_blocks[j1 + k]
                l_sp, r_sp = compute_word_diff_spans(lt, rt)
                rows.append(
                    UdfDiffRow(
                        tag="replace",
                        left_no=i1 + k + 1,
                        right_no=j1 + k + 1,
                        left_text=lt,
                        right_text=rt,
                        left_kind=lk,
                        right_kind=rk,
                        left_spans=l_sp,
                        right_spans=r_sp,
                    )
                )
                modified += 1
            for i in range(i1 + pair_cnt, i2):
                lk, lt = left_blocks[i]
                rows.append(
                    UdfDiffRow(
                        tag="delete",
                        left_no=i + 1,
                        left_text=lt,
                        left_kind=lk,
                        left_spans=[WordDiffSpan("delete", lt)],
                    )
                )
                deleted += 1
            for j in range(j1 + pair_cnt, j2):
                rk, rt = right_blocks[j]
                rows.append(
                    UdfDiffRow(
                        tag="insert",
                        right_no=j + 1,
                        right_text=rt,
                        right_kind=rk,
                        right_spans=[WordDiffSpan("insert", rt)],
                    )
                )
                added += 1

    # Kelime/karakter bazlı daha anlamlı bir benzerlik yüzdesi hesapla
    full_l = "\n".join(left_texts)
    full_r = "\n".join(right_texts)
    if full_l == full_r:
        ratio = 1.0
    elif not full_l or not full_r:
        ratio = 0.0
    else:
        ratio = difflib.SequenceMatcher(None, full_l, full_r).ratio()

    return UdfDiffReport(
        left_info=left_info,
        right_info=right_info,
        rows=rows,
        added_count=added,
        deleted_count=deleted,
        modified_count=modified,
        unchanged_count=unchanged,
        similarity_ratio=ratio,
    )


def format_udf_diff_summary(report: Optional[UdfDiffReport]) -> str:
    """Fark raporunu üst çubukta gösterilecek kısa Türkçe özete dönüştürür."""
    if report is None:
        return "Karşılaştırma raporu yok."
    if report.error:
        return f"⚠️ Hata: {report.error}"
    if not report.has_changes:
        return "✅ İki belge metin bazında birebir aynı (%100)"
    pct = int(round(report.similarity_ratio * 100))
    return (
        f"⚖️ Benzerlik %{pct}  •  "
        f"+{report.added_count} eklenen  •  "
        f"-{report.deleted_count} silinen  •  "
        f"~{report.modified_count} değişen"
    )
