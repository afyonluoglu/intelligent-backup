"""Tkinter Frame içine Win32 HWND gömme (SetParent) ile gerçek Edge WebView2 (pywebview) önizleme sunucusu."""

import os
import subprocess
import sys
import threading
import tkinter as tk
from typing import Optional

_EMBED_RUNNER_SCRIPT = r"""
import os, sys, threading, webview

initial_url = sys.argv[1]
title = sys.argv[2]
state = {"win": None, "hwnd": 0}

def _find_hwnd(win_title):
    try:
        import win32gui
        return int(win32gui.FindWindow(None, win_title) or 0)
    except Exception:
        return 0

def _emit_hwnd_loop():
    import time
    for _ in range(80):
        hwnd = _find_hwnd(title)
        if hwnd:
            state["hwnd"] = hwnd
            sys.stdout.write(f"HWND:{hwnd}\n")
            sys.stdout.flush()
            break
        time.sleep(0.05)

class _BridgeApi:
    def report_console(self, level, msg):
        clean = str(msg or "").replace("\n", " ").replace("\r", " ")
        sys.stdout.write(f"CONSOLE:{level}:{clean}\n")
        sys.stdout.flush()

    def report_click_line(self, line_no):
        sys.stdout.write(f"CLICK_LINE:{int(line_no or 1)}\n")
        sys.stdout.flush()

def _load_local_html(win, path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            win.load_html(fh.read())
    except Exception:
        pass

def _stdin_loop():
    while True:
        raw = sys.stdin.readline()
        if not raw:
            break
        cmd = raw.strip()
        if not cmd:
            continue
        if cmd == "QUIT":
            w = state.get("win")
            if w is not None:
                try:
                    w.destroy()
                except Exception:
                    pass
            os._exit(0)
        if cmd.startswith("LOAD_FILE:"):
            path = cmd[10:].strip()
            w = state.get("win")
            if w is not None and path:
                _load_local_html(w, path)
        elif cmd.startswith("SCROLL:"):
            w = state.get("win")
            if w is not None:
                try:
                    ratio = max(0.0, min(1.0, float(cmd[7:].strip())))
                    js = f"window.scrollTo(0, Math.round((document.documentElement.scrollHeight - window.innerHeight) * {ratio}));"
                    w.evaluate_js(js)
                except Exception:
                    pass
        elif cmd.startswith("LOAD:"):
            url = cmd[5:].strip()
            w = state.get("win")
            if w is not None and url:
                try:
                    w.load_url(url)
                except Exception:
                    pass

def _on_shown():
    threading.Thread(target=_emit_hwnd_loop, daemon=True).start()
    threading.Thread(target=_stdin_loop, daemon=True).start()

win = webview.create_window(
    title,
    initial_url,
    width=640,
    height=480,
    frameless=True,
    easy_drag=False,
    hidden=False,
    js_api=_BridgeApi(),
)
state["win"] = win
win.events.shown += _on_shown
webview.start()
"""


class EmbeddedWebViewHost:
    """pywebview (Edge WebView2) yan sürecini Tkinter kapsayıcısının içine HWND ile gömen sınıf."""

    def __init__(self, container: tk.Widget, on_fallback=None, on_console=None, on_click_line=None, on_attached=None) -> None:
        """Gömülü WebView2 yöneticisini hedef Tkinter kapsayıcı bileşeniyle başlatır."""
        self.container = container
        self._on_fallback = on_fallback
        self._on_console = on_console
        self._on_click_line = on_click_line
        self._on_attached = on_attached
        self._proc: Optional[subprocess.Popen] = None
        self._child_hwnd: int = 0
        self._pending_path: str = ""
        self._attached: bool = False
        self._closed: bool = False
        self._unique_title = f"IB_WV2_HOST_{id(self)}_{os.getpid()}"
        self.container.bind("<Configure>", lambda _e: self.sync_geometry(), add="+")

    @staticmethod
    def is_supported() -> bool:
        """Windows ortamında pywebview ve pywin32 gömme desteğinin mevcut olup olmadığını döndürür."""
        if sys.platform != "win32":
            return False
        try:
            import webview  # noqa: F401
            import win32gui  # noqa: F401
            import win32con  # noqa: F401
            return True
        except Exception:
            return False

    def is_attached(self) -> bool:
        """Edge WebView2 penceresi kapsayıcı içine başarıyla gömüldüyse True döndürür."""
        return bool(self._attached and self._child_hwnd and self._proc is not None and self._proc.poll() is None)

    def load_file(self, file_path: str) -> bool:
        """Verilen yerel HTML dosyasını gömülü Edge WebView2 görünümüne önbelleksiz yükler."""
        if self._closed or not file_path:
            return False
        abs_path = os.path.abspath(file_path)
        self._pending_path = abs_path
        url = "file:///" + abs_path.replace("\\", "/")
        if self._proc is None or self._proc.poll() is not None:
            return self._start_process(url)
        try:
            if self._proc.stdin:
                self._proc.stdin.write(f"LOAD_FILE:{abs_path}\n")
                self._proc.stdin.flush()
            return True
        except Exception:
            return False

    def _start_process(self, initial_url: str) -> bool:
        """pywebview yan sürecini başlatır ve HWND bilgisini dinlemeye geçer."""
        if not self.is_supported():
            if callable(self._on_fallback):
                self._on_fallback()
            return False
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-c", _EMBED_RUNNER_SCRIPT, initial_url, self._unique_title],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            threading.Thread(target=self._watch_stdout, daemon=True).start()
            return True
        except Exception:
            self._proc = None
            if callable(self._on_fallback):
                self._on_fallback()
            return False

    def _watch_stdout(self) -> None:
        """Yan süreçten gelen HWND, CONSOLE ve CLICK_LINE bildirimlerini ana UI thread'ine iletir."""
        proc = self._proc
        if proc is None or proc.stdout is None:
            return
        got_hwnd = False
        for line in proc.stdout:
            text = line.strip()
            if text.startswith("HWND:") and not got_hwnd:
                try:
                    hwnd = int(text[5:].strip())
                    if hwnd > 0 and not self._closed:
                        got_hwnd = True
                        self.container.after(0, lambda h=hwnd: self._attach_hwnd(h))
                except Exception:
                    pass
            elif text.startswith("CONSOLE:") and callable(self._on_console):
                parts = text.split(":", 2)
                if len(parts) == 3 and not self._closed:
                    lv, msg = parts[1], parts[2]
                    self.container.after(0, lambda l=lv, m=msg: self._on_console(l, m))
            elif text.startswith("CLICK_LINE:") and callable(self._on_click_line):
                try:
                    ln = int(text[11:].strip())
                    if not self._closed:
                        self.container.after(0, lambda n=ln: self._on_click_line(n))
                except Exception:
                    pass
        if not got_hwnd and not self._closed and callable(self._on_fallback):
            try:
                self.container.after(0, self._on_fallback)
            except Exception:
                pass

    def scroll_to_ratio(self, ratio: float) -> None:
        """Gömülü Edge WebView2 önizlemesini verilen 0.0–1.0 oranına kaydırır."""
        if not self.is_attached() or not self._proc or not self._proc.stdin:
            return
        try:
            r = max(0.0, min(1.0, float(ratio)))
            self._proc.stdin.write(f"SCROLL:{r:.4f}\n")
            self._proc.stdin.flush()
        except Exception:
            pass

    def _attach_hwnd(self, child_hwnd: int) -> None:
        """Edge WebView2 pencere tutamacını Tkinter Frame içine WS_CHILD olarak gömer."""
        if self._closed or not self.container.winfo_exists():
            return
        try:
            import win32con
            import win32gui

            self.container.update_idletasks()
            parent_hwnd = int(self.container.winfo_id())
            style = win32gui.GetWindowLong(child_hwnd, win32con.GWL_STYLE)
            style &= ~(win32con.WS_POPUP | win32con.WS_CAPTION | win32con.WS_THICKFRAME | win32con.WS_BORDER)
            style |= (win32con.WS_CHILD | win32con.WS_VISIBLE | win32con.WS_CLIPCHILDREN | win32con.WS_CLIPSIBLINGS)
            win32gui.SetWindowLong(child_hwnd, win32con.GWL_STYLE, style)
            win32gui.SetParent(child_hwnd, parent_hwnd)
            self._child_hwnd = child_hwnd
            self._attached = True
            self.sync_geometry()
            if self._pending_path and self._proc and self._proc.stdin:
                self._proc.stdin.write(f"LOAD_FILE:{self._pending_path}\n")
                self._proc.stdin.flush()
            top = self.container.winfo_toplevel()
            if top is not None and top.winfo_exists():
                try:
                    win32gui.SetForegroundWindow(int(top.winfo_id()))
                except Exception:
                    pass
            if callable(self._on_attached):
                self._on_attached()
                self.container.after(180, lambda: self._on_attached() if not self._closed else None)
        except Exception:
            if callable(self._on_fallback):
                self._on_fallback()

    def sync_geometry(self) -> None:
        """Gömülü Edge WebView2 penceresini kapsayıcı boyutuna birebir uydurur."""
        if not self.is_attached() or not self.container.winfo_exists():
            return
        try:
            import win32con
            import win32gui

            w = max(10, int(self.container.winfo_width()))
            h = max(10, int(self.container.winfo_height()))
            win32gui.SetWindowPos(
                self._child_hwnd,
                0,
                0,
                0,
                w,
                h,
                win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW,
            )
        except Exception:
            pass

    def set_visible(self, visible: bool) -> None:
        """Görünüm modu değiştiğinde gömülü WebView2 penceresini gizler veya gösterir."""
        if not self.is_attached():
            return
        try:
            import win32con
            import win32gui

            win32gui.ShowWindow(self._child_hwnd, win32con.SW_SHOW if visible else win32con.SW_HIDE)
            if visible:
                self.sync_geometry()
        except Exception:
            pass

    def close(self) -> None:
        """Yan Edge WebView2 sürecini güvenli biçimde sonlandırır."""
        self._closed = True
        self._attached = False
        self._child_hwnd = 0
        proc = self._proc
        self._proc = None
        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write("QUIT\n")
                    proc.stdin.flush()
            except Exception:
                pass
            try:
                proc.terminate()
            except Exception:
                pass
