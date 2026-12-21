"""Zengin Word (.docx) okuyucu için tema renkleri, stil mirası, liste numaralandırma ve XML öznitelik çıkarıcıları."""

import re
from typing import Dict, Optional, Tuple
import xml.etree.ElementTree as ET
import zipfile

from ib_core.ib_docx_parser import _local_tag, _read_attr, _read_zip_member_limited
from ib_core.ib_docx_table_styles import extract_tbl_style_conditionals

_HIGHLIGHT_HEX = {
    "yellow": "#ffff00", "green": "#00ff00", "cyan": "#00ffff", "magenta": "#ff00ff",
    "blue": "#0000ff", "red": "#ff0000", "darkblue": "#000080", "darkcyan": "#008080",
    "darkgreen": "#008000", "darkmagenta": "#800080", "darkred": "#800000", "darkyellow": "#808000",
    "darkgray": "#808080", "lightgray": "#c0c0c0", "black": "#000000", "white": "#ffffff",
}

_DEFAULT_THEME_COLORS = {
    "dk1": "#000000", "lt1": "#ffffff", "dk2": "#1f497d", "lt2": "#eeece1",
    "accent1": "#4f81bd", "accent2": "#c0504d", "accent3": "#9bbb59",
    "accent4": "#8064a2", "accent5": "#4bacc6", "accent6": "#f79646",
    "hlink": "#0000ff", "folhlink": "#800080",
}

_DEFAULT_THEME_FONTS = {
    "major": "Calibri Light",
    "minor": "Calibri",
}


def _normalize_hex(val: str) -> str:
    """6 haneli OOXML hex rengini '#rrggbb' biçimine çevirir; auto/none değerlerinde '' döndürür."""
    cleaned = str(val or "").strip().lstrip("#").lower()
    if not cleaned or cleaned in ("auto", "none", "nil", "transparent"):
        return ""
    if re.fullmatch(r"[0-9a-f]{6}", cleaned):
        return f"#{cleaned}"
    return ""


def _apply_tint_shade(hex_color: str, tint_hex: str = "", shade_hex: str = "") -> str:
    """OOXML tema rengine (varsa) themeTint beyazlatma veya themeShade koyulaştırma uygular."""
    base = _normalize_hex(hex_color)
    if not base:
        return ""
    r, g, b = int(base[1:3], 16), int(base[3:5], 16), int(base[5:7], 16)
    if tint_hex and re.fullmatch(r"[0-9a-fA-F]{1,4}", tint_hex.strip()):
        factor = min(255, int(tint_hex.strip(), 16)) / 255.0
        r = int(round(r + (255 - r) * (1.0 - factor)))
        g = int(round(g + (255 - g) * (1.0 - factor)))
        b = int(round(b + (255 - b) * (1.0 - factor)))
    elif shade_hex and re.fullmatch(r"[0-9a-fA-F]{1,4}", shade_hex.strip()):
        factor = min(255, int(shade_hex.strip(), 16)) / 255.0
        r = int(round(r * factor))
        g = int(round(g * factor))
        b = int(round(b * factor))
    return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"


def _resolve_theme_color(theme_colors: Dict[str, str], key: str, tint: str = "", shade: str = "") -> str:
    """Tema renk adını ('accent1', 'text1' vb.) çözümleyip ton/gölge düzeltmesiyle hex renk döndürür."""
    k = str(key or "").strip().lower()
    aliases = {"text1": "dk1", "background1": "lt1", "text2": "dk2", "background2": "lt2"}
    k = aliases.get(k, k)
    base = theme_colors.get(k, "")
    return _apply_tint_shade(base, tint_hex=tint, shade_hex=shade) if base else ""


def _parse_theme_colors(zf: zipfile.ZipFile, names: set) -> Dict[str, str]:
    """word/theme/theme1.xml içindeki renk şemasını okur; yoksa Office varsayılanlarını döndürür."""
    colors = dict(_DEFAULT_THEME_COLORS)
    if "word/theme/theme1.xml" not in names:
        return colors
    raw = _read_zip_member_limited(zf, "word/theme/theme1.xml", 512 * 1024)
    if not raw:
        return colors
    try:
        root = ET.fromstring(raw)
        for node in root.iter():
            if _local_tag(node.tag) == "clrScheme":
                for slot in node:
                    s_name = _local_tag(slot.tag).lower()
                    for clr in slot:
                        val = _normalize_hex(_read_attr(clr, "val") or _read_attr(clr, "lastClr"))
                        if val:
                            colors[s_name] = val
                            break
                break
    except ET.ParseError:
        pass
    return colors


def _parse_theme_fonts(zf: zipfile.ZipFile, names: set) -> Dict[str, str]:
    """word/theme/theme1.xml içindeki majorFont/minorFont Latin yazı tiplerini okur."""
    fonts = dict(_DEFAULT_THEME_FONTS)
    if "word/theme/theme1.xml" not in names:
        return fonts
    raw = _read_zip_member_limited(zf, "word/theme/theme1.xml", 512 * 1024)
    if not raw:
        return fonts
    try:
        root = ET.fromstring(raw)
        for node in root.iter():
            if _local_tag(node.tag) == "fontScheme":
                for slot in node:
                    slt = _local_tag(slot.tag).lower()
                    key = "major" if slt == "majorfont" else ("minor" if slt == "minorfont" else "")
                    if not key:
                        continue
                    for ch in slot:
                        if _local_tag(ch.tag).lower() == "latin":
                            tf = str(_read_attr(ch, "typeface") or "").strip()
                            if tf:
                                fonts[key] = tf
                            break
                break
    except ET.ParseError:
        pass
    return fonts


def _parse_relationships(zf: zipfile.ZipFile, names: set, rels_path: str = "word/_rels/document.xml.rels") -> Dict[str, Tuple[str, str]]:
    """OOXML .rels dosyasından rId -> (normalize_yol_veya_url, tür) eşleşmelerini çıkarır."""
    rels: Dict[str, Tuple[str, str]] = {}
    if rels_path not in names:
        return rels
    raw = _read_zip_member_limited(zf, rels_path, 2 * 1024 * 1024)
    if not raw:
        return rels
    try:
        root = ET.fromstring(raw)
        for child in root:
            if _local_tag(child.tag) != "Relationship":
                continue
            rid = _read_attr(child, "Id")
            target = _read_attr(child, "Target").replace("\\", "/")
            r_type = _read_attr(child, "Type")
            t_mode = _read_attr(child, "TargetMode").lower()
            if not rid or not target:
                continue
            if t_mode != "external" and not target.startswith(("http://", "https://", "mailto:")):
                clean_t = target.lstrip("/")
                if not clean_t.startswith("word/"):
                    clean_t = f"word/{clean_t}"
                target = clean_t
            rels[rid] = (target, r_type)
    except ET.ParseError:
        pass
    return rels


def _format_list_counter(num_fmt: str, count: int, level: int) -> str:
    """Liste numara biçimi ve sayaca göre görsel liste öneki ('• ', '1. ', 'a) ') üretir."""
    fmt = str(num_fmt or "bullet").lower()
    if fmt == "bullet":
        bullets = ("• ", "◦ ", "▪ ")
        return bullets[min(max(0, level), 2)]
    if fmt == "lowerletter":
        ch = chr(ord("a") + ((max(1, count) - 1) % 26))
        return f"{ch}) "
    if fmt == "upperletter":
        ch = chr(ord("A") + ((max(1, count) - 1) % 26))
        return f"{ch}. "
    return f"{max(1, count)}. "


def _parse_numbering_map(zf: zipfile.ZipFile, names: set) -> Dict[str, Dict[int, dict]]:
    """word/numbering.xml dosyasından numId -> seviye düzeyi liste biçim haritasını okur."""
    if "word/numbering.xml" not in names:
        return {}
    raw = _read_zip_member_limited(zf, "word/numbering.xml", 4 * 1024 * 1024)
    if not raw:
        return {}
    abstract_map: Dict[str, Dict[int, dict]] = {}
    num_map: Dict[str, Dict[int, dict]] = {}
    try:
        root = ET.fromstring(raw)
        for child in root:
            lt = _local_tag(child.tag)
            if lt == "abstractNum":
                abs_id = _read_attr(child, "abstractNumId")
                lvls: Dict[int, dict] = {}
                for sub in child:
                    if _local_tag(sub.tag) != "lvl":
                        continue
                    try:
                        ilvl = int(_read_attr(sub, "ilvl") or "0")
                    except ValueError:
                        ilvl = 0
                    num_fmt = "bullet"
                    start = 1
                    indent_px = 18 + ilvl * 18
                    for opt in sub:
                        olt = _local_tag(opt.tag)
                        if olt == "numFmt":
                            num_fmt = _read_attr(opt, "val") or "bullet"
                        elif olt == "start":
                            try:
                                start = int(_read_attr(opt, "val") or "1")
                            except ValueError:
                                start = 1
                        elif olt == "pPr":
                            for p_sub in opt:
                                if _local_tag(p_sub.tag) == "ind":
                                    try:
                                        left_tw = int(_read_attr(p_sub, "left") or "0")
                                        if left_tw > 0:
                                            indent_px = max(12, min(140, int(left_tw / 15)))
                                    except ValueError:
                                        pass
                    lvls[ilvl] = {"fmt": num_fmt, "start": start, "indent_px": indent_px}
                if abs_id:
                    abstract_map[abs_id] = lvls
            elif lt == "num":
                nid = _read_attr(child, "numId")
                abs_ref = ""
                for sub in child:
                    if _local_tag(sub.tag) == "abstractNumId":
                        abs_ref = _read_attr(sub, "val")
                        break
                if nid and abs_ref in abstract_map:
                    num_map[nid] = {k: dict(v) for k, v in abstract_map[abs_ref].items()}
    except ET.ParseError:
        pass
    return num_map


def _bool_attr_enabled(elem) -> bool:
    """<w:b/> veya <w:i w:val="0"/> gibi açma/kapama XML öğesinin aktif olup olmadığını döndürür."""
    val = _read_attr(elem, "val").strip().lower()
    return val not in ("0", "false", "off", "no")


def _extract_rpr_dict(rpr_elem, theme_colors: Dict[str, str], theme_fonts: Optional[Dict[str, str]] = None) -> dict:
    """Bir <w:rPr> XML düğümünden yazı tipi, boyut, renk, vurgu ve biçim niteliklerini çıkarır."""
    res: dict = {}
    if rpr_elem is None:
        return res
    for sub in rpr_elem:
        st = _local_tag(sub.tag)
        if st in ("b", "bCs"):
            res["bold"] = _bool_attr_enabled(sub)
        elif st in ("i", "iCs"):
            res["italic"] = _bool_attr_enabled(sub)
        elif st == "u":
            u_val = _read_attr(sub, "val").strip().lower()
            res["underline"] = bool(u_val != "none")
        elif st in ("strike", "dstrike"):
            res["strike"] = _bool_attr_enabled(sub)
        elif st == "color":
            hx = _normalize_hex(_read_attr(sub, "val"))
            if not hx:
                hx = _resolve_theme_color(
                    theme_colors,
                    _read_attr(sub, "themeColor"),
                    _read_attr(sub, "themeTint"),
                    _read_attr(sub, "themeShade"),
                )
            if hx:
                res["color_hex"] = hx
        elif st == "highlight":
            hv = _read_attr(sub, "val").strip().lower()
            hx = _HIGHLIGHT_HEX.get(hv, "") or _normalize_hex(hv)
            if hx:
                res["highlight_hex"] = hx
        elif st == "shd":
            fill = _normalize_hex(_read_attr(sub, "fill")) or _resolve_theme_color(
                theme_colors, _read_attr(sub, "themeFill"), _read_attr(sub, "themeFillTint"), _read_attr(sub, "themeFillShade")
            )
            if fill and not res.get("highlight_hex"):
                res["highlight_hex"] = fill
        elif st == "sz" or (st == "szCs" and "font_size_pt" not in res):
            try:
                half_pt = float(_read_attr(sub, "val") or "0")
                if half_pt > 0:
                    res["font_size_pt"] = half_pt / 2.0
            except ValueError:
                pass
        elif st == "rFonts":
            fam = _read_attr(sub, "ascii") or _read_attr(sub, "hAnsi") or _read_attr(sub, "cs")
            if not fam:
                t_key = (
                    _read_attr(sub, "asciiTheme")
                    or _read_attr(sub, "hAnsiTheme")
                    or _read_attr(sub, "cstheme")
                ).strip().lower()
                t_map = theme_fonts or _DEFAULT_THEME_FONTS
                if t_key.startswith("major"):
                    fam = t_map.get("major", "")
                elif t_key.startswith("minor"):
                    fam = t_map.get("minor", "")
            if fam:
                res["font_family"] = fam
        elif st == "vertAlign":
            va = _read_attr(sub, "val").strip().lower()
            if va in ("superscript", "subscript", "baseline"):
                res["vert_align"] = "" if va == "baseline" else va
    return res


def _extract_shd_hex(shd_elem, theme_colors: Dict[str, str]) -> str:
    """<w:shd> XML düğümünden arka plan dolgu rengini çözer."""
    hx = _normalize_hex(_read_attr(shd_elem, "fill"))
    if hx:
        return hx
    return _resolve_theme_color(
        theme_colors,
        _read_attr(shd_elem, "themeFill"),
        _read_attr(shd_elem, "themeFillTint"),
        _read_attr(shd_elem, "themeFillShade"),
    )


def _extract_border_hex(bdr_container, theme_colors: Dict[str, str], side_name: Optional[str] = None) -> str:
    """<w:pBdr>/<w:tblBorders>/<w:tcBorders> içinden kenarlık rengini döndürür."""
    for sub in bdr_container:
        lt = _local_tag(sub.tag)
        if side_name and lt != side_name:
            continue
        val = _read_attr(sub, "val").strip().lower()
        if val in ("none", "nil"):
            continue
        hx = _normalize_hex(_read_attr(sub, "color")) or _resolve_theme_color(
            theme_colors, _read_attr(sub, "themeColor"), _read_attr(sub, "themeTint"), _read_attr(sub, "themeShade")
        )
        if hx:
            return hx
        if val:
            return "#64748b"
    return ""


def _border_sz_to_px(sz_val: str) -> int:
    """OOXML w:sz (1/8 punto) değerini güvenli ekran piksel kalınlığına (1..8 px) dönüştürür."""
    try:
        sz_num = int(float(str(sz_val or "0").strip()))
    except (TypeError, ValueError):
        return 0
    if sz_num <= 0:
        return 0
    return max(1, min(8, int(round(sz_num / 6.0))))


def _extract_borders_spec_map(bdr_container, theme_colors: Dict[str, str]) -> Dict[str, Tuple[str, int]]:
    """<w:tblBorders>/<w:tcBorders>/<w:pBdr> içinden her kenar için (hex_renk, kalınlık_px) haritası döndürür."""
    side_aliases = {
        "top": "top",
        "bottom": "bottom",
        "left": "left",
        "start": "left",
        "right": "right",
        "end": "right",
        "insideh": "insideh",
        "insidev": "insidev",
    }
    result: Dict[str, Tuple[str, int]] = {}
    for sub in bdr_container:
        lt = _local_tag(sub.tag).lower()
        side = side_aliases.get(lt)
        if not side:
            continue
        val = _read_attr(sub, "val").strip().lower()
        if val in ("none", "nil"):
            result[side] = ("", 0)
            continue
        hx = _normalize_hex(_read_attr(sub, "color")) or _resolve_theme_color(
            theme_colors, _read_attr(sub, "themeColor"), _read_attr(sub, "themeTint"), _read_attr(sub, "themeShade")
        )
        if not hx and val:
            hx = "#64748b"
        px = _border_sz_to_px(_read_attr(sub, "sz")) if hx else 0
        result[side] = (hx, px)
    return result


def _extract_borders_map(bdr_container, theme_colors: Dict[str, str]) -> Dict[str, str]:
    """<w:tblBorders>/<w:tcBorders> içinden her kenar (top/bottom/left/right/insideh/insidev) için renk haritası döndürür."""
    return {k: v[0] for k, v in _extract_borders_spec_map(bdr_container, theme_colors).items()}


def _extract_ppr_dict(ppr_elem, theme_colors: Dict[str, str], theme_fonts: Optional[Dict[str, str]] = None) -> dict:
    """Bir <w:pPr> düğümünden stil, hizalama, gölgelendirme, alt kenarlık, girinti ve liste bilgisini çıkarır."""
    res: dict = {}
    if ppr_elem is None:
        return res
    for sub in ppr_elem:
        lt = _local_tag(sub.tag)
        if lt == "pStyle":
            res["style_id"] = _read_attr(sub, "val")
        elif lt == "jc":
            jc = _read_attr(sub, "val").strip().lower()
            if jc == "start":
                jc = "left"
            elif jc == "end":
                jc = "right"
            if jc in ("left", "center", "right", "both"):
                res["align"] = jc
        elif lt == "shd":
            hx = _extract_shd_hex(sub, theme_colors)
            if hx:
                res["bg_hex"] = hx
        elif lt == "pBdr":
            b_spec = _extract_borders_spec_map(sub, theme_colors).get("bottom")
            if b_spec and b_spec[0]:
                res["border_bottom_hex"] = b_spec[0]
                if b_spec[1] > 0:
                    res["border_bottom_px"] = b_spec[1]
        elif lt == "ind":
            try:
                left_tw = int(_read_attr(sub, "left") or _read_attr(sub, "start") or "0")
                if left_tw > 0:
                    res["indent_left_px"] = max(0, min(180, int(left_tw / 15)))
            except ValueError:
                pass
        elif lt == "spacing":
            for attr_k, dst_k in (("before", "space_before_px"), ("after", "space_after_px")):
                raw_tw = _read_attr(sub, attr_k).strip()
                if not raw_tw:
                    continue
                try:
                    tw = int(raw_tw)
                    if tw >= 0:
                        res[dst_k] = max(0, min(40, int(tw / 20)))
                except ValueError:
                    pass
        elif lt == "outlineLvl":
            try:
                lvl = int(_read_attr(sub, "val") or "9")
                if 0 <= lvl <= 5:
                    res["outline_level"] = lvl + 1
            except ValueError:
                pass
        elif lt == "numPr":
            for n_sub in sub:
                n_lt = _local_tag(n_sub.tag)
                if n_lt == "numId":
                    res["num_id"] = _read_attr(n_sub, "val")
                elif n_lt == "ilvl":
                    try:
                        res["ilvl"] = int(_read_attr(n_sub, "val") or "0")
                    except ValueError:
                        res["ilvl"] = 0
        elif lt == "rPr":
            res["rpr"] = _extract_rpr_dict(sub, theme_colors, theme_fonts=theme_fonts)
        elif lt == "pageBreakBefore":
            val = _read_attr(sub, "val").strip().lower()
            res["page_break_before"] = val not in ("0", "false", "off")
        elif lt == "sectPr":
            s_type = ""
            for s_ch in sub:
                if _local_tag(s_ch.tag) == "type":
                    s_type = _read_attr(s_ch, "val").strip().lower()
                    break
            if not s_type or s_type in ("nextpage", "oddpage", "evenpage"):
                res["sect_page_break"] = True
    return res


def _parse_styles_map(
    zf: zipfile.ZipFile,
    names: set,
    theme_colors: Dict[str, str],
    theme_fonts: Optional[Dict[str, str]] = None,
) -> Tuple[dict, Dict[str, dict]]:
    """word/styles.xml içinden docDefaults ve basedOn miras zinciri çözülmüş stil sözlüklerini döndürür."""
    defaults = {"ppr": {}, "rpr": {}}
    raw_styles: Dict[str, dict] = {}
    if "word/styles.xml" not in names:
        return defaults, raw_styles
    raw = _read_zip_member_limited(zf, "word/styles.xml", 4 * 1024 * 1024)
    if not raw:
        return defaults, raw_styles
    try:
        root = ET.fromstring(raw)
        for child in root:
            lt = _local_tag(child.tag)
            if lt == "docDefaults":
                for d_sub in child:
                    if _local_tag(d_sub.tag) == "rPrDefault":
                        for rpr_n in d_sub:
                            if _local_tag(rpr_n.tag) == "rPr":
                                defaults["rpr"] = _extract_rpr_dict(rpr_n, theme_colors, theme_fonts=theme_fonts)
                    elif _local_tag(d_sub.tag) == "pPrDefault":
                        for ppr_n in d_sub:
                            if _local_tag(ppr_n.tag) == "pPr":
                                defaults["ppr"] = _extract_ppr_dict(ppr_n, theme_colors, theme_fonts=theme_fonts)
            elif lt == "style":
                sid = _read_attr(child, "styleId")
                if not sid:
                    continue
                s_name = ""
                based_on = ""
                ppr_d: dict = {}
                rpr_d: dict = {}
                tbl_borders_d: Dict[str, Tuple[str, int]] = {}
                tbl_shd_hex, tbl_conds = extract_tbl_style_conditionals(
                    child,
                    theme_colors,
                    theme_fonts=theme_fonts,
                    extract_shd_fn=_extract_shd_hex,
                    extract_rpr_fn=_extract_rpr_dict,
                    extract_borders_fn=_extract_borders_spec_map,
                )
                for sub in child:
                    slt = _local_tag(sub.tag)
                    if slt == "name":
                        s_name = _read_attr(sub, "val")
                    elif slt == "basedOn":
                        based_on = _read_attr(sub, "val")
                    elif slt == "pPr":
                        ppr_d = _extract_ppr_dict(sub, theme_colors, theme_fonts=theme_fonts)
                    elif slt == "rPr":
                        rpr_d = _extract_rpr_dict(sub, theme_colors, theme_fonts=theme_fonts)
                    elif slt == "tblPr":
                        for tb_sub in sub:
                            if _local_tag(tb_sub.tag) == "tblBorders":
                                tbl_borders_d = _extract_borders_spec_map(tb_sub, theme_colors)
                raw_styles[sid] = {
                    "name": s_name,
                    "based_on": based_on,
                    "ppr": ppr_d,
                    "rpr": rpr_d,
                    "tbl_borders": tbl_borders_d,
                    "tbl_shd": tbl_shd_hex,
                    "tbl_conds": tbl_conds,
                }
    except ET.ParseError:
        pass

    resolved: Dict[str, dict] = {}

    def _resolve_one(sid: str, seen: set) -> dict:
        if sid in resolved:
            return resolved[sid]
        if sid not in raw_styles or sid in seen:
            return {"name": "", "ppr": dict(defaults["ppr"]), "rpr": dict(defaults["rpr"]), "tbl_borders": {}, "tbl_shd": "", "tbl_conds": {}}
        seen.add(sid)
        cur = raw_styles[sid]
        parent = (
            _resolve_one(cur["based_on"], seen)
            if cur["based_on"]
            else {"ppr": defaults["ppr"], "rpr": defaults["rpr"], "tbl_borders": {}, "tbl_shd": "", "tbl_conds": {}}
        )
        merged_ppr = dict(parent["ppr"])
        merged_ppr.update(cur["ppr"])
        merged_rpr = dict(parent["rpr"])
        merged_rpr.update(cur["rpr"])
        merged_tbl_b = dict(parent.get("tbl_borders") or {})
        merged_tbl_b.update(cur.get("tbl_borders") or {})
        merged_conds = {k: {"bg_hex": v.get("bg_hex", ""), "rpr": dict(v.get("rpr") or {}), "borders": dict(v.get("borders") or {})} for k, v in (parent.get("tbl_conds") or {}).items()}
        for ck, cv in (cur.get("tbl_conds") or {}).items():
            dst = merged_conds.setdefault(ck, {"bg_hex": "", "rpr": {}, "borders": {}})
            if cv.get("bg_hex"):
                dst["bg_hex"] = cv["bg_hex"]
            if cv.get("rpr"):
                dst["rpr"].update(cv["rpr"])
            if cv.get("borders"):
                dst["borders"].update(cv["borders"])
        out = {
            "name": cur["name"] or sid,
            "ppr": merged_ppr,
            "rpr": merged_rpr,
            "tbl_borders": merged_tbl_b,
            "tbl_shd": cur.get("tbl_shd") or parent.get("tbl_shd") or "",
            "tbl_conds": merged_conds,
        }
        resolved[sid] = out
        return out

    for s_id in list(raw_styles.keys()):
        _resolve_one(s_id, set())
    return defaults, resolved


def _extract_drawing_align(node, w_px: int = 0) -> str:
    """<w:drawing> veya <w:pict> içindeki konum/hizalama (<wp:anchor>/<v:shape>) bilgisinden 'center'/'right'/'left' veya '' döndürür."""
    if node is None:
        return ""
    for sub in node.iter():
        lt = _local_tag(sub.tag)
        if lt == "positionH":
            for ph_ch in sub:
                plt = _local_tag(ph_ch.tag)
                if plt == "align":
                    al = str(ph_ch.text or "").strip().lower()
                    if al in ("left", "center", "right"):
                        return al
                elif plt == "posOffset":
                    try:
                        offset_px = float(int(str(ph_ch.text or "0").strip())) / 9525.0
                    except (TypeError, ValueError):
                        offset_px = 0.0
                    if offset_px >= 60.0:
                        eff_w = float(max(0, int(w_px or 0)))
                        if offset_px + eff_w >= 496.0 and offset_px >= 217.0:
                            return "right"
                        if abs((offset_px + eff_w / 2.0) - 310.0) <= 100.0:
                            return "center"
        elif lt in ("shape", "imagedata"):
            st = str(_read_attr(sub, "style") or "").lower().replace(" ", "")
            if not st:
                continue
            if "mso-position-horizontal:right" in st or "float:right" in st:
                return "right"
            if "mso-position-horizontal:center" in st or ("margin-left:auto" in st and "margin-right:auto" in st):
                return "center"
    return ""


def _extract_drawing_float_info(node, w_px: int = 0) -> Tuple[bool, str, int, int]:
    """<w:drawing> içindeki <wp:anchor> ve wrap/konum düğümlerinden (is_floating, align, pos_h_px, pos_v_px) döndürür."""
    if node is None:
        return False, "", 0, 0
    is_floating = False
    pos_h_px = 0
    pos_v_px = 0
    wrap_tags = ("wrapNone", "wrapSquare", "wrapTight", "wrapThrough")
    for sub in node.iter():
        if _local_tag(sub.tag) == "anchor":
            for a_ch in sub:
                alt = _local_tag(a_ch.tag)
                if alt in wrap_tags:
                    is_floating = True
                elif alt == "positionH":
                    for ph_ch in a_ch:
                        if _local_tag(ph_ch.tag) == "posOffset":
                            try:
                                pos_h_px = int(round(int(str(ph_ch.text or "0").strip()) / 9525.0))
                            except (TypeError, ValueError):
                                pass
                elif alt == "positionV":
                    for pv_ch in a_ch:
                        if _local_tag(pv_ch.tag) == "posOffset":
                            try:
                                pos_v_px = int(round(int(str(pv_ch.text or "0").strip()) / 9525.0))
                            except (TypeError, ValueError):
                                pass
            break
    align = _extract_drawing_align(node, w_px)
    return is_floating, align, pos_h_px, pos_v_px


def _extract_section_page_box_px(body_elem) -> Tuple[int, int]:
    """Belge gövdesindeki <w:sectPr> sayfa boyutu ve kenar boşluklarından yazdırılabilir (genişlik, yükseklik) px döndürür."""
    if body_elem is None:
        return 602, 930
    sect_node = None
    for ch in body_elem:
        if _local_tag(ch.tag) == "sectPr":
            sect_node = ch
    if sect_node is None:
        for ch in reversed(list(body_elem)):
            if _local_tag(ch.tag) == "p":
                for p_ch in ch:
                    if _local_tag(p_ch.tag) == "pPr":
                        for s_ch in p_ch:
                            if _local_tag(s_ch.tag) == "sectPr":
                                sect_node = s_ch
                                break
                    if sect_node is not None:
                        break
            if sect_node is not None:
                break
    if sect_node is None:
        return 602, 930
    pg_w, pg_h = 11906, 16838
    m_top, m_bot, m_left, m_right = 1440, 1440, 1440, 1440
    for sub in sect_node:
        lt = _local_tag(sub.tag)
        if lt == "pgSz":
            try:
                pg_w = int(_read_attr(sub, "w") or pg_w)
                pg_h = int(_read_attr(sub, "h") or pg_h)
            except (TypeError, ValueError):
                pass
        elif lt == "pgMar":
            try:
                m_top = int(_read_attr(sub, "top") or m_top)
                m_bot = int(_read_attr(sub, "bottom") or m_bot)
                m_left = int(_read_attr(sub, "left") or m_left)
                m_right = int(_read_attr(sub, "right") or m_right)
            except (TypeError, ValueError):
                pass
    body_w = max(320, min(1400, int(round((pg_w - m_left - m_right) / 15.0))))
    body_h = max(400, min(1800, int(round((pg_h - m_top - m_bot) / 15.0))))
    return body_w, body_h
