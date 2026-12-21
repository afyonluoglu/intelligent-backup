"""Word (.docx) okuyucu için zengin meta şerit, canlı durum çubuğu, dış değişiklik yenileme, tooltipler ve F1 kısayol yardımı Mixin'i."""

import bisect
import os
import re
import tkinter as tk
from typing import TYPE_CHECKING, Any, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_docx_rich_parser import parse_docx_rich_document
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_window_utils import WidgetTooltip
from ib_ui.viewers.ib_docx_viewer_helpers import _collect_rich_plain_text

DOCX_SHORTCUTS_SECTIONS = (
    (
        "🔎 Arama ve Gezinme",
        (
            ("Ctrl + F", "Arama kutusuna odaklanır"),
            ("Enter / F3", "Sonraki arama eşleşmesine atlar"),
            ("Shift + Enter / Shift + F3", "Önceki arama eşleşmesine döner"),
            ("Esc", "Aktif aramayı / sonuç çekmecesini temizler, boşsa pencereyi kapatır"),
            ("Ctrl + Shift + O", "Sol İçindekiler kenar çubuğunu açar veya gizler"),
            ("Ctrl + G", "Hızlı Atla paletini açar (başlık, sayfa S12, tablo T3, yer imi)"),
            ("Ctrl + B", "Geçerli satıra geçici yer imi ekler veya kaldırır"),
            ("F2 / Shift + F2", "Sonraki veya önceki geçici yer imine atlar"),
        ),
    ),
    (
        "🔍 Yakınlaştırma ve Görünüm",
        (
            ("Ctrl + Fare Tekerleği", "Belgeyi %10 adımlarla yakınlaştırır veya uzaklaştırır"),
            ("Ctrl + + / Ctrl + -", "Belgeyi klavye ile yakınlaştırır veya uzaklaştırır"),
            ("Ctrl + 0", "Yakınlaştırmayı varsayılan %100 ölçeğine sıfırlar"),
            ("F10", "Odak okuma modunu açar veya kapatır"),
            ("F11", "Pencereyi ekranı kapla / normal boyut arasında değiştirir"),            
            ("F5 / Ctrl + R", "Belgeyi diskten güncel haliyle yeniden yükler"),
        ),
    ),
    (
        "📋 Seçim, Bağlantılar ve Pencere",
        (
            ("Ctrl + C / Ctrl + A", "Seçili metni veya tüm belge metnini kopyalar"),
            ("Ctrl + Shift + C", "Seçimi veya tüm belgeyi Word/HTML biçiminde panoya kopyalar"),
            ("Ctrl + P", "Belgeyi Microsoft Word veya tarayıcı A4 HTML önizlemesi ile yazdırır"),
            ("Görsele Çift Tık", "Görseli Lightbox penceresinde büyütür ve döndürür"),
            ("Bağlantıya Tıklama", "Güvenli http/https/mailto bağlantılarını açar"),
            ("Sağ Tık", "Kopyalama, bağlantı ve yakınlaştırma bağlam menüsünü açar"),
            ("F1", "Bu kısayol yardım penceresini açar"),
            ("Ctrl + W / Esc", "Okuyucu penceresini kapatır"),
        ),
    ),
)


def estimate_reading_minutes(word_count: int, wpm: int = 200) -> int:
    """Kelime sayısına göre dakikada ortalama okuma hızından tahmini okuma süresini (dk) hesaplar."""
    words = int(word_count or 0)
    if words <= 0:
        return 0
    return max(1, int(round(words / max(1, int(wpm)))))


def compute_reading_progress_percent(first: float, last: float) -> int:
    """Tk Text yview (first, last) oranlarından 0-100 arası gerçekçi okuma ilerleme yüzdesini döndürür."""
    f = max(0.0, min(1.0, float(first or 0.0)))
    l = max(f, min(1.0, float(last or 0.0)))
    if l >= 0.995 or (f <= 0.001 and l >= 0.999):
        return 100
    span = max(0.0, l - f)
    denom = max(1e-6, 1.0 - span)
    return max(0, min(100, int(round((f / denom) * 100.0))))


def get_file_disk_signature(file_path: str) -> Optional[Tuple[int, int]]:
    """Dosyanın diskteki (mtime_ns, boyut) imzasını güvenli biçimde döndürür; dosya yoksa None verir."""
    if not file_path:
        return None
    try:
        st = os.stat(file_path)
        return (int(st.st_mtime_ns), int(st.st_size))
    except OSError:
        return None


def format_docx_meta_text(file_path: str, metadata, show_revisions: bool = False) -> str:
    """Word belgesi meta verilerini sayfa, başlık, revizyon ve tahmini okuma süresi dahil biçimler."""
    f_sz = "-"
    if file_path and os.path.isfile(file_path):
        try:
            f_sz = MTPService.format_file_size(os.path.getsize(file_path))
        except OSError:
            pass
    bits = [f"📦 {f_sz}"]
    title = str(getattr(metadata, "title", "") or "").strip()
    if title:
        short_title = f"{title[:45]}…" if len(title) > 48 else title
        bits.append(f"🏷️ {short_title}")
    author = str(getattr(metadata, "last_modified_by", "") or getattr(metadata, "author", "") or "").strip()
    if author:
        bits.append(f"✍️ {author}")
    pages = int(getattr(metadata, "pages", 0) or 0)
    if pages > 0:
        bits.append(f"📄 {pages:,} sayfa")
    words = int(getattr(metadata, "words", 0) or 0)
    bits.append(f"📝 {words:,} kelime")
    read_min = estimate_reading_minutes(words)
    if read_min > 0:
        bits.append(f"⏱️ ~{read_min} dk")
    para_cnt = int(getattr(metadata, "paragraph_count", 0) or 0)
    tbl_cnt = int(getattr(metadata, "table_count", 0) or 0)
    media_cnt = int(getattr(metadata, "media_count", 0) or 0)
    bits.append(f"¶ {para_cnt:,} paragraf")
    bits.append(f"▦ {tbl_cnt} tablo")
    bits.append(f"🖼️ {media_cnt} görsel")
    rev = str(getattr(metadata, "revision", "") or "").strip()
    if rev:
        bits.append(f"🔖 Rev. {rev}")
    if getattr(metadata, "has_tracked_changes", False):
        bits.append("👁️ Revizyonlar Gösteriliyor" if show_revisions else "⚠️ Revizyon işaretleri temizlendi")
    return "   •   ".join(bits)


class DocxUxMixin:
    """DocxViewerDialog için zengin meta şerit, canlı okuma istatistikleri, yenileme ve kısayol yardımı sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_docx_ux_state(self) -> None:
        """Meta şerit, canlı durum çubuğu, dosya değişiklik izleme ve yardım penceresi durumlarını başlatır."""
        self._disk_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        self._last_notified_disk_sig = self._disk_sig
        self._external_change_banner = None
        self._external_banner_visible = False
        self._reading_pct = 0
        self._active_breadcrumb = ""
        self._selection_stats_text = ""
        self._live_info_lbl = None
        self._meta_bar_lbl = None
        self._meta_strip_frame = None
        self._show_revisions = False
        self._rev_toggle_btn = None
        self._inspector_btn = None
        self._inspector_win = None
        self._shortcuts_win = None

    def _build_meta_bar(self) -> None:
        """Dosya boyutu, başlık, yazar, sayfa, okuma süresi, revizyon, Denetçi ve Revizyon düğmelerini çizer."""
        strip = ctk.CTkFrame(self, fg_color="#1d2733", corner_radius=6)
        strip.pack(fill="x", padx=12, pady=(0, 6))
        self._meta_strip_frame = strip
        self._inspector_btn = ctk.CTkButton(
            strip,
            text="🔍 Denetçi",
            width=86,
            height=24,
            fg_color="#2d3b4e",
            hover_color="#3d4f66",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.open_docx_inspector,
        )
        self._inspector_btn.pack(side="right", padx=(4, 8), pady=4)
        self._rev_toggle_btn = ctk.CTkButton(
            strip,
            text="✏️ Revizyonları Göster",
            width=152,
            height=24,
            fg_color="#78350f",
            hover_color="#92400e",
            text_color="#fde68a",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.toggle_revisions_mode,
        )
        if getattr(getattr(self._doc, "metadata", None), "has_tracked_changes", False):
            self._rev_toggle_btn.pack(side="right", padx=(4, 2), pady=4)
        if hasattr(self, "_build_version_badge_control"):
            self._build_version_badge_control(strip)
        lbl = ctk.CTkLabel(
            strip,
            text=format_docx_meta_text(self.file_path, self._doc.metadata, show_revisions=self._show_revisions),
            font=ctk.CTkFont(size=12),
            text_color="#cfd8dc",
            anchor="w",
            cursor="hand2",
        )
        lbl.pack(side="left", fill="x", expand=True, padx=(12, 6), pady=5)
        lbl.bind("<Button-1>", self.open_docx_inspector)
        self._meta_bar_lbl = lbl

    def _refresh_meta_bar(self) -> None:
        """Belge yeniden yüklendikten veya revizyon modu değiştikten sonra meta şeridini günceller."""
        meta = getattr(self._doc, "metadata", None)
        if getattr(self, "_meta_bar_lbl", None) is not None:
            self._meta_bar_lbl.configure(
                text=format_docx_meta_text(self.file_path, meta, show_revisions=bool(getattr(self, "_show_revisions", False)))
            )
        rev_btn = getattr(self, "_rev_toggle_btn", None)
        if rev_btn is not None:
            has_rev = bool(getattr(meta, "has_tracked_changes", False))
            if has_rev:
                if bool(getattr(self, "_show_revisions", False)):
                    rev_btn.configure(text="🧹 Temiz Görünüm", fg_color="#14532d", hover_color="#166534", text_color="#bbf7d0")
                else:
                    rev_btn.configure(text="✏️ Revizyonları Göster", fg_color="#78350f", hover_color="#92400e", text_color="#fde68a")
                if not rev_btn.winfo_manager():
                    rev_btn.pack(side="right", padx=(4, 2), pady=4)
            elif rev_btn.winfo_manager():
                rev_btn.pack_forget()
        if hasattr(self, "_refresh_backup_versions"):
            self._refresh_backup_versions()

    def toggle_revisions_mode(self) -> bool:
        """İzlenen Değişiklikleri (Track Changes) Temiz Görünüm ile Revizyonları Göster arasında değiştirir."""
        self._show_revisions = not bool(getattr(self, "_show_revisions", False))
        anchor = self._capture_scroll_anchor()
        self._doc = parse_docx_rich_document(
            self.file_path, include_media=True, include_revisions=self._show_revisions
        )
        self.full_text = _collect_rich_plain_text(self._doc)
        self._refresh_meta_bar()
        self._render_document_content(scroll_anchor=anchor)
        if getattr(self, "status_lbl", None) is not None:
            msg = "✏️ Revizyonlar gösteriliyor (eklenen yeşil, silinen kırmızı)." if self._show_revisions else "🧹 Temiz son görünüm etkin."
            self.status_lbl.configure(text=msg)
        return self._show_revisions

    def open_docx_inspector(self, _event=None):
        """Belge Özellikleri, Güvenlik (SHA-256, OLE, Makro) ve Font Denetçisi penceresini açar."""
        existing = getattr(self, "_inspector_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass
        from ib_ui.viewers.ib_docx_inspector_dialog import DocxInspectorDialog

        self._inspector_win = DocxInspectorDialog(self, self.file_path, doc=getattr(self, "_doc", None))
        return self._inspector_win

    def _destroy_ux_windows(self) -> None:
        """UX katmanına ait yardımcı pencereleri (Kısayollar ve Teknik Denetçi) güvenli biçimde kapatır."""
        for attr in ("_shortcuts_win", "_inspector_win"):
            win = getattr(self, attr, None)
            if win is not None:
                try:
                    if win.winfo_exists():
                        win.destroy()
                except tk.TclError:
                    pass
                setattr(self, attr, None)

    def _build_external_change_banner(self, parent_container) -> None:
        """Diskte dış değişiklik algılandığında açılan yenileme uyarı şeridini oluşturur (başlangıçta gizli)."""
        banner = ctk.CTkFrame(parent_container, fg_color="#3f2e12", corner_radius=6, border_width=1, border_color="#d97706")
        self._external_change_banner = banner
        ctk.CTkLabel(
            banner,
            text="🔄 Belge diskte güncellendi (ör. Microsoft Word ile kaydedildi).",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#fde68a",
            anchor="w",
        ).pack(side="left", padx=(12, 8), pady=5)
        ctk.CTkButton(
            banner, text="×", width=24, height=24, fg_color="transparent", hover_color="#92400e",
            font=ctk.CTkFont(size=13, weight="bold"), command=self._hide_external_change_banner,
        ).pack(side="right", padx=(4, 8), pady=4)
        ctk.CTkButton(
            banner, text="🔄 Şimdi Yenile (F5)", width=142, height=26,
            fg_color="#d97706", hover_color="#b45309", text_color="#111827",
            font=ctk.CTkFont(size=12, weight="bold"), command=self.reload_document_from_disk,
        ).pack(side="right", padx=4, pady=4)

    def _show_external_change_banner(self) -> None:
        """Dış değişiklik uyarı şeridini ana gövde alanının hemen üstünde görünür kılar."""
        banner = getattr(self, "_external_change_banner", None)
        if banner is None or self._external_banner_visible:
            return
        self._external_banner_visible = True
        body = getattr(self, "body_frame", None)
        if body is not None:
            banner.pack(fill="x", padx=12, pady=(0, 6), before=body)
        else:
            banner.pack(fill="x", padx=12, pady=(0, 6))

    def _hide_external_change_banner(self) -> None:
        """Dış değişiklik uyarı şeridini gizler."""
        banner = getattr(self, "_external_change_banner", None)
        if banner is None or not self._external_banner_visible:
            return
        self._external_banner_visible = False
        banner.pack_forget()

    def check_external_file_change(self) -> bool:
        """Diskteki .docx dosyasının değişim imzasını denetler; güncellenmişse tek seferlik uyarı şeridi gösterir."""
        cur_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        if cur_sig is None or self._disk_sig is None or cur_sig == self._disk_sig:
            return False
        if cur_sig != self._last_notified_disk_sig:
            self._last_notified_disk_sig = cur_sig
            self._show_external_change_banner()
        return True

    def _on_window_focus_in(self, event=None) -> None:
        """Okuyucu penceresine dönüldüğünde harici Word düzenlemesi olup olmadığını kontrol eder."""
        if event is not None and event.widget is not self:
            return
        self.check_external_file_change()

    def reload_document_from_disk(self, _event=None) -> str:
        """Word belgesini diskten yeniden okuyup önbelleği temizler ve okuma konumunu koruyarak çizer."""
        anchor = self._capture_scroll_anchor()
        self._hide_external_change_banner()
        if getattr(self, "_rich_renderer", None) is not None:
            self._rich_renderer.clear_media_cache()
        self._doc = parse_docx_rich_document(
            self.file_path, include_media=True, include_revisions=bool(getattr(self, "_show_revisions", False))
        )
        self.full_text = _collect_rich_plain_text(self._doc)
        self._disk_sig = get_file_disk_signature(self.file_path)
        self._last_notified_disk_sig = self._disk_sig
        self._refresh_meta_bar()
        self._render_document_content(scroll_anchor=anchor)
        if getattr(self, "status_lbl", None) is not None:
            self._base_status_text = (
                f"🔄 Belge diskten yenilendi  •  Yazı boyutu: {self._font_size} pt  •  Yakınlaştırma: %{self._zoom_percent}"
            )
            self.status_lbl.configure(text=self._base_status_text)
        return "break"

    def _build_live_status_widgets(self, footer) -> None:
        """Alt durum çubuğunda canlı okuma yüzdesi, aktif başlık yolu ve seçim istatistik etiketini kurar."""
        self._live_info_lbl = ctk.CTkLabel(
            footer,
            text="📖 %0",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9",
            anchor="e",
        )
        self._live_info_lbl.pack(side="right", padx=(8, 14))

    def _on_doc_yscroll(self, first, last) -> None:
        """Dikey kaydırma çubuğunu günceller ve canlı okuma yüzdesi ile başlık yolunu yeniler."""
        vscroll = getattr(self, "_doc_vscroll", None)
        if vscroll is not None:
            try:
                vscroll.set(first, last)
            except tk.TclError:
                pass
        try:
            self._reading_pct = compute_reading_progress_percent(float(first), float(last))
        except (TypeError, ValueError):
            pass
        if getattr(self, "_ux_debouncer", None) is not None:
            self._ux_debouncer.schedule("docx_live_info", 40, self._refresh_live_reading_info)

    def _on_doc_selection_changed(self, _event=None) -> None:
        """Metin seçimi değiştiğinde seçili kelime ve karakter sayısını hesaplayıp durum çubuğunu günceller."""
        sel_txt = ""
        try:
            sel_txt = self.doc_text.get("sel.first", "sel.last")
        except tk.TclError:
            sel_txt = ""
        if sel_txt:
            w_cnt = len(re.findall(r"\w+", sel_txt))
            c_cnt = len(sel_txt)
            self._selection_stats_text = f"✂️ Seçim: {w_cnt:,} kelime, {c_cnt:,} karakter"
        else:
            self._selection_stats_text = ""
        self._refresh_live_reading_info()

    def _refresh_live_reading_info(self) -> None:
        """Canlı okuma yüzdesini, en üstteki görünür satıra göre aktif başlık yolunu ve seçim bilgisini günceller."""
        if getattr(self, "_live_info_lbl", None) is None:
            return
        try:
            first, last = self.doc_text.yview()
            self._reading_pct = compute_reading_progress_percent(first, last)
        except Exception:
            pass
        breadcrumb = ""
        top_ln = 1
        try:
            top_ln = int(str(self.doc_text.index("@0,0")).split(".")[0])
            h_lines, h_labels = self._resolve_heading_index(self.doc_text)
            if h_lines:
                pos = bisect.bisect_right(h_lines, top_ln) - 1
                if pos >= 0:
                    raw_lbl = str(h_labels[pos] or "").strip()
                    breadcrumb = f"{raw_lbl[:34]}…" if len(raw_lbl) > 36 else raw_lbl
        except Exception:
            breadcrumb = ""
        if hasattr(self, "_sync_toc_scroll_spy"):
            self._sync_toc_scroll_spy(top_ln)
        self._active_breadcrumb = breadcrumb
        parts = []
        if self._selection_stats_text:
            parts.append(self._selection_stats_text)
        if breadcrumb:
            parts.append(f"📍 {breadcrumb}")
        parts.append(f"📖 %{self._reading_pct}")
        self._live_info_lbl.configure(text="   •   ".join(parts))
        if hasattr(self, "_refresh_page_indicator"):
            self._refresh_page_indicator()

    def _attach_docx_toolbar_tooltips(self) -> None:
        """Araç ve alt çubuktaki tüm düğmelere açıklayıcı WidgetTooltip ipuçları bağlar."""
        specs = (
            ("toc_btn", "İçindekiler Paneli", "Sol başlık ve bölüm ağacını açar veya gizler.", "Ctrl + Shift + O"),
            ("reload_btn", "Belgeyi Yenile", "Word dosyasını diskteki güncel haliyle yeniden yükler.", "F5  /  Ctrl + R"),
            ("help_btn", "Klavye Kısayolları", "Word okuyucu kısayol ve fare etkileşimi rehberini açar.", "F1"),
            ("font_combo", "Yazı Boyutu", "Okuma alanı için temel punto boyutunu değiştirir ve kaydeder.", ""),
            ("copy_btn", "Tüm Metni Kopyala", "Belgedeki tüm düz metni panoya kopyalar.", "Ctrl + A, Ctrl + C"),
            ("export_menu_btn", "Dışa Aktar ve Yazdır", "Biçimli kopyala (CF_HTML), HTML/Markdown dışa aktarma ve yazdırma menüsünü açar.", "Ctrl + Shift + C  /  Ctrl + P"),
            ("folder_btn", "Klasörü Aç", "Dosyanın bulunduğu klasörü Windows Gezgini'nde gösterir.", ""),
            ("_inspector_btn", "Belge Özellikleri & Denetçi", "OOXML meta verilerini, SHA-256 özetini, makro/OLE güvenliğini ve font eşleştirmesini açar.", ""),
            ("_version_badge_btn", "Yedek Sürüm Geçmişi", "Bu belgenin yedekleme arşivindeki önceki sürümlerini listeler ve karşılaştırır.", ""),
            ("_rev_toggle_btn", "Revizyonları Göster / Gizle", "Track Changes (eklenen/silinen) inceleme modu ile temiz görünüm arasında geçiş yapar.", ""),
            ("word_open_btn", "Microsoft Word ile Aç", "Belgeyi düzenlemek veya yazdırmak için dış Word uygulamasında açar.", ""),
            ("close_btn", "Pencereyi Kapat", "Salt-okunur Word okuyucu penceresini kapatır.", "Esc  /  Ctrl + W"),
        )
        for attr, title, desc, shortcut in specs:
            widget = getattr(self, attr, None)
            if widget is not None:
                WidgetTooltip(widget, title, description=desc, shortcut=shortcut)

    def show_docx_shortcuts_info(self, _event=None) -> str:
        """F1 kısayolu veya ❓ düğmesiyle tüm Word okuyucu kısayollarını gösteren yardım penceresini açar."""
        existing = getattr(self, "_shortcuts_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return "break"
            except tk.TclError:
                pass
        win = ctk.CTkToplevel(self)
        self._shortcuts_win = win
        win.title("❓ Word Belge Okuyucu — Kısayollar ve İpuçları")
        win.geometry("620x470")
        win.minsize(520, 380)
        win.transient(self)
        win.bind("<Escape>", lambda _e: win.destroy())

        scroll = ctk.CTkScrollableFrame(win, fg_color="#1b2029")
        scroll.pack(fill="both", expand=True, padx=14, pady=(14, 8))
        for sec_title, items in DOCX_SHORTCUTS_SECTIONS:
            ctk.CTkLabel(
                scroll, text=sec_title, font=ctk.CTkFont(size=14, weight="bold"),
                text_color="#90caf9", anchor="w",
            ).pack(fill="x", padx=8, pady=(10, 4))
            for key_txt, desc_txt in items:
                row = ctk.CTkFrame(scroll, fg_color="#232a36", corner_radius=6)
                row.pack(fill="x", padx=8, pady=2)
                ctk.CTkLabel(
                    row, text=key_txt, width=185, font=ctk.CTkFont(family="Consolas", size=12, weight="bold"),
                    text_color="#fde68a", anchor="w",
                ).pack(side="left", padx=(10, 8), pady=5)
                ctk.CTkLabel(
                    row, text=desc_txt, font=ctk.CTkFont(size=12), text_color="#e2e8f0", anchor="w",
                ).pack(side="left", fill="x", expand=True, padx=(0, 8), pady=5)

        ctk.CTkButton(
            win, text="Kapat (ESC)", width=120, height=30, fg_color="#1f538d", command=win.destroy,
        ).pack(pady=(0, 12))
        return "break"
