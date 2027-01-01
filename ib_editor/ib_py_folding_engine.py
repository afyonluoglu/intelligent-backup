"""Python Editör için UI/Tkinter bağımsız, AST + girinti yedekli kod katlama (folding) bölgesi analiz motoru."""

import ast
from dataclasses import dataclass
import re
from typing import Dict, Iterable, List, Optional, Set, Tuple

REGION_START_RE = re.compile(r"^\s*#\s*region\b(.*)$", re.IGNORECASE)
REGION_END_RE = re.compile(r"^\s*#\s*endregion\b", re.IGNORECASE)
FALLBACK_BLOCK_RE = re.compile(
    r"^(\s*)(class|async\s+def|def|if|elif|else|for|async\s+for|while|try|except|finally|with|async\s+with|match|case)\b.*:\s*(?:#.*)?$"
)

KIND_PRIORITY: Dict[str, int] = {
    "class": 7,
    "def": 6,
    "region": 5,
    "control": 4,
    "docstring": 3,
    "imports": 2,
    "literal": 1,
}


@dataclass(frozen=True)
class FoldRegion:
    """Tek bir katlanabilir kod bloğunun satır sınırlarını ve tür bilgisini tutar."""

    start_line: int
    end_line: int
    kind: str
    label: str = ""
    indent: int = 0

    @property
    def hidden_count(self) -> int:
        """Katlandığında gizlenecek satır sayısını döndürür."""
        return max(0, int(self.end_line) - int(self.start_line))


def _put_region(regions: Dict[int, FoldRegion], candidate: FoldRegion) -> None:
    """Aynı başlangıç satırı çakışıyorsa daha yüksek öncelikli katlama bölgesini korur."""
    if candidate.start_line < 1 or candidate.end_line <= candidate.start_line:
        return
    existing = regions.get(candidate.start_line)
    if existing is None:
        regions[candidate.start_line] = candidate
        return
    cur_prio = KIND_PRIORITY.get(candidate.kind, 0)
    old_prio = KIND_PRIORITY.get(existing.kind, 0)
    if cur_prio > old_prio:
        regions[candidate.start_line] = candidate
    elif cur_prio == old_prio and candidate.end_line > existing.end_line:
        regions[candidate.start_line] = candidate


def _extract_region_markers(lines: List[str], regions: Dict[int, FoldRegion]) -> None:
    """Yorum satırlarındaki `# region ...` ve `# endregion` çiftlerini iç içe destekle çıkarır."""
    stack: List[Tuple[int, str, int]] = []
    for idx, line in enumerate(lines, start=1):
        m_start = REGION_START_RE.match(line)
        if m_start:
            indent = len(line) - len(line.lstrip(" "))
            lbl = m_start.group(1).strip() or "region"
            stack.append((idx, lbl, indent))
            continue
        if REGION_END_RE.match(line) and stack:
            s_line, lbl, indent = stack.pop()
            if idx > s_line:
                _put_region(regions, FoldRegion(s_line, idx, "region", label=lbl, indent=indent))


def _find_clause_header_line(lines: List[str], body_first_line: int, keyword: str, min_line: int) -> Optional[int]:
    """Bir AST alt gövdesinden (else/finally) geriye doğru giderek ilgili başlık satırını bulur."""
    target_re = re.compile(rf"^\s*{keyword}\s*:\s*(?:#.*)?$")
    for ln in range(body_first_line - 1, max(0, min_line - 1), -1):
        if target_re.match(lines[ln - 1]):
            return ln
    return None


def _last_stmt_end_line(stmts: List[ast.stmt]) -> int:
    """İfade listesindeki son düğümün bitiş satır numarasını döndürür."""
    if not stmts:
        return 0
    return max(int(getattr(st, "end_lineno", getattr(st, "lineno", 0)) or 0) for st in stmts)


def _extract_import_groups(stmts: List[ast.stmt], regions: Dict[int, FoldRegion]) -> None:
    """Üst seviye ardışık 2 veya daha fazla import satırını tek katlanabilir grup olarak ekler."""
    grp_start = 0
    grp_end = 0
    grp_count = 0

    def _flush() -> None:
        if grp_count >= 2 and grp_end > grp_start:
            _put_region(regions, FoldRegion(grp_start, grp_end, "imports", label="imports", indent=0))

    for st in stmts:
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            s_ln = int(getattr(st, "lineno", 0) or 0)
            e_ln = int(getattr(st, "end_lineno", s_ln) or s_ln)
            if grp_count == 0:
                grp_start, grp_end, grp_count = s_ln, e_ln, 1
            elif s_ln <= grp_end + 1:
                grp_end = max(grp_end, e_ln)
                grp_count += 1
            else:
                _flush()
                grp_start, grp_end, grp_count = s_ln, e_ln, 1
        else:
            _flush()
            grp_start, grp_end, grp_count = 0, 0, 0
    _flush()


def _extract_ast_regions(tree: ast.Module, lines: List[str], regions: Dict[int, FoldRegion]) -> None:
    """AST ağacından sınıf, fonksiyon, kontrol akışı, docstring, import grubu ve çok satırlı literal bloklarını çıkarır."""
    _extract_import_groups(tree.body, regions)
    try_types = (ast.Try, getattr(ast, "TryStar")) if hasattr(ast, "TryStar") else (ast.Try,)
    match_cls = getattr(ast, "Match", None)
    case_cls = getattr(ast, "match_case", None)

    for node in ast.walk(tree):
        s_ln = int(getattr(node, "lineno", 0) or 0)
        e_ln = int(getattr(node, "end_lineno", 0) or 0)
        if not s_ln or not e_ln or e_ln <= s_ln:
            continue

        if isinstance(node, ast.ClassDef):
            _put_region(regions, FoldRegion(s_ln, e_ln, "class", label=node.name, indent=int(getattr(node, "col_offset", 0) or 0)))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            _put_region(regions, FoldRegion(s_ln, e_ln, "def", label=node.name, indent=int(getattr(node, "col_offset", 0) or 0)))
        elif isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.ExceptHandler) + try_types):
            _put_region(regions, FoldRegion(s_ln, e_ln, "control", label=type(node).__name__.lower(), indent=int(getattr(node, "col_offset", 0) or 0)))
            if hasattr(node, "orelse") and node.orelse:
                else_end = _last_stmt_end_line(node.orelse)
                first_else = int(getattr(node.orelse[0], "lineno", 0) or 0)
                else_hdr = _find_clause_header_line(lines, first_else, "else", s_ln)
                if else_hdr and else_end > else_hdr:
                    _put_region(regions, FoldRegion(else_hdr, else_end, "control", label="else", indent=int(getattr(node, "col_offset", 0) or 0)))
            if isinstance(node, try_types) and getattr(node, "finalbody", None):
                fin_end = _last_stmt_end_line(node.finalbody)
                first_fin = int(getattr(node.finalbody[0], "lineno", 0) or 0)
                fin_hdr = _find_clause_header_line(lines, first_fin, "finally", s_ln)
                if fin_hdr and fin_end > fin_hdr:
                    _put_region(regions, FoldRegion(fin_hdr, fin_end, "control", label="finally", indent=int(getattr(node, "col_offset", 0) or 0)))
        elif match_cls is not None and isinstance(node, match_cls):
            _put_region(regions, FoldRegion(s_ln, e_ln, "control", label="match", indent=int(getattr(node, "col_offset", 0) or 0)))
        elif case_cls is not None and isinstance(node, case_cls):
            _put_region(regions, FoldRegion(s_ln, e_ln, "control", label="case", indent=0))
        elif isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) and isinstance(node.value.value, str):
            _put_region(regions, FoldRegion(s_ln, e_ln, "docstring", label="docstring", indent=int(getattr(node, "col_offset", 0) or 0)))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            val = getattr(node, "value", None)
            if isinstance(val, (ast.Dict, ast.List, ast.Tuple, ast.Set)) and (e_ln - s_ln >= 3):
                _put_region(regions, FoldRegion(s_ln, e_ln, "literal", label=type(val).__name__.lower(), indent=int(getattr(node, "col_offset", 0) or 0)))


def _extract_indentation_fallback_regions(lines: List[str], regions: Dict[int, FoldRegion]) -> None:
    """AST ayrıştırması başarısız olduğunda (SyntaxError) girinti tabanlı katlanabilir blokları çıkarır."""
    total = len(lines)
    for idx, line in enumerate(lines, start=1):
        m = FALLBACK_BLOCK_RE.match(line)
        if not m:
            continue
        indent = len(m.group(1).expandtabs(4))
        kw_raw = re.sub(r"\s+", " ", m.group(2).strip().lower())
        if kw_raw == "class":
            kind = "class"
        elif "def" in kw_raw:
            kind = "def"
        else:
            kind = "control"
        end_line = idx
        for j in range(idx + 1, total + 1):
            nxt = lines[j - 1]
            stripped = nxt.strip()
            if not stripped or stripped.startswith("#"):
                continue
            nxt_indent = len(nxt[: len(nxt) - len(nxt.lstrip(" \t"))].expandtabs(4))
            if nxt_indent <= indent:
                break
            end_line = j
        if end_line > idx:
            _put_region(regions, FoldRegion(idx, end_line, kind, label=kw_raw, indent=indent))


def extract_python_fold_regions(source: str) -> Dict[int, FoldRegion]:
    """Verilen Python kaynak kodundaki tüm katlanabilir blokları başlangıç satırına göre haritalar."""
    text = str(source or "")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    regions: Dict[int, FoldRegion] = {}
    _extract_region_markers(lines, regions)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        _extract_indentation_fallback_regions(lines, regions)
        return regions
    _extract_ast_regions(tree, lines, regions)
    return regions


def find_enclosing_fold_start(regions: Dict[int, FoldRegion], line_no: int) -> Optional[int]:
    """Verilen satırın kendisini veya onu kapsayan en içteki katlanabilir bloğun başlangıç satırını döndürür."""
    if not regions:
        return None
    ln = int(line_no)
    if ln in regions:
        return ln
    containing = [r for r in regions.values() if r.start_line <= ln <= r.end_line]
    if not containing:
        return None
    containing.sort(key=lambda r: (r.start_line, -(r.end_line - r.start_line)), reverse=True)
    return containing[0].start_line


def filter_regions_by_kind(regions: Dict[int, FoldRegion], kinds: Iterable[str]) -> List[int]:
    """Verilen türlere uyan katlanabilir blokların başlangıç satırlarını artan sırada döndürür."""
    kind_set = {str(k).lower() for k in kinds}
    return sorted(ln for ln, r in regions.items() if r.kind.lower() in kind_set)


def remap_folded_lines(old_folded: Iterable[int], new_regions: Dict[int, FoldRegion]) -> Set[int]:
    """Yeni bölge haritasında hâlâ geçerli olan katlı başlangıç satırlarını döndürür."""
    return {int(ln) for ln in old_folded if int(ln) in new_regions}
