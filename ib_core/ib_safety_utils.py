import atexit
import ctypes
import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
from ib_core.ib_logger import get_logger

_logger = get_logger("ib_safety_utils")

SYSTEM_EXCLUDED_FOLDERS = frozenset({"$RECYCLE.BIN", "System Volume Information"})

WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
})

DANGEROUS_EXECUTABLE_EXTS = frozenset({
    ".exe", ".bat", ".cmd", ".com", ".msi", ".msp", ".scr", ".vbs", ".vbe",
    ".js", ".jse", ".wsf", ".wsh", ".ps1", ".psm1", ".reg", ".lnk", ".pif",
    ".hta", ".cpl", ".inf", ".jar",
    ".py", ".pyw", ".chm", ".url", ".docm", ".xlsm", ".pptm", ".iso", ".msix", ".msc",
})

_SESSION_PREVIEW_DIR = None
_PREVIEW_CLEANUP_REGISTERED = False


def safe_normpath(path):
    """Verilen yolu normalize eder; boş metin verildiğinde '.' yerine boş dize '' döndürür."""
    cleaned = str(path or "").strip()
    if not cleaned:
        return ""
    return os.path.normpath(cleaned)


def resolve_app_local_file_path(app, item_name, device=None):
    """Ana pencere bağlamındaki yerel/USB klasörden seçili dosyanın tam yerel yolunu çözümler."""
    dev = device if device is not None else getattr(app, "current_device", None)
    if not dev or dev.get("type") not in ("DISK", "USB"):
        return None
    folder_obj = getattr(app, "current_folder_object", None)
    real_dir = getattr(getattr(folder_obj, "Self", None), "Path", "") if folder_obj else ""
    if real_dir and os.path.isdir(real_dir):
        return os.path.join(real_dir, item_name)
    root_path = dev.get("path") or ""
    parts = list(getattr(app, "current_folder_parts", []) or [])
    sub_parts = parts[1:] if len(parts) > 1 else []
    return os.path.join(root_path, *sub_parts, item_name)


def resolve_lnk_target(lnk_path):
    """Windows .lnk kısayol dosyasının gösterdiği yerel dosya veya klasör yolunu çalıştırmadan COM üzerinden çözümler."""
    norm = safe_normpath(lnk_path)
    if not norm or not norm.lower().endswith(".lnk") or not os.path.isfile(norm) or os.name != "nt":
        return None
    abs_lnk = os.path.abspath(norm)

    import pythoncom
    import win32com.client

    com_inited = False
    target = ""
    try:
        try:
            pythoncom.CoInitialize()
            com_inited = True
        except Exception:
            com_inited = False

        try:
            wsh = win32com.client.Dispatch("WScript.Shell")
            shortcut = wsh.CreateShortcut(abs_lnk)
            target = str(getattr(shortcut, "TargetPath", "") or "").strip()
        except Exception:
            target = ""

        if not target:
            try:
                shell = win32com.client.Dispatch("Shell.Application")
                parent_ns = shell.Namespace(os.path.dirname(abs_lnk))
                shell_item = parent_ns.ParseName(os.path.basename(abs_lnk)) if parent_ns else None
                link_obj = getattr(shell_item, "GetLink", None) if shell_item else None
                target = str(getattr(link_obj, "Path", "") or "").strip()
            except Exception:
                target = ""
    finally:
        if com_inited:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass

    if not target or target.startswith("::"):
        return None
    expanded = os.path.expandvars(target).strip()
    if not expanded or expanded.startswith("::"):
        return None
    norm_target = os.path.normpath(expanded)
    if len(norm_target) == 2 and norm_target[1] == ":":
        norm_target += "\\"
    return norm_target


def normalize_rel_path(rel_path):
    """Göreli dosya/klasör yolunu Windows ayırıcısıyla normalize eder ve başlangıç ayırıcılarını temizler."""
    cleaned = str(rel_path or "").strip()
    if not cleaned:
        return ""
    return cleaned.replace("/", "\\").lstrip("\\")


def sanitize_single_filename(name):
    """COM/MTP kaynaklı tekil dosya/klasör adının yol ayracı, sürücü öneki veya '..' içermediğini doğrular."""
    raw = str(name or "").strip()
    if not raw or raw in (".", ".."):
        raise ValueError(f"Geçersiz dosya/klasör adı: {name!r}")
    if "/" in raw or "\\" in raw or ":" in raw or "\x00" in raw:
        raise ValueError(f"Yol geçişi veya geçersiz karakter içeren ad engellendi: {name!r}")
    return raw


def send_to_recycle_bin(file_path):
    """Windows üzerinde dosyayı kalıcı silmek yerine SHFileOperationW (FOF_ALLOWUNDO) ile Geri Dönüşüm Kutusu'na gönderir."""
    norm = safe_normpath(file_path)
    if not norm or not os.path.exists(norm) or os.name != "nt":
        return False
    try:
        from ctypes import wintypes

        class _SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("wFunc", wintypes.UINT),
                ("pFrom", wintypes.LPCWSTR),
                ("pTo", wintypes.LPCWSTR),
                ("fFlags", ctypes.c_uint16),
                ("fAnyOperationsAborted", wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", wintypes.LPCWSTR),
            ]

        op = _SHFILEOPSTRUCTW()
        op.wFunc = 3  # FO_DELETE
        op.pFrom = os.path.abspath(norm) + "\0\0"
        op.fFlags = 0x0040 | 0x0010 | 0x0004 | 0x0400  # FOF_ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
        res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
        return res == 0 and not op.fAnyOperationsAborted
    except Exception:
        return False


def is_reparse_or_symlink(path):
    """Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür."""
    if not path:
        return False
    try:
        if os.path.islink(path):
            return True
        reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
        return bool(attrs & reparse_flag)
    except OSError:
        return False


def is_windows_reserved_name(name):
    """Verilen dosya veya klasör adının Windows tarafından ayrılmış aygıt adlarından (CON, NUL vb.) biri olup olmadığını döndürür."""
    cleaned = str(name or "").strip()
    if not cleaned:
        return False
    base = cleaned.split(".", 1)[0].strip().upper()
    return base in WINDOWS_RESERVED_NAMES


def is_system_or_excluded_folder(folder_name, skip_dot=True):
    """Klasör adının yedekleme/tarama dışında bırakılan nokta veya Windows sistem klasörü olup olmadığını döndürür."""
    if not folder_name:
        return False
    return bool((skip_dot and folder_name.startswith(".")) or folder_name in SYSTEM_EXCLUDED_FOLDERS)


def is_hidden_or_system_stat(st_obj):
    """Windows stat sonucundan Hidden veya System özniteliğinin varlığını döndürür."""
    attrs = getattr(st_obj, "st_file_attributes", 0)
    return bool(attrs & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM))


def is_hidden_or_system_path(path):
    """Verilen dosya sistemi yolunun Windows Hidden veya System özniteliğine sahip olup olmadığını döndürür."""
    if not path:
        return False
    try:
        return is_hidden_or_system_stat(os.stat(path))
    except OSError:
        return False


def validate_windows_path_length(path, limit=260):
    """Dosya veya klasör tam yolunun Windows MAX_PATH karakter sınırını aşıp aşmadığını doğrular."""
    norm = os.path.normpath(str(path or "").strip())
    if not norm:
        return True, ""
    if len(norm) > int(limit):
        return False, f"Hedef yol uzunluğu Windows {limit} karakter sınırını aşıyor ({len(norm)} karakter)."
    return True, ""


def is_circular_backup_path(source_dir, target_dir):
    """Hedef klasörün kaynak klasörle aynı ya da onun alt klasörü olup olmadığını (döngüsel yedekleme) kontrol eder."""
    src_raw = str(source_dir or "").strip()
    tgt_raw = str(target_dir or "").strip()
    if not src_raw or not tgt_raw:
        return False
    if src_raw.startswith("::") or tgt_raw.startswith("::"):
        return False
    src_drv, _ = os.path.splitdrive(src_raw)
    tgt_drv, _ = os.path.splitdrive(tgt_raw)
    if not src_drv or not tgt_drv:
        return False
    src_abs = os.path.abspath(os.path.normpath(src_raw))
    tgt_abs = os.path.abspath(os.path.normpath(tgt_raw))
    try:
        common = os.path.commonpath([src_abs, tgt_abs])
    except ValueError:
        return False
    return os.path.normcase(common) == os.path.normcase(src_abs)


def _find_existing_ancestor(path_str):
    """Disk boş alanı sorgusu için verilen yolun veya mevcut en yakın üst dizininin yolunu döndürür."""
    cur = os.path.abspath(os.path.normpath(str(path_str or "").strip()))
    while cur and not os.path.exists(cur):
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return cur if (cur and os.path.exists(cur)) else ""


def check_disk_space_for_tasks(dest_size_pairs, safety_margin=0.05):
    """Hedef sürücülerde planlanan kopyalama/geri yükleme için yeterli boş alan olup olmadığını kontrol eder."""
    drive_totals = {}
    drive_probe = {}
    for dest_dir, size_bytes in (dest_size_pairs or []):
        sz = max(0, int(size_bytes or 0))
        if not dest_dir or sz <= 0:
            continue
        norm = os.path.abspath(os.path.normpath(str(dest_dir).strip()))
        drv, _ = os.path.splitdrive(norm)
        key = drv.upper() if drv else norm
        drive_totals[key] = drive_totals.get(key, 0) + sz
        if key not in drive_probe:
            drive_probe[key] = _find_existing_ancestor(norm)

    insufficient = []
    margin_mult = 1.0 + max(0.0, float(safety_margin or 0.0))
    for drv_key, req_bytes in drive_totals.items():
        probe_path = drive_probe.get(drv_key, "")
        if not probe_path:
            continue
        try:
            free_bytes = int(shutil.disk_usage(probe_path).free)
        except OSError:
            continue
        needed_with_margin = int(req_bytes * margin_mult)
        if free_bytes < needed_with_margin:
            insufficient.append({
                "drive": drv_key,
                "required_bytes": needed_with_margin,
                "free_bytes": free_bytes,
            })
    return insufficient


def atomic_copy_file(src_path, dst_path):
    """Yerel dosyayı önce geçici '.ib_tmp_' dosyasına kopyalar, boyutunu doğrular ve atomik olarak hedefe taşır."""
    if not os.path.isfile(src_path):
        raise FileNotFoundError(f"Kaynak dosya bulunamadı: {src_path}")
    src_size = int(os.path.getsize(src_path))
    dest_dir = os.path.dirname(os.path.abspath(dst_path))
    os.makedirs(dest_dir, exist_ok=True)
    tmp_path = None
    try:
        fd, tmp_path = tempfile.mkstemp(prefix=".ib_tmp_", suffix=".part", dir=dest_dir)
        os.close(fd)
        shutil.copy2(src_path, tmp_path)
        copied_size = int(os.path.getsize(tmp_path))
        if copied_size != src_size:
            raise IOError(
                f"Dosya boyut doğrulaması başarısız ({os.path.basename(dst_path)}): "
                f"beklenen {src_size} B, yazılan {copied_size} B"
            )
        os.replace(tmp_path, dst_path)
        tmp_path = None
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def get_session_preview_dir():
    """Bu uygulama oturumuna özel geçici önizleme klasörünü oluşturur ve kapanışta otomatik temizlik kaydeder."""
    global _SESSION_PREVIEW_DIR, _PREVIEW_CLEANUP_REGISTERED
    if _SESSION_PREVIEW_DIR and os.path.isdir(_SESSION_PREVIEW_DIR):
        return _SESSION_PREVIEW_DIR
    _SESSION_PREVIEW_DIR = tempfile.mkdtemp(prefix="ib_preview_")
    if not _PREVIEW_CLEANUP_REGISTERED:
        atexit.register(cleanup_session_preview_dir)
        _PREVIEW_CLEANUP_REGISTERED = True
    return _SESSION_PREVIEW_DIR


def cleanup_session_preview_dir():
    """Oturum boyunca oluşturulan geçici önizleme klasörünü ve içindeki hassas dosyaları güvenli şekilde temizler."""
    global _SESSION_PREVIEW_DIR
    target = _SESSION_PREVIEW_DIR
    _SESSION_PREVIEW_DIR = None
    if target and os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=True)


def is_dangerous_executable(file_path):
    """Verilen dosya yolunun Windows'ta doğrudan kod çalıştırabilen tehlikeli bir uzantıya sahip olup olmadığını döndürür."""
    ext = os.path.splitext(str(file_path or "").strip())[1].lower()
    return ext in DANGEROUS_EXECUTABLE_EXTS


def confirm_open_executable(file_path, parent=None):
    """Çalıştırılabilir uzantılı bir dosya açılmadan önce kullanıcıdan açık güvenlik onayı alır."""
    if not is_dangerous_executable(file_path):
        return True
    from tkinter import messagebox

    fname = os.path.basename(str(file_path or ""))
    return bool(messagebox.askyesno(
        "Güvenlik Uyarısı — Çalıştırılabilir Dosya",
        f"'{fname}' doğrudan çalıştırılabilir bir dosya türüdür.\n\n"
        "Yalnızca kaynağına tamamen güvendiğiniz dosyaları açmanız önerilir.\n"
        "Bu dosyayı yine de çalıştırmak / açmak istiyor musunuz?",
        icon="warning",
        parent=parent,
    ))


def safe_open_file(file_path, parent=None, show_errors=True):
    """Dosya veya klasörü çalıştırılabilir güvenlik onayından geçirerek varsayılan Windows uygulamasıyla güvenli biçimde açar."""
    norm_path = safe_normpath(file_path)
    if not norm_path or not os.path.exists(norm_path):
        if show_errors:
            from tkinter import messagebox

            messagebox.showwarning("Dosya Yok", f"Hedef bulunamadı:\n{file_path}", parent=parent)
        return False
    if os.path.isfile(norm_path) and not confirm_open_executable(norm_path, parent=parent):
        return False
    try:
        os.startfile(norm_path)
        return True
    except OSError as exc:
        if show_errors:
            from tkinter import messagebox

            messagebox.showerror("Açma Hatası", f"Dosya/klasör açılamadı:\n{exc}", parent=parent)
        return False


def reveal_in_explorer(file_path):
    """Verilen dosya veya klasörü Windows Gezgini içinde seçili olarak gösterir (boşluklu ve özel karakterli yollar dahil)."""
    norm_path = safe_normpath(file_path)
    if not norm_path or not os.path.exists(norm_path):
        return False
    abs_path = os.path.abspath(norm_path)
    if os.path.isdir(abs_path):
        try:
            subprocess.Popen(["explorer", abs_path])
            return True
        except OSError:
            return False

    if os.name == "nt":
        pidl = None
        com_inited = False
        try:
            ole32 = ctypes.windll.ole32
            shell32 = ctypes.windll.shell32
            ole32.CoInitialize.argtypes = [ctypes.c_void_p]
            ole32.CoInitialize.restype = ctypes.c_long
            shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
            shell32.ILCreateFromPathW.restype = ctypes.c_void_p
            shell32.SHOpenFolderAndSelectItems.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint,
                ctypes.c_void_p,
                ctypes.c_ulong,
            ]
            shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
            shell32.ILFree.argtypes = [ctypes.c_void_p]
            shell32.ILFree.restype = None

            hr_com = ole32.CoInitialize(None)
            com_inited = hr_com in (0, 1)
            pidl = shell32.ILCreateFromPathW(abs_path)
            if pidl:
                hr_sel = shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
                if hr_sel == 0:
                    return True
        except Exception:
            pass
        finally:
            if pidl:
                try:
                    ctypes.windll.shell32.ILFree(pidl)
                except Exception:
                    pass
            if com_inited:
                try:
                    ctypes.windll.ole32.CoUninitialize()
                except Exception:
                    pass

    try:
        # Yedek yol: tırnak /select, anahtarının dışına değil yalnızca dosya yolunun etrafına konmalıdır
        subprocess.Popen(f'explorer /select,"{abs_path}"')
        return True
    except OSError:
        return False


def compute_file_sha256(file_path, max_mb=None, cancel_check=None, chunk_size=65536):
    """Belirtilen yerel dosyanın SHA-256 özetini parçalı okuma ile hesaplar; boyut aşımında 'OVERSIZE', iptalde None döndürür."""
    if not file_path or not os.path.isfile(file_path):
        return None
    try:
        if max_mb is not None and os.path.getsize(file_path) > max_mb * 1024 * 1024:
            return "OVERSIZE"
        h = hashlib.sha256()
        with open(file_path, "rb") as fh:
            while True:
                if cancel_check and cancel_check():
                    return None
                chunk = fh.read(chunk_size)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


class SingleInstanceLock:
    """Windows adlandırılmış mutex kullanarak uygulamanın aynı anda birden fazla kez açılmasını engelleyen kilit sınıfı."""

    ERROR_ALREADY_EXISTS = 183

    def __init__(self, mutex_name="Local\\IntelligentBackup_SingleInstance_Mutex"):
        """Tek örnek kilidini verilen Windows mutex adıyla başlatır."""
        self.mutex_name = mutex_name
        self._handle = None
        self.acquired = False

    def acquire(self):
        """Mutex kilidini almayı dener; uygulama zaten açıksa False, ilk örnekse True döndürür."""
        if self._handle:
            return self.acquired
        try:
            k32 = ctypes.windll.kernel32
            handle = k32.CreateMutexW(None, False, self.mutex_name)
            last_err = k32.GetLastError()
            if not handle:
                self.acquired = True
                return True
            if last_err == self.ERROR_ALREADY_EXISTS:
                k32.CloseHandle(handle)
                self._handle = None
                self.acquired = False
                return False
            self._handle = handle
            self.acquired = True
            return True
        except Exception:
            self.acquired = True
            return True

    def release(self):
        """Alınmış Windows mutex tanıtıcısını serbest bırakır."""
        if self._handle:
            try:
                ctypes.windll.kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None
        self.acquired = False


def check_sqlite_integrity(db_path):
    """Verilen SQLite veritabanında PRAGMA integrity_check çalıştırır; (sağlıklı_mı, detay) döndürür."""
    import sqlite3
    if not db_path or db_path == ":memory:" or not os.path.isfile(db_path) or os.path.getsize(db_path) <= 0:
        return True, "ok"
    conn = None
    try:
        conn = sqlite3.connect(db_path, timeout=10.0)
        row = conn.execute("PRAGMA integrity_check").fetchone()
        res = str(row[0] if row else "").strip()
        if res.lower() == "ok":
            return True, "ok"
        return False, res or "integrity_check failed"
    except sqlite3.DatabaseError as err:
        return False, str(err)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def recover_corrupted_sqlite_db(db_path):
    """Bozuk SQLite dosyasını .corrupt yedeğine taşır; varsa sağlıklı .bak dosyasından geri yükler."""
    import glob
    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    corrupt_path = f"{db_path}.corrupt.{ts}"
    try:
        os.replace(db_path, corrupt_path)
    except OSError:
        pass
    for sidecar in (f"{db_path}-wal", f"{db_path}-shm"):
        if os.path.isfile(sidecar):
            try:
                os.remove(sidecar)
            except OSError:
                pass

    candidates = []
    for pat in (f"{db_path}.bak", f"{db_path}.v*.bak"):
        candidates.extend(glob.glob(pat))
    candidates = sorted(set(candidates), key=lambda p: os.path.getmtime(p) if os.path.isfile(p) else 0, reverse=True)
    for bak in candidates:
        ok, _ = check_sqlite_integrity(bak)
        if ok:
            try:
                shutil.copy2(bak, db_path)
                return True, bak
            except OSError:
                continue
    return False, corrupt_path


def ensure_sqlite_db_healthy(db_path):
    """Mevcut SQLite veritabanı bozuksa otomatik karantinaya alır ve sağlıklı .bak yedeğinden kurtarır."""
    ok, detail = check_sqlite_integrity(db_path)
    if ok:
        return True, "ok"
    _logger.error("Bozuk SQLite veritabanı tespit edildi (%s): %s", db_path, detail)
    recovered, info = recover_corrupted_sqlite_db(db_path)
    if recovered:
        _logger.warning("Veritabanı '%s' yedeğinden başarıyla kurtarıldı.", info)
    else:
        _logger.warning("Sağlıklı .bak yedeği bulunamadı; bozuk dosya '%s' olarak ayrıldı ve yeni DB oluşturulacak.", info)
    return recovered, info

