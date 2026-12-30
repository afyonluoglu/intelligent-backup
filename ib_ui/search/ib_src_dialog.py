"""Bağımsız (non-modal) Gelişmiş Arama penceresi ve arka plan tarama koordinatörü."""

import queue
import threading
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_src_content import ContentSearchOptions, compile_content_pattern
from ib_core.ib_src_engine import AdvancedSearchEngine, SearchStats
from ib_core.ib_src_mask_parser import adapt_mask_for_type_group, detect_mask_type_conflict
from ib_ui.explorer.ib_theme import THEMES
from ib_ui.explorer.ib_window_utils import attach_tooltip, enable_maximize_button, safe_after, sync_window_to_parent
from ib_ui.search.ib_src_actions import SearchActionsMixin
from ib_ui.search.ib_src_filters_panel import SearchFiltersPanel
from ib_ui.search.ib_src_preview_panel import SearchPreviewPanel
from ib_ui.search.ib_src_results_panel import SearchResultsPanel

# Odaklanma (focus) vurgusunun turuncu kalma süresi (saniye cinsinden)
FOCUS_FLASH_DURATION_SEC = 0.1
FOCUS_FLASH_COLOR = "#d97706"
FOCUS_FLASH_BORDER_COLOR = "#fb923c"


class AdvancedSearchDialog(ctk.CTkToplevel, SearchActionsMixin):
    """Ana pencereden bağımsız çalışan, aynı başlangıç geometrisine sahip Gelişmiş Arama penceresi."""

    _QUEUE_BATCH_LIMIT = 120

    def __init__(self, app):
        """Gelişmiş Arama penceresini ana ekranla aynı koordinat ve boyutlarda başlatır."""
        super().__init__(app)
        self.app = app
        self.app_ref = app
        self.db = getattr(app, "db", None)
        self.title("Gelişmiş Arama — Intelligent Backup")
        self.minsize(980, 620)
        sync_window_to_parent(self, app, fallback_geometry="1300x860+200+50")
        self._init_after_ids = []
        aid_max = safe_after(self, 30, lambda: enable_maximize_button(self))
        if aid_max:
            self._init_after_ids.append(aid_max)

        self._result_queue = queue.Queue()
        self._cancel_event = threading.Event()
        self._worker_thread = None
        self._worker_done = False
        self._final_stats = SearchStats()
        self._live_stats = SearchStats()
        self._live_dir = ""
        self._drain_after_id = None
        self._preview_visible = False
        self._active_content_opts = None
        self._active_content_pattern = None
        self._last_search_source = "mask"
        self._focus_flash_timers = {}
        self._focus_flash_orig_colors = {}

        self._build_ui()
        self._init_context_menu()
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        saved_theme = app.db.get_setting("ui_theme", "dark") if getattr(app, "db", None) else "dark"
        self.apply_theme(saved_theme)
        aid_focus = safe_after(self, 40, lambda: self.filters_panel.mask_combo.focus_set())
        if aid_focus:
            self._init_after_ids.append(aid_focus)

    def _build_ui(self):
        """Üst filtre kartı, orta sonuç tablosu ve alt durum çubuğunu yerleştirir."""
        self.root_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.root_frame.pack(fill="both", expand=True, padx=10, pady=8)

        self.filters_panel = SearchFiltersPanel(
            self.root_frame,
            app=self.app,
            on_start=self.start_search,
            on_stop=self.stop_search,
            on_clear=self.clear_results,
            on_filter_notice=self._on_filter_notice,
        )
        self.filters_panel.pack(fill="x")
        self._build_size_limit_banner()

        self.workspace_frame = ctk.CTkFrame(self.root_frame, fg_color="transparent")
        self.workspace_frame.pack(fill="both", expand=True, pady=(4, 6))

        self.preview_panel = SearchPreviewPanel(
            self.workspace_frame,
            on_close=self.toggle_preview_panel,
            on_open_editor=self.action_open_at_line,
            on_open_new_tab=lambda it: self.action_go_to_location(new_tab=True) if it is not None else None,
        )

        self.results_panel = SearchResultsPanel(
            self.workspace_frame,
            app=self.app,
            on_toggle_preview=self.toggle_preview_panel,
            on_find_duplicates=self.action_find_duplicates,
            on_selection_changed=self._on_result_selection_changed,
        )
        self.results_panel.pack(side="left", fill="both", expand=True)

        self.results_panel.tree.bind("<Double-1>", self._on_result_double_click)
        self.results_panel.tree.bind("<Return>", self._on_result_double_click)
        self.results_panel.tree.bind("<Button-3>", self._show_results_context_menu)

        self._build_footer_bar()

    def _build_footer_bar(self):
        """Alt kısımdaki özet hap rozetlerini ve pencere eylem düğmelerini oluşturur."""
        self.footer_bar = ctk.CTkFrame(self.root_frame, corner_radius=8)
        self.footer_bar.pack(fill="x")

        self.badge_found = ctk.CTkLabel(
            self.footer_bar,
            text="0 Öğe Bulundu (0 B)",
            fg_color="#17385c",
            text_color="#90caf9",
            corner_radius=12,
            font=ctk.CTkFont(size=12, weight="bold"),
            padx=12,
            pady=5,
        )
        self.badge_found.pack(side="left", padx=(10, 6), pady=8)

        self.badge_scanned = ctk.CTkLabel(
            self.footer_bar,
            text="0 dosya • 0 klasör • 0.0 sn",
            fg_color="#2b2b2b",
            text_color="#cfd8dc",
            corner_radius=12,
            font=ctk.CTkFont(size=12),
            padx=12,
            pady=5,
        )
        self.badge_scanned.pack(side="left", padx=6, pady=8)

        self.badge_status = ctk.CTkLabel(
            self.footer_bar,
            text="Aramaya hazır",
            fg_color="#1b3a24",
            text_color="#a5d6a7",
            corner_radius=12,
            font=ctk.CTkFont(size=12, weight="bold"),
            padx=12,
            pady=5,
        )
        self.badge_status.pack(side="left", padx=6, pady=8)
        self.badge_status.bind("<Button-1>", lambda _e: self._show_errors_dialog())

        self.close_btn = ctk.CTkButton(
            self.footer_bar, text="Kapat (ESC)", width=110, height=32, fg_color="#37474f", hover_color="#455a64", command=self.on_close
        )
        self.close_btn.pack(side="right", padx=(4, 10), pady=8)
        attach_tooltip(
            self.close_btn,
            "Pencereyi Kapat",
            "Gelişmiş Arama penceresini kapatır (aktif tarama varsa güvenli biçimde durdurulur).",
            shortcut="Esc",
        )

    def _build_size_limit_banner(self):
        """Boyut sınırını aşan dosyalar atlandığında gösterilecek gizli uyarı bandını oluşturur."""
        self.size_limit_banner = ctk.CTkFrame(self.root_frame, fg_color="#332701", corner_radius=6)
        self.size_limit_banner_lbl = ctk.CTkLabel(
            self.size_limit_banner,
            text="",
            text_color="#fbbf24",
            font=ctk.CTkFont(size=12, weight="bold"),
            anchor="w",
        )
        self.size_limit_banner_lbl.pack(side="left", fill="x", expand=True, padx=(10, 6), pady=5)
        self.size_limit_close_btn = ctk.CTkButton(
            self.size_limit_banner,
            text="✕",
            width=26,
            height=24,
            fg_color="#5c4200",
            hover_color="#7a5800",
            text_color="#fde68a",
            command=self._hide_size_limit_banner,
        )
        self.size_limit_close_btn.pack(side="right", padx=(2, 8), pady=4)
        attach_tooltip(
            self.size_limit_close_btn,
            "Uyarı Bandını Gizle",
            "Boyut sınırı uyarı bandını kapatır.",
        )
        self.size_limit_details_btn = ctk.CTkButton(
            self.size_limit_banner,
            text="📋 Dosyaları Göster",
            width=124,
            height=24,
            fg_color="#5c4200",
            hover_color="#7a5800",
            text_color="#fde68a",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._show_skipped_large_dialog,
        )
        self.size_limit_details_btn.pack(side="right", padx=(4, 4), pady=4)
        attach_tooltip(
            self.size_limit_details_btn,
            "Atlanan Büyük Dosyaları Göster",
            "Maks MB sınırını aştığı için içeriği taranmayan dosyaların listesini açar.",
        )

    def _format_size_limit_mb(self):
        """Etkin içerik aramasındaki Maks MB sınırını okunabilir metin olarak döndürür."""
        opts = getattr(self, "_active_content_opts", None)
        val = float(getattr(opts, "max_file_mb", 20.0) or 20.0) if opts is not None else 20.0
        return f"{val:g}"

    def _show_size_limit_banner(self, skipped_count):
        """Boyut sınırı nedeniyle taranmayan dosya sayısını gösteren uyarı bandını görünür yapar."""
        if int(skipped_count or 0) <= 0:
            self._hide_size_limit_banner()
            return
        limit_txt = self._format_size_limit_mb()
        self.size_limit_banner_lbl.configure(
            text=f"⚠️ Boyut sınırını ({limit_txt} MB) aşan {skipped_count} dosyada arama yapılmadı."
        )
        if self.size_limit_details_btn.winfo_manager() != "pack":
            self.size_limit_details_btn.pack(side="right", padx=(4, 4), pady=4)
        if self.size_limit_banner.winfo_manager() != "pack":
            self.size_limit_banner.pack(fill="x", pady=(4, 0), before=self.workspace_frame)

    def _hide_size_limit_banner(self):
        """Boyut sınırı uyarı bandını ekrandan gizler."""
        banner = getattr(self, "size_limit_banner", None)
        if banner is not None and banner.winfo_exists():
            banner.pack_forget()

    def _build_skipped_large_warning_text(self, stats, max_preview=10):
        """Boyut sınırından atlanan dosyalar için uyarı iletişim kutusu metnini oluşturur."""
        limit_txt = self._format_size_limit_mb()
        count = int(getattr(stats, "skipped_large_count", 0) or 0)
        lines = [
            f"Boyut sınırını ({limit_txt} MB) aşan {count} dosyada arama yapılmadı.",
            "",
            "Bu dosyalarda da arama yapmak için 'Dosya İçi Metin & ZIP' sekmesindeki 'Maks MB' değerini artırabilirsiniz.",
        ]
        files = getattr(stats, "skipped_large_files", None) or []
        if files:
            lines.append("")
            lines.append("Atlanan dosyalar:")
            preview = files[:max_preview]
            lines.extend(f"• {fp}" for fp in preview)
            if count > len(preview):
                lines.append(f"... ve {count - len(preview)} dosya daha.")
        return "\n".join(lines)

    def _show_skipped_large_dialog(self):
        """Boyut sınırını aştığı için taranmayan dosyaların tam özetini gösterir."""
        if int(getattr(self._final_stats, "skipped_large_count", 0) or 0) <= 0:
            return
        msg = self._build_skipped_large_warning_text(self._final_stats, max_preview=25)
        messagebox.showinfo("Boyut Sınırını Aşan Dosyalar", msg, parent=self)

    def _on_filter_notice(self, message):
        """Tür çipi otomatik hizalama bilgisini üst şerit ve alt durum rozetinde gösterir."""
        if not message:
            return
        self.size_limit_banner_lbl.configure(text=str(message))
        self.size_limit_details_btn.pack_forget()
        if self.size_limit_banner.winfo_manager() != "pack":
            self.size_limit_banner.pack(fill="x", pady=(4, 0), before=self.workspace_frame)
        self.set_footer_status(message)

    def _resolve_pre_search_conflict(self, cfg):
        """Arama başlamadan önce maske, dosya türü ve hedef arasındaki çelişkileri kullanıcıya sorarak çözer."""
        conflict = detect_mask_type_conflict(
            cfg.include_mask,
            cfg.file_type_group,
            target_kind=cfg.target_kind,
            use_regex=cfg.use_regex,
            auto_contains=cfg.auto_contains,
        )
        if conflict is None:
            return cfg

        if conflict["kind"] in ("mask_ext", "folder_ext"):
            adapted = adapt_mask_for_type_group(
                cfg.include_mask,
                file_type_group=cfg.file_type_group,
                use_regex=cfg.use_regex,
                auto_contains=cfg.auto_contains,
            )
            msg = (
                f"{conflict['reason']}\n\n"
                "Bu iki filtre birlikte hiçbir sonuç üretmez.\n\n"
                f"• Evet: Maskeyi '{adapted}' yaparak '{conflict['group_label']}' türünde ara\n"
                f"• Hayır: Türü 'Tümü' yaparak '{conflict['mask']}' maskesiyle ara\n"
                "• İptal: Aramayı başlatma, filtreleri kendim düzelteyim"
            )
            ans = messagebox.askyesnocancel("Maske ve Dosya Türü Çelişkisi", msg, parent=self)
            if ans is None:
                return None
            if ans is True:
                self.filters_panel.mask_var.set(adapted)
            else:
                self.filters_panel.select_type_group("all")
                if (
                    conflict["kind"] == "folder_ext"
                    and self.filters_panel.target_kind_var.get() == "Yalnızca Klasörler"
                ):
                    self.filters_panel.target_kind_var.set("Yalnızca Dosyalar")
            rebuilt, err = self.filters_panel.build_search_config()
            return rebuilt if not err else None

        target_label = "Yalnızca Klasörler" if conflict["kind"] == "folder_target" else "Yalnızca Dosyalar"
        msg = (
            f"{conflict['reason']}\n\n"
            "Bu iki filtre birlikte hiçbir sonuç üretmez.\n"
            f"Hedef türü otomatik '{target_label}' yapılarak aramaya devam edilsin mi?"
        )
        if not messagebox.askyesno("Filtre Çelişkisi", msg, parent=self):
            return None
        self.filters_panel.target_kind_var.set(target_label)
        rebuilt, err = self.filters_panel.build_search_config()
        return rebuilt if not err else None

    def _set_last_search_source(self, source):
        """Son kullanılan arama giriş kutusu kaynağını ('mask' veya 'content') kaydeder."""
        if source in ("mask", "content"):
            self._last_search_source = source

    def _on_search_input_focus_in(self, source, widget):
        """Arama giriş kutusu odaklandığında kaynağı günceller ve kutuyu geçici olarak turuncu vurgular."""
        self._set_last_search_source(source)
        self._flash_input_focus(widget)

    def _flash_input_focus(self, widget):
        """Verilen giriş kutusunu FOCUS_FLASH_DURATION_SEC süresince turuncu yapıp eski rengine döndürür."""
        if widget is None or not widget.winfo_exists():
            return
        if widget not in self._focus_flash_orig_colors:
            try:
                self._focus_flash_orig_colors[widget] = (
                    widget.cget("fg_color"),
                    widget.cget("border_color"),
                )
            except tk.TclError:
                return
        prev_after = self._focus_flash_timers.pop(widget, None)
        if prev_after is not None:
            try:
                self.after_cancel(prev_after)
            except tk.TclError:
                pass
        try:
            widget.configure(fg_color=FOCUS_FLASH_COLOR, border_color=FOCUS_FLASH_BORDER_COLOR)
        except tk.TclError:
            self._focus_flash_orig_colors.pop(widget, None)
            return
        delay_ms = max(1, int(float(FOCUS_FLASH_DURATION_SEC) * 1000))
        aid = safe_after(self, delay_ms, lambda w=widget: self._restore_input_focus_color(w))
        if aid is not None:
            self._focus_flash_timers[widget] = aid

    def _restore_input_focus_color(self, widget):
        """Turuncu odak vurgusu bitince giriş kutusunun önceki renklerini geri yükler."""
        self._focus_flash_timers.pop(widget, None)
        orig = self._focus_flash_orig_colors.pop(widget, None)
        if orig is None or widget is None or not widget.winfo_exists():
            return
        fg_col, border_col = orig
        try:
            widget.configure(fg_color=fg_col, border_color=border_col)
        except tk.TclError:
            pass

    def _start_search_from(self, source):
        """Belirtilen arama kutusundan Enter ile aramayı başlatır ve olay yayılımını keser."""
        self._set_last_search_source(source)
        self.start_search(sync_source=False)
        return "break"

    def _sync_search_source_from_focus(self):
        """Aktif odak Maske veya İçerik Metni kutusundaysa son arama kaynağını günceller."""
        try:
            focused = self.focus_get()
        except (tk.TclError, KeyError):
            return
        if focused is None:
            return
        fp = getattr(self, "filters_panel", None)
        if fp is None:
            return
        content_entry = getattr(fp, "content_entry", None)
        if content_entry is not None and focused in (content_entry, getattr(content_entry, "_entry", None)):
            self._last_search_source = "content"
            return
        mask_combo = getattr(fp, "mask_combo", None)
        if mask_combo is not None and focused in (mask_combo, getattr(mask_combo, "_entry", None)):
            self._last_search_source = "mask"

    def _is_focus_on_results_tree(self, event=None):
        """Klavye odağının (veya ESC olayının) sonuç tablosu üzerinde olup olmadığını döndürür."""
        tree = getattr(getattr(self, "results_panel", None), "tree", None)
        if tree is None:
            return False
        widget = getattr(event, "widget", None) if event is not None else None
        if widget is not None and widget is not self:
            return widget is tree
        try:
            focused = self.focus_get()
        except (tk.TclError, KeyError):
            focused = None
        if focused is not None:
            return focused is tree
        try:
            last_for = self.tk.call("focus", "-lastfor", str(self))
            return bool(last_for and str(last_for) == str(tree))
        except tk.TclError:
            return False

    def _focus_last_search_input(self):
        """Odağı son arama yapılan Maske veya İçerik Metni kutusuna geri taşır."""
        fp = getattr(self, "filters_panel", None)
        if fp is None:
            return
        if getattr(self, "_last_search_source", "mask") == "content" and hasattr(fp, "content_entry"):
            if not getattr(fp, "_advanced_visible", True):
                fp.toggle_advanced_panel()
            if getattr(fp, "_active_adv_tab", "") != "Dosya İçi Metin & ZIP":
                fp.select_advanced_tab("Dosya İçi Metin & ZIP")
            fp.content_entry.focus_set()
        elif hasattr(fp, "mask_combo"):
            fp.mask_combo.focus_set()

    def _focus_first_result_row(self):
        """Arama tamamlandığında en az bir sonuç varsa ilk satırı seçip odağı tabloya taşır."""
        if not self.winfo_exists() or not hasattr(self, "results_panel"):
            return False
        return self.results_panel.focus_first_row()

    def _bind_shortcuts(self):
        """Pencere içi klavye kısayollarını bağlar."""
        self.bind("<Escape>", self._on_escape_pressed)
        self.bind("<F3>", lambda _e: self.toggle_preview_panel())
        self.bind("<Control-l>", lambda _e: self.filters_panel.mask_combo.focus_set())
        self.bind("<Control-L>", lambda _e: self.filters_panel.mask_combo.focus_set())
        self.filters_panel.mask_combo.bind(
            "<FocusIn>",
            lambda _e: self._on_search_input_focus_in("mask", self.filters_panel.mask_combo),
            add="+",
        )
        self.filters_panel.mask_combo.bind("<Return>", lambda _e: self._start_search_from("mask"))
        self.filters_panel.mask_combo.bind("<KP_Enter>", lambda _e: self._start_search_from("mask"))
        if hasattr(self.filters_panel, "content_entry"):
            self.filters_panel.content_entry.bind(
                "<FocusIn>",
                lambda _e: self._on_search_input_focus_in("content", self.filters_panel.content_entry),
                add="+",
            )
            self.filters_panel.content_entry.bind("<Return>", lambda _e: self._start_search_from("content"))
            self.filters_panel.content_entry.bind("<KP_Enter>", lambda _e: self._start_search_from("content"))
        self.filters_panel.exclude_mask_combo.bind("<Return>", lambda _e: (self.start_search(), "break")[1])
        self.filters_panel.folder_combo.bind("<Return>", lambda _e: (self.start_search(), "break")[1])

    def _on_escape_pressed(self, event=None):
        """Arama sürüyorsa durdurur; sonuç tablosundaysa son arama kutusuna döner; aksi halde pencereyi kapatır."""
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self.stop_search()
        elif self._is_focus_on_results_tree(event):
            self._focus_last_search_input()
        else:
            self.on_close()
        return "break"

    def toggle_preview_panel(self):
        """Sağdaki gömülü Hızlı Ön İzleme bölmesini açar veya kapatır (F3)."""
        self._preview_visible = not self._preview_visible
        if self._preview_visible:
            self.preview_panel.pack(side="right", fill="y", padx=(6, 0), before=self.results_panel)
            self.results_panel.preview_btn.configure(fg_color="#1f538d")
            self._on_result_selection_changed()
        else:
            self.preview_panel.pack_forget()
            self.results_panel.preview_btn.configure(fg_color="#37474f")

    def _on_result_selection_changed(self):
        """Sonuç tablosunda seçim değiştiğinde ön izleme bölmesi açıksa günceller."""
        if not getattr(self, "_preview_visible", False):
            return
        sel = self.results_panel.get_selected_items()
        self.preview_panel.schedule_update(sel[0] if sel else None, self._active_content_pattern)

    def apply_theme(self, theme_key):
        """Pencerenin tüm panellerine ve alt rozetlerine seçili temayı uygular."""
        t = THEMES.get(theme_key, THEMES["dark"])
        try:
            self.configure(fg_color=t["bg_primary"])
            self.filters_panel.top_card.configure(fg_color=t["bg_surface"])
            self.filters_panel.adv_card.configure(fg_color=t["bg_surface"])
            self.results_panel.configure(fg_color=t["bg_surface"])
            self.preview_panel.apply_theme(t)
            self.footer_bar.configure(fg_color=t["bg_surface"])
            self.badge_found.configure(fg_color=t["card_blue_bg"], text_color=t["text_accent"])
            self.badge_scanned.configure(fg_color=t["bg_card"], text_color=t["text_muted"])
            self.badge_status.configure(fg_color=t["card_green_bg"], text_color=t["text_success"])
            self.results_panel.apply_theme(t)
        except tk.TclError:
            pass

    def set_footer_status(self, text):
        """Alt durum rozetindeki mesajı günceller."""
        clean = str(text or "").strip()
        if len(clean) > 64:
            clean = clean[:61] + "..."
        self.badge_status.configure(text=clean)

    def start_search(self, sync_source=True):
        """Girdileri doğrular, geçmişi kaydeder ve arka plan tarama iş parçacığını başlatır."""
        if self._worker_thread is not None and self._worker_thread.is_alive():
            return

        if sync_source:
            self._sync_search_source_from_focus()
        cfg, err = self.filters_panel.build_search_config()
        if cfg is None:
            messagebox.showwarning("Arama Ayarı Hatası", err, parent=self)
            return
        cfg = self._resolve_pre_search_conflict(cfg)
        if cfg is None:
            return

        if cfg.content_query:
            self._active_content_opts = ContentSearchOptions(
                query=cfg.content_query,
                use_regex=cfg.content_regex,
                case_sensitive=cfg.content_case_sensitive,
                whole_word=cfg.content_whole_word,
                invert_match=cfg.content_invert_match,
                max_file_mb=cfg.content_max_mb,
                search_in_docx=cfg.search_in_docx,
                search_in_udf=cfg.search_in_udf,
                search_in_pdf=getattr(cfg, "search_in_pdf", True),
            )
            self._active_content_pattern = compile_content_pattern(self._active_content_opts)
        else:
            self._active_content_opts = None
            self._active_content_pattern = None

        db = getattr(self.app, "db", None)
        if db is not None:
            for r_dir in cfg.root_dirs:
                if hasattr(db, "record_search_folder_usage"):
                    db.record_search_folder_usage(r_dir)
            if hasattr(db, "record_search_mask_usage"):
                db.record_search_mask_usage(cfg.include_mask)
            if cfg.exclude_mask and hasattr(db, "record_search_exclude_mask_usage"):
                db.record_search_exclude_mask_usage(cfg.exclude_mask)
            self.filters_panel.refresh_folder_dropdown(preferred_path=cfg.root_dirs[0] if len(cfg.root_dirs) == 1 else None)
            self.filters_panel.refresh_mask_dropdown()
            self.filters_panel.refresh_exclude_mask_dropdown()

        self.results_panel.clear()
        while not self._result_queue.empty():
            try:
                self._result_queue.get_nowait()
            except queue.Empty:
                break

        self._cancel_event.clear()
        self._worker_done = False
        self._live_stats = SearchStats()
        self._final_stats = SearchStats()
        self._live_dir = ""

        self.filters_panel.set_running_state(True)
        self._hide_size_limit_banner()
        self.badge_found.configure(text="0 Öğe Bulundu (0 B)")
        self.badge_scanned.configure(text="0 dosya • 0 klasör • 0.0 sn")
        self.set_footer_status("⏳ Taranıyor...")

        def _prog_cb(cur_dir, st_snapshot):
            self._live_dir = cur_dir
            self._live_stats = SearchStats(
                scanned_dirs=st_snapshot.scanned_dirs,
                scanned_files=st_snapshot.scanned_files,
                matched_count=st_snapshot.matched_count,
                total_matched_bytes=st_snapshot.total_matched_bytes,
                elapsed_sec=st_snapshot.elapsed_sec,
                error_count=st_snapshot.error_count,
                skipped_large_count=st_snapshot.skipped_large_count,
            )

        def _worker():
            try:
                self._final_stats = AdvancedSearchEngine.run(
                    cfg,
                    result_queue=self._result_queue,
                    cancel_event=self._cancel_event,
                    progress_cb=_prog_cb,
                )
            finally:
                self._worker_done = True

        self._worker_thread = threading.Thread(target=_worker, daemon=True)
        self._worker_thread.start()
        self._drain_after_id = safe_after(self, 60, self._drain_queue)

    def stop_search(self):
        """Arka plan taramasını güvenli şekilde durdurur."""
        self._cancel_event.set()
        self.set_footer_status("⏹ Durduruluyor...")

    def clear_results(self):
        """Arama durgunken sonuç listesini ve istatistikleri sıfırlar."""
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self.stop_search()
        self.results_panel.clear()
        self._active_content_opts = None
        self._active_content_pattern = None
        self._final_stats = SearchStats()
        self._live_stats = SearchStats()
        self._hide_size_limit_banner()
        self.badge_found.configure(text="0 Öğe Bulundu (0 B)")
        self.badge_scanned.configure(text="0 dosya • 0 klasör • 0.0 sn")
        self.set_footer_status("Temizlendi • Aramaya hazır")

    def _drain_queue(self):
        """Kuyruktaki sonuçları 60 ms aralıklarla UI donması olmadan tabloya aktarır."""
        batch = []
        for _ in range(self._QUEUE_BATCH_LIMIT):
            try:
                batch.append(self._result_queue.get_nowait())
            except queue.Empty:
                break

        if batch:
            self.results_panel.add_results_batch(batch)

        st = self._final_stats if self._worker_done else self._live_stats
        size_str = MTPService.format_file_size(st.total_matched_bytes)
        self.badge_found.configure(text=f"{st.matched_count:,} Öğe Bulundu ({size_str})".replace(",", "."))
        self.badge_scanned.configure(
            text=f"{st.scanned_files:,} dosya • {st.scanned_dirs:,} klasör • {st.elapsed_sec:.1f} sn".replace(",", ".")
        )

        if self._worker_done and self._result_queue.empty():
            self.filters_panel.set_running_state(False)
            err_note = f" ({st.error_count} erişim hatası)" if st.error_count else ""
            skip_count = int(getattr(st, "skipped_large_count", 0) or 0)
            skip_note = f" • {skip_count} büyük dosya atlandı" if skip_count else ""
            if st.cancelled:
                self.set_footer_status(f"⏹ Durduruldu{skip_note}{err_note}")
            else:
                self.set_footer_status(f"✓ Arama Tamamlandı{skip_note}{err_note}")
            self._drain_after_id = None
            if skip_count > 0:
                self._show_size_limit_banner(skip_count)
                if not st.cancelled and self.winfo_exists():
                    messagebox.showwarning(
                        "Boyut Sınırı Uyarısı",
                        self._build_skipped_large_warning_text(st, max_preview=10),
                        parent=self,
                    )
            else:
                self._hide_size_limit_banner()
            self._focus_first_result_row()
            return

        if self._live_dir:
            short_dir = self._live_dir if len(self._live_dir) <= 44 else "..." + self._live_dir[-41:]
            self.set_footer_status(f"⏳ {short_dir}")

        self._drain_after_id = safe_after(self, 60, self._drain_queue)

    def _show_errors_dialog(self):
        """Erişim hatası veya boyut sınırından atlanan dosya varsa özet bilgi kutusunda gösterir."""
        errs = getattr(self._final_stats, "errors", None) or []
        if not errs:
            if int(getattr(self._final_stats, "skipped_large_count", 0) or 0) > 0:
                self._show_skipped_large_dialog()
            return
        preview = "\n".join(errs[:25])
        if len(errs) > 25:
            preview += f"\n... ve {len(errs) - 25} hata daha."
        messagebox.showinfo("Erişim Hataları Özeti", preview, parent=self)

    def on_close(self):
        """Pencere kapatılırken aktif taramayı iptal eder ve referansı temizler."""
        self._cancel_event.set()
        for aid in getattr(self, "_init_after_ids", ()):
            try:
                self.after_cancel(aid)
            except tk.TclError:
                pass
        self._init_after_ids = []
        if self._drain_after_id is not None:
            try:
                self.after_cancel(self._drain_after_id)
            except tk.TclError:
                pass
            self._drain_after_id = None
        for aid in list(getattr(self, "_focus_flash_timers", {}).values()):
            try:
                self.after_cancel(aid)
            except tk.TclError:
                pass
        self._focus_flash_timers.clear()
        self._focus_flash_orig_colors.clear()
        if hasattr(self, "filters_panel") and hasattr(self.filters_panel, "save_doc_search_prefs"):
            self.filters_panel.save_doc_search_prefs()
        if self.app is not None and getattr(self.app, "_adv_search_dialog", None) is self:
            self.app._adv_search_dialog = None
        self.destroy()
