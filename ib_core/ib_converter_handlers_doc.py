"""UI'sız saf Python belge dönüştürücü sarmalayıcıları (DOCX, UDF, PDF, Markdown, HTML)."""

import csv
from html.parser import HTMLParser
import os
import re
import tempfile
from typing import List, Tuple

from ib_core.ib_converter_models import ConversionResult, ConvertOptions
from ib_core.ib_doc_pdf_export import (
    export_docx_to_pdf_file,
    export_html_file_to_pdf,
    export_markdown_file_to_pdf,
)
from ib_core.ib_docx_export import export_docx_to_html_file, export_docx_to_markdown_file
from ib_core.ib_docx_rich_models import DocxRichParagraph, DocxRichTable
from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_core.ib_docx_to_udf import convert_docx_to_udf_file
from ib_core.ib_pdf_engine import PdfEngineDocument as PdfEngine
from ib_core.ib_pdf_ocr import detect_scanned_pdf, ocr_pdf_page
from ib_core.ib_pdf_ops import (
    export_pdf_pages_to_images,
    export_pdf_to_markdown,
    export_pdf_to_text,
    export_table_to_csv,
    extract_pdf_page_tables,
    parse_pdf_page_ranges,
    redact_pdf_to_file,
    split_pdf_pages_to_file,
)
from ib_core.ib_udf_export import (
    export_udf_as_docx,
    export_udf_as_markdown,
    export_udf_printable_html,
    export_udf_table_to_csv,
    iter_udf_tables,
)
from ib_core.ib_udf_parser import parse_udf_document
from ib_core.ib_udf_pdf_export import export_udf_to_pdf
from ib_core.ib_udf_redactor import RedactionOptions, redact_udf_document


def _ok(src: str, outputs: List[str], route_desc: str, message: str = "") -> ConversionResult:
    """Başarılı dönüşüm için standart ConversionResult nesnesi üretir."""
    return ConversionResult(
        ok=True,
        sources=(os.path.abspath(src),),
        outputs=tuple(os.path.abspath(p) for p in outputs),
        status="converted",
        route_desc=route_desc,
        message=message,
    )


def _fail(src: str, route_desc: str, error: str) -> ConversionResult:
    """Başarısız dönüşüm için standart ConversionResult nesnesi üretir."""
    return ConversionResult(
        ok=False,
        sources=(os.path.abspath(src),) if src else (),
        outputs=(),
        status="failed",
        route_desc=route_desc,
        error=str(error or "Dönüşüm başarısız."),
    )


def _ensure_parent_dir(file_path: str) -> None:
    """Hedef dosya yolunun üst klasörünü yoksa oluşturur."""
    parent = os.path.dirname(os.path.abspath(file_path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def _write_utf8_text(dest_path: str, content: str) -> str:
    """Verilen metni UTF-8 olarak hedef dosyaya yazar."""
    _ensure_parent_dir(dest_path)
    with open(dest_path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return os.path.abspath(dest_path)


def _numbered_csv_path(dest_path: str, suffix: str) -> str:
    """Çoklu tablo çıktısı için temel CSV yoluna sonek ekleyerek benzersiz dosya adı üretir."""
    base_dir = os.path.dirname(os.path.abspath(dest_path))
    stem, ext = os.path.splitext(os.path.basename(dest_path))
    return os.path.join(base_dir, f"{stem}_{suffix}{ext or '.csv'}")


def _select_tables(tables: list, table_index: str) -> List[Tuple[int, object]]:
    """table_index ('all' veya 1-tabanlı numara) değerine göre dışa aktarılacak tabloları seçer."""
    raw = str(table_index or "all").strip().lower()
    if raw in ("", "all", "*"):
        return list(enumerate(tables, start=1))
    try:
        idx = int(raw)
    except ValueError as exc:
        raise ValueError(f"Geçersiz --table-index değeri: '{table_index}'. 'all' veya 1-{len(tables)} arası sayı girin.") from exc
    if idx < 1 or idx > len(tables):
        raise ValueError(f"Tablo numarası 1-{len(tables)} aralığında olmalıdır: {idx}")
    return [(idx, tables[idx - 1])]


def _resolve_pdf_page_indices(eng: PdfEngine, pages_spec: str) -> List[int]:
    """PDF sayfa aralığı dizesini 0-tabanlı indeks listesine çevirir; boşsa tüm sayfaları döndürür."""
    total = int(eng.page_count or 0)
    raw = str(pages_spec or "").strip()
    if not raw:
        return list(range(total))
    return parse_pdf_page_ranges(raw, total)


def _should_use_pdf_ocr(eng: PdfEngine, options: ConvertOptions) -> bool:
    """--ocr veya --ocr-auto (taralı PDF algılama) seçeneğine göre OCR gerekip gerekmediğini döndürür."""
    if getattr(options, "ocr", False):
        return True
    if getattr(options, "ocr_auto", False):
        return bool(detect_scanned_pdf(eng).is_scanned)
    return False


def _ocr_pdf_pages_to_sections(
    eng: PdfEngine,
    indices: List[int],
    dpi: int,
    lang: str,
) -> Tuple[bool, List[Tuple[int, str]], str]:
    """Belirtilen PDF sayfalarına Windows yerleşik OCR uygulayıp (sayfa_no, metin) listesi döndürür."""
    sections: List[Tuple[int, str]] = []
    eff_dpi = max(150, min(300, int(dpi or 200)))
    for idx in indices:
        res = ocr_pdf_page(eng, idx, dpi=eff_dpi, preferred_lang=lang or "tr-TR")
        if not res.ok:
            return False, [], res.error or f"Sayfa {idx + 1} OCR hatası."
        sections.append((idx + 1, res.text or ""))
    return True, sections, ""


def _cell_plain_text(cell) -> str:
    """DocxRichCell içindeki paragraf ve alt tablo metinlerini tek satırlık temiz metne çevirir."""
    parts: List[str] = []
    blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
    for blk in blocks:
        if isinstance(blk, DocxRichTable):
            for sub_row in (getattr(blk, "rows", ()) or ()):
                row_txt = " | ".join(_cell_plain_text(sc) for sc in sub_row if _cell_plain_text(sc))
                if row_txt:
                    parts.append(row_txt)
        else:
            txt = (getattr(blk, "plain_text", "") or "").strip()
            if not txt:
                txt = "".join((getattr(r, "text", "") or "") for r in (getattr(blk, "runs", ()) or ())).strip()
            if txt:
                parts.append(txt)
    return " ".join(" ".join(parts).replace("\t", " ").splitlines()).strip()


def _collect_docx_tables(elements) -> List[DocxRichTable]:
    """DOCX öğe listesindeki tüm üst düzey ve iç içe tabloları sırayla toplar."""
    found: List[DocxRichTable] = []

    def _walk(tbl: DocxRichTable) -> None:
        found.append(tbl)
        for row in (getattr(tbl, "rows", ()) or ()):
            for cell in row:
                for blk in (getattr(cell, "blocks", None) or ()):
                    if isinstance(blk, DocxRichTable):
                        _walk(blk)

    for el in (elements or ()):
        if isinstance(el, DocxRichTable):
            _walk(el)
    return found


def _docx_table_to_matrix(tbl: DocxRichTable) -> List[List[str]]:
    """DocxRichTable nesnesini gridSpan uyumlu satır×sütun metin matrisine çevirir."""
    matrix: List[List[str]] = []
    max_cols = 0
    for row in (getattr(tbl, "rows", ()) or ()):
        flat: List[str] = []
        for cell in row:
            flat.append(_cell_plain_text(cell))
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            for _ in range(span - 1):
                flat.append("")
        max_cols = max(max_cols, len(flat))
        matrix.append(flat)
    return [r + [""] * (max_cols - len(r)) for r in matrix] if max_cols else []


# --- DOCX İşleyicileri ---

def handle_docx_to_pdf(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Word (.docx) belgesini MS Word olmadan aranabilir A4 PDF dosyasına çevirir."""
    ok, pages, err = export_docx_to_pdf_file(src_path, dest_path)
    if not ok:
        return _fail(src_path, "DOCX -> PDF", err)
    return _ok(src_path, [dest_path], "DOCX -> PDF", f"{pages} sayfa")


def handle_docx_to_udf(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Word (.docx) belgesini imzasız UDF (.udf) dosyasına çevirir."""
    try:
        saved = convert_docx_to_udf_file(src_path, dest_path)
        return _ok(src_path, [saved], "DOCX -> UDF")
    except Exception as exc:
        return _fail(src_path, "DOCX -> UDF", str(exc))


def handle_docx_to_html(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Word (.docx) belgesini gömülü base64 görselli tek HTML dosyasına çevirir."""
    doc = parse_docx_rich_document(src_path, include_media=True)
    if getattr(doc, "error", ""):
        return _fail(src_path, "DOCX -> HTML", doc.error)
    saved = export_docx_to_html_file(doc, dest_path, title=os.path.splitext(os.path.basename(src_path))[0], docx_path=src_path)
    return _ok(src_path, [saved], "DOCX -> HTML")


def handle_docx_to_md(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Word (.docx) belgesini Markdown (.md) dosyasına çevirir."""
    doc = parse_docx_rich_document(src_path, include_media=True)
    if getattr(doc, "error", ""):
        return _fail(src_path, "DOCX -> MD", doc.error)
    saved = export_docx_to_markdown_file(doc, dest_path)
    return _ok(src_path, [saved], "DOCX -> MD")


def handle_docx_to_txt(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Word (.docx) belgesinin paragraf ve tablo düz metinlerini UTF-8 .txt olarak kaydeder."""
    doc = parse_docx_rich_document(src_path, include_media=False)
    if getattr(doc, "error", ""):
        return _fail(src_path, "DOCX -> TXT", doc.error)
    lines: List[str] = []
    for el in (getattr(doc, "elements", ()) or ()):
        if isinstance(el, DocxRichParagraph):
            txt = (getattr(el, "plain_text", "") or "").rstrip()
            if txt:
                lines.append(txt)
        elif isinstance(el, DocxRichTable):
            for row in _docx_table_to_matrix(el):
                lines.append("\t".join(row))
    saved = _write_utf8_text(dest_path, "\n\n".join(lines) + ("\n" if lines else ""))
    return _ok(src_path, [saved], "DOCX -> TXT")


def handle_docx_to_csv(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """Word (.docx) içindeki tabloları (--table-index destekli) UTF-8 BOM CSV dosyalarına aktarır."""
    doc = parse_docx_rich_document(src_path, include_media=False)
    if getattr(doc, "error", ""):
        return _fail(src_path, "DOCX -> CSV", doc.error)
    tables = _collect_docx_tables(getattr(doc, "elements", ()))
    if not tables:
        return _fail(src_path, "DOCX -> CSV", "Word belgesinde dışa aktarılacak tablo bulunamadı.")
    try:
        selected = _select_tables(tables, getattr(options, "table_index", "all"))
    except ValueError as exc:
        return _fail(src_path, "DOCX -> CSV", str(exc))
    outputs: List[str] = []
    for idx, tbl in selected:
        out_p = dest_path if len(selected) == 1 else _numbered_csv_path(dest_path, f"tablo{idx}")
        _ensure_parent_dir(out_p)
        matrix = _docx_table_to_matrix(tbl)
        with open(out_p, "w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows(matrix)
        outputs.append(out_p)
    return _ok(src_path, outputs, "DOCX -> CSV", f"{len(outputs)} tablo")


# --- KVKK Yardımcıları ---

def build_redaction_options(options: ConvertOptions) -> RedactionOptions:
    """ConvertOptions içindeki KVKK ayarlarından RedactionOptions nesnesi oluşturur."""
    custom_raw = tuple(str(t).strip() for t in (getattr(options, "redact_custom", ()) or ()) if str(t).strip())
    return RedactionOptions(custom_terms=custom_raw)


def _load_udf_doc(src_path: str, include_rich: bool, options: ConvertOptions) -> Tuple[object, int, str]:
    """UDF belgesini ayrıştırır; --kvkk-mask aktifse redakte edilmiş kopyayı ve maskeleme sayısını döndürür."""
    do_mask = bool(getattr(options, "kvkk_mask", False))
    doc = parse_udf_document(src_path, include_rich=(include_rich or do_mask))
    if getattr(doc, "error", ""):
        return doc, 0, doc.error
    if do_mask:
        r_res = redact_udf_document(doc, build_redaction_options(options))
        if r_res.redacted_doc is not None:
            return r_res.redacted_doc, int(r_res.total_replacements or 0), ""
    return doc, 0, ""


def _kvkk_msg(base_msg: str, options: ConvertOptions, count: int) -> str:
    """KVKK maskeleme aktifse sonuç mesajına maskeleme sayısını ekler."""
    if not getattr(options, "kvkk_mask", False):
        return base_msg
    note = f"{count} KVKK maske"
    return f"{base_msg}, {note}" if base_msg else note


def _kvkk_route(base_route: str, options: ConvertOptions) -> str:
    """KVKK maskeleme aktifse rota etiketine '(KVKK)' ekler."""
    return f"{base_route} (KVKK)" if getattr(options, "kvkk_mask", False) else base_route


# --- UDF İşleyicileri ---

def handle_udf_to_pdf(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) belgesini doğrudan aranabilir A4 PDF dosyasına (--kvkk-mask destekli) çevirir."""
    doc, masked, err = _load_udf_doc(src_path, include_rich=True, options=options)
    route = _kvkk_route("UDF -> PDF", options)
    if err:
        return _fail(src_path, route, err)
    ok, pages, p_err = export_udf_to_pdf(doc, dest_path, title=os.path.splitext(os.path.basename(src_path))[0])
    if not ok:
        return _fail(src_path, route, p_err)
    return _ok(src_path, [dest_path], route, _kvkk_msg(f"{pages} sayfa", options, masked))


def handle_udf_to_docx(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) belgesini saf stdlib OOXML ile Word (.docx) dosyasına (--kvkk-mask destekli) çevirir."""
    doc, masked, err = _load_udf_doc(src_path, include_rich=True, options=options)
    route = _kvkk_route("UDF -> DOCX", options)
    if err:
        return _fail(src_path, route, err)
    saved = export_udf_as_docx(doc, dest_path, title=os.path.splitext(os.path.basename(src_path))[0])
    return _ok(src_path, [saved], route, _kvkk_msg("", options, masked))


def handle_udf_to_html(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) belgesini A4 baskı CSS'li HTML dosyasına (--kvkk-mask destekli) çevirir."""
    doc, masked, err = _load_udf_doc(src_path, include_rich=True, options=options)
    route = _kvkk_route("UDF -> HTML", options)
    if err:
        return _fail(src_path, route, err)
    saved = export_udf_printable_html(doc, dest_path, title=os.path.splitext(os.path.basename(src_path))[0], auto_print=False)
    return _ok(src_path, [saved], route, _kvkk_msg("", options, masked))


def handle_udf_to_md(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) belgesini Markdown (.md) dosyasına (--kvkk-mask destekli) çevirir."""
    doc, masked, err = _load_udf_doc(src_path, include_rich=True, options=options)
    route = _kvkk_route("UDF -> MD", options)
    if err:
        return _fail(src_path, route, err)
    saved = export_udf_as_markdown(doc, dest_path)
    return _ok(src_path, [saved], route, _kvkk_msg("", options, masked))


def handle_udf_to_txt(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) belgesinin düz metnini (--kvkk-mask destekli) UTF-8 .txt dosyasına kaydeder."""
    doc, masked, err = _load_udf_doc(src_path, include_rich=False, options=options)
    route = _kvkk_route("UDF -> TXT", options)
    if err:
        return _fail(src_path, route, err)
    saved = _write_utf8_text(dest_path, getattr(doc, "raw_text", "") or "")
    return _ok(src_path, [saved], route, _kvkk_msg("", options, masked))


def handle_udf_to_csv(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """UDF (.udf) içindeki tabloları (--table-index destekli) UTF-8 BOM CSV dosyalarına aktarır."""
    doc = parse_udf_document(src_path, include_rich=True)
    if getattr(doc, "error", ""):
        return _fail(src_path, "UDF -> CSV", doc.error)
    tables = iter_udf_tables(doc)
    if not tables:
        return _fail(src_path, "UDF -> CSV", "UDF belgesinde dışa aktarılacak tablo bulunamadı.")
    try:
        selected = _select_tables(tables, getattr(options, "table_index", "all"))
    except ValueError as exc:
        return _fail(src_path, "UDF -> CSV", str(exc))
    outputs: List[str] = []
    for idx, tbl in selected:
        out_p = dest_path if len(selected) == 1 else _numbered_csv_path(dest_path, f"tablo{idx}")
        saved = export_udf_table_to_csv(tbl, out_p)
        outputs.append(saved)
    return _ok(src_path, outputs, "UDF -> CSV", f"{len(outputs)} tablo")


# --- PDF İşleyicileri ---

def handle_pdf_to_txt(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """PDF belgesinin metin içeriğini (--pages, --ocr, --ocr-auto destekli) UTF-8 .txt olarak kaydeder."""
    eng = PdfEngine(src_path)
    try:
        try:
            indices = _resolve_pdf_page_indices(eng, getattr(options, "pages", ""))
        except ValueError as exc:
            return _fail(src_path, "PDF -> TXT", str(exc))
        if _should_use_pdf_ocr(eng, options):
            ok_o, sections, err_o = _ocr_pdf_pages_to_sections(eng, indices, options.dpi, options.ocr_lang)
            if not ok_o:
                return _fail(src_path, "PDF -> [OCR] -> TXT", err_o)
            body = "\n\n".join(f"=== Sayfa {pno} ===\n{txt.rstrip()}" for pno, txt in sections)
            saved = _write_utf8_text(dest_path, body + ("\n" if body else ""))
            return _ok(src_path, [saved], "PDF -> [OCR] -> TXT", f"{len(sections)} sayfa")
        ok = export_pdf_to_text(eng, dest_path, page_indices=indices)
        if not ok:
            return _fail(src_path, "PDF -> TXT", "PDF metin çıktısı oluşturulamadı.")
        return _ok(src_path, [dest_path], "PDF -> TXT", f"{len(indices)} sayfa")
    finally:
        eng.close()


def handle_pdf_to_md(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """PDF belgesini (--pages, --ocr, --ocr-auto destekli) Markdown (.md) dosyasına kaydeder."""
    eng = PdfEngine(src_path)
    try:
        try:
            indices = _resolve_pdf_page_indices(eng, getattr(options, "pages", ""))
        except ValueError as exc:
            return _fail(src_path, "PDF -> MD", str(exc))
        if _should_use_pdf_ocr(eng, options):
            ok_o, sections, err_o = _ocr_pdf_pages_to_sections(eng, indices, options.dpi, options.ocr_lang)
            if not ok_o:
                return _fail(src_path, "PDF -> [OCR] -> MD", err_o)
            title = os.path.splitext(os.path.basename(src_path))[0] or "PDF Belgesi"
            blocks = [f"# {title}"] + [f"## Sayfa {pno}\n\n{txt.strip()}" for pno, txt in sections]
            saved = _write_utf8_text(dest_path, "\n\n".join(blocks) + "\n")
            return _ok(src_path, [saved], "PDF -> [OCR] -> MD", f"{len(sections)} sayfa")
        ok = export_pdf_to_markdown(eng, dest_path, page_indices=indices)
        if not ok:
            return _fail(src_path, "PDF -> MD", "PDF Markdown çıktısı oluşturulamadı.")
        return _ok(src_path, [dest_path], "PDF -> MD", f"{len(indices)} sayfa")
    finally:
        eng.close()


def handle_pdf_to_images(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """PDF sayfalarını (--pages, --dpi destekli) PNG/JPEG görsellerine (<ad>_s001.<ext>) dönüştürür."""
    dst_ext = os.path.splitext(dest_path)[1].lower()
    fmt = "JPEG" if dst_ext in (".jpg", ".jpeg") else "PNG"
    if os.path.isdir(dest_path) or dest_path.endswith(("/", "\\")):
        dest_dir = dest_path
        base_name = os.path.splitext(os.path.basename(src_path))[0] or "sayfa"
    else:
        dest_dir = os.path.dirname(os.path.abspath(dest_path)) or "."
        base_name = os.path.splitext(os.path.basename(dest_path))[0] or "sayfa"

    eng = PdfEngine(src_path)
    try:
        try:
            indices = _resolve_pdf_page_indices(eng, getattr(options, "pages", ""))
        except ValueError as exc:
            return _fail(src_path, f"PDF -> {fmt}", str(exc))
        eff_dpi = max(72, min(400, int(options.dpi or 150)))
        cnt, saved = export_pdf_pages_to_images(
            eng, indices, dest_dir=dest_dir, dpi=eff_dpi, fmt=fmt, base_name=base_name
        )
        if cnt <= 0 or not saved:
            return _fail(src_path, f"PDF -> {fmt}", "PDF sayfaları görsele dönüştürülemedi.")
        return _ok(src_path, saved, f"PDF -> {fmt}", f"{cnt} sayfa, {eff_dpi} DPI")
    finally:
        eng.close()


def handle_pdf_to_csv(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """PDF sayfalarındaki tabloları (--pages, --table-index destekli) UTF-8 BOM CSV'ye aktarır."""
    eng = PdfEngine(src_path)
    try:
        try:
            indices = _resolve_pdf_page_indices(eng, getattr(options, "pages", ""))
        except ValueError as exc:
            return _fail(src_path, "PDF -> CSV", str(exc))
        all_tables = []
        for p_idx in indices:
            all_tables.extend(extract_pdf_page_tables(eng, p_idx))
        if not all_tables:
            return _fail(src_path, "PDF -> CSV", "PDF belgesinde algılanabilen tablo bulunamadı.")
        try:
            selected = _select_tables(all_tables, getattr(options, "table_index", "all"))
        except ValueError as exc:
            return _fail(src_path, "PDF -> CSV", str(exc))
        outputs: List[str] = []
        for _seq, tbl in selected:
            out_p = dest_path if len(selected) == 1 else _numbered_csv_path(
                dest_path, f"s{tbl.page_index + 1}_tablo{tbl.table_index + 1}"
            )
            if export_table_to_csv(tbl.rows, out_p):
                outputs.append(out_p)
        if not outputs:
            return _fail(src_path, "PDF -> CSV", "Tablolar CSV olarak kaydedilemedi.")
        return _ok(src_path, outputs, "PDF -> CSV", f"{len(outputs)} tablo")
    finally:
        eng.close()


def handle_pdf_to_pdf(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """PDF sayfa bölme (--pages) ve/veya fiziksel KVKK maskeleme (--kvkk-mask) işlemini uygular."""
    pages_spec = str(getattr(options, "pages", "") or "").strip()
    do_mask = bool(getattr(options, "kvkk_mask", False))
    if not pages_spec and not do_mask:
        return _fail(
            src_path,
            "PDF -> PDF",
            "PDF -> PDF işlemi için --pages (sayfa bölme) veya --kvkk-mask (KVKK maskeleme) belirtilmelidir.",
        )

    same_file = os.path.normcase(os.path.abspath(src_path)) == os.path.normcase(os.path.abspath(dest_path))
    if same_file:
        return _fail(src_path, "PDF -> PDF", "Hedef dosya kaynak PDF ile aynı olamaz.")

    if pages_spec and do_mask:
        route = "PDF -> PDF (split + KVKK)"
        with tempfile.TemporaryDirectory(prefix="ib_pdf_split_") as tmp_dir:
            tmp_split = os.path.join(tmp_dir, "split.pdf")
            eng = PdfEngine(src_path)
            try:
                try:
                    indices = _resolve_pdf_page_indices(eng, pages_spec)
                except ValueError as exc:
                    return _fail(src_path, route, str(exc))
                ok_sp, cnt = split_pdf_pages_to_file(eng, indices, tmp_split)
                if not ok_sp:
                    return _fail(src_path, route, "PDF sayfa bölme işlemi başarısız oldu.")
            finally:
                eng.close()
            sub_eng = PdfEngine(tmp_split)
            try:
                rep = redact_pdf_to_file(
                    sub_eng,
                    dest_path,
                    options=build_redaction_options(options),
                    show_labels=bool(getattr(options, "redact_labels", True)),
                )
                if not rep.ok:
                    return _fail(src_path, route, rep.error or "PDF KVKK maskeleme başarısız oldu.")
                return _ok(src_path, [dest_path], route, f"{cnt} sayfa, {rep.total_replacements} KVKK maske")
            finally:
                sub_eng.close()

    if do_mask:
        route = "PDF -> PDF (KVKK)"
        eng = PdfEngine(src_path)
        try:
            rep = redact_pdf_to_file(
                eng,
                dest_path,
                options=build_redaction_options(options),
                show_labels=bool(getattr(options, "redact_labels", True)),
            )
            if not rep.ok:
                return _fail(src_path, route, rep.error or "PDF KVKK maskeleme başarısız oldu.")
            return _ok(src_path, [dest_path], route, f"{rep.total_replacements} KVKK maske, {rep.pages_affected} sayfa")
        finally:
            eng.close()

    route = "PDF -> PDF (split)"
    eng = PdfEngine(src_path)
    try:
        try:
            indices = _resolve_pdf_page_indices(eng, pages_spec)
        except ValueError as exc:
            return _fail(src_path, route, str(exc))
        ok_sp, cnt = split_pdf_pages_to_file(eng, indices, dest_path)
        if not ok_sp:
            return _fail(src_path, route, "PDF sayfa bölme işlemi başarısız oldu.")
        return _ok(src_path, [dest_path], route, f"{cnt} sayfa")
    finally:
        eng.close()


# --- Markdown & HTML İşleyicileri ---

def _strip_markdown_to_plain(md_text: str) -> str:
    """Markdown sözdizimi işaretlerini ve HTML etiketlerini temizleyip okunaklı düz metin üretir."""
    text = re.sub(r"```[^\n]*\n?", "", str(md_text or ""))
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]+", "", text)
    text = re.sub(r"(?m)^[ \t]*>[ \t]*(?:\[![A-Z]+\][ \t]*)?", "", text)
    text = re.sub(r"<[^>]+>", "", text)
    for pat in (r"\*\*\*(.+?)\*\*\*", r"\*\*(.+?)\*\*", r"~~(.+?)~~", r"`([^`]+)`", r"\*(.+?)\*"):
        text = re.sub(pat, r"\1", text)
    return text.strip() + "\n" if text.strip() else ""


class _HtmlToTextParser(HTMLParser):
    """script/style etiketlerini atlayarak HTML içeriğinden temiz düz metin çıkaran stdlib ayrıştırıcı."""

    def __init__(self) -> None:
        """Ayrıştırıcıyı boş metin tamponu ve atlama sayacıyla başlatır."""
        super().__init__(convert_charrefs=True)
        self._skip = 0
        self._chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        """Blok veya script/style açılış etiketlerini işler."""
        low = tag.lower()
        if low in ("script", "style"):
            self._skip += 1
        elif low in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"):
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        """Blok veya script/style kapanış etiketlerini işler."""
        low = tag.lower()
        if low in ("script", "style") and self._skip > 0:
            self._skip -= 1
        elif low in ("p", "div", "tr", "h1", "h2", "h3", "h4", "h5", "h6"):
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        """Görünür metin verilerini tampona ekler."""
        if self._skip == 0 and data:
            self._chunks.append(data)

    def get_text(self) -> str:
        """Toplanan düz metni fazla boş satırlardan arındırarak döndürür."""
        raw = "".join(self._chunks)
        lines = [ln.strip() for ln in raw.splitlines()]
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        return cleaned + ("\n" if cleaned else "")


def handle_md_to_pdf(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Markdown (.md/.markdown) dosyasını açık tema baskı CSS'iyle A4 PDF'e dönüştürür."""
    ok, pages, err = export_markdown_file_to_pdf(src_path, dest_path)
    if not ok:
        return _fail(src_path, "MD -> PDF", err)
    return _ok(src_path, [dest_path], "MD -> PDF", f"{pages} sayfa")


def handle_md_to_html(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Markdown (.md/.markdown) dosyasını tek HTML5 belgesine dönüştürür."""
    from ib_ui.viewers.ib_md_productivity import convert_markdown_to_html

    with open(src_path, "r", encoding="utf-8", errors="replace") as fh:
        md_text = fh.read()
    title = os.path.splitext(os.path.basename(src_path))[0] or "Markdown"
    html_doc = convert_markdown_to_html(md_text, title=title, base_dir=os.path.dirname(os.path.abspath(src_path)))
    saved = _write_utf8_text(dest_path, html_doc)
    return _ok(src_path, [saved], "MD -> HTML")


def handle_md_to_txt(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Markdown dosyasını biçim işaretlerini temizleyerek UTF-8 .txt olarak kaydeder."""
    with open(src_path, "r", encoding="utf-8", errors="replace") as fh:
        md_text = fh.read()
    saved = _write_utf8_text(dest_path, _strip_markdown_to_plain(md_text))
    return _ok(src_path, [saved], "MD -> TXT")


def handle_html_to_pdf(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """HTML (.html/.htm) dosyasını base64 ve yerel görselleriyle A4 PDF'e dönüştürür."""
    ok, pages, err = export_html_file_to_pdf(src_path, dest_path)
    if not ok:
        return _fail(src_path, "HTML -> PDF", err)
    return _ok(src_path, [dest_path], "HTML -> PDF", f"{pages} sayfa")


def handle_html_to_txt(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """HTML dosyasının görünür metnini UTF-8 .txt olarak kaydeder."""
    with open(src_path, "r", encoding="utf-8", errors="replace") as fh:
        raw_html = fh.read()
    parser = _HtmlToTextParser()
    parser.feed(raw_html)
    parser.close()
    saved = _write_utf8_text(dest_path, parser.get_text())
    return _ok(src_path, [saved], "HTML -> TXT")


def handle_txt_to_md(src_path: str, dest_path: str, _options: ConvertOptions) -> ConversionResult:
    """Düz metin (veya OCR .txt) dosyasını başlıklı temiz Markdown (.md) belgesine dönüştürür."""
    with open(src_path, "r", encoding="utf-8", errors="replace") as fh:
        raw_txt = fh.read().strip()
    stem = os.path.splitext(os.path.basename(src_path))[0] or "Belge"
    body = f"# {stem}\n\n{raw_txt}\n" if raw_txt else f"# {stem}\n"
    saved = _write_utf8_text(dest_path, body)
    return _ok(src_path, [saved], "TXT -> MD")
