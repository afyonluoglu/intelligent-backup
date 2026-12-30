"""İki modlu PDF karşılaştırma motoru: Metin Farkı (PDF↔PDF/DOCX/UDF) ve piksel tabanlı Görsel Sayfa Farkı."""

from dataclasses import dataclass, field
import difflib
import os
import re
from typing import List, Optional, Tuple
from PIL import Image, ImageChops, ImageDraw

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI, PdfEngineDocument
from ib_core.ib_src_content import decode_text_bytes, extract_docx_paragraphs
from ib_core.ib_udf_parser import extract_udf_text


@dataclass
class PdfTextDiffRow:
    """Metin karşılaştırma tablosundaki tek bir satır farkı kaydını temsil eder."""

    op: str  # "equal", "delete", "insert", "replace"
    old_idx: Optional[int]
    new_idx: Optional[int]
    old_text: str
    new_text: str
    page_label: str = ""


@dataclass
class PdfTextDiffReport:
    """İki belge (PDF↔PDF, PDF↔DOCX, PDF↔UDF) arasındaki metin farkı özet raporudur."""

    old_path: str
    new_path: str
    rows: List[PdfTextDiffRow] = field(default_factory=list)
    added: int = 0
    deleted: int = 0
    modified: int = 0
    equal: int = 0
    error: str = ""

    @property
    def has_changes(self) -> bool:
        """Raporda herhangi bir eklenen, silinen veya değişen satır olup olmadığını döndürür."""
        return bool(self.added or self.deleted or self.modified)


@dataclass
class PdfVisualPageDiff:
    """İki PDF sürümünün tek bir sayfası için piksel tabanlı görsel fark sonucunu taşır."""

    page_index: int
    has_diff: bool = False
    diff_ratio: float = 0.0
    diff_boxes: List[Tuple[int, int, int, int]] = field(default_factory=list)
    old_image: Optional[Image.Image] = None
    new_image: Optional[Image.Image] = None
    diff_overlay: Optional[Image.Image] = None
    error: str = ""


def extract_document_paragraphs_for_pdf_diff(file_path: str) -> Tuple[List[Tuple[str, str]], str]:
    """Verilen PDF, DOCX, UDF veya metin dosyasını (konum_etiketi, satır) listesine dönüştürür."""
    norm = os.path.normpath(str(file_path or ""))
    if not norm or not os.path.isfile(norm):
        return [], ""
    low = norm.lower()
    items: List[Tuple[str, str]] = []
    try:
        if low.endswith(".pdf"):
            with PdfEngineDocument(norm, cache_max_items=1, cache_max_mb=8) as doc:
                if doc.error:
                    return [], doc.error
                if doc.needs_password:
                    return [], "Şifre korumalı PDF karşılaştırılamadı."
                for p_idx in range(doc.page_count):
                    txt = doc.get_page_text(p_idx)
                    for line in txt.splitlines():
                        cleaned = line.strip()
                        if cleaned:
                            items.append((f"S{p_idx + 1}", cleaned))
            return items, ""
        if low.endswith(".docx"):
            paras = extract_docx_paragraphs(norm)
            if paras is None:
                return [], "DOCX içeriği okunamadı."
            for idx, para in enumerate(paras, start=1):
                cleaned = str(para or "").strip()
                if cleaned:
                    items.append((f"P{idx}", cleaned))
            return items, ""
        if low.endswith(".udf"):
            raw_txt = extract_udf_text(norm)
            if raw_txt is None:
                return [], "UDF içeriği okunamadı."
            for idx, line in enumerate(raw_txt.splitlines(), start=1):
                cleaned = line.strip()
                if cleaned:
                    items.append((f"P{idx}", cleaned))
            return items, ""
        with open(norm, "rb") as fp:
            txt, _enc = decode_text_bytes(fp.read())
        for idx, line in enumerate(txt.splitlines(), start=1):
            cleaned = line.strip()
            if cleaned:
                items.append((f"L{idx}", cleaned))
        return items, ""
    except Exception as exc:
        return [], f"Dosya okunamadı: {exc}"


def compute_word_inline_spans(
    old_text: str, new_text: str
) -> Tuple[List[Tuple[int, int]], List[Tuple[int, int]]]:
    """İki satır arasındaki kelime düzeyinde silinen ve eklenen karakter aralıklarını hesaplar."""
    old_toks = re.findall(r"\S+|\s+", str(old_text or ""))
    new_toks = re.findall(r"\S+|\s+", str(new_text or ""))
    old_offsets: List[int] = []
    pos = 0
    for tok in old_toks:
        old_offsets.append(pos)
        pos += len(tok)
    new_offsets: List[int] = []
    pos = 0
    for tok in new_toks:
        new_offsets.append(pos)
        pos += len(tok)

    del_spans: List[Tuple[int, int]] = []
    ins_spans: List[Tuple[int, int]] = []
    sm = difflib.SequenceMatcher(None, old_toks, new_toks, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace") and i2 > i1:
            s_off = old_offsets[i1]
            e_off = old_offsets[i2 - 1] + len(old_toks[i2 - 1])
            del_spans.append((s_off, e_off))
        if tag in ("insert", "replace") and j2 > j1:
            s_off = new_offsets[j1]
            e_off = new_offsets[j2 - 1] + len(new_toks[j2 - 1])
            ins_spans.append((s_off, e_off))
    return del_spans, ins_spans


def compute_pdf_text_diff(old_path: str, new_path: str) -> PdfTextDiffReport:
    """İki belge (PDF↔PDF, PDF↔DOCX, PDF↔UDF) arasında satır ve kelime bazlı fark raporu üretir."""
    old_items, old_err = extract_document_paragraphs_for_pdf_diff(old_path) if old_path else ([], "")
    new_items, new_err = extract_document_paragraphs_for_pdf_diff(new_path) if new_path else ([], "")
    if old_err or new_err:
        return PdfTextDiffReport(
            old_path=old_path,
            new_path=new_path,
            error=old_err or new_err,
        )

    old_texts = [t for _lbl, t in old_items]
    new_texts = [t for _lbl, t in new_items]
    rows: List[PdfTextDiffRow] = []
    added = deleted = modified = equal = 0

    sm = difflib.SequenceMatcher(None, old_texts, new_texts, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                lbl = new_items[j1 + k][0] or old_items[i1 + k][0]
                rows.append(PdfTextDiffRow("equal", i1 + k, j1 + k, old_texts[i1 + k], new_texts[j1 + k], lbl))
                equal += 1
        elif tag == "delete":
            for i in range(i1, i2):
                rows.append(PdfTextDiffRow("delete", i, None, old_texts[i], "", old_items[i][0]))
                deleted += 1
        elif tag == "insert":
            for j in range(j1, j2):
                rows.append(PdfTextDiffRow("insert", None, j, "", new_texts[j], new_items[j][0]))
                added += 1
        elif tag == "replace":
            pair_count = min(i2 - i1, j2 - j1)
            for k in range(pair_count):
                lbl = new_items[j1 + k][0] or old_items[i1 + k][0]
                rows.append(PdfTextDiffRow("replace", i1 + k, j1 + k, old_texts[i1 + k], new_texts[j1 + k], lbl))
                modified += 1
            for i in range(i1 + pair_count, i2):
                rows.append(PdfTextDiffRow("delete", i, None, old_texts[i], "", old_items[i][0]))
                deleted += 1
            for j in range(j1 + pair_count, j2):
                rows.append(PdfTextDiffRow("insert", None, j, "", new_texts[j], new_items[j][0]))
                added += 1

    return PdfTextDiffReport(
        old_path=old_path,
        new_path=new_path,
        rows=rows,
        added=added,
        deleted=deleted,
        modified=modified,
        equal=equal,
    )


def format_pdf_diff_summary(report: PdfTextDiffReport) -> str:
    """Metin farkı raporunu kullanıcı dostu tek satırlık Türkçe özete dönüştürür."""
    if report.error:
        return f"⚠️ Hata: {report.error}"
    if not report.has_changes:
        return f"✅ Metin içeriği özdeş ({report.equal} satır aynı)"
    return (
        f"⚖️ +{report.added} eklenen  •  −{report.deleted} silinen  •  "
        f"~{report.modified} değişen  •  {report.equal} aynı"
    )


def get_pdf_visual_page_count(old_path: str, new_path: str) -> int:
    """İki PDF dosyasının maksimum sayfa sayısını döndürür."""
    max_pages = 0
    for path in (old_path, new_path):
        if path and str(path).lower().endswith(".pdf") and os.path.isfile(path):
            try:
                with PdfEngineDocument(path, cache_max_items=1, cache_max_mb=4) as doc:
                    if not doc.error and not doc.needs_password:
                        max_pages = max(max_pages, int(doc.page_count or 0))
            except Exception:
                continue
    return max_pages


def _group_dirty_cells(
    dirty_cells: List[Tuple[int, int]], cell_size: int, max_w: int, max_h: int
) -> List[Tuple[int, int, int, int]]:
    """Bitişik değişen ızgara hücrelerini birleştirilmiş dikdörtgen kutulara (x0, y0, x1, y1) dönüştürür."""
    cell_set = set(dirty_cells)
    visited = set()
    boxes: List[Tuple[int, int, int, int]] = []
    for cell in dirty_cells:
        if cell in visited:
            continue
        stack = [cell]
        visited.add(cell)
        min_gx = max_gx = cell[0]
        min_gy = max_gy = cell[1]
        while stack:
            gx, gy = stack.pop()
            min_gx = min(min_gx, gx)
            max_gx = max(max_gx, gx)
            min_gy = min(min_gy, gy)
            max_gy = max(max_gy, gy)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nb = (gx + dx, gy + dy)
                    if nb in cell_set and nb not in visited:
                        visited.add(nb)
                        stack.append(nb)
        x0 = max(0, min_gx * cell_size - 2)
        y0 = max(0, min_gy * cell_size - 2)
        x1 = min(max_w, (max_gx + 1) * cell_size + 2)
        y1 = min(max_h, (max_gy + 1) * cell_size + 2)
        boxes.append((x0, y0, x1, y1))
    boxes.sort(key=lambda b: (b[1], b[0]))
    return boxes


def _render_single_page_rgb(path: str, page_index: int, zoom_f: float) -> Optional[Image.Image]:
    """Belirtilen PDF sayfasını beyaz temalı RGB PIL görseli olarak önbelleksiz çizer."""
    if not path or not str(path).lower().endswith(".pdf") or not os.path.isfile(path):
        return None
    with PdfEngineDocument(path, cache_max_items=1, cache_max_mb=8) as doc:
        if doc.error or doc.needs_password or not (0 <= page_index < doc.page_count):
            return None
        return doc.render_page_image(page_index, zoom=zoom_f, theme_key="white", use_cache=False)


def compute_pdf_visual_page_diff(
    old_path: str,
    new_path: str,
    page_index: int = 0,
    dpi: float = 110.0,
    grid_cell: int = 24,
    diff_threshold: int = 28,
) -> PdfVisualPageDiff:
    """İki PDF sürümünün aynı sayfasını piksel düzeyinde kıyaslayıp kırmızı kutulu görsel fark üretir."""
    zoom_f = max(0.5, min(2.0, float(dpi) / float(DEFAULT_PDF_BASE_DPI)))
    try:
        img_old = _render_single_page_rgb(old_path, page_index, zoom_f)
        img_new = _render_single_page_rgb(new_path, page_index, zoom_f)
    except Exception as exc:
        return PdfVisualPageDiff(page_index=page_index, error=f"Sayfa çizilemedi: {exc}")

    if img_old is None and img_new is None:
        return PdfVisualPageDiff(page_index=page_index, error="Karşılaştırılacak sayfa bulunamadı.")

    max_w = max(img_old.width if img_old else 0, img_new.width if img_new else 0, 1)
    max_h = max(img_old.height if img_old else 0, img_new.height if img_new else 0, 1)

    canvas_old = Image.new("RGB", (max_w, max_h), (255, 255, 255))
    if img_old is not None:
        canvas_old.paste(img_old, (0, 0))
    canvas_new = Image.new("RGB", (max_w, max_h), (255, 255, 255))
    if img_new is not None:
        canvas_new.paste(img_new, (0, 0))

    diff_gray = ImageChops.difference(canvas_old, canvas_new).convert("L")
    cell = max(8, int(grid_cell))
    thresh = max(1, int(diff_threshold))
    cols = (max_w + cell - 1) // cell
    rows = (max_h + cell - 1) // cell

    dirty_cells: List[Tuple[int, int]] = []
    for gy in range(rows):
        y0 = gy * cell
        y1 = min(max_h, y0 + cell)
        for gx in range(cols):
            x0 = gx * cell
            x1 = min(max_w, x0 + cell)
            patch = diff_gray.crop((x0, y0, x1, y1))
            _mn, mx = patch.getextrema()
            if mx >= thresh:
                dirty_cells.append((gx, gy))

    boxes = _group_dirty_cells(dirty_cells, cell, max_w, max_h) if dirty_cells else []
    diff_ratio = (len(dirty_cells) / float(max(1, cols * rows))) if dirty_cells else 0.0

    overlay = canvas_new.convert("RGBA")
    if boxes:
        hl_layer = Image.new("RGBA", overlay.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(hl_layer)
        for x0, y0, x1, y1 in boxes:
            draw.rectangle((x0, y0, x1, y1), fill=(239, 68, 68, 52), outline=(239, 68, 68, 235), width=2)
        overlay = Image.alpha_composite(overlay, hl_layer)

    return PdfVisualPageDiff(
        page_index=page_index,
        has_diff=bool(boxes),
        diff_ratio=round(diff_ratio, 4),
        diff_boxes=boxes,
        old_image=canvas_old,
        new_image=canvas_new,
        diff_overlay=overlay.convert("RGB"),
    )
