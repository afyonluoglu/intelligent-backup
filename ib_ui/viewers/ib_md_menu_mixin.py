"""Markdown Görüntüleyici/Editör penceresi için üst menü çubuğu, yeni belge/dosya açma ve kısayol yardım Mixin'i."""

import os
import threading
import tkinter as tk
from tkinter import Menu, filedialog, messagebox
from typing import TYPE_CHECKING, Any
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path
from ib_ui.viewers.ib_markdown_editor_mixin import PROTECTED_MD_CONTEXTS, detect_md_source_context
from ib_ui.viewers.ib_markdown_renderer import ALERT_STYLES, render_markdown_to_text
from ib_ui.viewers.ib_md_insert_mixin import MD_CALLOUT_TYPES, MD_CODE_LANGUAGES
from ib_ui.viewers.ib_md_productivity import MD_TEMPLATE_LABELS
from ib_ui.viewers.ib_rich_clipboard import build_markdown_preview_rich_html, copy_rich_html_to_clipboard


def open_markdown_item_in_editor(app, item_data, read_only=None):
    """Ana pencere sağ tablosundan seçilen Markdown dosyasını (yerel veya MTP) MD Editöründe önizleme/viewer modunda açar."""
    from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

    if not item_data or item_data.get("is_folder"):
        return False
    name = str(item_data.get("name") or "")
    if not name.lower().endswith((".md", ".markdown")):
        return False

    local_path = item_data.get("full_path") or resolve_app_local_file_path(app, name)
    if local_path and os.path.isfile(local_path):
        src_ctx = detect_md_source_context(local_path)
        MarkdownViewerDialog(app, local_path, item_data, read_only=read_only, source_context=src_ctx)
        return True

    device = getattr(app, "current_device", None)
    if device and device.get("type") == "MTP":
        folder_parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"⏳ MTP Markdown dosyası açılıyor: {name}")

        def _mtp_worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(device, folder_parts, name, get_session_preview_dir())
                if not tmp_path or not os.path.isfile(tmp_path):
                    raise RuntimeError("MTP dosyası geçici klasöre aktarılamadı.")
                app.after(
                    0,
                    lambda p=tmp_path: MarkdownViewerDialog(
                        app, p, item_data, read_only=True, source_context="mtp_temp"
                    ),
                )
            except Exception as exc:
                app.after(
                    0,
                    lambda err=str(exc): messagebox.showerror(
                        "Açma Hatası", f"MTP Markdown dosyası açılamadı:\n{err}", parent=app
                    ),
                )

        threading.Thread(target=_mtp_worker, daemon=True).start()
        return True

    messagebox.showwarning("Dosya Bulunamadı", f"Dosya yerel diskte bulunamadı:\n{name}", parent=app)
    return False


def open_session_notes_editor(parent, db, session_id, profile_name="", session_dt="", on_saved_cb=None, force_preview=False):
    """Belirtilen yedekleme oturumu için veritabanı tabanlı Markdown açıklama penceresini (önizleme/düzenleme) açar."""
    from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

    if not db or not session_id:
        messagebox.showwarning("Oturum Hazır Değil", "Henüz kaydedilmiş bir yedekleme oturumu bulunamadı.", parent=parent)
        return None

    existing_md = db.get_session_notes(session_id)
    prof_disp = (profile_name or "").strip() or "Manuel Yedek"
    dt_disp = (session_dt or "").replace("T", " ").strip()
    doc_title = f"Yedek Açıklaması — {prof_disp}" + (f" ({dt_disp})" if dt_disp else f" (#{int(session_id)})")

    def _save_to_db(new_md):
        ok = db.save_session_notes(session_id, new_md)
        if ok and callable(on_saved_cb):
            on_saved_cb(new_md)
        return ok

    return MarkdownViewerDialog(
        parent,
        file_path=None,
        content=existing_md,
        document_title=doc_title,
        read_only=True if force_preview else bool(existing_md.strip()),
        source_context="database",
        on_save_callback=_save_to_db,
    )


class MarkdownMenuMixin:
    """MarkdownViewerDialog için Python Editör uyumlu üst menü çubuğu ve Dosya akışı metotlarını sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def copy_rich_for_word(self, _event=None):
        """Biçimli Markdown görünümündeki seçimi (veya tüm belgeyi) Word uyumlu açık sayfa HTML'i olarak panoya kopyalar."""
        if getattr(self, "read_only", True) and not getattr(self, "raw_mode", False):
            html_frag, plain_txt, is_partial = build_markdown_preview_rich_html(
                self.doc_text, base_size=self.base_size, use_selection=True
            )
        else:
            tb = getattr(self.doc_text, "_textbox", self.doc_text)
            raw_sel = ""
            is_partial = False
            try:
                raw_sel = tb.get("sel.first", "sel.last")
                if raw_sel:
                    is_partial = True
            except tk.TclError:
                raw_sel = ""
            md_src = raw_sel if is_partial else self.get_content()
            tmp_tb = tk.Text(self)
            try:
                base_d = getattr(self, "base_dir", "") or (
                    os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
                )
                render_markdown_to_text(
                    tmp_tb, md_src, base_size=self.base_size, base_dir=base_d, img_max_w=520
                )
                html_frag, plain_txt, _ = build_markdown_preview_rich_html(
                    tmp_tb, base_size=self.base_size, use_selection=False
                )
            finally:
                try:
                    tmp_tb.destroy()
                except Exception:
                    pass

        if not plain_txt and not html_frag:
            return "break"
        ok, err = copy_rich_html_to_clipboard(html_frag, plain_txt, tk_widget=self)
        if ok:
            msg = (
                "🎨 Seçim Word / Yazdırma biçimiyle panoya kopyalandı."
                if is_partial
                else "🎨 Belgenin tamamı Word / Yazdırma biçimiyle panoya kopyalandı."
            )
            self._set_status_notice(msg)
        else:
            self._set_status_notice(f"⚠️ Yalnızca düz metin kopyalandı ({err})")
        return "break"

    def _get_menu_manager(self):
        """Markdown editörü penceresi için bağlı MenuManager örneğini döndürür."""
        from ib_core.ib_menu_manager import get_menu_manager

        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            return mgr
        parent = getattr(self, "parent_app", None)
        mgr = getattr(parent, "menu_manager", None) or getattr(
            getattr(parent, "app_ref", None), "menu_manager", None
        )
        if mgr is None:
            mgr = get_menu_manager(db=getattr(self, "db", None))
        self.menu_manager = mgr
        return mgr

    def _is_md_toolbar_item_visible(self, item_id: str) -> bool:
        """Kapı 1 (salt-okunur / veritabanı / dosya durumu) AND Kapı 2 (kullanım modu) ile toolbar görünürlüğünü belirler."""
        is_ro = bool(getattr(self, "read_only", True))
        is_prot = bool(getattr(self, "is_protected_context", False))
        is_dirty = bool(getattr(self, "is_dirty", False))
        has_file = bool(getattr(self, "file_path", ""))
        if item_id == "md.file.save" and (is_prot or (is_ro and not is_dirty)):
            return False
        if item_id == "md.view.raw_mode" and not is_ro:
            return False
        if item_id == "md.file.open_folder" and not has_file:
            return False
        if item_id.startswith(("md.format.", "md.insert.")) and is_ro:
            return False
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None and not mgr.is_enabled(item_id):
            return False
        return True

    def _bind_md_toolbar_widgets(self):
        """Markdown Editörü üst çubuk ve biçimlendirme çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = self._get_menu_manager()
        top_bindings = (
            ("md.file.toggle_mode", "edit_mode_btn"),
            ("md.file.save", "save_btn"),
            ("md.view.toc", "toc_btn"),
            ("md.view.split_preview", "split_btn"),
            ("md.view.raw_mode", "mode_btn"),
            ("md.file.open_folder", "folder_btn"),
            ("md.file.save_as", "export_btn"),
            ("md.edit.copy_all", "btn_copy"),
            ("md.file.preview_browser", "browser_btn"),
            ("md.file.close", "btn_close"),
        )
        for item_id, attr_name in top_bindings:
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget)
        for btn, item_id in getattr(self, "_md_format_bar_items", []):
            if btn is not None and item_id:
                mgr.register_toolbar_widget(self, item_id, btn)

    def _build_md_menubar(self):
        """Aktif moda (salt-okunur / düzenleme), kaynak bağlamına ve kullanım moduna göre üst menü çubuğunu oluşturur."""
        from ib_core.ib_menu_catalog_editors import register_md_editor_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_md_editor_catalog(mgr.catalog)
        builder = MenuBuilder(manager=mgr, catalog=mgr.catalog)
        menubar, groups = builder.build_menubar(
            self, "md_editor", theme_dict=get_theme(), attach_to_window=True
        )
        self.menubar = menubar
        self.file_menu = groups.get("Dosya")
        self.edit_menu = groups.get("Düzen")
        self.format_menu = groups.get("Biçim")
        self.insert_menu = groups.get("Ekle")
        self.view_menu = groups.get("Görünüm")
        self.tools_menu = groups.get("Araçlar")
        self.help_menu = groups.get("Yardım")

    def refresh_dynamic_menus(self):
        """Kullanım modu veya görünüm ayarı değiştiğinde açık Markdown Editörü penceresini canlı yeniler."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._build_md_menubar()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            mgr.toolbar_binder.apply_to_window(self, self._is_md_toolbar_item_visible)

    def _confirm_discard_or_save_changes(self, action_title):
        """Kaydedilmemiş değişiklik varsa kullanıcıya Kaydet / Kaydetme / İptal sorusu yöneltir."""
        if not getattr(self, "is_dirty", False):
            return True
        disp_name = self._get_document_display_name()
        ans = messagebox.askyesnocancel(
            action_title,
            f"'{disp_name}' belgesinde kaydedilmemiş değişiklikler var.\n\n"
            "Devam etmeden önce kaydetmek ister misiniz?",
            icon="warning",
            parent=self,
        )
        if ans is None:
            return False
        if ans is True:
            return bool(self.save_document())
        return True

    def new_document(self, _event=None):
        """Yeni boş bir yerel Markdown belgesi oluşturup düzenleme modunda açar (Ctrl+N); veritabanı oturumunda kapalıdır."""
        if getattr(self, "source_context", "local") == "database" and not getattr(self, "file_path", ""):
            return "break"
        if not self._confirm_discard_or_save_changes("Yeni Belge"):
            return "break"
        self.file_path = ""
        self.base_dir = ""
        self.document_title = "Yeni Markdown Belgesi"
        self.on_save_callback = None
        self.item_data = {}
        self.diff_line_tags = {}
        self.source_context = "local"
        self.is_protected_context = False
        self.read_only = False
        self.raw_mode = True
        self.was_saved = False
        self.saved_content = None
        self._last_prompted_external_sig = None
        self._load_initial_content(initial_content="")
        self.render_document()
        self._refresh_mode_ui()
        self._set_status_notice("🆕 Yeni boş Markdown belgesi oluşturuldu")
        self.doc_text.focus_set()
        return "break"

    def load_file_from_path(self, target_path):
        """Verilen yerel Markdown dosyasını pencereye yükler ve bağlamını günceller."""
        norm_p = os.path.normpath(target_path)
        self.file_path = norm_p
        self.base_dir = os.path.dirname(norm_p)
        self.document_title = ""
        self.on_save_callback = None
        self.item_data = {"name": os.path.basename(norm_p)}
        self.diff_line_tags = {}
        self.source_context = detect_md_source_context(norm_p)
        self.is_protected_context = self.source_context in PROTECTED_MD_CONTEXTS
        if self.is_protected_context:
            self.read_only = True
        self.raw_mode = not self.read_only
        self._last_prompted_external_sig = None
        self._load_initial_content(initial_content=None)
        self.render_document()
        self._refresh_mode_ui()
        self._set_status_notice(f"📂 Açıldı: {os.path.basename(norm_p)}")
        return True

    def open_markdown_file(self, _event=None):
        """Dosya seçme diyaloğuyla diskten bir Markdown dosyasını açar (Ctrl+O); veritabanı oturumunda kapalıdır."""
        if getattr(self, "source_context", "local") == "database" and not getattr(self, "file_path", ""):
            return "break"
        if not self._confirm_discard_or_save_changes("Dosya Aç"):
            return "break"
        chosen = filedialog.askopenfilename(
            parent=self,
            title="Markdown Dosyası Aç",
            filetypes=[("Markdown Dosyaları", "*.md *.markdown"), ("Metin Dosyaları", "*.txt"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen:
            return "break"
        self.load_file_from_path(chosen)
        return "break"

    def show_md_shortcuts_info(self, _event=None):
        """Markdown sözdizimi kopya kağıdı ve klavye kısayolları penceresini açar (F1)."""
        self.open_md_cheatsheet_dialog()
        return "break"
