"""Markdown Editör için hafif MD sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme (Split View) Mixin'i."""

import os
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser
import customtkinter as ctk
from ib_core.ib_safety_utils import get_session_preview_dir
from ib_editor.ib_py_editor_ops import atomic_text_undo
from ib_ui.explorer.ib_window_utils import Debouncer
from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
from ib_ui.viewers.ib_md_html_helpers import write_browser_preview_html
from ib_ui.viewers.ib_md_insert_mixin import MD_HEX_COLOR_RE, normalize_hex_color_for_picker
from ib_ui.viewers.ib_md_productivity import (
    align_markdown_tables,
    compute_markdown_stats,
    convert_markdown_to_html,
    generate_markdown_toc,
    get_markdown_template,
    renumber_ordered_lists,
)

_RAW_MD_HEADING_RE = re.compile(r"^(#{1,6})[ \t]+.*$")
_RAW_MD_QUOTE_RE = re.compile(r"^[ \t]*>.*$")
_RAW_MD_ALERT_RE = re.compile(r"^[ \t]*>[ \t]*\[!(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]", re.I)
_RAW_MD_CHECK_RE = re.compile(r"^([ \t]*[-*+][ \t]+\[([ xX])\])")
_RAW_MD_LIST_RE = re.compile(r"^([ \t]*(?:[-*+]|\d+[.)])[ \t]+)")
_RAW_MD_INLINE_PATTERNS = (
    ("md_syn_code", re.compile(r"`[^`\n]+`")),
    ("md_syn_bold", re.compile(r"(?<!\*)\*\*(?!\s)(?:(?!\*\*|<|>)[^\n])+(?<!\s)\*\*(?!\*)|(?<!\w)__(?!\s)[^_\n<>]+(?<!\s)__(?!\w)")),
    ("md_syn_italic", re.compile(r"(?<!\*)(?<!\w)\*(?!\s)(?!\.[a-zA-Z0-9])(?=[^*\n<>]*\w)[^*\n<>]+(?<!\s)\*(?!\*)|(?<!\w)_(?!\s)(?=[^_\n<>]*\w)[^_\n<>]+(?<!\s)_(?!\w)")),
    ("md_syn_strike", re.compile(r"~~[^~\n]+~~")),
    ("md_syn_link", re.compile(r"!?\[[^\]]*\]\([^)\n]+\)")),
)
_RAW_MD_SYNTAX_TAGS = (
    "md_syn_h1", "md_syn_h2", "md_syn_h3", "md_syn_h4",
    "md_syn_bold", "md_syn_italic", "md_syn_strike",
    "md_syn_code", "md_syn_fence", "md_syn_quote", "md_syn_alert",
    "md_syn_link", "md_syn_list", "md_syn_check_todo", "md_syn_check_done",
)


def setup_raw_md_syntax_tags(text_widget, base_size=12):
    """Ham Markdown düzenleme alanı için koyu tema sözdizimi renklendirme etiketlerini yapılandırır."""
    sz = max(9, min(22, int(base_size)))
    mono = "Consolas"
    text_widget.tag_configure("md_syn_h1", foreground="#79c0ff", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_h2", foreground="#58a6ff", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_h3", foreground="#a5d6ff", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_h4", foreground="#d2a8ff", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_bold", foreground="#ffffff", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_italic", foreground="#d2a8ff", font=(mono, sz, "italic"))
    text_widget.tag_configure("md_syn_strike", foreground="#8b949e", font=(mono, sz, "overstrike"))
    text_widget.tag_configure("md_syn_code", foreground="#ffa657", background="#2d333b")
    text_widget.tag_configure("md_syn_fence", foreground="#7ee787", background="#161b22")
    text_widget.tag_configure("md_syn_quote", foreground="#9ecbff", font=(mono, sz, "italic"))
    text_widget.tag_configure("md_syn_alert", foreground="#ffb74d", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_link", foreground="#58a6ff", underline=True)
    text_widget.tag_configure("md_syn_list", foreground="#ffa657", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_check_todo", foreground="#90a4ae", font=(mono, sz, "bold"))
    text_widget.tag_configure("md_syn_check_done", foreground="#66bb6a", font=(mono, sz, "bold"))
    for top_tag in ("search_match", "search_current", "search_active", "sel"):
        try:
            text_widget.tag_raise(top_tag)
        except tk.TclError:
            pass


def _is_dark_hex_color(norm_hex):
    """6 haneli #rrggbb renginin koyu editör arka planında okunamayacak kadar koyu olup olmadığını hesaplar."""
    try:
        r = int(norm_hex[1:3], 16)
        g = int(norm_hex[3:5], 16)
        b = int(norm_hex[5:7], 16)
        return (0.299 * r + 0.587 * g + 0.114 * b) < 65.0
    except Exception:
        return False


def _apply_hex_color_tags_to_line(text_widget, line_no, line, font_size, hex_tags_set, configured_hex_tags):
    """Bir Markdown satırındaki #hex renk kodlarını kendi gerçek font renkleriyle (çok koyu renklerde açık zeminle) vurgular."""
    for m in MD_HEX_COLOR_RE.finditer(line):
        norm_hex = normalize_hex_color_for_picker(m.group(0))
        hex_tag = f"md_syn_hex_{norm_hex[1:]}"
        if hex_tag not in configured_hex_tags:
            cfg = {"foreground": norm_hex, "font": ("Consolas", font_size, "bold")}
            cfg["background"] = "#d0d7de" if _is_dark_hex_color(norm_hex) else ""
            try:
                text_widget.tag_configure(hex_tag, **cfg)
                configured_hex_tags.add(hex_tag)
                hex_tags_set.add(hex_tag)
            except tk.TclError:
                continue
        text_widget.tag_add(hex_tag, f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")


def apply_raw_markdown_syntax_highlighting(text_widget, text=None, base_size=12):
    """Ham Markdown metnine başlık, kalın, italik, kod, kod bloğu, alıntı, bağlantı, görev listesi ve #hex renk kodları vurgusunu uygular."""
    setup_raw_md_syntax_tags(text_widget, base_size=base_size)
    sz = max(9, min(22, int(base_size)))
    for tag in _RAW_MD_SYNTAX_TAGS:
        text_widget.tag_remove(tag, "1.0", "end")
    hex_tags_set = getattr(text_widget, "_md_syn_hex_tags", None)
    if hex_tags_set is None:
        hex_tags_set = set()
        setattr(text_widget, "_md_syn_hex_tags", hex_tags_set)
    for h_tag in list(hex_tags_set):
        text_widget.tag_remove(h_tag, "1.0", "end")

    src = text_widget.get("1.0", "end-1c") if text is None else (text or "")
    if not src:
        return

    configured_hex_tags = set()
    in_fence = False
    for line_no, line in enumerate(src.split("\n"), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            text_widget.tag_add("md_syn_fence", f"{line_no}.0", f"{line_no}.end")
            in_fence = not in_fence
            continue
        if in_fence:
            text_widget.tag_add("md_syn_fence", f"{line_no}.0", f"{line_no}.end")
            continue

        m_h = _RAW_MD_HEADING_RE.match(line)
        if m_h:
            lvl = len(m_h.group(1))
            h_tag = f"md_syn_h{min(lvl, 4)}"
            text_widget.tag_add(h_tag, f"{line_no}.0", f"{line_no}.end")
            _apply_hex_color_tags_to_line(text_widget, line_no, line, sz, hex_tags_set, configured_hex_tags)
            continue

        if _RAW_MD_ALERT_RE.match(line):
            text_widget.tag_add("md_syn_alert", f"{line_no}.0", f"{line_no}.end")
        elif _RAW_MD_QUOTE_RE.match(line):
            text_widget.tag_add("md_syn_quote", f"{line_no}.0", f"{line_no}.end")
        else:
            m_chk = _RAW_MD_CHECK_RE.match(line)
            if m_chk:
                chk_tag = "md_syn_check_done" if m_chk.group(2).lower() == "x" else "md_syn_check_todo"
                text_widget.tag_add(chk_tag, f"{line_no}.0", f"{line_no}.{m_chk.end(1)}")
            else:
                m_lst = _RAW_MD_LIST_RE.match(line)
                if m_lst:
                    text_widget.tag_add("md_syn_list", f"{line_no}.0", f"{line_no}.{m_lst.end(1)}")

        code_spans = []
        for tag_name, pat in _RAW_MD_INLINE_PATTERNS:
            for m in pat.finditer(line):
                if tag_name == "md_syn_code":
                    code_spans.append((m.start(), m.end()))
                    text_widget.tag_add(tag_name, f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")
                elif not any(m.start() < ce and m.end() > cs for cs, ce in code_spans):
                    text_widget.tag_add(tag_name, f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")

        _apply_hex_color_tags_to_line(text_widget, line_no, line, sz, hex_tags_set, configured_hex_tags)

    if configured_hex_tags:
        for h_tag in configured_hex_tags:
            try:
                text_widget.tag_raise(h_tag)
            except tk.TclError:
                pass
        for top_tag in ("search_match", "search_current", "search_active", "sel"):
            try:
                text_widget.tag_raise(top_tag)
            except tk.TclError:
                pass


class MarkdownToolsMixin:
    """Markdown Editör için sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme araçlarını sağlar."""

    def _init_md_visual_state(self):
        """Sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme durumlarını başlatır."""
        self.gutter_visible = True
        self._gutter_line_count = 0
        self.split_preview_visible = False
        self._syncing_split_scroll = False
        self._md_visual_debouncer = Debouncer(self)

    def _build_md_gutter(self, parent_frame):
        """Düzenleme modu için sol satır numaraları (Gutter) bileşenini oluşturur."""
        self.gutter = tk.Text(
            parent_frame,
            width=5,
            bg="#16191f",
            fg="#6e7681",
            font=("Consolas", self.base_size),
            padx=6,
            pady=14,
            bd=0,
            highlightthickness=0,
            takefocus=0,
            state="disabled",
        )
        self.gutter.bind("<MouseWheel>", lambda e: self.doc_text.yview_scroll(int(-1 * (e.delta / 120)), "units"))
        self.gutter.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)

    def _build_split_preview_panel(self, paned_parent):
        """Bölünmüş görünüm (Split View) için sağ tarafta açılacak canlı biçimli önizleme panelini oluşturur."""
        self.split_preview_wrap = tk.Frame(paned_parent, bg="#181b20", bd=0)

        hdr = ctk.CTkFrame(self.split_preview_wrap, fg_color="#20252f", height=26, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(
            hdr, text="👁️ Canlı Biçimli Önizleme", font=ctk.CTkFont(size=11, weight="bold"), text_color="#90caf9"
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            hdr, text="×", width=24, height=20, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=12, weight="bold"), command=lambda: self.toggle_split_preview(show=False),
        ).pack(side="right", padx=6)

        inner = tk.Frame(self.split_preview_wrap, bg="#181b20", bd=0)
        inner.pack(fill="both", expand=True)

        self.split_v_scroll = ttk.Scrollbar(inner, orient="vertical")
        self.split_v_scroll.pack(side="right", fill="y")

        self.split_preview_text = tk.Text(
            inner,
            bg="#181b20",
            fg="#e6edf3",
            selectbackground="#264f78",
            font=("Segoe UI", self.base_size),
            wrap="word",
            padx=18,
            pady=12,
            bd=0,
            highlightthickness=0,
            state="disabled",
            yscrollcommand=self.split_v_scroll.set,
        )
        self.split_preview_text.pack(side="left", fill="both", expand=True)
        self.split_preview_text.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.split_v_scroll.config(command=self.split_preview_text.yview)

    def _sync_doc_yscroll(self, first, last):
        """Editör dikey kaydırıldığında kaydırma çubuğunu, Gutter'ı ve açıksa Bölünmüş Önizlemeyi senkronize eder."""
        if hasattr(self, "v_scroll"):
            self.v_scroll.set(first, last)
        if hasattr(self, "gutter") and self.gutter.winfo_ismapped():
            try:
                self.gutter.yview_moveto(first)
            except tk.TclError:
                pass
        if getattr(self, "split_preview_visible", False) and not getattr(self, "_syncing_split_scroll", False):
            self._sync_split_preview_scroll(first)

    def _on_doc_v_scroll(self, *args):
        """Dikey kaydırma çubuğu sürüklendiğinde editörü, Gutter'ı ve Bölünmüş Önizlemeyi birlikte kaydırır."""
        self.doc_text.yview(*args)
        if hasattr(self, "gutter") and self.gutter.winfo_ismapped():
            try:
                self.gutter.yview(*args)
            except tk.TclError:
                pass
        if getattr(self, "split_preview_visible", False):
            try:
                self._sync_split_preview_scroll(self.doc_text.yview()[0])
            except tk.TclError:
                pass

    def _sync_split_preview_scroll(self, first_frac):
        """Bölünmüş önizleme panelini editörün oransal dikey kaydırma konumuna hizalar."""
        if not hasattr(self, "split_preview_text") or not getattr(self, "split_preview_visible", False):
            return
        self._syncing_split_scroll = True
        try:
            self.split_preview_text.yview_moveto(first_frac)
        except tk.TclError:
            pass
        finally:
            self._syncing_split_scroll = False

    def _refresh_gutter_visibility_and_numbers(self, force=False):
        """Satır numaraları (Gutter) panelinin görünürlüğünü moda göre ayarlar ve satır numaralarını günceller."""
        if not hasattr(self, "gutter"):
            return
        should_show = (not getattr(self, "read_only", True)) and bool(getattr(self, "gutter_visible", True))
        if not should_show:
            if self.gutter.winfo_ismapped():
                self.gutter.pack_forget()
            return
        if not self.gutter.winfo_ismapped():
            self.gutter.pack(side="left", fill="y", before=self.doc_text)

        try:
            total_lines = max(1, int(self.doc_text.index("end-1c").split(".")[0]))
        except tk.TclError:
            total_lines = max(1, int(getattr(self, "line_count", 1) or 1))

        if force or total_lines != getattr(self, "_gutter_line_count", 0):
            self._gutter_line_count = total_lines
            digits = max(4, len(str(total_lines)) + 1)
            nums_txt = "\n".join(str(i) for i in range(1, total_lines + 1))
            self.gutter.configure(state="normal", width=digits, font=("Consolas", self.base_size))
            self.gutter.delete("1.0", "end")
            self.gutter.insert("1.0", nums_txt)
            self.gutter.configure(state="disabled")
        try:
            self.gutter.yview_moveto(self.doc_text.yview()[0])
        except tk.TclError:
            pass

    def toggle_md_gutter(self, show=None):
        """Düzenleme modunda satır numaraları (Gutter) görünümünü açar veya kapatır."""
        target = (not getattr(self, "gutter_visible", True)) if show is None else bool(show)
        self.gutter_visible = target
        self._refresh_gutter_visibility_and_numbers(force=True)
        self._set_status_notice("🔢 Satır Numaraları: Açık" if target else "🔢 Satır Numaraları: Kapalı")
        return "break"

    def _apply_raw_md_highlight_now(self):
        """Düzenleme veya ham kaynak modunda Markdown sözdizimi vurgulamayı hemen uygular."""
        if not hasattr(self, "doc_text"):
            return
        if not getattr(self, "read_only", True) or getattr(self, "raw_mode", False):
            try:
                apply_raw_markdown_syntax_highlighting(self.doc_text, base_size=self.base_size)
            except tk.TclError:
                pass

    def _schedule_raw_md_highlight(self, delay_ms=180):
        """Ham Markdown sözdizimi vurgulamayı yazma sırasında gecikmeli (debounce) olarak zamanlar."""
        if hasattr(self, "_md_visual_debouncer"):
            self._md_visual_debouncer.schedule("md_highlight", delay_ms, self._apply_raw_md_highlight_now)

    def _schedule_split_preview_refresh(self, delay_ms=300):
        """Canlı Bölünmüş Önizleme açıksa metin değiştikten kısa süre sonra sağ paneli yeniden çizer."""
        if getattr(self, "split_preview_visible", False) and hasattr(self, "_md_visual_debouncer"):
            self._md_visual_debouncer.schedule("md_split_preview", delay_ms, self.refresh_split_preview_now)

    def refresh_split_preview_now(self):
        """Sağ taraftaki Canlı Bölünmüş Önizleme panelini güncel ham Markdown metninden hemen çizer."""
        if not getattr(self, "split_preview_visible", False) or not hasattr(self, "split_preview_text"):
            return
        try:
            scroll_frac = self.doc_text.yview()[0]
        except tk.TclError:
            scroll_frac = 0.0

        content = self.get_content()
        base_d = getattr(self, "base_dir", "") or (
            os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
        )
        try:
            self.split_preview_text.configure(state="normal", font=("Segoe UI", self.base_size))
            self.split_preview_text.delete("1.0", "end")
            render_markdown_to_text(
                self.split_preview_text,
                content,
                base_size=self.base_size,
                toc_out=None,
                base_dir=base_d,
                img_max_w=460,
            )
            self.split_preview_text.configure(state="disabled")
            self._sync_split_preview_scroll(scroll_frac)
        except tk.TclError:
            pass

    def toggle_split_preview(self, show=None):
        """Sol editör + sağ canlı biçimli önizleme (Split View) görünümünü açar veya kapatır (Ctrl+Shift+P)."""
        target = (not getattr(self, "split_preview_visible", False)) if show is None else bool(show)
        if target and getattr(self, "read_only", True):
            if getattr(self, "is_protected_context", False):
                self._set_status_notice("🔒 Korumalı belgede bölünmüş düzenleme için Farklı Kaydet & Düzenle kullanın")
                return "break"
            self.set_read_only(False)

        if target == getattr(self, "split_preview_visible", False):
            return "break"

        self.split_preview_visible = target
        if target:
            self.editor_paned.add(self.split_preview_wrap, minsize=260, stretch="always")
            self.refresh_split_preview_now()
            self._set_status_notice("◫ Canlı Bölünmüş Önizleme Açık")
        else:
            try:
                self.editor_paned.forget(self.split_preview_wrap)
            except tk.TclError:
                pass
            self._set_status_notice("◫ Canlı Bölünmüş Önizleme Kapalı")

        if hasattr(self, "split_btn"):
            self.split_btn.configure(fg_color="#1f538d" if target else "#37474f")
        return "break"

    def _on_md_visual_content_changed(self):
        """Düzenleme sırasında metin değiştiğinde Gutter, MD sözdizimi vurgulama ve Canlı Önizlemeyi tetikler."""
        self._refresh_gutter_visibility_and_numbers(force=False)
        self._schedule_raw_md_highlight(180)
        self._schedule_split_preview_refresh(300)

    def md_align_tables(self):
        """Seçili alandaki veya tüm belgedeki Markdown tablolarını tek Undo bloğunda sütun genişliğine göre hizalar."""
        if self.read_only:
            return 0
        try:
            s_idx = self.doc_text.index("sel.first")
            e_idx = self.doc_text.index("sel.last")
            raw = self.doc_text.get(s_idx, e_idx)
            aligned, cnt = align_markdown_tables(raw)
            if cnt > 0 and aligned != raw:
                with atomic_text_undo(self.doc_text):
                    self.doc_text.delete(s_idx, e_idx)
                    self.doc_text.insert(s_idx, aligned)
                self._on_text_modified()
        except tk.TclError:
            raw = self.doc_text.get("1.0", "end-1c")
            aligned, cnt = align_markdown_tables(raw)
            if cnt > 0 and aligned != raw:
                with atomic_text_undo(self.doc_text):
                    self.doc_text.delete("1.0", "end")
                    self.doc_text.insert("1.0", aligned)
                self._on_text_modified()
        self._set_status_notice(f"📐 {cnt} tablo hizalandı" if cnt else "📐 Hizalanacak Markdown tablosu bulunamadı")
        return cnt

    def md_renumber_lists(self):
        """Seçili alandaki veya tüm belgedeki numaralı listeleri 1., 2., 3. şeklinde tek Undo bloğunda yeniden sıralar."""
        if self.read_only:
            return 0
        try:
            s_idx = self.doc_text.index("sel.first")
            e_idx = self.doc_text.index("sel.last")
            raw = self.doc_text.get(s_idx, e_idx)
            updated, cnt = renumber_ordered_lists(raw)
            if cnt > 0:
                with atomic_text_undo(self.doc_text):
                    self.doc_text.delete(s_idx, e_idx)
                    self.doc_text.insert(s_idx, updated)
                self._on_text_modified()
        except tk.TclError:
            raw = self.doc_text.get("1.0", "end-1c")
            updated, cnt = renumber_ordered_lists(raw)
            if cnt > 0:
                with atomic_text_undo(self.doc_text):
                    self.doc_text.delete("1.0", "end")
                    self.doc_text.insert("1.0", updated)
                self._on_text_modified()
        self._set_status_notice(f"🔢 {cnt} liste satırı yeniden numaralandı" if cnt else "🔢 Numaralı listeler zaten sıralı")
        return cnt

    def md_insert_auto_toc(self):
        """Belgedeki başlıkları tarayıp anchor bağlantılı Markdown İçindekiler (TOC) bloğunu imlece ekler."""
        if self.read_only:
            return False
        toc_md = generate_markdown_toc(self.get_content())
        if not toc_md:
            self._set_status_notice("📑 İçindekiler üretmek için belgede en az bir başlık (#) olmalı")
            return False
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", toc_md + "\n")
        self._on_text_modified()
        self._set_status_notice("📑 Otomatik İçindekiler (TOC) eklendi")
        return True

    def md_insert_template(self, template_key):
        """Seçilen hazır belge şablonunu (meeting, technical, changelog, checklist) düzenleme alanına ekler."""
        if self.read_only:
            return False
        tpl = get_markdown_template(template_key)
        if not tpl:
            return False
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", tpl)
        self._on_text_modified()
        self._set_status_notice("📋 Hazır belge şablonu eklendi")
        self.doc_text.focus_set()
        return True

    def open_document_stats_dialog(self):
        """Belgenin kelime, karakter, satır, başlık, tablo, görsel, görev tamamlanma oranı ve okuma süresi penceresini açar."""
        st = compute_markdown_stats(self.get_content())
        dlg = ctk.CTkToplevel(self)
        dlg.title("📊 Belge İstatistikleri")
        dlg.geometry("360x325")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        ctk.CTkLabel(
            dlg, text=f"📊 {self._get_document_display_name()}",
            font=ctk.CTkFont(size=14, weight="bold"), text_color="#90caf9",
        ).pack(anchor="w", padx=16, pady=(12, 8))

        task_txt = (
            f"{st['tasks_done']} / {st['tasks_total']} tamamlandı"
            if st["tasks_total"] > 0
            else "Görev maddesi yok"
        )
        rows = (
            ("Kelime Sayısı", f"{st['words']:,}"),
            ("Karakter (Boşluklu / Boşluksuz)", f"{st['chars']:,} / {st['chars_no_spaces']:,}"),
            ("Satır Sayısı", f"{st['lines']:,}"),
            ("Başlık Sayısı (#)", f"{st['headings']:,}"),
            ("Tablo / Kod Bloğu", f"{st['tables']:,} / {st['code_blocks']:,}"),
            ("Görsel Sayısı", f"{st['images']:,}"),
            ("Görev Durumu", task_txt),
            ("Tahmini Okuma Süresi", f"~{st['reading_minutes']} dk" if st["reading_minutes"] else "< 1 dk"),
        )
        card = ctk.CTkFrame(dlg, fg_color="#1f242d", corner_radius=8)
        card.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        for idx, (k_lbl, v_lbl) in enumerate(rows):
            ctk.CTkLabel(card, text=k_lbl, font=ctk.CTkFont(size=12), text_color="#b0bec5").grid(
                row=idx, column=0, sticky="w", padx=12, pady=3
            )
            ctk.CTkLabel(card, text=v_lbl, font=ctk.CTkFont(size=12, weight="bold"), text_color="#e6edf3").grid(
                row=idx, column=1, sticky="e", padx=12, pady=3
            )
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkButton(dlg, text="Kapat", width=96, fg_color="#1f538d", command=dlg.destroy).pack(pady=(0, 12))
        return dlg

    def export_to_html(self, target_path=None):
        """Mevcut Markdown belgesini kendi içinde CSS stilli, tarayıcıda açılabilir tek HTML dosyası olarak dışa aktarır."""
        dest_path = target_path
        if not dest_path:
            base_name = os.path.splitext(self._suggest_md_filename())[0]
            dest_path = filedialog.asksaveasfilename(
                parent=self,
                title="HTML Olarak Dışa Aktar",
                initialfile=f"{base_name}.html",
                defaultextension=".html",
                filetypes=[("HTML Dosyaları", "*.html *.htm"), ("Tüm Dosyalar", "*.*")],
            )
        if not dest_path:
            return False

        html_doc = convert_markdown_to_html(self.get_content(), title=self._get_document_display_name())
        try:
            self._write_text_to_path(dest_path, html_doc)
        except OSError as exc:
            messagebox.showerror("Dışa Aktarım Hatası", f"HTML dosyası kaydedilemedi:\n{exc}", parent=self)
            return False
        self.last_exported_path = os.path.normpath(dest_path)
        self._set_status_notice(f"🌐 HTML dışa aktarıldı: {os.path.basename(dest_path)}")
        return True

    def export_to_pdf(self, target_path=None, ask_preview=True):
        """Mevcut Markdown belgesini açık tema A4 PDF dosyası olarak dışa aktarır."""
        from ib_core.ib_doc_pdf_export import export_markdown_text_to_pdf

        interactive = target_path is None
        dest_path = target_path
        if not dest_path:
            base_name = os.path.splitext(self._suggest_md_filename())[0]
            dest_path = filedialog.asksaveasfilename(
                parent=self,
                title="PDF Olarak Dışa Aktar",
                initialfile=f"{base_name}.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
            )
        if not dest_path:
            return ""
        base_d = getattr(self, "base_dir", "") or (
            os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
        )
        ok, page_count, err = export_markdown_text_to_pdf(
            self.get_content(), dest_path, title=self._get_document_display_name(), base_dir=base_d
        )
        if not ok:
            messagebox.showerror("PDF Oluşturma Hatası", err or "PDF dosyası oluşturulamadı.", parent=self)
            return ""
        self.last_exported_path = os.path.normpath(dest_path)
        self._set_status_notice(f"📕 PDF dışa aktarıldı ({page_count} sayfa): {os.path.basename(dest_path)}")
        if interactive and ask_preview:
            if messagebox.askyesno(
                "PDF Oluşturuldu",
                f"PDF dosyası oluşturuldu ({page_count} sayfa):\n{dest_path}\n\nPDF Okuyucu'da açmak ister misiniz?",
                parent=self,
            ):
                from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

                PdfViewerDialog(self, dest_path, {"name": os.path.basename(dest_path), "full_path": dest_path})
        return os.path.abspath(dest_path)

    def preview_in_browser(self, _event=None):
        """Belgeyi tam HTML5 + CSS çıktısına dönüştürüp geçici dosyada varsayılan web tarayıcısında açar."""
        base_d = getattr(self, "base_dir", "") or (
            os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
        )
        html_doc = convert_markdown_to_html(
            self.get_content(),
            title=self._get_document_display_name(),
            base_dir=base_d,
        )
        try:
            out_path = write_browser_preview_html(
                html_doc,
                doc_name=self._get_document_display_name(),
                preview_dir=get_session_preview_dir(),
            )
            webbrowser.open(Path(out_path).as_uri())
        except OSError as exc:
            messagebox.showerror("Tarayıcı Önizleme Hatası", f"Geçici HTML dosyası oluşturulamadı:\n{exc}", parent=self)
            return ""
        self.last_browser_preview_path = out_path
        self._set_status_notice(f"🌐 Tarayıcıda açıldı: {os.path.basename(out_path)}")
        return out_path

    def open_md_cheatsheet_dialog(self, _event=None):
        """Markdown sözdizimi kopya kağıdını ve tüm klavye kısayollarını iki sekmeli yardım penceresinde gösterir (F1)."""
        dlg = ctk.CTkToplevel(self)
        dlg.title("📖 Markdown Kopya Kağıdı ve Kısayollar")
        dlg.geometry("620x470")
        dlg.transient(self)
        dlg.grab_set()

        tabs = ctk.CTkTabview(dlg)
        tabs.pack(fill="both", expand=True, padx=12, pady=(10, 8))
        tab_md = tabs.add("📘 Markdown Sözdizimi")
        tab_keys = tabs.add("⌨️ Klavye Kısayolları")

        syntax_txt = (
            "# Başlık 1   /   ## Başlık 2   /   ### Başlık 3\n"
            "**Kalın**   |   *İtalik*   |   ~~Üstü Çizili~~   |   <u>Altı Çizili</u>\n"
            "<sub>Alt Simge</sub>   |   <sup>Üst Simge</sup>   |   `Satır İçi Kod`\n"
            "<span style=\"color:#58a6ff\">Renkli Metin</span>\n\n"
            "- Madde listesi\n1. Numaralı liste\n- [ ] Yapılacak görev   /   - [x] Tamamlanan görev\n\n"
            "> Alıntı satırı\n"
            "> [!NOTE] / [!TIP] / [!IMPORTANT] / [!WARNING] / [!CAUTION]\n"
            "> Uyarı kutusu açıklaması\n\n"
            "[Bağlantı Metni](https://ornek.com)   |   ![Açıklama](assets/resim.png)\n"
            "Metin içi dipnot[^1]   ve belge sonunda:   [^1]: Dipnot açıklaması\n\n"
            "| Sütun 1 | Sütun 2 |\n| :--- | :---: |\n| Değer 1 | Değer 2 |\n\n"
            "```python\nprint('Kod bloğu')\n```"
        )
        shortcuts_txt = (
            "Dosya ve Modlar\n"
            "  Ctrl+E          : Düzenleme / Önizleme geçişi\n"
            "  Ctrl+Shift+P    : Canlı Bölünmüş Önizleme (Split View)\n"
            "  Ctrl+Shift+B    : Tarayıcıda Önizle (Tam HTML)\n"
            "  Ctrl+S          : Kaydet (Dosya veya Veritabanı)\n"
            "  Ctrl+Shift+S    : Farklı Kaydet / Dosyaya Kaydet\n"
            "  Ctrl+N / Ctrl+O : Yeni Belge / Dosyadan Aç\n"
            "  Ctrl+R / Ctrl+W : Diskten Yeniden Yükle / Kapat\n\n"
            "Düzenleme ve Arama\n"
            "  Ctrl+F / Ctrl+H : Bul / Bul ve Değiştir (Aa, \\b, Regex)\n"
            "  Ctrl+G          : Satıra Git\n"
            "  Ctrl+D          : Satırı / Seçimi Çoğalt\n"
            "  Alt+Up / Down   : Satırı Yukarı / Aşağı Taşı\n"
            "  Ctrl+Shift+K    : Aktif Satırı Sil\n"
            "  Tab / Shift+Tab : Girinti Artır / Azalt\n\n"
            "Biçimlendirme ve Görünüm\n"
            "  Ctrl+B / Ctrl+I : Kalın / İtalik aç-kapat\n"
            "  Ctrl+U          : Altı Çizili aç-kapat\n"
            "  Ctrl+Shift+U    : Üstü Çizili aç-kapat\n"
            "  Ctrl+Shift+X    : Görev Kutusu (- [ ] <-> - [x])\n"
            "  F5              : Tarih / Saat Damgası Ekle\n"
            "  Alt+Z           : Satır Kaydırma (Word Wrap)\n"
            "  Ctrl+Shift+O    : İçindekiler Paneli Aç/Kapat\n"
            "  Ctrl++ / - / 0  : Yazı Tipi Büyüt / Küçült / Sıfırla"
        )

        for parent_tab, body in ((tab_md, syntax_txt), (tab_keys, shortcuts_txt)):
            box = ctk.CTkTextbox(parent_tab, font=ctk.CTkFont(family="Consolas", size=12), wrap="none")
            box.pack(fill="both", expand=True, padx=4, pady=4)
            box.insert("1.0", body)
            box.configure(state="disabled")

        ctk.CTkButton(dlg, text="Kapat", width=96, fg_color="#1f538d", command=dlg.destroy).pack(pady=(0, 10))
        return dlg
