import customtkinter as ctk
from ib_ui.explorer.ib_window_utils import WidgetTooltip, attach_tooltip


class ExplorerTabsBar(ctk.CTkFrame):
    """Sağ dosya gezgini alanında birden fazla klasör sekmesini yöneten sekme çubuğu."""

    def __init__(self, master, app, **kwargs):
        """Sekme çubuğunu ve ilk varsayılan sekmeyi oluşturur."""
        super().__init__(master, height=32, corner_radius=6, fg_color="#1f232b", **kwargs)
        self.app = app
        self._restoring_tab = False
        self._persistence_ready = False
        self._offline_overlay = None
        self._offline_msg_lbl = None
        self._last_tab_sig = None
        self.tabs = [{
            "label": "Ana Sekme",
            "device_label": "",
            "folder_parts": [],
            "filter_text": "",
            "nav_history": [],
            "nav_history_idx": -1,
        }]
        self.active_tab_idx = 0

        self.tabs_container = ctk.CTkFrame(self, fg_color="transparent")
        self.tabs_container.pack(side="left", fill="x", expand=True, padx=4, pady=3)
        self.render_tabs()

    def sync_active_tab(self):
        """Aktif sekmenin cihaz, klasör yolu, filtre ve gezinme geçmişi durumunu kaydeder."""
        if self._restoring_tab or not self.tabs:
            return
        idx = self.active_tab_idx
        if not (0 <= idx < len(self.tabs)):
            return
        if self.tabs[idx].get("offline"):
            return
        if self.tabs[idx].get("is_search_feed"):
            filter_txt = self.app.file_filter_var.get() if hasattr(self.app, "file_filter_var") else ""
            self.tabs[idx]["filter_text"] = filter_txt
            return

        parts = list(getattr(self.app, "current_folder_parts", []) or [])
        dev_label = self.app.drive_var.get() if hasattr(self.app, "drive_var") else ""
        filter_txt = self.app.file_filter_var.get() if hasattr(self.app, "file_filter_var") else ""
        label = parts[-1] if parts else (dev_label or "Yeni Sekme")

        self.tabs[idx] = {
            "label": label,
            "device_label": dev_label,
            "folder_parts": parts,
            "filter_text": filter_txt,
            "nav_history": list(getattr(self.app, "nav_history", []) or []),
            "nav_history_idx": getattr(self.app, "nav_history_idx", -1),
        }
        self._save_tabs_to_db()
        self.render_tabs()

    def render_tabs(self):
        """Açık sekmeleri ve yeni sekme (+) butonunu çubuk üzerinde çizer."""
        sig = tuple(
            (str(t.get("label") or "Sekme"), idx == self.active_tab_idx, len(self.tabs))
            for idx, t in enumerate(self.tabs)
        )
        if sig == self._last_tab_sig:
            return
        self._last_tab_sig = sig

        WidgetTooltip.hide_all()
        for child in self.tabs_container.winfo_children():
            child.destroy()

        self._tab_buttons = []
        self._close_buttons = []
        can_close = len(self.tabs) > 1
        for idx, tab in enumerate(self.tabs):
            is_active = idx == self.active_tab_idx
            pill = ctk.CTkFrame(
                self.tabs_container,
                corner_radius=6,
                fg_color="#1f538d" if is_active else "#2b303b",
                border_width=1,
                border_color="#3b7dd8" if is_active else "#3a404d",
                height=26
            )
            pill.pack(side="left", padx=(0, 4))

            raw_label = str(tab.get("label") or "Sekme")
            disp = raw_label if len(raw_label) <= 18 else raw_label[:15] + "..."
            tab_icon = "🔎" if tab.get("is_search_feed") else "📂"
            btn = ctk.CTkButton(
                pill,
                text=f"{tab_icon} {disp}",
                height=22,
                width=20,
                fg_color="transparent",
                hover_color="#2a67ad" if is_active else "#373e4c",
                text_color="#ffffff" if is_active else "#cfd8dc",
                font=ctk.CTkFont(size=12, weight="bold" if is_active else "normal"),
                command=lambda i=idx: self.switch_tab(i)
            )
            btn.pack(side="left", padx=(3, 1 if can_close else 4), pady=2)
            self._tab_buttons.append(btn)
            if tab.get("is_search_feed"):
                tab_desc = "Gelişmiş Arama sonuçlarının aktarıldığı sanal sonuç sekmesi."
            else:
                dev = str(tab.get("device_label") or "").strip()
                parts = [str(p) for p in (tab.get("folder_parts") or []) if p]
                full_loc = " / ".join([p for p in [dev, *parts] if p])
                tab_desc = (
                    f"{full_loc}\nBu klasör sekmesine geçmek için tıklayın."
                    if full_loc
                    else "Bu klasör sekmesine geçmek için tıklayın."
                )
            attach_tooltip(btn, raw_label, tab_desc)

            if can_close:
                close_btn = ctk.CTkButton(
                    pill,
                    text="×",
                    width=20,
                    height=20,
                    fg_color="transparent",
                    hover_color="#b71c1c",
                    text_color="#e0e0e0",
                    font=ctk.CTkFont(size=12, weight="bold"),
                    command=lambda i=idx: self.close_tab(i)
                )
                close_btn.pack(side="left", padx=(0, 3), pady=2)
                self._close_buttons.append(close_btn)
                attach_tooltip(close_btn, "Sekmeyi Kapat", "Bu klasör sekmesini kapatır.", shortcut="Ctrl + W")

        add_btn = ctk.CTkButton(
            self.tabs_container,
            text="+",
            width=26,
            height=24,
            corner_radius=6,
            fg_color="#2d4a6e",
            hover_color="#3b608f",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.add_tab
        )
        add_btn.pack(side="left", padx=(2, 0))
        self._add_tab_btn = add_btn
        attach_tooltip(add_btn, "Yeni Sekme Aç", "Mevcut klasörü yeni bir gezgin sekmesinde açar.", shortcut="Ctrl + T")

    def add_tab(self):
        """Mevcut klasörü yeni bir sekmede açar (Ctrl+T)."""
        self.sync_active_tab()
        cur = self.tabs[self.active_tab_idx]
        parts = list(cur.get("folder_parts") or [])
        self.tabs.append({
            "label": cur.get("label") or "Yeni Sekme",
            "device_label": cur.get("device_label") or "",
            "folder_parts": parts,
            "filter_text": "",
            "nav_history": [list(parts)] if parts else [],
            "nav_history_idx": 0 if parts else -1,
        })
        self.active_tab_idx = len(self.tabs) - 1
        if hasattr(self.app, "file_filter_var") and self.app.file_filter_var.get():
            self._restoring_tab = True
            self.app.file_filter_var.set("")
            self.app._render_file_list_items()
            self._restoring_tab = False
        self._save_tabs_to_db()
        self.render_tabs()

    def switch_tab(self, idx):
        """Tıklanan sekmeye geçer, klasör ağacını ve dosya listesini senkronize eder."""
        if idx == self.active_tab_idx or not (0 <= idx < len(self.tabs)):
            return
        self.sync_active_tab()
        self.active_tab_idx = idx
        self.render_tabs()
        self._restore_tab_state(self.tabs[idx])
        self._save_tabs_to_db()
        self.render_tabs()

    def close_tab(self, idx=None):
        """Belirtilen veya aktif sekmeyi kapatır; son kalan tek sekme kapatılmaz (Ctrl+W)."""
        if len(self.tabs) <= 1:
            return
        target = self.active_tab_idx if idx is None else idx
        if not (0 <= target < len(self.tabs)):
            return

        self.tabs.pop(target)
        if target < self.active_tab_idx:
            self.active_tab_idx -= 1
        elif target == self.active_tab_idx:
            self.active_tab_idx = min(target, len(self.tabs) - 1)
            self._restore_tab_state(self.tabs[self.active_tab_idx])
        self._save_tabs_to_db()
        self.render_tabs()

    def _save_tabs_to_db(self):
        """Açık sekmeleri ve aktif sekme indeksini veritabanına kaydeder."""
        if self._restoring_tab or not self._persistence_ready:
            return
        if hasattr(self.app, "db"):
            clean_tabs = [
                {k: v for k, v in t.items() if k != "offline"}
                for t in self.tabs
                if not t.get("is_search_feed")
            ]
            if not clean_tabs:
                return
            safe_idx = min(self.active_tab_idx, len(clean_tabs) - 1)
            self.app.db.save_explorer_tabs({
                "tabs": clean_tabs,
                "active_idx": max(0, safe_idx)
            })

    def is_active_tab_offline(self):
        """Aktif sekmenin erişilemeyen bir cihaza ait olup olmadığını döndürür."""
        if not self.tabs or not (0 <= self.active_tab_idx < len(self.tabs)):
            return False
        return bool(self.tabs[self.active_tab_idx].get("offline"))

    def refresh_active_tab_after_drive_scan(self):
        """Cihaz listesi yenilendikten sonra aktif sekmeyi (gerekirse çevrimdışı moddan çıkararak) yükler."""
        if not self.tabs or not (0 <= self.active_tab_idx < len(self.tabs)):
            return
        self._restore_tab_state(self.tabs[self.active_tab_idx])
        self.render_tabs()

    def show_offline_overlay(self, device_label):
        """Sağ tablo alanında cihazın erişilemediğini bildiren büyük uyarı katmanını gösterir."""
        if not hasattr(self.app, "file_container"):
            return
        if self._offline_overlay is None:
            self._offline_overlay = ctk.CTkFrame(
                self.app.file_container,
                fg_color="#1d2129",
                corner_radius=8
            )
            box = ctk.CTkFrame(self._offline_overlay, fg_color="transparent")
            box.place(relx=0.5, rely=0.5, anchor="center")
            ctk.CTkLabel(
                box,
                text="⚠️",
                font=ctk.CTkFont(size=44)
            ).pack(pady=(0, 6))
            ctk.CTkLabel(
                box,
                text="Cihaza Erişilemiyor",
                font=ctk.CTkFont(size=20, weight="bold"),
                text_color="#ffb74d"
            ).pack(pady=(0, 6))
            self._offline_msg_lbl = ctk.CTkLabel(
                box,
                text="",
                font=ctk.CTkFont(size=14),
                text_color="#cfd8dc",
                wraplength=460,
                justify="center"
            )
            self._offline_msg_lbl.pack()

        if self._offline_msg_lbl is not None:
            self._offline_msg_lbl.configure(
                text=f"'{device_label}' şu anda takılı değil veya erişilemiyor.\n"
                     "Cihazı taktıktan sonra üstteki '🔄 Yenile' düğmesine basın."
            )
        self._offline_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        self._offline_overlay.lift()

    def hide_offline_overlay(self):
        """Cihaz erişilebilir hale geldiğinde çevrimdışı uyarı katmanını gizler."""
        if self.tabs and 0 <= self.active_tab_idx < len(self.tabs):
            self.tabs[self.active_tab_idx]["offline"] = False
        if self._offline_overlay is not None:
            self._offline_overlay.place_forget()

    def load_saved_tabs(self):
        """Program başlangıcında veritabanından kayıtlı sekmeleri geri yükler."""
        try:
            saved = self.app.db.get_explorer_tabs() if hasattr(self.app, "db") else {}
            saved_tabs = saved.get("tabs") if isinstance(saved, dict) else None
            if isinstance(saved_tabs, list) and saved_tabs:
                self.tabs = saved_tabs
                raw_idx = int(saved.get("active_idx", 0))
                self.active_tab_idx = max(0, min(raw_idx, len(self.tabs) - 1))
                self._restore_tab_state(self.tabs[self.active_tab_idx])
                self.render_tabs()
        finally:
            self._persistence_ready = True
            self._save_tabs_to_db()

    def _restore_tab_state(self, tab):
        """Verilen sekme sözlüğündeki cihaz, klasör yolu, filtre ve geçmiş durumunu yükler."""
        self._restoring_tab = True
        try:
            if tab.get("is_search_feed"):
                from ib_ui.search.ib_src_feed_bridge import render_search_feed_tab
                render_search_feed_tab(self.app, tab)
                return
            dev_label = str(tab.get("device_label") or "")
            parts = list(tab.get("folder_parts") or [])
            filter_txt = str(tab.get("filter_text") or "")

            available = [
                f"[{d['type']}] {d['name']}"
                for d in getattr(self.app, "device_list", [])
            ]
            if dev_label and dev_label in available:
                tab["offline"] = False
                self.hide_offline_overlay()
                cur_dev = getattr(self.app, "current_device", None)
                cur_dev_label = f"[{cur_dev['type']}] {cur_dev['name']}" if cur_dev else ""
                if cur_dev_label != dev_label or not self.app.folder_tree.get_children(""):
                    self.app.drive_var.set(dev_label)
                    self.app.on_device_selected(dev_label, skip_root_contents=(len(parts) > 1))
                if parts:
                    self.app.navigate_to_path_parts(parts)
            elif dev_label:
                tab["offline"] = True
                for item in self.app.folder_tree.get_children():
                    self.app.folder_tree.delete(item)
                for item in self.app.file_list.get_children():
                    self.app.file_list.delete(item)
                self.app.current_device = None
                self.app.current_folder_parts = parts
                self.app.current_items_data = {}
                self.app.current_folder_all_items = []
                self.app.drive_var.set(dev_label)
                self.app.refresh_content_path_label()
                self.app.update_selected_count_label()
                self.app.set_status_text(f"⚠️ Bağlı değil: {dev_label}")
                self.show_offline_overlay(dev_label)

            if hasattr(self.app, "file_filter_var"):
                if self.app.file_filter_var.get() != filter_txt:
                    self.app.file_filter_var.set(filter_txt)
                    self.app._render_file_list_items()

            self.app.nav_history = list(tab.get("nav_history") or [])
            self.app.nav_history_idx = tab.get("nav_history_idx", -1)
            self.app._update_nav_buttons_state()
        finally:
            self._restoring_tab = False
