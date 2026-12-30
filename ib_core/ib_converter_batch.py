"""Toplu (batch) dosya çevrimi, wildcard genişletme, hiyerarşi koruma, çoktan-teke birleştirme ve çakışma yönetimi."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import glob
import os
import tempfile
import threading
import time
from typing import Callable, List, Optional, Sequence, Set, Tuple

from ib_core.ib_converter_models import (
    EXIT_ERROR,
    EXIT_OK,
    EXIT_USAGE,
    BatchSummary,
    ConversionResult,
    ConvertOptions,
    normalize_ext,
)
from ib_core.ib_converter_registry import ConverterRegistry, get_default_registry
from ib_core.ib_image_converter import SUPPORTED_IMAGE_CONVERT_EXTS, convert_images_to_pdf
from ib_core.ib_pdf_ops import merge_pdf_files


@dataclass
class PlannedOperation:
    """Çalıştırılmaya veya --dry-run ile önizlenmeye hazır tekil/çoktan-teke dönüşüm planı."""

    sources: Tuple[str, ...]
    dest_path: str
    src_ext: str
    dst_ext: str
    route_desc: str
    conflict_action: str = "CREATE"
    is_many_to_one: bool = False


def _same_abs_path(path_a: str, path_b: str) -> bool:
    """İki yolun aynı fiziksel dosyayı gösterip göstermediğini kontrol eder."""
    if not path_a or not path_b:
        return False
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))


def _is_dir_like_target(raw_target: str) -> bool:
    """Hedef dizenin bir klasör yolunu ifade edip etmediğini uzantı ve ayraçlardan belirler."""
    val = str(raw_target or "").strip()
    if not val:
        return False
    if val.endswith(("/", "\\")) or os.path.isdir(val):
        return True
    if not os.path.exists(val) and not glob.has_magic(val) and normalize_ext(val) == "":
        return True
    return False


def _parse_from_filter(from_ext: str) -> Set[str]:
    """--from filtresindeki tek veya virgülle ayrılmış uzantıları normalize edilmiş kümeye dönüştürür."""
    result: Set[str] = set()
    for part in str(from_ext or "").replace(";", ",").split(","):
        norm = normalize_ext(part.strip().lstrip("*"))
        if norm:
            result.add(norm)
    return result


def _wildcard_base_root(pattern: str) -> str:
    """Joker karakter içeren bir yol deseninin sabit üst klasör kökünü döndürür."""
    abs_pat = os.path.abspath(pattern)
    parts = abs_pat.split(os.sep)
    fixed: List[str] = []
    for part in parts:
        if any(ch in part for ch in ("*", "?", "[")):
            break
        fixed.append(part)
    if not fixed:
        return os.path.dirname(abs_pat)
    joined = os.sep.join(fixed)
    if len(joined) == 2 and joined[1] == ":":
        joined += os.sep
    return joined if os.path.isdir(joined) else os.path.dirname(joined)


def split_cli_paths_and_target(paths: List[str], output_arg: str = "", to_ext: str = "") -> Tuple[List[str], str]:
    """Konumsal CLI yol listesini (kaynak_girdileri, hedef_argümanı) ikilisine ayrıştırır."""
    cleaned = [str(p).strip() for p in (paths or []) if str(p).strip()]
    out_raw = str(output_arg or "").strip()
    if out_raw:
        return cleaned, out_raw
    if len(cleaned) <= 1:
        return cleaned, ""
    if not normalize_ext(to_ext):
        return cleaned[:-1], cleaned[-1]

    last = cleaned[-1]
    if _is_dir_like_target(last):
        return cleaned[:-1], last
    if (
        len(cleaned) == 2
        and not os.path.exists(last)
        and not glob.has_magic(last)
        and normalize_ext(last) == normalize_ext(to_ext)
    ):
        return [cleaned[0]], last
    return cleaned, ""


def expand_source_inputs(
    raw_sources: Sequence[str],
    from_ext: str = "",
    recursive: bool = False,
    registry: Optional[ConverterRegistry] = None,
    target_ext: str = "",
    options: Optional[ConvertOptions] = None,
) -> Tuple[List[Tuple[str, str]], List[str]]:
    """Dosya, klasör ve wildcard desenlerini Windows uyumlu biçimde (dosya_yolu, kök_dizin) listesine açar."""
    reg = registry or get_default_registry()
    allowed_exts = _parse_from_filter(from_ext)
    norm_target = normalize_ext(target_ext)
    allow_pdf_self = bool(
        options and (getattr(options, "kvkk_mask", False) or str(getattr(options, "pages", "") or "").strip())
    )
    seen: Set[str] = set()
    expanded: List[Tuple[str, str]] = []
    errors: List[str] = []

    def _accept_file(abs_p: str, base_root: str, strict_from_dir: bool) -> None:
        key = os.path.normcase(abs_p)
        if key in seen:
            return
        ext = normalize_ext(abs_p)
        if allowed_exts and ext not in allowed_exts:
            return
        if not allowed_exts and strict_from_dir:
            if not reg.get_supported_targets(ext):
                return
            if ext == norm_target == ".pdf" and not allow_pdf_self:
                return
            if norm_target and reg.resolve_route(ext, norm_target, options=options) is None:
                return
        seen.add(key)
        expanded.append((abs_p, base_root))

    for token in raw_sources or ():
        raw = str(token or "").strip()
        if not raw:
            continue
        if glob.has_magic(raw):
            matches = [m for m in glob.glob(raw, recursive=recursive) if os.path.isfile(m)]
            matches.sort(key=lambda p: p.lower())
            if not matches:
                errors.append(f"Eşleşen dosya bulunamadı: {raw}")
                continue
            base_root = _wildcard_base_root(raw)
            for match in matches:
                _accept_file(os.path.abspath(match), base_root, strict_from_dir=False)
        elif os.path.isdir(raw):
            root_dir = os.path.abspath(raw)
            found_any = False
            if recursive:
                for cur_root, dirs, files in os.walk(root_dir):
                    dirs.sort(key=lambda d: d.lower())
                    files.sort(key=lambda f: f.lower())
                    for fn in files:
                        found_any = True
                        _accept_file(os.path.join(cur_root, fn), root_dir, strict_from_dir=True)
            else:
                for fn in sorted(os.listdir(root_dir), key=lambda f: f.lower()):
                    fp = os.path.join(root_dir, fn)
                    if os.path.isfile(fp):
                        found_any = True
                        _accept_file(fp, root_dir, strict_from_dir=True)
            if not found_any:
                errors.append(f"Klasörde dosya bulunamadı: {raw}")
        elif os.path.isfile(raw):
            abs_p = os.path.abspath(raw)
            _accept_file(abs_p, os.path.dirname(abs_p), strict_from_dir=False)
        else:
            errors.append(f"Kaynak dosya veya klasör bulunamadı: {raw}")

    return expanded, errors


def resolve_conflict_path(dest_path: str, on_conflict: str, reserved_paths: Set[str]) -> Tuple[str, str]:
    """Hedef dosya çakışmasını rename/skip/overwrite politikasına göre çözer."""
    abs_dest = os.path.abspath(dest_path)
    norm_key = os.path.normcase(abs_dest)
    mode = str(on_conflict or "rename").strip().lower()
    if mode not in ("rename", "skip", "overwrite"):
        mode = "rename"

    if not os.path.exists(abs_dest) and norm_key not in reserved_paths:
        reserved_paths.add(norm_key)
        return abs_dest, "CREATE"

    if mode == "skip":
        return abs_dest, "SKIP"
    if mode == "overwrite":
        reserved_paths.add(norm_key)
        return abs_dest, "OVERWRITE"

    parent = os.path.dirname(abs_dest)
    stem, ext = os.path.splitext(os.path.basename(abs_dest))
    counter = 1
    while True:
        candidate = os.path.join(parent, f"{stem} ({counter}){ext}")
        cand_key = os.path.normcase(candidate)
        if not os.path.exists(candidate) and cand_key not in reserved_paths:
            reserved_paths.add(cand_key)
            return candidate, "RENAME"
        counter += 1


def plan_batch_operations(
    raw_sources: Sequence[str],
    target_arg: str = "",
    to_ext: str = "",
    from_ext: str = "",
    recursive: bool = False,
    on_conflict: str = "rename",
    registry: Optional[ConverterRegistry] = None,
    options: Optional[ConvertOptions] = None,
) -> Tuple[List[PlannedOperation], List[str], int]:
    """Kaynak ve hedef girdilerden doğrulanmış dönüşüm/birleştirme plan listesi üretir."""
    reg = registry or get_default_registry()
    norm_to = normalize_ext(to_ext)
    raw_tgt = str(target_arg or "").strip()

    target_is_dir = _is_dir_like_target(raw_tgt)
    target_is_file = bool(raw_tgt and not target_is_dir)
    dst_ext_from_file = normalize_ext(raw_tgt) if target_is_file else ""
    eff_dst_ext = dst_ext_from_file or norm_to

    expanded, errors = expand_source_inputs(
        raw_sources,
        from_ext=from_ext,
        recursive=recursive,
        registry=reg,
        target_ext=eff_dst_ext,
        options=options,
    )
    if errors:
        return [], errors, EXIT_ERROR
    if not expanded:
        return [], ["Dönüştürülecek uygun kaynak dosya bulunamadı."], EXIT_ERROR

    if not eff_dst_ext:
        return [], ["Hedef dosya uzantısı veya --to <uzantı> belirtilmelidir."], EXIT_USAGE

    reserved: Set[str] = set()
    operations: List[PlannedOperation] = []

    # Çoktan-teke (Many-to-One): birden fazla dosya -> tek .pdf
    if len(expanded) >= 2 and target_is_file:
        if eff_dst_ext != ".pdf":
            return [], [
                f"Birden fazla kaynak dosya ({len(expanded)}) tek bir '{eff_dst_ext}' dosyasına birleştirilemez. "
                "Hedef olarak bir klasör (veya --to) ya da tek bir .pdf dosyası belirtin."
            ], EXIT_USAGE
        src_paths = tuple(p for p, _root in expanded)
        src_exts = {normalize_ext(p) for p in src_paths}
        if src_exts.issubset(SUPPORTED_IMAGE_CONVERT_EXTS):
            route_desc = f"IMG({len(src_paths)}) -> PDF"
        elif src_exts == {".pdf"}:
            route_desc = f"PDF({len(src_paths)}) -> PDF (merge)"
        else:
            return [], [
                "Çoktan-teke PDF birleştirme yalnızca aynı gruptaki görseller veya PDF dosyaları için desteklenir."
            ], EXIT_USAGE
        dest_p, action = resolve_conflict_path(os.path.abspath(raw_tgt), on_conflict, reserved)
        operations.append(
            PlannedOperation(
                sources=src_paths,
                dest_path=dest_p,
                src_ext=next(iter(src_exts)),
                dst_ext=".pdf",
                route_desc=route_desc,
                conflict_action=action,
                is_many_to_one=True,
            )
        )
        return operations, [], EXIT_OK

    # Bire-bir / toplu dönüşüm planı
    target_dir = os.path.abspath(raw_tgt) if target_is_dir else ""
    for src_path, base_root in expanded:
        src_ext = normalize_ext(src_path)
        route = reg.resolve_route(src_ext, eff_dst_ext, options=options)
        if route is None:
            return [], [reg.describe_unsupported_error(src_ext, eff_dst_ext)], EXIT_USAGE

        src_stem = os.path.splitext(os.path.basename(src_path))[0] or "cikti"
        out_stem = src_stem
        if (
            options
            and getattr(options, "kvkk_mask", False)
            and not target_is_file
            and not src_stem.lower().endswith("_maskeli")
        ):
            out_stem = f"{src_stem}_maskeli"
        if target_is_dir:
            if recursive and base_root:
                rel_dir = os.path.relpath(os.path.dirname(src_path), base_root)
                dest_base_dir = target_dir if rel_dir in ("", ".") else os.path.join(target_dir, rel_dir)
            else:
                dest_base_dir = target_dir
            raw_dest = os.path.join(dest_base_dir, f"{out_stem}{eff_dst_ext}")
        elif target_is_file:
            raw_dest = os.path.abspath(raw_tgt)
            if src_ext == ".pdf" and eff_dst_ext == ".pdf" and _same_abs_path(src_path, raw_dest):
                return [], ["PDF -> PDF işleminde hedef dosya kaynak PDF ile aynı olamaz."], EXIT_ERROR
        else:
            raw_dest = os.path.join(os.path.dirname(src_path), f"{out_stem}{eff_dst_ext}")

        final_dest, action = resolve_conflict_path(raw_dest, on_conflict, reserved)
        operations.append(
            PlannedOperation(
                sources=(src_path,),
                dest_path=final_dest,
                src_ext=src_ext,
                dst_ext=eff_dst_ext,
                route_desc=route.description,
                conflict_action=action,
                is_many_to_one=False,
            )
        )
    return operations, [], EXIT_OK


def _run_many_to_one(op: PlannedOperation, options: ConvertOptions) -> ConversionResult:
    """Çoklu görsel veya çoklu PDF dosyalarını tek hedef PDF'te (gerekirse atomik) birleştirir."""
    t0 = time.perf_counter()
    target = op.dest_path
    needs_atomic = any(_same_abs_path(s, target) for s in op.sources)
    tmp_path = ""
    write_target = target
    if needs_atomic:
        parent = os.path.dirname(os.path.abspath(target)) or "."
        os.makedirs(parent, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix=".ib_m2o_", suffix=".pdf", dir=parent)
        os.close(fd)
        write_target = tmp_path

    try:
        src_exts = {normalize_ext(s) for s in op.sources}
        if src_exts.issubset(SUPPORTED_IMAGE_CONVERT_EXTS):
            ok, count, err = convert_images_to_pdf(list(op.sources), write_target, fit_page=options.fit_page)
            msg = f"{count} görsel"
        else:
            ok, count, err = merge_pdf_files(list(op.sources), write_target)
            msg = f"{count} sayfa"
        if not ok:
            return ConversionResult(ok=False, sources=op.sources, status="failed", route_desc=op.route_desc, error=err)
        if needs_atomic and tmp_path:
            os.replace(tmp_path, target)
        return ConversionResult(
            ok=True,
            sources=op.sources,
            outputs=(target,),
            status="converted",
            route_desc=op.route_desc,
            message=msg,
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _run_single_with_atomic_guard(
    op: PlannedOperation,
    options: ConvertOptions,
    reg: ConverterRegistry,
) -> ConversionResult:
    """Tekli dönüşümü çalıştırır; kaynak=hedef OVERWRITE durumunda geçici dosya ile atomik değiştirir."""
    src = op.sources[0]
    if op.conflict_action == "OVERWRITE" and _same_abs_path(src, op.dest_path):
        parent = os.path.dirname(os.path.abspath(op.dest_path)) or "."
        fd, tmp_path = tempfile.mkstemp(prefix=".ib_ovw_", suffix=op.dst_ext, dir=parent)
        os.close(fd)
        try:
            res = reg.convert_single(src, tmp_path, options=options)
            if not res.ok:
                return res
            os.replace(tmp_path, op.dest_path)
            res.outputs = (op.dest_path,)
            return res
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
    return reg.convert_single(src, op.dest_path, options=options)


_OCR_THREAD_LOCK = threading.Lock()


def _needs_serial_lock(op: PlannedOperation, options: ConvertOptions) -> bool:
    """Windows WinRT OCR veya iş parçacığına duyarlı görevler için seri kilit gerekip gerekmediğini döndürür."""
    if "[OCR" in str(op.route_desc or ""):
        return True
    if bool(getattr(options, "ocr", False)) or bool(getattr(options, "ocr_auto", False)):
        return True
    if op.src_ext in SUPPORTED_IMAGE_CONVERT_EXTS and op.dst_ext in (".txt", ".md"):
        return True
    return False


def _execute_single_operation(
    op: PlannedOperation,
    options: ConvertOptions,
    reg: ConverterRegistry,
) -> ConversionResult:
    """Tek bir planlanmış dönüşüm görevini hata izolasyonu ve OCR seri kilidiyle çalıştırır."""
    if options.dry_run:
        return ConversionResult(
            ok=True,
            sources=op.sources,
            outputs=(op.dest_path,),
            status="dry_run",
            route_desc=op.route_desc,
            message=op.conflict_action,
        )
    if op.conflict_action == "SKIP":
        return ConversionResult(
            ok=True,
            sources=op.sources,
            outputs=(op.dest_path,),
            status="skipped",
            route_desc=op.route_desc,
            message="Mevcut hedef atlandı",
        )
    try:
        if _needs_serial_lock(op, options):
            with _OCR_THREAD_LOCK:
                return _run_many_to_one(op, options) if op.is_many_to_one else _run_single_with_atomic_guard(op, options, reg)
        return _run_many_to_one(op, options) if op.is_many_to_one else _run_single_with_atomic_guard(op, options, reg)
    except Exception as exc:
        return ConversionResult(
            ok=False,
            sources=op.sources,
            status="failed",
            route_desc=op.route_desc,
            error=f"Görev yürütme hatası: {exc}",
        )


def _tally_result(summary: BatchSummary, res: ConversionResult) -> None:
    """Tekil dönüşüm sonucunu BatchSummary sayaçlarına işler."""
    if res.status == "dry_run":
        summary.succeeded += 1
    elif res.status == "skipped":
        summary.skipped += 1
    elif res.ok:
        summary.succeeded += 1
    else:
        summary.failed += 1


def execute_batch_operations(
    operations: Sequence[PlannedOperation],
    options: ConvertOptions,
    registry: Optional[ConverterRegistry] = None,
    on_progress: Optional[Callable[[int, int, ConversionResult], None]] = None,
) -> BatchSummary:
    """Planlanan dönüşüm/birleştirme işlemlerini (--workers paralel ve OCR korumalı) yürütür."""
    reg = registry or get_default_registry()
    total = len(operations)
    summary = BatchSummary(total=total)
    t0 = time.perf_counter()

    eff_workers = max(1, int(getattr(options, "workers", 1) or 1))
    if eff_workers == 1 or total <= 1 or options.dry_run:
        for idx, op in enumerate(operations):
            res = _execute_single_operation(op, options, reg)
            summary.results.append(res)
            _tally_result(summary, res)
            if on_progress is not None:
                on_progress(idx + 1, total, res)
        summary.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return summary

    ordered_results: List[Optional[ConversionResult]] = [None] * total
    progress_lock = threading.Lock()
    completed = 0
    max_workers = min(eff_workers, total)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_execute_single_operation, op, options, reg): idx
            for idx, op in enumerate(operations)
        }
        for future in as_completed(future_map):
            idx = future_map[future]
            try:
                res = future.result()
            except Exception as exc:
                op = operations[idx]
                res = ConversionResult(
                    ok=False,
                    sources=op.sources,
                    status="failed",
                    route_desc=op.route_desc,
                    error=f"Paralel görev hatası: {exc}",
                )
            ordered_results[idx] = res
            if on_progress is not None:
                with progress_lock:
                    completed += 1
                    on_progress(completed, total, res)

    for res in ordered_results:
        if res is not None:
            summary.results.append(res)
            _tally_result(summary, res)
    summary.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return summary
