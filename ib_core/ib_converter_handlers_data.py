"""UI'sız saf Python veri/görsel dönüştürücü sarmalayıcıları (JSON, JSONL/NDJSON, Görseller)."""

import json
import os
import tempfile
from typing import Any, List, Tuple

from ib_core.ib_converter_models import ConversionResult, ConvertOptions
from ib_core.ib_image_converter import (
    convert_image_file,
    convert_images_to_pdf,
    export_image_ocr_to_text,
)
from ib_ui.viewers.ib_json_engine import (
    export_table_to_csv_text,
    extract_table_dataset,
    format_json_text,
    minify_json_text,
    repair_json_text,
    validate_json_text,
)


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


def _read_json_or_jsonl(src_path: str, repair: bool = False) -> Tuple[bool, Any, str]:
    """JSON veya JSONL/NDJSON dosyasını ayrıştırıp Python nesnesi olarak döndürür."""
    try:
        with open(src_path, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError as exc:
        return False, None, f"JSON dosyası okunamadı: {exc}"

    ext = os.path.splitext(src_path)[1].lower()
    if ext in (".jsonl", ".ndjson"):
        items = []
        for idx, line in enumerate(raw.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                items.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                return False, None, f"Satır {idx} JSON hatası: {exc.msg}"
        return True, items, ""

    if repair:
        repaired, _summary, err = repair_json_text(raw)
        if err:
            return False, None, str(err.get("msg_tr") or err.get("msg") or "JSON onarılamadı.")
        raw = repaired or raw

    res = validate_json_text(raw)
    if not res["valid"]:
        err = res["error"] or {}
        return False, None, f"JSON hatası (satır {err.get('line', 1)}): {err.get('msg_tr') or err.get('msg')}"
    return True, res["data"], ""


def _resolve_json_subpath(data: Any, path_expr: str) -> Any:
    """Nokta/indeks ayrımlı basit yolu (ör. profiles.0.rules) JSON verisi içinde çözümler."""
    cur = data
    raw = str(path_expr or "").strip()
    if raw.startswith("$"):
        raw = raw[1:]
    raw = raw.lstrip(".")
    if not raw:
        return cur
    for part in raw.replace("[", ".").replace("]", "").split("."):
        tok = part.strip()
        if not tok:
            continue
        if isinstance(cur, list):
            cur = cur[int(tok)]
        elif isinstance(cur, dict):
            cur = cur[tok]
        else:
            raise KeyError(f"'{tok}' yolu skaler değerde çözümlenemez.")
    return cur


def handle_json_to_csv(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """JSON/JSONL/NDJSON içindeki nesne dizisini Excel uyumlu UTF-8 BOM CSV dosyasına dönüştürür."""
    ok, data, err = _read_json_or_jsonl(src_path, repair=bool(options.repair))
    if not ok:
        return _fail(src_path, "JSON -> CSV", err)

    target_data = data
    if options.json_path:
        try:
            target_data = _resolve_json_subpath(data, options.json_path)
        except Exception as exc:
            return _fail(src_path, "JSON -> CSV", f"JSON yolu çözülemedi ({options.json_path}): {exc}")

    ds = extract_table_dataset(target_data)
    if not ds.get("ok") and ds.get("suggestion_path") is not None and not options.json_path:
        ds = extract_table_dataset(target_data, selected_path=ds["suggestion_path"])
    if not ds.get("ok"):
        return _fail(src_path, "JSON -> CSV", "CSV'ye aktarılabilecek uygun nesne dizisi bulunamadı.")

    csv_text = export_table_to_csv_text(ds["columns"], ds["rows"])
    parent = os.path.dirname(os.path.abspath(dest_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8-sig", newline="") as fh:
        fh.write(csv_text)
    return _ok(src_path, [dest_path], "JSON -> CSV", f"{len(ds['rows'])} satır")


def handle_json_to_json(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """JSON/JSONL dosyasını biçimlendirir, sıkıştırır veya onararak atomik biçimde kaydeder."""
    ok, data, err = _read_json_or_jsonl(src_path, repair=bool(options.repair))
    if not ok:
        return _fail(src_path, "JSON -> JSON", err)

    raw_text = json.dumps(data, ensure_ascii=False)
    if options.minify:
        out_text, fmt_err = minify_json_text(raw_text)
        mode_lbl = "minify"
    else:
        out_text, fmt_err = format_json_text(
            raw_text, indent=max(1, int(options.indent or 2)), sort_keys=bool(options.sort_keys)
        )
        mode_lbl = "repair" if options.repair else "pretty"
    if fmt_err or out_text is None:
        return _fail(src_path, "JSON -> JSON", str((fmt_err or {}).get("msg_tr") or "JSON biçimlendirilemedi."))

    abs_src = os.path.abspath(src_path)
    abs_dest = os.path.abspath(dest_path)
    parent = os.path.dirname(abs_dest)
    if parent:
        os.makedirs(parent, exist_ok=True)

    if os.path.normcase(abs_src) == os.path.normcase(abs_dest):
        fd, tmp_path = tempfile.mkstemp(prefix=".ib_json_", suffix=".json", dir=parent or ".")
        os.close(fd)
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                fh.write(out_text)
            os.replace(tmp_path, abs_dest)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
    else:
        with open(abs_dest, "w", encoding="utf-8") as fh:
            fh.write(out_text)
    return _ok(src_path, [abs_dest], f"JSON -> JSON ({mode_lbl})")


def handle_image_to_image(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """Görsel dosyasını hedef görsel biçimine dönüştürür."""
    src_lbl = os.path.splitext(src_path)[1].lstrip(".").upper() or "IMG"
    dst_lbl = os.path.splitext(dest_path)[1].lstrip(".").upper() or "IMG"
    ok, saved, err = convert_image_file(src_path, dest_path, quality=options.quality, max_size=options.resize)
    if not ok:
        return _fail(src_path, f"{src_lbl} -> {dst_lbl}", err)
    return _ok(src_path, [saved], f"{src_lbl} -> {dst_lbl}")


def handle_image_to_pdf(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """Tek bir görsel dosyasını tek sayfa A4 (veya özgün boyut) PDF dosyasına çevirir."""
    ok, pages, err = convert_images_to_pdf([src_path], dest_path, fit_page=options.fit_page)
    if not ok:
        return _fail(src_path, "IMG -> PDF", err)
    return _ok(src_path, [dest_path], "IMG -> PDF", f"{pages} sayfa")


def handle_image_to_txt(src_path: str, dest_path: str, options: ConvertOptions) -> ConversionResult:
    """Görsel üzerindeki yazıları Windows yerleşik Türkçe OCR ile UTF-8 .txt dosyasına aktarır."""
    ok, chars, lang, err = export_image_ocr_to_text(src_path, dest_path, preferred_lang=options.ocr_lang)
    if not ok:
        return _fail(src_path, "IMG -> OCR TXT", err)
    info = f"{chars} karakter" + (f" ({lang})" if lang else "")
    return _ok(src_path, [dest_path], "IMG -> OCR TXT", info)
