import os
import queue
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk
from ib_editor.ib_py_run_config import (
    PyRunConfigBar,
    RUN_MODE_SAVE_AND_RUN,
    RUN_MODE_TEMP_IN_PLACE,
    parse_cli_args_safe,
)

_TRACEBACK_FILE_RE = re.compile(r'File "([^"]+)", line (\d+)')


def parse_traceback_links(text):
    """Traceback metnindeki 'File \"...\", line N' eşleşmelerini (start, end, path, line_no) listesi olarak döndürür."""
    if not text:
        return []
    results = []
    for m in _TRACEBACK_FILE_RE.finditer(text):
        results.append((m.start(), m.end(), m.group(1), int(m.group(2))))
    return results


class PythonCodeRunner:
    """Python betiklerini PowerShell kullanmadan izole alt süreçte çalıştıran ve çıktıları canlı aktaran motor."""

    def __init__(self):
        """Çalıştırıcı durumunu ve iş parçacığı güvenli çıktı kuyruğunu başlatır."""
        self.output_queue = queue.Queue(maxsize=2000)
        self._proc = None
        self._lock = threading.Lock()
        self._start_time = 0.0
        self._is_running = False
        self._stopped_by_user = False
        self._temp_script_path = None
        self._run_seq = 0

    @property
    def is_running(self):
        """Alt süreç veya çıkış olayı kuyruğa yazılana kadar çalışma döngüsü aktifse True döndürür."""
        with self._lock:
            return bool(self._is_running)

    def start(self, script_path, python_exe=None, cwd=None, args=None, temp_script_path=None):
        """Verilen Python betiğini izole alt süreçte başlatır ve stdout/stderr okuma iş parçacıklarını açar."""
        with self._lock:
            if self._is_running:
                return False
            self._run_seq += 1
            run_id = self._run_seq
            self.drain_events()
            self._temp_script_path = temp_script_path
            exe = python_exe or sys.executable
            cmd = [exe, "-u", script_path] + list(args or [])
            work_dir = cwd or (os.path.dirname(os.path.abspath(script_path)) or None)
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUNBUFFERED"] = "1"
            if temp_script_path and work_dir:
                prev_pp = env.get("PYTHONPATH", "")
                env["PYTHONPATH"] = f"{work_dir}{os.pathsep}{prev_pp}" if prev_pp else work_dir

            try:
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=work_dir,
                    env=env,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    bufsize=1,
                    creationflags=creationflags,
                    shell=False,
                )
            except OSError as exc:
                self._cleanup_temp_script()
                self.output_queue.put(("stderr", f"Süreç başlatılamadı: {exc}\n"))
                self.output_queue.put(("exit", -1, 0.0, False))
                return False

            self._proc = proc
            self._start_time = time.monotonic()
            self._is_running = True
            self._stopped_by_user = False

        t_out = threading.Thread(target=self._read_stream, args=(proc.stdout, "stdout", run_id), daemon=True)
        t_err = threading.Thread(target=self._read_stream, args=(proc.stderr, "stderr", run_id), daemon=True)
        t_out.start()
        t_err.start()
        threading.Thread(target=self._wait_for_exit, args=(proc, t_out, t_err, run_id), daemon=True).start()
        return True

    def _read_stream(self, stream, tag, run_id=None):
        """Alt sürecin stdout veya stderr akışını satır satır okuyup yalnızca aktif çalışma için kuyruğa ekler."""
        if stream is None:
            return
        try:
            for line in iter(stream.readline, ""):
                if line and (run_id is None or run_id == self._run_seq):
                    self.output_queue.put((tag, line))
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _wait_for_exit(self, proc, t_out, t_err, run_id=None):
        """Alt sürecin ve çıktı iş parçacıklarının bitmesini bekleyip çıkış olayını _is_running kapanmadan önce kuyruğa yazar."""
        try:
            code = proc.wait()
        except Exception:
            code = -1
        t_out.join(timeout=1.5)
        t_err.join(timeout=1.5)
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        with self._lock:
            elapsed = max(0.0, time.monotonic() - self._start_time)
            stopped = self._stopped_by_user
            self._proc = None
            self._cleanup_temp_script()
            if run_id is None or run_id == self._run_seq:
                self.output_queue.put(("exit", code, elapsed, stopped))
                self._is_running = False

    def _cleanup_temp_script(self):
        """Geçici çalıştırma için oluşturulan kopya betik dosyasını güvenle siler."""
        tmp_p = self._temp_script_path
        self._temp_script_path = None
        if tmp_p and os.path.isfile(tmp_p):
            try:
                os.remove(tmp_p)
            except OSError:
                pass

    def send_stdin(self, text):
        """Çalışan alt sürecin standart girdisine (stdin) canlı metin gönderir."""
        with self._lock:
            proc = self._proc
        if proc is None or proc.poll() is not None or proc.stdin is None:
            return False
        try:
            proc.stdin.write(text)
            proc.stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def stop(self):
        """Çalışan alt süreci önce terminate(), yanıt vermezse kısa süre sonra kill() ile sonlandırır."""
        with self._lock:
            proc = self._proc
            if proc is None or proc.poll() is not None:
                return False
            self._stopped_by_user = True
        try:
            proc.terminate()
            try:
                proc.wait(timeout=0.4)
            except subprocess.TimeoutExpired:
                proc.kill()
            return True
        except OSError:
            return False

    def drain_events(self):
        """Kuyrukta birikmiş tüm çıktı ve çıkış olaylarını engellemeden liste olarak döndürür."""
        events = []
        while True:
            try:
                events.append(self.output_queue.get_nowait())
            except queue.Empty:
                break
        return events


class PyConsolePanel(ctk.CTkFrame):
    """Python editörü altında yer alan, renkli stdout/stderr, tıklanabilir Traceback ve stdin girdisi sunan konsol paneli."""

    def __init__(
        self, master, on_run=None, on_stop=None, on_close=None,
        on_traceback_click=None, on_stdin_submit=None,
        db=None, file_path=None, on_run_selection=None,
    ):
        """Alt konsol başlık çubuğunu, çalıştırma yapılandırmasını, çıktı alanını ve stdin kutusunu oluşturur."""
        super().__init__(master, fg_color="#1b1f27", corner_radius=6)
        self._on_run = on_run
        self._on_stop = on_stop
        self._on_close = on_close
        self._on_traceback_click = on_traceback_click
        self._on_stdin_submit = on_stdin_submit
        self._tb_link_counter = 0

        hdr = ctk.CTkFrame(self, fg_color="#232730", height=32, corner_radius=6)
        hdr.pack(fill="x", padx=4, pady=(4, 2))
        hdr.pack_propagate(False)

        ctk.CTkLabel(
            hdr, text="💻 Çıktı Konsolu", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9"
        ).pack(side="left", padx=(8, 8))

        self.run_btn = ctk.CTkButton(
            hdr, text="▶️ Çalıştır (F5)", width=108, height=24, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=11, weight="bold"), command=self._on_run
        )
        self.run_btn.pack(side="left", padx=2)

        self.stop_btn = ctk.CTkButton(
            hdr, text="⏹️ Durdur (Shift+F5)", width=130, height=24, fg_color="#b71c1c", hover_color="#7f0000",
            font=ctk.CTkFont(size=11, weight="bold"), state="disabled", command=self._on_stop
        )
        self.stop_btn.pack(side="left", padx=2)

        ctk.CTkButton(
            hdr, text="🧹 Temizle", width=74, height=24, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11), command=self.clear_output
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            hdr, text="📋 Çıktıyı Kopyala", width=110, height=24, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11), command=self.copy_output
        ).pack(side="left", padx=2)

        if self._on_close:
            ctk.CTkButton(
                hdr, text="×", width=24, height=24, fg_color="transparent", hover_color="#b71c1c",
                font=ctk.CTkFont(size=13, weight="bold"), command=self._on_close
            ).pack(side="right", padx=(4, 4))

        self.exit_badge = ctk.CTkLabel(
            hdr, text="Hazır", font=ctk.CTkFont(size=11, weight="bold"), text_color="#b0bec5"
        )
        self.exit_badge.pack(side="right", padx=(6, 8))

        self.duration_badge = ctk.CTkLabel(
            hdr, text="", font=ctk.CTkFont(size=11), text_color="#90a4ae"
        )
        self.duration_badge.pack(side="right", padx=4)

        self.time_badge = ctk.CTkLabel(
            hdr, text="", font=ctk.CTkFont(size=11), text_color="#90a4ae"
        )
        self.time_badge.pack(side="right", padx=4)

        self.config_bar = PyRunConfigBar(
            self, db=db, file_path=file_path, on_run_selection=on_run_selection
        )
        self.config_bar.pack(fill="x", padx=4, pady=(0, 2))

        stdin_row = ctk.CTkFrame(self, fg_color="#232730", height=32, corner_radius=6)
        stdin_row.pack(side="bottom", fill="x", padx=4, pady=(2, 4))
        stdin_row.pack_propagate(False)

        ctk.CTkLabel(
            stdin_row, text="⌨️ Girdi:", font=ctk.CTkFont(size=11, weight="bold"), text_color="#90caf9"
        ).pack(side="left", padx=(8, 6))

        self.stdin_var = ctk.StringVar()
        self.stdin_entry = ctk.CTkEntry(
            stdin_row,
            textvariable=self.stdin_var,
            placeholder_text="input() için metin yazıp Enter'a basın...",
            height=24,
            font=ctk.CTkFont(family="Consolas", size=11),
            state="disabled",
        )
        self.stdin_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=4)
        self.stdin_entry.bind("<Return>", lambda _e: self._submit_stdin())

        self.stdin_send_btn = ctk.CTkButton(
            stdin_row,
            text="Gönder (Enter)",
            width=108,
            height=24,
            fg_color="#1f538d",
            hover_color="#2a67ad",
            font=ctk.CTkFont(size=11, weight="bold"),
            state="disabled",
            command=self._submit_stdin,
        )
        self.stdin_send_btn.pack(side="right", padx=(0, 6))

        body = tk.Frame(self, bg="#15181e", bd=0)
        body.pack(fill="both", expand=True, padx=4, pady=(0, 2))

        self.v_scroll = ttk.Scrollbar(body, orient="vertical")
        self.v_scroll.pack(side="right", fill="y")

        self.console_text = tk.Text(
            body,
            bg="#15181e",
            fg="#d4d4d4",
            insertbackground="#ffffff",
            selectbackground="#264f78",
            font=("Consolas", 11),
            wrap="word",
            padx=8,
            pady=6,
            bd=0,
            highlightthickness=0,
            state="disabled",
            yscrollcommand=self.v_scroll.set,
        )
        self.console_text.pack(side="left", fill="both", expand=True)
        self.v_scroll.config(command=self.console_text.yview)

        self.console_text.tag_configure("stdout", foreground="#d4d4d4")
        self.console_text.tag_configure("stderr", foreground="#f48771")
        self.console_text.tag_configure("sys", foreground="#90caf9")
        self.console_text.tag_configure("success", foreground="#81c784")
        self.console_text.tag_configure("tb_link", foreground="#64b5f6", underline=True)
        self.console_text.tag_bind("tb_link", "<Enter>", lambda _e: self.console_text.configure(cursor="hand2"))
        self.console_text.tag_bind("tb_link", "<Leave>", lambda _e: self.console_text.configure(cursor=""))

    def set_font_size(self, size):
        """Konsol çıktı alanı ve stdin giriş kutusunun yazı tipi boyutunu kod ekranıyla eşitler."""
        sz = max(9, min(24, int(size)))
        self.console_text.configure(font=("Consolas", sz))
        self.stdin_entry.configure(font=ctk.CTkFont(family="Consolas", size=sz))

    def _submit_stdin(self):
        """Giriş kutusundaki metni konsolda yankılayıp çalışan sürece stdin olarak iletir."""
        if str(self.stdin_entry.cget("state")) == "disabled":
            return False
        text = self.stdin_var.get()
        self.stdin_var.set("")
        self.append_text(f">>> {text}\n", "sys")
        if self._on_stdin_submit:
            return bool(self._on_stdin_submit(text))
        return False

    def append_text(self, text, tag="stdout"):
        """Konsol metin alanına renkli metin ekler; stderr içindeki Traceback konumlarını tıklanabilir link yapar."""
        if not text:
            return
        self.console_text.configure(state="normal")
        links = parse_traceback_links(text) if tag == "stderr" else []
        if links:
            cursor = 0
            for start, end, tb_path, line_no in links:
                if start > cursor:
                    self.console_text.insert("end", text[cursor:start], tag)
                self._tb_link_counter += 1
                link_tag = f"tb_link_{self._tb_link_counter}"
                self.console_text.insert("end", text[start:end], (tag, "tb_link", link_tag))
                if self._on_traceback_click:
                    self.console_text.tag_bind(
                        link_tag,
                        "<Button-1>",
                        lambda _e, p=tb_path, ln=line_no: self._on_traceback_click(p, ln),
                    )
                cursor = end
            if cursor < len(text):
                self.console_text.insert("end", text[cursor:], tag)
        else:
            self.console_text.insert("end", text, tag)
        self.console_text.see("end")
        self.console_text.configure(state="disabled")

    def clear_output(self):
        """Konsol çıktısını ve önceki tıklanabilir traceback etiketlerini temizler."""
        self.console_text.configure(state="normal")
        self.console_text.delete("1.0", "end")
        for tag in list(self.console_text.tag_names()):
            if tag.startswith("tb_link_"):
                try:
                    self.console_text.tag_delete(tag)
                except tk.TclError:
                    pass
        self.console_text.configure(state="disabled")
        self._tb_link_counter = 0

    def copy_output(self):
        """Konsoldaki tüm çıktı metnini panoya kopyalar."""
        txt = self.console_text.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(txt)

    def set_running_state(self, running, start_time_str=""):
        """Süreç çalışırken veya durduğunda Çalıştır/Durdur butonlarını, stdin kutusunu ve rozetleri günceller."""
        if running:
            self.run_btn.configure(state="disabled")
            self.stop_btn.configure(state="normal")
            self.stdin_entry.configure(state="normal")
            self.stdin_send_btn.configure(state="normal")
            self.time_badge.configure(text=f"🕒 {start_time_str}" if start_time_str else "")
            self.duration_badge.configure(text="")
            self.exit_badge.configure(text="⏳ Çalışıyor...", text_color="#ffca28")
        else:
            self.run_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self.stdin_entry.configure(state="disabled")
            self.stdin_send_btn.configure(state="disabled")

    def set_finished_state(self, exit_code, elapsed_sec, stopped=False):
        """Süreç tamamlandığında çalışma süresi ve çıkış kodu rozetlerini günceller."""
        self.set_running_state(False)
        self.duration_badge.configure(text=f"⏱️ {elapsed_sec:.2f}s")
        if stopped:
            self.exit_badge.configure(text="⏹️ Durduruldu", text_color="#ffb74d")
        elif exit_code == 0:
            self.exit_badge.configure(text="✅ Exit Code: 0", text_color="#81c784")
        else:
            self.exit_badge.configure(text=f"❌ Exit Code: {exit_code}", text_color="#ef5350")


class PyRunnerControllerMixin:
    """Python editörü için alt konsol aç/kapat, betik çalıştırma, durdurma ve canlı kuyruk okuma metotlarını sağlar."""

    def toggle_console_panel(self, show=None):
        """Bölünebilir alt konsol panelini açar veya kapatır (Ctrl+`)."""
        target = (not self.console_visible) if show is None else bool(show)
        if target == self.console_visible:
            return
        self.console_visible = target
        if target:
            self.main_paned.add(self.console_panel, minsize=220, height=340, stretch="never")
            self.after(20, self._position_console_sash)
        else:
            try:
                self.main_paned.forget(self.console_panel)
            except tk.TclError:
                pass

    def _position_console_sash(self):
        """Konsol ilk açıldığında çıktı alanının rahat okunması için panel yüksekliğini pencerenin ~%38'ine ayarlar."""
        if not getattr(self, "console_visible", False):
            return
        try:
            self.main_paned.update_idletasks()
            total_h = int(self.main_paned.winfo_height())
            if total_h > 420:
                console_h = max(300, int(total_h * 0.38))
                self.main_paned.sash_place(0, 0, max(180, total_h - console_h))
        except tk.TclError:
            pass

    def _launch_runner_with_config(self, script_path, display_label, temp_script_path=None):
        """Çalıştırma yapılandırma çubuğundaki yorumlayıcı, cwd ve sys.argv ayarlarıyla alt süreci başlatır."""
        cfg = self.console_panel.config_bar
        args, arg_err = parse_cli_args_safe(cfg.get_args_text())
        if arg_err:
            self.console_panel.append_text(f"❌ Argüman ayrıştırma hatası: {arg_err}\n", "stderr")
            if temp_script_path and os.path.isfile(temp_script_path):
                try:
                    os.remove(temp_script_path)
                except OSError:
                    pass
            return False

        python_exe = cfg.get_python_exe()
        fallback_dir = os.path.dirname(os.path.abspath(self.file_path)) if self.file_path else None
        work_dir = cfg.get_cwd(fallback_dir=fallback_dir)
        self._last_run_temp_path = temp_script_path

        now_str = time.strftime("%H:%M:%S")
        self.console_panel.clear_output()
        self.console_panel.append_text(f"▶ [{now_str}] Çalıştırılıyor: {display_label}\n", "sys")
        self.console_panel.set_running_state(True, start_time_str=now_str)

        started = self.runner.start(
            script_path,
            python_exe=python_exe,
            cwd=work_dir,
            args=args,
            temp_script_path=temp_script_path,
        )
        if not started:
            self._poll_runner_queue()
            return False
        self._schedule_runner_poll()
        return True

    def _create_temp_run_script(self, content, prefix="ib_py_temp_", in_place=False):
        """Geçici çalıştırma betiğini uygun klasörde oluşturur; klasör korumalı/yazılamazsa güvenli Temp'e düşer."""
        target_dir = None
        if in_place and not getattr(self, "is_protected_context", False) and self.file_path:
            cand_dir = os.path.dirname(os.path.abspath(self.file_path))
            if cand_dir and os.path.isdir(cand_dir):
                target_dir = cand_dir
        if target_dir:
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", prefix=f".{prefix}", suffix=".py", dir=target_dir, delete=False
                ) as fh:
                    fh.write(content)
                    return fh.name, True
            except OSError:
                pass
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=prefix, suffix=".py", delete=False
        ) as fh:
            fh.write(content)
            return fh.name, False

    def run_current_script(self):
        """Aktif Python kodunu Temp Run, Temp Run (Klasöründe) veya Save & Run modunda çalıştırır (F5)."""
        if getattr(self, "read_only", False):
            return False
        self.toggle_console_panel(show=True)
        if self.runner.is_running:
            return False

        run_mode = self.console_panel.config_bar.get_run_mode()
        is_prot = bool(getattr(self, "is_protected_context", False))
        script_to_run = self.file_path
        tmp_path = None
        mode_tag = ""

        if run_mode == RUN_MODE_SAVE_AND_RUN:
            if self.is_dirty and not is_prot:
                if not self.save_file():
                    return False
            if self.is_dirty or not os.path.isfile(self.file_path):
                tmp_path, _ = self._create_temp_run_script(self.code_text.get("1.0", "end-1c"), in_place=False)
                script_to_run = tmp_path
                mode_tag = " [Temp Run]"
        elif run_mode == RUN_MODE_TEMP_IN_PLACE:
            if not self.is_dirty and not is_prot and os.path.isfile(self.file_path):
                mode_tag = " [Temp Run • Klasöründe]"
            else:
                tmp_path, used_in_place = self._create_temp_run_script(
                    self.code_text.get("1.0", "end-1c"), in_place=True
                )
                script_to_run = tmp_path
                mode_tag = " [Temp Run • Klasöründe]" if used_in_place else " [Temp Run • İzole]"
        else:
            tmp_path, _ = self._create_temp_run_script(self.code_text.get("1.0", "end-1c"), in_place=False)
            script_to_run = tmp_path
            mode_tag = " [Temp Run]"

        return self._launch_runner_with_config(
            script_to_run, f"{os.path.basename(self.file_path)}{mode_tag}", temp_script_path=tmp_path
        )

    def run_selected_code(self, _event=None):
        """Editörde seçili kod bloğunu (seçim yoksa aktif satırı) aktif geçici modda çalıştırır (F9)."""
        if getattr(self, "read_only", False):
            return False
        self.toggle_console_panel(show=True)
        if self.runner.is_running:
            return False

        try:
            snippet = self.code_text.get("sel.first", "sel.last")
            label = "Seçili Kod Bloğu (F9)"
        except tk.TclError:
            snippet = ""
            label = "Aktif Satır (F9)"
        if not snippet.strip():
            snippet = self.code_text.get("insert linestart", "insert lineend")
        if not snippet.strip():
            self.console_panel.append_text("ℹ️ Çalıştırılacak seçili kod veya satır boş.\n", "sys")
            return False

        dedented = textwrap.dedent(snippet)
        in_place = self.console_panel.config_bar.get_run_mode() == RUN_MODE_TEMP_IN_PLACE
        tmp_path, _ = self._create_temp_run_script(dedented + "\n", prefix="ib_py_sel_", in_place=in_place)
        return self._launch_runner_with_config(tmp_path, label, temp_script_path=tmp_path)

    def stop_current_script(self):
        """Çalışmakta olan Python alt sürecini güvenle durdurur (Shift+F5)."""
        if self.runner.stop():
            self.console_panel.append_text("\n⏹ Süreç kullanıcı tarafından durduruluyor...\n", "sys")
            return True
        return False

    def _schedule_runner_poll(self):
        """Runner çıktı kuyruğunu 40 ms aralıkla ana UI iş parçacığında okumayı zamanlar."""
        if self._runner_poll_after_id is not None:
            try:
                self.after_cancel(self._runner_poll_after_id)
            except tk.TclError:
                pass
        try:
            self._runner_poll_after_id = self.after(40, self._poll_runner_queue)
        except tk.TclError:
            self._runner_poll_after_id = None

    def _poll_runner_queue(self):
        """Runner kuyruğundaki stdout/stderr/exit olaylarını tüketip konsola donma olmadan yazar."""
        self._runner_poll_after_id = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return

        finished = False
        pending_tag = None
        pending_chunks = []

        def _flush_chunks():
            nonlocal pending_tag
            if pending_chunks and pending_tag:
                self.console_text_append = self.console_panel.append_text("".join(pending_chunks), pending_tag)
                pending_chunks.clear()
            pending_tag = None

        for ev in self.runner.drain_events():
            kind = ev[0]
            if kind in ("stdout", "stderr"):
                if kind == pending_tag:
                    pending_chunks.append(ev[1])
                else:
                    _flush_chunks()
                    pending_tag = kind
                    pending_chunks.append(ev[1])
            elif kind == "exit":
                _flush_chunks()
                _, exit_code, elapsed, stopped = ev
                self.console_panel.set_finished_state(exit_code, elapsed, stopped=stopped)
                finished = True
        _flush_chunks()

        if not finished and (self.runner.is_running or not self.runner.output_queue.empty()):
            self._schedule_runner_poll()

    def send_console_stdin(self, text):
        """Alt konsoldan girilen metni satır sonuyla birlikte çalışan alt sürece gönderir."""
        return self.runner.send_stdin(f"{text}\n")

    def _clear_error_jump_highlight(self):
        """Traceback zıplamasıyla eklenen geçici kırmızı satır vurgusunu temizler."""
        self._error_jump_after_id = None
        try:
            if self.winfo_exists():
                self.code_text.tag_remove("error_jump_line", "1.0", "end")
        except tk.TclError:
            pass

    def jump_to_error_line(self, line_no):
        """Editörde belirtilen hata satırına zıplar ve satırı geçici kırmızı arka planla vurgular."""
        target = max(1, min(max(1, int(self.line_count)), int(line_no)))
        self.code_text.tag_configure("error_jump_line", background="#5c1f1f")
        self.code_text.tag_remove("error_jump_line", "1.0", "end")
        self.code_text.mark_set("insert", f"{target}.0")
        self.code_text.see(f"{target}.0")
        self.code_text.tag_add("error_jump_line", f"{target}.0", f"{target}.0 lineend+1c")
        self._update_cursor_status()
        self.code_text.focus_set()

        prev_id = getattr(self, "_error_jump_after_id", None)
        if prev_id is not None:
            try:
                self.after_cancel(prev_id)
            except tk.TclError:
                pass
        try:
            self._error_jump_after_id = self.after(2500, self._clear_error_jump_highlight)
        except tk.TclError:
            self._error_jump_after_id = None

    def _on_traceback_link_click(self, tb_file, line_no):
        """Tıklanan traceback linki aktif dosyadaysa satıra zıplar; farklı yerel dosyaysa durum bildirip açmayı önerir."""
        norm_tb = os.path.normcase(os.path.abspath(tb_file)) if tb_file else ""
        candidates = []
        if self.file_path:
            candidates.append(os.path.normcase(os.path.abspath(self.file_path)))
        last_tmp = getattr(self, "_last_run_temp_path", None)
        if last_tmp:
            candidates.append(os.path.normcase(os.path.abspath(last_tmp)))

        if norm_tb in candidates:
            self.jump_to_error_line(line_no)
            return "same_file"

        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"📍 Harici hata konumu: {tb_file} (Satır {line_no})")
        if tb_file and os.path.isfile(tb_file) and tb_file.lower().endswith((".py", ".pyw")):
            ans = messagebox.askyesno(
                "Harici Dosyada Hata",
                f"Hata farklı bir Python dosyasında oluştu:\n{tb_file} (Satır {line_no})\n\n"
                "Bu dosyayı yeni editör penceresinde açmak ister misiniz?",
                parent=self,
            )
            if ans:
                child = type(self)(self, tb_file, source_context="local")
                child.after(60, lambda ln=line_no, dlg=child: dlg.jump_to_error_line(ln))
                return "opened_external"
        return "external"
