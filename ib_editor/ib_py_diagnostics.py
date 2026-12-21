import re
import sys
import tkinter as tk
from tkinter import font as tkfont, messagebox, simpledialog
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_editor.ib_py_ast_analyzer import (
    check_python_syntax,
    collect_completion_candidates,
    extract_code_outline,
)

LINE_GUIDE_PRESETS = (0, 80, 100, 120)
LINE_GUIDE_SETTING_KEY = "py_editor_line_guide_limit"
LINE_GUIDE_MAX_LIMIT = 500
_TRAILING_PREFIX_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)$")


class PyDiagnosticsMixin:
    """Python editörü için canlı ast.parse sözdizimi kontrolü, gelişmiş durum çubuğu ve satır kılavuzu sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_diagnostics_state(self):
        """Canlı sözdizimi denetimi ve satır uzunluğu kılavuzu için durum değişkenlerini başlatır."""
        self._syntax_check_after_id = None
        self._syntax_error_info = None
        self._marked_gutter_err_line = None
        saved_guide = self.db.get_setting(LINE_GUIDE_SETTING_KEY, "0") if getattr(self, "db", None) else "0"
        try:
            parsed_guide = int(str(saved_guide).strip())
        except (TypeError, ValueError):
            parsed_guide = 0
        self.line_guide_limit = max(0, min(LINE_GUIDE_MAX_LIMIT, parsed_guide))
        self._line_guide_ruler = None
        self._python_ver_short = f"Python {sys.version_info.major}.{sys.version_info.minor}"
        self.outline_visible = False
        self._outline_items = []
        self._outline_filtered = []
        self.outline_filter_var = ctk.StringVar()
        self._ac_popup = None
        self._ac_listbox = None
        self._ac_prefix_start = None
        self._ac_items = []

    def _build_diagnostics_status_widgets(self, status_bar):
        """Alt durum çubuğuna sözdizimi durumu, satır kılavuzu ve kodlama/Python sürüm rozetlerini ekler."""
        self.code_text.tag_configure("line_guide_overflow", background="#4a371c")
        self.code_text.tag_configure("syntax_error_line", background="#5c1f1f", underline=True)
        try:
            self.code_text.tag_raise("line_guide_overflow", "active_line")
        except tk.TclError:
            self.code_text.tag_raise("line_guide_overflow")
        self.code_text.tag_raise("syntax_error_line")
        self.code_text.tag_raise("sel")
        self.gutter.tag_configure("gutter_error", foreground="#ef5350")
        self._line_guide_ruler = tk.Frame(
            getattr(self, "text_stack_frame", self.code_text), bg="#566173", width=1, bd=0, highlightthickness=0, takefocus=0
        )
        self.code_text.bind("<Configure>", lambda _e: self._update_line_guide_ruler(), add="+")

        self.syntax_status_lbl = ctk.CTkLabel(
            status_bar,
            text="✅ Sözdizimi Geçerli",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#81c784",
            cursor="hand2",
        )
        self.syntax_status_lbl.pack(side="right", padx=(6, 10))
        self.syntax_status_lbl.bind("<Button-1>", self.jump_to_syntax_error)

        init_guide_lbl = f"📏 Kılavuz: {self.line_guide_limit}" if self.line_guide_limit > 0 else "📏 Kılavuz: Kapalı"
        init_guide_clr = "#90caf9" if self.line_guide_limit > 0 else "#90a4ae"
        self.guide_status_lbl = ctk.CTkLabel(
            status_bar,
            text=init_guide_lbl,
            font=ctk.CTkFont(size=11),
            text_color=init_guide_clr,
            cursor="hand2",
        )
        self.guide_status_lbl.pack(side="right", padx=6)
        self.guide_status_lbl.bind("<Button-1>", self.cycle_line_length_guide)

        self.meta_status_lbl = ctk.CTkLabel(
            status_bar,
            text=f"UTF-8  |  LF  |  4 Boşluk  |  {self._python_ver_short}",
            font=ctk.CTkFont(size=11),
            text_color="#90a4ae",
        )
        self.meta_status_lbl.pack(side="right", padx=6)

    def _schedule_syntax_check(self, delay_ms=400):
        """Kullanıcı yazmayı bıraktıktan 400 ms sonra canlı sözdizimi denetimini zamanlar."""
        if self._syntax_check_after_id is not None:
            try:
                self.after_cancel(self._syntax_check_after_id)
            except tk.TclError:
                pass
            self._syntax_check_after_id = None
        try:
            self._syntax_check_after_id = self.after(delay_ms, self.run_syntax_check)
        except tk.TclError:
            self._syntax_check_after_id = None

    def run_syntax_check(self, interactive=False):
        """Editördeki kodu ast.parse ile denetler; interactive=True ise olumlu/olumsuz açık mesaj penceresi gösterir."""
        self._syntax_check_after_id = None
        try:
            if not self.winfo_exists():
                return None
            code = self.code_text.get("1.0", "end-1c")
        except tk.TclError:
            return None

        res = check_python_syntax(code, filename=self.file_path or "<editor>")
        self.code_text.tag_remove("syntax_error_line", "1.0", "end")

        if res["valid"]:
            self._syntax_error_info = None
            if hasattr(self, "syntax_status_lbl"):
                self.syntax_status_lbl.configure(text="✅ Sözdizimi Geçerli", text_color="#81c784")
        else:
            self._syntax_error_info = res
            err_line = min(max(1, res["line"]), max(1, self.line_count))
            err_col = res["col"]
            short_msg = res["message"][:52] + ("…" if len(res["message"]) > 52 else "")
            self.code_text.tag_add("syntax_error_line", f"{err_line}.0", f"{err_line}.0 lineend+1c")
            self.code_text.tag_raise("syntax_error_line")
            self.code_text.tag_raise("sel")
            if hasattr(self, "syntax_status_lbl"):
                self.syntax_status_lbl.configure(
                    text=f"❌ 1 Hata (S{err_line}:K{err_col}): {short_msg}",
                    text_color="#ef5350",
                )

        self._apply_gutter_error_marker()
        self.apply_line_length_guide()
        self.refresh_outline_panel()

        if interactive:
            if res["valid"]:
                messagebox.showinfo(
                    "Sözdizimi Kontrolü",
                    "✅ Sözdizimi geçerli!\n\nKodda herhangi bir SyntaxError veya IndentationError bulunamadı.",
                    parent=self,
                )
            else:
                self.jump_to_syntax_error()
                messagebox.showwarning(
                    "Sözdizimi Hatası",
                    f"❌ Sözdizimi hatası tespit edildi:\n\n"
                    f"Satır {res['line']}, Sütun {res['col']}:\n{res['message']}",
                    parent=self,
                )
        return res

    def _apply_gutter_error_marker(self):
        """Sol satır numarası sütununda sözdizimi hatası olan satırın yanına kırmızı '●' işareti koyar."""
        if not hasattr(self, "gutter"):
            return
        try:
            first_frac = self.code_text.yview()[0]
        except tk.TclError:
            first_frac = 0.0

        self.gutter.configure(state="normal")
        try:
            prev_ln = self._marked_gutter_err_line
            if prev_ln is not None:
                self.gutter.tag_remove("gutter_error", f"{prev_ln}.0", f"{prev_ln}.end")
                cur_txt = self.gutter.get(f"{prev_ln}.0", f"{prev_ln}.end")
                if cur_txt.startswith("●"):
                    self.gutter.delete(f"{prev_ln}.0", f"{prev_ln}.1")
                self._marked_gutter_err_line = None

            if self._syntax_error_info:
                err_ln = min(max(1, self._syntax_error_info["line"]), max(1, self.line_count))
                cur_txt = self.gutter.get(f"{err_ln}.0", f"{err_ln}.end")
                if not cur_txt.startswith("●"):
                    self.gutter.insert(f"{err_ln}.0", "●")
                self.gutter.tag_add("gutter_error", f"{err_ln}.0", f"{err_ln}.end")
                self._marked_gutter_err_line = err_ln
        except tk.TclError:
            pass
        finally:
            self.gutter.configure(state="disabled")
            try:
                self.gutter.yview_moveto(first_frac)
            except tk.TclError:
                pass

    def jump_to_syntax_error(self, _event=None):
        """Durum çubuğundaki hata rozetine tıklandığında imleci hatalı satır ve sütuna taşır."""
        if not self._syntax_error_info:
            return
        err_ln = min(max(1, self._syntax_error_info["line"]), max(1, self.line_count))
        err_col = max(0, int(self._syntax_error_info["col"]) - 1)
        idx = f"{err_ln}.{err_col}"
        self.code_text.mark_set("insert", idx)
        self.code_text.see(idx)
        self._update_cursor_status()
        self.code_text.focus_set()

    def set_line_length_guide(self, limit, persist=True):
        """Satır uzunluğu kılavuz sınırını (0=Kapalı veya 1-500 arası herhangi bir değer) ayarlar ve kaydeder."""
        try:
            raw = int(limit)
        except (TypeError, ValueError):
            raw = 0
        val = max(0, min(LINE_GUIDE_MAX_LIMIT, raw))
        self.line_guide_limit = val
        if persist and getattr(self, "db", None):
            try:
                self.db.set_setting(LINE_GUIDE_SETTING_KEY, str(val))
            except Exception:
                pass
        if hasattr(self, "guide_status_lbl"):
            lbl = f"📏 Kılavuz: {val}" if val > 0 else "📏 Kılavuz: Kapalı"
            color = "#90caf9" if val > 0 else "#90a4ae"
            self.guide_status_lbl.configure(text=lbl, text_color=color)
        self.apply_line_length_guide()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()

    def cycle_line_length_guide(self, _event=None):
        """Satır uzunluğu kılavuzunu ön ayarlar (Kapalı → 80 → 100 → 120 → Kapalı) arasında döngüsel değiştirir."""
        next_val = next((p for p in LINE_GUIDE_PRESETS if p > self.line_guide_limit), 0)
        self.set_line_length_guide(next_val)

    def prompt_custom_line_length_guide(self, _event=None):
        """Kullanıcıdan manuel satır uzunluğu kılavuz değeri (0=Kapalı, 1-500) alır ve kalıcı kaydeder (Ctrl+Alt+G)."""
        initial = self.line_guide_limit if self.line_guide_limit > 0 else 80
        val = simpledialog.askinteger(
            "Satır Uzunluğu Kılavuzu",
            f"Sütun sınırı girin (0 = Kapalı, 1 - {LINE_GUIDE_MAX_LIMIT}):",
            initialvalue=initial,
            minvalue=0,
            maxvalue=LINE_GUIDE_MAX_LIMIT,
            parent=cast(Any, self),
        )
        if val is not None:
            self.set_line_length_guide(val)
        self.code_text.focus_set()
        return "break"

    def _update_line_guide_ruler(self):
        """Aktif satır uzunluğu sınırına (80/100/120) göre kod alanında dikey kılavuz çizgisini konumlandırır."""
        ruler = getattr(self, "_line_guide_ruler", None)
        if ruler is None:
            return
        limit = getattr(self, "line_guide_limit", 0)
        if limit <= 0:
            try:
                ruler.place_forget()
            except tk.TclError:
                pass
            return
        try:
            fnt = tkfont.Font(font=self.code_text.cget("font"))
            char_w = max(1, int(fnt.measure("0")))
            padx = int(self.code_text.cget("padx") or 0)
            x_first, x_last = self.code_text.xview()
            scroll_px = 0
            if x_first > 0.0 and x_last > x_first:
                vis_w = max(1, self.code_text.winfo_width() - 2 * padx)
                scroll_px = int(round(x_first * (vis_w / (x_last - x_first))))
            x_pos = padx + (limit * char_w) - scroll_px
            widget_w = self.code_text.winfo_width()
            if x_pos < 0 or (widget_w > 20 and x_pos >= widget_w):
                ruler.place_forget()
            else:
                ruler.place(x=x_pos, y=0, relheight=1.0, width=1)
                ruler.lift()
        except tk.TclError:
            pass

    def apply_line_length_guide(self):
        """Aktif karakter sınırını (80/100/120) aşan satır sonlarını vurgular ve dikey kılavuz çizgisini günceller."""
        try:
            self.code_text.tag_remove("line_guide_overflow", "1.0", "end")
        except tk.TclError:
            return
        limit = getattr(self, "line_guide_limit", 0)
        if limit <= 0:
            self._update_line_guide_ruler()
            return
        try:
            full_text = self.code_text.get("1.0", "end-1c")
        except tk.TclError:
            return
        for ln, line_txt in enumerate(full_text.split("\n"), start=1):
            if len(line_txt) > limit:
                self.code_text.tag_add("line_guide_overflow", f"{ln}.{limit}", f"{ln}.end")
        try:
            self.code_text.tag_raise("line_guide_overflow", "active_line")
            self.code_text.tag_raise("syntax_error_line")
            self.code_text.tag_raise("sel")
        except tk.TclError:
            pass
        self._update_line_guide_ruler()

    def format_cursor_status_text(self, line_no, col_no):
        """Gelişmiş durum çubuğu için mod, satır/sütun, seçili karakter sayısı ve meta bilgileri günceller."""
        sel_part = ""
        try:
            sel_txt = self.code_text.get("sel.first", "sel.last")
            if sel_txt:
                sel_part = f" (Seçili: {len(sel_txt)} krk)"
        except tk.TclError:
            pass
        if hasattr(self, "meta_status_lbl"):
            eol_lbl = "CRLF" if getattr(self, "_line_ending", "\n") == "\r\n" else "LF"
            self.meta_status_lbl.configure(
                text=f"UTF-8  |  {eol_lbl}  |  4 Boşluk  |  {self._python_ver_short}"
            )
        mode_txt = "🔒 Korumalı" if self.is_protected_context else ("🔒 Salt-Okunur" if self.read_only else "✏️ Düzenleme")
        return f"{mode_txt}  |  Satır: {line_no}, Sütun: {col_no}{sel_part}  |  Toplam {self.line_count:,} satır"

    def _build_outline_panel(self, editor_wrap):
        """Kod alanının sağında Ctrl+Shift+O ile açılıp kapanabilen AST Outline yan panelini oluşturur."""
        self.outline_panel = ctk.CTkFrame(editor_wrap, width=250, fg_color="#1b1f27", corner_radius=6)
        self.outline_panel.pack_propagate(False)

        hdr = ctk.CTkFrame(self.outline_panel, fg_color="#232730", height=30, corner_radius=6)
        hdr.pack(fill="x", padx=4, pady=(4, 4))
        hdr.pack_propagate(False)
        ctk.CTkLabel(
            hdr, text="🧭 Kod Yapısı (Outline)", font=ctk.CTkFont(size=11, weight="bold"), text_color="#90caf9"
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            hdr, text="×", width=22, height=22, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_outline_panel(show=False)
        ).pack(side="right", padx=4)

        self.outline_filter_entry = ctk.CTkEntry(
            self.outline_panel,
            textvariable=self.outline_filter_var,
            placeholder_text="🔎 Sınıf / fonksiyon ara...",
            height=26,
            font=ctk.CTkFont(size=11),
        )
        self.outline_filter_entry.pack(fill="x", padx=6, pady=(0, 4))
        self.outline_filter_entry.bind("<KeyRelease>", lambda _e: self._render_outline_list())

        list_wrap = tk.Frame(self.outline_panel, bg="#15181e", bd=0)
        list_wrap.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        self.outline_listbox = tk.Listbox(
            list_wrap,
            bg="#15181e",
            fg="#d4d4d4",
            selectbackground="#1f538d",
            selectforeground="#ffffff",
            font=("Consolas", 10),
            bd=0,
            highlightthickness=0,
            activestyle="none",
        )
        self.outline_listbox.pack(side="left", fill="both", expand=True)
        self.outline_listbox.bind("<<ListboxSelect>>", self._on_outline_select)
        self.outline_listbox.bind("<Double-1>", self._on_outline_select)
        self.outline_listbox.bind("<Return>", self._on_outline_select)

    def toggle_outline_panel(self, show=None):
        """AST Kod Yapısı (Outline) yan panelini açar veya kapatır (Ctrl+Shift+O)."""
        target = (not self.outline_visible) if show is None else bool(show)
        if target == self.outline_visible:
            if target and hasattr(self, "outline_filter_entry"):
                self.outline_filter_entry.focus_set()
            return "break"
        self.outline_visible = target
        if target:
            self.outline_panel.pack(side="right", fill="y", padx=(4, 0), before=self.v_scroll)
            self.refresh_outline_panel()
            self.outline_filter_entry.focus_set()
        else:
            self.outline_panel.pack_forget()
            self.code_text.focus_set()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        return "break"

    def refresh_outline_panel(self):
        """Kodun AST yapısını çıkarır; sözdizimi hatası varsa son geçerli outline önbelleğini korur."""
        if not hasattr(self, "code_text"):
            return
        try:
            code = self.code_text.get("1.0", "end-1c")
        except tk.TclError:
            return
        extracted = extract_code_outline(code)
        if extracted is not None:
            self._outline_items = extracted
        self._render_outline_list()

    def _render_outline_list(self):
        """Önbellekteki outline sembollerini filtre kutusuna göre süzerek Listbox'a yazar."""
        if not hasattr(self, "outline_listbox"):
            return
        q = self.outline_filter_var.get().strip().lower()
        self._outline_filtered = [
            it for it in self._outline_items if (not q or q in it["name"].lower())
        ]
        self.outline_listbox.delete(0, "end")
        for it in self._outline_filtered:
            self.outline_listbox.insert("end", it["display"])

    def _on_outline_select(self, _event=None):
        """Outline panelinden seçilen sembolün tanımlandığı satıra zıplar ve satırı vurgular."""
        sel = self.outline_listbox.curselection()
        if not sel:
            return
        idx = int(sel[0])
        if not (0 <= idx < len(self._outline_filtered)):
            return
        line_no = max(1, min(max(1, int(self.line_count)), int(self._outline_filtered[idx]["line"])))
        self.code_text.mark_set("insert", f"{line_no}.0")
        self.code_text.see(f"{line_no}.0")
        self._update_cursor_status()
        self.code_text.focus_set()

    def _get_word_prefix_before_cursor(self):
        """İmleç öncesindeki son tanımlayıcı öneğini ve başlangıç Tkinter indeksini döndürür."""
        cur_idx = str(self.code_text.index("insert"))
        line_str, col_str = cur_idx.split(".")
        line_before = self.code_text.get(f"{line_str}.0", cur_idx)
        m = _TRAILING_PREFIX_RE.search(line_before)
        if not m:
            return "", cur_idx
        prefix = m.group(1)
        start_col = int(col_str) - len(prefix)
        return prefix, f"{line_str}.{max(0, start_col)}"

    def close_autocomplete_popup(self, _event=None):
        """Açık olan otomatik tamamlama öneri penceresini güvenle kapatır."""
        popup = getattr(self, "_ac_popup", None)
        self._ac_popup = None
        self._ac_listbox = None
        self._ac_items = []
        self._ac_prefix_start = None
        if popup is not None:
            try:
                popup.destroy()
            except tk.TclError:
                pass
        return "break"

    def show_autocomplete_popup(self, _event=None):
        """Ctrl+Space ile imleç konumunda klavyeyle gezilebilir hafif tamamlama penceresi açar."""
        if getattr(self, "read_only", False):
            return "break"
        self.close_autocomplete_popup()

        prefix, start_idx = self._get_word_prefix_before_cursor()
        code = self.code_text.get("1.0", "end-1c")
        items = collect_completion_candidates(code, prefix=prefix, max_items=35)
        if not items:
            return "break"

        self._ac_prefix_start = start_idx
        self._ac_items = items

        bbox = self.code_text.bbox("insert")
        if bbox:
            bx, by, _bw, bh = bbox
            px = self.code_text.winfo_rootx() + bx
            py = self.code_text.winfo_rooty() + by + bh + 2
        else:
            px = self.code_text.winfo_rootx() + 40
            py = self.code_text.winfo_rooty() + 40

        popup = tk.Toplevel(cast(Any, self))
        popup.wm_overrideredirect(True)
        popup.configure(bg="#2b6ebb")
        popup.geometry(f"+{px}+{py}")

        visible_rows = min(8, len(items))
        lb = tk.Listbox(
            popup,
            bg="#1b1f27",
            fg="#e6edf3",
            selectbackground="#1f538d",
            selectforeground="#ffffff",
            font=("Consolas", getattr(self, "font_size", 13)),
            width=28,
            height=visible_rows,
            bd=0,
            highlightthickness=0,
            activestyle="none",
        )
        lb.pack(padx=1, pady=1)
        for item in items:
            lb.insert("end", item)
        lb.selection_set(0)
        lb.activate(0)

        lb.bind("<Up>", lambda _e: self._ac_move_selection(-1))
        lb.bind("<Down>", lambda _e: self._ac_move_selection(1))
        lb.bind("<Return>", self.apply_autocomplete_selection)
        lb.bind("<Tab>", self.apply_autocomplete_selection)
        lb.bind("<Double-1>", self.apply_autocomplete_selection)
        lb.bind("<Escape>", self._ac_cancel_and_focus)
        lb.bind("<FocusOut>", lambda _e: self.after(10, self.close_autocomplete_popup))

        self._ac_popup = popup
        self._ac_listbox = lb
        lb.focus_set()
        return "break"

    def _ac_cancel_and_focus(self, _event=None):
        """Otomatik tamamlama penceresini Esc ile kapatıp odağı kod alanına geri verir."""
        self.close_autocomplete_popup()
        self.code_text.focus_set()
        return "break"

    def _ac_move_selection(self, delta):
        """Tamamlama listesinde Yukarı/Aşağı ok tuşlarıyla aktif seçimi kaydırır."""
        lb = getattr(self, "_ac_listbox", None)
        if lb is None or lb.size() == 0:
            return "break"
        sel = lb.curselection()
        cur = int(sel[0]) if sel else 0
        nxt = (cur + delta) % lb.size()
        lb.selection_clear(0, "end")
        lb.selection_set(nxt)
        lb.activate(nxt)
        lb.see(nxt)
        return "break"

    def apply_autocomplete_selection(self, _event=None):
        """Tamamlama listesinde seçili olan öneriyi mevcut önekin üzerine yazar."""
        lb = getattr(self, "_ac_listbox", None)
        start_idx = self._ac_prefix_start
        if lb is None or start_idx is None:
            self.close_autocomplete_popup()
            return "break"
        sel = lb.curselection()
        if not sel:
            self.close_autocomplete_popup()
            return "break"
        chosen = lb.get(int(sel[0]))
        self.code_text.edit_separator()
        self.code_text.delete(start_idx, "insert")
        self.code_text.insert(start_idx, chosen)
        self.code_text.edit_separator()
        self.close_autocomplete_popup()
        self.code_text.focus_set()
        self._update_cursor_status()
        return "break"
