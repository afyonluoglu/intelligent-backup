"""UDF (.udf) okuyucu için sol panel Hukuk sekmesi, dava künyesi ve referans atlama Mixin'i."""

import bisect
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_udf_legal_analyzer import (
    LegalReference,
    analyze_udf_legal_document,
    format_legal_summary_text,
)

_CATEGORY_META = (
    ("law", "⚖️ Kanun & Madde"),
    ("amount", "💰 Parasal Tutarlar"),
    ("date", "📅 Tarihler"),
    ("id_iban", "🪪 TCKN & IBAN"),
)


class UdfLegalMixin:
    """UdfViewerDialog için dava künyesi kartı, künye kopyalama ve atlanabilir hukuki referanslar sekmesini sağlar."""

    def _init_udf_legal_state(self) -> None:
        """Hukuki analiz özetini ve referans ağacı referanslarını başlatır."""
        self._legal_summary = None
        self._legal_ref_map = {}
        self._legal_wrap = None
        self._tab_legal_btn = None
        self._legal_summary_lbl = None
        self.legal_tree = None

    def _build_legal_sidebar_tab(self, toc_frame) -> None:
        """Sol panel sekme çubuğuna '⚖️ Hukuk' sekmesini, dava künyesi kartını ve referans ağacını ekler."""
        tab_bar = getattr(self, "_sidebar_tab_bar", None)
        if tab_bar is None:
            return
        self._tab_legal_btn = ctk.CTkButton(
            tab_bar,
            text="Hukuk",
            width=10,
            height=26,
            fg_color="#2d3748",
            hover_color="#4a5568",
            font=ctk.CTkFont(size=10),
            command=lambda: self._switch_sidebar_tab("legal"),
        )
        self._tab_legal_btn.grid(row=0, column=2, sticky="ew", padx=(2, 0))

        self._legal_wrap = tk.Frame(toc_frame, bg="#161b22")

        card = ctk.CTkFrame(self._legal_wrap, fg_color="#1f242e", corner_radius=6)
        card.pack(fill="x", padx=2, pady=(2, 6))
        self._legal_summary_lbl = ctk.CTkLabel(
            card,
            text="Künye taranıyor...",
            font=ctk.CTkFont(size=10),
            text_color="#e2e8f0",
            justify="left",
            anchor="w",
            wraplength=215,
        )
        self._legal_summary_lbl.pack(fill="x", padx=8, pady=(6, 4))
        ctk.CTkButton(
            card,
            text="📋 Künyeyi Kopyala",
            height=24,
            fg_color="#1f538d",
            hover_color="#14375e",
            font=ctk.CTkFont(size=10, weight="bold"),
            command=self.copy_legal_summary,
        ).pack(fill="x", padx=8, pady=(0, 6))

        tree_wrap = tk.Frame(self._legal_wrap, bg="#161b22")
        tree_wrap.pack(fill="both", expand=True)
        l_scroll = ttk.Scrollbar(tree_wrap)
        l_scroll.pack(side="right", fill="y")
        self.legal_tree = ttk.Treeview(
            tree_wrap,
            show="tree",
            style="UdfToc.Treeview",
            yscrollcommand=l_scroll.set,
            selectmode="browse",
        )
        self.legal_tree.pack(side="left", fill="both", expand=True)
        l_scroll.config(command=self.legal_tree.yview)
        self.legal_tree.bind("<<TreeviewSelect>>", self._on_legal_tree_select)

        self.register_sidebar_tab("legal", self._tab_legal_btn, self._legal_wrap)

    def _populate_legal_sidebar(self, doc) -> None:
        """Belgeyi analiz edip dava künyesi kartını, sekme sayacını ve referans ağacını doldurur."""
        summary = analyze_udf_legal_document(doc)
        self._legal_summary = summary

        total_refs = len(summary.references)
        if self._tab_legal_btn is not None:
            btn_txt = f"Hukuk ({total_refs})" if total_refs > 0 else "Hukuk"
            self._tab_legal_btn.configure(text=btn_txt)

        if self._legal_summary_lbl is not None:
            lines = []
            if summary.court_name:
                lines.append(f"🏛️ {summary.court_name}")
            if summary.esas_no:
                lines.append(f"Esas No: {summary.esas_no}")
            if summary.karar_no:
                lines.append(f"Karar No: {summary.karar_no}")
            if summary.sorusturma_no:
                lines.append(f"Soruşturma No: {summary.sorusturma_no}")
            if summary.icra_no:
                lines.append(f"İcra No: {summary.icra_no}")
            if summary.verification_code:
                lines.append(f"Doğrulama: {summary.verification_code}")
            if summary.sicil_no:
                lines.append(f"Sicil No: {summary.sicil_no}")
            if not lines:
                lines.append("Belgede standart dava künyesi tespit edilmedi.")
            self._legal_summary_lbl.configure(text="\n".join(lines))

        if self.legal_tree is None:
            return
        self._legal_ref_map.clear()
        for iid in self.legal_tree.get_children(""):
            self.legal_tree.delete(iid)

        if not summary.references:
            self.legal_tree.insert("", "end", text="Hukuki referans bulunamadı")
            return

        grouped = {cat: [] for cat, _ in _CATEGORY_META}
        for ref in summary.references:
            grouped.setdefault(ref.category, []).append(ref)

        for cat_key, cat_title in _CATEGORY_META:
            items = grouped.get(cat_key) or []
            if not items:
                continue
            parent_iid = self.legal_tree.insert("", "end", text=f"{cat_title} ({len(items)})", open=True)
            for ref in items:
                short_lbl = ref.label if len(ref.label) <= 36 else ref.label[:35] + "…"
                child_iid = self.legal_tree.insert(parent_iid, "end", text=short_lbl)
                self._legal_ref_map[child_iid] = ref

    def copy_legal_summary(self) -> str:
        """Çıkarılan dava künyesini düzenli metin halinde panoya kopyalar."""
        text = format_legal_summary_text(self._legal_summary, getattr(self, "file_path", ""))
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
        except tk.TclError:
            pass
        status_lbl = getattr(self, "status_lbl", None)
        if status_lbl is not None:
            status_lbl.configure(text="📋 Hukuki belge künyesi panoya kopyalandı.")
        return text

    def _on_legal_tree_select(self, _event=None) -> None:
        """Hukuki referans ağacında seçilen öğeye belgede atlar."""
        if self.legal_tree is None:
            return
        sel = self.legal_tree.selection()
        if not sel:
            return
        ref = self._legal_ref_map.get(sel[0])
        if ref is not None:
            self._jump_to_legal_reference(ref)

    def _jump_to_legal_reference(self, ref: LegalReference) -> bool:
        """Seçilen hukuki referansa belge metninde veya tablo hücresinde atlayıp kısa süreli vurgular."""
        tb = getattr(self, "doc_text", None)
        if tb is None or ref is None or not ref.match_text:
            return False

        tb.tag_remove("legal_jump_hl", "1.0", "end")
        tb.tag_configure("legal_jump_hl", background="#f59e0b", foreground="#111827")
        cell_texts = list(getattr(self, "_table_cell_texts", None) or ())
        for c_tb in cell_texts:
            try:
                c_tb.tag_remove("legal_jump_hl", "1.0", "end")
                c_tb.tag_configure("legal_jump_hl", background="#f59e0b", foreground="#111827")
            except tk.TclError:
                pass

        content = tb.get("1.0", "end-1c")
        positions = []
        pos = 0
        while True:
            idx = content.find(ref.match_text, pos)
            if idx == -1:
                break
            positions.append(idx)
            pos = idx + 1

        status_lbl = getattr(self, "status_lbl", None)
        if positions:
            target_idx = positions[ref.occurrence_index] if ref.occurrence_index < len(positions) else positions[0]
            end_idx = target_idx + len(ref.match_text)
            line_starts = [0]
            nl = content.find("\n")
            while nl != -1:
                line_starts.append(nl + 1)
                nl = content.find("\n", nl + 1)
            s_ln = bisect.bisect_right(line_starts, target_idx) - 1
            e_ln = bisect.bisect_right(line_starts, end_idx) - 1
            s_pos = f"{s_ln + 1}.{target_idx - line_starts[s_ln]}"
            e_pos = f"{e_ln + 1}.{end_idx - line_starts[e_ln]}"
            tb.tag_add("legal_jump_hl", s_pos, e_pos)
            tb.see(s_pos)
            if status_lbl is not None:
                status_lbl.configure(text=f"⚖️ Atlandı: {ref.label}")
            return True

        # Ana metinde yoksa gömülü tablo hücrelerinde ara
        for c_tb in cell_texts:
            try:
                c_text = c_tb.get("1.0", "end-1c")
            except tk.TclError:
                continue
            c_idx = c_text.find(ref.match_text)
            if c_idx == -1:
                continue
            c_end = c_idx + len(ref.match_text)
            line_starts = [0]
            nl = c_text.find("\n")
            while nl != -1:
                line_starts.append(nl + 1)
                nl = c_text.find("\n", nl + 1)
            s_ln = bisect.bisect_right(line_starts, c_idx) - 1
            e_ln = bisect.bisect_right(line_starts, c_end) - 1
            s_pos = f"{s_ln + 1}.{c_idx - line_starts[s_ln]}"
            e_pos = f"{e_ln + 1}.{c_end - line_starts[e_ln]}"
            try:
                c_tb.tag_add("legal_jump_hl", s_pos, e_pos)
                tb.see(c_tb.master.master)
            except tk.TclError:
                pass
            if status_lbl is not None:
                status_lbl.configure(text=f"⚖️ Tablo hücresine atlandı: {ref.label}")
            return True

        return False
