"""Yerel Disk ve USB ortamlarında yüksek hızlı os.scandir() dosya/klasör tarama motoru."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from fnmatch import fnmatchcase
import os
import re
import stat
import time

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_reparse_or_symlink
from ib_core.ib_src_content import (
    ContentSearchOptions,
    compile_content_pattern,
    search_file_content,
    search_zip_archive,
)
from ib_core.ib_src_mask_parser import MaskMatcher

NOISE_EXCLUDED_FOLDERS = frozenset({
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "$recycle.bin",
    "system volume information",
    ".ib_versions",
})

_SIZE_UNIT_MULT = {
    "B": 1,
    "KB": 1024,
    "MB": 1024 ** 2,
    "GB": 1024 ** 3,
}


@dataclass
class SearchConfig:
    """Gelişmiş Arama çalıştırma parametrelerini tutan yapılandırma nesnesi."""

    root_dirs: list = field(default_factory=list)
    include_mask: str = "*.*"
    exclude_mask: str = ""
    exclude_folders: str = ""
    skip_noise_folders: bool = True
    include_subfolders: bool = True
    max_depth: int = 0  # 0 = sınırsız alt klasör derinliği
    follow_symlinks: bool = False
    file_type_group: str = "all"
    target_kind: str = "files"  # files | folders | both | empty_only
    use_regex: bool = False
    case_sensitive: bool = False
    turkish_insensitive: bool = True
    auto_contains: bool = True
    match_full_path: bool = False
    min_size_bytes: int = None
    max_size_bytes: int = None
    date_field: str = "mtime"  # mtime | ctime | atime
    date_from_ts: float = None
    date_to_ts: float = None
    attr_hidden: str = "any"  # any | only | exclude
    attr_system: str = "any"
    attr_readonly: str = "any"
    attr_archive: str = "any"
    content_query: str = ""
    content_regex: bool = False
    content_case_sensitive: bool = False
    content_whole_word: bool = False
    content_invert_match: bool = False
    content_max_mb: float = 20.0
    search_in_zip: bool = False
    search_in_docx: bool = True
    search_in_udf: bool = True
    search_in_pdf: bool = True


@dataclass
class SearchResultItem:
    """Arama sonuç tablosundaki tek bir eşleşen dosya veya klasörü temsil eder."""

    name: str
    full_path: str
    parent_dir: str
    rel_dir: str
    rel_path: str
    is_folder: bool
    file_type: str
    size_bytes: int
    size_display: str
    mtime_ts: float
    date_display: str
    match_summary: str = "-"
    ext: str = ""
    match_lines: list = field(default_factory=list)
    match_count: int = 0
    is_archive_member: bool = False
    archive_path: str = ""
    member_name: str = ""
    duplicate_group_id: int = 0


@dataclass
class SearchStats:
    """Tarama oturumunun canlı ve final istatistiklerini tutar."""

    scanned_dirs: int = 0
    scanned_files: int = 0
    matched_count: int = 0
    total_matched_bytes: int = 0
    elapsed_sec: float = 0.0
    error_count: int = 0
    errors: list = field(default_factory=list)
    skipped_large_count: int = 0
    skipped_large_files: list = field(default_factory=list)
    cancelled: bool = False


def is_valid_local_search_dir(path):
    """Yolun MTP/sanal shell yolu olmadığını ve erişilebilir yerel Disk/USB klasörü olduğunu doğrular."""
    raw = str(path or "").strip()
    if not raw or raw.startswith("::") or raw.startswith("MTP:"):
        return False
    norm = os.path.normpath(raw)
    if len(norm) == 2 and norm[1] == ":":
        norm += os.sep
    try:
        return os.path.isdir(norm)
    except OSError:
        return False


def get_local_non_mtp_drives(device_list):
    """Cihaz listesinden MTP cihazları hariç tutarak yalnızca yerel DISK ve USB sürücüleri döndürür."""
    out = []
    for dev in device_list or []:
        if not isinstance(dev, dict):
            continue
        if dev.get("type") not in ("DISK", "USB"):
            continue
        d_path = str(dev.get("path") or "").strip()
        if is_valid_local_search_dir(d_path):
            out.append(dict(dev))
    return out


def parse_size_to_bytes(value_text, unit_text="KB"):
    """Kullanıcı boyut metnini ve birimini tam bayt değerine çevirir; boşsa None döndürür."""
    raw = str(value_text or "").strip().replace(",", ".")
    if not raw:
        return None
    val = float(raw)
    if val < 0:
        raise ValueError("Boyut değeri negatif olamaz.")
    mult = _SIZE_UNIT_MULT.get(str(unit_text or "B").upper(), 1)
    return int(val * mult)


def compute_relative_date_range(preset_key, older_than_days=0, custom_from="", custom_to=""):
    """Göreli zaman seçimi veya özel YYYY-AA-GG tarih aralığından (from_ts, to_ts) üretir."""
    now = datetime.now()
    key = str(preset_key or "all")
    if key == "all":
        return None, None
    if key == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start.timestamp(), None
    if key == "last_24h":
        return (now - timedelta(hours=24)).timestamp(), None
    if key == "last_7d":
        return (now - timedelta(days=7)).timestamp(), None
    if key == "last_30d":
        return (now - timedelta(days=30)).timestamp(), None
    if key == "last_1y":
        return (now - timedelta(days=365)).timestamp(), None
    if key == "older_than_days":
        days = max(0, int(older_than_days or 0))
        cutoff = (now - timedelta(days=days)).timestamp()
        return None, cutoff
    if key == "custom":
        from_ts = None
        to_ts = None
        f_txt = str(custom_from or "").strip()
        t_txt = str(custom_to or "").strip()
        if f_txt:
            from_ts = datetime.strptime(f_txt, "%Y-%m-%d").replace(hour=0, minute=0, second=0).timestamp()
        if t_txt:
            to_ts = datetime.strptime(t_txt, "%Y-%m-%d").replace(hour=23, minute=59, second=59).timestamp()
        if from_ts is not None and to_ts is not None and from_ts > to_ts:
            raise ValueError("Başlangıç tarihi bitiş tarihinden büyük olamaz.")
        return from_ts, to_ts
    return None, None


class AdvancedSearchEngine:
    """Arka plan iş parçacığında çalışan, duraklatılabilir ve iptal edilebilir dosya arama motoru."""

    @staticmethod
    def _parse_exclude_folders(exclude_folders_str):
        """Hariç tutulacak klasör desenlerini normalize edilmiş küçük harf kümesine ayırır."""
        if not exclude_folders_str:
            return ()
        parts = [p.strip().replace("/", "\\").strip("\\").lower() for p in re.split(r"[;,]", str(exclude_folders_str))]
        return tuple(p for p in parts if p)

    @staticmethod
    def _should_prune_folder(folder_name, rel_folder, custom_patterns, skip_noise):
        """Alt klasörün erken budama ile atlanıp atlanmayacağını döndürür."""
        low_name = (folder_name or "").strip().lower()
        if skip_noise and low_name in NOISE_EXCLUDED_FOLDERS:
            return True
        low_rel = (rel_folder or "").replace("/", "\\").strip("\\").lower()
        for pat in custom_patterns:
            if fnmatchcase(low_name, pat) or fnmatchcase(low_rel, pat):
                return True
        return False

    @staticmethod
    def _matches_attr_flag(attrs, flag_mask, mode):
        """Tek bir Windows dosya özniteliğini üç durumlu (any/only/exclude) kurala göre sınar."""
        if mode == "any":
            return True
        has_flag = bool(attrs & flag_mask)
        if mode == "only":
            return has_flag
        if mode == "exclude":
            return not has_flag
        return True

    @classmethod
    def _matches_attributes(cls, st, config):
        """Dosya veya klasör stat sonucunu Windows öznitelik filtrelerine göre değerlendirir."""
        attrs = int(getattr(st, "st_file_attributes", 0) or 0)
        return (
            cls._matches_attr_flag(attrs, getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2), config.attr_hidden)
            and cls._matches_attr_flag(attrs, getattr(stat, "FILE_ATTRIBUTE_SYSTEM", 0x4), config.attr_system)
            and cls._matches_attr_flag(attrs, getattr(stat, "FILE_ATTRIBUTE_READONLY", 0x1), config.attr_readonly)
            and cls._matches_attr_flag(attrs, getattr(stat, "FILE_ATTRIBUTE_ARCHIVE", 0x20), config.attr_archive)
        )

    @staticmethod
    def _matches_date(st, config):
        """Seçili tarih alanını (mtime/ctime/atime) zaman aralığına göre değerlendirir."""
        if config.date_from_ts is None and config.date_to_ts is None:
            return True
        if config.date_field == "ctime":
            ts = float(getattr(st, "st_ctime", 0.0) or 0.0)
        elif config.date_field == "atime":
            ts = float(getattr(st, "st_atime", 0.0) or 0.0)
        else:
            ts = float(getattr(st, "st_mtime", 0.0) or 0.0)
        if config.date_from_ts is not None and ts < config.date_from_ts:
            return False
        if config.date_to_ts is not None and ts > config.date_to_ts:
            return False
        return True

    @staticmethod
    def _matches_size(fsize, is_folder, config):
        """Dosya boyutunu min/maks sınırlarına göre değerlendirir (klasörlerde boyut sınırı yoksa geçer)."""
        if is_folder:
            if config.target_kind == "empty_only":
                return True
            return config.min_size_bytes is None and config.max_size_bytes is None
        if config.min_size_bytes is not None and fsize < config.min_size_bytes:
            return False
        if config.max_size_bytes is not None and fsize > config.max_size_bytes:
            return False
        return True

    @staticmethod
    def _is_dir_empty(dir_path):
        """Klasörün tamamen boş olup olmadığını ilk öğeye bakarak hızlıca belirler."""
        try:
            with os.scandir(dir_path) as it:
                return next(it, None) is None
        except OSError:
            return False

    @staticmethod
    def _wait_if_paused(pause_event, cancel_event):
        """Duraklatma aktifken CPU harcamadan devam veya iptal sinyali bekler."""
        while pause_event is not None and pause_event.is_set():
            if cancel_event is not None and cancel_event.is_set():
                return True
            time.sleep(0.05)
        return bool(cancel_event is not None and cancel_event.is_set())

    @classmethod
    def run(cls, config, result_queue=None, pause_event=None, cancel_event=None, progress_cb=None):
        """Verilen SearchConfig'e göre yerel Disk/USB klasörlerini tarar ve SearchStats döndürür."""
        t0 = time.perf_counter()
        stats = SearchStats()
        matcher = MaskMatcher(
            include_mask=config.include_mask,
            exclude_mask=config.exclude_mask,
            file_type_group=config.file_type_group,
            use_regex=config.use_regex,
            case_sensitive=config.case_sensitive,
            turkish_insensitive=config.turkish_insensitive,
            auto_contains=config.auto_contains,
            match_full_path=config.match_full_path,
        )
        custom_exc_folders = cls._parse_exclude_folders(config.exclude_folders)
        max_depth = max(0, int(config.max_depth or 0))
        valid_roots = [os.path.normpath(r) for r in (config.root_dirs or []) if is_valid_local_search_dir(r)]

        content_opts = None
        content_pattern = None
        if str(getattr(config, "content_query", "") or ""):
            content_opts = ContentSearchOptions(
                query=config.content_query,
                use_regex=bool(config.content_regex),
                case_sensitive=bool(config.content_case_sensitive),
                whole_word=bool(config.content_whole_word),
                invert_match=bool(config.content_invert_match),
                max_file_mb=float(config.content_max_mb or 20.0),
                search_in_docx=bool(config.search_in_docx),
                search_in_udf=bool(config.search_in_udf),
                search_in_pdf=bool(getattr(config, "search_in_pdf", True)),
            )
            content_pattern = compile_content_pattern(content_opts)

        seen_dirs = set()
        last_prog_ts = 0.0

        for root_dir in valid_roots:
            if cls._wait_if_paused(pause_event, cancel_event):
                stats.cancelled = True
                break
            stack = [(root_dir, 0)]
            while stack:
                if cls._wait_if_paused(pause_event, cancel_event):
                    stats.cancelled = True
                    break
                cur_dir, depth = stack.pop()
                dir_key = os.path.normcase(os.path.abspath(cur_dir))
                if dir_key in seen_dirs:
                    continue
                seen_dirs.add(dir_key)
                stats.scanned_dirs += 1

                now_ts = time.perf_counter()
                if progress_cb and (now_ts - last_prog_ts) >= 0.1:
                    last_prog_ts = now_ts
                    stats.elapsed_sec = now_ts - t0
                    progress_cb(cur_dir, stats)

                try:
                    scandir_cm = os.scandir(cur_dir)
                except OSError as exc:
                    stats.error_count += 1
                    if len(stats.errors) < 200:
                        stats.errors.append(f"{cur_dir}: {exc}")
                    continue

                with scandir_cm as it:
                    sub_dirs_to_push = []
                    while True:
                        if cls._wait_if_paused(pause_event, cancel_event):
                            stats.cancelled = True
                            break
                        try:
                            entry = next(it, None)
                        except OSError as exc:
                            stats.error_count += 1
                            if len(stats.errors) < 200:
                                stats.errors.append(f"{cur_dir}: {exc}")
                            break
                        if entry is None:
                            break

                        try:
                            is_sym = False if config.follow_symlinks else is_reparse_or_symlink(entry)
                            if is_sym:
                                continue
                            is_dir = entry.is_dir(follow_symlinks=config.follow_symlinks)
                            st = entry.stat(follow_symlinks=config.follow_symlinks)
                        except OSError as exc:
                            stats.error_count += 1
                            if len(stats.errors) < 200:
                                stats.errors.append(f"{entry.path}: {exc}")
                            continue

                        rel_path = os.path.relpath(entry.path, root_dir)
                        rel_dir = os.path.relpath(cur_dir, root_dir)
                        if rel_dir == ".":
                            rel_dir = ".\\"

                        if is_dir:
                            if cls._should_prune_folder(entry.name, rel_path, custom_exc_folders, config.skip_noise_folders):
                                continue
                            can_descend = config.include_subfolders and (max_depth == 0 or depth < max_depth)
                            if can_descend:
                                sub_dirs_to_push.append((entry.path, depth + 1))

                            if config.target_kind in ("folders", "both", "empty_only"):
                                if config.target_kind == "empty_only" and not cls._is_dir_empty(entry.path):
                                    continue
                                if not cls._matches_attributes(st, config) or not cls._matches_date(st, config):
                                    continue
                                if not cls._matches_size(0, True, config):
                                    continue
                                if not matcher.matches(entry.name, rel_path, is_folder=True):
                                    continue
                                item = cls._build_result_item(entry.name, entry.path, cur_dir, rel_dir, rel_path, True, 0, st)
                                stats.matched_count += 1
                                if result_queue is not None:
                                    result_queue.put(item)
                        else:
                            stats.scanned_files += 1
                            if config.target_kind == "folders":
                                continue
                            fsize = int(st.st_size or 0)
                            is_zip_file = entry.name.lower().endswith(".zip")
                            if config.search_in_zip and is_zip_file:
                                zip_skipped = []
                                zip_hits = search_zip_archive(
                                    entry.path,
                                    root_dir,
                                    matcher,
                                    config,
                                    content_options=content_opts,
                                    pattern=content_pattern,
                                    cancel_event=cancel_event,
                                    skipped_large_out=zip_skipped,
                                )
                                for sk_path, sk_size in zip_skipped:
                                    stats.skipped_large_count += 1
                                    if len(stats.skipped_large_files) < 200:
                                        stats.skipped_large_files.append(f"{sk_path} ({MTPService.format_file_size(sk_size)})")
                                for z_item in zip_hits:
                                    stats.matched_count += 1
                                    stats.total_matched_bytes += z_item.size_bytes
                                    if result_queue is not None:
                                        result_queue.put(z_item)

                            if config.target_kind == "empty_only" and fsize != 0:
                                continue
                            if not cls._matches_size(fsize, False, config):
                                continue
                            if not cls._matches_attributes(st, config) or not cls._matches_date(st, config):
                                continue
                            if not matcher.matches(entry.name, rel_path, is_folder=False):
                                continue

                            item = cls._build_result_item(entry.name, entry.path, cur_dir, rel_dir, rel_path, False, fsize, st)
                            if content_pattern is not None and content_opts is not None:
                                if is_zip_file and config.search_in_zip:
                                    continue
                                cres = search_file_content(
                                    entry.path,
                                    content_opts,
                                    pattern=content_pattern,
                                    cancel_event=cancel_event,
                                )
                                if not cres.matched:
                                    if getattr(cres, "skipped_too_large", False):
                                        stats.skipped_large_count += 1
                                        if len(stats.skipped_large_files) < 200:
                                            stats.skipped_large_files.append(f"{entry.path} ({MTPService.format_file_size(fsize)})")
                                    continue
                                item.match_lines = cres.lines
                                item.match_count = cres.match_count
                                if content_opts.invert_match:
                                    item.match_summary = "İçermiyor"
                                elif not cres.lines:
                                    item.match_summary = "Eşleşti"
                                elif cres.encoding == "pdf-text":
                                    item.match_summary = f"{len({ml.line_no for ml in cres.lines})} sayfa"
                                elif cres.encoding in ("docx-xml", "udf-xml"):
                                    item.match_summary = f"{len(cres.lines)} paragraf"
                                else:
                                    item.match_summary = f"{len(cres.lines)} satır"

                            stats.matched_count += 1
                            stats.total_matched_bytes += fsize
                            if result_queue is not None:
                                result_queue.put(item)

                    if not stats.cancelled and sub_dirs_to_push:
                        stack.extend(reversed(sub_dirs_to_push))

            if stats.cancelled:
                break

        stats.elapsed_sec = time.perf_counter() - t0
        if progress_cb:
            progress_cb("", stats)
        return stats

    @staticmethod
    def _build_result_item(name, full_path, parent_dir, rel_dir, rel_path, is_folder, fsize, st):
        """Eşleşen dosya veya klasörden SearchResultItem veri nesnesi oluşturur."""
        mtime = float(getattr(st, "st_mtime", 0.0) or 0.0)
        try:
            date_disp = datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
        except (OSError, OverflowError, ValueError):
            date_disp = "-"
        if is_folder:
            return SearchResultItem(
                name=name,
                full_path=full_path,
                parent_dir=parent_dir,
                rel_dir=rel_dir,
                rel_path=rel_path,
                is_folder=True,
                file_type="Klasör",
                size_bytes=0,
                size_display="-",
                mtime_ts=mtime,
                date_display=date_disp,
                ext="",
            )
        ext = os.path.splitext(name)[1].lower()
        return SearchResultItem(
            name=name,
            full_path=full_path,
            parent_dir=parent_dir,
            rel_dir=rel_dir,
            rel_path=rel_path,
            is_folder=False,
            file_type=MTPService.get_file_type(ext),
            size_bytes=fsize,
            size_display=MTPService.format_file_size(fsize),
            mtime_ts=mtime,
            date_display=date_disp,
            ext=ext,
        )
