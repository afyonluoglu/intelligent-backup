"""Markdown Editör Faz 4: Tablo hizalama, numaralı liste sıralama, otomatik TOC, şablonlar, belge istatistikleri ve HTML dışa aktarım."""

from datetime import datetime
import html
import re
from ib_core.ib_md_constants import ALERT_STYLES, EMOJI_MAP, _slugify
from ib_ui.viewers.ib_md_html_helpers import (
    collect_html_p_block,
    github_slugify,
    merge_multiline_html_lines,
    resolve_relative_img_uri,
    sanitize_html_fragment_for_export,
)

_TABLE_SEP_CELL_RE = re.compile(r"^:?-{2,}:?$")
_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_ORDERED_ITEM_RE = re.compile(r"^([ \t]*)(\d+)([.)])([ \t]+)(.*)$")
_TASK_ITEM_RE = re.compile(r"^[ \t]*[-*+][ \t]+\[([ xX])\][ \t]+")
_MD_URL_PART = r"(?:[^()\n]|\([^()\n]*\))+"
_IMAGE_RE = re.compile(rf"!\[([^\]]*)\]\(({_MD_URL_PART})\)")
_ALERT_HDR_RE = re.compile(r"^[ \t]*>[ \t]*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*(.*)$", re.I)

MD_TEMPLATE_LABELS = (
    ("meeting", "🗓️ Toplantı Notu"),
    ("technical", "📐 Teknik Doküman"),
    ("changelog", "📝 Değişiklik Günlüğü (Changelog)"),
    ("checklist", "☑️ Yapılacaklar Listesi"),
)


def _split_table_cells(line):
    """Tek bir Markdown tablo satırını hücre metinleri listesine böler."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def _is_table_separator_line(line):
    """Satırın geçerli bir Markdown tablo ayırıcı satırı (| --- | :---: |) olup olmadığını döndürür."""
    if "|" not in line:
        return False
    cells = _split_table_cells(line)
    return bool(cells) and all(bool(_TABLE_SEP_CELL_RE.match(c.replace(" ", ""))) for c in cells)


def _format_table_block(table_lines):
    """Bir Markdown tablo bloğundaki tüm sütunları maksimum hücre genişliğine göre hizalar."""
    parsed = [_split_table_cells(ln) for ln in table_lines]
    col_cnt = max(len(r) for r in parsed)
    for r in parsed:
        while len(r) < col_cnt:
            r.append("")

    sep_cells = parsed[1]
    widths = [3] * col_cnt
    for row_idx, row in enumerate(parsed):
        if row_idx == 1:
            continue
        for c_idx, cell in enumerate(row):
            widths[c_idx] = max(widths[c_idx], len(cell))

    out = []
    for row_idx, row in enumerate(parsed):
        if row_idx == 1:
            div_parts = []
            for c_idx in range(col_cnt):
                tok = sep_cells[c_idx].replace(" ", "")
                w = widths[c_idx]
                left_c = tok.startswith(":")
                right_c = tok.endswith(":")
                if left_c and right_c:
                    div_parts.append(":" + "-" * max(1, w - 2) + ":")
                elif left_c:
                    div_parts.append(":" + "-" * max(2, w - 1))
                elif right_c:
                    div_parts.append("-" * max(2, w - 1) + ":")
                else:
                    div_parts.append("-" * w)
            out.append("| " + " | ".join(div_parts) + " |")
        else:
            cells_fmt = [row[c_idx].ljust(widths[c_idx]) for c_idx in range(col_cnt)]
            out.append("| " + " | ".join(cells_fmt) + " |")
    return out


def align_markdown_tables(text):
    """Metindeki tüm Markdown tablolarını (kod bloklarını atlayarak) sütun genişliğine göre hizalar; (metin, tablo_sayısı) döndürür."""
    lines = (text or "").split("\n")
    result = []
    table_count = 0
    in_fence = False
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            result.append(ln)
            i += 1
            continue
        if not in_fence and "|" in ln and (i + 1 < n) and _is_table_separator_line(lines[i + 1]):
            block = [ln, lines[i + 1]]
            j = i + 2
            while j < n and "|" in lines[j] and lines[j].strip() and not lines[j].strip().startswith("```"):
                block.append(lines[j])
                j += 1
            result.extend(_format_table_block(block))
            table_count += 1
            i = j
            continue
        result.append(ln)
        i += 1

    return "\n".join(result), table_count


def renumber_ordered_lists(text):
    """Metindeki numaralı listeleri girinti düzeyine göre 1., 2., 3. şeklinde yeniden sıralar; (metin, değişen_satır) döndürür."""
    lines = (text or "").split("\n")
    out = []
    counters = {}
    in_fence = False
    changed = 0

    for ln in lines:
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            counters.clear()
            out.append(ln)
            continue
        if in_fence:
            out.append(ln)
            continue
        m = _ORDERED_ITEM_RE.match(ln)
        if m:
            indent, old_num, delim, sp, body = m.groups()
            indent_len = len(indent.replace("\t", "  "))
            for k in list(counters.keys()):
                if k > indent_len:
                    del counters[k]
            next_num = counters.get(indent_len, 0) + 1
            counters[indent_len] = next_num
            new_ln = f"{indent}{next_num}{delim}{sp}{body}"
            if new_ln != ln:
                changed += 1
            out.append(new_ln)
        else:
            if not ln.strip() or _HEADING_RE.match(ln):
                counters.clear()
            out.append(ln)

    return "\n".join(out), changed


def generate_markdown_toc(text):
    """Belgedeki #..###### başlıklarından çakışmasız anchor bağlantılı Markdown İçindekiler (TOC) bloğu üretir."""
    headings = []
    in_fence = False
    for ln in (text or "").split("\n"):
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _HEADING_RE.match(ln)
        if m:
            lvl = len(m.group(1))
            title = m.group(2).strip()
            if title.lower() == "içindekiler":
                continue
            headings.append((lvl, title))

    if not headings:
        return ""
    min_lvl = min(lvl for lvl, _ in headings)
    slug_counts = {}
    toc_lines = ["## İçindekiler", ""]
    for lvl, title in headings:
        base_slug = _slugify(title) or "bolum"
        cnt = slug_counts.get(base_slug, 0)
        slug_counts[base_slug] = cnt + 1
        anchor = base_slug if cnt == 0 else f"{base_slug}-{cnt}"
        indent = "  " * (lvl - min_lvl)
        toc_lines.append(f"{indent}- [{title}](#{anchor})")
    return "\n".join(toc_lines) + "\n"


def get_markdown_template(template_key):
    """Seçilen hazır belge şablonu (meeting, technical, changelog, checklist) için güncel tarihli Markdown metni döndürür."""
    today = datetime.now().strftime("%Y-%m-%d")
    templates = {
        "meeting": (
            f"# Toplantı Notu — {today}\n\n"
            "## Katılımcılar\n- İsim 1\n- İsim 2\n\n"
            "## Gündem\n1. Konu başlığı\n2. Değerlendirme\n\n"
            "## Alınan Kararlar\n> [!IMPORTANT]\n> Önemli karar özeti buraya yazılır.\n\n"
            "## Aksiyonlar\n- [ ] Sorumlu: Görev 1\n- [ ] Sorumlu: Görev 2\n"
        ),
        "technical": (
            f"# Teknik Doküman\n\n> [!NOTE]\n> Son güncelleme: {today}\n\n"
            "## 1. Amaç ve Kapsam\nBu doküman bileşenin çalışma mantığını ve kullanım adımlarını açıklar.\n\n"
            "## 2. Yapılandırma / Parametreler\n| Parametre | Tip | Varsayılan | Açıklama |\n"
            "| :--- | :--- | :--- | :--- |\n| `ornek` | `str` | `\"\"` | Açıklama |\n\n"
            "## 3. Kullanım Örneği\n```python\n# Örnek kullanım\n```\n"
        ),
        "changelog": (
            f"# Değişiklik Günlüğü (Changelog)\n\n## [v1.0.0] — {today}\n\n"
            "### Eklenenler\n- Yeni özellik açıklaması\n\n"
            "### Değiştirilenler\n- İyileştirme açıklaması\n\n"
            "### Düzeltilenler\n- Hata düzeltme açıklaması\n"
        ),
        "checklist": (
            f"# Yapılacaklar Listesi — {today}\n\n"
            "## Yüksek Öncelik\n- [ ] Kritik görev 1\n- [ ] Kritik görev 2\n\n"
            "## Devam Edenler\n- [ ] İncelenecek madde\n\n"
            "## Tamamlananlar\n- [x] İlk hazırlık tamamlandı\n"
        ),
    }
    return templates.get((template_key or "").strip().lower(), "")


def compute_markdown_stats(text):
    """Markdown belgesinin kelime, karakter, satır, başlık, tablo, görsel, kod bloğu, görev ve okuma süresi istatistiklerini hesaplar."""
    src = text or ""
    lines = src.split("\n") if src else []
    words = len(src.split())
    chars = len(src)
    chars_no_spaces = len(re.sub(r"\s+", "", src))

    headings = 0
    tables = 0
    images = 0
    code_blocks = 0
    tasks_done = 0
    tasks_todo = 0
    in_fence = False
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        if ln.strip().startswith("```"):
            if not in_fence:
                code_blocks += 1
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue

        if _HEADING_RE.match(ln):
            headings += 1
        elif "|" in ln and (i + 1 < n) and _is_table_separator_line(lines[i + 1]):
            tables += 1
            i += 2
            while i < n and "|" in lines[i] and lines[i].strip() and not lines[i].strip().startswith("```"):
                i += 1
            continue

        m_task = _TASK_ITEM_RE.match(ln)
        if m_task:
            if m_task.group(1).lower() == "x":
                tasks_done += 1
            else:
                tasks_todo += 1

        for m_img in _IMAGE_RE.finditer(ln):
            if "img.shields.io/badge/" not in m_img.group(2):
                images += 1
        i += 1

    tasks_total = tasks_done + tasks_todo
    reading_minutes = max(1, round(words / 200.0)) if words > 0 else 0
    return {
        "words": words,
        "chars": chars,
        "chars_no_spaces": chars_no_spaces,
        "lines": len(lines),
        "headings": headings,
        "tables": tables,
        "images": images,
        "code_blocks": code_blocks,
        "tasks_done": tasks_done,
        "tasks_todo": tasks_todo,
        "tasks_total": tasks_total,
        "reading_minutes": reading_minutes,
    }


def _render_inline_html(text, base_dir=""):
    """Tek bir Markdown satırındaki satır içi biçimleri güvenli kaçışla HTML parçasına dönüştürür."""
    raw = text or ""
    protected = []

    def _stash_protected(val):
        protected.append(val)
        return f"\x00MDPH{len(protected) - 1}\x00"

    # Satır içi <code> ve izinli güvenli HTML etiketlerini (* / _ işleminden önce) koru
    raw = re.sub(r"`([^`]+)`", lambda m: _stash_protected(f"<code>{html.escape(m.group(1), quote=False)}</code>"), raw)
    raw = re.sub(
        r"<(code|kbd)>(.*?)</\1>",
        lambda m: _stash_protected(f"<{m.group(1).lower()}>{html.escape(m.group(2), quote=False)}</{m.group(1).lower()}>"),
        raw,
        flags=re.I | re.S,
    )
    raw = re.sub(
        r"<span\s+style=([\"'])(color\s*:\s*#[0-9a-fA-F]{3,6}|color\s*:\s*[a-zA-Z]+)\1\s*>(.*?)</span>",
        lambda m: _stash_protected(f'<span style="{m.group(2)}">{html.escape(m.group(3), quote=False)}</span>'),
        raw,
        flags=re.I | re.S,
    )
    raw = re.sub(
        r"<a\s+[^>]*>.*?</a>|<img\s+[^>]+/?>",
        lambda m: _stash_protected(sanitize_html_fragment_for_export(m.group(0), base_dir=base_dir)),
        raw,
        flags=re.I | re.S,
    )

    escaped = html.escape(raw, quote=False)
    for sc, glyph in EMOJI_MAP.items():
        if sc in escaped:
            escaped = escaped.replace(sc, glyph)
    # İzinli güvenli HTML biçim etiketlerini ve satır sonlarını geri aç
    escaped = re.sub(r"&lt;(/?(?:u|sub|sup|b|strong|i|em|del|s))&gt;", r"<\1>", escaped, flags=re.I)
    escaped = re.sub(r"&lt;br\s*/?&gt;", "<br>", escaped, flags=re.I)

    def _md_img_repl(match):
        alt_t = html.escape(match.group(1), quote=True)
        src_t = match.group(2).strip()
        if base_dir:
            src_t = resolve_relative_img_uri(src_t, base_dir)
        return _stash_protected(f'<img alt="{alt_t}" src="{html.escape(src_t, quote=True)}" style="max-width:100%;height:auto;">')

    escaped = re.sub(rf"!\[([^\]]*)\]\(({_MD_URL_PART})\)", _md_img_repl, escaped)
    escaped = re.sub(
        rf"\[([^\]]+)\]\(({_MD_URL_PART})\)",
        lambda m: _stash_protected(sanitize_html_fragment_for_export(f'<a href="{m.group(2)}">{m.group(1)}</a>', base_dir=base_dir)),
        escaped,
    )
    escaped = re.sub(r"\[\^([^\]]+)\]", r'<sup><a href="#fn-\1">[\1]</a></sup>', escaped)
    escaped = re.sub(r"(?<!\*)\*\*\*(?!\s)((?:(?!\*\*\*|<|>)[^\n])+)(?<!\s)\*\*\*(?!\*)", r"<strong><em>\1</em></strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*\*(?!\s)((?:(?!\*\*|<|>)[^\n])+)(?<!\s)\*\*(?!\*)", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"~~([^~\n<>]+)~~", r"<del>\1</del>", escaped)
    escaped = re.sub(
        r"(?<!\*)(?<!\w)\*(?!\s)(?!\.[a-zA-Z0-9])(?=[^*\n<>]*\w)([^*\n<>]+)(?<!\s)\*(?!\*)",
        r"<em>\1</em>",
        escaped,
    )
    for idx in range(len(protected) - 1, -1, -1):
        escaped = escaped.replace(f"\x00MDPH{idx}\x00", protected[idx])
    return escaped


def convert_markdown_to_html(md_text, title="Markdown Belgesi", base_dir=""):
    """Markdown metnini harici kütüphane kullanmadan kendi içinde CSS stilli, tek dosya HTML5 belgesine dönüştürür."""
    lines = (md_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    footnotes = []
    body_lines = []
    fn_re = re.compile(r"^\[\^([^\]]+)\]:\s*(.+)$")
    for ln in lines:
        m_fn = fn_re.match(ln.strip())
        if m_fn:
            footnotes.append((m_fn.group(1).strip(), m_fn.group(2).strip()))
        else:
            body_lines.append(ln)
    body_lines = merge_multiline_html_lines(body_lines)

    parts = []
    slug_counts = {}
    i = 0
    n = len(body_lines)

    while i < n:
        ln = body_lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue

        if s.startswith("```"):
            lang = html.escape(s[3:].strip())
            code_buf = []
            i += 1
            while i < n and not body_lines[i].strip().startswith("```"):
                code_buf.append(html.escape(body_lines[i]))
                i += 1
            i += 1
            cls_attr = f' class="lang-{lang}"' if lang else ""
            parts.append(f"<pre><code{cls_attr}>" + "\n".join(code_buf) + "</code></pre>")
            continue

        s_low = s.lower()
        if s_low.startswith("<table"):
            t_buf = [ln]
            i += 1
            while i < n and "</table>" not in body_lines[i].lower():
                t_buf.append(body_lines[i])
                i += 1
            if i < n:
                t_buf.append(body_lines[i])
                i += 1
            parts.append(sanitize_html_fragment_for_export("\n".join(t_buf), base_dir=base_dir))
            continue

        if re.match(r"^<(?:div|figure|details)\b", s, re.I) or s_low in ("</div>", "</figure>", "</details>"):
            parts.append(sanitize_html_fragment_for_export(s, base_dir=base_dir))
            i += 1
            continue

        if re.match(r"^<summary\b", s, re.I) or re.match(r"^<br\s*/?>$", s, re.I):
            parts.append(sanitize_html_fragment_for_export(s, base_dir=base_dir))
            i += 1
            continue

        if re.match(r"^<p(?:\s+[^>]*)?>", s, re.I):
            p_inner, p_align, next_i = collect_html_p_block(body_lines, i)
            p_open = f'<p align="{p_align}">' if p_align else "<p>"
            p_html_inner = p_inner.replace("\n", "<br>")
            parts.append(sanitize_html_fragment_for_export(f"{p_open}{p_html_inner}</p>", base_dir=base_dir))
            i = next_i
            continue

        if re.match(r"^<img\s+[^>]+/?>\s*$", s, re.I):
            parts.append(sanitize_html_fragment_for_export(s, base_dir=base_dir))
            i += 1
            continue

        m_h = _HEADING_RE.match(ln)
        if m_h:
            lvl = len(m_h.group(1))
            raw_t = m_h.group(2).strip()
            base_slug = _slugify(raw_t) or "bolum"
            cnt = slug_counts.get(base_slug, 0)
            slug_counts[base_slug] = cnt + 1
            anchor = base_slug if cnt == 0 else f"{base_slug}-{cnt}"
            gh_slug = github_slugify(raw_t)
            extra_anchor = f'<a id="{html.escape(gh_slug, quote=True)}"></a>' if (gh_slug and gh_slug != anchor) else ""
            parts.append(f'<h{lvl} id="{anchor}">{extra_anchor}{_render_inline_html(raw_t, base_dir=base_dir)}</h{lvl}>')
            i += 1
            continue

        if re.match(r"^(?:-{3,}|\*{3,}|_{3,})$", s):
            parts.append("<hr>")
            i += 1
            continue

        m_al = _ALERT_HDR_RE.match(ln)
        if m_al:
            kind = m_al.group(1).upper()
            al_lbl, al_bg, al_fg = ALERT_STYLES.get(kind, (kind, "#1f3a5f", "#58a6ff"))
            al_lines = []
            if m_al.group(2).strip():
                al_lines.append(_render_inline_html(m_al.group(2).strip(), base_dir=base_dir))
            i += 1
            while i < n and body_lines[i].lstrip().startswith(">"):
                al_lines.append(_render_inline_html(body_lines[i].lstrip()[1:].strip(), base_dir=base_dir))
                i += 1
            parts.append(
                f'<div class="callout" style="background:{al_bg};border-left:4px solid {al_fg};">'
                f'<strong style="color:{al_fg};">{html.escape(al_lbl)}</strong><br>' + "<br>".join(al_lines) + "</div>"
            )
            continue

        if s.startswith(">"):
            q_lines = []
            while i < n and body_lines[i].lstrip().startswith(">"):
                q_lines.append(_render_inline_html(body_lines[i].lstrip()[1:].strip(), base_dir=base_dir))
                i += 1
            parts.append("<blockquote>" + "<br>".join(q_lines) + "</blockquote>")
            continue

        if "|" in ln and (i + 1 < n) and _is_table_separator_line(body_lines[i + 1]):
            hdr_cells = _split_table_cells(ln)
            sep_cells = _split_table_cells(body_lines[i + 1])
            aligns = []
            for sc in sep_cells:
                sc_c = sc.replace(" ", "")
                if sc_c.startswith(":") and sc_c.endswith(":"):
                    aligns.append("center")
                elif sc_c.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            th_html = "".join(
                f'<th style="text-align:{aligns[c] if c < len(aligns) else "left"};">{_render_inline_html(val, base_dir=base_dir)}</th>'
                for c, val in enumerate(hdr_cells)
            )
            rows_html = []
            i += 2
            while i < n and "|" in body_lines[i] and body_lines[i].strip():
                r_cells = _split_table_cells(body_lines[i])
                tds = "".join(
                    f'<td style="text-align:{aligns[c] if c < len(aligns) else "left"};">{_render_inline_html(val, base_dir=base_dir)}</td>'
                    for c, val in enumerate(r_cells)
                )
                rows_html.append(f"<tr>{tds}</tr>")
                i += 1
            parts.append(f"<table><thead><tr>{th_html}</tr></thead><tbody>{''.join(rows_html)}</tbody></table>")
            continue

        if _TASK_ITEM_RE.match(ln) or re.match(r"^[ \t]*[-*+][ \t]+", ln):
            li_items = []
            while i < n and (_TASK_ITEM_RE.match(body_lines[i]) or re.match(r"^[ \t]*[-*+][ \t]+", body_lines[i])):
                mt = _TASK_ITEM_RE.match(body_lines[i])
                if mt:
                    chk = " checked" if mt.group(1).lower() == "x" else ""
                    body_t = body_lines[i][mt.end():]
                    li_items.append(f'<li class="task"><input type="checkbox" disabled{chk}> {_render_inline_html(body_t, base_dir=base_dir)}</li>')
                else:
                    body_t = re.sub(r"^[ \t]*[-*+][ \t]+", "", body_lines[i])
                    li_items.append(f"<li>{_render_inline_html(body_t, base_dir=base_dir)}</li>")
                i += 1
            parts.append("<ul>" + "".join(li_items) + "</ul>")
            continue

        if _ORDERED_ITEM_RE.match(ln):
            li_items = []
            while i < n and _ORDERED_ITEM_RE.match(body_lines[i]):
                mo = _ORDERED_ITEM_RE.match(body_lines[i])
                li_items.append(f"<li>{_render_inline_html(mo.group(5), base_dir=base_dir)}</li>")
                i += 1
            parts.append("<ol>" + "".join(li_items) + "</ol>")
            continue

        p_lines = [_render_inline_html(s, base_dir=base_dir)]
        i += 1
        while i < n and body_lines[i].strip() and not (
            body_lines[i].strip().startswith(("```", "#", ">", "-", "*", "+"))
            or re.match(r"^<(?:div|p|img|table|figure|details|summary|br)\b|^</(?:div|figure|details)>", body_lines[i].strip(), re.I)
            or _ORDERED_ITEM_RE.match(body_lines[i])
            or ("|" in body_lines[i] and i + 1 < n and _is_table_separator_line(body_lines[i + 1]))
        ):
            p_lines.append(_render_inline_html(body_lines[i].strip(), base_dir=base_dir))
            i += 1
        parts.append("<p>" + "<br>".join(p_lines) + "</p>")

    if footnotes:
        fn_items = "".join(
            f'<li id="fn-{html.escape(fid)}">{_render_inline_html(ftxt, base_dir=base_dir)}</li>'
            for fid, ftxt in footnotes
        )
        parts.append(f'<hr><section class="footnotes"><ol>{fn_items}</ol></section>')

    safe_title = html.escape(title or "Markdown Belgesi")
    return (
        "<!DOCTYPE html>\n<html lang=\"tr\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{safe_title}</title>\n"
        "<style>\n"
        "body{font-family:'Segoe UI',system-ui,sans-serif;max-width:900px;margin:28px auto;padding:0 20px;"
        "background:#181b20;color:#e6edf3;line-height:1.65;}\n"
        "h1,h2,h3,h4{color:#79c0ff;border-bottom:1px solid #2d333b;padding-bottom:4px;}\n"
        "img{max-width:100%;height:auto;vertical-align:middle;}\n"
        "a{color:#58a6ff;text-decoration:none;} a:hover{text-decoration:underline;}\n"
        "code{background:#2d333b;color:#ffa657;padding:2px 5px;border-radius:4px;font-family:Consolas,monospace;}\n"
        "pre{background:#161b22;padding:12px 14px;border-radius:6px;overflow-x:auto;} pre code{background:none;color:#e6edf3;padding:0;}\n"
        "blockquote{border-left:4px solid #58a6ff;margin:10px 0;padding:6px 14px;background:#21262d;color:#b0bec5;}\n"
        ".callout{margin:10px 0;padding:10px 14px;border-radius:6px;}\n"
        "table{border-collapse:collapse;width:100%;margin:12px 0;} th,td{border:1px solid #30363d;padding:6px 10px;}\n"
        "th{background:#1f3a5f;color:#fff;} tr:nth-child(even){background:#21262d;}\n"
        "li.task{list-style:none;} hr{border:none;border-top:1px solid #30363d;margin:18px 0;}\n"
        "</style>\n</head>\n<body>\n" + "\n".join(parts) + "\n</body>\n</html>\n"
    )
