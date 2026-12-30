import json
import os
import re
from threading import Thread
from tkinter import Menu, filedialog, messagebox
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_usb_resolver import build_session_target_banner
from ib_ui.dialogs.ib_row_detail_dialog import show_treeview_row_details
from ib_ui.restore.ib_restore_preview_dialog import RestorePreviewDialog
from ib_core.ib_version_manager import VersionManager
from ib_ui.viewers.ib_md_menu_mixin import open_session_notes_editor


class RestoreActionsMixin:
    """Geri Dön penceresinde eski versiyon silme, geri yükleme ve oturum açıklaması aksiyonlarını yöneten Mixin sınıfı."""

    def show_sessions_context_menu(self, event):
        """Geri Dön tarih tablosunda sağ tıklandığında MenuBuilder üzerinden oturum menüsünü açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        rid = self.sessions_tree.identify_row(event.y)
        if not rid or rid not in self.session_row_map:
            return
        if rid not in self.sessions_tree.selection():
            self.sessions_tree.selection_set(rid)
            self.on_session_selected(None)
        mgr = getattr(self, "menu_manager", None) or getattr(
            getattr(self, "master", None), "menu_manager", None
        ) or get_menu_manager(db=getattr(self, "db", None))
        register_subscreens_catalog(mgr.catalog)
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "restore_dialog", "sessions_ctx", ctx=MenuContext(extra={"rid": rid}), theme_dict=get_theme()
        )
        if menu is None:
            return
        self.sessions_context_menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    @staticmethod
    def _extract_session_note_first_line(notes_md):
        """Yedek oturumu Markdown açıklamasının ilk boş olmayan satırını başlık işaretlerinden arındırarak döndürür."""
        for raw_ln in (notes_md or "").splitlines():
            clean = raw_ln.strip()
            if clean:
                stripped = re.sub(r"^#{1,6}\s+", "", clean).strip()
                return stripped or clean
        return ""

    def _update_session_note_banner(self, session_dict=None):
        """Seçili yedek oturumunun açıklaması varsa ilk satırını sağ tablo başlığının üzerinde parlak yeşil şeritte gösterir."""
        banner = getattr(self, "session_note_banner", None)
        banner_lbl = getattr(self, "session_note_banner_lbl", None)
        if banner is None or banner_lbl is None:
            return
        first_line = self._extract_session_note_first_line(
            (session_dict or {}).get("notes_md", "") if isinstance(session_dict, dict) else ""
        )
        if first_line:
            banner_lbl.configure(text=f"📝 {first_line}")
            if not banner.winfo_manager():
                hdr_row = getattr(self, "_session_hdr_row", None)
                if hdr_row is not None:
                    banner.pack(fill="x", padx=10, pady=(6, 0), before=hdr_row)
                else:
                    banner.pack(fill="x", padx=10, pady=(6, 0))
        else:
            banner_lbl.configure(text="")
            if banner.winfo_manager():
                banner.pack_forget()

    def on_session_row_double_click(self, event):
        """Tarih tablosu satırına çift tıklandığında kayıtlı açıklama varsa MD önizlemesini, yoksa satır detayını açar."""
        if self.sessions_tree.identify_region(event.x, event.y) == "heading":
            return None
        rid = self.sessions_tree.identify_row(event.y)
        if not rid or rid not in self.session_row_map:
            return None
        sess = self.session_row_map[rid]
        if (sess.get("notes_md") or "").strip():
            self.open_selected_session_notes_dialog(rid=rid, force_preview=True)
            return "break"
        show_treeview_row_details(self, self.sessions_tree, rid, title="Yedekleme Oturumu Detayı")
        return "break"

    def open_selected_session_notes_dialog(self, rid=None, force_preview=False):
        """Tarih tablosundaki seçili yedekleme oturumu için MD açıklama editörünü açar ve kayıt sonrası satırı günceller."""
        target_rid = rid
        if target_rid is None:
            sel = self.sessions_tree.selection()
            target_rid = sel[0] if sel else None
        if not target_rid or target_rid not in self.session_row_map:
            return None
        sess = self.session_row_map[target_rid]
        sid = sess.get("id")
        dt_str = (sess.get("started_at") or "").replace("T", " ")

        def _on_saved(new_md):
            sess["notes_md"] = new_md
            if self.sessions_tree.winfo_exists() and self.sessions_tree.exists(target_rid):
                vals = list(self.sessions_tree.item(target_rid, "values"))
                if vals:
                    vals[0] = f"📝 {dt_str}" if (new_md or "").strip() else dt_str
                    self.sessions_tree.item(target_rid, values=vals)
            cur_sel = self.sessions_tree.selection() if self.sessions_tree.winfo_exists() else ()
            if cur_sel and cur_sel[0] == target_rid:
                self._update_session_note_banner(sess)

        return open_session_notes_editor(
            self,
            self.db,
            sid,
            profile_name=self.get_selected_profile_name(),
            session_dt=dt_str,
            on_saved_cb=_on_saved,
            force_preview=force_preview,
        )

    def delete_versions_before_cutoff_action(self):
        """Belirtilen tarihten önceki versiyonları önizleme ve onay sonrasında _ib_versions klasöründen siler."""
        if getattr(self, "_is_deleting_versions", False):
            messagebox.showwarning(
                "Silme Devam Ediyor",
                "Eski sürümleri silme işlemi zaten devam ediyor.\nLütfen mevcut işlemin tamamlanmasını bekleyin.",
                parent=self,
            )
            return
        cutoff_txt = self.cutoff_date_entry.get().strip()
        pname = self.get_selected_profile_name()
        try:
            cutoff_iso, records, total_bytes = VersionManager.preview_versions_before_date(
                self.db, pname, cutoff_txt
            )
        except ValueError as err:
            messagebox.showwarning("Geçersiz Tarih", str(err), parent=self)
            return

        if not records:
            messagebox.showinfo(
                "Silinecek Sürüm Yok",
                f"'{cutoff_iso.replace('T', ' ')}' tarihinden önce kaydedilmiş herhangi bir eski sürüm bulunamadı.",
                parent=self
            )
            return

        missing_drives = [
            r.get("rule_target_dir") for r in records
            if not VersionManager.check_target_drive_online(r.get("rule_target_dir") or r.get("version_file_path"))
        ]
        if missing_drives:
            messagebox.showwarning(
                "Hedef Disk Takılı Değil",
                "Silinecek versiyonların bulunduğu hedef disk şu anda bilgisayara takılı değil.\n"
                "Lütfen fiziksel versiyon dosyalarının silinebilmesi için hedef diski bağlayın.",
                parent=self
            )
            return

        size_str = MTPService.format_file_size(total_bytes)
        prof_disp = pname or "Manuel Yedeklemeler"
        ans = messagebox.askyesno(
            "Eski Versiyonları Sil",
            f"🗂️ Profil: {prof_disp}\n"
            f"📅 Kesim Tarihi: {cutoff_iso.replace('T', ' ')}\n\n"
            f"Bu tarihten önce oluşturulmuş toplam {len(records)} adet eski versiyon dosyası ({size_str}) "
            f"'_ib_versions' klasöründen kalıcı olarak silinecek.\n"
            f"(Ana hedefteki güncel yedek dosyalarınıza kesinlikle dokunulmaz.)\n\n"
            f"Devam etmek istiyor musunuz?",
            parent=self
        )
        if not ans:
            return

        self._is_deleting_versions = True
        self.stats_label.configure(text="⏳ Eski sürümler siliniyor, lütfen bekleyin...")

        def _delete_worker():
            try:
                deleted_count, freed_bytes, _ = VersionManager.delete_versions_before_date(self.db, pname, cutoff_txt)
                self.after(0, lambda dc=deleted_count, fb=freed_bytes: self._on_versions_deleted_ui(dc, fb, None))
            except Exception as exc:
                self.after(0, lambda err=str(exc): self._on_versions_deleted_ui(0, 0, err))

        Thread(target=_delete_worker, daemon=True).start()

    def _on_versions_deleted_ui(self, deleted_count, freed_bytes, error_msg):
        """Arka planda yürütülen eski versiyon silme işlemi tamamlandığında arayüzü yeniler."""
        self._is_deleting_versions = False
        if not self.winfo_exists():
            return
        self.reload_profiles_and_data()
        if error_msg:
            messagebox.showerror("Silme Hatası", f"Eski sürümler silinirken hata oluştu:\n{error_msg}", parent=self)
            return
        freed_str = MTPService.format_file_size(freed_bytes)
        messagebox.showinfo(
            "Temizlik Tamamlandı",
            f"✅ Belirtilen tarihten önceki toplam {deleted_count} eski sürüm dosyası ({freed_str}) başarıyla silindi.",
            parent=self
        )

    def _collect_selected_restore_entries(self):
        """Aktif sekmeye göre kullanıcının geri yüklemek üzere seçtiği sürüm kayıtlarını döndürür."""
        active_tab = self.tabview.get()
        entries = []
        if "Dosya" in active_tab:
            for rid in self.timeline_tree.selection():
                ent = self.timeline_row_map.get(rid)
                if ent and ent.get("can_restore"):
                    entries.append(ent)
        elif "Tarih" in active_tab:
            pit_mode = self.pit_mode_var.get() if hasattr(self, "pit_mode_var") else ""
            if pit_mode == "exact_snapshot":
                snap_items = getattr(self, "_exact_snapshot_items", None) or []
                return [ent for ent in snap_items if ent and ent.get("can_restore", True)]
            for rid in self.session_items_tree.selection():
                ent = self.session_items_map.get(rid)
                if ent and ent.get("can_restore"):
                    entries.append(ent)
        return entries

    def _get_active_restore_context_label(self):
        """Etki önizleme başlığı için aktif sekmeden seçili dosya veya oturum bilgisini döndürür."""
        active_tab = self.tabview.get()
        if "Dosya" in active_tab:
            sel = self.catalog_tree.selection()
            if sel and sel[0] in self.file_row_map:
                return self.file_row_map[sel[0]].get("file_name", "")
        elif "Tarih" in active_tab:
            sel = self.sessions_tree.selection()
            if sel and sel[0] in self.session_row_map:
                return (self.session_row_map[sel[0]].get("started_at") or "").replace("T", " ")
        return ""

    def _check_restore_target_online(self, entries):
        """Seçili yedekleme oturumunun hedef diskinin takılı olup olmadığını kontrol eder ve erişilebilir kayıtları döndürür."""
        active_tab = self.tabview.get() if hasattr(self, "tabview") else ""
        if "Tarih" in active_tab and hasattr(self, "_get_selected_session_dict"):
            sess_dict = self._get_selected_session_dict()
            if isinstance(sess_dict, dict):
                raw_usb = sess_dict.get("target_usb_info_json")
                usb_info_items = []
                if isinstance(raw_usb, list):
                    usb_info_items = [x for x in raw_usb if isinstance(x, dict)]
                elif isinstance(raw_usb, str) and raw_usb.strip():
                    try:
                        parsed = json.loads(raw_usb)
                        if isinstance(parsed, list):
                            usb_info_items = [x for x in parsed if isinstance(x, dict)]
                    except Exception:
                        usb_info_items = []

                fallback_dir = str(sess_dict.get("fallback_target_dir") or "").strip()
                has_usb_binding = any(
                    it.get("is_usb") and str(it.get("usb_key") or "").strip()
                    for it in usb_info_items
                )
                if has_usb_binding:
                    banner = build_session_target_banner(sess_dict, db=getattr(self, "db", None))
                    if banner.get("status") == "usb_disconnected":
                        return False, entries
                    online_entries = [
                        e for e in entries
                        if VersionManager.check_target_drive_online(e.get("source_copy_path") or e.get("rule_target_dir"))
                    ]
                    return bool(online_entries), online_entries or entries

                if usb_info_items or fallback_dir:
                    session_dirs = [
                        str(it.get("target_dir") or "").strip()
                        for it in usb_info_items
                        if str(it.get("target_dir") or "").strip()
                    ] or ([fallback_dir] if fallback_dir else [])
                    if session_dirs:
                        if not any(VersionManager.check_target_drive_online(d) for d in session_dirs):
                            return False, entries
                        online_entries = [
                            e for e in entries
                            if VersionManager.check_target_drive_online(e.get("source_copy_path") or e.get("rule_target_dir"))
                        ]
                        return bool(online_entries), online_entries or entries

        offline_items = [
            e for e in entries
            if not VersionManager.check_target_drive_online(e.get("source_copy_path") or e.get("rule_target_dir"))
        ]
        return (not offline_items), entries

    def execute_restore_action(self, to_custom_folder=None):
        """Seçilen versiyon dosyaları için hedef doğrulaması yapar ve Etki Önizleme (Dry-Run) penceresini açar."""
        entries = self._collect_selected_restore_entries()
        if not entries:
            messagebox.showwarning(
                "Seçim Yapılmadı",
                "Lütfen sağdaki tablodan geri döndürülecek (kopyalanacak) en az bir dosya sürümü seçin.\n"
                "(Not: Sadece '📅 Yedekleme Kaydı' olan satırlar bilgilendirme amaçlıdır; '_ib_versions' veya 'Güncel Kopya' satırlarını seçebilirsiniz.)",
                parent=self
            )
            return

        is_online, entries = self._check_restore_target_online(entries)
        if not is_online:
            messagebox.showwarning(
                "Hedef Disk Takılı Değil",
                "Seçilen versiyonların bulunduğu hedef disk veya USB bellek şu anda takılı değil.\n\n"
                "Versiyon listesini çevrimdışı inceleyebilirsiniz ancak geri dönüş (kopyalama) işlemi için lütfen ilgili diski takın.",
                parent=self
            )
            return

        if to_custom_folder is None:
            restore_mode = self.restore_dest_mode_var.get() if hasattr(self, "restore_dest_mode_var") else "original"
        else:
            restore_mode = "custom" if to_custom_folder else "original"

        custom_root = None
        if restore_mode == "custom":
            raw_custom = self.custom_restore_dir_entry.get().strip() if hasattr(self, "custom_restore_dir_entry") else ""
            if not raw_custom:
                chosen = filedialog.askdirectory(
                    title="Seçili Sürümlerin Çıkarılacağı Klasörü Seçin",
                    parent=self
                )
                if not chosen:
                    return
                raw_custom = os.path.normpath(chosen)
                if hasattr(self, "custom_restore_dir_entry"):
                    self.custom_restore_dir_entry.configure(state="normal")
                    self.custom_restore_dir_entry.delete(0, "end")
                    self.custom_restore_dir_entry.insert(0, raw_custom)
            custom_root = os.path.normpath(raw_custom)

        def _on_preview_confirmed(restored_cnt, failed_list, used_custom_root):
            """Etki önizleme penceresinde geri yükleme onaylanıp tamamlandığında verileri yeniler ve sonuç bildirir."""
            self.reload_profiles_and_data()
            if failed_list:
                err_preview = "\n".join(f"• {fn}: {msg}" for fn, msg in failed_list[:5])
                messagebox.showwarning(
                    "Kısmi Tamamlandı",
                    f"✅ {restored_cnt} dosya işlendi/kopyalandı.\n❌ {len(failed_list)} dosyada hata oluştu:\n\n{err_preview}",
                    parent=self
                )
            else:
                dest_info = used_custom_root if used_custom_root else "ana yedek hedef klasörüne"
                messagebox.showinfo(
                    "Geri Dönüş Tamamlandı",
                    f"✅ Seçilen {restored_cnt} dosya sürümü başarıyla {dest_info} işlendi/kopyalandı.\n"
                    f"('_ib_versions' klasöründeki sürüm dosyaları korunmaya devam etmektedir.)",
                    parent=self
                )

        RestorePreviewDialog(
            self,
            db=self.db,
            entries=entries,
            restore_mode=restore_mode,
            custom_dest_root=custom_root,
            protect_current=bool(self.protect_current_var.get()),
            session_label=self._get_active_restore_context_label(),
            on_confirm_callback=_on_preview_confirmed,
        )
