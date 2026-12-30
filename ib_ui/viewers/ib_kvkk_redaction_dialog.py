"""UDF ve PDF okuyucuları için ortak KVKK maskeleme / anonimleştirme penceresi (KvkkRedactionDialog)."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

from ib_core.ib_udf_redactor import RedactionOptions, format_redaction_report
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


class KvkkRedactionDialog(ctk.CTkToplevel):
    """Hem UdfViewerDialog (mode='udf') hem PdfViewerDialog (mode='pdf') için ortak KVKK maskeleme penceresi."""

    def __init__(self, viewer, mode: str = "udf"):
        """UDF veya PDF modunda KVKK maskeleme penceresini başlatır."""
        super().__init__(viewer)
        self.viewer = viewer
        self._mode = "pdf" if str(mode or "udf").strip().lower() == "pdf" else "udf"

        if self._mode == "pdf":
            self.title("🛡️ PDF KVKK Maskeleme / Anonimleştirme (True Redaction)")
            self.geometry("480x595")
            self.minsize(420, 540)
        else:
            self.title("🛡️ KVKK Maskeleme / Anonimleştirme")
            self.geometry("460x548")
            self.minsize(400, 495)

        self.transient(viewer)
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])

        opts = getattr(viewer, "_redaction_options", RedactionOptions())
        self.var_tckn = tk.BooleanVar(value=opts.mask_tckn)
        self.var_iban = tk.BooleanVar(value=opts.mask_iban)
        self.var_phone = tk.BooleanVar(value=opts.mask_phone)
        self.var_email = tk.BooleanVar(value=opts.mask_email)
        self.var_plate = tk.BooleanVar(value=opts.mask_plate)
        self.var_person_name = tk.BooleanVar(value=getattr(opts, "mask_person_name", True))
        self.var_show_labels = tk.BooleanVar(value=True)

        info_text = (
            "Salt-okunur: Orijinal .pdf dosyası kesinlikle değiştirilmez.\n"
            "Gizli metin PDF akışından fiziksel olarak silinip yeni *_maskeli.pdf kaydedilir."
            if self._mode == "pdf"
            else "Salt-okunur: Orijinal .udf dosyası kesinlikle değiştirilmez.\n"
            "Aynı hassas değer belge boyunca aynı etiketi ([TCKN-1] vb.) alır."
        )
        ctk.CTkLabel(
            self,
            text=info_text,
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8",
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 8))

        chk_frame = ctk.CTkFrame(self, fg_color="#1f242e", corner_radius=8)
        chk_frame.pack(fill="x", padx=16, pady=(0, 10))
        ctk.CTkCheckBox(chk_frame, text="T.C. Kimlik No (11 haneli doğrulamalı)", variable=self.var_tckn).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        ctk.CTkCheckBox(chk_frame, text="IBAN (TR — MOD-97 doğrulamalı)", variable=self.var_iban).pack(
            anchor="w", padx=12, pady=4
        )
        ctk.CTkCheckBox(chk_frame, text="Telefon Numarası", variable=self.var_phone).pack(
            anchor="w", padx=12, pady=4
        )
        ctk.CTkCheckBox(chk_frame, text="E-posta Adresi", variable=self.var_email).pack(
            anchor="w", padx=12, pady=4
        )
        ctk.CTkCheckBox(chk_frame, text="Araç Plakası", variable=self.var_plate).pack(
            anchor="w", padx=12, pady=4
        )
        bottom_pad = 4 if self._mode == "pdf" else 10
        ctk.CTkCheckBox(chk_frame, text="Ad Soyad (Otomatik — [AD-SOYAD-N])", variable=self.var_person_name).pack(
            anchor="w", padx=12, pady=(4, bottom_pad)
        )
        if self._mode == "pdf":
            ctk.CTkCheckBox(
                chk_frame,
                text="Siyah maske üzerine etiket yaz ([TCKN-1] vb.)",
                variable=self.var_show_labels,
            ).pack(anchor="w", padx=12, pady=(2, 10))

        ctk.CTkLabel(
            self,
            text="Özel Kelimeler / Sayılar (her satıra bir ifade; isteğe bağlı ifade:ETİKET):",
            font=ctk.CTkFont(size=11, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=16, pady=(2, 2))
        ctk.CTkLabel(
            self,
            text="Örn: 31469:REF → [REF]  •  etiketsiz yazılırsa [KİŞİ-1] olarak maskelenir.",
            font=ctk.CTkFont(size=10),
            text_color="#94a3b8",
            anchor="w",
        ).pack(fill="x", padx=16, pady=(0, 4))
        self.terms_box = ctk.CTkTextbox(self, height=84, font=ctk.CTkFont(size=12))
        self.terms_box.pack(fill="x", padx=16, pady=(0, 8))
        if opts.custom_terms:
            self.terms_box.insert("1.0", "\n".join(opts.custom_terms))

        self.result_lbl = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#fbbf24",
            wraplength=440,
            justify="left",
            anchor="w",
        )
        self.result_lbl.pack(fill="x", padx=16, pady=(0, 8))

        btn_grid = ctk.CTkFrame(self, fg_color="transparent")
        btn_grid.pack(fill="x", padx=16, pady=(0, 6))
        if self._mode == "pdf":
            self._build_pdf_buttons(btn_grid)
        else:
            self._build_udf_buttons(btn_grid)
        focus_child_dialog(self)

    def _build_udf_buttons(self, btn_grid) -> None:
        """UDF modu için önizleme, kopyalama, temizleme ve HTML/TXT düğmelerini kurar."""
        ctk.CTkButton(
            btn_grid,
            text="🛡️ Maskeli Önizlemeyi Uygula",
            fg_color="#9a3412",
            hover_color="#c2410c",
            command=self._on_apply,
        ).pack(fill="x", pady=(0, 6))

        row1 = ctk.CTkFrame(btn_grid, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(row1, text="📋 Maskeli Kopyala", fg_color="#1f538d", command=self._on_copy).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        ctk.CTkButton(row1, text="🔄 Maskeyi Kaldır", fg_color="#37474f", command=self._on_clear).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

        row2 = ctk.CTkFrame(btn_grid, fg_color="transparent")
        row2.pack(fill="x")
        ctk.CTkButton(row2, text="💾 Maskeli HTML...", fg_color="#2d3748", command=self._on_export_html).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        ctk.CTkButton(row2, text="📄 Maskeli TXT...", fg_color="#2d3748", command=self._on_export_txt).pack(
            side="left", fill="x", expand=True, padx=3
        )
        ctk.CTkButton(row2, text="📕 Maskeli PDF...", fg_color="#2d3748", command=self._on_export_pdf).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

    def _build_pdf_buttons(self, btn_grid) -> None:
        """PDF modu için True Redaction kaydetme, tarama, kopyalama ve TXT düğmelerini kurar."""
        ctk.CTkButton(
            btn_grid,
            text="🛡️ Maskeli PDF Kaydet (*_maskeli.pdf)...",
            fg_color="#9a3412",
            hover_color="#c2410c",
            command=self._on_save_pdf,
        ).pack(fill="x", pady=(0, 6))

        row1 = ctk.CTkFrame(btn_grid, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 6))
        ctk.CTkButton(row1, text="🔍 Hassas Verileri Tara (Önizle)", fg_color="#1f538d", command=self.run_scan).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        ctk.CTkButton(row1, text="📋 Maskeli Kopyala", fg_color="#2d3748", command=self._on_copy).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

        row2 = ctk.CTkFrame(btn_grid, fg_color="transparent")
        row2.pack(fill="x")
        ctk.CTkButton(row2, text="📄 Maskeli TXT...", fg_color="#2d3748", command=self._on_export_txt).pack(
            side="left", fill="x", expand=True, padx=(0, 3)
        )
        ctk.CTkButton(row2, text="Kapat (ESC)", fg_color="#37474f", command=self.destroy).pack(
            side="left", fill="x", expand=True, padx=(3, 0)
        )

    def collect_options(self) -> RedactionOptions:
        """Onay kutuları ve özel kelime kutusundan RedactionOptions nesnesi oluşturur."""
        raw_lines = self.terms_box.get("1.0", "end-1c").splitlines()
        terms = tuple(ln.strip() for ln in raw_lines if ln.strip())
        return RedactionOptions(
            mask_tckn=bool(self.var_tckn.get()),
            mask_iban=bool(self.var_iban.get()),
            mask_phone=bool(self.var_phone.get()),
            mask_email=bool(self.var_email.get()),
            mask_plate=bool(self.var_plate.get()),
            mask_person_name=bool(self.var_person_name.get()),
            custom_terms=terms,
        )

    def _collect_options(self) -> RedactionOptions:
        """Arayüzdeki maskeleme seçeneklerini collect_options üzerinden döndürür."""
        return self.collect_options()

    @staticmethod
    def _report_has_selectable_text(rep) -> bool:
        """Tarama raporunda sayfa başlıkları dışında seçilebilir metin olup olmadığını döndürür."""
        raw = str(getattr(rep, "redacted_text", "") or "")
        for line in raw.splitlines():
            s = line.strip()
            if s and not (s.startswith("=== Sayfa ") and s.endswith(" ===")):
                return True
        return False

    def run_scan(self):
        """PDF modunda diske yazmadan hassas veri taraması yapar ve özet etiketini günceller."""
        rep = self.viewer.analyze_pdf_kvkk(self.collect_options())
        if rep.ok:
            if rep.total_replacements == 0 and not self._report_has_selectable_text(rep):
                self.result_lbl.configure(
                    text="⚠️ Bu PDF seçilebilir metin katmanı içermiyor (taranmış veya çizim PDF olabilir).",
                    text_color="#fca5a5",
                )
            else:
                page_info = f" ({rep.pages_affected} sayfa)" if rep.pages_affected else ""
                self.result_lbl.configure(text=f"🔍 {rep.summary_text}{page_info}", text_color="#fbbf24")
        else:
            self.result_lbl.configure(text=f"⚠️ {rep.error}", text_color="#fca5a5")
        return rep

    def _on_save_pdf(self) -> None:
        """Kayıt yolu sorarak maskelenmiş PDF (True Redaction) dosyasını oluşturur."""
        stem = os.path.splitext(os.path.basename(str(getattr(self.viewer, "file_path", "") or "belge.pdf")))[0]
        dest = filedialog.asksaveasfilename(
            parent=self,
            title="Maskeli PDF Olarak Kaydet (True Redaction)",
            initialfile=f"{stem}_maskeli.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")],
        )
        if not dest:
            return
        rep = self.viewer.redact_pdf_with_options(
            dest,
            options=self.collect_options(),
            show_labels=bool(self.var_show_labels.get()),
        )
        if rep.ok:
            self.result_lbl.configure(
                text=f"💾 {os.path.basename(dest)} kaydedildi — {rep.summary_text} ({rep.redacted_rect_count} maske alanı)",
                text_color="#86efac",
            )
            messagebox.showinfo(
                "KVKK PDF Maskeleme",
                f"Maskeli PDF oluşturuldu:\n{dest}\n\n{rep.summary_text}\nEtkilenen sayfa: {rep.pages_affected}",
                parent=self,
            )
        else:
            self.result_lbl.configure(text=f"⚠️ {rep.error}", text_color="#fca5a5")
            messagebox.showerror("KVKK Maskeleme Hatası", rep.error, parent=self)

    def _on_apply(self) -> None:
        """Maskeli önizlemeyi görüntüleyiciye uygular ve rapor özetini gösterir."""
        res = self.viewer.apply_redaction_preview(self.collect_options())
        self.result_lbl.configure(text=format_redaction_report(res))

    def _on_clear(self) -> None:
        """Görüntüleyicideki maskeleme önizlemesini kaldırır."""
        self.viewer.clear_redaction_preview()
        self.result_lbl.configure(text="Maskeleme önizlemesi kaldırıldı.")

    def _on_copy(self) -> None:
        """Maskelenmiş metni panoya kopyalar ve durum etiketini günceller."""
        self.viewer.copy_redacted_text(self.collect_options())
        self.result_lbl.configure(text="📋 Maskeli metin panoya kopyalandı.", text_color="#fbbf24")

    def _on_export_html(self) -> None:
        """Maskelenmiş içeriği HTML olarak dışa aktarır."""
        saved = self.viewer.export_redacted_html(self.collect_options())
        if saved:
            self.result_lbl.configure(text=f"💾 Kaydedildi: {os.path.basename(saved)}")

    def _on_export_txt(self) -> None:
        """Maskelenmiş içeriği TXT olarak dışa aktarır."""
        saved = self.viewer.export_redacted_txt(self.collect_options())
        if saved:
            self.result_lbl.configure(text=f"💾 Kaydedildi: {os.path.basename(saved)}")

    def _on_export_pdf(self) -> None:
        """Maskelenmiş içeriği PDF olarak dışa aktarır."""
        saved = self.viewer.export_redacted_pdf(self.collect_options())
        if saved:
            self.result_lbl.configure(text=f"📕 Kaydedildi: {os.path.basename(saved)}", text_color="#86efac")
