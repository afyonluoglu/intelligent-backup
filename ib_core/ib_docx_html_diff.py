"""İki Word (.docx) sürümü için kendi kendine yeten, yazdırılabilir çevrimdışı HTML fark raporu üreticisi."""

import base64
from datetime import datetime
import html
import os
import re
from typing import Any, Optional
import uuid

from ib_core.ib_docx_parser import DocxBlock, read_docx_media_bytes
from ib_core.ib_safety_utils import get_session_preview_dir

MAX_HTML_MEDIA_BYTES = 2 * 1024 * 1024
MAX_HTML_MEDIA_ITEMS = 20
_VALID_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
}

_STATUS_LABELS = {
    "added": ("+ Eklendi", "badge-ins"),
    "deleted": ("- Silindi", "badge-del"),
    "modified": ("~ Değişti", "badge-chg"),
    "equal": ("= Aynı", "badge-eq"),
}

_OP_BADGE = {
    "equal": ("=", "badge-eq"),
    "insert": ("+", "badge-ins"),
    "delete": ("-", "badge-del"),
    "replace": ("~", "badge-chg"),
}


def _render_span_html(text: str, spans, tag_name: str) -> str:
    """Metin içindeki karakter span aralıklarını güvenli biçimde HTML <del>/<ins> etiketleriyle vurgular."""
    raw = text or ""
    if not raw:
        return "&nbsp;"
    if not spans:
        return html.escape(raw)
    tag = "del" if tag_name == "del" else "ins"
    parts = []
    pos = 0
    length = len(raw)
    for start, end in spans:
        s = max(pos, min(int(start), length))
        e = max(s, min(int(end), length))
        if s > pos:
            parts.append(html.escape(raw[pos:s]))
        if e > s:
            parts.append(f"<{tag}>{html.escape(raw[s:e])}</{tag}>")
        pos = e
    if pos < length:
        parts.append(html.escape(raw[pos:]))
    return "".join(parts) or "&nbsp;"


def _render_block_html(block: Optional[DocxBlock], spans, tag_name: str) -> str:
    """Tek bir Word bloğunu bölüm rozeti, başlık düzeyi veya tablo yapısıyla HTML parçasına dönüştürür."""
    if block is None:
        return '<span class="empty-cell">—</span>'
    badge_html = ""
    if block.section_label:
        badge_html = f'<span class="sec-badge">{html.escape(block.section_label)}</span> '

    if block.kind == "table_row":
        if not spans and " | " in block.text:
            cells = "".join(f"<td>{html.escape(c.strip()) or '&nbsp;'}</td>" for c in block.text.split(" | "))
            inner = f'<table class="inner-tbl"><tr>{cells}</tr></table>'
        else:
            rendered = _render_span_html(block.text, spans, tag_name)
            rendered = rendered.replace(" | ", ' <span class="cell-sep">│</span> ')
            inner = f'<div class="blk-table_row">{rendered}</div>'
        return f"{badge_html}{inner}"

    content = _render_span_html(block.text, spans, tag_name)
    if block.kind == "heading":
        lvl = min(max(int(block.level or 1), 1), 6)
        return f'{badge_html}<div class="blk-heading lvl-{lvl}">{content}</div>'
    kind_cls = re.sub(r"[^a-z0-9_-]", "_", (block.kind or "paragraph").lower())
    return f'{badge_html}<div class="blk-{kind_cls}">{content}</div>'


def _is_valid_css_hex(color: str) -> bool:
    """Renk dizisinin güvenli #RRGGBB hex biçiminde olup olmadığını doğrular."""
    return bool(color and _VALID_HEX_RE.match(color.strip()))


def _wrap_rich_segment(text: str, run, is_changed: bool, tag_name: str, is_diff_row: bool) -> str:
    """Tek bir alt metin parçasını biçim etiketleri ve gerekirse <del>/<ins> ile sarar."""
    escaped = html.escape(text)
    if is_changed:
        tag = "del" if tag_name == "del" else "ins"
        return f"<{tag}>{escaped}</{tag}>"

    out = escaped
    if getattr(run, "bold", False):
        out = f"<strong>{out}</strong>"
    if getattr(run, "italic", False):
        out = f"<em>{out}</em>"
    if getattr(run, "underline", False) or getattr(run, "hyperlink_url", ""):
        out = f"<u>{out}</u>"
    color_hex = str(getattr(run, "color_hex", "") or "")
    if _is_valid_css_hex(color_hex):
        out = f'<span style="color:{color_hex}">{out}</span>'
    elif not is_diff_row and getattr(run, "hyperlink_url", ""):
        out = f'<span style="color:#1d4ed8">{out}</span>'
    return out


def _render_rich_runs_html(runs, spans, tag_name: str, is_diff_row: bool = False) -> str:
    """DocxRichRun listesini karakter ofsetlerine göre <del>/<ins> ve biçim etiketleriyle HTML'e dönüştürür."""
    norm_spans = sorted((max(0, int(s)), max(0, int(e))) for s, e in (spans or []) if e > s)
    parts = []
    pos = 0
    sp_idx = 0
    n_spans = len(norm_spans)

    for run in (runs or []):
        if getattr(run, "image_media_path", ""):
            parts.append('<span class="sec-badge">🖼️ Görsel</span>')
        txt = getattr(run, "text", "") or ""
        if not txt:
            continue
        run_start = pos
        run_end = pos + len(txt)
        cur = run_start

        if not norm_spans:
            parts.append(_wrap_rich_segment(txt, run, False, tag_name, is_diff_row))
            pos = run_end
            continue

        while sp_idx < n_spans and norm_spans[sp_idx][1] <= cur:
            sp_idx += 1
        scan = sp_idx
        while scan < n_spans and norm_spans[scan][0] < run_end:
            sp_s, sp_e = norm_spans[scan]
            if sp_s > cur:
                parts.append(_wrap_rich_segment(txt[cur - run_start : sp_s - run_start], run, False, tag_name, is_diff_row))
                cur = sp_s
            hi = min(run_end, sp_e)
            if hi > cur:
                parts.append(_wrap_rich_segment(txt[cur - run_start : hi - run_start], run, True, tag_name, is_diff_row))
                cur = hi
            if sp_e <= run_end:
                sp_idx = scan + 1
                scan += 1
            else:
                break
        if cur < run_end:
            parts.append(_wrap_rich_segment(txt[cur - run_start :], run, False, tag_name, is_diff_row))
        pos = run_end

    return "".join(parts) or "&nbsp;"


def _render_rich_item_html(item, spans, tag_name: str, is_diff_row: bool = False) -> str:
    """Tek bir zengin Word paragraf/kutu satırını renk, kenarlık ve kelime vurgularıyla HTML'e çevirir."""
    if item is None:
        return '<span class="empty-cell">—</span>'

    para = item.paragraph
    badges = []
    if getattr(item, "aux_kind", "") and getattr(item, "section_label", ""):
        badges.append(f'<span class="sec-badge">{html.escape(item.section_label)}</span>')
    elif getattr(item, "in_table", False):
        lbl = item.section_label or f"Tablo {item.table_index}"
        if not getattr(item, "is_single_col_box", False) and getattr(item, "col_count", 0) > 1:
            lbl = f"{lbl} · S{item.row_index}K{item.col_index}"
        badges.append(f'<span class="sec-badge">{html.escape(lbl)}</span>')

    pref_html = ""
    if getattr(para, "list_prefix", ""):
        pref_html = f'<span class="list-pref">{html.escape(para.list_prefix)}</span>'

    inner_html = _render_rich_runs_html(para.runs, spans, tag_name, is_diff_row=is_diff_row)

    styles = []
    cls_list = ["rich-para"]
    if getattr(item, "in_table", False):
        cls_list.append("rich-box-diff" if is_diff_row else "rich-box")
    if not is_diff_row:
        bg_hex = str(getattr(para, "bg_hex", "") or getattr(item, "box_bg", "") or "")
        if _is_valid_css_hex(bg_hex):
            styles.append(f"background:{bg_hex}")
            styles.append("color:#111827")
        box_bdr = str(getattr(item, "box_border", "") or "")
        if getattr(item, "in_table", False) and _is_valid_css_hex(box_bdr):
            styles.append(f"border-left:3px solid {box_bdr}")
        b_bot = str(getattr(para, "border_bottom_hex", "") or "")
        if _is_valid_css_hex(b_bot):
            styles.append(f"border-bottom:2px solid {b_bot}")

    h_lvl = int(getattr(para, "heading_level", 0) or 0)
    if h_lvl > 0:
        cls_list.append(f"blk-heading lvl-{min(max(h_lvl, 1), 6)}")
    elif getattr(para, "is_visual_heading", False):
        cls_list.append("blk-heading lvl-2")

    style_attr = f' style="{";".join(styles)}"' if styles else ""
    badge_str = f'{" ".join(badges)} ' if badges else ""
    return f'{badge_str}<div class="{" ".join(cls_list)}"{style_attr}>{pref_html}{inner_html}</div>'


def _encode_media_img_html(file_path: str, media_item) -> str:
    """Word belgesindeki tek bir görseli base64 data URI <img> kartı veya bilgi notu olarak HTML'e çevirir."""
    if not media_item:
        return '<div class="media-missing">Yok</div>'
    info = f"{html.escape(media_item.filename)} ({media_item.size_bytes:,} B)"
    ext = (media_item.ext or "").lower()
    mime = _MIME_BY_EXT.get(ext)
    if not media_item.is_previewable_image or not mime:
        return f'<div class="media-meta-only">{info}<br><small>Önizleme dışı biçim</small></div>'
    if media_item.size_bytes > MAX_HTML_MEDIA_BYTES:
        return f'<div class="media-meta-only">{info}<br><small>2 MB üstü görsel gömülmedi</small></div>'
    raw = read_docx_media_bytes(file_path, media_item.media_path, max_bytes=MAX_HTML_MEDIA_BYTES) if file_path else None
    if not raw:
        return f'<div class="media-meta-only">{info}<br><small>Görsel okunamadı</small></div>'
    b64 = base64.b64encode(raw).decode("ascii")
    alt = html.escape(media_item.filename)
    return f'<div class="media-thumb"><img src="data:{mime};base64,{b64}" alt="{alt}"><div class="media-cap">{info}</div></div>'


def _build_media_section_html(diff_res: Any, old_path: str, new_path: str) -> str:
    """Word belgeleri arasındaki gömülü görsel farklarını base64 kartları halinde HTML bölümüne dönüştürür."""
    if not diff_res.media_diffs:
        return ""
    cards = []
    shown = diff_res.media_diffs[:MAX_HTML_MEDIA_ITEMS]
    for item in shown:
        lbl_txt, badge_cls = _STATUS_LABELS.get(item.status, (item.status, "badge-eq"))
        old_html = _encode_media_img_html(old_path, item.old_item)
        new_html = _encode_media_img_html(new_path, item.new_item)
        cards.append(
            f'<div class="media-card">'
            f'<div class="media-card-hdr"><span class="badge {badge_cls}">{html.escape(lbl_txt)}</span>'
            f'<strong>{html.escape(item.label)}</strong></div>'
            f'<div class="media-pair"><div><div class="side-cap">Eski Sürüm</div>{old_html}</div>'
            f'<div><div class="side-cap">Güncel Sürüm</div>{new_html}</div></div></div>'
        )
    omitted = len(diff_res.media_diffs) - len(shown)
    extra = f'<p class="muted-note">+ {omitted} görsel daha rapora boyut sınırı nedeniyle eklenmedi.</p>' if omitted > 0 else ""
    return f'<section class="media-section"><h2>Gömülü Görseller ({len(diff_res.media_diffs)})</h2><div class="media-grid">{"".join(cards)}</div>{extra}</section>'


_REPORT_CSS = """
:root{--bg:#0f172a;--card:#1e293b;--border:#334155;--text:#e2e8f0;--muted:#94a3b8;
--ins-bg:rgba(34,197,94,.16);--ins-hi:rgba(34,197,94,.38);--del-bg:rgba(239,68,68,.16);--del-hi:rgba(239,68,68,.38);
--chg-bg:rgba(245,158,11,.14);--badge-bg:#334155;}
body.light{--bg:#f8fafc;--card:#ffffff;--border:#cbd5e1;--text:#0f172a;--muted:#475569;
--ins-bg:#dcfce7;--ins-hi:#86efac;--del-bg:#fee2e2;--del-hi:#fca5a5;--chg-bg:#fef3c7;--badge-bg:#e2e8f0;}
*{box-sizing:border-box} body{margin:0;padding:24px;font:14px/1.55 "Segoe UI",system-ui,sans-serif;background:var(--bg);color:var(--text)}
.wrap{max-width:1380px;margin:0 auto} .hdr{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:18px 22px;margin-bottom:14px}
.hdr h1{margin:0 0 6px;font-size:20px} .meta{color:var(--muted);font-size:13px;word-break:break-all}
.kpis{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}
.kpi{background:rgba(148,163,184,.08);border:1px solid var(--border);border-radius:8px;padding:6px 12px;font-size:13px}
.toolbar{display:flex;flex-wrap:wrap;align-items:center;gap:10px;background:var(--card);border:1px solid var(--border);border-radius:10px;padding:10px 14px;margin-bottom:14px}
.toolbar button{cursor:pointer;border:1px solid var(--border);background:var(--badge-bg);color:var(--text);padding:6px 12px;border-radius:7px;font-weight:600}
.toolbar label{display:flex;align-items:center;gap:6px;cursor:pointer;font-weight:600;margin-right:auto}
.diff-table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--border);border-radius:10px;overflow:hidden;table-layout:fixed}
.diff-table th{background:rgba(148,163,184,.12);text-align:left;padding:10px 12px;border-bottom:1px solid var(--border);font-size:13px}
.diff-table td{vertical-align:top;padding:8px 12px;border-bottom:1px solid var(--border);word-wrap:break-word;overflow-wrap:anywhere}
.col-op{width:46px;text-align:center} .badge{display:inline-block;padding:2px 7px;border-radius:6px;font-size:11px;font-weight:700}
.badge-eq{background:var(--badge-bg);color:var(--muted)} .badge-ins{background:var(--ins-hi);color:#14532d}
.badge-del{background:var(--del-hi);color:#7f1d1d} .badge-chg{background:#f59e0b;color:#111827}
tr.row-insert td.cell-new{background:var(--ins-bg)} tr.row-delete td.cell-old{background:var(--del-bg)}
tr.row-replace td.cell-old{background:var(--del-bg)} tr.row-replace td.cell-new{background:var(--ins-bg)}
del{background:var(--del-hi);text-decoration:line-through;border-radius:3px;padding:0 2px}
ins{background:var(--ins-hi);text-decoration:none;font-weight:600;border-radius:3px;padding:0 2px}
.sec-badge{display:inline-block;background:var(--badge-bg);color:var(--muted);font-size:11px;padding:1px 6px;border-radius:4px;margin-right:4px}
.blk-heading{font-weight:700;color:#60a5fa} body.light .blk-heading{color:#1d4ed8}
.lvl-1{font-size:17px}.lvl-2{font-size:15.5px}.lvl-3{font-size:14.5px}
.inner-tbl{width:100%;border-collapse:collapse;font-size:13px} .inner-tbl td{border:1px solid var(--border);padding:4px 7px}
.cell-sep{color:var(--muted);padding:0 4px} .empty-cell{color:var(--muted)}
.media-section{margin-top:22px} .media-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:14px}
.media-card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px}
.media-card-hdr{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.media-pair{display:grid;grid-template-columns:1fr 1fr;gap:10px} .side-cap{font-size:12px;color:var(--muted);margin-bottom:4px}
.media-thumb img{max-width:100%;max-height:240px;border-radius:6px;border:1px solid var(--border)}
.media-cap,.media-meta-only,.media-missing,.muted-note{font-size:12px;color:var(--muted)}
.rich-para{padding:3px 6px;border-radius:4px}.rich-box{padding:4px 8px;border-left:3px solid #60a5fa}.rich-box-diff{padding:4px 8px;border-left:3px solid rgba(148,163,184,.55)}.list-pref{font-weight:700;margin-right:3px}
body.only-changed tr.row-equal{display:none}
@media print{body{background:#fff;color:#000;padding:8px}.toolbar{display:none}.hdr,.diff-table,.media-card{border-color:#ccc}}
"""


def build_docx_diff_html(
    diff_res: Any,
    old_path: str = "",
    new_path: str = "",
    file_name: str = "",
    meta_info: Optional[dict] = None,
) -> str:
    """Word (.docx) fark sonucundan kendi kendine yeten, koyu/açık temalı HTML5 karşılaştırma raporu üretir."""
    info = dict(meta_info or {})
    title_name = file_name or os.path.basename(new_path or old_path or "word_belgesi.docx")
    old_lbl = info.get("old_label") or (old_path or "Eski Sürüm")
    new_lbl = info.get("new_label") or (new_path or "Güncel Sürüm")
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    ref_meta = (diff_res.new_doc.metadata if diff_res.new_doc else None) or (
        diff_res.old_doc.metadata if diff_res.old_doc else None
    )
    author_txt = (ref_meta.last_modified_by or ref_meta.author) if ref_meta else ""
    m_chg = diff_res.added_media + diff_res.deleted_media + diff_res.changed_media
    w_sign = "+" if diff_res.word_delta > 0 else ""

    kpis = [
        f"+{diff_res.added_blocks} Eklenen",
        f"-{diff_res.deleted_blocks} Silinen",
        f"~{diff_res.changed_blocks} Değişen",
        f"▦ {diff_res.changed_tables} Tablo Farkı",
        f"📝 Kelime Farkı: {w_sign}{diff_res.word_delta}",
        f"🖼️ Görsel Farkı: {m_chg}",
    ]
    if author_txt:
        kpis.append(f"✍️ Yazar: {author_txt}")
    kpi_html = "".join(f'<div class="kpi">{html.escape(k)}</div>' for k in kpis)

    row_parts = []
    for row in diff_res.rows:
        op = row.op if row.op in _OP_BADGE else "equal"
        sym, b_cls = _OP_BADGE[op]
        if hasattr(row, "old_item") or hasattr(row, "new_item"):
            is_diff_row = op != "equal"
            old_html = _render_rich_item_html(getattr(row, "old_item", None), row.old_word_spans, "del", is_diff_row=is_diff_row)
            new_html = _render_rich_item_html(getattr(row, "new_item", None), row.new_word_spans, "ins", is_diff_row=is_diff_row)
        else:
            old_html = _render_block_html(row.old_block, row.old_word_spans, "del")
            new_html = _render_block_html(row.new_block, row.new_word_spans, "ins")
        row_parts.append(
            f'<tr class="row-{op}" data-op="{op}">'
            f'<td class="col-op"><span class="badge {b_cls}">{sym}</span></td>'
            f'<td class="cell-old">{old_html}</td>'
            f'<td class="cell-new">{new_html}</td>'
            f"</tr>"
        )
    if not row_parts:
        row_parts.append('<tr><td colspan="3" class="empty-cell">Karşılaştırılacak metin bloğu bulunamadı.</td></tr>')

    media_html = _build_media_section_html(diff_res, old_path, new_path)
    return (
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>"
        f"<title>{html.escape(title_name)} — Word Fark Raporu</title>"
        f"<style>{_REPORT_CSS}</style></head><body><div class='wrap'>"
        "<div class='hdr'>"
        f"<h1>📄 {html.escape(title_name)} — Sürüm Karşılaştırma Raporu</h1>"
        f"<div class='meta'><strong>Eski:</strong> {html.escape(str(old_lbl))} &nbsp;|&nbsp; "
        f"<strong>Güncel:</strong> {html.escape(str(new_lbl))} &nbsp;|&nbsp; "
        f"<strong>Oluşturulma:</strong> {html.escape(now_str)}</div>"
        f"<div class='kpis'>{kpi_html}</div></div>"
        "<div class='toolbar'>"
        "<label><input type='checkbox' id='chkChanged' onchange=\"document.body.classList.toggle('only-changed', this.checked)\"> "
        "Sadece Değişenleri Göster</label>"
        "<button type='button' onclick=\"document.body.classList.toggle('light')\">🌓 Tema Değiştir</button>"
        "<button type='button' onclick='window.print()'>🖨️ Yazdır / PDF Kaydet</button></div>"
        "<table class='diff-table'><thead><tr>"
        "<th class='col-op'>Durum</th>"
        f"<th>📄 {html.escape(str(old_lbl))}</th>"
        f"<th>📄 {html.escape(str(new_lbl))}</th>"
        f"</tr></thead><tbody>{''.join(row_parts)}</tbody></table>"
        f"{media_html}</div></body></html>"
    )


def export_docx_diff_html_report(
    diff_res: Any,
    old_path: str = "",
    new_path: str = "",
    output_path: Optional[str] = None,
    file_name: str = "",
    meta_info: Optional[dict] = None,
) -> str:
    """Word fark HTML raporunu belirtilen yola veya oturum önizleme klasörüne kaydedip dosya yolunu döndürür."""
    target_path = output_path
    if not target_path:
        base_name = file_name or os.path.basename(new_path or old_path or "word_belgesi.docx")
        stem = os.path.splitext(base_name)[0] or "word_belgesi"
        safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")[:48] or "word_belgesi"
        target_dir = get_session_preview_dir()
        target_path = os.path.join(target_dir, f"ib_docx_diff_{safe_stem}_{uuid.uuid4().hex[:8]}.html")
    parent_dir = os.path.dirname(os.path.abspath(target_path))
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    html_text = build_docx_diff_html(
        diff_res,
        old_path=old_path,
        new_path=new_path,
        file_name=file_name,
        meta_info=meta_info,
    )
    with open(target_path, "w", encoding="utf-8") as fh:
        fh.write(html_text)
    return os.path.normpath(target_path)
