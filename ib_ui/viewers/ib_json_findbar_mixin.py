"""JSON Editör için açılır-kapanır birleşik Bul ve Değiştir şeridi (Tümü / Anahtarlar / Değerler kapsam filtreli) Mixin'i."""

import bisect
import re
import tkinter as tk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_editor.ib_py_editor_ops import atomic_text_undo, find_text_matches
from ib_ui.explorer.ib_window_utils import attach_tooltip

JSON_SEARCH_SCOPES = ("Tümü", "Anahtarlar", "Değerler")
_JSON_SCOPE_TOKEN_RE = re.compile(
    r'(?P<key>"(?:\\.|[^"\\])*")(?=\s*:)'
    r'|(?P<val>"(?:\\.|[^"\\])*"|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|\btrue\b|\bfalse\b|\bnull\b)'
)


def _build_line_starts(text):
    """Metindeki her satırın 0-tabanlı başlangıç karakter indekslerini döndürür."""
    starts = [0]
    idx = text.find("\n")
    while idx != -1:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _offset_to_tk_index(line_starts, offset):
    """0-tabanlı karakter ofsetini Tkinter 'satır.sütun' indeksine çevirir."""
    ln_idx = bisect.bisect_right(line_starts, offset) - 1
    col = offset - line_starts[ln_idx]
    return f"{ln_idx + 1}.{col}"


def find_json_scoped_matches(text, query, scope="Tümü", case_sensitive=False, whole_word=False, use_regex=False):
    """JSON metninde Tümü, yalnızca Anahtarlar veya yalnızca Değerler kapsamında arama eşleşmelerini döndürür."""
    raw_matches, err = find_text_matches(
        text, query, case_sensitive=case_sensitive, whole_word=whole_word, use_regex=use_regex
    )
    if err or not raw_matches or scope == "Tümü":
        return raw_matches, err

    want_group = "key" if scope == "Anahtarlar" else "val"
    spans = []
    for tok in _JSON_SCOPE_TOKEN_RE.finditer(text or ""):
        if tok.lastgroup == want_group:
            s_off, e_off = tok.start(), tok.end()
            # Tırnaklı anahtar/metinlerde tırnak içi veya tam eşleşmeyi kapsa
            spans.append((s_off, e_off))

    if not spans:
        return [], None

    span_starts = [sp[0] for sp in spans]
    filtered = []
    for s_off, e_off, matched in raw_matches:
        idx = bisect.bisect_right(span_starts, s_off) - 1
        if idx >= 0:
            sp_s, sp_e = spans[idx]
            if s_off >= sp_s and e_off <= sp_e:
                filtered.append((s_off, e_off, matched))
    return filtered, None


class JsonFindBarMixin:
    """JSON editörü için Ctrl+F / Ctrl+H ile açılan, Esc ile kapanan kapsam filtreli Bul/Değiştir şeridi sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_json_find_state(self):
        """Bul/Değiştir şeridi ve arama seçeneklerinin başlangıç durumlarını tanımlar."""
        self.find_bar_visible = False
        self.replace_bar_visible = False
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.search_scope_var = ctk.StringVar(value="Tümü")
        self.search_var = ctk.StringVar()
        self.replace_var = ctk.StringVar()
        self._search_matches = []
        self._search_idx = -1

    def _build_json_find_bar(self):
        """Başlangıçta gizli, Ctrl+F / Ctrl+H ile açılan JSON kapsam filtreli Bul ve Değiştir şeridini oluşturur."""
        self.find_bar = ctk.CTkFrame(cast(Any, self), fg_color="#232730", corner_radius=6)
        self._find_row = ctk.CTkFrame(self.find_bar, fg_color="transparent")
        self._find_row.pack(fill="x", padx=4, pady=2)

        self._replace_expand_btn = ctk.CTkButton(
            self._find_row, text="▸", width=24, height=26,
            fg_color="transparent", hover_color="#37474f",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.toggle_replace_bar,
        )
        self._replace_expand_btn.pack(side="left", padx=(6, 2), pady=4)
        attach_tooltip(self._replace_expand_btn, "Değiştir Satırını Aç/Kapat", "Bul şeridinin altında Değiştir alanını genişletir veya daraltır.", "Ctrl+H", "Ctrl+H")

        self._find_icon_lbl = ctk.CTkLabel(self._find_row, text="🔎", font=ctk.CTkFont(size=12), text_color="#90caf9")
        self._find_icon_lbl.pack(side="left", padx=(2, 4))

        self.search_entry = ctk.CTkEntry(
            self._find_row, textvariable=self.search_var, width=215, height=26,
            font=ctk.CTkFont(size=12),
        )
        self.search_entry.pack(side="left", padx=(0, 6), pady=4)
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind("<KeyRelease>", self._on_search_entry_key_release)
        self.search_entry.bind("<Escape>", lambda _e: (self.toggle_find_bar(show=False), "break")[1])

        self.search_scope_combo = ctk.CTkComboBox(
            self._find_row,
            values=list(JSON_SEARCH_SCOPES),
            variable=self.search_scope_var,
            width=102,
            height=26,
            state="readonly",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda _v: self.perform_search(),
        )
        self.search_scope_combo.pack(side="left", padx=(0, 6))
        attach_tooltip(
            self.search_scope_combo,
            "JSON Arama Kapsamı",
            "Aramayı tüm belge, yalnızca JSON anahtarları veya yalnızca değerlerle sınırlar.",
            "Tümü | Anahtarlar | Değerler",
        )

        self.case_btn = ctk.CTkButton(
            self._find_row, text="Aa", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("case_sensitive"),
        )
        self.case_btn.pack(side="left", padx=2)
        attach_tooltip(self.case_btn, "Büyük/Küçük Harf Duyarlı", "Yalnızca birebir aynı harf büyüklüğündeki eşleşmeleri bulur.", "Key ≠ key")

        self.word_btn = ctk.CTkButton(
            self._find_row, text="\\b", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("whole_word"),
        )
        self.word_btn.pack(side="left", padx=2)
        attach_tooltip(self.word_btn, "Tam Kelime Eşleşmesi", "Yalnızca bağımsız tam kelimeleri eşleştirir.", "'id' → 'width' hariç")

        self.regex_btn = ctk.CTkButton(
            self._find_row, text=".*", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("use_regex"),
        )
        self.regex_btn.pack(side="left", padx=(2, 6))
        attach_tooltip(self.regex_btn, "Düzenli İfade (Regex)", "Arama ifadesini Python düzenli ifadesi (re) olarak yorumlar.", "target_\\w+")

        prev_btn = ctk.CTkButton(
            self._find_row, text="▲", width=28, height=26, fg_color="#37474f", hover_color="#455a64",
            command=self.find_prev,
        )
        prev_btn.pack(side="left", padx=2)
        attach_tooltip(prev_btn, "Önceki Eşleşme", "Bir önceki arama eşleşmesine atlar.", "", "Shift+F3")

        next_btn = ctk.CTkButton(
            self._find_row, text="▼", width=28, height=26, fg_color="#37474f", hover_color="#455a64",
            command=self.find_next,
        )
        next_btn.pack(side="left", padx=2)
        attach_tooltip(next_btn, "Sonraki Eşleşme", "Bir sonraki arama eşleşmesine atlar.", "", "F3")

        self.search_count_lbl = ctk.CTkLabel(
            self._find_row, text="", width=64, font=ctk.CTkFont(size=11, weight="bold"), text_color="#b0bec5",
        )
        self.search_count_lbl.pack(side="left", padx=(6, 4))

        close_btn = ctk.CTkButton(
            self._find_row, text="×", width=26, height=24, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_find_bar(show=False),
        )
        close_btn.pack(side="right", padx=(4, 6))
        attach_tooltip(close_btn, "Arama Şeridini Kapat", "Arama/değiştirme şeridini kapatır ve odağı koda döndürür.", "", "Esc")

        # 2. alt satır: Değiştir
        self.replace_bar = ctk.CTkFrame(self.find_bar, fg_color="transparent")
        ctk.CTkLabel(
            self.replace_bar, text="🔁", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9",
        ).pack(side="left", padx=(34, 4), pady=4)

        self.replace_entry = ctk.CTkEntry(
            self.replace_bar, textvariable=self.replace_var, placeholder_text="Yeni metin...",
            width=215, height=26, font=ctk.CTkFont(size=12),
        )
        self.replace_entry.pack(side="left", padx=(0, 6), pady=4)
        self.replace_entry.bind("<Return>", lambda _e: self.replace_current_match())
        self.replace_entry.bind("<Escape>", lambda _e: (self.toggle_find_bar(show=False), "break")[1])

        self.replace_one_btn = ctk.CTkButton(
            self.replace_bar, text="Değiştir", width=78, height=26, fg_color="#1f538d", hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.replace_current_match,
        )
        self.replace_one_btn.pack(side="left", padx=2)

        self.replace_all_btn = ctk.CTkButton(
            self.replace_bar, text="Tümünü Değiştir", width=116, height=26, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.replace_all_matches,
        )
        self.replace_all_btn.pack(side="left", padx=2)

        self.replace_status_lbl = ctk.CTkLabel(
            self.replace_bar, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5",
        )
        self.replace_status_lbl.pack(side="left", padx=8)

    def _prefill_search_from_selection(self):
        """Kod alanında tek satırlık seçili bir metin varsa arama kutusuna otomatik doldurur."""
        try:
            sel = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel = ""
        if sel and ("\n" not in sel) and len(sel) <= 120:
            self.search_var.set(sel)
            return True
        return False

    def toggle_find_bar(self, show=None, prefill_selection=True):
        """Birleşik Bul şeridini açar veya kapatır; açılırken seçili kelimeyi otomatik doldurabilir."""
        target = (not self.find_bar_visible) if show is None else bool(show)
        anchor = getattr(self, "breadcrumb_bar", None) or self.workspace_frame
        if target:
            if getattr(self, "view_mode", "split") == "tree":
                self.set_view_mode("split")
            if not self.find_bar_visible:
                self.find_bar_visible = True
                self.find_bar.pack(fill="x", padx=10, pady=(0, 4), before=anchor)
            if prefill_selection:
                self._prefill_search_from_selection()
            self.search_entry.focus_set()
            try:
                self.search_entry.select_range(0, "end")
            except Exception:
                pass
            if self.search_var.get():
                self.perform_search()
        else:
            self.find_bar_visible = False
            if self.replace_bar_visible:
                self.replace_bar_visible = False
                self.replace_bar.pack_forget()
                self._replace_expand_btn.configure(text="▸")
            self.find_bar.pack_forget()
            try:
                self.code_text.tag_remove("search_match", "1.0", "end")
                self.code_text.tag_remove("search_current", "1.0", "end")
                self.code_text.focus_set()
            except tk.TclError:
                pass
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        return "break"

    def _focus_search(self):
        """Ctrl+F ile birleşik Bul şeridini açıp arama kutusuna odaklanır."""
        return self.toggle_find_bar(show=True, prefill_selection=True)

    def toggle_replace_bar(self, show=None):
        """Birleşik şerit içinde Değiştir (Ctrl+H) alt satırını açar veya kapatır."""
        target = (not self.replace_bar_visible) if show is None else bool(show)
        if target and getattr(self, "read_only", False):
            return "break"
        if target == self.replace_bar_visible:
            if target:
                self.replace_entry.focus_set()
            return "break"
        self.replace_bar_visible = target
        anchor = getattr(self, "breadcrumb_bar", None) or self.workspace_frame
        if target:
            if getattr(self, "view_mode", "split") == "tree":
                self.set_view_mode("split")
            if not self.find_bar_visible:
                self.find_bar_visible = True
                self.find_bar.pack(fill="x", padx=10, pady=(0, 4), before=anchor)
            self._prefill_search_from_selection()
            self.replace_bar.pack(fill="x", padx=4, pady=(0, 3))
            self._replace_expand_btn.configure(text="▾")
            if self.search_var.get():
                self.replace_entry.focus_set()
                try:
                    self.replace_entry.select_range(0, "end")
                except Exception:
                    pass
            else:
                self.search_entry.focus_set()
            self.perform_search()
        else:
            self.replace_bar.pack_forget()
            self._replace_expand_btn.configure(text="▸")
            if self.find_bar_visible:
                self.search_entry.focus_set()
            else:
                self.code_text.focus_set()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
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
        """Aktif kapsam (Tümü/Anahtarlar/Değerler) ve seçeneklerle tüm JSON eşleşmelerini bulup vurgular."""
        txt_w = self.code_text
        txt_w.tag_remove("search_match", "1.0", "end")
        txt_w.tag_remove("search_current", "1.0", "end")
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
        scope = self.search_scope_var.get() if hasattr(self, "search_scope_var") else "Tümü"
        raw_matches, err = find_json_scoped_matches(
            full_text,
            query,
            scope=scope,
            case_sensitive=self.search_case_sensitive,
            whole_word=self.search_whole_word,
            use_regex=self.search_use_regex,
        )
        if err:
            self.search_count_lbl.configure(text="⚠️ Regex", text_color="#ef5350")
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text=f"⚠️ Hatalı regex: {err}", text_color="#ef5350")
            return

        line_starts = _build_line_starts(full_text)
        for s_off, e_off, _matched in raw_matches:
            p1 = _offset_to_tk_index(line_starts, s_off)
            p2 = _offset_to_tk_index(line_starts, e_off)
            txt_w.tag_add("search_match", p1, p2)
            self._search_matches.append((p1, p2))

        if self._search_matches:
            self._search_idx = 0
            self.search_count_lbl.configure(text_color="#b0bec5")
            self._highlight_current_match()
        else:
            self.search_count_lbl.configure(text="0/0", text_color="#ef5350")

    def _highlight_current_match(self):
        """Aktif arama eşleşmesini öne çıkarır ve görünür alana kaydırır."""
        if not self._search_matches or not (0 <= self._search_idx < len(self._search_matches)):
            return
        self.code_text.tag_remove("search_current", "1.0", "end")
        p1, p2 = self._search_matches[self._search_idx]
        self.code_text.tag_add("search_current", p1, p2)
        self.code_text.see(p1)
        self.search_count_lbl.configure(text=f"{self._search_idx + 1}/{len(self._search_matches)}")

    def replace_current_match(self):
        """Aktif eşleşmeyi yeni metinle değiştirir (salt-okunur modda engellenir)."""
        if getattr(self, "read_only", False):
            return False
        if not self._search_matches:
            self.perform_search()
        if not self._search_matches or not (0 <= self._search_idx < len(self._search_matches)):
            return False
        p1, p2 = self._search_matches[self._search_idx]
        repl = self.replace_var.get()
        prev_idx = self._search_idx
        with atomic_text_undo(self.code_text):
            self.code_text.delete(p1, p2)
            self.code_text.insert(p1, repl)
        self._on_text_modified()
        self.perform_search()
        if self._search_matches:
            self._search_idx = min(prev_idx, len(self._search_matches) - 1)
            self._highlight_current_match()
        self.replace_status_lbl.configure(text="✅ 1 eşleşme değiştirildi", text_color="#81c784")
        return True

    def replace_all_matches(self):
        """Aktif kapsamdaki tüm eşleşmeleri tek Undo bloğunda topluca değiştirir."""
        if getattr(self, "read_only", False):
            return 0
        self.perform_search()
        if not self._search_matches:
            return 0
        snap = list(self._search_matches)
        repl = self.replace_var.get()
        with atomic_text_undo(self.code_text):
            for p1, p2 in reversed(snap):
                self.code_text.delete(p1, p2)
                self.code_text.insert(p1, repl)
        self._on_text_modified()
        self.perform_search()
        self.replace_status_lbl.configure(text=f"✅ {len(snap)} adet değiştirildi", text_color="#81c784")
        return len(snap)
