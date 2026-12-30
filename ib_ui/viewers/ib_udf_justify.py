"""Tk Text üzerinde UDF iki yana yaslı (justify) paragraflar için yaklaşık satır boşluk dağıtımı ve şeffaf arama yardımcıları."""

import bisect
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, List, Tuple

JUSTIFY_HAIR_SPACE = "\u200a"
JUSTIFY_THIN_SPACE = "\u2009"
JUSTIFY_SPACER_CHARS = (JUSTIFY_HAIR_SPACE, JUSTIFY_THIN_SPACE)


def strip_justify_spacers(text: str) -> str:
    """Metindeki iki yana yaslama amaçlı ince/kıl boşluk karakterlerini temizler."""
    s = str(text or "")
    if not s or (JUSTIFY_HAIR_SPACE not in s and JUSTIFY_THIN_SPACE not in s):
        return s
    return s.replace(JUSTIFY_HAIR_SPACE, "").replace(JUSTIFY_THIN_SPACE, "")


def _build_spacer_stripped_map(raw_text: str) -> Tuple[str, List[int]]:
    """Boşluk karakterleri ayıklanmış metni ve temiz->ham indeks eşleme tablosunu döndürür."""
    clean_chars: List[str] = []
    clean_to_raw: List[int] = []
    spacer_set = set(JUSTIFY_SPACER_CHARS)
    for idx, ch in enumerate(raw_text):
        if ch in spacer_set:
            continue
        clean_chars.append(ch)
        clean_to_raw.append(idx)
    return "".join(clean_chars), clean_to_raw


def find_matches_ignoring_spacers(raw_text: str, query: str, find_fn: Callable, **kw):
    """Arama işlemini yaslama boşluklarını yok sayarak çalıştırır ve ham metin ofsetleriyle döndürür."""
    if not raw_text or (JUSTIFY_HAIR_SPACE not in raw_text and JUSTIFY_THIN_SPACE not in raw_text):
        return find_fn(raw_text, query, **kw)
    clean_text, clean_to_raw = _build_spacer_stripped_map(raw_text)
    hits, err = find_fn(clean_text, query, **kw)
    if err or not hits:
        return hits, err
    mapped = []
    for c_start, c_end, matched in hits:
        if c_start < 0 or c_end <= c_start or c_end > len(clean_to_raw):
            continue
        r_start = clean_to_raw[c_start]
        r_end = clean_to_raw[c_end - 1] + 1
        mapped.append((r_start, r_end, matched))
    return mapped, None


def apply_pattern_highlight_ignoring_spacers(
    text_widget: tk.Text,
    pattern,
    tag_name: str = "search_match",
    is_light_bg: bool = True,
) -> int:
    """Derlenmiş regex desenini yaslama boşluklarını yok sayarak Tk Text bileşeninde vurgular."""
    if text_widget is None or pattern is None:
        return 0
    tb = getattr(text_widget, "_textbox", text_widget)
    try:
        raw_text = tb.get("1.0", "end-1c")
    except tk.TclError:
        return 0
    if not raw_text:
        return 0

    tb.tag_configure(
        tag_name,
        background="#fef08a" if is_light_bg else "#854d0e",
        foreground="#111827" if is_light_bg else "#fef9c3",
    )
    tb.tag_remove(tag_name, "1.0", "end")

    has_spacers = (JUSTIFY_HAIR_SPACE in raw_text) or (JUSTIFY_THIN_SPACE in raw_text)
    if has_spacers:
        search_text, clean_to_raw = _build_spacer_stripped_map(raw_text)
    else:
        search_text, clean_to_raw = raw_text, None

    line_starts = [0]
    pos = raw_text.find("\n")
    while pos != -1:
        line_starts.append(pos + 1)
        pos = raw_text.find("\n", pos + 1)

    count = 0
    for m in pattern.finditer(search_text):
        c_start, c_end = m.start(), m.end()
        if c_end <= c_start:
            continue
        if clean_to_raw is not None:
            if c_end > len(clean_to_raw):
                continue
            r_start = clean_to_raw[c_start]
            r_end = clean_to_raw[c_end - 1] + 1
        else:
            r_start, r_end = c_start, c_end
        s_ln = bisect.bisect_right(line_starts, r_start) - 1
        e_ln = bisect.bisect_right(line_starts, r_end) - 1
        s_pos = f"{s_ln + 1}.{r_start - line_starts[s_ln]}"
        e_pos = f"{e_ln + 1}.{r_end - line_starts[e_ln]}"
        try:
            tb.tag_add(tag_name, s_pos, e_pos)
            count += 1
        except tk.TclError:
            break
    try:
        tb.tag_raise(tag_name)
    except tk.TclError:
        pass
    return count


def _get_cached_tk_font(tb: tk.Text, font_cache: dict, run, base_font_size: int) -> tkfont.Font:
    """Run tipografisiyle eşleşen önbellekli tkfont.Font nesnesini döndürür."""
    fam = str(getattr(run, "family", "") or "Segoe UI").strip() or "Segoe UI"
    raw_sz = int(getattr(run, "size", 0) or 0)
    if raw_sz > 0 and base_font_size > 0:
        eff_sz = max(7, min(38, int(round((raw_sz / 12.0) * base_font_size))))
    else:
        eff_sz = max(7, int(base_font_size or 11))
    weight = "bold" if bool(getattr(run, "bold", False)) else "normal"
    slant = "italic" if bool(getattr(run, "italic", False)) else "roman"
    key = (fam, eff_sz, weight, slant)
    f_obj = font_cache.get(key)
    if f_obj is None:
        f_obj = tkfont.Font(root=tb, family=fam, size=eff_sz, weight=weight, slant=slant)
        font_cache[key] = f_obj
    return f_obj


def _tokenize_runs_for_justify(runs: list) -> List[tuple]:
    """Run listesini biçim geçişlerini bölmeden kelime ve tek boşluk tokenlarına ayırır."""
    tokens: List[tuple] = []
    cur_word: List[Tuple[str, object]] = []

    def _flush_word() -> None:
        nonlocal cur_word
        if cur_word:
            tokens.append(("word", cur_word))
            cur_word = []

    for run in runs:
        txt = str(getattr(run, "text", "") or "")
        if not txt:
            continue
        i = 0
        n = len(txt)
        while i < n:
            if txt[i] == " ":
                _flush_word()
                j = i
                while j < n and txt[j] == " ":
                    j += 1
                tokens.append(("space", txt[i:j], run))
                i = j
            else:
                j = i
                while j < n and txt[j] != " ":
                    j += 1
                cur_word.append((txt[i:j], run))
                i = j
    _flush_word()
    return tokens


def _choose_spacer_unit(ref_font: tkfont.Font) -> Tuple[str, int]:
    """En ince okunabilir yaslama boşluğunu ve piksel genişliğini döndürür."""
    for ch, max_w in ((JUSTIFY_HAIR_SPACE, 3), (JUSTIFY_THIN_SPACE, 4)):
        try:
            w = int(ref_font.measure(ch))
        except Exception:
            w = 0
        if 1 <= w <= max_w:
            return ch, w
    try:
        w = max(1, int(ref_font.measure(" ")))
    except Exception:
        w = 3
    return " ", w


def justify_paragraph_runs(
    tb: tk.Text,
    runs: list,
    base_font_size: int,
    avail_px: int,
    font_cache: dict = None,
    first_line_indent_px: int = 0,
) -> List[Tuple[str, object]]:
    """İki yana yaslı (Alignment=3) paragrafta son satır dışındaki satırlara ince boşluk dağıtır."""
    plain_runs = [(str(getattr(r, "text", "") or ""), r) for r in (runs or ())]
    if not plain_runs or avail_px < 180:
        return plain_runs
    for txt, r in plain_runs:
        if getattr(r, "image_id", "") or "\t" in txt or "\n" in txt:
            return plain_runs

    cache = font_cache if font_cache is not None else {}
    tokens = _tokenize_runs_for_justify(runs)
    if not tokens:
        return plain_runs

    def _measure(piece: str, run) -> int:
        if not piece:
            return 0
        try:
            return int(_get_cached_tk_font(tb, cache, run, base_font_size).measure(piece))
        except Exception:
            return max(1, len(piece) * 6)

    def _tok_width(tok: tuple) -> int:
        if tok[0] == "space":
            return _measure(tok[1], tok[2])
        return sum(_measure(seg, r) for seg, r in tok[1])

    # Açgözlü (greedy) satır kırma; Tk wrap="word" erken kırmasın diye sağda 8px güvenlik payı bırakılır.
    lines: List[List[tuple]] = []
    cur_line: List[tuple] = []
    cur_w = 0
    pending_spaces: List[tuple] = []
    line_target = max(120, int(avail_px) - max(0, int(first_line_indent_px)) - 8)
    subseq_target = max(120, int(avail_px) - 8)
    wrap_breaks: List[List[tuple]] = []

    for tok in tokens:
        if tok[0] == "space":
            if cur_line:
                pending_spaces.append(tok)
            else:
                cur_line.append(tok)
                cur_w += _tok_width(tok)
            continue
        w_word = _tok_width(tok)
        sp_w = sum(_tok_width(s) for s in pending_spaces)
        if cur_line and cur_w + sp_w + w_word > (line_target if not lines else subseq_target):
            lines.append(cur_line)
            wrap_breaks.append(pending_spaces)
            cur_line = [tok]
            cur_w = w_word
            pending_spaces = []
        else:
            if pending_spaces:
                cur_line.extend(pending_spaces)
                cur_w += sp_w
                pending_spaces = []
            cur_line.append(tok)
            cur_w += w_word

    if cur_line:
        lines.append(cur_line)
        wrap_breaks.append(pending_spaces)

    if len(lines) <= 1:
        return plain_runs

    out: List[Tuple[str, object]] = []
    for li, line_toks in enumerate(lines):
        is_last = (li == len(lines) - 1)
        target_w = line_target if li == 0 else subseq_target
        line_w = sum(_tok_width(t) for t in line_toks)
        gap_indices = [
            idx for idx, t in enumerate(line_toks)
            if t[0] == "space" and idx > 0 and idx < len(line_toks) - 1
        ]
        extras = {}
        if not is_last and len(gap_indices) >= 2 and line_w >= target_w * 0.58:
            slack = target_w - line_w
            if 0 < slack <= target_w * 0.40:
                ref_run = line_toks[gap_indices[0]][2]
                spacer, unit_w = _choose_spacer_unit(_get_cached_tk_font(tb, cache, ref_run, base_font_size))
                max_total = len(gap_indices) * max(1, int(22 // max(1, unit_w)))
                total_units = min(int(slack // unit_w), max_total)
                if total_units > 0:
                    base_add, rem = divmod(total_units, len(gap_indices))
                    for gi, tok_idx in enumerate(gap_indices):
                        add_n = base_add + (1 if gi < rem else 0)
                        if add_n > 0:
                            extras[tok_idx] = spacer * add_n

        for idx, tok in enumerate(line_toks):
            if tok[0] == "space":
                out.append((tok[1] + extras.get(idx, ""), tok[2]))
            else:
                out.extend(tok[1])
        for sp_tok in wrap_breaks[li]:
            out.append((sp_tok[1], sp_tok[2]))
    return out
