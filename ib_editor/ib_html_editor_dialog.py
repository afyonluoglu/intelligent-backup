"""İki bölmeli, canlı önizlemeli (Seçenek A: Edge WebView2 + opsiyonel tkinterweb), JS güvenlik şeritli HTML Editör."""

import os
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from typing import Optional
import customtkinter as ctk

from ib_editor.ib_html_autocomplete import HtmlAutocompletePopup
from ib_editor.ib_html_color_tools import HtmlColorPaletteDialog, pick_and_apply_color_at_cursor
from ib_editor.ib_html_css_parser import validate_css_blocks
from ib_editor.ib_html_dom_parser import (
    VOID_HTML_TAGS,
    detect_javascript,
    format_html_pretty,
    minify_html,
    validate_html_document,
)
from ib_editor.ib_html_console_mixin import HtmlConsoleMixin
from ib_editor.ib_html_emmet import expand_emmet_abbreviation, extract_emmet_before_cursor
from ib_editor.ib_html_embedded_webview import EmbeddedWebViewHost
from ib_editor.ib_html_export_mixin import HtmlExportMixin
from ib_editor.ib_html_highlighter import apply_html_highlighting
from ib_editor.ib_html_menu_mixin import HtmlMenuMixin
from ib_editor.ib_html_outline_mixin import HtmlOutlineMixin
from ib_editor.ib_html_preview_engine import HtmlPreviewEngine, prepare_preview_html
from ib_editor.ib_html_preview_enhancer import enhance_preview_html
from ib_editor.ib_html_tabs_mixin import HtmlTabsMixin
from ib_editor.ib_html_templates import DEFAULT_HTML5_TEMPLATE
from ib_editor.ib_html_toolbar_mixin import HtmlToolbarMixin
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import enable_maximize_button, safe_after, sync_window_to_parent

SETTING_HTML_SASH_RATIO = "html_editor_sash_ratio"


class HtmlEditorDialog(ctk.CTkToplevel, HtmlToolbarMixin, HtmlMenuMixin, HtmlOutlineMixin, HtmlTabsMixin, HtmlConsoleMixin, HtmlExportMixin):
    """Kod renklendirmeli, tamamlama ve renk seçicili iki bölmeli HTML Editör penceresi."""

    _DEBOUNCE_MS = 300

    def __init__(self, app, file_path: str = "", read_only: bool = False) -> None:
        """HTML Editör penceresini belirtilen dosya yolu veya boş HTML5 şablonuyla açar."""
        super().__init__(app)
        self.app = app
        self.file_path = os.path.normpath(file_path) if file_path else ""
        self.read_only = bool(read_only)
        self._dirty = False
        self._preview_paused = False
        self._view_mode = "split"
        self._after_ids = []
        self._highlight_after_id = None
        self._preview_after_id = None
        self.js_allowed_var = tk.BooleanVar(value=False)
        self._pre_save_backup = True
        self._preview_engine = HtmlPreviewEngine(base_dir=os.path.dirname(self.file_path) if self.file_path else "")
        self._embedded_wv: Optional[EmbeddedWebViewHost] = None
        self._html_frame = None
        self._using_fallback_preview = False
        self._autocomplete: Optional[HtmlAutocompletePopup] = None
        self._init_outline_and_folding()
        self._init_tabs_state()
        self._init_phase3_state()

        self.title(self._compute_title())
        self.minsize(920, 580)
        sync_window_to_parent(self, app, fallback_geometry="1320x820+120+60")
        aid = safe_after(self, 30, lambda: (enable_maximize_button(self), self.state("zoomed")))
        if aid:
            self._after_ids.append(aid)

        self._build_menus()
        self._build_toolbar()
        self._build_tabs_bar()
        self._build_main_panes()
        self._build_status_bar()
        self._bind_editor_events()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        if self.file_path and os.path.isfile(self.file_path):
            self._load_file(self.file_path)
        else:
            self.add_or_switch_tab("", DEFAULT_HTML5_TEMPLATE, mark_dirty=False)
        aid_sash = safe_after(self, 80, self._restore_sash_position)
        if aid_sash:
            self._after_ids.append(aid_sash)
        aid_foc = safe_after(self, 120, self._focus_code_editor)
        if aid_foc:
            self._after_ids.append(aid_foc)

    def _compute_title(self) -> str:
        """Pencere başlığını dosya adı, salt-okunur ve değişiklik (*) durumuyla üretir."""
        name = os.path.basename(self.file_path) if self.file_path else "Adsız.html"
        mod = " *" if self._dirty else ""
        ro = " [Salt Okunur]" if self.read_only else ""
        return f"HTML Editör — {name}{mod}{ro}"

    def _build_main_panes(self) -> None:
        """Sol kod editörü (satır numarası oluklu) ve sağ canlı önizleme bölmesini oluşturur."""
        self.paned = tk.PanedWindow(self, orient="horizontal", sashwidth=5, bg="#1e222a")
        self.paned.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        # Sol: Kod editörü
        self.code_pane = tk.Frame(self.paned, bg="#1e1e1e")
        self.line_numbers = tk.Text(
            self.code_pane, width=5, padx=4, takefocus=0, border=0,
            background="#252526", foreground="#858585", state="disabled",
            font=("Consolas", 11),
        )
        self.line_numbers.pack(side="left", fill="y")

        scroll_y = tk.Scrollbar(self.code_pane, orient="vertical")
        scroll_y.pack(side="right", fill="y")
        self.code_text = tk.Text(
            self.code_pane,
            wrap="none",
            undo=True,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="#ffffff",
            selectbackground="#264f78",
            font=("Consolas", 11),
            yscrollcommand=lambda *args: (scroll_y.set(*args), self._sync_line_numbers_scroll(*args)),
        )
        self.code_text.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self._on_scrollbar_y)
        self._autocomplete = HtmlAutocompletePopup(self.code_text, on_accept=self._on_content_changed)

        # Sağ: Canlı önizleme + JS güvenlik şeridi (Varsayılan: Gömülü Edge WebView2)
        self.preview_pane = ctk.CTkFrame(self.paned, corner_radius=6)
        self._build_js_security_banner(self.preview_pane)
        self.preview_container = tk.Frame(self.preview_pane, bg="#111827")
        self.preview_container.pack(fill="both", expand=True, padx=4, pady=4)

        if EmbeddedWebViewHost.is_supported():
            self._embedded_wv = EmbeddedWebViewHost(
                self.preview_container,
                on_fallback=self._activate_tkinterweb_fallback,
                on_console=self.append_console_message,
                on_click_line=self._on_click_to_source_line,
                on_attached=self._focus_code_editor,
            )
        else:
            self._activate_tkinterweb_fallback()

        self.paned.add(self.code_pane, minsize=300, stretch="always")
        self.paned.add(self.preview_pane, minsize=300, stretch="always")

    def _activate_tkinterweb_fallback(self) -> None:
        """Gömülü Edge WebView2 kullanılamazsa CSS değişken çözücülü tkinterweb yedeğini devreye alır."""
        if self._using_fallback_preview or not self.winfo_exists():
            return
        self._using_fallback_preview = True
        if HtmlPreviewEngine.is_tkinterweb_available():
            try:
                from tkinterweb import HtmlFrame
                self._html_frame = HtmlFrame(self.preview_container, messages_enabled=False)
                self._html_frame.pack(fill="both", expand=True)
            except Exception:
                self._html_frame = None
        if self._html_frame is None:
            self._preview_fallback_lbl = ctk.CTkLabel(
                self.preview_container,
                text="Tam modern HTML5/CSS3/JS önizlemesi için sağ üstteki\n'Edge Önizleme' düğmesini kullanabilirsiniz.",
                text_color="#94a3b8",
                justify="center",
            )
            self._preview_fallback_lbl.pack(expand=True)
        self.refresh_preview_now()

    def _build_status_bar(self) -> None:
        """Alt durum çubuğunu (satır/sütun, JS durumu ve bilgi mesajı) oluşturur."""
        sb = ctk.CTkFrame(self, height=26, corner_radius=4)
        sb.pack(fill="x", padx=8, pady=(0, 6))
        sb.pack_propagate(False)
        self.status_bar_frame = sb
        self.status_lbl = ctk.CTkLabel(sb, text="Hazır", font=ctk.CTkFont(size=11), anchor="w")
        self.status_lbl.pack(side="left", padx=10)
        self.cursor_lbl = ctk.CTkLabel(sb, text="Satır 1, Sütun 1", font=ctk.CTkFont(size=11), anchor="e")
        self.cursor_lbl.pack(side="right", padx=10)

    def _bind_editor_events(self) -> None:
        """Klavye kısayollarını, otomatik etiket kapatmayı ve canlı yenileme tetikleyicilerini bağlar."""
        self.code_text.bind("<KeyRelease>", self._on_key_release, add="+")
        self.code_text.bind("<Button-1>", self._focus_code_editor, add="+")
        self.code_text.bind("<ButtonRelease-1>", lambda _e: self._update_cursor_label(), add="+")
        self.code_text.bind("<Button-3>", self._show_code_context_menu)
        self.code_text.bind("<Control-s>", lambda _e: (self.save_file(), "break")[1])
        self.code_text.bind("<Control-S>", lambda _e: (self.save_file_as(), "break")[1])
        self.code_text.bind("<Control-f>", lambda _e: (self.open_find_bar(), "break")[1])
        self.code_text.bind("<Control-h>", lambda _e: (self.open_replace_bar(), "break")[1])
        self.code_text.bind("<Control-g>", lambda _e: (self.goto_line_dialog(), "break")[1])
        self.code_text.bind("<Control-space>", lambda _e: (self.show_autocomplete_popup(), "break")[1])
        self.code_text.bind("<Control-Shift-F>", lambda _e: (self.format_pretty_html(), "break")[1])
        self.code_text.bind("<Control-Shift-M>", lambda _e: (self.minify_current_html(), "break")[1])
        self.code_text.bind("<Control-Shift-O>", lambda _e: (self.toggle_outline_panel(), "break")[1])
        self.code_text.bind("<Control-Shift-bracketleft>", lambda _e: (self.toggle_fold_current_block(), "break")[1])
        self.code_text.bind("<Tab>", self._on_tab_pressed)
        self.code_text.bind("<F5>", lambda _e: (self.reload_from_disk(), "break")[1])
        self.code_text.bind("<F7>", lambda _e: (self.run_html_validation(), "break")[1])
        self.code_text.bind("<F11>", lambda _e: (self.toggle_maximize(), "break")[1])
        self.bind("<F11>", lambda _e: self.toggle_maximize())
        self.code_text.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self.bind("<Escape>", lambda _e: self._handle_escape_close())
        self.code_text.bind("<Escape>", self._on_escape, add="+")
        self.code_text.bind(">", self._on_gt_typed, add="+")
        self._apply_editor_font_size()

    def _on_tab_pressed(self, _event=None):
        """Tamamlama açıksa kabul eder; Emmet kısaltması varsa genişletir; aksi halde 4 boşluk ekler."""
        if self.read_only:
            return "break"
        if self._autocomplete is not None and self._autocomplete.is_visible():
            self._autocomplete.accept()
            return "break"
        line_before = self.code_text.get("insert linestart", "insert")
        abbr = extract_emmet_before_cursor(line_before)
        if abbr:
            expanded = expand_emmet_abbreviation(abbr)
            if expanded:
                self.code_text.delete(f"insert - {len(abbr)} chars", "insert")
                self.code_text.insert("insert", expanded)
                self._on_content_changed()
                return "break"
        self.code_text.insert("insert", "    ")
        return "break"

    def _focus_code_editor(self, _event=None) -> None:
        """Gömülü Edge WebView2 odağı tutuyorsa Win32 klavye odağını kod editörüne geri alır."""
        if not self.read_only and self.winfo_exists():
            try:
                self.code_text.focus_force()
            except tk.TclError:
                self.code_text.focus_set()

    def _on_scrollbar_y(self, *args) -> None:
        """Kaydırma çubuğu hareketini hem kod alanına hem satır numaralarına uygular."""
        self.code_text.yview(*args)
        self.line_numbers.yview(*args)

    def _sync_line_numbers_scroll(self, first, last) -> None:
        """Satır numarası oluğunu ve önizlemeyi kod alanıyla senkron kaydırır."""
        self.line_numbers.yview_moveto(first)
        self._sync_preview_scroll(first, last)

    def _update_line_numbers(self) -> None:
        """Satır numarası oluğunu güncel satır sayısına göre yeniler."""
        total = int(self.code_text.index("end-1c").split(".")[0])
        nums = "\n".join(str(i) for i in range(1, total + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", nums)
        self.line_numbers.configure(state="disabled")

    def _update_cursor_label(self) -> None:
        """Durum çubuğundaki satır ve sütun göstergesini günceller."""
        idx = self.code_text.index("insert")
        line, col = idx.split(".")
        self.cursor_lbl.configure(text=f"Satır {line}, Sütun {int(col) + 1}")

    def toggle_maximize(self) -> None:
        """Pencereyi tam ekran (zoomed) ile normal boyut arasında değiştirir (F11)."""
        try:
            self.state("normal" if self.state() == "zoomed" else "zoomed")
        except tk.TclError:
            pass

    def _on_escape(self, _event=None) -> str:
        """Tamamlama açıksa kapatır; içerik temizse editör penceresini kapatır."""
        self._handle_escape_close()
        return "break"

    def _on_gt_typed(self, _event=None) -> None:
        """Açılış etiketi '>' ile kapandığında otomatik kapanış etiketi ekler."""
        if self.read_only:
            return
        before = self.code_text.get("insert linestart", "insert")
        if "<" in before and not before.rstrip().endswith("/"):
            frag = before[before.rfind("<") + 1 :]
            if frag and not frag.startswith("/") and not frag.startswith("!"):
                tag = frag.split()[0].strip().lower()
                if tag.isalpha() and tag not in VOID_HTML_TAGS:
                    self.after_idle(lambda t=tag: self._insert_auto_close_tag(t))

    def _insert_auto_close_tag(self, tag: str) -> None:
        """İmleci koruyarak otomatik kapanış etiketini ekler."""
        pos = self.code_text.index("insert")
        self.code_text.insert(pos, f"</{tag}>")
        self.code_text.mark_set("insert", pos)

    def _on_key_release(self, event=None) -> None:
        """Tuş bırakıldığında satır numarası, renklendirme ve gecikmeli önizlemeyi günceller."""
        self._update_cursor_label()
        if event and event.keysym in ("Up", "Down", "Left", "Right", "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Escape"):
            return
        if not self.read_only:
            self._on_content_changed()

    def _on_content_changed(self) -> None:
        """İçerik değiştiğinde kirli bayrağını, renklendirmeyi ve gecikmeli önizlemeyi tetikler."""
        self._dirty = True
        self.title(self._compute_title())
        self._update_line_numbers()
        self._schedule_highlight_and_preview()

    def _schedule_highlight_and_preview(self) -> None:
        """Sözdizimi renklendirmesini ve canlı önizlemeyi debounce ile planlar."""
        if self._highlight_after_id is not None:
            try:
                self.after_cancel(self._highlight_after_id)
            except tk.TclError:
                pass
        self._highlight_after_id = safe_after(self, 120, self._run_highlight)

        if self._preview_paused:
            return
        if self._preview_after_id is not None:
            try:
                self.after_cancel(self._preview_after_id)
            except tk.TclError:
                pass
        self._preview_after_id = safe_after(self, self._DEBOUNCE_MS, self.refresh_preview_now)

    def _run_highlight(self) -> None:
        """Kod alanında HTML/CSS/JS sözdizimi renklendirmesini çalıştırır."""
        self._highlight_after_id = None
        if not self.winfo_exists():
            return
        is_dark = get_theme().get("appearance_mode", "dark") == "dark"
        apply_html_highlighting(self.code_text, is_dark=is_dark)

    def refresh_preview_now(self) -> None:
        """Güncel HTML içeriğini JS güvenlik kontrolünden geçirip gömülü Edge WebView2 veya yedek bölmeyi yeniler."""
        self._preview_after_id = None
        if not self.winfo_exists():
            return
        source = self.code_text.get("1.0", "end-1c")
        js_ok = bool(self.js_allowed_var.get())
        base_rendered, js_info = prepare_preview_html(source, js_allowed=js_ok, resolve_vars=False)
        enhanced_source = enhance_preview_html(
            base_rendered,
            viewport_width=self._viewport_width,
            sim_theme=self._preview_sim_theme,
            enable_console_bridge=js_ok,
            enable_click_to_source=(self._embedded_wv is not None and not self._using_fallback_preview),
        )
        preview_path = self._preview_engine.write_preview_file(enhanced_source, js_allowed=True)
        self._update_js_security_banner(js_info)
        if self._embedded_wv is not None and not self._using_fallback_preview:
            self._embedded_wv.load_file(preview_path)
        elif self._html_frame is not None:
            rendered, _js_info = prepare_preview_html(source, js_allowed=js_ok, resolve_vars=True)
            rendered = enhance_preview_html(rendered, viewport_width=self._viewport_width, sim_theme=self._preview_sim_theme)
            try:
                self._html_frame.load_html(rendered)
            except Exception:
                pass

    def _on_js_banner_click(self) -> None:
        """JS uyarı şeridine tıklandığında kullanıcı onayıyla JS iznini açar veya kapatır."""
        if self.js_allowed_var.get():
            self.js_allowed_var.set(False)
            self.status_lbl.configure(text="JavaScript önizlemede kapatıldı.")
        else:
            if not messagebox.askyesno(
                "JavaScript İzni Onayı",
                "Bu HTML dosyasındaki JavaScript kodu çalıştırılsın mı?\n\n"
                "Yalnızca güvendiğiniz dosyalarda onaylayın.",
                parent=self,
            ):
                return
            self.js_allowed_var.set(True)
            self.status_lbl.configure(text="JavaScript bu dosya için onaylandı.")
        self.refresh_preview_now()

    def toggle_js_permission(self) -> None:
        """Menüdeki JavaScript izin anahtarı değiştiğinde önizlemeyi günceller."""
        self.refresh_preview_now()

    def toggle_pause_preview(self) -> None:
        """Canlı önizleme otomatik güncellemesini duraklatır veya devam ettirir."""
        self._preview_paused = not self._preview_paused
        self.pause_preview_btn.configure(
            text="▶ Devam" if self._preview_paused else "⏸ Duraklat",
            fg_color="#b45309" if self._preview_paused else "#37474f",
        )
        if not self._preview_paused:
            self.refresh_preview_now()

    def _rebuild_panes(self) -> None:
        """Görünüm moduna ve anahat paneli durumuna göre PanedWindow bölmelerini yeniden dizer."""
        for child in list(self.paned.panes()):
            self.paned.forget(child)
        if self._outline_visible and self._outline_frame is not None:
            self.paned.add(self._outline_frame, minsize=180)
        if self._view_mode in ("code", "split"):
            self.paned.add(self.code_pane, minsize=300, stretch="always")
        if self._view_mode in ("preview", "split"):
            self.paned.add(self.preview_pane, minsize=300, stretch="always")
        if self._embedded_wv is not None:
            self._embedded_wv.set_visible(self._view_mode in ("preview", "split"))
        if self._view_mode == "split":
            safe_after(self, 40, self._restore_sash_position)

    def _restore_sash_position(self) -> None:
        """Kaydedilmiş bölme genişlik oranını PanedWindow ayrıcısına uygular."""
        if not self.winfo_exists() or self._view_mode != "split":
            return
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "get_setting"):
            return
        raw = str(db.get_setting(SETTING_HTML_SASH_RATIO, "") or "").strip()
        if not raw:
            return
        try:
            ratio = max(0.2, min(0.85, float(raw)))
            total_w = int(self.paned.winfo_width())
            if total_w > 300:
                sash_idx = 1 if (self._outline_visible and len(self.paned.panes()) >= 3) else 0
                self.paned.sash_place(sash_idx, int(total_w * ratio), 0)
        except Exception:
            pass

    def _save_sash_position(self) -> None:
        """Mevcut sağ/sol bölme genişlik oranını veritabanına kaydeder."""
        if not self.winfo_exists() or self._view_mode != "split":
            return
        db = getattr(self.app, "db", None)
        if db is None or not hasattr(db, "set_setting"):
            return
        try:
            total_w = int(self.paned.winfo_width())
            panes = list(self.paned.panes())
            if total_w > 300 and len(panes) >= 2:
                sash_idx = 1 if (self._outline_visible and len(panes) >= 3) else 0
                sx, _sy = self.paned.sash_coord(sash_idx)
                ratio = max(0.2, min(0.85, float(sx) / float(total_w)))
                db.set_setting(SETTING_HTML_SASH_RATIO, f"{ratio:.4f}")
        except Exception:
            pass

    def set_view_mode(self, mode: str) -> None:
        """Görünüm modunu 'code', 'split' veya 'preview' olarak değiştirir."""
        if self._view_mode == "split" and mode != "split":
            self._save_sash_position()
        self._view_mode = mode if mode in ("code", "split", "preview") else "split"
        self._rebuild_panes()
        self.refresh_preview_now()

    def open_webview_preview(self) -> None:
        """Seçenek A: Edge WebView2 (pywebview) penceresinde tam modern HTML önizleme açar."""
        source = self.code_text.get("1.0", "end-1c")
        ok = self._preview_engine.open_in_webview(
            source,
            title=f"Önizleme — {os.path.basename(self.file_path) or 'Adsız.html'}",
            js_allowed=bool(self.js_allowed_var.get()),
        )
        if not ok:
            messagebox.showinfo(
                "Bilgi",
                "pywebview (Edge WebView2) başlatılamadı; varsayılan tarayıcıda açılıyor.",
                parent=self,
            )
            self.open_in_external_browser()

    def open_in_external_browser(self) -> None:
        """Güncel HTML içeriğini JS güvenlik ayarına göre varsayılan tarayıcıda açar."""
        source = self.code_text.get("1.0", "end-1c")
        self._preview_engine.open_in_external_browser(source, js_allowed=bool(self.js_allowed_var.get()))

    def _set_editor_content(self, content: str, mark_dirty: bool = False) -> None:
        """Kod alanının içeriğini güvenli biçimde yükler."""
        prev_state = self.code_text.cget("state")
        self.code_text.configure(state="normal")
        self.code_text.delete("1.0", "end")
        self.code_text.insert("1.0", str(content or ""))
        self.code_text.edit_reset()
        self.code_text.mark_set("insert", "1.0")
        self.code_text.see("1.0")
        self.code_text.configure(state="disabled" if self.read_only else prev_state)
        self._dirty = bool(mark_dirty)
        self.title(self._compute_title())
        self._update_line_numbers()
        self._run_highlight()

    def _load_file(self, path: str) -> None:
        """Diskteki HTML dosyasını UTF-8 / cp1254 yedeğiyle okur."""
        try:
            with open(path, "r", encoding="utf-8") as fh:
                content = fh.read()
        except UnicodeDecodeError:
            with open(path, "r", encoding="cp1254", errors="replace") as fh:
                content = fh.read()
        self.add_or_switch_tab(path, content, mark_dirty=False)

    def new_document(self) -> None:
        """Yeni boş HTML5 belgesi açar."""
        self.add_or_switch_tab("", DEFAULT_HTML5_TEMPLATE, mark_dirty=False)

    def open_file_dialog(self) -> None:
        """Kullanıcıdan bir HTML dosyası seçtirip editöre yükler."""
        path = filedialog.askopenfilename(parent=self, title="HTML Dosyası Aç", filetypes=[("HTML Dosyaları", "*.html *.htm"), ("Tüm Dosyalar", "*.*")])
        if path:
            self._load_file(path)

    def reload_from_disk(self) -> None:
        """Açık dosyayı diskten yeniden yükler."""
        if self.file_path and os.path.isfile(self.file_path):
            self._load_file(self.file_path)
            self.status_lbl.configure(text="Diskten yenilendi.")

    def save_file(self) -> bool:
        """Dosyayı kaydeder; yol yoksa Farklı Kaydet açar."""
        if self.read_only:
            return False
        if not self.file_path:
            return self.save_file_as()
        if self._pre_save_backup and os.path.isfile(self.file_path):
            try:
                shutil.copy2(self.file_path, f"{self.file_path}.bak")
            except OSError:
                pass
        with open(self.file_path, "w", encoding="utf-8") as fh:
            fh.write(self.code_text.get("1.0", "end-1c"))
        self._dirty = False
        self.title(self._compute_title())
        self.status_lbl.configure(text=f"Kaydedildi: {os.path.basename(self.file_path)}")
        return True

    def save_file_as(self) -> bool:
        """Yeni dosya yolu seçtirip kaydeder."""
        path = filedialog.asksaveasfilename(parent=self, title="HTML Olarak Kaydet", defaultextension=".html", filetypes=[("HTML Dosyası", "*.html")])
        if not path:
            return False
        self.file_path = os.path.normpath(path)
        self._preview_engine.base_dir = os.path.dirname(self.file_path)
        return self.save_file()

    def undo_edit(self) -> None:
        """Son düzenlemeyi geri alır."""
        try:
            self.code_text.edit_undo()
        except tk.TclError:
            pass

    def redo_edit(self) -> None:
        """Geri alınan düzenlemeyi yineler."""
        try:
            self.code_text.edit_redo()
        except tk.TclError:
            pass

    def cut_selected_text(self) -> None:
        """Seçili metni keser."""
        self.code_text.event_generate("<<Cut>>")

    def copy_selected_text(self) -> None:
        """Seçili metni kopyalar."""
        self.code_text.event_generate("<<Copy>>")

    def paste_from_clipboard(self) -> None:
        """Panodaki metni yapıştırır."""
        self.code_text.event_generate("<<Paste>>")

    def select_all_text(self) -> None:
        """Tüm metni seçer."""
        self.code_text.tag_add("sel", "1.0", "end-1c")

    def show_autocomplete_popup(self) -> None:
        """İmleç konumunda otomatik tamamlama listesini açar."""
        if not self.read_only and self._autocomplete is not None:
            self._autocomplete.show()

    def open_color_picker_at_cursor(self) -> None:
        """İmleçteki rengi renk penceresiyle değiştirir veya yeni renk ekler."""
        if not self.read_only:
            pick_and_apply_color_at_cursor(self.code_text, parent=self, on_change=self._on_content_changed)

    def open_color_palette_panel(self) -> None:
        """Belge renk paleti ve toplu değiştirme penceresini açar."""
        HtmlColorPaletteDialog(self, self.code_text, on_change=self._on_content_changed)

    def format_pretty_html(self) -> None:
        """HTML kodunu düzenli girintili biçime dönüştürür."""
        if self.read_only:
            return
        formatted = format_html_pretty(self.code_text.get("1.0", "end-1c"))
        self._set_editor_content(formatted, mark_dirty=True)
        self.refresh_preview_now()
        self.status_lbl.configure(text="Kod biçimlendirildi.")

    def minify_current_html(self) -> None:
        """HTML kodunu küçültür."""
        if self.read_only:
            return
        minified = minify_html(self.code_text.get("1.0", "end-1c"))
        self._set_editor_content(minified, mark_dirty=True)
        self.refresh_preview_now()
        self.status_lbl.configure(text="Kod küçültüldü.")

    def run_html_validation(self) -> None:
        """Kapsamlı HTML/CSS, kırık bağlantı, erişilebilirlik ve SEO denetim penceresini açar."""
        from ib_editor.ib_html_validator import HtmlValidationDialog

        source = self.code_text.get("1.0", "end-1c")
        HtmlValidationDialog(
            self,
            source=source,
            base_dir=os.path.dirname(self.file_path) if self.file_path else "",
            on_jump_line=self._on_click_to_source_line,
        )

    def open_find_bar(self) -> None:
        """Aranan metni bulup vurgular."""
        needle = simpledialog.askstring("Bul", "Aranacak metin:", parent=self)
        if not needle:
            return
        self.code_text.tag_remove("find_match", "1.0", "end")
        pos = self.code_text.search(needle, "insert", nocase=True, stopindex="end")
        if not pos:
            pos = self.code_text.search(needle, "1.0", nocase=True, stopindex="end")
        if pos:
            end_pos = f"{pos} + {len(needle)} chars"
            self.code_text.tag_add("find_match", pos, end_pos)
            self.code_text.tag_configure("find_match", background="#854d0e", foreground="#ffffff")
            self.code_text.mark_set("insert", end_pos)
            self.code_text.see(pos)

    def open_replace_bar(self) -> None:
        """Metin bul ve tümünü değiştir işlemi yapar."""
        if self.read_only:
            return
        needle = simpledialog.askstring("Değiştir", "Aranacak metin:", parent=self)
        if not needle:
            return
        repl = simpledialog.askstring("Değiştir", f"'{needle}' yerine:", parent=self)
        if repl is None:
            return
        src = self.code_text.get("1.0", "end-1c")
        count = src.count(needle)
        if count > 0:
            self._set_editor_content(src.replace(needle, repl), mark_dirty=True)
            self.refresh_preview_now()
            self.status_lbl.configure(text=f"{count} eşleşme değiştirildi.")

    def goto_line_dialog(self) -> None:
        """Kullanıcının girdiği satır numarasına atlar."""
        line_no = simpledialog.askinteger("Satıra Git", "Satır numarası:", minvalue=1, parent=self)
        if line_no:
            idx = f"{line_no}.0"
            self.code_text.mark_set("insert", idx)
            self.code_text.see(idx)
            self._update_cursor_label()

    def export_to_pdf(self) -> None:
        """Açık HTML dosyasını mevcut PDF dönüştürücüyle PDF olarak kaydeder."""
        if not self.file_path or self._dirty:
            if not self.save_file():
                return
        from ib_ui.viewers.ib_convert_ui_helpers import convert_html_item_to_pdf_ui
        convert_html_item_to_pdf_ui(self.app, {"name": os.path.basename(self.file_path), "path": self.file_path, "is_folder": False})

    def on_close(self) -> None:
        """Pencere kapanırken bölme genişliğini, zamanlayıcıları ve geçici dosyaları kaydedip temizler."""
        if self._dirty and not self.read_only:
            ans = messagebox.askyesnocancel("Kaydedilmemiş Değişiklikler", "Değişiklikler kaydedilsin mi?", parent=self)
            if ans is None:
                return
            if ans is True and not self.save_file():
                return
        self._save_sash_position()
        for aid in list(self._after_ids) + [self._highlight_after_id, self._preview_after_id]:
            if aid is not None:
                try:
                    self.after_cancel(aid)
                except tk.TclError:
                    pass
        if self._autocomplete is not None:
            self._autocomplete.hide()
        if self._embedded_wv is not None:
            self._embedded_wv.close()
        self._preview_engine.cleanup()
        self.destroy()


def open_html_item_in_editor(app, item, read_only: bool = False):
    """Ana ekran dosya listesinden seçili HTML öğesini (full_path/path çözerek) HTML Editörde açar."""
    from ib_ui.viewers.ib_json_viewer_dialog import resolve_app_local_file_path

    if not item:
        return None
    if isinstance(item, dict):
        if item.get("is_folder"):
            return None
        name = str(item.get("name") or "")
        path = str(item.get("full_path") or item.get("path") or "")
    else:
        if getattr(item, "is_folder", False):
            return None
        name = str(getattr(item, "name", "") or "")
        path = str(getattr(item, "full_path", "") or getattr(item, "path", "") or "")
    if not path and name:
        path = str(resolve_app_local_file_path(app, name) or "")
    if not path or not os.path.isfile(path):
        return None
    return HtmlEditorDialog(app, file_path=path, read_only=read_only)
