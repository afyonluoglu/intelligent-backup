import html
import os
import re
import tkinter as tk
import webbrowser
from ib_core.ib_md_constants import ALERT_STYLES, EMOJI_MAP, _slugify
from ib_editor.ib_syntax_highlighter import highlight_python_syntax_range, setup_python_syntax_tags, insert_python_color_swatches
from ib_ui.viewers.ib_md_emoji_renderer import (
    build_emoji_table_cell,
    insert_text_with_color_emojis,
)
from ib_ui.viewers.ib_md_html_helpers import (
    collect_html_p_block,
    create_shields_badge_widget,
    extract_html_alignment,
    merge_multiline_html_lines,
    parse_html_attrs,
    render_html_img_inline,
    resolve_md_anchor,
)
from ib_ui.viewers.ib_md_render_utils import (
    _apply_span_style,
    _extract_refs_and_footnotes,
    _load_md_photo,
    _setup_markdown_tags,
)

_MD_URL_PART = r"(?:[^()\n]|\([^()\n]*\))+"

INLINE_PATTERN = re.compile(
    r"(\\[\\`*_{}\[\]()#+\-.!~])"
    r"|(`[^`]+`)"
    rf"|(!\[[^\]]*\]\({_MD_URL_PART}\))"
    rf"|(\[[^\]]+\]\({_MD_URL_PART}\))"
    r"|(\[[^\]]+\]\[[^\]]+\])"
    r"|(\[\^[^\]]+\])"
    r"|((?<!\*)\*\*\*(?!\s)(?:(?!\*\*\*|<|>)[^\n])+(?<!\s)\*\*\*(?!\*)|(?<!\w)___(?!\s)[^_\n<>]+(?<!\s)___(?!\w))"
    r"|((?<!\*)\*\*(?!\s)(?:(?!\*\*|<|>)[^\n])+(?<!\s)\*\*(?!\*)|(?<!\w)__(?!\s)[^_\n<>]+(?<!\s)__(?!\w))"
    r"|((?<!\*)(?<!\w)\*(?!\s)(?!\.[a-zA-Z0-9])(?=[^*\n<>]*\w)[^*\n<>]+(?<!\s)\*(?!\*)|(?<!\w)_(?!\s)(?=[^_\n<>]*\w)[^_\n<>]+(?<!\s)_(?!\w))"
    r"|(~~[^~\n<>]+~~)"
    r"|((?i:<sub>.*?</sub>|<sup>.*?</sup>|<u>.*?</u>))"
    r"|(<span\s+style=[\"'][^\"']*[\"']\s*>.*?</span>)"
    r"|(:[a-zA-Z0-9_+-]+:)"
    r"|((?i:<a\s+[^>]*href=[\"'][^\"']*[\"'][^>]*>.*?</a>))"
    r"|((?i:<img\s+[^>]+/?>))"
    r"|((?i:<b>.*?</b>|<strong>.*?</strong>))"
    r"|((?i:<i>.*?</i>|<em>.*?</em>))"
    r"|((?i:<del>.*?</del>|<s>.*?</s>))"
    r"|((?i:<code>.*?</code>|<kbd>.*?</kbd>))"
    r"|((?i:<br\s*/?>))"
)


def _bind_link(tb, tag_name, target, anchors):
    """Tıklanabilir iç (#anchor) veya dış (http/https) bağlantı etiketi bağlar."""
    link_meta = getattr(tb, "_md_link_meta", None)
    if isinstance(link_meta, dict):
        link_meta[tag_name] = target
    tb.tag_configure(tag_name, foreground="#58a6ff", underline=True)
    tb.tag_bind(tag_name, "<Enter>", lambda _e=None: tb.configure(cursor="hand2") if tb.winfo_exists() else None)
    tb.tag_bind(tag_name, "<Leave>", lambda _e=None: tb.configure(cursor="xterm") if tb.winfo_exists() else None)

    def _on_click(_event=None, tgt=target):
        if tgt.startswith("#"):
            key = tgt[1:].strip().lower()
            idx = resolve_md_anchor(anchors, key)
            if idx:
                tb.see(idx)
        elif tgt.startswith(("http://", "https://")):
            webbrowser.open(tgt)

    tb.tag_bind(tag_name, "<Button-1>", _on_click)


def _insert_inline(tb, text, base_tags, refs, anchors, dyn_counter, base_dir=None, img_max_w=420, _depth=0):
    """Satır içi Markdown biçimlerini (kalın, italik, kod, link, emoji, HTML) ekler."""
    bs = getattr(tb, "_md_base_size", 11)
    pos = 0
    for m in INLINE_PATTERN.finditer(text):
        if m.start() > pos:
            insert_text_with_color_emojis(tb, html.unescape(text[pos:m.start()]), base_tags, base_size=bs)
        tok = m.group(0)
        if m.group(1):  # Kaçış karakteri \* vb.
            tb.insert("end", tok[1:], tuple(base_tags))
        elif m.group(2):  # `inline code`
            tb.insert("end", f" {tok[1:-1]} ", tuple(base_tags) + ("md_code_inline",))
        elif m.group(3):  # ![alt](url)
            inner = re.match(rf"!\[([^\]]*)\]\(({_MD_URL_PART})\)", tok)
            alt, url = (inner.group(1) or "Görsel", inner.group(2).strip()) if inner else ("Görsel", "")
            badge = create_shields_badge_widget(tb, url, alt_text=alt)
            if badge is not None:
                tb.window_create("end", window=badge)
                tb.insert("end", " ", tuple(base_tags))
            else:
                ltag = f"md_lnk_{dyn_counter[0]}"
                dyn_counter[0] += 1
                _bind_link(tb, ltag, url, anchors)
                insert_text_with_color_emojis(tb, f"🖼️ [{alt}]", tuple(base_tags) + ("md_link", ltag), base_size=bs)
        elif m.group(4):  # [text](url)
            inner = re.match(rf"\[([^\]]+)\]\(({_MD_URL_PART})\)", tok)
            lbl, url = (inner.group(1), inner.group(2).strip()) if inner else (tok, "")
            ltag = f"md_lnk_{dyn_counter[0]}"
            dyn_counter[0] += 1
            _bind_link(tb, ltag, url, anchors)
            insert_text_with_color_emojis(tb, lbl, tuple(base_tags) + ("md_link", ltag), base_size=bs)
        elif m.group(5):  # [text][ref]
            inner = re.match(r"\[([^\]]+)\]\[([^\]]+)\]", tok)
            lbl, rkey = (inner.group(1), inner.group(2).strip().lower()) if inner else (tok, "")
            url = refs.get(rkey, "")
            ltag = f"md_lnk_{dyn_counter[0]}"
            dyn_counter[0] += 1
            _bind_link(tb, ltag, url, anchors)
            insert_text_with_color_emojis(tb, lbl, tuple(base_tags) + ("md_link", ltag), base_size=bs)
        elif m.group(6):  # [^1]
            fid = tok[2:-1].strip()
            ltag = f"md_lnk_{dyn_counter[0]}"
            dyn_counter[0] += 1
            _bind_link(tb, ltag, f"#fn-{fid.lower()}", anchors)
            tb.insert("end", f"[{fid}]", tuple(base_tags) + ("md_footnote_ref", ltag))
        elif m.group(7):  # ***bold italic***
            inner_bi = tok[3:-3]
            if _depth < 3 and INLINE_PATTERN.search(inner_bi):
                _insert_inline(tb, inner_bi, list(base_tags) + ["md_bold_italic"], refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1)
            else:
                tb.insert("end", inner_bi, tuple(base_tags) + ("md_bold_italic",))
        elif m.group(8):  # **bold**
            inner_b = tok[2:-2]
            if _depth < 3 and INLINE_PATTERN.search(inner_b):
                _insert_inline(tb, inner_b, list(base_tags) + ["md_bold"], refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1)
            else:
                tb.insert("end", inner_b, tuple(base_tags) + ("md_bold",))
        elif m.group(9):  # *italic*
            inner_i = tok[1:-1]
            if _depth < 3 and INLINE_PATTERN.search(inner_i):
                _insert_inline(tb, inner_i, list(base_tags) + ["md_italic"], refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1)
            else:
                tb.insert("end", inner_i, tuple(base_tags) + ("md_italic",))
        elif m.group(10):  # ~~strike~~
            tb.insert("end", tok[2:-2], tuple(base_tags) + ("md_strike",))
        elif m.group(11):  # <sub> / <sup> / <u>
            tok_low = tok.lower()
            inner_txt = re.sub(r"(?i)^<(?:sub|sup|u)>|</(?:sub|sup|u)>$", "", tok)
            sub_tag = "md_sub" if tok_low.startswith("<sub>") else ("md_sup" if tok_low.startswith("<sup>") else "md_underline")
            if _depth < 4 and INLINE_PATTERN.search(inner_txt):
                _insert_inline(
                    tb, inner_txt, list(base_tags) + [sub_tag], refs, anchors, dyn_counter,
                    base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1,
                )
            else:
                insert_text_with_color_emojis(tb, html.unescape(inner_txt), tuple(base_tags) + (sub_tag,), base_size=bs)
        elif m.group(12):  # <span style="...">...</span>
            sm = re.match(r"<span\s+style=[\"']([^\"']*)[\"']\s*>(.*?)</span>", tok, re.I | re.S)
            if sm:
                _apply_span_style(tb, sm.group(2), sm.group(1), base_tags, dyn_counter)
        elif m.group(13):  # :emoji:
            insert_text_with_color_emojis(tb, EMOJI_MAP.get(tok.lower(), tok), base_tags, base_size=bs)
        elif m.group(14):  # HTML <a href="...">...</a>
            am = re.match(r"<a\s+([^>]*)>(.*?)</a>", tok, re.I | re.S)
            if am:
                a_attrs = parse_html_attrs(am.group(1))
                href = (a_attrs.get("href") or "").strip()
                a_inner = am.group(2)
                ltag = f"md_lnk_{dyn_counter[0]}"
                dyn_counter[0] += 1
                _bind_link(tb, ltag, href, anchors)
                if _depth < 3 and INLINE_PATTERN.search(a_inner):
                    _insert_inline(tb, a_inner, list(base_tags) + ["md_link", ltag], refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1)
                else:
                    clean_lbl = re.sub(r"<[^>]+>", "", a_inner)
                    insert_text_with_color_emojis(tb, clean_lbl, tuple(base_tags) + ("md_link", ltag), base_size=bs)
        elif m.group(15):  # HTML <img ...>
            render_html_img_inline(
                tb, tok, base_tags, anchors, dyn_counter, base_dir, img_max_w,
                _load_md_photo, _bind_link, standalone=False,
            )
        elif m.group(16):  # HTML <b> / <strong>
            inner_b = re.sub(r"(?i)^<(?:b|strong)>|</(?:b|strong)>$", "", tok)
            next_tag = "md_bold_italic" if "md_italic" in base_tags else "md_bold"
            if _depth < 4 and INLINE_PATTERN.search(inner_b):
                _insert_inline(
                    tb, inner_b, list(base_tags) + [next_tag], refs, anchors, dyn_counter,
                    base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1,
                )
            else:
                insert_text_with_color_emojis(tb, html.unescape(inner_b), tuple(base_tags) + (next_tag,), base_size=bs)
        elif m.group(17):  # HTML <i> / <em>
            inner_i = re.sub(r"(?i)^<(?:i|em)>|</(?:i|em)>$", "", tok)
            next_tag = "md_bold_italic" if "md_bold" in base_tags else "md_italic"
            if _depth < 4 and INLINE_PATTERN.search(inner_i):
                _insert_inline(
                    tb, inner_i, list(base_tags) + [next_tag], refs, anchors, dyn_counter,
                    base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1,
                )
            else:
                insert_text_with_color_emojis(tb, html.unescape(inner_i), tuple(base_tags) + (next_tag,), base_size=bs)
        elif m.group(18):  # HTML <del> / <s>
            inner_s = re.sub(r"(?i)^<(?:del|s)>|</(?:del|s)>$", "", tok)
            if _depth < 4 and INLINE_PATTERN.search(inner_s):
                _insert_inline(
                    tb, inner_s, list(base_tags) + ["md_strike"], refs, anchors, dyn_counter,
                    base_dir=base_dir, img_max_w=img_max_w, _depth=_depth + 1,
                )
            else:
                insert_text_with_color_emojis(tb, html.unescape(inner_s), tuple(base_tags) + ("md_strike",), base_size=bs)
        elif m.group(19):  # HTML <code> / <kbd>
            inner_c = re.sub(r"(?i)^<(?:code|kbd)>|</(?:code|kbd)>$", "", tok)
            tb.insert("end", f" {html.unescape(inner_c)} ", tuple(base_tags) + ("md_code_inline",))
        elif m.group(20):  # HTML <br> / <br/>
            if text[m.end():].strip() or _depth > 0:
                tb.insert("end", "\n", tuple(base_tags))
        pos = m.end()

    if pos < len(text):
        insert_text_with_color_emojis(tb, html.unescape(text[pos:]), base_tags, base_size=bs)


def _render_image_gallery_row(tb, cells, base_dir, max_cell_w=380):
    """Görsel içeren HTML veya Markdown tablo satırını yan yana görsel kartları olarak çizer."""
    bs = max(9, min(22, int(getattr(tb, "_md_base_size", 11))))
    row_frame = tk.Frame(tb, bg="#1d222b", bd=0, padx=6, pady=6)
    placed = False
    export_cells = []
    for src, caption, req_w in cells:
        w_lim = min(max_cell_w, req_w) if req_w else max_cell_w
        photo = _load_md_photo(tb, src, base_dir, max_w=w_lim, max_h=340)
        export_cells.append((getattr(photo, "_md_src_path", "") or src, caption, w_lim))
        cell_fr = tk.Frame(row_frame, bg="#232933", bd=1, relief="solid", padx=6, pady=6)
        cell_fr.pack(side="left", padx=6, pady=2)
        if photo is not None:
            tk.Label(cell_fr, image=photo, bg="#232933", bd=0).pack()
            placed = True
        else:
            tk.Label(cell_fr, text=f"🖼️ [{caption or src}]", bg="#232933", fg="#58a6ff", font=("Segoe UI", bs)).pack()
        if caption:
            tk.Label(
                cell_fr, text=caption, bg="#232933", fg="#e6edf3",
                font=("Segoe UI", bs, "bold"), wraplength=max(160, w_lim), justify="center"
            ).pack(pady=(4, 0))
    if placed or cells:
        setattr(row_frame, "_md_export_meta", {"kind": "image_gallery", "cells": export_cells})
        tb.window_create("end", window=row_frame)
        tb.insert("end", "\n")


def _render_html_table(tb, html_block, base_dir, img_max_w=400):
    """HTML <table> bloğundaki satırları ve <img> hücrelerini yan yana görsel veya metin olarak çizer."""
    tr_blocks = re.findall(r"<tr[^>]*>(.*?)</tr>", html_block, re.I | re.S)
    for tr in tr_blocks:
        td_blocks = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.I | re.S)
        if not td_blocks:
            continue
        img_cells = []
        for td in td_blocks:
            m_img = re.search(r"<img\s+([^>]+)>", td, re.I)
            if m_img:
                attrs = m_img.group(1)
                m_src = re.search(r'src=["\']([^"\']+)["\']', attrs, re.I)
                m_alt = re.search(r'alt=["\']([^"\']*)["\']', attrs, re.I)
                m_w = re.search(r'width=["\']?(\d+)(%?)', attrs, re.I)
                src = m_src.group(1) if m_src else ""
                cap = re.sub(r"<[^>]+>", "", re.sub(r"<img[^>]*>", "", td)).strip() or (m_alt.group(1) if m_alt else "")
                req_w = int(m_w.group(1)) if (m_w and not m_w.group(2)) else None
                img_cells.append((src, cap, req_w))
        if img_cells:
            per_w = max(140, int((img_max_w * 1.9) / max(1, len(img_cells))))
            _render_image_gallery_row(tb, img_cells, base_dir, max_cell_w=per_w)
        else:
            row_txt = " | ".join(re.sub(r"<[^>]+>", "", td).strip() for td in td_blocks)
            tb.insert("end", row_txt + "\n", ("md_table_row",))


def _render_table(tb, table_lines, base_dir=None, img_max_w=400):
    """Markdown tablosunu grid tabanlı koyu tema tablosu veya yan yana görseller olarak çizer."""
    rows = []
    for ln in table_lines:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        rows.append(cells)
    if len(rows) < 2:
        return
    header = rows[0]
    data_rows = rows[2:] if re.match(r"^[:\-\s|]+$", table_lines[1].strip()) else rows[1:]
    col_count = max(len(r) for r in [header] + data_rows)

    def _extract_standalone_image(cell_txt):
        cleaned = cell_txt.strip()
        if not cleaned or "`" in cleaned:
            return None
        m_im = re.fullmatch(rf"!\[([^\]]*)\]\(({_MD_URL_PART})\)", cleaned)
        if not m_im:
            return None
        return m_im.group(1), m_im.group(2).strip()

    non_empty_cells = [c for r in data_rows for c in r if c.strip()]
    is_img_gallery = bool(non_empty_cells) and all(
        _extract_standalone_image(c) is not None for c in non_empty_cells
    )
    if is_img_gallery and base_dir:
        per_w = max(140, int((img_max_w * 1.9) / max(1, col_count)))
        for r in data_rows:
            img_cells = []
            for idx_c in range(col_count):
                cell_txt = r[idx_c] if idx_c < len(r) else ""
                im_info = _extract_standalone_image(cell_txt)
                if im_info:
                    alt_txt, src_txt = im_info
                    cap = alt_txt or (header[idx_c] if idx_c < len(header) else "")
                    img_cells.append((src_txt, cap, None))
            if img_cells:
                _render_image_gallery_row(tb, img_cells, base_dir, max_cell_w=per_w)
        return

    tbl = tk.Frame(tb, bg="#30363d", bd=1, relief="solid")
    total_w = max(320, int(img_max_w * 1.85))
    col_wrap = max(110, int(total_w / max(1, col_count)) - 16)

    def _clean_cell(txt):
        return re.sub(r"[`*]", "", txt).strip()

    bs = max(9, min(22, int(getattr(tb, "_md_base_size", 11))))
    tbl_em_px = max(14, int(round(bs * 1.35)))
    for c_idx in range(col_count):
        h_txt = _clean_cell(header[c_idx] if c_idx < len(header) else "")
        lbl = build_emoji_table_cell(
            tbl, tb, h_txt, bg="#1f3a5f", fg="#ffffff",
            font=("Segoe UI", bs, "bold"), wraplength=col_wrap, padx=8, pady=5, emoji_px=tbl_em_px,
        )
        lbl.grid(row=0, column=c_idx, sticky="nsew", padx=1, pady=1)

    for r_idx, r in enumerate(data_rows):
        row_bg = "#1d222b" if r_idx % 2 == 0 else "#242a35"
        for c_idx in range(col_count):
            c_txt = _clean_cell(r[c_idx] if c_idx < len(r) else "")
            lbl = build_emoji_table_cell(
                tbl, tb, c_txt, bg=row_bg, fg="#e6edf3",
                font=("Segoe UI", bs), wraplength=col_wrap, padx=8, pady=4, emoji_px=tbl_em_px,
            )
            lbl.grid(row=r_idx + 1, column=c_idx, sticky="nsew", padx=1, pady=1)

    for c_idx in range(col_count):
        tbl.grid_columnconfigure(c_idx, weight=1)
    setattr(tbl, "_md_export_meta", {"kind": "table", "header": header, "rows": data_rows})
    tb.window_create("end", window=tbl)
    tb.insert("end", "\n")


def render_markdown_to_text(textbox, md_text, base_size=11, toc_out=None, base_dir=None, img_max_w=420):
    """Verilen Markdown metnini CTkTextbox veya tk.Text bileşenine zengin biçimlendirme ile çizer."""
    tb = getattr(textbox, "_textbox", textbox)
    setattr(tb, "_md_base_size", base_size)
    setattr(tb, "_md_emoji_photos", {})
    setattr(tb, "_md_images", [])
    setattr(tb, "_md_image_meta", {})
    setattr(tb, "_md_link_meta", {})
    setattr(tb, "_md_alert_meta", {})
    setattr(tb, "_md_perf", {"pil_count": 0, "pil_s": 0.0, "photo_count": 0, "photo_s": 0.0})
    for old_tag in list(tb.tag_names()):
        if old_tag.startswith(("md_lnk_", "md_dyn_", "md_box_")):
            try:
                tb.tag_delete(old_tag)
            except tk.TclError:
                pass
    _setup_markdown_tags(tb, base_size=base_size)
    setup_python_syntax_tags(tb)

    raw_lines = md_text.replace("\r\n", "\n").split("\n")
    lines, refs, footnotes = _extract_refs_and_footnotes(raw_lines)
    lines = merge_multiline_html_lines(lines)
    anchors = {}
    dyn_counter = [0]
    align_stack = []

    def _align_tags(tags, override_align=""):
        eff = override_align or (align_stack[-1] if align_stack else "")
        out = list(tags)
        if eff == "center" and "md_center" not in out:
            out.append("md_center")
        elif eff == "right" and "md_right" not in out:
            out.append("md_right")
        return out

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 1) HTML <figure>, <table>, <p>, <img>, <div align/style="..."> kutuları
        if stripped.startswith("<table"):
            html_lines = [line]
            i += 1
            while i < n and "</table>" not in lines[i].lower():
                html_lines.append(lines[i])
                i += 1
            if i < n:
                html_lines.append(lines[i])
                i += 1
            _render_html_table(tb, "\n".join(html_lines), base_dir, img_max_w=img_max_w)
            continue
        if stripped.startswith("<figure"):
            m_id = re.search(r'id=["\']([^"\']+)["\']', stripped)
            if m_id:
                anchors[m_id.group(1).strip().lower()] = tb.index("end-1c")
            i += 1
            continue
        if stripped.lower() == "</div>":
            if align_stack:
                align_stack.pop()
            i += 1
            continue
        if stripped.lower() in ("</figure>", "<details>", "</details>"):
            i += 1
            continue
        if re.match(r"^<br\s*/?>$", stripped, re.I):
            tb.insert("end", "\n")
            i += 1
            continue
        m_sum = re.match(r"^<summary>(.*?)</summary>$", stripped, re.I)
        if m_sum:
            tb.insert("end", m_sum.group(1).strip() + "\n", tuple(_align_tags(["md_h4"])))
            i += 1
            continue
        if re.match(r"^<p(?:\s+[^>]*)?>", stripped, re.I):
            p_inner, p_align, next_i = collect_html_p_block(lines, i)
            eff_tags = _align_tags(["md_body"], override_align=p_align)
            for p_part in p_inner.split("\n"):
                if p_part.strip():
                    _insert_inline(
                        tb, p_part.strip(), eff_tags, refs, anchors, dyn_counter,
                        base_dir=base_dir, img_max_w=img_max_w,
                    )
                    tb.insert("end", "\n", tuple(eff_tags))
            if p_inner.strip():
                tb.insert("end", "\n")
            i = next_i
            continue
        m_html_img = re.match(r"^(<img\s+[^>]+/?>)\s*(?:<br\s*/?>\s*)*$", stripped, re.I)
        if m_html_img:
            render_html_img_inline(
                tb, m_html_img.group(1), _align_tags(["md_body"]), anchors, dyn_counter,
                base_dir, int(img_max_w * 1.7), _load_md_photo, _bind_link, standalone=True,
            )
            i += 1
            continue
        if stripped.lower().startswith("<div"):
            m_st = re.search(r'style=["\']([^"\']+)["\']', stripped)
            style_str = m_st.group(1) if m_st else ""
            has_box_style = bool(re.search(r"(?:background(?:-color)?|(?:^|;)\s*color)\s*:", style_str, re.I))
            if not has_box_style:
                align_stack.append(extract_html_alignment(stripped))
                i += 1
                continue
            box_lines = []
            i += 1
            while i < n and not lines[i].strip().lower().startswith("</div>"):
                box_lines.append(lines[i].strip())
                i += 1
            i += 1
            btag = f"md_box_{dyn_counter[0]}"
            dyn_counter[0] += 1
            bg_m = re.search(r"background(?:-color)?\s*:\s*([^;\"']+)", style_str, re.I)
            fg_m = re.search(r"(?:^|;)\s*color\s*:\s*([^;\"']+)", style_str, re.I)
            tb.tag_configure(
                btag,
                background=bg_m.group(1).strip() if bg_m else "#1f2937",
                foreground=fg_m.group(1).strip() if fg_m else "#e5e7eb",
                font=("Segoe UI", 11, "bold"),
                lmargin1=14, lmargin2=14, rmargin=14, spacing1=4, spacing3=4
            )
            tb.insert("end", "\n".join(box_lines) + "\n", (btag,))
            continue

        # 2) Kod blokları ```lang
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            hdr_lbl = f" 🐍 {lang or 'kod'} " if lang in ("python", "py") else f" 💻 {lang or 'kod'} "
            insert_text_with_color_emojis(tb, hdr_lbl, ("md_code_hdr",), base_size=base_size)
            tb.insert("end", "\n", ("md_code_hdr",))
            code_start = tb.index("end-1c")
            tb.insert("end", "\n".join(code_lines) + "\n", ("md_code_block",))
            if lang in ("python", "py") and code_lines:
                base_line = int(code_start.split(".")[0])
                end_line = base_line + len(code_lines) - 1
                highlight_python_syntax_range(tb, base_line, end_line, highlight_context_vars=False)
                insert_python_color_swatches(tb, start_index=code_start, end_index="end-1c")
            continue

        # 3) Tablolar | a | b |
        if stripped.startswith("|") and "|" in stripped[1:]:
            t_lines = []
            while i < n and lines[i].strip().startswith("|"):
                t_lines.append(lines[i])
                i += 1
            _render_table(tb, t_lines, base_dir=base_dir, img_max_w=img_max_w)
            continue

        # Tek başına yerel görsel satırı ![alt](src)
        m_solo_img = re.match(rf"^!\[([^\]]*)\]\(({_MD_URL_PART})\)\s*$", stripped)
        if m_solo_img and base_dir:
            photo = _load_md_photo(tb, m_solo_img.group(2).strip(), base_dir, max_w=img_max_w, max_h=340)
            if photo is not None:
                img_name = tb.image_create("end", image=photo)
                tb._md_image_meta[str(img_name)] = {
                    "path": getattr(photo, "_md_src_path", ""),
                    "alt": m_solo_img.group(1) or os.path.basename(m_solo_img.group(2).strip()),
                }
                tb.insert("end", "\n", tuple(_align_tags(["md_body"])))
                i += 1
                continue

        # 4) Yatay çizgi ---
        if re.match(r"^(\*\s*){3,}$|^(-\s*){3,}$|^(_\s*){3,}$", stripped):
            tb.insert("end", "─" * 48 + "\n", ("md_hr",))
            i += 1
            continue

        # 5) Başlıklar # H1..H6
        m_h = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if m_h:
            lvl = len(m_h.group(1))
            htext = m_h.group(2).strip()
            h_idx = tb.index("end-1c")
            anchors[_slugify(htext)] = h_idx
            if toc_out is not None:
                toc_out.append((lvl, htext, h_idx))
            h_tags = _align_tags([f"md_h{lvl}"])
            _insert_inline(tb, htext, h_tags, refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w)
            tb.insert("end", "\n", tuple(h_tags))
            i += 1
            continue

        # 6) Alıntı & GitHub Uyarıları (> / >> / > [!NOTE])
        if stripped.startswith(">"):
            m_al = re.match(r"^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$", stripped, re.I)
            if m_al:
                kind = m_al.group(1).upper()
                title, bg_c, fg_c = ALERT_STYLES[kind]
                atag = f"md_alert_{dyn_counter[0]}"
                dyn_counter[0] += 1
                tb._md_alert_meta[atag] = kind
                tb.tag_configure(atag, background=bg_c, foreground=fg_c, font=("Segoe UI", 11, "bold"), lmargin1=12, lmargin2=12, spacing1=4, spacing3=2)
                insert_text_with_color_emojis(tb, title, (atag,), base_size=base_size)
                tb.insert("end", "\n", (atag,))
                i += 1
                continue
            depth = 2 if stripped.startswith(">>") else 1
            q_txt = stripped.lstrip(">").strip()
            tb.insert("end", "▌ " * depth, ("md_quote_bar",))
            _insert_inline(tb, q_txt, ["md_quote"], refs, anchors, dyn_counter)
            tb.insert("end", "\n", ("md_quote",))
            i += 1
            continue

        # 7) Görev Listesi (- [x] / - [ ])
        m_chk = re.match(r"^(\s*)[-*+]\s+\[([ xX])\]\s+(.+)$", line)
        if m_chk:
            done = m_chk.group(2).lower() == "x"
            ltag = "md_list_sub" if len(m_chk.group(1)) >= 2 else "md_list"
            tb.insert("end", "☑ " if done else "☐ ", (ltag, "md_check_done" if done else "md_check_todo"))
            _insert_inline(tb, m_chk.group(3), [ltag], refs, anchors, dyn_counter)
            tb.insert("end", "\n", (ltag,))
            i += 1
            continue

        # 8) Sırasız / Sıralı Listeler
        m_ul = re.match(r"^(\s*)[-*+]\s+(.+)$", line)
        if m_ul:
            is_sub = len(m_ul.group(1)) >= 2
            ltag = "md_list_sub" if is_sub else "md_list"
            tb.insert("end", "◦ " if is_sub else "• ", (ltag,))
            _insert_inline(tb, m_ul.group(2), [ltag], refs, anchors, dyn_counter)
            tb.insert("end", "\n", (ltag,))
            i += 1
            continue

        m_ol = re.match(r"^(\s*)(\d+)\.\s+(.+)$", line)
        if m_ol:
            is_sub = len(m_ol.group(1)) >= 2
            ltag = "md_list_sub" if is_sub else "md_list"
            tb.insert("end", f"{m_ol.group(2)}. ", (ltag, "md_bold"))
            _insert_inline(tb, m_ol.group(3), [ltag], refs, anchors, dyn_counter)
            tb.insert("end", "\n", (ltag,))
            i += 1
            continue

        # 9) Normal paragraf / boş satır
        if not stripped:
            tb.insert("end", "\n")
        else:
            p_tags = _align_tags(["md_body"])
            _insert_inline(tb, line.rstrip(), p_tags, refs, anchors, dyn_counter, base_dir=base_dir, img_max_w=img_max_w)
            tb.insert("end", "\n", tuple(p_tags))
        i += 1

    # Dipnotlar bölümü
    if footnotes:
        tb.insert("end", "\n" + "─" * 32 + "\n", ("md_hr",))
        tb.insert("end", "Dipnotlar\n", ("md_h4",))
        for fid, ftext in footnotes.items():
            anchors[f"fn-{fid.lower()}"] = tb.index("end-1c")
            tb.insert("end", f"[{fid}] ", ("md_footnote_def", "md_bold"))
            _insert_inline(tb, ftext, ["md_footnote_def"], refs, anchors, dyn_counter)
            tb.insert("end", "\n", ("md_footnote_def",))
