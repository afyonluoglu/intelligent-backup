import os
import re
from threading import Thread
from tkinter import messagebox
from ib_core.ib_format_utils import AUDIO_EXTS, PREVIEW_IMAGE_EXTS, VIDEO_EXTS
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import (
    confirm_open_executable,
    get_session_preview_dir,
    resolve_app_local_file_path,
    resolve_lnk_target,
)


class MobileExplorerNavigationMixin:
    """Klasör gezinme geçmişi, üst klasöre çıkış, breadcrumb/yol gezintisi ve dosya/klasör açma işlemlerini yöneten Mixin sınıfı."""

    def _update_nav_buttons_state(self):
        """Geri, İleri ve Yukarı gezinme butonlarının aktiflik durumunu günceller."""
        if not hasattr(self, "nav_up_btn"):
            return
        cur_parts = getattr(self, "current_folder_parts", None) or []
        tree_sel = self.folder_tree.selection()
        has_parent = len(cur_parts) > 1 or bool(tree_sel and self.folder_tree.parent(tree_sel[0]))
        self.nav_up_btn.configure(state="normal" if has_parent else "disabled")

        hist = getattr(self, "nav_history", [])
        h_idx = getattr(self, "nav_history_idx", -1)
        self.nav_back_btn.configure(state="normal" if h_idx > 0 else "disabled")
        self.nav_forward_btn.configure(state="normal" if 0 <= h_idx < len(hist) - 1 else "disabled")

    def extend_file_list_selection(self, direction):
        """Shift+Yukarı/Aşağı/Home/End tuşlarıyla sağ listede Windows Gezgini benzeri aralık seçimi yapar."""
        if not hasattr(self, "file_list"):
            return "break"
        real_rows = [
            rid for rid in self.file_list.get_children()
            if not self.current_items_data.get(rid, {}).get("is_parent_nav")
        ]
        if not real_rows:
            return "break"

        sel = [rid for rid in self.file_list.selection() if rid in real_rows]
        cur_focus = self.file_list.focus()
        if cur_focus not in real_rows:
            if sel:
                cur_focus = sel[-1] if direction in ("down", "end") else sel[0]
            else:
                target = real_rows[0] if direction in ("down", "home") else real_rows[-1]
                self._file_list_sel_anchor = target
                self.file_list.selection_set((target,))
                self.file_list.focus(target)
                self.file_list.see(target)
                if hasattr(self, "on_file_selection_changed"):
                    self.on_file_selection_changed(None)
                return "break"

        anchor = getattr(self, "_file_list_sel_anchor", None)
        if anchor not in real_rows or (sel and anchor not in sel):
            anchor = cur_focus
        self._file_list_sel_anchor = anchor

        cur_idx = real_rows.index(cur_focus)
        if direction == "up":
            new_idx = max(0, cur_idx - 1)
        elif direction == "down":
            new_idx = min(len(real_rows) - 1, cur_idx + 1)
        elif direction == "home":
            new_idx = 0
        elif direction == "end":
            new_idx = len(real_rows) - 1
        else:
            return "break"

        anchor_idx = real_rows.index(anchor)
        lo, hi = (anchor_idx, new_idx) if anchor_idx <= new_idx else (new_idx, anchor_idx)
        new_sel = real_rows[lo:hi + 1]
        new_focus = real_rows[new_idx]
        self.file_list.selection_set(new_sel)
        self.file_list.focus(new_focus)
        self.file_list.see(new_focus)
        if hasattr(self, "on_file_selection_changed"):
            self.on_file_selection_changed(None)
        return "break"

    def navigate_up_folder(self, keep_focus=False):
        """Soldaki ağaçta ve sağdaki tabloda bir üst klasöre çıkar ve çıkılan klasörü odakta tutar."""
        parts = list(getattr(self, "current_folder_parts", None) or [])
        if parts:
            if len(parts) <= 1:
                return
            self._pending_focus_folder_name = parts[-1]
            self.navigate_to_path_parts(parts[:-1])
        else:
            tree_selected = self.folder_tree.selection()
            if not tree_selected:
                return
            current_id = tree_selected[0]
            parent_id = self.folder_tree.parent(current_id)
            if not parent_id:
                return
            vals = self.folder_tree.item(current_id).get("values") or []
            self._pending_focus_folder_name = (
                str(vals[0]) if vals else self.folder_tree.item(current_id)["text"].strip()
            )
            self.folder_tree.selection_set(parent_id)
            self.folder_tree.focus(parent_id)
            self.folder_tree.see(parent_id)
            self.on_folder_selected(None)

        if keep_focus:
            self.file_list.focus_set()
            self.after(10, self.file_list.focus_set)

    def navigate_to_breadcrumb_depth(self, depth_idx):
        """Breadcrumb yol çubuğunda tıklanan klasör seviyesine doğrudan geçiş yapar."""
        parts = list(getattr(self, "current_folder_parts", []) or [])
        if not (0 <= depth_idx < len(parts)) or depth_idx == len(parts) - 1:
            return
        self.navigate_to_path_parts(parts[:depth_idx + 1])

    def navigate_to_path_parts(self, target_parts):
        """Verilen klasör yolu dizisine sol TreeView üzerinden (gerekirse gizli alt yolu doğrudan açarak) geçiş yapar."""
        direct_folder_obj = getattr(self, "_pending_direct_folder_obj", None)
        self._pending_direct_folder_obj = None
        target_parts = list(target_parts or [])
        if not target_parts:
            return False
        self._suppress_ui_pump = True
        try:
            roots = self.folder_tree.get_children("")
            current_node = None
            root_target = target_parts[0]
            root_target_low = root_target.lower()
            target_drv = MTPService.extract_drive_letter(root_target)
            ci_root = None
            drv_root = None
            for r_id in roots:
                r_vals = self.folder_tree.item(r_id).get("values") or []
                r_name = str(r_vals[0]) if r_vals else self.folder_tree.item(r_id)["text"].strip()
                if r_name == root_target:
                    current_node = r_id
                    break
                if ci_root is None and r_name.lower() == root_target_low:
                    ci_root = r_id
                if drv_root is None and target_drv and MTPService.extract_drive_letter(r_name) == target_drv:
                    drv_root = r_id
            if not current_node:
                current_node = ci_root or drv_root
            if not current_node:
                return False

            partial_match = False
            for part in target_parts[1:]:
                children = self.folder_tree.get_children(current_node)
                if children and len(children) == 1 and self.folder_tree.item(children[0])["text"] == "...":
                    self.on_folder_expanded(None, target_item_id=current_node)
                matched = None
                ci_matched = None
                part_low = part.lower()
                for c_id in self.folder_tree.get_children(current_node):
                    c_vals = self.folder_tree.item(c_id).get("values") or []
                    c_name = str(c_vals[0]) if c_vals else self.folder_tree.item(c_id)["text"].strip()
                    if c_name == part:
                        matched = c_id
                        break
                    if ci_matched is None and c_name.lower() == part_low:
                        ci_matched = c_id
                if not matched:
                    matched = ci_matched
                if not matched:
                    partial_match = True
                    break
                self.folder_tree.item(current_node, open=True)
                current_node = matched

            if partial_match:
                folder_obj = direct_folder_obj or self.get_folder_object(target_parts)
                if not folder_obj:
                    return False
                prev_sel = self.folder_tree.selection()
                if not prev_sel or prev_sel[0] != current_node:
                    self._ignore_next_tree_select_node = current_node
                    self.folder_tree.selection_set(current_node)
                self.folder_tree.focus(current_node)
                self.folder_tree.see(current_node)
                return bool(self._load_folder_by_parts(target_parts, folder_obj=folder_obj))

            prev_sel = self.folder_tree.selection()
            already_selected = bool(
                isinstance(prev_sel, (tuple, list)) and prev_sel and prev_sel[0] == current_node
            )
            self._ignore_next_tree_select_node = None
            self.folder_tree.selection_set(current_node)
            self.folder_tree.focus(current_node)
            self.folder_tree.see(current_node)
            res = self.on_folder_selected(None)
            if not already_selected:
                self._ignore_next_tree_select_node = current_node
            if res is False and direct_folder_obj is not None:
                return bool(self._load_folder_by_parts(target_parts, folder_obj=direct_folder_obj))
            return False if res is False else True
        finally:
            self._suppress_ui_pump = False

    def on_folder_tree_click(self, event):
        """Sol ağaçta zaten seçili olan üst düğüme tekrar tıklandığında gizli alt klasörden o düğüme geri döner."""
        if event is None or not hasattr(self, "folder_tree"):
            return
        elem = str(self.folder_tree.identify_element(event.x, event.y) or "").lower()
        if "indicator" in elem:
            return
        clicked_id = self.folder_tree.identify_row(event.y)
        if not clicked_id:
            return
        selected = self.folder_tree.selection()
        if not selected or selected[0] != clicked_id:
            return
        tree_path = self.get_folder_path_from_tree(clicked_id)
        cur_parts = list(getattr(self, "current_folder_parts", None) or [])
        if tree_path and cur_parts and tree_path != cur_parts:
            self.on_folder_selected(None)

    def _navigate_history_step(self, delta, keep_focus=False):
        """Klasör gezinme geçmişinde belirtilen yönde (-1 geri, +1 ileri) adım atar."""
        h_idx = getattr(self, "nav_history_idx", -1)
        hist = getattr(self, "nav_history", [])
        target_idx = h_idx + delta
        if 0 <= target_idx < len(hist):
            self.nav_history_idx = target_idx
            self._navigating_history = True
            try:
                self.navigate_to_path_parts(hist[self.nav_history_idx])
            finally:
                self._navigating_history = False
            self._update_nav_buttons_state()
            if keep_focus:
                self.file_list.focus_set()
                self.after(10, self.file_list.focus_set)

    def navigate_history_back(self, keep_focus=False):
        """Klasör gezinme geçmişinde bir önceki klasöre döner."""
        self._navigate_history_step(-1, keep_focus=keep_focus)

    def navigate_history_forward(self, keep_focus=False):
        """Klasör gezinme geçmişinde bir sonraki klasöre gider."""
        self._navigate_history_step(1, keep_focus=keep_focus)

    def _is_double_click_own_viewer_enabled(self) -> bool:
        """Ayarlar -> Kullanım sekmesindeki çift tıklama yerleşik gösterici tercihini döndürür."""
        cached = getattr(self, "double_click_own_viewer_enabled", None)
        if isinstance(cached, bool):
            return cached
        db = getattr(self, "db", None)
        if db is not None and hasattr(db, "get_setting"):
            try:
                return db.get_setting("double_click_open_own_viewer", "0") == "1"
            except Exception:
                return False
        return False

    def _open_file_in_builtin_viewer(self, info):
        """Ayar açıksa MD, Python, JSON, DOCX, PDF, UDF, görüntü ve ses dosyalarını yerleşik göstericide açar."""
        if not self._is_double_click_own_viewer_enabled():
            return False
        low_name = str(info.get("name") or "").lower()
        low_ext = os.path.splitext(low_name)[1]
        if low_name.endswith((".py", ".pyw")):
            from ib_editor.ib_py_menu_mixin import open_python_item_in_editor
            open_python_item_in_editor(self, info, read_only=True)
            return True
        if low_name.endswith((".md", ".markdown")):
            from ib_ui.viewers.ib_md_menu_mixin import open_markdown_item_in_editor
            open_markdown_item_in_editor(self, info, read_only=True)
            return True
        if low_name.endswith((".json", ".jsonl", ".ndjson")):
            from ib_ui.viewers.ib_json_viewer_dialog import open_json_item_in_editor
            open_json_item_in_editor(self, info, read_only=True)
            return True
        if low_ext == ".docx":
            from ib_ui.viewers.ib_docx_viewer_dialog import open_docx_item_in_viewer
            open_docx_item_in_viewer(self, info)
            return True
        if low_ext == ".pdf":
            from ib_ui.viewers.ib_pdf_viewer_dialog import open_pdf_item_in_viewer
            open_pdf_item_in_viewer(self, info)
            return True
        if low_ext == ".udf":
            from ib_ui.viewers.ib_udf_viewer_dialog import open_udf_item_in_viewer
            open_udf_item_in_viewer(self, info)
            return True
        if low_ext in PREVIEW_IMAGE_EXTS:
            from ib_ui.viewers.ib_image_viewer_dialog import open_image_item_in_viewer
            open_image_item_in_viewer(self, info)
            return True
        if low_ext in AUDIO_EXTS and hasattr(self, "play_audio_item_from_explorer"):
            self.play_audio_item_from_explorer(info)
            return True
        return False

    def _try_navigate_lnk_shortcut(self, info):
        """Yerel/USB diskteki .lnk kısayol dosyasının gösterdiği klasöre (veya dosyanın bulunduğu klasöre gidip dosyayı seçerek) yönlendirir."""
        name = str((info or {}).get("name") or "")
        if not name.lower().endswith(".lnk"):
            return False

        if info.get("full_path"):
            lnk_path = os.path.normpath(str(info["full_path"]))
        else:
            folder_obj = getattr(self, "current_folder_object", None)
            base_path = getattr(getattr(folder_obj, "Self", None), "Path", "") if folder_obj else ""
            if base_path and not str(base_path).startswith("::") and os.path.isdir(base_path):
                lnk_path = os.path.join(base_path, name)
            else:
                lnk_path = resolve_app_local_file_path(self, name)

        if not lnk_path or not os.path.isfile(lnk_path):
            return False

        target_path = resolve_lnk_target(lnk_path)
        if not target_path:
            self.set_status_text("⚠️ Kısayol hedefi çözümlenemedi")
            messagebox.showwarning(
                "Kısayol Hedefi Bulunamadı",
                f"'{name}' kısayolu yerel bir klasör veya dosya yoluna işaret etmiyor.",
                parent=self,
            )
            return True

        if not os.path.exists(target_path):
            self.set_status_text("⚠️ Kısayol hedefi bulunamadı")
            messagebox.showwarning(
                "Kısayol Hedefi Bulunamadı",
                f"'{name}' kısayolunun gösterdiği hedef mevcut değil veya sürücü takılı değil:\n\n{target_path}",
                parent=self,
            )
            return True

        is_target_dir = os.path.isdir(target_path)
        from ib_ui.search.ib_src_feed_bridge import navigate_main_to_local_path
        navigated = navigate_main_to_local_path(self, target_path)
        if not navigated:
            self.set_status_text("⚠️ Kısayol hedefine gidilemedi")
            messagebox.showwarning(
                "Kısayol Hedefi Açılamadı",
                f"Kısayolun gösterdiği konum yerel veya USB sürücülerde açılamadı:\n\n{target_path}",
                parent=self,
            )
            return True

        target_label = os.path.basename(target_path.rstrip("\\/")) or target_path
        if is_target_dir:
            self.set_status_text(f"🔗 Kısayol klasörüne gidildi: {target_label}")
        else:
            self.set_status_text(f"🔗 Kısayol dosyasına gidildi: {target_label}")
        self.file_list.focus_set()
        self.after(10, self.file_list.focus_set)
        return True

    def on_file_double_click(self, event):
        """Sağ dosya listesinde klasöre veya yerel .lnk kısayol hedefine girer; Python/MD/JSON dosyalarını viewer modunda, diğerlerini varsayılan programla açar."""
        selected = self.file_list.selection()
        if not selected:
            return

        item_id = selected[0]
        info = self.current_items_data.get(item_id)
        if not info:
            return

        if info.get("is_parent_nav"):
            self.navigate_up_folder(keep_focus=True)
            return "break"

        if not info.get("is_folder"):
            if self._try_navigate_lnk_shortcut(info):
                return "break"
            if self._open_file_in_builtin_viewer(info):
                return "break"
            low_ext = os.path.splitext(str(info.get("name") or ""))[1].lower()
            if low_ext in AUDIO_EXTS and hasattr(self, "pause_background_audio_for_external"):
                self.pause_background_audio_for_external()
            if low_ext in VIDEO_EXTS and hasattr(self, "stop_background_audio_for_video"):
                self.stop_background_audio_for_video()
            self._launch_local_file(info["full_path"], info["name"]) if info.get("full_path") else self.open_file_with_default_app(info["name"])
            return "break"
        if info.get("full_path") and os.path.isdir(info["full_path"]):
            from ib_ui.search.ib_src_feed_bridge import navigate_main_to_local_path
            navigate_main_to_local_path(self, info["full_path"])
            return "break"

        folder_name = info["name"]
        self.set_status_text(f"Klasöre giriliyor: {folder_name}")

        tree_selected = self.folder_tree.selection()
        current_item = tree_selected[0] if tree_selected else None
        tree_path = self.get_folder_path_from_tree(current_item) if current_item else []
        cur_parts = list(getattr(self, "current_folder_parts", None) or [])
        tree_synced = bool(current_item and (not cur_parts or tree_path == cur_parts))

        if tree_synced:
            children = self.folder_tree.get_children(current_item)
            if children and len(children) == 1 and self.folder_tree.item(children[0])["text"] == "...":
                self.on_folder_expanded(None, target_item_id=current_item)
            elif not children and self.current_folder_object:
                self.load_subfolders(self.current_folder_object, current_item)

            for child_id in self.folder_tree.get_children(current_item):
                child_vals = self.folder_tree.item(child_id)["values"]
                child_name = str(child_vals[0]) if child_vals else self.folder_tree.item(child_id)["text"].replace("📁 ", "").strip()
                if child_name == folder_name:
                    self.folder_tree.selection_set(child_id)
                    self.folder_tree.focus(child_id)
                    self.folder_tree.see(child_id)

                    sub_children = self.folder_tree.get_children(child_id)
                    if sub_children:
                        if self.folder_tree.item(sub_children[0])["text"] == "...":
                            self.folder_tree.item(child_id, open=True)
                            self.on_folder_expanded(None, target_item_id=child_id)
                        else:
                            self.folder_tree.item(child_id, open=True)

                    self.on_folder_selected(None)
                    self.set_status_text(f"✅ {folder_name} açıldı")
                    self.file_list.focus_set()
                    self.after(10, self.file_list.focus_set)
                    return "break"

        base_parts = cur_parts if cur_parts else tree_path
        if base_parts:
            target_parts = list(base_parts) + [folder_name]
            folder_obj = self.get_folder_object(target_parts)
            if folder_obj:
                self._load_folder_by_parts(
                    target_parts,
                    folder_obj=folder_obj,
                    success_status=f"✅ {folder_name} açıldı",
                )
                self.file_list.focus_set()
                self.after(10, self.file_list.focus_set)
                return "break"

        self.set_status_text(f"⚠️ Klasör ağaçta bulunamadı: {folder_name}")

    def _launch_local_file(self, file_path, display_name):
        """Verilen yerel dosya yolunu Windows'ta tanımlı varsayılan programla açar."""
        if not confirm_open_executable(file_path, parent=self):
            self.set_status_text(f"🛡️ Açma iptal edildi: {display_name}")
            return
        try:
            os.startfile(file_path)
            self.set_status_text(f"📂 Açıldı: {display_name}")
        except Exception as exc:
            self.set_status_text("❌ Dosya açılamadı")
            messagebox.showerror("Hata", f"Dosya varsayılan programla açılamadı:\n{exc}", parent=self)

    def open_file_with_default_app(self, file_name):
        """Seçilen dosyayı yerel diskte doğrudan, MTP cihazda ise geçici klasöre alarak varsayılan göstericiyle açar."""
        if not self.current_folder_object:
            return

        base_path = getattr(getattr(self.current_folder_object, "Self", None), "Path", "")
        if base_path and os.path.isdir(base_path):
            full_path = os.path.join(base_path, file_name)
            if os.path.isfile(full_path):
                self._launch_local_file(full_path, file_name)
                return

        device_snapshot = dict(self.current_device) if self.current_device else None
        parts_snapshot = list(self.current_folder_parts)
        self.set_status_text(f"⏳ Önizleme hazırlanıyor: {file_name}")

        def _worker():
            try:
                dest_file = MTPService.fetch_item_to_temp(
                    device_snapshot, parts_snapshot, file_name, get_session_preview_dir(),
                    timeout_sec=6.0, poll_interval=0.1
                )
                self.after(0, lambda p=dest_file, n=file_name: self._launch_local_file(p, n))
            except Exception as exc:
                self.after(0, lambda err=str(exc): (
                    self.set_status_text("❌ Dosya açılamadı"),
                    messagebox.showerror("Hata", f"Dosya açılamadı:\n{err}", parent=self)
                ))

        Thread(target=_worker, daemon=True).start()

    def refresh_current_folder(self):
        """Sağ tabloda açık olan aktif klasör içeriğini yeniler (F5)."""
        parts = list(getattr(self, "current_folder_parts", []) or [])
        if not parts:
            self.refresh_drives(async_scan=True)
            return
        self.set_status_text("🔄 Klasör yenileniyor...")
        self.update_idletasks()
        folder_obj = self.get_folder_object(parts)
        if folder_obj:
            self.load_folder_contents(folder_obj)
            self.set_status_text("✅ Klasör yenilendi")
        else:
            self.set_status_text("⚠️ Klasöre erişilemedi")

    def paste_path_from_clipboard(self, event=None):
        """Panodaki klasör yolu geçerliyse (farklı disk/USB dahil) ağacı ve tabloyu o konuma taşır (Ctrl+V)."""
        try:
            raw = self.clipboard_get()
        except Exception:
            return "break"

        pasted = str(raw or "").strip().strip('"').strip("'").strip()
        if not pasted:
            return "break"

        norm_p = os.path.normpath(pasted.replace("/", "\\"))
        if len(norm_p) == 2 and norm_p.endswith(":"):
            norm_p += "\\"
        pasted_drive = os.path.splitdrive(norm_p)[0].upper()
        dev = getattr(self, "current_device", None)

        if pasted_drive and os.path.exists(norm_p):
            from ib_ui.search.ib_src_feed_bridge import (
                _build_device_path_parts,
                navigate_main_to_local_path,
            )
            dev_drive = (
                os.path.splitdrive(str(dev.get("path") or ""))[0].upper()
                if dev and dev.get("type") in ("DISK", "USB")
                else ""
            )
            if dev_drive and pasted_drive == dev_drive and os.path.isdir(norm_p):
                target_parts = _build_device_path_parts(self, dev, norm_p)
                shell_obj = getattr(self, "shell", None)
                try:
                    self._pending_direct_folder_obj = (
                        shell_obj.Namespace(norm_p) if shell_obj is not None else None
                    )
                except Exception:
                    self._pending_direct_folder_obj = None
                try:
                    nav_res = self.navigate_to_path_parts(target_parts)
                finally:
                    self._pending_direct_folder_obj = None
                if nav_res is not False:
                    self.set_status_text(f"📂 Konuma gidildi: {target_parts[-1]}")
                    return "break"
            if navigate_main_to_local_path(self, norm_p):
                label = os.path.basename(norm_p.rstrip("\\/")) or norm_p
                self.set_status_text(f"📂 Konuma gidildi: {label}")
                return "break"
            self.set_status_text("⚠️ Panodaki yol açılamadı")
            return "break"

        if not dev:
            self.set_status_text("⚠️ Panodaki yol bulunamadı")
            return "break"

        target_parts = None
        if dev.get("type") in ("DISK", "USB"):
            parts = [p.strip() for p in re.split(r"[\\\/→]+", pasted) if p.strip()]
            if parts and parts[0].lower() == dev.get("name", "").lower():
                if getattr(self, "shell", None) and MTPService.resolve_folder_object(self.shell, dev, parts):
                    target_parts = parts
        else:
            parts = [p.strip() for p in re.split(r"[\\\/→]+", pasted) if p.strip()]
            if parts and getattr(self, "shell", None):
                if MTPService.resolve_folder_object(self.shell, dev, parts):
                    target_parts = parts
                elif len(parts) > 1 and parts[0].lower() == dev.get("name", "").lower():
                    if MTPService.resolve_folder_object(self.shell, dev, parts[1:]):
                        target_parts = parts[1:]

        if target_parts:
            if self.navigate_to_path_parts(target_parts) is not False:
                self.set_status_text(f"📂 Konuma gidildi: {target_parts[-1]}")
            else:
                self.set_status_text("⚠️ Panodaki yol açılamadı")
        else:
            self.set_status_text("⚠️ Panodaki yol seçili cihazda bulunamadı")
        return "break"
