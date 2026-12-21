import os
import re
import time
from datetime import datetime
from fnmatch import fnmatchcase
from functools import lru_cache
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_hidden_or_system_path
from ib_core.ib_version_manager import VersionManager


@lru_cache(maxsize=256)
def _parse_mask_tuple_cached(mask_str):
    """Maske metnini bir kez ayrıştırıp önbelleklenmiş demet olarak döndürür."""
    if not mask_str:
        return ()
    raw = str(mask_str)
    parts = raw.split(";") if ";" in raw else raw.split(",")
    cleaned = []
    for p in parts:
        token = p.strip().replace("/", "\\")
        if token:
            cleaned.append(token.lower())
    return tuple(cleaned)


@lru_cache(maxsize=128)
def _parse_date_bound_ts(date_text, end_of_day=False):
    """YYYY-AA-GG tarih metnini önbelleklenmiş epoch zaman damgasına dönüştürür."""
    if not date_text:
        return None
    try:
        dt = datetime.strptime(date_text, "%Y-%m-%d")
        if end_of_day:
            dt = dt.replace(hour=23, minute=59, second=59)
        return dt.timestamp()
    except ValueError:
        return None


class BackupFilterMixin:
    """Include/Exclude maskeleri ve gelişmiş tarih/boyut/öznitelik filtrelerini uygulayan Mixin sınıfı."""

    @staticmethod
    def _extract_folder_pattern(pat_clean):
        """Klasör içeriğini kapsayan ('klasor\\*.*' veya 'klasor\\*') deseninden klasör desenini ayırır."""
        if pat_clean.endswith("\\*.*"):
            return pat_clean[:-4].strip("\\")
        if pat_clean.endswith("\\*"):
            return pat_clean[:-2].strip("\\")
        return None

    @staticmethod
    def _match_folder_segments(dir_parts, folder_pat):
        """Klasör parça dizisi içinde verilen klasör deseninin ardışık parça eşleşmesi yapıp yapmadığını döndürür."""
        pat_parts = [p for p in folder_pat.split("\\") if p]
        k = len(pat_parts)
        if k == 0 or len(dir_parts) < k:
            return False
        return any(
            all(fnmatchcase(dir_parts[i + j], pat_parts[j]) for j in range(k))
            for i in range(len(dir_parts) - k + 1)
        )

    @classmethod
    def is_match_pattern(cls, rel_path, file_name, pattern):
        """Tek bir maske desenini dosya adı veya göreli yol (alt klasör derinliği dahil) ile karşılaştırır."""
        rel_norm = rel_path.replace("/", "\\").lstrip("\\").lower()
        name_norm = file_name.lower()
        pat = pattern.replace("/", "\\").lstrip("\\").lower()

        if pat in ("*", "*.*"):
            return True

        # Desende klasör ayracı varsa göreli yol ve alt klasör segmentleri üzerinden kontrol et
        if "\\" in pat:
            if rel_norm == pat:
                return True
            if fnmatchcase(rel_norm, pat):
                return True
            rel_parts = [p for p in rel_norm.split("\\") if p]
            folder_pat = cls._extract_folder_pattern(pat)
            if folder_pat and cls._match_folder_segments(rel_parts[:-1], folder_pat):
                return True
            return any(fnmatchcase("\\".join(rel_parts[i:]), pat) for i in range(1, len(rel_parts)))

        # Klasör ayracı yoksa hem dosya adına hem göreli yola bak (köşeli parantez içeren birebir adları da destekler)
        if name_norm == pat or rel_norm == pat:
            return True
        return fnmatchcase(name_norm, pat) or fnmatchcase(rel_norm, pat)

    @classmethod
    def should_include_file(cls, rel_path, file_name, include_mask_str, exclude_mask_str):
        """Bir dosyanın Include ve Exclude maskelerine göre kopyalanıp kopyalanmayacağını belirler."""
        include_patterns = _parse_mask_tuple_cached(include_mask_str or "")
        exclude_patterns = _parse_mask_tuple_cached(exclude_mask_str or "")

        # 1. Exclude kontrolü (Eşleşirse hariç tut)
        for exc_pat in exclude_patterns:
            if cls.is_match_pattern(rel_path, file_name, exc_pat):
                return False

        # 2. Include kontrolü (Boşsa tümünü dahil et)
        if not include_patterns:
            return True

        for inc_pat in include_patterns:
            if cls.is_match_pattern(rel_path, file_name, inc_pat):
                return True

        return False

    @classmethod
    def is_folder_excluded(cls, rel_folder_path, folder_name, exclude_mask_str):
        """Alt klasörün tamamının exclude maskesiyle dışlanıp dışlanmadığını kontrol eder."""
        name_norm = (folder_name or "").strip().lower()
        if VersionManager.is_version_folder_name(folder_name):
            return True

        exclude_patterns = _parse_mask_tuple_cached(exclude_mask_str or "")
        if not exclude_patterns:
            return False

        rel_norm = rel_folder_path.replace("/", "\\").strip("\\").lower()
        rel_parts = [p for p in rel_norm.split("\\") if p]

        for pat in exclude_patterns:
            pat_clean = pat.replace("/", "\\").strip("\\").lower()
            if pat_clean in (rel_norm, name_norm):
                return True
            if "\\" in pat_clean:
                folder_pat = cls._extract_folder_pattern(pat_clean)
                if folder_pat and cls._match_folder_segments(rel_parts, folder_pat):
                    return True
        return False

    @classmethod
    def matches_advanced_filters(cls, source_item, parent_folder, profile_options=None, size_bytes=None, mtime_ts=None):
        """Dosyanın profildeki gelişmiş boyut, tarih/yaş ve gizli/sistem filtrelerine uyup uymadığını kontrol eder."""
        if not profile_options:
            return True

        if profile_options.get("skip_hidden_system", True):
            try:
                if hasattr(source_item, "_file_attrs"):
                    if int(source_item._file_attrs or 0) & 0x6:
                        return False
                elif getattr(source_item, "IsFileSystem", False):
                    p = getattr(source_item, "Path", "") or ""
                    if p and is_hidden_or_system_path(p):
                        return False
            except Exception:
                pass

        min_mb = profile_options.get("min_size_mb")
        max_mb = profile_options.get("max_size_mb")
        if min_mb is not None or max_mb is not None:
            sz = size_bytes if size_bytes is not None else MTPService.extract_item_size_bytes(source_item, parent_folder)
            if min_mb is not None and sz < int(float(min_mb) * 1024 * 1024):
                return False
            if max_mb is not None and sz > int(float(max_mb) * 1024 * 1024):
                return False

        recent_days = profile_options.get("recent_days")
        date_from = (profile_options.get("date_from") or "").strip()
        date_to = (profile_options.get("date_to") or "").strip()
        if recent_days is not None or date_from or date_to:
            mtime = mtime_ts if mtime_ts is not None else MTPService.extract_item_mtime(source_item)
            if mtime is None:
                return False
            if recent_days is not None:
                cutoff = time.time() - (int(recent_days) * 86400)
                if mtime < cutoff:
                    return False
            if date_from:
                dt_from = _parse_date_bound_ts(date_from, end_of_day=False)
                if dt_from is not None and mtime < dt_from:
                    return False
            if date_to:
                dt_to = _parse_date_bound_ts(date_to, end_of_day=True)
                if dt_to is not None and mtime > dt_to:
                    return False

        return True
