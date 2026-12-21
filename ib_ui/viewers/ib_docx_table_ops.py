"""DOCX çok sütunlu tablo dinamik hizalama yardımcıları ve tablo dışa aktarım (TSV / Markdown / CSV) eklentisi."""

import csv
import math
import os
import tkinter as tk
from tkinter import filedialog
from typing import Any, List, Optional, Tuple

from ib_core.ib_docx_rich_parser import DocxRichCell, DocxRichTable


_TABLE_TAG_PREFIX = "docx_tbl_idx_"


def iter_all_docx_tables(elements) -> List[DocxRichTable]:
    """Belge öğeleri içindeki tüm üst düzey ve iç içe tabloları sırayla düz liste olarak döndürür."""
    found: List[DocxRichTable] = []

    def _walk_table(tbl: DocxRichTable) -> None:
        found.append(tbl)
        for row in (getattr(tbl, "rows", ()) or ()):
            for cell in row:
                for blk in (getattr(cell, "blocks", None) or ()):
                    if isinstance(blk, DocxRichTable):
                        _walk_table(blk)

    for el in (elements or ()):
        if isinstance(el, DocxRichTable):
            _walk_table(el)
    return found


def _cell_plain_text(cell: DocxRichCell) -> str:
    """Tablo hücresi içindeki paragraf, run ve alt tablo metinlerini tek satırlık temiz metne dönüştürür."""
    parts: List[str] = []
    cell_blocks = getattr(cell, "blocks", None) or getattr(cell, "paragraphs", ()) or ()
    for blk in cell_blocks:
        if isinstance(blk, DocxRichTable):
            for sub_row in (getattr(blk, "rows", ()) or ()):
                row_txt = " | ".join(_cell_plain_text(sc) for sc in sub_row if _cell_plain_text(sc))
                if row_txt:
                    parts.append(row_txt)
            continue
        txt = (getattr(blk, "plain_text", "") or "").strip()
        if not txt:
            txt = "".join((getattr(r, "text", "") or "") for r in (getattr(blk, "runs", ()) or ())).strip()
        if txt:
            parts.append(txt)
    joined = " ".join(parts)
    return " ".join(joined.replace("\t", " ").splitlines()).strip()


def _cell_visual_score(cell: DocxRichCell) -> int:
    """Hücrenin metin ve satır içi görsel genişliğine göre tahmini karakter ağırlığını hesaplar."""
    text_len = len(_cell_plain_text(cell))
    img_bonus = 0
    for cp in (getattr(cell, "paragraphs", ()) or ()):
        for r in (getattr(cp, "runs", ()) or ()):
            if getattr(r, "image_media_path", ""):
                raw_w = int(getattr(r, "image_w_px", 0) or 0)
                img_bonus = max(img_bonus, min(18, max(8, raw_w // 12 if raw_w > 0 else 10)))
    return max(4, text_len + img_bonus)


def compute_table_column_widths(
    tbl: DocxRichTable,
    avail_px: int = 620,
    min_col_px: int = 64,
    max_col_px: int = 340,
    zoom_scale: float = 1.0,
) -> List[int]:
    """Tablodaki tüm satırlar ve grid_span değerleri için piksel cinsinden dengeli sütun genişliklerini hesaplar."""
    rows = getattr(tbl, "rows", None) or []
    if not rows:
        return [avail_px]
    total_cols = max(
        (sum(max(1, int(getattr(c, "grid_span", 1) or 1)) for c in row) for row in rows),
        default=1,
    )
    total_cols = max(1, total_cols)
    dxa_cols = list(getattr(tbl, "col_widths_dxa", ()) or ())
    if len(dxa_cols) == total_cols and sum(dxa_cols) > 0:
        z = max(0.5, min(3.0, float(zoom_scale or 1.0)))
        raw_px = [max(24, int(round((cw / 15.0) * z))) for cw in dxa_cols]
        raw_total = sum(raw_px)
        limit_w = max(total_cols * 24, int(avail_px))
        if raw_total <= limit_w:
            return raw_px
        ratio = limit_w / float(raw_total)
        scaled = [max(24, int(round(w * ratio))) for w in raw_px]
        diff = limit_w - sum(scaled)
        if diff != 0 and scaled:
            max_i = max(range(len(scaled)), key=lambda idx: scaled[idx])
            if scaled[max_i] + diff >= 24:
                scaled[max_i] += diff
        return scaled

    weights = [4.0] * total_cols
    for row in rows:
        col_cursor = 0
        for cell in row:
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            if col_cursor >= total_cols:
                break
            eff_span = min(span, total_cols - col_cursor)
            score = _cell_visual_score(cell)
            per_col = math.sqrt(max(4, score)) * 3.0 / eff_span
            for offset in range(eff_span):
                idx = col_cursor + offset
                if per_col > weights[idx]:
                    weights[idx] = per_col
            col_cursor += eff_span

    usable = max(total_cols * min_col_px, int(avail_px))
    total_w = sum(weights) or float(total_cols)
    widths = [
        max(min_col_px, min(max_col_px, int(round((w / total_w) * usable))))
        for w in weights
    ]
    return widths


def compute_row_tabstops(
    row_cells: List[DocxRichCell],
    col_widths: List[int],
    base_left_px: int = 24,
) -> Tuple[int, ...]:
    """Satır içindeki her hücrenin grid_span değerine göre Tk Text tab duraklarını (piksel) üretir."""
    if not row_cells or not col_widths:
        return ()
    stops: List[int] = []
    cur_x = int(base_left_px)
    col_cursor = 0
    total_cols = len(col_widths)
    for idx, cell in enumerate(row_cells):
        span = max(1, int(getattr(cell, "grid_span", 1) or 1))
        span_px = 0
        for _ in range(span):
            if col_cursor < total_cols:
                span_px += col_widths[col_cursor]
                col_cursor += 1
            else:
                span_px += col_widths[-1]
        cur_x += max(48, span_px)
        if idx < len(row_cells) - 1:
            stops.append(cur_x)
    return tuple(stops)


def get_cell_alignment(cell: DocxRichCell) -> str:
    """Tablo hücresinin ilk içerikli paragrafından veya görsel konumundan etkin hizalamayı ('left'/'center'/'right') döndürür."""
    paras = list(getattr(cell, "paragraphs", ()) or ())
    if not paras:
        return "left"
    chosen = None
    for cp in paras:
        has_content = bool((getattr(cp, "plain_text", "") or "").strip() or any(
            getattr(r, "image_media_path", "") or (getattr(r, "text", "") or "").strip()
            for r in (getattr(cp, "runs", ()) or ())
        ))
        if has_content:
            chosen = cp
            break
    if chosen is None:
        chosen = paras[0]
    p_align = str(getattr(chosen, "align", "") or "").strip().lower()
    if p_align in ("center", "right"):
        return p_align
    for cp in paras:
        for r in (getattr(cp, "runs", ()) or ()):
            if getattr(r, "image_media_path", ""):
                img_al = str(getattr(r, "image_align", "") or "").strip().lower()
                if img_al in ("center", "right"):
                    return img_al
    return "left"


def compute_aligned_row_tabstops(
    row_cells: List[DocxRichCell],
    col_widths: List[int],
    base_left_px: int = 24,
) -> Tuple[Tuple[Any, ...], List[str], bool]:
    """Hücre hizalamalarına göre kesin artan Tk Text tab duraklarını, hizalama listesini ve hizalı mod bayrağını döndürür."""
    if not row_cells or not col_widths:
        return (), [], False
    cell_aligns = [get_cell_alignment(c) for c in row_cells]
    if not any(al in ("center", "right") for al in cell_aligns):
        return compute_row_tabstops(row_cells, col_widths, base_left_px=base_left_px), cell_aligns, False

    total_cols = len(col_widths)
    span_widths: List[int] = []
    col_cursor = 0
    for cell in row_cells:
        span = max(1, int(getattr(cell, "grid_span", 1) or 1))
        span_px = 0
        for _ in range(span):
            if col_cursor < total_cols:
                span_px += col_widths[col_cursor]
                col_cursor += 1
            else:
                span_px += col_widths[-1]
        span_widths.append(max(48, span_px))

    stops: List[Any] = []
    cur_x = int(base_left_px)
    if cell_aligns[0] == "center":
        stops.extend((base_left_px + max(16, (span_widths[0] - 8) // 2), "center"))
    elif cell_aligns[0] == "right":
        stops.extend((base_left_px + max(24, span_widths[0] - 8), "right"))

    for idx in range(len(row_cells) - 1):
        cur_x += span_widths[idx]
        stops.extend((cur_x, "left"))
        next_w = span_widths[idx + 1]
        next_align = cell_aligns[idx + 1]
        inner_left = cur_x + 12
        inner_right = cur_x + max(32, next_w - 8)
        inner_center = max(inner_left + 8, (inner_left + inner_right) // 2)
        if next_align == "center":
            stops.extend((inner_center, "center"))
        elif next_align == "right":
            stops.extend((max(inner_left + 12, inner_right), "right"))
        else:
            stops.extend((inner_left, "left"))
    return tuple(stops), cell_aligns, True


def docx_table_to_matrix(tbl: DocxRichTable) -> List[List[str]]:
    """Tabloyu birleşik hücreleri (grid_span) hizalayarak 2 boyutlu metin matrisine dönüştürür."""
    rows = getattr(tbl, "rows", None) or []
    if not rows:
        return []
    matrix: List[List[str]] = []
    max_cols = 0
    for row in rows:
        flat_row: List[str] = []
        for cell in row:
            span = max(1, int(getattr(cell, "grid_span", 1) or 1))
            flat_row.append(_cell_plain_text(cell))
            for _ in range(span - 1):
                flat_row.append("")
        if len(flat_row) > max_cols:
            max_cols = len(flat_row)
        matrix.append(flat_row)
    for flat_row in matrix:
        while len(flat_row) < max_cols:
            flat_row.append("")
    return matrix


def format_docx_table_as_tsv(tbl: DocxRichTable) -> str:
    """Tabloyu Excel ve hesap tablolarına doğrudan yapıştırılabilir TSV metnine çevirir."""
    matrix = docx_table_to_matrix(tbl)
    if not matrix:
        return ""
    return "\n".join("\t".join(row) for row in matrix)


def format_docx_table_as_markdown(tbl: DocxRichTable) -> str:
    """Tabloyu GitHub Flavored Markdown tablo biçimine dönüştürür."""
    matrix = docx_table_to_matrix(tbl)
    if not matrix or not matrix[0]:
        return ""
    esc = lambda val: val.replace("|", "\\|")
    lines = ["| " + " | ".join(esc(c) for c in matrix[0]) + " |"]
    lines.append("| " + " | ".join("---" for _ in matrix[0]) + " |")
    for row in matrix[1:]:
        lines.append("| " + " | ".join(esc(c) for c in row) + " |")
    return "\n".join(lines)


def export_docx_table_to_csv(tbl: DocxRichTable, dest_path: str) -> str:
    """Tablo içeriğini Excel Türkçe uyumlu UTF-8 BOM kodlamalı CSV dosyasına yazar."""
    matrix = docx_table_to_matrix(tbl)
    if not matrix:
        return ""
    out_dir = os.path.dirname(os.path.abspath(dest_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(dest_path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerows(matrix)
    return dest_path


class DocxTableOpsMixin:
    """DocxViewerDialog için belge ve yan panel üzerinden tablo kopyalama/dışa aktarma işlemleri sağlar."""

    def _iter_doc_tables(self) -> List[DocxRichTable]:
        """Belgedeki tüm üst düzey ve iç içe tabloları sırayla döndürür."""
        doc = getattr(self, "_doc", None)
        if doc is None:
            return []
        return iter_all_docx_tables(getattr(doc, "elements", ()) or ())

    def _get_table_by_index(self, table_index: int) -> Optional[DocxRichTable]:
        """Belge öğeleri içinden verilen 1-tabanlı table_index değerine karşılık gelen tabloyu döndürür."""
        if table_index <= 0:
            return None
        for el in self._iter_doc_tables():
            if int(getattr(el, "table_index", 0) or 0) == int(table_index):
                return el
        return None

    def get_table_at_text_index(self, tk_index: str) -> Optional[DocxRichTable]:
        """Verilen Tk metin konumunda yer alan en içteki tablo nesnesini (varsa) döndürür."""
        doc_text = getattr(self, "doc_text", None)
        if doc_text is None or not tk_index:
            return None
        try:
            tags = doc_text.tag_names(tk_index)
        except tk.TclError:
            return None
        found_indices: List[int] = []
        for tag in tags:
            if str(tag).startswith(_TABLE_TAG_PREFIX):
                suffix = str(tag)[len(_TABLE_TAG_PREFIX):]
                try:
                    found_indices.append(int(suffix))
                except ValueError:
                    continue
        if not found_indices:
            return None
        return self._get_table_by_index(max(found_indices))

    def _copy_table_payload(self, payload: str, status_ok: str) -> bool:
        """Tablo çıktısını panoya kopyalar ve durum çubuğunu günceller."""
        if not payload:
            return False
        try:
            self.clipboard_clear()
            self.clipboard_append(payload)
            self.update_idletasks()
        except Exception:
            return False
        if hasattr(self, "_set_status_msg"):
            self._set_status_msg(status_ok)
        return True

    def copy_table_as_tsv(self, table_index: int) -> bool:
        """Seçili tabloyu Excel'e yapıştırılabilir TSV biçiminde panoya kopyalar."""
        tbl = self._get_table_by_index(table_index)
        if tbl is None:
            return False
        return self._copy_table_payload(
            format_docx_table_as_tsv(tbl),
            f"📊 Tablo {table_index} Excel (TSV) olarak panoya kopyalandı.",
        )

    def copy_table_as_markdown(self, table_index: int) -> bool:
        """Seçili tabloyu Markdown biçiminde panoya kopyalar."""
        tbl = self._get_table_by_index(table_index)
        if tbl is None:
            return False
        return self._copy_table_payload(
            format_docx_table_as_markdown(tbl),
            f"📝 Tablo {table_index} Markdown olarak panoya kopyalandı.",
        )

    def export_table_as_csv(self, table_index: int, dest_path: Optional[str] = None) -> str:
        """Seçili tabloyu CSV dosyasına kaydeder; yol verilmezse kullanıcıya kayıt penceresi açar."""
        tbl = self._get_table_by_index(table_index)
        if tbl is None:
            return ""
        chosen = dest_path
        if not chosen:
            chosen = filedialog.asksaveasfilename(
                parent=self,
                title=f"Tablo {table_index} - CSV Olarak Dışa Aktar",
                defaultextension=".csv",
                initialfile=f"tablo_{table_index}.csv",
                filetypes=[("CSV Dosyası", "*.csv"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return ""
        try:
            saved = export_docx_table_to_csv(tbl, chosen)
        except Exception as exc:
            if hasattr(self, "_set_status_msg"):
                self._set_status_msg(f"⚠️ Tablo CSV olarak kaydedilemedi: {exc}")
            return ""
        if saved and hasattr(self, "_set_status_msg"):
            self._set_status_msg(f"💾 Tablo {table_index} kaydedildi: {os.path.basename(saved)}")
        return saved

    def _get_table_cell_selection_text(self) -> str:
        """Görsel tablo ızgarasında seçili hücre/aralık metnini döndürür."""
        from ib_ui.viewers.ib_docx_table_grid import get_selected_table_text

        return get_selected_table_text(self)

    def select_table_in_document(self, table_index: int) -> bool:
        """Tek sütunlu kutu veya belge içi tablonun tüm metnini doc_text üzerinde seçer."""
        if not hasattr(self, "doc_text"):
            return False
        tag_name = f"docx_tbl_idx_{int(table_index)}"
        try:
            ranges = self.doc_text.tag_ranges(tag_name)
            if not ranges or len(ranges) < 2:
                return False
            self.doc_text.tag_remove("sel", "1.0", "end")
            self.doc_text.tag_add("sel", ranges[0], ranges[-1])
            self.doc_text.tag_raise("sel")
            self.doc_text.focus_set()
            if hasattr(self, "_set_status_msg"):
                self._set_status_msg(f"🔲 Tablo {int(table_index)} metni seçildi (Ctrl+C ile kopyalayabilirsiniz)")
            return True
        except tk.TclError:
            return False

    def _select_active_grid_cell(self) -> bool:
        """Sağ tıklanan görsel tablo hücresinin tüm metnini seçer."""
        pair = getattr(self, "_last_right_clicked_cell", None)
        if not pair or not pair[0] or not pair[1]:
            return False
        from ib_ui.viewers.ib_docx_table_grid import apply_table_cell_selection, clear_table_cell_selection

        grid_entry, cell_info = pair
        if hasattr(self, "doc_text"):
            try:
                self.doc_text.tag_remove("sel", "1.0", "end")
            except tk.TclError:
                pass
        if cell_info.get("is_text") and cell_info.get("widget") is not None:
            try:
                clear_table_cell_selection(self)
                cell_info["widget"].tag_add("sel", "1.0", "end-1c")
                cell_info["widget"].tag_raise("sel")
                cell_info["widget"].focus_set()
                return True
            except tk.TclError:
                pass
        apply_table_cell_selection(
            self, grid_entry, cell_info["row"], cell_info["col_start"], cell_info["row"], cell_info["col_end"]
        )
        return True

    def _show_table_context_menu(self, event, table_index: int) -> None:
        """Belge veya yan panelde sağ tıklanan tablo için seçim ve TSV/Markdown/CSV bağlam menüsünü açar."""
        if event is None or self._get_table_by_index(table_index) is None:
            return
        menu = tk.Menu(
            self,
            tearoff=0,
            bg="#1e293b",
            fg="#e2e8f0",
            activebackground="#2563eb",
            activeforeground="#ffffff",
            font=("Segoe UI", 13),
        )
        sel_txt = self._get_table_cell_selection_text()
        if sel_txt:
            menu.add_command(label="📋 Seçili Hücreleri Kopyala", command=self.copy_selected_text)
            menu.add_command(label="🔎 Seçili Metni Belgede Ara", command=self.search_selected_text)
            menu.add_separator()
        pair = getattr(self, "_last_right_clicked_cell", None)
        if pair and pair[1] and str(pair[1].get("text") or "").strip():
            menu.add_command(label="🔲 Bu Hücrenin Tüm Metnini Seç", command=self._select_active_grid_cell)
            menu.add_separator()
        menu.add_command(
            label="Tabloyu Excel'e Kopyala (TSV)",
            command=lambda idx=table_index: self.copy_table_as_tsv(idx),
        )
        menu.add_command(
            label="Tabloyu Markdown Olarak Kopyala",
            command=lambda idx=table_index: self.copy_table_as_markdown(idx),
        )
        menu.add_command(
            label="Tabloyu CSV Olarak Dışa Aktar...",
            command=lambda idx=table_index: self.export_table_as_csv(idx),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
