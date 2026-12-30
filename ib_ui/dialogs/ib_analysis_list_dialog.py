from datetime import datetime
import os
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import IconProvider, apply_treeview_heading_style
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_preview_pane import PreviewPane
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
from ib_core.ib_docx_diff import compute_docx_diff_summary
from ib_ui.restore.ib_version_diff_helpers import (
    DIFF_SUMMARY_EXTS,
    MAX_PY_DIFF_SUMMARY_BYTES,
    PY_DIFF_DONE_BG,
    PY_DIFF_DONE_FG,
    PY_DIFF_PENDING_BG,
    PY_DIFF_PENDING_FG,
    PY_DIFF_PENDING_TEXT,
    TreeviewPythonDiffRunner,
    _resolve_local_dir_from_parts,
    compute_python_line_diff_summary,
    configure_py_diff_treeview_tags,
    format_total_diff_lines_summary,
    get_py_diff_row_tags,
)
from ib_ui.explorer.ib_window_utils import bind_treeview_checkboxes

ANALYSIS_TABLE_FONT_FAMILY = "Segoe UI"
ANALYSIS_TABLE_ROW_FONT_SIZE = 13
ANALYSIS_TABLE_ROW_HEIGHT = 28
ANALYSIS_TABLE_HEADING_FONT_SIZE = 13


class AnalysisCategoryDialog(ctk.CTkToplevel):
    """Analiz sonucundaki Yeni, Güncellenen, Atlanan veya Filtrelenen dosyaları listeleyen pencere."""

    def __init__(self, parent, title, items, category_key, on_selection_changed=None):
        """Kategori detay penceresini başlatır ve dosya listesini tabloya yükler."""
        super().__init__(parent)
        self.title(title)
        base_w = 940
        parent_phys_w = 0
        parent_scale = 1.0
        parent_x = None
        parent_y = None
        try:
            if parent is not None and parent.winfo_exists():
                parent.update_idletasks()
                parent_phys_w = int(parent.winfo_width() or 0)
                if hasattr(parent, "_get_window_scaling"):
                    parent_scale = float(parent._get_window_scaling() or 1.0)
                parent_x = int(parent.winfo_x())
                parent_y = int(parent.winfo_y())
                if hasattr(parent, "state") and parent.state() == "zoomed":
                    parent_x = max(0, parent_x)
                    parent_y = max(0, parent_y)
        except Exception:
            parent_phys_w = 0
            parent_scale = 1.0
        base_phys_w = int(round(base_w * parent_scale))
        win_phys_w = max(base_phys_w, parent_phys_w) if parent_phys_w > 200 else base_phys_w
        win_phys_h = int(round(560 * parent_scale))
        self._width_delta = max(0, win_phys_w - base_phys_w)
        if parent_phys_w > 200 and parent_x is not None and parent_y is not None:
            tk.Toplevel.geometry(self, f"{win_phys_w}x{win_phys_h}+{parent_x}+{parent_y}")
        else:
            self.geometry(f"{base_w}x560")
        self.minsize(760, 420)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.focus_set)

        self.items = list(items or [])
        self.category_key = category_key
        self.db = self._resolve_parent_db(parent)
        self._has_checkboxes = category_key in ("NEW", "UPDATED", "DELETED")
        if self._has_checkboxes:
            for it in self.items:
                it.setdefault("selected", True)
        self._on_selection_changed = on_selection_changed
        self._row_item_map = {}
        if self.category_key == "UPDATED":
            self._sort_col = "rel_path"
            self._sort_desc = False
        else:
            self._sort_col = "size"
            self._sort_desc = True
        self.bind("<Destroy>", self._on_dialog_destroy, add="+")

        self.build_ui(title)
        self._py_diff_runner = TreeviewPythonDiffRunner(
            self, self.tree, "reason", on_update=self._refresh_diff_totals_bar
        )
        self.render_rows()
        if self.category_key == "UPDATED":
            self._start_python_diff_summary_worker()

    def _on_dialog_destroy(self, event):
        """Pencere kapatılırken arka plandaki Python satır farkı hesaplamasını ve bekleyen işaretleri temizler."""
        if event.widget is self:
            if hasattr(self, "_py_diff_runner"):
                self._py_diff_runner.cancel()
            TreeviewPythonDiffRunner.cleanup_pending_items(self.items)

    def _find_row_id_for_item(self, item):
        """Verilen analiz öğesinin tablodaki Treeview satır kimliğini O(1) ters sözlükten döndürür."""
        rev = getattr(self, "_item_id_to_rid", None)
        if rev is not None:
            rid = rev.get(id(item))
            if rid is not None:
                return rid
        for rid, mapped_item in self._row_item_map.items():
            if mapped_item is item:
                return rid
        return None

    @staticmethod
    def _compute_item_diff_summary(source_path, backup_path):
        """Güncellenen Python veya Word (.docx) dosyaları için satır/blok fark özetini hesaplar."""
        if str(source_path or backup_path or "").lower().endswith(".docx"):
            return compute_docx_diff_summary(source_path, backup_path)
        return compute_python_line_diff_summary(source_path, backup_path)

    def _start_python_diff_summary_worker(self):
        """Güncellenen Python ve Word (.docx) dosyaları için arka plan fark özeti hesaplayıcısını başlatır."""
        tasks = []
        for it in self.items:
            existing = it.get("_py_diff_summary")
            if it.get("is_folder") or (existing and existing != PY_DIFF_PENDING_TEXT):
                continue
            name = str(it.get("name") or "").lower()
            if not name.endswith(DIFF_SUMMARY_EXTS):
                continue
            src_path, bak_path = self._resolve_item_source_and_backup_paths(it)
            if src_path and bak_path:
                fallback = it.get("reason") or "Hedefte farklı/eski"
                tasks.append((it, src_path, bak_path, fallback))
        if tasks:
            self._py_diff_runner.start(tasks, self._find_row_id_for_item, compute_fn=self._compute_item_diff_summary)

    @staticmethod
    def _get_item_row_tags(item):
        """Python/Word satır farkı durumuna ve dosya türüne göre Treeview satır renk etiketini döndürür."""
        if not item:
            return ()
        return get_py_diff_row_tags(item.get("_py_diff_summary"), file_name=item.get("name") or "")

    @staticmethod
    def _resolve_parent_db(parent):
        """Üst pencere zincirinden (db / app_ref / app / master) veritabanı örneğini bulur."""
        cur = parent
        visited = set()
        while cur is not None and id(cur) not in visited:
            visited.add(id(cur))
            db = getattr(cur, "db", None)
            if db is not None:
                return db
            for attr in ("app_ref", "app"):
                ref = getattr(cur, attr, None)
                ref_db = getattr(ref, "db", None) if ref is not None else None
                if ref_db is not None:
                    return ref_db
            cur = getattr(cur, "master", None)
        return None

    def build_ui(self, title):
        """Başlık, arama kutusu, Ön izleme seçimi, sıralanabilir tablo ve ön izleme panelini oluşturur."""
        total_bytes = sum(int(it.get("size_bytes", 0) or 0) for it in self.items)
        total_str = MTPService.format_file_size(total_bytes)

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(14, 6))

        self.header_lbl = ctk.CTkLabel(
            header,
            text=f"{title} — {len(self.items):,} öğe ({total_str})",
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="w"
        )
        self.header_lbl.pack(side="left")

        self.preview_var = ctk.BooleanVar(value=False)
        self.preview_chk = ctk.CTkCheckBox(
            header,
            text="👁️ Ön izleme",
            variable=self.preview_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            width=110,
            command=self.toggle_preview
        )
        self.preview_chk.pack(side="right", padx=(10, 0))

        self.filter_var = ctk.StringVar()
        filter_entry = ctk.CTkEntry(
            header,
            textvariable=self.filter_var,
            placeholder_text="🔎 Dosya adında ara...",
            width=220,
            height=30,
            font=ctk.CTkFont(size=12)
        )
        filter_entry.pack(side="right")
        if self._has_checkboxes:
            self.clear_all_btn = ctk.CTkButton(
                header,
                text="−",
                width=30,
                height=30,
                fg_color="#455a64",
                hover_color="#37474f",
                font=ctk.CTkFont(size=16, weight="bold"),
                command=lambda: self.set_all_visible(False),
            )
            self.clear_all_btn.pack(side="right", padx=(4, 8))
            self.select_all_btn = ctk.CTkButton(
                header,
                text="+",
                width=30,
                height=30,
                fg_color="#2e7d32",
                hover_color="#1b5e20",
                font=ctk.CTkFont(size=16, weight="bold"),
                command=lambda: self.set_all_visible(True),
            )
            self.select_all_btn.pack(side="right")
        from ib_ui.explorer.ib_window_utils import Debouncer
        self._filter_debouncer = Debouncer(self)
        filter_entry.bind(
            "<KeyRelease>",
            lambda _e: self._filter_debouncer.schedule("analysis_filter", 220, self.render_rows),
        )

        self.main_body = ctk.CTkFrame(self, fg_color="transparent")
        self.main_body.pack(fill="both", expand=True, padx=16, pady=(2, 10))

        wrap = tk.Frame(self.main_body, bg="#2b2b2b")
        wrap.pack(side="left", fill="both", expand=True)
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "AnalysisList.Treeview",
            font=(ANALYSIS_TABLE_FONT_FAMILY, ANALYSIS_TABLE_ROW_FONT_SIZE),
            rowheight=ANALYSIS_TABLE_ROW_HEIGHT,
        )
        apply_treeview_heading_style(
            style,
            "AnalysisList.Treeview.Heading",
            font=(ANALYSIS_TABLE_FONT_FAMILY, ANALYSIS_TABLE_HEADING_FONT_SIZE, "bold"),
        )

        self._full_cols = ("name", "rel_path", "size", "reason")
        self._preview_cols = ("name",)

        self.tree = ttk.Treeview(
            wrap,
            columns=self._full_cols,
            show="tree headings" if self._has_checkboxes else "headings",
            style="AnalysisList.Treeview",
            yscrollcommand=scroll_y.set
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)
        configure_py_diff_treeview_tags(self.tree)

        if self._has_checkboxes:
            self.tree.heading("#0", text="Seç", command=self.toggle_all_visible)
            self.tree.column("#0", width=52, minwidth=52, stretch=False, anchor="center")
        self._col_labels = {
            "name": "Dosya / Klasör",
            "rel_path": "Göreli Yol",
            "size": "Boyut",
            "reason": "Durum / Neden",
        }
        self.tree.heading("name", text=self._col_labels["name"], command=lambda: self.sort_by("name"))
        self.tree.heading("rel_path", text=self._col_labels["rel_path"], command=lambda: self.sort_by("rel_path"))
        self.tree.heading("size", text=self._col_labels["size"], command=lambda: self.sort_by("size"))
        self.tree.heading("reason", text=self._col_labels["reason"], command=lambda: self.sort_by("reason"))

        name_col_w = 220 + int(getattr(self, "_width_delta", 0))
        self.tree.column("name", width=name_col_w, anchor="w")
        self.tree.column("rel_path", width=280, anchor="w")
        self.tree.column("size", width=100, anchor="e")
        self.tree.column("reason", width=225, anchor="w")

        if self._has_checkboxes:
            bind_treeview_checkboxes(self.tree, self._toggle_row_check, check_col="#0")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_preview_for_selection())
        if self.category_key == "UPDATED":
            self.tree.bind("<Button-3>", self._on_tree_right_click)

        self.preview_pane = PreviewPane(
            self.main_body,
            app=self.master,
            close_callback=self._close_preview_from_pane
        )

        self.diff_totals_frame = ctk.CTkFrame(self, fg_color="#1f252d", corner_radius=6)
        self.diff_totals_lbl = ctk.CTkLabel(
            self.diff_totals_frame,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#80cbc4",
            anchor="w",
        )
        self.diff_totals_lbl.pack(fill="x", padx=12, pady=5)

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))
        self._btn_bar = btn_bar
        self.selected_info_lbl = ctk.CTkLabel(
            btn_bar,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#90caf9"
        )
        self.selected_info_lbl.pack(side="left")
        ctk.CTkButton(
            btn_bar,
            text="Kapat (ESC)",
            width=120,
            fg_color="#1f538d",
            command=self.destroy
        ).pack(side="right")

    def _refresh_diff_totals_bar(self):
        """Güncellenen Dosyalar penceresinin altında Python ve DOCX toplam satır değişimi çubuğunu günceller."""
        frame = getattr(self, "diff_totals_frame", None)
        lbl = getattr(self, "diff_totals_lbl", None)
        if frame is None or lbl is None:
            return
        if self.category_key != "UPDATED":
            lbl.configure(text="")
            if frame.winfo_manager():
                frame.pack_forget()
            return
        summary_txt = format_total_diff_lines_summary(list(self._row_item_map.values()))
        lbl.configure(text=summary_txt)
        if summary_txt:
            if not frame.winfo_manager():
                btn_bar = getattr(self, "_btn_bar", None)
                if btn_bar is not None:
                    frame.pack(fill="x", padx=16, pady=(0, 6), before=btn_bar)
                else:
                    frame.pack(fill="x", padx=16, pady=(0, 6))
        elif frame.winfo_manager():
            frame.pack_forget()

    def _close_preview_from_pane(self):
        """Ön izleme panelindeki kapat düğmesine basıldığında checkbox'ı kapatıp tabloyu tam sütuna döndürür."""
        self.preview_var.set(False)
        self.toggle_preview()

    def toggle_preview(self):
        """Ön izleme checkbox'ına göre tablo sütunlarını daraltır ve sağ ön izleme panelini açar/kapatır."""
        if self.preview_var.get():
            self.tree.configure(displaycolumns=self._preview_cols)
            self.preview_pane.pack(side="right", fill="y", padx=(10, 0))
            self.tree.focus_set()
            rows = self.tree.get_children()
            if rows and not self.tree.selection():
                self.tree.selection_set(rows[0])
                self.tree.focus(rows[0])
            self.after(20, self._update_preview_for_selection)
        else:
            self.preview_pane.pack_forget()
            self.tree.configure(displaycolumns=self._full_cols)
            self.tree.focus_set()

    def _resolve_item_source_and_backup_paths(self, item):
        """Güncellenen analiz öğesi için (güncel_kaynak_yolu, mevcut_yedek_yolu) ikilisini çözümler."""
        if not item:
            return None, None
        source_path = None
        parts = item.get("source_folder_parts")
        name = str(item.get("name") or "")
        if parts and name:
            base_dir = _resolve_local_dir_from_parts(parts)
            if base_dir:
                cand = os.path.join(base_dir, name)
                if os.path.isfile(cand):
                    source_path = cand
        target_p = item.get("target_file_path") or ""
        backup_path = target_p if (target_p and os.path.isfile(target_p)) else None
        return source_path, backup_path

    def _build_diff_entry_for_item(self, item):
        """Analiz öğesinden VersionDiffPreviewDialog için sürüm karşılaştırma kaydı üretir."""
        source_path, backup_path = self._resolve_item_source_and_backup_paths(item)
        if not source_path or not backup_path:
            return None, source_path, backup_path
        backup_mtime_str = "-"
        backup_size = 0
        try:
            st = os.stat(backup_path)
            backup_size = int(st.st_size)
            backup_mtime_str = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
        except OSError:
            pass
        entry = {
            "file_name": item.get("name") or os.path.basename(source_path),
            "relative_path": item.get("rel_path") or item.get("name") or "",
            "source_copy_path": backup_path,
            "target_file_path": source_path,
            "live_source_path": source_path,
            "backup_at": backup_mtime_str,
            "size_bytes": backup_size,
            "file_modified_at": backup_mtime_str,
        }
        return entry, source_path, backup_path

    def _on_tree_right_click(self, event):
        """Güncellenen dosyalar tablosunda sağ tıklanan satır için MenuBuilder bağlam menüsünü açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_subscreens import register_subscreens_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        if self.category_key != "UPDATED":
            return
        row_id = self.tree.identify_row(event.y)
        if not row_id or row_id not in self._row_item_map:
            return
        item = self._row_item_map[row_id]
        if item.get("is_folder"):
            return
        self.tree.selection_set(row_id)
        self.tree.focus(row_id)
        mgr = getattr(self, "menu_manager", None) or getattr(
            getattr(self, "master", None), "menu_manager", None
        ) or get_menu_manager(db=getattr(getattr(self, "master", None), "db", None))
        register_subscreens_catalog(mgr.catalog)
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self, "analysis_list", "updated_ctx", event,
            ctx=MenuContext(extra={"item": item}), theme_dict=get_theme(),
        )

    def _restore_modal_grab(self):
        """Karşılaştırma penceresi kapandığında modal odağı analiz listesi penceresine geri verir."""
        try:
            if self.winfo_exists():
                self.grab_set()
                self.focus_set()
        except Exception:
            pass

    def _open_item_diff_dialog(self, item):
        """Seçili güncel dosya ile hedefteki mevcut yedek sürümünü karşılaştırma penceresinde açar."""
        entry, source_path, backup_path = self._build_diff_entry_for_item(item)
        if not entry:
            if not source_path:
                messagebox.showwarning(
                    "Karşılaştırma Yapılamadı",
                    "Güncel kaynak dosya yerel diskte bulunamadı (MTP/taşınabilir cihaz dosyaları doğrudan karşılaştırılamaz).",
                    parent=self,
                )
            elif not backup_path:
                messagebox.showwarning(
                    "Karşılaştırma Yapılamadı",
                    "Hedefteki mevcut yedek dosyası diskte bulunamadı.",
                    parent=self,
                )
            return
        dlg = VersionDiffPreviewDialog(self, entry)
        dlg.bind(
            "<Destroy>",
            lambda e=None, w=dlg: self.after_idle(self._restore_modal_grab)
            if (e is None or getattr(e, "widget", None) is w)
            else None,
            add="+",
        )

    def _resolve_item_local_path(self, item):
        """Seçili analiz öğesinin yerel disk üzerindeki tam dosya yolunu çözümler."""
        source_path, backup_path = self._resolve_item_source_and_backup_paths(item)
        return source_path or backup_path

    def _update_preview_for_selection(self):
        """Ön izleme açıksa tabloda seçili satırdaki dosyanın ön izlemesini günceller."""
        if not self.preview_var.get() or not self.preview_pane.winfo_ismapped():
            return
        sel = self.tree.selection()
        if not sel or sel[0] not in self._row_item_map:
            self.preview_pane.preview_file(None, None)
            return
        it = self._row_item_map[sel[0]]
        local_path = self._resolve_item_local_path(it)
        preview_data = {
            "name": it.get("name", ""),
            "type": it.get("file_category") or it.get("reason") or "Dosya",
            "size": it.get("size_str", "-"),
            "date": it.get("source_modified_at") or "-",
            "is_folder": bool(it.get("is_folder")),
        }
        self.preview_pane.preview_file(local_path, preview_data)

    def _refresh_selected_summary(self):
        """İşaretli öğe sayısı ve boyut özetini günceller ve ana ekranı bilgilendirir."""
        if not self._has_checkboxes:
            self.selected_info_lbl.configure(text="")
            return
        checked = [it for it in self.items if it.get("selected", True)]
        tot_b = sum(int(it.get("size_bytes", 0) or 0) for it in checked)
        self.selected_info_lbl.configure(
            text=f"☑️ İşaretli: {len(checked):,} / {len(self.items):,} ({MTPService.format_file_size(tot_b)})"
        )
        if callable(self._on_selection_changed):
            self._on_selection_changed()

    def _toggle_row_check(self, row_id):
        """Tek bir satırın checkbox işaretini tersine çevirir ve tabloyu günceller."""
        it = self._row_item_map.get(row_id)
        if not it:
            return
        it["selected"] = not it.get("selected", True)
        self.tree.item(row_id, image=IconProvider.get_icon(self, "chk_on" if it["selected"] else "chk_off"))
        self._refresh_selected_summary()

    def set_all_visible(self, target_state):
        """Tabloda görünen tüm satırların checkbox işaretini verilen duruma (True/False) ayarlar."""
        if not self._has_checkboxes:
            return
        state = bool(target_state)
        icon_img = IconProvider.get_icon(self, "chk_on" if state else "chk_off")
        for rid in self.tree.get_children():
            it = self._row_item_map.get(rid)
            if not it:
                continue
            it["selected"] = state
            self.tree.item(rid, image=icon_img)
        self._refresh_selected_summary()

    def toggle_all_visible(self):
        """Tabloda görünen tüm satırların checkbox işaretini toplu olarak açar veya kapatır."""
        visible_items = [self._row_item_map[rid] for rid in self.tree.get_children() if rid in self._row_item_map]
        if not visible_items:
            return
        target_state = not all(it.get("selected", True) for it in visible_items)
        self.set_all_visible(target_state)

    def sort_by(self, col):
        """Tabloyu tıklanan sütuna göre artan veya azalan sırada yeniden sıralar."""
        if self._sort_col == col:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_col = col
            self._sort_desc = (col == "size")
        self.render_rows()

    @staticmethod
    def _format_item_display_name(item):
        """Dosya / Klasör sütunu için profil ve kural önekiyle görüntüleme metnini oluşturur."""
        if not isinstance(item, dict):
            return ""
        prof_name = str(item.get("profile_name") or "").strip()
        rule_name = str(item.get("rule_name") or "").strip()
        file_name = str(item.get("name") or "")
        prefixes = []
        if prof_name:
            prefixes.append(f"[{prof_name}]")
        if rule_name:
            prefixes.append(f"[{rule_name}]")
        return f"{' '.join(prefixes)} {file_name}" if prefixes else file_name

    def render_rows(self):
        """Arama filtresini ve sıralamayı uygulayarak öğeleri tabloya yerleştirir."""
        from ib_ui.explorer.ib_window_utils import clear_treeview
        self._row_item_map.clear()
        self._item_id_to_rid = {}
        clear_treeview(self.tree)

        q = self.filter_var.get().strip().lower()
        filtered = [
            it for it in self.items
            if not q
            or q in str(it.get("name", "")).lower()
            or q in str(it.get("rel_path", "")).lower()
            or q in str(it.get("profile_name", "")).lower()
            or q in str(it.get("rule_name", "")).lower()
        ]

        if self._sort_col == "size":
            filtered.sort(key=lambda x: int(x.get("size_bytes", 0) or 0), reverse=self._sort_desc)
        elif self._sort_col == "reason":
            filtered.sort(
                key=lambda x: str(x.get("_py_diff_summary") or x.get("reason") or x.get("action") or "").lower(),
                reverse=self._sort_desc
            )
        elif self._sort_col == "rel_path":
            filtered.sort(
                key=lambda x: (str(x.get("rel_path", "")).lower(), str(x.get("name", "")).lower()),
                reverse=self._sort_desc
            )
        elif self._sort_col == "name":
            filtered.sort(
                key=lambda x: self._format_item_display_name(x).lower(),
                reverse=self._sort_desc
            )
        else:
            filtered.sort(
                key=lambda x: str(x.get(self._sort_col, "")).lower(),
                reverse=self._sort_desc
            )

        arrow = " ▼" if self._sort_desc else " ▲"
        for cid, base_lbl in getattr(self, "_col_labels", {}).items():
            self.tree.heading(cid, text=f"{base_lbl}{arrow}" if cid == self._sort_col else base_lbl)

        if not filtered:
            self.tree.insert("", "end", values=("Kayıt bulunamadı", "-", "-", "-"))
            self._refresh_selected_summary()
            self._refresh_diff_totals_bar()
            return

        for it in filtered:
            reason = it.get("_py_diff_summary") or it.get("reason") or (
                "Yeni dosya" if it.get("action") == "NEW" else
                "Hedefte farklı/eski" if it.get("action") == "UPDATED" else
                "Kaynakta silindi (arşive taşınacak)" if it.get("action") == "DELETED" else "-"
            )
            row_vals = (
                self._format_item_display_name(it),
                it.get("rel_path", ""),
                it.get("size_str", "-"),
                reason
            )
            row_tags = self._get_item_row_tags(it)
            if self._has_checkboxes:
                chk_icon = IconProvider.get_icon(self, "chk_on" if it.get("selected", True) else "chk_off")
                rid = self.tree.insert("", "end", text="", image=chk_icon, values=row_vals, tags=row_tags)
            else:
                rid = self.tree.insert("", "end", values=row_vals, tags=row_tags)
            self._row_item_map[rid] = it
            self._item_id_to_rid[id(it)] = rid
        self._refresh_selected_summary()
        self._refresh_diff_totals_bar()
