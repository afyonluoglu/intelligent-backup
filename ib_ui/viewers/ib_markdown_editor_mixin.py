"""Markdown Görüntüleyici/Editör penceresi için dosya/DB kaydı, Dirty State, bağlam koruması ve MD biçimlendirme yardımcıları."""

import hashlib
import os
import re
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox
from ib_core import ib_safety_utils

PROTECTED_MD_CONTEXTS = frozenset({"mtp_temp", "backup_version"})
VALID_MD_CONTEXTS = frozenset({"local", "database", "mtp_temp", "backup_version"})
_RAW_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


def detect_md_source_context(file_path=None, source_context=None, has_memory_content=False):
    """Markdown belgesinin yerel dosya, veritabanı, MTP önizleme veya yedek sürümü bağlamında açıldığını belirler."""
    if source_context is not None:
        ctx = str(source_context).strip().lower()
        if ctx in VALID_MD_CONTEXTS:
            return ctx
    if has_memory_content and not file_path:
        return "database"
    if file_path:
        norm_p = os.path.abspath(os.path.normpath(file_path))
        session_dir = getattr(ib_safety_utils, "_SESSION_PREVIEW_DIR", None)
        if session_dir and os.path.isdir(session_dir):
            try:
                abs_sess = os.path.abspath(os.path.normpath(session_dir))
                if os.path.normcase(os.path.commonpath([norm_p, abs_sess])) == os.path.normcase(abs_sess):
                    return "mtp_temp"
            except ValueError:
                pass
        parts_low = {p.lower() for p in norm_p.replace("/", "\\").split("\\") if p}
        if "_ib_versions" in parts_low or ".ib_versions" in parts_low:
            return "backup_version"
    return "local" if file_path else "database"


class MarkdownEditorMixin:
    """Markdown editörü için dosya/DB içerik yönetimi, atomik kayıt, Dirty State ve MD biçimlendirme metotlarını sağlar."""

    @staticmethod
    def _compute_content_hash(text):
        """Verilen Markdown metninin SHA-256 özetini hesaplar."""
        return hashlib.sha256((text or "").encode("utf-8")).hexdigest()

    @staticmethod
    def _extract_raw_toc_entries(text):
        """Ham Markdown metnindeki başlıkları (#..######) kod bloklarını atlayarak (seviye, başlık, satır indeksi) olarak çıkarır."""
        entries = []
        in_fence = False
        for line_no, raw_line in enumerate((text or "").split("\n"), start=1):
            stripped = raw_line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            m = _RAW_HEADING_RE.match(raw_line)
            if m:
                entries.append((len(m.group(1)), m.group(2).strip(), f"{line_no}.0"))
        return entries

    def _capture_disk_stat(self):
        """Diskteki Markdown dosyasının mtime ve boyut bilgisini kaydeder."""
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

    def _load_initial_content(self, initial_content=None):
        """Belge içeriğini bellekten/veritabanından veya diskteki dosyadan UTF-8 öncelikli olarak yükler."""
        self._file_encoding = "utf-8"
        if initial_content is not None:
            raw_text = str(initial_content)
        elif self.file_path:
            try:
                with open(self.file_path, "rb") as fb:
                    raw_bytes = fb.read()
                if raw_bytes.startswith(b"\xef\xbb\xbf"):
                    raw_text = raw_bytes.decode("utf-8-sig")
                    self._file_encoding = "utf-8-sig"
                else:
                    try:
                        raw_text = raw_bytes.decode("utf-8")
                    except UnicodeDecodeError:
                        try:
                            raw_text = raw_bytes.decode("cp1254")
                            self._file_encoding = "cp1254"
                        except UnicodeDecodeError:
                            raw_text = raw_bytes.decode("latin-1")
                            self._file_encoding = "latin-1"
            except OSError as exc:
                raw_text = f"(Dosya okunamadı: {exc})"
                self.read_only = True
        else:
            raw_text = ""

        self._line_ending = "\r\n" if "\r\n" in raw_text else "\n"
        self.full_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        self._recompute_text_stats(self.full_text)
        self._saved_content_hash = self._compute_content_hash(self.full_text)
        self.is_dirty = False
        self._capture_disk_stat()

    def _recompute_text_stats(self, text):
        """Verilen metne göre satır ve kelime sayacı değerlerini günceller."""
        t = text or ""
        self.line_count = t.count("\n") + (1 if t else 0)
        self.word_count = len(t.split())

    def get_content(self):
        """Aktif Markdown içeriğini (düzenleme modundaysa canlı metin alanından) döndürür."""
        if not getattr(self, "read_only", True) and hasattr(self, "doc_text"):
            try:
                return self.doc_text.get("1.0", "end-1c")
            except tk.TclError:
                pass
        return getattr(self, "full_text", "")

    def set_content(self, text, mark_clean=True):
        """Program tarafından (örneğin veritabanından) yeni Markdown içeriğini pencereye yükler."""
        raw_text = "" if text is None else str(text)
        self._line_ending = "\r\n" if "\r\n" in raw_text else "\n"
        norm_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        self.full_text = norm_text
        self._recompute_text_stats(norm_text)
        if mark_clean:
            self._saved_content_hash = self._compute_content_hash(norm_text)
            self.is_dirty = False
        else:
            self.is_dirty = self._compute_content_hash(norm_text) != self._saved_content_hash
        if hasattr(self, "doc_text"):
            self.render_document()
        if hasattr(self, "_refresh_mode_ui"):
            self._refresh_mode_ui()

    def _on_text_modified(self, _event=None):
        """Düzenleme modunda metin değiştikçe Dirty State, sayaçlar ve İçindekiler listesini günceller."""
        try:
            self.doc_text.edit_modified(False)
        except tk.TclError:
            return
        if getattr(self, "_suppress_modified", False) or getattr(self, "read_only", True):
            return
        current_text = self.doc_text.get("1.0", "end-1c")
        self.full_text = current_text
        self._recompute_text_stats(current_text)
        new_dirty = self._compute_content_hash(current_text) != self._saved_content_hash
        if new_dirty != self.is_dirty:
            self.is_dirty = new_dirty
            self._update_window_title()
            self._update_save_button_ui()
        if hasattr(self, "_update_header_and_status"):
            self._update_header_and_status()
        if hasattr(self, "_on_md_visual_content_changed"):
            self._on_md_visual_content_changed()
        if hasattr(self, "_md_toc_debouncer"):
            self._md_toc_debouncer.schedule("md_toc", 260, self._refresh_raw_toc_live)

    def _refresh_raw_toc_live(self):
        """Düzenleme modundayken İçindekiler başlık listesini canlı metinden günceller."""
        if not getattr(self, "read_only", True):
            self._toc_entries = self._extract_raw_toc_entries(self.get_content())
            self._rebuild_toc()

    def _write_text_to_path(self, target_path, content):
        """Markdown metnini mevcut satır sonu biçimini koruyarak geçici dosya üzerinden atomik yazar."""
        out_text = (content or "").replace("\r\n", "\n").replace("\r", "\n")
        if getattr(self, "_line_ending", "\n") != "\n":
            out_text = out_text.replace("\n", self._line_ending)
        dest_dir = os.path.dirname(os.path.abspath(target_path)) or "."
        os.makedirs(dest_dir, exist_ok=True)
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".ib_md_tmp_", suffix=".part", dir=dest_dir)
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

    def check_external_change(self, for_save=False):
        """Diskte dış değişiklik tespit edilirse kullanıcıyı uyarır ve isterse dosyayı yeniden yükler."""
        if self.source_context == "database" or not self.file_path or self._checking_external_change:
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

    def save_document(self):
        """Mevcut içeriği bağlama göre veritabanı geri-çağırımına sunar veya yerel dosyaya atomik kaydeder."""
        if self.is_protected_context:
            return self.save_copy_and_edit()
        if getattr(self, "read_only", False) and not self.is_dirty:
            self._set_status_notice("🔒 Salt-okunur modda değişiklik yok")
            return False

        content = self.get_content()
        if self.source_context == "database":
            if callable(self.on_save_callback):
                try:
                    cb_result = self.on_save_callback(content)
                except Exception as exc:
                    messagebox.showerror("Veritabanı Kayıt Hatası", f"İçerik kaydedilemedi:\n{exc}", parent=self)
                    return False
                if cb_result is False:
                    return False
            self.full_text = content
            self.saved_content = content
            self.was_saved = True
            self._recompute_text_stats(content)
            self._saved_content_hash = self._compute_content_hash(content)
            self.is_dirty = False
            self._refresh_mode_ui()
            self._set_status_notice(
                "✅ İçerik veritabanına kaydedildi" if callable(self.on_save_callback) else "✅ İçerik güncellendi"
            )
            return True

        if not self.file_path:
            return self.save_file_as(dialog_title="Markdown Belgesini Kaydet")

        ext_action = self.check_external_change(for_save=True)
        if ext_action in ("reloaded", "cancelled"):
            return False

        try:
            self._write_text_to_path(self.file_path, content)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

        self.full_text = content
        self.saved_content = content
        self.was_saved = True
        self._recompute_text_stats(content)
        self._saved_content_hash = self._compute_content_hash(content)
        self.is_dirty = False
        self._last_prompted_external_sig = None
        self._capture_disk_stat()
        self._refresh_mode_ui()
        self._set_status_notice(f"✅ Kaydedildi: {os.path.basename(self.file_path)}")
        return True

    def save_file(self):
        """save_document metodunun PyEditorDialog uyumlu takma adıdır."""
        return self.save_document()

    def _suggest_md_filename(self):
        """Farklı Kaydet / Dosyaya Kaydet diyaloğu için varsayılan .md dosya adı önerir."""
        if self.file_path:
            return os.path.basename(self.file_path)
        raw_title = (getattr(self, "document_title", "") or "belge").strip()
        cleaned = re.sub(r'[<>:"/\\|?*]+', "_", raw_title).strip(". ") or "belge"
        return cleaned if cleaned.lower().endswith(".md") else f"{cleaned}.md"

    def export_to_file(self, target_path=None, dialog_title="Markdown Dosyasına Kaydet"):
        """Mevcut Markdown içeriğini (veritabanı bağlamını bozmadan) seçilen .md dosyasına kaydeder."""
        dest_path = target_path
        if not dest_path:
            dest_path = filedialog.asksaveasfilename(
                parent=self,
                title=dialog_title,
                initialfile=self._suggest_md_filename(),
                defaultextension=".md",
                filetypes=[("Markdown Dosyaları", "*.md *.markdown"), ("Metin Dosyaları", "*.txt"), ("Tüm Dosyalar", "*.*")],
            )
        if not dest_path:
            return False

        content = self.get_content()
        try:
            self._write_text_to_path(dest_path, content)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

        self.last_exported_path = os.path.normpath(dest_path)
        self._set_status_notice(f"💾 Dosyaya kaydedildi: {os.path.basename(dest_path)}")
        return True

    def save_file_as(self, dialog_title="Farklı Kaydet"):
        """İçeriği yeni bir .md dosyasına kaydeder; veritabanı modundaysa dışa aktarır, dosya modundaysa yeni yola geçer."""
        if self.source_context == "database" and not self.file_path:
            return self.export_to_file(dialog_title=dialog_title)

        new_path = filedialog.asksaveasfilename(
            parent=self,
            title=dialog_title,
            initialfile=self._suggest_md_filename(),
            defaultextension=".md",
            filetypes=[("Markdown Dosyaları", "*.md *.markdown"), ("Metin Dosyaları", "*.txt"), ("Tüm Dosyalar", "*.*")],
        )
        if not new_path:
            return False

        content = self.get_content()
        try:
            self._write_text_to_path(new_path, content)
        except OSError as exc:
            messagebox.showerror("Kaydetme Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

        self.file_path = os.path.normpath(new_path)
        self.base_dir = os.path.dirname(self.file_path)
        self.document_title = ""
        self.full_text = content
        self.saved_content = content
        self.was_saved = True
        self._recompute_text_stats(content)
        self._saved_content_hash = self._compute_content_hash(content)
        self.is_dirty = False
        self._last_prompted_external_sig = None
        self.source_context = "local"
        self.is_protected_context = False
        self.diff_line_tags = {}
        self.item_data = dict(self.item_data, name=os.path.basename(self.file_path))
        self._capture_disk_stat()
        self._refresh_mode_ui()
        self._set_status_notice(f"✅ Farklı kaydedildi: {os.path.basename(self.file_path)}")
        return True

    def save_copy_and_edit(self):
        """Korumalı MTP veya yedek sürümü Markdown dosyasını yerel diske kaydedip düzenleme modunda açar."""
        ctx_desc = "MTP geçici önizleme dosyası" if self.source_context == "mtp_temp" else "yedek sürümü dosyası"
        if not self.save_file_as(dialog_title=f"Farklı Kaydet ve Düzenle ({ctx_desc})"):
            return False
        self.set_read_only(False)
        self.doc_text.focus_set()
        return True

    def reload_from_disk(self, force=False):
        """Yerel Markdown dosyasını diskten yeniden okur; kaydedilmemiş değişiklik varsa onay ister."""
        if not self.file_path or self.source_context == "database":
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
        self._load_initial_content(initial_content=None)
        self.render_document()
        self._refresh_mode_ui()
        return True

    def undo_edit(self, _event=None):
        """Düzenleme modunda son metin değişikliğini geri alır (Ctrl+Z)."""
        if self.read_only:
            return "break"
        try:
            self.doc_text.edit_undo()
        except tk.TclError:
            pass
        return "break"

    def redo_edit(self, _event=None):
        """Düzenleme modunda geri alınan değişikliği yineler (Ctrl+Y / Ctrl+Shift+Z)."""
        if self.read_only:
            return "break"
        try:
            self.doc_text.edit_redo()
        except tk.TclError:
            pass
        return "break"

    def cut_selected_text(self, _event=None):
        """Düzenleme modunda seçili metni panoya keser (Ctrl+X)."""
        if self.read_only:
            return "break"
        try:
            selected = self.doc_text.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
        if selected:
            self.clipboard_clear()
            self.clipboard_append(selected)
            self.doc_text.edit_separator()
            self.doc_text.delete("sel.first", "sel.last")
            self.doc_text.edit_separator()
        return "break"

    def paste_from_clipboard(self, _event=None):
        """Düzenleme modunda panodaki metni imleç konumuna veya seçimin üzerine yapıştırır (Ctrl+V)."""
        if self.read_only:
            return "break"
        try:
            clip_text = self.clipboard_get()
        except tk.TclError:
            return "break"
        if clip_text:
            self.doc_text.edit_separator()
            try:
                self.doc_text.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            self.doc_text.insert("insert", clip_text)
            self.doc_text.edit_separator()
        return "break"

    def select_all_text(self, _event=None):
        """Belge alanındaki tüm metni seçer (Ctrl+A)."""
        self.doc_text.tag_add("sel", "1.0", "end-1c")
        self.doc_text.mark_set("insert", "end-1c")
        self.doc_text.see("insert")
        return "break"

    def md_wrap_selection(self, prefix, suffix="", placeholder="metin"):
        """Düzenleme modunda seçili metni Markdown işaretleriyle akıllıca sarar; zaten sarılıysa işaretleri kaldırır (toggle)."""
        if self.read_only:
            return "break"
        self.doc_text.edit_separator()
        try:
            start = self.doc_text.index("sel.first")
            end = self.doc_text.index("sel.last")
            selected = self.doc_text.get(start, end)
            p_len, s_len = len(prefix), len(suffix)

            # 1) Seçimin kendi içinde önek/sonek varsa kaldır
            if (
                p_len > 0
                and selected.startswith(prefix)
                and (not s_len or selected.endswith(suffix))
                and len(selected) >= p_len + s_len
                and not (prefix == "*" and suffix == "*" and selected.startswith("**") and selected.endswith("**") and not (selected.startswith("***") and selected.endswith("***")))
            ):
                inner = selected[p_len:(len(selected) - s_len if s_len else len(selected))]
                self.doc_text.delete(start, end)
                self.doc_text.insert(start, inner)
                self.doc_text.tag_add("sel", start, f"{start}+{len(inner)}c")
                self.doc_text.edit_separator()
                self._on_text_modified()
                self.doc_text.focus_set()
                return "break"

            # 2) Seçimin hemen öncesinde ve sonrasında aynı işaretler varsa onları kaldır
            before_idx = self.doc_text.index(f"{start}-{p_len}c") if p_len else start
            after_idx = self.doc_text.index(f"{end}+{s_len}c") if s_len else end
            before_txt = self.doc_text.get(before_idx, start) if p_len else ""
            after_txt = self.doc_text.get(end, after_idx) if s_len else ""
            can_unwrap_outer = (before_txt == prefix) and (after_txt == suffix) and bool(p_len or s_len)
            if can_unwrap_outer and prefix == "*" and suffix == "*":
                line_start_txt = self.doc_text.get(f"{start} linestart", start)
                line_end_txt = self.doc_text.get(end, f"{end} lineend")
                l_stars = len(line_start_txt) - len(line_start_txt.rstrip("*"))
                r_stars = len(line_end_txt) - len(line_end_txt.lstrip("*"))
                if (l_stars % 2 == 0) or (r_stars % 2 == 0):
                    can_unwrap_outer = False

            if can_unwrap_outer:
                if s_len:
                    self.doc_text.delete(end, after_idx)
                if p_len:
                    self.doc_text.delete(before_idx, start)
                self.doc_text.tag_add("sel", before_idx, f"{before_idx}+{len(selected)}c")
                self.doc_text.edit_separator()
                self._on_text_modified()
                self.doc_text.focus_set()
                return "break"

            # 3) Sarılı değilse işaretlerle sar ve iç metni seçili tut
            self.doc_text.delete(start, end)
            self.doc_text.insert(start, f"{prefix}{selected}{suffix}")
            self.doc_text.tag_add("sel", f"{start}+{p_len}c", f"{start}+{p_len + len(selected)}c")
        except tk.TclError:
            ins = self.doc_text.index("insert")
            self.doc_text.insert(ins, f"{prefix}{placeholder}{suffix}")
            self.doc_text.tag_add("sel", f"{ins}+{len(prefix)}c", f"{ins}+{len(prefix) + len(placeholder)}c")
        self.doc_text.edit_separator()
        self._on_text_modified()
        self.doc_text.focus_set()
        return "break"

    def md_prefix_lines(self, prefix):
        """Düzenleme modunda seçili satırların (veya aktif satırın) başına Markdown öneki ekler."""
        if self.read_only:
            return "break"
        self.doc_text.edit_separator()
        try:
            start_line = int(self.doc_text.index("sel.first").split(".")[0])
            end_line = int(self.doc_text.index("sel.last").split(".")[0])
        except tk.TclError:
            start_line = end_line = int(self.doc_text.index("insert").split(".")[0])
        for ln in range(start_line, end_line + 1):
            self.doc_text.insert(f"{ln}.0", prefix)
        self.doc_text.edit_separator()
        self.doc_text.focus_set()
        return "break"

    def md_insert_code_block(self):
        """Düzenleme modunda çok satırlı kod bloğu şablonu ekler."""
        return self.md_wrap_selection("```python\n", "\n```", "# kod")

    def md_insert_link(self):
        """Düzenleme modunda Markdown bağlantı şablonu ekler."""
        return self.md_wrap_selection("[", "](https://)", "bağlantı metni")

    def md_insert_table(self):
        """Düzenleme modunda örnek Markdown tablo şablonu ekler."""
        if self.read_only:
            return "break"
        table_tpl = "\n| Sütun 1 | Sütun 2 |\n| --- | --- |\n| Değer 1 | Değer 2 |\n"
        self.doc_text.edit_separator()
        self.doc_text.insert("insert", table_tpl)
        self.doc_text.edit_separator()
        self.doc_text.focus_set()
        return "break"

    def md_insert_hr(self):
        """Düzenleme modunda yatay ayırıcı çizgi (---) ekler."""
        if self.read_only:
            return "break"
        self.doc_text.edit_separator()
        self.doc_text.insert("insert", "\n---\n")
        self.doc_text.edit_separator()
        self.doc_text.focus_set()
        return "break"

    def _on_close(self):
        """Pencere kapatılırken kaydedilmemiş değişiklik varsa Kaydet / Kaydetme / İptal onayı ister."""
        if self.is_dirty:
            disp_name = self._get_document_display_name()
            ans = messagebox.askyesnocancel(
                "Kaydedilmemiş Değişiklikler",
                f"'{disp_name}' belgesinde kaydedilmemiş değişiklikler var.\n\n"
                "Kapatmadan önce kaydetmek ister misiniz?",
                icon="warning",
                parent=self,
            )
            if ans is None:
                return
            if ans is True and not self.save_document():
                return
        self.destroy()
