"""Python Editör için Ctrl + Tık / F12 Tanıma Git (Go to Definition) ve sekmeler arası Alt+Sol/Sağ gezinti geçmişi Mixin'i."""

import os
import tkinter as tk
from ib_editor.ib_py_ast_analyzer import extract_identifier_at_position, resolve_symbol_definition
from ib_editor.ib_py_symbol_resolver import build_symbol_hover_info

_GOTO_TOOLTIP_DELAY_MS = 110
_GOTO_BADGE_COLORS = {
    "Sınıf": ("#3b2354", "#d2a8ff"),
    "Metot": ("#1f3a5f", "#79c0ff"),
    "Async Metot": ("#1f3a5f", "#79c0ff"),
    "Fonksiyon": ("#1b3a24", "#7ee787"),
    "Async Fonksiyon": ("#1b3a24", "#7ee787"),
    "Öznitelik": ("#3d2f12", "#f2cc60"),
    "Sabit": ("#3d2f12", "#ffa657"),
}


class PyEditorGotoMixin:
    """Editörde Ctrl + Tık veya F12 ile aynı dosya ve proje içi diğer .py dosyalarındaki tanımlara atlamayı sağlar."""

    def _init_goto_state(self):
        """Tanıma gitme vurgu, önizleme tooltip ve geri/ileri gezinti geçmişi yığınlarını başlatır."""
        self._nav_back_stack = []
        self._nav_forward_stack = []
        self._goto_hover_widget = None
        self._goto_hover_range = None
        self._goto_flash_after_id = None
        self._goto_tooltip_win = None
        self._goto_tooltip_after_id = None
        self._goto_tooltip_span = None
        self._goto_last_resolved = None

    def _bind_goto_events(self, txt):
        """Verilen tk.Text bileşenine Ctrl + Hover link/tooltip vurgusu ve Ctrl + Tık tanıma gitme olaylarını bağlar."""
        txt.tag_configure("goto_link", foreground="#58a6ff", underline=True)
        txt.tag_configure("goto_flash", background="#1f4e78")
        txt.tag_raise("goto_link")
        txt.tag_raise("sel")

        txt.bind("<Control-Button-1>", self._on_ctrl_click_goto)
        txt.bind("<Motion>", self._on_code_mouse_motion, add="+")
        txt.bind("<Leave>", lambda _e: self._clear_goto_hover(), add="+")
        txt.bind("<FocusOut>", lambda _e: self._clear_goto_hover(), add="+")
        txt.bind("<KeyPress>", self._on_goto_keypress_hide_tooltip, add="+")

    def _on_goto_keypress_hide_tooltip(self, event=None):
        """Control tuşları dışındaki bir tuşa basıldığında tanım önizleme tooltip'ini gizler."""
        ks = str(getattr(event, "keysym", "") or "")
        if ks not in ("Control_L", "Control_R"):
            self._hide_goto_tooltip()

    def _hide_goto_tooltip(self):
        """Bekleyen tooltip zamanlayıcısını iptal eder ve açık önizleme penceresini kapatır."""
        job_id = getattr(self, "_goto_tooltip_after_id", None)
        if job_id is not None:
            try:
                self.after_cancel(job_id)
            except tk.TclError:
                pass
            self._goto_tooltip_after_id = None
        self._goto_tooltip_span = None
        win = getattr(self, "_goto_tooltip_win", None)
        self._goto_tooltip_win = None
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass

    def _schedule_goto_tooltip(self, txt, span, resolved, x_root, y_root):
        """Tanım önizleme tooltip penceresini kısa gecikme (debounce) ile zamanlar."""
        self._hide_goto_tooltip()
        self._goto_tooltip_span = span
        self._goto_last_resolved = resolved
        try:
            self._goto_tooltip_after_id = self.after(
                _GOTO_TOOLTIP_DELAY_MS,
                lambda w=txt, sp=span, res=resolved, xr=x_root, yr=y_root: self._show_goto_tooltip(w, sp, res, xr, yr),
            )
        except tk.TclError:
            self._goto_tooltip_after_id = None

    def _show_goto_tooltip(self, txt, span, resolved, x_root, y_root):
        """Çözümlenmiş tanım için koyu temalı, çerçeveli önizleme tooltip penceresini açar."""
        self._goto_tooltip_after_id = None
        if self._goto_hover_widget is not txt or self._goto_hover_range != span:
            return
        try:
            if not self.winfo_exists() or not txt.winfo_exists():
                return
            current_code = txt.get("1.0", "end-1c")
        except tk.TclError:
            return

        cur_path = getattr(self, "file_path", "") or ""
        info = build_symbol_hover_info(resolved, current_code=current_code, current_file_path=cur_path)
        if not info:
            return

        self._hide_goto_tooltip()
        self._goto_tooltip_span = span
        tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        try:
            tip.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        tip.configure(bg="#384459", padx=1, pady=1)

        inner = tk.Frame(tip, bg="#1b222c", padx=10, pady=8)
        inner.pack(fill="both", expand=True)

        sz = max(9, int(getattr(self, "font_size", 13) or 13))
        hdr = tk.Frame(inner, bg="#1b222c")
        hdr.pack(fill="x", anchor="w")
        badge_bg, badge_fg = _GOTO_BADGE_COLORS.get(info["kind_label"], ("#2d333b", "#cfd8dc"))
        tk.Label(
            hdr, text=f" {info['kind_label']} ", bg=badge_bg, fg=badge_fg,
            font=("Segoe UI", sz, "bold"), padx=4, pady=1,
        ).pack(side="left", padx=(0, 6))
        tk.Label(
            hdr, text=info["signature"], bg="#1b222c", fg="#79c0ff",
            font=("Consolas", sz, "bold"), anchor="w", justify="left",
        ).pack(side="left", fill="x")

        tk.Label(
            inner, text=f"Konum: {info['location_text']}", bg="#1b222c", fg="#b0bec5",
            font=("Segoe UI", sz), anchor="w",
        ).pack(fill="x", anchor="w", pady=(4, 0))
        if info.get("enclosing_class"):
            tk.Label(
                inner, text=f"Sınıf: {info['enclosing_class']}", bg="#1b222c", fg="#d2a8ff",
                font=("Segoe UI", sz), anchor="w",
            ).pack(fill="x", anchor="w", pady=(1, 0))

        body_text = info.get("docstring") or ""
        preview_lines = info.get("preview_lines") or []
        if body_text or preview_lines:
            tk.Frame(inner, bg="#30363d", height=1).pack(fill="x", pady=(6, 5))
        if body_text:
            tk.Label(
                inner, text=body_text, bg="#1b222c", fg="#e6edf3",
                font=("Segoe UI", sz), anchor="w", justify="left", wraplength=max(520, sz * 44),
            ).pack(fill="x", anchor="w")
        elif preview_lines:
            tk.Label(
                inner, text="\n".join(preview_lines), bg="#11161d", fg="#c9d1d9",
                font=("Consolas", sz), anchor="w", justify="left", padx=6, pady=4,
            ).pack(fill="x", anchor="w")

        tk.Label(
            inner, text="Ctrl + Sol Tık: Tanıma git  •  Alt + ←: Geri dön",
            bg="#1b222c", fg="#78909c", font=("Segoe UI", sz), anchor="w",
        ).pack(fill="x", anchor="w", pady=(6, 0))

        tip.update_idletasks()
        tw, th = tip.winfo_reqwidth(), tip.winfo_reqheight()
        sw, sh = tip.winfo_screenwidth(), tip.winfo_screenheight()
        px = min(max(8, int(x_root) + 14), max(8, sw - tw - 12))
        py = int(y_root) + 20
        if py + th > sh - 12:
            py = max(8, int(y_root) - th - 12)
        tip.wm_geometry(f"+{px}+{py}")
        self._goto_tooltip_win = tip

    def _clear_goto_hover(self, _event=None):
        """Ctrl + Hover ile eklenen mavi bağlantı alt çizgisini, tooltip'i ve el imlecini temizler."""
        self._hide_goto_tooltip()
        self._goto_last_resolved = None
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
                self._schedule_goto_tooltip(txt, span, resolved, event.x_root, event.y_root)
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
