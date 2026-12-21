import re
import shutil
import subprocess
import tkinter as tk
from ib_editor.ib_py_editor_ops import atomic_text_undo

_LEADING_WS_RE = re.compile(r"^([ \t]+)")
EXTERNAL_TOOL_PRIORITY = ("ruff", "black", "flake8")


def clean_python_code(code):
    """Ek paket gerektirmeden satır sonu boşluklarını temizler, satır başı Tab'ı 4 boşluk yapar ve sona tek '\\n' ekler."""
    raw = (code or "").replace("\r\n", "\n").replace("\r", "\n")
    if not raw.strip():
        return ""
    cleaned_lines = []
    for line in raw.split("\n"):
        m = _LEADING_WS_RE.match(line)
        if m:
            lead = m.group(1).replace("\t", "    ")
            line = lead + line[m.end():]
        cleaned_lines.append(line.rstrip(" \t"))
    result = "\n".join(cleaned_lines).rstrip("\n")
    return result + "\n"


def detect_external_formatter():
    """Sistemde ruff, black veya flake8 araçlarından hangisinin kurulu olduğunu öncelik sırasıyla algılar."""
    for tool_name in EXTERNAL_TOOL_PRIORITY:
        path = shutil.which(tool_name)
        if path:
            return tool_name, path
    return None, None


def run_external_formatter(tool_name, tool_path, code, timeout_sec=10.0):
    """Kurulu harici biçimlendiriciyi (ruff/black) veya denetleyiciyi (flake8) PowerShell kullanmadan çalıştırır."""
    if tool_name == "ruff":
        cmd = [tool_path, "format", "--stdin-filename", "editor.py", "-"]
        mode = "format"
    elif tool_name == "black":
        cmd = [tool_path, "--quiet", "-"]
        mode = "format"
    elif tool_name == "flake8":
        cmd = [tool_path, "--stdin-display-name", "editor.py", "-"]
        mode = "lint"
    else:
        return {"ok": False, "mode": "none", "code": None, "messages": f"Desteklenmeyen araç: {tool_name}"}

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
            shell=False,
        )
        stdout, stderr = proc.communicate(input=code, timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            pass
        return {"ok": False, "mode": mode, "code": None, "messages": f"{tool_name} zaman aşımına uğradı."}
    except OSError as exc:
        return {"ok": False, "mode": mode, "code": None, "messages": str(exc)}

    if mode == "format":
        if proc.returncode == 0:
            return {"ok": True, "mode": "format", "code": stdout, "messages": stderr.strip()}
        return {"ok": False, "mode": "format", "code": None, "messages": (stderr or stdout).strip()}
    return {"ok": True, "mode": "lint", "code": None, "messages": (stdout or stderr).strip()}


class PyFormatterMixin:
    """Python editörü için yerleşik kod temizleme ve opsiyonel ruff/black/flake8 biçimlendirme (Ctrl+Shift+F) sağlar."""

    def _apply_formatted_code_single_undo(self, new_code):
        """Biçimlendirilmiş kodu tek bir Undo bloğu içinde editöre uygular ve imleç konumunu korur."""
        current = self.code_text.get("1.0", "end-1c")
        if new_code == current:
            return False
        try:
            cur_line, cur_col = (int(p) for p in str(self.code_text.index("insert")).split("."))
        except (tk.TclError, ValueError):
            cur_line, cur_col = 1, 0

        prev_sup = getattr(self, "_suppress_modified", False)
        self._suppress_modified = True
        try:
            with atomic_text_undo(self.code_text):
                self.code_text.delete("1.0", "end")
                self.code_text.insert("1.0", new_code)
            try:
                self.code_text.edit_modified(False)
            except tk.TclError:
                pass
        finally:
            self._suppress_modified = prev_sup

        new_lines = new_code.split("\n")
        target_line = max(1, min(cur_line, len(new_lines)))
        target_col = min(cur_col, len(new_lines[target_line - 1]))
        self.code_text.mark_set("insert", f"{target_line}.{target_col}")
        self.code_text.see("insert")
        if hasattr(self, "_on_text_modified"):
            self._on_text_modified()
        self._suppress_modified = True
        try:
            self.after_idle(lambda: setattr(self, "_suppress_modified", prev_sup))
        except (tk.TclError, AttributeError):
            self._suppress_modified = prev_sup
        return True

    def format_or_clean_code(self, _event=None):
        """Ctrl+Shift+F ile sistemde varsa ruff/black/flake8, yoksa yerleşik clean_python_code() çalıştırır."""
        if getattr(self, "read_only", False):
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text="🔒 Salt-okunur modda kod biçimlendirilemez")
            return "break"

        code = self.code_text.get("1.0", "end-1c")
        tool_name, tool_path = detect_external_formatter()

        if tool_name in ("ruff", "black"):
            if getattr(self, "_is_formatting_async", False):
                return "break"
            from threading import Thread
            from ib_ui.explorer.ib_window_utils import safe_after

            self._is_formatting_async = True
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text=f"⏳ {tool_name} ile biçimlendiriliyor...")
            done_box = []

            def _fmt_worker():
                done_box.append(run_external_formatter(tool_name, tool_path, code))

            def _poll_fmt():
                if not done_box:
                    safe_after(self, 15, _poll_fmt)
                    return
                self._is_formatting_async = False
                res = done_box[0]
                try:
                    if not self.winfo_exists():
                        return
                except tk.TclError:
                    return
                if res["ok"] and res["code"] is not None:
                    if self.code_text.get("1.0", "end-1c") == code:
                        self._apply_formatted_code_single_undo(res["code"])
                        if hasattr(self, "status_lbl"):
                            self.status_lbl.configure(text=f"✨ {tool_name} ile biçimlendirildi")
                    return
                if hasattr(self, "console_panel") and res["messages"]:
                    self.toggle_console_panel(show=True)
                    self.console_panel.append_text(f"⚠️ {tool_name} uyarısı:\n{res['messages']}\n", "stderr")

            Thread(target=_fmt_worker, daemon=True).start()
            safe_after(self, 15, _poll_fmt)
            return "break"

        cleaned = clean_python_code(code)
        self._apply_formatted_code_single_undo(cleaned)

        if tool_name == "flake8":
            from threading import Thread
            from ib_ui.explorer.ib_window_utils import safe_after

            def _lint_worker():
                res = run_external_formatter(tool_name, tool_path, cleaned)

                def _done():
                    try:
                        if not self.winfo_exists():
                            return
                    except tk.TclError:
                        return
                    if res["messages"] and hasattr(self, "console_panel"):
                        self.toggle_console_panel(show=True)
                        self.console_panel.append_text(f"🔎 flake8 uyarıları:\n{res['messages']}\n", "stderr")
                        if hasattr(self, "status_lbl"):
                            self.status_lbl.configure(text="✨ Temizlendi — flake8 uyarıları konsolda")
                    elif hasattr(self, "status_lbl"):
                        self.status_lbl.configure(text="✨ Temizlendi — flake8 uyarısı yok")

                safe_after(self, 0, _done)

            Thread(target=_lint_worker, daemon=True).start()
        elif hasattr(self, "status_lbl"):
            self.status_lbl.configure(text="✨ Yerleşik temizleyici ile düzenlendi (harici biçimlendirici yok)")
        return "break"
