"""Merkezi MenuCatalog verilerinden üst menü ve iki katmanlı dinamik bağlam menüsü inşa eden sınıf."""

from tkinter import Menu
from typing import Any, Callable, Dict, List, Optional, Tuple

from ib_core.ib_menu_catalog import MenuCatalog, MenuContext, MenuItemSpec, get_menu_catalog
from ib_core.ib_menu_manager import MenuManager, get_menu_manager


def _prune_separators(entries: List[Tuple[str, Any]]) -> List[Tuple[str, Any]]:
    """Baştaki, sondaki ve ardışık yinelenen ayırıcı (separator) öğelerini listeden temizler."""
    cleaned: List[Tuple[str, Any]] = []
    for kind, payload in entries:
        if kind == "separator":
            if not cleaned or cleaned[-1][0] == "separator":
                continue
        cleaned.append((kind, payload))
    while cleaned and cleaned[-1][0] == "separator":
        cleaned.pop()
    return cleaned


def _passes_visibility_gates(
    spec: MenuItemSpec,
    window: Any,
    ctx: MenuContext,
    manager: MenuManager,
) -> bool:
    """İki katmanlı AND süzgeci: Kapı 1 (bağlam/güvenlik koşulu) ve Kapı 2 (aktif kullanım modu yetkisi)."""
    if callable(spec.visible_when):
        try:
            if not bool(spec.visible_when(window, ctx)):
                return False
        except Exception:
            return False
    if spec.is_selectable() and not manager.is_enabled(spec.item_id):
        return False
    return True


def _resolve_attr_path(obj: Any, attr_path: str) -> Any:
    """Nokta ile ayrılmış özellik yolunu (ör. console_panel.config_bar.run_mode_var) güvenli biçimde çözümler."""
    if obj is None or not attr_path:
        return None
    cur = obj
    for part in str(attr_path).split("."):
        if not part:
            return None
        cur = getattr(cur, part, None)
        if cur is None:
            return None
    return cur


def _resolve_command(spec: MenuItemSpec, window: Any, ctx: MenuContext) -> Optional[Callable[..., Any]]:
    """Öğe için command_factory varsa onu çağırarak, yoksa handler_attr üzerinden çağrılabilir komutu çözer."""
    if callable(spec.command_factory):
        try:
            return spec.command_factory(window, ctx)
        except Exception:
            return None
    if spec.handler_attr and window is not None:
        cmd = getattr(window, spec.handler_attr, None)
        if callable(cmd):
            return cmd
    return None


class MenuBuilder:
    """Bildirimsel MenuCatalog tanımlarından ortak stilli ve süzülmüş tk.Menu yapıları oluşturur."""

    def __init__(
        self,
        manager: Optional[MenuManager] = None,
        catalog: Optional[MenuCatalog] = None,
        menu_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        """MenuBuilder örneğini yönetici, katalog ve isteğe bağlı menü fabrikasıyla (testler için) başlatır."""
        self.manager: MenuManager = manager if manager is not None else get_menu_manager()
        self.catalog: MenuCatalog = catalog if catalog is not None else (
            self.manager.catalog if self.manager is not None else get_menu_catalog()
        )
        self._menu_factory: Callable[..., Any] = menu_factory if callable(menu_factory) else Menu

    def _create_menu(self, parent: Any, style: Dict[str, Any], is_menubar: bool = False) -> Any:
        """Verilen üst bileşen ve ortak stil sözlüğüyle yeni bir menü nesnesi oluşturur."""
        if is_menubar:
            return self._menu_factory(parent, tearoff=0)
        return self._menu_factory(parent, **style)

    def _add_leaf_item(self, menu: Any, spec: MenuItemSpec, window: Any, ctx: MenuContext) -> None:
        """Tek bir komut, checkbutton veya radiobutton öğesini menü nesnesine ekler."""
        label = spec.resolve_label(window, ctx)
        if spec.accelerator:
            acc_suffix = f"({spec.accelerator})"
            if label.rstrip().lower().endswith(acc_suffix.lower()):
                label = label.rstrip()[:-len(acc_suffix)].rstrip()
        cmd = _resolve_command(spec, window, ctx)
        opts: Dict[str, Any] = {"label": label}
        if spec.accelerator:
            opts["accelerator"] = spec.accelerator
        if cmd is not None:
            opts["command"] = cmd

        if callable(spec.state_fn):
            try:
                st = spec.state_fn(window, ctx)
                if st in ("normal", "disabled", "active"):
                    opts["state"] = st
            except Exception:
                pass

        if spec.kind == "checkbutton":
            var = _resolve_attr_path(window, spec.var_attr)
            if var is not None:
                opts["variable"] = var
            menu.add_checkbutton(**opts)
        elif spec.kind == "radiobutton":
            var = _resolve_attr_path(window, spec.var_attr)
            if var is not None:
                opts["variable"] = var
            if spec.value is not None:
                opts["value"] = spec.value
            menu.add_radiobutton(**opts)
        else:
            menu.add_command(**opts)

    def _populate_tree_entries(
        self,
        parent_menu: Any,
        items: List[MenuItemSpec],
        window: Any,
        ctx: MenuContext,
        style: Dict[str, Any],
        depth: int = 0,
    ) -> int:
        """Öğe listesini submenu_path hiyerarşisine göre ayırıcı temizliğiyle menüye ekler; eklenen gerçek öğe sayısını döndürür."""
        grouped_entries: List[Tuple[str, Any]] = []
        sub_buckets: Dict[str, List[MenuItemSpec]] = {}
        sub_order_index: Dict[str, int] = {}

        for spec in items:
            if len(spec.submenu_path) > depth:
                if spec.kind != "separator" and not _passes_visibility_gates(spec, window, ctx, self.manager):
                    continue
                sub_name = spec.submenu_path[depth]
                if sub_name not in sub_buckets:
                    sub_buckets[sub_name] = []
                    sub_order_index[sub_name] = len(grouped_entries)
                    grouped_entries.append(("submenu", sub_name))
                sub_buckets[sub_name].append(spec)
            elif spec.kind == "separator":
                grouped_entries.append(("separator", spec))
            else:
                if not _passes_visibility_gates(spec, window, ctx, self.manager):
                    continue
                grouped_entries.append(("item", spec))

        # İçi boş kalacak alt menüleri önceden inşa edip yalnızca dolu olanları ekle
        rendered_entries: List[Tuple[str, Any]] = []
        for kind, payload in grouped_entries:
            if kind == "submenu":
                sub_name = str(payload)
                sub_menu = self._create_menu(parent_menu, style, is_menubar=False)
                added = self._populate_tree_entries(
                    sub_menu,
                    sub_buckets[sub_name],
                    window,
                    ctx,
                    style,
                    depth=depth + 1,
                )
                if added > 0:
                    rendered_entries.append(("submenu", (sub_name, sub_menu)))
            else:
                rendered_entries.append((kind, payload))

        pruned = _prune_separators(rendered_entries)
        real_count = 0
        for kind, payload in pruned:
            if kind == "separator":
                parent_menu.add_separator()
            elif kind == "submenu":
                sub_name, sub_menu = payload
                parent_menu.add_cascade(label=sub_name, menu=sub_menu)
                real_count += 1
            else:
                self._add_leaf_item(parent_menu, payload, window, ctx)
                real_count += 1
        return real_count

    def build_menubar(
        self,
        window: Any,
        screen_id: str,
        *,
        ctx: Optional[MenuContext] = None,
        theme_dict: Optional[Dict[str, str]] = None,
        attach_to_window: bool = True,
    ) -> Tuple[Any, Dict[str, Any]]:
        """Belirtilen ekranın üst menü çubuğunu ortak stil, yetki ve boş menü temizliğiyle inşa eder."""
        active_ctx = ctx if ctx is not None else MenuContext()
        style = self.manager.get_menu_style(theme_dict=theme_dict)
        menubar = self._create_menu(window, style, is_menubar=True)

        items = self.catalog.get_items(screen_id=screen_id, surface="menubar")
        group_order: List[str] = []
        group_items: Dict[str, List[MenuItemSpec]] = {}
        for spec in items:
            grp = spec.menu_group or "Genel"
            if grp not in group_items:
                group_order.append(grp)
                group_items[grp] = []
            group_items[grp].append(spec)

        built_groups: Dict[str, Any] = {}
        for grp in group_order:
            grp_list = group_items[grp]
            if len(grp_list) == 1 and grp_list[0].top_level_command:
                spec = grp_list[0]
                if _passes_visibility_gates(spec, window, active_ctx, self.manager):
                    self._add_leaf_item(menubar, spec, window, active_ctx)
                continue
            grp_menu = self._create_menu(menubar, style, is_menubar=False)
            added = self._populate_tree_entries(grp_menu, grp_list, window, active_ctx, style, depth=0)
            if added > 0:
                menubar.add_cascade(label=grp, menu=grp_menu)
                built_groups[grp] = grp_menu

        if attach_to_window and window is not None:
            if hasattr(window, "configure"):
                window.configure(menu=menubar)
            elif hasattr(window, "config"):
                window.config(menu=menubar)
        return menubar, built_groups

    def build_context_menu(
        self,
        window: Any,
        screen_id: str,
        context_menu_id: str,
        *,
        ctx: Optional[MenuContext] = None,
        theme_dict: Optional[Dict[str, str]] = None,
    ) -> Optional[Any]:
        """İki katmanlı AND süzgeciyle dinamik sağ tık menüsü üretir; hiç öğe kalmazsa None döndürür."""
        active_ctx = ctx if ctx is not None else MenuContext()
        style = self.manager.get_menu_style(theme_dict=theme_dict)
        items = self.catalog.get_items(
            screen_id=screen_id,
            surface="context",
            context_menu_id=context_menu_id,
        )
        if not items:
            return None
        ctx_menu = self._create_menu(window, style, is_menubar=False)
        added = self._populate_tree_entries(ctx_menu, items, window, active_ctx, style, depth=0)
        if added == 0:
            return None
        return ctx_menu

    def popup_context_menu(
        self,
        window: Any,
        screen_id: str,
        context_menu_id: str,
        event: Any,
        *,
        ctx: Optional[MenuContext] = None,
        theme_dict: Optional[Dict[str, str]] = None,
    ) -> Optional[Any]:
        """Süzülmüş bağlam menüsü boş değilse fare konumunda açar ve grab_release ile kapatır."""
        menu = self.build_context_menu(
            window,
            screen_id,
            context_menu_id,
            ctx=ctx,
            theme_dict=theme_dict,
        )
        if menu is None:
            return None
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return menu
