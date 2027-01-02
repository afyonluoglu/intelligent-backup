"""Ana Ekran (MobileFileExplorer) için üst menü ve sağ tık bağlam menüsü bildirimsel katalog kayıtları."""

import os
from typing import List, Optional

from ib_core.ib_format_utils import AUDIO_EXTS
from ib_core.ib_menu_catalog import MenuCatalog, MenuContext, MenuItemSpec, ScreenMenuSpec, get_menu_catalog
from ib_editor.ib_html_editor_dialog import open_html_item_in_editor
from ib_editor.ib_py_menu_mixin import open_python_item_in_editor
from ib_ui.explorer.ib_theme import THEME_ORDER, THEMES
from ib_ui.viewers.ib_docx_viewer_dialog import open_docx_item_in_viewer
from ib_ui.viewers.ib_image_viewer_dialog import VIEWABLE_IMAGE_EXTS, open_image_item_in_viewer
from ib_ui.viewers.ib_json_viewer_dialog import open_json_item_in_editor
from ib_ui.viewers.ib_md_menu_mixin import open_markdown_item_in_editor
from ib_ui.viewers.ib_pdf_viewer_dialog import open_pdf_item_in_viewer
from ib_ui.viewers.ib_udf_viewer_dialog import open_udf_item_in_viewer
from ib_ui.viewers.ib_convert_ui_helpers import (
    convert_docx_item_to_pdf_ui,
    convert_html_item_to_pdf_ui,
    convert_image_item_format_ui,
    convert_image_item_to_txt_ocr_ui,
    convert_images_items_to_pdf_ui,
    convert_md_item_to_pdf_ui,
    merge_selected_pdf_items_ui,
)
from ib_ui.viewers.ib_udf_viewer_helpers import convert_docx_item_to_udf_ui, convert_udf_item_to_pdf_ui


def _is_preview_closed(win, _ctx: MenuContext) -> bool:
    """Ana ekranda Hızlı Ön İzleme bölmesi kapalıysa True döndürür."""
    return not bool(getattr(win, "show_preview_var", None) and win.show_preview_var.get())


def _no_active_profile(win, _ctx: MenuContext) -> bool:
    """Ana ekranda kayıtlı bir profil seçili değilse (manuel moddaysa) True döndürür."""
    return not hasattr(win, "get_active_profile_object") or win.get_active_profile_object() is None


def _has_active_profile(win, _ctx: MenuContext) -> bool:
    """Ana ekranda kayıtlı bir yedekleme profili seçiliyse True döndürür."""
    return hasattr(win, "get_active_profile_object") and win.get_active_profile_object() is not None


def _has_batch_summary(win, _ctx: MenuContext) -> bool:
    """Son analiz sonucu çoklu/kural bazlı toplu analiz özeti içeriyorsa True döndürür."""
    last_sum = getattr(win, "last_analysis_summary", None)
    return isinstance(last_sum, dict) and bool(last_sum.get("is_batch"))


def _is_single_image_file(_win, ctx: MenuContext) -> bool:
    """Seçili öğe tek bir görüntü dosyasıysa True döndürür."""
    return bool(ctx.is_single_file and ctx.ext in VIEWABLE_IMAGE_EXTS)


def _is_single_html_file(_win, ctx: MenuContext) -> bool:
    """Seçili öğe tek bir HTML dosyasıysa True döndürür."""
    return bool(ctx.is_single_file and ctx.ext in (".html", ".htm"))


def _is_multi_image_files(_win, ctx: MenuContext) -> bool:
    """Birden fazla öğe seçiliyse ve tümü görüntü dosyasıysa True döndürür."""
    if ctx.count < 2 or ctx.has_folder:
        return False
    for it in ctx.selected_items:
        name = str(it.get("name") if isinstance(it, dict) else getattr(it, "name", "") or "")
        if os.path.splitext(name)[1].lower() not in VIEWABLE_IMAGE_EXTS:
            return False
    return True


def _is_multi_pdf_files(_win, ctx: MenuContext) -> bool:
    """Birden fazla öğe seçiliyse ve tümü PDF dosyasıysa True döndürür."""
    if ctx.count < 2 or ctx.has_folder:
        return False
    for it in ctx.selected_items:
        name = str(it.get("name") if isinstance(it, dict) else getattr(it, "name", "") or "")
        if os.path.splitext(name)[1].lower() != ".pdf":
            return False
    return True


def _is_single_audio_file(_win, ctx: MenuContext) -> bool:
    """Seçili öğe tek bir ses dosyasıysa True döndürür."""
    return bool(ctx.is_single_file and ctx.ext in AUDIO_EXTS)


def _can_enqueue_audio(win, ctx: MenuContext) -> bool:
    """Aktif bir ses parçası çalınıyorsa ve seçili tüm öğeler ses dosyasıysa True döndürür."""
    if not (hasattr(win, "is_media_active") and win.is_media_active()):
        return False
    if ctx.count < 1 or ctx.has_folder:
        return False
    for it in ctx.selected_items:
        name = str(it.get("name") if isinstance(it, dict) else getattr(it, "name", "") or "")
        if os.path.splitext(name)[1].lower() not in AUDIO_EXTS:
            return False
    return True


def _can_enqueue_all_folder_audio(win, ctx: MenuContext) -> bool:
    """Ses dosyasına sağ tıklandığında klasörde kuyruğa alınabilecek ses dosyası varsa True döndürür."""
    if ctx.count < 1 or ctx.has_folder:
        return False
    for it in ctx.selected_items:
        name = str(it.get("name") if isinstance(it, dict) else getattr(it, "name", "") or "")
        if os.path.splitext(name)[1].lower() not in AUDIO_EXTS:
            return False
    return bool(hasattr(win, "has_enqueueable_folder_audio") and win.has_enqueueable_folder_audio())


def _can_clip_copy_cut_file(win, ctx: MenuContext) -> bool:
    """Seçili dosya veya klasörler yerel disk/USB üzerinde panoya kopyalanıp kesilebiliyorsa True döndürür."""
    if ctx.count < 1 or not hasattr(win, "can_clipboard_copy_cut_selection"):
        return False
    return bool(win.can_clipboard_copy_cut_selection(selected_items=ctx.selected_items))


def _resolve_file_paste_target_dir(win, ctx: MenuContext) -> Optional[str]:
    """Sağ tık yapılan tek klasörün veya aktif yerel/USB klasörün yapıştırma hedef yolunu döndürür."""
    if ctx.is_single and ctx.has_folder and hasattr(win, "_resolve_local_item_path") and hasattr(win, "_get_current_local_dir"):
        fp = win._resolve_local_item_path(ctx.first, win._get_current_local_dir())
        if fp and not str(fp).startswith("::") and os.path.isdir(fp):
            return os.path.normpath(fp)
    if hasattr(win, "_get_current_local_dir"):
        return win._get_current_local_dir()
    return None


def _can_clip_paste_file(win, ctx: MenuContext) -> bool:
    """Windows panosunda dosya/klasör varsa ve hedef yerel disk/USB klasörü ise True döndürür."""
    if not hasattr(win, "can_clipboard_paste_into_dir"):
        return False
    target = _resolve_file_paste_target_dir(win, ctx)
    ok, _cnt, _is_cut = win.can_clipboard_paste_into_dir(target_dir=target)
    return bool(ok)


def _clip_paste_file_label(win, ctx: MenuContext) -> str:
    """Sağ tık Yapıştır menü öğesi için dinamik dosya adı/adet ve Kopyala/Taşı etiketini üretir."""
    target = _resolve_file_paste_target_dir(win, ctx)
    if hasattr(win, "get_clipboard_paste_label"):
        return str(win.get_clipboard_paste_label(target_dir=target))
    if not hasattr(win, "can_clipboard_paste_into_dir"):
        return "📥 Yapıştır"
    _ok, cnt, is_cut = win.can_clipboard_paste_into_dir(target_dir=target)
    if is_cut:
        return f"📥 Yapıştır (Taşı — {cnt})" if cnt > 0 else "📥 Yapıştır"
    return f"📥 Yapıştır ({cnt})" if cnt > 0 else "📥 Yapıştır"


def _clip_paste_file_command(win, ctx: MenuContext):
    """Sağ tık Yapıştır menü öğesinin tıklama geri çağrısını döndürür."""
    target = _resolve_file_paste_target_dir(win, ctx)
    return lambda t=target: win.paste_from_clipboard(target_dir=t)


def _can_clip_tree_folder(win, ctx: MenuContext) -> bool:
    """Sol ağaçta sağ tıklanan klasör yerel disk/USB üzerindeyse True döndürür."""
    if not hasattr(win, "_resolve_tree_parts_local_dir"):
        return False
    parts = ctx.extra.get("tree_parts", [])
    return bool(win._resolve_tree_parts_local_dir(parts))


def _can_clip_tree_paste(win, ctx: MenuContext) -> bool:
    """Sol ağaçta sağ tıklanan yerel/USB klasörüne panodan yapıştırma yapılabiliyorsa True döndürür."""
    if not hasattr(win, "_resolve_tree_parts_local_dir") or not hasattr(win, "can_clipboard_paste_into_dir"):
        return False
    local_dir = win._resolve_tree_parts_local_dir(ctx.extra.get("tree_parts", []))
    ok, _cnt, _is_cut = win.can_clipboard_paste_into_dir(target_dir=local_dir)
    return bool(ok)


def _clip_tree_paste_label(win, ctx: MenuContext) -> str:
    """Sol ağaç Yapıştır menü öğesi için dinamik dosya adı/adet ve Kopyala/Taşı etiketini üretir."""
    local_dir = (
        win._resolve_tree_parts_local_dir(ctx.extra.get("tree_parts", []))
        if hasattr(win, "_resolve_tree_parts_local_dir")
        else None
    )
    if hasattr(win, "get_clipboard_paste_label"):
        return str(win.get_clipboard_paste_label(target_dir=local_dir))
    if not hasattr(win, "can_clipboard_paste_into_dir"):
        return "📥 Yapıştır"
    _ok, cnt, is_cut = win.can_clipboard_paste_into_dir(target_dir=local_dir)
    if is_cut:
        return f"📥 Yapıştır (Taşı — {cnt})" if cnt > 0 else "📥 Yapıştır"
    return f"📥 Yapıştır ({cnt})" if cnt > 0 else "📥 Yapıştır"


def register_main_screen_catalog(catalog: Optional[MenuCatalog] = None) -> MenuCatalog:
    """Ana Ekran üst menüleri ve tüm sağ tık bağlam menülerini verilen kataloğa kaydeder."""
    cat = catalog if catalog is not None else get_menu_catalog()
    cat.register_screen(
        ScreenMenuSpec(
            screen_id="main",
            title="Ana Ekran",
            has_menubar=True,
            order=1,
            description="Ana dosya gezgini, profil yönetimi ve yedekleme ekranı.",
            context_menu_titles={
                "file_list": "Dosya Listesi Sağ Tık",
                "folder_tree": "Klasör Ağacı Sağ Tık",
                "analyze_btn": "Analiz Butonu Sağ Tık",
                "bookmarks": "Yer İmleri Sağ Tık",
                "profile_combo": "Profil Seçimi Sağ Tık",
            },
        ),
        replace=True,
    )

    items: List[MenuItemSpec] = [
        # --- Genel ---
        MenuItemSpec("main.general.reports", "main", "menubar", "Genel", label="Rapor", handler_attr="open_reports_dialog", description="Yedekleme raporlarını ve grafikleri açar.", order=10),
        MenuItemSpec("main.settings", "main", "menubar", "Genel", label="Ayarlar", handler_attr="open_settings_dialog", locked=True, description="Arayüz ve Kullanım Modu ayarlarını açar (zorunlu).", order=20),
        MenuItemSpec("main.general.sep1", "main", "menubar", "Genel", kind="separator", order=30),
        MenuItemSpec("main.general.exit", "main", "menubar", "Genel", label="Çıkış", handler_attr="on_app_close", locked=True, description="Uygulamadan güvenli çıkış yapar (zorunlu).", order=40),
        # --- Görünüm ---
        MenuItemSpec("main.view.preview", "main", "menubar", "Görünüm", label="Hızlı Ön İzleme", kind="checkbutton", var_attr="show_preview_var", shortcut="<Control-q>", accelerator="Ctrl+Q", handler_attr="toggle_preview_pane", toolbar_ids=("preview_toggle_btn",), description="Sağdaki hızlı dosya ön izleme panelini açar/kapatır.", order=10),
        MenuItemSpec("main.view.wide_preview", "main", "menubar", "Görünüm", label="Geniş Ön İzleme", kind="checkbutton", var_attr="wide_preview_var", shortcut="<Control-Shift-Q>", accelerator="Ctrl+Shift+Q", handler_attr="toggle_wide_preview_mode", description="Geniş okuma ve ön izleme modunu açar/kapatır.", order=20),
        MenuItemSpec("main.view.bookmarks", "main", "menubar", "Görünüm", label="Yer İmleri Çubuğu", kind="checkbutton", var_attr="show_bookmarks_var", handler_attr="toggle_bookmarks_bar", description="Hızlı yer imleri çubuğunu gösterir/gizler.", order=30),
        MenuItemSpec("main.view.sep1", "main", "menubar", "Görünüm", kind="separator", order=40),
    ]

    for idx, t_key in enumerate(THEME_ORDER):
        items.append(
            MenuItemSpec(
                f"main.view.theme.{t_key}",
                "main",
                "menubar",
                "Görünüm",
                submenu_path=("Tema",),
                label=THEMES[t_key]["label"],
                kind="radiobutton",
                var_attr="theme_var",
                value=t_key,
                command_factory=lambda w, _c, k=t_key: (lambda: w.apply_ui_theme(k)),
                description=f"Uygulama temasını '{THEMES[t_key]['label']}' olarak değiştirir.",
                order=50 + idx,
            )
        )

    items.extend([
        MenuItemSpec("main.view.sep2", "main", "menubar", "Görünüm", kind="separator", order=70),
        MenuItemSpec("main.view.refresh", "main", "menubar", "Görünüm", label="Klasörü Yenile", shortcut="<F5>", accelerator="F5", handler_attr="refresh_current_folder", description="Aktif klasör içeriğini yeniler.", order=80),

        # --- Araçlar ---
        MenuItemSpec("main.tools.advanced_search", "main", "menubar", "Araçlar", label="Gelişmiş Arama...", shortcut="<Control-Shift-F>", accelerator="Ctrl+Shift+F", handler_attr="open_advanced_search_dialog", description="Disk ve USB'lerde dosya/içerik araması yapar.", order=10),
        MenuItemSpec("main.tools.properties", "main", "menubar", "Araçlar", label="Seçili Dosya Özellikleri", handler_attr="show_file_properties", description="Seçili dosya veya klasörün ayrıntılı özelliklerini gösterir.", order=12),
        # MenuItemSpec("main.tools.sep1", "main", "menubar", "Araçlar", kind="separator", order=20),

        MenuItemSpec("main.tools.new_profile", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Yeni Yedekleme Profili", handler_attr="open_new_profile_dialog", description="Yeni bir yedekleme profili oluşturur.", order=20),
        MenuItemSpec("main.tools.edit_profile", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Profili Düzenle", handler_attr="open_edit_profile_dialog", description="Seçili yedekleme profilini düzenleme penceresini açar.", order=22),
        MenuItemSpec("main.tools.delete_profile", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Profili Sil", handler_attr="delete_current_profile", description="Seçili yedekleme profilini onay alarak siler.", order=24),        
        MenuItemSpec("main.tools.sep2", "main", "menubar", "Araçlar",  submenu_path=("Yedekleme İşlemleri",), kind="separator", order=30),
        MenuItemSpec("main.tools.analyze", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Analiz Et", handler_attr="start_analysis", toolbar_ids=("analyze_btn",), description="Aktif profil veya seçili öğeler için yedekleme analizini başlatır.", order=40),
        MenuItemSpec("main.tools.batch_analysis", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Toplu Analiz...", handler_attr="open_batch_analysis_dialog", description="Birden fazla profili tek seferde analiz eder.", order=42),
        MenuItemSpec("main.tools.rule_based_analysis", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Kural Bazında Analiz Yap...", handler_attr="open_rule_based_analysis_dialog", description="Aktif profili kural bazında seçerek analiz eder.", order=43),
        MenuItemSpec("main.tools.backup", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Yedekle", handler_attr="start_copy_from_analysis", toolbar_ids=("copy_btn",), description="Analiz sonucunda seçilen dosyaların yedekleme işlemini başlatır.", order=44),
        MenuItemSpec("main.tools.restore", "main", "menubar", "Araçlar", submenu_path=("Yedekleme İşlemleri",), label="Geri Dön / Versiyon Geçmişi", handler_attr="open_restore_dialog", toolbar_ids=("restore_btn",), description="Yedeklenen dosyaların önceki sürümlerini görüntüler.", order=46),

        # MenuItemSpec("main.tools.restore", "main", "menubar", "Araçlar", label="Geri Dön / Versiyon Geçmişi", handler_attr="open_restore_dialog", toolbar_ids=("restore_btn",), description="Yedeklenen dosyaların önceki sürümlerini görüntüler.", order=60),
        MenuItemSpec("main.tools.sep3", "main", "menubar", "Araçlar", kind="separator", order=70),
        # MenuItemSpec("main.tools.export_profiles", "main", "menubar", "Araçlar", label="Profilleri Dışa Aktar (JSON)...", handler_attr="export_profiles_json_action", description="Yedekleme profillerini JSON olarak kaydeder.", order=80),
        # MenuItemSpec("main.tools.import_profiles", "main", "menubar", "Araçlar", label="Profilleri İçe Aktar (JSON)...", handler_attr="import_profiles_json_action", description="JSON dosyasından yedekleme profillerini yükler.", order=90),
        MenuItemSpec("main.tools.paste_path", "main", "menubar", "Araçlar", label="Panodaki Yola Git", shortcut="<Control-v>", accelerator="Ctrl+V", handler_attr="paste_path_from_clipboard", description="Panodaki geçerli klasör yoluna gider.", order=110),

        # --- Editörler ---
        MenuItemSpec("main.editors.python", "main", "menubar", "Editörler", label="Python Editör", handler_attr="open_python_editor_dialog", description="Yerleşik Python kod editörünü açar.", order=10),
        MenuItemSpec("main.editors.markdown", "main", "menubar", "Editörler", label="Markdown (MD) Editör", handler_attr="open_markdown_editor_dialog", description="Yerleşik Markdown editörünü açar.", order=20),
        MenuItemSpec("main.editors.json", "main", "menubar", "Editörler", label="JSON Editör", handler_attr="open_json_editor_dialog", description="Yerleşik JSON editörünü açar.", order=30),
        MenuItemSpec("main.editors.html", "main", "menubar", "Editörler", label="HTML Editör", handler_attr="open_html_editor_dialog", description="İki bölmeli canlı önizlemeli HTML editörünü açar.", order=40),

        # --- Yardım ---
        MenuItemSpec("main.help.detailed", "main", "menubar", "Yardım", label="Detay Yardım", handler_attr="open_detailed_help_html", description="Detaylı kullanım kılavuzunu tarayıcıda açar.", order=10),
        MenuItemSpec("main.help.shortcuts", "main", "menubar", "Yardım", label="Klavye Kısayolları Rehberi", shortcut="<F1>", accelerator="F1", handler_attr="open_shortcuts_dialog", description="Klavye kısayolları rehberini açar.", order=20),
        MenuItemSpec("main.help.log", "main", "menubar", "Yardım", label="Hata Günlüğünü Aç (ib_app.log)", handler_attr="open_app_log_file", description="Uygulama günlük dosyasını açar.", order=30),
        MenuItemSpec("main.help.sep1", "main", "menubar", "Yardım", kind="separator", order=40),
        MenuItemSpec("main.help.about", "main", "menubar", "Yardım", label="Program Hakkında", handler_attr="show_about_dialog", description="Sürüm ve geliştirici bilgilerini gösterir.", order=50),

        # --- Sağ Tık: Dosya Listesi ---
        MenuItemSpec("main.ctx.file.edit_py", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Python Düzenle", linked_item_id="main.editors.python", visible_when=lambda _w, c: c.is_single_file and c.ext in (".py", ".pyw"), command_factory=lambda w, c: (lambda it=c.first: open_python_item_in_editor(w, it)), description="Seçili Python dosyasını yerleşik editörde açar.", order=10),
        MenuItemSpec("main.ctx.file.edit_md", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="MD Düzenle", linked_item_id="main.editors.markdown", visible_when=lambda _w, c: c.is_single_file and c.ext in (".md", ".markdown"), command_factory=lambda w, c: (lambda it=c.first: open_markdown_item_in_editor(w, it, read_only=False)), description="Seçili Markdown dosyasını düzenleme modunda açar.", order=20),
        MenuItemSpec("main.ctx.file.view_md", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="MD Göster", visible_when=lambda w, c: c.is_single_file and c.ext in (".md", ".markdown") and _is_preview_closed(w, c), command_factory=lambda w, c: (lambda it=c.first: open_markdown_item_in_editor(w, it, read_only=True)), description="Seçili Markdown dosyasını salt-okunur görüntüler.", order=25),
        MenuItemSpec("main.ctx.file.md_to_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="PDF Olarak Kaydet", visible_when=lambda _w, c: c.is_single_file and c.ext in (".md", ".markdown"), command_factory=lambda w, c: (lambda it=c.first: convert_md_item_to_pdf_ui(w, it)), description="Markdown belgesini PDF dosyasına dönüştürür.", order=27),
        MenuItemSpec("main.ctx.file.edit_json", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="JSON Düzenle", linked_item_id="main.editors.json", visible_when=lambda _w, c: c.is_single_file and c.ext in (".json", ".jsonl", ".ndjson"), command_factory=lambda w, c: (lambda it=c.first: open_json_item_in_editor(w, it)), description="Seçili JSON dosyasını yerleşik editörde açar.", order=30),
        MenuItemSpec("main.ctx.file.edit_html", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="HTML Düzenle", linked_item_id="main.editors.html", visible_when=_is_single_html_file, command_factory=lambda w, c: (lambda it=c.first: open_html_item_in_editor(w, it, read_only=False)), description="Seçili HTML dosyasını yerleşik HTML editörde açar.", order=32),
        MenuItemSpec("main.ctx.file.view_docx", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Göster (Word Okuyucu)", visible_when=lambda _w, c: c.is_single_file and c.ext == ".docx", command_factory=lambda w, c: (lambda it=c.first: open_docx_item_in_viewer(w, it)), description="Word (.docx) belgesini yerleşik okuyucuda açar.", order=40),
        MenuItemSpec("main.ctx.file.docx_to_udf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="UDF (.udf) Olarak Dönüştür...", visible_when=lambda _w, c: c.is_single_file and c.ext == ".docx", command_factory=lambda w, c: (lambda it=c.first: convert_docx_item_to_udf_ui(w, it)), description="Word belgesini UDF (.udf) formatına dönüştürür.", order=45),
        MenuItemSpec("main.ctx.file.docx_to_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="PDF Olarak Kaydet", visible_when=lambda _w, c: c.is_single_file and c.ext == ".docx", command_factory=lambda w, c: (lambda it=c.first: convert_docx_item_to_pdf_ui(w, it)), description="Word belgesini MS Word olmadan PDF dosyasına dönüştürür.", order=46),
        MenuItemSpec("main.ctx.file.html_to_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="PDF Olarak Kaydet", visible_when=_is_single_html_file, command_factory=lambda w, c: (lambda it=c.first: convert_html_item_to_pdf_ui(w, it)), description="HTML belgesini PDF dosyasına dönüştürür.", order=48),
        MenuItemSpec("main.ctx.file.view_udf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Göster (UDF Okuyucu)", visible_when=lambda _w, c: c.is_single_file and c.ext == ".udf", command_factory=lambda w, c: (lambda it=c.first: open_udf_item_in_viewer(w, it)), description="UDF (.udf) belgesini yerleşik okuyucuda açar.", order=50),
        MenuItemSpec("main.ctx.file.udf_to_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="PDF olarak Kaydet", visible_when=lambda _w, c: c.is_single_file and c.ext == ".udf", command_factory=lambda w, c: (lambda it=c.first: convert_udf_item_to_pdf_ui(w, it)), description="UDF belgesini PDF dosyasına dönüştürür.", order=55),
        MenuItemSpec("main.ctx.file.view_image", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Göster (Görsel İnceleyici)", visible_when=_is_single_image_file, command_factory=lambda w, c: (lambda it=c.first: open_image_item_in_viewer(w, it)), description="Seçili görüntü dosyasını yerleşik Görsel İnceleyici penceresinde açar.", order=56),
        MenuItemSpec("main.ctx.file.image_convert", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Farklı Biçime Dönüştür...", visible_when=_is_single_image_file, command_factory=lambda w, c: (lambda it=c.first: convert_image_item_format_ui(w, it)), description="Seçili görseli başka bir görsel biçimine veya PDF'e dönüştürür.", order=57),
        MenuItemSpec("main.ctx.file.image_ocr_txt", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Metne Çevir (OCR .txt)...", visible_when=_is_single_image_file, command_factory=lambda w, c: (lambda it=c.first: convert_image_item_to_txt_ocr_ui(w, it)), description="Görsel üzerindeki metni Türkçe OCR ile .txt dosyasına kaydeder.", order=58),
        MenuItemSpec("main.ctx.file.images_to_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Görsellerden PDF Oluştur...", label_fn=lambda _w, c: f"Görsellerden PDF Oluştur ({c.count})...", visible_when=_is_multi_image_files, command_factory=lambda w, c: (lambda items=c.selected_items: convert_images_items_to_pdf_ui(w, items)), description="Seçili görselleri tek bir A4 PDF dosyasında birleştirir.", order=59),
        MenuItemSpec("main.ctx.file.view_pdf", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Göster (PDF Okuyucu)", visible_when=lambda _w, c: c.is_single_file and c.ext == ".pdf", command_factory=lambda w, c: (lambda it=c.first: open_pdf_item_in_viewer(w, it)), description="PDF belgesini yerleşik okuyucuda açar.", order=60),
        MenuItemSpec("main.ctx.file.merge_pdfs", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="PDF'leri Birleştir...", label_fn=lambda _w, c: f"PDF'leri Birleştir ({c.count})...", visible_when=_is_multi_pdf_files, command_factory=lambda w, c: (lambda items=c.selected_items: merge_selected_pdf_items_ui(w, items)), description="Seçili PDF dosyalarını tek bir PDF dosyasında birleştirir.", order=61),
        MenuItemSpec("main.ctx.file.play_audio", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Oynat (Ses Oynatıcı)", visible_when=_is_single_audio_file, command_factory=lambda w, c: (lambda it=c.first: w.play_audio_item_from_explorer(it)), description="Seçili ses dosyasını yerleşik Ses Oynatıcı ile arka planda oynatır.", order=62),
        MenuItemSpec("main.ctx.file.enqueue_audio", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Şarkı Kuyruğuna Ekle", label_fn=lambda _w, c: f"Şarkı Kuyruğuna Ekle ({c.count})" if c.count > 1 else "Şarkı Kuyruğuna Ekle", visible_when=_can_enqueue_audio, command_factory=lambda w, c: (lambda items=c.selected_items: w.enqueue_selected_audio_items(items)), description="Seçili ses dosyalarını mevcut parça bittikten sonra çalınmak üzere kuyruğa ekler.", order=63),
        MenuItemSpec("main.ctx.file.enqueue_all_audio", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Bütün Ses Dosyalarını Kuyruğa Al", visible_when=_can_enqueue_all_folder_audio, handler_attr="enqueue_all_folder_audio_items", description="Aktif klasördeki ses dosyalarını kuyruğa alır; oynatma kapalıysa otomatik başlatır.", order=64),
        MenuItemSpec("main.ctx.file.sep1", "main", "context", "Dosya Listesi", context_menu_id="file_list", kind="separator", order=65),
        MenuItemSpec("main.ctx.file.analyze", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Seçilenleri Analiz Et", linked_item_id="main.tools.analyze", visible_when=_no_active_profile, handler_attr="start_analysis", description="Seçili öğeler için yedekleme analizi başlatır.", order=70),
        MenuItemSpec("main.ctx.file.add_folder_profile", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Klasörü Profile Ekle", handler_attr="add_selected_folder_to_profile", description="Aktif veya seçili klasörü profile kural olarak ekler.", order=80),
        MenuItemSpec("main.ctx.file.add_items_profile", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Seçili Öğeyi Profile Ekle...", label_fn=lambda _w, c: f"Seçilen Dosyaları Profile Ekle ({c.count})..." if c.count > 1 else "Seçili Öğeyi Profile Ekle...", visible_when=lambda _w, c: c.count >= 1, command_factory=lambda w, _c: getattr(w, "add_selected_items_to_profile", getattr(w, "add_selected_folder_to_profile", None)), description="Seçili dosya veya klasörleri profile ekler.", order=90),
        MenuItemSpec("main.ctx.file.versions", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Yedek Versiyonları / Geri Dön", linked_item_id="main.tools.restore", handler_attr="open_selected_file_versions", description="Seçili dosyanın önceki yedek sürümlerini açar.", order=100),
        MenuItemSpec("main.ctx.file.rename", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="Yeniden Adlandır", visible_when=lambda _w, c: c.is_single, handler_attr="rename_selected_item", description="Seçili dosya veya klasörü yeniden adlandırır.", order=110),
        MenuItemSpec("main.ctx.file.delete", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="Sil", visible_when=lambda _w, c: c.count >= 1, handler_attr="delete_selected_files", description="Seçili dosya veya klasörleri onay alarak siler.", order=120),
        MenuItemSpec("main.ctx.file.clip_copy", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="📋 Kopyala", accelerator="Ctrl+C", visible_when=_can_clip_copy_cut_file, handler_attr="copy_selected_to_clipboard", description="Seçili yerel dosya/klasörleri Windows panosuna kopyalar.", order=124),
        MenuItemSpec("main.ctx.file.clip_cut", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="✂️ Kes", accelerator="Ctrl+X", visible_when=_can_clip_copy_cut_file, handler_attr="cut_selected_to_clipboard", description="Seçili yerel dosya/klasörleri Windows panosuna keser.", order=126),
        MenuItemSpec("main.ctx.file.clip_paste", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="📥 Yapıştır", label_fn=_clip_paste_file_label, accelerator="Ctrl+V", visible_when=_can_clip_paste_file, command_factory=_clip_paste_file_command, description="Windows panosundaki dosya/klasörleri aktif veya seçili yerel klasöre yapıştırır.", order=128),
        MenuItemSpec("main.ctx.file.copy", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="Klasöre Kopyala...", visible_when=lambda _w, c: c.count >= 1 and not c.has_folder, handler_attr="copy_selected_files", description="Seçili dosyaları seçilecek hedef klasöre kopyalar.", order=130),
        MenuItemSpec("main.ctx.file.move", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="Taşı", visible_when=lambda _w, c: c.count >= 1 and not c.has_folder, handler_attr="move_selected_files", description="Seçili dosyaları başka klasöre taşır.", order=140),
        MenuItemSpec("main.ctx.file.ops_sep", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), kind="separator", order=145),
        MenuItemSpec("main.ctx.file.compress", "main", "context", "Dosya Listesi", context_menu_id="file_list", submenu_path=("Dosya İşlemleri",), label="Sıkıştır", visible_when=lambda _w, c: c.is_multi and not c.has_folder, handler_attr="compress_selected_items", description="Seçili dosyaları arşiv olarak sıkıştırır.", order=150),
        MenuItemSpec("main.ctx.file.sep2", "main", "context", "Dosya Listesi", context_menu_id="file_list", kind="separator", order=160),
        MenuItemSpec("main.ctx.file.properties", "main", "context", "Dosya Listesi", context_menu_id="file_list", label="Özellikler", label_fn=lambda _w, c: f"Seçili Öğelerin Özellikleri ({c.count})" if c.count > 1 else "Özellikler", linked_item_id="main.tools.properties", handler_attr="show_file_properties", description="Seçili öğelerin özelliklerini görüntüler.", order=170),

        # --- Sağ Tık: Klasör Ağacı ---
        MenuItemSpec("main.ctx.tree.add_profile", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", label="Klasörü Profile Ekle", command_factory=lambda w, c: (lambda p=c.extra.get("tree_parts", []): w.add_selected_folder_to_profile(override_parts=p)), description="Ağaçta seçili klasörü profile kural olarak ekler.", order=10),
        MenuItemSpec("main.ctx.tree.clip_copy", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", label="📋 Kopyala", accelerator="Ctrl+C", visible_when=_can_clip_tree_folder, command_factory=lambda w, c: (lambda p=c.extra.get("tree_parts", []): w.copy_or_cut_tree_folder_to_clipboard(p, is_cut=False)), description="Seçili yerel/USB klasörünü Windows panosuna kopyalar.", order=12),
        MenuItemSpec("main.ctx.tree.clip_cut", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", label="✂️ Kes", accelerator="Ctrl+X", visible_when=_can_clip_tree_folder, command_factory=lambda w, c: (lambda p=c.extra.get("tree_parts", []): w.copy_or_cut_tree_folder_to_clipboard(p, is_cut=True)), description="Seçili yerel/USB klasörünü Windows panosuna keser.", order=14),
        MenuItemSpec("main.ctx.tree.clip_paste", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", label="📥 Yapıştır", label_fn=_clip_tree_paste_label, accelerator="Ctrl+V", visible_when=_can_clip_tree_paste, command_factory=lambda w, c: (lambda p=c.extra.get("tree_parts", []): w.paste_from_clipboard(target_dir=w._resolve_tree_parts_local_dir(p))), description="Windows panosundaki dosya/klasörleri bu klasöre yapıştırır.", order=16),
        MenuItemSpec("main.ctx.tree.sep1", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", kind="separator", order=20),
        MenuItemSpec("main.ctx.tree.properties", "main", "context", "Klasör Ağacı", context_menu_id="folder_tree", label="Özellikler", linked_item_id="main.tools.properties", command_factory=lambda w, c: (lambda p=c.extra.get("tree_parts", []): w.show_tree_folder_properties(p)), description="Ağaçta seçili klasörün özelliklerini açar.", order=30),

        # --- Sağ Tık: Analiz Butonu ---
        MenuItemSpec("main.ctx.analyze.rule_based", "main", "context", "Analiz Butonu", context_menu_id="analyze_btn", label="Kural Bazında Analiz Yap...", linked_item_id="main.tools.rule_based_analysis", visible_when=_has_active_profile, handler_attr="open_rule_based_analysis_dialog", description="Aktif profili kural bazında seçerek analiz eder.", order=10),
        MenuItemSpec("main.ctx.analyze.batch", "main", "context", "Analiz Butonu", context_menu_id="analyze_btn", label="Toplu Analiz...", linked_item_id="main.tools.batch_analysis", handler_attr="open_batch_analysis_dialog", description="Çoklu profil toplu analiz penceresini açar.", order=20),
        MenuItemSpec("main.ctx.analyze.sep1", "main", "context", "Analiz Butonu", context_menu_id="analyze_btn", kind="separator", order=30),
        MenuItemSpec("main.ctx.analyze.summary", "main", "context", "Analiz Butonu", context_menu_id="analyze_btn", label="Son Toplu Analiz Özeti", label_fn=lambda w, _c: "Son Kural Bazlı Analiz Özeti" if (getattr(w, "last_analysis_summary", None) or {}).get("is_single_profile_rule_batch") else "Son Toplu Analiz Özeti", visible_when=_has_batch_summary, command_factory=lambda w, _c: (lambda s=w.last_analysis_summary: w.open_batch_analysis_summary_dialog(s)), description="Son toplu analiz özetini yeniden açar.", order=40),

        # --- Sağ Tık: Yer İmleri ---
        MenuItemSpec("main.ctx.bookmark.rename", "main", "context", "Yer İmleri", context_menu_id="bookmarks", label="Yeniden Adlandır", command_factory=lambda _w, c: (lambda b=c.extra.get("bar"), i=c.extra.get("idx", -1): b.rename_bookmark(i)), description="Yer imi adını değiştirir.", order=10),
        MenuItemSpec("main.ctx.bookmark.color", "main", "context", "Yer İmleri", context_menu_id="bookmarks", label="Rengini Değiştir", command_factory=lambda _w, c: (lambda b=c.extra.get("bar"), i=c.extra.get("idx", -1): b.change_bookmark_color(i)), description="Yer imi rengini değiştirir.", order=20),
        MenuItemSpec("main.ctx.bookmark.remove", "main", "context", "Yer İmleri", context_menu_id="bookmarks", label="Yer İminden Kaldır", command_factory=lambda _w, c: (lambda b=c.extra.get("bar"), i=c.extra.get("idx", -1): b.remove_bookmark(i)), description="Yer imini çubuktan kaldırır.", order=30),

        # --- Sağ Tık: Profil Seçimi ---
        MenuItemSpec("main.ctx.profile.new", "main", "context", "Profil Seçimi", context_menu_id="profile_combo", label="Yeni Yedekleme Profili...", linked_item_id="main.tools.new_profile", handler_attr="open_new_profile_dialog", description="Yeni bir yedekleme profili oluşturur.", order=10),
        MenuItemSpec("main.ctx.profile.edit", "main", "context", "Profil Seçimi", context_menu_id="profile_combo", label="Profili Düzenle...", linked_item_id="main.tools.edit_profile", state_fn=lambda w, c: "normal" if _has_active_profile(w, c) else "disabled", handler_attr="open_edit_profile_dialog", description="Seçili yedekleme profilini düzenleme penceresini açar.", order=20),
        MenuItemSpec("main.ctx.profile.delete", "main", "context", "Profil Seçimi", context_menu_id="profile_combo", label="Profili Sil", linked_item_id="main.tools.delete_profile", state_fn=lambda w, c: "normal" if _has_active_profile(w, c) else "disabled", handler_attr="delete_current_profile", description="Seçili yedekleme profilini onay alarak siler.", order=30),
    ])

    cat.register_items(items, replace=True)
    return cat
