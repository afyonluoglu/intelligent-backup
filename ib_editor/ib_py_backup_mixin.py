import difflib
import os
import shutil
from tkinter import messagebox
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_ui.restore.ib_version_diff_helpers import DIFF_LINE_BG_COLORS

PRE_SAVE_BACKUP_SETTING_KEY = "py_editor_pre_save_backup"


def compute_live_disk_diff_tags(disk_text, buffer_text):
    """Diskteki orijinal dosya ile bellek içeriği arasındaki satır farklarını (ins/chg/del) ve özetini hesaplar."""
    old_lines = (disk_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    new_lines = (buffer_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sm = difflib.SequenceMatcher(None, old_lines, new_lines)
    line_tags = {}
    counts = {"ins": 0, "chg": 0, "del": 0}
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "insert":
            for ln in range(j1 + 1, j2 + 1):
                line_tags[ln] = "ins"
                counts["ins"] += 1
        elif op == "replace":
            common = min(i2 - i1, j2 - j1)
            for idx, ln in enumerate(range(j1 + 1, j2 + 1)):
                if idx < common:
                    line_tags[ln] = "chg"
                    counts["chg"] += 1
                else:
                    line_tags[ln] = "ins"
                    counts["ins"] += 1
        elif op == "delete":
            counts["del"] += (i2 - i1)
            anchor_ln = max(1, min(len(new_lines), j1 + 1))
            line_tags.setdefault(anchor_ln, "del")
    return line_tags, counts


def create_pre_save_snapshot_file(file_path):
    """Dosya üzerine yazılmadan önce diskteki mevcut kopyasını aynı dizinde '.bak' anlık yedeğine kopyalar."""
    if not file_path or not os.path.isfile(file_path):
        return None
    bak_path = f"{file_path}.bak"
    shutil.copy2(file_path, bak_path)
    return bak_path


def find_latest_backup_version_entry(db, file_path):
    """Verilen dosya yolu için SQLite file_versions tablosundaki en son yedek sürümü kaydını döndürür."""
    if not db or not file_path:
        return None
    norm_path = os.path.normpath(os.path.abspath(file_path))
    parent_dir = os.path.dirname(norm_path)
    fname = os.path.basename(norm_path)
    try:
        with db.get_connection() as conn:
            row = conn.execute(
                """
                SELECT id, profile_name, rule_target_dir, target_folder, relative_path,
                       file_name, version_file_path, file_size_bytes,
                       archive_reason, backup_session_at
                FROM file_versions
                WHERE is_deleted = 0
                  AND LOWER(file_name) = LOWER(?)
                ORDER BY CASE WHEN LOWER(target_folder) = LOWER(?) THEN 0 ELSE 1 END,
                         backup_session_at DESC, id DESC
                LIMIT 1
                """,
                (fname, parent_dir),
            ).fetchone()
    except Exception:
        return None
    if not row:
        return None
    ver_path = row["version_file_path"] or ""
    if not ver_path or not os.path.isfile(ver_path):
        return None
    return {
        "version_id": row["id"],
        "profile_name": row["profile_name"] or "",
        "rule_target_dir": row["rule_target_dir"] or "",
        "target_folder": row["target_folder"] or parent_dir,
        "relative_path": row["relative_path"] or fname,
        "file_name": row["file_name"] or fname,
        "source_copy_path": ver_path,
        "target_file_path": norm_path,
        "size_bytes": int(row["file_size_bytes"] or 0),
        "archive_reason": row["archive_reason"] or "UPDATED",
        "backup_at": row["backup_session_at"] or "",
    }


class PyBackupIntegrationMixin:
    """Intelligent Backup'a özel Canlı Disk Farkı, Kayıt Öncesi Yedek ve Geçmiş Sürüm Karşılaştırma Mixin'i."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_backup_integration_state(self):
        """Canlı disk farkı, kayıt öncesi yedek tercihi ve geçmiş yedek sürümü durumlarını başlatır."""
        self.live_diff_enabled = False
        self._last_snapshot_path = None
        saved_flag = self.db.get_setting(PRE_SAVE_BACKUP_SETTING_KEY, "0") if getattr(self, "db", None) else "0"
        self.pre_save_backup_enabled = str(saved_flag).strip().lower() in ("1", "true", "yes")
        self._backup_version_entry = find_latest_backup_version_entry(getattr(self, "db", None), self.file_path)

    def toggle_pre_save_backup(self):
        """Kayıt öncesi otomatik '.bak' anlık yedek alma tercihini değiştirir ve SQLite veritabanına kaydeder."""
        self.pre_save_backup_enabled = not self.pre_save_backup_enabled
        if getattr(self, "db", None):
            try:
                self.db.set_setting(PRE_SAVE_BACKUP_SETTING_KEY, "1" if self.pre_save_backup_enabled else "0")
            except Exception:
                pass
        if hasattr(self, "_sync_backup_menu_state"):
            self._sync_backup_menu_state()
        if hasattr(self, "status_lbl"):
            state_txt = "Açık" if self.pre_save_backup_enabled else "Kapalı"
            self.status_lbl.configure(text=f"🛡️ Kayıt Öncesi Yedek Al (.bak): {state_txt}")
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()

    def create_pre_save_snapshot(self, file_path):
        """Aktif tercih açıksa dosya kaydedilmeden önce mevcut disk kopyasını '.bak' olarak yedekler."""
        if not getattr(self, "pre_save_backup_enabled", False):
            return None
        try:
            snap_path = create_pre_save_snapshot_file(file_path)
            self._last_snapshot_path = snap_path
            return snap_path
        except OSError:
            return None

    def _clear_live_diff_tags(self):
        """Editördeki tüm canlı diff satır arka plan etiketlerini temizler."""
        for key in DIFF_LINE_BG_COLORS:
            self.code_text.tag_remove(f"diff_{key}", "1.0", "end")

    def toggle_live_diff_preview(self, show=None):
        """Diskteki dosya ile editördeki mevcut bellek içeriği arasındaki canlı fark vurgusunu açar veya kapatır."""
        target = (not self.live_diff_enabled) if show is None else bool(show)
        self.live_diff_enabled = target
        if not target:
            self._clear_live_diff_tags()
            if self.diff_line_tags:
                self.apply_diff_line_tags(self.code_text, self.diff_line_tags)
            self._update_cursor_status()
            if hasattr(self, "_sync_toolbar_toggle_states"):
                self._sync_toolbar_toggle_states()
            return {}
        counts = self.refresh_live_diff_highlights()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        return counts

    def refresh_live_diff_highlights(self):
        """Diskteki orijinal dosya (stat önbellekli) ile bellek içeriğini karşılaştırıp DIFF_LINE_BG_COLORS ile vurgular."""
        self._clear_live_diff_tags()
        if not self.file_path or not os.path.isfile(self.file_path):
            return {}
        try:
            st = os.stat(self.file_path)
            cache_sig = (self.file_path, st.st_mtime_ns, st.st_size)
            cached = getattr(self, "_live_diff_disk_cache", None)
            if cached is not None and cached[0] == cache_sig:
                disk_text = cached[1]
            else:
                with open(self.file_path, "r", encoding="utf-8", errors="replace") as fh:
                    disk_text = fh.read()
                self._live_diff_disk_cache = (cache_sig, disk_text)
        except OSError:
            return {}
        buf_text = self.code_text.get("1.0", "end-1c")
        tags, counts = compute_live_disk_diff_tags(disk_text, buf_text)
        self.apply_diff_line_tags(self.code_text, tags)
        for key in DIFF_LINE_BG_COLORS:
            try:
                self.code_text.tag_raise(f"diff_{key}", "active_line")
            except Exception:
                pass
        try:
            self.code_text.tag_raise("syntax_error_line")
            self.code_text.tag_raise("sel")
        except Exception:
            pass
        if hasattr(self, "status_lbl"):
            if any(counts.values()):
                self.status_lbl.configure(
                    text=f"🔍 Disk Farkı AÇIK: +{counts['ins']} eklenen, ~{counts['chg']} değişen, -{counts['del']} silinen"
                )
            else:
                self.status_lbl.configure(text="🔍 Disk Farkı AÇIK: Diskteki dosya ile birebir aynı (kaydedilmemiş fark yok)")
        return counts

    def open_backup_version_compare(self):
        """Düzenlenen dosyanın kayıtlı geçmiş yedek sürümü varsa VersionDiffPreviewDialog penceresini açar."""
        entry = find_latest_backup_version_entry(getattr(self, "db", None), self.file_path)
        self._backup_version_entry = entry
        if not entry:
            messagebox.showinfo(
                "Geçmiş Sürüm Yok",
                "Bu dosya için veritabanında kayıtlı geçmiş yedek sürümü bulunamadı.",
                parent=cast(Any, self),
            )
            return None
        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
        return VersionDiffPreviewDialog(cast(Any, self), entry)
