"""Ana ekran Geniş Ön İzleme modu (Ctrl+Shift+Q / Esc) yönetim Mixin'i."""

import tkinter as tk


class MobileExplorerWidePreviewMixin:
    """Klasör ağacı, filtre çubuğu, yer imleri ve rozet çubuğunu gizleyip en geniş ön izleme alanını yöneten Mixin."""

    def _toggle_wide_preview_shortcut(self, _event=None) -> str:
        """Ctrl+Shift+Q kısayolu ile Geniş Ön İzleme modunu açar veya kapatır."""
        if hasattr(self, "wide_preview_var"):
            self.wide_preview_var.set(not self.wide_preview_var.get())
            self.toggle_wide_preview_mode()
        return "break"

    def _on_main_escape_pressed(self, _event=None):
        """Ana ekranda açık olan Geniş Ön İzleme modunu veya sağ Hızlı Ön İzleme panelini Esc ile kapatır."""
        if getattr(self, "_wide_preview_active", False):
            self.toggle_wide_preview_mode(force_state=False)
            return "break"
        pane = getattr(self, "preview_pane", None)
        is_preview_open = bool(
            (getattr(self, "show_preview_var", None) and self.show_preview_var.get())
            or (pane is not None and pane.winfo_manager() == "pack")
        )
        if is_preview_open:
            if hasattr(self, "show_preview_var"):
                self.show_preview_var.set(False)
            if hasattr(self, "toggle_preview_pane"):
                self.toggle_preview_pane()
            elif pane is not None:
                pane.pack_forget()
            file_list = getattr(self, "file_list", None)
            if file_list is not None:
                try:
                    file_list.focus_set()
                except tk.TclError:
                    pass
            return "break"
        return None

    def toggle_wide_preview_mode(self, force_state=None) -> bool:
        """Ana ekranı Geniş Ön İzleme moduna geçirir veya önceki düzeni tamamen geri yükler."""
        var = getattr(self, "wide_preview_var", None)
        if force_state is None:
            enable = bool(var.get()) if var is not None else (not getattr(self, "_wide_preview_active", False))
        else:
            enable = bool(force_state)
            if var is not None:
                var.set(enable)

        if enable == bool(getattr(self, "_wide_preview_active", False)):
            return enable

        if enable:
            self._enter_wide_preview_mode()
        else:
            self._exit_wide_preview_mode()
        return enable

    def _enter_wide_preview_mode(self) -> None:
        """Normal düzen durumunu kaydeder, çevre panelleri gizler ve Geniş Ön İzleme modunu etkinleştirir."""
        col_widths = {}
        file_list = getattr(self, "file_list", None)
        if file_list is not None:
            for cid in ("#0", "type", "size", "date"):
                try:
                    col_widths[cid] = int(file_list.column(cid, "width"))
                except tk.TclError:
                    pass
        self._wide_preview_prev_state = {
            "preview_open": bool(getattr(self, "show_preview_var", None) and self.show_preview_var.get()),
            "bookmarks_visible": bool(getattr(self, "show_bookmarks_var", None) and self.show_bookmarks_var.get()),
            "col_widths": col_widths,
        }
        self._wide_preview_active = True

        for attr in ("tree_frame", "file_header", "bookmarks_bar", "action_bar"):
            widget = getattr(self, attr, None)
            if widget is not None:
                try:
                    widget.pack_forget()
                except tk.TclError:
                    pass

        if file_list is not None:
            try:
                file_list.configure(displaycolumns=("date",))
            except tk.TclError:
                pass

        if hasattr(self, "show_preview_var"):
            self.show_preview_var.set(True)
        if hasattr(self, "preview_toggle_btn"):
            self.preview_toggle_btn.configure(fg_color="#1f538d")

        pane = getattr(self, "preview_pane", None)
        if pane is not None:
            pane.set_wide_mode(True)
            pane.pack_forget()
            pane.pack(side="right", fill="y", padx=(5, 0), before=self.file_list_frame)
            self.after(30, pane.update_preview_now)

        self._ensure_file_list_focus_and_selection()

    def _exit_wide_preview_mode(self) -> None:
        """Geniş Ön İzleme öncesindeki tüm panel, sütun ve ön izleme durumunu eksiksiz geri yükler."""
        self._wide_preview_active = False
        prev = getattr(self, "_wide_preview_prev_state", None) or {}
        self._wide_preview_prev_state = None

        pane = getattr(self, "preview_pane", None)
        if pane is not None:
            pane.set_wide_mode(False)

        bm_bar = getattr(self, "bookmarks_bar", None)
        if bm_bar is not None and prev.get("bookmarks_visible", True):
            try:
                bm_bar.pack(fill="x", padx=6, pady=(0, 4), before=self.explorer_frame)
            except tk.TclError:
                pass

        action_bar = getattr(self, "action_bar", None)
        if action_bar is not None:
            try:
                action_bar.pack(fill="x", padx=6, pady=(4, 4))
            except tk.TclError:
                pass

        tree_frame = getattr(self, "tree_frame", None)
        if tree_frame is not None:
            try:
                target = pane if (pane is not None and pane.winfo_manager() == "pack") else self.file_list_frame
                tree_frame.pack(side="left", fill="both", expand=False, padx=(0, 5), before=target)
            except tk.TclError:
                pass

        file_header = getattr(self, "file_header", None)
        if file_header is not None:
            try:
                file_header.pack(fill="x", padx=10, pady=(2, 2), before=self.file_container)
            except tk.TclError:
                pass

        file_list = getattr(self, "file_list", None)
        if file_list is not None:
            try:
                file_list.configure(displaycolumns="#all")
                for cid, w in (prev.get("col_widths") or {}).items():
                    if w > 0:
                        file_list.column(cid, width=w)
            except tk.TclError:
                pass

        was_open = bool(prev.get("preview_open", False))
        if hasattr(self, "show_preview_var"):
            self.show_preview_var.set(was_open)
        if hasattr(self, "toggle_preview_pane"):
            self.toggle_preview_pane()

        if file_list is not None:
            try:
                file_list.focus_set()
            except tk.TclError:
                pass

    def _ensure_file_list_focus_and_selection(self) -> None:
        """Geniş mod açıldığında klavye odağını tabloya verir ve seçim yoksa ilk gerçek dosyayı seçer."""
        file_list = getattr(self, "file_list", None)
        if file_list is None:
            return
        try:
            items_data = getattr(self, "current_items_data", None) or {}
            cur_sel = [rid for rid in file_list.selection() if not items_data.get(rid, {}).get("is_parent_nav")]
            if not cur_sel:
                first_file = None
                first_real = None
                for rid in file_list.get_children():
                    info = items_data.get(rid, {})
                    if info.get("is_parent_nav"):
                        continue
                    if first_real is None:
                        first_real = rid
                    if not info.get("is_folder") and first_file is None:
                        first_file = rid
                        break
                pick = first_file or first_real
                if pick is not None:
                    file_list.selection_set(pick)
                    file_list.focus(pick)
                    file_list.see(pick)
            file_list.focus_set()
            self.after(20, file_list.focus_set)
        except tk.TclError:
            pass

    def _scroll_preview_from_file_list(self, units: int = 0, pages: int = 0, wide_only: bool = False):
        """Odağı tablodan çıkarmadan sağdaki ön izleme içeriğini kaydırır."""
        if wide_only and not getattr(self, "_wide_preview_active", False):
            return None
        pane = getattr(self, "preview_pane", None)
        if pane is None:
            return None
        try:
            if pane.winfo_ismapped() and pane.scroll_content(units=units, pages=pages):
                return "break"
        except tk.TclError:
            pass
        return None
