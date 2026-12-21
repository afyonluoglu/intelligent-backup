import os
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_core.ib_mtp_service import MTPService
from ib_ui.restore.ib_restore_tabs import RESTORE_TABLE_FONT_SIZE, RESTORE_TABLE_HEADING_FONT_SIZE
from ib_ui.dialogs.ib_row_detail_dialog import bind_treeview_row_details
from ib_core.ib_version_manager import VersionManager, VERSION_FOLDER_NAME


class VersionStorageTabMixin:
    """RestoreVersionDialog penceresinin 'Versiyon Depolama Yöneticisi' sekmesini ve toplu temizlik aksiyonlarını yöneten Mixin."""

    def _build_storage_tab(self, parent):
        """3. Sekme: Tüm profillerdeki _ib_versions disk kullanımını ve saklama politikası temizliğini oluşturur."""
        self.storage_row_map = {}

        cards_row = ctk.CTkFrame(parent, fg_color="transparent")
        cards_row.pack(fill="x", padx=8, pady=(8, 6))

        self.storage_total_count_lbl = self._create_storage_stat_card(
            cards_row, "📦 Toplam Korunan Eski Sürüm", "0 Dosya", "#17385c", "#90caf9"
        )
        self.storage_total_size_lbl = self._create_storage_stat_card(
            cards_row, "💾 Toplam '_ib_versions' Disk Alanı", "0 B", "#4a3b10", "#ffe082"
        )
        self.storage_active_policy_lbl = self._create_storage_stat_card(
            cards_row, "🛡️ Saklama Politikası Tanımlı Profil", "0 / 0 Profil", "#1b3a24", "#a5d6a7"
        )

        table_card = ctk.CTkFrame(parent)
        table_card.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        ctk.CTkLabel(
            table_card,
            text="📊 Profiller Bazında '_ib_versions' Versiyon Depolama ve Saklama Politikası Durumu",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(8, 4))

        wrap = tk.Frame(table_card, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure(
            "StorageDash.Treeview",
            font=("Segoe UI", RESTORE_TABLE_FONT_SIZE),
            rowheight=max(30, RESTORE_TABLE_FONT_SIZE * 2 + 6),
        )
        apply_treeview_heading_style(
            style, "StorageDash.Treeview.Heading", font=("Segoe UI", RESTORE_TABLE_HEADING_FONT_SIZE, "bold")
        )

        self.storage_tree = ttk.Treeview(
            wrap,
            columns=("profile", "roots", "status", "ver_count", "ver_size", "policy", "date_range"),
            show="headings",
            style="StorageDash.Treeview",
            selectmode="browse",
            yscrollcommand=scroll_y.set,
        )
        self.storage_tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.storage_tree.yview)

        cols = [
            ("profile", "Profil Adı", 185, "w"),
            ("roots", "Hedef Kök Dizin(ler)", 230, "w"),
            ("status", "Disk Durumu", 120, "center"),
            ("ver_count", "Eski Sürüm", 105, "center"),
            ("ver_size", "Kapladığı Alan", 115, "e"),
            ("policy", "Saklama Politikası", 215, "w"),
            ("date_range", "Tarih Aralığı (En Eski → En Yeni)", 215, "center"),
        ]
        for cid, heading_txt, width_px, anchor in cols:
            self.storage_tree.heading(cid, text=heading_txt)
            self.storage_tree.column(cid, width=width_px, anchor=anchor)

        self.storage_tree.bind("<<TreeviewSelect>>", self.on_storage_row_selected)
        bind_treeview_row_details(self.storage_tree, self, title="Versiyon Depolama Satır Detayı")

        btn_bar = ctk.CTkFrame(parent, fg_color="#23272e", corner_radius=8)
        btn_bar.pack(fill="x", padx=8, pady=(0, 6))

        self.cleanup_sel_policy_btn = ctk.CTkButton(
            btn_bar,
            text="🧹 Seçili Profili Politikalara Göre Temizle",
            width=260,
            height=34,
            fg_color="#1f538d",
            hover_color="#14375e",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.cleanup_selected_profile_by_policy_action,
        )
        self.cleanup_sel_policy_btn.pack(side="left", padx=(10, 6), pady=8)

        self.cleanup_all_policy_btn = ctk.CTkButton(
            btn_bar,
            text="🧹 Tüm Profilleri Politikalara Göre Temizle",
            width=255,
            height=34,
            fg_color="#00695c",
            hover_color="#004d40",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.cleanup_all_profiles_by_policy_action,
        )
        self.cleanup_all_policy_btn.pack(side="left", padx=6, pady=8)

        self.purge_sel_all_btn = ctk.CTkButton(
            btn_bar,
            text="🗑️ Seçili Profilin Tüm Geçmiş Sürümlerini Temizle (Güncel Yedeği Koru)",
            width=395,
            height=34,
            fg_color="#b71c1c",
            hover_color="#7f0000",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.purge_selected_profile_versions_action,
        )
        self.purge_sel_all_btn.pack(side="left", padx=6, pady=8)

        self.open_ver_dir_btn = ctk.CTkButton(
            btn_bar,
            text="📂 '_ib_versions' Aç",
            width=145,
            height=34,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self.open_selected_profile_versions_folder,
        )
        self.open_ver_dir_btn.pack(side="right", padx=(6, 10), pady=8)

    @staticmethod
    def _create_storage_stat_card(parent, title, initial_val, bg_color, title_color):
        """Depolama yöneticisi üst özet kartlarından birini oluşturur ve değer etiketini döndürür."""
        card = ctk.CTkFrame(parent, fg_color=bg_color, corner_radius=8)
        card.pack(side="left", fill="x", expand=True, padx=4)
        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=12), text_color=title_color
        ).pack(padx=12, pady=(8, 2))
        val_lbl = ctk.CTkLabel(
            card, text=initial_val, font=ctk.CTkFont(size=18, weight="bold"), text_color="#ffffff"
        )
        val_lbl.pack(padx=12, pady=(0, 8))
        return val_lbl

    def refresh_storage_dashboard(self):
        """Depolama yöneticisi sekmesindeki özet kartları ve profil tablosunu günceller."""
        if not hasattr(self, "storage_tree"):
            return
        rows = VersionManager.get_storage_dashboard_rows(self.db)
        total_cnt = sum(r["version_count"] for r in rows)
        total_bytes = sum(r["version_bytes"] for r in rows)
        policy_cnt = sum(1 for r in rows if r["has_policy_limits"])
        total_profs = len(rows)

        self.storage_total_count_lbl.configure(text=f"{total_cnt:,} Dosya")
        self.storage_total_size_lbl.configure(text=MTPService.format_file_size(total_bytes))
        self.storage_active_policy_lbl.configure(text=f"{policy_cnt} / {total_profs} Profil")

        self.storage_row_map.clear()
        for rid in self.storage_tree.get_children():
            self.storage_tree.delete(rid)

        for r in rows:
            roots_txt = "; ".join(r["target_roots"]) if r["target_roots"] else "-"
            status_txt = "🟢 Takılı" if r["is_online"] else ("🔌 Çevrimdışı" if r["target_roots"] else "ℹ️ Hedef Yok")
            cnt_txt = f"{r['version_count']:,} dosya"
            if r["deleted_reason_count"] > 0:
                cnt_txt += f" ({r['deleted_reason_count']} silinen)"
            sz_txt = MTPService.format_file_size(r["version_bytes"])
            old_s = (r["oldest_version_at"] or "").replace("T", " ")[:16]
            new_s = (r["newest_version_at"] or "").replace("T", " ")[:16]
            date_txt = f"{old_s} → {new_s}" if old_s and new_s else "-"

            rid = self.storage_tree.insert(
                "",
                "end",
                values=(
                    r["profile_display"],
                    roots_txt,
                    status_txt,
                    cnt_txt,
                    sz_txt,
                    r["policy_summary"],
                    date_txt,
                ),
            )
            self.storage_row_map[rid] = r

        children = self.storage_tree.get_children()
        if children:
            self.storage_tree.selection_set(children[0])
        self.on_storage_row_selected()

    def _get_selected_storage_row(self):
        """Depolama yöneticisi tablosunda seçili olan profil özet satırını döndürür."""
        if not hasattr(self, "storage_tree"):
            return None
        sel = self.storage_tree.selection()
        if sel and sel[0] in self.storage_row_map:
            return self.storage_row_map[sel[0]]
        return None

    def on_storage_row_selected(self, _event=None):
        """Depolama tablosunda seçim değiştiğinde alt butonların durumunu günceller."""
        row = self._get_selected_storage_row()
        has_row = row is not None
        has_versions = bool(row and row.get("version_count", 0) > 0)
        if hasattr(self, "cleanup_sel_policy_btn"):
            self.cleanup_sel_policy_btn.configure(state="normal" if has_row else "disabled")
        if hasattr(self, "purge_sel_all_btn"):
            self.purge_sel_all_btn.configure(state="normal" if has_versions else "disabled")
        if hasattr(self, "open_ver_dir_btn"):
            self.open_ver_dir_btn.configure(state="normal" if (row and row.get("target_roots")) else "disabled")

    def cleanup_selected_profile_by_policy_action(self):
        """Seçili profilin tanımlı saklama politikasına (maks. sürüm, gün, kota) göre eski sürümleri temizler."""
        row = self._get_selected_storage_row()
        if not row:
            return
        pname = row["profile_name"]
        if not row.get("has_policy_limits"):
            messagebox.showinfo(
                "Politika Limiti Tanımlı Değil",
                f"'{row['profile_display']}' için tanımlı bir saklama sınırı (maks. sürüm, gün veya GB kota) bulunmuyor.\n\n"
                "Profil düzenleme penceresindeki 'Versiyonlama & Saklama Politikası' sekmesinden limit tanımlayabilirsiniz.",
                parent=self,
            )
            return
        if not row.get("is_online"):
            messagebox.showwarning(
                "Hedef Disk Takılı Değil",
                "Seçili profilin hedef diski şu anda bilgisayara takılı değil.",
                parent=self,
            )
            return

        ans = messagebox.askyesno(
            "Politikalara Göre Temizle",
            f"🗂️ Profil: {row['profile_display']}\n"
            f"🛡️ Politika: {row['policy_summary']}\n\n"
            "Tanımlı saklama politikası kurallarına uymayan fazla veya süresi dolmuş eski sürümler '_ib_versions' altından temizlenecek.\n"
            "(Ana hedefteki güncel yedek dosyalarınıza dokunulmaz.)\n\nDevam etmek istiyor musunuz?",
            parent=self,
        )
        if not ans:
            return

        self._run_storage_cleanup_async(
            f"⏳ '{row['profile_display']}' için politika temizliği yapılıyor...",
            lambda: VersionManager.run_retention_cleanup_with_report(self.db, profile_name=pname),
            "Politika Temizliği Tamamlandı",
            lambda dc, fb: f"✅ '{row['profile_display']}' için {dc} adet eski sürüm ({MTPService.format_file_size(fb)}) temizlendi.",
        )

    def cleanup_all_profiles_by_policy_action(self):
        """Tüm profillerde tanımlı saklama politikalarını çalıştırarak eski sürümleri temizler."""
        if getattr(self, "_is_storage_cleaning", False):
            return
        ans = messagebox.askyesno(
            "Tüm Profilleri Politikalara Göre Temizle",
            "Saklama politikası tanımlı tüm profiller taranarak limit dışı kalan eski sürümler '_ib_versions' klasörlerinden temizlenecek.\n"
            "(Takılı olmayan disklerdeki verilere ve ana hedefteki güncel yedeklere dokunulmaz.)\n\nOnaylıyor musunuz?",
            parent=self,
        )
        if not ans:
            return

        self._run_storage_cleanup_async(
            "⏳ Tüm profillerde toplu politika temizliği yapılıyor...",
            lambda: VersionManager.run_retention_cleanup_with_report(self.db, profile_name=None),
            "Toplu Politika Temizliği Tamamlandı",
            lambda dc, fb: f"✅ Tüm profillerde toplam {dc} adet eski sürüm ({MTPService.format_file_size(fb)}) temizlendi.",
        )

    def purge_selected_profile_versions_action(self):
        """Seçili profilin tüm geçmiş versiyonlarını (ana hedefteki güncel yedeği koruyarak) kalıcı olarak temizler."""
        if getattr(self, "_is_storage_cleaning", False):
            return
        row = self._get_selected_storage_row()
        if not row or row.get("version_count", 0) <= 0:
            return
        if not row.get("is_online"):
            messagebox.showwarning(
                "Hedef Disk Takılı Değil",
                "Geçmiş sürümlerin diskten silinebilmesi için lütfen ilgili hedef diski/USB belleği takın.",
                parent=self,
            )
            return

        sz_str = MTPService.format_file_size(row["version_bytes"])
        ans = messagebox.askyesno(
            "Tüm Geçmiş Sürümleri Temizle",
            f"🗂️ Profil: {row['profile_display']}\n"
            f"📦 Silinecek Eski Sürüm: {row['version_count']} Dosya ({sz_str})\n\n"
            "Bu profilin '_ib_versions' klasöründeki TÜM geçmiş sürümleri kalıcı olarak silinecek.\n"
            "✅ Ana hedefteki güncel yedek dosyalarınıza KESİNLİKLE dokunulmaz.\n\n"
            "Devam etmek istiyor musunuz?",
            parent=self,
        )
        if not ans:
            return

        self._run_storage_cleanup_async(
            f"⏳ '{row['profile_display']}' geçmiş sürümleri temizleniyor...",
            lambda: VersionManager.purge_all_versions_for_profile(self.db, row["profile_name"]),
            "Geçmiş Sürümler Temizlendi",
            lambda dc, fb: (
                f"✅ '{row['profile_display']}' için toplam {dc} geçmiş sürüm dosyası "
                f"({MTPService.format_file_size(fb)}) silindi.\n(Güncel yedek dosyalarınız korundu.)"
            ),
        )

    def _run_storage_cleanup_async(self, busy_text, worker_fn, done_title, done_msg_fn):
        """Toplu sürüm temizliği işlemlerini UI thread'ini bloklamadan arka plan iş parçacığında yürütür."""
        if getattr(self, "_is_storage_cleaning", False):
            return
        from threading import Thread
        from ib_ui.explorer.ib_window_utils import safe_after

        self._is_storage_cleaning = True
        if hasattr(self, "stats_label"):
            self.stats_label.configure(text=busy_text)

        def _worker():
            try:
                del_cnt, freed_b = worker_fn()
                err_msg = None
            except Exception as exc:
                del_cnt, freed_b, err_msg = 0, 0, str(exc)

            def _done():
                self._is_storage_cleaning = False
                if not self.winfo_exists():
                    return
                self.reload_profiles_and_data()
                if err_msg:
                    messagebox.showerror("Temizlik Hatası", f"Temizlik sırasında hata oluştu:\n{err_msg}", parent=self)
                else:
                    messagebox.showinfo(done_title, done_msg_fn(del_cnt, freed_b), parent=self)

            safe_after(self, 0, _done)

        Thread(target=_worker, daemon=True).start()

    def _find_existing_version_profile_dirs(self, profile_name):
        """Yeniden adlandırılmış profillerde eski _ib_versions alt klasörlerini aktif file_versions kayıtlarından tespit eder."""
        if not getattr(self, "db", None):
            return []
        pname = (profile_name or "").strip()
        found = []
        seen = set()
        try:
            with self.db.get_connection() as conn:
                rows = conn.execute(
                    """SELECT version_file_path
                       FROM file_versions
                       WHERE is_deleted = 0 AND lower(COALESCE(profile_name, '')) = lower(?)
                       ORDER BY id DESC
                       LIMIT 50""",
                    (pname,),
                ).fetchall()
        except Exception:
            return []

        for r in rows:
            v_path = os.path.normpath(r["version_file_path"] or "")
            if not v_path:
                continue
            parts = v_path.split(os.sep)
            for idx, seg in enumerate(parts[:-1]):
                if seg.lower() in (VERSION_FOLDER_NAME.lower(), ".ib_versions") and (idx + 1) < len(parts):
                    prof_dir = os.sep.join(parts[: idx + 2])
                    if parts[0].endswith(":") and not prof_dir.startswith(parts[0] + os.sep):
                        prof_dir = parts[0] + os.sep + os.sep.join(parts[1 : idx + 2])
                    key = os.path.normcase(prof_dir)
                    if key not in seen and os.path.isdir(prof_dir):
                        seen.add(key)
                        found.append(prof_dir)
                    break
        return found

    def open_selected_profile_versions_folder(self):
        """Seçili profile ait fiziksel '_ib_versions' klasörünü Windows Gezgini'nde açar."""
        row = self._get_selected_storage_row()
        if not row or not row.get("target_roots"):
            return
        prof_folder = VersionManager.sanitize_folder_name(row["profile_name"])
        candidates = []
        for rt in row["target_roots"]:
            candidates.append(os.path.join(rt, VERSION_FOLDER_NAME, prof_folder))
            candidates.append(os.path.join(rt, ".ib_versions", prof_folder))
        for fallback_dir in self._find_existing_version_profile_dirs(row["profile_name"]):
            if fallback_dir not in candidates:
                candidates.append(fallback_dir)
        for rt in row["target_roots"]:
            candidates.append(os.path.join(rt, VERSION_FOLDER_NAME))
            candidates.append(rt)

        target_to_open = next((p for p in candidates if p and os.path.isdir(p)), "")
        if not target_to_open:
            messagebox.showwarning(
                "Klasör Bulunamadı",
                "Hedef klasör veya '_ib_versions' dizini şu anda erişilebilir değil (disk takılı olmayabilir).",
                parent=self,
            )
            return
        try:
            os.startfile(target_to_open)
        except Exception as err:
            messagebox.showerror("Açma Hatası", f"Klasör açılamadı:\n{err}", parent=self)
