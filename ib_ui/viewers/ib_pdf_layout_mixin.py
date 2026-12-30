"""PDF okuyucu (PdfViewerDialog) için sayfa düzeni, çizim, kaydırma, zoom, döndürme ve tema Mixin'i."""

import tkinter as tk
from typing import List, Optional, Tuple
from PIL import ImageTk

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES

PDF_THEME_SETTING_KEY = "pdf_viewer_theme"
PDF_ZOOM_SETTING_KEY = "pdf_viewer_zoom_percent"
PDF_LAYOUT_SETTING_KEY = "pdf_viewer_layout_mode"
PDF_COVER_SINGLE_KEY = "pdf_viewer_cover_single"

_THEME_ORDER = ("white", "sepia", "dark")
_LAYOUT_LABELS = {"continuous": "Sürekli", "single": "Tek Sayfa", "two_page": "Çift Sayfa"}
_LABEL_TO_LAYOUT = {v: k for k, v in _LAYOUT_LABELS.items()}


def compute_pdf_spreads(page_count: int, cover_single: bool = True) -> List[Tuple[int, ...]]:
    """Çift sayfa (kitap) görünümü için 0-tabanlı sayfa çifti gruplarını döndürür."""
    total = max(0, int(page_count or 0))
    if total == 0:
        return []
    spreads: List[Tuple[int, ...]] = []
    idx = 0
    if cover_single:
        spreads.append((0,))
        idx = 1
    while idx < total:
        if idx + 1 < total:
            spreads.append((idx, idx + 1))
        else:
            spreads.append((idx,))
        idx += 2
    return spreads


class PdfLayoutMixin:
    """PdfViewerDialog için sayfa yerleşimi, tembel çizim, zoom, sığdırma, döndürme ve okuma teması mantığı."""

    def _effective_rotation(self, page_index: int) -> int:
        """Belge geneli ve sayfa özelindeki döndürme açılarının toplamını (0/90/180/270) döndürür."""
        return (self._global_rotation + self._page_rotations.get(int(page_index), 0)) % 360

    def _viewport_size(self) -> Tuple[int, int]:
        """Tuvalin güncel piksel genişlik/yüksekliğini (başsız testler için güvenli yedekle) döndürür."""
        try:
            w = int(self.pdf_canvas.winfo_width() or 0)
            h = int(self.pdf_canvas.winfo_height() or 0)
        except tk.TclError:
            w, h = 0, 0
        return (w if w > 20 else 900), (h if h > 20 else 680)

    def _page_pixel_size(self, page_index: int, zoom_factor: float) -> Tuple[int, int]:
        """Belirtilen sayfanın aktif döndürme ve zoom değerine göre piksel (genişlik, yükseklik) boyutunu hesaplar."""
        info = self._page_infos[page_index]
        eff_dpi = max(36, min(384, int(round(DEFAULT_PDF_BASE_DPI * max(0.25, min(4.0, zoom_factor))))))
        scale = eff_dpi / 72.0
        w_pt, h_pt = info.width_pt, info.height_pt
        if self._effective_rotation(page_index) in (90, 270):
            w_pt, h_pt = h_pt, w_pt
        return max(16, int(round(w_pt * scale))), max(16, int(round(h_pt * scale)))

    def _compute_fit_zoom(self, mode: str) -> int:
        """'fit_width' veya 'fit_page' moduna göre en uygun yakınlaştırma yüzdesini hesaplar."""
        if not self._page_infos:
            return self.DEFAULT_ZOOM_PERCENT
        vw, vh = self._viewport_size()
        avail_w = max(120, vw - 2 * self._CANVAS_PAD)
        avail_h = max(120, vh - 2 * self._CANVAS_PAD)
        active = self._get_visible_spread_pages() if self._layout_mode == "two_page" else (self._current_page,)
        tot_w_pt = 0.0
        max_h_pt = 1.0
        for p_idx in active:
            info = self._page_infos[p_idx]
            pw, ph = (info.height_pt, info.width_pt) if self._effective_rotation(p_idx) in (90, 270) else (info.width_pt, info.height_pt)
            tot_w_pt += pw
            max_h_pt = max(max_h_pt, ph)
        if len(active) > 1:
            avail_w = max(120, avail_w - self._PAGE_GAP)
        base_scale = DEFAULT_PDF_BASE_DPI / 72.0
        fit_w_ratio = avail_w / max(1.0, tot_w_pt * base_scale)
        fit_h_ratio = avail_h / max(1.0, max_h_pt * base_scale)
        ratio = fit_w_ratio if mode == "fit_width" else min(fit_w_ratio, fit_h_ratio)
        return max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, int(round(ratio * 100.0))))

    def _get_visible_spread_pages(self) -> Tuple[int, ...]:
        """Çift sayfa düzeninde aktif sayfayı içeren sayfa çifti grubunu döndürür."""
        spreads = compute_pdf_spreads(self._page_count, self._cover_single)
        for sp in spreads:
            if self._current_page in sp:
                return sp
        return (self._current_page,) if self._page_count > 0 else ()

    def _rebuild_page_layout(self, preserve_page: Optional[int] = None, preserve_y_frac: Optional[float] = None) -> None:
        """Aktif düzen, zoom ve döndürme değerlerine göre sayfa yuvalarını hesaplayıp tuvali günceller."""
        if preserve_page is not None and self._page_count > 0:
            self._current_page = max(0, min(self._page_count - 1, int(preserve_page)))
        palette = DOCX_THEMES.get(self._theme_key, DOCX_THEMES["white"])
        self.stage_frame.configure(bg=palette["stage_bg"])
        self.pdf_canvas.configure(bg=palette["stage_bg"])
        self.theme_btn.configure(text=palette["btn_text"])
        self.pdf_canvas.delete("all")
        self._canvas_photo_refs.clear()
        self._canvas_img_ids.clear()
        self._canvas_box_ids.clear()
        self._page_slots = []

        if self._page_count <= 0 or not self._page_infos:
            self.pdf_canvas.configure(scrollregion=(0, 0, 100, 100))
            msg = (self._engine.error if self._engine and self._engine.error else "Gösterilecek sayfa yok.")
            self.pdf_canvas.create_text(240, 120, text=msg, fill=palette["muted_fg"], font=("Segoe UI", 13))
            self._update_status_and_controls()
            return

        if self._zoom_mode in ("fit_width", "fit_page"):
            self._zoom_percent = self._compute_fit_zoom(self._zoom_mode)
        zoom_f = self._zoom_percent / 100.0
        vw, vh = self._viewport_size()
        pad, gap = self._CANVAS_PAD, self._PAGE_GAP

        if self._layout_mode == "continuous":
            dims = [self._page_pixel_size(i, zoom_f) for i in range(self._page_count)]
            region_w = max(vw, max(w for w, _h in dims) + 2 * pad)
            y = pad
            for i, (pw, ph) in enumerate(dims):
                x = max(pad, (region_w - pw) // 2)
                self._page_slots.append((i, x, y, pw, ph))
                y += ph + gap
            region_h = max(vh, y - gap + pad)
        elif self._layout_mode == "single":
            pw, ph = self._page_pixel_size(self._current_page, zoom_f)
            region_w = max(vw, pw + 2 * pad)
            region_h = max(vh, ph + 2 * pad)
            self._page_slots.append((self._current_page, max(pad, (region_w - pw) // 2), max(pad, (region_h - ph) // 2), pw, ph))
        else:
            sp = self._get_visible_spread_pages()
            dims = [(i, *self._page_pixel_size(i, zoom_f)) for i in sp]
            tot_w = sum(w for _, w, _ in dims) + gap * (len(dims) - 1)
            max_h = max(h for _, _, h in dims)
            region_w = max(vw, tot_w + 2 * pad)
            region_h = max(vh, max_h + 2 * pad)
            x = max(pad, (region_w - tot_w) // 2)
            for i, pw, ph in dims:
                self._page_slots.append((i, x, max(pad, (region_h - ph) // 2), pw, ph))
                x += pw + gap

        for p_idx, x, y, pw, ph in self._page_slots:
            bid = self.pdf_canvas.create_rectangle(
                x, y, x + pw, y + ph, fill=palette["paper_bg"], outline=palette["tbl_border"], width=1
            )
            self._canvas_box_ids[p_idx] = bid
        self.pdf_canvas.configure(scrollregion=(0, 0, region_w, region_h))

        if preserve_y_frac is not None and self._layout_mode == "continuous":
            self.pdf_canvas.yview_moveto(max(0.0, min(1.0, float(preserve_y_frac))))
        elif self._layout_mode == "continuous":
            for p_idx, _x, y, _pw, _ph in self._page_slots:
                if p_idx == self._current_page:
                    self.pdf_canvas.yview_moveto(max(0.0, (y - pad) / float(max(1, region_h))))
                    break
        else:
            self.pdf_canvas.yview_moveto(0.0)
        self.pdf_canvas.xview_moveto(0.0)
        self._render_visible_pages()

    def _render_visible_pages(self) -> None:
        """Görünür alandaki PDF sayfalarını tembel olarak çizer ve uzak sayfaların PhotoImage belleğini bırakır."""
        if self._engine is None or not self._page_slots:
            return
        _vw, vh = self._viewport_size()
        top_y = float(self.pdf_canvas.canvasy(0)) - 220.0
        bot_y = float(self.pdf_canvas.canvasy(vh)) + 220.0
        zoom_f = self._zoom_percent / 100.0
        visible: List[int] = []
        probe_y = float(self.pdf_canvas.canvasy(int(vh * 0.2)))
        best_page = self._current_page
        best_dist = float("inf")

        for p_idx, x, y, _pw, ph in self._page_slots:
            if self._layout_mode == "continuous":
                dist = abs(y - probe_y) if not (y <= probe_y <= y + ph) else 0.0
                if dist < best_dist:
                    best_dist = dist
                    best_page = p_idx
            if y + ph >= top_y and y <= bot_y:
                visible.append(p_idx)
                if p_idx not in self._canvas_img_ids:
                    try:
                        pil_img = self._engine.render_page_image(
                            p_idx, zoom=zoom_f, rotation=self._effective_rotation(p_idx), theme_key=self._theme_key
                        )
                        photo = ImageTk.PhotoImage(pil_img, master=self.pdf_canvas)
                        self._canvas_photo_refs[p_idx] = photo
                        self._canvas_img_ids[p_idx] = self.pdf_canvas.create_image(x, y, anchor="nw", image=photo)
                    except Exception:
                        continue

        if self._layout_mode == "continuous" and visible:
            self._current_page = best_page

        for cached_idx in list(self._canvas_img_ids.keys()):
            if abs(cached_idx - self._current_page) > 6 and cached_idx not in visible:
                try:
                    self.pdf_canvas.delete(self._canvas_img_ids.pop(cached_idx))
                except tk.TclError:
                    pass
                self._canvas_photo_refs.pop(cached_idx, None)

        if not self._page_rotations:
            self._engine.prefetch_pages(
                self._current_page, radius=2, zoom=zoom_f, rotation=self._global_rotation, theme_key=self._theme_key
            )
        self._update_status_and_controls()

    def _schedule_visible_render(self) -> None:
        """Kaydırma sırasında görünür sayfa çizimini kısa gecikmeyle tetikler."""
        self._debouncer.schedule("pdf_visible", 25, self._render_visible_pages)

    def _on_canvas_yscroll(self, first, last) -> None:
        """Dikey kaydırma çubuğunu günceller ve görünür sayfaları tembel olarak çizer."""
        self._scroll_y.set(first, last)
        self._schedule_visible_render()

    def _on_scrollbar_y(self, *args) -> None:
        """Kaydırma çubuğu sürüklemesini tuvale iletir."""
        self.pdf_canvas.yview(*args)
        self._schedule_visible_render()

    def _on_canvas_mousewheel(self, event) -> str:
        """Fare tekerleğiyle sürekli modda kaydırır, tek/çift sayfa modunda sayfalar arası geçer."""
        delta = int(getattr(event, "delta", 0) or 0)
        if not delta:
            return "break"
        if self._layout_mode == "continuous":
            step = -max(1, abs(delta) // 120) if delta > 0 else max(1, abs(delta) // 120)
            self.pdf_canvas.yview_scroll(step * 3, "units")
            self._schedule_visible_render()
        elif delta > 0:
            self.prev_page()
        else:
            self.next_page()
        return "break"

    def _on_ctrl_mousewheel(self, event) -> str:
        """Ctrl + Fare Tekerleği ile gecikmeli (debounced) yakınlaştırma yapar."""
        delta = int(getattr(event, "delta", 0) or 0)
        if delta:
            step = self.ZOOM_STEP_PERCENT if delta > 0 else -self.ZOOM_STEP_PERCENT
            self.set_zoom_percent(self._zoom_percent + step, debounce_render=True)
        return "break"

    def _on_canvas_configure(self, _event=None) -> None:
        """Pencere yeniden boyutlandırıldığında sığdırma veya ortalama yerleşimini gecikmeli yeniler."""
        self._debouncer.schedule("pdf_resize", 90, lambda: self._rebuild_page_layout(preserve_page=self._current_page))

    def _update_status_and_controls(self) -> None:
        """Sayfa giriş kutusu, zoom düğmesi, ileri/geri düğmeleri ve alt durum çubuğunu günceller."""
        total = self._page_count
        cur_1 = (self._current_page + 1) if total > 0 else 0
        self.page_total_lbl.configure(text=f"/ {total}")
        self.zoom_reset_btn.configure(text=f"%{self._zoom_percent}")
        try:
            self.page_entry.delete(0, "end")
            self.page_entry.insert(0, str(cur_1))
        except tk.TclError:
            pass
        self.prev_page_btn.configure(state="normal" if self._current_page > 0 else "disabled")
        self.next_page_btn.configure(state="normal" if self._current_page < total - 1 else "disabled")
        if total > 0 and self._current_page < len(self._page_infos):
            info = self._page_infos[self._current_page]
            w_mm, h_mm = (info.height_mm, info.width_mm) if self._effective_rotation(self._current_page) in (90, 270) else (info.width_mm, info.height_mm)
            rot_part = f"  •  {self._effective_rotation(self._current_page)}°" if self._effective_rotation(self._current_page) else ""
            self.page_status_lbl.configure(
                text=f"Sayfa {cur_1} / {total}  •  %{self._zoom_percent}  •  {w_mm:.0f}×{h_mm:.0f} mm ({info.paper_label}){rot_part}"
            )
        else:
            self.page_status_lbl.configure(text="")

    def go_to_page(self, page_num_1based: int) -> bool:
        """Belirtilen 1-tabanlı sayfa numarasına atlar."""
        if self._page_count <= 0:
            return False
        target = max(0, min(self._page_count - 1, int(page_num_1based) - 1))
        self._current_page = target
        if self._layout_mode == "continuous":
            sr = self.pdf_canvas.cget("scrollregion")
            reg_h = float(sr.split()[3]) if sr else 1.0
            for p_idx, _x, y, _pw, _ph in self._page_slots:
                if p_idx == target:
                    self.pdf_canvas.yview_moveto(max(0.0, (y - self._CANVAS_PAD) / max(1.0, reg_h)))
                    try:
                        self.pdf_canvas.update_idletasks()
                    except tk.TclError:
                        pass
                    break
            self._render_visible_pages()
        else:
            self._rebuild_page_layout(preserve_page=target)
        return True

    def next_page(self) -> None:
        """Bir sonraki sayfaya (çift sayfa modunda sonraki sayfa çiftine) geçer."""
        if self._layout_mode == "two_page":
            spreads = compute_pdf_spreads(self._page_count, self._cover_single)
            for idx, sp in enumerate(spreads):
                if self._current_page in sp and idx + 1 < len(spreads):
                    self.go_to_page(spreads[idx + 1][0] + 1)
                    return
            return
        if self._current_page + 1 < self._page_count:
            self.go_to_page(self._current_page + 2)

    def prev_page(self) -> None:
        """Bir önceki sayfaya (çift sayfa modunda önceki sayfa çiftine) geçer."""
        if self._layout_mode == "two_page":
            spreads = compute_pdf_spreads(self._page_count, self._cover_single)
            for idx, sp in enumerate(spreads):
                if self._current_page in sp and idx > 0:
                    self.go_to_page(spreads[idx - 1][0] + 1)
                    return
            return
        if self._current_page > 0:
            self.go_to_page(self._current_page)

    def _on_page_entry_submit(self) -> None:
        """Araç çubuğundaki sayfa numarası girişinden hedef sayfaya gider."""
        try:
            num = int(str(self.page_entry.get() or "").strip())
        except ValueError:
            self._update_status_and_controls()
            return
        self.go_to_page(num)

    def set_layout_mode(self, mode: str) -> None:
        """Sayfa düzenini ('continuous', 'single', 'two_page') değiştirir ve kalıcı kaydeder."""
        if mode not in _LAYOUT_LABELS:
            return
        self._layout_mode = mode
        self._layout_var.set(_LAYOUT_LABELS[mode])
        self._save_setting(PDF_LAYOUT_SETTING_KEY, mode)
        if mode == "two_page":
            self.cover_btn.pack(side="left", padx=(0, 4), pady=7, after=self.layout_combo)
        else:
            self.cover_btn.pack_forget()
        self._rebuild_page_layout(preserve_page=self._current_page)

    def toggle_cover_single(self) -> None:
        """Çift sayfa düzeninde ilk sayfanın tek başına kapak olarak gösterilmesini değiştirir."""
        self._cover_single = not self._cover_single
        self._cover_single_var.set(self._cover_single)
        self.cover_btn.configure(fg_color="#1f538d" if self._cover_single else "#37474f")
        self._save_setting(PDF_COVER_SINGLE_KEY, "1" if self._cover_single else "0")
        if self._layout_mode == "two_page":
            self._rebuild_page_layout(preserve_page=self._current_page)

    def _flush_zoom_render(self) -> None:
        """Gecikmeli zoom işlemi sonrası kayıtlı sayfa ve kaydırma konumunu koruyarak yeniden çizer."""
        anchor = self._pending_zoom_anchor or (self._current_page, float(self.pdf_canvas.yview()[0]))
        self._pending_zoom_anchor = None
        self._rebuild_page_layout(preserve_page=anchor[0], preserve_y_frac=anchor[1])

    def set_zoom_percent(self, target_pct: int, debounce_render: bool = False) -> None:
        """Yakınlaştırma oranını %25–%400 aralığında uygular, kaydeder ve konumu koruyarak çizer."""
        pct = max(self.MIN_ZOOM_PERCENT, min(self.MAX_ZOOM_PERCENT, int(target_pct)))
        self._zoom_mode = "custom"
        self._zoom_percent = pct
        self._save_setting(PDF_ZOOM_SETTING_KEY, pct)
        self.zoom_reset_btn.configure(text=f"%{pct}")
        if debounce_render:
            if self._pending_zoom_anchor is None:
                self._pending_zoom_anchor = (self._current_page, float(self.pdf_canvas.yview()[0]))
            self._debouncer.schedule("pdf_zoom", self.ZOOM_DEBOUNCE_MS, self._flush_zoom_render)
            return
        self._debouncer.cancel("pdf_zoom")
        self._rebuild_page_layout(preserve_page=self._current_page, preserve_y_frac=float(self.pdf_canvas.yview()[0]))

    def zoom_in(self) -> None:
        """Görünümü bir adım (%10) yakınlaştırır."""
        self.set_zoom_percent(self._zoom_percent + self.ZOOM_STEP_PERCENT)

    def zoom_out(self) -> None:
        """Görünümü bir adım (%10) uzaklaştırır."""
        self.set_zoom_percent(self._zoom_percent - self.ZOOM_STEP_PERCENT)

    def reset_zoom(self) -> None:
        """Yakınlaştırmayı %100 gerçek boyut ölçeğine döndürür."""
        self.set_zoom_percent(self.DEFAULT_ZOOM_PERCENT)

    def fit_to_width(self) -> None:
        """Aktif sayfa/çift sayfa genişliğini pencere alanına tam sığdırır."""
        self._zoom_mode = "fit_width"
        self._rebuild_page_layout(preserve_page=self._current_page)

    def fit_to_page(self) -> None:
        """Aktif sayfanın tamamını pencere içine sığdırır."""
        self._zoom_mode = "fit_page"
        self._rebuild_page_layout(preserve_page=self._current_page)

    def rotate_document(self, delta_deg: int = 90) -> None:
        """Tüm belge görünümünü verilen açı kadar (90°/-90°) salt-okunur olarak döndürür."""
        self._global_rotation = (self._global_rotation + int(delta_deg)) % 360
        self._rebuild_page_layout(preserve_page=self._current_page)

    def rotate_current_page(self, delta_deg: int = 90) -> None:
        """Yalnızca aktif sayfanın görünümünü verilen açı kadar salt-okunur olarak döndürür."""
        cur = self._page_rotations.get(self._current_page, 0)
        self._page_rotations[self._current_page] = (cur + int(delta_deg)) % 360
        self._rebuild_page_layout(preserve_page=self._current_page)

    def reset_rotation(self) -> None:
        """Belge ve sayfa bazlı tüm geçici döndürme açılarını 0° değerine sıfırlar."""
        self._global_rotation = 0
        self._page_rotations.clear()
        self._rebuild_page_layout(preserve_page=self._current_page)

    def set_reading_theme(self, theme_key: str) -> None:
        """Okuma temasını ('white', 'sepia', 'dark') değiştirip kalıcı olarak kaydeder."""
        if theme_key not in DOCX_THEMES:
            return
        self._theme_key = theme_key
        self._save_setting(PDF_THEME_SETTING_KEY, theme_key)
        self._rebuild_page_layout(preserve_page=self._current_page, preserve_y_frac=float(self.pdf_canvas.yview()[0]))

    def cycle_reading_theme(self) -> None:
        """Okuma temasını Beyaz Kağıt → Sepya → Gece Modu sırasıyla değiştirir."""
        idx = _THEME_ORDER.index(self._theme_key) if self._theme_key in _THEME_ORDER else 0
        self.set_reading_theme(_THEME_ORDER[(idx + 1) % len(_THEME_ORDER)])
