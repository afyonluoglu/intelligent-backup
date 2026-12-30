"""PDF Teknik Denetçi motoru: meta, SHA-256, şifreleme/izin matrisi, JS/OpenAction riskleri, PAdES/PKCS#7 imza, font ve bileşenler."""

from collections import Counter
from dataclasses import dataclass, field
import hashlib
import os
import re
from typing import Dict, List, Optional, Tuple

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_pdf_assets import list_pdf_embedded_files, list_pdf_embedded_images
from ib_core.ib_pdf_engine import PdfEngineDocument, classify_pdf_paper_size
from ib_core.ib_udf_signature import inspect_udf_signature_bytes

_PDF_SUBSET_PREFIX_RE = re.compile(r"^[A-Z]{6}\+")
_RISK_TOKEN_SPECS = (
    (re.compile(r"/JavaScript\b|/JS\b"), "JavaScript", "Yüksek", "PDF içinde çalıştırılabilir JavaScript eylemi tespit edildi."),
    (re.compile(r"/Launch\b"), "Harici Program Başlatma", "Yüksek", "PDF içinde harici uygulama çalıştırabilecek /Launch eylemi var."),
    (re.compile(r"/OpenAction\b"), "Otomatik Açılış Eylemi", "Orta", "Belge açıldığında otomatik tetiklenen /OpenAction eylemi var."),
    (re.compile(r"/AA\b"), "Ek Olay Eylemi (/AA)", "Orta", "Sayfa/belge olaylarına bağlı ek otomasyon eylemi (/AA) tespit edildi."),
)
_ACTIVE_RISK_TOKEN_SPECS = (
    (re.compile(r"/JavaScript\b|/JS\b"), "JavaScript", "Yüksek", "PDF içinde çalıştırılabilir JavaScript kodu tespit edildi."),
    (re.compile(r"/Launch\b"), "Harici Program Başlatma", "Yüksek", "PDF içinde harici uygulama veya komut çalıştırabilecek /Launch eylemi var."),
    (re.compile(r"/SubmitForm\b|/ImportData\b"), "Dış Veri / Form Gönderimi", "Yüksek", "PDF içinde dış adrese veri gönderebilecek veya veri çekebilecek eylem tespit edildi."),
    (re.compile(r"/RichMedia\b|/XFA\b"), "Dinamik Betik / Zengin Medya", "Orta", "PDF içinde dinamik XFA veya RichMedia betik bileşeni bulundu."),
    (re.compile(r"/AA\b"), "Ek Olay Eylemi (/AA)", "Orta", "Sayfa veya belge olaylarında otomatik çalışabilecek ek eylem (/AA) tespit edildi."),
)
_OPEN_ACTION_HIGH_RISK_RE = re.compile(r"/JavaScript\b|/JS\b|/Launch\b|/SubmitForm\b|/ImportData\b")
_OPEN_ACTION_SUSPICIOUS_RE = re.compile(r"/JavaScript\b|/JS\b|/Launch\b|/URI\b|/SubmitForm\b|/ImportData\b|/Named\b|/GoToR\b|/GoToE\b")
_OPEN_ACTION_VAL_RE = re.compile(r"/OpenAction\s+(.+)", re.S)
_INDIRECT_REF_RE = re.compile(r"(\d+)\s+0\s+R\b")
_ENC_METHOD_MAP = {
    0: "Şifrelenmemiş",
    1: "RC4 (40-bit)",
    2: "RC4 (128-bit)",
    3: "AES (128-bit)",
    4: "AES (256-bit)",
}


@dataclass
class PdfFontInfo:
    """PDF belgesinde kullanılan tek bir fontun tür, kodlama, gömülme ve sayfa özetidir."""

    name: str
    font_type: str
    encoding: str
    embedded: bool
    subset: bool
    page_count: int


@dataclass
class PdfSignatureInfo:
    """PDF içindeki dijital imza (PAdES / PKCS#7) alanının özet bilgisini taşır."""

    field_name: str = ""
    subfilter: str = ""
    signer_name: str = ""
    issuer_name: str = ""
    signing_time: str = ""
    reason: str = ""
    location: str = ""
    status_summary: str = ""
    verified: Optional[bool] = None


@dataclass
class PdfRiskItem:
    """Güvenlik taramasında bulunan riskli PDF eylemi (JS, Launch, OpenAction vb.) kaydıdır."""

    kind: str
    severity: str
    detail: str


@dataclass
class PdfInspectionReport:
    """PDF dosyasının 4 sekmeli teknik denetim raporunu (meta, güvenlik/imza, fontlar, bileşenler) taşır."""

    file_path: str = ""
    size_bytes: int = 0
    file_sha256: str = ""
    pdf_version: str = ""
    page_count: int = 0
    paper_summary: str = ""
    title: str = ""
    author: str = ""
    subject: str = ""
    keywords: str = ""
    creator: str = ""
    producer: str = ""
    creation_date: str = ""
    mod_date: str = ""
    is_scanned: bool = False
    is_encrypted: bool = False
    encryption_method: str = "Şifrelenmemiş"
    permissions: Dict[str, bool] = field(default_factory=dict)
    risks: List[PdfRiskItem] = field(default_factory=list)
    signatures: List[PdfSignatureInfo] = field(default_factory=list)
    fonts: List[PdfFontInfo] = field(default_factory=list)
    image_count: int = 0
    image_total_bytes: int = 0
    embedded_file_count: int = 0
    embedded_file_total_bytes: int = 0
    annotation_count: int = 0
    form_field_count: int = 0
    link_count: int = 0
    toc_count: int = 0
    error: str = ""


def _format_pdf_date(raw: str) -> str:
    """PDF tarih dizgesini (D:YYYYMMDDHHmmSS...) okunabilir DD.MM.YYYY HH:MM biçimine çevirir."""
    txt = str(raw or "").strip()
    if not txt:
        return "-"
    m = re.search(r"(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?", txt)
    if not m:
        return txt[:24]
    yr, mo, dy, hh, mm = m.groups()
    if hh and mm:
        return f"{dy}.{mo}.{yr} {hh}:{mm}"
    return f"{dy}.{mo}.{yr}"


def _decode_pdf_permissions(perm_int: int, is_encrypted: bool) -> Dict[str, bool]:
    """PyMuPDF izin bit maskesini Türkçe kullanıcı dostu izin sözlüğüne çevirir."""
    if not is_encrypted or fitz is None:
        return {
            "Yazdırma": True,
            "Yüksek Kalite Yazdırma": True,
            "Metin/Görsel Kopyalama": True,
            "Belge Düzenleme": True,
            "Yorum / Açıklama Ekleme": True,
            "Form Doldurma": True,
            "Sayfa Düzenleme (Ekle/Sil)": True,
            "Erişilebilirlik": True,
        }
    p = int(perm_int or 0)
    return {
        "Yazdırma": bool(p & getattr(fitz, "PDF_PERM_PRINT", 4)),
        "Yüksek Kalite Yazdırma": bool(p & getattr(fitz, "PDF_PERM_PRINT_HQ", 2048)),
        "Metin/Görsel Kopyalama": bool(p & getattr(fitz, "PDF_PERM_COPY", 16)),
        "Belge Düzenleme": bool(p & getattr(fitz, "PDF_PERM_MODIFY", 8)),
        "Yorum / Açıklama Ekleme": bool(p & getattr(fitz, "PDF_PERM_ANNOTATE", 32)),
        "Form Doldurma": bool(p & getattr(fitz, "PDF_PERM_FORM", 256)),
        "Sayfa Düzenleme (Ekle/Sil)": bool(p & getattr(fitz, "PDF_PERM_ASSEMBLE", 1024)),
        "Erişilebilirlik": bool(p & getattr(fitz, "PDF_PERM_ACCESSIBILITY", 512)),
    }


def _scan_pdf_risks(doc) -> List[PdfRiskItem]:
    """PDF kataloğu ve xref nesnelerinde JavaScript, Launch, OpenAction ve AA eylemlerini tarar."""
    found: Dict[str, PdfRiskItem] = {}
    try:
        xref_limit = min(int(doc.xref_length() or 0), 5000)
    except Exception:
        xref_limit = 0
    for xref in range(1, xref_limit):
        try:
            obj_txt = str(doc.xref_object(xref, compressed=True) or "")
        except Exception:
            continue
        if not obj_txt:
            continue
        for regex, kind, sev, detail in _RISK_TOKEN_SPECS:
            if kind not in found and regex.search(obj_txt):
                found[kind] = PdfRiskItem(kind=kind, severity=sev, detail=detail)
        if len(found) == len(_RISK_TOKEN_SPECS):
            break
    return list(found.values())


def _is_suspicious_open_action(doc, obj_txt: str) -> Optional[PdfRiskItem]:
    """/OpenAction hedefinin masum sayfa yönlendirmesi mi yoksa şüpheli otomatik eylem mi olduğunu belirler."""
    m = _OPEN_ACTION_VAL_RE.search(obj_txt)
    if not m:
        return None
    tail = m.group(1).lstrip()
    if tail.startswith("["):
        return None
    m_ref = _INDIRECT_REF_RE.match(tail)
    if m_ref:
        try:
            target_txt = str(doc.xref_object(int(m_ref.group(1)), compressed=True) or "").lstrip()
        except Exception:
            target_txt = ""
    else:
        target_txt = tail
    if not target_txt or target_txt.startswith("["):
        return None
    if re.search(r"/S\s*/GoTo\b", target_txt) and not _OPEN_ACTION_SUSPICIOUS_RE.search(target_txt):
        return None
    severity = "Yüksek" if _OPEN_ACTION_HIGH_RISK_RE.search(target_txt) else "Orta"
    return PdfRiskItem(
        kind="Otomatik Açılış Eylemi (/OpenAction)",
        severity=severity,
        detail="Belge açıldığında otomatik tetiklenebilecek /OpenAction eylemi tespit edildi.",
    )


def scan_pdf_doc_active_risks(doc) -> List[PdfRiskItem]:
    """Açık PyMuPDF belgesinde script ve açılışta çalışan riskli eylemleri yanlış alarmları eleyerek tarar."""
    found: Dict[str, PdfRiskItem] = {}
    try:
        xref_limit = min(int(doc.xref_length() or 0), 5000)
    except Exception:
        xref_limit = 0
    for xref in range(1, xref_limit):
        try:
            obj_txt = str(doc.xref_object(xref, compressed=True) or "")
        except Exception:
            continue
        if not obj_txt:
            continue
        for regex, kind, sev, detail in _ACTIVE_RISK_TOKEN_SPECS:
            if kind not in found and regex.search(obj_txt):
                found[kind] = PdfRiskItem(kind=kind, severity=sev, detail=detail)
        if "Otomatik Açılış Eylemi (/OpenAction)" not in found and "/OpenAction" in obj_txt:
            oa_risk = _is_suspicious_open_action(doc, obj_txt)
            if oa_risk is not None:
                found[oa_risk.kind] = oa_risk
        if len(found) >= len(_ACTIVE_RISK_TOKEN_SPECS) + 1:
            break
    severity_order = {"Yüksek": 0, "Orta": 1}
    return sorted(found.values(), key=lambda r: (severity_order.get(r.severity, 2), r.kind))


def scan_pdf_engine_active_risks(engine) -> List[PdfRiskItem]:
    """PdfEngineDocument örneğinde sayfa çizmeden önce aktif kod ve otomatik eylem risklerini tarar."""
    if engine is None or getattr(engine, "error", "") or getattr(engine, "needs_password", False):
        return []
    lock = getattr(engine, "_lock", None)
    if lock is not None:
        with lock:
            doc = getattr(engine, "_doc", None)
            if doc is None or getattr(engine, "_closed", False):
                return []
            return scan_pdf_doc_active_risks(doc)
    doc = getattr(engine, "_doc", None)
    if doc is None or getattr(engine, "_closed", False):
        return []
    return scan_pdf_doc_active_risks(doc)


def quick_scan_pdf_risks(source, engine=None, password: str = "") -> List[PdfRiskItem]:
    """Verilen PDF kaynağı veya motoru üzerinde hızlı aktif kod/script güvenlik ön taraması yapar."""
    if engine is not None:
        return scan_pdf_engine_active_risks(engine)
    if not source:
        return []
    try:
        with PdfEngineDocument(source, password=password, cache_max_items=1, cache_max_mb=4) as doc:
            return scan_pdf_engine_active_risks(doc)
    except Exception:
        return []


def _extract_pdf_dict_str(obj_txt: str, key: str) -> str:
    """PDF nesne sözlüğünden /Key (Metin) veya /Key /Ad değerini güvenli biçimde okur."""
    m_paren = re.search(rf"/{re.escape(key)}\s*\(([^)]*)\)", obj_txt)
    if m_paren:
        return m_paren.group(1).strip()
    m_name = re.search(rf"/{re.escape(key)}\s*/([^\s/<>\[\]()]+)", obj_txt)
    if m_name:
        return m_name.group(1).strip()
    return ""


def _parse_sig_contents_with_asn1(obj_txt: str, raw_bytes: bytes) -> Tuple[str, str, str, str, Optional[bool]]:
    """İmza nesnesindeki /Contents <HEX> ve /ByteRange verisini ib_udf_signature ile çözümler."""
    m_hex = re.search(r"/Contents\s*<([0-9A-Fa-f\s]+)>", obj_txt)
    if not m_hex:
        return "", "", "", "", None
    hex_clean = re.sub(r"\s+", "", m_hex.group(1)).rstrip("0")
    if len(hex_clean) % 2 == 1:
        hex_clean += "0"
    if len(hex_clean) < 16:
        return "", "", "", "", None
    try:
        der_bytes = bytes.fromhex(hex_clean)
    except ValueError:
        return "", "", "", "", None

    signed_bytes = None
    m_br = re.search(r"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", obj_txt)
    if m_br and raw_bytes:
        try:
            a, b, c, d = (int(v) for v in m_br.groups())
            if a >= 0 and b > 0 and c >= a + b and c + d <= len(raw_bytes):
                signed_bytes = raw_bytes[a : a + b] + raw_bytes[c : c + d]
        except ValueError:
            signed_bytes = None

    sig_rep = inspect_udf_signature_bytes(der_bytes, signed_bytes)
    if sig_rep.signers:
        s0 = sig_rep.signers[0]
        return (
            s0.signer_name or "",
            s0.issuer_name or "",
            s0.signing_time or s0.timestamp_time or "",
            sig_rep.status_summary or "Dijital İmza Mevcut",
            s0.crypto_verified if s0.crypto_verified is not None else s0.digest_matches,
        )
    return "", "", "", sig_rep.status_summary or "İmza Yapısı Okunamadı", None


def _inspect_pdf_signatures(doc, raw_bytes: bytes) -> List[PdfSignatureInfo]:
    """PDF widget'ları ve /Type /Sig nesnelerinden PAdES / PKCS#7 dijital imza özetlerini çıkarır."""
    results: List[PdfSignatureInfo] = []
    seen_xrefs = set()

    # Önce sayfa form widget'larını tara
    sig_widget_type = getattr(fitz, "PDF_WIDGET_TYPE_SIGNATURE", 6) if fitz is not None else 6
    try:
        for p_idx in range(int(doc.page_count or 0)):
            page = doc.load_page(p_idx)
            for widget in page.widgets() or ():
                if int(getattr(widget, "field_type", -1)) != sig_widget_type:
                    continue
                xref = int(getattr(widget, "xref", 0) or 0)
                if xref > 0:
                    seen_xrefs.add(xref)
                obj_txt = ""
                if xref > 0:
                    try:
                        obj_txt = str(doc.xref_object(xref, compressed=True) or "")
                    except Exception:
                        obj_txt = ""
                signer, issuer, s_time, status, ver = _parse_sig_contents_with_asn1(obj_txt, raw_bytes)
                results.append(
                    PdfSignatureInfo(
                        field_name=str(getattr(widget, "field_name", "") or f"İmza_{len(results) + 1}"),
                        subfilter=_extract_pdf_dict_str(obj_txt, "SubFilter"),
                        signer_name=signer or _extract_pdf_dict_str(obj_txt, "Name"),
                        issuer_name=issuer,
                        signing_time=s_time or (_format_pdf_date(_extract_pdf_dict_str(obj_txt, "M")) if "/M" in obj_txt else ""),
                        reason=_extract_pdf_dict_str(obj_txt, "Reason"),
                        location=_extract_pdf_dict_str(obj_txt, "Location"),
                        status_summary=status or ("İmza Alanı (İmzalı)" if "/Contents" in obj_txt else "Boş İmza Alanı"),
                        verified=ver,
                    )
                )
    except Exception:
        pass

    # Ayrıca doğrudan /Type /Sig nesnelerini tara
    try:
        xref_limit = min(int(doc.xref_length() or 0), 5000)
    except Exception:
        xref_limit = 0
    for xref in range(1, xref_limit):
        if xref in seen_xrefs:
            continue
        try:
            obj_txt = str(doc.xref_object(xref, compressed=True) or "")
        except Exception:
            continue
        if not re.search(r"/Type\s*/Sig\b", obj_txt):
            continue
        seen_xrefs.add(xref)
        signer, issuer, s_time, status, ver = _parse_sig_contents_with_asn1(obj_txt, raw_bytes)
        raw_m = _extract_pdf_dict_str(obj_txt, "M")
        results.append(
            PdfSignatureInfo(
                field_name=f"Sig#{xref}",
                subfilter=_extract_pdf_dict_str(obj_txt, "SubFilter"),
                signer_name=signer or _extract_pdf_dict_str(obj_txt, "Name"),
                issuer_name=issuer,
                signing_time=s_time or (_format_pdf_date(raw_m) if raw_m else ""),
                reason=_extract_pdf_dict_str(obj_txt, "Reason"),
                location=_extract_pdf_dict_str(obj_txt, "Location"),
                status_summary=status or "Dijital İmza Sözlüğü Mevcut",
                verified=ver,
            )
        )
    return results


def _collect_pdf_fonts(doc) -> List[PdfFontInfo]:
    """Belgedeki tüm sayfalarda kullanılan fontları birleştirip gömülme/alt küme durumlarını döndürür."""
    font_map: Dict[Tuple[str, str, str], Dict] = {}
    for p_idx in range(int(doc.page_count or 0)):
        page = doc.load_page(p_idx)
        try:
            raw_fonts = page.get_fonts(full=True) or ()
        except Exception:
            continue
        for f in raw_fonts:
            if len(f) < 5:
                continue
            ext = str(f[1] or "").strip().lower()
            ftype = str(f[2] or "").strip() or "-"
            basefont = str(f[3] or "").strip() or "Bilinmeyen"
            encoding = str(f[5] if len(f) > 5 else "").strip() or "-"
            is_subset = bool(_PDF_SUBSET_PREFIX_RE.match(basefont))
            is_embedded = bool(ext and ext not in ("n/a", "none"))
            key = (basefont, ftype, encoding)
            rec = font_map.setdefault(
                key,
                {"embedded": is_embedded, "subset": is_subset, "pages": set()},
            )
            rec["embedded"] = rec["embedded"] or is_embedded
            rec["subset"] = rec["subset"] or is_subset
            rec["pages"].add(p_idx)

    items = [
        PdfFontInfo(
            name=name,
            font_type=ftype,
            encoding=enc,
            embedded=rec["embedded"],
            subset=rec["subset"],
            page_count=len(rec["pages"]),
        )
        for (name, ftype, enc), rec in font_map.items()
    ]
    items.sort(key=lambda item: item.name.lower())
    return items


def _compute_file_sha256_and_bytes(file_path: str, max_sig_bytes: int = 32 * 1024 * 1024) -> Tuple[str, int, bytes]:
    """Dosya SHA-256 özetini akışla hesaplar; küçük/orta dosyalar için imza denetimine ham baytları döndürür."""
    hasher = hashlib.sha256()
    size = 0
    chunks: List[bytes] = []
    keep_bytes = True
    with open(file_path, "rb") as fp:
        while True:
            blk = fp.read(65536)
            if not blk:
                break
            hasher.update(blk)
            size += len(blk)
            if keep_bytes:
                if size <= max_sig_bytes:
                    chunks.append(blk)
                else:
                    chunks.clear()
                    keep_bytes = False
    return hasher.hexdigest(), size, (b"".join(chunks) if keep_bytes else b"")


def inspect_pdf_file(file_path: str, engine=None, password: str = "") -> PdfInspectionReport:
    """Belirtilen PDF dosyasını meta, SHA-256, güvenlik/izin, risk, imza, font ve bileşen açısından denetler."""
    norm = os.path.normpath(str(file_path or "")) if file_path else ""
    if not norm or not os.path.isfile(norm):
        return PdfInspectionReport(file_path=norm, error="PDF dosyası diskte bulunamadı.")

    rep = PdfInspectionReport(file_path=norm)
    try:
        rep.file_sha256, rep.size_bytes, raw_bytes = _compute_file_sha256_and_bytes(norm)
    except OSError as exc:
        rep.error = f"Dosya okunamadı: {exc}"
        return rep

    own_engine = engine is None
    active_engine = engine if engine is not None else PdfEngineDocument(norm, password=password, cache_max_items=1, cache_max_mb=4)
    try:
        if active_engine.error:
            rep.error = active_engine.error
            return rep
        if active_engine.needs_password:
            rep.is_encrypted = True
            rep.error = "Belge şifre korumalı; denetlemek için parola gerekiyor."
            return rep

        with active_engine._lock:
            doc = getattr(active_engine, "_doc", None)
            if doc is None or getattr(active_engine, "_closed", False):
                rep.error = "PDF belgesi açık değil."
                return rep

            raw_meta = doc.metadata or {}
            rep.pdf_version = str(raw_meta.get("format") or "")
            rep.title = str(raw_meta.get("title") or "")
            rep.author = str(raw_meta.get("author") or "")
            rep.subject = str(raw_meta.get("subject") or "")
            rep.keywords = str(raw_meta.get("keywords") or "")
            rep.creator = str(raw_meta.get("creator") or "")
            rep.producer = str(raw_meta.get("producer") or "")
            rep.creation_date = _format_pdf_date(str(raw_meta.get("creationDate") or ""))
            rep.mod_date = _format_pdf_date(str(raw_meta.get("modDate") or ""))
            rep.page_count = int(doc.page_count or 0)

            paper_counts: Counter = Counter()
            annot_cnt = 0
            form_cnt = 0
            link_cnt = 0
            for p_idx in range(rep.page_count):
                page = doc.load_page(p_idx)
                paper_counts[classify_pdf_paper_size(float(page.rect.width), float(page.rect.height))] += 1
                try:
                    for a in page.annots() or ():
                        if str((a.type or ("", ""))[1] or "") != "Popup":
                            annot_cnt += 1
                except Exception:
                    pass
                try:
                    form_cnt += len(list(page.widgets() or ()))
                except Exception:
                    pass
                try:
                    link_cnt += len(page.get_links() or ())
                except Exception:
                    pass

            if paper_counts:
                if len(paper_counts) == 1:
                    lbl, cnt = paper_counts.most_common(1)[0]
                    rep.paper_summary = f"{lbl} ({cnt} sayfa)"
                else:
                    rep.paper_summary = "Karışık: " + ", ".join(f"{k} ({v})" for k, v in paper_counts.most_common(4))
            rep.annotation_count = annot_cnt
            rep.form_field_count = form_cnt
            rep.link_count = link_cnt
            try:
                rep.toc_count = len(doc.get_toc(simple=True) or ())
            except Exception:
                rep.toc_count = 0

            rep.is_encrypted = bool(active_engine.is_encrypted)
            enc_code = int(raw_meta.get("encryption", 0) or 0) if isinstance(raw_meta.get("encryption"), int) else 0
            if enc_code == 0 and rep.is_encrypted:
                enc_txt = str(raw_meta.get("encryption") or "").strip()
                rep.encryption_method = enc_txt if enc_txt and enc_txt.lower() != "none" else "Şifreli PDF"
            else:
                rep.encryption_method = _ENC_METHOD_MAP.get(enc_code, f"Şifreli (Kod {enc_code})")
            rep.permissions = _decode_pdf_permissions(getattr(doc, "permissions", -1), rep.is_encrypted)
            rep.risks = _scan_pdf_risks(doc)
            rep.signatures = _inspect_pdf_signatures(doc, raw_bytes)
            rep.fonts = _collect_pdf_fonts(doc)

        rep.is_scanned = active_engine.detect_is_scanned()
        imgs = list_pdf_embedded_images(active_engine)
        rep.image_count = len(imgs)
        rep.image_total_bytes = sum(a.size_bytes for a in imgs)
        embs = list_pdf_embedded_files(active_engine)
        rep.embedded_file_count = len(embs)
        rep.embedded_file_total_bytes = sum(e.size_bytes for e in embs)
        return rep
    finally:
        if own_engine:
            active_engine.close()


def format_pdf_inspection_text(report: PdfInspectionReport) -> str:
    """PDF teknik denetim raporunu panoya kopyalamaya uygun düzenli Türkçe metne dönüştürür."""
    lines = ["=== PDF Teknik Denetim ve Belge Özellikleri Raporu ==="]
    lines.append(f"Dosya: {report.file_path}")
    lines.append(f"Boyut: {MTPService.format_file_size(report.size_bytes)}  •  Sürüm: {report.pdf_version or '-'}")
    lines.append(f"SHA-256: {report.file_sha256}")
    lines.append(f"Sayfa: {report.page_count}  •  Kağıt: {report.paper_summary or '-'}")
    if report.title:
        lines.append(f"Başlık: {report.title}")
    if report.author:
        lines.append(f"Yazar: {report.author}")
    if report.creator or report.producer:
        lines.append(f"Oluşturucu / Üretici: {report.creator or '-'} / {report.producer or '-'}")
    lines.append(f"Şifreleme: {report.encryption_method}")
    if report.risks:
        lines.append("Riskli Eylemler: " + ", ".join(f"{r.kind} ({r.severity})" for r in report.risks))
    else:
        lines.append("Riskli Eylemler: Tespit edilmedi")
    lines.append(f"Dijital İmza Sayısı: {len(report.signatures)}")
    lines.append(f"Font Sayısı: {len(report.fonts)}")
    lines.append(
        f"Bileşenler: {report.image_count} görsel, {report.embedded_file_count} ek, "
        f"{report.annotation_count} not, {report.form_field_count} form, {report.link_count} bağlantı"
    )
    return "\n".join(lines)
