"""Word (.docx) okuyucu için gerçek A4 yüksekliği, hibrit kırılım ve tablo içi bölme destekli sayfalama motoru."""

from __future__ import annotations

import bisect
import math
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple


UnitKey = Tuple[str, int, int, int]


def _paragraph_break_flags(para) -> Tuple[bool, bool, bool]:
    """Paragraftaki işlenmiş sayfa sonu, açık sayfa sonu ve bölüm sonu bayraklarını (rendered, manual, after) döndürür."""
    runs = getattr(para, "runs", ()) or ()
    has_rendered = any(
        getattr(r, "is_page_break", False) and str(getattr(r, "page_break_kind", "") or "") == "rendered"
        for r in runs
    )
    has_manual = bool(getattr(para, "page_break_before", False)) or any(
        getattr(r, "is_page_break", False) and str(getattr(r, "page_break_kind", "") or "") != "rendered"
        for r in runs
    )
    has_after = bool(getattr(para, "page_break_after", False))
    return has_rendered, has_manual, has_after


def _is_empty_para(para) -> bool:
    """Paragrafın metin ve görsel içermeyen boş bir satır olup olmadığını döndürür."""
    if str(getattr(para, "plain_text", "") or "").strip():
        return False
    for r in (getattr(para, "runs", ()) or ()):
        if str(getattr(r, "text", "") or "").strip() or getattr(r, "image_media_path", ""):
            return False
    return True


def _estimate_para_height_px(para, avail_w_px: int = 602, page_h_px: int = 930) -> float:
    """Paragrafın yazı tipi boyutu, satır kaydırması, boşlukları ve görsellerine göre tahmini piksel yüksekliğini hesaplar."""
    runs = getattr(para, "runs", ()) or ()
    max_pt = max((float(getattr(r, "font_size_pt", 0.0) or 0.0) for r in runs), default=0.0)
    if max_pt <= 0.0:
        h_lvl = int(getattr(para, "heading_level", 0) or 0)
        if h_lvl == 1:
            max_pt = 16.0
        elif h_lvl == 2:
            max_pt = 14.0
        elif h_lvl >= 3:
            max_pt = 12.0
        else:
            max_pt = 11.0

    line_h = max(16.0, max_pt * 1.333 * 1.18)
    sp1 = float(max(0, int(getattr(para, "space_before_px", 0) or 0)))
    sp3 = float(max(0, int(getattr(para, "space_after_px", 0) or 0))) + 4.0
    indent = max(0, int(getattr(para, "indent_left_px", 0) or 0))
    eff_w = float(max(120, int(avail_w_px) - indent))
    chars_per_line = max(20.0, eff_w / max(4.5, max_pt * 0.60))

    raw_text = str(getattr(para, "plain_text", "") or "")
    if not raw_text:
        raw_text = "".join(str(getattr(r, "text", "") or "") for r in runs).strip()

    img_h = 0.0
    max_img_h = max(120.0, float(page_h_px) * 0.90)
    for r in runs:
        if getattr(r, "image_media_path", ""):
            rw = max(24, int(getattr(r, "image_w_px", 0) or 160))
            rh = max(16, int(getattr(r, "image_h_px", 0) or 120))
            if rw > eff_w:
                rh = int(round(rh * (eff_w / max(1.0, float(rw)))))
            img_h += min(max_img_h, max(24.0, float(rh)) + 8.0)

    if not raw_text and img_h <= 0.0:
        return line_h + sp1 + sp3

    lines = 0
    if raw_text:
        for seg in raw_text.splitlines() or [""]:
            lines += max(1, int(math.ceil(max(1, len(seg)) / chars_per_line)))
    return (lines * line_h) + img_h + sp1 + sp3


def _append_table_units(
    tbl,
    elem_idx: int,
    units: List[Dict[str, Any]],
    safe_w: int,
    safe_h: int,
    prefix: str = "",
) -> None:
    """Tek sütunlu, çok sütunlu ve iç içe tabloları özyinelemeli olarak sayfa kırılımı birimlerine ekler."""
    rows = getattr(tbl, "rows", ()) or ()
    max_cols = max((len(r) for r in rows), default=1)
    if max_cols <= 1:
        for r_idx, row_cells in enumerate(rows):
            if not row_cells:
                continue
            cell = row_cells[0]
            cell_blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
            for b_idx, blk in enumerate(cell_blocks):
                if hasattr(blk, "rows"):
                    _append_table_units(
                        blk,
                        elem_idx,
                        units,
                        max(240, safe_w - 48),
                        safe_h,
                        prefix=f"{prefix}t{int(getattr(blk, 'table_index', 0) or 0)}_",
                    )
                else:
                    hr, hm, ha = _paragraph_break_flags(blk)
                    h_px = _estimate_para_height_px(blk, avail_w_px=max(240, safe_w - 48), page_h_px=safe_h)
                    units.append({
                        "key": (f"{prefix}tc_p", elem_idx, r_idx, b_idx),
                        "h_px": h_px,
                        "has_rendered": hr,
                        "has_manual": hm,
                        "has_after": ha,
                        "is_empty": _is_empty_para(blk),
                    })
        return

    col_w = max(90, (safe_w - 48) // max(1, max_cols))
    for r_idx, row_cells in enumerate(rows):
        row_h = 26.0
        row_hr = False
        row_hm = False
        row_ha = False
        for cell in row_cells:
            c_span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            c_w = max(90, col_w * c_span - 16)
            c_h = 0.0
            cell_blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
            for blk in cell_blocks:
                if hasattr(blk, "rows"):
                    sub_units: List[Dict[str, Any]] = []
                    _append_table_units(blk, elem_idx, sub_units, c_w, safe_h, prefix=f"{prefix}sub_")
                    for su in sub_units:
                        c_h += su["h_px"]
                        row_hr = row_hr or su["has_rendered"]
                        row_hm = row_hm or su["has_manual"]
                        row_ha = row_ha or su["has_after"]
                else:
                    hr, hm, ha = _paragraph_break_flags(blk)
                    row_hr = row_hr or hr
                    row_hm = row_hm or hm
                    row_ha = row_ha or ha
                    c_h += _estimate_para_height_px(blk, avail_w_px=c_w, page_h_px=safe_h)
            row_h = max(row_h, c_h + 10.0)
        units.append({
            "key": (f"{prefix}tr", elem_idx, r_idx, -1),
            "h_px": row_h,
            "has_rendered": row_hr,
            "has_manual": row_hm,
            "has_after": row_ha,
            "is_empty": False,
        })


def _flatten_pagination_units(elements, page_w_px: int = 602, page_h_px: int = 930) -> List[Dict[str, Any]]:
    """Belge öğelerini ve çok satırlı/paragraflı/iç-içe tabloları sayfa kırılımına uygun ince birimlere böler."""
    units: List[Dict[str, Any]] = []
    safe_w = max(320, int(page_w_px or 602))
    safe_h = max(400, int(page_h_px or 930))
    for elem_idx, el in enumerate(elements or ()):
        if hasattr(el, "rows"):
            _append_table_units(el, elem_idx, units, safe_w, safe_h)
        else:
            hr, hm, ha = _paragraph_break_flags(el)
            h_px = _estimate_para_height_px(el, avail_w_px=safe_w, page_h_px=safe_h)
            units.append({
                "key": ("p", elem_idx, -1, -1),
                "h_px": h_px,
                "has_rendered": hr,
                "has_manual": hm,
                "has_after": ha,
                "is_empty": _is_empty_para(el),
            })
    return units


def _plan_exact_with_gap_fills(
    units: List[Dict[str, Any]],
    safe_page_h: float,
    meta_pages: int = 0,
) -> Optional[Dict[str, Any]]:
    """Tam XML modunu koruyarak yalnızca aşırı uzun atlanmış aralıklara tahmini kırılım (gap_breaks) ekler."""
    intervals: List[Tuple[int, int, float]] = []
    start_i = 0
    span_px = 0.0
    pending_after = False
    for idx, u in enumerate(units):
        if idx > 0 and (u["has_rendered"] or u["has_manual"] or pending_after):
            intervals.append((start_i, idx, span_px))
            start_i = idx
            span_px = 0.0
        pending_after = bool(u["has_after"])
        span_px += u["h_px"]
    intervals.append((start_i, len(units), span_px))

    normal_spans = sorted(s for _, _, s in intervals if s >= safe_page_h * 0.35)
    if len(normal_spans) >= 4:
        ref_page_h = max(safe_page_h, normal_spans[len(normal_spans) // 2])
    elif normal_spans:
        median_span = normal_spans[len(normal_spans) // 2]
        ref_page_h = max(safe_page_h, min(median_span, safe_page_h * 1.45))
    else:
        ref_page_h = safe_page_h

    gap_threshold = ref_page_h * 1.85
    if not any(s > gap_threshold for _, _, s in intervals):
        return None

    gap_breaks: Dict[UnitKey, Tuple[int, str]] = {}
    for s_i, e_i, iv_span in intervals:
        if iv_span <= gap_threshold or (e_i - s_i) < 2:
            continue
        cum: Dict[int, float] = {}
        acc = 0.0
        for j in range(s_i, e_i):
            acc += units[j]["h_px"]
            cum[j + 1] = acc
        extra = max(1, int(round(iv_span / ref_page_h)) - 1)
        chosen: List[int] = []
        for k in range(1, extra + 1):
            target_h = iv_span * (k / (extra + 1))
            cands = [
                i for i in range(s_i + 1, e_i)
                if i not in chosen and cum[i] >= ref_page_h * 0.35
            ]
            if not cands:
                continue
            empty_cands = [
                i for i in cands
                if abs(cum[i] - target_h) <= ref_page_h * 0.22
                and units[i - 1].get("is_empty")
                and not units[i].get("is_empty")
            ]
            pick = min(empty_cands or cands, key=lambda i: abs(cum[i] - target_h))
            chosen.append(pick)
        for pick in chosen:
            gap_breaks[units[pick]["key"]] = (0, "est")

    if not gap_breaks:
        return None
    est_total = max(int(meta_pages or 0), len(intervals) + len(gap_breaks))
    return {"mode": "exact", "planned_breaks": gap_breaks, "est_total": est_total}


def plan_docx_pagination(
    elements,
    meta_pages: int = 0,
    page_w_px: int = 602,
    page_h_px: int = 930,
) -> Dict[str, Any]:
    """Belge için tam XML veya hibrit/tahmini sayfa geçiş planını ('mode', 'planned_breaks', 'est_total') üretir."""
    units = _flatten_pagination_units(elements, page_w_px=page_w_px, page_h_px=page_h_px)
    if len(units) < 2:
        return {"mode": "exact", "planned_breaks": {}, "est_total": 0}

    safe_page_h = max(400.0, float(page_h_px or 930))
    total_px = sum(u["h_px"] for u in units)
    rendered_cnt = 0
    manual_cnt = 0
    xml_break_cnt = 0
    max_span_px = 0.0
    cur_span = 0.0
    pending_after = False
    for idx, u in enumerate(units):
        has_xml = False
        if idx > 0:
            if u["has_rendered"]:
                rendered_cnt += 1
                has_xml = True
            if u["has_manual"] or pending_after:
                manual_cnt += 1
                has_xml = True
        pending_after = bool(u["has_after"])
        if has_xml:
            xml_break_cnt += 1
            if cur_span > max_span_px:
                max_span_px = cur_span
            cur_span = 0.0
        cur_span += u["h_px"]
    if cur_span > max_span_px:
        max_span_px = cur_span

    a4_est_pages = max(1, int(round(total_px / safe_page_h)))
    raw_meta_pages = int(meta_pages or 0)
    expected_pages = raw_meta_pages if raw_meta_pages >= 2 else a4_est_pages

    if rendered_cnt >= 1 and (expected_pages <= 1 or (xml_break_cnt + 1) >= max(2, int(expected_pages * 0.65))):
        gap_plan = _plan_exact_with_gap_fills(units, safe_page_h, meta_pages=raw_meta_pages)
        if gap_plan is not None:
            return gap_plan
        return {"mode": "exact", "planned_breaks": {}, "est_total": 0}
    if (
        manual_cnt >= 1
        and max_span_px <= safe_page_h * 1.45
        and (raw_meta_pages <= 1 or (xml_break_cnt + 1) >= max(2, int(raw_meta_pages * 0.70)))
    ):
        return {"mode": "exact", "planned_breaks": {}, "est_total": 0}

    if raw_meta_pages >= 2:
        target_pages = min(raw_meta_pages, max(1, len(units)))
        page_h = max(48.0, total_px / target_pages)
    else:
        if total_px < safe_page_h * 1.15 and xml_break_cnt == 0:
            return {"mode": "exact", "planned_breaks": {}, "est_total": 1}
        page_h = safe_page_h

    planned_breaks: Dict[UnitKey, Tuple[int, str]] = {}
    acc_px = 0.0
    cur_page = 1
    pending_after = False
    min_gap_px = page_h * 0.35

    for idx, u in enumerate(units):
        if idx > 0:
            has_xml = u["has_rendered"] or u["has_manual"] or pending_after
            pending_after = False
            if has_xml:
                if acc_px >= 20.0:
                    cur_page += 1
                    planned_breaks[u["key"]] = (cur_page, "exact")
                    acc_px = 0.0
            elif acc_px >= min_gap_px and (acc_px + u["h_px"]) > page_h:
                cur_page += 1
                planned_breaks[u["key"]] = (cur_page, "est")
                acc_px = 0.0
        acc_px += min(u["h_px"], page_h * 0.95)
        if u["has_after"]:
            pending_after = True

    return {"mode": "planned", "planned_breaks": planned_breaks, "est_total": cur_page}


def reset_docx_page_state(
    tb,
    page_state: dict,
    elements=None,
    meta_pages: int = 0,
    compact: bool = False,
    page_w_px: int = 602,
    page_h_px: int = 930,
) -> None:
    """Belge çizimi başında sayfa işaret haritasını sıfırlar ve yeni sayfalama planını oluşturur."""
    page_state["marks"] = {1: "docx_page_1"}
    page_state["num"] = 1
    page_state["just_broke"] = False
    page_state["mode"] = "exact"
    page_state["planned_breaks"] = {}
    page_state["est_total"] = 0
    try:
        tb.mark_set("docx_page_1", "1.0")
        tb.mark_gravity("docx_page_1", "left")
    except tk.TclError:
        pass
    if compact or not elements:
        return
    plan = plan_docx_pagination(
        elements,
        meta_pages=meta_pages,
        page_w_px=page_w_px,
        page_h_px=page_h_px,
    )
    page_state["mode"] = plan["mode"]
    page_state["planned_breaks"] = plan["planned_breaks"]
    page_state["est_total"] = plan["est_total"]


def _insert_page_banner(tb, page_state: dict, p_num: int, estimated: bool = False) -> None:
    """Metin bileşenine tekil sayfa numarası ayırıcısını ve atlama işaretini ekler."""
    page_state["num"] = p_num
    try:
        cur_col = int(str(tb.index("end-1c")).split(".")[1])
        if cur_col > 0:
            tb.insert("end", "\n")
    except Exception:
        pass
    mark = f"docx_page_{p_num}"
    try:
        pos = tb.index("end-1c")
        tb.mark_set(mark, pos)
        tb.mark_gravity(mark, "left")
    except tk.TclError:
        pass
    page_state.setdefault("marks", {})[p_num] = mark
    if estimated:
        est_tot = int(page_state.get("est_total") or p_num)
        tb.insert("end", f"──────────  ~Sayfa {p_num} / {est_tot} (Tahmini)  ──────────\n", "rich_page_sep")
    else:
        tb.insert("end", f"──────────  Sayfa {p_num}  ──────────\n", "rich_page_sep")
    page_state["just_broke"] = True


def maybe_emit_unit_page_break(tb, page_state: dict, unit_key: UnitKey, compact: bool) -> bool:
    """Planlı modda veya tam moddaki atlanmış aralık (gap-fill) katmanında sayfa ayırıcısını ekler."""
    if compact:
        return False
    entry = (page_state.get("planned_breaks") or {}).get(unit_key)
    if not entry:
        return False
    if page_state.get("mode") == "planned":
        p_num, kind = entry
        _insert_page_banner(tb, page_state, p_num, estimated=(kind == "est"))
        return True
    if page_state.get("just_broke"):
        return False
    p_num = int(page_state.get("num") or 1) + 1
    _insert_page_banner(tb, page_state, p_num, estimated=True)
    return True


def maybe_emit_estimated_page_break(tb, page_state: dict, elem_idx: int, compact: bool) -> bool:
    """Üst düzey paragraf öğesi için planlı mod sayfa ayırıcısı ekler."""
    return maybe_emit_unit_page_break(tb, page_state, ("p", elem_idx, -1, -1), compact)


def emit_docx_page_break(tb, page_state: dict, compact: bool) -> None:
    """Tam modda ardışık tekrarı önleyerek görsel sayfa numarası ayırıcısı (Sayfa N) ekler."""
    if compact or page_state.get("mode") == "planned" or page_state.get("just_broke"):
        return
    try:
        if str(tb.index("end-1c")) == "1.0":
            return
    except Exception:
        pass
    p_num = int(page_state.get("num") or 1) + 1
    _insert_page_banner(tb, page_state, p_num, estimated=False)


def resolve_current_and_total_pages(doc_text, renderer=None, doc=None) -> Tuple[int, int]:
    """Görünür satıra ve belge sayfa işaretlerine göre (mevcut_sayfa, toplam_sayfa) ikilisini döndürür."""
    page_marks = getattr(renderer, "page_marks", {}) if renderer is not None else {}
    meta_pages = int(getattr(getattr(doc, "metadata", None), "pages", 0) or 0)
    est_total = int(getattr(renderer, "_page_state", {}).get("est_total", 0) or 0) if renderer is not None else 0
    total_pages = max(len(page_marks), meta_pages, est_total, 1)
    if doc_text is None:
        return 1, total_pages

    if len(page_marks) >= 2:
        mark_lines: List[Tuple[int, int]] = []
        for p_no, mark in page_marks.items():
            try:
                ln = int(str(doc_text.index(mark)).split(".")[0])
                mark_lines.append((ln, int(p_no)))
            except Exception:
                continue
        if mark_lines:
            mark_lines.sort(key=lambda item: item[0])
            probe_ln = 1
            for idx_spec in ("@0,24", "@0,0"):
                try:
                    probe_ln = max(1, int(str(doc_text.index(idx_spec)).split(".")[0]))
                    break
                except Exception:
                    continue
            pos = bisect.bisect_right([item[0] for item in mark_lines], probe_ln) - 1
            cur_page = mark_lines[max(0, pos)][1]
            return max(1, min(total_pages, cur_page)), total_pages

    if total_pages > 1:
        try:
            first, last = doc_text.yview()
            f = max(0.0, min(1.0, float(first or 0.0)))
            l = max(f, min(1.0, float(last or 0.0)))
            if l >= 0.995:
                return total_pages, total_pages
            span = max(0.0, l - f)
            ratio = max(0.0, min(1.0, f / max(1e-6, 1.0 - span)))
            cur_page = max(1, min(total_pages, int(round(ratio * (total_pages - 1))) + 1))
            return cur_page, total_pages
        except Exception:
            pass
    return 1, 1
