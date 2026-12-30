"""Ses oynatıcı tercihlerini ve uzun ses kayıtları için kaldığı yerden devam konumlarını SQLite'ta saklar."""

import json
import os
import time
from typing import Any, Dict, List, Optional

MEDIA_PREFS_KEY = "media_player_prefs"
MEDIA_RESUME_KEY = "media_resume_positions"
MEDIA_SESSION_KEY = "media_player_session"
RESUME_MIN_DURATION_SEC = 0.0
RESUME_MIN_START_SEC = 1.0
RESUME_END_MARGIN_SEC = 5.0
RESUME_MAX_ENTRIES = 50


def _effective_end_margin(duration_sec: float) -> float:
    """Parça uzunluğuna göre sona yakın kabul edilecek dinamik payı (saniye) döndürür."""
    dur = float(duration_sec or 0.0)
    if dur <= 0:
        return 0.0
    return min(RESUME_END_MARGIN_SEC, max(1.0, dur * 0.05))

DEFAULT_MEDIA_PREFS: Dict[str, Any] = {
    "volume": 80,
    "muted": False,
    "repeat": "off",
    "shuffle": False,
    "ceiling": "normal",
    "balance": 0,
    "compact_mode": False,
    "always_on_top": False,
    "stop_on_close": False,
    "win_x": None,
    "win_y": None,
    "win_w": 560,
    "win_h": None,
    "win_h_expanded": None,
    "drawer_open": False,
}

_VALID_REPEATS = frozenset({"off", "one", "all"})
_VALID_CEILINGS = frozenset({"normal", "soft", "night"})


def _normalize_prefs(raw: Any) -> Dict[str, Any]:
    """Ham tercih sözlüğünü varsayılanlarla birleştirip güvenli aralıklara kırpar."""
    out = dict(DEFAULT_MEDIA_PREFS)
    if not isinstance(raw, dict):
        return out
    try:
        out["volume"] = max(0, min(100, int(raw.get("volume", out["volume"]))))
    except (TypeError, ValueError):
        pass
    out["muted"] = bool(raw.get("muted", out["muted"]))
    rep = str(raw.get("repeat", out["repeat"])).lower()
    out["repeat"] = rep if rep in _VALID_REPEATS else "off"
    out["shuffle"] = bool(raw.get("shuffle", out["shuffle"]))
    ceil = str(raw.get("ceiling", out["ceiling"])).lower()
    out["ceiling"] = ceil if ceil in _VALID_CEILINGS else "normal"
    try:
        out["balance"] = max(-100, min(100, int(raw.get("balance", out["balance"]))))
    except (TypeError, ValueError):
        pass
    out["compact_mode"] = bool(raw.get("compact_mode", out["compact_mode"]))
    out["always_on_top"] = bool(raw.get("always_on_top", out["always_on_top"]))
    out["stop_on_close"] = bool(raw.get("stop_on_close", out["stop_on_close"]))
    out["drawer_open"] = bool(raw.get("drawer_open", out["drawer_open"]))
    for key in ("win_x", "win_y"):
        val = raw.get(key)
        if isinstance(val, (int, float)):
            out[key] = int(val)
        else:
            out[key] = None
    try:
        out["win_w"] = max(480, min(1600, int(raw.get("win_w", 560) or 560)))
    except (TypeError, ValueError):
        out["win_w"] = 560
    for key, min_h, max_h in (("win_h", 210, 1400), ("win_h_expanded", 420, 1600)):
        val = raw.get(key)
        if isinstance(val, (int, float)) and int(val) > 0:
            out[key] = max(min_h, min(max_h, int(val)))
        else:
            out[key] = None
    return out


class MediaPrefsStore:
    """Mevcut BackupDatabase app_settings tablosu üzerinde ses oynatıcı tercih ve resume yöneticisi."""

    def __init__(self, db: Any = None):
        """Opsiyonel BackupDatabase örneğiyle kalıcılık yöneticisini başlatır."""
        self.db = db

    def _get_json(self, key: str, default: Any) -> Any:
        """Veritabanından belirtilen anahtarın JSON değerini okur; hata durumunda varsayılanı döndürür."""
        if self.db is None or not hasattr(self.db, "get_setting"):
            return default
        try:
            raw = self.db.get_setting(key, "")
            if not raw:
                return default
            return json.loads(raw)
        except Exception:
            return default

    def _set_json(self, key: str, value: Any) -> None:
        """Verilen değeri JSON olarak serileştirip veritabanı ayar anahtarına yazar."""
        if self.db is None or not hasattr(self.db, "set_setting"):
            return
        try:
            self.db.set_setting(key, json.dumps(value, ensure_ascii=False))
        except Exception:
            pass

    def load_prefs(self) -> Dict[str, Any]:
        """Veritabanındaki ses oynatıcı tercihlerini güvenli biçimde yükler."""
        return _normalize_prefs(self._get_json(MEDIA_PREFS_KEY, {}))

    def save_prefs(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Verilen tercih güncellemelerini mevcut kayıtla birleştirip veritabanına yazar."""
        merged = self.load_prefs()
        if isinstance(updates, dict):
            merged.update(updates)
        normalized = _normalize_prefs(merged)
        self._set_json(MEDIA_PREFS_KEY, normalized)
        return normalized

    @staticmethod
    def make_resume_key(file_path: str, file_size: int = 0) -> str:
        """Dosya yolu ve boyutundan kararlı bir resume anahtarı üretir."""
        norm = os.path.normcase(os.path.abspath(str(file_path or "").strip())) if file_path else ""
        sz = int(file_size or 0)
        return f"{norm}|{sz}"

    def _load_resume_map(self) -> Dict[str, Dict[str, Any]]:
        """Kaldığı yerden devam konumlarını içeren sözlüğü veritabanından yükler."""
        raw = self._get_json(MEDIA_RESUME_KEY, {})
        return dict(raw) if isinstance(raw, dict) else {}

    def get_resume_position(self, file_path: str, file_size: int = 0, duration_sec: float = 0.0) -> float:
        """Her boydaki ses kaydı için kaydedilmiş saniyeyi döndürür; yoksa veya bitmişse 0.0."""
        dur = float(duration_sec or 0.0)
        if RESUME_MIN_DURATION_SEC > 0 and 0 < dur < RESUME_MIN_DURATION_SEC:
            return 0.0
        key = self.make_resume_key(file_path, file_size)
        entry = self._load_resume_map().get(key)
        if not isinstance(entry, dict):
            return 0.0
        try:
            pos = float(entry.get("pos", 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0
        if pos < RESUME_MIN_START_SEC:
            return 0.0
        if dur > 0 and pos >= (dur - _effective_end_margin(dur)):
            return 0.0
        return pos

    def save_resume_position(
        self,
        file_path: str,
        position_sec: float,
        duration_sec: float,
        file_size: int = 0,
        now_ts: int = 0,
    ) -> bool:
        """Her boydaki ses kaydında son kalınan saniyeyi 50 kayıtlık LRU sınırı ile kaydeder."""
        if not file_path:
            return False
        dur = float(duration_sec or 0.0)
        pos = float(position_sec or 0.0)
        if RESUME_MIN_DURATION_SEC > 0 and dur < RESUME_MIN_DURATION_SEC:
            return False
        key = self.make_resume_key(file_path, file_size)
        data = self._load_resume_map()
        if pos < RESUME_MIN_START_SEC or (dur > 0 and pos >= (dur - _effective_end_margin(dur))):
            if key in data:
                data.pop(key, None)
                self._set_json(MEDIA_RESUME_KEY, data)
            return False
        data[key] = {"pos": round(pos, 1), "ts": int(now_ts or time.time())}
        if len(data) > RESUME_MAX_ENTRIES:
            ordered = sorted(
                data.items(),
                key=lambda kv: int(kv[1].get("ts", 0)) if isinstance(kv[1], dict) else 0,
                reverse=True,
            )[:RESUME_MAX_ENTRIES]
            data = dict(ordered)
        self._set_json(MEDIA_RESUME_KEY, data)
        return True

    def clear_resume_position(self, file_path: str, file_size: int = 0) -> None:
        """Belirtilen ses dosyasının kaldığı yerden devam kaydını siler."""
        if not file_path:
            return
        key = self.make_resume_key(file_path, file_size)
        data = self._load_resume_map()
        if key in data:
            data.pop(key, None)
            self._set_json(MEDIA_RESUME_KEY, data)

    def save_session(
        self,
        track_path: str,
        display_name: str,
        position_sec: float,
        queue_items: List[Dict[str, Any]],
    ) -> bool:
        """Kapanışta aktif parça, konum ve yerel kuyruk bilgisini veritabanına kaydeder."""
        clean_path = str(track_path or "").strip()
        if not clean_path:
            return False
        serial_q: List[Dict[str, str]] = []
        for it in queue_items or []:
            if not isinstance(it, dict):
                continue
            fp = str(it.get("file_path") or "").strip()
            if not fp:
                continue
            nm = str(it.get("display_name") or os.path.basename(fp)).strip()
            serial_q.append({
                "file_path": os.path.abspath(fp),
                "display_name": nm,
                "played": bool(it.get("played", False)),
            })
        payload = {
            "track_path": os.path.abspath(clean_path),
            "display_name": str(display_name or os.path.basename(clean_path)).strip(),
            "position_sec": round(max(0.0, float(position_sec or 0.0)), 1),
            "queue": serial_q,
            "ts": int(time.time()),
        }
        self._set_json(MEDIA_SESSION_KEY, payload)
        return True

    def load_session(self) -> Optional[Dict[str, Any]]:
        """Kayıtlı ses oturumunu doğrulanmış biçimde yükler; yoksa None döndürür."""
        raw = self._get_json(MEDIA_SESSION_KEY, None)
        if not isinstance(raw, dict):
            return None
        track_path = str(raw.get("track_path") or "").strip()
        if not track_path:
            return None
        try:
            pos = max(0.0, float(raw.get("position_sec", 0.0) or 0.0))
        except (TypeError, ValueError):
            pos = 0.0
        queue_out: List[Dict[str, str]] = []
        raw_q = raw.get("queue")
        if isinstance(raw_q, list):
            for entry in raw_q:
                if not isinstance(entry, dict):
                    continue
                fp = str(entry.get("file_path") or "").strip()
                if fp:
                    queue_out.append({
                        "file_path": fp,
                        "display_name": str(entry.get("display_name") or os.path.basename(fp)).strip(),
                        "played": bool(entry.get("played", False)),
                    })
        return {
            "track_path": track_path,
            "display_name": str(raw.get("display_name") or os.path.basename(track_path)).strip(),
            "position_sec": pos,
            "queue": queue_out,
        }

    def clear_session(self) -> None:
        """Kayıtlı son ses oturumunu veritabanından temizler."""
        if self.db is None or not hasattr(self.db, "set_setting"):
            return
        try:
            self.db.set_setting(MEDIA_SESSION_KEY, "")
        except Exception:
            pass
