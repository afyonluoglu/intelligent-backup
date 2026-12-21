"""JSON Editör Faz 4: Canlı Disk Farkı, Kayıt Öncesi .bak, Yedek Sürüm Karşılaştırma, JSON Lines (.jsonl) ve F1 Yardım Mixin'i."""

import json
import os
from pathlib import Path
from tkinter import messagebox
from typing import TYPE_CHECKING, Any, cast
import webbrowser
from ib_editor.ib_py_backup_mixin import (
    compute_live_disk_diff_tags,
    create_pre_save_snapshot_file,
    find_latest_backup_version_entry,
)
from ib_ui.restore.ib_version_diff_helpers import DIFF_LINE_BG_COLORS
from ib_ui.viewers.ib_json_engine import compute_json_stats, translate_json_error

JSON_PRE_SAVE_BACKUP_SETTING_KEY = "json_editor_pre_save_backup"
JSON_HELP_FILENAME = "ib_json_yardim.html"
JSONL_EXTENSIONS = (".jsonl", ".ndjson")


def is_jsonl_document(file_path, text=""):
    """Dosya uzantısı (.jsonl/.ndjson) veya çok satırlı bağımsız JSON kayıt yapısına göre JSON Lines belgesini tanır."""
    if file_path and str(file_path).lower().endswith(JSONL_EXTENSIONS):
        return True
    raw = (text or "").strip()
    if not raw or "\n" not in raw:
        return False
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if len(lines) < 2:
        return False
    # Normal JSON olarak tek parça geçerliyse standart JSON kabul et
    try:
        json.loads(raw)
        return False
    except json.JSONDecodeError:
        pass
    # İlk iki boş olmayan satır tek tek geçerli nesne/dizi ise JSON Lines kabul et
    for sample_ln in lines[:2]:
        try:
            obj = json.loads(sample_ln)
            if not isinstance(obj, (dict, list)):
                return False
        except json.JSONDecodeError:
            return False
    return True


def validate_jsonl_text(text):
    """JSON Lines (.jsonl/.ndjson) metnini satır-bazlı doğrular; kayıt listesi ve satır haritasını döndürür."""
    raw = text or ""
    records = []
    line_map = {"$": 1}
    has_any = False

    for line_no, raw_ln in enumerate(raw.splitlines(), start=1):
        stripped = raw_ln.strip()
        if not stripped:
            continue
        has_any = True
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            return {
                "valid": False,
                "is_jsonl": True,
                "data": None,
                "line_map": line_map,
                "error": {
                    "line": line_no,
                    "col": int(exc.colno or 1),
                    "pos": int(exc.pos or 0),
                    "msg": str(exc.msg or ""),
                    "msg_tr": f"JSONL satır hatası — {translate_json_error(exc.msg)}",
                },
                "duplicates": [],
                "stats": {"keys": 0, "objects": 0, "arrays": 0, "max_depth": 0},
                "is_minified": False,
            }
        rec_idx = len(records)
        records.append(parsed)
        line_map[f"$[{rec_idx}]"] = line_no
        if isinstance(parsed, dict):
            for k in parsed.keys():
                line_map[f"$[{rec_idx}].{k}"] = line_no

    if not has_any:
        return {
            "valid": False,
            "is_jsonl": True,
            "data": None,
            "line_map": {"$": 1},
            "error": {"line": 1, "col": 1, "pos": 0, "msg": "Empty document", "msg_tr": "JSONL belgesi boş"},
            "duplicates": [],
            "stats": {"keys": 0, "objects": 0, "arrays": 0, "max_depth": 0},
            "is_minified": False,
        }

    return {
        "valid": True,
        "is_jsonl": True,
        "data": records,
        "line_map": line_map,
        "error": None,
        "duplicates": [],
        "stats": compute_json_stats(records),
        "is_minified": False,
    }


def format_jsonl_text(text, sort_keys=False):
    """Geçerli JSON Lines içeriğini her satıra tek kompakt JSON kaydı olacak biçimde standartlaştırır."""
    res = validate_jsonl_text(text)
    if not res["valid"]:
        return None, res["error"]
    lines = [
        json.dumps(rec, ensure_ascii=False, separators=(",", ":"), sort_keys=bool(sort_keys))
        for rec in res["data"]
    ]
    return "\n".join(lines) + "\n", None


class JsonBackupAndHelpMixin:
    """JSON editörü için Canlı Disk Farkı, Kayıt Öncesi .bak, Yedek Sürüm Karşılaştırma ve F1 Yardım sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_json_backup_state(self):
        """Canlı disk farkı, kayıt öncesi .bak tercihi ve geçmiş yedek sürümü durumlarını başlatır."""
        self.live_diff_enabled = False
        self._last_snapshot_path = None
        self._live_diff_disk_cache = None
        saved = self.db.get_setting(JSON_PRE_SAVE_BACKUP_SETTING_KEY, "0") if getattr(self, "db", None) else "0"
        self.pre_save_backup_enabled = str(saved).strip().lower() in ("1", "true", "yes")
        self._backup_version_entry = find_latest_backup_version_entry(getattr(self, "db", None), self.file_path)

    def toggle_json_pre_save_backup(self):
        """Kayıt öncesi otomatik '.bak' anlık yedek alma tercihini değiştirir ve SQLite'a kaydeder."""
        self.pre_save_backup_enabled = not bool(getattr(self, "pre_save_backup_enabled", False))
        if getattr(self, "db", None):
            try:
                self.db.set_setting(JSON_PRE_SAVE_BACKUP_SETTING_KEY, "1" if self.pre_save_backup_enabled else "0")
            except Exception:
                pass
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        if hasattr(self, "status_lbl"):
            st = "Açık" if self.pre_save_backup_enabled else "Kapalı"
            self.status_lbl.configure(text=f"🛡️ Kayıt Öncesi .bak Yedeği: {st}")
        return self.pre_save_backup_enabled

    def create_json_pre_save_snapshot(self, file_path):
        """Kayıt öncesi .bak tercihi açıksa mevcut disk kopyasını aynı klasörde '.bak' olarak yedekler."""
        if not getattr(self, "pre_save_backup_enabled", False):
            return None
        try:
            snap = create_pre_save_snapshot_file(file_path)
            self._last_snapshot_path = snap
            return snap
        except OSError:
            return None

    def _clear_json_live_diff_tags(self):
        """Kod alanındaki tüm canlı disk farkı arka plan etiketlerini temizler."""
        for key in DIFF_LINE_BG_COLORS:
            self.code_text.tag_remove(f"diff_{key}", "1.0", "end")

    def toggle_json_live_diff(self, show=None):
        """Diskteki orijinal JSON ile bellek içeriği arasındaki canlı satır farkı vurgusunu açar/kapatır (Ctrl+Shift+D)."""
        if getattr(self, "read_only", False) and (show is None or show):
            return {}
        target = (not getattr(self, "live_diff_enabled", False)) if show is None else bool(show)
        self.live_diff_enabled = target
        if not target:
            self._clear_json_live_diff_tags()
            if getattr(self, "diff_line_tags", None):
                self.apply_diff_line_tags(self.code_text, self.diff_line_tags)
            self._update_cursor_status()
            if hasattr(self, "_sync_toolbar_toggle_states"):
                self._sync_toolbar_toggle_states()
            return {}
        if getattr(self, "view_mode", "split") in ("tree", "table"):
            self.set_view_mode("split")
        counts = self.refresh_json_live_diff()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        return counts

    def refresh_json_live_diff(self):
        """Diskteki kayıtlı JSON dosyası ile editör içeriğini karşılaştırıp satır farklarını renkli vurgular."""
        self._clear_json_live_diff_tags()
        if not self.file_path or not os.path.isfile(self.file_path):
            return {}
        try:
            st = os.stat(self.file_path)
            sig = (self.file_path, st.st_mtime_ns, st.st_size)
            cached = getattr(self, "_live_diff_disk_cache", None)
            if cached is not None and cached[0] == sig:
                disk_text = cached[1]
            else:
                with open(self.file_path, "r", encoding="utf-8", errors="replace") as fh:
                    disk_text = fh.read()
                self._live_diff_disk_cache = (sig, disk_text)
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
            self.code_text.tag_raise("json_error_line")
            self.code_text.tag_raise("sel")
        except Exception:
            pass
        if hasattr(self, "status_lbl"):
            if any(counts.values()):
                self.status_lbl.configure(
                    text=f"🔍 Disk Farkı AÇIK: +{counts['ins']} eklenen, ~{counts['chg']} değişen, -{counts['del']} silinen"
                )
            else:
                self.status_lbl.configure(text="🔍 Disk Farkı AÇIK: Diskteki dosya ile birebir aynı")
        return counts

    def open_json_version_compare(self):
        """Aktif JSON dosyasının kayıtlı geçmiş yedek sürümü varsa VersionDiffPreviewDialog penceresini açar (Ctrl+Shift+V)."""
        entry = find_latest_backup_version_entry(getattr(self, "db", None), self.file_path)
        self._backup_version_entry = entry
        if not entry:
            messagebox.showinfo(
                "Geçmiş Sürüm Yok",
                "Bu JSON dosyası için veritabanında kayıtlı geçmiş yedek sürümü bulunamadı.",
                parent=cast(Any, self),
            )
            return None
        from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
        return VersionDiffPreviewDialog(cast(Any, self), entry)

    def open_json_help(self, _event=None):
        """JSON Editör HTML yardım kılavuzunu (ib_json_yardim.html) varsayılan tarayıcıda açar (F1)."""
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        help_path = os.path.join(base_dir, JSON_HELP_FILENAME)
        if not os.path.isfile(help_path):
            messagebox.showwarning(
                "Yardım Dosyası Bulunamadı",
                f"JSON Editör yardım dosyası bulunamadı:\n{help_path}",
                parent=cast(Any, self),
            )
            return "break"
        try:
            webbrowser.open(Path(help_path).as_uri())
        except Exception as exc:
            messagebox.showerror("Yardım Açılamadı", f"Tarayıcıda yardım dosyası açılamadı:\n{exc}", parent=cast(Any, self))
        return "break"
