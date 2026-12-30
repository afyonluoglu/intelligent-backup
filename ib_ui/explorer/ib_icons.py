import os
import struct
import zlib
import tkinter as tk

TREEVIEW_HEADING_BG = "#333333"
TREEVIEW_HEADING_FG = "#ffffff"
TREEVIEW_HEADING_HOVER_BG = "#3f4f63"
TREEVIEW_HEADING_PRESSED_BG = "#1f538d"


def apply_treeview_heading_style(
    style,
    heading_style="Treeview.Heading",
    font=None,
    foreground=None,
    background=None,
    hover_bg=None,
    pressed_bg=None,
):
    """Treeview sütun başlıkları ve satırları için merkezi font boyutunu, aktif temayı ve hover rengini uygular."""
    from ib_ui.explorer.ib_table_style import (
        compute_table_rowheight,
        get_table_body_font,
        get_table_heading_font,
        register_treeview_style,
    )

    body_style = register_treeview_style(heading_style)
    bg = background or TREEVIEW_HEADING_BG
    fg = foreground or TREEVIEW_HEADING_FG
    h_bg = hover_bg or TREEVIEW_HEADING_HOVER_BG
    p_bg = pressed_bg or TREEVIEW_HEADING_PRESSED_BG
    style.configure(body_style, font=get_table_body_font(), rowheight=compute_table_rowheight())
    cfg = {"background": bg, "foreground": fg, "font": get_table_heading_font()}
    style.configure(heading_style, **cfg)
    style.map(
        heading_style,
        background=[("pressed", p_bg), ("active", h_bg)],
        foreground=[("pressed", fg), ("active", fg)],
    )


def _encode_rgba_png(width, height, pixels):
    """Verilen RGBA piksel matrisinden (width x height) sıkıştırılmış PNG bayt dizisi üretir."""
    raw_rows = []
    for y in range(height):
        row_bytes = bytearray([0])
        for x in range(width):
            r, g, b, a = pixels[y][x]
            row_bytes.extend((r, g, b, a))
        raw_rows.append(bytes(row_bytes))

    def _chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"".join(raw_rows), 9)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _new_canvas(size=18):
    """Şeffaf arka planlı boş RGBA piksel matrisi döndürür."""
    return [[(0, 0, 0, 0) for _ in range(size)] for _ in range(size)]


def _fill_rect(canvas, x1, y1, x2, y2, color):
    """Belirtilen dikdörtgen alanı verilen RGBA rengiyle doldurur."""
    h = len(canvas)
    w = len(canvas[0]) if h else 0
    for y in range(max(0, y1), min(h, y2 + 1)):
        for x in range(max(0, x1), min(w, x2 + 1)):
            canvas[y][x] = color


def _draw_border_rect(canvas, x1, y1, x2, y2, fill, border):
    """Kenarlıklı dikdörtgen çizer."""
    _fill_rect(canvas, x1, y1, x2, y2, border)
    if x2 - x1 >= 2 and y2 - y1 >= 2:
        _fill_rect(canvas, x1 + 1, y1 + 1, x2 - 1, y2 - 1, fill)


def _build_icon_pixels(kind):
    """İkon türüne göre RGBA piksel matrisi oluşturur (kök cihaz ikonları 26x26, diğerleri 18x18)."""
    if kind == "phone":
        c = _new_canvas(26)
        _draw_border_rect(c, 6, 1, 19, 24, (30, 41, 59, 255), (148, 163, 184, 255))
        _fill_rect(c, 11, 2, 14, 2, (203, 213, 225, 255))
        _fill_rect(c, 8, 4, 17, 20, (56, 189, 248, 255))
        _fill_rect(c, 9, 5, 16, 7, (125, 211, 252, 255))
        _fill_rect(c, 11, 22, 14, 23, (226, 232, 240, 255))
        return c
    if kind == "disk":
        c = _new_canvas(26)
        _draw_border_rect(c, 2, 4, 23, 21, (56, 189, 248, 255), (37, 99, 235, 255))
        _fill_rect(c, 4, 6, 21, 8, (186, 230, 253, 255))
        _fill_rect(c, 3, 15, 22, 20, (30, 41, 82, 255))
        _fill_rect(c, 5, 17, 13, 18, (251, 191, 36, 255))
        _fill_rect(c, 18, 17, 20, 18, (34, 197, 94, 255))
        return c
    if kind == "usb":
        c = _new_canvas(26)
        _draw_border_rect(c, 9, 1, 16, 7, (226, 232, 240, 255), (148, 163, 184, 255))
        _fill_rect(c, 11, 3, 11, 5, (71, 85, 105, 255))
        _fill_rect(c, 14, 3, 14, 5, (71, 85, 105, 255))
        _draw_border_rect(c, 6, 7, 19, 24, (20, 184, 166, 255), (15, 118, 110, 255))
        _fill_rect(c, 10, 11, 15, 20, (153, 246, 228, 255))
        return c

    c = _new_canvas(18)
    if kind == "chk_on":
        _draw_border_rect(c, 1, 1, 16, 16, (22, 163, 74, 255), (134, 239, 172, 255))
        for px, py in ((4, 9), (5, 10), (6, 11), (7, 12), (8, 11), (9, 10), (10, 9), (11, 8), (12, 7), (13, 6)):
            _fill_rect(c, px, py, px + 1, py + 1, (255, 255, 255, 255))
        return c
    if kind == "chk_off":
        _draw_border_rect(c, 1, 1, 16, 16, (30, 41, 59, 255), (100, 116, 139, 255))
        return c
    if kind == "chk_partial":
        _draw_border_rect(c, 1, 1, 16, 16, (37, 99, 235, 255), (147, 197, 253, 255))
        _fill_rect(c, 4, 8, 13, 9, (255, 255, 255, 255))
        return c
    if kind == "chk_locked":
        _draw_border_rect(c, 1, 1, 16, 16, (51, 65, 85, 255), (71, 85, 105, 255))
        _fill_rect(c, 5, 8, 12, 9, (148, 163, 184, 255))
        return c
    if kind == "folder":
        _fill_rect(c, 2, 3, 7, 5, (245, 158, 11, 255))
        _draw_border_rect(c, 1, 5, 16, 15, (251, 191, 36, 255), (217, 119, 6, 255))
        _fill_rect(c, 2, 6, 15, 7, (253, 224, 71, 255))
    elif kind == "image":
        _draw_border_rect(c, 2, 3, 15, 14, (56, 189, 248, 255), (224, 242, 254, 255))
        _fill_rect(c, 11, 5, 13, 7, (253, 224, 71, 255))
        _fill_rect(c, 3, 11, 14, 13, (34, 197, 94, 255))
        _fill_rect(c, 5, 9, 9, 11, (34, 197, 94, 255))
    elif kind == "video":
        _draw_border_rect(c, 2, 3, 15, 14, (147, 51, 234, 255), (216, 180, 254, 255))
        for dy in range(-3, 4):
            span = 3 - abs(dy)
            _fill_rect(c, 7, 8 + dy, 7 + span * 2, 8 + dy, (255, 255, 255, 255))
    elif kind == "audio":
        _draw_border_rect(c, 2, 2, 15, 15, (219, 39, 119, 255), (249, 168, 212, 255))
        _fill_rect(c, 7, 5, 12, 6, (255, 255, 255, 255))
        _fill_rect(c, 7, 6, 7, 12, (255, 255, 255, 255))
        _fill_rect(c, 11, 6, 12, 11, (255, 255, 255, 255))
        _fill_rect(c, 5, 11, 7, 13, (255, 255, 255, 255))
        _fill_rect(c, 10, 10, 12, 12, (255, 255, 255, 255))
    elif kind == "doc":
        _draw_border_rect(c, 3, 2, 14, 15, (239, 246, 255, 255), (59, 130, 246, 255))
        _fill_rect(c, 5, 5, 12, 6, (59, 130, 246, 255))
        _fill_rect(c, 5, 8, 12, 9, (96, 165, 250, 255))
        _fill_rect(c, 5, 11, 10, 12, (96, 165, 250, 255))
    elif kind == "archive":
        _draw_border_rect(c, 2, 3, 15, 14, (245, 158, 11, 255), (253, 230, 138, 255))
        _fill_rect(c, 8, 4, 9, 13, (120, 53, 15, 255))
        _fill_rect(c, 7, 7, 10, 9, (254, 243, 199, 255))
    elif kind == "python":
        py_blue = (55, 118, 171, 255)
        py_yellow = (255, 212, 59, 255)
        white = (255, 255, 255, 255)
        # Üst mavi yılan gövdesi + göz
        _fill_rect(c, 6, 2, 12, 4, py_blue)
        _fill_rect(c, 5, 3, 12, 8, py_blue)
        _fill_rect(c, 2, 6, 10, 9, py_blue)
        _fill_rect(c, 7, 3, 8, 4, white)
        # Alt sarı yılan gövdesi + göz
        _fill_rect(c, 7, 9, 15, 11, py_yellow)
        _fill_rect(c, 5, 10, 13, 14, py_yellow)
        _fill_rect(c, 6, 14, 11, 16, py_yellow)
        _fill_rect(c, 10, 14, 11, 15, white)
    elif kind == "markdown":
        _draw_border_rect(c, 2, 3, 15, 14, (23, 37, 84, 255), (103, 232, 249, 255))
        fg_m = (240, 249, 255, 255)
        # Sol 'M' harfi
        _fill_rect(c, 4, 6, 4, 11, fg_m)
        _fill_rect(c, 8, 6, 8, 11, fg_m)
        _fill_rect(c, 5, 7, 5, 8, fg_m)
        _fill_rect(c, 7, 7, 7, 8, fg_m)
        _fill_rect(c, 6, 8, 6, 9, fg_m)
        # Sağ aşağı ok '↓'
        _fill_rect(c, 12, 6, 12, 11, fg_m)
        _fill_rect(c, 11, 9, 13, 10, fg_m)
        _fill_rect(c, 12, 11, 12, 11, fg_m)
    elif kind == "json":
        _draw_border_rect(c, 2, 3, 15, 14, (45, 29, 8, 255), (251, 191, 36, 255))
        fg_j = (254, 243, 199, 255)
        # Sol süslü parantez '{'
        _fill_rect(c, 6, 5, 7, 5, fg_j)
        _fill_rect(c, 6, 6, 6, 7, fg_j)
        _fill_rect(c, 5, 8, 5, 9, fg_j)
        _fill_rect(c, 6, 10, 6, 11, fg_j)
        _fill_rect(c, 6, 12, 7, 12, fg_j)
        # Sağ süslü parantez '}'
        _fill_rect(c, 10, 5, 11, 5, fg_j)
        _fill_rect(c, 11, 6, 11, 7, fg_j)
        _fill_rect(c, 12, 8, 12, 9, fg_j)
        _fill_rect(c, 11, 10, 11, 11, fg_j)
        _fill_rect(c, 10, 12, 11, 12, fg_j)
    elif kind == "word":
        _draw_border_rect(c, 2, 3, 15, 14, (30, 58, 138, 255), (192, 132, 252, 255))
        fg_w = (248, 250, 252, 255)
        _fill_rect(c, 4, 6, 4, 11, fg_w)
        _fill_rect(c, 5, 10, 5, 12, fg_w)
        _fill_rect(c, 8, 8, 9, 11, fg_w)
        _fill_rect(c, 12, 10, 12, 12, fg_w)
        _fill_rect(c, 13, 6, 13, 11, fg_w)
    elif kind == "parent_up":
        border_g = (22, 163, 74, 255)
        bright_g = (74, 222, 128, 255)
        for dy in range(7):
            _fill_rect(c, 8 - dy, 2 + dy, 9 + dy, 2 + dy, border_g)
        _fill_rect(c, 6, 9, 11, 15, border_g)
        for dy in range(5):
            _fill_rect(c, 8 - dy, 3 + dy, 9 + dy, 3 + dy, bright_g)
        _fill_rect(c, 7, 8, 10, 14, bright_g)
    else:
        _draw_border_rect(c, 3, 2, 14, 15, (226, 232, 240, 255), (148, 163, 184, 255))
        _fill_rect(c, 5, 6, 12, 7, (100, 116, 139, 255))
        _fill_rect(c, 5, 9, 12, 10, (100, 116, 139, 255))
    return c


from ib_core.ib_format_utils import ARCHIVE_EXTS, AUDIO_EXTS, DOC_EXTS, IMAGE_EXTS, VIDEO_EXTS


class IconProvider:
    """Treeview bileşenleri için ek kütüphanesiz renkli PNG ikonları üreten ve önbellekleyen yardımcı sınıf."""

    _VIDEO_EXT = VIDEO_EXTS
    _IMAGE_EXT = IMAGE_EXTS
    _AUDIO_EXT = AUDIO_EXTS
    _DOC_EXT = DOC_EXTS
    _ARCHIVE_EXT = ARCHIVE_EXTS

    @classmethod
    def get_icon_key_for_filename(cls, filename):
        """Dosya adının uzantısına göre renkli ikon anahtarını döndürür."""
        ext = os.path.splitext(str(filename))[1].lower()
        if ext in (".py", ".pyw"):
            return "python"
        if ext == ".md":
            return "markdown"
        if ext in (".json", ".jsonl", ".ndjson"):
            return "json"
        if ext in (".docx", ".doc"):
            return "word"
        if ext in cls._VIDEO_EXT:
            return "video"
        if ext in cls._IMAGE_EXT:
            return "image"
        if ext in cls._AUDIO_EXT:
            return "audio"
        if ext in cls._DOC_EXT:
            return "doc"
        if ext in cls._ARCHIVE_EXT:
            return "archive"
        return "file"

    @classmethod
    def get_icon(cls, master, kind):
        """Verilen widget/pencere için istenen türde önbellekli tk.PhotoImage ikonu döndürür."""
        cache = getattr(master, "_mo_icon_cache", None)
        if cache is None:
            cache = {}
            setattr(master, "_mo_icon_cache", cache)
        if kind not in cache:
            pixels = _build_icon_pixels(kind)
            h = len(pixels)
            w = len(pixels[0]) if h else 0
            png_bytes = _encode_rgba_png(w, h, pixels)
            cache[kind] = tk.PhotoImage(master=master, data=png_bytes)
        return cache[kind]
