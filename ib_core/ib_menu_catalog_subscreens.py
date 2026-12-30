"""Üst menüsü olmayan 5 bağlam menülü alt ekran için merkezi bildirimsel katalog kayıtları."""

import os
from typing import List, Optional

from ib_core.ib_menu_catalog import (
    MenuCatalog,
    MenuContext,
    MenuItemSpec,
    ScreenMenuSpec,
    get_menu_catalog,
)
from ib_core.ib_mtp_service import TEXT_EXTS
from ib_ui.reports.ib_treemap_detail_views import VIEW_EXTENSIONS, VIEW_FILES, VIEW_FOLDERS


def _is_single_archive(_w, c: MenuContext) -> bool:
    """Seçimin tek bir arşiv üyesi olup olmadığını döndürür."""
    return bool(c.extra.get("is_single_archive"))


def _not_single_archive(_w, c: MenuContext) -> bool:
    """Seçimin tek bir arşiv üyesi olmadığını döndürür."""
    return not bool(c.extra.get("is_single_archive"))


def _is_single_local_file(_w, c: MenuContext) -> bool:
    """Seçimin tek bir yerel dosya olup olmadığını döndürür."""
    return bool(c.extra.get("is_single_local_file"))


def _not_has_archive(_w, c: MenuContext) -> bool:
    """Seçimde arşiv öğesi bulunmadığını döndürür."""
    return not bool(c.extra.get("has_archive")) and not bool(c.extra.get("is_single_archive"))


def _ops_single(_w, c: MenuContext) -> bool:
    """Arşiv dışı tekli dosya işlemi koşulunu kontrol eder."""
    return _not_has_archive(_w, c) and int(c.extra.get("sel_cnt", 0)) == 1


def _ops_files_only(_w, c: MenuContext) -> bool:
    """Seçimin yalnızca arşiv dışı dosyalardan oluşup oluşmadığını kontrol eder."""
    return _not_has_archive(_w, c) and not bool(c.extra.get("has_folder"))


def _tm_mode(mode: str):
    """TreeMap görünüm modunu kontrol eden görünürlük koşulu üretir."""
    return lambda _w, c: c.extra.get("view_mode") == mode


def _tm_file_local(_w, c: MenuContext) -> bool:
    """TreeMap dosya görünümünde tekli yerel dosya seçili mi kontrol eder."""
    return c.extra.get("view_mode") == VIEW_FILES and bool(c.extra.get("is_local_single"))


def _tm_folder_local(_w, c: MenuContext) -> bool:
    """TreeMap klasör görünümünde yerel klasör seçili mi kontrol eder."""
    return c.extra.get("view_mode") == VIEW_FOLDERS and bool(c.extra.get("local_dir"))


def register_subscreens_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """5 bağlam menülü alt ekranı (has_menubar=False) verilen kataloğa idempotent olarak kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()

    screens = (
        ScreenMenuSpec("advanced_search", "Gelişmiş Arama", has_menubar=False, order=8, description="Gelişmiş arama sonuçları sağ tık menüsü.", context_menu_titles={"results_ctx": "Arama Sonuçları Sağ Tık", "mask_history_ctx": "Maske Geçmişi Sağ Tık"}),
        ScreenMenuSpec("restore_dialog", "Geri Dön / Versiyon Geçmişi", has_menubar=False, order=9, description="Geri Dön oturum tarih tablosu sağ tık menüsü.", context_menu_titles={"sessions_ctx": "Oturum Tarih Tablosu Sağ Tık"}),
        ScreenMenuSpec("analysis_list", "Analiz Listesi (Değişenler)", has_menubar=False, order=10, description="Güncellenen dosyalar tablosu sağ tık menüsü.", context_menu_titles={"updated_ctx": "Güncellenen Dosyalar Sağ Tık"}),
        ScreenMenuSpec("treemap_detail", "Rapor / TreeMap Detay", has_menubar=False, order=11, description="TreeMap detay penceresi sağ tık menüsü.", context_menu_titles={"tree_ctx": "TreeMap Detay Sağ Tık"}),
        ScreenMenuSpec("code_viewer", "Standart Metin Görüntüleyici", has_menubar=False, order=12, description="Standart salt-okunur okuyucu sağ tık menüsü.", context_menu_titles={"std_ctx": "Metin Alanı Sağ Tık"}),
    )
    for scr in screens:
        cat.register_screen(scr, replace=True)

    def _ext_low(c: MenuContext) -> str:
        """Bağlamdaki ilk öğenin adını küçük harfle döndürür."""
        first = c.extra.get("first")
        return str(getattr(first, "name", "") or "").lower()

    items: List[MenuItemSpec] = [
        # --- Gelişmiş Arama (results_ctx) ---
        MenuItemSpec("search.ctx.arch.preview", "advanced_search", "context", "Arşiv Üyesi", context_menu_id="results_ctx", label="Ön İzlemede Göster", visible_when=_is_single_archive, command_factory=lambda w, c: (lambda: w.action_preview_item(c.extra["first"])), order=10),
        MenuItemSpec("search.ctx.arch.extract", "advanced_search", "context", "Arşiv Üyesi", context_menu_id="results_ctx", label="Arşivden Çıkar...", visible_when=_is_single_archive, command_factory=lambda w, c: (lambda: w.action_extract_zip_member(c.extra["first"])), order=11),
        MenuItemSpec("search.ctx.arch.sep1", "advanced_search", "context", "Arşiv Üyesi", context_menu_id="results_ctx", kind="separator", visible_when=_is_single_archive, order=12),
        MenuItemSpec("search.ctx.arch.go_loc", "advanced_search", "context", "Arşiv Üyesi", context_menu_id="results_ctx", label="Arşivin Konumuna Git", visible_when=_is_single_archive, command_factory=lambda w, _c: (lambda: w.action_go_to_location(new_tab=False)), order=13),
        MenuItemSpec("search.ctx.arch.reveal", "advanced_search", "context", "Arşiv Üyesi", context_menu_id="results_ctx", label="Arşivi Gezginde Göster", visible_when=_is_single_archive, handler_attr="action_reveal_in_explorer", order=14),

        MenuItemSpec("search.ctx.open_os", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="Varsayılan Uygulamayla Aç", visible_when=_is_single_local_file, command_factory=lambda w, c: (lambda p=c.extra["first"].full_path: w._open_os_file(p)), order=20),
        MenuItemSpec("search.ctx.open_editor", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="Editörde Aç", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith((".py", ".pyw", ".md", ".markdown", ".json", ".jsonl", ".ndjson")), command_factory=lambda w, c: (lambda it=c.extra["first"], ln=c.extra.get("first_ln"): w.action_open_at_line(it, ln)), order=21),
        MenuItemSpec("search.ctx.open_word", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="Word Okuyucuda Aç", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith(".docx"), command_factory=lambda w, c: (lambda it=c.extra["first"], ln=c.extra.get("first_ln"): w.action_open_at_line(it, ln)), order=22),
        MenuItemSpec("search.ctx.docx_to_udf", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="UDF (.udf) Olarak Dönüştür...", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith(".docx"), command_factory=lambda w, c: (lambda p=c.extra["first"].full_path: w._convert_docx_to_udf(p)), order=23),
        MenuItemSpec("search.ctx.open_udf", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="UDF Okuyucuda Aç", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith(".udf"), command_factory=lambda w, c: (lambda it=c.extra["first"], ln=c.extra.get("first_ln"): w.action_open_at_line(it, ln)), order=24),
        MenuItemSpec("search.ctx.udf_to_pdf", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="PDF Olarak Kaydet", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith(".udf"), command_factory=lambda w, c: (lambda p=c.extra["first"].full_path: w._convert_udf_to_pdf(p)), description="UDF (.udf) belgesini aranabilir PDF dosyasına dönüştürür.", order=25),
        MenuItemSpec("search.ctx.open_pdf", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="PDF Okuyucuda Aç", visible_when=lambda w, c: _is_single_local_file(w, c) and _ext_low(c).endswith(".pdf"), command_factory=lambda w, c: (lambda it=c.extra["first"], ln=c.extra.get("first_ln"): w.action_open_at_line(it, ln)), order=26),
        MenuItemSpec("search.ctx.open_text", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="Kod / Metin Görüntüleyicide Aç", visible_when=lambda w, c: _is_single_local_file(w, c) and os.path.splitext(_ext_low(c))[1] in TEXT_EXTS and not _ext_low(c).endswith((".py", ".pyw", ".md", ".markdown", ".json", ".jsonl", ".ndjson", ".docx", ".udf", ".pdf")), command_factory=lambda w, c: (lambda it=c.extra["first"], ln=c.extra.get("first_ln"): w._open_in_code_viewer(it, line_no=ln)), order=27),
        MenuItemSpec("search.ctx.versions", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", label="Yedek Versiyonlarını Göster", visible_when=_is_single_local_file, command_factory=lambda w, c: (lambda it=c.extra["first"]: w.action_show_backup_versions(it)), order=28),
        MenuItemSpec("search.ctx.sep1", "advanced_search", "context", "Dosya Açma", context_menu_id="results_ctx", kind="separator", visible_when=_is_single_local_file, order=29),

        MenuItemSpec("search.ctx.go_loc", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Ana Pencerede Konuma Git", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_go_to_location(new_tab=False)), order=30),
        MenuItemSpec("search.ctx.go_loc_tab", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Yeni Sekmede Konuma Git", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_go_to_location(new_tab=True)), order=31),
        MenuItemSpec("search.ctx.reveal", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Windows Gezgini'nde Göster", visible_when=_not_single_archive, handler_attr="action_reveal_in_explorer", order=32),
        MenuItemSpec("search.ctx.sep2", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", kind="separator", visible_when=_not_single_archive, order=35),
        MenuItemSpec("search.ctx.feed_selected", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Seçilenleri Listeye Aktar", label_fn=lambda _w, c: f"Seçilenleri Listeye Aktar ({c.extra.get('sel_cnt', 0)})", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_feed_to_listbox(selected_only=True)), order=40),
        MenuItemSpec("search.ctx.feed_all", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Tüm Sonuçları Listeye Aktar", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_feed_to_listbox(selected_only=False)), order=41),
        MenuItemSpec("search.ctx.add_profile", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", label="Seçilen Dosyaları Profile Ekle...", label_fn=lambda _w, c: f"Seçilen Dosyaları Profile Ekle ({c.extra.get('sel_cnt', 0)})...", visible_when=_not_single_archive, handler_attr="action_add_selected_to_profile", order=42),
        MenuItemSpec("search.ctx.sep3", "advanced_search", "context", "Gezinme ve Aktarım", context_menu_id="results_ctx", kind="separator", visible_when=_not_single_archive, order=45),

        MenuItemSpec("search.ctx.copy_full", "advanced_search", "context", "Panoya Kopyala", context_menu_id="results_ctx", submenu_path=("Panoya Kopyala",), label="Tam Yol(lar)", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_copy_to_clipboard("full")), order=50),
        MenuItemSpec("search.ctx.copy_name", "advanced_search", "context", "Panoya Kopyala", context_menu_id="results_ctx", submenu_path=("Panoya Kopyala",), label="Sadece Dosya Adı", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_copy_to_clipboard("name")), order=51),
        MenuItemSpec("search.ctx.copy_dir", "advanced_search", "context", "Panoya Kopyala", context_menu_id="results_ctx", submenu_path=("Panoya Kopyala",), label="Klasör Yolu", visible_when=_not_single_archive, command_factory=lambda w, _c: (lambda: w.action_copy_to_clipboard("dir")), order=52),

        MenuItemSpec("search.ctx.op_rename", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Yeniden Adlandır", visible_when=_ops_single, handler_attr="action_rename_selected", order=60),
        MenuItemSpec("search.ctx.op_copy", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Kopyala...", visible_when=_ops_files_only, command_factory=lambda w, _c: (lambda: w.action_copy_or_move(move=False)), order=61),
        MenuItemSpec("search.ctx.op_move", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Taşı...", visible_when=_ops_files_only, command_factory=lambda w, _c: (lambda: w.action_copy_or_move(move=True)), order=62),
        MenuItemSpec("search.ctx.op_collect_flat", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Tek Klasöre Topla (Düz)...", visible_when=_ops_files_only, command_factory=lambda w, _c: (lambda: w.action_collect_to_folder(preserve_tree=False)), order=63),
        MenuItemSpec("search.ctx.op_collect_tree", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Klasör Yapısını Koruyarak Kopyala...", visible_when=_ops_files_only, command_factory=lambda w, _c: (lambda: w.action_collect_to_folder(preserve_tree=True)), order=64),
        MenuItemSpec("search.ctx.op_delete", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="Sil (Geri Dönüşüm)", visible_when=_ops_files_only, handler_attr="action_delete_selected", order=65),
        MenuItemSpec("search.ctx.op_sep", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), kind="separator", visible_when=_ops_files_only, order=66),
        MenuItemSpec("search.ctx.op_zip", "advanced_search", "context", "Dosya İşlemleri", context_menu_id="results_ctx", submenu_path=("Dosya İşlemleri",), label="ZIP Sıkıştır...", visible_when=_not_has_archive, handler_attr="action_compress_selected", order=67),

        # --- Gelişmiş Arama (mask_history_ctx) ---
        MenuItemSpec("search.ctx.history.delete", "advanced_search", "context", "Maske Geçmişi", context_menu_id="mask_history_ctx", label="Sil", label_fn=lambda _w, c: f"Sil: {c.extra.get('value', '')}", command_factory=lambda _w, c: c.extra.get("on_delete"), description="Seçili maske değerini geçmiş listesinden kalıcı olarak siler.", order=10),

        MenuItemSpec("search.ctx.sep4", "advanced_search", "context", "Özellikler", context_menu_id="results_ctx", kind="separator", visible_when=_not_single_archive, order=70),
        MenuItemSpec("search.ctx.properties", "advanced_search", "context", "Özellikler", context_menu_id="results_ctx", label="Özellikler", visible_when=_not_single_archive, handler_attr="action_show_properties", order=71),

        # --- Geri Dön / Versiyon Geçmişi (sessions_ctx) ---
        MenuItemSpec("restore.ctx.session_notes", "restore_dialog", "context", "Oturum Tarih Tablosu", context_menu_id="sessions_ctx", label="Yedek için Açıklama Hazırla", command_factory=lambda w, c: (lambda r=c.extra.get("rid"): w.open_selected_session_notes_dialog(r)), order=10),

        # --- Analiz Listesi (updated_ctx) ---
        MenuItemSpec("analysis.ctx.updated.diff", "analysis_list", "context", "Güncellenen Dosyalar", context_menu_id="updated_ctx", label="Değişenler", command_factory=lambda w, c: (lambda it=c.extra.get("item"): w._open_item_diff_dialog(it)), order=10),

        # --- TreeMap Detay (tree_ctx) ---
        MenuItemSpec("treemap.ctx.file.open", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Aç (Yerleşik / Varsayılan)", visible_when=_tm_file_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._open_file_record(r, force_os=False)), order=10),
        MenuItemSpec("treemap.ctx.file.open_os", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Varsayılan Uygulamayla Aç", visible_when=_tm_file_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._open_file_record(r, force_os=True)), order=11),
        MenuItemSpec("treemap.ctx.file.sep1", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_file_local, order=12),
        MenuItemSpec("treemap.ctx.file.nav_main", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Ana Pencerede Konuma Git", visible_when=_tm_file_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._navigate_to_record(r, open_new_tab=False)), order=13),
        MenuItemSpec("treemap.ctx.file.nav_tab", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Yeni Sekmede Konuma Git", visible_when=_tm_file_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._navigate_to_record(r, open_new_tab=True)), order=14),
        MenuItemSpec("treemap.ctx.file.reveal", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Windows Gezgini'nde Göster", visible_when=_tm_file_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._reveal_record_in_explorer(r)), order=15),
        MenuItemSpec("treemap.ctx.file.sep2", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_file_local, order=16),
        MenuItemSpec("treemap.ctx.file.copy_path", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Tam Yolu Kopyala", visible_when=_tm_mode(VIEW_FILES), command_factory=lambda w, c: (lambda txt=c.extra.get("paths_text", ""): w._copy_text_to_clipboard(txt, "Dosya yolu panoya kopyalandı.")), order=20),
        MenuItemSpec("treemap.ctx.file.copy_mask", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Hariç Tutma Maskesi Kopyala", label_fn=lambda _w, c: f"Hariç Tutma Maskesi Kopyala ({c.extra.get('mask', '')})", visible_when=lambda _w, c: c.extra.get("view_mode") == VIEW_FILES and bool(c.extra.get("mask")), command_factory=lambda w, c: (lambda m=c.extra.get("mask", ""): w._copy_text_to_clipboard(m, f"Maske kopyalandı: {m}")), order=21),
        MenuItemSpec("treemap.ctx.file.sep3", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_mode(VIEW_FILES), order=25),
        MenuItemSpec("treemap.ctx.file.export_sel_csv", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Seçilenleri CSV Olarak Aktar", visible_when=_tm_mode(VIEW_FILES), command_factory=lambda w, _c: (lambda: w._export_current_view_csv(only_selected=True)), order=26),
        MenuItemSpec("treemap.ctx.file.export_all_csv", "treemap_detail", "context", "Dosya Görünümü", context_menu_id="tree_ctx", label="Tüm Görünümü CSV Olarak Aktar", visible_when=_tm_mode(VIEW_FILES), command_factory=lambda w, _c: (lambda: w._export_current_view_csv(only_selected=False)), order=27),

        MenuItemSpec("treemap.ctx.folder.drill", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Bu Klasörün Dosyalarına İn", visible_when=_tm_mode(VIEW_FOLDERS), handler_attr="_on_tree_double_click", order=30),
        MenuItemSpec("treemap.ctx.folder.nav_main", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Ana Pencerede Klasöre Git", visible_when=_tm_folder_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._navigate_to_record(r, open_new_tab=False)), order=31),
        MenuItemSpec("treemap.ctx.folder.reveal", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Windows Gezgini'nde Göster", visible_when=_tm_folder_local, command_factory=lambda w, c: (lambda r=c.extra["first"]: w._reveal_record_in_explorer(r)), order=32),
        MenuItemSpec("treemap.ctx.folder.sep1", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_mode(VIEW_FOLDERS), order=35),
        MenuItemSpec("treemap.ctx.folder.copy_path", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Klasör Yolunu Kopyala", visible_when=_tm_mode(VIEW_FOLDERS), command_factory=lambda w, c: (lambda txt=c.extra.get("folder_copy_val", ""): w._copy_text_to_clipboard(txt, "Klasör yolu panoya kopyalandı.")), order=36),
        MenuItemSpec("treemap.ctx.folder.copy_mask", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Hariç Tutma Maskesi Kopyala", label_fn=lambda _w, c: f"Hariç Tutma Maskesi Kopyala ({c.extra.get('mask', '')})", visible_when=lambda _w, c: c.extra.get("view_mode") == VIEW_FOLDERS and bool(c.extra.get("mask")), command_factory=lambda w, c: (lambda m=c.extra.get("mask", ""): w._copy_text_to_clipboard(m, f"Maske kopyalandı: {m}")), order=37),
        MenuItemSpec("treemap.ctx.folder.sep2", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_mode(VIEW_FOLDERS), order=38),
        MenuItemSpec("treemap.ctx.folder.export_csv", "treemap_detail", "context", "Klasör Görünümü", context_menu_id="tree_ctx", label="Tüm Görünümü CSV Olarak Aktar", visible_when=_tm_mode(VIEW_FOLDERS), command_factory=lambda w, _c: (lambda: w._export_current_view_csv(only_selected=False)), order=39),

        MenuItemSpec("treemap.ctx.ext.list_files", "treemap_detail", "context", "Uzantı Görünümü", context_menu_id="tree_ctx", label="Bu Uzantıdaki Dosyaları Listele", visible_when=_tm_mode(VIEW_EXTENSIONS), handler_attr="_on_tree_double_click", order=40),
        MenuItemSpec("treemap.ctx.ext.copy_mask", "treemap_detail", "context", "Uzantı Görünümü", context_menu_id="tree_ctx", label="Hariç Tutma Maskesi Kopyala", label_fn=lambda _w, c: f"Hariç Tutma Maskesi Kopyala ({c.extra.get('mask', '')})", visible_when=lambda _w, c: c.extra.get("view_mode") == VIEW_EXTENSIONS and bool(c.extra.get("mask")), command_factory=lambda w, c: (lambda m=c.extra.get("mask", ""): w._copy_text_to_clipboard(m, f"Maske kopyalandı: {m}")), order=41),
        MenuItemSpec("treemap.ctx.ext.sep1", "treemap_detail", "context", "Uzantı Görünümü", context_menu_id="tree_ctx", kind="separator", visible_when=_tm_mode(VIEW_EXTENSIONS), order=42),
        MenuItemSpec("treemap.ctx.ext.export_csv", "treemap_detail", "context", "Uzantı Görünümü", context_menu_id="tree_ctx", label="Tüm Görünümü CSV Olarak Aktar", visible_when=_tm_mode(VIEW_EXTENSIONS), command_factory=lambda w, _c: (lambda: w._export_current_view_csv(only_selected=False)), order=43),

        # --- Standart Metin Görüntüleyici (std_ctx) ---
        MenuItemSpec("viewer.ctx.std.copy_sel", "code_viewer", "context", "Metin Alanı", context_menu_id="std_ctx", label="Seçili Metni Kopyala", order=10),
        MenuItemSpec("viewer.ctx.std.copy_all", "code_viewer", "context", "Metin Alanı", context_menu_id="std_ctx", label="Tüm Metni Kopyala", order=20),
        MenuItemSpec("viewer.ctx.std.search_sel", "code_viewer", "context", "Metin Alanı", context_menu_id="std_ctx", label="Seçili Metni Belgede Ara", order=30),
        MenuItemSpec("viewer.ctx.std.sep1", "code_viewer", "context", "Metin Alanı", context_menu_id="std_ctx", kind="separator", order=35),
        MenuItemSpec("viewer.ctx.std.open_folder", "code_viewer", "context", "Metin Alanı", context_menu_id="std_ctx", label="Bulunduğu Klasörü Aç", order=40),
    ]

    cat.register_items(items, replace=True)
    return cat
