"""PyMuPDF (fitz) tabanlı tembel (lazy) PDF motoru, LRU sayfa önbelleği, prefetch ve tema filtreleri."""

from collections import OrderedDict
from dataclasses import dataclass
import os
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageOps

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        fitz = None

PDF_EXTS = frozenset({".pdf"})
DEFAULT_PDF_BASE_DPI = 96.0
_PT_TO_MM = 25.4 / 72.0

_STANDARD_PAPERS_MM: Tuple[Tuple[str, float, float], ...] = (
    ("A3", 297.0, 420.0),
    ("A4", 210.0, 297.0),
    ("A5", 148.0, 210.0),
    ("Letter", 215.9, 279.4),
    ("Legal", 215.9, 355.6),
)

_SEPIA_LUT = [
    min(255, int(round(i * 0.96))) for i in range(256)
] + [
    min(255, int(round(i * 0.92))) for i in range(256)
] + [
    min(255, int(round(i * 0.84))) for i in range(256)
]

# Yumuşak gece modu: beyaz arka plan ~#181c24, siyah metin ~#e5e7eb aralığına eşlenir.
_DARK_LUT = [
    min(255, int(round(24 + (i / 255.0) * (229 - 24)))) for i in range(256)
] + [
    min(255, int(round(28 + (i / 255.0) * (231 - 28)))) for i in range(256)
] + [
    min(255, int(round(36 + (i / 255.0) * (235 - 36)))) for i in range(256)
]


def is_pymupdf_available() -> bool:
    """PyMuPDF (fitz) kütüphanesinin kurulu ve kullanılabilir olup olmadığını döndürür."""
    return fitz is not None


def classify_pdf_paper_size(width_pt: float, height_pt: float) -> str:
    """PDF sayfa boyutunu (punto) standart kağıt adı (A4, Letter vb.) ve yönüyle etiketler."""
    w_mm = max(0.0, float(width_pt or 0.0) * _PT_TO_MM)
    h_mm = max(0.0, float(height_pt or 0.0) * _PT_TO_MM)
    if w_mm <= 0.0 or h_mm <= 0.0:
        return "Bilinmiyor"
    landscape = w_mm > h_mm + 2.0
    short_mm, long_mm = (h_mm, w_mm) if landscape else (w_mm, h_mm)
    for name, ref_s, ref_l in _STANDARD_PAPERS_MM:
        if abs(short_mm - ref_s) <= 4.0 and abs(long_mm - ref_l) <= 4.0:
            return f"{name} Yatay" if landscape else name
    return f"{w_mm:.0f}×{h_mm:.0f} mm"


def apply_pdf_theme_to_image(pil_img: Image.Image, theme_key: str = "white") -> Image.Image:
    """Çizilen PDF sayfası görseline okuma temasını ('white', 'sepia', 'dark') uygular."""
    key = str(theme_key or "white").strip().lower()
    if key not in ("sepia", "dark"):
        return pil_img
    rgb = pil_img if pil_img.mode == "RGB" else pil_img.convert("RGB")
    if key == "sepia":
        return rgb.point(_SEPIA_LUT)
    inverted = ImageOps.invert(rgb)
    return inverted.point(_DARK_LUT)


def extract_pdf_text(source, max_chars: int = 200_000, password: str = "") -> Optional[str]:
    """PDF dosya yolu veya ham baytlardan metin çıkarır; okunamaz veya kilitliyse None döndürür."""
    if fitz is None or not source:
        return None
    doc = None
    try:
        if isinstance(source, (bytes, bytearray)):
            doc = fitz.open(stream=bytes(source), filetype="pdf")
        else:
            norm = os.path.normpath(str(source))
            if not os.path.isfile(norm):
                return None
            doc = fitz.open(norm)
        if doc.needs_pass:
            if not password or not doc.authenticate(password):
                return None
        parts: List[str] = []
        total = 0
        for page in doc:
            txt = page.get_text("text") or ""
            if txt:
                parts.append(txt)
                total += len(txt)
                if max_chars > 0 and total >= max_chars:
                    break
        joined = "\n".join(parts)
        return joined[:max_chars] if (max_chars > 0 and len(joined) > max_chars) else joined
    except Exception:
        return None
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass


@dataclass
class PdfPageInfo:
    """Tek bir PDF sayfasının boyut, yön ve kağıt sınıflandırma özetidir."""

    page_index: int
    width_pt: float
    height_pt: float
    width_mm: float
    height_mm: float
    rotation: int = 0
    paper_label: str = ""


@dataclass
class PdfDocumentMeta:
    """Açık PDF belgesinin temel meta verilerini, şifreleme durumunu ve dosya özetini taşır."""

    file_path: str = ""
    page_count: int = 0
    is_encrypted: bool = False
    needs_password: bool = False
    is_authenticated: bool = False
    title: str = ""
    author: str = ""
    subject: str = ""
    creator: str = ""
    producer: str = ""
    pdf_version: str = ""
    file_size_bytes: int = 0
    error: str = ""


class PdfPageCache:
    """Çizilen PDF sayfası görselleri için iş parçacığı güvenli LRU bellek önbelleğidir."""

    def __init__(self, max_items: int = 24, max_bytes: int = 96 * 1024 * 1024):
        """LRU önbelleğini öğe ve bellek sınırlarıyla başlatır."""
        self.max_items = max(1, int(max_items))
        self.max_bytes = max(1024 * 1024, int(max_bytes))
        self._lock = threading.Lock()
        self._items: "OrderedDict[Tuple[Any, ...], Tuple[Image.Image, int]]" = OrderedDict()
        self._total_bytes = 0
        self._hits = 0
        self._misses = 0

    @staticmethod
    def _estimate_bytes(img: Image.Image) -> int:
        """PIL görselinin yaklaşık bellek kullanımını bayt olarak hesaplar."""
        bpp = 4 if img.mode in ("RGBA", "CMYK", "LA") else (1 if img.mode == "L" else 3)
        return max(1, int(img.width) * int(img.height) * bpp)

    def get(self, key: Tuple[Any, ...]) -> Optional[Image.Image]:
        """Anahtar önbellekte varsa görseli döndürür ve en yeni konuma taşır."""
        with self._lock:
            entry = self._items.get(key)
            if entry is None:
                self._misses += 1
                return None
            self._items.move_to_end(key)
            self._hits += 1
            return entry[0]

    def put(self, key: Tuple[Any, ...], img: Image.Image) -> None:
        """Görseli LRU önbelleğine ekler ve sınır aşıldığında en eski öğeleri tahliye eder."""
        est = self._estimate_bytes(img)
        with self._lock:
            old = self._items.pop(key, None)
            if old is not None:
                self._total_bytes -= old[1]
            self._items[key] = (img, est)
            self._total_bytes += est
            self._items.move_to_end(key)
            while self._items and (len(self._items) > self.max_items or self._total_bytes > self.max_bytes):
                _k, (_old_img, old_sz) = self._items.popitem(last=False)
                self._total_bytes -= old_sz

    def contains(self, key: Tuple[Any, ...]) -> bool:
        """Verilen anahtarın önbellekte bulunup bulunmadığını sayaçları etkilemeden denetler."""
        with self._lock:
            return key in self._items

    def clear(self) -> None:
        """Önbellekteki tüm sayfa görsellerini temizler."""
        with self._lock:
            self._items.clear()
            self._total_bytes = 0

    def stats(self) -> Dict[str, int]:
        """Önbellek öğe sayısı, bellek tahmini, isabet ve ıskalama istatistiklerini döndürür."""
        with self._lock:
            return {
                "items": len(self._items),
                "bytes": self._total_bytes,
                "hits": self._hits,
                "misses": self._misses,
            }


class PdfEngineDocument:
    """PyMuPDF üzerinde tembel (lazy), salt-okunur ve önbellekli PDF okuma/çizim motoru."""

    def __init__(
        self,
        source,
        password: Optional[str] = None,
        cache_max_items: int = 24,
        cache_max_mb: int = 96,
    ):
        """PDF dosyasını veya bellek akışını salt-okunur açar; şifreli ise isteğe bağlı parolayı dener."""
        self._lock = threading.RLock()
        self._doc = None
        self._closed = False
        self._error = ""
        self._file_path = ""
        self._file_size_bytes = 0
        self._authenticated = False
        self._was_encrypted = False
        self._prefetch_gen = 0
        self._words_cache: Dict[int, List[Tuple[float, float, float, float, str, int, int, int]]] = {}
        self._links_cache: Dict[int, List[Dict[str, Any]]] = {}
        self._cache = PdfPageCache(max_items=cache_max_items, max_bytes=max(1, int(cache_max_mb)) * 1024 * 1024)

        if fitz is None:
            self._error = "PyMuPDF (fitz) kütüphanesi kurulu değil."
            return
        try:
            if isinstance(source, (bytes, bytearray)):
                raw = bytes(source)
                self._file_size_bytes = len(raw)
                self._doc = fitz.open(stream=raw, filetype="pdf")
            else:
                norm = os.path.normpath(str(source or ""))
                self._file_path = norm
                if not norm or not os.path.isfile(norm):
                    self._error = "PDF dosyası disk üzerinde bulunamadı."
                    return
                self._file_size_bytes = os.path.getsize(norm)
                self._doc = fitz.open(norm)

            self._was_encrypted = bool(
                getattr(self._doc, "is_encrypted", False) or getattr(self._doc, "needs_pass", False)
            )
            if self._doc.needs_pass:
                if password:
                    self._authenticated = bool(self._doc.authenticate(str(password)))
            else:
                self._authenticated = True
        except Exception as exc:
            self._error = f"PDF açılamadı: {exc}"
            self._doc = None

    def __enter__(self) -> "PdfEngineDocument":
        """Bağlam yöneticisi girişinde belge örneğini döndürür."""
        return self

    def __exit__(self, _exc_type, _exc, _tb) -> None:
        """Bağlam yöneticisinden çıkarken belgeyi ve önbelleği güvenli biçimde kapatır."""
        self.close()

    @property
    def is_open(self) -> bool:
        """Belgenin geçerli ve açık olup olmadığını döndürür."""
        return self._doc is not None and not self._closed

    @property
    def is_encrypted(self) -> bool:
        """PDF dosyasının şifrelenmiş olup olmadığını döndürür."""
        with self._lock:
            return bool(
                self._doc is not None
                and not self._closed
                and (self._was_encrypted or getattr(self._doc, "is_encrypted", False))
            )

    @property
    def needs_password(self) -> bool:
        """Belge içeriğini açmak için henüz doğrulanmamış bir parola gerekip gerekmediğini döndürür."""
        with self._lock:
            return bool(
                self._doc is not None
                and not self._closed
                and not self._authenticated
                and getattr(self._doc, "needs_pass", False)
            )

    @property
    def is_authenticated(self) -> bool:
        """Belgenin okunabilir (parolasız veya doğrulanmış) durumda olup olmadığını döndürür."""
        return self._authenticated

    @property
    def page_count(self) -> int:
        """Belgedeki toplam sayfa sayısını döndürür."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                return 0
            return int(self._doc.page_count or 0)

    @property
    def error(self) -> str:
        """Açılış sırasında oluşan hata mesajını döndürür."""
        return self._error

    @property
    def cache(self) -> PdfPageCache:
        """Bu belgeye bağlı LRU sayfa önbelleğini döndürür."""
        return self._cache

    def authenticate(self, password: str) -> bool:
        """Şifreli PDF belgesini bellek içinde verilen parolayla doğrular."""
        with self._lock:
            if self._doc is None or self._closed:
                return False
            try:
                ok = bool(self._doc.authenticate(str(password or "")))
            except Exception:
                return False
            if ok:
                self._authenticated = True
                self._words_cache.clear()
                self._links_cache.clear()
                self._cache.clear()
            return ok

    def close(self) -> None:
        """Bekleyen ön-yüklemeyi iptal eder, belge tutamacını kapatır ve önbelleği temizler."""
        self.cancel_prefetch()
        with self._lock:
            self._closed = True
            doc = self._doc
            self._doc = None
            self._words_cache.clear()
            self._links_cache.clear()
            if doc is not None:
                try:
                    doc.close()
                except Exception:
                    pass
        self._cache.clear()

    def cancel_prefetch(self) -> None:
        """Arka planda çalışan eski sayfa ön-yükleme görevlerini geçersiz kılar."""
        self._prefetch_gen += 1

    def get_metadata(self) -> PdfDocumentMeta:
        """Belgenin temel meta verilerini, şifreleme bilgisini ve dosya boyutunu döndürür."""
        with self._lock:
            if self._doc is None or self._closed:
                return PdfDocumentMeta(file_path=self._file_path, file_size_bytes=self._file_size_bytes, error=self._error)
            raw_meta = self._doc.metadata or {}
            ver = str(raw_meta.get("format") or "")
            needs_pw = bool(getattr(self._doc, "needs_pass", False) and not self._authenticated)
            return PdfDocumentMeta(
                file_path=self._file_path,
                page_count=0 if needs_pw else int(self._doc.page_count or 0),
                is_encrypted=bool(self._was_encrypted or getattr(self._doc, "is_encrypted", False)),
                needs_password=needs_pw,
                is_authenticated=self._authenticated,
                title=str(raw_meta.get("title") or ""),
                author=str(raw_meta.get("author") or ""),
                subject=str(raw_meta.get("subject") or ""),
                creator=str(raw_meta.get("creator") or ""),
                producer=str(raw_meta.get("producer") or ""),
                pdf_version=ver,
                file_size_bytes=self._file_size_bytes,
                error=self._error,
            )

    def get_page_info(self, page_index: int) -> PdfPageInfo:
        """Verilen 0-tabanlı sayfa için punto/mm boyutu, dönüş açısı ve kağıt etiketini döndürür."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                raise RuntimeError("PDF belgesi açık değil veya parola gerekiyor.")
            idx = int(page_index)
            if not (0 <= idx < self._doc.page_count):
                raise IndexError(f"Geçersiz sayfa indeksi: {idx}")
            page = self._doc.load_page(idx)
            rect = page.rect
            w_pt, h_pt = float(rect.width), float(rect.height)
            return PdfPageInfo(
                page_index=idx,
                width_pt=w_pt,
                height_pt=h_pt,
                width_mm=round(w_pt * _PT_TO_MM, 1),
                height_mm=round(h_pt * _PT_TO_MM, 1),
                rotation=int(page.rotation or 0),
                paper_label=classify_pdf_paper_size(w_pt, h_pt),
            )

    def get_all_page_infos(self) -> List[PdfPageInfo]:
        """Belgedeki tüm sayfaların boyut ve kağıt sınıflandırma özetini döndürür."""
        cnt = self.page_count
        return [self.get_page_info(i) for i in range(cnt)]

    @staticmethod
    def _make_cache_key(
        page_index: int, zoom: float, rotation: int, theme_key: str, base_dpi: float
    ) -> Tuple[int, int, int, str]:
        """Sayfa, DPI, döndürme açısı ve temadan normalize edilmiş LRU önbellek anahtarı üretir."""
        eff_dpi = max(36, min(384, int(round(float(base_dpi) * max(0.25, min(4.0, float(zoom)))))))
        rot = int(rotation) % 360
        t_key = str(theme_key or "white").strip().lower()
        if t_key not in ("white", "sepia", "dark"):
            t_key = "white"
        return (int(page_index), eff_dpi, rot, t_key)

    def render_page_image(
        self,
        page_index: int,
        zoom: float = 1.0,
        rotation: int = 0,
        theme_key: str = "white",
        base_dpi: float = DEFAULT_PDF_BASE_DPI,
        use_cache: bool = True,
    ) -> Image.Image:
        """Belirtilen sayfayı verilen DPI/zoom, döndürme ve okuma temasıyla PIL görseli olarak çizer."""
        key = self._make_cache_key(page_index, zoom, rotation, theme_key, base_dpi)
        if use_cache:
            cached = self._cache.get(key)
            if cached is not None:
                return cached

        idx, eff_dpi, rot, t_key = key
        scale = eff_dpi / 72.0
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                raise RuntimeError("PDF belgesi açık değil veya parola gerekiyor.")
            if not (0 <= idx < self._doc.page_count):
                raise IndexError(f"Geçersiz sayfa indeksi: {idx}")
            page = self._doc.load_page(idx)
            mat = fitz.Matrix(scale, scale).prerotate(rot)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

        themed = apply_pdf_theme_to_image(img, t_key)
        if use_cache:
            self._cache.put(key, themed)
        return themed

    def prefetch_pages(
        self,
        center_page: int,
        radius: int = 2,
        zoom: float = 1.0,
        rotation: int = 0,
        theme_key: str = "white",
        base_dpi: float = DEFAULT_PDF_BASE_DPI,
        on_page_ready: Optional[Callable[[int, Image.Image], None]] = None,
    ) -> int:
        """Aktif sayfa ve ±radius komşu sayfaları arka plan iş parçacığında önbelleğe hazırlar."""
        total = self.page_count
        if total <= 0:
            return 0
        self._prefetch_gen += 1
        gen = self._prefetch_gen
        center = max(0, min(total - 1, int(center_page)))
        rad = max(0, int(radius))

        ordered: List[int] = [center]
        for offset in range(1, rad + 1):
            if center + offset < total:
                ordered.append(center + offset)
            if center - offset >= 0:
                ordered.append(center - offset)

        todo = [
            p_idx for p_idx in ordered
            if not self._cache.contains(self._make_cache_key(p_idx, zoom, rotation, theme_key, base_dpi))
        ]
        if not todo:
            return 0

        def _worker() -> None:
            for p_idx in todo:
                if self._closed or self._prefetch_gen != gen:
                    return
                try:
                    img = self.render_page_image(
                        p_idx, zoom=zoom, rotation=rotation, theme_key=theme_key, base_dpi=base_dpi, use_cache=True
                    )
                    if callable(on_page_ready) and not self._closed and self._prefetch_gen == gen:
                        on_page_ready(p_idx, img)
                except Exception:
                    continue

        threading.Thread(target=_worker, daemon=True).start()
        return len(todo)

    def get_page_text(self, page_index: int) -> str:
        """Belirtilen sayfanın düz metin katmanını döndürür."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                return ""
            idx = int(page_index)
            if not (0 <= idx < self._doc.page_count):
                return ""
            return str(self._doc.load_page(idx).get_text("text") or "")

    def _build_render_transform(
        self,
        page_index: int,
        zoom: float = 1.0,
        rotation: int = 0,
        base_dpi: float = DEFAULT_PDF_BASE_DPI,
    ) -> Tuple[Any, float, float]:
        """Sayfa çizim matrisi ve tam sayı piksel köşe ofsetini (ox, oy) döndürür."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                raise RuntimeError("PDF belgesi açık değil veya parola gerekiyor.")
            idx = int(page_index)
            if not (0 <= idx < self._doc.page_count):
                raise IndexError(f"Geçersiz sayfa indeksi: {idx}")
            page = self._doc.load_page(idx)
            eff_dpi = max(36, min(384, int(round(float(base_dpi) * max(0.25, min(4.0, float(zoom)))))))
            scale = eff_dpi / 72.0
            rot = int(rotation) % 360
            mat = fitz.Matrix(scale, scale).prerotate(rot)
            irect = (page.rect * mat).irect
            return mat, float(irect.x0), float(irect.y0)

    def get_page_words(
        self, page_index: int
    ) -> List[Tuple[float, float, float, float, str, int, int, int]]:
        """Sayfadaki kelimeleri (x0, y0, x1, y1, text, block, line, word) biçiminde önbellekli döndürür."""
        idx = int(page_index)
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                return []
            if not (0 <= idx < self._doc.page_count):
                return []
            cached = self._words_cache.get(idx)
            if cached is not None:
                return list(cached)
            raw_words = self._doc.load_page(idx).get_text("words") or []
            norm = [
                (
                    float(w[0]),
                    float(w[1]),
                    float(w[2]),
                    float(w[3]),
                    str(w[4]),
                    int(w[5]),
                    int(w[6]),
                    int(w[7]),
                )
                for w in raw_words
                if len(w) >= 8
            ]
            norm.sort(key=lambda item: (item[5], item[6], item[7]))
            self._words_cache[idx] = norm
            return list(norm)

    def page_rect_to_pixels(
        self,
        page_index: int,
        rect_pt: Tuple[float, float, float, float],
        zoom: float = 1.0,
        rotation: int = 0,
        base_dpi: float = DEFAULT_PDF_BASE_DPI,
    ) -> Tuple[float, float, float, float]:
        """PDF punto dikdörtgenini (x0, y0, x1, y1) yerel sayfa görseli piksel koordinatlarına çevirir."""
        mat, ox, oy = self._build_render_transform(page_index, zoom=zoom, rotation=rotation, base_dpi=base_dpi)
        tr = fitz.Rect(rect_pt) * mat
        return (float(tr.x0 - ox), float(tr.y0 - oy), float(tr.x1 - ox), float(tr.y1 - oy))

    def pixels_to_page_point(
        self,
        page_index: int,
        px: float,
        py: float,
        zoom: float = 1.0,
        rotation: int = 0,
        base_dpi: float = DEFAULT_PDF_BASE_DPI,
    ) -> Tuple[float, float]:
        """Yerel sayfa görseli piksel koordinatını PDF sayfa punto koordinatına çevirir."""
        mat, ox, oy = self._build_render_transform(page_index, zoom=zoom, rotation=rotation, base_dpi=base_dpi)
        pt = fitz.Point(float(px) + ox, float(py) + oy) * (~mat)
        return (float(pt.x), float(pt.y))

    def render_region_image(
        self,
        page_index: int,
        rect_pt: Tuple[float, float, float, float],
        dpi: float = 200.0,
        rotation: int = 0,
        theme_key: str = "white",
    ) -> Image.Image:
        """Belirtilen PDF bölgesini yüksek DPI değerinde kırparak PIL RGB görseli olarak çizer."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                raise RuntimeError("PDF belgesi açık değil veya parola gerekiyor.")
            idx = int(page_index)
            if not (0 <= idx < self._doc.page_count):
                raise IndexError(f"Geçersiz sayfa indeksi: {idx}")
            page = self._doc.load_page(idx)
            x0, y0, x1, y1 = (float(v) for v in rect_pt)
            clip_rect = fitz.Rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)) & page.rect
            if clip_rect.is_empty or clip_rect.width < 1.0 or clip_rect.height < 1.0:
                raise ValueError("Seçili bölge çok küçük veya sayfa dışında.")
            scale = max(72.0, min(600.0, float(dpi))) / 72.0
            mat = fitz.Matrix(scale, scale).prerotate(int(rotation) % 360)
            pix = page.get_pixmap(matrix=mat, clip=clip_rect, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        return apply_pdf_theme_to_image(img, theme_key)

    def get_page_links(self, page_index: int) -> List[Dict[str, Any]]:
        """Belirtilen sayfadaki iç (goto/named) ve dış (uri) bağlantıları önbellekli döndürür."""
        idx = int(page_index)
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                return []
            if not (0 <= idx < self._doc.page_count):
                return []
            cached = self._links_cache.get(idx)
            if cached is not None:
                return list(cached)
            result: List[Dict[str, Any]] = []
            try:
                raw_links = self._doc.load_page(idx).get_links() or []
            except Exception:
                raw_links = []
            for raw in raw_links:
                rect = raw.get("from")
                if rect is None:
                    continue
                r = fitz.Rect(rect)
                if r.is_empty or r.width < 1.0 or r.height < 1.0:
                    continue
                kind_code = raw.get("kind")
                item: Dict[str, Any] = {
                    "kind": "",
                    "rect": (float(r.x0), float(r.y0), float(r.x1), float(r.y1)),
                    "target_page": -1,
                    "target_y": 0.0,
                    "uri": "",
                    "name": "",
                }
                if kind_code == fitz.LINK_GOTO:
                    to_pt = raw.get("to")
                    item["kind"] = "goto"
                    item["target_page"] = int(raw.get("page", -1))
                    item["target_y"] = float(getattr(to_pt, "y", 0.0) or 0.0) if to_pt is not None else 0.0
                elif kind_code == fitz.LINK_URI:
                    item["kind"] = "uri"
                    item["uri"] = str(raw.get("uri") or "").strip()
                elif kind_code == fitz.LINK_NAMED:
                    item["kind"] = "named"
                    item["name"] = str(raw.get("name") or "").strip()
                else:
                    continue
                result.append(item)
            self._links_cache[idx] = result
            return list(result)

    def get_toc(self) -> List[Tuple[int, str, int]]:
        """Belgenin hiyerarşik içindekiler (Outline) listesini (düzey, başlık, 1-tabanlı sayfa) döndürür."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated):
                return []
            try:
                raw = self._doc.get_toc(simple=True) or []
                return [(int(item[0]), str(item[1] or "").strip(), int(item[2])) for item in raw if len(item) >= 3]
            except Exception:
                return []

    def detect_is_scanned(self, sample_pages: int = 5) -> bool:
        """İlk N sayfada metin katmanı olmayıp görsel bulunuyorsa belgenin taralı (OCR adayı) olduğunu bildirir."""
        with self._lock:
            if self._doc is None or self._closed or (self._doc.needs_pass and not self._authenticated) or self._doc.page_count <= 0:
                return False
            limit = min(self._doc.page_count, max(1, int(sample_pages)))
            has_image = False
            for idx in range(limit):
                page = self._doc.load_page(idx)
                if (page.get_text("text") or "").strip():
                    return False
                if page.get_images(full=False):
                    has_image = True
            return has_image
