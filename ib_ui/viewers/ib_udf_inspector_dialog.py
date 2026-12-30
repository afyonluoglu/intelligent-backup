"""UDF (.udf) Belgeleri için Gelişmiş Teknik Denetçi (SHA-256, ZIP, e-imza, properties, font kontrolü)."""

from dataclasses import dataclass, field
import hashlib
import os
import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Tuple
import zipfile
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_udf_parser import UdfParagraph, UdfTable, parse_udf_document
from ib_ui.viewers.ib_docx_border_helpers import inspect_docx_font_resolution
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


@dataclass
class UdfZipMemberInfo:
    """UDF (.udf) ZIP arşivi içindeki tek bir üyenin boyut özetidir."""

    name: str
    size_bytes: int = 0
    compressed_bytes: int = 0


@dataclass
class UdfInspectionReport:
    """UDF dosyasının teknik denetim, bütünlük, e-imza, arşiv ve font bilgilerini taşır."""

    file_path: str = ""
    size_bytes: int = 0
    file_sha256: str = ""
    content_xml_sha256: str = ""
    format_id: str = ""
    word_count: int = 0
    paragraph_count: int = 0
    table_count: int = 0
    image_count: int = 0
    is_signed: bool = False
    signature_summary: str = ""
    signers_lines: List[str] = field(default_factory=list)
    properties: Dict[str, str] = field(default_factory=dict)
    zip_members: List[UdfZipMemberInfo] = field(default_factory=list)
    font_families: List[str] = field(default_factory=list)
    error: str = ""


def _collect_font_families(doc) -> List[str]:
    """Belgedeki paragraf, tablo ve stillerde kullanılan benzersiz yazı tipi ailelerini toplar."""
    seen = set()
    ordered: List[str] = []

    def _add(raw_name: str) -> None:
        name = str(raw_name or "").strip()
        if not name:
            return
        low = name.lower()
        if low not in seen:
            seen.add(low)
            ordered.append(name)

    def _walk_para(p: UdfParagraph) -> None:
        for r in (getattr(p, "runs", ()) or ()):
            _add(getattr(r, "family", ""))

    for elem in (getattr(doc, "elements", ()) or ()):
        if isinstance(elem, UdfParagraph):
            _walk_para(elem)
        elif isinstance(elem, UdfTable):
            for row in (getattr(elem, "rows", ()) or ()):
                for cell_paras in row:
                    for cp in (cell_paras or ()):
                        _walk_para(cp)

    for st_info in (getattr(doc, "styles", {}) or {}).values():
        if isinstance(st_info, dict):
            _add(st_info.get("family", ""))

    return ordered or ["Times New Roman"]


def inspect_udf_file(file_path: str, doc=None) -> UdfInspectionReport:
    """Verilen .udf dosyasını SHA-256, ZIP üyeleri, properties, e-imza ve font açısından denetler."""
    norm = os.path.normpath(str(file_path or "")) if file_path else ""
    if not norm or not os.path.isfile(norm):
        return UdfInspectionReport(file_path=norm, error="UDF dosyası diskte bulunamadı.")

    rep = UdfInspectionReport(file_path=norm)
    try:
        rep.size_bytes = os.path.getsize(norm)
        with open(norm, "rb") as fh:
            raw_bytes = fh.read()
        rep.file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    except OSError as exc:
        rep.error = f"Dosya okunamadı: {exc}"
        return rep

    try:
        with zipfile.ZipFile(norm, "r") as zf:
            for info in zf.infolist():
                rep.zip_members.append(
                    UdfZipMemberInfo(
                        name=info.filename,
                        size_bytes=int(info.file_size or 0),
                        compressed_bytes=int(info.compress_size or 0),
                    )
                )
                if info.filename.lower() == "content.xml" and not rep.content_xml_sha256:
                    rep.content_xml_sha256 = hashlib.sha256(zf.read(info.filename)).hexdigest()
    except zipfile.BadZipFile:
        rep.error = "Geçersiz veya bozuk UDF (.udf) ZIP arşivi."
        return rep

    udf_doc = doc if doc is not None else parse_udf_document(norm, include_rich=True)
    if udf_doc is not None:
        rep.format_id = str(getattr(udf_doc, "format_id", "") or "")
        rep.word_count = int(getattr(udf_doc, "word_count", 0) or 0)
        rep.paragraph_count = int(getattr(udf_doc, "paragraph_count", 0) or 0)
        rep.table_count = int(getattr(udf_doc, "table_count", 0) or 0)
        rep.image_count = int(getattr(udf_doc, "image_count", 0) or 0)
        rep.is_signed = bool(getattr(udf_doc, "is_signed", False))
        rep.properties = dict(getattr(udf_doc, "properties", {}) or {})
        rep.font_families = _collect_font_families(udf_doc)

        sig_rep = getattr(udf_doc, "signature_report", None)
        if sig_rep is not None and sig_rep.has_signature:
            rep.signature_summary = str(sig_rep.status_summary or "E-İmzalı")
            for idx, signer in enumerate(getattr(sig_rep, "signers", ()) or (), start=1):
                s_name = signer.signer_name or "Bilinmeyen"
                issuer = signer.issuer_name or ""
                dt_txt = signer.signing_time or signer.timestamp_time or ""
                parts = [f"İmzalayan #{idx}: {s_name}"]
                if issuer:
                    parts.append(f"Sağlayıcı: {issuer}")
                if dt_txt:
                    parts.append(f"Tarih: {dt_txt}")
                rep.signers_lines.append("  •  ".join(parts))
        elif rep.is_signed:
            rep.signature_summary = "E-İmzalı (sign.sgn mevcut)"
        else:
            rep.signature_summary = "İmzasız Belge"

    return rep


class UdfInspectorDialog(ctk.CTkToplevel):
    """Açık UDF belgesinin özelliklerini, SHA-256 özetlerini, ZIP üyelerini ve font durumunu gösterir."""

    def __init__(self, parent, file_path: str, doc=None):
        super().__init__(parent)
        self.file_path = file_path
        self.report: UdfInspectionReport = inspect_udf_file(file_path, doc=doc)
        self._font_rows: List[Tuple[str, str, str]] = []

        self.title("🔍 UDF Teknik Denetçi ve Belge Özellikleri")
        self.geometry("780x620+190+85")
        self.minsize(640, 480)
        self.transient(parent)
        self.resizable(True, True)
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])
        self._build_ui()
        focus_child_dialog(self)

    def _build_kv_rows(self, container, rows: List[Tuple[str, str]]) -> None:
        """Verilen kapsayıcıya anahtar-değer bilgi satırlarını kart biçiminde ekler."""
        for label_txt, value_txt in rows:
            row = ctk.CTkFrame(container, fg_color="#1f2733", corner_radius=6)
            row.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(
                row, text=label_txt, width=210, font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#93c5fd", anchor="w",
            ).pack(side="left", padx=(10, 8), pady=6)
            ctk.CTkLabel(
                row, text=value_txt or "—", font=ctk.CTkFont(size=12), text_color="#e2e8f0",
                anchor="w", wraplength=470, justify="left",
            ).pack(side="left", fill="x", expand=True, padx=(0, 10), pady=6)

    def _copy_sha256(self, which: str = "file") -> None:
        """Dosya veya content.xml SHA-256 özetini panoya kopyalar."""
        sha = self.report.file_sha256 if which == "file" else self.report.content_xml_sha256
        if not sha:
            return
        self.clipboard_clear()
        self.clipboard_append(sha)
        if getattr(self, "_sha_status_lbl", None) is not None:
            label = "Dosya SHA-256" if which == "file" else "content.xml SHA-256"
            self._sha_status_lbl.configure(text=f"📋 {label} panoya kopyalandı")

    def _build_ui(self) -> None:
        """Dört sekmeli UDF teknik denetçi arayüzünü oluşturur."""
        r = self.report
        if r.error:
            ctk.CTkLabel(
                self, text=f"⚠️ {r.error}", font=ctk.CTkFont(size=13, weight="bold"), text_color="#fca5a5"
            ).pack(padx=16, pady=18)
            ctk.CTkButton(self, text="Kapat (ESC)", width=120, command=self.destroy).pack(pady=10)
            return

        tabs = ctk.CTkTabview(self, fg_color="#171d26", segmented_button_selected_color="#2563eb")
        tabs.pack(fill="both", expand=True, padx=12, pady=(10, 6))
        tab_meta = tabs.add("📋 Belge & Özellikler")
        tab_sec = tabs.add("🛡️ Güvenlik & E-İmza")
        tab_zip = tabs.add("📦 ZIP Arşivi")
        tab_fonts = tabs.add("🔤 Font Denetimi")

        # 1. Belge & Özellikler
        meta_scroll = ctk.CTkScrollableFrame(tab_meta, fg_color="transparent")
        meta_scroll.pack(fill="both", expand=True)
        meta_rows = [
            ("Biçim Sürümü", f"UDF {r.format_id}" if r.format_id else "Bilinmiyor"),
            ("Kelime Sayısı", f"{r.word_count:,}"),
            ("Paragraf / Tablo / Görsel", f"{r.paragraph_count:,} paragraf  •  {r.table_count} tablo  •  {r.image_count} görsel"),
        ]
        for k, v in r.properties.items():
            meta_rows.append((f"Özellik: {k}", str(v)))
        self._build_kv_rows(meta_scroll, meta_rows)

        # 2. Güvenlik & E-İmza
        sec_scroll = ctk.CTkScrollableFrame(tab_sec, fg_color="transparent")
        sec_scroll.pack(fill="both", expand=True)
        sec_rows = [
            ("Tam Dosya Yolu", r.file_path),
            ("Dosya Boyutu", f"{MTPService.format_file_size(r.size_bytes)} ({r.size_bytes:,} bayt)"),
            ("Dosya SHA-256", r.file_sha256),
            ("content.xml SHA-256", r.content_xml_sha256 or "Bulunamadı"),
            ("Elektronik İmza Durumu", r.signature_summary),
        ]
        for idx, line in enumerate(r.signers_lines, start=1):
            sec_rows.append((f"Sertifika #{idx}", line))
        self._build_kv_rows(sec_scroll, sec_rows)

        sha_bar = ctk.CTkFrame(sec_scroll, fg_color="transparent")
        sha_bar.pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkButton(
            sha_bar, text="📋 Dosya SHA-256", width=155, height=28, fg_color="#2563eb",
            command=lambda: self._copy_sha256("file"),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            sha_bar, text="📋 content.xml SHA-256", width=180, height=28, fg_color="#1f538d",
            command=lambda: self._copy_sha256("xml"),
        ).pack(side="left")
        self._sha_status_lbl = ctk.CTkLabel(sha_bar, text="", font=ctk.CTkFont(size=11), text_color="#86efac")
        self._sha_status_lbl.pack(side="left", padx=10)

        # 3. ZIP Arşivi
        zip_wrap = tk.Frame(tab_zip, bg="#171d26")
        zip_wrap.pack(fill="both", expand=True, padx=4, pady=4)
        z_scroll = ttk.Scrollbar(zip_wrap)
        z_scroll.pack(side="right", fill="y")
        self.zip_tree = ttk.Treeview(
            zip_wrap, columns=("member", "orig", "comp"), show="headings", yscrollcommand=z_scroll.set
        )
        z_scroll.config(command=self.zip_tree.yview)
        self.zip_tree.heading("member", text="Arşiv Üyesi")
        self.zip_tree.heading("orig", text="Orijinal Boyut")
        self.zip_tree.heading("comp", text="Sıkıştırılmış Boyut")
        self.zip_tree.column("member", width=360, anchor="w")
        self.zip_tree.column("orig", width=150, anchor="e")
        self.zip_tree.column("comp", width=150, anchor="e")
        self.zip_tree.pack(side="left", fill="both", expand=True)
        for mem in r.zip_members:
            self.zip_tree.insert(
                "", "end",
                values=(
                    mem.name,
                    f"{MTPService.format_file_size(mem.size_bytes)} ({mem.size_bytes:,} B)",
                    f"{MTPService.format_file_size(mem.compressed_bytes)} ({mem.compressed_bytes:,} B)",
                ),
            )

        # 4. Font Denetimi
        font_wrap = tk.Frame(tab_fonts, bg="#171d26")
        font_wrap.pack(fill="both", expand=True, padx=4, pady=4)
        f_scroll = ttk.Scrollbar(font_wrap)
        f_scroll.pack(side="right", fill="y")
        self.font_tree = ttk.Treeview(
            font_wrap, columns=("doc_font", "resolved", "source"), show="headings", yscrollcommand=f_scroll.set
        )
        f_scroll.config(command=self.font_tree.yview)
        self.font_tree.heading("doc_font", text="Belgedeki Yazı Tipi")
        self.font_tree.heading("resolved", text="Windows Eşleşmesi")
        self.font_tree.heading("source", text="Durum / Kaynak")
        self.font_tree.column("doc_font", width=230, anchor="w")
        self.font_tree.column("resolved", width=230, anchor="w")
        self.font_tree.column("source", width=190, anchor="w")
        self.font_tree.pack(side="left", fill="both", expand=True)
        for raw_fam in (r.font_families or ["Times New Roman"]):
            resolved, source = inspect_docx_font_resolution(raw_fam, widget=self)
            row_t = (raw_fam, resolved, source)
            self._font_rows.append(row_t)
            self.font_tree.insert("", "end", values=row_t)

        ctk.CTkButton(
            self, text="Kapat (ESC)", width=120, height=30, fg_color="#1f538d", command=self.destroy
        ).pack(pady=(4, 12))
