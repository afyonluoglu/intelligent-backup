"""Kurala çoklu USB tanıtma/yönetme (UsbBindingDialog) ve çoklu takılı USB seçim (MultiUsbSelectDialog) pencereleri."""

import os
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
import customtkinter as ctk

from ib_core.ib_usb_identity import (
    USB_MATCH_HARDWARE_SERIAL,
    create_binding_from_identity,
    format_usb_display_name,
    match_usb_binding,
    scan_connected_usb_identities,
)
from ib_core.ib_usb_resolver import VALID_MULTI_USB_MODES, build_path_on_drive
from ib_ui.explorer.ib_icons import apply_treeview_heading_style


class UsbBindingDialog(ctk.CTkToplevel):
    """Bir profil kuralının kaynak veya hedef tarafına tekil/çoklu USB donanım kimliği tanıtma ve yönetme penceresi."""

    def __init__(
        self,
        parent,
        db=None,
        side="source",
        bindings=None,
        rel_path="",
        multi_usb_mode="ask",
        on_applied_callback=None,
    ):
        """USB bağlama yönetim penceresini belirtilen taraf (source/target) ve mevcut bağlamalarla başlatır."""
        super().__init__(parent)
        self.db = db
        self.side = "target" if str(side).lower() == "target" else "source"
        self.side_tr = "Hedef" if self.side == "target" else "Kaynak"
        self.rel_path = str(rel_path or "").strip()
        self.bindings = [dict(b) for b in (bindings or []) if isinstance(b, dict) and b.get("usb_key")]
        mode = str(multi_usb_mode or "ask").strip().lower()
        self.multi_mode_var = ctk.StringVar(value=mode if mode in VALID_MULTI_USB_MODES else "ask")
        self.on_applied_callback = on_applied_callback
        self.result = None
        self._connected_snap = {"by_key": {}, "by_letter": {}, "list": []}
        self._connected_rows = []

        self.title(f"🔌 {self.side_tr} USB Yönetimi ve Çoklu USB Tanıtma")
        self.geometry("840x620")
        self.minsize(740, 520)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self._build_ui()
        self.refresh_connected_usbs(fresh=True)

    def _build_ui(self):
        """Tanıtılmış USB tablosu, takılı USB tarama tablosu ve çoklu USB politika kontrollerini oluşturur."""
        hdr = ctk.CTkFrame(self)
        hdr.pack(fill="x", padx=14, pady=(12, 6))
        rel_disp = f"\\{self.rel_path}" if self.rel_path else "(Sürücü Kök Dizini)"
        ctk.CTkLabel(
            hdr,
            text=f"🔒 {self.side_tr} USB Donanım Kimlikleri   •   Klasör Yapısı: {rel_disp}",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor="w", padx=12, pady=(8, 2))
        ctk.CTkLabel(
            hdr,
            text="Kural yalnızca burada tanıtılmış fiziksel USB'lerle çalışır; sürücü harfi (D→G) veya ad değişse bile doğru USB otomatik tanınır.",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
        ).pack(anchor="w", padx=12, pady=(0, 8))

        style = ttk.Style()
        style.configure("UsbManage.Treeview", font=("Segoe UI", 11), rowheight=28)
        apply_treeview_heading_style(style, "UsbManage.Treeview.Heading", font=("Segoe UI", 11, "bold"))

        # 1. Bölüm: Kurala Tanıtılmış USB'ler
        bound_card = ctk.CTkFrame(self)
        bound_card.pack(fill="both", expand=True, padx=14, pady=4)
        ctk.CTkLabel(
            bound_card,
            text="📋 Bu Kurala Tanıtılmış USB'ler",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(anchor="w", padx=10, pady=(6, 4))

        b_wrap = tk.Frame(bound_card, bg="#2b2b2b")
        b_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        b_scroll = ttk.Scrollbar(b_wrap)
        b_scroll.pack(side="right", fill="y")
        self.bound_tree = ttk.Treeview(
            b_wrap,
            columns=("alias", "model", "serial", "mode", "status"),
            style="UsbManage.Treeview",
            show="headings",
            height=5,
            yscrollcommand=b_scroll.set,
            selectmode="browse",
        )
        self.bound_tree.pack(side="left", fill="both", expand=True)
        b_scroll.config(command=self.bound_tree.yview)
        for cid, txt, w in (
            ("alias", "Takma Ad / Etiket", 175),
            ("model", "Marka / Model", 190),
            ("serial", "Seri No / Kimlik", 150),
            ("mode", "Doğrulama", 130),
            ("status", "Anlık Durum", 135),
        ):
            self.bound_tree.heading(cid, text=txt)
            self.bound_tree.column(cid, width=w, anchor="w")

        b_btns = ctk.CTkFrame(bound_card, fg_color="transparent")
        b_btns.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(
            b_btns, text="✏️ Takma Ad Düzenle", width=165, fg_color="#1f538d",
            command=self.rename_selected_binding,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            b_btns, text="🗑️ Kuraldan Çıkar", width=155, fg_color="#b71c1c", hover_color="#7f0000",
            command=self.remove_selected_binding,
        ).pack(side="left")

        # 2. Bölüm: Bilgisayarda Takılı USB'ler
        conn_card = ctk.CTkFrame(self)
        conn_card.pack(fill="both", expand=True, padx=14, pady=4)
        conn_hdr = ctk.CTkFrame(conn_card, fg_color="transparent")
        conn_hdr.pack(fill="x", padx=10, pady=(6, 4))
        ctk.CTkLabel(
            conn_hdr,
            text="🔌 Bilgisayarda Şu An Takılı USB'ler (Yeni USB takıp 'Yenile'ye basabilirsiniz)",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left")
        ctk.CTkButton(
            conn_hdr, text="🔄 Yenile", width=95, height=28, fg_color="#37474f",
            command=lambda: self.refresh_connected_usbs(fresh=True),
        ).pack(side="right")

        c_wrap = tk.Frame(conn_card, bg="#2b2b2b")
        c_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 6))
        c_scroll = ttk.Scrollbar(c_wrap)
        c_scroll.pack(side="right", fill="y")
        self.connected_tree = ttk.Treeview(
            c_wrap,
            columns=("drive", "label", "model", "serial", "state"),
            style="UsbManage.Treeview",
            show="headings",
            height=4,
            yscrollcommand=c_scroll.set,
            selectmode="browse",
        )
        self.connected_tree.pack(side="left", fill="both", expand=True)
        c_scroll.config(command=self.connected_tree.yview)
        for cid, txt, w in (
            ("drive", "Harf", 65),
            ("label", "Birim Etiketi", 155),
            ("model", "Marka / Model", 215),
            ("serial", "Seri No / Kimlik", 165),
            ("state", "Kural Durumu", 150),
        ):
            self.connected_tree.heading(cid, text=txt)
            self.connected_tree.column(cid, width=w, anchor="w")

        c_btns = ctk.CTkFrame(conn_card, fg_color="transparent")
        c_btns.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkButton(
            c_btns, text="➕ Seçili USB'yi Kurala Tanıt", width=220,
            fg_color="#2e7d32", hover_color="#1b5e20",
            command=self.add_selected_connected_usb,
        ).pack(side="left")

        # 3. Bölüm: Çoklu USB Politikası
        pol_card = ctk.CTkFrame(self)
        pol_card.pack(fill="x", padx=14, pady=4)
        ctk.CTkLabel(
            pol_card,
            text="⚙️ Birden fazla tanıtılmış USB aynı anda takılıysa:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left", padx=(10, 12), pady=8)
        for val, lbl in (
            ("ask", "Bana sor (Önerilen)"),
            ("all", "Takılı tümünde uygula"),
            ("first", "İlk tanıtılanı kullan"),
        ):
            ctk.CTkRadioButton(
                pol_card, text=lbl, variable=self.multi_mode_var, value=val,
                font=ctk.CTkFont(size=12),
            ).pack(side="left", padx=(0, 14), pady=8)

        # Alt Bar
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=14, pady=(6, 12))
        ctk.CTkButton(
            footer, text="İptal", width=110, fg_color="#555555", hover_color="#444444",
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            footer, text="✅ Uygula", width=150, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=13, weight="bold"), command=self._apply_and_close,
        ).pack(side="right")

    def refresh_connected_usbs(self, fresh=True):
        """Sistemdeki takılı USB sürücüleri tarar ve her iki tabloyu güncel durumla yeniler."""
        self._connected_snap = scan_connected_usb_identities(fresh=fresh)
        self._refresh_tables()

    def _refresh_tables(self):
        """Tanıtılmış USB ve takılı USB tablolarını son verilere göre yeniden doldurur."""
        for rid in self.bound_tree.get_children():
            self.bound_tree.delete(rid)
        bound_keys = set()
        for b in self.bindings:
            ukey = str(b.get("usb_key") or "")
            bound_keys.add(ukey)
            hit = match_usb_binding(b, self._connected_snap)
            alias_lbl = str(b.get("alias") or b.get("last_label") or "-").strip()
            model = " ".join(p for p in (b.get("vendor", ""), b.get("product", "")) if p).strip() or "USB Disk"
            serial_txt = str(b.get("hardware_serial") or b.get("volume_serial") or ukey[-10:])
            mode_txt = "Donanım Seri No" if b.get("match_mode") == USB_MATCH_HARDWARE_SERIAL else "Birim GUID (Yedek)"
            status_txt = f"🟢 Takılı ({hit['drive_letter']}:)" if hit else "⚪ Çevrimdışı"
            self.bound_tree.insert("", "end", values=(alias_lbl, model, serial_txt, mode_txt, status_txt))

        for rid in self.connected_tree.get_children():
            self.connected_tree.delete(rid)
        self._connected_rows = list(self._connected_snap.get("list") or [])
        for ident in self._connected_rows:
            ukey = str(ident.get("usb_key") or "")
            drv = f"{ident.get('drive_letter', '')}:"
            lbl = str(ident.get("label") or "USB Disk")
            model = " ".join(p for p in (ident.get("vendor", ""), ident.get("product", "")) if p).strip() or "USB Disk"
            serial_txt = str(ident.get("hardware_serial") or ident.get("volume_serial") or ukey[-10:])
            state_txt = "✅ Tanıtıldı" if ukey in bound_keys else "➕ Eklenebilir"
            self.connected_tree.insert("", "end", values=(drv, lbl, model, serial_txt, state_txt))

    def add_selected_connected_usb(self):
        """Alt tablodan seçilen takılı USB'yi klasör yapısı kontrolüyle kuralın tanıtılmış USB listesine ekler."""
        sel = self.connected_tree.selection()
        if not sel:
            messagebox.showinfo("Seçim Yok", "Lütfen alt listeden kurala tanıtılacak takılı bir USB seçin.", parent=self)
            return
        idx = self.connected_tree.index(sel[0])
        if not (0 <= idx < len(self._connected_rows)):
            return
        ident = self._connected_rows[idx]
        ukey = str(ident.get("usb_key") or "")
        if any(str(b.get("usb_key") or "") == ukey for b in self.bindings):
            messagebox.showinfo("Zaten Tanıtılmış", "Seçili USB bu kurala zaten tanıtılmış durumda.", parent=self)
            return

        if ident.get("match_mode") != USB_MATCH_HARDWARE_SERIAL:
            messagebox.showinfo(
                "Birim Kimliği (GUID) ile Eşleştirme",
                "Bu USB donanım seri numarası bildirmiyor; Windows Birim Kimliği (GUID) ile eşleştirilecektir.\n\n"
                "Diski formatlarsanız veya başka bilgisayara taşırsanız kurala yeniden tanıtmanız gerekebilir.",
                parent=self,
            )

        if self.side == "source" and self.rel_path:
            expected_dir = build_path_on_drive(ident.get("drive_letter", ""), self.rel_path)
            if expected_dir and not os.path.isdir(expected_dir):
                ans = messagebox.askyesno(
                    "Klasör Yapısı Bulunamadı",
                    f"Seçilen USB'de ({ident.get('drive_letter', '')}:) beklenen kaynak klasör bulunamadı:\n\n"
                    f"{expected_dir}\n\n"
                    "Bu USB'yi yine de kurala tanıtmak istiyor musunuz?",
                    icon="warning",
                    parent=self,
                )
                if not ans:
                    return

        alias = ""
        if self.db is not None and hasattr(self.db, "get_usb_device_by_key"):
            existing_reg = self.db.get_usb_device_by_key(ukey)
            if existing_reg:
                alias = str(existing_reg.get("alias") or "").strip()

        self.bindings.append(create_binding_from_identity(ident, alias=alias))
        self._refresh_tables()

    def rename_selected_binding(self):
        """Üst tabloda seçili USB için kullanıcı dostu takma ad tanımlar ve veritabanıyla senkronlar."""
        sel = self.bound_tree.selection()
        if not sel:
            messagebox.showinfo("Seçim Yok", "Takma adını düzenlemek için üst listeden bir USB seçin.", parent=self)
            return
        idx = self.bound_tree.index(sel[0])
        if not (0 <= idx < len(self.bindings)):
            return
        binding = self.bindings[idx]
        cur_alias = str(binding.get("alias") or binding.get("last_label") or "")
        new_alias = simpledialog.askstring(
            "USB Takma Adı",
            f"'{format_usb_display_name(binding)}' için kolay hatırlanır bir takma ad girin:",
            initialvalue=cur_alias,
            parent=self,
        )
        if new_alias is None:
            return
        clean = new_alias.strip()
        binding["alias"] = clean
        if self.db is not None and hasattr(self.db, "upsert_usb_device"):
            self.db.upsert_usb_device(binding, alias=clean)
            if hasattr(self.db, "rename_usb_alias"):
                self.db.rename_usb_alias(binding["usb_key"], clean)
        self._refresh_tables()

    def remove_selected_binding(self):
        """Üst tabloda seçili USB'yi kuralın tanıtılmış USB listesinden çıkarır."""
        sel = self.bound_tree.selection()
        if not sel:
            return
        idx = self.bound_tree.index(sel[0])
        if 0 <= idx < len(self.bindings):
            del self.bindings[idx]
            self._refresh_tables()

    def _apply_and_close(self):
        """Değişiklikleri sonuç sözlüğüne yazar, geri çağırımı tetikler ve pencereyi kapatır."""
        self.result = {
            "bindings": [dict(b) for b in self.bindings],
            "multi_usb_mode": self.multi_mode_var.get(),
        }
        if callable(self.on_applied_callback):
            self.on_applied_callback(self.result)
        self.destroy()


class MultiUsbSelectDialog(ctk.CTkToplevel):
    """Aynı kural için birden fazla tanıtılmış USB takılıyken çalışılacak USB'leri seçtiren pencere."""

    def __init__(self, parent, rule_name, side_label, candidates):
        """Çoklu USB seçim penceresini aday USB listesiyle başlatır."""
        super().__init__(parent)
        self.candidates = list(candidates or [])
        self.selected_keys = None
        self._vars = []

        self.title("🔌 Birden Fazla Tanıtılmış USB Takılı")
        self.geometry("540x360")
        self.minsize(460, 300)
        self.transient(parent)
        self.grab_set()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        ctk.CTkLabel(
            self,
            text=f"🔌 '{rule_name or 'Kural'}' — {side_label} USB Seçimi",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            self,
            text="Bu kurala tanıtılmış birden fazla USB aynı anda takılı.\nİşlemin uygulanacağı USB sürücülerini seçin:",
            font=ctk.CTkFont(size=12),
            justify="left",
            text_color="#b0bec5",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=16, pady=4)
        for cand in self.candidates:
            var = ctk.BooleanVar(value=True)
            self._vars.append((var, str(cand.get("usb_key") or "")))
            drv = str(cand.get("drive_letter") or "?")
            disp = format_usb_display_name(cand)
            ser = str(cand.get("hardware_serial") or cand.get("volume_serial") or "")
            ser_tail = f" • Seri: ...{ser[-6:]}" if ser else ""
            ctk.CTkCheckBox(
                scroll,
                text=f"🟢 {drv}:  {disp}{ser_tail}",
                variable=var,
                font=ctk.CTkFont(size=13),
            ).pack(anchor="w", padx=8, pady=6)

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(8, 12))
        ctk.CTkButton(
            footer, text="İptal", width=100, fg_color="#555555", command=self.destroy
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            footer, text="✅ Seçilenlerle Devam Et", width=190,
            fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=13, weight="bold"), command=self._confirm,
        ).pack(side="right")

    def _confirm(self):
        """En az bir USB işaretli olduğunu doğrulayıp seçili usb_key listesini kaydeder."""
        chosen = [ukey for var, ukey in self._vars if var.get() and ukey]
        if not chosen:
            messagebox.showwarning("Seçim Gerekli", "Lütfen en az bir USB sürücüsü seçin.", parent=self)
            return
        self.selected_keys = chosen
        self.destroy()
