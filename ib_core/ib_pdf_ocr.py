"""Taralı / metin katmansız PDF algılama ve saf ctypes (combase.dll) Windows 10/11 yerleşik Türkçe OCR motoru."""

import ctypes
from ctypes import POINTER, WINFUNCTYPE, byref, c_float, c_int32, c_ubyte, c_uint16, c_uint32, c_void_p, c_wchar_p
from dataclasses import dataclass
import os
import re
import threading
import time
from typing import List, Optional, Tuple
import uuid
from PIL import Image

from ib_core.ib_pdf_engine import DEFAULT_PDF_BASE_DPI

_RO_INIT_MULTITHREADED = 1
_BITMAP_PIXEL_FORMAT_BGRA8 = 87
_OCR_TIMEOUT_SEC = 30.0
_MIN_TEXT_CHARS_FOR_NON_SCANNED = 20


@dataclass(frozen=True)
class PdfScanCheckResult:
    """Bir PDF belgesinin ilk sayfalarında metin katmanı ve görsel yoğunluğu tarama sonucunu taşır."""

    is_scanned: bool
    sampled_pages: int
    text_pages: int
    total_chars: int
    image_pages: int


@dataclass(frozen=True)
class PdfOcrResult:
    """Windows yerleşik WinRT OCR işleminin tanınan metin ve durum sonucunu taşır."""

    ok: bool
    text: str = ""
    lines: Tuple[str, ...] = ()
    language_tag: str = ""
    page_index: int = -1
    char_count: int = 0
    error: str = ""


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", c_uint32),
        ("Data2", c_uint16),
        ("Data3", c_uint16),
        ("Data4", c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, guid_str: str) -> "_GUID":
        """Metin biçimindeki GUID değerini little-endian _GUID yapısına dönüştürür."""
        return cls.from_buffer_copy(uuid.UUID(guid_str).bytes_le)


class _WinRtRect(ctypes.Structure):
    _fields_ = [("X", c_float), ("Y", c_float), ("Width", c_float), ("Height", c_float)]


_IID_IBUFFER_FACTORY = "71AF914D-C10F-484B-BC50-14BC623B3A27"
_IID_IBUFFER_BYTE_ACCESS = "905A0FEF-BC53-11DF-8C49-001E4FC686DA"
_IID_ISOFTWARE_BITMAP_STATICS = "DF0385DB-672F-4A9D-806E-C2442F343E86"
_IID_ICLOSABLE = "30D5A829-7FA4-4026-83BB-D75BAE4EA99E"
_IID_ILANGUAGE_FACTORY = "9B0252AC-0C27-44F8-B792-9793FB66C63E"
_IID_IOCR_ENGINE_STATICS = "5BFFA85A-3384-3540-9940-699120D428A8"
_IID_IASYNC_INFO = "00000036-0000-0000-C000-000000000046"


def _analyze_page_text_quality(raw_txt: str) -> Tuple[int, int, int, int]:
    """Metindeki boşluk dışı, bozuk/PUA/kontrol, okunabilir alfanümerik ve geçerli kelime sayılarını döndürür."""
    non_ws = 0
    garbage = 0
    readable = 0
    for ch in str(raw_txt or ""):
        if ch.isspace():
            continue
        non_ws += 1
        cp = ord(ch)
        if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF) or cp < 32:
            garbage += 1
        elif ch.isalnum():
            readable += 1

    readable_words = 0
    for tok in str(raw_txt or "").split():
        alpha_cnt = sum(
            1 for ch in tok
            if ch.isalpha() and ord(ch) != 0xFFFD and not (0xE000 <= ord(ch) <= 0xF8FF)
        )
        if alpha_cnt >= 2:
            readable_words += 1
    return non_ws, garbage, readable, readable_words


def merge_ocr_line_boxes(boxes: List[Tuple[float, float, float, float, str]]) -> List[str]:
    """OCR kelime/satır kutularını (x0, y0, x1, y1, text) görsel Y satırı ve soldan sağa X sırasıyla birleştirir."""
    valid = [
        (float(x0), float(y0), float(x1), float(y1), str(txt or "").strip())
        for x0, y0, x1, y1, txt in (boxes or [])
        if str(txt or "").strip()
    ]
    if not valid:
        return []

    valid.sort(key=lambda b: ((b[1] + b[3]) * 0.5, b[0]))
    rows: List[List[Tuple[float, float, float, float, str]]] = []
    for box in valid:
        x0, y0, x1, y1, _t = box
        b_h = max(1.0, y1 - y0)
        b_mid = (y0 + y1) * 0.5
        placed = False
        for row in rows:
            r_y0 = min(item[1] for item in row)
            r_y1 = max(item[3] for item in row)
            r_h = max(1.0, r_y1 - r_y0)
            r_mid = sum((item[1] + item[3]) * 0.5 for item in row) / len(row)
            overlap = min(r_y1, y1) - max(r_y0, y0)
            if abs(b_mid - r_mid) <= max(r_h, b_h) * 0.65 or overlap >= min(r_h, b_h) * 0.30:
                row.append(box)
                placed = True
                break
        if not placed:
            rows.append([box])

    rows.sort(key=lambda r: min((item[1] + item[3]) * 0.5 for item in r))
    merged_lines: List[str] = []
    for row in rows:
        row.sort(key=lambda item: item[0])
        r_h = max(12.0, max(item[3] - item[1] for item in row))
        parts = [row[0][4]]
        prev_x1 = row[0][2]
        for cur_x0, _cy0, cur_x1, _cy1, cur_txt in row[1:]:
            gap = cur_x0 - prev_x1
            parts.append("  " if gap > r_h * 1.6 else " ")
            parts.append(cur_txt)
            prev_x1 = max(prev_x1, cur_x1)
        line_str = "".join(parts).strip()
        if line_str:
            merged_lines.append(line_str)
    return merged_lines


def detect_scanned_pdf(engine, sample_pages: int = 5) -> PdfScanCheckResult:
    """Belgenin ilk sample_pages sayfasına bakarak metin katmansız veya bozuk (taralı/Bullzip) PDF tespiti yapar."""
    if engine is None:
        return PdfScanCheckResult(False, 0, 0, 0, 0)
    limit_req = max(1, int(sample_pages or 5))
    text_pages = 0
    total_non_ws = 0
    total_garbage = 0
    total_readable = 0
    total_readable_words = 0
    image_pages = 0
    drawing_pages = 0
    sampled = 0

    with engine._lock:
        doc = getattr(engine, "_doc", None)
        if doc is None or getattr(engine, "_closed", False):
            return PdfScanCheckResult(False, 0, 0, 0, 0)
        if doc.needs_pass and not getattr(engine, "is_authenticated", False):
            return PdfScanCheckResult(False, 0, 0, 0, 0)
        total_pages = int(doc.page_count or 0)
        sampled = min(limit_req, total_pages)
        for idx in range(sampled):
            page = doc.load_page(idx)
            raw_txt = str(page.get_text("text") or "")
            non_ws, garbage, readable, r_words = _analyze_page_text_quality(raw_txt)
            total_non_ws += non_ws
            total_garbage += garbage
            total_readable += readable
            total_readable_words += r_words
            if readable >= 5:
                text_pages += 1
            try:
                has_img = bool(page.get_images(full=False))
            except Exception:
                has_img = False
            if has_img:
                image_pages += 1
            try:
                has_draw = bool(page.get_drawings())
            except Exception:
                has_draw = False
            if has_draw:
                drawing_pages += 1

    garbage_ratio = (total_garbage / float(total_non_ws)) if total_non_ws > 0 else 0.0
    is_scanned = bool(
        sampled > 0
        and (
            total_readable < _MIN_TEXT_CHARS_FOR_NON_SCANNED
            or garbage_ratio >= 0.30
            or (total_readable_words < 5 and (image_pages > 0 or drawing_pages > 0))
        )
    )
    return PdfScanCheckResult(
        is_scanned=is_scanned,
        sampled_pages=sampled,
        text_pages=text_pages,
        total_chars=total_readable,
        image_pages=image_pages,
    )


def _vcall(ptr: c_void_p, slot: int, restype, *argtypes):
    """COM/WinRT nesnesinin vtable üzerindeki belirtilen indeksli metodunu çağrılabilir olarak döndürür."""
    vt = ctypes.cast(ptr, POINTER(POINTER(c_void_p))).contents
    return WINFUNCTYPE(restype, c_void_p, *argtypes)(vt[slot])


def _com_release(ptr: Optional[c_void_p]) -> None:
    """COM/WinRT arayüz işaretçisini Release ile serbest bırakır ve işaretçiyi sıfırlar."""
    if ptr is not None and getattr(ptr, "value", None):
        try:
            _vcall(ptr, 2, c_uint32)(ptr)
        except Exception:
            pass
        ptr.value = None


def _com_qi(ptr: c_void_p, iid_str: str) -> c_void_p:
    """COM/WinRT nesnesinden belirtilen IID arayüzünü QueryInterface ile ister."""
    iid = _GUID.from_str(iid_str)
    out = c_void_p()
    hr = _vcall(ptr, 0, c_int32, POINTER(_GUID), POINTER(c_void_p))(ptr, byref(iid), byref(out))
    if hr != 0 or not out.value:
        raise OSError(f"QueryInterface başarısız ({iid_str}): 0x{hr & 0xFFFFFFFF:08X}")
    return out


def _close_winrt_object(ptr: Optional[c_void_p]) -> None:
    """WinRT nesnesi IClosable arayüzünü destekliyorsa Close metodunu çağırıp arayüzü serbest bırakır."""
    if ptr is None or not getattr(ptr, "value", None):
        return
    closable = None
    try:
        closable = _com_qi(ptr, _IID_ICLOSABLE)
        _vcall(closable, 6, c_int32)(closable)
    except Exception:
        pass
    finally:
        _com_release(closable)


def _run_winrt_ocr_sync(
    pil_image: Image.Image,
    preferred_lang: str = "tr-TR",
    page_index: int = -1,
) -> PdfOcrResult:
    """Saf ctypes WinRT (Windows.Media.Ocr.OcrEngine) çağrısını izole MTA thread'inde çalıştırır."""
    if os.name != "nt":
        return PdfOcrResult(ok=False, page_index=page_index, error="Windows yerleşik OCR yalnızca Windows'ta desteklenir.")
    if pil_image is None:
        return PdfOcrResult(ok=False, page_index=page_index, error="OCR için geçerli bir görsel verilmedi.")

    try:
        combase = ctypes.WinDLL("combase")
        combase.WindowsGetStringRawBuffer.restype = c_wchar_p
    except OSError as exc:
        return PdfOcrResult(ok=False, page_index=page_index, error=f"Windows WinRT bileşeni (combase.dll) yüklenemedi: {exc}")

    def _mk_hstr(text: str) -> c_void_p:
        h = c_void_p()
        hr = combase.WindowsCreateString(c_wchar_p(text), c_uint32(len(text)), byref(h))
        if hr != 0:
            raise OSError(f"WindowsCreateString hatası: 0x{hr & 0xFFFFFFFF:08X}")
        return h

    def _del_hstr(h: Optional[c_void_p]) -> None:
        if h is not None and getattr(h, "value", None):
            try:
                combase.WindowsDeleteString(h)
            except Exception:
                pass
            h.value = None

    def _hstr_to_str(h: c_void_p) -> str:
        if not h or not h.value:
            return ""
        ln = c_uint32(0)
        ptr = combase.WindowsGetStringRawBuffer(h, byref(ln))
        return str(ptr or "")

    def _get_factory(cls_name: str, iid_str: str) -> c_void_p:
        hs = _mk_hstr(cls_name)
        try:
            iid = _GUID.from_str(iid_str)
            fac = c_void_p()
            hr = combase.RoGetActivationFactory(hs, byref(iid), byref(fac))
            if hr != 0 or not fac.value:
                raise OSError(f"{cls_name} etkinleştirilemedi: 0x{hr & 0xFFFFFFFF:08X}")
            return fac
        finally:
            _del_hstr(hs)

    holder: List[PdfOcrResult] = []

    def _worker() -> None:
        hr_init = combase.RoInitialize(_RO_INIT_MULTITHREADED)
        did_init = hr_init in (0, 1)  # S_OK veya S_FALSE
        refs: List[c_void_p] = []
        sb = None
        h_lang = None
        h_tag = None
        h_text = None
        try:
            ocr_fac = _get_factory("Windows.Media.Ocr.OcrEngine", _IID_IOCR_ENGINE_STATICS)
            refs.append(ocr_fac)

            max_dim = c_uint32(0)
            _vcall(ocr_fac, 6, c_int32, POINTER(c_uint32))(ocr_fac, byref(max_dim))
            work_img = pil_image.convert("RGBA")
            if max_dim.value > 0 and max(work_img.width, work_img.height) > int(max_dim.value):
                ratio = float(max_dim.value) / float(max(work_img.width, work_img.height))
                resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                work_img = work_img.resize(
                    (max(1, int(work_img.width * ratio)), max(1, int(work_img.height * ratio))),
                    resample,
                )

            # Önce tercih edilen dili (tr-TR), bulunamazsa kullanıcı profili dillerini dene
            ocr_eng = c_void_p()
            if preferred_lang:
                try:
                    lang_fac = _get_factory("Windows.Globalization.Language", _IID_ILANGUAGE_FACTORY)
                    refs.append(lang_fac)
                    h_lang = _mk_hstr(preferred_lang)
                    pref_lang_obj = c_void_p()
                    if _vcall(lang_fac, 6, c_int32, c_void_p, POINTER(c_void_p))(lang_fac, h_lang, byref(pref_lang_obj)) == 0 and pref_lang_obj.value:
                        refs.append(pref_lang_obj)
                        _vcall(ocr_fac, 9, c_int32, c_void_p, POINTER(c_void_p))(ocr_fac, pref_lang_obj, byref(ocr_eng))
                except Exception:
                    ocr_eng = c_void_p()

            if not ocr_eng.value:
                hr_prof = _vcall(ocr_fac, 10, c_int32, POINTER(c_void_p))(ocr_fac, byref(ocr_eng))
                if hr_prof != 0 or not ocr_eng.value:
                    holder.append(
                        PdfOcrResult(
                            ok=False,
                            page_index=page_index,
                            error=(
                                "Windows OCR dil paketi bulunamadı. Windows Ayarları → Zaman ve Dil → "
                                "Dil ve Bölge bölümünden Türkçe dil/OCR paketini yükleyin."
                            ),
                        )
                    )
                    return
            refs.append(ocr_eng)

            # Etkin OCR dil etiketini oku
            active_tag = ""
            rec_lang = c_void_p()
            if _vcall(ocr_eng, 7, c_int32, POINTER(c_void_p))(ocr_eng, byref(rec_lang)) == 0 and rec_lang.value:
                refs.append(rec_lang)
                h_tag = c_void_p()
                if _vcall(rec_lang, 6, c_int32, POINTER(c_void_p))(rec_lang, byref(h_tag)) == 0 and h_tag.value:
                    active_tag = _hstr_to_str(h_tag)

            # BGRA pikselleri WinRT IBuffer içine kopyala
            raw = work_img.tobytes("raw", "BGRA")
            buf_fac = _get_factory("Windows.Storage.Streams.Buffer", _IID_IBUFFER_FACTORY)
            refs.append(buf_fac)
            ibuf = c_void_p()
            hr = _vcall(buf_fac, 6, c_int32, c_uint32, POINTER(c_void_p))(buf_fac, len(raw), byref(ibuf))
            if hr != 0 or not ibuf.value:
                raise OSError(f"WinRT Buffer oluşturulamadı: 0x{hr & 0xFFFFFFFF:08X}")
            refs.append(ibuf)
            _vcall(ibuf, 8, c_int32, c_uint32)(ibuf, len(raw))

            byte_acc = _com_qi(ibuf, _IID_IBUFFER_BYTE_ACCESS)
            refs.append(byte_acc)
            data_ptr = c_void_p()
            hr = _vcall(byte_acc, 3, c_int32, POINTER(c_void_p))(byte_acc, byref(data_ptr))
            if hr != 0 or not data_ptr.value:
                raise OSError(f"WinRT Buffer bellek adresi alınamadı: 0x{hr & 0xFFFFFFFF:08X}")
            ctypes.memmove(data_ptr.value, raw, len(raw))

            sb_fac = _get_factory("Windows.Graphics.Imaging.SoftwareBitmap", _IID_ISOFTWARE_BITMAP_STATICS)
            refs.append(sb_fac)
            sb = c_void_p()
            hr = _vcall(sb_fac, 9, c_int32, c_void_p, c_int32, c_int32, c_int32, POINTER(c_void_p))(
                sb_fac, ibuf, _BITMAP_PIXEL_FORMAT_BGRA8, work_img.width, work_img.height, byref(sb)
            )
            if hr != 0 or not sb.value:
                raise OSError(f"SoftwareBitmap oluşturulamadı: 0x{hr & 0xFFFFFFFF:08X}")
            refs.append(sb)

            async_op = c_void_p()
            hr = _vcall(ocr_eng, 6, c_int32, c_void_p, POINTER(c_void_p))(ocr_eng, sb, byref(async_op))
            if hr != 0 or not async_op.value:
                raise OSError(f"OCR işlemi başlatılamadı: 0x{hr & 0xFFFFFFFF:08X}")
            refs.append(async_op)

            async_info = _com_qi(async_op, _IID_IASYNC_INFO)
            refs.append(async_info)
            status = c_int32(0)
            deadline = time.monotonic() + _OCR_TIMEOUT_SEC
            while time.monotonic() < deadline:
                hr = _vcall(async_info, 7, c_int32, POINTER(c_int32))(async_info, byref(status))
                if hr != 0 or status.value != 0:
                    break
                time.sleep(0.01)

            if status.value != 1:
                raise OSError(f"Windows OCR tamamlanamadı (durum kodu: {status.value}).")

            ocr_res = c_void_p()
            hr = _vcall(async_op, 8, c_int32, POINTER(c_void_p))(async_op, byref(ocr_res))
            if hr != 0 or not ocr_res.value:
                raise OSError(f"OCR sonucu okunamadı: 0x{hr & 0xFFFFFFFF:08X}")
            refs.append(ocr_res)

            # Kelime koordinatlarıyla (IOcrWord.BoundingRect) gerçek görsel Y/X satır sırasını oluştur
            extracted_lines: List[str] = []
            line_boxes: List[Tuple[float, float, float, float, str]] = []
            vec = c_void_p()
            if _vcall(ocr_res, 6, c_int32, POINTER(c_void_p))(ocr_res, byref(vec)) == 0 and vec.value:
                refs.append(vec)
                cnt = c_uint32(0)
                if _vcall(vec, 7, c_int32, POINTER(c_uint32))(vec, byref(cnt)) == 0:
                    for i in range(int(cnt.value)):
                        ln_obj = c_void_p()
                        if _vcall(vec, 6, c_int32, c_uint32, POINTER(c_void_p))(vec, i, byref(ln_obj)) == 0 and ln_obj.value:
                            wvec = c_void_p()
                            h_ln = c_void_p()
                            try:
                                word_items: List[Tuple[float, float, float, float, str]] = []
                                if _vcall(ln_obj, 6, c_int32, POINTER(c_void_p))(ln_obj, byref(wvec)) == 0 and wvec.value:
                                    wcnt = c_uint32(0)
                                    if _vcall(wvec, 7, c_int32, POINTER(c_uint32))(wvec, byref(wcnt)) == 0:
                                        for j in range(int(wcnt.value)):
                                            w_obj = c_void_p()
                                            if _vcall(wvec, 6, c_int32, c_uint32, POINTER(c_void_p))(wvec, j, byref(w_obj)) == 0 and w_obj.value:
                                                h_w = c_void_p()
                                                try:
                                                    rc = _WinRtRect()
                                                    ok_rc = _vcall(w_obj, 6, c_int32, POINTER(_WinRtRect))(w_obj, byref(rc)) == 0
                                                    ok_tx = _vcall(w_obj, 7, c_int32, POINTER(c_void_p))(w_obj, byref(h_w)) == 0 and h_w.value
                                                    if ok_rc and ok_tx:
                                                        w_txt = _hstr_to_str(h_w).strip()
                                                        if w_txt:
                                                            word_items.append((rc.X, rc.Y, rc.X + rc.Width, rc.Y + rc.Height, w_txt))
                                                finally:
                                                    _del_hstr(h_w)
                                                    _com_release(w_obj)
                                if word_items:
                                    min_x = min(it[0] for it in word_items)
                                    min_y = min(it[1] for it in word_items)
                                    max_x = max(it[2] for it in word_items)
                                    max_y = max(it[3] for it in word_items)
                                    ln_txt = " ".join(it[4] for it in word_items)
                                    line_boxes.append((min_x, min_y, max_x, max_y, ln_txt))
                                elif _vcall(ln_obj, 7, c_int32, POINTER(c_void_p))(ln_obj, byref(h_ln)) == 0 and h_ln.value:
                                    ln_txt = _hstr_to_str(h_ln).strip()
                                    if ln_txt:
                                        extracted_lines.append(ln_txt)
                            finally:
                                _com_release(wvec)
                                _del_hstr(h_ln)
                                _com_release(ln_obj)

            if line_boxes:
                extracted_lines = merge_ocr_line_boxes(line_boxes)

            if extracted_lines:
                full_text = "\n".join(extracted_lines)
            else:
                h_text = c_void_p()
                if _vcall(ocr_res, 8, c_int32, POINTER(c_void_p))(ocr_res, byref(h_text)) == 0 and h_text.value:
                    full_text = _hstr_to_str(h_text).strip()
                    if full_text:
                        extracted_lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]
                else:
                    full_text = ""

            holder.append(
                PdfOcrResult(
                    ok=True,
                    text=full_text,
                    lines=tuple(extracted_lines),
                    language_tag=active_tag,
                    page_index=page_index,
                    char_count=len(full_text),
                )
            )
        except Exception as exc:
            holder.append(PdfOcrResult(ok=False, page_index=page_index, error=f"Windows OCR hatası: {exc}"))
        finally:
            _del_hstr(h_text)
            _del_hstr(h_tag)
            _del_hstr(h_lang)
            _close_winrt_object(sb)
            for ref in reversed(refs):
                _com_release(ref)
            if did_init:
                try:
                    combase.RoUninitialize()
                except Exception:
                    pass

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    thread.join(timeout=_OCR_TIMEOUT_SEC + 5.0)
    if not holder:
        return PdfOcrResult(ok=False, page_index=page_index, error="Windows OCR zaman aşımına uğradı.")
    return holder[0]


def run_windows_ocr_on_image(
    pil_image: Image.Image,
    preferred_lang: str = "tr-TR",
    page_index: int = -1,
) -> PdfOcrResult:
    """Verilen PIL görseli üzerinde Windows yerleşik Türkçe OCR çalıştırır."""
    return _run_winrt_ocr_sync(pil_image, preferred_lang=preferred_lang, page_index=page_index)


def ocr_pdf_page(
    engine,
    page_index: int,
    dpi: int = 200,
    rotation: int = 0,
    preferred_lang: str = "tr-TR",
) -> PdfOcrResult:
    """Belirtilen PDF sayfasını yüksek çözünürlüklü render edip Windows yerleşik OCR uygular."""
    if engine is None:
        return PdfOcrResult(ok=False, page_index=page_index, error="Açık PDF belgesi bulunamadı.")
    idx = int(page_index)
    try:
        zoom_f = max(120.0, min(300.0, float(dpi or 200))) / float(DEFAULT_PDF_BASE_DPI)
        img = engine.render_page_image(
            idx,
            zoom=zoom_f,
            rotation=int(rotation or 0),
            theme_key="white",
            use_cache=False,
        )
    except Exception as exc:
        return PdfOcrResult(ok=False, page_index=idx, error=f"Sayfa OCR için çizilemedi: {exc}")
    return run_windows_ocr_on_image(img, preferred_lang=preferred_lang, page_index=idx)
