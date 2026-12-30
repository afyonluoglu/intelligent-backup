"""Python standart kütüphanesiyle CSS ayrıştırıcı, renk yakalayıcı, palet çıkarıcı ve toplu renk değiştirici."""

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple

NAMED_CSS_COLORS: Dict[str, str] = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000",
    "blue": "#0000ff", "yellow": "#ffff00", "cyan": "#00ffff", "magenta": "#ff00ff",
    "gray": "#808080", "grey": "#808080", "orange": "#ffa500", "purple": "#800080",
    "pink": "#ffc0cb", "brown": "#a52a2a", "navy": "#000080", "teal": "#008080",
    "olive": "#808000", "maroon": "#800000", "silver": "#c0c0c0", "gold": "#ffd700",
    "crimson": "#dc143c", "coral": "#ff7f50", "indigo": "#4b0082", "violet": "#ee82ee",
    "tomato": "#ff6347", "salmon": "#fa8072", "khaki": "#f0e68c", "aqua": "#00ffff",
    "lime": "#00ff00", "beige": "#f5f5dc", "slategray": "#708090", "transparent": "",
}

_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>([\s\S]*?)</style\s*>", re.IGNORECASE)
_INLINE_STYLE_RE = re.compile(r"""style\s*=\s*("([^"]*)"|'([^']*)')""", re.IGNORECASE)
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
_RGB_RE = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*[\d.]+)?\s*\)", re.IGNORECASE)
_HSL_RE = re.compile(r"hsla?\([^)]*\)", re.IGNORECASE)
_COLOR_MATCH_RE = re.compile(
    r"(#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CssColorMatch:
    """HTML/CSS kaynağı içinde tespit edilen tek bir renk ifadesi ve konumu."""

    raw: str
    normalized_hex: str
    start: int
    end: int


def normalize_css_color_to_hex(raw: str) -> Optional[str]:
    """Hex, rgb(...) veya bilinen CSS renk adını '#rrggbb' biçimine çevirir."""
    text = str(raw or "").strip()
    if not text:
        return None
    low = text.lower()
    if low in NAMED_CSS_COLORS:
        val = NAMED_CSS_COLORS[low]
        return val or None
    if low.startswith("#"):
        digits = low[1:]
        if len(digits) == 3 and all(c in "0123456789abcdef" for c in digits):
            return "#" + "".join(c * 2 for c in digits)
        if len(digits) in (6, 8) and all(c in "0123456789abcdef" for c in digits):
            return "#" + digits[:6]
        return None
    rgb_m = _RGB_RE.fullmatch(text)
    if rgb_m:
        r, g, b = (max(0, min(255, int(rgb_m.group(i)))) for i in (1, 2, 3))
        return f"#{r:02x}{g:02x}{b:02x}"
    return None


def find_css_colors_in_text(source: str) -> List[CssColorMatch]:
    """Verilen HTML veya CSS metnindeki tüm hex/rgb/hsl renk ifadelerini konumlarıyla döndürür."""
    text = str(source or "")
    matches: List[CssColorMatch] = []
    for m in _COLOR_MATCH_RE.finditer(text):
        raw = m.group(1)
        hex_val = normalize_css_color_to_hex(raw) or ""
        matches.append(CssColorMatch(raw=raw, normalized_hex=hex_val, start=m.start(1), end=m.end(1)))
    return matches


def extract_document_color_palette(source: str) -> List[Dict[str, object]]:
    """HTML belgesindeki <style> ve style='...' alanlarından benzersiz renk paletini kullanım sayısıyla çıkarır."""
    text = str(source or "")
    counts: Dict[str, Dict[str, object]] = {}

    def _scan_fragment(fragment: str) -> None:
        for match in find_css_colors_in_text(fragment):
            key = match.normalized_hex or match.raw.lower()
            if key not in counts:
                counts[key] = {"color": match.normalized_hex or match.raw, "raw": match.raw, "count": 0}
            counts[key]["count"] = int(counts[key]["count"]) + 1

    for m in _STYLE_BLOCK_RE.finditer(text):
        _scan_fragment(m.group(1))
    for m in _INLINE_STYLE_RE.finditer(text):
        _scan_fragment(m.group(2) if m.group(2) is not None else (m.group(3) or ""))

    palette = list(counts.values())
    palette.sort(key=lambda item: (-int(item["count"]), str(item["color"])))
    return palette


def replace_color_in_document(source: str, old_color: str, new_color: str) -> Tuple[str, int]:
    """Belgedeki tüm eşleşen CSS renk değerlerini (normalize hex üzerinden) yeni renkle değiştirir."""
    target_hex = normalize_css_color_to_hex(old_color) or str(old_color or "").strip().lower()
    replacement = normalize_css_color_to_hex(new_color) or str(new_color or "").strip()
    if not target_hex or not replacement:
        return str(source or ""), 0

    text = str(source or "")
    replaced = 0

    def _sub(match: re.Match) -> str:
        nonlocal replaced
        raw = match.group(1)
        norm = normalize_css_color_to_hex(raw) or raw.lower()
        if norm == target_hex:
            replaced += 1
            return replacement
        return raw

    updated = _COLOR_MATCH_RE.sub(_sub, text)
    return updated, replaced


def validate_css_blocks(source: str) -> List[Dict[str, object]]:
    """<style> bloklarında eşleşmeyen süslü parantez gibi temel CSS sözdizimi sorunlarını raporlar."""
    text = str(source or "")
    issues: List[Dict[str, object]] = []
    for m in _STYLE_BLOCK_RE.finditer(text):
        css = m.group(1)
        start_line = text.count("\n", 0, m.start(1)) + 1
        opens = css.count("{")
        closes = css.count("}")
        if opens != closes:
            issues.append({
                "severity": "error",
                "code": "unbalanced_braces",
                "message": f"<style> bloğunda süslü parantez sayısı uyuşmuyor ('{{': {opens}, '}}': {closes}).",
                "line": start_line,
            })
    return issues


_ROOT_BLOCK_RE = re.compile(r":root(?:\[data-theme=[\"']([^\"']+)[\"']\])?\s*\{([^}]*)\}", re.IGNORECASE)
_CUSTOM_PROP_DEF_RE = re.compile(r"(--[a-zA-Z0-9_-]+)\s*:\s*([^;]+)")
_VAR_FUNC_RE = re.compile(r"var\(\s*(--[a-zA-Z0-9_-]+)(?:\s*,\s*([^)]+))?\s*\)")
_HTML_DATA_THEME_RE = re.compile(r"<html\b[^>]*\bdata-theme=[\"']([^\"']+)[\"']", re.IGNORECASE)


def resolve_css_variables(source: str) -> str:
    """<style> bloklarındaki :root CSS değişkenlerini (--renk) gerçek değerleriyle değiştirir (tkinterweb uyumu için)."""
    text = str(source or "")
    if "var(" not in text or "--" not in text:
        return text

    theme_m = _HTML_DATA_THEME_RE.search(text)
    active_theme = theme_m.group(1).strip().lower() if theme_m else ""

    variables: Dict[str, str] = {}
    for sm in _STYLE_BLOCK_RE.finditer(text):
        css = sm.group(1)
        for rm in _ROOT_BLOCK_RE.finditer(css):
            block_theme = (rm.group(1) or "").strip().lower()
            if block_theme and active_theme and block_theme != active_theme:
                continue
            if block_theme and not active_theme and block_theme != "dark":
                continue
            for pm in _CUSTOM_PROP_DEF_RE.finditer(rm.group(2)):
                variables[pm.group(1).strip()] = pm.group(2).strip()

    if not variables:
        return text

    def _replace_var(match: re.Match) -> str:
        name = match.group(1).strip()
        fallback = (match.group(2) or "").strip()
        return variables.get(name, fallback if fallback else match.group(0))

    # İç içe var() kullanımları için en fazla 3 tur çözümle
    resolved = text
    for _ in range(3):
        updated = _VAR_FUNC_RE.sub(_replace_var, resolved)
        if updated == resolved:
            break
        resolved = updated
    return resolved
