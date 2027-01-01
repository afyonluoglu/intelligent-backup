"""Markdown önizleyici ve HTML dışa aktarım için güvenli HTML yardımcı fonksiyonları."""

import html
from html.parser import HTMLParser
import os
from pathlib import Path
import re
from urllib.parse import parse_qs, unquote, urlparse

from ib_core.ib_safety_utils import get_session_preview_dir

_HTML_ATTR_RE = re.compile(r'([a-zA-Z_][\w:-]*)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'=<>`]+))')
_UNCLOSED_TAG_START_RE = re.compile(r"^<(?:img|a|div|p|span|br|hr|figure)\b", re.I)
_P_OPEN_RE = re.compile(r"^<p(?:\s+([^>]*))?>", re.I)
_P_CLOSE_RE = re.compile(r"</p\s*>", re.I)
_BR_RE = re.compile(r"<br\s*/?>", re.I)
_ALIGN_ATTR_RE = re.compile(r'\balign\s*=\s*["\']?(center|right|left)["\']?', re.I)
_TEXT_ALIGN_STYLE_RE = re.compile(r"text-align\s*:\s*(center|right|left)", re.I)
_SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")

_SAFE_HTML_TAGS = frozenset({
    "div", "p", "br", "hr", "img", "a", "span", "u", "sub", "sup",
    "b", "strong", "i", "em", "del", "s", "code", "pre",
    "details", "summary", "figure", "figcaption",
    "table", "thead", "tbody", "tr", "th", "td",
    "ul", "ol", "li", "blockquote",
    "h1", "h2", "h3", "h4", "h5", "h6",
})
_VOID_HTML_TAGS = frozenset({"br", "hr", "img"})
_SAFE_GLOBAL_ATTRS = frozenset({"align", "title", "id"})
_SAFE_TAG_ATTRS = {
    "img": frozenset({"src", "alt", "width", "height", "style"}),
    "a": frozenset({"href", "style", "name"}),
    "div": frozenset({"style", "align"}),
    "p": frozenset({"style", "align"}),
    "span": frozenset({"style"}),
    "table": frozenset({"style", "width", "border", "cellpadding", "cellspacing"}),
    "th": frozenset({"style", "width", "colspan", "rowspan", "align"}),
    "td": frozenset({"style", "width", "colspan", "rowspan", "align"}),
    "figure": frozenset({"style", "align"}),
}
_SAFE_CSS_PROPS = frozenset({
    "color", "background", "background-color", "text-align",
    "font-size", "font-weight", "max-width", "width", "height",
    "border", "border-left", "border-right", "border-top", "border-bottom",
    "border-collapse", "border-radius", "padding", "margin",
    "margin-top", "margin-bottom", "margin-left", "margin-right",
})


def normalize_anchor_key(key):
    """Başlık/bağlantı anchor anahtarını küçük harfe indirip ardışık ve uç tireleri sadeleştirir."""
    return re.sub(r"-+", "-", str(key or "").strip().lower()).strip("-")


def resolve_md_anchor(anchors, target_key):
    """Önce birebir anchor arar; bulunamazsa baştaki/ardışık tire farklarını tolere ederek eşleştirir."""
    if not anchors or not target_key:
        return None
    raw_lower = str(target_key).strip().lower()
    if raw_lower in anchors:
        return anchors[raw_lower]
    norm_target = normalize_anchor_key(raw_lower)
    if not norm_target:
        return None
    for k, idx in anchors.items():
        if normalize_anchor_key(k) == norm_target:
            return idx
    return None


def github_slugify(text):
    """Emoji ve noktalama içeren başlıkları GitHub uyumlu (uç/ardışık tireleri koruyan) anchor kimliğine dönüştürür."""
    cleaned = re.sub(r"[^\w\s-]", "", str(text or "").strip().lower())
    return re.sub(r"\s", "-", cleaned)


def parse_html_attrs(attr_str):
    """Bir HTML etiketinin özellik metnini küçük harf anahtarlı sözlüğe ayrıştırır."""
    attrs = {}
    for m in _HTML_ATTR_RE.finditer(attr_str or ""):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else (m.group(4) or ""))
        attrs[key] = html.unescape(val)
    return attrs


def extract_html_alignment(tag_line):
    """<div ...> veya <p ...> etiketindeki align veya text-align değerini döndürür."""
    text = tag_line or ""
    m_align = _ALIGN_ATTR_RE.search(text)
    if m_align:
        return m_align.group(1).lower()
    m_style = _TEXT_ALIGN_STYLE_RE.search(text)
    if m_style:
        return m_style.group(1).lower()
    return ""


def merge_multiline_html_lines(lines):
    """Kod blokları dışındaki çok satıra bölünmüş açık HTML etiketlerini (<img, <a, <div, <p vb.) tek satırda birleştirir."""
    merged = []
    in_fence = False
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            merged.append(line)
            i += 1
            continue
        if in_fence:
            merged.append(line)
            i += 1
            continue

        if _UNCLOSED_TAG_START_RE.match(stripped):
            last_lt = stripped.rfind("<")
            if last_lt != -1 and ">" not in stripped[last_lt:]:
                buf = [stripped]
                j = i + 1
                limit = min(n, i + 12)
                closed = False
                while j < limit:
                    nxt = lines[j].strip()
                    if nxt.startswith("```"):
                        break
                    if nxt:
                        buf.append(nxt)
                    j += 1
                    if ">" in nxt:
                        closed = True
                        break
                if closed:
                    merged.append(" ".join(buf))
                    i = j
                    continue

        merged.append(line)
        i += 1
    return merged


def collect_html_p_block(lines, start_idx):
    """start_idx konumundaki <p>...</p> bloğunu toplar ve (iç_metin, hizalama, sonraki_indeks) döndürür."""
    first = lines[start_idx].strip()
    m_open = _P_OPEN_RE.match(first)
    align_val = extract_html_alignment(m_open.group(0) if m_open else first)
    after_open = first[m_open.end():] if m_open else first

    m_close = _P_CLOSE_RE.search(after_open)
    if m_close:
        inner = after_open[:m_close.start()]
        inner = _BR_RE.sub("\n", inner).strip()
        return inner, align_val, start_idx + 1

    parts = [after_open.strip()] if after_open.strip() else []
    j = start_idx + 1
    n = len(lines)
    while j < n:
        cur = lines[j].strip()
        m_c = _P_CLOSE_RE.search(cur)
        if m_c:
            before = cur[:m_c.start()].strip()
            if before:
                parts.append(before)
            j += 1
            break
        if cur:
            parts.append(cur)
        j += 1

    inner_joined = " ".join(parts)
    inner_joined = _BR_RE.sub("\n", inner_joined).strip()
    return inner_joined, align_val, j


def _resolve_badge_color(raw_color, fallback="#1f538d"):
    """Shields.io renk adını veya 6/3 haneli hex kodunu #RRGGBB biçimine çevirir."""
    col = str(raw_color or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", col):
        return f"#{col}"
    if re.fullmatch(r"[0-9a-fA-F]{3}", col):
        return "#" + "".join(ch * 2 for ch in col)
    named = {
        "brightgreen": "#22c55e", "green": "#16a34a", "yellowgreen": "#84cc16",
        "yellow": "#eab308", "orange": "#f97316", "red": "#ef4444",
        "blue": "#2563eb", "lightblue": "#38bdf8", "lightgrey": "#6b7280",
        "lightgray": "#6b7280", "gray": "#4b5563", "grey": "#4b5563",
        "success": "#16a34a", "important": "#f97316", "critical": "#ef4444",
        "informational": "#2563eb", "inactive": "#6b7280",
    }
    return named.get(col.lower(), fallback)


def parse_shields_badge(url, alt_text=""):
    """img.shields.io/badge URL'sini (sol_etiket, sağ_mesaj, sol_renk, sağ_renk, tam_metin) olarak ayrıştırır."""
    if not url or "img.shields.io/badge/" not in url:
        return None
    m_sh = re.search(r"img\.shields\.io/badge/([^?#]+)(?:\?([^#]*))?", url)
    if not m_sh:
        return None
    raw_path = m_sh.group(1)
    query_str = m_sh.group(2) or ""
    q_params = parse_qs(query_str)
    for_the_badge = any(v.lower() == "for-the-badge" for v in q_params.get("style", []))

    sentinel_dash = "\x00DASH\x00"
    sentinel_under = "\x00UNDER\x00"
    safe_path = raw_path.replace("--", sentinel_dash).replace("__", sentinel_under)
    raw_parts = safe_path.split("-")

    def _clean_part(val):
        s = unquote(val)
        s = s.replace(sentinel_dash, "-").replace(sentinel_under, "_")
        s = s.replace("_", " ").strip()
        return s

    parts = [_clean_part(p) for p in raw_parts]
    if len(parts) >= 3:
        left_lbl = parts[0]
        right_msg = "-".join(parts[1:-1]).strip()
        right_bg = _resolve_badge_color(parts[-1])
        left_bg = "#4b5563"
    elif len(parts) == 2:
        left_lbl = ""
        right_msg = parts[0] or str(alt_text or "").strip()
        right_bg = _resolve_badge_color(parts[1])
        left_bg = right_bg
    else:
        left_lbl = ""
        right_msg = parts[0] or str(alt_text or "").strip()
        right_bg = "#1f538d"
        left_bg = right_bg

    if for_the_badge:
        left_lbl = left_lbl.upper()
        right_msg = right_msg.upper()
    full_text = f"{left_lbl} {right_msg}".strip() if left_lbl else right_msg
    return left_lbl, right_msg, left_bg, right_bg, full_text


def create_shields_badge_widget(tb, url, alt_text=""):
    """Shields.io rozet URL'sini Tkinter Frame/Label rozet widget'ına dönüştürür."""
    import tkinter as tk

    parsed = parse_shields_badge(url, alt_text=alt_text)
    if not parsed:
        return None
    left_lbl, right_msg, left_bg, right_bg, full_text = parsed
    raw_bs = getattr(tb, "_md_base_size", 11)
    try:
        bs = max(9, min(22, int(raw_bs)))
    except (TypeError, ValueError):
        bs = 11
    badge_font_size = bs + 1
    badge = tk.Frame(tb, bg=right_bg, bd=0, highlightthickness=0)
    if left_lbl:
        tk.Label(
            badge, text=f" {left_lbl} ", bg=left_bg, fg="#f3f4f6",
            font=("Segoe UI", badge_font_size, "bold"), padx=6, pady=3, bd=0
        ).pack(side="left")
    tk.Label(
        badge, text=f" {right_msg} ", bg=right_bg, fg="#ffffff",
        font=("Segoe UI", badge_font_size, "bold"), padx=7, pady=3, bd=0
    ).pack(side="left")
    setattr(badge, "_md_export_meta", {"kind": "badge", "text": full_text, "bg": right_bg, "fg": "#ffffff"})
    return badge


def render_html_img_inline(
    tb,
    raw_img_tag,
    base_tags,
    anchors,
    dyn_counter,
    base_dir,
    img_max_w,
    load_photo_fn,
    bind_link_fn,
    standalone=False,
):
    """HTML <img> etiketini rozet widget'ına, yerel görsele veya okunaklı yer tutucuya dönüştürüp ekler."""
    from ib_ui.viewers.ib_md_emoji_renderer import insert_text_with_color_emojis

    m_attrs = re.match(r"^<img\s+([^>]+?)/?>\s*$", (raw_img_tag or "").strip(), re.I)
    attrs = parse_html_attrs(m_attrs.group(1) if m_attrs else raw_img_tag)
    src = (attrs.get("src") or "").strip()
    alt = (attrs.get("alt") or "").strip()
    tags_tuple = tuple(base_tags)

    badge = create_shields_badge_widget(tb, src, alt_text=alt)
    if badge is not None:
        tb.window_create("end", window=badge)
        tb.insert("end", " ", tags_tuple)
        if standalone:
            tb.insert("end", "\n", tags_tuple)
        return True

    if base_dir and src and not src.startswith(("http://", "https://")):
        photo = load_photo_fn(tb, src, base_dir, max_w=img_max_w, max_h=460)
        if photo is not None:
            img_name = tb.image_create("end", image=photo)
            meta_dict = getattr(tb, "_md_image_meta", None)
            if isinstance(meta_dict, dict):
                meta_dict[str(img_name)] = {
                    "path": getattr(photo, "_md_src_path", ""),
                    "alt": alt or os.path.basename(src),
                }
            if standalone:
                tb.insert("end", "\n", tags_tuple)
            return True

    label_txt = alt or os.path.basename(src) or "Görsel"
    bs = getattr(tb, "_md_base_size", 11)
    if src.startswith(("http://", "https://")):
        ltag = f"md_lnk_{dyn_counter[0]}"
        dyn_counter[0] += 1
        bind_link_fn(tb, ltag, src, anchors)
        insert_text_with_color_emojis(tb, f"🖼️ [{label_txt}]", tags_tuple + ("md_link", ltag), base_size=bs)
    else:
        insert_text_with_color_emojis(tb, f"🖼️ [{label_txt}]", tags_tuple + ("md_link",), base_size=bs)
    if standalone:
        tb.insert("end", "\n", tags_tuple)
    return True


def resolve_relative_img_uri(src, base_dir):
    """Göreli görsel yolunu base_dir üzerinden tarayıcıda açılabilir file:/// URI'sine çevirir."""
    raw = str(src or "").strip()
    if not raw or not base_dir:
        return raw
    low = raw.lower()
    if low.startswith(("http://", "https://", "file:///", "data:", "#")):
        return raw
    if raw.startswith(("\\\\", "//")) or os.path.isabs(raw) or os.path.splitdrive(raw)[0]:
        return raw
    base_real = os.path.realpath(os.path.abspath(base_dir))
    full_path = os.path.realpath(os.path.abspath(os.path.join(base_real, raw.replace("/", os.sep))))
    try:
        if os.path.normcase(os.path.commonpath([base_real, full_path])) != os.path.normcase(base_real):
            return raw
    except ValueError:
        return raw
    try:
        return Path(full_path).as_uri()
    except Exception:
        return raw


def _sanitize_css_style(style_val):
    """Inline style özelliğinden yalnızca güvenli CSS bildirimlerini bırakır."""
    raw = str(style_val or "")
    low = raw.lower()
    if "expression" in low or "url(" in low or "javascript:" in low:
        return ""
    safe_parts = []
    for item in raw.split(";"):
        if ":" not in item:
            continue
        prop, val = item.split(":", 1)
        p_clean = prop.strip().lower()
        v_clean = val.strip()
        if p_clean in _SAFE_CSS_PROPS and v_clean:
            safe_parts.append(f"{p_clean}:{v_clean}")
    return ";".join(safe_parts)


def _is_safe_url(url_val, is_src=False):
    """href veya src değerinin javascript:/vbscript: veya tehlikeli data: şeması içermediğini doğrular."""
    cleaned = str(url_val or "").strip()
    if not cleaned:
        return True
    low = cleaned.lower().replace(" ", "").replace("\t", "").replace("\n", "")
    if low.startswith(("javascript:", "vbscript:")):
        return False
    if low.startswith("data:"):
        return bool(is_src and low.startswith(("data:image/png", "data:image/jpeg", "data:image/gif", "data:image/webp")))
    parsed = urlparse(cleaned)
    if parsed.scheme and parsed.scheme.lower() not in ("http", "https", "mailto", "file"):
        return False
    return True


class _SafeHTMLFragmentSanitizer(HTMLParser):
    """Gömülü HTML parçalarını XSS'e karşı temizleyen stdlib tabanlı HTMLParser alt sınıfı."""

    def __init__(self, base_dir=""):
        """Sanitizer'ı isteğe bağlı göreli görsel çözümleme diziniyle başlatır."""
        super().__init__(convert_charrefs=False)
        self.base_dir = base_dir or ""
        self.parts = []

    def _build_start_tag(self, tag, attrs, self_closing=False):
        """Açılış veya kendinden kapanan HTML etiketini beyaz liste kurallarına göre temizleyip güvenli biçimde yeniden oluşturur."""
        tag_low = tag.lower()
        if tag_low not in _SAFE_HTML_TAGS:
            raw = self.get_starttag_text() or f"<{tag}>"
            return html.escape(raw, quote=False)

        allowed = _SAFE_GLOBAL_ATTRS | _SAFE_TAG_ATTRS.get(tag_low, frozenset())
        out_attrs = []
        has_style = False
        for k, v in attrs:
            kl = (k or "").lower()
            if kl.startswith("on") or kl not in allowed:
                continue
            val = v or ""
            if kl == "href" and not _is_safe_url(val, is_src=False):
                continue
            if kl == "src":
                if not _is_safe_url(val, is_src=True):
                    continue
                if self.base_dir:
                    val = resolve_relative_img_uri(val, self.base_dir)
            if kl == "style":
                val = _sanitize_css_style(val)
                if not val:
                    continue
                has_style = True
            out_attrs.append(f' {kl}="{html.escape(val, quote=True)}"')

        if tag_low == "img" and not has_style:
            out_attrs.append(' style="max-width:100%;height:auto;"')

        suffix = " /" if self_closing and tag_low in _VOID_HTML_TAGS else ""
        return f"<{tag_low}{''.join(out_attrs)}{suffix}>"

    def handle_starttag(self, tag, attrs):
        """Ayrıştırılan HTML açılış etiketini temizleyerek çıktı parçaları listesine ekler."""
        self.parts.append(self._build_start_tag(tag, attrs, self_closing=False))

    def handle_startendtag(self, tag, attrs):
        """Ayrıştırılan kendinden kapanan HTML etiketini temizleyerek çıktı parçaları listesine ekler."""
        self.parts.append(self._build_start_tag(tag, attrs, self_closing=True))

    def handle_endtag(self, tag):
        """Güvenli kapanış etiketini ekler; izin verilmeyen kapanış etiketlerini HTML kaçış karakterleriyle etkisizleştirir."""
        tag_low = tag.lower()
        if tag_low in _SAFE_HTML_TAGS and tag_low not in _VOID_HTML_TAGS:
            self.parts.append(f"</{tag_low}>")
        elif tag_low not in _SAFE_HTML_TAGS:
            self.parts.append(html.escape(f"</{tag}>", quote=False))

    def handle_data(self, data):
        """Etiketler arasındaki düz metin içeriğini HTML özel karakterlerinden kaçışlayarak çıktıya ekler."""
        self.parts.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        """Adlandırılmış HTML varlık referansını olduğu gibi çıktı parçalarına ekler."""
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        """Sayısal HTML karakter referansını olduğu gibi çıktı parçalarına ekler."""
        self.parts.append(f"&#{name};")


def sanitize_html_fragment_for_export(raw_html, base_dir=""):
    """Gömülü HTML bloğunu güvenli etiket/özellik beyaz listesiyle temizler; unsafe etiketleri kaçışlar."""
    sanitizer = _SafeHTMLFragmentSanitizer(base_dir=base_dir)
    sanitizer.feed(str(raw_html or ""))
    sanitizer.close()
    return "".join(sanitizer.parts)


def write_browser_preview_html(html_doc, doc_name="preview", preview_dir=None):
    """Üretilen HTML belgesini güvenli geçici bir dosyaya yazar ve dosya yolunu döndürür."""
    target_dir = preview_dir or get_session_preview_dir()
    os.makedirs(target_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(str(doc_name or "preview")))[0]
    safe_stem = _SAFE_FILENAME_RE.sub("_", stem).strip("._-") or "preview"
    out_path = os.path.normpath(os.path.join(target_dir, f"md_preview_{safe_stem}.html"))
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html_doc)
    return out_path
