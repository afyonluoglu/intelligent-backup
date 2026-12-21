import os
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
from ib_ui.explorer.ib_icons import IconProvider, apply_treeview_heading_style
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import check_disk_space_for_tasks
from ib_ui.explorer.ib_window_utils import bind_treeview_checkboxes
from ib_core.ib_version_manager import VersionManager

ALL_ROOT_FOLDERS_KEY = "__ALL__"
ROOT_FILES_GROUP_KEY = "__ROOT_FILES__"


class RestorePreviewDialog(ctk.CTkToplevel):
    """Geri dönüş işlemi başlamadan önce etkilenecek dosyaları ve boyut değişimlerini onay kutularıyla önizleten pencere."""

    def __init__(
        self,
        parent,
        db,
        entries,
        restore_mode="original",
        custom_dest_root=None,
        protect_current=True,
        session_label="",
        on_confirm_callback=None,
    ):
        """Etki önizleme penceresini başlatır ve her satır için kuru çalışma (dry-run) analizini hazırlar."""
        super().__init__(parent)
        self.parent_ref = parent
        self.db = db
        self.restore_mode = restore_mode if restore_mode in ("original", "custom") else "original"
        self.custom_dest_root = os.path.normpath(custom_dest_root) if (self.restore_mode == "custom" and custom_dest_root) else None
        self.protect_current = bool(protect_current)
        self.session_label = (session_label or "").strip()
        self.on_confirm_callback = on_confirm_callback

        self.all_entries = list(entries or [])
        self.row_items = []
        self.row_id_to_idx = {}
        self._selected_root_group = None
        self._root_folder_label_to_key = {}
        self._root_folder_key_to_display = {}
        self._entries_by_root_group = {}
        self._require_folder_selection = False

        self.title("📋 Geri Dönüş Öncesi Etki Önizleme (Restore Dry-Run)")
        self.geometry("1120x660")
        self.minsize(920, 520)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())

        self._build_root_folder_groups()
        if not self._require_folder_selection:
            self._selected_root_group = ALL_ROOT_FOLDERS_KEY
            self._prepare_dry_run_items(self.all_entries)
        self.build_ui()
        self._populate_tree()
        self._update_summary_and_button()

    @staticmethod
    def _extract_item_root_group(rel_path, rule_target_dir, multi_rule_roots):
        """Dosyanın göreli yolundan 1. seviye kök klasör anahtarını (büyük/küçük harf duyarsız) ve görüntü etiketini döndürür."""
        clean_rel = (rel_path or "").replace("/", "\\").lstrip("\\")
        root_name = os.path.basename(os.path.normpath(rule_target_dir or "")) if multi_rule_roots else ""
        if "\\" in clean_rel:
            top_dir = clean_rel.split("\\", 1)[0]
            if multi_rule_roots and root_name:
                return os.path.normcase(f"{root_name}\\{top_dir}"), f"📁 {root_name}\\{top_dir}"
            return os.path.normcase(top_dir), f"📁 {top_dir}"
        if multi_rule_roots and root_name:
            return f"{ROOT_FILES_GROUP_KEY}:{os.path.normcase(root_name)}", f"📄 {root_name} (Kök Dosyalar)"
        return ROOT_FILES_GROUP_KEY, "📄 (Kök Dizin Dosyaları)"

    def _is_entry_actionable_fast(self, ent):
        """Disk I/O yapmadan girişin mevcut geri yükleme modunda işlenebilir olup olmadığını tahmin eder."""
        if ent.get("restore_op") == "ARCHIVE_NEW":
            return self.restore_mode != "custom"
        if self.restore_mode == "custom":
            return True
        src_path = os.path.normpath(ent.get("source_copy_path", "") or "")
        tgt_path = os.path.normpath(ent.get("target_file_path", "") or "")
        return not (src_path and tgt_path and os.path.normcase(src_path) == os.path.normcase(tgt_path))

    def _build_root_folder_groups(self):
        """Gelen kayıtlardan disk taraması yapmadan kök klasör / proje ComboBox seçeneklerini ve dosya sayılarını oluşturur."""
        self._root_folder_label_to_key.clear()
        self._root_folder_key_to_display.clear()
        self._entries_by_root_group.clear()
        distinct_roots = {
            os.path.normcase(os.path.normpath(e.get("rule_target_dir") or ""))
            for e in self.all_entries
            if e.get("rule_target_dir")
        }
        multi_rule = len(distinct_roots) > 1
        counts_by_key = {}
        for ent in self.all_entries:
            rel_path = (ent.get("relative_path") or ent.get("file_name") or "").replace("/", "\\").lstrip("\\")
            g_key, g_disp = self._extract_item_root_group(
                rel_path, ent.get("rule_target_dir", ""), multi_rule
            )
            self._entries_by_root_group.setdefault(g_key, []).append(ent)
            prev_disp = self._root_folder_key_to_display.get(g_key)
            if not prev_disp or (prev_disp.islower() and not g_disp.islower()):
                self._root_folder_key_to_display[g_key] = g_disp
            if self._is_entry_actionable_fast(ent):
                counts_by_key[g_key] = counts_by_key.get(g_key, 0) + 1

        total_actionable = sum(counts_by_key.values())
        all_label = f"HEPSİ (Tümü — {total_actionable} dosya)"
        self._root_folder_label_to_key[all_label] = ALL_ROOT_FOLDERS_KEY
        self._root_folder_key_to_display[ALL_ROOT_FOLDERS_KEY] = "HEPSİ"

        sorted_keys = sorted(
            counts_by_key.keys(),
            key=lambda k: (k.startswith(ROOT_FILES_GROUP_KEY), self._root_folder_key_to_display[k].lower()),
        )
        self._require_folder_selection = len(sorted_keys) > 1
        if self._require_folder_selection:
            for g_key in sorted_keys:
                g_disp = self._root_folder_key_to_display[g_key]
                lbl = f"{g_disp} ({counts_by_key[g_key]} dosya)"
                self._root_folder_label_to_key[lbl] = g_key

    def _get_visible_row_indices(self):
        """Seçili kök klasör filtresine göre tabloda gösterilecek satır indekslerini döndürür."""
        if self._selected_root_group is None:
            return []
        return list(range(len(self.row_items)))

    def _on_root_folder_changed(self, selected_label):
        """Klasör/Proje ComboBox seçimi değiştiğinde yalnızca seçilen klasörün dry-run analizini ve tablosunu yükler."""
        group_key = self._root_folder_label_to_key.get(selected_label)
        if not group_key:
            self._selected_root_group = None
            self.row_items = []
        else:
            self._selected_root_group = group_key
            target_entries = (
                self.all_entries
                if group_key == ALL_ROOT_FOLDERS_KEY
                else self._entries_by_root_group.get(group_key, [])
            )
            self.row_items = []
            self._prepare_dry_run_items(target_entries)
        self._populate_tree()
        self._update_summary_and_button()

    def _prepare_dry_run_items(self, entries):
        """Seçilen sürümlerin hedef üzerindeki gerçek etkisini ve boyut farkını hesaplar."""
        for ent in entries or []:
            rel_path = (ent.get("relative_path") or ent.get("file_name") or "").replace("/", "\\").lstrip("\\")
            file_name = ent.get("file_name") or os.path.basename(rel_path)
            src_path = os.path.normpath(ent.get("source_copy_path", "") or "")
            tgt_path = os.path.normpath(ent.get("target_file_path", "") or "")
            src_sz = int(ent.get("size_bytes", 0) or 0)
            src_sz_str = MTPService.format_file_size(src_sz)
            ver_dt = (ent.get("backup_at") or "").replace("T", " ")[:19] or "-"

            if ent.get("restore_op") == "ARCHIVE_NEW":
                if self.restore_mode == "custom":
                    effect = "⏭️ Atlanacak (Mevcut yedeğe dokunulmaz)"
                    size_diff = f"{src_sz_str} (İşlem yok)"
                    dest_disp = "(Değişiklik yapılmaz)"
                    checked = False
                    can_toggle = False
                else:
                    exists_now = bool(tgt_path and os.path.isfile(tgt_path))
                    cur_sz = os.path.getsize(tgt_path) if exists_now else 0
                    cur_sz_str = MTPService.format_file_size(cur_sz) if exists_now else "Yok"
                    effect = "📸 Arşive Taşınacak (_ib_versions)" if exists_now else "ℹ️ Hedefte Zaten Yok"
                    size_diff = f"{cur_sz_str} → Arşive"
                    dest_disp = "_ib_versions (SNAPSHOT_CLEANUP)"
                    checked = exists_now
                    can_toggle = exists_now
            else:
                if self.custom_dest_root:
                    try:
                        from ib_core.ib_version_manager import VersionManager
                        dest_path = VersionManager._safe_join_under_root(self.custom_dest_root, rel_path)
                    except ValueError:
                        dest_path = ""
                else:
                    dest_path = tgt_path
                dest_exists = bool(dest_path and os.path.isfile(dest_path))
                same_file = bool(src_path and dest_path and os.path.normcase(src_path) == os.path.normcase(dest_path))

                if same_file:
                    effect = "✅ Hedefte Zaten Güncel Kopya"
                    size_diff = f"{src_sz_str} (Aynı dosya)"
                    checked = False
                    can_toggle = False
                else:
                    cur_sz_str = MTPService.format_file_size(os.path.getsize(dest_path)) if dest_exists else "Yok"
                    size_diff = f"{cur_sz_str} → {src_sz_str}"
                    if self.restore_mode == "custom":
                        effect = "📂 Özel Klasörde Üzerine Yazılacak" if dest_exists else "📂 Özel Klasöre Çıkarılacak"
                    elif not dest_exists:
                        effect = "♻️ Silinen / Eksik Dosya Geri Gelecek"
                    elif self.protect_current:
                        effect = "⏪ Üzerine Yazılacak (Mevcut PRE_RESTORE Korunur)"
                    else:
                        effect = "⚠️ Doğrudan Üzerine Yazılacak"
                    checked = True
                    can_toggle = True
                dest_disp = dest_path or "-"

            self.row_items.append({
                "entry": ent,
                "file_name": file_name,
                "rel_path": rel_path,
                "effect": effect,
                "size_diff": size_diff,
                "size_bytes": src_sz,
                "ver_date": ver_dt,
                "dest_disp": dest_disp,
                "checked": checked,
                "can_toggle": can_toggle,
            })

    def build_ui(self):
        """Üst özet kartını, onay kutulu etki tablosunu ve alt işlem butonlarını oluşturur."""
        top_card = ctk.CTkFrame(self, fg_color="#1d2733", corner_radius=8)
        top_card.pack(fill="x", padx=14, pady=(12, 8))

        mode_txt = (
            f"📂 Seçtiğim Başka Bir Klasöre Çıkar → {self.custom_dest_root}"
            if self.restore_mode == "custom"
            else "🔘 Orijinal Yedek Klasörünün Üzerine Geri Yükle (Geri Dön)"
        )
        hdr_title = "📋 Geri Dönüş Öncesi Etki Önizleme"
        if self.session_label:
            hdr_title += f" — {self.session_label}"

        ctk.CTkLabel(
            top_card, text=hdr_title, font=ctk.CTkFont(size=15, weight="bold"), text_color="#90caf9", anchor="w"
        ).pack(fill="x", padx=14, pady=(10, 2))

        self.summary_label = ctk.CTkLabel(
            top_card, text="", font=ctk.CTkFont(size=13, weight="bold"), text_color="#ffffff", anchor="w"
        )
        self.summary_label.pack(fill="x", padx=14, pady=(2, 2))

        ctk.CTkLabel(
            top_card,
            text=f"🎯 Hedef Modu: {mode_txt}   (Satıra tıklayarak kısmi geri dönüş için dosya seçimini açıp kapatabilirsiniz)",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 10))

        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=14, pady=(0, 4))

        has_toggleable = any(it["can_toggle"] for it in self.row_items)
        btn_state = "normal" if has_toggleable else "disabled"

        self.select_all_btn = ctk.CTkButton(
            toolbar, text="☑️ Tümünü İşaretle", width=140, height=28,
            state=btn_state, fg_color="#37474f", hover_color="#455a64", command=lambda: self._set_all_checked(True)
        )
        self.select_all_btn.pack(side="left", padx=(0, 6))
        self.clear_all_btn = ctk.CTkButton(
            toolbar, text="☐ Tümünü Kaldır", width=130, height=28,
            state=btn_state, fg_color="#37474f", hover_color="#455a64", command=lambda: self._set_all_checked(False)
        )
        self.clear_all_btn.pack(side="left")

        combo_values = list(self._root_folder_label_to_key.keys()) or ["HEPSİ (Tümü — 0 dosya)"]
        initial_combo_val = "" if self._require_folder_selection else combo_values[0]
        self.root_folder_var = ctk.StringVar(value=initial_combo_val)
        ctk.CTkLabel(
            toolbar,
            text="📁 Klasör / Proje:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9",
        ).pack(side="left", padx=(14, 6))
        self.root_folder_combo = ctk.CTkComboBox(
            toolbar,
            variable=self.root_folder_var,
            values=combo_values,
            width=300,
            height=28,
            state="readonly" if len(combo_values) > 1 else "disabled",
            font=ctk.CTkFont(size=12),
            command=self._on_root_folder_changed,
        )
        self.root_folder_combo.pack(side="left", padx=(0, 6))
        if self._require_folder_selection:
            self.root_folder_combo.set("")

        if not has_toggleable and self.row_items:
            ctk.CTkLabel(
                toolbar,
                text="ℹ️ Değiştirilecek dosya yok (seçili dosyalar zaten hedefte güncel).",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#ffb74d",
            ).pack(side="left", padx=(12, 0))

        wrap = tk.Frame(self, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=14, pady=(2, 8))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("RestorePrev.Treeview", font=("Segoe UI", 12), rowheight=30)
        apply_treeview_heading_style(style, "RestorePrev.Treeview.Heading", font=("Segoe UI", 12, "bold"))

        self.preview_tree = ttk.Treeview(
            wrap,
            columns=("file_name", "rel_path", "effect", "size_diff", "ver_date", "dest_path"),
            show="tree headings",
            style="RestorePrev.Treeview",
            selectmode="browse",
            yscrollcommand=scroll_y.set,
        )
        self.preview_tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.preview_tree.yview)

        self.preview_tree.heading("#0", text="Seç")
        self.preview_tree.column("#0", width=52, minwidth=52, stretch=False, anchor="center")
        headings = [
            ("file_name", "Dosya Adı", 170, "w"),
            ("rel_path", "Göreli Yol", 190, "w"),
            ("effect", "İşlem Etkisi", 250, "w"),
            ("size_diff", "Mevcut → Sürüm Boyutu", 155, "center"),
            ("ver_date", "Sürüm Tarihi", 145, "center"),
            ("dest_path", "Hedef Konum", 240, "w"),
        ]
        for cid, title, w, anch in headings:
            self.preview_tree.heading(cid, text=title)
            self.preview_tree.column(cid, width=w, anchor=anch)

        bind_treeview_checkboxes(
            self.preview_tree,
            lambda rid: self._toggle_row_index(self.row_id_to_idx[rid]) if rid in self.row_id_to_idx else None,
            check_col="#0",
        )

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=14, pady=(2, 12))

        ctk.CTkButton(
            footer, text="İptal", width=110, height=36, fg_color="#555555", hover_color="#444444", command=self.destroy
        ).pack(side="right", padx=(8, 0))

        self.confirm_btn = ctk.CTkButton(
            footer,
            text="✅ Seçili Dosyaları Şimdi Geri Yükle",
            width=310,
            height=36,
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._execute_confirmed_restore,
        )
        self.confirm_btn.pack(side="right")

    def _populate_tree(self):
        """Kuru çalışma satırlarını seçili kök klasör filtresine göre tabloya yerleştirir."""
        self.row_id_to_idx.clear()
        for rid in self.preview_tree.get_children():
            self.preview_tree.delete(rid)

        img_on = IconProvider.get_icon(self, "chk_on")
        img_off = IconProvider.get_icon(self, "chk_off")
        img_locked = IconProvider.get_icon(self, "chk_locked")

        for it in self.row_items:
            it["row_id"] = None

        for idx in self._get_visible_row_indices():
            item = self.row_items[idx]
            icon_img = img_on if item["checked"] else (img_locked if not item["can_toggle"] else img_off)
            rid = self.preview_tree.insert(
                "",
                "end",
                text="",
                image=icon_img,
                values=(
                    item["file_name"],
                    item["rel_path"],
                    item["effect"],
                    item["size_diff"],
                    item["ver_date"],
                    item["dest_disp"],
                ),
            )
            item["row_id"] = rid
            self.row_id_to_idx[rid] = idx

    def _toggle_row_index(self, idx):
        """Verilen indeksteki satırın onay kutusu durumunu tersine çevirir."""
        if not (0 <= idx < len(self.row_items)):
            return
        item = self.row_items[idx]
        if not item["can_toggle"]:
            return
        item["checked"] = not item["checked"]
        if item.get("row_id"):
            self.preview_tree.item(item["row_id"], image=IconProvider.get_icon(self, "chk_on" if item["checked"] else "chk_off"))
        self._update_summary_and_button()

    def _set_all_checked(self, state):
        """Görünür (seçili klasördeki) değiştirilebilir satırları işaretler veya işaretini kaldırır."""
        icon_img = IconProvider.get_icon(self, "chk_on" if state else "chk_off")
        for idx in self._get_visible_row_indices():
            item = self.row_items[idx]
            if item["can_toggle"]:
                item["checked"] = bool(state)
                if item.get("row_id"):
                    self.preview_tree.item(item["row_id"], image=icon_img)
        self._update_summary_and_button()

    def _update_summary_and_button(self):
        """İşaretli dosya sayısını ve toplam boyutu üst özet ile onay düğmesinde günceller."""
        has_toggleable = any(it["can_toggle"] for it in self.row_items)
        t_state = "normal" if has_toggleable else "disabled"
        if hasattr(self, "select_all_btn"):
            self.select_all_btn.configure(state=t_state)
        if hasattr(self, "clear_all_btn"):
            self.clear_all_btn.configure(state=t_state)

        if self._selected_root_group is None:
            self.summary_label.configure(
                text="📁 Lütfen aşağıdaki 'Klasör / Proje' listesinden geri yüklenecek projeyi (veya HEPSİ seçeneğini) seçin."
            )
            self.confirm_btn.configure(
                text="✅ Seçili Dosyaları Şimdi Geri Yükle (0 Dosya)",
                state="disabled",
            )
            return

        selected = [it for it in self.row_items if it["checked"]]
        cnt = len(selected)
        total_b = sum(it["size_bytes"] for it in selected)
        sz_str = MTPService.format_file_size(total_b)
        ref_txt = f"Seçtiğiniz '{self.session_label}' görünümünde " if self.session_label else "Seçiminize göre "
        scope_txt = ""
        if self._selected_root_group != ALL_ROOT_FOLDERS_KEY:
            scope_disp = self._root_folder_key_to_display.get(self._selected_root_group, self._selected_root_group)
            scope_txt = f"[{scope_disp}] "
        self.summary_label.configure(
            text=f"{ref_txt}{scope_txt}toplam {cnt} dosya işlenecek / geri yüklenecek (Toplam boyut: {sz_str})."
        )
        self.confirm_btn.configure(
            text=f"✅ Seçili Dosyaları Şimdi Geri Yükle ({cnt} Dosya)",
            state="normal" if cnt > 0 else "disabled",
        )

    def _execute_confirmed_restore(self):
        """Kullanıcının işaretlediği dosyalar için disk alanını doğrular, arka plan iş parçacığında geri yükler."""
        if getattr(self, "_is_restoring", False):
            return
        selected_entries = [it["entry"] for it in self.row_items if it["checked"]]
        if not selected_entries:
            messagebox.showwarning("Seçim Yok", "Lütfen en az bir dosya işaretleyin.", parent=self)
            return

        low_drives = check_disk_space_for_tasks([
            (
                self.custom_dest_root if self.custom_dest_root else (e.get("target_folder") or e.get("rule_target_dir")),
                int(e.get("size_bytes", 0) or 0),
            )
            for e in selected_entries
            if e.get("restore_op") != "ARCHIVE_NEW"
        ])
        if low_drives:
            lines = [
                f"• {d['drive']} — Gerekli (~%5 paylı): {MTPService.format_file_size(d['required_bytes'])}, "
                f"Boş: {MTPService.format_file_size(d['free_bytes'])}"
                for d in low_drives
            ]
            messagebox.showwarning(
                "Yetersiz Disk Alanı",
                "Geri yükleme hedef sürücüsünde yeterli boş disk alanı bulunmuyor:\n\n" + "\n".join(lines),
                parent=self,
            )
            return

        from threading import Thread
        from ib_ui.explorer.ib_window_utils import safe_after

        self._is_restoring = True
        self.confirm_btn.configure(state="disabled", text="⏳ Geri Yükleniyor...")
        self.summary_label.configure(text=f"⏳ {len(selected_entries)} dosya geri yükleniyor, lütfen bekleyin...")
        cb = self.on_confirm_callback
        custom_root = self.custom_dest_root
        protect_cur = self.protect_current

        def _worker():
            try:
                res = VersionManager.restore_version_entries_by_copy(
                    self.db, selected_entries, custom_dest_root=custom_root, protect_current=protect_cur,
                )
            except Exception as exc:
                res = (0, [("Geri Yükleme", str(exc))])

            def _finish():
                self._is_restoring = False
                if self.winfo_exists():
                    self.destroy()
                if cb:
                    cb(res[0], res[1], custom_root)

            safe_after(self, 0, _finish)

        Thread(target=_worker, daemon=True).start()
