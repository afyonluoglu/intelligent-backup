"""Word (.docx) sürümleri için yan yana, kelime bazlı, birleşik ve gömülü görsel karşılaştırma Mixin'i."""

import io
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import messagebox
import webbrowser
import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_rich_diff import compute_docx_rich_diff
from ib_core.ib_docx_html_diff import export_docx_diff_html_report
from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_word_com_compare import is_microsoft_word_installed, open_word_com_comparison
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.restore.ib_version_diff_docx_rich import DocxRichDiffRenderer

ASYNC_DOCX_DIFF_THRESHOLD_BYTES = 2 * 1024 * 1024


def _should_use_async_docx_diff(old_path: str, new_path: str) -> bool:
    """Word dosyalarından biri 2 MB sınırını aşıyorsa arka plan fark hesabını etkinleştirir."""
    for path_str in (old_path, new_path):
        if not path_str or not os.path.isfile(path_str):
            continue
        try:
            if os.path.getsize(path_str) > ASYNC_DOCX_DIFF_THRESHOLD_BYTES:
                return True
        except OSError:
            continue
    return False


class VersionDiffDocxMixin:
    """VersionDiffPreviewDialog penceresine yapısal Word (.docx) fark ve görsel karşılaştırma ekleyen Mixin."""

    def _build_docx_diff_view(self):
        """Word (.docx) belgeleri için meta özet, kelime içi vurgulu fark ve görsel sekmesini oluşturur."""
        if not self.cmp["old_exists"] and not self.cmp["new_exists"]:
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text="⚠️ Çevrimdışı Görünüm: Hedef disk takılı olmadığı veya dosyalar diskte bulunamadığı için Word içeriği okunamıyor. Aşağıda veritabanı öznitelik özeti gösterilmektedir.",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
                wraplength=1080,
                justify="left",
            ).pack(anchor="w", padx=14, pady=10)
            self._build_binary_diff_view()
            return

        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        self._docx_diff = None
        self._docx_photo_refs = []
        self._docx_change_marks = []
        self._docx_change_idx = -1
        self._docx_html_btn = None
        self._docx_bw_btn = None
        self._word_cmp_btn = None
        self._legacy_word_cmp_btn = None
        self._docx_mode_var = ctk.StringVar(value="Yan Yana")
        self._docx_only_changed_var = ctk.BooleanVar(value=False)
        self._docx_monochrome_var = ctk.BooleanVar(value=False)
        self._docx_rich_renderer = DocxRichDiffRenderer(self)
        self._docx_loading_frame = None
        self._docx_poll_after_id = None
        self._docx_diff_req_id = getattr(self, "_docx_diff_req_id", 0) + 1
        req_id = self._docx_diff_req_id

        if not getattr(self, "_docx_destroy_bound", False):
            self._docx_destroy_bound = True
            self.bind("<Destroy>", self._cancel_pending_docx_diff, add="+")

        if _should_use_async_docx_diff(old_p, new_p):
            self._render_docx_loading_placeholder(old_p, new_p)
            result_box = {"done": False, "res": None}

            def _worker():
                result_box["res"] = compute_docx_rich_diff(old_p, new_p, include_media=True)
                result_box["done"] = True

            def _poll():
                self._docx_poll_after_id = None
                if req_id != getattr(self, "_docx_diff_req_id", -1):
                    return
                try:
                    if not self.winfo_exists():
                        return
                except tk.TclError:
                    return
                if result_box["done"]:
                    self._finish_docx_diff_build(result_box["res"], req_id)
                else:
                    self._docx_poll_after_id = safe_after(self, 20, _poll)

            threading.Thread(target=_worker, daemon=True).start()
            self._docx_poll_after_id = safe_after(self, 20, _poll)
            return

        diff_res = compute_docx_rich_diff(old_p, new_p, include_media=True)
        self._finish_docx_diff_build(diff_res, req_id)

    def _cancel_pending_docx_diff(self, event=None):
        """Pencere kapatıldığında bekleyen arka plan Word fark hesaplamasını geçersiz kılar."""
        if event is None or getattr(event, "widget", None) is self:
            self._docx_diff_req_id = getattr(self, "_docx_diff_req_id", 0) + 1
            aid = getattr(self, "_docx_poll_after_id", None)
            if aid:
                self._docx_poll_after_id = None
                try:
                    self.after_cancel(aid)
                except (tk.TclError, RuntimeError):
                    pass

    def _render_docx_loading_placeholder(self, old_path: str, new_path: str):
        """Büyük Word belgeleri arka planda çözümlenirken arayüzü kilitlemeyen yükleme göstergesi çizer."""
        frame = ctk.CTkFrame(self.content_area, fg_color="#1d2733", corner_radius=8)
        frame.pack(fill="both", expand=True, padx=14, pady=14)
        self._docx_loading_frame = frame

        sz_notes = []
        for lbl, p_str in (("Eski", old_path), ("Güncel", new_path)):
            if p_str and os.path.isfile(p_str):
                try:
                    sz_notes.append(f"{lbl}: {MTPService.format_file_size(os.path.getsize(p_str))}")
                except OSError:
                    pass
        sub_txt = "   •   ".join(sz_notes) if sz_notes else "Zengin Word belgeleri çözümleniyor"

        ctk.CTkLabel(
            frame,
            text="⏳ Word belgeleri karşılaştırılıyor...",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#90caf9",
        ).pack(pady=(90, 6))
        ctk.CTkLabel(
            frame,
            text=f"{sub_txt}\nRenkler, kutu tabloları ve kelime farkları hazırlanıyor...",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
        ).pack()

    def _finish_docx_diff_build(self, diff_res, req_id: int):
        """Arka plan veya senkron Word fark sonucu hazır olduğunda karşılaştırma arayüzünü kurar."""
        if req_id != getattr(self, "_docx_diff_req_id", -1):
            return
        try:
            if not self.winfo_exists() or not self.content_area.winfo_exists():
                return
        except tk.TclError:
            return

        if getattr(self, "_docx_loading_frame", None) is not None:
            try:
                if self._docx_loading_frame.winfo_exists():
                    self._docx_loading_frame.destroy()
            except tk.TclError:
                pass
            self._docx_loading_frame = None

        self._docx_diff = diff_res
        if self._docx_diff.error:
            warn = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
            warn.pack(fill="x", padx=14, pady=(14, 0))
            ctk.CTkLabel(
                warn,
                text=f"⚠️ Word Belgesi Çözümlenemedi: {self._docx_diff.error}",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffe082",
                wraplength=1080,
                justify="left",
            ).pack(anchor="w", padx=14, pady=10)
            self._build_binary_diff_view()
            return

        top_bar = ctk.CTkFrame(self.content_area, fg_color="transparent")
        top_bar.pack(fill="x", padx=10, pady=(8, 4))

        stat_txt, stat_clr = self._format_docx_header_stats()
        ctk.CTkLabel(
            top_bar,
            text=stat_txt,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=stat_clr,
        ).pack(side="left")

        mode_values = ["Yan Yana", "Birleşik"]
        media_cnt = len(self._docx_diff.media_diffs)
        if media_cnt > 0:
            mode_values.append(f"🖼️ Görseller ({media_cnt})")

        self._docx_mode_seg = ctk.CTkSegmentedButton(
            top_bar,
            values=mode_values,
            command=self._on_docx_mode_switch,
        )
        self._docx_mode_seg.set("Yan Yana")
        self._docx_mode_seg.pack(side="right")

        self.docx_font_combo = ctk.CTkComboBox(
            top_bar,
            values=[str(sz) for sz in range(9, 17)],
            variable=self._font_size_var,
            width=64,
            state="readonly",
            command=self._on_docx_font_size_changed,
        )
        self.docx_font_combo.set(str(self._font_size))
        self.docx_font_combo.pack(side="right", padx=(4, 10))
        ctk.CTkLabel(
            top_bar,
            text="🔤 Yazı:",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
        ).pack(side="right")

        self._docx_bw_btn = ctk.CTkButton(
            top_bar,
            text="S/B Metin",
            width=86,
            height=26,
            fg_color="#37474f",
            hover_color="#455a64",
            text_color="#e2e8f0",
            border_width=1,
            border_color="#64748b",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_docx_bw_toggled,
        )
        self._docx_bw_btn.pack(side="right", padx=(4, 8))

        self._docx_filter_chk = ctk.CTkCheckBox(
            top_bar,
            text="Sadece Değişenler",
            variable=self._docx_only_changed_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            width=145,
            command=self._on_docx_filter_toggled,
        )
        self._docx_filter_chk.pack(side="right", padx=(8, 12))

        self._build_docx_meta_strip()

        self.diff_container = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.diff_container.pack(fill="both", expand=True, padx=10, pady=(2, 10))
        self._render_docx_active_view()

    def _format_docx_header_stats(self):
        """Word karşılaştırma üst çubuğu için okunaklı özet istatistik metni ve rengini döndürür."""
        d = self._docx_diff
        if self.cmp.get("is_new_only") and self.cmp.get("new_exists"):
            return "🆕 Yeni Eklenen Word Belgesi — Güncel İçerik", "#81c784"
        if not self.cmp.get("old_exists"):
            return "⚠️ Eski sürüm diskte yok — yalnızca güncel belge gösteriliyor", "#ffb74d"
        if not self.cmp.get("new_exists"):
            return "⚠️ Güncel dosya diskte yok — yalnızca eski sürüm gösteriliyor", "#ffb74d"
        if d.is_identical_content:
            return "✅ Word İçeriği Birebir Aynı (yalnızca tarih/meta farkı)", "#81c784"

        bits = [
            f"+{d.added_blocks} eklendi",
            f"-{d.deleted_blocks} silindi",
            f"~{d.changed_blocks} değişti",
        ]
        if d.changed_tables:
            bits.append(f"{d.changed_tables} tablo")
        m_chg = d.added_media + d.deleted_media + d.changed_media
        if m_chg:
            bits.append(f"🖼️ {m_chg} görsel farkı")
        if (d.old_doc and d.old_doc.metadata.has_tracked_changes) or (d.new_doc and d.new_doc.metadata.has_tracked_changes):
            bits.append("⚠️ Revizyonlu belge")
        return "📄 Word Farkı: " + "  •  ".join(bits), "#90caf9"

    def _build_docx_meta_strip(self):
        """Yazar, kelime, paragraf, tablo ve medya sayılarıyla HTML/Word dışa aktarma düğmelerini yerleştirir."""
        d = self._docx_diff
        old_m = d.old_doc.metadata if d.old_doc else None
        new_m = d.new_doc.metadata if d.new_doc else None
        ref_m = new_m or old_m

        strip = ctk.CTkFrame(self.content_area, fg_color="#1d2733", corner_radius=6)
        strip.pack(fill="x", padx=10, pady=(0, 4))

        can_word_cmp = (
            is_microsoft_word_installed()
            and bool(self.cmp.get("old_exists"))
            and bool(self.cmp.get("new_exists"))
            and not self.cmp.get("is_new_only")
        )
        if can_word_cmp:
            self._word_cmp_btn = ctk.CTkButton(
                strip,
                text="📝 Word'de Karşılaştır",
                width=155,
                height=26,
                fg_color="#2e7d32",
                hover_color="#388e3c",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._open_docx_in_ms_word,
            )
            self._word_cmp_btn.pack(side="right", padx=(4, 10), pady=4)

        self._docx_html_btn = ctk.CTkButton(
            strip,
            text="🌐 HTML Raporu",
            width=126,
            height=26,
            fg_color="#1565c0",
            hover_color="#1976d2",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._open_docx_html_report,
        )
        self._docx_html_btn.pack(side="right", padx=(4, 6), pady=4)

        info_bits = []
        if ref_m:
            author = ref_m.last_modified_by or ref_m.author
            if author:
                info_bits.append(f"✍️ Yazar/Son Düzenleyen: {author}")
            if old_m and new_m:
                w_sign = "+" if d.word_delta > 0 else ""
                info_bits.append(f"📝 Kelime: {old_m.words:,} → {new_m.words:,} ({w_sign}{d.word_delta:,})")
                info_bits.append(f"¶ Paragraf: {old_m.paragraph_count:,} → {new_m.paragraph_count:,}")
                info_bits.append(f"▦ Tablo: {old_m.table_count} → {new_m.table_count}")
                info_bits.append(f"🖼️ Görsel: {old_m.media_count} → {new_m.media_count}")
            else:
                info_bits.append(f"📝 Kelime: {ref_m.words:,}")
                info_bits.append(f"¶ Paragraf: {ref_m.paragraph_count:,}")
                info_bits.append(f"▦ Tablo: {ref_m.table_count}")
                info_bits.append(f"🖼️ Görsel: {ref_m.media_count}")

        ctk.CTkLabel(
            strip,
            text="   •   ".join(info_bits) if info_bits else "📄 Word Belgesi Özeti",
            font=ctk.CTkFont(size=12),
            text_color="#cfd8dc",
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=12, pady=5)

    def _open_docx_html_report(self):
        """Geçerli Word fark sonucunu çevrimdışı HTML raporu olarak dışa aktarır ve tarayıcıda açar."""
        if not getattr(self, "_docx_diff", None):
            return None
        fname = self.cmp.get("file_name") or os.path.basename(
            self.cmp.get("new_path") or self.cmp.get("old_path") or "word_belgesi.docx"
        )
        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        meta_info = {
            "old_label": self.cmp.get("old_label", "Eski Sürüm"),
            "new_label": self.cmp.get("new_label", "Güncel Sürüm"),
        }
        try:
            html_path = export_docx_diff_html_report(
                self._docx_diff,
                old_path=old_p,
                new_path=new_p,
                file_name=fname,
                meta_info=meta_info,
            )
            webbrowser.open(Path(html_path).resolve().as_uri())
            return html_path
        except Exception as err:
            messagebox.showerror("HTML Rapor Hatası", f"HTML fark raporu oluşturulamadı:\n{err}", parent=self)
            return None

    def _open_docx_in_ms_word(self):
        """Eski ve güncel Word dosyalarını arka planda Microsoft Word Track Changes görünümünde karşılaştırır."""
        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        if not old_p or not new_p or not os.path.isfile(old_p) or not os.path.isfile(new_p):
            messagebox.showwarning(
                "Word Karşılaştırması",
                "Karşılaştırma için hem eski hem güncel dosyanın diskte bulunması gerekir.",
                parent=self,
            )
            return

        fname = self.cmp.get("file_name") or os.path.basename(new_p or old_p)
        active_btns = []
        for btn_attr in ("_word_cmp_btn", "_legacy_word_cmp_btn"):
            btn = getattr(self, btn_attr, None)
            if btn is not None and btn.winfo_exists():
                orig_txt = btn.cget("text")
                active_btns.append((btn, orig_txt))
                btn.configure(state="disabled", text="⏳ Word açılıyor...")

        def _on_done(ok, msg):
            for btn, orig_txt in active_btns:
                try:
                    if btn.winfo_exists():
                        btn.configure(state="normal", text=orig_txt)
                except Exception:
                    pass
            if not ok:
                messagebox.showwarning("Word Karşılaştırması", msg, parent=self)

        def _worker():
            ok, msg = open_word_com_comparison(old_p, new_p, display_name=fname)
            safe_after(self, 0, _on_done, ok, msg)

        threading.Thread(target=_worker, daemon=True).start()

    def _build_legacy_doc_diff_view(self):
        """Eski ikili Word (.doc) biçimi için bilgi banner'ı, isteğe bağlı Word COM butonu ve öznitelik farkı çizer."""
        self._word_cmp_btn = None
        self._legacy_word_cmp_btn = None
        banner = ctk.CTkFrame(self.content_area, fg_color="#3e2723", corner_radius=8)
        banner.pack(fill="x", padx=14, pady=(14, 0))

        row = ctk.CTkFrame(banner, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=10)

        can_word_cmp = (
            is_microsoft_word_installed()
            and bool(self.cmp.get("old_exists"))
            and bool(self.cmp.get("new_exists"))
            and not self.cmp.get("is_new_only")
        )
        if can_word_cmp:
            self._legacy_word_cmp_btn = ctk.CTkButton(
                row,
                text="📝 Microsoft Word'de Karşılaştır (Track Changes)",
                width=290,
                height=30,
                fg_color="#2e7d32",
                hover_color="#388e3c",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._open_docx_in_ms_word,
            )
            self._legacy_word_cmp_btn.pack(side="right", padx=(10, 0))

        extra_note = (
            " Bu bilgisayarda Microsoft Word yüklü olduğu için sağdaki düğmeyle yerel Track Changes karşılaştırması açabilirsiniz."
            if can_word_cmp
            else " Eski .doc içeriğini yan yana görmek için Microsoft Word kurulu olması veya dosyanın .docx olarak kaydedilmesi gerekir."
        )
        ctk.CTkLabel(
            row,
            text=(
                "📄 Eski Word Biçimi (.doc): Bu dosya eski ikili Word 97-2003 biçimindedir; "
                "dahili OOXML metin farkı yalnızca .docx dosyalarını destekler." + extra_note
            ),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#ffe082",
            wraplength=760 if can_word_cmp else 1060,
            justify="left",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        self._build_binary_diff_view()

    def _on_docx_mode_switch(self, choice):
        """Word karşılaştırma sekmeleri (Yan Yana / Birleşik / Görseller) arasında geçiş yapar."""
        self._docx_mode_var.set(choice)
        self._render_docx_active_view()

    def _on_docx_filter_toggled(self):
        """'Sadece Değişenler' filtresi açılıp kapandığında aktif görünümü yeniler."""
        self._render_docx_active_view()

    def _on_docx_bw_toggled(self):
        """'S/B Metin' modunu açıp kapatarak belge metin renklerini siyah-beyaza çevirir."""
        active = not self._docx_monochrome_var.get()
        self._docx_monochrome_var.set(active)
        if getattr(self, "_docx_bw_btn", None) is not None:
            try:
                if self._docx_bw_btn.winfo_exists():
                    if active:
                        self._docx_bw_btn.configure(
                            fg_color="#f8fafc", hover_color="#e2e8f0",
                            text_color="#111827", border_color="#38bdf8",
                        )
                    else:
                        self._docx_bw_btn.configure(
                            fg_color="#37474f", hover_color="#455a64",
                            text_color="#e2e8f0", border_color="#64748b",
                        )
            except tk.TclError:
                pass
        self._render_docx_active_view()

    def _on_docx_font_size_changed(self, choice):
        """Yazı boyutu değiştiğinde tercihi veritabanına kaydeder ve Word diff görünümünü günceller."""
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
        self._render_docx_active_view()

    def _on_docx_zoom_step(self, step: int):
        """Ctrl+Scroll veya Ctrl+/-/0 ile yazı boyutunu güncelleyip ComboBox ve veritabanıyla senkronlar."""
        target = 10 if step == 0 else max(9, min(16, int(self._font_size) + (1 if step > 0 else -1)))
        if target == self._font_size:
            return
        self._font_size_var.set(str(target))
        combo = getattr(self, "docx_font_combo", None)
        if combo is not None:
            try:
                if combo.winfo_exists():
                    combo.set(str(target))
            except tk.TclError:
                pass
        self._on_docx_font_size_changed(str(target))

    def _render_docx_active_view(self):
        """Seçili Word görünüm moduna göre diff container içeriğini yeniden çizer."""
        for w in self.diff_container.winfo_children():
            w.destroy()
        mode = self._docx_mode_var.get()
        bw_btn = getattr(self, "_docx_bw_btn", None)
        if "Görseller" in mode:
            self._docx_filter_chk.configure(state="disabled")
            if bw_btn is not None:
                bw_btn.configure(state="disabled")
            self._render_docx_media_tab()
        elif "Birleşik" in mode:
            self._docx_filter_chk.configure(state="normal")
            if bw_btn is not None:
                bw_btn.configure(state="normal")
            self._render_docx_unified()
        else:
            self._docx_filter_chk.configure(state="normal")
            if bw_btn is not None:
                bw_btn.configure(state="normal")
            self._render_docx_side_by_side()

    def _jump_to_docx_change(self, step):
        """Yan yana Word karşılaştırmasında mark noktaları üzerinden önceki/sonraki değişikliğe atlar."""
        if not self._docx_change_marks or self._left_txt is None or self._right_txt is None:
            return
        if not (self._left_txt.winfo_exists() and self._right_txt.winfo_exists()):
            return
        total = len(self._docx_change_marks)
        if self._docx_change_idx < 0:
            self._docx_change_idx = 0 if step > 0 else total - 1
        else:
            self._docx_change_idx = (self._docx_change_idx + step) % total

        m_left, m_right = self._docx_change_marks[self._docx_change_idx]
        self._left_txt.see(m_left)
        self._right_txt.see(m_right)

    def _render_docx_side_by_side(self):
        """Word belgelerini beyaz kağıt üzerinde gerçek renk, kutu ve kelime farklarıyla yan yana çizer."""
        self._docx_change_marks = []
        self._docx_change_idx = -1

        hdr = ctk.CTkFrame(self.diff_container, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 3))
        old_hdr = ctk.CTkLabel(hdr, text="⏪ Seçili Eski Sürüm", font=ctk.CTkFont(size=12, weight="bold"), text_color="#ffb74d")
        old_hdr.pack(side="left", expand=True)
        self._bind_clickable_header(old_hdr, self.cmp.get("old_path"), "#ffb74d")

        nav_box = ctk.CTkFrame(hdr, fg_color="transparent")
        nav_box.pack(side="left", padx=4)
        self._prev_chg_btn = ctk.CTkButton(
            nav_box, text="⬆️", width=30, height=24, fg_color="#2d3748", hover_color="#4a5568",
            command=lambda: self._jump_to_docx_change(-1),
        )
        self._prev_chg_btn.pack(side="left", padx=(0, 3))
        self._next_chg_btn = ctk.CTkButton(
            nav_box, text="⬇️", width=30, height=24, fg_color="#2d3748", hover_color="#4a5568",
            command=lambda: self._jump_to_docx_change(1),
        )
        self._next_chg_btn.pack(side="left")

        new_hdr = ctk.CTkLabel(hdr, text="🟢 Güncel Sürüm", font=ctk.CTkFont(size=12, weight="bold"), text_color="#81c784")
        new_hdr.pack(side="left", expand=True)
        self._bind_clickable_header(new_hdr, self.cmp.get("new_path"), "#81c784")

        font_sz = max(10, int(self._font_size) + 1)
        _body, left_txt, right_txt = self._docx_rich_renderer.create_side_by_side_widgets(
            self.diff_container,
            font_size=font_sz,
            on_zoom=self._on_docx_zoom_step,
        )
        self._left_txt = left_txt
        self._right_txt = right_txt
        self._unified_txt = None

        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        self._docx_change_marks = self._docx_rich_renderer.render_side_by_side(
            left_txt,
            right_txt,
            self._docx_diff,
            font_size=font_sz,
            only_changed=self._docx_only_changed_var.get(),
            old_path=old_p,
            new_path=new_p,
            monochrome_text=self._docx_monochrome_var.get(),
        )

        has_chg = bool(self._docx_change_marks)
        self._prev_chg_btn.configure(state="normal" if has_chg else "disabled")
        self._next_chg_btn.configure(state="normal" if has_chg else "disabled")

    def _render_docx_unified(self):
        """Word sürüm farklarını beyaz kağıt tek akışlı (Birleşik) görünümde kelime içi vurgularla çizer."""
        font_sz = max(10, int(self._font_size) + 1)
        _body, txt = self._docx_rich_renderer.create_unified_widget(
            self.diff_container,
            font_size=font_sz,
            on_zoom=self._on_docx_zoom_step,
        )
        self._unified_txt = txt
        self._left_txt = None
        self._right_txt = None

        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""
        self._docx_rich_renderer.render_unified(
            txt,
            self._docx_diff,
            font_size=font_sz,
            only_changed=self._docx_only_changed_var.get(),
            old_path=old_p,
            new_path=new_p,
            monochrome_text=self._docx_monochrome_var.get(),
        )

    def _load_docx_thumb_photo(self, docx_path, media_path, max_w=320, max_h=200):
        """Word arşivi içindeki gömülü görseli Pillow ile ölçekleyip PhotoImage nesnesi döndürür."""
        if not docx_path or not media_path or not os.path.isfile(docx_path):
            return None, ""
        raw = read_docx_media_bytes(docx_path, media_path)
        if not raw:
            return None, ""
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img = ImageOps.exif_transpose(img)
                w, h = img.size
                scale = min(max_w / max(1, w), max_h / max(1, h))
                resized = img.resize((max(1, int(w * scale)), max(1, int(h * scale)))) if scale < 1.0 else img.copy()
                if resized.mode not in ("RGB", "RGBA", "L", "1"):
                    resized = resized.convert("RGBA")
                photo = ImageTk.PhotoImage(resized, master=self)
                self._docx_photo_refs.append(photo)
                return photo, f"{w} x {h}"
        except Exception:
            return None, ""

    def _render_docx_media_tab(self):
        """Word belgesindeki eklenen, silinen, değişen ve korunan gömülü görselleri kartlar halinde listeler."""
        scroll = ctk.CTkScrollableFrame(self.diff_container, fg_color="#181b22")
        scroll.pack(fill="both", expand=True)

        items = self._docx_diff.media_diffs
        if not items:
            ctk.CTkLabel(scroll, text="Bu belgelerde gömülü görsel bulunmuyor.", font=ctk.CTkFont(size=13)).pack(pady=30)
            return

        status_styles = {
            "added": ("🟢 EKLENDİ", "#1b3a24", "#a5d6a7"),
            "deleted": ("🔴 SİLİNDİ", "#4a1c1c", "#ef9a9a"),
            "changed": ("🟡 DEĞİŞTİ", "#4a3b10", "#ffe082"),
            "unchanged": ("⚪ DEĞİŞMEDİ", "#262b36", "#b0bec5"),
        }
        old_p = "" if self.cmp.get("is_new_only") else (self.cmp.get("old_path") or "")
        new_p = self.cmp.get("new_path") or ""

        for m_item in items:
            badge_txt, hdr_bg, hdr_fg = status_styles.get(m_item.status, ("ℹ️ GÖRSEL", "#262b36", "#e0e0e0"))
            card = ctk.CTkFrame(scroll, fg_color="#232730", corner_radius=8)
            card.pack(fill="x", padx=8, pady=6)

            hdr = ctk.CTkFrame(card, fg_color=hdr_bg, corner_radius=6)
            hdr.pack(fill="x", padx=10, pady=(8, 6))
            old_sz = MTPService.format_file_size(m_item.old_item.size_bytes) if m_item.old_item else "-"
            new_sz = MTPService.format_file_size(m_item.new_item.size_bytes) if m_item.new_item else "-"
            ctk.CTkLabel(
                hdr,
                text=f"{badge_txt}   •   {m_item.label}   (Eski: {old_sz}  →  Güncel: {new_sz})",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=hdr_fg,
                anchor="w",
            ).pack(fill="x", padx=10, pady=5)

            if m_item.status == "unchanged":
                continue

            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=(0, 10))
            row.grid_columnconfigure(0, weight=1)
            row.grid_columnconfigure(1, weight=1)

            for col_idx, (side_title, docx_src, media_obj) in enumerate((
                ("⏪ Eski Sürüm", old_p, m_item.old_item),
                ("🟢 Güncel Sürüm", new_p, m_item.new_item),
            )):
                box = ctk.CTkFrame(row, fg_color="#1a1d24", corner_radius=6)
                box.grid(row=0, column=col_idx, sticky="nsew", padx=(0, 6) if col_idx == 0 else (6, 0))
                ctk.CTkLabel(box, text=side_title, font=ctk.CTkFont(size=11, weight="bold"), text_color="#b0bec5").pack(pady=(6, 4))
                if media_obj is None:
                    tk.Label(box, bg="#1a1d24", fg="#64748b", text="— Bu sürümde yok —", height=4).pack(pady=10)
                elif not media_obj.is_previewable_image:
                    tk.Label(box, bg="#1a1d24", fg="#b0bec5", text=f"📦 {media_obj.filename} ({media_obj.ext})").pack(pady=10)
                else:
                    photo, dims = self._load_docx_thumb_photo(docx_src, media_obj.media_path)
                    if photo is not None:
                        tk.Label(box, bg="#1a1d24", image=photo).pack(pady=4)
                        ctk.CTkLabel(box, text=f"{dims}", font=ctk.CTkFont(size=11), text_color="#90a4ae").pack(pady=(0, 6))
                    else:
                        tk.Label(box, bg="#1a1d24", fg="#ef9a9a", text="Görsel önizlenemedi").pack(pady=10)
