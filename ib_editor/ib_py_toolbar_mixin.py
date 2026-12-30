"""Python Editör için üst komut çubuğu, 6 gruplu ikonlu kodlama araç çubuğu, kod şablonları ve açılır-kapanır Bul/Değiştir şeridi Mixin'i."""

import re
import tkinter as tk
from tkinter import Menu
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_editor.ib_py_editor_ops import atomic_text_undo
from ib_editor.ib_py_run_config import DEFAULT_RUN_MODE, VALID_RUN_MODES
from ib_ui.explorer.ib_window_utils import attach_tooltip

# Python Kod Şablonları ({ }▾ açılır menüsü)
PYTHON_SNIPPETS = (
    ("def", "🧩 Fonksiyon (def)", "Docstring'li yeni fonksiyon iskeleti ekler."),
    ("class", "🏛️ Sınıf (class)", "__init__ kuruculu yeni sınıf iskeleti ekler."),
    ("try", "🛡️ Hata Yakalama (try / except)", "Seçili satırları try/except içine sarar veya yeni blok ekler."),
    ("with", "📄 Dosya Bloğu (with open)", "UTF-8 dosya okuma/yazma with bloğu ekler."),
    ("main", "🚀 Ana Giriş (if __name__)", "if __name__ == '__main__': giriş bloğu ekler."),
    ("print", "🐞 Hızlı Debug (print f-string)", "Seçili değişken için print(f'{degisken=}') satırı ekler."),
    ("for", "🔁 Döngü (for)", "Standart for döngü bloğu ekler."),
    ("test", "🧪 Test Metodu (unittest)", "unittest test metodu şablonu ekler."),
)


def _indent_block(text, indent):
    """Çok satırlı bir metindeki boş olmayan her satırın başına verilen girintiyi ekler."""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join((f"{indent}{ln}" if ln.strip() else "") for ln in lines)


def build_python_snippet_text(snippet_key, base_indent="", selected_text=""):
    """Verilen şablon anahtarı, temel girinti ve seçili metne göre hazır Python kod bloğunu üretir."""
    ind = base_indent or ""
    sel = (selected_text or "").replace("\r\n", "\n").replace("\r", "\n")
    sel_clean = sel.strip("\n")

    if snippet_key == "def":
        body = _indent_block(sel_clean, ind + "    ") if sel_clean.strip() else f"{ind}    pass"
        return f'{ind}def fonksiyon_adi(param):\n{ind}    """Kısa açıklama."""\n{body}\n'
    if snippet_key == "class":
        return (
            f'{ind}class SinifAdi:\n'
            f'{ind}    """Sınıf açıklaması."""\n\n'
            f'{ind}    def __init__(self):\n'
            f'{ind}        pass\n'
        )
    if snippet_key == "try":
        if sel_clean.strip():
            # Mevcut ortak girintiyi koruyarak 4 boşluk içeri kaydır
            raw_lines = sel_clean.split("\n")
            non_empty = [ln for ln in raw_lines if ln.strip()]
            min_lead = min((len(ln) - len(ln.lstrip(" ")) for ln in non_empty), default=0)
            inner = "\n".join(
                (f"{ind}    {ln[min_lead:]}" if ln.strip() else "") for ln in raw_lines
            )
        else:
            inner = f"{ind}    pass"
        return f"{ind}try:\n{inner}\n{ind}except Exception as exc:\n{ind}    print(f\"Hata: {{exc}}\")\n"
    if snippet_key == "with":
        return f'{ind}with open("dosya.txt", "r", encoding="utf-8") as fh:\n{ind}    icerik = fh.read()\n'
    if snippet_key == "main":
        return f'{ind}if __name__ == "__main__":\n{ind}    main()\n'
    if snippet_key == "print":
        expr = sel_clean.strip().splitlines()[0].strip() if sel_clean.strip() else "degisken"
        return f'{ind}print(f"{{{expr}=}}")\n'
    if snippet_key == "for":
        body = _indent_block(sel_clean, ind + "    ") if sel_clean.strip() else f"{ind}    pass"
        return f"{ind}for oge in liste:\n{body}\n"
    if snippet_key == "test":
        return (
            f'{ind}def test_ozellik(self):\n'
            f'{ind}    """Beklenen davranışı doğrular."""\n'
            f'{ind}    self.assertTrue(True)\n'
        )
    return ""


class PyEditorToolbarMixin:
    """Python editörü için modern üst komut çubuğu, 6 gruplu ikon araç çubuğu ve açılır-kapanır Bul/Değiştir şeridi sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _build_top_command_bar(self):
        """En üstteki ana komut çubuğunu (Mod, Dosya, Çalıştır, Paneller) ve zengin ipuçlarını oluşturur."""
        self._top_bar_tooltips = []
        toolbar = ctk.CTkFrame(cast(Any, self), fg_color="#232730", corner_radius=6)
        toolbar.pack(fill="x", padx=10, pady=(10, 4))
        self.top_toolbar = toolbar

        def _tip(widget, title, desc, example="", shortcut=""):
            self._top_bar_tooltips.append(
                attach_tooltip(widget, title=title, description=desc, example=example, shortcut=shortcut)
            )

        # 1. Sol grup: Mod + Dosya
        self.mode_btn = ctk.CTkButton(
            toolbar, text="🔒 Salt-Okunur", width=142, height=28,
            fg_color="#455a64", hover_color="#546e7a", command=self.on_mode_button_click,
        )
        self.mode_btn.pack(side="left", padx=(8, 4), pady=5)
        _tip(
            self.mode_btn, "Düzenleme / Salt-Okunur Modu",
            "Kodu düzenleme ile korumalı okuma modu arasında geçiş yapar.",
            "Salt-Okunur ↔ Düzenleme Modu", "Ctrl+E",
        )

        self._file_toolbar_group = ctk.CTkFrame(toolbar, fg_color="transparent")
        self._file_toolbar_group.pack(side="left", pady=5)

        tk.Frame(self._file_toolbar_group, width=1, height=20, bg="#3b4454").pack(side="left", padx=(2, 6), pady=4)

        self.tb_new_btn = ctk.CTkButton(
            self._file_toolbar_group, text="📄", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.new_untitled_tab,
        )
        self.tb_new_btn.pack(side="left", padx=2)
        _tip(self.tb_new_btn, "Yeni Sekme", "Mevcut pencerede boş bir Python sekmesi (Adsız-N.py) açar.", "Adsız-1.py", "Ctrl+N")

        self.tb_open_btn = ctk.CTkButton(
            self._file_toolbar_group, text="📂", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.open_file_in_new_tab,
        )
        self.tb_open_btn.pack(side="left", padx=2)
        _tip(self.tb_open_btn, "Yeni Sekmede Aç", "Projeden veya diskten başka bir .py dosyasını yeni sekmede açar.", "modul.py → Yeni Sekme", "Ctrl+O")

        self.save_btn = ctk.CTkButton(
            self._file_toolbar_group, text="💾 Kaydet", width=92, height=28,
            fg_color="#37474f", hover_color="#455a64", command=self.save_file,
        )
        self.save_btn.pack(side="left", padx=(2, 4))
        _tip(self.save_btn, "Dosyayı Kaydet", "Aktif sekmedeki değişiklikleri atomik olarak diske kaydeder.", "Kaydedilmemişse: 💾 Kaydet *", "Ctrl+S")

        # 2. Orta grup: Çalıştır + Durdur + Seçili + Çalıştırma Modu
        self._run_toolbar_group = ctk.CTkFrame(toolbar, fg_color="transparent")
        self._run_toolbar_group.pack(side="left", pady=5)

        tk.Frame(self._run_toolbar_group, width=1, height=20, bg="#3b4454").pack(side="left", padx=(4, 6), pady=4)

        self.toolbar_run_btn = ctk.CTkButton(
            self._run_toolbar_group, text="▶️ Çalıştır", width=88, height=28,
            fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=12, weight="bold"), command=self.run_current_script,
        )
        self.toolbar_run_btn.pack(side="left", padx=2)
        _tip(
            self.toolbar_run_btn, "Betiği Çalıştır",
            "Aktif Python dosyasını seçili çalıştırma modunda alt konsolda yürütür.",
            "Temp Run / Klasöründe / Save & Run", "F5",
        )

        self.toolbar_stop_btn = ctk.CTkButton(
            self._run_toolbar_group, text="⏹", width=30, height=28,
            fg_color="#7f1d1d", hover_color="#b71c1c",
            font=ctk.CTkFont(size=12, weight="bold"), command=self.stop_current_script,
        )
        self.toolbar_stop_btn.pack(side="left", padx=2)
        _tip(self.toolbar_stop_btn, "Çalışmayı Durdur", "Çalışmakta olan Python alt sürecini güvenle sonlandırır.", "SIGTERM → Alt süreç durur", "Shift+F5")

        self.toolbar_run_sel_btn = ctk.CTkButton(
            self._run_toolbar_group, text="▶ F9", width=48, height=28,
            fg_color="#1f538d", hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.run_selected_code,
        )
        self.toolbar_run_sel_btn.pack(side="left", padx=2)
        _tip(
            self.toolbar_run_sel_btn, "Seçili Kodu Çalıştır",
            "Editörde seçili kod bloğunu (seçim yoksa aktif satırı) hızla çalıştırır.",
            "Seçili satırlar → Konsol çıktısı", "F9",
        )

        self._toolbar_run_mode_var = ctk.StringVar(value=DEFAULT_RUN_MODE)
        self.toolbar_run_mode_combo = ctk.CTkComboBox(
            self._run_toolbar_group,
            values=list(VALID_RUN_MODES),
            variable=self._toolbar_run_mode_var,
            width=156,
            height=28,
            state="readonly",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_toolbar_run_mode_changed,
        )
        self.toolbar_run_mode_combo.pack(side="left", padx=(4, 2))
        _tip(
            self.toolbar_run_mode_combo, "Çalıştırma Modu",
            "F5/F9 çalıştırmasının geçici klasörde, proje klasöründe veya kaydederek yapılmasını seçer.",
            "Temp Run | Temp Run (Klasöründe) | Save & Run",
        )

        # 3. Sağ grup: Paneller & Hızlı Erişim (Kapat düğmesi kaldırıldı)
        self.tb_help_btn = ctk.CTkButton(
            toolbar, text="📖", width=30, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.open_editor_help,
        )
        self.tb_help_btn.pack(side="right", padx=(2, 8), pady=5)
        _tip(self.tb_help_btn, "Python Editör Yardımı", "Ayrıntılı Python Editör kılavuzunu ve kısayol listesini tarayıcıda açar.", "ib_edit_yardim.html", "F1")

        self.tb_diff_btn = ctk.CTkButton(
            toolbar, text="🔍 Fark", width=68, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=self.toggle_live_diff_preview,
        )
        self.tb_diff_btn.pack(side="right", padx=2, pady=5)
        _tip(self.tb_diff_btn, "Canlı Disk Farkı", "Diskteki kayıtlı dosya ile editördeki satır farklarını renkli vurgular.", "+eklenen / ~değişen / -silinen", "Ctrl+Shift+D")

        self.tb_console_btn = ctk.CTkButton(
            toolbar, text="💻 Konsol", width=78, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=self.toggle_console_panel,
        )
        self.tb_console_btn.pack(side="right", padx=2, pady=5)
        _tip(self.tb_console_btn, "Çıktı Konsolu", "Alt taraftaki etkileşimli Python çıktı ve girdi (stdin) konsolunu açar/kapatır.", "stdout / stderr / traceback", "Ctrl+J")

        self.tb_outline_btn = ctk.CTkButton(
            toolbar, text="🧭 Outline", width=80, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=11, weight="bold"),
            command=self.toggle_outline_panel,
        )
        self.tb_outline_btn.pack(side="right", padx=2, pady=5)
        _tip(self.tb_outline_btn, "Kod Yapısı (Outline)", "Dosyadaki tüm sınıf ve fonksiyonların listesini sağ panelde açar/kapatır.", "class / def hızlı atlama", "Ctrl+Shift+O")

        self.tb_find_btn = ctk.CTkButton(
            toolbar, text="🔎", width=32, height=28,
            fg_color="#37474f", hover_color="#455a64", font=ctk.CTkFont(size=13),
            command=self.toggle_find_bar,
        )
        self.tb_find_btn.pack(side="right", padx=2, pady=5)
        _tip(
            self.tb_find_btn, "Bul ve Değiştir",
            "Kod içinde arama ve değiştirme şeridini açar/kapatır; seçili kelimeyi otomatik doldurur.",
            "Aa (Harf) · \\b (Kelime) · .* (Regex)", "Ctrl+F",
        )

    def _sync_toolbar_run_mode_binding(self):
        """Üst araç çubuğu çalıştırma modu seçicisini alt konsol yapılandırma çubuğuyla tek değişkene bağlar."""
        if not hasattr(self, "console_panel") or not hasattr(self.console_panel, "config_bar"):
            return
        cfg_bar = self.console_panel.config_bar
        self._toolbar_run_mode_var = cfg_bar.run_mode_var
        if hasattr(self, "toolbar_run_mode_combo"):
            self.toolbar_run_mode_combo.configure(variable=cfg_bar.run_mode_var)

    def _on_toolbar_run_mode_changed(self, chosen_mode):
        """Üst çubuktan seçilen çalıştırma modunu kalıcı ayarlara ve konsol çubuğuna yansıtır."""
        if hasattr(self, "console_panel") and hasattr(self.console_panel, "config_bar"):
            self.console_panel.config_bar.set_run_mode(chosen_mode)

    def _build_coding_toolbar(self):
        """MD Editör tarzı 6 mantıksal gruplu, ince ayraçlı ve zengin tooltipli 2. satır kodlama araç çubuğunu oluşturur."""
        self.coding_toolbar = ctk.CTkFrame(cast(Any, self), fg_color="#1d222b", corner_radius=6)
        self.coding_toolbar.pack(fill="x", padx=10, pady=(0, 4))
        self._coding_bar_tooltips = []
        self._coding_bar_separators = []
        self._coding_bar_items = []

        btn_font = ctk.CTkFont(family="Segoe UI", size=12, weight="bold")
        mono_font = ctk.CTkFont(family="Consolas", size=12, weight="bold")

        # (icon, width, is_mono, edit_only, attr_name, cmd, title, shortcut, desc, example, item_id)
        groups = [
            # Grup 1: Geri Al / Yinele & Kod Gezintisi
            [
                ("↩", 30, False, True, None, self.undo_edit,
                 "Geri Al", "Ctrl+Z", "Son yapılan metin değişikliğini geri alır.", "Adım adım Undo", "py.edit.undo"),
                ("↪", 30, False, True, None, self.redo_edit,
                 "Yinele", "Ctrl+Y", "Geri alınan son değişikliği yeniden uygular.", "Adım adım Redo", "py.edit.redo"),
                ("⬅", 30, False, False, None, self.jump_nav_back,
                 "Önceki Konum", "Alt+←", "Tanıma Git (F12 / Ctrl+Tık) ile atlamadan önceki konuma ve sekmeye döner.", "Sekmeler arası geri", "py.edit.nav_back"),
                ("➡", 30, False, False, None, self.jump_nav_forward,
                 "Sonraki Konum", "Alt+→", "Geri dönülen konumdan tekrar ileri konuma geçer.", "Sekmeler arası ileri", "py.edit.nav_forward"),
                ("🎯", 30, False, False, None, self.goto_definition_at_index,
                 "Tanıma Git", "F12", "İmleç altındaki sınıf, fonksiyon veya metodun tanımına (gerekirse yeni sekmede) zıplar.", "Ctrl + Tık veya F12", "py.edit.goto_def"),
                ("📍", 30, False, False, None, self.goto_line_dialog,
                 "Satıra Git", "Ctrl+G", "Girilen satır numarasına doğrudan atlar.", "Satır No → 245", "py.edit.goto_line"),
            ],
            # Grup 2: Satır & Blok Düzenleme
            [
                ("#", 30, True, True, None, self.toggle_comment_lines,
                 "Yorum Satırı Aç/Kapat", "Ctrl+/", "Aktif satırı veya seçili satırları # ile yorum satırına çevirir/kaldırır.", "x = 1  ↔  # x = 1", "py.edit.comment"),
                ("⇥", 30, False, True, None, self.indent_selected_or_current_lines,
                 "Girinti Artır", "Tab", "Aktif satırı veya seçili bloğu 4 boşluk sağa kaydırır.", "satir  →      satir", ""),
                ("⇤", 30, False, True, None, self._on_smart_shift_tab,
                 "Girinti Azalt", "Shift+Tab", "Aktif satırın veya seçili bloğun başından 4 boşluk siler.", "    satir  →  satir", ""),
                ("🧬", 30, False, True, None, self.duplicate_selection_or_line,
                 "Satırı / Seçimi Çoğalt", "Ctrl+D", "Aktif satırın veya seçili metnin bir kopyasını hemen altına ekler.", "satir → satir\\nsatir", "py.edit.duplicate"),
                ("⬆", 30, False, True, None, lambda: self.move_lines_vertical(-1),
                 "Satırı Yukarı Taşı", "Alt+↑", "Aktif satırı veya seçili satır bloğunu bir satır yukarı taşır.", "Satır 5 → Satır 4", "py.edit.move_up"),
                ("⬇", 30, False, True, None, lambda: self.move_lines_vertical(1),
                 "Satırı Aşağı Taşı", "Alt+↓", "Aktif satırı veya seçili satır bloğunu bir satır aşağı taşır.", "Satır 5 → Satır 6", "py.edit.move_down"),
                ("🗑", 30, False, True, None, self.delete_current_line,
                 "Aktif Satırı Sil", "Ctrl+Shift+K", "İmlecin bulunduğu satırı (veya seçili satırları) tek hamlede siler.", "Tüm satırı kaldırır", "py.edit.delete_line"),
            ],
            # Grup 3: Kod Kalitesi & Zekâ
            [
                ("✨", 30, False, True, None, self.format_or_clean_code,
                 "Kodu Biçimlendir / Temizle", "Ctrl+Shift+F", "Kod girintilerini, satır sonu boşluklarını ve biçimi otomatik düzenler.", "PEP8 / Temiz biçim", "py.edit.format"),
                ("✓", 30, True, True, None, lambda: self.run_syntax_check(interactive=True),
                 "Sözdizimini Denetle", "F7", "AST ile Python sözdizimi hatalarını anında tarayıp hatalı satıra işaret koyar.", "SyntaxError kontrolü", "py.run.syntax_check"),
                ("💡", 30, False, True, None, self.show_autocomplete_popup,
                 "Otomatik Tamamlama", "Ctrl+Space", "Dosyadaki sınıf, metot, değişken ve Python anahtar kelimelerini önerir.", "self. → metot listesi", "py.edit.autocomplete"),
            ],
            # Grup 4: Python Kod Şablonları
            [
                ("{ }▾", 44, True, True, "tb_snippet_btn", self._show_snippet_menu,
                 "Python Kod Şablonları", "", "def, class, try/except (seçimi sarar), with open, if __name__ ve debug print şablonları ekler.", "try: ... except Exception:", "__snippet_ctx__"),
            ],
            # Grup 5: Görünüm
            [
                ("⏎", 30, False, False, "tb_wrap_btn", self.toggle_wrap,
                 "Satır Kaydırma (Word Wrap)", "Alt+Z", "Uzun satırları pencere genişliğine göre alt satıra sarar veya yatay kaydırmaya döner.", "Açık / Kapalı", "py.view.wrap"),
                ("📏", 30, False, False, "tb_guide_btn", self.cycle_line_length_guide,
                 "Satır Uzunluğu Kılavuzu", "Alt+G", "Dikey sütun kılavuzunu Kapalı → 80 → 100 → 120 arasında değiştirir.", "PEP8 sütun çizgisi", "py.view.line_guide"),
                ("A-", 32, False, False, None, lambda: self.change_font_size(-1),
                 "Yazı Boyutunu Küçült", "Ctrl+-", "Kod alanı, satır numaraları ve yardımcı panellerin yazı boyutunu küçültür.", "13pt → 12pt", "py.view.font_dec"),
                ("A+", 32, False, False, None, lambda: self.change_font_size(1),
                 "Yazı Boyutunu Büyüt", "Ctrl++", "Kod alanı, satır numaraları ve yardımcı panellerin yazı boyutunu büyütür.", "13pt → 14pt", "py.view.font_inc"),
            ],
            # Grup 6: Yedekleme & Karşılaştırma
            [
                ("🛡️", 30, False, True, "tb_bak_btn", self.toggle_pre_save_backup,
                 "Kayıt Öncesi .bak Yedeği", "", "Açıkken her kaydetmeden önce mevcut disk kopyasını otomatik '.bak' olarak yedekler.", "dosya.py → dosya.py.bak", "py.backup.pre_save"),
                ("⏪", 30, False, False, "tb_versions_btn", self.open_backup_version_compare,
                 "Yedek Sürümleriyle Karşılaştır", "Ctrl+Shift+V", "Dosyanın Intelligent Backup veritabanındaki en son yedek sürümüyle farkını açar.", "Yan yana sürüm farkı", "py.backup.versions"),
            ],
        ]

        for g_idx, grp in enumerate(groups):
            if g_idx > 0:
                sep = tk.Frame(self.coding_toolbar, width=1, height=18, bg="#3b4454")
                sep.pack(side="left", padx=(4, 4), pady=4)
                self._coding_bar_separators.append((sep, g_idx))
            for lbl, w, is_mono, edit_only, attr_name, cmd, title, shortcut, desc, example, item_id in grp:
                btn = ctk.CTkButton(
                    self.coding_toolbar, text=lbl, width=w, height=26,
                    fg_color="#2a313d", hover_color="#3b4659", corner_radius=5,
                    font=mono_font if is_mono else btn_font, command=cmd,
                )
                btn.pack(side="left", padx=2, pady=4)
                if attr_name:
                    setattr(self, attr_name, btn)
                self._coding_bar_items.append((btn, edit_only, g_idx, item_id))
                self._coding_bar_tooltips.append(
                    attach_tooltip(btn, title=title, description=desc, example=example, shortcut=shortcut)
                )

    def indent_selected_or_current_lines(self, _event=None):
        """Araç çubuğundan tetiklendiğinde aktif satırın veya seçili satırların başına 4 boşluk girinti ekler."""
        if getattr(self, "read_only", False):
            return "break"
        bounds = self._get_selected_line_bounds()
        if bounds:
            s_line, e_line = bounds
        else:
            cur_line = int(str(self.code_text.index("insert")).split(".")[0])
            s_line, e_line = cur_line, cur_line
        with atomic_text_undo(self.code_text):
            for ln in range(s_line, e_line + 1):
                self.code_text.insert(f"{ln}.0", "    ")
        if bounds:
            self.code_text.tag_remove("sel", "1.0", "end")
            self.code_text.tag_add("sel", f"{s_line}.0", f"{e_line}.end")
        self._update_cursor_status()
        self.code_text.focus_set()
        return "break"

    def _show_snippet_menu(self):
        """{ }▾ düğmesinin hemen altında Python kod şablonları açılır menüsünü MenuBuilder ile gösterir."""
        if getattr(self, "read_only", False) or not hasattr(self, "tb_snippet_btn"):
            return
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_editors import register_py_editor_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager()
        register_py_editor_catalog(mgr.catalog)
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self,
            "py_editor",
            "snippet_ctx",
            ctx=MenuContext(read_only=bool(getattr(self, "read_only", False))),
            theme_dict=get_theme(),
        )
        if menu is None:
            return
        try:
            bx = self.tb_snippet_btn.winfo_rootx()
            by = self.tb_snippet_btn.winfo_rooty() + self.tb_snippet_btn.winfo_height() + 2
            menu.tk_popup(bx, by)
        finally:
            menu.grab_release()

    def insert_python_snippet(self, snippet_key):
        """Seçilen Python kod şablonunu imlecin mevcut girintisine uyumlu biçimde (seçimi sararak) koda ekler."""
        if getattr(self, "read_only", False):
            return False
        try:
            sel_text = self.code_text.get("sel.first", "sel.last")
            has_sel = bool(sel_text)
        except tk.TclError:
            sel_text = ""
            has_sel = False

        anchor = "sel.first" if has_sel else "insert"
        line_str = str(self.code_text.index(anchor)).split(".")[0]
        cur_line_txt = self.code_text.get(f"{line_str}.0", f"{line_str}.end")
        m = re.match(r"^[ \t]*", cur_line_txt)
        base_indent = (m.group(0) if m else "").replace("\t", "    ")

        snippet = build_python_snippet_text(snippet_key, base_indent=base_indent, selected_text=sel_text)
        if not snippet:
            return False

        with atomic_text_undo(self.code_text):
            if snippet_key == "print" and has_sel:
                # Seçili değişkeni silme; hemen alt satıra debug print ekle
                end_line = str(self.code_text.index("sel.last")).split(".")[0]
                insert_at = f"{end_line}.end"
                self.code_text.insert(insert_at, "\n" + snippet.rstrip("\n"))
                self.code_text.mark_set("insert", f"{int(end_line) + 1}.end")
            elif has_sel:
                s_idx = self.code_text.index("sel.first")
                e_idx = self.code_text.index("sel.last")
                # Satır bazlı sarmada satır başından değiştir
                s_ln = int(s_idx.split(".")[0])
                e_ln = int(e_idx.split(".")[0])
                if snippet_key in ("try", "def", "for"):
                    self.code_text.delete(f"{s_ln}.0", f"{e_ln}.end")
                    self.code_text.insert(f"{s_ln}.0", snippet.rstrip("\n"))
                    self.code_text.mark_set("insert", f"{s_ln}.0")
                else:
                    self.code_text.delete(s_idx, e_idx)
                    self.code_text.insert(s_idx, snippet.rstrip("\n"))
                    self.code_text.mark_set("insert", s_idx)
            else:
                if cur_line_txt.strip():
                    self.code_text.insert(f"{line_str}.end", "\n" + snippet.rstrip("\n"))
                    self.code_text.mark_set("insert", f"{int(line_str) + 1}.end")
                else:
                    self.code_text.delete(f"{line_str}.0", f"{line_str}.end")
                    self.code_text.insert(f"{line_str}.0", snippet.rstrip("\n"))
                    self.code_text.mark_set("insert", f"{line_str}.end")

        self.code_text.see("insert")
        self._update_cursor_status()
        self.code_text.focus_set()
        return True

    def _refresh_toolbars_for_mode(self):
        """Salt-okunur / düzenleme moduna göre üst bar ve 2. satır ikon çubuğundaki düğmelerin görünürlüğünü günceller."""
        is_ro = bool(getattr(self, "read_only", False))
        mgr = getattr(self, "menu_manager", None)
        # Üst bar dosya ve çalıştırma grupları
        if hasattr(self, "_file_toolbar_group"):
            if is_ro:
                self._file_toolbar_group.pack_forget()
            elif not self._file_toolbar_group.winfo_ismapped():
                self._file_toolbar_group.pack(side="left", pady=5, after=self.mode_btn)
        if hasattr(self, "_run_toolbar_group"):
            if is_ro:
                self._run_toolbar_group.pack_forget()
            elif not self._run_toolbar_group.winfo_ismapped():
                anchor = self._file_toolbar_group if self._file_toolbar_group.winfo_ismapped() else self.mode_btn
                self._run_toolbar_group.pack(side="left", pady=5, after=anchor)
        if hasattr(self, "tb_diff_btn"):
            show_diff = not is_ro and (mgr is None or mgr.is_enabled("py.backup.live_diff"))
            if not show_diff:
                self.tb_diff_btn.pack_forget()
            elif not self.tb_diff_btn.winfo_ismapped():
                self.tb_diff_btn.pack(side="right", padx=2, pady=5, after=self.tb_help_btn)
        if hasattr(self, "tb_console_btn"):
            show_console = not is_ro and (mgr is None or mgr.is_enabled("py.view.console"))
            if not show_console:
                self.tb_console_btn.pack_forget()
            elif not self.tb_console_btn.winfo_ismapped():
                anchor_r = self.tb_diff_btn if self.tb_diff_btn.winfo_ismapped() else self.tb_help_btn
                self.tb_console_btn.pack(side="right", padx=2, pady=5, after=anchor_r)

        # 2. satır ikon çubuğu (salt-okunur ve aktif kullanım modu AND süzgeciyle)
        mgr = getattr(self, "menu_manager", None)
        if hasattr(self, "coding_toolbar") and hasattr(self, "_coding_bar_items"):
            for child in list(self.coding_toolbar.winfo_children()):
                child.pack_forget()
            sep_map = {g_idx: sep for sep, g_idx in getattr(self, "_coding_bar_separators", [])}
            shown_any_group = False
            last_group = None
            for entry in self._coding_bar_items:
                btn, edit_only, g_idx = entry[0], entry[1], entry[2]
                item_id = entry[3] if len(entry) > 3 else ""
                if is_ro and edit_only:
                    continue
                if mgr is not None and item_id:
                    if item_id == "__snippet_ctx__":
                        snippet_ids = [s[0] for s in PYTHON_SNIPPETS]
                        if not any(mgr.is_enabled(f"py.ctx.snippet.{sk}") for sk in snippet_ids):
                            continue
                    elif not mgr.is_enabled(item_id):
                        continue
                if shown_any_group and g_idx != last_group and g_idx in sep_map:
                    sep_map[g_idx].pack(side="left", padx=(4, 4), pady=4)
                btn.pack(side="left", padx=2, pady=4)
                shown_any_group = True
                last_group = g_idx

        # Bul çubuğundaki Değiştir genişletme oku
        if hasattr(self, "_replace_expand_btn"):
            if is_ro:
                self._replace_expand_btn.pack_forget()
            elif not self._replace_expand_btn.winfo_ismapped():
                self._replace_expand_btn.pack(side="left", padx=(6, 2), pady=5, before=self._find_icon_lbl)
        if mgr is not None and hasattr(self, "_is_py_toolbar_item_visible"):
            mgr.toolbar_binder.apply_to_window(self, self._is_py_toolbar_item_visible)
        self._sync_toolbar_toggle_states()

    def _sync_toolbar_toggle_states(self):
        """Açık/kapalı durumlu araç çubuğu düğmelerinin aktif mavi vurgu rengini senkronize eder."""
        active_bg, active_hv = "#1f538d", "#2a67ad"
        top_idle, top_hv = "#37474f", "#455a64"
        row2_idle, row2_hv = "#2a313d", "#3b4659"

        top_toggles = (
            ("tb_find_btn", bool(getattr(self, "find_bar_visible", False))),
            ("tb_outline_btn", bool(getattr(self, "outline_visible", False))),
            ("tb_console_btn", bool(getattr(self, "console_visible", False))),
            ("tb_diff_btn", bool(getattr(self, "live_diff_enabled", False))),
        )
        for attr, is_on in top_toggles:
            btn = getattr(self, attr, None)
            if btn is not None:
                try:
                    btn.configure(fg_color=active_bg if is_on else top_idle, hover_color=active_hv if is_on else top_hv)
                except tk.TclError:
                    pass

        row2_toggles = (
            ("tb_wrap_btn", bool(getattr(self, "wrap_enabled", False))),
            ("tb_guide_btn", int(getattr(self, "line_guide_limit", 0) or 0) > 0),
            ("tb_bak_btn", bool(getattr(self, "pre_save_backup_enabled", False))),
        )
        for attr, is_on in row2_toggles:
            btn = getattr(self, attr, None)
            if btn is not None:
                try:
                    btn.configure(fg_color=active_bg if is_on else row2_idle, hover_color=active_hv if is_on else row2_hv)
                except tk.TclError:
                    pass

        ver_btn = getattr(self, "tb_versions_btn", None)
        if ver_btn is not None:
            has_ver = getattr(self, "_backup_version_entry", None) is not None
            try:
                ver_btn.configure(
                    fg_color="#2a313d" if has_ver else "#1e222b",
                    text_color="#e6edf3" if has_ver else "#6e7681",
                )
            except tk.TclError:
                pass

    def toggle_console_panel(self, show=None):
        """Alt konsolu açıp kapatır ve üst araç çubuğundaki Konsol düğmesi vurgu rengini senkronize eder."""
        res = cast(Any, super()).toggle_console_panel(show=show)
        self._sync_toolbar_toggle_states()
        return res
