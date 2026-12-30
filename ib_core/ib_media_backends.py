"""Sıfır harici medya kütüphaneli Windows ses motoru sürücü arayüzü ve fabrika modülü."""

from abc import ABC, abstractmethod
from enum import Enum
import queue
import threading
from typing import Any, Callable, Dict, Optional

from ib_core.ib_logger import get_logger

_logger = get_logger("ib_media_backends")


class PlaybackState(str, Enum):
    """Ses motoru oynatma durumlarını temsil eden standart durum makinesi."""

    IDLE = "idle"
    LOADING = "loading"
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class AudioBackend(ABC):
    """Ses oynatma sürücüleri için soyut arayüz; ileride DSP/EQ eklentilerinin bağlanmasını sağlar."""

    @abstractmethod
    def open_file(self, file_path: str) -> bool:
        """Verilen yerel ses dosyasını oynatmaya hazırlar."""

    @abstractmethod
    def play(self) -> bool:
        """Yüklenmiş ses dosyasını çalmaya başlar."""

    @abstractmethod
    def pause(self) -> bool:
        """Çalan sesi geçici olarak duraklatır."""

    @abstractmethod
    def resume(self) -> bool:
        """Duraklatılmış sesi kaldığı yerden devam ettirir."""

    @abstractmethod
    def stop(self) -> bool:
        """Oynatmayı durdurur ve konumu başa sıfırlar."""

    @abstractmethod
    def seek(self, position_sec: float) -> bool:
        """Oynatma konumunu saniye cinsinden belirtilen noktaya taşır."""

    @abstractmethod
    def get_position(self) -> float:
        """Güncel oynatma konumunu saniye cinsinden döndürür."""

    @abstractmethod
    def get_duration(self) -> float:
        """Yüklü parçanın toplam süresini saniye cinsinden döndürür."""

    @abstractmethod
    def set_volume(self, volume: int) -> bool:
        """Ses seviyesini 0-100 aralığında ayarlar."""

    @abstractmethod
    def set_mute(self, muted: bool) -> bool:
        """Sesin sessize alınma durumunu günceller."""

    @abstractmethod
    def set_rate(self, rate: float) -> bool:
        """Oynatma hızını (0.5x - 2.0x) ayarlar; desteklenmiyorsa False döndürür."""

    @abstractmethod
    def set_balance(self, balance: int) -> bool:
        """Sol-sağ kanal dengesini -100 (tam sol) ile +100 (tam sağ) arasında ayarlar."""

    @abstractmethod
    def get_state(self) -> PlaybackState:
        """Sürücünün güncel PlaybackState durumunu döndürür."""

    @abstractmethod
    def is_track_ended(self) -> bool:
        """Parça doğal olarak sona erdiyse bir kez True döndürür."""

    @abstractmethod
    def capabilities(self) -> Dict[str, Any]:
        """Sürücü yetenek sözlüğünü döndürür."""

    @abstractmethod
    def close(self) -> None:
        """Sürücünün tuttuğu sistem ve COM kaynaklarını serbest bırakır."""


class _SingleThreadCommandRunner:
    """COM STA ve Windows MCI thread-affinity gereksinimleri için tek iş parçacıklı komut yürütücü."""

    def __init__(self, init_com: bool = False, name: str = "ib-media-sta"):
        """Arka plan daemon iş parçacığını başlatır ve isteğe bağlı COM STA oturumu açar."""
        self._init_com = bool(init_com)
        self._tasks: "queue.Queue[Optional[tuple]]" = queue.Queue()
        self._closed = False
        self._thread = threading.Thread(target=self._loop, name=name, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        """Kuyruğa gönderilen çağrıları aynı iş parçacığında sırayla çalıştırır ve COM mesajlarını pompalar."""
        com_inited = False
        pump_fn = None
        if self._init_com:
            try:
                import pythoncom
                pythoncom.CoInitialize()
                com_inited = True
                pump_fn = pythoncom.PumpWaitingMessages
            except Exception as exc:
                _logger.warning("COM STA başlatılamadı: %s", exc)
        try:
            while True:
                if pump_fn is not None:
                    try:
                        item = self._tasks.get(timeout=0.02)
                    except queue.Empty:
                        try:
                            pump_fn()
                        except Exception:
                            pass
                        continue
                else:
                    item = self._tasks.get()
                if item is None:
                    break
                fn, done_event, box = item
                try:
                    box["value"] = fn()
                except Exception as exc:
                    box["error"] = exc
                finally:
                    done_event.set()
                if pump_fn is not None:
                    try:
                        pump_fn()
                    except Exception:
                        pass
        finally:
            if com_inited:
                try:
                    import pythoncom
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

    def call(self, fn: Callable[[], Any], timeout: float = 5.0) -> Any:
        """Verilen fonksiyonu sahip iş parçacığında çalıştırır ve sonucunu döndürür."""
        if self._closed:
            raise RuntimeError("Komut yürütücü kapatılmış.")
        if threading.current_thread() is self._thread:
            return fn()
        done = threading.Event()
        box: Dict[str, Any] = {}
        self._tasks.put((fn, done, box))
        if not done.wait(timeout=timeout):
            _logger.warning("Ses motoru komutu zaman aşımına uğradı (%s, %.1fs).", self._thread.name, timeout)
            raise TimeoutError("Ses motoru komutu zaman aşımına uğradı.")
        if "error" in box:
            raise box["error"]
        return box.get("value")

    def shutdown(self, timeout: float = 2.0) -> None:
        """Komut kuyruğunu sonlandırır ve arka plan iş parçacığını kapatır."""
        if self._closed:
            return
        self._closed = True
        self._tasks.put(None)
        if threading.current_thread() is not self._thread:
            self._thread.join(timeout=timeout)


def __getattr__(name: str) -> Any:
    """WmpComAudioBackend ve WinMmMciAudioBackend sınıflarını döngüsel import olmadan tembel döndürür."""
    if name == "WmpComAudioBackend":
        from ib_core.ib_media_wmp_backend import WmpComAudioBackend
        return WmpComAudioBackend
    if name == "WinMmMciAudioBackend":
        from ib_core.ib_media_mci_backend import WinMmMciAudioBackend
        return WinMmMciAudioBackend
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def create_default_audio_backend() -> AudioBackend:
    """Önce WMPlayer.OCX COM sürücüsünü, başarısız olursa WinMM MCI yedek sürücüsünü döndürür."""
    try:
        from ib_core.ib_media_wmp_backend import WmpComAudioBackend
        return WmpComAudioBackend()
    except Exception as exc:
        _logger.warning("WMP COM sürücüsü başlatılamadı, WinMM MCI kullanılacak: %s", exc)
        from ib_core.ib_media_mci_backend import WinMmMciAudioBackend
        return WinMmMciAudioBackend()
