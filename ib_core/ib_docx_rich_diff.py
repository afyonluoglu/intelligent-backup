"""Zengin Word (.docx) karşılaştırma penceresi için yapısal blok, tablo içi paragraf ve kelime fark motoru."""

from dataclasses import dataclass, field
import difflib
import os
from typing import Dict, List, Optional, Tuple

from ib_core.ib_docx_diff import (
    DocxMediaDiffItem,
    compute_media_diff,
    compute_word_level_spans,
)
from ib_core.ib_docx_rich_parser import (
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichTable,
    parse_docx_rich_document,
)


@dataclass
class RichDiffItem:
    """Düzleştirilmiş zengin Word paragrafını tablo, kutu ve bölüm bağlamıyla birlikte taşır."""

    paragraph: DocxRichParagraph
    kind: str = "paragraph"
    in_table: bool = False
    table_index: int = 0
    row_index: int = 0
    col_index: int = 0
    col_count: int = 0
    is_single_col_box: bool = False
    box_bg: str = ""
    box_border: str = ""
    box_border_top: str = ""
    box_border_bottom: str = ""
    box_border_left: str = ""
    box_border_right: str = ""
    box_border_top_px: int = 0
    box_border_bottom_px: int = 0
    box_border_left_px: int = 0
    box_border_right_px: int = 0
    box_has_explicit_borders: bool = False
    blank_lines_before: int = 0
    is_box_start: bool = False
    is_box_end: bool = False
    is_row_start: bool = False
    is_row_end: bool = False
    section_label: str = ""
    aux_kind: str = ""
    display_text: str = ""


@dataclass
class DocxRichDiffRow:
    """İki zengin Word belgesi arasında eşleşmiş, eklenmiş, silinmiş veya değişmiş tek paragraf satırını tutar."""

    op: str
    old_index: Optional[int]
    new_index: Optional[int]
    old_item: Optional[RichDiffItem]
    new_item: Optional[RichDiffItem]
    old_word_spans: List[Tuple[int, int]] = field(default_factory=list)
    new_word_spans: List[Tuple[int, int]] = field(default_factory=list)


@dataclass
class DocxRichDiffResult:
    """Zengin Word karşılaştırmasının tüm satırlarını, medya farklarını ve özet istatistiklerini taşır."""

    old_doc: Optional[DocxRichDocument] = None
    new_doc: Optional[DocxRichDocument] = None
    rows: List[DocxRichDiffRow] = field(default_factory=list)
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


def _paragraph_has_content(para: DocxRichParagraph) -> bool:
    """Paragrafın görüntülenebilir metin veya satır içi görsel içerip içermediğini kontrol eder."""
    return bool(para.plain_text or any(r.image_media_path for r in para.runs))


def _paragraph_display_text(para: DocxRichParagraph) -> str:
    """Paragraf run metinlerini karakter ofsetlerini koruyacak biçimde birebir birleştirir."""
    return "".join(r.text for r in para.runs)


def flatten_rich_document(doc: Optional[DocxRichDocument]) -> List[RichDiffItem]:
    """Zengin belge öğelerini tablo hücrelerini birleştirmeden paragraf ve madde bazlı düz listeye çevirir."""
    if doc is None:
        return []

    items: List[RichDiffItem] = []
    pending_body_blanks = 0
    for el in doc.elements:
        if isinstance(el, DocxRichParagraph):
            if not _paragraph_has_content(el):
                pending_body_blanks += 1
                continue
            kind = "heading" if (el.heading_level > 0 or el.is_visual_heading) else "paragraph"
            items.append(
                RichDiffItem(
                    paragraph=el,
                    kind=kind,
                    blank_lines_before=pending_body_blanks,
                    display_text=_paragraph_display_text(el),
                )
            )
            pending_body_blanks = 0
        elif isinstance(el, DocxRichTable):
            is_single_col = bool(el.rows) and all(len(row_cells) == 1 for row_cells in el.rows)
            tbl_items: List[RichDiffItem] = []
            for row_idx, row_cells in enumerate(el.rows, start=1):
                col_count = len(row_cells)
                row_items: List[RichDiffItem] = []
                for col_idx, cell in enumerate(row_cells, start=1):
                    box_bg = cell.bg_hex or el.bg_hex
                    box_border = cell.border_hex or el.border_hex
                    b_top = cell.border_top_hex or ("" if cell.has_explicit_borders else el.border_top_hex)
                    b_bot = cell.border_bottom_hex or ("" if cell.has_explicit_borders else el.border_bottom_hex)
                    b_left = cell.border_left_hex or ("" if cell.has_explicit_borders else el.border_left_hex)
                    b_right = cell.border_right_hex or ("" if cell.has_explicit_borders else el.border_right_hex)
                    b_top_px = cell.border_top_px or (0 if cell.has_explicit_borders else el.border_top_px)
                    b_bot_px = cell.border_bottom_px or (0 if cell.has_explicit_borders else el.border_bottom_px)
                    b_left_px = cell.border_left_px or (0 if cell.has_explicit_borders else el.border_left_px)
                    b_right_px = cell.border_right_px or (0 if cell.has_explicit_borders else el.border_right_px)
                    has_exp = bool(cell.has_explicit_borders or el.has_explicit_borders)
                    cell_blanks = 0
                    for cp in cell.paragraphs:
                        if not _paragraph_has_content(cp):
                            cell_blanks += 1
                            continue
                        row_items.append(
                            RichDiffItem(
                                paragraph=cp,
                                kind="table_box_para" if is_single_col else "table_cell_para",
                                in_table=True,
                                table_index=el.table_index,
                                row_index=row_idx,
                                col_index=col_idx,
                                col_count=col_count,
                                is_single_col_box=is_single_col,
                                box_bg=box_bg,
                                box_border=box_border,
                                box_border_top=b_top,
                                box_border_bottom=b_bot,
                                box_border_left=b_left,
                                box_border_right=b_right,
                                box_border_top_px=b_top_px,
                                box_border_bottom_px=b_bot_px,
                                box_border_left_px=b_left_px,
                                box_border_right_px=b_right_px,
                                box_has_explicit_borders=has_exp,
                                blank_lines_before=cell_blanks,
                                section_label=f"Tablo {el.table_index}",
                                display_text=_paragraph_display_text(cp),
                            )
                        )
                        cell_blanks = 0
                if row_items:
                    row_items[0].is_row_start = True
                    row_items[-1].is_row_end = True
                    tbl_items.extend(row_items)
            if tbl_items:
                tbl_items[0].is_box_start = True
                tbl_items[0].blank_lines_before += pending_body_blanks
                pending_body_blanks = 0
                tbl_items[-1].is_box_end = True
                items.extend(tbl_items)

    for aux in doc.aux_items:
        for ap in aux.paragraphs:
            if not _paragraph_has_content(ap):
                continue
            items.append(
                RichDiffItem(
                    paragraph=ap,
                    kind="aux_para",
                    in_table=False,
                    section_label=aux.section_label,
                    aux_kind=aux.kind,
                    display_text=_paragraph_display_text(ap),
                )
            )
    return items


def _build_media_hash_map(doc: Optional[DocxRichDocument]) -> Dict[str, str]:
    """Belge içi arşiv görsel yollarını SHA-256 içerik özetleriyle eşler."""
    if doc is None:
        return {}
    mapping: Dict[str, str] = {}
    for media_item in doc.media:
        if media_item.media_path and media_item.sha256:
            mapping[media_item.media_path] = media_item.sha256
    return mapping


def _build_item_match_key(item: RichDiffItem, media_hash_map: Dict[str, str]) -> Tuple:
    """Düzleştirilmiş öğe için kaymalara dayanıklı yapısal + içerik eşleştirme anahtarı üretir."""
    norm_text = " ".join((item.display_text or "").split())
    norm_prefix = " ".join((item.paragraph.list_prefix or "").split())
    img_sigs = tuple(
        media_hash_map.get(r.image_media_path, r.image_media_path)
        for r in item.paragraph.runs
        if r.image_media_path
    )
    if item.in_table:
        struct_ctx: Tuple = ("box", 1) if item.is_single_col_box else ("cell", item.col_index, item.col_count)
    elif item.aux_kind:
        struct_ctx = ("aux", item.aux_kind)
    else:
        struct_ctx = ("body", item.kind)
    return (struct_ctx, norm_prefix, norm_text, img_sigs)


def _pair_similarity(old_item: RichDiffItem, new_item: RichDiffItem) -> float:
    """İki düzleştirilmiş paragraf arasındaki metin ve yapısal bağlam benzerliğini [0, 1] aralığında ölçer."""
    old_norm = " ".join((old_item.display_text or "").split())
    new_norm = " ".join((new_item.display_text or "").split())
    if not old_norm and not new_norm:
        return 1.0 if old_item.in_table == new_item.in_table else 0.0
    ratio = difflib.SequenceMatcher(None, old_norm, new_norm, autojunk=False).ratio()
    if old_item.in_table != new_item.in_table and ratio < 0.5:
        return 0.0
    bonus = 0.05 if (old_item.kind == new_item.kind and old_item.col_index == new_item.col_index) else 0.0
    return min(1.0, ratio + bonus)


def _emit_gap_pairs(
    old_items: List[RichDiffItem],
    new_items: List[RichDiffItem],
    o_start: int,
    o_end: int,
    n_start: int,
    n_end: int,
    out: List[Tuple[str, Optional[int], Optional[int]]],
) -> None:
    """Eşleştirilmiş dayanak noktaları arasındaki küçük boşlukları sırayla replace/delete/insert olarak doldurur."""
    o_len = o_end - o_start
    n_len = n_end - n_start
    span = max(o_len, n_len)
    for off in range(span):
        has_o = off < o_len
        has_n = off < n_len
        if has_o and has_n:
            oi = o_start + off
            nj = n_start + off
            if old_items[oi].in_table == new_items[nj].in_table or _pair_similarity(old_items[oi], new_items[nj]) >= 0.25:
                out.append(("replace", oi, nj))
            else:
                out.append(("delete", oi, None))
                out.append(("insert", None, nj))
        elif has_o:
            out.append(("delete", o_start + off, None))
        elif has_n:
            out.append(("insert", None, n_start + off))


def _align_replace_hunk(
    old_items: List[RichDiffItem],
    new_items: List[RichDiffItem],
    i1: int,
    i2: int,
    j1: int,
    j2: int,
) -> List[Tuple[str, Optional[int], Optional[int]]]:
    """SequenceMatcher replace bloğundaki paragrafları benzerlik odaklı olarak hizalar."""
    m = i2 - i1
    n = j2 - j1
    out: List[Tuple[str, Optional[int], Optional[int]]] = []
    if m == 0 and n == 0:
        return out
    if m == 1 and n == 1:
        _emit_gap_pairs(old_items, new_items, i1, i2, j1, j2, out)
        return out
    if m * n > 400:
        _emit_gap_pairs(old_items, new_items, i1, i2, j1, j2, out)
        return out

    # Küçük ve orta bloklarda araya eklenen/silinen madde yüzünden kaymayı önleyen monoton DP eşleşmesi
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    choice = [[0] * (n + 1) for _ in range(m + 1)]
    for r in range(m - 1, -1, -1):
        oi = i1 + r
        for c in range(n - 1, -1, -1):
            nj = j1 + c
            best = dp[r + 1][c]
            act = 1  # old atla
            if dp[r][c + 1] > best:
                best = dp[r][c + 1]
                act = 2  # new atla
            sim = _pair_similarity(old_items[oi], new_items[nj])
            valid = sim >= 0.35 and (old_items[oi].in_table == new_items[nj].in_table or sim >= 0.55)
            if valid:
                cand = dp[r + 1][c + 1] + sim
                if cand >= best:
                    best = cand
                    act = 3  # eşle
            dp[r][c] = best
            choice[r][c] = act

    anchors: List[Tuple[int, int]] = []
    r, c = 0, 0
    while r < m and c < n:
        act = choice[r][c]
        if act == 3:
            anchors.append((i1 + r, j1 + c))
            r += 1
            c += 1
        elif act == 1:
            r += 1
        elif act == 2:
            c += 1
        else:
            break

    if not anchors:
        _emit_gap_pairs(old_items, new_items, i1, i2, j1, j2, out)
        return out

    cur_i, cur_j = i1, j1
    for anc_i, anc_j in anchors:
        _emit_gap_pairs(old_items, new_items, cur_i, anc_i, cur_j, anc_j, out)
        out.append(("replace", anc_i, anc_j))
        cur_i = anc_i + 1
        cur_j = anc_j + 1
    _emit_gap_pairs(old_items, new_items, cur_i, i2, cur_j, j2, out)
    return out


def _single_side_rich_diff(
    doc: DocxRichDocument,
    is_old: bool,
    include_media: bool = True,
) -> DocxRichDiffResult:
    """Yalnızca tek sürümü bulunan zengin Word belgesi için tümü silindi/eklendi fark sonucu üretir."""
    if doc.error:
        return DocxRichDiffResult(
            old_doc=doc if is_old else None,
            new_doc=None if is_old else doc,
            error=doc.error,
        )

    items = flatten_rich_document(doc)
    rows: List[DocxRichDiffRow] = []
    for idx, item in enumerate(items, start=1):
        if is_old:
            rows.append(DocxRichDiffRow("delete", idx, None, item, None))
        else:
            rows.append(DocxRichDiffRow("insert", None, idx, None, item))

    media_diffs = compute_media_diff(doc.media if is_old else [], [] if is_old else doc.media) if include_media else []
    distinct_tables = len({it.table_index for it in items if it.in_table and it.table_index > 0})
    return DocxRichDiffResult(
        old_doc=doc if is_old else None,
        new_doc=None if is_old else doc,
        rows=rows,
        media_diffs=media_diffs,
        added_blocks=0 if is_old else len(items),
        deleted_blocks=len(items) if is_old else 0,
        changed_tables=distinct_tables,
        added_media=0 if is_old else len(doc.media),
        deleted_media=len(doc.media) if is_old else 0,
        word_delta=(-doc.metadata.words) if is_old else doc.metadata.words,
        is_identical_content=False,
    )


def compute_docx_rich_diff(old_path: str, new_path: str, include_media: bool = True) -> DocxRichDiffResult:
    """İki Word (.docx) sürümünü zengin paragraf, tablo hücresi, kelime span'i ve medya bazında karşılaştırır."""
    has_old = bool(old_path and os.path.isfile(old_path))
    has_new = bool(new_path and os.path.isfile(new_path))

    if not has_old and not has_new:
        return DocxRichDiffResult(error="Karşılaştırılacak Word dosyaları diskte bulunamadı.")
    if not has_old:
        return _single_side_rich_diff(parse_docx_rich_document(new_path, include_media=include_media), False, include_media)
    if not has_new:
        return _single_side_rich_diff(parse_docx_rich_document(old_path, include_media=include_media), True, include_media)

    old_doc = parse_docx_rich_document(old_path, include_media=include_media)
    if old_doc.error:
        return DocxRichDiffResult(old_doc=old_doc, error=f"Eski sürüm okunamadı: {old_doc.error}")
    new_doc = parse_docx_rich_document(new_path, include_media=include_media)
    if new_doc.error:
        return DocxRichDiffResult(old_doc=old_doc, new_doc=new_doc, error=f"Güncel sürüm okunamadı: {new_doc.error}")

    old_items = flatten_rich_document(old_doc)
    new_items = flatten_rich_document(new_doc)
    old_media_hashes = _build_media_hash_map(old_doc)
    new_media_hashes = _build_media_hash_map(new_doc)

    old_keys = [_build_item_match_key(it, old_media_hashes) for it in old_items]
    new_keys = [_build_item_match_key(it, new_media_hashes) for it in new_items]

    rows: List[DocxRichDiffRow] = []
    added_blocks = 0
    deleted_blocks = 0
    changed_blocks = 0
    changed_table_keys = set()

    sm = difflib.SequenceMatcher(None, old_keys, new_keys, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for off in range(i2 - i1):
                oi = i1 + off
                nj = j1 + off
                rows.append(DocxRichDiffRow("equal", oi + 1, nj + 1, old_items[oi], new_items[nj]))
        elif tag == "delete":
            for oi in range(i1, i2):
                ob = old_items[oi]
                deleted_blocks += 1
                if ob.in_table and ob.table_index > 0:
                    changed_table_keys.add(("old", ob.table_index))
                rows.append(DocxRichDiffRow("delete", oi + 1, None, ob, None))
        elif tag == "insert":
            for nj in range(j1, j2):
                nb = new_items[nj]
                added_blocks += 1
                if nb.in_table and nb.table_index > 0:
                    changed_table_keys.add(("new", nb.table_index))
                rows.append(DocxRichDiffRow("insert", None, nj + 1, None, nb))
        elif tag == "replace":
            for op, oi, nj in _align_replace_hunk(old_items, new_items, i1, i2, j1, j2):
                if op == "replace" and oi is not None and nj is not None:
                    ob = old_items[oi]
                    nb = new_items[nj]
                    changed_blocks += 1
                    o_sp, n_sp = compute_word_level_spans(ob.display_text, nb.display_text)
                    if ob.in_table and ob.table_index > 0:
                        changed_table_keys.add(("old", ob.table_index))
                    if nb.in_table and nb.table_index > 0:
                        changed_table_keys.add(("new", nb.table_index))
                    rows.append(DocxRichDiffRow("replace", oi + 1, nj + 1, ob, nb, o_sp, n_sp))
                elif op == "delete" and oi is not None:
                    ob = old_items[oi]
                    deleted_blocks += 1
                    if ob.in_table and ob.table_index > 0:
                        changed_table_keys.add(("old", ob.table_index))
                    rows.append(DocxRichDiffRow("delete", oi + 1, None, ob, None))
                elif op == "insert" and nj is not None:
                    nb = new_items[nj]
                    added_blocks += 1
                    if nb.in_table and nb.table_index > 0:
                        changed_table_keys.add(("new", nb.table_index))
                    rows.append(DocxRichDiffRow("insert", None, nj + 1, None, nb))

    media_diffs = compute_media_diff(old_doc.media, new_doc.media) if include_media else []
    added_media = sum(1 for m in media_diffs if m.status == "added")
    deleted_media = sum(1 for m in media_diffs if m.status == "deleted")
    changed_media = sum(1 for m in media_diffs if m.status == "changed")

    distinct_tables = len({t_idx for _, t_idx in changed_table_keys})
    has_any_diff = any((added_blocks, deleted_blocks, changed_blocks, added_media, deleted_media, changed_media))

    return DocxRichDiffResult(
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
