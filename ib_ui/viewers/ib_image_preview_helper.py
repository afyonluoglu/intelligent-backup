"""Ana ekran, Geniş Ön İzleme ve Gelişmiş Arama için çok sayfalı TIFF destekli görsel ön izleme yardımcısı."""

import io
import os
import threading
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_image_converter import is_multipage_document_image
from ib_ui.explorer.ib_window_utils import safe_after

_RESAMPLE_LANCZOS = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)


def _load_image_preview_payload(source, avail_w: int, avail_h: int, page_index: int = 0) -> dict:
    """Görsel veya çok sayfalı TIFF için ölçeklenmiş ön izleme karesini ve sayfa bilgisini hazırlar."""
    try:
        img_target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
        with Image.open(img_target) as img:
            img_fmt = str(img.format or "").upper()
            is_mp = is_multipage_document_image(img)
            page_count = int(getattr(img, "n_frames", 1) or 1) if is_mp else 1
            idx = max(0, min(page_count - 1, int(page_index)))
            if is_mp:
                img.seek(idx)
            work = ImageOps.exif_transpose(img.copy())
            if work.mode not in ("RGB", "RGBA", "L"):
                work = work.convert("RGBA")
            w, h = work.size
            scale = min(avail_w / max(1, w), avail_h / max(1, h))
            if scale < 1.0:
                nw = max(1, int(w * scale))
                nh = max(1, int(h * scale))
                resized = work.resize((nw, nh), _RESAMPLE_LANCZOS)
            else:
                resized = work.copy()
        return {
            "status": "ok",
            "image": resized,
            "dims": f"{w} x {h}",
            "page_index": idx,
            "page_count": page_count,
            "is_multipage": is_mp,
            "fmt": img_fmt or os.path.splitext(str(source))[1].lstrip(".").upper(),
        }
    except Exception:
        return {"status": "error"}


def _display_image_preview_payload(renderer, payload: dict, source, item_data, req_id) -> None:
    """Hazırlanan görsel ön izlemesini ve çok sayfalı TIFF ise sayfa gezinti şeridini kapsayıcıya yerleştirir."""
    if not renderer.is_active(req_id):
        return
    if payload.get("status") != "ok":
        renderer._image_preview_state = None
        renderer._prepare_header(item_data, extra_note="Görsel ön izleme oluşturulamadı.")
        return

    dims = str(payload.get("dims") or "")
    idx = int(payload.get("page_index", 0))
    total = int(payload.get("page_count", 1))
    is_mp = bool(payload.get("is_multipage", False))
    if is_mp and total > 1:
        note = f"🖼️ TIFF  •  {total} sayfa  •  {dims}"
    else:
        note = f"Çözünürlük: {dims}" if dims else "Görsel ön izleme"

    # _prepare_header() içinde clear_container() çalıştığından sayfa durumu başlık hazırlandıktan sonra atanmalı
    renderer._prepare_header(item_data, extra_note=note)
    renderer._image_preview_state = (
        {
            "source": source,
            "item_data": item_data,
            "page_index": idx,
            "page_count": total,
        }
        if (is_mp and total > 1)
        else None
    )

    if is_mp and total > 1:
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
            command=lambda: step_image_preview_page(renderer, -1),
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
            command=lambda: step_image_preview_page(renderer, 1),
        ).pack(side="right", padx=(4, 6), pady=3)

    try:
        photo = ImageTk.PhotoImage(payload["image"], master=renderer.container)
        renderer.photo_ref = photo
        img_box = ctk.CTkFrame(renderer.container, fg_color=renderer._image_bg, corner_radius=8)
        img_box.pack(fill="both", expand=True, padx=2, pady=(4, 2))
        lbl = tk.Label(img_box, image=photo, bg=renderer._image_bg, bd=0)
        lbl.pack(expand=True, padx=4, pady=4)
    except tk.TclError:
        pass


def render_image_preview(renderer, source, item_data, req_id=None, page_index: int = 0) -> None:
    """Yerel görsel yolunu veya bellek baytlarını arka planda ölçekleyip ön izleme olarak gösterir."""
    active_req_id = renderer._req_id if req_id is None else req_id
    renderer._image_preview_state = None
    renderer._prepare_header(item_data, extra_note="⏳ Görsel yükleniyor...")
    try:
        renderer.container.update_idletasks()
        avail_w = max(220, int(renderer.container.winfo_width() or renderer._logical_width()) - 18)
        pad_h = 24 if renderer._is_wide() else 160
        avail_h = max(200, int(renderer.container.winfo_height() or 360) - pad_h)
    except tk.TclError:
        avail_w, avail_h = 300, 300

    def _worker() -> None:
        payload = _load_image_preview_payload(source, avail_w, avail_h, page_index=page_index)
        safe_after(renderer.owner, 0, _display_image_preview_payload, renderer, payload, source, item_data, active_req_id)

    threading.Thread(target=_worker, daemon=True).start()


def step_image_preview_page(renderer, delta: int) -> bool:
    """Aktif çok sayfalı TIFF ön izlemesinde önceki/sonraki sayfaya geçer."""
    st = getattr(renderer, "_image_preview_state", None)
    if not st or int(st.get("page_count", 0)) <= 1:
        return False
    new_idx = max(0, min(int(st["page_count"]) - 1, int(st["page_index"]) + int(delta)))
    if new_idx == int(st["page_index"]):
        return True
    render_image_preview(
        renderer,
        st["source"],
        st["item_data"],
        req_id=renderer.next_request_id(),
        page_index=new_idx,
    )
    return True
