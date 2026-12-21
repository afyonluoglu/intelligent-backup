"""Markdown Editör için Bul & Değiştir (Ctrl+H), satır işlemleri, akıllı Enter/Tab, başlık/biçim temizleme ve görünüm yardımcıları."""

import re
import tkinter as tk
from tkinter import simpledialog
import customtkinter as ctk
from ib_editor.ib_py_editor_ops import (
    _build_line_starts,
    _offset_to_tk_index,
    atomic_text_undo,
    find_text_matches,
)
from ib_ui.explorer.ib_window_utils import save_font_size

_MD_CHECKLIST_RE = re.compile(r"^([ \t]*)([-*+])\s+\[[ xX]\](\s+)(.*)$")
_MD_BULLET_RE = re.compile(r"^([ \t]*)([-*+])(\s+)(.*)$")
_MD_ORDERED_RE = re.compile(r"^([ \t]*)(\d+)([.)])(\s+)(.*)$")
_MD_QUOTE_RE = re.compile(r"^([ \t]*(?:>\s*)+)(.*)$")
_MD_HEADING_PREFIX_RE = re.compile(r"^[ \t]*#{1,6}[ \t]+")


def compute_md_smart_enter(line_before_cursor):
    """İmleç öncesindeki Markdown satırına göre akıllı Enter aksiyonunu ('continue'|'clear_line'|'normal', önek) döndürür."""
    line = line_before_cursor or ""
    m_chk = _MD_CHECKLIST_RE.match(line)
    if m_chk:
        indent, bullet, _sp, body = m_chk.groups()
        if not body.strip():
            return "clear_line", ""
        return "continue", f"{indent}{bullet} [ ] "

    m_bul = _MD_BULLET_RE.match(line)
    if m_bul:
        indent, bullet, sp, body = m_bul.groups()
        if not body.strip():
            return "clear_line", ""
        return "continue", f"{indent}{bullet}{sp}"

    m_ord = _MD_ORDERED_RE.match(line)
    if m_ord:
        indent, num_str, delim, sp, body = m_ord.groups()
        if not body.strip():
            return "clear_line", ""
        return "continue", f"{indent}{int(num_str) + 1}{delim}{sp}"

    m_q = _MD_QUOTE_RE.match(line)
    if m_q:
        prefix, body = m_q.groups()
        if not body.strip():
            return "clear_line", ""
        clean_prefix = prefix if prefix.endswith(" ") else f"{prefix} "
        return "continue", clean_prefix

    return "normal", ""


def strip_markdown_inline_formatting(text):
    """Verilen metindeki satır içi Markdown ve HTML biçim işaretlerini (**, *, ~~, `, <u>, <sub>, <sup>, <span>) temizler."""
    if not text:
        return ""
    out = text
    out = re.sub(r"<span\s+style=[\"'][^\"']*[\"']\s*>(.*?)</span>", r"\1", out, flags=re.I | re.S)
    out = re.sub(r"</?(?:u|sub|sup)>", "", out, flags=re.I)
    for pat in (
        r"\*\*\*(.+?)\*\*\*",
        r"___(.+?)___",
        r"\*\*(.+?)\*\*",
        r"__(.+?)__",
        r"~~(.+?)~~",
        r"`([^`]+)`",
        r"\*(.+?)\*",
        r"(?<!\w)_(.+?)_(?!\w)",
    ):
        out = re.sub(pat, r"\1", out)
    return out


class MarkdownOpsMixin:
    """Markdown editörü için Bul/Değiştir, satır taşıma/çoğaltma/silme, akıllı Enter/Tab ve biçim/görünüm işlemlerini sağlar."""

    def _init_md_ops_state(self):
        """Bul/Değiştir çubuğu ve satır kaydırma ayarlarının başlangıç durumlarını tanımlar."""
        self.replace_bar_visible = False
        self.search_case_sensitive = False
        self.search_whole_word = False
        self.search_use_regex = False
        self.replace_var = ctk.StringVar()
        self.wrap_enabled = True

    def _build_replace_bar(self):
        """Üst araç çubuğunun altında Ctrl+H ile açılıp kapanabilen Bul ve Değiştir çubuğunu oluşturur."""
        self.replace_bar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=6)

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
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("case_sensitive"),
        )
        self.case_btn.pack(side="left", padx=2)

        self.word_btn = ctk.CTkButton(
            self.replace_bar, text="\\b", width=34, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("whole_word"),
        )
        self.word_btn.pack(side="left", padx=2)

        self.regex_btn = ctk.CTkButton(
            self.replace_bar, text=".*", width=34, height=26, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.toggle_search_option("use_regex"),
        )
        self.regex_btn.pack(side="left", padx=(2, 8))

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
            self.replace_bar, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5"
        )
        self.replace_status_lbl.pack(side="left", padx=8)

        ctk.CTkButton(
            self.replace_bar, text="×", width=26, height=24, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_replace_bar(show=False),
        ).pack(side="right", padx=(4, 8))

    def toggle_replace_bar(self, show=None):
        """Bul ve Değiştir (Ctrl+H) çubuğunu düzenleme modunda açar veya kapatır."""
        target = (not self.replace_bar_visible) if show is None else bool(show)
        if target and getattr(self, "read_only", True):
            self._set_status_notice("🔒 Değiştir için düzenleme moduna geçin (Ctrl+E)")
            return "break"
        if target == self.replace_bar_visible:
            if target:
                self.replace_entry.focus_set()
            return "break"
        self.replace_bar_visible = target
        if target:
            anchor_w = self.format_bar if (hasattr(self, "format_bar") and self.format_bar.winfo_ismapped()) else self.body_frame
            self.replace_bar.pack(fill="x", padx=10, pady=(0, 4), before=anchor_w)
            if self.search_var.get():
                self.replace_entry.focus_set()
                self.replace_entry.select_range(0, "end")
            else:
                self._focus_search()
            self.perform_search()
        else:
            self.replace_bar.pack_forget()
            self.doc_text.focus_set()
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
        """Belgede aktif seçeneklerle (Aa, \\b, Regex) tüm eşleşmeleri bulup vurgular."""
        txt_w = self._get_viewer_text()
        if txt_w is None:
            return
        txt_w.tag_remove("search_match", "1.0", "end")
        txt_w.tag_remove("search_active", "1.0", "end")
        txt_w.tag_remove("search_current", "1.0", "end")
        query = self.search_var.get() if hasattr(self, "search_var") else ""
        self._last_search_query = query
        if not query:
            self._search_matches = []
            self._search_idx = -1
            if hasattr(self, "search_count_lbl"):
                self.search_count_lbl.configure(text="")
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text="")
            return

        content = txt_w.get("1.0", "end-1c")
        raw_matches, err_msg = find_text_matches(
            content,
            query,
            case_sensitive=getattr(self, "search_case_sensitive", False),
            whole_word=getattr(self, "search_whole_word", False),
            use_regex=getattr(self, "search_use_regex", False),
        )
        if err_msg:
            self._search_matches = []
            self._search_idx = -1
            if hasattr(self, "search_count_lbl"):
                self.search_count_lbl.configure(text="Regex!")
            if hasattr(self, "replace_status_lbl"):
                self.replace_status_lbl.configure(text=f"⚠️ Geçersiz regex: {err_msg}")
            return

        line_starts = _build_line_starts(content)
        tk_matches = []
        for s_off, e_off, _ in raw_matches:
            s_idx = _offset_to_tk_index(line_starts, s_off)
            e_idx = _offset_to_tk_index(line_starts, e_off)
            txt_w.tag_add("search_match", s_idx, e_idx)
            tk_matches.append((s_idx, e_idx))

        self._search_matches = tk_matches
        self._search_idx = 0 if tk_matches else -1
        if hasattr(self, "replace_status_lbl"):
            self.replace_status_lbl.configure(text="")
        if hasattr(self, "search_count_lbl"):
            self.search_count_lbl.configure(text=f"1/{len(tk_matches)}" if tk_matches else "0/0")
        if tk_matches:
            self._highlight_current_match()

    def replace_current_match(self):
        """Aktif arama eşleşmesini yeni metinle değiştirir ve bir sonraki eşleşmeye geçer."""
        if self.read_only:
            return 0
        if not self._search_matches or not (0 <= self._search_idx < len(self._search_matches)):
            self.perform_search()
            if not self._search_matches:
                return 0
        s_idx, e_idx = self._search_matches[self._search_idx]
        replacement = self.replace_var.get()
        with atomic_text_undo(self.doc_text):
            self.doc_text.delete(s_idx, e_idx)
            self.doc_text.insert(s_idx, replacement)
        self._on_text_modified()
        self.perform_search()
        return 1

    def replace_all_matches(self):
        """Tüm arama eşleşmelerini tek bir atomik Geri Al (Undo) bloğu içinde değiştirir."""
        if self.read_only:
            return 0
        query = self.search_var.get()
        if not query:
            return 0
        content = self.doc_text.get("1.0", "end-1c")
        raw_matches, err_msg = find_text_matches(
            content,
            query,
            case_sensitive=getattr(self, "search_case_sensitive", False),
            whole_word=getattr(self, "search_whole_word", False),
            use_regex=getattr(self, "search_use_regex", False),
        )
        if err_msg or not raw_matches:
            self.perform_search()
            return 0

        replacement = self.replace_var.get()
        line_starts = _build_line_starts(content)
        with atomic_text_undo(self.doc_text):
            for s_off, e_off, _ in reversed(raw_matches):
                s_idx = _offset_to_tk_index(line_starts, s_off)
                e_idx = _offset_to_tk_index(line_starts, e_off)
                self.doc_text.delete(s_idx, e_idx)
                self.doc_text.insert(s_idx, replacement)
        self._on_text_modified()
        self.perform_search()
        if hasattr(self, "replace_status_lbl"):
            self.replace_status_lbl.configure(text=f"✅ {len(raw_matches)} eşleşme değiştirildi")
        return len(raw_matches)

    def _get_selected_line_bounds(self):
        """Seçili metnin kapsadığı (başlangıç_satırı, bitiş_satırı) tam sayı aralığını döndürür."""
        try:
            s_ln = int(self.doc_text.index("sel.first").split(".")[0])
            e_idx = self.doc_text.index("sel.last")
            e_ln, e_col = map(int, e_idx.split("."))
            if e_col == 0 and e_ln > s_ln:
                e_ln -= 1
            return s_ln, e_ln
        except tk.TclError:
            cur_ln = int(self.doc_text.index("insert").split(".")[0])
            return cur_ln, cur_ln

    def goto_line_dialog(self, _event=None):
        """Kullanıcıdan satır numarası isteyerek ilgili satıra atlar (Ctrl+G)."""
        max_ln = max(1, int(self.doc_text.index("end-1c").split(".")[0]))
        target_ln = simpledialog.askinteger(
            "Satıra Git",
            f"Atlanacak satır numarası (1 - {max_ln}):",
            parent=self,
            minvalue=1,
            maxvalue=max_ln,
        )
        if target_ln is None:
            return "break"
        target_idx = f"{target_ln}.0"
        self.doc_text.see(target_idx)
        if not self.read_only:
            self.doc_text.mark_set("insert", target_idx)
            self.doc_text.focus_set()
            self._update_header_and_status()
        return "break"

    def duplicate_selection_or_line(self, _event=None):
        """Seçili metni veya aktif satır bloğunu hemen arkasına çoğaltır (Ctrl+D)."""
        if self.read_only:
            return "break"
        with atomic_text_undo(self.doc_text):
            try:
                s_idx = self.doc_text.index("sel.first")
                e_idx = self.doc_text.index("sel.last")
                selected = self.doc_text.get(s_idx, e_idx)
                self.doc_text.insert(e_idx, selected)
                self.doc_text.tag_remove("sel", "1.0", "end")
                self.doc_text.tag_add("sel", e_idx, f"{e_idx}+{len(selected)}c")
                self.doc_text.mark_set("insert", f"{e_idx}+{len(selected)}c")
            except tk.TclError:
                s_ln, e_ln = self._get_selected_line_bounds()
                block = self.doc_text.get(f"{s_ln}.0", f"{e_ln}.0 lineend")
                self.doc_text.insert(f"{e_ln}.0 lineend", f"\n{block}")
                self.doc_text.mark_set("insert", f"{e_ln + 1}.0")
        self._on_text_modified()
        return "break"

    def move_lines_vertical(self, direction):
        """Aktif satırı veya seçili satır bloğunu bir satır yukarı (-1) veya aşağı (+1) taşır."""
        if self.read_only:
            return "break"
        s_ln, e_ln = self._get_selected_line_bounds()
        total_lines = int(self.doc_text.index("end-1c").split(".")[0])
        if direction < 0 and s_ln <= 1:
            return "break"
        if direction > 0 and e_ln >= total_lines:
            return "break"

        lines = self.doc_text.get("1.0", "end-1c").split("\n")
        block = lines[s_ln - 1:e_ln]
        if direction < 0:
            swap_line = lines[s_ln - 2]
            lines[s_ln - 2:e_ln] = block + [swap_line]
            new_s, new_e = s_ln - 1, e_ln - 1
        else:
            swap_line = lines[e_ln]
            lines[s_ln - 1:e_ln + 1] = [swap_line] + block
            new_s, new_e = s_ln + 1, e_ln + 1

        with atomic_text_undo(self.doc_text):
            self.doc_text.delete("1.0", "end")
            self.doc_text.insert("1.0", "\n".join(lines))
        self.doc_text.tag_remove("sel", "1.0", "end")
        if new_s != new_e:
            self.doc_text.tag_add("sel", f"{new_s}.0", f"{new_e}.0 lineend")
        self.doc_text.mark_set("insert", f"{new_s}.0")
        self.doc_text.see(f"{new_s}.0")
        self._on_text_modified()
        return "break"

    def delete_current_line(self, _event=None):
        """Aktif satırı veya seçimin kapsadığı tüm satırları siler (Ctrl+Shift+K)."""
        if self.read_only:
            return "break"
        s_ln, e_ln = self._get_selected_line_bounds()
        total_lines = int(self.doc_text.index("end-1c").split(".")[0])
        with atomic_text_undo(self.doc_text):
            if e_ln < total_lines:
                self.doc_text.delete(f"{s_ln}.0", f"{e_ln + 1}.0")
            elif s_ln > 1:
                self.doc_text.delete(f"{s_ln - 1}.0 lineend", f"{e_ln}.0 lineend")
            else:
                self.doc_text.delete("1.0", "end")
        self._on_text_modified()
        return "break"

    def _on_smart_enter(self, _event=None):
        """Liste, görev kutusu veya alıntı satırında Enter ile otomatik devam eder; boş maddede listeyi sonlandırır."""
        if self.read_only:
            return None
        line_before = self.doc_text.get("insert linestart", "insert")
        action, continuation = compute_md_smart_enter(line_before)
        if action == "normal":
            return None
        with atomic_text_undo(self.doc_text):
            if action == "clear_line":
                self.doc_text.delete("insert linestart", "insert")
            else:
                self.doc_text.insert("insert", f"\n{continuation}")
        self.doc_text.see("insert")
        self._on_text_modified()
        return "break"

    def indent_selection_or_line(self, _event=None):
        """Düzenleme modunda seçili satırlara +2 boşluk girinti ekler; seçim yoksa imlece 2 boşluk yazar (Tab)."""
        if self.read_only:
            return None
        has_sel = False
        try:
            self.doc_text.index("sel.first")
            has_sel = True
        except tk.TclError:
            has_sel = False

        with atomic_text_undo(self.doc_text):
            if has_sel:
                s_ln, e_ln = self._get_selected_line_bounds()
                for ln in range(s_ln, e_ln + 1):
                    self.doc_text.insert(f"{ln}.0", "  ")
                self.doc_text.tag_remove("sel", "1.0", "end")
                self.doc_text.tag_add("sel", f"{s_ln}.0", f"{e_ln}.0 lineend")
            else:
                line_before = self.doc_text.get("insert linestart", "insert")
                if _MD_CHECKLIST_RE.match(line_before) or _MD_BULLET_RE.match(line_before) or _MD_ORDERED_RE.match(line_before):
                    cur_ln = int(self.doc_text.index("insert").split(".")[0])
                    self.doc_text.insert(f"{cur_ln}.0", "  ")
                else:
                    self.doc_text.insert("insert", "  ")
        self._on_text_modified()
        return "break"

    def dedent_selection_or_line(self, _event=None):
        """Düzenleme modunda aktif veya seçili satırların başından en fazla 2 boşluk (veya 1 sekme) kaldırır (Shift+Tab)."""
        if self.read_only:
            return None
        s_ln, e_ln = self._get_selected_line_bounds()
        changed = False
        with atomic_text_undo(self.doc_text):
            for ln in range(s_ln, e_ln + 1):
                line_txt = self.doc_text.get(f"{ln}.0", f"{ln}.0 lineend")
                if line_txt.startswith("  "):
                    self.doc_text.delete(f"{ln}.0", f"{ln}.2")
                    changed = True
                elif line_txt.startswith(("\t", " ")):
                    self.doc_text.delete(f"{ln}.0", f"{ln}.1")
                    changed = True
        if changed:
            self._on_text_modified()
        return "break"

    def md_set_heading_level(self, level):
        """Aktif veya seçili satırlara H1–H6 başlık seviyesi uygular; aynı seviyedeyse veya level=0 ise başlığı kaldırır."""
        if self.read_only:
            return "break"
        lvl = max(0, min(6, int(level)))
        target_prefix = ("#" * lvl + " ") if lvl > 0 else ""
        s_ln, e_ln = self._get_selected_line_bounds()
        with atomic_text_undo(self.doc_text):
            for ln in range(s_ln, e_ln + 1):
                line_txt = self.doc_text.get(f"{ln}.0", f"{ln}.0 lineend")
                m = _MD_HEADING_PREFIX_RE.match(line_txt)
                stripped_body = line_txt[m.end():] if m else line_txt.lstrip(" \t")
                already_same = bool(target_prefix) and line_txt.lstrip(" \t").startswith(target_prefix)
                new_line = stripped_body if (lvl == 0 or already_same) else f"{target_prefix}{stripped_body}"
                self.doc_text.delete(f"{ln}.0", f"{ln}.0 lineend")
                self.doc_text.insert(f"{ln}.0", new_line)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_clear_formatting(self):
        """Seçili metindeki (seçim yoksa aktif satırdaki) satır içi Markdown/HTML biçim işaretlerini temizler."""
        if self.read_only:
            return "break"
        with atomic_text_undo(self.doc_text):
            try:
                s_idx = self.doc_text.index("sel.first")
                e_idx = self.doc_text.index("sel.last")
                raw = self.doc_text.get(s_idx, e_idx)
                cleaned = strip_markdown_inline_formatting(raw)
                self.doc_text.delete(s_idx, e_idx)
                self.doc_text.insert(s_idx, cleaned)
                self.doc_text.tag_add("sel", s_idx, f"{s_idx}+{len(cleaned)}c")
            except tk.TclError:
                cur_ln = int(self.doc_text.index("insert").split(".")[0])
                raw = self.doc_text.get(f"{cur_ln}.0", f"{cur_ln}.0 lineend")
                cleaned = strip_markdown_inline_formatting(raw)
                self.doc_text.delete(f"{cur_ln}.0", f"{cur_ln}.0 lineend")
                self.doc_text.insert(f"{cur_ln}.0", cleaned)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def toggle_wrap(self, _event=None):
        """Belge alanında satır kaydırma (Word Wrap) modunu açar veya kapatır (Alt+Z)."""
        self.wrap_enabled = not getattr(self, "wrap_enabled", True)
        self.doc_text.configure(wrap="word" if self.wrap_enabled else "none")
        self._set_status_notice("↩️ Satır Kaydırma: Açık" if self.wrap_enabled else "➡️ Satır Kaydırma: Kapalı")
        return "break"

    def reset_font_size(self, _event=None):
        """Belge yazı tipi boyutunu varsayılan 12 değerine sıfırlar (Ctrl+0)."""
        if not self.read_only:
            self.full_text = self.doc_text.get("1.0", "end-1c")
        self.base_size = 12
        save_font_size(self.db, "markdown_viewer_font_size", self.base_size)
        if not self.read_only:
            self.doc_text.configure(font=("Consolas", self.base_size))
            if hasattr(self, "_apply_raw_md_highlight_now"):
                self._apply_raw_md_highlight_now()
            if hasattr(self, "_refresh_gutter_visibility_and_numbers"):
                self._refresh_gutter_visibility_and_numbers(force=True)
            if getattr(self, "split_preview_visible", False) and hasattr(self, "refresh_split_preview_now"):
                self.refresh_split_preview_now()
        else:
            self.render_document()
        return "break"

    def _on_escape_key(self, _event=None):
        """Esc basıldığında önce Değiştir çubuğunu veya aktif aramayı kapatır; salt-okunur moddaysa pencereyi kapatır."""
        if getattr(self, "replace_bar_visible", False):
            self.toggle_replace_bar(show=False)
            return "break"
        if getattr(self, "search_var", None) and self.search_var.get():
            self.search_var.set("")
            self.perform_search()
            self.doc_text.focus_set()
            return "break"
        # Readonly modda ise veya düzenleme modunda içerik değiştirilmemiş ise ESC tuşu pencereyi kapatır
        if getattr(self, "read_only", False) or not getattr(self, "is_dirty", False):
            self._on_close()
            return "break"
        self.doc_text.focus_set()
        return "break"

