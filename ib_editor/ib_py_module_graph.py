"""Python editörü için çok katmanlı kalıtım (Mixin/MRO), re-export ve geçişli modül grafiği çözümleyicisi."""

import ast
from collections import deque
import os

from ib_editor.ib_py_symbol_resolver import (
    _collect_bindings_in_stmts,
    _extract_imports_and_bases,
    _find_self_attr_in_class,
    _get_enclosing_class_node,
    _read_text_for_goto,
    find_definition_in_code,
    resolve_local_module_file,
)


def _extract_module_graph_info(code):
    """Kod içindeki import haritalarını ve tüm sınıfların taban (Mixin) listelerini tek geçişte çıkarır."""
    from_imports = {}
    module_imports = {}
    class_bases = {}
    try:
        tree = ast.parse(code or "")
    except (SyntaxError, IndentationError):
        return from_imports, module_imports, class_bases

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
        elif isinstance(node, ast.ClassDef):
            bases = []
            for base in node.bases:
                if isinstance(base, ast.Name):
                    bases.append(base.id)
                elif isinstance(base, ast.Attribute):
                    if isinstance(base.value, ast.Name):
                        bases.append(f"{base.value.id}.{base.attr}")
                    else:
                        bases.append(base.attr)
            class_bases.setdefault(node.name, bases)
    return from_imports, module_imports, class_bases


def _find_member_in_class_def(code, class_name, symbol_name):
    """Yalnızca belirtilen sınıf tanımı gövdesi ve self/cls öznitelikleri içinde sembolü arar."""
    if not code or not class_name or not symbol_name:
        return False, None
    try:
        tree = ast.parse(code)
    except (SyntaxError, IndentationError):
        return False, None

    target_cls = None
    for st in tree.body:
        if isinstance(st, ast.ClassDef) and st.name == class_name:
            target_cls = st
            break
    if target_cls is None:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == class_name:
                target_cls = node
                break
    if target_cls is None:
        return False, None

    for st in target_cls.body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and st.name == symbol_name:
            return True, {"line": int(st.lineno), "col": int(st.col_offset), "kind": type(st).__name__}
    cls_bindings = []
    _collect_bindings_in_stmts(target_cls.body, symbol_name, cls_bindings)
    if cls_bindings:
        cls_bindings.sort(key=lambda b: (b[0], b[1]))
        return True, {"line": cls_bindings[0][0], "col": cls_bindings[0][1], "kind": cls_bindings[0][2]}
    return True, _find_self_attr_in_class(target_cls, symbol_name)


def _is_same_file_path(path_a, path_b):
    """İki dosya yolunun aynı dosyayı gösterip göstermediğini işletim sistemi kurallarına göre karşılaştırır."""
    if not path_a or not path_b:
        return False
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))


def _resolve_class_member_recursive(
    class_name,
    file_path,
    code,
    symbol_name,
    origin_file_path,
    visited_classes=None,
    max_depth=6,
):
    """Çok katmanlı sınıf ve Mixin kalıtım zinciri (MRO) üzerinde metot/üye tanımını döngü korumalı arar."""
    if max_depth <= 0 or not class_name or not file_path:
        return None
    if visited_classes is None:
        visited_classes = set()
    visit_key = (os.path.normcase(os.path.abspath(file_path)), class_name)
    if visit_key in visited_classes:
        return None
    visited_classes.add(visit_key)

    class_found, hit = _find_member_in_class_def(code, class_name, symbol_name)
    if hit:
        return {
            "file_path": file_path,
            "line": hit["line"],
            "col": hit["col"],
            "in_current_file": _is_same_file_path(file_path, origin_file_path),
        }

    from_imports, module_imports, class_bases = _extract_module_graph_info(code)
    if not class_found and class_name in from_imports:
        mod_str, orig_name, lvl = from_imports[class_name]
        next_file = resolve_local_module_file(mod_str, file_path, level=lvl)
        if next_file:
            return _resolve_class_member_recursive(
                orig_name,
                next_file,
                _read_text_for_goto(next_file),
                symbol_name,
                origin_file_path,
                visited_classes=visited_classes,
                max_depth=max_depth - 1,
            )
        return None

    if not class_found:
        return None

    for base_ref in class_bases.get(class_name, ()):
        if "." in base_ref:
            mod_alias, base_cls = base_ref.rsplit(".", 1)
            if mod_alias in module_imports:
                next_file = resolve_local_module_file(module_imports[mod_alias], file_path)
                if next_file:
                    res = _resolve_class_member_recursive(
                        base_cls,
                        next_file,
                        _read_text_for_goto(next_file),
                        symbol_name,
                        origin_file_path,
                        visited_classes=visited_classes,
                        max_depth=max_depth - 1,
                    )
                    if res:
                        return res
        elif base_ref in class_bases:
            res = _resolve_class_member_recursive(
                base_ref,
                file_path,
                code,
                symbol_name,
                origin_file_path,
                visited_classes=visited_classes,
                max_depth=max_depth - 1,
            )
            if res:
                return res
        elif base_ref in from_imports:
            mod_str, orig_name, lvl = from_imports[base_ref]
            next_file = resolve_local_module_file(mod_str, file_path, level=lvl)
            if next_file:
                res = _resolve_class_member_recursive(
                    orig_name,
                    next_file,
                    _read_text_for_goto(next_file),
                    symbol_name,
                    origin_file_path,
                    visited_classes=visited_classes,
                    max_depth=max_depth - 1,
                )
                if res:
                    return res
    return None


def _resolve_imported_symbol_recursive(
    mod_str,
    orig_name,
    from_file_path,
    origin_file_path,
    level=0,
    sub_qualifier=None,
    visited=None,
    max_depth=5,
):
    """İmport edilen sembolü doğrudan hedef modülde veya zincirleme re-export/kalıtım üzerinden çözümler."""
    if max_depth <= 0 or not from_file_path:
        return None
    if visited is None:
        visited = set()

    mod_file = resolve_local_module_file(mod_str, from_file_path, level=level)
    if mod_file:
        v_key = (os.path.normcase(os.path.abspath(mod_file)), orig_name, sub_qualifier)
        if v_key in visited:
            return None
        visited.add(v_key)
        mod_code = _read_text_for_goto(mod_file)

        if sub_qualifier:
            cls_hit = _resolve_class_member_recursive(
                sub_qualifier,
                mod_file,
                mod_code,
                orig_name,
                origin_file_path,
                max_depth=max_depth,
            )
            if cls_hit:
                return cls_hit

        hit = find_definition_in_code(mod_code, orig_name, cursor_line=1, qualifier=sub_qualifier)
        if hit:
            return {
                "file_path": mod_file,
                "line": hit["line"],
                "col": hit["col"],
                "in_current_file": _is_same_file_path(mod_file, origin_file_path),
            }

        if not sub_qualifier:
            mod_from_imports, mod_imports, _ = _extract_module_graph_info(mod_code)
            if orig_name in mod_from_imports:
                next_mod, next_orig, next_lvl = mod_from_imports[orig_name]
                reexp = _resolve_imported_symbol_recursive(
                    next_mod,
                    next_orig,
                    mod_file,
                    origin_file_path,
                    level=next_lvl,
                    visited=visited,
                    max_depth=max_depth - 1,
                )
                if reexp:
                    return reexp
            elif orig_name in mod_imports:
                target_mod = resolve_local_module_file(mod_imports[orig_name], mod_file)
                if target_mod:
                    return {
                        "file_path": target_mod,
                        "line": 1,
                        "col": 0,
                        "in_current_file": _is_same_file_path(target_mod, origin_file_path),
                    }

    if not sub_qualifier and orig_name:
        sub_mod = f"{mod_str}.{orig_name}" if mod_str else orig_name
        sub_file = resolve_local_module_file(sub_mod, from_file_path, level=level)
        if sub_file:
            return {
                "file_path": sub_file,
                "line": 1,
                "col": 0,
                "in_current_file": _is_same_file_path(sub_file, origin_file_path),
            }
    return None


def _search_transitive_local_imports(
    from_imports,
    module_imports,
    current_file_path,
    symbol_name,
    max_depth=3,
    max_files=40,
):
    """Doğrudan importlardan başlayarak sınırlı derinlikte (BFS) yerel proje modüllerinde sembol arar."""
    queue = deque()
    for mod_str, _orig, lvl in from_imports.values():
        queue.append((mod_str, current_file_path, lvl, 1))
    for mod_str in module_imports.values():
        queue.append((mod_str, current_file_path, 0, 1))

    visited = set()
    origin_norm = os.path.normcase(os.path.abspath(current_file_path))
    visited.add(origin_norm)

    while queue and len(visited) <= max_files:
        mod_str, base_file, lvl, depth = queue.popleft()
        mod_file = resolve_local_module_file(mod_str, base_file, level=lvl)
        if not mod_file:
            continue
        norm_mod = os.path.normcase(os.path.abspath(mod_file))
        if norm_mod in visited:
            continue
        visited.add(norm_mod)

        mod_code = _read_text_for_goto(mod_file)
        hit = find_definition_in_code(mod_code, symbol_name, cursor_line=1)
        if hit:
            return {"file_path": mod_file, "line": hit["line"], "col": hit["col"], "in_current_file": False}

        if depth < max_depth:
            next_from, next_mods, _ = _extract_module_graph_info(mod_code)
            for n_mod, _n_orig, n_lvl in next_from.values():
                queue.append((n_mod, mod_file, n_lvl, depth + 1))
            for n_mod in next_mods.values():
                queue.append((n_mod, mod_file, 0, depth + 1))
    return None


def resolve_symbol_definition(code, current_file_path, symbol_name, cursor_line=1, qualifier=None):
    """Sembolün tanımını aktif dosyada, çok katmanlı kalıtım/Mixin zincirinde veya proje içi modüllerde çözümler."""
    if not symbol_name:
        return None

    local_hit = find_definition_in_code(code, symbol_name, cursor_line=cursor_line, qualifier=qualifier)
    if local_hit:
        return {
            "file_path": current_file_path or "",
            "line": local_hit["line"],
            "col": local_hit["col"],
            "in_current_file": True,
        }

    if not current_file_path:
        return None

    from_imports, module_imports, class_bases = _extract_module_graph_info(code)
    _legacy_from, _legacy_mods, enclosing_bases = _extract_imports_and_bases(code, cursor_line=cursor_line)

    enclosing_cls_bases = list(enclosing_bases)
    try:
        tree = ast.parse(code or "")
        enc_cls = _get_enclosing_class_node(tree, cursor_line)
        if enc_cls is not None and enc_cls.name in class_bases:
            enclosing_cls_bases = class_bases[enc_cls.name]
    except (SyntaxError, IndentationError):
        pass

    if qualifier is None and symbol_name in from_imports:
        mod_str, orig_name, lvl = from_imports[symbol_name]
        hit = _resolve_imported_symbol_recursive(mod_str, orig_name, current_file_path, current_file_path, level=lvl)
        if hit:
            return hit

    if qualifier is None and symbol_name in module_imports:
        mod_file = resolve_local_module_file(module_imports[symbol_name], current_file_path)
        if mod_file:
            return {"file_path": mod_file, "line": 1, "col": 0, "in_current_file": False}

    if qualifier and qualifier in module_imports:
        hit = _resolve_imported_symbol_recursive(
            module_imports[qualifier],
            symbol_name,
            current_file_path,
            current_file_path,
        )
        if hit:
            return hit

    if qualifier and qualifier in from_imports:
        mod_str, orig_name, lvl = from_imports[qualifier]
        hit = _resolve_imported_symbol_recursive(
            mod_str,
            symbol_name,
            current_file_path,
            current_file_path,
            level=lvl,
            sub_qualifier=orig_name,
        )
        if hit:
            return hit
        sub_mod = f"{mod_str}.{orig_name}" if mod_str else orig_name
        hit_sub = _resolve_imported_symbol_recursive(sub_mod, symbol_name, current_file_path, current_file_path, level=lvl)
        if hit_sub:
            return hit_sub

    if qualifier in ("self", "cls") and enclosing_cls_bases:
        for base_ref in enclosing_cls_bases:
            if "." in base_ref:
                mod_alias, base_cls = base_ref.rsplit(".", 1)
                if mod_alias in module_imports:
                    next_file = resolve_local_module_file(module_imports[mod_alias], current_file_path)
                    if next_file:
                        hit = _resolve_class_member_recursive(
                            base_cls,
                            next_file,
                            _read_text_for_goto(next_file),
                            symbol_name,
                            current_file_path,
                        )
                        if hit:
                            return hit
            elif base_ref in class_bases:
                hit = _resolve_class_member_recursive(
                    base_ref,
                    current_file_path,
                    code,
                    symbol_name,
                    current_file_path,
                )
                if hit:
                    return hit
            elif base_ref in from_imports:
                mod_str, orig_name, lvl = from_imports[base_ref]
                next_file = resolve_local_module_file(mod_str, current_file_path, level=lvl)
                if next_file:
                    hit = _resolve_class_member_recursive(
                        orig_name,
                        next_file,
                        _read_text_for_goto(next_file),
                        symbol_name,
                        current_file_path,
                    )
                    if hit:
                        return hit

    return _search_transitive_local_imports(from_imports, module_imports, current_file_path, symbol_name)
