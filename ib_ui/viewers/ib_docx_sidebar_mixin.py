from __future__ import annotations

import bisect
import io
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

try:
    from PIL import Image
except ImportError:
    Image = None

from ib_core.ib_docx_rich_parser import DocxRichTable
from ib_core.ib_mtp_service import MTPService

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


def _fold_sidebar_text(text: str) -> str:
    """Sol panel filtresi için Türkçe duyarlı küçük harf normalizasyonu uygular."""
    if normalize_turkish_search_text is not None:
        return normalize_turkish_search_text(text)
    return str(text or "").casefold()


def build_heading_hierarchy_items(toc_entries: Sequence[Tuple[str, int, str]]) -> List[Dict[str, Any]]:
    """Düz başlık girdilerinden düzey yığını (H1→H2→H3) ile üst-alt ebeveyn ilişkili ağaç listesi kurar."""
    items: List[Dict[str, Any]] = []
    stack: List[Tuple[int, int]] = []
    for raw_label, raw_lvl, mark_name in (toc_entries or ()):
        m_str = str(mark_name or "")
        if not m_str.startswith("toc_h_"):
            continue
        lvl = max(1, min(6, int(raw_lvl or 1)))
        label = str(raw_label or "").strip()
        if not label:
            continue
        while stack and stack[-1][0] >= lvl:
            stack.pop()
        parent_idx = stack[-1][1] if stack else -1
        cur_idx = len(items)
        items.append(
            {
                "idx": cur_idx,
                "parent_idx": parent_idx,
                "level": lvl,
                "label": label,
                "mark": m_str,
            }
        )
        stack.append((lvl, cur_idx))
    return items


def summarize_docx_table_item(tbl: DocxRichTable, mark_name: str) -> Dict[str, Any]:
    """DocxRichTable nesnesinden satır×sütun boyutu ve ilk satır özeti üretir."""
    rows = getattr(tbl, "rows", ()) or ()
    row_cnt = len(rows)
    col_cnt = max((len(r) for r in rows), default=0)
    preview_parts: List[str] = []
    if rows:
        for cell in rows[0][:3]:
            cell_txt = " ".join(
                (getattr(p, "plain_text", "") or "").strip()
                for p in (getattr(cell, "paragraphs", ()) or ())
                if (getattr(p, "plain_text", "") or "").strip()
            ).strip()
            if cell_txt:
                preview_parts.append(cell_txt[:22])
    preview = " | ".join(preview_parts)
    if len(preview) > 42:
        preview = preview[:41] + "…"
    t_no = int(getattr(tbl, "table_index", 0) or 0)
    suffix = f" — {preview}" if preview else ""
    label = f"▦ Tablo {t_no} ({row_cnt}×{col_cnt}){suffix}"
    return {
        "table_index": t_no,
        "rows": row_cnt,
        "cols": col_cnt,
        "mark": mark_name,
        "label": label,
    }


def scroll_text_index_to_top(text_widget, target_index: str, top_pad_lines: int = 1) -> bool:
    """Belge içi hedef konumu (başlık/tablo/görsel/not) görünümün üst kısmına hizalayarak kaydırır."""
    if text_widget is None or not target_index:
        return False
    try:
        resolved = str(text_widget.index(str(target_index)))
        text_widget.see(resolved)
        dinfo = text_widget.dlineinfo(resolved)
        if dinfo is not None:
            _x, y_px, _w, line_h, _base = dinfo
            pad_px = max(8, top_pad_lines * 14)
            if y_px > pad_px + 8:
                units = max(1, int((y_px - pad_px) / max(12, line_h)))
                text_widget.yview_scroll(units, "units")
                return True
        total_lines = max(1, int(str(text_widget.index("end-1c")).split(".")[0]))
        target_ln = max(1, int(resolved.split(".")[0]))
        frac = max(0.0, min(1.0, (target_ln - 1 - max(0, top_pad_lines)) / max(1, total_lines)))
        text_widget.yview_moveto(frac)
        return True
    except Exception:
        return False


class DocxSidebarMixin:
    """Word okuyucu için yeniden boyutlandırılabilir PanedWindow ve 4 sekmeli Scroll-Spy gezinme paneli sağlar."""

    SIDEBAR_DEFAULT_WIDTH = 270
    SIDEBAR_MIN_WIDTH = 180
    SIDEBAR_TABS = (
        ("headings", "📑", "Başlıklar"),
        ("tables", "▦", "Tablolar"),
        ("media", "🖼️", "Görseller"),
        ("notes", "💬", "Notlar"),
    )

    def _init_docx_sidebar_state(self) -> None:
        """Çok sekmeli sol gezinme panelinin durum ve eşleme yapılarını başlatır."""
        self._active_sidebar_tab = "headings"
        self._sidebar_filter_var = ctk.StringVar() if ctk is not None else tk.StringVar()
        self._sidebar_tab_btns: Dict[str, Any] = {}
        self._sidebar_tab_frames: Dict[str, Any] = {}
        self._sidebar_counts: Dict[str, int] = {k: 0 for k, _, _ in self.SIDEBAR_TABS}
        self._toc_entries_raw: List[Tuple[str, int, str]] = []
        self._toc_marks: Dict[str, str] = {}
        self._toc_mark_to_iid: Dict[str, str] = {}
        self._table_tree_marks: Dict[str, str] = {}
        self._media_tree_targets: Dict[str, str] = {}
        self._media_tree_paths: Dict[str, str] = {}
        self._notes_tree_targets: Dict[str, str] = {}
        self._syncing_toc_spy = False
        self._spy_pending_iid: Optional[str] = None
        self._toc_click_lock_until: float = 0.0
        self._toc_locked_scroll_top: Optional[float] = None
        self._sidebar_saved_width = self.SIDEBAR_DEFAULT_WIDTH
        self._sidebar_empty_lbl = None

    def _build_docx_sidebar(self, paned_parent) -> None:
        """PanedWindow sol bölmesinde 4 sekmeli, anlık filtreli gezinme panelini oluşturur."""
        self.toc_frame = ctk.CTkFrame(paned_parent, width=self.SIDEBAR_DEFAULT_WIDTH, fg_color="#1d222b", corner_radius=8)
        self.toc_frame.pack_propagate(False)

        tab_bar = ctk.CTkFrame(self.toc_frame, fg_color="#161b23", corner_radius=6)
        tab_bar.pack(fill="x", padx=4, pady=(6, 4))
        for col, (key, icon, title) in enumerate(self.SIDEBAR_TABS):
            tab_bar.grid_columnconfigure(col, weight=1, uniform="docx_sidebar_tab")
            btn = ctk.CTkButton(
                tab_bar,
                text=f"{icon} 0",
                width=24,
                height=26,
                corner_radius=5,
                fg_color="#1f538d" if key == self._active_sidebar_tab else "transparent",
                hover_color="#334155",
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda k=key: self.switch_sidebar_tab(k),
            )
            btn.grid(row=0, column=col, sticky="ew", padx=1, pady=2)
            self._sidebar_tab_btns[key] = btn
            if WidgetTooltip is not None:
                WidgetTooltip(btn, title, f"{title} sekmesini açar.")

        self.toc_filter_entry = ctk.CTkEntry(
            self.toc_frame,
            textvariable=self._sidebar_filter_var,
            placeholder_text="Başlıklarda filtrele...",
            height=28,
        )
        self.toc_filter_entry.pack(fill="x", padx=6, pady=(0, 4))
        self.toc_filter_entry.bind("<KeyRelease>", self._apply_sidebar_filter)

        style = ttk.Style()
        style.configure(
            "DocxToc.Treeview",
            font=("Segoe UI", 13),
            rowheight=25,
            background="#1d222b",
            fieldbackground="#1d222b",
            foreground="#e2e8f0",
        )
        if apply_treeview_heading_style is not None:
            apply_treeview_heading_style(style, "DocxToc.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        stack = tk.Frame(self.toc_frame, bg="#1d222b")
        stack.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        def _make_tree(tab_key: str, on_select):
            holder = tk.Frame(stack, bg="#1d222b")
            tree_wrap = tk.Frame(holder, bg="#1d222b")
            tree_wrap.pack(side="top", fill="both", expand=True)
            scroll = ttk.Scrollbar(tree_wrap)
            scroll.pack(side="right", fill="y")
            tree = ttk.Treeview(tree_wrap, show="tree", style="DocxToc.Treeview", selectmode="browse", yscrollcommand=scroll.set)
            tree.pack(side="left", fill="both", expand=True)
            scroll.config(command=tree.yview)
            tree.bind("<<TreeviewSelect>>", on_select)
            if hasattr(self, "_on_ctrl_mousewheel"):
                tree.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
            self._sidebar_tab_frames[tab_key] = holder
            return tree

        self.toc_tree = _make_tree("headings", self._on_toc_selected)
        self.tables_tree = _make_tree("tables", self._on_table_sidebar_selected)
        self.tables_tree.bind("<Button-3>", self._on_table_sidebar_context_menu)
        self.media_tree = _make_tree("media", self._on_media_sidebar_selected)
        self.media_tree.bind("<Double-1>", self._on_media_sidebar_double_click)
        self.media_tree.bind("<Button-3>", self._on_media_sidebar_context_menu)
        if ctk is not None:
            self._extract_media_btn = ctk.CTkButton(
                self._sidebar_tab_frames["media"],
                text="📦 Tüm Görselleri Çıkar...",
                height=26,
                fg_color="#2d3748",
                hover_color="#475569",
                font=ctk.CTkFont(size=11),
                command=lambda: self.extract_all_embedded_media() if hasattr(self, "extract_all_embedded_media") else None,
            )
            self._extract_media_btn.pack(side="bottom", fill="x", pady=(4, 0), before=self.media_tree.master)
            if WidgetTooltip is not None:
                WidgetTooltip(self._extract_media_btn, "Tüm Görselleri Çıkar", "Belgedeki tüm gömülü görselleri seçeceğiniz klasöre kaydeder.")
        self.notes_tree = _make_tree("notes", self._on_note_sidebar_selected)

        self._sidebar_empty_lbl = ctk.CTkLabel(
            self.toc_frame, text="", font=ctk.CTkFont(size=10), text_color="#64748b", anchor="w",
        )
        self._sidebar_empty_lbl.pack(fill="x", padx=8, pady=(0, 4))
        self.switch_sidebar_tab("headings")

    def switch_sidebar_tab(self, tab_key: str) -> None:
        """Sol gezinme panelinde aktif sekmeyi (Başlıklar, Tablolar, Görseller, Notlar) değiştirir."""
        key = tab_key if tab_key in self._sidebar_tab_frames else "headings"
        self._active_sidebar_tab = key
        for k, holder in self._sidebar_tab_frames.items():
            if k == key:
                holder.pack(fill="both", expand=True)
            else:
                holder.pack_forget()
        for k, btn in self._sidebar_tab_btns.items():
            try:
                btn.configure(fg_color="#1f538d" if k == key else "transparent")
            except Exception:
                pass
        placeholders = {
            "headings": "Başlıklarda filtrele...",
            "tables": "Tablolarda filtrele...",
            "media": "Görsellerde filtrele...",
            "notes": "Not ve yorumlarda filtrele...",
        }
        if getattr(self, "toc_filter_entry", None) is not None:
            try:
                self.toc_filter_entry.configure(placeholder_text=placeholders.get(key, "Filtrele..."))
            except Exception:
                pass
        self._update_sidebar_empty_status()

    def _update_sidebar_tab_badges(self) -> None:
        """Sekme düğmelerindeki öğe sayılarını ve boş durum metnini günceller."""
        for key, icon, _title in self.SIDEBAR_TABS:
            btn = self._sidebar_tab_btns.get(key)
            if btn is not None:
                try:
                    btn.configure(text=f"{icon} {self._sidebar_counts.get(key, 0)}")
                except Exception:
                    pass
        self._update_sidebar_empty_status()

    def _update_sidebar_empty_status(self) -> None:
        """Etkin sekmede hiç öğe veya filtre sonucu yoksa kullanıcıya bilgilendirici not gösterir."""
        lbl = getattr(self, "_sidebar_empty_lbl", None)
        if lbl is None:
            return
        cnt = self._sidebar_counts.get(self._active_sidebar_tab, 0)
        q = str(self._sidebar_filter_var.get() or "").strip() if hasattr(self, "_sidebar_filter_var") else ""
        if cnt == 0:
            txt = "Bu bölümde öğe yok"
        elif q:
            tree = getattr(self, {"headings": "toc_tree", "tables": "tables_tree", "media": "media_tree", "notes": "notes_tree"}[self._active_sidebar_tab], None)
            shown = len(tree.get_children()) if tree is not None else 0
            txt = f"Filtre sonucu: {shown}/{cnt}"
        else:
            txt = f"Toplam {cnt} öğe"
        try:
            lbl.configure(text=txt)
        except Exception:
            pass

    def _show_sidebar_pane(self) -> None:
        """Sol gezinme panelini önceki genişliği koruyarak PanedWindow içine ekler."""
        paned = getattr(self, "body_paned", None)
        toc = getattr(self, "toc_frame", None)
        doc_wrap = getattr(self, "doc_wrap", None)
        if paned is None or toc is None:
            return
        cur_panes = [str(p) for p in paned.panes()]
        if str(toc) not in cur_panes:
            add_kw: Dict[str, Any] = {
                "minsize": self.SIDEBAR_MIN_WIDTH,
                "width": max(self.SIDEBAR_MIN_WIDTH, int(self._sidebar_saved_width or self.SIDEBAR_DEFAULT_WIDTH)),
            }
            if doc_wrap is not None and str(doc_wrap) in cur_panes:
                add_kw["before"] = doc_wrap
            paned.add(toc, **add_kw)
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and getattr(renderer, "_border_mgr", None) is not None:
            renderer._border_mgr._last_base_w = 0
            renderer._border_mgr.schedule_sync(25)

    def _hide_sidebar_pane(self) -> None:
        """Sol gezinme panelini mevcut genişliğini saklayarak PanedWindow içinden gizler."""
        paned = getattr(self, "body_paned", None)
        toc = getattr(self, "toc_frame", None)
        if paned is None or toc is None:
            return
        try:
            w = int(toc.winfo_width() or 0)
            if w >= self.SIDEBAR_MIN_WIDTH:
                self._sidebar_saved_width = w
        except Exception:
            pass
        cur_panes = [str(p) for p in paned.panes()]
        if str(toc) in cur_panes:
            paned.forget(toc)
        renderer = getattr(self, "_rich_renderer", None)
        if renderer is not None and getattr(renderer, "_border_mgr", None) is not None:
            renderer._border_mgr._last_base_w = 0
            renderer._border_mgr.schedule_sync(25)

    def _toggle_toc_sidebar(self) -> None:
        """Sol gezinme panelini PanedWindow üzerinden açar veya gizler."""
        if self._toc_visible:
            self._hide_sidebar_pane()
            self._toc_visible = False
        else:
            self._show_sidebar_pane()
            self._toc_visible = True

    def _refresh_toc_tree(self, toc_entries, hide_if_empty=False) -> None:
        """Başlıklar, Tablolar, Görseller ve Yorumlar/Dipnotlar sekmelerinin içeriğini yeniler."""
        self._toc_entries_raw = list(toc_entries or ())
        q = str(self._sidebar_filter_var.get() or "") if hasattr(self, "_sidebar_filter_var") else ""
        self._populate_headings_tree(q)
        self._populate_tables_tree(q)
        self._populate_media_tree(q)
        self._populate_notes_tree(q)
        self._update_sidebar_tab_badges()
        total_items = sum(self._sidebar_counts.values())
        if hide_if_empty and total_items == 0 and self._toc_visible:
            self._hide_sidebar_pane()
            self._toc_visible = False

    def _populate_headings_tree(self, filter_text: str = "") -> None:
        """Hiyerarşik (H1→H2→H3) başlık ağacını veya düz filtrelenmiş eşleşmeleri oluşturur."""
        tree = getattr(self, "toc_tree", None)
        if tree is None:
            return
        for rid in tree.get_children():
            tree.delete(rid)
        self._toc_marks = {}
        self._toc_mark_to_iid = {}
        hierarchy = build_heading_hierarchy_items(self._toc_entries_raw)
        self._sidebar_counts["headings"] = len(hierarchy)
        q_fold = _fold_sidebar_text(filter_text.strip()) if filter_text.strip() else ""
        iid_by_idx: Dict[int, str] = {}
        for item in hierarchy:
            if q_fold and q_fold not in _fold_sidebar_text(item["label"]):
                continue
            parent_iid = "" if q_fold else iid_by_idx.get(item["parent_idx"], "")
            iid = tree.insert(parent_iid, "end", text=item["label"], open=True)
            iid_by_idx[item["idx"]] = iid
            self._toc_marks[iid] = item["mark"]
            self._toc_mark_to_iid[item["mark"]] = iid

    def _populate_tables_tree(self, filter_text: str = "") -> None:
        """Tablo listesini satır×sütun boyutu ve ilk satır özetiyle doldurur."""
        tree = getattr(self, "tables_tree", None)
        if tree is None:
            return
        for rid in tree.get_children():
            tree.delete(rid)
        self._table_tree_marks = {}
        tbl_marks: Dict[int, str] = {}
        for _lbl, _lvl, mark_name in self._toc_entries_raw:
            m_str = str(mark_name or "")
            if m_str.startswith("toc_tbl_"):
                parts = m_str.split("_")
                if len(parts) >= 3 and parts[2].isdigit():
                    tbl_marks[int(parts[2])] = m_str
        doc_tables = self._iter_doc_tables() if hasattr(self, "_iter_doc_tables") else [el for el in (getattr(getattr(self, "_doc", None), "elements", ()) or ()) if isinstance(el, DocxRichTable)]
        self._sidebar_counts["tables"] = len(doc_tables) if doc_tables else len(tbl_marks)
        q_fold = _fold_sidebar_text(filter_text.strip()) if filter_text.strip() else ""
        if doc_tables:
            for tbl in doc_tables:
                mark = tbl_marks.get(tbl.table_index, "")
                info = summarize_docx_table_item(tbl, mark)
                if q_fold and q_fold not in _fold_sidebar_text(info["label"]):
                    continue
                if mark:
                    rid = tree.insert("", "end", text=info["label"])
                    self._table_tree_marks[rid] = mark
        else:
            for lbl, _lvl, m_str in self._toc_entries_raw:
                if str(m_str).startswith("toc_tbl_"):
                    if q_fold and q_fold not in _fold_sidebar_text(lbl):
                        continue
                    rid = tree.insert("", "end", text=lbl)
                    self._table_tree_marks[rid] = m_str

    def _populate_media_tree(self, filter_text: str = "") -> None:
        """Gömülü görselleri ad, çözünürlük ve boyut bilgisiyle doldurup belge konumuna bağlar."""
        tree = getattr(self, "media_tree", None)
        if tree is None:
            return
        for rid in tree.get_children():
            tree.delete(rid)
        self._media_tree_targets = {}
        self._media_tree_paths = {}
        media_list = [m for m in (getattr(getattr(self, "_doc", None), "media", ()) or ()) if getattr(m, "is_previewable_image", False)]
        self._sidebar_counts["media"] = len(media_list)
        if not media_list:
            return

        inline_dims: Dict[str, Tuple[int, int]] = {}
        ordered_paths: List[str] = []
        for el in (getattr(getattr(self, "_doc", None), "elements", ()) or ()):
            for r in (getattr(el, "runs", ()) or ()):
                mp = getattr(r, "image_media_path", "")
                if mp:
                    ordered_paths.append(mp)
                    if r.image_w_px > 0 and r.image_h_px > 0 and mp not in inline_dims:
                        inline_dims[mp] = (r.image_w_px, r.image_h_px)
        inline_set = set(ordered_paths)
        for m in media_list:
            if m.media_path not in inline_set:
                ordered_paths.append(m.media_path)

        path_to_idx: Dict[str, str] = {}
        doc_text = getattr(self, "doc_text", None)
        if doc_text is not None:
            try:
                img_dumps = doc_text.dump("1.0", "end", image=True)
                for p_idx, (_k, _val, tk_pos) in enumerate(img_dumps):
                    if p_idx < len(ordered_paths) and ordered_paths[p_idx] not in path_to_idx:
                        path_to_idx[ordered_paths[p_idx]] = str(tk_pos)
            except Exception:
                pass

        q_fold = _fold_sidebar_text(filter_text.strip()) if filter_text.strip() else ""
        renderer = getattr(self, "_rich_renderer", None)
        for m in media_list:
            dims = inline_dims.get(m.media_path)
            if dims is None and renderer is not None and Image is not None:
                try:
                    raw = renderer._get_media_bytes(m.media_path)
                    if raw:
                        with Image.open(io.BytesIO(raw)) as im:
                            dims = im.size
                except Exception:
                    dims = None
            sz_txt = MTPService.format_file_size(m.size_bytes)
            dim_txt = f"{dims[0]}×{dims[1]}, " if dims else ""
            lbl = f"🖼️ {m.filename} ({dim_txt}{sz_txt})"
            if q_fold and q_fold not in _fold_sidebar_text(lbl):
                continue
            rid = tree.insert("", "end", text=lbl)
            self._media_tree_targets[rid] = path_to_idx.get(m.media_path, "toc_media_gallery")
            self._media_tree_paths[rid] = m.media_path

    def _populate_notes_tree(self, filter_text: str = "") -> None:
        """Yorum, dipnot ve ek bölüm öğelerini yazar/tarih/özet kartı olarak listeler."""
        tree = getattr(self, "notes_tree", None)
        if tree is None:
            return
        for rid in tree.get_children():
            tree.delete(rid)
        self._notes_tree_targets = {}
        aux_items = list(getattr(getattr(self, "_doc", None), "aux_items", ()) or ())
        self._sidebar_counts["notes"] = len(aux_items)
        if not aux_items:
            return
        aux_ranges: Tuple[Any, ...] = ()
        doc_text = getattr(self, "doc_text", None)
        if doc_text is not None:
            try:
                aux_ranges = doc_text.tag_ranges("docx_scope_aux")
            except tk.TclError:
                aux_ranges = ()

        q_fold = _fold_sidebar_text(filter_text.strip()) if filter_text.strip() else ""
        icon_map = {"comment": "💬", "footnote": "📌", "endnote": "📎", "header": "⬆️", "footer": "⬇️"}
        for idx, aux in enumerate(aux_items):
            icon = icon_map.get(aux.kind, "📝")
            note_id = str(getattr(aux, "note_id", "") or "").strip()
            title_head = f"{aux.section_label} {note_id}" if (aux.kind in ("footnote", "endnote") and note_id) else aux.section_label
            meta_bits = [b for b in (getattr(aux, "author", ""), getattr(aux, "date", "")) if b]
            meta_txt = f" ({', '.join(meta_bits)})" if meta_bits else ""
            body = " ".join((p.plain_text or "").strip() for p in aux.paragraphs if (p.plain_text or "").strip())
            preview = (body[:48] + "…") if len(body) > 48 else body
            lbl = f"{icon} {title_head}{meta_txt} — {preview}" if preview else f"{icon} {title_head}{meta_txt}"
            if q_fold and q_fold not in _fold_sidebar_text(lbl):
                continue
            target = str(aux_ranges[idx * 2]) if (idx * 2) < len(aux_ranges) else "toc_aux_section"
            if doc_text is not None and aux.kind in ("footnote", "endnote") and note_id:
                cand_mark = f"docx_note_{aux.kind}_{note_id}"
                try:
                    doc_text.index(cand_mark)
                    target = cand_mark
                except tk.TclError:
                    pass
            rid = tree.insert("", "end", text=lbl)
            self._notes_tree_targets[rid] = target

    def _apply_sidebar_filter(self, _event=None) -> None:
        """Filtre kutusu değiştikçe etkin sol panel sekmesindeki öğeleri anında süzer."""
        q = str(self._sidebar_filter_var.get() or "") if hasattr(self, "_sidebar_filter_var") else ""
        if self._active_sidebar_tab == "headings":
            self._populate_headings_tree(q)
        elif self._active_sidebar_tab == "tables":
            self._populate_tables_tree(q)
        elif self._active_sidebar_tab == "media":
            self._populate_media_tree(q)
        else:
            self._populate_notes_tree(q)
        self._update_sidebar_empty_status()

    def _clear_spy_pending(self, iid: Optional[str] = None) -> None:
        """Scroll-Spy kaynaklı geçici olay bastırma işaretini güvenli biçimde temizler."""
        if iid is None or getattr(self, "_spy_pending_iid", None) == iid:
            self._spy_pending_iid = None

    def _capture_toc_scroll_lock(self) -> None:
        """Başlık tıklaması sonrası mevcut dikey kaydırma oranını kilit referansı olarak kaydeder."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None:
            return
        try:
            self._toc_locked_scroll_top = float(doc_text.yview()[0])
        except Exception:
            self._toc_locked_scroll_top = None

    def _on_toc_selected(self, event=None) -> None:
        """Başlıklar ağacından seçilen başlığı belge görünümünün üst kısmına hizalayarak kaydırır."""
        if getattr(self, "_syncing_toc_spy", False):
            return
        sel = self.toc_tree.selection()
        if not sel:
            return
        if event is not None and sel[0] == getattr(self, "_spy_pending_iid", None):
            self._spy_pending_iid = None
            return
        self._spy_pending_iid = None
        mark_name = self._toc_marks.get(sel[0])
        if mark_name:
            self._toc_click_lock_until = time.monotonic() + 0.6
            scroll_text_index_to_top(self.doc_text, mark_name)
            self._capture_toc_scroll_lock()
            try:
                self.doc_text.after_idle(self._capture_toc_scroll_lock)
            except Exception:
                pass

    def _on_table_sidebar_selected(self, _event=None) -> None:
        """Tablolar sekmesinden seçilen tabloyu belge görünümünün üstüne hizalayarak açar."""
        sel = self.tables_tree.selection()
        if not sel:
            return
        mark_name = self._table_tree_marks.get(sel[0])
        if mark_name:
            scroll_text_index_to_top(self.doc_text, mark_name)

    def _on_table_sidebar_context_menu(self, event) -> None:
        """Tablolar sekmesinde sağ tıklanan tablo için Excel/Markdown/CSV dışa aktarım menüsünü gösterir."""
        if event is None:
            return
        iid = self.tables_tree.identify_row(event.y)
        if iid:
            self.tables_tree.selection_set(iid)
        sel = self.tables_tree.selection()
        if not sel:
            return
        mark_name = self._table_tree_marks.get(sel[0], "")
        parts = str(mark_name).split("_")
        if len(parts) >= 3 and parts[0] == "toc" and parts[1] == "tbl":
            try:
                table_index = int(parts[2])
            except ValueError:
                return
            if hasattr(self, "_show_table_context_menu"):
                self._show_table_context_menu(event, table_index)

    def _on_media_sidebar_selected(self, _event=None) -> None:
        """Görseller sekmesinden seçilen görselin belgedeki konumuna atlar."""
        sel = self.media_tree.selection()
        if not sel:
            return
        target = self._media_tree_targets.get(sel[0])
        if target:
            scroll_text_index_to_top(self.doc_text, target)

    def _on_media_sidebar_double_click(self, _event=None):
        """Görseller sekmesinde çift tıklanan görseli tam boyut Lightbox penceresinde açar."""
        sel = self.media_tree.selection()
        if not sel:
            return None
        media_path = self._media_tree_paths.get(sel[0], "")
        if media_path and hasattr(self, "open_image_lightbox"):
            self.open_image_lightbox(media_path)
            return "break"
        return None

    def _on_media_sidebar_context_menu(self, event) -> None:
        """Görseller sekmesinde sağ tıklanan görsel için kaydet/kopyala/aç menüsünü gösterir."""
        if event is None:
            return
        iid = self.media_tree.identify_row(event.y)
        if iid:
            self.media_tree.selection_set(iid)
        sel = self.media_tree.selection()
        if not sel:
            return
        media_path = self._media_tree_paths.get(sel[0], "")
        if media_path and hasattr(self, "_show_media_context_menu"):
            self._show_media_context_menu(event, media_path)

    def _on_note_sidebar_selected(self, _event=None) -> None:
        """Yorum/Dipnot sekmesinden seçilen notun belgedeki konumuna atlar."""
        sel = self.notes_tree.selection()
        if not sel:
            return
        target = self._notes_tree_targets.get(sel[0])
        if target:
            scroll_text_index_to_top(self.doc_text, target)

    def _sync_toc_scroll_spy(self, top_line: int) -> None:
        """Belge kaydırıldıkça görünür en üst başlığı Başlıklar ağacında otomatik vurgular."""
        if not getattr(self, "_toc_visible", False) or self._active_sidebar_tab != "headings":
            return
        tree = getattr(self, "toc_tree", None)
        doc_text = getattr(self, "doc_text", None)
        if tree is None or doc_text is None or not self._toc_mark_to_iid:
            return
        if time.monotonic() < float(getattr(self, "_toc_click_lock_until", 0.0) or 0.0):
            return
        locked_top = getattr(self, "_toc_locked_scroll_top", None)
        if locked_top is not None:
            try:
                cur_top = float(doc_text.yview()[0])
                if abs(cur_top - locked_top) < 1e-4:
                    return
            except Exception:
                pass
            self._toc_locked_scroll_top = None
        h_marks = []
        for _lbl, _lvl, mark_name in self._toc_entries_raw:
            if str(mark_name).startswith("toc_h_"):
                try:
                    ln = int(str(doc_text.index(mark_name)).split(".")[0])
                    h_marks.append((ln, str(mark_name)))
                except tk.TclError:
                    continue
        h_marks.sort(key=lambda item: item[0])
        if not h_marks:
            return
        m_lines = [m[0] for m in h_marks]
        probe_line = max(1, int(top_line or 1))
        try:
            below_ln = int(str(doc_text.index("@0,28")).split(".")[0])
            if below_ln > probe_line:
                probe_line = below_ln
        except Exception:
            pass
        m_pos = bisect.bisect_right(m_lines, probe_line) - 1
        if m_pos < 0:
            return
        target_iid = self._toc_mark_to_iid.get(h_marks[m_pos][1])
        if not target_iid or not tree.exists(target_iid):
            return
        try:
            if tree.selection() == (target_iid,):
                return
            self._syncing_toc_spy = True
            self._spy_pending_iid = target_iid
            tree.selection_set(target_iid)
            tree.see(target_iid)
            tree.after_idle(lambda t=target_iid: self._clear_spy_pending(t))
        finally:
            self._syncing_toc_spy = False
