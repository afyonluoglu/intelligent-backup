"""Ana ekran, Geniş Ön İzleme ve Gelişmiş Arama için ortak PDF ön izleme yardımcısı."""

import os
import threading
import tkinter as tk
import customtkinter as ctk
from PIL import ImageTk

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI, PdfEngineDocument
from ib_core.ib_pdf_inspector import scan_pdf_engine_active_risks
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_pdf_security_dialog import open_pdf_script_inspector_dialog
from ib_ui.viewers.ib_preview_helpers import ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES


def _load_pdf_page_payload(source, avail_w: int, avail_h: int, page_index: int = 0, allow_risky: bool = False) -> dict:
    """Belirtilen PDF kaynağı ve hedef kutu boyutlarına göre tek sayfalık ön izleme verisi hazırlar."""
    with PdfEngineDocument(source, cache_max_items=2, cache_max_mb=16) as doc:
        if doc.error:
            return {"status": "error", "message": f"⚠️ {doc.error}"}
        if doc.needs_password:
            return {
                "status": "locked",
                "message": "🔒 Şifre korumalı PDF — Açmak için 'Tamamını Göster' düğmesine tıklayın.",
            }
        if doc.page_count <= 0:
            return {"status": "error", "message": "Boş PDF belgesi."}
        idx = max(0, min(doc.page_count - 1, int(page_index)))
        info = doc.get_page_info(idx)
        risks = scan_pdf_engine_active_risks(doc)
        if risks and not allow_risky:
            return {
                "status": "risky",
                "risks": risks,
                "page_index": idx,
                "page_count": doc.page_count,
                "paper_label": info.paper_label,
            }
        base_scale = DEFAULT_PDF_BASE_DPI / 72.0
        zoom = min(
            avail_w / max(1.0, info.width_pt * base_scale),
            avail_h / max(1.0, info.height_pt * base_scale),
        )
        zoom = max(0.30, min(2.20, zoom))
        pil_img = doc.render_page_image(idx, zoom=zoom, theme_key="white", use_cache=False)
        return {
            "status": "ok",
            "image": pil_img,
            "page_index": idx,
            "page_count": doc.page_count,
            "paper_label": info.paper_label,
            "risks": risks,
            "allow_risky": bool(allow_risky),
        }


def _display_pdf_payload(renderer, payload: dict, source, item_data, full_view_callback, req_id) -> None:
    """Hazırlanan PDF ön izleme görselini ve sayfa gezinti şeridini kapsayıcıya yerleştirir."""
    if not renderer.is_active(req_id):
        return
    status = payload.get("status")
    fname = str(
        (item_data or {}).get("name")
        or (os.path.basename(source) if isinstance(source, str) else "Belge.pdf")
    )
    if status == "risky":
        renderer._pdf_preview_state = None
        risks = list(payload.get("risks") or [])
        renderer._prepare_header(
            item_data,
            extra_note="⚠️ Güvenlik Uyarısı: PDF içinde aktif kod/eylem tespit edildi",
            full_view_callback=full_view_callback,
        )
        card = ctk.CTkFrame(
            renderer.container,
            fg_color="#2a1618",
            border_width=1,
            border_color="#ef5350",
            corner_radius=8,
        )
        card.pack(fill="both", expand=True, padx=4, pady=6)
        ctk.CTkLabel(
            card,
            text="⚠️ Aktif Kod / Script Tespit Edildi",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#ff8a80",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(12, 6))
        for r in risks[:5]:
            ctk.CTkLabel(
                card,
                text=f"• [{r.severity}] {r.kind}",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#fecaca",
                anchor="w",
                wraplength=260,
                justify="left",
            ).pack(fill="x", padx=12, pady=1)
        ctk.CTkLabel(
            card,
            text=(
                "Yerleşik ön izleme motoru, PDF içindeki scriptleri "
                "kesinlikle çalıştırmaz. Yine de dikkatli olmanız önerilir."
            ),
            font=ctk.CTkFont(size=11),
            text_color="#fde68a",
            anchor="w",
            wraplength=260,
            justify="left",
        ).pack(fill="x", padx=12, pady=(8, 10))
        ctk.CTkButton(
            card,
            text="📜 Script / Kod İçeriğini Gör",
            height=30,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: open_pdf_script_inspector_dialog(renderer.owner, fname, source=source),
        ).pack(fill="x", padx=12, pady=(0, 6))
        ctk.CTkButton(
            card,
            text="🛡️ Yine de Güvenli Ön İzle (Script Çalıştırılmaz)",
            height=30,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#b45309",
            hover_color="#92400e",
            command=lambda: render_pdf_preview(
                renderer,
                source,
                item_data,
                full_view_callback=full_view_callback,
                req_id=renderer.next_request_id(),
                page_index=int(payload.get("page_index", 0)),
                allow_risky=True,
            ),
        ).pack(fill="x", padx=12, pady=(0, 12))
        return

    if status != "ok":
        renderer._pdf_preview_state = None
        renderer._prepare_header(
            item_data,
            extra_note=payload.get("message") or "PDF ön izleme oluşturulamadı.",
            full_view_callback=full_view_callback,
        )
        return

    idx = int(payload["page_index"])
    total = int(payload["page_count"])
    paper = str(payload.get("paper_label") or "")
    risks = list(payload.get("risks") or [])
    note = f"📕 PDF  •  {total} sayfa  •  {paper}" if paper else f"📕 PDF  •  {total} sayfa"
    renderer._prepare_header(item_data, extra_note=note, full_view_callback=full_view_callback)
    renderer._pdf_preview_state = {
        "source": source,
        "item_data": item_data,
        "full_view_callback": full_view_callback,
        "page_index": idx,
        "page_count": total,
        "allow_risky": bool(payload.get("allow_risky", False)),
    }

    if risks:
        warn_strip = ctk.CTkFrame(renderer.container, fg_color="#451a1d", corner_radius=6, height=26)
        warn_strip.pack(fill="x", padx=2, pady=(2, 1))
        warn_strip.pack_propagate(False)
        ctk.CTkLabel(
            warn_strip,
            text="⚠️ Aktif kod/script tespit edildi — çalıştırılmaz",
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color="#fecaca",
            anchor="w",
        ).pack(side="left", padx=(8, 4), pady=2)
        ctk.CTkButton(
            warn_strip,
            text="📜 Kodu Gör",
            width=74,
            height=20,
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: open_pdf_script_inspector_dialog(renderer.owner, fname, source=source),
        ).pack(side="right", padx=(2, 6), pady=3)

    if total > 1:
        nav = ctk.CTkFrame(renderer.container, fg_color="#232730", corner_radius=6, height=28)
        nav.pack(fill="x", padx=2, pady=(2, 2))
        nav.pack_propagate(False)
        ctk.CTkButton(
            nav,
            text="◀",
            width=30,
            height=22,
            fg_color="#37474f",
            hover_color="#455a64",
            state="normal" if idx > 0 else "disabled",
            command=lambda: step_pdf_preview_page(renderer, -1),
        ).pack(side="left", padx=(6, 4), pady=3)
        ctk.CTkLabel(
            nav,
            text=f"Sayfa {idx + 1} / {total}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#cbd5e1",
        ).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(
            nav,
            text="▶",
            width=30,
            height=22,
            fg_color="#37474f",
            hover_color="#455a64",
            state="normal" if idx < total - 1 else "disabled",
            command=lambda: step_pdf_preview_page(renderer, 1),
        ).pack(side="right", padx=(4, 6), pady=3)

    try:
        photo = ImageTk.PhotoImage(payload["image"], master=renderer.container)
        renderer.photo_ref = photo
        img_box = ctk.CTkFrame(renderer.container, fg_color=renderer._image_bg, corner_radius=8)
        img_box.pack(fill="both", expand=True, padx=2, pady=(2, 2))
        lbl = tk.Label(img_box, image=photo, bg=renderer._image_bg, bd=0)
        lbl.pack(expand=True, padx=4, pady=4)
    except tk.TclError:
        pass


def render_pdf_preview(
    renderer,
    source,
    item_data,
    full_view_callback=None,
    req_id=None,
    page_index: int = 0,
    allow_risky: bool = False,
) -> None:
    """PDF kaynağını boyutuna göre senkron veya arka planda ölçekleyip ön izleme panelinde gösterir."""
    active_req_id = renderer._req_id if req_id is None else req_id
    renderer._pdf_preview_state = None
    try:
        renderer.container.update_idletasks()
        avail_w = max(220, int(renderer.container.winfo_width() or renderer._logical_width()) - 22)
        pad_h = 56 if renderer._is_wide() else 190
        avail_h = max(200, int(renderer.container.winfo_height() or 380) - pad_h)
    except tk.TclError:
        avail_w, avail_h = 300, 340

    if isinstance(source, str):
        try:
            file_size = os.path.getsize(source)
        except OSError:
            file_size = 0
    elif isinstance(source, (bytes, bytearray)):
        file_size = len(source)
    else:
        file_size = 0

    if file_size > ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES:
        renderer._prepare_header(
            item_data,
            extra_note="⏳ PDF ön izleniyor...",
            full_view_callback=full_view_callback,
        )

        def _worker() -> None:
            payload = _load_pdf_page_payload(source, avail_w, avail_h, page_index=page_index, allow_risky=allow_risky)
            safe_after(
                renderer.owner,
                0,
                _display_pdf_payload,
                renderer,
                payload,
                source,
                item_data,
                full_view_callback,
                active_req_id,
            )

        threading.Thread(target=_worker, daemon=True).start()
        return

    payload = _load_pdf_page_payload(source, avail_w, avail_h, page_index=page_index, allow_risky=allow_risky)
    _display_pdf_payload(renderer, payload, source, item_data, full_view_callback, active_req_id)


def step_pdf_preview_page(renderer, delta: int) -> bool:
    """Aktif PDF ön izlemesinde önceki/sonraki sayfaya geçer."""
    st = getattr(renderer, "_pdf_preview_state", None)
    if not st or int(st.get("page_count", 0)) <= 1:
        return False
    new_idx = max(0, min(int(st["page_count"]) - 1, int(st["page_index"]) + int(delta)))
    if new_idx == int(st["page_index"]):
        return True
    render_pdf_preview(
        renderer,
        st["source"],
        st["item_data"],
        full_view_callback=st.get("full_view_callback"),
        req_id=renderer.next_request_id(),
        page_index=new_idx,
        allow_risky=bool(st.get("allow_risky", False)),
    )
    return True
