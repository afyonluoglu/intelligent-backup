"""Markdown görüntüleyici için tipografi etiketi, referans/dipnot ayrıştırma, span stil ve görsel yükleme yardımcıları."""

import os
import re
import time
import tkinter as tk
from PIL import Image, ImageTk


def _setup_markdown_tags(tb, base_size=11):
    """Tkinter Text bileşeni için tüm Markdown tipografi ve renk etiketlerini tanımlar."""
    base_font = "Segoe UI"
    mono_font = "Consolas"
    bs = max(9, min(22, int(base_size)))
    ms = max(8, bs - 1)

    tb.tag_configure("md_body", font=(base_font, bs), foreground="#e6edf3", spacing1=2, spacing3=3)
    tb.tag_configure("md_center", justify="center")
    tb.tag_configure("md_right", justify="right")
    tb.tag_configure("md_bold", font=(base_font, bs, "bold"), foreground="#ffffff")
    tb.tag_configure("md_italic", font=(base_font, bs, "italic"), foreground="#e6edf3")
    tb.tag_configure("md_bold_italic", font=(base_font, bs, "bold italic"), foreground="#ffffff")
    tb.tag_configure("md_strike", font=(base_font, bs, "overstrike"), foreground="#8b949e")
    tb.tag_configure("md_underline", underline=True)
    tb.tag_configure("md_sub", font=(base_font, max(7, bs - 3)), offset=-3, foreground="#b0bec5")
    tb.tag_configure("md_sup", font=(base_font, max(7, bs - 3)), offset=4, foreground="#b0bec5")
    tb.tag_configure("md_code_inline", font=(mono_font, ms), background="#2d333b", foreground="#ffa657")
    tb.tag_configure("md_code_block", font=(mono_font, ms), background="#161b22", foreground="#e6edf3", lmargin1=14, lmargin2=14, rmargin=10)
    tb.tag_configure("md_code_hdr", font=(mono_font, max(8, ms - 1), "bold"), background="#21262d", foreground="#79c0ff", lmargin1=14, lmargin2=14, rmargin=10, spacing1=6)
    tb.tag_configure("md_hr", font=(mono_font, 9), foreground="#3b4351", spacing1=4, spacing3=4)
    tb.tag_configure("md_quote", font=(base_font, bs, "italic"), background="#21262d", foreground="#b0bec5", lmargin1=14, lmargin2=22, rmargin=10, spacing1=2, spacing3=2)
    tb.tag_configure("md_quote_bar", font=(mono_font, bs, "bold"), background="#21262d", foreground="#58a6ff", lmargin1=10)
    tb.tag_configure("md_list", font=(base_font, bs), foreground="#e6edf3", lmargin1=14, lmargin2=28, spacing1=1, spacing3=2)
    tb.tag_configure("md_list_sub", font=(base_font, bs), foreground="#e6edf3", lmargin1=32, lmargin2=46, spacing1=1, spacing3=2)
    tb.tag_configure("md_check_done", font=(base_font, bs, "bold"), foreground="#66bb6a")
    tb.tag_configure("md_check_todo", font=(base_font, bs, "bold"), foreground="#90a4ae")
    tb.tag_configure("md_table_hdr", font=(mono_font, ms, "bold"), background="#1f3a5f", foreground="#ffffff", lmargin1=8)
    tb.tag_configure("md_table_row", font=(mono_font, ms), background="#1d222b", foreground="#e6edf3", lmargin1=8)
    tb.tag_configure("md_table_alt", font=(mono_font, ms), background="#242a35", foreground="#e6edf3", lmargin1=8)
    tb.tag_configure("md_table_border", font=(mono_font, ms), foreground="#444c56", lmargin1=8)
    tb.tag_configure("md_link", font=(base_font, bs), foreground="#58a6ff", underline=True)
    tb.tag_configure("md_footnote_ref", font=(base_font, max(8, bs - 2), "bold"), offset=4, foreground="#58a6ff")
    tb.tag_configure("md_footnote_def", font=(base_font, ms), foreground="#9ca3af", lmargin1=12, lmargin2=24)

    heading_specs = {
        1: (bs + 7, "#79c0ff", 10, 6),
        2: (bs + 4, "#58a6ff", 8, 4),
        3: (bs + 2, "#a5d6ff", 6, 3),
        4: (bs + 1, "#d2a8ff", 5, 2),
        5: (bs, "#b0bec5", 4, 2),
        6: (bs, "#8b949e", 4, 2),
    }
    for lvl, (sz, col, sp1, sp3) in heading_specs.items():
        tb.tag_configure(
            f"md_h{lvl}",
            font=(base_font, sz, "bold"),
            foreground=col,
            spacing1=sp1,
            spacing3=sp3
        )


def _extract_refs_and_footnotes(lines):
    """Referans link tanımları ([id]: url) ile dipnot tanımlarını ([^id]: metin) ayırır."""
    refs = {}
    footnotes = {}
    body_lines = []
    ref_re = re.compile(r"^\[([^\^\]]+)\]:\s*(\S+)")
    fn_re = re.compile(r"^\[\^([^\]]+)\]:\s*(.+)$")

    for line in lines:
        s = line.strip()
        m_fn = fn_re.match(s)
        if m_fn:
            footnotes[m_fn.group(1).strip()] = m_fn.group(2).strip()
            continue
        m_ref = ref_re.match(s)
        if m_ref:
            refs[m_ref.group(1).strip().lower()] = m_ref.group(2).strip()
            continue
        body_lines.append(line)
    return body_lines, refs, footnotes


def _apply_span_style(tb, text, style_str, base_tags, dyn_counter):
    """HTML <span style="..."> içindeki color ve font-size stillerini uygular."""
    tag = f"md_dyn_{dyn_counter[0]}"
    dyn_counter[0] += 1
    cfg = {}
    m_col = re.search(r"color\s*:\s*([^;\"']+)", style_str, re.I)
    if m_col:
        cfg["foreground"] = m_col.group(1).strip()
    m_sz = re.search(r"font-size\s*:\s*(\d+)", style_str, re.I)
    if m_sz:
        px = max(9, min(26, int(int(m_sz.group(1)) * 0.78)))
        cfg["font"] = ("Segoe UI", px, "bold")
    if cfg:
        try:
            tb.tag_configure(tag, **cfg)
            tb.insert("end", text, tuple(base_tags) + (tag,))
            return
        except tk.TclError:
            pass
    tb.insert("end", text, tuple(base_tags))


def _load_md_photo(tb, src, base_dir, max_w=420, max_h=300):
    """Yerel görsel dosyasını yalnızca base_dir sınırları içinden Pillow ile ölçekleyip ImageTk.PhotoImage olarak döndürür."""
    if not src or not base_dir or src.startswith(("http://", "https://")):
        return None
    clean_src = src.strip().strip('"').strip("'")
    if clean_src.startswith(("\\\\", "//")) or os.path.isabs(clean_src) or os.path.splitdrive(clean_src)[0]:
        return None
    base_real = os.path.realpath(os.path.abspath(base_dir))
    full_path = os.path.realpath(os.path.abspath(os.path.join(base_real, clean_src.replace("/", os.sep))))
    try:
        if os.path.normcase(os.path.commonpath([base_real, full_path])) != os.path.normcase(base_real):
            return None
    except ValueError:
        return None
    if not os.path.isfile(full_path):
        return None

    ext = os.path.splitext(full_path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp"):
        return None

    try:
        t_pil = time.perf_counter()
        with Image.open(full_path) as img:
            w, h = img.size
            scale = min(max(100, int(max_w)) / max(1, w), max(80, int(max_h)) / max(1, h))
            if scale < 1.0:
                nw = max(1, int(w * scale))
                nh = max(1, int(h * scale))
                resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                resized = img.resize((nw, nh), resample)
            else:
                resized = img.copy()
        if resized.mode not in ("RGB", "RGBA", "L", "1"):
            resized = resized.convert("RGBA")
        perf = getattr(tb, "_md_perf", None)
        if perf is not None:
            perf["pil_count"] += 1
            perf["pil_s"] += time.perf_counter() - t_pil
    except Exception:
        return None

    try:
        t_ph = time.perf_counter()
        photo = ImageTk.PhotoImage(resized, master=tb)
        if perf is not None:
            perf["photo_count"] += 1
            perf["photo_s"] += time.perf_counter() - t_ph
        imgs = getattr(tb, "_md_images", None)
        if imgs is None:
            imgs = []
            setattr(tb, "_md_images", imgs)
        imgs.append(photo)
        setattr(photo, "_md_src_path", full_path)
        return photo
    except tk.TclError:
        return None
