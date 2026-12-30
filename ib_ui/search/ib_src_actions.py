"""Gelişmiş Arama sonuçları için sağ tık menüsü, açma, konuma gitme ve güvenli dosya işlemleri Mixin'i."""

import os
from datetime import datetime
import re
import shutil
import threading
import tkinter as tk
from tkinter import Menu, filedialog, messagebox
import zipfile

from ib_core.ib_logger import get_logger
from ib_core.ib_mtp_service import MTPService, TEXT_EXTS
from ib_core.ib_safety_utils import (
    is_windows_reserved_name,
    reveal_in_explorer,
    send_to_recycle_bin,
    validate_windows_path_length,
)
from ib_core.ib_src_content import find_duplicates_in_paths, read_zip_member_bytes
from ib_ui.dialogs.ib_profile_selection_bridge import open_profile_dialog_for_selected_items
from ib_ui.reports.ib_properties_dialog import FolderPropertiesDialog
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
from ib_ui.search.ib_src_feed_bridge import (
    apply_search_highlight_to_editor,
    feed_results_to_main_listbox,
    navigate_main_to_local_path,
    open_local_file_with_os,
    open_local_item_in_builtin_editor,
)

_logger = get_logger("ib_src_actions")


class SearchActionsMixin:
    """AdvancedSearchDialog için sonuç açma, bağlam menüsü ve toplu dosya işlemlerini sağlayan Mixin."""

    def _init_context_menu(self):
        """Sağ tık bağlam menüsünü ve alt menülerini oluşturur."""
        menu_opts = {
            "tearoff": 0,
            "background": "#40496D",
            "foreground": "white",
            "activebackground": "#2B6EBB",
            "activeforeground": "white",
            "font": ("Segoe UI", 13),
        }
        self._ctx_menu = Menu(self, **menu_opts)
        self._ctx_copy_menu = Menu(self._ctx_menu, **menu_opts)
        self._ctx_ops_menu = Menu(self._ctx_menu, **menu_opts)

    def _on_result_double_click(self, _event=None):
        """Seçili satırı yerleşik editörle veya Windows varsayılan uygulamasıyla açar; klasörse konuma gider."""
        items = self.results_panel.get_selected_items()
        if not items:
            return
        it = items[0]
        if getattr(it, "is_archive_member", False):
            if not getattr(self, "_preview_visible", False) and hasattr(self, "toggle_preview_panel"):
                self.toggle_preview_panel()
            elif hasattr(self, "preview_panel"):
                self.preview_panel.schedule_update(it, getattr(self, "_active_content_pattern", None))
            return "break"
        if it.is_folder:
            navigate_main_to_local_path(self.app, it.full_path)
            return "break"
        first_ln = it.match_lines[0].line_no if getattr(it, "match_lines", None) else None
        search_opts = getattr(self, "_active_content_opts", None)
        if not open_local_item_in_builtin_editor(
            self,
            it.full_path,
            {"name": it.name, "full_path": it.full_path},
            read_only=True,
            line_no=first_ln,
            search_opts=search_opts,
        ):
            open_local_file_with_os(self, it.full_path)
        return "break"

    def _get_menu_manager(self):
        """Gelişmiş Arama penceresi için bağlı MenuManager örneğini döndürür."""
        from ib_core.ib_menu_manager import get_menu_manager

        mgr = getattr(self, "menu_manager", None)
        if mgr is not None:
            return mgr
        app = getattr(self, "app", None)
        mgr = getattr(app, "menu_manager", None)
        if mgr is None:
            mgr = get_menu_manager(db=getattr(app, "db", None) if app is not None else None)
        self.menu_manager = mgr
        return mgr

    def _open_os_file(self, path):
        """Seçili yerel dosyayı işletim sisteminin varsayılan uygulamasıyla açar."""
        open_local_file_with_os(self, path)

    def _show_results_context_menu(self, event):
        """Sonuç tablosunda sağ tıklanan satır(lar)a göre MenuBuilder dinamik bağlam menüsünü açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        tree = self.results_panel.tree
        row_id = tree.identify_row(event.y)
        if row_id and row_id not in tree.selection():
            tree.selection_set(row_id)

        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return

        first = selected[0]
        sel_cnt = len(selected)
        has_archive = any(getattr(it, "is_archive_member", False) for it in selected)
        is_single_archive = sel_cnt == 1 and bool(getattr(first, "is_archive_member", False))
        is_single_local_file = sel_cnt == 1 and not first.is_folder and not is_single_archive
        first_ln = first.match_lines[0].line_no if (is_single_local_file and getattr(first, "match_lines", None)) else None

        mgr = self._get_menu_manager()
        register_subscreens_catalog(mgr.catalog)
        ctx = MenuContext(
            extra={
                "first": first,
                "sel_cnt": sel_cnt,
                "has_archive": has_archive,
                "has_folder": any(it.is_folder for it in selected),
                "is_single_archive": is_single_archive,
                "is_single_local_file": is_single_local_file,
                "first_ln": first_ln,
            }
        )
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "advanced_search", "results_ctx", ctx=ctx, theme_dict=get_theme()
        )
        if menu is None:
            return
        self._ctx_menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _convert_docx_to_udf(self, docx_path):
        """Arama sonuçlarından seçilen .docx dosyasını UDF (.udf) biçimine dönüştürür."""
        from ib_ui.viewers.ib_udf_viewer_helpers import convert_docx_path_to_udf_ui

        convert_docx_path_to_udf_ui(self, docx_path)

    def _convert_udf_to_pdf(self, udf_path):
        """Arama sonuçlarından seçilen .udf dosyasını doğrudan aranabilir PDF olarak kaydeder."""
        from ib_ui.viewers.ib_udf_viewer_helpers import convert_udf_path_to_pdf_ui

        target = convert_udf_path_to_pdf_ui(self, udf_path)
        if target and hasattr(self, "set_footer_status"):
            self.set_footer_status(f"📕 PDF olarak kaydedildi: {os.path.basename(target)}")
        return target

    def _open_in_code_viewer(self, item, line_no=None, search_opts=None):
        """Düz metin/kod dosyasını yerleşik PyEditorDialog salt-okunur görünümünde açar ve arama kelimesini vurgular."""
        from ib_editor.ib_py_editor_dialog import PyEditorDialog
        dlg = PyEditorDialog(self, item.full_path, {"name": item.name, "full_path": item.full_path}, read_only=True, source_context="local")
        active_opts = search_opts if search_opts is not None else getattr(self, "_active_content_opts", None)
        has_q = bool(active_opts and getattr(active_opts, "query", "") and not getattr(active_opts, "invert_match", False))
        if has_q or line_no is not None:
            self.after(140, lambda d=dlg, so=active_opts, ln=line_no: apply_search_highlight_to_editor(d, so, ln))

    def action_open_at_line(self, item, line_no=None):
        """Seçili dosyayı uzantısına uygun editörde (varsa arama vurgusu ve hedef satırda) açar."""
        if item is None or item.is_folder or getattr(item, "is_archive_member", False):
            return
        search_opts = getattr(self, "_active_content_opts", None)
        if not open_local_item_in_builtin_editor(
            self,
            item.full_path,
            {"name": item.name, "full_path": item.full_path},
            read_only=None,
            line_no=line_no,
            search_opts=search_opts,
        ):
            ext = os.path.splitext(item.name)[1].lower()
            if ext in TEXT_EXTS:
                self._open_in_code_viewer(item, line_no=line_no, search_opts=search_opts)
            else:
                open_local_file_with_os(self, item.full_path)

    def action_preview_item(self, item):
        """Ön izleme bölmesini açar ve verilen öğeyi ön izlemeye yükler."""
        if not getattr(self, "_preview_visible", False) and hasattr(self, "toggle_preview_panel"):
            self.toggle_preview_panel()
        if hasattr(self, "preview_panel"):
            self.preview_panel.schedule_update(item, getattr(self, "_active_content_pattern", None))

    def action_extract_zip_member(self, item):
        """Seçili ZIP arşiv üyesini kullanıcının seçtiği hedef klasöre çıkarır."""
        if not getattr(item, "is_archive_member", False):
            return
        dest_dir = filedialog.askdirectory(title="Arşiv Üyesinin Çıkarılacağı Klasörü Seçin", parent=self)
        if not dest_dir:
            return
        raw, err = read_zip_member_bytes(item.archive_path, item.member_name, max_bytes=50 * 1024 * 1024)
        if raw is None:
            messagebox.showerror("Çıkarma Hatası", f"Arşiv üyesi okunamadı:\n{err}", parent=self)
            return
        out_name = os.path.basename(item.member_name.replace("/", "\\")) or "extracted_file"
        out_path = os.path.join(dest_dir, out_name)
        try:
            with open(out_path, "wb") as fh:
                fh.write(raw)
            self.set_footer_status(f"📤 Çıkarıldı: {out_name}")
        except OSError as exc:
            messagebox.showerror("Çıkarma Hatası", f"Dosya yazılamadı:\n{exc}", parent=self)

    def action_show_backup_versions(self, item=None):
        """Seçili dosya için Intelligent Backup Yedek Versiyonları penceresini açar."""
        if item is None:
            sel = self.results_panel.get_selected_items()
            if not sel:
                return
            item = sel[0]
        db = getattr(self.app, "db", None)
        if db is None:
            return
        RestoreVersionDialog(self, db, initial_file_filter=item.name)

    def action_collect_to_folder(self, preserve_tree=False):
        """Seçili arama sonuçlarını hedef klasöre düz veya klasör yapısını koruyarak kopyalar."""
        selected = [it for it in self.results_panel.get_selected_items() if not it.is_folder and not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        title = "Klasör Yapısını Koruyarak Kopyala" if preserve_tree else "Seçilen Dosyaları Tek Klasöre Topla"
        dest_dir = filedialog.askdirectory(title=title, parent=self)
        if not dest_dir or not os.path.isdir(dest_dir):
            return

        copied = 0
        errors = []
        for it in selected:
            if not os.path.isfile(it.full_path):
                continue
            if preserve_tree:
                rel_sub = it.rel_path.replace("/", "\\").lstrip("\\")
                dst_path = os.path.join(dest_dir, rel_sub)
                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
            else:
                dst_path = os.path.join(dest_dir, it.name)
                if os.path.exists(dst_path):
                    stem, ext = os.path.splitext(it.name)
                    idx = 2
                    while os.path.exists(dst_path):
                        dst_path = os.path.join(dest_dir, f"{stem}_{idx}{ext}")
                        idx += 1
            path_ok, path_err = validate_windows_path_length(dst_path)
            if not path_ok:
                errors.append(f"{it.name}: {path_err}")
                continue
            try:
                shutil.copy2(it.full_path, dst_path)
                copied += 1
            except OSError as exc:
                errors.append(f"{it.name}: {exc}")

        self.set_footer_status(f"📦 {copied} dosya hedefe toplandı")
        if errors:
            messagebox.showerror("Kopyalama Hatası", "\n".join(errors[:10]), parent=self)

    def action_find_duplicates(self):
        """Mevcut arama sonuçlarındaki yerel dosyalar arasında SHA-256 ile kopya (duplicate) analizi yapar."""
        items = [it for it in self.results_panel.get_all_items() if not it.is_folder and not getattr(it, "is_archive_member", False)]
        if len(items) < 2:
            messagebox.showinfo("Kopya Analizi", "Kopya karşılaştırması için listede en az 2 dosya olmalıdır.", parent=self)
            return
        paths = [it.full_path for it in items]
        self.results_panel.dup_btn.configure(state="disabled")
        self.set_footer_status("♊ Kopya dosyalar analiz ediliyor...")

        def _dup_worker():
            dup_groups, wasted = find_duplicates_in_paths(paths)
            def _apply():
                if not self.winfo_exists():
                    return
                self.results_panel.dup_btn.configure(state="normal")
                self.results_panel.apply_duplicate_groups(dup_groups)
                if dup_groups:
                    total_dups = sum(len(g[1]) for g in dup_groups)
                    w_str = MTPService.format_file_size(wasted)
                    self.set_footer_status(f"♊ {len(dup_groups)} grupta {total_dups} kopya ({w_str} tasarruf)")
                else:
                    self.set_footer_status("✓ Sonuçlarda kopya dosya bulunamadı")
            self.after(0, _apply)

        threading.Thread(target=_dup_worker, daemon=True).start()

    def action_go_to_location(self, new_tab=False):
        """Seçili ilk sonucun klasörüne ana pencerede (mevcut veya yeni sekmede) gider."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        it = selected[0]
        if not navigate_main_to_local_path(self.app, it.full_path, open_new_tab=new_tab):
            messagebox.showwarning("Konum Bulunamadı", f"Ana pencerede hedef sürücü veya klasör açılamadı:\n{it.full_path}", parent=self)

    def action_reveal_in_explorer(self):
        """Seçili öğeyi Windows Dosya Gezgini'nde seçili olarak gösterir."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        if not reveal_in_explorer(selected[0].full_path):
            messagebox.showwarning("Açılamadı", f"Öğe Windows Gezgini'nde gösterilemedi:\n{selected[0].full_path}", parent=self)

    def action_feed_to_listbox(self, selected_only=False):
        """Arama sonuçlarını ana penceredeki gezgin listesine sanal sekme (Feed to Listbox) olarak aktarır."""
        items = self.results_panel.get_selected_items() if (selected_only and self.results_panel.get_selected_items()) else self.results_panel.get_all_items()
        if not items:
            messagebox.showinfo("Sonuç Yok", "Listeye aktarılacak sonuç bulunamadı.", parent=self)
            return
        root_lbl = self.filters_panel._clean_folder_display(self.filters_panel.folder_var.get())
        mask_lbl = self.filters_panel.mask_var.get().strip() or "*.*"
        if not feed_results_to_main_listbox(self.app, items, root_label=root_lbl, mask_label=mask_lbl):
            messagebox.showwarning("Aktarılamadı", "Sonuçlar ana pencere sekmesine aktarılamadı.", parent=self)

    def action_add_selected_to_profile(self):
        """Gelişmiş Arama sonuçlarında seçili öğeleri klasör bazlı kurallarla yedekleme profiline ekler."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        open_profile_dialog_for_selected_items(self.app, selected, dialog_parent=self)

    def action_copy_to_clipboard(self, mode="full"):
        """Seçili (veya odaklı) öğelerin tam yolunu, adını veya klasör yolunu panoya kopyalar."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        if mode == "name":
            lines = [it.name for it in selected]
        elif mode == "dir":
            lines = [it.parent_dir for it in selected]
        else:
            lines = [it.full_path for it in selected]
        text = "\n".join(lines)
        self.clipboard_clear()
        self.clipboard_append(text)
        self.set_footer_status(f"📋 {len(lines)} yol panoya kopyalandı")

    @staticmethod
    def _validate_new_name(name):
        """Windows kurallarına göre yeni dosya/klasör adını doğrular."""
        cleaned = str(name or "").strip()
        if not cleaned or cleaned in (".", ".."):
            return False, "Geçersiz isim."
        if re.search(r'[<>:"/\\|?*]', cleaned) or any(ord(c) < 32 for c in cleaned):
            return False, 'İsim şu karakterleri içeremez: < > : " / \\ | ? *'
        if cleaned.endswith(".") or is_windows_reserved_name(cleaned):
            return False, "Geçersiz veya sistem tarafından ayrılmış isim."
        return True, cleaned

    def action_rename_selected(self):
        """Seçili tek dosya veya klasörü yeniden adlandırır ve sonuç listesini günceller."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if len(selected) != 1:
            return
        it = selected[0]
        if hasattr(self.app, "_ask_text_input"):
            entered = self.app._ask_text_input(
                "✏️ Yeniden Adlandır",
                "Yeni klasör adı:" if it.is_folder else "Yeni dosya adı:",
                initial_value=it.name,
                select_stem=(not it.is_folder),
            )
        else:
            return
        if entered is None:
            return
        ok, new_name = self._validate_new_name(entered)
        if not ok:
            messagebox.showwarning("Geçersiz İsim", new_name, parent=self)
            return
        if new_name == it.name:
            return
        new_path = os.path.join(it.parent_dir, new_name)
        path_ok, path_err = validate_windows_path_length(new_path)
        if not path_ok:
            messagebox.showwarning("Yol Çok Uzun", path_err, parent=self)
            return
        if new_name.lower() != it.name.lower() and os.path.exists(new_path):
            messagebox.showwarning("Ad Çakışması", f"'{new_name}' zaten mevcut.", parent=self)
            return
        try:
            os.rename(it.full_path, new_path)
            _logger.info("AUDIT SEARCH RENAME: '%s' -> '%s'", it.full_path, new_path)
            self.results_panel.update_renamed_path(it.full_path, new_path)
            self.set_footer_status(f"✏️ Yeniden adlandırıldı: {new_name}")
        except OSError as exc:
            messagebox.showerror("Hata", f"Yeniden adlandırılamadı:\n{exc}", parent=self)

    def action_copy_or_move(self, move=False):
        """Seçili dosyaları kullanıcının seçtiği hedef klasöre güvenli biçimde kopyalar veya taşır."""
        selected = [it for it in self.results_panel.get_selected_items() if not it.is_folder]
        if not selected:
            return
        title = "Taşınacak Hedef Klasörü Seçin" if move else "Kopyalanacak Hedef Klasörü Seçin"
        target_dir = filedialog.askdirectory(title=title, parent=self)
        if not target_dir or not os.path.isdir(target_dir):
            return

        done = 0
        moved_paths = []
        errors = []
        for it in selected:
            dst = os.path.join(target_dir, it.name)
            if os.path.normcase(os.path.abspath(it.full_path)) == os.path.normcase(os.path.abspath(dst)):
                continue
            path_ok, path_err = validate_windows_path_length(dst)
            if not path_ok:
                errors.append(f"{it.name}: {path_err}")
                continue
            try:
                if move:
                    shutil.move(it.full_path, dst)
                    moved_paths.append(it.full_path)
                else:
                    shutil.copy2(it.full_path, dst)
                done += 1
            except OSError as exc:
                errors.append(f"{it.name}: {exc}")

        if moved_paths:
            self.results_panel.remove_paths(moved_paths)
        verb = "taşındı" if move else "kopyalandı"
        self.set_footer_status(f"✅ {done} dosya {verb}")
        if errors:
            messagebox.showerror("İşlem Hatası", "\n".join(errors[:10]), parent=self)

    def action_delete_selected(self):
        """Seçili dosyaları kullanıcı onayıyla Geri Dönüşüm Kutusu'na gönderir."""
        selected = [it for it in self.results_panel.get_selected_items() if not it.is_folder]
        if not selected:
            return
        msg = f"Seçilen {len(selected)} dosyayı Geri Dönüşüm Kutusu'na göndermek istiyor musunuz?"
        if not messagebox.askyesno("Silme Onayı", msg, icon="warning", parent=self):
            return

        removed = []
        errors = []
        for it in selected:
            try:
                if os.path.isfile(it.full_path):
                    if not send_to_recycle_bin(it.full_path):
                        os.remove(it.full_path)
                    _logger.info("AUDIT SEARCH DELETE: '%s'", it.full_path)
                    removed.append(it.full_path)
            except OSError as exc:
                errors.append(f"{it.name}: {exc}")

        if removed:
            self.results_panel.remove_paths(removed)
        self.set_footer_status(f"🗑️ {len(removed)} dosya silindi")
        if errors:
            messagebox.showerror("Silme Hatası", "\n".join(errors[:10]), parent=self)

    def action_compress_selected(self):
        """Seçili dosya ve klasörleri tek bir ZIP arşivine sıkıştırır."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        zip_path = filedialog.asksaveasfilename(
            title="ZIP Dosyasını Kaydet",
            defaultextension=".zip",
            filetypes=[("ZIP Arşivi", "*.zip")],
            initialdir=selected[0].parent_dir,
            initialfile="arama_sonuclari.zip",
            parent=self,
        )
        if not zip_path:
            return
        try:
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for it in selected:
                    if it.is_folder and os.path.isdir(it.full_path):
                        base_parent = os.path.dirname(it.full_path)
                        for root_d, _dirs, files in os.walk(it.full_path):
                            for fn in files:
                                fp = os.path.join(root_d, fn)
                                zf.write(fp, os.path.relpath(fp, base_parent))
                    elif os.path.isfile(it.full_path):
                        zf.write(it.full_path, it.name)
            self.set_footer_status(f"🗜️ ZIP oluşturuldu: {os.path.basename(zip_path)}")
        except OSError as exc:
            messagebox.showerror("ZIP Hatası", f"Arşiv oluşturulamadı:\n{exc}", parent=self)

    def action_show_properties(self):
        """Seçili sonuç öğeleri için boyut, tarih, tür ve tam yol bilgileriyle canlı FolderPropertiesDialog penceresini açar."""
        selected = [it for it in self.results_panel.get_selected_items() if not getattr(it, "is_archive_member", False)]
        if not selected:
            return
        parent_dirs = {
            os.path.normcase(os.path.normpath(it.parent_dir))
            for it in selected
            if getattr(it, "parent_dir", "")
        }
        single_dir = len(parent_dirs) == 1
        base_dir = selected[0].parent_dir if single_dir else ""
        prop_items = []
        for it in selected:
            mtime_ts = getattr(it, "mtime_ts", None)
            date_str = getattr(it, "date_display", "-") or "-"
            if mtime_ts is not None:
                try:
                    ts_val = float(mtime_ts)
                    if ts_val > 0:
                        date_str = datetime.fromtimestamp(ts_val).strftime("%Y-%m-%d %H:%M")
                except (OSError, OverflowError, TypeError, ValueError):
                    pass
            rel_path = it.name if single_dir else (getattr(it, "rel_path", "") or getattr(it, "full_path", "") or it.name)
            prop_items.append({
                "name": it.name,
                "is_folder": bool(it.is_folder),
                "full_path": getattr(it, "full_path", "") or "",
                "rel_path": rel_path,
                "size_bytes": int(getattr(it, "size_bytes", 0) or 0),
                "mtime_ts": mtime_ts,
                "date": date_str,
                "type": getattr(it, "file_type", "") or "",
            })
        FolderPropertiesDialog(self, self.app, prop_items, parent_parts_override=[], base_local_path_override=base_dir)
