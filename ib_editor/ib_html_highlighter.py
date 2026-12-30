"""Python standart kütüphanesiyle HTML, gömülü CSS ve JavaScript sözdizimi renklendirme motoru."""

from dataclasses import dataclass
import re
from typing import Dict, Iterable, List, Optional, Tuple

DARK_HTML_SYNTAX_THEME: Dict[str, str] = {
    "comment": "#6a9955",
    "doctype": "#c586c0",
    "tag_bracket": "#808080",
    "tag_name": "#569cd6",
    "attr_name": "#9cdcfe",
    "attr_value": "#ce9178",
    "entity": "#d7ba7d",
    "css_selector": "#d7ba7d",
    "css_prop": "#9cdcfe",
    "css_value": "#ce9178",
    "css_color": "#4ec9b0",
    "css_number": "#b5cea8",
    "js_keyword": "#c586c0",
    "js_string": "#ce9178",
    "js_number": "#b5cea8",
    "js_comment": "#6a9955",
    "js_func": "#dcdcaa",
}

LIGHT_HTML_SYNTAX_THEME: Dict[str, str] = {
    "comment": "#008000",
    "doctype": "#7e22ce",
    "tag_bracket": "#64748b",
    "tag_name": "#1d4ed8",
    "attr_name": "#0369a1",
    "attr_value": "#b45309",
    "entity": "#9333ea",
    "css_selector": "#7c2d12",
    "css_prop": "#0369a1",
    "css_value": "#15803d",
    "css_color": "#0f766e",
    "css_number": "#0e7490",
    "js_keyword": "#7e22ce",
    "js_string": "#b45309",
    "js_number": "#0e7490",
    "js_comment": "#008000",
    "js_func": "#1e40af",
}

JS_KEYWORDS = frozenset({
    "as", "async", "await", "break", "case", "catch", "class", "const", "continue",
    "debugger", "default", "delete", "do", "else", "export", "extends", "false",
    "finally", "for", "from", "function", "if", "import", "in", "instanceof", "let",
    "new", "null", "of", "return", "static", "super", "switch", "this", "throw",
    "true", "try", "typeof", "undefined", "var", "void", "while", "with", "yield",
})

_STYLE_BLOCK_RE = re.compile(r"(<style\b[^>]*>)([\s\S]*?)(</style\s*>)", re.IGNORECASE)
_SCRIPT_BLOCK_RE = re.compile(r"(<script\b[^>]*>)([\s\S]*?)(</script\s*>)", re.IGNORECASE)
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_DOCTYPE_RE = re.compile(r"<!DOCTYPE\b[^>]*>", re.IGNORECASE)
_HTML_TAG_RE = re.compile(r"</?[a-zA-Z][\w:-]*(?:\s+(?:[^>'\"\s]+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+))?))*\s*/?>")
_ATTR_RE = re.compile(r"""([a-zA-Z_:][\w:.-]*)(\s*=\s*)("[^"]*"|'[^']*'|[^\s"'=<>`]+)""")
_ENTITY_RE = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z][\w]+);")

_CSS_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_CSS_PROP_RE = re.compile(r"([a-zA-Z-]{2,})(\s*:\s*)([^;{}]+)")
_CSS_SELECTOR_RE = re.compile(r"([^{};/*]+)(?=\s*\{)")
_CSS_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)")
_CSS_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?(?:px|em|rem|%|vh|vw|s|ms|deg|fr)?\b")

_JS_TOKEN_RE = re.compile(
    r"(?P<comment>//[^\n]*|/\*[\s\S]*?\*/)"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)"
    r"|(?P<number>\b\d+(?:\.\d+)?\b)"
    r"|(?P<word>\b[a-zA-Z_$][\w$]*\b)"
)


@dataclass(frozen=True)
class HighlightToken:
    """Belirli bir karakter aralığına uygulanacak sözdizimi renk etiketi."""

    tag: str
    start: int
    end: int


def _tokenize_css(text: str, base_offset: int, out: List[HighlightToken]) -> None:
    """CSS blok içeriğini yorum, seçici, özellik, değer, renk ve sayı tokenlarına ayırır."""
    comment_spans: List[Tuple[int, int]] = []
    for m in _CSS_COMMENT_RE.finditer(text):
        out.append(HighlightToken("css_comment" if False else "comment", base_offset + m.start(), base_offset + m.end()))
        comment_spans.append((m.start(), m.end()))

    def _in_comment(pos: int) -> bool:
        return any(s <= pos < e for s, e in comment_spans)

    for m in _CSS_SELECTOR_RE.finditer(text):
        if not _in_comment(m.start()):
            sel = m.group(1).strip()
            if sel:
                idx = m.start(1) + m.group(1).find(sel)
                out.append(HighlightToken("css_selector", base_offset + idx, base_offset + idx + len(sel)))

    for m in _CSS_PROP_RE.finditer(text):
        if _in_comment(m.start()):
            continue
        out.append(HighlightToken("css_prop", base_offset + m.start(1), base_offset + m.end(1)))
        val_start = m.start(3)
        val_text = m.group(3)
        out.append(HighlightToken("css_value", base_offset + val_start, base_offset + m.end(3)))
        for cm in _CSS_COLOR_RE.finditer(val_text):
            out.append(HighlightToken("css_color", base_offset + val_start + cm.start(), base_offset + val_start + cm.end()))
        for nm in _CSS_NUM_RE.finditer(val_text):
            out.append(HighlightToken("css_number", base_offset + val_start + nm.start(), base_offset + val_start + nm.end()))


def _tokenize_js(text: str, base_offset: int, out: List[HighlightToken]) -> None:
    """JavaScript blok içeriğini yorum, metin, sayı, anahtar kelime ve fonksiyon çağrısına ayırır."""
    length = len(text)
    for m in _JS_TOKEN_RE.finditer(text):
        kind = m.lastgroup
        s = base_offset + m.start()
        e = base_offset + m.end()
        if kind == "comment":
            out.append(HighlightToken("js_comment", s, e))
        elif kind == "string":
            out.append(HighlightToken("js_string", s, e))
        elif kind == "number":
            out.append(HighlightToken("js_number", s, e))
        elif kind == "word":
            word = m.group("word")
            if word in JS_KEYWORDS:
                out.append(HighlightToken("js_keyword", s, e))
            else:
                after = m.end()
                while after < length and text[after] in " \t":
                    after += 1
                if after < length and text[after] == "(":
                    out.append(HighlightToken("js_func", s, e))


def _tokenize_html_tag(tag_text: str, base_offset: int, out: List[HighlightToken]) -> None:
    """Tek bir HTML açılış/kapanış etiketini ayraç, etiket adı, nitelik ve değerlere böler."""
    if not tag_text:
        return
    is_close = tag_text.startswith("</")
    lead_len = 2 if is_close else 1
    out.append(HighlightToken("tag_bracket", base_offset, base_offset + lead_len))
    name_m = re.match(r"[a-zA-Z][\w:-]*", tag_text[lead_len:])
    if name_m:
        ns = base_offset + lead_len + name_m.start()
        ne = base_offset + lead_len + name_m.end()
        out.append(HighlightToken("tag_name", ns, ne))
        attr_offset = lead_len + name_m.end()
    else:
        attr_offset = lead_len

    close_len = 2 if tag_text.endswith("/>") else 1
    close_start = len(tag_text) - close_len
    if close_start > attr_offset:
        for am in _ATTR_RE.finditer(tag_text[attr_offset:close_start]):
            a_base = base_offset + attr_offset
            out.append(HighlightToken("attr_name", a_base + am.start(1), a_base + am.end(1)))
            out.append(HighlightToken("attr_value", a_base + am.start(3), a_base + am.end(3)))
    out.append(HighlightToken("tag_bracket", base_offset + close_start, base_offset + len(tag_text)))


def tokenize_html_document(source: str) -> List[HighlightToken]:
    """Tam HTML metnini (gömülü CSS ve JS blokları dahil) sıralı HighlightToken listesine dönüştürür."""
    text = str(source or "")
    if not text:
        return []
    tokens: List[HighlightToken] = []
    reserved: List[Tuple[int, int]] = []

    for pat, inner_fn in ((_STYLE_BLOCK_RE, _tokenize_css), (_SCRIPT_BLOCK_RE, _tokenize_js)):
        for m in pat.finditer(text):
            _tokenize_html_tag(m.group(1), m.start(1), tokens)
            inner_fn(m.group(2), m.start(2), tokens)
            _tokenize_html_tag(m.group(3), m.start(3), tokens)
            reserved.append((m.start(), m.end()))

    def _is_reserved(s: int, e: int) -> bool:
        return any(rs <= s and e <= re_ for rs, re_ in reserved) or any(not (e <= rs or s >= re_) for rs, re_ in reserved)

    for cm in _HTML_COMMENT_RE.finditer(text):
        if not _is_reserved(cm.start(), cm.end()):
            tokens.append(HighlightToken("comment", cm.start(), cm.end()))
            reserved.append((cm.start(), cm.end()))

    for dm in _DOCTYPE_RE.finditer(text):
        if not _is_reserved(dm.start(), dm.end()):
            tokens.append(HighlightToken("doctype", dm.start(), dm.end()))
            reserved.append((dm.start(), dm.end()))

    for tm in _HTML_TAG_RE.finditer(text):
        if not _is_reserved(tm.start(), tm.end()):
            _tokenize_html_tag(tm.group(0), tm.start(), tokens)

    for em in _ENTITY_RE.finditer(text):
        if not _is_reserved(em.start(), em.end()):
            tokens.append(HighlightToken("entity", em.start(), em.end()))

    tokens.sort(key=lambda t: (t.start, t.end))
    return tokens


def configure_html_highlight_tags(text_widget, is_dark: bool = True) -> Dict[str, str]:
    """Verilen Tk Text bileşenine HTML/CSS/JS sözdizimi renk etiketlerini uygular."""
    palette = DARK_HTML_SYNTAX_THEME if is_dark else LIGHT_HTML_SYNTAX_THEME
    for tag_name, fg_color in palette.items():
        text_widget.tag_configure(f"html_{tag_name}", foreground=fg_color)
    return palette


def apply_html_highlighting(
    text_widget,
    source: Optional[str] = None,
    is_dark: bool = True,
    tokens: Optional[Iterable[HighlightToken]] = None,
) -> int:
    """Tk Text bileşenindeki HTML içeriğini renklendirir ve uygulanan token sayısını döndürür."""
    palette = configure_html_highlight_tags(text_widget, is_dark=is_dark)
    content = source if source is not None else text_widget.get("1.0", "end-1c")
    for tag_name in palette:
        text_widget.tag_remove(f"html_{tag_name}", "1.0", "end")

    tok_list = list(tokens) if tokens is not None else tokenize_html_document(content)
    for tok in tok_list:
        text_widget.tag_add(f"html_{tok.tag}", f"1.0 + {tok.start} chars", f"1.0 + {tok.end} chars")
    return len(tok_list)
