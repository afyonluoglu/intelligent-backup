"""Python editörü ve Markdown görüntüleyici için ortak ViewerBaseMixin ve metin arama yardımcıları."""

import os
import re
import tkinter as tk
from tkinter import messagebox
from ib_core.ib_safety_utils import reveal_in_explorer
from ib_ui.restore.ib_version_diff_helpers import DIFF_LINE_BG_COLORS
from ib_ui.explorer.ib_window_utils import enable_maximize_button
from ib_ui.viewers.ib_md_emoji_renderer import extract_text_with_emojis

_ALLOWED_READONLY_KEYS = frozenset({
    "Up", "Down", "Left", "Right", "Home", "End", "Prior", "Next",
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
    "Escape", "F1", "F2", "F3", "F5", "F10", "F11", "Tab",
})

_NON_EDIT_SEARCH_KEYSYMS = frozenset({
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
    "Return", "KP_Enter", "Escape", "Tab", "ISO_Left_Tab",
    "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
    "Caps_Lock", "Num_Lock", "Scroll_Lock",
    "Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next",
})


def highlight_text_search_matches(text_widget, query, match_tag="search_match", active_tag="search_active", nocase=True):
    """Verilen Tk Text bileşeninde aranan metnin tüm eşleşmelerini vurgular ve (start, end) aralığını döndürür."""
    text_widget.tag_remove(match_tag, "1.0", "end")
    text_widget.tag_remove(active_tag, "1.0", "end")
    q = (query or "").strip()
    if not q:
        return []

    matches = []
    start = "1.0"
    q_len = len(q)
    while True:
        pos = text_widget.search(q, start, stopindex="end", nocase=nocase)
        if not pos:
            break
        end_pos = f"{pos}+{q_len}c"
        text_widget.tag_add(match_tag, pos, end_pos)
        matches.append((pos, end_pos))
        start = end_pos
    return matches


def step_search_match_index(current_idx, total_count, step=1):
    """Arama eşleşme listesinde ileri (+1) veya geri (-1) döngüsel indeks hesaplar."""
    if total_count <= 0:
        return -1
    if current_idx < 0:
        return 0 if step >= 0 else total_count - 1
    return (current_idx + step) % total_count


class ViewerBaseMixin:
    """Tam ekran Python ve Markdown görüntüleyicileri için ortak arama, kopyalama ve klasör açma metotlarını sağlayan Mixin."""

    def DEPR_enable_window_maximize(self, bind_f11=True):
        """Windows transient alt pencerelerinde başlık çubuğu maksimize düğmesini ve isteğe bağlı F11 kısayolunu etkinleştirir."""
        # try:
        #     self.resizable(True, True)
        # except tk.TclError:
        #     pass
        self.after(60, lambda: enable_maximize_button(self) if self.winfo_exists() else None)
        self.after(220, lambda: enable_maximize_button(self) if self.winfo_exists() else None)
        if bind_f11:
            self.bind("<F11>", self.toggle_maximize)
    
    def enable_window_maximize(self, bind_f11=True, start_maximized=True):
        """Windows transient alt pencerelerinde başlık çubuğu maksimize düğmesini ve isteğe bağlı F11 kısayolunu etkinleştirir."""
        after_ids = []
        self._maximize_after_ids = after_ids

        def _schedule(delay_ms, callback):
            try:
                job_id = self.after(delay_ms, callback)
                after_ids.append(job_id)
                return job_id
            except tk.TclError:
                return None

        def _cancel_all(event=None):
            if event is not None and event.widget is not self:
                return
            for job_id in list(after_ids):
                try:
                    self.after_cancel(job_id)
                except tk.TclError:
                    pass
            after_ids.clear()

        def _apply_max_btn():
            try:
                if self.winfo_exists():
                    enable_maximize_button(self)
            except tk.TclError:
                pass

        def _apply_initial_maximize():
            try:
                if self.winfo_exists() and self.state() != "zoomed":
                    self.state("zoomed")
            except tk.TclError:
                pass

        def _on_window_map(event):
            if event.widget is self:
                _schedule(20, _apply_max_btn)

        self.bind("<Map>", _on_window_map, add="+")
        self.bind("<Destroy>", _cancel_all, add="+")
        if start_maximized:
            _schedule(70, _apply_initial_maximize)
        _schedule(260, _apply_max_btn)
        if bind_f11:
            self.bind("<F11>", self.toggle_maximize)

    def toggle_maximize(self, _event=None):
        """Pencereyi ekranı kapla (zoomed) ve normal boyut arasında değiştirir."""
        try:
            next_state = "normal" if self.state() == "zoomed" else "zoomed"
            self.state(next_state)
        except tk.TclError:
            pass
        return "break"

    def _get_viewer_text(self):
        """Alt sınıftaki aktif metin widget'ını döndürür."""
        if hasattr(self, "code_text"):
            return self.code_text
        if hasattr(self, "doc_text"):
            return self.doc_text
        return None

    def _on_readonly_key(self, event):
        """Salt okunur alanda yalnızca izin verilen kısayol ve gezinme tuşlarına izin verir."""
        if event.keysym in _ALLOWED_READONLY_KEYS:
            return None
        if event.state & 0x4:
            if event.keysym.lower() in ("c", "a", "f", "g", "e", "q", "w", "b", "r", "o", "plus", "minus", "equal", "0", "kp_add", "kp_subtract", "kp_0"):
                return None
        return "break"

    def _focus_search(self):
        """Arama kutusuna odaklanır ve mevcut metni seçer."""
        if hasattr(self, "search_entry"):
            self.search_entry.focus_set()
            try:
                self.search_entry.select_range(0, "end")
            except Exception:
                pass
        return "break"

    def _on_search_entry_key_release(self, event=None, schedule_fn=None):
        """Arama kutusunda yalnızca sorgu metni değiştiğinde (F3, Shift+F3, Enter vb. tuşları yoksayarak) aramayı tetikler."""
        if event is not None and getattr(event, "keysym", "") in _NON_EDIT_SEARCH_KEYSYMS:
            return None
        cur_q = self.search_var.get() if hasattr(self, "search_var") else ""
        if cur_q == getattr(self, "_last_search_query", None):
            return None
        if callable(schedule_fn):
            schedule_fn(self.perform_search)
        else:
            self.perform_search()
        return None

    def _prepare_search_navigation(self):
        """Eşleşme gezintisi öncesi bekleyen gecikmeli aramayı iptal eder ve sorgu değiştiyse aramayı hemen yeniler."""
        for attr, key in (("_md_search_debouncer", "md_search"), ("_search_debouncer", "docx_search")):
            debouncer = getattr(self, attr, None)
            if debouncer is not None:
                debouncer.cancel(key)
        if hasattr(self, "search_var"):
            cur_q = self.search_var.get()
            last_q = getattr(self, "_last_search_query", None)
            if last_q is not None and cur_q != last_q:
                self.perform_search()
                return False
        return True

    def perform_search(self):
        """Metinde aktif seçeneklerle (Aa, \\b, Regex) tüm eşleşmeleri bulup vurgular."""
        txt = self._get_viewer_text()
        if txt is None:
            return
        tb = getattr(txt, "_textbox", txt)
        q = self.search_var.get() if hasattr(self, "search_var") else ""
        self._last_search_query = q
        self._search_matches = highlight_text_search_matches(tb, q, nocase=True)
        self._search_idx = 0 if self._search_matches else -1
        if hasattr(self, "search_count_lbl"):
            if not q.strip():
                self.search_count_lbl.configure(text="")
            elif self._search_matches:
                self.search_count_lbl.configure(text=f"1/{len(self._search_matches)}")
            else:
                self.search_count_lbl.configure(text="0/0")
        if self._search_matches:
            self._highlight_current_match()

    def _highlight_current_match(self):
        """Aktif arama eşleşmesini öne çıkarır ve görünür alana kaydırır."""
        txt = self._get_viewer_text()
        matches = getattr(self, "_search_matches", [])
        idx = getattr(self, "_search_idx", -1)
        if txt is None or not matches or not (0 <= idx < len(matches)):
            return
        tb = getattr(txt, "_textbox", txt)
        tb.tag_remove("search_active", "1.0", "end")
        s_pos, e_pos = matches[idx]
        tb.tag_add("search_active", s_pos, e_pos)
        tb.see(s_pos)
        if hasattr(self, "search_count_lbl"):
            self.search_count_lbl.configure(text=f"{idx + 1}/{len(matches)}")

    def find_next(self):
        """Bir sonraki arama eşleşmesine atlar."""
        if not self._prepare_search_navigation():
            return
        matches = getattr(self, "_search_matches", [])
        if not matches:
            self.perform_search()
            return
        self._search_idx = step_search_match_index(getattr(self, "_search_idx", -1), len(matches), 1)
        self._highlight_current_match()

    def find_prev(self):
        """Bir önceki arama eşleşmesine atlar."""
        if not self._prepare_search_navigation():
            return
        matches = getattr(self, "_search_matches", [])
        if not matches:
            self.perform_search()
            return
        self._search_idx = step_search_match_index(getattr(self, "_search_idx", -1), len(matches), -1)
        self._highlight_current_match()

    def copy_selected_text(self):
        """Görüntüleyicide veya tablo hücresinde seçili olan metni panoya kopyalar."""
        txt = self._get_viewer_text()
        sel = ""
        if txt is not None:
            tb = getattr(txt, "_textbox", txt)
            try:
                if getattr(tb, "_md_image_meta", None):
                    sel = extract_text_with_emojis(tb, "sel.first", "sel.last")
                else:
                    sel = tb.get("sel.first", "sel.last")
            except tk.TclError:
                sel = ""
        if not sel and hasattr(self, "_get_table_cell_selection_text"):
            sel = str(self._get_table_cell_selection_text() or "")
        if sel:
            self.clipboard_clear()
            self.clipboard_append(sel)

    def search_selected_text(self):
        """Seçili metni arama kutusuna aktararak belgede arar."""
        txt = self._get_viewer_text()
        if not hasattr(self, "search_var"):
            return
        sel = ""
        if txt is not None:
            tb = getattr(txt, "_textbox", txt)
            try:
                sel = tb.get("sel.first", "sel.last").strip()
            except tk.TclError:
                sel = ""
        if not sel and hasattr(self, "_get_table_cell_selection_text"):
            sel = str(self._get_table_cell_selection_text() or "").strip()
        if sel:
            self.search_var.set(sel)
            self.perform_search()

    def open_containing_folder(self):
        """Dosyanın bulunduğu klasörü Windows Gezgini'nde açar."""
        fp = getattr(self, "file_path", "")
        if fp and os.path.exists(fp):
            reveal_in_explorer(fp)

    def _popup_context_menu(self, event):
        """Hazırlanan bağlam menüsünü fare konumunda açar ve serbest bırakır."""
        menu = getattr(self, "context_menu", None)
        if menu is not None:
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

    def apply_diff_line_tags(self, text_widget, diff_line_tags):
        """Karşılaştırmadan gelen satır farkı arka plan renklerini (eklenen/silinen/değişen) uygular."""
        if not text_widget or not diff_line_tags:
            return
        tb = getattr(text_widget, "_textbox", text_widget)
        for key, bg in DIFF_LINE_BG_COLORS.items():
            tb.tag_configure(f"diff_{key}", background=bg)
        for ln, tag_key in diff_line_tags.items():
            if tag_key in DIFF_LINE_BG_COLORS:
                tb.tag_add(f"diff_{tag_key}", f"{ln}.0", f"{ln}.0 lineend+1c")

    def _load_file_content(self):
        """Dosyanın tüm içeriğini UTF-8 (gerekirse replace) olarak okur; satır ve kelime sayısını hesaplar."""
        fp = getattr(self, "file_path", "")
        try:
            with open(fp, "r", encoding="utf-8", errors="replace") as fh:
                raw = fh.read()
        except OSError as exc:
            raw = f"(Dosya okunamadı: {exc})"
        self.full_text = raw.replace("\r\n", "\n").replace("\r", "\n")
        self.line_count = self.full_text.count("\n") + (1 if self.full_text else 0)
        self.word_count = len(self.full_text.split())

    def _copy_full_text_to_clipboard(self, done_msg):
        """Dosyanın tüm metin içeriğini panoya kopyalar ve kullanıcıyı bilgilendirir."""
        txt = getattr(self, "full_text", "")
        self.clipboard_clear()
        self.clipboard_append(txt)
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"📋 {done_msg}")
        else:
            messagebox.showinfo("Kopyalandı", done_msg, parent=self)

    def _show_standard_context_menu(self, event, copy_all_label, copy_all_cmd, extra_commands=()):
        """Salt-okunur görüntüleyiciler için standart sağ tık bağlam menüsünü oluşturup gösterir."""
        menu = tk.Menu(
            self, tearoff=0, background="#232730", foreground="#e6edf3",
            activebackground="#1f538d", activeforeground="#ffffff", font=("Segoe UI", 13),
        )
        menu.add_command(label="Seçili Metni Kopyala", command=self.copy_selected_text)
        menu.add_command(label=copy_all_label, command=copy_all_cmd)
        menu.add_command(label="Seçili Metni Belgede Ara", command=self.search_selected_text)
        if extra_commands:
            menu.add_separator()
            for lbl, cmd in extra_commands:
                menu.add_command(label=lbl, command=cmd)
        menu.add_separator()
        menu.add_command(label="Bulunduğu Klasörü Aç", command=self.open_containing_folder)
        self.context_menu = menu
        self._popup_context_menu(event)
