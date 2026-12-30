"""Kurulum paketiyle dağıtılan yerleşik ön ayar paketlerini (ib_presets/) tarayan ve doğrulayan modül."""

from dataclasses import dataclass
import os
import sys
from typing import Dict, List, Optional, Sequence, Set, Tuple

from ib_core.ib_logger import get_logger
from ib_core.ib_menu_catalog import MenuCatalog, fold_turkish_search
from ib_core.ib_menu_io import MenuModeImportError, parse_and_validate_menu_mode_json
from ib_core.ib_menu_manager import MODE_SIMPLE, PRESET_MODE_PREFIX, SIMPLE_MODE_LABEL, MenuAppearance

PRESETS_DIR_NAME = "ib_presets"
SIMPLE_PRESET_ROLE = "simple"
OTHER_PRESET_ROLE = "other"
SIMPLE_PRESET_FILENAMES = frozenset({"ib_preset_sade.json", "sade_kullanim.json", "sade.json"})
ENV_PRESETS_DIR = "IB_PRESETS_DIR"
LEGACY_ENV_PRESETS_DIR = "IB_MENU_PRESETS_DIR"

_logger = get_logger("ib_presets")


@dataclass(frozen=True)
class BundledMenuPreset:
    """ib_presets klasöründen yüklenmiş, SHA-256 doğrulamalı tek bir kullanım paketi tanımı."""

    preset_id: str
    mode_name: str
    description: str
    policy_mode: str
    customize_context_menus: bool
    disabled_item_ids: Tuple[str, ...]
    enabled_item_ids: Tuple[str, ...]
    appearance: MenuAppearance
    apply_appearance: bool
    role: str
    file_path: str
    display_order: Optional[int] = None

    @property
    def mode_key(self) -> str:
        """Veritabanı ve MenuManager tarafından kullanılan benzersiz mod anahtarını döndürür."""
        if self.role == SIMPLE_PRESET_ROLE:
            return MODE_SIMPLE
        return f"{PRESET_MODE_PREFIX}{self.preset_id}"

    def resolve_disabled_ids(self, catalog: Optional[MenuCatalog] = None) -> Set[str]:
        """Politika türüne (blacklist/whitelist) ve kilitli öğelere göre kapatılacak menü kimliklerini hesaplar."""
        locked = catalog.get_locked_item_ids() if catalog is not None else set()
        if self.policy_mode.lower() == "whitelist" and catalog is not None:
            all_ids = catalog.get_all_selectable_ids(include_context=True)
            allowed = set(self.enabled_item_ids)
            return {item_id for item_id in all_ids if item_id not in allowed and item_id not in locked}
        return {item_id for item_id in self.disabled_item_ids if item_id and item_id not in locked}


def get_bundled_presets_dirs(extra_dirs: Optional[Sequence[str]] = None) -> List[str]:
    """Yerleşik menü paketlerinin aranacağı mevcut dizinleri öncelik sırasıyla (tekrarsız) döndürür.

    extra_dirs verildiğinde (ör. izole testler) yalnızca o dizinler kontrol edilir.
    """
    candidates: List[str] = []
    if extra_dirs is not None:
        candidates.extend(str(d) for d in extra_dirs if d)
    else:
        env_dir = (os.environ.get(ENV_PRESETS_DIR, "") or os.environ.get(LEGACY_ENV_PRESETS_DIR, "")).strip()
        if env_dir:
            candidates.append(env_dir)
        else:
            if bool(getattr(sys, "frozen", False)):
                exe_dir = os.path.dirname(os.path.abspath(sys.executable))
                candidates.append(os.path.join(exe_dir, PRESETS_DIR_NAME))
                meipass = str(getattr(sys, "_MEIPASS", "") or "").strip()
                if meipass:
                    candidates.append(os.path.join(meipass, PRESETS_DIR_NAME))
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            candidates.append(os.path.join(project_root, PRESETS_DIR_NAME))

    seen: Set[str] = set()
    existing: List[str] = []
    for raw_path in candidates:
        norm = os.path.normpath(os.path.abspath(raw_path))
        key = os.path.normcase(norm)
        if key in seen:
            continue
        if os.path.isdir(norm):
            seen.add(key)
            existing.append(norm)
    return existing


class MenuPresetRegistry:
    """Yerleşik kullanım paketlerini tarayıp bellek içinde önbellekleyen kayıt yöneticisi."""

    def __init__(
        self,
        catalog: Optional[MenuCatalog] = None,
        search_dirs: Optional[Sequence[str]] = None,
    ) -> None:
        """Kayıt yöneticisini başlatır ve mevcut dizinlerden tüm geçerli paketleri yükler."""
        self.catalog = catalog
        self._search_dirs = tuple(search_dirs) if search_dirs is not None else None
        self._simple_preset: Optional[BundledMenuPreset] = None
        self._other_presets: List[BundledMenuPreset] = []
        self._by_id: Dict[str, BundledMenuPreset] = {}
        self.reload(catalog=catalog)

    def reload(self, catalog: Optional[MenuCatalog] = None) -> List[BundledMenuPreset]:
        """Dizinlerdeki *.json paket dosyalarını yeniden tarar ve doğrulayarak yükler."""
        if catalog is not None:
            self.catalog = catalog
        self._simple_preset = None
        self._other_presets = []
        self._by_id = {}

        dirs = get_bundled_presets_dirs(self._search_dirs)
        loaded_others: List[BundledMenuPreset] = []

        for folder in dirs:
            try:
                entries = sorted(os.listdir(folder), key=lambda name: name.lower())
            except OSError as exc:
                _logger.warning("Menü paket dizini okunamadı (%s): %s", folder, exc)
                continue

            for fname in entries:
                if not fname.lower().endswith(".json"):
                    continue
                if fname.startswith("_") or fname.startswith("."):
                    continue
                full_path = os.path.join(folder, fname)
                if not os.path.isfile(full_path):
                    continue
                try:
                    parsed = parse_and_validate_menu_mode_json(
                        full_path,
                        catalog=self.catalog,
                        verify_checksum=True,
                        allow_reserved_names=True,
                    )
                except MenuModeImportError as exc:
                    _logger.warning("Geçersiz menü paketi atlandı (%s): [%s] %s", full_path, exc.code, exc.message)
                    continue
                except Exception as exc:
                    _logger.warning("Menü paketi yüklenemedi (%s): %s", full_path, exc)
                    continue

                fname_lower = fname.lower()
                is_simple = (
                    fname_lower in SIMPLE_PRESET_FILENAMES
                    or parsed.get("builtin_role") == SIMPLE_PRESET_ROLE
                    or fold_turkish_search(parsed["mode_name"]) == fold_turkish_search(SIMPLE_MODE_LABEL)
                )
                role = SIMPLE_PRESET_ROLE if is_simple else OTHER_PRESET_ROLE
                preset_id = "simple" if is_simple else os.path.splitext(fname)[0].strip().lower()
                if preset_id in self._by_id:
                    continue

                display_name = SIMPLE_MODE_LABEL if is_simple else str(parsed["mode_name"]).strip()
                preset = BundledMenuPreset(
                    preset_id=preset_id,
                    mode_name=display_name,
                    description=str(parsed.get("description") or "").strip(),
                    policy_mode=str(parsed.get("policy_mode") or "blacklist").strip() or "blacklist",
                    customize_context_menus=bool(parsed.get("customize_context_menus", False)),
                    disabled_item_ids=tuple(parsed.get("disabled_item_ids", ())),
                    enabled_item_ids=tuple(parsed.get("enabled_item_ids", ())),
                    appearance=parsed["appearance"],
                    apply_appearance=bool(parsed.get("apply_appearance", False)),
                    role=role,
                    file_path=full_path,
                    display_order=parsed.get("display_order"),
                )
                self._by_id[preset_id] = preset
                if is_simple:
                    self._simple_preset = preset
                else:
                    loaded_others.append(preset)

        loaded_others.sort(
            key=lambda p: (
                p.display_order is None,
                p.display_order if isinstance(p.display_order, int) else 0,
                fold_turkish_search(p.mode_name),
            )
        )
        self._other_presets = loaded_others
        return self.list_all_presets()

    def get_simple_preset(self) -> Optional[BundledMenuPreset]:
        """Yerleşik 'Sade Kullanım' paketi tanımlıysa döndürür, yoksa None."""
        return self._simple_preset

    def has_simple_preset(self) -> bool:
        """Geçerli bir yerleşik 'Sade Kullanım' paketinin yüklü olup olmadığını döndürür."""
        return self._simple_preset is not None

    def list_other_presets(self) -> List[BundledMenuPreset]:
        """'Diğer Kullanımlar' listesinde gösterilecek ek paketleri sıralı döndürür."""
        return list(self._other_presets)

    def list_all_presets(self) -> List[BundledMenuPreset]:
        """Önce Sade Kullanım (varsa), ardından tüm diğer yerleşik paketleri döndürür."""
        items: List[BundledMenuPreset] = []
        if self._simple_preset is not None:
            items.append(self._simple_preset)
        items.extend(self._other_presets)
        return items

    def get_preset_by_id(self, preset_id: str) -> Optional[BundledMenuPreset]:
        """Belirtilen preset_id değerine sahip yerleşik paketi döndürür."""
        clean = str(preset_id or "").strip().lower()
        return self._by_id.get(clean)

    def get_preset_by_mode_key(self, mode_key: str) -> Optional[BundledMenuPreset]:
        """Mod anahtarına ('simple' veya 'preset:<id>') karşılık gelen yerleşik paketi döndürür."""
        raw = str(mode_key or "").strip()
        if raw == MODE_SIMPLE:
            return self._simple_preset
        if raw.startswith(PRESET_MODE_PREFIX):
            return self.get_preset_by_id(raw[len(PRESET_MODE_PREFIX):])
        return None

    def get_preset_by_name(self, mode_name: str) -> Optional[BundledMenuPreset]:
        """Türkçe duyarsız görünen ada göre yerleşik paketi arayıp döndürür."""
        folded = fold_turkish_search(mode_name)
        if not folded:
            return None
        for preset in self.list_all_presets():
            if fold_turkish_search(preset.mode_name) == folded:
                return preset
        return None


def load_bundled_presets(
    catalog: Optional[MenuCatalog] = None,
    search_dirs: Optional[Sequence[str]] = None,
) -> MenuPresetRegistry:
    """Belirtilen katalog ve dizinler için yeni bir MenuPresetRegistry örneği yükleyip döndürür."""
    return MenuPresetRegistry(catalog=catalog, search_dirs=search_dirs)
