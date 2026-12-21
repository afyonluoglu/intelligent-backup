import ast
import builtins
import keyword
import re

_IDENT_TOKEN_RE = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
_DUNDER_GLOBALS = frozenset({
    "__name__", "__file__", "__doc__", "__package__", "__spec__",
    "__builtins__", "__annotations__", "__cached__", "__loader__",
})


def _collect_target_names(target, bucket):
    """Atama, döngü veya with hedeflerinden tanımlanan değişken adlarını toplar."""
    if isinstance(target, ast.Name):
        bucket.add(target.id)
    elif isinstance(target, (ast.Tuple, ast.List)):
        for elt in target.elts:
            _collect_target_names(elt, bucket)
    elif isinstance(target, ast.Starred):
        _collect_target_names(target.value, bucket)


def _find_first_undefined_name(tree):
    """AST kapsam analizi ile tanımsız değişken/isim kullanımını (NameError) satır ve sütunuyla bulur."""
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
            return None

    builtin_scope = set(dir(builtins)) | _DUNDER_GLOBALS

    def _collect_scope_defs(stmts):
        defs = set()
        for st in stmts:
            if isinstance(st, ast.Import):
                for a in st.names:
                    defs.add(a.asname or a.name.split(".")[0])
            elif isinstance(st, ast.ImportFrom):
                for a in st.names:
                    if a.name != "*":
                        defs.add(a.asname or a.name)
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.add(st.name)
            elif isinstance(st, ast.Assign):
                for t in st.targets:
                    _collect_target_names(t, defs)
            elif isinstance(st, ast.AnnAssign):
                _collect_target_names(st.target, defs)
            elif isinstance(st, ast.AugAssign):
                _collect_target_names(st.target, defs)
            elif isinstance(st, (ast.For, ast.AsyncFor)):
                _collect_target_names(st.target, defs)
                defs.update(_collect_scope_defs(st.body))
                defs.update(_collect_scope_defs(st.orelse))
            elif isinstance(st, (ast.With, ast.AsyncWith)):
                for item in st.items:
                    if item.optional_vars is not None:
                        _collect_target_names(item.optional_vars, defs)
                defs.update(_collect_scope_defs(st.body))
            elif isinstance(st, (ast.If, ast.While)):
                defs.update(_collect_scope_defs(st.body))
                defs.update(_collect_scope_defs(st.orelse))
            elif isinstance(st, ast.Try):
                defs.update(_collect_scope_defs(st.body))
                defs.update(_collect_scope_defs(st.orelse))
                defs.update(_collect_scope_defs(st.finalbody))
                for h in st.handlers:
                    if h.name:
                        defs.add(h.name)
                    defs.update(_collect_scope_defs(h.body))
            elif isinstance(st, (ast.Global, ast.Nonlocal)):
                defs.update(st.names)
        return defs

    def _scan_expr(node, scopes):
        if node is None:
            return None
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if not any(node.id in sc for sc in scopes):
                return {
                    "valid": False,
                    "line": max(1, int(getattr(node, "lineno", 1) or 1)),
                    "col": max(1, int(getattr(node, "col_offset", 0) or 0) + 1),
                    "message": f"Tanımsız isim (NameError): '{node.id}'",
                }
            return None
        if isinstance(node, ast.NamedExpr):
            err = _scan_expr(node.value, scopes)
            if err:
                return err
            _collect_target_names(node.target, scopes[-1])
            return None
        if isinstance(node, ast.Lambda):
            l_defs = set()
            args = node.args
            for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
                l_defs.add(a.arg)
            if args.vararg:
                l_defs.add(args.vararg.arg)
            if args.kwarg:
                l_defs.add(args.kwarg.arg)
            for d in list(args.defaults) + [x for x in args.kw_defaults if x is not None]:
                err = _scan_expr(d, scopes)
                if err:
                    return err
            return _scan_expr(node.body, scopes + [l_defs])
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            c_defs = set()
            c_scopes = scopes + [c_defs]
            for gen in node.generators:
                err = _scan_expr(gen.iter, c_scopes)
                if err:
                    return err
                _collect_target_names(gen.target, c_defs)
                for cond in gen.ifs:
                    err = _scan_expr(cond, c_scopes)
                    if err:
                        return err
            if isinstance(node, ast.DictComp):
                return _scan_expr(node.key, c_scopes) or _scan_expr(node.value, c_scopes)
            return _scan_expr(node.elt, c_scopes)
        for child in ast.iter_child_nodes(node):
            err = _scan_expr(child, scopes)
            if err:
                return err
        return None

    def _scan_stmts(stmts, scopes):
        for st in stmts:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in st.decorator_list:
                    err = _scan_expr(dec, scopes)
                    if err:
                        return err
                fn_defs = _collect_scope_defs(st.body)
                args = st.args
                for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
                    fn_defs.add(a.arg)
                if args.vararg:
                    fn_defs.add(args.vararg.arg)
                if args.kwarg:
                    fn_defs.add(args.kwarg.arg)
                for d in list(args.defaults) + [x for x in args.kw_defaults if x is not None]:
                    err = _scan_expr(d, scopes)
                    if err:
                        return err
                err = _scan_stmts(st.body, scopes + [fn_defs])
                if err:
                    return err
            elif isinstance(st, ast.ClassDef):
                for dec in st.decorator_list:
                    err = _scan_expr(dec, scopes)
                    if err:
                        return err
                for base in st.bases:
                    err = _scan_expr(base, scopes)
                    if err:
                        return err
                cls_defs = _collect_scope_defs(st.body)
                err = _scan_stmts(st.body, scopes + [cls_defs])
                if err:
                    return err
            elif isinstance(st, (ast.If, ast.While)):
                err = _scan_expr(st.test, scopes) or _scan_stmts(st.body, scopes) or _scan_stmts(st.orelse, scopes)
                if err:
                    return err
            elif isinstance(st, (ast.For, ast.AsyncFor)):
                err = _scan_expr(st.iter, scopes) or _scan_stmts(st.body, scopes) or _scan_stmts(st.orelse, scopes)
                if err:
                    return err
            elif isinstance(st, (ast.With, ast.AsyncWith)):
                for item in st.items:
                    err = _scan_expr(item.context_expr, scopes)
                    if err:
                        return err
                err = _scan_stmts(st.body, scopes)
                if err:
                    return err
            elif isinstance(st, ast.Try):
                err = _scan_stmts(st.body, scopes)
                if err:
                    return err
                for h in st.handlers:
                    err = _scan_expr(h.type, scopes) or _scan_stmts(h.body, scopes)
                    if err:
                        return err
                err = _scan_stmts(st.orelse, scopes) or _scan_stmts(st.finalbody, scopes)
                if err:
                    return err
            elif not isinstance(st, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal)):
                err = _scan_expr(st, scopes)
                if err:
                    return err
        return None

    mod_defs = _collect_scope_defs(tree.body)
    return _scan_stmts(tree.body, [builtin_scope, mod_defs])


def check_python_syntax(code, filename="<editor>"):
    """Verilen Python kodunu ast.parse ve kapsam analiziyle denetler; SyntaxError veya tanımsız isim varsa döndürür."""
    try:
        tree = ast.parse(code or "", filename=filename)
    except (SyntaxError, IndentationError) as exc:
        line = max(1, int(exc.lineno or 1))
        col = max(1, int(exc.offset or 1))
        msg = str(exc.msg or exc).strip()
        return {"valid": False, "line": line, "col": col, "message": msg}
    undef = _find_first_undefined_name(tree)
    if undef:
        return undef
    return {"valid": True, "line": None, "col": None, "message": ""}


def extract_code_outline(code):
    """Python kodundaki ClassDef, FunctionDef ve AsyncFunctionDef düğümlerini hiyerarşik ve satır numaralı çıkarır."""
    try:
        tree = ast.parse(code or "")
    except (SyntaxError, IndentationError):
        return None

    items = []

    def _visit_body(stmts, depth):
        for node in stmts:
            if isinstance(node, ast.ClassDef):
                items.append({
                    "kind": "class",
                    "name": node.name,
                    "line": int(node.lineno),
                    "depth": depth,
                    "display": f"{'  ' * depth}🏛️ {node.name}  :{node.lineno}",
                })
                _visit_body(node.body, depth + 1)
            elif isinstance(node, ast.FunctionDef):
                items.append({
                    "kind": "def",
                    "name": node.name,
                    "line": int(node.lineno),
                    "depth": depth,
                    "display": f"{'  ' * depth}ƒ {node.name}()  :{node.lineno}",
                })
                _visit_body(node.body, depth + 1)
            elif isinstance(node, ast.AsyncFunctionDef):
                items.append({
                    "kind": "async_def",
                    "name": node.name,
                    "line": int(node.lineno),
                    "depth": depth,
                    "display": f"{'  ' * depth}⚡ {node.name}()  :{node.lineno}",
                })
                _visit_body(node.body, depth + 1)

    _visit_body(tree.body, 0)
    return items


def collect_completion_candidates(code, prefix="", max_items=40):
    """keyword, builtins, importlar ve AST/yerel tanımlardan önek eşleşen tamamlama adaylarını döndürür."""
    pref = str(prefix or "")
    pref_low = pref.lower()
    pool = set(keyword.kwlist)
    for bname in dir(builtins):
        if bname.startswith("_") and not pref.startswith("_"):
            continue
        pool.add(bname)

    try:
        tree = ast.parse(code or "")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    pool.add(alias.asname or alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name != "*":
                        pool.add(alias.asname or alias.name)
            elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                pool.add(node.name)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = node.args
                    for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
                        pool.add(a.arg)
                    if args.vararg:
                        pool.add(args.vararg.arg)
                    if args.kwarg:
                        pool.add(args.kwarg.arg)
            elif isinstance(node, ast.Name):
                pool.add(node.id)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                pool.add(node.name)
    except (SyntaxError, IndentationError):
        for ident in _IDENT_TOKEN_RE.findall(code or ""):
            pool.add(ident)

    if pref:
        exact_pref = sorted(s for s in pool if s.startswith(pref) and s != pref)
        ci_pref = sorted(s for s in pool if s.lower().startswith(pref_low) and not s.startswith(pref) and s != pref)
        ordered = exact_pref + ci_pref
    else:
        ordered = sorted(pool)
    return ordered[:max(1, int(max_items))]


from ib_editor.ib_py_module_graph import resolve_symbol_definition
from ib_editor.ib_py_symbol_resolver import (
    _GOTO_SKIP_WORDS,
    _collect_bindings_in_stmts,
    _extract_imports_and_bases,
    _find_definition_regex_fallback,
    _find_local_binding_in_function,
    _find_self_attr_in_class,
    _find_target_name_in_expr,
    _get_enclosing_class_node,
    _get_enclosing_function_nodes,
    _read_text_for_goto,
    extract_identifier_at_position,
    find_definition_in_code,
    resolve_local_module_file,
)

__all__ = [
    "check_python_syntax",
    "extract_code_outline",
    "collect_completion_candidates",
    "extract_identifier_at_position",
    "find_definition_in_code",
    "resolve_local_module_file",
    "resolve_symbol_definition",
]
