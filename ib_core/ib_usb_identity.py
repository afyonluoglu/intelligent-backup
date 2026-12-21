"""Windows USB/SD/MMC sürücüleri için sürücü harfi ve etiketinden bağımsız katmanlı donanım kimliği modülü."""

import ctypes
from ctypes import wintypes
import os
import re
import shutil
import string
import time
from typing import Any, Dict, List, Optional, Tuple

USB_MATCH_HARDWARE_SERIAL = "HARDWARE_SERIAL"
USB_MATCH_VOLUME_FALLBACK = "VOLUME_FALLBACK"

_USB_BUS_TYPES = frozenset({7, 12, 13})  # BusTypeUsb=7, BusTypeSd=12, BusTypeMmc=13
_DRIVE_REMOVABLE = 2
_IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
_IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x002D1080
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

_GENERIC_SERIALS = frozenset({
    "01234567", "012345678", "0123456789", "0123456789AB", "0123456789ABCDEF",
    "12345678", "123456789", "1234567890", "ABCDEF", "ABCDEFGH", "ABCDEF0123456789",
    "NONE", "NULL", "UNKNOWN", "GENERIC", "DEFAULT", "SERIAL", "NOSERIAL",
    "UNSPECIFIED", "NOTAVAILABLE", "TEST", "00000001", "AA00000000000000",
})

_KERNEL32_USB = None
_USB_IDENTITY_CACHE: Dict[str, Tuple[Optional[Dict[str, Any]], float]] = {}
_USB_IDENTITY_CACHE_TTL = 15.0


def _get_typed_kernel32():
    """Win32 USB donanım ve birim sorguları için 64-bit uyumlu argtypes/restype tanımlı kernel32 döndürür."""
    global _KERNEL32_USB
    if _KERNEL32_USB is not None:
        return _KERNEL32_USB
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
    k32.GetDriveTypeW.restype = wintypes.UINT
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.DeviceIoControl.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    k32.DeviceIoControl.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL
    k32.GetVolumeInformationW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD,
    ]
    k32.GetVolumeInformationW.restype = wintypes.BOOL
    k32.GetVolumeNameForVolumeMountPointW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD,
    ]
    k32.GetVolumeNameForVolumeMountPointW.restype = wintypes.BOOL
    _KERNEL32_USB = k32
    return _KERNEL32_USB


def clear_usb_identity_cache() -> None:
    """USB donanım kimliği TTL önbelleğini temizler."""
    _USB_IDENTITY_CACHE.clear()


def extract_drive_letter_usb(text: Any) -> Optional[str]:
    """Verilen sürücü harfi, yol veya cihaz etiketinden ('D:', 'D:\\a', '4TB (D:)') büyük harfli sürücü harfini çıkarır."""
    s = str(text or "").strip()
    if not s:
        return None
    if len(s) == 1 and s.isalpha():
        return s.upper()
    if len(s) >= 2 and s[1] == ":" and s[0].isalpha():
        return s[0].upper()
    match = re.search(r"\(([A-Za-z]):\)", s)
    return match.group(1).upper() if match else None


def _normalize_key_token(text: Any, default: str = "UNKNOWN") -> str:
    """Anahtar oluşturma için metni büyük harfli ve yalnızca alfasayısal/alt çizgi karakterli forma çevirir."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", str(text or "").strip().upper()).strip("_")
    return cleaned or default


def _normalize_volume_guid(guid_text: Any) -> str:
    """Windows Volume GUID yolundan ('\\\\?\\Volume{...}\\') standart büyük harfli GUID kimliğini çıkarır."""
    raw = str(guid_text or "").strip()
    if not raw:
        return ""
    m = re.search(r"\{([0-9A-Fa-f-]+)\}", raw)
    if m:
        return m.group(1).upper()
    return _normalize_key_token(raw, default="")


def is_reliable_hardware_serial(serial: Any) -> bool:
    """Donanım seri numarasının sahte, boş, port-tabanlı veya jenerik olmayan güvenilir bir kimlik olup olmadığını doğrular."""
    raw = str(serial or "").replace("\x00", "").strip()
    if not raw or "&" in raw:
        return False
    alnum = re.sub(r"[^A-Za-z0-9]", "", raw).upper()
    if len(alnum) < 4:
        return False
    if len(set(alnum)) == 1:
        return False
    if alnum in _GENERIC_SERIALS:
        return False
    return True


def build_usb_key(
    vendor: str = "",
    product: str = "",
    hardware_serial: str = "",
    partition_number: int = 1,
    volume_guid: str = "",
    volume_serial: str = "",
    total_bytes: int = 0,
) -> Tuple[str, str]:
    """Donanım ve birim alanlarından kanıtlanmış (usb_key, match_mode) çiftini üretir."""
    part_no = max(0, int(partition_number or 0))
    if is_reliable_hardware_serial(hardware_serial):
        v_tok = _normalize_key_token(vendor, default="USB")
        p_tok = _normalize_key_token(product, default="DISK")
        s_tok = _normalize_key_token(hardware_serial, default="")
        return f"HW:{v_tok}:{p_tok}:{s_tok}:P{part_no}", USB_MATCH_HARDWARE_SERIAL

    guid_norm = _normalize_volume_guid(volume_guid)
    if guid_norm:
        return f"VOL:{guid_norm}", USB_MATCH_VOLUME_FALLBACK

    vsn_tok = _normalize_key_token(volume_serial, default="00000000")
    cap_gb = int(round(max(0, int(total_bytes or 0)) / (1024 ** 3)))
    return f"VSN:{vsn_tok}:{cap_gb}G:P{part_no}", USB_MATCH_VOLUME_FALLBACK


def _decode_descriptor_cstr(raw_bytes: bytes, offset: int) -> str:
    """STORAGE_DEVICE_DESCRIPTOR tamponundan verilen ofsette başlayan NUL-sonlu ASCII metni okur."""
    if not raw_bytes or offset <= 0 or offset >= len(raw_bytes):
        return ""
    chunk = raw_bytes[offset:].split(b"\x00", 1)[0]
    return chunk.decode("ascii", errors="ignore").strip()


def _read_drive_raw_hardware_info(drive_letter: str) -> Optional[Dict[str, Any]]:
    """Verilen sürücü harfinden Win32 IOCTL ve Volume API çağrılarıyla ham donanım/birim bilgilerini okur."""
    if os.name != "nt":
        return None
    letter = extract_drive_letter_usb(drive_letter)
    if not letter:
        return None
    root = f"{letter}:\\"
    if not os.path.exists(root):
        return None

    try:
        k32 = _get_typed_kernel32()
        drive_type = int(k32.GetDriveTypeW(root))
        vendor = ""
        product = ""
        revision = ""
        hw_serial = ""
        bus_type = -1
        disk_number = -1
        partition_number = 1

        handle = k32.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)
        if handle and handle != _INVALID_HANDLE_VALUE:
            try:
                query = (ctypes.c_ulong * 3)(0, 0, 0)  # StorageDeviceProperty=0, PropertyStandardQuery=0
                buf = ctypes.create_string_buffer(1024)
                bytes_ret = wintypes.DWORD(0)
                ok_prop = k32.DeviceIoControl(
                    handle, _IOCTL_STORAGE_QUERY_PROPERTY,
                    ctypes.byref(query), ctypes.sizeof(query),
                    ctypes.byref(buf), ctypes.sizeof(buf),
                    ctypes.byref(bytes_ret), None,
                )
                if ok_prop and bytes_ret.value >= 32:
                    raw = buf.raw[:bytes_ret.value]
                    v_off, p_off, r_off, s_off, b_type = (
                        int.from_bytes(raw[i:i + 4], byteorder="little", signed=False)
                        for i in (12, 16, 20, 24, 28)
                    )
                    vendor = _decode_descriptor_cstr(raw, v_off)
                    product = _decode_descriptor_cstr(raw, p_off)
                    revision = _decode_descriptor_cstr(raw, r_off)
                    hw_serial = _decode_descriptor_cstr(raw, s_off)
                    bus_type = int(b_type)

                dev_buf = ctypes.create_string_buffer(12)
                dev_ret = wintypes.DWORD(0)
                ok_dev = k32.DeviceIoControl(
                    handle, _IOCTL_STORAGE_GET_DEVICE_NUMBER,
                    None, 0,
                    ctypes.byref(dev_buf), ctypes.sizeof(dev_buf),
                    ctypes.byref(dev_ret), None,
                )
                if ok_dev and dev_ret.value >= 12:
                    disk_number = int.from_bytes(dev_buf.raw[4:8], byteorder="little", signed=False)
                    partition_number = int.from_bytes(dev_buf.raw[8:12], byteorder="little", signed=False)
            finally:
                k32.CloseHandle(handle)

        is_usb = (drive_type == _DRIVE_REMOVABLE) or (bus_type in _USB_BUS_TYPES)
        if not is_usb:
            return None

        vol_guid_buf = ctypes.create_unicode_buffer(128)
        volume_guid = ""
        if k32.GetVolumeNameForVolumeMountPointW(root, vol_guid_buf, len(vol_guid_buf)):
            volume_guid = vol_guid_buf.value.strip()

        label_buf = ctypes.create_unicode_buffer(261)
        fs_buf = ctypes.create_unicode_buffer(64)
        vsn_val = wintypes.DWORD(0)
        label = ""
        fs_name = ""
        volume_serial = ""
        if k32.GetVolumeInformationW(
            root, label_buf, len(label_buf), ctypes.byref(vsn_val),
            None, None, fs_buf, len(fs_buf),
        ):
            label = label_buf.value.strip()
            fs_name = fs_buf.value.strip()
            volume_serial = f"{vsn_val.value:08X}"

        total_bytes = 0
        try:
            total_bytes = int(shutil.disk_usage(root).total)
        except OSError:
            total_bytes = 0

        return {
            "drive_letter": letter,
            "drive_type": drive_type,
            "bus_type": bus_type,
            "vendor": vendor,
            "product": product,
            "revision": revision,
            "hardware_serial": hw_serial,
            "disk_number": disk_number,
            "partition_number": partition_number,
            "volume_guid": volume_guid,
            "volume_serial": volume_serial,
            "file_system": fs_name,
            "label": label,
            "total_bytes": total_bytes,
        }
    except Exception:
        return None


def get_drive_usb_identity(drive_letter_or_path: Any, fresh: bool = False) -> Optional[Dict[str, Any]]:
    """Verilen sürücünün USB donanım kimlik kartını döndürür; USB/SD/MMC değilse None döner."""
    letter = extract_drive_letter_usb(drive_letter_or_path)
    if not letter:
        return None

    now = time.monotonic()
    if not fresh:
        cached = _USB_IDENTITY_CACHE.get(letter)
        if cached is not None and (now - cached[1]) < _USB_IDENTITY_CACHE_TTL:
            return dict(cached[0]) if cached[0] is not None else None

    raw = _read_drive_raw_hardware_info(letter)
    if not raw:
        _USB_IDENTITY_CACHE[letter] = (None, now)
        return None

    usb_key, match_mode = build_usb_key(
        vendor=raw.get("vendor", ""),
        product=raw.get("product", ""),
        hardware_serial=raw.get("hardware_serial", ""),
        partition_number=raw.get("partition_number", 1),
        volume_guid=raw.get("volume_guid", ""),
        volume_serial=raw.get("volume_serial", ""),
        total_bytes=raw.get("total_bytes", 0),
    )
    identity = {
        "usb_key": usb_key,
        "match_mode": match_mode,
        "hardware_serial": str(raw.get("hardware_serial") or "").strip(),
        "vendor": str(raw.get("vendor") or "").strip(),
        "product": str(raw.get("product") or "").strip(),
        "revision": str(raw.get("revision") or "").strip(),
        "bus_type": int(raw.get("bus_type", -1)),
        "drive_type": int(raw.get("drive_type", 0)),
        "disk_number": int(raw.get("disk_number", -1)),
        "partition_number": int(raw.get("partition_number", 1)),
        "volume_guid": str(raw.get("volume_guid") or "").strip(),
        "volume_serial": str(raw.get("volume_serial") or "").strip().upper(),
        "file_system": str(raw.get("file_system") or "").strip(),
        "total_bytes": int(raw.get("total_bytes", 0) or 0),
        "drive_letter": letter,
        "last_drive_letter": letter,
        "label": str(raw.get("label") or "").strip(),
        "last_label": str(raw.get("label") or "").strip(),
    }
    _USB_IDENTITY_CACHE[letter] = (dict(identity), now)
    return identity


def scan_connected_usb_identities(fresh: bool = False) -> Dict[str, Any]:
    """Sistemdeki tüm takılı USB/SD/MMC sürücüleri tarayıp by_key, by_letter ve list haritasını döndürür."""
    if fresh:
        clear_usb_identity_cache()
    by_key: Dict[str, Dict[str, Any]] = {}
    by_letter: Dict[str, Dict[str, Any]] = {}
    items: List[Dict[str, Any]] = []
    for letter in string.ascii_uppercase:
        if not os.path.exists(f"{letter}:\\"):
            continue
        ident = get_drive_usb_identity(letter, fresh=fresh)
        if not ident:
            continue
        by_key[ident["usb_key"]] = ident
        by_letter[letter] = ident
        items.append(ident)
    return {"by_key": by_key, "by_letter": by_letter, "list": items}


def create_binding_from_identity(identity: Dict[str, Any], alias: str = "") -> Dict[str, Any]:
    """Canlı USB kimlik sözlüğünden kural/veritabanı kaydına uygun kalıcı bağlama sözlüğü üretir."""
    ident = identity or {}
    return {
        "usb_key": str(ident.get("usb_key") or "").strip(),
        "alias": str(alias or ident.get("alias") or "").strip(),
        "match_mode": str(ident.get("match_mode") or USB_MATCH_HARDWARE_SERIAL).strip(),
        "hardware_serial": str(ident.get("hardware_serial") or "").strip(),
        "vendor": str(ident.get("vendor") or "").strip(),
        "product": str(ident.get("product") or "").strip(),
        "partition_number": int(ident.get("partition_number", 1) or 0),
        "volume_guid": str(ident.get("volume_guid") or "").strip(),
        "volume_serial": str(ident.get("volume_serial") or "").strip().upper(),
        "total_bytes": int(ident.get("total_bytes", 0) or 0),
        "last_label": str(ident.get("last_label") or ident.get("label") or "").strip(),
        "last_drive_letter": str(ident.get("last_drive_letter") or ident.get("drive_letter") or "").strip().upper(),
    }


def format_usb_display_name(identity_or_binding: Optional[Dict[str, Any]]) -> str:
    """USB kimliğinden kullanıcı arayüzü ve uyarı mesajları için okunabilir ad üretir."""
    if not isinstance(identity_or_binding, dict):
        return "USB Sürücü"
    alias = str(identity_or_binding.get("alias") or "").strip()
    label = str(identity_or_binding.get("label") or identity_or_binding.get("last_label") or "").strip()
    vendor = str(identity_or_binding.get("vendor") or "").strip()
    product = str(identity_or_binding.get("product") or "").strip()
    model = " ".join(p for p in (vendor, product) if p).strip()
    if alias:
        return f"{alias} ({label})" if (label and label.lower() != alias.lower()) else alias
    if model and label:
        return f"{model} ({label})"
    if model:
        return model
    if label:
        return label
    serial = str(identity_or_binding.get("hardware_serial") or "").strip()
    if serial:
        return f"USB (...{serial[-6:]})"
    return str(identity_or_binding.get("usb_key") or "USB Sürücü")


def _extract_connected_list(connected_snapshot: Any) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    """Farklı biçimlerde verilen bağlı USB koleksiyonunu (by_key, list) çiftine normalize eder."""
    if not connected_snapshot:
        return {}, []
    if isinstance(connected_snapshot, dict):
        if "by_key" in connected_snapshot and "list" in connected_snapshot:
            return dict(connected_snapshot["by_key"] or {}), list(connected_snapshot["list"] or [])
        by_key = {
            str(k): v for k, v in connected_snapshot.items()
            if isinstance(v, dict)
        }
        return by_key, list(by_key.values())
    if isinstance(connected_snapshot, (list, tuple)):
        items = [it for it in connected_snapshot if isinstance(it, dict)]
        by_key = {str(it.get("usb_key") or ""): it for it in items if it.get("usb_key")}
        return by_key, items
    return {}, []


def match_usb_binding(binding: Optional[Dict[str, Any]], connected_snapshot: Any) -> Optional[Dict[str, Any]]:
    """Kayıtlı bir USB bağlamasını takılı USB havuzunda donanım seri numarası veya birim GUID önceliğiyle eşleştirir."""
    if not isinstance(binding, dict):
        return None
    by_key, connected_list = _extract_connected_list(connected_snapshot)
    if not connected_list:
        return None

    want_key = str(binding.get("usb_key") or "").strip()
    if want_key and want_key in by_key:
        return by_key[want_key]

    want_mode = str(binding.get("match_mode") or "").strip().upper()
    want_serial = str(binding.get("hardware_serial") or "").strip()
    want_part = int(binding.get("partition_number", 1) or 0)

    if want_mode == USB_MATCH_HARDWARE_SERIAL and is_reliable_hardware_serial(want_serial):
        want_ser_norm = _normalize_key_token(want_serial, default="")
        want_vendor = _normalize_key_token(binding.get("vendor"), default="")
        want_product = _normalize_key_token(binding.get("product"), default="")
        for cand in connected_list:
            cand_serial = str(cand.get("hardware_serial") or "").strip()
            if not is_reliable_hardware_serial(cand_serial):
                continue
            if _normalize_key_token(cand_serial, default="") != want_ser_norm:
                continue
            if int(cand.get("partition_number", 1) or 0) != want_part:
                continue
            cand_vendor = _normalize_key_token(cand.get("vendor"), default="")
            cand_product = _normalize_key_token(cand.get("product"), default="")
            if want_vendor and cand_vendor and want_vendor != cand_vendor:
                continue
            if want_product and cand_product and want_product != cand_product:
                continue
            return cand
        return None

    want_guid = _normalize_volume_guid(binding.get("volume_guid"))
    want_vsn = _normalize_key_token(binding.get("volume_serial"), default="")
    want_vendor = _normalize_key_token(binding.get("vendor"), default="")
    want_product = _normalize_key_token(binding.get("product"), default="")

    if want_guid:
        for cand in connected_list:
            if _normalize_volume_guid(cand.get("volume_guid")) == want_guid:
                if want_vsn and cand.get("volume_serial"):
                    if _normalize_key_token(cand.get("volume_serial"), default="") != want_vsn:
                        continue
                return cand

    if want_vsn:
        for cand in connected_list:
            cand_vsn = _normalize_key_token(cand.get("volume_serial"), default="")
            if cand_vsn != want_vsn:
                continue
            if int(cand.get("partition_number", 1) or 0) != want_part:
                continue
            cand_vendor = _normalize_key_token(cand.get("vendor"), default="")
            cand_product = _normalize_key_token(cand.get("product"), default="")
            if want_vendor and cand_vendor and want_vendor != cand_vendor:
                continue
            if want_product and cand_product and want_product != cand_product:
                continue
            return cand

    return None
