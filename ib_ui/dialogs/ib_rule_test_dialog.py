import os
from threading import Thread
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
import pythoncom
import win32com.client
from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_system_or_excluded_folder


class RuleTestDialog(ctk.CTkToplevel):
    """Seçili kuralın kaynak klasöründe maskeye uyan örnek dosyaları hızlıca test eden pencere."""

    def __init__(self, parent, rule, current_device=None, max_samples=150):
        """Kural test penceresini başlatır ve arka plan örnek taramasını tetikler."""
        super().__init__(parent)
        self.rule = dict(rule)
        self.current_device = dict(current_device) if current_device else None
        self.max_samples = max_samples
        self.cancel_requested = False

        self.title("🧪 Kural Maske Testi (Örnek Dosyalar)")
        self.geometry("780x500")
        self.minsize(640, 420)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.build_ui()
        Thread(target=self._scan_samples_worker, daemon=True).start()

    def build_ui(self):
        """Pencere başlığı, özet bilgisi ve örnek dosya tablosunu oluşturur."""
        src_disp = self.rule.get("source_display") or "\\".join(self.rule.get("source_path", []))
        inc_mask = self.rule.get("include_mask", "*.*")
        exc_mask = self.rule.get("exclude_mask", "") or "-"

        ctk.CTkLabel(
            self,
            text=f"📂 Kaynak: {src_disp}   |   🎯 Kopyalanacak: {inc_mask}   |   🚫 Hariç: {exc_mask}",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w"
        ).pack(fill="x", padx=14, pady=(12, 4))

        self.summary_label = ctk.CTkLabel(
            self,
            text=f"⏳ İlk {self.max_samples} örnek dosya taranıyor...",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#90caf9",
            anchor="w"
        )
        self.summary_label.pack(fill="x", padx=14, pady=(0, 8))

        wrap = tk.Frame(self, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        self.tree = ttk.Treeview(
            wrap,
            columns=("status", "rel_path", "size"),
            show="headings",
            yscrollcommand=scroll_y.set,
            style="ProfileRules.Treeview"
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)

        self.tree.heading("status", text="Durum")
        self.tree.heading("rel_path", text="Örnek Dosya (Göreli Yol)")
        self.tree.heading("size", text="Boyut")
        self.tree.column("status", width=110, anchor="center")
        self.tree.column("rel_path", width=500, anchor="w")
        self.tree.column("size", width=110, anchor="e")

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(
            btn_bar, text="Kapat", width=110, fg_color="#1f538d", command=self.on_close
        ).pack(side="right")

    def on_close(self):
        """Pencere kapanırken taramayı durdurup pencereyi kapatır."""
        self.cancel_requested = True
        self.destroy()

    def _scan_samples_worker(self):
        """Seçili kuralın kaynak klasöründen örnek dosyaları toplayıp maske sonucunu hesaplar."""
        rows = []
        inc_count = 0
        exc_count = 0
        err_msg = ""

        src_parts = self.rule.get("source_path", [])
        inc_mask = self.rule.get("include_mask", "*.*")
        exc_mask = self.rule.get("exclude_mask", "")
        inc_sub = bool(self.rule.get("include_subfolders", True))

        pythoncom.CoInitialize()
        try:
            local_path = ""
            if src_parts and len(src_parts[0]) >= 2 and src_parts[0][1] == ":":
                cand = os.path.join(src_parts[0] + "\\", *src_parts[1:]) if len(src_parts) > 1 else src_parts[0] + "\\"
                if os.path.isdir(cand):
                    local_path = cand

            if local_path:
                stack = [(local_path, "")]
                while stack and len(rows) < self.max_samples and not self.cancel_requested:
                    curr_dir, rel_pref = stack.pop()
                    try:
                        with os.scandir(curr_dir) as it:
                            for entry in it:
                                if self.cancel_requested or len(rows) >= self.max_samples:
                                    break
                                if entry.is_dir(follow_symlinks=False):
                                    if not inc_sub or is_system_or_excluded_folder(entry.name):
                                        continue
                                    sub_rel = f"{rel_pref}\\{entry.name}".lstrip("\\") if rel_pref else entry.name
                                    if not BackupAnalyzer.is_folder_excluded(sub_rel, entry.name, exc_mask):
                                        stack.append((entry.path, sub_rel))
                                else:
                                    rel_f = f"{rel_pref}\\{entry.name}".lstrip("\\") if rel_pref else entry.name
                                    fsize = int(entry.stat(follow_symlinks=False).st_size)
                                    ok = BackupAnalyzer.should_include_file(rel_f, entry.name, inc_mask, exc_mask)
                                    if ok:
                                        inc_count += 1
                                    else:
                                        exc_count += 1
                                    rows.append(("✅ Dahil" if ok else "🚫 Hariç", rel_f, MTPService.format_file_size(fsize)))
                    except Exception:
                        continue
            else:
                shell = win32com.client.Dispatch("Shell.Application")
                folder_obj = MTPService.resolve_folder_object(shell, self.current_device, src_parts)
                if not folder_obj:
                    err_msg = "Kaynak klasöre erişilemedi (cihaz bağlı olmayabilir)."
                else:
                    stack = [(folder_obj, "")]
                    while stack and len(rows) < self.max_samples and not self.cancel_requested:
                        curr_fld, rel_pref = stack.pop()
                        try:
                            for item in curr_fld.Items():
                                if self.cancel_requested or len(rows) >= self.max_samples:
                                    break
                                nm = MTPService.get_item_real_name(item)
                                if MTPService.is_real_folder(item):
                                    if not inc_sub or is_system_or_excluded_folder(nm):
                                        continue
                                    sub_rel = f"{rel_pref}\\{nm}".lstrip("\\") if rel_pref else nm
                                    if not BackupAnalyzer.is_folder_excluded(sub_rel, nm, exc_mask):
                                        sub_fld = item.GetFolder
                                        if sub_fld:
                                            stack.append((sub_fld, sub_rel))
                                else:
                                    rel_f = f"{rel_pref}\\{nm}".lstrip("\\") if rel_pref else nm
                                    fsize = MTPService.extract_item_size_bytes(item, curr_fld)
                                    ok = BackupAnalyzer.should_include_file(rel_f, nm, inc_mask, exc_mask)
                                    if ok:
                                        inc_count += 1
                                    else:
                                        exc_count += 1
                                    rows.append(("✅ Dahil" if ok else "🚫 Hariç", rel_f, MTPService.format_file_size(fsize)))
                        except Exception:
                            continue
        except Exception as exc:
            err_msg = str(exc)
        finally:
            pythoncom.CoUninitialize()

        if not self.cancel_requested:
            self.after(0, lambda: self._populate_results(rows, inc_count, exc_count, err_msg))

    def _populate_results(self, rows, inc_count, exc_count, err_msg):
        """Taranan örnek sonuçları tabloya ve özet etiketine yazar."""
        if self.cancel_requested or not self.winfo_exists():
            return
        if err_msg:
            self.summary_label.configure(text=f"⚠️ {err_msg}", text_color="#ffab91")
            return
        for st_txt, rel_f, sz_txt in rows:
            self.tree.insert("", "end", values=(st_txt, rel_f, sz_txt))
        self.summary_label.configure(
            text=f"✅ İncelenen Örnek: {len(rows)}   |   Dahil Edilen: {inc_count}   |   Hariç Tutulan: {exc_count}",
            text_color="#a5d6a7"
        )
