import ast
import difflib
import getpass
import io
import json
import os
import re
import socket
import traceback
from contextlib import redirect_stdout
from datetime import datetime
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_windows_reserved_name

def _safe_rule_import(name, *args, **kwargs):
    """Sandbox içinde yalnızca datetime biçimlendirmesinin gerektirdiği dahili time/_strptime modüllerine izin verir."""
    if name in ("time", "_strptime"):
        return __import__(name, *args, **kwargs)
    raise ImportError(f"Güvenlik engeli: '{name}' modülü Python hedef kurallarında içe aktarılamaz.")


_SAFE_RULE_BUILTINS = {
    "__import__": _safe_rule_import,
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict,
    "enumerate": enumerate, "float": float, "int": int, "isinstance": isinstance,
    "len": len, "list": list, "max": max, "min": min, "print": print,
    "range": range, "round": round, "set": set, "sorted": sorted,
    "str": str, "sum": sum, "tuple": tuple, "zip": zip,
}

_FORBIDDEN_AST_NODES = tuple(
    n for n in (
        ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal,
        ast.ClassDef, ast.AsyncFunctionDef, ast.Await, ast.Yield, ast.YieldFrom,
        ast.With, ast.AsyncWith, ast.Try, getattr(ast, "TryStar", None),
        ast.Raise, ast.Delete,
    )
    if n is not None
)

_FORBIDDEN_AST_LABELS = {
    ast.Import: "import",
    ast.ImportFrom: "from ... import",
    ast.Global: "global",
    ast.Nonlocal: "nonlocal",
    ast.ClassDef: "class",
    ast.AsyncFunctionDef: "async def",
    ast.Await: "await",
    ast.Yield: "yield",
    ast.YieldFrom: "yield from",
    ast.With: "with",
    ast.AsyncWith: "async with",
    ast.Try: "try/except",
    ast.Raise: "raise",
    ast.Delete: "del",
}
if hasattr(ast, "TryStar"):
    _FORBIDDEN_AST_LABELS[ast.TryStar] = "try/except*"

_KNOWN_RULE_SUGGESTIONS = tuple(sorted(set(_SAFE_RULE_BUILTINS.keys()) | {
    "re", "datetime", "ctx", "result",
    "name", "stem", "ext", "category", "size_bytes", "size_mb",
    "dt", "run_dt", "device", "device_type", "profile",
    "src_folder", "rel_path", "user", "pc", "size_bucket",
    "usb_name", "usb_serial",
} - {"__import__"}))

_FORBIDDEN_RULE_NAMES = frozenset({
    "__import__", "eval", "exec", "compile", "open", "input",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "dir",
    "type", "object", "super", "breakpoint", "memoryview",
    "os", "sys", "subprocess", "shutil", "pathlib", "ctypes", "socket",
    "builtins", "importlib",
})


class _SafeRegexProxy:
    """Python hedef kuralları için yalnızca güvenli regex işlemlerini sunan kısıtlı vekil sınıf."""

    IGNORECASE = re.IGNORECASE
    sub = staticmethod(re.sub)
    search = staticmethod(re.search)
    match = staticmethod(re.match)
    findall = staticmethod(re.findall)
    split = staticmethod(re.split)


def inspect_profiles_json_python_rules(file_path):
    """Profil JSON dosyasında Python hedef kuralı içeren profillerin adlarını liste olarak döndürür."""
    with open(file_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if not isinstance(payload, dict) or not isinstance(payload.get("profiles"), list):
        return []
    flagged = []
    for item in payload["profiles"]:
        if not isinstance(item, dict):
            continue
        opts = item.get("options") if isinstance(item.get("options"), dict) else {}
        if opts.get("template_mode") == "python" or str(opts.get("python_rule_code") or "").strip():
            pname = str(item.get("name") or "").strip() or "(Adsız Profil)"
            flagged.append(pname)
    return flagged

TR_MONTHS_SHORT = {
    1: "Oca", 2: "Sub", 3: "Mar", 4: "Nis", 5: "May", 6: "Haz",
    7: "Tem", 8: "Agu", 9: "Eyl", 10: "Eki", 11: "Kas", 12: "Ara",
}

DEFAULT_PYTHON_RULE_CODE = (
    "# Örnek: Yıla ve dosya kategorisine göre klasörle, 100 MB üstünü ayrı klasöre al\n"
    "if size_mb >= 100:\n"
    "    result = f\"{dt:%Y}/Buyuk_Dosyalar/{category}\"\n"
    "else:\n"
    "    result = f\"{dt:%Y}/{dt:%Y-%m}/{category}\"\n"
)


class TemplateEngine:
    """Hedef klasör için dinamik token şablonlarını ve çok satırlı Python kurallarını değerlendiren motor."""

    @staticmethod
    def sanitize_rel_path(rel_path):
        """Üretilen göreli klasör yolunu Windows için güvenli ve geçerli hale getirir."""
        if not rel_path:
            return ""
        raw_parts = re.split(r'[\\/]+', str(rel_path).strip())
        clean_parts = []
        for part in raw_parts:
            p = re.sub(r'[<>:"|?*]', "_", part).strip().strip(".")
            if p and p not in (".", ".."):
                if is_windows_reserved_name(p):
                    p = f"_{p}"
                clean_parts.append(p)
        return os.path.join(*clean_parts) if clean_parts else ""

    @staticmethod
    def get_size_bucket(size_bytes):
        """Dosya boyutuna göre okunabilir boyut grubu etiketi döndürür."""
        mb = (size_bytes or 0) / (1024 * 1024)
        if mb < 1:
            return "Kucuk_0-1MB"
        if mb <= 50:
            return "Orta_1-50MB"
        return "Buyuk_50MB+"

    @classmethod
    def _get_cached_user_and_pc(cls):
        """İşletim sistemi kullanıcı adı ve bilgisayar adını oturum boyunca tek sefer önbellekler."""
        if not hasattr(cls, "_cached_user_pc"):
            try:
                user_name = getpass.getuser()
            except Exception:
                user_name = "user"
            try:
                pc_name = socket.gethostname()
            except Exception:
                pc_name = "PC"
            cls._cached_user_pc = (user_name, pc_name)
        return cls._cached_user_pc

    @classmethod
    def build_context(cls, file_name, size_bytes=0, dt=None, device="", device_type="MTP",
                      profile="", src_folder="", rel_path="", run_dt=None,
                      usb_name="", usb_serial=""):
        """Şablon ve Python kodu değerlendirmesi için bağlam sözlüğü oluşturur."""
        dt = dt or datetime.now()
        run_dt = run_dt or datetime.now()
        stem, ext_dot = os.path.splitext(file_name or "")
        ext = ext_dot.lstrip(".").lower()
        category = MTPService.get_file_type(ext_dot.lower())
        rel_dir = os.path.dirname(rel_path or "").replace("/", "\\").strip("\\")
        cached_user, cached_pc = cls._get_cached_user_and_pc()

        return {
            "name": file_name or "",
            "stem": stem,
            "ext": ext,
            "category": category,
            "size_bytes": int(size_bytes or 0),
            "size_mb": round((size_bytes or 0) / (1024 * 1024), 3),
            "dt": dt,
            "run_dt": run_dt,
            "device": device or "Cihaz",
            "device_type": device_type or "MTP",
            "profile": profile or "Profil",
            "src_folder": src_folder or "",
            "rel_path": rel_dir,
            "user": cached_user,
            "pc": cached_pc,
            "size_bucket": cls.get_size_bucket(size_bytes),
            "usb_name": str(usb_name or "").strip(),
            "usb_serial": str(usb_serial or "").strip(),
        }

    @classmethod
    def render_tokens(cls, template_str, ctx):
        """Süslü parantezli dinamik değişkenleri bağlam değerleriyle değiştirir."""
        dt = ctx["dt"]
        run_dt = ctx["run_dt"]
        replacements = {
            "YYYY": f"{dt.year:04d}",
            "YY": f"{dt.year % 100:02d}",
            "MM": f"{dt.month:02d}",
            "MMM": TR_MONTHS_SHORT.get(dt.month, f"{dt.month:02d}"),
            "DD": f"{dt.day:02d}",
            "YYYY-MM": f"{dt.year:04d}-{dt.month:02d}",
            "YYYY-MM-DD": f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}",
            "RUN_DATE": f"{run_dt:%Y-%m-%d}",
            "RUN_TIME": f"{run_dt:%H-%M}",
            "RUN_YYYY": f"{run_dt.year:04d}",
            "RUN_MM": f"{run_dt.month:02d}",
            "DEVICE": str(ctx["device"]),
            "DEVICE_TYPE": str(ctx["device_type"]),
            "PROFILE": str(ctx["profile"]),
            "USER": str(ctx["user"]),
            "PC": str(ctx["pc"]),
            "CATEGORY": str(ctx["category"]),
            "EXT": str(ctx["ext"] or "dosya"),
            "SRC_FOLDER": str(ctx["src_folder"]),
            "REL_PATH": str(ctx["rel_path"]),
            "SIZE_BUCKET": str(ctx["size_bucket"]),
            "USB_NAME": str(ctx.get("usb_name") or ctx.get("device") or "USB"),
            "USB_SERIAL": str(ctx.get("usb_serial") or "NOSERIAL"),
        }

        def _sub(match):
            key = match.group(1).strip()
            if key not in replacements:
                raise KeyError(f"Bilinmeyen değişken: {{{key}}}")
            return replacements[key]

        raw_out = re.sub(r'\{([A-Za-z0-9_-]+)\}', _sub, str(template_str or ""))
        if "{" in raw_out or "}" in raw_out:
            raise ValueError("Kapanmamış veya geçersiz süslü parantez '{' / '}'.")
        return cls.sanitize_rel_path(raw_out)

    @staticmethod
    def validate_python_rule_ast(code_str, mode="exec"):
        """Python hedef kuralını AST düzeyinde denetleyip güvensiz düğüm, dunder öznitelik ve yasaklı isimleri engeller."""
        tree = ast.parse(code_str, filename="<profile_target_rule>", mode=mode)
        for node in ast.walk(tree):
            lineno = getattr(node, "lineno", None)
            line_tag = f" (Satır {lineno})" if lineno else ""
            if isinstance(node, _FORBIDDEN_AST_NODES):
                label = _FORBIDDEN_AST_LABELS.get(type(node), type(node).__name__)
                raise ValueError(f"Güvenlik engeli{line_tag}: Python hedef kurallarında '{label}' kullanımına izin verilmez.")
            if isinstance(node, ast.Attribute):
                if node.attr.startswith("__") or node.attr.endswith("__"):
                    raise ValueError(f"Güvenlik engeli{line_tag}: '{node.attr}' özel (dunder) özniteliğine erişim yasaktır.")
            elif isinstance(node, ast.Name):
                if node.id in _FORBIDDEN_RULE_NAMES or node.id.startswith("__"):
                    raise ValueError(f"Güvenlik engeli{line_tag}: '{node.id}' sembolüne Python hedef kurallarında izin verilmez.")
        return tree

    @classmethod
    def compile_python_rule(cls, code_str):
        """Çok satırlı Python kodunu veya tek satırlı ifadeyi AST güvenlik denetiminden geçirip derler."""
        src = (code_str or "").strip()
        if not src:
            return None, "exec"
        try:
            ## Temel güvenlik kurallarına uygunluğunu kontrol et
            tree = cls.validate_python_rule_ast(src, mode="eval")
            return compile(tree, "<profile_target_rule>", "eval"), "eval"
        except SyntaxError:
            try:
                tree = cls.validate_python_rule_ast(src, mode="exec")
                return compile(tree, "<profile_target_rule>", "exec"), "exec"
            except Exception as exc:
                raise exc from None

    @staticmethod
    def format_python_rule_error(exc, code_str=""):
        """Python kuralı derleme veya çalışma hatalarını teknik traceback olmadan sade Türkçe mesaja dönüştürür."""
        msg = str(exc or "").strip()

        # 1. Güvenlik engelleri (AST veya sandbox import)
        if isinstance(exc, (ValueError, ImportError)) and msg.startswith("Güvenlik engeli"):
            m_hdr = re.match(r"^Güvenlik engeli(?:\s*\(Satır\s+(\d+)\))?:\s*(.*)$", msg, flags=re.S)
            lineno = m_hdr.group(1) if m_hdr else None
            detail = (m_hdr.group(2).strip() if m_hdr else msg)
            loc = f" (Satır {lineno})" if lineno else ""
            if "import" in detail.lower() or isinstance(exc, ImportError):
                tip = "💡 İpucu: 're' ve 'datetime' araçları ile dosya değişkenleri (name, ext, dt, size_mb vb.) ek bir import gerekmeden doğrudan hazırdır."
            else:
                tip = "💡 İpucu: Hedef klasör kuralları güvenli sandbox ortamında çalışır; yalnızca dosya değişkenleri, temel Python ifadeleri, 're' ve 'datetime' kullanılabilir."
            return f"🛡️ Güvenlik Engeli{loc}:\n{detail}\n\n{tip}"

        # 2. Çok satırlı kodda eksik 'result = ...' ataması
        if isinstance(exc, ValueError) and "result =" in msg:
            return (
                "ℹ️ Eksik Çıktı:\n"
                "Çok satırlı Python kodunda hedef klasör yolu için 'result = ...' ataması yapılmalıdır.\n\n"
                "Örnek: result = f\"{dt:%Y}/{category}\""
            )

        # 3. Sözdizimi ve girinti hataları
        if isinstance(exc, SyntaxError):
            is_indent = isinstance(exc, IndentationError)
            title = "⚠️ Girinti Hatası" if is_indent else "⚠️ Sözdizimi Hatası"
            lineno = getattr(exc, "lineno", None)
            offset = getattr(exc, "offset", None)
            loc_parts = []
            if lineno:
                loc_parts.append(f"Satır {lineno}")
            if offset and offset > 0:
                loc_parts.append(f"Sütun {offset}")
            loc = f" ({', '.join(loc_parts)})" if loc_parts else ""

            src_line = (getattr(exc, "text", None) or "").rstrip("\r\n")
            if not src_line and lineno and code_str:
                code_lines = code_str.splitlines()
                if 1 <= lineno <= len(code_lines):
                    src_line = code_lines[lineno - 1]

            lines = [f"{title}{loc}:"]
            if src_line:
                lines.append(f"    {src_line}")
                if offset and offset > 0:
                    caret_pos = max(0, min(offset - 1, len(src_line)))
                    lines.append(f"    {' ' * caret_pos}^")

            low_msg = (getattr(exc, "msg", "") or msg).lower()
            if is_indent:
                hint = "Kod bloklarında (if / else / for) girinti (boşluk) hizalaması hatalı."
            elif "expected ':'" in low_msg:
                hint = "Satır sonunda ':' işareti eksik olabilir veya parantez/tırnak kapanmamış."
            elif any(k in low_msg for k in ("unterminated", "never closed", "eol while scanning")):
                hint = "Kapanmamış tırnak işareti veya parantez var."
            else:
                hint = "Geçersiz Python yazımı. Satır sonundaki ':', parantez ve tırnak işaretlerini kontrol edin."
            lines.append(hint)
            return "\n".join(lines)

        # 4. Çalışma zamanı hataları (yalnızca kullanıcının koduna ait satır numarası alınır)
        user_lineno = None
        if exc.__traceback__ is not None:
            for frame in reversed(traceback.extract_tb(exc.__traceback__)):
                if frame.filename == "<profile_target_rule>":
                    user_lineno = frame.lineno
                    break
        loc = f" (Satır {user_lineno})" if user_lineno else ""

        if isinstance(exc, NameError):
            missing = getattr(exc, "name", None)
            if not missing:
                m_name = re.search(r"name '([^']+)' is not defined", msg)
                missing = m_name.group(1) if m_name else ""
            if missing:
                matches = difflib.get_close_matches(missing, _KNOWN_RULE_SUGGESTIONS, n=1, cutoff=0.6)
                if matches:
                    tip = f"💡 İpucu: Yazım hatası yapmış olabilirsiniz (ör. '{matches[0]}') veya yukarıdaki hazır değişken adlarını kontrol edin."
                else:
                    tip = "💡 İpucu: Değişken adını doğru yazdığınızdan emin olun veya yukarıdaki hazır değişken düğmelerini kullanın."
                return f"❌ Tanımsız İsim Hatası{loc}:\n'{missing}' adında bir değişken veya fonksiyon tanımlı değil.\n\n{tip}"
            return f"❌ Tanımsız İsim Hatası{loc}:\nTanımlı olmayan bir değişken veya fonksiyon kullanıldı."

        if isinstance(exc, ZeroDivisionError):
            return f"❌ Matematik Hatası{loc}:\nSıfıra bölme yapılamaz."
        if isinstance(exc, KeyError):
            return f"❌ Anahtar Hatası{loc}:\nSözlükte {msg} anahtarı bulunamadı."
        if isinstance(exc, IndexError):
            return f"❌ İndeks Hatası{loc}:\nListe veya metin sınırlarının dışına erişilmeye çalışıldı."
        if isinstance(exc, AttributeError):
            return f"❌ Öznitelik Hatası{loc}:\nKullanılan nesnede böyle bir özellik veya metot bulunmuyor ({msg})."
        if isinstance(exc, TypeError):
            return f"❌ Tür Hatası{loc}:\nUyumsuz veri türleriyle işlem yapılmaya çalışıldı ({msg})."
        if isinstance(exc, ValueError):
            return f"❌ Değer Hatası{loc}:\n{msg}"

        return f"❌ Çalışma Hatası{loc} ({type(exc).__name__}):\n{msg}"

    @classmethod
    def run_python_rule(cls, compiled_pair, ctx, capture_output=False):
        """AST ile doğrulanmış Python kuralını kısıtlı sandbox ortamında çalıştırır ve (temiz_yol, stdout_metni) döndürür."""
        if not compiled_pair or not compiled_pair[0]:
            return "", ""
        code_obj, mode = compiled_pair
        # Yazılan kodda, "__builtins__" anahtarında verilen kodlar kullanılabilir.
        env = {
            "__builtins__": dict(_SAFE_RULE_BUILTINS),
            "re": _SafeRegexProxy,
            "datetime": datetime,
            "ctx": ctx,
            **ctx,
        }
        buf = io.StringIO() if capture_output else None
        if mode == "eval":
            if buf is not None:
                with redirect_stdout(buf):
                    res = eval(code_obj, env, env)
            else:
                res = eval(code_obj, env, env)
        else:
            if buf is not None:
                with redirect_stdout(buf):
                    exec(code_obj, env, env)
            else:
                exec(code_obj, env, env)
            if "result" not in env:
                raise ValueError("Çok satırlı Python kodunda hedef yol için 'result = ...' atanmalıdır.")
            res = env["result"]

        stdout_txt = buf.getvalue() if buf is not None else ""
        return cls.sanitize_rel_path(str(res or "")), stdout_txt

    @classmethod
    def resolve_dest_folder(cls, base_dest_dir, rule_target_dir, ctx, profile_options=None, compiled_py=None):
        """Profil şablon moduna göre dosyanın kopyalanacağı hedef klasör yolunu hesaplar."""
        if not profile_options:
            return base_dest_dir
        mode = profile_options.get("template_mode", "off")
        if mode == "tokens":
            pattern = profile_options.get("template_pattern", "").strip()
            if not pattern:
                return base_dest_dir
            sub = cls.render_tokens(pattern, ctx)
            return os.path.join(rule_target_dir, sub) if sub else rule_target_dir
        if mode == "python":
            comp = compiled_py
            if comp is None:
                comp = cls.compile_python_rule(profile_options.get("python_rule_code", ""))
            sub, _ = cls.run_python_rule(comp, ctx, capture_output=False)
            return os.path.join(rule_target_dir, sub) if sub else rule_target_dir
        return base_dest_dir
