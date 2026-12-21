"""JSON Görüntüleyici ve Editör için UI'dan bağımsız saf Python doğrulama, istatistik, biçimlendirme ve satır eşleme motoru."""

import copy
import csv
import io
import json
import os
import re
from ib_core import ib_safety_utils

JSON_FILE_EXTENSIONS = (".json", ".jsonl", ".ndjson")
PROTECTED_JSON_CONTEXTS = frozenset({"mtp_temp", "backup_version"})
VALID_JSON_CONTEXTS = frozenset({"local", "mtp_temp", "backup_version"})

_SIMPLE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_JSON_SCAN_TOKEN_RE = re.compile(
    r'(?P<string>"(?:\\.|[^"\\])*")'
    r"|(?P<lbrace>\{)"
    r"|(?P<rbrace>\})"
    r"|(?P<lbracket>\[)"
    r"|(?P<rbracket>\])"
    r"|(?P<colon>:)"
    r"|(?P<comma>,)"
    r"|(?P<primitive>-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|\btrue\b|\bfalse\b|\bnull\b)"
)


def detect_json_source_context(file_path, source_context=None):
    """JSON dosyasının yerel, MTP geçici önizleme veya yedek sürümü bağlamında açıldığını belirler."""
    if source_context is not None:
        ctx = str(source_context).strip().lower()
        if ctx in VALID_JSON_CONTEXTS:
            return ctx
    if file_path:
        session_dir = getattr(ib_safety_utils, "_SESSION_PREVIEW_DIR", None)
        if session_dir and os.path.isdir(session_dir):
            try:
                abs_file = os.path.abspath(os.path.normpath(file_path))
                abs_sess = os.path.abspath(os.path.normpath(session_dir))
                if os.path.normcase(os.path.commonpath([abs_file, abs_sess])) == os.path.normcase(abs_sess):
                    return "mtp_temp"
            except ValueError:
                pass
    return "local"


def translate_json_error(raw_msg):
    """Standart json.JSONDecodeError mesajını kullanıcı dostu Türkçe açıklamaya çevirir."""
    msg = str(raw_msg or "").strip()
    low = msg.lower()
    mapping = (
        ("expecting ',' delimiter", "Eksik virgül (',') veya kapatılmamış öğe"),
        ("expecting ':' delimiter", "Anahtardan sonra iki nokta (':') bekleniyor"),
        ("expecting property name enclosed in double quotes", "Çift tırnaklı anahtar adı bekleniyor (sonda fazla virgül olabilir)"),
        ("expecting value", "Geçerli bir JSON değeri bekleniyor"),
        ("extra data", "Geçerli JSON yapısından sonra fazladan veri var"),
        ("unterminated string", "Kapatılmamış metin tırnağı ('\"')"),
        ("invalid control character", "Metin içinde geçersiz kontrol karakteri"),
        ("invalid \\escape", "Geçersiz kaçış dizisi ('\\')"),
    )
    for needle, tr_text in mapping:
        if needle in low:
            return tr_text
    return msg or "JSON sözdizimi hatası"


def format_jsonpath(path_parts):
    """Düğüm yolu parçalarından (str/int) standart JSONPath ifadesi (örn. $.profiles[0].name) üretir."""
    if not path_parts:
        return "$"
    out = ["$"]
    for part in path_parts:
        if isinstance(part, int):
            out.append(f"[{part}]")
        else:
            key = str(part)
            if _SIMPLE_IDENT_RE.match(key):
                out.append(f".{key}")
            else:
                escaped = key.replace("\\", "\\\\").replace("'", "\\'")
                out.append(f"['{escaped}']")
    return "".join(out)


def compute_json_stats(data):
    """Ayrıştırılmış JSON verisinin anahtar, nesne, dizi sayısı ve maksimum derinliğini yığınla hesaplar."""
    stats = {"keys": 0, "objects": 0, "arrays": 0, "max_depth": 0}
    if data is None and not isinstance(data, (dict, list)):
        return stats
    stack = [(data, 1 if isinstance(data, (dict, list)) else 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > stats["max_depth"]:
            stats["max_depth"] = depth
        if isinstance(cur, dict):
            stats["objects"] += 1
            stats["keys"] += len(cur)
            for val in cur.values():
                if isinstance(val, (dict, list)):
                    stack.append((val, depth + 1))
        elif isinstance(cur, list):
            stats["arrays"] += 1
            for item in cur:
                if isinstance(item, (dict, list)):
                    stack.append((item, depth + 1))
    return stats


def is_minified_json_text(text, stats=None):
    """Geçerli bir JSON metninin sıkıştırılmış (uzun tek/iki satırlı) olup olmadığını belirler."""
    raw = (text or "").strip()
    if len(raw) < 160:
        return False
    non_empty_lines = [ln for ln in raw.splitlines() if ln.strip()]
    if len(non_empty_lines) > 2:
        return False
    if stats is None:
        return True
    return bool(stats.get("keys", 0) >= 3 or stats.get("arrays", 0) >= 1 or stats.get("objects", 0) >= 2)


def _offset_to_line_col(text, offset):
    """0-tabanlı karakter konumunu 1-tabanlı (satır, sütun) çiftine dönüştürür."""
    pos = max(0, min(len(text), int(offset)))
    line_no = text.count("\n", 0, pos) + 1
    last_nl = text.rfind("\n", 0, pos)
    col_no = (pos - last_nl) if last_nl != -1 else (pos + 1)
    return line_no, col_no


def _scan_json_structure(text):
    """Tek geçişli JSON belirteç taramasıyla her düğüm yolunun satır haritasını ve tekrarlanan anahtarları çıkarır."""
    line_map = {}
    duplicates = []
    # Yığın öğesi: dict {'kind': 'obj'|'arr', 'path': tuple, 'expect_key': bool, 'pending_key': str|None, 'seen_keys': set, 'idx': int}
    stack = []
    tokens = list(_JSON_SCAN_TOKEN_RE.finditer(text or ""))
    tok_count = len(tokens)

    for i, m in enumerate(tokens):
        kind = m.lastgroup
        pos = m.start()
        line_no, col_no = _offset_to_line_col(text, pos)

        if kind == "lbrace":
            if not stack:
                path = ()
                line_map["$"] = line_no
            else:
                top = stack[-1]
                if top["kind"] == "obj" and top["pending_key"] is not None:
                    path = top["path"] + (top["pending_key"],)
                    top["pending_key"] = None
                elif top["kind"] == "arr":
                    path = top["path"] + (top["idx"],)
                    line_map.setdefault(format_jsonpath(path), line_no)
                    top["idx"] += 1
                else:
                    path = top["path"]
            stack.append({"kind": "obj", "path": path, "expect_key": True, "pending_key": None, "seen_keys": set()})

        elif kind == "rbrace":
            if stack and stack[-1]["kind"] == "obj":
                stack.pop()

        elif kind == "lbracket":
            if not stack:
                path = ()
                line_map["$"] = line_no
            else:
                top = stack[-1]
                if top["kind"] == "obj" and top["pending_key"] is not None:
                    path = top["path"] + (top["pending_key"],)
                    top["pending_key"] = None
                elif top["kind"] == "arr":
                    path = top["path"] + (top["idx"],)
                    line_map.setdefault(format_jsonpath(path), line_no)
                    top["idx"] += 1
                else:
                    path = top["path"]
            stack.append({"kind": "arr", "path": path, "idx": 0})

        elif kind == "rbracket":
            if stack and stack[-1]["kind"] == "arr":
                stack.pop()

        elif kind == "comma":
            if stack and stack[-1]["kind"] == "obj":
                stack[-1]["expect_key"] = True
                stack[-1]["pending_key"] = None

        elif kind == "colon":
            if stack and stack[-1]["kind"] == "obj":
                stack[-1]["expect_key"] = False

        elif kind == "string":
            next_is_colon = (i + 1 < tok_count) and (tokens[i + 1].lastgroup == "colon")
            if stack and stack[-1]["kind"] == "obj" and stack[-1]["expect_key"] and next_is_colon:
                try:
                    key_name = json.loads(m.group(0))
                except json.JSONDecodeError:
                    key_name = m.group(0)[1:-1]
                top = stack[-1]
                child_path = top["path"] + (key_name,)
                jpath = format_jsonpath(child_path)
                if key_name in top["seen_keys"]:
                    duplicates.append({"key": key_name, "path": jpath, "line": line_no, "col": col_no})
                else:
                    top["seen_keys"].add(key_name)
                line_map[jpath] = line_no
                top["pending_key"] = key_name
                top["expect_key"] = False
            elif stack:
                top = stack[-1]
                if top["kind"] == "obj" and top["pending_key"] is not None:
                    top["pending_key"] = None
                elif top["kind"] == "arr":
                    child_path = top["path"] + (top["idx"],)
                    line_map.setdefault(format_jsonpath(child_path), line_no)
                    top["idx"] += 1
            else:
                line_map.setdefault("$", line_no)

        elif kind == "primitive":
            if stack:
                top = stack[-1]
                if top["kind"] == "obj" and top["pending_key"] is not None:
                    top["pending_key"] = None
                elif top["kind"] == "arr":
                    child_path = top["path"] + (top["idx"],)
                    line_map.setdefault(format_jsonpath(child_path), line_no)
                    top["idx"] += 1
            else:
                line_map.setdefault("$", line_no)

    return line_map, duplicates


def build_json_line_map(text):
    """JSON metnindeki her düğüm yolunu (JSONPath -> 1-tabanlı satır no) sözlük olarak döndürür."""
    line_map, _dups = _scan_json_structure(text)
    return line_map


def validate_json_text(text):
    """JSON metnini doğrular; ayrıştırılmış veriyi, hata konumunu, mükerrer anahtarları ve istatistikleri döndürür."""
    raw = text or ""
    if not raw.strip():
        return {
            "valid": False,
            "data": None,
            "error": {"line": 1, "col": 1, "pos": 0, "msg": "Empty document", "msg_tr": "JSON belgesi boş"},
            "duplicates": [],
            "stats": {"keys": 0, "objects": 0, "arrays": 0, "max_depth": 0},
            "is_minified": False,
        }

    hook_duplicates = []

    def _pairs_hook(pairs):
        obj = {}
        seen = set()
        for k, v in pairs:
            if k in seen:
                hook_duplicates.append(k)
            else:
                seen.add(k)
            obj[k] = v
        return obj

    try:
        parsed = json.loads(raw, object_pairs_hook=_pairs_hook)
    except json.JSONDecodeError as exc:
        return {
            "valid": False,
            "data": None,
            "error": {
                "line": int(exc.lineno or 1),
                "col": int(exc.colno or 1),
                "pos": int(exc.pos or 0),
                "msg": str(exc.msg or ""),
                "msg_tr": translate_json_error(exc.msg),
            },
            "duplicates": [],
            "stats": {"keys": 0, "objects": 0, "arrays": 0, "max_depth": 0},
            "is_minified": False,
        }

    stats = compute_json_stats(parsed)
    duplicates = []
    if hook_duplicates:
        _lmap, duplicates = _scan_json_structure(raw)

    return {
        "valid": True,
        "data": parsed,
        "error": None,
        "duplicates": duplicates,
        "stats": stats,
        "is_minified": is_minified_json_text(raw, stats=stats),
    }


def format_json_text(text, indent=2, sort_keys=False):
    """Geçerli JSON metnini seçilen girinti ve isteğe bağlı alfabetik anahtar sıralamasıyla biçimlendirir."""
    res = validate_json_text(text)
    if not res["valid"]:
        return None, res["error"]
    formatted = json.dumps(res["data"], indent=max(1, int(indent)), ensure_ascii=False, sort_keys=bool(sort_keys))
    return formatted + "\n", None


def minify_json_text(text):
    """Geçerli JSON metnini gereksiz tüm boşluk ve satır sonlarını kaldırarak tek satıra sıkıştırır."""
    res = validate_json_text(text)
    if not res["valid"]:
        return None, res["error"]
    minified = json.dumps(res["data"], separators=(",", ":"), ensure_ascii=False)
    return minified, None


def repair_json_text(text, indent=2):
    """String içlerini koruyarak // ve /* */ yorumlarını, tek tırnakları ve sondaki fazla virgülleri temizleyip standart JSON üretir."""
    raw = text or ""
    out = []
    n = len(raw)
    i = 0
    comments_removed = 0
    single_quotes_fixed = 0
    trailing_commas_removed = 0

    # 1. Geçiş: Yorumları temizle ve tek tırnaklı metinleri çift tırnağa çevir (çift tırnak içi korunur)
    while i < n:
        ch = raw[i]
        if ch == '"':
            j = i + 1
            while j < n:
                if raw[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if raw[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(raw[i:j])
            i = j
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "/":
            comments_removed += 1
            nl = raw.find("\n", i + 2)
            i = n if nl == -1 else nl
            continue
        if ch == "/" and i + 1 < n and raw[i + 1] == "*":
            comments_removed += 1
            end_blk = raw.find("*/", i + 2)
            i = n if end_blk == -1 else end_blk + 2
            continue
        if ch == "'":
            single_quotes_fixed += 1
            buf = ['"']
            j = i + 1
            while j < n:
                c2 = raw[j]
                if c2 == "\\" and j + 1 < n:
                    nxt = raw[j + 1]
                    buf.append("'" if nxt == "'" else "\\" + nxt)
                    j += 2
                    continue
                if c2 == '"':
                    buf.append('\\"')
                    j += 1
                    continue
                if c2 == "'":
                    j += 1
                    break
                buf.append(c2)
                j += 1
            buf.append('"')
            out.append("".join(buf))
            i = j
            continue
        out.append(ch)
        i += 1

    stage1 = "".join(out)

    # 2. Geçiş: String dışında } veya ] öncesindeki sondaki fazla virgülleri temizle
    out2 = []
    m = len(stage1)
    i = 0
    while i < m:
        ch = stage1[i]
        if ch == '"':
            j = i + 1
            while j < m:
                if stage1[j] == "\\" and j + 1 < m:
                    j += 2
                    continue
                if stage1[j] == '"':
                    j += 1
                    break
                j += 1
            out2.append(stage1[i:j])
            i = j
            continue
        if ch == ",":
            k = i + 1
            while k < m and stage1[k] in " \t\r\n":
                k += 1
            if k < m and stage1[k] in "}]":
                trailing_commas_removed += 1
                i += 1
                continue
        out2.append(ch)
        i += 1

    cleaned = "".join(out2)
    formatted, err = format_json_text(cleaned, indent=indent)
    summary = {
        "comments_removed": comments_removed,
        "trailing_commas_removed": trailing_commas_removed,
        "single_quotes_fixed": single_quotes_fixed,
    }
    return formatted, summary, err


def parse_typed_json_value(type_name, raw_text):
    """Düğüm düzenleme/ekleme diyalogundan gelen metni seçilen JSON tipine dönüştürür; (ok, deger, hata_mesaji) döndürür."""
    t = str(type_name or "string").strip().lower()
    txt = "" if raw_text is None else str(raw_text)
    if t == "string":
        return True, txt, None
    if t == "null":
        return True, None, None
    if t == "boolean":
        low = txt.strip().lower()
        if low in ("true", "1", "evet", "yes"):
            return True, True, None
        if low in ("false", "0", "hayir", "hayır", "no"):
            return True, False, None
        return False, None, "Boolean değeri 'true' veya 'false' olmalıdır."
    if t == "number":
        s = txt.strip()
        try:
            val = float(s) if ("." in s or "e" in s.lower()) else int(s)
            return True, val, None
        except ValueError:
            return False, None, "Geçerli bir sayı girin (örn. 42 veya 3.14)."
    if t in ("object", "array"):
        s = txt.strip() or ("{}" if t == "object" else "[]")
        try:
            parsed = json.loads(s)
        except json.JSONDecodeError as exc:
            return False, None, translate_json_error(exc.msg)
        expected = dict if t == "object" else list
        if not isinstance(parsed, expected):
            want = "nesne ({...})" if t == "object" else "dizi ([...])"
            return False, None, f"Geçerli bir JSON {want} girin."
        return True, parsed, None
    return False, None, f"Bilinmeyen JSON tipi: {t}"


def _resolve_node_by_path(root, path_tuple):
    """Kök JSON verisinde verilen yol tuple'ındaki hedef düğümü döndürür."""
    cur = root
    for part in path_tuple:
        cur = cur[part]
    return cur


def mutate_json_node(data, path_tuple, action, *, key=None, value=None, new_key=None):
    """JSON veri ağacında ekleme/düzenleme/silme işlemini kopya üzerinde gerçekleştirir; (yeni_veri, hedef_yol, hata) döndürür."""
    cloned = copy.deepcopy(data)
    path = tuple(path_tuple or ())
    try:
        if action == "add":
            target = _resolve_node_by_path(cloned, path)
            if isinstance(target, dict):
                k = str(key if key is not None else "")
                if not k:
                    return None, path, "Nesneye eklenecek anahtar adı boş olamaz."
                if k in target:
                    return None, path, f"'{k}' anahtarı bu nesnede zaten mevcut."
                target[k] = value
                return cloned, path + (k,), None
            if isinstance(target, list):
                target.append(value)
                return cloned, path + (len(target) - 1,), None
            return None, path, "Yalnızca nesne ({}) veya dizi ([]) düğümlerine öğe eklenebilir."

        if action == "edit":
            if not path:
                return value, (), None
            parent = _resolve_node_by_path(cloned, path[:-1])
            last = path[-1]
            if isinstance(parent, dict):
                target_k = str(new_key) if (new_key is not None and str(new_key) != "") else str(last)
                if target_k != last:
                    if target_k in parent:
                        return None, path, f"'{target_k}' anahtarı zaten mevcut."
                    rebuilt = {}
                    for k, v in parent.items():
                        if k == last:
                            rebuilt[target_k] = value
                        else:
                            rebuilt[k] = v
                    parent.clear()
                    parent.update(rebuilt)
                    return cloned, path[:-1] + (target_k,), None
                parent[last] = value
                return cloned, path, None
            if isinstance(parent, list):
                parent[int(last)] = value
                return cloned, path, None
            return None, path, "Düğüm düzenlenemedi."

        if action == "delete":
            if not path:
                return None, (), "Kök (root) düğüm silinemez."
            parent = _resolve_node_by_path(cloned, path[:-1])
            last = path[-1]
            if isinstance(parent, dict):
                del parent[last]
            elif isinstance(parent, list):
                parent.pop(int(last))
            return cloned, path[:-1], None
    except (KeyError, IndexError, TypeError) as exc:
        return None, path, str(exc)
    return None, path, f"Geçersiz işlem: {action}"


def _jsonpath_pattern_to_regex(query_str):
    """Basit JSONPath kalıbını (örn. *.target_dir, profiles[*].name, ..enabled) düzenli ifadeye çevirir."""
    q = (query_str or "").strip()
    if q.startswith("$"):
        q = q[1:]
    if q.startswith(".."):
        tail = re.escape(q[2:]).replace(r"\*", "[^.\\[\\]]*")
        return re.compile(rf"(?:^|\.|\[){tail}$", re.IGNORECASE)
    if q.startswith("."):
        q = q[1:]
    # '*' jokerini tek segmentle, '[*]' jokerini herhangi bir dizi indeksiyle eşleştir
    escaped = re.escape(q)
    escaped = escaped.replace(r"\[\*\]", r"\[\d+\]")
    escaped = escaped.replace(r"\*", r"[^.\[\]]+")
    return re.compile(rf"^\$\.?{escaped}$", re.IGNORECASE)


def _preview_json_val(val):
    """Sorgu sonuç listesi ve tablo hücreleri için kısa değer özeti üretir."""
    if isinstance(val, dict):
        return f"{{{len(val)} anahtar}}"
    if isinstance(val, list):
        return f"[{len(val)} öğe]"
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return "null"
    s = str(val).replace("\n", " ")
    return s if len(s) <= 72 else s[:69] + "..."


def query_json_nodes(data, query_str, line_map=None, max_results=300):
    """JSONPath kalıbı (*.key, profiles[0], ..enabled) veya anahtar/değer metniyle eşleşen düğümleri döndürür."""
    q = (query_str or "").strip()
    if not q:
        return []
    lmap = line_map or {}
    is_path_mode = any(ch in q for ch in ("$", "*", "..", "[")) or ("." in q and " " not in q)
    pat = _jsonpath_pattern_to_regex(q) if is_path_mode else None
    q_low = q.lower()

    results = []
    stack = [((), "root", data)]
    while stack and len(results) < max_results:
        path, key_lbl, cur = stack.pop()
        jpath = format_jsonpath(path)
        matched = False
        if pat is not None:
            matched = bool(pat.search(jpath))
        else:
            if q_low in str(key_lbl).lower() or q_low in jpath.lower():
                matched = True
            elif not isinstance(cur, (dict, list)) and q_low in _preview_json_val(cur).lower():
                matched = True
        if matched and path:
            results.append({
                "path": path,
                "jpath": jpath,
                "key": str(key_lbl),
                "value_preview": _preview_json_val(cur),
                "line": int(lmap.get(jpath, 1)),
            })
        if isinstance(cur, dict):
            for k, v in reversed(list(cur.items())):
                stack.append((path + (str(k),), str(k), v))
        elif isinstance(cur, list):
            for idx in range(len(cur) - 1, -1, -1):
                stack.append((path + (idx,), f"[{idx}]", cur[idx]))
    return results


def _is_object_array(val):
    """Değerin boş olmayan ve en az bir sözlük (object) içeren liste olup olmadığını döndürür."""
    return isinstance(val, list) and len(val) > 0 and any(isinstance(it, dict) for it in val)


def extract_table_dataset(data, selected_path=()):
    """Seçili düğüm nesne dizisiyse sütun/satır veri setini; değilse belgedeki en yakın uygun diziyi önerir."""
    sel_val = None
    try:
        sel_val = _resolve_node_by_path(data, tuple(selected_path or ()))
    except (KeyError, IndexError, TypeError):
        sel_val = data
        selected_path = ()

    if _is_object_array(sel_val):
        columns = []
        seen_cols = set()
        for item in sel_val:
            if isinstance(item, dict):
                for k in item.keys():
                    ks = str(k)
                    if ks not in seen_cols:
                        seen_cols.add(ks)
                        columns.append(ks)
        rows = []
        base = tuple(selected_path or ())
        for idx, item in enumerate(sel_val):
            row_dict = item if isinstance(item, dict) else {"value": item}
            rows.append((idx, row_dict, base + (idx,)))
        if not columns:
            columns = ["value"]
        return {
            "ok": True,
            "path": base,
            "jpath": format_jsonpath(base),
            "columns": columns,
            "rows": rows,
            "suggestion_path": None,
            "suggestion_jpath": None,
        }

    # En yakın uygun nesne dizisini genişlik öncelikli (BFS) bul
    suggestion = None
    queue = [((), data)]
    while queue:
        p, cur = queue.pop(0)
        if _is_object_array(cur):
            suggestion = p
            break
        if isinstance(cur, dict):
            for k, v in cur.items():
                if isinstance(v, (dict, list)):
                    queue.append((p + (str(k),), v))
        elif isinstance(cur, list):
            for idx, v in enumerate(cur):
                if isinstance(v, (dict, list)):
                    queue.append((p + (idx,), v))

    return {
        "ok": False,
        "path": tuple(selected_path or ()),
        "jpath": format_jsonpath(selected_path or ()),
        "columns": [],
        "rows": [],
        "suggestion_path": suggestion,
        "suggestion_jpath": format_jsonpath(suggestion) if suggestion is not None else None,
    }


def export_table_to_csv_text(columns, rows):
    """Tablo sütun ve satırlarından Excel uyumlu (UTF-8) CSV metni üretir."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(list(columns))
    for _idx, row_dict, _path in rows:
        vals = []
        for col in columns:
            v = row_dict.get(col, "")
            if isinstance(v, (dict, list)):
                vals.append(json.dumps(v, ensure_ascii=False))
            elif v is None:
                vals.append("")
            else:
                vals.append(v)
        writer.writerow(vals)
    return buf.getvalue()

