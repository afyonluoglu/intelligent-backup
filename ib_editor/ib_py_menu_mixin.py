import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import Menu, messagebox
from typing import TYPE_CHECKING, Any, cast
import webbrowser
import customtkinter as ctk
import pythoncom
import win32com.client
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir

EDITOR_HELP_FILENAME = "ib_edit_yardim.html"


def _resolve_local_file_path_for_app(app, item_name):
    """Ana uygulamadaki aktif yerel/USB klasörden seçili dosyanın tam yerel yolunu merkezi yardımcı ile çözümler."""
    from ib_core.ib_safety_utils import resolve_app_local_file_path
    return resolve_app_local_file_path(app, item_name)


def open_python_item_in_editor(app, item_data, read_only=None):
    """Ana pencere sağ tablosundan seçilen Python dosyasını (yerel veya MTP) Python Editöründe (isteğe bağlı salt-okunur/viewer modunda) açar."""
    from ib_editor.ib_py_editor_dialog import PyEditorDialog, detect_source_context

    if not item_data or item_data.get("is_folder"):
        return False
    name = str(item_data.get("name") or "")
    if not name.lower().endswith((".py", ".pyw")):
        return False

    local_path = item_data.get("full_path") or _resolve_local_file_path_for_app(app, name)
    if local_path and os.path.isfile(local_path):
        src_ctx = detect_source_context(local_path)
        PyEditorDialog(app, local_path, item_data, read_only=read_only, source_context=src_ctx)
        return True

    device = getattr(app, "current_device", None)
    if device and device.get("type") == "MTP":
        folder_parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"⏳ MTP dosyası editör için indiriliyor: {name}")

        def _mtp_worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(device, folder_parts, name, get_session_preview_dir())
                if not tmp_path or not os.path.isfile(tmp_path):
                    raise RuntimeError("MTP dosyası geçici klasöre aktarılamadı.")
                app.after(0, lambda p=tmp_path: PyEditorDialog(app, p, item_data, source_context="mtp_temp"))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=str(exc): messagebox.showerror(
                        "Açma Hatası", f"MTP Python dosyası editörde açılamadı:\n{err}", parent=app
                    ),
                )

        threading.Thread(target=_mtp_worker, daemon=True).start()
        return True

    messagebox.showwarning("Dosya Bulunamadı", f"Dosya yerel diskte bulunamadı:\n{name}", parent=app)
    return False


class PyEditorMenuMixin:
    """Python editörü için tam kapsamlı üst menü çubuğunu ve F1 tarayıcı yardım açıcısını sağlayan Mixin."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _get_menu_manager(self):
        """Editör penceresi için bağlı MenuManager örneğini döndürür."""
        from ib_core.ib_menu_manager import MenuManager, get_menu_manager

        mgr = getattr(self, "menu_manager", None)
        if isinstance(mgr, MenuManager):
            return mgr
        parent = getattr(self, "parent_app", None)
        mgr = getattr(parent, "menu_manager", None)
        if not isinstance(mgr, MenuManager):
            mgr = getattr(getattr(parent, "app_ref", None), "menu_manager", None)
        if not isinstance(mgr, MenuManager):
            mgr = get_menu_manager(db=getattr(self, "db", None))
        self.menu_manager = mgr
        return mgr

    def _is_py_toolbar_item_visible(self, item_id: str) -> bool:
        """Kapı 1 (salt-okunur güvenliği) AND Kapı 2 (kullanım modu yetkisi) ile toolbar görünürlüğünü belirler."""
        is_ro = bool(getattr(self, "read_only", False))
        edit_only_ids = {
            "py.file.new", "py.file.open", "py.file.save",
            "py.run.script", "py.run.stop", "py.run.selection",
            "py.backup.live_diff", "py.view.console",
        }
        if is_ro and item_id in edit_only_ids:
            return False
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None and not mgr.is_enabled(item_id):
            return False
        return True

    def _bind_py_toolbar_widgets(self):
        """Python Editörü üst komut çubuğu düğmelerini ToolbarBinder ile ilişkilendirir."""
        mgr = self._get_menu_manager()
        file_grp = getattr(self, "_file_toolbar_group", None)
        run_grp = getattr(self, "_run_toolbar_group", None)
        bindings = (
            ("py.file.toggle_mode", "mode_btn", None),
            ("py.file.new", "tb_new_btn", file_grp),
            ("py.file.open", "tb_open_btn", file_grp),
            ("py.file.save", "save_btn", file_grp),
            ("py.run.script", "toolbar_run_btn", run_grp),
            ("py.run.stop", "toolbar_stop_btn", run_grp),
            ("py.run.selection", "toolbar_run_sel_btn", run_grp),
            ("py.run.script", "toolbar_run_mode_combo", run_grp),
            ("py.help.guide", "tb_help_btn", None),
            ("py.backup.live_diff", "tb_diff_btn", None),
            ("py.view.console", "tb_console_btn", None),
            ("py.view.outline", "tb_outline_btn", None),
            ("py.edit.find", "tb_find_btn", None),
            ("py.file.new", "_new_tab_btn", None),
        )
        for item_id, attr_name, grp in bindings:
            widget = getattr(self, attr_name, None)
            if widget is not None:
                mgr.register_toolbar_widget(self, item_id, widget, group_widget=grp)

    def _build_editor_menubar(self):
        """Aktif moda ve kullanım moduna göre MenuBuilder üzerinden üst menü çubuğunu oluşturur."""
        from ib_core.ib_menu_catalog_editors import register_py_editor_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        if not hasattr(self, "pre_save_backup_menu_var"):
            self.pre_save_backup_menu_var = tk.BooleanVar(value=bool(getattr(self, "pre_save_backup_enabled", False)))
        else:
            self.pre_save_backup_menu_var.set(bool(getattr(self, "pre_save_backup_enabled", False)))

        mgr = self._get_menu_manager()
        register_py_editor_catalog(mgr.catalog)
        builder = MenuBuilder(manager=mgr, catalog=mgr.catalog)
        menubar, groups = builder.build_menubar(
            self, "py_editor", theme_dict=get_theme(), attach_to_window=True
        )
        self.menubar = menubar
        self.file_menu = groups.get("Dosya")
        self.edit_menu = groups.get("Düzen")
        self.view_menu = groups.get("Görünüm")
        self.run_menu = groups.get("Çalıştır")
        self.backup_menu = groups.get("Yedekleme")
        self.help_menu = groups.get("Yardım")
        self._sync_backup_menu_state()

    def refresh_dynamic_menus(self):
        """Kullanım modu veya görünüm ayarı değiştiğinde açık Python Editörü penceresini canlı yeniler."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._build_editor_menubar()
        if hasattr(self, "_refresh_toolbars_for_mode"):
            self._refresh_toolbars_for_mode()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            mgr.toolbar_binder.apply_to_window(self, self._is_py_toolbar_item_visible)

    def _sync_backup_menu_state(self):
        """Yedekleme menüsündeki onay kutusu ve geçmiş sürüm karşılaştırma durumunu günceller."""
        if hasattr(self, "pre_save_backup_menu_var"):
            self.pre_save_backup_menu_var.set(bool(getattr(self, "pre_save_backup_enabled", False)))
        bmenu = getattr(self, "backup_menu", None)
        self._versions_menu_index = None
        if bmenu is not None:
            has_ver = getattr(self, "_backup_version_entry", None) is not None
            try:
                end_idx = bmenu.index("end")
                if end_idx is not None:
                    for idx in range(end_idx + 1):
                        if bmenu.type(idx) == "command" and "Yedek Sürümleriyle Karşılaştır" in str(bmenu.entrycget(idx, "label")):
                            self._versions_menu_index = idx
                            bmenu.entryconfigure(idx, state="normal" if has_ver else "disabled")
                            break
            except tk.TclError:
                pass
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()

    def open_editor_help(self, _event=None):
        """Python editörü HTML yardım belgesini (ib_edit_yardim.html) varsayılan internet tarayıcısında açar (F1)."""
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        help_path = os.path.join(base_dir, EDITOR_HELP_FILENAME)
        if not os.path.isfile(help_path):
            messagebox.showwarning(
                "Yardım Dosyası Bulunamadı",
                f"Editör yardım dosyası bulunamadı:\n{help_path}",
                parent=cast(Any, self),
            )
            return "break"
        try:
            webbrowser.open(Path(help_path).as_uri())
        except Exception as exc:
            messagebox.showerror("Yardım Açılamadı", f"Tarayıcıda yardım dosyası açılamadı:\n{exc}", parent=cast(Any, self))
        return "break"

    def _on_escape_key(self, _event=None):
        """Esc basıldığında geçici çubukları/açılır pencereleri kapatır; salt-okunur moddaysa pencereyi kapatır."""
        if getattr(self, "_ac_popup", None) is not None:
            self.close_autocomplete_popup()
            self.code_text.focus_set()
            return "break"
        if getattr(self, "find_bar_visible", False) or getattr(self, "replace_bar_visible", False):
            if hasattr(self, "toggle_find_bar"):
                self.toggle_find_bar(show=False)
            else:
                self.toggle_replace_bar(show=False)
            return "break"
        if getattr(self, "search_var", None) and self.search_var.get():
            self.search_var.set("")
            self.perform_search()
            self.code_text.focus_set()
            return "break"
        has_dirty_tab = getattr(self, "is_dirty", False) or any(
            t.get("is_dirty") for t in getattr(self, "_tabs", [])
        )
        # Readonly modda ise veya düzenleme modunda içerik değiştirilmemiş ise ESC tuşu pencereyi kapatır
        if getattr(self, "read_only", False) or not has_dirty_tab:
            self._on_close()
            return "break"
        self.code_text.focus_set()
        return "break"

    def _on_console_shortcut(self):
        """Ctrl+J kısayoluyla düzenleme modunda alt konsol panelini açar veya kapatır."""
        if getattr(self, "read_only", False):
            return "break"
        self.toggle_console_panel()
        return "break"

    def _on_clear_console_shortcut(self):
        """Ctrl+L kısayoluyla konsol çıktısını temizler."""
        if hasattr(self, "console_panel"):
            self.console_panel.clear_output()
        return "break"

    def _on_wrap_shortcut(self):
        """Alt+Z kısayoluyla satır kaydırma (Word Wrap) modunu açar/kapatır."""
        self.toggle_wrap()
        return "break"

    def _on_line_guide_shortcut(self):
        """Alt+G kısayoluyla satır uzunluğu kılavuzunu (Kapalı/80/100/120) döngüsel olarak değiştirir."""
        self.cycle_line_length_guide()
        return "break"

    def _on_custom_line_guide_shortcut(self):
        """Ctrl+Alt+G kısayoluyla manuel satır uzunluğu kılavuzu giriş penceresini açar."""
        return self.prompt_custom_line_length_guide()

    def _on_mode_shortcut(self):
        """Ctrl+E kısayoluyla Salt-Okunur / Düzenleme modu geçişini tetikler."""
        self.on_mode_button_click()
        return "break"

    def _on_new_tab_shortcut(self):
        """Ctrl+N kısayoluyla yalnızca düzenleme modunda yeni boş sekme açar."""
        if getattr(self, "read_only", False):
            return "break"
        self.new_untitled_tab()
        return "break"

    def _on_open_tab_shortcut(self):
        """Ctrl+O kısayoluyla yalnızca düzenleme modunda yeni sekmede dosya açar."""
        if getattr(self, "read_only", False):
            return "break"
        self.open_file_in_new_tab()
        return "break"

    def _on_live_diff_shortcut(self):
        """Ctrl+Shift+D kısayoluyla yalnızca düzenleme modunda Canlı Disk Farkı vurgusunu açar/kapatır."""
        if getattr(self, "read_only", False):
            return "break"
        self.toggle_live_diff_preview()
        return "break"

    def _on_versions_shortcut(self):
        """Ctrl+Shift+V kısayoluyla Yedek Sürümleriyle Karşılaştırma penceresini açar."""
        self.open_backup_version_compare()
        return "break"

    def _on_syntax_check_shortcut(self):
        """F7 kısayoluyla yalnızca düzenleme modunda etkileşimli sözdizimi denetimini çalıştırır."""
        if getattr(self, "read_only", False):
            return "break"
        self.run_syntax_check(interactive=True)
        return "break"

    def _on_font_shortcut(self, delta):
        """Ctrl++ / Ctrl+- kısayollarıyla yazı tipi boyutunu büyütür veya küçültür."""
        self.change_font_size(delta)
        return "break"

    def _on_font_reset_shortcut(self):
        """Ctrl+0 kısayoluyla yazı tipi boyutunu varsayılan 13pt değerine sıfırlar."""
        self.change_font_size(13 - self.font_size)
        return "break"

    def _on_ctrl_mousewheel(self, event):
        """Ctrl + Fare tekerleği ile yazı tipi boyutunu büyütür veya küçültür."""
        delta = 1 if getattr(event, "delta", 0) > 0 else -1
        self.change_font_size(delta)
        return "break"

    def _bind_window_shortcuts(self):
        """Editör penceresi düzeyindeki tüm klavye ve fare kısayollarını ShortcutGuard korumasıyla bağlar."""
        mgr = self._get_menu_manager()

        def _gbind(seqs, item_id, cb):
            mgr.bind_guarded(self, seqs, item_id, cb)

        self.bind("<Escape>", self._on_escape_key)
        self.bind("<Control-Tab>", lambda _e=None: self.cycle_tab(1))
        self.bind("<Control-Shift-Tab>", lambda _e=None: self.cycle_tab(-1))
        self.bind("<KeyRelease-Control_L>", self._clear_goto_hover)
        self.bind("<KeyRelease-Control_R>", self._clear_goto_hover)
        self.bind("<KeyPress>", self._handle_fold_keypress, add="+")
        self.bind("<FocusIn>", self._on_window_focus_in)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<F3>", lambda _e=None: (self.find_next(), "break")[1])
        self.bind("<Shift-F3>", lambda _e=None: (self.find_prev(), "break")[1])

        _gbind(("<Control-n>", "<Control-N>"), "py.file.new", lambda _e=None: self._on_new_tab_shortcut())
        _gbind(("<Control-o>", "<Control-O>"), "py.file.open", lambda _e=None: self._on_open_tab_shortcut())
        _gbind(("<Control-w>", "<Control-W>"), "py.file.close_tab", lambda _e=None: (self.close_tab(), "break")[1])
        _gbind("<F12>", "py.edit.goto_def", lambda _e=None: (self.goto_definition_at_index(), "break")[1])
        _gbind("<Alt-Left>", "py.edit.nav_back", self.jump_nav_back)
        _gbind("<Alt-Right>", "py.edit.nav_forward", self.jump_nav_forward)
        _gbind(("<Control-s>", "<Control-S>"), "py.file.save", self._on_save_shortcut)
        _gbind(("<Control-Shift-s>", "<Control-Shift-S>"), "py.file.save_as", self._on_save_as_shortcut)
        _gbind(("<Control-r>", "<Control-R>"), "py.file.reload", self._on_reload_shortcut)
        _gbind(("<Control-e>", "<Control-E>"), "py.file.toggle_mode", lambda _e=None: self._on_mode_shortcut())
        _gbind(("<Control-f>", "<Control-F>"), "py.edit.find", lambda _e=None: self._focus_search())
        _gbind(("<Control-h>", "<Control-H>"), "py.edit.replace", lambda _e=None: self.toggle_replace_bar())
        _gbind(("<Control-Shift-o>", "<Control-Shift-O>"), "py.view.outline", lambda _e=None: self.toggle_outline_panel())
        _gbind(("<Control-Shift-8>", "<Control-Shift-parenleft>"), "py.view.fold.collapse", lambda _e=None: self.fold_current_block())
        _gbind(("<Control-Shift-9>", "<Control-Shift-parenright>"), "py.view.fold.expand", lambda _e=None: self.unfold_current_block())
        _gbind(("<Control-Shift-f>", "<Control-Shift-F>"), "py.edit.format", self.format_or_clean_code)
        _gbind(("<Control-Shift-c>", "<Control-Shift-C>"), "py.edit.copy_rich", lambda _e=None: self.copy_rich_code_for_word())
        _gbind(("<Control-Shift-d>", "<Control-Shift-D>"), "py.backup.live_diff", lambda _e=None: self._on_live_diff_shortcut())
        _gbind(("<Control-Shift-v>", "<Control-Shift-V>"), "py.backup.versions", lambda _e=None: self._on_versions_shortcut())
        _gbind(("<Control-g>", "<Control-G>"), "py.edit.goto_line", lambda _e=None: self.goto_line_dialog())
        _gbind(("<Control-j>", "<Control-J>", "<Control-grave>", "<Control-asciitilde>"), "py.view.console", lambda _e=None: self._on_console_shortcut())
        _gbind(("<Control-l>", "<Control-L>"), "py.run.clear_console", lambda _e=None: self._on_clear_console_shortcut())
        _gbind(("<Alt-z>", "<Alt-Z>"), "py.view.wrap", lambda _e=None: self._on_wrap_shortcut())
        _gbind(("<Alt-g>", "<Alt-G>"), "py.view.line_guide", lambda _e=None: self._on_line_guide_shortcut())
        _gbind(("<Control-Alt-g>", "<Control-Alt-G>"), "py.view.custom_line_guide", lambda _e=None: self._on_custom_line_guide_shortcut())
        _gbind(("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"), "py.view.font_inc", lambda _e=None: self._on_font_shortcut(1))
        _gbind(("<Control-minus>", "<Control-KP_Subtract>"), "py.view.font_dec", lambda _e=None: self._on_font_shortcut(-1))
        _gbind(("<Control-0>", "<Control-KP_0>"), "py.view.font_reset", lambda _e=None: self._on_font_reset_shortcut())
        _gbind("<F1>", "py.help.guide", self.open_editor_help)
        _gbind("<F5>", "py.run.script", lambda _e=None: (self.run_current_script(), "break")[1])
        _gbind("<Shift-F5>", "py.run.stop", lambda _e=None: (self.stop_current_script(), "break")[1])
        _gbind("<F7>", "py.run.syntax_check", lambda _e=None: self._on_syntax_check_shortcut())
        _gbind("<F9>", "py.run.selection", lambda _e=None: (self.run_selected_code(), "break")[1])

    def apply_editor_font_size(self):
        """Kod alanı, satır numaraları, konsol, Outline paneli ve durum çubuğunun yazı tipini tek boyutta eşitler."""
        sz = self.font_size
        search_bold_font = ("Consolas", sz, "bold")
        self.code_text.configure(font=("Consolas", sz))
        for _tag in ("search_match", "search_current", "search_active"):
            self.code_text.tag_configure(_tag, font=search_bold_font)
        for tab in getattr(self, "_tabs", []):
            tw = tab.get("text_widget")
            if tw is not None and tw is not self.code_text:
                try:
                    tw.configure(font=("Consolas", sz))
                    for _tag in ("search_match", "search_current", "search_active"):
                        tw.tag_configure(_tag, font=search_bold_font)
                except tk.TclError:
                    pass
        self.gutter.configure(font=("Consolas", sz))
        for _tag in ("fold_marker_open", "fold_marker_closed"):
            self.gutter.tag_configure(_tag, font=search_bold_font)
        if hasattr(self, "console_panel") and hasattr(self.console_panel, "set_font_size"):
            self.console_panel.set_font_size(sz)
        if hasattr(self, "outline_listbox"):
            self.outline_listbox.configure(font=("Consolas", sz))
        if hasattr(self, "outline_filter_entry"):
            self.outline_filter_entry.configure(font=ctk.CTkFont(size=sz))
        status_sz = max(9, sz - 3)
        if hasattr(self, "status_bar"):
            self.status_bar.configure(height=max(26, status_sz + 14))
        status_font = ctk.CTkFont(family="Segoe UI", size=status_sz)
        status_bold = ctk.CTkFont(family="Segoe UI", size=status_sz, weight="bold")
        for attr, fnt in (
            ("status_lbl", status_font),
            ("meta_status_lbl", status_font),
            ("guide_status_lbl", status_font),
            ("syntax_status_lbl", status_bold),
        ):
            if hasattr(self, attr):
                getattr(self, attr).configure(font=fnt)
        if hasattr(self, "_update_line_guide_ruler"):
            self._update_line_guide_ruler()
        if hasattr(self, "_refresh_fold_badges"):
            self._refresh_fold_badges()
