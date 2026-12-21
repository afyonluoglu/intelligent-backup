"""Markdown önizleyici için Pillow + Windows Segoe UI Emoji tabanlı renkli emoji çizim ve önbellek yardımcıları."""

import os
import re
import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageTk

_EMOJI_FONT_CACHE = {}
_EMOJI_PIL_CACHE = {}
_MAX_PIL_CACHE_SIZE = 512

EMOJI_CHAR_RE = re.compile(
    r"(?:"
    r"[\U0001F1E6-\U0001F1FF]{2}"
    r"|[0-9#*]\uFE0F?\u20E3"
    r"|[\U0001F300-\U0001FAFF](?:\uFE0F|[\U0001F3FB-\U0001F3FF])?"
    r"(?:\u200D[\U0001F300-\U0001FAFF\u2600-\u27BF]\uFE0F?)*"
    r"|[\u231A-\u231B\u23E9-\u23F3\u23F8-\u23FA"
    r"\u2600-\u2604\u260E\u2614-\u2615\u261D\u2620\u2622-\u2623\u2626\u262A\u262E-\u262F"
    r"\u2638-\u263A\u2648-\u2653\u2660\u2663\u2665-\u2666\u2668\u267B\u267E-\u267F"
    r"\u2692-\u2697\u2699\u269B-\u269C\u26A0-\u26A1\u26AA-\u26AB\u26B0-\u26B1\u26BD-\u26BE"
    r"\u26C4-\u26C5\u26C8\u26CE-\u26CF\u26D1\u26D3-\u26D4\u26E9-\u26EA\u26F0-\u26F5"
    r"\u26F7-\u26FA\u26FD\u2702\u2705\u2708-\u270D\u270F\u2712\u2714\u2716\u271D\u2721"
    r"\u2728\u2733-\u2734\u2744\u2747\u274C\u274E\u2753-\u2755\u2757\u2763-\u2764"
    r"\u2795-\u2797\u27A1\u27B0\u27BF\u2934-\u2935\u2B05-\u2B07\u2B1B-\u2B1C\u2B50\u2B55"
    r"\u3030\u303D\u3297\u3299]\uFE0F?"
    r"|[\u2139\u2611\u2194-\u2199\u21A9-\u21AA]\uFE0F"
    r")"
)

_EMOJI_FALLBACK_COLORS = {
    "✅": "#22c55e", "☑️": "#22c55e", "✔": "#22c55e", "✔️": "#22c55e",
    "⚠️": "#f59e0b", "⚠": "#f59e0b",
    "❌": "#ef4444", "❗": "#ef4444", "🚨": "#ef4444",
    "ℹ️": "#58a6ff",
    "💡": "#facc15", "✨": "#facc15", "⭐": "#facc15", "⚡": "#facc15",
}


def _get_emoji_font(px_size):
    """Windows Segoe UI Emoji (seguiemj.ttf) yazı tipini belirtilen piksel boyutunda önbellekli yükler."""
    sz = max(12, min(48, int(px_size)))
    cached = _EMOJI_FONT_CACHE.get(sz)
    if cached is not None:
        return cached
    if "unavailable" in _EMOJI_FONT_CACHE:
        return None
    windir = os.environ.get("WINDIR", r"C:\Windows")
    font_path = os.path.join(windir, "Fonts", "seguiemj.ttf")
    if not os.path.isfile(font_path):
        _EMOJI_FONT_CACHE["unavailable"] = True
        return None
    try:
        font = ImageFont.truetype(font_path, sz)
        _EMOJI_FONT_CACHE[sz] = font
        return font
    except Exception:
        _EMOJI_FONT_CACHE["unavailable"] = True
        return None


def render_emoji_pil_image(emoji_str, px_size=16):
    """Tek bir Unicode emojiyi şeffaf RGBA PIL Image olarak renk katmanlarıyla çizer ve önbellekler."""
    sz = max(12, min(40, int(px_size)))
    key = (emoji_str, sz)
    if key in _EMOJI_PIL_CACHE:
        return _EMOJI_PIL_CACHE[key]

    font = _get_emoji_font(sz)
    if font is None:
        return None

    try:
        canvas_sz = max(sz * 2, 32)
        canvas = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        offset = max(2, sz // 4)
        draw.text((offset, offset), emoji_str, font=font, embedded_color=True)
        bbox = canvas.getbbox()
        if not bbox:
            _EMOJI_PIL_CACHE[key] = None
            return None

        cropped = canvas.crop(bbox)
        cw, ch = cropped.size
        if cw <= 0 or ch <= 0:
            _EMOJI_PIL_CACHE[key] = None
            return None

        if cw > sz or ch > sz:
            scale = min(sz / cw, sz / ch)
            nw = max(1, int(round(cw * scale)))
            nh = max(1, int(round(ch * scale)))
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
            cropped = cropped.resize((nw, nh), resample)
            cw, ch = cropped.size

        out = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        px_x = (sz - cw) // 2
        px_y = (sz - ch) // 2
        out.paste(cropped, (px_x, px_y), cropped)
    except Exception:
        return None

    if len(_EMOJI_PIL_CACHE) >= _MAX_PIL_CACHE_SIZE:
        _EMOJI_PIL_CACHE.clear()
    _EMOJI_PIL_CACHE[key] = out
    return out


def get_emoji_photo(tb, emoji_str, px_size=16):
    """Belirtilen Tkinter metin bileşeni için önbellekli ImageTk.PhotoImage renkli emoji nesnesi döndürür."""
    sz = max(12, min(40, int(px_size)))
    photo_cache = getattr(tb, "_md_emoji_photos", None)
    if photo_cache is None:
        photo_cache = {}
        setattr(tb, "_md_emoji_photos", photo_cache)

    key = (emoji_str, sz)
    if key in photo_cache:
        return photo_cache[key]

    pil_img = render_emoji_pil_image(emoji_str, sz)
    if pil_img is None:
        return None

    try:
        photo = ImageTk.PhotoImage(pil_img, master=tb)
    except tk.TclError:
        return None

    photo_cache[key] = photo
    imgs = getattr(tb, "_md_images", None)
    if imgs is None:
        imgs = []
        setattr(tb, "_md_images", imgs)
    imgs.append(photo)
    return photo


def resolve_emoji_px_size(tags, base_size=11):
    """Aktif Tkinter başlık/gövde etiketlerine göre uygun renkli emoji piksel boyutunu hesaplar."""
    bs = max(9, min(22, int(base_size or 11)))
    tag_set = set(tags or ())
    if "md_h1" in tag_set:
        pt = bs + 7
    elif "md_h2" in tag_set:
        pt = bs + 4
    elif "md_h3" in tag_set:
        pt = bs + 2
    elif "md_h4" in tag_set:
        pt = bs + 1
    else:
        pt = bs
    return max(12, min(36, int(round(pt * 1.35))))


def _get_fallback_tag(tb, emoji_str):
    """seguiemj.ttf yoksa kullanılan tek renkli emoji vurgu etiketini oluşturup döndürür."""
    col = _EMOJI_FALLBACK_COLORS.get(emoji_str)
    if not col:
        return ""
    tag_name = f"md_em_{col.lstrip('#')}"
    if tag_name not in tb.tag_names():
        try:
            tb.tag_configure(tag_name, foreground=col)
        except tk.TclError:
            return ""
    return tag_name


def insert_text_with_color_emojis(tb, text, tags, base_size=11):
    """Metni Tkinter Text bileşenine eklerken içindeki Unicode emojileri renkli görsel olarak yerleştirir."""
    if not text:
        return
    tags_t = tuple(tags or ())
    if not EMOJI_CHAR_RE.search(text):
        tb.insert("end", text, tags_t)
        return

    px_sz = resolve_emoji_px_size(tags_t, base_size=base_size)
    img_meta = getattr(tb, "_md_image_meta", None)
    if not isinstance(img_meta, dict):
        img_meta = {}
        setattr(tb, "_md_image_meta", img_meta)

    pos = 0
    for m in EMOJI_CHAR_RE.finditer(text):
        if m.start() > pos:
            tb.insert("end", text[pos:m.start()], tags_t)
        em = m.group(0)
        photo = get_emoji_photo(tb, em, px_size=px_sz)
        if photo is not None:
            img_name = tb.image_create("end", image=photo)
            for t in tags_t:
                try:
                    tb.tag_add(t, img_name)
                except tk.TclError:
                    pass
            img_meta[str(img_name)] = {"kind": "emoji", "char": em}
        else:
            fb_tag = _get_fallback_tag(tb, em)
            eff_tags = tags_t + (fb_tag,) if fb_tag else tags_t
            tb.insert("end", em, eff_tags)
        pos = m.end()

    if pos < len(text):
        tb.insert("end", text[pos:], tags_t)


def extract_text_with_emojis(tb, start_idx="1.0", end_idx="end-1c"):
    """Tkinter Text aralığındaki metni çıkarırken gömülü renkli emoji görsellerini gerçek Unicode karakterine çevirir."""
    img_meta = getattr(tb, "_md_image_meta", None) or {}
    if not img_meta:
        try:
            return tb.get(start_idx, end_idx)
        except tk.TclError:
            return ""
    parts = []
    try:
        dumped = tb.dump(start_idx, end_idx, text=True, image=True)
    except tk.TclError:
        return ""
    for kind, val, _pos in dumped:
        if kind == "text":
            parts.append(val)
        elif kind == "image":
            meta = img_meta.get(str(val))
            if isinstance(meta, dict) and meta.get("kind") == "emoji":
                parts.append(str(meta.get("char") or ""))
    return "".join(parts)


def build_emoji_table_cell(parent, tb, text, bg, fg, font, wraplength, padx=8, pady=4, emoji_px=16):
    """Markdown tablo hücresini emoji varsa renkli görsel destekli Label veya mini Frame olarak oluşturur."""
    raw = str(text or "")
    matches = list(EMOJI_CHAR_RE.finditer(raw))
    if not matches:
        return tk.Label(
            parent, text=raw, bg=bg, fg=fg,
            font=font, anchor="w", justify="left",
            wraplength=wraplength, padx=padx, pady=pady,
        )

    # Tekil / baştaki emoji (ör. "✅", "✅ %100 çalışır", "⚠️ Chrome engeller")
    if len(matches) == 1 and matches[0].start() == 0:
        em = matches[0].group(0)
        rest = raw[matches[0].end():].lstrip()
        photo = get_emoji_photo(tb, em, px_size=emoji_px)
        if photo is not None:
            return tk.Label(
                parent,
                image=photo,
                text=(f" {rest}" if rest else ""),
                compound=("left" if rest else "center"),
                bg=bg, fg=fg, font=font,
                anchor=("w" if rest else "center"),
                justify="left",
                wraplength=max(60, wraplength - emoji_px - 6),
                padx=padx, pady=pady,
            )

    # Birden fazla veya metin ortasında emoji içeren hücreler
    cell_fr = tk.Frame(parent, bg=bg, padx=padx, pady=pady)
    pos = 0
    for m in matches:
        if m.start() > pos:
            tk.Label(cell_fr, text=raw[pos:m.start()], bg=bg, fg=fg, font=font, bd=0).pack(side="left")
        em = m.group(0)
        photo = get_emoji_photo(tb, em, px_size=emoji_px)
        if photo is not None:
            tk.Label(cell_fr, image=photo, bg=bg, bd=0).pack(side="left", padx=(0, 1))
        else:
            tk.Label(cell_fr, text=em, bg=bg, fg=_EMOJI_FALLBACK_COLORS.get(em, fg), font=font, bd=0).pack(side="left")
        pos = m.end()
    if pos < len(raw):
        tk.Label(cell_fr, text=raw[pos:], bg=bg, fg=fg, font=font, bd=0).pack(side="left")
    return cell_fr
