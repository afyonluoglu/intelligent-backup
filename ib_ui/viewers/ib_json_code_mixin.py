"""JSON Editör için sözdizimi renklendirmeli ham kod alanı, viewport tarama, parantez eşleştirme ve canlı doğrulama Mixin'i."""

import re
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_editor.ib_py_editor_ops import atomic_text_undo, find_matching_bracket
from ib_ui.explorer.ib_window_utils import Debouncer, attach_tooltip
from ib_ui.viewers.ib_json_backup_mixin import format_jsonl_text, is_jsonl_document, validate_jsonl_text
from ib_ui.viewers.ib_json_engine import format_json_text, minify_json_text, validate_json_text

LARGE_JSON_LINE_THRESHOLD = 1500
JSON_SYNTAX_TAGS = (
    "json_key",
    "json_string",
    "json_number",
    "json_bool",
    "json_null",
    "json_brace",
    "json_bracket",
)
_JSON_HIGHLIGHT_RE = re.compile(
    r'(?P<key>"(?:\\.|[^"\\])*")(?=\s*:)'
    r'|(?P<string>"(?:\\.|[^"\\])*")'
    r"|(?P<number>-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?)"
    r"|(?P<bool>\b(?:true|false)\b)"
    r"|(?P<null>\bnull\b)"
    r"|(?P<brace>[{}])"
    r"|(?P<bracket>[\[\]])"
)
_JSON_AUTO_PAIR = {"{": "}", "[": "]", '"': '"'}
_JSON_CLOSING_CHARS = frozenset({"}", "]", '"'})


def setup_json_syntax_tags(text_widget):
    """Verilen tk.Text veya CTkTextbox bileşeninde JSON sözdizimi renk etiketlerini yapılandırır."""
    tb = getattr(text_widget, "_textbox", text_widget)
    tb.tag_configure("json_key", foreground="#9cdcfe")
    tb.tag_configure("json_string", foreground="#a5d6a7")
    tb.tag_configure("json_number", foreground="#ffb74d")
    tb.tag_configure("json_bool", foreground="#c792ea")
    tb.tag_configure("json_null", foreground="#ef9a9a")
    tb.tag_configure("json_brace", foreground="#ffd54f")
    tb.tag_configure("json_bracket", foreground="#4dd0e1")


def highlight_json_syntax_range(text_widget, start_line=1, end_line=None):
    """Belirtilen satır aralığında (veya tüm belgede) JSON sözdizimi renklendirmesi uygular."""
    tb = getattr(text_widget, "_textbox", text_widget)
    try:
        total_lines = int(str(tb.index("end-1c")).split(".")[0])
    except (tk.TclError, ValueError):
        return
    s_ln = max(1, int(start_line or 1))
    e_ln = total_lines if end_line is None else min(total_lines, max(s_ln, int(end_line)))
    s_idx = f"{s_ln}.0"
    e_idx = f"{e_ln}.end"
    for tag in JSON_SYNTAX_TAGS:
        tb.tag_remove(tag, s_idx, e_idx)

    chunk = tb.get(s_idx, e_idx)
    if not chunk:
        return
    for offset_ln, line_text in enumerate(chunk.split("\n")):
        if not line_text:
            continue
        cur_ln = s_ln + offset_ln
        for m in _JSON_HIGHLIGHT_RE.finditer(line_text):
            grp = m.lastgroup
            if grp:
                tb.tag_add(f"json_{grp}", f"{cur_ln}.{m.start()}", f"{cur_ln}.{m.end()}")


class JsonCodeEditorMixin:
    """Ham JSON kod editörü, satır numarası sütunu, canlı doğrulama ve biçimlendirme işlemlerini sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_json_code_state(self):
        """Kod editörü, canlı doğrulama, gutter ve büyük dosya renklendirme durumlarını başlatır."""
        self._json_debouncer = Debouncer(self)
        self._gutter_line_count = 0
        self._marked_gutter_err_line = None
        self._large_file_line_threshold = LARGE_JSON_LINE_THRESHOLD
        self._viewport_buffer_lines = 60
        self._last_validation = None
        self.json_indent = 2
        self._minified_banner_visible = False

    def _create_json_code_area(self, parent_frame):
        """Sıkıştırılmış bilgi bandı, satır numarası sütunu, kod alanı ve kaydırma çubuklarını oluşturur."""
        self.code_container = tk.Frame(parent_frame, bg="#1e1e1e", bd=0)
        self.code_container.pack(fill="both", expand=True)

        # Uzun tek satırlık (minified) JSON açıldığında gösterilen gizli öneri bandı
        self.minified_banner = ctk.CTkFrame(self.code_container, fg_color="#2a2415", corner_radius=6, height=32)
        self.minified_banner.pack_propagate(False)
        ctk.CTkLabel(
            self.minified_banner,
            text="⚡ Bu JSON dosyası sıkıştırılmış (tek satır) görünüyor.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffd54f",
        ).pack(side="left", padx=(10, 8))
        self.minified_format_btn = ctk.CTkButton(
            self.minified_banner,
            text="✨ Güzel Biçimlendir",
            width=136,
            height=24,
            fg_color="#1f538d",
            hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.format_pretty_json(),
        )
        self.minified_format_btn.pack(side="left", padx=4)
        ctk.CTkButton(
            self.minified_banner,
            text="×",
            width=24,
            height=22,
            fg_color="transparent",
            hover_color="#5c2b29",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._dismiss_minified_banner,
        ).pack(side="right", padx=(4, 6))

        self._editor_body_frame = tk.Frame(self.code_container, bg="#1e1e1e", bd=0)
        self._editor_body_frame.pack(fill="both", expand=True)

        self.v_scroll = ttk.Scrollbar(self._editor_body_frame, orient="vertical", command=self._on_v_scroll)
        self.v_scroll.pack(side="right", fill="y")

        self.h_scroll = ttk.Scrollbar(self._editor_body_frame, orient="horizontal")
        self.h_scroll.pack(side="bottom", fill="x")

        self.gutter = tk.Text(
            self._editor_body_frame,
            width=6,
            bg="#1a1a1a",
            fg="#6e7681",
            font=("Consolas", self.font_size),
            padx=6,
            pady=6,
            bd=0,
            highlightthickness=0,
            takefocus=0,
            state="disabled",
        )
        self.gutter.tag_configure("right", justify="right")
        self.gutter.tag_configure("gutter_error", foreground="#ff5252")
        self.gutter.tag_configure("gutter_warn", foreground="#ffd54f")
        self.gutter.pack(side="left", fill="y")

        self.code_text = tk.Text(
            self._editor_body_frame,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="#ffffff",
            selectbackground="#264f78",
            font=("Consolas", self.font_size),
            wrap="word" if getattr(self, "wrap_enabled", False) else "none",
            undo=True,
            autoseparators=True,
            maxundo=-1,
            padx=8,
            pady=6,
            bd=0,
            highlightthickness=0,
            yscrollcommand=self._sync_yscroll,
            xscrollcommand=self._sync_xscroll,
        )
        self.code_text.pack(side="left", fill="both", expand=True)
        self.h_scroll.config(command=self.code_text.xview)
        self.gutter.bind("<MouseWheel>", lambda e: self.code_text.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        self.code_text.tag_configure("active_line", background="#262930")
        self.code_text.tag_configure("bracket_match", background="#3b4f6b", foreground="#ffd700")
        self.code_text.tag_configure("json_error_line", background="#4d1f24", underline=True)
        self.code_text.tag_configure("json_dup_line", background="#3e3319")
        self.code_text.tag_configure("search_match", background="#613214", foreground="#ffffff")
        self.code_text.tag_configure("search_current", background="#a35d00", foreground="#ffffff")
        self.code_text.tag_configure("goto_flash", background="#1f4e78")
        self.code_text.tag_lower("active_line")
        self.code_text.tag_raise("json_dup_line")
        self.code_text.tag_raise("json_error_line")
        self.code_text.tag_raise("sel")
        setup_json_syntax_tags(self.code_text)
        self._bind_json_code_events()

    def _bind_json_code_events(self):
        """JSON kod alanı için klavye, parantez tamamlama, akıllı girinti ve değişiklik olaylarını bağlar."""
        txt = self.code_text
        txt.bind("<Key>", self._on_code_key)
        txt.bind("<<Modified>>", self._on_text_modified)
        txt.bind("<Return>", self._on_json_return)
        txt.bind("<Tab>", self._on_json_tab)
        txt.bind("<Shift-Tab>", self._on_json_shift_tab)
        txt.bind("<ISO_Left_Tab>", self._on_json_shift_tab)
        txt.bind("<BackSpace>", self._on_json_backspace)
        for seq in ("<braceleft>", "<braceright>", "<bracketleft>", "<bracketright>", "<quotedbl>"):
            txt.bind(seq, self._on_json_auto_pair)
        txt.bind("<Control-z>", self.undo_edit)
        txt.bind("<Control-Z>", self.undo_edit)
        txt.bind("<Control-y>", self.redo_edit)
        txt.bind("<Control-Y>", self.redo_edit)
        txt.bind("<Control-Shift-z>", self.redo_edit)
        txt.bind("<Control-Shift-Z>", self.redo_edit)
        txt.bind("<Control-a>", self.select_all_text)
        txt.bind("<Control-A>", self.select_all_text)
        txt.bind("<Control-x>", self.cut_selected_text)
        txt.bind("<Control-X>", self.cut_selected_text)
        txt.bind("<Control-v>", self.paste_from_clipboard)
        txt.bind("<Control-V>", self.paste_from_clipboard)
        txt.bind("<Button-1>", lambda _e: self.after(10, self._update_cursor_status))
        txt.bind("<KeyRelease>", lambda _e: self._update_cursor_status())
        txt.bind("<Button-3>", self.show_context_menu)

    def _dismiss_minified_banner(self):
        """Tek satır (minified) öneri bandını kullanıcı kapattığında gizler."""
        self._minified_banner_dismissed = True
        if self._minified_banner_visible:
            self._minified_banner_visible = False
            self.minified_banner.pack_forget()

    def _sync_minified_banner(self, is_minified):
        """Sıkıştırılmış tek satırlı JSON algılandığında (ve kapatılmadıysa) hızlı biçimlendirme bandını gösterir."""
        want = bool(is_minified and not getattr(self, "read_only", False) and not getattr(self, "_minified_banner_dismissed", False))
        if want == self._minified_banner_visible:
            return
        self._minified_banner_visible = want
        if want:
            self.minified_banner.pack(fill="x", padx=4, pady=(0, 4), before=self._editor_body_frame)
        else:
            self.minified_banner.pack_forget()

    def _get_visible_line_range(self):
        """Büyük JSON dosyaları için görünür ilk ve son satır aralığını ±tampon satırla döndürür."""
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

    def _schedule_rehighlight(self, delay_ms=150):
        """JSON sözdizimi renklendirmesini gecikmeli (debounce) olarak zamanlar."""
        self._json_debouncer.schedule("rehighlight", delay_ms, self._run_rehighlight)

    def _run_rehighlight(self):
        """Dosya boyutuna göre tam veya görünür alan (viewport) JSON renklendirmesini uygular."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        if self.line_count >= self._large_file_line_threshold:
            s_ln, e_ln = self._get_visible_line_range()
            highlight_json_syntax_range(self.code_text, start_line=s_ln, end_line=e_ln)
        else:
            highlight_json_syntax_range(self.code_text, start_line=1, end_line=None)

    def _on_v_scroll(self, *args):
        """Dikey kaydırmada kod alanı ve satır numaralarını birlikte hareket ettirir."""
        self.code_text.yview(*args)
        self.gutter.yview(*args)

    def _sync_yscroll(self, first, last):
        """Kod kaydırıldığında scrollbar, gutter ve büyük dosya viewport renklendirmesini senkronlar."""
        self.v_scroll.set(first, last)
        self.gutter.yview_moveto(first)
        if self.line_count >= self._large_file_line_threshold:
            self._schedule_rehighlight(delay_ms=120)

    def _sync_xscroll(self, first, last):
        """Yatay kaydırma çubuğunu günceller."""
        self.h_scroll.set(first, last)

    def _update_gutter(self, force=False):
        """Satır sayısı değiştiğinde sol satır numarası sütununu kaydırma konumunu koruyarak yeniler."""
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
        self.gutter.tag_add("right", "1.0", "end")
        self.gutter.configure(state="disabled")
        self.gutter.yview_moveto(first_frac)
        self._gutter_line_count = target_lines
        self._apply_gutter_error_marker()

    def _apply_gutter_error_marker(self):
        """Hata veya tekrarlanan anahtar satırına sol gutter'da kırmızı/sarı nokta işareti koyar."""
        if not hasattr(self, "gutter"):
            return
        try:
            first_frac = self.gutter.yview()[0]
        except tk.TclError:
            first_frac = 0.0
        self.gutter.configure(state="normal")
        try:
            prev_ln = self._marked_gutter_err_line
            if prev_ln is not None:
                self.gutter.tag_remove("gutter_error", f"{prev_ln}.0", f"{prev_ln}.end")
                self.gutter.tag_remove("gutter_warn", f"{prev_ln}.0", f"{prev_ln}.end")
                cur_txt = self.gutter.get(f"{prev_ln}.0", f"{prev_ln}.end")
                if cur_txt.startswith("●"):
                    self.gutter.delete(f"{prev_ln}.0", f"{prev_ln}.1")
                self._marked_gutter_err_line = None

            res = self._last_validation
            mark_ln = None
            mark_tag = None
            if res and not res["valid"] and res.get("error"):
                mark_ln = min(max(1, int(res["error"]["line"])), max(1, self.line_count))
                mark_tag = "gutter_error"
            elif res and res.get("duplicates"):
                mark_ln = min(max(1, int(res["duplicates"][0]["line"])), max(1, self.line_count))
                mark_tag = "gutter_warn"

            if mark_ln is not None and mark_tag is not None:
                cur_txt = self.gutter.get(f"{mark_ln}.0", f"{mark_ln}.end")
                if not cur_txt.startswith("●"):
                    self.gutter.insert(f"{mark_ln}.0", "●")
                self.gutter.tag_add(mark_tag, f"{mark_ln}.0", f"{mark_ln}.end")
                self._marked_gutter_err_line = mark_ln
        except tk.TclError:
            pass
        finally:
            self.gutter.configure(state="disabled")
            try:
                self.gutter.yview_moveto(first_frac)
            except tk.TclError:
                pass

    def _highlight_matching_bracket(self):
        """İmlecin yanındaki eşleşen {} veya [] parantez çiftini vurgular."""
        self.code_text.tag_remove("bracket_match", "1.0", "end")
        try:
            cur_idx = self.code_text.index("insert")
            full_text = self.code_text.get("1.0", "end-1c")
            offset = len(self.code_text.get("1.0", cur_idx))
        except tk.TclError:
            return
        pair = find_matching_bracket(full_text, offset)
        if not pair:
            return
        for pos in pair:
            ln = full_text.count("\n", 0, pos) + 1
            last_nl = full_text.rfind("\n", 0, pos)
            col = pos - last_nl - 1 if last_nl != -1 else pos
            self.code_text.tag_add("bracket_match", f"{ln}.{col}", f"{ln}.{col + 1}")

    def _schedule_json_validation(self, delay_ms=250):
        """Canlı JSON doğrulama ve tekrarlanan anahtar taramasını 250 ms gecikmeyle zamanlar."""
        self._json_debouncer.schedule("validate", delay_ms, self.run_json_validation)

    def run_json_validation(self, interactive=False):
        """Mevcut içeriği doğrular; hata/mükerrer anahtar vurgularını, durum rozetini ve minified bandını günceller."""
        try:
            if not self.winfo_exists():
                return None
            text = self.code_text.get("1.0", "end-1c")
        except tk.TclError:
            return None

        is_jsonl = is_jsonl_document(getattr(self, "file_path", ""), text)
        res = validate_jsonl_text(text) if is_jsonl else validate_json_text(text)
        self._last_validation = res
        self.code_text.tag_remove("json_error_line", "1.0", "end")
        self.code_text.tag_remove("json_dup_line", "1.0", "end")

        if not res["valid"] and res.get("error"):
            err = res["error"]
            err_ln = min(max(1, int(err["line"])), max(1, self.line_count))
            self.code_text.tag_add("json_error_line", f"{err_ln}.0", f"{err_ln}.0 lineend+1c")
            if hasattr(self, "validation_badge_lbl"):
                self.validation_badge_lbl.configure(
                    text=f"❌ Satır {err['line']}, Sütun {err['col']}: {err['msg_tr']}",
                    text_color="#ef5350",
                )
            if hasattr(self, "json_stats_lbl"):
                self.json_stats_lbl.configure(text="")
            if interactive:
                self.jump_to_validation_issue()
        else:
            dups = res.get("duplicates") or []
            for d in dups:
                d_ln = min(max(1, int(d["line"])), max(1, self.line_count))
                self.code_text.tag_add("json_dup_line", f"{d_ln}.0", f"{d_ln}.0 lineend+1c")
            if hasattr(self, "validation_badge_lbl"):
                if dups:
                    self.validation_badge_lbl.configure(
                        text=f"⚠️ {len(dups)} tekrarlanan anahtar ({dups[0]['key']} @ Satır {dups[0]['line']})",
                        text_color="#ffd54f",
                    )
                elif res.get("is_jsonl"):
                    rec_cnt = len(res.get("data") or [])
                    self.validation_badge_lbl.configure(text=f"✅ Geçerli JSONL ({rec_cnt} kayıt)", text_color="#81c784")
                else:
                    self.validation_badge_lbl.configure(text="✅ Geçerli JSON", text_color="#81c784")
            if hasattr(self, "json_stats_lbl"):
                st = res["stats"]
                self.json_stats_lbl.configure(
                    text=f"{st['keys']} Anahtar · {st['arrays']} Dizi · Derinlik: {st['max_depth']}"
                )
            if interactive and dups:
                self.jump_to_validation_issue()

        self._apply_gutter_error_marker()
        self._sync_minified_banner(res.get("is_minified", False))
        if res["valid"] and hasattr(self, "refresh_json_tree"):
            if res.get("is_jsonl") and "line_map" in res:
                self._json_line_map = res["line_map"]
                self.refresh_json_tree(res["data"], raw_text=None)
            else:
                self.refresh_json_tree(res["data"], raw_text=text)
        return res

    def jump_to_validation_issue(self, _event=None):
        """Durum çubuğundaki hata veya mükerrer anahtar rozetine tıklanınca ilgili satır ve sütuna atlar."""
        res = self._last_validation
        if not res:
            return
        if not res["valid"] and res.get("error"):
            ln = min(max(1, int(res["error"]["line"])), max(1, self.line_count))
            col = max(0, int(res["error"]["col"]) - 1)
        elif res.get("duplicates"):
            ln = min(max(1, int(res["duplicates"][0]["line"])), max(1, self.line_count))
            col = max(0, int(res["duplicates"][0]["col"]) - 1)
        else:
            return
        idx = f"{ln}.{col}"
        self.code_text.mark_set("insert", idx)
        self.code_text.see(idx)
        self._update_cursor_status()
        self.code_text.focus_set()

    def _replace_full_code_atomic(self, new_text):
        """Tüm JSON metnini tek bir Undo adımında günceller ve renklendirme/doğrulamayı yeniler."""
        with atomic_text_undo(self.code_text):
            self.code_text.delete("1.0", "end")
            self.code_text.insert("1.0", new_text)
        self.code_text.mark_set("insert", "1.0")
        self.code_text.see("1.0")
        self._on_text_modified()
        self._run_rehighlight()
        self.run_json_validation()

    def format_pretty_json(self, indent=None, sort_keys=False):
        """Geçerli JSON içeriğini seçilen girintiyle (JSONL ise satır-bazlı) okunaklı biçimlendirir (Ctrl+Shift+F)."""
        if getattr(self, "read_only", False):
            return False
        raw = self.code_text.get("1.0", "end-1c")
        if is_jsonl_document(getattr(self, "file_path", ""), raw):
            formatted, err = format_jsonl_text(raw, sort_keys=sort_keys)
        else:
            use_indent = self.json_indent if indent is None else int(indent)
            formatted, err = format_json_text(raw, indent=use_indent, sort_keys=sort_keys)
        if err is not None:
            self.run_json_validation(interactive=True)
            return False
        self._minified_banner_dismissed = False
        self._replace_full_code_atomic(formatted)
        return True

    def minify_current_json(self):
        """Geçerli JSON içeriğini gereksiz boşlukları kaldırarak tek satıra sıkıştırır (Ctrl+Shift+M)."""
        if getattr(self, "read_only", False):
            return False
        raw = self.code_text.get("1.0", "end-1c")
        minified, err = minify_json_text(raw)
        if err is not None:
            self.run_json_validation(interactive=True)
            return False
        self._minified_banner_dismissed = True
        self._replace_full_code_atomic(minified)
        return True

    def _on_json_return(self, _event=None):
        """Enter basıldığında '{' veya '[' sonrası otomatik girinti ekler; '{|}' içinde bloğu iki satıra açar."""
        if getattr(self, "read_only", False):
            return "break"
        step = " " * max(1, int(getattr(self, "json_indent", 2)))
        line_before = self.code_text.get("insert linestart", "insert")
        line_after = self.code_text.get("insert", "insert lineend")
        m = re.match(r"^[ \t]*", line_before)
        base_ind = (m.group(0) if m else "").replace("\t", step)
        stripped_b = line_before.rstrip()
        stripped_a = line_after.lstrip()

        with atomic_text_undo(self.code_text):
            try:
                self.code_text.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            if (stripped_b.endswith("{") and stripped_a.startswith("}")) or (
                stripped_b.endswith("[") and stripped_a.startswith("]")
            ):
                self.code_text.insert("insert", f"\n{base_ind}{step}\n{base_ind}")
                self.code_text.mark_set("insert", f"insert-{len(base_ind) + 1}c")
            elif stripped_b.endswith(("{", "[")):
                self.code_text.insert("insert", f"\n{base_ind}{step}")
            else:
                self.code_text.insert("insert", f"\n{base_ind}")
        self.code_text.see("insert")
        self._update_cursor_status()
        return "break"

    def _on_json_tab(self, _event=None):
        """Tab basıldığında aktif JSON girinti adımı kadar (2 veya 4) boşluk ekler veya seçili satırları kaydırır."""
        if getattr(self, "read_only", False):
            return "break"
        step = " " * max(1, int(getattr(self, "json_indent", 2)))
        try:
            s_idx = self.code_text.index("sel.first")
            e_idx = self.code_text.index("sel.last")
            s_ln = int(s_idx.split(".")[0])
            e_ln, e_col = (int(p) for p in e_idx.split("."))
            if e_col == 0 and e_ln > s_ln:
                e_ln -= 1
            if e_ln > s_ln:
                with atomic_text_undo(self.code_text):
                    for ln in range(s_ln, e_ln + 1):
                        self.code_text.insert(f"{ln}.0", step)
                self.code_text.tag_remove("sel", "1.0", "end")
                self.code_text.tag_add("sel", f"{s_ln}.0", f"{e_ln}.end")
                self._update_cursor_status()
                return "break"
        except tk.TclError:
            pass
        with atomic_text_undo(self.code_text):
            try:
                self.code_text.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            self.code_text.insert("insert", step)
        self._update_cursor_status()
        return "break"

    def _on_json_shift_tab(self, _event=None):
        """Shift+Tab basıldığında aktif satırın veya seçili satırların başından girinti adımını geri çeker."""
        if getattr(self, "read_only", False):
            return "break"
        step_n = max(1, int(getattr(self, "json_indent", 2)))
        try:
            s_idx = self.code_text.index("sel.first")
            e_idx = self.code_text.index("sel.last")
            s_ln = int(s_idx.split(".")[0])
            e_ln, e_col = (int(p) for p in e_idx.split("."))
            if e_col == 0 and e_ln > s_ln:
                e_ln -= 1
            had_sel = True
        except tk.TclError:
            cur_ln = int(str(self.code_text.index("insert")).split(".")[0])
            s_ln, e_ln = cur_ln, cur_ln
            had_sel = False

        with atomic_text_undo(self.code_text):
            for ln in range(s_ln, e_ln + 1):
                line_txt = self.code_text.get(f"{ln}.0", f"{ln}.end")
                if line_txt.startswith("\t"):
                    self.code_text.delete(f"{ln}.0", f"{ln}.1")
                else:
                    lead = len(line_txt) - len(line_txt.lstrip(" "))
                    rem = min(step_n, lead)
                    if rem > 0:
                        self.code_text.delete(f"{ln}.0", f"{ln}.{rem}")
        if had_sel:
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_ln}.0", f"{e_ln}.end")
        self._update_cursor_status()
        return "break"

    def _on_json_backspace(self, _event=None):
        """Boş parantez/tırnak çiftini ({}, [], \"\") veya satır başı girintisini akıllı siler."""
        if getattr(self, "read_only", False):
            return "break"
        try:
            if self.code_text.get("sel.first", "sel.last"):
                return None
        except tk.TclError:
            pass
        prev_ch = self.code_text.get("insert-1c", "insert")
        next_ch = self.code_text.get("insert", "insert+1c")
        if prev_ch in _JSON_AUTO_PAIR and _JSON_AUTO_PAIR[prev_ch] == next_ch:
            with atomic_text_undo(self.code_text):
                self.code_text.delete("insert-1c", "insert+1c")
            self._update_cursor_status()
            return "break"
        return None

    def _on_json_auto_pair(self, event):
        """JSON parantezleri ve çift tırnak için otomatik kapatma, sarmalama ve kapanış üzerinden atlama uygular."""
        if getattr(self, "read_only", False):
            return "break"
        if (event.state & 0x4) and not (event.state & (0x20000 | 0x8)):
            return None
        ch = getattr(event, "char", "")
        if ch not in _JSON_AUTO_PAIR and ch not in _JSON_CLOSING_CHARS:
            return None
        try:
            sel = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel = ""
        if sel and ch in _JSON_AUTO_PAIR:
            s_idx = self.code_text.index("sel.first")
            with atomic_text_undo(self.code_text):
                self.code_text.delete("sel.first", "sel.last")
                self.code_text.insert(s_idx, ch + sel + _JSON_AUTO_PAIR[ch])
            self.code_text.mark_set("insert", f"{s_idx}+{1 + len(sel)}c")
            self._update_cursor_status()
            return "break"
        next_ch = self.code_text.get("insert", "insert+1c")
        if ch in _JSON_CLOSING_CHARS and next_ch == ch:
            self.code_text.mark_set("insert", "insert+1c")
            self._update_cursor_status()
            return "break"
        if ch in _JSON_AUTO_PAIR:
            with atomic_text_undo(self.code_text):
                self.code_text.insert("insert", ch + _JSON_AUTO_PAIR[ch])
            self.code_text.mark_set("insert", "insert-1c")
            self._update_cursor_status()
            return "break"
        return None
