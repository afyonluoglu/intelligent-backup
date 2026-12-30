"""Detaylı Ses Oynatıcı (Media Player) penceresi: zengin kapak kartı, kontroller ve arka plana alma."""

import io
import os
import tkinter as tk
from tkinter import font as tkfont
from typing import Any, Dict, Optional

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageOps

from ib_core.ib_logger import get_logger
from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_engine import MediaEngine
from ib_core.ib_media_metadata import AudioMetadata, get_default_cover_spec
from ib_core.ib_media_playlist import MediaPlaylistManager
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import attach_tooltip, configure_modal_dialog, safe_after
from ib_ui.viewers.ib_media_controls_mixin import MediaControlsMixin
from ib_ui.viewers.ib_media_extras_mixin import MediaExtrasMixin
from ib_ui.viewers.ib_media_playlist_mixin import MediaPlaylistMixin
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

_logger = get_logger("ib_media_player")


def _hex_to_rgb(hex_color: str, fallback=(31, 83, 141)) -> tuple:
    """Hex renk kodunu (R, G, B) demetine çevirir."""
    h = str(hex_color or "").lstrip("#")
    if len(h) != 6:
        return fallback
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return fallback


def _apply_rounded_mask(img: Image.Image, radius: int) -> Image.Image:
    """Verilen RGBA görüntüye yumuşak kenarlı yuvarlatılmış köşe maskesi uygular."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out = img.copy()
    out.putalpha(mask)
    return out


def render_cover_art_image(
    metadata: Optional[AudioMetadata],
    theme_dict: Optional[dict] = None,
    size: int = 124,
) -> ctk.CTkImage:
    """Gömülü albüm kapağını veya tema uyumlu özel tasarım plak/nota görselini yuvarlatılmış CTkImage olarak üretir."""
    px = max(64, int(size))
    hi = px * 2
    radius = max(12, int(hi * 0.12))

    if metadata is not None and metadata.has_cover_art:
        try:
            raw_img = Image.open(io.BytesIO(metadata.cover_art_bytes)).convert("RGBA")
            fitted = ImageOps.fit(raw_img, (hi, hi), method=Image.Resampling.LANCZOS)
            rounded = _apply_rounded_mask(fitted, radius=radius)
            final = rounded.resize((px, px), Image.Resampling.LANCZOS)
            return ctk.CTkImage(light_image=final, dark_image=final, size=(px, px))
        except Exception:
            pass

    theme = theme_dict or get_theme()
    dummy_meta = metadata or AudioMetadata(file_path="", file_name="Ses Dosyası", ext=".mp3")
    spec = get_default_cover_spec(dummy_meta, theme_dict=theme)
    accent_rgb = _hex_to_rgb(spec.get("accent_color", "#1f538d"))
    dark_bg = (max(12, accent_rgb[0] // 3), max(14, accent_rgb[1] // 3), max(20, accent_rgb[2] // 3), 255)
    canvas = Image.new("RGBA", (hi, hi), dark_bg)
    draw = ImageDraw.Draw(canvas)

    # Plak halkaları ve orta vurgu dairesi
    cx = cy = hi // 2
    for ring_ratio, alpha in ((0.40, 80), (0.31, 60), (0.22, 95)):
        r = int(hi * ring_ratio)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*accent_rgb, alpha), width=3)

    inner_r = int(hi * 0.16)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=(*accent_rgb, 235))

    # Merkezde 3 çubuklu zarif ses dalgası simgesi
    bar_w = max(6, int(inner_r * 0.24))
    gap = max(5, int(inner_r * 0.20))
    heights = (0.48, 0.90, 0.62)
    total_w = 3 * bar_w + 2 * gap
    start_x = cx - total_w // 2
    for idx, h_ratio in enumerate(heights):
        bh = int(inner_r * h_ratio)
        bx0 = start_x + idx * (bar_w + gap)
        by0 = cy - bh // 2
        draw.rounded_rectangle([bx0, by0, bx0 + bar_w, by0 + bh], radius=bar_w // 2, fill=(255, 255, 255, 240))

    # İnce çerçeve + yuvarlatılmış maske
    draw.rounded_rectangle([1, 1, hi - 2, hi - 2], radius=radius, outline=(*accent_rgb, 140), width=3)
    rounded = _apply_rounded_mask(canvas, radius=radius)
    final = rounded.resize((px, px), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=final, dark_image=final, size=(px, px))


def _truncate_text(text: str, max_chars: int = 42) -> str:
    """Uzun başlık/etiket metnini üç noktayla zarif biçimde kısaltır."""
    clean = str(text or "").strip()
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3] + "..."


def _format_title_artist_line(meta: Optional[AudioMetadata], raw_title: str, has_track: bool) -> str:
    """Oynatıcı kartının ikinci satırı için 'Başlık – Sanatçı' metnini oluşturur."""
    if not has_track:
        return "—"
    meta_title = meta.title.strip() if (meta and meta.title) else ""
    base_name = os.path.splitext(str(raw_title or "").strip())[0]
    title_part = meta_title or base_name or str(raw_title or "Ses Dosyası").strip()
    artist_part = (meta.artist.strip() if (meta and meta.artist) else "") or "Bilinmeyen Sanatçı"
    return f"{title_part} – {artist_part}"


def _elide_text_to_width(
    text: str,
    max_px: int,
    font_spec: Any = None,
    fallback_max_chars: int = 44,
) -> str:
    """Metni verilen piksel genişliğine sığdırır; taşarsa sonuna '…' ekler."""
    clean = str(text or "").strip()
    if not clean:
        return ""
    ellipsis = "\u2026"
    if max_px > 20 and font_spec is not None:
        try:
            f_obj = tkfont.Font(font=font_spec)
            if f_obj.measure(clean) <= max_px:
                return clean
            lo, hi = 1, len(clean)
            best = ellipsis
            while lo <= hi:
                mid = (lo + hi) // 2
                cand = clean[:mid].rstrip() + ellipsis
                if f_obj.measure(cand) <= max_px:
                    best = cand
                    lo = mid + 1
                else:
                    hi = mid - 1
            return best
        except Exception:
            pass
    if len(clean) <= fallback_max_chars:
        return clean
    return clean[: max(1, fallback_max_chars - 1)].rstrip() + ellipsis


class MediaPlayerDialog(ctk.CTkToplevel, MediaControlsMixin, MediaPlaylistMixin, MediaExtrasMixin):
    """Tekil (singleton) ses oynatıcı penceresi: kapak kartı, ileri araçlar, çalma listesi ve kuyruk."""

    def __init__(self, app: Any, engine: MediaEngine, stop_on_close: bool = False):
        """Ses oynatıcı penceresini oluşturur ve motora + çalma listesine canlı bağlar."""
        super().__init__(app)
        self.app = app
        self.engine = engine
        self.playlist = (
            app.get_media_playlist()
            if hasattr(app, "get_media_playlist")
            else MediaPlaylistManager()
        )
        if hasattr(self.engine, "set_queue_shuffle_provider"):
            self.engine.set_queue_shuffle_provider(self.playlist.is_shuffle)
        prefs = app.get_media_prefs().load_prefs() if hasattr(app, "get_media_prefs") else {}
        self._stop_on_close = bool(stop_on_close or prefs.get("stop_on_close", False))
        self._poll_after_id = None
        self._destroyed = False
        self._cover_ref = None
        self._current_metadata: Optional[AudioMetadata] = None

        self._init_controls_state()
        self._init_playlist_state()
        self._init_extras_state()
        self.title("♪ Ses Oynatıcı — Intelligent Backup")
        self._saved_win_w: int = int(prefs.get("win_w", 560) or 560)
        self._saved_win_h: Optional[int] = prefs.get("win_h")
        self._saved_win_h_expanded: Optional[int] = prefs.get("win_h_expanded")
        self._saved_drawer_open: bool = bool(prefs.get("drawer_open", False))
        configure_modal_dialog(
            self, parent=app, width=self._saved_win_w, height=int(self._saved_win_h or 415),
            min_width=480, min_height=380, modal=False,
        )
        self.protocol("WM_DELETE_WINDOW", self.on_close_requested)

        self._build_ui()
        self._fit_window_height_to_content()
        if prefs.get("always_on_top"):
            self.toggle_always_on_top(force=True)
        if prefs.get("compact_mode"):
            self.toggle_compact_mode(force=True)
        elif self._saved_drawer_open:
            self.toggle_playlist_drawer(force_open=True)
        self._restore_saved_window_pos(prefs)
        _logger.info(
            "Oynatıcı açılış boyutu: saved=(w=%s, h=%s, exp=%s, drawer=%s) -> applied_base=%s, applied_exp=%s, open_drawer=%s",
            self._saved_win_w,
            self._saved_win_h,
            self._saved_win_h_expanded,
            self._saved_drawer_open,
            getattr(self, "_pl_base_height", None),
            getattr(self, "_pl_expanded_height", None),
            getattr(self, "_drawer_open", False),
        )
        self._bind_media_shortcuts()
        self._bind_playlist_shortcuts()
        self._bind_extras_shortcuts()
        self.engine.add_listener(self._on_engine_event)
        self.playlist.add_listener(self._on_playlist_event)

        self.apply_theme()
        self._refresh_track_card()
        self._on_extras_track_changed()
        self._sync_transport_and_volume_ui()
        self._schedule_poll()
        focus_child_dialog(self)

    def _build_ui(self) -> None:
        """Üst çubuk, kapak/etiket kartı, kontroller ve gelecek faz yuvalarını kurar."""
        self._root_frame = ctk.CTkFrame(self, corner_radius=0)
        self._root_frame.pack(fill="both", expand=True)

        # Üst çubuk
        self._header_bar = ctk.CTkFrame(self._root_frame, corner_radius=8, height=38)
        self._header_bar.pack(fill="x", padx=12, pady=(10, 6))
        self._header_bar.pack_propagate(False)

        self._lbl_header = ctk.CTkLabel(
            self._header_bar, text="♪ Ses Oynatıcı", font=ctk.CTkFont(size=13, weight="bold")
        )
        self._lbl_header.pack(side="left", padx=(12, 8))

        self._lbl_state_badge = ctk.CTkLabel(
            self._header_bar,
            text="● Hazır",
            font=ctk.CTkFont(size=11, weight="bold"),
            corner_radius=10,
            padx=8,
            pady=2,
        )
        self._lbl_state_badge.pack(side="left", padx=4)

        self._btn_background = ctk.CTkButton(
            self._header_bar,
            text="↓ Arka Plana Al",
            width=112,
            height=26,
            corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.send_to_background,
        )
        self._btn_background.pack(side="right", padx=(6, 8), pady=6)
        attach_tooltip(
            self._btn_background,
            title="Arka Plana Al",
            description="Pencereyi kapatır, müzik arka planda çalmaya devam eder.",
            shortcut="Esc",
        )

        self._header_extra_slot = ctk.CTkFrame(self._header_bar, fg_color="transparent")
        self._header_extra_slot.pack(side="right", padx=2)
        self._build_header_extras(self._header_extra_slot)

        # Zengin kapak & etiket kartı
        self._meta_card = ctk.CTkFrame(self._root_frame, corner_radius=10)
        self._meta_card.pack(fill="x", padx=12, pady=(2, 4))

        self._cover_label = ctk.CTkLabel(self._meta_card, text="", width=124, height=124)
        self._cover_label.pack(side="left", padx=12, pady=12)

        info_col = ctk.CTkFrame(self._meta_card, fg_color="transparent")
        info_col.pack(side="left", fill="both", expand=True, padx=(2, 12), pady=12)
        self._info_col = info_col
        self._full_artist_line = "—"
        self._last_info_col_w = 0

        self._lbl_title = ctk.CTkLabel(
            info_col, text="Ses Dosyası Seçilmedi", font=ctk.CTkFont(size=16, weight="bold"), anchor="w"
        )
        self._lbl_title.pack(fill="x", pady=(4, 2))
        self._title_tooltip = attach_tooltip(self._lbl_title, title="Parça Bilgisi", description="")

        self._lbl_artist = ctk.CTkLabel(
            info_col, text="—", font=ctk.CTkFont(size=13), anchor="w"
        )
        self._lbl_artist.pack(fill="x", pady=1)
        self._artist_tooltip = attach_tooltip(self._lbl_artist, title="Parça – Sanatçı", description="")
        self._info_col.bind("<Configure>", self._on_info_col_configure, add="+")

        self._lbl_album = ctk.CTkLabel(
            info_col, text="", font=ctk.CTkFont(size=12), anchor="w"
        )
        self._lbl_album.pack(fill="x", pady=1)

        badge_row = ctk.CTkFrame(info_col, fg_color="transparent")
        badge_row.pack(fill="x", pady=(10, 0))

        self._lbl_tech_badge = ctk.CTkLabel(
            badge_row,
            text="",
            font=ctk.CTkFont(size=11, weight="bold"),
            corner_radius=8,
            padx=8,
            pady=2,
        )
        self._lbl_tech_badge.pack(side="left", padx=(0, 6))

        self._lbl_queue_badge = ctk.CTkLabel(
            badge_row,
            text="",
            font=ctk.CTkFont(size=11, weight="bold"),
            corner_radius=8,
            padx=8,
            pady=2,
            cursor="hand2",
        )
        self._lbl_queue_badge.bind("<Button-1>", lambda _e: self.open_queue_tab())

        # Faz 4 & Faz 5 yuvaları
        self._extras_slot = ctk.CTkFrame(self._root_frame, fg_color="transparent")
        self._playlist_slot = ctk.CTkFrame(self._root_frame, fg_color="transparent")
        self._build_visualizer_and_ab_strip(self._extras_slot)
        self._build_extras_tools_panel(self._extras_slot)

        # Kontroller
        self._controls_card = ctk.CTkFrame(self._root_frame, corner_radius=10)
        self._controls_card.pack(fill="x", padx=12, pady=(4, 10))
        self._compact_title_lbl = ctk.CTkLabel(
            self._controls_card, text="", font=ctk.CTkFont(size=12, weight="bold"), anchor="w"
        )
        self._build_seek_section(self._controls_card)
        self._build_ab_indicator_bar(self._controls_card)
        self._build_transport_section(self._controls_card)
        self._build_volume_section(self._controls_card)
        self._mode_bar = self._build_playlist_mode_bar(self._controls_card)
        self._build_playlist_drawer(self._playlist_slot)

    def _refresh_track_card(self) -> None:
        """Aktif parçanın kapak görselini, etiketlerini ve teknik rozetlerini günceller."""
        track = self.engine.get_current_track() or {}
        meta: Optional[AudioMetadata] = track.get("metadata")
        self._current_metadata = meta
        raw_title = str(track.get("display_name") or (meta.display_title if meta else "Ses Dosyası"))
        file_path = str(track.get("file_path") or "")

        self._cover_ref = render_cover_art_image(meta, theme_dict=get_theme(), size=124)
        try:
            self._cover_label.configure(image=self._cover_ref)
            self._lbl_title.configure(text=_truncate_text(raw_title, 40))
            self._title_tooltip.title = raw_title
            self._title_tooltip.description = file_path or "MTP / Geçici Ses Kaynağı"

            self._full_artist_line = _format_title_artist_line(meta, raw_title, bool(track))
            self._artist_tooltip.title = self._full_artist_line
            self._artist_tooltip.description = file_path or "MTP / Geçici Ses Kaynağı"
            self._apply_artist_line_elision()

            alb_parts = []
            if meta and meta.album:
                alb_parts.append(meta.album)
            if meta and meta.year:
                alb_parts.append(meta.year)
            self._lbl_album.configure(text=_truncate_text(" • ".join(alb_parts), 48))

            tech = meta.technical_summary if meta else os.path.splitext(file_path)[1].lstrip(".").upper()
            self._lbl_tech_badge.configure(text=tech or "AUDIO")
        except tk.TclError:
            pass
        self._refresh_state_and_queue_badges()

    def _on_info_col_configure(self, event: Any = None) -> None:
        """Bilgi sütunu genişliği değiştiğinde 2. satırın '…' kısaltmasını yeniden hesaplar."""
        if self._destroyed:
            return
        try:
            w = int(getattr(event, "width", 0) or self._info_col.winfo_width() or 0)
        except Exception:
            return
        if w > 40 and abs(w - int(getattr(self, "_last_info_col_w", 0) or 0)) >= 4:
            self._last_info_col_w = w
            self._apply_artist_line_elision()

    def _apply_artist_line_elision(self) -> None:
        """'Başlık – Sanatçı' satırını sütun piksel genişliğine göre sığdırıp gerekirse '…' ekler."""
        full_txt = str(getattr(self, "_full_artist_line", "—") or "—")
        try:
            col_w = int(self._info_col.winfo_width() or 0)
        except Exception:
            col_w = 0
        font_spec = None
        try:
            inner_lbl = getattr(self._lbl_artist, "_label", None)
            if inner_lbl is not None:
                font_spec = inner_lbl.cget("font")
        except Exception:
            font_spec = None
        avail_px = (col_w - 12) if col_w > 40 else 0
        elided = _elide_text_to_width(full_txt, avail_px, font_spec=font_spec, fallback_max_chars=44)
        try:
            self._lbl_artist.configure(text=elided)
        except tk.TclError:
            pass
        if col_w <= 40 and not self._destroyed:
            safe_after(self, 80, self._apply_artist_line_elision)

    def _get_dpi_scale(self) -> float:
        """CustomTkinter aktif pencere DPI ölçeğini güvenli biçimde döndürür."""
        try:
            getter = getattr(self, "_get_window_scaling", None)
            val = float(getter()) if callable(getter) else 1.0
            return val if val > 0.1 else 1.0
        except Exception:
            return 1.0

    def _is_window_mapped(self) -> bool:
        """Pencerenin ekrana yerleşmiş (mapped) olup olmadığını güvenli biçimde döndürür."""
        fn = getattr(self, "winfo_ismapped", None)
        if not callable(fn):
            return True
        try:
            return bool(fn())
        except Exception:
            return True

    def _get_logical_width(self, default: int = 560) -> int:
        """Fiziksel pencere genişliğini DPI ölçeğine bölerek mantıksal piksel cinsinden döndürür."""
        if self._is_window_mapped():
            try:
                raw_w = int(self.winfo_width() or 0)
                if raw_w > 100:
                    return max(480, int(round(raw_w / self._get_dpi_scale())))
            except Exception:
                pass
        saved_w = getattr(self, "_saved_win_w", None)
        if isinstance(saved_w, int) and saved_w >= 480:
            return saved_w
        return int(default)

    def _get_logical_height(self, default: int = 415) -> int:
        """Fiziksel pencere yüksekliğini DPI ölçeğine bölerek mantıksal piksel cinsinden döndürür."""
        if self._is_window_mapped():
            try:
                raw_h = int(self.winfo_height() or 0)
                if raw_h > 100:
                    return max(210, int(round(raw_h / self._get_dpi_scale())))
            except Exception:
                pass
        return int(default)

    def _refresh_dialog_height(self) -> None:
        """Kompakt, araçlar veya çekmece geçişlerinde pencere yüksekliğini DPI-güvenli yeniler."""
        try:
            self.update_idletasks()
            scale = self._get_dpi_scale()
            cur_logical_w = self._get_logical_width(default=560)
            req_h = max(210 if self._compact_mode else 380, int(round(self._root_frame.winfo_reqheight() / scale)) + 4)
            if not self._compact_mode and getattr(self, "_drawer_open", False):
                req_h = max(req_h, self._pl_expanded_height)
            self.minsize(480, 210 if self._compact_mode else min(req_h, self._pl_base_height))
            self.geometry(f"{cur_logical_w}x{req_h}")
        except tk.TclError:
            pass

    def _fit_window_height_to_content(self) -> None:
        """İçerik asgari yüksekliğini hesaplayıp varsa kayıtlı genişlik ve yüksekliği uygular."""
        try:
            self.update_idletasks()
            scale = self._get_dpi_scale()
            req_logical_h = max(380, int(round(self._root_frame.winfo_reqheight() / scale)) + 4)
            try:
                scr_h = int(self.winfo_screenheight() or 900)
            except Exception:
                scr_h = 900
            max_h = max(460, scr_h - 48)
            saved_h = getattr(self, "_saved_win_h", None)
            saved_exp_h = getattr(self, "_saved_win_h_expanded", None)
            base_h = min(max_h, max(req_logical_h, int(saved_h))) if isinstance(saved_h, int) else req_logical_h
            exp_h = min(max_h, max(base_h + 120, int(saved_exp_h))) if isinstance(saved_exp_h, int) else (base_h + 225)
            self._pl_base_height = base_h
            self._pl_expanded_height = exp_h
            saved_w = getattr(self, "_saved_win_w", None)
            cur_logical_w = max(480, int(saved_w)) if isinstance(saved_w, int) else self._get_logical_width(default=560)
            self.minsize(480, req_logical_h)
            self.geometry(f"{cur_logical_w}x{base_h}")
            _logger.info(
                "Oynatıcı boyut hesabı: scale=%.2f, scr_h=%d, max_h=%d, req_h=%d, saved=(w=%s, h=%s, exp=%s) -> geom=%dx%d, exp=%d",
                scale,
                scr_h,
                max_h,
                req_logical_h,
                saved_w,
                saved_h,
                saved_exp_h,
                cur_logical_w,
                base_h,
                exp_h,
            )
        except tk.TclError:
            pass

    def _refresh_state_and_queue_badges(self) -> None:
        """Durum rozetini ve kuyruk sayacı rozetini günceller."""
        state = self.engine.get_state()
        state_map = {
            PlaybackState.PLAYING: ("● Çalınıyor", "#1b3a24", "#86efac"),
            PlaybackState.PAUSED: ("❚❚ Duraklatıldı", "#4a3b10", "#fde68a"),
            PlaybackState.LOADING: ("… Hazırlanıyor", "#17385c", "#93c5fd"),
            PlaybackState.ERROR: ("! Hata", "#4a1c1c", "#fca5a5"),
            PlaybackState.STOPPED: ("■ Durduruldu", "#373737", "#cbd5e1"),
            PlaybackState.IDLE: ("● Hazır", "#373737", "#cbd5e1"),
        }
        lbl, bg, fg = state_map.get(state, ("● Hazır", "#373737", "#cbd5e1"))
        try:
            self._lbl_state_badge.configure(text=lbl, fg_color=bg, text_color=fg)
            unplayed_fn = getattr(self.engine, "get_unplayed_queue_count", None)
            q_len = int(unplayed_fn()) if callable(unplayed_fn) else len(self.engine.get_queue())
            if q_len > 0:
                self._lbl_queue_badge.configure(text=f"Sırada: {q_len} parça")
                if not self._lbl_queue_badge.winfo_manager():
                    self._lbl_queue_badge.pack(side="left")
            else:
                if self._lbl_queue_badge.winfo_manager():
                    self._lbl_queue_badge.pack_forget()
        except tk.TclError:
            pass

    def _on_engine_event(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Arka plan motor olaylarını ana arayüz iş parçacığına iletir."""
        if self._destroyed:
            return
        safe_after(self, 0, self._handle_engine_event_ui, event_name, dict(payload or {}))

    def _on_playlist_event(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Çalma listesi ve Repeat/Shuffle değişikliklerini ana iş parçacığına iletir."""
        if self._destroyed:
            return
        safe_after(self, 0, self._handle_playlist_event_ui, event_name, dict(payload or {}))

    def _handle_playlist_event_ui(self, event_name: str, _payload: Dict[str, Any]) -> None:
        """Mod düğmelerini arayüzde yeniler."""
        if self._destroyed:
            return
        if event_name == "mode_changed":
            self._refresh_playlist_mode_buttons()

    def _handle_engine_event_ui(self, event_name: str, _payload: Dict[str, Any]) -> None:
        """Motor olayına göre oynatıcı arayüzünü günceller."""
        if self._destroyed:
            return
        if event_name == "track_changed":
            self._refresh_track_card()
            self._on_extras_track_changed()
            self._sync_transport_and_volume_ui()
            self._refresh_queue_list_ui()
        elif event_name in ("state_changed", "queue_changed", "track_ended"):
            self._refresh_state_and_queue_badges()
            self._sync_transport_and_volume_ui()
            if self.engine.get_state() == PlaybackState.PLAYING:
                self._start_visualizer()
            else:
                self._stop_visualizer()
                self._draw_visualizer_frame()
            self._refresh_queue_list_ui()
            if event_name == "track_ended":
                self._update_sleep_label("")
                if hasattr(self, "_sleep_var") and self._sleep_var.get() == "Parça Bitince":
                    self._sleep_var.set("Uyku: Kapalı")
        elif event_name in ("volume_changed", "mute_changed"):
            self._sync_volume_ui()
            self._draw_visualizer_frame()
        elif event_name == "ab_loop_changed":
            self._refresh_ab_ui()

    def _schedule_poll(self) -> None:
        """Süre ve seek çubuğu için 200 ms yenileme zamanlayıcısını kurar."""
        if self._destroyed:
            return
        self._poll_after_id = safe_after(self, 200, self._poll_ui_tick)

    def _poll_ui_tick(self) -> None:
        """Periyodik olarak seek çubuğu ve süre bilgisini yeniler."""
        self._poll_after_id = None
        if self._destroyed:
            return
        if self.engine.get_state() == PlaybackState.PLAYING:
            self._sync_transport_and_volume_ui()
        self._schedule_poll()

    def set_stop_on_close(self, flag: bool) -> None:
        """Pencere X ile kapatıldığında müziğin durdurulup durdurulmayacağını ayarlar."""
        self._stop_on_close = bool(flag)

    def send_to_background(self) -> None:
        """Müziği kesmeden pencereyi kapatır; aktif parça veya bekleyen kuyruk varsa mini ikon kalır."""
        self._cleanup_and_destroy()
        indicator = getattr(self.app, "_media_indicator", None)
        unplayed_fn = getattr(self.engine, "get_unplayed_queue_count", None)
        has_pending = (int(unplayed_fn()) > 0) if callable(unplayed_fn) else bool(self.engine.get_queue())
        if indicator is not None and not self.engine.has_active_track() and not has_pending:
            indicator.hide()

    def on_close_requested(self) -> None:
        """Pencere X tuşuna basıldığında stop_on_close tercihine göre durdurur veya arka plana alır."""
        if self._stop_on_close:
            self._cleanup_and_destroy()
            if hasattr(self.app, "stop_media_playback"):
                self.app.stop_media_playback()
            else:
                self.engine.stop(clear_queue=True)
            return
        self.send_to_background()

    def _restore_saved_window_pos(self, prefs: dict) -> None:
        """Kayıtlı pencere konumunu ekran sınırları içinde güvenle uygular."""
        wx, wy = prefs.get("win_x"), prefs.get("win_y")
        if wx is None or wy is None:
            return
        try:
            scr_w = max(800, int(self.winfo_screenwidth()))
            scr_h = max(600, int(self.winfo_screenheight()))
            x = max(10, min(int(wx), scr_w - 240))
            y = max(10, min(int(wy), scr_h - 160))
            self.geometry(f"+{x}+{y}")
        except tk.TclError:
            pass

    def _save_dialog_prefs(self) -> None:
        """Pencere konumu, genişliği, yüksekliği, çekmece, pin, kompakt ve X-durdur tercihlerini kaydeder."""
        if not hasattr(self.app, "get_media_prefs"):
            return
        try:
            cur_w = self._get_logical_width(default=getattr(self, "_saved_win_w", 560))
            is_compact = bool(getattr(self, "_compact_mode", False))
            is_drawer = bool(getattr(self, "_drawer_open", False))
            if is_compact:
                win_h = getattr(self, "_saved_win_h", None)
                win_h_exp = getattr(self, "_saved_win_h_expanded", None)
            elif is_drawer:
                win_h_exp = self._get_logical_height(default=int(getattr(self, "_pl_expanded_height", 640)))
                win_h = int(getattr(self, "_pl_base_height", 415))
            else:
                win_h = self._get_logical_height(default=int(getattr(self, "_pl_base_height", 415)))
                win_h_exp = getattr(self, "_saved_win_h_expanded", None)
            self.app.get_media_prefs().save_prefs({
                "always_on_top": bool(getattr(self, "_always_on_top", False)),
                "compact_mode": is_compact,
                "stop_on_close": bool(getattr(self, "_stop_on_close", False)),
                "drawer_open": is_drawer,
                "win_w": cur_w,
                "win_h": win_h,
                "win_h_expanded": win_h_exp,
                "win_x": int(self.winfo_x()),
                "win_y": int(self.winfo_y()),
            })
            _logger.info(
                "Oynatıcı kapanış boyutu: scale=%.2f, raw=(%s,%s), drawer=%s, compact=%s -> saved=(w=%s, h=%s, exp=%s)",
                self._get_dpi_scale(),
                self.winfo_width(),
                self.winfo_height(),
                is_drawer,
                is_compact,
                cur_w,
                win_h,
                win_h_exp,
            )
        except Exception:
            pass
        if hasattr(self.app, "save_current_media_state"):
            try:
                self.app.save_current_media_state()
            except Exception:
                pass

    def _cleanup_and_destroy(self) -> None:
        """Dinleyici ve zamanlayıcıları temizleyip tercihleri kaydederek pencereyi kapatır."""
        if self._destroyed:
            return
        self._save_dialog_prefs()
        self._destroyed = True
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except (tk.TclError, RuntimeError):
                pass
            self._poll_after_id = None
        try:
            self.engine.remove_listener(self._on_engine_event)
        except Exception:
            pass
        try:
            self.playlist.remove_listener(self._on_playlist_event)
        except Exception:
            pass
        self._stop_extras_timers()
        if getattr(self.app, "_media_player_dialog", None) is self:
            self.app._media_player_dialog = None
            self.app._media_player_is_open = False
        try:
            self.destroy()
        except tk.TclError:
            pass

    def apply_theme(self, theme_key: Optional[str] = None) -> None:
        """Aktif 6 temadan birini tüm kart, düğme, etiket ve kapak görseline canlı uygular."""
        theme = get_theme(theme_key)
        bg = theme["bg_primary"]
        surface = theme["bg_surface"]
        card = theme["bg_card"]
        text_main = theme["text_primary"]
        text_muted = theme["text_muted"]
        accent = theme["accent_blue"]
        accent_hover = theme["accent_blue_hover"]
        muted_btn = theme["btn_muted"]
        muted_hover = theme["btn_muted_hover"]
        danger = theme["accent_danger"]
        danger_hover = theme["accent_danger_hover"]

        try:
            self.configure(fg_color=bg)
            self._root_frame.configure(fg_color=bg)
            self._header_bar.configure(fg_color=surface)
            self._meta_card.configure(fg_color=surface)
            self._controls_card.configure(fg_color=surface)
            self._lbl_header.configure(text_color=text_main)
            self._lbl_title.configure(text_color=text_main)
            self._lbl_artist.configure(text_color=theme.get("text_accent", accent))
            self._lbl_album.configure(text_color=text_muted)
            self._lbl_elapsed.configure(text_color=text_muted)
            self._lbl_total.configure(text_color=text_muted)
            self._lbl_vol_pct.configure(text_color=text_muted)
            self._lbl_tech_badge.configure(fg_color=card, text_color=text_muted)
            self._lbl_queue_badge.configure(fg_color=theme.get("card_blue_bg", accent), text_color=theme.get("text_accent", text_main))
            self._btn_background.configure(fg_color=muted_btn, hover_color=muted_hover, text_color=text_main)
            self._btn_play_pause.configure(fg_color=accent, hover_color=accent_hover, text_color="#ffffff")
            self._btn_stop.configure(fg_color=danger, hover_color=danger_hover, text_color="#ffffff")
            for btn in (self._btn_prev, self._btn_rew, self._btn_fwd, self._btn_next, self._btn_mute):
                btn.configure(fg_color=muted_btn, hover_color=muted_hover, text_color=text_main)
            self._seek_slider.configure(progress_color=accent, button_color=accent, button_hover_color=accent_hover)
            self._vol_slider.configure(progress_color=accent, button_color=accent, button_hover_color=accent_hover)
        except tk.TclError:
            pass
        self._cover_ref = render_cover_art_image(self._current_metadata, theme_dict=theme, size=124)
        try:
            self._cover_label.configure(image=self._cover_ref)
        except tk.TclError:
            pass
        self.apply_playlist_theme(theme)
        self.apply_extras_theme(theme)
