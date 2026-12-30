"""MediaPlayerDialog için açılır-kapanır ve sürükle-bırak destekli Sıradaki Kuyruk paneli Mixin'i."""

import tkinter as tk
from tkinter import Menu, ttk
from typing import Any, Optional

import customtkinter as ctk

from ib_core.ib_media_playlist import RepeatMode
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.viewers.ib_media_controls_mixin import _is_typing_widget

_REPEAT_LABELS = {
    RepeatMode.OFF: "↻ Tekrar: Kapalı",
    RepeatMode.ONE: "↻1 Tekrar: Tek",
    RepeatMode.ALL: "↻∞ Tekrar: Liste",
}


class MediaPlaylistMixin:
    """Repeat/Shuffle mod çubuğunu ve sürükle-bırak destekli Sıradaki Kuyruk panelini yönetir."""

    def _init_playlist_state(self) -> None:
        """Kuyruk çekmecesi ve tekrar/karıştırma durum değişkenlerini ilklendirir."""
        self._drawer_open = False
        self._active_drawer_tab = "queue"
        self._q_drag_idx: Optional[int] = None
        self._pl_base_height = 415
        self._pl_expanded_height = 640

    def _build_playlist_mode_bar(self, parent: Any) -> ctk.CTkFrame:
        """Tekrar, Karıştır ve Liste/Kuyruk çekmecesi açma-kapama düğme şeridini oluşturur."""
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(0, 8))

        self._btn_repeat = ctk.CTkButton(
            bar, text=_REPEAT_LABELS[RepeatMode.OFF], width=132, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"), command=self._on_cycle_repeat,
        )
        self._btn_repeat.pack(side="left", padx=(0, 6))
        attach_tooltip(self._btn_repeat, "Tekrar Modu", "Kapalı → Tek Parça → Liste Tekrar.", shortcut="R")

        self._btn_shuffle = ctk.CTkButton(
            bar, text="⇄ Karıştır", width=96, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"), command=self._on_toggle_shuffle,
        )
        self._btn_shuffle.pack(side="left", padx=(0, 6))
        attach_tooltip(self._btn_shuffle, "Karıştır (Shuffle)", "Listedeki parçaları karışık sırayla çalar.", shortcut="H")

        self._btn_drawer_toggle = ctk.CTkButton(
            bar, text="≡ Kuyruk", width=124, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"), command=self.toggle_playlist_drawer,
        )
        self._btn_drawer_toggle.pack(side="right")
        attach_tooltip(self._btn_drawer_toggle, "Sıradaki Kuyruk", "Sürükle-bırak şarkı kuyruğunu açar/kapatır.")

        self._btn_extras_toggle = ctk.CTkButton(
            bar, text="⚙ Araçlar", width=86, height=26, corner_radius=8,
            font=ctk.CTkFont(size=11, weight="bold"),
            command=lambda: self.toggle_extras_panel() if hasattr(self, "toggle_extras_panel") else None,
        )
        self._btn_extras_toggle.pack(side="right", padx=(0, 6))
        attach_tooltip(self._btn_extras_toggle, "İleri Araçlar", "Hız, A-B döngüsü, uyku zamanlayıcısı, ses profili ve denge.")
        return bar

    def _build_playlist_drawer(self, parent: Any) -> ctk.CTkFrame:
        """Sürükle-bırak destekli Sıradaki Kuyruk (Up Next) çekmecesini oluşturur."""
        self._drawer_frame = ctk.CTkFrame(parent, corner_radius=10)

        header_row = ctk.CTkFrame(self._drawer_frame, fg_color="transparent")
        header_row.pack(fill="x", padx=10, pady=(8, 2))

        self._btn_tab_queue = ctk.CTkLabel(
            header_row, text="Sıradaki Kuyruk (0)",
            font=ctk.CTkFont(size=12, weight="bold"), anchor="w",
        )
        self._btn_tab_queue.pack(side="left", fill="x", expand=True)

        # Sıradaki Kuyruk (Up Next)
        self._queue_tab_frame = ctk.CTkFrame(self._drawer_frame, fg_color="transparent")
        self._queue_tab_frame.pack(fill="both", expand=True)
        q_tools = ctk.CTkFrame(self._queue_tab_frame, fg_color="transparent")
        q_tools.pack(fill="x", padx=8, pady=(2, 4))
        self._lbl_q_hint = ctk.CTkLabel(
            q_tools, text="Sırayı sürükle-bırak ile değiştirebilirsiniz",
            font=ctk.CTkFont(size=10), anchor="w",
        )
        self._lbl_q_hint.pack(side="left", fill="x", expand=True)
        self._btn_q_remove = ctk.CTkButton(
            q_tools, text="✕ Sil", width=56, height=24, corner_radius=6,
            font=ctk.CTkFont(size=11), command=self._remove_selected_queue_item,
        )
        self._btn_q_remove.pack(side="right", padx=(4, 0))
        self._btn_q_clear = ctk.CTkButton(
            q_tools, text="Temizle", width=68, height=24, corner_radius=6,
            font=ctk.CTkFont(size=11), command=self._clear_queue_items,
        )
        self._btn_q_clear.pack(side="right", padx=(4, 0))
        self._btn_q_add_all = ctk.CTkButton(
            q_tools, text="+ Tümünü Ekle", width=98, height=24, corner_radius=6,
            font=ctk.CTkFont(size=11), command=self._enqueue_all_from_drawer,
        )
        self._btn_q_add_all.pack(side="right")
        attach_tooltip(self._btn_q_add_all, "Hepsini Ekle", "Aktif klasördeki diğer tüm ses dosyalarını kuyruğa Ekler.")

        q_box_wrap = tk.Frame(self._queue_tab_frame, bg="#222222")
        q_box_wrap.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._q_box_wrap = q_box_wrap
        q_scroll = ttk.Scrollbar(q_box_wrap)
        q_scroll.pack(side="right", fill="y")
        self._q_listbox = tk.Listbox(
            q_box_wrap, yscrollcommand=q_scroll.set, activestyle="none",
            borderwidth=0, highlightthickness=0, font=("Segoe UI", 13), height=6, exportselection=False,
        )
        self._q_listbox.pack(side="left", fill="both", expand=True)
        q_scroll.config(command=self._q_listbox.yview)
        self._q_listbox.bind("<ButtonPress-1>", self._on_queue_drag_start, add="+")
        self._q_listbox.bind("<B1-Motion>", self._on_queue_drag_motion, add="+")
        self._q_listbox.bind("<ButtonRelease-1>", self._on_queue_drag_end, add="+")
        self._q_listbox.bind("<Double-1>", self._on_queue_item_double_click)
        self._q_listbox.bind("<Delete>", lambda _e: self._remove_selected_queue_item())
        self._q_listbox.bind("<BackSpace>", lambda _e: self._remove_selected_queue_item())
        self._q_listbox.bind("<Button-3>", self._show_queue_context_menu)

        self._refresh_playlist_mode_buttons()
        self._refresh_queue_list_ui()
        return self._drawer_frame

    def _enqueue_all_from_drawer(self) -> None:
        """Aktif klasördeki diğer tüm ses dosyalarını kuyruk panelinden tek tıkla ekler."""
        if hasattr(self.app, "enqueue_all_folder_audio_items"):
            self.app.enqueue_all_folder_audio_items()
        self._refresh_queue_list_ui()

    def _drawer_toggle_label(self) -> str:
        """Çekmece düğmesi üzerinde kalan (çalınmamış) kuyruk sayısını gösteren metni döndürür."""
        if self._drawer_open:
            return "≡ Kuyruğu Gizle"
        unplayed_fn = getattr(self.engine, "get_unplayed_queue_count", None)
        q_len = int(unplayed_fn()) if callable(unplayed_fn) else len(self.engine.get_queue())
        return f"≡ Kuyruk ({q_len})" if q_len > 0 else "≡ Kuyruk"

    def toggle_playlist_drawer(self, force_open: Optional[bool] = None) -> None:
        """Sıradaki kuyruk çekmecesini açar/kapatır ve mantıksal pencere yüksekliğini ayarlar."""
        target = (not self._drawer_open) if force_open is None else bool(force_open)
        if target != self._drawer_open and hasattr(self, "_get_logical_height"):
            cur_h = self._get_logical_height(default=0)
            if self._drawer_open and cur_h >= int(self._pl_base_height) + 80:
                self._pl_expanded_height = cur_h
                self._saved_win_h_expanded = cur_h
            elif (not self._drawer_open) and cur_h >= 380 and not getattr(self, "_compact_mode", False):
                self._pl_base_height = cur_h
                self._saved_win_h = cur_h
                self._pl_expanded_height = max(int(self._pl_expanded_height), cur_h + 120)
        self._drawer_open = target
        try:
            if hasattr(self, "_get_logical_width"):
                w = self._get_logical_width(default=560)
            else:
                getter = getattr(self, "_get_window_scaling", None)
                scale = float(getter()) if callable(getter) else 1.0
                scale = scale if scale > 0.1 else 1.0
                raw_w = int(self.winfo_width() or 0)
                w = max(480, int(round(raw_w / scale))) if raw_w > 100 else 560
            if target:
                self._playlist_slot.pack(fill="both", expand=True, padx=12, pady=(0, 12))
                self._drawer_frame.pack(fill="both", expand=True)
                self._btn_drawer_toggle.configure(text=self._drawer_toggle_label())
                self.geometry(f"{w}x{self._pl_expanded_height}")
                self._refresh_queue_list_ui()
            else:
                self._drawer_frame.pack_forget()
                self._playlist_slot.pack_forget()
                self._btn_drawer_toggle.configure(text=self._drawer_toggle_label())
                self.geometry(f"{w}x{self._pl_base_height}")
        except tk.TclError:
            pass

    def open_queue_tab(self) -> None:
        """Sıradaki Kuyruk (Up Next) çekmecesini açar."""
        if not self._drawer_open:
            self.toggle_playlist_drawer(force_open=True)

    def _on_cycle_repeat(self) -> None:
        """Tekrar modunu döngüsel olarak değiştirir."""
        self.playlist.cycle_repeat_mode()
        self._refresh_playlist_mode_buttons()

    def _on_toggle_shuffle(self) -> None:
        """Karıştırma modunu açıp kapatır."""
        self.playlist.toggle_shuffle()
        self._refresh_playlist_mode_buttons()

    def _refresh_playlist_mode_buttons(self) -> None:
        """Repeat ve Shuffle düğmelerinin metin ve renk durumunu günceller."""
        theme = get_theme()
        rep = self.playlist.get_repeat_mode()
        shuf = self.playlist.is_shuffle()
        try:
            self._btn_repeat.configure(
                text=_REPEAT_LABELS[rep],
                fg_color=theme["accent_blue"] if rep != RepeatMode.OFF else theme["btn_muted"],
                text_color="#ffffff" if rep != RepeatMode.OFF else theme["text_primary"],
            )
            self._btn_shuffle.configure(
                text="⇄ Karıştır: Açık" if shuf else "⇄ Karıştır",
                fg_color=theme["accent_blue"] if shuf else theme["btn_muted"],
                text_color="#ffffff" if shuf else theme["text_primary"],
            )
        except tk.TclError:
            pass

    def _refresh_queue_list_ui(self) -> None:
        """Sıradaki Kuyruk listesini kaydırma konumunu koruyarak çalan, çalınmış ve sürüklenen stillerle yeniler."""
        items = self.engine.get_queue()
        unplayed = sum(1 for it in items if not getattr(it, "played", False))
        theme = get_theme()
        is_light = theme.get("appearance_mode") == "light"
        tree_bg = theme.get("tree_bg", "#222222")
        tree_fg = theme.get("tree_fg", "#e6edf3")
        sel_bg = theme.get("tree_selected_bg", "#1f538d")
        sel_fg = theme.get("tree_selected_fg", "#ffffff")
        played_fg = "#8c95a3" if is_light else "#7a8291"
        playing_fg = theme.get("text_accent", "#90caf9")
        drag_bg = "#f59e0b" if is_light else "#d97706"
        drag_fg = "#111827" if is_light else "#ffffff"
        drag_idx = getattr(self, "_q_drag_idx", None)
        active_idx_fn = getattr(self.engine, "get_active_queue_index", None)
        active_q_idx = active_idx_fn() if callable(active_idx_fn) else None

        tab_lbl = f"Sıradaki Kuyruk ({unplayed}/{len(items)})" if (items and unplayed < len(items)) else f"Sıradaki Kuyruk ({len(items)})"
        top_frac = 0.0
        prev_sel = ()
        try:
            prev_yview = self._q_listbox.yview()
            if isinstance(prev_yview, (tuple, list)) and prev_yview:
                top_frac = float(prev_yview[0])
            raw_sel = self._q_listbox.curselection()
            if isinstance(raw_sel, (tuple, list)):
                prev_sel = tuple(int(i) for i in raw_sel)
        except Exception:
            top_frac = 0.0
            prev_sel = ()

        try:
            self._btn_tab_queue.configure(text=tab_lbl)
            if hasattr(self, "_btn_drawer_toggle"):
                self._btn_drawer_toggle.configure(text=self._drawer_toggle_label())
            self._q_listbox.delete(0, "end")
            if not items:
                self._q_listbox.insert("end", "Kuyruk boş — dosya listesinde sağ tık → 'Şarkı Kuyruğuna Ekle'")
            else:
                for idx, item in enumerate(items):
                    is_playing = active_q_idx is not None and idx == active_q_idx
                    row_text = f"{idx + 1}. {item.label} (ÇALIYOR)" if is_playing else f"{idx + 1}. {item.label}"
                    self._q_listbox.insert("end", row_text)
                    if drag_idx is not None and idx == drag_idx:
                        self._q_listbox.itemconfig(
                            idx, bg=drag_bg, fg=drag_fg, selectbackground=drag_bg, selectforeground=drag_fg
                        )
                    elif is_playing:
                        self._q_listbox.itemconfig(
                            idx, bg=tree_bg, fg=playing_fg, selectbackground=sel_bg, selectforeground=sel_fg
                        )
                    elif getattr(item, "played", False):
                        self._q_listbox.itemconfig(
                            idx, bg=tree_bg, fg=played_fg, selectbackground=sel_bg, selectforeground=sel_fg
                        )
                    else:
                        self._q_listbox.itemconfig(
                            idx, bg=tree_bg, fg=tree_fg, selectbackground=sel_bg, selectforeground=sel_fg
                        )
                if drag_idx is None and prev_sel:
                    for s_idx in prev_sel:
                        if 0 <= s_idx < len(items):
                            self._q_listbox.selection_set(s_idx)
                if top_frac > 0.0:
                    self._q_listbox.yview_moveto(top_frac)
        except tk.TclError:
            pass

    def _on_queue_drag_start(self, event: Any) -> None:
        """Kuyruk satırı sürükleme başlangıç indeksini kaydeder ve satırı belirgin renkle vurgular."""
        if not self.engine.get_queue():
            self._q_drag_idx = None
            return
        idx = int(self._q_listbox.nearest(event.y))
        if 0 <= idx < len(self.engine.get_queue()):
            self._q_drag_idx = idx
            self._refresh_queue_list_ui()
            try:
                self._q_listbox.selection_clear(0, "end")
                self._q_listbox.selection_set(idx)
                self._q_listbox.activate(idx)
            except tk.TclError:
                pass
        else:
            self._q_drag_idx = None

    def _on_queue_drag_motion(self, event: Any) -> None:
        """Sürükleme sırasında imleç farklı bir kuyruk satırına geçtiğinde sırayı anında günceller."""
        src = self._q_drag_idx
        q_len = len(self.engine.get_queue())
        if src is None or q_len <= 1:
            return
        dst = max(0, min(q_len - 1, int(self._q_listbox.nearest(event.y))))
        if dst != src and self.engine.reorder_queue(src, dst):
            self._q_drag_idx = dst
            self._refresh_queue_list_ui()
            try:
                self._q_listbox.selection_clear(0, "end")
                self._q_listbox.selection_set(dst)
                self._q_listbox.activate(dst)
                self._q_listbox.see(dst)
            except tk.TclError:
                pass

    def _on_queue_drag_end(self, _event: Any = None) -> None:
        """Sürükleme bittiğinde vurgu rengini temizler ve bırakılan satırı seçili tutar."""
        dropped = self._q_drag_idx
        self._q_drag_idx = None
        self._refresh_queue_list_ui()
        if dropped is not None and 0 <= dropped < len(self.engine.get_queue()):
            try:
                self._q_listbox.selection_clear(0, "end")
                self._q_listbox.selection_set(dropped)
                self._q_listbox.activate(dropped)
            except tk.TclError:
                pass

    def _play_queue_index(self, idx: int) -> None:
        """Belirtilen kuyruk satırını çalındı işaretler, aktif satır yapar ve oynatmaya başlatır."""
        item = self.engine.mark_queue_item_played(idx, True)
        if item is not None:
            if hasattr(self.engine, "set_active_queue_item"):
                self.engine.set_active_queue_item(item)
            if hasattr(self.app, "play_queue_item"):
                self.app.play_queue_item(item)

    def _on_queue_item_double_click(self, _event: Any = None) -> None:
        """Kuyruktan çift tıklanan şarkıyı silmeden çalındı işaretleyip oynatır."""
        sel = self._q_listbox.curselection()
        if not sel or not self.engine.get_queue():
            return
        self._play_queue_index(int(sel[0]))

    def _remove_selected_queue_item(self) -> None:
        """Kuyrukta seçili olan şarkıyı listeden siler."""
        if not self.engine.get_queue():
            return
        sel = self._q_listbox.curselection()
        if sel:
            self.engine.remove_from_queue(int(sel[0]))

    def _clear_queue_items(self) -> None:
        """Sıradaki kuyruğun tamamını temizler."""
        from tkinter import messagebox
        if messagebox.askyesno(
            "Onay",
            "Bütün kuyruk silinecek! Emin misiniz?",
            parent=self,  
        ):
            self.engine.clear_queue() # Şarkı kuyruğunu temizler ve silinen öğe sayısını döndürür.

    def _show_queue_context_menu(self, event: Any) -> None:
        """Kuyruk satırında sağ tık hızlı yönetim menüsünü açar."""
        q_len = len(self.engine.get_queue())
        if q_len == 0:
            return
        idx = int(self._q_listbox.nearest(event.y))
        if not (0 <= idx < q_len):
            return
        self._q_listbox.selection_clear(0, "end")
        self._q_listbox.selection_set(idx)
        theme = get_theme()
        menu = Menu(
            self, tearoff=0,
            background=theme["menu_bg"], foreground=theme["menu_fg"],
            font=("Segoe UI", 13),
            activebackground=theme["menu_active_bg"], 
            activeforeground=theme["menu_active_fg"],
        )
        menu.add_command(
            label="▶ Şimdi Çal",
            command=lambda i=idx: self._play_queue_index(i),
        )
        if idx > 0:
            menu.add_command(label="⬆ Yukarı Taşı", command=lambda i=idx: self.engine.reorder_queue(i, i - 1))
        if idx < q_len - 1:
            menu.add_command(label="⬇ Aşağı Taşı", command=lambda i=idx: self.engine.reorder_queue(i, i + 1))
        menu.add_separator()
        menu.add_command(label="🗑️ Kuyruktan Kaldır", command=lambda i=idx: self.engine.remove_from_queue(i))
        menu.add_command(label="🧹 Kuyruğu Temizle", command=self._clear_queue_items)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _bind_playlist_shortcuts(self) -> None:
        """Önceki/Sonraki (P/N), Tekrar (R) ve Karıştır (H) klavye kısayollarını bağlar."""
        for key, fn in (
            ("<p>", lambda: self._on_prev_clicked()),
            ("<P>", lambda: self._on_prev_clicked()),
            ("<n>", lambda: self._on_next_clicked()),
            ("<N>", lambda: self._on_next_clicked()),
            ("<r>", self._on_cycle_repeat),
            ("<R>", self._on_cycle_repeat),
            ("<h>", self._on_toggle_shuffle),
            ("<H>", self._on_toggle_shuffle),
        ):
            self.bind(key, lambda e, action=fn: None if _is_typing_widget(getattr(e, "widget", None)) else (action(), "break")[1])

    def apply_playlist_theme(self, theme: dict) -> None:
        """Kuyruk çekmecesine, başlığa ve Listbox bileşenine aktif temayı uygular."""
        try:
            self._drawer_frame.configure(fg_color=theme["bg_surface"])
            self._q_box_wrap.configure(bg=theme["tree_bg"])
            self._q_listbox.configure(
                bg=theme["tree_bg"], fg=theme["tree_fg"],
                selectbackground=theme["tree_selected_bg"],
                selectforeground=theme["tree_selected_fg"],
            )
            self._btn_tab_queue.configure(text_color=theme["text_primary"])
            self._lbl_q_hint.configure(text_color=theme["text_muted"])
            self._btn_drawer_toggle.configure(
                fg_color=theme["btn_muted"], hover_color=theme["btn_muted_hover"], text_color=theme["text_primary"]
            )
            if hasattr(self, "_btn_extras_toggle"):
                self._btn_extras_toggle.configure(
                    fg_color=theme["accent_blue"] if getattr(self, "_extras_open", False) else theme["btn_muted"],
                    hover_color=theme["btn_muted_hover"],
                    text_color="#ffffff" if getattr(self, "_extras_open", False) else theme["text_primary"],
                )
            self._btn_q_remove.configure(
                fg_color=theme["accent_danger"], hover_color=theme["accent_danger_hover"], text_color="#ffffff"
            )
            self._btn_q_clear.configure(
                fg_color=theme["btn_muted"], hover_color=theme["btn_muted_hover"], text_color=theme["text_primary"]
            )
            self._btn_q_add_all.configure(
                fg_color=theme["btn_muted"], hover_color=theme["btn_muted_hover"], text_color=theme["text_primary"]
            )
            self._refresh_playlist_mode_buttons()
            self._refresh_queue_list_ui()
        except tk.TclError:
            pass
