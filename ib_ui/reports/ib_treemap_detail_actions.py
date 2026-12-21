"""İnteraktif TreeMap detay penceresi için dosya açma, sağ tık menüsü ve CSV dışa aktarım modülü."""

import csv
import os
import re
import tkinter as tk
from tkinter import filedialog
from typing import Any, Dict, List, Sequence

from ib_core.ib_format_utils import format_number_tr
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_properties_export import PropertiesExporter
from ib_core.ib_safety_utils import reveal_in_explorer
from ib_ui.explorer.ib_theme import get_color
from ib_ui.reports.ib_treemap_detail_views import VIEW_EXTENSIONS, VIEW_FILES, VIEW_FOLDERS
from ib_ui.search.ib_src_feed_bridge import (
    navigate_main_to_local_path,
    open_local_file_with_os,
    open_local_item_in_builtin_editor,
)


def format_sim_status(sim_matched: Any) -> str:
    """Yedekleme simülasyon eşleşme değerini tabloda gösterilecek kısa durum metnine çevirir."""
    if sim_matched is True:
        return "✅ Dahil"
    if sim_matched is False:
        return "⛔ Hariç"
    return "-"


def build_exclude_mask_for_row(view_mode: str, rec: Dict[str, Any]) -> str:
    """Aktif görünümdeki satır için yedekleme hariç tutma maskesi örneği üretir."""
    if view_mode == VIEW_FOLDERS:
        folder = str(rec.get("folder") or "").strip()
        if not folder or folder == "(Kök)":
            return ""
        return f"{folder}\\*"
    if view_mode == VIEW_EXTENSIONS:
        ext = str(rec.get("ext") or "").strip()
        return f"*{ext}" if ext.startswith(".") else ""
    ext = str(rec.get("ext") or "").strip()
    if ext.startswith("."):
        return f"*{ext}"
    return str(rec.get("name") or "").strip()


def resolve_folder_local_path(all_records: Sequence[Dict[str, Any]], folder_rel: str) -> str:
    """Göreli klasör yoluna karşılık gelen gerçek yerel disk klasör yolunu (varsa) çözümler."""
    target = str(folder_rel or "").replace("/", "\\").strip("\\")
    if not target:
        return ""
    if target == "(Kök)":
        for rec in all_records:
            fp = str(rec.get("full_path") or "")
            if rec.get("folder") == "(Kök)" and fp and os.path.isfile(fp):
                return os.path.dirname(fp)
        return ""

    target_prefix = target + "\\"
    target_depth = len([p for p in target.split("\\") if p])
    for rec in all_records:
        fp = str(rec.get("full_path") or "")
        if not fp:
            continue
        rec_folder = str(rec.get("folder") or "").replace("/", "\\").strip("\\")
        if rec_folder == target:
            return os.path.dirname(fp)
        if rec_folder.startswith(target_prefix):
            rec_depth = len([p for p in rec_folder.split("\\") if p])
            cur = os.path.dirname(fp)
            for _ in range(max(0, rec_depth - target_depth)):
                cur = os.path.dirname(cur)
            if cur:
                return cur
    return ""


def export_rows_to_csv(
    file_path: str,
    view_mode: str,
    rows: Sequence[Dict[str, Any]],
    box_label: str = "",
) -> int:
    """Aktif görünüm satırlarını UTF-8 BOM (Excel uyumlu) ve formül enjeksiyonu korumalı CSV'ye yazar."""
    del box_label
    with open(file_path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=";")

        def _write(cells: Sequence[Any]) -> None:
            writer.writerow([PropertiesExporter._sanitize_csv_cell(c) for c in cells])

        if view_mode == VIEW_FOLDERS:
            _write([
                "Klasör Yolu", "Toplam Dosya", "Doğrudan Dosya",
                "Toplam Boyut", "Boyut (Bayt)", "Pay %", "Baskın Uzantı",
            ])
            for r in rows:
                _write([
                    r.get("folder", ""),
                    r.get("file_count", 0),
                    r.get("direct_count", 0),
                    MTPService.format_file_size(int(r.get("size_bytes") or 0)),
                    int(r.get("size_bytes") or 0),
                    f"%{float(r.get('box_pct') or 0.0):.1f}",
                    r.get("top_ext", "-"),
                ])
        elif view_mode == VIEW_EXTENSIONS:
            _write([
                "Uzantı", "Dosya Sayısı", "Toplam Boyut",
                "Boyut (Bayt)", "Ort. Boyut", "Pay %", "En Büyük Dosya",
            ])
            for r in rows:
                _write([
                    r.get("ext", ""),
                    r.get("file_count", 0),
                    MTPService.format_file_size(int(r.get("size_bytes") or 0)),
                    int(r.get("size_bytes") or 0),
                    MTPService.format_file_size(int(r.get("avg_bytes") or 0)),
                    f"%{float(r.get('box_pct') or 0.0):.1f}",
                    r.get("max_file", "-"),
                ])
        else:
            _write([
                "Dosya Adı", "Klasör", "Klasör Toplam Boyutu", "Uzantı",
                "Boyut", "Boyut (Bayt)", "Pay %", "Tarih", "Yedekleme", "Tam Yol",
            ])
            for r in rows:
                _write([
                    r.get("name", ""),
                    r.get("folder", ""),
                    MTPService.format_file_size(int(r.get("folder_bytes") or 0)),
                    r.get("ext", ""),
                    MTPService.format_file_size(int(r.get("size_bytes") or 0)),
                    int(r.get("size_bytes") or 0),
                    f"%{float(r.get('box_pct') or 0.0):.1f}",
                    r.get("date", "-"),
                    r.get("sim_status", format_sim_status(r.get("sim_matched"))),
                    r.get("full_path") or r.get("rel_path", ""),
                ])
    return len(rows)


class TreeMapDetailActionsMixin:
    """TreeMapDetailDialog için dosya açma, konuma gitme, sağ tık menüsü ve CSV dışa aktarım aksiyonları."""

    def _open_file_record(self, rec: Dict[str, Any], force_os: bool = False) -> bool:
        """Yerel dosyayı yerleşik görüntüleyicide veya güvenlik onaylı Windows varsayılan uygulamasıyla açar."""
        full_path = str(rec.get("full_path") or "")
        if not full_path or not os.path.isfile(full_path):
            self.footer_info_lbl.configure(
                text="⚠️ Bu dosya yerel diskte değil (MTP/telefon öğeleri doğrudan açılamaz)."
            )
            return False
        if force_os:
            return open_local_file_with_os(self, full_path)
        item_info = {"name": str(rec.get("name") or ""), "full_path": full_path}
        if open_local_item_in_builtin_editor(self, full_path, item_info, read_only=True):
            return True
        return open_local_file_with_os(self, full_path)

    def _navigate_to_record(self, rec: Dict[str, Any], open_new_tab: bool = False) -> bool:
        """Seçili dosya veya klasörün konumuna ana gezgin penceresinde gider."""
        app = getattr(self, "app_ref", None)
        if self.view_mode == VIEW_FOLDERS:
            target = resolve_folder_local_path(self.all_records, str(rec.get("folder") or ""))
            sel_name = None
        else:
            target = str(rec.get("full_path") or "")
            sel_name = str(rec.get("name") or "")
        if app is not None and target and navigate_main_to_local_path(
            app, target, open_new_tab=open_new_tab, select_file_name=sel_name
        ):
            self.footer_info_lbl.configure(text="✅ Ana pencerede konuma gidildi.")
            return True
        self.footer_info_lbl.configure(
            text="⚠️ Ana pencerede bu konuma gidilemedi (yalnızca yerel/USB diskler)."
        )
        return False

    def _reveal_record_in_explorer(self, rec: Dict[str, Any]) -> bool:
        """Seçili dosya veya klasörü Windows Gezgini'nde seçili olarak gösterir."""
        if self.view_mode == VIEW_FOLDERS:
            target = resolve_folder_local_path(self.all_records, str(rec.get("folder") or ""))
        else:
            target = str(rec.get("full_path") or "")
        if target and os.path.exists(target):
            reveal_in_explorer(target)
            return True
        self.footer_info_lbl.configure(
            text="⚠️ Bu öğe Windows Gezgini'nde açılamıyor (yerel yol bulunamadı)."
        )
        return False

    def _copy_text_to_clipboard(self, text: str, status_msg: str = "📋 Panoya kopyalandı.") -> None:
        """Verilen metni panoya kopyalar ve alt bilgi çubuğunda onay mesajı gösterir."""
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.footer_info_lbl.configure(text=status_msg)

    def _destroy_context_menu(self) -> None:
        """Açık veya önceki sağ tık bağlam menüsünü güvenli biçimde yok eder."""
        old_menu = getattr(self, "_context_menu", None)
        if old_menu is not None:
            try:
                old_menu.destroy()
            except Exception:
                pass
            self._context_menu = None

    def _on_tree_right_click(self, event) -> None:
        """Aktif görünüme ve seçime göre tema uyumlu sağ tık bağlam menüsünü açar."""
        row_id = self.tree.identify_row(event.y)
        if row_id and row_id not in self.tree.selection():
            self.tree.selection_set(row_id)
        selected = self._get_selected_records()
        if not selected:
            return

        self._destroy_context_menu()
        menu = tk.Menu(
            self,
            tearoff=0,
            background=get_color("menu_bg", "#333333"),
            foreground=get_color("menu_fg", "#ffffff"),
            activebackground=get_color("menu_active_bg", "#1f538d"),
            activeforeground=get_color("menu_active_fg", "#ffffff"),
            font=("Segoe UI", 11),
        )
        self._context_menu = menu
        first = selected[0]

        if self.view_mode == VIEW_FILES:
            is_local_single = len(selected) == 1 and os.path.isfile(str(first.get("full_path") or ""))
            if is_local_single:
                menu.add_command(
                    label="📄 Aç (Yerleşik / Varsayılan)",
                    command=lambda r=first: self._open_file_record(r, force_os=False),
                )
                menu.add_command(
                    label="🚀 Varsayılan Uygulamayla Aç",
                    command=lambda r=first: self._open_file_record(r, force_os=True),
                )
                menu.add_separator()
                menu.add_command(
                    label="📂 Ana Pencerede Konuma Git",
                    command=lambda r=first: self._navigate_to_record(r, open_new_tab=False),
                )
                menu.add_command(
                    label="🗂️ Yeni Sekmede Konuma Git",
                    command=lambda r=first: self._navigate_to_record(r, open_new_tab=True),
                )
                menu.add_command(
                    label="🔍 Windows Gezgini'nde Göster",
                    command=lambda r=first: self._reveal_record_in_explorer(r),
                )
                menu.add_separator()

            paths_text = "\n".join(str(r.get("full_path") or r.get("rel_path") or "") for r in selected)
            menu.add_command(
                label="📋 Tam Yolu Kopyala",
                command=lambda txt=paths_text: self._copy_text_to_clipboard(txt, "📋 Dosya yolu panoya kopyalandı."),
            )
            mask = build_exclude_mask_for_row(VIEW_FILES, first)
            if mask:
                menu.add_command(
                    label=f"🚫 Hariç Tutma Maskesi Kopyala ({mask})",
                    command=lambda m=mask: self._copy_text_to_clipboard(m, f"📋 Maske kopyalandı: {m}"),
                )
            menu.add_separator()
            menu.add_command(
                label="📊 Seçilenleri CSV Olarak Aktar",
                command=lambda: self._export_current_view_csv(only_selected=True),
            )
            menu.add_command(
                label="📊 Tüm Görünümü CSV Olarak Aktar",
                command=lambda: self._export_current_view_csv(only_selected=False),
            )
        elif self.view_mode == VIEW_FOLDERS:
            menu.add_command(
                label="📂 Bu Klasörün Dosyalarına İn",
                command=self._on_tree_double_click,
            )
            local_dir = resolve_folder_local_path(self.all_records, str(first.get("folder") or ""))
            if local_dir:
                menu.add_command(
                    label="🏠 Ana Pencerede Klasöre Git",
                    command=lambda r=first: self._navigate_to_record(r, open_new_tab=False),
                )
                menu.add_command(
                    label="🔍 Windows Gezgini'nde Göster",
                    command=lambda r=first: self._reveal_record_in_explorer(r),
                )
            menu.add_separator()
            copy_val = local_dir or str(first.get("folder") or "")
            menu.add_command(
                label="📋 Klasör Yolunu Kopyala",
                command=lambda txt=copy_val: self._copy_text_to_clipboard(txt, "📋 Klasör yolu panoya kopyalandı."),
            )
            mask = build_exclude_mask_for_row(VIEW_FOLDERS, first)
            if mask:
                menu.add_command(
                    label=f"🚫 Hariç Tutma Maskesi Kopyala ({mask})",
                    command=lambda m=mask: self._copy_text_to_clipboard(m, f"📋 Maske kopyalandı: {m}"),
                )
            menu.add_separator()
            menu.add_command(
                label="📊 Tüm Görünümü CSV Olarak Aktar",
                command=lambda: self._export_current_view_csv(only_selected=False),
            )
        else:
            menu.add_command(
                label="🔍 Bu Uzantıdaki Dosyaları Listele",
                command=self._on_tree_double_click,
            )
            mask = build_exclude_mask_for_row(VIEW_EXTENSIONS, first)
            if mask:
                menu.add_command(
                    label=f"🚫 Hariç Tutma Maskesi Kopyala ({mask})",
                    command=lambda m=mask: self._copy_text_to_clipboard(m, f"📋 Maske kopyalandı: {m}"),
                )
            menu.add_separator()
            menu.add_command(
                label="📊 Tüm Görünümü CSV Olarak Aktar",
                command=lambda: self._export_current_view_csv(only_selected=False),
            )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass

    def _export_current_view_csv(self, only_selected: bool = False) -> bool:
        """Aktif görünümdeki tüm filtrelenmiş veya seçili satırları CSV dosyasına aktarır."""
        rows: List[Dict[str, Any]] = (
            self._get_selected_records() if only_selected else list(self.current_view_rows)
        )
        if not rows:
            self.footer_info_lbl.configure(text="⚠️ Dışa aktarılacak satır bulunamadı.")
            return False

        safe_label = re.sub(r'[\\/:*?"<>|]+', "_", self.box_label).strip("_") or "treemap"
        mode_tag = "klasorler" if self.view_mode == VIEW_FOLDERS else (
            "uzantilar" if self.view_mode == VIEW_EXTENSIONS else "dosyalar"
        )
        default_name = f"{safe_label}_{mode_tag}.csv"
        out_path = filedialog.asksaveasfilename(
            title="CSV Olarak Dışa Aktar",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV Dosyası", "*.csv")],
            parent=self,
        )
        if not out_path:
            return False

        count = export_rows_to_csv(out_path, self.view_mode, rows, box_label=self.box_label)
        self.footer_info_lbl.configure(
            text=f"✅ CSV kaydedildi: {os.path.basename(out_path)} ({format_number_tr(count)} satır)"
        )
        return True
