"""Toplu Analiz profil ve kural seçim penceresi (BatchBackupDialog)."""

import os
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk

from ib_core.ib_batch_engine import (
    evaluate_profile_readiness,
    filter_profile_for_selected_rules,
    load_batch_preferences,
    save_batch_preferences,
)
from ib_ui.dialogs.ib_batch_summary_dialog import BatchAnalysisSummaryDialog, NOT_READY_ROW_FG
from ib_ui.explorer.ib_icons import IconProvider, apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import attach_tooltip, bind_treeview_column_widths, clear_treeview, sync_window_to_parent

RULE_ROW_FG = "#cbd5e1"


class BatchBackupDialog(ctk.CTkToplevel):
    """Kayıtlı yedekleme profillerini ve altındaki kuralları canlı hazırlık ön denetimi, sıralama ve kalıcı seçimle sunan Toplu Analiz penceresi."""

    def __init__(
        self,
        parent,
        db,
        profiles,
        device_list,
        on_start_callback=None,
        refresh_devices_fn=None,
        drive_check_fn=None,
        single_profile_mode=False,
    ):
        """Toplu analiz veya tek profil kural bazlı analiz seçim penceresini başlatır."""
        super().__init__(parent)
        self.app_ref = parent
        self.db = db
        self._single_profile_mode = bool(single_profile_mode)
        self._profiles_by_lower = {
            str(p.get("name") or "").strip().lower(): p
            for p in (profiles or [])
            if str(p.get("name") or "").strip()
        }
        self._device_list = list(device_list or [])
        self._on_start_callback = on_start_callback
        self._refresh_devices_fn = refresh_devices_fn
        self._drive_check_fn = drive_check_fn

        if self._single_profile_mode:
            self._ordered_names = [
                str(p.get("name") or "").strip()
                for p in (profiles or [])
                if str(p.get("name") or "").strip()
            ]
            self._saved_selected_lower = {n.lower() for n in self._ordered_names}
            self._saved_rules_by_prof_lower = {}
            wait_default = False
        else:
            prefs = load_batch_preferences(db, list(profiles or []))
            self._ordered_names = list(prefs["ordered_names"])
            self._saved_selected_lower = {n.lower() for n in prefs["selected_names"]}
            self._saved_rules_by_prof_lower = {
                k.lower(): {r.lower() for r in v}
                for k, v in (prefs.get("selected_rules_by_profile") or {}).items()
            }
            wait_default = bool(prefs["wait_after_each"])
        self._checked_map = {}
        self._rule_checked_map = {}
        self._readiness_map = {}
        self._rule_readiness_map = {}
        self._row_name_map = {}
        self._prof_rid_map = {}
        self._rule_row_map = {}
        self._rule_rid_map = {}
        self._expanded_state_map = {}
        self._all_expanded = True

        self.wait_after_each_var = tk.BooleanVar(value=wait_default)

        if self._single_profile_mode:
            prof_lbl = self._ordered_names[0] if self._ordered_names else "Profil"
            self.title(f"🎯 Kural Bazında Analiz — {prof_lbl}")
        else:
            self.title("📦 Toplu Analiz — Profil ve Kural Seçimi")
        self.geometry("1140x620")
        self.minsize(960, 490)
        sync_window_to_parent(self, parent)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())

        self._build_ui()
        self._evaluate_and_populate(use_saved_selection=True)

    def _build_ui(self):
        """Başlık, üst kontrol çubuğu, hiyerarşik profil/kural ağacı, bekleme seçeneği ve alt aksiyon çubuğunu oluşturur."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))

        hdr_text = (
            f"🎯 Kural Bazında Analiz — {self._ordered_names[0]}"
            if (self._single_profile_mode and self._ordered_names)
            else "📦 Toplu Analiz Edilecek Profil ve Kuralları Seçin"
        )
        ctk.CTkLabel(
            hdr,
            text=hdr_text,
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#90caf9",
        ).pack(side="left")

        btn_refresh = ctk.CTkButton(
            hdr, text="🔄 Yenile", width=92, height=30, fg_color="#37474f", hover_color="#455a64",
            command=self.refresh_readiness,
        )
        btn_refresh.pack(side="right", padx=(6, 0))

        self.expand_toggle_btn = ctk.CTkButton(
            hdr, text="▴ Daralt", width=86, height=30, fg_color="#37474f", hover_color="#455a64",
            command=self.toggle_expand_all,
        )
        self.expand_toggle_btn.pack(side="right", padx=(4, 2))

        reorder_tips = []
        if not self._single_profile_mode:
            btn_down = ctk.CTkButton(
                hdr, text="▼", width=32, height=30, fg_color="#37474f", hover_color="#455a64",
                command=lambda: self.move_selected_row(1),
            )
            btn_down.pack(side="right", padx=2)
            btn_up = ctk.CTkButton(
                hdr, text="▲", width=32, height=30, fg_color="#37474f", hover_color="#455a64",
                command=lambda: self.move_selected_row(-1),
            )
            btn_up.pack(side="right", padx=2)
            reorder_tips = [
                (btn_up, "Sırada Yukarı Taşı", "Seçili profili analiz ve yedekleme sırasında bir üst basamağa taşır."),
                (btn_down, "Sırada Aşağı Taşı", "Seçili profili analiz ve yedekleme sırasında bir alt basamağa taşır."),
            ]

        btn_none = ctk.CTkButton(
            hdr, text="−", width=32, height=30, fg_color="#455a64", hover_color="#37474f",
            font=ctk.CTkFont(size=16, weight="bold"), command=lambda: self.set_all_ready(False),
        )
        btn_none.pack(side="right", padx=(2, 8))

        btn_all = ctk.CTkButton(
            hdr, text="+", width=32, height=30, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=16, weight="bold"), command=lambda: self.set_all_ready(True),
        )
        btn_all.pack(side="right", padx=2)

        for w_btn, t_title, t_desc in [
            (btn_all, "Tüm Hazırları Seç", "Hazır durumundaki tüm profil ve kuralları topluca işaretler."),
            (btn_none, "Seçimi Temizle", "Tüm profil ve kural işaretlerini kaldırır."),
            *reorder_tips,
            (self.expand_toggle_btn, "Tümünü Genişlet / Daralt", "Profillerin altındaki kural satırlarını topluca açar veya kapatır."),
            (btn_refresh, "Cihaz ve Diskleri Yenile", "Bağlı cihazları ve hedef sürücüleri yeniden tarayıp hazırlık durumunu günceller."),
        ]:
            attach_tooltip(w_btn, t_title, description=t_desc)

        ctk.CTkLabel(
            self,
            text="Not: Profil kutusuna tıklamak altındaki tüm hazır kuralları seçer/kaldırır; turuncu satırlar hazır olmadığı (pasif kural veya cihaz/disk çevrimdışı) için işaretlenemez.",
            font=ctk.CTkFont(size=13),
            text_color="#ffb74d",
            anchor="w",
        ).pack(fill="x", padx=18, pady=(0, 6))

        table_wrap = tk.Frame(self, bg="#222222")
        table_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        scroll_y = ttk.Scrollbar(table_wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("BatchProf.Treeview", font=("Segoe UI", 13), rowheight=32)
        apply_treeview_heading_style(
            style, "BatchProf.Treeview.Heading", font=("Segoe UI", 13, "bold"), foreground="#90caf9"
        )

        self.tree = ttk.Treeview(
            table_wrap,
            columns=("device", "target", "rules", "status"),
            show="tree headings",
            style="BatchProf.Treeview",
            selectmode="browse",
            yscrollcommand=scroll_y.set,
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)

        self.tree.heading("#0", text="Profil / Kural Adı", anchor="w")
        self.tree.heading("device", text="Kaynak Cihaz / Kural Yolu", anchor="w")
        self.tree.heading("target", text="Hedef Cihaz / Kural Yolu", anchor="w")
        self.tree.heading("rules", text="Kurallar", anchor="center")
        self.tree.heading("status", text="Hazırlık Durumu", anchor="w")

        self.tree.column("#0", width=250, minwidth=160, anchor="w")
        self.tree.column("device", width=240, minwidth=140, anchor="w")
        self.tree.column("target", width=240, minwidth=140, anchor="w")
        self.tree.column("rules", width=75, minwidth=65, stretch=False, anchor="center")
        self.tree.column("status", width=280, minwidth=180, anchor="w")

        self.tree.tag_configure("row_not_ready", foreground=NOT_READY_ROW_FG)
        self.tree.tag_configure("row_rule", foreground=RULE_ROW_FG)
        bind_treeview_column_widths(self.tree, self.db, "batch_profile_col_widths")

        self.tree.bind("<Button-1>", self._on_tree_click)
        self.tree.bind("<space>", self._on_tree_space)
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        if not self._single_profile_mode:
            opt_bar = ctk.CTkFrame(self, fg_color="#232730", corner_radius=8)
            opt_bar.pack(fill="x", padx=16, pady=(2, 8))

            self.wait_chk = ctk.CTkCheckBox(
                opt_bar,
                text="⏸️ Her yedeklemeden sonra bekle (Açıklama yazma / kontrol için her profil yedeklemesi tamamlanınca durakla)",
                variable=self.wait_after_each_var,
                font=ctk.CTkFont(size=13, weight="bold"),
            )
            self.wait_chk.pack(side="left", padx=14, pady=10)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(2, 14))

        self.summary_lbl = ctk.CTkLabel(
            footer,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#90caf9",
        )
        self.summary_lbl.pack(side="left")

        self.start_btn = ctk.CTkButton(
            footer,
            text="🔍 Başla",
            width=180,
            height=36,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            command=self.on_start_clicked,
        )
        self.start_btn.pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            footer,
            text="İptal",
            width=100,
            height=36,
            fg_color="#455a64",
            hover_color="#37474f",
            command=self.destroy,
        ).pack(side="right")

    @staticmethod
    def _format_rule_source_path(rule):
        """Kuralın kaynak klasör yolunu tablo sütunu için okunabilir biçimde döndürür."""
        src = str((rule or {}).get("source_display") or "\\".join((rule or {}).get("source_path") or [])).strip()
        return src or "-"

    @staticmethod
    def _format_rule_target_path(rule):
        """Kuralın hedef klasör yolunu tablo sütunu için okunabilir biçimde döndürür."""
        tgt = str((rule or {}).get("target_dir") or "").strip()
        return os.path.normpath(tgt) if tgt else "-"

    def _format_profile_target_devices(self, rules):
        """Profil kurallarının hedef sürücülerini bağlı cihaz listesiyle eşleştirerek hedef cihaz özetini döndürür."""
        dev_by_drive = {}
        for dev in (self._device_list or []):
            dtype = str(dev.get("type") or "").strip()
            dname = str(dev.get("name") or "").strip()
            dpath = str(dev.get("path") or "").strip()
            drv = os.path.splitdrive(os.path.normpath(dpath))[0].upper() if dpath else ""
            if not drv and "(" in dname and ":)" in dname:
                idx = dname.rfind(":)")
                if idx >= 1 and dname[idx - 1].isalpha():
                    drv = f"{dname[idx - 1].upper()}:"
            if drv and drv not in dev_by_drive:
                dev_by_drive[drv] = f"[{dtype}] {dname}" if (dtype and dname) else (dname or drv)

        labels = []
        seen = set()
        for rule in (rules or []):
            tgt = str((rule or {}).get("target_dir") or "").strip()
            if not tgt:
                continue
            drv = os.path.splitdrive(os.path.normpath(tgt))[0].upper()
            if drv:
                lbl = dev_by_drive.get(drv) or f"[DISK/USB] {drv}"
            else:
                lbl = tgt
            key = lbl.lower()
            if key not in seen:
                seen.add(key)
                labels.append(lbl)
        return ", ".join(labels) if labels else "-"

    def _capture_expanded_states(self):
        """Yeniden doldurma öncesinde her profilin ağaçta açık/kapalı durumunu saklar."""
        for pname, rid in self._prof_rid_map.items():
            if self.tree.exists(rid):
                self._expanded_state_map[pname] = bool(self.tree.item(rid, "open"))

    def _compute_profile_visual_state(self, pname):
        """Bir profilin seçili hazır kural sayısına göre (any_checked, icon_key, sel_cnt, ready_cnt) döndürür."""
        readiness = self._readiness_map.get(pname)
        if not readiness or not readiness.ready:
            return False, "chk_locked", 0, 0
        ready_keys = [rr.rule_key for rr in readiness.rule_readiness if rr.ready]
        if not ready_keys:
            return False, "chk_locked", 0, 0
        sel_cnt = sum(1 for rk in ready_keys if self._rule_checked_map.get((pname, rk), False))
        if sel_cnt == 0:
            return False, "chk_off", 0, len(ready_keys)
        if sel_cnt == len(ready_keys):
            return True, "chk_on", sel_cnt, len(ready_keys)
        return True, "chk_partial", sel_cnt, len(ready_keys)

    def _update_profile_row_visual(self, pname):
        """Profil satırının üç durumlu ikonunu, _checked_map değerini ve kural sayacını günceller."""
        any_chk, icon_key, sel_cnt, _ready_cnt = self._compute_profile_visual_state(pname)
        self._checked_map[pname] = any_chk
        rid = self._prof_rid_map.get(pname)
        readiness = self._readiness_map.get(pname)
        if rid and self.tree.exists(rid) and readiness:
            vals = list(self.tree.item(rid, "values") or ("", "", "", ""))
            if len(vals) >= 3:
                vals[2] = f"{sel_cnt} / {readiness.total_rules_count}"
            self.tree.item(rid, image=IconProvider.get_icon(self, icon_key), values=tuple(vals))

    def _evaluate_and_populate(self, use_saved_selection=False, preserve_focus_name=None):
        """Tüm profil ve kurallar için canlı hazırlık durumunu hesaplar ve hiyerarşik ağacı doldurur."""
        if not use_saved_selection:
            self._capture_expanded_states()
        self._readiness_map.clear()
        self._rule_readiness_map.clear()
        self._row_name_map.clear()
        self._prof_rid_map.clear()
        self._rule_row_map.clear()
        self._rule_rid_map.clear()
        clear_treeview(self.tree)

        focus_rid = None
        for pname in self._ordered_names:
            prof = self._profiles_by_lower.get(pname.lower())
            if not prof:
                continue
            readiness = evaluate_profile_readiness(prof, self._device_list, drive_check_fn=self._drive_check_fn)
            self._readiness_map[pname] = readiness
            rules_list = list(prof.get("rules") or [])

            saved_rule_set = self._saved_rules_by_prof_lower.get(pname.lower())
            prof_was_saved = pname.lower() in self._saved_selected_lower

            for rr in readiness.rule_readiness:
                r_key = (pname, rr.rule_key)
                self._rule_readiness_map[r_key] = rr
                if not rr.ready:
                    self._rule_checked_map[r_key] = False
                elif use_saved_selection:
                    if saved_rule_set is not None:
                        self._rule_checked_map[r_key] = rr.rule_key.lower() in saved_rule_set
                    else:
                        self._rule_checked_map[r_key] = prof_was_saved
                else:
                    self._rule_checked_map[r_key] = bool(self._rule_checked_map.get(r_key, False))

            any_chk, icon_key, sel_cnt, _ready_cnt = self._compute_profile_visual_state(pname)
            self._checked_map[pname] = any_chk
            row_tags = () if readiness.ready else ("row_not_ready",)

            p_dtype = str(prof.get("device_type") or "MTP").strip()
            p_dname = str(prof.get("device_name") or "").strip()
            dev_disp = f"[{p_dtype}] {p_dname}" if p_dname else f"[{p_dtype}] (Genel)"
            target_dev_disp = self._format_profile_target_devices(rules_list)
            rules_disp = f"{sel_cnt} / {readiness.total_rules_count}"
            is_open = self._expanded_state_map.get(pname, True)

            rid = self.tree.insert(
                "",
                "end",
                text=f"  {pname}",
                image=IconProvider.get_icon(self, icon_key),
                values=(dev_disp, target_dev_disp, rules_disp, readiness.status_label),
                tags=row_tags,
                open=is_open,
            )
            self._row_name_map[rid] = pname
            self._prof_rid_map[pname] = rid
            if preserve_focus_name and pname == preserve_focus_name:
                focus_rid = rid

            for rr in readiness.rule_readiness:
                rule_obj = rules_list[rr.rule_index] if 0 <= rr.rule_index < len(rules_list) else {}
                r_checked = bool(self._rule_checked_map.get((pname, rr.rule_key), False))
                r_icon = "chk_locked" if not rr.ready else ("chk_on" if r_checked else "chk_off")
                r_tags = ("row_rule",) if rr.ready else ("row_not_ready",)
                r_state_txt = "Aktif" if rr.is_active else "Pasif"
                child_rid = self.tree.insert(
                    rid,
                    "end",
                    text=f"  🏷️ {rr.rule_name}",
                    image=IconProvider.get_icon(self, r_icon),
                    values=(
                        self._format_rule_source_path(rule_obj),
                        self._format_rule_target_path(rule_obj),
                        r_state_txt,
                        rr.status_label,
                    ),
                    tags=r_tags,
                )
                self._rule_row_map[child_rid] = (pname, rr.rule_key)
                self._rule_rid_map[(pname, rr.rule_key)] = child_rid

        if focus_rid:
            self.tree.selection_set(focus_rid)
            self.tree.focus(focus_rid)
            self.tree.see(focus_rid)
        self._refresh_footer_state()

    def _refresh_footer_state(self):
        """Alt durum özetini (seçili profil ve kural sayısı) ve Başla düğmesinin aktiflik/metin durumunu günceller."""
        ready_cnt = sum(1 for r in self._readiness_map.values() if r.ready)
        not_ready_cnt = len(self._readiness_map) - ready_cnt
        selected_prof_cnt = 0
        selected_rule_cnt = 0
        for pname in self._ordered_names:
            readiness = self._readiness_map.get(pname)
            if not readiness or not readiness.ready:
                continue
            p_sel_rules = sum(
                1 for rr in readiness.rule_readiness
                if rr.ready and self._rule_checked_map.get((pname, rr.rule_key), False)
            )
            if p_sel_rules > 0:
                selected_prof_cnt += 1
                selected_rule_cnt += p_sel_rules

        info_txt = f"☑️ Seçili: {selected_prof_cnt} Profil ({selected_rule_cnt} Kural)  •  🟢 Hazır: {ready_cnt}"
        if not_ready_cnt > 0:
            info_txt += f"  •  ⚠️ Hazır Değil: {not_ready_cnt}"
        self.summary_lbl.configure(text=info_txt)

        if selected_rule_cnt > 0:
            self.start_btn.configure(
                state="normal",
                text=f"🔍 Başla ({selected_prof_cnt}P / {selected_rule_cnt}K)",
                fg_color="#2e7d32",
            )
        else:
            self.start_btn.configure(state="disabled", text="🔍 Başla", fg_color="#4a4d52")

    def toggle_profile_check(self, profile_name):
        """Hazır statüdeki bir profilin altındaki tüm hazır kuralları topluca işaretler veya kaldırır."""
        readiness = self._readiness_map.get(profile_name)
        if not readiness or not readiness.ready:
            return False
        ready_keys = [rr.rule_key for rr in readiness.rule_readiness if rr.ready]
        if not ready_keys:
            return False
        all_checked = all(self._rule_checked_map.get((profile_name, rk), False) for rk in ready_keys)
        target_state = not all_checked
        for rk in ready_keys:
            self._rule_checked_map[(profile_name, rk)] = target_state
            c_rid = self._rule_rid_map.get((profile_name, rk))
            if c_rid and self.tree.exists(c_rid):
                self.tree.item(c_rid, image=IconProvider.get_icon(self, "chk_on" if target_state else "chk_off"))
        self._update_profile_row_visual(profile_name)
        self._refresh_footer_state()
        return True

    def toggle_rule_check(self, profile_name, rule_key):
        """Hazır statüdeki tek bir kuralın seçim işaretini değiştirir ve üst profilin üç durumlu ikonunu günceller."""
        rr = self._rule_readiness_map.get((profile_name, rule_key))
        if not rr or not rr.ready:
            return False
        new_state = not bool(self._rule_checked_map.get((profile_name, rule_key), False))
        self._rule_checked_map[(profile_name, rule_key)] = new_state
        c_rid = self._rule_rid_map.get((profile_name, rule_key))
        if c_rid and self.tree.exists(c_rid):
            self.tree.item(c_rid, image=IconProvider.get_icon(self, "chk_on" if new_state else "chk_off"))
        self._update_profile_row_visual(profile_name)
        self._refresh_footer_state()
        return True

    def toggle_expand_all(self):
        """Tüm profil satırlarını ağaçta topluca genişletir veya daraltır."""
        self._all_expanded = not bool(self._all_expanded)
        for pname, rid in self._prof_rid_map.items():
            if self.tree.exists(rid):
                self.tree.item(rid, open=self._all_expanded)
                self._expanded_state_map[pname] = self._all_expanded
        if hasattr(self, "expand_toggle_btn"):
            self.expand_toggle_btn.configure(text="▴ Daralt" if self._all_expanded else "▾ Genişlet")

    def _on_tree_click(self, event):
        """Ağaç okuna basılmadıysa satırın profil veya kural onay kutusunu tersine çevirir."""
        region = self.tree.identify_region(event.x, event.y)
        if region not in ("tree", "cell"):
            return
        element = str(self.tree.identify_element(event.x, event.y) or "").lower()
        if "indicator" in element:
            return
        rid = self.tree.identify_row(event.y)
        if not rid:
            return
        if region == "tree":
            if rid in self._row_name_map:
                self.toggle_profile_check(self._row_name_map[rid])
            elif rid in self._rule_row_map:
                pname, rkey = self._rule_row_map[rid]
                self.toggle_rule_check(pname, rkey)

    def _on_tree_double_click(self, event):
        """Satıra çift tıklandığında (hazırsa) ilgili profil veya kuralın işaretini tersine çevirir."""
        element = str(self.tree.identify_element(event.x, event.y) or "").lower()
        if "indicator" in element:
            return None
        rid = self.tree.identify_row(event.y)
        if not rid:
            return "break"
        if rid in self._row_name_map:
            self.toggle_profile_check(self._row_name_map[rid])
        elif rid in self._rule_row_map:
            pname, rkey = self._rule_row_map[rid]
            self.toggle_rule_check(pname, rkey)
        return "break"

    def _on_tree_space(self, _event=None):
        """Space tuşuyla odaktaki hazır profil veya kuralın işaret durumunu değiştirir."""
        sel = self.tree.selection()
        if not sel:
            return "break"
        rid = sel[0]
        if rid in self._row_name_map:
            self.toggle_profile_check(self._row_name_map[rid])
        elif rid in self._rule_row_map:
            pname, rkey = self._rule_row_map[rid]
            self.toggle_rule_check(pname, rkey)
        return "break"

    def set_all_ready(self, state):
        """Yalnızca HAZIR statüdeki tüm profil ve kuralları topluca işaretler veya tüm işaretleri temizler."""
        target = bool(state)
        for pname in self._ordered_names:
            readiness = self._readiness_map.get(pname)
            if not readiness or not readiness.ready:
                continue
            for rr in readiness.rule_readiness:
                if not rr.ready:
                    continue
                self._rule_checked_map[(pname, rr.rule_key)] = target
                c_rid = self._rule_rid_map.get((pname, rr.rule_key))
                if c_rid and self.tree.exists(c_rid):
                    self.tree.item(c_rid, image=IconProvider.get_icon(self, "chk_on" if target else "chk_off"))
            self._update_profile_row_visual(pname)
        self._refresh_footer_state()

    def move_selected_row(self, delta):
        """Seçili profili (veya seçili kuralın ait olduğu profili) sırada bir basamak yukarı (-1) veya aşağı (+1) taşır."""
        sel = self.tree.selection()
        if not sel:
            return False
        rid = sel[0]
        if rid in self._row_name_map:
            pname = self._row_name_map[rid]
        elif rid in self._rule_row_map:
            pname = self._rule_row_map[rid][0]
        else:
            return False
        if pname not in self._ordered_names:
            return False
        idx = self._ordered_names.index(pname)
        new_idx = idx + int(delta)
        if not (0 <= new_idx < len(self._ordered_names)):
            return False
        self._ordered_names[idx], self._ordered_names[new_idx] = (
            self._ordered_names[new_idx],
            self._ordered_names[idx],
        )
        self._evaluate_and_populate(use_saved_selection=False, preserve_focus_name=pname)
        return True

    def refresh_readiness(self):
        """Bağlı cihaz listesini isteğe bağlı yenileyip tüm profil ve kuralların hazırlık statüsünü yeniden denetler."""
        if callable(self._refresh_devices_fn):
            refreshed = self._refresh_devices_fn()
            if isinstance(refreshed, list):
                self._device_list = refreshed
        self._evaluate_and_populate(use_saved_selection=False)

    def get_selected_rules_by_profile(self):
        """Tablo sırasına göre her profil için işaretli ve HAZIR olan kural anahtarlarını sözlük olarak döndürür."""
        selected_map = {}
        for pname in self._ordered_names:
            readiness = self._readiness_map.get(pname)
            if not readiness or not readiness.ready:
                continue
            chosen_keys = [
                rr.rule_key for rr in readiness.rule_readiness
                if rr.ready and self._rule_checked_map.get((pname, rr.rule_key), False)
            ]
            if chosen_keys:
                selected_map[pname] = chosen_keys
        return selected_map

    def get_selected_ready_profiles(self):
        """Tablo sırasına göre yalnızca işaretli ve HAZIR kurallarını içeren profil sözlüklerini döndürür."""
        selected_map = self.get_selected_rules_by_profile()
        result = []
        for pname, r_keys in selected_map.items():
            prof = self._profiles_by_lower.get(pname.lower())
            if prof:
                filtered = filter_profile_for_selected_rules(prof, r_keys)
                if filtered.get("rules"):
                    result.append(filtered)
        return result

    def on_start_clicked(self):
        """Son an kural/cihaz/disk hazırlık denetimini yapıp tercihleri kaydeder ve toplu analiz geri-çağırımını tetikler."""
        selected_rules_map = self.get_selected_rules_by_profile()
        chosen_names = list(selected_rules_map.keys())
        if not chosen_names:
            messagebox.showwarning("Kural Seçilmedi", "Lütfen analiz için en az bir hazır profil kuralı seçin.", parent=self)
            return

        ready_profiles = []
        dropped = []
        for pname in chosen_names:
            prof = self._profiles_by_lower.get(pname.lower())
            if not prof:
                continue
            filtered_prof = filter_profile_for_selected_rules(prof, selected_rules_map[pname])
            recheck = evaluate_profile_readiness(filtered_prof, self._device_list, drive_check_fn=self._drive_check_fn)
            if recheck.ready:
                # Son anda bazı kurallar çevrimdışı olduysa sadece hazır kalanları geçir
                ready_keys = [rr.rule_key for rr in recheck.rule_readiness if rr.ready]
                ready_filtered = filter_profile_for_selected_rules(filtered_prof, ready_keys)
                if ready_filtered.get("rules"):
                    ready_profiles.append(ready_filtered)
                for rr in recheck.rule_readiness:
                    if not rr.ready:
                        dropped.append((f"{pname} / {rr.rule_name}", rr.status_label))
            else:
                dropped.append((pname, recheck.status_label))

        if dropped:
            dropped_lines = "\n".join(f"• {n}: {st}" for n, st in dropped)
            if not ready_profiles:
                messagebox.showwarning(
                    "Hazır Profil/Kural Kalmadı",
                    f"Seçili profil/kurallar artık hazır değil:\n\n{dropped_lines}",
                    parent=self,
                )
                self._evaluate_and_populate(use_saved_selection=False)
                return
            if not messagebox.askyesno(
                "Bazı Seçimler Çevrimdışı Oldu",
                f"Şu seçimler şu an hazır olmadığı için atlanacak:\n\n{dropped_lines}\n\n"
                f"Kalan {len(ready_profiles)} hazır profil ile devam edilsin mi?",
                icon="warning",
                parent=self,
            ):
                self._evaluate_and_populate(use_saved_selection=False)
                return

        wait_val = False if self._single_profile_mode else bool(self.wait_after_each_var.get())
        if not self._single_profile_mode:
            save_batch_preferences(
                self.db,
                self._ordered_names,
                chosen_names,
                wait_after_each=wait_val,
                selected_rules_by_profile=selected_rules_map,
            )
        cb = self._on_start_callback
        self.destroy()
        if callable(cb):
            cb(ready_profiles, wait_val)
