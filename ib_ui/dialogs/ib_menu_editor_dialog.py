"""İki bölmeli Master-Detail Kullanım İşlemleri (Menü Özelleştirme ve JSON Paylaşım) penceresi."""

import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List, Optional, Set
import customtkinter as ctk

from ib_core.ib_menu_catalog import MenuCatalog, get_menu_catalog
from ib_core.ib_menu_io import (
    MenuModeImportError,
    export_menu_mode_json,
    parse_and_validate_menu_mode_json,
)
from ib_core.ib_menu_manager import MenuAppearance, MenuManager, get_menu_manager
from ib_ui.dialogs.ib_menu_editor_tree import LOCK_BADGE, MenuEditorTreeMixin
from ib_ui.explorer.ib_theme import __version__
from ib_ui.explorer.ib_window_utils import attach_tooltip, configure_modal_dialog, release_modal_grab

_NEW_MODE_LABEL = "(Yeni Mod)"
_PRESET_COMBO_PREFIX = "📦 "


class MenuEditorDialog(ctk.CTkToplevel, MenuEditorTreeMixin):
    """Kullanım modlarını ağaçtan özelleştirme, yeniden adlandırma/üzerine yazma ve JSON aktarım penceresi."""

    def __init__(
        self,
        parent: Any,
        db: Any = None,
        menu_manager: Optional[MenuManager] = None,
        catalog: Optional[MenuCatalog] = None,
        initial_appearance: Optional[MenuAppearance] = None,
        initial_mode_name: str = "",
    ) -> None:
        """Kullanım İşlemleri penceresini başlatır."""
        super().__init__(parent)
        self.parent_app = parent
        self.db = db if db is not None else getattr(parent, "db", None)
        self.menu_manager: MenuManager = menu_manager if menu_manager is not None else get_menu_manager(db=self.db)
        self.catalog: MenuCatalog = catalog if catalog is not None else self.menu_manager.catalog
        if self.catalog is None:
            self.catalog = get_menu_catalog()

        src_app = initial_appearance if initial_appearance is not None else self.menu_manager.appearance
        self._working_appearance = MenuAppearance.from_dict(src_app.to_dict())
        self.applied_appearance: Optional[MenuAppearance] = None
        self.last_saved_mode_name: str = ""

        self._loaded_mode_name: str = ""
        self._loaded_mode_id: Optional[int] = None
        self._disabled_ids: Set[str] = set()
        self._dirty: bool = False
        self._status_notice: str = ""
        self._node_item_map: Dict[str, str] = {}
        self._node_group_ids: Dict[str, List[str]] = {}
        self._preset_combo_map: Dict[str, Any] = {}

        self.title("Kullanım İşlemleri")
        configure_modal_dialog(
            self,
            parent=parent,
            width=1000,
            height=680,
            min_width=860,
            min_height=560,
            modal=True,
        )
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda _e: self._on_close())

        self._build_ui()
        self._refresh_saved_modes_combo(select_name=initial_mode_name)
        if initial_mode_name:
            self._load_mode_by_name(initial_mode_name)
        else:
            self._rebuild_tree(preserve_open=False)

    def _build_ui(self) -> None:
        """Sol ağaç paneli, sağ mod/detay paneli ve alt durum/düğme çubuğunu oluşturur."""
        self._dialog_tooltips: List[Any] = []
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=(10, 6))

        self._build_left_tree_panel(body)
        self._build_right_panel(body)

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=14, pady=(2, 12))

        self.status_lbl = ctk.CTkLabel(
            bottom,
            text="",
            font=ctk.CTkFont(size=12),
            text_color="#90caf9",
            anchor="w",
        )
        self.status_lbl.pack(side="left", fill="x", expand=True)

        self.btn_close = ctk.CTkButton(
            bottom,
            text="Kapat",
            width=100,
            height=34,
            fg_color="#455a64",
            hover_color="#546e7a",
            command=self._on_close,
        )
        self.btn_close.pack(side="right")
        self._dialog_tooltips.append(
            attach_tooltip(
                self.btn_close,
                title="Pencereyi Kapat",
                description="Kullanım İşlemleri penceresini kapatır; kaydedilmemiş değişiklik varsa onay sorar.",
            )
        )

    def _build_right_panel(self, parent: Any) -> None:
        """Sağ panelde kayıtlı mod yönetimi, JSON düğmeleri ve seçili öğe detay kartını oluşturur."""
        right = ctk.CTkFrame(parent, width=370, corner_radius=8)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        # Mod seçimi ve bilgiler
        mod_box = ctk.CTkFrame(right, fg_color="transparent")
        mod_box.pack(fill="x", padx=14, pady=(12, 6))

        ctk.CTkLabel(mod_box, text="Kayıtlı Kullanım Modları:", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x")
        self.saved_mode_var = tk.StringVar(value=_NEW_MODE_LABEL)
        self.saved_mode_combo = ctk.CTkComboBox(
            mod_box,
            variable=self.saved_mode_var,
            values=[_NEW_MODE_LABEL],
            state="readonly",
            command=self._on_saved_mode_selected,
        )
        self.saved_mode_combo.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(mod_box, text="Kullanım Modu Adı:", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x")
        self.mode_name_entry = ctk.CTkEntry(mod_box, placeholder_text="Örn: Sadece Yedekleme, Hukuk Ofisi", height=32)
        self.mode_name_entry.pack(fill="x", pady=(4, 8))
        self.mode_name_entry.bind("<KeyRelease>", lambda _e: self._set_dirty(True))

        ctk.CTkLabel(mod_box, text="Açıklama (isteğe bağlı):", font=ctk.CTkFont(size=12), anchor="w").pack(fill="x")
        self.mode_desc_entry = ctk.CTkEntry(mod_box, placeholder_text="Bu düzenin amacını kısaca yazın", height=30)
        self.mode_desc_entry.pack(fill="x", pady=(4, 10))
        self.mode_desc_entry.bind("<KeyRelease>", lambda _e: self._set_dirty(True))

        # CRUD düğmeleri
        crud_row = ctk.CTkFrame(mod_box, fg_color="transparent")
        crud_row.pack(fill="x", pady=(0, 8))
        self.btn_new = ctk.CTkButton(crud_row, text="Yeni", width=72, height=30, fg_color="#37474f", hover_color="#455a64", command=self._on_new_mode)
        self.btn_new.pack(side="left", padx=(0, 4))
        self.btn_save = ctk.CTkButton(crud_row, text="Kaydet", width=80, height=30, fg_color="#2e7d32", hover_color="#1b5e20", command=self._on_save_mode)
        self.btn_save.pack(side="left", padx=(0, 4))
        self.btn_save_as = ctk.CTkButton(crud_row, text="Farklı Kaydet", width=108, height=30, fg_color="#1f538d", hover_color="#14375e", command=self._on_save_as_new_mode)
        self.btn_save_as.pack(side="left", padx=(0, 4))
        self.btn_delete = ctk.CTkButton(crud_row, text="Sil", width=62, height=30, fg_color="#b71c1c", hover_color="#7f0000", command=self._on_delete_mode)
        self.btn_delete.pack(side="left")

        # JSON aktarım düğmeleri
        sep = tk.Frame(right, height=1, bg="#3b4454")
        sep.pack(fill="x", padx=14, pady=8)

        json_box = ctk.CTkFrame(right, fg_color="transparent")
        json_box.pack(fill="x", padx=14, pady=(0, 8))
        ctk.CTkLabel(json_box, text="Taşıma ve Yedekleme (İmzalı JSON):", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", pady=(0, 6))
        j_row = ctk.CTkFrame(json_box, fg_color="transparent")
        j_row.pack(fill="x")
        self.btn_export_json = ctk.CTkButton(j_row, text="📤 Dışa Aktar (JSON)", height=32, command=self._on_export_json)
        self.btn_export_json.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.btn_import_json = ctk.CTkButton(j_row, text="📥 İçe Aktar (JSON)", height=32, command=self._on_import_json)
        self.btn_import_json.pack(side="left", fill="x", expand=True, padx=(5, 0))

        for w, title, desc in (
            (self.btn_new, "Yeni Mod", "Yeni bir kullanım modu oluşturmak için formu ve seçimleri sıfırlar."),
            (self.btn_save, "Kaydet", "Mevcut seçimleri ve görünüm ayarlarını veritabanına kaydeder; ad değiştiyse üzerine yazma veya yeni ekleme sorar."),
            (self.btn_save_as, "Farklı Kaydet", "Mevcut düzeni var olan kaydın üzerine yazmadan her zaman yeni bir kullanım modu olarak ekler."),
            (self.btn_delete, "Modu Sil", "Seçili özel kullanım modunu onay alarak veritabanından kalıcı olarak siler."),
            (self.btn_export_json, "JSON Dışa Aktar", "Mevcut menü seçimlerini ve tüm arayüz font/renk ayarlarını kimlik imzalı JSON dosyası olarak dışa aktarır."),
            (self.btn_import_json, "JSON İçe Aktar", "Daha önce dışa aktarılmış imzalı bir kullanım modu JSON dosyasını doğrulayıp ekrana yükler."),
        ):
            self._dialog_tooltips.append(attach_tooltip(w, title=title, description=desc))

        # Seçili öğe detay kartı
        sep2 = tk.Frame(right, height=1, bg="#3b4454")
        sep2.pack(fill="x", padx=14, pady=8)

        detail_card = ctk.CTkFrame(right, corner_radius=8)
        detail_card.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        ctk.CTkLabel(detail_card, text="ℹ️ Seçili Öğe Detayı", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        self.detail_lbl = ctk.CTkLabel(
            detail_card,
            text="Ağaçtan bir menü seçeneği seçerek detaylarını görüntüleyebilirsiniz.",
            font=ctk.CTkFont(size=12),
            text_color="#cfd8dc",
            wraplength=310,
            justify="left",
            anchor="nw",
        )
        self.detail_lbl.pack(fill="both", expand=True, padx=12, pady=(0, 10))

    def _set_dirty(self, value: bool) -> None:
        """Kaydedilmemiş değişiklik bayrağını ve alt durum özetini günceller."""
        self._dirty = bool(value)
        self._update_status_summary()

    def _set_status_notice(self, text: str) -> None:
        """Alt durum satırında kısa bilgilendirme mesajı gösterir."""
        self._status_notice = str(text or "")
        self._update_status_summary()

    def _update_status_summary(self) -> None:
        """Alt çubuktaki açık/toplam sayaç ve kaydedilmemiş değişiklik bilgisini yeniler."""
        include_ctx = bool(self.customize_ctx_var.get()) if hasattr(self, "customize_ctx_var") else False
        all_ids = self.catalog.get_all_selectable_ids(include_context=include_ctx)
        total = len(all_ids)
        opened = sum(1 for i in all_ids if not self._is_item_disabled(i))
        parts = [f"Durum: {opened} / {total} öğe açık"]
        if self._dirty:
            parts.append("• * Kaydedilmemiş değişiklik var")
        if self._status_notice:
            parts.append(f"• {self._status_notice}")
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=" ".join(parts))

    def _update_detail_card(self, iid: str) -> None:
        """Ağaçta seçili düğümün kimlik, kısayol, araç çubuğu ve açıklama bilgisini detay kartına yazar."""
        item_id = self._node_item_map.get(iid)
        if not item_id:
            self.detail_lbl.configure(text="Grup düğümü seçildi. Tıklayarak altındaki tüm öğeleri topluca açıp kapatabilirsiniz.")
            return
        spec = self.catalog.get_item(item_id)
        if spec is None:
            return
        state_txt = LOCK_BADGE if spec.locked else ("Açık" if not self._is_item_disabled(item_id) else "Kapalı")
        shortcut_txt = f"{spec.accelerator} (kapatılırsa çalışmaz)" if spec.accelerator else "—"
        toolbar_txt = ", ".join(spec.toolbar_ids) + " (birlikte gizlenir)" if spec.toolbar_ids else "—"
        desc_txt = spec.description or "Ek açıklama girilmemiş."
        self.detail_lbl.configure(
            text=(
                f"• Etiket : {spec.label}\n"
                f"• Kimlik : {spec.item_id}\n"
                f"• Durum  : {state_txt}\n"
                f"• Kısayol: {shortcut_txt}\n"
                f"• Toolbar: {toolbar_txt}\n\n"
                f"Açıklama:\n{desc_txt}"
            )
        )

    def _refresh_saved_modes_combo(self, select_name: str = "") -> None:
        """Kayıtlı özel modlar açılır kutusunu yerleşik paketler ve veritabanı kayıtlarıyla yeniler."""
        self._preset_combo_map = {}
        values: List[str] = [_NEW_MODE_LABEL]
        if self.menu_manager is not None and hasattr(self.menu_manager, "get_preset_registry"):
            registry = self.menu_manager.get_preset_registry(reload=True)
            for preset in registry.list_all_presets():
                disp = f"{_PRESET_COMBO_PREFIX}{preset.mode_name}"
                values.append(disp)
                self._preset_combo_map[disp] = preset
        modes = self.db.list_menu_modes() if self.db is not None and hasattr(self.db, "list_menu_modes") else []
        values.extend(str(m["mode_name"]) for m in modes if m.get("mode_name"))
        self.saved_mode_combo.configure(values=values)
        if select_name and select_name in values:
            self.saved_mode_var.set(select_name)
        else:
            self.saved_mode_var.set(_NEW_MODE_LABEL)

    def _on_saved_mode_selected(self, choice: str) -> None:
        """Kayıtlı modlar kutusundan hazır paket veya özel mod seçildiğinde verilerini ekrana yükler."""
        if not choice or choice == _NEW_MODE_LABEL:
            self._on_new_mode()
            return
        if choice in self._preset_combo_map:
            self._load_bundled_preset(self._preset_combo_map[choice], choice)
            return
        self._load_mode_by_name(choice)

    def _load_bundled_preset(self, preset: Any, combo_label: str) -> None:
        """Yerleşik (ib_presets) bir paketi veritabanına yazmadan şablon olarak ağaca yükler."""
        self._loaded_mode_name = ""
        self._loaded_mode_id = None
        self._disabled_ids = set(preset.resolve_disabled_ids(self.catalog))
        self.customize_ctx_var.set(bool(preset.customize_context_menus))
        self.mode_name_entry.delete(0, "end")
        suggested_name = "Sade_Taslak" if getattr(preset, "role", "") == "simple" else str(preset.mode_name)
        self.mode_name_entry.insert(0, suggested_name)
        self.mode_desc_entry.delete(0, "end")
        self.mode_desc_entry.insert(0, str(preset.description or ""))
        self._working_appearance = MenuAppearance.from_dict(preset.appearance.to_dict())
        self.saved_mode_var.set(combo_label)
        self._dirty = False
        self._status_notice = "📦 Hazır paket şablon olarak yüklendi"
        self._rebuild_tree(preserve_open=False)

    def _load_mode_by_name(self, mode_name: str) -> bool:
        """Belirtilen özel kullanım modunu veritabanından okuyup ekrana yükler."""
        if self.db is None or not hasattr(self.db, "get_menu_mode"):
            return False
        rec = self.db.get_menu_mode(mode_name)
        if not isinstance(rec, dict):
            return False
        self._loaded_mode_name = str(rec["mode_name"])
        self._loaded_mode_id = int(rec["id"])
        self._disabled_ids = set(rec.get("disabled_item_ids", []))
        self.customize_ctx_var.set(bool(rec.get("customize_context_menus", False)))
        self.mode_name_entry.delete(0, "end")
        self.mode_name_entry.insert(0, self._loaded_mode_name)
        self.mode_desc_entry.delete(0, "end")
        self.mode_desc_entry.insert(0, str(rec.get("description") or ""))
        if isinstance(rec.get("appearance"), dict) and rec["appearance"]:
            self._working_appearance = MenuAppearance.from_dict(rec["appearance"])
        self.saved_mode_var.set(self._loaded_mode_name)
        self._dirty = False
        self._status_notice = ""
        self._rebuild_tree(preserve_open=False)
        return True

    def _on_new_mode(self) -> None:
        """Yeni bir boş kullanım modu düzenleme oturumu başlatır."""
        self._loaded_mode_name = ""
        self._loaded_mode_id = None
        self._disabled_ids = set()
        self.customize_ctx_var.set(False)
        self.mode_name_entry.delete(0, "end")
        self.mode_desc_entry.delete(0, "end")
        self.saved_mode_var.set(_NEW_MODE_LABEL)
        self._dirty = False
        self._status_notice = "Yeni mod hazır"
        self._rebuild_tree(preserve_open=False)

    def _prompt_rename_or_new_choice(self, old_name: str, new_name: str) -> str:
        """Mevcut modun adı değiştiğinde üzerine yazma veya yeni ekleme seçimi sunan modal pencere."""
        result = {"choice": "cancel"}
        dlg = ctk.CTkToplevel(self)
        dlg.title("Mod Adı Değiştirildi")
        configure_modal_dialog(dlg, parent=self, width=480, height=210, min_width=440, min_height=190, modal=True)
        dlg.resizable(False, False)

        ctk.CTkLabel(
            dlg,
            text=(
                f"'{old_name}' tanımının adını '{new_name}' olarak değiştirdiniz.\n\n"
                "Nasıl kaydetmek istersiniz?"
            ),
            font=ctk.CTkFont(size=13),
            wraplength=430,
            justify="left",
        ).pack(fill="x", padx=20, pady=(20, 18))

        def _pick(val: str) -> None:
            result["choice"] = val
            release_modal_grab(dlg, self)
            dlg.destroy()

        row = ctk.CTkFrame(dlg, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(0, 14))
        btn_ow = ctk.CTkButton(row, text="Üzerine Yaz (Güncelle)", fg_color="#2e7d32", hover_color="#1b5e20", command=lambda: _pick("overwrite"))
        btn_ow.pack(side="left", expand=True, fill="x", padx=(0, 6))
        btn_nw = ctk.CTkButton(row, text="Yeni Tanım Olarak Ekle", fg_color="#1f538d", hover_color="#14375e", command=lambda: _pick("new"))
        btn_nw.pack(side="left", expand=True, fill="x", padx=(0, 6))
        btn_cn = ctk.CTkButton(row, text="İptal", width=70, fg_color="#455a64", hover_color="#546e7a", command=lambda: _pick("cancel"))
        btn_cn.pack(side="left")
        attach_tooltip(btn_ow, title="Üzerine Yaz", description="Mevcut kullanım modunun adını ve ayarlarını günceller.")
        attach_tooltip(btn_nw, title="Yeni Tanım Ekle", description="Eski modu koruyarak yeni isimle ayrı bir kullanım modu oluşturur.")
        attach_tooltip(btn_cn, title="İptal", description="Kaydetme işlemini iptal edip düzenleme ekranına döner.")

        dlg.protocol("WM_DELETE_WINDOW", lambda: _pick("cancel"))
        self.wait_window(dlg)
        return result["choice"]

    def _on_save_mode(self, *, force_new: bool = False) -> bool:
        """Aktif seçimleri ve görünüm ayarlarını veritabanına kaydeder."""
        if self.db is None or not hasattr(self.db, "save_menu_mode"):
            messagebox.showerror("Veritabanı Yok", "Veritabanı bağlantısı bulunamadı.", parent=self)
            return False
        target_name = self.mode_name_entry.get().strip()
        if not target_name:
            messagebox.showwarning("Eksik Bilgi", "Lütfen bir 'Kullanım Modu Adı' girin.", parent=self)
            return False
        if MenuManager.is_reserved_mode_name(target_name):
            messagebox.showwarning("Geçersiz Ad", f"'{target_name}' sistem tarafından ayrılmış bir mod adıdır.", parent=self)
            return False

        desc = self.mode_desc_entry.get().strip()
        locked_ids = self.catalog.get_locked_item_ids()
        clean_disabled = sorted(i for i in self._disabled_ids if i not in locked_ids)
        app_dict = self._working_appearance.to_dict()
        ctx_flag = bool(self.customize_ctx_var.get())

        try:
            if force_new:
                saved = self.db.rename_or_overwrite_menu_mode(
                    self._loaded_mode_name or target_name,
                    target_name,
                    disabled_item_ids=clean_disabled,
                    description=desc,
                    customize_context_menus=ctx_flag,
                    appearance=app_dict,
                    overwrite_existing=False,
                )
            elif self._loaded_mode_name and target_name.lower() != self._loaded_mode_name.lower():
                choice = self._prompt_rename_or_new_choice(self._loaded_mode_name, target_name)
                if choice == "cancel":
                    return False
                saved = self.db.rename_or_overwrite_menu_mode(
                    self._loaded_mode_name,
                    target_name,
                    disabled_item_ids=clean_disabled,
                    description=desc,
                    customize_context_menus=ctx_flag,
                    appearance=app_dict,
                    overwrite_existing=(choice == "overwrite"),
                )
            else:
                saved = self.db.save_menu_mode(
                    target_name,
                    clean_disabled,
                    description=desc,
                    customize_context_menus=ctx_flag,
                    appearance=app_dict,
                    mode_id=self._loaded_mode_id,
                )
        except ValueError as exc:
            messagebox.showwarning("Kayıt Hatası", str(exc), parent=self)
            return False

        self._loaded_mode_name = str(saved["mode_name"])
        self._loaded_mode_id = int(saved["id"])
        self.last_saved_mode_name = self._loaded_mode_name
        self.applied_appearance = MenuAppearance.from_dict(app_dict)
        self._refresh_saved_modes_combo(select_name=self._loaded_mode_name)
        self._dirty = False
        self._set_status_notice(f"✅ '{self._loaded_mode_name}' kaydedildi")
        return True

    def _on_save_as_new_mode(self) -> bool:
        """Mevcut düzeni her zaman yeni bir kayıt olarak ekler."""
        return self._on_save_mode(force_new=True)

    def _on_delete_mode(self) -> bool:
        """Seçili özel kullanım modunu onay alarak veritabanından siler."""
        target = self._loaded_mode_name or self.mode_name_entry.get().strip()
        if not target or self.db is None or not hasattr(self.db, "delete_menu_mode"):
            messagebox.showinfo("Bilgi", "Silmek için önce kayıtlı bir kullanım modu seçin.", parent=self)
            return False
        if not messagebox.askyesno("Modu Sil", f"'{target}' kullanım modunu silmek istediğinize emin misiniz?", parent=self):
            return False
        try:
            ok = self.db.delete_menu_mode(target)
        except ValueError as exc:
            messagebox.showwarning("Silinemedi", str(exc), parent=self)
            return False
        if ok:
            self._refresh_saved_modes_combo()
            self._on_new_mode()
            self._set_status_notice(f"🗑️ '{target}' silindi")
        return ok

    def _on_export_json(self, file_path: Optional[str] = None) -> bool:
        """Mevcut seçimleri ve tüm Arayüz/Kullanım İşlemleri ayarlarını imzalı JSON olarak dışa aktarır."""
        mode_name = self.mode_name_entry.get().strip()
        if not mode_name or MenuManager.is_reserved_mode_name(mode_name):
            messagebox.showwarning("Geçersiz Ad", "Dışa aktarmadan önce geçerli bir 'Kullanım Modu Adı' girin.", parent=self)
            return False
        out_path = file_path or filedialog.asksaveasfilename(
            title="Kullanım Modunu Dışa Aktar",
            defaultextension=".json",
            initialfile=f"ib_menu_{mode_name.lower().replace(' ', '_')}.json",
            filetypes=[("JSON Dosyası", "*.json")],
            parent=self,
        )
        if not out_path:
            return False
        try:
            export_menu_mode_json(
                out_path,
                mode_name=mode_name,
                disabled_item_ids=self._disabled_ids,
                appearance=self._working_appearance,
                description=self.mode_desc_entry.get().strip(),
                customize_context_menus=bool(self.customize_ctx_var.get()),
                app_version=__version__,
            )
            self._set_status_notice("📤 JSON dışa aktarıldı")
            messagebox.showinfo("Dışa Aktarım Tamamlandı", f"Kullanım modu başarıyla kaydedildi:\n{out_path}", parent=self)
            return True
        except Exception as exc:
            messagebox.showerror("Dışa Aktarım Hatası", f"Dosya kaydedilemedi:\n{exc}", parent=self)
            return False

    def _on_import_json(self, file_path: Optional[str] = None) -> bool:
        """İmzalı JSON dosyasını doğrulayıp veritabanına yazmadan önce ekrana yükler."""
        in_path = file_path or filedialog.askopenfilename(
            title="Kullanım Modu İçe Aktar",
            filetypes=[("JSON Dosyası", "*.json")],
            parent=self,
        )
        if not in_path:
            return False
        try:
            parsed = parse_and_validate_menu_mode_json(in_path, catalog=self.catalog)
        except MenuModeImportError as exc:
            messagebox.showerror("Geçersiz JSON Dosyası", str(exc), parent=self)
            return False

        self.mode_name_entry.delete(0, "end")
        self.mode_name_entry.insert(0, parsed["mode_name"])
        self.mode_desc_entry.delete(0, "end")
        self.mode_desc_entry.insert(0, parsed["description"])
        self._disabled_ids = set(parsed["disabled_item_ids"])
        self.customize_ctx_var.set(bool(parsed["customize_context_menus"]))
        self._working_appearance = parsed["appearance"]
        self._dirty = True

        notes = ["📥 JSON yüklendi (kaydetmek için 'Kaydet'e basın)"]
        if parsed["unknown_item_ids"]:
            notes.append(f"{len(parsed['unknown_item_ids'])} eski öğe atlandı")
        if parsed["ignored_locked_ids"]:
            notes.append(f"{len(parsed['ignored_locked_ids'])} kilitli öğe açık tutuldu")
        self._status_notice = " — ".join(notes)
        self._rebuild_tree(preserve_open=False)
        return True

    def _on_close(self) -> None:
        """Kaydedilmemiş değişiklik varsa kullanıcıya onay sorarak pencereyi kapatır."""
        if self._dirty:
            ans = messagebox.askyesnocancel(
                "Kaydedilmemiş Değişiklikler",
                "Yapılan değişiklikler henüz kaydedilmedi.\n\nKapatmadan önce kaydetmek ister misiniz?",
                parent=self,
            )
            if ans is None:
                return
            if ans is True and not self._on_save_mode():
                return
        release_modal_grab(self, self.parent_app)
        try:
            self.destroy()
        except Exception:
            pass
