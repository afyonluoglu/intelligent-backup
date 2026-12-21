"""Python editörü için tek dosya içi AST sembol konumu, yerel kapsam ve modül yolu çözümleyicisi."""

import ast
import keyword
import os
import re

_GOTO_SKIP_WORDS = frozenset(keyword.kwlist) | {"self", "cls", "True", "False", "None"}


def extract_identifier_at_position(line_text, col):
    """Satır ve 0-tabanlı sütun konumundaki Python sembolünü, sınırlarını ve varsa nokta öncesi niteleyicisini döndürür."""
    if not line_text or col < 0:
        return None
    n = len(line_text)
    pos = min(col, n - 1) if n > 0 else 0
    if not (line_text[pos].isalnum() or line_text[pos] == "_"):
        if pos > 0 and (line_text[pos - 1].isalnum() or line_text[pos - 1] == "_"):
            pos -= 1
        else:
            return None
    s = pos
    while s > 0 and (line_text[s - 1].isalnum() or line_text[s - 1] == "_"):
        s -= 1
    e = pos + 1
    while e < n and (line_text[e].isalnum() or line_text[e] == "_"):
        e += 1
    word = line_text[s:e]
    if not word or word[0].isdigit() or word in _GOTO_SKIP_WORDS:
        return None

    qualifier = None
    k = s - 1
    while k >= 0 and line_text[k] in " \t":
        k -= 1
    if k >= 0 and line_text[k] == ".":
        k -= 1
        while k >= 0 and line_text[k] in " \t":
            k -= 1
        q_end = k + 1
        while k >= 0 and (line_text[k].isalnum() or line_text[k] == "_"):
            k -= 1
        q_word = line_text[k + 1:q_end]
        if q_word and not q_word[0].isdigit():
            qualifier = q_word

    return {"word": word, "start_col": s, "end_col": e, "qualifier": qualifier}


def _find_definition_regex_fallback(code, symbol_name):
    """Geçici sözdizimi hatası durumunda regex ile def/async def/class tanım satırını bulur."""
    pat = re.compile(rf"^([ \t]*)(?:async[ \t]+)?(?:def|class)[ \t]+{re.escape(symbol_name)}\b", re.MULTILINE)
    m = pat.search(code or "")
    if not m:
        return None
    line_no = code.count("\n", 0, m.start()) + 1
    return {"line": line_no, "col": len(m.group(1)), "kind": "regex"}


def _get_enclosing_class_node(tree, cursor_line):
    """Verilen satır numarasını kapsayan en içteki ast.ClassDef düğümünü döndürür."""
    best = None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            start_ln = int(getattr(node, "lineno", 0) or 0)
            end_ln = int(getattr(node, "end_lineno", start_ln) or start_ln)
            if start_ln <= cursor_line <= end_ln:
                if best is None or start_ln >= int(best.lineno):
                    best = node
    return best


def _get_enclosing_function_nodes(tree, cursor_line):
    """Verilen satır numarasını kapsayan FunctionDef/AsyncFunctionDef düğümlerini en içten en dışa sıralı döndürür."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start_ln = int(getattr(node, "lineno", 0) or 0)
            end_ln = int(getattr(node, "end_lineno", start_ln) or start_ln)
            if start_ln <= cursor_line <= end_ln:
                found.append(node)
    found.sort(key=lambda nd: int(getattr(nd, "lineno", 0) or 0), reverse=True)
    return found


def _find_target_name_in_expr(target_expr, symbol_name):
    """Atama/döngü hedef ifadesinde (Name, Tuple, List, Starred) aranan değişken adını bulursa AST düğümünü döndürür."""
    if isinstance(target_expr, ast.Name) and target_expr.id == symbol_name:
        return target_expr
    if isinstance(target_expr, (ast.Tuple, ast.List)):
        for elt in target_expr.elts:
            hit = _find_target_name_in_expr(elt, symbol_name)
            if hit is not None:
                return hit
    if isinstance(target_expr, ast.Starred):
        return _find_target_name_in_expr(target_expr.value, symbol_name)
    return None


def _collect_bindings_in_stmts(stmts, symbol_name, out):
    """Deyim listesinde (alt fonksiyon/sınıf gövdelerine girmeden) sembolün yerel/blok tanımlarını toplar."""
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if st.name == symbol_name:
                out.append((int(st.lineno), int(st.col_offset), type(st).__name__))
            continue
        if isinstance(st, ast.Assign):
            for tgt in st.targets:
                hit = _find_target_name_in_expr(tgt, symbol_name)
                if hit is not None:
                    out.append((int(hit.lineno), int(hit.col_offset), "Assign"))
        elif isinstance(st, ast.AnnAssign):
            hit = _find_target_name_in_expr(st.target, symbol_name)
            if hit is not None:
                out.append((int(hit.lineno), int(hit.col_offset), "AnnAssign"))
        elif isinstance(st, (ast.For, ast.AsyncFor)):
            hit = _find_target_name_in_expr(st.target, symbol_name)
            if hit is not None:
                out.append((int(hit.lineno), int(hit.col_offset), "For"))
            _collect_bindings_in_stmts(st.body, symbol_name, out)
            _collect_bindings_in_stmts(st.orelse, symbol_name, out)
        elif isinstance(st, (ast.With, ast.AsyncWith)):
            for item in st.items:
                if item.optional_vars is not None:
                    hit = _find_target_name_in_expr(item.optional_vars, symbol_name)
                    if hit is not None:
                        out.append((int(hit.lineno), int(hit.col_offset), "With"))
            _collect_bindings_in_stmts(st.body, symbol_name, out)
        elif isinstance(st, ast.If):
            _collect_bindings_in_stmts(st.body, symbol_name, out)
            _collect_bindings_in_stmts(st.orelse, symbol_name, out)
        elif isinstance(st, ast.While):
            _collect_bindings_in_stmts(st.body, symbol_name, out)
            _collect_bindings_in_stmts(st.orelse, symbol_name, out)
        elif isinstance(st, ast.Try):
            _collect_bindings_in_stmts(st.body, symbol_name, out)
            for h in st.handlers:
                if h.name == symbol_name:
                    out.append((int(h.lineno), int(h.col_offset), "ExceptHandler"))
                _collect_bindings_in_stmts(h.body, symbol_name, out)
            _collect_bindings_in_stmts(st.orelse, symbol_name, out)
            _collect_bindings_in_stmts(st.finalbody, symbol_name, out)
        elif hasattr(ast, "Match") and isinstance(st, ast.Match):
            for case in st.cases:
                _collect_bindings_in_stmts(case.body, symbol_name, out)


def _find_local_binding_in_function(func_node, symbol_name):
    """Tek bir fonksiyon/metot kapsamında (parametreler ve yerel/blok atamaları dahil) ilk tanım konumunu döndürür."""
    bindings = []
    args = func_node.args
    all_args = list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)
    if args.vararg:
        all_args.append(args.vararg)
    if args.kwarg:
        all_args.append(args.kwarg)
    for arg in all_args:
        if arg.arg == symbol_name:
            bindings.append((int(getattr(arg, "lineno", func_node.lineno)), int(getattr(arg, "col_offset", 0)), "arg"))
    _collect_bindings_in_stmts(func_node.body, symbol_name, bindings)
    if not bindings:
        return None
    bindings.sort(key=lambda b: (b[0], b[1]))
    ln, col, kind = bindings[0]
    return {"line": ln, "col": col, "kind": kind}


def _find_self_attr_in_class(cls_node, attr_name):
    """Sınıf metotlarında (öncelikle __init__ içinde) self.<attr> veya cls.<attr> atamasının tanım satırını bulur."""
    methods = [st for st in cls_node.body if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef))]
    methods.sort(key=lambda m: (0 if m.name == "__init__" else 1, int(m.lineno)))
    for meth in methods:
        for node in ast.walk(meth):
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if (
                        isinstance(tgt, ast.Attribute)
                        and tgt.attr == attr_name
                        and isinstance(tgt.value, ast.Name)
                        and tgt.value.id in ("self", "cls")
                    ):
                        return {"line": int(tgt.lineno), "col": int(tgt.col_offset), "kind": "SelfAttr"}
            elif isinstance(node, ast.AnnAssign):
                tgt = node.target
                if (
                    isinstance(tgt, ast.Attribute)
                    and tgt.attr == attr_name
                    and isinstance(tgt.value, ast.Name)
                    and tgt.value.id in ("self", "cls")
                ):
                    return {"line": int(tgt.lineno), "col": int(tgt.col_offset), "kind": "SelfAttr"}
    return None


def find_definition_in_code(code, symbol_name, cursor_line=1, qualifier=None):
    """Verilen Python kaynak kodunda sembolün (metot, fonksiyon, sınıf, yerel/parametre değişken, sınıf sabiti veya self özniteliği) tanım satırını bulur."""
    if not code or not symbol_name:
        return None
    try:
        tree = ast.parse(code)
    except (SyntaxError, IndentationError):
        return _find_definition_regex_fallback(code, symbol_name)

    def _find_in_class(cls_node):
        for st in cls_node.body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and st.name == symbol_name:
                return {"line": int(st.lineno), "col": int(st.col_offset), "kind": type(st).__name__}
        cls_bindings = []
        _collect_bindings_in_stmts(cls_node.body, symbol_name, cls_bindings)
        if cls_bindings:
            cls_bindings.sort(key=lambda b: (b[0], b[1]))
            return {"line": cls_bindings[0][0], "col": cls_bindings[0][1], "kind": cls_bindings[0][2]}
        return _find_self_attr_in_class(cls_node, symbol_name)

    enclosing_cls = _get_enclosing_class_node(tree, cursor_line)

    if qualifier in ("self", "cls") and enclosing_cls is not None:
        hit = _find_in_class(enclosing_cls)
        if hit:
            return hit

    if qualifier and qualifier not in ("self", "cls"):
        for st in tree.body:
            if isinstance(st, ast.ClassDef) and st.name == qualifier:
                hit = _find_in_class(st)
                if hit:
                    return hit

    if qualifier is None:
        enclosing_funcs = _get_enclosing_function_nodes(tree, cursor_line)
        for fn in enclosing_funcs:
            hit = _find_local_binding_in_function(fn, symbol_name)
            if hit:
                return hit

        if enclosing_cls is not None and not enclosing_funcs:
            cls_bindings = []
            _collect_bindings_in_stmts(enclosing_cls.body, symbol_name, cls_bindings)
            if cls_bindings:
                cls_bindings.sort(key=lambda b: (b[0], b[1]))
                return {"line": cls_bindings[0][0], "col": cls_bindings[0][1], "kind": cls_bindings[0][2]}

        mod_bindings = []
        _collect_bindings_in_stmts(tree.body, symbol_name, mod_bindings)
        if mod_bindings:
            mod_bindings.sort(key=lambda b: (b[0], b[1]))
            return {"line": mod_bindings[0][0], "col": mod_bindings[0][1], "kind": mod_bindings[0][2]}

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == symbol_name:
            return {"line": int(node.lineno), "col": int(node.col_offset), "kind": type(node).__name__}
    return None


def _extract_imports_and_bases(code, cursor_line=1):
    """Kod içindeki import/from-import eşlemelerini ve aktif sınıfın temel (Mixin) sınıflarını çıkarır."""
    from_imports = {}
    module_imports = {}
    enclosing_bases = []
    try:
        tree = ast.parse(code or "")
    except (SyntaxError, IndentationError):
        return from_imports, module_imports, enclosing_bases

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local_name = alias.asname or alias.name.split(".")[0]
                module_imports[local_name] = alias.name
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            lvl = int(node.level or 0)
            for alias in node.names:
                if alias.name == "*":
                    continue
                local_name = alias.asname or alias.name
                from_imports[local_name] = (mod, alias.name, lvl)

    enclosing_cls = _get_enclosing_class_node(tree, cursor_line)
    if enclosing_cls is not None:
        for base in enclosing_cls.bases:
            if isinstance(base, ast.Name):
                enclosing_bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                enclosing_bases.append(base.attr)
    return from_imports, module_imports, enclosing_bases


def resolve_local_module_file(module_str, current_file_path, level=0):
    """Proje içi Python modül adını (örn. ib_core.ib_models) mevcut dosya konumuna göre yerel .py yoluna çözümler."""
    if not current_file_path:
        return None
    cur_dir = os.path.dirname(os.path.abspath(current_file_path))
    rel_parts = [p for p in (module_str or "").split(".") if p]

    search_roots = []
    if level > 0:
        base = cur_dir
        for _ in range(level - 1):
            base = os.path.dirname(base)
        search_roots.append(base)
    else:
        walk_dir = cur_dir
        for _ in range(4):
            if walk_dir and walk_dir not in search_roots:
                search_roots.append(walk_dir)
            parent = os.path.dirname(walk_dir)
            if not parent or parent == walk_dir:
                break
            walk_dir = parent

    for root_dir in search_roots:
        if not rel_parts:
            cand_init = os.path.join(root_dir, "__init__.py")
            if os.path.isfile(cand_init):
                return os.path.normpath(cand_init)
            continue
        cand_py = os.path.join(root_dir, *rel_parts) + ".py"
        if os.path.isfile(cand_py):
            return os.path.normpath(cand_py)
        cand_pkg = os.path.join(root_dir, *rel_parts, "__init__.py")
        if os.path.isfile(cand_pkg):
            return os.path.normpath(cand_pkg)
    return None


def _read_text_for_goto(file_path):
    """Tanıma gitme analizi için hedef .py dosyasını güvenli biçimde okur."""
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""
