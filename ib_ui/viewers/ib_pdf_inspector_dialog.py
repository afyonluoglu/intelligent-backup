"""PDF Belgeleri için 4 sekmeli Teknik Denetçi ve Belge Özellikleri penceresi (PdfInspectorDialog)."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Dict
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_pdf_inspector import (
    PdfInspectionReport,
    format_pdf_inspection_text,
    inspect_pdf_file,
)
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

_INSPECTOR_TABS = (
    ("meta", "Belge & Meta"),
    ("security", "Güvenlik & İmza"),
    ("fonts", "Fontlar"),
    ("components", "Bileşenler"),
)


class PdfInspectorDialog(ctk.CTkToplevel):
    """Açık PDF belgesinin meta, güvenlik/izin/imza, font ve bileşen bilgilerini 4 sekmede gösterir."""

    def __init__(self, parent, file_path: str, engine=None):
        """Teknik denetçi penceresini başlatır ve PDF analiz raporunu yükler."""
        super().__init__(parent)
        self.file_path = file_path
        self.report: PdfInspectionReport = inspect_pdf_file(file_path, engine=engine)
        self._tab_btns: Dict[str, ctk.CTkButton] = {}
        self._tab_frames: Dict[str, tk.Frame] = {}
        self._active_tab = "meta"

        self.title("🔍 PDF Teknik Denetçi ve Belge Özellikleri")
        self.geometry("800x620+190+85")
        self.minsize(660, 480)
        self.transient(parent)
        self.resizable(True, True)
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])

        self._build_ui()
        focus_child_dialog(self)

    def _build_ui(self) -> None:
        """Üst özet şeridi, 4 sekme düğmesi ve sekme içeriklerini oluşturur."""
        rep = self.report
        hdr = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
        hdr.pack(fill="x", padx=12, pady=(10, 6))

        fname = os.path.basename(rep.file_path) or "Belge.pdf"
        sz_txt = MTPService.format_file_size(rep.size_bytes) if rep.size_bytes else "-"
        ver_txt = rep.pdf_version or "-"
        ctk.CTkLabel(
            hdr,
            text=f"📕 {fname}  •  {ver_txt}  •  {rep.page_count} sayfa  •  {sz_txt}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#e2e8f0",
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=12, pady=8)

        ctk.CTkButton(
            hdr, text="Kapat (ESC)", width=96, height=28, fg_color="#37474f", command=self.destroy
        ).pack(side="right", padx=(4, 10), pady=7)
        ctk.CTkButton(
            hdr, text="Raporu Kopyala", width=116, height=28, fg_color="#2d3748", command=self.copy_full_report
        ).pack(side="right", padx=3, pady=7)
        ctk.CTkButton(
            hdr, text="SHA-256 Kopyala", width=124, height=28, fg_color="#1f538d", command=self.copy_sha256
        ).pack(side="right", padx=3, pady=7)

        tab_bar = ctk.CTkFrame(self, fg_color="#1e222a", corner_radius=6, height=34)
        tab_bar.pack(fill="x", padx=12, pady=(0, 6))
        tab_bar.pack_propagate(False)
        for col, (key, title) in enumerate(_INSPECTOR_TABS):
            tab_bar.grid_columnconfigure(col, weight=1)
            btn = ctk.CTkButton(
                tab_bar,
                text=title,
                width=10,
                height=26,
                corner_radius=4,
                font=ctk.CTkFont(size=11, weight="bold"),
                fg_color="#1f538d" if key == "meta" else "transparent",
                hover_color="#334155",
                command=lambda k=key: self.select_tab(k),
            )
            btn.grid(row=0, column=col, sticky="ew", padx=2, pady=4)
            self._tab_btns[key] = btn

        body = tk.Frame(self, bg="#151921")
        body.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        for key, _title in _INSPECTOR_TABS:
            self._tab_frames[key] = tk.Frame(body, bg="#151921")

        style = ttk.Style()
        style.configure(
            "PdfInsp.Treeview",
            font=("Segoe UI", 10),
            rowheight=24,
            background="#151921",
            fieldbackground="#151921",
            foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfInsp.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        self._build_meta_tab(self._tab_frames["meta"])
        self._build_security_tab(self._tab_frames["security"])
        self._build_fonts_tab(self._tab_frames["fonts"])
        self._build_components_tab(self._tab_frames["components"])
        self.select_tab("meta")

        self.status_lbl = ctk.CTkLabel(
            self,
            text=f"⚠️ {rep.error}" if rep.error else "Salt-okunur PDF teknik denetim tamamlandı.",
            font=ctk.CTkFont(size=11),
            text_color="#fca5a5" if rep.error else "#94a3b8",
            anchor="w",
        )
        self.status_lbl.pack(fill="x", padx=16, pady=(0, 8))

    def select_tab(self, tab_key: str) -> None:
        """Belirtilen denetçi sekmesini ('meta', 'security', 'fonts', 'components') etkinleştirir."""
        if tab_key not in self._tab_frames:
            return
        self._active_tab = tab_key
        for key, frame in self._tab_frames.items():
            if key == tab_key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        for key, btn in self._tab_btns.items():
            btn.configure(fg_color="#1f538d" if key == tab_key else "transparent")

    def _build_kv_tree(self, parent, col_a: str, col_b: str, rows) -> ttk.Treeview:
        """İki sütunlu anahtar-değer Treeview tablosu oluşturup satırlarla doldurur."""
        wrap = tk.Frame(parent, bg="#151921")
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        sy = ttk.Scrollbar(wrap, orient="vertical")
        sy.pack(side="right", fill="y")
        tree = ttk.Treeview(
            wrap,
            columns=("k", "v"),
            show="headings",
            style="PdfInsp.Treeview",
            selectmode="browse",
            yscrollcommand=sy.set,
        )
        tree.heading("k", text=col_a)
        tree.heading("v", text=col_b)
        tree.column("k", width=220, stretch=False, anchor="w")
        tree.column("v", width=500, stretch=True, anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        sy.config(command=tree.yview)
        for k, v in rows:
            tree.insert("", "end", values=(k, v))
        return tree

    def _build_meta_tab(self, parent) -> None:
        """Belge kimlik, boyut, SHA-256 ve meta verilerini gösteren sekmeyi oluşturur."""
        rep = self.report
        rows = [
            ("Dosya Adı", os.path.basename(rep.file_path) or "-"),
            ("Konum", rep.file_path or "-"),
            ("Dosya Boyutu", MTPService.format_file_size(rep.size_bytes) if rep.size_bytes else "-"),
            ("SHA-256 Özeti", rep.file_sha256 or "-"),
            ("PDF Sürümü", rep.pdf_version or "-"),
            ("Sayfa Sayısı", str(rep.page_count)),
            ("Kağıt Boyutu", rep.paper_summary or "-"),
            ("Taralı Belge mi?", "Evet (Metin katmansız / OCR adayı)" if rep.is_scanned else "Hayır (Metin katmanlı)"),
            ("Başlık", rep.title or "-"),
            ("Yazar", rep.author or "-"),
            ("Konu", rep.subject or "-"),
            ("Anahtar Kelimeler", rep.keywords or "-"),
            ("Oluşturucu Yazılım", rep.creator or "-"),
            ("PDF Üreticisi", rep.producer or "-"),
            ("Oluşturma Tarihi", rep.creation_date or "-"),
            ("Değiştirme Tarihi", rep.mod_date or "-"),
        ]
        self.meta_tree = self._build_kv_tree(parent, "Özellik", "Değer", rows)

    def _build_security_tab(self, parent) -> None:
        """Riskli eylem uyarısı, şifreleme, izinler ve dijital imzaları gösteren sekmeyi oluşturur."""
        rep = self.report
        if rep.risks:
            risk_bg, risk_fg = "#451a03", "#fde68a"
            risk_txt = "⚠️ Riskli Eylem Tespit Edildi: " + "  •  ".join(f"{r.kind} ({r.severity})" for r in rep.risks)
        else:
            risk_bg, risk_fg = "#064e3b", "#a7f3d0"
            risk_txt = "✅ Güvenlik Taraması Temiz: JavaScript, Launch veya OpenAction eylemi bulunmadı."

        tk.Label(
            parent, text=risk_txt, bg=risk_bg, fg=risk_fg, font=("Segoe UI", 10, "bold"),
            anchor="w", justify="left", wraplength=740, padx=10, pady=8,
        ).pack(fill="x", padx=6, pady=(6, 4))

        rows = [("Şifreleme Durumu", rep.encryption_method)]
        for perm_label, allowed in rep.permissions.items():
            rows.append((perm_label, "✅ İzinli" if allowed else "🚫 Kısıtlı"))
        if rep.signatures:
            for idx, sig in enumerate(rep.signatures, start=1):
                parts = [sig.status_summary]
                if sig.signer_name:
                    parts.append(f"İmzalayan: {sig.signer_name}")
                if sig.issuer_name:
                    parts.append(f"Sağlayıcı: {sig.issuer_name}")
                if sig.signing_time:
                    parts.append(f"Tarih: {sig.signing_time}")
                if sig.reason:
                    parts.append(f"Neden: {sig.reason}")
                if sig.subfilter:
                    parts.append(f"Tür: {sig.subfilter}")
                rows.append((f"Dijital İmza #{idx} ({sig.field_name})", "  •  ".join(parts)))
        else:
            rows.append(("Dijital İmza (PAdES)", "Bulunmadı"))
        self.security_tree = self._build_kv_tree(parent, "Güvenlik / İzin / İmza", "Durum", rows)

    def _build_fonts_tab(self, parent) -> None:
        """PDF belgesinde kullanılan ve gömülü olan fontları listeleyen sekmeyi oluşturur."""
        wrap = tk.Frame(parent, bg="#151921")
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        sy = ttk.Scrollbar(wrap, orient="vertical")
        sy.pack(side="right", fill="y")
        cols = ("name", "type", "encoding", "embedded", "subset", "pages")
        tree = ttk.Treeview(
            wrap, columns=cols, show="headings", style="PdfInsp.Treeview", selectmode="browse", yscrollcommand=sy.set
        )
        for cid, title, w, anc in (
            ("name", "Font Adı", 260, "w"),
            ("type", "Tür", 95, "center"),
            ("encoding", "Kodlama", 120, "center"),
            ("embedded", "Gömülü", 80, "center"),
            ("subset", "Alt Küme", 80, "center"),
            ("pages", "Sayfa", 70, "center"),
        ):
            tree.heading(cid, text=title)
            tree.column(cid, width=w, anchor=anc, stretch=(cid == "name"))
        tree.pack(side="left", fill="both", expand=True)
        sy.config(command=tree.yview)
        for f in self.report.fonts:
            tree.insert(
                "", "end",
                values=(f.name, f.font_type, f.encoding, "Evet" if f.embedded else "Hayır", "Evet" if f.subset else "Hayır", str(f.page_count)),
            )
        if not self.report.fonts:
            tree.insert("", "end", values=("Gömülü veya kullanılan font bilgisi bulunamadı.", "-", "-", "-", "-", "-"))
        self.fonts_tree = tree

    def _build_components_tab(self, parent) -> None:
        """Görsel, ek dosya, açıklama, form ve bağlantı sayılarını gösteren sekmeyi oluşturur."""
        rep = self.report
        rows = [
            ("Gömülü Görseller", f"{rep.image_count} adet ({MTPService.format_file_size(rep.image_total_bytes)})"),
            ("Gömülü Ek Dosyalar", f"{rep.embedded_file_count} adet ({MTPService.format_file_size(rep.embedded_file_total_bytes)})"),
            ("Açıklamalar / Yorumlar", f"{rep.annotation_count} adet"),
            ("Form Alanları", f"{rep.form_field_count} adet"),
            ("Bağlantılar (Link)", f"{rep.link_count} adet"),
            ("İçindekiler (TOC) Başlığı", f"{rep.toc_count} adet"),
            ("Benzersiz Font Sayısı", f"{len(rep.fonts)} adet"),
            ("Dijital İmza Alanı", f"{len(rep.signatures)} adet"),
        ]
        self.components_tree = self._build_kv_tree(parent, "Bileşen Türü", "Adet / Boyut", rows)

    def copy_sha256(self) -> str:
        """Belgenin SHA-256 özetini sistem panosuna kopyalar."""
        digest = str(self.report.file_sha256 or "")
        if not digest:
            return ""
        try:
            self.clipboard_clear()
            self.clipboard_append(digest)
            self.update_idletasks()
            self.status_lbl.configure(text="📋 SHA-256 özeti panoya kopyalandı.")
        except tk.TclError:
            pass
        return digest

    def copy_full_report(self) -> str:
        """Teknik denetim raporunun özet metnini sistem panosuna kopyalar."""
        txt = format_pdf_inspection_text(self.report)
        try:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.update_idletasks()
            self.status_lbl.configure(text="📋 Teknik denetim raporu panoya kopyalandı.")
        except tk.TclError:
            pass
        return txt
