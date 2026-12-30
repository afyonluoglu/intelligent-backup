"""UDF (.udf) belgeleri için saf Python hukuki künye çıkarımı ve referans analiz motoru."""

from dataclasses import dataclass, field
import os
import re
from typing import Dict, List, Optional, Tuple

MAX_REFS_PER_CATEGORY = 200

_TR_KEY_MAP = str.maketrans({
    "ç": "c", "Ç": "c",
    "ğ": "g", "Ğ": "g",
    "ı": "i", "İ": "i",
    "ö": "o", "Ö": "o",
    "ş": "s", "Ş": "s",
    "ü": "u", "Ü": "u",
})

_COURT_KEYWORDS = (
    "MAHKEMESİ",
    "MAHKEMESI",
    "CUMHURİYET BAŞSAVCILIĞI",
    "CUMHURIYET BASSAVCILIGI",
    "İCRA DAİRESİ",
    "ICRA DAIRESI",
    "İCRA MÜDÜRLÜĞÜ",
    "ICRA MUDURLUGU",
    "BÖLGE ADLİYE",
    "BOLGE ADLIYE",
    "BÖLGE İDARE",
    "BOLGE IDARE",
    "YARGITAY",
    "DANIŞTAY",
    "DANISTAY",
    "ANAYASA MAHKEMESİ",
    "AĞIR CEZA",
    "ASLİYE HUKUK",
    "ASLİYE CEZA",
    "SULH HUKUK",
    "SULH CEZA",
    "İŞ MAHKEMESİ",
    "AİLE MAHKEMESİ",
    "TÜKETİCİ MAHKEMESİ",
    "TİCARET MAHKEMESİ",
    "VERGİ MAHKEMESİ",
    "İDARE MAHKEMESİ",
)

_RE_ESAS_1 = re.compile(r"Esas\s*(?:No|Numarası|Numarasi)?\s*[:.\-]?\s*(\d{4}\s*/\s*\d+)", re.IGNORECASE)
_RE_ESAS_2 = re.compile(r"\b(\d{4}\s*/\s*\d+)\s*E\.?(?:\b|(?=\s|$|[.,;]))")
_RE_KARAR_1 = re.compile(r"Karar\s*(?:No|Numarası|Numarasi)?\s*[:.\-]?\s*(\d{4}\s*/\s*\d+)", re.IGNORECASE)
_RE_KARAR_2 = re.compile(r"\b(\d{4}\s*/\s*\d+)\s*K\.?(?:\b|(?=\s|$|[.,;]))")
_RE_SORUSTURMA = re.compile(r"Soruşturma\s*(?:No|Numarası|Numarasi)?\s*[:.\-]?\s*(\d{4}\s*/\s*\d+)", re.IGNORECASE)
_RE_ICRA = re.compile(
    r"(?:İcra\s*(?:Dosya|Takip|No)?|Dosya|Takip)\s*(?:No|Numarası|Numarasi)?\s*[:.\-]?\s*(\d{4}\s*/\s*\d+)",
    re.IGNORECASE,
)
_RE_ICRA_EXPLICIT = re.compile(r"İcra\s*No\s*[:.\-]?\s*(\d{4}\s*/\s*\d+)", re.IGNORECASE)
_RE_VERIFY_CODE = re.compile(
    r"(?:UYAP\s*)?Doğrulama\s*Kodu\s*[:.\-]?\s*([A-Za-z0-9\-]{5,40})",
    re.IGNORECASE,
)
_RE_SICIL_NO = re.compile(
    r"(?:UYAP\s*|Hakim\s*|Savcı\s*|Avukat\s*|Baro\s*)?Sicil\s*(?:No|Numarası|Numarasi)?\s*[:.\-]?\s*([0-9]{4,12})",
    re.IGNORECASE,
)

_RE_LAW_ABBR = re.compile(
    r"\b(?:HMK|TBK|TCK|CMK|İİK|IIK|TMK|TTK|İYUK|IYUK|VUK|AATUHK|KVKK|KMK|KVK|GVK|MK|BK|HUMK|MÖHUK|TKHK|SMK|FSEK|AYM|AİHS|Anayasa)\b"
    r"(?:'(?:nın|nin|nun|nün|na|ne|da|de|ta|te|yı|yi|yu|yü))?"
    r"(?:\s*(?:m\.|md\.|mad\.|madde)\s*\d+(?:\s*/\s*[a-zA-Z0-9çğıöşüÇĞİÖŞÜ]+)?(?:\s*(?:ve\s*devamı|vd\.|f\.\s*\d+|b\.\s*[a-zA-Z0-9]+))?)?",
)
_RE_LAW_NUMBERED = re.compile(
    r"\b\d{3,4}\s+[Ss]ayılı\s+[A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü\s]{2,45}?(?:Kanun(?:u|unun|una|unda|un)?|Yasa(?:sı|sının)?)\b"
)
_RE_LAW_ARTICLE_ONLY = re.compile(r"\b(?:[Mm]adde|[Mm]d\.|[Mm]\.)\s*\d+(?:\s*/\s*[a-zA-Z0-9]+)?\b")

_RE_AMOUNT_SUFFIX = re.compile(
    r"(?<!\w)\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?\s*(?:(?:TL|USD|EUR|GBP|Türk\s*Lirası|ABD\s*Doları|Dolar|Euro)\b|[₺$€£])",
    re.IGNORECASE,
)
_RE_AMOUNT_PREFIX = re.compile(r"(?:₺|\$|€|£)\s*\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{1,2})?")

_RE_DATE_NUM = re.compile(r"\b(?:0?[1-9]|[12]\d|3[01])[./-](?:0?[1-9]|1[0-2])[./-](?:19\d{2}|20\d{2})\b")
_RE_DATE_TEXT = re.compile(
    r"\b(?:0?[1-9]|[12]\d|3[01])\s+(?:Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+(?:19\d{2}|20\d{2})\b",
    re.IGNORECASE,
)

_RE_IBAN_TR = re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)
_RE_TCKN = re.compile(r"(?<!\d)\d{11}(?!\d)")


@dataclass
class LegalReference:
    """Belge içinde atlanabilir tek bir hukuki referansı (kanun, tutar, tarih, TCKN/IBAN) temsil eder."""

    category: str
    label: str
    match_text: str
    start_offset: int
    end_offset: int
    occurrence_index: int = 0


@dataclass
class LegalCaseSummary:
    """UDF belgesinden çıkarılan dava künyesi ve kategorize edilmiş hukuki referans özetidir."""

    court_name: str = ""
    esas_no: str = ""
    karar_no: str = ""
    sorusturma_no: str = ""
    icra_no: str = ""
    verification_code: str = ""
    sicil_no: str = ""
    references: List[LegalReference] = field(default_factory=list)
    counts_by_category: Dict[str, int] = field(default_factory=dict)

    def has_header_info(self) -> bool:
        """Dava künyesi alanlarından en az birinin dolu olup olmadığını döndürür."""
        return any((
            self.court_name,
            self.esas_no,
            self.karar_no,
            self.sorusturma_no,
            self.icra_no,
            self.verification_code,
            self.sicil_no,
        ))


def is_valid_tckn(value: str) -> bool:
    """11 haneli T.C. Kimlik Numarasını resmi kontrol basamağı algoritmasıyla doğrular."""
    s = str(value or "").strip()
    if len(s) != 11 or not s.isdigit() or s[0] == "0":
        return False
    digits = [int(ch) for ch in s]
    odd_sum = sum(digits[0:9:2])
    even_sum = sum(digits[1:8:2])
    d10 = ((odd_sum * 7) - even_sum) % 10
    if digits[9] != d10:
        return False
    d11 = sum(digits[0:10]) % 10
    return digits[10] == d11


def is_valid_iban_tr(value: str) -> bool:
    """Türk IBAN numarasını (TR + 24 rakam) ISO 13616 MOD-97 algoritmasıyla doğrular."""
    cleaned = re.sub(r"\s+", "", str(value or "")).upper()
    if not re.fullmatch(r"TR\d{24}", cleaned):
        return False
    rearranged = cleaned[4:] + cleaned[:4]
    numeric = "".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in rearranged)
    try:
        return int(numeric) % 97 == 1
    except ValueError:
        return False


def _norm_key(key: str) -> str:
    """Türkçe karakterleri ASCII karşılıklarına çevirip alfasayısal küçük harfli arama anahtarı üretir."""
    return re.sub(r"[^a-z0-9]", "", str(key or "").translate(_TR_KEY_MAP).lower())


def _norm_case_no(raw: str) -> str:
    """Esas, karar, soruşturma veya icra numarasındaki boşlukları temizleyerek normalleştirir."""
    return re.sub(r"\s+", "", str(raw or "").strip())


def _extract_court_name(text: str) -> str:
    """Belgenin ilk satırlarından mahkeme veya adli kurum başlığını çıkarır."""
    lines = [ln.strip() for ln in text.splitlines()[:25]]
    tc_prefix = False
    collected: List[str] = []
    for ln in lines:
        if not ln:
            if collected:
                break
            continue
        compact = re.sub(r"\s+", " ", ln)
        upper = compact.upper()
        if re.fullmatch(r"T\.?\s*C\.?", compact, re.IGNORECASE):
            tc_prefix = True
            collected.append("T.C.")
            continue
        if any(kw in upper for kw in _COURT_KEYWORDS) and len(compact) <= 120:
            collected.append(compact)
            # Tek bir T.C. + mahkeme başlığını tamamladıktan sonra diğer satırlara taşma
            if tc_prefix or len(collected) >= 2:
                break
            continue
        if tc_prefix and len(collected) == 1 and len(compact) <= 60:
            collected.append(compact)
            continue
        if collected:
            break
    if not collected:
        return ""
    return re.sub(r"\s+", " ", " ".join(collected)).strip()


def _find_prop_value(properties: Dict[str, str], keywords: Tuple[str, ...]) -> str:
    """Özellikler sözlüğünde verilen anahtar kelimelerle eşleşen ilk dolu değeri döndürür."""
    for k, v in (properties or {}).items():
        nk = _norm_key(k)
        if any(kw in nk for kw in keywords):
            val = str(v or "").strip()
            if val:
                return val
    return ""


def _spans_overlap(s1: int, e1: int, used: List[Tuple[int, int]]) -> bool:
    """Verilen karakter aralığının kullanılmış aralıklarla çakışıp çakışmadığını döndürür."""
    for us, ue in used:
        if s1 < ue and e1 > us:
            return True
    return False


def _mask_tckn_label(digits: str) -> str:
    """T.C. Kimlik Numarasının orta hanelerini gizleyerek görüntüleme etiketi üretir."""
    return f"TCKN: {digits[:3]}****{digits[-4:]}"


def _mask_iban_label(raw_iban: str) -> str:
    """Türk IBAN numarasının orta hanelerini gizleyerek görüntüleme etiketi üretir."""
    c = re.sub(r"\s+", "", raw_iban).upper()
    return f"IBAN: {c[:4]} **** **** {c[-4:]}"


def _collect_pattern_refs(
    text: str,
    category: str,
    patterns: List[re.Pattern],
    used_spans: List[Tuple[int, int]],
    validator=None,
    label_fn=None,
    limit: int = MAX_REFS_PER_CATEGORY,
) -> List[LegalReference]:
    """Verilen regex desenleriyle metindeki çakışmasız hukuki referansları doğrulayarak toplar."""
    found: List[LegalReference] = []
    for pat in patterns:
        for m in pat.finditer(text):
            if len(found) >= limit:
                return found
            s, e = m.start(), m.end()
            if _spans_overlap(s, e, used_spans):
                continue
            raw = m.group(0).strip()
            if not raw:
                continue
            if validator is not None and not validator(raw):
                continue
            used_spans.append((s, e))
            lbl = label_fn(raw) if label_fn is not None else re.sub(r"\s+", " ", raw)
            found.append(LegalReference(category=category, label=lbl, match_text=raw, start_offset=s, end_offset=e))
    return found


def analyze_udf_legal_document(doc_or_text, properties: Optional[Dict[str, str]] = None) -> LegalCaseSummary:
    """UDF belgesinden veya düz metinden dava künyesini ve atlanabilir hukuki referansları çıkarır."""
    if isinstance(doc_or_text, str):
        text = doc_or_text
        props = dict(properties or {})
    else:
        text = str(getattr(doc_or_text, "raw_text", "") or "")
        doc_props = getattr(doc_or_text, "properties", None) or {}
        props = dict(doc_props)
        if properties:
            props.update(properties)

    summary = LegalCaseSummary()
    if not text and not props:
        return summary

    # Künye çıkarımı (F3.1)
    summary.court_name = _extract_court_name(text)
    m_esas = _RE_ESAS_1.search(text) or _RE_ESAS_2.search(text)
    if m_esas:
        summary.esas_no = _norm_case_no(m_esas.group(1))
    m_karar = _RE_KARAR_1.search(text) or _RE_KARAR_2.search(text)
    if m_karar:
        summary.karar_no = _norm_case_no(m_karar.group(1))
    m_sor = _RE_SORUSTURMA.search(text)
    if m_sor:
        summary.sorusturma_no = _norm_case_no(m_sor.group(1))
    m_icra = _RE_ICRA_EXPLICIT.search(text) or (
        _RE_ICRA.search(text) if ("icra" in text.lower() or "İcra" in text or "İCRA" in text) else None
    )
    if m_icra:
        summary.icra_no = _norm_case_no(m_icra.group(1))

    summary.verification_code = _find_prop_value(props, ("uyapdogrulamakodu", "dogrulama", "verification"))
    if not summary.verification_code:
        m_ver = _RE_VERIFY_CODE.search(text)
        if m_ver:
            summary.verification_code = m_ver.group(1).strip()

    summary.sicil_no = _find_prop_value(props, ("uyapsicil", "sicil"))
    if not summary.sicil_no:
        m_sic = _RE_SICIL_NO.search(text)
        if m_sic:
            summary.sicil_no = m_sic.group(1).strip()

    # Referans çıkarımı (F3.2) — ID/IBAN önce taranır ki TCKN/IBAN rakamları tutarla çakışmasın
    used_id: List[Tuple[int, int]] = []
    iban_refs = _collect_pattern_refs(
        text, "id_iban", [_RE_IBAN_TR], used_id,
        validator=is_valid_iban_tr, label_fn=_mask_iban_label,
    )
    tckn_refs = _collect_pattern_refs(
        text, "id_iban", [_RE_TCKN], used_id,
        validator=is_valid_tckn, label_fn=_mask_tckn_label,
        limit=max(0, MAX_REFS_PER_CATEGORY - len(iban_refs)),
    )
    id_refs = iban_refs + tckn_refs

    used_law: List[Tuple[int, int]] = []
    law_refs = _collect_pattern_refs(
        text, "law", [_RE_LAW_NUMBERED, _RE_LAW_ABBR, _RE_LAW_ARTICLE_ONLY], used_law,
    )

    used_amount: List[Tuple[int, int]] = list(used_id)
    amount_refs = _collect_pattern_refs(
        text, "amount", [_RE_AMOUNT_SUFFIX, _RE_AMOUNT_PREFIX], used_amount,
    )

    used_date: List[Tuple[int, int]] = list(used_id)
    date_refs = _collect_pattern_refs(
        text, "date", [_RE_DATE_NUM, _RE_DATE_TEXT], used_date,
    )

    all_refs = law_refs + amount_refs + date_refs + id_refs
    all_refs.sort(key=lambda r: (r.start_offset, r.end_offset))

    # Aynı metin birden fazla geçerse tıklamada doğru eşleşmeye atlamak için 0-tabanlı sıra hesapla
    for ref in all_refs:
        count = 0
        pos = 0
        while True:
            idx = text.find(ref.match_text, pos)
            if idx == -1 or idx >= ref.start_offset:
                break
            count += 1
            pos = idx + 1
        ref.occurrence_index = count

    summary.references = all_refs
    summary.counts_by_category = {
        "law": len(law_refs),
        "amount": len(amount_refs),
        "date": len(date_refs),
        "id_iban": len(id_refs),
    }
    return summary


def format_legal_summary_text(summary: Optional[LegalCaseSummary], file_path: str = "") -> str:
    """Dava künyesi özetini panoya kopyalanabilir düzenli Türkçe metne dönüştürür."""
    lines: List[str] = []
    if file_path:
        lines.append(f"Dosya: {os.path.basename(file_path)}")
    if summary is None:
        lines.append("Hukuki künye bilgisi bulunamadı.")
        return "\n".join(lines)

    fields = (
        ("Mahkeme / Kurum", summary.court_name),
        ("Esas No", summary.esas_no),
        ("Karar No", summary.karar_no),
        ("Soruşturma No", summary.sorusturma_no),
        ("İcra No", summary.icra_no),
        ("Doğrulama Kodu", summary.verification_code),
        ("Sicil No", summary.sicil_no),
    )
    for title, val in fields:
        if val:
            lines.append(f"{title}: {val}")

    if not summary.has_header_info():
        lines.append("Standart dava künyesi tespit edilmedi.")

    counts = summary.counts_by_category or {}
    if summary.references:
        lines.append(
            f"Referanslar: {counts.get('law', 0)} kanun/madde, "
            f"{counts.get('amount', 0)} tutar, "
            f"{counts.get('date', 0)} tarih, "
            f"{counts.get('id_iban', 0)} TCKN/IBAN"
        )
    return "\n".join(lines)
