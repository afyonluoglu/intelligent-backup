"""Menü kullanım modlarının kimlik imzalı ve tam kapsamlı JSON dışa/içe aktarım motoru."""

from datetime import datetime
import hashlib
import json
import os
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from ib_core.ib_menu_catalog import MenuCatalog
from ib_core.ib_menu_manager import MenuAppearance, MenuManager

MENU_MODE_APP_ID = "intelligent_backup"
MENU_MODE_FORMAT = "intelligent_backup_menu_mode"
MENU_MODE_SIGNATURE = "IB-MENU-MODE-V1"
MENU_MODE_SCHEMA_VERSION = 1
PROFILES_JSON_FORMAT = "intelligent_backup_profiles"


class MenuModeImportError(ValueError):
    """JSON menü modu içe aktarımı sırasında doğrulama hatasını hata koduyla taşıyan istisna."""

    def __init__(self, code: str, message: str) -> None:
        """Hata kodunu ve kullanıcı dostu Türkçe mesajı başlatır."""
        super().__init__(message)
        self.code = str(code)
        self.message = str(message)


def compute_menu_payload_checksum(payload: Dict[str, Any]) -> str:
    """checksum_sha256 alanı hariç kanonik JSON verisi üzerinden SHA-256 özeti hesaplar."""
    clean = {k: v for k, v in payload.items() if k != "checksum_sha256"}
    canonical = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_menu_mode_export_payload(
    *,
    mode_name: str,
    disabled_item_ids: Iterable[str],
    appearance: Union[MenuAppearance, Dict[str, Any]],
    description: str = "",
    policy_mode: str = "blacklist",
    customize_context_menus: bool = False,
    app_version: str = "",
) -> Dict[str, Any]:
    """Menü seçimleri ve tüm Arayüz / Kullanım İşlemleri ayarlarıyla kimlik imzalı JSON sözlüğü üretir."""
    clean_name = str(mode_name or "").strip()
    if not clean_name:
        raise ValueError("Dışa aktarım için kullanım modu adı boş olamaz.")
    if MenuManager.is_reserved_mode_name(clean_name):
        raise ValueError(f"'{clean_name}' sistem modu adı dışa aktarılamaz.")

    app_obj = appearance if isinstance(appearance, MenuAppearance) else MenuAppearance.from_dict(appearance)
    disabled_sorted = sorted({str(i).strip() for i in (disabled_item_ids or ()) if str(i or "").strip()})

    payload: Dict[str, Any] = {
        "app_id": MENU_MODE_APP_ID,
        "format": MENU_MODE_FORMAT,
        "format_signature": MENU_MODE_SIGNATURE,
        "schema_version": MENU_MODE_SCHEMA_VERSION,
        "app_version": str(app_version or ""),
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "mode": {
            "name": clean_name,
            "description": str(description or "").strip(),
            "policy_mode": str(policy_mode or "blacklist").strip() or "blacklist",
            "customize_context_menus": bool(customize_context_menus),
            "disabled_item_ids": disabled_sorted,
        },
        "ui_appearance": app_obj.to_dict(),
    }
    payload["checksum_sha256"] = compute_menu_payload_checksum(payload)
    return payload


def export_menu_mode_json(
    file_path: str,
    *,
    mode_name: str,
    disabled_item_ids: Iterable[str],
    appearance: Union[MenuAppearance, Dict[str, Any]],
    description: str = "",
    policy_mode: str = "blacklist",
    customize_context_menus: bool = False,
    app_version: str = "",
) -> Dict[str, Any]:
    """Kullanım modu ve görünüm ayarlarını kimlik imzalı JSON dosyasına atomik olarak kaydeder."""
    payload = build_menu_mode_export_payload(
        mode_name=mode_name,
        disabled_item_ids=disabled_item_ids,
        appearance=appearance,
        description=description,
        policy_mode=policy_mode,
        customize_context_menus=customize_context_menus,
        app_version=app_version,
    )
    target = os.path.normpath(str(file_path))
    parent_dir = os.path.dirname(target)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    tmp_path = f"{target}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    os.replace(tmp_path, target)
    return payload


def _filter_imported_item_ids(
    raw_ids: List[str],
    catalog: Optional[MenuCatalog],
) -> Tuple[List[str], List[str], List[str]]:
    """İçe aktarılan ID listesini geçerli, bilinmeyen/eski ve kilitli olarak üç gruba ayırır."""
    unique_ids = sorted({str(i).strip() for i in raw_ids if str(i or "").strip()})
    if catalog is None:
        return unique_ids, [], []
    valid_ids: List[str] = []
    unknown_ids: List[str] = []
    ignored_locked_ids: List[str] = []
    locked_set = catalog.get_locked_item_ids()
    selectable_set = catalog.get_all_selectable_ids(include_context=True)

    for item_id in unique_ids:
        if item_id in locked_set:
            ignored_locked_ids.append(item_id)
        elif item_id not in selectable_set:
            unknown_ids.append(item_id)
        else:
            valid_ids.append(item_id)
    return valid_ids, unknown_ids, ignored_locked_ids


def parse_and_validate_menu_mode_json(
    file_path: str,
    *,
    catalog: Optional[MenuCatalog] = None,
    verify_checksum: bool = True,
    allow_reserved_names: bool = False,
) -> Dict[str, Any]:
    """JSON dosyasını kimlik imzası, şema sürümü ve bütünlük özetiyle doğrulayıp ayrıştırır.

    allow_reserved_names True verilirse yerleşik paketlerde ('Sade Kullanım' gibi) ayrılmış adlara izin verilir.
    """
    try:
        with open(file_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        raise MenuModeImportError("invalid_json", f"JSON dosyası okunamadı:\n{exc}") from exc
    except json.JSONDecodeError as exc:
        raise MenuModeImportError("invalid_json", f"Seçilen dosya geçerli bir JSON değil:\n{exc}") from exc

    if not isinstance(data, dict):
        raise MenuModeImportError(
            "foreign_json",
            "Seçilen JSON dosyası bir Intelligent Backup kullanım modu dosyası değil.",
        )

    if data.get("format") == PROFILES_JSON_FORMAT:
        raise MenuModeImportError(
            "profiles_json_wrong_screen",
            "Seçtiğiniz dosya bir Yedekleme Profili dosyasıdır; menü düzeni içermez.\n\n"
            "Profilleri yüklemek için 'Araçlar → Profilleri İçe Aktar (JSON)' menüsünü kullanın.",
        )

    if (
        data.get("app_id") != MENU_MODE_APP_ID
        or data.get("format") != MENU_MODE_FORMAT
        or data.get("format_signature") != MENU_MODE_SIGNATURE
        or not isinstance(data.get("mode"), dict)
        or not isinstance(data.get("ui_appearance"), dict)
    ):
        raise MenuModeImportError(
            "foreign_json",
            "Bu JSON dosyası geçerli bir Intelligent Backup kullanım modu kimlik imzası taşımıyor.\n\n"
            "Yabancı JSON dosyalarının içe aktarılması güvenlik nedeniyle engellendi.",
        )

    schema_ver = data.get("schema_version")
    if schema_ver != MENU_MODE_SCHEMA_VERSION:
        raise MenuModeImportError(
            "unsupported_schema",
            f"Desteklenmeyen şema sürümü: {schema_ver} (beklenen: {MENU_MODE_SCHEMA_VERSION}).",
        )

    if verify_checksum:
        expected_hash = str(data.get("checksum_sha256") or "").strip().lower()
        actual_hash = compute_menu_payload_checksum(data).lower()
        if not expected_hash or expected_hash != actual_hash:
            raise MenuModeImportError(
                "checksum_mismatch",
                "JSON dosyasının bütünlük imzası (SHA-256) uyuşmuyor. Dosya değiştirilmiş veya bozulmuş olabilir.",
            )

    mode_section = data["mode"]
    mode_name = str(mode_section.get("name") or "").strip()
    if not mode_name or (not allow_reserved_names and MenuManager.is_reserved_mode_name(mode_name)):
        raise MenuModeImportError(
            "invalid_mode_name",
            f"JSON içindeki kullanım modu adı geçersiz veya sistem tarafından ayrılmış: '{mode_name}'",
        )

    raw_disabled = mode_section.get("disabled_item_ids", [])
    if not isinstance(raw_disabled, list):
        raise MenuModeImportError(
            "foreign_json",
            "JSON içindeki 'disabled_item_ids' alanı geçerli bir liste değil.",
        )

    raw_enabled = mode_section.get("enabled_item_ids", [])
    if not isinstance(raw_enabled, list):
        raise MenuModeImportError(
            "foreign_json",
            "JSON içindeki 'enabled_item_ids' alanı geçerli bir liste değil.",
        )

    valid_ids, unknown_ids, ignored_locked_ids = _filter_imported_item_ids(raw_disabled, catalog)
    valid_enabled, _unknown_enabled, _ignored_enabled = _filter_imported_item_ids(raw_enabled, catalog)
    appearance = MenuAppearance.from_dict(data.get("ui_appearance"))
    raw_order = mode_section.get("display_order", None)
    display_order: Optional[int] = raw_order if isinstance(raw_order, int) and not isinstance(raw_order, bool) else None

    return {
        "mode_name": mode_name,
        "description": str(mode_section.get("description") or "").strip(),
        "policy_mode": str(mode_section.get("policy_mode") or "blacklist").strip() or "blacklist",
        "customize_context_menus": bool(mode_section.get("customize_context_menus", False)),
        "disabled_item_ids": valid_ids,
        "enabled_item_ids": valid_enabled,
        "unknown_item_ids": unknown_ids,
        "ignored_locked_ids": ignored_locked_ids,
        "appearance": appearance,
        "builtin_role": str(mode_section.get("builtin_role") or "").strip().lower(),
        "apply_appearance": bool(mode_section.get("apply_appearance", False)),
        "display_order": display_order,
        "exported_at": str(data.get("exported_at") or ""),
        "app_version": str(data.get("app_version") or ""),
        "schema_version": int(schema_ver),
    }
