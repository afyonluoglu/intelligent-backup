import bisect
from contextlib import contextmanager
import re
import tkinter as tk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk


@contextmanager
def atomic_text_undo(text_widget):
    """Verilen tk.Text widget'ındaki tüm düzenlemeleri tek bir atomik Geri Al (Undo) bloğu olarak gruplar."""
    prev_auto = text_widget.cget("autoseparators")
    text_widget.edit_separator()
    text_widget.configure(autoseparators=False)
    try:
        yield
    finally:
        text_widget.configure(autoseparators=prev_auto)
        text_widget.edit_separator()


def find_text_matches(text, query, case_sensitive=False, whole_word=False, use_regex=False):
    """Verilen metinde büyük/küçük harf, tam kelime ve regex seçeneklerine göre tüm eşleşmeleri bulur."""
    if not query:
        return [], None
    pattern = query if use_regex else re.escape(query)
    if whole_word:
        pattern = rf"\b(?:{pattern})\b"
    flags = 0 if case_sensitive else re.IGNORECASE
    try:
        regex = re.compile(pattern, flags)
    except re.error as exc:
        return [], str(exc)

    matches = []
    for m in regex.finditer(text):
        if m.start() == m.end():
            continue
        matches.append((m.start(), m.end(), m.group(0)))
    return matches, None


def _build_line_starts(text):
    """Metindeki her satırın başlangıç karakter ofsetlerini artan sırada döndürür."""
    starts = [0]
    idx = text.find("\n")
    while idx != -1:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _offset_to_tk_index(line_starts, offset):
    """Karakter ofsetini Tkinter 'satır.sütun' indeksine dönüştürür."""
    line_idx = bisect.bisect_right(line_starts, offset) - 1
    col = offset - line_starts[line_idx]
    return f"{line_idx + 1}.{col}"


_DEDENT_KEYWORDS_RE = re.compile(r"^(?:return|pass|break|continue|raise)\b")
_AUTO_PAIR_MAP = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
_CLOSING_PAIR_CHARS = frozenset({")", "]", "}", '"', "'"})
_OPEN_BRACKETS = {"(": ")", "[": "]", "{": "}"}
_CLOSE_BRACKETS = {")": "(", "]": "[", "}": "{"}


def find_matching_bracket(text, cursor_offset, max_scan=20000):
    """İmlecin hemen solundaki veya altındaki parantezin yığın taramasıyla eşleşen konumunu (a, b) döndürür."""
    if not text:
        return None
    length = len(text)
    candidates = []
    if 0 < cursor_offset <= length:
        candidates.append(cursor_offset - 1)
    if 0 <= cursor_offset < length:
        candidates.append(cursor_offset)

    target_pos = None
    target_ch = None
    for pos in candidates:
        ch = text[pos]
        if ch in _OPEN_BRACKETS or ch in _CLOSE_BRACKETS:
            target_pos = pos
            target_ch = ch
            break
    if target_pos is None:
        return None

    if target_ch in _OPEN_BRACKETS:
        want = _OPEN_BRACKETS[target_ch]
        depth = 0
        limit = min(length, target_pos + max_scan)
        for idx in range(target_pos, limit):
            c = text[idx]
            if c == target_ch:
                depth += 1
            elif c == want:
                depth -= 1
                if depth == 0:
                    return (target_pos, idx)
        return None

    want = _CLOSE_BRACKETS[target_ch]
    depth = 0
    limit = max(0, target_pos - max_scan)
    for idx in range(target_pos, limit - 1, -1):
        c = text[idx]
        if c == target_ch:
            depth += 1
        elif c == want:
            depth -= 1
            if depth == 0:
                return (idx, target_pos)
    return None


def _strip_inline_comment(line):
    """Tırnak içindeki '#' karakterlerini koruyarak satır sonundaki Python yorumunu temizler."""
    in_quote = None
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if in_quote:
            if ch == in_quote:
                in_quote = None
        elif ch in ("'", '"'):
            in_quote = ch
        elif ch == "#":
            return line[:idx]
    return line


def compute_smart_newline_indent(line_before_cursor):
    """İmleç öncesindeki satıra göre bir sonraki satır için akıllı 4-boşluk girintisini hesaplar."""
    m = re.match(r"^[ \t]*", line_before_cursor or "")
    base_indent = (m.group(0) if m else "").replace("\t", "    ")
    code_part = _strip_inline_comment(line_before_cursor or "").strip()
    if code_part.endswith(":"):
        return base_indent + "    "
    if _DEDENT_KEYWORDS_RE.match(code_part) and len(base_indent) >= 4:
        return base_indent[:-4]
    return base_indent


class PyEditorOpsMixin:
    """Python editörü için gelişmiş Bul/Değiştir (Ctrl+H) ve akıllı düzenleme işlemlerini sağlayan Mixin."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_find_replace_state(self):
        """Bul ve Değiştir çubuğu ile arama seçeneklerinin başlangıç durumlarını tanımlar."""
        self.replace_bar_visible = False
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.replace_var = ctk.StringVar()

    def _build_replace_bar(self):
        """Arama çubuğunun altında Ctrl+H ile açılıp kapanabilen Değiştir (Replace) çubuğunu oluşturur."""
        self.replace_bar = ctk.CTkFrame(cast(Any, self), fg_color="#232730", corner_radius=6)

        ctk.CTkLabel(
            self.replace_bar, text="🔁 Değiştir:", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9"
        ).pack(side="left", padx=(12, 6), pady=5)

        self.replace_entry = ctk.CTkEntry(
            self.replace_bar,
            textvariable=self.replace_var,
            placeholder_text="Yeni metin...",
            width=210,
            height=26,
            font=ctk.CTkFont(size=12),
        )
        self.replace_entry.pack(side="left", padx=(0, 6), pady=5)
        self.replace_entry.bind("<Return>", lambda _e: self.replace_current_match())

        self.case_btn = ctk.CTkButton(
            self.replace_bar, text="Aa", width=34, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("case_sensitive")
        )
        self.case_btn.pack(side="left", padx=2)

        self.word_btn = ctk.CTkButton(
            self.replace_bar, text="\\b", width=34, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("whole_word")
        )
        self.word_btn.pack(side="left", padx=2)

        self.regex_btn = ctk.CTkButton(
            self.replace_bar, text=".*", width=34, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("use_regex")
        )
        self.regex_btn.pack(side="left", padx=(2, 8))

        self.replace_one_btn = ctk.CTkButton(
            self.replace_bar, text="Değiştir", width=78, height=26, fg_color="#1f538d", hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.replace_current_match
        )
        self.replace_one_btn.pack(side="left", padx=2)

        self.replace_all_btn = ctk.CTkButton(
            self.replace_bar, text="Tümünü Değiştir", width=116, height=26, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.replace_all_matches
        )
        self.replace_all_btn.pack(side="left", padx=2)

        self.replace_status_lbl = ctk.CTkLabel(
            self.replace_bar, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5"
        )
        self.replace_status_lbl.pack(side="left", padx=8)

        ctk.CTkButton(
            self.replace_bar, text="×", width=26, height=24, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_replace_bar(show=False)
        ).pack(side="right", padx=(4, 8))

    def toggle_replace_bar(self, show=None):
        """Değiştir (Ctrl+H) çubuğunu açar veya kapatır."""
        target = (not self.replace_bar_visible) if show is None else bool(show)
        if target == self.replace_bar_visible:
            if target:
                self.replace_entry.focus_set()
            return "break"
        self.replace_bar_visible = target
        if target:
            self.replace_bar.pack(fill="x", padx=10, pady=(0, 6), before=self.main_paned)
            if self.search_var.get():
                self.replace_entry.focus_set()
                self.replace_entry.select_range(0, "end")
            else:
                self._focus_search()
            self.perform_search()
        else:
            self.replace_bar.pack_forget()
            self.code_text.focus_set()
        return "break"

    def toggle_search_option(self, option_name):
        """Büyük/küçük harf (Aa), tam kelime (\\b) veya regex (.*) arama seçeneğini değiştirir."""
        attr_map = {
            "case_sensitive": ("search_case_sensitive", "case_btn"),
            "whole_word": ("search_whole_word", "word_btn"),
            "use_regex": ("search_use_regex", "regex_btn"),
        }
        if option_name not in attr_map:
            return
        attr, btn_attr = attr_map[option_name]
        new_val = not getattr(self, attr, False)
        setattr(self, attr, new_val)
        btn = getattr(self, btn_attr, None)
        if btn is not None:
            btn.configure(fg_color="#1f538d" if new_val else "#37474f")
        self.perform_search()

    def perform_search(self):
        """Metinde aktif seçeneklerle (Aa, \\b, Regex) tüm eşleşmeleri bulup vurgular."""
        txt_w = self._get_viewer_text()
        if txt_w is None:
            return
        txt_w.tag_remove("search_match", "1.0", "end")
        txt_w.tag_remove("search_current", "1.0", "end")
        txt_w.tag_remove("search_active", "1.0", "end")
        self._search_matches = []
        self._search_idx = -1
        if hasattr(self, "replace_status_lbl"):
            self.replace_status_lbl.configure(text="", text_color="#b0bec5")

        query = self.search_var.get()
        self._last_search_query = query
        if not query:
            self.search_count_lbl.configure(text="", text_color="#b0bec5")
            return

        full_text = txt_w.get("1.0", "end-1c")
        raw_matches, err = find_text_matches(
            full_text,
            query,
            case_sensitive=getattr(self, "search_case_sensitive", False),
            whole_word=getattr(self, "search_whole_word", False),
            use_regex=getattr(self, "search_use_regex", False),
        )
        if err:
            self.search_count_lbl.configure(text="⚠️ Regex", text_color="#ef5350")
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text=f"⚠️ Hatalı regex: {err}", text_color="#ef5350")
            return

        line_starts = _build_line_starts(full_text)
        for s_off, e_off, _matched in raw_matches:
            pos = _offset_to_tk_index(line_starts, s_off)
            end_pos = _offset_to_tk_index(line_starts, e_off)
            txt_w.tag_add("search_match", pos, end_pos)
            self._search_matches.append((pos, end_pos))

        if self._search_matches:
            self._search_idx = 0
            self.search_count_lbl.configure(text_color="#b0bec5")
            self._highlight_current_match()
        else:
            self.search_count_lbl.configure(text="0/0", text_color="#ef5350")

    def _compute_replacement_text(self, matched_text):
        """Regex modunda geri referansları da destekleyerek eşleşen parça için yeni metni üretir."""
        repl = self.replace_var.get()
        if not getattr(self, "search_use_regex", False):
            return repl
        query = self.search_var.get()
        pattern = rf"\b(?:{query})\b" if getattr(self, "search_whole_word", False) else query
        flags = 0 if getattr(self, "search_case_sensitive", False) else re.IGNORECASE
        try:
            return re.sub(pattern, repl, matched_text, count=1, flags=flags)
        except re.error:
            return repl

    def replace_current_match(self):
        """Aktif arama eşleşmesini yeni metinle değiştirir ve bir sonraki eşleşmeye geçer."""
        if getattr(self, "read_only", False):
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text="🔒 Salt-okunur modda değiştirilemez", text_color="#ffb74d")
            return False
        if not self._search_matches:
            self.perform_search()
        if not self._search_matches or not (0 <= self._search_idx < len(self._search_matches)):
            return False

        pos, end_pos = self._search_matches[self._search_idx]
        matched_text = self.code_text.get(pos, end_pos)
        new_text = self._compute_replacement_text(matched_text)
        prev_idx = self._search_idx

        self.code_text.edit_separator()
        self.code_text.delete(pos, end_pos)
        self.code_text.insert(pos, new_text)
        self.code_text.edit_separator()

        self.perform_search()
        if self._search_matches:
            self._search_idx = min(prev_idx, len(self._search_matches) - 1)
            self._highlight_current_match()
        if hasattr(self, "replace_status_lbl"):
            self.replace_status_lbl.configure(text="✅ 1 eşleşme değiştirildi", text_color="#81c784")
        return True

    def replace_all_matches(self):
        """Tüm eşleşmeleri tek Undo bloğu içinde topluca değiştirir ve değiştirilen adedi bildirir."""
        if getattr(self, "read_only", False):
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text="🔒 Salt-okunur modda değiştirilemez", text_color="#ffb74d")
            return 0
        self.perform_search()
        if not self._search_matches:
            return 0

        matches_snapshot = list(self._search_matches)
        count = len(matches_snapshot)

        with atomic_text_undo(self.code_text):
            for pos, end_pos in reversed(matches_snapshot):
                matched_text = self.code_text.get(pos, end_pos)
                new_text = self._compute_replacement_text(matched_text)
                self.code_text.delete(pos, end_pos)
                self.code_text.insert(pos, new_text)

        self.perform_search()
        if hasattr(self, "replace_status_lbl"):
            self.replace_status_lbl.configure(text=f"✅ {count} adet değiştirildi", text_color="#81c784")
        return count

    def _bind_editor_ops_keys(self):
        """Akıllı girintileme, otomatik parantez/tırnak ve düzenleme yardımcılarının tuşlarını kod alanına bağlar."""
        self.code_text.tag_configure("bracket_match", background="#3b4f6b", foreground="#ffd700")
        self.code_text.bind("<Return>", self._on_smart_return)
        self.code_text.bind("<Tab>", self._on_smart_tab)
        self.code_text.bind("<Shift-Tab>", self._on_smart_shift_tab)
        self.code_text.bind("<ISO_Left_Tab>", self._on_smart_shift_tab)
        self.code_text.bind("<BackSpace>", self._on_smart_backspace)
        for seq in (
            "<parenleft>", "<parenright>", "<bracketleft>", "<bracketright>",
            "<braceleft>", "<braceright>", "<quotedbl>", "<apostrophe>",
        ):
            self.code_text.bind(seq, self._on_auto_pair_key)
        for seq in ("<Control-slash>", "<Control-KP_Divide>", "<Control-k>", "<Control-K>"):
            self.code_text.bind(seq, self.toggle_comment_lines)
        self.code_text.bind("<Control-d>", self.duplicate_selection_or_line)
        self.code_text.bind("<Control-D>", self.duplicate_selection_or_line)
        self.code_text.bind("<Alt-Up>", lambda e: self.move_lines_vertical(-1, e))
        self.code_text.bind("<Alt-Down>", lambda e: self.move_lines_vertical(1, e))
        self.code_text.bind("<Control-Shift-k>", self.delete_current_line)
        self.code_text.bind("<Control-Shift-K>", self.delete_current_line)

    def _get_selected_line_bounds(self):
        """Seçim varsa kapsanan başlangıç/bitiş satır numaralarını, yoksa None döndürür."""
        try:
            s_idx = self.code_text.index("sel.first")
            e_idx = self.code_text.index("sel.last")
        except tk.TclError:
            return None
        s_line = int(s_idx.split(".")[0])
        e_line, e_col = (int(p) for p in e_idx.split("."))
        if e_col == 0 and e_line > s_line:
            e_line -= 1
        return s_line, e_line

    def _on_smart_return(self, _event=None):
        """Enter basıldığında mevcut girintiyi korur; ':' sonrası +4, return/pass/break/continue/raise sonrası -4 uygular."""
        if getattr(self, "read_only", False):
            return "break"
        self.code_text.edit_separator()
        try:
            self.code_text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        line_before = self.code_text.get("insert linestart", "insert")
        next_indent = compute_smart_newline_indent(line_before)
        self.code_text.insert("insert", "\n" + next_indent)
        self.code_text.see("insert")
        self.code_text.edit_separator()
        self._update_cursor_status()
        return "break"

    def _on_smart_tab(self, _event=None):
        """Tek imleçte 4 boşluk ekler; çoklu satır seçiminde tüm bloğu 4 boşluk sağa kaydırır."""
        if getattr(self, "read_only", False):
            return "break"
        bounds = self._get_selected_line_bounds()
        if bounds and bounds[1] > bounds[0]:
            s_line, e_line = bounds
            with atomic_text_undo(self.code_text):
                for ln in range(s_line, e_line + 1):
                    self.code_text.insert(f"{ln}.0", "    ")
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_line}.0", f"{e_line}.end")
            self._update_cursor_status()
            return "break"

        self.code_text.edit_separator()
        try:
            self.code_text.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        self.code_text.insert("insert", "    ")
        self.code_text.edit_separator()
        self._update_cursor_status()
        return "break"

    def _on_smart_shift_tab(self, _event=None):
        """Aktif satırın veya seçili bloğun başından en fazla 4 boşluk (veya 1 tab) silerek sola kaydırır."""
        if getattr(self, "read_only", False):
            return "break"
        bounds = self._get_selected_line_bounds()
        if bounds:
            s_line, e_line = bounds
        else:
            cur_line = int(str(self.code_text.index("insert")).split(".")[0])
            s_line, e_line = cur_line, cur_line

        with atomic_text_undo(self.code_text):
            for ln in range(s_line, e_line + 1):
                line_txt = self.code_text.get(f"{ln}.0", f"{ln}.end")
                if line_txt.startswith("\t"):
                    self.code_text.delete(f"{ln}.0", f"{ln}.1")
                else:
                    lead = len(line_txt) - len(line_txt.lstrip(" "))
                    remove_n = min(4, lead)
                    if remove_n > 0:
                        self.code_text.delete(f"{ln}.0", f"{ln}.{remove_n}")

        if bounds:
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_line}.0", f"{e_line}.end")
        self._update_cursor_status()
        return "break"

    def _on_smart_backspace(self, _event=None):
        """İmleç satır başındaki salt boşluk bölgesindeyse ve sütun 4'ün katıysa tek seferde 4 boşluk siler."""
        if getattr(self, "read_only", False):
            return "break"
        try:
            if self.code_text.get("sel.first", "sel.last"):
                return None
        except tk.TclError:
            pass
        line_before = self.code_text.get("insert linestart", "insert")
        if line_before and (line_before.strip(" ") == "") and (len(line_before) % 4 == 0):
            self.code_text.edit_separator()
            self.code_text.delete("insert-4c", "insert")
            self.code_text.edit_separator()
            self._update_cursor_status()
            return "break"
        return None

    def _on_auto_pair_key(self, event):
        """Parantez/tırnak basıldığında otomatik kapatma, overtype atlama veya seçili metni sarmalama uygular."""
        if getattr(self, "read_only", False):
            return "break"
        if (event.state & 0x4) and not (event.state & (0x20000 | 0x8)):
            return None
        ch = getattr(event, "char", "")
        if ch not in _AUTO_PAIR_MAP and ch not in _CLOSING_PAIR_CHARS:
            return None

        # Seçili metin varsa açılış karakteriyle sarmala
        try:
            sel_text = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel_text = ""
        if sel_text and ch in _AUTO_PAIR_MAP:
            close_ch = _AUTO_PAIR_MAP[ch]
            s_idx = self.code_text.index("sel.first")
            self.code_text.edit_separator()
            self.code_text.delete("sel.first", "sel.last")
            self.code_text.insert(s_idx, ch + sel_text + close_ch)
            self.code_text.edit_separator()
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_idx}+1c", f"{s_idx}+{1 + len(sel_text)}c")
            self.code_text.mark_set("insert", f"{s_idx}+{1 + len(sel_text)}c")
            self._update_cursor_status()
            return "break"

        # Aynı kapanış karakterinin üzerindeyken (overtype) yenisini eklemeden sağa atla
        next_ch = self.code_text.get("insert", "insert+1c")
        if ch in _CLOSING_PAIR_CHARS and next_ch == ch:
            self.code_text.mark_set("insert", "insert+1c")
            self._update_cursor_status()
            return "break"

        # Açılış karakteri için otomatik kapatma
        if ch in _AUTO_PAIR_MAP:
            if ch in ("'", '"'):
                cur_idx = self.code_text.index("insert")
                prev2 = self.code_text.get("insert-2c", "insert") if cur_idx != "1.0" else ""
                if prev2 == ch * 2 and next_ch != ch:
                    self.code_text.edit_separator()
                    self.code_text.insert("insert", ch * 4)
                    self.code_text.mark_set("insert", "insert-3c")
                    self.code_text.edit_separator()
                    self._update_cursor_status()
                    return "break"
                prev_ch = self.code_text.get("insert-1c", "insert") if cur_idx != "1.0" else ""
                if (prev_ch and (prev_ch.isalnum() or prev_ch == "_")) or (next_ch and (next_ch.isalnum() or next_ch == "_")):
                    return None
            close_ch = _AUTO_PAIR_MAP[ch]
            self.code_text.edit_separator()
            self.code_text.insert("insert", ch + close_ch)
            self.code_text.mark_set("insert", "insert-1c")
            self.code_text.edit_separator()
            self._update_cursor_status()
            return "break"
        return None

    def _highlight_matching_bracket(self):
        """İmleç yanındaki parantezin eşleşen açılış/kapanış çiftini bracket_match etiketiyle vurgular."""
        try:
            self.code_text.tag_remove("bracket_match", "1.0", "end")
            full_text = self.code_text.get("1.0", "end-1c")
            cursor_offset = len(self.code_text.get("1.0", "insert"))
        except tk.TclError:
            return
        pair = find_matching_bracket(full_text, cursor_offset)
        if not pair:
            return
        line_starts = _build_line_starts(full_text)
        idx_a = _offset_to_tk_index(line_starts, pair[0])
        idx_b = _offset_to_tk_index(line_starts, pair[1])
        self.code_text.tag_add("bracket_match", idx_a, f"{idx_a}+1c")
        self.code_text.tag_add("bracket_match", idx_b, f"{idx_b}+1c")

    def toggle_comment_lines(self, _event=None):
        """Aktif satırda veya seçili satırlarda '# ' yorum önekini akıllıca ekler veya kaldırır (Ctrl+/ / Ctrl+K)."""
        if getattr(self, "read_only", False):
            return "break"
        bounds = self._get_selected_line_bounds()
        if bounds:
            s_line, e_line = bounds
        else:
            cur_line = int(str(self.code_text.index("insert")).split(".")[0])
            s_line, e_line = cur_line, cur_line

        lines = [self.code_text.get(f"{ln}.0", f"{ln}.end") for ln in range(s_line, e_line + 1)]
        non_empty = [l for l in lines if l.strip()]
        all_commented = bool(non_empty) and all(l.lstrip(" \t").startswith("#") for l in non_empty)
        min_indent = min((len(l) - len(l.lstrip(" \t")) for l in non_empty), default=0)

        with atomic_text_undo(self.code_text):
            for offset, line_txt in enumerate(lines):
                ln = s_line + offset
                if not line_txt.strip() and non_empty:
                    continue
                if all_commented:
                    lead = len(line_txt) - len(line_txt.lstrip(" \t"))
                    rem_len = 2 if line_txt[lead:lead + 2] == "# " else 1
                    self.code_text.delete(f"{ln}.{lead}", f"{ln}.{lead + rem_len}")
                else:
                    ins_col = min(min_indent, len(line_txt))
                    self.code_text.insert(f"{ln}.{ins_col}", "# ")

        if bounds:
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_line}.0", f"{e_line}.end")
        self._update_cursor_status()
        return "break"

    def duplicate_selection_or_line(self, _event=None):
        """Seçim varsa seçili metni hemen sonrasına, yoksa aktif satırı bir alt satıra çoğaltır (Ctrl+D)."""
        if getattr(self, "read_only", False):
            return "break"
        try:
            sel_text = self.code_text.get("sel.first", "sel.last")
            sel_end = self.code_text.index("sel.last")
        except tk.TclError:
            sel_text = ""
            sel_end = None

        self.code_text.edit_separator()
        if sel_text and sel_end:
            self.code_text.insert(sel_end, sel_text)
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", sel_end, f"{sel_end}+{len(sel_text)}c")
            self.code_text.mark_set("insert", f"{sel_end}+{len(sel_text)}c")
        else:
            cur_line, cur_col = (int(p) for p in str(self.code_text.index("insert")).split("."))
            line_txt = self.code_text.get(f"{cur_line}.0", f"{cur_line}.end")
            self.code_text.insert(f"{cur_line}.end", "\n" + line_txt)
            self.code_text.mark_set("insert", f"{cur_line + 1}.{cur_col}")
        self.code_text.edit_separator()
        self.code_text.see("insert")
        self._update_cursor_status()
        return "break"

    def move_lines_vertical(self, direction, _event=None):
        """Aktif satırı veya seçili satır bloğunu bir satır yukarı (-1) veya aşağı (+1) taşır (Alt+Up/Down)."""
        if getattr(self, "read_only", False):
            return "break"
        total_lines = int(str(self.code_text.index("end-1c")).split(".")[0])
        bounds = self._get_selected_line_bounds()
        cur_line, cur_col = (int(p) for p in str(self.code_text.index("insert")).split("."))
        s_line, e_line = bounds if bounds else (cur_line, cur_line)

        if direction < 0 and s_line <= 1:
            return "break"
        if direction > 0 and e_line >= total_lines:
            return "break"

        with atomic_text_undo(self.code_text):
            if direction < 0:
                above = self.code_text.get(f"{s_line - 1}.0", f"{s_line - 1}.end")
                block = self.code_text.get(f"{s_line}.0", f"{e_line}.end")
                self.code_text.delete(f"{s_line - 1}.0", f"{e_line}.end")
                self.code_text.insert(f"{s_line - 1}.0", block + "\n" + above)
                new_s, new_e = s_line - 1, e_line - 1
            else:
                block = self.code_text.get(f"{s_line}.0", f"{e_line}.end")
                below = self.code_text.get(f"{e_line + 1}.0", f"{e_line + 1}.end")
                self.code_text.delete(f"{s_line}.0", f"{e_line + 1}.end")
                self.code_text.insert(f"{s_line}.0", below + "\n" + block)
                new_s, new_e = s_line + 1, e_line + 1

        if bounds:
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{new_s}.0", f"{new_e}.end")
            self.code_text.mark_set("insert", f"{new_s}.0")
        else:
            self.code_text.mark_set("insert", f"{new_s}.{cur_col}")
        self.code_text.see("insert")
        self._update_cursor_status()
        return "break"

    def delete_current_line(self, _event=None):
        """Aktif satırı tek hamlede siler ve imleci aynı sütun hizasında tutar (Ctrl+Shift+K)."""
        if getattr(self, "read_only", False):
            return "break"
        total_lines = int(str(self.code_text.index("end-1c")).split(".")[0])
        cur_line, cur_col = (int(p) for p in str(self.code_text.index("insert")).split("."))

        self.code_text.edit_separator()
        if total_lines <= 1:
            self.code_text.delete("1.0", "1.end")
            target_line = 1
        elif cur_line < total_lines:
            self.code_text.delete(f"{cur_line}.0", f"{cur_line + 1}.0")
            target_line = cur_line
        else:
            self.code_text.delete(f"{cur_line - 1}.end", f"{cur_line}.end")
            target_line = cur_line - 1
        self.code_text.edit_separator()

        line_len = len(self.code_text.get(f"{target_line}.0", f"{target_line}.end"))
        self.code_text.mark_set("insert", f"{target_line}.{min(cur_col, line_len)}")
        self.code_text.see("insert")
        self._update_cursor_status()
        return "break"
