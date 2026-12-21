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

    def _build_editor_menubar(self):
        """Aktif moda göre (Salt-Okunur modda düzenleme öğeleri gizli) üst menü çubuğunu oluşturur."""
        menu_cfg: dict[str, Any] = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 13),
        }
        is_ro = bool(getattr(self, "read_only", False))
        self.menubar = Menu(cast(Any, self), tearoff=0)

        # 1. Dosya
        self.file_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.file_menu.add_command(label="📄 Yeni", accelerator="Ctrl+N", command=self.new_untitled_tab)
            self.file_menu.add_command(label="📂 Dosyadan Aç...", accelerator="Ctrl+O", command=self.open_file_in_new_tab)
            self.file_menu.add_separator()
            self.file_menu.add_command(label="💾 Kaydet", accelerator="Ctrl+S", command=self.save_file)
            self.file_menu.add_command(label="📄 Farklı Kaydet...", accelerator="Ctrl+Shift+S", command=self.save_file_as)
        self.file_menu.add_command(label="🔄 Diskten Yeniden Yükle", accelerator="Ctrl+R", command=self.reload_from_disk)
        self.file_menu.add_separator()
        mode_menu_lbl = (
            "🔒 Farklı Kaydet & Düzenle"
            if getattr(self, "is_protected_context", False)
            else ("✏️ Düzenleme Moduna Geç" if is_ro else "🔒 Salt-Okunur Moda Geç")
        )
        self.file_menu.add_command(label=mode_menu_lbl, accelerator="Ctrl+E", command=self.on_mode_button_click)
        self.file_menu.add_command(label="📂 Dosya Klasörünü Aç", command=self.open_containing_folder)
        self.file_menu.add_separator()
        if len(getattr(self, "_tabs", [])) > 1:
            self.file_menu.add_command(label="✖️ Sekmeyi Kapat", accelerator="Ctrl+W", command=self.close_tab)
            self.file_menu.add_command(label="❌ Pencereyi Kapat", command=self._on_close)
        else:
            self.file_menu.add_command(label="❌ Kapat", accelerator="Ctrl+W", command=self._on_close)
        self.menubar.add_cascade(label="Dosya", menu=self.file_menu)

        # 2. Düzen (Salt-okunur modda yalnızca okuma/arama öğeleri gösterilir)
        self.edit_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.edit_menu.add_command(label="↩️ Geri Al", accelerator="Ctrl+Z", command=self.undo_edit)
            self.edit_menu.add_command(label="↪️ Yinele", accelerator="Ctrl+Y", command=self.redo_edit)
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="✂️ Kes", accelerator="Ctrl+X", command=self.cut_selected_text)
        self.edit_menu.add_command(label="📋 Kopyala", accelerator="Ctrl+C", command=self.copy_selected_text)
        self.edit_menu.add_command(
            label="🎨 Biçimli Kopyala (Word / Yazdırma)",
            accelerator="Ctrl+Shift+C",
            command=self.copy_rich_code_for_word,
        )
        if not is_ro:
            self.edit_menu.add_command(label="📥 Yapıştır", accelerator="Ctrl+V", command=self.paste_from_clipboard)
        self.edit_menu.add_command(label="☑️ Tümünü Seç", accelerator="Ctrl+A", command=self.select_all_text)
        self.edit_menu.add_command(label="📑 Tüm Kodu Kopyala", command=self.copy_all_code)
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="🔎 Bul", accelerator="Ctrl+F", command=self._focus_search)
        if not is_ro:
            self.edit_menu.add_command(label="🔁 Bul ve Değiştir", accelerator="Ctrl+H", command=self.toggle_replace_bar)
        self.edit_menu.add_command(label="📍 Satıra Git...", accelerator="Ctrl+G", command=self.goto_line_dialog)
        self.edit_menu.add_command(label="🔎 Tanıma Git", accelerator="F12", command=self.goto_definition_at_index)
        self.edit_menu.add_command(label="⬅️ Önceki Konuma Dön", accelerator="Alt+Left", command=self.jump_nav_back)
        self.edit_menu.add_command(label="➡️ Sonraki Konuma İleri", accelerator="Alt+Right", command=self.jump_nav_forward)
        if not is_ro:
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="💬 Yorum Satırı Aç/Kapat", accelerator="Ctrl+/", command=self.toggle_comment_lines)
            self.edit_menu.add_command(label="🧬 Satırı / Seçimi Çoğalt", accelerator="Ctrl+D", command=self.duplicate_selection_or_line)
            self.edit_menu.add_command(label="⬆️ Satırı Yukarı Taşı", accelerator="Alt+Up", command=lambda: self.move_lines_vertical(-1))
            self.edit_menu.add_command(label="⬇️ Satırı Aşağı Taşı", accelerator="Alt+Down", command=lambda: self.move_lines_vertical(1))
            self.edit_menu.add_command(label="🗑️ Aktif Satırı Sil", accelerator="Ctrl+Shift+K", command=self.delete_current_line)
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="💡 Otomatik Tamamlama", accelerator="Ctrl+Space", command=self.show_autocomplete_popup)
            self.edit_menu.add_command(label="✨ Kodu Temizle / Biçimlendir", accelerator="Ctrl+Shift+F", command=self.format_or_clean_code)
        self.menubar.add_cascade(label="Düzen", menu=self.edit_menu)

        # 3. Görünüm
        self.view_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.view_menu.add_command(label="💻 Çıktı Konsolu", accelerator="Ctrl+J", command=self.toggle_console_panel)
        self.view_menu.add_command(label="🧭 Kod Yapısı (Outline)", accelerator="Ctrl+Shift+O", command=self.toggle_outline_panel)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="↩️ Satır Kaydırma (Word Wrap)", accelerator="Alt+Z", command=self.toggle_wrap)
        self.view_menu.add_command(label="📏 Satır Uzunluğu Kılavuzu (80/100/120)", accelerator="Alt+G", command=self.cycle_line_length_guide)
        self.view_menu.add_command(label="✏️ Özel Satır Uzunluğu Kılavuzu...", accelerator="Ctrl+Alt+G", command=self.prompt_custom_line_length_guide)
        if is_ro:
            self.view_menu.add_command(label="🎨 Renk Kutucuklarını Göster/Gizle", command=self.toggle_readonly_swatches)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="🔎 Yazı Tipini Büyüt", accelerator="Ctrl++", command=lambda: self.change_font_size(1))
        self.view_menu.add_command(label="🔎 Yazı Tipini Küçült", accelerator="Ctrl+-", command=lambda: self.change_font_size(-1))
        self.view_menu.add_command(label="🔁 Yazı Tipini Sıfırla (13)", accelerator="Ctrl+0", command=self._on_font_reset_shortcut)
        self.menubar.add_cascade(label="Görünüm", menu=self.view_menu)

        # 4. Çalıştır (Yalnızca düzenleme modunda görünür)
        if not is_ro:
            from ib_editor.ib_py_run_config import VALID_RUN_MODES
            self.run_menu = Menu(self.menubar, **menu_cfg)
            self.run_menu.add_command(label="▶️ Betiği Çalıştır", accelerator="F5", command=self.run_current_script)
            self.run_menu.add_command(label="▶️ Seçili Kodu Çalıştır", accelerator="F9", command=self.run_selected_code)
            self.run_menu.add_command(label="⏹️ Çalışmayı Durdur", accelerator="Shift+F5", command=self.stop_current_script)
            if hasattr(self, "console_panel") and hasattr(self.console_panel, "config_bar"):
                cfg_bar = self.console_panel.config_bar
                self.run_mode_submenu = Menu(self.run_menu, **menu_cfg)
                for mode_name in VALID_RUN_MODES:
                    self.run_mode_submenu.add_radiobutton(
                        label=mode_name,
                        value=mode_name,
                        variable=cfg_bar.run_mode_var,
                        command=lambda m=mode_name, bar=cfg_bar: bar.set_run_mode(m),
                    )
                self.run_menu.add_separator()
                self.run_menu.add_cascade(label="⚙️ Çalıştırma Modu", menu=self.run_mode_submenu)
            self.run_menu.add_separator()
            self.run_menu.add_command(label="✅ Sözdizimini Şimdi Denetle", accelerator="F7", command=lambda: self.run_syntax_check(interactive=True))
            self.run_menu.add_command(label="🧹 Konsol Çıktısını Temizle", accelerator="Ctrl+L", command=lambda: self.console_panel.clear_output())
            self.menubar.add_cascade(label="Çalıştır", menu=self.run_menu)

        # 5. Yedekleme
        self.backup_menu = Menu(self.menubar, **menu_cfg)
        self.pre_save_backup_menu_var = tk.BooleanVar(value=bool(getattr(self, "pre_save_backup_enabled", False)))
        if not is_ro:
            self.backup_menu.add_command(label="🔍 Disk Farkını Göster / Gizle", accelerator="Ctrl+Shift+D", command=self.toggle_live_diff_preview)
            self.backup_menu.add_checkbutton(
                label="🛡️ Kayıt Öncesi Yedek Al (.bak)",
                variable=self.pre_save_backup_menu_var,
                command=self.toggle_pre_save_backup,
            )
            self._versions_menu_index = 2
        else:
            self._versions_menu_index = 0
        self.backup_menu.add_command(
            label="⏪ Yedek Sürümleriyle Karşılaştır",
            accelerator="Ctrl+Shift+V",
            state="normal" if getattr(self, "_backup_version_entry", None) else "disabled",
            command=self.open_backup_version_compare,
        )
        self.menubar.add_cascade(label="Yedekleme", menu=self.backup_menu)

        # 6. Yardım
        self.help_menu = Menu(self.menubar, **menu_cfg)
        self.help_menu.add_command(label="📖 Python Editör Yardımı", accelerator="F1", command=self.open_editor_help)
        self.menubar.add_cascade(label="Yardım", menu=self.help_menu)

        self.config(menu=self.menubar)

    def _sync_backup_menu_state(self):
        """Yedekleme menüsündeki onay kutusu ve geçmiş sürüm karşılaştırma durumunu günceller."""
        if hasattr(self, "pre_save_backup_menu_var"):
            self.pre_save_backup_menu_var.set(bool(getattr(self, "pre_save_backup_enabled", False)))
        if hasattr(self, "backup_menu") and hasattr(self, "_versions_menu_index"):
            has_ver = getattr(self, "_backup_version_entry", None) is not None
            try:
                self.backup_menu.entryconfigure(self._versions_menu_index, state="normal" if has_ver else "disabled")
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
        """Editör penceresi düzeyindeki tüm klavye ve fare kısayollarını bağlar."""
        self.bind("<Escape>", self._on_escape_key)
        self.bind("<Control-n>", lambda _e=None: self._on_new_tab_shortcut())
        self.bind("<Control-N>", lambda _e=None: self._on_new_tab_shortcut())
        self.bind("<Control-o>", lambda _e=None: self._on_open_tab_shortcut())
        self.bind("<Control-O>", lambda _e=None: self._on_open_tab_shortcut())
        self.bind("<Control-w>", lambda _e=None: (self.close_tab(), "break")[1])
        self.bind("<Control-W>", lambda _e=None: (self.close_tab(), "break")[1])
        self.bind("<Control-Tab>", lambda _e=None: self.cycle_tab(1))
        self.bind("<Control-Shift-Tab>", lambda _e=None: self.cycle_tab(-1))
        self.bind("<F12>", lambda _e=None: (self.goto_definition_at_index(), "break")[1])
        self.bind("<Alt-Left>", self.jump_nav_back)
        self.bind("<Alt-Right>", self.jump_nav_forward)
        self.bind("<KeyRelease-Control_L>", self._clear_goto_hover)
        self.bind("<KeyRelease-Control_R>", self._clear_goto_hover)
        self.bind("<Control-s>", self._on_save_shortcut)
        self.bind("<Control-S>", self._on_save_shortcut)
        self.bind("<Control-Shift-s>", self._on_save_as_shortcut)
        self.bind("<Control-Shift-S>", self._on_save_as_shortcut)
        self.bind("<Control-r>", self._on_reload_shortcut)
        self.bind("<Control-R>", self._on_reload_shortcut)
        self.bind("<Control-e>", lambda _e=None: self._on_mode_shortcut())
        self.bind("<Control-E>", lambda _e=None: self._on_mode_shortcut())
        self.bind("<FocusIn>", self._on_window_focus_in)
        self.bind("<Control-f>", lambda _e=None: self._focus_search())
        self.bind("<Control-F>", lambda _e=None: self._focus_search())
        self.bind("<Control-h>", lambda _e=None: self.toggle_replace_bar())
        self.bind("<Control-H>", lambda _e=None: self.toggle_replace_bar())
        self.bind("<Control-Shift-o>", lambda _e=None: self.toggle_outline_panel())
        self.bind("<Control-Shift-O>", lambda _e=None: self.toggle_outline_panel())
        self.bind("<Control-Shift-f>", self.format_or_clean_code)
        self.bind("<Control-Shift-F>", self.format_or_clean_code)
        self.bind("<Control-Shift-c>", lambda _e=None: self.copy_rich_code_for_word())
        self.bind("<Control-Shift-C>", lambda _e=None: self.copy_rich_code_for_word())
        self.bind("<Control-Shift-d>", lambda _e=None: self._on_live_diff_shortcut())
        self.bind("<Control-Shift-D>", lambda _e=None: self._on_live_diff_shortcut())
        self.bind("<Control-Shift-v>", lambda _e=None: self._on_versions_shortcut())
        self.bind("<Control-Shift-V>", lambda _e=None: self._on_versions_shortcut())
        self.bind("<Control-g>", lambda _e=None: self.goto_line_dialog())
        self.bind("<Control-G>", lambda _e=None: self.goto_line_dialog())
        self.bind("<Control-j>", lambda _e=None: self._on_console_shortcut())
        self.bind("<Control-J>", lambda _e=None: self._on_console_shortcut())
        self.bind("<Control-l>", lambda _e=None: self._on_clear_console_shortcut())
        self.bind("<Control-L>", lambda _e=None: self._on_clear_console_shortcut())
        self.bind("<Alt-z>", lambda _e=None: self._on_wrap_shortcut())
        self.bind("<Alt-Z>", lambda _e=None: self._on_wrap_shortcut())
        self.bind("<Alt-g>", lambda _e=None: self._on_line_guide_shortcut())
        self.bind("<Alt-G>", lambda _e=None: self._on_line_guide_shortcut())
        self.bind("<Control-Alt-g>", lambda _e=None: self._on_custom_line_guide_shortcut())
        self.bind("<Control-Alt-G>", lambda _e=None: self._on_custom_line_guide_shortcut())
        self.bind("<Control-plus>", lambda _e=None: self._on_font_shortcut(1))
        self.bind("<Control-equal>", lambda _e=None: self._on_font_shortcut(1))
        self.bind("<Control-KP_Add>", lambda _e=None: self._on_font_shortcut(1))
        self.bind("<Control-minus>", lambda _e=None: self._on_font_shortcut(-1))
        self.bind("<Control-KP_Subtract>", lambda _e=None: self._on_font_shortcut(-1))
        self.bind("<Control-0>", lambda _e=None: self._on_font_reset_shortcut())
        self.bind("<Control-KP_0>", lambda _e=None: self._on_font_reset_shortcut())
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel) # Font resize
        self.bind("<F1>", self.open_editor_help)
        self.bind("<F3>", lambda _e=None: (self.find_next(), "break")[1])
        self.bind("<Shift-F3>", lambda _e=None: (self.find_prev(), "break")[1])
        self.bind("<F5>", lambda _e=None: (self.run_current_script(), "break")[1])
        self.bind("<Shift-F5>", lambda _e=None: (self.stop_current_script(), "break")[1])
        self.bind("<F7>", lambda _e=None: self._on_syntax_check_shortcut())
        self.bind("<F9>", lambda _e=None: (self.run_selected_code(), "break")[1])
        self.bind("<Control-grave>", lambda _e=None: self._on_console_shortcut())
        self.bind("<Control-asciitilde>", lambda _e=None: self._on_console_shortcut())

    def apply_editor_font_size(self):
        """Kod alanı, satır numaraları, konsol, Outline paneli ve durum çubuğunun yazı tipini tek boyutta eşitler."""
        sz = self.font_size
        self.code_text.configure(font=("Consolas", sz))
        for tab in getattr(self, "_tabs", []):
            tw = tab.get("text_widget")
            if tw is not None and tw is not self.code_text:
                try:
                    tw.configure(font=("Consolas", sz))
                except tk.TclError:
                    pass
        self.gutter.configure(font=("Consolas", sz))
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
