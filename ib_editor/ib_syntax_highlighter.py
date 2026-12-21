import builtins
import io
import keyword
import re
import tokenize
import tkinter as tk

CONTEXT_VARS = {
    "name", "stem", "ext", "category", "size_bytes", "size_mb",
    "dt", "run_dt", "device", "device_type", "profile",
    "src_folder", "rel_path", "user", "pc", "size_bucket", "result"
}
BUILTIN_NAMES = set(dir(builtins)) - {"True", "False", "None"}
CONTROL_KWS = {
    "import", "from", "as", "if", "elif", "else", "for", "while",
    "break", "continue", "return", "yield", "try", "except",
    "finally", "raise", "with", "pass", "assert", "del"
}
BRACKET_CHARS = set("(){}[]")


def setup_python_syntax_tags(textbox):
    """Verilen CTkTextbox veya Text bileşeni için Antigravity / VS Code Dark+ renk etiketlerini tanımlar."""
    tb = getattr(textbox, "_textbox", textbox)
    tb.tag_configure("py_comment", foreground="#6A9955")
    tb.tag_configure("py_string", foreground="#CE9178")
    tb.tag_configure("py_control", foreground="#C586C0")
    tb.tag_configure("py_keyword", foreground="#569CD6")
    tb.tag_configure("py_number", foreground="#B5CEA8")
    tb.tag_configure("py_builtin", foreground="#DCDCAA")
    tb.tag_configure("py_type", foreground="#4EC9B0")
    tb.tag_configure("py_const", foreground="#4FC1FF")
    tb.tag_configure("py_var", foreground="#9CDCFE")
    tb.tag_configure("py_bracket", foreground="#FFD700")


_ALL_PY_SYNTAX_TAGS = (
    "py_comment", "py_string", "py_control", "py_keyword",
    "py_number", "py_builtin", "py_type", "py_const", "py_var", "py_bracket"
)


def _tokenize_python_resilient(code):
    """Python kodunu tokenize eder; IndentationError/TokenError oluşursa kalan satırları güvenli biçimde sürdürür."""
    if not code:
        return []
    tokens = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            tokens.append(tok)
        return tokens
    except (tokenize.TokenError, IndentationError):
        pass

    last_good_line = 0
    for tok in tokens:
        if tok[0] not in (tokenize.ENDMARKER, tokenize.DEDENT, tokenize.INDENT):
            last_good_line = max(last_good_line, tok[3][0])

    lines = code.splitlines(keepends=True)
    for idx in range(last_good_line, len(lines)):
        raw_line = lines[idx]
        stripped_lead = raw_line.lstrip(" \t")
        if not stripped_lead.strip():
            continue
        lead_len = len(raw_line) - len(stripped_lead)
        try:
            for tok in tokenize.generate_tokens(io.StringIO(stripped_lead).readline):
                ttype, tstr, s_pos, e_pos, _ = tok
                if ttype in (tokenize.ENDMARKER, tokenize.INDENT, tokenize.DEDENT, tokenize.NEWLINE, tokenize.NL):
                    continue
                s_col = s_pos[1] + (lead_len if s_pos[0] == 1 else 0)
                e_col = e_pos[1] + (lead_len if e_pos[0] == 1 else 0)
                tokens.append((ttype, tstr, (idx + s_pos[0], s_col), (idx + e_pos[0], e_col), raw_line))
        except (tokenize.TokenError, IndentationError):
            pass
    return tokens


def _get_cached_python_tokens(tb, code):
    """Metin içeriği değişmediği sürece büyük dosya kaydırmalarında token listesini önbellekten döndürür."""
    cache_key = (len(code), hash(code))
    cached = getattr(tb, "_py_token_cache", None)
    if cached is not None and cached[0] == cache_key:
        return cached[1]
    tokens = _tokenize_python_resilient(code)
    setattr(tb, "_py_token_cache", (cache_key, tokens))
    return tokens


def _apply_python_tokens(tb, code, line_offset=0, highlight_context_vars=True, tokens=None, min_line=None, max_line=None):
    """Verilen Python kod dilimini veya hazır token listesini satır ofsetiyle renklendirir."""
    if tokens is None:
        if not code:
            return
        tokens = _tokenize_python_resilient(code)
    if not tokens:
        return

    fstr_tokens = {
        getattr(tokenize, "FSTRING_START", -1),
        getattr(tokenize, "FSTRING_MIDDLE", -1),
        getattr(tokenize, "FSTRING_END", -1),
    }

    prev_kw = ""
    in_import_line = False
    for idx, tok in enumerate(tokens):
        ttype, tstr, start, end, _ = tok
        if start == end:
            continue
        start_line = start[0] + line_offset
        end_line = end[0] + line_offset
        if max_line is not None and start_line > max_line:
            break
        if min_line is not None and end_line < min_line:
            if ttype in (tokenize.NEWLINE, tokenize.NL):
                prev_kw = ""
                in_import_line = False
            continue

        if min_line is not None and start_line < min_line:
            s_idx = f"{min_line}.0"
        else:
            s_idx = f"{start_line}.{start[1]}"
        if max_line is not None and end_line > max_line:
            e_idx = f"{max_line}.end"
        else:
            e_idx = f"{end_line}.{end[1]}"

        if ttype in (tokenize.NEWLINE, tokenize.NL):
            prev_kw = ""
            in_import_line = False
            continue
        if ttype == tokenize.COMMENT:
            tb.tag_add("py_comment", s_idx, e_idx)
        elif ttype == tokenize.STRING or ttype in fstr_tokens:
            tb.tag_add("py_string", s_idx, e_idx)
        elif ttype == tokenize.NUMBER:
            tb.tag_add("py_number", s_idx, e_idx)
        elif ttype == tokenize.OP and tstr in BRACKET_CHARS:
            tb.tag_add("py_bracket", s_idx, e_idx)
        elif ttype == tokenize.NAME:
            next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None
            next_is_call = bool(next_tok and next_tok[0] == tokenize.OP and next_tok[1] == "(")

            if keyword.iskeyword(tstr):
                tag = "py_control" if tstr in CONTROL_KWS else "py_keyword"
                tb.tag_add(tag, s_idx, e_idx)
                prev_kw = tstr
                if tstr in ("import", "from"):
                    in_import_line = True
            elif tstr in ("self", "cls"):
                tb.tag_add("py_keyword", s_idx, e_idx)
            elif prev_kw == "def" or next_is_call or tstr in BUILTIN_NAMES:
                tag = "py_type" if (tstr[:1].isupper() and not tstr.isupper() and prev_kw != "def") else "py_builtin"
                tb.tag_add(tag, s_idx, e_idx)
                prev_kw = ""
            elif prev_kw == "class" or in_import_line or (tstr[:1].isupper() and any(c.islower() for c in tstr)):
                tb.tag_add("py_type", s_idx, e_idx)
                if prev_kw == "class":
                    prev_kw = ""
            elif tstr.isupper() and len(tstr) > 1:
                tb.tag_add("py_const", s_idx, e_idx)
            else:
                tb.tag_add("py_var", s_idx, e_idx)


def highlight_python_syntax(textbox, highlight_context_vars=True):
    """Metin kutusundaki Python kodunu Antigravity editöründeki semantik renklerle boyar."""
    tb = getattr(textbox, "_textbox", textbox)
    for tag in _ALL_PY_SYNTAX_TAGS:
        tb.tag_remove(tag, "1.0", "end")
    code = tb.get("1.0", "end-1c")
    _apply_python_tokens(tb, code, line_offset=0, highlight_context_vars=highlight_context_vars)


def highlight_python_syntax_range(textbox, start_line, end_line, highlight_context_vars=True, full_document=False):
    """Büyük dosyalarda yalnızca belirtilen satır aralığındaki Python kodunu semantik renklerle boyar."""
    tb = getattr(textbox, "_textbox", textbox)
    s_line = max(1, int(start_line))
    e_line = max(s_line, int(end_line))
    range_start = f"{s_line}.0"
    range_end = f"{e_line + 1}.0"
    for tag in _ALL_PY_SYNTAX_TAGS:
        tb.tag_remove(tag, range_start, range_end)
    if full_document:
        try:
            full_code = tb.get("1.0", "end-1c")
        except tk.TclError:
            return
        tokens = _get_cached_python_tokens(tb, full_code)
        _apply_python_tokens(
            tb,
            full_code,
            line_offset=0,
            highlight_context_vars=highlight_context_vars,
            tokens=tokens,
            min_line=s_line,
            max_line=e_line,
        )
        return
    try:
        code = tb.get(range_start, f"{e_line}.end")
    except tk.TclError:
        return
    _apply_python_tokens(tb, code, line_offset=s_line - 1, highlight_context_vars=highlight_context_vars)


_HEX_COLOR_RE = re.compile(r"(?<![0-9A-Za-z_])#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9A-Za-z_])")


def _get_or_create_swatch(tb, hex_code):
    """Verilen hex renk kodu için 11x11 px kenarlıklı kare PhotoImage üretir ve widget üzerinde önbellekler."""
    norm = hex_code.lower()
    if len(norm) == 4:
        norm = "#" + "".join(ch * 2 for ch in norm[1:])
    cache = getattr(tb, "_py_color_swatches", None)
    if cache is None:
        cache = {}
        setattr(tb, "_py_color_swatches", cache)
    if norm in cache:
        return cache[norm]

    KUTU_BOYUTU = 15
    img = tk.PhotoImage(master=tb, width=KUTU_BOYUTU, height=KUTU_BOYUTU)
    border_row = "{" + " ".join(["#cbd5e1"] * KUTU_BOYUTU) + "}"
    inner_row = "{" + " ".join(["#cbd5e1"] + [norm] * (KUTU_BOYUTU-2) + ["#cbd5e1"]) + "}"
    img.put(" ".join([border_row] + [inner_row] * (KUTU_BOYUTU-2) + [border_row]), to=(0, 0))
    cache[norm] = img
    return img


def insert_python_color_swatches(textbox, start_index="1.0", end_index="end-1c", max_swatches=200):
    """Salt-okunur Python kod kutusunda hex renk kodlarının hemen soluna renk önizleme kutucuğu ekler."""
    tb = getattr(textbox, "_textbox", textbox)
    try:
        start_line = int(str(tb.index(start_index)).split(".")[0])
        text_slice = tb.get(start_index, end_index)
    except tk.TclError:
        return
    if not text_slice:
        return

    matches = []
    for offset, line_txt in enumerate(text_slice.splitlines()):
        line_no = start_line + offset
        col_base = int(str(tb.index(start_index)).split(".")[1]) if offset == 0 else 0
        for m in _HEX_COLOR_RE.finditer(line_txt):
            matches.append((line_no, col_base + m.start(), m.group(0)))
            if len(matches) >= max_swatches:
                break
        if len(matches) >= max_swatches:
            break

    if not matches:
        return

    prev_state = str(tb.cget("state"))
    if prev_state == "disabled":
        tb.configure(state="normal")
    try:
        for line_no, col, hex_code in reversed(matches):
            swatch = _get_or_create_swatch(tb, hex_code)
            tb.image_create(f"{line_no}.{col}", image=swatch, padx=2)
    finally:
        if prev_state == "disabled":
            tb.configure(state="disabled")


def clear_python_color_swatches(textbox):
    """Python kod kutusuna yerleştirilmiş tüm hex renk önizleme kutucuklarını metne dokunmadan temizler."""
    tb = getattr(textbox, "_textbox", textbox)
    try:
        dumped = tb.dump("1.0", "end", image=True)
    except tk.TclError:
        return 0
    if not dumped:
        return 0

    prev_state = str(tb.cget("state"))
    if prev_state == "disabled":
        tb.configure(state="normal")
    removed = 0
    try:
        for _key, _val, idx in reversed(dumped):
            try:
                tb.delete(idx)
                removed += 1
            except tk.TclError:
                pass
    finally:
        if prev_state == "disabled":
            tb.configure(state="disabled")
    return removed
