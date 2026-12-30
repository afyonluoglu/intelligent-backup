"""PDF okuyucu (PdfViewerDialog) için tıklanabilir iç/dış bağlantılar ve gezinti geçmişi (Alt+←/→) Mixin'i."""

import tkinter as tk
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse
import webbrowser

_ALLOWED_URI_SCHEMES = frozenset({"http", "https", "mailto"})
_MAX_NAV_HISTORY = 60


def is_safe_pdf_external_uri(uri: str) -> bool:
    """Harici PDF bağlantısının yalnızca güvenli http, https veya mailto şeması içerdiğini doğrular."""
    raw = str(uri or "").strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\x00")):
        return False
    try:
        parsed = urlparse(raw)
    except ValueError:
        return False
    scheme = (parsed.scheme or "").lower()
    if scheme not in _ALLOWED_URI_SCHEMES:
        return False
    if scheme in ("http", "https") and not (parsed.netloc or "").strip():
        return False
    return True


def find_pdf_link_at_point(
    links: Sequence[Dict[str, Any]], pt: Tuple[float, float], tol: float = 1.5
) -> Optional[Dict[str, Any]]:
    """Verilen PDF punto koordinatının içine düştüğü ilk bağlantıyı döndürür."""
    px, py = float(pt[0]), float(pt[1])
    for link in links:
        rect = link.get("rect")
        if not rect or len(rect) < 4:
            continue
        x0, y0, x1, y1 = (float(v) for v in rect[:4])
        if (x0 - tol) <= px <= (x1 + tol) and (y0 - tol) <= py <= (y1 + tol):
            return link
    return None


class PdfLinksMixin:
    """PdfViewerDialog için tıklanabilir iç/dış bağlantı açma, hover önizleme ve Alt+←/→ geçmiş desteği."""

    def _init_pdf_links_state(self) -> None:
        """Bağlantı gezinti geçmişi yığınlarını ve hover durumunu başlatır."""
        self._nav_back_stack: List[Tuple[int, float]] = []
        self._nav_forward_stack: List[Tuple[int, float]] = []
        self._hovered_link: Optional[Dict[str, Any]] = None

    def _bind_pdf_link_events(self) -> None:
        """Alt+←/→ gezinti geçmişi kısayollarını ve tuval link hover olayını bağlar."""
        self.bind("<Alt-Left>", lambda _e: (self.navigate_back(), "break")[1])
        self.bind("<Alt-Right>", lambda _e: (self.navigate_forward(), "break")[1])
        if getattr(self, "pdf_canvas", None) is not None:
            self.pdf_canvas.bind("<Motion>", self._on_canvas_motion_link, add="+")

    def _refresh_nav_history_buttons(self) -> None:
        """Gezinti geçmişi yığınlarına göre Geri (Alt+←) ve İleri (Alt+→) düğmelerini günceller."""
        back_btn = getattr(self, "nav_back_btn", None)
        fwd_btn = getattr(self, "nav_fwd_btn", None)
        if back_btn is not None:
            back_btn.configure(state="normal" if self._nav_back_stack else "disabled")
        if fwd_btn is not None:
            fwd_btn.configure(state="normal" if self._nav_forward_stack else "disabled")

    def _current_nav_state(self) -> Tuple[int, float]:
        """Geçerli sayfa ve dikey kaydırma kesrini gezinti geçmişi kaydı olarak döndürür."""
        try:
            y_frac = float(self.pdf_canvas.yview()[0])
        except Exception:
            y_frac = 0.0
        return (int(self._current_page), y_frac)

    def _push_nav_history(self) -> None:
        """Mevcut konumu geri geçmişine ekler ve ileri geçmişini sıfırlar."""
        self._nav_back_stack.append(self._current_nav_state())
        if len(self._nav_back_stack) > _MAX_NAV_HISTORY:
            self._nav_back_stack.pop(0)
        self._nav_forward_stack.clear()
        self._refresh_nav_history_buttons()

    def _restore_nav_state(self, state: Tuple[int, float]) -> None:
        """Kaydedilmiş (page_index, y_frac) konumuna geri yükleme yapar."""
        page_idx, y_frac = state
        target = max(0, min(max(0, self._page_count - 1), int(page_idx)))
        if self._layout_mode == "continuous":
            self._current_page = target
            self.pdf_canvas.yview_moveto(max(0.0, min(1.0, float(y_frac))))
            self._render_visible_pages()
        else:
            self.go_to_page(target + 1)

    def navigate_back(self) -> bool:
        """Gezinti geçmişinde bir önceki konuma (Alt+←) döner."""
        if not self._nav_back_stack:
            return False
        self._nav_forward_stack.append(self._current_nav_state())
        prev_state = self._nav_back_stack.pop()
        self._restore_nav_state(prev_state)
        self._refresh_nav_history_buttons()
        return True

    def navigate_forward(self) -> bool:
        """Gezinti geçmişinde bir sonraki konuma (Alt+→) ilerler."""
        if not self._nav_forward_stack:
            return False
        self._nav_back_stack.append(self._current_nav_state())
        next_state = self._nav_forward_stack.pop()
        self._restore_nav_state(next_state)
        self._refresh_nav_history_buttons()
        return True

    def _get_link_at_canvas_xy(self, cx: float, cy: float) -> Optional[Dict[str, Any]]:
        """Tuval koordinatının denk geldiği PDF bağlantısını (varsa) döndürür."""
        if self._engine is None:
            return None
        slot = self._find_slot_at_canvas_xy(cx, cy)
        if slot is None:
            return None
        pt = self._canvas_xy_to_page_pt(slot, cx, cy)
        links = self._engine.get_page_links(slot[0])
        return find_pdf_link_at_point(links, pt) if links else None

    def _on_canvas_motion_link(self, event) -> None:
        """Fare imleci bir PDF bağlantısı üzerindeyken el imleci ve durum çubuğu önizlemesi gösterir."""
        if getattr(self, "_tool_mode", "select") != "select" or getattr(self, "_temp_pan_active", False):
            return
        if getattr(self, "_drag_page_idx", None) is not None:
            return
        cx = float(self.pdf_canvas.canvasx(event.x))
        cy = float(self.pdf_canvas.canvasy(event.y))
        link = self._get_link_at_canvas_xy(cx, cy)
        if link is not None:
            self._hovered_link = link
            try:
                self.pdf_canvas.configure(cursor="hand2")
            except tk.TclError:
                pass
            if getattr(self, "status_lbl", None) is not None:
                kind = link.get("kind")
                if kind == "uri":
                    self.status_lbl.configure(text=f"🌐 Bağlantı: {link.get('uri', '')[:96]}")
                elif kind == "goto":
                    self.status_lbl.configure(text=f"🔗 Sayfa {int(link.get('target_page', -1)) + 1} bağlantısı")
                elif kind == "named":
                    self.status_lbl.configure(text=f"🔗 Hedef: {link.get('name', '')}")
        elif self._hovered_link is not None:
            self._hovered_link = None
            try:
                self.pdf_canvas.configure(cursor="xterm")
            except tk.TclError:
                pass

    def _try_activate_link_at_canvas_xy(self, cx: float, cy: float) -> bool:
        """Kısa tıklanan noktada bağlantı varsa güvenli biçimde etkinleştirir."""
        link = self._get_link_at_canvas_xy(cx, cy)
        return self._activate_pdf_link(link) if link is not None else False

    def _activate_pdf_link(self, link: Dict[str, Any]) -> bool:
        """İç (goto/named) bağlantıya geçmiş kaydederek atlar; dış bağlantıyı şema denetimiyle açar."""
        kind = str(link.get("kind") or "")
        if kind == "goto":
            target_page = int(link.get("target_page", -1))
            if not (0 <= target_page < self._page_count):
                return False
            self._push_nav_history()
            self._scroll_canvas_to_page_y(target_page, float(link.get("target_y", 0.0) or 0.0))
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text=f"🔗 Sayfa {target_page + 1}'e atlandı (Geri: Alt+←).")
            return True
        if kind == "named":
            name = str(link.get("name") or "")
            if name == "FirstPage":
                self._push_nav_history()
                self.go_to_page(1)
                return True
            if name == "LastPage":
                self._push_nav_history()
                self.go_to_page(self._page_count)
                return True
            if name == "NextPage":
                self._push_nav_history()
                self.next_page()
                return True
            if name == "PrevPage":
                self._push_nav_history()
                self.prev_page()
                return True
            return False
        if kind == "uri":
            uri = str(link.get("uri") or "").strip()
            if not is_safe_pdf_external_uri(uri):
                if getattr(self, "status_lbl", None) is not None:
                    self.status_lbl.configure(text=f"⚠️ Güvenli olmayan bağlantı engellendi: {uri[:64]}")
                return False
            try:
                webbrowser.open(uri)
                if getattr(self, "status_lbl", None) is not None:
                    self.status_lbl.configure(text=f"🌐 Bağlantı açıldı: {uri[:72]}")
                return True
            except Exception as exc:
                if getattr(self, "status_lbl", None) is not None:
                    self.status_lbl.configure(text=f"⚠️ Bağlantı açılamadı: {exc}")
                return False
        return False

    def copy_link_uri(self, uri: str) -> bool:
        """Harici bağlantı adresini sistem panosuna kopyalar."""
        cleaned = str(uri or "").strip()
        if not cleaned:
            return False
        try:
            self.clipboard_clear()
            self.clipboard_append(cleaned)
            self.update_idletasks()
            if getattr(self, "status_lbl", None) is not None:
                self.status_lbl.configure(text="📋 Bağlantı adresi panoya kopyalandı.")
            return True
        except tk.TclError:
            return False
