"""Word (.docx) okuyucu için tablo satırı ve tek görsel satır (display line) yer imi yardımcıları."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple

BOOKMARK_BG_MAP = {"white": "#fde68a", "sepia": "#e6c88a", "dark": "#1e40af"}
BOOKMARK_ACTIVE_BG_MAP = {"white": "#fbbf24", "sepia": "#d4a359", "dark": "#2563eb"}


def resolve_display_line_span(doc_text, anchor_idx: str) -> Tuple[str, str, int, int]:
    """Verilen Tk Text konumu için yalnızca o görsel satırın (display line) başlangıç/bitiş indeksini döndürür."""
    norm_idx = str(doc_text.index(str(anchor_idx or "1.0")))
    parts = norm_idx.split(".")
    ln = max(1, int(parts[0]))
    col = max(0, int(parts[1])) if len(parts) > 1 else 0
    try:
        start_idx = str(doc_text.index(f"{norm_idx} display linestart"))
        end_idx = str(doc_text.index(f"{norm_idx} display lineend"))
    except tk.TclError:
        start_idx, end_idx = f"{ln}.0", f"{ln}.end+1c"
    if start_idx == end_idx:
        start_idx = f"{ln}.0"
        end_idx = f"{ln}.end+1c"
    return start_idx, end_idx, ln, col


def _build_table_row_preview(entry: Dict[str, Any], row_index: int) -> str:
    """Belirtilen tablo satırındaki hücre metinlerinden kısa bir yer imi etiketi üretir."""
    row_cells = [
        c for c in (entry.get("cells") or ())
        if int(c.get("row", -1)) == int(row_index)
    ]
    row_cells.sort(key=lambda c: int(c.get("col_start", 0)))
    parts: List[str] = []
    for cell in row_cells:
        txt = str(cell.get("text") or "").replace("\n", " ").strip()
        if txt:
            parts.append(txt)
    joined = " | ".join(parts)
    if len(joined) > 46:
        return joined[:46] + "…"
    return joined or f"Satır {int(row_index) + 1}"


def resolve_active_table_row_context(owner) -> Optional[Dict[str, Any]]:
    """Kullanıcının aktif olarak seçtiği veya odaklandığı tablo satırı bilgisini döndürür."""
    if owner is None:
        return None
    grid_entry = None
    row_index = None

    sel_state = getattr(owner, "_active_table_selection", None)
    if isinstance(sel_state, dict) and isinstance(sel_state.get("entry"), dict):
        grid_entry = sel_state["entry"]
        rng = sel_state.get("range")
        if rng and len(rng) >= 1:
            row_index = int(rng[0])

    if grid_entry is None or row_index is None:
        try:
            foc = owner.focus_get()
        except Exception:
            foc = None
        if foc is not None:
            c_info = getattr(foc, "_ib_cell_info", None)
            g_entry = getattr(foc, "_ib_grid_entry", None)
            if isinstance(c_info, dict) and isinstance(g_entry, dict):
                grid_entry = g_entry
                row_index = int(c_info.get("row", 0))

    if grid_entry is None or row_index is None:
        anchor_pair = getattr(owner, "_table_drag_anchor", None)
        if isinstance(anchor_pair, tuple) and len(anchor_pair) == 2:
            g_entry, c_info = anchor_pair
            if isinstance(g_entry, dict) and isinstance(c_info, dict):
                fr = g_entry.get("frame")
                try:
                    if fr is not None and fr.winfo_exists():
                        grid_entry = g_entry
                        row_index = int(c_info.get("row", 0))
                except tk.TclError:
                    pass

    if grid_entry is None or row_index is None:
        return None
    fr = grid_entry.get("frame")
    try:
        if fr is not None and not fr.winfo_exists():
            return None
    except tk.TclError:
        return None

    return {
        "entry": grid_entry,
        "table_index": int(grid_entry.get("table_index") or 0),
        "row_index": int(row_index),
        "label": _build_table_row_preview(grid_entry, row_index),
    }


def find_table_row_cells(owner, table_index: int, row_index: int) -> Tuple[Optional[Dict[str, Any]], List[Dict[str, Any]]]:
    """Belirtilen tablo ve satır numarasına ait görsel tablo dilimini ve hücre listesini döndürür."""
    renderer = getattr(owner, "_rich_renderer", None)
    for entry in (getattr(renderer, "_grid_entries", None) or ()):
        if int(entry.get("table_index") or 0) != int(table_index):
            continue
        matched = [c for c in (entry.get("cells") or ()) if int(c.get("row", -1)) == int(row_index)]
        if matched:
            return entry, matched
    return None, []


def apply_table_row_bookmark_highlight(owner, table_index: int, row_index: int, active: bool = False) -> bool:
    """Belirtilen tablo satırındaki tüm hücreleri tema uyumlu yer imi rengiyle vurgular."""
    _entry, cells = find_table_row_cells(owner, table_index, row_index)
    if not cells:
        return False
    theme = str(getattr(owner, "_reading_theme", "white") or "white").lower()
    bg_hex = (BOOKMARK_ACTIVE_BG_MAP if active else BOOKMARK_BG_MAP).get(theme, "#fde68a")
    for cell in cells:
        for w in (cell.get("frame"), cell.get("widget")):
            try:
                if w is not None and w.winfo_exists():
                    w.configure(bg=bg_hex)
            except tk.TclError:
                pass
    return True


def clear_table_row_bookmark_highlight(owner, table_index: int, row_index: int) -> None:
    """Belirtilen tablo satırındaki hücrelerin orijinal arka plan rengini geri yükler."""
    _entry, cells = find_table_row_cells(owner, table_index, row_index)
    for cell in cells:
        orig_bg = cell.get("orig_bg", "")
        if not orig_bg:
            continue
        for w in (cell.get("frame"), cell.get("widget")):
            try:
                if w is not None and w.winfo_exists():
                    w.configure(bg=orig_bg)
            except tk.TclError:
                pass


def reapply_table_row_bookmarks(owner, bookmarks: List[Dict[str, Any]], active_id: Optional[int] = None) -> None:
    """Tüm tablo satırı yer imlerinin görsel vurgularını aktif yer imi durumuna göre yeniden uygular."""
    for bm in (bookmarks or ()):
        if bm.get("kind") == "table_row":
            apply_table_row_bookmark_highlight(
                owner,
                int(bm.get("table_index") or 0),
                int(bm.get("row_index") or 0),
                active=(active_id is not None and bm.get("id") == active_id),
            )


def scroll_to_table_row_bookmark(owner, doc_text, table_index: int, row_index: int) -> bool:
    """Belge görünümünü belirtilen tablo satırı yer iminin bulunduğu konuma kaydırır."""
    if doc_text is None:
        return False
    entry, _cells = find_table_row_cells(owner, table_index, row_index)
    if entry is None or entry.get("frame") is None:
        return False
    try:
        win_idx = str(doc_text.index(entry["frame"]))
        doc_text.see(win_idx)
        doc_text.yview(win_idx)
        return True
    except Exception:
        return False
