"""OOXML Word tablo stilleri (<w:tblStylePr> ve <w:tblLook>) koşullu biçim çözümleyicisi."""

from typing import Any, Dict, List, Optional, Tuple

from ib_core.ib_docx_parser import _local_tag, _read_attr


_COND_TYPES = (
    "firstRow", "lastRow", "firstCol", "lastCol",
    "band1Horz", "band2Horz", "band1Vert", "band2Vert",
    "nwCell", "neCell", "swCell", "seCell",
)


def extract_tbl_style_conditionals(
    style_elem,
    theme_colors: Dict[str, str],
    theme_fonts: Optional[Dict[str, str]] = None,
    *,
    extract_shd_fn=None,
    extract_rpr_fn=None,
    extract_borders_fn=None,
) -> Tuple[str, Dict[str, dict]]:
    """<w:style w:type='table'> düğümünden taban gölgelemeyi ve <w:tblStylePr> koşullu stil haritasını çıkarır."""
    base_shd = ""
    conds: Dict[str, dict] = {}
    if style_elem is None:
        return base_shd, conds

    for sub in style_elem:
        slt = _local_tag(sub.tag)
        if slt in ("tblPr", "tcPr"):
            for ch in sub:
                if _local_tag(ch.tag) == "shd" and extract_shd_fn is not None:
                    hx = extract_shd_fn(ch, theme_colors)
                    if hx:
                        base_shd = hx
        elif slt == "tblStylePr":
            c_type = _read_attr(sub, "type").strip()
            if not c_type:
                continue
            entry: Dict[str, Any] = {"bg_hex": "", "rpr": {}, "borders": {}}
            for ch in sub:
                clt = _local_tag(ch.tag)
                if clt == "rPr" and extract_rpr_fn is not None:
                    entry["rpr"] = extract_rpr_fn(ch, theme_colors, theme_fonts=theme_fonts)
                elif clt == "tcPr":
                    for tc_ch in ch:
                        tlt = _local_tag(tc_ch.tag)
                        if tlt == "shd" and extract_shd_fn is not None:
                            hx = extract_shd_fn(tc_ch, theme_colors)
                            if hx:
                                entry["bg_hex"] = hx
                        elif tlt == "tcBorders" and extract_borders_fn is not None:
                            entry["borders"] = extract_borders_fn(tc_ch, theme_colors)
                elif clt == "tblPr" and extract_borders_fn is not None:
                    for tb_ch in ch:
                        if _local_tag(tb_ch.tag) == "tblBorders":
                            entry["borders"] = extract_borders_fn(tb_ch, theme_colors)
            conds[c_type] = entry
    return base_shd, conds


def parse_tbl_look(tbl_look_elem) -> Dict[str, bool]:
    """<w:tblLook> özniteliklerinden veya bit maskesinden aktif tablo görünüm bayraklarını çözer."""
    flags = {
        "first_row": True,
        "last_row": False,
        "first_col": False,
        "last_col": False,
        "h_band": True,
        "v_band": False,
    }
    if tbl_look_elem is None:
        return flags

    raw_val = _read_attr(tbl_look_elem, "val").strip()
    if raw_val:
        try:
            mask = int(raw_val, 16)
            flags["first_row"] = bool(mask & 0x0020)
            flags["last_row"] = bool(mask & 0x0040)
            flags["first_col"] = bool(mask & 0x0080)
            flags["last_col"] = bool(mask & 0x0100)
            flags["h_band"] = not bool(mask & 0x0200)
            flags["v_band"] = not bool(mask & 0x0400)
        except ValueError:
            pass

    def _read_bool_attr(attr_name: str) -> Optional[bool]:
        v = _read_attr(tbl_look_elem, attr_name).strip().lower()
        if not v:
            return None
        return v in ("1", "true", "on", "yes")

    for attr, key, invert in (
        ("firstRow", "first_row", False),
        ("lastRow", "last_row", False),
        ("firstColumn", "first_col", False),
        ("lastColumn", "last_col", False),
        ("noHBand", "h_band", True),
        ("noVBand", "v_band", True),
    ):
        parsed = _read_bool_attr(attr)
        if parsed is not None:
            flags[key] = (not parsed) if invert else parsed
    return flags


def resolve_table_cell_conditional_style(
    style_info: Optional[dict],
    tbl_look: Dict[str, bool],
    r_idx: int,
    c_idx: int,
    row_count: int,
    col_count: int,
) -> Tuple[str, dict, Dict[str, Tuple[str, int]]]:
    """OOXML öncelik sırasıyla bir tablo hücresi için etkin arka plan, yazı biçimi ve kenarlıkları birleştirir."""
    if not style_info:
        return "", {}, {}
    conds = style_info.get("tbl_conds") or {}
    bg_hex = str(style_info.get("tbl_shd") or "")
    rpr: dict = {}
    borders: Dict[str, Tuple[str, int]] = {}

    def _apply(cond_key: str) -> None:
        nonlocal bg_hex
        c_data = conds.get(cond_key)
        if not c_data:
            return
        if c_data.get("bg_hex"):
            bg_hex = str(c_data["bg_hex"])
        if c_data.get("rpr"):
            rpr.update(c_data["rpr"])
        if c_data.get("borders"):
            borders.update(c_data["borders"])

    is_first_row = bool(tbl_look.get("first_row", True)) and r_idx == 0
    is_last_row = bool(tbl_look.get("last_row", False)) and r_idx == (row_count - 1) and row_count > 1
    is_first_col = bool(tbl_look.get("first_col", False)) and c_idx == 0
    is_last_col = bool(tbl_look.get("last_col", False)) and c_idx == (col_count - 1) and col_count > 1

    if tbl_look.get("h_band", True) and not is_first_row and not is_last_row:
        band_idx = r_idx - (1 if tbl_look.get("first_row", True) else 0)
        if band_idx >= 0:
            _apply("band1Horz" if (band_idx % 2 == 0) else "band2Horz")

    if tbl_look.get("v_band", False) and not is_first_col and not is_last_col:
        v_idx = c_idx - (1 if tbl_look.get("first_col", False) else 0)
        if v_idx >= 0:
            _apply("band1Vert" if (v_idx % 2 == 0) else "band2Vert")

    if is_first_col:
        _apply("firstCol")
    if is_last_col:
        _apply("lastCol")
    if is_first_row:
        _apply("firstRow")
    if is_last_row:
        _apply("lastRow")

    if is_first_row and is_first_col:
        _apply("nwCell")
    if is_first_row and is_last_col:
        _apply("neCell")
    if is_last_row and is_first_col:
        _apply("swCell")
    if is_last_row and is_last_col:
        _apply("seCell")

    return bg_hex, rpr, borders


def extract_table_align_and_grid(tbl_elem) -> Tuple[str, List[int]]:
    """<w:tbl> içinden tablo hizalamasını ('left'/'center'/'right') ve <w:tblGrid> sütun genişliklerini (dxa) çıkarır."""
    align = "left"
    col_widths_dxa: List[int] = []
    if tbl_elem is None:
        return align, col_widths_dxa

    def _norm_jc(raw_jc: str) -> str:
        val = str(raw_jc or "").strip().lower()
        if val == "start":
            return "left"
        if val == "end":
            return "right"
        if val in ("left", "center", "right"):
            return val
        return ""

    has_tbl_jc = False
    for ch in tbl_elem:
        lt = _local_tag(ch.tag)
        if lt == "tblPr":
            for sub in ch:
                if _local_tag(sub.tag) == "jc":
                    norm = _norm_jc(_read_attr(sub, "val"))
                    if norm:
                        align = norm
                        has_tbl_jc = True
        elif lt == "tblGrid":
            for sub in ch:
                if _local_tag(sub.tag) == "gridCol":
                    try:
                        w_val = int(_read_attr(sub, "w") or "0")
                        if w_val > 0:
                            col_widths_dxa.append(w_val)
                    except (TypeError, ValueError):
                        pass
        elif lt == "tr" and not has_tbl_jc:
            for tr_ch in ch:
                if _local_tag(tr_ch.tag) == "trPr":
                    for sub in tr_ch:
                        if _local_tag(sub.tag) == "jc":
                            norm = _norm_jc(_read_attr(sub, "val"))
                            if norm:
                                align = norm
                                has_tbl_jc = True
                                break
                    break
    return align, col_widths_dxa
