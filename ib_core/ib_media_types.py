"""Intelligent Backup medya modülü veri tipleri, ses tavan profilleri ve MTP kaynak çözümleyicisi."""

from dataclasses import dataclass
from enum import Enum
import os
import threading
from typing import Any, Callable, Dict, List, Optional

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import get_session_preview_dir


class AudioCeilingProfile(str, Enum):
    """Harici DSP olmadan güvenli ve konforlu dinleme için ses tavan profilleri."""

    NORMAL = "normal"
    SOFT = "soft"
    NIGHT = "night"


CEILING_RATIOS: Dict[AudioCeilingProfile, float] = {
    AudioCeilingProfile.NORMAL: 1.00,
    AudioCeilingProfile.SOFT: 0.70,
    AudioCeilingProfile.NIGHT: 0.45,
}


@dataclass
class AudioQueueItem:
    """Şarkı kuyruğunda (Up Next) tutulan yerel veya MTP tabanlı tek bir ses dosyası kaydı."""

    file_path: str = ""
    display_name: str = ""
    device: Optional[Dict[str, Any]] = None
    folder_parts: Optional[List[str]] = None
    item_meta: Optional[Dict[str, Any]] = None
    played: bool = False

    @property
    def is_mtp(self) -> bool:
        """Öğe yerel diskte olmayıp MTP cihazından çözümlenecekse True döndürür."""
        return not bool(self.file_path) and bool(self.device and self.folder_parts)

    @property
    def label(self) -> str:
        """Kuyruk ve bildirimlerde gösterilecek parça adını döndürür."""
        if self.display_name:
            return self.display_name
        if self.file_path:
            return os.path.basename(self.file_path)
        return "Ses Dosyası"


def resolve_audio_source_async(
    file_name: str,
    local_path: Optional[str] = None,
    device: Optional[Dict[str, Any]] = None,
    folder_parts: Optional[List[str]] = None,
    preview_dir: Optional[str] = None,
    on_success: Optional[Callable[[str], None]] = None,
    on_error: Optional[Callable[[Exception], None]] = None,
    timeout_sec: float = 15.0,
) -> Optional[threading.Thread]:
    """Yerel dosyayı anında döndürür; MTP dosyasını arka planda geçici klasöre kopyalayıp bildirir."""
    if local_path and os.path.isfile(local_path):
        if on_success:
            on_success(os.path.abspath(local_path))
        return None

    if not device or not folder_parts:
        if on_error:
            on_error(FileNotFoundError(f"Ses dosyası bulunamadı: {file_name}"))
        return None

    dev_snap = dict(device)
    parts_snap = list(folder_parts)
    dst_dir = preview_dir or get_session_preview_dir()

    def _worker() -> None:
        try:
            dest = MTPService.fetch_item_to_temp(
                dev_snap, parts_snap, file_name, dst_dir,
                timeout_sec=timeout_sec, poll_interval=0.15,
            )
            if on_success:
                on_success(dest)
        except Exception as exc:
            if on_error:
                on_error(exc)

    thread = threading.Thread(target=_worker, name="ib-media-mtp-fetch", daemon=True)
    thread.start()
    return thread
