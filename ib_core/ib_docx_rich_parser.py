"""Zengin biçimli Word (.docx) okuyucu için tema, stil, liste, tablo, renk ve yerinde görsel OOXML ayrıştırıcısı."""

import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET
import zipfile

from ib_core.ib_docx_parser import (
    DEFAULT_MAX_DOCX_BYTES,
    DocxMediaItem,
    DocxMetadata,
    OLE2_MAGIC,
    _detect_heading_level,
    _extract_media_items,
    _local_tag,
    _parse_metadata,
    _read_attr,
    _read_zip_member_limited,
    is_encrypted_ole_docx,
)
from ib_core.ib_docx_rich_models import (
    DocxRichAuxItem,
    DocxRichCell,
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichRun,
    DocxRichTable,
)
from ib_core.ib_docx_rich_styles import (
    _extract_border_hex,
    _extract_borders_spec_map,
    _extract_drawing_align,
    _extract_drawing_float_info,
    _extract_ppr_dict,
    _extract_rpr_dict,
    _extract_section_page_box_px,
    _extract_shd_hex,
    _format_list_counter,
    _parse_numbering_map,
    _parse_relationships,
    _parse_styles_map,
    _parse_theme_colors,
    _parse_theme_fonts,
)
from ib_core.ib_docx_table_styles import extract_table_align_and_grid, parse_tbl_look, resolve_table_cell_conditional_style

DEFAULT_RICH_MAX_DOCX_BYTES = max(DEFAULT_MAX_DOCX_BYTES, 100 * 1024 * 1024)
DEFAULT_RICH_MAX_XML_BYTES = 64 * 1024 * 1024
_SKIP_REV_TAGS = frozenset({"del", "delText", "moveFrom"})
_MAX_RICH_ELEMENTS = 12000


def _select_alternate_content_branch(ac_node, rels: Optional[Dict[str, Tuple[str, str]]] = None, inline_media_paths: Optional[set] = None):
    """<mc:AlternateContent> düğümünden ilk <mc:Choice> (yoksa <mc:Fallback>) dalını seçer ve atlanan yedek medyaları tüketilmiş işaretler."""
    choice = None
    fallback = None
    for child in ac_node:
        lt = _local_tag(child.tag)
        if lt == "Choice" and choice is None:
            choice = child
        elif lt == "Fallback" and fallback is None:
            fallback = child
    if choice is not None and fallback is not None and rels is not None and inline_media_paths is not None:
        for m_path, _iw, _ih in _extract_drawing_images(fallback, rels):
            inline_media_paths.add(m_path)
    return choice if choice is not None else fallback


def _extract_drawing_images(node, rels: Dict[str, Tuple[str, str]]) -> List[Tuple[str, int, int]]:
    """<w:drawing> veya <w:pict> içindeki tüm tekil görsel arşiv yollarını ve piksel boyutlarını çıkarır."""
    outer_w, outer_h = 0, 0
    for sub in node.iter():
        if _local_tag(sub.tag) == "extent":
            try:
                cx, cy = int(_read_attr(sub, "cx") or "0"), int(_read_attr(sub, "cy") or "0")
                if cx > 0 and cy > 0:
                    outer_w, outer_h = max(16, int(cx / 9525)), max(16, int(cy / 9525))
                    break
            except ValueError:
                pass
    results: List[Tuple[str, int, int]] = []
    seen: set = set()
    pic_nodes = [sub for sub in node.iter() if _local_tag(sub.tag) == "pic"]
    for pic in pic_nodes:
        rid, pw, ph = "", 0, 0
        for sub in pic.iter():
            lt = _local_tag(sub.tag)
            if lt == "ext" and not pw:
                try:
                    cx, cy = int(_read_attr(sub, "cx") or "0"), int(_read_attr(sub, "cy") or "0")
                    if cx > 0 and cy > 0:
                        pw, ph = max(16, int(cx / 9525)), max(16, int(cy / 9525))
                except ValueError:
                    pass
            elif lt == "blip" and not rid:
                rid = _read_attr(sub, "embed") or _read_attr(sub, "link")
        target = rels[rid][0] if rid and rid in rels else ""
        if target.startswith("word/media/") and target not in seen:
            seen.add(target)
            results.append((target, pw or outer_w, ph or outer_h))
    if not pic_nodes:
        for sub in node.iter():
            lt = _local_tag(sub.tag)
            rid = (_read_attr(sub, "embed") or _read_attr(sub, "link")) if lt == "blip" else ((_read_attr(sub, "id") or _read_attr(sub, "relid")) if lt == "imagedata" else "")
            target = rels[rid][0] if rid and rid in rels else ""
            if target.startswith("word/media/") and target not in seen:
                seen.add(target)
                results.append((target, outer_w, outer_h))
    return results


def _extract_drawing_info(node, rels: Dict[str, Tuple[str, str]]) -> Tuple[str, int, int]:
    """<w:drawing> veya <w:pict> içindeki ilk görsel arşiv yolunu ve piksel boyutlarını çıkarır."""
    imgs = _extract_drawing_images(node, rels)
    return imgs[0] if imgs else ("", 0, 0)


def _merge_run_style(base_rpr: dict, override_rpr: dict) -> dict:
    """Temel paragraf/stil rPr ayarlarıyla parça düzeyi rPr ayarlarını birleştirir."""
    merged = dict(base_rpr)
    merged.update(override_rpr)
    return merged


def _build_rich_run(
    text: str,
    rpr: dict,
    hyperlink_url: str = "",
    rev_info: Tuple[str, str, str] = ("", "", ""),
) -> DocxRichRun:
    """Birleştirilmiş rPr sözlüğünden ve revizyon bilgisinden DocxRichRun nesnesi kurar."""
    return DocxRichRun(
        text=text,
        bold=bool(rpr.get("bold", False)),
        italic=bool(rpr.get("italic", False)),
        underline=bool(rpr.get("underline", False)),
        strike=bool(rpr.get("strike", False)),
        color_hex=str(rpr.get("color_hex") or ""),
        highlight_hex=str(rpr.get("highlight_hex") or ""),
        font_size_pt=float(rpr.get("font_size_pt") or 0.0),
        font_family=str(rpr.get("font_family") or ""),
        hyperlink_url=hyperlink_url,
        vert_align=str(rpr.get("vert_align") or ""),
        rev_type=str(rev_info[0] or ""),
        rev_author=str(rev_info[1] or ""),
        rev_date=str(rev_info[2] or ""),
    )


def _parse_rich_paragraph(p_elem, ctx: dict, in_table: bool = False) -> DocxRichParagraph:
    """Tek bir <w:p> düğümünü stil mirası, renkli run'lar, liste öneki ve görsellerle ayrıştırır."""
    ppr_elem = None
    for child in p_elem:
        if _local_tag(child.tag) == "pPr":
            ppr_elem = child
            break

    raw_ppr = _extract_ppr_dict(ppr_elem, ctx["theme_colors"], theme_fonts=ctx.get("theme_fonts"))
    style_id = raw_ppr.get("style_id") or ""
    st_info = ctx["styles"].get(style_id) or (ctx["styles"].get("Normal", {}) if not style_id else {})
    eff_ppr = dict(ctx["defaults"]["ppr"])
    eff_ppr.update(st_info.get("ppr") or {})
    eff_ppr.update(raw_ppr)
    page_break_before = bool(eff_ppr.get("page_break_before", False))
    page_break_after = bool(raw_ppr.get("sect_page_break", False))

    base_rpr = dict(ctx["defaults"]["rpr"])
    if in_table and ctx.get("cell_base_rpr"):
        base_rpr.update(ctx["cell_base_rpr"])
    base_rpr.update(st_info.get("rpr") or {})
    # OOXML WordprocessingML (§17.3.1.29): <w:pPr>/<w:rPr> yalnızca paragraf işaretini (¶) biçimlendirir;
    # satırdaki <w:r> koşularına miras bırakılmaz (aksi halde son kelimenin rengi/fontu tüm satıra yayılır).

    list_prefix = ""
    list_level = int(eff_ppr.get("ilvl") or 0)
    indent_left = int(eff_ppr.get("indent_left_px") or 0)
    num_id = str(eff_ppr.get("num_id") or "")
    if num_id and num_id != "0" and num_id in ctx["numbering"]:
        lvl_cfg = ctx["numbering"][num_id].get(list_level) or ctx["numbering"][num_id].get(0) or {}
        ctr_key = (num_id, list_level)
        if ctr_key not in ctx["list_counters"]:
            ctx["list_counters"][ctr_key] = int(lvl_cfg.get("start") or 1)
        else:
            ctx["list_counters"][ctr_key] += 1
        list_prefix = _format_list_counter(lvl_cfg.get("fmt", "bullet"), ctx["list_counters"][ctr_key], list_level)
        if indent_left <= 0:
            indent_left = int(lvl_cfg.get("indent_px") or (18 + list_level * 18))

    runs: List[DocxRichRun] = []

    def _walk_runs(node, active_link: str = "", rev_info: Tuple[str, str, str] = ("", "", "")):
        for ch in node:
            lt = _local_tag(ch.tag)
            if lt in ("pPr", "p"):
                continue
            if lt in _SKIP_REV_TAGS:
                ctx["has_tracked"] = True
                if not ctx.get("include_revisions"):
                    continue
                if lt == "delText" and ch.text:
                    runs.append(_build_rich_run(ch.text, base_rpr, active_link, rev_info=rev_info))
                else:
                    d_rev = ("del", str(_read_attr(ch, "author") or "").strip(), str(_read_attr(ch, "date") or "").strip()[:10])
                    _walk_runs(ch, active_link, rev_info=d_rev)
                continue
            if lt in ("ins", "moveTo"):
                ctx["has_tracked"] = True
                i_rev = (
                    ("ins", str(_read_attr(ch, "author") or "").strip(), str(_read_attr(ch, "date") or "").strip()[:10])
                    if ctx.get("include_revisions")
                    else rev_info
                )
                _walk_runs(ch, active_link, rev_info=i_rev)
                continue
            if lt == "hyperlink":
                link_rid = _read_attr(ch, "id")
                link_url = ctx["rels"].get(link_rid, ("", ""))[0] if link_rid else ""
                _walk_runs(ch, link_url or active_link, rev_info=rev_info)
                continue
            if lt == "AlternateContent":
                branch = _select_alternate_content_branch(ch, rels=ctx["rels"], inline_media_paths=ctx["inline_media_paths"])
                if branch is not None:
                    _walk_runs(branch, active_link, rev_info=rev_info)
                continue
            if lt == "r":
                rpr_local: dict = {}
                r_style = ""
                for r_ch in ch:
                    if _local_tag(r_ch.tag) == "rPr":
                        for rs in r_ch:
                            if _local_tag(rs.tag) == "rStyle":
                                r_style = _read_attr(rs, "val")
                        rpr_local = _extract_rpr_dict(r_ch, ctx["theme_colors"], theme_fonts=ctx.get("theme_fonts"))
                        break
                r_style_rpr = (ctx["styles"].get(r_style, {}).get("rpr") or {}) if r_style else {}
                eff_rpr = _merge_run_style(_merge_run_style(base_rpr, r_style_rpr), rpr_local)
                buf: List[str] = []

                def _process_run_child(r_ch):
                    rlt = _local_tag(r_ch.tag)
                    if rlt == "rPr":
                        return
                    if rlt == "AlternateContent":
                        branch = _select_alternate_content_branch(r_ch, rels=ctx["rels"], inline_media_paths=ctx["inline_media_paths"])
                        if branch is not None:
                            for b_ch in branch:
                                _process_run_child(b_ch)
                        return
                    if (rlt == "t" or (rlt == "delText" and ctx.get("include_revisions"))) and r_ch.text:
                        buf.append(r_ch.text)
                    elif rlt == "tab":
                        buf.append("    ")
                    elif rlt == "lastRenderedPageBreak":
                        if buf:
                            runs.append(_build_rich_run("".join(buf), eff_rpr, active_link, rev_info=rev_info))
                            buf.clear()
                        runs.append(DocxRichRun(is_page_break=True, page_break_kind="rendered"))
                    elif rlt in ("br", "cr"):
                        if rlt == "br" and _read_attr(r_ch, "type").lower() == "page":
                            if buf:
                                runs.append(_build_rich_run("".join(buf), eff_rpr, active_link, rev_info=rev_info))
                                buf.clear()
                            runs.append(DocxRichRun(is_page_break=True, page_break_kind="manual"))
                        else:
                            buf.append("\n")
                    elif rlt in ("drawing", "pict"):
                        if buf:
                            runs.append(_build_rich_run("".join(buf), eff_rpr, active_link, rev_info=rev_info))
                            buf.clear()
                        for m_path, iw, ih in _extract_drawing_images(r_ch, ctx["rels"]):
                            ctx["inline_media_paths"].add(m_path)
                            is_flt, img_al, pos_h, pos_v = _extract_drawing_float_info(r_ch, iw)
                            runs.append(DocxRichRun(
                                image_media_path=m_path, image_w_px=iw, image_h_px=ih,
                                image_align=img_al, image_floating=is_flt,
                                image_pos_h_px=pos_h, image_pos_v_px=pos_v,
                            ))
                    elif rlt in ("footnoteReference", "endnoteReference"):
                        n_id = _read_attr(r_ch, "id").strip()
                        if n_id and n_id not in ("-1", "0"):
                            if buf:
                                runs.append(_build_rich_run("".join(buf), eff_rpr, active_link, rev_info=rev_info))
                                buf.clear()
                            kind = "footnote" if rlt == "footnoteReference" else "endnote"
                            runs.append(DocxRichRun(text=n_id, bold=bool(eff_rpr.get("bold", False)), italic=bool(eff_rpr.get("italic", False)), color_hex=str(eff_rpr.get("color_hex") or ""), highlight_hex=str(eff_rpr.get("highlight_hex") or ""), font_size_pt=float(eff_rpr.get("font_size_pt") or 0.0), font_family=str(eff_rpr.get("font_family") or ""), vert_align="superscript", note_ref_kind=kind, note_ref_id=n_id))

                for r_ch in ch:
                    _process_run_child(r_ch)
                if buf:
                    runs.append(_build_rich_run("".join(buf), eff_rpr, active_link, rev_info=rev_info))
                continue
            _walk_runs(ch, active_link, rev_info=rev_info)

    _walk_runs(p_elem)
    plain_text = "".join(r.text for r in runs).strip()
    h_level = _detect_heading_level(st_info.get("name") or style_id)
    if h_level == 0 and eff_ppr.get("outline_level"):
        h_level = int(eff_ppr["outline_level"])

    non_empty_runs = [r for r in runs if r.text.strip()]
    max_pt = max((r.font_size_pt for r in non_empty_runs), default=0.0)
    all_bold = bool(non_empty_runs) and all(r.bold for r in non_empty_runs)
    is_vis_heading = False
    if not in_table and h_level == 0 and 2 <= len(plain_text) <= 110 and "\n" not in plain_text:
        if (eff_ppr.get("bg_hex") and (all_bold or max_pt >= 12.0)) or (all_bold and max_pt >= 13.5):
            is_vis_heading = True
        elif eff_ppr.get("border_bottom_hex") and all_bold:
            is_vis_heading = True

    return DocxRichParagraph(
        runs=runs,
        style_id=style_id,
        heading_level=h_level,
        is_visual_heading=is_vis_heading,
        align=str(eff_ppr.get("align") or "left"),
        bg_hex=str(eff_ppr.get("bg_hex") or ""),
        border_bottom_hex=str(eff_ppr.get("border_bottom_hex") or ""),
        border_bottom_px=int(eff_ppr.get("border_bottom_px") or 0),
        indent_left_px=indent_left,
        space_before_px=int(eff_ppr.get("space_before_px") or 0),
        space_after_px=int(eff_ppr.get("space_after_px") or 0),
        list_prefix=list_prefix,
        list_level=list_level,
        plain_text=plain_text,
        page_break_before=page_break_before,
        page_break_after=page_break_after,
    )


def _iter_cell_children(tc_elem):
    """Tablo hücresi (<w:tc>) altındaki <w:p> ve iç içe <w:tbl> düğümlerini (sdt dahil) sırayla üretir."""
    for child in tc_elem:
        lt = _local_tag(child.tag)
        if lt in ("p", "tbl"):
            yield child
        elif lt == "sdt":
            for sub in child:
                if _local_tag(sub.tag) == "sdtContent":
                    yield from _iter_cell_children(sub)


def _count_table_words(tbl: DocxRichTable) -> int:
    """Tablo ve iç içe alt tablolardaki toplam kelime sayısını özyinelemeli olarak hesaplar."""
    total = 0
    for r_cells in (tbl.rows or ()):
        for cell in r_cells:
            cell_blocks = getattr(cell, "blocks", None) or cell.paragraphs
            for blk in cell_blocks:
                if isinstance(blk, DocxRichTable):
                    total += _count_table_words(blk)
                elif isinstance(blk, DocxRichParagraph):
                    total += len(re.findall(r"\w+", blk.plain_text))
    return total


def _parse_rich_table(tbl_elem, table_index: int, ctx: dict, depth: int = 0) -> DocxRichTable:
    """<w:tbl> düğümünü arka plan renkleri, tablo stili (tblStylePr/tblLook), kenarlık ve iç içe hücrelerle DocxRichTable'a dönüştürür."""
    tbl_bg = ""
    tbl_border = ""
    tbl_specs: Dict[str, Tuple[str, int]] = {}
    has_tbl_borders = False
    tbl_style_info: dict = {}
    tbl_look: Dict[str, bool] = parse_tbl_look(None)
    tbl_look_explicit = False
    tbl_align, tbl_col_widths = extract_table_align_and_grid(tbl_elem)
    for ch in tbl_elem:
        if _local_tag(ch.tag) == "tblPr":
            for sub in ch:
                slt = _local_tag(sub.tag)
                if slt == "tblStyle":
                    t_sid = _read_attr(sub, "val")
                    tbl_style_info = ctx["styles"].get(t_sid, {}) if t_sid else {}
                    st_tbl_b = (tbl_style_info.get("tbl_borders") or {})
                    if st_tbl_b:
                        tbl_specs = dict(st_tbl_b)
                        has_tbl_borders = True
                    if tbl_style_info.get("tbl_shd") and not tbl_bg:
                        tbl_bg = str(tbl_style_info["tbl_shd"])
                elif slt == "tblLook":
                    tbl_look = parse_tbl_look(sub)
                    tbl_look_explicit = True
                elif slt == "shd":
                    tbl_bg = _extract_shd_hex(sub, ctx["theme_colors"])
                elif slt == "tblBorders":
                    has_tbl_borders = True
                    tbl_specs.update(_extract_borders_spec_map(sub, ctx["theme_colors"]))
                    tbl_border = _extract_border_hex(sub, ctx["theme_colors"])
            break

    tr_nodes = [ch for ch in tbl_elem if _local_tag(ch.tag) == "tr"]
    row_count = len(tr_nodes)
    has_header_row = bool(tbl_look.get("first_row", False)) if tbl_look_explicit else False
    rows: List[List[DocxRichCell]] = []
    for r_idx, ch in enumerate(tr_nodes):
        if r_idx == 0:
            for tr_ch in ch:
                if _local_tag(tr_ch.tag) == "trPr":
                    if any(_local_tag(sub.tag) == "tblHeader" for sub in tr_ch):
                        has_header_row = True
                        if not tbl_look_explicit:
                            tbl_look["first_row"] = True
                    break
        tc_nodes = [tc for tc in ch if _local_tag(tc.tag) == "tc"]
        col_count = len(tc_nodes)
        row_cells: List[DocxRichCell] = []
        for c_idx, tc in enumerate(tc_nodes):
            cell_bg = ""
            cell_border = ""
            cell_specs: Dict[str, Tuple[str, int]] = {}
            has_cell_borders = False
            grid_span = 1
            blocks: List[Any] = []
            for tc_ch in tc:
                if _local_tag(tc_ch.tag) != "tcPr":
                    continue
                for p_sub in tc_ch:
                    plt = _local_tag(p_sub.tag)
                    if plt == "shd":
                        cell_bg = _extract_shd_hex(p_sub, ctx["theme_colors"])
                    elif plt == "tcBorders":
                        has_cell_borders = True
                        cell_specs = _extract_borders_spec_map(p_sub, ctx["theme_colors"])
                        cell_border = _extract_border_hex(p_sub, ctx["theme_colors"])
                    elif plt == "gridSpan":
                        try:
                            grid_span = max(1, int(_read_attr(p_sub, "val") or "1"))
                        except ValueError:
                            pass
            cond_bg, cond_rpr, cond_borders = resolve_table_cell_conditional_style(
                tbl_style_info, tbl_look, r_idx, c_idx, row_count, col_count
            )
            raw_blocks: List[Any] = []
            has_any_content = False
            prev_cell_rpr = ctx.get("cell_base_rpr")
            ctx["cell_base_rpr"] = cond_rpr
            try:
                for tc_ch in _iter_cell_children(tc):
                    lt = _local_tag(tc_ch.tag)
                    if lt == "p":
                        p_obj = _parse_rich_paragraph(tc_ch, ctx, in_table=True)
                        if (
                            p_obj.plain_text
                            or p_obj.page_break_before
                            or p_obj.page_break_after
                            or any(r.image_media_path or r.is_page_break for r in p_obj.runs)
                        ):
                            has_any_content = True
                        raw_blocks.append(p_obj)
                    elif lt == "tbl" and depth < 6:
                        ctx["table_counter"] = int(ctx.get("table_counter", 0)) + 1
                        nested_tbl = _parse_rich_table(tc_ch, ctx["table_counter"], ctx, depth=depth + 1)
                        if nested_tbl.rows:
                            has_any_content = True
                            raw_blocks.append(nested_tbl)
            finally:
                ctx["cell_base_rpr"] = prev_cell_rpr
            blocks = raw_blocks if has_any_content else []
            paras = [b for b in blocks if isinstance(b, DocxRichParagraph)]
            eff_s = {
                "top": tbl_specs.get("top", ("", 0)) if r_idx == 0 else tbl_specs.get("insideh", ("", 0)),
                "bottom": tbl_specs.get("bottom", ("", 0)) if r_idx == row_count - 1 else tbl_specs.get("insideh", ("", 0)),
                "left": tbl_specs.get("left", ("", 0)) if c_idx == 0 else tbl_specs.get("insidev", ("", 0)),
                "right": tbl_specs.get("right", ("", 0)) if c_idx == col_count - 1 else tbl_specs.get("insidev", ("", 0)),
            }
            eff_s.update(cond_borders)
            eff_s.update(cell_specs)
            row_cells.append(
                DocxRichCell(
                    paragraphs=paras,
                    blocks=blocks,
                    bg_hex=cell_bg or cond_bg or tbl_bg,
                    border_hex=cell_border or tbl_border,
                    border_top_hex=eff_s.get("top", ("", 0))[0],
                    border_bottom_hex=eff_s.get("bottom", ("", 0))[0],
                    border_left_hex=eff_s.get("left", ("", 0))[0],
                    border_right_hex=eff_s.get("right", ("", 0))[0],
                    border_top_px=eff_s.get("top", ("", 0))[1],
                    border_bottom_px=eff_s.get("bottom", ("", 0))[1],
                    border_left_px=eff_s.get("left", ("", 0))[1],
                    border_right_px=eff_s.get("right", ("", 0))[1],
                    has_explicit_borders=(has_tbl_borders or has_cell_borders),
                    grid_span=grid_span,
                )
            )
        if (
            any(c.blocks or c.paragraphs or c.bg_hex or c.has_explicit_borders for c in row_cells)
            or bool(tbl_bg or has_tbl_borders)
        ):
            rows.append(row_cells)
    return DocxRichTable(
        table_index=table_index,
        rows=rows,
        border_hex=tbl_border,
        border_top_hex=tbl_specs.get("top", ("", 0))[0],
        border_bottom_hex=tbl_specs.get("bottom", ("", 0))[0],
        border_left_hex=tbl_specs.get("left", ("", 0))[0],
        border_right_hex=tbl_specs.get("right", ("", 0))[0],
        border_inside_h_hex=tbl_specs.get("insideh", ("", 0))[0],
        border_inside_v_hex=tbl_specs.get("insidev", ("", 0))[0],
        border_top_px=tbl_specs.get("top", ("", 0))[1],
        border_bottom_px=tbl_specs.get("bottom", ("", 0))[1],
        border_left_px=tbl_specs.get("left", ("", 0))[1],
        border_right_px=tbl_specs.get("right", ("", 0))[1],
        border_inside_h_px=tbl_specs.get("insideh", ("", 0))[1],
        border_inside_v_px=tbl_specs.get("insidev", ("", 0))[1],
        has_explicit_borders=has_tbl_borders,
        has_header_row=has_header_row,
        bg_hex=tbl_bg,
        align=tbl_align,
        col_widths_dxa=tbl_col_widths,
    )


def _iter_body_elements(container):
    """Belge gövdesindeki <w:p>, <w:tbl> ve <w:sdt> içi öğeleri sırayla döndürür."""
    for child in container:
        lt = _local_tag(child.tag)
        if lt in ("p", "tbl"):
            yield child
        elif lt == "sdt":
            for sub in child:
                if _local_tag(sub.tag) == "sdtContent":
                    yield from _iter_body_elements(sub)


def parse_docx_rich_document(
    source,
    include_media: bool = True,
    max_file_bytes: int = DEFAULT_RICH_MAX_DOCX_BYTES,
    max_xml_bytes: int = DEFAULT_RICH_MAX_XML_BYTES,
    max_elements: Optional[int] = None,
    include_revisions: bool = False,
) -> DocxRichDocument:
    """Word (.docx) belgesini tüm run renkleri, paragraf dolguları, listeler, tablolar ve görselleriyle ayrıştırır."""
    if isinstance(source, str):
        if not source or not os.path.isfile(source):
            return DocxRichDocument(error="Word dosyası bulunamadı.")
        try:
            f_sz = os.path.getsize(source)
        except OSError as err:
            return DocxRichDocument(error=f"Word dosyasına erişilemedi: {err}")
        if f_sz > max_file_bytes:
            mb_limit = max_file_bytes // (1024 * 1024)
            return DocxRichDocument(error=f"Word dosyası {mb_limit} MB güvenlik sınırını aşıyor.")
        if is_encrypted_ole_docx(source):
            return DocxRichDocument(error="Parola korumalı/şifreli Word belgesi dahili olarak çözümlenemez.")
    elif isinstance(source, (bytes, bytearray)):
        if len(source) > max_file_bytes:
            return DocxRichDocument(error="Word belgesi boyut sınırını aşıyor.")
        if source[:8] == OLE2_MAGIC:
            return DocxRichDocument(error="Parola korumalı/şifreli veya eski ikili Word belgesi.")
    else:
        return DocxRichDocument(error="Geçersiz Word belge kaynağı.")

    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            names = set(zf.namelist())
            if "word/document.xml" not in names:
                return DocxRichDocument(error="Geçerli bir .docx belgesi değil (word/document.xml eksik).")
            doc_xml = _read_zip_member_limited(zf, "word/document.xml", max_xml_bytes)
            if doc_xml is None:
                return DocxRichDocument(error="Belge XML içeriği güvenlik sınırını aşıyor.")

            theme_colors = _parse_theme_colors(zf, names)
            theme_fonts = _parse_theme_fonts(zf, names)
            defaults, styles = _parse_styles_map(zf, names, theme_colors, theme_fonts=theme_fonts)
            ctx = {
                "theme_colors": theme_colors,
                "theme_fonts": theme_fonts,
                "defaults": defaults,
                "styles": styles,
                "numbering": _parse_numbering_map(zf, names),
                "rels": _parse_relationships(zf, names),
                "list_counters": {},
                "inline_media_paths": set(),
                "has_tracked": False,
                "include_revisions": bool(include_revisions),
                "table_counter": 0,
            }

            elem_limit = (
                min(_MAX_RICH_ELEMENTS, int(max_elements))
                if (max_elements is not None and int(max_elements) > 0)
                else _MAX_RICH_ELEMENTS
            )
            root = ET.fromstring(doc_xml)
            body = next((ch for ch in root if _local_tag(ch.tag) == "body"), None)
            elements: List[Any] = []
            para_count = 0
            truncated_elems = 0
            if body is not None:
                for node in _iter_body_elements(body):
                    lt = _local_tag(node.tag)
                    if len(elements) >= elem_limit:
                        truncated_elems += 1
                        if lt == "tbl":
                            ctx["table_counter"] += 1
                        continue
                    if lt == "p":
                        p_obj = _parse_rich_paragraph(node, ctx, in_table=False)
                        has_content = bool(
                            p_obj.plain_text
                            or p_obj.page_break_before
                            or any(r.image_media_path or r.is_page_break for r in p_obj.runs)
                        )
                        if has_content:
                            elements.append(p_obj)
                            para_count += 1
                        elif elements:
                            elements.append(p_obj)
                    elif lt == "tbl":
                        ctx["table_counter"] += 1
                        tbl_obj = _parse_rich_table(node, ctx["table_counter"], ctx, depth=0)
                        if tbl_obj.rows:
                            elements.append(tbl_obj)
                if truncated_elems == 0:
                    while (
                        elements
                        and isinstance(elements[-1], DocxRichParagraph)
                        and not elements[-1].plain_text
                        and not any(r.image_media_path for r in elements[-1].runs)
                    ):
                        elements.pop()

            aux_items: List[DocxRichAuxItem] = []
            if max_elements is None:
                aux_specs = (
                    [(h, "header", "Üstbilgi") for h in sorted(n for n in names if n.startswith("word/header") and n.endswith(".xml"))]
                    + [(f, "footer", "Altbilgi") for f in sorted(n for n in names if n.startswith("word/footer") and n.endswith(".xml"))]
                )
                if "word/footnotes.xml" in names:
                    aux_specs.append(("word/footnotes.xml", "footnote", "Dipnot"))
                if "word/endnotes.xml" in names:
                    aux_specs.append(("word/endnotes.xml", "endnote", "Sonnot"))
                if "word/comments.xml" in names:
                    aux_specs.append(("word/comments.xml", "comment", "Yorum"))
                for p_name, a_kind, a_lbl in aux_specs:
                    raw_aux = _read_zip_member_limited(zf, p_name, 8 * 1024 * 1024)
                    if not raw_aux:
                        continue
                    try:
                        a_root = ET.fromstring(raw_aux)
                        if a_kind == "comment":
                            for c_node in a_root.iter():
                                if _local_tag(c_node.tag) != "comment":
                                    continue
                                c_paras = [
                                    _parse_rich_paragraph(pn, ctx, in_table=True)
                                    for pn in c_node.iter()
                                    if _local_tag(pn.tag) == "p"
                                ]
                                c_paras = [po for po in c_paras if po.plain_text]
                                if c_paras:
                                    c_author = str(_read_attr(c_node, "author") or "").strip()
                                    c_date = str(_read_attr(c_node, "date") or "").strip()[:10]
                                    c_id = str(_read_attr(c_node, "id") or "").strip()
                                    aux_items.append(DocxRichAuxItem(kind="comment", section_label=a_lbl, paragraphs=c_paras, author=c_author, date=c_date, note_id=c_id))
                        elif a_kind in ("footnote", "endnote"):
                            for f_node in a_root.iter():
                                if _local_tag(f_node.tag) != a_kind:
                                    continue
                                if _read_attr(f_node, "type").strip().lower() in ("separator", "continuationseparator", "continuationnotice"):
                                    continue
                                f_paras = [
                                    _parse_rich_paragraph(pn, ctx, in_table=True)
                                    for pn in f_node.iter()
                                    if _local_tag(pn.tag) == "p"
                                ]
                                f_paras = [po for po in f_paras if po.plain_text]
                                if f_paras:
                                    f_id = str(_read_attr(f_node, "id") or "").strip()
                                    aux_items.append(DocxRichAuxItem(kind=a_kind, section_label=a_lbl, paragraphs=f_paras, note_id=f_id))
                        else:
                            a_paras = []
                            for pn in a_root.iter():
                                if _local_tag(pn.tag) == "p":
                                    po = _parse_rich_paragraph(pn, ctx, in_table=True)
                                    if po.plain_text:
                                        a_paras.append(po)
                            if a_paras:
                                aux_items.append(DocxRichAuxItem(kind=a_kind, section_label=a_lbl, paragraphs=a_paras))
                    except ET.ParseError:
                        continue

            media_items = _extract_media_items(zf, names) if include_media else []
            meta = _parse_metadata(zf, names, [], ctx["table_counter"], media_items, ctx["has_tracked"])
            meta.page_body_w_px, meta.page_body_h_px = _extract_section_page_box_px(body)
            meta.paragraph_count = para_count
            if meta.words <= 0:
                total_w = 0
                for el in elements:
                    if isinstance(el, DocxRichParagraph):
                        total_w += len(re.findall(r"\w+", el.plain_text))
                    elif isinstance(el, DocxRichTable):
                        total_w += _count_table_words(el)
                meta.words = total_w

            return DocxRichDocument(
                elements=elements,
                aux_items=aux_items,
                media=media_items,
                metadata=meta,
                inline_media_paths=set(ctx["inline_media_paths"]),
                truncated_elements=truncated_elems,
                error="",
            )
    except zipfile.BadZipFile:
        return DocxRichDocument(error="Bozuk veya geçersiz .docx arşivi.")
    except ET.ParseError:
        return DocxRichDocument(error="Word belgesi XML yapısı çözümlenemedi.")
    except (RuntimeError, OSError, KeyError, ValueError) as err:
        return DocxRichDocument(error=f"Word belgesi okunamadı: {err}")
