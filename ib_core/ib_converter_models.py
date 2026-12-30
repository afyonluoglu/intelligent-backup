"""CLI dosya dönüştürme sistemi için veri modelleri ve standart çıkış kodu sabitleri."""

from dataclasses import dataclass, field
import os
from typing import List, Optional, Tuple

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


def normalize_ext(ext_or_path: str) -> str:
    """Uzantı ('pdf', '.PDF') veya dosya yolunu küçük harfli noktalı uzantıya ('.pdf') normalize eder."""
    raw = str(ext_or_path or "").strip()
    if not raw:
        return ""
    if ("/" in raw) or ("\\" in raw) or (raw.count(".") >= 1 and not raw.startswith(".")):
        ext = os.path.splitext(raw)[1]
    elif raw.startswith("."):
        ext = raw
    else:
        ext = f".{raw}"
    ext = ext.strip().lower()
    if not ext or ext == ".":
        return ""
    return ext if ext.startswith(".") else f".{ext}"


@dataclass
class ConvertOptions:
    """Tekli ve toplu CLI dönüşümleri için ortak çalışma seçeneklerini taşır."""

    quality: int = 92
    dpi: int = 150
    fit_page: str = "a4"
    pages: str = ""
    ocr: bool = False
    ocr_auto: bool = False
    ocr_lang: str = "tr-TR"
    pretty: bool = False
    minify: bool = False
    repair: bool = False
    indent: int = 2
    sort_keys: bool = False
    json_path: str = ""
    table_index: str = "all"
    resize: Optional[Tuple[int, int]] = None
    kvkk_mask: bool = False
    redact_labels: bool = True
    redact_custom: Tuple[str, ...] = ()
    on_conflict: str = "rename"
    dry_run: bool = False
    workers: int = 1
    quiet: bool = False
    verbose: bool = False


@dataclass(frozen=True)
class ConversionRoute:
    """Kaynak ve hedef uzantı arasındaki dönüşüm rotasını (tek veya çok adımlı) tanımlar."""

    src_ext: str
    dst_ext: str
    steps: Tuple[Tuple[str, str], ...] = ()
    is_multi_output: bool = False
    description: str = ""


@dataclass
class ConversionTask:
    """Çalıştırılmaya hazır tek bir dönüşüm veya birleştirme görevini temsil eder."""

    sources: Tuple[str, ...]
    dest_path: str
    src_ext: str
    dst_ext: str
    route: Optional[ConversionRoute] = None
    is_many_to_one: bool = False


@dataclass
class ConversionResult:
    """Tek bir dönüşüm görevinin başarı durumunu, üretilen dosyalarını ve süre bilgisini taşır."""

    ok: bool
    sources: Tuple[str, ...]
    outputs: Tuple[str, ...] = ()
    status: str = "converted"
    route_desc: str = ""
    message: str = ""
    error: str = ""
    duration_ms: float = 0.0


@dataclass
class BatchSummary:
    """Toplu CLI dönüşüm çalıştırmasının toplulaştırılmış sonuç özetini taşır."""

    total: int = 0
    succeeded: int = 0
    skipped: int = 0
    failed: int = 0
    duration_ms: float = 0.0
    results: List[ConversionResult] = field(default_factory=list)
