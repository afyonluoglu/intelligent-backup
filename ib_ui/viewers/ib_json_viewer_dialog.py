"""JSON dosyalarını sözdizimi renkli, canlı doğrulamalı ve bağlam korumalı görüntüleyen/düzenleyen pencere modülü."""

import os
import threading
import tkinter as tk
from tkinter import Menu, messagebox, simpledialog
import customtkinter as ctk
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path
from ib_editor.ib_py_editor_ops import atomic_text_undo
from ib_ui.explorer.ib_window_utils import load_saved_font_size, save_font_size, sync_window_to_parent
from ib_ui.viewers.ib_json_backup_mixin import JsonBackupAndHelpMixin
from ib_ui.viewers.ib_json_code_mixin import JsonCodeEditorMixin
from ib_ui.viewers.ib_json_data_mixin import JsonDataOpsMixin
from ib_ui.viewers.ib_json_engine import (
    JSON_FILE_EXTENSIONS,
    PROTECTED_JSON_CONTEXTS,
    detect_json_source_context,
)
from ib_ui.viewers.ib_json_file_mixin import JsonFileOpsMixin
from ib_ui.viewers.ib_json_findbar_mixin import JsonFindBarMixin
from ib_ui.viewers.ib_json_toolbar_mixin import JsonToolbarMixin
from ib_ui.viewers.ib_json_tree_mixin import JsonTreeViewMixin
from ib_ui.viewers.ib_viewer_common import ViewerBaseMixin


def open_json_item_in_editor(app, item_data, read_only=None):
    """Ana pencere sağ tablosundan seçilen JSON/JSONL dosyasını (yerel veya MTP) JSON Editöründe (isteğe bağlı salt-okunur/viewer modunda) açar."""
    if not item_data or item_data.get("is_folder"):
        return False
    name = str(item_data.get("name") or "")
    if not name.lower().endswith(JSON_FILE_EXTENSIONS):
        return False

    local_path = item_data.get("full_path") or resolve_app_local_file_path(app, name)
    if local_path and os.path.isfile(local_path):
        src_ctx = detect_json_source_context(local_path)
        JsonViewerDialog(app, local_path, item_data, read_only=read_only, source_context=src_ctx)
        return True

    device = getattr(app, "current_device", None)
    if device and device.get("type") == "MTP":
        folder_parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"⏳ MTP JSON dosyası açılıyor: {name}")

        def _mtp_worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(device, folder_parts, name, get_session_preview_dir())
                if not tmp_path or not os.path.isfile(tmp_path):
                    raise RuntimeError("MTP dosyası geçici klasöre aktarılamadı.")
                app.after(
                    0,
                    lambda p=tmp_path: JsonViewerDialog(
                        app, p, item_data, read_only=True, source_context="mtp_temp"
                    ),
                )
            except Exception as exc:
                app.after(
                    0,
                    lambda err=str(exc): messagebox.showerror(
                        "Açma Hatası", f"MTP JSON dosyası açılamadı:\n{err}", parent=app
                    ),
                )

        threading.Thread(target=_mtp_worker, daemon=True).start()
        return True

    messagebox.showwarning("Dosya Bulunamadı", f"Dosya yerel diskte bulunamadı:\n{name}", parent=app)
    return False


def _format_byte_size(num_bytes):
    """Bayt cinsinden dosya boyutunu okunabilir (B / KB / MB) metnine çevirir."""
    val = max(0, int(num_bytes or 0))
    if val < 1024:
        return f"{val} B"
    if val < 1024 * 1024:
        return f"{val / 1024:.1f} KB"
    return f"{val / (1024 * 1024):.2f} MB"


class JsonViewerDialog(
    ctk.CTkToplevel,
    JsonBackupAndHelpMixin,
    JsonDataOpsMixin,
    JsonToolbarMixin,
    JsonFindBarMixin,
    JsonTreeViewMixin,
    JsonFileOpsMixin,
    JsonCodeEditorMixin,
    ViewerBaseMixin,
):
    """JSON dosyalarını ağaç, ham kod ve bölünmüş modda canlı doğrulama ve bağlam korumasıyla sunan pencere."""

    def __init__(
        self,
        parent,
        file_path=None,
        item_data=None,
        diff_line_tags=None,
        *,
        read_only=None,
        source_context=None,
        content=None,
    ):
        """JSON Görüntüleyici/Editör penceresini bağlam koruması, atomik kayıt ve canlı doğrulamayla başlatır."""
        super().__init__(parent)
        self.parent_app = parent
        self.db = getattr(parent, "db", None) or getattr(getattr(parent, "app_ref", None), "db", None)
        self.file_path = os.path.normpath(file_path) if file_path else ""
        self.item_data = item_data or {}
        self.diff_line_tags = diff_line_tags or {}
        self.source_context = detect_json_source_context(self.file_path or None, source_context=source_context)
        self.is_protected_context = self.source_context in PROTECTED_JSON_CONTEXTS

        if self.is_protected_context:
            self.read_only = True
        elif read_only is not None:
            self.read_only = bool(read_only)
        else:
            self.read_only = False

        self.font_size = load_saved_font_size(self.db, "json_viewer_font_size", default=13, min_size=9, max_size=24)
        self.wrap_enabled = False
        self.is_dirty = False
        self._saved_content_hash = ""
        self._disk_mtime = None
        self._disk_size = None
        self._line_ending = "\n"
        self._file_encoding = "utf-8"
        self._suppress_modified = False
        self._checking_external_change = False
        self._last_prompted_external_sig = None
        self.full_text = ""
        self.line_count = 1
        self._init_json_code_state()
        self._init_json_data_ops_state()
        self._init_json_backup_state()
        self._init_json_tree_state()
        self._init_json_find_state()

        self._load_initial_content(content)
        self._update_window_title()
        sync_window_to_parent(self, parent)
        self.minsize(820, 540)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.build_ui()
        self._build_json_menubar()
        self._bind_window_shortcuts()
        self.enable_window_maximize()
        self.apply_editor_font_size()
        self._populate_code()
        self._refresh_mode_ui()
        self.after(40, self.code_text.focus_set)

    def _update_window_title(self):
        """Dosya adı, kirli durum (*) ve bağlam bilgisine göre pencere başlığını günceller."""
        fname = os.path.basename(self.file_path) if self.file_path else "Adsız.json"
        dirty_p = "* " if self.is_dirty else ""
        if self.is_protected_context:
            ctx_lbl = "MTP Korumalı" if self.source_context == "mtp_temp" else "Yedek Sürümü — Salt-Okunur"
            self.title(f"🧾 {dirty_p}{fname} — JSON Editör ({ctx_lbl})")
        elif self.read_only:
            self.title(f"🧾 {dirty_p}{fname} — JSON Editör (Salt-Okunur)")
        else:
            self.title(f"🧾 {dirty_p}{fname} — JSON Editör")

    def build_ui(self):
        """Üst komut çubuğu, 2. satır 6 gruplu ikon çubuğu, Bul/Değiştir, Filtre, Breadcrumb ve Bölünmüş Modu oluşturur."""
        self._build_top_command_bar()
        self._build_coding_toolbar()
        self._build_json_find_bar()
        self._build_jsonpath_filter_bar()
        self._build_breadcrumb_bar(self)
        self._build_split_workspace(self)

        self.context_menu = Menu(
            self, tearoff=0, background="#333842", foreground="white",
            activebackground="#1f538d", activeforeground="white", font=("Segoe UI", 11),
        )

        # Alt Durum Çubuğu
        self.status_bar = ctk.CTkFrame(self, fg_color="#232730", height=28, corner_radius=6)
        self.status_bar.pack(fill="x", padx=10, pady=(0, 8))
        self.status_bar.pack_propagate(False)

        self.status_lbl = ctk.CTkLabel(
            self.status_bar, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5", anchor="w",
        )
        self.status_lbl.pack(side="left", padx=(10, 8))

        self.validation_badge_lbl = ctk.CTkLabel(
            self.status_bar, text="", font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#81c784", cursor="hand2",
        )
        self.validation_badge_lbl.pack(side="left", padx=6)
        self.validation_badge_lbl.bind("<Button-1>", self.jump_to_validation_issue)

        self.meta_status_lbl = ctk.CTkLabel(
            self.status_bar, text="", font=ctk.CTkFont(size=11), text_color="#90a4ae", anchor="e",
        )
        self.meta_status_lbl.pack(side="right", padx=(6, 10))

        self.json_stats_lbl = ctk.CTkLabel(
            self.status_bar, text="", font=ctk.CTkFont(size=11), text_color="#90caf9", anchor="e",
        )
        self.json_stats_lbl.pack(side="right", padx=8)

    def _on_escape_key(self, _event=None):
        """Esc basıldığında geçici çubukları kapatır; salt-okunur moddaysa pencereyi kapatır."""
        if getattr(self, "jsonpath_bar_visible", False):
            self.toggle_jsonpath_filter_bar(show=False)
            return "break"
        if getattr(self, "find_bar_visible", False) or getattr(self, "replace_bar_visible", False):
            self.toggle_find_bar(show=False)
            return "break"
        # Readonly modda ise veya düzenleme modunda içerik değiştirilmemiş ise ESC tuşu pencereyi kapatır
        if getattr(self, "read_only", False) or not getattr(self, "is_dirty", False):
            self._on_close()
            return "break"
        self.code_text.focus_set()
        return "break"

    def _bind_window_shortcuts(self):
        """JSON editörü pencere düzeyindeki tüm klavye kısayollarını bağlar."""
        self.bind("<Escape>", self._on_escape_key)
        self.bind("<Control-n>", lambda _e=None: (self.new_json_document() if not self.read_only else None, "break")[1])
        self.bind("<Control-N>", lambda _e=None: (self.new_json_document() if not self.read_only else None, "break")[1])
        self.bind("<Control-o>", lambda _e=None: (self.open_json_file_dialog() if not self.read_only else None, "break")[1])
        self.bind("<Control-O>", lambda _e=None: (self.open_json_file_dialog() if not self.read_only else None, "break")[1])
        self.bind("<Control-s>", lambda _e=None: (self.save_file(), "break")[1])
        self.bind("<Control-S>", lambda _e=None: (self.save_file(), "break")[1])
        self.bind("<Control-Shift-s>", lambda _e=None: (self.save_file_as() if not self.read_only else None, "break")[1])
        self.bind("<Control-Shift-S>", lambda _e=None: (self.save_file_as() if not self.read_only else None, "break")[1])
        self.bind("<Control-r>", lambda _e=None: (self.reload_from_disk(), "break")[1])
        self.bind("<Control-R>", lambda _e=None: (self.reload_from_disk(), "break")[1])
        self.bind("<Control-e>", lambda _e=None: (self.on_mode_button_click(), "break")[1])
        self.bind("<Control-E>", lambda _e=None: (self.on_mode_button_click(), "break")[1])
        self.bind("<Control-f>", lambda _e=None: self._focus_search())
        self.bind("<Control-F>", lambda _e=None: self._focus_search())
        self.bind("<Control-h>", lambda _e=None: self.toggle_replace_bar())
        self.bind("<Control-H>", lambda _e=None: self.toggle_replace_bar())
        self.bind("<F3>", lambda _e=None: (self.find_next(), "break")[1])
        self.bind("<Shift-F3>", lambda _e=None: (self.find_prev(), "break")[1])
        self.bind("<F7>", lambda _e=None: (self.run_json_validation(interactive=True), "break")[1])
        self.bind("<F1>", lambda _e=None: (self.open_json_help(), "break")[1])
        self.bind("<Control-g>", lambda _e=None: (self.goto_line_dialog(), "break")[1])
        self.bind("<Control-G>", lambda _e=None: (self.goto_line_dialog(), "break")[1])
        self.bind("<Control-Shift-f>", lambda _e=None: (self.format_pretty_json(), "break")[1])
        self.bind("<Control-Shift-F>", lambda _e=None: (self.format_pretty_json(), "break")[1])
        self.bind("<Control-Shift-m>", lambda _e=None: (self.minify_current_json(), "break")[1])
        self.bind("<Control-Shift-M>", lambda _e=None: (self.minify_current_json(), "break")[1])
        self.bind("<Control-Shift-d>", lambda _e=None: (self.toggle_json_live_diff() if not self.read_only else None, "break")[1])
        self.bind("<Control-Shift-D>", lambda _e=None: (self.toggle_json_live_diff() if not self.read_only else None, "break")[1])
        self.bind("<Control-Shift-v>", lambda _e=None: (self.open_json_version_compare(), "break")[1])
        self.bind("<Control-Shift-V>", lambda _e=None: (self.open_json_version_compare(), "break")[1])
        self.bind("<Alt-z>", lambda _e=None: (self.toggle_wrap(), "break")[1])
        self.bind("<Alt-Z>", lambda _e=None: (self.toggle_wrap(), "break")[1])
        self.bind("<Control-plus>", lambda _e=None: (self.change_font_size(1), "break")[1])
        self.bind("<Control-equal>", lambda _e=None: (self.change_font_size(1), "break")[1])
        self.bind("<Control-minus>", lambda _e=None: (self.change_font_size(-1), "break")[1])
        self.bind("<Control-0>", lambda _e=None: (self.change_font_size(13 - self.font_size), "break")[1])
        self.bind("<Control-MouseWheel>", lambda e: (self.change_font_size(1 if getattr(e, "delta", 0) > 0 else -1), "break")[1])
        self.bind("<Control-w>", lambda _e=None: (self._on_close(), "break")[1])
        self.bind("<Control-W>", lambda _e=None: (self._on_close(), "break")[1])
        self.bind("<FocusIn>", self._on_window_focus_in)

    def _populate_code(self):
        """Başlangıç JSON metnini kod alanına yükler, renklendirir ve doğrular."""
        self._suppress_modified = True
        try:
            self.code_text.delete("1.0", "end")
            self.code_text.insert("1.0", self.full_text)
            self._run_rehighlight()
            self.apply_diff_line_tags(self.code_text, self.diff_line_tags)
            self.code_text.edit_reset()
        finally:
            self.code_text.edit_modified(False)
            self._suppress_modified = False
        self._update_gutter(force=True)
        self.run_json_validation()
        self._update_cursor_status()
        self._update_meta_status()

    def _update_meta_status(self):
        """Sağ durum çubuğunda dosya kodlaması, satır sonu ve bayt boyutunu günceller."""
        enc = self._file_encoding.upper()
        eol = "CRLF" if self._line_ending == "\r\n" else "LF"
        size_b = len(self.code_text.get("1.0", "end-1c").encode("utf-8", errors="replace"))
        self.meta_status_lbl.configure(text=f"{enc} · {eol} · {_format_byte_size(size_b)}")

    def _on_code_key(self, event):
        """Salt-okunur modda yazma tuşlarını engeller; izinli kısayollara izin verir."""
        if self.read_only:
            if event.keysym in ("F1", "F3", "Escape") or (event.state & 0x20000):
                return None
            return self._on_readonly_key(event)
        return None

    def _on_text_modified(self, _event=None):
        """Kod metni değiştiğinde kirli durumu, satır numaralarını, renklendirmeyi ve doğrulamayı günceller."""
        try:
            self.code_text.edit_modified(False)
        except tk.TclError:
            return
        if self._suppress_modified:
            return
        cur_text = self.code_text.get("1.0", "end-1c")
        self.line_count = cur_text.count("\n") + (1 if cur_text else 0)
        new_dirty = self._compute_hash(cur_text) != self._saved_content_hash
        if new_dirty != self.is_dirty:
            self.is_dirty = new_dirty
            self._update_window_title()
            self._update_save_button_ui()
        self._update_gutter()
        self._schedule_rehighlight()
        self._schedule_json_validation()
        if getattr(self, "live_diff_enabled", False):
            self._json_debouncer.schedule("live_diff", 200, self.refresh_json_live_diff)
        self._update_cursor_status()
        self._update_meta_status()

    def _update_cursor_status(self):
        """İmleç satır/sütun bilgisini, aktif satır vurgusunu ve parantez eşleştirmesini günceller."""
        try:
            pos = self.code_text.index("insert").split(".")
        except tk.TclError:
            return
        ln = pos[0] if pos else "1"
        col = str(int(pos[1]) + 1) if len(pos) > 1 else "1"
        self.code_text.tag_remove("active_line", "1.0", "end")
        self.code_text.tag_add("active_line", f"{ln}.0", f"{ln}.0 lineend+1c")
        self._highlight_matching_bracket()
        mode_txt = "Salt-Okunur" if self.read_only else "Düzenleme"
        self.status_lbl.configure(text=f"Satır: {ln}, Sütun: {col}  |  {mode_txt}")

    def _update_save_button_ui(self):
        """Kaydet düğmesinin kirli (*) görünümünü günceller."""
        if not hasattr(self, "save_btn"):
            return
        if self.is_dirty:
            self.save_btn.configure(text="💾 Kaydet *", width=92, fg_color="#1f538d", hover_color="#2a67ad")
        else:
            self.save_btn.configure(text="💾 Kaydet", width=92, fg_color="#37474f", hover_color="#455a64")

    def _refresh_mode_ui(self):
        """Aktif Salt-Okunur / Düzenleme moduna göre başlık, üst menü ve iki araç çubuğunu yeniler."""
        self._update_window_title()
        self._update_save_button_ui()
        if self.is_protected_context:
            self.mode_btn.configure(text="🔒 Farklı Kaydet & Düzenle", width=172, fg_color="#5d4037", hover_color="#795548")
        elif self.read_only:
            self.mode_btn.configure(text="🔒 Salt-Okunur", width=136, fg_color="#455a64", hover_color="#546e7a")
        else:
            self.mode_btn.configure(text="✏️ Düzenleme Modu", width=148, fg_color="#2e7d32", hover_color="#1b5e20")

        self._refresh_toolbars_for_mode()
        self._build_json_menubar()
        if self._last_validation:
            self._sync_minified_banner(self._last_validation.get("is_minified", False))

    def on_mode_button_click(self):
        """Korumalı bağlamda Farklı Kaydet & Düzenle akışını, yerel dosyada mod geçişini başlatır."""
        if self.is_protected_context:
            self.save_copy_and_edit()
            return
        self.set_read_only(not self.read_only)

    def set_read_only(self, read_only):
        """Salt-okunur ve düzenleme modları arasında güvenli geçiş yapar; salt-okunurda Değiştir ve Disk Farkını kapatır."""
        target = True if self.is_protected_context else bool(read_only)
        self.read_only = target
        if target and getattr(self, "replace_bar_visible", False):
            self.toggle_replace_bar(show=False)
        if target and getattr(self, "live_diff_enabled", False):
            self.toggle_json_live_diff(show=False)
        self._refresh_mode_ui()
        self._update_cursor_status()

    def undo_edit(self, _event=None):
        """Düzenleme modunda son değişikliği geri alır (Ctrl+Z)."""
        if self.read_only:
            return "break"
        try:
            self.code_text.edit_undo()
        except tk.TclError:
            pass
        self._update_cursor_status()
        return "break"

    def redo_edit(self, _event=None):
        """Düzenleme modunda geri alınan değişikliği yineler (Ctrl+Y)."""
        if self.read_only:
            return "break"
        try:
            self.code_text.edit_redo()
        except tk.TclError:
            pass
        self._update_cursor_status()
        return "break"

    def cut_selected_text(self, _event=None):
        """Seçili metni panoya keser (Ctrl+X)."""
        if self.read_only:
            return "break"
        try:
            sel = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)
            with atomic_text_undo(self.code_text):
                self.code_text.delete("sel.first", "sel.last")
            self._update_cursor_status()
        return "break"

    def paste_from_clipboard(self, _event=None):
        """Panodaki metni imleç konumuna yapıştırır (Ctrl+V)."""
        if self.read_only:
            return "break"
        try:
            clip = self.clipboard_get()
        except tk.TclError:
            return "break"
        if clip:
            with atomic_text_undo(self.code_text):
                try:
                    self.code_text.delete("sel.first", "sel.last")
                except tk.TclError:
                    pass
                self.code_text.insert("insert", clip)
            self._update_cursor_status()
        return "break"

    def select_all_text(self, _event=None):
        """Kod alanındaki tüm JSON metnini seçer (Ctrl+A)."""
        self.code_text.tag_add("sel", "1.0", "end-1c")
        self.code_text.mark_set("insert", "end-1c")
        return "break"

    def goto_line_dialog(self):
        """Kullanıcıdan satır numarası alıp doğrudan o satıra zıplar (Ctrl+G)."""
        num = simpledialog.askinteger(
            "Satıra Git",
            f"Satır numarası girin (1 - {max(1, self.line_count)}):",
            minvalue=1,
            maxvalue=max(1, self.line_count),
            parent=self,
        )
        if num:
            self.code_text.mark_set("insert", f"{num}.0")
            self.code_text.see(f"{num}.0")
            self._update_cursor_status()
            self.code_text.focus_set()

    def apply_editor_font_size(self):
        """Kod alanı ve satır numaralarının yazı tipi boyutunu günceller."""
        self.code_text.configure(font=("Consolas", self.font_size))
        self.gutter.configure(font=("Consolas", self.font_size))

    def change_font_size(self, delta):
        """Yazı tipi boyutunu büyütür/küçültür ve SQLite ayarlarına kaydeder."""
        self.font_size = max(9, min(24, self.font_size + delta))
        self.apply_editor_font_size()
        save_font_size(self.db, "json_viewer_font_size", self.font_size)

    def toggle_wrap(self):
        """Uzun satırlar için satır kaydırma (Word Wrap) modunu açar veya kapatır (Alt+Z)."""
        self.wrap_enabled = not self.wrap_enabled
        self.code_text.configure(wrap="word" if self.wrap_enabled else "none")
        self._sync_toolbar_toggle_states()

    def copy_all_json(self):
        """Editördeki tüm JSON içeriğini panoya kopyalar."""
        self.full_text = self.code_text.get("1.0", "end-1c")
        self._copy_full_text_to_clipboard("JSON içeriğinin tamamı panoya kopyalandı.")

    def show_context_menu(self, event):
        """Kod alanında sağ tık bağlam menüsünü aktif moda göre gösterir."""
        self.context_menu.delete(0, "end")
        if not self.read_only:
            self.context_menu.add_command(label="↩️ Geri Al (Ctrl+Z)", command=self.undo_edit)
            self.context_menu.add_command(label="↪️ Yinele (Ctrl+Y)", command=self.redo_edit)
            self.context_menu.add_separator()
            self.context_menu.add_command(label="✨ Güzel Biçimlendir (Ctrl+Shift+F)", command=lambda: self.format_pretty_json())
            self.context_menu.add_command(label="🗜️ Sıkıştır (Ctrl+Shift+M)", command=self.minify_current_json)
            self.context_menu.add_command(label="🔤 Anahtarları Sırala (A→Z)", command=lambda: self.format_pretty_json(sort_keys=True))
            self.context_menu.add_separator()
        self.context_menu.add_command(label="📋 Kopyala (Ctrl+C)", command=self.copy_selected_text)
        self.context_menu.add_command(label="📑 Tüm JSON'ı Kopyala", command=self.copy_all_json)
        self.context_menu.add_command(label="📍 Satıra Git... (Ctrl+G)", command=self.goto_line_dialog)
        self.context_menu.add_command(label="⏎ Satır Kaydırma (Alt+Z)", command=self.toggle_wrap)
        self._popup_context_menu(event)

    def _cancel_pending_timers(self):
        """Pencere kapanırken debouncer ve ağaç atlama vurgusu zamanlayıcılarını iptal eder."""
        debouncer = getattr(self, "_json_debouncer", None)
        if debouncer is not None:
            debouncer.cancel_all()
        flash_id = getattr(self, "_goto_flash_after_id", None)
        if flash_id is not None:
            self._goto_flash_after_id = None
            try:
                self.after_cancel(flash_id)
            except tk.TclError:
                pass

    def destroy(self):
        """Pencere yok edilmeden önce bekleyen Tkinter zamanlayıcılarını temizler."""
        self._cancel_pending_timers()
        super().destroy()

    def _on_close(self):
        """Kaydedilmemiş değişiklik varsa kullanıcıya Kaydet/Kaydetme/İptal sorarak pencereyi kapatır."""
        if self.is_dirty and not self.read_only:
            ans = messagebox.askyesnocancel(
                "Kaydedilmemiş Değişiklikler",
                f"'{os.path.basename(self.file_path) if self.file_path else 'Adsız.json'}' dosyasında kaydedilmemiş değişiklikler var.\n\n"
                "Kapatmadan önce kaydetmek ister misiniz?",
                parent=self,
            )
            if ans is None:
                return
            if ans and not self.save_file():
                return
        self._cancel_pending_timers()
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
