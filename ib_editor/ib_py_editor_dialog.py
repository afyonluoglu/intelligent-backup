import os
import tkinter as tk
from tkinter import Menu, simpledialog, ttk
import customtkinter as ctk
from ib_core import ib_safety_utils
from ib_editor.ib_py_backup_mixin import PyBackupIntegrationMixin
from ib_editor.ib_py_diagnostics import PyDiagnosticsMixin
from ib_editor.ib_py_editor_ops import PyEditorOpsMixin
from ib_editor.ib_py_file_mixin import PyEditorFileMixin
from ib_editor.ib_py_findbar_mixin import PyEditorFindBarMixin
from ib_editor.ib_py_formatter import PyFormatterMixin
from ib_editor.ib_py_goto_mixin import PyEditorGotoMixin
from ib_editor.ib_py_menu_mixin import PyEditorMenuMixin
from ib_editor.ib_py_runner import PyConsolePanel, PyRunnerControllerMixin, PythonCodeRunner
from ib_editor.ib_py_tabs_mixin import PyEditorTabsMixin
from ib_editor.ib_py_toolbar_mixin import PyEditorToolbarMixin
from ib_editor.ib_syntax_highlighter import (
    clear_python_color_swatches,
    highlight_python_syntax,
    highlight_python_syntax_range,
    insert_python_color_swatches,
    setup_python_syntax_tags,
)
from ib_ui.viewers.ib_rich_clipboard import build_python_selection_rich_html, copy_rich_html_to_clipboard
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin
from ib_ui.explorer.ib_window_utils import load_saved_font_size, save_font_size, sync_window_to_parent

PROTECTED_SOURCE_CONTEXTS = frozenset({"mtp_temp", "backup_version"})
VALID_SOURCE_CONTEXTS = frozenset({"local", "mtp_temp", "backup_version"})


def detect_source_context(file_path, source_context=None):
    """Dosyanın yerel, MTP geçici önizleme veya yedek sürümü bağlamında açıldığını belirler."""
    if source_context is not None:
        ctx = str(source_context).strip().lower()
        if ctx in VALID_SOURCE_CONTEXTS:
            return ctx
    if file_path:
        session_dir = getattr(ib_safety_utils, "_SESSION_PREVIEW_DIR", None)
        if session_dir and os.path.isdir(session_dir):
            try:
                abs_file = os.path.abspath(os.path.normpath(file_path))
                abs_sess = os.path.abspath(os.path.normpath(session_dir))
                if os.path.normcase(os.path.commonpath([abs_file, abs_sess])) == os.path.normcase(abs_sess):
                    return "mtp_temp"
            except ValueError:
                pass
    return "local"


class PyEditorDialog(
    ctk.CTkToplevel, PyEditorToolbarMixin, PyEditorFindBarMixin, PyEditorFileMixin,
    PyEditorOpsMixin, PyDiagnosticsMixin, PyFormatterMixin, PyBackupIntegrationMixin,
    PyEditorMenuMixin, PyRunnerControllerMixin, PyEditorTabsMixin, PyEditorGotoMixin,
    ViewerBaseMixin,
):
    """Python dosyalarını satır numaralı, sözdizimi renkli görüntüleyen ve bağlam korumalı düzenleme sunan pencere."""

    _readonly_ctrl_keys = (
        "c", "a", "f", "g", "e", "r", "w", "s", "o", "v",
        "plus", "equal", "minus", "0", "kp_add", "kp_subtract", "kp_0",
    )

    def __init__(self, parent, file_path, item_data=None, diff_line_tags=None, read_only=None, source_context=None):
        """Python editör penceresini bağlam koruması ve salt-okunur/düzenleme moduyla başlatır."""
        super().__init__(parent)
        self.parent_app = parent
        self.db = getattr(parent, "db", None) or getattr(getattr(parent, "app_ref", None), "db", None)
        self.file_path = file_path
        self.item_data = item_data or {}
        self.diff_line_tags = diff_line_tags or {}
        self.source_context = detect_source_context(file_path, source_context=source_context)
        self.is_protected_context = self.source_context in PROTECTED_SOURCE_CONTEXTS
        self._initial_dir = (
            os.path.dirname(os.path.abspath(file_path))
            if file_path and not self.is_protected_context
            else ""
        )
        if self.is_protected_context:
            self.read_only = True
        elif read_only is None:
            self.read_only = False
        else:
            self.read_only = bool(read_only)

        self.swatches_in_readonly = True
        self.is_dirty = False
        self._saved_content_hash = ""
        self._disk_mtime = None
        self._disk_size = None
        self._line_ending = "\n"
        self._suppress_modified = False
        self._checking_external_change = False
        self._last_prompted_external_sig = None
        self._rehighlight_after_id = None
        self._gutter_line_count = 0
        self._large_file_line_threshold = 1000
        self._viewport_buffer_lines = 60
        self.runner = PythonCodeRunner()
        self._runner_poll_after_id = None
        self.console_visible = False
        self._init_find_replace_state()
        self._init_diagnostics_state()
        self._init_backup_integration_state()
        self._init_tabs_state()
        self._init_goto_state()

        self.font_size = load_saved_font_size(self.db, "code_viewer_font_size", default=13, min_size=9, max_size=24)
        self.wrap_enabled = False
        self._search_matches = []
        self._search_idx = -1

        self._update_window_title()
        sync_window_to_parent(self, parent)

        self.minsize(780, 520)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._bind_window_shortcuts()
        self.enable_window_maximize()

        self._load_file_content()
        self.build_ui()
        self._build_editor_menubar()
        self.apply_editor_font_size()
        self._populate_code()
        self._register_initial_tab()
        self._refresh_mode_ui()
        self.after(40, self.code_text.focus_set)

    def _update_window_title(self):
        """Aktif dosya adı, değişiklik durumu (*) ve salt-okunur/korumalı moda göre pencere başlığını günceller."""
        file_name = self.get_active_tab_display_name()
        dirty_prefix = "* " if self.is_dirty else ""
        if self.is_protected_context:
            ctx_lbl = "MTP Korumalı" if self.source_context == "mtp_temp" else "Yedek Sürümü — Salt-Okunur"
            self.title(f"🐍 {dirty_prefix}{file_name} — Python Editör ({ctx_lbl})")
        elif self.read_only:
            self.title(f"🐍 {dirty_prefix}{file_name} — Python Editör (Salt-Okunur)")
        else:
            self.title(f"🐍 {dirty_prefix}{file_name} — Python Editör")

    def build_ui(self):
        """Üst komut çubuğunu, 2. satır kodlama araç çubuğunu, sekme şeridini, arama şeridini ve kod alanını oluşturur."""
        self._build_top_command_bar()
        self._build_coding_toolbar()
        self._build_tab_bar()
        self._build_replace_bar()

        self.main_paned = tk.PanedWindow(
            self,
            orient="vertical",
            bg="#232730",
            sashwidth=5,
            sashrelief="flat",
            bd=0,
        )
        self.main_paned.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        editor_wrap = tk.Frame(self.main_paned, bg="#1e1e1e", bd=0)
        self.main_paned.add(editor_wrap, minsize=180, stretch="always")

        self.console_panel = PyConsolePanel(
            self.main_paned,
            on_run=self.run_current_script,
            on_stop=self.stop_current_script,
            on_close=self.toggle_console_panel,
            on_traceback_click=self._on_traceback_link_click,
            on_stdin_submit=self.send_console_stdin,
            db=self.db,
            file_path=self.file_path,
            on_run_selection=self.run_selected_code,
        )
        self._sync_toolbar_run_mode_binding()

        self.v_scroll = ttk.Scrollbar(editor_wrap, orient="vertical", command=self._on_v_scroll)
        self.v_scroll.pack(side="right", fill="y")
        self._build_outline_panel(editor_wrap)

        self.h_scroll = ttk.Scrollbar(editor_wrap, orient="horizontal")
        self.h_scroll.pack(side="bottom", fill="x")

        self.gutter = tk.Text(
            editor_wrap,
            width=6,
            bg="#1a1a1a",
            fg="#6e7681",
            font=("Consolas", self.font_size),
            padx=6,
            pady=6,
            bd=0,
            highlightthickness=0,
            takefocus=0,
            state="disabled"
        )
        self.gutter.pack(side="left", fill="y")

        self.text_stack_frame = tk.Frame(editor_wrap, bg="#1e1e1e", bd=0)
        self.text_stack_frame.pack(side="left", fill="both", expand=True)

        self.code_text = self._create_code_text_widget(self.text_stack_frame)
        self.code_text.pack(fill="both", expand=True)
        self.code_text.bind("<Control-Shift-c>", self.copy_rich_code_for_word)
        self.code_text.bind("<Control-Shift-C>", self.copy_rich_code_for_word)
        self.h_scroll.config(command=self.code_text.xview)
        self.gutter.bind("<MouseWheel>", lambda e: self.code_text.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        self.context_menu = Menu(
            self, tearoff=0, background="#333842", foreground="white",
            activebackground="#1f538d", activeforeground="white", font=("Segoe UI", 11)
        )

        self.status_bar = ctk.CTkFrame(self, fg_color="#232730", height=max(28, self.font_size + 16), corner_radius=6)
        self.status_bar.pack(fill="x", padx=10, pady=(0, 8))
        self.status_bar.pack_propagate(False)

        self.status_lbl = ctk.CTkLabel(
            self.status_bar,
            text="",
            font=ctk.CTkFont(size=self.font_size),
            text_color="#b0bec5",
            anchor="w"
        )
        self.status_lbl.pack(side="left", padx=10)
        self._build_diagnostics_status_widgets(self.status_bar)

    def _on_code_key(self, event):
        """Salt-okunur modda yazma tuşlarını engeller; F1/Alt+Z ve izinli Ctrl kısayollarını pencereye iletir."""
        if self.read_only:
            if event.keysym in ("F1", "F3", "Escape") or (event.state & 0x20000):
                return None
            return self._on_readonly_key(event)
        return None

    def undo_edit(self, _event=None):
        """Düzenleme modunda son metin değişikliğini geri alır (Ctrl+Z)."""
        if self.read_only:
            return "break"
        try:
            self.code_text.edit_undo()
        except tk.TclError:
            pass
        self._update_cursor_status()
        return "break"

    def redo_edit(self, _event=None):
        """Düzenleme modunda geri alınan son değişikliği yineler (Ctrl+Y / Ctrl+Shift+Z)."""
        if self.read_only:
            return "break"
        try:
            self.code_text.edit_redo()
        except tk.TclError:
            pass
        self._update_cursor_status()
        return "break"

    def cut_selected_text(self, _event=None):
        """Düzenleme modunda seçili metni panoya keser (Ctrl+X)."""
        if self.read_only:
            return "break"
        try:
            selected = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
        if selected:
            self.clipboard_clear()
            self.clipboard_append(selected)
            self.code_text.edit_separator()
            self.code_text.delete("sel.first", "sel.last")
            self.code_text.edit_separator()
            self._update_cursor_status()
        return "break"

    def paste_from_clipboard(self, _event=None):
        """Düzenleme modunda panodaki metni imleç konumuna veya seçimin üzerine yapıştırır (Ctrl+V)."""
        if self.read_only:
            return "break"
        try:
            clip_text = self.clipboard_get()
        except tk.TclError:
            return "break"
        if clip_text:
            self.code_text.edit_separator()
            try:
                self.code_text.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            self.code_text.insert("insert", clip_text)
            self.code_text.edit_separator()
            self._update_cursor_status()
        return "break"

    def select_all_text(self, _event=None):
        """Kod alanındaki tüm metni seçer (Ctrl+A)."""
        self.code_text.tag_add("sel", "1.0", "end-1c")
        self.code_text.mark_set("insert", "end-1c")
        self.code_text.see("insert")
        return "break"

    def on_mode_button_click(self):
        """Mod düğmesine tıklandığında korumalı bağlamda farklı kaydetmeyi, yerel dosyada mod geçişini başlatır."""
        if self.is_protected_context:
            self.save_copy_and_edit()
            return
        self.set_read_only(not self.read_only)

    def set_read_only(self, read_only):
        """Salt-okunur ve düzenleme modları arasında geçiş yapar; salt-okunurda konsol/değiştir çubuğunu kapatır."""
        target = True if self.is_protected_context else bool(read_only)
        self.read_only = target
        if target:
            if getattr(self, "console_visible", False):
                self.toggle_console_panel(show=False)
            if getattr(self, "replace_bar_visible", False):
                self.toggle_replace_bar(show=False)
            if getattr(self, "_ac_popup", None) is not None:
                self.close_autocomplete_popup()
        self._sync_color_swatches()
        self._refresh_mode_ui()
        self._update_cursor_status()

    def _sync_color_swatches(self):
        """Düzenleme modunda renk kutucuklarını temizler; salt-okunur modda tercih aktifse ekler."""
        prev_suppress = self._suppress_modified
        self._suppress_modified = True
        try:
            clear_python_color_swatches(self.code_text)
            if self.read_only and self.swatches_in_readonly:
                insert_python_color_swatches(self.code_text)
        finally:
            self.code_text.edit_modified(False)
            self._suppress_modified = prev_suppress

    def toggle_readonly_swatches(self):
        """Salt-okunur modda hex renk kutucuklarının gösterimini isteğe bağlı açar veya kapatır."""
        self.swatches_in_readonly = not self.swatches_in_readonly
        self._sync_color_swatches()

    def _update_save_button_ui(self):
        """Kaydet düğmesinin görünümünü yalnızca değişiklik durumu değiştiğinde sabit genişlikle günceller."""
        if not hasattr(self, "save_btn"):
            return
        state_key = bool(self.is_dirty)
        if state_key == getattr(self, "_last_save_btn_state", None):
            return
        self._last_save_btn_state = state_key
        if self.is_dirty:
            self.save_btn.configure(text="💾 Kaydet *", width=92, fg_color="#1f538d", hover_color="#2a67ad")
        else:
            self.save_btn.configure(text="💾 Kaydet", width=92, fg_color="#37474f", hover_color="#455a64")

    def _refresh_mode_ui(self):
        """Mod düğmesi görünümünü, araç çubuğu/menü öğelerini ve pencere başlığını yalnızca değişen kısımlarda günceller."""
        self._update_window_title()
        self._update_save_button_ui()
        mode_key = (bool(self.is_protected_context), bool(self.read_only), len(getattr(self, "_tabs", [])) > 1)
        if mode_key == getattr(self, "_last_mode_ui_state", None):
            if hasattr(self, "_sync_toolbar_toggle_states"):
                self._sync_toolbar_toggle_states()
            return
        self._last_mode_ui_state = mode_key
        if hasattr(self, "refresh_tab_bar"):
            self.refresh_tab_bar()
        if hasattr(self, "_refresh_toolbars_for_mode"):
            self._refresh_toolbars_for_mode()
        if hasattr(self, "_build_editor_menubar"):
            self._build_editor_menubar()
        if self.is_protected_context:
            self.mode_btn.configure(
                text="🔒 Farklı Kaydet & Düzenle",
                width=172,
                fg_color="#5d4037",
                hover_color="#795548"
            )
        elif self.read_only:
            self.mode_btn.configure(
                text="🔒 Salt-Okunur",
                width=136,
                fg_color="#455a64",
                hover_color="#546e7a"
            )
        else:
            self.mode_btn.configure(
                text="✏️ Düzenleme Modu",
                width=148,
                fg_color="#2e7d32",
                hover_color="#1b5e20"
            )

    def _schedule_rehighlight(self, delay_ms=180):
        """Sözdizimi renklendirmesini gecikmeli (debounce) olarak zamanlar."""
        if self._rehighlight_after_id is not None:
            try:
                self.after_cancel(self._rehighlight_after_id)
            except tk.TclError:
                pass
            self._rehighlight_after_id = None
        try:
            self._rehighlight_after_id = self.after(delay_ms, self._run_rehighlight)
        except tk.TclError:
            self._rehighlight_after_id = None

    def _get_visible_line_range(self):
        """Kod alanında görünür ilk ve son satır numaralarını ±tampon satırla döndürür."""
        try:
            top_line = int(str(self.code_text.index("@0,0")).split(".")[0])
            widget_h = max(1, int(self.code_text.winfo_height() or 600))
            bot_line = int(str(self.code_text.index(f"@0,{widget_h}")).split(".")[0])
        except (tk.TclError, ValueError):
            top_line, bot_line = 1, min(max(1, self.line_count), 120)
        buf = self._viewport_buffer_lines
        start_line = max(1, top_line - buf)
        end_line = min(max(1, self.line_count), max(bot_line, top_line + 40) + buf)
        return start_line, end_line

    def _run_rehighlight(self):
        """Dosya boyutuna göre tam veya görünür aralık (viewport) sözdizimi renklendirmesini uygular."""
        self._rehighlight_after_id = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        if self.line_count >= self._large_file_line_threshold:
            s_line, e_line = self._get_visible_line_range()
            highlight_python_syntax_range(self.code_text, s_line, e_line, highlight_context_vars=False, full_document=True)
        else:
            highlight_python_syntax(self.code_text, highlight_context_vars=False)

    def _update_gutter(self, force=False):
        """Toplam satır sayısı değiştiğinde sol satır numarası sütununu kaydırma konumunu koruyarak günceller."""
        target_lines = max(1, int(self.line_count))
        if not force and target_lines == self._gutter_line_count:
            return
        try:
            first_frac = self.code_text.yview()[0]
        except tk.TclError:
            first_frac = 0.0
        nums = "\n".join(str(i) for i in range(1, max(2, target_lines + 1)))
        self.gutter.configure(state="normal", width=max(4, len(str(target_lines)) + 2))
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", nums)
        self.gutter.tag_configure("right", justify="right")
        self.gutter.tag_add("right", "1.0", "end")
        self.gutter.configure(state="disabled")
        self.gutter.yview_moveto(first_frac)
        self._gutter_line_count = target_lines
        self._apply_gutter_error_marker()

    def _populate_code(self):
        """Dosya içeriğini ve satır numaralarını editöre yükleyip sözdizimi renklerini uygular."""
        self._suppress_modified = True
        try:
            self.code_text.delete("1.0", "end")
            self.code_text.insert("1.0", self.full_text)
            setup_python_syntax_tags(self.code_text)
            if self.line_count >= self._large_file_line_threshold:
                s_line, e_line = self._get_visible_line_range()
                highlight_python_syntax_range(self.code_text, s_line, e_line, highlight_context_vars=False, full_document=True)
            else:
                highlight_python_syntax(self.code_text, highlight_context_vars=False)
            self._sync_color_swatches()
            self.apply_diff_line_tags(self.code_text, self.diff_line_tags)
            self.code_text.edit_reset()
        finally:
            self.code_text.edit_modified(False)
            self._suppress_modified = False

        self._update_gutter(force=True)
        self.run_syntax_check()
        self._update_cursor_status()

    def _on_v_scroll(self, *args):
        """Dikey kaydırma çubuğu hareket ettiğinde kod ve satır numarası alanlarını birlikte kaydırır."""
        self.code_text.yview(*args)
        self.gutter.yview(*args)

    def _sync_yscroll(self, first, last):
        """Kod alanı kaydırıldığında dikey scrollbar, satır numarası sütunu ve büyük dosya renklendirmesini senkronize eder."""
        self.v_scroll.set(first, last)
        self.gutter.yview_moveto(first)
        if self.line_count >= self._large_file_line_threshold:
            self._schedule_rehighlight(delay_ms=150)

    def _sync_xscroll(self, first, last):
        """Kod alanı yatay kaydırıldığında yatay scrollbar ile dikey satır uzunluğu kılavuz çizgisini senkronize eder."""
        self.h_scroll.set(first, last)
        if hasattr(self, "_update_line_guide_ruler"):
            self._update_line_guide_ruler()

    def _update_cursor_status(self):
        """İmleç satır/sütun bilgisini ve aktif modu alt durum çubuğunda günceller."""
        pos = self.code_text.index("insert").split(".")
        line_no = pos[0] if pos else "1"
        col_no = str(int(pos[1]) + 1) if len(pos) > 1 else "1"
        self.code_text.tag_remove("active_line", "1.0", "end")
        self.code_text.tag_add("active_line", f"{line_no}.0", f"{line_no}.0 lineend+1c")
        if hasattr(self, "_highlight_matching_bracket"):
            self._highlight_matching_bracket()
        self.status_lbl.configure(text=self.format_cursor_status_text(line_no, col_no))

    def goto_line_dialog(self):
        """Kullanıcıdan satır numarası alarak doğrudan o satıra zıplar (Ctrl+G)."""
        num = simpledialog.askinteger(
            "Satıra Git",
            f"Satır numarası girin (1 - {self.line_count}):",
            minvalue=1,
            maxvalue=max(1, self.line_count),
            parent=self
        )
        if num:
            self.code_text.mark_set("insert", f"{num}.0")
            self.code_text.see(f"{num}.0")
            self._update_cursor_status()
            self.code_text.focus_set()

    def change_font_size(self, delta):
        """Kod ve tüm yardımcı panellerin yazı tipi boyutunu artırır/azaltır ve tercihi kaydeder."""
        self.font_size = max(9, min(24, self.font_size + delta))
        self.apply_editor_font_size()
        save_font_size(self.db, "code_viewer_font_size", self.font_size)

    def toggle_wrap(self):
        """Uzun satırlar için satır kaydırma (word wrap) modunu açar veya kapatır."""
        self.wrap_enabled = not self.wrap_enabled
        self.code_text.configure(wrap="word" if self.wrap_enabled else "none")
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()

    def copy_all_code(self):
        """Editördeki tüm kod içeriğini panoya kopyalar."""
        self.full_text = self.code_text.get("1.0", "end-1c")
        self._copy_full_text_to_clipboard("Dosyanın tamamı panoya kopyalandı.")

    def copy_rich_code_for_word(self, _event=None):
        """Seçili Python kodunu (veya tüm dosyayı) beyaz sayfa Light+ sözdizimi renkleriyle Word panosuna kopyalar."""
        html_frag, plain_txt, is_partial = build_python_selection_rich_html(
            self.code_text, font_size=self.font_size, use_selection=True
        )
        if not plain_txt:
            return "break"
        ok, err = copy_rich_html_to_clipboard(html_frag, plain_txt, tk_widget=self)
        if hasattr(self, "status_lbl"):
            if ok:
                msg = (
                    "🎨 Seçili kod Word / Yazdırma biçimiyle panoya kopyalandı."
                    if is_partial
                    else "🎨 Tüm Python kodu Word / Yazdırma biçimiyle panoya kopyalandı."
                )
            else:
                msg = f"⚠️ Yalnızca düz metin kopyalandı ({err})"
            self.status_lbl.configure(text=msg)
        return "break"

    def show_context_menu(self, event):
        """Kod alanında sağ tıklandığında aktif moda göre düzenleme veya salt-okunur bağlam menüsünü açar."""
        if not self.read_only:
            has_sel = False
            try:
                has_sel = bool(self.code_text.get("sel.first", "sel.last"))
            except tk.TclError:
                pass
            sel_state = "normal" if has_sel else "disabled"
            self.context_menu.delete(0, "end")
            self.context_menu.add_command(label="↩️ Geri Al (Ctrl+Z)", command=self.undo_edit)
            self.context_menu.add_command(label="↪️ Yinele (Ctrl+Y)", command=self.redo_edit)
            self.context_menu.add_separator()
            self.context_menu.add_command(label="✂️ Kes (Ctrl+X)", state=sel_state, command=self.cut_selected_text)
            self.context_menu.add_command(label="📋 Kopyala (Ctrl+C)", state=sel_state, command=self.copy_selected_text)
            self.context_menu.add_command(
                label="🎨 Biçimli Kopyala (Word) (Ctrl+Shift+C)",
                command=self.copy_rich_code_for_word,
            )
            self.context_menu.add_command(label="📥 Yapıştır (Ctrl+V)", command=self.paste_from_clipboard)
            self.context_menu.add_command(label="☑️ Tümünü Seç (Ctrl+A)", command=self.select_all_text)
            self.context_menu.add_separator()
            self.context_menu.add_command(label="📑 Tüm Kodu Kopyala", command=self.copy_all_code)
            self.context_menu.add_command(label="🔍 Seçili Metni Ara", state=sel_state, command=self.search_selected_text)
            self.context_menu.add_separator()
            self.context_menu.add_command(label="🔎 Tanıma Git (F12)", command=self.goto_definition_at_index)
            self.context_menu.add_command(label="📍 Satıra Git... (Ctrl+G)", command=self.goto_line_dialog)
            self.context_menu.add_command(label="↩️ Satır Kaydırmayı Aç/Kapat", command=self.toggle_wrap)
            self.context_menu.add_command(label="🔒 Salt-Okunur Moda Geç", command=lambda: self.set_read_only(True))
            self.context_menu.add_separator()
            self.context_menu.add_command(label="📂 Dosya Klasörünü Aç", command=self.open_containing_folder)
            self._popup_context_menu(event)
            return

        extra = [
            ("🎨 Biçimli Kopyala (Word) (Ctrl+Shift+C)", self.copy_rich_code_for_word),
            ("🔎 Tanıma Git (F12)", self.goto_definition_at_index),
            ("📍 Satıra Git... (Ctrl+G)", self.goto_line_dialog),
            ("↩️ Satır Kaydırmayı Aç/Kapat", self.toggle_wrap),
        ]
        if self.is_protected_context:
            extra.append(("💾 Farklı Kaydet ve Düzenle...", self.save_copy_and_edit))
        else:
            extra.append(("✏️ Düzenleme Moduna Geç", lambda: self.set_read_only(False)))
        sw_lbl = "🎨 Renk Kutucuklarını Gizle" if self.swatches_in_readonly else "🎨 Renk Kutucuklarını Göster"
        extra.append((sw_lbl, self.toggle_readonly_swatches))

        self._show_standard_context_menu(
            event,
            copy_all_label="📑 Tüm Kodu Kopyala",
            copy_all_cmd=self.copy_all_code,
            extra_commands=tuple(extra),
        )

    def destroy(self):
        """Pencere doğrudan yok edilirken bekleyen renklendirme, sözdizimi ve konsol zamanlayıcılarını iptal eder."""
        for attr in ("_rehighlight_after_id", "_syntax_check_after_id", "_runner_poll_after_id"):
            job_id = getattr(self, attr, None)
            if job_id is not None:
                try:
                    self.after_cancel(job_id)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        super().destroy()
