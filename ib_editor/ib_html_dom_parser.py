"""Python standart kütüphanesiyle HTML DOM ayrıştırıcı, anahat, biçimlendirici, doğrulayıcı ve JS algılayıcı."""

from dataclasses import dataclass, field
from html import escape as html_escape
from html.parser import HTMLParser
import re
from typing import Dict, List, Optional, Tuple

VOID_HTML_TAGS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})
RAW_TEXT_TAGS = frozenset({"script", "style", "pre", "code", "textarea"})
OUTLINE_TAGS = frozenset({"html", "head", "body", "header", "nav", "main", "section", "article", "aside", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "form", "table"})

_INLINE_JS_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>([\s\S]*?)</script\s*>", re.IGNORECASE)
_SCRIPT_SRC_RE = re.compile(r"<script\b[^>]*\bsrc\s*=", re.IGNORECASE)
_JS_URI_RE = re.compile(r"(?:href|src|action)\s*=\s*[\"']\s*javascript:", re.IGNORECASE)


@dataclass
class HtmlNode:
    """HTML belgesindeki tek bir DOM düğümü."""

    tag: str
    attrs: Dict[str, str] = field(default_factory=dict)
    line: int = 1
    column: int = 0
    children: List["HtmlNode"] = field(default_factory=list)
    text: str = ""
    is_void: bool = False
    is_comment: bool = False
    is_doctype: bool = False


@dataclass(frozen=True)
class HtmlValidationIssue:
    """HTML doğrulama sırasında tespit edilen uyarı veya hata kaydı."""

    severity: str
    code: str
    message: str
    line: int = 1


class _DomBuilderParser(HTMLParser):
    """Standart HTMLParser üzerinde DOM ağacı ve temel etiket/id hataları üreten ayrıştırıcı."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.root = HtmlNode(tag="#document", line=1, column=0)
        self.stack: List[HtmlNode] = [self.root]
        self.issues: List[HtmlValidationIssue] = []
        self.seen_ids: Dict[str, int] = {}
        self.has_doctype: bool = False

    def handle_decl(self, decl: str) -> None:
        line, col = self.getpos()
        if decl.strip().lower().startswith("doctype"):
            self.has_doctype = True
        self.stack[-1].children.append(HtmlNode(tag=decl, line=line, column=col, is_doctype=True))

    def handle_comment(self, data: str) -> None:
        line, col = self.getpos()
        self.stack[-1].children.append(HtmlNode(tag="#comment", text=data, line=line, column=col, is_comment=True))

    def _register_id(self, attrs: Dict[str, str], line: int) -> None:
        node_id = str(attrs.get("id") or "").strip()
        if not node_id:
            return
        if node_id in self.seen_ids:
            self.issues.append(
                HtmlValidationIssue(
                    "warning",
                    "duplicate_id",
                    f"Yinelenen id='{node_id}' (ilk tanım satır {self.seen_ids[node_id]}).",
                    line=line,
                )
            )
        else:
            self.seen_ids[node_id] = line

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, col = self.getpos()
        low_tag = tag.lower()
        attr_dict = {str(k).lower(): ("" if v is None else str(v)) for k, v in attrs}
        self._register_id(attr_dict, line)
        node = HtmlNode(tag=low_tag, attrs=attr_dict, line=line, column=col, is_void=(low_tag in VOID_HTML_TAGS))
        self.stack[-1].children.append(node)
        if not node.is_void:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        line, col = self.getpos()
        low_tag = tag.lower()
        attr_dict = {str(k).lower(): ("" if v is None else str(v)) for k, v in attrs}
        self._register_id(attr_dict, line)
        node = HtmlNode(tag=low_tag, attrs=attr_dict, line=line, column=col, is_void=True)
        self.stack[-1].children.append(node)

    def handle_endtag(self, tag: str) -> None:
        line, _col = self.getpos()
        low_tag = tag.lower()
        if low_tag in VOID_HTML_TAGS:
            return
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == low_tag:
                if idx != len(self.stack) - 1:
                    unclosed = ", ".join(f"<{n.tag}>" for n in self.stack[idx + 1:])
                    self.issues.append(
                        HtmlValidationIssue(
                            "warning",
                            "unclosed_tag",
                            f"</{low_tag}> öncesinde kapatılmamış etiket(ler): {unclosed}",
                            line=line,
                        )
                    )
                del self.stack[idx:]
                return
        self.issues.append(
            HtmlValidationIssue("error", "unexpected_end_tag", f"Eşleşen açılışı olmayan kapanış etiketi: </{low_tag}>", line=line)
        )

    def handle_data(self, data: str) -> None:
        if not data:
            return
        line, col = self.getpos()
        self.stack[-1].children.append(HtmlNode(tag="#text", text=data, line=line, column=col))

    def handle_entityref(self, name: str) -> None:
        self.handle_data(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.handle_data(f"&#{name};")

    def finalize(self) -> None:
        for node in self.stack[1:]:
            self.issues.append(
                HtmlValidationIssue("warning", "unclosed_tag", f"Kapatılmamış etiket: <{node.tag}>", line=node.line)
            )


def parse_html_dom(source: str) -> Tuple[HtmlNode, List[HtmlValidationIssue], bool]:
    """HTML metnini ayrıştırıp (kök düğüm, doğrulama uyarıları, doctype_var_mi) üçlüsünü döndürür."""
    parser = _DomBuilderParser()
    parser.feed(str(source or ""))
    parser.close()
    parser.finalize()
    return parser.root, parser.issues, parser.has_doctype


def extract_html_outline(source: str) -> List[Dict[str, object]]:
    """HTML belgesindeki yapısal öğeleri (başlık, bölüm, tablo, form vb.) anahat listesi olarak çıkarır."""
    root, _issues, _has_dt = parse_html_dom(source)
    outline: List[Dict[str, object]] = []

    def _collect_text(node: HtmlNode) -> str:
        parts: List[str] = []
        if node.tag == "#text":
            return node.text
        for ch in node.children:
            if ch.tag == "#text":
                parts.append(ch.text)
            elif not ch.is_comment:
                parts.append(_collect_text(ch))
        return " ".join(" ".join(parts).split())

    def _walk(node: HtmlNode, depth: int) -> None:
        for ch in node.children:
            if ch.is_comment or ch.is_doctype or ch.tag == "#text":
                continue
            next_depth = depth
            if ch.tag in OUTLINE_TAGS:
                label = f"<{ch.tag}>"
                if ch.attrs.get("id"):
                    label += f" #{ch.attrs['id']}"
                elif ch.attrs.get("class"):
                    first_cls = ch.attrs["class"].split()[0]
                    label += f" .{first_cls}"
                if ch.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                    txt = _collect_text(ch)[:48]
                    if txt:
                        label += f" — {txt}"
                outline.append({"tag": ch.tag, "label": label, "line": ch.line, "depth": depth})
                next_depth = depth + 1
            _walk(ch, next_depth)

    _walk(root, 0)
    return outline


def extract_ids_and_classes(source: str) -> Tuple[List[str], List[str]]:
    """Otomatik tamamlama için belgede tanımlı benzersiz id ve class isimlerini döndürür."""
    root, _issues, _has_dt = parse_html_dom(source)
    ids = set()
    classes = set()

    def _walk(node: HtmlNode) -> None:
        if node.attrs.get("id"):
            ids.add(node.attrs["id"].strip())
        if node.attrs.get("class"):
            for cls in node.attrs["class"].split():
                if cls.strip():
                    classes.add(cls.strip())
        for ch in node.children:
            _walk(ch)

    _walk(root)
    return sorted(ids), sorted(classes)


def validate_html_document(source: str) -> List[HtmlValidationIssue]:
    """HTML belgesinde doctype, kapatılmamış etiket, yinelenen id ve img alt eksikliği kontrollerini yapar."""
    root, issues, has_dt = parse_html_dom(source)
    out = list(issues)
    if str(source or "").strip() and not has_dt:
        out.insert(0, HtmlValidationIssue("info", "missing_doctype", "<!DOCTYPE html> bildirimi eksik.", line=1))

    def _check_a11y(node: HtmlNode) -> None:
        if node.tag == "img" and "alt" not in node.attrs:
            out.append(HtmlValidationIssue("warning", "missing_alt", "<img> etiketinde 'alt' niteliği eksik.", line=node.line))
        for ch in node.children:
            _check_a11y(ch)

    _check_a11y(root)
    return out


def format_html_pretty(source: str, indent: str = "    ") -> str:
    """HTML metnini DOM ağacı üzerinden düzenli girintili biçime (pretty-print) dönüştürür."""
    root, _issues, _has_dt = parse_html_dom(source)
    lines: List[str] = []

    def _render_attrs(attrs: Dict[str, str]) -> str:
        if not attrs:
            return ""
        chunks = []
        for k, v in attrs.items():
            if v == "":
                chunks.append(k)
            else:
                chunks.append(f'{k}="{html_escape(v, quote=True)}"')
        return " " + " ".join(chunks)

    def _render(node: HtmlNode, level: int) -> None:
        pad = indent * level
        if node.is_doctype:
            lines.append(f"{pad}<!{node.tag}>")
            return
        if node.is_comment:
            lines.append(f"{pad}<!--{node.text}-->")
            return
        if node.tag == "#text":
            txt = " ".join(node.text.split())
            if txt:
                lines.append(f"{pad}{txt}")
            return

        attr_str = _render_attrs(node.attrs)
        if node.is_void:
            lines.append(f"{pad}<{node.tag}{attr_str} />")
            return

        if node.tag in RAW_TEXT_TAGS:
            raw_inner = "".join(c.text for c in node.children if c.tag == "#text")
            if "\n" in raw_inner:
                lines.append(f"{pad}<{node.tag}{attr_str}>")
                for sub_line in raw_inner.strip("\n").splitlines():
                    lines.append(f"{pad}{indent}{sub_line.rstrip()}")
                lines.append(f"{pad}</{node.tag}>")
            else:
                lines.append(f"{pad}<{node.tag}{attr_str}>{raw_inner.strip()}</{node.tag}>")
            return

        non_empty = [c for c in node.children if not (c.tag == "#text" and not c.text.strip())]
        if not non_empty:
            lines.append(f"{pad}<{node.tag}{attr_str}></{node.tag}>")
            return
        if len(non_empty) == 1 and non_empty[0].tag == "#text":
            txt = " ".join(non_empty[0].text.split())
            lines.append(f"{pad}<{node.tag}{attr_str}>{txt}</{node.tag}>")
            return

        lines.append(f"{pad}<{node.tag}{attr_str}>")
        for ch in non_empty:
            _render(ch, level + 1)
        lines.append(f"{pad}</{node.tag}>")

    for child in root.children:
        _render(child, 0)
    return "\n".join(lines).strip() + ("\n" if lines else "")


def minify_html(source: str) -> str:
    """HTML yorumlarını ve etiketler arası gereksiz boşlukları temizleyerek çıktıyı küçültür."""
    text = str(source or "")
    text = re.sub(r"<!--(?!\[if)[\s\S]*?-->", "", text)
    text = re.sub(r">\s+<", "><", text)
    return text.strip()


def detect_javascript(source: str) -> Dict[str, object]:
    """HTML kodunda <script>, harici script src, olay niteliği (onclick vb.) veya javascript: URI varlığını tespit eder."""
    text = str(source or "")
    script_count = 0
    for m in _SCRIPT_TAG_RE.finditer(text):
        if m.group(1).strip():
            script_count += 1
    src_count = len(_SCRIPT_SRC_RE.findall(text))
    inline_handlers = len(_INLINE_JS_HANDLER_RE.findall(text))
    js_uris = len(_JS_URI_RE.findall(text))
    total = script_count + src_count + inline_handlers + js_uris
    reasons: List[str] = []
    if script_count:
        reasons.append(f"{script_count} adet <script> bloğu")
    if src_count:
        reasons.append(f"{src_count} adet harici betik (src)")
    if inline_handlers:
        reasons.append(f"{inline_handlers} adet satır içi olay (on*=)")
    if js_uris:
        reasons.append(f"{js_uris} adet javascript: bağlantısı")
    return {
        "has_js": total > 0,
        "count": total,
        "reasons": reasons,
        "summary": ", ".join(reasons),
    }


def find_javascript_spans(source: str) -> List[Tuple[int, int]]:
    """HTML içinde <script>, harici script src, on*= olayları ve javascript: URI karakter aralıklarını döndürür."""
    text = str(source or "")
    spans: List[Tuple[int, int]] = []
    for pat in (_SCRIPT_TAG_RE, _SCRIPT_SRC_RE, _INLINE_JS_HANDLER_RE, _JS_URI_RE):
        for m in pat.finditer(text):
            spans.append((m.start(), m.end()))
    spans.sort(key=lambda pair: (pair[0], pair[1]))
    return spans


def strip_javascript_for_safe_preview(source: str) -> str:
    """JavaScript kapalıyken güvenli önizleme için <script> bloklarını ve on*= olaylarını temizler."""
    text = str(source or "")
    text = _SCRIPT_TAG_RE.sub("", text)
    text = _INLINE_JS_HANDLER_RE.sub("", text)
    text = _JS_URI_RE.sub('href="#"', text)
    return text
