"""Görseller arası biçim dönüşümü, tek/çoklu görsel -> PDF birleştirme ve görsel -> OCR (.txt) motoru."""

import io
import os
import tempfile
from typing import Any, List, Optional, Tuple

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from PIL import Image, ImageOps

from ib_core.ib_pdf_ocr import run_windows_ocr_on_image

SUPPORTED_IMAGE_CONVERT_EXTS = frozenset({
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif", ".ico",
})

_EXT_TO_PIL_FMT = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".gif": "GIF",
    ".ico": "ICO",
}

_RESAMPLE_LANCZOS = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
_A4_PORTRAIT = (595.0, 842.0)
_A4_LANDSCAPE = (842.0, 595.0)
_ICO_STANDARD_SIZES = (16, 24, 32, 48, 64, 128, 256)
_MULTIPAGE_DOC_FORMATS = frozenset({"TIFF", "TIF"})


def is_multipage_document_image(img: Image.Image) -> bool:
    """Görselin animasyon yerine çok sayfalı belge (TIFF) olup olmadığını döndürür."""
    fmt = str(getattr(img, "format", "") or "").upper()
    return bool(fmt in _MULTIPAGE_DOC_FORMATS and int(getattr(img, "n_frames", 1) or 1) > 1)


def iter_image_pages(raw_img: Image.Image) -> List[Image.Image]:
    """Çok sayfalı TIFF'in tüm sayfalarını (veya tekil görselin tek karesini) EXIF düzeltmeli liste olarak döndürür."""
    if is_multipage_document_image(raw_img):
        pages: List[Image.Image] = []
        n_frames = int(getattr(raw_img, "n_frames", 1) or 1)
        for idx in range(n_frames):
            raw_img.seek(idx)
            pages.append(ImageOps.exif_transpose(raw_img.copy()))
        return pages
    return [ImageOps.exif_transpose(raw_img).copy()]


def _same_path(path_a: str, path_b: str) -> bool:
    """İki dosya yolunun aynı fiziksel konuma işaret edip etmediğini doğrular."""
    if not path_a or not path_b:
        return False
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))


def prepare_pil_image_for_format(
    img: Image.Image,
    target_fmt: str,
    bg_color: Tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    """Hedef görsel biçiminin renk/alfa desteğine göre Pillow görüntüsünü güvenli moda dönüştürür."""
    fmt = str(target_fmt or "PNG").upper()
    if fmt in ("JPG", "JPEG", "BMP"):
        if img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, bg_color)
            canvas.paste(rgba, mask=rgba.split()[-1])
            return canvas
        return img.convert("RGB") if img.mode != "RGB" else img
    if fmt == "GIF":
        return img.convert("P", palette=Image.Palette.ADAPTIVE) if img.mode not in ("P", "L") else img
    if img.mode in ("RGBA", "LA", "RGB", "L"):
        return img
    return img.convert("RGBA" if ("A" in img.mode or "transparency" in img.info) else "RGB")


def _pil_to_pdf_bytes(img: Image.Image, fit_page: str = "a4", margin_pt: float = 24.0) -> bytes:
    """Tek bir Pillow görselini PyMuPDF ile PDF baytlarına (A4 orantılı veya özgün boyut) dönüştürür."""
    prepared = prepare_pil_image_for_format(img, "JPEG")
    buf = io.BytesIO()
    prepared.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue()


def _insert_pil_page_into_pdf(pdf_doc: Any, img: Image.Image, fit_page: str = "a4", margin_pt: float = 24.0) -> None:
    """Tek bir Pillow görselini açık PyMuPDF belgesine yeni bir sayfa olarak ekler."""
    w_px, h_px = max(1, img.width), max(1, img.height)
    img_bytes = _pil_to_pdf_bytes(img, fit_page=fit_page, margin_pt=margin_pt)
    if str(fit_page or "a4").lower() == "original":
        pw, ph = float(w_px), float(h_px)
        rect = fitz.Rect(0, 0, pw, ph)
    else:
        pw, ph = _A4_LANDSCAPE if w_px > h_px else _A4_PORTRAIT
        m = max(0.0, min(72.0, float(margin_pt or 0.0)))
        avail_w = max(10.0, pw - 2.0 * m)
        avail_h = max(10.0, ph - 2.0 * m)
        scale = min(avail_w / float(w_px), avail_h / float(h_px))
        draw_w = w_px * scale
        draw_h = h_px * scale
        x0 = (pw - draw_w) * 0.5
        y0 = (ph - draw_h) * 0.5
        rect = fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h)
    page = pdf_doc.new_page(width=pw, height=ph)
    page.insert_image(rect, stream=img_bytes)


def save_pil_image_to_path(
    img: Image.Image,
    dest_path: str,
    quality: int = 92,
    max_size: Optional[Tuple[int, int]] = None,
) -> Tuple[bool, str, str]:
    """Bellekteki Pillow görüntüsünü uzantıya göre görsel dosyası veya tek sayfa A4 PDF olarak kaydeder."""
    if img is None:
        return False, "", "Kaydedilecek görsel bulunamadı."
    if not dest_path:
        return False, "", "Hedef dosya yolu belirtilmedi."

    abs_dest = os.path.abspath(dest_path)
    ext = os.path.splitext(abs_dest)[1].lower()
    parent = os.path.dirname(abs_dest)
    if parent:
        os.makedirs(parent, exist_ok=True)

    work = img.copy()
    if max_size and len(max_size) == 2 and max_size[0] > 0 and max_size[1] > 0:
        work.thumbnail((int(max_size[0]), int(max_size[1])), _RESAMPLE_LANCZOS)

    if ext == ".pdf":
        if fitz is None:
            return False, "", "PyMuPDF kütüphanesi kullanılamıyor."
        pdf_doc = fitz.open()
        try:
            _insert_pil_page_into_pdf(pdf_doc, work, fit_page="a4", margin_pt=24.0)
            pdf_doc.save(abs_dest, garbage=3, deflate=True)
            return True, abs_dest, ""
        except Exception as exc:
            return False, "", f"PDF oluşturulamadı: {exc}"
        finally:
            pdf_doc.close()

    pil_fmt = _EXT_TO_PIL_FMT.get(ext)
    if not pil_fmt:
        return False, "", f"Desteklenmeyen hedef görsel uzantısı: {ext or '(yok)'}"

    eff_q = max(1, min(100, int(quality or 92)))
    prepared = prepare_pil_image_for_format(work, pil_fmt)
    save_kwargs = {}
    if pil_fmt == "JPEG":
        save_kwargs = {"quality": eff_q, "optimize": True}
    elif pil_fmt == "WEBP":
        save_kwargs = {"quality": eff_q}
    elif pil_fmt == "ICO":
        max_dim = max(prepared.width, prepared.height)
        sizes = [(s, s) for s in _ICO_STANDARD_SIZES if s <= max_dim]
        if not sizes:
            s_val = max(16, min(256, max_dim))
            sizes = [(s_val, s_val)]
        save_kwargs = {"sizes": sizes}

    try:
        prepared.save(abs_dest, format=pil_fmt, **save_kwargs)
        return True, abs_dest, ""
    except Exception as exc:
        return False, "", f"Görsel kaydedilemedi: {exc}"


def convert_image_file(
    src_path: str,
    dest_path: str,
    quality: int = 92,
    max_size: Optional[Tuple[int, int]] = None,
) -> Tuple[bool, str, str]:
    """Diskteki bir görseli EXIF yönelimini düzelterek hedef görsel biçimine veya tek sayfa PDF'e çevirir."""
    if not src_path or not os.path.isfile(src_path):
        return False, "", f"Kaynak görsel bulunamadı: {src_path}"
    if not dest_path:
        return False, "", "Hedef dosya yolu belirtilmedi."

    abs_src = os.path.abspath(src_path)
    abs_dest = os.path.abspath(dest_path)
    ext = os.path.splitext(abs_dest)[1].lower()
    try:
        if ext == ".pdf":
            with Image.open(abs_src) as raw_img:
                is_mp = is_multipage_document_image(raw_img)
            if is_mp:
                ok, _pages, err = convert_images_to_pdf([abs_src], abs_dest, fit_page="a4", max_size=max_size)
                return (ok, abs_dest if ok else "", err)
        with Image.open(abs_src) as raw_img:
            transposed = ImageOps.exif_transpose(raw_img)
            if _same_path(abs_src, abs_dest):
                parent = os.path.dirname(abs_dest) or "."
                fd, tmp_path = tempfile.mkstemp(prefix=".ib_img_", suffix=ext, dir=parent)
                os.close(fd)
                try:
                    ok, _p, err = save_pil_image_to_path(transposed, tmp_path, quality=quality, max_size=max_size)
                    if not ok:
                        return False, "", err
                    os.replace(tmp_path, abs_dest)
                    return True, abs_dest, ""
                finally:
                    if os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass
            return save_pil_image_to_path(transposed, abs_dest, quality=quality, max_size=max_size)
    except Exception as exc:
        return False, "", f"Görsel okunamadı: {exc}"


def convert_images_to_pdf(
    image_paths: List[str],
    dest_pdf_path: str,
    fit_page: str = "a4",
    margin_pt: float = 24.0,
    title: str = "",
    max_size: Optional[Tuple[int, int]] = None,
) -> Tuple[bool, int, str]:
    """Bir veya daha fazla görseli (çok sayfalı TIFF dahil) verilen sırada tek bir PDF dosyasında birleştirir."""
    if fitz is None:
        return False, 0, "PyMuPDF kütüphanesi kullanılamıyor."
    if not dest_pdf_path:
        return False, 0, "Hedef PDF dosya yolu belirtilmedi."
    cleaned = [str(p or "").strip() for p in (image_paths or []) if str(p or "").strip()]
    if not cleaned:
        return False, 0, "PDF oluşturmak için en az bir görsel seçilmelidir."

    parent = os.path.dirname(os.path.abspath(dest_pdf_path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    pdf_doc = fitz.open()
    added = 0
    try:
        for src in cleaned:
            if not os.path.isfile(src):
                return False, 0, f"Görsel bulunamadı: {os.path.basename(src)}"
            with Image.open(src) as raw_img:
                for page_img in iter_image_pages(raw_img):
                    if max_size and len(max_size) == 2 and max_size[0] > 0 and max_size[1] > 0:
                        page_img.thumbnail((int(max_size[0]), int(max_size[1])), _RESAMPLE_LANCZOS)
                    _insert_pil_page_into_pdf(pdf_doc, page_img, fit_page=fit_page, margin_pt=margin_pt)
                    added += 1
        pdf_doc.set_metadata({
            "title": str(title or os.path.splitext(os.path.basename(dest_pdf_path))[0] or "Görseller"),
            "creator": "Intelligent Backup Image-to-PDF",
        })
        pdf_doc.save(dest_pdf_path, garbage=3, deflate=True)
        return True, added, ""
    except Exception as exc:
        return False, 0, f"Görsellerden PDF oluşturulamadı: {exc}"
    finally:
        pdf_doc.close()


def export_image_ocr_to_text(
    src_path: str,
    dest_txt_path: str,
    preferred_lang: str = "tr-TR",
    pil_image: Optional[Image.Image] = None,
) -> Tuple[bool, int, str, str]:
    """Görsel üzerindeki yazıları Windows yerleşik Türkçe OCR ile okuyup UTF-8 .txt dosyasına kaydeder."""
    if not dest_txt_path:
        return False, 0, "", "Hedef metin (.txt) dosya yolu belirtilmedi."
    try:
        if pil_image is not None:
            pages = [pil_image]
        else:
            if not src_path or not os.path.isfile(src_path):
                return False, 0, "", f"Kaynak görsel bulunamadı: {src_path}"
            with Image.open(src_path) as raw_img:
                pages = iter_image_pages(raw_img)
        if len(pages) == 1:
            res = run_windows_ocr_on_image(pages[0], preferred_lang=preferred_lang)
            if not res.ok:
                return False, 0, "", res.error or "OCR işlemi başarısız oldu."
            combined_text = res.text
            total_chars = int(res.char_count)
            lang_tag = str(res.language_tag or "")
        else:
            sections: List[str] = []
            total_chars = 0
            lang_tag = ""
            ok_any = False
            last_err = ""
            for p_idx, page_img in enumerate(pages, start=1):
                res = run_windows_ocr_on_image(page_img, preferred_lang=preferred_lang)
                if res.ok:
                    ok_any = True
                    total_chars += int(res.char_count)
                    if not lang_tag and res.language_tag:
                        lang_tag = str(res.language_tag)
                    sections.append(f"--- Sayfa {p_idx} ---\n{res.text}")
                else:
                    last_err = res.error or "OCR işlemi başarısız oldu."
                    sections.append(f"--- Sayfa {p_idx} ---\n[OCR okunamadı: {last_err}]")
            if not ok_any:
                return False, 0, "", last_err or "OCR işlemi başarısız oldu."
            combined_text = "\n\n".join(sections)
        parent = os.path.dirname(os.path.abspath(dest_txt_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(dest_txt_path, "w", encoding="utf-8") as fh:
            fh.write(combined_text + ("\n" if combined_text and not combined_text.endswith("\n") else ""))
        return True, total_chars, lang_tag, ""
    except Exception as exc:
        return False, 0, "", f"OCR metin aktarımı başarısız: {exc}"
