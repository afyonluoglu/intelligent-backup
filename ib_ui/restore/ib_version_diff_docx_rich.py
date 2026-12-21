"""Karşılaştırma penceresi için her zaman beyaz kağıt zeminde zengin Word (.docx) Yan Yana ve Birleşik fark çizicisi."""

import io
import tkinter as tk
from typing import Callable, Dict, List, Optional, Tuple
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_parser import read_docx_media_bytes
from ib_core.ib_docx_rich_diff import DocxRichDiffResult, DocxRichDiffRow, RichDiffItem
from ib_core.ib_docx_rich_parser import DocxRichRun
from ib_ui.viewers.ib_docx_border_helpers import PARAGRAPH_EXTRA_SPACING_PX
from ib_ui.restore.ib_version_diff_docx_rich_styles import (
    COLLAPSED_BG,
    COLLAPSED_FG,
    CTX_HINT_BG,
    CTX_HINT_FG,
    DESK_BG,
    DIFF_DEL_BADGE_FG,
    DIFF_DEL_ROW_BG,
    DIFF_INS_BADGE_FG,
    DIFF_INS_ROW_BG,
    DIFF_PAD_BG,
    DIFF_PAD_FG,
    DIFF_WORD_DEL_BG,
    DIFF_WORD_DEL_FG,
    DIFF_WORD_INS_BG,
    DIFF_WORD_INS_FG,
    PAPER_BG,
    PAPER_BORDER_FG,
    PAPER_FG,
    PAPER_MUTED_FG,
    SELECT_BG,
    SELECT_FG,
    clamp_diff_font_size,
    estimate_visual_lines,
    get_para_tag,
    get_run_tag,
    get_word_diff_tag,
    init_diff_widget_state,
    insert_rule_line,
    iter_filtered_rich_rows,
    slice_runs_with_spans,
)


class DocxRichDiffRenderer:
    """Zengin Word karşılaştırmalarını koyu çerçeve içinde beyaz kağıt zeminle tk.Text'e çizer."""

    def __init__(self, owner):
        """Çiziciyi sahip pencere ve görsel/etiket önbellekleriyle başlatır."""
        self.owner = owner
        self.photo_refs: List[ImageTk.PhotoImage] = []
        self._base_size = 11
        self._widget_caches: Dict[int, dict] = {}

    def create_side_by_side_widgets(
        self,
        parent_frame,
        font_size: int = 11,
        on_zoom: Optional[Callable[[int], None]] = None,
    ) -> Tuple[tk.Frame, tk.Text, tk.Text]:
        """Yan yana beyaz kağıt metin panellerini, senkron kaydırmayı ve Ctrl+Scroll zoom'u kurar."""
        sz = clamp_diff_font_size(font_size)
        body = tk.Frame(parent_frame, bg=DESK_BG)
        body.pack(fill="both", expand=True)

        scroll_y = tk.Scrollbar(body, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        txt_opts = {
            "bg": PAPER_BG,
            "fg": PAPER_FG,
            "selectbackground": SELECT_BG,
            "selectforeground": SELECT_FG,
            "inactiveselectbackground": SELECT_BG,
            "insertbackground": PAPER_FG,
            "font": ("Segoe UI", sz),
            "wrap": "word",
            "relief": "flat",
            "bd": 0,
            "highlightthickness": 1,
            "highlightbackground": "#475569",
            "padx": 16,
            "pady": 12,
        }
        left_txt = tk.Text(body, **txt_opts)
        right_txt = tk.Text(body, **txt_opts)
        left_txt.pack(side="left", fill="both", expand=True, padx=(4, 2), pady=4)
        right_txt.pack(side="left", fill="both", expand=True, padx=(2, 4), pady=4)

        syncing = [False]

        def _sync_scroll(*args):
            left_txt.yview(*args)
            right_txt.yview(*args)

        def _on_left_yscroll(first, last):
            scroll_y.set(first, last)
            if not syncing[0]:
                syncing[0] = True
                try:
                    right_txt.yview_moveto(first)
                finally:
                    syncing[0] = False

        def _on_right_yscroll(first, last):
            scroll_y.set(first, last)
            if not syncing[0]:
                syncing[0] = True
                try:
                    left_txt.yview_moveto(first)
                finally:
                    syncing[0] = False

        def _on_mousewheel(event):
            if getattr(event, "state", 0) & 0x0004:
                return None
            delta = -1 * (event.delta // 120) if event.delta else 0
            if delta:
                left_txt.yview_scroll(delta, "units")
                right_txt.yview_scroll(delta, "units")
            return "break"

        scroll_y.config(command=_sync_scroll)
        left_txt.config(yscrollcommand=_on_left_yscroll)
        right_txt.config(yscrollcommand=_on_right_yscroll)
        left_txt.bind("<MouseWheel>", _on_mousewheel)
        right_txt.bind("<MouseWheel>", _on_mousewheel)
        self._bind_zoom_events(left_txt, on_zoom)
        self._bind_zoom_events(right_txt, on_zoom)
        return body, left_txt, right_txt

    def create_unified_widget(
        self,
        parent_frame,
        font_size: int = 11,
        on_zoom: Optional[Callable[[int], None]] = None,
    ) -> Tuple[tk.Frame, tk.Text]:
        """Birleşik beyaz kağıt metin panelini, dikey kaydırmayı ve Ctrl+Scroll zoom'u kurar."""
        sz = clamp_diff_font_size(font_size)
        body = tk.Frame(parent_frame, bg=DESK_BG)
        body.pack(fill="both", expand=True)

        scroll_y = tk.Scrollbar(body, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        txt = tk.Text(
            body,
            bg=PAPER_BG,
            fg=PAPER_FG,
            selectbackground=SELECT_BG,
            selectforeground=SELECT_FG,
            inactiveselectbackground=SELECT_BG,
            insertbackground=PAPER_FG,
            font=("Segoe UI", sz),
            wrap="word",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground="#475569",
            padx=20,
            pady=12,
            yscrollcommand=scroll_y.set,
        )
        txt.pack(side="left", fill="both", expand=True, padx=4, pady=4)
        scroll_y.config(command=txt.yview)
        self._bind_zoom_events(txt, on_zoom)
        return body, txt

    def _bind_zoom_events(self, widget: tk.Text, on_zoom: Optional[Callable[[int], None]]) -> None:
        """Ctrl+Fare tekerleği ve Ctrl+/-/0 yakınlaştırma kısayollarını metin paneline bağlar."""
        if on_zoom is None:
            return
        widget.bind("<Control-MouseWheel>", lambda e: self._handle_zoom_event(e, on_zoom))
        widget.bind("<Control-plus>", lambda _e: (on_zoom(1), "break")[1])
        widget.bind("<Control-equal>", lambda _e: (on_zoom(1), "break")[1])
        widget.bind("<Control-minus>", lambda _e: (on_zoom(-1), "break")[1])
        widget.bind("<Control-0>", lambda _e: (on_zoom(0), "break")[1])

    @staticmethod
    def _handle_zoom_event(event, on_zoom: Optional[Callable[[int], None]]):
        """Fare tekerleği yönüne göre yazı boyutu büyütme veya küçültme geri çağrısını tetikler."""
        delta = getattr(event, "delta", 0)
        if on_zoom is not None and delta:
            on_zoom(1 if delta > 0 else -1)
        return "break"

    def _init_widget(self, tb: tk.Text, font_size: int) -> dict:
        """Hedef tk.Text bileşeninin stil ve önbelleklerini hazırlayıp widget haritasına kaydeder."""
        base_sz, cache = init_diff_widget_state(tb, font_size, owner=self.owner)
        self._base_size = base_sz
        self._widget_caches[id(tb)] = cache
        return cache

    def _insert_blank_lines(self, tb: tk.Text, cache: dict, count: int, bg_hex: str = "") -> None:
        """Word'de ENTER ile bırakılan boş satır aralarını aktif yazı boyutuna göre ölçekli biçimde çizer."""
        if count <= 0:
            return
        p_tag = get_para_tag(tb, cache, "left", 0, 0, 0, 0, 0, bg_hex)
        r_tag = get_run_tag(tb, cache, DocxRichRun(), self._base_size, base_bg=bg_hex)
        tb.insert("end", "\n" * count, (p_tag, r_tag))

    def _insert_inline_image(
        self,
        tb: tk.Text,
        docx_path: str,
        media_path: str,
        target_w: int = 0,
        max_w: int = 380,
    ) -> bool:
        """Belge içi görseli kaynak .docx arşivinden okuyup uygun ölçekle satıra yerleştirir."""
        if not docx_path or not media_path:
            return False
        raw = read_docx_media_bytes(docx_path, media_path)
        if not raw:
            return False
        try:
            with Image.open(io.BytesIO(raw)) as pil_img:
                pil_img = ImageOps.exif_transpose(pil_img)
                ow, oh = pil_img.size
                scale = self._base_size / 11.0
                des_w = int(target_w * scale) if target_w > 0 else ow
                final_w = max_w if (des_w > max_w or (target_w <= 0 and ow > max_w)) else max(24, des_w)
                final_h = max(16, int(oh * (final_w / max(1, ow))))
                if final_w != ow or final_h != oh:
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                    resized = pil_img.resize((final_w, final_h), resample)
                else:
                    resized = pil_img.copy()
            if resized.mode not in ("RGB", "RGBA", "L", "1"):
                resized = resized.convert("RGBA")
            photo = ImageTk.PhotoImage(resized, master=tb)
            self.photo_refs.append(photo)
            tb.image_create("end", image=photo)
            tb.insert("end", "\n")
            return True
        except Exception:
            return False

    def _insert_rich_item(
        self,
        tb: tk.Text,
        cache: dict,
        item: RichDiffItem,
        row_mode: str = "equal",
        word_spans: Optional[List[Tuple[int, int]]] = None,
        mark_name: Optional[str] = None,
        badge_text: str = "",
        docx_path: str = "",
        max_img_w: int = 380,
        monochrome_text: bool = False,
    ) -> None:
        """Tek bir zengin paragrafı/kutu maddesini belge renkleri vs. diff vurgusu önceliğiyle çizer."""
        if mark_name:
            tb.mark_set(mark_name, "end-1c")
            tb.mark_gravity(mark_name, "left")

        para = item.paragraph
        mgr = cache.get("border_mgr")
        has_exp = bool(item.box_has_explicit_borders)
        if monochrome_text:
            top_clr = PAPER_BORDER_FG if (item.box_border_top or not has_exp) else ""
            bot_clr = PAPER_BORDER_FG if (item.box_border_bottom or not has_exp) else ""
            left_clr = PAPER_BORDER_FG if item.box_border_left else ""
            right_clr = PAPER_BORDER_FG if item.box_border_right else ""
        else:
            top_clr = item.box_border_top or ("" if has_exp else (item.box_border or PAPER_BORDER_FG))
            bot_clr = item.box_border_bottom or ("" if has_exp else (item.box_border or PAPER_BORDER_FG))
            left_clr = item.box_border_left
            right_clr = item.box_border_right

        if item.is_box_start:
            if top_clr:
                insert_rule_line(
                    tb, cache, top_clr, lmargin=0, rmargin=0, sp1=4, sp3=0,
                    thickness_px=(item.box_border_top_px or None), align="bottom",
                )
            if mgr is not None and (left_clr or right_clr):
                cache["active_side_span"] = (
                    mgr.begin_side_border_span(),
                    left_clr,
                    right_clr,
                    item.box_border_left_px or None,
                    item.box_border_right_px or None,
                )

        single_item_span = False
        if mgr is not None and not item.is_box_start and (left_clr or right_clr) and not cache.get("active_side_span"):
            cache["active_side_span"] = (
                mgr.begin_side_border_span(),
                left_clr,
                right_clr,
                item.box_border_left_px or None,
                item.box_border_right_px or None,
            )
            single_item_span = True

        is_diff = row_mode != "equal"
        is_del_side = row_mode in ("delete", "replace_old")
        sem_row_map = {
            "equal": "diff_row_equal",
            "delete": "diff_row_del",
            "insert": "diff_row_ins",
            "replace_old": "diff_row_rep_old",
            "replace_new": "diff_row_rep_new",
        }
        sem_row_tag = sem_row_map.get(row_mode, "diff_row_equal")

        if row_mode == "equal":
            if monochrome_text:
                eff_bg = ""
            else:
                box_default = "#f8fafc" if item.is_single_col_box else ""
                eff_bg = para.bg_hex or item.box_bg or box_default
        elif is_del_side:
            eff_bg = DIFF_DEL_ROW_BG
        else:
            eff_bg = DIFF_INS_ROW_BG

        extra_left = 18 if item.in_table else 6
        extra_right = 18 if item.in_table else 6
        base_left = extra_left + max(0, para.indent_left_px)
        lmargin2 = base_left + (14 if para.list_prefix else 0)
        is_hdr = para.heading_level > 0 or para.is_visual_heading
        sp1 = max(0, para.space_before_px if para.space_before_px > 0 else (6 if is_hdr else 0))
        sp3 = max(0, (para.space_after_px if para.space_after_px > 0 else (3 if is_hdr else 0)) + max(0, int(PARAGRAPH_EXTRA_SPACING_PX)))
        p_tag = get_para_tag(tb, cache, para.align, base_left, lmargin2, extra_right, sp1, sp3, eff_bg)

        if badge_text:
            badge_tag = "diff_badge_del" if is_del_side else "diff_badge_ins"
            tb.insert("end", badge_text, (p_tag, sem_row_tag, badge_tag))

        if item.aux_kind and item.section_label:
            tb.insert("end", f"[{item.section_label}] ", (p_tag, sem_row_tag, "diff_aux_badge"))
        elif item.in_table and not item.is_single_col_box and item.col_count > 1:
            tb.insert("end", f"[S{item.row_index}·K{item.col_index}] ", (p_tag, sem_row_tag, "diff_cell_meta"))

        if para.list_prefix:
            lead = para.runs[0] if para.runs else DocxRichRun()
            pref_run = DocxRichRun(
                text=para.list_prefix,
                bold=lead.bold,
                color_hex=lead.color_hex,
                font_size_pt=lead.font_size_pt,
                font_family=lead.font_family,
            )
            r_tag = get_run_tag(
                tb, cache, pref_run, self._base_size, para.heading_level, para.is_visual_heading,
                base_bg=eff_bg, suppress_highlight=is_diff, monochrome_text=monochrome_text,
            )
            tb.insert("end", para.list_prefix, (p_tag, sem_row_tag, r_tag))

        word_mode = "del" if is_del_side else "ins"
        sem_word_tag = "diff_word_del" if is_del_side else "diff_word_ins"
        for run, sub_text, is_changed in slice_runs_with_spans(para.runs, word_spans or []):
            if run.image_media_path:
                self._insert_inline_image(tb, docx_path, run.image_media_path, run.image_w_px, max_w=max_img_w)
            if not sub_text:
                continue
            if is_changed and is_diff:
                dw_tag = get_word_diff_tag(
                    tb, cache, run, word_mode, self._base_size, para.heading_level, para.is_visual_heading,
                )
                tb.insert("end", sub_text, (p_tag, sem_row_tag, sem_word_tag, dw_tag))
            else:
                r_tag = get_run_tag(
                    tb, cache, run, self._base_size, para.heading_level, para.is_visual_heading,
                    base_bg=eff_bg, suppress_highlight=is_diff, monochrome_text=monochrome_text,
                )
                tb.insert("end", sub_text, (p_tag, sem_row_tag, r_tag))

        tb.insert("end", "\n", (p_tag, sem_row_tag))
        if para.border_bottom_hex:
            b_clr = PAPER_BORDER_FG if monochrome_text else para.border_bottom_hex
            insert_rule_line(
                tb, cache, b_clr, lmargin=extra_left, rmargin=extra_right, sp1=0, sp3=4,
                thickness_px=(para.border_bottom_px or None), align="top",
            )
        if item.is_box_end or single_item_span:
            span_info = cache.get("active_side_span")
            if mgr is not None and span_info:
                s_mark, s_left, s_right, s_lpx, s_rpx = span_info
                mgr.end_side_border_span(s_mark, left_hex=s_left, right_hex=s_right, left_px=s_lpx, right_px=s_rpx)
                cache["active_side_span"] = None
        if item.is_box_end and bot_clr:
            insert_rule_line(
                tb, cache, bot_clr, lmargin=0, rmargin=0, sp1=0, sp3=4,
                thickness_px=(item.box_border_bottom_px or None), align="top",
            )

    def _insert_pad_block(
        self,
        tb: tk.Text,
        opposite_item: Optional[RichDiffItem],
        mark_name: Optional[str] = None,
    ) -> None:
        """Diğer tarafta eklenen veya silinen paragrafın yüksekliğini dengeleyen boşluk bloğu yazar."""
        if mark_name:
            tb.mark_set(mark_name, "end-1c")
            tb.mark_gravity(mark_name, "left")
        lines = estimate_visual_lines(opposite_item)
        tb.insert("end", "   ⋯ (Bu tarafta karşılığı yok)\n", ("diff_row_pad",))
        for _ in range(max(0, lines - 1)):
            tb.insert("end", " \n", ("diff_row_pad",))

    def render_side_by_side(
        self,
        left_txt: tk.Text,
        right_txt: tk.Text,
        diff_result: DocxRichDiffResult,
        font_size: int = 11,
        only_changed: bool = False,
        old_path: str = "",
        new_path: str = "",
        monochrome_text: bool = False,
    ) -> List[Tuple[str, str]]:
        """Zengin fark sonucunu beyaz kağıt iki panelde yan yana çizer ve atlama işaretlerini döndürür."""
        self.photo_refs = []
        left_cache = self._init_widget(left_txt, font_size)
        right_cache = self._init_widget(right_txt, font_size)
        left_txt.configure(state="normal")
        right_txt.configure(state="normal")
        left_txt.delete("1.0", "end")
        right_txt.delete("1.0", "end")

        change_marks: List[Tuple[str, str]] = []
        if only_changed and diff_result.is_identical_content:
            left_txt.insert("end", "✅ İki Word belgesinin içeriği metin olarak birebir aynıdır.\n", "diff_empty_ok")
            right_txt.insert("end", "✅ İki Word belgesinin içeriği metin olarak birebir aynıdır.\n", "diff_empty_ok")
        else:
            chg_seq = 0
            prev_was_row = False
            for item_kind, payload in iter_filtered_rich_rows(diff_result.rows, only_changed=only_changed):
                if item_kind == "collapsed":
                    hint = f"  ⋯ {payload} değişmeyen blok gizlendi ⋯\n\n"
                    left_txt.insert("end", hint, "diff_collapsed")
                    right_txt.insert("end", hint, "diff_collapsed")
                    prev_was_row = False
                    continue
                if item_kind == "ctx_hint":
                    ctx_line = f"  ▦ {payload} (bağlam)\n"
                    left_txt.insert("end", ctx_line, "diff_ctx_hint")
                    right_txt.insert("end", ctx_line, "diff_ctx_hint")
                    prev_was_row = False
                    continue

                row: DocxRichDiffRow = payload  # type: ignore[assignment]
                if prev_was_row or not only_changed:
                    blanks = max(
                        row.old_item.blank_lines_before if row.old_item is not None else 0,
                        row.new_item.blank_lines_before if row.new_item is not None else 0,
                    )
                    if blanks > 0:
                        old_bg = ""
                        if row.old_item is not None and row.old_item.in_table and not row.old_item.is_box_start:
                            if row.op == "equal" and not monochrome_text:
                                old_bg = row.old_item.box_bg or ("#f8fafc" if row.old_item.is_single_col_box else "")
                            elif row.op in ("delete", "replace"):
                                old_bg = DIFF_DEL_ROW_BG
                        new_bg = ""
                        if row.new_item is not None and row.new_item.in_table and not row.new_item.is_box_start:
                            if row.op == "equal" and not monochrome_text:
                                new_bg = row.new_item.box_bg or ("#f8fafc" if row.new_item.is_single_col_box else "")
                            elif row.op in ("insert", "replace"):
                                new_bg = DIFF_INS_ROW_BG
                        self._insert_blank_lines(left_txt, left_cache, blanks, bg_hex=old_bg)
                        self._insert_blank_lines(right_txt, right_cache, blanks, bg_hex=new_bg)
                prev_was_row = True

                if row.op == "equal":
                    if row.old_item is not None:
                        self._insert_rich_item(left_txt, left_cache, row.old_item, "equal", docx_path=old_path, monochrome_text=monochrome_text)
                    if row.new_item is not None:
                        self._insert_rich_item(right_txt, right_cache, row.new_item, "equal", docx_path=new_path, monochrome_text=monochrome_text)
                    continue

                chg_seq += 1
                m_l = f"docx_chg_l_{chg_seq}"
                m_r = f"docx_chg_r_{chg_seq}"
                change_marks.append((m_l, m_r))

                if row.op == "delete" and row.old_item is not None:
                    self._insert_rich_item(left_txt, left_cache, row.old_item, "delete", mark_name=m_l, badge_text="− ", docx_path=old_path, monochrome_text=monochrome_text)
                    self._insert_pad_block(right_txt, row.old_item, mark_name=m_r)
                elif row.op == "insert" and row.new_item is not None:
                    self._insert_pad_block(left_txt, row.new_item, mark_name=m_l)
                    self._insert_rich_item(right_txt, right_cache, row.new_item, "insert", mark_name=m_r, badge_text="+ ", docx_path=new_path, monochrome_text=monochrome_text)
                else:
                    if row.old_item is not None:
                        self._insert_rich_item(
                            left_txt, left_cache, row.old_item, "replace_old",
                            word_spans=row.old_word_spans, mark_name=m_l, badge_text="~ ", docx_path=old_path, monochrome_text=monochrome_text,
                        )
                    else:
                        self._insert_pad_block(left_txt, row.new_item, mark_name=m_l)
                    if row.new_item is not None:
                        self._insert_rich_item(
                            right_txt, right_cache, row.new_item, "replace_new",
                            word_spans=row.new_word_spans, mark_name=m_r, badge_text="~ ", docx_path=new_path, monochrome_text=monochrome_text,
                        )
                    else:
                        self._insert_pad_block(right_txt, row.old_item, mark_name=m_r)

        left_txt.configure(state="disabled")
        right_txt.configure(state="disabled")
        left_cache["border_mgr"].schedule_sync(20)
        right_cache["border_mgr"].schedule_sync(20)
        return change_marks

    def render_unified(
        self,
        txt: tk.Text,
        diff_result: DocxRichDiffResult,
        font_size: int = 11,
        only_changed: bool = False,
        old_path: str = "",
        new_path: str = "",
        monochrome_text: bool = False,
    ) -> List[str]:
        """Zengin fark sonucunu beyaz kağıt üzerinde tek akışlı (Birleşik) görünümde çizer."""
        self.photo_refs = []
        cache = self._init_widget(txt, font_size)
        txt.configure(state="normal")
        txt.delete("1.0", "end")

        change_marks: List[str] = []
        if diff_result.is_identical_content:
            txt.insert("end", "✅ İki Word belgesinin içeriği birebir aynıdır.\n", "diff_empty_ok")
        else:
            chg_seq = 0
            prev_was_row = False
            for item_kind, payload in iter_filtered_rich_rows(diff_result.rows, only_changed=only_changed):
                if item_kind == "collapsed":
                    txt.insert("end", f"  ⋯ {payload} değişmeyen blok gizlendi ⋯\n\n", "diff_collapsed")
                    prev_was_row = False
                    continue
                if item_kind == "ctx_hint":
                    txt.insert("end", f"  ▦ {payload} (bağlam)\n", "diff_ctx_hint")
                    prev_was_row = False
                    continue

                row: DocxRichDiffRow = payload  # type: ignore[assignment]
                if prev_was_row or not only_changed:
                    ref_item = row.new_item or row.old_item
                    blanks = ref_item.blank_lines_before if ref_item is not None else 0
                    if blanks > 0:
                        u_bg = ""
                        if ref_item is not None and ref_item.in_table and not ref_item.is_box_start:
                            if row.op == "equal" and not monochrome_text:
                                u_bg = ref_item.box_bg or ("#f8fafc" if ref_item.is_single_col_box else "")
                            elif row.op == "delete":
                                u_bg = DIFF_DEL_ROW_BG
                            elif row.op == "insert":
                                u_bg = DIFF_INS_ROW_BG
                        self._insert_blank_lines(txt, cache, blanks, bg_hex=u_bg)
                prev_was_row = True

                if row.op == "equal":
                    ref = row.new_item or row.old_item
                    if ref is not None:
                        self._insert_rich_item(txt, cache, ref, "equal", docx_path=new_path or old_path, max_img_w=540, monochrome_text=monochrome_text)
                    continue

                chg_seq += 1
                m_u = f"docx_chg_u_{chg_seq}"
                change_marks.append(m_u)

                if row.op == "delete" and row.old_item is not None:
                    self._insert_rich_item(
                        txt, cache, row.old_item, "delete",
                        mark_name=m_u, badge_text="− SİLİNDİ  ", docx_path=old_path, max_img_w=540, monochrome_text=monochrome_text,
                    )
                elif row.op == "insert" and row.new_item is not None:
                    self._insert_rich_item(
                        txt, cache, row.new_item, "insert",
                        mark_name=m_u, badge_text="+ EKLENDİ  ", docx_path=new_path, max_img_w=540, monochrome_text=monochrome_text,
                    )
                else:
                    if row.old_item is not None:
                        self._insert_rich_item(
                            txt, cache, row.old_item, "replace_old",
                            word_spans=row.old_word_spans, mark_name=m_u,
                            badge_text="− ESKİ  ", docx_path=old_path, max_img_w=540, monochrome_text=monochrome_text,
                        )
                    if row.new_item is not None:
                        self._insert_rich_item(
                            txt, cache, row.new_item, "replace_new",
                            word_spans=row.new_word_spans,
                            mark_name=None if row.old_item is not None else m_u,
                            badge_text="+ GÜNCEL  ", docx_path=new_path, max_img_w=540, monochrome_text=monochrome_text,
                        )

        txt.configure(state="disabled")
        cache["border_mgr"].schedule_sync(20)
        return change_marks
