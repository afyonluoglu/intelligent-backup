import os
import re
import shutil
import stat
import tempfile
import time
import zipfile
from threading import Thread
from tkinter import filedialog, messagebox
import customtkinter as ctk
import pythoncom
import win32com.client
from ib_ui.explorer.ib_file_clipboard_ops import MobileExplorerClipboardOpsMixin
from ib_ui.explorer.ib_file_compress_ops import MobileExplorerCompressOpsMixin
from ib_ui.explorer.ib_file_dragdrop_ops import MobileExplorerDragDropMixin
from ib_ui.explorer.ib_file_delete_dialog import confirm_delete_files_dialog
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService, com_shell
from ib_core.ib_safety_utils import is_reparse_or_symlink, is_windows_reserved_name, send_to_recycle_bin, validate_windows_path_length

_logger = get_logger("ib_file_operations")


class MobileExplorerFileOpsMixin(
    MobileExplorerCompressOpsMixin,
    MobileExplorerClipboardOpsMixin,
    MobileExplorerDragDropMixin,
):
    """Sağ tablodaki dosya ve klasörler için Yeniden Adlandır, Sil, Kopyala, Taşı ve Sıkıştır işlemlerini yöneten Mixin sınıfı."""

    def _get_current_local_dir(self):
        """Aktif klasör yerel veya USB disk üzerindeyse normalize edilmiş dizin yolunu, MTP ise None döndürür."""
        base_path = getattr(getattr(getattr(self, "current_folder_object", None), "Self", None), "Path", "")
        if base_path and not str(base_path).startswith("::") and os.path.isdir(base_path):
            return os.path.normpath(base_path)
        return None

    @staticmethod
    def _resolve_local_item_path(item, local_dir=None):
        """Sağ tablo öğesinin (normal veya Feed to Listbox sanal sekme) tam yerel yolunu döndürür."""
        if item and item.get("full_path"):
            return os.path.normpath(str(item["full_path"]))
        if local_dir and item and item.get("name"):
            return os.path.join(local_dir, item["name"])
        return None

    @staticmethod
    def _validate_entry_name(name):
        """Windows dosya/klasör adı kurallarına göre girilen ismi doğrular."""
        cleaned = str(name or "").strip()
        if not cleaned:
            return False, "İsim boş bırakılamaz."
        if cleaned in (".", ".."):
            return False, "Geçersiz dosya veya klasör adı."
        if re.search(r'[<>:"/\\|?*]', cleaned) or any(ord(ch) < 32 for ch in cleaned):
            return False, 'İsim şu karakterleri içeremez: < > : " / \\ | ? *'
        if cleaned.endswith("."):
            return False, "Dosya veya klasör adı nokta (.) ile bitemez."
        if is_windows_reserved_name(cleaned):
            return False, "Windows tarafından ayrılmış sistem adı kullanılamaz (CON, PRN, AUX, NUL, COM1-9, LPT1-9)."
        return True, cleaned

    def _ask_text_input(self, title, prompt, initial_value="", select_stem=False):
        """Koyu temalı tek satır metin giriş penceresi açar ve girilen metni veya iptalde None döndürür."""
        dlg = ctk.CTkToplevel(self)
        dlg.title(title)
        dlg.resizable(False, False)
        dlg.transient(self)

        w, h = 440, 175
        try:
            self.update_idletasks()
            x = self.winfo_rootx() + max((self.winfo_width() - w) // 2, 0)
            y = self.winfo_rooty() + max((self.winfo_height() - h) // 2, 0)
            dlg.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            dlg.geometry(f"{w}x{h}")

        result = {"value": None}

        ctk.CTkLabel(
            dlg,
            text=prompt,
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w"
        ).pack(fill="x", padx=18, pady=(16, 6))

        entry = ctk.CTkEntry(dlg, height=34, font=ctk.CTkFont(size=13))
        entry.pack(fill="x", padx=18, pady=4)
        if initial_value:
            entry.insert(0, initial_value)

        def on_ok(_event=None):
            result["value"] = entry.get()
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        def on_cancel(_event=None):
            result["value"] = None
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=18, pady=(14, 12))
        ctk.CTkButton(btn_row, text="Tamam", width=110, fg_color="#1f538d", command=on_ok).pack(side="right", padx=(6, 0))
        ctk.CTkButton(btn_row, text="İptal", width=95, fg_color="#455a64", command=on_cancel).pack(side="right")

        entry.bind("<Return>", on_ok)
        dlg.bind("<Escape>", on_cancel)
        dlg.protocol("WM_DELETE_WINDOW", on_cancel)

        def _focus_entry():
            entry.focus_set()
            if initial_value:
                if select_stem and "." in initial_value and not initial_value.startswith("."):
                    end_idx = initial_value.rfind(".")
                    entry.select_range(0, end_idx)
                    entry.icursor(end_idx)
                else:
                    entry.select_range(0, "end")
                    entry.icursor("end")

        dlg.grab_set()
        dlg.after(60, _focus_entry)
        self.wait_window(dlg)
        return result["value"]

    def _select_right_item_by_name(self, target_name):
        """Sağ tabloda verilen ada sahip gerçek öğeyi (gerekirse büyük/küçük harf duyarsız) seçili ve görünür hale getirir."""
        if not target_name or not hasattr(self, "file_list"):
            return
        target_low = str(target_name).lower()
        fallback_row_id = None
        matched_row_id = None
        for row_id in self.file_list.get_children():
            info = self.current_items_data.get(row_id, {})
            if info.get("is_parent_nav"):
                continue
            row_name = str(info.get("name") or "")
            if row_name == target_name:
                matched_row_id = row_id
                break
            if fallback_row_id is None and row_name.lower() == target_low:
                fallback_row_id = row_id
        chosen = matched_row_id or fallback_row_id
        if chosen:
            self.file_list.selection_set(chosen)
            self.file_list.focus(chosen)
            self.file_list.see(chosen)
            self.update_selected_count_label()

    def _update_tree_renamed_folder(self, old_name, new_name):
        """Sol klasör ağacında yeniden adlandırılan alt klasör düğümünün görünen adını günceller."""
        if not hasattr(self, "folder_tree"):
            return
        tree_sel = self.folder_tree.selection()
        if not tree_sel:
            return
        parent_id = tree_sel[0]
        cur_parts = list(getattr(self, "current_folder_parts", None) or [])
        if cur_parts and hasattr(self, "get_folder_path_from_tree"):
            if self.get_folder_path_from_tree(parent_id) != cur_parts:
                return
        for child_id in self.folder_tree.get_children(parent_id):
            vals = self.folder_tree.item(child_id).get("values")
            child_name = str(vals[0]) if vals else self.folder_tree.item(child_id).get("text", "").strip()
            if child_name == old_name:
                self.folder_tree.item(child_id, text=f" {new_name}", values=(new_name,))
                break

    def _remove_tree_deleted_folders(self, deleted_names):
        """Silinen klasörleri sol klasör ağacında aktif düğümün çocuklarından kaldırır."""
        if not deleted_names or not hasattr(self, "folder_tree"):
            return
        tree_sel = self.folder_tree.selection()
        if not tree_sel:
            return
        parent_id = tree_sel[0]
        cur_parts = list(getattr(self, "current_folder_parts", None) or [])
        if cur_parts and hasattr(self, "get_folder_path_from_tree"):
            if self.get_folder_path_from_tree(parent_id) != cur_parts:
                return
        del_set = {str(n).lower() for n in deleted_names if n}
        for child_id in list(self.folder_tree.get_children(parent_id)):
            vals = self.folder_tree.item(child_id).get("values")
            child_name = str(vals[0]) if vals else self.folder_tree.item(child_id).get("text", "").strip()
            if child_name.lower() in del_set:
                self.folder_tree.delete(child_id)

    def _refresh_after_file_op(self, focus_item_name=None, renamed_folder_pair=None, deleted_folder_names=None):
        """Dosya işlemi sonrası sol ağacı, sağ tabloyu ve analiz durumunu günceller."""
        if renamed_folder_pair:
            self._update_tree_renamed_folder(renamed_folder_pair[0], renamed_folder_pair[1])
        if deleted_folder_names:
            self._remove_tree_deleted_folders(deleted_folder_names)
        self.refresh_current_folder()
        self.invalidate_analysis()
        if focus_item_name:
            self._select_right_item_by_name(focus_item_name)

    def rename_selected_item(self):
        """Sağ tabloda seçili tek dosya veya klasörü kullanıcıdan alınan yeni adla yeniden adlandırır."""
        selected = self.get_selected_right_panel_items()
        if len(selected) != 1:
            return

        item = selected[0]
        old_name = item.get("name", "")
        is_folder = bool(item.get("is_folder"))

        entered = self._ask_text_input(
            "✏️ Yeniden Adlandır",
            "Yeni klasör adı:" if is_folder else "Yeni dosya adı:",
            initial_value=old_name,
            select_stem=(not is_folder)
        )
        if entered is None:
            return

        ok, new_name_or_err = self._validate_entry_name(entered)
        if not ok:
            messagebox.showwarning("Geçersiz İsim", new_name_or_err, parent=self)
            return

        new_name = new_name_or_err
        if new_name == old_name:
            return

        local_dir = self._get_current_local_dir()
        item_full = self._resolve_local_item_path(item, local_dir)
        if item_full and (local_dir or item.get("full_path")):
            old_path = item_full
            item_parent = os.path.dirname(old_path)
            new_path = os.path.join(item_parent, new_name)
            path_ok, path_err = validate_windows_path_length(new_path)
            if not path_ok:
                messagebox.showwarning("Yol Çok Uzun", path_err, parent=self)
                return
            if not os.path.exists(old_path):
                messagebox.showerror("Bulunamadı", f"'{old_name}' artık mevcut değil.", parent=self)
                if item.get("full_path"):
                    from ib_ui.search.ib_src_feed_bridge import refresh_search_feed_tab
                    refresh_search_feed_tab(self, removed_paths=[old_path])
                else:
                    self.refresh_current_folder()
                return
            if new_name.lower() != old_name.lower() and os.path.exists(new_path):
                messagebox.showwarning("Ad Çakışması", f"'{new_name}' adında bir öğe zaten mevcut.", parent=self)
                return
            try:
                os.rename(old_path, new_path)
                _logger.info("AUDIT RENAME (LOCAL): '%s' -> '%s'", old_path, new_path)
            except OSError as exc:
                _logger.warning("AUDIT RENAME FAILED (LOCAL): '%s' -> '%s': %s", old_path, new_path, exc)
                messagebox.showerror("Yeniden Adlandırma Hatası", f"'{old_name}' yeniden adlandırılamadı:\n{exc}", parent=self)
                return

            if item.get("full_path"):
                from ib_ui.search.ib_src_feed_bridge import refresh_search_feed_tab
                refresh_search_feed_tab(self, renamed_map={old_path: new_path})
            else:
                self._refresh_after_file_op(
                    focus_item_name=new_name,
                    renamed_folder_pair=(old_name, new_name) if is_folder else None
                )
            self.set_status_text(f"✏️ Yeniden adlandırıldı: {old_name} → {new_name}")
            return

        folder_obj = getattr(self, "current_folder_object", None)
        if not folder_obj:
            messagebox.showerror("Hata", "Aktif klasör nesnesine erişilemedi.", parent=self)
            return

        try:
            target_com = None
            for com_it in folder_obj.Items():
                if new_name.lower() != old_name.lower() and str(com_it.Name).lower() == new_name.lower():
                    messagebox.showwarning("Ad Çakışması", f"'{new_name}' adında bir öğe zaten mevcut.", parent=self)
                    return
                if MTPService.get_item_real_name(com_it) == old_name and MTPService.is_real_folder(com_it) == is_folder:
                    target_com = com_it
            if not target_com:
                messagebox.showerror("Bulunamadı", f"'{old_name}' cihaz üzerinde bulunamadı.", parent=self)
                self.refresh_current_folder()
                return
            target_com.Name = new_name
            self._refresh_after_file_op(
                focus_item_name=new_name,
                renamed_folder_pair=(old_name, new_name) if is_folder else None
            )
            self.set_status_text(f"✏️ Yeniden adlandırıldı: {old_name} → {new_name}")
        except Exception as exc:
            messagebox.showerror("Yeniden Adlandırma Hatası", f"MTP öğesi yeniden adlandırılamadı:\n{exc}", parent=self)

    def _confirm_delete_files_dialog(self, selected, is_local=True):
        """Silinecek dosya(lar) için dikkat çekici onay penceresini alt modül üzerinden açar."""
        local_dir = self._get_current_local_dir() if is_local else None
        return confirm_delete_files_dialog(
            self,
            selected,
            is_local=is_local,
            local_dir=local_dir,
            resolve_path_fn=self._resolve_local_item_path,
        )

    def on_file_list_delete_key(self, _event=None):
        """Sağ tabloda Delete tuşuna basıldığında seçili dosya(lar) için onaylı silme akışını başlatır."""
        self.delete_selected_files()
        return "break"

    def delete_selected_files(self):
        """Sağ tabloda seçili dosya ve klasörleri dikkat çekici kullanıcı onayı aldıktan sonra siler."""
        selected = [it for it in (self.get_selected_right_panel_items() or []) if not it.get("is_parent_nav")]
        if not selected:
            return

        local_dir = self._get_current_local_dir()
        has_feed_items = any(bool(it.get("full_path")) for it in selected)
        is_local = bool(local_dir or has_feed_items)

        if not self._confirm_delete_files_dialog(selected, is_local=is_local):
            return

        if is_local:
            deleted_count = 0
            deleted_paths = []
            deleted_folders = []
            deleted_files = 0
            errors = []
            for it in selected:
                item_path = self._resolve_local_item_path(it, local_dir)
                try:
                    if item_path and os.path.dirname(item_path) == item_path:
                        errors.append(f"{it['name']}: Kök sürücü silinemez")
                    elif item_path and os.path.isdir(item_path):
                        if not send_to_recycle_bin(item_path):
                            if is_reparse_or_symlink(item_path):
                                os.rmdir(item_path)
                            else:
                                shutil.rmtree(item_path)
                        _logger.info("AUDIT DELETE DIR (LOCAL): '%s'", item_path)
                        deleted_count += 1
                        deleted_paths.append(item_path)
                        deleted_folders.append(it["name"])
                    elif item_path and (os.path.isfile(item_path) or os.path.islink(item_path)):
                        if not send_to_recycle_bin(item_path):
                            os.remove(item_path)
                        _logger.info("AUDIT DELETE (LOCAL): '%s'", item_path)
                        deleted_count += 1
                        deleted_files += 1
                        deleted_paths.append(item_path)
                    else:
                        errors.append(f"{it['name']}: Öğe bulunamadı")
                except OSError as exc:
                    errors.append(f"{it['name']}: {exc}")

            if has_feed_items:
                from ib_ui.search.ib_src_feed_bridge import refresh_search_feed_tab
                refresh_search_feed_tab(self, removed_paths=deleted_paths)
            else:
                self._refresh_after_file_op(deleted_folder_names=deleted_folders or None)
            if deleted_folders and deleted_files == 0:
                self.set_status_text(f"🗑️ {len(deleted_folders)} klasör silindi")
            elif deleted_folders:
                self.set_status_text(f"🗑️ {deleted_count} öğe silindi")
            else:
                self.set_status_text(f"🗑️ {deleted_count} dosya silindi")
            if errors:
                messagebox.showerror("Silme Hatası", "\n".join(errors[:10]), parent=self)
            return

        folder_obj = getattr(self, "current_folder_object", None)
        if not folder_obj:
            messagebox.showerror("Hata", "Aktif klasör nesnesine erişilemedi.", parent=self)
            return

        if getattr(self, "_active_bg_ops", 0) > 0:
            messagebox.showwarning("İşlem Devam Ediyor", "Devam eden başka bir dosya işlemi var.", parent=self)
            return

        targets_to_del = {(it["name"], bool(it.get("is_folder"))) for it in selected}
        device_snapshot = dict(self.current_device) if getattr(self, "current_device", None) else None
        parts_snapshot = list(getattr(self, "current_folder_parts", []) or [])
        self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
        self.set_status_text(f"🗑️ Siliniyor (MTP): {len(targets_to_del)} öğe...")

        def _mtp_del_worker():
            deleted_count = 0
            deleted_folders = []
            errors = []
            try:
                with com_shell() as shell:
                    f_obj = MTPService.resolve_folder_object(shell, device_snapshot, parts_snapshot)
                    if not f_obj:
                        raise RuntimeError("MTP klasörüne erişilemedi.")
                    for com_it in list(f_obj.Items()):
                        item_name = MTPService.get_item_real_name(com_it)
                        item_is_dir = bool(MTPService.is_real_folder(com_it))
                        if (item_name, item_is_dir) in targets_to_del:
                            try:
                                com_it.InvokeVerb("delete")
                                deleted_count += 1
                                if item_is_dir:
                                    deleted_folders.append(item_name)
                            except Exception as exc:
                                errors.append(f"{com_it.Name}: {exc}")
            except Exception as exc:
                errors.append(str(exc))

            def _done():
                self._active_bg_ops = max(0, getattr(self, "_active_bg_ops", 0) - 1)
                self._refresh_after_file_op(deleted_folder_names=deleted_folders or None)
                if deleted_count:
                    self.set_status_text(
                        f"🗑️ {len(deleted_folders)} klasör silindi"
                        if deleted_folders and len(deleted_folders) == deleted_count
                        else f"🗑️ {deleted_count} öğe silindi"
                    )
                else:
                    self.set_status_text("⚠️ Öğe silinemedi")
                if errors:
                    messagebox.showerror("Silme Hatası", "\n".join(errors[:10]), parent=self)

            self.after(250, _done)

        Thread(target=_mtp_del_worker, daemon=True).start()

    def _ask_target_directory(self, title):
        """Kopyala ve Taşı işlemleri için ön değeri aktif klasör olan klasör seçim penceresini açar."""
        local_dir = self._get_current_local_dir()
        if local_dir and os.path.isdir(local_dir):
            initial_dir = local_dir
        else:
            last_target = self.db.get_setting("last_target_dir", "") if hasattr(self, "db") else ""
            initial_dir = last_target if last_target and os.path.isdir(last_target) else os.path.expanduser("~")

        chosen = filedialog.askdirectory(title=title, initialdir=initial_dir, parent=self)
        return os.path.normpath(chosen) if chosen else None

    @staticmethod
    def _build_unique_copy_path(dest_dir, file_name):
        """Aynı klasöre kopyalamada çakışmayan 'dosya - Kopya.ext' hedef yolu üretir."""
        stem, ext = os.path.splitext(file_name)
        candidate = os.path.join(dest_dir, f"{stem} - Kopya{ext}")
        idx = 2
        while os.path.exists(candidate):
            candidate = os.path.join(dest_dir, f"{stem} - Kopya ({idx}){ext}")
            idx += 1
        return candidate

    def copy_selected_files(self):
        """Sağ tabloda seçili dosyaları kullanıcının seçtiği hedef klasöre kopyalar."""
        self._transfer_selected_files(is_move=False)

    def move_selected_files(self):
        """Sağ tabloda seçili dosyaları kullanıcının seçtiği hedef klasöre taşır."""
        self._transfer_selected_files(is_move=True)

    def _transfer_selected_files(self, is_move):
        """Seçili dosyalar için hedef klasörü sorar ve arka planda kopyalama veya taşıma işlemini yürütür."""
        if getattr(self, "_active_bg_ops", 0) > 0:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Devam eden bir dosya aktarımı veya sıkıştırma işlemi var.\nLütfen mevcut işlemin tamamlanmasını bekleyin.",
                parent=self,
            )
            return
        selected = self.get_selected_right_panel_items()
        if not selected or any(it.get("is_folder") for it in selected):
            return

        dlg_title = "Dosyaların Taşınacağı Klasörü Seçin" if is_move else "Dosyaların Kopyalanacağı Klasörü Seçin"
        dest_dir = self._ask_target_directory(dlg_title)
        if not dest_dir:
            return

        local_dir = self._get_current_local_dir()
        has_feed_items = any(bool(it.get("full_path")) for it in selected)
        if local_dir or has_feed_items:
            plan = []
            any_same_dir = False
            for it in selected:
                fname = it["name"]
                src_path = self._resolve_local_item_path(it, local_dir)
                if not src_path or not os.path.isfile(src_path):
                    continue
                src_parent = os.path.dirname(src_path)
                same_item_dir = (os.path.normcase(src_parent) == os.path.normcase(dest_dir))
                if is_move and same_item_dir:
                    continue
                if same_item_dir:
                    any_same_dir = True
                if not is_move and same_item_dir:
                    dst_path = self._build_unique_copy_path(dest_dir, fname)
                else:
                    dst_path = os.path.join(dest_dir, fname)
                    if os.path.exists(dst_path):
                        overwrite = messagebox.askyesno(
                            "Dosya Mevcut",
                            f"Hedefte '{fname}' dosyası zaten mevcut.\n\nÜzerine yazılsın mı?",
                            parent=self
                        )
                        if not overwrite:
                            continue
                plan.append((src_path, dst_path, fname))

            if not plan:
                if is_move:
                    messagebox.showinfo("Bilgi", "Hedef klasör kaynak klasör ile aynı. Taşıma işlemi yapılmadı.", parent=self)
                return

            action_label = "Taşınıyor" if is_move else "Kopyalanıyor"
            self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
            self.set_status_text(f"⏳ {action_label}: {len(plan)} dosya...")

            def _local_worker():
                ok_count = 0
                errors = []
                moved_src = []
                for src_p, dst_p, fname in plan:
                    try:
                        if is_move:
                            shutil.move(src_p, dst_p)
                            moved_src.append(src_p)
                        else:
                            shutil.copy2(src_p, dst_p)
                        ok_count += 1
                    except Exception as exc:
                        errors.append(f"{fname}: {exc}")
                self.after(0, lambda: self._on_transfer_finished(is_move, dest_dir, ok_count, errors, any_same_dir or is_move, moved_src if has_feed_items else None))

            Thread(target=_local_worker, daemon=True).start()
            return

        device_snapshot = dict(self.current_device) if getattr(self, "current_device", None) else None
        parts_snapshot = list(getattr(self, "current_folder_parts", []) or [])
        file_names = [it["name"] for it in selected]
        action_label = "Taşınıyor" if is_move else "Kopyalanıyor"
        self.set_status_text(f"⏳ {action_label}: {len(file_names)} dosya...")

        conflicts = [fn for fn in file_names if os.path.exists(os.path.join(dest_dir, fn))]
        overwrite_mtp = True
        if conflicts:
            overwrite_mtp = bool(messagebox.askyesno(
                "Hedef Dosya Çakışması",
                f"Hedef klasörde aynı ada sahip {len(conflicts)} dosya zaten mevcut.\n"
                "Mevcut dosyaların üzerine yazılsın mı?\n(Hayır derseniz çakışan dosyalar atlanır.)",
                icon="warning",
                parent=self,
            ))

        self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1

        def _mtp_worker():
            ok_count = 0
            errors = []
            try:
                with com_shell() as shell:
                    folder_obj = MTPService.resolve_folder_object(shell, device_snapshot, parts_snapshot)
                    dest_ns = shell.Namespace(dest_dir)
                    if not folder_obj or not dest_ns:
                        raise RuntimeError("Kaynak veya hedef klasör açılamadı.")

                    item_map = {
                        MTPService.get_item_real_name(com_it): com_it
                        for com_it in folder_obj.Items()
                        if not MTPService.is_real_folder(com_it)
                    }
                    for fname in file_names:
                        if not overwrite_mtp and os.path.exists(os.path.join(dest_dir, fname)):
                            continue
                        com_it = item_map.get(fname)
                        if not com_it:
                            errors.append(f"{fname}: Dosya bulunamadı")
                            continue
                        try:
                            if is_move:
                                dest_ns.MoveHere(com_it, 4 | 16)
                            else:
                                dest_ns.CopyHere(com_it, 4 | 16)
                            ok_count += 1
                        except Exception as exc:
                            errors.append(f"{fname}: {exc}")
            except Exception as exc:
                errors.append(str(exc))

            self.after(0, lambda: self._on_transfer_finished(is_move, dest_dir, ok_count, errors, is_move))

        Thread(target=_mtp_worker, daemon=True).start()

    def _on_transfer_finished(self, is_move, dest_dir, ok_count, errors, should_refresh, moved_feed_paths=None):
        """Arka plan kopyalama veya taşıma tamamlandığında arayüzü yeniler ve kullanıcıyı bilgilendirir."""
        self._active_bg_ops = max(0, getattr(self, "_active_bg_ops", 0) - 1)
        if moved_feed_paths is not None:
            from ib_ui.search.ib_src_feed_bridge import refresh_search_feed_tab
            refresh_search_feed_tab(self, removed_paths=moved_feed_paths)
        elif should_refresh:
            self._refresh_after_file_op()
        verb_done = "taşındı" if is_move else "kopyalandı"
        _logger.info("AUDIT %s: %d dosya -> '%s' (hata=%d)", "MOVE" if is_move else "COPY", ok_count, dest_dir, len(errors))
        icon = "✂️" if is_move else "📋"
        self.set_status_text(f"{icon} {ok_count} dosya {verb_done}")
        if errors:
            messagebox.showerror(
                "İşlem Hatası",
                f"{ok_count} dosya {verb_done}, ancak bazı hatalar oluştu:\n\n" + "\n".join(errors[:10]),
                parent=self
            )
        elif ok_count > 0:
            messagebox.showinfo(
                "İşlem Tamamlandı",
                f"{ok_count} dosya başarıyla {verb_done}:\n{dest_dir}",
                parent=self
            )

    @staticmethod
    def _is_reparse_or_symlink(path):
        """Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür."""
        return is_reparse_or_symlink(path)
