"""PDF okuyucu (PdfViewerDialog) için veritabanı tabanlı yedek sürüm geçmişi ve PDF/DOCX/UDF karşılaştırma Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_ui.viewers.ib_docx_version_mixin import (
    _sort_versions_chronologically,
    build_version_diff_entry,
    query_docx_backup_versions,
)
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


def query_pdf_backup_versions(db, file_path: str) -> List[Dict[str, Any]]:
    """Açık PDF belgesinin SQLite file_versions tablosundaki önceki yedek sürümlerini döndürür."""
    return query_docx_backup_versions(db, file_path)


class PdfVersionMixin:
    """PdfViewerDialog için yedek sürüm rozeti, sürüm seçici penceresi ve iki modlu fark karşılaştırması sağlar."""

    def _init_pdf_version_state(self) -> None:
        """Yedek sürüm listesi ve seçici pencere durum alanlarını başlatır."""
        self._backup_versions: List[Dict[str, Any]] = []
        self._version_badge_btn = None
        self._version_picker_win = None
        self._last_diff_dialog = None

    def _build_version_badge_control(self, meta_bar) -> None:
        """Meta şeride veritabanındaki yedek sürüm sayısını gösteren tıklanabilir rozeti ekler."""
        self._version_badge_btn = ctk.CTkButton(
            meta_bar,
            text="🕒 0 Yedek Sürüm",
            width=126,
            height=22,
            fg_color="#1e3a5f",
            hover_color="#285082",
            text_color="#bfdbfe",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.open_version_history_picker,
        )
        self._refresh_backup_versions()

    def _refresh_backup_versions(self) -> List[Dict[str, Any]]:
        """Veritabanından yedek sürüm sayısını günceller ve rozetin görünürlüğünü ayarlar."""
        versions = query_pdf_backup_versions(getattr(self, "db", None), getattr(self, "file_path", ""))
        self._backup_versions = versions
        btn = getattr(self, "_version_badge_btn", None)
        if btn is not None:
            if versions:
                btn.configure(text=f"🕒 {len(versions)} Yedek Sürüm")
                if not btn.winfo_manager():
                    enc_b = getattr(self, "enc_badge", None)
                    if enc_b is not None and enc_b.winfo_manager() == "pack":
                        btn.pack(side="right", padx=(4, 2), pady=4, before=enc_b)
                    else:
                        btn.pack(side="right", padx=(4, 2), pady=4)
            elif btn.winfo_manager():
                btn.pack_forget()
        return versions

    def compare_with_backup_version(self, ver_item: Dict[str, Any]) -> bool:
        """Seçili önceki yedek sürüm veya disk dosyasıyla VersionDiffPreviewDialog karşılaştırmasını açar."""
        old_path = str(ver_item.get("version_file_path") or "").strip()
        cur_path = str(getattr(self, "file_path", "") or "").strip()
        if not old_path or not os.path.isfile(old_path):
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="⚠️ Seçilen yedek sürüm dosyası diskte bulunamadı.")
            return False

        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog

        entry = build_version_diff_entry(old_path, cur_path, meta=ver_item)
        self._last_diff_dialog = VersionDiffPreviewDialog(self, entry)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"⚖️ Karşılaştırma açıldı: {os.path.basename(old_path)}")
        return True

    def compare_two_backup_versions(self, item_a: Dict[str, Any], item_b: Dict[str, Any]) -> bool:
        """Seçili iki geçmiş yedek sürümü kronolojik sırayla (eski → yeni) karşılaştırır."""
        older, newer = _sort_versions_chronologically(item_a, item_b)
        old_p = str(older.get("version_file_path") or "").strip()
        new_p = str(newer.get("version_file_path") or "").strip()
        if not old_p or not new_p or not os.path.isfile(old_p) or not os.path.isfile(new_p):
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="⚠️ Seçilen yedek sürümlerden biri diskte bulunamadı.")
            return False

        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog

        entry = build_version_diff_entry(old_p, new_p, meta=older, right_meta=newer)
        self._last_diff_dialog = VersionDiffPreviewDialog(self, entry)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"⚖️ İki sürüm karşılaştırılıyor: {os.path.basename(old_p)} ↔ {os.path.basename(new_p)}"
            )
        return True

    def compare_with_disk_file(self, other_path: Optional[str] = None) -> bool:
        """Diskten seçilen başka bir .pdf, .docx veya .udf dosyasıyla açık belgeyi karşılaştırır."""
        chosen = other_path
        if not chosen:
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Karşılaştırılacak PDF / DOCX / UDF Dosyasını Seçin",
                filetypes=[
                    ("PDF, Word veya UDF Belgesi", "*.pdf *.docx *.udf"),
                    ("PDF Belgesi", "*.pdf"),
                    ("Word Belgesi", "*.docx"),
                    ("UDF Belgesi", "*.udf"),
                    ("Tüm Dosyalar", "*.*"),
                ],
            )
        if not chosen:
            return False
        fake_ver = {
            "version_file_path": os.path.normpath(chosen),
            "file_name": os.path.basename(chosen),
            "archive_reason": "DISK_COMPARE",
        }
        return self.compare_with_backup_version(fake_ver)

    def open_version_history_picker(self, _event=None):
        """Yedek sürümleri listeleyen ve tek tıkla karşılaştırma başlatan pencereyi açar."""
        existing = getattr(self, "_version_picker_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass

        versions = self._refresh_backup_versions()
        win = ctk.CTkToplevel(self)
        self._version_picker_win = win
        win.title("🕒 Yedek Sürüm Geçmişi ve Karşılaştırma")
        win.geometry("800x460+210+120")
        win.minsize(660, 360)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])

        ctk.CTkLabel(
            win,
            text=f"⚖️ {os.path.basename(getattr(self, 'file_path', '') or 'Belge')} — Bulunan Yedek Sürümler ({len(versions)})",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 2))
        ctk.CTkLabel(
            win,
            text="💡 1 sürüm seç: Mevcut dosya ile  •  2 sürüm seç (Ctrl+Tık): Kendi aralarında karşılaştır",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 6))

        wrap = tk.Frame(win, bg="#171d26")
        wrap.pack(fill="both", expand=True, padx=14, pady=4)
        scroll = ttk.Scrollbar(wrap)
        scroll.pack(side="right", fill="y")
        tree = ttk.Treeview(
            wrap,
            columns=("backup_at", "reason", "size", "profile", "disk"),
            show="headings",
            selectmode="extended",
            yscrollcommand=scroll.set,
        )
        scroll.config(command=tree.yview)
        for col_id, col_txt, col_w in (
            ("backup_at", "Yedek Tarihi", 160),
            ("reason", "Sürüm Türü", 220),
            ("size", "Boyut", 90),
            ("profile", "Profil", 130),
            ("disk", "Durum", 90),
        ):
            tree.heading(col_id, text=col_txt)
            tree.column(col_id, width=col_w, anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        win.version_tree = tree
        win._iid_to_version = {}

        for item in versions:
            iid = tree.insert(
                "",
                "end",
                values=(
                    item["backup_at"] or item["file_modified_at"],
                    item["status_label"],
                    item["size_str"],
                    item["profile_name"] or "Genel",
                    "✅ Hazır" if item["exists_on_disk"] else "❌ Eksik",
                ),
            )
            win._iid_to_version[iid] = item

        if versions:
            first_iid = tree.get_children()[0]
            tree.selection_set(first_iid)
            tree.focus(first_iid)

        def _selected() -> List[Dict[str, Any]]:
            return [win._iid_to_version[iid] for iid in tree.selection() if iid in win._iid_to_version]

        def _run_compare(_event=None) -> None:
            items = _selected()
            if len(items) == 1:
                self.compare_with_backup_version(items[0])
            elif len(items) == 2:
                self.compare_two_backup_versions(items[0], items[1])

        tree.bind("<Double-1>", _run_compare)

        btn_bar = ctk.CTkFrame(win, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(8, 12))
        cmp_btn = ctk.CTkButton(
            btn_bar,
            text="⚖️ Mevcut Dosya ile Karşılaştır",
            width=220,
            height=30,
            fg_color="#2563eb",
            state="normal" if versions else "disabled",
            command=_run_compare,
        )
        cmp_btn.pack(side="left", padx=(0, 8))

        def _sync_ui(_event=None) -> None:
            cnt = len(_selected())
            if cnt == 1:
                cmp_btn.configure(text="⚖️ Mevcut Dosya ile Karşılaştır", state="normal")
            elif cnt == 2:
                cmp_btn.configure(text="⚖️ Seçili 2 Sürümü Karşılaştır", state="normal")
            else:
                cmp_btn.configure(state="disabled")

        tree.bind("<<TreeviewSelect>>", _sync_ui)
        ctk.CTkButton(
            btn_bar,
            text="📂 Diskten PDF / DOCX / UDF Seç...",
            width=220,
            height=30,
            fg_color="#37474f",
            command=lambda: self.compare_with_disk_file(),
        ).pack(side="left")
        ctk.CTkButton(
            btn_bar, text="Kapat", width=90, height=30, fg_color="#334155", command=win.destroy
        ).pack(side="right")
        focus_child_dialog(win, focus_widget=tree)
        return win

    def _destroy_version_windows(self) -> None:
        """Açık yedek sürüm seçici penceresini güvenli biçimde kapatır."""
        win = getattr(self, "_version_picker_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass
            self._version_picker_win = None
