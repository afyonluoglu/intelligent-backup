from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import os
import re
import string
import time
from datetime import datetime
import pythoncom
import win32com.client
from ib_core.ib_format_utils import (
    EXT_METADATA as _FMT_EXT_METADATA,
    PREVIEW_IMAGE_EXTS as IMAGE_EXTS,
    TEXT_EXTS,
    format_file_size as _fmt_file_size,
    get_file_icon as _fmt_get_file_icon,
    get_file_type as _fmt_get_file_type,
    parse_size_string as _fmt_parse_size_string,
)
from ib_core.ib_logger import get_logger
from ib_core.ib_safety_utils import is_system_or_excluded_folder, sanitize_single_filename
from ib_core.ib_usb_identity import clear_usb_identity_cache, get_drive_usb_identity

_logger = get_logger("ib_mtp_service")
_KERNEL32_TYPED = None
_USB_DRIVE_CACHE = {}
_USB_DRIVE_CACHE_TTL = 30.0
MTP_COPY_FLAGS_SILENT = 4 | 16 | 1024  # FOF_SILENT | FOF_NOCONFIRMATION | FOF_NOERRORUI
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


def _get_typed_kernel32():
    """Win32 kernel32 fonksiyonları için 64-bit uyumlu argtypes/restype tanımlı güvenli WinDLL örneği döndürür."""
    global _KERNEL32_TYPED
    if _KERNEL32_TYPED is not None:
        return _KERNEL32_TYPED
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
        wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD,
    ]
    k32.GetVolumeInformationW.restype = wintypes.BOOL
    _KERNEL32_TYPED = k32
    return _KERNEL32_TYPED


@contextmanager
def com_shell(existing_shell=None):
    """Windows Shell.Application COM nesnesini güvenli CoInitialize/CoUninitialize yaşam döngüsüyle sağlar."""
    if existing_shell is not None:
        yield existing_shell
        return
    com_initialized = False
    try:
        pythoncom.CoInitialize()
        com_initialized = True
        yield win32com.client.Dispatch("Shell.Application")
    finally:
        if com_initialized:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass

class MTPService:
    """MTP cihazları, USB diskleri, yerel disk sürücüleri ve Windows Shell COM klasör işlemlerini yöneten servis sınıfı."""

    @staticmethod
    def clear_usb_drive_cache():
        """Sürücü harfi USB tespit ve donanım kimliği önbelleğini temizler."""
        _USB_DRIVE_CACHE.clear()
        clear_usb_identity_cache()

    @staticmethod
    def is_usb_drive(drive_letter_or_path):
        """Verilen sürücü harfinin (Örn: 'D' veya 'D:\\') USB bellek veya harici USB disk olup olmadığını TTL önbellekle tespit eder."""
        if not drive_letter_or_path:
            return False
        s = str(drive_letter_or_path).strip()
        letter = MTPService.extract_drive_letter(s) or (s.upper() if len(s) == 1 and s.isalpha() else None)
        if not letter:
            return False

        now = time.monotonic()
        cached = _USB_DRIVE_CACHE.get(letter)
        if cached is not None and (now - cached[1]) < _USB_DRIVE_CACHE_TTL:
            return cached[0]

        result = False
        try:
            k32 = _get_typed_kernel32()
            # 1. DRIVE_REMOVABLE (2) kontrolü (USB Flash Bellek / SD Kart)
            drive_type = k32.GetDriveTypeW(f"{letter}:\\")
            if drive_type == 2:
                result = True
            else:
                # 2. IOCTL_STORAGE_QUERY_PROPERTY ile STORAGE_BUS_TYPE kontrolü (Harici USB SSD/HDD diskler için)
                handle = k32.CreateFileW(f"\\\\.\\{letter}:", 0, 3, None, 3, 0, None)
                if handle and handle != _INVALID_HANDLE_VALUE:
                    try:
                        query = (ctypes.c_ulong * 3)(0, 0, 0)  # StorageDeviceProperty=0, PropertyStandardQuery=0
                        buf = ctypes.create_string_buffer(1024)
                        bytes_ret = wintypes.DWORD(0)
                        ok = k32.DeviceIoControl(
                            handle, 0x002D1400,
                            ctypes.byref(query), ctypes.sizeof(query),
                            ctypes.byref(buf), ctypes.sizeof(buf),
                            ctypes.byref(bytes_ret), None
                        )
                        if ok and bytes_ret.value >= 32:
                            bus_type = int.from_bytes(buf.raw[28:32], byteorder="little", signed=False)
                            # BusTypeUsb = 7, BusTypeSd = 12, BusTypeMmc = 13
                            if bus_type in (7, 12, 13):
                                result = True
                    finally:
                        k32.CloseHandle(handle)
        except Exception:
            pass
        _USB_DRIVE_CACHE[letter] = (result, now)
        return result

    @staticmethod
    def extract_drive_letter(text):
        """Verilen sürücü adından veya yolundan ('C:', 'DMAG (C:)') büyük harfli sürücü harfini çıkarır."""
        s = str(text or "").strip()
        if len(s) >= 2 and s[1] == ":" and s[0].isalpha():
            return s[0].upper()
        m_drv = re.search(r"\(([A-Za-z]):\)", s)
        return m_drv.group(1).upper() if m_drv else None

    @classmethod
    def resolve_local_dir_from_parts(cls, src_parts, shell=None, current_device=None):
        """Yol parçalarından yerel dosya sistemi klasörünü çözer; yerelleştirilmiş adlarda Shell COM kullanır."""
        if not src_parts:
            return None
        drive_letter = cls.extract_drive_letter(src_parts[0])
        if not drive_letter:
            return None

        direct_path = os.path.normpath(os.path.join(f"{drive_letter}:\\", *src_parts[1:]))
        if len(direct_path) == 2 and direct_path.endswith(":"):
            direct_path += "\\"
        if os.path.isdir(direct_path):
            return direct_path

        try:
            with com_shell(existing_shell=shell) as active_shell:
                folder_obj = cls.resolve_folder_object(active_shell, current_device, list(src_parts))
                real_dir = getattr(getattr(folder_obj, "Self", None), "Path", "") if folder_obj else ""
                if real_dir and os.path.isdir(real_dir):
                    return real_dir
        except Exception:
            pass
        return None

    @classmethod
    def detect_source_type_from_parts(cls, source_path_parts, current_device=None):
        """Kaynak klasör yolu dizisinden veya aktif cihazdan kaynak türünü ('USB', 'DISK' veya 'MTP') belirler."""
        drive_letter = cls.extract_drive_letter(source_path_parts[0]) if source_path_parts else None
        if drive_letter:
            return "USB" if cls.is_usb_drive(drive_letter) else "DISK"

        if current_device and current_device.get("type") in ("USB", "DISK"):
            return current_device["type"]
        return "MTP"

    @staticmethod
    def get_mtp_devices():
        """MTP (Media Transfer Protocol) cihazlarını PowerShell olmadan Windows COM/WMI ile bul."""
        mtp_devices = []
        try:
            with com_shell() as shell:
                # 1. Yöntem: Shell.Application COM üzerinden portable devices'ı listele
                this_pc = shell.Namespace(17)
                if this_pc:
                    for item in this_pc.Items():
                        name = str(getattr(item, "Name", "") or "").strip()
                        path = str(getattr(item, "Path", "") or "").strip()
                        item_type = str(getattr(item, "Type", "") or "").strip()
                        if not path:
                            continue

                        # Sürücü harfi olan yerel/USB diskleri MTP listesine dahil etme
                        if re.match(r'^[A-Za-z]:\\?$', path) or re.match(r'^[A-Za-z]:\\?$', name):
                            continue

                        # MTP cihazları :: ile başlar veya Portable/Phone türü taşır
                        if path.startswith('::') or 'Portable' in item_type or 'Phone' in name:
                            mtp_devices.append({
                                'name': name,
                                'path': f"\\\\{name}",
                                'type': 'MTP'
                            })

                # 2. Alternatif yöntem: WMI COM kullanarak
                if not mtp_devices:
                    wmi = win32com.client.GetObject("winmgmts:")
                    wpd_devices = wmi.ExecQuery(
                        "SELECT Name FROM Win32_PnPEntity WHERE PNPClass = 'WPD' AND Status = 'OK'"
                    )
                    for dev in wpd_devices:
                        device_name = str(getattr(dev, "Name", "") or "").strip()
                        if (device_name
                                and device_name not in ['FriendlyName', '---', '']
                                and not re.match(r'^[A-Za-z]:\\?$', device_name)):
                            mtp_devices.append({
                                'name': device_name,
                                'path': f"\\\\{device_name}",
                                'type': 'MTP'
                            })

        except Exception as e:
            _logger.warning("MTP cihaz tarama hatası: %s", e)

        return mtp_devices

    @classmethod
    def get_available_drives(cls):
        """Sistemdeki tüm kullanılabilir yerel diskleri (DISK), USB diskleri (USB) ve MTP cihazları listele."""
        devices = []

        # Normal ve USB sürücüler
        for letter in string.ascii_uppercase:
            drive = f"{letter}:\\"
            if os.path.exists(drive):
                try:
                    # Sürücü okunabilir mi kontrol et
                    os.listdir(drive)
                    drv_type = 'USB' if cls.is_usb_drive(letter) else 'DISK'
                    # Sürücü ismini al (Windows API GetVolumeInformationW ile dil bağımsız ve hızlı)
                    default_lbl = "USB Disk" if drv_type == 'USB' else "Local Disk"
                    vol_name = default_lbl
                    try:
                        vol_buf = ctypes.create_unicode_buffer(261)
                        ok = _get_typed_kernel32().GetVolumeInformationW(
                            drive, vol_buf, len(vol_buf),
                            None, None, None, None, 0
                        )
                        if ok and vol_buf.value.strip():
                            vol_name = vol_buf.value.strip()
                    except Exception:
                        pass

                    usb_ident = get_drive_usb_identity(letter) if drv_type == 'USB' else None
                    dev_entry = {
                        'name': f"{vol_name} ({letter}:)",
                        'path': drive,
                        'type': drv_type
                    }
                    if usb_ident:
                        dev_entry['usb_identity'] = usb_ident
                        dev_entry['usb_key'] = usb_ident['usb_key']
                    devices.append(dev_entry)
                except Exception:
                    pass

        # MTP cihazları ekle
        mtp_devices = cls.get_mtp_devices()
        devices.extend(mtp_devices)

        return devices

    @classmethod
    def _find_child_folder(cls, folder_obj, target_name):
        """Verilen COM klasör nesnesi içinde adı (büyük/küçük harf duyarsız) eşleşen alt klasör nesnesini döndürür."""
        if not folder_obj or not target_name:
            return None
        want_lower = str(target_name).lower()
        for item in folder_obj.Items():
            try:
                if cls.is_real_folder(item) and str(item.Name or "").lower() == want_lower:
                    return item.GetFolder
            except Exception:
                continue
        return None

    @staticmethod
    def _resolve_shell_subpath(shell, root_path, sub_parts):
        """Yerelleştirilmiş Windows klasör adlarını (ör. Kullanıcılar -> Users) Shell COM üzerinden çözümler."""
        folder_obj = shell.Namespace(root_path)
        for part in sub_parts:
            if not folder_obj:
                return None
            folder_obj = MTPService._find_child_folder(folder_obj, part)
        return folder_obj

    @staticmethod
    def resolve_folder_object(shell, current_device, path_parts):
        """Klasör yolundan COM folder objesi al (Yerel/USB disk yoluysa doğrudan, değilse MTP cihazlardan çözümler)."""
        try:
            raw_parts = [str(p) for p in (path_parts or []) if p is not None and str(p) != ""]
            path_parts = []
            for idx, part in enumerate(raw_parts):
                p_clean = part.strip().replace("/", "\\")
                if idx == 0 and len(p_clean) > 2 and p_clean[1] == ':':
                    path_parts.extend(seg.strip() for seg in p_clean.split("\\") if seg.strip())
                else:
                    path_parts.append(part)

            # 0. Yol doğrudan bir yerel/USB sürücü harfiyle başlıyorsa (Örn: 'C:' veya 'Local Disk (D:)') doğrudan diskten aç
            if path_parts:
                drive_letter = MTPService.extract_drive_letter(path_parts[0])
                if drive_letter:
                    drive_root = f"{drive_letter.upper()}:\\"
                    sub_parts = [p for p in path_parts[1:] if p]
                    direct_path = os.path.join(drive_root, *sub_parts) if sub_parts else drive_root
                    direct_path = os.path.normpath(direct_path)
                    if len(direct_path) == 2 and direct_path.endswith(':'):
                        direct_path += "\\"
                    if os.path.isdir(direct_path):
                        return shell.Namespace(direct_path)
                    # En derin mevcut yerel üst dizini bularak yalnızca bulunamayan alt parçalar için Shell COM dene
                    probe_root = drive_root
                    rem_parts = list(sub_parts)
                    for cut in range(len(sub_parts) - 1, 0, -1):
                        cand = os.path.normpath(os.path.join(drive_root, *sub_parts[:cut]))
                        if os.path.isdir(cand):
                            probe_root = cand
                            rem_parts = sub_parts[cut:]
                            break
                    com_fallback = MTPService._resolve_shell_subpath(shell, probe_root, rem_parts)
                    if com_fallback:
                        return com_fallback
                    return None

            # 1. Seçili DISK veya USB sürücüsü varsa ve yol diskte mevcutsa oradan döndür
            if current_device and current_device.get('type') in ('DISK', 'USB'):
                full_path = current_device['path']
                start_parts = path_parts
                if start_parts and (
                    start_parts[0] == current_device['name']
                    or ':' in start_parts[0]
                ):
                    start_parts = start_parts[1:]
                clean_parts = [p for p in start_parts if p]
                for part in clean_parts:
                    full_path = os.path.join(full_path, part)

                if os.path.isdir(full_path):
                    return shell.Namespace(full_path)
                com_fallback = MTPService._resolve_shell_subpath(shell, current_device['path'], clean_parts)
                if com_fallback:
                    return com_fallback

            # 2. MTP cihazları için (veya DISK'te bulunamayan telefon klasörü kuralları için) Shell COM kullan
            this_pc = shell.Namespace(17)
            candidate_devices = []

            if current_device and current_device.get('type') == 'MTP':
                device_name = current_device['name']
                for item in this_pc.Items():
                    if device_name.lower() in item.Name.lower():
                        candidate_devices.append(item)
                        break

            # Eğer MTP cihazı seçili değilse tüm bağlı taşınabilir/MTP cihazları aday listesine ekle
            if not candidate_devices:
                for item in this_pc.Items():
                    try:
                        p_str = str(getattr(item, "Path", ""))
                        t_str = str(getattr(item, "Type", ""))
                        n_str = str(getattr(item, "Name", ""))
                        if (p_str.startswith("::") or "Portable" in t_str or "Phone" in n_str
                                or (len(p_str) > 3 and not (len(p_str) >= 2 and p_str[1] == ":"))):
                            if MTPService.is_real_folder(item):
                                candidate_devices.append(item)
                    except Exception:
                        continue

            for target_device in candidate_devices:
                try:
                    current_folder = target_device.GetFolder
                    if not current_folder:
                        continue

                    if len(path_parts) == 0:
                        return current_folder

                    first_part = path_parts[0]
                    start_index = 0

                    if first_part.lower() == target_device.Name.lower():
                        start_index = 1
                    else:
                        matched_root = MTPService._find_child_folder(current_folder, first_part)
                        if not matched_root:
                            continue
                        current_folder = matched_root
                        start_index = 1

                    all_found = True
                    for part in path_parts[start_index:]:
                        if not part:
                            continue
                        next_folder = MTPService._find_child_folder(current_folder, part)
                        if not next_folder:
                            all_found = False
                            break
                        current_folder = next_folder

                    if all_found and current_folder is not None:
                        return current_folder
                except Exception as walk_err:
                    _logger.debug("COM klasör yolu adım hatası: %s", walk_err)
                    continue

            return None

        except Exception as e:
            _logger.warning("Folder object alma hatası: %s", e)
            return None

    @staticmethod
    def extract_item_size_bytes(item, parent_folder=None):
        """MTP veya disk üzerindeki bir COM dosya öğesinin bayt cinsinden boyutunu güvenilir şekilde okur."""
        # 1. Doğrudan item.Size kontrolü (yerel proxy için 0 baytta da hızlı dönüş)
        try:
            raw_size = int(item.Size)
            if raw_size > 0 or (raw_size == 0 and getattr(item, "_is_local_proxy", False)):
                return raw_size
        except Exception:
            pass

        # 2. ExtendedProperty("System.Size") kontrolü (MTP cihazlarda en güvenilir yöntem)
        ext_prop = getattr(item, "ExtendedProperty", None)
        if ext_prop is not None:
            try:
                ext_size = ext_prop("System.Size")
                if ext_size is not None:
                    val = int(ext_size)
                    if val >= 0:
                        return val
            except Exception:
                pass

        # 3. Normal dosya yolu varsa os.path.getsize kontrolü
        try:
            item_path = getattr(item, "Path", "")
            if item_path and not str(item_path).startswith("::") and os.path.isfile(item_path):
                return os.path.getsize(item_path)
        except Exception:
            pass

        # 4. parent_folder.GetDetailsOf ile metin boyutunu çözümleme
        if parent_folder is not None:
            for col_idx in (2, 3, 1):
                try:
                    detail_str = parent_folder.GetDetailsOf(item, col_idx)
                    if detail_str:
                        parsed = MTPService.parse_size_string(detail_str)
                        if parsed > 0:
                            return parsed
                except Exception:
                    continue

        return 0

    @staticmethod
    def parse_size_string(size_text):
        """Windows Shell'den dönen '4,82 MB' veya '120 KB' gibi metinleri bayt tam sayısına dönüştürür."""
        return _fmt_parse_size_string(size_text)

    @staticmethod
    def extract_item_mtime(item):
        """COM öğesinin değiştirilme zamanını (timestamp) okur; okunamazsa None döndürür."""
        cached_ts = getattr(item, "_mtime_ts", None)
        if cached_ts is not None:
            return float(cached_ts)
        ext_prop = getattr(item, "ExtendedProperty", None)
        if ext_prop is not None:
            for prop_name in ("System.DateModified", "System.ItemDate"):
                try:
                    dt_val = ext_prop(prop_name)
                    if dt_val:
                        return float(dt_val.timestamp())
                except Exception:
                    pass
        try:
            dt_val = getattr(item, "ModifyDate", None)
            if dt_val:
                return float(dt_val.timestamp())
        except Exception:
            pass
        try:
            item_path = getattr(item, "Path", "")
            if item_path and not str(item_path).startswith("::") and os.path.exists(item_path):
                return os.path.getmtime(item_path)
        except Exception:
            pass
        return None

    @staticmethod
    def extract_item_date_str(item, parent_folder=None):
        """COM öğesinin değiştirilme tarihini okunabilir 'YYYY-AA-GG SS:DD' biçiminde döndürür."""
        ts = MTPService.extract_item_mtime(item)
        if ts is not None and ts > 0:
            try:
                return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
            except Exception:
                pass
        if parent_folder is not None:
            for col_idx in (3, 4):
                try:
                    detail_str = parent_folder.GetDetailsOf(item, col_idx)
                    if detail_str:
                        cleaned = re.sub(r'[\u200e\u200f\u202a-\u202e]', '', str(detail_str)).strip()
                        if cleaned and any(ch.isdigit() for ch in cleaned):
                            return cleaned
                except Exception:
                    continue
        return "-"

    EXT_METADATA = _FMT_EXT_METADATA

    @classmethod
    def get_file_type(cls, ext):
        """Dosya uzantısından tür belirle."""
        return _fmt_get_file_type(ext)

    @classmethod
    def get_file_icon(cls, ext):
        """Dosya uzantısından ikon belirle."""
        return _fmt_get_file_icon(ext)

    @classmethod
    def copy_item_reliable(
        cls, dest_folder_obj, source_item, dest_dir, file_name,
        timeout_sec=30.0, poll_interval=0.1, stable_rounds=2, expected_size=None, flags=None,
    ):
        """MTP/COM öğesini CopyHere ile sessiz kopyalar ve hedef dosyanın boyutu/kilidi sabitlenene kadar bekler."""
        copy_flags = MTP_COPY_FLAGS_SILENT if flags is None else int(flags)
        dest_file = os.path.join(dest_dir, file_name)
        dest_folder_obj.CopyHere(source_item, copy_flags)

        deadline = time.monotonic() + max(0.5, float(timeout_sec))
        prev_sig = None
        same_count = 0
        need_rounds = max(1, int(stable_rounds))
        exp_sz = int(expected_size) if expected_size is not None else None

        while time.monotonic() < deadline:
            if os.path.isfile(dest_file):
                try:
                    st = os.stat(dest_file)
                    if exp_sz is not None and exp_sz > 0 and st.st_size == 0:
                        time.sleep(poll_interval)
                        continue
                    with open(dest_file, "rb"):
                        pass
                    sig = (st.st_size, st.st_mtime_ns)
                    if exp_sz is not None and st.st_size == exp_sz:
                        return True, dest_file
                    if sig == prev_sig:
                        same_count += 1
                    else:
                        prev_sig = sig
                        same_count = 1
                    if same_count >= need_rounds and (exp_sz == 0 or st.st_size > 0):
                        return True, dest_file
                except OSError:
                    same_count = 0
                    prev_sig = None
            time.sleep(poll_interval)

        if os.path.isfile(dest_file):
            try:
                sz = os.path.getsize(dest_file)
                if exp_sz is None or exp_sz == 0 or sz > 0:
                    return True, dest_file
            except OSError:
                pass
        return False, dest_file

    @classmethod
    def fetch_item_to_temp(cls, device, folder_parts, file_name, dest_dir, timeout_sec=8.0, poll_interval=0.15):
        """MTP cihazındaki tekil bir dosyayı verilen geçici klasöre kopyalar ve oluşan yerel dosya yolunu döndürür."""
        safe_name = sanitize_single_filename(file_name)
        with com_shell() as shell:
            folder_obj = cls.resolve_folder_object(shell, device, folder_parts)
            if not folder_obj:
                raise FileNotFoundError("Klasör nesnesine erişilemedi.")
            target_item = next(
                (it for it in folder_obj.Items() if not cls.is_real_folder(it) and cls.get_item_real_name(it) == safe_name),
                None
            )
            if not target_item:
                raise FileNotFoundError(f"Dosya bulunamadı: {safe_name}")

            os.makedirs(dest_dir, exist_ok=True)
            dest_root = os.path.realpath(os.path.abspath(dest_dir))
            dest_file = os.path.realpath(os.path.abspath(os.path.join(dest_root, safe_name)))
            if os.path.normcase(os.path.commonpath([dest_root, dest_file])) != os.path.normcase(dest_root):
                raise ValueError(f"Hedef dosya geçici klasör dışına taşamaz: {safe_name}")
            if os.path.isfile(dest_file):
                try:
                    os.remove(dest_file)
                except OSError:
                    pass

            dest_ns = shell.Namespace(dest_dir)
            exp_sz = cls.extract_item_size_bytes(target_item, folder_obj)
            ok, out_path = cls.copy_item_reliable(
                dest_ns, target_item, dest_dir, safe_name,
                timeout_sec=timeout_sec, poll_interval=poll_interval,
                expected_size=(exp_sz if exp_sz > 0 else None),
            )
            if ok and os.path.isfile(out_path):
                return out_path
            raise FileNotFoundError(f"Geçici önizleme dosyası oluşturulamadı: {safe_name}")

    @staticmethod
    def format_file_size(size_bytes):
        """Dosya boyutunu okunabilir formata çevir."""
        return _fmt_file_size(size_bytes)

    ARCHIVE_FOLDER_EXTENSIONS = (
        '.zip', '.cab', '.lzh', '.7z', '.rar', '.tar', '.gz', '.tgz', '.bz2', '.xz', '.zst', '.iso'
    )

    @classmethod
    def get_item_real_name(cls, item):
        """COM öğesinin gerçek adını döndürür; dosya sistemi dosyalarında (.url/.lnk vb.) gizli uzantıyı Path üzerinden korur."""
        name = str(getattr(item, "Name", "") or "")
        try:
            if not cls.is_real_folder(item) and getattr(item, "IsFileSystem", False):
                item_path = str(getattr(item, "Path", "") or "")
                if item_path and not item_path.startswith("::"):
                    base = os.path.basename(item_path.rstrip("\\/"))
                    if base:
                        return base
        except Exception:
            pass
        return name

    @classmethod
    def is_real_folder(cls, item):
        """Windows Shell öğesinin gerçekten bir klasör mü yoksa klasör gibi görünen bir arşiv dosyası mı olduğunu belirler."""
        try:
            if not item or not item.IsFolder:
                return False
            if getattr(item, "IsFileSystem", False):
                item_path = getattr(item, "Path", "") or ""
                if item_path and os.path.isfile(item_path):
                    return False
            else:
                name_lower = str(getattr(item, "Name", "") or "").lower()
                if name_lower.endswith(cls.ARCHIVE_FOLDER_EXTENSIONS):
                    return False
            return True
        except Exception:
            return False

    @classmethod
    def has_subfolders(cls, item):
        """Verilen Shell klasör öğesinin ağaçta gösterilecek alt klasörü olup olmadığını kontrol eder."""
        try:
            item_path = getattr(item, "Path", "") or ""
            if getattr(item, "IsFileSystem", False) and item_path and os.path.isdir(item_path):
                try:
                    with os.scandir(item_path) as it:
                        for entry in it:
                            if (
                                entry.is_dir(follow_symlinks=False)
                                and not is_system_or_excluded_folder(entry.name, skip_dot=True)
                            ):
                                return True
                except OSError:
                    return False
                return False

            sub_count = 0
            for subitem in item.GetFolder.Items():
                if cls.is_real_folder(subitem):
                    sub_name = getattr(subitem, "Name", "") or ""
                    if not is_system_or_excluded_folder(sub_name, skip_dot=True):
                        return True
                sub_count += 1
                if sub_count > 100:
                    break
        except Exception:
            pass
        return False

