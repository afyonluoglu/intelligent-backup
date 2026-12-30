"""UDF (.udf) elektronik imza, sertifika ve zaman damgası detay penceresi."""

import os
import tkinter as tk
import customtkinter as ctk

from ib_core.ib_udf_signature import UdfSignatureReport, format_signature_report_text
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

_STATUS_STYLES = {
    "verified": ("✅", "#1b3a24", "#86efac"),
    "digest_ok": ("✅", "#1b3a24", "#86efac"),
    "tampered": ("🚨", "#5c1616", "#fca5a5"),
    "crypto_mismatch": ("⚠️", "#422006", "#fde68a"),
    "unparseable": ("⚠️", "#422006", "#fde68a"),
    "unsigned": ("📄", "#2d3748", "#cbd5e1"),
}


class UdfSignatureDialog(ctk.CTkToplevel):
    """Açık UDF belgesinin sign.sgn sertifika, zaman damgası ve bütünlük denetim raporunu gösterir."""

    def __init__(self, parent, report: UdfSignatureReport, file_path: str = ""):
        """E-imza detay penceresini verilen rapor ve dosya yoluyla oluşturur."""
        super().__init__(parent)
        self.report = report or UdfSignatureReport()
        self.file_path = str(file_path or "")

        self.title("Elektronik İmza ve Zaman Damgası Detayları")
        self.geometry("680x560+240+110")
        self.minsize(560, 400)
        self.transient(parent)
        self.resizable(True, True)
        self.bind("<Escape>", lambda _e: (self.destroy(), "break")[1])

        self._build_ui()
        focus_child_dialog(self)

    def _build_ui(self) -> None:
        """Durum başlığı, belge SHA-256 özeti, imzacı kartları ve alt eylem çubuğunu yerleştirir."""
        rep = self.report
        icon, bg, fg = _STATUS_STYLES.get(rep.integrity_status, ("⚠️", "#422006", "#fde68a"))

        status_card = ctk.CTkFrame(self, fg_color=bg, corner_radius=8)
        status_card.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(
            status_card,
            text=f"{icon}  {rep.status_summary}",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=fg,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(10, 4))
        sub = os.path.basename(self.file_path) if self.file_path else "UDF Belgesi"
        ctk.CTkLabel(
            status_card,
            text=sub,
            font=ctk.CTkFont(size=11),
            text_color=fg,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 10))

        meta_card = ctk.CTkFrame(self, fg_color="#1f242e", corner_radius=8)
        meta_card.pack(fill="x", padx=14, pady=(0, 8))
        self._add_kv_row(meta_card, "Dosya Yolu:", self.file_path or "-")
        if rep.content_sha256:
            self._add_kv_row(meta_card, "content.xml SHA-256:", rep.content_sha256, mono=True)
        if rep.has_signature:
            self._add_kv_row(meta_card, "sign.sgn Boyutu:", f"{rep.sign_size_bytes:,} bayt")
            self._add_kv_row(meta_card, "Toplam İmzacı:", str(len(rep.signers)))
        if rep.error:
            self._add_kv_row(meta_card, "Uyarı / Hata:", rep.error, value_color="#fca5a5")

        body = ctk.CTkScrollableFrame(self, fg_color="#161b22", corner_radius=8)
        body.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        if not rep.signers:
            msg = (
                "Bu belgede ayrıştırılmış elektronik imza bilgisi bulunamadı."
                if rep.has_signature
                else "Bu UDF belgesi imzasızdır (sign.sgn dosyası içermiyor)."
            )
            ctk.CTkLabel(body, text=msg, font=ctk.CTkFont(size=12), text_color="#94a3b8").pack(pady=30)
        else:
            for idx, signer in enumerate(rep.signers, start=1):
                card = ctk.CTkFrame(body, fg_color="#1f242e", corner_radius=8)
                card.pack(fill="x", padx=6, pady=6)
                ctk.CTkLabel(
                    card,
                    text=f"✍️ İmzacı #{idx}: {signer.signer_name or '(Ad belirtilmemiş)'}",
                    font=ctk.CTkFont(size=13, weight="bold"),
                    text_color="#90caf9",
                    anchor="w",
                ).pack(fill="x", padx=12, pady=(8, 4))

                org_txt = " / ".join(x for x in (signer.organization, signer.org_unit, signer.title) if x)
                self._add_kv_row(card, "Kurum / Unvan:", org_txt or "-")
                if signer.serial_identifier:
                    self._add_kv_row(card, "Sicil / Kimlik No:", signer.serial_identifier)
                if signer.email:
                    self._add_kv_row(card, "E-Posta:", signer.email)
                self._add_kv_row(card, "Sertifika Sağlayıcı:", signer.issuer_name or "-")
                if signer.cert_serial_hex:
                    self._add_kv_row(card, "Sertifika Seri No:", signer.cert_serial_hex, mono=True)
                if signer.valid_from or signer.valid_to:
                    self._add_kv_row(card, "Geçerlilik:", f"{signer.valid_from or '?'}  →  {signer.valid_to or '?'}")
                self._add_kv_row(card, "Özet Algoritması:", signer.digest_algorithm or "-")
                self._add_kv_row(card, "İmza Zamanı:", signer.signing_time or "-")

                if signer.has_timestamp:
                    ts_val = signer.timestamp_time or "Mevcut"
                    if signer.timestamp_authority:
                        ts_val += f"  ({signer.timestamp_authority})"
                    self._add_kv_row(card, "Zaman Damgası:", ts_val, value_color="#86efac")
                else:
                    self._add_kv_row(card, "Zaman Damgası:", "Bulunamadı", value_color="#94a3b8")

                if signer.digest_matches is True:
                    self._add_kv_row(card, "İçerik Özeti:", "✅ Uyumlu (değiştirilmemiş)", value_color="#86efac")
                elif signer.digest_matches is False:
                    self._add_kv_row(card, "İçerik Özeti:", "🚨 UYUMSUZ (imza sonrası değişmiş!)", value_color="#fca5a5")
                else:
                    self._add_kv_row(card, "İçerik Özeti:", "Kontrol edilemedi", value_color="#fde68a")

                if signer.crypto_verified is True:
                    self._add_kv_row(card, "Kriptografik Doğrulama:", "✅ Windows CryptoAPI ile doğrulandı", value_color="#86efac")
                elif signer.crypto_verified is False:
                    self._add_kv_row(card, "Kriptografik Doğrulama:", "⚠️ Doğrulanamadı (kök sertifika / imza uyuşmazlığı)", value_color="#fde68a")
                else:
                    self._add_kv_row(card, "Kriptografik Doğrulama:", "Bu ortamda atlandı", value_color="#94a3b8")

                ctk.CTkLabel(card, text="", height=4).pack()

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=14, pady=(0, 12))
        self.status_lbl = ctk.CTkLabel(footer, text="", font=ctk.CTkFont(size=11), text_color="#86efac", anchor="w")
        self.status_lbl.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(
            footer, text="📋 Raporu Kopyala", width=140, height=30, fg_color="#1f538d", hover_color="#14375e", command=self._copy_report
        ).pack(side="right", padx=(6, 6))
        ctk.CTkButton(
            footer, text="Kapat (ESC)", width=106, height=30, fg_color="#37474f", hover_color="#455a64", command=self.destroy
        ).pack(side="right")

    @staticmethod
    def _add_kv_row(parent, label: str, value: str, mono: bool = False, value_color: str = "#e2e8f0") -> None:
        """Kart içine düzenli iki sütunlu etiket-değer satırı ekler."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=1)
        ctk.CTkLabel(
            row, text=label, width=155, anchor="w", font=ctk.CTkFont(size=11, weight="bold"), text_color="#94a3b8"
        ).pack(side="left")
        font_obj = ctk.CTkFont(family="Consolas" if mono else "Segoe UI", size=10 if mono else 11)
        ctk.CTkLabel(row, text=value, anchor="w", justify="left", font=font_obj, text_color=value_color, wraplength=440).pack(
            side="left", fill="x", expand=True
        )

    def _copy_report(self) -> None:
        """İmza denetim raporunu düz metin olarak panoya kopyalar."""
        txt = format_signature_report_text(self.report, file_path=self.file_path)
        self.clipboard_clear()
        self.clipboard_append(txt)
        try:
            self.status_lbl.configure(text="📋 İmza raporu panoya kopyalandı.")
        except tk.TclError:
            pass
