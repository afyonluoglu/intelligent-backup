"""İki Word (.docx) sürümü için yapısal blok, kelime içi ve medya tabanlı fark motoru."""

from dataclasses import dataclass, field
import difflib
import os
import re
from typing import List, Optional, Tuple

from ib_core.ib_docx_parser import (
    DocxBlock,
    DocxDocument,
    DocxMediaItem,
    parse_docx_document,
)

MAX_DOCX_DIFF_SUMMARY_BYTES = 25 * 1024 * 1024


@dataclass
class DocxDiffRow:
    """Karşılaştırma sonucunda tek bir eşleşmiş, eklenmiş, silinmiş veya değişmiş blok satırını temsil eder."""

    op: str
    old_index: Optional[int]
    new_index: Optional[int]
    old_block: Optional[DocxBlock]
    new_block: Optional[DocxBlock]
    old_word_spans: List[Tuple[int, int]] = field(default_factory=list)
    new_word_spans: List[Tuple[int, int]] = field(default_factory=list)


@dataclass
class DocxMediaDiffItem:
    """İki Word belgesi arasındaki tek bir gömülü görsel/medya fark kaydını taşır."""

    status: str
    old_item: Optional[DocxMediaItem]
    new_item: Optional[DocxMediaItem]
    label: str


@dataclass
class DocxDiffResult:
    """İki Word (.docx) sürümü arasındaki tüm yapısal, kelime ve medya fark özetini taşır."""

    old_doc: Optional[DocxDocument] = None
    new_doc: Optional[DocxDocument] = None
    rows: List[DocxDiffRow] = field(default_factory=list)
    media_diffs: List[DocxMediaDiffItem] = field(default_factory=list)
    added_blocks: int = 0
    deleted_blocks: int = 0
    changed_blocks: int = 0
    changed_tables: int = 0
    added_media: int = 0
    deleted_media: int = 0
    changed_media: int = 0
    word_delta: int = 0
    is_identical_content: bool = False
    error: str = ""


def _merge_spans(spans: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Bitişik veya çakışan karakter aralıklarını tek bir temiz aralık listesinde birleştirir."""
    if not spans:
        return []
    ordered = sorted((s, e) for s, e in spans if e > s)
    if not ordered:
        return []
    merged = [ordered[0]]
    for s, e in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if s <= prev_e:
            merged[-1] = (prev_s, max(prev_e, e))
        else:
            merged.append((s, e))
    return merged


def compute_word_level_spans(old_text: str, new_text: str) -> Tuple[List[Tuple[int, int]], List[Tuple[int, int]]]:
    """İki metin arasında yalnızca değişen/eklenen/silinen kelimelerin karakter aralıklarını döndürür."""
    if not old_text and not new_text:
        return [], []
    old_tokens = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\w+|[^\w\s]+|\s+", old_text or "")]
    new_tokens = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\w+|[^\w\s]+|\s+", new_text or "")]

    old_words = [t[0] for t in old_tokens]
    new_words = [t[0] for t in new_tokens]

    old_spans: List[Tuple[int, int]] = []
    new_spans: List[Tuple[int, int]] = []
    matcher = difflib.SequenceMatcher(None, old_words, new_words, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("delete", "replace") and i2 > i1:
            old_spans.append((old_tokens[i1][1], old_tokens[i2 - 1][2]))
        if tag in ("insert", "replace") and j2 > j1:
            new_spans.append((new_tokens[j1][1], new_tokens[j2 - 1][2]))
    return _merge_spans(old_spans), _merge_spans(new_spans)


def compute_media_diff(old_media: List[DocxMediaItem], new_media: List[DocxMediaItem]) -> List[DocxMediaDiffItem]:
    """İki Word belgesindeki gömülü görselleri önce SHA-256 içerik özetiyle, kalanları dosya adıyla eşleştirir."""
    old_list = list(old_media or [])
    new_list = list(new_media or [])
    matched_old = set()
    matched_new = set()
    results: List[DocxMediaDiffItem] = []

    # 1) İçeriği (SHA-256) birebir aynı olanları eşleştir (image1 -> image2 kaymalarını yanlış alarm saymaz)
    new_by_hash = {}
    for j, n_it in enumerate(new_list):
        if n_it.sha256:
            new_by_hash.setdefault(n_it.sha256, []).append(j)

    for i, o_it in enumerate(old_list):
        if not o_it.sha256:
            continue
        candidates = new_by_hash.get(o_it.sha256) or []
        while candidates and candidates[0] in matched_new:
            candidates.pop(0)
        if candidates:
            j = candidates.pop(0)
            n_it = new_list[j]
            matched_old.add(i)
            matched_new.add(j)
            lbl = o_it.filename if o_it.filename == n_it.filename else f"{o_it.filename} → {n_it.filename}"
            results.append(DocxMediaDiffItem(status="unchanged", old_item=o_it, new_item=n_it, label=lbl))

    # 2) Kalanlardan aynı dosya adına sahip olanları "changed" say
    new_by_name = {
        n_it.filename.lower(): j
        for j, n_it in enumerate(new_list)
        if j not in matched_new
    }
    for i, o_it in enumerate(old_list):
        if i in matched_old:
            continue
        j = new_by_name.get(o_it.filename.lower())
        if j is not None and j not in matched_new:
            n_it = new_list[j]
            matched_old.add(i)
            matched_new.add(j)
            results.append(DocxMediaDiffItem(status="changed", old_item=o_it, new_item=n_it, label=o_it.filename))

    # 3) Kalan silinen ve eklenen medyalar
    for i, o_it in enumerate(old_list):
        if i not in matched_old:
            results.append(DocxMediaDiffItem(status="deleted", old_item=o_it, new_item=None, label=o_it.filename))
    for j, n_it in enumerate(new_list):
        if j not in matched_new:
            results.append(DocxMediaDiffItem(status="added", old_item=None, new_item=n_it, label=n_it.filename))

    order_rank = {"changed": 0, "added": 1, "deleted": 2, "unchanged": 3}
    results.sort(key=lambda item: (order_rank.get(item.status, 9), item.label.lower()))
    return results


def _single_side_docx_diff(doc: DocxDocument, is_old: bool) -> DocxDiffResult:
    """Yalnızca tek taraflı (yeni eklenmiş veya eski sürümü kayıp) Word belgesi için diff sonucu üretir."""
    if doc.error:
        return DocxDiffResult(
            old_doc=doc if is_old else None,
            new_doc=None if is_old else doc,
            error=doc.error,
        )
    rows: List[DocxDiffRow] = []
    for idx, blk in enumerate(doc.blocks, start=1):
        if is_old:
            rows.append(DocxDiffRow("delete", idx, None, blk, None))
        else:
            rows.append(DocxDiffRow("insert", None, idx, None, blk))
    media_diffs = compute_media_diff(doc.media if is_old else [], [] if is_old else doc.media)
    return DocxDiffResult(
        old_doc=doc if is_old else None,
        new_doc=None if is_old else doc,
        rows=rows,
        media_diffs=media_diffs,
        added_blocks=0 if is_old else len(doc.blocks),
        deleted_blocks=len(doc.blocks) if is_old else 0,
        added_media=0 if is_old else len(doc.media),
        deleted_media=len(doc.media) if is_old else 0,
        word_delta=(-doc.metadata.words) if is_old else doc.metadata.words,
        is_identical_content=False,
    )


def compute_docx_diff(old_path: str, new_path: str, include_media: bool = True) -> DocxDiffResult:
    """İki Word (.docx) dosyasını yapısal blok, kelime içi değişim ve gömülü medya bazında karşılaştırır."""
    has_old = bool(old_path and os.path.isfile(old_path))
    has_new = bool(new_path and os.path.isfile(new_path))

    if not has_old and not has_new:
        return DocxDiffResult(error="Karşılaştırılacak Word dosyaları diskte bulunamadı.")
    if not has_old:
        return _single_side_docx_diff(parse_docx_document(new_path, include_media=include_media), is_old=False)
    if not has_new:
        return _single_side_docx_diff(parse_docx_document(old_path, include_media=include_media), is_old=True)

    old_doc = parse_docx_document(old_path, include_media=include_media)
    if old_doc.error:
        return DocxDiffResult(old_doc=old_doc, error=f"Eski sürüm okunamadı: {old_doc.error}")
    new_doc = parse_docx_document(new_path, include_media=include_media)
    if new_doc.error:
        return DocxDiffResult(old_doc=old_doc, new_doc=new_doc, error=f"Güncel sürüm okunamadı: {new_doc.error}")

    old_keys = [(b.kind, b.text) for b in old_doc.blocks]
    new_keys = [(b.kind, b.text) for b in new_doc.blocks]

    rows: List[DocxDiffRow] = []
    added_blocks = 0
    deleted_blocks = 0
    changed_blocks = 0
    changed_table_keys = set()

    sm = difflib.SequenceMatcher(None, old_keys, new_keys, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for off in range(i2 - i1):
                ob = old_doc.blocks[i1 + off]
                nb = new_doc.blocks[j1 + off]
                rows.append(DocxDiffRow("equal", i1 + off + 1, j1 + off + 1, ob, nb))
        elif tag == "delete":
            for i in range(i1, i2):
                ob = old_doc.blocks[i]
                deleted_blocks += 1
                if ob.kind == "table_row" and ob.table_index > 0:
                    changed_table_keys.add(("old", ob.table_index))
                rows.append(DocxDiffRow("delete", i + 1, None, ob, None))
        elif tag == "insert":
            for j in range(j1, j2):
                nb = new_doc.blocks[j]
                added_blocks += 1
                if nb.kind == "table_row" and nb.table_index > 0:
                    changed_table_keys.add(("new", nb.table_index))
                rows.append(DocxDiffRow("insert", None, j + 1, None, nb))
        elif tag == "replace":
            span = max(i2 - i1, j2 - j1)
            for off in range(span):
                has_o = (i1 + off) < i2
                has_n = (j1 + off) < j2
                ob = old_doc.blocks[i1 + off] if has_o else None
                nb = new_doc.blocks[j1 + off] if has_n else None
                if ob is not None and nb is not None:
                    changed_blocks += 1
                    o_sp, n_sp = compute_word_level_spans(ob.text, nb.text)
                    if ob.kind == "table_row" and ob.table_index > 0:
                        changed_table_keys.add(("old", ob.table_index))
                    if nb.kind == "table_row" and nb.table_index > 0:
                        changed_table_keys.add(("new", nb.table_index))
                    rows.append(DocxDiffRow("replace", i1 + off + 1, j1 + off + 1, ob, nb, o_sp, n_sp))
                elif ob is not None:
                    deleted_blocks += 1
                    if ob.kind == "table_row" and ob.table_index > 0:
                        changed_table_keys.add(("old", ob.table_index))
                    rows.append(DocxDiffRow("delete", i1 + off + 1, None, ob, None))
                elif nb is not None:
                    added_blocks += 1
                    if nb.kind == "table_row" and nb.table_index > 0:
                        changed_table_keys.add(("new", nb.table_index))
                    rows.append(DocxDiffRow("insert", None, j1 + off + 1, None, nb))

    media_diffs = compute_media_diff(old_doc.media, new_doc.media) if include_media else []
    added_media = sum(1 for m in media_diffs if m.status == "added")
    deleted_media = sum(1 for m in media_diffs if m.status == "deleted")
    changed_media = sum(1 for m in media_diffs if m.status == "changed")

    # Eşleşen eski ve yeni tablolardan aynı tablo numarasını tek tablo değişimi say
    distinct_tables = len({t_idx for _, t_idx in changed_table_keys})
    has_any_diff = any((added_blocks, deleted_blocks, changed_blocks, added_media, deleted_media, changed_media))

    return DocxDiffResult(
        old_doc=old_doc,
        new_doc=new_doc,
        rows=rows,
        media_diffs=media_diffs,
        added_blocks=added_blocks,
        deleted_blocks=deleted_blocks,
        changed_blocks=changed_blocks,
        changed_tables=distinct_tables,
        added_media=added_media,
        deleted_media=deleted_media,
        changed_media=changed_media,
        word_delta=new_doc.metadata.words - old_doc.metadata.words,
        is_identical_content=(not has_any_diff),
        error="",
    )


def format_docx_diff_summary_text(diff_res: DocxDiffResult) -> str:
    """Analiz ve Geri Dön tablolarında gösterilecek kısa Türkçe Word fark özetini biçimlendirir."""
    if diff_res is None:
        return ""
    if diff_res.error:
        if "şifreli" in diff_res.error.lower() or "parolalı" in diff_res.error.lower():
            return "Şifreli Word belgesi"
        return "Word içeriği okunamadı"
    if diff_res.is_identical_content:
        return "İçerik aynı (tarih/meta farklı)"

    text_parts = []
    if diff_res.added_blocks:
        text_parts.append(f"+{diff_res.added_blocks} eklendi")
    if diff_res.deleted_blocks:
        text_parts.append(f"-{diff_res.deleted_blocks} silindi")
    if diff_res.changed_blocks:
        text_parts.append(f"~{diff_res.changed_blocks} değişti")

    extra_parts = []
    if diff_res.changed_tables:
        extra_parts.append(f"{diff_res.changed_tables} tablo")
    media_total = diff_res.added_media + diff_res.deleted_media + diff_res.changed_media
    if media_total:
        m_bits = []
        if diff_res.added_media:
            m_bits.append(f"+{diff_res.added_media}")
        if diff_res.deleted_media:
            m_bits.append(f"-{diff_res.deleted_media}")
        if diff_res.changed_media:
            m_bits.append(f"~{diff_res.changed_media}")
        extra_parts.append(f"{'/'.join(m_bits)} görsel")

    base = ", ".join(text_parts)
    if extra_parts:
        return f"{base} • {' • '.join(extra_parts)}" if base else " • ".join(extra_parts)
    return base or "Değişiklik algılandı"


def compute_docx_diff_summary(source_path: str, backup_path: str, max_bytes: int = MAX_DOCX_DIFF_SUMMARY_BYTES) -> Optional[str]:
    """İki Word (.docx) dosyası arasındaki özet fark metnini tablolarda gösterilmek üzere hesaplar."""
    if not source_path or not backup_path:
        return None
    if not (os.path.isfile(source_path) and os.path.isfile(backup_path)):
        return None
    try:
        if os.path.getsize(source_path) > max_bytes or os.path.getsize(backup_path) > max_bytes:
            return "Büyük Word belgesi (sağ tık: Değişenler)"
    except OSError:
        return None
    diff_res = compute_docx_diff(backup_path, source_path, include_media=True)
    return format_docx_diff_summary_text(diff_res)
