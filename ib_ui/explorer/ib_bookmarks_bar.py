import tkinter as tk
from tkinter import Menu, colorchooser, messagebox, simpledialog
import customtkinter as ctk
from PIL import Image, ImageDraw
from ib_ui.explorer.ib_theme import get_theme
from ib_ui.explorer.ib_window_utils import WidgetTooltip, attach_tooltip

_MAGNIFIER_PIL_CACHE = {}


def render_adv_search_magnifier_icon(size: int = 16) -> ctk.CTkImage:
    """Pillow 8x süper-örnekleme ile renkli ve keskin büyüteç ikonu üretir; yalnızca PIL görselini önbellekler."""
    target_sz = max(12, int(size))
    pil_img = _MAGNIFIER_PIL_CACHE.get(target_sz)
    if pil_img is None:
        px = target_sz * 8
        img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Hafif derinlik gölgesi
        s = px / 128.0
        draw.ellipse([16 * s, 18 * s, 84 * s, 86 * s], fill=(15, 23, 42, 55))
        draw.line([74 * s, 76 * s, 110 * s, 112 * s], fill=(15, 23, 42, 55), width=max(2, int(20 * s)))

        # Metalik gümüş boyun halkası
        draw.line([68 * s, 68 * s, 82 * s, 82 * s], fill=(148, 163, 184, 255), width=max(2, int(14 * s)))

        # Sıcak kehribar/turuncu yuvarlak sap
        handle_w_outer = max(2, int(20 * s))
        handle_w_inner = max(2, int(13 * s))
        draw.line([79 * s, 79 * s, 108 * s, 108 * s], fill=(234, 88, 12, 255), width=handle_w_outer)
        draw.ellipse(
            [79 * s - handle_w_outer / 2, 79 * s - handle_w_outer / 2, 79 * s + handle_w_outer / 2, 79 * s + handle_w_outer / 2],
            fill=(234, 88, 12, 255),
        )
        draw.ellipse(
            [108 * s - handle_w_outer / 2, 108 * s - handle_w_outer / 2, 108 * s + handle_w_outer / 2, 108 * s + handle_w_outer / 2],
            fill=(234, 88, 12, 255),
        )
        draw.line([80 * s, 80 * s, 107 * s, 107 * s], fill=(251, 146, 60, 255), width=handle_w_inner)
        draw.ellipse(
            [80 * s - handle_w_inner / 2, 80 * s - handle_w_inner / 2, 80 * s + handle_w_inner / 2, 80 * s + handle_w_inner / 2],
            fill=(251, 146, 60, 255),
        )
        draw.ellipse(
            [107 * s - handle_w_inner / 2, 107 * s - handle_w_inner / 2, 107 * s + handle_w_inner / 2, 107 * s + handle_w_inner / 2],
            fill=(251, 146, 60, 255),
        )
        # Sap üstü ince parlaklık çizgisi
        draw.line([83 * s, 78 * s, 105 * s, 100 * s], fill=(254, 240, 138, 220), width=max(1, int(3.5 * s)))

        # Kraliyet mavisi dış çerçeve ve açık mavi iç çerçeve
        draw.ellipse([12 * s, 12 * s, 82 * s, 82 * s], fill=(37, 99, 235, 255))
        draw.ellipse([17 * s, 17 * s, 77 * s, 77 * s], fill=(96, 165, 250, 255))

        # Gök mavisi cam mercek dolgusu ve üst-sol iç parıltı
        draw.ellipse([21 * s, 21 * s, 73 * s, 73 * s], fill=(56, 189, 248, 225))
        draw.ellipse([24 * s, 23 * s, 61 * s, 58 * s], fill=(186, 230, 253, 240))

        # Kavisli beyaz cam yansıma yayı ve parlama noktası
        draw.arc([26 * s, 26 * s, 68 * s, 68 * s], start=198, end=272, fill=(255, 255, 255, 235), width=max(2, int(6 * s)))
        draw.ellipse([54 * s, 30 * s, 61 * s, 37 * s], fill=(255, 255, 255, 235))

        pil_img = img.resize((target_sz * 2, target_sz * 2), Image.Resampling.LANCZOS)
        _MAGNIFIER_PIL_CACHE[target_sz] = pil_img
    return ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(target_sz, target_sz))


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

        self.pin_btn = ctk.CTkButton(
            self,
            text="➕",
            width=20,
            height=24,
            corner_radius=12,
            fg_color="#2d4a6e",
            hover_color="#3b608f",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.pin_current_folder
        )
        self.pin_btn.pack(side="left", pady=0)
        attach_tooltip(
            self.pin_btn,
            "Aktif Klasörü Sabitle",
            "Şu anda açık olan klasörü tek tıkla erişmek üzere Hızlı Yer İmleri çubuğuna sabitler.",
        )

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

        self._right_controls = ctk.CTkFrame(self, fg_color="transparent")
        self._right_controls.pack(side="right", padx=(6, 10), pady=4)
        self.media_indicator_slot = self._right_controls

        self.adv_search_btn = ctk.CTkButton(
            self._right_controls,
            text="",
            image=render_adv_search_magnifier_icon(size=16),
            width=28,
            height=24,
            corner_radius=12,
            border_width=1,
            command=self._on_adv_search_click,
        )
        self.adv_search_btn.pack(side="left", padx=(6, 0), pady=0)
        attach_tooltip(
            self.adv_search_btn,
            "Gelişmiş Arama",
            "Disk ve USB sürücülerinde dosya adı, içerik ve gelişmiş filtrelerle Gelişmiş Arama penceresini açar.",
            shortcut="Ctrl + Shift + F",
        )

        self.pills_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.pills_frame.pack(side="left", fill="x", expand=True, pady=2)

        self.apply_theme()
        self.reload_bookmarks()

    def _on_adv_search_click(self):
        """Ana ekrandaki büyüteç düğmesine basıldığında Gelişmiş Arama penceresini açar."""
        opener = getattr(self.app, "open_advanced_search_dialog", None)
        if callable(opener):
            opener()

    def apply_theme(self, theme_key=None):
        """Yer imleri çubuğundaki büyüteç düğmesinin renklerini aktif temaya uyarlar."""
        theme = get_theme(theme_key)
        is_light = theme.get("appearance_mode") == "light"
        fg_hex = theme.get("bg_card", "#1e293b")
        hover_hex = theme.get("btn_muted_hover", "#2d4a6e")
        border_hex = theme.get("accent_blue", "#2563eb") if is_light else "#38bdf8"
        btn = getattr(self, "adv_search_btn", None)
        if btn is not None:
            try:
                if btn.winfo_exists():
                    btn.configure(fg_color=fg_hex, hover_color=hover_hex, border_color=border_hex)
            except tk.TclError:
                pass

    def reload_bookmarks(self):
        """Veritabanından yer imlerini yeniden yükler ve çubuğu günceller."""
        self.bookmarks = self.app.db.get_bookmarks()
        self.render_bookmarks()

    def render_bookmarks(self):
        """Mevcut yer imi listesini tıklanabilir hap butonlar olarak çizer."""
        WidgetTooltip.hide_all()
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
            dev = str(bm.get("device_label") or "").strip()
            parts = [str(p) for p in (bm.get("folder_parts") or []) if p]
            path_info = " / ".join([p for p in [dev, *parts] if p]) or str(bm.get("path") or "").strip()
            bm_desc = (
                f"{path_info}\nSol tık: Klasöre git • Sağ tık: Düzenle/Kaldır • Sürükle: Sırala"
                if path_info
                else "Sol tık: Klasöre git • Sağ tık: Düzenle/Kaldır • Sürükle: Sırala"
            )
            attach_tooltip(btn, label, bm_desc)
            btn.bind("<Enter>", lambda e, b=btn: b._text_label.configure(fg="#ffffff") if b._text_label else None, add="+")
            btn.bind("<Leave>", lambda e, b=btn, c=txt_color: b._text_label.configure(fg=c) if b._text_label else None, add="+")
            btn.bind("<ButtonPress-1>", lambda e, i=idx: self._on_pill_press(e, i), add="+")
            btn.bind("<B1-Motion>", self._on_pill_motion, add="+")
            btn.bind("<ButtonRelease-1>", self._on_pill_release, add="+")
            btn.bind("<Button-3>", lambda e, i=idx: self.show_bookmark_menu(e, i))

    def _on_pill_press(self, event, idx):
        """Yer imi düğmesine basıldığında sürükleme başlangıç konumunu kaydeder."""
        WidgetTooltip.hide_all()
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
        """Yer imi hapına sağ tıklandığında aktif kullanım moduyla süzülmüş bağlam menüsünü açar."""
        if not (0 <= idx < len(self.bookmarks)):
            return
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_main import register_main_screen_catalog
        from ib_core.ib_menu_manager import get_menu_manager
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme
        mgr = getattr(self.app, "menu_manager", None) or get_menu_manager(db=getattr(self.app, "db", None))
        register_main_screen_catalog(mgr.catalog)
        ctx = MenuContext(extra={"idx": idx, "bar": self})
        MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
            self.app, "main", "bookmarks", event, ctx=ctx, theme_dict=get_theme()
        )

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
