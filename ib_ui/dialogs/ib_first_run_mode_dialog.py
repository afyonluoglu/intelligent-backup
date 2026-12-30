"""Program ilk kez açıldığında temel kullanım modunu (Gelişmiş / Sade / Diğer Kullanımlar) soran modal pencere."""

import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_core.ib_menu_manager import (
    ADVANCED_MODE_LABEL,
    MODE_ADVANCED,
    MODE_SIMPLE,
    SIMPLE_MODE_LABEL,
    SIMPLE_MODE_NOTICE,
)
from ib_core.ib_menu_presets import load_bundled_presets
from ib_ui.explorer.ib_window_utils import configure_modal_dialog, release_modal_grab

MODE_OTHER_CHOICE = "other"
_EMPTY_OTHER_LABEL = "(Henüz ek kullanım paketi eklenmedi)"
_DEFAULT_SIMPLE_DESC = "Günlük temel yedekleme ve dosya gezintisi için sadeleştirilmiş düzen."
_DEFAULT_OTHER_DESC = "Özel meslek veya kullanım paketleri (ib_presets/) eklendiğinde bu listede otomatik görünür."


class FirstRunModeDialog(ctk.CTkToplevel):
    """Henüz bir kullanım modu seçilmediğinde Gelişmiş, Sade veya Diğer Kullanımlar seçtiren pencere."""

    def __init__(self, parent: Any, menu_manager: Any = None) -> None:
        """İlk açılış kullanım modu seçim penceresini oluşturur."""
        super().__init__(parent)
        self.parent_app = parent
        self.menu_manager = menu_manager
        self.selected_mode: Optional[str] = None
        self.mode_var = tk.StringVar(value=MODE_ADVANCED)

        if self.menu_manager is not None and hasattr(self.menu_manager, "get_preset_registry"):
            registry = self.menu_manager.get_preset_registry(reload=True)
        else:
            registry = load_bundled_presets()
        self._simple_preset = registry.get_simple_preset()
        self._other_presets: List[Any] = list(registry.list_other_presets())
        self._other_presets_by_name: Dict[str, Any] = {p.mode_name: p for p in self._other_presets}

        default_other = self._other_presets[0].mode_name if self._other_presets else _EMPTY_OTHER_LABEL
        self.other_mode_var = tk.StringVar(value=default_other)

        self.title("Hoş Geldiniz — Kullanım Modu Seçimi")
        configure_modal_dialog(
            self,
            parent=parent,
            width=590,
            height=520,
            min_width=520,
            min_height=470,
            modal=True,
        )
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda _e: self._on_close())

        self._build_ui()

    def _build_ui(self) -> None:
        """Üç kullanım modu kartını (Gelişmiş, Sade, Diğer Kullanımlar) ve onay düğmesini oluşturur."""
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=22, pady=18)

        ctk.CTkLabel(
            container,
            text="Intelligent Backup'a Hoş Geldiniz",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            container,
            text=(
                "Başlamadan önce hangi kullanım düzeniyle devam etmek istediğinizi seçin.\n"
                "Bu seçimi daha sonra üst menüdeki 'Ayarlar → Arayüz' sekmesinden dilediğiniz zaman değiştirebilirsiniz."
            ),
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        # Kart 1: Gelişmiş Kullanım
        adv_card = ctk.CTkFrame(container, corner_radius=10)
        adv_card.pack(fill="x", pady=(0, 10))
        ctk.CTkRadioButton(
            adv_card,
            text=f"{ADVANCED_MODE_LABEL} (Önerilen)",
            variable=self.mode_var,
            value=MODE_ADVANCED,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(
            adv_card,
            text="Tüm menüler, belge okuyucular (PDF/Word/UDF), kod editörleri, gelişmiş arama ve klavye kısayolları tam olarak açıktır.",
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            wraplength=475,
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=38, pady=(0, 12))

        # Kart 2: Sade Kullanım
        simple_card = ctk.CTkFrame(container, corner_radius=10)
        simple_card.pack(fill="x", pady=(0, 10))
        has_simple = self._simple_preset is not None
        simple_title = SIMPLE_MODE_LABEL if has_simple else f"{SIMPLE_MODE_LABEL} (Geliştirme Aşamasında)"
        simple_desc = (
            (self._simple_preset.description or _DEFAULT_SIMPLE_DESC)
            if has_simple
            else _DEFAULT_SIMPLE_DESC
        )
        ctk.CTkRadioButton(
            simple_card,
            text=simple_title,
            variable=self.mode_var,
            value=MODE_SIMPLE,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 4))
        ctk.CTkLabel(
            simple_card,
            text=simple_desc,
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            wraplength=505,
            justify="left",
            anchor="w",
        ).pack(fill="x", padx=38, pady=(0, 12))

        # Kart 3: Diğer Kullanımlar (ib_presets/*.json)
        other_card = ctk.CTkFrame(container, corner_radius=10)
        other_card.pack(fill="x", pady=(0, 14))
        other_row = ctk.CTkFrame(other_card, fg_color="transparent")
        other_row.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkRadioButton(
            other_row,
            text="Diğer Kullanımlar:",
            variable=self.mode_var,
            value=MODE_OTHER_CHOICE,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=(0, 10))
        other_values = [p.mode_name for p in self._other_presets] if self._other_presets else [_EMPTY_OTHER_LABEL]
        self.other_mode_combo = ctk.CTkComboBox(
            other_row,
            variable=self.other_mode_var,
            values=other_values,
            width=290,
            state="readonly" if self._other_presets else "disabled",
            command=self._on_other_preset_selected,
        )
        self.other_mode_combo.pack(side="left", fill="x", expand=True)

        initial_other_desc = (
            (self._other_presets[0].description or "Seçili kullanım paketine ait özel menü düzeni uygulanır.")
            if self._other_presets
            else _DEFAULT_OTHER_DESC
        )
        self.other_desc_lbl = ctk.CTkLabel(
            other_card,
            text=initial_other_desc,
            font=ctk.CTkFont(size=12),
            text_color="#b0bec5",
            wraplength=505,
            justify="left",
            anchor="w",
        )
        self.other_desc_lbl.pack(fill="x", padx=38, pady=(2, 12))

        btn_row = ctk.CTkFrame(container, fg_color="transparent")
        btn_row.pack(fill="x", side="bottom", pady=(6, 0))

        self.continue_btn = ctk.CTkButton(
            btn_row,
            text="Devam Et",
            width=140,
            height=36,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.confirm_selection,
        )
        self.continue_btn.pack(side="right")

        ctk.CTkButton(
            btn_row,
            text="Daha Sonra Sor",
            width=130,
            height=36,
            fg_color="#455a64",
            hover_color="#546e7a",
            command=self._on_close,
        ).pack(side="right", padx=(0, 8))

    def _on_other_preset_selected(self, choice: str) -> None:
        """Diğer Kullanımlar combobox seçildiğinde radyo düğmesini ve açıklama metnini günceller."""
        preset = self._other_presets_by_name.get(choice)
        if preset is None:
            return
        self.mode_var.set(MODE_OTHER_CHOICE)
        self.other_desc_lbl.configure(
            text=preset.description or "Seçili kullanım paketine ait özel menü düzeni uygulanır."
        )

    def confirm_selection(self) -> bool:
        """Seçimi doğrular; geçerli modu kalıcı olarak kaydeder ve pencereyi kapatır."""
        chosen = self.mode_var.get()
        if chosen == MODE_SIMPLE:
            if self._simple_preset is None:
                messagebox.showinfo(
                    "Geliştirme Aşamasında",
                    SIMPLE_MODE_NOTICE,
                    parent=self,
                )
                self.mode_var.set(MODE_ADVANCED)
                return False
            self.selected_mode = MODE_SIMPLE
            if self.menu_manager is not None:
                self.menu_manager.set_active_mode(MODE_SIMPLE, persist=True, notify=True)
            self._release_and_destroy()
            return True

        if chosen == MODE_OTHER_CHOICE:
            preset = self._other_presets_by_name.get(self.other_mode_var.get())
            if preset is None:
                messagebox.showinfo(
                    "Paket Bulunamadı",
                    "Henüz ek bir kullanım paketi yüklü değil.",
                    parent=self,
                )
                self.mode_var.set(MODE_ADVANCED)
                return False
            self.selected_mode = preset.mode_key
            if self.menu_manager is not None:
                self.menu_manager.set_active_mode(preset.mode_key, persist=True, notify=True)
            self._release_and_destroy()
            return True

        self.selected_mode = MODE_ADVANCED
        if self.menu_manager is not None:
            self.menu_manager.set_active_mode(MODE_ADVANCED, persist=True, notify=True)
        self._release_and_destroy()
        return True

    def _on_close(self) -> None:
        """Seçim yapılmadan kapatıldığında veritabanına yazmadan pencereyi kapatır."""
        self.selected_mode = None
        self._release_and_destroy()

    def _release_and_destroy(self) -> None:
        """Modal grab kilidini serbest bırakıp pencereyi kapatır."""
        release_modal_grab(self, self.parent_app)
        try:
            self.destroy()
        except Exception:
            pass


def show_first_run_mode_dialog(parent: Any, menu_manager: Any = None) -> Optional[str]:
    """İlk açılış kullanım modu penceresini modal açar ve onaylanan modu (veya None) döndürür."""
    dlg = FirstRunModeDialog(parent, menu_manager=menu_manager)
    try:
        parent.wait_window(dlg)
    except Exception:
        pass
    return dlg.selected_mode
