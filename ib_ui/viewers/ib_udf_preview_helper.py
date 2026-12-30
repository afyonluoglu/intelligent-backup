"""Ana ekran ve Gelişmiş Arama ön izleme panelleri için zengin UDF (.udf) çizim yardımcısı."""

import os
import threading
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

from ib_core.ib_udf_parser import UdfParagraph, parse_udf_document
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_rich_renderer import PAPER_BG, PAPER_FG
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES
from ib_ui.viewers.ib_preview_helpers import ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES
from ib_ui.viewers.ib_udf_justify import apply_pattern_highlight_ignoring_spacers
from ib_ui.viewers.ib_udf_viewer_helpers import render_udf_to_text

PREVIEW_UDF_MAX_ELEMENTS = 260


def _compute_preview_a4_metrics(renderer, doc) -> tuple:
    """Ön izleme alanı genişliği ve DPI ölçeğine göre ortalanmış A4 kağıt ve kenar boşluğu metriklerini hesaplar."""
    try:
        dpi_scale = float(renderer.container.winfo_fpixels("1p")) / (96.0 / 72.0)
        dpi_scale = max(1.0, min(2.5, dpi_scale))
    except Exception:
        dpi_scale = 1.0

    try:
        container_w = int(renderer.container.winfo_width() or 0)
    except Exception:
        container_w = 0
    if container_w > 80:
        phys_stage_w = container_w
    else:
        phys_stage_w = int(round(int(renderer._logical_width() or 360) * dpi_scale))
    usable_stage_w = max(220, phys_stage_w - 28)

    pf = getattr(doc, "page_format", None)
    landscape = (pf is not None and getattr(pf, "orientation", "portrait") == "landscape")
    a4_full_w = int(round((1040 if landscape else 800) * dpi_scale))

    if usable_stage_w >= a4_full_w:
        a4_centered = True
        paper_w = a4_full_w
        preview_zoom = 100
        font_sz = 11
    else:
        a4_centered = False
        paper_w = usable_stage_w
        scale_ratio = max(0.50, min(1.0, paper_w / float(max(1, a4_full_w))))
        preview_zoom = max(55, min(100, int(round(scale_ratio * 100))))
        font_sz = max(8, min(11, int(round(11 * scale_ratio))))

    page_w_pt = max(180.0, float(pf.page_width_pt if pf is not None else 595.28))
    px_per_pt = paper_w / page_w_pt
    is_signed = bool(getattr(doc, "is_signed", False))
    raw_l = float(pf.left_margin_pt if pf is not None else 56.69)
    raw_r = float(pf.right_margin_pt if pf is not None else 42.55)
    raw_t = float(pf.top_margin_pt if pf is not None else 24.0)
    raw_b = float(pf.bottom_margin_pt if pf is not None else 24.0)

    min_l = 12 if is_signed else 6
    max_side = max(28, int(paper_w * 0.30))
    left_px = max(min_l, min(max_side, int(round(raw_l * px_per_pt))))
    right_px = max(6, min(max_side, int(round(raw_r * px_per_pt))))
    max_total = max(0, paper_w - 180)
    if left_px + right_px > max_total and (left_px + right_px) > 0:
        ratio = max_total / float(left_px + right_px)
        left_px = max(min_l, int(round(left_px * ratio)))
        right_px = max(6, int(round(right_px * ratio)))

    top_px = max(6, min(48, int(round(raw_t * px_per_pt))))
    bottom_px = max(6, min(48, int(round(raw_b * px_per_pt))))
    body_w = max(180, paper_w - left_px - right_px)
    return a4_centered, paper_w, left_px, right_px, top_px, bottom_px, body_w, font_sz, preview_zoom


def render_udf_preview(
    renderer,
    source,
    item_data,
    highlight_pattern=None,
    full_view_callback=None,
    req_id=None,
) -> None:
    """UDF (.udf) belgesini boyutuna göre senkron veya arka planda zengin UDF motoruyla ön izler."""
    active_req_id = renderer._req_id if req_id is None else req_id
    if isinstance(source, str):
        try:
            file_size = os.path.getsize(source)
        except OSError:
            file_size = 0
    else:
        file_size = len(source) if isinstance(source, (bytes, bytearray)) else 0

    if file_size > ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES:
        renderer._prepare_header(
            item_data,
            extra_note="⏳ UDF belgesi ön izleniyor...",
            full_view_callback=full_view_callback,
        )

        def _worker():
            udf_doc = parse_udf_document(source, include_rich=True)
            safe_after(
                renderer.owner,
                0,
                _display_udf_preview,
                renderer,
                udf_doc,
                item_data,
                active_req_id,
                highlight_pattern,
                full_view_callback,
            )

        threading.Thread(target=_worker, daemon=True).start()
        return

    _display_udf_preview(
        renderer,
        parse_udf_document(source, include_rich=True),
        item_data,
        active_req_id,
        highlight_pattern,
        full_view_callback,
    )


def _display_udf_preview(
    renderer,
    doc,
    item_data,
    req_id,
    highlight_pattern=None,
    full_view_callback=None,
) -> None:
    """Ayrıştırılmış zengin UDF belgesini ön izleme panelinde UDF Okuyucu motoruyla çizer."""
    if not renderer.is_active(req_id):
        return
    if doc.error:
        renderer._prepare_header(item_data, extra_note=f"⚠️ {doc.error}", full_view_callback=full_view_callback)
        return

    signed = "  •  ✍️ E-İmzalı" if doc.is_signed else ""
    tbl = f"  •  ▦ {doc.table_count} tablo" if doc.table_count else ""
    meta_note = f"⚖️ UDF Belgesi{signed}  •  📝 {doc.word_count:,} kelime  •  ¶ {doc.paragraph_count}{tbl}"
    renderer._prepare_header(item_data, extra_note=meta_note, full_view_callback=full_view_callback)

    stage_bg = DOCX_THEMES["white"]["stage_bg"]
    paper_stage = tk.Frame(renderer.container, bg=stage_bg, bd=0, highlightthickness=0)
    paper_stage.pack(fill="both", expand=True, padx=2, pady=(4, 2))

    scroll_y = ttk.Scrollbar(paper_stage)
    scroll_y.pack(side="right", fill="y")

    doc_stage = tk.Frame(paper_stage, bg=stage_bg, bd=0, highlightthickness=0)
    doc_stage.pack(side="left", fill="both", expand=True)

    (
        a4_centered,
        paper_w,
        left_px,
        right_px,
        top_px,
        bottom_px,
        body_w,
        font_sz,
        preview_zoom,
    ) = _compute_preview_a4_metrics(renderer, doc)

    paper_frame = tk.Frame(doc_stage, bg=PAPER_BG, bd=0, highlightthickness=0)
    if a4_centered:
        paper_frame.configure(width=paper_w)
        paper_frame.pack_propagate(False)
        paper_frame.pack(anchor="n", fill="y", expand=True, pady=6)
    else:
        paper_frame.pack(fill="both", expand=True, padx=2, pady=4)
    renderer._udf_preview_paper = paper_frame

    stripe_w = 0
    if getattr(doc, "is_signed", False):
        sig_status = str(getattr(getattr(doc, "signature_report", None), "integrity_status", "") or "")
        stripe_color = "#b91c1c" if sig_status == "tampered" else "#0f8b9c"
        stripe_w = 6
        tk.Frame(paper_frame, bg=stripe_color, width=stripe_w, bd=0, highlightthickness=0).pack(side="left", fill="y")

    txt = tk.Text(
        paper_frame,
        bg=PAPER_BG,
        fg=PAPER_FG,
        insertbackground=PAPER_FG,
        font=("Segoe UI", font_sz),
        wrap="word",
        relief="flat",
        padx=0,
        pady=0,
        selectbackground="#bfdbfe",
        selectforeground=PAPER_FG,
        yscrollcommand=scroll_y.set,
    )
    pad_l = max(2, left_px - stripe_w)
    txt.pack(side="left", fill="both", expand=True, padx=(pad_l, right_px), pady=(top_px, bottom_px))
    scroll_y.config(command=txt.yview)

    def _on_stage_wheel(event):
        delta = int(getattr(event, "delta", 0) or 0)
        if delta:
            step = -max(1, abs(delta) // 120) if delta > 0 else max(1, abs(delta) // 120)
            try:
                txt.yview_scroll(step * 3, "units")
            except tk.TclError:
                pass
        return "break"

    for host in (paper_stage, doc_stage, paper_frame):
        host.bind("<MouseWheel>", _on_stage_wheel)

    max_img_w = max(140, body_w - 4)

    renderer.udf_photo_refs = []
    truncated = False
    elements = list(getattr(doc, "elements", ()) or ())
    raw_stripped_len = len(str(getattr(doc, "raw_text", "") or "").strip())
    elem_text_len = sum(len(el.plain_text.strip()) for el in elements if isinstance(el, UdfParagraph))
    has_rich_media = bool(getattr(doc, "images", ()))
    is_stub_elements = bool(elements and not has_rich_media and raw_stripped_len >= 20 and elem_text_len < raw_stripped_len * 0.45)

    if is_stub_elements:
        render_doc = SimpleNamespace(
            error="",
            elements=(),
            raw_text=doc.raw_text,
            images=(),
            page_format=getattr(doc, "page_format", None),
            is_signed=getattr(doc, "is_signed", False),
        )
    elif len(elements) > PREVIEW_UDF_MAX_ELEMENTS:
        truncated = True
        render_doc = SimpleNamespace(
            error="",
            elements=elements[:PREVIEW_UDF_MAX_ELEMENTS],
            raw_text=doc.raw_text,
            images=getattr(doc, "images", ()),
            page_format=getattr(doc, "page_format", None),
            is_signed=getattr(doc, "is_signed", False),
        )
    else:
        render_doc = doc

    render_udf_to_text(
        render_doc,
        txt,
        font_size=font_sz,
        theme_palette=DOCX_THEMES["white"],
        max_img_w=max_img_w,
        photo_refs=renderer.udf_photo_refs,
        theme_key="white",
        zoom_percent=preview_zoom,
        show_page_breaks=True,
        justify_width_px=body_w,
    )
    renderer.udf_preview_text = txt

    if truncated:
        try:
            txt.configure(state="normal")
            txt.insert(
                "end",
                "\n\n⋯ [Ön izleme sınırı nedeniyle belgenin devamı kısaltıldı — tümünü görmek için 'Tamamını Göster'] ⋯\n",
                "section_badge",
            )
            txt.configure(state="disabled")
        except tk.TclError:
            pass

    if highlight_pattern is not None:
        try:
            txt.configure(state="normal")
            apply_pattern_highlight_ignoring_spacers(
                txt, highlight_pattern, tag_name="search_match", is_light_bg=True
            )
            txt.configure(state="disabled")
        except tk.TclError:
            pass
