"""Windows için saf ctypes tabanlı iki yönlü sürükle-bırak (SetWindowSubclass WM_DROPFILES ve OLE DoDragDrop Kopyala) motoru."""

import ctypes
from ctypes import (
    POINTER,
    WINFUNCTYPE,
    byref,
    c_int,
    c_long,
    c_short,
    c_size_t,
    c_ssize_t,
    c_ubyte,
    c_uint,
    c_uint16,
    c_uint32,
    c_void_p,
)
from ctypes import wintypes
import os
import queue
from typing import Callable, List, Optional, Tuple
import uuid

from ib_core.ib_file_clipboard import normalize_local_clipboard_paths
from ib_ui.explorer.ib_window_utils import safe_after

WM_DROPFILES = 0x0233
WM_COPYGLOBALDATA = 0x0049
WM_NCDESTROY = 0x0082
MSGFLT_ALLOW = 1
VK_LBUTTON = 0x01

DROPEFFECT_NONE = 0
DROPEFFECT_COPY = 1

MK_LBUTTON = 0x0001
S_OK = 0
S_FALSE = 1
E_NOINTERFACE = -2147467262  # 0x80004002 (signed HRESULT)
DRAGDROP_S_DROP = 0x00040100
DRAGDROP_S_CANCEL = 0x00040101
DRAGDROP_S_USEDEFAULTCURSORS = 0x00040102

_IID_IUNKNOWN = "00000000-0000-0000-C000-000000000046"
_IID_IDROP_SOURCE = "00000121-0000-0000-C000-000000000046"
_IID_IDATA_OBJECT = "0000010E-0000-0000-C000-000000000046"

_SUBCLASSPROC_TYPE = (
    WINFUNCTYPE(
        c_ssize_t,
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
        c_size_t,
        c_size_t,
    )
    if os.name == "nt"
    else None
)

_WIN32_LIBS = None
_ACTIVE_HOOKS: set = set()
_NEXT_SUBCLASS_ID = 0x49420001


class _GUID(ctypes.Structure):
    """COM/OLE arayüz kimliği (GUID) yapısı."""

    _fields_ = [
        ("Data1", c_uint32),
        ("Data2", c_uint16),
        ("Data3", c_uint16),
        ("Data4", c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, guid_str: str) -> "_GUID":
        """Metin biçimindeki GUID değerini little-endian _GUID yapısına dönüştürür."""
        return cls.from_buffer_copy(uuid.UUID(guid_str).bytes_le)

    def matches(self, guid_str: str) -> bool:
        """Bu GUID değerinin verilen metin GUID ile eşit olup olmadığını döndürür."""
        return bytes(self) == uuid.UUID(guid_str).bytes_le


def _get_win32_libs():
    """Global windll nesnelerini kirletmeyen özel (user32, shell32, ole32, comctl32) WinDLL örneklerini önbellekleyip döndürür."""
    global _WIN32_LIBS
    if os.name != "nt":
        return None, None, None, None
    if _WIN32_LIBS is not None:
        return _WIN32_LIBS

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    ole32 = ctypes.WinDLL("ole32", use_last_error=True)
    comctl32 = ctypes.WinDLL("comctl32", use_last_error=True)

    user32.ReleaseCapture.argtypes = []
    user32.ReleaseCapture.restype = wintypes.BOOL

    user32.GetAsyncKeyState.argtypes = [c_int]
    user32.GetAsyncKeyState.restype = c_short

    change_filter = getattr(user32, "ChangeWindowMessageFilterEx", None)
    if change_filter is not None:
        change_filter.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.DWORD, c_void_p]
        change_filter.restype = wintypes.BOOL

    comctl32.SetWindowSubclass.argtypes = [wintypes.HWND, _SUBCLASSPROC_TYPE, c_size_t, c_size_t]
    comctl32.SetWindowSubclass.restype = wintypes.BOOL

    comctl32.RemoveWindowSubclass.argtypes = [wintypes.HWND, _SUBCLASSPROC_TYPE, c_size_t]
    comctl32.RemoveWindowSubclass.restype = wintypes.BOOL

    comctl32.DefSubclassProc.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    comctl32.DefSubclassProc.restype = c_ssize_t

    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
    shell32.DragAcceptFiles.restype = None

    shell32.DragQueryFileW.argtypes = [c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    shell32.DragQueryFileW.restype = wintypes.UINT

    shell32.DragFinish.argtypes = [c_void_p]
    shell32.DragFinish.restype = None

    shell32.SHParseDisplayName.argtypes = [
        wintypes.LPCWSTR, c_void_p, POINTER(c_void_p), c_uint32, POINTER(c_uint32)
    ]
    shell32.SHParseDisplayName.restype = c_long

    shell32.ILFindLastID.argtypes = [c_void_p]
    shell32.ILFindLastID.restype = c_void_p

    shell32.SHCreateDataObject.argtypes = [
        c_void_p, c_uint, POINTER(c_void_p), c_void_p, POINTER(_GUID), POINTER(c_void_p)
    ]
    shell32.SHCreateDataObject.restype = c_long

    ole32.CoTaskMemFree.argtypes = [c_void_p]
    ole32.CoTaskMemFree.restype = None

    ole32.OleInitialize.argtypes = [c_void_p]
    ole32.OleInitialize.restype = c_long

    ole32.OleUninitialize.argtypes = []
    ole32.OleUninitialize.restype = None

    ole32.DoDragDrop.argtypes = [c_void_p, c_void_p, c_uint32, POINTER(c_uint32)]
    ole32.DoDragDrop.restype = c_long

    _WIN32_LIBS = (user32, shell32, ole32, comctl32)
    return _WIN32_LIBS


def is_left_mouse_button_down() -> bool:
    """Windows üzerinde sol fare tuşunun fiziksel olarak basılı olup olmadığını güvenli biçimde kontrol eder."""
    if os.name != "nt":
        return False
    user32, _shell32, _ole32, _comctl32 = _get_win32_libs()
    if user32 is None:
        return False
    try:
        return bool(int(user32.GetAsyncKeyState(VK_LBUTTON)) & 0x8000)
    except Exception:
        return False


def extract_hdrop_paths(hdrop: int) -> List[str]:
    """WM_DROPFILES HDROP tutamacından tüm Unicode (Türkçe uyumlu) dosya ve klasör yollarını okur."""
    if os.name != "nt" or not hdrop:
        return []
    _user32, shell32, _ole32, _comctl32 = _get_win32_libs()
    if shell32 is None:
        return []
    hdrop_ptr = c_void_p(int(hdrop))
    count = int(shell32.DragQueryFileW(hdrop_ptr, 0xFFFFFFFF, None, 0))
    paths: List[str] = []
    for idx in range(count):
        length = int(shell32.DragQueryFileW(hdrop_ptr, idx, None, 0))
        if length <= 0:
            continue
        buf = ctypes.create_unicode_buffer(length + 2)
        copied = int(shell32.DragQueryFileW(hdrop_ptr, idx, buf, length + 2))
        if copied > 0 and buf.value:
            paths.append(buf.value)
    return paths


class WinDropTargetHook:
    """Bir Tkinter bileşeninin Win32 HWND penceresine güvenli SetWindowSubclass + SimpleQueue WM_DROPFILES kancası takar."""

    def __init__(
        self,
        widget,
        on_files_dropped: Callable[[List[str]], None],
        drop_queue: Optional[queue.SimpleQueue] = None,
    ) -> None:
        """Belirtilen widget için Windows dosya bırakma (WM_DROPFILES) kancasını kurar."""
        self.widget = widget
        self.on_files_dropped = on_files_dropped
        self._owns_queue = drop_queue is None
        self._queue: queue.SimpleQueue = drop_queue if drop_queue is not None else queue.SimpleQueue()
        self._drain_after_id = None
        self._hwnd: Optional[int] = None
        self._subclass_id: int = 0
        self._subclass_cb = None
        self._active = False
        self._install()
        if self._active and self._owns_queue:
            self._schedule_own_drain()

    def _schedule_own_drain(self) -> None:
        """Kanca kendi kuyruğuna sahipse ana iş parçacığında hafif kuyruk boşaltma zamanlayıcısı planlar."""
        if not self._active or not self._owns_queue or self.widget is None:
            return
        self._drain_after_id = safe_after(self.widget, 60, self._drain_own_queue)

    def _drain_own_queue(self) -> None:
        """Kuyruğa bırakılmış dosya yollarını ana Tkinter iş parçacığında tüketip geri çağrıya iletir."""
        self._drain_after_id = None
        if not self._active:
            return
        while True:
            try:
                paths = self._queue.get_nowait()
            except queue.Empty:
                break
            if paths and callable(self.on_files_dropped):
                try:
                    self.on_files_dropped(paths)
                except Exception:
                    pass
        if self._active:
            self._schedule_own_drain()

    def _install(self) -> None:
        """HWND üzerinde SetWindowSubclass, DragAcceptFiles ve UIPI mesaj filtresini etkinleştirir."""
        global _NEXT_SUBCLASS_ID
        if os.name != "nt" or self.widget is None:
            return
        try:
            self.widget.update_idletasks()
        except Exception:
            pass
        try:
            hwnd = int(self.widget.winfo_id())
        except Exception:
            return
        if not hwnd:
            return
        user32, shell32, _ole32, comctl32 = _get_win32_libs()
        if user32 is None or shell32 is None or comctl32 is None or _SUBCLASSPROC_TYPE is None:
            return

        subclass_id = _NEXT_SUBCLASS_ID
        _NEXT_SUBCLASS_ID += 1
        self._subclass_id = subclass_id
        self._hwnd = hwnd

        def _subclass_proc(h_wnd, msg, wparam, lparam, uid, _ref_data):
            try:
                if msg == WM_DROPFILES:
                    paths: List[str] = []
                    hdrop_val = int(wparam or 0)
                    try:
                        if hdrop_val:
                            paths = extract_hdrop_paths(hdrop_val)
                    finally:
                        if hdrop_val:
                            try:
                                shell32.DragFinish(c_void_p(hdrop_val))
                            except Exception:
                                pass
                    if paths:
                        self._queue.put(paths)
                    return 0
                if msg == WM_NCDESTROY:
                    self._active = False
                    self._hwnd = None
                    cb = self._subclass_cb
                    if cb is not None:
                        try:
                            comctl32.RemoveWindowSubclass(h_wnd, cb, uid)
                        except Exception:
                            pass
                    _ACTIVE_HOOKS.discard(self)
                    self._subclass_cb = None
                    return comctl32.DefSubclassProc(h_wnd, msg, wparam, lparam)
                return comctl32.DefSubclassProc(h_wnd, msg, wparam, lparam)
            except Exception:
                try:
                    return comctl32.DefSubclassProc(h_wnd, msg, wparam, lparam)
                except Exception:
                    return 0

        cb = _SUBCLASSPROC_TYPE(_subclass_proc)
        self._subclass_cb = cb
        _ACTIVE_HOOKS.add(self)
        ok = comctl32.SetWindowSubclass(hwnd, cb, subclass_id, 0)
        if not ok:
            _ACTIVE_HOOKS.discard(self)
            self._subclass_cb = None
            self._hwnd = None
            self._subclass_id = 0
            return

        try:
            shell32.DragAcceptFiles(hwnd, True)
        except Exception:
            pass

        change_filter = getattr(user32, "ChangeWindowMessageFilterEx", None)
        if change_filter is not None:
            try:
                change_filter(hwnd, WM_DROPFILES, MSGFLT_ALLOW, None)
                change_filter(hwnd, WM_COPYGLOBALDATA, MSGFLT_ALLOW, None)
            except Exception:
                pass

        self._active = True

    def unhook(self) -> None:
        """SetWindowSubclass kancasını, zamanlayıcıyı ve DragAcceptFiles kaydını güvenle kaldırır."""
        if self._drain_after_id is not None and self.widget is not None:
            try:
                self.widget.after_cancel(self._drain_after_id)
            except Exception:
                pass
            self._drain_after_id = None

        if not self._active and not self._hwnd and self._subclass_cb is None:
            _ACTIVE_HOOKS.discard(self)
            return

        _user32, shell32, _ole32, comctl32 = _get_win32_libs()
        hwnd = self._hwnd
        cb = self._subclass_cb
        uid = self._subclass_id
        self._active = False
        self._hwnd = None
        self._subclass_id = 0
        if os.name == "nt" and hwnd:
            if comctl32 is not None and cb is not None:
                try:
                    comctl32.RemoveWindowSubclass(hwnd, cb, uid)
                except Exception:
                    pass
            if shell32 is not None:
                try:
                    shell32.DragAcceptFiles(hwnd, False)
                except Exception:
                    pass
        _ACTIVE_HOOKS.discard(self)
        self._subclass_cb = None


class _OleDropSource:
    """Saf ctypes ile uygulanan 5-slotlu COM IDropSource nesnesi."""

    def __init__(self) -> None:
        """IDropSource sanal tablosunu (vtable) ve nesne işaretçisini oluşturur."""
        self._ref_count = 1
        self._qi_cb = None
        self._addref_cb = None
        self._release_cb = None
        self._query_cont_cb = None
        self._give_fb_cb = None
        self._vtable = None
        self._obj = None
        self._ptr_addr: int = 0
        if os.name == "nt":
            self._build_com_object()

    def query_continue_drag(self, escape_pressed: int, key_state: int) -> int:
        """Esc veya sol fare tuşu bırakma durumuna göre sürükleme devam kararını döndürür."""
        if escape_pressed:
            return DRAGDROP_S_CANCEL
        if not (int(key_state) & MK_LBUTTON):
            return DRAGDROP_S_DROP
        return S_OK

    def give_feedback(self, _effect: int) -> int:
        """Windows varsayılan sürükleme imleçlerinin kullanılmasını ister."""
        return DRAGDROP_S_USEDEFAULTCURSORS

    def _build_com_object(self) -> None:
        """COM vtable ve bu nesneye işaret eden tek alanlı struct belleğini kurar."""
        fn_qi = WINFUNCTYPE(c_long, c_void_p, POINTER(_GUID), POINTER(c_void_p))
        fn_ref = WINFUNCTYPE(c_uint32, c_void_p)
        fn_qcd = WINFUNCTYPE(c_long, c_void_p, c_int, c_uint32)
        fn_gf = WINFUNCTYPE(c_long, c_void_p, c_uint32)

        def _qi(this, riid_ptr, ppv_out):
            try:
                if not riid_ptr or not ppv_out:
                    return E_NOINTERFACE
                riid = riid_ptr.contents
                if riid.matches(_IID_IUNKNOWN) or riid.matches(_IID_IDROP_SOURCE):
                    self._ref_count += 1
                    ppv_out[0] = int(this or 0)
                    return S_OK
                ppv_out[0] = 0
                return E_NOINTERFACE
            except Exception:
                return E_NOINTERFACE

        def _addref(_this):
            try:
                self._ref_count += 1
                return self._ref_count
            except Exception:
                return 1

        def _release(_this):
            try:
                self._ref_count = max(0, self._ref_count - 1)
                return self._ref_count
            except Exception:
                return 0

        def _qcd(_this, esc, kstate):
            try:
                return self.query_continue_drag(esc, kstate)
            except Exception:
                return DRAGDROP_S_CANCEL

        def _gf(_this, eff):
            try:
                return self.give_feedback(eff)
            except Exception:
                return DRAGDROP_S_USEDEFAULTCURSORS

        self._qi_cb = fn_qi(_qi)
        self._addref_cb = fn_ref(_addref)
        self._release_cb = fn_ref(_release)
        self._query_cont_cb = fn_qcd(_qcd)
        self._give_fb_cb = fn_gf(_gf)

        vtable_type = c_void_p * 5
        self._vtable = vtable_type(
            ctypes.cast(self._qi_cb, c_void_p),
            ctypes.cast(self._addref_cb, c_void_p),
            ctypes.cast(self._release_cb, c_void_p),
            ctypes.cast(self._query_cont_cb, c_void_p),
            ctypes.cast(self._give_fb_cb, c_void_p),
        )

        class _ComHeader(ctypes.Structure):
            _fields_ = [("lpVtbl", POINTER(c_void_p))]

        self._obj = _ComHeader(ctypes.cast(self._vtable, POINTER(c_void_p)))
        self._ptr_addr = ctypes.addressof(self._obj)

    def as_ptr(self) -> c_void_p:
        """OLE DoDragDrop çağrısına verilecek IDropSource işaretçisini döndürür."""
        if not self._ptr_addr:
            return c_void_p(0)
        return c_void_p(self._ptr_addr)


def create_shell_file_data_object(paths: List[str]) -> Optional[c_void_p]:
    """Yerel dosya/klasör yolları için Windows Shell IDataObject nesnesini oluşturur."""
    if os.name != "nt":
        return None
    valid = normalize_local_clipboard_paths(paths)
    if not valid:
        return None
    _user32, shell32, ole32, _comctl32 = _get_win32_libs()
    if shell32 is None or ole32 is None:
        return None

    allocated_pidls: List[c_void_p] = []
    try:
        parents = {os.path.normcase(os.path.dirname(p)) for p in valid}
        same_parent = len(parents) == 1
        iid = _GUID.from_str(_IID_IDATA_OBJECT)
        data_obj = c_void_p()

        if same_parent:
            parent_dir = os.path.dirname(valid[0])
            pidl_parent = c_void_p()
            sfgao = c_uint32(0)
            hr = shell32.SHParseDisplayName(parent_dir, None, byref(pidl_parent), 0, byref(sfgao))
            if hr != 0 or not pidl_parent.value:
                return None
            allocated_pidls.append(pidl_parent)

            child_ptrs: List[c_void_p] = []
            for p in valid:
                full_pidl = c_void_p()
                hr_i = shell32.SHParseDisplayName(p, None, byref(full_pidl), 0, byref(sfgao))
                if hr_i != 0 or not full_pidl.value:
                    continue
                allocated_pidls.append(full_pidl)
                child = shell32.ILFindLastID(full_pidl)
                if child:
                    child_ptrs.append(c_void_p(child))
            if not child_ptrs:
                return None
            arr = (c_void_p * len(child_ptrs))(*child_ptrs)
            hr_do = shell32.SHCreateDataObject(
                pidl_parent, len(child_ptrs), arr, None, byref(iid), byref(data_obj)
            )
        else:
            abs_ptrs: List[c_void_p] = []
            sfgao = c_uint32(0)
            for p in valid:
                full_pidl = c_void_p()
                hr_i = shell32.SHParseDisplayName(p, None, byref(full_pidl), 0, byref(sfgao))
                if hr_i != 0 or not full_pidl.value:
                    continue
                allocated_pidls.append(full_pidl)
                abs_ptrs.append(full_pidl)
            if not abs_ptrs:
                return None
            arr = (c_void_p * len(abs_ptrs))(*abs_ptrs)
            hr_do = shell32.SHCreateDataObject(
                None, len(abs_ptrs), arr, None, byref(iid), byref(data_obj)
            )

        if hr_do != 0 or not data_obj.value:
            return None
        return data_obj
    except Exception:
        return None
    finally:
        for pidl in allocated_pidls:
            if pidl and pidl.value:
                try:
                    ole32.CoTaskMemFree(pidl)
                except Exception:
                    pass


def _release_com_ptr(ptr: Optional[c_void_p]) -> None:
    """Ham COM arayüz işaretçisi için IUnknown::Release çağrısı yapar."""
    if ptr is None or not getattr(ptr, "value", None):
        return
    try:
        vt = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
        if vt and vt[2]:
            WINFUNCTYPE(c_uint32, c_void_p)(vt[2])(ptr)
    except Exception:
        pass
    ptr.value = None


def start_ole_file_drag(paths: List[str]) -> Tuple[bool, str]:
    """Verilen yerel dosya ve klasörleri yalnızca KOPYALA etkisiyle Windows OLE sürüklemesinde başlatır."""
    if os.name != "nt":
        return False, "unsupported"
    valid = normalize_local_clipboard_paths(paths)
    if not valid:
        return False, "empty"
    user32, _shell32, ole32, _comctl32 = _get_win32_libs()
    if ole32 is None:
        return False, "unsupported"

    hr_ole = int(ole32.OleInitialize(None))
    if hr_ole < 0:
        return False, f"ole_init_failed:{hr_ole}"
    did_init = hr_ole in (0, 1)
    data_obj = None
    drop_src = None
    try:
        data_obj = create_shell_file_data_object(valid)
        if data_obj is None or not data_obj.value:
            return False, "data_object_failed"
        drop_src = _OleDropSource()
        if user32 is not None:
            try:
                user32.ReleaseCapture()
            except Exception:
                pass
        eff = c_uint32(DROPEFFECT_NONE)
        hr_drag = int(ole32.DoDragDrop(data_obj, drop_src.as_ptr(), DROPEFFECT_COPY, byref(eff)))
        if hr_drag == DRAGDROP_S_DROP and (eff.value & DROPEFFECT_COPY):
            return True, "copied"
        if hr_drag == DRAGDROP_S_CANCEL:
            return False, "cancelled"
        return False, "none"
    except Exception as exc:
        return False, f"error:{exc}"
    finally:
        _release_com_ptr(data_obj)
        drop_src = None
        if did_init:
            try:
                ole32.OleUninitialize()
            except Exception:
                pass
