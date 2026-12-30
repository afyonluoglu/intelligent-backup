"""PDF içindeki JavaScript ve aktif eylem içeriklerini kodu hiç çalıştırmadan salt-okunur çıkaran ortak modül."""

from dataclasses import dataclass
import re
from typing import Dict, List, Tuple

from ib_core.ib_pdf_engine import PdfEngineDocument
from ib_core.ib_pdf_inspector import _is_suspicious_open_action

_JS_KEY_RE = re.compile(r"/JS\b")
_INDIRECT_REF_RE = re.compile(r"(\d+)\s+0\s+R\b")
_HEX_STR_RE = re.compile(r"<([0-9A-Fa-f\s]*)>")
_OPEN_ACTION_VAL_RE = re.compile(r"/OpenAction\s+(.+)", re.S)
_TRUNCATE_NOTICE = "\n... [İçerik güvenlik nedeniyle kısaltıldı]"


@dataclass
class PdfScriptFinding:
    """PDF nesnesinden statik olarak çıkarılmış tek bir script veya aktif eylem bulgusunu taşır."""

    xref: int
    kind: str
    severity: str
    summary: str
    code_text: str
    raw_object: str = ""


def _decode_bytes_safe(raw: bytes) -> str:
    """Bayt dizisini UTF-16BE BOM, UTF-8 veya latin-1 kullanarak güvenli metne çevirir."""
    if not raw:
        return ""
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def _decode_pdf_hex_string(hex_body: str) -> str:
    """PDF <HEX> dizgesini UTF-16BE/UTF-8/latin-1 metin olarak çözümler."""
    clean = re.sub(r"\s+", "", hex_body or "")
    if not clean:
        return ""
    if len(clean) % 2 == 1:
        clean += "0"
    try:
        raw = bytes.fromhex(clean)
    except ValueError:
        return clean
    return _decode_bytes_safe(raw)


def _decode_pdf_literal_string(text: str, open_paren_idx: int) -> str:
    """Dengeli parantez ve kaçış dizilerini destekleyerek PDF (...) dizgesini çözümler."""
    n = len(text)
    if open_paren_idx < 0 or open_paren_idx >= n or text[open_paren_idx] != "(":
        return ""
    depth = 0
    i = open_paren_idx + 1
    out: List[str] = []
    esc_map = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "(": "(", ")": ")", "\\": "\\"}
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 1
            if i >= n:
                break
            nxt = text[i]
            if nxt in "\r\n":
                if nxt == "\r" and i + 1 < n and text[i + 1] == "\n":
                    i += 1
            elif nxt in esc_map:
                out.append(esc_map[nxt])
            elif nxt in "01234567":
                oct_digits = nxt
                for _ in range(2):
                    if i + 1 < n and text[i + 1] in "01234567":
                        i += 1
                        oct_digits += text[i]
                    else:
                        break
                out.append(chr(int(oct_digits, 8)))
            else:
                out.append(nxt)
            i += 1
            continue
        if ch == "(":
            depth += 1
            out.append(ch)
            i += 1
            continue
        if ch == ")":
            if depth == 0:
                break
            depth -= 1
            out.append(ch)
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _truncate_code(txt: str, max_chars: int = 32768) -> str:
    """NUL baytlarını temizler ve aşırı uzun kod metinlerini güvenli üst sınırda keser."""
    cleaned = str(txt or "").replace("\x00", "")
    if len(cleaned) > max_chars:
        return cleaned[:max_chars] + _TRUNCATE_NOTICE
    return cleaned


def _extract_js_value(doc, obj_txt: str) -> str:
    """/JS anahtarının doğrudan metin, HEX veya akış (xref stream) değerini statik olarak çözer."""
    m_js = _JS_KEY_RE.search(obj_txt or "")
    if not m_js:
        return ""
    pos = m_js.end()
    n = len(obj_txt)
    while pos < n and obj_txt[pos].isspace():
        pos += 1
    if pos >= n:
        return ""
    if obj_txt[pos] == "(":
        return _decode_pdf_literal_string(obj_txt, pos)
    if obj_txt[pos] == "<" and not obj_txt[pos : pos + 2] == "<<":
        m_hex = _HEX_STR_RE.match(obj_txt[pos:])
        if m_hex:
            return _decode_pdf_hex_string(m_hex.group(1))
    m_ref = _INDIRECT_REF_RE.match(obj_txt[pos:])
    if m_ref:
        ref_num = int(m_ref.group(1))
        try:
            stream_bytes = doc.xref_stream(ref_num)
            if stream_bytes:
                return _decode_bytes_safe(bytes(stream_bytes))
        except Exception:
            pass
        try:
            ref_txt = str(doc.xref_object(ref_num, compressed=True) or "").strip()
            if ref_txt:
                inner = _extract_js_value(doc, ref_txt)
                if inner:
                    return inner
                if ref_txt.startswith("("):
                    return _decode_pdf_literal_string(ref_txt, 0)
                if ref_txt.startswith("<") and not ref_txt.startswith("<<"):
                    m_hx = _HEX_STR_RE.match(ref_txt)
                    if m_hx:
                        return _decode_pdf_hex_string(m_hx.group(1))
                return ref_txt
        except Exception:
            pass
    return ""


def _read_xref_object_safe(doc, ref_num: int) -> str:
    """Verilen PDF xref nesne metnini güvenli biçimde döndürür."""
    try:
        return str(doc.xref_object(int(ref_num), compressed=True) or "").strip()
    except Exception:
        return ""


def extract_pdf_scripts_from_doc(doc, max_findings: int = 40, max_code_chars: int = 32768) -> List[PdfScriptFinding]:
    """Açık PyMuPDF belgesindeki tüm script ve riskli eylem metinlerini çalıştırmadan çıkarır."""
    findings: List[PdfScriptFinding] = []
    seen: Dict[Tuple[int, str], bool] = {}

    def _add(xref: int, kind: str, severity: str, summary: str, code_text: str, raw_obj: str = "") -> None:
        key = (int(xref), kind)
        if key in seen or len(findings) >= max_findings:
            return
        seen[key] = True
        findings.append(
            PdfScriptFinding(
                xref=int(xref),
                kind=kind,
                severity=severity,
                summary=summary,
                code_text=_truncate_code(code_text, max_chars=max_code_chars).strip() or "(İçerik metni çözülemedi)",
                raw_object=_truncate_code(raw_obj, max_chars=4096).strip(),
            )
        )

    try:
        xref_limit = min(int(doc.xref_length() or 0), 5000)
    except Exception:
        xref_limit = 0

    for xref in range(1, xref_limit):
        if len(findings) >= max_findings:
            break
        obj_txt = _read_xref_object_safe(doc, xref)
        if not obj_txt:
            continue

        if re.search(r"/JavaScript\b|/JS\b", obj_txt):
            js_code = _extract_js_value(doc, obj_txt)
            summary = f"JavaScript kodu ({len(js_code)} karakter)" if js_code else "JavaScript eylem nesnesi"
            _add(xref, "JavaScript", "Yüksek", summary, js_code or obj_txt, obj_txt)

        if re.search(r"/Launch\b", obj_txt):
            _add(xref, "Harici Program Başlatma", "Yüksek", "Harici uygulama çalıştırma (/Launch) tanımı", obj_txt, obj_txt)

        if re.search(r"/SubmitForm\b|/ImportData\b", obj_txt):
            _add(xref, "Dış Veri / Form Gönderimi", "Yüksek", "Dış adrese veri gönderme/alma eylemi", obj_txt, obj_txt)

        if "/OpenAction" in obj_txt:
            oa_risk = _is_suspicious_open_action(doc, obj_txt)
            if oa_risk is not None:
                detail_code = obj_txt
                m_oa = _OPEN_ACTION_VAL_RE.search(obj_txt)
                if m_oa:
                    tail = m_oa.group(1).lstrip()
                    m_ref = _INDIRECT_REF_RE.match(tail)
                    if m_ref:
                        ref_id = int(m_ref.group(1))
                        target_txt = _read_xref_object_safe(doc, ref_id)
                        js_in_target = _extract_js_value(doc, target_txt) if target_txt else ""
                        if js_in_target:
                            detail_code = f"Tetiklenen nesne: #{ref_id}\n\n{js_in_target}"
                        elif target_txt:
                            detail_code = f"Tetiklenen nesne: #{ref_id}\n\n{target_txt}"
                _add(xref, oa_risk.kind, oa_risk.severity, "Belge açılışında otomatik tetiklenen eylem", detail_code, obj_txt)

        if re.search(r"/AA\b", obj_txt):
            _add(xref, "Ek Olay Eylemi (/AA)", "Orta", "Sayfa/belge olayına bağlı otomatik eylem", obj_txt, obj_txt)

        if re.search(r"/RichMedia\b|/XFA\b", obj_txt):
            _add(xref, "Dinamik Betik / Zengin Medya", "Orta", "Dinamik XFA veya RichMedia bileşeni", obj_txt, obj_txt)

    severity_order = {"Yüksek": 0, "Orta": 1}
    return sorted(findings, key=lambda f: (severity_order.get(f.severity, 2), f.xref, f.kind))


def extract_pdf_scripts_from_engine(engine) -> List[PdfScriptFinding]:
    """PdfEngineDocument örneğinden script ve aktif eylem bulgularını iş parçacığı güvenli okur."""
    if engine is None or getattr(engine, "error", "") or getattr(engine, "needs_password", False):
        return []
    lock = getattr(engine, "_lock", None)
    if lock is not None:
        with lock:
            doc = getattr(engine, "_doc", None)
            if doc is None or getattr(engine, "_closed", False):
                return []
            return extract_pdf_scripts_from_doc(doc)
    doc = getattr(engine, "_doc", None)
    if doc is None or getattr(engine, "_closed", False):
        return []
    return extract_pdf_scripts_from_doc(doc)


def extract_pdf_scripts(source=None, engine=None, password: str = "") -> List[PdfScriptFinding]:
    """Verilen PDF kaynağı veya açık motor üzerinden tüm script/aktif kod metinlerini çıkarır."""
    if engine is not None:
        return extract_pdf_scripts_from_engine(engine)
    if not source:
        return []
    try:
        with PdfEngineDocument(source, password=password, cache_max_items=1, cache_max_mb=4) as doc:
            return extract_pdf_scripts_from_engine(doc)
    except Exception:
        return []


def format_pdf_scripts_report(file_name: str, findings: List[PdfScriptFinding]) -> str:
    """Çıkarılan script ve aktif eylem bulgularını panoya kopyalamaya uygun Türkçe rapora çevirir."""
    lines = [
        "=== PDF Script / Aktif Kod İnceleme Raporu (Salt-Okunur) ===",
        f"Dosya: {file_name or 'PDF Belgesi'}",
        f"Toplam Bulgu: {len(findings)}",
        "",
    ]
    if not findings:
        lines.append("Çıkarılabilir aktif kod veya script bulunamadı.")
        return "\n".join(lines)
    for idx, f in enumerate(findings, start=1):
        lines.append(f"[{idx}] Nesne #{f.xref}  |  Risk: {f.severity}  |  Tür: {f.kind}")
        lines.append(f"Özet: {f.summary}")
        lines.append("İçerik:")
        lines.append(f.code_text)
        if f.raw_object and f.raw_object != f.code_text:
            lines.append("")
            lines.append("Ham PDF Nesne Sözlüğü:")
            lines.append(f.raw_object)
        lines.append("-" * 60)
    return "\n".join(lines)
