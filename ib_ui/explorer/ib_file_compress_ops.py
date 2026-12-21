import os
import shutil
import tempfile
import time
import zipfile
from threading import Thread
from tkinter import messagebox
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService, com_shell

_logger = get_logger("ib_file_compress_ops")


class MobileExplorerCompressOpsMixin:
    """Sağ tablodaki seçili dosya/klasörler için yerel ve MTP ZIP sıkıştırma işlemlerini yöneten Mixin sınıfı."""

    @classmethod
    def _wait_for_staging_stable(cls, stage_dir, expected_count, timeout_sec=60.0, poll_interval=0.15, stable_rounds=2):
        """MTP'den geçici klasöre kopyalanan öğelerin tamamlanıp dosya boyutlarının/kilitlerinin sabitlenmesini bekler."""
        deadline = time.monotonic() + max(0.5, float(timeout_sec))
        prev_sig = None
        same_count = 0

        while time.monotonic() < deadline:
            try:
                top_entries = os.listdir(stage_dir)
            except OSError:
                top_entries = []

            if len(top_entries) >= expected_count and top_entries:
                file_count = 0
                total_bytes = 0
                any_locked = False
                for root, _dirs, files in os.walk(stage_dir, followlinks=False):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        try:
                            st = os.stat(fp)
                            file_count += 1
                            total_bytes += int(st.st_size)
                            with open(fp, "rb"):
                                pass
                        except OSError:
                            any_locked = True
                            break
                    if any_locked:
                        break

                if not any_locked:
                    sig = (len(top_entries), file_count, total_bytes)
                    if sig == prev_sig:
                        same_count += 1
                        if same_count >= stable_rounds:
                            return True
                    else:
                        prev_sig = sig
                        same_count = 0
            time.sleep(poll_interval)
        return False

    @staticmethod
    def _wait_for_mtp_copy_complete(folder_obj, target_name, expected_size, timeout_sec=60.0, poll_interval=0.25):
        """MTP hedef klasörüne gönderilen ZIP dosyasının aktarımının tamamlanmasını boyut kontrolüyle bekler."""
        deadline = time.monotonic() + max(1.0, float(timeout_sec))
        prev_size = -1
        stable_hits = 0

        while time.monotonic() < deadline:
            try:
                for com_it in folder_obj.Items():
                    if str(getattr(com_it, "Name", "") or "").lower() == target_name.lower():
                        cur_size = int(MTPService.extract_item_size_bytes(com_it, folder_obj) or 0)
                        if expected_size > 0 and cur_size >= expected_size:
                            return True
                        if cur_size > 0 and cur_size == prev_size:
                            stable_hits += 1
                            if stable_hits >= 2:
                                return True
                        else:
                            prev_size = cur_size
                            stable_hits = 0
                        break
            except Exception:
                pass
            time.sleep(poll_interval)
        return False

    def compress_selected_items(self):
        """Sağ tabloda birden fazla dosya/klasör seçildiğinde bulundukları klasörde ZIP arşivi oluşturur."""
        if getattr(self, "_active_bg_ops", 0) > 0:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Devam eden bir dosya aktarımı veya sıkıştırma işlemi var.\nLütfen mevcut işlemin tamamlanmasını bekleyin.",
                parent=self,
            )
            return
        selected = self.get_selected_right_panel_items()
        if len(selected) <= 1:
            return

        local_dir = self._get_current_local_dir()
        has_feed_items = any(bool(it.get("full_path")) for it in selected)
        if local_dir:
            default_stem = os.path.basename(local_dir) or "arsiv"
        elif has_feed_items:
            first_fp = str(selected[0].get("full_path") or "")
            local_dir = os.path.dirname(first_fp) if first_fp else os.getcwd()
            default_stem = "arama_sonuclari"
        else:
            parts = getattr(self, "current_folder_parts", []) or []
            default_stem = parts[-1] if parts else "arsiv"

        entered = self._ask_text_input(
            "🗜️ ZIP Olarak Sıkıştır",
            "Oluşturulacak ZIP dosyasının adı:",
            initial_value=f"{default_stem}.zip",
            select_stem=True
        )
        if entered is None:
            return

        raw_name = entered.strip()
        if not raw_name:
            messagebox.showwarning("Geçersiz İsim", "ZIP dosya adı boş bırakılamaz.", parent=self)
            return
        if not raw_name.lower().endswith(".zip"):
            raw_name += ".zip"

        ok, zip_name_or_err = self._validate_entry_name(raw_name)
        if not ok:
            messagebox.showwarning("Geçersiz İsim", zip_name_or_err, parent=self)
            return
        zip_name = zip_name_or_err

        if local_dir:
            zip_path = os.path.join(local_dir, zip_name)
            if os.path.exists(zip_path):
                if not messagebox.askyesno("Dosya Mevcut", f"'{zip_name}' zaten mevcut. Üzerine yazılsın mı?", parent=self):
                    return

            item_specs = [
                (it["name"], bool(it.get("is_folder")), self._resolve_local_item_path(it, local_dir))
                for it in selected
            ]
            self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
            self.set_status_text(f"🗜️ Sıkıştırılıyor: {zip_name}...")

            def _zip_local_worker():
                added_count = 0
                tmp_path = None
                try:
                    fd, tmp_path = tempfile.mkstemp(prefix="ib_zip_", suffix=".zip", dir=local_dir)
                    os.close(fd)
                    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                        for name, is_folder, full_p in item_specs:
                            if not full_p or self._is_reparse_or_symlink(full_p):
                                continue
                            arc_base = os.path.dirname(full_p) if has_feed_items else local_dir
                            if is_folder and os.path.isdir(full_p):
                                for root, dirs, files in os.walk(full_p, followlinks=False):
                                    dirs[:] = [
                                        d for d in dirs
                                        if not self._is_reparse_or_symlink(os.path.join(root, d))
                                    ]
                                    if not dirs and not files:
                                        rel_dir = os.path.relpath(root, arc_base).replace("\\", "/") + "/"
                                        zf.writestr(rel_dir, "")
                                    for fn in files:
                                        fp = os.path.join(root, fn)
                                        if self._is_reparse_or_symlink(fp) or os.path.normcase(fp) == os.path.normcase(zip_path):
                                            continue
                                        zf.write(fp, arcname=os.path.relpath(fp, arc_base))
                                        added_count += 1
                            elif os.path.isfile(full_p):
                                if os.path.normcase(full_p) == os.path.normcase(zip_path):
                                    continue
                                zf.write(full_p, arcname=name)
                                added_count += 1
                    os.replace(tmp_path, zip_path)
                    tmp_path = None
                    self.after(0, lambda: self._on_compress_finished(zip_name, added_count, None))
                except Exception as exc:
                    if tmp_path and os.path.exists(tmp_path):
                        try:
                            os.remove(tmp_path)
                        except OSError:
                            pass
                    self.after(0, lambda err=str(exc): self._on_compress_finished(zip_name, 0, err))

            Thread(target=_zip_local_worker, daemon=True).start()
            return

        device_snapshot = dict(self.current_device) if getattr(self, "current_device", None) else None
        parts_snapshot = list(getattr(self, "current_folder_parts", []) or [])
        item_specs = [(it["name"], bool(it.get("is_folder"))) for it in selected]
        self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
        self.set_status_text(f"🗜️ Sıkıştırılıyor (MTP): {zip_name}...")

        def _zip_mtp_worker():
            stage_dir = tempfile.mkdtemp(prefix="ib_mtp_zip_")
            added_count = 0
            try:
                with com_shell() as shell:
                    folder_obj = MTPService.resolve_folder_object(shell, device_snapshot, parts_snapshot)
                    stage_ns = shell.Namespace(stage_dir)
                    if not folder_obj or not stage_ns:
                        raise RuntimeError("MTP klasörüne erişilemedi.")

                    com_item_map = {
                        (MTPService.get_item_real_name(c), MTPService.is_real_folder(c)): c
                        for c in folder_obj.Items()
                    }
                    for name, is_folder in item_specs:
                        match = com_item_map.get((name, is_folder))
                        if match:
                            stage_ns.CopyHere(match, 4 | 16)

                    if not self._wait_for_staging_stable(stage_dir, len(item_specs)):
                        raise TimeoutError("MTP geçici aktarım doğrulaması zaman aşımına uğradı.")

                    zip_out_dir = tempfile.mkdtemp(prefix="ib_mtp_zip_out_")
                    tmp_zip_path = os.path.join(zip_out_dir, zip_name)
                    try:
                        with zipfile.ZipFile(tmp_zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                            for root, dirs, files in os.walk(stage_dir, followlinks=False):
                                if not dirs and not files and root != stage_dir:
                                    rel_dir = os.path.relpath(root, stage_dir).replace("\\", "/") + "/"
                                    zf.writestr(rel_dir, "")
                                for fn in files:
                                    fp = os.path.join(root, fn)
                                    zf.write(fp, arcname=os.path.relpath(fp, stage_dir))
                                    added_count += 1
                        expected_zip_size = os.path.getsize(tmp_zip_path) if os.path.isfile(tmp_zip_path) else 0
                        folder_obj.CopyHere(tmp_zip_path, 4 | 16)
                        if not self._wait_for_mtp_copy_complete(folder_obj, zip_name, expected_zip_size):
                            raise TimeoutError(f"ZIP arşivi MTP cihazına aktarım doğrulaması zaman aşımına uğradı: {zip_name}")
                    finally:
                        shutil.rmtree(zip_out_dir, ignore_errors=True)

                self.after(0, lambda: self._on_compress_finished(zip_name, added_count, None))
            except Exception as exc:
                self.after(0, lambda err=str(exc): self._on_compress_finished(zip_name, 0, err))
            finally:
                shutil.rmtree(stage_dir, ignore_errors=True)

        Thread(target=_zip_mtp_worker, daemon=True).start()

    def _on_compress_finished(self, zip_name, added_count, error_msg):
        """ZIP sıkıştırma tamamlandığında sağ tabloyu yeniler ve sonucu kullanıcıya bildirir."""
        self._active_bg_ops = max(0, getattr(self, "_active_bg_ops", 0) - 1)
        if error_msg:
            _logger.warning("AUDIT COMPRESS FAILED: '%s' -> %s", zip_name, error_msg)
            self.set_status_text("❌ Sıkıştırma hatası")
            messagebox.showerror("Sıkıştırma Hatası", f"ZIP arşivi oluşturulamadı:\n{error_msg}", parent=self)
            return
        _logger.info("AUDIT COMPRESS: '%s' (%d dosya)", zip_name, added_count)
        from ib_ui.search.ib_src_feed_bridge import is_active_search_feed_tab
        if not is_active_search_feed_tab(self):
            self._refresh_after_file_op(focus_item_name=zip_name)
        self.set_status_text(f"🗜️ Sıkıştırıldı: {zip_name} ({added_count} dosya)")
        messagebox.showinfo(
            "Sıkıştırma Tamamlandı",
            f"Seçilen öğeler başarıyla sıkıştırıldı:\n{zip_name}\n\nEklenen dosya sayısı: {added_count}",
            parent=self
        )
