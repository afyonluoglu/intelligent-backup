"""Tanımlanabilir (dinamik) menü sistemi için merkezi katalog, bağlam ve veri sınıfları."""

from dataclasses import dataclass, field
import os
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

_LEADING_MENU_ICON_RE = re.compile(
    r"^(?:[\U00010000-\U0010ffff\u2139\u2190-\u27bf\u2900-\u2bff\u3030\u303d\u3297\u3299\ufe0f\u200d\u20e3]+\s*)+"
)


def strip_menu_icon(label: str) -> str:
    """Menü veya ağaç satırı etiketinin başındaki emoji/sembol ikonlarını temizler."""
    text = str(label or "")
    cleaned = _LEADING_MENU_ICON_RE.sub("", text).strip()
    return cleaned if cleaned else text.strip()

_TR_FOLD_MAP = str.maketrans({
    "İ": "i",
    "I": "i",
    "ı": "i",
    "Ş": "s",
    "ş": "s",
    "Ğ": "g",
    "ğ": "g",
    "Ü": "u",
    "ü": "u",
    "Ö": "o",
    "ö": "o",
    "Ç": "c",
    "ç": "c",
})

VALID_MENU_SURFACES = ("menubar", "context")
VALID_MENU_KINDS = ("command", "checkbutton", "radiobutton", "cascade", "separator")


def fold_turkish_search(text: str) -> str:
    """Türkçe büyük/küçük harf ve aksan duyarsız arama için metni küçük harfli ASCII eşdeğerine indirger."""
    return str(text or "").translate(_TR_FOLD_MAP).lower().strip()


@dataclass(frozen=True)
class MenuContext:
    """Sağ tık veya koşullu menü açılırken değerlendirilen anlık seçim ve güvenlik bağlamı."""

    selected_items: Tuple[Any, ...] = ()
    ext: str = ""
    is_folder: bool = False
    read_only: bool = False
    is_protected: bool = False
    source_context: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    @property
    def count(self) -> int:
        """Seçili öğe sayısını döndürür."""
        return len(self.selected_items)

    @property
    def first(self) -> Any:
        """Seçili ilk öğeyi, seçim boşsa None değerini döndürür."""
        return self.selected_items[0] if self.selected_items else None

    @property
    def is_single(self) -> bool:
        """Yalnızca tek bir öğe seçiliyse True döndürür."""
        return len(self.selected_items) == 1

    @property
    def is_single_file(self) -> bool:
        """Tek bir öğe seçili ve bu öğe klasör değilse True döndürür."""
        return self.is_single and not self.is_folder

    @property
    def is_multi(self) -> bool:
        """Birden fazla öğe seçiliyse True döndürür."""
        return len(self.selected_items) > 1

    @property
    def has_folder(self) -> bool:
        """Seçili öğeler arasında en az bir klasör bulunuyorsa True döndürür."""
        return any(bool(_extract_item_flag(it, "is_folder")) for it in self.selected_items)

    @classmethod
    def from_selection(
        cls,
        selected_items: Iterable[Any],
        *,
        read_only: bool = False,
        is_protected: bool = False,
        source_context: str = "",
        extra: Optional[Dict[str, Any]] = None,
    ) -> "MenuContext":
        """Seçili öğe koleksiyonundan uzantı ve klasör bilgisini otomatik çıkarıp MenuContext üretir."""
        items_tuple = tuple(selected_items or ())
        ext = ""
        is_folder = False
        if len(items_tuple) == 1:
            first_item = items_tuple[0]
            is_folder = bool(_extract_item_flag(first_item, "is_folder"))
            if not is_folder:
                name = str(_extract_item_flag(first_item, "name") or "")
                _, ext = os.path.splitext(name)
                ext = ext.lower()
        return cls(
            selected_items=items_tuple,
            ext=ext,
            is_folder=is_folder,
            read_only=bool(read_only),
            is_protected=bool(is_protected),
            source_context=str(source_context or ""),
            extra=dict(extra or {}),
        )


def _extract_item_flag(item: Any, key: str) -> Any:
    """Sözlük veya nesne tabanlı bir seçim öğesinden belirtilen alan değerini güvenli biçimde okur."""
    if isinstance(item, dict):
        return item.get(key)
    return getattr(item, key, None)


@dataclass(frozen=True)
class MenuItemSpec:
    """Üst menü veya bağlam menüsündeki tek bir öğenin bildirimsel (tek gerçek kaynak) tanımı."""

    item_id: str
    screen_id: str
    surface: str = "menubar"
    menu_group: str = ""
    submenu_path: Tuple[str, ...] = ()
    label: str = ""
    label_fn: Optional[Callable[[Any, MenuContext], str]] = None
    kind: str = "command"
    shortcut: Optional[str] = None
    shortcuts: Tuple[str, ...] = ()
    accelerator: str = ""
    handler_attr: str = ""
    command_factory: Optional[Callable[[Any, MenuContext], Callable[..., Any]]] = None
    var_attr: str = ""
    value: Any = None
    description: str = ""
    locked: bool = False
    visible_when: Optional[Callable[[Any, MenuContext], bool]] = None
    state_fn: Optional[Callable[[Any, MenuContext], str]] = None
    linked_item_id: Optional[str] = None
    toolbar_ids: Tuple[str, ...] = ()
    context_menu_id: str = ""
    top_level_command: bool = False
    order: int = 0

    def is_selectable(self) -> bool:
        """Öğenin Kullanım İşlemleri ağacında işaretlenebilir gerçek bir komut/seçenek olup olmadığını döndürür."""
        return self.kind not in ("separator", "cascade") and bool(self.item_id)

    def effective_permission_id(self) -> str:
        """Yetki denetiminde kullanılacak asıl öğe kimliğini (linked_item_id varsa onu) döndürür."""
        return self.linked_item_id or self.item_id

    def all_shortcuts(self) -> Tuple[str, ...]:
        """Öğeye bağlı tüm Tkinter kısayol dizilerini tekrarsız demet olarak döndürür."""
        seq_list: List[str] = []
        if self.shortcut:
            seq_list.append(self.shortcut)
        for seq in self.shortcuts:
            if seq and seq not in seq_list:
                seq_list.append(seq)
        return tuple(seq_list)

    def resolve_label(self, window: Any = None, ctx: Optional[MenuContext] = None) -> str:
        """Dinamik etiket üretici tanımlıysa onu çağırarak, değilse sabit etiket metnini ikonsuz döndürür."""
        if callable(self.label_fn):
            try:
                resolved = self.label_fn(window, ctx or MenuContext())
                if resolved:
                    return strip_menu_icon(str(resolved))
            except Exception:
                pass
        return strip_menu_icon(self.label)

    def matches_query(self, query: str) -> bool:
        """Öğenin Türkçe-duyarsız arama sorgusuyla etiket, kimlik, grup, kısayol veya açıklamada eşleşip eşleşmediğini döndürür."""
        folded_q = fold_turkish_search(query)
        if not folded_q:
            return True
        haystack = " ".join((
            self.label,
            self.item_id,
            self.menu_group,
            " ".join(self.submenu_path),
            self.accelerator,
            " ".join(self.all_shortcuts()),
            self.description,
        ))
        return folded_q in fold_turkish_search(haystack)


@dataclass(frozen=True)
class ScreenMenuSpec:
    """Bir uygulama ekranının veya bağlam menülü alt pencerenin katalog üst kaydı."""

    screen_id: str
    title: str
    has_menubar: bool = True
    order: int = 0
    description: str = ""
    context_menu_titles: Dict[str, str] = field(default_factory=dict)


class MenuCatalog:
    """Tüm ekranların menü ve bağlam menüsü tanımlarını tek merkezde tutan kayıt defteri."""

    def __init__(self) -> None:
        """Boş ekran ve menü öğesi kayıt defterini başlatır."""
        self._screens: Dict[str, ScreenMenuSpec] = {}
        self._items: Dict[str, MenuItemSpec] = {}
        self._item_order: List[str] = []

    def register_screen(self, screen: ScreenMenuSpec, replace: bool = False) -> ScreenMenuSpec:
        """Kataloga yeni bir ekran kaydı ekler; replace=False iken aynı screen_id varsa hata fırlatır."""
        if not screen.screen_id:
            raise ValueError("screen_id boş olamaz.")
        if screen.screen_id in self._screens and not replace:
            raise ValueError(f"Ekran zaten kayıtlı: {screen.screen_id}")
        self._screens[screen.screen_id] = screen
        return screen

    def register_item(self, item: MenuItemSpec, replace: bool = False) -> MenuItemSpec:
        """Kataloga tek bir menü öğesi ekler; seçilebilir öğelerde yinelenen item_id değerini engeller."""
        if item.surface not in VALID_MENU_SURFACES:
            raise ValueError(f"Geçersiz surface değeri: {item.surface}")
        if item.kind not in VALID_MENU_KINDS:
            raise ValueError(f"Geçersiz menu kind değeri: {item.kind}")
        if not item.item_id:
            raise ValueError("item_id boş olamaz.")
        if item.is_selectable() and item.item_id in self._items and not replace:
            raise ValueError(f"Yinelenen menü öğesi kimliği: {item.item_id}")
        is_new = item.item_id not in self._items
        self._items[item.item_id] = item
        if is_new:
            self._item_order.append(item.item_id)
        return item

    def register_items(self, items: Iterable[MenuItemSpec], replace: bool = False) -> List[MenuItemSpec]:
        """Birden fazla menü öğesini sırayla kataloga kaydeder ve eklenen öğe listesini döndürür."""
        return [self.register_item(it, replace=replace) for it in items]

    def get_screen(self, screen_id: str) -> Optional[ScreenMenuSpec]:
        """Verilen screen_id için ekran kaydını, yoksa None döndürür."""
        return self._screens.get(screen_id)

    def list_screens(self, include_context_only: bool = True) -> List[ScreenMenuSpec]:
        """Kayıtlı ekranları order ve başlık sırasına göre listeler."""
        screens = list(self._screens.values())
        if not include_context_only:
            screens = [s for s in screens if s.has_menubar]
        return sorted(screens, key=lambda s: (s.order, fold_turkish_search(s.title)))

    def get_item(self, item_id: str) -> Optional[MenuItemSpec]:
        """Verilen item_id için MenuItemSpec kaydını, yoksa None döndürür."""
        return self._items.get(item_id)

    def get_items(
        self,
        screen_id: Optional[str] = None,
        surface: Optional[str] = None,
        menu_group: Optional[str] = None,
        context_menu_id: Optional[str] = None,
        selectable_only: bool = False,
    ) -> List[MenuItemSpec]:
        """Belirtilen ölçütlere uyan menü öğelerini kayıt ve order sırasıyla döndürür."""
        results: List[MenuItemSpec] = []
        for item_id in self._item_order:
            item = self._items[item_id]
            if screen_id is not None and item.screen_id != screen_id:
                continue
            if surface is not None and item.surface != surface:
                continue
            if menu_group is not None and item.menu_group != menu_group:
                continue
            if context_menu_id is not None and item.context_menu_id != context_menu_id:
                continue
            if selectable_only and not item.is_selectable():
                continue
            results.append(item)
        return sorted(results, key=lambda it: (it.order, self._item_order.index(it.item_id)))

    def get_locked_item_ids(self) -> Set[str]:
        """Kullanım modundan kapatılması yasak olan zorunlu (locked=True) tüm öğe kimliklerini döndürür."""
        return {it.item_id for it in self._items.values() if it.locked and it.is_selectable()}

    def get_all_selectable_ids(self, include_context: bool = True) -> Set[str]:
        """Ağaçta işaretlenebilir tüm öğe kimliklerini (isteğe bağlı sağ tık hariç) küme olarak döndürür."""
        out: Set[str] = set()
        for item in self._items.values():
            if not item.is_selectable():
                continue
            if not include_context and item.surface == "context":
                continue
            out.add(item.item_id)
        return out

    def search_items(self, query: str, include_context: bool = True) -> List[MenuItemSpec]:
        """Türkçe-duyarsız sorguya uyan seçilebilir menü öğelerini döndürür."""
        items = self.get_items(selectable_only=True)
        if not include_context:
            items = [it for it in items if it.surface == "menubar"]
        if not str(query or "").strip():
            return items
        return [it for it in items if it.matches_query(query)]

    def clear(self) -> None:
        """Katalogdaki tüm ekran ve menü öğesi kayıtlarını temizler."""
        self._screens.clear()
        self._items.clear()
        self._item_order.clear()


_DEFAULT_CATALOG: Optional[MenuCatalog] = None


def get_menu_catalog() -> MenuCatalog:
    """Uygulama genelindeki varsayılan MenuCatalog singleton örneğini döndürür."""
    global _DEFAULT_CATALOG
    if _DEFAULT_CATALOG is None:
        _DEFAULT_CATALOG = MenuCatalog()
    return _DEFAULT_CATALOG


def reset_default_menu_catalog() -> None:
    """Varsayılan MenuCatalog singleton örneğini sıfırlar (özellikle izole testler için)."""
    global _DEFAULT_CATALOG
    _DEFAULT_CATALOG = None
