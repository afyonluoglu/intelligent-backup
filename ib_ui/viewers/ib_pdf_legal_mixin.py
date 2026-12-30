"""PdfViewerDialog sol paneli için ikonsuz 'Künye' sekmesi (hukuki künye ve sayfa atlamalı referanslar) Mixin'i."""

import tkinter as tk
from tkinter import ttk
from typing import Dict, Optional
import customtkinter as ctk

from ib_core.ib_pdf_legal import (
    PdfLegalAnalysis,
    PdfLegalReference,
    analyze_pdf_legal_document,
    format_pdf_legal_summary,
)
from ib_ui.explorer.ib_icons import apply_treeview_heading_style

_CAT_LABEL_TO_KEY = {
    "Tümü": "all",
    "Kanun / Madde": "law",
    "Tutar": "amount",
    "Tarih": "date",
    "TCKN / IBAN": "id_iban",
}
_CAT_KEY_TO_SHORT = {
    "law": "Kanun",
    "amount": "Tutar",
    "date": "Tarih",
    "id_iban": "TCKN/IBAN",
}


class PdfLegalMixin:
    """UDF kaynaklı veya hukuki PDF'lerde dava künyesi ve referanslara tek tıkla sayfa atlama sağlar."""

    def _init_pdf_legal_state(self) -> None:
        """Hukuki künye analiz durumu ve ağaç eşleme alanlarını başlatır."""
        self._legal_analysis: Optional[PdfLegalAnalysis] = None
        self._legal_cat_var = tk.StringVar(value="Tümü")
        self._legal_iid_to_ref: Dict[str, PdfLegalReference] = {}

    def _build_legal_tab(self, parent) -> None:
        """Sol panelde 'Künye' sekmesinin özet kartı, filtre/kopyala satırı ve referans listesini oluşturur."""
        card = ctk.CTkFrame(parent, fg_color="#232730", corner_radius=6)
        card.pack(fill="x", padx=2, pady=(2, 4))
        self._legal_summary_lbl = ctk.CTkLabel(
            card,
            text="Hukuki künye henüz analiz edilmedi.",
            font=ctk.CTkFont(size=10),
            text_color="#cbd5e1",
            justify="left",
            anchor="w",
            wraplength=245,
        )
        self._legal_summary_lbl.pack(fill="x", padx=8, pady=6)

        ctrl_row = ctk.CTkFrame(parent, fg_color="transparent")
        ctrl_row.pack(fill="x", padx=2, pady=(0, 4))
        ctk.CTkButton(
            ctrl_row,
            text="Künyeyi Kopyala",
            width=106,
            height=26,
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color="#1f538d",
            command=self.copy_pdf_legal_summary,
        ).pack(side="left", padx=(0, 4))
        ctk.CTkOptionMenu(
            ctrl_row,
            values=list(_CAT_LABEL_TO_KEY.keys()),
            variable=self._legal_cat_var,
            width=116,
            height=26,
            font=ctk.CTkFont(size=10),
            command=lambda _v: self._populate_legal_tree(),
        ).pack(side="right", fill="x", expand=True)

        wrap = tk.Frame(parent, bg="#151921")
        wrap.pack(fill="both", expand=True, padx=2, pady=(0, 2))
        style = ttk.Style()
        style.configure(
            "PdfLegal.Treeview",
            font=("Segoe UI", 9),
            rowheight=22,
            background="#151921",
            fieldbackground="#151921",
            foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfLegal.Treeview.Heading", font=("Segoe UI", 9, "bold"))

        tv = ttk.Treeview(
            wrap,
            columns=("page", "cat", "label"),
            show="headings",
            style="PdfLegal.Treeview",
        )
        sy = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sy.set)
        tv.heading("page", text="S.")
        tv.heading("cat", text="Tür")
        tv.heading("label", text="Referans")
        tv.column("page", width=36, anchor="center", stretch=False)
        tv.column("cat", width=66, anchor="w", stretch=False)
        tv.column("label", width=140, anchor="w", stretch=True)
        tv.pack(side="left", fill="both", expand=True)
        sy.pack(side="right", fill="y")
        tv.bind("<<TreeviewSelect>>", self._on_legal_tree_activated)
        tv.bind("<Double-1>", self._on_legal_tree_activated)
        self._legal_tree = tv

    def _refresh_legal_tab(self) -> None:
        """Açık PDF belgesinden hukuki künye ve referansları yeniden çıkarıp sekmeyi doldurur."""
        if getattr(self, "_legal_tree", None) is None:
            return
        ocr_texts = getattr(self, "_ocr_page_texts", None)
        analysis = analyze_pdf_legal_document(self._engine, getattr(self, "file_path", ""), ocr_texts=ocr_texts)
        self._legal_analysis = analysis

        s = analysis.summary
        header_lines = []
        if s.court_name:
            header_lines.append(s.court_name)
        for lbl, val in (
            ("Esas", s.esas_no),
            ("Karar", s.karar_no),
            ("İcra", s.icra_no),
            ("Soruşturma", s.sorusturma_no),
            ("Doğrulama", s.verification_code),
            ("Sicil", s.sicil_no),
        ):
            if val:
                header_lines.append(f"{lbl}: {val}")

        if header_lines:
            summary_txt = "\n".join(header_lines)
        elif analysis.references:
            summary_txt = "Standart dava başlığı yok; aşağıdaki hukuki referanslar bulundu."
        else:
            summary_txt = "Hukuki künye veya referans tespit edilmedi."

        lbl_w = getattr(self, "_legal_summary_lbl", None)
        if lbl_w is not None:
            try:
                lbl_w.configure(text=summary_txt)
            except tk.TclError:
                pass
        self._populate_legal_tree()

    def _populate_legal_tree(self) -> None:
        """Seçili kategori filtresine göre hukuki referans tablosunu günceller."""
        tv = getattr(self, "_legal_tree", None)
        if tv is None:
            return
        for iid in tv.get_children():
            tv.delete(iid)
        self._legal_iid_to_ref.clear()

        analysis = self._legal_analysis
        if analysis is None or not analysis.references:
            return
        cat_filter = _CAT_LABEL_TO_KEY.get(self._legal_cat_var.get(), "all")
        for idx, ref in enumerate(analysis.references):
            if cat_filter != "all" and ref.category != cat_filter:
                continue
            iid = f"lg_{idx}"
            tv.insert(
                "",
                "end",
                iid=iid,
                values=(str(ref.page_index + 1), _CAT_KEY_TO_SHORT.get(ref.category, ref.category), ref.label),
            )
            self._legal_iid_to_ref[iid] = ref

    def _on_legal_tree_activated(self, _event=None) -> None:
        """Referans listesinden bir satır seçildiğinde ilgili PDF sayfasına atlar."""
        tv = getattr(self, "_legal_tree", None)
        if tv is None:
            return
        sel = tv.selection()
        if not sel:
            return
        ref = self._legal_iid_to_ref.get(sel[0])
        if ref is not None:
            self.jump_to_legal_reference(ref)

    def jump_to_legal_reference(self, ref: PdfLegalReference) -> bool:
        """Verilen hukuki referansın bulunduğu PDF sayfasına doğrudan atlar."""
        if ref is None or getattr(self, "_page_count", 0) <= 0:
            return False
        target_1 = max(1, min(int(self._page_count), int(ref.page_index) + 1))
        self.go_to_page(target_1)
        if getattr(self, "status_lbl", None) is not None:
            try:
                self.status_lbl.configure(text=f"⚖️ Sayfa {target_1} • {ref.label}")
            except tk.TclError:
                pass
        return True

    def copy_pdf_legal_summary(self) -> str:
        """Hukuki künye özetini panoya kopyalar ve döndürür."""
        if self._legal_analysis is None and getattr(self, "_engine", None) is not None:
            self._legal_analysis = analyze_pdf_legal_document(
                self._engine,
                getattr(self, "file_path", ""),
                ocr_texts=getattr(self, "_ocr_page_texts", None),
            )
        txt = format_pdf_legal_summary(self._legal_analysis, getattr(self, "file_path", ""))
        try:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.update_idletasks()
        except tk.TclError:
            pass
        if getattr(self, "status_lbl", None) is not None:
            try:
                self.status_lbl.configure(text="📋 Hukuki künye özeti panoya kopyalandı.")
            except tk.TclError:
                pass
        return txt
