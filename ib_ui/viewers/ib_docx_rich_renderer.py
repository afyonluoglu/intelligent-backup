"""Zengin biçimli Word (.docx) belgelerini her zaman beyaz kağıt zeminde tk.Text üzerine çizen yüksek performanslı çizici."""

import os
import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Tuple
from PIL import ImageTk

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_parser import (
    DocxRichDocument,
    DocxRichParagraph,
    DocxRichRun,
    DocxRichTable,
)
from ib_ui.explorer.ib_window_utils import safe_after
from ib_ui.viewers.ib_docx_border_helpers import (
    PARAGRAPH_EXTRA_SPACING_PX,
    TABLE_BORDER_THICKNESS_PX,
    get_or_create_border_manager,
    resolve_docx_font_family,
)
from ib_ui.viewers.ib_docx_pagination import (
    emit_docx_page_break,
    maybe_emit_estimated_page_break,
    reset_docx_page_state,
)
from ib_ui.viewers.ib_docx_theme_mixin import (
    adapt_docx_bg_for_theme,
    adapt_docx_fg_for_theme,
    get_docx_theme_palette,
)
from ib_ui.viewers.ib_docx_rich_extras_mixin import DocxRichExtrasMixin
from ib_ui.viewers.ib_docx_rich_table_mixin import DocxRichTableMixin
from ib_ui.viewers.ib_docx_table_grid import highlight_visual_table_search, sync_visual_table_grids

PAPER_BG = "#ffffff"
PAPER_FG = "#111827"
PAPER_MUTED_FG = "#64748b"
INITIAL_SYNC_CHUNK = 120
ASYNC_CHUNK_SIZE = 60


class DocxRichRenderer(DocxRichTableMixin, DocxRichExtrasMixin):
    """DocxRichDocument nesnesini beyaz kağıt görünümü, renkli şeritler, kutu tablolar ve parçalı yüklemeyle çizer."""

    def __init__(
        self,
        owner,
        text_widget,
        docx_path: str = "",
        on_link_click: Optional[Callable[[str], bool]] = None,
        on_link_hover: Optional[Callable[[str], None]] = None,
        on_note_click: Optional[Callable[[str, str, str], None]] = None,
        on_note_hover: Optional[Callable[[str], None]] = None,
        on_rev_hover: Optional[Callable[[str], None]] = None,
    ):
        """Çiziciyi sahip pencere, hedef Text bileşeni, kaynak .docx yolu ve etkileşim geri-çağırımlarıyla başlatır."""
        self.owner = owner
        self.tb = getattr(text_widget, "_textbox", text_widget)
        self.docx_path = docx_path
        self.photo_refs: List[ImageTk.PhotoImage] = []
        self._para_tag_cache: Dict[tuple, str] = {}
        self._run_tag_cache: Dict[tuple, str] = {}
        self._run_tag_orig_pt: Dict[str, float] = {}
        self._toc_entries: List[Tuple[str, int, str]] = []
        self._media_bytes_cache: Dict[str, Optional[bytes]] = {}
        self._media_cache_path: str = str(docx_path or "")
        self._link_tag_urls: Dict[str, str] = {}
        self._link_url_tags: Dict[str, str] = {}
        self._on_link_click = on_link_click
        self._on_link_hover = on_link_hover
        self._note_ref_tags: Dict[Tuple[str, str], str] = {}
        self._note_ref_meta: Dict[str, Tuple[str, str]] = {}
        self._note_marks: Dict[Tuple[str, str], str] = {}
        self._note_previews: Dict[Tuple[str, str], str] = {}
        self._on_note_click = on_note_click
        self._on_note_hover = on_note_hover
        self._rev_tags: Dict[Tuple[str, str, str], str] = {}
        self._rev_tag_meta: Dict[str, Tuple[str, str, str]] = {}
        self._on_rev_hover = on_rev_hover
        self._render_token = 0
        self._base_size = 11
        self._zoom_scale = 1.0
        self._max_img_w = 660
        self._max_images: Optional[int] = None
        self._images_drawn = 0
        self._compact = False
        self._theme_key = "white"
        self._page_state: Dict[str, Any] = {"marks": {}, "num": 1, "just_broke": False}
        self._grid_entries: List[Dict[str, Any]] = []
        self._border_mgr = get_or_create_border_manager(owner, self.tb, fallback_width=self._max_img_w)
        self._border_mgr.register_width_sync_callback(self._sync_table_grids)

    @property
    def page_marks(self) -> Dict[int, str]:
        """Sayfa numaralarını belge içi Tk metin işaretleriyle eşleyen sözlüğü döndürür."""
        return dict(self._page_state.get("marks") or {})

    def clear_media_cache(self) -> None:
        """Bellekte tutulan .docx medya bayt önbelleğini temizler."""
        self._media_bytes_cache.clear()
        self._media_cache_path = str(self.docx_path or "")

    def _get_media_bytes(self, media_path: str) -> Optional[bytes]:
        """Belge içi görsel baytlarını ilk okumada ZIP arşivinden yükleyip sonraki çizimlerde önbellekten döndürür."""
        cur_path = str(self.docx_path or "")
        if cur_path != self._media_cache_path:
            self.clear_media_cache()
        if media_path in self._media_bytes_cache:
            return self._media_bytes_cache[media_path]
        raw = read_docx_media_bytes(self.docx_path, media_path)
        self._media_bytes_cache[media_path] = raw
        return raw

    @property
    def _rule_frames(self):
        """Ortak kenarlık yöneticisindeki yatay çerçeve çizgilerini döndürür."""
        return self._border_mgr._rule_frames

    @property
    def _side_borders(self):
        """Ortak kenarlık yöneticisindeki dikey sol/sağ çerçeve çizgilerini döndürür."""
        return self._border_mgr._side_borders

    def cancel(self) -> None:
        """Devam eden arka plan parçalı çizim döngüsünü ve kenarlık zamanlayıcısını iptal eder."""
        self._render_token += 1
        self._border_mgr.cancel()

    def _reset_caches(
        self,
        base_size: int,
        max_img_w: int,
        max_images: Optional[int] = None,
        compact: bool = False,
        zoom_scale: float = 1.0,
        theme_key: str = "white",
    ) -> None:
        """Yazı boyutu, yakınlaştırma ölçeği, görsel sınırı ve tema etiketlerini sıfırlar."""
        self._theme_key = str(theme_key or "white").strip().lower()
        pal = get_docx_theme_palette(self._theme_key)
        self._border_mgr._fallback_width = max(120, int(max_img_w))
        for entry in list(getattr(self, "_grid_entries", ()) or ()):
            fr = entry.get("frame")
            if fr is not None:
                try:
                    if fr.winfo_exists():
                        fr.destroy()
                except tk.TclError:
                    pass
        self._grid_entries = []
        self._border_mgr.clear()
        self._base_size = max(9, min(22, int(base_size)))
        self._zoom_scale = max(0.5, min(3.0, float(zoom_scale or 1.0)))
        self._max_img_w = max(120, int(max_img_w))
        self._max_images = int(max_images) if (max_images is not None and int(max_images) >= 0) else None
        self._images_drawn = 0
        self._compact = bool(compact)
        self.photo_refs = []
        self._para_tag_cache = {}
        self._run_tag_cache = {}
        self._run_tag_orig_pt = {}
        self._toc_entries = []
        for old_tag in list(self._link_tag_urls):
            try:
                self.tb.tag_delete(old_tag)
            except tk.TclError:
                pass
        self._link_tag_urls = {}
        self._link_url_tags = {}
        for old_nref in list(self._note_ref_meta):
            try:
                self.tb.tag_delete(old_nref)
            except tk.TclError:
                pass
        self._note_ref_tags = {}
        self._note_ref_meta = {}
        self._note_marks = {}
        self._note_previews = {}
        for old_rev in list(self._rev_tag_meta):
            try:
                self.tb.tag_delete(old_rev)
            except tk.TclError:
                pass
        self._rev_tags = {}
        self._rev_tag_meta = {}
        eff_base = max(6, min(72, int(round(self._base_size * self._zoom_scale))))
        eff_aux = max(6, min(64, int(round(max(9, self._base_size - 1) * self._zoom_scale))))
        self.tb.tag_configure("rich_aux_hdr", foreground=pal["aux_hdr_fg"], font=("Segoe UI", eff_base + 1, "bold"), spacing1=12, spacing3=4)
        self.tb.tag_configure("rich_aux_badge", foreground=pal["aux_badge_fg"], font=("Segoe UI", eff_aux, "bold"))
        self.tb.tag_configure("rich_aux_body", foreground=pal["aux_body_fg"], font=("Segoe UI", eff_aux), spacing1=1, spacing3=3)
        self.tb.tag_configure("rich_img_cap", foreground=pal["muted_fg"], font=("Segoe UI", eff_aux, "italic"), spacing1=2, spacing3=6)
        self.tb.tag_configure("rich_err_note", foreground=pal["err_fg"], background=pal["err_bg"], font=("Segoe UI", eff_base, "bold"), spacing1=8, spacing3=8)
        self.tb.tag_configure("search_match", background=pal["search_match_bg"], foreground=pal["search_match_fg"])
        self.tb.tag_configure("search_active", background=pal["search_active_bg"], foreground=pal["search_active_fg"])
        self.tb.tag_configure("search_current", background=pal["search_active_bg"], foreground=pal["search_active_fg"])
        self.tb.tag_configure("rich_page_sep", foreground=pal["muted_fg"], background=pal["tbl_hdr_bg"], justify="center", font=("Segoe UI", eff_aux, "bold"), spacing1=10, spacing3=10)
        self.tb.tag_configure("docx_tbl_shadow", elide=True)
        self._page_state = {"marks": {}, "num": 1, "just_broke": False}

    def _sync_table_grids(self, base_w: int = 0) -> None:
        """Gömülü çok sütunlu görsel tablo ızgaralarının genişlik ve satır yüksekliğini eşitler."""
        eff_w = int(base_w or 0) or self._border_mgr.calc_rule_width(0, 0)
        sync_visual_table_grids(self._grid_entries, eff_w)

    def highlight_grid_search(self, query: str, **opts) -> None:
        """Görsel tablo hücreleri içindeki arama eşleşmelerini aktif tema paletiyle vurgular."""
        pal = get_docx_theme_palette(self._theme_key)
        highlight_visual_table_search(
            self._grid_entries,
            query,
            match_bg=pal["search_match_bg"],
            match_fg=pal["search_match_fg"],
            **opts,
        )

    def _pick_font_family(self, raw_family: str) -> str:
        """Belgeden gelen yazı tipini sistemde kurulu gerçek fontla veya uyumlu yedeğiyle eşleştirir."""
        return resolve_docx_font_family(raw_family, widget=self.tb)

    def _scaled_border_px(self, raw_px: int, default_px: int) -> int:
        """Word kenarlık kalınlığını (veya varsayılan değeri) aktif yakınlaştırma oranıyla ölçekler."""
        base = raw_px if raw_px > 0 else default_px
        return max(1, min(12, int(round(base * self._zoom_scale))))

    def _get_para_tag(
        self,
        justify: str,
        lmargin1: int,
        lmargin2: int,
        rmargin: int,
        sp1: int,
        sp3: int,
        bg_hex: str,
        tabs: Tuple[Any, ...] = (),
    ) -> str:
        """Paragraf hizalama, girinti, boşluk, tab durakları ve arka plan dolgusunu önbellekli tag olarak döndürür."""
        bg_hex = adapt_docx_bg_for_theme(bg_hex, self._theme_key)
        tabs_key = tuple(str(t) if isinstance(t, str) else int(t) for t in (tabs or ()))
        key = (justify, lmargin1, lmargin2, rmargin, sp1, sp3, bg_hex, tabs_key)
        if key in self._para_tag_cache:
            return self._para_tag_cache[key]
        tag_name = f"rp_{len(self._para_tag_cache)}"
        cfg: dict = {
            "justify": justify if justify in ("left", "center", "right") else "left",
            "lmargin1": lmargin1,
            "lmargin2": lmargin2,
            "rmargin": rmargin,
            "spacing1": sp1,
            "spacing3": sp3,
        }
        if bg_hex:
            cfg["background"] = bg_hex
        if tabs_key:
            cfg["tabs"] = tabs_key
        self.tb.tag_configure(tag_name, **cfg)
        self._para_tag_cache[key] = tag_name
        return tag_name

    def _get_run_tag(self, run: DocxRichRun, heading_level: int = 0, is_visual_heading: bool = False, base_bg: str = "") -> str:
        """Tek bir metin parçasının font, boyut, kalın/italik/alt çizgi ve renk/vurgu tag'ini döndürür."""
        scale = (self._base_size / 11.0) * self._zoom_scale
        if run.font_size_pt > 0:
            orig_pt = float(run.font_size_pt)
            eff_sz = max(6, min(72, int(round(run.font_size_pt * scale))))
        elif heading_level == 1:
            orig_pt = 17.0
            eff_sz = max(6, min(72, int(round((self._base_size + 6) * self._zoom_scale))))
        elif heading_level == 2:
            orig_pt = 15.0
            eff_sz = max(6, min(72, int(round((self._base_size + 4) * self._zoom_scale))))
        elif heading_level >= 3:
            orig_pt = 13.0
            eff_sz = max(6, min(72, int(round((self._base_size + 2) * self._zoom_scale))))
        elif is_visual_heading:
            orig_pt = 14.0
            eff_sz = max(6, min(72, int(round((self._base_size + 3) * self._zoom_scale))))
        else:
            orig_pt = 11.0
            eff_sz = max(6, min(72, int(round(self._base_size * self._zoom_scale))))

        vert_align = str(getattr(run, "vert_align", "") or "").strip().lower()
        offset_px = 0
        if vert_align in ("superscript", "subscript"):
            eff_sz = max(6, int(round(eff_sz * 0.72)))
            offset_px = max(3, int(round(eff_sz * 0.45))) if vert_align == "superscript" else -max(2, int(round(eff_sz * 0.30)))

        fam = self._pick_font_family(run.font_family)
        is_note_ref = bool(getattr(run, "note_ref_kind", ""))
        rev_type = str(getattr(run, "rev_type", "") or "").strip().lower()
        bold = bool(run.bold or heading_level > 0 or is_visual_heading or is_note_ref)
        italic = bool(run.italic)
        underline = bool(run.underline or run.hyperlink_url or is_note_ref or rev_type == "ins")
        strike = bool(run.strike or rev_type == "del")
        pal = get_docx_theme_palette(self._theme_key)
        raw_bg = run.highlight_hex or base_bg
        bg = adapt_docx_bg_for_theme(raw_bg, self._theme_key)
        if rev_type == "ins":
            fg = "#4ade80" if self._theme_key == "dark" else "#15803d"
            bg = "#14532d" if self._theme_key == "dark" else "#dcfce7"
        elif rev_type == "del":
            fg = "#f87171" if self._theme_key == "dark" else "#b91c1c"
            bg = "#7f1d1d" if self._theme_key == "dark" else "#fee2e2"
        elif run.color_hex:
            fg = adapt_docx_fg_for_theme(run.color_hex, self._theme_key, bg_hex=bg)
        else:
            fg = pal["link_fg"] if (run.hyperlink_url or is_note_ref) else pal["paper_fg"]

        key = (fam, eff_sz, orig_pt, bold, italic, underline, strike, fg, bg, offset_px)
        if key in self._run_tag_cache:
            return self._run_tag_cache[key]

        tag_name = f"rr_{len(self._run_tag_cache)}"
        styles = []
        if bold:
            styles.append("bold")
        if italic:
            styles.append("italic")
        if underline:
            styles.append("underline")
        if strike:
            styles.append("overstrike")
        font_spec = (fam, eff_sz, " ".join(styles)) if styles else (fam, eff_sz)
        cfg: dict = {"font": font_spec, "foreground": fg}
        if bg:
            cfg["background"] = bg
        if offset_px != 0:
            cfg["offset"] = offset_px
        self.tb.tag_configure(tag_name, **cfg)
        self.tb.tag_raise(tag_name)
        self._raise_search_tags()
        self._run_tag_cache[key] = tag_name
        self._run_tag_orig_pt[tag_name] = orig_pt
        return tag_name

    def _build_run_tags(self, p_tag: str, r_tag: str, run: DocxRichRun) -> Tuple[str, ...]:
        """Paragraf, run, varsa köprü ve varsa dipnot/sonnot etiketlerini tek demette toplar."""
        extra: List[str] = []
        if run.hyperlink_url:
            l_tag = self._get_link_tag(run.hyperlink_url)
            if l_tag:
                extra.append(l_tag)
        if getattr(run, "note_ref_kind", "") and getattr(run, "note_ref_id", ""):
            n_tag = self._get_note_ref_tag(run.note_ref_kind, run.note_ref_id)
            if n_tag:
                extra.append(n_tag)
        if getattr(run, "rev_type", ""):
            rv_tag = self._get_rev_tag(run.rev_type, getattr(run, "rev_author", ""), getattr(run, "rev_date", ""))
            if rv_tag:
                extra.append(rv_tag)
        return (p_tag, r_tag, *extra) if extra else (p_tag, r_tag)

    def _raise_search_tags(self) -> None:
        """Arama vurgulama etiketlerinin her zaman metin ve hücre arka planı üzerinde görünmesini sağlar."""
        for st in ("search_match", "search_active", "search_current"):
            try:
                self.tb.tag_raise(st)
            except tk.TclError:
                pass

    def _insert_rule_line(
        self,
        color_hex: str,
        lmargin: int = 0,
        rmargin: int = 0,
        sp1: int = 2,
        sp3: int = 4,
        thickness_px: Optional[int] = None,
        align: str = "center",
    ) -> None:
        """Ortak kenarlık yöneticisi üzerinden tam genişlikte net piksel kalınlıklı yatay çizgi ekler."""
        pal = get_docx_theme_palette(self._theme_key)
        eff_clr = adapt_docx_fg_for_theme(color_hex, self._theme_key, bg_hex=pal["paper_bg"]) if color_hex else color_hex
        self._border_mgr.insert_rule_line(
            eff_clr or color_hex,
            lmargin=lmargin,
            rmargin=rmargin,
            sp1=sp1,
            sp3=sp3,
            thickness_px=thickness_px,
            align=align,
        )

    def _render_paragraph(
        self,
        para: DocxRichParagraph,
        elem_idx: int,
        box_bg: str = "",
        extra_left: int = 0,
        extra_right: int = 0,
        record_toc: bool = True,
        allow_page_breaks: bool = True,
    ) -> None:
        """Tek bir zengin paragrafı arka plan dolgusu, listeler, inline görseller ve alt kenarlıkla çizer."""
        is_empty_para = (
            not para.plain_text
            and not para.page_break_before
            and not getattr(para, "page_break_after", False)
            and not any(r.image_media_path or r.is_page_break for r in para.runs)
        )
        if is_empty_para:
            eff_bg = box_bg or para.bg_hex
            sp1 = max(0, int(round(para.space_before_px * self._zoom_scale)))
            sp3 = max(0, int(round(para.space_after_px * self._zoom_scale)))
            p_tag = self._get_para_tag("left", extra_left, extra_left, extra_right, sp1, sp3, eff_bg)
            blank_run_tag = self._get_run_tag(DocxRichRun(), base_bg=eff_bg)
            br_count = sum(r.text.count("\n") for r in para.runs)
            self.tb.insert("end", "\n" * max(1, br_count), (p_tag, blank_run_tag))
            if para.border_bottom_hex:
                b_px = self._scaled_border_px(para.border_bottom_px, TABLE_BORDER_THICKNESS_PX)
                self._insert_rule_line(para.border_bottom_hex, lmargin=extra_left, rmargin=extra_right, sp1=0, sp3=4, thickness_px=b_px, align="top")
            return

        if allow_page_breaks and para.page_break_before:
            emit_docx_page_break(self.tb, self._page_state, self._compact)
        is_toc_heading = record_toc and (para.heading_level > 0 or para.is_visual_heading) and bool(para.plain_text)
        h_start = ""
        if is_toc_heading:
            h_start = self.tb.index("end-1c")
            mark_name = f"toc_h_{elem_idx}"
            self.tb.mark_set(mark_name, h_start)
            self.tb.mark_gravity(mark_name, "left")
            lvl = max(1, min(6, para.heading_level or 2))
            indent = "  " * (lvl - 1)
            self._toc_entries.append((f"{indent}{para.plain_text[:72]}", lvl, mark_name))

        eff_bg = para.bg_hex or box_bg
        base_left = extra_left + max(0, int(round(para.indent_left_px * self._zoom_scale)))
        lmargin1 = base_left
        lmargin2 = base_left + (int(round(14 * self._zoom_scale)) if para.list_prefix else 0)
        raw_sp1 = para.space_before_px if para.space_before_px > 0 else (6 if is_toc_heading else 0)
        raw_sp3 = (para.space_after_px if para.space_after_px > 0 else (3 if is_toc_heading else 0)) + max(0, int(PARAGRAPH_EXTRA_SPACING_PX))
        sp1 = max(0, int(round(raw_sp1 * self._zoom_scale)))
        sp3 = max(0, int(round(raw_sp3 * self._zoom_scale)))
        p_tag = self._get_para_tag(para.align, lmargin1, lmargin2, extra_right, sp1, sp3, eff_bg)

        if para.list_prefix:
            lead_run = para.runs[0] if para.runs else DocxRichRun()
            pref_run = DocxRichRun(
                text=para.list_prefix,
                bold=lead_run.bold,
                color_hex=lead_run.color_hex,
                font_size_pt=lead_run.font_size_pt,
                font_family=lead_run.font_family,
            )
            r_tag = self._get_run_tag(pref_run, para.heading_level, para.is_visual_heading, eff_bg)
            self.tb.insert("end", para.list_prefix, (p_tag, r_tag))

        ended_with_img_nl = False
        for r in para.runs:
            if r.is_page_break:
                if allow_page_breaks:
                    emit_docx_page_break(self.tb, self._page_state, self._compact)
                continue
            if r.image_media_path:
                if getattr(r, "image_floating", False) and not self._compact and not box_bg:
                    flt_align = str(getattr(r, "image_align", "") or "") or para.align or "right"
                    self._insert_floating_image(
                        r.image_media_path,
                        r.image_w_px,
                        r.image_h_px,
                        align=flt_align,
                        pos_h_px=int(getattr(r, "image_pos_h_px", 0) or 0),
                        pos_v_px=int(getattr(r, "image_pos_v_px", 0) or 0),
                    )
                    ended_with_img_nl = False
                else:
                    img_align = str(getattr(r, "image_align", "") or "") or para.align
                    img_p_tag = (
                        p_tag
                        if img_align == para.align
                        else self._get_para_tag(img_align, lmargin1, lmargin2, extra_right, sp1, sp3, eff_bg)
                    )
                    if img_p_tag != p_tag and not str(self.tb.index("end-1c")).endswith(".0"):
                        self.tb.insert("end", "\n", p_tag)
                    self._insert_inline_image(r.image_media_path, r.image_w_px, r.image_h_px, para_tag=img_p_tag)
                    ended_with_img_nl = True
                self._page_state["just_broke"] = False
            if r.text:
                r_tag = self._get_run_tag(r, para.heading_level, para.is_visual_heading, eff_bg)
                self.tb.insert("end", r.text, self._build_run_tags(p_tag, r_tag, r))
                ended_with_img_nl = False
                self._page_state["just_broke"] = False

        if not para.plain_text and not any(r.image_media_path for r in para.runs):
            return
        if not ended_with_img_nl:
            self.tb.insert("end", "\n", p_tag)
        if is_toc_heading and h_start:
            self.tb.tag_add("docx_scope_heading", h_start, "end-1c")
        if para.border_bottom_hex:
            b_px = self._scaled_border_px(para.border_bottom_px, TABLE_BORDER_THICKNESS_PX)
            self._insert_rule_line(para.border_bottom_hex, lmargin=extra_left, rmargin=extra_right, sp1=0, sp3=4, thickness_px=b_px, align="top")
        if allow_page_breaks and getattr(para, "page_break_after", False):
            emit_docx_page_break(self.tb, self._page_state, self._compact)

    def render(
        self,
        doc: Optional[DocxRichDocument],
        font_size: int = 11,
        max_img_w: int = 660,
        on_toc_update: Optional[Callable[[List[Tuple[str, int, str]]], None]] = None,
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_done: Optional[Callable[[], None]] = None,
        max_elements: Optional[int] = None,
        max_images: Optional[int] = None,
        compact: bool = False,
        zoom_scale: float = 1.0,
        theme_key: str = "white",
    ) -> None:
        """Zengin belgeyi aktif okuma temasına göre ilk parçada anında, kalan bloklarda parçalı çizer."""
        self.cancel()
        token = self._render_token
        self._reset_caches(font_size, max_img_w, max_images=max_images, compact=compact, zoom_scale=zoom_scale, theme_key=theme_key)
        self.tb.configure(state="normal")
        self.tb.delete("1.0", "end")

        if doc is None:
            self.tb.configure(state="disabled")
            if on_toc_update:
                on_toc_update([])
            if on_done:
                on_done()
            return
        if doc.error:
            self.tb.insert("end", f"⚠️ {doc.error}\n", "rich_err_note")
            self.tb.configure(state="disabled")
            if on_toc_update:
                on_toc_update([])
            if on_done:
                on_done()
            return

        elements = list(doc.elements or [])
        truncated_cnt = int(getattr(doc, "truncated_elements", 0) or 0)
        if max_elements is not None and int(max_elements) > 0 and len(elements) > int(max_elements):
            truncated_cnt += len(elements) - int(max_elements)
            elements = elements[: int(max_elements)]
        total = len(elements)
        self._build_note_previews(doc)
        meta = getattr(doc, "metadata", None)
        meta_pages = int(getattr(meta, "pages", 0) or 0)
        page_w_px = int(getattr(meta, "page_body_w_px", 602) or 602)
        page_h_px = int(getattr(meta, "page_body_h_px", 930) or 930)
        reset_docx_page_state(self.tb, self._page_state, elements=elements, meta_pages=meta_pages, compact=compact, page_w_px=page_w_px, page_h_px=page_h_px)
        first_end = min(total, INITIAL_SYNC_CHUNK)
        self._draw_slice(elements, 0, first_end)

        if first_end >= total:
            self._render_tail(doc, truncated_cnt=truncated_cnt)
            self._raise_search_tags()
            self.tb.tag_raise("sel")
            self.tb.configure(state="disabled")
            self._border_mgr.schedule_sync(20)
            if on_toc_update:
                on_toc_update(list(self._toc_entries))
            if on_done:
                on_done()
            return

        self.tb.configure(state="disabled")
        if on_toc_update:
            on_toc_update(list(self._toc_entries))
        if on_progress:
            on_progress(first_end, total)

        def _pump(start_idx: int) -> None:
            if token != self._render_token:
                return
            try:
                if not self.tb.winfo_exists():
                    return
            except tk.TclError:
                return
            end_idx = min(total, start_idx + ASYNC_CHUNK_SIZE)
            self.tb.configure(state="normal")
            self._draw_slice(elements, start_idx, end_idx)
            finished = end_idx >= total
            if finished:
                self._render_tail(doc, truncated_cnt=truncated_cnt)
            self._raise_search_tags()
            self.tb.tag_raise("sel")
            self.tb.configure(state="disabled")
            if on_toc_update:
                on_toc_update(list(self._toc_entries))
            if finished:
                self._border_mgr.schedule_sync(20)
                if on_done:
                    on_done()
            else:
                if on_progress:
                    on_progress(end_idx, total)
                safe_after(self.owner, 10, _pump, end_idx)

        safe_after(self.owner, 10, _pump, first_end)

    def _draw_slice(self, elements: List, start_idx: int, end_idx: int) -> None:
        """Belirtilen aralıktaki paragraf ve tablo öğelerini sırayla metin bileşenine yazar."""
        for idx in range(start_idx, end_idx):
            maybe_emit_estimated_page_break(self.tb, self._page_state, idx, self._compact)
            el = elements[idx]
            if isinstance(el, DocxRichParagraph):
                self._render_paragraph(el, idx + 1)
            elif isinstance(el, DocxRichTable):
                self._render_table(el, idx + 1)
