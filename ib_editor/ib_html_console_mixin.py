"""HTML Editör Faz 3 alt JS/CSS konsol paneli, cihaz genişliği ve tema simülasyonu Mixin'i."""

import tkinter as tk
from typing import Optional
import customtkinter as ctk

from ib_editor.ib_html_preview_enhancer import DEVICE_VIEWPORT_PRESETS, compute_scroll_ratio
from ib_ui.explorer.ib_window_utils import attach_tooltip

SETTING_HTML_FONT_SIZE = "html_editor_font_size"
DEFAULT_HTML_FONT_SIZE = 11
MIN_HTML_FONT_SIZE = 8
MAX_HTML_FONT_SIZE = 28


class HtmlConsoleMixin:
    """HtmlEditorDialog için alt hata konsolu, responsive seçici, font zoom ve ESC kapatma yardımcıları."""

    def _init_phase3_state(self) -> None:
        """Faz 3 cihaz boyutu, tema simülasyonu, scroll sync, font boyutu ve konsol durumunu başlatır."""
        self._viewport_width: Optional[int] = None
        self._preview_sim_theme: str = "auto"
        self._scroll_sync_enabled: bool = True
        self._console_visible: bool = False
        self._console_frame = None
        self._console_text = None
        self._console_error_count: int = 0
        self.editor_font_size: int = self._load_editor_font_size()

    def _load_editor_font_size(self) -> int:
        """Kayıtlı HTML editör font boyutunu veritabanından okur."""
        db = getattr(self.app, "db", None)
        if db is not None and hasattr(db, "get_setting"):
            raw = str(db.get_setting(SETTING_HTML_FONT_SIZE, "") or "").strip()
            if raw:
                try:
                    return max(MIN_HTML_FONT_SIZE, min(MAX_HTML_FONT_SIZE, int(raw)))
                except ValueError:
                    pass
        return DEFAULT_HTML_FONT_SIZE

    def _apply_editor_font_size(self) -> None:
        """Aktif font boyutunu hem kod alanına hem satır numarası oluğuna uygular."""
        font_tuple = ("Consolas", self.editor_font_size)
        if hasattr(self, "code_text") and self.code_text.winfo_exists():
            self.code_text.configure(font=font_tuple)
        if hasattr(self, "line_numbers") and self.line_numbers.winfo_exists():
            self.line_numbers.configure(font=font_tuple)

    def change_editor_font_size(self, delta: int) -> int:
        """Sol kod editörü font boyutunu değiştirip veritabanına kaydeder."""
        new_size = max(MIN_HTML_FONT_SIZE, min(MAX_HTML_FONT_SIZE, int(self.editor_font_size) + int(delta)))
        self.editor_font_size = new_size
        self._apply_editor_font_size()
        db = getattr(self.app, "db", None)
        if db is not None and hasattr(db, "set_setting"):
            db.set_setting(SETTING_HTML_FONT_SIZE, str(new_size))
        if hasattr(self, "status_lbl") and self.status_lbl.winfo_exists():
            self.status_lbl.configure(text=f"Yazı boyutu: {new_size} pt")
        return new_size

    def _on_ctrl_mousewheel(self, event) -> str:
        """Ctrl + fare tekerleği ile sol editör font boyutunu büyütür/küçültür."""
        delta = 1 if int(getattr(event, "delta", 0)) > 0 else -1
        self.change_editor_font_size(delta)
        return "break"

    def _handle_escape_close(self) -> None:
        """Tamamlama açıksa onu kapatır; içerik değişmemişse pencereyi kapatır."""
        if getattr(self, "_autocomplete", None) is not None and self._autocomplete.is_visible():
            self._autocomplete.hide()
            return
        if self.read_only or not getattr(self, "_dirty", False):
            self.on_close()
            return
        if hasattr(self, "status_lbl") and self.status_lbl.winfo_exists():
            self.status_lbl.configure(text="Kaydedilmemiş değişiklik var — ESC ile kapatılamadı (Kaydet: Ctrl+S).")

    def _build_phase3_toolbar_controls(self, tb) -> None:
        """İkinci araç çubuğu satırına cihaz genişliği, tema simülasyonu ve JS konsol düğmelerini ekler."""
        ctk.CTkLabel(tb, text="Cihaz:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(4, 4), pady=3)
        self.device_combo = ctk.CTkComboBox(
            tb,
            values=list(DEVICE_VIEWPORT_PRESETS.keys()),
            width=155,
            height=26,
            state="readonly",
            command=self._on_device_preset_changed,
        )
        self.device_combo.set("Tam")
        self.device_combo.pack(side="left", padx=(0, 12), pady=3)
        attach_tooltip(self.device_combo, "Cihaz Genişliği", "Önizlemeyi Masaüstü, Tablet veya Mobil genişliğinde simüle eder.")

        ctk.CTkLabel(tb, text="Önizleme Tema:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 4), pady=3)
        self.sim_theme_combo = ctk.CTkComboBox(
            tb,
            values=["Oto", "Koyu", "Açık"],
            width=90,
            height=26,
            state="readonly",
            command=self._on_sim_theme_changed,
        )
        self.sim_theme_combo.set("Oto")
        self.sim_theme_combo.pack(side="left", padx=(0, 12), pady=3)
        attach_tooltip(self.sim_theme_combo, "Önizleme Teması", "Sayfada data-theme / color-scheme için Koyu veya Açık modu simüle eder.")

        self.console_toggle_btn = ctk.CTkButton(
            tb,
            text="Konsol",
            width=84,
            height=26,
            fg_color="#37474f",
            command=self.toggle_console_panel,
        )
        self.console_toggle_btn.pack(side="left", padx=2, pady=3)
        attach_tooltip(self.console_toggle_btn, "JavaScript Konsolu", "Onaylı JavaScript çalışırken oluşan hata ve uyarı mesajlarını gösterir.")

    def _on_device_preset_changed(self, choice: str) -> None:
        """Cihaz genişliği ön ayarı değiştiğinde önizlemeyi yeniler."""
        self._viewport_width = DEVICE_VIEWPORT_PRESETS.get(choice, None)
        self.refresh_preview_now()

    def _on_sim_theme_changed(self, choice: str) -> None:
        """Önizleme tema simülasyonunu ('auto', 'dark', 'light') uygular."""
        mapping = {"Oto": "auto", "Koyu": "dark", "Açık": "light"}
        self._preview_sim_theme = mapping.get(choice, "auto")
        self.refresh_preview_now()

    def _ensure_console_panel(self) -> None:
        """Alt JS/CSS hata konsol panelini ilk ihtiyaçta oluşturur."""
        if self._console_frame is not None:
            return
        frame = ctk.CTkFrame(self, height=130, corner_radius=6)
        hdr = ctk.CTkFrame(frame, fg_color="transparent", height=26)
        hdr.pack(fill="x", padx=8, pady=(4, 2))
        ctk.CTkLabel(hdr, text="JavaScript / Önizleme Konsolu", font=ctk.CTkFont(size=11, weight="bold")).pack(side="left")
        ctk.CTkButton(hdr, text="Temizle", width=66, height=22, fg_color="#455a64", command=self.clear_console_panel).pack(side="right")

        txt = tk.Text(
            frame,
            height=5,
            bg="#111827",
            fg="#e5e7eb",
            font=("Consolas", 10),
            state="disabled",
            relief="flat",
        )
        txt.tag_configure("error", foreground="#f87171")
        txt.tag_configure("warn", foreground="#fbbf24")
        txt.tag_configure("info", foreground="#93c5fd")
        txt.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self._console_frame = frame
        self._console_text = txt

    def toggle_console_panel(self) -> None:
        """Alt konsol panelini gösterir veya gizler."""
        self._ensure_console_panel()
        self._console_visible = not self._console_visible
        if self._console_visible:
            self._console_frame.pack(fill="x", padx=8, pady=(0, 4), before=self.status_bar_frame)
            self.console_toggle_btn.configure(fg_color="#1f538d")
        else:
            self._console_frame.pack_forget()
            self.console_toggle_btn.configure(fg_color="#37474f")

    def append_console_message(self, level: str, message: str) -> None:
        """Konsol paneline seviye renkli mesaj ekler."""
        self._ensure_console_panel()
        lv = level if level in ("error", "warn", "info") else "info"
        if lv == "error":
            self._console_error_count += 1
            if hasattr(self, "console_toggle_btn"):
                self.console_toggle_btn.configure(text=f"Konsol ({self._console_error_count})", fg_color="#b91c1c")
        txt = self._console_text
        if txt is None or not txt.winfo_exists():
            return
        txt.configure(state="normal")
        txt.insert("end", f"[{lv.upper()}] {message}\n", (lv,))
        txt.see("end")
        txt.configure(state="disabled")

    def clear_console_panel(self) -> None:
        """Konsol çıktısını ve hata sayacını sıfırlar."""
        self._console_error_count = 0
        if hasattr(self, "console_toggle_btn"):
            self.console_toggle_btn.configure(
                text="Konsol",
                fg_color="#1f538d" if self._console_visible else "#37474f",
            )
        if self._console_text is not None and self._console_text.winfo_exists():
            self._console_text.configure(state="normal")
            self._console_text.delete("1.0", "end")
            self._console_text.configure(state="disabled")

    def _on_click_to_source_line(self, line_no: int) -> None:
        """Önizlemede tıklanan öğenin HTML kaynak satırına atlar, seçer ve odaktan bağımsız vurgular."""
        if not self.winfo_exists() or line_no < 1:
            return
        idx = f"{line_no}.0"
        end_idx = f"{line_no}.end"
        self.code_text.tag_remove("sel", "1.0", "end")
        self.code_text.tag_remove("ib_source_flash", "1.0", "end")
        self.code_text.tag_configure("ib_source_flash", background="#1d4ed8", foreground="#ffffff")
        self.code_text.tag_add("ib_source_flash", idx, f"{line_no + 1}.0")
        self.code_text.tag_add("sel", idx, end_idx)
        self.code_text.mark_set("insert", idx)
        self.code_text.see(idx)
        self._update_cursor_label()
        self.status_lbl.configure(text=f"Önizlemeden satır {line_no} seçildi.")
        self.after(900, lambda: self.code_text.tag_remove("ib_source_flash", "1.0", "end") if self.winfo_exists() else None)

    def _on_js_banner_right_click(self, _event=None) -> str:
        """JS uyarı şeridine sağ tıklandığında banner'ı kapatmadan tüm JS satırlarını 2 sn vurgular."""
        from ib_editor.ib_html_dom_parser import find_javascript_spans

        if not self.winfo_exists():
            return "break"
        source = self.code_text.get("1.0", "end-1c")
        spans = find_javascript_spans(source)
        if not spans:
            return "break"
        self.code_text.tag_remove("ib_js_flash", "1.0", "end")
        self.code_text.tag_configure("ib_js_flash", background="#9a3412", foreground="#fef3c7")
        for s_off, e_off in spans:
            s_idx = f"1.0 + {s_off} chars"
            e_idx = f"1.0 + {e_off} chars"
            self.code_text.tag_add("ib_js_flash", s_idx, e_idx)
        first_idx = f"1.0 + {spans[0][0]} chars"
        self.code_text.mark_set("insert", first_idx)
        self.code_text.see(first_idx)
        self._update_cursor_label()
        self.status_lbl.configure(text=f"{len(spans)} adet JavaScript bölgesi 2 saniye vurgulandı.")
        prev_tid = getattr(self, "_js_flash_after_id", None)
        if prev_tid is not None:
            try:
                self.after_cancel(prev_tid)
            except tk.TclError:
                pass
        self._js_flash_after_id = self.after(
            3000,
            lambda: self.code_text.tag_remove("ib_js_flash", "1.0", "end") if self.winfo_exists() else None,
        )
        return "break"

    def _sync_preview_scroll(self, first: float, last: float) -> None:
        """Editör kaydırma oranını gömülü Edge WebView2 önizlemesine gönderir."""
        if not self._scroll_sync_enabled or self._embedded_wv is None or self._using_fallback_preview:
            return
        try:
            ratio = compute_scroll_ratio(float(first), float(last))
            self._embedded_wv.scroll_to_ratio(ratio)
        except Exception:
            pass
