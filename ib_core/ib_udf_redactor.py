"""UDF (.udf) belgeleri için KVKK uyumlu, salt-okunur ve tutarlı etiketli maskeleme motoru."""

from dataclasses import dataclass, field
import re
from typing import Dict, List, Optional, Tuple

from ib_core.ib_udf_legal_analyzer import is_valid_iban_tr, is_valid_tckn
from ib_core.ib_udf_parser import UdfDocument, UdfParagraph, UdfTable, UdfTextRun

_RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_RE_IBAN_TR = re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE)
_RE_TCKN = re.compile(r"(?<!\d)\d{11}(?!\d)")
_RE_PHONE_TR = re.compile(
    r"(?<!\d)(?:(?:\+90|0090)\s*(?:\(\s*[2-5]\d{2}\s*\)|[2-5]\d{2})|0\s*(?:\(\s*[2-5]\d{2}\s*\)|[2-5]\d{2}))"
    r"[\s.\-]?\d{3}[\s.\-]?\d{2}[\s.\-]?\d{2}(?!\d)"
)
_RE_PLATE_TR = re.compile(r"\b(?:0[1-9]|[1-7]\d|8[01])\s+[A-Z]{1,3}\s+\d{2,4}\b")

_PLATE_EXCLUDED_MID = frozenset({
    "TL", "USD", "EUR", "GBP", "HMK", "TBK", "TCK", "CMK",
    "TMK", "TTK", "IIK", "AY", "YIL", "NO", "ADET", "MAD", "MD",
})

_TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı"})
_TR_UPPER_MAP = str.maketrans({"i": "İ", "ı": "I"})
_TYPE_TITLES = (
    ("custom", "Özel / Kişi"),
    ("person_name", "Ad Soyad"),
    ("tckn", "TCKN"),
    ("iban", "IBAN"),
    ("phone", "Telefon"),
    ("email", "E-posta"),
    ("plate", "Plaka"),
)

def _tr_ci_literal(text: str) -> str:
    """Türkçe büyük/küçük harf çiftlerini (İ/i, I/ı dahil) regex karakter sınıfına çevirir."""
    pairs = {
        "i": "[iİ]", "İ": "[iİ]",
        "ı": "[ıI]", "I": "[ıI]",
        "ç": "[çÇ]", "Ç": "[çÇ]",
        "ğ": "[ğĞ]", "Ğ": "[ğĞ]",
        "ö": "[öÖ]", "Ö": "[öÖ]",
        "ş": "[şŞ]", "Ş": "[şŞ]",
        "ü": "[üÜ]", "Ü": "[üÜ]",
        "â": "[âÂaA]", "Â": "[âÂaA]",
    }
    out: List[str] = []
    for ch in text:
        if ch in pairs:
            out.append(pairs[ch])
        elif ch.isspace():
            out.append(r"[ \t]+")
        elif ch.isalpha():
            lo, up = ch.lower(), ch.upper()
            out.append(f"[{lo}{up}]" if lo != up else re.escape(ch))
        else:
            out.append(re.escape(ch))
    return "".join(out)


_CONTEXT_LABEL_TERMS = (
    "Davacı", "Davalı", "Vekili", "Av.", "Av", "Avukat", "Müşteki", "Sanık", "Şüpheli",
    "Mağdur", "Katılan", "Tanık", "Bilirkişi", "Alacaklı", "Borçlu", "Başvurucu",
    "Adı Soyadı", "Ad Soyad", "Hakim", "Hâkim", "Başkan", "Üye", "Savcı",
    "Cumhuriyet Savcısı", "Katip", "Zabıt Katibi", "Müdür",
)

_RE_NAME_TITLE_CAPS = re.compile(
    r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,20}(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,20})?)[ \t]+([A-ZÇĞİÖŞÜ]{2,22})\b"
)
_RE_NAME_CONTEXT = re.compile(
    r"\b(?:" + "|".join(_tr_ci_literal(t) for t in _CONTEXT_LABEL_TERMS) + r")"
    r"(?:[ \t]*[:\-][ \t]*|[ \t]+)(?:[Aa][Vv]\.?[ \t]+)?"
    r"([A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,20}(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,20}){1,2})\b"
)
_RE_NAME_BEFORE_TCKN = re.compile(
    r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,20}(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,20}){1,2})"
    r"[ \t]*(?:[-–—:(]|T\.?C\.?K\.?N?\.?[ \t]*:?)[ \t]*(\d{11})(?!\d)"
)

_NON_PERSON_WORDS = frozenset({
    "TL", "USD", "EUR", "GBP", "HMK", "TBK", "TCK", "CMK", "İİK", "IIK", "TMK", "TTK",
    "İYUK", "IYUK", "VUK", "KVKK", "UYAP", "UDF", "TCKN", "IBAN", "TC", "VE", "İLE", "NO",
    "SAYILI", "GÜN", "AY", "YIL", "ADET", "MAD", "MD", "MADDE", "MAHKEME", "MAHKEMESİ",
    "MAHKEMESI", "DAİRE", "DAİRESİ", "DAIRESI", "MÜDÜRLÜK", "MÜDÜRLÜĞÜ", "MUDURLUGU",
    "BAŞKANLIK", "BAŞKANLIĞI", "BASKANLIGI", "SAVCILIK", "SAVCILIĞI", "BAŞSAVCILIĞI",
    "VEZNE", "VEZNESİ", "BÜRO", "BÜROSU", "ÖN", "POSTA", "REDDİYAT", "REDDİYATI",
    "REDDİYATLARI", "KARAR", "ESAS", "DOSYA", "DOSYASI", "TARİH", "TARİHİ", "TOPLAM",
    "TUTAR", "TUTARI", "MAKBUZ", "MAKBUZU", "TAHSİLAT", "TEBLİGAT", "TEVDİ", "LİSTE",
    "LİSTESİ", "KANUN", "KANUNU", "BÖLÜM", "BÖLÜMÜ", "BİRİM", "BİRİMİ", "GENEL", "ÖZEL",
    "TÜRK", "TÜRKİYE", "CUMHURİYET", "İDARE", "IDARE", "ASLİYE", "ASLIYE", "SULH",
    "AĞIR", "BÖLGE", "HUKUK", "CEZA", "İCRA", "ICRA", "AİLE", "İŞ", "VERGİ", "TİCARET",
    "TÜKETİCİ", "DAVACI", "DAVALI", "VEKİL", "VEKİLİ", "SANIK", "ŞÜPHELİ", "MÜŞTEKİ",
    "MAĞDUR", "KATILAN", "TANIK", "BİLİRKİŞİ", "ALACAKLI", "BORÇLU", "BAŞVURUCU",
    "HAKİM", "HÂKİM", "SAVCI", "KATİP", "KATIP", "AVUKAT", "MÜDÜR", "BAŞKAN", "ÜYE",
    "AD", "ADI", "SOYAD", "SOYADI", "İMZA", "İMZASI", "ADRES", "ADRESİ", "BANKA",
    "BANKASI", "ŞUBE", "ŞUBESİ", "HESAP", "HESABI", "ŞİRKET", "ŞİRKETİ", "KURUM",
    "KURUMU", "OCAK", "ŞUBAT", "MART", "NİSAN", "MAYIS", "HAZİRAN", "TEMMUZ", "AĞUSTOS",
    "EYLÜL", "EKİM", "KASIM", "ARALIK", "ANKARA", "İSTANBUL", "İZMİR", "ISPARTA",
    "BURSA", "ANTALYA", "ADANA", "KONYA", "PLAKA", "TARAF", "ARAÇ", "KONU", "TALEP",
    "SONUÇ", "GEREĞİ", "KALEM", "İLGİLİ", "İLGİSİ", "SAYIN", "BAŞLIK", "METİN", "METNİ",
    "ÖDEME", "REFERANS", "NUMARALI", "AÇIKLAMA", "TÜM", "ASIL", "ALACAK", "FAİZ",
    "DAVA", "DİLEKÇESİ", "DİLEKÇE", "HUSUS", "HUSUSUNDA", "OLUNUR", "YUKARIDA", "AŞAĞIDA",
})


@dataclass
class RedactionOptions:
    """KVKK maskeleme kategorileri ve kullanıcı tanımlı özel ifadeler."""

    mask_tckn: bool = True
    mask_iban: bool = True
    mask_phone: bool = True
    mask_email: bool = True
    mask_plate: bool = True
    mask_person_name: bool = True
    custom_terms: Tuple[str, ...] = ()


@dataclass
class RedactionResult:
    """Maskeleme çıktısı, tutarlı eşleme sözlüğü ve kategori istatistiklerini taşır."""

    redacted_text: str
    redacted_doc: Optional[UdfDocument] = None
    mapping: Dict[str, str] = field(default_factory=dict)
    counts_by_type: Dict[str, int] = field(default_factory=dict)
    total_replacements: int = 0

    @property
    def total_unique(self) -> int:
        """Maskelenen benzersiz hassas değer sayısını döndürür."""
        return len(self.mapping)


def _tr_lower(text: str) -> str:
    """Metni Türkçe İ/i ve I/ı kurallarına uygun olarak küçük harfe çevirir."""
    return str(text or "").translate(_TR_LOWER_MAP).lower()


def _tr_upper(text: str) -> str:
    """Metni Türkçe i/İ ve ı/I kurallarına uygun olarak büyük harfe çevirir."""
    return str(text or "").translate(_TR_UPPER_MAP).upper()


def _is_plausible_person_name(raw_name: str) -> bool:
    """Yakalanan 2-3 kelimelik ifadenin kurum/başlık/kısaltma değil gerçek kişi adı olup olmadığını kontrol eder."""
    tokens = [t.strip(".,;:()[]\"'") for t in str(raw_name or "").split()]
    if len(tokens) < 2 or len(tokens) > 3:
        return False
    for tok in tokens:
        if len(tok) < 2 or not tok.isalpha():
            return False
        if _tr_upper(tok) in _NON_PERSON_WORDS:
            return False
    return True


def parse_custom_redaction_entry(raw_entry: str) -> Tuple[str, Optional[str]]:
    """Özel maskeleme satırını ('ifade' veya 'ifade:ETİKET') ayrıştırıp (ifade, '[ETİKET]'|None) döndürür."""
    s = str(raw_entry or "").strip()
    if not s:
        return "", None
    if ":" not in s:
        return s, None
    left, right = s.rsplit(":", 1)
    term = left.strip()
    label_raw = right.strip()
    if not term or not label_raw:
        return s, None
    while label_raw.startswith("[") and label_raw.endswith("]"):
        label_raw = label_raw[1:-1].strip()
    if not label_raw:
        return term, None
    return term, f"[{label_raw}]"


def _build_tr_ci_pattern(term: str) -> re.Pattern:
    """Türkçe I/ı ve İ/i harflerini kapsayan büyük/küçük harf duyarsız regex derler."""
    cleaned = re.sub(r"\s+", " ", str(term or "").replace("\u200b", "").replace("\ufeff", "")).strip()
    parts: List[str] = []
    for ch in cleaned:
        if ch in ("i", "İ"):
            parts.append("[iİ]")
        elif ch in ("ı", "I"):
            parts.append("[ıI]")
        elif ch.isspace():
            parts.append(r"\s+")
        else:
            parts.append(re.escape(ch))
    return re.compile("".join(parts), re.IGNORECASE)


def _spans_overlap(s1: int, e1: int, used: List[Tuple[int, int]]) -> bool:
    """Verilen karakter aralığının kullanılmış aralıklarla çakışıp çakışmadığını döndürür."""
    for us, ue in used:
        if s1 < ue and e1 > us:
            return True
    return False


class _RedactionContext:
    """Aynı belge boyunca aynı hassas değere tutarlı etiket ([TCKN-1] vb.) atar."""

    def __init__(self, options: RedactionOptions):
        self.options = options
        self.mapping: Dict[str, str] = {}
        self.type_counters: Dict[str, int] = {}
        self.counts_by_type: Dict[str, int] = {}
        self.total_replacements = 0
        parsed_terms: List[Tuple[str, Optional[str]]] = []
        for raw_item in (options.custom_terms or ()):
            term, fixed_label = parse_custom_redaction_entry(raw_item)
            if term:
                parsed_terms.append((term, fixed_label))
        parsed_terms.sort(key=lambda pair: (len(pair[0]), 1 if pair[1] else 0), reverse=True)
        self._custom_patterns: List[Tuple[str, Optional[str], re.Pattern]] = [
            (term, fixed_label, _build_tr_ci_pattern(term)) for term, fixed_label in parsed_terms
        ]
        self._known_person_names: Dict[str, re.Pattern] = {}

    def _register_person_candidate(self, cand: str) -> None:
        """Geçerli kişi adı adayını bilinen ad-soyad sözlüğüne Türkçe duyarsız desenle kaydeder."""
        cleaned = str(cand or "").strip()
        if not _is_plausible_person_name(cleaned):
            return
        canonical = re.sub(r"\s+", " ", _tr_lower(cleaned)).strip()
        if canonical not in self._known_person_names:
            self._known_person_names[canonical] = _build_tr_ci_pattern(cleaned)

    def prescan_person_names(self, text: str) -> None:
        """İki geçişli maskelemenin ilk aşamasında metindeki tüm ad-soyad adaylarını sayaç artırmadan toplar."""
        if not text or not self.options.mask_person_name:
            return
        for m in _RE_NAME_TITLE_CAPS.finditer(text):
            self._register_person_candidate(m.group(0))
        for m in _RE_NAME_CONTEXT.finditer(text):
            self._register_person_candidate(m.group(1))
        for m in _RE_NAME_BEFORE_TCKN.finditer(text):
            if is_valid_tckn(m.group(2)):
                self._register_person_candidate(m.group(1))

    def _get_or_assign_label(
        self,
        kind: str,
        prefix: str,
        canonical: str,
        fixed_label: Optional[str] = None,
    ) -> str:
        """Aynı hassas değer için mevcut maske etiketini döndürür veya sabit/sıralı yeni etiket atar."""
        map_key = f"{kind}:{canonical}"
        existing = self.mapping.get(map_key)
        if existing is None:
            if fixed_label:
                existing = fixed_label
            else:
                idx = self.type_counters.get(kind, 0) + 1
                self.type_counters[kind] = idx
                existing = f"[{prefix}-{idx}]"
            self.mapping[map_key] = existing
        self.counts_by_type[kind] = self.counts_by_type.get(kind, 0) + 1
        self.total_replacements += 1
        return existing

    def find_spans(self, text: str) -> List[Tuple[int, int, str]]:
        """Metindeki maskelenecek aralıkları çakışmasız ve sıralı olarak döndürür."""
        if not text:
            return []
        used: List[Tuple[int, int]] = []
        found: List[Tuple[int, int, str, str, str, Optional[str]]] = []

        # 1. Kullanıcı tanımlı özel kelimeler / sayılar / kişi adları (isteğe bağlı ifade:ETİKET)
        for _term, fixed_label, pat in self._custom_patterns:
            for m in pat.finditer(text):
                s, e = m.start(), m.end()
                if _spans_overlap(s, e, used):
                    continue
                canonical = re.sub(r"\s+", " ", _tr_lower(m.group(0))).strip()
                used.append((s, e))
                found.append((s, e, "custom", "KİŞİ", canonical, fixed_label))

        # 2. E-posta
        if self.options.mask_email:
            for m in _RE_EMAIL.finditer(text):
                s, e = m.start(), m.end()
                if _spans_overlap(s, e, used):
                    continue
                used.append((s, e))
                found.append((s, e, "email", "EPOSTA", m.group(0).strip().lower(), None))

        # 3. TR IBAN (MOD-97 doğrulamalı)
        if self.options.mask_iban:
            for m in _RE_IBAN_TR.finditer(text):
                s, e = m.start(), m.end()
                raw = m.group(0)
                if _spans_overlap(s, e, used) or not is_valid_iban_tr(raw):
                    continue
                canonical = re.sub(r"\s+", "", raw).upper()
                used.append((s, e))
                found.append((s, e, "iban", "IBAN", canonical, None))

        # 4. TCKN (11 hane algoritmik doğrulamalı)
        if self.options.mask_tckn:
            for m in _RE_TCKN.finditer(text):
                s, e = m.start(), m.end()
                raw = m.group(0)
                if _spans_overlap(s, e, used) or not is_valid_tckn(raw):
                    continue
                used.append((s, e))
                found.append((s, e, "tckn", "TCKN", raw, None))

        # 5. Telefon
        if self.options.mask_phone:
            for m in _RE_PHONE_TR.finditer(text):
                s, e = m.start(), m.end()
                if _spans_overlap(s, e, used):
                    continue
                digits = re.sub(r"\D", "", m.group(0))
                canonical = digits[-10:] if len(digits) >= 10 else digits
                used.append((s, e))
                found.append((s, e, "phone", "TEL", canonical, None))

        # 6. Araç plakası (yanlış pozitif kısaltmaları hariç tutularak)
        if self.options.mask_plate:
            for m in _RE_PLATE_TR.finditer(text):
                s, e = m.start(), m.end()
                if _spans_overlap(s, e, used):
                    continue
                parts = m.group(0).split()
                if len(parts) == 3 and parts[1] in _PLATE_EXCLUDED_MID:
                    continue
                canonical = " ".join(parts).upper()
                used.append((s, e))
                found.append((s, e, "plate", "PLAKA", canonical, None))

        # 7. Otomatik Türkçe Ad Soyad ([AD-SOYAD-N])
        if self.options.mask_person_name:
            # 7a. Resmî yazım deseni: Ad SOYAD / Ad İkinciAd SOYAD (örn. Mehmet AYABAKAN)
            for m in _RE_NAME_TITLE_CAPS.finditer(text):
                s, e = m.start(), m.end()
                if _spans_overlap(s, e, used):
                    continue
                cand = m.group(0).strip()
                if not _is_plausible_person_name(cand):
                    continue
                canonical = re.sub(r"\s+", " ", _tr_lower(cand)).strip()
                if canonical not in self._known_person_names:
                    self._known_person_names[canonical] = _build_tr_ci_pattern(cand)
                used.append((s, e))
                found.append((s, e, "person_name", "AD-SOYAD", canonical, None))

            # 7b. Bağlam etiketli kişi adları (örn. DAVACI : ARİF GENÇ, Vekili: Av. Zeynep Kayatuzu)
            for m in _RE_NAME_CONTEXT.finditer(text):
                s, e = m.start(1), m.end(1)
                if _spans_overlap(s, e, used):
                    continue
                cand = m.group(1).strip()
                if not _is_plausible_person_name(cand):
                    continue
                canonical = re.sub(r"\s+", " ", _tr_lower(cand)).strip()
                if canonical not in self._known_person_names:
                    self._known_person_names[canonical] = _build_tr_ci_pattern(cand)
                used.append((s, e))
                found.append((s, e, "person_name", "AD-SOYAD", canonical, None))

            # 7b2. Geçerli TCKN hemen önündeki kişi adları (örn. ARİF GENÇ - 19648339126)
            for m in _RE_NAME_BEFORE_TCKN.finditer(text):
                if not is_valid_tckn(m.group(2)):
                    continue
                s, e = m.start(1), m.end(1)
                if _spans_overlap(s, e, used):
                    continue
                cand = m.group(1).strip()
                if not _is_plausible_person_name(cand):
                    continue
                canonical = re.sub(r"\s+", " ", _tr_lower(cand)).strip()
                if canonical not in self._known_person_names:
                    self._known_person_names[canonical] = _build_tr_ci_pattern(cand)
                used.append((s, e))
                found.append((s, e, "person_name", "AD-SOYAD", canonical, None))

            # 7c. Tespit edilen tüm ad-soyadları metin/belge boyunca tutarlı olarak yay
            for canonical, pat in self._known_person_names.items():
                for m in pat.finditer(text):
                    s, e = m.start(), m.end()
                    if _spans_overlap(s, e, used):
                        continue
                    used.append((s, e))
                    found.append((s, e, "person_name", "AD-SOYAD", canonical, None))

        found.sort(key=lambda item: (item[0], item[1]))
        return [
            (s, e, self._get_or_assign_label(kind, prefix, canonical, fixed_label=fixed_label))
            for s, e, kind, prefix, canonical, fixed_label in found
        ]

    def apply_to_text(self, text: str) -> str:
        """Düz metindeki tüm tespitleri tutarlı etiketlerle değiştirir."""
        spans = self.find_spans(text)
        if not spans:
            return text
        out: List[str] = []
        cursor = 0
        for s, e, label in spans:
            if s > cursor:
                out.append(text[cursor:s])
            out.append(label)
            cursor = e
        if cursor < len(text):
            out.append(text[cursor:])
        return "".join(out)

    def build_result(self, redacted_text: str, redacted_doc: Optional[UdfDocument] = None) -> RedactionResult:
        """Mevcut eşleme ve sayaç bilgilerinden RedactionResult nesnesi oluşturur."""
        return RedactionResult(
            redacted_text=redacted_text,
            redacted_doc=redacted_doc,
            mapping=dict(self.mapping),
            counts_by_type=dict(self.counts_by_type),
            total_replacements=self.total_replacements,
        )


def _clone_run(run: UdfTextRun, new_text: str) -> UdfTextRun:
    """UdfTextRun biçim özelliklerini koruyarak yeni metinli bir kopyasını oluşturur."""
    return UdfTextRun(
        text=new_text,
        bold=run.bold,
        italic=run.italic,
        underline=run.underline,
        size=run.size,
        family=run.family,
        image_id=run.image_id,
        fg_hex=getattr(run, "fg_hex", ""),
        bg_hex=getattr(run, "bg_hex", ""),
    )


def _redact_paragraph_runs(para: UdfParagraph, ctx: _RedactionContext) -> UdfParagraph:
    """Paragraf run biçimlerini ve gömülü görselleri koruyarak run-sınırı aşan ifadeleri de maskeler."""
    full_text = "".join(r.text for r in para.runs)
    spans = ctx.find_spans(full_text)
    if not spans:
        new_runs = [_clone_run(r, r.text) for r in para.runs]
    else:
        new_runs = []
        offset = 0
        span_idx = 0
        n_spans = len(spans)
        for r in para.runs:
            if r.image_id and not r.text:
                new_runs.append(_clone_run(r, ""))
                continue
            r_start = offset
            r_end = offset + len(r.text)
            offset = r_end
            if not r.text:
                new_runs.append(_clone_run(r, ""))
                continue

            pieces: List[str] = []
            cur = r_start
            while span_idx < n_spans and spans[span_idx][1] <= r_start:
                span_idx += 1
            j = span_idx
            while j < n_spans and spans[j][0] < r_end:
                sp_s, sp_e, label = spans[j]
                if sp_s > cur:
                    pieces.append(full_text[cur:sp_s])
                # Etiketi yalnızca eşleşmenin başladığı run'a yerleştir (bölünmüş run'larda tekrar üretme)
                if r_start <= sp_s < r_end:
                    pieces.append(label)
                cur = max(cur, min(sp_e, r_end))
                j += 1
            if cur < r_end:
                pieces.append(full_text[cur:r_end])
            new_runs.append(_clone_run(r, "".join(pieces)))

    return UdfParagraph(
        runs=new_runs,
        alignment=para.alignment,
        section=para.section,
        first_line_indent_pt=getattr(para, "first_line_indent_pt", 0.0),
        left_indent_pt=getattr(para, "left_indent_pt", 0.0),
        right_indent_pt=getattr(para, "right_indent_pt", 0.0),
        line_spacing=getattr(para, "line_spacing", 0.0),
        space_above_pt=getattr(para, "space_above_pt", 0.0),
        space_below_pt=getattr(para, "space_below_pt", 0.0),
    )


def redact_text(text: str, options: Optional[RedactionOptions] = None) -> RedactionResult:
    """Düz metin üzerinde KVKK maskeleme uygular ve eşleme/istatistik raporunu döndürür."""
    opts = options or RedactionOptions()
    ctx = _RedactionContext(opts)
    masked = ctx.apply_to_text(str(text or ""))
    return ctx.build_result(masked)


def redact_udf_document(doc: UdfDocument, options: Optional[RedactionOptions] = None) -> RedactionResult:
    """Orijinal UdfDocument nesnesine dokunmadan iki geçişli (ileri+geri ad-soyad yayılımlı) maskelenmiş kopya üretir."""
    opts = options or RedactionOptions()
    ctx = _RedactionContext(opts)

    # 1. Geçiş: tüm belgeden ad-soyad adaylarını topla (altta yakalanan isimler üst satırlara da yansısın)
    if opts.mask_person_name:
        if doc.elements:
            for elem in doc.elements:
                if isinstance(elem, UdfParagraph):
                    ctx.prescan_person_names(elem.plain_text)
                elif isinstance(elem, UdfTable):
                    for row in elem.rows:
                        for cell_paras in row:
                            for cp in cell_paras:
                                ctx.prescan_person_names(cp.plain_text)
        elif doc.paragraphs:
            for p in doc.paragraphs:
                ctx.prescan_person_names(p.plain_text)
        else:
            ctx.prescan_person_names(doc.raw_text or "")
        for val in (doc.properties or {}).values():
            ctx.prescan_person_names(str(val))

    new_elements = []
    new_paragraphs: List[UdfParagraph] = []
    raw_lines: List[str] = []

    if doc.elements:
        for elem in doc.elements:
            if isinstance(elem, UdfParagraph):
                p_copy = _redact_paragraph_runs(elem, ctx)
                new_elements.append(p_copy)
                new_paragraphs.append(p_copy)
                raw_lines.append(p_copy.plain_text)
            elif isinstance(elem, UdfTable):
                new_rows = []
                for row in elem.rows:
                    new_cells = []
                    row_txts = []
                    for cell_paras in row:
                        c_copies = [_redact_paragraph_runs(cp, ctx) for cp in cell_paras]
                        new_cells.append(c_copies)
                        row_txts.append(" ".join(cp.plain_text for cp in c_copies if cp.plain_text))
                    new_rows.append(new_cells)
                    raw_lines.append("\t".join(row_txts))
                new_elements.append(
                    UdfTable(
                        rows=new_rows,
                        border_style=getattr(elem, "border_style", "borderCell"),
                        column_spans=list(getattr(elem, "column_spans", ()) or ()),
                    )
                )
        redacted_raw = "\n".join(raw_lines)
    elif doc.paragraphs:
        for p in doc.paragraphs:
            p_copy = _redact_paragraph_runs(p, ctx)
            new_paragraphs.append(p_copy)
            raw_lines.append(p_copy.plain_text)
        redacted_raw = "\n".join(raw_lines)
    else:
        redacted_raw = ctx.apply_to_text(doc.raw_text or "")

    new_props = {k: ctx.apply_to_text(str(v)) for k, v in (doc.properties or {}).items()}
    cloned = UdfDocument(
        raw_text=redacted_raw,
        paragraphs=new_paragraphs,
        word_count=len(redacted_raw.split()),
        paragraph_count=doc.paragraph_count,
        table_count=doc.table_count,
        is_signed=doc.is_signed,
        format_id=doc.format_id,
        error=doc.error,
        elements=new_elements,
        properties=new_props,
        archive_files=list(doc.archive_files or ()),
        signature_report=doc.signature_report,
        images=list(doc.images or ()),
        image_count=doc.image_count,
        page_format=doc.page_format,
        styles=dict(doc.styles or {}),
    )
    return ctx.build_result(redacted_raw, redacted_doc=cloned)


def format_redaction_report(result: Optional[RedactionResult]) -> str:
    """Maskeleme sonucunu kullanıcıya gösterilecek kısa Türkçe özete dönüştürür."""
    if result is None or result.total_replacements == 0:
        return "Seçilen ölçütlere göre maskelenecek hassas veri bulunamadı."
    parts = [
        f"{title}: {result.counts_by_type[key]}"
        for key, title in _TYPE_TITLES
        if result.counts_by_type.get(key, 0) > 0
    ]
    return f"{result.total_replacements} eşleşme ({result.total_unique} benzersiz) maskelendi — " + ", ".join(parts)
