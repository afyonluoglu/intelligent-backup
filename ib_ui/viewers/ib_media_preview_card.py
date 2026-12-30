"""Hızlı Ön İzleme Bölmesi (PreviewPane) için zengin ses dosyası kartı çizici."""

from typing import Any, Dict, Optional

import customtkinter as ctk

from ib_core.ib_media_metadata import format_duration, read_audio_metadata
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.viewers.ib_media_player_dialog import render_cover_art_image


def render_audio_preview_card(
    parent_frame: Any,
    file_path: str,
    item_data: Dict[str, Any],
    app: Any,
    logical_width: int = 320,
    theme_dict: Optional[dict] = None,
) -> Dict[str, Any]:
    """Ön izleme bölmesine kapak, etiket, teknik bilgi ve oynatma düğmeli ses kartını çizer."""
    theme = theme_dict or get_theme()
    meta = read_audio_metadata(file_path, include_cover=True)
    cover_img = render_cover_art_image(meta, theme_dict=theme, size=108)

    card = ctk.CTkFrame(parent_frame, fg_color=theme["bg_card"], corner_radius=10)
    card.pack(fill="x", padx=2, pady=4)

    cover_lbl = ctk.CTkLabel(card, text="", image=cover_img, width=108, height=108)
    cover_lbl.pack(pady=(12, 6))

    wrap_w = max(160, int(logical_width) - 44)
    ctk.CTkLabel(
        card,
        text=meta.display_title,
        wraplength=wrap_w,
        justify="center",
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color=theme["text_primary"],
    ).pack(fill="x", padx=10, pady=(0, 2))

    if meta.artist:
        ctk.CTkLabel(
            card,
            text=meta.artist,
            wraplength=wrap_w,
            justify="center",
            font=ctk.CTkFont(size=12),
            text_color=theme.get("text_accent", theme["accent_blue"]),
        ).pack(fill="x", padx=10, pady=(0, 2))

    info_rows = [
        ("Albüm:", " • ".join(p for p in (meta.album, meta.year) if p) or "-"),
        ("Süre:", format_duration(meta.duration_sec) if meta.duration_sec > 0 else "-"),
        ("Format:", meta.technical_summary or "-"),
        ("Boyut:", str(item_data.get("size") or "-")),
        ("Tarih:", str(item_data.get("date") or "-")),
    ]
    for lbl, val in info_rows:
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=1)
        ctk.CTkLabel(
            row, text=lbl, width=54, anchor="w",
            font=ctk.CTkFont(size=11), text_color=theme["text_muted"],
        ).pack(side="left")
        ctk.CTkLabel(
            row, text=val, anchor="w", wraplength=max(100, wrap_w - 60),
            font=ctk.CTkFont(size=11), text_color=theme["text_primary"],
        ).pack(side="left", fill="x", expand=True)

    btn_area = ctk.CTkFrame(card, fg_color="transparent")
    btn_area.pack(fill="x", padx=10, pady=(10, 12))

    def _play_bg() -> None:
        if app is not None and hasattr(app, "play_audio_item_from_explorer"):
            app.play_audio_item_from_explorer(dict(item_data, full_path=file_path))

    def _open_player() -> None:
        if app is None:
            return
        if hasattr(app, "play_audio_item_from_explorer"):
            app.play_audio_item_from_explorer(dict(item_data, full_path=file_path))
        if hasattr(app, "open_media_player_dialog"):
            app.open_media_player_dialog()

    ctk.CTkButton(
        btn_area,
        text="▶ Arka Planda Çal",
        height=28,
        corner_radius=8,
        fg_color=theme["accent_blue"],
        hover_color=theme["accent_blue_hover"],
        text_color="#ffffff",
        font=ctk.CTkFont(size=11, weight="bold"),
        command=_play_bg,
    ).pack(fill="x", pady=(0, 5))

    ctk.CTkButton(
        btn_area,
        text="♪ Oynatıcıda Aç",
        height=28,
        corner_radius=8,
        fg_color=theme["btn_muted"],
        hover_color=theme["btn_muted_hover"],
        text_color=theme["text_primary"],
        font=ctk.CTkFont(size=11, weight="bold"),
        command=_open_player,
    ).pack(fill="x")

    return {"cover_ref": cover_img, "metadata": meta, "card": card}
