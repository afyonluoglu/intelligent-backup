"""UDF (.udf) okuyucu için son konum, yer imleri, Hızlı Atla, Odak Modu, canlı % ve dış değişiklik izleme Mixin'i."""

import json
import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_nav_mixin import parse_quick_jump_query
from ib_ui.viewers.ib_docx_search_mixin import fold_turkish_text
from ib_ui.viewers.ib_docx_ux_mixin import compute_reading_progress_percent, get_file_disk_signature
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

UDF_LAST_POS_SETTING_KEY = "udf_last_positions_json"
UDF_BOOKMARKS_SETTING_KEY = "udf_bookmarks_json"
UDF_SIDEBAR_WIDTH_SETTING_KEY = "udf_viewer_sidebar_width"
DEFAULT_UDF_SIDEBAR_WIDTH = 282
MIN_UDF_SIDEBAR_WIDTH = 210
MAX_UDF_SIDEBAR_WIDTH = 560
_MAX_SAVED_FILES = 100
_EXT_POLL_INTERVAL_MS = 3500


class UdfNavMixin:
    """UdfViewerDialog için okuma rahatlığı, gezinme ve dış değişiklik izleme özellikleri sağlar."""

    def _init_udf_nav_state(self) -> None:
        """Gezinme, yer imi, odak modu ve dış değişiklik izleme durum alanlarını başlatır."""
        self._bookmarks: List[Dict[str, Any]] = []
        self._bookmark_nav_idx = -1
        self._quick_jump_win = None
        self._focus_mode = False
        self._focus_prev_toc = True
        self._focus_banner = None
        self._reading_pct = 0
        self.progress_lbl = None
        self._disk_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        self._last_notified_disk_sig = self._disk_sig
        self._ext_change_banner = None
        self._ext_banner_visible = False
        self._ext_poll_after_id = None
        self._sidebar_width = self._load_saved_sidebar_width()

    def _load_saved_sidebar_width(self) -> int:
        """Veritabanından kayıtlı sol panel genişliğini güvenli aralıkta okur."""
        db = getattr(self, "db", None)
        if db is None:
            return DEFAULT_UDF_SIDEBAR_WIDTH
        try:
            raw = db.get_setting(UDF_SIDEBAR_WIDTH_SETTING_KEY, str(DEFAULT_UDF_SIDEBAR_WIDTH))
            val = int(float(raw))
            return max(MIN_UDF_SIDEBAR_WIDTH, min(MAX_UDF_SIDEBAR_WIDTH, val))
        except Exception:
            return DEFAULT_UDF_SIDEBAR_WIDTH

    def _bind_sidebar_width_persistence(self) -> None:
        """PanedWindow ayırıcısı bırakıldığında genişliği kaydeder ve açılışta kayıtlı genişliği uygular."""
        paned = getattr(self, "paned", None)
        if paned is not None:
            paned.bind("<ButtonRelease-1>", self._on_sidebar_sash_released, add="+")
        safe_after(self, 30, self._apply_saved_sidebar_width)

    def _apply_saved_sidebar_width(self) -> None:
        """Kayıtlı sol panel genişliğini aktif PanedWindow ayırıcısına anında uygular."""
        if not getattr(self, "_toc_visible", True) or getattr(self, "_focus_mode", False):
            return
        paned = getattr(self, "paned", None)
        if paned is None:
            return
        target = max(MIN_UDF_SIDEBAR_WIDTH, min(MAX_UDF_SIDEBAR_WIDTH, int(self._sidebar_width)))
        try:
            if paned.winfo_exists():
                toc_f = getattr(self, "toc_frame", None)
                if toc_f is not None and toc_f.winfo_exists():
                    try:
                        paned.paneconfigure(toc_f, width=target)
                    except tk.TclError:
                        pass
                if paned.winfo_ismapped():
                    paned.sash_place(0, target, 0)
                    paned.update_idletasks()
        except tk.TclError:
            pass

    def _capture_and_save_sidebar_width(self) -> int:
        """Görünür ve ekranda yerleşik sol panelin güncel genişliğini okuyup veritabanına kalıcı olarak kaydeder."""
        if not getattr(self, "_toc_visible", True) or getattr(self, "_focus_mode", False):
            return int(getattr(self, "_sidebar_width", DEFAULT_UDF_SIDEBAR_WIDTH))
        paned = getattr(self, "paned", None)
        if paned is None:
            return int(getattr(self, "_sidebar_width", DEFAULT_UDF_SIDEBAR_WIDTH))
        try:
            if not paned.winfo_exists() or not paned.winfo_ismapped():
                return int(getattr(self, "_sidebar_width", DEFAULT_UDF_SIDEBAR_WIDTH))
            width = int(paned.sash_coord(0)[0])
        except (tk.TclError, IndexError, ValueError, TypeError):
            return int(getattr(self, "_sidebar_width", DEFAULT_UDF_SIDEBAR_WIDTH))
        if width < MIN_UDF_SIDEBAR_WIDTH:
            return int(getattr(self, "_sidebar_width", DEFAULT_UDF_SIDEBAR_WIDTH))
        clamped = max(MIN_UDF_SIDEBAR_WIDTH, min(MAX_UDF_SIDEBAR_WIDTH, width))
        self._sidebar_width = clamped
        db = getattr(self, "db", None)
        if db is not None:
            try:
                db.set_setting(UDF_SIDEBAR_WIDTH_SETTING_KEY, str(clamped))
            except Exception:
                pass
        return clamped

    def _on_sidebar_sash_released(self, _event=None) -> None:
        """Sol panel ayırıcısı bırakıldığında güncel genişliği kaydeder."""
        self._capture_and_save_sidebar_width()

    def _nav_path_key(self) -> str:
        """Ayar sözlüklerinde kullanılacak normalleştirilmiş dosya yolu anahtarını döndürür."""
        raw = str(getattr(self, "file_path", "") or "").strip()
        return os.path.normcase(os.path.normpath(raw)) if raw else ""

    def _read_json_setting_dict(self, key: str) -> Dict[str, Any]:
        """Veritabanından belirtilen anahtardaki JSON ayarını sözlük olarak okur."""
        db = getattr(self, "db", None)
        if db is None:
            return {}
        try:
            raw = db.get_setting(key, "{}")
            data = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_json_setting_dict(self, key: str, data: Dict[str, Any]) -> None:
        """Sözlük verisini en fazla kayıt sınırı uygulayarak veritabanına JSON olarak yazar."""
        db = getattr(self, "db", None)
        if db is None:
            return
        try:
            if len(data) > _MAX_SAVED_FILES:
                keys = list(data.keys())[-_MAX_SAVED_FILES:]
                data = {k: data[k] for k in keys}
            db.set_setting(key, json.dumps(data, ensure_ascii=False))
        except Exception:
            pass

    def _cleanup_udf_nav_on_destroy(self) -> None:
        """Kapanışta son okuma konumunu kaydeder, zamanlayıcıları ve Hızlı Atla penceresini temizler."""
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

    # --- F6.2 Son Okuma Konumu Hatırlama ---

    def _save_reading_position(self) -> None:
        """Açık belgenin geçerli dikey kaydırma konumunu veritabanına kaydeder."""
        p_key = self._nav_path_key()
        tb = getattr(self, "doc_text", None)
        if not p_key or tb is None or getattr(self, "db", None) is None:
            return
        try:
            y_frac = max(0.0, min(1.0, float(tb.yview()[0])))
        except Exception:
            return
        pos_map = self._read_json_setting_dict(UDF_LAST_POS_SETTING_KEY)
        pos_map[p_key] = {"y_frac": round(y_frac, 5)}
        self._write_json_setting_dict(UDF_LAST_POS_SETTING_KEY, pos_map)

    def _restore_reading_position(self) -> bool:
        """Kayıtlı son okuma konumunu yükler ve belgeyi o konuma kaydırır."""
        p_key = self._nav_path_key()
        tb = getattr(self, "doc_text", None)
        if not p_key or tb is None or getattr(self, "db", None) is None:
            return False
        entry = self._read_json_setting_dict(UDF_LAST_POS_SETTING_KEY).get(p_key)
        if not isinstance(entry, dict):
            return False
        try:
            y_frac = max(0.0, min(1.0, float(entry.get("y_frac", 0.0) or 0.0)))
        except (TypeError, ValueError):
            return False
        if y_frac <= 0.0:
            return False
        try:
            tb.yview_moveto(y_frac)
            f, l = tb.yview()
            self._reading_pct = compute_reading_progress_percent(f, l)
            if self.progress_lbl is not None:
                self.progress_lbl.configure(text=f"📖 %{self._reading_pct}")
            return True
        except tk.TclError:
            return False

    # --- F6.3 Yer İmleri (Ctrl+B, F2 / Shift+F2) ---

    def _load_saved_bookmarks(self) -> None:
        """Geçerli belgeye ait kayıtlı yer imlerini veritabanından yükler."""
        p_key = self._nav_path_key()
        if not p_key:
            self._bookmarks = []
            return
        raw_list = self._read_json_setting_dict(UDF_BOOKMARKS_SETTING_KEY).get(p_key)
        cleaned: List[Dict[str, Any]] = []
        if isinstance(raw_list, list):
            for it in raw_list:
                if isinstance(it, dict) and isinstance(it.get("line"), int) and it["line"] >= 1:
                    cleaned.append({"line": it["line"], "label": str(it.get("label") or f"Satır {it['line']}")})
        cleaned.sort(key=lambda b: b["line"])
        self._bookmarks = cleaned

    def _save_bookmarks(self) -> None:
        """Geçerli belgenin yer imi listesini veritabanına kalıcı olarak kaydeder."""
        p_key = self._nav_path_key()
        if not p_key or getattr(self, "db", None) is None:
            return
        b_map = self._read_json_setting_dict(UDF_BOOKMARKS_SETTING_KEY)
        if self._bookmarks:
            b_map[p_key] = list(self._bookmarks)
        else:
            b_map.pop(p_key, None)
        self._write_json_setting_dict(UDF_BOOKMARKS_SETTING_KEY, b_map)

    def _apply_bookmark_tags(self) -> None:
        """Yer imi eklenmiş satırlara metin üzerinde vurgu etiketi uygular."""
        tb = getattr(self, "doc_text", None)
        if tb is None:
            return
        try:
            tb.tag_remove("udf_bookmark", "1.0", "end")
            bg = "#4a3f18" if getattr(self, "_theme_key", "white") == "dark" else "#fef08a"
            tb.tag_configure("udf_bookmark", background=bg)
            for bm in self._bookmarks:
                ln = int(bm["line"])
                tb.tag_add("udf_bookmark", f"{ln}.0", f"{ln}.end")
        except tk.TclError:
            pass

    def _current_cursor_line(self) -> int:
        """Metin bileşenindeki aktif imlecin bulunduğu 1-tabanlı satır numarasını döndürür."""
        tb = getattr(self, "doc_text", None)
        if tb is None:
            return 1
        try:
            return max(1, int(str(tb.index("insert")).split(".")[0]))
        except Exception:
            try:
                return max(1, int(str(tb.index("@0,0")).split(".")[0]))
            except Exception:
                return 1

    def toggle_bookmark_at_cursor(self, _event=None, line_no: Optional[int] = None) -> str:
        """Geçerli satıra (veya verilen satıra) yer imi ekler/kaldırır ve kalıcı olarak kaydeder."""
        ln = int(line_no) if (line_no is not None and line_no >= 1) else self._current_cursor_line()
        existing_idx = next((i for i, b in enumerate(self._bookmarks) if b["line"] == ln), -1)
        if existing_idx >= 0:
            self._bookmarks.pop(existing_idx)
            msg = f"🔖 Yer imi kaldırıldı (Satır {ln})."
        else:
            preview = ""
            try:
                preview = str(self.doc_text.get(f"{ln}.0", f"{ln}.end") or "").strip()[:32]
            except tk.TclError:
                pass
            label = f"Satır {ln}: {preview}" if preview else f"Satır {ln}"
            self._bookmarks.append({"line": ln, "label": label})
            self._bookmarks.sort(key=lambda b: b["line"])
            msg = f"🔖 Yer imi eklendi (Satır {ln})."
        self._apply_bookmark_tags()
        self._save_bookmarks()
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=msg)
        return "break"

    def _jump_to_bookmark_idx(self, idx: int) -> bool:
        """Belirtilen sıradaki yer iminin satırına imleci ve görünümü taşır."""
        if not self._bookmarks or not (0 <= idx < len(self._bookmarks)):
            return False
        self._bookmark_nav_idx = idx
        ln = self._bookmarks[idx]["line"]
        try:
            self.doc_text.mark_set("insert", f"{ln}.0")
            self.doc_text.see(f"{ln}.0")
        except tk.TclError:
            return False
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=f"🔖 Yer imi {idx + 1}/{len(self._bookmarks)} (Satır {ln})")
        return True

    def jump_next_bookmark(self, _event=None) -> str:
        """Sonraki yer imine atlar (F2)."""
        if self._bookmarks:
            self._jump_to_bookmark_idx((self._bookmark_nav_idx + 1) % len(self._bookmarks))
        elif getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text="ℹ️ Kayıtlı yer imi yok (eklemek için Ctrl+B).")
        return "break"

    def jump_prev_bookmark(self, _event=None) -> str:
        """Önceki yer imine atlar (Shift+F2)."""
        if self._bookmarks:
            self._jump_to_bookmark_idx((self._bookmark_nav_idx - 1) % len(self._bookmarks))
        elif getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text="ℹ️ Kayıtlı yer imi yok (eklemek için Ctrl+B).")
        return "break"

    # --- F6.3 Hızlı Atla Paleti (Ctrl+G) ---

    def execute_quick_jump(self, query: str) -> bool:
        """Hızlı Atla sorgusunu (S2, T1, Y1 veya başlık adı) yorumlayıp ilgili konuma atlar."""
        kind, num, txt = parse_quick_jump_query(query)
        tb = getattr(self, "doc_text", None)
        if tb is None:
            return False

        if kind == "page" and num is not None:
            mark = f"udf_page_{num}"
            try:
                if mark in tb.mark_names():
                    tb.see(mark)
                    tb.mark_set("insert", mark)
                    return True
            except tk.TclError:
                pass
            est_pages = max(1, int(getattr(self, "_estimated_pages", 1) or 1))
            frac = max(0.0, min(1.0, (num - 1) / float(max(1, est_pages))))
            try:
                tb.yview_moveto(frac)
                return True
            except tk.TclError:
                return False

        if kind == "table" and num is not None:
            toc_tbls = getattr(self, "_toc_table_indices", None) or {}
            toc_marks = getattr(self, "_toc_marks", None) or {}
            for iid, t_idx in toc_tbls.items():
                if t_idx == num and iid in toc_marks:
                    try:
                        tb.see(toc_marks[iid])
                        tb.mark_set("insert", toc_marks[iid])
                        return True
                    except tk.TclError:
                        return False
            return False

        if kind == "bookmark" and num is not None:
            return self._jump_to_bookmark_idx(num - 1)

        if txt:
            folded_q = fold_turkish_text(txt)
            toc_marks = getattr(self, "_toc_marks", None) or {}
            toc_tree = getattr(self, "toc_tree", None)
            if toc_tree is not None:
                for iid, mark_name in toc_marks.items():
                    try:
                        lbl = str(toc_tree.item(iid, "text") or "")
                        if folded_q in fold_turkish_text(lbl):
                            tb.see(mark_name)
                            tb.mark_set("insert", mark_name)
                            return True
                    except tk.TclError:
                        continue
        return False

    def open_quick_jump_palette(self, _event=None):
        """Başlık, sayfa (S#), tablo (T#) ve yer imi (Y#) hızlı atlama paletini açar (Ctrl+G)."""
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
        win.title("🧭 Hızlı Atla (Ctrl+G)")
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
            win, textvariable=q_var, placeholder_text="S2 (sayfa), T1 (tablo), Y1 (yer imi) veya başlık...",
            height=32,
        )
        entry.pack(fill="x", padx=12, pady=(12, 6))

        wrap = tk.Frame(win, bg="#161b22")
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        scroll = ttk.Scrollbar(wrap)
        scroll.pack(side="right", fill="y")
        tree = ttk.Treeview(wrap, show="tree", style="UdfToc.Treeview", yscrollcommand=scroll.set, selectmode="browse")
        scroll.config(command=tree.yview)
        tree.pack(side="left", fill="both", expand=True)

        items: List[Dict[str, str]] = []
        est_pages = max(1, int(getattr(self, "_estimated_pages", 1) or 1))
        for p_no in range(1, min(est_pages + 1, 100)):
            items.append({"label": f"📄 Sayfa {p_no} (S{p_no})", "query": f"S{p_no}"})
        for idx, bm in enumerate(self._bookmarks, start=1):
            items.append({"label": f"🔖 {bm['label']} (Y{idx})", "query": f"Y{idx}"})
        toc_tree = getattr(self, "toc_tree", None)
        toc_tbls = getattr(self, "_toc_table_indices", None) or {}
        if toc_tree is not None:
            for iid in (getattr(self, "_toc_marks", None) or {}):
                try:
                    lbl = str(toc_tree.item(iid, "text") or "").strip()
                except tk.TclError:
                    continue
                if iid in toc_tbls:
                    items.append({"label": f"{lbl} (T{toc_tbls[iid]})", "query": f"T{toc_tbls[iid]}"})
                else:
                    items.append({"label": lbl, "query": lbl.lstrip("› ")})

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
            target_q = raw_q if raw_q and parse_quick_jump_query(raw_q)[0] != "text" else (iid_map.get(sel[0], raw_q) if sel else raw_q)
            if target_q and self.execute_quick_jump(target_q):
                _close_palette()

        entry.bind("<KeyRelease>", _populate)
        entry.bind("<Return>", _go)
        tree.bind("<Double-1>", _go)
        _populate()
        focus_child_dialog(win, focus_widget=entry)
        return win

    # --- F6.4 Odak Modu (F10), Ctrl+Tekerlek ve Canlı İlerleme % ---

    def toggle_focus_mode(self, _event=None) -> str:
        """Araç çubuğu ve yan panelleri gizleyerek dikkat dağıtmayan Odak Modu'nu açar/kapatır (F10)."""
        self._focus_mode = not self._focus_mode
        if self._focus_mode:
            self._capture_and_save_sidebar_width()
            self._focus_prev_toc = bool(getattr(self, "_toc_visible", True))
            if getattr(self, "_toolbar", None) is not None:
                self._toolbar.pack_forget()
            if getattr(self, "meta_bar", None) is not None:
                self.meta_bar.pack_forget()
            if self._focus_prev_toc:
                try:
                    self.paned.forget(self.toc_frame)
                except tk.TclError:
                    pass
            if self._focus_banner is None:
                self._focus_banner = ctk.CTkButton(
                    self, text="🧘 Odak Modu — Çıkmak için F10 veya buraya tıklayın",
                    height=24, fg_color="#1f2937", hover_color="#374151",
                    font=ctk.CTkFont(size=11), command=self.toggle_focus_mode,
                )
            self._focus_banner.pack(fill="x", padx=12, pady=(6, 2), before=self.paned)
        else:
            if self._focus_banner is not None:
                self._focus_banner.pack_forget()
            if getattr(self, "_toolbar", None) is not None:
                self._toolbar.pack(fill="x", padx=12, pady=(10, 6), before=self.paned)
            if getattr(self, "meta_bar", None) is not None:
                self.meta_bar.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
            if self._focus_prev_toc:
                try:
                    self.paned.add(
                        self.toc_frame,
                        before=self.stage_frame,
                        minsize=MIN_UDF_SIDEBAR_WIDTH,
                        width=self._sidebar_width,
                    )
                    safe_after(self, 20, self._apply_saved_sidebar_width)
                except tk.TclError:
                    pass
        return "break"

    def _on_ctrl_mousewheel(self, event) -> str:
        """Ctrl + Fare Tekerleği ile yakınlaştırma/uzaklaştırma yapar."""
        delta = getattr(event, "delta", 0)
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        return "break"

    def _build_progress_indicator(self, status_bar) -> None:
        """Alt durum çubuğuna canlı okuma ilerleme yüzdesi etiketini ekler."""
        self.progress_lbl = ctk.CTkLabel(
            status_bar, text="📖 %0", width=62, font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#93c5fd", anchor="e",
        )
        self.progress_lbl.pack(side="right", padx=(6, 8))

    def _on_doc_yscroll(self, first, last) -> None:
        """Dikey kaydırma çubuğunu ve canlı okuma yüzdesini günceller."""
        scroll = getattr(self, "_doc_scroll_y", None)
        if scroll is not None:
            scroll.set(first, last)
        self._reading_pct = compute_reading_progress_percent(first, last)
        if self.progress_lbl is not None:
            self.progress_lbl.configure(text=f"📖 %{self._reading_pct}")

    # --- F6.5 Dış Değişiklik Algılama ---

    def _build_external_change_banner(self) -> None:
        """Diskte güncellenen belgeyi bildiren yenileme uyarı şeridini oluşturur."""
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
            banner, text="✕", width=26, height=22, fg_color="#78350f",
            command=self._hide_external_change_banner,
        ).pack(side="right", padx=(2, 8), pady=6)
        ctk.CTkButton(
            banner, text="🔄 Yenile", width=78, height=22, fg_color="#b45309", hover_color="#d97706",
            command=self.reload_document_from_disk,
        ).pack(side="right", padx=4, pady=6)
        self._ext_change_banner = banner

    def _hide_external_change_banner(self) -> None:
        """Dış değişiklik uyarı şeridini gizler."""
        if self._ext_change_banner is not None and self._ext_banner_visible:
            self._ext_change_banner.pack_forget()
        self._ext_banner_visible = False

    def _reset_external_change_state(self) -> None:
        """Disk imzasını güncelleyip dış değişiklik uyarı durumunu sıfırlar."""
        self._disk_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        self._last_notified_disk_sig = self._disk_sig
        self._hide_external_change_banner()

    def check_external_file_change(self, _event=None) -> bool:
        """Açık .udf dosyasının diskte değişip değişmediğini (mtime_ns, boyut) kontrol eder."""
        cur_sig = get_file_disk_signature(getattr(self, "file_path", ""))
        if cur_sig is None or self._disk_sig is None or cur_sig == self._disk_sig:
            return False
        self._last_notified_disk_sig = cur_sig
        if self._ext_change_banner is not None and not self._ext_banner_visible:
            self._ext_change_banner.pack(fill="x", padx=12, pady=(0, 6), before=self.paned)
            self._ext_banner_visible = True
        return True

    def _schedule_external_change_poll(self) -> None:
        """Belgenin diskte değişip değişmediğini periyodik olarak denetleyen zamanlayıcıyı başlatır."""
        def _tick():
            self._ext_poll_after_id = None
            try:
                if not self.winfo_exists():
                    return
            except tk.TclError:
                return
            self.check_external_file_change()
            self._ext_poll_after_id = safe_after(self, _EXT_POLL_INTERVAL_MS, _tick)

        self._ext_poll_after_id = safe_after(self, _EXT_POLL_INTERVAL_MS, _tick)
