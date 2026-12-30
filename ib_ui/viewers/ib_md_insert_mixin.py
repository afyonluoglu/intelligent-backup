"""Markdown Editör için uyarı kutuları, görev listesi, ek biçimler, renkli metin, dil seçimli kod bloğu, tablo/bağlantı/görsel/dipnot ve emoji/rozet araçları."""

from datetime import datetime
import os
import re
import tkinter as tk
from tkinter import Menu, colorchooser, filedialog, messagebox, simpledialog
from urllib.parse import quote
import customtkinter as ctk
from ib_editor.ib_py_editor_ops import atomic_text_undo
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.viewers.ib_markdown_renderer import ALERT_STYLES, EMOJI_MAP

MD_CODE_LANGUAGES = ("python", "sql", "json", "bash", "yaml", "html", "css", "text")
MD_CALLOUT_TYPES = ("NOTE", "TIP", "IMPORTANT", "WARNING", "CAUTION")
_CHECKLIST_TOGGLE_RE = re.compile(r"^([ \t]*[-*+][ \t]+)\[([ xX])\](.*)$")
_BULLET_PREFIX_RE = re.compile(r"^([ \t]*)(?:[-*+][ \t]+)?(.*)$")
_FOOTNOTE_NUM_RE = re.compile(r"\[\^(\d+)\]")
MD_HEX_COLOR_RE = re.compile(r"(?<![0-9a-fA-F#])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])")


def normalize_hex_color_for_picker(raw_hex):
    """3 veya 6 haneli #hex renk kodunu standart 6 haneli küçük harf #rrggbb biçimine çevirir."""
    val = str(raw_hex or "").strip()
    if not val.startswith("#"):
        return "#58a6ff"
    digits = val[1:]
    if len(digits) == 3 and all(ch in "0123456789abcdefABCDEF" for ch in digits):
        return "#" + "".join(ch * 2 for ch in digits).lower()
    if len(digits) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in digits):
        return "#" + digits.lower()
    return "#58a6ff"


def find_hex_color_at_cursor_or_selection(line_text, cursor_col, sel_start_col=None, sel_end_col=None):
    """Satırda imlecin içinde bulunduğu veya seçimin kısmen/tamamen kapsadığı #hex renk kodunu (start, end, hex) döndürür."""
    matches = list(MD_HEX_COLOR_RE.finditer(line_text or ""))
    if not matches:
        return None
    if sel_start_col is not None and sel_end_col is not None and sel_end_col > sel_start_col:
        overlapping = [m for m in matches if sel_start_col < m.end() and sel_end_col > m.start()]
        if not overlapping:
            return None
        if len(overlapping) == 1:
            m = overlapping[0]
            return (m.start(), m.end(), m.group(0))
        for m in overlapping:
            if m.start() <= cursor_col <= m.end():
                return (m.start(), m.end(), m.group(0))
        m = overlapping[0]
        return (m.start(), m.end(), m.group(0))
    for m in matches:
        if m.start() <= cursor_col <= m.end():
            return (m.start(), m.end(), m.group(0))
    return None


def toggle_checklist_line(line):
    """Tek bir Markdown satırında görev kutusu durumunu '- [ ]' <-> '- [x]' olarak değiştirir; yoksa '- [ ] ' ekler."""
    raw = line or ""
    m = _CHECKLIST_TOGGLE_RE.match(raw)
    if m:
        prefix, state_ch, rest = m.groups()
        next_ch = " " if state_ch.lower() == "x" else "x"
        return f"{prefix}[{next_ch}]{rest}"
    m_b = _BULLET_PREFIX_RE.match(raw)
    if m_b:
        indent, body = m_b.groups()
        return f"{indent}- [ ] {body}"
    return f"- [ ] {raw}"


def build_markdown_table(rows, cols, alignment="left"):
    """Belirtilen satır, sütun ve hizalama (left/center/right) ile Markdown tablo şablonu üretir."""
    r_cnt = max(1, min(30, int(rows)))
    c_cnt = max(1, min(12, int(cols)))
    align_key = (alignment or "left").strip().lower()
    sep_token = ":---:" if align_key == "center" else ("---:" if align_key == "right" else ":---")
    header = "| " + " | ".join(f"Sütun {i}" for i in range(1, c_cnt + 1)) + " |"
    divider = "| " + " | ".join(sep_token for _ in range(c_cnt)) + " |"
    body_rows = [
        "| " + " | ".join(f"Değer {r}.{c}" for c in range(1, c_cnt + 1)) + " |"
        for r in range(1, r_cnt + 1)
    ]
    return "\n" + "\n".join([header, divider] + body_rows) + "\n"


def compute_next_footnote_number(text):
    """Belgedeki mevcut sayısal dipnotları ([^1], [^2]...) tarayıp bir sonraki dipnot numarasını döndürür."""
    nums = [int(m.group(1)) for m in _FOOTNOTE_NUM_RE.finditer(text or "")]
    return (max(nums) + 1) if nums else 1


def resolve_safe_relative_image_path(image_path, base_dir):
    """Seçilen görselin base_dir altında güvenli göreli yolunu (posix_yol, güvenli_mi) olarak döndürür."""
    if not image_path:
        return None, False
    if not base_dir:
        return os.path.basename(image_path), False
    try:
        base_real = os.path.realpath(os.path.abspath(base_dir))
        img_real = os.path.realpath(os.path.abspath(image_path))
        if os.path.normcase(os.path.commonpath([base_real, img_real])) != os.path.normcase(base_real):
            return None, False
        rel = os.path.relpath(img_real, base_real).replace("\\", "/")
        return rel, True
    except ValueError:
        return None, False


def build_shields_badge_markdown(label, message, color_hex="1f538d"):
    """Renderer'ın renkli rozet olarak çizdiği shields.io Markdown rozet kodunu üretir."""
    lbl = (label or "Durum").strip()
    msg = (message or "Aktif").strip()
    clean_hex = re.sub(r"[^0-9a-fA-F]", "", (color_hex or "1f538d").lstrip("#"))
    if len(clean_hex) != 6:
        clean_hex = "1f538d"
    enc_lbl = quote(lbl.replace("-", "--").replace("_", "__"), safe="")
    enc_msg = quote(msg.replace("-", "--").replace("_", "__"), safe="")
    return f"![{lbl}: {msg}](https://img.shields.io/badge/{enc_lbl}-{enc_msg}-{clean_hex})"


class MarkdownInsertMixin:
    """Markdown Editör için zengin MD ekleme komutları, biçim çubuğu düğmeleri ve etkileşimli sihirbazları sağlar."""

    def _bind_md_insert_shortcuts(self):
        """Faz 3 zengin biçimlendirme, görev listesi ve tarih/saat kısayollarını ShortcutGuard ile bağlar."""
        mgr = self._get_menu_manager() if hasattr(self, "_get_menu_manager") else None
        if mgr is not None:
            mgr.bind_guarded(self, ("<Control-Shift-x>", "<Control-Shift-X>"), "md.insert.checklist", self.md_toggle_checklist, widget=self.doc_text)
            mgr.bind_guarded(self, ("<Control-Shift-u>", "<Control-Shift-U>"), "md.format.strike", lambda _e: self.md_wrap_selection("~~", "~~", "üstü çizili") if not self.read_only else "break", widget=self.doc_text)
            mgr.bind_guarded(self, ("<Control-u>", "<Control-U>"), "md.format.underline", lambda _e: self.md_wrap_selection("<u>", "</u>", "altı çizili") if not self.read_only else "break", widget=self.doc_text)
            mgr.bind_guarded(self, "<F5>", "md.insert.timestamp", self.md_insert_timestamp)
            return
        self.doc_text.bind("<Control-Shift-x>", self.md_toggle_checklist)
        self.doc_text.bind("<Control-Shift-X>", self.md_toggle_checklist)
        self.doc_text.bind("<Control-Shift-u>", lambda _e: self.md_wrap_selection("~~", "~~", "üstü çizili") if not self.read_only else "break")
        self.doc_text.bind("<Control-Shift-U>", lambda _e: self.md_wrap_selection("~~", "~~", "üstü çizili") if not self.read_only else "break")
        self.doc_text.bind("<Control-u>", lambda _e: self.md_wrap_selection("<u>", "</u>", "altı çizili") if not self.read_only else "break")
        self.doc_text.bind("<Control-U>", lambda _e: self.md_wrap_selection("<u>", "</u>", "altı çizili") if not self.read_only else "break")
        self.bind("<F5>", self.md_insert_timestamp)

    def _build_md_format_bar_buttons(self):
        """Düzenleme modu Markdown biçimlendirme çubuğundaki düğmeleri mantıksal grup ayırıcıları ve zengin ipuçlarıyla oluşturur."""
        self._callout_bar_btn = None
        self._code_bar_btn = None
        self._format_bar_tooltips = []
        self._format_bar_separators = []
        self._md_format_bar_items = []
        _fmt_id_map = {
            "H1": "md.format.h1", "H2": "md.format.h2", "H3": "md.format.h3",
            "B": "md.format.bold", "I": "md.format.italic", "S": "md.format.strike",
            "U": "md.format.underline", "x₂": "md.format.sub", "x²": "md.format.sup",
            "🎨": "md.format.colored_text", "`Kod`": "md.format.inline_code",
            "•": "md.insert.ul", "1.": "md.insert.ol", "☑": "md.insert.checklist",
            ">": "md.insert.quote", "🔗": "md.insert.link", "🖼": "md.insert.image",
            "⊞": "md.insert.table", "¹": "md.insert.footnote", "😀": "md.insert.emoji_badge",
            "―": "md.insert.hr", "🧹": "md.format.clear_fmt",
        }

        # (etiket, genişlik, komut, başlık, kısayol, açıklama, MD örneği) — None öğeleri grup ayırıcı çizgisidir
        fmt_items = (
            ("H1", 30, lambda: self.md_set_heading_level(1), "Ana Başlık (H1)", "", "Aktif satırı 1. düzey ana başlık yapar.", "# Ana Başlık"),
            ("H2", 30, lambda: self.md_set_heading_level(2), "Alt Başlık (H2)", "", "Aktif satırı 2. düzey bölüm başlığı yapar.", "## Bölüm Başlığı"),
            ("H3", 30, lambda: self.md_set_heading_level(3), "Alt Başlık (H3)", "", "Aktif satırı 3. düzey alt başlık yapar.", "### Alt Başlık"),
            None,
            ("B", 28, lambda: self.md_wrap_selection("**", "**", "kalın"), "Kalın Metin", "Ctrl+B", "Seçili metni kalın yapar veya kalın biçimini kaldırır.", "**kalın metin**"),
            ("I", 28, lambda: self.md_wrap_selection("*", "*", "italik"), "İtalik (Eğik) Metin", "Ctrl+I", "Seçili metni italik yapar veya italik biçimini kaldırır.", "*italik metin*"),
            ("S", 28, lambda: self.md_wrap_selection("~~", "~~", "üstü çizili"), "Üstü Çizili", "Ctrl+Shift+U", "Seçili metnin üstünü çizer veya çizgiyi kaldırır.", "~~üstü çizili~~"),
            ("U", 28, lambda: self.md_wrap_selection("<u>", "</u>", "altı çizili"), "Altı Çizili", "Ctrl+U", "Seçili metnin altını HTML etiketiyle çizer.", "<u>altı çizili</u>"),
            ("x₂", 30, lambda: self.md_wrap_selection("<sub>", "</sub>", "alt"), "Alt Simge (Subscript)", "", "Kimyasal formül veya indeks için alt simge ekler.", "H<sub>2</sub>O"),
            ("x²", 30, lambda: self.md_wrap_selection("<sup>", "</sup>", "üst"), "Üst Simge (Superscript)", "", "Üs veya derece ifadesi için üst simge ekler.", "m<sup>2</sup>"),
            ("🎨", 32, self.md_insert_colored_text, "Renkli Metin / Renk Değiştir", "", "Seçili metni renklendirir; imleç veya seçim bir #hex renk kodundaysa mevcut rengi günceller.", '<span style="color:#ff5500">metin</span>'),
            None,
            ("`Kod`", 44, lambda: self.md_wrap_selection("`", "`", "kod"), "Satır İçi Kod", "", "Seçili ifadeyi satır içi kod biçimine alır.", "`değişken_adı`"),
            ("```▾", 42, self._show_code_lang_popup, "Kod Bloğu (Dil Seçimli)", "", "Python, SQL, JSON, Bash vb. dil seçerek kod bloğu ekler.", "```python\nprint('merhaba')\n```"),
            None,
            ("•", 28, lambda: self.md_prefix_lines("- "), "Madde İşaretli Liste", "", "Seçili satırları sırasız madde listesine dönüştürür.", "- Madde 1"),
            ("1.", 28, lambda: self.md_prefix_lines("1. "), "Numaralı Liste", "", "Seçili satırları numaralı listeye dönüştürür.", "1. Birinci adım"),
            ("☑", 30, self.md_toggle_checklist, "Görev Listesi (Checklist)", "Ctrl+Shift+X", "Onay kutusu ekler veya [ ] ↔ [x] durumunu değiştirir.", "- [ ] Yapılacak görev"),
            (">", 28, lambda: self.md_prefix_lines("> "), "Alıntı Bloğu", "", "Seçili satırları alıntı (blockquote) biçimine alır.", "> Alıntı metni"),
            ("⚠▾", 42, self._show_callout_popup, "GitHub Uyarı Kutusu", "", "NOTE, TIP, IMPORTANT, WARNING veya CAUTION kutusu ekler.", "> [!TIP]\n> İpucu metni"),
            None,
            ("🔗", 32, self.open_link_wizard, "Bağlantı Sihirbazı", "", "Metin ve URL girerek bağlantı ekler (panodaki URL'yi algılar).", "[Bağlantı](https://...)"),
            ("🖼", 32, self.md_insert_image, "Görsel Ekle", "", "Belge klasörü altından görsel seçip göreli yolla ekler.", "![açıklama](resim.png)"),
            ("⊞", 30, self.open_table_wizard, "Tablo Sihirbazı", "", "Satır, sütun sayısı ve hizalamayla Markdown tablosu oluşturur.", "| Sütun 1 | Sütun 2 |"),
            ("¹", 28, self.md_insert_footnote, "Dipnot Ekle", "", "Otomatik artan dipnot işareti ve belge sonu açıklaması ekler.", "Metin[^1]  →  [^1]: Kaynak"),
            ("😀", 32, self.open_emoji_badge_picker, "Emoji & Rozet Seçici", "", "Hızlı emoji ızgarası ve renkli Shields.io rozeti ekler.", ":rocket:  /  ![Durum](...)"),
            None,
            ("―", 28, self.md_insert_hr, "Yatay Ayırıcı Çizgi", "", "Bölümleri ayırmak için yatay çizgi ekler.", "---"),
            ("🧹", 32, self.md_clear_formatting, "Biçim İşaretlerini Temizle", "", "Seçili metindeki **, *, ~~, ` ve HTML biçim etiketlerini siler.", "**metin**  →  metin"),
        )
        for spec in fmt_items:
            if spec is None:
                sep = tk.Frame(self.format_bar, width=1, height=18, bg="#434c5e", bd=0)
                sep.pack(side="left", padx=4, pady=6)
                self._format_bar_separators.append(sep)
                continue
            lbl, w, cmd, tip_title, tip_sc, tip_desc, tip_ex = spec
            btn = ctk.CTkButton(
                self.format_bar,
                text=lbl,
                width=w,
                height=24,
                fg_color="#2d3442",
                hover_color="#3d4758",
                font=ctk.CTkFont(size=11, weight="bold" if lbl in ("H1", "H2", "H3", "B", "S", "U") else "normal"),
                command=cmd,
            )
            btn.pack(side="left", padx=2, pady=4)
            tip = attach_tooltip(btn, tip_title, description=tip_desc, example=tip_ex, shortcut=tip_sc)
            self._format_bar_tooltips.append(tip)
            if lbl in _fmt_id_map:
                self._md_format_bar_items.append((btn, _fmt_id_map[lbl]))
            if lbl == "⚠▾":
                self._callout_bar_btn = btn
            elif lbl == "```▾":
                self._code_bar_btn = btn

    def _popup_menu_under_widget(self, menu, widget):
        """Açılır menüyü belirtilen araç çubuğu düğmesinin hemen altında gösterir."""
        if widget is not None and widget.winfo_exists():
            x = widget.winfo_rootx()
            y = widget.winfo_rooty() + widget.winfo_height()
        else:
            x = self.winfo_pointerx()
            y = self.winfo_pointery()
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _show_callout_popup(self):
        """GitHub uyarı kutusu türlerini aktif kullanım modu ve ortak stille ikonsuz açılır menüde gösterir."""
        from ib_core.ib_menu_catalog import strip_menu_icon
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager() if hasattr(self, "_get_menu_manager") else None
        style = mgr.get_menu_style(theme_dict=get_theme()) if mgr is not None else {
            "tearoff": 0, "background": "#232730", "foreground": "#e6edf3",
            "activebackground": "#1f538d", "activeforeground": "#ffffff", "font": ("Segoe UI", 11),
        }
        visible_kinds = [k for k in MD_CALLOUT_TYPES if mgr is None or mgr.is_enabled(f"md.insert.callout.{k.lower()}")]
        if not visible_kinds:
            return
        menu = Menu(self, **style)
        for kind in visible_kinds:
            lbl = strip_menu_icon(ALERT_STYLES.get(kind, (kind,))[0])
            menu.add_command(label=f"{lbl}  ([!{kind}])", command=lambda k=kind: self.md_insert_callout(k))
        self._popup_menu_under_widget(menu, getattr(self, "_callout_bar_btn", None))

    def _show_code_lang_popup(self):
        """Kod bloğu dil seçeneklerini aktif kullanım modu ve ortak stille açılır menüde gösterir."""
        from ib_ui.explorer.ib_theme import get_theme

        mgr = self._get_menu_manager() if hasattr(self, "_get_menu_manager") else None
        style = mgr.get_menu_style(theme_dict=get_theme()) if mgr is not None else {
            "tearoff": 0, "background": "#232730", "foreground": "#e6edf3",
            "activebackground": "#1f538d", "activeforeground": "#ffffff", "font": ("Segoe UI", 11),
        }
        visible_langs = [lg for lg in MD_CODE_LANGUAGES if mgr is None or mgr.is_enabled(f"md.insert.code.{lg}")]
        if not visible_langs:
            return
        menu = Menu(self, **style)
        for lang in visible_langs:
            menu.add_command(label=f"```{lang}", command=lambda lg=lang: self.md_insert_code_block_lang(lg))
        self._popup_menu_under_widget(menu, getattr(self, "_code_bar_btn", None))

    def md_insert_callout(self, kind="NOTE"):
        """Seçili metni veya yeni bloğu GitHub uyarı kutusu (> [!NOTE/TIP/IMPORTANT/WARNING/CAUTION]) olarak ekler."""
        if self.read_only:
            return "break"
        k = (kind or "NOTE").strip().upper()
        if k not in MD_CALLOUT_TYPES:
            k = "NOTE"
        with atomic_text_undo(self.doc_text):
            try:
                s_idx = self.doc_text.index("sel.first")
                e_idx = self.doc_text.index("sel.last")
                body_lines = self.doc_text.get(s_idx, e_idx).splitlines() or ["Açıklama metni"]
                quoted = "\n".join(f"> {ln}" for ln in body_lines)
                block = f"> [!{k}]\n{quoted}\n"
                self.doc_text.delete(s_idx, e_idx)
                self.doc_text.insert(s_idx, block)
            except tk.TclError:
                self.doc_text.insert("insert", f"\n> [!{k}]\n> Açıklama metni\n")
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_toggle_checklist(self, _event=None):
        """Aktif veya seçili satırlarda görev kutusunu '- [ ]' <-> '- [x]' olarak değiştirir (Ctrl+Shift+X)."""
        if self.read_only:
            return "break"
        s_ln, e_ln = self._get_selected_line_bounds()
        with atomic_text_undo(self.doc_text):
            for ln in range(s_ln, e_ln + 1):
                raw_line = self.doc_text.get(f"{ln}.0", f"{ln}.0 lineend")
                updated = toggle_checklist_line(raw_line)
                self.doc_text.delete(f"{ln}.0", f"{ln}.0 lineend")
                self.doc_text.insert(f"{ln}.0", updated)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def _detect_hex_color_target_in_doc(self):
        """Düzenleme alanında imlecin içinde olduğu veya seçimin kısmen/tamamen kapsadığı #hex rengini (satır, baş, son, hex) döndürür."""
        try:
            c_ln, c_col = map(int, self.doc_text.index("insert").split("."))
        except Exception:
            return None
        try:
            s_idx = self.doc_text.index("sel.first")
            e_idx = self.doc_text.index("sel.last")
            s_ln, s_col = map(int, s_idx.split("."))
            e_ln, e_col = map(int, e_idx.split("."))
            if s_ln != e_ln:
                return None
            line_text = self.doc_text.get(f"{s_ln}.0", f"{s_ln}.0 lineend")
            found = find_hex_color_at_cursor_or_selection(
                line_text, c_col if c_ln == s_ln else s_col, s_col, e_col
            )
            return (s_ln, found[0], found[1], found[2]) if found else None
        except tk.TclError:
            line_text = self.doc_text.get(f"{c_ln}.0", f"{c_ln}.0 lineend")
            found = find_hex_color_at_cursor_or_selection(line_text, c_col)
            return (c_ln, found[0], found[1], found[2]) if found else None

    def md_insert_colored_text(self, color_hex=None):
        """İmleç/seçim mevcut bir #hex renk kodundaysa o rengi yerinde günceller; değilse seçili metni <span style="color:#..."> ile sarar."""
        if self.read_only:
            return "break"
        target = self._detect_hex_color_target_in_doc()
        hex_col = color_hex
        if not hex_col:
            init_col = normalize_hex_color_for_picker(target[3]) if target else "#58a6ff"
            dlg_title = f"Mevcut Rengi Değiştir ({target[3]})" if target else "Metin Rengi Seç"
            picked = colorchooser.askcolor(title=dlg_title, initialcolor=init_col, parent=self)
            hex_col = picked[1] if (picked and picked[1]) else None
        if not hex_col:
            return "break"
        if target:
            t_ln, t_start, t_end, _old_hex = target
            s_pos = f"{t_ln}.{t_start}"
            e_pos = f"{t_ln}.{t_end}"
            new_end = f"{t_ln}.{t_start + len(hex_col)}"
            with atomic_text_undo(self.doc_text):
                self.doc_text.delete(s_pos, e_pos)
                self.doc_text.insert(s_pos, hex_col)
                self.doc_text.tag_remove("sel", "1.0", "end")
                self.doc_text.tag_add("sel", s_pos, new_end)
                self.doc_text.mark_set("insert", new_end)
            self._on_text_modified()
            if hasattr(self, "_apply_raw_md_highlight_now"):
                self._apply_raw_md_highlight_now()
            self.doc_text.focus_set()
            return "break"
        res = self.md_wrap_selection(f'<span style="color:{hex_col}">', "</span>", "renkli metin")
        if hasattr(self, "_apply_raw_md_highlight_now"):
            self._apply_raw_md_highlight_now()
        return res

    def md_insert_code_block_lang(self, lang="python"):
        """Seçili metni veya yer tutucuyu belirtilen dil etiketiyle (```lang) kod bloğu olarak ekler."""
        clean_lang = (lang or "text").strip().lower()
        return self.md_wrap_selection(f"```{clean_lang}\n", "\n```", "# kod")

    def open_table_wizard(self):
        """Satır sayısı, sütun sayısı ve sütun hizalaması seçilebilen etkileşimli Tablo Sihirbazı penceresini açar."""
        if self.read_only:
            return "break"
        dlg = ctk.CTkToplevel(self)
        dlg.title("⊞ Tablo Sihirbazı")
        dlg.geometry("330x235")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        frm = ctk.CTkFrame(dlg, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=16, pady=12)

        ctk.CTkLabel(frm, text="Satır Sayısı (veri satırı):", font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w", pady=5)
        rows_ent = ctk.CTkEntry(frm, width=100)
        rows_ent.insert(0, "3")
        rows_ent.grid(row=0, column=1, sticky="e", pady=5)

        ctk.CTkLabel(frm, text="Sütun Sayısı:", font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w", pady=5)
        cols_ent = ctk.CTkEntry(frm, width=100)
        cols_ent.insert(0, "3")
        cols_ent.grid(row=1, column=1, sticky="e", pady=5)

        ctk.CTkLabel(frm, text="Hizalama:", font=ctk.CTkFont(size=12)).grid(row=2, column=0, sticky="w", pady=5)
        align_var = ctk.StringVar(value="Sol")
        ctk.CTkOptionMenu(frm, values=["Sol", "Orta", "Sağ"], variable=align_var, width=100).grid(row=2, column=1, sticky="e", pady=5)

        def _confirm():
            try:
                r_val = int(rows_ent.get().strip())
                c_val = int(cols_ent.get().strip())
            except ValueError:
                messagebox.showwarning("Geçersiz Değer", "Satır ve sütun sayısı tam sayı olmalıdır.", parent=dlg)
                return
            align_map = {"Sol": "left", "Orta": "center", "Sağ": "right"}
            tbl = build_markdown_table(r_val, c_val, align_map.get(align_var.get(), "left"))
            with atomic_text_undo(self.doc_text):
                self.doc_text.insert("insert", tbl)
            self._on_text_modified()
            dlg.destroy()
            self.doc_text.focus_set()

        btn_row = ctk.CTkFrame(frm, fg_color="transparent")
        btn_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(16, 0))
        ctk.CTkButton(btn_row, text="İptal", width=90, fg_color="#455a64", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ctk.CTkButton(btn_row, text="⊞ Ekle", width=110, fg_color="#1f538d", command=_confirm).pack(side="right")
        return "break"

    def open_link_wizard(self):
        """Görünen metin ve URL alanlarıyla (panodaki URL'yi otomatik algılayan) Bağlantı Sihirbazını açar."""
        if self.read_only:
            return "break"
        sel_text = ""
        has_sel = False
        try:
            sel_text = self.doc_text.get("sel.first", "sel.last")
            has_sel = True
        except tk.TclError:
            pass
        clip_url = ""
        try:
            clip_raw = (self.clipboard_get() or "").strip()
            if clip_raw.startswith(("http://", "https://")):
                clip_url = clip_raw
        except tk.TclError:
            pass

        dlg = ctk.CTkToplevel(self)
        dlg.title("🔗 Bağlantı Ekle")
        dlg.geometry("420x200")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        frm = ctk.CTkFrame(dlg, fg_color="transparent")
        frm.pack(fill="both", expand=True, padx=16, pady=12)

        ctk.CTkLabel(frm, text="Görünen Metin:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        txt_ent = ctk.CTkEntry(frm, placeholder_text="Bağlantı açıklaması")
        txt_ent.pack(fill="x", pady=(2, 8))
        if sel_text:
            txt_ent.insert(0, sel_text)

        ctk.CTkLabel(frm, text="URL / Hedef:", font=ctk.CTkFont(size=12)).pack(anchor="w")
        url_ent = ctk.CTkEntry(frm, placeholder_text="https://...")
        url_ent.pack(fill="x", pady=(2, 12))
        if clip_url:
            url_ent.insert(0, clip_url)

        def _confirm():
            lbl = txt_ent.get().strip() or "bağlantı"
            url = url_ent.get().strip() or "https://"
            md_link = f"[{lbl}]({url})"
            with atomic_text_undo(self.doc_text):
                if has_sel:
                    try:
                        self.doc_text.delete("sel.first", "sel.last")
                    except tk.TclError:
                        pass
                self.doc_text.insert("insert", md_link)
            self._on_text_modified()
            dlg.destroy()
            self.doc_text.focus_set()

        btn_row = ctk.CTkFrame(frm, fg_color="transparent")
        btn_row.pack(fill="x")
        ctk.CTkButton(btn_row, text="İptal", width=88, fg_color="#455a64", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ctk.CTkButton(btn_row, text="🔗 Ekle", width=108, fg_color="#1f538d", command=_confirm).pack(side="right")
        return "break"

    def md_insert_image(self, image_path=None):
        """Yerel görsel seçip base_dir altında güvenli göreli yol ile ![alt](yol) Markdown etiketi ekler."""
        if self.read_only:
            return "break"
        base_d = getattr(self, "base_dir", "") or (
            os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
        )
        chosen = image_path
        if not chosen:
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Görsel Seç",
                initialdir=base_d if (base_d and os.path.isdir(base_d)) else None,
                filetypes=[("Görsel Dosyaları", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return "break"

        rel_path, is_safe = resolve_safe_relative_image_path(chosen, base_d)
        if base_d and not is_safe:
            messagebox.showwarning(
                "Klasör Sınırı",
                "Güvenlik gereği yalnızca belgenin bulunduğu klasör (veya alt klasörleri) içindeki görseller göreli yolla eklenebilir.",
                parent=self,
            )
            return "break"
        alt_txt = os.path.splitext(os.path.basename(chosen))[0] or "Görsel"
        final_ref = rel_path or os.path.basename(chosen)
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", f"![{alt_txt}]({final_ref})")
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_insert_footnote(self, note_text=None):
        """Otomatik artan numarayla imlece [^n] referansı, belge sonuna [^n]: açıklama tanımı ekler."""
        if self.read_only:
            return "break"
        next_num = compute_next_footnote_number(self.get_content())
        desc = note_text
        if desc is None:
            desc = simpledialog.askstring(
                "Dipnot Ekle", f"[^{next_num}] dipnot açıklaması:", parent=self
            )
        if desc is None:
            return "break"
        desc_clean = desc.strip() or f"Dipnot {next_num}"
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", f"[^{next_num}]")
            cur_all = self.doc_text.get("1.0", "end-1c")
            prefix_nl = "\n\n" if cur_all and not cur_all.endswith("\n\n") else ("\n" if cur_all and not cur_all.endswith("\n") else "")
            self.doc_text.insert("end", f"{prefix_nl}[^{next_num}]: {desc_clean}\n")
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_insert_emoji(self, shortcode):
        """Seçilen emoji kısayolunu (ör. :rocket:) imleç konumuna ekler."""
        if self.read_only or not shortcode:
            return "break"
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", shortcode)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_insert_badge(self, label, message, color_hex="1f538d"):
        """Shields.io renkli rozet Markdown etiketini imleç konumuna ekler."""
        if self.read_only:
            return "break"
        badge_md = build_shields_badge_markdown(label, message, color_hex)
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", badge_md)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def open_emoji_badge_picker(self):
        """EMOJI_MAP hızlı seçim ızgarası ve Shields.io rozet oluşturucusunu içeren pencereyi açar."""
        if self.read_only:
            return "break"
        dlg = ctk.CTkToplevel(self)
        dlg.title("😀 Emoji ve Rozet Ekle")
        dlg.geometry("430x320")
        dlg.resizable(False, False)
        dlg.transient(self)
        dlg.grab_set()

        ctk.CTkLabel(dlg, text="😀 Hızlı Emoji Ekle", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=14, pady=(10, 4))
        grid_frm = ctk.CTkFrame(dlg, fg_color="transparent")
        grid_frm.pack(fill="x", padx=12)
        seen_glyphs = set()
        items = []
        for code, glyph in EMOJI_MAP.items():
            if glyph not in seen_glyphs:
                seen_glyphs.add(glyph)
                items.append((code, glyph))
        for idx, (code, glyph) in enumerate(items[:18]):
            r_i, c_i = divmod(idx, 6)
            ctk.CTkButton(
                grid_frm,
                text=glyph,
                width=58,
                height=30,
                fg_color="#2d3442",
                hover_color="#1f538d",
                command=lambda sc=code: (self.md_insert_emoji(sc), dlg.destroy()),
            ).grid(row=r_i, column=c_i, padx=3, pady=3)

        ctk.CTkLabel(dlg, text="🏷️ Renkli Rozet (Shields.io)", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", padx=14, pady=(12, 4))
        b_frm = ctk.CTkFrame(dlg, fg_color="transparent")
        b_frm.pack(fill="x", padx=14)
        lbl_ent = ctk.CTkEntry(b_frm, placeholder_text="Etiket (ör: Durum)", width=130)
        lbl_ent.insert(0, "Durum")
        lbl_ent.pack(side="left", padx=(0, 6))
        msg_ent = ctk.CTkEntry(b_frm, placeholder_text="Değer (ör: Tamam)", width=130)
        msg_ent.insert(0, "Hazır")
        msg_ent.pack(side="left", padx=(0, 6))
        col_ent = ctk.CTkEntry(b_frm, placeholder_text="Renk hex", width=85)
        col_ent.insert(0, "2e7d32")
        col_ent.pack(side="left")

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(12, 10))
        ctk.CTkButton(btn_row, text="Kapat", width=80, fg_color="#455a64", command=dlg.destroy).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            btn_row,
            text="🏷️ Rozet Ekle",
            width=116,
            fg_color="#1f538d",
            command=lambda: (self.md_insert_badge(lbl_ent.get(), msg_ent.get(), col_ent.get()), dlg.destroy()),
        ).pack(side="right")
        return "break"

    def md_insert_timestamp(self, _event=None):
        """Düzenleme modunda imleç konumuna güncel tarih-saat damgasını (YYYY-AA-GG SS:DD) ekler (F5)."""
        if self.read_only:
            return "break"
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        with atomic_text_undo(self.doc_text):
            self.doc_text.insert("insert", stamp)
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"
