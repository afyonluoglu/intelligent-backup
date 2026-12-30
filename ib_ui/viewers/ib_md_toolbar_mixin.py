"""Markdown Görüntüleyici/Editör penceresi için başlık özeti, pencere başlığı, durum çubuğu ve mod düğmeleri Mixin'i."""

import os
import tkinter as tk
from typing import TYPE_CHECKING, Any


class MarkdownToolbarMixin:
    """MarkdownViewerDialog için üst başlık özeti, durum çubuğu ve mod düğmesi güncelleme metotlarını sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    HEADER_INFO_MAX_WIDTH = 260

    def _get_document_display_name(self):
        """Pencere başlığı ve üst bilgi çubuğunda gösterilecek belge adını döndürür."""
        if self.document_title:
            return self.document_title
        if self.file_path:
            return os.path.basename(self.file_path)
        return "Yeni Markdown Belgesi"

    def _update_window_title(self):
        """Belge adı, değişiklik durumu (*) ve kaynak/düzenleme moduna göre pencere başlığını günceller."""
        name = self._get_document_display_name()
        dirty_prefix = "* " if self.is_dirty else ""
        if self.is_protected_context:
            ctx_lbl = "MTP Korumalı" if self.source_context == "mtp_temp" else "Yedek Sürümü — Salt-Okunur"
            self.title(f"📘 {dirty_prefix}{name} — Markdown Editör ({ctx_lbl})")
        elif self.source_context == "database":
            mode_lbl = "Veritabanı — Düzenleme" if not self.read_only else "Veritabanı — Önizleme"
            self.title(f"📘 {dirty_prefix}{name} — Markdown ({mode_lbl})")
        elif self.read_only:
            self.title(f"📘 {dirty_prefix}{name} — Markdown Görüntüleyici")
        else:
            self.title(f"📘 {dirty_prefix}{name} — Markdown Editör")

    def _format_header_info(self):
        """Üst araç çubuğundaki belge adı, satır sayısı ve boyut özetini oluşturur."""
        name = self._get_document_display_name()
        short_name = name if len(name) <= 24 else f"{name[:21]}..."
        size_str = self.item_data.get("size", "")
        return f"{short_name}  ({self.line_count:,} satır" + (f", {size_str})" if size_str else ")")

    def _fit_header_info_text(self, text, max_px=None):
        """Başlık özet metnini belirtilen piksel genişliğine sığacak şekilde gerekirse '...' ile kısaltır."""
        limit = (self.HEADER_INFO_MAX_WIDTH - 4) if max_px is None else max_px
        font_obj = getattr(self, "_header_info_font", None)
        if not text or font_obj is None:
            return text
        try:
            if font_obj.measure(text) <= limit:
                return text
            ellipsis = "..."
            trimmed = text
            while len(trimmed) > 3 and font_obj.measure(trimmed + ellipsis) > limit:
                trimmed = trimmed[:-1]
            return trimmed.rstrip() + ellipsis
        except tk.TclError:
            return text

    def _set_status_notice(self, message):
        """Durum çubuğunda kısa süreli işlem bildirim metni gösterir."""
        self._status_notice = message or ""
        self._update_header_and_status()

    def _update_header_and_status(self):
        """Üst bilgi etiketini ve alt durum çubuğunu güncel kelime, satır, imleç ve kaynak bilgisiyle yeniler."""
        if hasattr(self, "header_info_lbl"):
            summary_info = self._format_header_info()
            self.header_info_lbl.configure(text=self._fit_header_info_text(summary_info))
            if hasattr(self, "_header_info_tooltip"):
                size_str = self.item_data.get("size", "")
                self._header_info_tooltip.description = (
                    f"{self._get_document_display_name()}  ({self.line_count:,} satır"
                    + (f", {size_str})" if size_str else ")")
                )
        if not hasattr(self, "status_lbl"):
            return
        if self.file_path:
            src_desc = self.file_path
        elif self.source_context == "database":
            src_desc = f"Veritabanı: {self._get_document_display_name()}"
        else:
            src_desc = "Yeni belge (henüz kaydedilmedi)"
        mode_tag = "✏️ Düzenleme" if not self.read_only else ("🧾 Ham Kaynak" if self.raw_mode else "📘 Biçimli MD")
        cursor_part = ""
        if not self.read_only and hasattr(self, "doc_text"):
            try:
                ln, col = self.doc_text.index("insert").split(".")
                cursor_part = f"  |  Satır {ln}, Sütun {int(col) + 1}"
            except tk.TclError:
                pass
        notice_part = f"  |  {self._status_notice}" if self._status_notice else ""
        self.status_lbl.configure(
            text=f"{mode_tag}  |  Kelime: {self.word_count:,}  |  Satır: {self.line_count:,}{cursor_part}  |  {src_desc}{notice_part}"
        )

    def _update_save_button_ui(self):
        """Kaydet düğmesinin görünürlüğünü ve metnini düzenleme/değişiklik durumuna göre günceller."""
        if not hasattr(self, "save_btn"):
            return
        if self.is_protected_context or (self.read_only and not self.is_dirty):
            self.save_btn.pack_forget()
            return
        if not self.save_btn.winfo_ismapped():
            self.save_btn.pack(side="left", padx=(0, 4), pady=6, after=self.edit_mode_btn)
        base_lbl = "DB Kaydet" if (self.source_context == "database" and not self.file_path) else "Kaydet"
        if self.is_dirty:
            self.save_btn.configure(text=f"{base_lbl} *", width=106, fg_color="#1f538d", hover_color="#2a67ad")
        else:
            self.save_btn.configure(text=base_lbl, width=96, fg_color="#37474f", hover_color="#455a64")
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None and hasattr(self, "_is_md_toolbar_item_visible"):
            mgr.toolbar_binder.apply_to_window(self, self._is_md_toolbar_item_visible)

    def _refresh_mode_ui(self):
        """Mod düğmeleri, biçimlendirme çubuğu, dosya düğmesi ve pencere başlığını aktif duruma göre yeniler."""
        self._update_window_title()
        self._update_save_button_ui()
        if hasattr(self, "edit_mode_btn"):
            if self.is_protected_context:
                self.edit_mode_btn.configure(
                    text="Farklı Kaydet & Düzenle", width=168, fg_color="#5d4037", hover_color="#795548"
                )
            elif self.read_only:
                self.edit_mode_btn.configure(
                    text="Düzenle", width=108, fg_color="#455a64", hover_color="#546e7a"
                )
            else:
                self.edit_mode_btn.configure(
                    text="Önizleme", width=114, fg_color="#2e7d32", hover_color="#1b5e20"
                )
        if hasattr(self, "mode_btn"):
            if not self.read_only:
                self.mode_btn.pack_forget()
            else:
                if not self.mode_btn.winfo_ismapped():
                    self.mode_btn.pack(side="left", padx=3, after=self.split_btn)
                self.mode_btn.configure(
                    text="Biçimli MD" if self.raw_mode else "Ham Kaynak",
                    fg_color="#1f538d" if self.raw_mode else "#37474f",
                )
        if hasattr(self, "split_btn"):
            self.split_btn.configure(fg_color="#1f538d" if getattr(self, "split_preview_visible", False) else "#37474f")
        if hasattr(self, "format_bar"):
            if not self.read_only:
                if not self.format_bar.winfo_ismapped():
                    self.format_bar.pack(fill="x", padx=10, pady=(0, 4), before=self.body_frame)
            elif self.format_bar.winfo_ismapped():
                self.format_bar.pack_forget()
        if hasattr(self, "export_btn"):
            is_db_only = self.source_context == "database" and not self.file_path
            self.export_btn.configure(
                text="Dosyaya Kaydet" if is_db_only else "Farklı Kaydet",
                width=120 if is_db_only else 114,
            )
        if hasattr(self, "folder_btn"):
            if self.file_path and not self.folder_btn.winfo_ismapped():
                self.folder_btn.pack(side="right", padx=2, before=self.export_btn)
            elif not self.file_path and self.folder_btn.winfo_ismapped():
                self.folder_btn.pack_forget()
        if hasattr(self, "_build_md_menubar"):
            self._build_md_menubar()
        mgr = getattr(self, "menu_manager", None)
        if mgr is not None and hasattr(self, "_is_md_toolbar_item_visible"):
            mgr.toolbar_binder.apply_to_window(self, self._is_md_toolbar_item_visible)
        self._update_header_and_status()
