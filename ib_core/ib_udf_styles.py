"""UDF (.udf) Java ARGB renk dönüşümü, <styles> kalıtım çözümleyici ve <pageFormat> ayrıştırıcısı."""

from dataclasses import dataclass

_PT_TO_PX = 96.0 / 72.0

_MEDIA_SIZE_PT = {
    "1": (595.28, 841.89),  # A4
    "2": (419.53, 595.28),  # A5
    "3": (612.0, 792.0),    # Letter
    "4": (612.0, 1008.0),   # Legal
}


def java_argb_to_hex(val) -> str:
    """Java 32-bit imzalı ARGB tam sayısını (ör. -65536) '#rrggbb' hex rengine dönüştürür."""
    if val is None or val == "":
        return ""
    raw_str = str(val).strip()
    if not raw_str:
        return ""
    if raw_str.startswith("#"):
        return raw_str.lower() if len(raw_str) in (4, 7) else ""
    try:
        num = int(raw_str)
    except ValueError:
        return ""
    unsigned = num & 0xFFFFFFFF
    alpha = (unsigned >> 24) & 0xFF
    if alpha == 0 and num == 0:
        return ""
    r = (unsigned >> 16) & 0xFF
    g = (unsigned >> 8) & 0xFF
    b = unsigned & 0xFF
    return f"#{r:02x}{g:02x}{b:02x}"


def _safe_float(val, default: float = 0.0) -> float:
    """Metin veya sayı değerini hata fırlatmadan ondalık sayıya çevirir."""
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return default


_TAB_ALIGN_MAP = {
    "0": "left",
    "1": "right",
    "2": "center",
    "4": "numeric",
}


def parse_udf_tab_set(raw_val) -> tuple:
    """UDF TabSet özniteliğini (ör. '28.0:0:0,140.0:1:0') sıralı (pos_pt, hizalama) demetlerine dönüştürür."""
    text = str(raw_val or "").strip()
    if not text:
        return ()
    parsed = []
    for chunk in text.replace(";", ",").split(","):
        item = chunk.strip()
        if not item:
            continue
        parts = item.split(":")
        pos_pt = _safe_float(parts[0], -1.0)
        if pos_pt <= 0.0:
            continue
        align_code = parts[1].strip() if len(parts) > 1 else "0"
        parsed.append((pos_pt, _TAB_ALIGN_MAP.get(align_code, "left")))
    if not parsed:
        return ()
    parsed.sort(key=lambda t: t[0])
    stops = []
    last_pos = -1.0
    for pos_pt, align_str in parsed:
        if pos_pt <= last_pos + 0.01:
            continue
        stops.append((pos_pt, align_str))
        last_pos = pos_pt
    return tuple(stops)


def _safe_bool(val):
    """XML boolean metnini True/False veya belirtilmediyse None olarak döndürür."""
    if val is None:
        return None
    low = str(val).strip().lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    return None


def _local_tag(tag) -> str:
    """XML etiketinden namespace önekini temizleyip küçük harfli adını döndürür."""
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1].lower()


@dataclass
class UdfPageFormat:
    """UDF <pageFormat> sayfa boyutu, yönelim ve kenar boşluğu ayarlarını punto cinsinden tutar."""

    media_size_name: str = "1"
    orientation: str = "portrait"
    left_margin_pt: float = 70.87
    right_margin_pt: float = 70.87
    top_margin_pt: float = 70.87
    bottom_margin_pt: float = 70.87
    header_offset_pt: float = 20.0
    footer_offset_pt: float = 20.0

    @property
    def page_width_pt(self) -> float:
        """Yönelime göre sayfa genişliğini punto cinsinden döndürür."""
        w, h = _MEDIA_SIZE_PT.get(str(self.media_size_name), _MEDIA_SIZE_PT["1"])
        return h if self.orientation == "landscape" else w

    @property
    def page_height_pt(self) -> float:
        """Yönelime göre sayfa yüksekliğini punto cinsinden döndürür."""
        w, h = _MEDIA_SIZE_PT.get(str(self.media_size_name), _MEDIA_SIZE_PT["1"])
        return w if self.orientation == "landscape" else h

    @property
    def body_width_px(self) -> int:
        """Kenar boşlukları çıkarılmış gövde genişliğini 96 DPI piksel cinsinden döndürür."""
        body_pt = max(180.0, self.page_width_pt - self.left_margin_pt - self.right_margin_pt)
        return int(round(body_pt * _PT_TO_PX))

    @property
    def body_height_px(self) -> int:
        """Kenar boşlukları çıkarılmış gövde yüksekliğini 96 DPI piksel cinsinden döndürür."""
        body_pt = max(240.0, self.page_height_pt - self.top_margin_pt - self.bottom_margin_pt)
        return int(round(body_pt * _PT_TO_PX))


def parse_udf_page_format(root) -> UdfPageFormat:
    """Kök <template> içindeki <properties><pageFormat .../></properties> ayarlarını ayrıştırır."""
    pf = UdfPageFormat()
    if root is None:
        return pf
    for elem in root.iter():
        if _local_tag(elem.tag) == "pageformat":
            a = elem.attrib
            pf.media_size_name = str(a.get("mediaSizeName", "1") or "1")
            pf.orientation = "landscape" if str(a.get("paperOrientation", "1")) == "2" else "portrait"
            pf.left_margin_pt = _safe_float(a.get("leftMargin"), pf.left_margin_pt)
            pf.right_margin_pt = _safe_float(a.get("rightMargin"), pf.right_margin_pt)
            pf.top_margin_pt = _safe_float(a.get("topMargin"), pf.top_margin_pt)
            pf.bottom_margin_pt = _safe_float(a.get("bottomMargin"), pf.bottom_margin_pt)
            pf.header_offset_pt = _safe_float(a.get("headerFOffset"), pf.header_offset_pt)
            pf.footer_offset_pt = _safe_float(a.get("footerFOffset"), pf.footer_offset_pt)
            break
    return pf


def _extract_style_dict(attrib: dict) -> dict:
    """Tek bir XML öznitelik sözlüğünden tanımlı stil özelliklerini normalize ederek çıkarır."""
    out = {}
    if not attrib:
        return out
    fam = str(attrib.get("family", "") or "").strip()
    if fam:
        out["family"] = fam
    if "size" in attrib:
        sz = _safe_float(attrib.get("size"), 0.0)
        if sz > 0:
            out["size"] = int(round(sz))
    for k in ("bold", "italic", "underline"):
        bv = _safe_bool(attrib.get(k))
        if bv is not None:
            out[k] = bv
    fg = java_argb_to_hex(attrib.get("foreground"))
    if fg:
        out["fg_hex"] = fg
    bg = java_argb_to_hex(attrib.get("background"))
    if bg:
        out["bg_hex"] = bg
    for xml_k, py_k in (
        ("FirstLineIndent", "first_line_indent_pt"),
        ("Hanging", "hanging_pt"),
        ("LeftIndent", "left_indent_pt"),
        ("RightIndent", "right_indent_pt"),
        ("LineSpacing", "line_spacing"),
        ("SpaceAbove", "space_above_pt"),
        ("SpaceBelow", "space_below_pt"),
    ):
        if xml_k in attrib:
            out[py_k] = _safe_float(attrib.get(xml_k), 0.0)
    if "TabSet" in attrib:
        stops = parse_udf_tab_set(attrib.get("TabSet"))
        if stops:
            out["tab_stops"] = stops
    return out


def parse_udf_styles_map(root) -> dict:
    """Kök <template> içindeki <styles><style .../></styles> tanımlarını ad bazlı sözlüğe çıkarır."""
    styles_map = {}
    if root is None:
        return styles_map
    for child in root:
        if _local_tag(child.tag) == "styles":
            for st in child:
                if _local_tag(st.tag) == "style":
                    name = str(st.attrib.get("name", "") or "").strip()
                    if name:
                        styles_map[name] = _extract_style_dict(st.attrib)
            break
    return styles_map


def resolve_paragraph_style(para_attrib: dict, styles_map: dict, root_resolver: str = "hvl-default") -> dict:
    """Paragraf için default -> root_resolver -> paragraf resolver -> doğrudan öznitelik kalıtımını çözer."""
    merged = {}
    p_res = str((para_attrib or {}).get("resolver", "") or "").strip()
    for s_name in ("default", root_resolver, p_res):
        if s_name and s_name in styles_map:
            merged.update(styles_map[s_name])
    merged.update(_extract_style_dict(para_attrib or {}))
    return merged


def resolve_run_style(run_attrib: dict, para_attrib: dict, styles_map: dict, root_resolver: str = "hvl-default") -> dict:
    """Metin run'ı için paragraf kalıtımı -> run resolver -> doğrudan run öznitelik kalıtımını çözer."""
    merged = resolve_paragraph_style(para_attrib, styles_map, root_resolver=root_resolver)
    r_res = str((run_attrib or {}).get("resolver", "") or "").strip()
    if r_res and r_res in styles_map:
        merged.update(styles_map[r_res])
    merged.update(_extract_style_dict(run_attrib or {}))
    return merged
