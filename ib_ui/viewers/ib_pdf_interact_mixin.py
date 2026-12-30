"""PDF okuyucu (PdfViewerDialog) için metin seçimi, El (Pan) aracı ve Bölge Yakalama (Snapshot) Mixin'i."""

import io
import math
import os
import tkinter as tk
from tkinter import Menu, filedialog
from typing import List, Optional, Sequence, Tuple
import customtkinter as ctk

from ib_ui.viewers.ib_docx_media_mixin import (
    copy_image_bytes_to_clipboard,
    save_image_bytes_to_path,
)

PdfWordTuple = Tuple[float, float, float, float, str, int, int, int]
PdfRectTuple = Tuple[float, float, float, float]

_TOOL_CURSORS = {
    "select": "xterm",
    "pan": "fleur",
    "snapshot": "crosshair",
}
_TOOL_LABELS = {
    "select": "Metin seçimi modu aktif (sürükle: seç, çift tık: kelime, üçlü tık: satır, Ctrl+C: kopyala).",
    "pan": "El (kaydırma) modu aktif (sürükleyerek belgeyi gezebilirsiniz).",
    "snapshot": "Bölge yakalama (Snapshot) modu aktif (bir dikdörtgen çizip panoya/PNG olarak alın).",
}


def _format_selected_words(selected_words: Sequence[PdfWordTuple]) -> str:
    """Seçili kelimeleri (block_no, line_no) gruplarına göre satır sonlarını koruyarak birleştirir."""
    if not selected_words:
        return ""
    lines: List[str] = []
    cur_key: Optional[Tuple[int, int]] = None
    cur_tokens: List[str] = []
    for word in selected_words:
        key = (int(word[5]), int(word[6]))
        if cur_key is None:
            cur_key = key
        elif key != cur_key:
            lines.append(" ".join(cur_tokens))
            cur_tokens = []
            cur_key = key
        cur_tokens.append(str(word[4]))
    if cur_tokens:
        lines.append(" ".join(cur_tokens))
    return "\n".join(lines)


def _find_word_index_near_point(
    words: Sequence[PdfWordTuple],
    pt: Tuple[float, float],
    max_dist: float = 18.0,
) -> Optional[int]:
    """Verilen noktayı içeren veya en yakın kelimenin indeksini döndürür."""
    px, py = float(pt[0]), float(pt[1])
    for idx, w in enumerate(words):
        if (w[0] - 2.0) <= px <= (w[2] + 2.0) and (w[1] - 2.0) <= py <= (w[3] + 2.0):
            return idx

    best_idx: Optional[int] = None
    best_dist = float("inf")
    for idx, w in enumerate(words):
        dx = 0.0 if w[0] <= px <= w[2] else min(abs(px - w[0]), abs(px - w[2]))
        dy = 0.0 if w[1] <= py <= w[3] else min(abs(py - w[1]), abs(py - w[3]))
        dist = math.hypot(dx, dy)
        if dist < best_dist and dist <= max_dist:
            best_dist = dist
            best_idx = idx
    return best_idx


def select_pdf_word_or_line_at_point(
    words: Sequence[PdfWordTuple],
    pt: Tuple[float, float],
    mode: str = "word",
) -> Tuple[List[PdfRectTuple], str]:
    """Verilen noktadaki kelimeyi ('word') veya aynı satırdaki tüm kelimeleri ('line') seçer."""
    if not words:
        return [], ""
    hit_idx = _find_word_index_near_point(words, pt)
    if hit_idx is None:
        return [], ""
    target = words[hit_idx]
    if str(mode).lower() == "line":
        grp_key = (int(target[5]), int(target[6]))
        chosen = [w for w in words if (int(w[5]), int(w[6])) == grp_key]
    else:
        chosen = [target]
    rects = [(float(w[0]), float(w[1]), float(w[2]), float(w[3])) for w in chosen]
    return rects, _format_selected_words(chosen)


def select_pdf_words_in_span(
    words: Sequence[PdfWordTuple],
    start_pt: Tuple[float, float],
    end_pt: Tuple[float, float],
) -> Tuple[List[PdfRectTuple], str]:
    """İki nokta arasındaki kelimeleri okuma sırasına veya dikdörtgen kesişimine göre seçer."""
    if not words:
        return [], ""
    ordered = sorted(words, key=lambda item: (int(item[5]), int(item[6]), int(item[7])))
    sx, sy = float(start_pt[0]), float(start_pt[1])
    ex, ey = float(end_pt[0]), float(end_pt[1])
    drag_dist = math.hypot(ex - sx, ey - sy)

    start_idx = _find_word_index_near_point(ordered, start_pt)
    end_idx = _find_word_index_near_point(ordered, end_pt)
    if drag_dist >= 2.0 and start_idx is not None and end_idx is not None:
        lo, hi = min(start_idx, end_idx), max(start_idx, end_idx)
        chosen = ordered[lo : hi + 1]
    else:
        rx0, rx1 = min(sx, ex), max(sx, ex)
        ry0, ry1 = min(sy, ey), max(sy, ey)
        chosen = [
            w for w in ordered
            if not (w[2] < rx0 or w[0] > rx1 or w[3] < ry0 or w[1] > ry1)
        ]
    rects = [(float(w[0]), float(w[1]), float(w[2]), float(w[3])) for w in chosen]
    return rects, _format_selected_words(chosen)


class PdfInteractMixin:
    """PdfViewerDialog için metin seçimi, El (Pan) aracı, Space geçici kaydırma ve Bölge Yakalama."""

    def _init_pdf_interaction_state(self) -> None:
        """Araç modu, metin seçimi ve bölge yakalama durum alanlarını başlatır."""
        self._tool_mode = "select"
        self._temp_pan_active = False
        self._sel_page_idx: Optional[int] = None
        self._sel_word_rects: List[PdfRectTuple] = []
        self._selected_pdf_text = ""
        self._drag_page_idx: Optional[int] = None
        self._drag_start_pt: Optional[Tuple[float, float]] = None
        self._drag_start_canvas: Optional[Tuple[float, float]] = None
        self._pan_last_xy: Optional[Tuple[int, int]] = None
        self._snap_page_idx: Optional[int] = None
        self._snap_slot: Optional[Tuple[int, int, int, int, int]] = None
        self._snap_start_canvas: Optional[Tuple[float, float]] = None
        self._snap_rect_id: Optional[int] = None
        self._last_snapshot_bytes = b""
        self._tool_btns = {}

    def _build_tool_mode_buttons(self, toolbar) -> None:
        """Araç çubuğuna Metin Seçimi, El (Pan) ve Bölge Yakalama düğmelerini ekler."""
        self.tool_select_btn = ctk.CTkButton(
            toolbar,
            text="🔤",
            width=32,
            height=30,
            fg_color="#1f538d",
            hover_color="#455a64",
            command=lambda: self.set_tool_mode("select"),
        )
        self.tool_select_btn.pack(side="left", padx=(4, 2), pady=7)
        self.tool_pan_btn = ctk.CTkButton(
            toolbar,
            text="✋",
            width=32,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=lambda: self.set_tool_mode("pan"),
        )
        self.tool_pan_btn.pack(side="left", padx=2, pady=7)
        self.tool_snap_btn = ctk.CTkButton(
            toolbar,
            text="✂️",
            width=32,
            height=30,
            fg_color="#37474f",
            hover_color="#455a64",
            command=lambda: self.set_tool_mode("snapshot"),
        )
        self.tool_snap_btn.pack(side="left", padx=(2, 8), pady=7)
        self._tool_btns = {
            "select": self.tool_select_btn,
            "pan": self.tool_pan_btn,
            "snapshot": self.tool_snap_btn,
        }

    def set_tool_mode(self, mode: str) -> None:
        """Aktif etkileşim aracını ('select', 'pan', 'snapshot') değiştirir."""
        target = str(mode or "select").strip().lower()
        if target not in _TOOL_CURSORS:
            return
        self._tool_mode = target
        self._clear_snapshot_box()
        for key, btn in getattr(self, "_tool_btns", {}).items():
            try:
                btn.configure(fg_color="#1f538d" if key == target else "#37474f")
            except tk.TclError:
                pass
        if not self._temp_pan_active and getattr(self, "pdf_canvas", None) is not None:
            try:
                self.pdf_canvas.configure(cursor=_TOOL_CURSORS[target])
            except tk.TclError:
                pass
        if getattr(self, "pdf_canvas", None) is not None:
            try:
                self.pdf_canvas.focus_set()
            except tk.TclError:
                pass
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(text=_TOOL_LABELS[target])

    def _bind_canvas_interaction_events(self) -> None:
        """Tuval fare olayları, Space geçici pan ve Ctrl+C kopyalama kısayollarını bağlar."""
        if getattr(self, "pdf_canvas", None) is not None:
            self.pdf_canvas.bind("<ButtonPress-1>", self._on_canvas_press)
            self.pdf_canvas.bind("<B1-Motion>", self._on_canvas_drag)
            self.pdf_canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
            self.pdf_canvas.bind("<Double-Button-1>", self._on_canvas_double_click)
            self.pdf_canvas.bind("<Triple-Button-1>", self._on_canvas_triple_click)
            self.pdf_canvas.bind("<Button-3>", self._show_canvas_context_menu)
        self.bind("<KeyPress-space>", self._on_space_press)
        self.bind("<KeyRelease-space>", self._on_space_release)
        self.bind("<Control-c>", self._on_copy_shortcut)
        self.bind("<Control-C>", self._on_copy_shortcut)

    def _rebuild_page_layout(self, *args, **kwargs) -> None:
        """Sayfa düzenini yeniledikten sonra aktif metin seçimi vurgusunu yeniden çizer."""
        super()._rebuild_page_layout(*args, **kwargs)
        self._redraw_selection_overlays()

    def _render_visible_pages(self) -> None:
        """Görünür sayfaları çizdikten sonra metin seçimi vurgusunu üst katmanda tutar."""
        super()._render_visible_pages()
        self._redraw_selection_overlays()

    def _find_slot_at_canvas_xy(self, cx: float, cy: float) -> Optional[Tuple[int, int, int, int, int]]:
        """Tuval (canvas) koordinatına düşen sayfa yuvasını döndürür."""
        for slot in getattr(self, "_page_slots", []):
            _p_idx, sx, sy, pw, ph = slot
            if sx <= cx <= (sx + pw) and sy <= cy <= (sy + ph):
                return slot
        return None

    def _canvas_xy_to_page_pt(
        self, slot: Tuple[int, int, int, int, int], cx: float, cy: float
    ) -> Tuple[float, float]:
        """Tuval koordinatını belirtilen sayfanın PDF punto koordinatına çevirir."""
        p_idx, sx, sy, pw, ph = slot
        px = max(0.0, min(float(pw), float(cx) - float(sx)))
        py = max(0.0, min(float(ph), float(cy) - float(sy)))
        return self._engine.pixels_to_page_point(
            p_idx,
            px,
            py,
            zoom=self._zoom_percent / 100.0,
            rotation=self._effective_rotation(p_idx),
        )

    def _clear_snapshot_box(self) -> None:
        """Tuval üzerindeki geçici kesikli snapshot seçim çerçevesini siler."""
        if getattr(self, "pdf_canvas", None) is not None:
            try:
                self.pdf_canvas.delete("pdf_snap")
            except tk.TclError:
                pass
        self._snap_rect_id = None
        self._snap_page_idx = None
        self._snap_slot = None
        self._snap_start_canvas = None

    def _pan_canvas_by_delta(self, dx: int, dy: int) -> bool:
        """Tuvali verilen (dx, dy) piksel farkı kadar doğrudan scrollregion oranıyla kaydırır."""
        canvas = getattr(self, "pdf_canvas", None)
        if canvas is None or (dx == 0 and dy == 0):
            return False
        try:
            sr = str(canvas.cget("scrollregion") or "").split()
            if len(sr) < 4:
                return False
            reg_w = max(1.0, float(sr[2]) - float(sr[0]))
            reg_h = max(1.0, float(sr[3]) - float(sr[1]))
            moved = False
            xf, xl = canvas.xview()
            if (xl - xf) < 0.9999 and dx != 0:
                new_xf = max(0.0, min(1.0 - (xl - xf), xf - (float(dx) / reg_w)))
                canvas.xview_moveto(new_xf)
                moved = True
            yf, yl = canvas.yview()
            if (yl - yf) < 0.9999 and dy != 0:
                new_yf = max(0.0, min(1.0 - (yl - yf), yf - (float(dy) / reg_h)))
                canvas.yview_moveto(new_yf)
                moved = True
            return moved
        except (tk.TclError, ValueError):
            return False

    def _on_canvas_press(self, event) -> None:
        """Sol fare tuşuna basıldığında aktif araca göre pan, snapshot veya metin seçimini başlatır."""
        try:
            self.pdf_canvas.focus_set()
        except tk.TclError:
            pass
        if self._tool_mode == "pan" or self._temp_pan_active:
            self._pan_last_xy = (int(event.x), int(event.y))
            return

        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))
        slot = self._find_slot_at_canvas_xy(cx, cy)
        if slot is None or self._engine is None:
            if self._tool_mode == "select":
                self.clear_text_selection()
            return

        p_idx = slot[0]
        if self._tool_mode == "snapshot":
            self._clear_snapshot_box()
            self._snap_page_idx = p_idx
            self._snap_slot = slot
            self._snap_start_canvas = (cx, cy)
            return

        self.clear_text_selection()
        self._drag_page_idx = p_idx
        self._drag_start_pt = self._canvas_xy_to_page_pt(slot, cx, cy)
        self._drag_start_canvas = (cx, cy)
        self._sel_page_idx = p_idx
        self._current_page = p_idx

    def _on_canvas_drag(self, event) -> None:
        """Sol tuş sürüklemesinde aktif araca göre kaydırır, seçim kutusu çizer veya metin tarar."""
        if self._tool_mode == "pan" or self._temp_pan_active:
            cur_xy = (int(event.x), int(event.y))
            if self._pan_last_xy is None:
                # Space sürükleme ortasında basıldıysa buradan başlat ve metin seçimini iptal et
                self._drag_page_idx = None
                self._drag_start_pt = None
                self._pan_last_xy = cur_xy
                return
            dx = cur_xy[0] - self._pan_last_xy[0]
            dy = cur_xy[1] - self._pan_last_xy[1]
            self._pan_last_xy = cur_xy
            if self._pan_canvas_by_delta(dx, dy):
                self._schedule_visible_render()
            return

        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))

        if self._tool_mode == "snapshot" and self._snap_slot is not None and self._snap_start_canvas is not None:
            _p_idx, sx, sy, pw, ph = self._snap_slot
            x0, y0 = self._snap_start_canvas
            x1 = max(float(sx), min(float(sx + pw), cx))
            y1 = max(float(sy), min(float(sy + ph), cy))
            self.pdf_canvas.delete("pdf_snap")
            self._snap_rect_id = self.pdf_canvas.create_rectangle(
                min(x0, x1),
                min(y0, y1),
                max(x0, x1),
                max(y0, y1),
                outline="#38bdf8",
                width=2,
                dash=(6, 4),
                tags=("pdf_snap",),
            )
            return

        if self._tool_mode == "select" and self._drag_page_idx is not None and self._drag_start_pt is not None and self._engine is not None:
            slot = next((s for s in self._page_slots if s[0] == self._drag_page_idx), None)
            if slot is None:
                return
            end_pt = self._canvas_xy_to_page_pt(slot, cx, cy)
            words = self._engine.get_page_words(self._drag_page_idx)
            rects, txt = select_pdf_words_in_span(words, self._drag_start_pt, end_pt)
            self._sel_page_idx = self._drag_page_idx
            self._sel_word_rects = rects
            self._selected_pdf_text = txt
            self._redraw_selection_overlays()

    def _on_canvas_release(self, event) -> None:
        """Sol tuş bırakıldığında aktif araca göre çizimi tamamlar veya snapshot yakalar."""
        if self._tool_mode == "pan" or self._temp_pan_active or self._pan_last_xy is not None:
            self._pan_last_xy = None
            self._render_visible_pages()
            return

        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))

        if self._tool_mode == "snapshot" and self._snap_slot is not None and self._snap_start_canvas is not None:
            slot = self._snap_slot
            _p_idx, sx, sy, pw, ph = slot
            x0, y0 = self._snap_start_canvas
            x1 = max(float(sx), min(float(sx + pw), cx))
            y1 = max(float(sy), min(float(sy + ph), cy))
            p_idx = slot[0]
            self._clear_snapshot_box()
            if abs(x1 - x0) >= 6.0 and abs(y1 - y0) >= 6.0 and self._engine is not None:
                pt0 = self._canvas_xy_to_page_pt(slot, min(x0, x1), min(y0, y1))
                pt1 = self._canvas_xy_to_page_pt(slot, max(x0, x1), max(y0, y1))
                rect_pt = (min(pt0[0], pt1[0]), min(pt0[1], pt1[1]), max(pt0[0], pt1[0]), max(pt0[1], pt1[1]))
                self.capture_snapshot_region(p_idx, rect_pt, dpi=200.0, copy_clipboard=True, show_menu=True, event=event)
            return

        if self._tool_mode == "select":
            start_c = self._drag_start_canvas
            self._drag_page_idx = None
            self._drag_start_pt = None
            self._drag_start_canvas = None
            if (
                not self._selected_pdf_text
                and start_c is not None
                and math.hypot(cx - start_c[0], cy - start_c[1]) < 5.0
                and hasattr(self, "_try_activate_link_at_canvas_xy")
            ):
                if self._try_activate_link_at_canvas_xy(cx, cy):
                    return
            if self._selected_pdf_text:
                self.status_lbl.configure(text=f"Seçili metin: {len(self._selected_pdf_text)} karakter (Ctrl+C ile kopyalayın).")

    def _on_canvas_double_click(self, event) -> str:
        """Çift tıklamada (seçim modunda) tıklanan kelimeyi seçer."""
        if self._tool_mode != "select" or self._temp_pan_active or self._engine is None:
            return "break"
        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))
        slot = self._find_slot_at_canvas_xy(cx, cy)
        if slot is None:
            return "break"
        pt = self._canvas_xy_to_page_pt(slot, cx, cy)
        rects, txt = select_pdf_word_or_line_at_point(self._engine.get_page_words(slot[0]), pt, mode="word")
        self._sel_page_idx = slot[0]
        self._sel_word_rects = rects
        self._selected_pdf_text = txt
        self._redraw_selection_overlays()
        if txt:
            self.status_lbl.configure(text=f"Kelime seçildi: {txt[:40]} (Ctrl+C ile kopyalayın).")
        return "break"

    def _on_canvas_triple_click(self, event) -> str:
        """Üçlü tıklamada (seçim modunda) tıklanan satırın tamamını seçer."""
        if self._tool_mode != "select" or self._temp_pan_active or self._engine is None:
            return "break"
        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))
        slot = self._find_slot_at_canvas_xy(cx, cy)
        if slot is None:
            return "break"
        pt = self._canvas_xy_to_page_pt(slot, cx, cy)
        rects, txt = select_pdf_word_or_line_at_point(self._engine.get_page_words(slot[0]), pt, mode="line")
        self._sel_page_idx = slot[0]
        self._sel_word_rects = rects
        self._selected_pdf_text = txt
        self._redraw_selection_overlays()
        if txt:
            self.status_lbl.configure(text=f"Satır seçildi: {len(txt)} karakter (Ctrl+C ile kopyalayın).")
        return "break"

    def _on_space_press(self, _event=None):
        """Giriş kutusu odakta değilken Space basılı tutulduğunda geçici El (Pan) modunu açar."""
        if self._is_text_entry_focused():
            return None
        if not self._temp_pan_active:
            self._temp_pan_active = True
            self._drag_page_idx = None
            self._drag_start_pt = None
            try:
                self.pdf_canvas.configure(cursor="fleur")
            except tk.TclError:
                pass
        return "break"

    def _on_space_release(self, _event=None):
        """Space bırakıldığında önceki aracın fare imlecine geri döner."""
        if self._temp_pan_active:
            self._temp_pan_active = False
            self._pan_last_xy = None
            try:
                self.pdf_canvas.configure(cursor=_TOOL_CURSORS.get(self._tool_mode, "xterm"))
            except tk.TclError:
                pass
        return "break"

    def _on_copy_shortcut(self, _event=None):
        """Giriş kutusu odakta değilse ve PDF metin seçimi varsa seçimi panoya kopyalar."""
        if self._is_text_entry_focused():
            return None
        if self._selected_pdf_text:
            self.copy_selected_pdf_text()
            return "break"
        return None

    def _redraw_selection_overlays(self) -> None:
        """Seçili kelimelerin mavi yarı saydam vurgularını tuvalde sayfa görsellerinin üstüne çizer."""
        canvas = getattr(self, "pdf_canvas", None)
        if canvas is None:
            return
        try:
            canvas.delete("pdf_sel")
        except tk.TclError:
            return
        if self._sel_page_idx is None or not self._sel_word_rects or self._engine is None:
            return
        slot = next((s for s in self._page_slots if s[0] == self._sel_page_idx), None)
        if slot is None:
            return
        p_idx, sx, sy, _pw, _ph = slot
        zoom_f = self._zoom_percent / 100.0
        rot = self._effective_rotation(p_idx)
        for rect_pt in self._sel_word_rects:
            try:
                px0, py0, px1, py1 = self._engine.page_rect_to_pixels(
                    p_idx, rect_pt, zoom=zoom_f, rotation=rot
                )
                canvas.create_rectangle(
                    sx + min(px0, px1),
                    sy + min(py0, py1),
                    sx + max(px0, px1),
                    sy + max(py0, py1),
                    fill="#3b82f6",
                    stipple="gray25",
                    outline="",
                    tags=("pdf_sel",),
                )
            except Exception:
                continue
        try:
            canvas.tag_raise("pdf_sel")
        except tk.TclError:
            pass

    def clear_text_selection(self) -> None:
        """Aktif metin seçimini ve sayfa üzerindeki vurgulama dikdörtgenlerini temizler."""
        self._sel_page_idx = None
        self._sel_word_rects = []
        self._selected_pdf_text = ""
        if getattr(self, "pdf_canvas", None) is not None:
            try:
                self.pdf_canvas.delete("pdf_sel")
            except tk.TclError:
                pass

    def copy_selected_pdf_text(self) -> str:
        """Seçili PDF metnini sistem panosuna kopyalar ve kopyalanan metni döndürür."""
        txt = str(self._selected_pdf_text or "")
        if not txt:
            self.status_lbl.configure(text="Kopyalanacak seçili metin yok.")
            return ""
        try:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.update_idletasks()
            self.status_lbl.configure(text=f"📋 {len(txt)} karakter panoya kopyalandı.")
        except tk.TclError:
            self.status_lbl.configure(text="⚠️ Panoya erişilemedi.")
        return txt

    def copy_current_page_text(self) -> str:
        """Aktif sayfanın tüm metnini sistem panosuna kopyalar ve döndürür."""
        if self._engine is None:
            return ""
        txt = self._engine.get_page_text(self._current_page)
        if not txt.strip():
            self.status_lbl.configure(text="Bu sayfada metin katmanı bulunamadı.")
            return ""
        try:
            self.clipboard_clear()
            self.clipboard_append(txt)
            self.update_idletasks()
            self.status_lbl.configure(text=f"📋 Sayfa {self._current_page + 1} metni ({len(txt)} karakter) kopyalandı.")
        except tk.TclError:
            self.status_lbl.configure(text="⚠️ Panoya erişilemedi.")
        return txt

    def capture_snapshot_region(
        self,
        page_index: int,
        rect_pt: PdfRectTuple,
        dpi: float = 200.0,
        copy_clipboard: bool = True,
        save_path: Optional[str] = None,
        show_menu: bool = False,
        event=None,
    ) -> Tuple[bool, bytes]:
        """Belirtilen PDF bölgesini yüksek DPI görsele çevirip panoya (CF_DIB) veya PNG dosyasına aktarır."""
        if self._engine is None:
            return False, b""
        try:
            img = self._engine.render_region_image(
                page_index,
                rect_pt,
                dpi=dpi,
                rotation=self._effective_rotation(page_index),
                theme_key=self._theme_key,
            )
        except Exception as exc:
            self.status_lbl.configure(text=f"⚠️ Bölge yakalanamadı: {exc}")
            return False, b""

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        self._last_snapshot_bytes = png_bytes

        copied = copy_image_bytes_to_clipboard(png_bytes) if copy_clipboard else False
        saved = save_image_bytes_to_path(png_bytes, save_path) if save_path else False

        parts = [f"✂️ Bölge yakalandı ({img.width}×{img.height} px)"]
        if copy_clipboard:
            parts.append("panoya kopyalandı" if copied else "pano kopyalama başarısız")
        if save_path:
            parts.append("PNG kaydedildi" if saved else "PNG kaydedilemedi")
        self.status_lbl.configure(text=" • ".join(parts))

        if show_menu and event is not None:
            from ib_core.ib_menu_catalog import MenuContext
            from ib_core.ib_menu_catalog_viewers import register_pdf_viewer_catalog
            from ib_ui.explorer.ib_menu_builder import MenuBuilder
            from ib_ui.explorer.ib_theme import get_theme

            mgr = self._get_menu_manager()
            register_pdf_viewer_catalog(mgr.catalog)
            MenuBuilder(manager=mgr, catalog=mgr.catalog).popup_context_menu(
                self, "pdf_viewer", "snap_ctx", event,
                ctx=MenuContext(extra={"png_bytes": png_bytes}),
                theme_dict=get_theme(),
            )
        return bool(png_bytes), png_bytes

    def save_last_snapshot_png(self, dest_path: Optional[str] = None) -> bool:
        """En son yakalanan snapshot görselini PNG dosyası olarak diske kaydeder."""
        if not self._last_snapshot_bytes:
            self.status_lbl.configure(text="Henüz yakalanmış bir bölge yok.")
            return False
        target = dest_path
        if not target:
            base_name = os.path.splitext(os.path.basename(self.file_path or "belge"))[0]
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Yakalanan Bölgeyi PNG Kaydet",
                initialfile=f"{base_name}_s{self._current_page + 1}_bolge.png",
                defaultextension=".png",
                filetypes=[("PNG Görseli", "*.png"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = save_image_bytes_to_path(self._last_snapshot_bytes, target)
        self.status_lbl.configure(
            text=f"💾 Bölge kaydedildi: {os.path.basename(target)}" if ok else "⚠️ PNG dosyası kaydedilemedi."
        )
        return ok

    def _show_canvas_context_menu(self, event) -> None:
        """PDF sayfa tuvali sağ tık bağlam menüsünü MenuBuilder üzerinden açar."""
        from ib_core.ib_menu_catalog import MenuContext
        from ib_core.ib_menu_catalog_viewers import register_pdf_viewer_catalog
        from ib_ui.explorer.ib_menu_builder import MenuBuilder
        from ib_ui.explorer.ib_theme import get_theme

        clicked_link = None
        uri_val = ""
        if hasattr(self, "_get_link_at_canvas_xy"):
            cx = float(self.pdf_canvas.canvasx(event.x))
            cy = float(self.pdf_canvas.canvasy(event.y))
            clicked_link = self._get_link_at_canvas_xy(cx, cy)
            if clicked_link is not None and clicked_link.get("kind") == "uri":
                uri_val = str(clicked_link.get("uri") or "").strip()
        mgr = self._get_menu_manager()
        register_pdf_viewer_catalog(mgr.catalog)
        ctx = MenuContext(
            extra={
                "clicked_link": clicked_link,
                "uri_val": uri_val,
                "has_sel": bool(self._selected_pdf_text),
                "has_snap": bool(self._last_snapshot_bytes),
            }
        )
        menu = MenuBuilder(manager=mgr, catalog=mgr.catalog).build_context_menu(
            self, "pdf_viewer", "canvas_ctx", ctx=ctx, theme_dict=get_theme()
        )
        if menu is not None:
            self.context_menu = menu
            self._popup_context_menu(event)
