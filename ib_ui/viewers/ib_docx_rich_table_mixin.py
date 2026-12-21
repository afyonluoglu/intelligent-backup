"""DOCX zengin okuyucu için tek sütunlu kutu, çok sütunlu grid ve iç içe tablo çizim Mixin'i."""

from typing import Any, List, Optional, Tuple

from ib_core.ib_docx_rich_models import DocxRichParagraph, DocxRichRun, DocxRichTable
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_border_helpers import (
    PAPER_BORDER_FG,
    TABLE_BORDER_THICKNESS_PX,
    TABLE_SIDE_BORDER_THICKNESS_PX,
)
from ib_ui.viewers.ib_docx_pagination import emit_docx_page_break, maybe_emit_unit_page_break
from ib_ui.viewers.ib_docx_table_grid import MAX_RICH_GRID_ROWS, build_visual_table_chunk
VISUAL_TABLE_CHUNK_ROWS = 12
from ib_ui.viewers.ib_docx_table_ops import (
    compute_aligned_row_tabstops,
    compute_table_column_widths,
)
from ib_ui.viewers.ib_docx_theme_mixin import get_docx_theme_palette


def _flatten_nested_table_inline_text(tbl: DocxRichTable) -> str:
    """Çok sütunlu tablo hücresi içindeki alt tabloyu tek satırlık okunabilir özet metne düzleştirir."""
    row_strs: List[str] = []
    for row in (getattr(tbl, "rows", ()) or ()):
        cell_strs: List[str] = []
        for cell in row:
            parts: List[str] = []
            cell_blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
            for blk in cell_blocks:
                if isinstance(blk, DocxRichTable):
                    sub_txt = _flatten_nested_table_inline_text(blk)
                    if sub_txt:
                        parts.append(sub_txt)
                else:
                    txt = (getattr(blk, "plain_text", "") or "").strip()
                    if txt:
                        parts.append(txt)
            cell_strs.append(" ".join(parts).strip())
        joined = " │ ".join(c for c in cell_strs if c)
        if joined:
            row_strs.append(joined)
    return "[ " + " ; ".join(row_strs) + " ]" if row_strs else ""


class DocxRichTableMixin:
    """DocxRichRenderer için tek sütunlu, çok sütunlu ve iç içe tablo çizimi sağlar."""

    def _render_table(
        self,
        tbl: DocxRichTable,
        elem_idx: int,
        nest_depth: int = 0,
        extra_pad: int = 0,
        unit_prefix: str = "",
    ) -> None:
        """Tabloyu tek sütunlu renkli kutu, çok sütunlu düzenli grid veya iç içe tablo olarak çizer."""
        t_start = self.tb.index("end-1c")
        mark_name = f"toc_tbl_{tbl.table_index}_{elem_idx}"
        self.tb.mark_set(mark_name, t_start)
        self.tb.mark_gravity(mark_name, "left")
        self._toc_entries.append((f"▦ Tablo {tbl.table_index}", 2, mark_name))
        self._page_state["just_broke"] = False

        pal = get_docx_theme_palette(self._theme_key)
        max_cols = max((len(r) for r in tbl.rows), default=1)
        rule_pad = max(0, int(extra_pad))
        box_pad = (10 if self._compact else 24) + rule_pad
        tbl_idx_tag = f"docx_tbl_idx_{tbl.table_index}"
        avail_w = max(280, self._border_mgr.calc_rule_width(rule_pad, rule_pad))
        use_visual_1col = False
        if max_cols == 1 and not self._compact and len(tbl.rows) <= MAX_RICH_GRID_ROWS:
            has_nested = any(isinstance(b, DocxRichTable) for r in tbl.rows for c in r for b in (getattr(c, "blocks", None) or ()))
            fc, lc = tbl.rows[0][0], tbl.rows[-1][0]
            top_c = fc.border_top_hex or tbl.border_top_hex
            bot_c = lc.border_bottom_hex or tbl.border_bottom_hex
            left_c = fc.border_left_hex or tbl.border_left_hex
            right_c = fc.border_right_hex or tbl.border_right_hex
            has_asymmetric_bdr = (top_c != bot_c) or (left_c != right_c)
            dxa_cols = list(getattr(tbl, "col_widths_dxa", ()) or ())
            raw_1col_px = int(round((sum(dxa_cols) / 15.0) * self._zoom_scale)) if (len(dxa_cols) == 1 and sum(dxa_cols) > 0) else 0
            tbl_align = str(getattr(tbl, "align", "left") or "left").strip().lower()
            use_visual_1col = (not has_nested and not has_asymmetric_bdr and (tbl_align in ("center", "right") or (0 < raw_1col_px < avail_w - 24)))
        if max_cols == 1 and not use_visual_1col:
            first_cell = tbl.rows[0][0]
            last_cell = tbl.rows[-1][0]
            has_exp = bool(tbl.has_explicit_borders or any(r[0].has_explicit_borders for r in tbl.rows))
            top_clr = first_cell.border_top_hex or tbl.border_top_hex or ("" if has_exp else (tbl.border_hex or PAPER_BORDER_FG))
            top_px = self._scaled_border_px(first_cell.border_top_px or tbl.border_top_px, TABLE_BORDER_THICKNESS_PX)
            bot_clr = last_cell.border_bottom_hex or tbl.border_bottom_hex or ("" if has_exp else (tbl.border_hex or PAPER_BORDER_FG))
            bot_px = self._scaled_border_px(last_cell.border_bottom_px or tbl.border_bottom_px, TABLE_BORDER_THICKNESS_PX)
            if top_clr:
                self._insert_rule_line(top_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=4, sp3=0, thickness_px=top_px, align="bottom")
            for r_idx, row_cells in enumerate(tbl.rows):
                cell = row_cells[0]
                c_bg = cell.bg_hex or tbl.bg_hex or pal["tbl_alt_bg"]
                if r_idx > 0:
                    mid_clr = cell.border_top_hex or tbl.border_inside_h_hex or ("" if has_exp else (cell.border_hex or tbl.border_hex or PAPER_BORDER_FG))
                    mid_px = self._scaled_border_px(cell.border_top_px or tbl.border_inside_h_px, TABLE_BORDER_THICKNESS_PX)
                    if mid_clr:
                        self._insert_rule_line(mid_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=0, sp3=0, thickness_px=mid_px, align="center")
                left_clr = cell.border_left_hex or tbl.border_left_hex
                right_clr = cell.border_right_hex or tbl.border_right_hex
                left_px = self._scaled_border_px(cell.border_left_px or tbl.border_left_px, TABLE_SIDE_BORDER_THICKNESS_PX)
                right_px = self._scaled_border_px(cell.border_right_px or tbl.border_right_px, TABLE_SIDE_BORDER_THICKNESS_PX)
                side_mark = self._border_mgr.begin_side_border_span() if (left_clr or right_clr) else ""
                cell_blocks = getattr(cell, "blocks", None) or cell.paragraphs
                if not cell_blocks:
                    self._render_paragraph(DocxRichParagraph(), elem_idx, box_bg=c_bg, extra_left=box_pad, extra_right=box_pad, record_toc=False, allow_page_breaks=False)
                for b_idx, blk in enumerate(cell_blocks):
                    if isinstance(blk, DocxRichTable):
                        if side_mark:
                            self._border_mgr.end_side_border_span(side_mark, left_hex=left_clr, right_hex=right_clr, left_px=left_px, right_px=right_px)
                        if nest_depth < 6:
                            self._render_table(
                                blk,
                                elem_idx,
                                nest_depth=nest_depth + 1,
                                extra_pad=box_pad,
                                unit_prefix=f"{unit_prefix}t{blk.table_index}_",
                            )
                        side_mark = self._border_mgr.begin_side_border_span() if (left_clr or right_clr) else ""
                    elif isinstance(blk, DocxRichParagraph):
                        u_key = (f"{unit_prefix}tc_p", elem_idx - 1, r_idx, b_idx)
                        if u_key in (self._page_state.get("planned_breaks") or {}):
                            if side_mark:
                                self._border_mgr.end_side_border_span(side_mark, left_hex=left_clr, right_hex=right_clr, left_px=left_px, right_px=right_px)
                            maybe_emit_unit_page_break(self.tb, self._page_state, u_key, self._compact)
                            side_mark = self._border_mgr.begin_side_border_span() if (left_clr or right_clr) else ""
                        self._render_paragraph(blk, elem_idx, box_bg=c_bg, extra_left=box_pad, extra_right=box_pad, record_toc=False, allow_page_breaks=True)
                if side_mark:
                    self._border_mgr.end_side_border_span(side_mark, left_hex=left_clr, right_hex=right_clr, left_px=left_px, right_px=right_px)
            if bot_clr:
                self._insert_rule_line(bot_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=0, sp3=4, thickness_px=bot_px, align="top")
            self.tb.tag_add("docx_scope_table", t_start, "end-1c")
            self.tb.tag_add(tbl_idx_tag, t_start, "end-1c")
            return

        # Çok sütunlu tablolar: zengin görsel ızgara (<= MAX_RICH_GRID_ROWS) veya hafif tabstop metin modu
        base_left = max(8, box_pad - 2)
        col_widths = compute_table_column_widths(tbl, avail_px=avail_w, zoom_scale=self._zoom_scale)

        if not self._compact and len(tbl.rows) <= MAX_RICH_GRID_ROWS:
            chunks: List[Tuple[Optional[Tuple[str, bool, Any]], List[int]]] = []
            cur_rows: List[int] = []
            pending_brk: Optional[Tuple[str, bool, Any]] = None
            for r_idx, row_cells in enumerate(tbl.rows):
                u_key = (f"{unit_prefix}tr", elem_idx - 1, r_idx, -1)
                row_planned = u_key in (self._page_state.get("planned_breaks") or {})
                row_exact_brk = self._page_state.get("mode") == "exact" and any(
                    cp.page_break_before or any(r.is_page_break for r in cp.runs)
                    for cell in row_cells
                    for cp in cell.paragraphs
                )
                if (row_planned or row_exact_brk or len(cur_rows) >= VISUAL_TABLE_CHUNK_ROWS) and cur_rows:
                    chunks.append((pending_brk, cur_rows))
                    cur_rows = []
                    pending_brk = ("planned", True, u_key) if row_planned else (("exact", False, None) if row_exact_brk else None)
                elif (row_planned or row_exact_brk) and not cur_rows and not chunks:
                    pending_brk = ("planned", True, u_key) if row_planned else ("exact", False, None)
                cur_rows.append(r_idx)
            if cur_rows:
                chunks.append((pending_brk, cur_rows))

            tbl_align = str(getattr(tbl, "align", "left") or "left").strip().lower()
            if tbl_align not in ("left", "center", "right"):
                tbl_align = "left"
            grid_avail_w = min(avail_w, max(120, sum(col_widths))) if getattr(tbl, "col_widths_dxa", None) else avail_w
            for c_idx, (brk_info, r_indices) in enumerate(chunks):
                if brk_info is not None:
                    b_kind, _is_p, b_key = brk_info
                    if b_kind == "planned":
                        maybe_emit_unit_page_break(self.tb, self._page_state, b_key, self._compact)
                    else:
                        emit_docx_page_break(self.tb, self._page_state, self._compact)
                is_cont = c_idx > 0 and brk_info is None
                next_is_cont = (c_idx + 1) < len(chunks) and chunks[c_idx + 1][0] is None
                margin_tag = self._get_para_tag(tbl_align, rule_pad, rule_pad, rule_pad, 0 if is_cont else 4, 0 if next_is_cont else 4, "")
                grid_frame, entry = build_visual_table_chunk(
                    self, tbl, r_indices, col_widths, grid_avail_w, rule_pad, pal, suppress_top_border=is_cont
                )
                w_start = self.tb.index("end-1c")
                self.tb.window_create("end", window=grid_frame, align="top")
                self.tb.insert("end", "\n")
                self.tb.tag_add(margin_tag, w_start, "end-1c")
                self._grid_entries.append(entry)
                for r_idx in r_indices:
                    self._emit_multicolumn_row(tbl, tbl.rows[r_idx], r_idx, col_widths, base_left, box_pad, pal, shadow=True)
            self.tb.tag_add("docx_scope_table", t_start, "end-1c")
            self.tb.tag_add(tbl_idx_tag, t_start, "end-1c")
            safe_after(self.owner, 25, self._sync_table_grids)
            return

        has_exp = bool(tbl.has_explicit_borders)
        top_clr = tbl.border_top_hex or ("" if has_exp else (tbl.border_hex or PAPER_BORDER_FG))
        mid_clr = tbl.border_inside_h_hex or ("" if has_exp else pal["tbl_border"])
        bot_clr = tbl.border_bottom_hex or ("" if has_exp else pal["tbl_border"])
        top_px = self._scaled_border_px(tbl.border_top_px, TABLE_BORDER_THICKNESS_PX)
        mid_px = self._scaled_border_px(tbl.border_inside_h_px, TABLE_BORDER_THICKNESS_PX)
        bot_px = self._scaled_border_px(tbl.border_bottom_px, TABLE_BORDER_THICKNESS_PX)
        left_px = self._scaled_border_px(tbl.border_left_px, TABLE_SIDE_BORDER_THICKNESS_PX)
        right_px = self._scaled_border_px(tbl.border_right_px, TABLE_SIDE_BORDER_THICKNESS_PX)
        if top_clr:
            self._insert_rule_line(top_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=4, sp3=0, thickness_px=top_px, align="bottom")
        side_mark = self._border_mgr.begin_side_border_span() if (tbl.border_left_hex or tbl.border_right_hex) else ""
        row_total = len(tbl.rows)
        for r_idx, row_cells in enumerate(tbl.rows):
            u_key = (f"{unit_prefix}tr", elem_idx - 1, r_idx, -1)
            row_planned = u_key in (self._page_state.get("planned_breaks") or {})
            row_exact_brk = self._page_state.get("mode") == "exact" and any(
                cp.page_break_before or any(r.is_page_break for r in cp.runs)
                for cell in row_cells
                for cp in cell.paragraphs
            )
            if row_planned or row_exact_brk:
                if side_mark:
                    self._border_mgr.end_side_border_span(side_mark, left_hex=tbl.border_left_hex, right_hex=tbl.border_right_hex, left_px=left_px, right_px=right_px)
                if row_planned:
                    maybe_emit_unit_page_break(self.tb, self._page_state, u_key, self._compact)
                else:
                    emit_docx_page_break(self.tb, self._page_state, self._compact)
                side_mark = self._border_mgr.begin_side_border_span() if (tbl.border_left_hex or tbl.border_right_hex) else ""
            self._emit_multicolumn_row(tbl, row_cells, r_idx, col_widths, base_left, box_pad, pal, shadow=False)
            if r_idx < row_total - 1:
                if mid_clr:
                    self._insert_rule_line(mid_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=0, sp3=0, thickness_px=mid_px, align="center")
            elif bot_clr:
                self._insert_rule_line(bot_clr, lmargin=rule_pad, rmargin=rule_pad, sp1=0, sp3=4, thickness_px=bot_px, align="top")
        if side_mark:
            self._border_mgr.end_side_border_span(side_mark, left_hex=tbl.border_left_hex, right_hex=tbl.border_right_hex, left_px=left_px, right_px=right_px)
        if not bot_clr:
            self.tb.insert("end", "\n")
        self.tb.tag_add("docx_scope_table", t_start, "end-1c")
        self.tb.tag_add(tbl_idx_tag, t_start, "end-1c")

    def _emit_multicolumn_row(
        self,
        tbl: DocxRichTable,
        row_cells,
        r_idx: int,
        col_widths: List[int],
        base_left: int,
        box_pad: int,
        pal: dict,
        shadow: bool = False,
    ) -> None:
        """Çok sütunlu tablonun tek bir satırını (veya elided arama gölgesini) Text üzerine yazar."""
        row_start = self.tb.index("end-1c")
        row_bg = row_cells[0].bg_hex or tbl.bg_hex or (pal["tbl_hdr_bg"] if r_idx == 0 else pal["paper_bg"])
        row_tabs, cell_aligns, aligned_mode = compute_aligned_row_tabstops(row_cells, col_widths, base_left_px=base_left)
        p_tag = self._get_para_tag("left", base_left, box_pad + 2, box_pad - 2, 3, 3, row_bg, tabs=row_tabs)
        col_cursor = 0
        for c_idx, cell in enumerate(row_cells):
            if c_idx == 0 and aligned_mode and cell_aligns[0] in ("center", "right"):
                self.tb.insert("end", "\t", p_tag)
            if c_idx > 0:
                sep_clr = "#94a3b8" if self._theme_key == "white" else pal["muted_fg"]
                if aligned_mode:
                    sep_run = DocxRichRun(text="\t│", color_hex=sep_clr)
                    self.tb.insert("end", "\t│", (p_tag, self._get_run_tag(sep_run, base_bg=row_bg)))
                    self.tb.insert("end", "\t", p_tag)
                else:
                    sep_run = DocxRichRun(text="\t│ ", color_hex=sep_clr)
                    self.tb.insert("end", "\t│ ", (p_tag, self._get_run_tag(sep_run, base_bg=row_bg)))
            c_bg = cell.bg_hex or row_bg
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            cell_w = sum(col_widths[col_cursor + i] for i in range(span) if (col_cursor + i) < len(col_widths)) or 120
            col_cursor += span
            cell_blocks = getattr(cell, "blocks", None) or cell.paragraphs
            for b_i, blk in enumerate(cell_blocks):
                if b_i > 0:
                    self.tb.insert("end", " ", p_tag)
                if isinstance(blk, DocxRichTable):
                    flat_txt = _flatten_nested_table_inline_text(blk)
                    if flat_txt:
                        fr = DocxRichRun(text=flat_txt, bold=(r_idx == 0))
                        self.tb.insert("end", flat_txt, (p_tag, self._get_run_tag(fr, base_bg=c_bg)))
                    continue
                cp = blk
                if cp.list_prefix:
                    pr = DocxRichRun(text=cp.list_prefix, bold=(r_idx == 0))
                    self.tb.insert("end", cp.list_prefix, (p_tag, self._get_run_tag(pr, base_bg=c_bg)))
                for r in cp.runs:
                    if getattr(r, "image_media_path", ""):
                        self._insert_cell_inline_image(
                            r.image_media_path,
                            target_w=int(getattr(r, "image_w_px", 0) or 0),
                            target_h=int(getattr(r, "image_h_px", 0) or 0),
                            max_box_w=max(48, cell_w - 16),
                            para_tag=p_tag,
                        )
                    if r.text:
                        cell_txt = r.text.replace("\r\n", " ").replace("\n", " ").replace("\t", " ")
                        rr = r if r_idx > 0 or r.bold else DocxRichRun(
                            text=cell_txt, bold=True, italic=r.italic, underline=r.underline,
                            strike=r.strike, color_hex=r.color_hex, highlight_hex=r.highlight_hex,
                            font_size_pt=r.font_size_pt, font_family=r.font_family,
                            hyperlink_url=r.hyperlink_url, vert_align=r.vert_align,
                            note_ref_kind=r.note_ref_kind, note_ref_id=r.note_ref_id,
                            rev_type=r.rev_type, rev_author=r.rev_author, rev_date=r.rev_date,
                        )
                        r_tag = self._get_run_tag(rr, base_bg=c_bg)
                        self.tb.insert("end", cell_txt, self._build_run_tags(p_tag, r_tag, rr))
        self.tb.insert("end", "\n", p_tag)
        if shadow:
            self.tb.tag_add("docx_tbl_shadow", row_start, "end-1c")
