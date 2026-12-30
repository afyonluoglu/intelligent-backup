"""VersionDiffPreviewDialog için PDF ↔ PDF / DOCX / UDF metin farkı ve piksel Görsel Sayfa Farkı Mixin'i."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Any, List
import customtkinter as ctk
from PIL import Image, ImageTk

from ib_core.ib_pdf_diff import (
    PdfTextDiffReport,
    compute_pdf_text_diff,
    compute_pdf_visual_page_diff,
    compute_word_inline_spans,
    format_pdf_diff_summary,
    get_pdf_visual_page_count,
)

_ROW_BG = {
    "equal": "#161b22",
    "delete": "#3b1d20",
    "insert": "#183322",
    "replace": "#2b2416",
}


class VersionDiffPdfMixin:
    """VersionDiffPreviewDialog penceresine iki modlu PDF (metin ve görsel sayfa farkı) karşılaştırması ekler."""

    def _is_pdf_comparison(self, fname: str) -> bool:
        """Karşılaştırılan dosyalardan herhangi biri .pdf uzantılıysa True döndürür."""
        candidates = (
            fname or "",
            self.cmp.get("old_path") or "",
            self.cmp.get("new_path") or "",
        )
        return any(str(p).lower().endswith(".pdf") for p in candidates)

    def _open_pdf_version_file(self, path_str: str) -> None:
        """Belirtilen .pdf sürüm dosyasını dahili PdfViewerDialog penceresinde açar."""
        from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

        PdfViewerDialog(self, path_str, {"name": os.path.basename(path_str), "full_path": path_str})

    def _build_pdf_diff_view(self) -> None:
        """PDF için üst özet, mod seçici (Yan Yana / Satır İçi / Görsel Sayfa Farkı) ve gövdeyi kurar."""
        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        both_pdf = bool(
            old_p and new_p and old_p.lower().endswith(".pdf") and new_p.lower().endswith(".pdf")
        )
        self._pdf_both_pdf = both_pdf
        self._pdf_old_path = old_p
        self._pdf_new_path = new_p
        self._pdf_diff_report: PdfTextDiffReport = compute_pdf_text_diff(old_p, new_p)
        self._pdf_only_changed_var = ctk.BooleanVar(value=False)
        self._pdf_mode_var = ctk.StringVar(value="Metin (Yan Yana)")
        self._pdf_vis_page_idx = 0
        self._pdf_vis_page_count = get_pdf_visual_page_count(old_p, new_p) if both_pdf else 0
        self._pdf_vis_photo_refs: List[Any] = []

        if self._pdf_diff_report.error:
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text=f"⚠️ PDF Karşılaştırılamadı: {self._pdf_diff_report.error}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
            ).pack(anchor="w", padx=14, pady=10)
            return

        top_bar = ctk.CTkFrame(self.content_area, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(8, 4))

        stat_clr = "#86efac" if not self._pdf_diff_report.has_changes else "#fde68a"
        ctk.CTkLabel(
            top_bar,
            text=format_pdf_diff_summary(self._pdf_diff_report),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=stat_clr,
        ).pack(side="left")

        modes = ["Metin (Yan Yana)", "Metin (Satır İçi)"]
        if both_pdf:
            modes.append("Görsel Sayfa Farkı")
        self._pdf_mode_seg = ctk.CTkSegmentedButton(
            top_bar,
            values=modes,
            variable=self._pdf_mode_var,
            command=self._on_pdf_diff_mode_switch,
        )
        self._pdf_mode_seg.set("Metin (Yan Yana)")
        self._pdf_mode_seg.pack(side="right")

        self._pdf_only_chg_chk = ctk.CTkCheckBox(
            top_bar,
            text="Yalnız Değişenler",
            variable=self._pdf_only_changed_var,
            command=self._render_pdf_diff_body,
        )
        self._pdf_only_chg_chk.pack(side="right", padx=(0, 12))

        self._pdf_diff_body = tk.Frame(self.content_area, bg="#161b22")
        self._pdf_diff_body.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.bind("<Destroy>", self._cleanup_pdf_diff_photos, add="+")
        self._render_pdf_diff_body()

    def _cleanup_pdf_diff_photos(self, event=None) -> None:
        """Pencere kapanırken görsel fark PhotoImage referanslarını bellekten temizler."""
        if event is not None and event.widget is not self:
            return
        if hasattr(self, "_pdf_vis_photo_refs"):
            self._pdf_vis_photo_refs.clear()

    def _on_pdf_diff_mode_switch(self, value: str) -> None:
        """Görünüm modunu ('Metin (Yan Yana)', 'Metin (Satır İçi)', 'Görsel Sayfa Farkı') değiştirir."""
        self._pdf_mode_var.set(value)
        if hasattr(self, "_pdf_only_chg_chk"):
            st = "disabled" if value == "Görsel Sayfa Farkı" else "normal"
            self._pdf_only_chg_chk.configure(state=st)
        self._render_pdf_diff_body()

    def _render_pdf_diff_body(self) -> None:
        """Aktif moda göre PDF metin veya piksel görsel fark alanını çizer."""
        body = getattr(self, "_pdf_diff_body", None)
        if body is None:
            return
        self._pdf_vis_photo_refs.clear()
        for child in body.winfo_children():
            child.destroy()

        mode = self._pdf_mode_var.get()
        if mode == "Görsel Sayfa Farkı" and self._pdf_both_pdf:
            self._render_pdf_visual_diff(body)
        elif mode == "Metin (Satır İçi)":
            self._render_pdf_inline_text_diff(body)
        else:
            self._render_pdf_side_by_side_text_diff(body)

    @staticmethod
    def _configure_pdf_diff_tags(tb: tk.Text) -> None:
        """Metin farkı görünümü için renk ve vurgu etiketlerini Tk Text bileşenine tanımlar."""
        tb.tag_configure("equal", background=_ROW_BG["equal"], foreground="#cbd5e1")
        tb.tag_configure("delete", background=_ROW_BG["delete"], foreground="#fecaca")
        tb.tag_configure("insert", background=_ROW_BG["insert"], foreground="#bbf7d0")
        tb.tag_configure("replace", background=_ROW_BG["replace"], foreground="#fde68a")
        tb.tag_configure("word_del", background="#7f1d1d", foreground="#fef2f2")
        tb.tag_configure("word_ins", background="#14532d", foreground="#f0fdf4")
        tb.tag_configure("lbl", foreground="#7dd3fc")

    def _filtered_pdf_rows(self):
        """'Yalnız Değişenler' filtresi açıksa eşit satırları eleyerek fark satırlarını döndürür."""
        rows = self._pdf_diff_report.rows
        if self._pdf_only_changed_var.get():
            return [r for r in rows if r.op != "equal"]
        return rows

    def _render_pdf_side_by_side_text_diff(self, parent) -> None:
        """Senkron kaydırmalı yan yana PDF metin farkı görünümünü çizer."""
        wrap = tk.Frame(parent, bg="#161b22")
        wrap.pack(fill="both", expand=True)
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_columnconfigure(1, weight=1)
        wrap.grid_rowconfigure(0, weight=1)

        left_txt = tk.Text(wrap, wrap="word", bg="#161b22", fg="#e2e8f0", font=("Consolas", 10), bd=0, padx=6, pady=4)
        right_txt = tk.Text(wrap, wrap="word", bg="#161b22", fg="#e2e8f0", font=("Consolas", 10), bd=0, padx=6, pady=4)
        sy = ttk.Scrollbar(wrap, orient="vertical")

        def _sync_y(*args) -> None:
            left_txt.yview(*args)
            right_txt.yview(*args)

        def _on_y(first, last, peer=None) -> None:
            sy.set(first, last)
            if peer is not None:
                peer.yview_moveto(first)

        left_txt.configure(yscrollcommand=lambda f, l: _on_y(f, l, right_txt))
        right_txt.configure(yscrollcommand=lambda f, l: _on_y(f, l, left_txt))
        sy.configure(command=_sync_y)

        left_txt.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        right_txt.grid(row=0, column=1, sticky="nsew", padx=(2, 0))
        sy.grid(row=0, column=2, sticky="ns")
        self._configure_pdf_diff_tags(left_txt)
        self._configure_pdf_diff_tags(right_txt)

        rows = self._filtered_pdf_rows()
        if not rows:
            left_txt.insert("end", "Değişen satır yok.\n", ("equal",))
            right_txt.insert("end", "Değişen satır yok.\n", ("equal",))
        else:
            for idx, r in enumerate(rows, start=1):
                prefix = f"{r.page_label:<4} | " if r.page_label else ""
                p_len = len(prefix)
                left_txt.insert("end", prefix, ("lbl", r.op))
                left_txt.insert("end", f"{r.old_text}\n", (r.op,))
                right_txt.insert("end", prefix, ("lbl", r.op))
                right_txt.insert("end", f"{r.new_text}\n", (r.op,))
                if r.op == "replace":
                    del_sp, ins_sp = compute_word_inline_spans(r.old_text, r.new_text)
                    for s, e in del_sp:
                        left_txt.tag_add("word_del", f"{idx}.{p_len + s}", f"{idx}.{p_len + e}")
                    for s, e in ins_sp:
                        right_txt.tag_add("word_ins", f"{idx}.{p_len + s}", f"{idx}.{p_len + e}")

        left_txt.configure(state="disabled")
        right_txt.configure(state="disabled")

    def _render_pdf_inline_text_diff(self, parent) -> None:
        """Tek sütunlu satır içi PDF metin farkı görünümünü çizer."""
        wrap = tk.Frame(parent, bg="#161b22")
        wrap.pack(fill="both", expand=True)
        sy = ttk.Scrollbar(wrap, orient="vertical")
        sy.pack(side="right", fill="y")
        txt = tk.Text(
            wrap, wrap="word", bg="#161b22", fg="#e2e8f0", font=("Consolas", 10),
            bd=0, padx=8, pady=4, yscrollcommand=sy.set,
        )
        txt.pack(side="left", fill="both", expand=True)
        sy.configure(command=txt.yview)
        self._configure_pdf_diff_tags(txt)

        rows = self._filtered_pdf_rows()
        if not rows:
            txt.insert("end", "Değişen satır yok.\n", ("equal",))
        else:
            for r in rows:
                lbl = f"{r.page_label:<4} " if r.page_label else ""
                if r.op == "equal":
                    txt.insert("end", f"  {lbl}| {r.new_text}\n", ("equal",))
                elif r.op == "delete":
                    txt.insert("end", f"− {lbl}| {r.old_text}\n", ("delete",))
                elif r.op == "insert":
                    txt.insert("end", f"+ {lbl}| {r.new_text}\n", ("insert",))
                else:
                    txt.insert("end", f"− {lbl}| {r.old_text}\n", ("delete",))
                    txt.insert("end", f"+ {lbl}| {r.new_text}\n", ("insert",))
        txt.configure(state="disabled")

    def _render_pdf_visual_diff(self, parent) -> None:
        """İki PDF sürümünün seçili sayfasını piksel düzeyinde kıyaslayıp kırmızı kutulu gösterir."""
        nav = ctk.CTkFrame(parent, fg_color="#232730", corner_radius=6, height=34)
        nav.pack(fill="x", padx=2, pady=(2, 6))
        nav.pack_propagate(False)

        total = max(1, int(self._pdf_vis_page_count or 1))
        idx = max(0, min(total - 1, int(self._pdf_vis_page_idx)))
        self._pdf_vis_page_idx = idx

        ctk.CTkButton(
            nav, text="◀", width=34, height=24, fg_color="#37474f",
            state="normal" if idx > 0 else "disabled",
            command=lambda: self._step_pdf_vis_page(-1),
        ).pack(side="left", padx=(8, 4), pady=5)
        ctk.CTkLabel(nav, text=f"Sayfa {idx + 1} / {total}", font=ctk.CTkFont(size=12, weight="bold")).pack(
            side="left", padx=6
        )
        ctk.CTkButton(
            nav, text="▶", width=34, height=24, fg_color="#37474f",
            state="normal" if idx < total - 1 else "disabled",
            command=lambda: self._step_pdf_vis_page(1),
        ).pack(side="left", padx=(4, 12), pady=5)

        vdiff = compute_pdf_visual_page_diff(self._pdf_old_path, self._pdf_new_path, page_index=idx)
        if vdiff.error:
            ctk.CTkLabel(nav, text=f"⚠️ {vdiff.error}", text_color="#fca5a5").pack(side="left", padx=8)
            return

        if vdiff.has_diff:
            badge_txt = f"🔴 Farklı • {len(vdiff.diff_boxes)} bölge • %{vdiff.diff_ratio * 100:.1f} alan"
            badge_clr = "#fca5a5"
        else:
            badge_txt = "✅ Görsel olarak özdeş"
            badge_clr = "#86efac"
        ctk.CTkLabel(nav, text=badge_txt, font=ctk.CTkFont(size=12, weight="bold"), text_color=badge_clr).pack(
            side="right", padx=10
        )

        grid = tk.Frame(parent, bg="#161b22")
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_rowconfigure(1, weight=1)

        tk.Label(grid, text="Eski Sürüm", bg="#161b22", fg="#fbbf24", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, pady=(0, 2)
        )
        tk.Label(grid, text="Güncel Sürüm (Farklar Kırmızı Kutulu)", bg="#161b22", fg="#f87171", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=1, pady=(0, 2)
        )

        max_disp_w, max_disp_h = 520, 440
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
        for col, pil_im in ((0, vdiff.old_image), (1, vdiff.diff_overlay)):
            if pil_im is None:
                continue
            scale = min(max_disp_w / max(1, pil_im.width), max_disp_h / max(1, pil_im.height), 1.0)
            disp = pil_im.resize((max(1, int(pil_im.width * scale)), max(1, int(pil_im.height * scale))), resample)
            photo = ImageTk.PhotoImage(disp, master=grid)
            self._pdf_vis_photo_refs.append(photo)
            lbl = tk.Label(grid, image=photo, bg="#0f172a", bd=1, relief="solid")
            lbl.grid(row=1, column=col, padx=6, pady=4, sticky="n")

    def _step_pdf_vis_page(self, delta: int) -> None:
        """Görsel sayfa farkı görünümünde belirtilen adım kadar ileri veya geri sayfa değiştirir."""
        self._pdf_vis_page_idx = max(0, min(max(0, self._pdf_vis_page_count - 1), self._pdf_vis_page_idx + int(delta)))
        self._render_pdf_diff_body()
