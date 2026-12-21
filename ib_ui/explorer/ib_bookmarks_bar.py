import tkinter as tk
from tkinter import Menu, colorchooser, messagebox, simpledialog
import customtkinter as ctk


def _contrast_text_color(hex_color):
    """Verilen hex arka plan rengine göre okunaklı metin rengi döndürür."""
    try:
        h = str(hex_color).lstrip("#")
        if len(h) != 6:
            return "#ffffff"
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        luminance = 0.299 * r + 0.587 * g + 0.114 * b
        return "#111827" if luminance > 155 else "#ffffff"
    except ValueError:
        return "#ffffff"


class BookmarksBar(ctk.CTkFrame):
    """Sık kullanılan MTP ve disk klasörlerine tek tıkla erişim sağlayan hızlı yer imleri çubuğu."""

    def __init__(self, master, app, **kwargs):
        """Yer imleri çubuğunu, hap buton alanını ve sağ tık bağlam menüsünü oluşturur."""
        super().__init__(master, height=34, corner_radius=8, fg_color="#232730", **kwargs)
        self.app = app
        self.bookmarks = []
        self._pill_buttons = []
        self._drag_index = None
        self._drag_start_x = 0
        self._drag_moved = False
        self._suppress_next_click = False

        self.context_menu = Menu(
            self,
            tearoff=0,
            background="#40496D",
            foreground="white",
            activebackground="#2B6EBB",
            activeforeground="white",
            font=("Segoe UI", 13)
        )

        ctk.CTkLabel(
            self,
            text="⭐ Yer İmleri:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#f5c542"
        ).pack(side="left", padx=(10, 6), pady=4)

        self.pin_btn = ctk.CTkButton(
            self,
            text="➕ Sabitle",
            width=84,
            height=24,
            corner_radius=12,
            fg_color="#2d4a6e",
            hover_color="#3b608f",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.pin_current_folder
        )
        self.pin_btn.pack(side="right", padx=(6, 10), pady=4)

        self.pills_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.pills_frame.pack(side="left", fill="x", expand=True, pady=2)

        self.reload_bookmarks()

    def reload_bookmarks(self):
        """Veritabanından yer imlerini yeniden yükler ve çubuğu günceller."""
        self.bookmarks = self.app.db.get_bookmarks()
        self.render_bookmarks()

    def render_bookmarks(self):
        """Mevcut yer imi listesini tıklanabilir hap butonlar olarak çizer."""
        for child in self.pills_frame.winfo_children():
            child.destroy()

        if not self.bookmarks:
            ctk.CTkLabel(
                self.pills_frame,
                text="Sık kullanılan klasörleri sağdaki '➕ Sabitle' düğmesiyle ekleyin",
                font=ctk.CTkFont(size=11),
                text_color="#8a94a6"
            ).pack(side="left", padx=4, pady=2)
            return
        
        self._pill_buttons = []
        for idx, bm in enumerate(self.bookmarks):
            label = str(bm.get("label") or "Klasör")
            disp = label if len(label) <= 22 else label[:19] + "..."
            bg_color = bm.get("color") or "#2d3340"
            txt_color = _contrast_text_color(bg_color)
            btn = ctk.CTkButton(
                self.pills_frame,
                text=f"📂 {disp}",
                height=24,
                width=20,
                corner_radius=12,
                fg_color=bg_color,
                text_color=txt_color,
                hover_color="#3b465c",
                border_width=1,
                border_color="#434d63",
                font=ctk.CTkFont(size=12),
                command=lambda b=bm: self.on_bookmark_click(b)
            )
            btn.pack(side="left", padx=(0, 5), pady=2)
            self._pill_buttons.append(btn)
            btn.bind("<Enter>", lambda e, b=btn: b._text_label.configure(fg="#ffffff") if b._text_label else None, add="+")
            btn.bind("<Leave>", lambda e, b=btn, c=txt_color: b._text_label.configure(fg=c) if b._text_label else None, add="+")
            btn.bind("<ButtonPress-1>", lambda e, i=idx: self._on_pill_press(e, i), add="+")
            btn.bind("<B1-Motion>", self._on_pill_motion, add="+")
            btn.bind("<ButtonRelease-1>", self._on_pill_release, add="+")
            btn.bind("<Button-3>", lambda e, i=idx: self.show_bookmark_menu(e, i))

    def _on_pill_press(self, event, idx):
        """Yer imi düğmesine basıldığında sürükleme başlangıç konumunu kaydeder."""
        self._drag_index = idx
        self._drag_start_x = event.x_root
        self._drag_moved = False
        self._suppress_next_click = False

    def _on_pill_motion(self, event):
        """Fare sürüklendikçe imlecin üzerindeki düğme sırasını canlı olarak kaydırır."""
        if self._drag_index is None or not self._pill_buttons:
            return
        if not self._drag_moved and abs(event.x_root - self._drag_start_x) < 6:
            return
        self._drag_moved = True
        self._suppress_next_click = True

        target_idx = self._drag_index
        for i, btn in enumerate(self._pill_buttons):
            mid_x = btn.winfo_rootx() + (btn.winfo_width() / 2)
            if event.x_root < mid_x:
                target_idx = i
                break
        else:
            target_idx = len(self._pill_buttons) - 1

        if target_idx != self._drag_index:
            bm = self.bookmarks.pop(self._drag_index)
            self.bookmarks.insert(target_idx, bm)
            btn = self._pill_buttons.pop(self._drag_index)
            self._pill_buttons.insert(target_idx, btn)
            self._drag_index = target_idx
            for b in self._pill_buttons:
                b.pack_forget()
                b.pack(side="left", padx=(0, 5), pady=2)

    def _on_pill_release(self, _event=None):
        """Sürükleme bittiğinde yeni sırayı veritabanına kaydeder ve indeksleri yeniler."""
        moved = self._drag_moved
        self._drag_index = None
        self._drag_moved = False
        if moved:
            self.app.db.save_bookmarks(self.bookmarks)
            self.render_bookmarks()
            self.app.set_status_text("⭐ Yer imi sırası güncellendi")
            self.after(60, lambda: setattr(self, "_suppress_next_click", False))

    def pin_current_folder(self):
        """O an açık olan cihaz ve klasör yolunu hızlı yer imlerine sabitler."""
        dev = getattr(self.app, "current_device", None)
        parts = list(getattr(self.app, "current_folder_parts", []) or [])
        if not dev or not parts:
            messagebox.showinfo(
                "Bilgi",
                "Sabitlemek için önce bir cihaz ve klasör seçin.",
                parent=self.app
            )
            return

        device_label = f"[{dev['type']}] {dev['name']}"
        for bm in self.bookmarks:
            if bm.get("device") == device_label and bm.get("parts") == parts:
                self.app.set_status_text("⭐ Bu klasör zaten yer imlerinde")
                return

        label = parts[-1]
        self.bookmarks.append({
            "label": label,
            "device": device_label,
            "parts": parts
        })
        self.app.db.save_bookmarks(self.bookmarks)
        self.render_bookmarks()
        self.app.set_status_text(f"⭐ '{label}' yer imlerine eklendi")

    def on_bookmark_click(self, bookmark):
        """Yer imi butonuna tıklandığında ilgili cihaza geçer ve kayıtlı klasörü açar."""
        if getattr(self, "_suppress_next_click", False):
            self._suppress_next_click = False
            return

        device_label = str(bookmark.get("device") or "")
        parts = list(bookmark.get("parts") or [])
        available = [
            f"[{d['type']}] {d['name']}"
            for d in getattr(self.app, "device_list", [])
        ]
        if device_label not in available:
            messagebox.showwarning(
                "Cihaz Bağlı Değil",
                f"'{device_label}' şu anda bağlı değil.\n"
                "Cihazı bağlayıp 'Yenile' düğmesine basın.",
                parent=self.app
            )
            return

        if hasattr(self.app, "tabs_bar"):
            from ib_ui.search.ib_src_feed_bridge import is_active_search_feed_tab
            if is_active_search_feed_tab(self.app):
                self.app.tabs_bar.add_tab()

        if self.app.drive_var.get() != device_label or not self.app.folder_tree.get_children(""):
            self.app.drive_var.set(device_label)
            self.app.on_device_selected(device_label, skip_root_contents=(len(parts) > 1))

        if parts:
            self.app.navigate_to_path_parts(parts)

    def show_bookmark_menu(self, event, idx):
        """Yer imi hapına sağ tıklandığında yeniden adlandır ve kaldır menüsünü açar."""
        if not (0 <= idx < len(self.bookmarks)):
            return
        self.context_menu.delete(0, "end")
        self.context_menu.add_command(
            label="Yeniden Adlandır",
            command=lambda: self.rename_bookmark(idx)
        )
        self.context_menu.add_command(
            label="Rengini Değiştir",
            command=lambda: self.change_bookmark_color(idx)
        )
        self.context_menu.add_command(
            label="Yer İminden Kaldır",
            command=lambda: self.remove_bookmark(idx)
        )
        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.context_menu.grab_release()

    def rename_bookmark(self, idx):
        """Seçili yer iminin görünen adını kullanıcıdan alarak günceller."""
        if not (0 <= idx < len(self.bookmarks)):
            return
        old_label = str(self.bookmarks[idx].get("label") or "")
        new_label = simpledialog.askstring(
            "Yer İmini Yeniden Adlandır",
            "Yeni yer imi adı:",
            initialvalue=old_label,
            parent=self.app
        )
        if new_label and new_label.strip():
            self.bookmarks[idx]["label"] = new_label.strip()
            self.app.db.save_bookmarks(self.bookmarks)
            self.render_bookmarks()

    def change_bookmark_color(self, idx):
        """Seçili yer imi kutusunun arka plan rengini renk seçim penceresiyle günceller."""
        if not (0 <= idx < len(self.bookmarks)):
            return
        current_color = self.bookmarks[idx].get("color") or "#2d3340"
        result = colorchooser.askcolor(
            color=current_color,
            title="Yer İmi Arka Plan Rengi Seç",
            parent=self.app
        )
        if result and result[1]:
            self.bookmarks[idx]["color"] = result[1]
            self.app.db.save_bookmarks(self.bookmarks)
            self.render_bookmarks()

    def remove_bookmark(self, idx):
        """Seçili yer imini listeden ve veritabanından kalıcı olarak siler."""
        if not (0 <= idx < len(self.bookmarks)):
            return
        removed = self.bookmarks.pop(idx)
        self.app.db.save_bookmarks(self.bookmarks)
        self.render_bookmarks()
        self.app.set_status_text(f"🗑️ '{removed.get('label', '')}' yer iminden kaldırıldı")
