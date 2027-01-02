"""PdfViewerDialog için taralı PDF algılama şeridi ve Windows yerleşik Türkçe OCR penceresi Mixin'i."""

import io
import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional, Tuple
import customtkinter as ctk
from PIL import Image

from ib_core.ib_pdf_ocr import (
    PdfOcrResult,
    PdfScanCheckResult,
    detect_scanned_pdf,
    ocr_pdf_page,
    run_windows_ocr_on_image,
)
from ib_ui.viewers.ib_image_viewer_ocr_dialog import bind_ocr_text_font_zoom
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

_TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı"})


def _tr_fold(text: str) -> str:
    """Türkçe İ/i ve I/ı harflerini koruyarak büyük/küçük harf duyarsız kıyaslama metni üretir."""
    return str(text or "").translate(_TR_LOWER_MAP).lower()


class PdfOcrMixin:
    """Taralı PDF bilgilendirme şeridi, sayfa/bölge OCR ve geçici aramalı sonuç penceresini yönetir."""

    def _init_pdf_ocr_state(self) -> None:
        """Taralı PDF denetimi ve OCR sonuç penceresi durum alanlarını başlatır."""
        self._scan_check: Optional[PdfScanCheckResult] = None
        self._scanned_banner = None
        self._scanned_banner_dismissed = False
        self._ocr_page_texts: Dict[int, str] = {}
        self._ocr_win = None

    def _destroy_ocr_windows(self) -> None:
        """Açık OCR sonuç penceresini güvenli biçimde kapatır."""
        win = getattr(self, "_ocr_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        self._ocr_win = None

    def _build_scanned_pdf_banner(self) -> None:
        """Taralı / metin katmansız PDF açıldığında gösterilecek üst bilgilendirme şeridini oluşturur."""
        banner = ctk.CTkFrame(self, fg_color="#422006", corner_radius=6, height=34)
        ctk.CTkLabel(
            banner,
            text="⚠️ Bu PDF taranmış görsel / metin katmansız görünüyor — metin aranabilir değil.",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#fde68a",
            anchor="w",
        ).pack(side="left", padx=(12, 8), pady=5)
        ctk.CTkButton(
            banner,
            text="✕",
            width=26,
            height=24,
            fg_color="#78350f",
            hover_color="#92400e",
            command=self._dismiss_scanned_pdf_banner,
        ).pack(side="right", padx=(4, 8), pady=5)
        ctk.CTkButton(
            banner,
            text="🔍 Bu Sayfada OCR Çalıştır",
            width=185,
            height=24,
            fg_color="#b45309",
            hover_color="#d97706",
            command=self.run_ocr_current_page,
        ).pack(side="right", padx=4, pady=5)
        self._scanned_banner = banner

    def _dismiss_scanned_pdf_banner(self) -> None:
        """Taralı PDF bilgilendirme şeridini mevcut oturum için gizler."""
        self._scanned_banner_dismissed = True
        banner = getattr(self, "_scanned_banner", None)
        if banner is not None:
            try:
                banner.pack_forget()
            except tk.TclError:
                pass

    def _refresh_scanned_pdf_banner(self) -> None:
        """Açık PDF'te metin katmanı eksikse bilgilendirme şeridini gösterir, değilse gizler."""
        banner = getattr(self, "_scanned_banner", None)
        if banner is None:
            return
        if self._engine is None or self._page_count <= 0:
            self._scan_check = None
            banner.pack_forget()
            return
        res = detect_scanned_pdf(self._engine)
        self._scan_check = res
        if res.is_scanned and not self._scanned_banner_dismissed:
            if getattr(self, "paned", None) is not None and not getattr(self, "_focus_mode", False):
                banner.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
        else:
            banner.pack_forget()

    def run_ocr_current_page(self, page_index: Optional[int] = None) -> PdfOcrResult:
        """Aktif sayfada Windows yerleşik Türkçe OCR çalıştırıp sonucu geçici aramalı pencerede gösterir."""
        if self._engine is None or self._page_count <= 0:
            return PdfOcrResult(ok=False, error="Açık PDF belgesi bulunamadı.")
        target_idx = self._current_page if page_index is None else int(page_index)
        rot = int(self._effective_rotation(target_idx)) if hasattr(self, "_effective_rotation") else 0
        res = ocr_pdf_page(self._engine, target_idx, dpi=200, rotation=rot, preferred_lang="tr-TR")
        if res.ok:
            self._ocr_page_texts[target_idx] = res.text
            if getattr(self, "status_lbl", None) is not None:
                lang_txt = f" [{res.language_tag}]" if res.language_tag else ""
                self.status_lbl.configure(
                    text=f"🔍 OCR tamamlandı (Sayfa {target_idx + 1}{lang_txt}): {res.char_count} karakter."
                )
            self._show_ocr_result_dialog(res, title_suffix=f"Sayfa {target_idx + 1}")
        else:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ {res.error}")
            messagebox.showwarning("Windows OCR", res.error, parent=self)
        return res

    def run_ocr_on_last_snapshot(self) -> Optional[PdfOcrResult]:
        """Son yakalanan bölge (Snapshot) görseli üzerinde Windows yerleşik Türkçe OCR çalıştırır."""
        raw = bytes(getattr(self, "_last_snapshot_bytes", b"") or b"")
        if not raw:
            if hasattr(self, "set_tool_mode"):
                self.set_tool_mode("snapshot")
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(
                    text="✂️ Bölge OCR için önce sayfada bir dikdörtgen çizin, sonra 'Seçili Bölgede OCR Çalıştır' seçin."
                )
            return None
        try:
            with Image.open(io.BytesIO(raw)) as img:
                pil_copy = img.copy()
        except Exception as exc:
            err = f"Snapshot görseli okunamadı: {exc}"
            messagebox.showerror("Bölge OCR Hatası", err, parent=self)
            return PdfOcrResult(ok=False, error=err)

        res = run_windows_ocr_on_image(pil_copy, preferred_lang="tr-TR", page_index=self._current_page)
        if res.ok:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"🔍 Bölge OCR tamamlandı: {res.char_count} karakter.")
            self._show_ocr_result_dialog(res, title_suffix="Seçili Bölge")
        else:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚠️ {res.error}")
            messagebox.showwarning("Windows OCR", res.error, parent=self)
        return res

    def _show_ocr_result_dialog(self, res: PdfOcrResult, title_suffix: str):
        """OCR çıktısını Türkçe geçici arama, kopyalama ve .txt kaydetme destekli pencerede açar."""
        prev = getattr(self, "_ocr_win", None)
        if prev is not None:
            try:
                if prev.winfo_exists():
                    prev.destroy()
            except Exception:
                pass

        win = ctk.CTkToplevel(self)
        win.title(f"🔍 OCR Metin Çıktısı — {title_suffix}")
        win.geometry("700x520+220+100")
        win.minsize(540, 380)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._ocr_win = win

        lang_txt = res.language_tag or "varsayılan"
        info_bar = ctk.CTkFrame(win, fg_color="#232730", corner_radius=6)
        info_bar.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkLabel(
            info_bar,
            text=f"{title_suffix}  •  Dil: {lang_txt}  •  {len(res.lines)} satır  •  {res.char_count} karakter",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#e2e8f0",
        ).pack(side="left", padx=10, pady=7)
        font_lbl = ctk.CTkLabel(
            info_bar,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="#93c5fd",
        )
        font_lbl.pack(side="right", padx=10, pady=7)

        search_bar = ctk.CTkFrame(win, fg_color="#1e222a", corner_radius=6)
        search_bar.pack(fill="x", padx=12, pady=(0, 6))
        search_var = tk.StringVar(value="")
        search_entry = ctk.CTkEntry(
            search_bar,
            textvariable=search_var,
            placeholder_text="OCR metninde geçici ara (Türkçe İ/ı duyarsız)...",
            height=30,
        )
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 6), pady=6)
        match_lbl = ctk.CTkLabel(search_bar, text="", width=92, font=ctk.CTkFont(size=11), text_color="#93c5fd")
        match_lbl.pack(side="right", padx=(4, 8))

        btn_bar = ctk.CTkFrame(win, fg_color="#1e222a", corner_radius=6)
        btn_bar.pack(side="bottom", fill="x", padx=12, pady=(0, 10))
        win._btn_bar = btn_bar

        text_frame = tk.Frame(win, bg="#151921")
        text_frame.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        text_frame.pack_propagate(False)
        win._text_frame = text_frame
        tb = tk.Text(
            text_frame,
            width=1,
            height=1,
            wrap="word",
            bg="#151921",
            fg="#e2e8f0",
            insertbackground="#e2e8f0",
            font=("Segoe UI", 11),
            padx=10,
            pady=8,
            relief="flat",
        )
        sy = tk.Scrollbar(text_frame, orient="vertical", command=tb.yview)
        tb.configure(yscrollcommand=sy.set)
        tb.pack(side="left", fill="both", expand=True)
        sy.pack(side="right", fill="y")
        display_text = res.text if res.text else "(Görselde tanınabilir metin bulunamadı.)"
        tb.insert("1.0", display_text)
        tb.configure(state="disabled")
        tb.tag_configure("ocr_hit", background="#854d0e", foreground="#fef08a")
        tb.tag_configure("ocr_active", background="#ea580c", foreground="#ffffff")
        bind_ocr_text_font_zoom(win, tb, self, font_label=font_lbl)

        hits_state: Dict[str, object] = {"ranges": [], "idx": -1}

        def _focus_hit(pos_idx: int) -> None:
            ranges: List[Tuple[str, str]] = hits_state["ranges"]  # type: ignore[assignment]
            tb.tag_remove("ocr_active", "1.0", "end")
            if not ranges:
                match_lbl.configure(text="0 eşleşme")
                return
            wrapped = pos_idx % len(ranges)
            hits_state["idx"] = wrapped
            s_idx, e_idx = ranges[wrapped]
            tb.tag_add("ocr_active", s_idx, e_idx)
            tb.see(s_idx)
            match_lbl.configure(text=f"{wrapped + 1} / {len(ranges)}")

        def search_ocr_text(query: str) -> int:
            needle = _tr_fold(query).strip()
            tb.tag_remove("ocr_hit", "1.0", "end")
            tb.tag_remove("ocr_active", "1.0", "end")
            ranges: List[Tuple[str, str]] = []
            if needle:
                folded_doc = _tr_fold(display_text)
                start = 0
                n_len = len(needle)
                while True:
                    found = folded_doc.find(needle, start)
                    if found < 0:
                        break
                    s_pos = f"1.0+{found}c"
                    e_pos = f"1.0+{found + n_len}c"
                    tb.tag_add("ocr_hit", s_pos, e_pos)
                    ranges.append((s_pos, e_pos))
                    start = found + max(1, n_len)
            hits_state["ranges"] = ranges
            if ranges:
                _focus_hit(0)
            else:
                hits_state["idx"] = -1
                match_lbl.configure(text="0 eşleşme" if needle else "")
            return len(ranges)

        def _next_hit(_event=None) -> None:
            ranges: List[Tuple[str, str]] = hits_state["ranges"]  # type: ignore[assignment]
            if ranges:
                _focus_hit(int(hits_state["idx"]) + 1)

        ctk.CTkButton(search_bar, text="Sonraki", width=72, height=28, command=_next_hit).pack(side="right", padx=2, pady=6)
        search_entry.bind("<KeyRelease>", lambda _e: search_ocr_text(search_var.get()))
        search_entry.bind("<Return>", _next_hit)
        win.search_ocr_text = search_ocr_text

        def _copy_all() -> None:
            win.clipboard_clear()
            win.clipboard_append(res.text)
            win.update_idletasks()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="📋 OCR metni panoya kopyalandı.")

        def _save_txt() -> None:
            stem = os.path.splitext(os.path.basename(str(getattr(self, "file_path", "") or "belge.pdf")))[0]
            dest = filedialog.asksaveasfilename(
                parent=win,
                title="OCR Metnini Kaydet (.txt)",
                initialfile=f"{stem}_ocr.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt")],
            )
            if not dest:
                return
            with open(dest, "w", encoding="utf-8") as fp:
                fp.write(res.text + "\n")
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"💾 OCR metni kaydedildi: {os.path.basename(dest)}")

        ctk.CTkButton(btn_bar, text="📋 Tümünü Kopyala", width=150, fg_color="#1f538d", command=_copy_all).pack(side="left", padx=8, pady=8)
        ctk.CTkButton(btn_bar, text="💾 .txt Kaydet...", width=130, fg_color="#2d3748", command=_save_txt).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(btn_bar, text="Kapat (ESC)", width=100, fg_color="#37474f", command=win.destroy).pack(side="right", padx=8, pady=8)

        focus_child_dialog(win, focus_widget=search_entry)
        return win
