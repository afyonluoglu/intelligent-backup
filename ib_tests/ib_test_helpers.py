"""Tüm test paketleri için ortak Tkinter temizleme ve olay/koşul tabanlı bekleme yardımcıları."""

import re
import sys
import time
import tkinter as tk

_BENIGN_CTK_AFTER_RE = re.compile(
    r'^invalid command name "\d+(?:_windows_set_titlebar_icon'
    r'|_revert_withdraw_after_windows_set_titlebar_color'
    r'|_apply_max_btn|_check_if_scrollbars_needed|_guarded'
    r'|check_dpi_scaling|update|focus_set|<lambda>)"$'
)


def is_benign_ctk_after_error(msg):
    """Mesajın kapatılmış CustomTkinter penceresine ait zararsız arka plan zamanlayıcı hatası olup olmadığını döndürür."""
    return bool(_BENIGN_CTK_AFTER_RE.match(str(msg or "").strip()))


def cancel_tk_after_jobs(root):
    """Tkinter kök penceresinde bekleyen tüm zamanlayıcı (after) görevlerini iptal eder."""
    if root is None:
        return
    for _ in range(2):
        try:
            jobs = root.tk.splitlist(root.tk.call("after", "info"))
        except tk.TclError:
            return
        if not jobs:
            return
        for job_id in jobs:
            try:
                root.after_cancel(job_id)
            except tk.TclError:
                pass


def install_tk_bgerror_filter(root):
    """Yalnızca kapatılmış CustomTkinter pencere zamanlayıcılarını bastırıp gerçek bgerror hatalarını koruyan Tcl filtresi kurar."""
    if root is None or getattr(root, "_ib_bgerror_installed", False):
        return
    root._ib_bgerror_installed = True
    root._ignored_ctk_after_errors = []
    root._real_bg_errors = []

    def _on_bgerror(msg, err_info=""):
        text = str(msg or "").strip()
        if is_benign_ctk_after_error(text):
            root._ignored_ctk_after_errors.append(text)
            return
        ei = str(err_info or "").strip()
        if ei and text in ei:
            detail = ei
        elif ei:
            detail = f"{text}\n{ei}"
        else:
            detail = text
        root._real_bg_errors.append(detail)
        sys.stderr.write(f"[Tk bgerror] {detail}\n")

    try:
        cmd_name = root.register(_on_bgerror)
        root.tk.eval(
            f'proc bgerror {{msg}} {{ set ei [expr {{[info exists ::errorInfo] ? $::errorInfo : ""}}]; '
            f'catch {{ {cmd_name} $msg $ei }} }}'
        )
    except tk.TclError:
        pass


def create_test_ctk_root(withdraw=True):
    """Testler için seçici bgerror filtresi kurulmuş izole bir CustomTkinter kök penceresi oluşturur."""
    import customtkinter as ctk

    root = ctk.CTk()
    if withdraw:
        root.withdraw()
    install_tk_bgerror_filter(root)
    return root


def destroy_tk_root(root):
    """Test sonunda Tkinter kök penceresindeki bekleyen zamanlayıcıları iptal edip pencereyi güvenle yok eder."""
    if root is None:
        return
    install_tk_bgerror_filter(root)
    cancel_tk_after_jobs(root)
    try:
        root.destroy()
    except tk.TclError:
        pass


def wait_until(predicate, timeout_sec=3.0, interval_sec=0.02, on_tick=None):
    """Verilen koşul True dönene kadar (isteğe bağlı UI tick ile) güvenli üst sınırla bekler."""
    deadline = time.monotonic() + max(0.05, float(timeout_sec))
    while time.monotonic() < deadline:
        if on_tick is not None:
            try:
                on_tick()
            except Exception:
                pass
        if predicate():
            return True
        time.sleep(interval_sec)
    if on_tick is not None:
        try:
            on_tick()
        except Exception:
            pass
    return bool(predicate())


def schedule_escape_on_dialog(root, interval_ms=25, timeout_ms=2500):
    """Modal Toplevel iletişim kutusu görünür olana kadar bekleyip güvenli biçimde Esc gönderir; zaman aşımında pencereyi kapatır."""
    state = {"sent": False, "timed_out": False}
    target = {"dlg": None}
    deadline = time.monotonic() + max(0.2, float(timeout_ms) / 1000.0)

    def _tick():
        try:
            if root is None or not root.winfo_exists():
                return
        except tk.TclError:
            return

        if target["dlg"] is not None:
            try:
                if not target["dlg"].winfo_exists():
                    return
                dialogs = [target["dlg"]]
            except tk.TclError:
                return
        else:
            dialogs = []
            try:
                for child in root.winfo_children():
                    try:
                        if child.winfo_exists() and child.winfo_class() == "Toplevel":
                            dialogs.append(child)
                    except tk.TclError:
                        continue
            except tk.TclError:
                return
            if dialogs:
                target["dlg"] = dialogs[-1]

        if dialogs:
            dlg = dialogs[-1]
            try:
                if dlg.winfo_viewable():
                    try:
                        dlg.focus_force()
                    except tk.TclError:
                        pass
                    dlg.event_generate("<Escape>")
                    state["sent"] = True
                    try:
                        if not dlg.winfo_exists():
                            return
                    except tk.TclError:
                        return
            except tk.TclError:
                return
        elif state["sent"]:
            return

        if time.monotonic() >= deadline:
            if dialogs:
                state["timed_out"] = True
                for dlg in dialogs:
                    try:
                        dlg.grab_release()
                    except tk.TclError:
                        pass
                    try:
                        dlg.destroy()
                    except tk.TclError:
                        pass
            return

        try:
            if root.winfo_exists():
                root.after(int(interval_ms), _tick)
        except tk.TclError:
            pass

    if root is not None:
        try:
            root.after(int(interval_ms), _tick)
        except tk.TclError:
            pass
    return state
