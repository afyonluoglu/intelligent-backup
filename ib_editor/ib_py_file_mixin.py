import hashlib
import os
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox


class PyEditorFileMixin:
    """Python editörü için dosya okuma, atomik kaydetme, Dirty State ve dış değişiklik algılama metotlarını sağlar."""

    @staticmethod
    def _compute_content_hash(text):
        """Verilen metin içeriğinin SHA-256 özetini hesaplar."""
        return hashlib.sha256((text or "").encode("utf-8")).hexdigest()

    def _capture_disk_stat(self):
        """Diskteki dosyanın son değişiklik zamanını (mtime) ve bayt boyutunu kaydeder."""
        try:
            st = os.stat(self.file_path)
            self._disk_mtime = st.st_mtime
            self._disk_size = st.st_size
        except OSError:
            self._disk_mtime = None
            self._disk_size = None

    def _load_file_content(self):
        """Dosya içeriğini UTF-8 (BOM dahil) öncelikli okuyarak satır sonu, hash, kodlama ve disk stat bilgisini kaydeder."""
        if not self.file_path:
            self._line_ending = "\n"
            self.full_text = ""
            self.line_count = 1
            self.word_count = 0
            self._saved_content_hash = self._compute_content_hash("")
            self.is_dirty = False
            self._disk_mtime = None
            self._disk_size = None
            return

        self._file_encoding = "utf-8"
        self._encoding_warning = False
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
                self._encoding_warning = True
                try:
                    raw_text = raw_bytes.decode("cp1254")
                    self._file_encoding = "cp1254"
                except UnicodeDecodeError:
                    raw_text = raw_bytes.decode("latin-1")
                    self._file_encoding = "latin-1"
        except OSError as exc:
            raw_text = f"# Dosya okunamadı: {exc}"
            self.read_only = True
        self._line_ending = "\r\n" if "\r\n" in raw_text else "\n"
        self.full_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        self.line_count = self.full_text.count("\n") + (1 if self.full_text else 0)
        self.word_count = len(self.full_text.split())
        self._saved_content_hash = self._compute_content_hash(self.full_text)
        self.is_dirty = False
        self._capture_disk_stat()

    def _on_text_modified(self, _event=None):
        """Kod metni değiştiğinde Dirty State durumunu, başlığı ve durum çubuğunu günceller."""
        try:
            self.code_text.edit_modified(False)
        except tk.TclError:
            return
        if self._suppress_modified:
            return
        current_text = self.code_text.get("1.0", "end-1c")
        new_dirty = self._compute_content_hash(current_text) != self._saved_content_hash
        self.line_count = current_text.count("\n") + (1 if current_text else 0)
        if new_dirty != self.is_dirty:
            self.is_dirty = new_dirty
            self._update_window_title()
            self._update_save_button_ui()
            if hasattr(self, "_sync_active_tab_metadata"):
                self._sync_active_tab_metadata()
        if hasattr(self, "_update_gutter"):
            self._update_gutter()
        if hasattr(self, "_schedule_rehighlight"):
            self._schedule_rehighlight()
        if hasattr(self, "_schedule_syntax_check"):
            self._schedule_syntax_check()
        if hasattr(self, "schedule_fold_refresh"):
            self.schedule_fold_refresh()
        if getattr(self, "live_diff_enabled", False) and hasattr(self, "refresh_live_diff_highlights"):
            if not hasattr(self, "_live_diff_debouncer"):
                from ib_ui.explorer.ib_window_utils import Debouncer
                self._live_diff_debouncer = Debouncer(self)
            self._live_diff_debouncer.schedule("live_diff", 200, self.refresh_live_diff_highlights)
        self._update_cursor_status()

    def _on_save_shortcut(self, _event=None):
        """Ctrl+S kısayolu ile dosyayı kaydeder."""
        self.save_file()
        return "break"

    def _on_save_as_shortcut(self, _event=None):
        """Ctrl+Shift+S kısayolu ile yalnızca düzenleme modunda Farklı Kaydet diyalogunu açar."""
        if getattr(self, "read_only", False):
            return "break"
        self.save_file_as()
        return "break"

    def _on_reload_shortcut(self, _event=None):
        """Ctrl+R kısayolu ile dosyayı diskten yeniden yükler."""
        self.reload_from_disk()
        return "break"

    def _write_text_to_path(self, target_path, content):
        """Metni mevcut satır sonu biçimini koruyarak geçici dosya üzerinden hedefe atomik yazar."""
        out_text = content.replace("\r\n", "\n").replace("\r", "\n")
        if self._line_ending != "\n":
            out_text = out_text.replace("\n", self._line_ending)
        dest_dir = os.path.dirname(os.path.abspath(target_path)) or "."
        os.makedirs(dest_dir, exist_ok=True)
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".ib_py_tmp_", suffix=".part", dir=dest_dir)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(out_text)
            os.replace(tmp_path, target_path)
            tmp_path = None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _has_external_disk_change(self):
        """Diskteki dosyanın mtime veya boyut bilgisinin son bilinen durumdan farklı olup olmadığını döndürür."""
        if not self.file_path or self._disk_mtime is None or self._disk_size is None:
            return False, None
        try:
            st = os.stat(self.file_path)
        except OSError:
            return False, None
        sig = (st.st_mtime, st.st_size)
        changed = (abs(st.st_mtime - self._disk_mtime) > 1e-6) or (st.st_size != self._disk_size)
        return changed, sig

    def _on_window_focus_in(self, event):
        """Pencere yeniden odaklandığında dosyada dış değişiklik olup olmadığını denetler."""
        if event is not None and event.widget is not self:
            return
        self.check_external_change(for_save=False)

    def check_external_change(self, for_save=False):
        """Diskte dış değişiklik tespit edilirse kullanıcıyı uyarır ve isterse dosyayı yeniden yükler."""
        if self._checking_external_change:
            return None
        changed, sig = self._has_external_disk_change()
        if not changed:
            return None
        if not for_save and sig == self._last_prompted_external_sig:
            return None

        self._checking_external_change = True
        try:
            msg = "Dosya diskte dışarıdan değiştirildi. Yeniden yüklemek ister misiniz?"
            if for_save:
                ans = messagebox.askyesnocancel(
                    "Dış Değişiklik Algılandı",
                    f"{msg}\n\nEvet: Diskteki yeni sürümü yükle\nHayır: Editördeki içerikle üzerine yaz\nİptal: Kaydetmeyi iptal et",
                    icon="warning",
                    parent=self,
                )
                if ans is True:
                    self.reload_from_disk(force=True)
                    return "reloaded"
                if ans is None:
                    return "cancelled"
                return "overwrite"
            self._last_prompted_external_sig = sig
            if messagebox.askyesno("Dış Değişiklik Algılandı", msg, icon="warning", parent=self):
                self.reload_from_disk(force=True)
                return "reloaded"
            return "ignored"
        finally:
            self._checking_external_change = False

    def save_file(self):
        """Aktif dosyayı UTF-8 ve mevcut satır sonuyla diske kaydeder; adsız sekmede dosya adı sorar, salt-okunurda engeller."""
        if self.is_protected_context:
            return self.save_copy_and_edit()
        if getattr(self, "read_only", False):
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text="🔒 Salt-okunur modda dosya kaydedilemez")
            return False
        if not self.file_path:
            return self.save_file_as(dialog_title="Dosyayı Kaydet")
        ext_action = self.check_external_change(for_save=True)
        if ext_action in ("reloaded", "cancelled"):
            return False

        content = self.code_text.get("1.0", "end-1c")
        if hasattr(self, "create_pre_save_snapshot"):
            self.create_pre_save_snapshot(self.file_path)
        try:
            self._write_text_to_path(self.file_path, content)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

        self.full_text = content
        self.line_count = content.count("\n") + (1 if content else 0)
        self._saved_content_hash = self._compute_content_hash(content)
        self.is_dirty = False
        self._last_prompted_external_sig = None
        self._capture_disk_stat()
        self._refresh_mode_ui()
        if hasattr(self, "_sync_active_tab_metadata"):
            self._sync_active_tab_metadata()
        self._update_cursor_status()
        return True

    def save_file_as(self, dialog_title="Farklı Kaydet"):
        """Editör içeriğini kullanıcının seçtiği yeni yerel dosya yoluna kaydedip o yola geçer."""
        init_name = (
            os.path.basename(self.file_path)
            if self.file_path
            else (self.get_active_tab_display_name() if hasattr(self, "get_active_tab_display_name") else "yeni_dosya.py")
        )
        init_dir = (
            os.path.dirname(os.path.abspath(self.file_path))
            if self.file_path
            else getattr(self, "_initial_dir", "")
        )
        new_path = filedialog.asksaveasfilename(
            parent=self,
            title=dialog_title,
            initialdir=init_dir if init_dir and os.path.isdir(init_dir) else None,
            initialfile=init_name,
            defaultextension=".py",
            filetypes=[("Python Dosyaları", "*.py *.pyw"), ("Tüm Dosyalar", "*.*")],
        )
        if not new_path:
            return False

        content = self.code_text.get("1.0", "end-1c")
        try:
            self._write_text_to_path(new_path, content)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

        self.file_path = os.path.normpath(new_path)
        self.full_text = content
        self.line_count = content.count("\n") + (1 if content else 0)
        self._saved_content_hash = self._compute_content_hash(content)
        self.is_dirty = False
        self._last_prompted_external_sig = None
        self.source_context = "local"
        self.is_protected_context = False
        self.diff_line_tags = {}
        self.item_data = dict(self.item_data, name=os.path.basename(self.file_path))
        self._capture_disk_stat()
        if hasattr(self, "console_panel") and hasattr(self.console_panel, "config_bar"):
            fdir = os.path.dirname(os.path.abspath(self.file_path))
            if os.path.isdir(fdir):
                self.console_panel.config_bar.cwd_var.set(fdir)
        self._refresh_mode_ui()
        if hasattr(self, "_sync_active_tab_metadata"):
            self._sync_active_tab_metadata()
        self._update_cursor_status()
        return True

    def save_copy_and_edit(self):
        """Korumalı MTP veya yedek sürümü dosyasını yerel diske kaydedip düzenleme modunda açar."""
        ctx_desc = "MTP geçici önizleme dosyası" if self.source_context == "mtp_temp" else "yedek sürümü dosyası"
        if not self.save_file_as(dialog_title=f"Farklı Kaydet ve Düzenle ({ctx_desc})"):
            return False
        self.set_read_only(False)
        self.code_text.focus_set()
        return True

    def reload_from_disk(self, force=False):
        """Dosyayı diskten yeniden okur; kaydedilmemiş değişiklik varsa kullanıcıdan onay ister."""
        if not self.file_path:
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text="ℹ️ Henüz diske kaydedilmemiş yeni sekme yeniden yüklenemez")
            return False
        if not force and self.is_dirty:
            ans = messagebox.askyesno(
                "Yeniden Yükle",
                "Kaydedilmemiş değişiklikler var. Diskteki içeriği yeniden yüklemek istediğinize emin misiniz?",
                icon="warning",
                parent=self,
            )
            if not ans:
                return False
        self._last_prompted_external_sig = None
        self._load_file_content()
        self._populate_code()
        self._refresh_mode_ui()
        if hasattr(self, "_sync_active_tab_metadata"):
            self._sync_active_tab_metadata()
        return True

    def _prompt_save_dirty_current_tab(self):
        """Aktif sekme kirliyse Kaydet / Kaydetme / İptal onayı sorar; devam edilebilirse True döndürür."""
        if not self.is_dirty:
            return True
        disp = (
            self.get_active_tab_display_name()
            if hasattr(self, "get_active_tab_display_name")
            else os.path.basename(self.file_path)
        )
        ans = messagebox.askyesnocancel(
            "Kaydedilmemiş Değişiklikler",
            f"'{disp}' dosyasında kaydedilmemiş değişiklikler var.\n\n"
            "Kapatmadan önce kaydetmek ister misiniz?",
            icon="warning",
            parent=self,
        )
        if ans is None:
            return False
        if ans is True and not self.save_file():
            return False
        return True

    def _on_close(self):
        """Pencere kapatılırken tüm açık sekmelerdeki kaydedilmemiş değişiklikler için onay ister."""
        if hasattr(self, "_snapshot_active_tab"):
            self._snapshot_active_tab()
        tabs = list(getattr(self, "_tabs", []) or [])
        if tabs:
            for tab in tabs:
                if tab.get("is_dirty"):
                    self.switch_to_tab(tab["id"], focus_editor=False)
                    if not self._prompt_save_dirty_current_tab():
                        return
        elif not self._prompt_save_dirty_current_tab():
            return
        if getattr(self, "_rehighlight_after_id", None) is not None:
            try:
                self.after_cancel(self._rehighlight_after_id)
            except tk.TclError:
                pass
            self._rehighlight_after_id = None
        if getattr(self, "_runner_poll_after_id", None) is not None:
            try:
                self.after_cancel(self._runner_poll_after_id)
            except tk.TclError:
                pass
            self._runner_poll_after_id = None
        if getattr(self, "_syntax_check_after_id", None) is not None:
            try:
                self.after_cancel(self._syntax_check_after_id)
            except tk.TclError:
                pass
            self._syntax_check_after_id = None
        if getattr(self, "runner", None) is not None and self.runner.is_running:
            self.runner.stop()
        if hasattr(self, "close_autocomplete_popup"):
            self.close_autocomplete_popup()
        self.destroy()
