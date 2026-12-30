"""HTML Editör için etiket, nitelik, CSS özelliği ve belge içi id/class otomatik tamamlama motoru."""

import re
import tkinter as tk
from typing import List, Optional, Tuple

from ib_editor.ib_html_dom_parser import extract_ids_and_classes

HTML_TAGS: Tuple[str, ...] = (
    "a", "article", "aside", "audio", "b", "body", "br", "button", "canvas", "code",
    "div", "em", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "head",
    "header", "hr", "html", "i", "iframe", "img", "input", "label", "li", "link",
    "main", "meta", "nav", "ol", "option", "p", "pre", "script", "section", "select",
    "small", "span", "strong", "style", "svg", "table", "tbody", "td", "textarea",
    "tfoot", "th", "thead", "title", "tr", "u", "ul", "video",
)

TAG_ATTRIBUTES = {
    "*": ("id", "class", "style", "title", "hidden", "tabindex", "data-"),
    "a": ("href", "target", "rel", "download"),
    "img": ("src", "alt", "width", "height", "loading"),
    "input": ("type", "name", "value", "placeholder", "checked", "disabled", "required"),
    "button": ("type", "disabled", "name", "value", "onclick"),
    "form": ("action", "method", "enctype", "autocomplete"),
    "link": ("rel", "href", "type"),
    "meta": ("charset", "name", "content", "http-equiv"),
    "script": ("src", "type", "defer", "async"),
    "table": ("border", "cellpadding", "cellspacing"),
    "label": ("for",),
}

CSS_PROPERTIES: Tuple[str, ...] = (
    "align-items", "background", "background-color", "border", "border-radius",
    "box-shadow", "color", "cursor", "display", "flex", "flex-direction", "font-family",
    "font-size", "font-weight", "gap", "grid-template-columns", "height", "justify-content",
    "line-height", "margin", "margin-bottom", "margin-top", "max-width", "min-height",
    "opacity", "overflow", "padding", "position", "text-align", "text-decoration",
    "transition", "width", "z-index",
)

_TAG_PREFIX_RE = re.compile(r"<([a-zA-Z][\w-]*)$")
_CLASS_ATTR_RE = re.compile(r"""class\s*=\s*["'](?:[^"']*\s)?([a-zA-Z0-9_-]*)$""", re.IGNORECASE)
_ID_ATTR_RE = re.compile(r"""id\s*=\s*["']([a-zA-Z0-9_-]*)$""", re.IGNORECASE)
_ATTR_PREFIX_RE = re.compile(r"<([a-zA-Z][\w-]*)\b[^>]*\s+([a-zA-Z-]+)$")
_WORD_RE = re.compile(r"([a-zA-Z-]+)$")


def _is_inside_style_block(source_before_cursor: str) -> bool:
    """İmlecin açık bir <style> bloğu içinde olup olmadığını döndürür."""
    low = source_before_cursor.lower()
    last_open = low.rfind("<style")
    if last_open == -1:
        return False
    last_close = low.rfind("</style")
    return last_open > last_close


def get_html_completions(full_source: str, cursor_offset: int, limit: int = 20) -> Tuple[str, List[str]]:
    """İmleç konumuna göre (değiştirilecek_önek, öneri_listesi) döndürür."""
    before = str(full_source or "")[: max(0, int(cursor_offset))]
    if not before:
        return "", list(HTML_TAGS[:limit])

    # 1) class="..." veya id="..." tamamlama
    cls_m = _CLASS_ATTR_RE.search(before)
    if cls_m:
        prefix = cls_m.group(1)
        _ids, classes = extract_ids_and_classes(full_source)
        matches = [c for c in classes if c.lower().startswith(prefix.lower())]
        return prefix, matches[:limit]

    id_m = _ID_ATTR_RE.search(before)
    if id_m:
        prefix = id_m.group(1)
        ids, _classes = extract_ids_and_classes(full_source)
        matches = [i for i in ids if i.lower().startswith(prefix.lower())]
        return prefix, matches[:limit]

    # 2) <style> bloğu içindeyse CSS özelliği öner
    if _is_inside_style_block(before):
        wm = _WORD_RE.search(before)
        prefix = wm.group(1) if wm else ""
        matches = [p for p in CSS_PROPERTIES if p.lower().startswith(prefix.lower())]
        return prefix, matches[:limit]

    # 3) HTML etiket adı (<div, <sec ...)
    tm = _TAG_PREFIX_RE.search(before)
    if tm:
        prefix = tm.group(1)
        matches = [t for t in HTML_TAGS if t.lower().startswith(prefix.lower())]
        return prefix, matches[:limit]

    # 4) Etiket içinde nitelik adı (<img sr ...)
    am = _ATTR_PREFIX_RE.search(before)
    if am:
        tag = am.group(1).lower()
        prefix = am.group(2)
        pool = list(TAG_ATTRIBUTES.get(tag, ())) + list(TAG_ATTRIBUTES["*"])
        seen = set()
        matches = []
        for attr in pool:
            if attr not in seen and attr.lower().startswith(prefix.lower()):
                seen.add(attr)
                matches.append(attr)
        return prefix, matches[:limit]

    # 5) Genel fallback
    wm = _WORD_RE.search(before)
    prefix = wm.group(1) if wm else ""
    matches = [t for t in HTML_TAGS if t.lower().startswith(prefix.lower())]
    return prefix, matches[:limit]


class HtmlAutocompletePopup:
    """Tk Text imleci yanında açılan hafif otomatik tamamlama listesi."""

    def __init__(self, text_widget: tk.Text, on_accept=None) -> None:
        """Tamamlama popup denetleyicisini hedef metin kutusuyla başlatır."""
        self.text = text_widget
        self._on_accept = on_accept
        self._popup: Optional[tk.Toplevel] = None
        self._listbox: Optional[tk.Listbox] = None
        self._prefix: str = ""

    def is_visible(self) -> bool:
        """Tamamlama listesi şu an açıksa True döndürür."""
        return self._popup is not None and self._popup.winfo_exists()

    def hide(self) -> None:
        """Açık tamamlama penceresini kapatır."""
        pop = self._popup
        self._popup = None
        self._listbox = None
        if pop is not None:
            try:
                pop.destroy()
            except tk.TclError:
                pass

    def show(self) -> bool:
        """İmleç konumuna göre öneri listesini oluşturur ve gösterir."""
        source = self.text.get("1.0", "end-1c")
        cursor_idx = self.text.index("insert")
        offset = len(self.text.get("1.0", cursor_idx))
        prefix, items = get_html_completions(source, offset)
        if not items:
            self.hide()
            return False

        self._prefix = prefix
        self.hide()
        bbox = self.text.bbox("insert")
        if bbox is None:
            return False
        x, y, _w, h = bbox
        rx = self.text.winfo_rootx() + x
        ry = self.text.winfo_rooty() + y + h + 2

        pop = tk.Toplevel(self.text)
        pop.wm_overrideredirect(True)
        pop.wm_geometry(f"+{rx}+{ry}")
        lb = tk.Listbox(
            pop,
            height=min(8, len(items)),
            width=26,
            bg="#1e222a",
            fg="#e6edf3",
            selectbackground="#1f538d",
            selectforeground="#ffffff",
            font=("Consolas", 11),
            activestyle="none",
            borderwidth=1,
            relief="solid",
        )
        for it in items:
            lb.insert("end", it)
        lb.selection_set(0)
        lb.pack()
        lb.bind("<Double-1>", lambda _e: self.accept())
        lb.bind("<Return>", lambda _e: self.accept())
        lb.bind("<Escape>", lambda _e: self.hide())

        self._popup = pop
        self._listbox = lb
        return True

    def accept(self) -> bool:
        """Seçili öneriyi imleç konumuna ekler ve popup'ı kapatır."""
        if not self.is_visible() or self._listbox is None:
            return False
        sel = self._listbox.curselection()
        if not sel:
            self.hide()
            return False
        chosen = str(self._listbox.get(sel[0]))
        if self._prefix:
            self.text.delete(f"insert - {len(self._prefix)} chars", "insert")
        self.text.insert("insert", chosen)
        self.hide()
        if callable(self._on_accept):
            self._on_accept()
        return True
