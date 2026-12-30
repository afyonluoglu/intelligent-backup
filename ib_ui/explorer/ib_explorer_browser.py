import os
from threading import Thread
import win32com.client
from ib_core.ib_format_utils import sort_file_list_items
from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService
from fnmatch import fnmatchcase

_logger = get_logger("ib_explorer_browser")
from ib_ui.explorer.ib_explorer_navigation import MobileExplorerNavigationMixin
from ib_ui.explorer.ib_icons import IconProvider
from ib_core.ib_safety_utils import is_system_or_excluded_folder


class MobileExplorerBrowserMixin(MobileExplorerNavigationMixin):
    """Ana ekrandaki cihaz listesi, sol klasör ağacı ve sağ içerik tablosu gezinme işlemlerini yöneten Mixin sınıfı."""

    def refresh_drives(self, async_scan=False):
        """Sistemdeki MTP, USB ve yerel Disk cihaz listesini (isteğe bağlı arka planda) yeniler."""
        self.set_status_text("Cihazlar taranıyor...")
        self.update_idletasks()
        if async_scan:
            def _scan_worker():
                devices = MTPService.get_available_drives()
                self.after(0, lambda d=devices: self._apply_refreshed_drives(d))
            Thread(target=_scan_worker, daemon=True).start()
            return
        self._apply_refreshed_drives(MTPService.get_available_drives())

    def _apply_refreshed_drives(self, devices):
        """Taranan cihaz listesini açılır kutuya uygular ve aktif sekme/profil durumunu günceller."""
        device_names = [f"[{d['type']}] {d['name']}" for d in devices]

        self.device_list = devices
        self.drive_combo.configure(values=device_names)

        if device_names:
            cur_choice = self.drive_var.get()
            cur_still_available = bool(cur_choice and cur_choice in device_names)
            has_loaded_device = bool(
                getattr(self, "current_device", None) and getattr(self, "current_folder_parts", None)
            )
            if hasattr(self, "tabs_bar") and getattr(self.tabs_bar, "_persistence_ready", False) and self.tabs_bar.is_active_tab_offline():
                self.tabs_bar.refresh_active_tab_after_drive_scan()
            elif cur_still_available and has_loaded_device:
                matched_dev = next((d for d in devices if f"[{d['type']}] {d['name']}" == cur_choice), None)
                if matched_dev is not None:
                    self.current_device = matched_dev
                self.set_status_text(f"✅ Cihaz listesi yenilendi ({len(devices)} cihaz)")
            else:
                target_choice = cur_choice if cur_still_available else next(
                    (n for n in device_names if n.startswith("[DISK]")), device_names[0]
                )
                self.drive_combo.set(target_choice)
                self.on_device_selected(target_choice)
        else:
            self.set_status_text("❌ Cihaz bulunamadı")

        if hasattr(self, "profile_var") and self.get_active_profile_object() is not None:
            self.on_profile_changed(self.profile_var.get(), show_warning=False)

    def on_device_selected(self, choice, skip_root_contents=False):
        """Cihaz seçildiğinde sol klasör ağacını (TreeView) doldurur."""
        self.set_status_text(f"Yükleniyor: {choice}")
        self.invalidate_analysis()
        if not skip_root_contents:
            self.update_idletasks()

        selected_device = None
        for device in self.device_list:
            if f"[{device['type']}] {device['name']}" == choice:
                selected_device = device
                break

        if not selected_device:
            return

        self.current_device = selected_device
        if hasattr(self, "tabs_bar"):
            self.tabs_bar.hide_offline_overlay()
        self.nav_history = []
        self.nav_history_idx = -1
        self._pending_focus_folder_name = None
        device_type = selected_device['type']

        for item in self.folder_tree.get_children():
            self.folder_tree.delete(item)
        for item in self.file_list.get_children():
            self.file_list.delete(item)

        try:
            if not self.shell:
                self.shell = win32com.client.Dispatch("Shell.Application")

            if device_type in ('DISK', 'USB'):
                drive_path = selected_device['path']
                drive_name = selected_device['name']
                drv_key = "usb" if device_type == 'USB' else "disk"
                root_id = self.folder_tree.insert(
                    "", "end", text=f" {drive_name}", image=IconProvider.get_icon(self, drv_key),
                    values=(drive_name,), open=True
                )
                folder_obj = self.shell.Namespace(drive_path)
                if folder_obj:
                    self.load_subfolders(folder_obj, root_id)
                    self.folder_tree.selection_set(root_id)
                    self.current_folder_parts = [drive_name]
                    if not skip_root_contents:
                        self.set_content_path_label(drive_name)
                        self.load_folder_contents(folder_obj)

                if not skip_root_contents:
                    self.set_status_text(f"✅ {drive_name} yüklendi")
                return

            this_pc = self.shell.Namespace(17)
            device_name = selected_device['name']

            target_device = None
            for item in this_pc.Items():
                if device_name.lower() in item.Name.lower():
                    target_device = item
                    break

            if not target_device:
                self.set_status_text("❌ Cihaza erişilemedi")
                return

            device_folder = target_device.GetFolder
            root_added = False

            for item in device_folder.Items():
                if MTPService.is_real_folder(item):
                    folder_name = item.Name
                    if any(keyword in folder_name.lower() for keyword in ['dahili', 'internal', 'storage', 'phone']):
                        root_id = self.folder_tree.insert(
                            "", "end", text=f" {folder_name}", image=IconProvider.get_icon(self, "phone"),
                            values=(folder_name,), open=True
                        )
                        self.load_subfolders(item.GetFolder, root_id)
                        root_added = True
                        self.folder_tree.selection_set(root_id)
                        self.current_folder_parts = [folder_name]
                        if not skip_root_contents:
                            self.set_content_path_label(folder_name)
                            self.load_folder_contents(item.GetFolder)
                            self.set_status_text(f"✅ {folder_name} yüklendi")
                        break

            if not root_added:
                root_id = self.folder_tree.insert(
                    "", "end", text=f" {device_name}", image=IconProvider.get_icon(self, "phone"),
                    values=(device_name,), open=True
                )
                self.load_subfolders(device_folder, root_id)
                self.folder_tree.selection_set(root_id)
                self.current_folder_parts = [device_name]
                self.set_content_path_label(device_name)
                self.load_folder_contents(device_folder)
                self.set_status_text(f"✅ {device_name} yüklendi")

        except Exception as e:
            self.set_status_text(f"❌ Hata: {str(e)}")

    def load_subfolders(self, folder, parent_id):
        """Bir klasörün alt klasörlerini sol TreeView ağacına ekler."""
        try:
            for item in folder.Items():
                try:
                    if MTPService.is_real_folder(item):
                        folder_name = item.Name
                        if not is_system_or_excluded_folder(folder_name):
                            folder_id = self.folder_tree.insert(
                                parent_id, "end", text=f" {folder_name}",
                                image=IconProvider.get_icon(self, "folder"), values=(folder_name,)
                            )
                            if MTPService.has_subfolders(item):
                                self.folder_tree.insert(folder_id, "end", text="...", tags=("dummy",))
                except Exception:
                    continue
        except Exception as e:
            _logger.warning("Subfolders yükleme hatası: %s", e)

    def on_folder_expanded(self, event=None, target_item_id=None):
        """Klasör genişletildiğinde (ok tıklandığında) alt klasörleri yükler."""
        item_id = target_item_id or self.folder_tree.focus()
        if not item_id:
            selected = self.folder_tree.selection()
            item_id = selected[0] if selected else ""
        if not item_id:
            return
        children = self.folder_tree.get_children(item_id)
        if children and len(children) == 1 and self.folder_tree.item(children[0])["text"] == "...":
            self.folder_tree.delete(children[0])
            folder_path = self.get_folder_path_from_tree(item_id)

            if not getattr(self, "_suppress_ui_pump", False):
                self.set_status_text("Alt klasörler yükleniyor...")
                self.update_idletasks()

            try:
                folder_obj = self.get_folder_object(folder_path)
                if folder_obj:
                    self.load_subfolders(folder_obj, item_id)
                    self.set_status_text("✅ Alt klasörler yüklendi")
                else:
                    self.set_status_text("⚠️ Klasöre erişilemedi")
            except Exception as e:
                self.set_status_text(f"❌ Hata: {str(e)}")

    def _load_folder_by_parts(self, folder_path, folder_obj=None, success_status="İçerik yüklendi"):
        """Verilen klasör yolu listesini sağ tabloya yükler, gezinme geçmişini ve yol çubuğunu günceller."""
        folder_path = list(folder_path or [])
        if not folder_path:
            return False

        self.current_folder_parts = folder_path
        self.invalidate_analysis()

        if hasattr(self, "file_filter_var") and self.file_filter_var.get():
            self.file_filter_var.set("")

        if not getattr(self, "_navigating_history", False):
            hist = getattr(self, "nav_history", [])
            h_idx = getattr(self, "nav_history_idx", -1)
            if not (0 <= h_idx < len(hist) and hist[h_idx] == folder_path):
                self.nav_history = hist[:h_idx + 1] + [list(folder_path)]
                self.nav_history_idx = len(self.nav_history) - 1
        self._update_nav_buttons_state()

        self.set_status_text("Klasör içeriği yükleniyor...")
        if not getattr(self, "_suppress_ui_pump", False):
            self.update_idletasks()

        if folder_obj is None:
            folder_obj = self.get_folder_object(folder_path)
        if folder_obj:
            self.load_folder_contents(folder_obj)
            path_str = " → ".join(folder_path)
            self.set_content_path_label(path_str)
            self.set_status_text(success_status)
            return True

        self.set_status_text("⚠️ Klasöre erişilemedi")
        return False

    def on_folder_selected(self, event):
        """Sol TreeView'de klasör seçildiğinde sağ panelde klasör içeriğini ve dosya boyutlarını listeler."""
        selected = self.folder_tree.selection()
        if not selected:
            return False

        item_id = selected[0]
        if event is not None and getattr(self, "_ignore_next_tree_select_node", None) == item_id:
            self._ignore_next_tree_select_node = None
            return None
        self._ignore_next_tree_select_node = None

        folder_path = self.get_folder_path_from_tree(item_id)
        return self._load_folder_by_parts(folder_path)

    def get_folder_path_from_tree(self, item_id):
        """TreeView düğümünden tam klasör yolunu liste olarak oluşturur."""
        path_parts = []
        current = item_id
        while current:
            item_values = self.folder_tree.item(current)["values"]
            if item_values and len(item_values) > 0 and item_values[0] is not None:
                folder_name = str(item_values[0])
                if folder_name:
                    path_parts.insert(0, folder_name)
            current = self.folder_tree.parent(current)
        return path_parts

    def _resolve_local_shell_fallback(self, path_parts):
        """Yerelleştirilmiş klasör adı ve noktalı/gizli alt klasör birleşimlerinde yerel COM klasör nesnesini disk üzerinden çözümler."""
        if not path_parts or not getattr(self, "shell", None):
            return None
        drive_letter = MTPService.extract_drive_letter(path_parts[0])
        if not drive_letter:
            return None

        sub_parts = [str(p) for p in path_parts[1:] if p]
        cur_dir = f"{drive_letter.upper()}:\\"
        folder_obj = self.shell.Namespace(cur_dir)
        for idx, part in enumerate(sub_parts):
            if not folder_obj:
                return None
            cur_path = getattr(getattr(folder_obj, "Self", None), "Path", "") or cur_dir
            if cur_path and os.path.isdir(cur_path):
                cand_full = os.path.normpath(os.path.join(cur_path, *sub_parts[idx:]))
                if os.path.isdir(cand_full):
                    direct_ns = self.shell.Namespace(cand_full)
                    if direct_ns:
                        return direct_ns
                cand_step = os.path.normpath(os.path.join(cur_path, part))
                if os.path.isdir(cand_step):
                    folder_obj = self.shell.Namespace(cand_step)
                    cur_dir = cand_step
                    continue
            next_obj = MTPService._find_child_folder(folder_obj, part)
            if not next_obj:
                return None
            folder_obj = next_obj
            cur_dir = getattr(getattr(folder_obj, "Self", None), "Path", "") or cur_dir
        return folder_obj

    def get_folder_object(self, path_parts):
        """Klasör yolundan COM folder objesi alır."""
        if not self.shell:
            self.shell = win32com.client.Dispatch("Shell.Application")
        folder_obj = MTPService.resolve_folder_object(self.shell, self.current_device, path_parts)
        if folder_obj is None:
            folder_obj = self._resolve_local_shell_fallback(path_parts)
        return folder_obj

    def load_folder_contents(self, folder):
        """Klasör içeriğini ve her dosyanın boyutunu sağ paneldeki tabloda gösterir."""
        self.current_folder_object = folder
        self.current_items_data.clear()
        self.current_folder_all_items = []
        self.sort_col_key = None
        self.sort_reverse = False
        for cid, lbl in (("#0", "İsim"), ("type", "Tür"), ("size", "Boyut"), ("date", "Tarih")):
            self.file_list.heading(cid, text=lbl)

        try:
            items = []
            for item in folder.Items():
                try:
                    item_name = MTPService.get_item_real_name(item)
                    is_folder = MTPService.is_real_folder(item)
                    item_date = MTPService.extract_item_date_str(item, folder)

                    if is_folder:
                        items.append({
                            'name': item_name,
                            'type': 'Klasör',
                            'size': '-',
                            'date': item_date,
                            'size_bytes': 0,
                            'is_folder': True,
                            'icon': '📁',
                            'icon_key': 'folder'
                        })
                    else:
                        file_size = MTPService.extract_item_size_bytes(item, folder)
                        file_ext = os.path.splitext(item_name)[1].lower()
                        file_type = MTPService.get_file_type(file_ext)
                        size_display = MTPService.format_file_size(file_size)

                        items.append({
                            'name': item_name,
                            'type': file_type,
                            'size': size_display,
                            'date': item_date,
                            'size_bytes': file_size,
                            'is_folder': False,
                            'icon': MTPService.get_file_icon(file_ext),
                            'icon_key': IconProvider.get_icon_key_for_filename(item_name)
                        })
                except Exception:
                    continue

            items.sort(key=lambda x: (not x['is_folder'], x['name'].lower()))
            self.current_folder_all_items = items

        except Exception as e:
            _logger.warning("İçerik yükleme hatası: %s", e)

        self._render_file_list_items()

    def _insert_file_list_row(self, item):
        """Tek bir dosya/klasör öğesini ikon ve renk etiketiyle sağ tabloya ekler."""
        ik = item.get("icon_key") or (
            "parent_up" if item.get("is_parent_nav")
            else ("folder" if item.get("is_folder") else IconProvider.get_icon_key_for_filename(item.get("name", "")))
        )
        from ib_ui.explorer.ib_file_type_colors import get_tags_for_filename
        is_dir_or_nav = bool(item.get("is_folder") or item.get("is_parent_nav"))
        row_tags = get_tags_for_filename(item.get("name", ""), is_folder=is_dir_or_nav)
        row_id = self.file_list.insert(
            "",
            "end",
            text=f" {item['name']}",
            image=IconProvider.get_icon(self, ik),
            values=(item["type"], item["size"], item["date"]),
            tags=row_tags
        )
        self.current_items_data[row_id] = item
        return row_id

    def _render_file_list_items(self):
        """Mevcut klasör öğelerini filtre ve 'Üst Klasör' satırıyla sağ tabloya basar."""
        self.current_items_data.clear()
        for row_id in self.file_list.get_children():
            self.file_list.delete(row_id)

        cur_parts = getattr(self, "current_folder_parts", None) or []
        tree_sel = self.folder_tree.selection()
        has_parent = len(cur_parts) > 1 or bool(tree_sel and self.folder_tree.parent(tree_sel[0]))
        if has_parent:
            parent_item = {
                'name': 'Üst Klasör',
                'type': 'Üst Klasör',
                'size': '-',
                'date': '-',
                'size_bytes': 0,
                'is_folder': True,
                'is_parent_nav': True,
                'icon': '⬆️',
                'icon_key': 'parent_up'
            }
            self._insert_file_list_row(parent_item)

        filter_txt = (
            self.file_filter_var.get().strip().lower()
            if hasattr(self, "file_filter_var") else ""
        )
        use_wildcard = any(ch in filter_txt for ch in ("*", "?", "["))
        focus_target_name = getattr(self, "_pending_focus_folder_name", None)
        focus_row_id = None

        filtered_items = []
        for item in getattr(self, "current_folder_all_items", []):
            if filter_txt:
                name_lower = item['name'].lower()
                # maske girilirse maskeye göre arama yapar doğrudan kelime girilirse dosya adında arar
                matched = fnmatchcase(name_lower, filter_txt) if use_wildcard else (filter_txt in name_lower)
                if not matched:
                    continue
            filtered_items.append(item)

        active_sort_col = getattr(self, "sort_col_key", None)
        if active_sort_col:
            sort_file_list_items(filtered_items, active_sort_col, reverse=getattr(self, "sort_reverse", False))

        for item in filtered_items:
            row_id = self._insert_file_list_row(item)
            if focus_target_name and item.get('is_folder') and item['name'] == focus_target_name:
                focus_row_id = row_id

        if focus_row_id:
            self.file_list.selection_set(focus_row_id)
            self.file_list.focus(focus_row_id)
            self.file_list.see(focus_row_id)
        else:
            children_now = self.file_list.get_children()
            if children_now:
                self.file_list.selection_set(children_now[0])
                self.file_list.focus(children_now[0])
                self.file_list.see(children_now[0])
        self._pending_focus_folder_name = None
        self.update_selected_count_label()

    def apply_file_list_filter(self):
        """Sağ tablo arama kutusundaki metne göre listeyi anlık filtreler."""
        self._render_file_list_items()
        if hasattr(self, "tabs_bar"):
            self.tabs_bar.sync_active_tab()

    def clear_file_list_filter(self):
        """Sağ tablo arama filtresini temizler ve odağı tabloya döndürür."""
        if hasattr(self, "file_filter_var"):
            self.file_filter_var.set("")
        self._render_file_list_items()
        if hasattr(self, "tabs_bar"):
            self.tabs_bar.sync_active_tab()
        self.file_list.focus_set()
