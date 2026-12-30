"""Ana Ekran Ön İzleme ve Geniş Ön İzleme panelleri için gömülü Edge WebView2 HTML önizleme yardımcısı."""

import os
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from ib_editor.ib_html_embedded_webview import EmbeddedWebViewHost
from ib_editor.ib_html_preview_engine import HtmlPreviewEngine, prepare_preview_html


def _read_html_file(file_path: str) -> str:
    """Yerel HTML dosyasını UTF-8 / cp1254 yedeğiyle okur."""
    try:
        with open(file_path, "r", encoding="utf-8") as fh:
            return fh.read()
    except UnicodeDecodeError:
        with open(file_path, "r", encoding="cp1254", errors="replace") as fh:
            return fh.read()


def cleanup_html_preview_state(renderer) -> None:
    """Aktif HTML önizleme WebView2 sürecini ve geçici dosyasını güvenli biçimde temizler."""
    host = getattr(renderer, "_html_preview_host", None)
    renderer._html_preview_host = None
    if host is not None:
        try:
            host.close()
        except Exception:
            pass
    engine = getattr(renderer, "_html_preview_engine", None)
    renderer._html_preview_engine = None
    if engine is not None:
        try:
            engine.cleanup()
        except Exception:
            pass


def render_html_preview(renderer, file_path: str, item_data=None, full_view_callback=None, req_id=None) -> None:
    """HTML dosyasını gömülü Edge WebView2 (veya CSS değişken çözücülü tkinterweb yedeği) ile çizer."""
    if not renderer.is_active(req_id):
        return
    renderer.clear_container()

    source = _read_html_file(file_path)
    base_dir = os.path.dirname(os.path.abspath(file_path)) if file_path else ""
    engine = HtmlPreviewEngine(base_dir=base_dir)
    renderer._html_preview_engine = engine
    js_state = {"allowed": False}

    header = ctk.CTkFrame(renderer.container, fg_color="transparent", height=32)
    header.pack(fill="x", padx=6, pady=(4, 2))
    name = os.path.basename(file_path) if file_path else "HTML Önizleme"
    ctk.CTkLabel(header, text=f"🌐 {name}", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(side="left", padx=4)
    if callable(full_view_callback):
        ctk.CTkButton(
            header,
            text="Tamamını Göster",
            width=124,
            height=26,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=full_view_callback,
        ).pack(side="right", padx=2)

    js_banner = ctk.CTkFrame(renderer.container, fg_color="#92400e", corner_radius=6)
    js_btn = ctk.CTkButton(
        js_banner,
        text="",
        fg_color="transparent",
        hover_color="#b45309",
        text_color="#fef3c7",
        anchor="w",
        font=ctk.CTkFont(size=11, weight="bold"),
    )
    js_btn.pack(fill="x", padx=6, pady=3)

    view_frame = tk.Frame(renderer.container, bg="#111827")
    view_frame.pack(fill="both", expand=True, padx=4, pady=(2, 4))

    fallback_state = {"html_frame": None, "active": False}

    def _update_banner(js_info: dict) -> None:
        if not js_info.get("has_js"):
            js_banner.pack_forget()
            return
        if js_state["allowed"]:
            js_banner.configure(fg_color="#14532d")
            js_btn.configure(
                hover_color="#166534",
                text_color="#dcfce7",
                text=f"🟢 JavaScript onaylandı ({js_info.get('summary', '')}) — Kapatmak için tıklayın.",
            )
        else:
            js_banner.configure(fg_color="#92400e")
            js_btn.configure(
                hover_color="#b45309",
                text_color="#fef3c7",
                text=f"⚠️ JavaScript algılandı ({js_info.get('summary', '')}) — Güvenlik için kapalı. Açmak için tıklayın.",
            )
        if js_banner.winfo_manager() != "pack":
            js_banner.pack(fill="x", padx=6, pady=(2, 2), before=view_frame)

    def _activate_fallback() -> None:
        if fallback_state["active"] or not view_frame.winfo_exists():
            return
        fallback_state["active"] = True
        if HtmlPreviewEngine.is_tkinterweb_available():
            try:
                from tkinterweb import HtmlFrame
                hf = HtmlFrame(view_frame, messages_enabled=False)
                hf.pack(fill="both", expand=True)
                fallback_state["html_frame"] = hf
            except Exception:
                fallback_state["html_frame"] = None
        if fallback_state["html_frame"] is None:
            ctk.CTkLabel(
                view_frame,
                text="HTML önizleme yüklenemedi; 'Tamamını Göster' ile açabilirsiniz.",
                text_color="#94a3b8",
            ).pack(expand=True)
        _render_current()

    def _render_current() -> None:
        if not view_frame.winfo_exists():
            return
        preview_path = engine.write_preview_file(source, js_allowed=js_state["allowed"])
        _update_banner(engine.last_js_info)
        host = getattr(renderer, "_html_preview_host", None)
        if host is not None and not fallback_state["active"]:
            host.load_file(preview_path)
        elif fallback_state["html_frame"] is not None:
            rendered, _info = prepare_preview_html(source, js_allowed=js_state["allowed"], resolve_vars=True)
            try:
                fallback_state["html_frame"].load_html(rendered)
            except Exception:
                pass

    def _on_js_click() -> None:
        if js_state["allowed"]:
            js_state["allowed"] = False
        else:
            if not messagebox.askyesno(
                "JavaScript İzni Onayı",
                "Bu HTML dosyasındaki JavaScript kodu çalıştırılsın mı?\n\nYalnızca güvendiğiniz dosyalarda onaylayın.",
                parent=renderer.owner,
            ):
                return
            js_state["allowed"] = True
        _render_current()

    js_btn.configure(command=_on_js_click)

    if EmbeddedWebViewHost.is_supported():
        renderer._html_preview_host = EmbeddedWebViewHost(view_frame, on_fallback=_activate_fallback)
        _render_current()
    else:
        _activate_fallback()
