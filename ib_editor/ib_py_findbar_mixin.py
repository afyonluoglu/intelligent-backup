"""Python Editör için VS Code tarzı birleşik, açılır-kapanır Bul ve Değiştir (Ctrl+F / Ctrl+H) şeridi Mixin'i."""

import tkinter as tk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_ui.explorer.ib_window_utils import attach_tooltip


class PyEditorFindBarMixin:
    """Python editörü için başlangıçta gizli, seçili kelimeyi otomatik dolduran birleşik Bul/Değiştir şeridini sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _build_replace_bar(self):
        """Başlangıçta gizli, Ctrl+F / Ctrl+H ile açılan birleşik Bul ve Değiştir şeridini oluşturur."""
        self.find_bar_visible = False
        self.replace_bar_visible = False
        self.search_var = ctk.StringVar()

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
            self._find_row, textvariable=self.search_var, width=230, height=26,
            font=ctk.CTkFont(size=12),
        )
        self.search_entry.pack(side="left", padx=(0, 6), pady=4)
        self.search_entry.bind("<Return>", lambda _e: (self.find_next(), "break")[1])
        self.search_entry.bind("<Shift-Return>", lambda _e: (self.find_prev(), "break")[1])
        self.search_entry.bind("<KeyRelease>", self._on_search_entry_key_release)
        self.search_entry.bind("<Escape>", lambda _e: (self.toggle_find_bar(show=False), "break")[1])

        self.case_btn = ctk.CTkButton(
            self._find_row, text="Aa", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("case_sensitive"),
        )
        self.case_btn.pack(side="left", padx=2)
        attach_tooltip(self.case_btn, "Büyük/Küçük Harf Duyarlı", "Yalnızca birebir aynı harf büyüklüğündeki eşleşmeleri bulur.", "Foo ≠ foo")

        self.word_btn = ctk.CTkButton(
            self._find_row, text="\\b", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("whole_word"),
        )
        self.word_btn.pack(side="left", padx=2)
        attach_tooltip(self.word_btn, "Tam Kelime Eşleşmesi", "Yalnızca bağımsız tam kelimeleri eşleştirir.", "'run' → 'runner' hariç")

        self.regex_btn = ctk.CTkButton(
            self._find_row, text=".*", width=32, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("use_regex"),
        )
        self.regex_btn.pack(side="left", padx=(2, 6))
        attach_tooltip(self.regex_btn, "Düzenli İfade (Regex)", "Arama ifadesini Python düzenli ifadesi (re) olarak yorumlar.", "def\\s+test_\\w+")

        prev_btn = ctk.CTkButton(
            self._find_row, text="▲", width=28, height=26, fg_color="#37474f", hover_color="#455a64",
            command=self.find_prev,
        )
        prev_btn.pack(side="left", padx=2)
        attach_tooltip(prev_btn, "Önceki Eşleşme", "Metindeki bir önceki arama eşleşmesine atlar.", "", "Shift+F3")

        next_btn = ctk.CTkButton(
            self._find_row, text="▼", width=28, height=26, fg_color="#37474f", hover_color="#455a64",
            command=self.find_next,
        )
        next_btn.pack(side="left", padx=2)
        attach_tooltip(next_btn, "Sonraki Eşleşme", "Metindeki bir sonraki arama eşleşmesine atlar.", "", "F3")

        self.search_count_lbl = ctk.CTkLabel(
            self._find_row, text="", width=64, font=ctk.CTkFont(size=11, weight="bold"), text_color="#b0bec5",
        )
        self.search_count_lbl.pack(side="left", padx=(6, 4))

        close_find_btn = ctk.CTkButton(
            self._find_row, text="×", width=26, height=24, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_find_bar(show=False),
        )
        close_find_btn.pack(side="right", padx=(4, 6))
        attach_tooltip(close_find_btn, "Arama Şeridini Kapat", "Arama/değiştirme şeridini gizler ve odağı koda döndürür.", "", "Esc")

        # 2. alt satır: Değiştir (yalnızca Ctrl+H veya ▸ ile açılır)
        self.replace_bar = ctk.CTkFrame(self.find_bar, fg_color="transparent")
        ctk.CTkLabel(
            self.replace_bar, text="🔁", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9",
        ).pack(side="left", padx=(34, 4), pady=4)

        self.replace_entry = ctk.CTkEntry(
            self.replace_bar, textvariable=self.replace_var, placeholder_text="Yeni metin...",
            width=230, height=26, font=ctk.CTkFont(size=12),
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
        """Editörde seçili metni veya imlecin üzerinde bulunduğu kelimeyi arama kutusuna otomatik doldurur."""
        try:
            focused = self.focus_get()
        except (tk.TclError, KeyError):
            focused = None
        if focused is not None and focused in (self.search_entry, getattr(self.search_entry, "_entry", None)):
            return False
        try:
            sel = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel = ""
        if sel and ("\n" not in sel) and len(sel) <= 120:
            self.search_var.set(sel)
            return True
        try:
            ins_idx = self.code_text.index("insert")
            line_no, col_str = ins_idx.split(".")
            line_text = self.code_text.get(f"{line_no}.0", f"{line_no}.end")
            col_idx = int(col_str)
        except (tk.TclError, ValueError):
            return False

        def _is_word_ch(ch):
            return ch.isalnum() or ch == "_"

        center = None
        if 0 <= col_idx < len(line_text) and _is_word_ch(line_text[col_idx]):
            center = col_idx
        elif 0 < col_idx <= len(line_text) and _is_word_ch(line_text[col_idx - 1]):
            center = col_idx - 1
        if center is None:
            return False
        start = center
        while start > 0 and _is_word_ch(line_text[start - 1]):
            start -= 1
        end = center + 1
        while end < len(line_text) and _is_word_ch(line_text[end]):
            end += 1
        word = line_text[start:end]
        if word and len(word) <= 120:
            self.search_var.set(word)
            return True
        return False

    def toggle_find_bar(self, show=None, prefill_selection=True):
        """Birleşik Bul şeridini açar veya kapatır; açılırken seçili kelimeyi otomatik doldurabilir."""
        target = (not self.find_bar_visible) if show is None else bool(show)
        if target:
            if not self.find_bar_visible:
                self.find_bar_visible = True
                self.find_bar.pack(fill="x", padx=10, pady=(0, 4), before=self.main_paned)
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
                if hasattr(self, "_replace_expand_btn"):
                    self._replace_expand_btn.configure(text="▸")
            self.find_bar.pack_forget()
            txt_w = self._get_viewer_text()
            if txt_w is not None:
                try:
                    txt_w.tag_remove("search_match", "1.0", "end")
                    txt_w.tag_remove("search_current", "1.0", "end")
                    txt_w.tag_remove("search_active", "1.0", "end")
                    txt_w.focus_set()
                except tk.TclError:
                    pass
        self._sync_toolbar_toggle_states()
        return "break"

    def _focus_search(self):
        """Ctrl+F ile birleşik Bul şeridini açıp (varsa seçili kelimeyle) arama kutusuna odaklanır."""
        return self.toggle_find_bar(show=True, prefill_selection=True)

    def search_selected_text(self):
        """Bağlam menüsünden seçili metni birleşik Bul şeridinde arar."""
        return self.toggle_find_bar(show=True, prefill_selection=True)

    def toggle_replace_bar(self, show=None):
        """Birleşik şeridin içindeki Değiştir (Ctrl+H) alt satırını açar veya kapatır."""
        target = (not self.replace_bar_visible) if show is None else bool(show)
        if target and getattr(self, "read_only", False):
            return "break"
        if target == self.replace_bar_visible:
            if target:
                self.replace_entry.focus_set()
            return "break"
        self.replace_bar_visible = target
        if target:
            if not self.find_bar_visible:
                self.find_bar_visible = True
                self.find_bar.pack(fill="x", padx=10, pady=(0, 4), before=self.main_paned)
            self._prefill_search_from_selection()
            self.replace_bar.pack(fill="x", padx=4, pady=(0, 3))
            if hasattr(self, "_replace_expand_btn"):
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
            if hasattr(self, "_replace_expand_btn"):
                self._replace_expand_btn.configure(text="▸")
            if self.find_bar_visible:
                self.search_entry.focus_set()
            else:
                self.code_text.focus_set()
        self._sync_toolbar_toggle_states()
        return "break"
