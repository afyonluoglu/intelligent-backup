"""Şifre korumalı PDF belgeleri için parola giriş penceresi ve güvenli açılış yardımcısı."""

import os
import tkinter as tk
from typing import Callable, Optional
import customtkinter as ctk

from ib_core.ib_pdf_engine import PdfEngineDocument
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


class PdfPasswordDialog(ctk.CTkToplevel):
    """Şifreli PDF dosyasını salt-okunur açmak için parola soran ve doğrulayan iletişim penceresi."""

    def __init__(
        self,
        parent,
        file_path: str = "",
        verify_callback: Optional[Callable[[str], bool]] = None,
    ):
        """Parola penceresini dosya adı ve isteğe bağlı parola doğrulama işleviyle başlatır."""
        super().__init__(parent)
        self.file_path = str(file_path or "")
        self._verify_callback = verify_callback
        self.password: Optional[str] = None
        self._show_pw = False

        self.title("🔒 Şifreli PDF Belgesi")
        self.geometry("440x230")
        self.minsize(400, 220)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.bind("<Escape>", lambda _e: (self._on_cancel(), "break")[1])

        self._build_ui()
        focus_child_dialog(self, focus_widget=self.pw_entry)

    def _build_ui(self) -> None:
        """Bilgilendirme başlığı, maskeli parola kutusu, hata etiketi ve eylem düğmelerini oluşturur."""
        fname = os.path.basename(self.file_path) if self.file_path else "PDF Belgesi"
        ctk.CTkLabel(
            self,
            text=f"🔒 {fname}",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#90caf9",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(16, 4))

        ctk.CTkLabel(
            self,
            text="Bu PDF belgesi parola ile korunuyor. Açmak için parolayı girin:",
            font=ctk.CTkFont(size=11),
            text_color="#cbd5e1",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 10))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 6))
        self.pw_entry = ctk.CTkEntry(row, show="•", height=32, placeholder_text="PDF parolası...")
        self.pw_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.pw_entry.bind("<Return>", lambda _e: (self._on_submit(), "break")[1])

        self.toggle_btn = ctk.CTkButton(
            row, text="👁️", width=36, height=32, fg_color="#37474f", hover_color="#455a64", command=self._toggle_show_password
        )
        self.toggle_btn.pack(side="right")

        self.error_lbl = ctk.CTkLabel(
            self, text="", font=ctk.CTkFont(size=11), text_color="#fca5a5", anchor="w"
        )
        self.error_lbl.pack(fill="x", padx=18, pady=(0, 10))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkButton(
            btns, text="Aç", width=96, height=30, fg_color="#1f538d", hover_color="#2a67ad", command=self._on_submit
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            btns, text="İptal (ESC)", width=106, height=30, fg_color="#37474f", hover_color="#455a64", command=self._on_cancel
        ).pack(side="right")

    def _toggle_show_password(self) -> None:
        """Parola giriş kutusundaki maskelemeyi açıp kapatır."""
        self._show_pw = not self._show_pw
        self.pw_entry.configure(show="" if self._show_pw else "•")

    def _on_submit(self) -> None:
        """Girilen parolayı boşluk ve isteğe bağlı doğrulama işleviyle kontrol edip onaylar."""
        pw = str(self.pw_entry.get() or "")
        if not pw:
            self.error_lbl.configure(text="⚠️ Lütfen bir parola girin.")
            return
        if callable(self._verify_callback):
            ok = False
            try:
                ok = bool(self._verify_callback(pw))
            except Exception:
                ok = False
            if not ok:
                self.error_lbl.configure(text="⚠️ Parola hatalı. Lütfen tekrar deneyin.")
                try:
                    self.pw_entry.select_range(0, "end")
                    self.pw_entry.focus_set()
                except tk.TclError:
                    pass
                return
        self.password = pw
        self.destroy()

    def _on_cancel(self) -> None:
        """Parola girişini iptal edip pencereyi kapatır."""
        self.password = None
        self.destroy()

    def wait_for_password(self) -> Optional[str]:
        """Pencere kapanana kadar bekler ve doğrulanan parolayı (iptalde None) döndürür."""
        try:
            self.wait_window(self)
        except tk.TclError:
            pass
        return self.password


def open_pdf_with_password_prompt(parent, file_path: str, **engine_kwargs) -> Optional[PdfEngineDocument]:
    """PDF belgesini açar; şifreli ise parola sorup doğruladıktan sonra açık motor nesnesini döndürür."""
    doc = PdfEngineDocument(file_path, **engine_kwargs)
    if not doc.needs_password:
        return doc
    dlg = PdfPasswordDialog(parent, file_path=file_path, verify_callback=doc.authenticate)
    pw = dlg.wait_for_password()
    if pw is None:
        doc.close()
        return None
    return doc
