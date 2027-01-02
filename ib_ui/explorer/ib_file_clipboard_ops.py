"""Ana ekran için Windows panosu uyumlu dosya/klasör Kopyala (Ctrl+C), Kes (Ctrl+X) ve Yapıştır (Ctrl+V) Mixin'i."""

import os
import shutil
import tkinter as tk
from threading import Thread
from tkinter import messagebox
from typing import Any, List, Optional, Tuple

from ib_core.ib_file_clipboard import (
    clear_clipboard,
    clear_clipboard_if_matches,
    format_clipboard_paste_label,
    get_clipboard_files,
    has_clipboard_files,
    set_clipboard_files,
)
from ib_core.ib_logger import get_logger
from ib_core.ib_safety_utils import is_circular_backup_path

_logger = get_logger("ib_file_clipboard_ops")


class MobileExplorerClipboardOpsMixin:
    """Yerel disk ve USB klasörlerinde dosya/klasör için Windows panosu tabanlı Kopyala, Kes ve Yapıştır işlemleri."""

    def _resolve_tree_parts_local_dir(self, tree_parts: Optional[List[str]]) -> Optional[str]:
        """Sol klasör ağacı yol parçalarını yerel/USB dizin yoluna çözer; MTP cihazıysa None döndürür."""
        dev = getattr(self, "current_device", None)
        if not dev or not tree_parts:
            return None
        dev_type = str(dev.get("type") or "").upper()
        if dev_type not in ("DISK", "USB"):
            return None
        drive_root = str(dev.get("path") or "").strip()
        if not drive_root:
            return None
        norm_root = os.path.normpath(drive_root)
        if len(norm_root) == 2 and norm_root.endswith(":"):
            norm_root += "\\"
        root_drive = os.path.splitdrive(norm_root)[0].upper()
        sub_parts: List[str] = []
        for idx, part in enumerate(tree_parts):
            p_txt = str(part or "").strip().strip("\\/")
            if not p_txt:
                continue
            if idx == 0:
                if (
                    os.path.normcase(p_txt) == os.path.normcase(str(dev.get("name") or "").strip())
                    or (root_drive and root_drive in p_txt.upper())
                ):
                    continue
            sub_parts.append(p_txt)
        candidate = os.path.normpath(os.path.join(norm_root, *sub_parts)) if sub_parts else norm_root
        if os.path.isdir(candidate):
            return candidate
        shell_obj = getattr(self, "shell", None)
        if shell_obj is not None:
            try:
                from ib_core.ib_mtp_service import MTPService

                folder_obj = MTPService.resolve_folder_object(shell_obj, dev, list(tree_parts))
                raw_path = getattr(getattr(folder_obj, "Self", None), "Path", "")
                if raw_path and not str(raw_path).startswith("::") and os.path.isdir(raw_path):
                    return os.path.normpath(raw_path)
            except Exception:
                pass
        return None

    def _get_selected_local_clipboard_paths(self, selected_items: Optional[List[Any]] = None) -> List[str]:
        """Sağ tablodaki seçili dosya ve klasörlerin geçerli yerel/USB yollarını döndürür."""
        items = (
            selected_items
            if selected_items is not None
            else (self.get_selected_right_panel_items() if hasattr(self, "get_selected_right_panel_items") else [])
        )
        if not items:
            return []
        local_dir = self._get_current_local_dir()
        paths: List[str] = []
        seen = set()
        for it in items:
            if not isinstance(it, dict) or it.get("is_parent_nav"):
                continue
            fp = self._resolve_local_item_path(it, local_dir)
            if not fp or str(fp).startswith("::") or not os.path.exists(fp):
                continue
            norm_p = os.path.normpath(fp)
            key = os.path.normcase(norm_p)
            if key not in seen:
                seen.add(key)
                paths.append(norm_p)
        return paths

    def can_clipboard_copy_cut_selection(self, selected_items: Optional[List[Any]] = None) -> bool:
        """Seçimde panoya kopyalanabilecek veya kesilebilecek en az bir yerel dosya/klasör varsa True döndürür."""
        return bool(self._get_selected_local_clipboard_paths(selected_items=selected_items))

    def can_clipboard_paste_into_dir(self, target_dir: Optional[str] = None) -> Tuple[bool, int, bool]:
        """Hedef klasör yerel/USB ise ve Windows panosunda dosya/klasör varsa (True, adet, is_cut) döndürür."""
        dest = os.path.normpath(target_dir) if target_dir else self._get_current_local_dir()
        if not dest or not os.path.isdir(dest):
            return False, 0, False
        cnt, is_cut = has_clipboard_files()
        return (cnt > 0), cnt, is_cut

    def get_clipboard_paste_label(self, target_dir: Optional[str] = None) -> str:
        """Panodaki dosya/klasör sayısına ve adına göre 'Yapıştır (...)' menü etiketini döndürür."""
        dest = os.path.normpath(target_dir) if target_dir else self._get_current_local_dir()
        if not dest or not os.path.isdir(dest):
            return "📥 Yapıştır"
        paths, is_cut = get_clipboard_files()
        return format_clipboard_paste_label(paths, is_cut=is_cut)

    @staticmethod
    def _build_unique_clipboard_copy_path(dest_dir: str, name: str, is_dir: bool) -> str:
        """Aynı klasöre kopyalamada dosya veya klasör adı çakışmasını ' - Kopya' sonekiyle çözer."""
        if is_dir:
            base, ext = name, ""
        else:
            base, ext = os.path.splitext(name)
        candidate = os.path.join(dest_dir, f"{base} - Kopya{ext}")
        idx = 2
        while os.path.exists(candidate):
            candidate = os.path.join(dest_dir, f"{base} - Kopya ({idx}){ext}")
            idx += 1
        return candidate

    def _transfer_selection_to_clipboard(self, is_cut: bool) -> bool:
        """Sağ tablodaki seçili yerel dosya ve klasörleri Windows panosuna Kopyala veya Kes olarak yazar."""
        paths = self._get_selected_local_clipboard_paths()
        if not paths:
            if hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Pano kopyalama/kesme şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            return False
        ok, err = set_clipboard_files(paths, is_cut=is_cut)
        if not ok:
            messagebox.showwarning("Pano Hatası", err or "Öğeler panoya kopyalanamadı.", parent=self)
            return False
        if hasattr(self, "refresh_clipboard_indicator"):
            self.refresh_clipboard_indicator(force=True)
        if hasattr(self, "set_status_text"):
            if is_cut:
                self.set_status_text(f"✂️ Kesildi (Panoda): {len(paths)} öğe")
            else:
                self.set_status_text(f"📋 Panoya kopyalandı: {len(paths)} öğe")
        return True

    def copy_selected_to_clipboard(self, _event: Any = None) -> str:
        """Sağ tablodaki seçili dosya ve klasörleri Windows panosuna kopyalar (Ctrl+C)."""
        self._transfer_selection_to_clipboard(is_cut=False)
        return "break"

    def cut_selected_to_clipboard(self, _event: Any = None) -> str:
        """Sağ tablodaki seçili dosya ve klasörleri Windows panosuna keser (Ctrl+X)."""
        self._transfer_selection_to_clipboard(is_cut=True)
        return "break"

    def copy_or_cut_tree_folder_to_clipboard(self, tree_parts: List[str], is_cut: bool = False) -> bool:
        """Sol klasör ağacında belirtilen yerel/USB klasörü Windows panosuna kopyalar veya keser."""
        local_dir = self._resolve_tree_parts_local_dir(tree_parts)
        if not local_dir or not os.path.isdir(local_dir):
            if hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Pano kopyalama/kesme şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            return False
        ok, err = set_clipboard_files([local_dir], is_cut=is_cut)
        if not ok:
            messagebox.showwarning("Pano Hatası", err or "Klasör panoya eklenemedi.", parent=self)
            return False
        folder_name = os.path.basename(local_dir.rstrip("\\/")) or local_dir
        if hasattr(self, "refresh_clipboard_indicator"):
            self.refresh_clipboard_indicator(force=True)
        if hasattr(self, "set_status_text"):
            icon = "✂️" if is_cut else "📋"
            verb = "Kesildi (Panoda)" if is_cut else "Panoya kopyalandı"
            self.set_status_text(f"{icon} {verb}: {folder_name}")
        return True

    def _get_selected_tree_parts(self) -> Optional[List[str]]:
        """Sol klasör ağacında aktif olarak seçili düğümün yol parçalarını döndürür."""
        tree = getattr(self, "folder_tree", None)
        if tree is None:
            return None
        sel = tree.selection()
        if not sel:
            return None
        return self.get_folder_path_from_tree(sel[0])

    def copy_selected_tree_folder_to_clipboard(self, _event: Any = None) -> str:
        """Sol klasör ağacında seçili klasörü Windows panosuna kopyalar (Ctrl+C)."""
        parts = self._get_selected_tree_parts()
        if parts:
            self.copy_or_cut_tree_folder_to_clipboard(parts, is_cut=False)
        return "break"

    def cut_selected_tree_folder_to_clipboard(self, _event: Any = None) -> str:
        """Sol klasör ağacında seçili klasörü Windows panosuna keser (Ctrl+X)."""
        parts = self._get_selected_tree_parts()
        if parts:
            self.copy_or_cut_tree_folder_to_clipboard(parts, is_cut=True)
        return "break"

    def paste_from_clipboard(self, target_dir: Optional[str] = None) -> bool:
        """Windows panosundaki dosya ve klasörleri belirtilen veya aktif yerel/USB klasöre yapıştırır."""
        if getattr(self, "_active_bg_ops", 0) > 0:
            messagebox.showwarning(
                "İşlem Devam Ediyor",
                "Devam eden bir dosya aktarımı veya sıkıştırma işlemi var.\n"
                "Lütfen mevcut işlemin tamamlanmasını bekleyin.",
                parent=self,
            )
            return False
        dest_dir = os.path.normpath(target_dir) if target_dir else self._get_current_local_dir()
        if not dest_dir or not os.path.isdir(dest_dir):
            if hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Dosya yapıştırma şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            return False

        src_paths, is_cut = get_clipboard_files()
        if not src_paths:
            return False

        plan: List[Tuple[str, str, str, bool]] = []
        circular_skipped: List[str] = []
        for src_p in src_paths:
            if not os.path.exists(src_p):
                continue
            is_dir = os.path.isdir(src_p)
            name = os.path.basename(src_p.rstrip("\\/")) or src_p
            if is_dir and is_circular_backup_path(src_p, dest_dir):
                circular_skipped.append(name)
                continue
            same_dir = os.path.normcase(os.path.dirname(src_p)) == os.path.normcase(dest_dir)
            if is_cut and same_dir:
                continue
            if not is_cut and same_dir:
                dst_p = self._build_unique_clipboard_copy_path(dest_dir, name, is_dir=is_dir)
            else:
                dst_p = os.path.join(dest_dir, name)
                if os.path.exists(dst_p):
                    if is_dir:
                        msg = (
                            f"Hedefte '{name}' klasörü zaten mevcut.\n\n"
                            "İçerikleri birleştirilip çakışan dosyaların üzerine yazılsın mı?"
                        )
                    else:
                        msg = f"Hedefte '{name}' dosyası zaten mevcut.\n\nÜzerine yazılsın mı?"
                    if not messagebox.askyesno("Öğe Mevcut", msg, parent=self):
                        continue
            plan.append((src_p, dst_p, name, is_dir))

        if circular_skipped:
            messagebox.showwarning(
                "Döngüsel Yapıştırma Engellendi",
                "Bir klasör kendi içine veya alt klasörüne kopyalanamaz/taşınamaz:\n\n"
                + "\n".join(f"• {nm}" for nm in circular_skipped[:8]),
                parent=self,
            )
        if not plan:
            return False

        action_label = "Taşınıyor" if is_cut else "Yapıştırılıyor"
        self._active_bg_ops = getattr(self, "_active_bg_ops", 0) + 1
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"⏳ {action_label}: {len(plan)} öğe...")

        def _worker() -> None:
            ok_count = 0
            errors: List[str] = []
            moved_paths: List[str] = []
            for src_p, dst_p, name, is_dir in plan:
                try:
                    if is_cut:
                        if os.path.exists(dst_p):
                            if is_dir and os.path.isdir(dst_p):
                                shutil.copytree(src_p, dst_p, dirs_exist_ok=True)
                                shutil.rmtree(src_p)
                            else:
                                if os.path.isfile(dst_p) or os.path.islink(dst_p):
                                    os.remove(dst_p)
                                shutil.move(src_p, dst_p)
                        else:
                            shutil.move(src_p, dst_p)
                        moved_paths.append(src_p)
                    else:
                        if is_dir:
                            shutil.copytree(src_p, dst_p, dirs_exist_ok=True)
                        else:
                            shutil.copy2(src_p, dst_p)
                    ok_count += 1
                except Exception as exc:
                    errors.append(f"{name}: {exc}")
            self.after(
                0,
                lambda: self._on_clipboard_paste_finished(is_cut, dest_dir, ok_count, errors, moved_paths),
            )

        Thread(target=_worker, daemon=True).start()
        return True

    def _on_clipboard_paste_finished(
        self,
        is_cut: bool,
        dest_dir: str,
        ok_count: int,
        errors: List[str],
        moved_paths: List[str],
    ) -> None:
        """Arka plan pano yapıştırma/taşıma işlemi tamamlandığında panoyu, arayüzü ve durum çubuğunu günceller."""
        self._active_bg_ops = max(0, getattr(self, "_active_bg_ops", 0) - 1)
        if is_cut and moved_paths:
            clear_clipboard_if_matches(moved_paths)
        if hasattr(self, "refresh_clipboard_indicator"):
            self.refresh_clipboard_indicator(force=True)
        if hasattr(self, "_refresh_after_file_op"):
            self._refresh_after_file_op()
        verb = "taşındı" if is_cut else "yapıştırıldı"
        icon = "✂️" if is_cut else "📥"
        _logger.info(
            "AUDIT CLIPBOARD_%s: %d öğe -> '%s' (hata=%d)",
            "MOVE" if is_cut else "PASTE",
            ok_count,
            dest_dir,
            len(errors),
        )
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"{icon} {ok_count} öğe {verb}")
        if errors:
            messagebox.showerror(
                "Yapıştırma Hatası",
                f"{ok_count} öğe {verb}, ancak bazı hatalar oluştu:\n\n" + "\n".join(errors[:10]),
                parent=self,
            )

    def handle_ctrl_v_shortcut(self, event: Any = None) -> str:
        """Panoda dosya/klasör varsa yapıştırır, yoksa mevcut 'Panodaki Yola Git' davranışını çalıştırır."""
        cnt, _is_cut = has_clipboard_files()
        if cnt > 0:
            if self._get_current_local_dir():
                self.paste_from_clipboard()
            elif hasattr(self, "set_status_text"):
                self.set_status_text(
                    "ℹ️ Dosya yapıştırma şimdilik yalnızca yerel disk ve USB klasörlerinde desteklenir."
                )
            return "break"
        return self.paste_path_from_clipboard(event)

    @staticmethod
    def _is_text_input_widget(widget: Any) -> bool:
        """Verilen bileşenin metin giriş kutusu (Entry/Text/Spinbox/Combobox) olup olmadığını döndürür."""
        if widget is None:
            return False
        try:
            cls_name = str(widget.winfo_class() or "")
        except Exception:
            return False
        return cls_name in ("Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox")

    def _can_handle_window_clipboard_shortcut(self, event: Any = None) -> bool:
        """Pencere geneli Ctrl+C/X/V kısayolunun dosya listesi için işlenip işlenmeyeceğini belirler."""
        target = None
        if hasattr(self, "focus_get"):
            try:
                target = self.focus_get()
            except Exception:
                target = None
        if target is None and event is not None:
            target = getattr(event, "widget", None)
        if target is not None:
            try:
                if target.winfo_toplevel() is not self:
                    return False
            except Exception:
                pass
            if self._is_text_input_widget(target):
                return False
        return True

    def handle_window_ctrl_c(self, event: Any = None) -> Optional[str]:
        """Ana pencere genelinde Ctrl+C ile seçili dosya/klasörü panoya kopyalar."""
        if not self._can_handle_window_clipboard_shortcut(event):
            return None
        if self._get_selected_local_clipboard_paths():
            return self.copy_selected_to_clipboard(event)
        parts = self._get_selected_tree_parts()
        if parts:
            self.copy_or_cut_tree_folder_to_clipboard(parts, is_cut=False)
            return "break"
        return self.copy_selected_to_clipboard(event)

    def handle_window_ctrl_x(self, event: Any = None) -> Optional[str]:
        """Ana pencere genelinde Ctrl+X ile seçili dosya/klasörü panoya keser."""
        if not self._can_handle_window_clipboard_shortcut(event):
            return None
        if self._get_selected_local_clipboard_paths():
            return self.cut_selected_to_clipboard(event)
        parts = self._get_selected_tree_parts()
        if parts:
            self.copy_or_cut_tree_folder_to_clipboard(parts, is_cut=True)
            return "break"
        return self.cut_selected_to_clipboard(event)

    def handle_window_ctrl_v(self, event: Any = None) -> Optional[str]:
        """Ana pencere genelinde Ctrl+V ile panodan yapıştırır veya klasör yoluna gider."""
        if not self._can_handle_window_clipboard_shortcut(event):
            return None
        return self.handle_ctrl_v_shortcut(event)

    def setup_clipboard_indicator(self) -> None:
        """Akıllı pano rozetini kurar, izlemeyi başlatır ve pencere geneli Ctrl+C/X/V kısayollarını bağlar."""
        from ib_ui.explorer.ib_clipboard_indicator import ClipboardIndicatorController

        self._clipboard_indicator = ClipboardIndicatorController(self)
        self._clipboard_indicator.start_watching()
        self.bind("<Control-c>", self.handle_window_ctrl_c)
        self.bind("<Control-C>", self.handle_window_ctrl_c)
        self.bind("<Control-x>", self.handle_window_ctrl_x)
        self.bind("<Control-X>", self.handle_window_ctrl_x)
        self.bind("<Control-v>", self.handle_window_ctrl_v)
        self.bind("<Control-V>", self.handle_window_ctrl_v)

    def refresh_clipboard_indicator(self, force: bool = True) -> None:
        """Akıllı pano rozetini isteğe bağlı zorlamalı olarak yeniler."""
        ind = getattr(self, "_clipboard_indicator", None)
        if ind is not None:
            ind.refresh(force=force)

    def clear_clipboard_and_refresh(self) -> bool:
        """Windows panosunu temizler, rozeti gizler ve durum çubuğunu günceller."""
        ok = clear_clipboard()
        self.refresh_clipboard_indicator(force=True)
        if ok and hasattr(self, "set_status_text"):
            self.set_status_text("🧹 Pano temizlendi")
        return ok

    def shutdown_clipboard_indicator(self) -> None:
        """Uygulama kapanırken pano izleme zamanlayıcısını ve açık pano listesi penceresini kapatır."""
        ind = getattr(self, "_clipboard_indicator", None)
        if ind is not None:
            ind.stop()

    def show_empty_file_list_context_menu(self, event: Any) -> str:
        """Dosya listesinde boş alana veya üst klasör satırına sağ tıklandığında Yapıştır/Yenile menüsünü açar."""
        old_menu = getattr(self, "_empty_ctx_menu", None)
        if old_menu is not None:
            try:
                old_menu.destroy()
            except tk.TclError:
                pass
            self._empty_ctx_menu = None

        menu_opts = {
            "tearoff": 0,
            "background": "#232730",
            "foreground": "#e6edf3",
            "activebackground": "#1f538d",
            "activeforeground": "#ffffff",
            "font": ("Segoe UI", 11),
        }
        try:
            from ib_core.ib_menu_manager import get_menu_manager
            from ib_ui.explorer.ib_theme import get_theme

            menu_opts.update(get_menu_manager().get_menu_style(theme_dict=get_theme()))
        except Exception:
            pass

        menu = tk.Menu(self, **menu_opts)
        can_paste, _cnt, _is_cut = self.can_clipboard_paste_into_dir()
        if can_paste:
            lbl = self.get_clipboard_paste_label()
            menu.add_command(label=lbl, accelerator="Ctrl+V", command=self.paste_from_clipboard)
            menu.add_separator()
        if hasattr(self, "refresh_current_folder"):
            menu.add_command(label="🔄 Klasörü Yenile", accelerator="F5", command=self.refresh_current_folder)
        self._empty_ctx_menu = menu
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass
        return "break"
