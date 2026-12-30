"""PDF okuyucu (PdfViewerDialog) için Hızlı Atla (Ctrl+G), son konum, Odak Modu (F10) ve dış değişiklik izleme Mixin'i."""

import json
import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_nav_mixin import parse_quick_jump_query
from ib_ui.viewers.ib_docx_search_mixin import fold_turkish_text
from ib_ui.viewers.ib_docx_ux_mixin import get_file_disk_signature
from ib_ui.viewers.ib_pdf_sidebar_mixin import MIN_PDF_SIDEBAR_WIDTH
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

PDF_LAST_POS_SETTING_KEY = "pdf_last_positions_json"
_MAX_SAVED_POS_FILES = 100
_EXT_POLL_INTERVAL_MS = 3500


class PdfNavMixin:
    """PdfViewerDialog için Hızlı Atla paleti, okuma konumu kalıcılığı, Odak Modu ve disk değişikliği algılama."""

    def _init_pdf_nav_state(self) -> None:
        """Gezinme, Odak Modu ve dış dosya değişikliği izleme durum alanlarını başlatır."""
        self._quick_jump_win = None
        self._focus_mode = False
        self._focus_prev_sidebar = True
        self._focus_banner = None
        self._disk_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        self._last_notified_disk_sig = self._disk_sig
        self._ext_change_banner = None
        self._ext_banner_visible = False
        self._ext_poll_after_id = None

    def _bind_pdf_nav_shortcuts(self) -> None:
        """Ctrl+G (Hızlı Atla), F10 (Odak Modu) ve FocusIn dış değişiklik kontrolünü ShortcutGuard ile bağlar."""
        mgr = self._get_menu_manager()
        mgr.bind_guarded(self, ("<Control-g>", "<Control-G>"), "pdf.go.quick_jump", lambda _e: (self.open_quick_jump_palette(), "break")[1])
        mgr.bind_guarded(self, "<F10>", "pdf.view.focus", lambda _e: self.toggle_focus_mode())
        self.bind("<FocusIn>", self.check_external_file_change, add="+")

    def _cleanup_pdf_nav_on_destroy(self) -> None:
        """Kapanışta son okuma konumunu kaydeder, dış değişiklik zamanlayıcısını ve paleti kapatır."""
        self._save_reading_position()
        aid = getattr(self, "_ext_poll_after_id", None)
        if aid is not None:
            self._ext_poll_after_id = None
            try:
                self.after_cancel(aid)
            except (tk.TclError, RuntimeError):
                pass
        win = getattr(self, "_quick_jump_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.withdraw()
                    win.destroy()
            except tk.TclError:
                pass
            self._quick_jump_win = None

    # --- Son Okuma Konumu Hatırlama ---

    def _nav_path_key(self) -> str:
        """Aktif PDF dosya yolundan veritabanı kaydı için normalize edilmiş anahtar üretir."""
        raw = str(getattr(self, "file_path", "") or "").strip()
        return os.path.normcase(os.path.normpath(raw)) if raw else ""

    def _read_nav_json_dict(self, key: str) -> Dict[str, Any]:
        """Belirtilen veritabanı ayar anahtarındaki JSON nesnesini sözlük olarak okur."""
        db = getattr(self, "db", None)
        if db is None:
            return {}
        try:
            raw = db.get_setting(key, "{}")
            data = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_nav_json_dict(self, key: str, data: Dict[str, Any]) -> None:
        """Konum sözlüğünü üst dosya sayısı sınırına kırparak veritabanına JSON olarak yazar."""
        db = getattr(self, "db", None)
        if db is None:
            return
        try:
            if len(data) > _MAX_SAVED_POS_FILES:
                keys = list(data.keys())[-_MAX_SAVED_POS_FILES:]
                data = {k: data[k] for k in keys}
            db.set_setting(key, json.dumps(data, ensure_ascii=False))
        except Exception:
            pass

    def _save_reading_position(self) -> None:
        """Aktif sayfa numarasını ve dikey kaydırma kesrini veritabanına kalıcı olarak kaydeder."""
        p_key = self._nav_path_key()
        canvas = getattr(self, "pdf_canvas", None)
        if not p_key or canvas is None or getattr(self, "db", None) is None:
            return
        try:
            y_frac = max(0.0, min(1.0, float(canvas.yview()[0])))
        except Exception:
            y_frac = 0.0
        pos_map = self._read_nav_json_dict(PDF_LAST_POS_SETTING_KEY)
        pos_map[p_key] = {"page": int(self._current_page), "y_frac": round(y_frac, 5)}
        self._write_nav_json_dict(PDF_LAST_POS_SETTING_KEY, pos_map)

    def _restore_reading_position(self) -> bool:
        """Belge yeniden açıldığında kayıtlı son okuma sayfasına ve dikey konumuna döner."""
        p_key = self._nav_path_key()
        if not p_key or getattr(self, "db", None) is None or self._page_count <= 0:
            return False
        entry = self._read_nav_json_dict(PDF_LAST_POS_SETTING_KEY).get(p_key)
        if not isinstance(entry, dict):
            return False
        try:
            saved_page = max(0, min(self._page_count - 1, int(entry.get("page", 0) or 0)))
            y_frac = max(0.0, min(1.0, float(entry.get("y_frac", 0.0) or 0.0)))
        except (TypeError, ValueError):
            return False
        if saved_page <= 0 and y_frac <= 0.0:
            return False
        if self._layout_mode == "continuous" and y_frac > 0.0:
            self._current_page = saved_page
            try:
                self.pdf_canvas.yview_moveto(y_frac)
                self.pdf_canvas.update_idletasks()
            except tk.TclError:
                return False
            self._render_visible_pages()
            return True
        return self.go_to_page(saved_page + 1)

    # --- Hızlı Atla Paleti (Ctrl+G) ---

    def execute_quick_jump(self, query: str) -> bool:
        """Hızlı Atla sorgusunu (S24, 24, Y1 veya TOC başlığı) yorumlayıp hedef sayfaya atlar."""
        raw = str(query or "").strip()
        if not raw or self._page_count <= 0:
            return False
        if raw.isdigit():
            raw = f"S{raw}"
        kind, num, txt = parse_quick_jump_query(raw)

        if kind == "page" and num is not None:
            if not (1 <= num <= self._page_count):
                return False
            if hasattr(self, "_push_nav_history"):
                self._push_nav_history()
            return self.go_to_page(num)

        if kind == "bookmark" and num is not None:
            bms = list(getattr(self, "_bookmarks", ()) or ())
            idx = num - 1
            if not (0 <= idx < len(bms)):
                return False
            if hasattr(self, "_push_nav_history"):
                self._push_nav_history()
            return self.go_to_page(int(bms[idx]["page"]) + 1)

        if txt:
            folded_q = fold_turkish_text(txt)
            for _lvl, title, page_num in getattr(self, "_toc_entries", ()) or ():
                if folded_q in fold_turkish_text(title):
                    if hasattr(self, "_push_nav_history"):
                        self._push_nav_history()
                    return self.go_to_page(max(1, min(self._page_count, int(page_num))))
        return False

    def open_quick_jump_palette(self, _event=None):
        """Sayfa (S#), yer imi (Y#) ve İçindekiler başlığı için Hızlı Atla paletini açar (Ctrl+G)."""
        existing = getattr(self, "_quick_jump_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except tk.TclError:
                pass

        win = ctk.CTkToplevel(self)
        self._quick_jump_win = win
        win.title("Hızlı Atla (Ctrl+G)")
        win.geometry("460x360")
        win.transient(self)

        def _close_palette() -> None:
            try:
                if win.winfo_exists():
                    win.withdraw()
                    win.destroy()
            except tk.TclError:
                pass
            if getattr(self, "_quick_jump_win", None) is win:
                self._quick_jump_win = None

        win.bind("<Escape>", lambda _e: (_close_palette(), "break")[1])

        q_var = ctk.StringVar(value="")
        entry = ctk.CTkEntry(
            win,
            textvariable=q_var,
            placeholder_text="S24 (sayfa), Y1 (yer imi) veya başlık adı...",
            height=32,
        )
        entry.pack(fill="x", padx=12, pady=(12, 6))

        wrap = tk.Frame(win, bg="#151921")
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        scroll = ttk.Scrollbar(wrap)
        scroll.pack(side="right", fill="y")
        tree = ttk.Treeview(
            wrap,
            show="tree",
            style="PdfToc.Treeview",
            yscrollcommand=scroll.set,
            selectmode="browse",
        )
        scroll.config(command=tree.yview)
        tree.pack(side="left", fill="both", expand=True)

        items: List[Dict[str, str]] = []
        for p_no in range(1, min(self._page_count + 1, 200)):
            items.append({"label": f"Sayfa {p_no} (S{p_no})", "query": f"S{p_no}"})
        for idx, bm in enumerate(getattr(self, "_bookmarks", ()) or (), start=1):
            items.append({"label": f"Yer İmi: {bm['label']} (Y{idx})", "query": f"Y{idx}"})
        for _lvl, title, page_num in getattr(self, "_toc_entries", ()) or ():
            items.append({"label": f"{title} (S{page_num})", "query": title})

        iid_map: Dict[str, str] = {}

        def _populate(_ev=None) -> None:
            for ch in tree.get_children(""):
                tree.delete(ch)
            iid_map.clear()
            fq = fold_turkish_text(q_var.get().strip())
            for i, it in enumerate(items):
                if not fq or fq in fold_turkish_text(it["label"]):
                    iid = f"qj_{i}"
                    tree.insert("", "end", iid=iid, text=it["label"])
                    iid_map[iid] = it["query"]

        def _go(_ev=None) -> None:
            raw_q = q_var.get().strip()
            sel = tree.selection()
            is_shortcut = bool(raw_q and (raw_q.isdigit() or parse_quick_jump_query(raw_q)[0] != "text"))
            target_q = raw_q if is_shortcut else (iid_map.get(sel[0], raw_q) if sel else raw_q)
            if target_q and self.execute_quick_jump(target_q):
                _close_palette()

        entry.bind("<KeyRelease>", _populate)
        entry.bind("<Return>", _go)
        tree.bind("<Double-1>", _go)
        _populate()
        focus_child_dialog(win, focus_widget=entry)
        return win

    # --- Odak Modu (F10) ---

    def toggle_focus_mode(self, _event=None, force: Optional[bool] = None) -> str:
        """Araç çubuğu, arama çubuğu ve yan paneli gizleyerek Odak Modu'nu açar/kapatır (F10)."""
        target = (not self._focus_mode) if force is None else bool(force)
        if target == self._focus_mode:
            return "break"
        self._focus_mode = target
        if target:
            if hasattr(self, "_capture_and_save_sidebar_width"):
                self._capture_and_save_sidebar_width()
            self._focus_prev_sidebar = bool(getattr(self, "_sidebar_visible", True))
            for attr in ("_toolbar", "search_bar", "meta_bar"):
                w = getattr(self, attr, None)
                if w is not None:
                    w.pack_forget()
            if getattr(self, "_search_drawer_visible", False):
                drawer = getattr(self, "search_drawer_frame", None)
                if drawer is not None:
                    drawer.pack_forget()
            if self._focus_prev_sidebar and getattr(self, "sidebar_frame", None) is not None:
                try:
                    self.paned.forget(self.sidebar_frame)
                except tk.TclError:
                    pass
                self._sidebar_visible = False
            if self._focus_banner is None:
                self._focus_banner = ctk.CTkButton(
                    self,
                    text="Odak Modu — Çıkmak için F10 / Esc veya buraya tıklayın",
                    height=24,
                    fg_color="#1f2937",
                    hover_color="#374151",
                    font=ctk.CTkFont(size=11),
                    command=lambda: self.toggle_focus_mode(force=False),
                )
            self._focus_banner.pack(fill="x", padx=12, pady=(6, 2), before=self.paned)
        else:
            if self._focus_banner is not None:
                self._focus_banner.pack_forget()
            if getattr(self, "_toolbar", None) is not None:
                self._toolbar.pack(fill="x", padx=12, pady=(10, 6), before=self.paned)
            if getattr(self, "search_bar", None) is not None:
                self.search_bar.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
            if getattr(self, "meta_bar", None) is not None:
                self.meta_bar.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
            if self._focus_prev_sidebar and getattr(self, "sidebar_frame", None) is not None:
                try:
                    self.paned.add(
                        self.sidebar_frame,
                        before=self.stage_frame,
                        minsize=MIN_PDF_SIDEBAR_WIDTH,
                        width=int(getattr(self, "_sidebar_width", 280)),
                    )
                    self._sidebar_visible = True
                    safe_after(self, 30, self._apply_saved_sidebar_width)
                except tk.TclError:
                    pass
        return "break"

    # --- Dış Değişiklik Algılama ---

    def _build_external_change_banner(self) -> None:
        """Diskte değişen PDF için yenileme uyarı şeridini oluşturur."""
        banner = ctk.CTkFrame(self, fg_color="#451a03", corner_radius=6, height=34)
        banner.pack_propagate(False)
        ctk.CTkLabel(
            banner,
            text="⚠️ Belge diskte güncellendi. Güncel içeriği görmek için yenileyin.",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#fde68a",
            anchor="w",
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            banner,
            text="✕",
            width=26,
            height=22,
            fg_color="#78350f",
            command=self._hide_external_change_banner,
        ).pack(side="right", padx=(2, 8), pady=6)
        ctk.CTkButton(
            banner,
            text="🔄 Yenile",
            width=78,
            height=22,
            fg_color="#b45309",
            hover_color="#d97706",
            command=self.reload_document_from_disk,
        ).pack(side="right", padx=4, pady=6)
        self._ext_change_banner = banner

    def _hide_external_change_banner(self) -> None:
        """Görünür durumdaki dış dosya değişikliği uyarı şeridini gizler."""
        if self._ext_change_banner is not None and self._ext_banner_visible:
            self._ext_change_banner.pack_forget()
        self._ext_banner_visible = False

    def _reset_external_change_state(self) -> None:
        """Disk imza takibini güncel dosyaya sıfırlar ve değişiklik uyarı şeridini gizler."""
        self._disk_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        self._last_notified_disk_sig = self._disk_sig
        self._hide_external_change_banner()

    def check_external_file_change(self, _event=None) -> bool:
        """Açık PDF dosyasının diskte değişip değişmediğini (mtime_ns, boyut) denetler."""
        cur_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        if cur_sig is None or self._disk_sig is None or cur_sig == self._disk_sig:
            return False
        self._last_notified_disk_sig = cur_sig
        if self._ext_change_banner is not None and not self._ext_banner_visible:
            self._ext_change_banner.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
            self._ext_banner_visible = True
        return True

    def _schedule_external_change_poll(self) -> None:
        """Açık PDF dosyasındaki dış değişiklikleri düzenli aralıklarla denetleyen zamanlayıcıyı başlatır."""
        def _tick() -> None:
            self._ext_poll_after_id = None
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self.check_external_file_change()
            self._ext_poll_after_id = safe_after(self, _EXT_POLL_INTERVAL_MS, _tick)

        self._ext_poll_after_id = safe_after(self, _EXT_POLL_INTERVAL_MS, _tick)
