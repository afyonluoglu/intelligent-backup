import os
import shlex
import sys
from tkinter import filedialog
import customtkinter as ctk

PYTHON_EXE_SETTING_KEY = "py_editor_python_exe"
RUN_MODE_SETTING_KEY = "py_editor_run_mode"
RUN_MODE_TEMP_ISOLATED = "Temp Run"
RUN_MODE_TEMP_IN_PLACE = "Temp Run (Klasöründe)"
RUN_MODE_SAVE_AND_RUN = "Save & Run"
VALID_RUN_MODES = (RUN_MODE_TEMP_ISOLATED, RUN_MODE_TEMP_IN_PLACE, RUN_MODE_SAVE_AND_RUN)
DEFAULT_RUN_MODE = RUN_MODE_TEMP_ISOLATED


def discover_python_interpreters(file_path=None, saved_custom_exe=None, max_parent_levels=4):
    """Dosya dizini ve üst dizinlerdeki .venv/venv yorumlayıcılarını, kayıtlı özel yolu ve sys.executable'ı listeler."""
    found = []
    seen = set()

    def _add(path_str):
        if not path_str:
            return
        norm = os.path.normpath(os.path.abspath(path_str))
        key = os.path.normcase(norm)
        if key not in seen and os.path.isfile(norm):
            seen.add(key)
            found.append(norm)

    _add(saved_custom_exe)

    if file_path:
        cur = os.path.dirname(os.path.abspath(file_path))
        for _ in range(max_parent_levels + 1):
            if not cur:
                break
            for venv_name in (".venv", "venv"):
                _add(os.path.join(cur, venv_name, "Scripts", "python.exe"))
                _add(os.path.join(cur, venv_name, "bin", "python"))
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent

    _add(sys.executable)
    return found or [sys.executable]


def parse_cli_args_safe(args_str):
    """Komut satırı argüman dizesini shlex.split ile güvenli liste olarak ayrıştırır (PowerShell kullanmadan)."""
    raw = str(args_str or "").strip()
    if not raw:
        return [], None
    try:
        tokens = shlex.split(raw, posix=(os.name != "nt"))
    except ValueError as exc:
        return None, str(exc)
    cleaned = []
    for tok in tokens:
        if len(tok) >= 2 and ((tok[0] == '"' and tok[-1] == '"') or (tok[0] == "'" and tok[-1] == "'")):
            cleaned.append(tok[1:-1])
        else:
            cleaned.append(tok)
    return cleaned, None


class PyRunConfigBar(ctk.CTkFrame):
    """Alt konsol üstünde Python yorumlayıcı, çalışma dizini (cwd), sys.argv, Temp/Save modu ve F9 seçili çalıştırma çubuğu."""

    def __init__(self, master, db=None, file_path=None, on_run_selection=None):
        """Çalıştırma yapılandırma çubuğunu mevcut dosya yolu ve veritabanı tercihleriyle oluşturur."""
        super().__init__(master, fg_color="#20252e", height=32, corner_radius=6)
        self.pack_propagate(False)
        self.db = db
        self._file_path = file_path
        self._on_run_selection = on_run_selection

        saved_exe = self.db.get_setting(PYTHON_EXE_SETTING_KEY, "") if self.db else ""
        self._interpreters = discover_python_interpreters(file_path=file_path, saved_custom_exe=saved_exe)
        self.interp_var = ctk.StringVar(value=self._interpreters[0])

        ctk.CTkLabel(self, text="🐍", font=ctk.CTkFont(size=12)).pack(side="left", padx=(6, 2))
        self.interp_combo = ctk.CTkComboBox(
            self,
            values=self._interpreters,
            variable=self.interp_var,
            width=190,
            height=24,
            font=ctk.CTkFont(family="Consolas", size=10),
            command=self._on_interpreter_selected,
        )
        self.interp_combo.pack(side="left", padx=(0, 2), pady=4)

        ctk.CTkButton(
            self, text="…", width=26, height=24, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.browse_interpreter
        ).pack(side="left", padx=(0, 6))

        default_cwd = os.path.dirname(os.path.abspath(file_path)) if file_path else os.getcwd()
        self.cwd_var = ctk.StringVar(value=default_cwd)
        ctk.CTkButton(
            self, text="📁 CWD", width=56, height=24, fg_color="#37474f", hover_color="#455a64",
            font=ctk.CTkFont(size=10, weight="bold"), command=self.browse_cwd
        ).pack(side="left", padx=(0, 3))

        self.cwd_entry = ctk.CTkEntry(
            self, textvariable=self.cwd_var, width=135, height=24,
            font=ctk.CTkFont(family="Consolas", size=10)
        )
        self.cwd_entry.pack(side="left", padx=(0, 6), pady=4)

        self.args_var = ctk.StringVar()
        self.args_entry = ctk.CTkEntry(
            self,
            textvariable=self.args_var,
            placeholder_text="sys.argv argümanları...",
            width=155,
            height=24,
            font=ctk.CTkFont(family="Consolas", size=10),
        )
        self.args_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=4)

        saved_mode = self.db.get_setting(RUN_MODE_SETTING_KEY, DEFAULT_RUN_MODE) if self.db else DEFAULT_RUN_MODE
        init_mode = saved_mode if saved_mode in VALID_RUN_MODES else DEFAULT_RUN_MODE
        self.run_mode_var = ctk.StringVar(value=init_mode)
        self.run_mode_combo = ctk.CTkComboBox(
            self,
            values=list(VALID_RUN_MODES),
            variable=self.run_mode_var,
            width=162,
            height=24,
            state="readonly",
            font=ctk.CTkFont(size=10, weight="bold"),
            command=self._on_run_mode_selected,
        )
        self.run_mode_combo.pack(side="left", padx=(0, 4), pady=4)

        if self._on_run_selection:
            ctk.CTkButton(
                self, text="▶ Seçili (F9)", width=86, height=24, fg_color="#1f538d", hover_color="#2a67ad",
                font=ctk.CTkFont(size=10, weight="bold"), command=self._on_run_selection
            ).pack(side="left", padx=(0, 6))

    def _on_interpreter_selected(self, chosen_exe):
        """Seçilen Python yorumlayıcı yolunu SQLite veritabanı ayarlarına kaydeder."""
        if self.db and chosen_exe and os.path.isfile(chosen_exe):
            try:
                self.db.set_setting(PYTHON_EXE_SETTING_KEY, os.path.normpath(chosen_exe))
            except Exception:
                pass

    def _on_run_mode_selected(self, chosen_mode):
        """Seçilen çalıştırma modunu SQLite veritabanı ayarlarına kaydeder."""
        if self.db and chosen_mode in VALID_RUN_MODES:
            try:
                self.db.set_setting(RUN_MODE_SETTING_KEY, chosen_mode)
            except Exception:
                pass

    def set_run_mode(self, mode):
        """Çalıştırma modunu ('Temp Run', 'Temp Run (Klasöründe)' veya 'Save & Run') ayarlayıp kaydeder."""
        if mode not in VALID_RUN_MODES:
            return False
        self.run_mode_var.set(mode)
        self._on_run_mode_selected(mode)
        return True

    def browse_interpreter(self):
        """Kullanıcının özel bir python.exe yorumlayıcısı seçmesini sağlar ve tercihi kaydeder."""
        chosen = filedialog.askopenfilename(
            parent=self.winfo_toplevel(),
            title="Python Yorumlayıcısı Seçin",
            filetypes=[("Python Yorumlayıcı", "python*.exe"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen or not os.path.isfile(chosen):
            return False
        norm = os.path.normpath(chosen)
        if norm not in self._interpreters:
            self._interpreters.insert(0, norm)
            self.interp_combo.configure(values=self._interpreters)
        self.interp_var.set(norm)
        self._on_interpreter_selected(norm)
        return True

    def browse_cwd(self):
        """Betik çalıştırma çalışma dizinini (cwd) klasör seçici ile günceller."""
        cur = self.cwd_var.get().strip()
        chosen = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            title="Çalışma Dizini (cwd) Seçin",
            initialdir=cur if cur and os.path.isdir(cur) else None,
        )
        if not chosen:
            return False
        self.cwd_var.set(os.path.normpath(chosen))
        return True

    def get_python_exe(self):
        """Aktif seçili Python yorumlayıcısının yolunu döndürür (geçersizse sys.executable)."""
        val = self.interp_var.get().strip()
        return val if val and os.path.isfile(val) else sys.executable

    def get_cwd(self, fallback_dir=None):
        """Aktif çalışma dizinini (cwd) döndürür (geçersizse dosya klasörüne düşer)."""
        val = self.cwd_var.get().strip()
        if val and os.path.isdir(val):
            return val
        return fallback_dir

    def get_args_text(self):
        """Komut satırı argüman kutusundaki ham metni döndürür."""
        return self.args_var.get().strip()

    def get_run_mode(self):
        """Aktif çalıştırma modunu ('Temp Run', 'Temp Run (Klasöründe)' veya 'Save & Run') döndürür."""
        val = self.run_mode_var.get().strip()
        return val if val in VALID_RUN_MODES else DEFAULT_RUN_MODE
