"""JSON Editör için dosya okuma, atomik kaydetme, hatalı JSON kayıt koruması, yeni/aç ve dış değişiklik algılama Mixin'i."""

import hashlib
import os
import tempfile
from tkinter import filedialog, messagebox
from typing import TYPE_CHECKING, Any, cast
from ib_ui.viewers.ib_json_backup_mixin import is_jsonl_document, validate_jsonl_text
from ib_ui.viewers.ib_json_engine import (
    PROTECTED_JSON_CONTEXTS,
    detect_json_source_context,
    validate_json_text,
)


class JsonFileOpsMixin:
    """JSON editörü için dosya yaşam döngüsü, atomik yazma ve dış değişiklik algılama metotlarını sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    @staticmethod
    def _compute_hash(text):
        """Metin içeriğinin SHA-256 özetini döndürür."""
        return hashlib.sha256((text or "").encode("utf-8")).hexdigest()

    def _capture_disk_stat(self):
        """Diskteki dosyanın son değişiklik zamanını ve boyutunu kaydeder."""
        if not self.file_path:
            self._disk_mtime = None
            self._disk_size = None
            return
        try:
            st = os.stat(self.file_path)
            self._disk_mtime = st.st_mtime
            self._disk_size = st.st_size
        except OSError:
            self._disk_mtime = None
            self._disk_size = None

    def _load_initial_content(self, explicit_content=None):
        """Dosya içeriğini UTF-8 (BOM dahil) öncelikli okur veya verilen bellek içeriğini yükler."""
        self._file_encoding = "utf-8"
        if explicit_content is not None:
            raw_text = str(explicit_content)
        elif self.file_path:
            try:
                with open(self.file_path, "rb") as fb:
                    raw_bytes = fb.read()
                try:
                    if raw_bytes.startswith(b"\xef\xbb\xbf"):
                        raw_text = raw_bytes.decode("utf-8-sig")
                        self._file_encoding = "utf-8-sig"
                    else:
                        raw_text = raw_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    try:
                        raw_text = raw_bytes.decode("cp1254")
                        self._file_encoding = "cp1254"
                    except UnicodeDecodeError:
                        raw_text = raw_bytes.decode("latin-1")
                        self._file_encoding = "latin-1"
            except OSError as exc:
                raw_text = f"{{\n  \"error\": \"Dosya okunamadı: {exc}\"\n}}\n"
                self.read_only = True
        else:
            raw_text = "{\n  \n}\n"

        self._line_ending = "\r\n" if "\r\n" in raw_text else "\n"
        self.full_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        self.line_count = self.full_text.count("\n") + (1 if self.full_text else 0)
        self._saved_content_hash = self._compute_hash(self.full_text)
        self.is_dirty = False
        self._capture_disk_stat()

    def new_json_document(self):
        """Yeni boş bir JSON belgesi başlatır; kaydedilmemiş değişiklik varsa onay ister (Ctrl+N)."""
        if self.read_only:
            return False
        if self.is_dirty:
            if not messagebox.askyesno(
                "Kaydedilmemiş Değişiklikler",
                "Mevcut JSON belgesindeki değişiklikler kaybolacak. Yeni boş JSON açılsın mı?",
                parent=cast(Any, self),
            ):
                return False
        self.file_path = ""
        self.source_context = "local"
        self.is_protected_context = False
        self._minified_banner_dismissed = False
        self._load_initial_content('{\n  \n}\n')
        self._populate_code()
        self._refresh_mode_ui()
        return True

    def open_json_file_dialog(self):
        """Diskten başka bir JSON/JSONL dosyası seçip bu pencerede açar (Ctrl+O)."""
        if self.read_only:
            return False
        init_dir = os.path.dirname(os.path.abspath(self.file_path)) if self.file_path else os.getcwd()
        chosen = filedialog.askopenfilename(
            parent=cast(Any, self),
            title="JSON Dosyası Aç",
            initialdir=init_dir if os.path.isdir(init_dir) else None,
            filetypes=[("JSON Dosyaları", "*.json *.jsonl *.ndjson"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen or not os.path.isfile(chosen):
            return False
        if self.is_dirty:
            if not messagebox.askyesno(
                "Kaydedilmemiş Değişiklikler",
                "Mevcut değişiklikler kaybolacak. Seçilen dosya yüklensin mi?",
                parent=cast(Any, self),
            ):
                return False
        self.file_path = os.path.normpath(chosen)
        self.source_context = detect_json_source_context(self.file_path)
        self.is_protected_context = self.source_context in PROTECTED_JSON_CONTEXTS
        self.read_only = True if self.is_protected_context else False
        self._minified_banner_dismissed = False
        self._load_initial_content()
        self._populate_code()
        self._refresh_mode_ui()
        return True

    def _write_text_to_path(self, target_path, content):
        """JSON içeriğini satır sonunu koruyarak geçici dosya üzerinden hedefe atomik yazar."""
        out_text = content.replace("\r\n", "\n").replace("\r", "\n")
        if self._line_ending != "\n":
            out_text = out_text.replace("\n", self._line_ending)
        dest_dir = os.path.dirname(os.path.abspath(target_path)) or "."
        os.makedirs(dest_dir, exist_ok=True)
        enc = "utf-8-sig" if self._file_encoding == "utf-8-sig" else "utf-8"
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".ib_json_tmp_", suffix=".part", dir=dest_dir)
            with os.fdopen(fd, "w", encoding=enc, newline="") as fh:
                fh.write(out_text)
            os.replace(tmp_path, target_path)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _confirm_invalid_json_save(self, text):
        """JSON/JSONL sözdizimi hatalıysa kaydetmeden önce kullanıcıdan açık onay ister."""
        if is_jsonl_document(getattr(self, "file_path", ""), text):
            res = validate_jsonl_text(text)
        else:
            res = validate_json_text(text)
        if res["valid"]:
            return True
        err = res.get("error") or {}
        return bool(
            messagebox.askyesno(
                "Hatalı JSON Sözdizimi",
                f"JSON sözdizimi geçersiz görünüyor (Satır {err.get('line', 1)}, Sütun {err.get('col', 1)}):\n"
                f"{err.get('msg_tr', 'Sözdizimi hatası')}\n\n"
                "Buna rağmen dosyayı kaydetmek istiyor musunuz?",
                icon="warning",
                parent=cast(Any, self),
            )
        )

    def save_file(self):
        """Aktif JSON belgesini hatalı JSON koruması, isteğe bağlı .bak yedeği ve atomik yazma ile diske kaydeder (Ctrl+S)."""
        if self.is_protected_context or self.read_only:
            return False
        if not self.file_path:
            return self.save_file_as()
        current_text = self.code_text.get("1.0", "end-1c")
        if not self._confirm_invalid_json_save(current_text):
            return False
        if hasattr(self, "create_json_pre_save_snapshot"):
            self.create_json_pre_save_snapshot(self.file_path)
        try:
            self._write_text_to_path(self.file_path, current_text)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"JSON dosyası kaydedilemedi:\n{exc}", parent=cast(Any, self))
            return False
        self.full_text = current_text
        self._saved_content_hash = self._compute_hash(current_text)
        self.is_dirty = False
        self._capture_disk_stat()
        self._live_diff_disk_cache = None
        self._last_prompted_external_sig = None
        self._update_window_title()
        self._update_save_button_ui()
        if getattr(self, "live_diff_enabled", False) and hasattr(self, "refresh_json_live_diff"):
            self.refresh_json_live_diff()
        return True

    def save_file_as(self):
        """JSON içeriğini yeni bir yerel dosya yoluna atomik olarak kaydeder (Ctrl+Shift+S)."""
        init_dir = os.path.dirname(os.path.abspath(self.file_path)) if self.file_path else os.getcwd()
        init_name = os.path.basename(self.file_path) if self.file_path else "yeni.json"
        chosen = filedialog.asksaveasfilename(
            parent=cast(Any, self),
            title="JSON Dosyasını Farklı Kaydet",
            initialdir=init_dir if os.path.isdir(init_dir) else None,
            initialfile=init_name,
            defaultextension=".json",
            filetypes=[("JSON Dosyaları", "*.json *.jsonl *.ndjson"), ("Tüm Dosyalar", "*.*")],
        )
        if not chosen:
            return False
        current_text = self.code_text.get("1.0", "end-1c")
        if not self._confirm_invalid_json_save(current_text):
            return False
        try:
            self._write_text_to_path(chosen, current_text)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=cast(Any, self))
            return False
        self.file_path = os.path.normpath(chosen)
        self.source_context = "local"
        self.is_protected_context = False
        self.read_only = False
        self.full_text = current_text
        self._saved_content_hash = self._compute_hash(current_text)
        self.is_dirty = False
        self._capture_disk_stat()
        self._last_prompted_external_sig = None
        self._refresh_mode_ui()
        return True

    def save_copy_and_edit(self):
        """Korumalı MTP veya yedek sürümünü yerel kopya olarak kaydedip düzenleme moduna geçirir."""
        return self.save_file_as()

    def reload_from_disk(self):
        """Dosyayı diskten yeniden yükler; kaydedilmemiş değişiklik varsa onay ister (Ctrl+R)."""
        if not self.file_path or not os.path.isfile(self.file_path):
            return False
        if self.is_dirty:
            if not messagebox.askyesno(
                "Kaydedilmemiş Değişiklikler",
                "Kaydedilmemiş değişiklikler kaybolacak. Diskten yeniden yüklensin mi?",
                parent=cast(Any, self),
            ):
                return False
        self._load_initial_content()
        self._populate_code()
        self._update_window_title()
        self._update_save_button_ui()
        return True

    def _on_window_focus_in(self, event=None):
        """Pencere odaklandığında yerel dosyanın dışarıdan değişip değişmediğini kontrol eder."""
        if event is not None and event.widget is not self:
            return
        if self._checking_external_change or not self.file_path or self.is_protected_context:
            return
        if self._disk_mtime is None or not os.path.isfile(self.file_path):
            return
        try:
            st = os.stat(self.file_path)
        except OSError:
            return
        sig = (st.st_mtime, st.st_size)
        if sig == (self._disk_mtime, self._disk_size) or sig == self._last_prompted_external_sig:
            return
        self._checking_external_change = True
        self._last_prompted_external_sig = sig
        try:
            if messagebox.askyesno(
                "Dış Değişiklik Algılandı",
                f"'{os.path.basename(self.file_path)}' dosyası diskte başka bir uygulama tarafından değiştirilmiş.\n\n"
                "Diskteki güncel içeriği yüklemek ister misiniz?",
                parent=cast(Any, self),
            ):
                self._load_initial_content()
                self._populate_code()
                self._update_window_title()
                self._update_save_button_ui()
        finally:
            self._checking_external_change = False
