"""HTML Editör için merkezi bildirimsel üst menü ve sağ tık bağlam menüsü katalog kayıtları."""

from typing import List, Optional

from ib_core.ib_menu_catalog import (
    MenuCatalog,
    MenuContext,
    MenuItemSpec,
    ScreenMenuSpec,
    get_menu_catalog,
)


def _not_ro(win, _ctx: MenuContext) -> bool:
    """Pencere düzenleme modundaysa True döndürür."""
    return not bool(getattr(win, "read_only", False))


def _has_sel_state(_win, ctx: MenuContext) -> str:
    """Seçili metin varsa 'normal', yoksa 'disabled' döndürür."""
    return "normal" if bool(ctx.extra.get("has_sel", False)) else "disabled"


def register_html_editor_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """HTML Editör üst menü ve sağ tık bağlam menülerini verilen kataloğa idempotent olarak kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="html_editor",
            title="HTML Editör",
            has_menubar=True,
            order=5,
            description="İki bölmeli canlı önizlemeli HTML/CSS/JS editörü.",
            context_menu_titles={"code_ctx": "Kod Alanı Sağ Tık"},
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("html.file.new", "html_editor", "menubar", "Dosya", label="Yeni HTML5 Belgesi", shortcut="<Control-n>", accelerator="Ctrl+N", handler_attr="new_document", order=10),
        MenuItemSpec("html.file.open", "html_editor", "menubar", "Dosya", label="Aç...", shortcut="<Control-o>", accelerator="Ctrl+O", handler_attr="open_file_dialog", order=20),
        MenuItemSpec("html.file.save", "html_editor", "menubar", "Dosya", label="Kaydet", shortcut="<Control-s>", accelerator="Ctrl+S", handler_attr="save_file", visible_when=_not_ro, order=30),
        MenuItemSpec("html.file.save_as", "html_editor", "menubar", "Dosya", label="Farklı Kaydet...", shortcut="<Control-Shift-S>", accelerator="Ctrl+Shift+S", handler_attr="save_file_as", order=40),
        MenuItemSpec("html.file.reload", "html_editor", "menubar", "Dosya", label="Diskten Yenile", shortcut="<F5>", accelerator="F5", handler_attr="reload_from_disk", order=50),
        MenuItemSpec("html.file.sep1", "html_editor", "menubar", "Dosya", kind="separator", order=55),
        MenuItemSpec("html.file.open_browser", "html_editor", "menubar", "Dosya", label="Varsayılan Tarayıcıda Aç", handler_attr="open_in_external_browser", order=70),
        MenuItemSpec("html.file.sep2", "html_editor", "menubar", "Dosya", kind="separator", order=75),
        MenuItemSpec("html.file.close", "html_editor", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="on_close", order=80),

        # --- Dışa Aktar ---
        MenuItemSpec("html.export.pdf", "html_editor", "menubar", "Dışa Aktar", label="PDF Olarak Kaydet...", handler_attr="export_to_pdf", order=10),
        MenuItemSpec("html.export.bundle", "html_editor", "menubar", "Dışa Aktar", label="Tek Dosya Olarak Paketle (.html)...", handler_attr="export_bundled_single_html", order=20),
        MenuItemSpec("html.export.sep1", "html_editor", "menubar", "Dışa Aktar", kind="separator", order=25),
        MenuItemSpec("html.export.md_to_html", "html_editor", "menubar", "Dışa Aktar", label="Markdown → HTML Dönüştür...", handler_attr="import_markdown_to_html", visible_when=_not_ro, order=30),
        MenuItemSpec("html.export.html_to_md", "html_editor", "menubar", "Dışa Aktar", label="HTML → Markdown Olarak Kaydet...", handler_attr="export_html_to_markdown", order=40),

        # --- Düzen ---
        MenuItemSpec("html.edit.undo", "html_editor", "menubar", "Düzen", label="Geri Al", shortcut="<Control-z>", accelerator="Ctrl+Z", handler_attr="undo_edit", visible_when=_not_ro, order=10),
        MenuItemSpec("html.edit.redo", "html_editor", "menubar", "Düzen", label="Yinele", shortcut="<Control-y>", accelerator="Ctrl+Y", handler_attr="redo_edit", visible_when=_not_ro, order=20),
        MenuItemSpec("html.edit.sep1", "html_editor", "menubar", "Düzen", kind="separator", order=25),
        MenuItemSpec("html.edit.cut", "html_editor", "menubar", "Düzen", label="Kes", accelerator="Ctrl+X", handler_attr="cut_selected_text", visible_when=_not_ro, order=30),
        MenuItemSpec("html.edit.copy", "html_editor", "menubar", "Düzen", label="Kopyala", accelerator="Ctrl+C", handler_attr="copy_selected_text", order=40),
        MenuItemSpec("html.edit.paste", "html_editor", "menubar", "Düzen", label="Yapıştır", accelerator="Ctrl+V", handler_attr="paste_from_clipboard", visible_when=_not_ro, order=50),
        MenuItemSpec("html.edit.select_all", "html_editor", "menubar", "Düzen", label="Tümünü Seç", shortcut="<Control-a>", accelerator="Ctrl+A", handler_attr="select_all_text", order=60),
        MenuItemSpec("html.edit.sep2", "html_editor", "menubar", "Düzen", kind="separator", order=65),
        MenuItemSpec("html.edit.find", "html_editor", "menubar", "Düzen", label="Bul...", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="open_find_bar", order=70),
        MenuItemSpec("html.edit.replace", "html_editor", "menubar", "Düzen", label="Değiştir...", shortcut="<Control-h>", accelerator="Ctrl+H", handler_attr="open_replace_bar", visible_when=_not_ro, order=80),
        MenuItemSpec("html.edit.goto_line", "html_editor", "menubar", "Düzen", label="Satıra Git...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="goto_line_dialog", order=90),
        MenuItemSpec("html.edit.sep3", "html_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=95),
        MenuItemSpec("html.edit.autocomplete", "html_editor", "menubar", "Düzen", label="Otomatik Tamamlama", shortcut="<Control-space>", accelerator="Ctrl+Space", handler_attr="show_autocomplete_popup", visible_when=_not_ro, order=100),
        MenuItemSpec("html.edit.color_picker", "html_editor", "menubar", "Düzen", label="Renk Seçici Ekle / Değiştir...", handler_attr="open_color_picker_at_cursor", visible_when=_not_ro, order=110),

        # --- Biçim ---
        MenuItemSpec("html.format.pretty", "html_editor", "menubar", "Biçim", label="Kodu Güzelleştir (Pretty Print)", shortcut="<Control-Shift-F>", accelerator="Ctrl+Shift+F", handler_attr="format_pretty_html", visible_when=_not_ro, order=10),
        MenuItemSpec("html.format.minify", "html_editor", "menubar", "Biçim", label="Kodu Küçült (Minify)", shortcut="<Control-Shift-M>", accelerator="Ctrl+Shift+M", handler_attr="minify_current_html", visible_when=_not_ro, order=20),
        MenuItemSpec("html.format.validate", "html_editor", "menubar", "Biçim", label="HTML / CSS Denetle", shortcut="<F7>", accelerator="F7", handler_attr="run_html_validation", order=30),

        # --- Görünüm ---
        MenuItemSpec("html.view.split", "html_editor", "menubar", "Görünüm", label="İki Bölmeli Görünüm", command_factory=lambda w, _c: (lambda: w.set_view_mode("split")), order=10),
        MenuItemSpec("html.view.code_only", "html_editor", "menubar", "Görünüm", label="Sadece Kod", command_factory=lambda w, _c: (lambda: w.set_view_mode("code")), order=20),
        MenuItemSpec("html.view.preview_only", "html_editor", "menubar", "Görünüm", label="Sadece Önizleme", command_factory=lambda w, _c: (lambda: w.set_view_mode("preview")), order=30),
        MenuItemSpec("html.view.sep1", "html_editor", "menubar", "Görünüm", kind="separator", order=35),
        MenuItemSpec("html.view.outline", "html_editor", "menubar", "Görünüm", label="Belge Yapısı (Anahat)", handler_attr="toggle_outline_panel", order=40),
        MenuItemSpec("html.view.palette", "html_editor", "menubar", "Görünüm", label="Belge Renk Paleti", handler_attr="open_color_palette_panel", order=50),
        MenuItemSpec("html.view.toggle_js", "html_editor", "menubar", "Görünüm", label="Önizlemede JavaScript İzni", kind="checkbutton", var_attr="js_allowed_var", handler_attr="toggle_js_permission", order=60),
        MenuItemSpec("html.view.fullscreen", "html_editor", "menubar", "Görünüm", label="Tam Ekran", shortcut="<F11>", accelerator="F11", handler_attr="toggle_maximize", order=70),

        # --- Sağ Tık: Kod Alanı ---
        MenuItemSpec("html.ctx.undo", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Geri Al (Ctrl+Z)", linked_item_id="html.edit.undo", visible_when=_not_ro, handler_attr="undo_edit", order=10),
        MenuItemSpec("html.ctx.redo", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Yinele (Ctrl+Y)", linked_item_id="html.edit.redo", visible_when=_not_ro, handler_attr="redo_edit", order=20),
        MenuItemSpec("html.ctx.sep1", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("html.ctx.cut", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kes (Ctrl+X)", linked_item_id="html.edit.cut", visible_when=_not_ro, state_fn=_has_sel_state, handler_attr="cut_selected_text", order=30),
        MenuItemSpec("html.ctx.copy", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kopyala (Ctrl+C)", linked_item_id="html.edit.copy", state_fn=_has_sel_state, handler_attr="copy_selected_text", order=40),
        MenuItemSpec("html.ctx.paste", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Yapıştır (Ctrl+V)", linked_item_id="html.edit.paste", visible_when=_not_ro, handler_attr="paste_from_clipboard", order=50),
        MenuItemSpec("html.ctx.sep2", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", order=55),
        MenuItemSpec("html.ctx.color_picker", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Renk Seçici...", linked_item_id="html.edit.color_picker", visible_when=_not_ro, handler_attr="open_color_picker_at_cursor", order=60),
        MenuItemSpec("html.ctx.pretty", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kodu Güzelleştir", linked_item_id="html.format.pretty", visible_when=_not_ro, handler_attr="format_pretty_html", order=70),
        MenuItemSpec("html.ctx.browser", "html_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Tarayıcıda Aç", linked_item_id="html.file.open_browser", handler_attr="open_in_external_browser", order=80),
    ]

    cat.register_items(items, replace=True)
    return cat
