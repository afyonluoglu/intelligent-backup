"""Merkezi (kaynak_uzantı, hedef_uzantı) CLI dönüşüm kayıt defteri ve BFS çok adımlı rota çözücüsü."""

from collections import deque
from dataclasses import dataclass
import os
import tempfile
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from ib_core.ib_converter_handlers_data import (
    handle_image_to_image,
    handle_image_to_pdf,
    handle_image_to_txt,
    handle_json_to_csv,
    handle_json_to_json,
)
from ib_core.ib_converter_handlers_doc import (
    handle_docx_to_csv,
    handle_docx_to_html,
    handle_docx_to_md,
    handle_docx_to_pdf,
    handle_docx_to_txt,
    handle_docx_to_udf,
    handle_html_to_pdf,
    handle_html_to_txt,
    handle_md_to_html,
    handle_md_to_pdf,
    handle_md_to_txt,
    handle_pdf_to_csv,
    handle_pdf_to_images,
    handle_pdf_to_md,
    handle_pdf_to_pdf,
    handle_pdf_to_txt,
    handle_txt_to_md,
    handle_udf_to_csv,
    handle_udf_to_docx,
    handle_udf_to_html,
    handle_udf_to_md,
    handle_udf_to_pdf,
    handle_udf_to_txt,
)
from ib_core.ib_converter_models import ConversionResult, ConversionRoute, ConvertOptions, normalize_ext
from ib_core.ib_image_converter import SUPPORTED_IMAGE_CONVERT_EXTS

HandlerFn = Callable[[str, str, ConvertOptions], ConversionResult]
_SAFE_CHAIN_INTERMEDIATES = frozenset({".txt", ".html", ".pdf", ".udf"})


@dataclass(frozen=True)
class ConverterEntry:
    """Kayıtlı tek bir (src_ext, dst_ext) dönüştürücü tanımını tutar."""

    src_ext: str
    dst_ext: str
    handler: HandlerFn
    description: str = ""
    is_multi_output: bool = False


def _fmt_ext(ext: str) -> str:
    """Uzantıyı rota gösterimi için büyük harfli kısa etikete (.pdf -> PDF) çevirir."""
    return normalize_ext(ext).lstrip(".").upper() or str(ext).upper()


def _describe_direct_route(src_ext: str, dst_ext: str, options: Optional[ConvertOptions]) -> str:
    """Doğrudan dönüşüm adımının kullanıcı dostu rota açıklamasını üretir."""
    s = normalize_ext(src_ext)
    d = normalize_ext(dst_ext)
    if s == ".pdf" and d == ".pdf":
        has_pages = bool(options and str(getattr(options, "pages", "") or "").strip())
        has_mask = bool(options and getattr(options, "kvkk_mask", False))
        if has_pages and has_mask:
            return "PDF -> PDF (split + KVKK)"
        if has_mask:
            return "PDF -> PDF (KVKK)"
        if has_pages:
            return "PDF -> PDF (split)"
    if s == ".udf" and options and getattr(options, "kvkk_mask", False):
        return f"UDF -> {_fmt_ext(d)} (KVKK)"
    if s == ".pdf" and d in (".txt", ".md"):
        if options and getattr(options, "ocr", False):
            return f"PDF -> [OCR] -> {_fmt_ext(d)}"
        if options and getattr(options, "ocr_auto", False):
            return f"PDF -> [OCR-AUTO] -> {_fmt_ext(d)}"
    if s in (".md", ".markdown") and d == ".pdf":
        return "MD -> HTML -> PDF"
    if s in SUPPORTED_IMAGE_CONVERT_EXTS and d == ".txt":
        return f"{_fmt_ext(s)} -> [OCR] -> TXT"
    return f"{_fmt_ext(s)} -> {_fmt_ext(d)}"


def _describe_multi_route(steps: Tuple[Tuple[str, str], ...], options: Optional[ConvertOptions]) -> str:
    """Çok adımlı rota tuple'ından okunaklı zincir metni (ör. PNG -> [OCR] -> TXT -> MD) üretir."""
    if not steps:
        return ""
    parts = [_fmt_ext(steps[0][0])]
    for s, d in steps:
        if s in SUPPORTED_IMAGE_CONVERT_EXTS and d == ".txt":
            parts.append("[OCR]")
        elif s == ".pdf" and d in (".txt", ".md") and options and getattr(options, "ocr", False):
            parts.append("[OCR]")
        parts.append(_fmt_ext(d))
    return " -> ".join(parts)


class ConverterRegistry:
    """Desteklenen doğrudan ve çok adımlı (BFS) dosya dönüşüm rotalarını yönetir."""

    def __init__(self) -> None:
        """Boş bir dönüşüm kayıt defteri başlatır."""
        self._entries: Dict[Tuple[str, str], ConverterEntry] = {}

    def register(
        self,
        src_exts: Iterable[str],
        dst_exts: Iterable[str],
        handler: HandlerFn,
        description: str = "",
        is_multi_output: bool = False,
    ) -> None:
        """Verilen kaynak ve hedef uzantı kombinasyonları için dönüştürücü işleyici kaydeder."""
        for s_raw in src_exts:
            s = normalize_ext(s_raw)
            for d_raw in dst_exts:
                d = normalize_ext(d_raw)
                if not s or not d:
                    continue
                self._entries[(s, d)] = ConverterEntry(
                    src_ext=s,
                    dst_ext=d,
                    handler=handler,
                    description=description,
                    is_multi_output=is_multi_output,
                )

    def get_entry(self, src_ext: str, dst_ext: str) -> Optional[ConverterEntry]:
        """Belirtilen uzantı çifti için kayıtlı ConverterEntry nesnesini döndürür."""
        return self._entries.get((normalize_ext(src_ext), normalize_ext(dst_ext)))

    def get_supported_sources(self) -> List[str]:
        """Kayıtlı tüm kaynak uzantılarını alfabetik sıralı döndürür."""
        return sorted({s for s, _d in self._entries})

    def get_supported_targets(self, src_ext: str, include_chained: bool = False) -> List[str]:
        """Verilen kaynak uzantı için doğrudan (ve istenirse BFS zincirli) hedef uzantıları döndürür."""
        s = normalize_ext(src_ext)
        targets = {d for rs, d in self._entries if rs == s}
        if include_chained and s:
            for cand_s, cand_d in self._entries:
                if cand_d not in targets and cand_d != s and self.resolve_route(s, cand_d) is not None:
                    targets.add(cand_d)
        return sorted(targets)

    def describe_formats(self, from_exts: Optional[Iterable[str]] = None) -> Dict[str, Any]:
        """Doğrudan, zincirli, çoktan-teke dönüşüm rotalarını ve özel CLI bayraklarını sözlük olarak döndürür."""
        all_sources = self.get_supported_sources()
        unknown_sources: List[str] = []
        if from_exts:
            selected: List[str] = []
            seen = set()
            for raw in from_exts:
                norm = normalize_ext(raw)
                if not norm:
                    continue
                if norm not in all_sources:
                    if norm not in unknown_sources:
                        unknown_sources.append(norm)
                elif norm not in seen:
                    seen.add(norm)
                    selected.append(norm)
        else:
            selected = list(all_sources)

        direct: List[Dict[str, Any]] = []
        chained: List[Dict[str, str]] = []
        for s in selected:
            direct_targets = self.get_supported_targets(s, include_chained=False)
            direct.append({"source": s, "targets": direct_targets})
            direct_set = set(direct_targets)
            for d in self.get_supported_targets(s, include_chained=True):
                if d in direct_set or d == s:
                    continue
                route = self.resolve_route(s, d)
                if route is not None:
                    chained.append({"source": s, "target": d, "route": route.description})
            if s == ".docx" and self.get_entry(".docx", ".udf") and self.get_entry(".udf", ".pdf"):
                chained.append({"source": ".docx", "target": ".pdf", "route": "DOCX -> UDF -> PDF (KVKK) [--kvkk-mask]"})

        many_to_one: List[Dict[str, str]] = []
        sel_set = set(selected)
        if not from_exts or sel_set.intersection(SUPPORTED_IMAGE_CONVERT_EXTS):
            many_to_one.append({"sources": "Görseller (*.jpg, *.png, ...)", "target": ".pdf", "route": "Çoklu Görsel -> Tek PDF Albüm"})
        if not from_exts or ".pdf" in sel_set:
            many_to_one.append({"sources": "PDF (*.pdf)", "target": ".pdf", "route": "Çoklu PDF -> Tek PDF Birleştirme"})

        flags: Dict[str, List[str]] = {
            "Toplu & Çakışma": ["--output/-o", "--to/-t", "--from/-f", "--recursive/-r", "--on-conflict rename|skip|overwrite", "--dry-run", "--workers/-w"],
            "PDF": ["--pages", "--dpi", "--ocr", "--ocr-auto", "--ocr-lang"],
            "Görsel": ["--quality", "--resize WxH", "--fit-page a4|original"],
            "JSON & Tablo": ["--pretty", "--minify", "--repair", "--indent", "--sort-keys", "--json-path", "--table-index"],
            "KVKK": ["--kvkk-mask/--redact", "--redact-no-labels", "--redact-custom"],
            "Çıktı & Rapor": ["--quiet/-q", "--verbose/-v", "--json-report [dosya]", "--list-formats"],
        }
        return {
            "direct": direct,
            "chained": chained,
            "many_to_one": many_to_one,
            "flags": flags,
            "unknown_sources": unknown_sources,
        }

    def resolve_route(
        self,
        src_ext: str,
        dst_ext: str,
        options: Optional[ConvertOptions] = None,
        max_hops: int = 2,
    ) -> Optional[ConversionRoute]:
        """Kaynak ve hedef uzantı arasında doğrudan veya BFS tabanlı en kısa dönüşüm rotasını çözer."""
        s = normalize_ext(src_ext)
        d = normalize_ext(dst_ext)
        if not s or not d:
            return None

        # Faz 4 hazırlığı: DOCX + --kvkk-mask -> PDF için DOCX -> UDF -> PDF zinciri
        if s == ".docx" and d == ".pdf" and options and getattr(options, "kvkk_mask", False):
            if self.get_entry(".docx", ".udf") and self.get_entry(".udf", ".pdf"):
                steps = ((".docx", ".udf"), (".udf", ".pdf"))
                return ConversionRoute(
                    src_ext=s, dst_ext=d, steps=steps, is_multi_output=False, description="DOCX -> UDF -> PDF (KVKK)"
                )

        direct = self.get_entry(s, d)
        if direct is not None:
            return ConversionRoute(
                src_ext=s,
                dst_ext=d,
                steps=((s, d),),
                is_multi_output=direct.is_multi_output,
                description=_describe_direct_route(s, d, options),
            )

        if max_hops < 2:
            return None

        # BFS en kısa yol araması (yalnızca güvenli ara adımlarla)
        queue: deque = deque([(s, ())])
        visited = {s}
        while queue:
            cur, path = queue.popleft()
            if len(path) >= max_hops:
                continue
            for nxt in sorted(nd for rs, nd in self._entries if rs == cur and nd != cur):
                # Görsel kaynaklı zincirde anlamsız IMG -> PDF -> TXT yerine IMG -> [OCR] -> TXT -> MD seç
                if s in SUPPORTED_IMAGE_CONVERT_EXTS and cur == s and nxt == ".pdf" and d != ".pdf":
                    continue
                new_path = path + ((cur, nxt),)
                if nxt == d:
                    last_entry = self.get_entry(cur, nxt)
                    return ConversionRoute(
                        src_ext=s,
                        dst_ext=d,
                        steps=new_path,
                        is_multi_output=bool(last_entry and last_entry.is_multi_output),
                        description=_describe_multi_route(new_path, options),
                    )
                if nxt in _SAFE_CHAIN_INTERMEDIATES and nxt not in visited:
                    visited.add(nxt)
                    queue.append((nxt, new_path))
        return None

    def describe_unsupported_error(self, src_ext: str, dst_ext: str) -> str:
        """Desteklenmeyen dönüşüm çifti için geçerli hedef veya kaynak önerili Türkçe hata mesajı üretir."""
        s = normalize_ext(src_ext) or str(src_ext)
        d = normalize_ext(dst_ext) or str(dst_ext)
        targets = self.get_supported_targets(s, include_chained=True)
        if targets:
            return f"Desteklenmeyen dönüşüm: {s} -> {d}. '{s}' için desteklenen hedefler: {', '.join(targets)}"
        sources = self.get_supported_sources()
        return f"Tanınmayan kaynak uzantı: {s}. Desteklenen kaynak türler: {', '.join(sources)}"

    def convert_with_route(
        self,
        src_path: str,
        dest_path: str,
        route: ConversionRoute,
        options: Optional[ConvertOptions] = None,
    ) -> ConversionResult:
        """Çözümlenmiş tek veya çok adımlı dönüşüm rotasını geçici ara klasör temizliğiyle yürütür."""
        opts = options or ConvertOptions()
        t0 = time.perf_counter()
        if len(route.steps) == 1:
            s_ext, d_ext = route.steps[0]
            entry = self.get_entry(s_ext, d_ext)
            if entry is None:
                return ConversionResult(
                    ok=False, sources=(src_path,), status="unsupported", error=self.describe_unsupported_error(s_ext, d_ext)
                )
            try:
                res = entry.handler(src_path, dest_path, opts)
                if route.description:
                    res.route_desc = route.description
            except Exception as exc:
                res = ConversionResult(
                    ok=False,
                    sources=(src_path,),
                    status="failed",
                    route_desc=route.description,
                    error=f"Dönüşüm sırasında beklenmeyen hata: {exc}",
                )
            res.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return res

        # Çok adımlı (multi-hop) zincirleme çalıştırma
        with tempfile.TemporaryDirectory(prefix="ib_pipe_") as tmp_dir:
            cur_src = src_path
            for idx, (s_ext, d_ext) in enumerate(route.steps):
                entry = self.get_entry(s_ext, d_ext)
                if entry is None:
                    return ConversionResult(
                        ok=False,
                        sources=(src_path,),
                        status="unsupported",
                        route_desc=route.description,
                        error=self.describe_unsupported_error(s_ext, d_ext),
                    )
                is_last = idx == len(route.steps) - 1
                step_dest = dest_path if is_last else os.path.join(tmp_dir, f"step_{idx}{d_ext}")
                try:
                    step_res = entry.handler(cur_src, step_dest, opts)
                except Exception as exc:
                    step_res = ConversionResult(
                        ok=False,
                        sources=(src_path,),
                        status="failed",
                        route_desc=route.description,
                        error=f"Zincirleme adım hatası ({s_ext} -> {d_ext}): {exc}",
                    )
                if not step_res.ok:
                    step_res.sources = (os.path.abspath(src_path),)
                    step_res.route_desc = route.description
                    step_res.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return step_res
                if is_last:
                    step_res.sources = (os.path.abspath(src_path),)
                    step_res.route_desc = route.description
                    step_res.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return step_res
                cur_src = step_res.outputs[0] if step_res.outputs else step_dest
        return ConversionResult(
            ok=False, sources=(src_path,), status="failed", route_desc=route.description, error="Boş dönüşüm rotası."
        )

    def convert_single(
        self,
        src_path: str,
        dest_path: str,
        options: Optional[ConvertOptions] = None,
    ) -> ConversionResult:
        """Kaynak ve hedef uzantılarına göre en uygun rotayı (doğrudan veya zincirli) çözüp çalıştırır."""
        opts = options or ConvertOptions()
        src_ext = normalize_ext(src_path)
        dst_ext = normalize_ext(dest_path)
        route = self.resolve_route(src_ext, dst_ext, options=opts)
        if route is None:
            return ConversionResult(
                ok=False,
                sources=(src_path,),
                status="unsupported",
                error=self.describe_unsupported_error(src_ext, dst_ext),
            )
        return self.convert_with_route(src_path, dest_path, route, options=opts)


def build_default_registry() -> ConverterRegistry:
    """Projenin tüm doğrudan ve ara adım dönüştürücüleriyle dolu varsayılan kayıt defterini üretir."""
    reg = ConverterRegistry()

    # DOCX
    reg.register([".docx"], [".pdf"], handle_docx_to_pdf, "Word -> Aranabilir A4 PDF (Word gerektirmez)")
    reg.register([".docx"], [".udf"], handle_docx_to_udf, "Word -> UDF (.udf)")
    reg.register([".docx"], [".html", ".htm"], handle_docx_to_html, "Word -> Çevrimdışı HTML")
    reg.register([".docx"], [".md"], handle_docx_to_md, "Word -> Markdown")
    reg.register([".docx"], [".txt"], handle_docx_to_txt, "Word -> Düz Metin")
    reg.register([".docx"], [".csv"], handle_docx_to_csv, "Word Tabloları -> CSV", is_multi_output=True)

    # UDF (.udf)
    reg.register([".udf"], [".pdf"], handle_udf_to_pdf, "UDF -> Aranabilir A4 PDF")
    reg.register([".udf"], [".docx"], handle_udf_to_docx, "UDF -> Word (.docx)")
    reg.register([".udf"], [".html", ".htm"], handle_udf_to_html, "UDF -> Baskı HTML")
    reg.register([".udf"], [".md"], handle_udf_to_md, "UDF -> Markdown")
    reg.register([".udf"], [".txt"], handle_udf_to_txt, "UDF -> Düz Metin")
    reg.register([".udf"], [".csv"], handle_udf_to_csv, "UDF Tabloları -> CSV", is_multi_output=True)

    # PDF
    reg.register([".pdf"], [".txt"], handle_pdf_to_txt, "PDF -> Düz Metin")
    reg.register([".pdf"], [".md"], handle_pdf_to_md, "PDF -> Markdown")
    reg.register([".pdf"], [".png", ".jpg", ".jpeg"], handle_pdf_to_images, "PDF Sayfaları -> Görsel", is_multi_output=True)
    reg.register([".pdf"], [".csv"], handle_pdf_to_csv, "PDF Tabloları -> CSV", is_multi_output=True)
    reg.register([".pdf"], [".pdf"], handle_pdf_to_pdf, "PDF Sayfa Bölme / KVKK Fiziksel Maskeleme")

    # Markdown
    reg.register([".md", ".markdown"], [".pdf"], handle_md_to_pdf, "Markdown -> Açık Tema A4 PDF")
    reg.register([".md", ".markdown"], [".html", ".htm"], handle_md_to_html, "Markdown -> HTML5")
    reg.register([".md", ".markdown"], [".txt"], handle_md_to_txt, "Markdown -> Düz Metin")

    # HTML
    reg.register([".html", ".htm"], [".pdf"], handle_html_to_pdf, "HTML -> Açık Tema A4 PDF")
    reg.register([".html", ".htm"], [".txt"], handle_html_to_txt, "HTML -> Düz Metin")

    # TXT -> MD (OCR ve düz metin zincirleri için ara hedef)
    reg.register([".txt"], [".md"], handle_txt_to_md, "Düz Metin -> Markdown")

    # JSON / JSONL / NDJSON
    json_exts = [".json", ".jsonl", ".ndjson"]
    reg.register(json_exts, [".csv"], handle_json_to_csv, "JSON Nesne Dizisi -> CSV")
    reg.register(json_exts, [".json"], handle_json_to_json, "JSON Biçimlendirme / Onarım / Sıkıştırma")

    # Görseller
    img_exts = sorted(SUPPORTED_IMAGE_CONVERT_EXTS)
    reg.register(img_exts, img_exts, handle_image_to_image, "Görsel Biçim Dönüşümü")
    reg.register(img_exts, [".pdf"], handle_image_to_pdf, "Görsel -> A4 PDF")
    reg.register(img_exts, [".txt"], handle_image_to_txt, "Görsel -> OCR Metin (.txt)")

    return reg


_DEFAULT_REGISTRY: Optional[ConverterRegistry] = None


def get_default_registry() -> ConverterRegistry:
    """Tekil varsayılan ConverterRegistry örneğini döndürür."""
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = build_default_registry()
    return _DEFAULT_REGISTRY
