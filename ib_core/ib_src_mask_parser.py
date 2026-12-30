"""Mantıksal ifade (AND, OR, NOT, parantez), Wildcard, Regex ve Türkçe duyarsız dosya maske ayrıştırıcısı."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
import re

MAX_RECENT_MASKS = 15

_TURKISH_TRANS_TABLE = str.maketrans({
    "ç": "c",
    "Ç": "c",
    "ğ": "g",
    "Ğ": "g",
    "ı": "i",
    "İ": "i",
    "I": "i",
    "ö": "o",
    "Ö": "o",
    "ş": "s",
    "Ş": "s",
    "ü": "u",
    "Ü": "u",
})

FILE_TYPE_GROUPS = {
    "all": ("Tümü", frozenset()),
    "image": (
        "Görsel",
        frozenset({".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif", ".svg", ".ico", ".heic", ".raw"}),
    ),
    "document": (
        "Belge",
        frozenset({".pdf", ".doc", ".docx", ".udf", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".txt", ".rtf", ".csv", ".md", ".markdown"}),
    ),
    "code": (
        "Kod",
        frozenset({".py", ".pyw", ".js", ".ts", ".jsx", ".tsx", ".json", ".jsonl", ".html", ".css", ".xml", ".yaml", ".yml", ".ini", ".toml", ".sql", ".c", ".cpp", ".h", ".cs", ".java"}),
    ),
    "archive": (
        "Arşiv",
        frozenset({".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"}),
    ),
    "video": (
        "Video",
        frozenset({".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".3gp"}),
    ),
    "audio": (
        "Ses",
        frozenset({".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus"}),
    ),
    "folder": ("Klasör", frozenset()),
}

_ALL_KNOWN_TYPE_EXTS = frozenset().union(*(exts for _lbl, exts in FILE_TYPE_GROUPS.values()))
_LEAF_EXT_RE = re.compile(r"\.([a-z0-9]{1,10})$")


def normalize_turkish_text(text):
    """Türkçe aksanlı ve özel harfleri (ğ, ü, ş, ı, İ, ö, ç) ASCII karşılıklarına indirger."""
    return str(text or "").translate(_TURKISH_TRANS_TABLE)


@dataclass(frozen=True)
class _MaskToken:
    """Mantıksal maske sözdizimi ayrıştırması için tek bir jetonu (token) temsil eder."""

    kind: str
    value: str


class _AstNode:
    """Mantıksal maske soyut sözdizimi ağacının taban düğüm sınıfı."""

    def evaluate(self, evaluator):
        """Alt sınıflar tarafından uygulanacak düğüm değerlendirme arayüzü."""
        raise NotImplementedError


@dataclass(frozen=True)
class _PatternNode(_AstNode):
    """Tek bir dosya adı veya yol desenini temsil eden yaprak düğüm."""

    pattern: str
    compiled_regex: object = None

    def evaluate(self, evaluator):
        """Yaprak deseni verilen eşleştirici bağlamında değerlendirir."""
        return evaluator(self)


@dataclass(frozen=True)
class _NotNode(_AstNode):
    """Mantıksal NOT (değil) düğümü."""

    child: _AstNode

    def evaluate(self, evaluator):
        """Alt düğümün mantıksal tersini döndürür."""
        return not self.child.evaluate(evaluator)


@dataclass(frozen=True)
class _BinaryNode(_AstNode):
    """Mantıksal AND / OR ikili işlem düğümü."""

    op: str
    left: _AstNode
    right: _AstNode

    def evaluate(self, evaluator):
        """Kısa devre değerlendirme ile AND veya OR sonucunu döndürür."""
        if self.op == "AND":
            return self.left.evaluate(evaluator) and self.right.evaluate(evaluator)
        return self.left.evaluate(evaluator) or self.right.evaluate(evaluator)


class MaskSyntaxError(ValueError):
    """Kullanıcının girdiği maske veya Regex ifadesi geçersiz olduğunda fırlatılan hata."""


def _tokenize_mask_expression(raw_expr):
    """Maske metnini AND/OR/NOT, parantez, ';' veya ',' ve tırnaklı desen jetonlarına ayırır."""
    text = str(raw_expr or "").strip()
    if not text:
        return []

    tokens = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            tokens.append(_MaskToken("LPAREN", "("))
            i += 1
            continue
        if ch == ")":
            tokens.append(_MaskToken("RPAREN", ")"))
            i += 1
            continue
        if ch in (";", ","):
            tokens.append(_MaskToken("OR", "OR"))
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
                raise MaskSyntaxError("Kapatılmamış tırnak işareti bulundu.")
            i += 1
            val = "".join(buf).strip()
            if val:
                tokens.append(_MaskToken("PATTERN", val))
            continue

        start = i
        while i < n and not text[i].isspace() and text[i] not in ("(", ")", ";", ","):
            i += 1
        word = text[start:i]
        upper = word.upper()
        if upper in ("AND", "OR", "NOT"):
            tokens.append(_MaskToken(upper, upper))
        else:
            tokens.append(_MaskToken("PATTERN", word))

    # Ardışık ayrılmış klasik desen veya eksik operatör durumunda OR/AND bağlamını koru
    normalized = []
    for tok in tokens:
        if normalized:
            prev = normalized[-1]
            # Örn: "; ;" gibi ardışık OR tekrarlarını sadeleştir
            if prev.kind == "OR" and tok.kind == "OR":
                continue
            # Örn: "a.py b.py" veya "(a) (b)" arasında açık operatör yoksa OR varsay (NOT/LPAREN sonrası hariç)
            if prev.kind in ("PATTERN", "RPAREN") and tok.kind in ("PATTERN", "LPAREN", "NOT"):
                normalized.append(_MaskToken("OR", "OR"))
        normalized.append(tok)

    while normalized and normalized[0].kind == "OR":
        normalized.pop(0)
    while normalized and normalized[-1].kind == "OR":
        normalized.pop()
    return normalized


class _ExpressionParser:
    """Öncelik sırası NOT > AND > OR olan recursive-descent mantıksal maske ayrıştırıcısı."""

    def __init__(self, tokens, use_regex=False, case_sensitive=False, turkish_insensitive=False):
        """Ayrıştırıcıyı jeton listesi ve desen derleme seçenekleriyle başlatır."""
        self.tokens = tokens
        self.pos = 0
        self.use_regex = bool(use_regex)
        self.case_sensitive = bool(case_sensitive)
        self.turkish_insensitive = bool(turkish_insensitive)

    def _peek(self):
        """Mevcut jetonu ilerlemeden döndürür."""
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _consume(self):
        """Mevcut jetonu tüketir ve döndürür."""
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self):
        """Tüm ifadeyi ayrıştırıp kök AST düğümünü döndürür."""
        if not self.tokens:
            return None
        node = self._parse_or()
        if self._peek() is not None:
            raise MaskSyntaxError(f"Beklenmeyen ifade öğesi: '{self._peek().value}'")
        return node

    def _parse_or(self):
        """OR operatörünü ayrıştırır (en düşük öncelik)."""
        left = self._parse_and()
        while self._peek() is not None and self._peek().kind == "OR":
            self._consume()
            right = self._parse_and()
            left = _BinaryNode("OR", left, right)
        return left

    def _parse_and(self):
        """AND operatörünü ayrıştırır (orta öncelik)."""
        left = self._parse_not()
        while self._peek() is not None and self._peek().kind == "AND":
            self._consume()
            right = self._parse_not()
            left = _BinaryNode("AND", left, right)
        return left

    def _parse_not(self):
        """NOT tekli operatörünü ayrıştırır (en yüksek öncelik)."""
        if self._peek() is not None and self._peek().kind == "NOT":
            self._consume()
            return _NotNode(self._parse_not())
        return self._parse_primary()

    def _parse_primary(self):
        """Parantez içi grup veya tekil desen yaprağını ayrıştırır."""
        tok = self._peek()
        if tok is None:
            raise MaskSyntaxError("Operatör sonrasında beklenen maske deseni eksik.")
        if tok.kind == "LPAREN":
            self._consume()
            inner = self._parse_or()
            close_tok = self._peek()
            if close_tok is None or close_tok.kind != "RPAREN":
                raise MaskSyntaxError("Kapatılmamış '(' parantezi bulunuyor.")
            self._consume()
            return inner
        if tok.kind == "PATTERN":
            self._consume()
            return self._build_pattern_node(tok.value)
        raise MaskSyntaxError(f"Beklenmeyen operatör: '{tok.value}'")

    def _build_pattern_node(self, raw_pattern):
        """Tek bir desenden (gerekirse derlenmiş Regex ile) yaprak düğüm üretir."""
        pat = str(raw_pattern or "").strip()
        if self.use_regex:
            target_pat = pat
            if self.turkish_insensitive:
                target_pat = normalize_turkish_text(target_pat)
            flags = 0 if self.case_sensitive else re.IGNORECASE
            try:
                compiled = re.compile(target_pat, flags)
            except re.error as exc:
                raise MaskSyntaxError(f"Geçersiz Regex deseni '{pat}': {exc}") from exc
            return _PatternNode(pattern=pat, compiled_regex=compiled)
        return _PatternNode(pattern=pat, compiled_regex=None)


class CompiledMaskExpression:
    """Derlenmiş tek bir mantıksal maske ifadesini dosya adı/göreli yol üzerinde değerlendirir."""

    def __init__(
        self,
        expr_text,
        use_regex=False,
        case_sensitive=False,
        turkish_insensitive=False,
        auto_contains=True,
        match_full_path=False,
        empty_means_true=True,
    ):
        """Maske ifadesini derler; geçersiz ifadede MaskSyntaxError fırlatır."""
        self.expr_text = str(expr_text or "").strip()
        self.use_regex = bool(use_regex)
        self.case_sensitive = bool(case_sensitive)
        self.turkish_insensitive = bool(turkish_insensitive)
        self.auto_contains = bool(auto_contains)
        self.match_full_path = bool(match_full_path)
        self.empty_means_true = bool(empty_means_true)

        tokens = _tokenize_mask_expression(self.expr_text)
        parser = _ExpressionParser(
            tokens,
            use_regex=self.use_regex,
            case_sensitive=self.case_sensitive,
            turkish_insensitive=self.turkish_insensitive,
        )
        self._ast = parser.parse()

    def _prep_text(self, value):
        """Karşılaştırma seçeneklerine göre metni normalize eder."""
        out = str(value or "")
        if self.turkish_insensitive:
            out = normalize_turkish_text(out)
        if not self.case_sensitive:
            out = out.lower()
        return out

    def _match_leaf(self, node, file_name, rel_path):
        """Tek bir desen yaprağını dosya adı veya göreli yol üzerinde sınar."""
        name_cmp = self._prep_text(file_name)
        rel_cmp = self._prep_text(rel_path.replace("/", "\\").lstrip("\\"))

        if self.use_regex and node.compiled_regex is not None:
            if node.compiled_regex.search(name_cmp):
                return True
            return bool(self.match_full_path and node.compiled_regex.search(rel_cmp))

        pat_raw = node.pattern.replace("/", "\\").lstrip("\\")
        if pat_raw in ("*", "*.*"):
            return True

        pat_cmp = self._prep_text(pat_raw)
        has_wild = ("*" in pat_cmp) or ("?" in pat_cmp) or ("[" in pat_cmp and "]" in pat_cmp)
        if not has_wild and self.auto_contains:
            pat_cmp = f"*{pat_cmp}*"

        if "\\" in pat_cmp:
            if fnmatchcase(rel_cmp, pat_cmp):
                return True
            parts = [p for p in rel_cmp.split("\\") if p]
            return any(fnmatchcase("\\".join(parts[idx:]), pat_cmp) for idx in range(1, len(parts)))

        if fnmatchcase(name_cmp, pat_cmp):
            return True
        return bool(self.match_full_path and fnmatchcase(rel_cmp, pat_cmp))

    def matches(self, file_name, rel_path=""):
        """Dosya adı ve göreli yolun derlenmiş mantıksal maskeye uyup uymadığını döndürür."""
        if self._ast is None:
            return self.empty_means_true
        return bool(self._ast.evaluate(lambda leaf: self._match_leaf(leaf, file_name, rel_path)))


def validate_mask_expression(expr_text, use_regex=False):
    """Maske veya Regex ifadesinin geçerli olup olmadığını (geçerli_mi, hata_mesajı) olarak döndürür."""
    try:
        CompiledMaskExpression(expr_text, use_regex=use_regex)
        return True, ""
    except MaskSyntaxError as exc:
        return False, str(exc)


class MaskMatcher:
    """Include maske, Exclude maske ve hızlı dosya türü grubunu birlikte değerlendiren yardımcı sınıf."""

    def __init__(
        self,
        include_mask="*.*",
        exclude_mask="",
        file_type_group="all",
        use_regex=False,
        case_sensitive=False,
        turkish_insensitive=True,
        auto_contains=True,
        match_full_path=False,
    ):
        """Dahil etme, hariç tutma ve tür grubu kurallarını derleyerek başlatır."""
        self.file_type_group = file_type_group if file_type_group in FILE_TYPE_GROUPS else "all"
        self.include_expr = CompiledMaskExpression(
            include_mask,
            use_regex=use_regex,
            case_sensitive=case_sensitive,
            turkish_insensitive=turkish_insensitive,
            auto_contains=auto_contains,
            match_full_path=match_full_path,
            empty_means_true=True,
        )
        self.exclude_expr = CompiledMaskExpression(
            exclude_mask,
            use_regex=use_regex,
            case_sensitive=case_sensitive,
            turkish_insensitive=turkish_insensitive,
            auto_contains=auto_contains,
            match_full_path=match_full_path,
            empty_means_true=False,
        )

    def matches_type_group(self, file_name, is_folder):
        """Öğenin seçili hızlı dosya türü grubuna uyup uymadığını kontrol eder."""
        if self.file_type_group == "all":
            return True
        if self.file_type_group == "folder":
            return bool(is_folder)
        if is_folder:
            return False
        _, exts = FILE_TYPE_GROUPS[self.file_type_group]
        ext = ""
        dot_idx = file_name.rfind(".")
        if dot_idx != -1:
            ext = file_name[dot_idx:].lower()
        return ext in exts

    def matches(self, file_name, rel_path="", is_folder=False):
        """Öğenin tür grubu, Exclude ve Include kurallarına göre eşleşip eşleşmediğini döndürür."""
        if not self.matches_type_group(file_name, is_folder):
            return False
        if self.exclude_expr.matches(file_name, rel_path):
            return False
        return self.include_expr.matches(file_name, rel_path)


def _extract_leaf_extension(raw_pattern, auto_contains=True):
    """Tek bir maske yaprağı açıkça dosya uzantısı kısıtlıyorsa küçük harfli uzantıyı, aksi halde None döndürür."""
    pat = str(raw_pattern or "").strip().replace("/", "\\").lstrip("\\").lower()
    if not pat or pat in ("*", "*.*"):
        return None
    m = _LEAF_EXT_RE.search(pat)
    if not m:
        return None
    ext_body = m.group(1)
    ext = f".{ext_body}"
    has_wild = ("*" in pat) or ("?" in pat) or ("[" in pat and "]" in pat)
    if ext in _ALL_KNOWN_TYPE_EXTS:
        return ext
    if has_wild and not ext_body.isdigit():
        return ext
    if (not auto_contains) and (not ext_body.isdigit()):
        return ext
    return None


def _extract_possible_extensions(node, auto_contains=True):
    """AST düğümünün izin verebileceği uzantı kümesini çıkarır; uzantı kısıtı yoksa None döndürür."""
    if node is None:
        return None
    if isinstance(node, _PatternNode):
        ext = _extract_leaf_extension(node.pattern, auto_contains=auto_contains)
        return {ext} if ext else None
    if isinstance(node, _NotNode):
        return None
    if isinstance(node, _BinaryNode):
        left = _extract_possible_extensions(node.left, auto_contains=auto_contains)
        right = _extract_possible_extensions(node.right, auto_contains=auto_contains)
        if node.op == "OR":
            if left is None or right is None:
                return None
            return left | right
        if left is None:
            return right
        if right is None:
            return left
        return left & right
    return None


def detect_mask_type_conflict(
    include_mask,
    file_type_group="all",
    target_kind="files",
    use_regex=False,
    auto_contains=True,
):
    """Maske ifadesi, seçili dosya türü çipi ve hedef türü arasında çelişki varsa açıklama sözlüğü döndürür."""
    if file_type_group not in FILE_TYPE_GROUPS or file_type_group == "all":
        return None
    group_label, group_exts = FILE_TYPE_GROUPS[file_type_group]
    mask_str = str(include_mask or "").strip() or "*.*"

    if file_type_group == "folder":
        if target_kind == "files":
            return {
                "kind": "folder_target",
                "group_key": file_type_group,
                "group_label": group_label,
                "mask": mask_str,
                "reason": "'Klasör' türü seçili, ancak hedef türü 'Yalnızca Dosyalar' olarak ayarlı.",
            }
        if not use_regex:
            try:
                tokens = _tokenize_mask_expression(mask_str)
                ast_node = _ExpressionParser(tokens, use_regex=False).parse()
            except MaskSyntaxError:
                return None
            allowed = _extract_possible_extensions(ast_node, auto_contains=auto_contains)
            if allowed is not None:
                return {
                    "kind": "folder_ext",
                    "group_key": file_type_group,
                    "group_label": group_label,
                    "mask": mask_str,
                    "reason": f"'Klasör' türü seçili, ancak Maske kutusunda dosya uzantısı filtresi ('{mask_str}') bulunuyor.",
                }
        return None

    if target_kind == "folders":
        return {
            "kind": "file_group_folders_target",
            "group_key": file_type_group,
            "group_label": group_label,
            "mask": mask_str,
            "reason": f"'{group_label}' dosya türü seçili, ancak hedef türü 'Yalnızca Klasörler' olarak ayarlı.",
        }
    if use_regex:
        return None
    try:
        tokens = _tokenize_mask_expression(mask_str)
        ast_node = _ExpressionParser(tokens, use_regex=False).parse()
    except MaskSyntaxError:
        return None
    allowed = _extract_possible_extensions(ast_node, auto_contains=auto_contains)
    if allowed is not None and not (allowed & group_exts):
        return {
            "kind": "mask_ext",
            "group_key": file_type_group,
            "group_label": group_label,
            "mask": mask_str,
            "reason": f"Seçili dosya türü '{group_label}', ancak Maske kutusunda bu türle çelişen '{mask_str}' ifadesi bulunuyor.",
        }
    return None


def _adapt_leaf_pattern(raw_pattern, file_type_group, group_exts, auto_contains=True):
    """Tek bir maske yaprağının isim koşulunu koruyup çelişen uzantısını hedef türe göre uyarlar."""
    pat = str(raw_pattern or "").strip()
    ext = _extract_leaf_extension(pat, auto_contains=auto_contains)
    if ext is None:
        return pat
    if file_type_group != "folder" and ext in group_exts:
        return pat
    stem = pat[:-len(ext)]
    if file_type_group == "folder":
        if stem in ("", "*"):
            return "*.*"
        return stem
    if stem in ("", "*"):
        return "*.*"
    return f"{stem}.*"


def _adapt_mask_ast(node, file_type_group, group_exts, auto_contains=True):
    """Maske AST ağacını dolaşarak NOT dışlamalarına dokunmadan çelişen yaprakları uyarlar."""
    if node is None:
        return None
    if isinstance(node, _NotNode):
        return node
    if isinstance(node, _PatternNode):
        new_pat = _adapt_leaf_pattern(node.pattern, file_type_group, group_exts, auto_contains=auto_contains)
        return _PatternNode(pattern=new_pat, compiled_regex=None)
    if isinstance(node, _BinaryNode):
        left = _adapt_mask_ast(node.left, file_type_group, group_exts, auto_contains=auto_contains)
        right = _adapt_mask_ast(node.right, file_type_group, group_exts, auto_contains=auto_contains)
        l_any = isinstance(left, _PatternNode) and left.pattern in ("*", "*.*")
        r_any = isinstance(right, _PatternNode) and right.pattern in ("*", "*.*")
        if node.op == "OR":
            if l_any or r_any:
                return _PatternNode(pattern="*.*", compiled_regex=None)
            if left == right:
                return left
            return _BinaryNode("OR", left, right)
        if node.op == "AND":
            if l_any:
                return right
            if r_any:
                return left
            if left == right:
                return left
            return _BinaryNode("AND", left, right)
    return node


def _format_mask_ast(node, use_semicolon_or=True):
    """Uyarlanmış maske AST ağacını okunabilir ve geçerli maske metnine dönüştürür."""
    if node is None:
        return "*.*"
    if isinstance(node, _PatternNode):
        return f'"{node.pattern}"' if " " in node.pattern else node.pattern
    if isinstance(node, _NotNode):
        inner = _format_mask_ast(node.child, use_semicolon_or=False)
        if isinstance(node.child, _BinaryNode):
            return f"NOT ({inner})"
        return f"NOT {inner}"
    if isinstance(node, _BinaryNode):
        if node.op == "OR":
            if use_semicolon_or:
                leaves = []
                stack = [node]
                pure_or = True
                while stack:
                    cur = stack.pop()
                    if isinstance(cur, _BinaryNode) and cur.op == "OR":
                        stack.append(cur.right)
                        stack.append(cur.left)
                    elif isinstance(cur, _PatternNode):
                        leaves.append(_format_mask_ast(cur, use_semicolon_or=False))
                    else:
                        pure_or = False
                        break
                if pure_or and leaves:
                    deduped = list(dict.fromkeys(leaves))
                    return "; ".join(deduped)
            left_txt = _format_mask_ast(node.left, use_semicolon_or=False)
            right_txt = _format_mask_ast(node.right, use_semicolon_or=False)
            return f"{left_txt} OR {right_txt}"
        left_txt = _format_mask_ast(node.left, use_semicolon_or=False)
        right_txt = _format_mask_ast(node.right, use_semicolon_or=False)
        if isinstance(node.left, _BinaryNode) and node.left.op == "OR":
            left_txt = f"({left_txt})"
        if isinstance(node.right, _BinaryNode) and node.right.op == "OR":
            right_txt = f"({right_txt})"
        return f"{left_txt} AND {right_txt}"
    return "*.*"


def adapt_mask_for_type_group(
    include_mask,
    file_type_group="all",
    use_regex=False,
    auto_contains=True,
):
    """Çelişen maskeyi isim kısıtını koruyarak seçili dosya türü veya klasör için en yakın geçerli maskeye uyarlar."""
    mask_str = str(include_mask or "").strip() or "*.*"
    if file_type_group not in FILE_TYPE_GROUPS or file_type_group == "all" or use_regex:
        return mask_str
    _label, group_exts = FILE_TYPE_GROUPS[file_type_group]
    try:
        tokens = _tokenize_mask_expression(mask_str)
        ast_node = _ExpressionParser(tokens, use_regex=False).parse()
    except MaskSyntaxError:
        return "*.*"
    adapted_ast = _adapt_mask_ast(ast_node, file_type_group, group_exts, auto_contains=auto_contains)
    result = _format_mask_ast(adapted_ast).strip()
    return result or "*.*"
