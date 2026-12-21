"""Toplu analiz tamamlandığında profil ve kural bazlı özet tablosunu gösteren pencere (BatchAnalysisSummaryDialog)."""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_batch_engine import (
    STATUS_ANALYZED,
    STATUS_CANCELLED,
    STATUS_FAILED,
    STATUS_SKIPPED,
    STATUS_UP_TO_DATE,
)
from ib_core.ib_mtp_service import MTPService
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import attach_tooltip, bind_treeview_column_widths, sync_window_to_parent

NOT_READY_ROW_FG = "#ff9800"
SUMMARY_RULE_ROW_FG = "#cbd5e1"


class BatchAnalysisSummaryDialog(ctk.CTkToplevel):
    """Toplu analiz tamamlandığında her profil ve altındaki kurallar için yeni, güncellenen, atlanan, filtrelenen ve silinen sayılarını hiyerarşik ağaç halinde gösteren özet penceresi."""

    def __init__(self, parent, batch_summary):
        """Toplu analiz sonuç özet penceresini profil ve kural bazlı istatistik ağacıyla açar."""
        super().__init__(parent)
        self.batch_summary = batch_summary or {}
        self.db = getattr(parent, "db", None)
        self._prof_rids = []
        self._all_expanded = True

        self.title("📊 Toplu Analiz Sonuç Özeti")
        self.geometry("1060x540")
        self.minsize(860, 400)
        sync_window_to_parent(self, parent)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())

        self._build_ui()
        self._populate_rows()

    @staticmethod
    def build_rule_summary_rows(entry):
        """Bir profil özet girdisindeki görev, atlanan ve filtrelenen öğelerden kural bazlı istatistik listesi üretir."""
        psum = (entry or {}).get("summary")
        if not isinstance(psum, dict):
            return []

        parent_status = str((entry or {}).get("status") or STATUS_SKIPPED)
        ordered_names = []
        stats_by_lower = {}

        def _ensure_rule(raw_name):
            name = str(raw_name or "").strip()
            if not name:
                return None
            low = name.lower()
            if low not in stats_by_lower:
                ordered_names.append(low)
                stats_by_lower[low] = {
                    "rule_name": name,
                    "new_count": 0,
                    "updated_count": 0,
                    "skipped_count": 0,
                    "excluded_count": 0,
                    "deleted_count": 0,
                    "total_copy_bytes": 0,
                }
            return stats_by_lower[low]

        for rname in (entry.get("analyzed_rules") or []):
            _ensure_rule(rname)

        for task in (psum.get("tasks") or []):
            bucket = _ensure_rule(task.get("rule_name"))
            if bucket is None:
                continue
            act = str(task.get("action") or "NEW").upper()
            sz = int(task.get("size_bytes", 0) or 0)
            if act == "UPDATED":
                bucket["updated_count"] += 1
            elif act == "DELETED":
                bucket["deleted_count"] += 1
            else:
                bucket["new_count"] += 1
            bucket["total_copy_bytes"] += sz

        for skp in (psum.get("skipped_items") or []):
            bucket = _ensure_rule(skp.get("rule_name"))
            if bucket is not None:
                bucket["skipped_count"] += 1

        for exc in (psum.get("excluded_items") or []):
            bucket = _ensure_rule(exc.get("rule_name"))
            if bucket is not None:
                bucket["excluded_count"] += 1

        rows = []
        for low in ordered_names:
            st = stats_by_lower[low]
            active_ops = st["new_count"] + st["updated_count"] + st["deleted_count"]
            if active_ops > 0:
                st["status"] = STATUS_ANALYZED
            elif parent_status == STATUS_CANCELLED and st["skipped_count"] == 0 and st["excluded_count"] == 0:
                st["status"] = STATUS_CANCELLED
            else:
                st["status"] = STATUS_UP_TO_DATE
            rows.append(st)
        return rows

    def _build_ui(self):
        """Üst bilgi başlığını, genişlet/daralt düğmesini, profil+kural istatistik ağacını ve alt kapatma çubuğunu oluşturur."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))

        entries = self.batch_summary.get("batch_profiles", [])
        prof_cnt = len(entries)
        rule_cnt = sum(len(self.build_rule_summary_rows(e)) for e in entries)
        tot_copy = int(self.batch_summary.get("total_copy_count", 0) or 0)
        tot_bytes = MTPService.format_file_size(int(self.batch_summary.get("total_copy_bytes", 0) or 0))
        was_cancelled = bool(self.batch_summary.get("cancelled", False))
        title_prefix = "⚠️ Toplu Analiz (Durduruldu)" if was_cancelled else "✅ Toplu Analiz Tamamlandı"
        scope_txt = f"{prof_cnt} Profil ({rule_cnt} Kural)" if rule_cnt > 0 else f"{prof_cnt} Profil"

        ctk.CTkLabel(
            hdr,
            text=f"{title_prefix} — {scope_txt}  •  Toplam İşlem: {tot_copy:,} Dosya ({tot_bytes})",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="#ffb74d" if was_cancelled else "#a5d6a7",
            anchor="w",
        ).pack(side="left")

        self.expand_toggle_btn = ctk.CTkButton(
            hdr,
            text="▴ Daralt",
            width=92,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.toggle_expand_all,
        )
        self.expand_toggle_btn.pack(side="right")
        attach_tooltip(
            self.expand_toggle_btn,
            "Tümünü Genişlet / Daralt",
            description="Profillerin altındaki kural detay satırlarını topluca açar veya kapatır.",
        )

        table_wrap = tk.Frame(self, bg="#222222")
        table_wrap.pack(fill="both", expand=True, padx=16, pady=(4, 8))

        scroll_y = ttk.Scrollbar(table_wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("BatchSum.Treeview", font=("Segoe UI", 13), rowheight=30)
        apply_treeview_heading_style(
            style, "BatchSum.Treeview.Heading", font=("Segoe UI", 13, "bold"), foreground="#90caf9"
        )

        cols = ("status", "new", "updated", "skipped", "excluded", "deleted", "total")
        self.tree = ttk.Treeview(
            table_wrap,
            columns=cols,
            show="tree headings",
            style="BatchSum.Treeview",
            yscrollcommand=scroll_y.set,
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)

        self.tree.heading("#0", text="Profil / Kural Adı", anchor="w")
        self.tree.column("#0", width=250, minwidth=170, anchor="w")

        headers = (
            ("status", "Durum", 145, 110, "center"),
            ("new", "🟢 Yeni", 95, 70, "e"),
            ("updated", "🟡 Güncellenen", 115, 80, "e"),
            ("skipped", "⚪ Atlanan", 100, 75, "e"),
            ("excluded", "🚫 Filtrelenen", 110, 80, "e"),
            ("deleted", "🗑️ Silinen", 95, 70, "e"),
            ("total", "📦 İşlem Boyutu", 130, 95, "e"),
        )
        for cid, lbl, width, minw, anc in headers:
            self.tree.heading(cid, text=lbl, anchor=anc)
            self.tree.column(cid, width=width, minwidth=minw, anchor=anc)

        self.tree.tag_configure("row_analyzed", foreground="#e6edf3", font=("Segoe UI", 12, "bold"))
        self.tree.tag_configure("row_up_to_date", foreground="#90a4ae", font=("Segoe UI", 12, "bold"))
        self.tree.tag_configure("row_warn", foreground=NOT_READY_ROW_FG, font=("Segoe UI", 12, "bold"))
        self.tree.tag_configure("row_failed", foreground="#ef5350", font=("Segoe UI", 12, "bold"))
        self.tree.tag_configure("row_rule_analyzed", foreground=SUMMARY_RULE_ROW_FG)
        self.tree.tag_configure("row_rule_up_to_date", foreground="#78909c")
        self.tree.tag_configure("row_rule_warn", foreground=NOT_READY_ROW_FG)
        self.tree.tag_configure("row_total", foreground="#90caf9", font=("Segoe UI", 12, "bold"))
        bind_treeview_column_widths(self.tree, self.db, "batch_summary_col_widths")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(2, 14))

        ctk.CTkLabel(
            footer,
            text="💡 Ana ekrandaki rozetlere tıklayıp dosyaları inceleyebilir, ardından '🚀 Toplu Yedek' ile yedeklemeyi başlatabilirsiniz.",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            anchor="w",
        ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="Kapat (ESC)",
            width=120,
            height=34,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self.destroy,
        ).pack(side="right")

    def toggle_expand_all(self):
        """Tüm profil satırlarının altındaki kural detaylarını topluca genişletir veya daraltır."""
        self._all_expanded = not bool(self._all_expanded)
        for rid in self._prof_rids:
            if self.tree.exists(rid):
                self.tree.item(rid, open=self._all_expanded)
        if hasattr(self, "expand_toggle_btn"):
            self.expand_toggle_btn.configure(text="▴ Daralt" if self._all_expanded else "▾ Genişlet")

    def _populate_rows(self):
        """Her analiz edilen profilin satırını, altında kural detay satırlarını ve en alta genel TOPLAM satırını yazar."""
        status_map = {
            STATUS_ANALYZED: ("✅ Analiz Edildi", "row_analyzed"),
            STATUS_UP_TO_DATE: ("⚪ Güncel", "row_up_to_date"),
            STATUS_SKIPPED: ("⚠️ Atlandı", "row_warn"),
            STATUS_FAILED: ("❌ Hatalı", "row_failed"),
            STATUS_CANCELLED: ("🛑 Durduruldu", "row_warn"),
        }
        rule_status_map = {
            STATUS_ANALYZED: ("✅ Analiz Edildi", "row_rule_analyzed"),
            STATUS_UP_TO_DATE: ("⚪ Güncel", "row_rule_up_to_date"),
            STATUS_CANCELLED: ("🛑 Durduruldu", "row_rule_warn"),
        }

        self._prof_rids.clear()
        tot_new = tot_upd = tot_skp = tot_exc = tot_del = tot_copy_b = 0
        tot_rules = 0

        for entry in self.batch_summary.get("batch_profiles", []):
            pname = str(entry.get("profile_name") or "")
            st_key = str(entry.get("status") or STATUS_SKIPPED)
            st_lbl, tag = status_map.get(st_key, (st_key, "row_analyzed"))
            psum = entry.get("summary") or {}

            n_c = int(psum.get("new_count", 0) or 0)
            u_c = int(psum.get("updated_count", 0) or 0)
            s_c = int(psum.get("skipped_count", 0) or 0)
            e_c = int(psum.get("excluded_count", 0) or 0)
            d_c = int(psum.get("deleted_count", 0) or 0)
            t_b = int(psum.get("total_copy_bytes", 0) or 0)

            tot_new += n_c
            tot_upd += u_c
            tot_skp += s_c
            tot_exc += e_c
            tot_del += d_c
            tot_copy_b += t_b

            prof_rid = self.tree.insert(
                "",
                "end",
                text=pname,
                values=(
                    st_lbl,
                    f"{n_c:,}",
                    f"{u_c:,}",
                    f"{s_c:,}",
                    f"{e_c:,}",
                    f"{d_c:,}",
                    MTPService.format_file_size(t_b) if (n_c + u_c + d_c) > 0 else "0 B",
                ),
                tags=(tag,),
                open=True,
            )
            self._prof_rids.append(prof_rid)

            rule_rows = self.build_rule_summary_rows(entry)
            tot_rules += len(rule_rows)
            for rr in rule_rows:
                r_lbl, r_tag = rule_status_map.get(rr["status"], (rr["status"], "row_rule_analyzed"))
                rn, ru, rs, re_c, rd, rtb = (
                    rr["new_count"],
                    rr["updated_count"],
                    rr["skipped_count"],
                    rr["excluded_count"],
                    rr["deleted_count"],
                    rr["total_copy_bytes"],
                )
                self.tree.insert(
                    prof_rid,
                    "end",
                    text=f"🏷️ {rr['rule_name']}",
                    values=(
                        r_lbl,
                        f"{rn:,}",
                        f"{ru:,}",
                        f"{rs:,}",
                        f"{re_c:,}",
                        f"{rd:,}",
                        MTPService.format_file_size(rtb) if (rn + ru + rd) > 0 else "0 B",
                    ),
                    tags=(r_tag,),
                )

        prof_cnt = len(self.batch_summary.get("batch_profiles", []))
        total_scope = f"{prof_cnt} Profil ({tot_rules} Kural)" if tot_rules > 0 else f"{prof_cnt} Profil"
        self.tree.insert(
            "",
            "end",
            text="TOPLAM",
            values=(
                total_scope,
                f"{tot_new:,}",
                f"{tot_upd:,}",
                f"{tot_skp:,}",
                f"{tot_exc:,}",
                f"{tot_del:,}",
                MTPService.format_file_size(tot_copy_b),
            ),
            tags=("row_total",),
        )
