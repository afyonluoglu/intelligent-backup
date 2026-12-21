"""Word (.docx) okuyucu için veritabanı tabanlı yedek sürüm geçmişi ve tek tıkla karşılaştırma Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Any, Dict, List, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_word_com_compare import is_microsoft_word_installed, open_word_com_comparison
from ib_db.ib_version_queries import VersionQueriesMixin


def query_docx_backup_versions(db, file_path: str) -> List[Dict[str, Any]]:
    """Açık Word belgesinin SQLite veritabanındaki önceki yedek sürümlerini en yeniden eskiye döndürür."""
    if db is None or not file_path:
        return []
    norm_fp = os.path.normpath(str(file_path))
    low_fp = norm_fp.lower()
    fname = os.path.basename(norm_fp)
    if not fname:
        return []

    profile_sources: Dict[str, List[str]] = {}
    try:
        for prof in (db.get_all_profiles() or ()):
            pname = str(prof.get("name") or "").strip().lower()
            srcs = [
                os.path.normpath(r.get("source_dir", ""))
                for r in (prof.get("rules") or ())
                if r.get("source_dir")
            ]
            if srcs:
                profile_sources.setdefault(pname, []).extend(srcs)
    except Exception:
        profile_sources = {}

    results: List[Dict[str, Any]] = []
    seen = set()
    try:
        with db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, profile_name, rule_target_dir, target_folder,
                       relative_path, file_name, version_file_path, file_size_bytes,
                       file_modified_at, backup_session_at, archive_reason
                FROM file_versions
                WHERE is_deleted = 0
                  AND lower(COALESCE(file_name, '')) = lower(?)
                ORDER BY backup_session_at DESC, id DESC
                """,
                (fname,),
            ).fetchall()
    except Exception:
        return []

    for row in rows:
        t_folder = str(row["target_folder"] or "").strip()
        rel_raw = str(row["relative_path"] or row["file_name"] or "").replace("/", "\\").lstrip("\\")
        ver_path = os.path.normpath(str(row["version_file_path"] or "").strip()) if row["version_file_path"] else ""
        if not ver_path or ver_path.lower() == low_fp:
            continue

        matched = False
        if t_folder:
            cand_target = os.path.normpath(os.path.join(t_folder, str(row["file_name"] or fname))).lower()
            if cand_target == low_fp:
                matched = True
        if not matched and rel_raw:
            p_key = str(row["profile_name"] or "").strip().lower()
            for src_dir in profile_sources.get(p_key, ()):
                cand_src = os.path.normpath(os.path.join(src_dir, rel_raw)).lower()
                if cand_src == low_fp:
                    matched = True
                    break
        if not matched and "\\" in rel_raw and low_fp.endswith("\\" + rel_raw.lower()):
            matched = True
        if not matched:
            continue

        dedup_key = (row["id"], ver_path.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        sz_bytes = int(row["file_size_bytes"] or 0)
        results.append(
            {
                "version_id": row["id"],
                "session_id": row["session_id"],
                "profile_name": str(row["profile_name"] or ""),
                "relative_path": rel_raw,
                "file_name": str(row["file_name"] or fname),
                "version_file_path": ver_path,
                "target_folder": t_folder,
                "rule_target_dir": str(row["rule_target_dir"] or t_folder),
                "size_bytes": sz_bytes,
                "size_str": MTPService.format_file_size(sz_bytes),
                "file_modified_at": str(row["file_modified_at"] or "-"),
                "backup_at": str(row["backup_session_at"] or ""),
                "archive_reason": str(row["archive_reason"] or "UPDATED"),
                "status_label": VersionQueriesMixin._format_archive_reason_label(row["archive_reason"]),
                "exists_on_disk": os.path.isfile(ver_path),
            }
        )
    return results


def _sort_versions_chronologically(item_a: Dict[str, Any], item_b: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """İki yedek sürüm kaydını tarih ve kimliğe göre (eski, yeni) sırasına dizer."""
    def _sort_key(it: Dict[str, Any]) -> Tuple[str, int]:
        dt_txt = str(it.get("backup_at") or it.get("file_modified_at") or "")
        try:
            vid = int(it.get("version_id") or 0)
        except (TypeError, ValueError):
            vid = 0
        return (dt_txt, vid)

    return (item_a, item_b) if _sort_key(item_a) <= _sort_key(item_b) else (item_b, item_a)


def build_version_diff_entry(
    old_path: str,
    current_path: str,
    meta: Optional[Dict[str, Any]] = None,
    right_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """VersionDiffPreviewDialog penceresine geçirilecek standart sürüm karşılaştırma kaydı üretir."""
    info = dict(meta or {})
    cur_norm = os.path.normpath(str(current_path or ""))
    old_norm = os.path.normpath(str(old_path or ""))
    fname = info.get("file_name") or os.path.basename(cur_norm) or os.path.basename(old_norm)
    entry = {
        "version_id": info.get("version_id"),
        "profile_name": info.get("profile_name", ""),
        "relative_path": info.get("relative_path") or fname,
        "file_name": fname,
        "source_copy_path": old_norm,
        "live_source_path": cur_norm,
        "target_file_path": cur_norm,
        "backup_at": info.get("backup_at", ""),
        "file_modified_at": info.get("file_modified_at", "-"),
        "size_bytes": int(info.get("size_bytes", 0) or 0),
        "archive_reason": info.get("archive_reason", "UPDATED"),
    }
    if right_meta is not None:
        r_info = dict(right_meta)
        r_dt = r_info.get("backup_at") or r_info.get("file_modified_at") or "-"
        entry["left_title"] = "⏪ Seçili Eski Yedek Sürüm"
        entry["right_title"] = "⏩ Seçili Yeni Yedek Sürüm"
        entry["right_extra_line"] = f"Arşivlenme: {r_dt}"
    return entry


class DocxVersionMixin:
    """DocxViewerDialog için pencere içi yedek sürüm rozeti ve yan yana/Word COM karşılaştırma sağlar."""

    def _init_docx_version_state(self) -> None:
        """Sürüm geçmişi listesi ve seçim penceresi durum alanlarını başlatır."""
        self._backup_versions: List[Dict[str, Any]] = []
        self._version_badge_btn = None
        self._version_picker_win = None

    def _build_version_badge_control(self, strip) -> None:
        """Üst meta şeridine veritabanında bulunan yedek sürüm rozeti düğmesini ekler."""
        self._version_badge_btn = ctk.CTkButton(
            strip,
            text="🕒 0 Yedek Sürüm",
            width=126,
            height=24,
            fg_color="#1e3a5f",
            hover_color="#285082",
            text_color="#bfdbfe",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self.open_version_history_picker,
        )
        self._refresh_backup_versions()

    def _refresh_backup_versions(self) -> List[Dict[str, Any]]:
        """Veritabanından güncel yedek sürüm sayısını sorgular ve meta şeritteki rozeti günceller."""
        versions = query_docx_backup_versions(getattr(self, "db", None), getattr(self, "file_path", ""))
        self._backup_versions = versions
        btn = getattr(self, "_version_badge_btn", None)
        if btn is not None:
            if versions:
                btn.configure(text=f"🕒 {len(versions)} Yedek Sürüm")
                if not btn.winfo_manager():
                    btn.pack(side="right", padx=(4, 2), pady=4)
            elif btn.winfo_manager():
                btn.pack_forget()
        return versions

    def compare_with_backup_version(self, ver_item: Dict[str, Any], use_word_com: bool = False) -> bool:
        """Seçili önceki yedek sürümle dahili yan yana fark penceresini veya MS Word karşılaştırmasını açar."""
        old_path = str(ver_item.get("version_file_path") or "").strip()
        cur_path = str(getattr(self, "file_path", "") or "").strip()
        if not old_path or not os.path.isfile(old_path):
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="⚠️ Seçilen yedek sürüm dosyası diskte bulunamadı.")
            return False

        if use_word_com:
            ok, msg = open_word_com_comparison(old_path, cur_path, display_name=os.path.basename(cur_path))
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚖️ {msg}" if ok else f"⚠️ {msg}")
            return bool(ok)

        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog

        entry = build_version_diff_entry(old_path, cur_path, meta=ver_item)
        VersionDiffPreviewDialog(self, entry)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"⚖️ Sürüm karşılaştırması açıldı: {os.path.basename(old_path)}")
        return True

    def compare_two_backup_versions(
        self,
        item_a: Dict[str, Any],
        item_b: Dict[str, Any],
        use_word_com: bool = False,
    ) -> bool:
        """Seçilen iki geçmiş yedek sürümü kronolojik (eski → yeni) sırayla kendi aralarında karşılaştırır."""
        older_item, newer_item = _sort_versions_chronologically(item_a, item_b)
        old_path = str(older_item.get("version_file_path") or "").strip()
        new_path = str(newer_item.get("version_file_path") or "").strip()
        if not old_path or not new_path or not os.path.isfile(old_path) or not os.path.isfile(new_path):
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="⚠️ Seçilen yedek sürümlerden biri diskte bulunamadı.")
            return False

        if use_word_com:
            disp_name = older_item.get("file_name") or os.path.basename(new_path)
            ok, msg = open_word_com_comparison(old_path, new_path, display_name=disp_name)
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"⚖️ {msg}" if ok else f"⚠️ {msg}")
            return bool(ok)

        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog

        entry = build_version_diff_entry(old_path, new_path, meta=older_item, right_meta=newer_item)
        VersionDiffPreviewDialog(self, entry)
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"⚖️ İki yedek sürüm karşılaştırması açıldı: {os.path.basename(old_path)} ↔ {os.path.basename(new_path)}"
            )
        return True

    def compare_with_disk_docx(self, other_path: Optional[str] = None, use_word_com: bool = False) -> bool:
        """Diskten seçilen başka bir .docx/.doc dosyasıyla mevcut belgeyi karşılaştırır."""
        chosen = other_path
        if not chosen:
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Karşılaştırılacak Eski/Referans Word Dosyasını Seçin",
                filetypes=[("Word Belgeleri", "*.docx *.doc"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return False
        fake_ver = {
            "version_file_path": os.path.normpath(chosen),
            "file_name": os.path.basename(chosen),
            "archive_reason": "DISK_COMPARE",
        }
        return self.compare_with_backup_version(fake_ver, use_word_com=use_word_com)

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
        win.geometry("800x465+210+120")
        win.minsize(680, 380)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        win.lift()
        win.after(25, lambda: (win.lift(), win.focus_force()) if win.winfo_exists() else None)

        hdr = ctk.CTkLabel(
            win,
            text=f"📄 {os.path.basename(getattr(self, 'file_path', '') or 'Belge')} — Bulunan Yedek Sürümler ({len(versions)})",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        hdr.pack(fill="x", padx=14, pady=(12, 2))
        hint_lbl = ctk.CTkLabel(
            win,
            text="💡 1 sürüm seç: Mevcut dosya ile  •  2 sürüm seç (Ctrl+Tık): Kendi aralarında karşılaştır",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8",
            anchor="w",
        )
        hint_lbl.pack(fill="x", padx=14, pady=(0, 6))
        win._hint_lbl = hint_lbl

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

        def _selected_items() -> List[Dict[str, Any]]:
            return [win._iid_to_version[iid] for iid in tree.selection() if iid in win._iid_to_version]

        def _run_internal(_event=None) -> None:
            items = _selected_items()
            if len(items) == 1:
                self.compare_with_backup_version(items[0], use_word_com=False)
            elif len(items) == 2:
                self.compare_two_backup_versions(items[0], items[1], use_word_com=False)

        def _run_word_com() -> None:
            items = _selected_items()
            if len(items) == 1:
                self.compare_with_backup_version(items[0], use_word_com=True)
            elif len(items) == 2:
                self.compare_two_backup_versions(items[0], items[1], use_word_com=True)

        def _focus_version_tree():
            if win.winfo_exists():
                win.lift()
                win.focus_force()
                tree.focus_set()

        win.after(25, _focus_version_tree)

        tree.bind("<Double-1>", _run_internal)

        btn_bar = ctk.CTkFrame(win, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(8, 12))
        internal_btn = ctk.CTkButton(
            btn_bar,
            text="⚖️ Mevcut Dosya ile Karşılaştır",
            width=220,
            height=30,
            fg_color="#2563eb",
            state="normal" if versions else "disabled",
            command=_run_internal,
        )
        internal_btn.pack(side="left", padx=(0, 8))
        word_btn = ctk.CTkButton(
            btn_bar,
            text="📝 MS Word ile Karşılaştır",
            width=210,
            height=30,
            fg_color="#1f538d",
            state="normal" if (versions and is_microsoft_word_installed()) else "disabled",
            command=_run_word_com,
        )
        word_btn.pack(side="left", padx=(0, 8))
        win._internal_compare_btn = internal_btn
        win._word_compare_btn = word_btn

        def _sync_selection_ui(_event=None) -> None:
            cnt = len(_selected_items())
            word_ok = is_microsoft_word_installed()
            if cnt == 1:
                internal_btn.configure(text="⚖️ Mevcut Dosya ile Karşılaştır", state="normal")
                word_btn.configure(text="📝 MS Word ile Karşılaştır", state="normal" if word_ok else "disabled")
                hint_lbl.configure(
                    text="💡 1 sürüm seç: Mevcut dosya ile  •  2 sürüm seç (Ctrl+Tık): Kendi aralarında karşılaştır",
                    text_color="#94a3b8",
                )
            elif cnt == 2:
                internal_btn.configure(text="⚖️ Seçili 2 Sürümü Karşılaştır", state="normal")
                word_btn.configure(text="📝 2 Sürümü MS Word'de Karşılaştır", state="normal" if word_ok else "disabled")
                hint_lbl.configure(
                    text="🔀 2 geçmiş sürüm seçili: Eski olan solda, yeni olan sağda karşılaştırılır",
                    text_color="#93c5fd",
                )
            else:
                internal_btn.configure(state="disabled")
                word_btn.configure(state="disabled")
                msg = (
                    "⚠️ Karşılaştırma için 1 veya 2 sürüm seçin"
                    if cnt > 2
                    else "💡 Karşılaştırmak için listeden 1 veya 2 sürüm seçin"
                )
                hint_lbl.configure(text=msg, text_color="#fbbf24" if cnt > 2 else "#94a3b8")

        tree.bind("<<TreeviewSelect>>", _sync_selection_ui)
        _sync_selection_ui()
        ctk.CTkButton(
            btn_bar,
            text="📂 Diskten .docx Seç...",
            width=165,
            height=30,
            fg_color="#37474f",
            command=lambda: self.compare_with_disk_docx(use_word_com=False),
        ).pack(side="left")
        ctk.CTkButton(
            btn_bar, text="Kapat", width=90, height=30, fg_color="#334155", command=win.destroy
        ).pack(side="right")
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
