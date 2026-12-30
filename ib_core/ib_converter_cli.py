"""Intelligent Backup tekli ve toplu CLI dosya dönüştürme komutu ('convert') ayrıştırıcısı ve çalıştırıcısı."""

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from ib_core.ib_converter_batch import (
    execute_batch_operations,
    plan_batch_operations,
    split_cli_paths_and_target,
)
from ib_core.ib_converter_models import (
    EXIT_ERROR,
    EXIT_OK,
    EXIT_USAGE,
    BatchSummary,
    ConversionResult,
    ConvertOptions,
    normalize_ext,
)
from ib_core.ib_converter_registry import get_default_registry

_RESIZE_RE = re.compile(r"^(\d+)\s*[xX]\s*(\d+)$")


def parse_resize_arg(raw: str) -> Optional[Tuple[int, int]]:
    """'--resize WxH' değerini (genişlik, yükseklik) tuple'ına çevirir; boşsa None döndürür."""
    val = str(raw or "").strip()
    if not val:
        return None
    m = _RESIZE_RE.match(val)
    if not m:
        raise ValueError(f"Geçersiz --resize değeri: '{val}'. Örnek: 1920x1080")
    w, h = int(m.group(1)), int(m.group(2))
    if w <= 0 or h <= 0:
        raise ValueError(f"Genişlik ve yükseklik pozitif olmalıdır: '{val}'")
    return (w, h)


def parse_convert_args(argv: List[str]) -> argparse.Namespace:
    """'convert' alt komutu argümanlarını (tekli, toplu, zincirli ve format-özel bayraklar) ayrıştırır."""
    parser = argparse.ArgumentParser(
        prog="intelligent_backup_main.py convert",
        description="Dosya uzantılarından türü akıllıca anlayarak tekli veya toplu dosya çevrimi yapar.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Kaynak dosya/klasör/wildcard yolları ve isteğe bağlı son hedef dosya/klasör yolu.",
    )
    parser.add_argument("--output", "-o", dest="output_path", default="", help="Hedef dosya veya klasör yolu.")
    parser.add_argument("--to", "-t", dest="to_ext", default="", help="Hedef dosya uzantısı (ör. pdf, udf, png).")
    parser.add_argument("--from", "-f", dest="from_ext", default="", help="Kaynak uzantı filtresi (ör. udf veya jpg,png).")
    parser.add_argument("--recursive", "-r", action="store_true", help="Alt klasörleri hiyerarşiyi koruyarak tarar.")
    parser.add_argument(
        "--on-conflict",
        dest="on_conflict",
        choices=("rename", "skip", "overwrite"),
        default="rename",
        help="Hedef dosya zaten varsa izlenecek politika (varsayılan: rename).",
    )
    parser.add_argument("--dry-run", dest="dry_run", action="store_true", help="Diske yazmadan dönüşüm planını önizler.")
    parser.add_argument("--workers", "-w", type=int, default=1, help="Paralel iş parçacığı sayısı (1-32, varsayılan: 1).")
    # PDF parametreleri
    parser.add_argument("--pages", default="", help="PDF sayfa aralığı (ör. '1-3, 7').")
    parser.add_argument("--dpi", type=int, default=150, help="PDF->Görsel veya OCR DPI değeri (72-400).")
    parser.add_argument("--ocr", action="store_true", help="PDF metin/MD çıktısında Windows OCR zorla.")
    parser.add_argument("--ocr-auto", dest="ocr_auto", action="store_true", help="Taralı PDF algılanırsa otomatik OCR uygula.")
    parser.add_argument("--ocr-lang", dest="ocr_lang", default="tr-TR", help="Windows OCR dil etiketi (varsayılan: tr-TR).")
    # Görsel parametreleri
    parser.add_argument("--quality", type=int, default=92, help="JPEG/WebP kalite değeri (1-100).")
    parser.add_argument("--resize", default="", help="Görsel maksimum boyutu WxH (ör. 1920x1080).")
    parser.add_argument("--fit-page", dest="fit_page", choices=("a4", "original"), default="a4", help="Görsel->PDF sayfa yerleşimi.")
    # JSON ve Tablo/CSV parametreleri
    parser.add_argument("--pretty", action="store_true", help="JSON çıktısını okunaklı biçimlendir.")
    parser.add_argument("--minify", action="store_true", help="JSON çıktısını tek satıra sıkıştır.")
    parser.add_argument("--repair", action="store_true", help="JSON yorum/tek tırnak/fazla virgül hatalarını onar.")
    parser.add_argument("--indent", type=int, default=2, help="JSON girinti boşluk sayısı (1-8).")
    parser.add_argument("--sort-keys", dest="sort_keys", action="store_true", help="JSON anahtarlarını alfabetik sırala.")
    parser.add_argument("--json-path", dest="json_path", default="", help="JSON->CSV için hedef nesne dizisi yolu.")
    parser.add_argument("--table-index", dest="table_index", default="all", help="Tablo->CSV için 'all' veya 1-tabanlı numara.")
    # KVKK maskeleme parametreleri
    parser.add_argument(
        "--kvkk-mask",
        "--redact",
        dest="kvkk_mask",
        action="store_true",
        help="UDF, PDF ve DOCX->PDF çıktılarında KVKK hassas veri maskeleme uygular.",
    )
    parser.add_argument(
        "--redact-no-labels",
        dest="redact_no_labels",
        action="store_true",
        help="PDF KVKK maskelemede siyah kutular üzerine kategori etiketi yazmaz.",
    )
    parser.add_argument(
        "--redact-custom",
        dest="redact_custom",
        action="append",
        default=[],
        help="Maskelenecek özel kelime/ifade (tekrarlanabilir veya virgülle ayrılabilir).",
    )
    # Çıktı verbosity ve raporlama
    parser.add_argument("--quiet", "-q", action="store_true", help="Yalnızca hata çıktısı üretir.")
    parser.add_argument("--verbose", "-v", action="store_true", help="Ayrıntılı rota ve süre bilgisi gösterir.")
    parser.add_argument(
        "--json-report",
        dest="json_report",
        nargs="?",
        const="-",
        default="",
        help="JSON rapor üretir (yol verilmezse stdout, verilirse UTF-8 dosyaya yazar).",
    )
    parser.add_argument(
        "--list-formats",
        dest="list_formats",
        action="store_true",
        help="Desteklenen tüm doğrudan, zincirli ve birleştirme formatlarını listeler.",
    )
    return parser.parse_args(argv)


def resolve_single_target_path(src_path: str, target_arg: str = "", to_ext: str = "") -> Tuple[str, str]:
    """Kaynak dosya, opsiyonel hedef yol ve --to uzantısından kesin (hedef_yol, hedef_uzantı) çiftini üretir."""
    abs_src = os.path.abspath(src_path)
    src_dir = os.path.dirname(abs_src)
    src_stem = os.path.splitext(os.path.basename(abs_src))[0] or "cikti"
    norm_to = normalize_ext(to_ext)
    raw_target = str(target_arg or "").strip()

    if not raw_target:
        if not norm_to:
            raise ValueError("Hedef dosya yolu veya --to <uzantı> belirtilmelidir.")
        return os.path.join(src_dir, f"{src_stem}{norm_to}"), norm_to

    is_dir_hint = raw_target.endswith(("/", "\\")) or os.path.isdir(raw_target)
    if is_dir_hint:
        if not norm_to:
            raise ValueError("Hedef klasör verildiğinde --to <uzantı> belirtilmelidir.")
        return os.path.join(os.path.abspath(raw_target), f"{src_stem}{norm_to}"), norm_to

    abs_target = os.path.abspath(raw_target)
    target_ext = normalize_ext(abs_target)
    if not target_ext:
        if not norm_to:
            raise ValueError(f"Hedef dosya uzantısı belirlenemedi: '{raw_target}'. Uzantı ekleyin veya --to kullanın.")
        return f"{abs_target}{norm_to}", norm_to
    return abs_target, target_ext


def _format_outputs_desc(outputs: Tuple[str, ...]) -> str:
    """Çıktı dosya listesini konsolda okunaklı kısa metne çevirir."""
    out_count = len(outputs)
    if out_count == 0:
        return "(çıktı yok)"
    if out_count == 1:
        return outputs[0]
    head = ", ".join(os.path.basename(p) for p in outputs[:3])
    tail = ", ..." if out_count > 3 else ""
    return f"{out_count} dosya ({head}{tail})"


def _parse_redact_custom(raw_list: List[str]) -> Tuple[str, ...]:
    """--redact-custom değerlerini virgül/noktalı virgülle ayırıp tekilleştirilmiş tuple döndürür."""
    seen = set()
    terms: List[str] = []
    for entry in raw_list or ():
        for part in str(entry or "").replace(";", ",").split(","):
            term = part.strip()
            low = term.lower()
            if term and low not in seen:
                seen.add(low)
                terms.append(term)
    return tuple(terms)


def format_supported_formats_table(info: Dict[str, Any]) -> str:
    """Desteklenen doğrudan/zincirli dönüşüm rotalarını ve bayrakları okunaklı Türkçe tablo olarak biçimlendirir."""
    lines: List[str] = ["Desteklenen Doğrudan Dönüşümler:"]
    for item in info.get("direct", ()):
        src = str(item.get("source", ""))
        targets = ", ".join(item.get("targets", ()))
        lines.append(f"  {src:<10} -> {targets}")

    chained = list(info.get("chained", ()))
    if chained:
        lines.append("")
        lines.append("Çok Adımlı Zincirli Rotalar (Multi-Hop):")
        for item in chained:
            lines.append(f"  {item.get('source', ''):<10} -> {item.get('target', ''):<8} ({item.get('route', '')})")

    m2o = list(info.get("many_to_one", ()))
    if m2o:
        lines.append("")
        lines.append("Çoktan-Teke (Many-to-One) Birleştirmeler:")
        for item in m2o:
            lines.append(f"  {item.get('sources', ''):<30} -> {item.get('target', ''):<6} ({item.get('route', '')})")

    flags = info.get("flags", {}) or {}
    if flags:
        lines.append("")
        lines.append("Desteklenen Özel CLI Bayrakları:")
        for cat, items in flags.items():
            lines.append(f"  {cat:<16}: {', '.join(items)}")
    return "\n".join(lines)


def build_json_report_payload(
    summary: Optional[BatchSummary],
    exit_code: int,
    options: Optional[ConvertOptions] = None,
    errors: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Toplu dönüşüm sonucu ve çıkış kodundan otomasyon dostu JSON rapor sözlüğü üretir."""
    eff_summary = summary or BatchSummary()
    return {
        "ok": exit_code == EXIT_OK,
        "exit_code": exit_code,
        "dry_run": bool(getattr(options, "dry_run", False)) if options else False,
        "workers": int(getattr(options, "workers", 1)) if options else 1,
        "summary": {
            "total": eff_summary.total,
            "succeeded": eff_summary.succeeded,
            "skipped": eff_summary.skipped,
            "failed": eff_summary.failed,
            "duration_ms": eff_summary.duration_ms,
        },
        "errors": list(errors or ()),
        "results": [
            {
                "ok": r.ok,
                "status": r.status,
                "sources": list(r.sources),
                "outputs": list(r.outputs),
                "route": r.route_desc,
                "message": r.message,
                "error": r.error,
                "duration_ms": r.duration_ms,
            }
            for r in eff_summary.results
        ],
    }


def emit_json_report(payload: Dict[str, Any], target: str) -> Optional[str]:
    """JSON rapor sözlüğünü stdout'a ('-') veya UTF-8 dosyaya yazar; hata olursa metnini döndürür."""
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if target == "-":
        print(text)
        return None
    try:
        abs_path = os.path.abspath(target)
        parent = os.path.dirname(abs_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(abs_path, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        return None
    except OSError as exc:
        return f"JSON raporu yazılamadı ({target}): {exc}"


def _print_progress_line(done: int, total: int, res: ConversionResult, quiet: bool, verbose: bool) -> None:
    """Tekil dönüşüm sonucunu [i/N] ilerleme önekiyle konsola yazdırır."""
    prefix = f"[{done}/{total}] " if total > 1 else ""
    src_desc = res.sources[0] if len(res.sources) == 1 else f"{len(res.sources)} dosya"
    if res.status == "dry_run":
        if not quiet:
            print(f"{prefix}[DRY-RUN][{res.message}] {src_desc} -> {res.outputs[0]} ({res.route_desc})")
        return
    if res.status == "skipped":
        if not quiet:
            print(f"{prefix}Atlandı: {src_desc} -> {res.outputs[0]}")
        return
    if not res.ok:
        print(f"{prefix}Hata: {src_desc} -> {res.error}", file=sys.stderr)
        return
    if not quiet:
        out_desc = _format_outputs_desc(res.outputs)
        detail = f" [{res.message}]" if res.message else ""
        if verbose:
            print(f"{prefix}Tamamlandı ({res.route_desc}, {res.duration_ms:.1f} ms): {src_desc} -> {out_desc}{detail}")
        else:
            print(f"{prefix}Tamamlandı: {src_desc} -> {out_desc}{detail}")


def _build_options_from_args(args: argparse.Namespace) -> ConvertOptions:
    """Ayrıştırılmış CLI argümanlarını doğrulayarak ConvertOptions nesnesine dönüştürür."""
    if not (1 <= int(args.quality) <= 100):
        raise ValueError(f"--quality 1-100 aralığında olmalıdır: {args.quality}")
    if not (72 <= int(args.dpi) <= 400):
        raise ValueError(f"--dpi 72-400 aralığında olmalıdır: {args.dpi}")
    if not (1 <= int(args.indent) <= 8):
        raise ValueError(f"--indent 1-8 aralığında olmalıdır: {args.indent}")
    if not (1 <= int(args.workers) <= 32):
        raise ValueError(f"--workers 1-32 aralığında olmalıdır: {args.workers}")
    resize_tuple = parse_resize_arg(args.resize)
    return ConvertOptions(
        quality=int(args.quality),
        dpi=int(args.dpi),
        fit_page=args.fit_page,
        pages=str(args.pages or "").strip(),
        ocr=bool(args.ocr),
        ocr_auto=bool(args.ocr_auto),
        ocr_lang=str(args.ocr_lang or "tr-TR").strip(),
        kvkk_mask=bool(args.kvkk_mask),
        redact_labels=not bool(args.redact_no_labels),
        redact_custom=_parse_redact_custom(args.redact_custom),
        pretty=bool(args.pretty),
        minify=bool(args.minify),
        repair=bool(args.repair),
        indent=int(args.indent),
        sort_keys=bool(args.sort_keys),
        json_path=str(args.json_path or "").strip(),
        table_index=str(args.table_index or "all").strip(),
        resize=resize_tuple,
        on_conflict=args.on_conflict,
        dry_run=bool(args.dry_run),
        workers=int(args.workers),
        quiet=bool(args.quiet),
        verbose=bool(args.verbose),
    )


def _handle_list_formats(args: argparse.Namespace, registry) -> int:
    """--list-formats (ve isteğe bağlı --from filtresi) komutunu çalıştırır."""
    json_target = str(args.json_report or "")
    json_to_stdout = json_target == "-"
    from_filters = [p.strip().lstrip("*") for p in str(args.from_ext or "").replace(";", ",").split(",") if p.strip()]
    info = registry.describe_formats(from_filters or None)
    unknown = list(info.get("unknown_sources", ()))
    if unknown:
        err_msg = f"Tanınmayan kaynak uzantı: {', '.join(unknown)}"
        if json_target:
            write_err = emit_json_report(
                build_json_report_payload(None, EXIT_USAGE, errors=[err_msg]),
                json_target,
            )
            if write_err:
                print(f"Hata: {write_err}", file=sys.stderr)
        else:
            print(f"Hata: {err_msg}", file=sys.stderr)
        return EXIT_USAGE
    if json_target:
        write_err = emit_json_report(info, json_target)
        if write_err:
            print(f"Hata: {write_err}", file=sys.stderr)
            return EXIT_ERROR
        return EXIT_OK
    if not json_to_stdout:
        print(format_supported_formats_table(info))
    return EXIT_OK


def run_convert_cli(argv: Optional[List[str]] = None) -> int:
    """'convert' CLI komutunu UI ve kilit yüklemeden çalıştırır ve standart çıkış kodu (0/1/2) döndürür."""
    args_list = list(sys.argv[1:] if argv is None else argv)
    try:
        args = parse_convert_args(args_list)
    except SystemExit as exc:
        return EXIT_OK if exc.code == 0 else EXIT_USAGE

    registry = get_default_registry()
    if getattr(args, "list_formats", False):
        return _handle_list_formats(args, registry)

    json_target = str(args.json_report or "")
    json_to_stdout = json_target == "-"
    try:
        options = _build_options_from_args(args)
    except ValueError as exc:
        err_msg = f"Kullanım hatası: {exc}"
        if json_target:
            emit_json_report(build_json_report_payload(None, EXIT_USAGE, errors=[err_msg]), json_target)
        else:
            print(err_msg, file=sys.stderr)
        return EXIT_USAGE

    raw_sources, target_arg = split_cli_paths_and_target(args.paths, output_arg=args.output_path, to_ext=args.to_ext)
    if not raw_sources:
        err_msg = "Kullanım hatası: En az bir kaynak dosya veya klasör belirtilmelidir."
        if json_target:
            emit_json_report(build_json_report_payload(None, EXIT_USAGE, options=options, errors=[err_msg]), json_target)
        else:
            print(err_msg, file=sys.stderr)
        return EXIT_USAGE

    operations, plan_errors, plan_rc = plan_batch_operations(
        raw_sources=raw_sources,
        target_arg=target_arg,
        to_ext=args.to_ext,
        from_ext=args.from_ext,
        recursive=bool(args.recursive),
        on_conflict=args.on_conflict,
        registry=registry,
        options=options,
    )
    if plan_errors:
        if json_target:
            emit_json_report(build_json_report_payload(None, plan_rc, options=options, errors=plan_errors), json_target)
        else:
            for err in plan_errors:
                print(f"Hata: {err}", file=sys.stderr)
        return plan_rc

    def _progress_cb(done: int, total: int, res: ConversionResult) -> None:
        if not json_to_stdout:
            _print_progress_line(done, total, res, bool(args.quiet), bool(args.verbose))

    summary = execute_batch_operations(operations, options, registry=registry, on_progress=_progress_cb)
    if not json_to_stdout and not args.quiet and (summary.total > 1 or args.verbose):
        mode_lbl = "Önizleme Özeti" if args.dry_run else "Toplu Özet"
        print(
            f"{mode_lbl}: Toplam={summary.total}, Başarılı={summary.succeeded}, "
            f"Atlanan={summary.skipped}, Hatalı={summary.failed}, Süre={summary.duration_ms:.1f} ms"
        )

    exit_code = EXIT_ERROR if summary.failed > 0 else EXIT_OK
    if json_target:
        write_err = emit_json_report(
            build_json_report_payload(summary, exit_code, options=options),
            json_target,
        )
        if write_err:
            print(f"Hata: {write_err}", file=sys.stderr)
            return EXIT_ERROR
    return exit_code
