"""Görsel İnceleyici için Türkçe aramalı OCR metin sonuç penceresi yardımcısı."""

import os
import tkinter as tk
from tkinter import filedialog
from typing import Any, Dict, List, Tuple

import customtkinter as ctk

from ib_core.ib_pdf_ocr import PdfOcrResult
from ib_ui.viewers.ib_viewer_common import focus_child_dialog

OCR_FONT_SIZE_SETTING_KEY = "ocr_result_dialog_font_size"
DEFAULT_OCR_FONT_SIZE = 11
MIN_OCR_FONT_SIZE = 8
MAX_OCR_FONT_SIZE = 36
_MEMORY_OCR_FONT_SIZE = DEFAULT_OCR_FONT_SIZE
_TR_LOWER_MAP = str.maketrans({"İ": "i", "I": "ı"})


def _tr_fold(text: str) -> str:
    """Türkçe İ/i ve I/ı harflerini koruyarak büyük/küçük harf duyarsız kıyaslama metni üretir."""
    return str(text or "").translate(_TR_LOWER_MAP).lower()


def resolve_ocr_db(owner: Any) -> Any:
    """Üst pencere zincirinden get_setting/set_setting destekleyen veritabanı örneğini bulur."""
    queue = [owner]
    visited = set()
    while queue:
        cur = queue.pop(0)
        if cur is None or id(cur) in visited:
            continue
        visited.add(id(cur))
        for candidate in (cur, getattr(cur, "db", None)):
            if (
                candidate is not None
                and callable(getattr(candidate, "get_setting", None))
                and callable(getattr(candidate, "set_setting", None))
            ):
                return candidate
        for attr in ("parent_app", "app_ref", "app", "master"):
            nxt = getattr(cur, attr, None)
            if nxt is not None and id(nxt) not in visited:
                queue.append(nxt)
    return None


def load_ocr_dialog_font_size(owner: Any) -> int:
    """Veritabanında kayıtlı OCR penceresi font boyutunu döndürür; yoksa son/varsayılan boyutu kullanır."""
    global _MEMORY_OCR_FONT_SIZE
    db = resolve_ocr_db(owner)
    if db is not None:
        try:
            raw = db.get_setting(OCR_FONT_SIZE_SETTING_KEY, str(DEFAULT_OCR_FONT_SIZE))
            size = max(MIN_OCR_FONT_SIZE, min(MAX_OCR_FONT_SIZE, int(raw)))
            _MEMORY_OCR_FONT_SIZE = size
            return size
        except (TypeError, ValueError, Exception):
            return DEFAULT_OCR_FONT_SIZE
    return max(MIN_OCR_FONT_SIZE, min(MAX_OCR_FONT_SIZE, int(_MEMORY_OCR_FONT_SIZE)))


def save_ocr_dialog_font_size(owner: Any, size: int) -> int:
    """OCR penceresi font boyutunu sınırlar içinde bellek ve veritabanına kalıcı olarak kaydeder."""
    global _MEMORY_OCR_FONT_SIZE
    clamped = max(MIN_OCR_FONT_SIZE, min(MAX_OCR_FONT_SIZE, int(size)))
    _MEMORY_OCR_FONT_SIZE = clamped
    db = resolve_ocr_db(owner)
    if db is not None:
        try:
            db.set_setting(OCR_FONT_SIZE_SETTING_KEY, str(clamped))
        except Exception:
            pass
    return clamped


def bind_ocr_text_font_zoom(
    win: Any,
    text_widget: tk.Text,
    owner: Any,
    font_label: Any = None,
    font_family: str = "Segoe UI",
) -> int:
    """OCR metin kutusuna Ctrl+Fare Tekerleği ve klavye font boyutu kontrolü ile kalıcı kayıt bağlar."""
    state = {"size": load_ocr_dialog_font_size(owner)}

    def _update_label() -> None:
        if font_label is None:
            return
        try:
            font_label.configure(text=f"Yazı: {state['size']} pt")
        except tk.TclError:
            pass

    def apply_font_size(new_size: int, persist: bool = True) -> int:
        clamped = max(MIN_OCR_FONT_SIZE, min(MAX_OCR_FONT_SIZE, int(new_size)))
        state["size"] = clamped
        try:
            text_widget.configure(font=(font_family, clamped))
        except tk.TclError:
            pass
        _update_label()
        if persist:
            save_ocr_dialog_font_size(owner, clamped)
        return clamped

    def step_font_size(delta: int) -> int:
        return apply_font_size(int(state["size"]) + int(delta), persist=True)

    def _on_ctrl_wheel(event: Any) -> str:
        delta = int(getattr(event, "delta", 0) or 0)
        if delta > 0:
            step_font_size(1)
        elif delta < 0:
            step_font_size(-1)
        return "break"

    def _on_zoom_in(_event: Any = None) -> str:
        step_font_size(1)
        return "break"

    def _on_zoom_out(_event: Any = None) -> str:
        step_font_size(-1)
        return "break"

    def _on_zoom_reset(_event: Any = None) -> str:
        apply_font_size(DEFAULT_OCR_FONT_SIZE, persist=True)
        return "break"

    for widget in (text_widget, win):
        widget.bind("<Control-MouseWheel>", _on_ctrl_wheel)
        for seq in ("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"):
            widget.bind(seq, _on_zoom_in)
        for seq in ("<Control-minus>", "<Control-KP_Subtract>"):
            widget.bind(seq, _on_zoom_out)
        for seq in ("<Control-0>", "<Control-KP_0>"):
            widget.bind(seq, _on_zoom_reset)

    apply_font_size(state["size"], persist=False)
    win.get_ocr_font_size = lambda: int(state["size"])
    win.set_ocr_font_size = apply_font_size
    win.step_ocr_font_size = step_font_size
    win._on_ocr_ctrl_wheel = _on_ctrl_wheel
    return int(state["size"])


def open_image_ocr_result_dialog(viewer: Any, res: PdfOcrResult, title_suffix: str) -> ctk.CTkToplevel:
    """OCR çıktısını Türkçe arama, panoya kopyalama ve .txt kaydetme destekli ayrı pencerede açar."""
    if hasattr(viewer, "_destroy_ocr_window"):
        viewer._destroy_ocr_window()

    win = ctk.CTkToplevel(viewer)
    win.title(f"📝 Metne Çevir (OCR) — {title_suffix}")
    win.geometry("700x500+220+110")
    win.minsize(520, 360)
    win.transient(viewer)
    win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
    viewer._ocr_win = win

    lang_txt = res.language_tag or "varsayılan"
    info_bar = ctk.CTkFrame(win, fg_color="#232730", corner_radius=6)
    info_bar.pack(fill="x", padx=12, pady=(10, 6))
    ctk.CTkLabel(
        info_bar,
        text=f"{title_suffix}  •  Dil: {lang_txt}  •  {len(res.lines)} satır  •  {res.char_count} karakter",
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color="#e2e8f0",
    ).pack(side="left", padx=10, pady=7)
    font_lbl = ctk.CTkLabel(
        info_bar,
        text="",
        font=ctk.CTkFont(size=11),
        text_color="#93c5fd",
    )
    font_lbl.pack(side="right", padx=10, pady=7)

    search_bar = ctk.CTkFrame(win, fg_color="#1e222a", corner_radius=6)
    search_bar.pack(fill="x", padx=12, pady=(0, 6))
    search_var = tk.StringVar(value="")
    search_entry = ctk.CTkEntry(
        search_bar,
        textvariable=search_var,
        placeholder_text="OCR metninde ara (Türkçe İ/ı duyarsız)...",
        height=30,
    )
    search_entry.pack(side="left", fill="x", expand=True, padx=(8, 6), pady=6)
    match_lbl = ctk.CTkLabel(search_bar, text="", width=92, font=ctk.CTkFont(size=11), text_color="#93c5fd")
    match_lbl.pack(side="right", padx=(4, 8))

    btn_bar = ctk.CTkFrame(win, fg_color="#1e222a", corner_radius=6)
    btn_bar.pack(side="bottom", fill="x", padx=12, pady=(0, 10))
    win._btn_bar = btn_bar

    text_frame = tk.Frame(win, bg="#151921")
    text_frame.pack(fill="both", expand=True, padx=12, pady=(0, 6))
    text_frame.pack_propagate(False)
    win._text_frame = text_frame
    tb = tk.Text(
        text_frame,
        width=1,
        height=1,
        wrap="word",
        bg="#151921",
        fg="#e2e8f0",
        insertbackground="#e2e8f0",
        font=("Segoe UI", 11),
        padx=10,
        pady=8,
        relief="flat",
    )
    sy = tk.Scrollbar(text_frame, orient="vertical", command=tb.yview)
    tb.configure(yscrollcommand=sy.set)
    tb.pack(side="left", fill="both", expand=True)
    sy.pack(side="right", fill="y")
    display_text = res.text if res.text else "(Seçili bölgede tanınabilir metin bulunamadı.)"
    tb.insert("1.0", display_text)
    tb.configure(state="disabled")
    tb.tag_configure("ocr_hit", background="#854d0e", foreground="#fef08a")
    tb.tag_configure("ocr_active", background="#ea580c", foreground="#ffffff")
    bind_ocr_text_font_zoom(win, tb, viewer, font_label=font_lbl)

    hits_state: Dict[str, Any] = {"ranges": [], "idx": -1}

    def _focus_hit(pos_idx: int) -> None:
        ranges: List[Tuple[str, str]] = hits_state["ranges"]
        tb.tag_remove("ocr_active", "1.0", "end")
        if not ranges:
            match_lbl.configure(text="0 eşleşme")
            return
        wrapped = pos_idx % len(ranges)
        hits_state["idx"] = wrapped
        s_idx, e_idx = ranges[wrapped]
        tb.tag_add("ocr_active", s_idx, e_idx)
        tb.see(s_idx)
        match_lbl.configure(text=f"{wrapped + 1} / {len(ranges)}")

    def search_ocr_text(query: str) -> int:
        needle = _tr_fold(query).strip()
        tb.tag_remove("ocr_hit", "1.0", "end")
        tb.tag_remove("ocr_active", "1.0", "end")
        ranges: List[Tuple[str, str]] = []
        if needle:
            folded_doc = _tr_fold(display_text)
            start = 0
            n_len = len(needle)
            while True:
                found = folded_doc.find(needle, start)
                if found < 0:
                    break
                s_pos = f"1.0+{found}c"
                e_pos = f"1.0+{found + n_len}c"
                tb.tag_add("ocr_hit", s_pos, e_pos)
                ranges.append((s_pos, e_pos))
                start = found + max(1, n_len)
        hits_state["ranges"] = ranges
        if ranges:
            _focus_hit(0)
        else:
            hits_state["idx"] = -1
            match_lbl.configure(text="0 eşleşme" if needle else "")
        return len(ranges)

    def _next_hit(_event: Any = None) -> None:
        ranges: List[Tuple[str, str]] = hits_state["ranges"]
        if ranges:
            _focus_hit(int(hits_state["idx"]) + 1)

    ctk.CTkButton(search_bar, text="Sonraki", width=72, height=28, command=_next_hit).pack(
        side="right", padx=2, pady=6
    )
    search_entry.bind("<KeyRelease>", lambda _e: search_ocr_text(search_var.get()))
    search_entry.bind("<Return>", _next_hit)
    win.search_ocr_text = search_ocr_text

    def _copy_all() -> None:
        win.clipboard_clear()
        win.clipboard_append(res.text)
        win.update_idletasks()
        try:
            viewer._lbl_status_left.configure(text="📋 OCR metni panoya kopyalandı.")
        except tk.TclError:
            pass

    def _save_txt() -> None:
        dest = filedialog.asksaveasfilename(
            parent=win,
            title="OCR Metnini Kaydet (.txt)",
            initialdir=os.path.dirname(getattr(viewer, "file_path", "") or ""),
            initialfile=f"{viewer._default_export_stem()}_ocr.txt",
            defaultextension=".txt",
            filetypes=[("Metin Dosyası", "*.txt")],
        )
        if not dest:
            return
        with open(dest, "w", encoding="utf-8") as fp:
            fp.write(res.text + ("\n" if res.text and not res.text.endswith("\n") else ""))
        try:
            viewer._lbl_status_left.configure(text=f"💾 OCR metni kaydedildi: {os.path.basename(dest)}")
        except tk.TclError:
            pass

    ctk.CTkButton(btn_bar, text="📋 Tümünü Kopyala", width=150, fg_color="#1f538d", command=_copy_all).pack(
        side="left", padx=8, pady=8
    )
    ctk.CTkButton(btn_bar, text="💾 .txt Kaydet...", width=130, fg_color="#2d3748", command=_save_txt).pack(
        side="left", padx=4, pady=8
    )
    ctk.CTkButton(btn_bar, text="Kapat (ESC)", width=100, fg_color="#37474f", command=win.destroy).pack(
        side="right", padx=8, pady=8
    )

    focus_child_dialog(win, focus_widget=search_entry)
    return win
