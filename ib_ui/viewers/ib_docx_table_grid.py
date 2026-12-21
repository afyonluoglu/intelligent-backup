"""Word (.docx) okuyucu için gerçek çok satırlı, renkli ve kenarlıklı görsel tablo ızgarası (tk.Frame) oluşturucu."""

from __future__ import annotations

import io
import math
import tkinter as tk
import tkinter.font as tkfont
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_models import DocxRichParagraph, DocxRichRun, DocxRichTable
from ib_ui.viewers.ib_docx_border_helpers import PAPER_BORDER_FG, apply_grid_cell_borders, detect_uniform_grid_border, resolve_docx_font_family
from ib_ui.viewers.ib_docx_search_mixin import find_docx_text_matches
from ib_ui.viewers.ib_docx_table_ops import get_cell_alignment
from ib_ui.viewers.ib_docx_theme_mixin import adapt_docx_bg_for_theme, adapt_docx_fg_for_theme

MAX_RICH_GRID_ROWS = 120


def _entries_for_table(owner, entry: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aynı table_index değerine sahip tüm görsel tablo dilimlerini döndürür."""
    if not entry:
        return []
    t_idx = int(entry.get("table_index") or 0)
    if t_idx > 0:
        sibs = [e for e in (getattr(getattr(owner, "_rich_renderer", None), "_grid_entries", None) or ()) if int(e.get("table_index") or 0) == t_idx]
        if sibs:
            return sibs
    return [entry]


def clear_table_cell_selection(owner) -> None:
    """Görsel tablodaki aktif çoklu hücre seçim vurgusunu temizler."""
    if owner is None:
        return
    sel_state = getattr(owner, "_active_table_selection", None)
    if isinstance(sel_state, dict):
        for ent in _entries_for_table(owner, sel_state.get("entry")):
            for cell in ent.get("cells", ()):
                orig_bg = cell.get("orig_bg", "")
                for w in (cell.get("frame"), cell.get("widget")):
                    try:
                        if w is not None and w.winfo_exists() and orig_bg:
                            w.configure(bg=orig_bg)
                    except tk.TclError:
                        pass
    owner._active_table_selection = None
    if hasattr(owner, "_reapply_table_bookmarks_visual"):
        owner._reapply_table_bookmarks_visual()


def apply_table_cell_selection(owner, entry: Dict[str, Any], r1: int, c1: int, r2: int, c2: int) -> str:
    """Belirtilen satır ve sütun aralığındaki hücreleri vurgular ve TSV metnini döndürür."""
    if owner is None or not entry:
        return ""
    clear_table_cell_selection(owner)
    r_min, r_max = min(int(r1), int(r2)), max(int(r1), int(r2))
    c_min, c_max = min(int(c1), int(c2)), max(int(c1), int(c2))
    theme_key = str(getattr(owner, "_reading_theme", "white") or "white").lower()
    sel_bg = "#1d4ed8" if theme_key == "dark" else "#bfdbfe"

    rows_map: Dict[int, List[Tuple[int, str]]] = {}
    for ent in _entries_for_table(owner, entry):
        for cell in ent.get("cells", ()):
            cr = int(cell["row"])
            cs, ce = int(cell["col_start"]), int(cell["col_end"])
            if r_min <= cr <= r_max and not (ce < c_min or cs > c_max):
                for w in (cell.get("frame"), cell.get("widget")):
                    try:
                        if w is not None and w.winfo_exists():
                            w.configure(bg=sel_bg)
                    except tk.TclError:
                        pass
                rows_map.setdefault(cr, []).append((cs, str(cell.get("text") or "").replace("\n", " ").strip()))

    lines = []
    for r_k in sorted(rows_map.keys()):
        cols_sorted = [txt for _cs, txt in sorted(rows_map[r_k], key=lambda x: x[0])]
        lines.append("\t".join(cols_sorted))
    tsv_text = "\n".join(lines)
    owner._active_table_selection = {
        "entry": entry,
        "anchor": (int(r1), int(c1)),
        "range": (r_min, r_max, c_min, c_max),
        "text": tsv_text,
    }
    return tsv_text


def get_selected_table_text(owner) -> str:
    """Tablo içinde seçili hücre metnini (tekil tk.Text veya çoklu hücre TSV) döndürür."""
    if owner is None:
        return ""
    try:
        foc = owner.focus_get()
        if isinstance(foc, tk.Text) and getattr(foc, "_ib_cell_info", None) is not None:
            try:
                sub = foc.get("sel.first", "sel.last")
                if sub:
                    return sub
            except tk.TclError:
                pass
    except tk.TclError:
        pass
    sel_state = getattr(owner, "_active_table_selection", None)
    if isinstance(sel_state, dict):
        return str(sel_state.get("text") or "")
    return ""


def _resolve_cell_info_at(widget, x_root: int, y_root: int, entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Verilen ekran koordinatındaki hücre bilgisini aynı tablo dilimi içindeyse döndürür."""
    try:
        cur = widget.winfo_containing(x_root, y_root)
    except tk.TclError:
        return None
    t_idx = int(entry.get("table_index") or 0)
    for _ in range(4):
        if cur is None:
            break
        info = getattr(cur, "_ib_cell_info", None)
        cur_entry = getattr(cur, "_ib_grid_entry", None)
        if info is not None and (cur_entry is entry or (t_idx > 0 and isinstance(cur_entry, dict) and int(cur_entry.get("table_index") or 0) == t_idx)):
            return info
        cur = getattr(cur, "master", None)
    return None


def _bind_grid_interactions(
    widget,
    tb,
    owner,
    table_index: int,
    cell_info: Optional[Dict[str, Any]] = None,
    grid_entry: Optional[Dict[str, Any]] = None,
) -> None:
    """Tablo hücresi widget'larına belge kaydırma, Zoom, sağ tık ve çoklu hücre seçimini bağlar."""
    if widget is None or tb is None:
        return
    if cell_info is not None and grid_entry is not None:
        widget._ib_cell_info = cell_info
        widget._ib_grid_entry = grid_entry

    def _on_wheel(ev):
        delta = int(getattr(ev, "delta", 0) or 0)
        if delta:
            step = -1 if delta > 0 else 1
            try:
                tb.yview_scroll(step * max(1, abs(delta) // 120), "units")
            except tk.TclError:
                pass
        return "break"

    def _on_ctrl_wheel(ev):
        if owner is not None and hasattr(owner, "_on_ctrl_mousewheel"):
            return owner._on_ctrl_mousewheel(ev)
        return "break"

    def _on_right_click(ev):
        if owner is not None:
            owner._last_right_clicked_cell = (grid_entry, cell_info) if (grid_entry and cell_info) else None
            if hasattr(owner, "_show_table_context_menu"):
                owner._show_table_context_menu(ev, table_index)
                return "break"
        return None

    widget.bind("<MouseWheel>", _on_wheel, add="+")
    widget.bind("<Control-MouseWheel>", _on_ctrl_wheel, add="+")
    widget.bind("<Button-3>", _on_right_click, add="+")

    if cell_info is None or grid_entry is None or owner is None:
        return

    def _on_press(ev):
        try:
            tb.tag_remove("sel", "1.0", "end")
        except tk.TclError:
            pass
        is_shift = bool(getattr(ev, "state", 0) & 0x1)
        prev_sel = getattr(owner, "_active_table_selection", None)
        same_tbl = isinstance(prev_sel, dict) and (prev_sel.get("entry") is grid_entry or (table_index > 0 and int((prev_sel.get("entry") or {}).get("table_index") or 0) == table_index))
        if is_shift and same_tbl:
            ar, ac = prev_sel.get("anchor", (cell_info["row"], cell_info["col_start"]))
            apply_table_cell_selection(owner, grid_entry, ar, ac, cell_info["row"], cell_info["col_end"])
            return "break"
        owner._table_drag_anchor = (grid_entry, cell_info)
        if not cell_info.get("is_text"):
            apply_table_cell_selection(owner, grid_entry, cell_info["row"], cell_info["col_start"], cell_info["row"], cell_info["col_end"])
            try:
                widget.focus_set()
            except tk.TclError:
                pass
        else:
            clear_table_cell_selection(owner)
        return None

    def _on_motion(ev):
        try:
            tb_y = tb.winfo_rooty()
            tb_h = tb.winfo_height()
            if tb_h > 60:
                if ev.y_root > tb_y + tb_h - 28:
                    tb.yview_scroll(2, "units")
                elif ev.y_root < tb_y + 28:
                    tb.yview_scroll(-2, "units")
        except tk.TclError:
            pass
        anchor_pair = getattr(owner, "_table_drag_anchor", None)
        same_anchor_tbl = bool(anchor_pair) and (anchor_pair[0] is grid_entry or (table_index > 0 and int(anchor_pair[0].get("table_index") or 0) == table_index))
        if not same_anchor_tbl:
            return None
        start_cell = anchor_pair[1]
        hit_cell = _resolve_cell_info_at(widget, ev.x_root, ev.y_root, grid_entry)
        if hit_cell is None or hit_cell is start_cell:
            return None
        if start_cell.get("is_text") and start_cell.get("widget") is not None:
            try:
                start_cell["widget"].tag_remove("sel", "1.0", "end")
            except tk.TclError:
                pass
        c1 = start_cell["col_start"] if hit_cell["col_start"] >= start_cell["col_start"] else start_cell["col_end"]
        c2 = hit_cell["col_end"] if hit_cell["col_start"] >= start_cell["col_start"] else hit_cell["col_start"]
        apply_table_cell_selection(owner, grid_entry, start_cell["row"], c1, hit_cell["row"], c2)
        return "break"

    def _on_copy(_ev=None):
        if hasattr(owner, "copy_selected_text"):
            owner.copy_selected_text()
            return "break"
        return None

    def _on_select_all_cell(_ev=None):
        try:
            tb.tag_remove("sel", "1.0", "end")
        except tk.TclError:
            pass
        if cell_info.get("is_text") and cell_info.get("widget") is not None:
            try:
                clear_table_cell_selection(owner)
                cell_info["widget"].tag_add("sel", "1.0", "end-1c")
                cell_info["widget"].focus_set()
                return "break"
            except tk.TclError:
                pass
        apply_table_cell_selection(owner, grid_entry, cell_info["row"], cell_info["col_start"], cell_info["row"], cell_info["col_end"])
        return "break"

    widget.bind("<ButtonPress-1>", _on_press, add="+")
    widget.bind("<B1-Motion>", _on_motion, add="+")
    widget.bind("<Control-c>", _on_copy, add="+")
    widget.bind("<Control-C>", _on_copy, add="+")
    widget.bind("<Control-a>", _on_select_all_cell, add="+")
    widget.bind("<Control-A>", _on_select_all_cell, add="+")


def _get_text_line_height_px(cell_tb: tk.Text) -> int:
    """Hücre içi tk.Text yazı tipinin tek satır piksel yüksekliğini (linespace) döndürür."""
    try:
        fnt = tkfont.Font(font=cell_tb.cget("font"))
        return max(12, int(fnt.metrics("linespace") or 18))
    except (tk.TclError, TypeError, ValueError):
        return 18


def _compute_cell_text_height(cell_tb: tk.Text, fallback_lines: int = 1) -> int:
    """Hücre içi tk.Text bileşeninin güncel sütun genişliğinde sarılmış gerçek satır sayısını döndürür."""
    disp_val = 0
    try:
        disp = cell_tb.count("1.0", "end", "-displaylines")
        if isinstance(disp, tuple):
            disp = disp[0] if disp else 0
        disp_val = max(0, int(disp or 0))
    except (tk.TclError, TypeError, ValueError):
        pass
    y_px = 0
    try:
        yp = cell_tb.count("1.0", "end", "-ypixels")
        if isinstance(yp, tuple):
            yp = yp[0] if yp else 0
        y_px = max(0, int(yp or 0))
    except (tk.TclError, TypeError, ValueError):
        pass
    img_min_px = int(getattr(cell_tb, "_ib_img_min_px", 0) or 0)
    px_need = max(y_px, img_min_px + 6 if img_min_px > 0 else 0)
    px_lines = max(1, int(math.ceil(px_need / max(1, _get_text_line_height_px(cell_tb))))) if px_need > 0 else 0
    best = max(disp_val, px_lines)
    if best >= 1:
        return best
    return max(1, int(fallback_lines))


def _resolve_cell_run_font(renderer, run: DocxRichRun, default_bold: bool = False) -> Tuple[Any, ...]:
    """Hücre içi run için aktif zoom ölçekli Tkinter yazı tipi demetini oluşturur."""
    fam = resolve_docx_font_family(getattr(run, "font_family", "") or "", widget=renderer.tb)
    scale = (renderer._base_size / 11.0) * renderer._zoom_scale
    pt = float(getattr(run, "font_size_pt", 0.0) or 0.0)
    eff_sz = max(7, min(48, int(round(pt * scale)))) if pt > 0 else max(7, min(48, int(round(renderer._base_size * renderer._zoom_scale))))
    styles: List[str] = []
    if bool(getattr(run, "bold", False) or default_bold):
        styles.append("bold")
    if bool(getattr(run, "italic", False)):
        styles.append("italic")
    if bool(getattr(run, "underline", False) or getattr(run, "hyperlink_url", "")):
        styles.append("underline")
    if bool(getattr(run, "strike", False)):
        styles.append("overstrike")
    return (fam, eff_sz, " ".join(styles)) if styles else (fam, eff_sz)


def _is_simple_text_cell(cell_blocks: list) -> bool:
    """Hücrenin tek paragraflı, görselsiz, köprüsüz ve tek biçimli sade metin hücresi olup olmadığını döndürür."""
    if not cell_blocks:
        return True
    if len(cell_blocks) != 1 or not isinstance(cell_blocks[0], DocxRichParagraph):
        return False
    cp = cell_blocks[0]
    runs = [r for r in (cp.runs or ()) if r.text or r.image_media_path]
    if any(getattr(r, "image_media_path", "") or getattr(r, "hyperlink_url", "") or getattr(r, "highlight_hex", "") or getattr(r, "note_ref_kind", "") or getattr(r, "rev_type", "") for r in runs):
        return False
    if len(runs) <= 1:
        return True
    sig0 = (runs[0].bold, runs[0].italic, runs[0].underline, runs[0].strike, runs[0].color_hex, runs[0].font_size_pt, runs[0].font_family)
    return all((r.bold, r.italic, r.underline, r.strike, r.color_hex, r.font_size_pt, r.font_family) == sig0 for r in runs[1:])


def _insert_grid_cell_image(renderer, cell_tb: tk.Text, media_path: str, target_w: int, max_box_w: int) -> int:
    """Görsel tablo hücresinin içine orantılı küçültülmüş gömülü görsel yerleştirir ve yüksekliğini (px) döndürür."""
    if not renderer.docx_path or not media_path:
        return 0
    raw = read_docx_media_bytes(renderer.docx_path, media_path)
    if not raw:
        return 0
    try:
        with Image.open(io.BytesIO(raw)) as pil_img:
            pil_img = ImageOps.exif_transpose(pil_img)
            ow, oh = pil_img.size
            scale = (renderer._base_size / 11.0) * renderer._zoom_scale
            des_w = int(round(target_w * scale)) if target_w > 0 else int(round(ow * renderer._zoom_scale))
            max_w = max(36, int(max_box_w))
            final_w = min(max_w, max(18, des_w)) if des_w > 0 else min(max_w, max(18, ow))
            final_h = max(12, int(oh * (final_w / max(1, ow))))
            if final_w != ow or final_h != oh:
                resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                resized = pil_img.resize((final_w, final_h), resample)
            else:
                resized = pil_img.copy()
        if resized.mode not in ("RGB", "RGBA", "L", "1"):
            resized = resized.convert("RGBA")
        photo = ImageTk.PhotoImage(resized, master=cell_tb)
        renderer.photo_refs.append(photo)
        cell_tb.image_create("end", image=photo, align="center")
        return final_h
    except Exception:
        return 0


def _populate_rich_cell_text(
    renderer,
    cell_tb: tk.Text,
    cell_blocks: list,
    eff_bg: str,
    pal: Dict[str, str],
    cell_w: int,
    is_hdr: bool,
) -> int:
    """Zengin çoklu-run/paragraflı veya görselli hücreyi salt-okunur iç tk.Text içine yazar ve tahmini satır döndürür."""
    total_lines = 0
    tag_seq = 0
    img_total_px = 0
    line_px = _get_text_line_height_px(cell_tb)
    for b_idx, blk in enumerate(cell_blocks):
        if b_idx > 0:
            cell_tb.insert("end", "\n")
        if isinstance(blk, DocxRichTable):
            rows_txt = []
            for s_row in (blk.rows or ()):
                cells_txt = [" ".join((p.plain_text or "").strip() for p in (c.paragraphs or ())).strip() for c in s_row]
                joined = " │ ".join(ct for ct in cells_txt if ct)
                if joined:
                    rows_txt.append(joined)
            txt = "\n".join(rows_txt) or "[Alt Tablo]"
            cell_tb.insert("end", txt)
            total_lines += max(1, len(rows_txt))
            continue

        cp = blk
        align = str(getattr(cp, "align", "") or "left").lower()
        if align not in ("left", "center", "right"):
            align = "left"
        p_tag = f"cp_{b_idx}"
        cell_tb.tag_configure(p_tag, justify=align)
        p_start = cell_tb.index("end-1c")
        if cp.list_prefix:
            cell_tb.insert("end", cp.list_prefix, (p_tag,))
        line_chars = len(cp.list_prefix or "")
        para_img_h = 0
        for r in (cp.runs or ()):
            if getattr(r, "image_media_path", ""):
                drawn_h = _insert_grid_cell_image(renderer, cell_tb, r.image_media_path, int(getattr(r, "image_w_px", 0) or 0), max(36, cell_w - 16))
                if drawn_h > 0:
                    para_img_h = max(para_img_h, drawn_h)
                    img_total_px += drawn_h
            if r.text:
                line_chars += len(r.text)
                tag_seq += 1
                r_tag = f"cr_{tag_seq}"
                font_spec = _resolve_cell_run_font(renderer, r, default_bold=is_hdr)
                raw_fg = getattr(r, "color_hex", "") or ""
                fg = adapt_docx_fg_for_theme(raw_fg, renderer._theme_key, bg_hex=eff_bg) if raw_fg else adapt_docx_fg_for_theme(pal["paper_fg"], renderer._theme_key, bg_hex=eff_bg)
                cfg: Dict[str, Any] = {"font": font_spec, "foreground": fg}
                hl = getattr(r, "highlight_hex", "") or ""
                if hl:
                    cfg["background"] = adapt_docx_bg_for_theme(hl, renderer._theme_key) or hl
                cell_tb.tag_configure(r_tag, **cfg)
                cell_tb.insert("end", r.text, (p_tag, r_tag))
        cell_tb.tag_add(p_tag, p_start, "end-1c")
        if para_img_h > 0:
            total_lines += max(1, int(math.ceil((para_img_h + 6) / max(1, line_px))))
        if line_chars > 0 or para_img_h == 0:
            cpl = max(10, (cell_w - 16) // max(5, int(round(renderer._base_size * 0.58 * renderer._zoom_scale))))
            total_lines += max(1, int(math.ceil(max(1, line_chars) / cpl)))
    cell_tb._ib_img_min_px = img_total_px
    cell_tb.configure(height=max(1, total_lines), state="disabled")
    return max(1, total_lines)


def build_visual_table_chunk(
    renderer,
    tbl: DocxRichTable,
    row_indices: List[int],
    col_widths: List[int],
    avail_w: int,
    rule_pad: int,
    pal: Dict[str, str],
    suppress_top_border: bool = False,
) -> Tuple[tk.Frame, Dict[str, Any]]:
    """Çok sütunlu tablonun belirtilen satır dilimini gerçek sütunlu, renkli ve kenarlıklı tk.Frame ızgarası olarak oluşturur."""
    uniform_bdr = detect_uniform_grid_border(tbl, row_indices, renderer._zoom_scale, renderer._theme_key, pal)
    outer_bg = uniform_bdr[0] if (uniform_bdr is not None and uniform_bdr[1] > 0) else pal["paper_bg"]
    outer = tk.Frame(renderer.tb, bg=outer_bg, bd=0, highlightthickness=0, width=avail_w)
    total_w = max(1, sum(col_widths))
    for c_i, cw in enumerate(col_widths):
        outer.grid_columnconfigure(c_i, weight=0, minsize=max(24, int(cw)))

    labels_meta: List[Tuple[tk.Label, float, str]] = []
    text_widgets: List[Tuple[tk.Text, int]] = []
    cells_meta: List[Dict[str, Any]] = []
    default_fg = pal["paper_fg"]
    owner = renderer.owner
    has_hdr = bool(getattr(tbl, "has_header_row", False))
    dxa_cols = list(getattr(tbl, "col_widths_dxa", ()) or ())
    entry: Dict[str, Any] = {
        "frame": outer,
        "table_index": int(getattr(tbl, "table_index", 0) or 0),
        "rule_pad": rule_pad,
        "col_widths": list(col_widths),
        "dxa_cols": dxa_cols if len(dxa_cols) == len(col_widths) and sum(dxa_cols) > 0 else [],
        "zoom_scale": float(getattr(renderer, "_zoom_scale", 1.0) or 1.0),
        "fixed_width": int(avail_w) if (dxa_cols and len(dxa_cols) == len(col_widths)) else 0,
        "labels": labels_meta,
        "texts": text_widgets,
        "cells": cells_meta,
    }
    if owner is not None and not getattr(renderer.tb, "_ib_tbl_clear_bound", False):
        renderer.tb._ib_tbl_clear_bound = True
        renderer.tb.bind("<ButtonPress-1>", lambda _e, o=owner: (setattr(o, "_table_drag_anchor", None), clear_table_cell_selection(o)), add="+")

    prev_row_bottoms: Dict[int, str] = {}
    max_cols = max(1, len(col_widths))
    for local_r, r_idx in enumerate(row_indices):
        row_cells = tbl.rows[r_idx]
        col_cursor = 0
        prev_col_right = ""
        is_hdr = (r_idx == 0 and has_hdr) or (r_idx == 0 and not tbl.has_explicit_borders)
        for c_idx, cell in enumerate(row_cells):
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            col_start = col_cursor
            cell_w = sum(col_widths[col_cursor + i] for i in range(span) if (col_cursor + i) < len(col_widths)) or 120
            span_ratio = float(cell_w) / float(total_w)
            raw_bg = cell.bg_hex or tbl.bg_hex or (pal["tbl_hdr_bg"] if (r_idx == 0 and has_hdr) else pal["paper_bg"])
            eff_bg = adapt_docx_bg_for_theme(raw_bg, renderer._theme_key) or pal["paper_bg"]
            if uniform_bdr is not None:
                _uc, u_px, has_top, has_bot, has_left, has_right = uniform_bdr
                py_t = u_px if (local_r == 0 and has_top and not suppress_top_border) else 0
                py_b = u_px if (local_r < len(row_indices) - 1 or has_bot) else 0
                px_l = u_px if (col_start == 0 and has_left) else 0
                px_r = u_px if (col_start + span < max_cols or has_right) else 0
                grid_kw = {"row": local_r, "column": col_cursor, "columnspan": span, "sticky": "nsew", "padx": (px_l, px_r), "pady": (py_t, py_b)}
                content_frame = outer
            else:
                cell_frame = tk.Frame(outer, bg=eff_bg, bd=0, highlightthickness=0)
                cell_frame.grid(row=local_r, column=col_cursor, columnspan=span, sticky="nsew", padx=0, pady=0)
                prev_top_b = prev_row_bottoms.get(col_start, "")
                content_frame = apply_grid_cell_borders(
                    cell_frame, cell, tbl, local_r, col_start, eff_bg,
                    renderer._zoom_scale, renderer._theme_key, pal,
                    prev_row_bottom_hex=prev_top_b, prev_col_right_hex=prev_col_right,
                )
            for s_i in range(span):
                prev_row_bottoms[col_start + s_i] = str(getattr(cell, "border_bottom_hex", "") or "")
            prev_col_right = str(getattr(cell, "border_right_hex", "") or "")
            col_cursor += span

            cell_blocks = getattr(cell, "blocks", None) or cell.paragraphs
            align = get_cell_alignment(cell)
            if _is_simple_text_cell(cell_blocks):
                if cell_blocks:
                    cp = cell_blocks[0]
                    runs = [r for r in (cp.runs or ()) if r.text]
                    lead = runs[0] if runs else DocxRichRun()
                    txt = f"{cp.list_prefix}{''.join(r.text for r in runs)}".strip()
                else:
                    lead = DocxRichRun()
                    txt = ""
                font_spec = _resolve_cell_run_font(renderer, lead, default_bold=(r_idx == 0 and not tbl.has_explicit_borders))
                raw_fg = getattr(lead, "color_hex", "") or ""
                eff_fg = adapt_docx_fg_for_theme(raw_fg, renderer._theme_key, bg_hex=eff_bg) if raw_fg else adapt_docx_fg_for_theme(default_fg, renderer._theme_key, bg_hex=eff_bg)
                anchor = "e" if align == "right" else ("center" if align == "center" else "w")
                lbl = tk.Label(
                    content_frame,
                    text=txt or " ",
                    bg=eff_bg,
                    fg=eff_fg,
                    font=font_spec,
                    justify=align,
                    anchor=anchor,
                    wraplength=max(36, cell_w - 14),
                    padx=6,
                    pady=4,
                )
                lbl.grid(**grid_kw) if uniform_bdr is not None else lbl.pack(fill="both", expand=True)
                cell_info = {
                    "row": r_idx,
                    "col_start": col_start,
                    "col_end": col_start + span - 1,
                    "frame": lbl if uniform_bdr is not None else content_frame,
                    "widget": lbl,
                    "orig_bg": eff_bg,
                    "text": txt,
                    "is_text": False,
                }
                cells_meta.append(cell_info)
                _bind_grid_interactions(lbl, renderer.tb, owner, tbl.table_index, cell_info=cell_info, grid_entry=entry)
                labels_meta.append((lbl, span_ratio, eff_bg))
            else:
                sel_bg = pal.get("select_bg", "#bfdbfe")
                sel_fg = pal.get("select_fg", default_fg)
                base_eff_sz = max(7, min(48, int(round(renderer._base_size * renderer._zoom_scale))))
                cell_tb = tk.Text(
                    content_frame,
                    bg=eff_bg,
                    fg=adapt_docx_fg_for_theme(default_fg, renderer._theme_key, bg_hex=eff_bg),
                    font=("Segoe UI", base_eff_sz),
                    bd=0,
                    relief="flat",
                    highlightthickness=0,
                    wrap="word",
                    padx=6,
                    pady=4,
                    width=1,
                    height=1,
                    cursor="xterm",
                    exportselection=True,
                    selectbackground=sel_bg,
                    selectforeground=sel_fg,
                    inactiveselectbackground=sel_bg,
                )
                est_h = _populate_rich_cell_text(renderer, cell_tb, cell_blocks, eff_bg, pal, cell_w, is_hdr=(r_idx == 0 and not tbl.has_explicit_borders))
                cell_tb.tag_raise("sel")
                cell_tb.grid(**grid_kw) if uniform_bdr is not None else cell_tb.pack(fill="both", expand=True)
                cell_info = {
                    "row": r_idx,
                    "col_start": col_start,
                    "col_end": col_start + span - 1,
                    "frame": cell_tb if uniform_bdr is not None else content_frame,
                    "widget": cell_tb,
                    "orig_bg": eff_bg,
                    "text": cell_tb.get("1.0", "end-1c").strip(),
                    "is_text": True,
                }
                cells_meta.append(cell_info)
                _bind_grid_interactions(cell_tb, renderer.tb, owner, tbl.table_index, cell_info=cell_info, grid_entry=entry)
                text_widgets.append((cell_tb, est_h))
            if uniform_bdr is None:
                _bind_grid_interactions(content_frame, renderer.tb, owner, tbl.table_index, cell_info=cell_info, grid_entry=entry)

    _bind_grid_interactions(outer, renderer.tb, owner, tbl.table_index)
    return outer, entry


def _resolve_grid_col_widths(entry: Dict[str, Any], avail_w: int) -> List[int]:
    """Görsel tablo dilimi için aktif sayfa genişliğine göre kesin sütun piksel genişliklerini hesaplar."""
    col_widths = list(entry.get("col_widths") or ())
    dxa_cols = list(entry.get("dxa_cols") or ())
    if dxa_cols and sum(dxa_cols) > 0:
        z = max(0.5, min(3.0, float(entry.get("zoom_scale", 1.0) or 1.0)))
        raw_px = [max(24, int(round((cw / 15.0) * z))) for cw in dxa_cols]
        raw_total = sum(raw_px)
        limit_w = max(len(raw_px) * 24, int(avail_w))
        if raw_total <= limit_w:
            return raw_px
        ratio = limit_w / float(raw_total)
        scaled = [max(24, int(round(w * ratio))) for w in raw_px]
        diff = limit_w - sum(scaled)
        if diff != 0 and scaled:
            max_i = max(range(len(scaled)), key=lambda idx: scaled[idx])
            if scaled[max_i] + diff >= 24:
                scaled[max_i] += diff
        return scaled
    if not col_widths:
        return []
    cur_total = max(1, sum(col_widths))
    limit_w = max(len(col_widths) * 24, int(avail_w))
    ratio = limit_w / float(cur_total)
    scaled = [max(24, int(round(w * ratio))) for w in col_widths]
    diff = limit_w - sum(scaled)
    if diff != 0:
        max_i = max(range(len(scaled)), key=lambda idx: scaled[idx])
        if scaled[max_i] + diff >= 24:
            scaled[max_i] += diff
    return scaled


def sync_visual_table_grids(grid_entries: List[Dict[str, Any]], base_w: int) -> None:
    """Pencere/A4 genişliği değiştiğinde gömülü tablo ızgaralarının genişlik, wraplength ve satır yüksekliğini günceller."""
    if not grid_entries or base_w <= 0:
        return
    for entry in grid_entries:
        frame = entry.get("frame")
        try:
            if frame is None or not frame.winfo_exists():
                continue
            avail_w = max(240, int(base_w) - 2 * int(entry.get("rule_pad", 0) or 0))
            eff_cols = _resolve_grid_col_widths(entry, avail_w)
            for c_i, c_px in enumerate(eff_cols):
                frame.grid_columnconfigure(c_i, weight=0, minsize=c_px)
            eff_total = max(1, sum(eff_cols)) if eff_cols else avail_w
            frame.configure(width=eff_total)
            for lbl, ratio, _orig_bg in (entry.get("labels") or ()):
                if lbl.winfo_exists():
                    lbl.configure(wraplength=max(24, int(round(eff_total * ratio)) - 14))
            frame.update_idletasks()
            for cell_tb, est_h in (entry.get("texts") or ()):
                if cell_tb.winfo_exists():
                    h_lines = _compute_cell_text_height(cell_tb, fallback_lines=est_h)
                    if int(cell_tb.cget("height") or 1) != h_lines:
                        cell_tb.configure(height=h_lines)
        except tk.TclError:
            continue


def highlight_visual_table_search(
    grid_entries: List[Dict[str, Any]],
    query: str,
    *,
    case_sensitive: bool = False,
    whole_word: bool = False,
    use_regex: bool = False,
    turkish_insensitive: bool = False,
    match_bg: str = "#fde047",
    match_fg: str = "#111827",
) -> None:
    """Görsel tablo ızgarası hücreleri içindeki arama eşleşmelerini vurgular veya vurguları temizler."""
    q = str(query or "")
    has_query = bool(q.strip())
    for entry in (grid_entries or ()):
        for lbl, _ratio, orig_bg in (entry.get("labels") or ()):
            try:
                if not lbl.winfo_exists():
                    continue
                if not has_query:
                    lbl.configure(bg=orig_bg)
                    continue
                txt = str(lbl.cget("text") or "")
                matches, err = find_docx_text_matches(
                    txt, q,
                    case_sensitive=case_sensitive,
                    whole_word=whole_word,
                    use_regex=use_regex,
                    turkish_insensitive=turkish_insensitive,
                )
                lbl.configure(bg=match_bg if (not err and matches) else orig_bg)
            except tk.TclError:
                continue
        for cell_tb, _est in (entry.get("texts") or ()):
            try:
                if not cell_tb.winfo_exists():
                    continue
                cell_tb.tag_remove("cell_search_match", "1.0", "end")
                if not has_query:
                    continue
                raw = cell_tb.get("1.0", "end-1c")
                matches, err = find_docx_text_matches(
                    raw, q,
                    case_sensitive=case_sensitive,
                    whole_word=whole_word,
                    use_regex=use_regex,
                    turkish_insensitive=turkish_insensitive,
                )
                if err or not matches:
                    continue
                cell_tb.tag_configure("cell_search_match", background=match_bg, foreground=match_fg)
                cell_tb.tag_raise("cell_search_match")
                for s_off, e_off, _hit in matches:
                    cell_tb.tag_add("cell_search_match", f"1.0+{s_off}c", f"1.0+{e_off}c")
            except tk.TclError:
                continue
