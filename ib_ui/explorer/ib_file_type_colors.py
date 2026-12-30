"""Program genelindeki dosya türü satır renkleri (yazı, arka plan, stil) için merkezi yönetici ve DB/JSON yardımcıları."""

import hashlib
import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

SETTING_FILE_TYPE_COLORS = "file_type_colors_json"
PRESET_FILE_TYPE_COLORS_FILENAME = "ib_file_type_colors.json"
FILE_TYPE_COLORS_APP_ID = "intelligent_backup"
FILE_TYPE_COLORS_FORMAT = "intelligent_backup_file_type_colors"
FILE_TYPE_COLORS_SIGNATURE = "IB-FILE-TYPE-COLORS-V1"
FILE_TYPE_COLORS_SCHEMA_VERSION = 1


class FileTypeColorsImportError(ValueError):
    """İmzasız, geçersiz veya bozuk Dosya Türleri JSON dosyaları için hata sınıfı."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = str(code)
        self.message = str(message)


def compute_file_type_colors_checksum(payload: Dict[str, Any]) -> str:
    """checksum_sha256 hariç kanonik JSON verisi üzerinden SHA-256 özeti hesaplar."""
    clean = {k: v for k, v in payload.items() if k != "checksum_sha256"}
    canonical = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_file_type_colors_export_payload(rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Dosya türü renk kurallarını IB-FILE-TYPE-COLORS-V1 imzalı JSON zarfına dönüştürür."""
    payload: Dict[str, Any] = {
        "app_id": FILE_TYPE_COLORS_APP_ID,
        "format": FILE_TYPE_COLORS_FORMAT,
        "format_signature": FILE_TYPE_COLORS_SIGNATURE,
        "schema_version": FILE_TYPE_COLORS_SCHEMA_VERSION,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "rules": clone_rules(rules),
    }
    payload["checksum_sha256"] = compute_file_type_colors_checksum(payload)
    return payload


def parse_and_validate_file_type_colors_payload(data: Any) -> List[Dict[str, Any]]:
    """İmzalı JSON zarfını, format/imza alanlarını ve SHA-256 özetini doğrulayıp kural listesini döndürür."""
    if not isinstance(data, dict):
        raise FileTypeColorsImportError(
            "invalid_root",
            "Bu dosya geçerli bir Dosya Türleri renk paketi değil (kök nesne JSON sözlüğü olmalıdır).",
        )
    if data.get("app_id") != FILE_TYPE_COLORS_APP_ID:
        raise FileTypeColorsImportError(
            "wrong_app",
            "Bu JSON dosyası Intelligent Backup uygulamasına ait değil.",
        )
    if data.get("format") != FILE_TYPE_COLORS_FORMAT or data.get("format_signature") != FILE_TYPE_COLORS_SIGNATURE:
        raise FileTypeColorsImportError(
            "wrong_signature",
            f"Bu JSON dosyası, *Dosya Türü* penceresinden içe aktarılabilecek bir renk tanım bilgisi içermiyor! Yalnızca '{FILE_TYPE_COLORS_SIGNATURE}' imzalı JSON dosyaları, renk tanımları için içe aktarılabilir.",
        )
    if int(data.get("schema_version") or 0) != FILE_TYPE_COLORS_SCHEMA_VERSION:
        raise FileTypeColorsImportError(
            "unsupported_version",
            "Desteklenmeyen Dosya Türleri renk şema sürümü.",
        )
    expected = str(data.get("checksum_sha256") or "").strip().lower()
    actual = compute_file_type_colors_checksum(data).lower()
    if not expected or expected != actual:
        raise FileTypeColorsImportError(
            "checksum_mismatch",
            "Dosya bütünlük doğrulaması (SHA-256) başarısız. Dosya bozulmuş veya elle değiştirilmiş olabilir.",
        )
    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list):
        raise FileTypeColorsImportError("invalid_rules", "JSON içindeki 'rules' alanı bir liste olmalıdır.")
    return clone_rules(raw_rules)


def load_bundled_file_type_color_rules(search_dirs: Optional[List[str]] = None) -> Optional[List[Dict[str, Any]]]:
    """ib_presets/ib_file_type_colors.json dosyasını tarar; geçerli ve imzalıysa kuralları döndürür."""
    from ib_core.ib_menu_presets import get_bundled_presets_dirs

    for folder in get_bundled_presets_dirs(search_dirs):
        candidate = os.path.join(folder, PRESET_FILE_TYPE_COLORS_FILENAME)
        if not os.path.isfile(candidate):
            continue
        try:
            return import_rules_from_json(candidate)
        except Exception:
            continue
    return None

PRESET_FILE_TYPE_COLORS: Tuple[Tuple[str, str], ...] = (
    ("Yeşil", "#6BFD47"),
    ("Turkuaz", "#67e8f9"),
    ("Amber", "#fbbf24"),
    ("Mor", "#c084fc"),
    ("Mercan", "#fb7185"),
    ("Turuncu", "#fb923c"),
    ("Mavi", "#60a5fa"),
    ("Limon", "#a3e635"),
    ("Gül", "#f472b6"),
    ("Gri", "#cbd5e1"),
)

DEFAULT_FILE_TYPE_COLOR_RULES: Tuple[Dict[str, Any], ...] = (
    {"extensions": [".py", ".pyw"], "fg": "#6BFD47", "bg": "", "bold": False, "italic": False, "enabled": True},
    {"extensions": [".md", ".markdown"], "fg": "#67e8f9", "bg": "", "bold": False, "italic": False, "enabled": True},
    {"extensions": [".json", ".jsonl", ".ndjson"], "fg": "#fbbf24", "bg": "", "bold": False, "italic": False, "enabled": True},
    {"extensions": [".docx"], "fg": "#c084fc", "bg": "", "bold": False, "italic": False, "enabled": True},
)

_ACTIVE_RULES: List[Dict[str, Any]] = [dict(r, extensions=list(r["extensions"])) for r in DEFAULT_FILE_TYPE_COLOR_RULES]
_REGISTERED_TREES: List[Any] = []


def normalize_hex(value: Any, allow_empty: bool = False, fallback: str = "") -> str:
    """Hex renk kodunu '#rrggbb' biçimine getirir; geçersizse fallback döndürür."""
    text = str(value or "").strip()
    if not text:
        return "" if allow_empty else fallback
    if not text.startswith("#"):
        text = f"#{text}"
    if len(text) == 4 and all(c in "0123456789abcdefABCDEF" for c in text[1:]):
        text = "#" + "".join(c * 2 for c in text[1:])
    if len(text) == 7 and all(c in "0123456789abcdefABCDEF" for c in text[1:]):
        return text.lower()
    return fallback


def parse_extensions(raw: Any) -> List[str]:
    """Virgül/noktalı virgül/boşlukla ayrılmış uzantıları küçük harfli '.ext' listesine çevirir."""
    if isinstance(raw, (list, tuple, set)):
        parts = [str(p) for p in raw]
    else:
        text = str(raw or "").replace(";", ",").replace(" ", ",")
        parts = text.split(",")
    result: List[str] = []
    seen = set()
    for p in parts:
        tok = p.strip().lower()
        if not tok:
            continue
        if not tok.startswith("."):
            tok = f".{tok}"
        if tok == "." or tok in seen:
            continue
        seen.add(tok)
        result.append(tok)
    return result


def format_extensions(extensions: List[str]) -> str:
    """Uzantı listesini okunabilir '; ' ile birleştirilmiş metin olarak döndürür."""
    return "; ".join(parse_extensions(extensions))


def normalize_rule(rule: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Tek bir dosya türü renk kuralını doğrular ve standart sözlük biçimine dönüştürür."""
    if not isinstance(rule, dict):
        return None
    exts = parse_extensions(rule.get("extensions", []))
    if not exts:
        return None
    fg = normalize_hex(rule.get("fg"), allow_empty=False, fallback="#e2e8f0")
    bg = normalize_hex(rule.get("bg"), allow_empty=True, fallback="")
    return {
        "extensions": exts,
        "fg": fg,
        "bg": bg,
        "bold": bool(rule.get("bold", False)),
        "italic": bool(rule.get("italic", False)),
        "enabled": bool(rule.get("enabled", True)),
    }


def clone_rules(rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Kural listesinin bağımsız derin kopyasını döndürür."""
    out: List[Dict[str, Any]] = []
    for r in rules or []:
        nr = normalize_rule(r)
        if nr is not None:
            out.append(nr)
    return out


def get_default_file_type_rules(search_dirs: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """ib_presets/ib_file_type_colors.json varsa onu, yoksa koddaki varsayılan renk kurallarını döndürür."""
    bundled = load_bundled_file_type_color_rules(search_dirs=search_dirs)
    if bundled is not None and len(bundled) > 0:
        return clone_rules(bundled)
    return clone_rules(list(DEFAULT_FILE_TYPE_COLOR_RULES))


def get_active_file_type_rules() -> List[Dict[str, Any]]:
    """Program genelinde etkin olan dosya türü renk kurallarının kopyasını döndürür."""
    return clone_rules(_ACTIVE_RULES)


def set_active_file_type_rules(rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Etkin dosya türü renk kurallarını günceller ve kayıtlı tüm tablolarda etiketleri yeniler."""
    global _ACTIVE_RULES
    _ACTIVE_RULES = clone_rules(rules)
    refresh_all_registered_trees()
    return get_active_file_type_rules()


def load_file_type_rules(db: Any = None) -> List[Dict[str, Any]]:
    """Veritabanından kayıtlı dosya türü renk kurallarını okur; yoksa varsayılanları döndürür."""
    if db is not None and hasattr(db, "get_setting"):
        raw = str(db.get_setting(SETTING_FILE_TYPE_COLORS, "") or "").strip()
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return clone_rules(parsed)
            except Exception:
                pass
    return get_default_file_type_rules()


def save_file_type_rules(db: Any, rules: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Dosya türü renk kurallarını JSON olarak veritabanına kaydeder."""
    cleaned = clone_rules(rules)
    if db is not None and hasattr(db, "set_setting"):
        db.set_setting(SETTING_FILE_TYPE_COLORS, json.dumps(cleaned, ensure_ascii=False))
    return cleaned


def load_and_apply_file_type_rules(db: Any = None) -> List[Dict[str, Any]]:
    """Veritabanındaki renk kurallarını yükleyip etkin hale getirir."""
    return set_active_file_type_rules(load_file_type_rules(db))


def find_rule_conflicts(
    rules: List[Dict[str, Any]],
    extensions: List[str],
    exclude_index: Optional[int] = None,
) -> List[Tuple[int, str]]:
    """Verilen uzantılardan başka bir kuralda zaten tanımlı olan (indeks, uzantı) çiftlerini döndürür."""
    target = set(parse_extensions(extensions))
    conflicts: List[Tuple[int, str]] = []
    for idx, rule in enumerate(rules or []):
        if exclude_index is not None and idx == exclude_index:
            continue
        for ext in parse_extensions(rule.get("extensions", [])):
            if ext in target:
                conflicts.append((idx, ext))
    return conflicts


def rule_tag_name(index: int) -> str:
    """Belirtilen kural indeksi için Treeview tag adını üretir."""
    return f"ftype_rule_{int(index)}"


def configure_tree_file_type_tags(tree: Any, rules: Optional[List[Dict[str, Any]]] = None) -> None:
    """Verilen ttk.Treeview nesnesine tüm aktif dosya türü renk/stil tag tanımlarını uygular."""
    if tree is None:
        return
    try:
        if hasattr(tree, "winfo_exists") and not tree.winfo_exists():
            return
    except Exception:
        return

    from ib_ui.explorer.ib_table_style import TABLE_FONT_FAMILY, get_table_font_size

    active = _ACTIVE_RULES if rules is None else clone_rules(rules)
    base_size = get_table_font_size()
    # Önceki olası ekstra tag'ları temizle
    for idx in range(max(len(active) + 16, 48)):
        t_name = rule_tag_name(idx)
        try:
            tree.tag_configure(t_name, foreground="", background="", font=())
        except Exception:
            break

    for idx, rule in enumerate(active):
        if not rule.get("enabled", True):
            continue
        opts: Dict[str, Any] = {"foreground": rule["fg"]}
        if rule.get("bg"):
            opts["background"] = rule["bg"]
        weight = "bold" if rule.get("bold") else "normal"
        slant = "italic" if rule.get("italic") else "roman"
        if rule.get("bold") or rule.get("italic"):
            opts["font"] = (TABLE_FONT_FAMILY, base_size, weight, slant)
        try:
            tree.tag_configure(rule_tag_name(idx), **opts)
        except Exception:
            pass


def register_file_type_tree(tree: Any, reapply_cb: Any = None) -> None:
    """Bir ttk.Treeview nesnesini canlı dosya türü renk ve satır etiketi güncellemeleri için kaydeder."""
    if tree is None:
        return
    for idx, entry in enumerate(_REGISTERED_TREES):
        existing_tree = entry[0] if isinstance(entry, tuple) else entry
        if existing_tree is tree:
            _REGISTERED_TREES[idx] = (tree, reapply_cb)
            configure_tree_file_type_tags(tree)
            return
    _REGISTERED_TREES.append((tree, reapply_cb))
    configure_tree_file_type_tags(tree)


def refresh_all_registered_trees() -> None:
    """Kayıtlı ve hâlâ açık olan tüm tablolarda dosya türü renk tag'larını ve mevcut satırları canlı günceller."""
    alive: List[Any] = []
    for entry in _REGISTERED_TREES:
        tree, reapply_cb = entry if isinstance(entry, tuple) else (entry, None)
        try:
            if tree is not None and tree.winfo_exists():
                configure_tree_file_type_tags(tree)
                if callable(reapply_cb):
                    reapply_cb()
                alive.append((tree, reapply_cb))
        except Exception:
            pass
    _REGISTERED_TREES[:] = alive


def reapply_tree_tags_from_map(tree: Any, item_map: Dict[str, Any]) -> None:
    """Verilen tablodaki mevcut satırların tag değerlerini güncel dosya türü kurallarına göre yeniden atar."""
    if tree is None or not isinstance(item_map, dict):
        return
    for iid in tree.get_children(""):
        item = item_map.get(iid)
        if item is None:
            continue
        if isinstance(item, dict):
            name = item.get("name", "")
            is_dir = bool(item.get("is_folder") or item.get("is_parent_nav"))
        else:
            name = getattr(item, "name", "")
            is_dir = bool(getattr(item, "is_folder", False))
        try:
            tree.item(iid, tags=get_tags_for_filename(name, is_folder=is_dir))
        except Exception:
            pass


def get_tags_for_filename(filename: str, is_folder: bool = False, rules: Optional[List[Dict[str, Any]]] = None) -> Tuple[str, ...]:
    """Dosya adına karşılık gelen aktif renk kuralı tag'ını döndürür (klasörler için boş demet)."""
    if is_folder:
        return ()
    ext = os.path.splitext(str(filename or ""))[1].lower()
    if not ext:
        return ()
    active = _ACTIVE_RULES if rules is None else rules
    for idx, rule in enumerate(active):
        if not rule.get("enabled", True):
            continue
        if ext in parse_extensions(rule.get("extensions", [])):
            return (rule_tag_name(idx),)
    return ()


def export_rules_to_json(path: str, rules: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Dosya türü renk kurallarını IB-FILE-TYPE-COLORS-V1 imzalı JSON dosyasına kaydeder."""
    payload = build_file_type_colors_export_payload(rules)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return payload


def import_rules_from_json(path: str) -> List[Dict[str, Any]]:
    """Yalnızca geçerli imzalı (IB-FILE-TYPE-COLORS-V1) ve SHA-256 doğrulamalı JSON dosyasından kuralları yükler."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise FileTypeColorsImportError("invalid_json", f"Dosya geçerli bir JSON değil: {exc}") from exc
    return parse_and_validate_file_type_colors_payload(data)
