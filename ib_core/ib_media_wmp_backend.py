"""Windows yerleşik WMPlayer.OCX COM bileşeni tabanlı birincil ses oynatma sürücüsü."""

import os
import time
from typing import Any, Dict

from ib_core.ib_logger import get_logger
from ib_core.ib_media_backends import AudioBackend, PlaybackState, _SingleThreadCommandRunner

_logger = get_logger("ib_media_wmp_backend")


class WmpComAudioBackend(AudioBackend):
    """Windows yerleşik WMPlayer.OCX COM bileşeni tabanlı birincil ses oynatma sürücüsü."""

    def __init__(self):
        """WMPlayer.OCX COM nesnesini özel bir STA iş parçacığında başlatır."""
        self._runner = _SingleThreadCommandRunner(init_com=True, name="ib-wmp-sta")
        self._player = None
        self._user_stopped = False
        self._was_playing = False
        self._ended_reported = False
        self._last_state = PlaybackState.IDLE
        try:
            self._runner.call(self._init_player)
        except Exception:
            self._runner.shutdown()
            raise

    def _init_player(self) -> None:
        """STA iş parçacığı içinde WMPlayer.OCX nesnesini yapılandırır."""
        import win32com.client
        player = win32com.client.Dispatch("WMPlayer.OCX")
        player.settings.autoStart = False
        player.settings.enableErrorDialogs = False
        self._player = player

    def _map_play_state(self, raw_state: int) -> PlaybackState:
        """WMP playState tam sayı kodunu PlaybackState değerine çevirir."""
        if raw_state == 3:
            return PlaybackState.PLAYING
        if raw_state == 2:
            return PlaybackState.PAUSED
        if raw_state in (6, 9):
            return PlaybackState.LOADING
        if raw_state in (1, 8, 10):
            return PlaybackState.STOPPED
        return PlaybackState.IDLE

    def open_file(self, file_path: str) -> bool:
        """Yerel ses dosyasını mutlak yolla WMP nesnesine yükler."""
        abs_path = os.path.abspath(file_path)
        if not os.path.isfile(abs_path):
            self._last_state = PlaybackState.ERROR
            return False

        def _do():
            if self._player is None:
                return False
            self._player.controls.stop()
            self._player.URL = abs_path
            self._user_stopped = False
            self._was_playing = False
            self._ended_reported = False
            self._last_state = PlaybackState.STOPPED
            try:
                import pythoncom
                pythoncom.PumpWaitingMessages()
            except Exception:
                pass
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("WMP dosya açma hatası: %s", exc)
            self._last_state = PlaybackState.ERROR
            return False

    def play(self) -> bool:
        """Yüklü parçayı çalmaya başlatır."""
        def _do():
            if self._player is None:
                return False
            self._user_stopped = False
            self._ended_reported = False
            self._player.controls.play()
            self._last_state = PlaybackState.PLAYING
            try:
                import pythoncom
                pythoncom.PumpWaitingMessages()
            except Exception:
                pass
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("WMP play hatası: %s", exc)
            self._last_state = PlaybackState.ERROR
            return False

    def pause(self) -> bool:
        """Çalan parçayı duraklatır."""
        def _do():
            if self._player is None:
                return False
            self._player.controls.pause()
            self._last_state = PlaybackState.PAUSED
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("WMP pause hatası: %s", exc)
            return False

    def resume(self) -> bool:
        """Duraklatılmış parçayı devam ettirir."""
        return self.play()

    def stop(self) -> bool:
        """Çalmayı durdurur ve kullanıcı durdurması olarak işaretler."""
        def _do():
            if self._player is None:
                return False
            self._user_stopped = True
            self._was_playing = False
            self._ended_reported = True
            self._player.controls.stop()
            self._last_state = PlaybackState.STOPPED
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("WMP stop hatası: %s", exc)
            return False

    def seek(self, position_sec: float) -> bool:
        """Oynatma konumunu verilen saniyeye taşır."""
        target = max(0.0, float(position_sec or 0.0))

        def _do():
            if self._player is None:
                return False
            self._player.controls.currentPosition = target
            self._ended_reported = False
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("WMP seek hatası: %s", exc)
            return False

    def get_position(self) -> float:
        """Güncel oynatma konumunu saniye olarak döndürür."""
        def _do():
            if self._player is None:
                return 0.0
            return max(0.0, float(getattr(self._player.controls, "currentPosition", 0.0) or 0.0))

        try:
            return float(self._runner.call(_do) or 0.0)
        except Exception:
            return 0.0

    def get_duration(self) -> float:
        """Yüklü parçanın toplam süresini saniye olarak döndürür."""
        def _do():
            if self._player is None:
                return 0.0
            media = getattr(self._player, "currentMedia", None)
            if media is None:
                return 0.0
            return max(0.0, float(getattr(media, "duration", 0.0) or 0.0))

        try:
            return float(self._runner.call(_do) or 0.0)
        except Exception:
            return 0.0

    def set_volume(self, volume: int) -> bool:
        """Ses seviyesini 0-100 aralığında WMP'ye uygular."""
        vol = max(0, min(100, int(volume)))

        def _do():
            if self._player is None:
                return False
            self._player.settings.volume = vol
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def set_mute(self, muted: bool) -> bool:
        """WMP sessize alma durumunu ayarlar."""
        flag = bool(muted)

        def _do():
            if self._player is None:
                return False
            self._player.settings.mute = flag
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def set_rate(self, rate: float) -> bool:
        """Oynatma hızını 0.5-2.0 aralığında ayarlar ve COM mesajlarını pompalayarak sonucu doğrular."""
        clamped = max(0.5, min(2.0, float(rate)))

        def _do():
            if self._player is None:
                return False
            try:
                raw_st = int(getattr(self._player, "playState", 0) or 0)
                if raw_st == 3 and not bool(self._player.settings.isAvailable("Rate")):
                    return False
            except Exception:
                pass
            self._player.settings.rate = clamped
            try:
                import pythoncom
                pump_fn = pythoncom.PumpWaitingMessages
            except Exception:
                pump_fn = None
            if pump_fn is not None:
                try:
                    pump_fn()
                except Exception:
                    pass
            applied = float(getattr(self._player.settings, "rate", clamped) or clamped)
            for _ in range(8):
                if abs(applied - clamped) < 0.06:
                    return True
                time.sleep(0.015)
                if pump_fn is not None:
                    try:
                        pump_fn()
                    except Exception:
                        pass
                applied = float(getattr(self._player.settings, "rate", clamped) or clamped)
            return abs(applied - clamped) < 0.06

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def set_balance(self, balance: int) -> bool:
        """Sol-sağ kanal dengesini -100..+100 aralığında ayarlar."""
        bal = max(-100, min(100, int(balance)))

        def _do():
            if self._player is None:
                return False
            self._player.settings.balance = bal
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def get_state(self) -> PlaybackState:
        """WMP playState değerini okuyarak güncel durumu döndürür."""
        def _do():
            if self._player is None:
                return PlaybackState.IDLE
            try:
                import pythoncom
                pythoncom.PumpWaitingMessages()
            except Exception:
                pass
            raw = int(getattr(self._player, "playState", 0) or 0)
            if raw == 3:
                self._was_playing = True
            st = self._map_play_state(raw)
            self._last_state = st
            return st

        try:
            return self._runner.call(_do)
        except Exception:
            return self._last_state

    def is_track_ended(self) -> bool:
        """Parça doğal olarak tamamlandığında bir kez True döndürür."""
        def _do():
            if self._player is None or self._ended_reported or self._user_stopped:
                return False
            try:
                import pythoncom
                pythoncom.PumpWaitingMessages()
            except Exception:
                pass
            raw = int(getattr(self._player, "playState", 0) or 0)
            if raw == 3:
                self._was_playing = True
                return False
            if raw == 8 or (self._was_playing and raw == 1):
                self._ended_reported = True
                self._was_playing = False
                self._last_state = PlaybackState.STOPPED
                return True
            return False

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def capabilities(self) -> Dict[str, Any]:
        """WMP COM sürücüsünün yeteneklerini döndürür."""
        return {"name": "wmp_com", "rate": True, "balance": True, "dsp_eq": False, "boost": False}

    def close(self) -> None:
        """WMP COM nesnesini ve STA iş parçacığını temiz şekilde kapatır."""
        def _do():
            if self._player is not None:
                try:
                    self._player.controls.stop()
                except Exception:
                    pass
                try:
                    self._player.close()
                except Exception:
                    pass
                self._player = None

        try:
            self._runner.call(_do, timeout=2.0)
        except Exception:
            pass
        self._runner.shutdown()
