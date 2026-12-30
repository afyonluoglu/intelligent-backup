"""UDF (.udf) okuyucu için KVKK uyumlu salt-okunur maskeleme penceresi ve Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional
import customtkinter as ctk

from ib_core.ib_udf_redactor import (
    RedactionOptions,
    RedactionResult,
    format_redaction_report,
    redact_udf_document,
)
from ib_core.ib_udf_pdf_export import export_udf_to_pdf
from ib_ui.viewers.ib_kvkk_redaction_dialog import KvkkRedactionDialog
from ib_ui.viewers.ib_udf_viewer_helpers import export_udf_as_html, export_udf_as_txt

UdfRedactionDialog = KvkkRedactionDialog


class UdfRedactionMixin:
    """UdfViewerDialog için KVKK maskeli önizleme, panoya kopyalama ve HTML/TXT dışa aktarma sağlar."""

    def _init_udf_redaction_state(self) -> None:
        """Maskeleme önizleme durumunu ve varsayılan seçenekleri başlatır."""
        self._redaction_active = False
        self._redaction_options = RedactionOptions()
        self._redaction_result: Optional[RedactionResult] = None
        self._redacted_source_id = 0
        self._redaction_btn = None
        self._redaction_dialog = None

    def _build_redaction_button(self, toolbar) -> None:
        """Üst araç çubuğuna KVKK maskeleme düğmesini ekler."""
        self._redaction_btn = ctk.CTkButton(
            toolbar,
            text="🛡️ KVKK",
            width=74,
            height=30,
            fg_color="#2d3748",
            hover_color="#9a3412",
            command=self.open_redaction_dialog,
        )
        self._redaction_btn.pack(side="left", padx=(0, 4), pady=7)

    def _get_active_render_document(self):
        """Maskeleme önizlemesi açıksa maskelenmiş kopyayı, değilse orijinal belgeyi döndürür."""
        if not getattr(self, "_redaction_active", False):
            return self._doc
        if self._redaction_result is None or self._redacted_source_id != id(self._doc):
            self._redaction_result = redact_udf_document(self._doc, self._redaction_options)
            self._redacted_source_id = id(self._doc)
        return self._redaction_result.redacted_doc or self._doc

    def open_redaction_dialog(self) -> KvkkRedactionDialog:
        """Ortak KVKK maskeleme ayar ve dışa aktarma penceresini UDF modunda modeless olarak açar."""
        existing = getattr(self, "_redaction_dialog", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass
        dlg = KvkkRedactionDialog(self, mode="udf")
        self._redaction_dialog = dlg

        def _on_destroy(event=None) -> None:
            if event is not None and event.widget is not dlg:
                return
            if getattr(self, "_redaction_dialog", None) is dlg:
                self._redaction_dialog = None

        try:
            dlg.bind("<Destroy>", _on_destroy, add="+")
        except tk.TclError:
            pass
        return dlg

    def apply_redaction_preview(self, options: Optional[RedactionOptions] = None) -> RedactionResult:
        """Maskeli önizlemeyi orijinal dosyaya dokunmadan okuyucu ekranında etkinleştirir."""
        if options is not None:
            self._redaction_options = options
        res = redact_udf_document(self._doc, self._redaction_options)
        self._redaction_result = res
        self._redacted_source_id = id(self._doc)
        self._redaction_active = True
        if self._redaction_btn is not None:
            self._redaction_btn.configure(text="🛡️ Maskeli", fg_color="#9a3412")
        self._render_document_content()
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"🛡️ {format_redaction_report(res)}")
        return res

    def clear_redaction_preview(self) -> None:
        """Maskeli önizlemeyi kapatıp orijinal belge görünümüne geri döner."""
        self._redaction_active = False
        self._redaction_result = None
        self._redacted_source_id = 0
        if self._redaction_btn is not None:
            self._redaction_btn.configure(text="🛡️ KVKK", fg_color="#2d3748")
        self._render_document_content()
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=self._base_status_text)

    def _compute_redaction(self, options: Optional[RedactionOptions] = None) -> RedactionResult:
        """Verilen veya aktif seçeneklerle belge üzerinde KVKK maskelemesi hesaplar."""
        opts = options if options is not None else self._redaction_options
        return redact_udf_document(self._doc, opts)

    def copy_redacted_text(self, options: Optional[RedactionOptions] = None) -> str:
        """Maskelenmiş belge metnini panoya kopyalar ve döndürür."""
        res = self._compute_redaction(options)
        try:
            self.clipboard_clear()
            self.clipboard_append(res.redacted_text)
            self.update_idletasks()
        except tk.TclError:
            pass
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"📋 Maskeli metin kopyalandı ({res.total_replacements} eşleşme).")
        return res.redacted_text

    def export_redacted_html(self, options: Optional[RedactionOptions] = None, dest_path: str = "") -> str:
        """Maskelenmiş belgeyi çevrimdışı HTML (.html) dosyası olarak kaydeder."""
        dest = dest_path
        if not dest:
            stem = os.path.splitext(os.path.basename(self.file_path))[0] or "udf_belgesi"
            dest = filedialog.asksaveasfilename(
                parent=self,
                title="Maskeli HTML Olarak Kaydet",
                defaultextension=".html",
                initialfile=f"{stem}_maskeli.html",
                filetypes=[("HTML Belgesi", "*.html")],
            )
        if not dest:
            return ""
        res = self._compute_redaction(options)
        fname = os.path.basename(self.file_path) or "UDF Belgesi"
        try:
            export_udf_as_html(res.redacted_doc, dest, title=f"{fname} (KVKK Maskeli)")
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"💾 Maskeli HTML kaydedildi: {os.path.basename(dest)}")
        return dest

    def export_redacted_txt(self, options: Optional[RedactionOptions] = None, dest_path: str = "") -> str:
        """Maskelenmiş belgeyi düz metin (.txt) dosyası olarak kaydeder."""
        dest = dest_path
        if not dest:
            stem = os.path.splitext(os.path.basename(self.file_path))[0] or "udf_belgesi"
            dest = filedialog.asksaveasfilename(
                parent=self,
                title="Maskeli TXT Olarak Kaydet",
                defaultextension=".txt",
                initialfile=f"{stem}_maskeli.txt",
                filetypes=[("Metin Dosyası", "*.txt")],
            )
        if not dest:
            return ""
        res = self._compute_redaction(options)
        try:
            export_udf_as_txt(res.redacted_doc, dest)
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"💾 Maskeli TXT kaydedildi: {os.path.basename(dest)}")
        return dest

    def export_redacted_pdf(self, options: Optional[RedactionOptions] = None, dest_path: str = "") -> str:
        """Maskelenmiş belgeyi doğrudan seçilebilir/aranabilir A4 PDF dosyası olarak kaydeder."""
        dest = dest_path
        stem = os.path.splitext(os.path.basename(self.file_path))[0] or "udf_belgesi"
        if not dest:
            dest = filedialog.asksaveasfilename(
                parent=self,
                title="Maskeli PDF Olarak Kaydet",
                defaultextension=".pdf",
                initialfile=f"{stem}_maskeli.pdf",
                filetypes=[("PDF Belgesi", "*.pdf")],
            )
        if not dest:
            return ""
        res = self._compute_redaction(options)
        ok, page_count, err = export_udf_to_pdf(res.redacted_doc, dest, title=f"{stem} (KVKK Maskeli)")
        if not ok:
            messagebox.showerror("Dışa Aktarma Hatası", err, parent=self)
            return ""
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"📕 Maskeli PDF kaydedildi ({page_count} sayfa): {os.path.basename(dest)}")
        return dest
