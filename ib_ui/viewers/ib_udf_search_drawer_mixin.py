"""UDF (.udf) okuyucu için kapsam filtreli arama (Tümü / Başlıklar / Tablolar) ve alt sonuç çekmecesi Mixin'i."""

import bisect
import tkinter as tk
from tkinter import ttk
from typing import List, Set
import customtkinter as ctk

from ib_ui.viewers.ib_docx_search_mixin import build_match_snippet, find_docx_text_matches
from ib_ui.viewers.ib_udf_justify import find_matches_ignoring_spacers, strip_justify_spacers

UDF_SEARCH_SCOPES = ("Tümü", "Başlıklar", "Tablolar")
_MAX_DRAWER_ROWS = 500


class UdfSearchDrawerMixin:
    """UdfViewerDialog için kapsamlı arama ve bağlam özetli sonuç çekmecesi sağlar."""

    def _init_udf_search_drawer_state(self) -> None:
        """Arama kapsamı ve sonuç çekmecesi durum alanlarını başlatır."""
        self.search_scope_var = ctk.StringVar(value="Tümü")
        self._drawer_frame = None
        self._drawer_visible = False
        self._drawer_tree = None
        self._drawer_hits: List[dict] = []
        self._drawer_title_lbl = None
        self._drawer_toggle_btn = None
        self._scope_combo = None

    def _build_search_scope_controls(self, toolbar) -> None:
        """Araç çubuğuna kapsam seçici (Tümü / Başlıklar / Tablolar) ve çekmece düğmesini ekler."""
        self._scope_combo = ctk.CTkComboBox(
            toolbar,
            values=list(UDF_SEARCH_SCOPES),
            variable=self.search_scope_var,
            width=92,
            height=28,
            state="readonly",
            font=ctk.CTkFont(size=11),
            command=self._on_search_scope_changed,
        )
        self._scope_combo.pack(side="left", padx=(2, 2), pady=7)
        self._drawer_toggle_btn = ctk.CTkButton(
            toolbar,
            text="☰",
            width=30,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.toggle_search_drawer,
        )
        self._drawer_toggle_btn.pack(side="left", padx=(1, 4), pady=7)

    def _build_search_drawer(self) -> None:
        """Alt durum çubuğunun üstüne başlangıçta gizli arama sonuç çekmecesini oluşturur."""
        frame = ctk.CTkFrame(self, fg_color="#1b2029", corner_radius=6, height=160)
        frame.pack_propagate(False)
        self._drawer_frame = frame

        hdr = ctk.CTkFrame(frame, fg_color="#232a36", corner_radius=4, height=28)
        hdr.pack(fill="x", padx=6, pady=(6, 4))
        hdr.pack_propagate(False)
        self._drawer_title_lbl = ctk.CTkLabel(
            hdr,
            text="🔎 Arama Sonuçları (0)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#93c5fd",
            anchor="w",
        )
        self._drawer_title_lbl.pack(side="left", padx=8)
        ctk.CTkButton(
            hdr, text="✕", width=26, height=22, fg_color="#37474f", hover_color="#dc2626",
            command=self.close_search_drawer,
        ).pack(side="right", padx=4, pady=3)

        wrap = tk.Frame(frame, bg="#161b22")
        wrap.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        scroll = ttk.Scrollbar(wrap)
        scroll.pack(side="right", fill="y")
        tree = ttk.Treeview(
            wrap,
            columns=("location", "snippet"),
            show="headings",
            style="UdfToc.Treeview",
            yscrollcommand=scroll.set,
            selectmode="browse",
        )
        scroll.config(command=tree.yview)
        tree.heading("location", text="Konum / Bölüm")
        tree.heading("snippet", text="Bağlam Özeti")
        tree.column("location", width=155, stretch=False, anchor="w")
        tree.column("snippet", width=620, stretch=True, anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", self._on_drawer_row_selected)
        tree.bind("<Double-1>", self._on_drawer_row_selected)
        self._drawer_tree = tree

    def _on_search_scope_changed(self, _value: str = "") -> None:
        """Arama kapsamı değiştiğinde aktif sorguyu yeni kapsamla yeniden arar."""
        if self.search_var.get():
            self.perform_udf_scoped_search()

    def _get_heading_line_numbers(self) -> Set[int]:
        """Sol panelde başlık olarak işaretlenmiş satır numaralarını (1-tabanlı) döndürür."""
        tb = getattr(self, "doc_text", None)
        if tb is None:
            return set()
        heading_lines: Set[int] = set()
        toc_tbls = getattr(self, "_toc_table_indices", None) or {}
        for iid, mark_name in (getattr(self, "_toc_marks", None) or {}).items():
            if iid in toc_tbls:
                continue
            try:
                idx_str = tb.index(mark_name)
                heading_lines.add(int(idx_str.split(".")[0]))
            except (tk.TclError, ValueError):
                continue
        return heading_lines

    def open_search_drawer(self) -> None:
        """Arama sonuç çekmecesini durum çubuğunun hemen üstünde görünür kılar."""
        frame = self._drawer_frame
        if frame is None or self._drawer_visible:
            return
        status_bar = getattr(self, "_status_bar", None)
        if status_bar is not None and status_bar.winfo_manager() == "pack":
            frame.pack(fill="x", padx=12, pady=(0, 6), before=status_bar)
        else:
            frame.pack(fill="x", padx=12, pady=(0, 6))
        self._drawer_visible = True
        if self._drawer_toggle_btn is not None:
            self._drawer_toggle_btn.configure(fg_color="#1f538d")

    def close_search_drawer(self) -> None:
        """Arama sonuç çekmecesini gizler."""
        frame = self._drawer_frame
        if frame is not None and self._drawer_visible:
            frame.pack_forget()
        self._drawer_visible = False
        if self._drawer_toggle_btn is not None:
            self._drawer_toggle_btn.configure(fg_color="#37474f")

    def toggle_search_drawer(self) -> None:
        """Arama sonuç çekmecesinin görünürlüğünü açar veya kapatır."""
        if self._drawer_visible:
            self.close_search_drawer()
        else:
            self.open_search_drawer()

    def _clear_drawer_tree(self) -> None:
        """Arama sonuç çekmecesindeki satırları ve başlık sayacını sıfırlar."""
        self._drawer_hits = []
        if self._drawer_tree is not None:
            for iid in self._drawer_tree.get_children(""):
                self._drawer_tree.delete(iid)
        if self._drawer_title_lbl is not None:
            self._drawer_title_lbl.configure(text="🔎 Arama Sonuçları (0)")

    def perform_udf_scoped_search(self) -> None:
        """Aktif arama kapsamına göre arama yapıp ana metin vurgularını ve sonuç çekmecesini günceller."""
        q = self.search_var.get()
        self._last_search_query = q
        tb = self.doc_text
        tb.tag_remove("search_match", "1.0", "end")
        tb.tag_remove("search_active", "1.0", "end")
        for c_tb in (getattr(self, "_table_cell_texts", None) or ()):
            try:
                if c_tb.winfo_exists():
                    c_tb.tag_remove("search_match", "1.0", "end")
                    c_tb.tag_remove("search_active", "1.0", "end")
            except tk.TclError:
                pass

        self._search_matches = []
        self._cell_search_hits = []
        self._search_idx = -1
        self._clear_drawer_tree()

        if not q:
            self.search_count_lbl.configure(text="")
            self.close_search_drawer()
            return

        scope = str(self.search_scope_var.get() or "Tümü")
        kw = dict(
            case_sensitive=self.search_case_sensitive,
            whole_word=self.search_whole_word,
            use_regex=self.search_use_regex,
            turkish_insensitive=self.search_turkish_insensitive,
        )

        # 1. Ana metin / başlıklar
        if scope in ("Tümü", "Başlıklar"):
            content = tb.get("1.0", "end-1c")
            hits, err = find_matches_ignoring_spacers(content, q, find_docx_text_matches, **kw)
            if err:
                self.search_count_lbl.configure(text="Hata")
                self.status_lbl.configure(text=f"⚠️ Geçersiz Regex: {err}")
                return
            line_starts = [0]
            pos = content.find("\n")
            while pos != -1:
                line_starts.append(pos + 1)
                pos = content.find("\n", pos + 1)
            heading_lines = self._get_heading_line_numbers() if scope == "Başlıklar" else None
            for s_off, e_off, _txt in hits:
                s_ln = bisect.bisect_right(line_starts, s_off) - 1
                e_ln = bisect.bisect_right(line_starts, e_off) - 1
                ln_no = s_ln + 1
                if heading_lines is not None and ln_no not in heading_lines:
                    continue
                s_pos = f"{ln_no}.{s_off - line_starts[s_ln]}"
                e_pos = f"{e_ln + 1}.{e_off - line_starts[e_ln]}"
                tb.tag_add("search_match", s_pos, e_pos)
                self._search_matches.append((s_pos, e_pos))
                if len(self._drawer_hits) < _MAX_DRAWER_ROWS:
                    loc = f"Başlık • S.{ln_no}" if (heading_lines is not None) else f"Satır {ln_no}"
                    self._drawer_hits.append({
                        "kind": "body",
                        "s_pos": s_pos,
                        "e_pos": e_pos,
                        "location": loc,
                        "snippet": strip_justify_spacers(build_match_snippet(content, s_off, e_off)),
                    })

        # 2. Tablo hücreleri
        if scope in ("Tümü", "Tablolar"):
            for cell_idx, c_tb in enumerate(getattr(self, "_table_cell_texts", None) or ()):
                try:
                    if not c_tb.winfo_exists():
                        continue
                    c_text = c_tb.get("1.0", "end-1c")
                except tk.TclError:
                    continue
                if not c_text:
                    continue
                c_hits, c_err = find_docx_text_matches(c_text, q, **kw)
                if c_err or not c_hits:
                    continue
                line_starts = [0]
                pos = c_text.find("\n")
                while pos != -1:
                    line_starts.append(pos + 1)
                    pos = c_text.find("\n", pos + 1)
                for s_off, e_off, _txt in c_hits:
                    s_ln = bisect.bisect_right(line_starts, s_off) - 1
                    e_ln = bisect.bisect_right(line_starts, e_off) - 1
                    s_pos = f"{s_ln + 1}.{s_off - line_starts[s_ln]}"
                    e_pos = f"{e_ln + 1}.{e_off - line_starts[e_ln]}"
                    c_tb.tag_add("search_match", s_pos, e_pos)
                    self._cell_search_hits.append((c_tb, s_pos, e_pos))
                    if len(self._drawer_hits) < _MAX_DRAWER_ROWS:
                        self._drawer_hits.append({
                            "kind": "cell",
                            "widget": c_tb,
                            "s_pos": s_pos,
                            "e_pos": e_pos,
                            "location": f"Tablo Hücre #{cell_idx + 1}",
                            "snippet": build_match_snippet(c_text, s_off, e_off),
                        })

        total = len(self._search_matches) + len(self._cell_search_hits)
        if self._drawer_tree is not None:
            for idx, item in enumerate(self._drawer_hits):
                self._drawer_tree.insert("", "end", iid=f"dr_{idx}", values=(item["location"], item["snippet"]))
        if self._drawer_title_lbl is not None:
            self._drawer_title_lbl.configure(text=f"🔎 Arama Sonuçları ({total}) — Kapsam: {scope}")

        if total > 0:
            if self._search_matches:
                self._search_idx = 0
                self._highlight_current_match()
                self.search_count_lbl.configure(text=f"1/{total}")
            else:
                c_tb, c_s, c_e = self._cell_search_hits[0]
                try:
                    c_tb.tag_add("search_active", c_s, c_e)
                    tb.see(c_tb.master.master)
                except tk.TclError:
                    pass
                self.search_count_lbl.configure(text=f"1/{total}")
            self.open_search_drawer()
        else:
            self.search_count_lbl.configure(text="0/0")
        self.status_lbl.configure(text=self._base_status_text)

    def _on_drawer_row_selected(self, _event=None) -> None:
        """Sonuç çekmecesinde seçilen satıra karşılık gelen eşleşmeye atlar."""
        if self._drawer_tree is None:
            return
        sel = self._drawer_tree.selection()
        if not sel:
            return
        iid = str(sel[0])
        if iid.startswith("dr_"):
            try:
                self._jump_to_drawer_hit(int(iid[3:]))
            except ValueError:
                pass

    def _jump_to_drawer_hit(self, idx: int) -> bool:
        """Çekmeceden seçilen eşleşmeye ana metin veya tablo hücresi içinde atlayıp vurgular."""
        if not (0 <= idx < len(self._drawer_hits)):
            return False
        hit = self._drawer_hits[idx]
        tb = self.doc_text
        tb.tag_remove("search_active", "1.0", "end")
        for c_tb in (getattr(self, "_table_cell_texts", None) or ()):
            try:
                if c_tb.winfo_exists():
                    c_tb.tag_remove("search_active", "1.0", "end")
            except tk.TclError:
                pass
        if hit["kind"] == "body":
            tb.tag_add("search_active", hit["s_pos"], hit["e_pos"])
            tb.see(hit["s_pos"])
        else:
            c_tb = hit["widget"]
            try:
                c_tb.tag_add("search_active", hit["s_pos"], hit["e_pos"])
                tb.see(c_tb.master.master)
            except tk.TclError:
                return False
        total = len(self._search_matches) + len(self._cell_search_hits)
        if total > 0:
            self.search_count_lbl.configure(text=f"{idx + 1}/{total}")
        return True
