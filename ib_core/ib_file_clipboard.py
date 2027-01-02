"""Windows Gezgini uyumlu CF_HDROP ve Preferred DropEffect dosya/klasör pano yardımcıları."""

import ctypes
import os
import struct
import time
from typing import Any, Iterable, List, Optional, Tuple

DROPEFFECT_COPY = 1
DROPEFFECT_MOVE = 2
PREFERRED_DROP_EFFECT_FORMAT = "Preferred DropEffect"
_CF_HDROP = 15


def _import_win32clipboard():
    """win32clipboard modülünü güvenli biçimde yükler; Windows dışında veya eksikse None döndürür."""
    try:
        import win32clipboard

        return win32clipboard
    except Exception:
        return None


def normalize_local_clipboard_paths(paths: Iterable[str]) -> List[str]:
    """Verilen yolları normalize eder, tekilleştirir ve yalnızca diskte var olan yerel yolları döndürür."""
    cleaned: List[str] = []
    seen = set()
    for raw in paths or ():
        txt = str(raw or "").strip().strip('"')
        if not txt or txt.startswith("::"):
            continue
        norm_p = os.path.normpath(txt)
        if not os.path.exists(norm_p):
            continue
        key = os.path.normcase(norm_p)
        if key not in seen:
            seen.add(key)
            cleaned.append(norm_p)
    return cleaned


def build_cf_hdrop_bytes(paths: Iterable[str]) -> bytes:
    """Verilen yol listesinden UTF-16LE (fWide=1) DROPFILES/CF_HDROP bayt verisini üretir."""
    items = [str(p or "").strip() for p in (paths or ()) if str(p or "").strip()]
    if not items:
        return b""
    header = struct.pack("<IiiiI", 20, 0, 0, 0, 1)
    payload = ("\x00".join(items) + "\x00\x00").encode("utf-16-le")
    return header + payload


def parse_preferred_drop_effect(raw_data: Any) -> bool:
    """Preferred DropEffect verisinden işlemin Kes/Taşı (True) yoksa Kopyala (False) olduğunu çözer."""
    eff = 0
    if isinstance(raw_data, (bytes, bytearray)) and len(raw_data) >= 4:
        eff = struct.unpack("<I", raw_data[:4])[0]
    elif isinstance(raw_data, int):
        eff = raw_data
    else:
        return False
    return bool((eff & DROPEFFECT_MOVE) and not (eff & DROPEFFECT_COPY))


def _open_clipboard_with_retry(w32_mod: Any, retries: int = 5, delay_sec: float = 0.02) -> bool:
    """Pano başka bir uygulama tarafından anlık kilitliyse kısa aralıklarla açmayı yeniden dener."""
    attempts = max(1, int(retries or 1))
    for idx in range(attempts):
        try:
            w32_mod.OpenClipboard()
            return True
        except Exception:
            if idx < attempts - 1:
                time.sleep(delay_sec)
    return False


def set_clipboard_files(paths: Iterable[str], is_cut: bool = False) -> Tuple[bool, str]:
    """Yerel dosya ve klasör yollarını Windows standart CF_HDROP panosuna Kopyala veya Kes olarak yazar."""
    valid_paths = normalize_local_clipboard_paths(paths)
    if not valid_paths:
        return False, "Panoya eklenecek geçerli yerel dosya veya klasör bulunamadı."
    w32 = _import_win32clipboard()
    if w32 is None:
        return False, "Windows pano bileşeni (pywin32) kullanılamıyor."
    if not _open_clipboard_with_retry(w32):
        return False, "Windows panosu şu an başka bir uygulama tarafından kullanılıyor."
    try:
        hdrop_bytes = build_cf_hdrop_bytes(valid_paths)
        w32.EmptyClipboard()
        cf_hdrop = getattr(w32, "CF_HDROP", _CF_HDROP)
        w32.SetClipboardData(cf_hdrop, hdrop_bytes)
        try:
            cf_effect = w32.RegisterClipboardFormat(PREFERRED_DROP_EFFECT_FORMAT)
            eff_val = DROPEFFECT_MOVE if is_cut else DROPEFFECT_COPY
            w32.SetClipboardData(cf_effect, struct.pack("<I", eff_val))
        except Exception:
            pass
        return True, ""
    except Exception as exc:
        return False, f"Panoya yazılırken hata oluştu: {exc}"
    finally:
        try:
            w32.CloseClipboard()
        except Exception:
            pass


def get_clipboard_files() -> Tuple[List[str], bool]:
    """Windows panosundaki geçerli dosya/klasör yollarını ve Kes (is_cut) bayrağını döndürür."""
    w32 = _import_win32clipboard()
    if w32 is None:
        return [], False
    cf_hdrop = getattr(w32, "CF_HDROP", _CF_HDROP)
    try:
        if not w32.IsClipboardFormatAvailable(cf_hdrop):
            return [], False
    except Exception:
        return [], False
    if not _open_clipboard_with_retry(w32):
        return [], False
    try:
        if not w32.IsClipboardFormatAvailable(cf_hdrop):
            return [], False
        raw_files = w32.GetClipboardData(cf_hdrop)
        if isinstance(raw_files, str):
            raw_list: List[str] = [raw_files]
        elif isinstance(raw_files, (list, tuple)):
            raw_list = [str(p) for p in raw_files]
        else:
            raw_list = []
        paths = normalize_local_clipboard_paths(raw_list)
        if not paths:
            return [], False
        is_cut = False
        try:
            cf_effect = w32.RegisterClipboardFormat(PREFERRED_DROP_EFFECT_FORMAT)
            if w32.IsClipboardFormatAvailable(cf_effect):
                is_cut = parse_preferred_drop_effect(w32.GetClipboardData(cf_effect))
        except Exception:
            is_cut = False
        return paths, is_cut
    except Exception:
        return [], False
    finally:
        try:
            w32.CloseClipboard()
        except Exception:
            pass


def has_clipboard_files() -> Tuple[int, bool]:
    """Windows panosunda yapıştırılmaya hazır dosya/klasör sayısını ve Kes (is_cut) durumunu döndürür."""
    paths, is_cut = get_clipboard_files()
    return len(paths), is_cut


def format_clipboard_paste_label(
    paths: Iterable[str],
    is_cut: bool = False,
    max_name_len: int = 32,
) -> str:
    """Panodaki dosya/klasör listesine göre 'Yapıştır (...)' menü etiketini oluşturur."""
    items = [str(p or "").strip() for p in (paths or ()) if str(p or "").strip()]
    if not items:
        return "📥 Yapıştır"
    if len(items) == 1:
        raw_name = os.path.basename(items[0].rstrip("\\/")) or items[0]
        limit = max(8, int(max_name_len or 32))
        if len(raw_name) > limit:
            raw_name = raw_name[: limit - 1].rstrip() + "…"
        detail = raw_name
    else:
        total = len(items)
        dir_cnt = sum(1 for p in items if os.path.isdir(p))
        if dir_cnt == 0:
            detail = f"{total} dosya"
        elif dir_cnt == total:
            detail = f"{total} klasör"
        else:
            detail = f"{total} öğe"
    if is_cut:
        return f"📥 Yapıştır (Taşı — {detail})"
    return f"📥 Yapıştır ({detail})"


def get_clipboard_sequence_number() -> Optional[int]:
    """Windows pano sıra numarasını panoyu kilitlemeden döndürür; desteklenmiyorsa None döndürür."""
    if os.name != "nt":
        return None
    try:
        return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:
        return None


def clear_clipboard() -> bool:
    """Windows panosunu güvenli biçimde temizler ve başarılıysa True döndürür."""
    w32 = _import_win32clipboard()
    if w32 is None:
        return False
    if not _open_clipboard_with_retry(w32):
        return False
    try:
        w32.EmptyClipboard()
        return True
    except Exception:
        return False
    finally:
        try:
            w32.CloseClipboard()
        except Exception:
            pass


def format_clipboard_badge_text(
    paths: Iterable[str],
    is_cut: bool = False,
    max_name_len: int = 24,
) -> str:
    """Akıllı pano rozeti için kompakt '📋 test.txt' / '✂️ 6 dosya' metnini üretir."""
    items = [str(p or "").strip() for p in (paths or ()) if str(p or "").strip()]
    if not items:
        return ""
    icon = "✂️" if is_cut else "📋"
    if len(items) == 1:
        raw_name = os.path.basename(items[0].rstrip("\\/")) or items[0]
        limit = max(8, int(max_name_len or 24))
        if len(raw_name) > limit:
            raw_name = raw_name[: limit - 1].rstrip() + "…"
        detail = raw_name
    else:
        total = len(items)
        dir_cnt = sum(1 for p in items if os.path.isdir(p))
        if dir_cnt == 0:
            detail = f"{total} dosya"
        elif dir_cnt == total:
            detail = f"{total} klasör"
        else:
            detail = f"{total} öğe"
    return f"{icon} {detail}"


def clear_clipboard_if_matches(moved_paths: Iterable[str]) -> bool:
    """Kes+Yapıştır sonrasında panoda hâlâ taşınan öğeler duruyorsa panoyu güvenli biçimde temizler."""
    moved_keys = {
        os.path.normcase(os.path.normpath(str(p)))
        for p in (moved_paths or ())
        if str(p or "").strip()
    }
    if not moved_keys:
        return False
    w32 = _import_win32clipboard()
    if w32 is None:
        return False
    cf_hdrop = getattr(w32, "CF_HDROP", _CF_HDROP)
    if not _open_clipboard_with_retry(w32):
        return False
    try:
        if not w32.IsClipboardFormatAvailable(cf_hdrop):
            return False
        raw_files = w32.GetClipboardData(cf_hdrop)
        if isinstance(raw_files, str):
            clip_items = [raw_files]
        elif isinstance(raw_files, (list, tuple)):
            clip_items = [str(p) for p in raw_files]
        else:
            clip_items = []
        clip_keys = {
            os.path.normcase(os.path.normpath(p))
            for p in clip_items
            if str(p or "").strip()
        }
        if clip_keys and clip_keys.issubset(moved_keys):
            w32.EmptyClipboard()
            return True
        return False
    except Exception:
        return False
    finally:
        try:
            w32.CloseClipboard()
        except Exception:
            pass
