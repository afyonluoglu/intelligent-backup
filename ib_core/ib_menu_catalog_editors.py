"""Python, Markdown ve JSON editörleri için merkezi bildirimsel menü ve bağlam menüsü katalogları."""

from typing import List, Optional

from ib_core.ib_menu_catalog import (
    MenuCatalog,
    MenuContext,
    MenuItemSpec,
    ScreenMenuSpec,
    get_menu_catalog,
    strip_menu_icon,
)


def _is_ro(win, _ctx: MenuContext) -> bool:
    """Pencere salt-okunur moddaysa True döndürür."""
    return bool(getattr(win, "read_only", False))


def _not_ro(win, _ctx: MenuContext) -> bool:
    """Pencere düzenleme modundaysa True döndürür."""
    return not bool(getattr(win, "read_only", False))


def _is_multi_tab(win, _ctx: MenuContext) -> bool:
    """Python editöründe birden fazla sekme açıksa True döndürür."""
    return len(getattr(win, "_tabs", []) or []) > 1


def _has_sel_state(_win, ctx: MenuContext) -> str:
    """Bağlam menüsünde metin seçimi varsa 'normal', yoksa 'disabled' döndürür."""
    return "normal" if bool(ctx.extra.get("has_sel", False)) else "disabled"


def _py_mode_label(win, _ctx: MenuContext) -> str:
    """Python editörü mod değiştirme menü etiketini bağlama göre çözümler."""
    if getattr(win, "is_protected_context", False):
        return "Farklı Kaydet & Düzenle"
    return "Düzenleme Moduna Geç" if getattr(win, "read_only", False) else "Salt-Okunur Moda Geç"


def _py_close_label(win, _ctx: MenuContext) -> str:
    """Çoklu sekme açıkken 'Pencereyi Kapat', tek sekmede 'Kapat' döndürür."""
    return "Pencereyi Kapat" if len(getattr(win, "_tabs", []) or []) > 1 else "Kapat"


def _py_versions_state(win, _ctx: MenuContext) -> str:
    """Yedek sürüm kaydı mevcutsa 'normal', değilse 'disabled' döndürür."""
    return "normal" if getattr(win, "_backup_version_entry", None) else "disabled"


def _py_swatches_label(win, _ctx: MenuContext) -> str:
    """Salt-okunur renk kutucukları bağlam menüsü etiketini aktif duruma göre üretir."""
    return "Renk Kutucuklarını Gizle" if getattr(win, "swatches_in_readonly", True) else "Renk Kutucuklarını Göster"


def _py_has_run_config(win, ctx: MenuContext) -> bool:
    """Düzenleme modunda konsol yapılandırma çubuğu mevcutsa True döndürür."""
    return _not_ro(win, ctx) and hasattr(win, "console_panel") and hasattr(win.console_panel, "config_bar")


def _md_is_db(win, _ctx: MenuContext) -> bool:
    """Markdown belgesi dosya yolu olmayan veritabanı oturum notuysa True döndürür."""
    return getattr(win, "source_context", "local") == "database" and not getattr(win, "file_path", "")


def _md_not_db(win, ctx: MenuContext) -> bool:
    """Markdown belgesi yerel/dosya tabanlıysa True döndürür."""
    return not _md_is_db(win, ctx)


def _md_has_file(win, _ctx: MenuContext) -> bool:
    """Markdown penceresi bir disk dosyasına bağlıysa True döndürür."""
    return bool(getattr(win, "file_path", ""))


def _md_has_file_not_db(win, ctx: MenuContext) -> bool:
    """Markdown belgesi veritabanı dışında gerçek bir disk dosyasıysa True döndürür."""
    return _md_has_file(win, ctx) and _md_not_db(win, ctx)


def _md_can_save(win, _ctx: MenuContext) -> bool:
    """Korumalı değilse ve düzenleme modunda veya kirli durumdaysa kaydetme öğesini gösterir."""
    if getattr(win, "is_protected_context", False):
        return False
    return (not bool(getattr(win, "read_only", True))) or bool(getattr(win, "is_dirty", False))


def _md_save_label(win, ctx: MenuContext) -> str:
    """Veritabanı notu için 'DB Kaydet', dosya için 'Kaydet' döndürür."""
    return "DB Kaydet" if _md_is_db(win, ctx) else "Kaydet"


def _md_save_as_label(win, ctx: MenuContext) -> str:
    """Veritabanı notu için 'Dosyaya Kaydet...', dosya için 'Farklı Kaydet...' döndürür."""
    return "Dosyaya Kaydet..." if _md_is_db(win, ctx) else "Farklı Kaydet..."


def _md_mode_label(win, _ctx: MenuContext) -> str:
    """Markdown editörü mod geçiş etiketini bağlama göre döndürür."""
    if getattr(win, "is_protected_context", False):
        return "Farklı Kaydet & Düzenle"
    return "Düzenleme Moduna Geç" if getattr(win, "read_only", True) else "Önizleme Moduna Geç"


def _json_mode_label(win, _ctx: MenuContext) -> str:
    """JSON editörü mod geçiş etiketini bağlama göre döndürür."""
    if getattr(win, "is_protected_context", False):
        return "Farklı Kaydet & Düzenle"
    return "Düzenleme Moduna Geç" if getattr(win, "read_only", False) else "Salt-Okunur Moda Geç"


def register_py_editor_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Python Editörü üst menü, sağ tık ve kod şablonları menüsünü kataloğa kaydeder."""
    from ib_editor.ib_py_run_config import VALID_RUN_MODES
    from ib_editor.ib_py_toolbar_mixin import PYTHON_SNIPPETS

    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="py_editor",
            title="Python Editörü",
            has_menubar=True,
            order=2,
            description="Yerleşik Python kod görüntüleme, düzenleme ve çalıştırma penceresi.",
            context_menu_titles={
                "code_ctx": "Kod Alanı Sağ Tık",
                "snippet_ctx": "Kod Şablonları",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("py.file.new", "py_editor", "menubar", "Dosya", label="Yeni", shortcut="<Control-n>", accelerator="Ctrl+N", handler_attr="new_untitled_tab", visible_when=_not_ro, toolbar_ids=("tb_new_btn", "_new_tab_btn"), order=10),
        MenuItemSpec("py.file.open", "py_editor", "menubar", "Dosya", label="Dosyadan Aç...", shortcut="<Control-o>", accelerator="Ctrl+O", handler_attr="open_file_in_new_tab", visible_when=_not_ro, toolbar_ids=("tb_open_btn",), order=20),
        MenuItemSpec("py.file.sep1", "py_editor", "menubar", "Dosya", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("py.file.save", "py_editor", "menubar", "Dosya", label="Kaydet", shortcut="<Control-s>", accelerator="Ctrl+S", handler_attr="save_file", visible_when=_not_ro, toolbar_ids=("save_btn",), order=30),
        MenuItemSpec("py.file.save_as", "py_editor", "menubar", "Dosya", label="Farklı Kaydet...", shortcut="<Control-Shift-S>", accelerator="Ctrl+Shift+S", handler_attr="save_file_as", visible_when=_not_ro, order=40),
        MenuItemSpec("py.file.reload", "py_editor", "menubar", "Dosya", label="Diskten Yeniden Yükle", shortcut="<Control-r>", accelerator="Ctrl+R", handler_attr="reload_from_disk", order=50),
        MenuItemSpec("py.file.sep2", "py_editor", "menubar", "Dosya", kind="separator", order=55),
        MenuItemSpec("py.file.toggle_mode", "py_editor", "menubar", "Dosya", label="Salt-Okunur / Düzenleme Modu", label_fn=_py_mode_label, shortcut="<Control-e>", accelerator="Ctrl+E", handler_attr="on_mode_button_click", toolbar_ids=("mode_btn",), order=60),
        MenuItemSpec("py.file.open_folder", "py_editor", "menubar", "Dosya", label="Dosya Klasörünü Aç", handler_attr="open_containing_folder", order=70),
        MenuItemSpec("py.file.sep3", "py_editor", "menubar", "Dosya", kind="separator", order=75),
        MenuItemSpec("py.file.close_tab", "py_editor", "menubar", "Dosya", label="Sekmeyi Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="close_tab", visible_when=_is_multi_tab, order=80),
        MenuItemSpec("py.file.close_window", "py_editor", "menubar", "Dosya", label="Kapat", label_fn=_py_close_label, accelerator="Ctrl+W", handler_attr="_on_close", order=90),

        # --- Düzen ---
        MenuItemSpec("py.edit.undo", "py_editor", "menubar", "Düzen", label="Geri Al", shortcut="<Control-z>", accelerator="Ctrl+Z", handler_attr="undo_edit", visible_when=_not_ro, order=10),
        MenuItemSpec("py.edit.redo", "py_editor", "menubar", "Düzen", label="Yinele", shortcut="<Control-y>", accelerator="Ctrl+Y", handler_attr="redo_edit", visible_when=_not_ro, order=20),
        MenuItemSpec("py.edit.sep1", "py_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("py.edit.cut", "py_editor", "menubar", "Düzen", label="Kes", shortcut="<Control-x>", accelerator="Ctrl+X", handler_attr="cut_selected_text", visible_when=_not_ro, order=30),
        MenuItemSpec("py.edit.copy", "py_editor", "menubar", "Düzen", label="Kopyala", shortcut="<Control-c>", accelerator="Ctrl+C", handler_attr="copy_selected_text", order=40),
        MenuItemSpec("py.edit.copy_rich", "py_editor", "menubar", "Düzen", label="Biçimli Kopyala (Word / Yazdırma)", shortcut="<Control-Shift-C>", accelerator="Ctrl+Shift+C", handler_attr="copy_rich_code_for_word", order=50),
        MenuItemSpec("py.edit.paste", "py_editor", "menubar", "Düzen", label="Yapıştır", shortcut="<Control-v>", accelerator="Ctrl+V", handler_attr="paste_from_clipboard", visible_when=_not_ro, order=60),
        MenuItemSpec("py.edit.select_all", "py_editor", "menubar", "Düzen", label="Tümünü Seç", shortcut="<Control-a>", accelerator="Ctrl+A", handler_attr="select_all_text", order=70),
        MenuItemSpec("py.edit.copy_all", "py_editor", "menubar", "Düzen", label="Tüm Kodu Kopyala", handler_attr="copy_all_code", order=80),
        MenuItemSpec("py.edit.sep2", "py_editor", "menubar", "Düzen", kind="separator", order=85),
        MenuItemSpec("py.edit.find", "py_editor", "menubar", "Düzen", label="Bul", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="_focus_search", toolbar_ids=("tb_find_btn",), order=90),
        MenuItemSpec("py.edit.replace", "py_editor", "menubar", "Düzen", label="Bul ve Değiştir", shortcut="<Control-h>", accelerator="Ctrl+H", handler_attr="toggle_replace_bar", visible_when=_not_ro, order=100),
        MenuItemSpec("py.edit.goto_line", "py_editor", "menubar", "Düzen", label="Satıra Git...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="goto_line_dialog", order=110),
        MenuItemSpec("py.edit.goto_def", "py_editor", "menubar", "Düzen", label="Tanıma Git", shortcut="<F12>", accelerator="F12", handler_attr="goto_definition_at_index", order=120),
        MenuItemSpec("py.edit.nav_back", "py_editor", "menubar", "Düzen", label="Önceki Konuma Dön", shortcut="<Alt-Left>", accelerator="Alt+Left", handler_attr="jump_nav_back", order=130),
        MenuItemSpec("py.edit.nav_forward", "py_editor", "menubar", "Düzen", label="Sonraki Konuma İleri", shortcut="<Alt-Right>", accelerator="Alt+Right", handler_attr="jump_nav_forward", order=140),
        MenuItemSpec("py.edit.sep3", "py_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=145),
        MenuItemSpec("py.edit.comment", "py_editor", "menubar", "Düzen", label="Yorum Satırı Aç/Kapat", shortcut="<Control-slash>", accelerator="Ctrl+/", handler_attr="toggle_comment_lines", visible_when=_not_ro, order=150),
        MenuItemSpec("py.edit.duplicate", "py_editor", "menubar", "Düzen", label="Satırı / Seçimi Çoğalt", shortcut="<Control-d>", accelerator="Ctrl+D", handler_attr="duplicate_selection_or_line", visible_when=_not_ro, order=160),
        MenuItemSpec("py.edit.move_up", "py_editor", "menubar", "Düzen", label="Satırı Yukarı Taşı", shortcut="<Alt-Up>", accelerator="Alt+Up", command_factory=lambda w, _c: (lambda: w.move_lines_vertical(-1)), visible_when=_not_ro, order=170),
        MenuItemSpec("py.edit.move_down", "py_editor", "menubar", "Düzen", label="Satırı Aşağı Taşı", shortcut="<Alt-Down>", accelerator="Alt+Down", command_factory=lambda w, _c: (lambda: w.move_lines_vertical(1)), visible_when=_not_ro, order=180),
        MenuItemSpec("py.edit.delete_line", "py_editor", "menubar", "Düzen", label="Aktif Satırı Sil", shortcut="<Control-Shift-K>", accelerator="Ctrl+Shift+K", handler_attr="delete_current_line", visible_when=_not_ro, order=190),
        MenuItemSpec("py.edit.sep4", "py_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=195),
        MenuItemSpec("py.edit.autocomplete", "py_editor", "menubar", "Düzen", label="Otomatik Tamamlama", shortcut="<Control-space>", accelerator="Ctrl+Space", handler_attr="show_autocomplete_popup", visible_when=_not_ro, order=200),
        MenuItemSpec("py.edit.format", "py_editor", "menubar", "Düzen", label="Kodu Temizle / Biçimlendir", shortcut="<Control-Shift-F>", accelerator="Ctrl+Shift+F", handler_attr="format_or_clean_code", visible_when=_not_ro, order=210),

        # --- Görünüm ---
        MenuItemSpec("py.view.console", "py_editor", "menubar", "Görünüm", label="Çıktı Konsolu", shortcut="<Control-j>", accelerator="Ctrl+J", handler_attr="toggle_console_panel", visible_when=_not_ro, toolbar_ids=("tb_console_btn",), order=10),
        MenuItemSpec("py.view.outline", "py_editor", "menubar", "Görünüm", label="Kod Yapısı (Outline)", shortcut="<Control-Shift-O>", accelerator="Ctrl+Shift+O", handler_attr="toggle_outline_panel", toolbar_ids=("tb_outline_btn",), order=20),
        MenuItemSpec("py.view.sep1", "py_editor", "menubar", "Görünüm", kind="separator", order=25),
        MenuItemSpec("py.view.wrap", "py_editor", "menubar", "Görünüm", label="Satır Kaydırma (Word Wrap)", shortcut="<Alt-z>", accelerator="Alt+Z", handler_attr="toggle_wrap", toolbar_ids=("tb_wrap_btn",), order=30),
        MenuItemSpec("py.view.line_guide", "py_editor", "menubar", "Görünüm", label="Satır Uzunluğu Kılavuzu (80/100/120)", shortcut="<Alt-g>", accelerator="Alt+G", handler_attr="cycle_line_length_guide", toolbar_ids=("tb_guide_btn",), order=40),
        MenuItemSpec("py.view.custom_line_guide", "py_editor", "menubar", "Görünüm", label="Özel Satır Uzunluğu Kılavuzu...", shortcut="<Control-Alt-g>", accelerator="Ctrl+Alt+G", handler_attr="prompt_custom_line_length_guide", order=50),
        MenuItemSpec("py.view.readonly_swatches", "py_editor", "menubar", "Görünüm", label="Renk Kutucuklarını Göster/Gizle", handler_attr="toggle_readonly_swatches", visible_when=_is_ro, order=60),
        MenuItemSpec("py.view.fold.collapse", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Bloğu Katla", shortcut="<Control-Shift-8>", accelerator="Ctrl+Shift+8", handler_attr="fold_current_block", order=61),
        MenuItemSpec("py.view.fold.expand", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Bloğu Aç", shortcut="<Control-Shift-9>", accelerator="Ctrl+Shift+9", handler_attr="unfold_current_block", order=62),
        MenuItemSpec("py.view.fold.all", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Tümünü Katla", handler_attr="fold_all_blocks", order=63),
        MenuItemSpec("py.view.fold.unfold_all", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Tümünü Aç", handler_attr="unfold_all_blocks", order=64),
        MenuItemSpec("py.view.fold.methods", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Sadece Metotları Katla", handler_attr="fold_methods_only", order=64.2),
        MenuItemSpec("py.view.fold.docstrings_imports", "py_editor", "menubar", "Görünüm", submenu_path=("Kod Katlama",), label="Docstring ve Importları Katla", handler_attr="fold_docstrings_and_imports", order=64.4),
        MenuItemSpec("py.view.sep2", "py_editor", "menubar", "Görünüm", kind="separator", order=65),
        MenuItemSpec("py.view.font_inc", "py_editor", "menubar", "Görünüm", label="Yazı Tipini Büyüt", shortcut="<Control-plus>", accelerator="Ctrl++", command_factory=lambda w, _c: (lambda: w.change_font_size(1)), order=70),
        MenuItemSpec("py.view.font_dec", "py_editor", "menubar", "Görünüm", label="Yazı Tipini Küçült", shortcut="<Control-minus>", accelerator="Ctrl+-", command_factory=lambda w, _c: (lambda: w.change_font_size(-1)), order=80),
        MenuItemSpec("py.view.font_reset", "py_editor", "menubar", "Görünüm", label="Yazı Tipini Sıfırla (13)", shortcut="<Control-0>", accelerator="Ctrl+0", handler_attr="_on_font_reset_shortcut", order=90),

        # --- Çalıştır ---
        MenuItemSpec("py.run.script", "py_editor", "menubar", "Çalıştır", label="Betiği Çalıştır", shortcut="<F5>", accelerator="F5", handler_attr="run_current_script", visible_when=_not_ro, toolbar_ids=("toolbar_run_btn",), order=10),
        MenuItemSpec("py.run.selection", "py_editor", "menubar", "Çalıştır", label="Seçili Kodu Çalıştır", shortcut="<F9>", accelerator="F9", handler_attr="run_selected_code", visible_when=_not_ro, toolbar_ids=("toolbar_run_sel_btn",), order=20),
        MenuItemSpec("py.run.stop", "py_editor", "menubar", "Çalıştır", label="Çalışmayı Durdur", shortcut="<Shift-F5>", accelerator="Shift+F5", handler_attr="stop_current_script", visible_when=_not_ro, toolbar_ids=("toolbar_stop_btn",), order=30),
        MenuItemSpec("py.run.sep1", "py_editor", "menubar", "Çalıştır", kind="separator", visible_when=_not_ro, order=35),
    ]

    for idx, mode_name in enumerate(VALID_RUN_MODES):
        items.append(
            MenuItemSpec(
                f"py.run.mode.{idx}",
                "py_editor",
                "menubar",
                "Çalıştır",
                submenu_path=("Çalıştırma Modu",),
                label=mode_name,
                kind="radiobutton",
                var_attr="console_panel.config_bar.run_mode_var",
                value=mode_name,
                visible_when=_py_has_run_config,
                command_factory=lambda w, _c, m=mode_name: (lambda: w.console_panel.config_bar.set_run_mode(m)),
                order=40 + idx,
            )
        )

    items.extend([
        MenuItemSpec("py.run.sep2", "py_editor", "menubar", "Çalıştır", kind="separator", visible_when=_not_ro, order=60),
        MenuItemSpec("py.run.syntax_check", "py_editor", "menubar", "Çalıştır", label="Sözdizimini Şimdi Denetle", shortcut="<F7>", accelerator="F7", command_factory=lambda w, _c: (lambda: w.run_syntax_check(interactive=True)), visible_when=_not_ro, order=70),
        MenuItemSpec("py.run.clear_console", "py_editor", "menubar", "Çalıştır", label="Konsol Çıktısını Temizle", shortcut="<Control-l>", accelerator="Ctrl+L", command_factory=lambda w, _c: (lambda: w.console_panel.clear_output()), visible_when=_not_ro, order=80),

        # --- Yedekleme ---
        MenuItemSpec("py.backup.live_diff", "py_editor", "menubar", "Yedekleme", label="Disk Farkını Göster / Gizle", shortcut="<Control-Shift-D>", accelerator="Ctrl+Shift+D", handler_attr="toggle_live_diff_preview", visible_when=_not_ro, toolbar_ids=("tb_diff_btn",), order=10),
        MenuItemSpec("py.backup.pre_save", "py_editor", "menubar", "Yedekleme", label="Kayıt Öncesi Yedek Al (.bak)", kind="checkbutton", var_attr="pre_save_backup_menu_var", handler_attr="toggle_pre_save_backup", visible_when=_not_ro, toolbar_ids=("tb_bak_btn",), order=20),
        MenuItemSpec("py.backup.versions", "py_editor", "menubar", "Yedekleme", label="Yedek Sürümleriyle Karşılaştır", shortcut="<Control-Shift-V>", accelerator="Ctrl+Shift+V", handler_attr="open_backup_version_compare", state_fn=_py_versions_state, toolbar_ids=("tb_versions_btn",), order=30),

        # --- Yardım ---
        MenuItemSpec("py.help.guide", "py_editor", "menubar", "Yardım", label="Python Editör Yardımı", shortcut="<F1>", accelerator="F1", handler_attr="open_editor_help", toolbar_ids=("tb_help_btn",), order=10),

        # --- Sağ Tık: Kod Alanı ---
        MenuItemSpec("py.ctx.code.undo", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Geri Al (Ctrl+Z)", linked_item_id="py.edit.undo", visible_when=_not_ro, handler_attr="undo_edit", order=10),
        MenuItemSpec("py.ctx.code.redo", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Yinele (Ctrl+Y)", linked_item_id="py.edit.redo", visible_when=_not_ro, handler_attr="redo_edit", order=20),
        MenuItemSpec("py.ctx.code.sep1", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("py.ctx.code.cut", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kes (Ctrl+X)", linked_item_id="py.edit.cut", visible_when=_not_ro, state_fn=_has_sel_state, handler_attr="cut_selected_text", order=30),
        MenuItemSpec("py.ctx.code.copy", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kopyala (Ctrl+C)", linked_item_id="py.edit.copy", state_fn=_has_sel_state, handler_attr="copy_selected_text", order=40),
        MenuItemSpec("py.ctx.code.copy_rich", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Biçimli Kopyala (Word) (Ctrl+Shift+C)", linked_item_id="py.edit.copy_rich", handler_attr="copy_rich_code_for_word", order=50),
        MenuItemSpec("py.ctx.code.paste", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Yapıştır (Ctrl+V)", linked_item_id="py.edit.paste", visible_when=_not_ro, handler_attr="paste_from_clipboard", order=60),
        MenuItemSpec("py.ctx.code.select_all", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Tümünü Seç (Ctrl+A)", linked_item_id="py.edit.select_all", handler_attr="select_all_text", order=70),
        MenuItemSpec("py.ctx.code.sep2", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", order=75),
        MenuItemSpec("py.ctx.code.copy_all", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Tüm Kodu Kopyala", linked_item_id="py.edit.copy_all", handler_attr="copy_all_code", order=80),
        MenuItemSpec("py.ctx.code.search_sel", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Seçili Metni Ara", linked_item_id="py.edit.find", state_fn=_has_sel_state, handler_attr="search_selected_text", order=90),
        MenuItemSpec("py.ctx.code.sep3", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", order=95),
        MenuItemSpec("py.ctx.code.goto_def", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Tanıma Git (F12)", linked_item_id="py.edit.goto_def", handler_attr="goto_definition_at_index", order=100),
        MenuItemSpec("py.ctx.code.goto_line", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Satıra Git... (Ctrl+G)", linked_item_id="py.edit.goto_line", handler_attr="goto_line_dialog", order=110),
        MenuItemSpec("py.ctx.code.wrap", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Satır Kaydırmayı Aç/Kapat", linked_item_id="py.view.wrap", handler_attr="toggle_wrap", order=120),
        MenuItemSpec("py.ctx.code.toggle_mode", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Salt-Okunur / Düzenleme Modu", label_fn=_py_mode_label, linked_item_id="py.file.toggle_mode", handler_attr="on_mode_button_click", order=130),
        MenuItemSpec("py.ctx.code.readonly_swatches", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Renk Kutucuklarını Göster/Gizle", label_fn=_py_swatches_label, linked_item_id="py.view.readonly_swatches", visible_when=_is_ro, handler_attr="toggle_readonly_swatches", order=140),
        MenuItemSpec("py.ctx.code.sep4", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", order=145),
        MenuItemSpec("py.ctx.code.open_folder", "py_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Dosya Klasörünü Aç", linked_item_id="py.file.open_folder", handler_attr="open_containing_folder", order=150),
    ])

    for idx, (s_key, s_lbl, s_desc) in enumerate(PYTHON_SNIPPETS):
        items.append(
            MenuItemSpec(
                f"py.ctx.snippet.{s_key}",
                "py_editor",
                "context",
                "Kod Şablonları",
                context_menu_id="snippet_ctx",
                label=strip_menu_icon(s_lbl),
                visible_when=_not_ro,
                command_factory=lambda w, _c, k=s_key: (lambda: w.insert_python_snippet(k)),
                description=s_desc,
                order=10 + idx,
            )
        )

    cat.register_items(items, replace=True)
    return cat


def register_md_editor_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Markdown Editörü üst menü ve belge bağlam menüsünü kataloğa kaydeder."""
    from ib_ui.viewers.ib_markdown_renderer import ALERT_STYLES
    from ib_ui.viewers.ib_md_insert_mixin import MD_CALLOUT_TYPES, MD_CODE_LANGUAGES
    from ib_ui.viewers.ib_md_productivity import MD_TEMPLATE_LABELS

    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="md_editor",
            title="Markdown Editörü",
            has_menubar=True,
            order=3,
            description="Yerleşik Markdown görüntüleme ve düzenleme penceresi.",
            context_menu_titles={"doc_ctx": "Belge Alanı Sağ Tık"},
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("md.file.new", "md_editor", "menubar", "Dosya", label="Yeni Boş Belge", shortcut="<Control-n>", accelerator="Ctrl+N", handler_attr="new_document", visible_when=_md_not_db, order=10),
        MenuItemSpec("md.file.open", "md_editor", "menubar", "Dosya", label="Dosyadan Aç / İçe Aktar...", shortcut="<Control-o>", accelerator="Ctrl+O", handler_attr="open_markdown_file", visible_when=_md_not_db, order=20),
        MenuItemSpec("md.file.sep1", "md_editor", "menubar", "Dosya", kind="separator", visible_when=_md_not_db, order=25),
        MenuItemSpec("md.file.save", "md_editor", "menubar", "Dosya", label="Kaydet", label_fn=_md_save_label, shortcut="<Control-s>", accelerator="Ctrl+S", handler_attr="save_document", visible_when=_md_can_save, toolbar_ids=("save_btn",), order=30),
        MenuItemSpec("md.file.save_as", "md_editor", "menubar", "Dosya", label="Farklı Kaydet...", label_fn=_md_save_as_label, shortcut="<Control-Shift-S>", accelerator="Ctrl+Shift+S", handler_attr="save_file_as", toolbar_ids=("export_btn",), order=40),
        MenuItemSpec("md.file.export_html", "md_editor", "menubar", "Dosya", label="HTML Olarak Dışa Aktar...", handler_attr="export_to_html", order=50),
        MenuItemSpec("md.file.export_pdf", "md_editor", "menubar", "Dosya", label="PDF Olarak Dışa Aktar (.pdf)...", handler_attr="export_to_pdf", order=55),
        MenuItemSpec("md.file.preview_browser", "md_editor", "menubar", "Dosya", label="Tarayıcıda Önizle", shortcut="<Control-Shift-B>", accelerator="Ctrl+Shift+B", handler_attr="preview_in_browser", toolbar_ids=("browser_btn",), order=60),
        MenuItemSpec("md.file.reload", "md_editor", "menubar", "Dosya", label="Diskten Yeniden Yükle", shortcut="<Control-r>", accelerator="Ctrl+R", handler_attr="reload_from_disk", visible_when=_md_has_file_not_db, order=70),
        MenuItemSpec("md.file.sep2", "md_editor", "menubar", "Dosya", kind="separator", order=75),
        MenuItemSpec("md.file.toggle_mode", "md_editor", "menubar", "Dosya", label="Düzenleme / Önizleme Modu", label_fn=_md_mode_label, shortcut="<Control-e>", accelerator="Ctrl+E", handler_attr="on_edit_mode_button_click", toolbar_ids=("edit_mode_btn",), order=80),
        MenuItemSpec("md.file.open_folder", "md_editor", "menubar", "Dosya", label="Dosya Klasörünü Aç", handler_attr="open_containing_folder", visible_when=_md_has_file, toolbar_ids=("folder_btn",), order=90),
        MenuItemSpec("md.file.sep3", "md_editor", "menubar", "Dosya", kind="separator", order=95),
        MenuItemSpec("md.file.close", "md_editor", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="_on_close", toolbar_ids=("btn_close",), order=100),

        # --- Düzen ---
        MenuItemSpec("md.edit.undo", "md_editor", "menubar", "Düzen", label="Geri Al", accelerator="Ctrl+Z", handler_attr="undo_edit", visible_when=_not_ro, order=10),
        MenuItemSpec("md.edit.redo", "md_editor", "menubar", "Düzen", label="Yinele", accelerator="Ctrl+Y", handler_attr="redo_edit", visible_when=_not_ro, order=20),
        MenuItemSpec("md.edit.sep1", "md_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("md.edit.cut", "md_editor", "menubar", "Düzen", label="Kes", accelerator="Ctrl+X", handler_attr="cut_selected_text", visible_when=_not_ro, order=30),
        MenuItemSpec("md.edit.copy", "md_editor", "menubar", "Düzen", label="Kopyala", accelerator="Ctrl+C", handler_attr="copy_selected_text", order=40),
        MenuItemSpec("md.edit.copy_rich", "md_editor", "menubar", "Düzen", label="Biçimli Kopyala (Word / Yazdırma)", shortcut="<Control-Shift-C>", accelerator="Ctrl+Shift+C", handler_attr="copy_rich_for_word", order=50),
        MenuItemSpec("md.edit.paste", "md_editor", "menubar", "Düzen", label="Yapıştır", accelerator="Ctrl+V", handler_attr="paste_from_clipboard", visible_when=_not_ro, order=60),
        MenuItemSpec("md.edit.select_all", "md_editor", "menubar", "Düzen", label="Tümünü Seç", accelerator="Ctrl+A", handler_attr="select_all_text", order=70),
        MenuItemSpec("md.edit.copy_all", "md_editor", "menubar", "Düzen", label="Tüm Markdown Kaynağını Kopyala", handler_attr="copy_all_markdown", toolbar_ids=("btn_copy",), order=80),
        MenuItemSpec("md.edit.sep2", "md_editor", "menubar", "Düzen", kind="separator", order=85),
        MenuItemSpec("md.edit.find", "md_editor", "menubar", "Düzen", label="Bul", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="_focus_search", order=90),
        MenuItemSpec("md.edit.replace", "md_editor", "menubar", "Düzen", label="Bul ve Değiştir", shortcut="<Control-h>", accelerator="Ctrl+H", handler_attr="toggle_replace_bar", visible_when=_not_ro, order=100),
        MenuItemSpec("md.edit.goto_line", "md_editor", "menubar", "Düzen", label="Satıra Git...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="goto_line_dialog", order=110),
        MenuItemSpec("md.edit.sep3", "md_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=115),
        MenuItemSpec("md.edit.duplicate", "md_editor", "menubar", "Düzen", label="Satırı / Seçimi Çoğalt", accelerator="Ctrl+D", handler_attr="duplicate_selection_or_line", visible_when=_not_ro, order=120),
        MenuItemSpec("md.edit.move_up", "md_editor", "menubar", "Düzen", label="Satırı Yukarı Taşı", accelerator="Alt+Up", command_factory=lambda w, _c: (lambda: w.move_lines_vertical(-1)), visible_when=_not_ro, order=130),
        MenuItemSpec("md.edit.move_down", "md_editor", "menubar", "Düzen", label="Satırı Aşağı Taşı", accelerator="Alt+Down", command_factory=lambda w, _c: (lambda: w.move_lines_vertical(1)), visible_when=_not_ro, order=140),
        MenuItemSpec("md.edit.delete_line", "md_editor", "menubar", "Düzen", label="Aktif Satırı Sil", accelerator="Ctrl+Shift+K", handler_attr="delete_current_line", visible_when=_not_ro, order=150),
        MenuItemSpec("md.edit.sep4", "md_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=155),
        MenuItemSpec("md.edit.indent", "md_editor", "menubar", "Düzen", label="Girinti Artır", accelerator="Tab", handler_attr="indent_selection_or_line", visible_when=_not_ro, order=160),
        MenuItemSpec("md.edit.dedent", "md_editor", "menubar", "Düzen", label="Girinti Azalt", accelerator="Shift+Tab", handler_attr="dedent_selection_or_line", visible_when=_not_ro, order=170),
    ]

    for lvl in range(1, 7):
        items.append(
            MenuItemSpec(
                f"md.format.h{lvl}",
                "md_editor",
                "menubar",
                "Biçim",
                submenu_path=("Başlık Seviyesi",),
                label=f"H{lvl} — {'#' * lvl} Başlık {lvl}",
                visible_when=_not_ro,
                command_factory=lambda w, _c, n=lvl: (lambda: w.md_set_heading_level(n)),
                order=10 + lvl,
            )
        )
    items.extend([
        MenuItemSpec("md.format.h_sep", "md_editor", "menubar", "Biçim", submenu_path=("Başlık Seviyesi",), kind="separator", visible_when=_not_ro, order=18),
        MenuItemSpec("md.format.h0", "md_editor", "menubar", "Biçim", submenu_path=("Başlık Seviyesi",), label="Başlığı Kaldır", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_set_heading_level(0)), order=19),
        MenuItemSpec("md.format.bold", "md_editor", "menubar", "Biçim", label="Kalın", accelerator="Ctrl+B", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("**", "**", "kalın")), order=30),
        MenuItemSpec("md.format.italic", "md_editor", "menubar", "Biçim", label="İtalik", accelerator="Ctrl+I", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("*", "*", "italik")), order=40),
        MenuItemSpec("md.format.strike", "md_editor", "menubar", "Biçim", label="Üstü Çizili", accelerator="Ctrl+Shift+U", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("~~", "~~", "üstü çizili")), order=50),
        MenuItemSpec("md.format.underline", "md_editor", "menubar", "Biçim", label="Altı Çizili", accelerator="Ctrl+U", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("<u>", "</u>", "altı çizili")), order=60),
        MenuItemSpec("md.format.sub", "md_editor", "menubar", "Biçim", label="Alt Simge (<sub>)", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("<sub>", "</sub>", "alt")), order=70),
        MenuItemSpec("md.format.sup", "md_editor", "menubar", "Biçim", label="Üst Simge (<sup>)", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("<sup>", "</sup>", "üst")), order=80),
        MenuItemSpec("md.format.inline_code", "md_editor", "menubar", "Biçim", label="Satır İçi Kod", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_wrap_selection("`", "`", "kod")), order=90),
        MenuItemSpec("md.format.colored_text", "md_editor", "menubar", "Biçim", label="Renkli Metin...", visible_when=_not_ro, handler_attr="md_insert_colored_text", order=100),
        MenuItemSpec("md.format.sep1", "md_editor", "menubar", "Biçim", kind="separator", visible_when=_not_ro, order=105),
        MenuItemSpec("md.format.clear_fmt", "md_editor", "menubar", "Biçim", label="Biçim İşaretlerini Temizle", visible_when=_not_ro, handler_attr="md_clear_formatting", order=110),

        # --- Ekle ---
        MenuItemSpec("md.insert.ul", "md_editor", "menubar", "Ekle", label="Madde Listesi", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_prefix_lines("- ")), order=10),
        MenuItemSpec("md.insert.ol", "md_editor", "menubar", "Ekle", label="Numaralı Liste", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_prefix_lines("1. ")), order=20),
        MenuItemSpec("md.insert.checklist", "md_editor", "menubar", "Ekle", label="Görev Listesi / Durum Değiştir", accelerator="Ctrl+Shift+X", visible_when=_not_ro, handler_attr="md_toggle_checklist", order=30),
        MenuItemSpec("md.insert.quote", "md_editor", "menubar", "Ekle", label="Alıntı", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.md_prefix_lines("> ")), order=40),
    ])

    for idx, c_kind in enumerate(MD_CALLOUT_TYPES):
        c_lbl = strip_menu_icon(ALERT_STYLES.get(c_kind, (c_kind,))[0])
        items.append(
            MenuItemSpec(
                f"md.insert.callout.{c_kind.lower()}",
                "md_editor",
                "menubar",
                "Ekle",
                submenu_path=("Uyarı Kutusu (Alert)",),
                label=f"{c_lbl} ([!{c_kind}])",
                visible_when=_not_ro,
                command_factory=lambda w, _c, k=c_kind: (lambda: w.md_insert_callout(k)),
                order=50 + idx,
            )
        )
    items.append(MenuItemSpec("md.insert.sep1", "md_editor", "menubar", "Ekle", kind="separator", visible_when=_not_ro, order=65))
    for idx, c_lang in enumerate(MD_CODE_LANGUAGES):
        items.append(
            MenuItemSpec(
                f"md.insert.code.{c_lang}",
                "md_editor",
                "menubar",
                "Ekle",
                submenu_path=("Kod Bloğu (Dil Seçimli)",),
                label=f"```{c_lang}",
                visible_when=_not_ro,
                command_factory=lambda w, _c, lg=c_lang: (lambda: w.md_insert_code_block_lang(lg)),
                order=70 + idx,
            )
        )
    items.extend([
        MenuItemSpec("md.insert.link", "md_editor", "menubar", "Ekle", label="Bağlantı Ekle...", visible_when=_not_ro, handler_attr="open_link_wizard", order=90),
        MenuItemSpec("md.insert.image", "md_editor", "menubar", "Ekle", label="Görsel Ekle...", visible_when=_not_ro, handler_attr="md_insert_image", order=100),
        MenuItemSpec("md.insert.table", "md_editor", "menubar", "Ekle", label="Tablo Sihirbazı...", visible_when=_not_ro, handler_attr="open_table_wizard", order=110),
        MenuItemSpec("md.insert.footnote", "md_editor", "menubar", "Ekle", label="Dipnot Ekle...", visible_when=_not_ro, handler_attr="md_insert_footnote", order=120),
        MenuItemSpec("md.insert.emoji_badge", "md_editor", "menubar", "Ekle", label="Emoji / Rozet Ekle...", visible_when=_not_ro, handler_attr="open_emoji_badge_picker", order=130),
        MenuItemSpec("md.insert.sep2", "md_editor", "menubar", "Ekle", kind="separator", visible_when=_not_ro, order=135),
        MenuItemSpec("md.insert.auto_toc", "md_editor", "menubar", "Ekle", label="Otomatik İçindekiler (TOC) Ekle", visible_when=_not_ro, handler_attr="md_insert_auto_toc", order=140),
    ])
    for idx, (tpl_key, tpl_lbl) in enumerate(MD_TEMPLATE_LABELS):
        items.append(
            MenuItemSpec(
                f"md.insert.tpl.{tpl_key}",
                "md_editor",
                "menubar",
                "Ekle",
                submenu_path=("Hazır Belge Şablonları",),
                label=strip_menu_icon(tpl_lbl),
                visible_when=_not_ro,
                command_factory=lambda w, _c, k=tpl_key: (lambda: w.md_insert_template(k)),
                order=150 + idx,
            )
        )
    items.extend([
        MenuItemSpec("md.insert.timestamp", "md_editor", "menubar", "Ekle", label="Tarih / Saat Damgası", shortcut="<F5>", accelerator="F5", visible_when=_not_ro, handler_attr="md_insert_timestamp", order=170),
        MenuItemSpec("md.insert.hr", "md_editor", "menubar", "Ekle", label="Yatay Çizgi", visible_when=_not_ro, handler_attr="md_insert_hr", order=180),

        # --- Görünüm ---
        MenuItemSpec("md.view.split_preview", "md_editor", "menubar", "Görünüm", label="Bölünmüş Görünüm (Canlı Önizleme)", shortcut="<Control-Shift-P>", accelerator="Ctrl+Shift+P", handler_attr="toggle_split_preview", toolbar_ids=("split_btn",), order=10),
        MenuItemSpec("md.view.preview_browser", "md_editor", "menubar", "Görünüm", label="Tarayıcıda Önizle", accelerator="Ctrl+Shift+B", linked_item_id="md.file.preview_browser", handler_attr="preview_in_browser", order=20),
        MenuItemSpec("md.view.toc", "md_editor", "menubar", "Görünüm", label="İçindekiler Paneli", shortcut="<Control-Shift-O>", accelerator="Ctrl+Shift+O", handler_attr="toggle_toc", toolbar_ids=("toc_btn",), order=30),
        MenuItemSpec("md.view.raw_mode", "md_editor", "menubar", "Görünüm", label="Biçimli MD / Ham Kaynak Geçişi", visible_when=_is_ro, handler_attr="toggle_raw_mode", toolbar_ids=("mode_btn",), order=40),
        MenuItemSpec("md.view.gutter", "md_editor", "menubar", "Görünüm", label="Satır Numaraları (Gutter)", handler_attr="toggle_md_gutter", order=50),
        MenuItemSpec("md.view.wrap", "md_editor", "menubar", "Görünüm", label="Satır Kaydırma (Word Wrap)", shortcut="<Alt-z>", accelerator="Alt+Z", handler_attr="toggle_wrap", order=60),
        MenuItemSpec("md.view.sep1", "md_editor", "menubar", "Görünüm", kind="separator", order=65),
        MenuItemSpec("md.view.font_inc", "md_editor", "menubar", "Görünüm", label="Yazı Tipini Büyüt", shortcut="<Control-plus>", accelerator="Ctrl++", command_factory=lambda w, _c: (lambda: w.change_font_size(1)), order=70),
        MenuItemSpec("md.view.font_dec", "md_editor", "menubar", "Görünüm", label="Yazı Tipini Küçült", shortcut="<Control-minus>", accelerator="Ctrl+-", command_factory=lambda w, _c: (lambda: w.change_font_size(-1)), order=80),
        MenuItemSpec("md.view.font_reset", "md_editor", "menubar", "Görünüm", label="Yazı Tipini Sıfırla (12)", shortcut="<Control-0>", accelerator="Ctrl+0", handler_attr="reset_font_size", order=90),

        # --- Araçlar ---
        MenuItemSpec("md.tools.align_tables", "md_editor", "menubar", "Araçlar", label="Markdown Tablolarını Hizala", visible_when=_not_ro, handler_attr="md_align_tables", order=10),
        MenuItemSpec("md.tools.renumber_lists", "md_editor", "menubar", "Araçlar", label="Numaralı Listeyi Yeniden Sırala", visible_when=_not_ro, handler_attr="md_renumber_lists", order=20),
        MenuItemSpec("md.tools.sep1", "md_editor", "menubar", "Araçlar", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("md.tools.doc_stats", "md_editor", "menubar", "Araçlar", label="Belge İstatistikleri...", handler_attr="open_document_stats_dialog", order=30),
        MenuItemSpec("md.tools.copy_all", "md_editor", "menubar", "Araçlar", label="Tüm Markdown Kaynağını Kopyala", linked_item_id="md.edit.copy_all", handler_attr="copy_all_markdown", order=40),

        # --- Yardım ---
        MenuItemSpec("md.help.shortcuts", "md_editor", "menubar", "Yardım", label="Markdown Kopya Kağıdı ve Kısayollar", shortcut="<F1>", accelerator="F1", handler_attr="show_md_shortcuts_info", order=10),

        # --- Sağ Tık: Belge Alanı ---
        MenuItemSpec("md.ctx.doc.copy", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Kopyala (Ctrl+C)", linked_item_id="md.edit.copy", state_fn=_has_sel_state, handler_attr="copy_selected_text", order=10),
        MenuItemSpec("md.ctx.doc.select_all", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tümünü Seç (Ctrl+A)", linked_item_id="md.edit.select_all", handler_attr="select_all_text", order=20),
        MenuItemSpec("md.ctx.doc.copy_all", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tüm Markdown Kaynağını Kopyala", linked_item_id="md.edit.copy_all", handler_attr="copy_all_markdown", order=30),
        MenuItemSpec("md.ctx.doc.search_sel", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Seçili Metni Ara", linked_item_id="md.edit.find", state_fn=_has_sel_state, handler_attr="search_selected_text", order=40),
        MenuItemSpec("md.ctx.doc.sep1", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", kind="separator", order=45),
        MenuItemSpec("md.ctx.doc.undo", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Geri Al (Ctrl+Z)", linked_item_id="md.edit.undo", visible_when=_not_ro, handler_attr="undo_edit", order=50),
        MenuItemSpec("md.ctx.doc.redo", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yinele (Ctrl+Y)", linked_item_id="md.edit.redo", visible_when=_not_ro, handler_attr="redo_edit", order=60),
        MenuItemSpec("md.ctx.doc.cut", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Kes (Ctrl+X)", linked_item_id="md.edit.cut", visible_when=_not_ro, state_fn=_has_sel_state, handler_attr="cut_selected_text", order=70),
        MenuItemSpec("md.ctx.doc.paste", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yapıştır (Ctrl+V)", linked_item_id="md.edit.paste", visible_when=_not_ro, handler_attr="paste_from_clipboard", order=80),
        MenuItemSpec("md.ctx.doc.save", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Kaydet (Ctrl+S)", linked_item_id="md.file.save", visible_when=_not_ro, handler_attr="save_document", order=90),
        MenuItemSpec("md.ctx.doc.save_as", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Dosyaya Kaydet (Ctrl+Shift+S)", linked_item_id="md.file.save_as", handler_attr="save_file_as", order=100),
        MenuItemSpec("md.ctx.doc.toggle_mode", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Düzenleme / Önizleme Modu", label_fn=_md_mode_label, linked_item_id="md.file.toggle_mode", handler_attr="on_edit_mode_button_click", order=110),
        MenuItemSpec("md.ctx.doc.raw_mode", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Biçimli / Ham Kaynak Geçişi", linked_item_id="md.view.raw_mode", visible_when=_is_ro, handler_attr="toggle_raw_mode", order=120),
        MenuItemSpec("md.ctx.doc.copy_rich", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Biçimli Kopyala (Word) (Ctrl+Shift+C)", linked_item_id="md.edit.copy_rich", handler_attr="copy_rich_for_word", order=130),
        MenuItemSpec("md.ctx.doc.preview_browser", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tarayıcıda Önizle (Ctrl+Shift+B)", linked_item_id="md.file.preview_browser", handler_attr="preview_in_browser", order=140),
        MenuItemSpec("md.ctx.doc.export_pdf", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="PDF Olarak Dışa Aktar (.pdf)...", linked_item_id="md.file.export_pdf", handler_attr="export_to_pdf", order=145),
        MenuItemSpec("md.ctx.doc.toc", "md_editor", "context", "Belge Alanı", context_menu_id="doc_ctx", label="İçindekiler Panelini Aç/Kapat", linked_item_id="md.view.toc", handler_attr="toggle_toc", order=150),
    ])

    cat.register_items(items, replace=True)
    return cat


def register_json_editor_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """JSON Editörü üst menü, kod/ağaç sağ tık ve dışa aktarma menülerini kataloğa kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="json_editor",
            title="JSON Editörü",
            has_menubar=True,
            order=4,
            description="Yerleşik JSON ağaç/kod/tablo görüntüleme ve düzenleme penceresi.",
            context_menu_titles={
                "code_ctx": "Kod Alanı Sağ Tık",
                "tree_ctx": "Ağaç Görünümü Sağ Tık",
                "export_ctx": "Dışa Aktar Menüsü",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("json.file.new", "json_editor", "menubar", "Dosya", label="Yeni JSON", shortcut="<Control-n>", accelerator="Ctrl+N", handler_attr="new_json_document", visible_when=_not_ro, toolbar_ids=("tb_new_btn",), order=10),
        MenuItemSpec("json.file.open", "json_editor", "menubar", "Dosya", label="Dosya Aç...", shortcut="<Control-o>", accelerator="Ctrl+O", handler_attr="open_json_file_dialog", visible_when=_not_ro, toolbar_ids=("tb_open_btn",), order=20),
        MenuItemSpec("json.file.sep1", "json_editor", "menubar", "Dosya", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("json.file.save", "json_editor", "menubar", "Dosya", label="Kaydet", shortcut="<Control-s>", accelerator="Ctrl+S", handler_attr="save_file", visible_when=_not_ro, toolbar_ids=("save_btn",), order=30),
        MenuItemSpec("json.file.save_as", "json_editor", "menubar", "Dosya", label="Farklı Kaydet...", shortcut="<Control-Shift-S>", accelerator="Ctrl+Shift+S", handler_attr="save_file_as", visible_when=_not_ro, order=40),
        MenuItemSpec("json.file.reload", "json_editor", "menubar", "Dosya", label="Diskten Yeniden Yükle", shortcut="<Control-r>", accelerator="Ctrl+R", handler_attr="reload_from_disk", order=50),
        MenuItemSpec("json.file.sep2", "json_editor", "menubar", "Dosya", kind="separator", order=55),
        MenuItemSpec("json.file.toggle_mode", "json_editor", "menubar", "Dosya", label="Salt-Okunur / Düzenleme Modu", label_fn=_json_mode_label, shortcut="<Control-e>", accelerator="Ctrl+E", handler_attr="on_mode_button_click", toolbar_ids=("mode_btn",), order=60),
        MenuItemSpec("json.file.open_folder", "json_editor", "menubar", "Dosya", label="Dosya Klasörünü Aç", handler_attr="open_containing_folder", order=70),
        MenuItemSpec("json.file.sep3", "json_editor", "menubar", "Dosya", kind="separator", order=75),
        MenuItemSpec("json.file.close", "json_editor", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="_on_close", order=80),

        # --- Düzen ---
        MenuItemSpec("json.edit.undo", "json_editor", "menubar", "Düzen", label="Geri Al", accelerator="Ctrl+Z", handler_attr="undo_edit", visible_when=_not_ro, order=10),
        MenuItemSpec("json.edit.redo", "json_editor", "menubar", "Düzen", label="Yinele", accelerator="Ctrl+Y", handler_attr="redo_edit", visible_when=_not_ro, order=20),
        MenuItemSpec("json.edit.sep1", "json_editor", "menubar", "Düzen", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("json.edit.cut", "json_editor", "menubar", "Düzen", label="Kes", accelerator="Ctrl+X", handler_attr="cut_selected_text", visible_when=_not_ro, order=30),
        MenuItemSpec("json.edit.copy", "json_editor", "menubar", "Düzen", label="Kopyala", accelerator="Ctrl+C", handler_attr="copy_selected_text", order=40),
        MenuItemSpec("json.edit.paste", "json_editor", "menubar", "Düzen", label="Yapıştır", accelerator="Ctrl+V", handler_attr="paste_from_clipboard", visible_when=_not_ro, order=50),
        MenuItemSpec("json.edit.select_all", "json_editor", "menubar", "Düzen", label="Tümünü Seç", accelerator="Ctrl+A", handler_attr="select_all_text", order=60),
        MenuItemSpec("json.edit.copy_all", "json_editor", "menubar", "Düzen", label="Tüm JSON'ı Kopyala", handler_attr="copy_all_json", order=70),
        MenuItemSpec("json.edit.sep2", "json_editor", "menubar", "Düzen", kind="separator", order=75),
        MenuItemSpec("json.edit.find", "json_editor", "menubar", "Düzen", label="Bul", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="_focus_search", toolbar_ids=("tb_find_btn",), order=80),
        MenuItemSpec("json.edit.replace", "json_editor", "menubar", "Düzen", label="Bul ve Değiştir", shortcut="<Control-h>", accelerator="Ctrl+H", handler_attr="toggle_replace_bar", visible_when=_not_ro, order=90),
        MenuItemSpec("json.edit.goto_line", "json_editor", "menubar", "Düzen", label="Satıra Git...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="goto_line_dialog", order=100),

        # --- Biçim & Doğrula ---
        MenuItemSpec("json.format.pretty", "json_editor", "menubar", "Biçim & Doğrula", label="Güzel Biçimlendir (Pretty Print)", shortcut="<Control-Shift-F>", accelerator="Ctrl+Shift+F", command_factory=lambda w, _c: (lambda: w.format_pretty_json()), visible_when=_not_ro, order=10),
        MenuItemSpec("json.format.minify", "json_editor", "menubar", "Biçim & Doğrula", label="Sıkıştır (Minify)", shortcut="<Control-Shift-M>", accelerator="Ctrl+Shift+M", handler_attr="minify_current_json", visible_when=_not_ro, order=20),
        MenuItemSpec("json.format.sort_keys", "json_editor", "menubar", "Biçim & Doğrula", label="Anahtarları Sırala (A→Z)", command_factory=lambda w, _c: (lambda: w.format_pretty_json(sort_keys=True)), visible_when=_not_ro, order=30),
        MenuItemSpec("json.format.repair", "json_editor", "menubar", "Biçim & Doğrula", label="Hızlı JSON Onarım", handler_attr="repair_current_json", visible_when=_not_ro, order=40),
        MenuItemSpec("json.format.indent_2", "json_editor", "menubar", "Biçim & Doğrula", submenu_path=("Girinti Genişliği",), label="2 Boşluk", kind="radiobutton", var_attr="_indent_menu_var", value=2, command_factory=lambda w, _c: (lambda: w.set_json_indent(2)), visible_when=_not_ro, order=50),
        MenuItemSpec("json.format.indent_4", "json_editor", "menubar", "Biçim & Doğrula", submenu_path=("Girinti Genişliği",), label="4 Boşluk", kind="radiobutton", var_attr="_indent_menu_var", value=4, command_factory=lambda w, _c: (lambda: w.set_json_indent(4)), visible_when=_not_ro, order=51),
        MenuItemSpec("json.format.sep1", "json_editor", "menubar", "Biçim & Doğrula", kind="separator", visible_when=_not_ro, order=55),
        MenuItemSpec("json.format.validate", "json_editor", "menubar", "Biçim & Doğrula", label="Sözdizimini Şimdi Denetle", shortcut="<F7>", accelerator="F7", command_factory=lambda w, _c: (lambda: w.run_json_validation(interactive=True)), order=60),
        MenuItemSpec("json.format.copy_jsonpath", "json_editor", "menubar", "Biçim & Doğrula", label="Seçili JSONPath'i Kopyala", handler_attr="copy_selected_jsonpath", order=70),
        MenuItemSpec("json.format.copy_subtree", "json_editor", "menubar", "Biçim & Doğrula", label="Seçili Alt Ağacı Kopyala", handler_attr="copy_selected_subtree_json", order=80),

        # --- Görünüm ---
        MenuItemSpec("json.view.mode_split", "json_editor", "menubar", "Görünüm", label="Bölünmüş Mod (Ağaç + Kod)", command_factory=lambda w, _c: (lambda: w.set_view_mode("split")), toolbar_ids=("tb_split_btn",), order=10),
        MenuItemSpec("json.view.mode_tree", "json_editor", "menubar", "Görünüm", label="Yalnızca Ağaç Görünümü", command_factory=lambda w, _c: (lambda: w.set_view_mode("tree")), toolbar_ids=("tb_tree_btn",), order=20),
        MenuItemSpec("json.view.mode_code", "json_editor", "menubar", "Görünüm", label="Yalnızca Ham Kod", command_factory=lambda w, _c: (lambda: w.set_view_mode("code")), toolbar_ids=("tb_code_btn",), order=30),
        MenuItemSpec("json.view.mode_table", "json_editor", "menubar", "Görünüm", label="Tablo Görünümü", command_factory=lambda w, _c: (lambda: w.set_view_mode("table")), toolbar_ids=("tb_table_btn",), order=40),
        MenuItemSpec("json.view.sep1", "json_editor", "menubar", "Görünüm", kind="separator", order=45),
        MenuItemSpec("json.view.expand_all", "json_editor", "menubar", "Görünüm", label="Tüm Ağaç Düğümlerini Aç", handler_attr="expand_all_tree_nodes", order=50),
        MenuItemSpec("json.view.collapse_all", "json_editor", "menubar", "Görünüm", label="Tüm Ağaç Düğümlerini Kapat", handler_attr="collapse_all_tree_nodes", order=60),
        MenuItemSpec("json.view.sep2", "json_editor", "menubar", "Görünüm", kind="separator", order=65),
        MenuItemSpec("json.view.wrap", "json_editor", "menubar", "Görünüm", label="Satır Kaydırma (Word Wrap)", shortcut="<Alt-z>", accelerator="Alt+Z", handler_attr="toggle_wrap", toolbar_ids=("tb_wrap_btn",), order=70),
        MenuItemSpec("json.view.font_inc", "json_editor", "menubar", "Görünüm", label="Yazı Tipini Büyüt", shortcut="<Control-plus>", accelerator="Ctrl++", command_factory=lambda w, _c: (lambda: w.change_font_size(1)), order=80),
        MenuItemSpec("json.view.font_dec", "json_editor", "menubar", "Görünüm", label="Yazı Tipini Küçült", shortcut="<Control-minus>", accelerator="Ctrl+-", command_factory=lambda w, _c: (lambda: w.change_font_size(-1)), order=90),
        MenuItemSpec("json.view.font_reset", "json_editor", "menubar", "Görünüm", label="Yazı Tipini Sıfırla (13)", shortcut="<Control-0>", accelerator="Ctrl+0", command_factory=lambda w, _c: (lambda: w.change_font_size(13 - w.font_size)), order=100),

        # --- Yedekleme ---
        MenuItemSpec("json.backup.live_diff", "json_editor", "menubar", "Yedekleme", label="Canlı Disk Farkı", shortcut="<Control-Shift-D>", accelerator="Ctrl+Shift+D", handler_attr="toggle_json_live_diff", visible_when=_not_ro, toolbar_ids=("tb_diff_btn",), order=10),
        MenuItemSpec("json.backup.pre_save", "json_editor", "menubar", "Yedekleme", label="Kayıt Öncesi .bak Yedeği", handler_attr="toggle_json_pre_save_backup", visible_when=_not_ro, toolbar_ids=("tb_bak_btn",), order=20),
        MenuItemSpec("json.backup.versions", "json_editor", "menubar", "Yedekleme", label="Yedek Sürümleriyle Karşılaştır", shortcut="<Control-Shift-V>", accelerator="Ctrl+Shift+V", handler_attr="open_json_version_compare", toolbar_ids=("tb_versions_btn",), order=30),

        # --- Yardım ---
        MenuItemSpec("json.help.guide", "json_editor", "menubar", "Yardım", label="JSON Editör Yardımı", shortcut="<F1>", accelerator="F1", handler_attr="open_json_help", toolbar_ids=("tb_help_btn",), order=10),

        # --- Sağ Tık: Kod Alanı ---
        MenuItemSpec("json.ctx.code.undo", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Geri Al (Ctrl+Z)", linked_item_id="json.edit.undo", visible_when=_not_ro, handler_attr="undo_edit", order=10),
        MenuItemSpec("json.ctx.code.redo", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Yinele (Ctrl+Y)", linked_item_id="json.edit.redo", visible_when=_not_ro, handler_attr="redo_edit", order=20),
        MenuItemSpec("json.ctx.code.sep1", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", visible_when=_not_ro, order=25),
        MenuItemSpec("json.ctx.code.pretty", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Güzel Biçimlendir (Ctrl+Shift+F)", linked_item_id="json.format.pretty", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.format_pretty_json()), order=30),
        MenuItemSpec("json.ctx.code.minify", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Sıkıştır (Ctrl+Shift+M)", linked_item_id="json.format.minify", visible_when=_not_ro, handler_attr="minify_current_json", order=40),
        MenuItemSpec("json.ctx.code.sort_keys", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Anahtarları Sırala (A→Z)", linked_item_id="json.format.sort_keys", visible_when=_not_ro, command_factory=lambda w, _c: (lambda: w.format_pretty_json(sort_keys=True)), order=50),
        MenuItemSpec("json.ctx.code.sep2", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", kind="separator", order=55),
        MenuItemSpec("json.ctx.code.copy", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Kopyala (Ctrl+C)", linked_item_id="json.edit.copy", handler_attr="copy_selected_text", order=60),
        MenuItemSpec("json.ctx.code.copy_all", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Tüm JSON'ı Kopyala", linked_item_id="json.edit.copy_all", handler_attr="copy_all_json", order=70),
        MenuItemSpec("json.ctx.code.goto_line", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Satıra Git... (Ctrl+G)", linked_item_id="json.edit.goto_line", handler_attr="goto_line_dialog", order=80),
        MenuItemSpec("json.ctx.code.wrap", "json_editor", "context", "Kod Alanı", context_menu_id="code_ctx", label="Satır Kaydırma (Alt+Z)", linked_item_id="json.view.wrap", handler_attr="toggle_wrap", order=90),

        # --- Sağ Tık: Ağaç Görünümü ---
        MenuItemSpec("json.ctx.tree.add_node", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="Düğüm / Anahtar Ekle...", visible_when=_not_ro, handler_attr="add_tree_node_action", order=10),
        MenuItemSpec("json.ctx.tree.edit_node", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="Değeri Düzenle...", visible_when=_not_ro, handler_attr="edit_tree_node_action", order=20),
        MenuItemSpec("json.ctx.tree.delete_node", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="Düğümü Sil", visible_when=_not_ro, handler_attr="delete_tree_node_action", order=30),
        MenuItemSpec("json.ctx.tree.sep1", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_not_ro, order=35),
        MenuItemSpec("json.ctx.tree.copy_jsonpath", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="JSONPath Kopyala", linked_item_id="json.format.copy_jsonpath", handler_attr="copy_selected_jsonpath", order=40),
        MenuItemSpec("json.ctx.tree.copy_subtree", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="Alt Ağacı JSON Kopyala", linked_item_id="json.format.copy_subtree", handler_attr="copy_selected_subtree_json", order=50),
        MenuItemSpec("json.ctx.tree.show_table", "json_editor", "context", "Ağaç Görünümü", context_menu_id="tree_ctx", label="Tabloda Göster", linked_item_id="json.view.mode_table", command_factory=lambda w, _c: (lambda: w.set_view_mode("table")), order=60),

        # --- Dışa Aktar Açılır Menüsü ---
        MenuItemSpec("json.ctx.export.python_dict", "json_editor", "context", "Dışa Aktar", context_menu_id="export_ctx", label="Python dict Olarak Panoya Kopyala", handler_attr="copy_as_python_dict", order=10),
        MenuItemSpec("json.ctx.export.minified_file", "json_editor", "context", "Dışa Aktar", context_menu_id="export_ctx", label="Sıkıştırılmış JSON Olarak Kaydet...", handler_attr="export_minified_json_file", order=20),
        MenuItemSpec("json.ctx.export.csv_file", "json_editor", "context", "Dışa Aktar", context_menu_id="export_ctx", label="CSV Olarak Dışa Aktar...", handler_attr="export_table_to_csv_file", order=30),
    ]

    cat.register_items(items, replace=True)
    return cat


def register_editors_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Python, Markdown, JSON ve HTML editör kataloglarının tamamını verilen kataloğa idempotent olarak kaydeder."""
    from ib_core.ib_menu_catalog_html import register_html_editor_catalog

    cat = catalog if catalog is not None else get_menu_catalog()
    register_py_editor_catalog(cat)
    register_md_editor_catalog(cat)
    register_json_editor_catalog(cat)
    register_html_editor_catalog(cat)
    return cat
