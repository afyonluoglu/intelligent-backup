"""Python Editör için Ctrl + Tık / F12 Tanıma Git (Go to Definition) ve sekmeler arası Alt+Sol/Sağ gezinti geçmişi Mixin'i."""

import os
import tkinter as tk
from ib_editor.ib_py_ast_analyzer import extract_identifier_at_position, resolve_symbol_definition


class PyEditorGotoMixin:
    """Editörde Ctrl + Tık veya F12 ile aynı dosya ve proje içi diğer .py dosyalarındaki tanımlara atlamayı sağlar."""

    def _init_goto_state(self):
        """Tanıma gitme vurgu ve geri/ileri gezinti geçmişi yığınlarını başlatır."""
        self._nav_back_stack = []
        self._nav_forward_stack = []
        self._goto_hover_widget = None
        self._goto_hover_range = None
        self._goto_flash_after_id = None

    def _bind_goto_events(self, txt):
        """Verilen tk.Text bileşenine Ctrl + Hover link vurgusu ve Ctrl + Tık tanıma gitme olaylarını bağlar."""
        txt.tag_configure("goto_link", foreground="#58a6ff", underline=True)
        txt.tag_configure("goto_flash", background="#1f4e78")
        txt.tag_raise("goto_link")
        txt.tag_raise("sel")

        txt.bind("<Control-Button-1>", self._on_ctrl_click_goto)
        txt.bind("<Motion>", self._on_code_mouse_motion, add="+")
        txt.bind("<Leave>", lambda _e: self._clear_goto_hover(), add="+")

    def _clear_goto_hover(self, _event=None):
        """Ctrl + Hover ile eklenen mavi bağlantı alt çizgisini ve el imlecini temizler."""
        w = getattr(self, "_goto_hover_widget", None)
        self._goto_hover_widget = None
        self._goto_hover_range = None
        if w is not None:
            try:
                if w.winfo_exists():
                    w.tag_remove("goto_link", "1.0", "end")
                    w.configure(cursor="xterm")
            except tk.TclError:
                pass

    def _on_code_mouse_motion(self, event):
        """Ctrl tuşu basılıyken fare altındaki çözümlenebilir sembolü altı çizili mavi bağlantı gibi vurgular."""
        ctrl_held = bool(getattr(event, "state", 0) & 0x4)
        if not ctrl_held:
            if self._goto_hover_widget is not None:
                self._clear_goto_hover()
            return

        txt = event.widget
        try:
            idx = txt.index(f"@{event.x},{event.y}")
            line_no, col_no = (int(p) for p in str(idx).split("."))
            line_text = txt.get(f"{line_no}.0", f"{line_no}.end")
        except (tk.TclError, ValueError):
            self._clear_goto_hover()
            return

        ident = extract_identifier_at_position(line_text, col_no)
        if not ident:
            self._clear_goto_hover()
            return

        span = (f"{line_no}.{ident['start_col']}", f"{line_no}.{ident['end_col']}")
        if self._goto_hover_widget is txt and self._goto_hover_range == span:
            return

        code = txt.get("1.0", "end-1c")
        resolved = resolve_symbol_definition(
            code,
            getattr(self, "file_path", ""),
            ident["word"],
            cursor_line=line_no,
            qualifier=ident.get("qualifier"),
        )
        self._clear_goto_hover()
        if resolved:
            try:
                txt.tag_add("goto_link", span[0], span[1])
                txt.configure(cursor="hand2")
                self._goto_hover_widget = txt
                self._goto_hover_range = span
            except tk.TclError:
                pass

    def _on_ctrl_click_goto(self, event):
        """Ctrl + Sol Tık yapıldığında imleç altındaki metodun/sınıfın tanımına atlar."""
        txt = event.widget
        try:
            idx = txt.index(f"@{event.x},{event.y}")
        except tk.TclError:
            return None
        self._clear_goto_hover()
        if self.goto_definition_at_index(idx):
            return "break"
        return None

    def _get_current_nav_location(self, tk_index=None):
        """Aktif sekme, dosya yolu ve verilen (veya imleç) konumunu gezinti geçmişi kaydı olarak döndürür."""
        try:
            cur_idx = str(self.code_text.index(tk_index or "insert"))
            ln, col = (int(p) for p in cur_idx.split("."))
        except (tk.TclError, ValueError):
            ln, col = 1, 0
        return {
            "tab_id": getattr(self, "_active_tab_id", None),
            "file_path": getattr(self, "file_path", "") or "",
            "line": ln,
            "col": col,
        }

    def _jump_to_line_and_flash(self, line_no, col_no=0):
        """Aktif sekmede belirtilen satıra zıplar, ekranı ortalar ve kısa süreli vurgu gösterir."""
        try:
            target_line = max(1, min(max(1, int(self.line_count)), int(line_no)))
            target_col = max(0, int(col_no or 0))
            idx = f"{target_line}.{target_col}"
            self.code_text.mark_set("insert", idx)
            self.code_text.see(idx)
            self._update_cursor_status()
            self.code_text.focus_set()

            self.code_text.tag_remove("goto_flash", "1.0", "end")
            self.code_text.tag_add("goto_flash", f"{target_line}.0", f"{target_line}.0 lineend+1c")
            self.code_text.tag_raise("goto_flash", "active_line")
            if self._goto_flash_after_id is not None:
                try:
                    self.after_cancel(self._goto_flash_after_id)
                except tk.TclError:
                    pass
            target_widget = self.code_text
            self._goto_flash_after_id = self.after(
                750,
                lambda w=target_widget: self._clear_goto_flash(w),
            )
        except tk.TclError:
            pass

    def _clear_goto_flash(self, widget):
        """Tanıma atlama sonrasında eklenen geçici vurguyu temizler."""
        self._goto_flash_after_id = None
        try:
            if widget and widget.winfo_exists():
                widget.tag_remove("goto_flash", "1.0", "end")
        except tk.TclError:
            pass

    def goto_definition_at_index(self, tk_index=None):
        """Verilen (veya aktif imleç) konumdaki metot/fonksiyon/sınıf tanımına aynı veya yeni sekmede atlar (F12 / Ctrl+Tık)."""
        try:
            idx = str(self.code_text.index(tk_index or "insert"))
            line_no, col_no = (int(p) for p in idx.split("."))
            line_text = self.code_text.get(f"{line_no}.0", f"{line_no}.end")
            code = self.code_text.get("1.0", "end-1c")
        except (tk.TclError, ValueError):
            return False

        ident = extract_identifier_at_position(line_text, col_no)
        if not ident:
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text="ℹ️ İmleç altında geçerli bir sembol adı yok")
            return False

        cur_path = getattr(self, "file_path", "") or ""
        resolved = resolve_symbol_definition(
            code,
            cur_path,
            ident["word"],
            cursor_line=line_no,
            qualifier=ident.get("qualifier"),
        )
        if not resolved:
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text=f"ℹ️ Tanım bulunamadı: {ident['word']}")
            return False

        origin = self._get_current_nav_location(idx)
        target_line = int(resolved["line"])
        target_col = int(resolved.get("col", 0) or 0)
        target_path = resolved.get("file_path") or cur_path

        if resolved.get("in_current_file"):
            if target_line == origin["line"]:
                self._jump_to_line_and_flash(target_line, target_col)
                return True
            self._nav_back_stack.append(origin)
            self._nav_forward_stack.clear()
            self._jump_to_line_and_flash(target_line, target_col)
            return True

        if target_path and os.path.isfile(target_path):
            try:
                self.code_text.mark_set("insert", idx)
            except tk.TclError:
                pass
            self._nav_back_stack.append(origin)
            self._nav_forward_stack.clear()
            self.open_file_in_new_tab(
                target_path,
                read_only=True if getattr(self, "read_only", False) else None,
                target_line=target_line,
            )
            return True
        return False

    def _navigate_to_history_entry(self, entry):
        """Gezinti geçmişindeki bir sekme/dosya ve satır konumuna geçiş yapar."""
        tab = self._get_tab_by_id(entry.get("tab_id")) if hasattr(self, "_get_tab_by_id") else None
        if tab is not None:
            self.switch_to_tab(tab["id"], focus_editor=True)
            self._jump_to_line_and_flash(entry.get("line", 1), entry.get("col", 0))
            return True
        fp = entry.get("file_path") or ""
        if fp and os.path.isfile(fp) and hasattr(self, "open_file_in_new_tab"):
            self.open_file_in_new_tab(fp, target_line=entry.get("line", 1))
            return True
        return False

    def jump_nav_back(self, _event=None):
        """Alt + Sol Ok ile tanıma gitmeden önceki satır veya sekmeye geri döner."""
        if not self._nav_back_stack:
            return "break"
        current = self._get_current_nav_location()
        prev = self._nav_back_stack.pop()
        self._nav_forward_stack.append(current)
        self._navigate_to_history_entry(prev)
        return "break"

    def jump_nav_forward(self, _event=None):
        """Alt + Sağ Ok ile geri dönülen konumdan sonraki tanıma ileri gider."""
        if not self._nav_forward_stack:
            return "break"
        current = self._get_current_nav_location()
        nxt = self._nav_forward_stack.pop()
        self._nav_back_stack.append(current)
        self._navigate_to_history_entry(nxt)
        return "break"
