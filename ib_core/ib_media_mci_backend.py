"""Saf ctypes (winmm.dll mciSendStringW) tabanlı yedek Windows ses sürücüsü."""

import ctypes
import hashlib
import os
import shutil
import time
from typing import Any, Dict, Optional

from ib_core.ib_logger import get_logger
from ib_core.ib_media_backends import AudioBackend, PlaybackState, _SingleThreadCommandRunner
from ib_core.ib_safety_utils import get_session_preview_dir

_logger = get_logger("ib_media_mci_backend")


class WinMmMciAudioBackend(AudioBackend):
    """Saf ctypes (winmm.dll mciSendStringW) tabanlı yedek Windows ses sürücüsü."""

    def __init__(self, alias: Optional[str] = None):
        """MCI alias ve özel iş parçacıklı komut yürütücüsünü başlatır."""
        if os.name != "nt":
            raise RuntimeError("WinMM MCI sürücüsü yalnızca Windows'ta desteklenir.")
        self._alias = alias or f"ib_audio_{os.getpid()}_{int(time.monotonic() * 1000) % 100000}"
        self._runner = _SingleThreadCommandRunner(init_com=False, name="ib-mci-sta")
        self._winmm = ctypes.WinDLL("winmm", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._winmm.mciSendStringW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
        self._winmm.mciSendStringW.restype = ctypes.c_uint
        self._kernel32.GetShortPathNameW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint]
        self._kernel32.GetShortPathNameW.restype = ctypes.c_uint
        self._is_open = False
        self._temp_copy_path: Optional[str] = None
        self._volume = 80
        self._balance = 0
        self._muted = False
        self._user_stopped = False
        self._was_playing = False
        self._ended_reported = False
        self._last_state = PlaybackState.IDLE

    def _mci(self, command: str) -> tuple:
        """Verilen MCI komutunu çalıştırır ve (hata_kodu, yanıt_metni) döndürür."""
        buf = ctypes.create_unicode_buffer(512)
        err = int(self._winmm.mciSendStringW(command, buf, len(buf), None))
        return err, buf.value.strip()

    def _cleanup_temp_copy(self) -> None:
        """Unicode/uzun yol için oluşturulmuş geçici MCI kopyasını siler."""
        if self._temp_copy_path and os.path.isfile(self._temp_copy_path):
            try:
                os.remove(self._temp_copy_path)
            except OSError:
                pass
        self._temp_copy_path = None

    def _prepare_mci_path(self, file_path: str) -> str:
        """MCI için 8.3 kısa yol veya ASCII güvenli geçici kopya yolu üretir."""
        abs_path = os.path.abspath(file_path)
        short_buf = ctypes.create_unicode_buffer(512)
        res_len = int(self._kernel32.GetShortPathNameW(abs_path, short_buf, len(short_buf)))
        candidate = short_buf.value if 0 < res_len < len(short_buf) else abs_path
        is_ascii = all(ord(ch) < 128 for ch in candidate)
        if is_ascii and '"' not in candidate and len(candidate) <= 240:
            return candidate

        preview_dir = get_session_preview_dir()
        os.makedirs(preview_dir, exist_ok=True)
        ext = os.path.splitext(abs_path)[1].lower() or ".mp3"
        digest = hashlib.sha1(abs_path.encode("utf-8", errors="ignore")).hexdigest()[:12]
        temp_dst = os.path.join(preview_dir, f"mci_{digest}{ext}")
        shutil.copy2(abs_path, temp_dst)
        self._temp_copy_path = temp_dst
        return temp_dst

    def _apply_volume_and_balance(self) -> bool:
        """Ses seviyesi ve sol-sağ kanal dengesini 0..1000 ölçeğinde uygular."""
        if not self._is_open:
            return True
        base = max(0, min(1000, self._volume * 10))
        left_vol = base if self._balance <= 0 else int(base * (100 - self._balance) / 100.0)
        right_vol = base if self._balance >= 0 else int(base * (100 + self._balance) / 100.0)
        err_l, _ = self._mci(f"setaudio {self._alias} left volume to {left_vol}")
        err_r, _ = self._mci(f"setaudio {self._alias} right volume to {right_vol}")
        return err_l == 0 and err_r == 0

    def open_file(self, file_path: str) -> bool:
        """Ses dosyasını MCI mpegvideo sürücüsüyle açar."""
        if not os.path.isfile(file_path):
            self._last_state = PlaybackState.ERROR
            return False

        def _do():
            if self._is_open:
                self._mci(f"close {self._alias}")
                self._is_open = False
            self._cleanup_temp_copy()
            safe_path = self._prepare_mci_path(file_path)
            err, _ = self._mci(f'open "{safe_path}" type mpegvideo alias {self._alias}')
            if err != 0:
                self._last_state = PlaybackState.ERROR
                return False
            self._mci(f"set {self._alias} time format milliseconds")
            self._is_open = True
            self._user_stopped = False
            self._was_playing = False
            self._ended_reported = False
            self._last_state = PlaybackState.STOPPED
            self._apply_volume_and_balance()
            self._mci(f"setaudio {self._alias} {'off' if self._muted else 'on'}")
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception as exc:
            _logger.warning("MCI dosya açma hatası: %s", exc)
            self._last_state = PlaybackState.ERROR
            return False

    def play(self) -> bool:
        """Yüklü MCI ses dosyasını çalmaya başlar."""
        def _do():
            if not self._is_open:
                return False
            self._user_stopped = False
            self._ended_reported = False
            err, _ = self._mci(f"play {self._alias}")
            if err == 0:
                self._was_playing = True
                self._last_state = PlaybackState.PLAYING
                return True
            return False

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def pause(self) -> bool:
        """Çalan MCI oturumunu duraklatır."""
        def _do():
            if not self._is_open:
                return False
            err, _ = self._mci(f"pause {self._alias}")
            if err == 0:
                self._last_state = PlaybackState.PAUSED
                return True
            return False

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def resume(self) -> bool:
        """Duraklatılmış MCI oturumunu devam ettirir."""
        def _do():
            if not self._is_open:
                return False
            err, _ = self._mci(f"resume {self._alias}")
            if err != 0:
                err, _ = self._mci(f"play {self._alias}")
            if err == 0:
                self._was_playing = True
                self._last_state = PlaybackState.PLAYING
                return True
            return False

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def stop(self) -> bool:
        """MCI oturumunu durdurur ve konumu başa sıfırlar."""
        def _do():
            if not self._is_open:
                return False
            self._user_stopped = True
            self._was_playing = False
            self._ended_reported = True
            self._mci(f"stop {self._alias}")
            self._mci(f"seek {self._alias} to start")
            self._last_state = PlaybackState.STOPPED
            return True

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def seek(self, position_sec: float) -> bool:
        """MCI konumunu milisaniye hassasiyetinde günceller."""
        target_ms = max(0, int(float(position_sec or 0.0) * 1000))

        def _do():
            if not self._is_open:
                return False
            _, mode = self._mci(f"status {self._alias} mode")
            cmd = f"play {self._alias} from {target_ms}" if mode == "playing" else f"seek {self._alias} to {target_ms}"
            err, _ = self._mci(cmd)
            self._ended_reported = False
            return err == 0

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def get_position(self) -> float:
        """Güncel MCI konumunu saniye olarak döndürür."""
        def _do():
            if not self._is_open:
                return 0.0
            err, val = self._mci(f"status {self._alias} position")
            return max(0.0, float(val) / 1000.0) if err == 0 and val.isdigit() else 0.0

        try:
            return float(self._runner.call(_do) or 0.0)
        except Exception:
            return 0.0

    def get_duration(self) -> float:
        """Yüklü MCI dosyasının toplam süresini saniye olarak döndürür."""
        def _do():
            if not self._is_open:
                return 0.0
            err, val = self._mci(f"status {self._alias} length")
            return max(0.0, float(val) / 1000.0) if err == 0 and val.isdigit() else 0.0

        try:
            return float(self._runner.call(_do) or 0.0)
        except Exception:
            return 0.0

    def set_volume(self, volume: int) -> bool:
        """Ses seviyesini 0-100 aralığında kaydedip uygular."""
        self._volume = max(0, min(100, int(volume)))
        try:
            return bool(self._runner.call(self._apply_volume_and_balance))
        except Exception:
            return False

    def set_mute(self, muted: bool) -> bool:
        """MCI ses çıkışını kapatır veya açar."""
        self._muted = bool(muted)

        def _do():
            if not self._is_open:
                return True
            err, _ = self._mci(f"setaudio {self._alias} {'off' if self._muted else 'on'}")
            return err == 0

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def set_rate(self, rate: float) -> bool:
        """MCI oynatma hızını 500..2000 aralığında ayarlamayı dener."""
        speed = max(500, min(2000, int(float(rate) * 1000)))

        def _do():
            if not self._is_open:
                return False
            err, _ = self._mci(f"set {self._alias} speed {speed}")
            return err == 0

        try:
            return bool(self._runner.call(_do))
        except Exception:
            return False

    def set_balance(self, balance: int) -> bool:
        """Sol-sağ kanal dengesini -100..+100 aralığında kaydedip uygular."""
        self._balance = max(-100, min(100, int(balance)))
        try:
            return bool(self._runner.call(self._apply_volume_and_balance))
        except Exception:
            return False

    def get_state(self) -> PlaybackState:
        """MCI mode yanıtını PlaybackState değerine çevirir."""
        def _do():
            if not self._is_open:
                return self._last_state
            err, mode = self._mci(f"status {self._alias} mode")
            if err != 0:
                return self._last_state
            if mode == "playing":
                self._was_playing = True
                self._last_state = PlaybackState.PLAYING
            elif mode == "paused":
                self._last_state = PlaybackState.PAUSED
            elif mode == "stopped":
                self._last_state = PlaybackState.STOPPED
            return self._last_state

        try:
            return self._runner.call(_do)
        except Exception:
            return self._last_state

    def is_track_ended(self) -> bool:
        """Parça doğal olarak tamamlandığında bir kez True döndürür."""
        def _do():
            if not self._is_open or self._ended_reported or self._user_stopped or not self._was_playing:
                return False
            err, mode = self._mci(f"status {self._alias} mode")
            if err == 0 and mode == "stopped":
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
        """WinMM MCI sürücüsünün yeteneklerini döndürür."""
        return {"name": "winmm_mci", "rate": True, "balance": True, "dsp_eq": False, "boost": False}

    def close(self) -> None:
        """MCI alias oturumunu ve geçici dosyayı serbest bırakır."""
        def _do():
            if self._is_open:
                self._mci(f"close {self._alias}")
                self._is_open = False
            self._cleanup_temp_copy()

        try:
            self._runner.call(_do, timeout=2.0)
        except Exception:
            pass
        self._runner.shutdown()
