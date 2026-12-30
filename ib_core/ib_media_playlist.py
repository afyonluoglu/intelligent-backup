"""Klasör çalma listesi, Türkçe arama, Repeat (Off/One/All) ve geçmiş yığınlı Shuffle yöneticisi."""

from enum import Enum
import random
import threading
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from ib_core.ib_media_engine import AudioQueueItem
from ib_core.ib_menu_catalog import fold_turkish_search


class RepeatMode(str, Enum):
    """Çalma listesi tekrar modları."""

    OFF = "off"
    ONE = "one"
    ALL = "all"


_REPEAT_CYCLE = (RepeatMode.OFF, RepeatMode.ONE, RepeatMode.ALL)
_MAX_HISTORY = 200


class MediaPlaylistManager:
    """Açılan klasördeki ses dosyalarını sıralı, aramalı, tekrarlı ve karıştırmalı yöneten sınıf."""

    def __init__(self, rng: Optional[random.Random] = None):
        """Boş çalma listesi yöneticisini başlatır."""
        self._lock = threading.RLock()
        self._rng = rng or random.Random()
        self._items: List[AudioQueueItem] = []
        self._current_idx = -1
        self._repeat = RepeatMode.OFF
        self._shuffle = False
        self._history: List[int] = []
        self._played_in_shuffle: Set[int] = set()
        self._listeners: List[Callable[[str, Dict[str, Any]], None]] = []

    def add_listener(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        """Çalma listesi ve mod değişikliklerini dinleyecek geri çağrı ekler."""
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        """Kayıtlı dinleyiciyi kaldırır."""
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def _emit(self, event_name: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """Kayıtlı dinleyicilere güvenli biçimde olay yayınlar."""
        with self._lock:
            listeners = list(self._listeners)
        data = dict(payload or {})
        for cb in listeners:
            try:
                cb(event_name, data)
            except Exception:
                pass

    @staticmethod
    def _items_match(left: AudioQueueItem, right: AudioQueueItem) -> bool:
        """İki AudioQueueItem kaydının aynı ses dosyasına işaret edip etmediğini kontrol eder."""
        if left.file_path and right.file_path:
            return left.file_path.lower() == right.file_path.lower()
        return bool(left.label and right.label and left.label.lower() == right.label.lower())

    def load_from_items(
        self,
        items: List[AudioQueueItem],
        active_item: Optional[AudioQueueItem] = None,
    ) -> int:
        """Klasördeki ses öğelerini çalma listesine yükler ve aktif parçayı işaretler."""
        with self._lock:
            self._items = list(items or [])
            self._history.clear()
            self._played_in_shuffle.clear()
            self._current_idx = -1
            if active_item is not None:
                for idx, candidate in enumerate(self._items):
                    if self._items_match(candidate, active_item):
                        self._current_idx = idx
                        break
                if self._current_idx < 0:
                    self._items.insert(0, active_item)
                    self._current_idx = 0
                self._played_in_shuffle.add(self._current_idx)
            count = len(self._items)
            cur = self._current_idx
        self._emit("playlist_changed", {"count": count, "current_idx": cur})
        return count

    def get_items(self) -> List[AudioQueueItem]:
        """Çalma listesindeki tüm öğelerin kopyasını döndürür."""
        with self._lock:
            return list(self._items)

    def get_current_index(self) -> int:
        """Aktif parçanın listedeki 0-tabanlı indeksini döndürür."""
        with self._lock:
            return self._current_idx

    def get_current_item(self) -> Optional[AudioQueueItem]:
        """Aktif AudioQueueItem kaydını döndürür."""
        with self._lock:
            if 0 <= self._current_idx < len(self._items):
                return self._items[self._current_idx]
            return None

    def set_current_index(self, idx: int, record_history: bool = True) -> Optional[AudioQueueItem]:
        """Aktif parçayı verilen indekse taşır ve isteğe bağlı olarak geçmiş yığınına ekler."""
        with self._lock:
            if not (0 <= idx < len(self._items)):
                return None
            if record_history and 0 <= self._current_idx < len(self._items) and self._current_idx != idx:
                self._history.append(self._current_idx)
                if len(self._history) > _MAX_HISTORY:
                    self._history.pop(0)
            self._current_idx = idx
            self._played_in_shuffle.add(idx)
            item = self._items[idx]
            count = len(self._items)
        self._emit("playlist_changed", {"count": count, "current_idx": idx})
        return item

    def filter_items(self, query: str) -> List[Tuple[int, AudioQueueItem]]:
        """Türkçe büyük/küçük harf duyarsız arama ile (orijinal_indeks, öğe) eşleşmelerini döndürür."""
        needle = fold_turkish_search(query)
        with self._lock:
            if not needle:
                return list(enumerate(self._items))
            return [
                (idx, it)
                for idx, it in enumerate(self._items)
                if needle in fold_turkish_search(it.label)
            ]

    def get_repeat_mode(self) -> RepeatMode:
        """Aktif tekrar modunu döndürür."""
        with self._lock:
            return self._repeat

    def set_repeat_mode(self, mode: Any) -> RepeatMode:
        """Tekrar modunu (off/one/all) ayarlar."""
        resolved = mode if isinstance(mode, RepeatMode) else RepeatMode(str(mode).lower())
        with self._lock:
            self._repeat = resolved
            shuffle = self._shuffle
        self._emit("mode_changed", {"repeat": resolved.value, "shuffle": shuffle})
        return resolved

    def cycle_repeat_mode(self) -> RepeatMode:
        """Tekrar modunu OFF -> ONE -> ALL -> OFF sırasıyla değiştirir."""
        with self._lock:
            idx = _REPEAT_CYCLE.index(self._repeat)
            nxt = _REPEAT_CYCLE[(idx + 1) % len(_REPEAT_CYCLE)]
            self._repeat = nxt
            shuffle = self._shuffle
        self._emit("mode_changed", {"repeat": nxt.value, "shuffle": shuffle})
        return nxt

    def is_shuffle(self) -> bool:
        """Karıştırma (Shuffle) modunun açık olup olmadığını döndürür."""
        with self._lock:
            return self._shuffle

    def set_shuffle(self, enabled: bool) -> bool:
        """Karıştırma modunu açıp kapatır."""
        with self._lock:
            self._shuffle = bool(enabled)
            self._played_in_shuffle.clear()
            if 0 <= self._current_idx < len(self._items):
                self._played_in_shuffle.add(self._current_idx)
            repeat = self._repeat
        self._emit("mode_changed", {"repeat": repeat.value, "shuffle": bool(enabled)})
        return bool(enabled)

    def toggle_shuffle(self) -> bool:
        """Karıştırma modunu tersine çevirir."""
        return self.set_shuffle(not self.is_shuffle())

    def mark_items_played(self, items: Iterable[AudioQueueItem]) -> None:
        """Verilen ses öğeleriyle eşleşen çalma listesi satırlarını karıştırmada çalındı işaretler."""
        with self._lock:
            for target in items or ():
                if target is None:
                    continue
                for idx, candidate in enumerate(self._items):
                    if self._items_match(candidate, target):
                        self._played_in_shuffle.add(idx)

    def _pick_shuffle_next(self, allow_reset: bool) -> Optional[int]:
        """Karıştırma modunda henüz çalınmamış rastgele bir parça indeksi seçer."""
        total = len(self._items)
        if total == 0:
            return None
        if total == 1:
            return 0 if allow_reset else None
        remaining = [i for i in range(total) if i not in self._played_in_shuffle and i != self._current_idx]
        if not remaining:
            if not allow_reset:
                return None
            self._played_in_shuffle.clear()
            remaining = [i for i in range(total) if i != self._current_idx]
        return self._rng.choice(remaining) if remaining else None

    def next_item(self, from_track_end: bool = False, player_open: bool = False) -> Optional[AudioQueueItem]:
        """Parça bitişinde veya kullanıcı 'Sonraki' dediğinde sıradaki ses öğesini seçer."""
        with self._lock:
            total = len(self._items)
            if total == 0:
                return None
            if from_track_end:
                if self._repeat == RepeatMode.ONE and 0 <= self._current_idx < total:
                    return self._items[self._current_idx]
                if not player_open and self._repeat == RepeatMode.OFF:
                    return None
                if self._shuffle:
                    target_idx = self._pick_shuffle_next(allow_reset=False)
                else:
                    nxt = self._current_idx + 1
                    if nxt < total:
                        target_idx = nxt
                    elif self._repeat == RepeatMode.ALL:
                        target_idx = 0
                    else:
                        target_idx = None
            else:
                if self._shuffle:
                    target_idx = self._pick_shuffle_next(allow_reset=False)
                else:
                    nxt = self._current_idx + 1
                    if nxt < total:
                        target_idx = nxt
                    elif self._repeat == RepeatMode.ALL:
                        target_idx = 0
                    else:
                        target_idx = None

        if target_idx is None:
            return None
        return self.set_current_index(target_idx, record_history=True)

    def prev_item(self) -> Optional[AudioQueueItem]:
        """Geçmiş yığınındaki gerçek önceki parçaya veya bir önceki liste öğesine döner."""
        with self._lock:
            total = len(self._items)
            if total == 0:
                return None
            while self._history:
                hist_idx = self._history.pop()
                if 0 <= hist_idx < total:
                    target_idx = hist_idx
                    break
            else:
                prev_idx = self._current_idx - 1
                if prev_idx >= 0:
                    target_idx = prev_idx
                elif self._repeat == RepeatMode.ALL:
                    target_idx = total - 1
                else:
                    target_idx = 0
        return self.set_current_index(target_idx, record_history=False)
