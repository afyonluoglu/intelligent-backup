import difflib
import os
import queue
import re
import threading
import tkinter as tk
from datetime import datetime
from ib_core.ib_docx_diff import compute_docx_diff_summary
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_theme import THEMES

# Karşılaştırma ve görüntüleyici pencerelerinde kullanılan satır farkı arka plan renkleri
DIFF_LINE_BG_COLORS = {
    "ins": "#104B21",  # Eklenen satırlar
    "del": "#722D2D",  # Silinen satırlar
    "chg": "#725315",  # Değişen satırlar
}

# Tablolarda (Analiz & Geri Dön) Python ve Word satır farkı özetleri için ortak sabitler
MAX_PY_DIFF_SUMMARY_BYTES = 1048576
DIFF_SUMMARY_EXTS = (".py", ".pyw", ".docx")
WORD_EXTS = (".docx", ".doc")
PY_DIFF_PENDING_TEXT = "Hesaplanıyor..."
PY_DIFF_PENDING_BG = "#3a321c"
PY_DIFF_PENDING_FG = "#ffe082"
PY_DIFF_DONE_BG = "#1b2f3a"
PY_DIFF_DONE_FG = "#b3e5fc"
WORD_DIFF_DONE_BG = "#2b1d3d"
WORD_DIFF_DONE_FG = THEMES["dark"]["row_word_fg"]


def _parse_datetime_safe(dt_text):
    """Metin formatındaki tarih-saati datetime nesnesine dönüştürür; başarısız olursa None döndürür."""
    raw = (dt_text or "").strip().replace("T", " ")
    if not raw or raw == "-":
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except ValueError:
            continue
    return None


def format_time_delta_tr(newer_dt, older_dt):
    """İki tarih arasındaki farkı okunabilir Türkçe metne çevirir."""
    if not newer_dt or not older_dt:
        return "Bilinmiyor"
    diff_sec = int((newer_dt - older_dt).total_seconds())
    abs_sec = abs(diff_sec)
    if abs_sec < 60:
        return "Aynı zaman"
    days = abs_sec // 86400
    hours = (abs_sec % 86400) // 3600
    mins = (abs_sec % 3600) // 60
    parts = []
    if days > 0:
        parts.append(f"{days} gün")
    if hours > 0 and len(parts) < 2:
        parts.append(f"{hours} saat")
    if mins > 0 and not days and len(parts) < 2:
        parts.append(f"{mins} dk")
    span = " ".join(parts) or "1 dk'dan az"
    return f"{span} önce" if diff_sec >= 0 else f"{span} sonra"


def _resolve_local_dir_from_parts(src_parts):
    """Yol parçalarından yerel dosya sistemi klasörünü merkezi MTPService yardımcısıyla çözer."""
    return MTPService.resolve_local_dir_from_parts(src_parts)


def _resolve_live_source_file(entry, db):
    """Profil kuralından orijinal canlı kaynak dosya yolunu çözümler; bulunamazsa None döndürür."""
    if not db or not entry:
        return None
    pname = (entry.get("profile_name") or "").strip()
    rel_path = (entry.get("relative_path") or entry.get("file_name") or "").replace("/", os.sep).lstrip(os.sep)
    rule_target = os.path.normpath(entry.get("rule_target_dir") or entry.get("target_folder") or "").lower()
    if not pname or not rel_path:
        return None
    try:
        prof = db.get_profile_by_name(pname)
    except Exception:
        prof = None
    if not prof:
        return None

    rules = prof.get("rules") or []
    matched_rules = [
        r for r in rules
        if os.path.normpath(r.get("target_dir") or "").lower() == rule_target
    ] or rules

    for rule in matched_rules:
        base_dir = _resolve_local_dir_from_parts(rule.get("source_path") or [])
        if base_dir:
            try:
                from ib_core.ib_version_manager import VersionManager
                candidate = VersionManager._safe_join_under_root(base_dir, rel_path)
            except ValueError:
                continue
            if os.path.isfile(candidate):
                return candidate
    return None


def compute_version_comparison_summary(entry, db=None):
    """Seçili sürüm kaydı ile canlı kaynak (yoksa ana hedef) dosyanın boyut, tarih ve fark özetini hesaplar."""
    is_new_only = (str(entry.get("archive_reason") or "").upper() == "NEW" and not entry.get("version_id"))
    old_path = "" if is_new_only else os.path.normpath(entry.get("source_copy_path", "") or "")
    explicit_live = (entry.get("live_source_path") or "").strip()
    if explicit_live and os.path.isfile(explicit_live):
        live_src_path = os.path.normpath(explicit_live)
    else:
        live_src_path = _resolve_live_source_file(entry, db)
    target_path = os.path.normpath(entry.get("target_file_path", "") or "")
    using_live_source = bool(live_src_path)
    new_path = live_src_path if using_live_source else target_path
    old_exists = bool(old_path and os.path.isfile(old_path))
    new_exists = bool(new_path and os.path.isfile(new_path))

    old_size = 0 if is_new_only else int(entry.get("size_bytes", 0) or 0)
    old_mtime_str = "Eski Sürüm Yok" if is_new_only else (entry.get("file_modified_at") or "-")
    if old_exists:
        try:
            st_old = os.stat(old_path)
            old_size = int(st_old.st_size)
            old_mtime_str = datetime.fromtimestamp(st_old.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        except OSError:
            pass

    new_size = None
    new_mtime_str = "Hedefte Yok / Silinmiş"
    if new_exists:
        try:
            st_new = os.stat(new_path)
            new_size = int(st_new.st_size)
            new_mtime_str = datetime.fromtimestamp(st_new.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        except OSError:
            new_exists = False

    if is_new_only:
        size_diff_txt = "Yeni Eklenen Dosya"
    elif new_size is not None:
        delta_b = new_size - old_size
        if delta_b == 0:
            size_diff_txt = "Aynı boyut (0 B)"
        elif delta_b > 0:
            size_diff_txt = f"+{MTPService.format_file_size(delta_b)} (Güncel daha büyük)"
        else:
            size_diff_txt = f"-{MTPService.format_file_size(abs(delta_b))} (Güncel daha küçük)"
    else:
        size_diff_txt = "Güncel dosya hedefte yok"

    if is_new_only:
        date_diff_txt = "İlk Yedek"
    else:
        old_dt = _parse_datetime_safe(old_mtime_str) or _parse_datetime_safe(entry.get("backup_at"))
        new_dt = _parse_datetime_safe(new_mtime_str) if new_exists else None
        date_diff_txt = format_time_delta_tr(new_dt, old_dt)

    return {
        "old_path": old_path,
        "new_path": new_path,
        "old_exists": old_exists,
        "new_exists": new_exists,
        "old_size": old_size,
        "new_size": new_size,
        "old_size_str": "Yok (İlk Yedek)" if is_new_only else MTPService.format_file_size(old_size),
        "new_size_str": MTPService.format_file_size(new_size) if new_size is not None else "Yok",
        "old_mtime_str": old_mtime_str,
        "new_mtime_str": new_mtime_str,
        "backup_at_str": (entry.get("backup_at") or "").replace("T", " ")[:19] or "-",
        "size_diff_txt": size_diff_txt,
        "date_diff_txt": date_diff_txt,
        "using_live_source": using_live_source,
        "is_new_only": is_new_only,
    }


def compute_diff_line_tags(old_lines, new_lines):
    """İki satır listesi arasındaki farkları hesaplayıp (eski_etiketler, yeni_etiketler) sözlüklerini döndürür."""
    old_tags = {}
    new_tags = {}
    if old_lines is None or new_lines is None:
        return old_tags, new_tags
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "delete":
            for ln in range(i1 + 1, i2 + 1):
                old_tags[ln] = "del"
        elif tag == "insert":
            for ln in range(j1 + 1, j2 + 1):
                new_tags[ln] = "ins"
        elif tag == "replace":
            for ln in range(i1 + 1, i2 + 1):
                old_tags[ln] = "chg"
            for ln in range(j1 + 1, j2 + 1):
                new_tags[ln] = "chg"
    return old_tags, new_tags


def compute_python_line_diff_summary(source_path, backup_path, max_bytes=MAX_PY_DIFF_SUMMARY_BYTES):
    """İki Python dosyası arasındaki satır farkını karşılaştırma penceresiyle aynı formülde (+eklendi, -silindi/değişti) hesaplar."""
    if not source_path or not backup_path:
        return None
    if not (os.path.isfile(source_path) and os.path.isfile(backup_path)):
        return None
    try:
        if os.path.getsize(source_path) > max_bytes or os.path.getsize(backup_path) > max_bytes:
            return "Büyük dosya (sağ tık: Değişenler)"
        with open(backup_path, "r", encoding="utf-8", errors="replace", newline="") as f_old:
            old_text = f_old.read()
        with open(source_path, "r", encoding="utf-8", errors="replace", newline="") as f_new:
            new_text = f_new.read()
    except OSError:
        return None

    if old_text == new_text:
        return "İçerik aynı (tarih farklı)"

    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()
    opcodes = difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes()
    added = sum(j2 - j1 for tag, _, _, j1, j2 in opcodes if tag in ("insert", "replace"))
    removed = sum(i2 - i1 for tag, i1, i2, _, _ in opcodes if tag in ("delete", "replace"))

    parts = []
    if added:
        parts.append(f"+{added} eklendi")
    if removed:
        parts.append(f"-{removed} silindi/değişti")
    return ", ".join(parts) if parts else "Satır sonu farkı (CRLF/LF)"


def compute_file_diff_summary(source_path, backup_path):
    """Python (.py/.pyw) veya Word (.docx) dosyaları için tablo sütununda gösterilecek fark özetini döndürür."""
    low = str(source_path or backup_path or "").lower()
    if low.endswith(".docx"):
        return compute_docx_diff_summary(source_path, backup_path)
    if low.endswith((".py", ".pyw")):
        return compute_python_line_diff_summary(source_path, backup_path)
    return None


def parse_diff_summary_line_counts(summary_text):
    """Tek bir Python/DOCX fark özeti metninden (eklenen, çıkarılan) satır/blok sayılarını çıkarır."""
    if not summary_text:
        return None
    raw = str(summary_text).strip()
    if not raw or raw == PY_DIFF_PENDING_TEXT:
        return None
    low = raw.replace("İ", "i").replace("I", "ı").lower()
    if low.startswith(("büyük dosya", "büyük word", "şifreli word", "word içeriği okunamadı")):
        return None
    head = raw.split("•", 1)[0]
    m_add = re.search(r"\+(\d+)\s+eklendi", head)
    m_rem = re.search(r"-(\d+)\s+silindi", head)
    if m_add or m_rem:
        return (int(m_add.group(1)) if m_add else 0, int(m_rem.group(1)) if m_rem else 0)
    if (
        "içerik aynı" in low
        or "satır sonu farkı" in low
        or "değişiklik algılandı" in low
        or re.search(r"~(\d+)\s+değişti", head)
    ):
        return (0, 0)
    return None


def format_total_diff_lines_summary(items):
    """Verilen öğelerdeki hesaplanmış Python ve DOCX farklarını 'Toplam Satırlar > ...' biçiminde özetler."""
    py_count = py_add = py_rem = 0
    docx_count = docx_add = docx_rem = 0
    for it in (items or ()):
        if not isinstance(it, dict) or it.get("is_folder"):
            continue
        fname = str(it.get("name") or it.get("file_name") or "").strip().lower()
        if not fname.endswith(DIFF_SUMMARY_EXTS):
            continue
        counts = parse_diff_summary_line_counts(it.get("_py_diff_summary"))
        if counts is None:
            continue
        add_n, rem_n = counts
        if fname.endswith(".docx"):
            docx_count += 1
            docx_add += add_n
            docx_rem += rem_n
        else:
            py_count += 1
            py_add += add_n
            py_rem += rem_n
    parts = []
    if py_count > 0:
        parts.append(f"Python: + {py_add} – {py_rem}")
    if docx_count > 0:
        parts.append(f"DOCX: + {docx_add} – {docx_rem}")
    return f"Toplam Satırlar > {'   '.join(parts)}" if parts else ""


def is_word_filename(file_name):
    """Dosya adının Word belgesi (.docx veya .doc) uzantılı olup olmadığını döndürür."""
    return str(file_name or "").strip().lower().endswith(WORD_EXTS)


def get_file_type_row_tags(file_name):
    """Dosya uzantısına göre Treeview satır renk etiketini (row_python/markdown/json/word) döndürür."""
    low = str(file_name or "").strip().lower()
    if low.endswith((".py", ".pyw")):
        return ("row_python",)
    if low.endswith(".md"):
        return ("row_markdown",)
    if low.endswith((".json", ".jsonl", ".ndjson")):
        return ("row_json",)
    if low.endswith(WORD_EXTS):
        return ("row_word",)
    return ()


def configure_file_type_treeview_tags(tree, theme=None):
    """Treeview üzerinde Python, Markdown, JSON ve Word satır renk etiketlerini tanımlar."""
    pal = theme or THEMES["dark"]
    tree.tag_configure("row_python", foreground=pal["row_python_fg"])
    tree.tag_configure("row_markdown", foreground=pal["row_markdown_fg"])
    tree.tag_configure("row_json", foreground=pal["row_json_fg"])
    tree.tag_configure("row_word", foreground=pal["row_word_fg"])


def configure_py_diff_treeview_tags(tree, theme=None):
    """Treeview üzerinde Python ve Word satır farkı ile dosya türü renk etiketlerini tanımlar."""
    pal = theme or THEMES["dark"]
    configure_file_type_treeview_tags(tree, pal)
    tree.tag_configure("py_diff_pending", background=PY_DIFF_PENDING_BG, foreground=PY_DIFF_PENDING_FG)
    tree.tag_configure("py_diff_done", background=PY_DIFF_DONE_BG, foreground=PY_DIFF_DONE_FG)
    tree.tag_configure(
        "word_diff_done",
        background=WORD_DIFF_DONE_BG,
        foreground=pal.get("row_word_fg", WORD_DIFF_DONE_FG),
    )


def get_py_diff_row_tags(summary_text, file_name=""):
    """Python/Word satır farkı özeti ve dosya adına göre Treeview satır renk etiketini döndürür."""
    if not summary_text:
        return ("row_word",) if is_word_filename(file_name) else ()
    if summary_text == PY_DIFF_PENDING_TEXT:
        return ("py_diff_pending",)
    return ("word_diff_done",) if is_word_filename(file_name) else ("py_diff_done",)


class TreeviewPythonDiffRunner:
    """Treeview tablolarındaki Python satır farkı özetlerini UI'yi dondurmadan arka planda hesaplayıp renklendirir."""

    def __init__(self, widget, tree, col_name, on_update=None):
        """Ortak arka plan satır farkı yöneticisini hedef pencere, Treeview ve sütun adıyla başlatır."""
        self._widget = widget
        self._tree = tree
        self._col_name = col_name
        self._on_update = on_update
        self._run_seq = 0
        self._stop_event = threading.Event()
        self._queue = queue.Queue()
        self._poll_after_id = None

    def cancel(self):
        """Devam eden arka plan hesaplamasını ve zamanlanmış kuyruk yoklamasını güvenle iptal eder."""
        self._run_seq += 1
        self._stop_event.set()
        if self._poll_after_id is not None:
            try:
                self._widget.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    @staticmethod
    def cleanup_pending_items(items):
        """Pencere erken kapatıldığında 'Hesaplanıyor...' aşamasında kalan öğelerin geçici işaretini temizler."""
        for it in (items or []):
            if it.get("_py_diff_summary") == PY_DIFF_PENDING_TEXT:
                it.pop("_py_diff_summary", None)

    def _apply_row(self, rid, text, tags):
        """Belirtilen Treeview satırının hedef sütun metnini ve renk etiketlerini günceller."""
        try:
            if not self._widget.winfo_exists() or not rid or not self._tree.exists(rid):
                return
            self._tree.set(rid, self._col_name, text)
            self._tree.item(rid, tags=tags)
        except tk.TclError:
            pass

    def start(self, tasks, get_row_id_fn, compute_fn=None):
        """Verilen (item, new_path, old_path, fallback_text) görevleri için arka plan satır farkı hesaplamasını başlatır."""
        self.cancel()
        if not tasks:
            return
        run_id = self._run_seq
        stop_ev = threading.Event()
        self._stop_event = stop_ev
        diff_fn = compute_fn or compute_python_line_diff_summary

        for item, _new_p, _old_p, _fallback in tasks:
            item["_py_diff_summary"] = PY_DIFF_PENDING_TEXT
            self._apply_row(get_row_id_fn(item), PY_DIFF_PENDING_TEXT, ("py_diff_pending",))

        def _worker():
            try:
                for item, new_p, old_p, fallback_txt in tasks:
                    if stop_ev.is_set():
                        return
                    summary = diff_fn(new_p, old_p)
                    if not stop_ev.is_set():
                        self._queue.put((run_id, item, summary, fallback_txt))
            finally:
                self._queue.put((run_id, None, None, None))

        threading.Thread(target=_worker, daemon=True).start()
        self._poll(run_id, get_row_id_fn)

    def _poll(self, run_id, get_row_id_fn):
        """Arka plan kuyruğundan gelen sonuçları ana iş parçacığında tabloya uygular."""
        self._poll_after_id = None
        if run_id != self._run_seq or self._stop_event.is_set():
            return
        try:
            if not self._widget.winfo_exists():
                return
        except tk.TclError:
            return

        done = False
        updated = False
        while True:
            try:
                msg_run_id, item, summary, fallback_txt = self._queue.get_nowait()
            except queue.Empty:
                break
            if msg_run_id != self._run_seq:
                continue
            if item is None:
                done = True
                break
            updated = True
            fname = item.get("name") or item.get("file_name") or ""
            if summary:
                item["_py_diff_summary"] = summary
                self._apply_row(get_row_id_fn(item), summary, get_py_diff_row_tags(summary, file_name=fname))
            else:
                item.pop("_py_diff_summary", None)
                self._apply_row(get_row_id_fn(item), fallback_txt, get_py_diff_row_tags(None, file_name=fname))

        if (updated or done) and callable(self._on_update):
            try:
                self._on_update()
            except tk.TclError:
                pass

        if not done and run_id == self._run_seq and not self._stop_event.is_set():
            try:
                self._poll_after_id = self._widget.after(30, lambda: self._poll(run_id, get_row_id_fn))
            except tk.TclError:
                self._poll_after_id = None
