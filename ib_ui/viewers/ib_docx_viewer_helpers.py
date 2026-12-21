"""Word (.docx) okuyucu yardımcı metin toplama, çizim ve dosya açma köprü fonksiyonları."""

import io
import os
import threading
from tkinter import messagebox
from urllib.parse import urlparse
import webbrowser
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_parser import DocxRichParagraph, DocxRichTable
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path

_SAFE_HYPERLINK_SCHEMES = frozenset({"http", "https", "mailto"})
DOCX_SIDEBAR_WIDTH_SETTING_KEY = "docx_viewer_sidebar_width"
DOCX_SIDEBAR_MAX_WIDTH = 620


def load_docx_sidebar_width(db, min_width: int = 180, default_width: int = 270, max_width: int = DOCX_SIDEBAR_MAX_WIDTH) -> int:
    """Veritabanından kayıtlı Word okuyucu sol panel genişliğini güvenli sınırlar içinde okur."""
    if not db:
        return int(default_width)
    try:
        raw = db.get_setting(DOCX_SIDEBAR_WIDTH_SETTING_KEY, str(default_width))
        return max(int(min_width), min(int(max_width), int(float(raw))))
    except Exception:
        return int(default_width)


def save_docx_sidebar_width(db, width: int, min_width: int = 180, max_width: int = DOCX_SIDEBAR_MAX_WIDTH) -> int:
    """Word okuyucu sol panel genişliğini güvenli sınırlar içinde veritabanına kalıcı olarak kaydeder."""
    clamped = max(int(min_width), min(int(max_width), int(width)))
    if db:
        try:
            db.set_setting(DOCX_SIDEBAR_WIDTH_SETTING_KEY, str(clamped))
        except Exception:
            pass
    return clamped


def measure_docx_sidebar_width(paned, toc_frame, min_width: int = 180, max_width: int = DOCX_SIDEBAR_MAX_WIDTH) -> int:
    """PanedWindow sash konumundan veya panel genişliğinden geçerli sol panel genişliğini ölçer."""
    if paned is not None and toc_frame is not None:
        try:
            if str(toc_frame) in [str(p) for p in paned.panes()]:
                sash_x = int(paned.sash_coord(0)[0])
                if sash_x >= int(min_width):
                    return min(int(max_width), sash_x)
        except Exception:
            pass
    if toc_frame is not None:
        try:
            w = int(toc_frame.winfo_width() or 0)
            if w >= int(min_width):
                return min(int(max_width), w)
        except Exception:
            pass
    return 0


def is_safe_hyperlink_url(url: str) -> bool:
    """Verilen köprü URL'sinin yalnızca güvenli (http, https, mailto) şemada ve kontrol karaktersiz olduğunu doğrular."""
    cleaned = str(url or "").strip()
    if not cleaned or any(ch in cleaned for ch in ("\r", "\n", "\x00")):
        return False
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return False
    scheme = str(parsed.scheme or "").lower()
    if scheme not in _SAFE_HYPERLINK_SCHEMES:
        return False
    if scheme in ("http", "https"):
        return bool(str(parsed.netloc or "").strip())
    return bool(str(parsed.path or "").strip())


def open_safe_hyperlink(url: str, parent=None) -> bool:
    """Güvenli şema doğrulamasından geçen Word belgesi köprüsünü varsayılan tarayıcı veya posta istemcisinde açar."""
    cleaned = str(url or "").strip()
    if not is_safe_hyperlink_url(cleaned):
        if parent is not None:
            messagebox.showwarning(
                "Güvenli Olmayan Bağlantı",
                f"Yalnızca http, https ve mailto bağlantıları açılabilir:\n{cleaned}",
                parent=parent,
            )
        return False
    try:
        return bool(webbrowser.open(cleaned))
    except Exception:
        return False


def _append_table_plain_text(tbl: DocxRichTable, lines: list) -> None:
    """Tablo ve iç içe alt tablolardaki tüm metinleri belge sırasıyla düz metin listesine ekler."""
    for row in (getattr(tbl, "rows", ()) or ()):
        for cell in row:
            cell_blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
            for blk in cell_blocks:
                if isinstance(blk, DocxRichTable):
                    _append_table_plain_text(blk, lines)
                elif isinstance(blk, DocxRichParagraph) and blk.plain_text:
                    lines.append(f"{blk.list_prefix}{blk.plain_text}")


def _collect_rich_plain_text(rich_doc):
    """Zengin Word belgesindeki paragraf ve çok-paragraflı/iç-içe tablo hücrelerinden temiz düz metin çıkarır."""
    if rich_doc is None:
        return ""
    lines = []
    for el in (rich_doc.elements or []):
        if isinstance(el, DocxRichParagraph):
            if el.plain_text:
                lines.append(f"{el.list_prefix}{el.plain_text}")
        elif isinstance(el, DocxRichTable):
            _append_table_plain_text(el, lines)
    return "\n".join(lines)


def render_docx_to_text(
    text_widget,
    doc,
    docx_path="",
    font_size=11,
    max_blocks=None,
    max_images=16,
    img_max_w=540,
    photo_refs=None,
):
    """Ayrıştırılmış Word belgesini başlık, liste, tablo, ek bölüm ve gömülü görsellerle metin alanına çizer."""
    tb = getattr(text_widget, "_textbox", text_widget)
    sz = max(9, min(18, int(font_size)))

    tb.tag_configure("h1", foreground="#93c5fd", font=("Segoe UI", sz + 6, "bold"), spacing1=10, spacing3=4)
    tb.tag_configure("h2", foreground="#7dd3fc", font=("Segoe UI", sz + 4, "bold"), spacing1=8, spacing3=3)
    tb.tag_configure("h3", foreground="#a5f3fc", font=("Segoe UI", sz + 2, "bold"), spacing1=6, spacing3=2)
    tb.tag_configure("body", foreground="#e2e8f0", font=("Segoe UI", sz), spacing1=2, spacing3=4)
    tb.tag_configure("list_item", foreground="#e2e8f0", font=("Segoe UI", sz), lmargin1=16, lmargin2=28, spacing1=1, spacing3=3)
    tb.tag_configure("tbl_hdr", foreground="#fcd34d", font=("Segoe UI", sz, "bold"), spacing1=8, spacing3=2)
    tb.tag_configure("tbl_row_even", foreground="#e2e8f0", background="#1e2430", font=("Consolas", max(9, sz - 1)), spacing1=2, spacing3=2)
    tb.tag_configure("tbl_row_odd", foreground="#e2e8f0", background="#242b38", font=("Consolas", max(9, sz - 1)), spacing1=2, spacing3=2)
    tb.tag_configure("aux_hdr", foreground="#c4b5fd", font=("Segoe UI", sz + 1, "bold"), spacing1=10, spacing3=3)
    tb.tag_configure("aux_badge", foreground="#c4b5fd", font=("Segoe UI", max(9, sz - 1), "bold"))
    tb.tag_configure("aux_body", foreground="#cbd5e1", font=("Segoe UI", max(9, sz - 1)), spacing1=1, spacing3=3)
    tb.tag_configure("img_cap", foreground="#94a3b8", font=("Segoe UI", max(9, sz - 1), "italic"), spacing1=2, spacing3=6)
    tb.tag_configure("trunc_note", foreground="#fbbf24", background="#2d2618", font=("Segoe UI", max(9, sz - 1), "bold"), spacing1=6, spacing3=6)
    tb.tag_configure("search_match", background="#5c4d14", foreground="#fff59d")
    tb.tag_configure("search_active", background="#e65100", foreground="#ffffff")

    toc_entries = []
    if doc is None:
        return toc_entries
    if doc.error:
        tb.insert("end", f"⚠️ {doc.error}\n", "trunc_note")
        return toc_entries

    blocks = list(doc.blocks or [])
    truncated_blocks = 0
    if max_blocks is not None and len(blocks) > max_blocks:
        truncated_blocks = len(blocks) - max_blocks
        blocks = blocks[:max_blocks]

    last_table_idx = 0
    aux_banner_written = False
    aux_started = False

    for idx, blk in enumerate(blocks, start=1):
        if blk.kind in ("header", "footer", "footnote", "comment"):
            if not aux_banner_written:
                aux_banner_written = True
                aux_started = True
                mark_name = "toc_aux_section"
                tb.mark_set(mark_name, "end-1c")
                tb.mark_gravity(mark_name, "left")
                tb.insert("end", "\n── 📌 Ek Bölümler (Üstbilgi / Altbilgi / Dipnot / Yorum) ──\n", "aux_hdr")
                toc_entries.append(("📌 Ek Bölümler", 1, mark_name))
            tb.insert("end", f"[{blk.section_label}] ", "aux_badge")
            tb.insert("end", f"{blk.text}\n", "aux_body")
            continue

        if blk.kind == "heading":
            lvl = max(1, min(6, int(blk.level or 1)))
            tag_name = "h1" if lvl == 1 else ("h2" if lvl == 2 else "h3")
            mark_name = f"toc_h_{idx}"
            tb.mark_set(mark_name, "end-1c")
            tb.mark_gravity(mark_name, "left")
            tb.insert("end", f"{blk.text}\n", tag_name)
            indent = "  " * (lvl - 1)
            toc_entries.append((f"{indent}{blk.text}", lvl, mark_name))
            last_table_idx = 0
            continue

        if blk.kind == "table_row":
            t_idx = int(blk.table_index or 1)
            if t_idx != last_table_idx:
                last_table_idx = t_idx
                mark_name = f"toc_tbl_{t_idx}_{idx}"
                tb.mark_set(mark_name, "end-1c")
                tb.mark_gravity(mark_name, "left")
                tb.insert("end", f"▦ Tablo {t_idx}\n", "tbl_hdr")
                toc_entries.append((f"▦ Tablo {t_idx}", 2, mark_name))
            r_tag = "tbl_row_even" if (int(blk.row_index or 0) % 2 == 0) else "tbl_row_odd"
            formatted_row = blk.text.replace(" | ", "  │  ")
            tb.insert("end", f"  {formatted_row}  \n", r_tag)
            continue

        last_table_idx = 0
        if blk.kind == "list_item":
            tb.insert("end", f"• {blk.text}\n", "list_item")
        else:
            tb.insert("end", f"{blk.text}\n", "body")

    if truncated_blocks > 0:
        tb.insert(
            "end",
            f"\n⋯ Önizleme sınırına ulaşıldı (+{truncated_blocks} blok daha var). Tamamı için 'Tamamını Göster'e basın. ⋯\n",
            "trunc_note",
        )

    previewable_imgs = [m for m in (doc.media or []) if m.is_previewable_image]
    if previewable_imgs and docx_path and max_images > 0:
        shown_imgs = previewable_imgs[:max_images]
        img_mark = "toc_media_gallery"
        tb.mark_set(img_mark, "end-1c")
        tb.mark_gravity(img_mark, "left")
        tb.insert("end", f"\n── 🖼️ Gömülü Görseller ({len(previewable_imgs)}) ──\n", "aux_hdr")
        if not aux_started or True:
            toc_entries.append((f"🖼️ Görseller ({len(previewable_imgs)})", 1, img_mark))

        refs = photo_refs if photo_refs is not None else []
        for m_item in shown_imgs:
            raw = read_docx_media_bytes(docx_path, m_item.media_path)
            if not raw:
                continue
            try:
                with Image.open(io.BytesIO(raw)) as pil_img:
                    pil_img = ImageOps.exif_transpose(pil_img)
                    w, h = pil_img.size
                    if w > img_max_w:
                        nh = max(1, int(h * (img_max_w / max(1, w))))
                        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                        resized = pil_img.resize((img_max_w, nh), resample)
                    else:
                        resized = pil_img.copy()
                if resized.mode not in ("RGB", "RGBA", "L", "1"):
                    resized = resized.convert("RGBA")
                photo = ImageTk.PhotoImage(resized, master=tb)
                refs.append(photo)
                tb.insert("end", "\n")
                tb.image_create("end", image=photo)
                sz_txt = MTPService.format_file_size(m_item.size_bytes)
                tb.insert("end", f"\n📷 {m_item.filename} ({w}x{h} • {sz_txt})\n", "img_cap")
            except Exception:
                continue

        if len(previewable_imgs) > len(shown_imgs):
            rem = len(previewable_imgs) - len(shown_imgs)
            tb.insert("end", f"\n⋯ +{rem} görsel daha belgede mevcut ⋯\n", "trunc_note")

    return toc_entries


def open_docx_item_in_viewer(app, item_info):
    """Ana tabloda seçilen yerel veya MTP cihazındaki Word (.docx) dosyasını dahili okuyucuda açar."""
    from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog

    if not app or not item_info or item_info.get("is_folder"):
        return
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        DocxViewerDialog(app, local_path, item_info)
        return

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"📥 Word açılıyor: {name}")

        def _worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: DocxViewerDialog(app, p, item_info))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından Word belgesi okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte açılamadı.", parent=app)
