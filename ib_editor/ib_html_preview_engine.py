"""HTML Editör için Seçenek A (pywebview / Edge WebView2) canlı önizleme, opsiyonel tkinterweb ve JS güvenlik motoru."""

import os
import subprocess
import sys
import tempfile
import webbrowser
from typing import Any, Dict, Optional, Tuple

from ib_editor.ib_html_css_parser import resolve_css_variables
from ib_editor.ib_html_dom_parser import detect_javascript, strip_javascript_for_safe_preview


def prepare_preview_html(source: str, js_allowed: bool = False, resolve_vars: bool = False) -> Tuple[str, Dict[str, Any]]:
    """Önizleme HTML içeriğini JS güvenlik kuralına göre hazırlar ve algılama bilgisini döndürür."""
    js_info = detect_javascript(source)
    if js_info["has_js"] and not js_allowed:
        rendered = strip_javascript_for_safe_preview(source)
    else:
        rendered = str(source or "")
    if resolve_vars:
        rendered = resolve_css_variables(rendered)
    return rendered, js_info


class HtmlPreviewEngine:
    """Geçici HTML dosyası, Edge WebView2 (pywebview) yan penceresi ve opsiyonel gömülü tkinterweb yöneticisi."""

    def __init__(self, base_dir: str = "") -> None:
        """Önizleme motorunu geçici dosya ve süreç referanslarıyla başlatır."""
        self.base_dir = str(base_dir or "").strip()
        self._temp_file_path: str = ""
        self._webview_proc: Optional[subprocess.Popen] = None
        self._last_js_info: Dict[str, Any] = {"has_js": False, "count": 0, "reasons": [], "summary": ""}

    @staticmethod
    def is_pywebview_available() -> bool:
        """Ortamda pywebview paketinin import edilebilir olup olmadığını döndürür."""
        try:
            import webview  # noqa: F401
            return True
        except Exception:
            return False

    @staticmethod
    def is_tkinterweb_available() -> bool:
        """Ortamda tkinterweb paketinin import edilebilir olup olmadığını döndürür."""
        try:
            import tkinterweb  # noqa: F401
            return True
        except Exception:
            return False

    @property
    def last_js_info(self) -> Dict[str, Any]:
        """Son hazırlanan HTML içeriğine ait JavaScript algılama özetini döndürür."""
        return dict(self._last_js_info)

    def _ensure_temp_file(self) -> str:
        """Canlı önizleme için tekil geçici HTML dosyası yolunu hazırlar."""
        if self._temp_file_path and os.path.isdir(os.path.dirname(self._temp_file_path)):
            return self._temp_file_path
        fd, path = tempfile.mkstemp(prefix="ib_html_preview_", suffix=".html")
        os.close(fd)
        self._temp_file_path = path
        return path

    def write_preview_file(self, source: str, js_allowed: bool = False) -> str:
        """HTML içeriğini JS güvenlik süzgecinden geçirip geçici dosyaya yazar ve dosya yolunu döndürür."""
        rendered, js_info = prepare_preview_html(source, js_allowed=js_allowed)
        self._last_js_info = js_info

        # Yerel görsel/CSS yollarının çalışması için <base href="..."> enjekte et
        if self.base_dir and os.path.isdir(self.base_dir) and "<base " not in rendered.lower():
            base_url = "file:///" + os.path.abspath(self.base_dir).replace("\\", "/").rstrip("/") + "/"
            base_tag = f'<base href="{base_url}">'
            lower = rendered.lower()
            head_idx = lower.find("<head>")
            if head_idx != -1:
                rendered = rendered[: head_idx + 6] + base_tag + rendered[head_idx + 6 :]
            elif "<html" in lower:
                gt = lower.find(">", lower.find("<html"))
                if gt != -1:
                    rendered = rendered[: gt + 1] + f"<head>{base_tag}</head>" + rendered[gt + 1 :]
            else:
                rendered = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{base_tag}</head><body>{rendered}</body></html>"

        path = self._ensure_temp_file()
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        return path

    def open_in_webview(self, source: str, title: str = "HTML Önizleme (Edge WebView2)", js_allowed: bool = False) -> bool:
        """Seçenek A: pywebview (Edge WebView2) penceresinde canlı HTML önizlemeyi başlatır."""
        path = self.write_preview_file(source, js_allowed=js_allowed)
        if not self.is_pywebview_available():
            return False

        self.close_webview()
        url = "file:///" + os.path.abspath(path).replace("\\", "/")
        runner = (
            "import sys, webview; "
            "w = webview.create_window(sys.argv[1], sys.argv[2], width=1100, height=760); "
            "webview.start()"
        )
        try:
            self._webview_proc = subprocess.Popen(
                [sys.executable, "-c", runner, title, url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:
            self._webview_proc = None
            return False

    def is_webview_running(self) -> bool:
        """Yan süreçteki Edge WebView2 önizleme penceresinin hâlâ açık olup olmadığını döndürür."""
        return self._webview_proc is not None and self._webview_proc.poll() is None

    def close_webview(self) -> None:
        """Açık yan Edge WebView2 önizleme sürecini güvenli biçimde kapatır."""
        proc = self._webview_proc
        self._webview_proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    def open_in_external_browser(self, source: str, js_allowed: bool = False) -> str:
        """Hazırlanan HTML önizlemesini sistemin varsayılan tarayıcısında açar."""
        path = self.write_preview_file(source, js_allowed=js_allowed)
        url = "file:///" + os.path.abspath(path).replace("\\", "/")
        webbrowser.open(url)
        return path

    def cleanup(self) -> None:
        """Önizleme sürecini kapatır ve oluşturulan geçici HTML dosyasını temizler."""
        self.close_webview()
        if self._temp_file_path and os.path.isfile(self._temp_file_path):
            try:
                os.remove(self._temp_file_path)
            except OSError:
                pass
        self._temp_file_path = ""
