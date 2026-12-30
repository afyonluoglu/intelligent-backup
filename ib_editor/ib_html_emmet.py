"""HTML Editör için Emmet benzeri hızlı şablon kısaltma genişletici (!, ul>li*5, div.card>h2+p vb.)."""

import re
from typing import List, Optional, Tuple

from ib_editor.ib_html_dom_parser import VOID_HTML_TAGS

_HTML5_BOILERPLATE = """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Belge</title>
</head>
<body>
    
</body>
</html>"""

_SIMPLE_TAG_RE = re.compile(
    r"^(?P<tag>[a-zA-Z][\w-]*)?"
    r"(?P<mods>(?:[#.][a-zA-Z_][\w-]*)*)"
    r"(?:\*(?P<count>\d{1,2}))?$"
)
_ABBR_CHAR_RE = re.compile(r"[a-zA-Z0-9_#.*>+!-]+$")


def _parse_single_token(token: str) -> Optional[Tuple[str, str, List[str], int]]:
    """Tek bir Emmet düğümünü (tag, id, class_list, repeat_count) olarak çözümler."""
    raw = str(token or "").strip()
    if not raw:
        return None
    m = _SIMPLE_TAG_RE.match(raw)
    if not m:
        return None
    tag = (m.group("tag") or "div").lower()
    mods = m.group("mods") or ""
    count = int(m.group("count") or "1")
    if count < 1 or count > 50:
        return None

    node_id = ""
    classes: List[str] = []
    for mm in re.finditer(r"([#.])([a-zA-Z_][\w-]*)", mods):
        if mm.group(1) == "#":
            node_id = mm.group(2)
        else:
            classes.append(mm.group(2))
    return tag, node_id, classes, count


def _render_element(tag: str, node_id: str, classes: List[str], inner: str = "", indent: str = "") -> str:
    """Tek bir HTML öğesini nitelikleri ve iç metniyle üretir."""
    attrs = []
    if node_id:
        attrs.append(f'id="{node_id}"')
    if classes:
        attrs.append(f'class="{" ".join(classes)}"')
    attr_str = (" " + " ".join(attrs)) if attrs else ""
    if tag in VOID_HTML_TAGS:
        return f"{indent}<{tag}{attr_str} />"
    if "\n" in inner:
        return f"{indent}<{tag}{attr_str}>\n{inner}\n{indent}</{tag}>"
    return f"{indent}<{tag}{attr_str}>{inner}</{tag}>"


def expand_emmet_abbreviation(abbr: str, indent_step: str = "    ") -> Optional[str]:
    """Emmet benzeri kısaltmayı HTML metnine dönüştürür; geçersizse None döndürür."""
    expr = str(abbr or "").strip()
    if not expr:
        return None
    if expr == "!":
        return _HTML5_BOILERPLATE

    # En az bir yapısal operatör veya bilinen tekil etiket varsa genişlet
    levels = expr.split(">")
    if len(levels) > 8:
        return None

    parsed_levels: List[List[Tuple[str, str, List[str], int]]] = []
    for lvl in levels:
        siblings = lvl.split("+")
        group: List[Tuple[str, str, List[str], int]] = []
        for sib in siblings:
            p = _parse_single_token(sib)
            if p is None:
                return None
            group.append(p)
        parsed_levels.append(group)

    def _build_level(idx: int) -> str:
        indent = indent_step * idx
        group = parsed_levels[idx]
        is_last = idx == len(parsed_levels) - 1
        lines: List[str] = []
        for s_idx, (tag, node_id, classes, count) in enumerate(group):
            for _ in range(count):
                if not is_last and s_idx == len(group) - 1:
                    child_html = _build_level(idx + 1)
                    lines.append(_render_element(tag, node_id, classes, inner=child_html, indent=indent))
                else:
                    lines.append(_render_element(tag, node_id, classes, inner="", indent=indent))
        return "\n".join(lines)

    return _build_level(0)


def extract_emmet_before_cursor(line_before_cursor: str) -> Optional[str]:
    """Satırda imleçten hemen önceki Emmet kısaltma adayını döndürür."""
    text = str(line_before_cursor or "")
    m = _ABBR_CHAR_RE.search(text)
    if not m:
        return None
    cand = m.group(0)
    # Normal HTML etiketleri veya metin ortası olmaması için sade kural
    if cand == "!" or any(ch in cand for ch in (">", "+", "*", ".", "#")):
        return cand
    return None
