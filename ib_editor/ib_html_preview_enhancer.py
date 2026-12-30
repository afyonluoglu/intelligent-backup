"""HTML Editör Faz 3 önizleme zenginleştiricisi: responsive boyut, tema simülasyonu, Click-to-Source ve JS konsol köprüsü."""

import re
from typing import Dict, Optional

DEVICE_VIEWPORT_PRESETS: Dict[str, Optional[int]] = {
    "Tam": None,
    "Masaüstü (1440px)": 1440,
    "Laptop (1280px)": 1280,
    "Tablet (768px)": 768,
    "Mobil (375px)": 375,
}

_DATA_THEME_ATTR_RE = re.compile(r"(<html\b[^>]*?)\sdata-theme=[\"'][^\"']*[\"']", re.IGNORECASE)
_HTML_OPEN_RE = re.compile(r"(<html\b)([^>]*>)", re.IGNORECASE)
_BODY_OPEN_RE = re.compile(r"<body\b[^>]*>", re.IGNORECASE)
_HEAD_CLOSE_RE = re.compile(r"</head\s*>", re.IGNORECASE)
_LINE_TAG_RE = re.compile(r"<(h[1-6]|p|div|section|article|header|footer|nav|table|tr|td|th|ul|ol|li|button|a|form|img)\b", re.IGNORECASE)

_CONSOLE_BRIDGE_SCRIPT = """<script data-ib-internal="console">
(function() {
  function _send(level, msg) {
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.report_console) {
        window.pywebview.api.report_console(String(level), String(msg));
      }
    } catch (e) {}
  }
  var origErr = console.error;
  var origWarn = console.warn;
  console.error = function() { _send("error", Array.prototype.join.call(arguments, " ")); if (origErr) origErr.apply(console, arguments); };
  console.warn = function() { _send("warn", Array.prototype.join.call(arguments, " ")); if (origWarn) origWarn.apply(console, arguments); };
  window.addEventListener("error", function(ev) {
    _send("error", (ev.message || "Hata") + (ev.lineno ? " (satır " + ev.lineno + ")" : ""));
  });
})();
</script>"""

_CLICK_TO_SOURCE_SCRIPT = """<script data-ib-internal="click">
(function() {
  var lastHover = null;
  document.addEventListener("mouseover", function(ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest("[data-ib-line]") : null;
    if (lastHover && lastHover !== el) { lastHover.style.outline = ""; lastHover = null; }
    if (el) { el.style.outline = "1px dashed #38bdf8"; lastHover = el; }
  }, true);
  document.addEventListener("mouseout", function(ev) {
    if (lastHover && ev.target === lastHover) { lastHover.style.outline = ""; lastHover = null; }
  }, true);
  document.addEventListener("click", function(ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest("[data-ib-line]") : null;
    if (!el) return;
    el.style.outline = "2px solid #f59e0b";
    setTimeout(function() { if (el) el.style.outline = ""; }, 650);
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.report_click_line) {
        window.pywebview.api.report_click_line(parseInt(el.getAttribute("data-ib-line"), 10) || 1);
      }
    } catch (e) {}
  }, true);
})();
</script>"""


def apply_preview_theme_simulation(html_source: str, sim_theme: str) -> str:
    """Önizleme HTML'ine 'dark' veya 'light' tema simülasyonu (data-theme + color-scheme) uygular."""
    mode = str(sim_theme or "auto").strip().lower()
    if mode not in ("dark", "light"):
        return str(html_source or "")
    text = str(html_source or "")
    if _DATA_THEME_ATTR_RE.search(text):
        text = _DATA_THEME_ATTR_RE.sub(rf'\1 data-theme="{mode}"', text, count=1)
    elif _HTML_OPEN_RE.search(text):
        text = _HTML_OPEN_RE.sub(rf'\1 data-theme="{mode}"\2', text, count=1)
    cs_style = f'<style data-ib-internal="theme">:root {{ color-scheme: {mode}; }}</style>'
    if _HEAD_CLOSE_RE.search(text):
        text = _HEAD_CLOSE_RE.sub(cs_style + "</head>", text, count=1)
    else:
        text = cs_style + text
    return text


def apply_responsive_viewport_style(html_source: str, width_px: Optional[int]) -> str:
    """Önizleme gövdesine cihaz genişliği sınırı uygular (None ise tam genişlik bırakır)."""
    text = str(html_source or "")
    if not width_px or int(width_px) <= 0:
        return text
    w = int(width_px)
    vp_style = (
        f'<style data-ib-internal="viewport">'
        f'html {{ background: #0b1120 !important; }}'
        f'body {{ max-width: {w}px !important; margin: 0 auto !important; '
        f'box-shadow: 0 0 0 1px #334155, 0 16px 40px rgba(0,0,0,0.45) !important; min-height: 100vh; }}'
        f'</style>'
    )
    if _HEAD_CLOSE_RE.search(text):
        return _HEAD_CLOSE_RE.sub(vp_style + "</head>", text, count=1)
    return vp_style + text


def inject_click_to_source_attributes(html_source: str) -> str:
    """Önizleme kopyasındaki blok etiketlerine data-ib-line satır numarası özniteliklerini ekler."""
    lines = str(html_source or "").splitlines(keepends=True)
    out = []
    in_raw = False
    for line_no, line in enumerate(lines, start=1):
        low = line.lower()
        if "<script" in low or "<style" in low:
            in_raw = True
        if not in_raw:
            line = _LINE_TAG_RE.sub(lambda m, ln=line_no: f'{m.group(0)} data-ib-line="{ln}"', line)
        if "</script" in low or "</style" in low:
            in_raw = False
        out.append(line)
    return "".join(out)


def enhance_preview_html(
    html_source: str,
    *,
    viewport_width: Optional[int] = None,
    sim_theme: str = "auto",
    enable_console_bridge: bool = False,
    enable_click_to_source: bool = False,
) -> str:
    """Hazırlanmış önizleme HTML'ine cihaz genişliği, tema simülasyonu ve WebView2 köprülerini ekler."""
    text = apply_preview_theme_simulation(html_source, sim_theme)
    text = apply_responsive_viewport_style(text, viewport_width)
    if enable_click_to_source:
        text = inject_click_to_source_attributes(text)
    if enable_console_bridge:
        if _BODY_OPEN_RE.search(text):
            text = _BODY_OPEN_RE.sub(lambda m: m.group(0) + _CONSOLE_BRIDGE_SCRIPT, text, count=1)
        else:
            text = _CONSOLE_BRIDGE_SCRIPT + text
    if enable_click_to_source:
        text = text + _CLICK_TO_SOURCE_SCRIPT
    return text


def compute_scroll_ratio(first_visible: float, last_visible: float) -> float:
    """Tkinter Text yview aralığından 0.0–1.0 arasında kaydırma oranını hesaplar."""
    span = max(0.0, 1.0 - max(0.0, float(last_visible) - float(first_visible)))
    if span <= 0.0001:
        return 0.0
    return max(0.0, min(1.0, float(first_visible) / span))
