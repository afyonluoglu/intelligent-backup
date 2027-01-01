import tkinter as tk
from tkinter import ttk
import customtkinter as ctk
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_theme import get_theme


def _fold_tr(text: str) -> str:
    """Türkçe büyük/küçük harf duyarsız arama ve sıralama için metni normalleştirir."""
    return str(text or "").replace("İ", "i").replace("I", "i").replace("ı", "i").lower()


class ShortcutsDialog(ctk.CTkToplevel):
    """Uygulamadaki tüm klavye kısayollarını aktif kullanım moduyla senkron listeleyen yardım penceresi."""

    COLUMN_TITLES = {
        "key": "Kısayol / Etkileşim",
        "scope": "Bölge",
        "desc": "Açıklama",
    }

    SHORTCUTS = [
        ("Ctrl + A", "Sağ Tablo", "Listedeki tüm gerçek dosya ve klasörleri seçer (Üst Klasör hariç)."),
        ("Delete", "Sağ Tablo", "Seçili dosya(lar) için dikkat çekici onay penceresi açarak silme işlemini başlatır."),
        ("Ctrl + V", "Ağaç / Tablo", "Panodaki klasör yolu aktif cihazda geçerliyse doğrudan o klasöre gider."),
        ("Enter / Çift Tık", "Sağ Tablo", "Klasöre girer; Ayarlar → Kullanım tercihine göre yerleşik okuyucuda veya varsayılan uygulamada açar."),
        ("Backspace", "Sağ Tablo", "Bir üst klasöre çıkar ve çıkılan klasörü odakta tutar."),
        ("Alt + Yukarı", "Sağ Tablo", "Bir üst klasöre çıkar."),
        ("Alt + Sol / Sağ", "Sağ Tablo", "Klasör gezinme geçmişinde geri veya ileri gider."),
        ("F5", "Ana Pencere", "Aktif klasörün içeriğini yeniler."),
        ("Ctrl + Q", "Ana Pencere", "Sağ kenardaki Hızlı Ön İzleme bölmesini açar veya kapatır."),
        ("Ctrl + Shift + Q", "Ana Pencere", "Geniş Ön İzleme modunu açar/kapatır (ağaç, filtre, yer imi ve rozetleri gizler)."),
        ("Space / Shift+Space", "Geniş Ön İzleme", "Odağı tablodan çıkarmadan sağdaki ön izlemeyi sayfa sayfa kaydırır."),
        ("Shift+PgUp/PgDn / Ctrl+↑↓", "Sağ Tablo", "Odağı tablodan çıkarmadan açık ön izleme içeriğini kaydırır."),
        ("ESC (Ön İzleme / Geniş)", "Ana Pencere", "Açık olan Geniş Ön İzleme modunu veya sağ Hızlı Ön İzleme panelini kapatır."),
        ("Ctrl + F", "Ana Pencere", "Sağ tablonun üstündeki hızlı klasör içi filtre kutusuna odaklanır."),
        ("Ctrl + Shift + F", "Ana Pencere", "Disk ve USB ortamları için bağımsız Gelişmiş Arama penceresini açar."),
        ("Ctrl + T / Ctrl + W", "Ana Pencere", "Yeni klasör sekmesi açar veya aktif sekmeyi kapatır."),
        ("Sağ Tık (Sütun Başlığı)", "Sağ Tablo", "İsim, Tür, Boyut veya Tarih sütununa göre maskeli seçim penceresini açar."),
        ("ESC (Filtre Kutusu)", "Arama Filtresi", "Klasör içi arama filtresini temizler ve odağı tabloya döndürür."),
        ("F1", "Ana Pencere", "Bu Klavye Kısayolları Rehberi penceresini açar."),
        ("Ctrl + Alt + Shift + R", "Ana Pencere", "Acil kurtarma: Kullanım modunu Gelişmiş Kullanım'a sıfırlar."),
        ("ESC", "Alt Pencereler", "Özellikler, Raporlar, Yardım ve Kısayol pencerelerini kapatır; Profilde Kurallar sekmesine döner."),
        ("Ctrl + F / F3", "PDF Okuyucu", "PDF belgede gelişmiş arama (Aa, \\b, .*, İ/ı) ve sonraki/önceki eşleşme."),
        ("Ctrl + G", "PDF Okuyucu", "Hızlı Atla paleti (S#, Y# veya başlık adı)."),
        ("Ctrl + B / F2", "PDF Okuyucu", "Yer imi ekle/kaldır ve sonraki/önceki yer imine atla."),
        ("Ctrl + R / Ctrl+Shift+R", "PDF Okuyucu", "Tüm belge görünümünü orijinali bozmadan 90° sağa/sola döndürür."),
        ("Ctrl + I", "PDF Okuyucu", "4 sekmeli Teknik Denetçi ve Belge Özellikleri penceresini açar."),
        ("Ctrl + P / F10", "PDF Okuyucu", "Windows varsayılan yazdırma / Odak Modu."),
        ("Space + Sürükle", "PDF Okuyucu", "Geçici El (kaydırma) aracıyla yakınlaştırılmış sayfada gezinme."),
        ("Space / S", "Ses Oynatıcı", "Oynat / Duraklat veya oynatmayı ve kuyruğu tamamen durdurur."),
        ("Sol / Sağ • Ctrl+Ok", "Ses Oynatıcı", "5 saniye (Ctrl ile 30 saniye) geri veya ileri sarar."),
        ("↑ / ↓ • Tekerlek • M", "Ses Oynatıcı", "Ses seviyesini ±%5 ayarlar veya sessize alır/açar."),
        ("P / N • R • H", "Ses Oynatıcı", "Önceki/Sonraki parça, Tekrar modu (Kapalı/Tek/Liste) ve Karıştır (Shuffle)."),
        ("[ / ] • T • I • Esc", "Ses Oynatıcı", "Hız azalt/artır, Her Zaman Üstte (Pin), Bilgi Kartı ve Arka Plana Al."),
    ]

    SHORTCUT_ITEM_IDS = {
        ("Ctrl + V", "Ağaç / Tablo"): ("main.tools.paste_path",),
        ("Delete", "Sağ Tablo"): ("main.ctx.file.delete",),
        ("F5", "Ana Pencere"): ("main.view.refresh",),
        ("Ctrl + Q", "Ana Pencere"): ("main.view.preview",),
        ("Ctrl + Shift + Q", "Ana Pencere"): ("main.view.wide_preview",),
        ("Ctrl + Shift + F", "Ana Pencere"): ("main.tools.advanced_search",),
        ("F1", "Ana Pencere"): ("main.help.shortcuts",),
        ("Ctrl + F / F3", "PDF Okuyucu"): ("pdf.edit.find", "pdf.edit.find_next", "pdf.edit.find_prev"),
        ("Ctrl + G", "PDF Okuyucu"): ("pdf.go.quick_jump",),
        ("Ctrl + B / F2", "PDF Okuyucu"): ("pdf.go.bookmark_toggle", "pdf.go.bookmark_next", "pdf.go.bookmark_prev"),
        ("Ctrl + R / Ctrl+Shift+R", "PDF Okuyucu"): ("pdf.view.rot_doc_right", "pdf.view.rot_doc_left"),
        ("Ctrl + I", "PDF Okuyucu"): ("pdf.tools.inspector",),
        ("Ctrl + P / F10", "PDF Okuyucu"): ("pdf.file.print", "pdf.view.focus"),
    }

    def __init__(self, parent, menu_manager=None):
        """Klavye kısayolları rehberi penceresini aktif kullanım moduna bağlı başlatır."""
        from ib_core.ib_menu_manager import get_menu_manager

        super().__init__(parent)
        self.parent_app = parent
        self.menu_manager = (
            menu_manager
            if menu_manager is not None
            else (getattr(parent, "menu_manager", None) or get_menu_manager(db=getattr(parent, "db", None)))
        )
        self.hide_disabled_var = tk.BooleanVar(value=False)
        self.search_var = tk.StringVar(value="")
        self._sort_col = None
        self._sort_desc = False

        self.title("Klavye Kısayolları ve Etkileşim Rehberi")
        self.geometry("840x560")
        self.minsize(680, 440)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-f>", lambda _e: self._focus_search())
        self.bind("<Control-F>", lambda _e: self._focus_search())
        self.after(50, self.focus_set)

        self.build_ui()
        self.menu_manager.register_window(self, refresh_callback=self._populate_shortcuts)

    def _is_shortcut_enabled(self, key: str, scope: str) -> bool:
        """Kısayolun aktif kullanım modunda erişilebilir olup olmadığını döndürür."""
        mgr = getattr(self, "menu_manager", None)
        item_ids = self.SHORTCUT_ITEM_IDS.get((key, scope))
        if mgr is None or not item_ids:
            return True
        return any(mgr.is_enabled(iid) for iid in item_ids)

    def build_ui(self):
        """Başlık, aktif mod filtresi, kısayol tablosu ve kapatma butonunu oluşturur."""
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(14, 6))

        ctk.CTkLabel(
            hdr,
            text="Klavye Kısayolları ve Hızlı Etkileşimler",
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).pack(side="left")

        self.hide_disabled_chk = ctk.CTkCheckBox(
            hdr,
            text="Kapalı kısayolları gizle",
            variable=self.hide_disabled_var,
            font=ctk.CTkFont(size=12),
            command=self._populate_shortcuts,
        )
        self.hide_disabled_chk.pack(side="right")

        self.mode_info_lbl = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#90caf9",
            anchor="w",
        )
        self.mode_info_lbl.pack(fill="x", padx=16, pady=(0, 6))

        search_row = ctk.CTkFrame(self, fg_color="transparent")
        search_row.pack(fill="x", padx=16, pady=(0, 8))
        ctk.CTkLabel(
            search_row,
            text="🔎 Ara:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left", padx=(0, 8))
        self.search_entry = ctk.CTkEntry(
            search_row,
            textvariable=self.search_var,
            height=30,
            placeholder_text="Kısayol veya açıklama ara (Ctrl+F)...",
        )
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.search_clear_btn = ctk.CTkButton(
            search_row,
            text="✕",
            width=30,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            command=self._clear_search,
        )
        self.search_clear_btn.pack(side="left", padx=(0, 8))
        self.search_count_lbl = ctk.CTkLabel(
            search_row,
            text="",
            width=96,
            font=ctk.CTkFont(size=12),
            text_color="#90a4ae",
            anchor="e",
        )
        self.search_count_lbl.pack(side="left")
        self.search_var.trace_add("write", lambda *_: self._apply_search_highlight())

        wrap = tk.Frame(self, bg="#2b2b2b")
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        scroll_y = ttk.Scrollbar(wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("ShortcutTable.Treeview", font=("Segoe UI", 12), rowheight=30)
        apply_treeview_heading_style(style, "ShortcutTable.Treeview.Heading", font=("Segoe UI", 12, "bold"))

        self.tree = ttk.Treeview(
            wrap,
            columns=("key", "scope", "desc"),
            show="headings",
            style="ShortcutTable.Treeview",
            yscrollcommand=scroll_y.set,
        )
        self.tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.tree.yview)
        self.tree.tag_configure("disabled_shortcut", foreground="#8b949e")
        is_light = str(get_theme().get("appearance_mode", "dark")).lower() == "light"
        if is_light:
            self.tree.tag_configure("search_match", background="#bbf7d0", foreground="#14532d")
        else:
            self.tree.tag_configure("search_match", background="#1b5e20", foreground="#ffffff")

        for cid, title in self.COLUMN_TITLES.items():
            self.tree.heading(cid, text=title, command=lambda c=cid: self.sort_by_column(c))
        self.tree.column("key", width=185, anchor="w")
        self.tree.column("scope", width=130, anchor="center")
        self.tree.column("desc", width=480, anchor="w")

        self._populate_shortcuts()

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(
            btn_bar, text="Kapat (ESC)", width=120, fg_color="#1f538d", command=self.destroy
        ).pack(side="right")

    def _populate_shortcuts(self):
        """Kısayol tablosunu aktif kullanım moduna göre canlı olarak doldurur."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        tree = getattr(self, "tree", None)
        if tree is None:
            return
        tree.delete(*tree.get_children())
        hide_dis = bool(self.hide_disabled_var.get())
        mgr = getattr(self, "menu_manager", None)
        disabled_cnt = 0

        for k, sc, d in self.SHORTCUTS:
            is_on = self._is_shortcut_enabled(k, sc)
            if not is_on:
                disabled_cnt += 1
                if hide_dis:
                    continue
                tree.insert("", "end", values=(k, sc, f"[Aktif modda kapalı] {d}"), tags=("disabled_shortcut",))
            else:
                tree.insert("", "end", values=(k, sc, d))

        if mgr is not None and not mgr.is_advanced_mode():
            self.mode_info_lbl.configure(
                text=f"Aktif Mod: {mgr.get_active_mode_display_name()} — {disabled_cnt} kısayol kapalı"
            )
        else:
            self.mode_info_lbl.configure(text="Aktif Mod: Gelişmiş Kullanım (tüm kısayollar açık)")

        if self._sort_col in self.COLUMN_TITLES:
            self.sort_by_column(self._sort_col, toggle=False)
        self._apply_search_highlight()

    def _focus_search(self) -> str:
        """Arama kutusuna odaklanır ve içindeki metni seçer."""
        entry = getattr(self, "search_entry", None)
        if entry is not None:
            try:
                entry.focus_set()
                entry.select_range(0, "end")
            except tk.TclError:
                pass
        return "break"

    def _clear_search(self) -> None:
        """Arama kutusunu temizler."""
        self.search_var.set("")

    def _on_escape(self, _event=None) -> str:
        """Arama kutusu doluysa önce aramayı temizler; boşsa pencereyi kapatır."""
        if self.search_var.get().strip():
            self._clear_search()
            return "break"
        self.destroy()
        return "break"

    def sort_by_column(self, col_id: str, toggle: bool = True) -> None:
        """Tablo satırlarını belirtilen sütuna göre artan/azalan sıralar ve başlık okunu günceller."""
        tree = getattr(self, "tree", None)
        if tree is None or col_id not in self.COLUMN_TITLES:
            return
        if toggle:
            if self._sort_col == col_id:
                self._sort_desc = not self._sort_desc
            else:
                self._sort_col = col_id
                self._sort_desc = False
        rows = [(_fold_tr(tree.set(iid, col_id)), iid) for iid in tree.get_children("")]
        rows.sort(key=lambda item: item[0], reverse=self._sort_desc)
        for idx, (_key, iid) in enumerate(rows):
            tree.move(iid, "", idx)
        for cid, base_title in self.COLUMN_TITLES.items():
            arrow = (" ▼" if self._sort_desc else " ▲") if cid == self._sort_col else ""
            tree.heading(cid, text=f"{base_title}{arrow}")

    def _apply_search_highlight(self) -> int:
        """Aranan metni kısayol ve açıklama sütunlarında arayıp eşleşen satırları yeşille vurgular."""
        tree = getattr(self, "tree", None)
        if tree is None:
            return 0
        query = _fold_tr(self.search_var.get().strip())
        matched_iids = []
        for iid in tree.get_children(""):
            vals = tree.item(iid, "values")
            cur_tags = [t for t in tree.item(iid, "tags") if t != "search_match"]
            key_txt = _fold_tr(vals[0] if len(vals) > 0 else "")
            desc_txt = _fold_tr(vals[2] if len(vals) > 2 else "")
            if query and (query in key_txt or query in desc_txt):
                cur_tags.append("search_match")
                matched_iids.append(iid)
            tree.item(iid, tags=tuple(cur_tags))
        count_lbl = getattr(self, "search_count_lbl", None)
        if count_lbl is not None:
            if not query:
                count_lbl.configure(text="", text_color="#90a4ae")
            elif matched_iids:
                count_lbl.configure(text=f"{len(matched_iids)} eşleşme", text_color="#66bb6a")
            else:
                count_lbl.configure(text="Eşleşme yok", text_color="#ffb74d")
        if matched_iids:
            try:
                tree.see(matched_iids[0])
            except tk.TclError:
                pass
        return len(matched_iids)
