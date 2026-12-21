"""Markdown Görüntüleyici/Editör penceresi için üst menü çubuğu, yeni belge/dosya açma ve kısayol yardım Mixin'i."""

import os
import threading
import tkinter as tk
from tkinter import Menu, filedialog, messagebox
from typing import TYPE_CHECKING, Any
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path
from ib_ui.viewers.ib_markdown_editor_mixin import PROTECTED_MD_CONTEXTS, detect_md_source_context
from ib_ui.viewers.ib_markdown_renderer import ALERT_STYLES, render_markdown_to_text
from ib_ui.viewers.ib_md_insert_mixin import MD_CALLOUT_TYPES, MD_CODE_LANGUAGES
from ib_ui.viewers.ib_md_productivity import MD_TEMPLATE_LABELS
from ib_ui.viewers.ib_rich_clipboard import build_markdown_preview_rich_html, copy_rich_html_to_clipboard


def open_markdown_item_in_editor(app, item_data, read_only=None):
    """Ana pencere sağ tablosundan seçilen Markdown dosyasını (yerel veya MTP) MD Editöründe önizleme/viewer modunda açar."""
    from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

    if not item_data or item_data.get("is_folder"):
        return False
    name = str(item_data.get("name") or "")
    if not name.lower().endswith((".md", ".markdown")):
        return False

    local_path = item_data.get("full_path") or resolve_app_local_file_path(app, name)
    if local_path and os.path.isfile(local_path):
        src_ctx = detect_md_source_context(local_path)
        MarkdownViewerDialog(app, local_path, item_data, read_only=read_only, source_context=src_ctx)
        return True

    device = getattr(app, "current_device", None)
    if device and device.get("type") == "MTP":
        folder_parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(f"⏳ MTP Markdown dosyası açılıyor: {name}")

        def _mtp_worker():
            try:
                tmp_path = MTPService.fetch_item_to_temp(device, folder_parts, name, get_session_preview_dir())
                if not tmp_path or not os.path.isfile(tmp_path):
                    raise RuntimeError("MTP dosyası geçici klasöre aktarılamadı.")
                app.after(
                    0,
                    lambda p=tmp_path: MarkdownViewerDialog(
                        app, p, item_data, read_only=True, source_context="mtp_temp"
                    ),
                )
            except Exception as exc:
                app.after(
                    0,
                    lambda err=str(exc): messagebox.showerror(
                        "Açma Hatası", f"MTP Markdown dosyası açılamadı:\n{err}", parent=app
                    ),
                )

        threading.Thread(target=_mtp_worker, daemon=True).start()
        return True

    messagebox.showwarning("Dosya Bulunamadı", f"Dosya yerel diskte bulunamadı:\n{name}", parent=app)
    return False


def open_session_notes_editor(parent, db, session_id, profile_name="", session_dt="", on_saved_cb=None, force_preview=False):
    """Belirtilen yedekleme oturumu için veritabanı tabanlı Markdown açıklama penceresini (önizleme/düzenleme) açar."""
    from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog

    if not db or not session_id:
        messagebox.showwarning("Oturum Hazır Değil", "Henüz kaydedilmiş bir yedekleme oturumu bulunamadı.", parent=parent)
        return None

    existing_md = db.get_session_notes(session_id)
    prof_disp = (profile_name or "").strip() or "Manuel Yedek"
    dt_disp = (session_dt or "").replace("T", " ").strip()
    doc_title = f"Yedek Açıklaması — {prof_disp}" + (f" ({dt_disp})" if dt_disp else f" (#{int(session_id)})")

    def _save_to_db(new_md):
        ok = db.save_session_notes(session_id, new_md)
        if ok and callable(on_saved_cb):
            on_saved_cb(new_md)
        return ok

    return MarkdownViewerDialog(
        parent,
        file_path=None,
        content=existing_md,
        document_title=doc_title,
        read_only=True if force_preview else bool(existing_md.strip()),
        source_context="database",
        on_save_callback=_save_to_db,
    )


class MarkdownMenuMixin:
    """MarkdownViewerDialog için Python Editör uyumlu üst menü çubuğu ve Dosya akışı metotlarını sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def copy_rich_for_word(self, _event=None):
        """Biçimli Markdown görünümündeki seçimi (veya tüm belgeyi) Word uyumlu açık sayfa HTML'i olarak panoya kopyalar."""
        if getattr(self, "read_only", True) and not getattr(self, "raw_mode", False):
            html_frag, plain_txt, is_partial = build_markdown_preview_rich_html(
                self.doc_text, base_size=self.base_size, use_selection=True
            )
        else:
            tb = getattr(self.doc_text, "_textbox", self.doc_text)
            raw_sel = ""
            is_partial = False
            try:
                raw_sel = tb.get("sel.first", "sel.last")
                if raw_sel:
                    is_partial = True
            except tk.TclError:
                raw_sel = ""
            md_src = raw_sel if is_partial else self.get_content()
            tmp_tb = tk.Text(self)
            try:
                base_d = getattr(self, "base_dir", "") or (
                    os.path.dirname(self.file_path) if getattr(self, "file_path", "") else ""
                )
                render_markdown_to_text(
                    tmp_tb, md_src, base_size=self.base_size, base_dir=base_d, img_max_w=520
                )
                html_frag, plain_txt, _ = build_markdown_preview_rich_html(
                    tmp_tb, base_size=self.base_size, use_selection=False
                )
            finally:
                try:
                    tmp_tb.destroy()
                except Exception:
                    pass

        if not plain_txt and not html_frag:
            return "break"
        ok, err = copy_rich_html_to_clipboard(html_frag, plain_txt, tk_widget=self)
        if ok:
            msg = (
                "🎨 Seçim Word / Yazdırma biçimiyle panoya kopyalandı."
                if is_partial
                else "🎨 Belgenin tamamı Word / Yazdırma biçimiyle panoya kopyalandı."
            )
            self._set_status_notice(msg)
        else:
            self._set_status_notice(f"⚠️ Yalnızca düz metin kopyalandı ({err})")
        return "break"

    def _build_md_menubar(self):
        """Aktif moda (salt-okunur / düzenleme) ve kaynak bağlamına göre üst menü çubuğunu oluşturur."""
        menu_cfg = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 12),
        }
        is_ro = bool(getattr(self, "read_only", True))
        is_prot = bool(getattr(self, "is_protected_context", False))
        is_db = getattr(self, "source_context", "local") == "database" and not getattr(self, "file_path", "")
        has_file = bool(getattr(self, "file_path", ""))

        self.menubar = Menu(self, tearoff=0)

        # 1. Dosya
        self.file_menu = Menu(self.menubar, **menu_cfg)
        if not is_db:
            self.file_menu.add_command(label="🆕 Yeni Boş Belge", accelerator="Ctrl+N", command=self.new_document)
            self.file_menu.add_command(label="📂 Dosyadan Aç / İçe Aktar...", accelerator="Ctrl+O", command=self.open_markdown_file)
            self.file_menu.add_separator()
        if not is_prot and (not is_ro or getattr(self, "is_dirty", False)):
            save_lbl = "💾 DB Kaydet" if is_db else "💾 Kaydet"
            self.file_menu.add_command(label=save_lbl, accelerator="Ctrl+S", command=self.save_document)
        self.file_menu.add_command(
            label="📄 Dosyaya Kaydet..." if is_db else "📄 Farklı Kaydet...",
            accelerator="Ctrl+Shift+S",
            command=self.save_file_as,
        )
        self.file_menu.add_command(label="🌐 HTML Olarak Dışa Aktar...", command=self.export_to_html)
        self.file_menu.add_command(label="🌐 Tarayıcıda Önizle", accelerator="Ctrl+Shift+B", command=self.preview_in_browser)
        if has_file and not is_db:
            self.file_menu.add_command(label="🔄 Diskten Yeniden Yükle", accelerator="Ctrl+R", command=self.reload_from_disk)
        self.file_menu.add_separator()
        mode_lbl = (
            "🔒 Farklı Kaydet & Düzenle"
            if is_prot
            else ("✏️ Düzenleme Moduna Geç" if is_ro else "👁️ Önizleme Moduna Geç")
        )
        self.file_menu.add_command(label=mode_lbl, accelerator="Ctrl+E", command=self.on_edit_mode_button_click)
        if has_file:
            self.file_menu.add_command(label="📂 Dosya Klasörünü Aç", command=self.open_containing_folder)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="❌ Kapat", accelerator="Ctrl+W", command=self._on_close)
        self.menubar.add_cascade(label="Dosya", menu=self.file_menu)

        # 2. Düzen
        self.edit_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.edit_menu.add_command(label="↩️ Geri Al", accelerator="Ctrl+Z", command=self.undo_edit)
            self.edit_menu.add_command(label="↪️ Yinele", accelerator="Ctrl+Y", command=self.redo_edit)
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="✂️ Kes", accelerator="Ctrl+X", command=self.cut_selected_text)
        self.edit_menu.add_command(label="📋 Kopyala", accelerator="Ctrl+C", command=self.copy_selected_text)
        self.edit_menu.add_command(
            label="🎨 Biçimli Kopyala (Word / Yazdırma)",
            accelerator="Ctrl+Shift+C",
            command=self.copy_rich_for_word,
        )
        if not is_ro:
            self.edit_menu.add_command(label="📥 Yapıştır", accelerator="Ctrl+V", command=self.paste_from_clipboard)
        self.edit_menu.add_command(label="☑️ Tümünü Seç", accelerator="Ctrl+A", command=self.select_all_text)
        self.edit_menu.add_command(label="📑 Tüm Markdown Kaynağını Kopyala", command=self.copy_all_markdown)
        self.edit_menu.add_separator()
        self.edit_menu.add_command(label="🔎 Bul", accelerator="Ctrl+F", command=self._focus_search)
        if not is_ro:
            self.edit_menu.add_command(label="🔁 Bul ve Değiştir", accelerator="Ctrl+H", command=self.toggle_replace_bar)
        self.edit_menu.add_command(label="📍 Satıra Git...", accelerator="Ctrl+G", command=self.goto_line_dialog)
        if not is_ro:
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="🧬 Satırı / Seçimi Çoğalt", accelerator="Ctrl+D", command=self.duplicate_selection_or_line)
            self.edit_menu.add_command(label="⬆️ Satırı Yukarı Taşı", accelerator="Alt+Up", command=lambda: self.move_lines_vertical(-1))
            self.edit_menu.add_command(label="⬇️ Satırı Aşağı Taşı", accelerator="Alt+Down", command=lambda: self.move_lines_vertical(1))
            self.edit_menu.add_command(label="🗑️ Aktif Satırı Sil", accelerator="Ctrl+Shift+K", command=self.delete_current_line)
            self.edit_menu.add_separator()
            self.edit_menu.add_command(label="➡️ Girinti Artır", accelerator="Tab", command=self.indent_selection_or_line)
            self.edit_menu.add_command(label="⬅️ Girinti Azalt", accelerator="Shift+Tab", command=self.dedent_selection_or_line)
        self.menubar.add_cascade(label="Düzen", menu=self.edit_menu)

        # 3. Biçim (Düzenleme modunda görünür)
        if not is_ro:
            self.format_menu = Menu(self.menubar, **menu_cfg)
            self.heading_submenu = Menu(self.format_menu, **menu_cfg)
            for lvl in range(1, 7):
                self.heading_submenu.add_command(
                    label=f"H{lvl} — {'#' * lvl} Başlık {lvl}",
                    command=lambda n=lvl: self.md_set_heading_level(n),
                )
            self.heading_submenu.add_separator()
            self.heading_submenu.add_command(label="Başlığı Kaldır", command=lambda: self.md_set_heading_level(0))
            self.format_menu.add_cascade(label="🔠 Başlık Seviyesi", menu=self.heading_submenu)
            self.format_menu.add_separator()
            self.format_menu.add_command(
                label="𝐁 Kalın", accelerator="Ctrl+B", command=lambda: self.md_wrap_selection("**", "**", "kalın")
            )
            self.format_menu.add_command(
                label="𝐼 İtalik", accelerator="Ctrl+I", command=lambda: self.md_wrap_selection("*", "*", "italik")
            )
            self.format_menu.add_command(
                label="S̶ Üstü Çizili", accelerator="Ctrl+Shift+U", command=lambda: self.md_wrap_selection("~~", "~~", "üstü çizili")
            )
            self.format_menu.add_command(
                label="U̲ Altı Çizili", accelerator="Ctrl+U", command=lambda: self.md_wrap_selection("<u>", "</u>", "altı çizili")
            )
            self.format_menu.add_command(
                label="x₂ Alt Simge (<sub>)", command=lambda: self.md_wrap_selection("<sub>", "</sub>", "alt")
            )
            self.format_menu.add_command(
                label="x² Üst Simge (<sup>)", command=lambda: self.md_wrap_selection("<sup>", "</sup>", "üst")
            )
            self.format_menu.add_command(
                label="`Kod` Satır İçi Kod", command=lambda: self.md_wrap_selection("`", "`", "kod")
            )
            self.format_menu.add_command(label="🎨 Renkli Metin...", command=self.md_insert_colored_text)
            self.format_menu.add_separator()
            self.format_menu.add_command(label="🧹 Biçim İşaretlerini Temizle", command=self.md_clear_formatting)
            self.menubar.add_cascade(label="Biçim", menu=self.format_menu)

            # 4. Ekle (Düzenleme modunda görünür)
            self.insert_menu = Menu(self.menubar, **menu_cfg)
            self.insert_menu.add_command(label="• Madde Listesi", command=lambda: self.md_prefix_lines("- "))
            self.insert_menu.add_command(label="1. Numaralı Liste", command=lambda: self.md_prefix_lines("1. "))
            self.insert_menu.add_command(label="☑️ Görev Listesi / Durum Değiştir", accelerator="Ctrl+Shift+X", command=self.md_toggle_checklist)
            self.insert_menu.add_command(label="> Alıntı", command=lambda: self.md_prefix_lines("> "))
            self.callout_submenu = Menu(self.insert_menu, **menu_cfg)
            for c_kind in MD_CALLOUT_TYPES:
                c_lbl = ALERT_STYLES.get(c_kind, (c_kind,))[0]
                self.callout_submenu.add_command(label=f"{c_lbl} ([!{c_kind}])", command=lambda k=c_kind: self.md_insert_callout(k))
            self.insert_menu.add_cascade(label="⚠️ Uyarı Kutusu (Alert)", menu=self.callout_submenu)
            self.insert_menu.add_separator()
            self.code_lang_submenu = Menu(self.insert_menu, **menu_cfg)
            for c_lang in MD_CODE_LANGUAGES:
                self.code_lang_submenu.add_command(label=f"```{c_lang}", command=lambda lg=c_lang: self.md_insert_code_block_lang(lg))
            self.insert_menu.add_cascade(label="``` Kod Bloğu (Dil Seçimli)", menu=self.code_lang_submenu)
            self.insert_menu.add_command(label="🔗 Bağlantı Ekle...", command=self.open_link_wizard)
            self.insert_menu.add_command(label="🖼️ Görsel Ekle...", command=self.md_insert_image)
            self.insert_menu.add_command(label="⊞ Tablo Sihirbazı...", command=self.open_table_wizard)
            self.insert_menu.add_command(label="¹ Dipnot Ekle...", command=self.md_insert_footnote)
            self.insert_menu.add_command(label="😀 Emoji / Rozet Ekle...", command=self.open_emoji_badge_picker)
            self.insert_menu.add_separator()
            self.insert_menu.add_command(label="📑 Otomatik İçindekiler (TOC) Ekle", command=self.md_insert_auto_toc)
            self.templates_submenu = Menu(self.insert_menu, **menu_cfg)
            for tpl_key, tpl_lbl in MD_TEMPLATE_LABELS:
                self.templates_submenu.add_command(label=tpl_lbl, command=lambda tk_k=tpl_key: self.md_insert_template(tk_k))
            self.insert_menu.add_cascade(label="📋 Hazır Belge Şablonları", menu=self.templates_submenu)
            self.insert_menu.add_command(label="🕒 Tarih / Saat Damgası", accelerator="F5", command=self.md_insert_timestamp)
            self.insert_menu.add_command(label="― Yatay Çizgi", command=self.md_insert_hr)
            self.menubar.add_cascade(label="Ekle", menu=self.insert_menu)

        # 5. Görünüm
        self.view_menu = Menu(self.menubar, **menu_cfg)
        self.view_menu.add_command(label="◫ Bölünmüş Görünüm (Canlı Önizleme)", accelerator="Ctrl+Shift+P", command=self.toggle_split_preview)
        self.view_menu.add_command(label="🌐 Tarayıcıda Önizle", accelerator="Ctrl+Shift+B", command=self.preview_in_browser)
        self.view_menu.add_command(label="📑 İçindekiler Paneli", accelerator="Ctrl+Shift+O", command=self.toggle_toc)
        if is_ro:
            self.view_menu.add_command(label="👁️ Biçimli MD / Ham Kaynak Geçişi", command=self.toggle_raw_mode)
        self.view_menu.add_command(label="🔢 Satır Numaraları (Gutter)", command=self.toggle_md_gutter)
        self.view_menu.add_command(label="↩️ Satır Kaydırma (Word Wrap)", accelerator="Alt+Z", command=self.toggle_wrap)
        self.view_menu.add_separator()
        self.view_menu.add_command(label="🔎 Yazı Tipini Büyüt", accelerator="Ctrl++", command=lambda: self.change_font_size(1))
        self.view_menu.add_command(label="🔎 Yazı Tipini Küçült", accelerator="Ctrl+-", command=lambda: self.change_font_size(-1))
        self.view_menu.add_command(label="🔁 Yazı Tipini Sıfırla (12)", accelerator="Ctrl+0", command=self.reset_font_size)
        self.menubar.add_cascade(label="Görünüm", menu=self.view_menu)

        # 6. Araçlar
        self.tools_menu = Menu(self.menubar, **menu_cfg)
        if not is_ro:
            self.tools_menu.add_command(label="📐 Markdown Tablolarını Hizala", command=self.md_align_tables)
            self.tools_menu.add_command(label="🔢 Numaralı Listeyi Yeniden Sırala", command=self.md_renumber_lists)
            self.tools_menu.add_separator()
        self.tools_menu.add_command(label="📊 Belge İstatistikleri...", command=self.open_document_stats_dialog)
        self.tools_menu.add_command(label="📋 Tüm Markdown Kaynağını Kopyala", command=self.copy_all_markdown)
        self.menubar.add_cascade(label="Araçlar", menu=self.tools_menu)

        # 7. Yardım
        self.help_menu = Menu(self.menubar, **menu_cfg)
        self.help_menu.add_command(label="📖 Markdown Kopya Kağıdı ve Kısayollar", accelerator="F1", command=self.show_md_shortcuts_info)
        self.menubar.add_cascade(label="Yardım", menu=self.help_menu)

        self.config(menu=self.menubar)

    def _confirm_discard_or_save_changes(self, action_title):
        """Kaydedilmemiş değişiklik varsa kullanıcıya Kaydet / Kaydetme / İptal sorusu yöneltir."""
        if not getattr(self, "is_dirty", False):
            return True
        disp_name = self._get_document_display_name()
        ans = messagebox.askyesnocancel(
            action_title,
            f"'{disp_name}' belgesinde kaydedilmemiş değişiklikler var.\n\n"
            "Devam etmeden önce kaydetmek ister misiniz?",
            icon="warning",
            parent=self,
        )
        if ans is None:
            return False
        if ans is True:
            return bool(self.save_document())
        return True

    def new_document(self, _event=None):
        """Yeni boş bir yerel Markdown belgesi oluşturup düzenleme modunda açar (Ctrl+N); veritabanı oturumunda kapalıdır."""
        if getattr(self, "source_context", "local") == "database" and not getattr(self, "file_path", ""):
            return "break"
        if not self._confirm_discard_or_save_changes("Yeni Belge"):
            return "break"
        self.file_path = ""
        self.base_dir = ""
        self.document_title = "Yeni Markdown Belgesi"
        self.on_save_callback = None
        self.item_data = {}
        self.diff_line_tags = {}
        self.source_context = "local"
        self.is_protected_context = False
        self.read_only = False
        self.raw_mode = True
        self.was_saved = False
        self.saved_content = None
        self._last_prompted_external_sig = None
        self._load_initial_content(initial_content="")
        self.render_document()
        self._refresh_mode_ui()
        self._set_status_notice("🆕 Yeni boş Markdown belgesi oluşturuldu")
        self.doc_text.focus_set()
        return "break"

    def load_file_from_path(self, target_path):
        """Verilen yerel Markdown dosyasını pencereye yükler ve bağlamını günceller."""
        norm_p = os.path.normpath(target_path)
        self.file_path = norm_p
        self.base_dir = os.path.dirname(norm_p)
        self.document_title = ""
        self.on_save_callback = None
        self.item_data = {"name": os.path.basename(norm_p)}
        self.diff_line_tags = {}
        self.source_context = detect_md_source_context(norm_p)
        self.is_protected_context = self.source_context in PROTECTED_MD_CONTEXTS
        if self.is_protected_context:
            self.read_only = True
        self.raw_mode = not self.read_only
        self._last_prompted_external_sig = None
        self._load_initial_content(initial_content=None)
        self.render_document()
        self._refresh_mode_ui()
        self._set_status_notice(f"📂 Açıldı: {os.path.basename(norm_p)}")
        return True

    def open_markdown_file(self, _event=None):
        """Dosya seçme diyaloğuyla diskten bir Markdown dosyasını açar (Ctrl+O); veritabanı oturumunda kapalıdır."""
        if getattr(self, "source_context", "local") == "database" and not getattr(self, "file_path", ""):
            return "break"
        if not self._confirm_discard_or_save_changes("Dosya Aç"):
            return "break"
        chosen = filedialog.askopenfilename(
            parent=self,
            title="Markdown Dosyası Aç",
            filetypes=[("Markdown Dosyaları", "*.md *.markdown"), ("Metin Dosyaları", "*.txt"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen:
            return "break"
        self.load_file_from_path(chosen)
        return "break"

    def show_md_shortcuts_info(self, _event=None):
        """Markdown sözdizimi kopya kağıdı ve klavye kısayolları penceresini açar (F1)."""
        self.open_md_cheatsheet_dialog()
        return "break"
