import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style


class ShortcutsDialog(ctk.CTkToplevel):
    """Uygulamadaki tüm klavye kısayollarını ve fare etkileşimlerini listeleyen yardım penceresi."""

    SHORTCUTS = [
        ("Ctrl + A", "Sağ Tablo", "Listedeki tüm gerçek dosya ve klasörleri seçer (Üst Klasör hariç)."),
        ("Ctrl + V", "Ağaç / Tablo", "Panodaki klasör yolu aktif cihazda geçerliyse doğrudan o klasöre gider."),
        ("Enter / Çift Tık", "Sağ Tablo", "Seçili klasörün içine girer; dosyayı varsayılan Windows uygulamasıyla açar."),
        ("Backspace", "Sağ Tablo", "Bir üst klasöre çıkar ve çıkılan klasörü odakta tutar."),
        ("Alt + Yukarı", "Sağ Tablo", "Bir üst klasöre çıkar."),
        ("Alt + Sol / Sağ", "Sağ Tablo", "Klasör gezinme geçmişinde geri veya ileri gider."),
        ("F5", "Ana Pencere", "Aktif klasörün içeriğini yeniler."),
        ("Ctrl + Q", "Ana Pencere", "Sağ kenardaki Hızlı Ön İzleme bölmesini açar veya kapatır."),
        ("Ctrl + F", "Ana Pencere", "Sağ tablonun üstündeki hızlı klasör içi filtre kutusuna odaklanır."),
        ("Ctrl + Shift + F", "Ana Pencere", "Disk ve USB ortamları için bağımsız Gelişmiş Arama penceresini açar."),
        ("Ctrl + T / Ctrl + W", "Ana Pencere", "Yeni klasör sekmesi açar veya aktif sekmeyi kapatır."),
        ("Sağ Tık (Sütun Başlığı)", "Sağ Tablo", "İsim, Tür, Boyut veya Tarih sütununa göre maskeli seçim penceresini açar."),
        ("ESC (Filtre Kutusu)", "Arama Filtresi", "Klasör içi arama filtresini temizler ve odağı tabloya döndürür."),
        ("F1", "Ana Pencere", "Bu Klavye Kısayolları Rehberi penceresini açar."),
        ("ESC", "Alt Pencereler", "Özellikler, Raporlar, Yardım ve Kısayol pencerelerini kapatır; Profilde Kurallar sekmesine döner."),
    ]

    def __init__(self, parent):
        """Klavye kısayolları rehberi penceresini başlatır."""
        super().__init__(parent)
        self.title("⌨️ Klavye Kısayolları ve Etkileşim Rehberi")
        self.geometry("820x520")
        self.minsize(680, 420)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.focus_set)

        self.build_ui()

    def build_ui(self):
        """Kısayol tablosunu ve kapatma butonunu oluşturur."""
        ctk.CTkLabel(
            self,
            text="⌨️ Klavye Kısayolları ve Hızlı Etkileşimler",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w"
        ).pack(fill="x", padx=16, pady=(14, 8))

        wrap = tk.Frame(self, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("ShortcutTable.Treeview", font=("Segoe UI", 12), rowheight=30)
        apply_treeview_heading_style(style, "ShortcutTable.Treeview.Heading", font=("Segoe UI", 12, "bold"))

        tree = ttk.Treeview(
            wrap,
            columns=("key", "scope", "desc"),
            show="headings",
            style="ShortcutTable.Treeview",
            yscrollcommand=scroll_y.set
        )
        tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=tree.yview)

        tree.heading("key", text="Kısayol / Etkileşim")
        tree.heading("scope", text="Bölge")
        tree.heading("desc", text="Açıklama")
        tree.column("key", width=180, anchor="w")
        tree.column("scope", width=130, anchor="center")
        tree.column("desc", width=460, anchor="w")

        for k, sc, d in self.SHORTCUTS:
            tree.insert("", "end", values=(k, sc, d))

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(
            btn_bar, text="Kapat (ESC)", width=120, fg_color="#1f538d", command=self.destroy
        ).pack(side="right")
