"""PDF varlık çıkarımı ve salt-okunur dışa aktarma yardımcıları (küçük resim, PNG, sayfa çıkarımı, notlar, ekler, görseller)."""

from dataclasses import dataclass
import os
import re
from typing import List, Tuple
from PIL import Image

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI

_ANNOT_TYPE_LABELS = {
    "Text": "Not",
    "Highlight": "Vurgu",
    "Underline": "Altı Çizili",
    "StrikeOut": "Üstü Çizili",
    "Squiggly": "Dalgalı Çizgi",
    "FreeText": "Metin Kutusu",
    "Caret": "İmleç Notu",
    "Stamp": "Damga",
    "Ink": "Çizim",
    "Square": "Kutu",
    "Circle": "Daire",
    "Line": "Çizgi",
    "Popup": "Açılır Not",
}


@dataclass(frozen=True)
class PdfAnnotationInfo:
    """PDF içindeki bir açıklama/yorum (Sticky Note, Highlight, FreeText vb.) kaydını temsil eder."""

    page_index: int
    annot_type: str
    author: str
    content: str
    modified: str
    rect_pt: Tuple[float, float, float, float]


@dataclass(frozen=True)
class PdfEmbeddedFileInfo:
    """PDF içine gömülü bir ek dosyanın (EmbeddedFiles) özet metadata kaydıdır."""

    name: str
    filename: str
    size_bytes: int
    desc: str


@dataclass(frozen=True)
class PdfImageAsset:
    """PDF belgesindeki gömülü görsel varlığını (UdfLightboxDialog uyumlu alanlarla) temsil eder."""

    image_id: str
    page_index: int
    xref: int
    width: int
    height: int
    mime_ext: str
    size_bytes: int
    data_bytes: bytes


def _format_pdf_mod_date(raw_date: str) -> str:
    """PDF tarih dizgesini (D:YYYYMMDDHHmmSS...) okunabilir DD.MM.YYYY HH:MM biçimine çevirir."""
    raw = str(raw_date or "").strip()
    if not raw:
        return ""
    m = re.search(r"(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?", raw)
    if not m:
        return raw[:19]
    yr, mo, dy, hh, mm = m.groups()
    if hh and mm:
        return f"{dy}.{mo}.{yr} {hh}:{mm}"
    return f"{dy}.{mo}.{yr}"


def render_pdf_thumbnail(
    engine,
    page_index: int,
    max_width: int = 124,
    rotation: int = 0,
    theme_key: str = "white",
) -> Image.Image:
    """Belirtilen sayfanın önbelleği kirletmeyen küçük önizleme (thumbnail) görselini üretir."""
    if engine is None:
        raise RuntimeError("PDF motoru kullanılabilir değil.")
    info = engine.get_page_info(page_index)
    w_pt = info.height_pt if (int(rotation) % 360) in (90, 270) else info.width_pt
    target_w = max(48, int(max_width))
    # Hedef genişlik için uygun yakınlaştırma oranını hesapla (en düşük 36 DPI motor sınırı içinde)
    desired_dpi = max(36.0, min(96.0, (target_w * 72.0) / max(1.0, float(w_pt))))
    zoom_f = desired_dpi / float(DEFAULT_PDF_BASE_DPI)
    img = engine.render_page_image(
        page_index,
        zoom=zoom_f,
        rotation=rotation,
        theme_key=theme_key,
        use_cache=False,
    )
    if img.width > target_w:
        new_h = max(1, int(round(img.height * (target_w / float(img.width)))))
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
        img = img.resize((target_w, new_h), resample)
    return img


def export_pdf_page_to_png(
    engine,
    page_index: int,
    dest_path: str,
    dpi: float = 200.0,
    rotation: int = 0,
    theme_key: str = "white",
) -> bool:
    """Tek bir PDF sayfasını belirtilen DPI değerinde PNG dosyası olarak kaydeder."""
    if engine is None or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    zoom_f = max(72.0, min(400.0, float(dpi))) / float(DEFAULT_PDF_BASE_DPI)
    img = engine.render_page_image(
        page_index,
        zoom=zoom_f,
        rotation=rotation,
        theme_key=theme_key,
        use_cache=False,
    )
    try:
        img.save(dest_path, format="PNG")
        return True
    except Exception:
        return False


def extract_pdf_page_to_file(engine, page_index: int, dest_path: str) -> bool:
    """Tek bir sayfayı orijinal dosyaya dokunmadan yeni bir PDF dosyası olarak kaydeder."""
    if fitz is None or engine is None or not dest_path:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    idx = int(page_index)
    with engine._lock:
        src_doc = getattr(engine, "_doc", None)
        if src_doc is None or getattr(engine, "_closed", False) or not (0 <= idx < src_doc.page_count):
            return False
        new_doc = fitz.open()
        try:
            new_doc.insert_pdf(src_doc, from_page=idx, to_page=idx)
            new_doc.save(dest_path, garbage=3, deflate=True)
            return True
        except Exception:
            return False
        finally:
            try:
                new_doc.close()
            except Exception:
                pass


def get_pdf_annotations(engine) -> List[PdfAnnotationInfo]:
    """Belgedeki tüm sayfa açıklamalarını ve yorumlarını (yazar, tarih, içerik, koordinat) döndürür."""
    if engine is None:
        return []
    out: List[PdfAnnotationInfo] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False) or (doc.needs_pass and not engine.is_authenticated):
            return []
        for p_idx in range(int(doc.page_count or 0)):
            page = doc.load_page(p_idx)
            try:
                annots = list(page.annots() or ())
            except Exception:
                continue
            for annot in annots:
                try:
                    raw_type = str((annot.type or ("", ""))[1] or "Not")
                except Exception:
                    raw_type = "Not"
                if raw_type == "Popup":
                    continue
                label = _ANNOT_TYPE_LABELS.get(raw_type, raw_type)
                info = getattr(annot, "info", {}) or {}
                author = str(info.get("title") or "").strip()
                content = str(info.get("content") or "").strip()
                modified = _format_pdf_mod_date(str(info.get("modDate") or ""))
                try:
                    r = annot.rect
                    rect_pt = (float(r.x0), float(r.y0), float(r.x1), float(r.y1))
                except Exception:
                    rect_pt = (0.0, 0.0, 0.0, 0.0)
                if not content and raw_type in ("Highlight", "Underline", "StrikeOut", "Squiggly"):
                    try:
                        content = re.sub(r"\s+", " ", str(page.get_textbox(annot.rect) or "")).strip()
                    except Exception:
                        content = ""
                out.append(
                    PdfAnnotationInfo(
                        page_index=p_idx,
                        annot_type=label,
                        author=author,
                        content=content,
                        modified=modified,
                        rect_pt=rect_pt,
                    )
                )
    return out


def list_pdf_embedded_files(engine) -> List[PdfEmbeddedFileInfo]:
    """PDF içine gömülü tüm ek dosyaları (EmbeddedFiles) metadata bilgileriyle listeler."""
    if engine is None:
        return []
    out: List[PdfEmbeddedFileInfo] = []
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False) or (doc.needs_pass and not engine.is_authenticated):
            return []
        try:
            names = list(doc.embfile_names() or ())
        except Exception:
            return []
        for name in names:
            try:
                info = doc.embfile_info(name) or {}
            except Exception:
                info = {}
            fname = str(info.get("filename") or info.get("ufilename") or name or "").strip()
            sz = int(info.get("size") or info.get("length") or 0)
            desc = str(info.get("desc") or "").strip()
            out.append(PdfEmbeddedFileInfo(name=str(name), filename=fname or str(name), size_bytes=sz, desc=desc))
    return out


def extract_pdf_embedded_file_bytes(engine, name: str) -> bytes:
    """Belirtilen gömülü ek dosyanın ham bayt içeriğini döndürür."""
    if engine is None or not name:
        return b""
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False) or (doc.needs_pass and not engine.is_authenticated):
            return b""
        try:
            data = doc.embfile_get(name)
            return bytes(data) if data else b""
        except Exception:
            return b""


def extract_pdf_embedded_file_to_path(engine, name: str, dest_path: str) -> bool:
    """Belirtilen gömülü ek dosyayı hedef disk yoluna kaydeder."""
    if not dest_path:
        return False
    raw = extract_pdf_embedded_file_bytes(engine, name)
    if not raw:
        return False
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    try:
        with open(dest_path, "wb") as fp:
            fp.write(raw)
        return True
    except OSError:
        return False


def list_pdf_embedded_images(engine, max_images: int = 200) -> List[PdfImageAsset]:
    """PDF belgesindeki gömülü görselleri xref bazında tekilleştirip PdfImageAsset listesi döndürür."""
    if engine is None:
        return []
    assets: List[PdfImageAsset] = []
    seen_xrefs = set()
    limit = max(1, int(max_images))
    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False) or (doc.needs_pass and not engine.is_authenticated):
            return []
        for p_idx in range(int(doc.page_count or 0)):
            page = doc.load_page(p_idx)
            try:
                imgs = page.get_images(full=True) or ()
            except Exception:
                continue
            for img_tuple in imgs:
                if len(assets) >= limit:
                    return assets
                xref = int(img_tuple[0]) if img_tuple else 0
                if xref <= 0 or xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    extracted = doc.extract_image(xref) or {}
                except Exception:
                    continue
                raw = extracted.get("image") or b""
                if not raw:
                    continue
                ext_raw = str(extracted.get("ext") or "png").strip().lower().lstrip(".")
                mime_ext = f".{ext_raw}" if ext_raw else ".png"
                idx_no = len(assets) + 1
                assets.append(
                    PdfImageAsset(
                        image_id=f"img_{idx_no:02d}",
                        page_index=p_idx,
                        xref=xref,
                        width=int(extracted.get("width") or 0),
                        height=int(extracted.get("height") or 0),
                        mime_ext=mime_ext,
                        size_bytes=len(raw),
                        data_bytes=bytes(raw),
                    )
                )
    return assets


def extract_all_pdf_images_to_dir(engine, dest_dir: str) -> Tuple[int, List[str]]:
    """PDF belgesindeki tüm gömülü görselleri hedef klasöre çakışmasız adlarla çıkarır."""
    if engine is None or not dest_dir:
        return 0, []
    assets = list_pdf_embedded_images(engine)
    if not assets:
        return 0, []
    os.makedirs(dest_dir, exist_ok=True)
    saved_paths: List[str] = []
    for idx, asset in enumerate(assets, start=1):
        ext = asset.mime_ext if str(asset.mime_ext or "").startswith(".") else ".png"
        out_path = os.path.join(dest_dir, f"pdf_gorsel_{idx:02d}{ext}")
        try:
            with open(out_path, "wb") as fp:
                fp.write(asset.data_bytes)
            saved_paths.append(out_path)
        except OSError:
            continue
    return len(saved_paths), saved_paths
