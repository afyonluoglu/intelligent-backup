"""MediaPlayerDialog için seek çubuğu, ulaşım düğmeleri, ses/fare tekerleği ve klavye kısayolları Mixin'i."""

import tkinter as tk
from typing import Any

import customtkinter as ctk

from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_metadata import format_duration
from ib_ui.explorer.ib_window_utils import attach_tooltip


def _volume_glyph(volume: int, muted: bool) -> str:
    """Ses seviyesi ve sessiz durumuna göre dinamik hoparlör ikonunu döndürür."""
    if muted or int(volume or 0) <= 0:
        return "🔇"
    if int(volume) <= 50:
        return "🔉"
    return "🔊"


def _format_right_time_label(pos_sec: float, dur_sec: float, show_remaining: bool) -> str:
    """Sağ süre etiketini toplam süre (MM:SS) veya kalan süre (-MM:SS) biçiminde döndürür."""
    total = max(0.0, float(dur_sec or 0.0))
    if show_remaining and total > 0:
        rem = max(0.0, total - max(0.0, float(pos_sec or 0.0)))
        return f"-{format_duration(rem)}"
    return format_duration(total)


def _is_typing_widget(widget: Any) -> bool:
    """Odak bir metin giriş alanındaysa True döndürür (harf/Space kısayollarını engellemek için)."""
    if widget is None:
        return False
    return isinstance(widget, (tk.Entry, tk.Text, ctk.CTkEntry, ctk.CTkTextbox))


def _is_scrollable_widget(widget: Any) -> bool:
    """Fare tekerleği kaydırma alanında mı kontrolü yapar."""
    if widget is None:
        return False
    return isinstance(widget, (tk.Listbox, tk.Text, ctk.CTkTextbox))


class MediaControlsMixin:
    """Ses oynatıcı penceresinin seek çubuğu, transport, ses/fare tekerleği ve klavye kısayollarını yönetir."""

    def _init_controls_state(self) -> None:
        """Kontrol durum bayraklarını ilklendirir."""
        self._is_seeking = False
        self._seek_preview_sec = 0.0
        self._show_remaining_time = False

    def _build_seek_section(self, parent: Any) -> ctk.CTkFrame:
        """Hassas sürüklenebilir/tıklanabilir zaman çubuğu ve süre etiketlerini oluşturur."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=16, pady=(6, 4))

        time_row = ctk.CTkFrame(frame, fg_color="transparent")
        time_row.pack(fill="x", pady=(0, 2))

        self._lbl_elapsed = ctk.CTkLabel(
            time_row,
            text="00:00",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#90a4ae",
            width=58,
            anchor="w",
        )
        self._lbl_elapsed.pack(side="left")

        self._lbl_total = ctk.CTkLabel(
            time_row,
            text="00:00",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#90a4ae",
            width=64,
            anchor="e",
            cursor="hand2",
        )
        self._lbl_total.pack(side="right")
        self._lbl_total.bind("<Button-1>", lambda _e: self._toggle_remaining_time_mode())
        attach_tooltip(
            self._lbl_total,
            title="Toplam / Kalan Süre",
            description="Toplam süre ile kalan süre (-MM:SS) arasında geçiş yapmak için tıklayın.",
        )

        self._seek_slider = ctk.CTkSlider(
            frame,
            from_=0.0,
            to=1000.0,
            number_of_steps=1000,
            height=16,
            command=self._on_seek_slider_move,
        )
        self._seek_slider.set(0.0)
        self._seek_slider.pack(fill="x")
        self._seek_slider.bind("<ButtonPress-1>", self._on_seek_press, add="+")
        self._seek_slider.bind("<ButtonRelease-1>", self._on_seek_release, add="+")
        return frame

    def _slider_ratio_from_event(self, event: Any) -> float:
        """Tıklanan X konumunu 0.0-1.0 oranına çevirir."""
        try:
            w = max(1, int(self._seek_slider.winfo_width()))
            return max(0.0, min(1.0, float(event.x) / float(w)))
        except Exception:
            return max(0.0, min(1.0, float(self._seek_slider.get()) / 1000.0))

    def _on_seek_press(self, event: Any) -> None:
        """Seek çubuğuna basıldığında sürükleme önizleme modunu başlatır."""
        self._is_seeking = True
        dur = self.engine.get_duration()
        ratio = self._slider_ratio_from_event(event)
        self._seek_preview_sec = ratio * dur if dur > 0 else 0.0
        self._seek_slider.set(ratio * 1000.0)
        self._update_time_labels(self._seek_preview_sec, dur)

    def _on_seek_slider_move(self, value: float) -> None:
        """Sürükleme sırasında motoru boğmadan yalnızca süre etiketlerini günceller."""
        if not self._is_seeking:
            return
        dur = self.engine.get_duration()
        ratio = max(0.0, min(1.0, float(value) / 1000.0))
        self._seek_preview_sec = ratio * dur if dur > 0 else 0.0
        self._update_time_labels(self._seek_preview_sec, dur)

    def _on_seek_release(self, _event: Any = None) -> None:
        """Sürükleme bırakıldığında hesaplanan saniyeye tek seferde atlar."""
        if not self._is_seeking:
            return
        target = self._seek_preview_sec
        self._is_seeking = False
        if self.engine.get_duration() > 0:
            self.engine.seek(target)

    def _toggle_remaining_time_mode(self) -> None:
        """Sağ süre etiketinde toplam ve kalan süre gösterimi arasında geçiş yapar."""
        self._show_remaining_time = not self._show_remaining_time
        pos = self._seek_preview_sec if self._is_seeking else self.engine.get_position()
        self._update_time_labels(pos, self.engine.get_duration())

    def _update_time_labels(self, pos_sec: float, dur_sec: float) -> None:
        """Geçen ve sağ süre etiketlerini güvenli biçimde günceller."""
        try:
            self._lbl_elapsed.configure(text=format_duration(pos_sec))
            self._lbl_total.configure(
                text=_format_right_time_label(pos_sec, dur_sec, self._show_remaining_time)
            )
        except tk.TclError:
            pass

    def _build_transport_section(self, parent: Any) -> ctk.CTkFrame:
        """Önceki, -5 sn, Oynat/Duraklat, Durdur, +5 sn ve Sonraki düğmelerini oluşturur."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=16, pady=(6, 6))

        inner = ctk.CTkFrame(frame, fg_color="transparent")
        inner.pack(anchor="center")

        self._btn_prev = ctk.CTkButton(
            inner, text="⏮", width=40, height=34, corner_radius=17,
            font=ctk.CTkFont(size=15), command=self._on_prev_clicked,
        )
        self._btn_prev.pack(side="left", padx=4)
        attach_tooltip(self._btn_prev, "Önceki Parça", "Parçayı başa sarar veya önceki parçaya geçer.")

        self._btn_rew = ctk.CTkButton(
            inner, text="« -5s", width=62, height=34, corner_radius=17,
            font=ctk.CTkFont(size=12, weight="bold"), command=lambda: self._seek_relative(-5.0),
        )
        self._btn_rew.pack(side="left", padx=4)
        attach_tooltip(self._btn_rew, "5 Saniye Geri", shortcut="Sol Ok (Ctrl+Sol: -30s)")

        self._btn_play_pause = ctk.CTkButton(
            inner, text="▶", width=60, height=44, corner_radius=22,
            font=ctk.CTkFont(size=18, weight="bold"), command=self._on_toggle_play_pause,
        )
        self._btn_play_pause.pack(side="left", padx=8)
        attach_tooltip(self._btn_play_pause, "Oynat / Duraklat", shortcut="Space")

        self._btn_stop = ctk.CTkButton(
            inner, text="■", width=40, height=34, corner_radius=17,
            font=ctk.CTkFont(size=15), command=self._on_stop_clicked,
        )
        self._btn_stop.pack(side="left", padx=4)
        attach_tooltip(self._btn_stop, "Durdur", "Oynatmayı ve kuyruğu tamamen durdurur.", shortcut="S")

        self._btn_fwd = ctk.CTkButton(
            inner, text="+5s »", width=62, height=34, corner_radius=17,
            font=ctk.CTkFont(size=12, weight="bold"), command=lambda: self._seek_relative(5.0),
        )
        self._btn_fwd.pack(side="left", padx=4)
        attach_tooltip(self._btn_fwd, "5 Saniye İleri", shortcut="Sağ Ok (Ctrl+Sağ: +30s)")

        self._btn_next = ctk.CTkButton(
            inner, text="⏭", width=40, height=34, corner_radius=17,
            font=ctk.CTkFont(size=15), command=self._on_next_clicked,
        )
        self._btn_next.pack(side="left", padx=4)
        attach_tooltip(self._btn_next, "Sonraki Parça", "Sıradaki kuyruk parçasına geçer.")
        return frame

    def _build_volume_section(self, parent: Any) -> ctk.CTkFrame:
        """Sessize al düğmesi, ses kaydırıcısı ve yüzde etiketini oluşturur."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", padx=16, pady=(2, 10))

        vol_row = ctk.CTkFrame(frame, fg_color="transparent")
        vol_row.pack(anchor="center")

        self._btn_mute = ctk.CTkButton(
            vol_row, text="🔊", width=36, height=28, corner_radius=8,
            font=ctk.CTkFont(size=14), command=self._on_toggle_mute,
        )
        self._btn_mute.pack(side="left", padx=(0, 8))
        attach_tooltip(self._btn_mute, "Sessize Al / Aç", shortcut="M")

        self._vol_slider = ctk.CTkSlider(
            vol_row, from_=0, to=100, number_of_steps=100, width=180, height=16,
            command=self._on_volume_slider_changed,
        )
        self._vol_slider.set(self.engine.get_volume())
        self._vol_slider.pack(side="left", padx=(0, 8))

        self._lbl_vol_pct = ctk.CTkLabel(
            vol_row, text=f"%{self.engine.get_volume()}", width=44, anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#90a4ae",
        )
        self._lbl_vol_pct.pack(side="left")
        return frame

    def _on_toggle_play_pause(self) -> None:
        """Oynat ve duraklat arasında geçiş yapar."""
        self.engine.toggle_play_pause()
        self._sync_transport_and_volume_ui()

    def _on_stop_clicked(self) -> None:
        """Oynatmayı ve kuyruğu durdurur."""
        if hasattr(self.app, "stop_media_playback"):
            self.app.stop_media_playback()
        else:
            self.engine.stop(clear_queue=True)
        self._sync_transport_and_volume_ui()

    def _on_prev_clicked(self) -> None:
        """Önceki parça veya başa sarma işlemini tetikler."""
        if hasattr(self.app, "skip_to_prev_audio"):
            self.app.skip_to_prev_audio()
        else:
            self.engine.seek(0.0)

    def _on_next_clicked(self) -> None:
        """Sıradaki kuyruk parçasına geçer."""
        if hasattr(self.app, "skip_to_next_queued_audio"):
            self.app.skip_to_next_queued_audio()

    def _seek_relative(self, delta_sec: float) -> None:
        """Güncel konumdan göreli olarak ileri/geri atlar."""
        self.engine.seek_relative(delta_sec)
        self._sync_transport_and_volume_ui()

    def _on_toggle_mute(self) -> None:
        """Sessize alma durumunu değiştirir."""
        self.engine.toggle_mute()
        self._sync_transport_and_volume_ui()

    def _on_volume_slider_changed(self, value: float) -> None:
        """Ses kaydırıcısı değiştiğinde motor ses seviyesini günceller."""
        vol = int(round(float(value)))
        self.engine.set_volume(vol)
        self._sync_volume_ui()

    def _adjust_volume(self, delta: int) -> None:
        """Ses seviyesini göreli olarak ±delta kadar değiştirir."""
        self.engine.set_volume(self.engine.get_volume() + int(delta))
        self._sync_volume_ui()

    def _on_mouse_wheel(self, event: Any) -> Any:
        """Fare tekerleği ile pencere üzerinde ±%5 ses ayarı yapar."""
        if _is_scrollable_widget(getattr(event, "widget", None)):
            return None
        delta = getattr(event, "delta", 0)
        if delta > 0:
            self._adjust_volume(5)
        elif delta < 0:
            self._adjust_volume(-5)
        return "break"

    def _bind_media_shortcuts(self) -> None:
        """Oynatıcı penceresinin klavye ve fare tekerleği kısayollarını bağlar."""
        self.bind("<space>", self._shortcut_play_pause)
        self.bind("<s>", self._shortcut_stop)
        self.bind("<S>", self._shortcut_stop)
        self.bind("<m>", self._shortcut_mute)
        self.bind("<M>", self._shortcut_mute)
        self.bind("<Left>", lambda e: self._shortcut_seek(e, -5.0))
        self.bind("<Right>", lambda e: self._shortcut_seek(e, 5.0))
        self.bind("<Control-Left>", lambda e: self._shortcut_seek(e, -30.0))
        self.bind("<Control-Right>", lambda e: self._shortcut_seek(e, 30.0))
        self.bind("<Up>", lambda e: self._shortcut_volume(e, 5))
        self.bind("<Down>", lambda e: self._shortcut_volume(e, -5))
        self.bind("<Escape>", lambda _e: (self.send_to_background(), "break")[1])
        self.bind("<MouseWheel>", self._on_mouse_wheel)

    def _shortcut_play_pause(self, event: Any) -> Any:
        """Space kısayoluyla oynat/duraklat geçişini yapar (metin girişi dışında)."""
        if _is_typing_widget(getattr(event, "widget", None)):
            return None
        self._on_toggle_play_pause()
        return "break"

    def _shortcut_stop(self, event: Any) -> Any:
        """S kısayoluyla oynatmayı durdurur (metin girişi dışında)."""
        if _is_typing_widget(getattr(event, "widget", None)):
            return None
        self._on_stop_clicked()
        return "break"

    def _shortcut_mute(self, event: Any) -> Any:
        """M kısayoluyla sessize alma durumunu değiştirir (metin girişi dışında)."""
        if _is_typing_widget(getattr(event, "widget", None)):
            return None
        self._on_toggle_mute()
        return "break"

    def _shortcut_seek(self, event: Any, delta_sec: float) -> Any:
        """Ok kısayollarıyla belirtilen saniye kadar ileri/geri atlar."""
        if _is_typing_widget(getattr(event, "widget", None)):
            return None
        self._seek_relative(delta_sec)
        return "break"

    def _shortcut_volume(self, event: Any, delta: int) -> Any:
        """Yukarı/Aşağı ok kısayollarıyla ses seviyesini ayarlar."""
        if _is_typing_widget(getattr(event, "widget", None)):
            return None
        self._adjust_volume(delta)
        return "break"

    def _sync_volume_ui(self) -> None:
        """Ses kaydırıcısını, yüzde etiketini ve hoparlör ikonunu günceller."""
        vol = self.engine.get_volume()
        muted = self.engine.is_muted()
        try:
            self._btn_mute.configure(text=_volume_glyph(vol, muted))
            self._vol_slider.set(vol)
            self._lbl_vol_pct.configure(text=f"%{vol}")
        except tk.TclError:
            pass

    def _sync_transport_and_volume_ui(self) -> None:
        """Oynat/Duraklat ikonunu, seek çubuğunu, süre etiketlerini ve ses alanını senkronlar."""
        state = self.engine.get_state()
        try:
            self._btn_play_pause.configure(text="❚❚" if state == PlaybackState.PLAYING else "▶")
        except tk.TclError:
            pass
        if not self._is_seeking:
            pos = self.engine.get_position()
            dur = self.engine.get_duration()
            ratio = (pos / dur * 1000.0) if dur > 0 else 0.0
            try:
                self._seek_slider.set(max(0.0, min(1000.0, ratio)))
            except tk.TclError:
                pass
            self._update_time_labels(pos, dur)
        self._sync_volume_ui()
