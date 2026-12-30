"""Word (.docx/.docm) Belgeleri için OOXML Meta Veri, Güvenlik ve Font Eşleştirme Denetçi Penceresi."""

from typing import List, Optional, Tuple
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_docx_inspector import DocxInspectionReport, inspect_docx_file
from ib_core.ib_mtp_service import MTPService
from ib_ui.viewers.ib_docx_border_helpers import inspect_docx_font_resolution


class DocxInspectorDialog(ctk.CTkToplevel):
    """Açık Word belgesinin OOXML meta verilerini, SHA-256 güvenlik özetini ve font eşleştirmesini gösterir."""

    def __init__(self, parent, file_path: str, doc=None):
        """Belge Özellikleri ve Teknik Denetçi penceresini oluşturur ve verileri doldurur."""
        super().__init__(parent)
        self.parent_viewer = parent
        self.file_path = file_path
        self.report: DocxInspectionReport = inspect_docx_file(file_path, doc=doc)
        self._font_rows: List[Tuple[str, str, str]] = []

        self.title("🔍 Belge Özellikleri ve Teknik Denetçi")
        self.geometry("760x620+200+90")
        self.minsize(640, 480)
        self.transient(parent)
        self.resizable(True, True)
        # self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])
        self.lift()
        self.after(25, lambda: (self.lift(), self.focus_force()) if self.winfo_exists() else None)

        self._build_ui()

    def _build_kv_rows(self, container, rows: List[Tuple[str, str]]) -> None:
        """Verilen (alan_adı, değer) çiftlerini okunaklı kart satırları olarak çizer."""
        for label_txt, value_txt in rows:
            row = ctk.CTkFrame(container, fg_color="#1f2733", corner_radius=6)
            row.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                row,
                text=label_txt,
                width=210,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#93c5fd",
                anchor="w",
            ).pack(side="left", padx=(10, 8), pady=6)
            ctk.CTkLabel(
                row,
                text=value_txt or "—",
                font=ctk.CTkFont(size=12),
                text_color="#e2e8f0",
                anchor="w",
                wraplength=460,
                justify="left",
            ).pack(side="left", fill="x", expand=True, padx=(0, 10), pady=6)

    def _copy_sha256(self) -> None:
        """SHA-256 özet değerini panoya kopyalar."""
        sha = self.report.sha256 or ""
        if not sha:
            return
        self.clipboard_clear()
        self.clipboard_append(sha)
        if getattr(self, "_sha_status_lbl", None) is not None:
            self._sha_status_lbl.configure(text="📋 SHA-256 panoya kopyalandı")

    def _build_ui(self) -> None:
        """Üç sekmeli (OOXML Meta, Dosya & Güvenlik, Font Eşleştirme) denetçi arayüzünü oluşturur."""
        r = self.report
        if r.error:
            ctk.CTkLabel(
                self, text=f"⚠️ {r.error}", font=ctk.CTkFont(size=13, weight="bold"), text_color="#fca5a5"
            ).pack(padx=16, pady=18)
            ctk.CTkButton(self, text="Kapat (ESC)", width=120, command=self.destroy).pack(pady=10)
            return

        tabs = ctk.CTkTabview(self, fg_color="#171d26", segmented_button_selected_color="#2563eb")
        tabs.pack(fill="both", expand=True, padx=12, pady=(10, 6))
        tab_meta = tabs.add("📋 OOXML Meta Verileri")
        tab_sec = tabs.add("🛡️ Dosya & Güvenlik Özeti")
        tab_fonts = tabs.add("🔤 Font Eşleştirme")

        meta_scroll = ctk.CTkScrollableFrame(tab_meta, fg_color="transparent")
        meta_scroll.pack(fill="both", expand=True)
        meta_rows = [
            ("Başlık (Title)", r.title),
            ("Konu (Subject)", r.subject),
            ("Anahtar Kelimeler", r.keywords),
            ("Yazar (Creator)", r.author),
            ("Son Değiştiren", r.last_modified_by),
            ("Oluşturma Tarihi", r.created),
            ("Son Değiştirme Tarihi", r.modified),
            ("Revizyon No", r.revision),
            ("Sayfa Sayısı", f"{r.pages:,}" if r.pages > 0 else "Belirtilmemiş"),
            ("Kelime Sayısı", f"{r.words:,}"),
            ("Karakter (Boşluksuz)", f"{r.chars_no_spaces:,}"),
            ("Karakter (Boşluklu)", f"{r.chars_with_spaces:,}"),
            ("Paragraf / Tablo / Görsel", f"{r.paragraphs:,} paragraf  •  {r.tables} tablo  •  {r.images} görsel"),
        ]
        self._build_kv_rows(meta_scroll, meta_rows)

        sec_scroll = ctk.CTkScrollableFrame(tab_sec, fg_color="transparent")
        sec_scroll.pack(fill="both", expand=True)
        sec_rows = [
            ("Tam Dosya Yolu", r.file_path),
            ("Dosya Boyutu", f"{MTPService.format_file_size(r.size_bytes)} ({r.size_bytes:,} bayt)"),
            ("SHA-256 Özeti", r.sha256),
            ("İzlenen Değişiklik (Track Changes)", "⚠️ Var" if r.has_tracked_changes else "✅ Yok (Temiz)"),
            ("Yorumlar (Comments)", f"💬 Var ({r.comment_count} adet)" if r.has_comments else "✅ Yok"),
            ("Gömülü OLE Nesneleri", f"📎 Var ({r.ole_count} öğe)" if r.has_ole_objects else "✅ Yok"),
            ("Makro / VBA Durumu", "⚠️ Makro / VBA Tespit Edildi (.docm / vbaProject.bin)" if r.has_macros else "✅ Makrosuz (Güvenli)"),
        ]
        self._build_kv_rows(sec_scroll, sec_rows)
        sha_bar = ctk.CTkFrame(sec_scroll, fg_color="transparent")
        sha_bar.pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkButton(
            sha_bar, text="📋 SHA-256 Kopyala", width=150, height=28, fg_color="#2563eb", command=self._copy_sha256
        ).pack(side="left")
        self._sha_status_lbl = ctk.CTkLabel(sha_bar, text="", font=ctk.CTkFont(size=12), text_color="#86efac")
        self._sha_status_lbl.pack(side="left", padx=10)

        font_wrap = tk.Frame(tab_fonts, bg="#171d26")
        font_wrap.pack(fill="both", expand=True, padx=4, pady=4)
        style = ttk.Style(font_wrap)
        from ib_ui.explorer.ib_table_style import (
            compute_table_rowheight, get_table_body_font, get_table_heading_font, register_treeview_style,
        )
        register_treeview_style("DocxFont.Treeview")
        style.configure(
            "DocxFont.Treeview",
            background="#1d2430",
            foreground="#e2e8f0",
            fieldbackground="#1d2430",
            rowheight=compute_table_rowheight(),
            font=get_table_body_font(),
        )
        style.configure("DocxFont.Treeview.Heading", background="#283142", foreground="#f8fafc", font=get_table_heading_font())
        scroll = ttk.Scrollbar(font_wrap)
        scroll.pack(side="right", fill="y")
        self.font_tree = ttk.Treeview(
            font_wrap,
            columns=("doc_font", "resolved", "source"),
            show="headings",
            style="DocxFont.Treeview",
            yscrollcommand=scroll.set,
        )
        scroll.config(command=self.font_tree.yview)
        self.font_tree.heading("doc_font", text="Belgedeki Yazı Tipi")
        self.font_tree.heading("resolved", text="Eşlenen Font")
        self.font_tree.heading("source", text="Kaynak Türü")
        self.font_tree.column("doc_font", width=230, anchor="w")
        self.font_tree.column("resolved", width=230, anchor="w")
        self.font_tree.column("source", width=180, anchor="w")
        self.font_tree.pack(side="left", fill="both", expand=True)

        for raw_fam in (r.font_families or ["Segoe UI"]):
            resolved, source = inspect_docx_font_resolution(raw_fam, widget=self)
            row_tuple = (raw_fam, resolved, source)
            self._font_rows.append(row_tuple)
            self.font_tree.insert("", "end", values=row_tuple)

        ctk.CTkButton(
            self, text="Kapat (ESC)", width=120, height=30, fg_color="#1f538d", command=self.destroy
        ).pack(pady=(4, 12))
