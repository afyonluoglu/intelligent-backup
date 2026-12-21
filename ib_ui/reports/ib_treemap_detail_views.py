"""İnteraktif TreeMap detay penceresi için görünüm sabitleri, gruplama, sıralama ve seçim özeti yardımcıları."""

from typing import Any, Dict, List, Sequence, Tuple
from ib_core.ib_mtp_service import MTPService

VIEW_FILES = "📄 Tüm Dosyalar"
VIEW_FOLDERS = "📁 Alt Klasörlere Göre"
VIEW_EXTENSIONS = "🧩 Uzantılara Göre"
VIEW_ORDER = (VIEW_FILES, VIEW_FOLDERS, VIEW_EXTENSIONS)

FILE_COLUMNS_SPEC = (
    ("name", "Dosya Adı", 220, "w"),
    ("folder", "Klasör (Toplam Boyut)", 270, "w"),
    ("ext", "Uzantı", 75, "center"),
    ("size_bytes", "Boyut", 100, "e"),
    ("box_pct", "Pay %", 70, "e"),
    ("date", "Tarih", 130, "center"),
    ("sim_status", "Yedekleme", 90, "center"),
)

FOLDER_COLUMNS_SPEC = (
    ("folder", "Klasör Yolu", 340, "w"),
    ("file_count", "Toplam Dosya", 115, "e"),
    ("direct_count", "Doğrudan", 95, "e"),
    ("size_bytes", "Toplam Boyut", 125, "e"),
    ("box_pct", "Pay %", 80, "e"),
    ("top_ext", "Baskın Uzantı", 120, "center"),
)

EXT_COLUMNS_SPEC = (
    ("ext", "Uzantı", 120, "w"),
    ("file_count", "Dosya Sayısı", 115, "e"),
    ("size_bytes", "Toplam Boyut", 125, "e"),
    ("avg_bytes", "Ort. Boyut", 120, "e"),
    ("box_pct", "Pay %", 80, "e"),
    ("max_file", "En Büyük Dosya", 315, "w"),
)

DESC_DEFAULT_COLS = frozenset(
    ("size_bytes", "box_pct", "date", "file_count", "direct_count", "avg_bytes", "max_file")
)


def get_columns_spec(view_mode: str):
    """Seçili görünüm moduna ait sütun tanım demetini döndürür."""
    if view_mode == VIEW_FOLDERS:
        return FOLDER_COLUMNS_SPEC
    if view_mode == VIEW_EXTENSIONS:
        return EXT_COLUMNS_SPEC
    return FILE_COLUMNS_SPEC


def group_records_by_folder(
    records: Sequence[Dict[str, Any]],
    box_total_bytes: int = 0,
    query: str = "",
) -> List[Dict[str, Any]]:
    """Dosya kayıtlarını alt klasörler dahil özyinelemeli toplam boyut, adet ve baskın uzantıyla gruplar."""
    groups: Dict[str, Dict[str, Any]] = {}

    def _touch(folder_key: str) -> Dict[str, Any]:
        entry = groups.get(folder_key)
        if entry is None:
            entry = {
                "folder": folder_key,
                "file_count": 0,
                "direct_count": 0,
                "size_bytes": 0,
                "ext_bytes": {},
            }
            groups[folder_key] = entry
        return entry

    for rec in records:
        fsize = int(rec.get("size_bytes") or 0)
        ext = str(rec.get("ext") or "(uzantısız)")
        folder_val = str(rec.get("folder") or "(Kök)")
        if folder_val == "(Kök)":
            g = _touch("(Kök)")
            g["file_count"] += 1
            g["direct_count"] += 1
            g["size_bytes"] += fsize
            g["ext_bytes"][ext] = g["ext_bytes"].get(ext, 0) + fsize
            continue

        parts = [p for p in folder_val.split("\\") if p]
        prefix = ""
        for idx, part in enumerate(parts):
            prefix = f"{prefix}\\{part}" if prefix else part
            g = _touch(prefix)
            g["file_count"] += 1
            g["size_bytes"] += fsize
            g["ext_bytes"][ext] = g["ext_bytes"].get(ext, 0) + fsize
            if idx == len(parts) - 1:
                g["direct_count"] += 1

    denom = int(box_total_bytes or 0) or sum(int(r.get("size_bytes") or 0) for r in records)
    rows: List[Dict[str, Any]] = []
    for g in groups.values():
        ext_map = g["ext_bytes"]
        top_ext = max(ext_map.items(), key=lambda kv: kv[1])[0] if ext_map else "-"
        rows.append({
            "folder": g["folder"],
            "file_count": g["file_count"],
            "direct_count": g["direct_count"],
            "size_bytes": g["size_bytes"],
            "box_pct": (g["size_bytes"] / denom * 100.0) if denom > 0 else 0.0,
            "top_ext": top_ext,
        })

    q = str(query or "").strip().lower()
    if q and not any(ch in q for ch in ("*", "?")):
        terms = [t for t in q.split() if t]
        matched = [row for row in rows if all(t in row["folder"].lower() for t in terms)]
        if matched:
            return matched
    return rows


def sort_folder_groups(
    rows: Sequence[Dict[str, Any]],
    sort_col: str = "size_bytes",
    sort_reverse: bool = True,
) -> List[Dict[str, Any]]:
    """Alt klasör özet satırlarını belirtilen sütun ve yöne göre sıralar."""
    if sort_col == "folder":
        key_fn = lambda r: r["folder"].lower()
    elif sort_col == "file_count":
        key_fn = lambda r: r["file_count"]
    elif sort_col == "direct_count":
        key_fn = lambda r: r["direct_count"]
    elif sort_col == "box_pct":
        key_fn = lambda r: r["box_pct"]
    elif sort_col == "top_ext":
        key_fn = lambda r: (r["top_ext"].lower(), -r["size_bytes"])
    else:
        key_fn = lambda r: r["size_bytes"]
    return sorted(rows, key=key_fn, reverse=sort_reverse)


def group_records_by_extension(
    records: Sequence[Dict[str, Any]],
    box_total_bytes: int = 0,
) -> List[Dict[str, Any]]:
    """Dosya kayıtlarını uzantıya göre toplam boyut, adet, ortalama boyut ve en büyük dosyayla gruplar."""
    groups: Dict[str, Dict[str, Any]] = {}
    for rec in records:
        ext = str(rec.get("ext") or "(uzantısız)")
        fsize = int(rec.get("size_bytes") or 0)
        fname = str(rec.get("name") or "")
        entry = groups.get(ext)
        if entry is None:
            groups[ext] = {
                "ext": ext,
                "file_count": 1,
                "size_bytes": fsize,
                "max_file_size": fsize,
                "max_file_name": fname,
            }
        else:
            entry["file_count"] += 1
            entry["size_bytes"] += fsize
            if fsize > entry["max_file_size"]:
                entry["max_file_size"] = fsize
                entry["max_file_name"] = fname

    denom = int(box_total_bytes or 0) or sum(int(r.get("size_bytes") or 0) for r in records)
    rows: List[Dict[str, Any]] = []
    for entry in groups.values():
        cnt = entry["file_count"]
        tot = entry["size_bytes"]
        max_sz = entry["max_file_size"]
        max_name = entry["max_file_name"]
        rows.append({
            "ext": entry["ext"],
            "file_count": cnt,
            "size_bytes": tot,
            "avg_bytes": int(round(tot / cnt)) if cnt > 0 else 0,
            "box_pct": (tot / denom * 100.0) if denom > 0 else 0.0,
            "max_file_size": max_sz,
            "max_file_name": max_name,
            "max_file": f"{max_name} ({MTPService.format_file_size(max_sz)})" if max_name else "-",
        })
    return rows


def sort_extension_groups(
    rows: Sequence[Dict[str, Any]],
    sort_col: str = "size_bytes",
    sort_reverse: bool = True,
) -> List[Dict[str, Any]]:
    """Uzantı özet satırlarını belirtilen sütun ve yöne göre sıralar."""
    if sort_col == "ext":
        key_fn = lambda r: r["ext"].lower()
    elif sort_col == "file_count":
        key_fn = lambda r: r["file_count"]
    elif sort_col == "avg_bytes":
        key_fn = lambda r: r["avg_bytes"]
    elif sort_col == "box_pct":
        key_fn = lambda r: r["box_pct"]
    elif sort_col == "max_file":
        key_fn = lambda r: r["max_file_size"]
    else:
        key_fn = lambda r: r["size_bytes"]
    return sorted(rows, key=key_fn, reverse=sort_reverse)


def summarize_selected_view_rows(
    view_mode: str,
    selected_rows: Sequence[Dict[str, Any]],
    denom_bytes: int = 0,
) -> Tuple[int, int, float]:
    """Aktif görünümde seçili satırların (mükerrer sayım olmadan) dosya adedini, boyutunu ve payını döndürür."""
    if not selected_rows:
        return 0, 0, 0.0

    if view_mode == VIEW_FOLDERS:
        ordered = sorted(
            selected_rows,
            key=lambda r: (0 if r.get("folder") == "(Kök)" else len(str(r.get("folder", ""))), str(r.get("folder", ""))),
        )
        accepted_prefixes: List[str] = []
        file_count = 0
        total_bytes = 0
        for row in ordered:
            folder_val = str(row.get("folder") or "")
            if folder_val != "(Kök)" and any(
                folder_val.startswith(pref + "\\") for pref in accepted_prefixes
            ):
                continue
            if folder_val != "(Kök)":
                accepted_prefixes.append(folder_val)
            file_count += int(row.get("file_count") or 0)
            total_bytes += int(row.get("size_bytes") or 0)
    elif view_mode == VIEW_EXTENSIONS:
        file_count = sum(int(r.get("file_count") or 0) for r in selected_rows)
        total_bytes = sum(int(r.get("size_bytes") or 0) for r in selected_rows)
    else:
        file_count = len(selected_rows)
        total_bytes = sum(int(r.get("size_bytes") or 0) for r in selected_rows)

    denom = int(denom_bytes or 0)
    pct = (total_bytes / denom * 100.0) if denom > 0 else 0.0
    return file_count, total_bytes, pct
