"""HTML Editör için çoklu dosya sekmesi (tab bar) yönetimi Mixin'i."""

import os
import tkinter as tk
from typing import Dict, List
import customtkinter as ctk


class HtmlTabsMixin:
    """HtmlEditorDialog içinde aynı anda birden fazla HTML dosyasını sekmelerde açmayı yönetir."""

    def _init_tabs_state(self) -> None:
        """Sekme listesi ve aktif sekme indeksini başlatır."""
        self._tabs: List[Dict[str, object]] = []
        self._active_tab_idx: int = -1
        self._tab_bar = None

    def _build_tabs_bar(self) -> None:
        """Üst araç çubuğu altında kompakt sekme şeridini oluşturur."""
        self._tab_bar = ctk.CTkFrame(self, height=30, corner_radius=4, fg_color="#181c24")
        self._tab_bar.pack(fill="x", padx=8, pady=(0, 3))
        self._tab_bar.pack_propagate(False)

    def _sync_current_tab_buffer(self) -> None:
        """Aktif sekmenin içerik, yol, kirli bayrağı ve JS iznini bellek tamponuna kaydeder."""
        if 0 <= self._active_tab_idx < len(self._tabs):
            tab = self._tabs[self._active_tab_idx]
            tab["content"] = self.code_text.get("1.0", "end-1c")
            tab["file_path"] = self.file_path
            tab["dirty"] = bool(self._dirty)
            tab["js_allowed"] = bool(self.js_allowed_var.get())

    def add_or_switch_tab(self, file_path: str, content: str, mark_dirty: bool = False) -> int:
        """Dosya zaten açıksa o sekmeye geçer; değilse yeni bir sekme ekleyip aktif yapar."""
        norm = os.path.normpath(file_path) if file_path else ""
        if norm:
            for idx, tab in enumerate(self._tabs):
                if tab["file_path"] and os.path.normcase(str(tab["file_path"])) == os.path.normcase(norm):
                    self.switch_to_tab(idx)
                    return idx

        if self._active_tab_idx >= 0:
            self._sync_current_tab_buffer()

        self._tabs.append({
            "file_path": norm,
            "content": str(content or ""),
            "dirty": bool(mark_dirty),
            "js_allowed": False,
        })
        new_idx = len(self._tabs) - 1
        self._active_tab_idx = new_idx
        self.file_path = norm
        self._preview_engine.base_dir = os.path.dirname(norm) if norm else ""
        self.js_allowed_var.set(False)
        self._set_editor_content(content, mark_dirty=mark_dirty)
        self._render_tabs_bar()
        self.refresh_preview_now()
        return new_idx

    def switch_to_tab(self, index: int) -> None:
        """Belirtilen sekme indeksine geçer ve editör içeriğini/önizlemeyi günceller."""
        if index < 0 or index >= len(self._tabs) or index == self._active_tab_idx:
            return
        self._sync_current_tab_buffer()
        self._active_tab_idx = index
        tab = self._tabs[index]
        self.file_path = str(tab["file_path"] or "")
        self._preview_engine.base_dir = os.path.dirname(self.file_path) if self.file_path else ""
        self.js_allowed_var.set(bool(tab.get("js_allowed", False)))
        self._set_editor_content(str(tab.get("content") or ""), mark_dirty=bool(tab.get("dirty", False)))
        self._render_tabs_bar()
        self.refresh_preview_now()
        if hasattr(self, "_outline_visible") and self._outline_visible:
            self.refresh_outline_panel()

    def close_tab(self, index: int) -> None:
        """Verilen sekmeyi kapatır; son sekme kapanırsa boş HTML5 belgesi açar."""
        if index < 0 or index >= len(self._tabs):
            return
        del self._tabs[index]
        if not self._tabs:
            self._active_tab_idx = -1
            self.new_document()
            return
        next_idx = min(index, len(self._tabs) - 1)
        self._active_tab_idx = -1
        self.switch_to_tab(next_idx)

    def _render_tabs_bar(self) -> None:
        """Açık sekmeleri üst sekme şeridine çizer."""
        if self._tab_bar is None or not self._tab_bar.winfo_exists():
            return
        for child in self._tab_bar.winfo_children():
            child.destroy()
        for idx, tab in enumerate(self._tabs):
            name = os.path.basename(str(tab["file_path"])) if tab["file_path"] else "Adsız.html"
            if tab.get("dirty"):
                name += " *"
            is_act = idx == self._active_tab_idx
            btn = ctk.CTkButton(
                self._tab_bar,
                text=name,
                height=24,
                width=max(90, len(name) * 8 + 16),
                fg_color="#1f538d" if is_act else "#2b303b",
                hover_color="#2a67ad",
                font=ctk.CTkFont(size=11, weight="bold" if is_act else "normal"),
                command=lambda i=idx: self.switch_to_tab(i),
            )
            btn.pack(side="left", padx=(4, 0), pady=3)
            if len(self._tabs) > 1:
                xbtn = ctk.CTkButton(
                    self._tab_bar,
                    text="×",
                    width=20,
                    height=24,
                    fg_color="#2b303b",
                    hover_color="#b71c1c",
                    command=lambda i=idx: self.close_tab(i),
                )
                xbtn.pack(side="left", padx=(1, 4), pady=3)
