"""UDF (.udf) zengin tipografi, Java ARGB tema uyumlu renkler, sayfa ayırıcıları ve görsel tablo ızgarası."""

import bisect
import math
import tkinter as tk
from typing import List, Tuple

from ib_core.ib_udf_parser import UdfParagraph, UdfTable
from ib_ui.viewers.ib_docx_theme_mixin import adapt_docx_bg_for_theme, adapt_docx_fg_for_theme
from ib_ui.viewers.ib_udf_justify import find_matches_ignoring_spacers, justify_paragraph_runs

_MAX_VISUAL_TABLE_ROWS = 60
_PT_TO_PX = 96.0 / 72.0


def _get_or_create_run_tag(tb: tk.Text, cache: dict, run, base_font_size: int, theme_key: str, palette: dict) -> str:
    """Run biçimi ve tema kontrast uyarlaması için önbellekli dinamik Tk Text etiketi döndürür."""
    fam = str(getattr(run, "family", "") or "Segoe UI").strip() or "Segoe UI"
    raw_sz = int(getattr(run, "size", 0) or 0)
    if raw_sz > 0 and base_font_size > 0:
        eff_sz = max(7, min(38, int(round((raw_sz / 12.0) * base_font_size))))
    else:
        eff_sz = max(7, int(base_font_size or 11))
    b = bool(getattr(run, "bold", False))
    it = bool(getattr(run, "italic", False))
    u = bool(getattr(run, "underline", False))
    fg_raw = str(getattr(run, "fg_hex", "") or "")
    bg_raw = str(getattr(run, "bg_hex", "") or "")
    fg = adapt_docx_fg_for_theme(fg_raw, theme_key, bg_hex=bg_raw) if fg_raw else palette["paper_fg"]
    bg = adapt_docx_bg_for_theme(bg_raw, theme_key) if bg_raw else ""

    key = (fam, eff_sz, b, it, u, fg, bg)
    if key in cache:
        return cache[key]

    tag = f"udf_r_{len(cache)}"
    weight_parts = []
    if b:
        weight_parts.append("bold")
    if it:
        weight_parts.append("italic")
    if u:
        weight_parts.append("underline")
    font_tuple = (fam, eff_sz, " ".join(weight_parts)) if weight_parts else (fam, eff_sz)
    cfg = {"font": font_tuple, "foreground": fg}
    if bg:
        cfg["background"] = bg
    tb.tag_configure(tag, **cfg)
    cache[key] = tag
    return tag


def _resolve_pt_to_px(tb: tk.Text, zoom_percent: int = 100) -> float:
    """Aktif Tk DPI ölçeğine ve yakınlaştırma oranına göre 1 punto için piksel katsayısını döndürür."""
    try:
        base_pt_px = max(1.0, float(tb.winfo_fpixels("1p")))
    except Exception:
        base_pt_px = _PT_TO_PX
    zoom_factor = max(0.5, float(zoom_percent or 100) / 100.0)
    return base_pt_px * zoom_factor


def _get_or_create_para_tag(
    tb: tk.Text,
    cache: dict,
    para: UdfParagraph,
    pt_to_px: float = _PT_TO_PX,
) -> str:
    """Paragraf hizalama, asılı girinti, sekme durakları (TabSet) ve satır aralığı için önbellekli Tk etiketi döndürür."""
    align = para.alignment if para.alignment in ("left", "center", "right") else "left"
    l_ind = max(0, int(round(float(getattr(para, "left_indent_pt", 0.0) or 0.0) * pt_to_px)))
    f_ind = int(round(float(getattr(para, "first_line_indent_pt", 0.0) or 0.0) * pt_to_px))
    hanging = max(0, int(round(float(getattr(para, "hanging_pt", 0.0) or 0.0) * pt_to_px)))
    r_ind = max(0, int(round(float(getattr(para, "right_indent_pt", 0.0) or 0.0) * pt_to_px)))
    sp_a = max(0, int(round(float(getattr(para, "space_above_pt", 0.0) or 0.0) * pt_to_px)))
    sp_b = max(3, int(round(float(getattr(para, "space_below_pt", 0.0) or 0.0) * pt_to_px)))
    l_sp = float(getattr(para, "line_spacing", 0.0) or 0.0)
    sp2 = max(0, int(round(l_sp * 4))) if l_sp > 0 else 0

    raw_stops = tuple(getattr(para, "tab_stops", ()) or ())
    tk_tabs = []
    last_px = 0
    for pos_pt, t_align in raw_stops:
        pos_px = max(last_px + 2, int(round(float(pos_pt) * pt_to_px)))
        safe_align = t_align if t_align in ("left", "right", "center", "numeric") else "left"
        tk_tabs.extend((pos_px, safe_align))
        last_px = pos_px
    if tk_tabs:
        extra_step = max(4, int(round(5.0 * pt_to_px)))
        tk_tabs.extend((last_px + extra_step, "left"))
    tabs_tuple = tuple(tk_tabs)

    lmargin1 = max(0, l_ind + f_ind - hanging)
    key = (align, lmargin1, l_ind, r_ind, sp_a, sp_b, sp2, tabs_tuple)
    if key in cache:
        return cache[key]
    tag = f"udf_p_{len(cache)}"
    cfg = {
        "justify": align,
        "lmargin1": lmargin1,
        "lmargin2": l_ind,
        "rmargin": r_ind,
        "spacing1": sp_a,
        "spacing2": sp2,
        "spacing3": sp_b,
    }
    if tabs_tuple:
        cfg["tabs"] = tabs_tuple
    tb.tag_configure(tag, **cfg)
    cache[key] = tag
    return tag


def _usable_page_height_pt(pf, page_num: int) -> float:
    """Sayfa numarasına göre üst/alt kenar boşlukları ve başlık/altlık ofsetleri düşülmüş kullanılabilir yüksekliği döndürür."""
    page_h = float(pf.page_height_pt if pf is not None else 841.89)
    top_m = float(pf.top_margin_pt if pf is not None else 70.87)
    bot_m = float(pf.bottom_margin_pt if pf is not None else 70.87)
    hdr_off = float(pf.header_offset_pt if pf is not None else 20.0)
    ftr_off = float(pf.footer_offset_pt if pf is not None else 20.0)
    if page_num <= 1:
        eff_top = max(top_m, 6.0)
        eff_bot = max(bot_m, 14.0)
    else:
        eff_top = max(top_m, hdr_off)
        eff_bot = max(bot_m, ftr_off)
    return max(240.0, page_h - eff_top - eff_bot)


def _estimate_image_height_pt(uimg, avail_w_pt: float) -> float:
    """Gömülü UDF görselinin gövde genişliğine göre ölçeklenmiş tahmini yüksekliğini punto cinsinden döndürür."""
    w_pt = float(getattr(uimg, "width_pt", 0.0) or 0.0)
    h_pt = float(getattr(uimg, "height_pt", 0.0) or 0.0)
    if h_pt > 0.0:
        if w_pt > avail_w_pt > 0.0:
            h_pt = h_pt * (avail_w_pt / w_pt)
        return h_pt + 6.0
    return 48.0


def _estimate_para_text_height_pt(para: UdfParagraph, avail_w_pt: float, base_font_pt: float = 12.0) -> float:
    """Paragrafın satır kaydırması, baskın/en büyük punto ve boşluklarıyla tahmini metin yüksekliğini punto cinsinden kestirir."""
    text_runs = [r for r in (getattr(para, "runs", ()) or ()) if not getattr(r, "image_id", "")]
    has_img = any(bool(getattr(r, "image_id", "")) for r in (getattr(para, "runs", ()) or ()))
    default_pt = max(7.0, float(base_font_pt or 12.0))
    max_font_pt = 0.0
    weighted_sum = 0.0
    total_chars = 0
    for r in text_runs:
        r_txt = str(getattr(r, "text", "") or "")
        if not r_txt.strip():
            continue
        r_sz = float(getattr(r, "size", 0) or 0) or default_pt
        if r_sz > max_font_pt:
            max_font_pt = r_sz
        weighted_sum += r_sz * len(r_txt)
        total_chars += len(r_txt)
    if max_font_pt <= 0.0:
        max_font_pt = default_pt
    dom_font_pt = (weighted_sum / total_chars) if total_chars > 0 else max_font_pt

    plain = "".join(str(getattr(r, "text", "") or "") for r in text_runs)
    if not plain.strip():
        return 0.0 if has_img else max(8.0, max_font_pt * 1.14)
    l_ind = max(0.0, float(getattr(para, "left_indent_pt", 0.0) or 0.0))
    r_ind = max(0.0, float(getattr(para, "right_indent_pt", 0.0) or 0.0))
    sp_a = max(0.0, float(getattr(para, "space_above_pt", 0.0) or 0.0))
    sp_b = max(0.0, float(getattr(para, "space_below_pt", 0.0) or 0.0))
    ln_sp = max(0.0, float(getattr(para, "line_spacing", 0.0) or 0.0))
    eff_w = max(120.0, float(avail_w_pt or 453.54) - l_ind - r_ind)
    char_w = max(3.8, dom_font_pt * 0.435)
    chars_per_line = max(20, int(eff_w / char_w))
    lines = max(1, sum(max(1, int(math.ceil(max(1, len(seg)) / chars_per_line))) for seg in plain.split("\n")))
    extra_sp = ln_sp if ln_sp <= 1.5 else max(0.0, ln_sp - 1.0)
    line_h_pt = max_font_pt * (1.14 + 0.85 * extra_sp)
    return (lines * line_h_pt) + sp_a + sp_b


def _insert_page_break_banner(tb: tk.Text, page_num: int, palette: dict, total_pages: int = 0) -> str:
    """A4 görünümünde tahmini sayfa geçişi ayırıcısı yerleştirir ve mark adını döndürür."""
    mark_name = f"udf_page_{page_num}"
    pb_tag = f"udf_pb_{page_num}"
    tb.mark_set(mark_name, tb.index("end-1c"))
    tb.mark_gravity(mark_name, tk.LEFT)
    tb.tag_configure(
        "udf_page_break",
        justify="center",
        foreground=palette["muted_fg"],
        spacing1=10,
        spacing3=10,
        font=("Segoe UI", 9, "italic"),
    )
    label = f"Sayfa {page_num} / {total_pages}" if total_pages > 0 else f"Sayfa {page_num}"
    tb.insert("end", f"\n───────────────  {label}  ───────────────\n", ("udf_page_break", pb_tag))
    return mark_name


def render_udf_visual_table(
    tb: tk.Text,
    table: UdfTable,
    font_size: int,
    theme_key: str,
    palette: dict,
    cell_texts_out: list = None,
    target_width_px: int = 580,
    table_index: int = 0,
    on_table_rclick=None,
) -> bool:
    """UdfTable nesnesini kenarlık modu ve sütun oranlarıyla görsel tk.Frame ızgarası olarak çizer."""
    rows = list(getattr(table, "rows", ()) or ())
    if not rows or len(rows) > _MAX_VISUAL_TABLE_ROWS:
        return False

    col_count = max(1, max(len(r) for r in rows))
    border_style = str(getattr(table, "border_style", "borderCell") or "borderCell").lower()
    raw_spans = list(getattr(table, "column_spans", ()) or ())
    if len(raw_spans) == col_count and sum(raw_spans) > 0:
        weights = [max(1, int(round(s))) for s in raw_spans]
    else:
        weights = [1] * col_count

    border_col = palette["tbl_border"]
    outer_bd = 0 if border_style == "bordernone" else 1
    cell_bd = 1 if border_style == "bordercell" else 0
    row_sep = border_style == "borderrow"

    tbl_frame = tk.Frame(
        tb,
        bg=border_col if outer_bd else palette["paper_bg"],
        highlightthickness=outer_bd,
        highlightbackground=border_col,
        bd=0,
    )
    total_w = float(sum(weights))
    for c_idx in range(col_count):
        col_px = max(48, int(round((weights[c_idx] / total_w) * max(260, target_width_px))))
        tbl_frame.grid_columnconfigure(c_idx, weight=weights[c_idx], minsize=min(col_px, 160))

    sz = max(8, int(font_size or 11) - 1)
    for r_idx, row in enumerate(rows):
        is_hdr = (r_idx == 0)
        row_bg = palette["tbl_hdr_bg"] if is_hdr else (palette["tbl_alt_bg"] if r_idx % 2 == 0 else palette["paper_bg"])
        for c_idx in range(col_count):
            cell_paras = row[c_idx] if c_idx < len(row) else []
            cell_frame = tk.Frame(
                tbl_frame,
                bg=row_bg,
                highlightthickness=cell_bd,
                highlightbackground=border_col,
                bd=0,
            )
            pady_val = (0, 1) if (row_sep and r_idx < len(rows) - 1) else 0
            cell_frame.grid(row=r_idx, column=c_idx, sticky="nsew", pady=pady_val)

            lines_txt = "\n".join(p.plain_text.strip() for p in cell_paras if p.plain_text.strip())
            line_cnt = max(1, min(12, lines_txt.count("\n") + 1))
            c_txt = tk.Text(
                cell_frame,
                wrap="word",
                height=line_cnt,
                width=max(8, int(round((weights[c_idx] / total_w) * 68))),
                bg=row_bg,
                fg=palette["tbl_hdr_fg"] if is_hdr else palette["paper_fg"],
                font=("Segoe UI", sz, "bold") if is_hdr else ("Segoe UI", sz),
                relief="flat",
                borderwidth=0,
                padx=5,
                pady=3,
                cursor="xterm",
                exportselection=True,
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
                inactiveselectbackground=palette["select_bg"],
            )
            c_txt.tag_configure("search_match", background=palette["search_match_bg"], foreground=palette["search_match_fg"])
            c_txt.tag_configure("search_active", background=palette["search_active_bg"], foreground=palette["search_active_fg"])
            c_txt.tag_raise("sel")
            if lines_txt:
                c_txt.insert("1.0", lines_txt)
            c_txt.configure(state="disabled")
            c_txt.pack(fill="both", expand=True)
            if callable(on_table_rclick) and table_index > 0:
                c_txt.bind("<Button-3>", lambda ev, idx=table_index: on_table_rclick(ev, idx))
            if cell_texts_out is not None:
                cell_texts_out.append(c_txt)

    if callable(on_table_rclick) and table_index > 0:
        tbl_frame.bind("<Button-3>", lambda ev, idx=table_index: on_table_rclick(ev, idx))
    tb.insert("end", "\n")
    tb.window_create("end", window=tbl_frame, padx=2, pady=6)
    tb.insert("end", "\n")
    return True


def search_in_table_cells(cell_texts: list, query: str, find_fn, **kwargs) -> List[Tuple[tk.Text, str, str]]:
    """Görsel tablo hücrelerindeki tk.Text bileşenlerinde arama yapıp (widget, s_pos, e_pos) listesi döndürür."""
    results = []
    for c_tb in (cell_texts or ()):
        try:
            if not c_tb.winfo_exists():
                continue
            c_tb.tag_remove("search_match", "1.0", "end")
            c_tb.tag_remove("search_active", "1.0", "end")
            content = c_tb.get("1.0", "end-1c")
        except tk.TclError:
            continue
        if not content:
            continue
        hits, err = find_fn(content, query, **kwargs)
        if err or not hits:
            continue
        line_starts = [0]
        idx = content.find("\n")
        while idx != -1:
            line_starts.append(idx + 1)
            idx = content.find("\n", idx + 1)
        for s_off, e_off, _t in hits:
            s_ln = bisect.bisect_right(line_starts, s_off) - 1
            e_ln = bisect.bisect_right(line_starts, e_off) - 1
            s_pos = f"{s_ln + 1}.{s_off - line_starts[s_ln]}"
            e_pos = f"{e_ln + 1}.{e_off - line_starts[e_ln]}"
            c_tb.tag_add("search_match", s_pos, e_pos)
            results.append((c_tb, s_pos, e_pos))
    return results


def render_udf_elements_rich(
    doc,
    tb: tk.Text,
    font_size: int,
    theme_key: str,
    palette: dict,
    max_img_w: int,
    photo_refs: list,
    image_marks: dict,
    on_image_dblclick,
    on_image_rclick,
    is_heading_fn,
    insert_image_fn,
    fallback_table_fn,
    zoom_percent: int = 100,
    show_page_breaks: bool = False,
    page_stats_out: dict = None,
    cell_texts_out: list = None,
    on_table_rclick=None,
    justify_width_px: int = 0,
) -> list:
    """UdfDocument öğelerini renk, stil kalıtımı, görsel tablo ve tahmini sayfa sonlarıyla çizer."""
    toc_entries = []
    tbl_counter = 0
    run_tag_cache = {}
    para_tag_cache = {}
    font_cache = {}
    img_by_id = {u.image_id: u for u in (getattr(doc, "images", ()) or ())}

    pf = getattr(doc, "page_format", None)
    zoom_factor = max(0.5, float(zoom_percent or 100) / 100.0)
    pt_to_px = _resolve_pt_to_px(tb, zoom_percent)
    page_w_px = int(round((pf.body_width_px if pf else 600) * zoom_factor))
    avail_w_pt = max(
        180.0,
        float(pf.page_width_pt - pf.left_margin_pt - pf.right_margin_pt) if pf is not None else 453.54,
    )
    cum_pt = 0.0
    page_num = 1
    banner_pages = []
    prev_section = "body"
    tb.mark_set("udf_page_1", "1.0")
    tb.mark_gravity("udf_page_1", tk.LEFT)

    for elem in doc.elements:
        if isinstance(elem, UdfParagraph):
            if elem.section != prev_section and elem.plain_text.strip():
                sec_lbl = "— Üst Bilgi —" if elem.section == "header" else ("— Alt Bilgi —" if elem.section == "footer" else "")
                if sec_lbl:
                    tb.insert("end", f"{sec_lbl}\n", "section_badge")
                prev_section = elem.section
            p_tag = _get_or_create_para_tag(tb, para_tag_cache, elem, pt_to_px=pt_to_px)
            runs = list(elem.runs or ())
            first_run = runs[0] if runs else None
            first_img_id = str(getattr(first_run, "image_id", "") or "") if first_run is not None else ""
            has_text_after_lead = any(
                not getattr(r, "image_id", "") and str(getattr(r, "text", "") or "").strip()
                for r in runs[1:]
            )
            lead_uimg = img_by_id.get(first_img_id) if (first_img_id and first_img_id in img_by_id) else None
            split_after_lead_img = bool(
                show_page_breaks
                and elem.section == "body"
                and lead_uimg is not None
                and float(getattr(lead_uimg, "width_pt", 0.0) or 0.0) >= avail_w_pt * 0.65
                and has_text_after_lead
            )

            text_h_pt = _estimate_para_text_height_pt(elem, avail_w_pt, base_font_pt=float(font_size or 11))
            usable_h = _usable_page_height_pt(pf, page_num)

            if split_after_lead_img:
                lead_img_h = _estimate_image_height_pt(lead_uimg, avail_w_pt)
                if cum_pt > 0.0 and cum_pt + lead_img_h > usable_h + 48.0:
                    page_num += 1
                    _insert_page_break_banner(tb, page_num, palette)
                    banner_pages.append(page_num)
                    cum_pt = 0.0
                    usable_h = _usable_page_height_pt(pf, page_num)
                insert_image_fn(
                    tb, lead_uimg, palette, max_img_w,
                    photo_refs, image_marks, on_image_dblclick, on_image_rclick,
                    zoom_percent=zoom_percent,
                )
                cum_pt += lead_img_h
                strip_next_lead_ws = False
                if cum_pt + text_h_pt > usable_h:
                    tb.insert("end", "\n", (p_tag,))
                    page_num += 1
                    _insert_page_break_banner(tb, page_num, palette)
                    banner_pages.append(page_num)
                    cum_pt = 0.0
                    strip_next_lead_ws = True
                para_start = tb.index("end-1c")
                if elem.section == "body" and is_heading_fn(elem):
                    mark_name = f"udf_toc_{len(toc_entries)}"
                    tb.mark_set(mark_name, para_start)
                    tb.mark_gravity(mark_name, tk.LEFT)
                    label = elem.plain_text.strip()
                    toc_entries.append((label if len(label) <= 44 else label[:41] + "...", mark_name, "heading"))
                tail_runs = list(runs[1:])
                can_justify_tail = (
                    elem.alignment == "justify"
                    and elem.section == "body"
                    and int(justify_width_px or 0) >= 180
                    and not any(getattr(r, "image_id", "") for r in tail_runs)
                )
                if can_justify_tail:
                    l_px = max(0, int(round(float(getattr(elem, "left_indent_pt", 0.0) or 0.0) * pt_to_px)))
                    r_px = max(0, int(round(float(getattr(elem, "right_indent_pt", 0.0) or 0.0) * pt_to_px)))
                    f_px = int(round(float(getattr(elem, "first_line_indent_pt", 0.0) or 0.0) * pt_to_px))
                    h_px = max(0, int(round(float(getattr(elem, "hanging_pt", 0.0) or 0.0) * pt_to_px)))
                    eff_avail = max(120, int(justify_width_px) - l_px - r_px)
                    first_off = 0 if strip_next_lead_ws else max(0, f_px - h_px)
                    tail_pairs = justify_paragraph_runs(
                        tb, tail_runs, font_size, eff_avail, font_cache=font_cache, first_line_indent_px=first_off
                    )
                else:
                    tail_pairs = [(str(r.text or ""), r) for r in tail_runs]
                for r_txt, run in tail_pairs:
                    if getattr(run, "image_id", "") and run.image_id in img_by_id:
                        r_img = img_by_id[run.image_id]
                        insert_image_fn(
                            tb, r_img, palette, max_img_w,
                            photo_refs, image_marks, on_image_dblclick, on_image_rclick,
                            zoom_percent=zoom_percent,
                        )
                        cum_pt += _estimate_image_height_pt(r_img, avail_w_pt)
                        continue
                    if strip_next_lead_ws:
                        stripped = r_txt.lstrip(" \t")
                        if stripped:
                            r_txt = stripped
                            strip_next_lead_ws = False
                        else:
                            continue
                    r_tag = _get_or_create_run_tag(tb, run_tag_cache, run, font_size, theme_key, palette)
                    tb.insert("end", r_txt, (p_tag, r_tag))
                tb.insert("end", "\n", (p_tag,))
                cum_pt += text_h_pt
                continue

            if show_page_breaks and elem.section == "body":
                est_img_pt = sum(
                    _estimate_image_height_pt(img_by_id[r.image_id], avail_w_pt)
                    for r in runs
                    if getattr(r, "image_id", "") and r.image_id in img_by_id
                )
                if cum_pt > 0.0 and cum_pt + text_h_pt + est_img_pt > usable_h:
                    page_num += 1
                    _insert_page_break_banner(tb, page_num, palette)
                    banner_pages.append(page_num)
                    cum_pt = 0.0
                cum_pt += text_h_pt + est_img_pt

            para_start = tb.index("end-1c")
            if elem.section == "body" and is_heading_fn(elem):
                mark_name = f"udf_toc_{len(toc_entries)}"
                tb.mark_set(mark_name, para_start)
                tb.mark_gravity(mark_name, tk.LEFT)
                label = elem.plain_text.strip()
                toc_entries.append((label if len(label) <= 44 else label[:41] + "...", mark_name, "heading"))
            can_justify = (
                elem.alignment == "justify"
                and elem.section == "body"
                and int(justify_width_px or 0) >= 180
                and not any(getattr(r, "image_id", "") for r in runs)
            )
            if can_justify:
                l_px = max(0, int(round(float(getattr(elem, "left_indent_pt", 0.0) or 0.0) * pt_to_px)))
                r_px = max(0, int(round(float(getattr(elem, "right_indent_pt", 0.0) or 0.0) * pt_to_px)))
                f_px = int(round(float(getattr(elem, "first_line_indent_pt", 0.0) or 0.0) * pt_to_px))
                h_px = max(0, int(round(float(getattr(elem, "hanging_pt", 0.0) or 0.0) * pt_to_px)))
                eff_avail = max(120, int(justify_width_px) - l_px - r_px)
                first_off = max(0, f_px - h_px)
                run_pairs = justify_paragraph_runs(
                    tb, runs, font_size, eff_avail, font_cache=font_cache, first_line_indent_px=first_off
                )
            else:
                run_pairs = [(str(getattr(r, "text", "") or ""), r) for r in runs]
            for r_txt, run in run_pairs:
                if getattr(run, "image_id", "") and run.image_id in img_by_id:
                    insert_image_fn(
                        tb, img_by_id[run.image_id], palette, max_img_w,
                        photo_refs, image_marks, on_image_dblclick, on_image_rclick,
                        zoom_percent=zoom_percent,
                    )
                    continue
                r_tag = _get_or_create_run_tag(tb, run_tag_cache, run, font_size, theme_key, palette)
                tb.insert("end", r_txt, (p_tag, r_tag))
            tb.insert("end", "\n", (p_tag,))
        elif isinstance(elem, UdfTable):
            tbl_counter += 1
            if show_page_breaks:
                est_t_pt = max(1, len(elem.rows)) * (max(9.0, float(font_size or 11)) * 1.55) + 14.0
                if cum_pt > 0.0 and cum_pt + est_t_pt > _usable_page_height_pt(pf, page_num):
                    page_num += 1
                    _insert_page_break_banner(tb, page_num, palette)
                    banner_pages.append(page_num)
                    cum_pt = 0.0
                cum_pt += est_t_pt
            mark_name = f"udf_toc_{len(toc_entries)}"
            tb.mark_set(mark_name, tb.index("end-1c"))
            tb.mark_gravity(mark_name, tk.LEFT)
            toc_entries.append((f"▦ Tablo {tbl_counter}", mark_name, "table"))
            drawn = render_udf_visual_table(
                tb, elem, font_size, theme_key, palette,
                cell_texts_out=cell_texts_out, target_width_px=min(page_w_px, max(400, int(round(680 * zoom_factor)))),
                table_index=tbl_counter, on_table_rclick=on_table_rclick,
            )
            if not drawn:
                fallback_table_fn(tb, elem)

    if show_page_breaks and banner_pages:
        for p_num in banner_pages:
            pb_tag = f"udf_pb_{p_num}"
            rng = tb.tag_ranges(pb_tag)
            if len(rng) >= 2:
                tb.delete(rng[0], rng[1])
                tb.insert(
                    rng[0],
                    f"\n───────────────  Sayfa {p_num} / {page_num}  ───────────────\n",
                    ("udf_page_break", pb_tag),
                )

    if isinstance(page_stats_out, dict):
        page_stats_out["page_count"] = page_num
    return toc_entries


def run_udf_combined_search(dlg, q: str, find_fn) -> None:
    """Ana metin ve görsel tablo hücrelerinde birlikte arama yapıp aktif eşleşmeyi ve sayacı günceller."""
    tb = dlg.doc_text
    tb.tag_remove("search_match", "1.0", "end")
    tb.tag_remove("search_active", "1.0", "end")
    dlg._search_matches = []
    dlg._cell_search_hits = []
    dlg._search_idx = -1
    if not q:
        dlg.search_count_lbl.configure(text="")
        return
    kw = dict(
        case_sensitive=dlg.search_case_sensitive,
        whole_word=dlg.search_whole_word,
        use_regex=dlg.search_use_regex,
        turkish_insensitive=dlg.search_turkish_insensitive,
    )
    content = tb.get("1.0", "end-1c")
    hits, err = find_matches_ignoring_spacers(content, q, find_fn, **kw)
    if err:
        dlg.search_count_lbl.configure(text="Hata")
        dlg.status_lbl.configure(text=f"⚠️ Geçersiz Regex: {err}")
        return
    line_starts = [0]
    idx = content.find("\n")
    while idx != -1:
        line_starts.append(idx + 1)
        idx = content.find("\n", idx + 1)
    for s_off, e_off, _txt in hits:
        s_ln = bisect.bisect_right(line_starts, s_off) - 1
        e_ln = bisect.bisect_right(line_starts, e_off) - 1
        s_pos = f"{s_ln + 1}.{s_off - line_starts[s_ln]}"
        e_pos = f"{e_ln + 1}.{e_off - line_starts[e_ln]}"
        tb.tag_add("search_match", s_pos, e_pos)
        dlg._search_matches.append((s_pos, e_pos))
    dlg._cell_search_hits = search_in_table_cells(dlg._table_cell_texts, q, find_fn, **kw)
    total_cnt = len(dlg._search_matches) + len(dlg._cell_search_hits)
    if dlg._search_matches:
        dlg._search_idx = 0
        dlg._highlight_current_match()
        if dlg._cell_search_hits:
            dlg.search_count_lbl.configure(text=f"1/{total_cnt}")
    elif dlg._cell_search_hits:
        c_tb, c_s, c_e = dlg._cell_search_hits[0]
        c_tb.tag_add("search_active", c_s, c_e)
        try:
            tb.see(c_tb.master.master)
        except tk.TclError:
            pass
        dlg.search_count_lbl.configure(text=f"1/{total_cnt}")
    else:
        dlg.search_count_lbl.configure(text="0/0")
    dlg.status_lbl.configure(text=dlg._base_status_text)
