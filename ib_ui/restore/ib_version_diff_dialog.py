import difflib
import os
import re
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_core.ib_mtp_service import IMAGE_EXTS, TEXT_EXTS
from ib_core.ib_safety_utils import compute_file_sha256, reveal_in_explorer, safe_open_file
from ib_editor.ib_syntax_highlighter import highlight_python_syntax, setup_python_syntax_tags, insert_python_color_swatches
from ib_ui.restore.ib_version_diff_helpers import (
    DIFF_LINE_BG_COLORS, compute_diff_line_tags, compute_version_comparison_summary, format_time_delta_tr
)
from ib_ui.restore.ib_version_diff_docx import VersionDiffDocxMixin
from ib_ui.restore.ib_version_diff_media import VersionDiffMediaMixin
from ib_ui.restore.ib_version_diff_pdf import VersionDiffPdfMixin
from ib_ui.restore.ib_version_diff_udf import VersionDiffUdfMixin
from ib_ui.explorer.ib_window_utils import enable_maximize_button, sync_window_to_parent

PY_SYNTAX_TAGS = (
    "py_comment", "py_string", "py_control", "py_keyword",
    "py_number", "py_builtin", "py_type", "py_const", "py_var", "py_bracket"
)
MAX_TEXT_DIFF_BYTES = 262144


class VersionDiffPreviewDialog(ctk.CTkToplevel, VersionDiffPdfMixin, VersionDiffMediaMixin, VersionDiffDocxMixin, VersionDiffUdfMixin):
    """Seçili eski sürüm ile ana hedefteki güncel sürümü yan yana karşılaştıran ve içeriğini önizleyen pencere."""

    def __init__(self, parent, version_entry):
        """Karşılaştırma ve önizleme penceresini başlatır."""
        super().__init__(parent)
        self.entry = dict(version_entry or {})
        self.db = getattr(parent, "db", None) or getattr(getattr(parent, "app_ref", None), "db", None)
        self.cmp = compute_version_comparison_summary(self.entry, db=self.db)
        self._old_photo_ref = None
        self._new_photo_ref = None
        self._diff_mode_var = ctk.StringVar(value="side_by_side")
        self._old_lines = []
        self._new_lines = []
        self._old_py_tags = {}
        self._new_py_tags = {}
        self._is_python = False
        self._left_txt = None
        self._right_txt = None
        self._unified_txt = None
        self._change_rows = []
        self._change_idx = -1
        self._font_size = self._load_saved_font_size()
        self._font_size_var = ctk.StringVar(value=str(self._font_size))
        self._truncated_note = ""

        fname = self.entry.get("file_name") or os.path.basename(self.cmp["old_path"]) or "Dosya"
        self._is_python = os.path.splitext(fname)[1].lower() in (".py", ".pyw")
        self.title(
            f"👁️ Dosyayı İzle — {fname}"
            if self.cmp.get("is_new_only")
            else f"⚖️ Yan Yana Sürüm Karşılaştırma & Önizleme — {fname}"
        )
        sync_window_to_parent(self, parent, fallback_geometry="1180x760+120+60")
        self.minsize(960, 620)
        self.transient(parent)
        self.grab_set()
        self.resizable(True, True)
        self.bind("<Escape>", lambda _e: self.destroy())

        self.build_ui(fname)
        self._load_content_comparison(fname)
        self.after(60, lambda: enable_maximize_button(self))
        self.after(250, lambda: enable_maximize_button(self))

    def _enable_maximize_button(self):
        """Windows üzerinde transient pencere başlık çubuğunda standart tam ekran (Maximize) düğmesini etkinleştirir."""
        enable_maximize_button(self)

    def build_ui(self, fname):
        """Üst yan yana meta veri kartlarını, orta karşılaştırma alanını ve alt kapatma barını oluşturur."""
        top_grid = ctk.CTkFrame(self, fg_color="transparent")
        top_grid.pack(fill="x", padx=14, pady=(12, 8))
        top_grid.grid_columnconfigure(0, weight=1)
        top_grid.grid_columnconfigure(1, weight=0)
        top_grid.grid_columnconfigure(2, weight=1)

        self._build_side_info_card(
            top_grid,
            col=0,
            title=self.entry.get("left_title") or "⏪ Seçili Eski Sürüm",
            title_color="#ffb74d",
            path_str=self.cmp["old_path"],
            exists=self.cmp["old_exists"],
            size_str=self.cmp["old_size_str"],
            mtime_str=self.cmp["old_mtime_str"],
            extra_line=f"Arşivlenme: {self.cmp['backup_at_str']}",
        )

        mid_card = ctk.CTkFrame(top_grid, fg_color="#1d2733", corner_radius=8, width=250)
        mid_card.grid(row=0, column=1, sticky="ns", padx=8)
        mid_card.pack_propagate(False)
        ctk.CTkLabel(
            mid_card, text="⚖️ Sürüm Farkı", font=ctk.CTkFont(size=13, weight="bold"), text_color="#90caf9"
        ).pack(pady=(12, 4))
        ctk.CTkLabel(
            mid_card, text=fname, font=ctk.CTkFont(size=12, weight="bold"), wraplength=225
        ).pack(padx=10, pady=(0, 6))
        ctk.CTkLabel(
            mid_card, text=f"📏 {self.cmp['size_diff_txt']}", font=ctk.CTkFont(size=12), wraplength=225, text_color="#ffe082"
        ).pack(padx=10, pady=2)
        ctk.CTkLabel(
            mid_card, text=f"⏱️ Zaman Farkı: {self.cmp['date_diff_txt']}", font=ctk.CTkFont(size=12), wraplength=225, text_color="#a5d6a7"
        ).pack(padx=10, pady=2)
        self.hash_status_label = ctk.CTkLabel(
            mid_card, text="", font=ctk.CTkFont(size=11), wraplength=225, text_color="#b0bec5"
        )
        self.hash_status_label.pack(padx=10, pady=(4, 10))

        self._build_side_info_card(
            top_grid,
            col=2,
            title=self.entry.get("right_title") or ("🟢 Canlı Kaynaktaki Güncel Sürüm" if self.cmp.get("using_live_source") else "🟢 Ana Hedefteki Güncel Sürüm"),
            title_color="#81c784",
            path_str=self.cmp["new_path"],
            exists=self.cmp["new_exists"],
            size_str=self.cmp["new_size_str"],
            mtime_str=self.cmp["new_mtime_str"],
            extra_line=self.entry.get("right_extra_line") or (
                "Durum: Canlı kaynak dosya ile karşılaştırılıyor"
                if self.cmp.get("using_live_source")
                else ("Durum: " + ("Ana hedefte mevcut" if self.cmp["new_exists"] else "Ana hedefte mevcut değil"))
            ),
        )

        self.content_area = ctk.CTkFrame(self)
        self.content_area.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(
            footer, text="Kapat (ESC)", width=120, height=34, fg_color="#1f538d", command=self.destroy
        ).pack(side="right")

    def _build_side_info_card(self, parent, col, title, title_color, path_str, exists, size_str, mtime_str, extra_line):
        """Sol (eski) veya sağ (güncel) sürüm için dosya bilgi ve açma butonları kartını oluşturur."""
        card = ctk.CTkFrame(parent, fg_color="#23272e", corner_radius=8)
        card.grid(row=0, column=col, sticky="nsew")

        title_lbl = ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=13, weight="bold"), text_color=title_color, anchor="w"
        )
        title_lbl.pack(fill="x", padx=12, pady=(10, 4))
        if exists:
            self._bind_clickable_header(title_lbl, path_str, title_color)

        ctk.CTkLabel(
            card, text=f"📦 Boyut: {size_str}   •   📅 Tarih: {mtime_str}",
            font=ctk.CTkFont(size=12), anchor="w"
        ).pack(fill="x", padx=12, pady=2)

        ctk.CTkLabel(
            card, text=extra_line, font=ctk.CTkFont(size=11), text_color="#b0bec5", anchor="w"
        ).pack(fill="x", padx=12, pady=1)

        ctk.CTkLabel(
            card, text=f"Konum: {path_str or '-'}", font=ctk.CTkFont(size=11), text_color="#90a4ae",
            anchor="w", wraplength=390, justify="left"
        ).pack(fill="x", padx=12, pady=(2, 6))

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkButton(
            btn_row, text="📂 Dosyayı Aç", width=110, height=26,
            state="normal" if exists else "disabled",
            command=lambda p=path_str: self._open_external_file(p)
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            btn_row, text="📁 Klasörde Göster", width=130, height=26, fg_color="#37474f", hover_color="#455a64",
            state="normal" if exists else "disabled",
            command=lambda p=path_str: self._reveal_in_explorer(p)
        ).pack(side="left")

    def _bind_clickable_header(self, label_widget, path_str, base_color):
        """Başlık etiketini el imleciyle tıklanabilir yapar ve uygun görüntüleyicide dosyayı açar."""
        if not path_str or not os.path.isfile(path_str):
            return
        label_widget.configure(cursor="hand2")
        label_widget.bind("<Enter>", lambda _e: label_widget.configure(text_color="#ffffff"))
        label_widget.bind("<Leave>", lambda _e: label_widget.configure(text_color=base_color))
        label_widget.bind("<Button-1>", lambda _e, p=path_str: self._open_version_file_smart(p))

    def _get_diff_tags_for_path(self, path_str):
        """Karşılaştırılan her iki sürüm de mevcutsa verilen dosya yolu için satır farkı etiketlerini döndürür."""
        if not (self.cmp.get("old_exists") and self.cmp.get("new_exists")) or self.cmp.get("is_new_only"):
            return None
        old_lines = getattr(self, "_old_lines", None)
        new_lines = getattr(self, "_new_lines", None)
        if old_lines is None or new_lines is None:
            old_lines, _ = self._read_text_lines_safe(self.cmp["old_path"])
            new_lines, _ = self._read_text_lines_safe(self.cmp["new_path"])
        if old_lines is None or new_lines is None:
            return None
        old_tags, new_tags = compute_diff_line_tags(old_lines, new_lines)
        norm_target = os.path.normcase(os.path.abspath(path_str))
        if norm_target == os.path.normcase(os.path.abspath(self.cmp["old_path"])):
            return old_tags
        if norm_target == os.path.normcase(os.path.abspath(self.cmp["new_path"])):
            return new_tags
        return None

    def _open_version_file_smart(self, path_str):
        """Python/Markdown dosyalarını dahili görüntüleyicide, diğerlerini Windows varsayılan uygulamasıyla açar."""
        if not path_str or not os.path.isfile(path_str):
            messagebox.showwarning("Dosya Yok", f"Dosya bulunamadı:\n{path_str}", parent=self)
            return
        lower_p = path_str.lower()
        if lower_p.endswith((".py", ".pyw")):
            PyEditorDialog(
                self,
                path_str,
                diff_line_tags=self._get_diff_tags_for_path(path_str),
                source_context="backup_version",
            )
        elif lower_p.endswith(".md"):
            MarkdownViewerDialog(self, path_str, diff_line_tags=self._get_diff_tags_for_path(path_str))
        elif lower_p.endswith(".docx"):
            DocxViewerDialog(self, path_str)
        elif lower_p.endswith(".udf"):
            self._open_udf_version_file(path_str)
        else:
            self._open_external_file(path_str)

    def _open_external_file(self, path_str):
        """Belirtilen sürüm dosyasını çalıştırılabilir güvenlik onayıyla Windows varsayılan uygulamasıyla açar."""
        safe_open_file(path_str, parent=self)

    def _reveal_in_explorer(self, path_str):
        """Belirtilen sürüm dosyasını Windows Gezgini içinde seçili olarak gösterir."""
        reveal_in_explorer(path_str)

    def _load_content_comparison(self, fname):
        """Dosya uzantısına göre metin diff, görsel önizleme veya ikili öznitelik karşılaştırmasını yükler."""
        self._update_hash_badge()
        ext = os.path.splitext(fname)[1].lower()
        if ext in TEXT_EXTS:
            self._build_text_diff_view()
        elif ext in IMAGE_EXTS:
            self._build_image_diff_view()
        elif self._is_udf_comparison(fname):
            self._build_udf_diff_view()
        elif self._is_pdf_comparison(fname):
            self._build_pdf_diff_view()
        elif ext == ".docx":
            self._build_docx_diff_view()
        elif ext == ".doc":
            self._build_legacy_doc_diff_view()
        else:
            self._build_binary_diff_view()

    def _compute_file_sha256(self, path_str, max_mb=50):
        """Küçük ve orta boyutlu dosyalar için (sha256_ozeti, atlama_nedeni) demeti döndürür."""
        digest = compute_file_sha256(path_str, max_mb=max_mb)
        if digest == "OVERSIZE":
            return None, f"{max_mb} MB üzeri (atlanmış)"
        return digest, None

    def _apply_hash_badge_result(self, d_old, skip_old, d_new, skip_new):
        """Hesaplanan SHA-256 sonuçlarını orta özet kartındaki rozete yansıtır."""
        self._old_hash = d_old or skip_old
        self._new_hash = d_new or skip_new
        if d_old and d_new and not skip_old and not skip_new:
            if d_old == d_new:
                self.hash_status_label.configure(text="✅ İçerik Birebir Aynı (SHA-256)", text_color="#81c784")
            else:
                self.hash_status_label.configure(text="🔄 İçerik Farklı (SHA-256)", text_color="#ffb74d")
        elif skip_old or skip_new:
            self.hash_status_label.configure(text="ℹ️ Büyük Dosya (SHA-256 atlandı)", text_color="#b0bec5")
        elif not self.cmp["new_exists"]:
            self.hash_status_label.configure(text="⚠️ Güncel dosya hedefte bulunmuyor", text_color="#ef9a9a")

    def _update_hash_badge(self):
        """İki sürümün içerik eşitliğini (UI penceresinde arka plan iş parçacığında) SHA-256 üzerinden hesaplar."""
        if self.cmp.get("is_new_only"):
            self._old_hash = None
            d_new, skip_new = self._compute_file_sha256(self.cmp["new_path"])
            self._new_hash = d_new or skip_new
            self.hash_status_label.configure(text="🆕 Yeni Eklenen Dosya (Eski sürüm yok)", text_color="#90caf9")
            return
        if not hasattr(self, "after"):
            d_old, skip_old = self._compute_file_sha256(self.cmp["old_path"])
            d_new, skip_new = self._compute_file_sha256(self.cmp["new_path"])
            self._apply_hash_badge_result(d_old, skip_old, d_new, skip_new)
            return

        from threading import Thread
        from ib_ui.explorer.ib_window_utils import safe_after

        self.hash_status_label.configure(text="⏳ SHA-256 hesaplanıyor...", text_color="#b0bec5")
        old_p, new_p = self.cmp["old_path"], self.cmp["new_path"]

        def _hash_worker():
            d_o, s_o = self._compute_file_sha256(old_p)
            d_n, s_n = self._compute_file_sha256(new_p)
            safe_after(self, 0, self._apply_hash_badge_result, d_o, s_o, d_n, s_n)

        Thread(target=_hash_worker, daemon=True).start()

    @staticmethod
    def _read_text_lines_safe(path_str):
        """Metin dosyasını boyut limitiyle güvenli şekilde satır listesi olarak okur."""
        if not path_str or not os.path.isfile(path_str):
            return [], False
        try:
            sz = os.path.getsize(path_str)
            truncated = sz > MAX_TEXT_DIFF_BYTES
            with open(path_str, "r", encoding="utf-8", errors="replace") as fh:
                raw = fh.read(MAX_TEXT_DIFF_BYTES)
            return raw.splitlines(), truncated
        except OSError as err:
            return [f"(Dosya okunamadı: {err})"], False

    def _load_saved_font_size(self):
        """Veritabanında kayıtlı kod font boyutunu (9-16) okur; yoksa varsayılan 10 döndürür."""
        raw_val = "10"
        if self.db:
            try:
                raw_val = self.db.get_setting("diff_viewer_font_size", "10")
            except Exception:
                raw_val = "10"
        try:
            return max(9, min(16, int(raw_val)))
        except (TypeError, ValueError):
            return 10

    def _on_font_size_changed(self, choice):
        """ComboBox ile seçilen font boyutunu 3 metin kutusuna uygular ve veritabanına kaydeder."""
        try:
            size = max(9, min(16, int(choice)))
        except (TypeError, ValueError):
            return
        self._font_size = size
        if self.db:
            try:
                self.db.set_setting("diff_viewer_font_size", str(size))
            except Exception:
                pass
        for widget in (self._left_txt, self._right_txt, self._unified_txt):
            if widget is not None and widget.winfo_exists():
                widget.configure(font=("Consolas", size))
        if self._unified_txt is not None and self._unified_txt.winfo_exists():
            self._unified_txt.tag_configure("hdr", foreground="#90caf9", font=("Consolas", size, "bold"))

    def _extract_python_line_tags(self, lines):
        """Standart Python renklendiricisiyle saf kod satırlarının sözdizimi etiket aralıklarını çıkarır."""
        if not self._is_python or not lines:
            return {}
        tmp = tk.Text(self)
        try:
            tmp.insert("1.0", "\n".join(lines))
            setup_python_syntax_tags(tmp)
            highlight_python_syntax(tmp, highlight_context_vars=False)
            per_line = {}
            for tag in PY_SYNTAX_TAGS:
                ranges = tmp.tag_ranges(tag)
                for idx in range(0, len(ranges), 2):
                    s_line, s_col = map(int, str(ranges[idx]).split("."))
                    e_line, e_col = map(int, str(ranges[idx + 1]).split("."))
                    for ln in range(s_line, e_line + 1):
                        c0 = s_col if ln == s_line else 0
                        c1 = e_col if ln == e_line else len(lines[ln - 1])
                        if c1 > c0:
                            per_line.setdefault(ln, []).append((tag, c0, c1))
            return per_line
        finally:
            tmp.destroy()

    @staticmethod
    def _insert_highlighted_line(widget, row_idx, prefix, code_text, diff_tag=None, py_tags=None):
        """Metin kutusuna önekiyle satırı ekler ve varsa Python sözdizimi etiketlerini uygular."""
        widget.insert("end", f"{prefix}{code_text}\n", diff_tag)
        if py_tags:
            p_len = len(prefix)
            for py_tag, c0, c1 in py_tags:
                widget.tag_add(py_tag, f"{row_idx}.{p_len + c0}", f"{row_idx}.{p_len + c1}")
        return row_idx + 1

    def _build_text_diff_view(self):
        """Metin/kod dosyaları için yan yana hizalı ve birleşik diff görünümünü oluşturur."""
        if not self.cmp["old_exists"] and not self.cmp["new_exists"]:
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text="⚠️ Çevrimdışı Görünüm: Hedef disk takılı olmadığı veya dosyalar diskte bulunamadığı için metin içeriği okunamıyor. Aşağıda veritabanı öznitelik özeti gösterilmektedir.",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
                wraplength=1080,
                justify="left",
            ).pack(anchor="w", padx=14, pady=10)
            self._build_binary_diff_view()
            return

        self._old_lines, trunc_o = self._read_text_lines_safe(self.cmp["old_path"])
        self._new_lines, trunc_n = self._read_text_lines_safe(self.cmp["new_path"])
        self._old_py_tags = self._extract_python_line_tags(self._old_lines)
        self._new_py_tags = self._extract_python_line_tags(self._new_lines)
        self._truncated_note = " (Not: Büyük dosya nedeniyle ilk 256 KB karşılaştırılıyor)" if (trunc_o or trunc_n) else ""

        top_bar = ctk.CTkFrame(self.content_area, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(8, 4))

        if self.cmp.get("is_new_only") and self.cmp["new_exists"]:
            stat_txt = "🆕 Yeni Eklenen Dosya — Yalnızca Güncel Sürüm Gösteriliyor"
            stat_clr = "#81c784"
        elif not self.cmp["old_exists"]:
            stat_txt = "⚠️ ESKİ SÜRÜM CİHAZINA ERİŞİLEMEDİ — KARŞILAŞTIRMA YAPILAMIYOR"
            stat_clr = "#ffb74d"
        elif not self.cmp["new_exists"]:
            stat_txt = "⚠️ GÜNCEL DOSYAYA ERİŞİLEMEDİ — YALNIZCA ESKİ SÜRÜM GÖSTERİLİYOR"
            stat_clr = "#ffb74d"
        else:
            sm = difflib.SequenceMatcher(None, self._old_lines, self._new_lines)
            self._diff_opcodes = sm.get_opcodes()
            added = sum(j2 - j1 for tag, _, _, j1, j2 in self._diff_opcodes if tag in ("insert", "replace"))
            removed = sum(i2 - i1 for tag, i1, i2, _, _ in self._diff_opcodes if tag in ("delete", "replace"))
            stat_txt = f"📊 Satır Değişimi: +{added} eklendi  •  -{removed} silindi/değişti{self._truncated_note}"
            stat_clr = "#90caf9"

        ctk.CTkLabel(
            top_bar,
            text=stat_txt,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=stat_clr,
        ).pack(side="left")

        mode_seg = ctk.CTkSegmentedButton(
            top_bar,
            values=["Yan Yana Karşılaştır", "Birleşik Fark (Unified)"],
            command=self._on_diff_mode_switch,
        )
        mode_seg.set("Yan Yana Karşılaştır")
        mode_seg.pack(side="right")

        self.font_size_combo = ctk.CTkComboBox(
            top_bar,
            values=[str(sz) for sz in range(9, 17)],
            variable=self._font_size_var,
            width=68,
            state="readonly",
            command=self._on_font_size_changed,
        )
        self.font_size_combo.set(str(self._font_size))
        self.font_size_combo.pack(side="right", padx=(4, 10))
        ctk.CTkLabel(
            top_bar,
            text="🔤 Yazı Boyutu:",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
        ).pack(side="right")

        self.diff_container = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.diff_container.pack(fill="both", expand=True, padx=10, pady=(2, 10))
        self._render_side_by_side_text()

    def _on_diff_mode_switch(self, choice):
        """Yan yana görünüm ile birleşik diff görünümü arasında geçiş yapar."""
        for w in self.diff_container.winfo_children():
            w.destroy()
        if "Birleşik" in choice:
            self._render_unified_text()
        else:
            self._render_side_by_side_text()

    def _jump_to_change(self, step):
        """Yan yana karşılaştırma görünümünde bir önceki (-1) veya sonraki (+1) değişiklik bloğuna kaydırır."""
        if not self._change_rows or self._left_txt is None or self._right_txt is None:
            return
        if not (self._left_txt.winfo_exists() and self._right_txt.winfo_exists()):
            return
        total_changes = len(self._change_rows)
        if self._change_idx < 0:
            self._change_idx = 0 if step > 0 else total_changes - 1
        else:
            self._change_idx = (self._change_idx + step) % total_changes

        target_row = self._change_rows[self._change_idx]
        total_rows = max(1, int(self._left_txt.index("end-1c").split(".")[0]))
        frac = max(0.0, min(1.0, (target_row - 4) / total_rows))
        self._left_txt.yview_moveto(frac)
        self._right_txt.yview_moveto(frac)

    def _render_side_by_side_text(self):
        """İki senkronize metin kutusu içinde eski ve güncel sürümleri renkli vurgularla yan yana çizer."""
        self._change_rows = []
        self._change_idx = -1
        hdr = ctk.CTkFrame(self.diff_container, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 3))
        old_hdr = ctk.CTkLabel(hdr, text="⏪ Seçili Eski Sürüm", font=ctk.CTkFont(size=12, weight="bold"), text_color="#ffb74d")
        old_hdr.pack(side="left", expand=True)
        self._bind_clickable_header(old_hdr, self.cmp.get("old_path"), "#ffb74d")

        nav_box = ctk.CTkFrame(hdr, fg_color="transparent")
        nav_box.pack(side="left", padx=4)
        self._prev_chg_btn = ctk.CTkButton(
            nav_box, text="⬆️", width=30, height=24, fg_color="#2d3748", hover_color="#4a5568",
            command=lambda: self._jump_to_change(-1),
        )
        self._prev_chg_btn.pack(side="left", padx=(0, 3))
        self._next_chg_btn = ctk.CTkButton(
            nav_box, text="⬇️", width=30, height=24, fg_color="#2d3748", hover_color="#4a5568",
            command=lambda: self._jump_to_change(1),
        )
        self._next_chg_btn.pack(side="left")

        new_hdr = ctk.CTkLabel(hdr, text="🟢 Güncel Sürüm", font=ctk.CTkFont(size=12, weight="bold"), text_color="#81c784")
        new_hdr.pack(side="left", expand=True)
        self._bind_clickable_header(new_hdr, self.cmp.get("new_path"), "#81c784")

        body = tk.Frame(self.diff_container, bg="#1e1e1e")
        body.pack(fill="both", expand=True)

        scroll_y = tk.Scrollbar(body, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        txt_opts = {
            "bg": "#1a1d24", "fg": "#e2e8f0", "font": ("Consolas", self._font_size),
            "wrap": "none", "relief": "flat", "padx": 6, "pady": 6,
        }
        left_txt = tk.Text(body, **txt_opts)
        right_txt = tk.Text(body, **txt_opts)
        self._left_txt = left_txt
        self._right_txt = right_txt
        self._unified_txt = None
        left_txt.pack(side="left", fill="both", expand=True, padx=(0, 2))
        right_txt.pack(side="left", fill="both", expand=True, padx=(2, 0))

        def _sync_scroll(*args):
            left_txt.yview(*args)
            right_txt.yview(*args)

        def _on_mousewheel(event):
            delta = -1 * (event.delta // 120) if event.delta else 0
            if delta:
                left_txt.yview_scroll(delta, "units")
                right_txt.yview_scroll(delta, "units")
            return "break"

        scroll_y.config(command=_sync_scroll)
        left_txt.config(yscrollcommand=lambda f, l: (scroll_y.set(f, l), right_txt.yview_moveto(f)))
        right_txt.config(yscrollcommand=lambda f, l: (scroll_y.set(f, l), left_txt.yview_moveto(f)))
        left_txt.bind("<MouseWheel>", _on_mousewheel)
        right_txt.bind("<MouseWheel>", _on_mousewheel)

        for widget in (left_txt, right_txt):
            widget.tag_configure("del", background=DIFF_LINE_BG_COLORS["del"], foreground="#ffcdd2")
            widget.tag_configure("ins", background=DIFF_LINE_BG_COLORS["ins"], foreground="#c8e6c9")
            widget.tag_configure("chg", background=DIFF_LINE_BG_COLORS["chg"], foreground="#ffe082")
            widget.tag_configure("pad", background="#23262e", foreground="#64748b")
            widget.tag_configure(
                "offline_warn",
                foreground="#ffb74d",
                background="#33261a",
                font=("Segoe UI", max(11, self._font_size), "bold"),
            )
            if self._is_python:
                setup_python_syntax_tags(widget)

        if self.cmp.get("is_new_only") and self.cmp["new_exists"]:
            r_row = 1
            for n_ln, line_txt in enumerate(self._new_lines, 1):
                r_row = self._insert_highlighted_line(
                    right_txt, r_row, f"{n_ln:>4} | ", line_txt, None, self._new_py_tags.get(n_ln)
                )
        elif not self.cmp["old_exists"]:
            left_txt.insert("end", "\n  ⚠️ ESKİ SÜRÜMÜN BULUNDUĞU CİHAZA / DİSKE ERİŞİLEMİYOR.\n\n", "offline_warn")
            left_txt.insert("end", "  YEDEK DİSKİ TAKILI OLMAYABİLİR VEYA DOSYA KONUMUNDA BULUNAMADI.\n\n", "offline_warn")
            left_txt.insert("end", f"  Beklenen Konum:\n  {self.cmp['old_path']}\n", "pad")
            r_row = 1
            for n_ln, line_txt in enumerate(self._new_lines, 1):
                r_row = self._insert_highlighted_line(
                    right_txt, r_row, f"{n_ln:>4} | ", line_txt, None, self._new_py_tags.get(n_ln)
                )
        elif not self.cmp["new_exists"]:
            right_txt.insert("end", "\n  ⚠️ GÜNCEL DOSYANIN BULUNDUĞU CİHAZA / DİSKE ERİŞİLEMİYOR.\n\n", "offline_warn")
            right_txt.insert("end", "  HEDEF / KAYNAK DİSK TAKILI OLMAYABİLİR VEYA DOSYA SİLİNMİŞ OLABİLİR.\n\n", "offline_warn")
            right_txt.insert("end", f"  Beklenen Konum:\n  {self.cmp['new_path']}\n", "pad")
            l_row = 1
            for o_ln, line_txt in enumerate(self._old_lines, 1):
                l_row = self._insert_highlighted_line(
                    left_txt, l_row, f"{o_ln:>4} | ", line_txt, None, self._old_py_tags.get(o_ln)
                )
        else:
            l_row, r_row = 1, 1
            opcodes = getattr(self, "_diff_opcodes", None)
            if opcodes is None:
                opcodes = difflib.SequenceMatcher(None, self._old_lines, self._new_lines).get_opcodes()
            for tag, i1, i2, j1, j2 in opcodes:
                if tag == "equal":
                    for offset in range(i2 - i1):
                        o_ln, n_ln = i1 + offset + 1, j1 + offset + 1
                        l_row = self._insert_highlighted_line(left_txt, l_row, f"{o_ln:>4} | ", self._old_lines[o_ln - 1], None, self._old_py_tags.get(o_ln))
                        r_row = self._insert_highlighted_line(right_txt, r_row, f"{n_ln:>4} | ", self._new_lines[n_ln - 1], None, self._new_py_tags.get(n_ln))
                elif tag == "delete":
                    self._change_rows.append(l_row)
                    for i in range(i1, i2):
                        o_ln = i + 1
                        l_row = self._insert_highlighted_line(left_txt, l_row, f"{o_ln:>4} - ", self._old_lines[i], "del", self._old_py_tags.get(o_ln))
                        r_row = self._insert_highlighted_line(right_txt, r_row, "     |", "", "pad")
                elif tag == "insert":
                    self._change_rows.append(l_row)
                    for j in range(j1, j2):
                        n_ln = j + 1
                        l_row = self._insert_highlighted_line(left_txt, l_row, "     |", "", "pad")
                        r_row = self._insert_highlighted_line(right_txt, r_row, f"{n_ln:>4} + ", self._new_lines[j], "ins", self._new_py_tags.get(n_ln))
                elif tag == "replace":
                    self._change_rows.append(l_row)
                    span = max(i2 - i1, j2 - j1)
                    for off in range(span):
                        if i1 + off < i2:
                            o_ln = i1 + off + 1
                            l_row = self._insert_highlighted_line(left_txt, l_row, f"{o_ln:>4} ~ ", self._old_lines[o_ln - 1], "chg", self._old_py_tags.get(o_ln))
                        else:
                            l_row = self._insert_highlighted_line(left_txt, l_row, "     |", "", "pad")
                        if j1 + off < j2:
                            n_ln = j1 + off + 1
                            r_row = self._insert_highlighted_line(right_txt, r_row, f"{n_ln:>4} ~ ", self._new_lines[n_ln - 1], "chg", self._new_py_tags.get(n_ln))
                        else:
                            r_row = self._insert_highlighted_line(right_txt, r_row, "     |", "", "pad")

        has_changes = bool(self._change_rows)
        self._prev_chg_btn.configure(state="normal" if has_changes else "disabled")
        self._next_chg_btn.configure(state="normal" if has_changes else "disabled")
        if self._is_python:
            insert_python_color_swatches(left_txt)
            insert_python_color_swatches(right_txt)
        left_txt.config(state="disabled")
        right_txt.config(state="disabled")

    def _render_unified_text(self):
        """Unified diff formatındaki satır farklarını renkli tek bir metin alanında gösterir."""
        body = tk.Frame(self.diff_container, bg="#1e1e1e")
        body.pack(fill="both", expand=True)
        scroll_y = tk.Scrollbar(body, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        txt = tk.Text(
            body, bg="#1a1d24", fg="#e2e8f0", font=("Consolas", self._font_size),
            wrap="none", relief="flat", padx=8, pady=8, yscrollcommand=scroll_y.set
        )
        self._unified_txt = txt
        self._left_txt = None
        self._right_txt = None
        txt.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=txt.yview)

        txt.tag_configure("hdr", foreground="#90caf9", font=("Consolas", self._font_size, "bold"))
        txt.tag_configure("hunk", foreground="#ce93d8", background="#282336")
        txt.tag_configure("add", foreground="#c8e6c9", background=DIFF_LINE_BG_COLORS["ins"])
        txt.tag_configure("rem", foreground="#ffcdd2", background=DIFF_LINE_BG_COLORS["del"])
        if self._is_python:
            setup_python_syntax_tags(txt)

        diff_lines = list(difflib.unified_diff(
            self._old_lines, self._new_lines,
            fromfile="Eski Sürüm (_ib_versions)", tofile="Güncel Sürüm (Hedef)", lineterm=""
        ))
        if not diff_lines:
            txt.insert("end", "✅ İki dosya içeriği satır bazında birebir aynıdır.\n", "hdr")
        else:
            cur_row, old_ln, new_ln, hunk_idx = 1, 1, 1, 0
            for line in diff_lines:
                if line.startswith(("+++", "---")):
                    cur_row = self._insert_highlighted_line(txt, cur_row, "", line, "hdr")
                elif line.startswith("@@"):
                    m_hunk = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
                    if m_hunk:
                        old_ln = int(m_hunk.group(1))
                        old_cnt = int(m_hunk.group(2)) if m_hunk.group(2) is not None else 1
                        new_ln = int(m_hunk.group(3))
                        new_cnt = int(m_hunk.group(4)) if m_hunk.group(4) is not None else 1
                        hunk_idx += 1
                        old_span = f"Satır {old_ln}–{old_ln + old_cnt - 1} ({old_cnt} satır)" if old_cnt > 0 else f"Satır {old_ln} (0 satır)"
                        new_span = f"Satır {new_ln}–{new_ln + new_cnt - 1} ({new_cnt} satır)" if new_cnt > 0 else f"Satır {new_ln} (0 satır)"
                        hunk_txt = f"📍 Değişiklik Bloğu #{hunk_idx}  •  Eski: {old_span}  →  Güncel: {new_span}"
                    else:
                        hunk_txt = line
                    cur_row = self._insert_highlighted_line(txt, cur_row, "", hunk_txt, "hunk")
                elif line.startswith("+"):
                    cur_row = self._insert_highlighted_line(txt, cur_row, f"     {new_ln:>4} + ", line[1:], "add", self._new_py_tags.get(new_ln))
                    new_ln += 1
                elif line.startswith("-"):
                    cur_row = self._insert_highlighted_line(txt, cur_row, f"{old_ln:>4}      - ", line[1:], "rem", self._old_py_tags.get(old_ln))
                    old_ln += 1
                elif line.startswith(" "):
                    cur_row = self._insert_highlighted_line(txt, cur_row, f"{old_ln:>4} {new_ln:>4} | ", line[1:], None, self._old_py_tags.get(old_ln))
                    old_ln += 1
                    new_ln += 1
                else:
                    cur_row = self._insert_highlighted_line(txt, cur_row, "", line, None)
        if self._is_python:
            insert_python_color_swatches(txt)
        txt.config(state="disabled")
