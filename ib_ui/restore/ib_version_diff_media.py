import os
import threading
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageOps, ImageTk


class VersionDiffMediaMixin:
    """Sürüm karşılaştırma penceresinin görsel ve ikili/belge karşılaştırma görünümlerini yöneten Mixin sınıfı."""

    def _build_image_diff_view(self):
        """Görsel dosyaları için sol (eski) ve sağ (güncel) sürüm resimlerini yan yana ölçekleyip gösterir."""
        panes = ctk.CTkFrame(self.content_area, fg_color="transparent")
        panes.pack(fill="both", expand=True, padx=10, pady=10)
        panes.grid_columnconfigure(0, weight=1)
        panes.grid_columnconfigure(1, weight=1)
        panes.grid_rowconfigure(0, weight=1)

        self.old_img_lbl, self.old_dim_lbl = self._create_image_panel(
            panes, 0, "⏪ Eski Sürüm Görseli", "#ffb74d", self.cmp.get("old_path")
        )
        self.new_img_lbl, self.new_dim_lbl = self._create_image_panel(
            panes, 1, "🟢 Güncel Sürüm Görseli", "#81c784", self.cmp.get("new_path")
        )

        self.content_area.update_idletasks()
        max_w = max(380, (self.content_area.winfo_width() // 2) - 50)
        max_h = max(320, self.content_area.winfo_height() - 90)
        if self.cmp.get("is_new_only"):
            self.old_img_lbl.configure(text="")
            self.old_dim_lbl.configure(text="")
        else:
            self._load_thumb_async(self.cmp["old_path"], "old", max_w, max_h)
        self._load_thumb_async(self.cmp["new_path"], "new", max_w, max_h)

    def _create_image_panel(self, parent, col, title, title_color, file_path=""):
        """Görsel karşılaştırma panellerinden birini oluşturur."""
        frame = ctk.CTkFrame(parent, fg_color="#1a1d24", corner_radius=8)
        frame.grid(row=0, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
        title_lbl = ctk.CTkLabel(
            frame, text=title, font=ctk.CTkFont(size=13, weight="bold"), text_color=title_color
        )
        title_lbl.pack(pady=(8, 4))
        if hasattr(self, "_bind_clickable_header"):
            self._bind_clickable_header(title_lbl, file_path, title_color)
        img_lbl = tk.Label(frame, bg="#1a1d24", fg="#90a4ae", text="⏳ Yükleniyor...", font=("Segoe UI", 11))
        img_lbl.pack(fill="both", expand=True, padx=8, pady=4)
        dim_lbl = ctk.CTkLabel(frame, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5")
        dim_lbl.pack(pady=(0, 8))
        return img_lbl, dim_lbl

    def _load_thumb_async(self, src_path, side, max_w, max_h):
        """Pillow (PIL) kullanarak yan yana görsel küçük resmini arka planda hazırlar."""
        img_lbl = self.old_img_lbl if side == "old" else self.new_img_lbl
        dim_lbl = self.old_dim_lbl if side == "old" else self.new_dim_lbl
        if not src_path or not os.path.isfile(src_path):
            img_lbl.configure(text="⚠️ Dosya bu konumda mevcut değil.")
            dim_lbl.configure(text="Çözünürlük: -")
            return

        def _worker():
            try:
                with Image.open(src_path) as img:
                    img = ImageOps.exif_transpose(img)
                    w, h = img.size
                    scale = min(max_w / max(1, w), max_h / max(1, h))
                    if scale < 1.0:
                        nw = max(1, int(w * scale))
                        nh = max(1, int(h * scale))
                        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                        resized = img.resize((nw, nh), resample)
                    else:
                        resized = img.copy()
                if resized.mode not in ("RGB", "RGBA", "L", "1"):
                    resized = resized.convert("RGBA")
                dims = f"{w} x {h}"
                self.after(0, lambda: self._apply_thumb_result(side, resized, dims))
                return
            except Exception:
                pass
            self.after(0, lambda: img_lbl.configure(text="Görsel önizleme oluşturulamadı."))

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_thumb_result(self, side, pil_img, dims):
        """Hazırlanan PIL görsel küçük resmini ilgili panel etiketine yerleştirir."""
        if not self.winfo_exists():
            return
        try:
            photo = ImageTk.PhotoImage(pil_img, master=self)
        except tk.TclError:
            return
        if side == "old":
            self._old_photo_ref = photo
            self.old_img_lbl.configure(image=photo, text="")
            self.old_dim_lbl.configure(text=f"Çözünürlük: {dims or '-'}")
        else:
            self._new_photo_ref = photo
            self.new_img_lbl.configure(image=photo, text="")
            self.new_dim_lbl.configure(text=f"Çözünürlük: {dims or '-'}")

    def _build_binary_diff_view(self):
        """Metin ve görsel dışındaki ikili dosyalar için yan yana detaylı öznitelik karşılaştırma kartı çizer."""
        card = ctk.CTkFrame(self.content_area, fg_color="#1a1d24", corner_radius=8)
        card.pack(fill="both", expand=True, padx=14, pady=14)

        ctk.CTkLabel(
            card,
            text="📦 İkili / Belge Dosyası — Yan Yana Öznitelik Karşılaştırması",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#90caf9",
        ).pack(anchor="w", padx=16, pady=(14, 10))

        rows = [
            ("Özellik", "⏪ Seçili Eski Sürüm", "🟢 Güncel Sürüm (Hedef)"),
            ("Durum", "Mevcut" if self.cmp["old_exists"] else "Bulunamadı", "Mevcut" if self.cmp["new_exists"] else "Hedefte Yok"),
            ("Boyut (Formatlı)", self.cmp["old_size_str"], self.cmp["new_size_str"]),
            ("Boyut (Byte)", f"{self.cmp['old_size']:,} B", f"{self.cmp['new_size']:,} B" if self.cmp["new_size"] is not None else "-"),
            ("Değiştirilme Tarihi", self.cmp["old_mtime_str"], self.cmp["new_mtime_str"]),
            ("SHA-256 Özeti", (getattr(self, "_old_hash", None) or "-")[:32], (getattr(self, "_new_hash", None) or "-")[:32]),
        ]
        table = ctk.CTkFrame(card, fg_color="#23272e", corner_radius=6)
        table.pack(fill="x", padx=16, pady=(0, 12))
        table.grid_columnconfigure(0, weight=1)
        table.grid_columnconfigure(1, weight=2)
        table.grid_columnconfigure(2, weight=2)

        for r_idx, (k_txt, old_v, new_v) in enumerate(rows):
            is_hdr = (r_idx == 0)
            fnt = ctk.CTkFont(size=12, weight="bold" if is_hdr else "normal")
            clr = "#90caf9" if is_hdr else "#e0e0e0"
            ctk.CTkLabel(table, text=k_txt, font=fnt, text_color="#b0bec5" if not is_hdr else clr, anchor="w").grid(
                row=r_idx, column=0, sticky="w", padx=12, pady=6
            )
            ctk.CTkLabel(table, text=old_v, font=fnt, text_color="#ffb74d" if is_hdr else clr, anchor="w").grid(
                row=r_idx, column=1, sticky="w", padx=12, pady=6
            )
            ctk.CTkLabel(table, text=new_v, font=fnt, text_color="#81c784" if is_hdr else clr, anchor="w").grid(
                row=r_idx, column=2, sticky="w", padx=12, pady=6
            )
