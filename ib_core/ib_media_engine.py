"""Intelligent Backup çekirdek ses motoru: durum yönetimi, kuyruk, A-B döngüsü, tavan profili ve MTP çözümü."""

import os
import random
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from ib_core.ib_logger import get_logger
from ib_core.ib_media_backends import AudioBackend, PlaybackState, create_default_audio_backend
from ib_core.ib_media_metadata import AudioMetadata, format_duration, read_audio_metadata
from ib_core.ib_media_queue_mixin import MediaQueueMixin
from ib_core.ib_media_types import (
    AudioCeilingProfile,
    AudioQueueItem,
    CEILING_RATIOS,
    resolve_audio_source_async,
)

_logger = get_logger("ib_media_engine")


class MediaEngine(MediaQueueMixin):
    """Tüm ses oynatma kontrollerini, şarkı kuyruğunu ve olay yayınlarını yöneten ana motor."""

    def __init__(
        self,
        backend: Optional[AudioBackend] = None,
        backend_factory: Optional[Callable[[], AudioBackend]] = None,
        poll_interval_sec: float = 0.15,
        rng: Optional[random.Random] = None,
    ):
        """Ses motorunu verilen veya varsayılan sürücüyle başlatır."""
        self._lock = threading.RLock()
        self._backend_factory = backend_factory or create_default_audio_backend
        self._backend: Optional[AudioBackend] = backend
        self._poll_interval = max(0.05, float(poll_interval_sec))
        self._state = PlaybackState.IDLE
        self._current_track: Optional[Dict[str, Any]] = None
        self._volume = 80
        self._muted = False
        self._balance = 0
        self._rate = 1.0
        self._ceiling = AudioCeilingProfile.NORMAL
        self._ab_a: Optional[float] = None
        self._ab_b: Optional[float] = None
        self._init_queue_state(rng=rng)
        self._next_track_provider: Optional[Callable[[], Optional[AudioQueueItem]]] = None
        self._stop_after_current_track = False
        self._listeners: List[Callable[[str, Dict[str, Any]], None]] = []
        self._load_req_id = 0
        self._stop_monitor = threading.Event()
        self._monitor_thread: Optional[threading.Thread] = None
        self._shutdown_called = False
        self._pending_seek_sec: Optional[float] = None
        self._pending_seek_deadline: float = 0.0

    def _ensure_backend(self) -> AudioBackend:
        """Aktif ses sürücüsünü döndürür; yoksa factory üzerinden başlatır."""
        if self._backend is not None:
            return self._backend
        try:
            self._backend = self._backend_factory()
        except Exception as exc:
            _logger.error("Ses sürücüsü oluşturulamadı: %s", exc)
            raise
        return self._backend

    def add_listener(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        """Olay dinleyicisi ekler (event_name, payload)."""
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        """Kayıtlı olay dinleyicisini kaldırır."""
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def _emit(self, event_name: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """Kayıtlı tüm dinleyicilere güvenli biçimde olay yayınlar."""
        with self._lock:
            listeners = list(self._listeners)
        data = dict(payload or {})
        for cb in listeners:
            try:
                cb(event_name, data)
            except Exception as exc:
                _logger.warning("MediaEngine listener hatası (%s): %s", event_name, exc)

    def _set_state(self, state: PlaybackState, extra: Optional[Dict[str, Any]] = None) -> None:
        """Motor durumunu günceller ve değişiklik varsa state_changed olayı yayınlar."""
        with self._lock:
            changed = (self._state != state)
            self._state = state
        if changed:
            payload = {"state": state.value}
            if extra:
                payload.update(extra)
            self._emit("state_changed", payload)

    def _start_monitor(self) -> None:
        """Konum, A-B döngüsü ve parça bitişini izleyen arka plan iş parçacığını başlatır."""
        if self._monitor_thread is not None and self._monitor_thread.is_alive():
            return
        self._stop_monitor.clear()
        self._monitor_thread = threading.Thread(target=self._monitor_loop, name="ib-media-monitor", daemon=True)
        self._monitor_thread.start()

    def _monitor_loop(self) -> None:
        """Düzenli aralıklarla _poll_tick çağırır."""
        while not self._stop_monitor.is_set() and not self._shutdown_called:
            try:
                self._poll_tick()
            except Exception as exc:
                _logger.exception("Medya izleme döngüsü hatası: %s", exc)
            self._stop_monitor.wait(timeout=self._poll_interval)

    def _poll_tick(self) -> None:
        """Bekleyen sarma, A-B bölge döngüsü ve parça bitiş/kuyruk geçişini tek adımda denetler."""
        backend = self._backend
        if backend is None or self._state != PlaybackState.PLAYING:
            return
        pending = self._pending_seek_sec
        if pending is not None:
            if time.monotonic() > self._pending_seek_deadline:
                self._pending_seek_sec = None
            elif backend.get_state() == PlaybackState.PLAYING:
                backend.seek(pending)
                if backend.get_position() >= max(0.0, pending - 1.5):
                    self._pending_seek_sec = None
                    self._emit("position_changed", {"position": pending, "duration": self.get_duration()})
                return
        ab_a, ab_b = self._ab_a, self._ab_b
        if ab_a is not None and ab_b is not None and ab_b > ab_a:
            pos = backend.get_position()
            if pos >= ab_b:
                backend.seek(ab_a)
                self._emit("ab_loop_jumped", {"position": ab_a})
                return
        if backend.is_track_ended():
            self._on_backend_track_ended()

    def set_next_track_provider(self, provider: Optional[Callable[[], Optional[AudioQueueItem]]]) -> None:
        """Kuyruk boşaldığında parça bitişinde çağrılacak sıradaki parça sağlayıcısını kaydeder."""
        with self._lock:
            self._next_track_provider = provider

    def set_stop_after_current_track(self, enabled: bool) -> bool:
        """Uyku zamanlayıcısı için mevcut parça bitince durma bayrağını ayarlar."""
        with self._lock:
            self._stop_after_current_track = bool(enabled)
        return bool(enabled)

    def is_stop_after_current_track(self) -> bool:
        """Mevcut parça bitince otomatik durma bayrağının durumunu döndürür."""
        with self._lock:
            return bool(self._stop_after_current_track)

    def _on_backend_track_ended(self) -> None:
        """Aktif parça sona erdiğinde uyku bayrağını, sonra kuyruğu ve çalma listesi sağlayıcısını dener."""
        with self._lock:
            sleep_stop = self._stop_after_current_track
            if sleep_stop:
                self._stop_after_current_track = False
        if sleep_stop:
            finished = dict(self._current_track) if self._current_track else {}
            self._set_state(PlaybackState.STOPPED)
            self._emit("track_ended", {"track": finished, "sleep_stopped": True})
            return
        next_item = self.pop_next_queued()
        event_name = "queue_auto_next"
        if next_item is None:
            provider = self._next_track_provider
            if provider is not None:
                try:
                    next_item = provider()
                except Exception as exc:
                    _logger.warning("Sıradaki parça sağlayıcısı hatası: %s", exc)
                    next_item = None
            event_name = "playlist_auto_next"
        if next_item is not None:
            _logger.info("Parça bitti -> sıradaki (%s): %s", event_name, next_item.label)
            self._emit(event_name, {"item": next_item})
            if next_item.file_path and os.path.isfile(next_item.file_path):
                self.play_file(next_item.file_path, display_name=next_item.display_name)
            else:
                self.play_source_async(next_item)
            return
        finished = dict(self._current_track) if self._current_track else {}
        _logger.info("Oynatma tamamlandı: %s", finished.get("display_name", ""))
        self._set_state(PlaybackState.STOPPED)
        self._emit("track_ended", {"track": finished})

    def _apply_audio_settings(self, backend: AudioBackend) -> None:
        """Güncel ses seviyesi, tavan profili, sessiz, denge ve hız ayarlarını sürücüye uygular."""
        backend.set_volume(self.get_effective_volume())
        backend.set_mute(self._muted)
        backend.set_balance(self._balance)
        if abs(self._rate - 1.0) > 0.001:
            if not backend.set_rate(self._rate):
                self._rate = 1.0

    def play_file(
        self,
        file_path: str,
        display_name: Optional[str] = None,
        metadata: Optional[AudioMetadata] = None,
        start_paused: bool = False,
        initial_position_sec: float = 0.0,
    ) -> bool:
        """Yerel ses dosyasını yükler, metadata okur ve çalar veya duraklatılmış hazırlar."""
        abs_path = os.path.abspath(file_path)
        if not os.path.isfile(abs_path):
            _logger.warning("Ses dosyası bulunamadı: %s", abs_path)
            self._set_state(PlaybackState.ERROR, {"error": f"Dosya bulunamadı: {abs_path}"})
            return False
        with self._lock:
            self._load_req_id += 1
            req_id = self._load_req_id
            self._pending_seek_sec = None
            self._pending_seek_deadline = 0.0
            ab_had = (self._ab_a is not None or self._ab_b is not None)
            self._ab_a = None
            self._ab_b = None
        if ab_had:
            self._emit("ab_loop_changed", {"a": None, "b": None})
        meta = metadata or read_audio_metadata(abs_path)
        init_pos = max(0.0, float(initial_position_sec or 0.0))
        if meta.duration_sec > 0:
            init_pos = min(init_pos, max(0.0, float(meta.duration_sec) - 0.5))
        backend = self._ensure_backend()
        if not backend.open_file(abs_path):
            _logger.warning("Ses dosyası açılamadı: %s", abs_path)
            self._set_state(PlaybackState.ERROR, {"error": f"Ses dosyası açılamadı: {abs_path}"})
            return False
        self._apply_audio_settings(backend)
        with self._lock:
            if req_id != self._load_req_id or self._shutdown_called:
                return False
            self._current_track = {
                "file_path": abs_path,
                "display_name": display_name or meta.display_title,
                "metadata": meta,
            }
            if (
                self._active_queue_item is not None
                and not self._queue_item_matches_track(
                    self._active_queue_item,
                    abs_path,
                    display_name or meta.display_title,
                )
            ):
                self._active_queue_item = None
            track_payload = dict(self._current_track)
            if start_paused:
                self._pending_seek_sec = init_pos
        if start_paused:
            self._set_state(PlaybackState.PAUSED)
            self._emit("track_changed", track_payload)
            _logger.info("Ses duraklatılmış yüklendi: %s (%.1fs)", track_payload["display_name"], init_pos)
            return True
        if not backend.play():
            _logger.warning("Ses dosyası oynatılamadı: %s", abs_path)
            self._set_state(PlaybackState.ERROR, {"error": f"Ses dosyası oynatılamadı: {abs_path}"})
            return False
        if init_pos > 0:
            backend.seek(init_pos)
            if backend.get_position() < max(0.0, init_pos - 1.5):
                with self._lock:
                    self._pending_seek_sec = init_pos
                    self._pending_seek_deadline = time.monotonic() + 3.0
        self._set_state(PlaybackState.PLAYING)
        self._emit("track_changed", track_payload)
        self._start_monitor()
        _logger.info("Ses oynatılıyor: %s", track_payload["display_name"])
        return True

    def play_source_async(
        self,
        item: AudioQueueItem,
        on_ready: Optional[Callable[[str], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
    ) -> None:
        """Yerel veya MTP ses kaynağını hazırlar ve eski istekleri yok sayarak oynatır."""
        with self._lock:
            self._load_req_id += 1
            req_id = self._load_req_id
            self._current_track = {
                "file_path": item.file_path,
                "display_name": item.label,
                "metadata": None,
            }
            if (
                self._active_queue_item is not None
                and self._active_queue_item is not item
                and not self._queue_item_matches_track(
                    self._active_queue_item,
                    item.file_path,
                    item.label,
                )
            ):
                self._active_queue_item = None
        self._set_state(PlaybackState.LOADING, {"display_name": item.label})

        def _ok(resolved_path: str) -> None:
            with self._lock:
                if req_id != self._load_req_id or self._shutdown_called:
                    return
            if self.play_file(resolved_path, display_name=item.label):
                if on_ready:
                    on_ready(resolved_path)

        def _err(exc: Exception) -> None:
            with self._lock:
                if req_id != self._load_req_id or self._shutdown_called:
                    return
            self._set_state(PlaybackState.ERROR, {"error": str(exc)})
            if on_error:
                on_error(exc)

        resolve_audio_source_async(
            file_name=item.label,
            local_path=item.file_path or None,
            device=item.device,
            folder_parts=item.folder_parts,
            on_success=_ok,
            on_error=_err,
        )

    def pause(self) -> bool:
        """Çalan parçayı duraklatır."""
        if self._backend is None or self._state != PlaybackState.PLAYING:
            return False
        ok = self._backend.pause()
        if ok:
            self._set_state(PlaybackState.PAUSED)
        return ok

    def resume(self) -> bool:
        """Duraklatılmış parçayı devam ettirir; bekleyen sarma konumu varsa uygular."""
        if self._backend is None or self._state != PlaybackState.PAUSED:
            return False
        pending = self._pending_seek_sec
        ok = self._backend.resume()
        if ok:
            self._set_state(PlaybackState.PLAYING)
            if pending is not None and pending > 0:
                self._backend.seek(pending)
                if self._backend.get_position() >= max(0.0, pending - 1.5):
                    self._pending_seek_sec = None
                else:
                    self._pending_seek_deadline = time.monotonic() + 3.0
            elif pending is not None:
                self._pending_seek_sec = None
            self._start_monitor()
        return ok

    def toggle_play_pause(self) -> bool:
        """Oynatma ve duraklatma arasında geçiş yapar."""
        if self._state == PlaybackState.PLAYING:
            return self.pause()
        if self._state == PlaybackState.PAUSED:
            return self.resume()
        if self._backend is not None and self._current_track and self._current_track.get("file_path"):
            return self.play_file(self._current_track["file_path"], display_name=self._current_track.get("display_name"))
        return False

    def stop(self, clear_queue: bool = False) -> bool:
        """Oynatmayı durdurur; isteğe bağlı olarak şarkı kuyruğunu da temizler."""
        with self._lock:
            self._load_req_id += 1
            self._pending_seek_sec = None
            self._pending_seek_deadline = 0.0
            self._active_queue_item = None
        if clear_queue:
            self.clear_queue()
        if self._backend is not None:
            self._backend.stop()
        self.clear_ab_loop()
        self._set_state(PlaybackState.STOPPED)
        return True

    def seek(self, position_sec: float) -> bool:
        """Konumu geçerli süre sınırları içinde belirtilen saniyeye taşır."""
        if self._backend is None:
            return False
        dur = self.get_duration()
        target = max(0.0, float(position_sec or 0.0))
        if dur > 0:
            target = min(target, dur)
        if self._state == PlaybackState.PAUSED and self._pending_seek_sec is not None:
            self._pending_seek_sec = target
            try:
                self._backend.seek(target)
            except Exception:
                pass
            self._emit("position_changed", {"position": target, "duration": dur})
            return True
        self._pending_seek_sec = None
        ok = self._backend.seek(target)
        if ok:
            self._emit("position_changed", {"position": target, "duration": dur})
        return ok

    def seek_relative(self, delta_sec: float) -> bool:
        """Güncel konumdan göreli olarak ileri/geri atlar."""
        return self.seek(self.get_position() + float(delta_sec or 0.0))

    def get_position(self) -> float:
        """Güncel oynatma konumunu saniye cinsinden döndürür."""
        if self._pending_seek_sec is not None and (
            self._state == PlaybackState.PAUSED or self._pending_seek_sec > 0
        ):
            return max(0.0, float(self._pending_seek_sec))
        return self._backend.get_position() if self._backend is not None else 0.0

    def get_duration(self) -> float:
        """Aktif parçanın toplam süresini saniye cinsinden döndürür."""
        dur = self._backend.get_duration() if self._backend is not None else 0.0
        if dur <= 0 and self._current_track and isinstance(self._current_track.get("metadata"), AudioMetadata):
            dur = float(self._current_track["metadata"].duration_sec or 0.0)
        return max(0.0, dur)

    def get_state(self) -> PlaybackState:
        """Motorun güncel PlaybackState değerini döndürür."""
        return self._state

    def has_active_track(self) -> bool:
        """Motor şu anda çalıyor, duraklatılmış veya yükleniyorsa True döndürür."""
        return self._state in (PlaybackState.PLAYING, PlaybackState.PAUSED, PlaybackState.LOADING)

    def get_current_track(self) -> Optional[Dict[str, Any]]:
        """Aktif parça bilgi sözlüğünün kopyasını döndürür."""
        return dict(self._current_track) if self._current_track else None

    def get_backend_capabilities(self) -> Dict[str, Any]:
        """Aktif sürücünün yetenek bilgilerini döndürür."""
        if self._backend is None:
            return {"name": "none", "rate": False, "balance": False, "dsp_eq": False, "boost": False}
        return dict(self._backend.capabilities())

    def get_volume(self) -> int:
        """Kullanıcının seçtiği 0-100 ses seviyesini döndürür."""
        return self._volume

    def get_effective_volume(self) -> int:
        """Dinleme tavan profili uygulanmış gerçek 0-100 çıkış ses seviyesini döndürür."""
        ratio = CEILING_RATIOS.get(self._ceiling, 1.0)
        return max(0, min(100, int(round(self._volume * ratio))))

    def set_volume(self, volume: int) -> int:
        """Ses seviyesini 0-100 aralığında ayarlar ve sürücüye uygular."""
        self._volume = max(0, min(100, int(volume)))
        if self._backend is not None:
            self._backend.set_volume(self.get_effective_volume())
        self._emit("volume_changed", {"volume": self._volume, "effective": self.get_effective_volume()})
        return self._volume

    def get_ceiling_profile(self) -> AudioCeilingProfile:
        """Aktif dinleme ses tavanı profilini döndürür."""
        return self._ceiling

    def set_ceiling_profile(self, profile: Any) -> AudioCeilingProfile:
        """Dinleme ses tavanı profilini (normal/soft/night) günceller ve uygular."""
        resolved = profile if isinstance(profile, AudioCeilingProfile) else AudioCeilingProfile(str(profile).lower())
        self._ceiling = resolved
        if self._backend is not None:
            self._backend.set_volume(self.get_effective_volume())
        self._emit("ceiling_changed", {"profile": resolved.value, "effective": self.get_effective_volume()})
        return resolved

    def is_muted(self) -> bool:
        """Sessize alma durumunu döndürür."""
        return self._muted

    def set_mute(self, muted: bool) -> bool:
        """Sessize alma durumunu günceller."""
        self._muted = bool(muted)
        if self._backend is not None:
            self._backend.set_mute(self._muted)
        self._emit("mute_changed", {"muted": self._muted})
        return self._muted

    def toggle_mute(self) -> bool:
        """Sessize alma durumunu tersine çevirir."""
        return self.set_mute(not self._muted)

    def get_balance(self) -> int:
        """Sol-sağ kanal dengesini (-100..+100) döndürür."""
        return self._balance

    def set_balance(self, balance: int) -> int:
        """Sol-sağ kanal dengesini (-100..+100) ayarlar."""
        self._balance = max(-100, min(100, int(balance)))
        if self._backend is not None:
            self._backend.set_balance(self._balance)
        self._emit("balance_changed", {"balance": self._balance})
        return self._balance

    def get_rate(self) -> float:
        """Aktif oynatma hızını döndürür."""
        return self._rate

    def set_rate(self, rate: float) -> Tuple[bool, float]:
        """Oynatma hızını (0.5x-2.0x) ayarlar; sürücü desteklemiyorsa 1.0x değerine döner."""
        clamped = max(0.5, min(2.0, round(float(rate), 2)))
        if self._backend is None:
            self._rate = clamped
            return True, self._rate
        if self._backend.set_rate(clamped):
            self._rate = clamped
            self._emit("rate_changed", {"rate": self._rate})
            return True, self._rate
        self._rate = 1.0
        self._emit("rate_changed", {"rate": 1.0, "unsupported": True})
        return False, 1.0

    def get_ab_loop(self) -> Tuple[Optional[float], Optional[float]]:
        """Aktif A-B döngü noktalarını (a_sec, b_sec) döndürür."""
        return self._ab_a, self._ab_b

    def set_ab_loop(self, a_sec: Optional[float], b_sec: Optional[float]) -> Tuple[Optional[float], Optional[float]]:
        """A ve B noktalarını doğrular ve bölge döngüsünü ayarlar."""
        a_val = None if a_sec is None else max(0.0, float(a_sec))
        b_val = None if b_sec is None else max(0.0, float(b_sec))
        if a_val is not None and b_val is not None and b_val <= a_val:
            b_val = None
        self._ab_a, self._ab_b = a_val, b_val
        self._emit("ab_loop_changed", {"a": a_val, "b": b_val})
        return self._ab_a, self._ab_b

    def set_ab_loop_a(self, pos_sec: Optional[float] = None) -> Optional[float]:
        """A başlangıç noktasını verilen saniyeye veya güncel konuma ayarlar."""
        a_val = self.get_position() if pos_sec is None else float(pos_sec)
        self.set_ab_loop(a_val, self._ab_b)
        return self._ab_a

    def set_ab_loop_b(self, pos_sec: Optional[float] = None) -> Optional[float]:
        """B bitiş noktasını verilen saniyeye veya güncel konuma ayarlar."""
        b_val = self.get_position() if pos_sec is None else float(pos_sec)
        self.set_ab_loop(self._ab_a, b_val)
        return self._ab_b

    def clear_ab_loop(self) -> None:
        """Aktif A-B döngüsünü temizler."""
        if self._ab_a is not None or self._ab_b is not None:
            self._ab_a = None
            self._ab_b = None
            self._emit("ab_loop_changed", {"a": None, "b": None})

    def fade_out_and_stop(
        self,
        duration_sec: float = 2.0,
        steps: int = 10,
        on_done: Optional[Callable[[], None]] = None,
        blocking: bool = False,
    ) -> None:
        """Sesi yumuşakça sıfıra indirip oynatmayı durdurur; kullanıcı ses seviyesini korur."""
        saved_vol = self._volume
        n_steps = max(1, int(steps))
        step_sleep = max(0.0, float(duration_sec) / n_steps)

        def _run() -> None:
            start_eff = self.get_effective_volume()
            for idx in range(1, n_steps + 1):
                if self._backend is None or self._state != PlaybackState.PLAYING:
                    break
                ratio = max(0.0, 1.0 - (idx / float(n_steps)))
                self._backend.set_volume(int(round(start_eff * ratio)))
                if step_sleep > 0:
                    time.sleep(step_sleep)
            self.stop()
            self._volume = saved_vol
            if self._backend is not None:
                self._backend.set_volume(self.get_effective_volume())
            if on_done:
                on_done()

        if blocking:
            _run()
        else:
            threading.Thread(target=_run, name="ib-media-fade", daemon=True).start()

    def shutdown(self) -> None:
        """İzleme iş parçacığını ve ses sürücüsünü temiz biçimde kapatır."""
        self._shutdown_called = True
        self._stop_monitor.set()
        if self._monitor_thread is not None and self._monitor_thread.is_alive():
            self._monitor_thread.join(timeout=1.0)
        if self._backend is not None:
            try:
                self._backend.close()
            except Exception:
                pass
            self._backend = None
        self._set_state(PlaybackState.STOPPED, {"reason": "shutdown"})


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanım: python -m ib_core.ib_media_engine <ses_dosyasi_yolu>")
        raise SystemExit(1)
    engine = MediaEngine()
    target_path = sys.argv[1]
    if not engine.play_file(target_path):
        print("Ses dosyası oynatılamadı.")
        engine.shutdown()
        raise SystemExit(1)
    track = engine.get_current_track() or {}
    meta: Optional[AudioMetadata] = track.get("metadata")
    print(f"Backend : {engine.get_backend_capabilities().get('name')}")
    if meta:
        print(f"Parça   : {meta.display_title} ({meta.technical_summary})")
    print("Komutlar: [p] Duraklat/Devam, [+/-] Ses, [f/b] ±5 sn, [n] Gece Modu, [q] Çıkış")
    try:
        while True:
            cmd = input(f"[{format_duration(engine.get_position())}/{format_duration(engine.get_duration())}] > ").strip().lower()
            if cmd == "q":
                break
            if cmd == "p":
                engine.toggle_play_pause()
            elif cmd == "+":
                print("Ses:", engine.set_volume(engine.get_volume() + 10))
            elif cmd == "-":
                print("Ses:", engine.set_volume(engine.get_volume() - 10))
            elif cmd == "f":
                engine.seek_relative(5)
            elif cmd == "b":
                engine.seek_relative(-5)
            elif cmd == "n":
                nxt = AudioCeilingProfile.NORMAL if engine.get_ceiling_profile() == AudioCeilingProfile.NIGHT else AudioCeilingProfile.NIGHT
                print("Profil:", engine.set_ceiling_profile(nxt).value)
    finally:
        engine.shutdown()
