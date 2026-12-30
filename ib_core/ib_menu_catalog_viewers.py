"""Word (.docx), UDF (.udf) ve PDF belge okuyucuları için merkezi bildirimsel menü katalogları."""

from typing import List, Optional

from ib_core.ib_menu_catalog import (
    MenuCatalog,
    MenuContext,
    MenuItemSpec,
    ScreenMenuSpec,
    get_menu_catalog,
)


def _has_extra(key: str):
    """Bağlam sözlüğünde belirtilen anahtarın dolu olup olmadığını kontrol eden koşul üretir."""
    return lambda _w, c: bool(c.extra.get(key))


def _has_extra_not_none(key: str):
    """Bağlam sözlüğünde belirtilen anahtarın None olmadığını kontrol eden koşul üretir."""
    return lambda _w, c: c.extra.get(key) is not None


def _has_previewable_media(win, _ctx: MenuContext) -> bool:
    """Açık Word belgesinde önizlenebilir gömülü görsel varsa True döndürür."""
    media = getattr(getattr(win, "_doc", None), "media", ()) or ()
    return any(getattr(m, "is_previewable_image", False) for m in media)


def _state_from_extra(key: str):
    """Bağlam anahtarı True ise 'normal', değilse 'disabled' döndürür."""
    return lambda _w, c: "normal" if bool(c.extra.get(key)) else "disabled"


def register_docx_viewer_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Word (.docx) okuyucu üst menü ve bağlam menülerini (TXT/PDF/Başka Word hariç) kataloğa kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="docx_viewer",
            title="Word Okuyucu",
            has_menubar=True,
            order=5,
            description="Salt-okunur Word (.docx) belge okuyucu.",
            context_menu_titles={
                "doc_ctx": "Belge Alanı Sağ Tık",
                "table_ctx": "Tablo Sağ Tık",
                "media_ctx": "Görsel Sağ Tık",
                "export_ctx": "Hızlı Dışa Aktar Menüsü",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("docx.file.reload", "docx_viewer", "menubar", "Dosya", label="Diskten Yenile", shortcut="<F5>", accelerator="F5", handler_attr="reload_document_from_disk", toolbar_ids=("reload_btn",), order=10),
        MenuItemSpec("docx.file.open_folder", "docx_viewer", "menubar", "Dosya", label="Bulunduğu Klasörü Aç", handler_attr="open_containing_folder", toolbar_ids=("folder_btn",), order=20),
        MenuItemSpec("docx.file.open_word", "docx_viewer", "menubar", "Dosya", label="Microsoft Word ile Aç", handler_attr="_open_in_external_word", toolbar_ids=("word_open_btn",), order=30),
        MenuItemSpec("docx.file.sep1", "docx_viewer", "menubar", "Dosya", kind="separator", order=35),
        MenuItemSpec("docx.file.print", "docx_viewer", "menubar", "Dosya", label="Yazdır...", shortcut="<Control-p>", accelerator="Ctrl+P", handler_attr="print_document", order=40),
        MenuItemSpec("docx.file.sep2", "docx_viewer", "menubar", "Dosya", kind="separator", order=45),
        MenuItemSpec("docx.file.close", "docx_viewer", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="destroy", toolbar_ids=("close_btn",), order=50),

        # --- Düzen ---
        MenuItemSpec("docx.edit.copy", "docx_viewer", "menubar", "Düzen", label="Seçili Metni Kopyala", accelerator="Ctrl+C", handler_attr="_copy_selected_doc_text", order=10),
        MenuItemSpec("docx.edit.copy_rich", "docx_viewer", "menubar", "Düzen", label="Biçimli Kopyala (Word / HTML)", shortcut="<Control-Shift-C>", accelerator="Ctrl+Shift+C", handler_attr="copy_rich_html", order=20),
        MenuItemSpec("docx.edit.copy_all", "docx_viewer", "menubar", "Düzen", label="Tüm Metni Kopyala", command_factory=lambda w, _c: (lambda: w._copy_full_text_to_clipboard("Belge metni panoya kopyalandı.")), toolbar_ids=("copy_btn",), order=30),
        MenuItemSpec("docx.edit.select_all", "docx_viewer", "menubar", "Düzen", label="Tümünü Seç", accelerator="Ctrl+A", handler_attr="_select_all_doc_text", order=40),
        MenuItemSpec("docx.edit.sep1", "docx_viewer", "menubar", "Düzen", kind="separator", order=45),
        MenuItemSpec("docx.edit.find", "docx_viewer", "menubar", "Düzen", label="Belgede Bul...", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="_focus_search", order=50),
        MenuItemSpec("docx.edit.find_next", "docx_viewer", "menubar", "Düzen", label="Sonraki Eşleşme", shortcut="<F3>", accelerator="F3", handler_attr="find_next", order=60),
        MenuItemSpec("docx.edit.find_prev", "docx_viewer", "menubar", "Düzen", label="Önceki Eşleşme", shortcut="<Shift-F3>", accelerator="Shift+F3", handler_attr="find_prev", order=70),

        # --- Görünüm ---
        MenuItemSpec("docx.view.toc", "docx_viewer", "menubar", "Görünüm", label="Gezinme Panelini Aç / Gizle", shortcut="<Control-Shift-O>", accelerator="Ctrl+Shift+O", handler_attr="_toggle_toc_sidebar", toolbar_ids=("toc_btn",), order=10),
        MenuItemSpec("docx.view.page_layout", "docx_viewer", "menubar", "Görünüm", label="Sayfa Düzeni (A4 ↔ Akışkan)", handler_attr="toggle_page_layout", toolbar_ids=("_layout_btn",), order=20),
        MenuItemSpec("docx.view.theme.white", "docx_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Beyaz Kağıt", command_factory=lambda w, _c: (lambda: w.set_reading_theme("white")), order=30),
        MenuItemSpec("docx.view.theme.sepia", "docx_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Sepya", command_factory=lambda w, _c: (lambda: w.set_reading_theme("sepia")), order=31),
        MenuItemSpec("docx.view.theme.dark", "docx_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Gece Modu", command_factory=lambda w, _c: (lambda: w.set_reading_theme("dark")), order=32),
        MenuItemSpec("docx.view.focus", "docx_viewer", "menubar", "Görünüm", label="Odak Modu", shortcut="<F10>", accelerator="F10", handler_attr="toggle_focus_mode", toolbar_ids=("_focus_btn",), order=40),
        MenuItemSpec("docx.view.sep1", "docx_viewer", "menubar", "Görünüm", kind="separator", order=45),
        MenuItemSpec("docx.view.zoom_in", "docx_viewer", "menubar", "Görünüm", label="Yakınlaştır", shortcut="<Control-plus>", accelerator="Ctrl++", handler_attr="zoom_in", toolbar_ids=("zoom_in_btn",), order=50),
        MenuItemSpec("docx.view.zoom_out", "docx_viewer", "menubar", "Görünüm", label="Uzaklaştır", shortcut="<Control-minus>", accelerator="Ctrl+-", handler_attr="zoom_out", toolbar_ids=("zoom_out_btn",), order=60),
        MenuItemSpec("docx.view.zoom_reset", "docx_viewer", "menubar", "Görünüm", label="Yakınlaştırmayı Sıfırla (%100)", shortcut="<Control-0>", accelerator="Ctrl+0", handler_attr="reset_zoom", toolbar_ids=("zoom_reset_btn",), order=70),
        MenuItemSpec("docx.view.sep2", "docx_viewer", "menubar", "Görünüm", kind="separator", order=75),
        MenuItemSpec("docx.view.revisions", "docx_viewer", "menubar", "Görünüm", label="Revizyonları Göster / Gizle", handler_attr="toggle_revisions_mode", order=80),

        # --- Git ---
        MenuItemSpec("docx.go.quick_jump", "docx_viewer", "menubar", "Git", label="Hızlı Atla...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="open_quick_jump_palette", toolbar_ids=("_quick_jump_btn",), order=10),
        MenuItemSpec("docx.go.sep1", "docx_viewer", "menubar", "Git", kind="separator", order=15),
        MenuItemSpec("docx.go.bookmark_toggle", "docx_viewer", "menubar", "Git", label="Yer İmi Ekle / Kaldır", shortcut="<Control-b>", accelerator="Ctrl+B", handler_attr="toggle_bookmark_at_current_line", toolbar_ids=("_bookmark_btn",), order=20),
        MenuItemSpec("docx.go.bookmark_next", "docx_viewer", "menubar", "Git", label="Sonraki Yer İmi", shortcut="<F2>", accelerator="F2", handler_attr="jump_to_next_bookmark", order=30),
        MenuItemSpec("docx.go.bookmark_prev", "docx_viewer", "menubar", "Git", label="Önceki Yer İmi", shortcut="<Shift-F2>", accelerator="Shift+F2", handler_attr="jump_to_prev_bookmark", order=40),
        MenuItemSpec("docx.go.sep2", "docx_viewer", "menubar", "Git", kind="separator", order=45),
        MenuItemSpec("docx.go.tab_headings", "docx_viewer", "menubar", "Git", label="Başlıklar Sekmesi", command_factory=lambda w, _c: (lambda: w.switch_sidebar_tab("headings")), order=50),
        MenuItemSpec("docx.go.tab_tables", "docx_viewer", "menubar", "Git", label="Tablolar Sekmesi", command_factory=lambda w, _c: (lambda: w.switch_sidebar_tab("tables")), order=60),
        MenuItemSpec("docx.go.tab_media", "docx_viewer", "menubar", "Git", label="Görseller Sekmesi", command_factory=lambda w, _c: (lambda: w.switch_sidebar_tab("media")), order=70),
        MenuItemSpec("docx.go.tab_notes", "docx_viewer", "menubar", "Git", label="Notlar Sekmesi", command_factory=lambda w, _c: (lambda: w.switch_sidebar_tab("notes")), order=80),

        # --- Araçlar ---
        MenuItemSpec("docx.tools.inspector", "docx_viewer", "menubar", "Araçlar", label="Belge Özellikleri ve Teknik Denetçi...", handler_attr="open_docx_inspector", order=10),
        MenuItemSpec("docx.tools.extract_media", "docx_viewer", "menubar", "Araçlar", label="Tüm Gömülü Görselleri Klasöre Çıkar...", handler_attr="extract_all_embedded_media", order=20),
        MenuItemSpec("docx.tools.sep1", "docx_viewer", "menubar", "Araçlar", kind="separator", order=25),
        MenuItemSpec("docx.tools.versions", "docx_viewer", "menubar", "Araçlar", label="Yedek Sürümler ve Karşılaştır...", handler_attr="open_version_history_picker", order=30),
        MenuItemSpec("docx.tools.compare_internal", "docx_viewer", "menubar", "Araçlar", label="Diskten Başka .docx ile Karşılaştır (Dahili)...", command_factory=lambda w, _c: (lambda: w.compare_with_disk_docx(use_word_com=False)), order=40),
        MenuItemSpec("docx.tools.compare_word_com", "docx_viewer", "menubar", "Araçlar", label="Diskten Başka .docx ile Karşılaştır (MS Word)...", command_factory=lambda w, _c: (lambda: w.compare_with_disk_docx(use_word_com=True)), order=50),

        # --- Dışa Aktar (Hariç: Düz Metin TXT) ---
        MenuItemSpec("docx.export.html", "docx_viewer", "menubar", "Dışa Aktar", label="HTML Olarak Dışa Aktar (Çevrimdışı / Base64)...", handler_attr="export_document_as_html", order=10),
        MenuItemSpec("docx.export.markdown", "docx_viewer", "menubar", "Dışa Aktar", label="Markdown (.md) Olarak Dışa Aktar...", handler_attr="export_document_as_markdown", order=20),
        MenuItemSpec("docx.export.udf", "docx_viewer", "menubar", "Dışa Aktar", label="UDF (.udf) Olarak Dışa Aktar...", handler_attr="export_document_as_udf", order=30),
        MenuItemSpec("docx.export.pdf", "docx_viewer", "menubar", "Dışa Aktar", label="PDF Olarak Dışa Aktar (.pdf)...", handler_attr="export_document_as_pdf", order=35),

        # --- Yardım ---
        MenuItemSpec("docx.help.shortcuts", "docx_viewer", "menubar", "Yardım", label="Klavye Kısayolları ve İpuçları", shortcut="<F1>", accelerator="F1", handler_attr="show_docx_shortcuts_info", toolbar_ids=("help_btn",), order=10),

        # --- Sağ Tık: Belge Alanı ---
        MenuItemSpec("docx.ctx.doc.copy", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Seçili Metni Kopyala", linked_item_id="docx.edit.copy", handler_attr="copy_selected_text", order=10),
        MenuItemSpec("docx.ctx.doc.copy_all", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tüm Metni Kopyala", linked_item_id="docx.edit.copy_all", command_factory=lambda w, _c: (lambda: w._copy_full_text_to_clipboard("Belge metni panoya kopyalandı.")), order=20),
        MenuItemSpec("docx.ctx.doc.search_sel", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Seçili Metni Belgede Ara", linked_item_id="docx.edit.find", handler_attr="search_selected_text", order=30),
        MenuItemSpec("docx.ctx.doc.sep1", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", kind="separator", order=35),
        MenuItemSpec("docx.ctx.doc.table_select", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tablo → Tüm Metnini Seç", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')} → Tüm Metnini Seç", visible_when=_has_extra_not_none("table_index"), command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.select_table_in_document(i)), order=40),
        MenuItemSpec("docx.ctx.doc.table_tsv", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tablo → Excel'e Kopyala (TSV)", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')} → Excel'e Kopyala (TSV)", visible_when=_has_extra_not_none("table_index"), command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_tsv(i)), order=41),
        MenuItemSpec("docx.ctx.doc.table_md", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tablo → Markdown Kopyala", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')} → Markdown Kopyala", visible_when=_has_extra_not_none("table_index"), command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_markdown(i)), order=42),
        MenuItemSpec("docx.ctx.doc.table_csv", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tablo → CSV Dışa Aktar...", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')} → CSV Dışa Aktar...", visible_when=_has_extra_not_none("table_index"), command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.export_table_as_csv(i)), order=43),
        MenuItemSpec("docx.ctx.doc.media_open", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tam Boyutta Aç", visible_when=_has_extra("media_path"), command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.open_image_lightbox(p)), order=50),
        MenuItemSpec("docx.ctx.doc.media_save", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Görseli Farklı Kaydet...", visible_when=_has_extra("media_path"), command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.save_media_item_as(p)), order=51),
        MenuItemSpec("docx.ctx.doc.media_copy", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Görseli Panoya Kopyala", visible_when=_has_extra("media_path"), command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.copy_media_item_to_clipboard(p)), order=52),
        MenuItemSpec("docx.ctx.doc.extract_media", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tüm Gömülü Görselleri Klasöre Çıkar...", linked_item_id="docx.tools.extract_media", visible_when=_has_previewable_media, handler_attr="extract_all_embedded_media", order=55),
        MenuItemSpec("docx.ctx.doc.link_open", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Bağlantıyı Aç", visible_when=_has_extra("link_url"), command_factory=lambda w, c: (lambda u=c.extra["link_url"]: w._on_hyperlink_clicked(u)), order=60),
        MenuItemSpec("docx.ctx.doc.link_copy", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Bağlantı Adresini Kopyala", visible_when=_has_extra("link_url"), command_factory=lambda w, c: (lambda u=c.extra["link_url"]: w._copy_hyperlink_url(u)), order=61),
        MenuItemSpec("docx.ctx.doc.copy_rich", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Biçimli Kopyala (Ctrl + Shift + C)", linked_item_id="docx.edit.copy_rich", handler_attr="copy_rich_html", order=70),
        MenuItemSpec("docx.ctx.doc.export_html", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="HTML Olarak Dışa Aktar...", linked_item_id="docx.export.html", handler_attr="export_document_as_html", order=71),
        MenuItemSpec("docx.ctx.doc.export_md", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Markdown (.md) Olarak Dışa Aktar...", linked_item_id="docx.export.markdown", handler_attr="export_document_as_markdown", order=72),
        MenuItemSpec("docx.ctx.doc.export_pdf", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="PDF Olarak Dışa Aktar (.pdf)...", linked_item_id="docx.export.pdf", handler_attr="export_document_as_pdf", order=73),
        MenuItemSpec("docx.ctx.doc.print", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yazdır... (Ctrl + P)", linked_item_id="docx.file.print", handler_attr="print_document", order=74),
        MenuItemSpec("docx.ctx.doc.inspector", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Belge Özellikleri ve Denetçi...", linked_item_id="docx.tools.inspector", handler_attr="open_docx_inspector", order=75),
        MenuItemSpec("docx.ctx.doc.versions", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yedek Sürümler & Karşılaştır...", linked_item_id="docx.tools.versions", handler_attr="open_version_history_picker", order=76),
        MenuItemSpec("docx.ctx.doc.zoom_in", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yakınlaştır (Ctrl + +)", linked_item_id="docx.view.zoom_in", handler_attr="zoom_in", order=80),
        MenuItemSpec("docx.ctx.doc.zoom_out", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Uzaklaştır (Ctrl + -)", linked_item_id="docx.view.zoom_out", handler_attr="zoom_out", order=81),
        MenuItemSpec("docx.ctx.doc.zoom_reset", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yakınlaştırmayı Sıfırla (%100 • Ctrl + 0)", linked_item_id="docx.view.zoom_reset", handler_attr="reset_zoom", order=82),
        MenuItemSpec("docx.ctx.doc.bookmark", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Yer İmi Ekle / Kaldır (Ctrl + B)", linked_item_id="docx.go.bookmark_toggle", handler_attr="toggle_bookmark_at_current_line", order=83),
        MenuItemSpec("docx.ctx.doc.quick_jump", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Hızlı Atla... (Ctrl + G)", linked_item_id="docx.go.quick_jump", handler_attr="open_quick_jump_palette", order=84),
        MenuItemSpec("docx.ctx.doc.sep2", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", kind="separator", order=90),
        MenuItemSpec("docx.ctx.doc.open_folder", "docx_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Bulunduğu Klasörü Aç", linked_item_id="docx.file.open_folder", handler_attr="open_containing_folder", order=95),

        # --- Sağ Tık: Tablo ---
        MenuItemSpec("docx.ctx.table.copy_cells", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Seçili Hücreleri Kopyala", visible_when=_has_extra("has_sel"), handler_attr="copy_selected_text", order=10),
        MenuItemSpec("docx.ctx.table.search_sel", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Seçili Metni Belgede Ara", visible_when=_has_extra("has_sel"), handler_attr="search_selected_text", order=20),
        MenuItemSpec("docx.ctx.table.sep1", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", kind="separator", order=25),
        MenuItemSpec("docx.ctx.table.select_cell", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Bu Hücrenin Tüm Metnini Seç", visible_when=_has_extra("has_cell"), handler_attr="_select_active_grid_cell", order=30),
        MenuItemSpec("docx.ctx.table.sep2", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", kind="separator", order=35),
        MenuItemSpec("docx.ctx.table.tsv", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu Excel'e Kopyala (TSV)", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_tsv(i)), order=40),
        MenuItemSpec("docx.ctx.table.markdown", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu Markdown Olarak Kopyala", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_markdown(i)), order=50),
        MenuItemSpec("docx.ctx.table.csv", "docx_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu CSV Olarak Dışa Aktar...", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.export_table_as_csv(i)), order=60),

        # --- Sağ Tık: Görsel ---
        MenuItemSpec("docx.ctx.media.open", "docx_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Tam Boyutta Aç", command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.open_image_lightbox(p)), order=10),
        MenuItemSpec("docx.ctx.media.save", "docx_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Görseli Farklı Kaydet...", command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.save_media_item_as(p)), order=20),
        MenuItemSpec("docx.ctx.media.copy", "docx_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Görseli Panoya Kopyala", command_factory=lambda w, c: (lambda p=c.extra["media_path"]: w.copy_media_item_to_clipboard(p)), order=30),
        MenuItemSpec("docx.ctx.media.sep1", "docx_viewer", "context", "Görsel", context_menu_id="media_ctx", kind="separator", order=35),
        MenuItemSpec("docx.ctx.media.extract_all", "docx_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Tüm Gömülü Görselleri Klasöre Çıkar...", linked_item_id="docx.tools.extract_media", handler_attr="extract_all_embedded_media", order=40),

        # --- Hızlı Dışa Aktar Menüsü ---
        MenuItemSpec("docx.ctx.export.copy_rich", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", label="Biçimli Kopyala (Ctrl + Shift + C)", linked_item_id="docx.edit.copy_rich", handler_attr="copy_rich_html", order=10),
        MenuItemSpec("docx.ctx.export.sep1", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", kind="separator", order=15),
        MenuItemSpec("docx.ctx.export.html", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", label="HTML Olarak Dışa Aktar...", linked_item_id="docx.export.html", handler_attr="export_document_as_html", order=20),
        MenuItemSpec("docx.ctx.export.markdown", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", label="Markdown (.md) Olarak Dışa Aktar...", linked_item_id="docx.export.markdown", handler_attr="export_document_as_markdown", order=30),
        MenuItemSpec("docx.ctx.export.pdf", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", label="PDF Olarak Dışa Aktar (.pdf)...", linked_item_id="docx.export.pdf", handler_attr="export_document_as_pdf", order=32),
        MenuItemSpec("docx.ctx.export.sep2", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", kind="separator", order=35),
        MenuItemSpec("docx.ctx.export.print", "docx_viewer", "context", "Hızlı Dışa Aktar", context_menu_id="export_ctx", label="Yazdır... (Ctrl + P)", linked_item_id="docx.file.print", handler_attr="print_document", order=40),
    ]

    cat.register_items(items, replace=True)
    return cat


def register_udf_viewer_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """UDF (.udf) okuyucu üst menü ve bağlam menülerini kataloğa kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="udf_viewer",
            title="UDF Okuyucu",
            has_menubar=True,
            order=6,
            description="Salt-okunur UDF (.udf) belge okuyucu.",
            context_menu_titles={
                "doc_ctx": "Belge Alanı Sağ Tık",
                "table_ctx": "Tablo Sağ Tık",
                "media_ctx": "Görsel Sağ Tık",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("udf.file.reload", "udf_viewer", "menubar", "Dosya", label="Diskten Yenile", shortcut="<F5>", accelerator="F5", handler_attr="reload_document_from_disk", toolbar_ids=("reload_btn",), order=10),
        MenuItemSpec("udf.file.open_folder", "udf_viewer", "menubar", "Dosya", label="Bulunduğu Klasörü Aç", handler_attr="open_containing_folder", toolbar_ids=("folder_btn",), order=20),
        MenuItemSpec("udf.file.open_external", "udf_viewer", "menubar", "Dosya", label="Varsayılan Uygulamayla Aç", handler_attr="_open_in_external_app", toolbar_ids=("external_btn",), order=30),
        MenuItemSpec("udf.file.print", "udf_viewer", "menubar", "Dosya", label="Yazdır / PDF Olarak Kaydet...", shortcut="<Control-p>", accelerator="Ctrl+P", handler_attr="print_document", order=50),
        MenuItemSpec("udf.file.sep1", "udf_viewer", "menubar", "Dosya", kind="separator", order=55),
        MenuItemSpec("udf.file.close", "udf_viewer", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="destroy", order=60),

        # --- Düzen ---
        MenuItemSpec("udf.edit.copy", "udf_viewer", "menubar", "Düzen", label="Seçili Metni Kopyala", accelerator="Ctrl+C", handler_attr="copy_selected_text", order=10),
        MenuItemSpec("udf.edit.copy_rich", "udf_viewer", "menubar", "Düzen", label="Biçimli Kopyala (Word / Outlook)", shortcut="<Control-Shift-C>", accelerator="Ctrl+Shift+C", handler_attr="copy_rich_html", order=20),
        MenuItemSpec("udf.edit.copy_all", "udf_viewer", "menubar", "Düzen", label="Tüm Metni Kopyala", command_factory=lambda w, _c: (lambda: w._copy_full_text_to_clipboard("UDF belge metni panoya kopyalandı.")), toolbar_ids=("copy_btn",), order=30),
        MenuItemSpec("udf.edit.copy_legal", "udf_viewer", "menubar", "Düzen", label="Hukuki Künyeyi Kopyala", handler_attr="copy_legal_summary", order=40),
        MenuItemSpec("udf.edit.copy_redacted", "udf_viewer", "menubar", "Düzen", label="Maskeli Metni Panoya Kopyala (KVKK)", handler_attr="copy_redacted_text", order=50),
        MenuItemSpec("udf.edit.select_all", "udf_viewer", "menubar", "Düzen", label="Tümünü Seç", shortcut="<Control-a>", accelerator="Ctrl+A", handler_attr="_select_all_text", order=60),
        MenuItemSpec("udf.edit.sep1", "udf_viewer", "menubar", "Düzen", kind="separator", order=65),
        MenuItemSpec("udf.edit.find", "udf_viewer", "menubar", "Düzen", label="Belgede Bul...", shortcut="<Control-f>", accelerator="Ctrl+F", handler_attr="_focus_search", order=70),
        MenuItemSpec("udf.edit.find_next", "udf_viewer", "menubar", "Düzen", label="Sonraki Eşleşme", shortcut="<F3>", accelerator="F3", handler_attr="find_next", toolbar_ids=("find_next_btn",), order=80),
        MenuItemSpec("udf.edit.find_prev", "udf_viewer", "menubar", "Düzen", label="Önceki Eşleşme", shortcut="<Shift-F3>", accelerator="Shift+F3", handler_attr="find_prev", toolbar_ids=("find_prev_btn",), order=90),
        MenuItemSpec("udf.edit.sep2", "udf_viewer", "menubar", "Düzen", kind="separator", order=95),
        MenuItemSpec("udf.edit.quick_jump", "udf_viewer", "menubar", "Düzen", label="Hızlı Atla...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="open_quick_jump_palette", order=100),
        MenuItemSpec("udf.edit.bookmark_toggle", "udf_viewer", "menubar", "Düzen", label="Yer İmi Ekle / Kaldır", shortcut="<Control-b>", accelerator="Ctrl+B", handler_attr="toggle_bookmark_at_cursor", order=110),
        MenuItemSpec("udf.edit.bookmark_next", "udf_viewer", "menubar", "Düzen", label="Sonraki Yer İmi", shortcut="<F2>", accelerator="F2", handler_attr="jump_next_bookmark", order=120),
        MenuItemSpec("udf.edit.bookmark_prev", "udf_viewer", "menubar", "Düzen", label="Önceki Yer İmi", shortcut="<Shift-F2>", accelerator="Shift+F2", handler_attr="jump_prev_bookmark", order=130),

        # --- Görünüm ---
        MenuItemSpec("udf.view.toc", "udf_viewer", "menubar", "Görünüm", label="Gezinme Panelini Aç / Gizle", shortcut="<Control-Shift-O>", accelerator="Ctrl+Shift+O", handler_attr="_toggle_toc_sidebar", toolbar_ids=("toc_btn",), order=10),
        MenuItemSpec("udf.view.search_drawer", "udf_viewer", "menubar", "Görünüm", label="Arama Sonuç Çekmecesi", handler_attr="toggle_search_drawer", toolbar_ids=("_drawer_toggle_btn",), order=20),
        MenuItemSpec("udf.view.focus", "udf_viewer", "menubar", "Görünüm", label="Odak Modu", shortcut="<F10>", accelerator="F10", handler_attr="toggle_focus_mode", order=30),
        MenuItemSpec("udf.view.page_layout", "udf_viewer", "menubar", "Görünüm", label="Sayfa Düzeni (A4 ↔ Akışkan)", handler_attr="toggle_page_layout", toolbar_ids=("layout_btn",), order=40),
        MenuItemSpec("udf.view.redaction", "udf_viewer", "menubar", "Görünüm", label="KVKK Maskeleme / Anonimleştirme...", handler_attr="open_redaction_dialog", toolbar_ids=("_redaction_btn",), order=50),
        MenuItemSpec("udf.view.theme.white", "udf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Beyaz Kağıt", command_factory=lambda w, _c: (lambda: w.set_reading_theme("white")), order=60),
        MenuItemSpec("udf.view.theme.sepia", "udf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Sepya", command_factory=lambda w, _c: (lambda: w.set_reading_theme("sepia")), order=61),
        MenuItemSpec("udf.view.theme.dark", "udf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Gece Modu", command_factory=lambda w, _c: (lambda: w.set_reading_theme("dark")), order=62),
        MenuItemSpec("udf.view.sep1", "udf_viewer", "menubar", "Görünüm", kind="separator", order=65),
        MenuItemSpec("udf.view.zoom_in", "udf_viewer", "menubar", "Görünüm", label="Yakınlaştır", shortcut="<Control-plus>", accelerator="Ctrl++", handler_attr="zoom_in", toolbar_ids=("zoom_in_btn",), order=70),
        MenuItemSpec("udf.view.zoom_out", "udf_viewer", "menubar", "Görünüm", label="Uzaklaştır", shortcut="<Control-minus>", accelerator="Ctrl+-", handler_attr="zoom_out", toolbar_ids=("zoom_out_btn",), order=80),
        MenuItemSpec("udf.view.zoom_reset", "udf_viewer", "menubar", "Görünüm", label="Yakınlaştırmayı Sıfırla (%100)", shortcut="<Control-0>", accelerator="Ctrl+0", handler_attr="reset_zoom", toolbar_ids=("zoom_reset_btn",), order=90),
        MenuItemSpec("udf.view.fullscreen", "udf_viewer", "menubar", "Görünüm", label="Tam Ekran", accelerator="F11", handler_attr="toggle_maximize", order=100),

        # --- Dışa Aktar ---
        MenuItemSpec("udf.export.html", "udf_viewer", "menubar", "Dışa Aktar", label="HTML Olarak Dışa Aktar (.html)...", handler_attr="export_as_html", order=10),
        MenuItemSpec("udf.export.txt", "udf_viewer", "menubar", "Dışa Aktar", label="Düz Metin Olarak Dışa Aktar (.txt)...", handler_attr="export_as_txt", order=20),
        MenuItemSpec("udf.export.markdown", "udf_viewer", "menubar", "Dışa Aktar", label="Markdown Olarak Dışa Aktar (.md)...", handler_attr="export_as_markdown", order=30),
        MenuItemSpec("udf.export.docx", "udf_viewer", "menubar", "Dışa Aktar", label="Word Belgesi Olarak Dışa Aktar (.docx)...", handler_attr="export_as_docx", order=40),
        MenuItemSpec("udf.export.pdf", "udf_viewer", "menubar", "Dışa Aktar", label="Doğrudan PDF Olarak Kaydet (.pdf)...", handler_attr="export_as_pdf", order=50),
        MenuItemSpec("udf.export.sep1", "udf_viewer", "menubar", "Dışa Aktar", kind="separator", order=55),
        MenuItemSpec("udf.export.redacted_html", "udf_viewer", "menubar", "Dışa Aktar", label="Maskeli HTML Olarak Dışa Aktar (.html)...", handler_attr="export_redacted_html", order=60),
        MenuItemSpec("udf.export.redacted_txt", "udf_viewer", "menubar", "Dışa Aktar", label="Maskeli TXT Olarak Dışa Aktar (.txt)...", handler_attr="export_redacted_txt", order=70),
        MenuItemSpec("udf.export.redacted_pdf", "udf_viewer", "menubar", "Dışa Aktar", label="Maskeli PDF Olarak Dışa Aktar (.pdf)...", handler_attr="export_redacted_pdf", order=80),
        MenuItemSpec("udf.export.sep2", "udf_viewer", "menubar", "Dışa Aktar", kind="separator", order=85),
        MenuItemSpec("udf.export.extract_images", "udf_viewer", "menubar", "Dışa Aktar", label="Tüm Gömülü Görselleri Klasöre Çıkar...", handler_attr="extract_all_embedded_images", order=90),
        MenuItemSpec("udf.export.sep3", "udf_viewer", "menubar", "Dışa Aktar", kind="separator", order=95),
        MenuItemSpec("udf.export.print", "udf_viewer", "menubar", "Dışa Aktar", label="Yazdır / PDF Çıktısı (Tarayıcı)...", accelerator="Ctrl+P", linked_item_id="udf.file.print", handler_attr="print_document", order=100),
        MenuItemSpec("udf.export.sep4", "udf_viewer", "menubar", "Dışa Aktar", kind="separator", order=105),
        MenuItemSpec("udf.export.table1_tsv", "udf_viewer", "menubar", "Dışa Aktar", label="Tablo 1'i Excel'e Kopyala (TSV)", command_factory=lambda w, _c: (lambda: w.copy_table_as_tsv(1)), order=110),
        MenuItemSpec("udf.export.table1_md", "udf_viewer", "menubar", "Dışa Aktar", label="Tablo 1'i Markdown Olarak Kopyala", command_factory=lambda w, _c: (lambda: w.copy_table_as_markdown(1)), order=120),
        MenuItemSpec("udf.export.table1_csv", "udf_viewer", "menubar", "Dışa Aktar", label="Tablo 1'i CSV Olarak Kaydet...", command_factory=lambda w, _c: (lambda: w.export_table_as_csv(1)), order=130),

        # --- Araçlar ---
        MenuItemSpec("udf.tools.versions", "udf_viewer", "menubar", "Araçlar", label="Önceki Yedek Sürümle Karşılaştır...", handler_attr="open_version_history_picker", toolbar_ids=("_version_badge_btn",), order=10),
        MenuItemSpec("udf.tools.compare_disk", "udf_viewer", "menubar", "Araçlar", label="Diskten Başka .udf / .docx ile Karşılaştır...", handler_attr="compare_with_disk_file", order=20),
        MenuItemSpec("udf.tools.sep1", "udf_viewer", "menubar", "Araçlar", kind="separator", order=25),
        MenuItemSpec("udf.tools.redaction", "udf_viewer", "menubar", "Araçlar", label="KVKK Maskeleme / Anonimleştirme...", linked_item_id="udf.view.redaction", handler_attr="open_redaction_dialog", order=30),

        # --- Yardım ---
        MenuItemSpec("udf.help.signature", "udf_viewer", "menubar", "Yardım", label="Elektronik İmza ve Sertifika Detayları...", handler_attr="show_signature_details", toolbar_ids=("sign_badge",), order=10),
        MenuItemSpec("udf.help.inspector", "udf_viewer", "menubar", "Yardım", label="Teknik Denetçi ve Belge Özellikleri...", handler_attr="open_technical_inspector", toolbar_ids=("info_btn",), order=20),
        MenuItemSpec("udf.help.shortcuts", "udf_viewer", "menubar", "Yardım", label="Klavye Kısayolları", shortcut="<F1>", accelerator="F1", handler_attr="show_shortcuts_info", order=30),

        # --- Sağ Tık: Belge Alanı ---
        MenuItemSpec("udf.ctx.doc.copy", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Seçili Metni Kopyala", linked_item_id="udf.edit.copy", handler_attr="copy_selected_text", order=10),
        MenuItemSpec("udf.ctx.doc.copy_all", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Tüm Metni Kopyala", linked_item_id="udf.edit.copy_all", command_factory=lambda w, _c: (lambda: w._copy_full_text_to_clipboard("UDF belge metni panoya kopyalandı.")), order=20),
        MenuItemSpec("udf.ctx.doc.search_sel", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Seçili Metni Belgede Ara", linked_item_id="udf.edit.find", handler_attr="search_selected_text", order=30),
        MenuItemSpec("udf.ctx.doc.sep1", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", kind="separator", order=35),
        MenuItemSpec("udf.ctx.doc.copy_rich", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Biçimli Kopyala (Ctrl+Shift+C)", linked_item_id="udf.edit.copy_rich", handler_attr="copy_rich_html", order=40),
        MenuItemSpec("udf.ctx.doc.inspector", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Belge Özellikleri...", linked_item_id="udf.help.inspector", handler_attr="show_document_info", order=50),
        MenuItemSpec("udf.ctx.doc.sep2", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", kind="separator", order=55),
        MenuItemSpec("udf.ctx.doc.open_folder", "udf_viewer", "context", "Belge Alanı", context_menu_id="doc_ctx", label="Bulunduğu Klasörü Aç", linked_item_id="udf.file.open_folder", handler_attr="open_containing_folder", order=60),

        # --- Sağ Tık: Tablo ---
        MenuItemSpec("udf.ctx.table.copy_sel", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Seçili Metni Kopyala", linked_item_id="udf.edit.copy", visible_when=_has_extra("has_sel"), handler_attr="copy_selected_text", order=5),
        MenuItemSpec("udf.ctx.table.sep0", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", kind="separator", visible_when=_has_extra("has_sel"), order=8),
        MenuItemSpec("udf.ctx.table.tsv", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu Excel'e Kopyala (TSV)", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')}'i Excel'e Kopyala (TSV)", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_tsv(i)), order=10),
        MenuItemSpec("udf.ctx.table.markdown", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu Markdown Olarak Kopyala", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')}'i Markdown Olarak Kopyala", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.copy_table_as_markdown(i)), order=20),
        MenuItemSpec("udf.ctx.table.sep1", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", kind="separator", order=25),
        MenuItemSpec("udf.ctx.table.csv", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu CSV Olarak Kaydet...", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')}'i CSV Olarak Kaydet...", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.export_table_as_csv(i)), order=30),
        MenuItemSpec("udf.ctx.table.md_file", "udf_viewer", "context", "Tablo", context_menu_id="table_ctx", label="Tabloyu Markdown (.md) Kaydet...", label_fn=lambda _w, c: f"Tablo {c.extra.get('table_index')}'i Markdown (.md) Kaydet...", command_factory=lambda w, c: (lambda i=int(c.extra["table_index"]): w.export_table_as_markdown_file(i)), order=40),

        # --- Sağ Tık: Görsel ---
        MenuItemSpec("udf.ctx.media.lightbox", "udf_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Büyüt (Lightbox)", command_factory=lambda w, c: (lambda img=c.extra["uimg"]: w.open_image_lightbox(img)), order=10),
        MenuItemSpec("udf.ctx.media.copy_dib", "udf_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Görseli Panoya Kopyala (CF_DIB)", command_factory=lambda w, c: (lambda img=c.extra["uimg"]: w._copy_udf_image_to_clipboard(img)), order=20),
        MenuItemSpec("udf.ctx.media.save_as", "udf_viewer", "context", "Görsel", context_menu_id="media_ctx", label="Görseli Farklı Kaydet...", command_factory=lambda w, c: (lambda img=c.extra["uimg"]: w._save_single_image(img)), order=30),
    ]

    cat.register_items(items, replace=True)
    return cat


def register_pdf_viewer_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """PDF okuyucu üst menü ve bağlam menülerini kataloğa kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="pdf_viewer",
            title="PDF Okuyucu",
            has_menubar=True,
            order=7,
            description="Salt-okunur PDF belge okuyucu.",
            context_menu_titles={
                "canvas_ctx": "Sayfa Alanı Sağ Tık",
                "snap_ctx": "Bölge Yakalama Menüsü",
                "thumb_ctx": "Küçük Resim Sağ Tık",
                "asset_ctx": "Görsel Ekler Sağ Tık",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Dosya ---
        MenuItemSpec("pdf.file.reload", "pdf_viewer", "menubar", "Dosya", label="Diskten Yenile", shortcut="<F5>", accelerator="F5", handler_attr="reload_document_from_disk", toolbar_ids=("reload_btn",), order=10),
        MenuItemSpec("pdf.file.open_folder", "pdf_viewer", "menubar", "Dosya", label="Bulunduğu Klasörü Aç", handler_attr="open_containing_folder", toolbar_ids=("folder_btn",), order=20),
        MenuItemSpec("pdf.file.open_external", "pdf_viewer", "menubar", "Dosya", label="Varsayılan Uygulamayla Aç", handler_attr="_open_in_external_app", toolbar_ids=("external_btn",), order=30),
        MenuItemSpec("pdf.file.print", "pdf_viewer", "menubar", "Dosya", label="Yazdır...", shortcut="<Control-p>", accelerator="Ctrl+P", handler_attr="print_document", order=40),
        MenuItemSpec("pdf.file.sep1", "pdf_viewer", "menubar", "Dosya", kind="separator", order=45),
        MenuItemSpec("pdf.file.close", "pdf_viewer", "menubar", "Dosya", label="Kapat", shortcut="<Control-w>", accelerator="Ctrl+W", handler_attr="destroy", order=50),

        # --- Düzen ---
        MenuItemSpec("pdf.edit.copy_sel", "pdf_viewer", "menubar", "Düzen", label="Seçili Metni Kopyala", accelerator="Ctrl+C", handler_attr="copy_selected_pdf_text", order=10),
        MenuItemSpec("pdf.edit.copy_page", "pdf_viewer", "menubar", "Düzen", label="Aktif Sayfanın Metnini Kopyala", handler_attr="copy_current_page_text", order=20),
        MenuItemSpec("pdf.edit.clear_sel", "pdf_viewer", "menubar", "Düzen", label="Seçimi Temizle", accelerator="Esc", handler_attr="clear_text_selection", order=30),
        MenuItemSpec("pdf.edit.sep1", "pdf_viewer", "menubar", "Düzen", kind="separator", order=35),
        MenuItemSpec("pdf.edit.tool_select", "pdf_viewer", "menubar", "Düzen", label="Metin Seçim Aracı", command_factory=lambda w, _c: (lambda: w.set_tool_mode("select")), toolbar_ids=("tool_select_btn",), order=40),
        MenuItemSpec("pdf.edit.tool_pan", "pdf_viewer", "menubar", "Düzen", label="El / Kaydırma Aracı", accelerator="Space", command_factory=lambda w, _c: (lambda: w.set_tool_mode("pan")), toolbar_ids=("tool_pan_btn",), order=50),
        MenuItemSpec("pdf.edit.tool_snapshot", "pdf_viewer", "menubar", "Düzen", label="Bölge Yakalama (Snapshot)", command_factory=lambda w, _c: (lambda: w.set_tool_mode("snapshot")), toolbar_ids=("tool_snap_btn",), order=60),
        MenuItemSpec("pdf.edit.save_snapshot", "pdf_viewer", "menubar", "Düzen", label="Son Yakalanan Bölgeyi PNG Kaydet...", handler_attr="save_last_snapshot_png", order=70),
        MenuItemSpec("pdf.edit.sep2", "pdf_viewer", "menubar", "Düzen", kind="separator", order=75),
        MenuItemSpec("pdf.edit.find", "pdf_viewer", "menubar", "Düzen", label="Belgede Ara...", shortcut="<Control-f>", accelerator="Ctrl+F", command_factory=lambda w, _c: (lambda: w.toggle_find_bar(show=True, prefill_selection=True)), order=80),
        MenuItemSpec("pdf.edit.find_next", "pdf_viewer", "menubar", "Düzen", label="Sonraki Eşleşme", shortcut="<F3>", accelerator="F3", handler_attr="find_next", toolbar_ids=("search_next_btn",), order=90),
        MenuItemSpec("pdf.edit.find_prev", "pdf_viewer", "menubar", "Düzen", label="Önceki Eşleşme", shortcut="<Shift-F3>", accelerator="Shift+F3", handler_attr="find_prev", toolbar_ids=("search_prev_btn",), order=100),
        MenuItemSpec("pdf.edit.search_drawer", "pdf_viewer", "menubar", "Düzen", label="Sonuç Çekmecesi", handler_attr="toggle_search_drawer", toolbar_ids=("search_drawer_btn",), order=110),

        # --- Görünüm ---
        MenuItemSpec("pdf.view.layout.continuous", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Sayfa Düzeni",), label="Sürekli Dikey Akış", command_factory=lambda w, _c: (lambda: w.set_layout_mode("continuous")), order=10),
        MenuItemSpec("pdf.view.layout.single", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Sayfa Düzeni",), label="Tek Sayfa", command_factory=lambda w, _c: (lambda: w.set_layout_mode("single")), order=11),
        MenuItemSpec("pdf.view.layout.two_page", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Sayfa Düzeni",), label="Çift Sayfa / Kitap Görünümü", command_factory=lambda w, _c: (lambda: w.set_layout_mode("two_page")), order=12),
        MenuItemSpec("pdf.view.layout.sep", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Sayfa Düzeni",), kind="separator", order=13),
        MenuItemSpec("pdf.view.cover_single", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Sayfa Düzeni",), label="Kapak Sayfasını Tek Göster", kind="checkbutton", var_attr="_cover_single_var", handler_attr="toggle_cover_single", toolbar_ids=("cover_btn",), order=14),
        MenuItemSpec("pdf.view.sep1", "pdf_viewer", "menubar", "Görünüm", kind="separator", order=15),
        MenuItemSpec("pdf.view.fit_width", "pdf_viewer", "menubar", "Görünüm", label="Genişliğe Sığdır", handler_attr="fit_to_width", toolbar_ids=("fit_width_btn",), order=20),
        MenuItemSpec("pdf.view.fit_page", "pdf_viewer", "menubar", "Görünüm", label="Sayfaya Sığdır", handler_attr="fit_to_page", toolbar_ids=("fit_page_btn",), order=30),
        MenuItemSpec("pdf.view.zoom_reset", "pdf_viewer", "menubar", "Görünüm", label="Gerçek Boyut (%100)", shortcut="<Control-0>", accelerator="Ctrl+0", handler_attr="reset_zoom", toolbar_ids=("zoom_reset_btn",), order=40),
        MenuItemSpec("pdf.view.zoom_in", "pdf_viewer", "menubar", "Görünüm", label="Yakınlaştır", shortcut="<Control-plus>", accelerator="Ctrl++", handler_attr="zoom_in", toolbar_ids=("zoom_in_btn",), order=50),
        MenuItemSpec("pdf.view.zoom_out", "pdf_viewer", "menubar", "Görünüm", label="Uzaklaştır", shortcut="<Control-minus>", accelerator="Ctrl+-", handler_attr="zoom_out", toolbar_ids=("zoom_out_btn",), order=60),
        MenuItemSpec("pdf.view.sep2", "pdf_viewer", "menubar", "Görünüm", kind="separator", order=65),
        MenuItemSpec("pdf.view.rot_doc_right", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), label="Tüm Belgeyi 90° Sağa Döndür", shortcut="<Control-r>", accelerator="Ctrl+R", command_factory=lambda w, _c: (lambda: w.rotate_document(90)), toolbar_ids=("rot_right_btn",), order=70),
        MenuItemSpec("pdf.view.rot_doc_left", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), label="Tüm Belgeyi 90° Sola Döndür", shortcut="<Control-Shift-R>", accelerator="Ctrl+Shift+R", command_factory=lambda w, _c: (lambda: w.rotate_document(-90)), toolbar_ids=("rot_left_btn",), order=71),
        MenuItemSpec("pdf.view.rot_sep1", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), kind="separator", order=72),
        MenuItemSpec("pdf.view.rot_page_right", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), label="Aktif Sayfayı 90° Sağa Döndür", command_factory=lambda w, _c: (lambda: w.rotate_current_page(90)), order=73),
        MenuItemSpec("pdf.view.rot_page_left", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), label="Aktif Sayfayı 90° Sola Döndür", command_factory=lambda w, _c: (lambda: w.rotate_current_page(-90)), order=74),
        MenuItemSpec("pdf.view.rot_sep2", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), kind="separator", order=75),
        MenuItemSpec("pdf.view.rot_reset", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Döndür",), label="Döndürmeyi Sıfırla", handler_attr="reset_rotation", order=76),
        MenuItemSpec("pdf.view.theme.white", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Beyaz Kağıt", command_factory=lambda w, _c: (lambda: w.set_reading_theme("white")), order=80),
        MenuItemSpec("pdf.view.theme.sepia", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Sepya", command_factory=lambda w, _c: (lambda: w.set_reading_theme("sepia")), order=81),
        MenuItemSpec("pdf.view.theme.dark", "pdf_viewer", "menubar", "Görünüm", submenu_path=("Okuma Teması",), label="Gece Modu", command_factory=lambda w, _c: (lambda: w.set_reading_theme("dark")), order=82),
        MenuItemSpec("pdf.view.sep3", "pdf_viewer", "menubar", "Görünüm", kind="separator", order=85),
        MenuItemSpec("pdf.view.sidebar", "pdf_viewer", "menubar", "Görünüm", label="Sol Gezinme Paneli", handler_attr="toggle_sidebar", toolbar_ids=("sidebar_btn",), order=90),
        MenuItemSpec("pdf.view.focus", "pdf_viewer", "menubar", "Görünüm", label="Odak Modu", shortcut="<F10>", accelerator="F10", handler_attr="toggle_focus_mode", order=100),
        MenuItemSpec("pdf.view.fullscreen", "pdf_viewer", "menubar", "Görünüm", label="Tam Ekran", accelerator="F11", handler_attr="toggle_maximize", order=110),

        # --- Git ---
        MenuItemSpec("pdf.go.quick_jump", "pdf_viewer", "menubar", "Git", label="Hızlı Atla...", shortcut="<Control-g>", accelerator="Ctrl+G", handler_attr="open_quick_jump_palette", order=10),
        MenuItemSpec("pdf.go.sep1", "pdf_viewer", "menubar", "Git", kind="separator", order=15),
        MenuItemSpec("pdf.go.first_page", "pdf_viewer", "menubar", "Git", label="İlk Sayfa", shortcut="<Home>", accelerator="Home", command_factory=lambda w, _c: (lambda: w.go_to_page(1)), order=20),
        MenuItemSpec("pdf.go.prev_page", "pdf_viewer", "menubar", "Git", label="Önceki Sayfa", accelerator="← / PgUp", handler_attr="prev_page", toolbar_ids=("prev_page_btn",), order=30),
        MenuItemSpec("pdf.go.next_page", "pdf_viewer", "menubar", "Git", label="Sonraki Sayfa", accelerator="→ / PgDn", handler_attr="next_page", toolbar_ids=("next_page_btn",), order=40),
        MenuItemSpec("pdf.go.last_page", "pdf_viewer", "menubar", "Git", label="Son Sayfa", shortcut="<End>", accelerator="End", command_factory=lambda w, _c: (lambda: w.go_to_page(w._page_count)), order=50),
        MenuItemSpec("pdf.go.sep2", "pdf_viewer", "menubar", "Git", kind="separator", order=55),
        MenuItemSpec("pdf.go.bookmark_toggle", "pdf_viewer", "menubar", "Git", label="Yer İmi Ekle / Kaldır", shortcut="<Control-b>", accelerator="Ctrl+B", handler_attr="toggle_bookmark_current_page", order=60),
        MenuItemSpec("pdf.go.bookmark_next", "pdf_viewer", "menubar", "Git", label="Sonraki Yer İmi", shortcut="<F2>", accelerator="F2", handler_attr="jump_next_bookmark", order=70),
        MenuItemSpec("pdf.go.bookmark_prev", "pdf_viewer", "menubar", "Git", label="Önceki Yer İmi", shortcut="<Shift-F2>", accelerator="Shift+F2", handler_attr="jump_prev_bookmark", order=80),
        MenuItemSpec("pdf.go.sep3", "pdf_viewer", "menubar", "Git", kind="separator", order=85),
        MenuItemSpec("pdf.go.nav_back", "pdf_viewer", "menubar", "Git", label="Gezinti Geçmişinde Geri", accelerator="Alt+←", handler_attr="navigate_back", toolbar_ids=("nav_back_btn",), order=90),
        MenuItemSpec("pdf.go.nav_forward", "pdf_viewer", "menubar", "Git", label="Gezinti Geçmişinde İleri", accelerator="Alt+→", handler_attr="navigate_forward", toolbar_ids=("nav_fwd_btn",), order=100),

        # --- Araçlar ---
        MenuItemSpec("pdf.tools.tool_select", "pdf_viewer", "menubar", "Araçlar", label="Metin Seçim Aracı", linked_item_id="pdf.edit.tool_select", command_factory=lambda w, _c: (lambda: w.set_tool_mode("select")), order=10),
        MenuItemSpec("pdf.tools.tool_pan", "pdf_viewer", "menubar", "Araçlar", label="El / Kaydırma Aracı", accelerator="Space", linked_item_id="pdf.edit.tool_pan", command_factory=lambda w, _c: (lambda: w.set_tool_mode("pan")), order=20),
        MenuItemSpec("pdf.tools.tool_snapshot", "pdf_viewer", "menubar", "Araçlar", label="Bölge Yakalama (Snapshot)", linked_item_id="pdf.edit.tool_snapshot", command_factory=lambda w, _c: (lambda: w.set_tool_mode("snapshot")), order=30),
        MenuItemSpec("pdf.tools.sep1", "pdf_viewer", "menubar", "Araçlar", kind="separator", order=35),
        MenuItemSpec("pdf.tools.tab_pages", "pdf_viewer", "menubar", "Araçlar", label="Sayfalar Sekmesi", command_factory=lambda w, _c: (lambda: w.select_sidebar_tab("pages")), order=40),
        MenuItemSpec("pdf.tools.tab_toc", "pdf_viewer", "menubar", "Araçlar", label="İçindekiler Sekmesi", command_factory=lambda w, _c: (lambda: w.select_sidebar_tab("toc")), order=41),
        MenuItemSpec("pdf.tools.tab_notes", "pdf_viewer", "menubar", "Araçlar", label="Notlar Sekmesi", command_factory=lambda w, _c: (lambda: w.select_sidebar_tab("notes")), order=42),
        MenuItemSpec("pdf.tools.tab_assets", "pdf_viewer", "menubar", "Araçlar", label="Ekler Sekmesi", command_factory=lambda w, _c: (lambda: w.select_sidebar_tab("assets")), order=43),
        MenuItemSpec("pdf.tools.tab_legal", "pdf_viewer", "menubar", "Araçlar", label="Künye Sekmesi (Hukuki)", command_factory=lambda w, _c: (lambda: w.select_sidebar_tab("legal")), order=44),
        MenuItemSpec("pdf.tools.copy_legal", "pdf_viewer", "menubar", "Araçlar", label="Hukuki Künyeyi Kopyala", handler_attr="copy_pdf_legal_summary", order=45),
        MenuItemSpec("pdf.tools.sep2", "pdf_viewer", "menubar", "Araçlar", kind="separator", order=50),
        MenuItemSpec("pdf.tools.versions", "pdf_viewer", "menubar", "Araçlar", label="Yedek Sürüm Geçmişi / Karşılaştır...", handler_attr="open_version_history_picker", toolbar_ids=("_version_badge_btn",), order=55),
        MenuItemSpec("pdf.tools.compare_disk", "pdf_viewer", "menubar", "Araçlar", label="Diskten PDF / DOCX / UDF ile Karşılaştır...", handler_attr="compare_with_disk_file", order=56),
        MenuItemSpec("pdf.tools.sep3", "pdf_viewer", "menubar", "Araçlar", kind="separator", order=60),
        MenuItemSpec("pdf.tools.extract_tables", "pdf_viewer", "menubar", "Araçlar", label="Sayfadaki Tabloları Çıkar (Excel / CSV / MD)...", handler_attr="open_table_extractor_dialog", order=65),
        MenuItemSpec("pdf.tools.split_pages", "pdf_viewer", "menubar", "Araçlar", label="Sayfa Ayır / Aralık Çıkar (Split)...", handler_attr="open_split_pages_dialog", order=66),
        MenuItemSpec("pdf.tools.merge_pdfs", "pdf_viewer", "menubar", "Araçlar", label="PDF Birleştir (Merge)...", handler_attr="open_merge_pdfs_dialog", order=67),
        MenuItemSpec("pdf.tools.kvkk_redaction", "pdf_viewer", "menubar", "Araçlar", label="KVKK Maskeleme / Anonimleştirme (True Redaction)...", handler_attr="open_kvkk_redaction_dialog", order=68),
        MenuItemSpec("pdf.tools.sep4", "pdf_viewer", "menubar", "Araçlar", kind="separator", order=70),
        MenuItemSpec("pdf.tools.ocr_page", "pdf_viewer", "menubar", "Araçlar", label="Bu Sayfada OCR Çalıştır (Windows Yerleşik)", handler_attr="run_ocr_current_page", order=75),
        MenuItemSpec("pdf.tools.ocr_snapshot", "pdf_viewer", "menubar", "Araçlar", label="Seçili Bölgede (Snapshot) OCR Çalıştır", handler_attr="run_ocr_on_last_snapshot", order=76),
        MenuItemSpec("pdf.tools.sep5", "pdf_viewer", "menubar", "Araçlar", kind="separator", order=80),
        MenuItemSpec("pdf.tools.inspector", "pdf_viewer", "menubar", "Araçlar", label="Teknik Denetçi ve Belge Özellikleri...", shortcut="<Control-i>", accelerator="Ctrl+I", handler_attr="open_technical_inspector", order=85),

        # --- Dışa Aktar ---
        MenuItemSpec("pdf.export.page_png", "pdf_viewer", "menubar", "Dışa Aktar", label="Aktif Sayfayı PNG Kaydet...", command_factory=lambda w, _c: (lambda: w.export_page_as_png_dialog(w._current_page)), order=10),
        MenuItemSpec("pdf.export.page_pdf", "pdf_viewer", "menubar", "Dışa Aktar", label="Aktif Sayfayı Ayrı PDF Olarak Çıkar...", command_factory=lambda w, _c: (lambda: w.extract_page_as_pdf_dialog(w._current_page)), order=20),
        MenuItemSpec("pdf.export.save_snapshot", "pdf_viewer", "menubar", "Dışa Aktar", label="Son Yakalanan Bölgeyi PNG Kaydet...", linked_item_id="pdf.edit.save_snapshot", handler_attr="save_last_snapshot_png", order=30),
        MenuItemSpec("pdf.export.sep1", "pdf_viewer", "menubar", "Dışa Aktar", kind="separator", order=35),
        MenuItemSpec("pdf.export.extract_images", "pdf_viewer", "menubar", "Dışa Aktar", label="Tüm Belge Görsellerini Çıkar...", handler_attr="extract_all_images_dialog", order=40),
        MenuItemSpec("pdf.export.sep2", "pdf_viewer", "menubar", "Dışa Aktar", kind="separator", order=45),
        MenuItemSpec("pdf.export.high_dpi", "pdf_viewer", "menubar", "Dışa Aktar", label="Yüksek DPI Görsel Kaydet (150/300 DPI PNG/JPEG)...", handler_attr="open_high_dpi_image_export_dialog", order=50),
        MenuItemSpec("pdf.export.txt", "pdf_viewer", "menubar", "Dışa Aktar", label="Düz Metin (.txt) Olarak Kaydet...", handler_attr="export_document_as_txt", order=60),
        MenuItemSpec("pdf.export.markdown", "pdf_viewer", "menubar", "Dışa Aktar", label="Markdown (.md) Olarak Kaydet...", handler_attr="export_document_as_markdown", order=70),

        # --- Yardım ---
        MenuItemSpec("pdf.help.shortcuts", "pdf_viewer", "menubar", "Yardım", label="Klavye Kısayolları", shortcut="<F1>", accelerator="F1", handler_attr="show_shortcuts_info", order=10),

        # --- Sağ Tık: Sayfa Tuvali ---
        MenuItemSpec("pdf.ctx.canvas.link_open", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Bağlantıyı Tarayıcıda Aç", visible_when=_has_extra("uri_val"), command_factory=lambda w, c: (lambda lnk=c.extra["clicked_link"]: w._activate_pdf_link(lnk)), order=10),
        MenuItemSpec("pdf.ctx.canvas.link_copy", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Bağlantı Adresini Kopyala", visible_when=_has_extra("uri_val"), command_factory=lambda w, c: (lambda u=c.extra["uri_val"]: w.copy_link_uri(u)), order=11),
        MenuItemSpec("pdf.ctx.canvas.sep1", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", kind="separator", visible_when=_has_extra("uri_val"), order=15),
        MenuItemSpec("pdf.ctx.canvas.copy_sel", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Seçili Metni Kopyala (Ctrl+C)", linked_item_id="pdf.edit.copy_sel", state_fn=_state_from_extra("has_sel"), handler_attr="copy_selected_pdf_text", order=20),
        MenuItemSpec("pdf.ctx.canvas.copy_page", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Aktif Sayfanın Metnini Kopyala", linked_item_id="pdf.edit.copy_page", handler_attr="copy_current_page_text", order=30),
        MenuItemSpec("pdf.ctx.canvas.sep2", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", kind="separator", order=35),
        MenuItemSpec("pdf.ctx.canvas.tool_select", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Metin Seçim Aracı", linked_item_id="pdf.edit.tool_select", command_factory=lambda w, _c: (lambda: w.set_tool_mode("select")), order=40),
        MenuItemSpec("pdf.ctx.canvas.tool_pan", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="El (Kaydırma) Aracı", linked_item_id="pdf.edit.tool_pan", command_factory=lambda w, _c: (lambda: w.set_tool_mode("pan")), order=41),
        MenuItemSpec("pdf.ctx.canvas.tool_snapshot", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Bölge Yakalama (Snapshot)", linked_item_id="pdf.edit.tool_snapshot", command_factory=lambda w, _c: (lambda: w.set_tool_mode("snapshot")), order=42),
        MenuItemSpec("pdf.ctx.canvas.save_snapshot", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Son Yakalanan Bölgeyi PNG Kaydet...", linked_item_id="pdf.edit.save_snapshot", state_fn=_state_from_extra("has_snap"), handler_attr="save_last_snapshot_png", order=43),
        MenuItemSpec("pdf.ctx.canvas.sep3", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", kind="separator", order=45),
        MenuItemSpec("pdf.ctx.canvas.rot_right", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Aktif Sayfayı 90° Sağa Döndür", linked_item_id="pdf.view.rot_page_right", command_factory=lambda w, _c: (lambda: w.rotate_current_page(90)), order=50),
        MenuItemSpec("pdf.ctx.canvas.rot_left", "pdf_viewer", "context", "Sayfa Alanı", context_menu_id="canvas_ctx", label="Aktif Sayfayı 90° Sola Döndür", linked_item_id="pdf.view.rot_page_left", command_factory=lambda w, _c: (lambda: w.rotate_current_page(-90)), order=51),

        # --- Bölge Yakalama Menüsü ---
        MenuItemSpec("pdf.ctx.snap.copy_dib", "pdf_viewer", "context", "Bölge Yakalama", context_menu_id="snap_ctx", label="Tekrar Panoya Kopyala (CF_DIB)", command_factory=lambda w, c: (lambda b=c.extra["png_bytes"]: w._copy_pdf_image_bytes(b)), order=10),
        MenuItemSpec("pdf.ctx.snap.save_png", "pdf_viewer", "context", "Bölge Yakalama", context_menu_id="snap_ctx", label="PNG Olarak Kaydet...", linked_item_id="pdf.edit.save_snapshot", handler_attr="save_last_snapshot_png", order=20),

        # --- Sağ Tık: Küçük Resim ---
        MenuItemSpec("pdf.ctx.thumb.rot_right", "pdf_viewer", "context", "Küçük Resim", context_menu_id="thumb_ctx", label="Bu Sayfayı 90° Sağa Döndür", linked_item_id="pdf.view.rot_page_right", command_factory=lambda w, c: (lambda i=int(c.extra["page_index"]): w.rotate_specific_page(i, 90)), order=10),
        MenuItemSpec("pdf.ctx.thumb.rot_left", "pdf_viewer", "context", "Küçük Resim", context_menu_id="thumb_ctx", label="Bu Sayfayı 90° Sola Döndür", linked_item_id="pdf.view.rot_page_left", command_factory=lambda w, c: (lambda i=int(c.extra["page_index"]): w.rotate_specific_page(i, -90)), order=20),
        MenuItemSpec("pdf.ctx.thumb.sep1", "pdf_viewer", "context", "Küçük Resim", context_menu_id="thumb_ctx", kind="separator", order=25),
        MenuItemSpec("pdf.ctx.thumb.export_png", "pdf_viewer", "context", "Küçük Resim", context_menu_id="thumb_ctx", label="Bu Sayfayı PNG Kaydet...", linked_item_id="pdf.export.page_png", command_factory=lambda w, c: (lambda i=int(c.extra["page_index"]): w.export_page_as_png_dialog(i)), order=30),
        MenuItemSpec("pdf.ctx.thumb.extract_pdf", "pdf_viewer", "context", "Küçük Resim", context_menu_id="thumb_ctx", label="Bu Sayfayı Ayrı PDF Olarak Çıkar...", linked_item_id="pdf.export.page_pdf", command_factory=lambda w, c: (lambda i=int(c.extra["page_index"]): w.extract_page_as_pdf_dialog(i)), order=40),

        # --- Sağ Tık: Görsel Ekler ---
        MenuItemSpec("pdf.ctx.asset.lightbox", "pdf_viewer", "context", "Görsel Ekler", context_menu_id="asset_ctx", label="Büyüt (Lightbox)", handler_attr="open_image_lightbox", order=10),
        MenuItemSpec("pdf.ctx.asset.copy_dib", "pdf_viewer", "context", "Görsel Ekler", context_menu_id="asset_ctx", label="Panoya Kopyala (CF_DIB)", command_factory=lambda w, c: (lambda b=c.extra["asset"].data_bytes: w._copy_pdf_image_bytes(b)), order=20),
        MenuItemSpec("pdf.ctx.asset.save_as", "pdf_viewer", "context", "Görsel Ekler", context_menu_id="asset_ctx", label="Görseli Kaydet...", command_factory=lambda w, c: (lambda a=c.extra["asset"]: w._save_single_asset_dialog(a)), order=30),
        MenuItemSpec("pdf.ctx.asset.sep1", "pdf_viewer", "context", "Görsel Ekler", context_menu_id="asset_ctx", kind="separator", order=35),
        MenuItemSpec("pdf.ctx.asset.extract_all", "pdf_viewer", "context", "Görsel Ekler", context_menu_id="asset_ctx", label="Tüm Görselleri Çıkar...", linked_item_id="pdf.export.extract_images", handler_attr="extract_all_images_dialog", order=40),
    ]

    cat.register_items(items, replace=True)
    return cat


def register_viewers_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Word, UDF ve PDF belge okuyucu kataloglarının tamamını idempotent olarak kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    register_docx_viewer_catalog(cat)
    register_udf_viewer_catalog(cat)
    register_pdf_viewer_catalog(cat)
    return cat
