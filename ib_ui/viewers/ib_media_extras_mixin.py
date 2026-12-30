"""MediaPlayerDialog için hız, A-B döngüsü, görselleştirici, dinleme profilleri, uyku zamanlayıcısı, Pin ve kompakt mod."""

import math
import os
import time
import tkinter as tk
from typing import Any, Dict, List, Optional

import customtkinter as ctk

from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_engine import AudioCeilingProfile
from ib_core.ib_media_metadata import extract_wav_rms_envelope, format_duration
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import attach_tooltip, safe_after
from ib_ui.viewers.ib_media_controls_mixin import _is_typing_widget
from ib_ui.viewers.ib_media_info_dialog import MediaInfoDialog

PLAYBACK_RATES = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
CEILING_LABEL_MAP: Dict[str, AudioCeilingProfile] = {
    "Normal %100": AudioCeilingProfile.NORMAL,
    "Yumuşak %70": AudioCeilingProfile.SOFT,
    "Gece %45": AudioCeilingProfile.NIGHT,
}
_CEILING_TO_LABEL: Dict[AudioCeilingProfile, str] = {v: k for k, v in CEILING_LABEL_MAP.items()}
SLEEP_OPTIONS = ("Uyku: Kapalı", "Parça Bitince", "15 dk", "30 dk", "45 dk", "60 dk")
_SLEEP_MINUTES = {"15 dk": 15, "30 dk": 30, "45 dk": 45, "60 dk": 60}


def compute_visualizer_bars(
    num_bars: int,
    phase: float,
    volume_0_100: int,
    muted: bool,
    playing: bool,
    wav_peaks: Optional[List[float]] = None,
    progress_ratio: float = 0.0,
) -> List[float]:
    """Mini görselleştirici için 0.0-1.0 arası normalize çubuk yüksekliklerini hesaplar."""
    n = max(4, int(num_bars))
    if muted or not playing or int(volume_0_100 or 0) <= 0:
        return [0.06] * n
    vol_scale = max(0.18, min(1.0, float(volume_0_100) / 100.0))
    bars: List[float] = []
    if wav_peaks and len(wav_peaks) >= 4:
        peak_n = len(wav_peaks)
        active_idx = int(max(0.0, min(0.999, float(progress_ratio))) * n)
        for i in range(n):
            p_idx = min(peak_n - 1, int((i / float(n)) * peak_n))
            base = max(0.08, float(wav_peaks[p_idx]))
            dist = abs(i - active_idx)
            pulse = 1.0 + (0.28 * math.sin(phase * 2.1 + i * 0.45)) if dist <= 3 else 0.72
            bars.append(max(0.08, min(1.0, base * pulse * vol_scale)))
        return bars
    for i in range(n):
        wave_a = math.sin(phase + i * 0.55)
        wave_b = math.cos(phase * 0.7 - i * 0.32)
        level = 0.35 + 0.35 * ((wave_a + 1.0) * 0.5) + 0.30 * ((wave_b + 1.0) * 0.5)
        bars.append(max(0.08, min(1.0, level * vol_scale)))
    return bars


class MediaExtrasMixin:
    """Ses oynatıcı penceresinin ileri araçlarını (hız, A-B, görselleştirici, uyku, denge, pin, kompakt) yönetir."""

    def _init_extras_state(self) -> None:
        """İleri ses araçlarına ait durum değişkenlerini ilklendirir."""
        self._extras_open = False
        self._compact_mode = False
        self._always_on_top = False
        self._viz_phase = 0.0
        self._viz_after_id = None
        self._viz_num_bars = 28
        self._wav_peaks_cache: Dict[str, List[float]] = {}
        self._active_wav_peaks: Optional[List[float]] = None
        self._sleep_after_id = None
        self._sleep_deadline: Optional[float] = None
        self._sleep_mode_label = "Uyku: Kapalı"
        self._rate_unsupported_msg = ""

    def _build_header_extras(self, parent: Any) -> None:
        """Üst çubuğa Bilgi Kartı (I), Kompakt Mod ve Her Zaman Üstte (Pin) düğmelerini ekler."""
        self._btn_info = ctk.CTkButton(
            parent, text="i", width=28, height=26, corner_radius=8,
            font=ctk.CTkFont(size=12, weight="bold"), command=self.open_media_info_dialog,
        )
        self._btn_info.pack(side="left", padx=2, pady=6)
        attach_tooltip(self._btn_info, "Medya Bilgisi", "Dosya ve kodek ayrıntılarını gösterir.", shortcut="I")

        self._btn_compact = ctk.CTkButton(
            parent, text="▬", width=28, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"), command=self.toggle_compact_mode,
        )
        self._btn_compact.pack(side="left", padx=2, pady=6)
        attach_tooltip(self._btn_compact, "Kompakt / Geniş Mod", "İnce mini oynatıcı şeridine daraltır/genişletir.")

        self._btn_pin = ctk.CTkButton(
            parent, text="▲", width=28, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"), command=self.toggle_always_on_top,
        )
        self._btn_pin.pack(side="left", padx=(2, 4), pady=6)
        attach_tooltip(self._btn_pin, "Her Zaman Üstte", "Pencereyi diğer pencerelerin üstünde sabit tutar.", shortcut="T")

    def _build_visualizer_and_ab_strip(self, parent: Any) -> None:
        """Canlı mini spektrum görselleştirici şeridini oluşturur."""
        self._viz_canvas = tk.Canvas(parent, height=28, highlightthickness=0, bd=0)
        self._viz_canvas.pack(fill="x", padx=2, pady=(0, 2))
        parent.pack(fill="x", padx=12, pady=(0, 2))

    def _build_ab_indicator_bar(self, parent: Any) -> None:
        """Seek Bar altında A-B bölge döngüsünü görsel olarak işaretleyen ince şeridi oluşturur."""
        self._ab_canvas = tk.Canvas(parent, height=5, highlightthickness=0, bd=0)
        self._ab_canvas.pack(fill="x", padx=16, pady=(0, 2))

    def _build_extras_tools_panel(self, parent: Any) -> ctk.CTkFrame:
        """Açılır-kapanır ileri araçlar panelini (hız, A-B, uyku, dinleme profili, denge) oluşturur."""
        self._extras_panel = ctk.CTkFrame(parent, corner_radius=10)

        row1 = ctk.CTkFrame(self._extras_panel, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=(8, 4))

        self._rate_var = tk.StringVar(value=f"{self.engine.get_rate():g}x")
        self._rate_menu = ctk.CTkOptionMenu(
            row1, values=[f"{r:g}x" for r in PLAYBACK_RATES], variable=self._rate_var,
            width=74, height=24, font=ctk.CTkFont(size=11), command=self._on_rate_selected,
        )
        self._rate_menu.pack(side="left", padx=(0, 8))
        attach_tooltip(self._rate_menu, "Oynatma Hızı", "Ses hızını değiştirir.", shortcut="[ / ]")

        self._btn_ab_a = ctk.CTkButton(
            row1, text="A", width=30, height=24, corner_radius=6,
            font=ctk.CTkFont(size=11, weight="bold"), command=self._on_set_ab_a,
        )
        self._btn_ab_a.pack(side="left", padx=2)
        self._btn_ab_b = ctk.CTkButton(
            row1, text="B", width=30, height=24, corner_radius=6,
            font=ctk.CTkFont(size=11, weight="bold"), command=self._on_set_ab_b,
        )
        self._btn_ab_b.pack(side="left", padx=2)
        self._btn_ab_clr = ctk.CTkButton(
            row1, text="✕", width=26, height=24, corner_radius=6,
            font=ctk.CTkFont(size=10, weight="bold"), command=self._on_clear_ab,
        )
        self._btn_ab_clr.pack(side="left", padx=(2, 6))
        attach_tooltip(self._btn_ab_a, "A-B Bölge Döngüsü", "A ve B saniyeleri arasını sürekli tekrarlar.")

        self._lbl_ab_status = ctk.CTkLabel(row1, text="A-B: Yok", font=ctk.CTkFont(size=10), width=92, anchor="w")
        self._lbl_ab_status.pack(side="left")

        self._sleep_var = tk.StringVar(value=SLEEP_OPTIONS[0])
        self._sleep_menu = ctk.CTkOptionMenu(
            row1, values=list(SLEEP_OPTIONS), variable=self._sleep_var,
            width=116, height=24, font=ctk.CTkFont(size=11), command=self._on_sleep_selected,
        )
        self._sleep_menu.pack(side="right")

        self._lbl_sleep_cd = ctk.CTkLabel(row1, text="", font=ctk.CTkFont(size=10, weight="bold"), width=62, anchor="e")
        self._lbl_sleep_cd.pack(side="right", padx=(0, 6))

        row2 = ctk.CTkFrame(self._extras_panel, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=(2, 8))

        cur_prof_lbl = _CEILING_TO_LABEL.get(self.engine.get_ceiling_profile(), "Normal %100")
        self._ceiling_var = tk.StringVar(value=cur_prof_lbl)
        self._ceiling_menu = ctk.CTkOptionMenu(
            row2, values=list(CEILING_LABEL_MAP.keys()), variable=self._ceiling_var,
            width=116, height=24, font=ctk.CTkFont(size=11), command=self._on_ceiling_selected,
        )
        self._ceiling_menu.pack(side="left", padx=(0, 10))
        attach_tooltip(self._ceiling_menu, "Dinleme Profili", "Maksimum ses tavanını konforlu seviyeye sınırlar.")

        ctk.CTkLabel(row2, text="Denge:", font=ctk.CTkFont(size=11)).pack(side="left", padx=(0, 4))
        self._bal_slider = ctk.CTkSlider(
            row2, from_=-100, to=100, number_of_steps=40, width=130, height=14,
            command=self._on_balance_changed,
        )
        self._bal_slider.set(self.engine.get_balance())
        self._bal_slider.pack(side="left", padx=(0, 6))

        self._lbl_bal = ctk.CTkLabel(row2, text="C", width=40, anchor="w", font=ctk.CTkFont(size=11, weight="bold"), cursor="hand2")
        self._lbl_bal.pack(side="left")
        self._lbl_bal.bind("<Button-1>", lambda _e: self._reset_balance())
        attach_tooltip(self._lbl_bal, "Kanal Dengesi", "Ortaya (C) sıfırlamak için tıklayın.")

        self._lbl_rate_note = ctk.CTkLabel(row2, text="", font=ctk.CTkFont(size=10), anchor="e")
        self._lbl_rate_note.pack(side="right", fill="x", expand=True)

        self._stop_on_close_var = tk.BooleanVar(value=bool(getattr(self, "_stop_on_close", False)))
        self._chk_stop_on_close = ctk.CTkCheckBox(
            row2,
            text="X ile durdur",
            variable=self._stop_on_close_var,
            width=96,
            height=20,
            checkbox_width=16,
            checkbox_height=16,
            font=ctk.CTkFont(size=10),
            command=self._on_stop_on_close_toggled,
        )
        self._chk_stop_on_close.pack(side="right", padx=(6, 4))
        attach_tooltip(
            self._chk_stop_on_close,
            "Pencere Kapatma Davranışı",
            "İşaretliyse X tuşu müziği tamamen durdurur; değilse arka planda çalmaya devam eder.",
        )
        return self._extras_panel

    def _on_stop_on_close_toggled(self) -> None:
        """X ile kapatma davranışını günceller ve tercih deposuna yazar."""
        flag = bool(self._stop_on_close_var.get())
        self.set_stop_on_close(flag)
        if hasattr(self.app, "get_media_prefs"):
            self.app.get_media_prefs().save_prefs({"stop_on_close": flag})

    def toggle_extras_panel(self, force_open: Optional[bool] = None) -> None:
        """İleri araçlar panelini açıp kapatır ve DPI-güvenli yüksekliği yeniler."""
        if self._compact_mode:
            return
        target = (not self._extras_open) if force_open is None else bool(force_open)
        self._extras_open = target
        try:
            if target:
                self._extras_panel.pack(fill="x", padx=2, pady=(2, 2))
            else:
                self._extras_panel.pack_forget()
        except tk.TclError:
            pass
        if hasattr(self, "_refresh_dialog_height"):
            self._refresh_dialog_height()

    def _on_rate_selected(self, label: str) -> None:
        """Seçilen oynatma hızını motora uygular; desteklenmiyorsa 1.0x'e döner."""
        try:
            target = float(str(label).lower().replace("x", "").strip())
        except ValueError:
            target = 1.0
        ok, applied = self.engine.set_rate(target)
        self._rate_var.set(f"{applied:g}x")
        if ok:
            self._rate_unsupported_msg = ""
        else:
            self._rate_unsupported_msg = "Hız bu dosyada desteklenmiyor"
        try:
            self._lbl_rate_note.configure(text=self._rate_unsupported_msg)
        except tk.TclError:
            pass

    def _step_playback_rate(self, delta_idx: int) -> None:
        """'[' ve ']' kısayollarıyla oynatma hızını bir kademe düşürür veya yükseltir."""
        cur = self.engine.get_rate()
        closest = min(range(len(PLAYBACK_RATES)), key=lambda i: abs(PLAYBACK_RATES[i] - cur))
        new_idx = max(0, min(len(PLAYBACK_RATES) - 1, closest + int(delta_idx)))
        self._on_rate_selected(f"{PLAYBACK_RATES[new_idx]:g}x")

    def _on_set_ab_a(self) -> None:
        """A başlangıç noktasını güncel saniyeye sabitler."""
        self.engine.set_ab_loop_a()
        self._refresh_ab_ui()

    def _on_set_ab_b(self) -> None:
        """B bitiş noktasını güncel saniyeye sabitler."""
        self.engine.set_ab_loop_b()
        self._refresh_ab_ui()

    def _on_clear_ab(self) -> None:
        """A-B döngüsünü temizler."""
        self.engine.clear_ab_loop()
        self._refresh_ab_ui()

    def _refresh_ab_ui(self) -> None:
        """A-B durum etiketini ve seek altındaki renkli döngü şeridini günceller."""
        a_val, b_val = self.engine.get_ab_loop()
        if a_val is None and b_val is None:
            txt = "A-B: Yok"
        elif a_val is not None and b_val is None:
            txt = f"A: {format_duration(a_val)}"
        elif a_val is None:
            txt = f"B: {format_duration(b_val)}"
        else:
            txt = f"{format_duration(a_val)}–{format_duration(b_val)}"
        try:
            if hasattr(self, "_lbl_ab_status"):
                self._lbl_ab_status.configure(text=txt)
            canvas = getattr(self, "_ab_canvas", None)
            if canvas is None or not canvas.winfo_exists():
                return
            canvas.delete("all")
            dur = self.engine.get_duration()
            if dur <= 0 or (a_val is None and b_val is None):
                return
            w = max(10, int(canvas.winfo_width() or 400))
            theme = get_theme()
            accent = theme.get("accent_blue", "#1f538d")
            if a_val is not None and b_val is not None and b_val > a_val:
                x0 = int((a_val / dur) * w)
                x1 = int((b_val / dur) * w)
                canvas.create_rectangle(x0, 0, x1, 5, fill="#f59e0b", outline="")
            if a_val is not None:
                xa = int((a_val / dur) * w)
                canvas.create_rectangle(max(0, xa - 1), 0, xa + 2, 5, fill=accent, outline="")
            if b_val is not None:
                xb = int((b_val / dur) * w)
                canvas.create_rectangle(max(0, xb - 1), 0, xb + 2, 5, fill="#ef4444", outline="")
        except tk.TclError:
            pass

    def _on_ceiling_selected(self, label: str) -> None:
        """Dinleme ses tavanı profilini günceller."""
        profile = CEILING_LABEL_MAP.get(label, AudioCeilingProfile.NORMAL)
        self.engine.set_ceiling_profile(profile)

    def _format_balance_label(self, bal: int) -> str:
        """Denge değerini L/C/R kısa metnine dönüştürür."""
        if bal == 0:
            return "C"
        return f"L{abs(bal)}" if bal < 0 else f"R{bal}"

    def _on_balance_changed(self, value: float) -> None:
        """Sol-sağ kanal dengesini günceller."""
        bal = self.engine.set_balance(int(round(float(value))))
        try:
            self._lbl_bal.configure(text=self._format_balance_label(bal))
        except tk.TclError:
            pass

    def _reset_balance(self) -> None:
        """Kanal dengesini ortaya (0) sıfırlar."""
        self.engine.set_balance(0)
        try:
            self._bal_slider.set(0)
            self._lbl_bal.configure(text="C")
        except tk.TclError:
            pass

    def _on_sleep_selected(self, label: str) -> None:
        """Uyku zamanlayıcısını ayarlar (Kapalı, Parça Bitince veya dakika bazlı)."""
        self._cancel_sleep_timer()
        self._sleep_mode_label = label
        if label == "Parça Bitince":
            self.engine.set_stop_after_current_track(True)
            self._sleep_deadline = None
            self._update_sleep_label("Son parça")
            return
        self.engine.set_stop_after_current_track(False)
        mins = _SLEEP_MINUTES.get(label)
        if not mins:
            self._sleep_deadline = None
            self._update_sleep_label("")
            return
        self._sleep_deadline = time.monotonic() + (mins * 60.0)
        self._tick_sleep_timer()

    def _tick_sleep_timer(self) -> None:
        """Uyku geri sayımını günceller; süre dolduğunda 2 sn fade-out ile durdurur."""
        self._sleep_after_id = None
        if getattr(self, "_destroyed", False) or self._sleep_deadline is None:
            return
        rem = self._sleep_deadline - time.monotonic()
        if rem <= 0:
            self._sleep_deadline = None
            self._sleep_var.set(SLEEP_OPTIONS[0])
            self._update_sleep_label("")
            self.engine.fade_out_and_stop(duration_sec=2.0, steps=10)
            return
        self._update_sleep_label(format_duration(rem))
        self._sleep_after_id = safe_after(self, 1000, self._tick_sleep_timer)

    def _update_sleep_label(self, text: str) -> None:
        """Uyku zamanlayıcısı geri sayım etiketini güvenli biçimde günceller."""
        try:
            if hasattr(self, "_lbl_sleep_cd"):
                self._lbl_sleep_cd.configure(text=text)
        except tk.TclError:
            pass

    def _cancel_sleep_timer(self) -> None:
        """Etkin uyku zamanlayıcısı after çağrısını iptal eder."""
        if self._sleep_after_id is not None:
            try:
                self.after_cancel(self._sleep_after_id)
            except (tk.TclError, RuntimeError):
                pass
            self._sleep_after_id = None

    def _on_extras_track_changed(self) -> None:
        """Parça değiştiğinde WAV zarfını yükler, A-B şeridini ve görselleştiriciyi yeniler."""
        track = self.engine.get_current_track() or {}
        fp = str(track.get("file_path") or "")
        if fp and fp.lower().endswith(".wav") and os.path.isfile(fp):
            if fp not in self._wav_peaks_cache:
                self._wav_peaks_cache[fp] = extract_wav_rms_envelope(fp, num_bars=self._viz_num_bars)
            self._active_wav_peaks = self._wav_peaks_cache[fp] or None
        else:
            self._active_wav_peaks = None
        self._refresh_ab_ui()
        self._draw_visualizer_frame()
        if self.engine.get_state() == PlaybackState.PLAYING:
            self._start_visualizer()

    def _start_visualizer(self) -> None:
        """Oynatma sürerken ve kompakt mod kapalıyken görselleştirici döngüsünü başlatır."""
        if getattr(self, "_destroyed", False) or self._compact_mode:
            return
        if self._viz_after_id is None and self.engine.get_state() == PlaybackState.PLAYING:
            self._viz_after_id = safe_after(self, 60, self._tick_visualizer)

    def _stop_visualizer(self) -> None:
        """Görselleştirici after döngüsünü güvenli biçimde durdurur."""
        if self._viz_after_id is not None:
            try:
                self.after_cancel(self._viz_after_id)
            except (tk.TclError, RuntimeError):
                pass
            self._viz_after_id = None

    def _tick_visualizer(self) -> None:
        """Görselleştirici fazını ilerletip bir sonraki kareyi planlar."""
        self._viz_after_id = None
        if getattr(self, "_destroyed", False) or self._compact_mode or self.engine.get_state() != PlaybackState.PLAYING:
            self._draw_visualizer_frame()
            return
        self._viz_phase += 0.28
        self._draw_visualizer_frame()
        self._viz_after_id = safe_after(self, 60, self._tick_visualizer)

    def _draw_visualizer_frame(self) -> None:
        """Mini spektrum çubuklarını tk.Canvas üzerine düşük CPU ile çizer."""
        canvas = getattr(self, "_viz_canvas", None)
        if canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
            w = max(80, int(canvas.winfo_width() or 480))
            h = max(16, int(canvas.winfo_height() or 28))
            dur = self.engine.get_duration()
            prog = (self.engine.get_position() / dur) if dur > 0 else 0.0
            bars = compute_visualizer_bars(
                num_bars=self._viz_num_bars,
                phase=self._viz_phase,
                volume_0_100=self.engine.get_volume(),
                muted=self.engine.is_muted(),
                playing=(self.engine.get_state() == PlaybackState.PLAYING),
                wav_peaks=self._active_wav_peaks,
                progress_ratio=prog,
            )
            theme = get_theme()
            accent = theme.get("accent_blue", "#1f538d")
            canvas.delete("all")
            gap = 3
            bar_w = max(2.0, (w - gap * (len(bars) - 1)) / float(len(bars)))
            for i, lvl in enumerate(bars):
                x0 = i * (bar_w + gap)
                bh = max(2.0, (h - 4) * lvl)
                y0 = h - 2 - bh
                canvas.create_rectangle(x0, y0, x0 + bar_w, h - 2, fill=accent, outline="")
        except tk.TclError:
            pass

    def toggle_always_on_top(self, force: Optional[bool] = None) -> bool:
        """Pencerenin 'Her Zaman Üstte' (topmost) durumunu değiştirir."""
        target = (not self._always_on_top) if force is None else bool(force)
        self._always_on_top = target
        try:
            self.attributes("-topmost", target)
            theme = get_theme()
            self._btn_pin.configure(
                fg_color=theme["accent_blue"] if target else theme["btn_muted"],
                text_color="#ffffff" if target else theme["text_primary"],
            )
        except tk.TclError:
            pass
        return target

    def toggle_compact_mode(self, force: Optional[bool] = None) -> bool:
        """Geniş görünüm ile ince kompakt mini şerit görünümü arasında geçiş yapar."""
        target = (not self._compact_mode) if force is None else bool(force)
        self._compact_mode = target
        try:
            if target:
                self._stop_visualizer()
                self._meta_card.pack_forget()
                self._extras_slot.pack_forget()
                self._playlist_slot.pack_forget()
                if hasattr(self, "_mode_bar"):
                    self._mode_bar.pack_forget()
                if hasattr(self, "_compact_title_lbl"):
                    track = self.engine.get_current_track() or {}
                    self._compact_title_lbl.configure(text=f"♪ {track.get('display_name') or 'Ses Dosyası'}")
                    self._compact_title_lbl.pack(fill="x", padx=14, pady=(6, 0), before=self._controls_card.winfo_children()[0])
                self._btn_compact.configure(text="▭")
            else:
                if hasattr(self, "_compact_title_lbl"):
                    self._compact_title_lbl.pack_forget()
                self._meta_card.pack(fill="x", padx=12, pady=(2, 4), before=self._controls_card)
                self._extras_slot.pack(fill="x", padx=12, pady=(0, 2), before=self._controls_card)
                if hasattr(self, "_mode_bar"):
                    self._mode_bar.pack(fill="x", padx=16, pady=(0, 8))
                if getattr(self, "_drawer_open", False):
                    self._playlist_slot.pack(fill="both", expand=True, padx=12, pady=(0, 12))
                self._btn_compact.configure(text="▬")
                if self.engine.get_state() == PlaybackState.PLAYING:
                    self._start_visualizer()
        except tk.TclError:
            pass
        if hasattr(self, "_refresh_dialog_height"):
            self._refresh_dialog_height()
        return target

    def open_media_info_dialog(self) -> Any:
        """Aktif ses dosyasının teknik bilgi kartı penceresini açar."""
        return MediaInfoDialog(self, app=self.app, track_dict=self.engine.get_current_track())

    def _bind_extras_shortcuts(self) -> None:
        """Hız ([ / ]), Pin (T) ve Bilgi Kartı (I) kısayollarını bağlar."""
        for key, fn in (
            ("<bracketleft>", lambda: self._step_playback_rate(-1)),
            ("<bracketright>", lambda: self._step_playback_rate(1)),
            ("<t>", self.toggle_always_on_top),
            ("<T>", self.toggle_always_on_top),
            ("<i>", self.open_media_info_dialog),
            ("<I>", self.open_media_info_dialog),
        ):
            self.bind(key, lambda e, action=fn: None if _is_typing_widget(getattr(e, "widget", None)) else (action(), "break")[1])

    def _stop_extras_timers(self) -> None:
        """Görselleştirici ve uyku zamanlayıcısını güvenli biçimde durdurur."""
        self._stop_visualizer()
        self._cancel_sleep_timer()

    def apply_extras_theme(self, theme: dict) -> None:
        """Görselleştirici, A-B şeridi, üst düğmeler ve ileri araç paneline temayı uygular."""
        try:
            self._viz_canvas.configure(bg=theme["bg_primary"])
            self._ab_canvas.configure(bg=theme["bg_surface"])
            self._extras_panel.configure(fg_color=theme["bg_surface"])
            for btn in (self._btn_info, self._btn_compact):
                btn.configure(fg_color=theme["btn_muted"], hover_color=theme["btn_muted_hover"], text_color=theme["text_primary"])
            self._btn_pin.configure(
                fg_color=theme["accent_blue"] if self._always_on_top else theme["btn_muted"],
                hover_color=theme["btn_muted_hover"],
                text_color="#ffffff" if self._always_on_top else theme["text_primary"],
            )
            for btn in (self._btn_ab_a, self._btn_ab_b, self._btn_ab_clr):
                btn.configure(fg_color=theme["btn_muted"], hover_color=theme["btn_muted_hover"], text_color=theme["text_primary"])
            self._lbl_ab_status.configure(text_color=theme["text_muted"])
            self._lbl_sleep_cd.configure(text_color=theme.get("text_accent", theme["accent_blue"]))
            self._lbl_bal.configure(text_color=theme["text_muted"])
            self._lbl_rate_note.configure(text_color=theme.get("accent_warn", "#e65100"))
        except tk.TclError:
            pass
        self._refresh_ab_ui()
        self._draw_visualizer_frame()
