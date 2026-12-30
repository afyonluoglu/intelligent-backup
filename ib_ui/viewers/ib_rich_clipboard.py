"""Markdown Önizleyici ve Python Editör için Word / Yazdırma (Açık Sayfa) uyumlu CF_HTML pano dışa aktarım motoru."""

import colorsys
import html
import os
from pathlib import Path
import re
import time
import tkinter as tk
from ib_editor.ib_syntax_highlighter import highlight_python_syntax_range, setup_python_syntax_tags

PY_LIGHT_TAG_COLORS = {
    "py_comment": "#008000",
    "py_string": "#A31515",
    "py_control": "#AF00DB",
    "py_keyword": "#0000FF",
    "py_number": "#098658",
    "py_builtin": "#795E26",
    "py_type": "#267F99",
    "py_const": "#0070C1",
    "py_var": "#001080",
    "py_bracket": "#795E26",
}

MD_LIGHT_ALERT_STYLES = {
    "NOTE": ("ℹ️ Not", "#EEF5FC", "#1D6FD8", "#0F3D75"),
    "TIP": ("💡 İpucu", "#EDF7ED", "#2E7D32", "#1B5E20"),
    "IMPORTANT": ("❗ Önemli", "#F4EEFC", "#7B1FA2", "#4A148C"),
    "WARNING": ("⚠️ Uyarı", "#FFF8E1", "#E65100", "#8D4004"),
    "CAUTION": ("🚨 Dikkat", "#FDECEA", "#C62828", "#7F1D1D"),
}

MD_LIGHT_HEADING_COLORS = {
    1: "#0F3D75",
    2: "#155799",
    3: "#1B6CA8",
    4: "#5B2C83",
    5: "#334155",
    6: "#475569",
}

_CF_HTML_TEMPLATE = (
    "Version:0.9\r\n"
    "StartHTML:{start_html:010d}\r\n"
    "EndHTML:{end_html:010d}\r\n"
    "StartFragment:{start_frag:010d}\r\n"
    "EndFragment:{end_frag:010d}\r\n"
)


def build_cf_html_bytes(fragment_html):
    """HTML parçasını Windows CF_HTML başlığındaki UTF-8 bayt ofsetleriyle paketler."""
    frag = str(fragment_html or "")
    prefix = '<html>\r\n<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"></head>\r\n<body>\r\n<!--StartFragment-->'
    suffix = "<!--EndFragment-->\r\n</body>\r\n</html>"
    dummy_hdr = _CF_HTML_TEMPLATE.format(start_html=0, end_html=0, start_frag=0, end_frag=0)

    hdr_len = len(dummy_hdr.encode("utf-8"))
    pre_len = len(prefix.encode("utf-8"))
    frag_len = len(frag.encode("utf-8"))
    suf_len = len(suffix.encode("utf-8"))

    start_html = hdr_len
    start_frag = hdr_len + pre_len
    end_frag = start_frag + frag_len
    end_html = end_frag + suf_len

    header = _CF_HTML_TEMPLATE.format(
        start_html=start_html,
        end_html=end_html,
        start_frag=start_frag,
        end_frag=end_frag,
    )
    return (header + prefix + frag + suffix).encode("utf-8")


def copy_rich_html_to_clipboard(fragment_html, plain_text, tk_widget=None):
    """Windows panosuna aynı anda CF_HTML (Word/HTML) ve CF_UNICODETEXT (düz metin) yazar."""
    cf_bytes = build_cf_html_bytes(fragment_html)
    plain = str(plain_text or "")
    last_err = ""
    try:
        import win32clipboard

        html_fmt = win32clipboard.RegisterClipboardFormat("HTML Format")
        for attempt in range(3):
            opened = False
            try:
                win32clipboard.OpenClipboard()
                opened = True
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(html_fmt, cf_bytes + b"\x00")
                win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT, plain)
                return True, ""
            except Exception as exc:
                last_err = str(exc)
                if attempt < 2:
                    time.sleep(0.05)
            finally:
                if opened:
                    try:
                        win32clipboard.CloseClipboard()
                    except Exception:
                        pass
    except Exception as exc:
        last_err = str(exc)

    if tk_widget is not None:
        try:
            tk_widget.clipboard_clear()
            tk_widget.clipboard_append(plain)
        except Exception:
            pass
    return False, last_err


def _adapt_color_for_white_bg(color_str, tk_widget=None):
    """Verilen rengi beyaz Word sayfasında okunaklı hale getirir; renkli tonları koruyarak koyulaştırır."""
    raw = str(color_str or "").strip()
    if not raw:
        return ""
    r = g = b = None
    if raw.startswith("#"):
        h = raw.lstrip("#")
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) == 6:
            try:
                r = int(h[0:2], 16)
                g = int(h[2:4], 16)
                b = int(h[4:6], 16)
            except ValueError:
                r = g = b = None
    if r is None and tk_widget is not None:
        try:
            r16, g16, b16 = tk_widget.winfo_rgb(raw)
            r, g, b = r16 >> 8, g16 >> 8, b16 >> 8
        except Exception:
            return ""
    if r is None:
        return ""

    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum <= 145:
        return f"#{r:02X}{g:02X}{b:02X}"

    hue, sat, val = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    if sat < 0.12 and lum > 175:
        return "#1F2328"

    factor = 135.0 / max(lum, 1.0)
    new_val = max(0.08, min(1.0, val * factor))
    new_sat = min(1.0, sat * 1.15) if sat >= 0.12 else sat
    nr, ng, nb = colorsys.hsv_to_rgb(hue, new_sat, new_val)
    return f"#{int(round(nr * 255)):02X}{int(round(ng * 255)):02X}{int(round(nb * 255)):02X}"


def _local_path_to_file_uri(path_str):
    """Yerel dosya yolunu Word'ün gömebileceği geçerli bir file:/// URI'sine dönüştürür."""
    raw = str(path_str or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://", "file:///")):
        return raw
    try:
        return Path(os.path.abspath(raw)).as_uri()
    except Exception:
        return raw


def _render_python_runs_html(tb, start_idx, end_idx, font_size):
    """Tkinter Text içindeki Python kod aralığını Light+ inline span HTML ve düz metne çevirir."""
    active_tags = set(tb.tag_names(start_idx))
    dumped = tb.dump(start_idx, end_idx, text=True, tag=True)
    html_parts = []
    plain_parts = []

    def _color_for_tags(tag_set):
        for tag_name in PY_LIGHT_TAG_COLORS:
            if tag_name in tag_set:
                return PY_LIGHT_TAG_COLORS[tag_name]
        return "#1F2328"

    for kind, val, _pos in dumped:
        if kind == "tagon":
            active_tags.add(val)
        elif kind == "tagoff":
            active_tags.discard(val)
        elif kind == "text" and val:
            plain_parts.append(val)
            escaped = html.escape(val, quote=False)
            col = _color_for_tags(active_tags)
            is_comment = "py_comment" in active_tags
            extra = "font-style:italic;" if is_comment else ""
            if col != "#1F2328" or extra:
                inner_e = f"<i>{escaped}</i>" if is_comment else escaped
                html_parts.append(
                    f'<span style="color:{col};{extra}"><font face="Consolas" color="{col}">{inner_e}</font></span>'
                )
            else:
                html_parts.append(escaped)

    return "".join(html_parts), "".join(plain_parts)


def build_python_selection_rich_html(text_widget, font_size=13, use_selection=True):
    """Python editöründeki seçili kodu (yoksa tüm dosyayı) beyaz sayfa Light+ uyumlu HTML'e çevirir."""
    tb = getattr(text_widget, "_textbox", text_widget)
    is_partial = False
    start_idx = "1.0"
    end_idx = "end-1c"
    if use_selection:
        try:
            s_idx = tb.index("sel.first")
            e_idx = tb.index("sel.last")
            if tb.compare(s_idx, "<", e_idx):
                start_idx, end_idx = s_idx, e_idx
                is_partial = True
        except tk.TclError:
            pass

    start_line = int(str(tb.index(start_idx)).split(".")[0])
    end_line = int(str(tb.index(end_idx)).split(".")[0])
    has_any_py_tag = any(
        tb.tag_nextrange(t, f"{start_line}.0", f"{end_line}.end")
        for t in PY_LIGHT_TAG_COLORS
    )
    if not has_any_py_tag and str(tb.get(start_idx, end_idx)).strip():
        setup_python_syntax_tags(tb)
        highlight_python_syntax_range(tb, start_line, end_line, highlight_context_vars=False)

    inner_html, plain_text = _render_python_runs_html(tb, start_idx, end_idx, font_size)
    sz = max(8, min(24, int(font_size or 13)))
    frag = (
        f'<table width="100%" cellspacing="0" cellpadding="0" '
        f'style="border-collapse:collapse;margin:4px 0;background-color:#F6F8FA;border:1px solid #D0D7DE;">'
        f'<tr><td bgcolor="#F6F8FA" style="background-color:#F6F8FA;border:1px solid #D0D7DE;padding:10px 12px;">'
        f'<pre style="font-family:Consolas,\'Courier New\',monospace;font-size:{sz}pt;'
        f'line-height:1.45;color:#1F2328;margin:0;white-space:pre-wrap;">{inner_html}</pre>'
        f"</td></tr></table>"
    )
    return frag, plain_text, is_partial


def _render_table_meta_to_light_html(meta, base_size=12):
    """_md_export_meta içindeki tablo sözlüğünü Word uyumlu açık tema HTML tablosuna çevirir."""
    header = list(meta.get("header") or [])
    rows = list(meta.get("rows") or [])
    col_cnt = max([len(header)] + [len(r) for r in rows] + [1])
    sz = max(9, min(22, int(base_size or 12)))

    def _clean(txt):
        return re.sub(r"[`*]", "", str(txt or "")).strip()

    th_html = "".join(
        f'<th style="background-color:#1F4E79;color:#FFFFFF;font-weight:bold;'
        f'border:1px solid #CBD5E1;padding:6px 10px;text-align:left;">'
        f'{html.escape(_clean(header[i] if i < len(header) else ""))}</th>'
        for i in range(col_cnt)
    )
    tr_list = []
    plain_lines = ["\t".join(_clean(header[i] if i < len(header) else "") for i in range(col_cnt))]
    for r_idx, row in enumerate(rows):
        row_bg = "#FFFFFF" if r_idx % 2 == 0 else "#F5F7FA"
        cells_clean = [_clean(row[i] if i < len(row) else "") for i in range(col_cnt)]
        plain_lines.append("\t".join(cells_clean))
        tds = "".join(
            f'<td style="background-color:{row_bg};color:#1F2328;'
            f'border:1px solid #CBD5E1;padding:5px 10px;text-align:left;">'
            f'{html.escape(val)}</td>'
            for val in cells_clean
        )
        tr_list.append(f"<tr>{tds}</tr>")

    table_html = (
        f'<table style="border-collapse:collapse;margin:8px 0;'
        f'font-family:\'Segoe UI\',Calibri,Arial,sans-serif;font-size:{sz}pt;color:#1F2328;">'
        f"<thead><tr>{th_html}</tr></thead><tbody>{''.join(tr_list)}</tbody></table>"
    )
    return table_html, "\n".join(plain_lines) + "\n"


def _render_gallery_meta_to_light_html(meta, base_size=12):
    """_md_export_meta içindeki yan yana görsel satırını Word uyumlu HTML tablosuna çevirir."""
    cells = list(meta.get("cells") or [])
    if not cells:
        return "", ""
    sz = max(9, min(22, int(base_size or 12)))
    tds = []
    plain_caps = []
    for src_path, caption, req_w in cells:
        uri = _local_path_to_file_uri(src_path)
        alt_esc = html.escape(str(caption or os.path.basename(str(src_path)) or "Görsel"))
        w_attr = f' width="{int(req_w)}"' if req_w else ""
        cap_html = (
            f'<div style="margin-top:4px;font-weight:bold;color:#1F2328;font-size:{sz}pt;">{html.escape(caption)}</div>'
            if caption else ""
        )
        img_tag = f'<img src="{html.escape(uri)}" alt="{alt_esc}"{w_attr} style="max-width:100%;height:auto;">' if uri else f"[{alt_esc}]"
        tds.append(
            f'<td style="border:1px solid #E2E8F0;background-color:#FFFFFF;padding:8px;text-align:center;vertical-align:top;">'
            f"{img_tag}{cap_html}</td>"
        )
        plain_caps.append(f"[{caption or os.path.basename(str(src_path))}]")

    gal_html = (
        '<table style="border-collapse:collapse;margin:8px 0;">'
        f"<tr>{''.join(tds)}</tr></table>"
    )
    return gal_html, " | ".join(plain_caps) + "\n"


def _format_md_span_html(tb, raw_text, tags, base_size):
    """Tek bir Markdown metin parçasını aktif Tkinter etiketlerine göre açık sayfa HTML span'ına çevirir."""
    if "md_quote_bar" in tags:
        return ""
    esc = html.escape(raw_text, quote=False)
    styles = []
    fg_color = ""
    is_bold = False
    is_italic = False
    is_underline = False
    is_strike = False
    link_meta = getattr(tb, "_md_link_meta", {}) or {}
    href = ""

    if "md_code_inline" in tags:
        ms = max(8, int(base_size) - 1)
        return (
            f'<code style="font-family:Consolas,\'Courier New\',monospace;font-size:{ms}pt;'
            f'background-color:#F1F5F9;color:#9A3412;padding:1px 4px;border-radius:3px;">'
            f'<font face="Consolas" color="#9A3412">{esc}</font></code>'
        )

    for tag in tags:
        if tag in PY_LIGHT_TAG_COLORS:
            fg_color = PY_LIGHT_TAG_COLORS[tag]
            styles.append(f"color:{fg_color}")
            if tag == "py_comment":
                is_italic = True
                styles.append("font-style:italic")
            break
    else:
        for tag in tags:
            if tag.startswith("md_lnk_") and tag in link_meta:
                href = str(link_meta[tag] or "")
                break
        if "md_bold_italic" in tags:
            is_bold = True
            is_italic = True
            styles.extend(["font-weight:bold", "font-style:italic"])
        elif "md_bold" in tags:
            is_bold = True
            styles.append("font-weight:bold")
        elif "md_italic" in tags:
            is_italic = True
            styles.append("font-style:italic")
        if "md_strike" in tags:
            is_strike = True
            fg_color = "#64748B"
            styles.extend(["text-decoration:line-through", "color:#64748B"])
        elif "md_underline" in tags:
            is_underline = True
            styles.append("text-decoration:underline")
        if "md_check_done" in tags:
            is_bold = True
            fg_color = "#2E7D32"
            styles.extend(["font-weight:bold", "color:#2E7D32"])
        elif "md_check_todo" in tags:
            is_bold = True
            fg_color = "#64748B"
            styles.extend(["font-weight:bold", "color:#64748B"])

        for tag in tags:
            if tag.startswith("md_dyn_"):
                try:
                    raw_fg = str(tb.tag_cget(tag, "foreground") or "").strip()
                    adapted_fg = _adapt_color_for_white_bg(raw_fg, tb)
                    if adapted_fg:
                        fg_color = adapted_fg
                        styles.append(f"color:{adapted_fg}")
                    fspec = str(tb.tag_cget(tag, "font") or "").strip()
                    m_sz = re.search(r"(\d+)", fspec)
                    if m_sz:
                        styles.append(f"font-size:{m_sz.group(1)}pt")
                except tk.TclError:
                    pass

    if "md_sub" in tags:
        return f"<sub>{esc}</sub>"
    if "md_sup" in tags or "md_footnote_ref" in tags:
        if href and href.startswith(("http://", "https://")):
            return f'<sup><a href="{html.escape(href)}" style="color:#0969DA;text-decoration:none;"><font color="#0969DA">{esc}</font></a></sup>'
        return f"<sup>{esc}</sup>"

    inner = esc
    if fg_color:
        inner = f'<font color="{fg_color}">{inner}</font>'
    if is_bold:
        inner = f"<b>{inner}</b>"
    if is_italic:
        inner = f"<i>{inner}</i>"
    if is_underline:
        inner = f"<u>{inner}</u>"
    if is_strike:
        inner = f"<s>{inner}</s>"

    styled = f'<span style="{";".join(styles)};">{inner}</span>' if styles else inner
    if href and href.startswith(("http://", "https://")):
        return f'<a href="{html.escape(href)}" style="color:#0969DA;text-decoration:underline;"><font color="#0969DA">{styled}</font></a>'
    return styled


def _wrap_md_line_block(tb, line_tags, inner_html, plain_line, base_size):
    """Tek bir Markdown satırının blok düzeyindeki HTML etiketini (<h1..6>, <blockquote>, <hr>, <p>) üretir."""
    bs = max(9, int(base_size or 12))
    for lvl in range(1, 7):
        if f"md_h{lvl}" in line_tags:
            h_sz = max(bs, bs + {1: 7, 2: 4, 3: 2, 4: 1, 5: 0, 6: 0}[lvl])
            col = MD_LIGHT_HEADING_COLORS[lvl]
            border = "border-bottom:1px solid #CBD5E1;padding-bottom:3px;" if lvl <= 2 else ""
            body = inner_html or "&nbsp;"
            return (
                f'<h{lvl} style="font-family:\'Segoe UI\',Calibri,Arial,sans-serif;'
                f'font-size:{h_sz}pt;color:{col};font-weight:bold;margin:10px 0 4px 0;{border}">'
                f'<font face="Segoe UI" color="{col}"><b>{body}</b></font></h{lvl}>'
            )

    if "md_hr" in line_tags:
        return '<hr style="border:none;border-top:1px solid #CBD5E1;margin:10px 0;">'

    alert_meta = getattr(tb, "_md_alert_meta", {}) or {}
    for tag in line_tags:
        if tag.startswith("md_alert_") and tag in alert_meta:
            kind = alert_meta[tag]
            _, bg_c, border_c, fg_c = MD_LIGHT_ALERT_STYLES.get(
                kind, (kind, "#EEF5FC", "#1D6FD8", "#0F3D75")
            )
            return (
                f'<table width="100%" cellspacing="0" cellpadding="0" '
                f'style="border-collapse:collapse;margin:6px 0;background-color:{bg_c};">'
                f'<tr><td bgcolor="{bg_c}" style="background-color:{bg_c};border-left:4px solid {border_c};'
                f'color:{fg_c};padding:6px 10px;font-weight:bold;'
                f'font-family:\'Segoe UI\',Calibri,Arial,sans-serif;font-size:{bs}pt;">'
                f'<font color="{fg_c}"><b>{inner_html}</b></font></td></tr></table>'
            )

    if "md_quote" in line_tags or "md_quote_bar" in line_tags:
        body = inner_html or "&nbsp;"
        return (
            f'<table width="100%" cellspacing="0" cellpadding="0" '
            f'style="border-collapse:collapse;margin:3px 0;background-color:#F8FAFC;">'
            f'<tr><td bgcolor="#F8FAFC" style="background-color:#F8FAFC;border-left:4px solid #1D6FD8;'
            f'color:#334155;font-style:italic;padding:5px 10px;'
            f'font-family:\'Segoe UI\',Calibri,Arial,sans-serif;font-size:{bs}pt;">'
            f'<font color="#334155"><i>{body}</i></font></td></tr></table>'
        )

    if "md_list_sub" in line_tags:
        return f'<p style="margin:2px 0 2px 28px;color:#1F2328;font-size:{bs}pt;">{inner_html}</p>'
    if "md_list" in line_tags:
        return f'<p style="margin:2px 0 2px 14px;color:#1F2328;font-size:{bs}pt;">{inner_html}</p>'
    if "md_footnote_def" in line_tags:
        fs = max(8, bs - 1)
        return f'<p style="margin:2px 0 2px 12px;color:#475569;font-size:{fs}pt;">{inner_html}</p>'
    if not plain_line:
        return '<p style="margin:4px 0;">&nbsp;</p>'
    return f'<p style="margin:3px 0;color:#1F2328;font-size:{bs}pt;">{inner_html}</p>'


def build_markdown_preview_rich_html(text_widget, base_size=12, use_selection=True):
    """Biçimli Markdown görünümündeki seçimi (yoksa tüm belgeyi) Word uyumlu açık sayfa HTML'e çevirir."""
    tb = getattr(text_widget, "_textbox", text_widget)
    bs = max(9, min(22, int(base_size or 12)))
    is_partial = False
    start_idx = "1.0"
    end_idx = "end-1c"
    if use_selection:
        try:
            s_idx = tb.index("sel.first")
            e_idx = tb.index("sel.last")
            if tb.compare(s_idx, "<", e_idx):
                start_idx, end_idx = s_idx, e_idx
                is_partial = True
        except tk.TclError:
            pass

    active_tags = set(tb.tag_names(start_idx))
    dumped = tb.dump(start_idx, end_idx, text=True, tag=True, window=True, image=True)
    img_meta = getattr(tb, "_md_image_meta", {}) or {}

    blocks = []
    plain_chunks = []
    line_runs = []
    line_plain = []
    line_tags = set()
    code_buf_html = []
    code_hdr_pending = ""

    def _flush_code_block():
        nonlocal code_hdr_pending
        if not code_buf_html and not code_hdr_pending:
            return
        ms = max(8, bs - 1)
        hdr_row = (
            f'<tr><td bgcolor="#E2E8F0" style="background-color:#E2E8F0;color:#0F172A;'
            f'font-family:Consolas,monospace;font-size:{max(8, ms - 1)}pt;font-weight:bold;'
            f'padding:4px 10px;border:1px solid #CBD5E1;">'
            f'<font color="#0F172A"><b>{html.escape(code_hdr_pending.strip())}</b></font></td></tr>'
            if code_hdr_pending else ""
        )
        code_body = "\n".join(code_buf_html)
        blocks.append(
            f'<table width="100%" cellspacing="0" cellpadding="0" '
            f'style="border-collapse:collapse;margin:6px 0;background-color:#F6F8FA;">'
            f'{hdr_row}<tr><td bgcolor="#F6F8FA" style="background-color:#F6F8FA;'
            f'border:1px solid #CBD5E1;padding:8px 10px;">'
            f'<pre style="font-family:Consolas,\'Courier New\',monospace;font-size:{ms}pt;'
            f'line-height:1.4;color:#1F2328;margin:0;white-space:pre-wrap;">{code_body}</pre>'
            f"</td></tr></table>"
        )
        code_buf_html.clear()
        code_hdr_pending = ""

    def _flush_current_line():
        nonlocal code_hdr_pending
        inner_html = "".join(line_runs)
        plain_str = "".join(line_plain)
        cur_tags = set(line_tags)
        line_runs.clear()
        line_plain.clear()
        line_tags.clear()

        if "md_code_hdr" in cur_tags:
            _flush_code_block()
            code_hdr_pending = plain_str
            return
        if "md_code_block" in cur_tags:
            code_buf_html.append(inner_html)
            return
        _flush_code_block()
        blocks.append(_wrap_md_line_block(tb, cur_tags, inner_html, plain_str, bs))

    for kind, val, _pos in dumped:
        if kind == "tagon":
            active_tags.add(val)
        elif kind == "tagoff":
            active_tags.discard(val)
        elif kind == "window":
            _flush_code_block()
            try:
                widget = tb.nametowidget(val)
                meta = getattr(widget, "_md_export_meta", None)
            except Exception:
                meta = None
            if isinstance(meta, dict):
                mk = meta.get("kind")
                if mk == "table":
                    t_html, t_plain = _render_table_meta_to_light_html(meta, base_size=bs)
                    blocks.append(t_html)
                    plain_chunks.append(t_plain)
                elif mk == "image_gallery":
                    g_html, g_plain = _render_gallery_meta_to_light_html(meta, base_size=bs)
                    if g_html:
                        blocks.append(g_html)
                        plain_chunks.append(g_plain)
                elif mk == "badge":
                    b_txt = str(meta.get("text") or "").strip()
                    b_bg = str(meta.get("bg") or "#1F538D")
                    b_fg = str(meta.get("fg") or "#FFFFFF")
                    line_runs.append(
                        f'<span style="background-color:{b_bg};color:{b_fg};padding:1px 6px;'
                        f'border-radius:3px;font-size:9pt;font-weight:bold;">{html.escape(b_txt)}</span>'
                    )
                    line_plain.append(f"[{b_txt}]")
                    plain_chunks.append(f"[{b_txt}]")
        elif kind == "image":
            meta_im = img_meta.get(str(val))
            if isinstance(meta_im, dict) and meta_im.get("kind") == "emoji":
                ch = str(meta_im.get("char") or "")
                if ch:
                    line_tags.update(active_tags)
                    line_runs.append(_format_md_span_html(tb, ch, active_tags, bs))
                    line_plain.append(ch)
                    plain_chunks.append(ch)
            elif isinstance(meta_im, dict) and meta_im.get("path"):
                uri = _local_path_to_file_uri(meta_im["path"])
                alt_s = html.escape(str(meta_im.get("alt") or "Görsel"))
                _flush_code_block()
                blocks.append(f'<p style="margin:6px 0;"><img src="{html.escape(uri)}" alt="{alt_s}" style="max-width:100%;height:auto;"></p>')
                plain_chunks.append(f"[{alt_s}]")
        elif kind == "text" and val:
            plain_chunks.append(val)
            segments = val.split("\n")
            for seg_idx, seg in enumerate(segments):
                if seg:
                    line_tags.update(active_tags)
                    line_runs.append(_format_md_span_html(tb, seg, active_tags, bs))
                    line_plain.append(seg)
                elif "md_code_block" in active_tags and not line_runs:
                    line_tags.add("md_code_block")
                if seg_idx < len(segments) - 1:
                    _flush_current_line()

    if line_runs or line_plain:
        _flush_current_line()
    _flush_code_block()

    wrapper = (
        f'<div style="font-family:\'Segoe UI\',Calibri,Arial,sans-serif;font-size:{bs}pt;'
        f'line-height:1.5;color:#1F2328;background-color:#FFFFFF;">'
        + "".join(blocks)
        + "</div>"
    )
    return wrapper, "".join(plain_chunks), is_partial
