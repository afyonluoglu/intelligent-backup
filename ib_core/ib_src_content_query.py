"""Dosya içi metin aramasında AND/OR/NOT, parantez, tırnaklı tam ifade ve Türkçe İ/i-I/ı duyarsız sorgu derleyici."""

import re

_TR_CI_CHAR_CLASSES = {
    "i": "[iİI]",
    "İ": "[iİI]",
    "I": "[Iıi]",
    "ı": "[ıI]",
}


def _term_pattern_str(term, case_sensitive=False, whole_word=False):
    """Tek bir arama terimi için Türkçe İ/i ve I/ı uyumlu düzenli ifade metni üretir."""
    if case_sensitive:
        pat = re.escape(term)
    else:
        pat = "".join(_TR_CI_CHAR_CLASSES.get(ch, re.escape(ch)) for ch in term)
    if whole_word:
        return rf"\b(?:{pat})\b"
    return pat


def _build_term_regex(term, case_sensitive=False, whole_word=False):
    """Tek bir arama teriminden derlenmiş re.Pattern nesnesi üretir."""
    flags = 0 if case_sensitive else re.IGNORECASE
    return re.compile(_term_pattern_str(term, case_sensitive=case_sensitive, whole_word=whole_word), flags)


class _ContentTermNode:
    """Belge metninde tek bir terimi arayan yaprak AST düğümü."""

    def __init__(self, term, pattern):
        """Yaprak terim düğümünü aranan metin ve derlenmiş desenle başlatır."""
        self.term = term
        self.pattern = pattern

    def evaluate(self, text):
        """Belge metninde bu terimin geçip geçmediğini döndürür."""
        return bool(self.pattern.search(text))


class _ContentNotNode:
    """Mantıksal NOT tekli işlem AST düğümü."""

    def __init__(self, child):
        """Alt AST düğümünü tersleme sarmalayıcısına bağlar."""
        self.child = child

    def evaluate(self, text):
        """Alt düğüm sonucunun mantıksal değilini döndürür."""
        return not self.child.evaluate(text)


class _ContentBinaryNode:
    """Mantıksal AND / OR ikili işlem AST düğümü."""

    def __init__(self, op, left, right):
        """İkili mantıksal düğümü operatör ve sol/sağ alt dallarla başlatır."""
        self.op = op
        self.left = left
        self.right = right

    def evaluate(self, text):
        """Sol ve sağ alt dalları AND veya OR mantığıyla değerlendirir."""
        if self.op == "AND":
            return self.left.evaluate(text) and self.right.evaluate(text)
        return self.left.evaluate(text) or self.right.evaluate(text)


class CompiledContentQuery:
    """İçerik arama sorgusunu (mantıksal ifade veya Regex) temsil eden ve vurgu deseni sağlayan nesne."""

    def __init__(
        self,
        raw_query="",
        is_boolean=False,
        use_regex=False,
        case_sensitive=False,
        whole_word=False,
        positive_terms=None,
        highlight_pattern=None,
        ast=None,
    ):
        """Derlenmiş içerik arama sorgu nesnesini başlatır."""
        self.raw_query = raw_query
        self.is_boolean = bool(is_boolean)
        self.use_regex = bool(use_regex)
        self.case_sensitive = bool(case_sensitive)
        self.whole_word = bool(whole_word)
        self.positive_terms = list(positive_terms or [])
        self.highlight_pattern = highlight_pattern
        self._ast = ast

    def evaluate_text(self, text):
        """Verilen tam belge metninin sorguyu karşılayıp karşılamadığını döndürür."""
        if self._ast is not None:
            return self._ast.evaluate(text)
        if self.highlight_pattern is not None:
            return bool(self.highlight_pattern.search(text))
        return True

    def finditer(self, line):
        """Tek satır/paragraf içinde vurgulanacak tüm pozitif eşleşme aralıklarını döndürür."""
        if self.highlight_pattern is None:
            return iter(())
        return self.highlight_pattern.finditer(line)

    def build_editor_search_params(self):
        """Editör Bul çubuğu için (arama_ifadesi, use_regex) ikilisi üretir; çoklu pozitif terimi OR regex ile birleştirir."""
        if not self.is_boolean:
            return self.raw_query, self.use_regex
        if not self.positive_terms:
            return "", False
        if len(self.positive_terms) == 1:
            term = self.positive_terms[0]
            if self.case_sensitive or not any(ch in term for ch in "iİIı"):
                return term, False
        ordered = sorted(self.positive_terms, key=len, reverse=True)
        parts = [_term_pattern_str(t, case_sensitive=self.case_sensitive, whole_word=False) for t in ordered]
        return "|".join(parts), True


def _tokenize_content_boolean(raw_query):
    """İçerik arama metnini AND/OR/NOT, parantez ve tırnaklı/çok kelimeli terim jetonlarına ayırır."""
    text = str(raw_query or "").strip()
    if not text:
        return [], False

    raw_tokens = []
    i, n = 0, len(text)
    has_bool_syntax = False
    quoted_count = 0

    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in ("(", ")"):
            has_bool_syntax = True
            raw_tokens.append(("LPAREN" if ch == "(" else "RPAREN", ch))
            i += 1
            continue
        if ch in ('"', "'"):
            quote = ch
            i += 1
            buf = []
            while i < n and text[i] != quote:
                buf.append(text[i])
                i += 1
            if i >= n:
                raise ValueError("Kapatılmamış tırnak işareti bulundu.")
            i += 1
            val = "".join(buf).strip()
            if val:
                quoted_count += 1
                raw_tokens.append(("QUOTED", val))
            continue

        start = i
        while i < n and not text[i].isspace() and text[i] not in ("(", ")"):
            i += 1
        word = text[start:i]
        upper = word.upper()
        if upper in ("AND", "OR", "NOT"):
            has_bool_syntax = True
            raw_tokens.append((upper, upper))
        else:
            raw_tokens.append(("WORD", word))

    if not raw_tokens:
        return [], False
    if not has_bool_syntax and quoted_count <= 1:
        if len(raw_tokens) == 1 and raw_tokens[0][0] == "QUOTED":
            return [("TERM", raw_tokens[0][1])], False
        return [("TERM", text)], False

    merged = []
    word_buf = []
    for tok_type, tok_val in raw_tokens:
        if tok_type == "WORD":
            word_buf.append(tok_val)
            continue
        if word_buf:
            merged.append(("TERM", " ".join(word_buf)))
            word_buf.clear()
        merged.append(("TERM" if tok_type == "QUOTED" else tok_type, tok_val))
    if word_buf:
        merged.append(("TERM", " ".join(word_buf)))

    normalized = []
    for tok_type, tok_val in merged:
        if normalized:
            prev_type = normalized[-1][0]
            if prev_type in ("TERM", "RPAREN") and tok_type in ("TERM", "NOT", "LPAREN"):
                normalized.append(("AND", "AND"))
        normalized.append((tok_type, tok_val))
    return normalized, True


def _parse_content_boolean_ast(raw_query, case_sensitive=False, whole_word=False):
    """İçerik sorgusunu ayrıştırıp (ast_kökü, pozitif_terimler, mantıksal_mı) döndürür."""
    tokens, is_boolean = _tokenize_content_boolean(raw_query)
    if not tokens:
        return None, [], False

    pos = [0]
    total = len(tokens)
    _op_tr = {"AND": "AND", "OR": "OR", "NOT": "NOT", "LPAREN": "(", "RPAREN": ")"}
    parse_or_ref = [None]

    def _parse_primary():
        if pos[0] >= total:
            raise ValueError("Arama ifadesi eksik veya tamamlanmamış.")
        tok_type, tok_val = tokens[pos[0]]
        if tok_type == "TERM":
            pos[0] += 1
            return _ContentTermNode(tok_val, _build_term_regex(tok_val, case_sensitive=case_sensitive, whole_word=whole_word))
        if tok_type == "LPAREN":
            pos[0] += 1
            if pos[0] < total and tokens[pos[0]][0] == "RPAREN":
                raise ValueError("Boş parantez '()' kullanılamaz.")
            inner = parse_or_ref[0]()
            if pos[0] >= total or tokens[pos[0]][0] != "RPAREN":
                raise ValueError("Açılan parantez '(' kapatılmamış.")
            pos[0] += 1
            return inner
        raise ValueError(f"Beklenmeyen ifade: '{_op_tr.get(tok_type, tok_val)}'")

    def _parse_not():
        if pos[0] < total and tokens[pos[0]][0] == "NOT":
            pos[0] += 1
            if pos[0] >= total:
                raise ValueError("'NOT' operatöründen sonra aranacak kelime bekleniyor.")
            return _ContentNotNode(_parse_not())
        return _parse_primary()

    def _parse_and():
        node = _parse_not()
        while pos[0] < total and tokens[pos[0]][0] == "AND":
            pos[0] += 1
            if pos[0] >= total:
                raise ValueError("'AND' operatöründen sonra aranacak kelime bekleniyor.")
            node = _ContentBinaryNode("AND", node, _parse_not())
        return node

    def _parse_or():
        node = _parse_and()
        while pos[0] < total and tokens[pos[0]][0] == "OR":
            pos[0] += 1
            if pos[0] >= total:
                raise ValueError("'OR' operatöründen sonra aranacak kelime bekleniyor.")
            node = _ContentBinaryNode("OR", node, _parse_and())
        return node

    parse_or_ref[0] = _parse_or
    ast_root = _parse_or()
    if pos[0] != total:
        raise ValueError(f"Fazla veya eşleşmeyen ifade: '{tokens[pos[0]][1]}'")

    positive_terms = []
    seen = set()

    def _collect_positive(node, negated=False):
        if isinstance(node, _ContentTermNode):
            if not negated:
                key = node.term if case_sensitive else node.term.casefold()
                if key not in seen:
                    seen.add(key)
                    positive_terms.append(node.term)
        elif isinstance(node, _ContentNotNode):
            _collect_positive(node.child, not negated)
        elif isinstance(node, _ContentBinaryNode):
            _collect_positive(node.left, negated)
            _collect_positive(node.right, negated)

    _collect_positive(ast_root, False)
    return ast_root, positive_terms, is_boolean


def validate_content_query(query, use_regex=False):
    """İçerik arama sorgusunun (Regex veya mantıksal ifade) geçerli olup olmadığını döndürür."""
    q = str(query or "")
    if not q:
        return True, ""
    if use_regex:
        try:
            re.compile(q)
            return True, ""
        except re.error as exc:
            return False, f"Geçersiz içerik Regex deseni: {exc}"
    try:
        _parse_content_boolean_ast(q)
        return True, ""
    except ValueError as exc:
        return False, f"Geçersiz içerik arama ifadesi: {exc}"


def compile_content_pattern(options):
    """ContentSearchOptions ayarlarından mantıksal veya Regex içerik arama nesnesi (CompiledContentQuery) üretir."""
    q = str(getattr(options, "query", "") or "")
    if not q:
        return None
    case_sensitive = bool(getattr(options, "case_sensitive", False))
    whole_word = bool(getattr(options, "whole_word", False))
    use_regex = bool(getattr(options, "use_regex", False))

    if use_regex:
        pat_text = rf"\b(?:{q})\b" if whole_word else q
        flags = 0 if case_sensitive else re.IGNORECASE
        pat = re.compile(pat_text, flags)
        return CompiledContentQuery(
            raw_query=q,
            is_boolean=False,
            use_regex=True,
            case_sensitive=case_sensitive,
            whole_word=whole_word,
            positive_terms=[],
            highlight_pattern=pat,
            ast=None,
        )

    ast_root, positive_terms, is_boolean = _parse_content_boolean_ast(
        q, case_sensitive=case_sensitive, whole_word=whole_word
    )
    hl_pattern = None
    if positive_terms:
        ordered = sorted(positive_terms, key=len, reverse=True)
        hl_src = "|".join(_term_pattern_str(t, case_sensitive=case_sensitive, whole_word=whole_word) for t in ordered)
        hl_pattern = re.compile(hl_src, 0 if case_sensitive else re.IGNORECASE)
    return CompiledContentQuery(
        raw_query=q,
        is_boolean=is_boolean,
        use_regex=False,
        case_sensitive=case_sensitive,
        whole_word=whole_word,
        positive_terms=positive_terms,
        highlight_pattern=hl_pattern,
        ast=ast_root,
    )
