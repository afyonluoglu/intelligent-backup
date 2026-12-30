"""HTML Editör için merkezi MenuCatalog / MenuBuilder üst menü ve sağ tık bağlam menüsü Mixin'i."""

from ib_core.ib_menu_catalog import MenuContext
from ib_core.ib_menu_catalog_html import register_html_editor_catalog
from ib_core.ib_menu_manager import get_menu_manager
from ib_ui.explorer.ib_menu_builder import MenuBuilder
from ib_ui.explorer.ib_theme import get_theme


class HtmlMenuMixin:
    """HtmlEditorDialog için dinamik üst menü ve sağ tık menüsü inşa işlemlerini yönetir."""

    def _build_menus(self) -> None:
        """HTML Editör üst menü çubuğunu merkezi MenuBuilder ile oluşturup pencereye bağlar."""
        db = getattr(self.app, "db", None)
        mgr = getattr(self.app, "menu_manager", None) or get_menu_manager(db=db)
        register_html_editor_catalog(mgr.catalog)
        builder = MenuBuilder(manager=mgr, catalog=mgr.catalog)
        self._menubar, self._menu_groups = builder.build_menubar(
            self,
            "html_editor",
            theme_dict=get_theme(),
            attach_to_window=True,
        )

    def _show_code_context_menu(self, event) -> str:
        """Kod alanı sağ tık bağlam menüsünü seçim durumuna göre açar."""
        db = getattr(self.app, "db", None)
        mgr = getattr(self.app, "menu_manager", None) or get_menu_manager(db=db)
        register_html_editor_catalog(mgr.catalog)
        has_sel = bool(self.code_text.tag_ranges("sel"))
        ctx = MenuContext(extra={"has_sel": has_sel})
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self,
            "html_editor",
            "code_ctx",
            ctx=ctx,
            theme_dict=get_theme(),
        )
        if menu is not None:
            self._ctx_menu = menu
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
        return "break"
