"""Ses dosyası teknik bilgi kartı (I kısayolu) ve ana gezginde 'Klasörde Göster' yardımcısı."""

from datetime import datetime
import os
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple

import customtkinter as ctk

from ib_core.ib_format_utils import format_file_size
from ib_core.ib_media_metadata import AudioMetadata, format_duration
from ib_core.ib_safety_utils import reveal_in_explorer
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import configure_modal_dialog


def build_media_info_rows(track_dict: Optional[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """Verilen aktif parça sözlüğünden bilgi kartı (etiket, değer) satırlarını üretir."""
    info = track_dict or {}
    meta: Optional[AudioMetadata] = info.get("metadata")
    file_path = str(info.get("file_path") or (meta.file_path if meta else "")).strip()
    file_name = (
        meta.file_name if meta and meta.file_name
        else (os.path.basename(file_path) if file_path else str(info.get("display_name") or "-"))
    )
    codec = (meta.codec_label if meta and meta.codec_label else os.path.splitext(file_name)[1].lstrip(".").upper()) or "-"
    title = meta.title if meta and meta.title else str(info.get("display_name") or "-")
    artist = meta.artist if meta and meta.artist else "-"
    album_parts = [p for p in (meta.album if meta else "", meta.year if meta else "") if p]
    album_str = " • ".join(album_parts) if album_parts else "-"
    dur_str = format_duration(meta.duration_sec) if meta and meta.duration_sec > 0 else "-"
    br_str = f"{meta.bitrate_kbps} kbps" if meta and meta.bitrate_kbps > 0 else "-"
    if meta and meta.sample_rate_hz > 0:
        sr_str = f"{meta.sample_rate_hz / 1000.0:.1f} kHz".replace(".0 kHz", " kHz")
    else:
        sr_str = "-"
    if meta and meta.channels > 0:
        ch_str = "Mono (1)" if meta.channels == 1 else ("Stereo (2)" if meta.channels == 2 else f"{meta.channels} Kanal")
    else:
        ch_str = "-"

    size_bytes = int(meta.file_size or 0) if meta else 0
    mtime_str = "-"
    if file_path and os.path.isfile(file_path):
        try:
            if size_bytes <= 0:
                size_bytes = os.path.getsize(file_path)
            mtime_str = datetime.fromtimestamp(os.path.getmtime(file_path)).strftime("%d.%m.%Y %H:%M")
        except OSError:
            pass
    size_str = format_file_size(size_bytes) if size_bytes > 0 else "-"

    return [
        ("Dosya Adı", file_name),
        ("Konum", file_path or "MTP / Geçici Ses Kaynağı"),
        ("Format", codec),
        ("Başlık", title),
        ("Sanatçı", artist),
        ("Albüm / Yıl", album_str),
        ("Süre", dur_str),
        ("Bit Hızı", br_str),
        ("Örnekleme", sr_str),
        ("Kanal", ch_str),
        ("Boyut", size_str),
        ("Tarih", mtime_str),
    ]


def reveal_audio_file_in_explorer(app: Any, file_path: str) -> bool:
    """Ses dosyasını ana uygulama gezgininde seçer; mümkün değilse Windows Gezgini'nde gösterir."""
    norm = os.path.normpath(str(file_path or "").strip())
    if not norm or not os.path.isfile(norm):
        return False
    try:
        from ib_ui.search.ib_src_feed_bridge import navigate_main_to_local_path
        if app is not None and navigate_main_to_local_path(app, norm):
            try:
                app.lift()
                app.focus_force()
            except Exception:
                pass
            return True
    except Exception:
        pass
    try:
        return bool(reveal_in_explorer(norm))
    except Exception:
        return False


class MediaInfoDialog(ctk.CTkToplevel):
    """Aktif ses dosyasının etiket ve teknik ayrıntılarını gösteren bilgi kartı penceresi."""

    def __init__(self, parent: Any, app: Any, track_dict: Optional[Dict[str, Any]]):
        """Bilgi kartı penceresini oluşturur ve satırları tema uyumlu olarak doldurur."""
        super().__init__(parent)
        self._app = app
        self._file_path = str((track_dict or {}).get("file_path") or "")
        theme = get_theme()

        self.title("♪ Medya Bilgisi")
        configure_modal_dialog(self, parent=parent, width=500, height=400, min_width=420, min_height=340, modal=False)
        self.configure(fg_color=theme["bg_primary"])
        self.bind("<Escape>", lambda _e: self.destroy())

        card = ctk.CTkFrame(self, fg_color=theme["bg_surface"], corner_radius=10)
        card.pack(fill="both", expand=True, padx=12, pady=(12, 8))

        rows = build_media_info_rows(track_dict)
        for label, val in rows:
            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(
                row, text=f"{label}:", width=98, anchor="w",
                font=ctk.CTkFont(size=12, weight="bold"), text_color=theme["text_muted"],
            ).pack(side="left")
            ctk.CTkLabel(
                row, text=val, anchor="w", justify="left", wraplength=340,
                font=ctk.CTkFont(size=12), text_color=theme["text_primary"],
            ).pack(side="left", fill="x", expand=True)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=(0, 12))

        can_reveal = bool(self._file_path and os.path.isfile(self._file_path))
        self._btn_reveal = ctk.CTkButton(
            btn_row,
            text="Klasörde Göster",
            width=136,
            height=30,
            corner_radius=8,
            fg_color=theme["accent_blue"],
            hover_color=theme["accent_blue_hover"],
            text_color="#ffffff",
            state="normal" if can_reveal else "disabled",
            command=lambda: reveal_audio_file_in_explorer(self._app, self._file_path),
        )
        self._btn_reveal.pack(side="left")

        ctk.CTkButton(
            btn_row,
            text="Kapat",
            width=90,
            height=30,
            corner_radius=8,
            fg_color=theme["btn_muted"],
            hover_color=theme["btn_muted_hover"],
            text_color=theme["text_primary"],
            command=self.destroy,
        ).pack(side="right")

        try:
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass
