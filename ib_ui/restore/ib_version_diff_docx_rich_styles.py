"""Beyaz kağıt zengin Word karşılaştırma çizicisi için renk sabitleri, filtre yardımcıları ve tk.Text stil etiketleri."""

import math
import tkinter as tk
from typing import Iterable, List, Optional, Tuple

from ib_core.ib_docx_rich_diff import DocxRichDiffRow, RichDiffItem
from ib_core.ib_docx_rich_parser import DocxRichRun
from ib_ui.viewers.ib_docx_border_helpers import (
    PAPER_BORDER_FG,
    TABLE_BORDER_THICKNESS_PX,
    TABLE_SIDE_BORDER_THICKNESS_PX,
    get_or_create_border_manager,
    resolve_docx_font_family,
)

DESK_BG = "#2b303a"
PAPER_BG = "#ffffff"
PAPER_FG = "#111827"
PAPER_MUTED_FG = "#64748b"
SELECT_BG = "#bfdbfe"
SELECT_FG = "#111827"

DIFF_DEL_ROW_BG = "#fee2e2"
DIFF_INS_ROW_BG = "#dcfce7"
DIFF_DEL_BADGE_FG = "#b91c1c"
DIFF_INS_BADGE_FG = "#15803d"
DIFF_WORD_DEL_BG = "#dc2626"
DIFF_WORD_DEL_FG = "#ffffff"
DIFF_WORD_INS_BG = "#15803d"
DIFF_WORD_INS_FG = "#ffffff"
DIFF_PAD_BG = "#f1f5f9"
DIFF_PAD_FG = "#94a3b8"
COLLAPSED_BG = "#eff6ff"
COLLAPSED_FG = "#334155"
CTX_HINT_BG = "#f1f5f9"
CTX_HINT_FG = "#1d4ed8"

def pick_safe_font_family(raw_family: str, widget=None) -> str:
    """Belgeden gelen yazı tipini sistemde kurulu gerçek fontla veya uyumlu yedeğiyle eşleştirir."""
    return resolve_docx_font_family(raw_family, widget=widget)


def clamp_diff_font_size(font_size: int) -> int:
    """Yazı boyutunu okunaklı beyaz kağıt aralığında (9..22 pt) sınırlar."""
    try:
        return max(9, min(22, int(font_size)))
    except (TypeError, ValueError):
        return 11


def iter_filtered_rich_rows(
    rows: List[DocxRichDiffRow],
    only_changed: bool = False,
) -> Iterable[Tuple[str, object]]:
    """Sadece Değişenler modunda değişmeyen satırları daraltır ve tablo bağlam başlıklarını ekler."""
    if not only_changed:
        for row in rows:
            yield ("row", row)
        return

    equal_run = 0
    last_table_ctx = None
    for row in rows:
        if row.op == "equal":
            equal_run += 1
            last_table_ctx = None
            continue
        if equal_run > 0:
            yield ("collapsed", equal_run)
            equal_run = 0

        ref_item = row.new_item or row.old_item
        if ref_item is not None and ref_item.in_table and ref_item.section_label:
            tbl_ctx = (ref_item.table_index, ref_item.section_label)
            if tbl_ctx != last_table_ctx:
                yield ("ctx_hint", ref_item.section_label)
                last_table_ctx = tbl_ctx
        else:
            last_table_ctx = None
        yield ("row", row)

    if equal_run > 0:
        yield ("collapsed", equal_run)


def slice_runs_with_spans(
    runs: List[DocxRichRun],
    word_spans: List[Tuple[int, int]],
) -> List[Tuple[DocxRichRun, str, bool]]:
    """Paragraf run parçalarını karakter ofsetleri boyunca kelime fark aralıklarına göre alt parçalara böler."""
    spans = sorted((max(0, s), max(0, e)) for s, e in (word_spans or []) if e > s)
    if not spans:
        segments: List[Tuple[DocxRichRun, str, bool]] = []
        for run in runs:
            if run.image_media_path:
                segments.append((run, "", False))
            if run.text:
                segments.append((run, run.text, False))
        return segments

    segments = []
    pos = 0
    sp_idx = 0
    n_spans = len(spans)
    for run in runs:
        if run.image_media_path:
            segments.append((run, "", False))
        txt = run.text
        if not txt:
            continue
        run_start = pos
        run_end = pos + len(txt)
        cur = run_start

        while sp_idx < n_spans and spans[sp_idx][1] <= cur:
            sp_idx += 1

        scan = sp_idx
        while scan < n_spans and spans[scan][0] < run_end:
            sp_s, sp_e = spans[scan]
            if sp_s > cur:
                segments.append((run, txt[cur - run_start : sp_s - run_start], False))
                cur = sp_s
            hi = min(run_end, sp_e)
            if hi > cur:
                segments.append((run, txt[cur - run_start : hi - run_start], True))
                cur = hi
            if sp_e <= run_end:
                sp_idx = scan + 1
                scan += 1
            else:
                break

        if cur < run_end:
            segments.append((run, txt[cur - run_start :], False))
        pos = run_end
    return segments


def estimate_visual_lines(item: Optional[RichDiffItem], chars_per_line: int = 66) -> int:
    """Eksik taraf dolgusunun karşı blok yüksekliğini yakalaması için yaklaşık satır sayısını hesaplar."""
    if item is None:
        return 1
    para = item.paragraph
    prefix_len = len(para.list_prefix or "")
    text = item.display_text or ""
    lines = 0
    for raw_line in (text.split("\n") if text else [""]):
        eff_len = len(raw_line) + (prefix_len if lines == 0 else 0)
        lines += max(1, math.ceil(max(1, eff_len) / max(24, chars_per_line)))
    has_img = any(r.image_media_path for r in para.runs)
    if has_img:
        lines += 3
    return max(1, min(12, lines))


def init_diff_widget_state(tb: tk.Text, font_size: int, owner=None) -> Tuple[int, dict]:
    """Hedef tk.Text bileşeninin beyaz kağıt ayarlarını, önbelleğini ve ortak kenarlık yöneticisini hazırlar."""
    base_sz = clamp_diff_font_size(font_size)
    mgr = get_or_create_border_manager(owner or getattr(tb, "master", None), tb, fallback_width=420)
    mgr.clear()
    cache = {"para": {}, "run": {}, "word": {}, "border": {}, "border_mgr": mgr, "active_side_span": None}

    tb.configure(bg=PAPER_BG, fg=PAPER_FG, selectbackground=SELECT_BG, selectforeground=SELECT_FG)
    tb.tag_configure("diff_badge_del", foreground=DIFF_DEL_BADGE_FG, background=DIFF_DEL_ROW_BG, font=("Segoe UI", max(9, base_sz - 1), "bold"))
    tb.tag_configure("diff_badge_ins", foreground=DIFF_INS_BADGE_FG, background=DIFF_INS_ROW_BG, font=("Segoe UI", max(9, base_sz - 1), "bold"))
    tb.tag_configure("diff_cell_meta", foreground="#475569", font=("Segoe UI", max(8, base_sz - 2), "bold"))
    tb.tag_configure("diff_aux_badge", foreground="#4338ca", font=("Segoe UI", max(9, base_sz - 1), "bold"))
    tb.tag_configure("diff_collapsed", background=COLLAPSED_BG, foreground=COLLAPSED_FG, font=("Segoe UI", max(9, base_sz - 1), "italic"), spacing1=6, spacing3=6, lmargin1=10, rmargin=10)
    tb.tag_configure("diff_ctx_hint", background=CTX_HINT_BG, foreground=CTX_HINT_FG, font=("Segoe UI", max(9, base_sz - 1), "bold"), spacing1=6, spacing3=2, lmargin1=10, rmargin=10)
    tb.tag_configure("diff_empty_ok", foreground="#15803d", font=("Segoe UI", base_sz + 1, "bold"), spacing1=10, spacing3=10)
    tb.tag_configure("diff_row_pad", background=DIFF_PAD_BG, foreground=DIFF_PAD_FG, font=("Segoe UI", max(9, base_sz - 1), "italic"), spacing1=3, spacing3=3, lmargin1=12, rmargin=12)

    for sem_tag in (
        "diff_row_equal", "diff_row_del", "diff_row_ins",
        "diff_row_rep_old", "diff_row_rep_new",
        "diff_word_del", "diff_word_ins",
    ):
        tb.tag_configure(sem_tag)
    return base_sz, cache


def get_para_tag(
    tb: tk.Text,
    cache: dict,
    justify: str,
    lmargin1: int,
    lmargin2: int,
    rmargin: int,
    sp1: int,
    sp3: int,
    bg_hex: str,
) -> str:
    """Paragraf hizalama, girinti, boşluk ve arka plan rengi etiketini önbellekten döndürür."""
    key = (justify, lmargin1, lmargin2, rmargin, sp1, sp3, bg_hex)
    if key in cache["para"]:
        return cache["para"][key]
    tag_name = f"rp_{len(cache['para'])}"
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
    tb.tag_configure(tag_name, **cfg)
    cache["para"][key] = tag_name
    return tag_name


def get_run_tag(
    tb: tk.Text,
    cache: dict,
    run: DocxRichRun,
    base_size: int,
    heading_level: int = 0,
    is_visual_heading: bool = False,
    base_bg: str = "",
    suppress_highlight: bool = False,
    monochrome_text: bool = False,
) -> str:
    """Tek bir metin parçasının font, boyut, biçim ve belge/fark arka plan rengi etiketini döndürür."""
    scale = base_size / 11.0
    if run.font_size_pt > 0:
        eff_sz = max(8, min(30, int(round(run.font_size_pt * scale))))
    elif heading_level == 1:
        eff_sz = base_size + 6
    elif heading_level == 2:
        eff_sz = base_size + 4
    elif heading_level >= 3:
        eff_sz = base_size + 2
    elif is_visual_heading:
        eff_sz = base_size + 3
    else:
        eff_sz = base_size

    fam = pick_safe_font_family(run.font_family, widget=tb)
    bold = bool(run.bold or heading_level > 0 or is_visual_heading)
    italic = bool(run.italic)
    underline = bool(run.underline or run.hyperlink_url)
    strike = bool(run.strike)
    if monochrome_text:
        fg = PAPER_FG
        bg = base_bg
    else:
        fg = run.color_hex or ("#1d4ed8" if run.hyperlink_url else PAPER_FG)
        bg = base_bg if suppress_highlight else (run.highlight_hex or base_bg)

    key = (fam, eff_sz, bold, italic, underline, strike, fg, bg)
    if key in cache["run"]:
        return cache["run"][key]

    tag_name = f"rr_{len(cache['run'])}"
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
    tb.tag_configure(tag_name, **cfg)
    tb.tag_raise(tag_name)
    for wt in cache["word"].values():
        tb.tag_raise(wt)
    cache["run"][key] = tag_name
    return tag_name


def get_word_diff_tag(
    tb: tk.Text,
    cache: dict,
    run: DocxRichRun,
    word_mode: str,
    base_size: int,
    heading_level: int = 0,
    is_visual_heading: bool = False,
) -> str:
    """Kelime içi silme (koyu kırmızı + üstü çizili) veya ekleme (koyu yeşil + kalın) etiketini döndürür."""
    scale = base_size / 11.0
    if run.font_size_pt > 0:
        eff_sz = max(8, min(30, int(round(run.font_size_pt * scale))))
    elif heading_level == 1:
        eff_sz = base_size + 6
    elif heading_level >= 2:
        eff_sz = base_size + 3
    elif is_visual_heading:
        eff_sz = base_size + 3
    else:
        eff_sz = base_size

    fam = pick_safe_font_family(run.font_family, widget=tb)
    is_del = word_mode == "del"
    bold = True if not is_del else bool(run.bold or heading_level > 0 or is_visual_heading)
    italic = bool(run.italic)
    underline = bool(run.underline)
    styles = []
    if bold:
        styles.append("bold")
    if italic:
        styles.append("italic")
    if underline:
        styles.append("underline")
    if is_del:
        styles.append("overstrike")

    key = (word_mode, fam, eff_sz, tuple(styles))
    if key in cache["word"]:
        return cache["word"][key]

    tag_name = f"dw_{len(cache['word'])}"
    font_spec = (fam, eff_sz, " ".join(styles)) if styles else (fam, eff_sz)
    tb.tag_configure(
        tag_name,
        font=font_spec,
        background=DIFF_WORD_DEL_BG if is_del else DIFF_WORD_INS_BG,
        foreground=DIFF_WORD_DEL_FG if is_del else DIFF_WORD_INS_FG,
    )
    tb.tag_raise(tag_name)
    cache["word"][key] = tag_name
    return tag_name


def insert_rule_line(
    tb: tk.Text,
    cache: dict,
    color_hex: str,
    lmargin: int = 0,
    rmargin: int = 0,
    sp1: int = 2,
    sp3: int = 4,
    thickness_px: Optional[int] = None,
    align: str = "center",
) -> None:
    """Paylaşımlı kenarlık yöneticisi üzerinden paragraf alt çizgisi veya tablo kenarlığı ekler."""
    mgr = cache.get("border_mgr")
    if mgr is None:
        mgr = get_or_create_border_manager(getattr(tb, "master", None), tb, fallback_width=420)
        cache["border_mgr"] = mgr
    mgr.insert_rule_line(
        color_hex,
        lmargin=lmargin,
        rmargin=rmargin,
        sp1=sp1,
        sp3=sp3,
        thickness_px=thickness_px,
        align=align,
    )
