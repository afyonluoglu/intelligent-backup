"""Ek kütüphanesiz UDF (.udf) sign.sgn (PKCS#7 / CMS) elektronik imza ve zaman damgası denetçisi."""

import base64
import ctypes
from ctypes import wintypes
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import io
import os
import re
import sys
from typing import List, Optional, Tuple
import zipfile

_OID_SIGNED_DATA = "1.2.840.113549.1.7.2"
_OID_MESSAGE_DIGEST = "1.2.840.113549.1.9.4"
_OID_SIGNING_TIME = "1.2.840.113549.1.9.5"
_OID_TIMESTAMP_TOKEN = "1.2.840.113549.1.9.16.2.14"
_OID_TST_INFO = "1.2.840.113549.1.9.16.1.4"

_DIGEST_OIDS = {
    "1.3.14.3.2.26": ("SHA-1", "sha1"),
    "2.16.840.1.101.3.4.2.1": ("SHA-256", "sha256"),
    "2.16.840.1.101.3.4.2.2": ("SHA-384", "sha384"),
    "2.16.840.1.101.3.4.2.3": ("SHA-512", "sha512"),
}

_RDN_OIDS = {
    "2.5.4.3": "CN",
    "2.5.4.5": "SERIALNUMBER",
    "2.5.4.10": "O",
    "2.5.4.11": "OU",
    "2.5.4.12": "TITLE",
    "1.2.840.113549.1.9.1": "EMAIL",
}

_TR_TZ = timezone(timedelta(hours=3))
_PEM_RE = re.compile(rb"-----BEGIN [^-]+-----(.*?)-----END [^-]+-----", re.DOTALL)
_X509_ASN_ENCODING = 0x00000001
_PKCS_7_ASN_ENCODING = 0x00010000
_CRYPT32 = None


@dataclass
class UdfSignerInfo:
    """Tek bir e-imza sahibine ait sertifika, zaman damgası ve doğrulama bilgilerini taşır."""

    signer_name: str = ""
    organization: str = ""
    org_unit: str = ""
    title: str = ""
    serial_identifier: str = ""
    email: str = ""
    issuer_name: str = ""
    cert_serial_hex: str = ""
    valid_from: str = ""
    valid_to: str = ""
    digest_algorithm: str = ""
    signing_time: str = ""
    has_timestamp: bool = False
    timestamp_time: str = ""
    timestamp_authority: str = ""
    digest_matches: Optional[bool] = None
    crypto_verified: Optional[bool] = None


@dataclass
class UdfSignatureReport:
    """UDF belgesindeki sign.sgn dosyasının bütünsel imza ve doğrulama raporunu taşır."""

    has_signature: bool = False
    sign_size_bytes: int = 0
    content_sha256: str = ""
    signers: list = field(default_factory=list)
    integrity_status: str = "unsigned"
    status_summary: str = "İmzasız Belge"
    error: str = ""


class _Asn1Node:
    """Saf Python BER/DER ayrıştırıcısının ürettiği tek bir ASN.1 TLV düğümü."""

    __slots__ = ("tag", "constructed", "content", "raw")

    def __init__(self, tag: int, constructed: bool, content: bytes, raw: bytes):
        """ASN.1 düğümünü etiket, içerik ve ham bayt aralığıyla başlatır."""
        self.tag = tag
        self.constructed = constructed
        self.content = content
        self.raw = raw


def _read_tlv(data: bytes, offset: int) -> Tuple[_Asn1Node, int]:
    """Verilen ofsetten tek bir ASN.1 BER/DER TLV düğümü okur ve (düğüm, yeni_ofset) döndürür."""
    n = len(data)
    if offset >= n:
        raise ValueError("ASN.1 verisi beklenmedik şekilde sonlandı.")
    start = offset
    tag = data[offset]
    offset += 1
    if (tag & 0x1F) == 0x1F:
        while offset < n and (data[offset] & 0x80):
            offset += 1
        if offset >= n:
            raise ValueError("ASN.1 uzun etiket sonlandırılmadı.")
        offset += 1
    if offset >= n:
        raise ValueError("ASN.1 uzunluk baytı eksik.")

    constructed = bool(tag & 0x20)
    length_byte = data[offset]
    offset += 1

    if length_byte == 0x80:
        if not constructed:
            raise ValueError("İlkel ASN.1 düğümünde belirsiz uzunluk kullanılamaz.")
        c_start = offset
        cur = offset
        while cur + 1 < n:
            if data[cur] == 0x00 and data[cur + 1] == 0x00:
                node = _Asn1Node(tag, True, data[c_start:cur], data[start : cur + 2])
                return node, cur + 2
            _child, cur = _read_tlv(data, cur)
        raise ValueError("Belirsiz uzunluklu ASN.1 düğümünde EOC sonlandırıcısı bulunamadı.")

    if length_byte & 0x80:
        num_len_bytes = length_byte & 0x7F
        if offset + num_len_bytes > n:
            raise ValueError("ASN.1 uzunluk alanı taşması.")
        length = int.from_bytes(data[offset : offset + num_len_bytes], "big")
        offset += num_len_bytes
    else:
        length = length_byte

    end = offset + length
    if end > n:
        raise ValueError("ASN.1 içerik uzunluğu veri boyutunu aşıyor.")
    return _Asn1Node(tag, constructed, data[offset:end], data[start:end]), end


def _parse_children(node: _Asn1Node) -> List[_Asn1Node]:
    """Yapısal (constructed) ASN.1 düğümünün tüm alt düğümlerini liste olarak döndürür."""
    out = []
    pos = 0
    buf = node.content
    while pos < len(buf):
        child, pos = _read_tlv(buf, pos)
        out.append(child)
    return out


def _collect_octet_string(node: _Asn1Node) -> bytes:
    """İlkel veya parçalı (constructed BER) OCTET STRING baytlarını tek blokta birleştirir."""
    if not node.constructed:
        return node.content
    parts = []
    for child in _parse_children(node):
        if child.tag in (0x04, 0x24):
            parts.append(_collect_octet_string(child))
        else:
            parts.append(child.content)
    return b"".join(parts)


def decode_asn1_oid(content: bytes) -> str:
    """ASN.1 OBJECT IDENTIFIER içerik baytlarını noktalı OID metnine (ör. '1.2.840...') dönüştürür."""
    if not content:
        return ""
    first = content[0]
    parts = [first // 40, first % 40] if first < 80 else [2, first - 80]
    val = 0
    for b in content[1:]:
        val = (val << 7) | (b & 0x7F)
        if not (b & 0x80):
            parts.append(val)
            val = 0
    return ".".join(str(p) for p in parts)


def decode_asn1_string(node: _Asn1Node) -> str:
    """ASN.1 metin düğümünü (UTF8, Printable, IA5, BMP, Teletex) okunabilir Unicode metne çözer."""
    raw = node.content
    if node.tag == 0x0C:
        return raw.decode("utf-8", errors="replace").strip()
    if node.tag == 0x1E:
        return raw.decode("utf-16-be", errors="replace").strip()
    if node.tag == 0x14:
        return raw.decode("cp1254", errors="replace").strip()
    return raw.decode("utf-8", errors="replace").strip()


def decode_asn1_time(node: _Asn1Node) -> str:
    """ASN.1 UTCTime veya GeneralizedTime düğümünü Türkiye saatine (TSİ) çevirip biçimler."""
    raw = node.content.decode("ascii", errors="ignore").strip()
    if not raw:
        return ""
    try:
        if node.tag == 0x17:
            body = raw[:-1] if raw.endswith("Z") else raw
            yy = int(body[0:2])
            year = 2000 + yy if yy < 50 else 1900 + yy
            sec = int(body[10:12]) if len(body) >= 12 else 0
            dt = datetime(year, int(body[2:4]), int(body[4:6]), int(body[6:8]), int(body[8:10]), sec, tzinfo=timezone.utc)
        elif node.tag == 0x18:
            body = raw.split(".", 1)[0].rstrip("Z")
            sec = int(body[12:14]) if len(body) >= 14 else 0
            dt = datetime(
                int(body[0:4]), int(body[4:6]), int(body[6:8]), int(body[8:10]), int(body[10:12]), sec, tzinfo=timezone.utc
            )
        else:
            return raw
        return dt.astimezone(_TR_TZ).strftime("%d.%m.%Y %H:%M:%S (TSİ)")
    except (ValueError, IndexError):
        return raw


def _parse_dn(name_node: _Asn1Node) -> dict:
    """X.509 Name (Distinguished Name) düğümünü RDN sözlüğüne (CN, O, OU, TITLE vb.) dönüştürür."""
    attrs = {}
    for rdn in _parse_children(name_node):
        if rdn.tag != 0x31:
            continue
        for atv in _parse_children(rdn):
            if atv.tag != 0x30:
                continue
            kv = _parse_children(atv)
            if len(kv) < 2 or kv[0].tag != 0x06:
                continue
            oid = decode_asn1_oid(kv[0].content)
            key = _RDN_OIDS.get(oid)
            if key and key not in attrs:
                attrs[key] = decode_asn1_string(kv[1])
    return attrs


def _parse_x509_cert(cert_node: _Asn1Node) -> dict:
    """X.509 Certificate düğümünden seri numarası, subject, issuer ve geçerlilik tarihlerini çıkarır."""
    info = {
        "serial_int": None,
        "serial_hex": "",
        "subject": {},
        "issuer": {},
        "valid_from": "",
        "valid_to": "",
    }
    try:
        top = _parse_children(cert_node)
        if not top or top[0].tag != 0x30:
            return info
        tbs = _parse_children(top[0])
        idx = 0
        if idx < len(tbs) and tbs[idx].tag == 0xA0:
            idx += 1
        if idx < len(tbs) and tbs[idx].tag == 0x02:
            raw_ser = tbs[idx].content
            info["serial_int"] = int.from_bytes(raw_ser, "big", signed=False)
            info["serial_hex"] = raw_ser.hex().upper()
            idx += 1
        idx += 1
        if idx < len(tbs) and tbs[idx].tag == 0x30:
            info["issuer"] = _parse_dn(tbs[idx])
            idx += 1
        if idx < len(tbs) and tbs[idx].tag == 0x30:
            val_items = _parse_children(tbs[idx])
            if len(val_items) >= 2:
                info["valid_from"] = decode_asn1_time(val_items[0])
                info["valid_to"] = decode_asn1_time(val_items[1])
            idx += 1
        if idx < len(tbs) and tbs[idx].tag == 0x30:
            info["subject"] = _parse_dn(tbs[idx])
    except ValueError:
        pass
    return info


def _normalize_sign_der(sign_bytes: bytes) -> bytes:
    """Ham DER/BER veya PEM/Base64 kaplı sign.sgn baytlarını saf ikili ASN.1 verisine dönüştürür."""
    stripped = sign_bytes.strip()
    if stripped.startswith(b"-----BEGIN"):
        m = _PEM_RE.search(stripped)
        if m:
            try:
                return base64.b64decode(m.group(1), validate=False)
            except Exception:
                return sign_bytes
    if stripped and stripped[0] != 0x30:
        try:
            decoded = base64.b64decode(stripped, validate=False)
            if decoded and decoded[0] == 0x30:
                return decoded
        except Exception:
            pass
    return sign_bytes


def _parse_signed_data_node(content_info_node: _Asn1Node):
    """CMS ContentInfo düğümünden (certs, signer_infos, encap_content_oid, encap_bytes) döndürür."""
    top = _parse_children(content_info_node)
    if len(top) < 2 or top[0].tag != 0x06 or decode_asn1_oid(top[0].content) != _OID_SIGNED_DATA:
        return None
    sd_wrap = _parse_children(top[1])
    if not sd_wrap or sd_wrap[0].tag != 0x30:
        return None
    sd = _parse_children(sd_wrap[0])
    idx = 2
    encap_oid = ""
    encap_bytes = b""
    if idx < len(sd) and sd[idx].tag == 0x30:
        eci = _parse_children(sd[idx])
        if eci and eci[0].tag == 0x06:
            encap_oid = decode_asn1_oid(eci[0].content)
        if len(eci) >= 2 and eci[1].tag == 0xA0:
            inner_eci = _parse_children(eci[1])
            if inner_eci:
                encap_bytes = _collect_octet_string(inner_eci[0])
        idx += 1

    certs = []
    if idx < len(sd) and sd[idx].tag == 0xA0:
        for cn in _parse_children(sd[idx]):
            if cn.tag == 0x30:
                certs.append(_parse_x509_cert(cn))
        idx += 1

    if idx < len(sd) and sd[idx].tag == 0xA1:
        idx += 1

    signer_nodes = []
    if idx < len(sd) and sd[idx].tag == 0x31:
        signer_nodes = [sn for sn in _parse_children(sd[idx]) if sn.tag == 0x30]
    return certs, signer_nodes, encap_oid, encap_bytes


def _parse_timestamp_token(ts_attr_val: _Asn1Node) -> Tuple[str, str]:
    """RFC 3161 timeStampToken içinden (genTime_TSİ, TSA_otorite_adı) bilgilerini çıkarır."""
    parsed = _parse_signed_data_node(ts_attr_val)
    if not parsed:
        return "", ""
    tsa_certs, _s, encap_oid, encap_bytes = parsed
    ts_time = ""
    if encap_oid == _OID_TST_INFO and encap_bytes:
        try:
            tst_node, _ = _read_tlv(encap_bytes, 0)
            tst_items = _parse_children(tst_node)
            for item in tst_items:
                if item.tag in (0x17, 0x18):
                    ts_time = decode_asn1_time(item)
                    break
        except ValueError:
            pass
    tsa_name = ""
    for cert in tsa_certs:
        subj = cert.get("subject", {})
        cand = subj.get("CN") or subj.get("O") or ""
        if cand:
            tsa_name = cand
            break
    return ts_time, tsa_name


def _get_crypt32():
    """64-bit uyumlu argtypes/restype tanımlı Windows crypt32.dll örneğini döndürür; yoksa None verir."""
    global _CRYPT32
    if sys.platform != "win32":
        return None
    if _CRYPT32 is not None:
        return _CRYPT32
    try:
        lib = ctypes.WinDLL("crypt32", use_last_error=True)

        class _CryptVerifyMessagePara(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("dwMsgAndCertEncodingType", wintypes.DWORD),
                ("hCryptProv", ctypes.c_void_p),
                ("pfnGetSignerCertificate", ctypes.c_void_p),
                ("pvGetArg", ctypes.c_void_p),
            ]

        lib._verify_para_cls = _CryptVerifyMessagePara
        lib.CryptVerifyDetachedMessageSignature.argtypes = [
            ctypes.POINTER(_CryptVerifyMessagePara),
            wintypes.DWORD,
            ctypes.c_char_p,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.POINTER(wintypes.DWORD),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        lib.CryptVerifyDetachedMessageSignature.restype = wintypes.BOOL
        lib.CertFreeCertificateContext.argtypes = [ctypes.c_void_p]
        lib.CertFreeCertificateContext.restype = wintypes.BOOL
        _CRYPT32 = lib
        return lib
    except Exception:
        return None


def _verify_detached_with_crypt32(sign_der: bytes, content_bytes: bytes, signer_index: int) -> Optional[bool]:
    """Windows crypt32.dll ile ayrık PKCS#7/CMS imzasını kriptografik olarak doğrular."""
    lib = _get_crypt32()
    if lib is None or not sign_der or content_bytes is None:
        return None
    try:
        para = lib._verify_para_cls()
        para.cbSize = ctypes.sizeof(para)
        para.dwMsgAndCertEncodingType = _X509_ASN_ENCODING | _PKCS_7_ASN_ENCODING
        content_buf = ctypes.create_string_buffer(content_bytes, len(content_bytes))
        ptr_arr = (ctypes.c_char_p * 1)(ctypes.cast(content_buf, ctypes.c_char_p))
        size_arr = (wintypes.DWORD * 1)(len(content_bytes))
        cert_ctx = ctypes.c_void_p(0)
        ok = lib.CryptVerifyDetachedMessageSignature(
            ctypes.byref(para),
            wintypes.DWORD(signer_index),
            sign_der,
            wintypes.DWORD(len(sign_der)),
            wintypes.DWORD(1),
            ptr_arr,
            size_arr,
            ctypes.byref(cert_ctx),
        )
        if cert_ctx.value:
            lib.CertFreeCertificateContext(cert_ctx)
        return bool(ok)
    except Exception:
        return None


def _match_signer_cert(sid_node: _Asn1Node, certs: List[dict]) -> Optional[dict]:
    """SignerIdentifier (IssuerAndSerialNumber) düğümüne en uygun X.509 sertifikasını eşler."""
    if not certs:
        return None
    if sid_node.tag == 0x30:
        parts = _parse_children(sid_node)
        if len(parts) >= 2 and parts[1].tag == 0x02:
            target_serial = int.from_bytes(parts[1].content, "big", signed=False)
            for cert in certs:
                if cert.get("serial_int") == target_serial:
                    return cert
    return certs[0]


def inspect_udf_signature_bytes(
    sign_bytes: Optional[bytes], content_xml_bytes: Optional[bytes]
) -> UdfSignatureReport:
    """Ham sign.sgn ve content.xml baytlarından UdfSignatureReport üretir."""
    content_sha256 = hashlib.sha256(content_xml_bytes).hexdigest() if content_xml_bytes is not None else ""
    if not sign_bytes:
        return UdfSignatureReport(
            has_signature=False,
            sign_size_bytes=0,
            content_sha256=content_sha256,
            integrity_status="unsigned",
            status_summary="İmzasız Belge",
        )

    sign_der = _normalize_sign_der(sign_bytes)
    report = UdfSignatureReport(
        has_signature=True,
        sign_size_bytes=len(sign_bytes),
        content_sha256=content_sha256,
    )
    try:
        root, _end = _read_tlv(sign_der, 0)
        parsed = _parse_signed_data_node(root)
        if parsed is None:
            report.integrity_status = "unparseable"
            report.status_summary = "İmza Yapısı Okunamadı"
            report.error = "sign.sgn geçerli bir PKCS#7 SignedData yapısı değil."
            return report
        certs, signer_nodes, _encap_oid, _encap_bytes = parsed
    except Exception as exc:
        report.integrity_status = "unparseable"
        report.status_summary = "İmza Yapısı Okunamadı"
        report.error = f"İmza ayrıştırma hatası: {exc}"
        return report

    for s_idx, sn in enumerate(signer_nodes):
        s_items = _parse_children(sn)
        if len(s_items) < 4:
            continue
        info = UdfSignerInfo()
        cert = _match_signer_cert(s_items[1], certs)
        if cert:
            subj = cert.get("subject", {})
            iss = cert.get("issuer", {})
            info.signer_name = subj.get("CN", "")
            info.organization = subj.get("O", "")
            info.org_unit = subj.get("OU", "")
            info.title = subj.get("TITLE", "")
            info.serial_identifier = subj.get("SERIALNUMBER", "")
            info.email = subj.get("EMAIL", "")
            info.issuer_name = iss.get("CN") or iss.get("O", "")
            info.cert_serial_hex = cert.get("serial_hex", "")
            info.valid_from = cert.get("valid_from", "")
            info.valid_to = cert.get("valid_to", "")

        hashlib_name = ""
        if s_items[2].tag == 0x30:
            da_parts = _parse_children(s_items[2])
            if da_parts and da_parts[0].tag == 0x06:
                d_oid = decode_asn1_oid(da_parts[0].content)
                label, hashlib_name = _DIGEST_OIDS.get(d_oid, (d_oid, ""))
                info.digest_algorithm = label

        for attr_container in s_items[3:]:
            if attr_container.tag == 0xA0:
                for attr in _parse_children(attr_container):
                    kv = _parse_children(attr)
                    if len(kv) < 2 or kv[0].tag != 0x06 or kv[1].tag != 0x31:
                        continue
                    a_oid = decode_asn1_oid(kv[0].content)
                    vals = _parse_children(kv[1])
                    if not vals:
                        continue
                    if a_oid == _OID_MESSAGE_DIGEST and content_xml_bytes is not None and hashlib_name:
                        expected = _collect_octet_string(vals[0])
                        actual = hashlib.new(hashlib_name, content_xml_bytes).digest()
                        info.digest_matches = (expected == actual)
                    elif a_oid == _OID_SIGNING_TIME:
                        info.signing_time = decode_asn1_time(vals[0])
            elif attr_container.tag == 0xA1:
                for attr in _parse_children(attr_container):
                    kv = _parse_children(attr)
                    if len(kv) < 2 or kv[0].tag != 0x06 or kv[1].tag != 0x31:
                        continue
                    if decode_asn1_oid(kv[0].content) == _OID_TIMESTAMP_TOKEN:
                        info.has_timestamp = True
                        vals = _parse_children(kv[1])
                        if vals:
                            ts_time, tsa_name = _parse_timestamp_token(vals[0])
                            info.timestamp_time = ts_time
                            info.timestamp_authority = tsa_name

        if content_xml_bytes is not None:
            info.crypto_verified = _verify_detached_with_crypt32(sign_der, content_xml_bytes, s_idx)
        report.signers.append(info)

    if not report.signers:
        report.integrity_status = "unparseable"
        report.status_summary = "İmza Yapısı Okunamadı"
        return report

    if any(s.digest_matches is False for s in report.signers):
        report.integrity_status = "tampered"
        report.status_summary = "İçerik İmza Sonrası Değiştirilmiş!"
    elif all(s.crypto_verified is True for s in report.signers):
        report.integrity_status = "verified"
        report.status_summary = "İmza ve İçerik Doğrulandı"
    elif any(s.digest_matches is True for s in report.signers) and all(s.crypto_verified is not False for s in report.signers):
        report.integrity_status = "digest_ok"
        report.status_summary = "İçerik Özeti Uyumlu"
    elif any(s.digest_matches is True for s in report.signers):
        report.integrity_status = "crypto_mismatch"
        report.status_summary = "Özet Uyumlu, Kriptografik İmza Doğrulanamadı"
    else:
        report.integrity_status = "unparseable"
        report.status_summary = "İmza İçeriği Tam Doğrulanamadı"
    return report


def inspect_udf_signature_file(source) -> UdfSignatureReport:
    """ZIP tabanlı .udf dosya yolu veya bayt içeriğinden sign.sgn ve content.xml okuyup imza raporu döndürür."""
    target = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        with zipfile.ZipFile(target, "r") as zf:
            content_bytes = None
            sign_bytes = None
            for zi in zf.infolist():
                base = str(zi.filename or "").replace("\\", "/").lower().rsplit("/", 1)[-1]
                if base == "content.xml" and int(zi.file_size or 0) <= 32 * 1024 * 1024:
                    with zf.open(zi, "r") as fh:
                        content_bytes = fh.read()
                elif base == "sign.sgn" and int(zi.file_size or 0) <= 4 * 1024 * 1024:
                    with zf.open(zi, "r") as fh:
                        sign_bytes = fh.read()
            return inspect_udf_signature_bytes(sign_bytes, content_bytes)
    except Exception as exc:
        return UdfSignatureReport(
            has_signature=False,
            integrity_status="unparseable",
            status_summary="Belge Açılamadı",
            error=str(exc),
        )


def format_signature_report_text(report: UdfSignatureReport, file_path: str = "") -> str:
    """UdfSignatureReport nesnesini panoya kopyalamaya uygun düzenli Türkçe rapor metnine dönüştürür."""
    lines = ["=== UDF Elektronik İmza ve Zaman Damgası Raporu ==="]
    if file_path:
        lines.append(f"Dosya: {file_path}")
    lines.append(f"Durum: {report.status_summary}")
    if report.content_sha256:
        lines.append(f"content.xml SHA-256: {report.content_sha256}")
    if report.has_signature:
        lines.append(f"sign.sgn Boyutu: {report.sign_size_bytes:,} bayt")
        lines.append(f"İmzacı Sayısı: {len(report.signers)}")
    if report.error:
        lines.append(f"Hata: {report.error}")
    for i, s in enumerate(report.signers, start=1):
        lines.append(f"\n--- İmzacı #{i} ---")
        lines.append(f"Ad Soyad (CN): {s.signer_name or '-'}")
        if s.organization or s.org_unit or s.title:
            lines.append(f"Kurum / Unvan: {' / '.join(x for x in (s.organization, s.org_unit, s.title) if x)}")
        if s.serial_identifier:
            lines.append(f"Sicil / Kimlik No: {s.serial_identifier}")
        lines.append(f"Sertifika Sağlayıcı: {s.issuer_name or '-'}")
        if s.valid_from or s.valid_to:
            lines.append(f"Geçerlilik: {s.valid_from or '?'}  →  {s.valid_to or '?'}")
        lines.append(f"Özet Algoritması: {s.digest_algorithm or '-'}")
        lines.append(f"İmza Zamanı: {s.signing_time or '-'}")
        ts_txt = (
            f"{s.timestamp_time or 'Var'}" + (f" ({s.timestamp_authority})" if s.timestamp_authority else "")
            if s.has_timestamp
            else "Bulunamadı"
        )
        lines.append(f"Zaman Damgası (TSA): {ts_txt}")
        d_txt = "Uyumlu" if s.digest_matches is True else ("UYUMSUZ (Değiştirilmiş!)" if s.digest_matches is False else "Kontrol Edilemedi")
        lines.append(f"İçerik Özeti Kontrolü: {d_txt}")
        c_txt = "Doğrulandı" if s.crypto_verified is True else ("Doğrulanamadı" if s.crypto_verified is False else "Atlandı")
        lines.append(f"Kriptografik Doğrulama (Windows): {c_txt}")
    return "\n".join(lines)
