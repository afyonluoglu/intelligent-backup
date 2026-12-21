"""Word (.docx) okuyucu için gelişmiş arama seçenekleri (Aa, \\b, .*, İ/ı, kapsam) ve sonuç çekmecesi Mixin'i."""

import bisect
import re
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, List, Optional, Tuple
import customtkinter as ctk

from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import WidgetTooltip

DOCX_SEARCH_SCOPES = ("Tümü", "Başlıklar", "Tablolar", "Dipnot & Yorumlar")
_SCOPE_TAG_MAP = {
    "Başlıklar": "docx_scope_heading",
    "Tablolar": "docx_scope_table",
    "Dipnot & Yorumlar": "docx_scope_fn_comment",
}
_MAX_DRAWER_ROWS = 500

_TR_CASED_MAP = {
    "İ": "I", "ı": "i",
    "Ş": "S", "ş": "s",
    "Ğ": "G", "ğ": "g",
    "Ü": "U", "ü": "u",
    "Ö": "O", "ö": "o",
    "Ç": "C", "ç": "c",
    "Â": "A", "â": "a",
    "Î": "I", "î": "i",
    "Û": "U", "û": "u",
}
_TR_LOWER_EXTRA = {chr(c): chr(c + 32) for c in range(ord("A"), ord("Z") + 1)}
_TR_LOWER_EXTRA.update({k: v.lower() for k, v in _TR_CASED_MAP.items()})
_TR_LOWER_EXTRA["I"] = "i"
_TR_FOLD_CASED_TABLE = str.maketrans(_TR_CASED_MAP)
_TR_FOLD_LOWER_TABLE = str.maketrans(_TR_LOWER_EXTRA)


def fold_turkish_text(text: str, case_sensitive: bool = False) -> str:
    """Türkçe aksanlı ve noktalı/noktasız harfleri birebir 1-1 uzunlukta ASCII karşılıklarına katlar."""
    raw = str(text or "")
    if not raw:
        return ""
    return raw.translate(_TR_FOLD_CASED_TABLE if case_sensitive else _TR_FOLD_LOWER_TABLE)


def _fold_regex_query_turkish(query: str, case_sensitive: bool = False) -> str:
    """Regex kaçış dizilerini (\\b, \\d vb.) bozmadan sorgu içindeki Türkçe harfleri katlar."""
    table = _TR_FOLD_CASED_TABLE if case_sensitive else _TR_FOLD_LOWER_TABLE
    out = []
    i = 0
    n = len(query)
    while i < n:
        ch = query[i]
        if ch == "\\" and i + 1 < n:
            out.append(ch)
            out.append(query[i + 1])
            i += 2
            continue
        out.append(ch.translate(table))
        i += 1
    return "".join(out)


def find_docx_text_matches(
    text: str,
    query: str,
    case_sensitive: bool = False,
    whole_word: bool = False,
    use_regex: bool = False,
    turkish_insensitive: bool = False,
) -> Tuple[List[Tuple[int, int, str]], Optional[str]]:
    """Verilen metinde Aa, \\b, Regex ve Türkçe aksan duyarsız seçenekleriyle eşleşmeleri döndürür."""
    if not query:
        return [], None
    raw_text = str(text or "")
    if turkish_insensitive:
        search_text = fold_turkish_text(raw_text, case_sensitive=case_sensitive)
        eff_query = (
            _fold_regex_query_turkish(query, case_sensitive=case_sensitive)
            if use_regex
            else fold_turkish_text(query, case_sensitive=case_sensitive)
        )
    else:
        search_text = raw_text
        eff_query = query

    pattern = eff_query if use_regex else re.escape(eff_query)
    if whole_word:
        pattern = rf"\b(?:{pattern})\b"
    flags = 0 if case_sensitive else re.IGNORECASE
    try:
        regex = re.compile(pattern, flags)
    except re.error as exc:
        return [], str(exc)

    matches: List[Tuple[int, int, str]] = []
    for m in regex.finditer(search_text):
        if m.start() == m.end():
            continue
        matches.append((m.start(), m.end(), raw_text[m.start():m.end()]))
    return matches, None


def build_match_snippet(text: str, start_off: int, end_off: int, radius: int = 36) -> str:
    """Eşleşme etrafındaki metni tek satırlık okunaklı «eşleşme» bağlam özetine dönüştürür."""
    raw = str(text or "")
    n = len(raw)
    s = max(0, min(int(start_off), n))
    e = max(s, min(int(end_off), n))
    left_s = max(0, s - radius)
    right_e = min(n, e + radius)
    before = re.sub(r"\s+", " ", raw[left_s:s]).lstrip()
    hit = re.sub(r"\s+", " ", raw[s:e]).strip()
    after = re.sub(r"\s+", " ", raw[e:right_e]).rstrip()
    prefix = "…" if left_s > 0 else ""
    suffix = "…" if right_e < n else ""
    return f"{prefix}{before}«{hit}»{after}{suffix}".strip()


def _parse_tk_index(idx_str: str) -> Tuple[int, int]:
    """Tkinter 'satır.sütun' metnini (satır, sütun) tamsayı demetine dönüştürür."""
    ln_s, _, col_s = str(idx_str or "1.0").partition(".")
    try:
        return int(ln_s), int(col_s or 0)
    except ValueError:
        return 1, 0


def _build_line_starts(text: str) -> List[int]:
    """Metindeki her satırın 0-tabanlı başlangıç karakter ofsetini döndürür."""
    starts = [0]
    idx = text.find("\n")
    while idx != -1:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _offset_to_safe_tk_index(
    tb,
    line_starts: List[int],
    lines: List[str],
    offset: int,
    line_dump_cache: dict,
) -> str:
    """Gömülü görsel veya çizgi çerçevesi içeren satırlarda da doğru Tk 'satır.sütun' indeksi üretir."""
    ln_idx = bisect.bisect_right(line_starts, offset) - 1
    ln_no = ln_idx + 1
    text_col = offset - line_starts[ln_idx]
    if ln_no not in line_dump_cache:
        line_len = len(lines[ln_idx]) if ln_idx < len(lines) else 0
        try:
            end_col = int(str(tb.index(f"{ln_no}.end")).split(".")[1])
        except (tk.TclError, ValueError, IndexError):
            end_col = line_len
        if end_col == line_len:
            line_dump_cache[ln_no] = None
        else:
            try:
                exact_map = []
                for kind, val, pos in tb.dump(f"{ln_no}.0", f"{ln_no}.end", text=True):
                    if kind == "text" and val:
                        base_c = _parse_tk_index(pos)[1]
                        for d in range(len(val)):
                            exact_map.append(base_c + d)
                line_dump_cache[ln_no] = exact_map
            except tk.TclError:
                line_dump_cache[ln_no] = None
    exact_map = line_dump_cache.get(ln_no)
    if exact_map is not None:
        if 0 <= text_col < len(exact_map):
            return f"{ln_no}.{exact_map[text_col]}"
        if exact_map:
            return f"{ln_no}.{exact_map[-1] + 1}"
    return f"{ln_no}.{text_col}"


class DocxSearchMixin:
    """DocxViewerDialog için Aa, \\b, Regex, Türkçe aksan, kapsam filtresi ve sonuç çekmecesi sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_docx_search_state(self) -> None:
        """Gelişmiş arama seçenekleri, sonuç çekmecesi ve köprü senkronizasyon durumunu başlatır."""
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.search_turkish_insensitive = False
        self.search_scope_var = ctk.StringVar(value="Tümü")
        self.search_var = ctk.StringVar()
        self._search_matches: List[Tuple[str, str]] = []
        self._search_match_meta: List[Tuple[str, str]] = []
        self._search_idx = -1
        self._last_search_query = ""
        self._search_drawer_visible = False
        self._pending_bridge_line_no = None
        self._syncing_drawer_sel = False

    def _build_docx_search_bar(self, parent_container) -> None:
        """Araç çubuğunun altında Aa, \\b, .*, İ/ı, kapsam seçici ve sonuç çekmecesi düğmeli arama şeridi kurar."""
        self.search_bar = ctk.CTkFrame(parent_container, fg_color="#1f2530", corner_radius=8)
        self.search_bar.pack(fill="x", padx=12, pady=(0, 6))

        self.search_entry = ctk.CTkEntry(
            self.search_bar,
            textvariable=self.search_var,
            placeholder_text="🔎 Belgede ara... (Ctrl+F)",
            width=250,
            height=29,
        )
        self.search_entry.pack(side="left", padx=(10, 6), pady=6)
        self.search_entry.bind(
            "<KeyRelease>",
            lambda e: self._on_search_entry_key_release(
                e, schedule_fn=lambda fn: self._search_debouncer.schedule("docx_search", 160, fn)
            ),
        )
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind("<Escape>", lambda _e: self._on_search_escape())

        self.case_btn = ctk.CTkButton(
            self.search_bar, text="Aa", width=34, height=28, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.toggle_search_option("case_sensitive"),
        )
        self.case_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.case_btn, "Büyük/Küçük Harf Duyarlı", "Yalnızca birebir harf büyüklüğündeki eşleşmeleri bulur.", "Rapor ≠ rapor")

        self.word_btn = ctk.CTkButton(
            self.search_bar, text="\\b", width=34, height=28, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.toggle_search_option("whole_word"),
        )
        self.word_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.word_btn, "Tam Kelime Eşleşmesi", "Yalnızca bağımsız tam kelimeleri eşleştirir.", "'plan' → 'planı' hariç")

        self.regex_btn = ctk.CTkButton(
            self.search_bar, text=".*", width=34, height=28, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.toggle_search_option("use_regex"),
        )
        self.regex_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.regex_btn, "Düzenli İfade (Regex)", "Arama metnini Python düzenli ifadesi (re) olarak yorumlar.", r"\d{4}")

        self.tr_btn = ctk.CTkButton(
            self.search_bar, text="İ/ı", width=36, height=28, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda: self.toggle_search_option("turkish_insensitive"),
        )
        self.tr_btn.pack(side="left", padx=(2, 6), pady=6)
        WidgetTooltip(self.tr_btn, "Türkçe Aksan Duyarsız", "İ/ı, ş/s, ğ/g, ü/u, ö/o ve ç/c farklarını yoksayar.", "'butce' → 'Bütçe'")

        self.search_scope_combo = ctk.CTkComboBox(
            self.search_bar,
            values=list(DOCX_SEARCH_SCOPES),
            variable=self.search_scope_var,
            width=142,
            height=28,
            state="readonly",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=lambda _v: self.perform_search(),
        )
        self.search_scope_combo.pack(side="left", padx=(0, 6), pady=6)
        WidgetTooltip(self.search_scope_combo, "Arama Kapsamı", "Aramayı belgenin tümü, başlıklar, tablolar veya dipnot/yorumlarla sınırlar.")

        self.search_prev_btn = ctk.CTkButton(
            self.search_bar, text="⬆️", width=32, height=28, fg_color="#2d3748", hover_color="#4a5568",
            command=self.find_prev,
        )
        self.search_prev_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.search_prev_btn, "Önceki Eşleşme", "Bir önceki eşleşmeye atlar.", shortcut="Shift+F3 / Shift+Enter")

        self.search_next_btn = ctk.CTkButton(
            self.search_bar, text="⬇️", width=32, height=28, fg_color="#2d3748", hover_color="#4a5568",
            command=self.find_next,
        )
        self.search_next_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.search_next_btn, "Sonraki Eşleşme", "Bir sonraki eşleşmeye atlar.", shortcut="F3 / Enter")

        self.search_count_lbl = ctk.CTkLabel(
            self.search_bar, text="", width=68, font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9",
        )
        self.search_count_lbl.pack(side="left", padx=(6, 4))
        self.search_count_lbl.bind("<Button-1>", lambda _e: self.toggle_search_drawer() if self._search_matches else None)

        self.search_drawer_btn = ctk.CTkButton(
            self.search_bar, text="📋 Sonuçlar", width=98, height=28,
            fg_color="#37474f", hover_color="#455a64", command=self.toggle_search_drawer,
        )
        self.search_drawer_btn.pack(side="right", padx=(4, 10), pady=6)
        WidgetTooltip(self.search_drawer_btn, "Sonuç Çekmecesi", "Eşleşmelerin başlık ve bağlam önizleme listesini açar veya gizler.")

    def _build_search_results_drawer(self, parent_container) -> None:
        """Eşleşme başlıklarını ve bağlam özetlerini gösteren açılır-kapanır alt sonuç çekmecesini kurar."""
        self.search_drawer_frame = ctk.CTkFrame(parent_container, height=168, fg_color="#1b2029", corner_radius=8)
        self.search_drawer_frame.pack_propagate(False)

        hdr = ctk.CTkFrame(self.search_drawer_frame, fg_color="transparent")
        hdr.pack(fill="x", padx=10, pady=(5, 2))
        self.search_drawer_title_lbl = ctk.CTkLabel(
            hdr, text="🔎 Arama Sonuçları (0)", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9", anchor="w",
        )
        self.search_drawer_title_lbl.pack(side="left")
        ctk.CTkButton(
            hdr, text="×", width=24, height=22, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_search_drawer(show=False),
        ).pack(side="right")

        tree_wrap = tk.Frame(self.search_drawer_frame, bg="#1b2029")
        tree_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        yscroll = ttk.Scrollbar(tree_wrap)
        yscroll.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "DocxSearch.Treeview", font=("Segoe UI", 10), rowheight=24,
            background="#1b2029", fieldbackground="#1b2029", foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "DocxSearch.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.search_drawer_tree = ttk.Treeview(
            tree_wrap,
            columns=("no", "section", "context"),
            show="headings",
            style="DocxSearch.Treeview",
            selectmode="browse",
            yscrollcommand=yscroll.set,
        )
        self.search_drawer_tree.heading("no", text="#")
        self.search_drawer_tree.heading("section", text="Başlık / Bölüm")
        self.search_drawer_tree.heading("context", text="Eşleşme Bağlamı")
        self.search_drawer_tree.column("no", width=48, minwidth=40, stretch=False, anchor="center")
        self.search_drawer_tree.column("section", width=230, minwidth=140, stretch=False, anchor="w")
        self.search_drawer_tree.column("context", width=560, minwidth=240, stretch=True, anchor="w")
        self.search_drawer_tree.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.search_drawer_tree.yview)
        self.search_drawer_tree.bind("<<TreeviewSelect>>", self._on_drawer_match_selected)

    def _refresh_search_option_buttons(self) -> None:
        """Arama seçenek düğmelerinin aktif/pasif renklerini mevcut bayraklara göre eşitler."""
        pairs = (
            ("case_btn", "search_case_sensitive"),
            ("word_btn", "search_whole_word"),
            ("regex_btn", "search_use_regex"),
            ("tr_btn", "search_turkish_insensitive"),
        )
        for btn_attr, flag_attr in pairs:
            btn = getattr(self, btn_attr, None)
            if btn is not None:
                active = bool(getattr(self, flag_attr, False))
                btn.configure(fg_color="#1f538d" if active else "#37474f")

    def toggle_search_option(self, opt_name: str) -> None:
        """Belirtilen arama bayrağını (case_sensitive, whole_word, use_regex, turkish_insensitive) değiştirip aramayı yeniler."""
        attr = f"search_{opt_name}"
        if hasattr(self, attr):
            setattr(self, attr, not bool(getattr(self, attr)))
        self._refresh_search_option_buttons()
        self.perform_search()

    def toggle_find_bar(self, show: bool = True, prefill_selection: bool = False):
        """Gelişmiş Arama köprüsü uyumu için arama seçeneklerini senkronlar, kutuya odaklanır ve aramayı çalıştırır."""
        self._refresh_search_option_buttons()
        if prefill_selection and hasattr(self, "doc_text"):
            try:
                sel = self.doc_text.get("sel.first", "sel.last").strip()
                if sel and "\n" not in sel:
                    self.search_var.set(sel)
            except tk.TclError:
                pass
        if show:
            self._focus_search()
        self.perform_search()
        return "break"

    def toggle_search_drawer(self, show: Optional[bool] = None) -> None:
        """Arama sonuç çekmecesini açar veya kapatır."""
        frame = getattr(self, "search_drawer_frame", None)
        if frame is None:
            return
        target = (not self._search_drawer_visible) if show is None else bool(show)
        if target == self._search_drawer_visible:
            return
        self._search_drawer_visible = target
        if target:
            footer = getattr(self, "footer_frame", None)
            if footer is not None:
                frame.pack(fill="x", padx=12, pady=(0, 6), before=footer)
            else:
                frame.pack(fill="x", padx=12, pady=(0, 6))
            self._sync_drawer_selection()
        else:
            frame.pack_forget()
        if getattr(self, "search_drawer_btn", None) is not None:
            self.search_drawer_btn.configure(fg_color="#1f538d" if target else "#37474f")

    def _resolve_heading_index(self, tb) -> Tuple[List[int], List[str]]:
        """Belgedeki başlık işaretlerinin satır numaralarını ve adlarını sıralı döndürür."""
        pairs = []
        entries = getattr(getattr(self, "_rich_renderer", None), "_toc_entries", None) or []
        for label, _lvl, mark_name in entries:
            if not str(mark_name).startswith("toc_h_"):
                continue
            try:
                ln_no = _parse_tk_index(tb.index(mark_name))[0]
                pairs.append((ln_no, str(label or "").strip()))
            except tk.TclError:
                continue
        pairs.sort(key=lambda item: item[0])
        return [p[0] for p in pairs], [p[1] for p in pairs]

    def _get_scope_ranges(self, tb, scope_name: str) -> Optional[List[Tuple[Tuple[int, int], Tuple[int, int]]]]:
        """Seçili kapsam filtresine karşılık gelen Tk (başlangıç, bitiş) satır-sütun aralıklarını döndürür."""
        tag_name = _SCOPE_TAG_MAP.get(scope_name)
        if not tag_name:
            return None
        try:
            raw = tb.tag_ranges(tag_name)
        except tk.TclError:
            return []
        ranges = []
        for idx in range(0, len(raw) - 1, 2):
            ranges.append((_parse_tk_index(raw[idx]), _parse_tk_index(raw[idx + 1])))
        ranges.sort(key=lambda item: item[0])
        return ranges

    @staticmethod
    def _is_match_in_scope(
        s_pair: Tuple[int, int],
        e_pair: Tuple[int, int],
        scope_ranges: List[Tuple[Tuple[int, int], Tuple[int, int]]],
        scope_starts: List[Tuple[int, int]],
    ) -> bool:
        """Eşleşme aralığının aktif kapsam etiketlerinden biri içinde kalıp kalmadığını kontrol eder."""
        if not scope_ranges:
            return False
        idx = bisect.bisect_right(scope_starts, s_pair) - 1
        if idx < 0:
            return False
        r_start, r_end = scope_ranges[idx]
        return s_pair >= r_start and e_pair <= r_end

    def perform_search(self) -> None:
        """Belgede aktif seçenekler ve kapsam filtresiyle arama yapıp vurguları ve sonuç çekmecesini günceller."""
        if getattr(self, "_search_debouncer", None) is not None:
            self._search_debouncer.cancel("docx_search")
        txt = self._get_viewer_text()
        if txt is None:
            return
        tb = getattr(txt, "_textbox", txt)
        tb.tag_remove("search_match", "1.0", "end")
        tb.tag_remove("search_active", "1.0", "end")

        q = self.search_var.get() if hasattr(self, "search_var") else ""
        self._last_search_query = q
        self._refresh_search_option_buttons()

        if not q.strip():
            self._search_matches = []
            self._search_match_meta = []
            self._search_idx = -1
            if getattr(self, "_rich_renderer", None) is not None and hasattr(self._rich_renderer, "highlight_grid_search"):
                self._rich_renderer.highlight_grid_search("")
            if hasattr(self, "search_count_lbl"):
                self.search_count_lbl.configure(text="", text_color="#90caf9")
            self._refresh_search_drawer()
            return

        raw_text = tb.get("1.0", "end-1c")
        raw_matches, err = find_docx_text_matches(
            raw_text,
            q,
            case_sensitive=bool(getattr(self, "search_case_sensitive", False)),
            whole_word=bool(getattr(self, "search_whole_word", False)),
            use_regex=bool(getattr(self, "search_use_regex", False)),
            turkish_insensitive=bool(getattr(self, "search_turkish_insensitive", False)),
        )
        if err:
            self._search_matches = []
            self._search_match_meta = []
            self._search_idx = -1
            if hasattr(self, "search_count_lbl"):
                self.search_count_lbl.configure(text="⚠️ Regex", text_color="#f87171")
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ Geçersiz Regex deseni: {err}")
            self._refresh_search_drawer()
            return

        scope_name = self.search_scope_var.get() if hasattr(self, "search_scope_var") else "Tümü"
        scope_ranges = self._get_scope_ranges(tb, scope_name)
        scope_starts = [r[0] for r in scope_ranges] if scope_ranges is not None else []
        h_lines, h_labels = self._resolve_heading_index(tb)

        lines = raw_text.split("\n")
        line_starts = _build_line_starts(raw_text)
        line_dump_cache: dict = {}

        tk_matches: List[Tuple[str, str]] = []
        meta_list: List[Tuple[str, str]] = []
        for s_off, e_off, _hit in raw_matches:
            s_idx = _offset_to_safe_tk_index(tb, line_starts, lines, s_off, line_dump_cache)
            e_idx = _offset_to_safe_tk_index(tb, line_starts, lines, e_off, line_dump_cache)
            s_pair = _parse_tk_index(s_idx)
            e_pair = _parse_tk_index(e_idx)
            if scope_ranges is not None and not self._is_match_in_scope(s_pair, e_pair, scope_ranges, scope_starts):
                continue
            tb.tag_add("search_match", s_idx, e_idx)
            tk_matches.append((s_idx, e_idx))

            h_pos = bisect.bisect_right(h_lines, s_pair[0]) - 1
            sec_title = h_labels[h_pos] if h_pos >= 0 else ("Belge Girişi" if scope_name == "Tümü" else scope_name)
            snippet = build_match_snippet(raw_text, s_off, e_off)
            meta_list.append((sec_title, snippet))

        if getattr(self, "_rich_renderer", None) is not None:
            self._rich_renderer._raise_search_tags()
            if hasattr(self._rich_renderer, "highlight_grid_search"):
                self._rich_renderer.highlight_grid_search(
                    q,
                    case_sensitive=bool(getattr(self, "search_case_sensitive", False)),
                    whole_word=bool(getattr(self, "search_whole_word", False)),
                    use_regex=bool(getattr(self, "search_use_regex", False)),
                    turkish_insensitive=bool(getattr(self, "search_turkish_insensitive", False)),
                )

        self._search_matches = tk_matches
        self._search_match_meta = meta_list
        self._search_idx = 0 if tk_matches else -1
        if hasattr(self, "search_count_lbl"):
            if tk_matches:
                self.search_count_lbl.configure(text=f"1/{len(tk_matches)}", text_color="#90caf9")
            else:
                self.search_count_lbl.configure(text="0/0", text_color="#fbbf24")
        self._refresh_search_drawer()
        if tk_matches:
            self._highlight_current_match()

    def _highlight_current_match(self, sync_drawer: bool = True) -> None:
        """Aktif eşleşmeyi vurgular, metni konumlandırır ve isteğe bağlı olarak sonuç çekmecesindeki satırı seçer."""
        super()._highlight_current_match()
        if sync_drawer:
            self._sync_drawer_selection()

    def _refresh_search_drawer(self) -> None:
        """Sonuç çekmecesindeki ağaç listesini güncel eşleşme başlık ve bağlam özetleriyle doldurur."""
        tree = getattr(self, "search_drawer_tree", None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        total = len(self._search_matches)
        if getattr(self, "search_drawer_title_lbl", None) is not None:
            shown = min(total, _MAX_DRAWER_ROWS)
            extra = f" (ilk {shown} gösteriliyor)" if total > _MAX_DRAWER_ROWS else ""
            self.search_drawer_title_lbl.configure(text=f"🔎 Arama Sonuçları ({total}){extra}")
        for idx, (sec_title, snippet) in enumerate(self._search_match_meta[:_MAX_DRAWER_ROWS]):
            tree.insert("", "end", iid=f"m_{idx}", values=(str(idx + 1), sec_title, snippet))
        if getattr(self, "_search_drawer_visible", False):
            self._sync_drawer_selection()

    def _sync_drawer_selection(self) -> None:
        """Sonuç çekmecesi görünürken aktif eşleşme satırını yalnızca gerektiğinde vurgular."""
        if not getattr(self, "_search_drawer_visible", False):
            return
        tree = getattr(self, "search_drawer_tree", None)
        if tree is None or not (0 <= self._search_idx < min(len(self._search_matches), _MAX_DRAWER_ROWS)):
            return
        iid = f"m_{self._search_idx}"
        if not tree.exists(iid):
            return
        try:
            if tree.selection() != (iid,):
                self._syncing_drawer_sel = True
                tree.selection_set(iid)
            tree.see(iid)
        finally:
            self._syncing_drawer_sel = False

    def _on_drawer_match_selected(self, _event=None) -> None:
        """Sonuç çekmecesinden seçilen eşleşmeye belgede doğrudan atlar."""
        if getattr(self, "_syncing_drawer_sel", False):
            return
        tree = getattr(self, "search_drawer_tree", None)
        if tree is None:
            return
        sel = tree.selection()
        if not sel:
            return
        iid = str(sel[0])
        if not iid.startswith("m_"):
            return
        try:
            idx = int(iid[2:])
        except ValueError:
            return
        if idx == self._search_idx:
            return
        if 0 <= idx < len(self._search_matches):
            self._search_idx = idx
            self._highlight_current_match(sync_drawer=False)

    def _on_search_escape(self):
        """Esc ile önce odak modunu veya aktif arama/çekmeceyi temizler, zaten temizse pencereyi kapatır."""
        if getattr(self, "_focus_mode", False) and hasattr(self, "toggle_focus_mode"):
            self.toggle_focus_mode(False)
            return "break"
        if self.search_var.get().strip():
            self.search_var.set("")
            self.toggle_search_drawer(show=False)
            self.perform_search()
            return "break"
        if getattr(self, "_search_drawer_visible", False):
            self.toggle_search_drawer(show=False)
        for child in reversed(self.winfo_children()):
            if isinstance(child, tk.Toplevel) and child.winfo_exists():
                child.destroy()
                return "break"
        self.destroy()
        return "break"            
