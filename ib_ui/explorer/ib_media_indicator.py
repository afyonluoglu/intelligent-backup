"""Ana ekran için Pillow çizimli animasyonlu mini ses göstergesi, canlı tooltip ve sağ tık hızlı kontrol menüsü."""

import tkinter as tk
from tkinter import Menu
from typing import Any, Callable, Dict, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw

from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_metadata import format_duration
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import attach_tooltip, safe_after

_PLAYING_FRAMES: Tuple[Tuple[float, float, float], ...] = (
    (0.35, 0.90, 0.50),
    (0.65, 0.55, 0.90),
    (0.90, 0.40, 0.65),
    (0.55, 0.85, 0.35),
    (0.40, 0.65, 0.95),
    (0.75, 0.95, 0.45),
)
_LOADING_FRAMES: Tuple[Tuple[float, float, float], ...] = (
    (0.30, 0.30, 0.30),
    (0.55, 0.70, 0.55),
    (0.40, 0.45, 0.40),
)
_PAUSED_BARS: Tuple[float, float, float] = (0.38, 0.38, 0.38)
_PAUSE_BLINK_ORANGE = "#f97316"
_PAUSE_BLINK_INTERVAL_MS = 500

_ICON_CACHE: Dict[Tuple[str, int, str, int], ctk.CTkImage] = {}


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """Hex renk kodunu (R, G, B, A) demetine dönüştürür."""
    h = str(hex_color or "#38bdf8").lstrip("#")
    if len(h) != 6:
        return (56, 189, 248, alpha)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)
    except ValueError:
        return (56, 189, 248, alpha)


def render_media_indicator_icon(
    state_key: str,
    frame_idx: int = 0,
    accent_hex: str = "#38bdf8",
    size: int = 16,
) -> ctk.CTkImage:
    """Pillow süper-örnekleme ile 3 çubuklu yüksek DPI ses dalgası / ekolayzer ikonu çizer ve önbellekler."""
    norm_state = str(state_key or "playing").lower()
    if norm_state == "playing":
        norm_frame = int(frame_idx) % len(_PLAYING_FRAMES)
        bars = _PLAYING_FRAMES[norm_frame]
        alpha = 255
    elif norm_state == "loading":
        norm_frame = int(frame_idx) % len(_LOADING_FRAMES)
        bars = _LOADING_FRAMES[norm_frame]
        alpha = 210
    else:
        norm_state = "paused"
        norm_frame = 0
        bars = _PAUSED_BARS
        alpha = 185

    cache_key = (norm_state, norm_frame, str(accent_hex), int(size))
    cached = _ICON_CACHE.get(cache_key)
    if cached is not None:
        return cached

    scale = 4
    px = max(12, int(size)) * scale
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    fill_rgba = _hex_to_rgba(accent_hex, alpha=alpha)
    pad_x = px * 0.14
    pad_y = px * 0.14
    usable_w = px - (2 * pad_x)
    usable_h = px - (2 * pad_y)
    gap = usable_w * 0.18
    bar_w = (usable_w - (2 * gap)) / 3.0
    radius = max(2, int(bar_w * 0.45))

    for i, ratio in enumerate(bars):
        x0 = pad_x + i * (bar_w + gap)
        x1 = x0 + bar_w
        bar_h = max(bar_w, usable_h * float(ratio))
        y1 = px - pad_y
        y0 = max(pad_y, y1 - bar_h)
        draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill_rgba)

    resized = img.resize((int(size), int(size)), Image.Resampling.LANCZOS)
    ctk_img = ctk.CTkImage(light_image=resized, dark_image=resized, size=(int(size), int(size)))
    _ICON_CACHE[cache_key] = ctk_img
    return ctk_img


class MediaIndicatorController:
    """'+Sabitle' düğmesinin sağında ve yer imi çubuğu gizliyken üst barda görünen mini ses ikonu yöneticisi."""

    def __init__(
        self,
        app: Any,
        primary_parent: Any,
        fallback_parent: Any,
        on_open_player: Callable[[], Any],
        on_toggle_pause: Callable[[], Any],
        on_prev_track: Callable[[], Any],
        on_next_track: Callable[[], Any],
        on_stop: Callable[[], Any],
    ):
        """Ana ve yedek konumlardaki iki mini düğmeyi, hover ipuçlarını ve olay durumunu oluşturur."""
        self.app = app
        self._primary_parent = primary_parent
        self._fallback_parent = fallback_parent
        self._on_open_player = on_open_player
        self._on_toggle_pause = on_toggle_pause
        self._on_prev_track = on_prev_track
        self._on_next_track = on_next_track
        self._on_stop = on_stop

        self._engine = None
        self._visible = False
        self._bookmarks_visible = True
        self._state = PlaybackState.IDLE
        self._frame_idx = 0
        self._anim_after_id = None
        self._tip_after_id = None
        self._pause_blink_after_id = None
        self._pause_blink_on = False
        self._accent_hex = "#38bdf8"
        self._fg_hex = "#1e293b"
        self._hover_hex = "#2d4a6e"
        self._border_hex = "#38bdf8"
        self._destroyed = False

        init_icon = render_media_indicator_icon("paused", 0, self._accent_hex, size=16)
        btn_opts = dict(
            text="",
            image=init_icon,
            width=28,
            height=24,
            corner_radius=12,
            fg_color=self._fg_hex,
            hover_color=self._hover_hex,
            border_width=1,
            border_color=self._border_hex,
            command=self._on_open_player,
        )
        self.primary_btn = ctk.CTkButton(self._primary_parent, **btn_opts)
        self.fallback_btn = ctk.CTkButton(self._fallback_parent, **btn_opts)
        self._buttons = (self.primary_btn, self.fallback_btn)

        self._tooltips = []
        for btn in self._buttons:
            tip = attach_tooltip(
                btn,
                title="🎵 Ses Oynatıcı",
                description="Sol tık: Oynatıcıyı aç • Orta tık: Duraklat/Devam • Sağ tık: Hızlı kontrol",
                delay_ms=250,
            )
            self._tooltips.append(tip)
            btn.bind("<Button-2>", self._on_middle_click, add="+")
            btn.bind("<Button-3>", self._show_context_menu, add="+")

        self.apply_theme()

    def bind_engine(self, engine: Any) -> None:
        """MediaEngine olaylarını güvenli biçimde ana Tk iş parçacığına bağlar."""
        if self._engine is engine:
            return
        if self._engine is not None:
            try:
                self._engine.remove_listener(self._on_engine_event)
            except Exception:
                pass
        self._engine = engine
        if self._engine is not None:
            self._state = self._engine.get_state()
            self._engine.add_listener(self._on_engine_event)

    def _on_middle_click(self, _event: Any = None) -> str:
        """Mini ikon üzerinde fare orta tuşuna basıldığında oynatmayı duraklatır veya devam ettirir."""
        self._on_toggle_pause()
        return "break"

    def _pending_queue_count(self) -> int:
        """Kuyrukta henüz çalınmamış (bekleyen) şarkı sayısını güvenli biçimde döndürür."""
        if self._engine is None:
            return 0
        fn = getattr(self._engine, "get_unplayed_queue_count", None)
        if callable(fn):
            return int(fn() or 0)
        return len(self._engine.get_queue())

    def _on_engine_event(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Arka plan motor olaylarını ana arayüz iş parçacığına aktarır."""
        if self._destroyed:
            return
        safe_after(self.app, 0, self._handle_engine_event_ui, event_name, dict(payload or {}))

    def _handle_engine_event_ui(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Motor olayına göre ikon animasyonunu, görünürlüğü ve tooltip bilgisini günceller."""
        if self._destroyed:
            return
        if event_name == "state_changed":
            raw = str(payload.get("state") or "idle")
            try:
                self._state = PlaybackState(raw)
            except ValueError:
                self._state = PlaybackState.IDLE
            if self._state in (PlaybackState.PLAYING, PlaybackState.PAUSED, PlaybackState.LOADING):
                self.show()
            elif self._state in (PlaybackState.STOPPED, PlaybackState.IDLE, PlaybackState.ERROR):
                has_queue = self._pending_queue_count() > 0
                player_open = bool(getattr(self.app, "is_media_player_open", lambda: False)())
                if not has_queue and not player_open:
                    self.hide()
                else:
                    self._stop_animation()
                    self._apply_current_frame()
        elif event_name == "track_ended":
            has_queue = self._pending_queue_count() > 0
            player_open = bool(getattr(self.app, "is_media_player_open", lambda: False)())
            if not has_queue and not player_open:
                self.hide()
        elif event_name in ("track_changed", "queue_changed"):
            if self._engine and self._engine.has_active_track():
                self.show()
            self._refresh_tooltip()

    def _icon_state_key(self) -> str:
        """Güncel PlaybackState için ikon çizim durum anahtarını döndürür."""
        if self._state == PlaybackState.PLAYING:
            return "playing"
        if self._state == PlaybackState.LOADING:
            return "loading"
        return "paused"

    def _apply_current_frame(self) -> None:
        """Güncel animasyon karesini her iki mini düğmeye uygular."""
        icon = render_media_indicator_icon(
            self._icon_state_key(),
            frame_idx=self._frame_idx,
            accent_hex=self._accent_hex,
            size=16,
        )
        for btn in self._buttons:
            try:
                if btn.winfo_exists():
                    btn.configure(image=icon)
            except tk.TclError:
                pass

    def _apply_border_color(self, color_hex: str, border_width: int = 1) -> None:
        """Her iki mini düğmenin çerçeve rengini ve kalınlığını güvenli biçimde günceller."""
        for btn in self._buttons:
            try:
                if btn.winfo_exists():
                    btn.configure(border_color=color_hex, border_width=border_width)
            except tk.TclError:
                pass

    def _start_pause_blink(self) -> None:
        """PAUSED durumunda simge çerçevesini mevcut renk ve turuncu arasında 0,5 sn aralıkla değiştirir."""
        self._stop_pause_blink()
        if self._destroyed or not self._visible or self._state != PlaybackState.PAUSED:
            return
        self._pause_blink_on = True
        self._apply_border_color(_PAUSE_BLINK_ORANGE, border_width=2)
        self._pause_blink_after_id = safe_after(self.app, _PAUSE_BLINK_INTERVAL_MS, self._tick_pause_blink)

    def _tick_pause_blink(self) -> None:
        """Turuncu ve normal çerçeve rengi arasında tek bir yanıp sönme adımı yürütür."""
        self._pause_blink_after_id = None
        if self._destroyed or not self._visible or self._state != PlaybackState.PAUSED:
            self._pause_blink_on = False
            self._apply_border_color(self._border_hex, border_width=1)
            return
        self._pause_blink_on = not self._pause_blink_on
        color = _PAUSE_BLINK_ORANGE if self._pause_blink_on else self._border_hex
        self._apply_border_color(color, border_width=2)
        self._pause_blink_after_id = safe_after(self.app, _PAUSE_BLINK_INTERVAL_MS, self._tick_pause_blink)

    def _stop_pause_blink(self) -> None:
        """Duraklatma çerçeve zamanlayıcısını iptal eder ve normal çerçeve rengini geri yükler."""
        tid = getattr(self, "_pause_blink_after_id", None)
        if tid is not None:
            try:
                self.app.after_cancel(tid)
            except (tk.TclError, RuntimeError):
                pass
            self._pause_blink_after_id = None
        self._pause_blink_on = False
        self._apply_border_color(self._border_hex, border_width=1)

    def _start_animation(self) -> None:
        """Playing/loading ekolayzer, PAUSED turuncu çerçeve ve tooltip zamanlayıcılarını başlatır."""
        self._stop_animation()
        if self._destroyed or not self._visible:
            return
        if self._state in (PlaybackState.PLAYING, PlaybackState.LOADING):
            self._anim_after_id = safe_after(self.app, 180, self._tick_animation)
        elif self._state == PlaybackState.PAUSED:
            self._start_pause_blink()
        self._tip_after_id = safe_after(self.app, 500, self._tick_tooltip)

    def _stop_animation(self) -> None:
        """Aktif animasyon, duraklatma çerçevesi ve tooltip zamanlayıcılarını güvenli biçimde durdurur."""
        for attr in ("_anim_after_id", "_tip_after_id"):
            tid = getattr(self, attr, None)
            if tid is not None:
                try:
                    self.app.after_cancel(tid)
                except (tk.TclError, RuntimeError):
                    pass
                setattr(self, attr, None)
        self._stop_pause_blink()

    def _tick_animation(self) -> None:
        """İkon karesini bir adım ilerletir ve sonraki adımı zamanlar."""
        self._anim_after_id = None
        if self._destroyed or not self._visible or self._state not in (PlaybackState.PLAYING, PlaybackState.LOADING):
            return
        self._frame_idx = (self._frame_idx + 1) % len(_PLAYING_FRAMES)
        self._apply_current_frame()
        self._anim_after_id = safe_after(self.app, 180, self._tick_animation)

    def _tick_tooltip(self) -> None:
        """Tooltip içindeki geçen/toplam süre bilgisini düzenli günceller."""
        self._tip_after_id = None
        if self._destroyed or not self._visible:
            return
        self._refresh_tooltip()
        self._tip_after_id = safe_after(self.app, 500, self._tick_tooltip)

    def _refresh_tooltip(self) -> None:
        """Her iki düğmenin tooltip başlığını ve canlı süre açıklamasını günceller."""
        title = "🎵 Ses Oynatıcı"
        desc = "Sol tık: Oynatıcıyı aç • Orta tık: Duraklat/Devam • Sağ tık: Hızlı kontrol"
        if self._engine is not None:
            track = self._engine.get_current_track() or {}
            name = str(track.get("display_name") or "").strip()
            if name:
                short_n = name if len(name) <= 44 else name[:41] + "..."
                title = f"🎵 {short_n}"
            pos_str = format_duration(self._engine.get_position())
            dur_str = format_duration(self._engine.get_duration())
            q_len = self._pending_queue_count()
            q_txt = f" • Kuyruk: {q_len}" if q_len > 0 else ""
            if self._state == PlaybackState.LOADING:
                state_lbl = "Hazırlanıyor..."
            elif self._state == PlaybackState.PAUSED:
                state_lbl = f"Duraklatıldı ({pos_str} / {dur_str})"
            else:
                state_lbl = f"{pos_str} / {dur_str}"
            desc = f"{state_lbl}{q_txt}\nSol tık: Oynatıcıyı aç • Orta tık: Duraklat/Devam • Sağ tık: Hızlı kontrol"
        for tip in self._tooltips:
            tip.title = title
            tip.description = desc

    def show(self) -> None:
        """Mini ikonu görünür yapar, doğru konuma yerleştirir ve animasyonu başlatır."""
        if self._engine is not None:
            self._state = self._engine.get_state()
        self._visible = True
        self.sync_placement(self._bookmarks_visible)
        self._apply_current_frame()
        self._refresh_tooltip()
        self._start_animation()

    def hide(self) -> None:
        """Mini ikonu tamamen gizler ve tüm zamanlayıcıları durdurur."""
        self._visible = False
        self._stop_animation()
        for btn in self._buttons:
            try:
                if btn.winfo_manager():
                    btn.pack_forget()
            except tk.TclError:
                pass

    def is_visible(self) -> bool:
        """Mini ikonun mantıksal olarak görünür durumda olup olmadığını döndürür."""
        return bool(self._visible)

    def sync_placement(self, bookmarks_visible: bool) -> None:
        """Yer imleri çubuğunun görünürlüğüne göre ikonu '+Sabitle' sağına veya üst bar yedek konumuna yerleştirir."""
        self._bookmarks_visible = bool(bookmarks_visible)
        if not self._visible:
            for btn in self._buttons:
                try:
                    if btn.winfo_manager():
                        btn.pack_forget()
                except tk.TclError:
                    pass
            return
        try:
            if self._bookmarks_visible:
                if self.fallback_btn.winfo_manager():
                    self.fallback_btn.pack_forget()
                if not self.primary_btn.winfo_manager():
                    self.primary_btn.pack(side="left", padx=(6, 0), pady=0)
            else:
                if self.primary_btn.winfo_manager():
                    self.primary_btn.pack_forget()
                if not self.fallback_btn.winfo_manager():
                    self.fallback_btn.pack(side="left", padx=(0, 8), pady=8)
        except tk.TclError:
            pass

    def _show_context_menu(self, event) -> None:
        """Mini ikon üzerinde tema uyumlu sağ tık hızlı kontrol menüsünü açar."""
        theme = get_theme()
        menu = Menu(
            self.app,
            tearoff=0,
            background=theme.get("menu_bg", "#40496D"),
            foreground=theme.get("menu_fg", "#ffffff"),
            activebackground=theme.get("menu_active_bg", "#2B6EBB"),
            activeforeground=theme.get("menu_active_fg", "#ffffff"),
            font=("Segoe UI", 12),
        )
        is_paused = (self._state == PlaybackState.PAUSED)
        toggle_lbl = "▶ Devam Et" if is_paused else "❚❚ Duraklat"
        menu.add_command(label="♪ Oynatıcıyı Aç", command=self._on_open_player)
        menu.add_command(label=toggle_lbl, command=self._on_toggle_pause)
        menu.add_command(label="⏮ Önceki Parça", command=self._on_prev_track)
        menu.add_command(label="⏭ Sonraki Parça", command=self._on_next_track)
        menu.add_separator()
        menu.add_command(label="■ Durdur ve Kapat", command=self._on_stop)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def apply_theme(self, theme_key: Optional[str] = None) -> None:
        """Mini ikon ve düğme renklerini belirtilen veya aktif tema paletine göre günceller."""
        theme = get_theme(theme_key)
        is_light = theme.get("appearance_mode") == "light"
        self._accent_hex = theme.get("accent_blue", "#2563eb") if is_light else "#38bdf8"
        self._fg_hex = theme.get("bg_card", "#1e293b")
        self._hover_hex = theme.get("btn_muted_hover", "#2d4a6e")
        self._border_hex = self._accent_hex
        is_paused = (self._state == PlaybackState.PAUSED)
        border_col = _PAUSE_BLINK_ORANGE if (is_paused and self._pause_blink_on) else self._border_hex
        border_w = 2 if is_paused else 1
        for btn in self._buttons:
            try:
                if btn.winfo_exists():
                    btn.configure(
                        fg_color=self._fg_hex,
                        hover_color=self._hover_hex,
                        border_color=border_col,
                        border_width=border_w,
                    )
            except tk.TclError:
                pass
        self._apply_current_frame()

    def destroy(self) -> None:
        """Tüm zamanlayıcıları durdurur ve motor dinleyicisini kaldırır."""
        self._destroyed = True
        self._stop_animation()
        if self._engine is not None:
            try:
                self._engine.remove_listener(self._on_engine_event)
            except Exception:
                pass
            self._engine = None
