"""COM/MTP bağımlılığı olmadan dosya boyutu, sayı, tarih biçimlendirme ve tek kaynak dosya türü haritası."""

from datetime import datetime
import os
import re

_BIDI_CTRL_RE = re.compile(r"[\u200e\u200f\u202a-\u202e]")
_SIZE_STR_RE = re.compile(r"([\d\.,]+)\s*(PB|TB|GB|MB|KB|B|bayt|bytes)", re.IGNORECASE)

VIDEO_EXTS = frozenset({".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp"})
IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".ico", ".heic", ".raw", ".svg"})
PREVIEW_IMAGE_EXTS = frozenset({".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".ico"})
AUDIO_EXTS = frozenset({".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"})
DOC_EXTS = frozenset({".pdf", ".doc", ".docx", ".udf", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".md", ".csv", ".rtf"})
ARCHIVE_EXTS = frozenset({".zip", ".rar", ".7z", ".tar", ".gz", ".iso"})
TEXT_EXTS = frozenset({
    ".txt", ".py", ".pyw", ".md", ".json", ".log", ".csv", ".ini", ".xml",
    ".yaml", ".yml", ".bat", ".ps1", ".html", ".css", ".js", ".dart", ".rs", ".sql",
})

EXT_METADATA = {
    **{e: ("Video", "🎬") for e in VIDEO_EXTS},
    **{e: ("Resim", "🖼️") for e in IMAGE_EXTS},
    **{e: ("Ses", "🎵") for e in AUDIO_EXTS},
    **{e: ("Belge", "📑") for e in DOC_EXTS},
    **{e: ("Arşiv", "🗜️") for e in ARCHIVE_EXTS},
}

_SIZE_MULTIPLIERS = {
    "B": 1,
    "BAYT": 1,
    "BYTES": 1,
    "KB": 1024,
    "MB": 1024 ** 2,
    "GB": 1024 ** 3,
    "TB": 1024 ** 4,
    "PB": 1024 ** 5,
}

_DATETIME_FORMATS = (
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
)


def get_file_type(ext):
    """Dosya uzantısından standart kategori adını ('Resim', 'Video', 'Belge', 'Dosya' vb.) döndürür."""
    return EXT_METADATA.get((ext or "").lower(), ("Dosya", "📄"))[0]


def get_file_icon(ext):
    """Dosya uzantısından standart kategori emoji ikonunu döndürür."""
    return EXT_METADATA.get((ext or "").lower(), ("Dosya", "📄"))[1]


def format_number_tr(value):
    """Tam sayıyı binlik ayıracı nokta olacak şekilde biçimlendirir (Örn: 1.234.567)."""
    try:
        return f"{int(value or 0):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def format_file_size(size_bytes, turkish_locale=False):
    """Bayt cinsinden dosya boyutunu okunabilir metne (B/KB/MB/GB/TB/PB) çevirir."""
    try:
        val = float(size_bytes)
    except (TypeError, ValueError):
        return "0,00 B" if turkish_locale else "0 B"
    if val <= 0:
        return "0,00 B" if turkish_locale else "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0:
            if turkish_locale:
                num = f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                return f"{num} {unit}"
            if unit == "B":
                return f"{int(val)} B"
            return f"{val:.2f} {unit}"
        val /= 1024.0
    if turkish_locale:
        num = f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{num} PB"
    return f"{val:.2f} PB"


def parse_size_string(size_text):
    """Windows Shell'den dönen '4,82 MB' veya '120 KB' gibi metinleri bayt tam sayısına dönüştürür."""
    if not size_text:
        return 0
    cleaned = _BIDI_CTRL_RE.sub("", str(size_text)).strip()
    match = _SIZE_STR_RE.search(cleaned)
    if not match:
        return 0
    num_str = match.group(1)
    unit = match.group(2).upper()

    if "," in num_str and "." in num_str:
        num_str = num_str.replace(".", "").replace(",", ".")
    elif "," in num_str:
        parts = num_str.split(",")
        if len(parts[-1]) == 3 and len(parts[0]) >= 1:
            num_str = num_str.replace(",", "")
        else:
            num_str = num_str.replace(",", ".")

    try:
        val = float(num_str)
    except ValueError:
        return 0
    return int(val * _SIZE_MULTIPLIERS.get(unit, 1))


def parse_datetime_safe(raw_value):
    """ISO veya boşluklu tarih/zaman metnini güvenli biçimde datetime nesnesine çevirir; geçersizse None döndürür."""
    text = str(raw_value or "").strip()
    if not text or text == "-":
        return None
    if len(text) > 19 and text[10:11] in ("T", " "):
        text = text[:19]
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def format_timestamp_short(raw_value, include_seconds=False):
    """ISO zaman damgasını okunabilir 'YYYY-AA-GG SS:DD' (veya saniyeli) metnine dönüştürür."""
    text = str(raw_value or "").strip()
    if not text or text == "-":
        return "-"
    limit = 19 if include_seconds else 16
    return text.replace("T", " ")[:limit]


def sort_items_by_type_and_extension(items, get_type, get_name, get_is_folder, reverse=False):
    """Öğe listesini önce ana tür, sonra uzantı, aynı uzantı içinde ise daima A'dan Z'ye dosya adına göre yerinde sıralar."""
    items.sort(key=lambda x: str(get_name(x) or "").lower())
    items.sort(
        key=lambda x: (
            str(get_type(x) or "").lower(),
            "" if get_is_folder(x) else os.path.splitext(str(get_name(x) or ""))[1].lower(),
        ),
        reverse=bool(reverse),
    )
    return items


def sort_file_list_items(items, col_key, reverse=False):
    """Ana sağ dosya listesi öğelerini verilen sütun anahtarına ('name'/'type'/'size'/'date') göre yerinde sıralar."""
    rev = bool(reverse)
    if col_key == "size":
        items.sort(key=lambda x: (x.get("size_bytes", 0), str(x.get("name", "")).lower()), reverse=rev)
    elif col_key == "type":
        sort_items_by_type_and_extension(
            items,
            get_type=lambda x: x.get("type", ""),
            get_name=lambda x: x.get("name", ""),
            get_is_folder=lambda x: x.get("is_folder", False),
            reverse=rev,
        )
    elif col_key == "date":
        items.sort(
            key=lambda x: ("" if x.get("date") == "-" else x.get("date", ""), str(x.get("name", "")).lower()),
            reverse=rev,
        )
    else:
        items.sort(key=lambda x: str(x.get("name", "")).lower(), reverse=rev)
    return items
