"""VersionDiffPreviewDialog için UDF ↔ UDF ve UDF ↔ DOCX yan yana / satır içi fark görünümü Mixin'i."""

import os
import tkinter as tk
from tkinter import ttk
from typing import List
import customtkinter as ctk

from ib_core.ib_udf_diff import UdfDiffReport, UdfDiffRow, compute_udf_diff, format_udf_diff_summary

_ROW_BG = {
    "equal": "#161b22",
    "delete": "#3b1d20",
    "insert": "#183322",
    "replace": "#2b2416",
}


class VersionDiffUdfMixin:
    """VersionDiffPreviewDialog penceresine UDF (.udf) ve çapraz (.udf ↔ .docx) karşılaştırma ekler."""

    def _is_udf_comparison(self, fname: str) -> bool:
        """Açılan karşılaştırmada taraflardan herhangi biri .udf uzantılıysa True döndürür."""
        candidates = (
            fname or "",
            self.cmp.get("old_path") or "",
            self.cmp.get("new_path") or "",
        )
        return any(str(p).lower().endswith(".udf") for p in candidates)

    def _open_udf_version_file(self, path_str: str) -> None:
        """Belirtilen .udf sürüm dosyasını dahili UDF Belge Okuyucu penceresinde açar."""
        from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog

        UdfViewerDialog(self, path_str, {"name": os.path.basename(path_str), "full_path": path_str})

    def _build_udf_diff_view(self) -> None:
        """UDF ↔ UDF veya UDF ↔ DOCX karşılaştırması için üst özet, mod seçici ve fark gövdesini kurar."""
        if not self.cmp.get("old_exists") and not self.cmp.get("new_exists"):
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text="⚠️ Çevrimdışı Görünüm: Dosyalar diskte bulunamadığı için UDF içeriği okunamıyor.",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
                wraplength=1060,
                justify="left",
            ).pack(anchor="w", padx=14, pady=10)
            self._build_binary_diff_view()
            return

        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        report = compute_udf_diff(old_p, new_p)
        self._udf_diff_report: UdfDiffReport = report
        self._udf_only_changed_var = ctk.BooleanVar(value=False)
        self._udf_mode_var = ctk.StringVar(value="Yan Yana")
        self._udf_change_marks: List[str] = []
        self._udf_change_idx = -1
        self._udf_left_txt = None
        self._udf_right_txt = None
        self._udf_inline_txt = None

        if report.error:
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text=f"⚠️ Belge Çözümlenemedi: {report.error}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
                wraplength=1060,
                justify="left",
            ).pack(anchor="w", padx=14, pady=10)
            self._build_binary_diff_view()
            return

        top_bar = ctk.CTkFrame(self.content_area, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(8, 4))

        stat_clr = "#86efac" if not report.has_changes else "#fde68a"
        ctk.CTkLabel(
            top_bar,
            text=format_udf_diff_summary(report),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=stat_clr,
        ).pack(side="left")

        self._udf_mode_seg = ctk.CTkSegmentedButton(
            top_bar,
            values=["Yan Yana", "Satır İçi"],
            variable=self._udf_mode_var,
            command=self._on_udf_mode_switch,
        )
        self._udf_mode_seg.set("Yan Yana")
        self._udf_mode_seg.pack(side="right")

        ctk.CTkCheckBox(
            top_bar,
            text="Sadece Değişenler",
            variable=self._udf_only_changed_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            width=145,
            command=self._render_udf_diff_body,
        ).pack(side="right", padx=(8, 12))

        nav_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        nav_frame.pack(side="right", padx=(4, 6))
        ctk.CTkButton(
            nav_frame, text="◀", width=28, height=26, fg_color="#37474f",
            command=lambda: self._jump_udf_change(-1),
        ).pack(side="left", padx=1)
        ctk.CTkButton(
            nav_frame, text="▶", width=28, height=26, fg_color="#37474f",
            command=lambda: self._jump_udf_change(1),
        ).pack(side="left", padx=1)
        self._udf_change_lbl = ctk.CTkLabel(nav_frame, text="0/0", width=48, font=ctk.CTkFont(size=11), text_color="#cbd5e1")
        self._udf_change_lbl.pack(side="left", padx=(4, 0))

        # Biçim ve imza özet şeridi
        meta_strip = ctk.CTkFrame(self.content_area, fg_color="#1d2733", corner_radius=6)
        meta_strip.pack(fill="x", padx=10, pady=(0, 4))
        l_lbl = report.left_info.format_label or "Sol"
        r_lbl = report.right_info.format_label or "Sağ"
        sig_l = f" • {report.left_info.signer_summary}" if report.left_info.signer_summary else ""
        sig_r = f" • {report.right_info.signer_summary}" if report.right_info.signer_summary else ""
        ctk.CTkLabel(
            meta_strip,
            text=f"Sol: {l_lbl}{sig_l} ({report.left_info.word_count:,} kelime)   ↔   "
                 f"Sağ: {r_lbl}{sig_r} ({report.right_info.word_count:,} kelime)",
            font=ctk.CTkFont(size=11),
            text_color="#93c5fd",
            anchor="w",
        ).pack(fill="x", padx=10, pady=4)

        self.diff_container = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.diff_container.pack(fill="both", expand=True, padx=10, pady=(2, 10))
        self._render_udf_diff_body()

    def _on_udf_mode_switch(self, _value: str) -> None:
        """Görünüm modu (Yan Yana / Satır İçi) değiştiğinde fark gövdesini yeniden çizer."""
        self._render_udf_diff_body()

    def _get_visible_udf_rows(self) -> List[UdfDiffRow]:
        """Filtre ayarına göre görüntülenecek fark satırlarını döndürür."""
        rows = list(self._udf_diff_report.rows or ())
        if self._udf_only_changed_var.get():
            return [r for r in rows if r.tag != "equal"]
        return rows

    def _configure_udf_diff_tags(self, tb: tk.Text) -> None:
        """Fark metin bileşeni için satır ve kelime bazlı renklendirme etiketlerini yapılandırır."""
        f_sz = max(9, int(getattr(self, "_font_size", 10) or 10))
        base_font = ("Segoe UI", f_sz)
        bold_font = ("Segoe UI", f_sz, "bold")
        tb.configure(font=base_font, bg="#161b22", fg="#e6edf3", relief="flat", wrap="word")
        tb.tag_configure("row_equal", background=_ROW_BG["equal"], foreground="#cbd5e1")
        tb.tag_configure("row_delete", background=_ROW_BG["delete"], foreground="#fecaca")
        tb.tag_configure("row_insert", background=_ROW_BG["insert"], foreground="#bbf7d0")
        tb.tag_configure("row_replace", background=_ROW_BG["replace"], foreground="#fef3c7")
        tb.tag_configure("lnum", foreground="#64748b", font=("Consolas", max(8, f_sz - 1)))
        tb.tag_configure("w_del", background="#7f1d1d", foreground="#fecaca", overstrike=True)
        tb.tag_configure("w_ins", background="#14532d", foreground="#bbf7d0", font=bold_font)
        tb.tag_configure("kind_tbl", foreground="#93c5fd", font=("Consolas", max(8, f_sz - 1), "bold"))
        tb.tag_configure("active_chg", background="#854d0e", foreground="#fef9c3")

    def _render_udf_diff_body(self) -> None:
        """Seçili görünüm moduna ve filtreye göre fark gövdesini yeniden oluşturur."""
        for child in self.diff_container.winfo_children():
            child.destroy()
        self._udf_change_marks = []
        self._udf_change_idx = -1
        self._udf_left_txt = None
        self._udf_right_txt = None
        self._udf_inline_txt = None

        rows = self._get_visible_udf_rows()
        if not rows:
            ctk.CTkLabel(
                self.diff_container,
                text="✅ Gösterilecek fark satırı bulunmuyor.",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#86efac",
            ).pack(pady=40)
            self._udf_change_lbl.configure(text="0/0")
            return

        if self._udf_mode_var.get() == "Satır İçi":
            self._render_udf_inline(rows)
        else:
            self._render_udf_side_by_side(rows)

        if self._udf_change_marks:
            self._udf_change_idx = 0
            self._udf_change_lbl.configure(text=f"1/{len(self._udf_change_marks)}")
        else:
            self._udf_change_lbl.configure(text="0/0")

    def _render_udf_side_by_side(self, rows: List[UdfDiffRow]) -> None:
        """Fark satırlarını senkronize kaydırmalı iki panelde yan yana çizer."""
        grid = tk.Frame(self.diff_container, bg="#2b303a")
        grid.pack(fill="both", expand=True)
        grid.grid_columnconfigure(0, weight=1)
        grid.grid_columnconfigure(1, weight=1)
        grid.grid_rowconfigure(0, weight=1)

        left_tb = tk.Text(grid, padx=8, pady=6, undo=False)
        right_tb = tk.Text(grid, padx=8, pady=6, undo=False)
        scroll_y = ttk.Scrollbar(grid, orient="vertical")

        def _on_scroll(*args):
            left_tb.yview(*args)
            right_tb.yview(*args)

        def _sync_left(*args):
            scroll_y.set(*args)
            right_tb.yview_moveto(args[0])

        def _sync_right(*args):
            scroll_y.set(*args)
            left_tb.yview_moveto(args[0])

        scroll_y.config(command=_on_scroll)
        left_tb.config(yscrollcommand=_sync_left)
        right_tb.config(yscrollcommand=_sync_right)

        left_tb.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        right_tb.grid(row=0, column=1, sticky="nsew", padx=(2, 0))
        scroll_y.grid(row=0, column=2, sticky="ns")

        self._configure_udf_diff_tags(left_tb)
        self._configure_udf_diff_tags(right_tb)
        self._udf_left_txt = left_tb
        self._udf_right_txt = right_tb

        for idx, row in enumerate(rows):
            l_start = left_tb.index("end-1c")
            r_start = right_tb.index("end-1c")
            if row.tag != "equal":
                self._udf_change_marks.append(l_start)

            l_tag = f"row_{row.tag}" if row.tag != "insert" else "row_equal"
            r_tag = f"row_{row.tag}" if row.tag != "delete" else "row_equal"

            # Sol taraf
            l_num = f"{row.left_no:>3} │ " if row.left_no else "    │ "
            left_tb.insert("end", l_num, ("lnum", l_tag))
            if row.left_kind == "table" and row.left_text:
                left_tb.insert("end", "[TABLO] ", ("kind_tbl", l_tag))
            if row.left_spans:
                for sp in row.left_spans:
                    tags = (l_tag, "w_del") if (sp.tag == "delete" and row.tag == "replace") else (l_tag,)
                    left_tb.insert("end", sp.text, tags)
            else:
                left_tb.insert("end", row.left_text, (l_tag,))
            left_tb.insert("end", "\n", (l_tag,))

            # Sağ taraf
            r_num = f"{row.right_no:>3} │ " if row.right_no else "    │ "
            right_tb.insert("end", r_num, ("lnum", r_tag))
            if row.right_kind == "table" and row.right_text:
                right_tb.insert("end", "[TABLO] ", ("kind_tbl", r_tag))
            if row.right_spans:
                for sp in row.right_spans:
                    tags = (r_tag, "w_ins") if (sp.tag == "insert" and row.tag == "replace") else (r_tag,)
                    right_tb.insert("end", sp.text, tags)
            else:
                right_tb.insert("end", row.right_text, (r_tag,))
            right_tb.insert("end", "\n", (r_tag,))

            # İki panelde paragraf başlarını görsel olarak hizalamak için satır sonuna ek boşluk gerekebilir
            _ = (idx, r_start)

        left_tb.config(state="disabled")
        right_tb.config(state="disabled")

    def _render_udf_inline(self, rows: List[UdfDiffRow]) -> None:
        """Fark satırlarını tek metin alanında satır içi (+/-/~) olarak çizer."""
        wrap = tk.Frame(self.diff_container, bg="#161b22")
        wrap.pack(fill="both", expand=True)
        scroll_y = ttk.Scrollbar(wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")
        tb = tk.Text(wrap, padx=10, pady=8, undo=False, yscrollcommand=scroll_y.set)
        tb.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=tb.yview)
        self._configure_udf_diff_tags(tb)
        self._udf_inline_txt = tb

        for row in rows:
            start = tb.index("end-1c")
            if row.tag != "equal":
                self._udf_change_marks.append(start)
            r_tag = f"row_{row.tag}"
            prefix_map = {"equal": "  ", "delete": "- ", "insert": "+ ", "replace": "~ "}
            num_txt = f"{row.left_no or '-':>3}/{row.right_no or '-':>3} {prefix_map[row.tag]}"
            tb.insert("end", num_txt, ("lnum", r_tag))

            if row.left_kind == "table" or row.right_kind == "table":
                tb.insert("end", "[TABLO] ", ("kind_tbl", r_tag))

            if row.tag == "equal":
                tb.insert("end", row.left_text, (r_tag,))
            elif row.tag == "delete":
                tb.insert("end", row.left_text, (r_tag, "w_del"))
            elif row.tag == "insert":
                tb.insert("end", row.right_text, (r_tag, "w_ins"))
            else:
                for sp in row.left_spans:
                    if sp.tag == "delete":
                        tb.insert("end", sp.text, (r_tag, "w_del"))
                    else:
                        tb.insert("end", sp.text, (r_tag,))
                for sp in row.right_spans:
                    if sp.tag == "insert":
                        tb.insert("end", sp.text, (r_tag, "w_ins"))
            tb.insert("end", "\n", (r_tag,))

        tb.config(state="disabled")

    def _jump_udf_change(self, step: int) -> None:
        """Belirtilen yön adımı kadar sonraki veya önceki fark satırına kaydırır."""
        marks = getattr(self, "_udf_change_marks", ())
        if not marks:
            return
        self._udf_change_idx = (self._udf_change_idx + step) % len(marks)
        pos = marks[self._udf_change_idx]
        if self._udf_inline_txt is not None:
            self._udf_inline_txt.see(pos)
        else:
            if self._udf_left_txt is not None:
                self._udf_left_txt.see(pos)
            if self._udf_right_txt is not None:
                self._udf_right_txt.see(pos)
        self._udf_change_lbl.configure(text=f"{self._udf_change_idx + 1}/{len(marks)}")
