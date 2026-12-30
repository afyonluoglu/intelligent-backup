"""Ses motoru için şarkı kuyruğu (Up Next), karıştırma seçimi ve aktif parça takip Mixin'i."""

import os
import random
from typing import Callable, List, Optional

from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_types import AudioQueueItem


class MediaQueueMixin:
    """MediaEngine için kuyruk yönetimi, rastgele çalınmamış seçim ve aktif satır takibini sağlar."""

    def _init_queue_state(self, rng: Optional[random.Random] = None) -> None:
        """Kuyruk listesi, rastgele üretici, karıştırma sağlayıcısı ve aktif öğe alanlarını başlatır."""
        self._queue: List[AudioQueueItem] = []
        self._queue_rng: random.Random = rng or random.Random()
        self._queue_shuffle_provider: Optional[Callable[[], bool]] = None
        self._active_queue_item: Optional[AudioQueueItem] = None

    def set_queue_shuffle_provider(self, provider: Optional[Callable[[], bool]]) -> None:
        """Kuyruktan sonraki parça seçilirken karıştırma durumunu bildirecek sağlayıcıyı kaydeder."""
        with self._lock:
            self._queue_shuffle_provider = provider

    def is_queue_shuffle_enabled(self) -> bool:
        """Kayıtlı sağlayıcı üzerinden karıştırma (Shuffle) modunun açık olup olmadığını döndürür."""
        with self._lock:
            provider = self._queue_shuffle_provider
        if provider is None:
            return False
        try:
            return bool(provider())
        except Exception:
            return False

    def set_active_queue_item(self, item: Optional[AudioQueueItem]) -> None:
        """Şu anda oynatılan kuyruk öğesini arayüzde vurgulamak üzere işaretler."""
        with self._lock:
            self._active_queue_item = item

    @staticmethod
    def _queue_item_matches_track(item: AudioQueueItem, file_path: str, display_name: str) -> bool:
        """Bir kuyruk öğesinin verilen dosya yolu veya görünen adla eşleşip eşleşmediğini kontrol eder."""
        if item.file_path and file_path:
            return os.path.normcase(os.path.abspath(item.file_path)) == os.path.normcase(os.path.abspath(file_path))
        clean_name = str(display_name or "").strip().lower()
        return bool(item.label and clean_name and item.label.strip().lower() == clean_name)

    def get_active_queue_index(self) -> Optional[int]:
        """O anda PLAYING durumundaki aktif kuyruk satırının 0-tabanlı indeksini döndürür."""
        with self._lock:
            if self._state != PlaybackState.PLAYING or not self._queue:
                return None
            if self._active_queue_item is not None:
                for idx, item in enumerate(self._queue):
                    if item is self._active_queue_item:
                        return idx
            cur = self._current_track or {}
            cur_path = str(cur.get("file_path") or "")
            cur_name = str(cur.get("display_name") or "")
            first_match: Optional[int] = None
            for idx, item in enumerate(self._queue):
                if self._queue_item_matches_track(item, cur_path, cur_name):
                    if item.played:
                        return idx
                    if first_match is None:
                        first_match = idx
            return first_match

    # --- Şarkı Kuyruğu (Up Next Queue) ---

    def enqueue(self, item: AudioQueueItem) -> int:
        """Tek bir ses dosyasını şarkı kuyruğunun sonuna ekler ve yeni uzunluğu döndürür."""
        with self._lock:
            self._queue.append(item)
            size = len(self._queue)
        self._emit("queue_changed", {"size": size})
        return size

    def enqueue_many(self, items: List[AudioQueueItem]) -> int:
        """Birden fazla ses dosyasını sırayla şarkı kuyruğunun sonuna ekler."""
        with self._lock:
            self._queue.extend(items)
            size = len(self._queue)
        self._emit("queue_changed", {"size": size})
        return size

    def get_queue(self) -> List[AudioQueueItem]:
        """Güncel şarkı kuyruğunun kopyasını döndürür."""
        with self._lock:
            return list(self._queue)

    def reorder_queue(self, from_idx: int, to_idx: int) -> bool:
        """Kuyruktaki bir parçayı sürükle-bırak için yeni indeksine taşır."""
        with self._lock:
            n = len(self._queue)
            if not (0 <= from_idx < n) or not (0 <= to_idx < n):
                return False
            if from_idx == to_idx:
                return True
            item = self._queue.pop(from_idx)
            self._queue.insert(to_idx, item)
            size = len(self._queue)
        self._emit("queue_changed", {"size": size})
        return True

    def remove_from_queue(self, idx: int) -> Optional[AudioQueueItem]:
        """Belirtilen indeksteki şarkıyı kuyruktan kaldırır ve döndürür."""
        with self._lock:
            if not (0 <= idx < len(self._queue)):
                return None
            removed = self._queue.pop(idx)
            if removed is self._active_queue_item:
                self._active_queue_item = None
            size = len(self._queue)
        self._emit("queue_changed", {"size": size})
        return removed

    def clear_queue(self) -> int:
        """Şarkı kuyruğunu tamamen temizler ve silinen öğe sayısını döndürür."""
        with self._lock:
            count = len(self._queue)
            self._queue.clear()
            self._active_queue_item = None
        if count > 0:
            self._emit("queue_changed", {"size": 0})
        return count

    def get_unplayed_queue_count(self) -> int:
        """Kuyrukta henüz çalınmamış (bekleyen) şarkı sayısını döndürür."""
        with self._lock:
            return sum(1 for it in self._queue if not it.played)

    def mark_queue_item_played(self, idx: int, played: bool = True) -> Optional[AudioQueueItem]:
        """Belirtilen kuyruk öğesini silmeden çalındı/bekliyor olarak işaretler ve döndürür."""
        with self._lock:
            if not (0 <= idx < len(self._queue)):
                return None
            item = self._queue[idx]
            item.played = bool(played)
        self._emit("queue_changed", {"size": len(self._queue)})
        return item

    def pop_next_queued(self, shuffle: Optional[bool] = None) -> Optional[AudioQueueItem]:
        """Kuyruktaki henüz çalınmamış ilk veya rastgele şarkıyı çalındı işaretleyip döndürür."""
        use_shuffle = self.is_queue_shuffle_enabled() if shuffle is None else bool(shuffle)
        target = None
        size = 0
        with self._lock:
            unplayed_indices = [idx for idx, item in enumerate(self._queue) if not item.played]
            if unplayed_indices:
                chosen_idx = (
                    self._queue_rng.choice(unplayed_indices)
                    if use_shuffle
                    else unplayed_indices[0]
                )
                target = self._queue[chosen_idx]
                target.played = True
                self._active_queue_item = target
                size = len(self._queue)
        if target is not None:
            self._emit("queue_changed", {"size": size})
        return target
