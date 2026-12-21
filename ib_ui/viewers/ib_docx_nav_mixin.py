from __future__ import annotations

import json
import os
import re
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Tuple

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

try:
    from ib_ui.explorer.ib_icons import apply_treeview_heading_style
    from ib_ui.explorer.ib_window_utils import WidgetTooltip
except Exception:
    apply_treeview_heading_style = None
    WidgetTooltip = None

try:
    from ib_ui.viewers.ib_docx_search_mixin import normalize_turkish_search_text
except Exception:
    normalize_turkish_search_text = None

try:
    from ib_ui.viewers.ib_docx_pagination import resolve_current_and_total_pages
except Exception:
    resolve_current_and_total_pages = None

try:
    from ib_ui.viewers.ib_docx_bookmark_helpers import (
        clear_table_row_bookmark_highlight,
        reapply_table_row_bookmarks,
        resolve_active_table_row_context,
        resolve_display_line_span,
        scroll_to_table_row_bookmark,
    )
except Exception:
    clear_table_row_bookmark_highlight = None
    reapply_table_row_bookmarks = None
    resolve_active_table_row_context = None
    resolve_display_line_span = None
    scroll_to_table_row_bookmark = None


_PAGE_QUERY_RE = re.compile(r"^(?:(?:s|sayfa)\s*#?\s*(\d+)|(\d+))$", re.IGNORECASE)
_TABLE_QUERY_RE = re.compile(r"^(?:t|tablo)\s*#?\s*(\d+)$", re.IGNORECASE)
_BOOKMARK_QUERY_RE = re.compile(r"^(?:y|yer\s*imi|bm)\s*#?\s*(\d+)$", re.IGNORECASE)


def parse_quick_jump_query(query: str) -> Tuple[str, Optional[int], str]:
    """Hızlı Atla sorgusunu sayfa (S12), tablo (T3), yer imi (Y1) veya metin araması olarak çözümler."""
    cleaned = str(query or "").strip()
    if not cleaned:
        return "text", None, ""
    m_page = _PAGE_QUERY_RE.match(cleaned)
    if m_page:
        num_str = m_page.group(1) or m_page.group(2)
        return "page", max(1, int(num_str)), ""
    m_tbl = _TABLE_QUERY_RE.match(cleaned)
    if m_tbl:
        return "table", max(1, int(m_tbl.group(1))), ""
    m_bm = _BOOKMARK_QUERY_RE.match(cleaned)
    if m_bm:
        return "bookmark", max(1, int(m_bm.group(1))), ""
    return "text", None, cleaned


def _fold_jump_text(text: str) -> str:
    """Başlık/öğe filtreleme için Türkçe duyarlı küçük harf normalizasyonu uygular."""
    if normalize_turkish_search_text is not None:
        return normalize_turkish_search_text(text)
    return str(text or "").casefold()


class DocxNavMixin:
    """Word okuyucu için son konum hatırlama, geçici yer imleri (Ctrl+B, F2) ve Hızlı Atla paleti (Ctrl+G) sağlar."""

    LAST_POS_SETTING_KEY = "docx_last_positions_json"
    MAX_SAVED_POSITIONS = 100

    def _init_docx_nav_state(self) -> None:
        """Yer imleri, Hızlı Atla penceresi ve gezinme düğmesi durumlarını başlatır."""
        self._bookmarks: List[Dict[str, Any]] = []
        self._bookmark_seq = 0
        self._bookmark_nav_idx = -1
        self._quick_jump_win = None
        self._quick_jump_entry = None
        self._quick_jump_tree = None
        self._quick_jump_var = None
        self._quick_jump_items: List[Dict[str, Any]] = []
        self._bookmark_btn = None
        self._quick_jump_btn = None
        self._page_nav_frame = None
        self._page_prev_btn = None
        self._page_info_lbl = None
        self._page_next_btn = None
        self._current_page_num = 1
        self._total_page_count = 1
        self._page_jump_lock_until: float = 0.0
        self._last_clicked_line: Optional[int] = None
        self._last_clicked_index: Optional[str] = None
        self._active_bookmark_id: Optional[int] = None

    def _normalize_pos_path(self) -> str:
        """Veritabanı konum haritasında anahtar olarak kullanılacak normalize dosya yolunu döndürür."""
        raw = str(getattr(self, "file_path", "") or "").strip()
        if not raw:
            return ""
        return os.path.normcase(os.path.normpath(raw))

    def _read_positions_map(self) -> Dict[str, Dict[str, float]]:
        """Veritabanından kayıtlı dosya-konum sözlüğünü güvenli biçimde okur."""
        db = getattr(self, "db", None)
        if db is None:
            return {}
        try:
            raw = db.get_setting(self.LAST_POS_SETTING_KEY, "{}")
            data = json.loads(raw) if isinstance(raw, str) else (raw if isinstance(raw, dict) else {})
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _load_saved_reading_position(self) -> Optional[dict]:
        """Geçerli dosya için kayıtlı son kaydırma çapasını döndürür; yoksa None döner."""
        path_key = self._normalize_pos_path()
        if not path_key:
            return None
        pos_map = self._read_positions_map()
        entry = pos_map.get(path_key)
        if not isinstance(entry, dict):
            return None
        try:
            y_frac = max(0.0, min(1.0, float(entry.get("y_frac") or 0.0)))
            line_ratio = max(0.0, min(1.0, float(entry.get("line_ratio") or 0.0)))
        except (TypeError, ValueError):
            return None
        if y_frac <= 0.0 and line_ratio <= 0.0:
            return None
        return {"y_frac": y_frac, "line_ratio": line_ratio}

    def save_reading_position(self) -> None:
        """Geçerli dosyanın son okuma kaydırma konumunu self.db içine kalıcı olarak kaydeder."""
        db = getattr(self, "db", None)
        path_key = self._normalize_pos_path()
        if db is None or not path_key or not hasattr(self, "_capture_scroll_anchor"):
            return
        try:
            anchor = self._capture_scroll_anchor()
            y_frac = max(0.0, min(1.0, float(anchor.get("y_frac") or 0.0)))
            line_ratio = max(0.0, min(1.0, float(anchor.get("line_ratio") or 0.0)))
        except Exception:
            return
        pos_map = self._read_positions_map()
        pos_map[path_key] = {"y_frac": round(y_frac, 6), "line_ratio": round(line_ratio, 6), "ts": time.time()}
        if len(pos_map) > self.MAX_SAVED_POSITIONS:
            sorted_items = sorted(
                pos_map.items(),
                key=lambda kv: float((kv[1] or {}).get("ts") or 0.0) if isinstance(kv[1], dict) else 0.0,
                reverse=True,
            )[: self.MAX_SAVED_POSITIONS]
            pos_map = dict(sorted_items)
        try:
            db.set_setting(self.LAST_POS_SETTING_KEY, json.dumps(pos_map, ensure_ascii=False))
        except Exception:
            pass

    def _build_docx_nav_controls(self, container) -> None:
        """Arama şeridinin sağ tarafına Hızlı Atla (Ctrl+G) ve Yer İmi (Ctrl+B) düğmelerini ekler."""
        if ctk is None or container is None:
            return
        self._quick_jump_btn = ctk.CTkButton(
            container,
            text="🧭 Git",
            width=66,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            font=ctk.CTkFont(size=11),
            command=self.open_quick_jump_palette,
        )
        self._quick_jump_btn.pack(side="right", padx=(2, 4), pady=6)

        self._bookmark_btn = ctk.CTkButton(
            container,
            text="🔖 Yer İmi",
            width=82,
            height=28,
            fg_color="#37474f",
            hover_color="#455a64",
            font=ctk.CTkFont(size=11),
            command=self.toggle_bookmark_at_current_line,
        )
        self._bookmark_btn.pack(side="right", padx=(4, 2), pady=6)

        self._page_nav_frame = ctk.CTkFrame(container, fg_color="transparent")
        self._page_nav_frame.pack(side="right", padx=(4, 4), pady=4)
        self._page_prev_btn = ctk.CTkButton(
            self._page_nav_frame,
            text="<",
            width=26,
            height=26,
            fg_color="#37474f",
            hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.jump_to_prev_page,
        )
        self._page_prev_btn.pack(side="left", padx=(0, 2))
        self._page_info_lbl = ctk.CTkLabel(
            self._page_nav_frame,
            text="1 / 1",
            width=56,
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#e2e8f0",
            anchor="center",
        )
        self._page_info_lbl.pack(side="left", padx=2)
        self._page_next_btn = ctk.CTkButton(
            self._page_nav_frame,
            text=">",
            width=26,
            height=26,
            fg_color="#37474f",
            hover_color="#455a64",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.jump_to_next_page,
        )
        self._page_next_btn.pack(side="left", padx=(2, 0))

        if WidgetTooltip is not None:
            WidgetTooltip(self._page_prev_btn, "Önceki Sayfa", "Belgede bir önceki sayfaya gider.")
            WidgetTooltip(self._page_next_btn, "Sonraki Sayfa", "Belgede bir sonraki sayfaya gider.")
            WidgetTooltip(
                self._quick_jump_btn,
                "Hızlı Atla Paleti",
                "Başlık adı, sayfa (S12), tablo (T3) veya yer imine (Y1) anında atlar.",
                shortcut="Ctrl + G",
            )
            WidgetTooltip(
                self._bookmark_btn,
                "Yer İmi Ekle / Kaldır",
                "Geçerli satıra geçici yer imi koyar veya kaldırır (F2 / Shift+F2 ile gezinin).",
                shortcut="Ctrl + B",
            )

    def _update_bookmark_button_ui(self) -> None:
        """Yer imi düğmesi etiketini ve vurgu rengini mevcut yer imi sayısına göre günceller."""
        btn = getattr(self, "_bookmark_btn", None)
        if btn is None:
            return
        cnt = len(self._bookmarks)
        try:
            btn.configure(
                text=f"🔖 ({cnt})" if cnt > 0 else "🔖 Yer İmi",
                fg_color="#1f538d" if cnt > 0 else "#37474f",
            )
        except Exception:
            pass

    def _configure_bookmark_tag(self) -> None:
        """Aktif okuma temasına uygun yer imi satır vurgulama rengini doc_text üzerinde görünür katmanda ayarlar."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return
        theme = str(getattr(self, "_reading_theme", "white") or "white").lower()
        bg_map = {"white": "#fde68a", "sepia": "#e6c88a", "dark": "#1e40af"}
        active_map = {"white": "#fbbf24", "sepia": "#d4a359", "dark": "#2563eb"}
        try:
            doc_text.tag_configure("docx_bookmark_line", background=bg_map.get(theme, "#fde68a"))
            doc_text.tag_configure("docx_bookmark_active", background=active_map.get(theme, "#fbbf24"))
            doc_text.tag_raise("docx_bookmark_line")
            doc_text.tag_raise("docx_bookmark_active")
        except tk.TclError:
            pass
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and hasattr(renderer, "_raise_search_tags"):
            renderer._raise_search_tags()
        try:
            doc_text.tag_raise("sel")
        except tk.TclError:
            pass

    def _on_doc_click_position(self, event=None) -> None:
        """Belgede sol tıklandığında imleci ve son tıklanan satır bilgisini yer imi için günceller."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None or event is None:
            return
        self._table_drag_anchor = None
        try:
            click_idx = str(doc_text.index(f"@{event.x},{event.y}"))
            self._last_clicked_index = click_idx
            self._last_clicked_line = max(1, int(click_idx.split(".")[0]))
            doc_text.mark_set("insert", click_idx)
        except Exception:
            pass

    def _resolve_current_bookmark_index(self) -> str:
        """Seçim, görünür imleç, son tıklanan konum veya en üst satırdan tam Tk indeksini döndürür."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return "1.0"
        try:
            if doc_text.tag_ranges("sel"):
                return str(doc_text.index("sel.first"))
        except Exception:
            pass
        try:
            top_idx = str(doc_text.index("@0,0"))
            top_ln = max(1, int(top_idx.split(".")[0]))
        except Exception:
            top_idx, top_ln = "1.0", 1
        try:
            ins_idx = str(doc_text.index("insert"))
            ins_ln = max(1, int(ins_idx.split(".")[0]))
            if doc_text.dlineinfo(ins_idx) is not None and (ins_ln > 1 or top_ln == 1):
                return ins_idx
        except Exception:
            pass
        last_idx = getattr(self, "_last_clicked_index", None)
        if isinstance(last_idx, str) and last_idx:
            try:
                if doc_text.dlineinfo(last_idx) is not None:
                    return str(doc_text.index(last_idx))
            except Exception:
                pass
        last_clicked = getattr(self, "_last_clicked_line", None)
        if isinstance(last_clicked, int) and last_clicked >= 1:
            try:
                if doc_text.dlineinfo(f"{last_clicked}.0") is not None:
                    return f"{last_clicked}.0"
            except Exception:
                pass
        return top_idx

    def _resolve_current_bookmark_line(self) -> int:
        """Seçim, son tıklanan satır, görünür imleç veya en üst satırdan yer imi satırını belirler."""
        idx = self._resolve_current_bookmark_index()
        try:
            return max(1, int(str(idx).split(".")[0]))
        except Exception:
            return 1

    def _reapply_table_bookmarks_visual(self) -> None:
        """Tablo satırı yer imlerinin hücre vurgularını aktif yer imi durumuna göre yeniler."""
        if reapply_table_row_bookmarks is not None:
            reapply_table_row_bookmarks(
                self,
                getattr(self, "_bookmarks", ()),
                active_id=getattr(self, "_active_bookmark_id", None),
            )

    def _line_preview_label(self, line_no: int, start_idx: Optional[str] = None, end_idx: Optional[str] = None) -> str:
        """Belirtilen satır veya görsel satır aralığındaki metinden kısa yer imi etiketi üretir."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return f"Satır {line_no}"
        s_i = start_idx or f"{line_no}.0"
        e_i = end_idx or f"{line_no}.end"
        try:
            txt = str(doc_text.get(s_i, e_i) or "").strip()
        except tk.TclError:
            txt = ""
        return (txt[:46] + "…") if len(txt) > 46 else (txt or f"Satır {line_no}")

    def toggle_bookmark_at_current_line(self, _event=None) -> str:
        """Geçerli görsel satırda veya aktif tablo satırında yer imi ekler ya da kaldırır."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return "break"

        tbl_ctx = resolve_active_table_row_context(self) if resolve_active_table_row_context is not None else None
        if tbl_ctx is not None:
            t_idx = int(tbl_ctx["table_index"])
            r_idx = int(tbl_ctx["row_index"])
            existing_idx = next(
                (i for i, b in enumerate(self._bookmarks) if b.get("kind") == "table_row" and b.get("table_index") == t_idx and b.get("row_index") == r_idx),
                None,
            )
            if existing_idx is not None:
                removed = self._bookmarks.pop(existing_idx)
                if clear_table_row_bookmark_highlight is not None:
                    clear_table_row_bookmark_highlight(self, t_idx, r_idx)
                if self._active_bookmark_id == removed.get("id"):
                    self._active_bookmark_id = None
                self._bookmark_nav_idx = min(self._bookmark_nav_idx, len(self._bookmarks) - 1)
                self._reapply_table_bookmarks_visual()
                msg = f"🔖 Tablo yer imi kaldırıldı (Tablo {t_idx} • Satır {r_idx + 1})"
            else:
                self._bookmark_seq += 1
                win_line = 1
                try:
                    win_line = max(1, int(str(doc_text.index(tbl_ctx["entry"]["frame"])).split(".")[0]))
                except Exception:
                    pass
                lbl = f"Tablo {t_idx} • Satır {r_idx + 1}: {tbl_ctx['label']}"
                entry = {
                    "id": self._bookmark_seq,
                    "kind": "table_row",
                    "table_index": t_idx,
                    "row_index": r_idx,
                    "line": win_line,
                    "mark": f"docx_bm_{self._bookmark_seq}",
                    "label": lbl,
                }
                self._bookmarks.append(entry)
                self._bookmarks.sort(key=lambda item: (item["line"], item.get("col", 0), item.get("row_index", -1)))
                self._bookmark_nav_idx = next((i for i, b in enumerate(self._bookmarks) if b["id"] == entry["id"]), 0)
                self._active_bookmark_id = entry["id"]
                try:
                    doc_text.tag_remove("docx_bookmark_active", "1.0", "end")
                except tk.TclError:
                    pass
                self._reapply_table_bookmarks_visual()
                msg = f"🔖 Tablo yer imi eklendi ({lbl})"
            self._update_bookmark_button_ui()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=msg)
            return "break"

        anchor_idx = self._resolve_current_bookmark_index()
        if resolve_display_line_span is not None:
            start_idx, end_idx, ln, col = resolve_display_line_span(doc_text, anchor_idx)
        else:
            ln = self._resolve_current_bookmark_line()
            col = 0
            start_idx, end_idx = f"{ln}.0", f"{ln}.end+1c"

        existing_idx = next(
            (i for i, b in enumerate(self._bookmarks) if b.get("kind", "text") == "text" and b.get("start") == start_idx and b.get("end") == end_idx),
            None,
        )
        if existing_idx is None:
            existing_idx = next(
                (i for i, b in enumerate(self._bookmarks) if b.get("kind", "text") == "text" and b["line"] == ln and "start" not in b),
                None,
            )
        if existing_idx is not None:
            removed = self._bookmarks.pop(existing_idx)
            r_start = removed.get("start") or f"{ln}.0"
            r_end = removed.get("end") or f"{ln}.end+1c"
            try:
                doc_text.tag_remove("docx_bookmark_line", r_start, r_end)
                doc_text.tag_remove("docx_bookmark_active", r_start, r_end)
                doc_text.mark_unset(removed["mark"])
            except tk.TclError:
                pass
            if self._active_bookmark_id == removed.get("id"):
                self._active_bookmark_id = None
            self._bookmark_nav_idx = min(self._bookmark_nav_idx, len(self._bookmarks) - 1)
            msg = f"🔖 Yer imi kaldırıldı (Satır {ln})"
        else:
            self._configure_bookmark_tag()
            self._bookmark_seq += 1
            mark_name = f"docx_bm_{self._bookmark_seq}"
            try:
                doc_text.tag_remove("docx_bookmark_active", "1.0", "end")
                doc_text.mark_set(mark_name, anchor_idx)
                doc_text.mark_gravity(mark_name, "left")
                doc_text.tag_add("docx_bookmark_line", start_idx, end_idx)
                doc_text.tag_add("docx_bookmark_active", start_idx, end_idx)
            except tk.TclError:
                pass
            lbl = self._line_preview_label(ln, start_idx=start_idx, end_idx=end_idx)
            entry = {
                "id": self._bookmark_seq,
                "kind": "text",
                "line": ln,
                "col": col,
                "start": start_idx,
                "end": end_idx,
                "mark": mark_name,
                "label": lbl,
            }
            self._bookmarks.append(entry)
            self._bookmarks.sort(key=lambda item: (item["line"], item.get("col", 0), item.get("row_index", -1)))
            self._bookmark_nav_idx = next((i for i, b in enumerate(self._bookmarks) if b["mark"] == mark_name), 0)
            self._active_bookmark_id = entry["id"]
            self._reapply_table_bookmarks_visual()
            msg = f"🔖 Yer imi eklendi (Satır {ln}): {lbl}"

        self._update_bookmark_button_ui()
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=msg)
        return "break"

    def _reapply_bookmarks_after_render(self) -> None:
        """Yakınlaştırma, tema veya yenileme sonrası yer imlerini ve vurgularını belgede yeniden işaretler."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return
        if not self._bookmarks:
            self._update_bookmark_button_ui()
            return
        self._configure_bookmark_tag()
        try:
            total_lines = max(1, int(str(doc_text.index("end-1c")).split(".")[0]))
        except Exception:
            total_lines = 1
        for entry in self._bookmarks:
            if entry.get("kind") == "table_row":
                continue
            ln = max(1, min(total_lines, int(entry["line"])))
            col = max(0, int(entry.get("col", 0) or 0))
            entry["line"] = ln
            anchor = f"{ln}.{col}"
            try:
                if resolve_display_line_span is not None:
                    s_idx, e_idx, ln, col = resolve_display_line_span(doc_text, anchor)
                else:
                    s_idx, e_idx = f"{ln}.0", f"{ln}.end+1c"
                entry["start"], entry["end"] = s_idx, e_idx
                doc_text.mark_set(entry["mark"], anchor)
                doc_text.mark_gravity(entry["mark"], "left")
                doc_text.tag_add("docx_bookmark_line", s_idx, e_idx)
            except tk.TclError:
                pass
        self._reapply_table_bookmarks_visual()
        self._update_bookmark_button_ui()

    def _jump_to_bookmark_index(self, idx: int) -> bool:
        """Listeden belirtilen sıradaki yer imine belgede atlar."""
        if not self._bookmarks or not (0 <= idx < len(self._bookmarks)):
            return False
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return False
        self._bookmark_nav_idx = idx
        entry = self._bookmarks[idx]
        self._active_bookmark_id = entry.get("id")
        if entry.get("kind") == "table_row":
            try:
                doc_text.tag_remove("docx_bookmark_active", "1.0", "end")
            except tk.TclError:
                pass
            self._reapply_table_bookmarks_visual()
            if scroll_to_table_row_bookmark is not None:
                scroll_to_table_row_bookmark(self, doc_text, int(entry.get("table_index") or 0), int(entry.get("row_index") or 0))
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"🔖 Yer imi {idx + 1}/{len(self._bookmarks)}: {entry['label']}")
            return True

        ln = int(entry["line"])
        col = int(entry.get("col", 0) or 0)
        try:
            anchor = str(doc_text.index(entry["mark"])) if entry["mark"] in doc_text.mark_names() else f"{ln}.{col}"
            if resolve_display_line_span is not None:
                s_idx, e_idx, ln, _c = resolve_display_line_span(doc_text, anchor)
            else:
                s_idx, e_idx = f"{ln}.0", f"{ln}.end+1c"
            entry["start"], entry["end"] = s_idx, e_idx
            doc_text.tag_remove("docx_bookmark_active", "1.0", "end")
            doc_text.tag_add("docx_bookmark_active", s_idx, e_idx)
            self._reapply_table_bookmarks_visual()
            self._last_clicked_line = ln
            self._last_clicked_index = anchor
            doc_text.see(s_idx)
            doc_text.mark_set("insert", anchor)
        except tk.TclError:
            return False
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"🔖 Yer imi {idx + 1}/{len(self._bookmarks)} (Satır {ln}): {entry['label']}"
            )
        return True

    def jump_to_next_bookmark(self, _event=None) -> str:
        """Bir sonraki geçici yer imine (F2) atlar."""
        if not self._bookmarks:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="🔖 Belgede yer imi yok (eklemek için Ctrl+B)")
            return "break"
        nxt = (self._bookmark_nav_idx + 1) % len(self._bookmarks)
        self._jump_to_bookmark_index(nxt)
        return "break"

    def jump_to_prev_bookmark(self, _event=None) -> str:
        """Bir önceki geçici yer imine (Shift+F2) döner."""
        if not self._bookmarks:
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="🔖 Belgede yer imi yok (eklemek için Ctrl+B)")
            return "break"
        prv = (self._bookmark_nav_idx - 1) % len(self._bookmarks)
        self._jump_to_bookmark_index(prv)
        return "break"

    def _refresh_page_indicator(self, explicit_page: Optional[int] = None) -> Tuple[int, int]:
        """Araç çubuğundaki '< cur / total >' sayfa göstergesini ve düğme durumlarını günceller."""
        if resolve_current_and_total_pages is not None:
            cur, total = resolve_current_and_total_pages(
                getattr(self, "doc_text", None),
                getattr(self, "_rich_renderer", None),
                getattr(self, "_doc", None),
            )
        else:
            cur, total = 1, 1
        if explicit_page is not None:
            cur = max(1, min(total, int(explicit_page)))
            self._page_jump_lock_until = time.monotonic() + 0.35
        elif time.monotonic() < float(getattr(self, "_page_jump_lock_until", 0.0) or 0.0):
            cur = max(1, min(total, int(getattr(self, "_current_page_num", 1) or 1)))
        self._current_page_num = cur
        self._total_page_count = total
        lbl = getattr(self, "_page_info_lbl", None)
        if lbl is not None:
            try:
                lbl.configure(text=f"{cur} / {total}")
            except Exception:
                pass
        prev_btn = getattr(self, "_page_prev_btn", None)
        if prev_btn is not None:
            try:
                prev_btn.configure(state="normal" if cur > 1 else "disabled")
            except Exception:
                pass
        next_btn = getattr(self, "_page_next_btn", None)
        if next_btn is not None:
            try:
                next_btn.configure(state="normal" if cur < total else "disabled")
            except Exception:
                pass
        return cur, total

    def jump_to_prev_page(self, _event=None) -> bool:
        """Belgede bir önceki sayfaya geçer."""
        if resolve_current_and_total_pages is not None:
            _, total = resolve_current_and_total_pages(
                getattr(self, "doc_text", None),
                getattr(self, "_rich_renderer", None),
                getattr(self, "_doc", None),
            )
        else:
            total = int(getattr(self, "_total_page_count", 1) or 1)
        cur = max(1, min(total, int(getattr(self, "_current_page_num", 1) or 1)))
        if cur <= 1:
            self._refresh_page_indicator(explicit_page=1)
            return False
        return self.jump_to_page_number(cur - 1)

    def jump_to_next_page(self, _event=None) -> bool:
        """Belgede bir sonraki sayfaya geçer."""
        if resolve_current_and_total_pages is not None:
            _, total = resolve_current_and_total_pages(
                getattr(self, "doc_text", None),
                getattr(self, "_rich_renderer", None),
                getattr(self, "_doc", None),
            )
        else:
            total = int(getattr(self, "_total_page_count", 1) or 1)
        cur = max(1, min(total, int(getattr(self, "_current_page_num", 1) or 1)))
        if cur >= total:
            self._refresh_page_indicator(explicit_page=total)
            return False
        return self.jump_to_page_number(cur + 1)

    def jump_to_page_number(self, page_num: int) -> bool:
        """Belirtilen sayfa numarasına sayfa işaretinden veya oransal konumdan atlar."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return False
        target = max(1, int(page_num))
        renderer = getattr(self, "_rich_renderer", None)
        page_marks = getattr(renderer, "page_marks", {}) if renderer is not None else {}
        if target in page_marks:
            try:
                doc_text.yview(page_marks[target])
                self._refresh_page_indicator(explicit_page=target)
                if getattr(self, "status_lbl", None) is not None:
                    self.status_lbl.configure(text=f"📄 Sayfa {target} konumuna geçildi")
                return True
            except tk.TclError:
                pass
        meta_pages = int(getattr(getattr(getattr(self, "_doc", None), "metadata", None), "pages", 0) or 0)
        total_pages = max(len(page_marks), meta_pages, 1)
        eff = min(target, total_pages)
        frac = 0.0 if total_pages <= 1 else max(0.0, min(0.98, (eff - 1) / total_pages))
        try:
            doc_text.yview_moveto(frac)
            self._refresh_page_indicator(explicit_page=eff)
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"📄 Sayfa {eff}/{total_pages} konumuna atlandı")
            return True
        except Exception:
            return False

    def jump_to_table_number(self, table_num: int) -> bool:
        """Belirtilen sıra numaralı tabloya (T1, T2, ...) belgede doğrudan atlar."""
        doc_text = getattr(self, "doc_text", None)
        renderer = getattr(self, "_rich_renderer", None)
        if doc_text is None or renderer is None:
            return False
        prefix = f"toc_tbl_{max(1, int(table_num))}_"
        for label, _lvl, mark_name in (getattr(renderer, "_toc_entries", None) or []):
            if str(mark_name).startswith(prefix):
                try:
                    doc_text.see(mark_name)
                    if getattr(self, "status_lbl", None) is not None:
                        self.status_lbl.configure(text=f"▦ {label} konumuna atlandı")
                    return True
                except tk.TclError:
                    return False
        return False

    def _collect_quick_jump_items(self) -> List[Dict[str, Any]]:
        """Hızlı Atla paletinde listelenecek sayfa, yer imi, başlık ve tablo hedeflerini toplar."""
        items: List[Dict[str, Any]] = []
        renderer = getattr(self, "_rich_renderer", None)
        page_marks = getattr(renderer, "page_marks", {}) if renderer is not None else {}
        for p_no in sorted(page_marks):
            items.append({
                "kind": "page",
                "target": p_no,
                "type_label": "Sayfa",
                "label": f"📄 Sayfa {p_no}",
            })
        for idx, bm in enumerate(self._bookmarks):
            items.append({
                "kind": "bookmark",
                "target": idx,
                "bm_no": idx + 1,
                "type_label": f"Yer İmi #{idx + 1}",
                "label": f"🔖 {bm['label']}" if bm.get("kind") == "table_row" else f"🔖 Satır {bm['line']}: {bm['label']}",
            })
        for label, _lvl, mark_name in (getattr(renderer, "_toc_entries", None) or []):
            m_str = str(mark_name or "")
            if m_str.startswith("toc_tbl_"):
                parts = m_str.split("_")
                t_no = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 0
                items.append({
                    "kind": "table",
                    "target": t_no,
                    "mark": m_str,
                    "type_label": f"Tablo #{t_no}" if t_no else "Tablo",
                    "label": str(label or "").strip(),
                })
            else:
                items.append({
                    "kind": "heading",
                    "target": m_str,
                    "type_label": "Başlık / Bölüm",
                    "label": str(label or "").strip(),
                })
        return items

    def _filter_quick_jump_items(self, query: str) -> List[Dict[str, Any]]:
        """Hızlı Atla sorgusuna (S12, T3, Y1 veya metin) göre hedef öğeleri süzer."""
        all_items = self._collect_quick_jump_items()
        q_kind, q_num, q_text = parse_quick_jump_query(query)
        if q_kind == "page" and q_num is not None:
            matched = [it for it in all_items if it["kind"] == "page" and it["target"] == q_num]
            if matched:
                return matched
            return [{"kind": "page", "target": q_num, "type_label": "Sayfa", "label": f"📄 Sayfa {q_num} konumuna git"}]
        if q_kind == "table" and q_num is not None:
            return [it for it in all_items if it["kind"] == "table" and it["target"] == q_num]
        if q_kind == "bookmark" and q_num is not None:
            return [it for it in all_items if it["kind"] == "bookmark" and it.get("bm_no") == q_num]
        if not q_text:
            return all_items
        needle = _fold_jump_text(q_text)
        return [
            it for it in all_items
            if needle in _fold_jump_text(it["label"]) or needle in _fold_jump_text(it["type_label"])
        ]

    def _execute_quick_jump_item(self, item: Dict[str, Any]) -> bool:
        """Seçilen Hızlı Atla hedef öğesine belgeyi konumlandırır."""
        if not isinstance(item, dict):
            return False
        kind = item.get("kind")
        target = item.get("target")
        if kind == "page" and target is not None:
            return self.jump_to_page_number(int(target))
        if kind == "bookmark" and target is not None:
            return self._jump_to_bookmark_index(int(target))
        if kind == "table":
            return self.jump_to_table_number(int(target))
        if kind == "heading" and target:
            doc_text = getattr(self, "doc_text", None)
            if doc_text is None:
                return False
            try:
                doc_text.see(str(target))
                if getattr(self, "status_lbl", None) is not None:
                    self.status_lbl.configure(text=f"📑 {item.get('label', 'Bölüm')} konumuna atlandı")
                return True
            except tk.TclError:
                return False
        return False

    def _refresh_quick_jump_tree(self) -> None:
        """Hızlı Atla paleti sonuç ağacını mevcut arama sorgusuna göre doldurur."""
        tree = getattr(self, "_quick_jump_tree", None)
        var = getattr(self, "_quick_jump_var", None)
        if tree is None or var is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        self._quick_jump_items = self._filter_quick_jump_items(var.get())
        for idx, it in enumerate(self._quick_jump_items):
            tree.insert("", "end", iid=f"qj_{idx}", values=(it["type_label"], it["label"]))
        if self._quick_jump_items:
            tree.selection_set("qj_0")
            tree.focus("qj_0")

    def open_quick_jump_palette(self, _event=None) -> str:
        """Tekil Hızlı Atla paleti penceresini (Ctrl+G) açar veya öne getirir."""
        if ctk is None:
            return "break"
        win = getattr(self, "_quick_jump_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.deiconify()
                    win.lift()
                    self._refresh_quick_jump_tree()
                    if self._quick_jump_entry is not None:
                        self._quick_jump_entry.focus_set()
                    return "break"
            except tk.TclError:
                pass

        win = ctk.CTkToplevel(self)
        self._quick_jump_win = win
        win.title("🧭 Hızlı Atla (Ctrl+G)")
        win.geometry("540x360")
        win.transient(self)
        win.resizable(True, True)

        ctk.CTkLabel(
            win,
            text="Başlık adı yazın veya S2 (Sayfa), T1 (Tablo), Y1 (Yer İmi) ile doğrudan atlayın:",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(10, 4))

        self._quick_jump_var = tk.StringVar()
        self._quick_jump_entry = ctk.CTkEntry(
            win, textvariable=self._quick_jump_var, placeholder_text="Örn: S2, T1, Y1 veya başlık adı...", height=32
        )
        self._quick_jump_entry.pack(fill="x", padx=12, pady=(0, 8))

        wrap = tk.Frame(win, bg="#1b2029")
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        yscroll = ttk.Scrollbar(wrap)
        yscroll.pack(side="right", fill="y")
        style = ttk.Style()
        style.configure("DocxJump.Treeview", font=("Segoe UI", 10), rowheight=24, background="#1b2029", fieldbackground="#1b2029", foreground="#e2e8f0")
        if apply_treeview_heading_style is not None:
            apply_treeview_heading_style(style, "DocxJump.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        tree = ttk.Treeview(
            wrap, columns=("type", "target"), show="headings", style="DocxJump.Treeview", selectmode="browse", yscrollcommand=yscroll.set
        )
        self._quick_jump_tree = tree
        tree.heading("type", text="Tür")
        tree.heading("target", text="Hedef")
        tree.column("type", width=115, minwidth=85, stretch=False, anchor="w")
        tree.column("target", width=380, minwidth=180, stretch=True, anchor="w")
        tree.pack(side="left", fill="both", expand=True)
        yscroll.config(command=tree.yview)

        def _commit_selection(_e=None):
            sel = tree.selection()
            if not sel:
                return "break"
            iid = str(sel[0])
            idx = int(iid[3:]) if iid.startswith("qj_") and iid[3:].isdigit() else -1
            if 0 <= idx < len(self._quick_jump_items):
                self._execute_quick_jump_item(self._quick_jump_items[idx])
                win.destroy()
            return "break"

        def _move_sel(delta: int):
            children = tree.get_children()
            if not children:
                return "break"
            sel = tree.selection()
            cur = children.index(sel[0]) if sel and sel[0] in children else 0
            nxt = max(0, min(len(children) - 1, cur + delta))
            tree.selection_set(children[nxt])
            tree.see(children[nxt])
            return "break"

        self._quick_jump_entry.bind("<KeyRelease>", lambda _e: self._refresh_quick_jump_tree())
        self._quick_jump_entry.bind("<Down>", lambda _e: _move_sel(1))
        self._quick_jump_entry.bind("<Up>", lambda _e: _move_sel(-1))
        self._quick_jump_entry.bind("<Return>", _commit_selection)
        tree.bind("<Double-1>", _commit_selection)
        tree.bind("<Return>", _commit_selection)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._refresh_quick_jump_tree()
        self._quick_jump_entry.focus_set()
        return "break"

    def _destroy_nav_windows(self) -> None:
        """Açık Hızlı Atla penceresini güvenli biçimde kapatır."""
        win = getattr(self, "_quick_jump_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass
            self._quick_jump_win = None
