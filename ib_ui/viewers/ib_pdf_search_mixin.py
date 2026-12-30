"""PDF okuyucu (PdfViewerDialog) için gelişmiş arama, koordinatlı vurgu ve sonuç çekmecesi Mixin'i."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Sequence, Tuple
import customtkinter as ctk

from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import WidgetTooltip
from ib_ui.viewers.ib_docx_search_mixin import build_match_snippet, find_docx_text_matches
from ib_ui.viewers.ib_viewer_common import _NON_EDIT_SEARCH_KEYSYMS

PdfWordTuple = Tuple[float, float, float, float, str, int, int, int]
PdfRectTuple = Tuple[float, float, float, float]
PdfWordSpan = Tuple[int, int, PdfRectTuple]

_MAX_DRAWER_ROWS = 500


def build_page_word_index(words: Sequence[PdfWordTuple]) -> Tuple[str, List[PdfWordSpan]]:
    """PDF kelime kutularını okuma sırasına göre tek metne ve (char_start, char_end, rect) dizinine çevirir."""
    if not words:
        return "", []
    ordered = sorted(words, key=lambda item: (int(item[5]), int(item[6]), int(item[7])))
    parts: List[str] = []
    spans: List[PdfWordSpan] = []
    cursor = 0
    prev_line_key: Optional[Tuple[int, int]] = None

    for w in ordered:
        token = str(w[4] or "")
        if not token:
            continue
        line_key = (int(w[5]), int(w[6]))
        if prev_line_key is not None:
            sep = "\n" if line_key != prev_line_key else " "
            parts.append(sep)
            cursor += 1
        start = cursor
        parts.append(token)
        cursor += len(token)
        spans.append((start, cursor, (float(w[0]), float(w[1]), float(w[2]), float(w[3]))))
        prev_line_key = line_key

    return "".join(parts), spans


def _interpolate_word_rect(
    rect: PdfRectTuple, word_len: int, local_s: int, local_e: int
) -> PdfRectTuple:
    """Kısmi kelime eşleşmesinde karakter oranına göre kesin alt dikdörtgen koordinatı üretir."""
    x0, y0, x1, y1 = rect
    if word_len <= 0 or (local_s <= 0 and local_e >= word_len):
        return rect
    ratio_s = max(0.0, min(1.0, float(local_s) / float(word_len)))
    ratio_e = max(ratio_s, min(1.0, float(local_e) / float(word_len)))
    width = x1 - x0
    return (x0 + width * ratio_s, y0, x0 + width * ratio_e, y1)


def search_pdf_page_words(
    words: Sequence[PdfWordTuple],
    query: str,
    case_sensitive: bool = False,
    whole_word: bool = False,
    use_regex: bool = False,
    turkish_insensitive: bool = False,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Tek sayfanın kelime kutularında Aa, \\b, Regex ve Türkçe duyarsız arama yapıp koordinatlı eşleşmeleri döndürür."""
    page_text, spans = build_page_word_index(words)
    if not page_text or not query:
        return [], None

    raw_matches, err = find_docx_text_matches(
        page_text,
        query,
        case_sensitive=case_sensitive,
        whole_word=whole_word,
        use_regex=use_regex,
        turkish_insensitive=turkish_insensitive,
    )
    if err:
        return [], err

    results: List[Dict[str, Any]] = []
    for m_start, m_end, matched_text in raw_matches:
        rects: List[PdfRectTuple] = []
        for sp_s, sp_e, rect in spans:
            if sp_e <= m_start:
                continue
            if sp_s >= m_end:
                break
            ov_s = max(0, m_start - sp_s)
            ov_e = min(sp_e - sp_s, m_end - sp_s)
            rects.append(_interpolate_word_rect(rect, sp_e - sp_s, ov_s, ov_e))
        if not rects:
            continue
        results.append({
            "rects": rects,
            "text": matched_text,
            "snippet": build_match_snippet(page_text, m_start, m_end),
            "start": m_start,
            "end": m_end,
        })
    return results, None


def search_pdf_document(
    engine,
    query: str,
    case_sensitive: bool = False,
    whole_word: bool = False,
    use_regex: bool = False,
    turkish_insensitive: bool = False,
    max_matches: int = 2000,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Tüm PDF sayfalarında koordinatlı arama yapıp sayfa indeksli eşleşme listesi döndürür."""
    if engine is None or not str(query or "").strip():
        return [], None
    all_matches: List[Dict[str, Any]] = []
    limit = max(1, int(max_matches))
    for p_idx in range(int(engine.page_count or 0)):
        words = engine.get_page_words(p_idx)
        page_hits, err = search_pdf_page_words(
            words,
            query,
            case_sensitive=case_sensitive,
            whole_word=whole_word,
            use_regex=use_regex,
            turkish_insensitive=turkish_insensitive,
        )
        if err:
            return [], err
        for hit in page_hits:
            hit["page_index"] = p_idx
            all_matches.append(hit)
            if len(all_matches) >= limit:
                return all_matches, None
    return all_matches, None


class PdfSearchMixin:
    """PdfViewerDialog için gelişmiş arama, sarı/turuncu koordinatlı vurgu ve sonuç çekmecesi desteği."""

    def _init_pdf_search_state(self) -> None:
        """Arama seçenekleri ve sonuç çekmecesi alanlarını başlatır."""
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.search_turkish_insensitive = False
        self.search_var = ctk.StringVar()
        self._search_matches: List[Dict[str, Any]] = []
        self._search_idx = -1
        self._last_search_query = ""
        self._search_drawer_visible = False
        self._syncing_drawer_sel = False

    def _build_pdf_search_bar(self, parent_container) -> None:
        """Araç çubuğu altında Aa, \\b, .*, İ/ı, ileri/geri ve sonuç çekmecesi düğmeli arama şeridini kurar."""
        self.search_bar = ctk.CTkFrame(parent_container, fg_color="#1f2530", corner_radius=8)
        self.search_bar.pack(fill="x", padx=12, pady=(0, 6))

        self.search_entry = ctk.CTkEntry(
            self.search_bar,
            textvariable=self.search_var,
            placeholder_text="🔎 PDF'te ara... (Ctrl+F)",
            width=250,
            height=29,
        )
        self.search_entry.pack(side="left", padx=(10, 6), pady=6)
        self.search_entry.bind("<KeyRelease>", self._on_search_entry_key_release)
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind("<Escape>", self._on_escape_pressed)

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

        self.nav_back_btn = ctk.CTkButton(
            self.search_bar, text="↩", width=30, height=28, fg_color="#2d3748", hover_color="#4a5568",
            state="disabled", command=self.navigate_back,
        )
        self.nav_back_btn.pack(side="left", padx=(6, 2), pady=6)
        WidgetTooltip(self.nav_back_btn, "Geçmişte Geri", "Bağlantıyla atlamadan önceki sayfaya döner.", shortcut="Alt+←")

        self.nav_fwd_btn = ctk.CTkButton(
            self.search_bar, text="↪", width=30, height=28, fg_color="#2d3748", hover_color="#4a5568",
            state="disabled", command=self.navigate_forward,
        )
        self.nav_fwd_btn.pack(side="left", padx=2, pady=6)
        WidgetTooltip(self.nav_fwd_btn, "Geçmişte İleri", "Geri dönülen bağlantıya tekrar ilerler.", shortcut="Alt+→")

        self.search_drawer_btn = ctk.CTkButton(
            self.search_bar, text="📋 Sonuçlar", width=98, height=28,
            fg_color="#37474f", hover_color="#455a64", command=self.toggle_search_drawer,
        )
        self.search_drawer_btn.pack(side="right", padx=(4, 10), pady=6)
        WidgetTooltip(self.search_drawer_btn, "Sonuç Çekmecesi", "Tüm eşleşmelerin sayfa ve bağlam önizleme listesini açar/kapatır.")

    def _build_pdf_search_drawer(self, parent_container) -> None:
        """Eşleşmelerin sayfa numarası ve bağlamını gösteren açılır-kapanır alt sonuç çekmecesini kurar."""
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
            "PdfSearch.Treeview", font=("Segoe UI", 10), rowheight=24,
            background="#1b2029", fieldbackground="#1b2029", foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfSearch.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self.search_drawer_tree = ttk.Treeview(
            tree_wrap,
            columns=("no", "page", "context"),
            show="headings",
            style="PdfSearch.Treeview",
            selectmode="browse",
            yscrollcommand=yscroll.set,
        )
        self.search_drawer_tree.heading("no", text="#")
        self.search_drawer_tree.heading("page", text="Sayfa")
        self.search_drawer_tree.heading("context", text="Eşleşme Bağlamı")
        self.search_drawer_tree.column("no", width=48, minwidth=40, stretch=False, anchor="center")
        self.search_drawer_tree.column("page", width=84, minwidth=64, stretch=False, anchor="center")
        self.search_drawer_tree.column("context", width=620, minwidth=240, stretch=True, anchor="w")
        self.search_drawer_tree.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.search_drawer_tree.yview)
        self.search_drawer_tree.bind("<<TreeviewSelect>>", self._on_pdf_drawer_match_selected)

    def _bind_pdf_search_events(self) -> None:
        """Ctrl+F, F3 ve Shift+F3 arama kısayollarını ShortcutGuard ile bağlar."""
        mgr = self._get_menu_manager()
        mgr.bind_guarded(self, ("<Control-f>", "<Control-F>"), "pdf.edit.find", lambda _e: self.toggle_find_bar(show=True, prefill_selection=True))
        mgr.bind_guarded(self, "<F3>", "pdf.edit.find_next", lambda _e: (self.find_next(), "break")[1])
        mgr.bind_guarded(self, "<Shift-F3>", "pdf.edit.find_prev", lambda _e: (self.find_prev(), "break")[1])

    def _rebuild_page_layout(self, *args, **kwargs) -> None:
        """Sayfa düzenini yeniledikten sonra arama vurgularını tekrar üst katmanda çizer."""
        super()._rebuild_page_layout(*args, **kwargs)
        self._redraw_search_highlights()

    def _render_visible_pages(self) -> None:
        """Görünür sayfaları çizdikten sonra arama vurgularını üst katmanda tutar."""
        super()._render_visible_pages()
        self._redraw_search_highlights()

    def _on_search_entry_key_release(self, event) -> None:
        """Düzenleyici tuşlar dışında yazma durakladığında (160 ms) aramayı tetikler."""
        keysym = str(getattr(event, "keysym", "") or "")
        if keysym in _NON_EDIT_SEARCH_KEYSYMS:
            return
        if self.search_var.get() == self._last_search_query:
            return
        self._debouncer.schedule("pdf_search", 160, self.perform_search)

    def _refresh_search_option_buttons(self) -> None:
        """Aa, \\b, .* ve İ/ı düğmelerinin aktif/pasif renklerini mevcut bayraklara göre günceller."""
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
        """Arama bayraklarından birini değiştirip belge aramasını hemen yeniler."""
        attr = f"search_{opt_name}"
        if hasattr(self, attr):
            setattr(self, attr, not bool(getattr(self, attr)))
        self._refresh_search_option_buttons()
        self.perform_search()

    def toggle_find_bar(self, show: bool = True, prefill_selection: bool = False) -> str:
        """Arama kutusuna odaklanır; istenirse seçili metni arama kutusuna doldurup aramayı başlatır."""
        self._refresh_search_option_buttons()
        if prefill_selection:
            sel = str(getattr(self, "_selected_pdf_text", "") or "").strip()
            if sel and "\n" not in sel:
                self.search_var.set(sel)
        if show and getattr(self, "search_entry", None) is not None:
            try:
                self.search_entry.focus_set()
                self.search_entry.select_range(0, "end")
            except tk.TclError:
                pass
        if self.search_var.get().strip():
            self.perform_search()
        return "break"

    def toggle_search_drawer(self, show: Optional[bool] = None) -> None:
        """Alt arama sonuç çekmecesini açar veya kapatır."""
        frame = getattr(self, "search_drawer_frame", None)
        if frame is None:
            return
        target = (not self._search_drawer_visible) if show is None else bool(show)
        if target == self._search_drawer_visible:
            return
        self._search_drawer_visible = target
        if target:
            status_bar = getattr(self, "_status_bar", None)
            if status_bar is not None:
                frame.pack(fill="x", padx=12, pady=(0, 6), before=status_bar)
            else:
                frame.pack(fill="x", padx=12, pady=(0, 6))
            self._sync_pdf_drawer_selection()
        else:
            frame.pack_forget()
        if getattr(self, "search_drawer_btn", None) is not None:
            self.search_drawer_btn.configure(fg_color="#1f538d" if target else "#37474f")

    def clear_pdf_search(self) -> None:
        """Arama kutusunu, koordinatlı vurguları ve sonuç çekmecesini temizler."""
        if getattr(self, "_debouncer", None) is not None:
            self._debouncer.cancel("pdf_search")
        self.search_var.set("")
        self._last_search_query = ""
        self._search_matches = []
        self._search_idx = -1
        if getattr(self, "search_count_lbl", None) is not None:
            self.search_count_lbl.configure(text="", text_color="#90caf9")
        self._refresh_pdf_search_drawer()
        self.toggle_search_drawer(show=False)
        self._redraw_search_highlights()

    def perform_search(self) -> None:
        """Tüm PDF sayfalarında aktif seçeneklerle arama yapıp vurguları ve çekmeceyi günceller."""
        if getattr(self, "_debouncer", None) is not None:
            self._debouncer.cancel("pdf_search")
        q = self.search_var.get() if hasattr(self, "search_var") else ""
        self._last_search_query = q
        self._refresh_search_option_buttons()

        if not q.strip():
            self._search_matches = []
            self._search_idx = -1
            if getattr(self, "search_count_lbl", None) is not None:
                self.search_count_lbl.configure(text="", text_color="#90caf9")
            self._refresh_pdf_search_drawer()
            self._redraw_search_highlights()
            return

        matches, err = search_pdf_document(
            self._engine,
            q,
            case_sensitive=bool(self.search_case_sensitive),
            whole_word=bool(self.search_whole_word),
            use_regex=bool(self.search_use_regex),
            turkish_insensitive=bool(self.search_turkish_insensitive),
        )
        if err:
            self._search_matches = []
            self._search_idx = -1
            if getattr(self, "search_count_lbl", None) is not None:
                self.search_count_lbl.configure(text="⚠️ Regex", text_color="#f87171")
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ Geçersiz Regex deseni: {err}")
            self._refresh_pdf_search_drawer()
            self._redraw_search_highlights()
            return

        self._search_matches = matches
        self._search_idx = 0 if matches else -1
        if getattr(self, "search_count_lbl", None) is not None:
            if matches:
                self.search_count_lbl.configure(text=f"1/{len(matches)}", text_color="#90caf9")
            else:
                self.search_count_lbl.configure(text="0/0", text_color="#fbbf24")
        self._refresh_pdf_search_drawer()
        if matches:
            self._jump_to_search_match(0, sync_drawer=True)
        else:
            self._redraw_search_highlights()

    def find_next(self) -> None:
        """Sonraki arama eşleşmesine döngüsel olarak atlar."""
        if self.search_var.get() != self._last_search_query:
            self.perform_search()
            return
        if not self._search_matches:
            return
        self._jump_to_search_match((self._search_idx + 1) % len(self._search_matches))

    def find_prev(self) -> None:
        """Önceki arama eşleşmesine döngüsel olarak atlar."""
        if self.search_var.get() != self._last_search_query:
            self.perform_search()
            return
        if not self._search_matches:
            return
        self._jump_to_search_match((self._search_idx - 1) % len(self._search_matches))

    def _jump_to_search_match(self, idx: int, sync_drawer: bool = True) -> None:
        """Belirtilen indeksteki eşleşmenin sayfasına ve dikey koordinatına atlar."""
        if not (0 <= idx < len(self._search_matches)):
            return
        self._search_idx = idx
        hit = self._search_matches[idx]
        p_idx = int(hit["page_index"])
        rects = hit.get("rects") or []
        y_pt = float(rects[0][1]) if rects else 0.0
        if getattr(self, "search_count_lbl", None) is not None:
            self.search_count_lbl.configure(text=f"{idx + 1}/{len(self._search_matches)}", text_color="#90caf9")
        self._scroll_canvas_to_page_y(p_idx, y_pt)
        self._redraw_search_highlights()
        if sync_drawer:
            self._sync_pdf_drawer_selection()

    def _scroll_canvas_to_page_y(self, page_index: int, y_pt: float) -> None:
        """Tuvali belirtilen sayfanın PDF punto Y koordinatına kaydırır."""
        target = max(0, min(max(0, self._page_count - 1), int(page_index)))
        if self._layout_mode != "continuous":
            self.go_to_page(target + 1)
            return
        slot = next((s for s in self._page_slots if s[0] == target), None)
        if slot is None or self._engine is None:
            self.go_to_page(target + 1)
            return
        p_idx, _sx, sy, _pw, _ph = slot
        try:
            _px0, py0, _px1, _py1 = self._engine.page_rect_to_pixels(
                p_idx, (0.0, y_pt, 1.0, y_pt + 1.0), zoom=self._zoom_percent / 100.0, rotation=self._effective_rotation(p_idx)
            )
            sr = self.pdf_canvas.cget("scrollregion")
            reg_h = float(sr.split()[3]) if sr else 1.0
            _vw, vh = self._viewport_size()
            target_canvas_y = max(0.0, float(sy) + float(py0) - float(vh) * 0.25)
            self._current_page = target
            self.pdf_canvas.yview_moveto(max(0.0, min(1.0, target_canvas_y / max(1.0, reg_h))))
            self._render_visible_pages()
        except Exception:
            self.go_to_page(target + 1)

    def _redraw_search_highlights(self) -> None:
        """Görünür sayfalarda tüm eşleşmeleri sarı, aktif eşleşmeyi turuncu kutuyla vurgular."""
        canvas = getattr(self, "pdf_canvas", None)
        if canvas is None:
            return
        try:
            canvas.delete("pdf_search")
            canvas.delete("pdf_search_active")
        except tk.TclError:
            return
        if not self._search_matches or self._engine is None:
            return
        slot_map = {s[0]: s for s in getattr(self, "_page_slots", [])}
        zoom_f = self._zoom_percent / 100.0
        for idx, hit in enumerate(self._search_matches):
            p_idx = int(hit["page_index"])
            slot = slot_map.get(p_idx)
            if slot is None:
                continue
            _pi, sx, sy, _pw, _ph = slot
            rot = self._effective_rotation(p_idx)
            is_active = idx == self._search_idx
            for rect_pt in hit.get("rects") or ():
                try:
                    px0, py0, px1, py1 = self._engine.page_rect_to_pixels(p_idx, rect_pt, zoom=zoom_f, rotation=rot)
                    if is_active:
                        canvas.create_rectangle(
                            sx + min(px0, px1), sy + min(py0, py1), sx + max(px0, px1), sy + max(py0, py1),
                            fill="#fb923c", stipple="gray50", outline="#ea580c", width=2, tags=("pdf_search_active",),
                        )
                    else:
                        canvas.create_rectangle(
                            sx + min(px0, px1), sy + min(py0, py1), sx + max(px0, px1), sy + max(py0, py1),
                            fill="#facc15", stipple="gray25", outline="#eab308", width=1, tags=("pdf_search",),
                        )
                except Exception:
                    continue
        try:
            canvas.tag_raise("pdf_search")
            canvas.tag_raise("pdf_search_active")
            canvas.tag_raise("pdf_sel")
            canvas.tag_raise("pdf_snap")
        except tk.TclError:
            pass

    def _refresh_pdf_search_drawer(self) -> None:
        """Sonuç çekmecesi listesini güncel arama sonuçlarıyla doldurur."""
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
        for idx, hit in enumerate(self._search_matches[:_MAX_DRAWER_ROWS]):
            page_txt = f"Sayfa {int(hit['page_index']) + 1}"
            tree.insert("", "end", iid=f"p_{idx}", values=(str(idx + 1), page_txt, str(hit.get("snippet") or "")))
        if self._search_drawer_visible:
            self._sync_pdf_drawer_selection()

    def _sync_pdf_drawer_selection(self) -> None:
        """Sonuç çekmecesi açıkken aktif eşleşmenin satırını seçili ve görünür yapar."""
        if not self._search_drawer_visible:
            return
        tree = getattr(self, "search_drawer_tree", None)
        if tree is None or not (0 <= self._search_idx < min(len(self._search_matches), _MAX_DRAWER_ROWS)):
            return
        iid = f"p_{self._search_idx}"
        if not tree.exists(iid):
            return
        try:
            if tree.selection() != (iid,):
                self._syncing_drawer_sel = True
                tree.selection_set(iid)
            tree.see(iid)
        finally:
            self._syncing_drawer_sel = False

    def _on_pdf_drawer_match_selected(self, _event=None) -> None:
        """Sonuç çekmecesinden seçilen eşleşmeye belgede doğrudan atlar."""
        if self._syncing_drawer_sel:
            return
        tree = getattr(self, "search_drawer_tree", None)
        if tree is None:
            return
        sel = tree.selection()
        if not sel:
            return
        iid = str(sel[0])
        if not iid.startswith("p_"):
            return
        try:
            idx = int(iid[2:])
        except ValueError:
            return
        if idx != self._search_idx and 0 <= idx < len(self._search_matches):
            self._jump_to_search_match(idx, sync_drawer=False)
