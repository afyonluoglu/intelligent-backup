"""Ana ekran tablo üst satırı için otomatik gizlenen Akıllı Pano Rozeti ve pano içerik penceresi."""

import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, List, Optional, Tuple

import customtkinter as ctk

from ib_core.ib_file_clipboard import (
    format_clipboard_badge_text,
    get_clipboard_files,
    get_clipboard_sequence_number,
)
from ib_core.ib_format_utils import format_file_size
from ib_core.ib_safety_utils import is_reparse_or_symlink
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import attach_tooltip, safe_after

_POLL_INTERVAL_MS = 650


def compute_path_size_bytes(
    path: str,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> Tuple[int, int]:
    """Dosya veya klasörün toplam bayt boyutunu ve alt dosya sayısını güvenli biçimde hesaplar."""
    if not path or not os.path.exists(path):
        return 0, 0
    if os.path.isfile(path) or os.path.islink(path):
        try:
            return int(os.path.getsize(path)), 1
        except OSError:
            return 0, 0
    total_bytes = 0
    file_count = 0
    for root, dirs, files in os.walk(path, followlinks=False):
        if cancel_check and cancel_check():
            break
        dirs[:] = [d for d in dirs if not is_reparse_or_symlink(os.path.join(root, d))]
        for fname in files:
            if cancel_check and cancel_check():
                break
            fp = os.path.join(root, fname)
            if is_reparse_or_symlink(fp):
                continue
            try:
                total_bytes += int(os.path.getsize(fp))
                file_count += 1
            except OSError:
                continue
    return total_bytes, file_count


def open_clipboard_queue_dialog(app: Any) -> Optional[ctk.CTkToplevel]:
    """Panoda kopyalanmak veya kesilmek üzere bekleyen dosya ve klasörleri boyutlarıyla listeler."""
    paths, is_cut = get_clipboard_files()
    if not paths:
        if hasattr(app, "refresh_clipboard_indicator"):
            app.refresh_clipboard_indicator(force=True)
        return None

    old_win = getattr(app, "_clipboard_queue_win", None)
    if old_win is not None:
        try:
            if old_win.winfo_exists():
                old_win.destroy()
        except Exception:
            pass
        app._clipboard_queue_win = None

    dlg = ctk.CTkToplevel(app)
    dlg.title("📋 Pano — Bekleyen Dosya ve Klasörler")
    dlg.geometry("720x460")
    dlg.minsize(560, 340)
    dlg.transient(app)
    app._clipboard_queue_win = dlg
    closed_flag = {"done": False}

    def _close_dlg(_event: Any = None) -> str:
        closed_flag["done"] = True
        try:
            if dlg.winfo_exists():
                dlg.destroy()
        except tk.TclError:
            pass
        if getattr(app, "_clipboard_queue_win", None) is dlg:
            app._clipboard_queue_win = None
        return "break"

    dlg.protocol("WM_DELETE_WINDOW", _close_dlg)
    dlg.bind("<Escape>", _close_dlg)

    banner_bg = "#4a2c10" if is_cut else "#17385c"
    banner_fg = "#ffcc80" if is_cut else "#bbdefb"
    banner_text = (
        "✂️ Taşınmak (Kes) Üzere Bekleyen Öğeler"
        if is_cut
        else "📋 Kopyalanmak Üzere Bekleyen Öğeler"
    )
    info_bar = ctk.CTkFrame(dlg, fg_color=banner_bg, corner_radius=8)
    info_bar.pack(fill="x", padx=12, pady=(12, 8))

    ctk.CTkLabel(
        info_bar,
        text=banner_text,
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color=banner_fg,
        anchor="w",
    ).pack(side="left", padx=12, pady=8)

    summary_lbl = ctk.CTkLabel(
        info_bar,
        text="",
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color="#ffffff",
        anchor="e",
    )
    summary_lbl.pack(side="right", padx=12, pady=8)

    btn_bar = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_bar.pack(side="bottom", fill="x", padx=12, pady=(4, 12))

    can_paste_local = bool(hasattr(app, "_get_current_local_dir") and app._get_current_local_dir())

    def _paste_now() -> None:
        _close_dlg()
        if hasattr(app, "paste_from_clipboard"):
            app.paste_from_clipboard()

    def _clear_now() -> None:
        if hasattr(app, "clear_clipboard_and_refresh"):
            app.clear_clipboard_and_refresh()
        _close_dlg()

    paste_btn = ctk.CTkButton(
        btn_bar,
        text="📥 Aktif Klasöre Yapıştır",
        width=185,
        height=34,
        fg_color="#2e7d32" if can_paste_local else "#555555",
        hover_color="#1b5e20" if can_paste_local else "#555555",
        state="normal" if can_paste_local else "disabled",
        command=_paste_now,
    )
    paste_btn.pack(side="left", padx=(0, 8))

    ctk.CTkButton(
        btn_bar,
        text="🧹 Panoyu Temizle",
        width=145,
        height=34,
        fg_color="#b71c1c",
        hover_color="#7f0000",
        command=_clear_now,
    ).pack(side="left")

    ctk.CTkButton(
        btn_bar,
        text="Kapat (ESC)",
        width=110,
        height=34,
        fg_color="#455a64",
        hover_color="#546e7a",
        command=_close_dlg,
    ).pack(side="right")

    table_wrap = tk.Frame(dlg, bg="#1e242b")
    table_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 6))
    scroll_y = ttk.Scrollbar(table_wrap, orient="vertical")
    scroll_y.pack(side="right", fill="y")

    style = ttk.Style(dlg)
    style.configure("ClipboardQueue.Treeview", font=("Segoe UI", 11), rowheight=28)
    apply_treeview_heading_style(style, "ClipboardQueue.Treeview.Heading", font=("Segoe UI", 11, "bold"))

    tree = ttk.Treeview(
        table_wrap,
        columns=("name", "kind", "size", "location"),
        show="headings",
        style="ClipboardQueue.Treeview",
        yscrollcommand=scroll_y.set,
        selectmode="extended",
    )
    tree.pack(side="left", fill="both", expand=True)
    scroll_y.configure(command=tree.yview)

    tree.heading("name", text="Öğe Adı")
    tree.heading("kind", text="Tür")
    tree.heading("size", text="Boyut")
    tree.heading("location", text="Kaynak Klasör")
    tree.column("name", width=230, anchor="w")
    tree.column("kind", width=82, anchor="center")
    tree.column("size", width=110, anchor="e")
    tree.column("location", width=240, anchor="w")

    total_bytes = 0
    folder_jobs: List[Tuple[str, str]] = []
    for raw_p in paths:
        norm_p = os.path.normpath(raw_p)
        name = os.path.basename(norm_p.rstrip("\\/")) or norm_p
        parent_dir = os.path.dirname(norm_p)
        is_dir = os.path.isdir(norm_p)
        if is_dir:
            item_id = tree.insert("", "end", values=(f"📁 {name}", "Klasör", "Hesaplanıyor...", parent_dir))
            folder_jobs.append((item_id, norm_p))
        else:
            sz, _fc = compute_path_size_bytes(norm_p)
            total_bytes += sz
            tree.insert("", "end", values=(name, "Dosya", format_file_size(sz), parent_dir))

    def _update_summary(cur_bytes: int, pending: int) -> None:
        if closed_flag["done"]:
            return
        try:
            if not summary_lbl.winfo_exists():
                return
            if pending > 0:
                summary_lbl.configure(
                    text=f"{len(paths)} öğe • Toplam: {format_file_size(cur_bytes)} (+{pending} klasör hesaplanıyor)"
                )
            else:
                summary_lbl.configure(text=f"{len(paths)} öğe • Toplam: {format_file_size(cur_bytes)}")
        except tk.TclError:
            pass

    _update_summary(total_bytes, len(folder_jobs))

    if folder_jobs:
        size_state = {"bytes": total_bytes, "pending": len(folder_jobs)}
        result_queue: queue.SimpleQueue = queue.SimpleQueue()

        def _dir_worker() -> None:
            for iid, f_path in folder_jobs:
                if closed_flag["done"]:
                    return
                f_bytes, f_cnt = compute_path_size_bytes(f_path, cancel_check=lambda: closed_flag["done"])
                if closed_flag["done"]:
                    return
                result_queue.put((iid, f_bytes, f_cnt))
            result_queue.put(None)

        def _drain_results() -> None:
            if closed_flag["done"]:
                return
            finished = False
            while True:
                try:
                    item = result_queue.get_nowait()
                except queue.Empty:
                    break
                if item is None:
                    finished = True
                    continue
                row_id, b, cnt = item
                try:
                    if tree.winfo_exists() and tree.exists(row_id):
                        tree.set(row_id, "size", format_file_size(b))
                        tree.set(row_id, "kind", f"Klasör ({cnt})" if cnt > 0 else "Klasör")
                except tk.TclError:
                    return
                size_state["bytes"] += b
                size_state["pending"] = max(0, size_state["pending"] - 1)
                _update_summary(size_state["bytes"], size_state["pending"])
            if not finished and not closed_flag["done"]:
                safe_after(dlg, 40, _drain_results)

        threading.Thread(target=_dir_worker, daemon=True).start()
        safe_after(dlg, 40, _drain_results)

    dlg.tree = tree
    dlg.summary_label = summary_lbl
    dlg.is_cut = is_cut
    dlg.clipboard_paths = list(paths)
    return dlg


class ClipboardIndicatorController:
    """Ana ekran dosya tablosu üst satırında otomatik gizlenen kompakt pano rozeti denetleyicisi."""

    def __init__(self, app: Any) -> None:
        """Rozet bileşenlerini oluşturur ve başlangıçta gizli olarak file_header içine ekler."""
        self.app = app
        self._last_seq: Optional[int] = None
        self._poll_after_id: Any = None
        self._stopped = False
        self._visible = False
        self._last_paths: List[str] = []
        self._last_is_cut = False

        parent = getattr(app, "file_header", None)
        self.container: Optional[ctk.CTkFrame] = None
        self.label: Optional[ctk.CTkLabel] = None
        self.clear_btn: Optional[ctk.CTkButton] = None
        if parent is None:
            return

        self.container = ctk.CTkFrame(parent, corner_radius=12, height=26, fg_color="#17385c")
        self.label = ctk.CTkLabel(
            self.container,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#bbdefb",
            cursor="hand2",
            padx=8,
            pady=2,
        )
        self.label.pack(side="left", padx=(4, 0), pady=2)
        self.label.bind("<Button-1>", self._on_badge_click)

        self.clear_btn = ctk.CTkButton(
            self.container,
            text="✕",
            width=20,
            height=20,
            corner_radius=10,
            fg_color="transparent",
            hover_color="#2a4f78",
            text_color="#bbdefb",
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_clear_click,
        )
        self.clear_btn.pack(side="left", padx=(0, 4), pady=2)
        attach_tooltip(
            self.label,
            "Pano Öğeleri",
            "Bekleyen dosya/klasör listesini ve boyutlarını görmek için tıklayın.",
        )

    @property
    def is_visible(self) -> bool:
        """Rozetin şu an görünür durumda olup olmadığını döndürür."""
        return bool(self._visible)

    def _on_badge_click(self, _event: Any = None) -> None:
        """Rozete tıklandığında panoda bekleyen dosya ve klasör listesini açar."""
        open_clipboard_queue_dialog(self.app)

    def _on_clear_click(self) -> None:
        """Rozet üzerindeki '✕' düğmesine tıklandığında panoyu temizler ve rozeti gizler."""
        if hasattr(self.app, "clear_clipboard_and_refresh"):
            self.app.clear_clipboard_and_refresh()

    def _hide(self) -> None:
        """Rozeti gizleyerek başlık satırında hiç yer kaplamamasını sağlar."""
        self._visible = False
        self._last_paths = []
        self._last_is_cut = False
        if self.container is not None:
            try:
                if self.container.winfo_manager():
                    self.container.pack_forget()
            except tk.TclError:
                pass

    def _build_tooltip_text(self, paths: List[str], is_cut: bool) -> str:
        """Rozet için ilk 8 öğe adını içeren açıklayıcı tooltip metnini üretir."""
        header = "Kesilen (taşıma için bekleyen)" if is_cut else "Kopyalanan (yapıştırma için bekleyen)"
        lines = [f"{header}: {len(paths)} öğe"]
        for p in paths[:8]:
            name = os.path.basename(p.rstrip("\\/")) or p
            prefix = "📁 " if os.path.isdir(p) else "• "
            lines.append(f"{prefix}{name}")
        if len(paths) > 8:
            lines.append(f"... ve {len(paths) - 8} öğe daha")
        lines.append("Listeyi ve boyutları görmek için tıklayın.")
        return "\n".join(lines)

    def refresh(self, force: bool = False) -> bool:
        """Windows panosunu kontrol eder; dosya/klasör varsa rozeti günceller, yoksa gizler."""
        if self._stopped or self.container is None:
            return False
        seq = get_clipboard_sequence_number()
        if not force and seq is not None and seq == self._last_seq:
            return self._visible
        if seq is not None:
            self._last_seq = seq

        paths, is_cut = get_clipboard_files()
        if not paths:
            self._hide()
            return False

        self._last_paths = list(paths)
        self._last_is_cut = bool(is_cut)
        badge_text = format_clipboard_badge_text(paths, is_cut=is_cut)
        bg = "#4a2c10" if is_cut else "#17385c"
        fg = "#ffcc80" if is_cut else "#bbdefb"
        hover = "#6e4319" if is_cut else "#2a4f78"

        try:
            self.container.configure(fg_color=bg)
            if self.label is not None:
                self.label.configure(text=badge_text, text_color=fg)
                tip = getattr(self.label, "_ib_tooltip", None)
                if tip is not None and hasattr(tip, "update_text"):
                    tip.update_text(
                        "Pano (Kes)" if is_cut else "Pano (Kopyala)",
                        self._build_tooltip_text(paths, is_cut),
                    )
            if self.clear_btn is not None:
                self.clear_btn.configure(text_color=fg, hover_color=hover)
            if not self.container.winfo_manager():
                anchor = getattr(self.app, "selected_count_label", None)
                if anchor is not None and anchor.master is self.container.master:
                    self.container.pack(side="right", padx=(6, 4), before=anchor)
                else:
                    self.container.pack(side="right", padx=(6, 4))
            self._visible = True
        except tk.TclError:
            return False
        return True

    def start_watching(self) -> None:
        """Odak kazanımında ve hafif sequence-number zamanlayıcısıyla pano değişimlerini izler."""
        if self._stopped:
            return
        try:
            self.app.bind("<FocusIn>", lambda _e: self.refresh(force=False), add="+")
        except Exception:
            pass
        self.refresh(force=True)
        self._schedule_next_poll()

    def _schedule_next_poll(self) -> None:
        """Bir sonraki hafif pano sıra numarası kontrolünü zamanlar."""
        if self._stopped:
            return
        self._poll_after_id = safe_after(self.app, _POLL_INTERVAL_MS, self._poll_tick)

    def _poll_tick(self) -> None:
        """Zamanlayıcı geri çağrısı: panoyu kilitlemeden sıra numarasını kontrol eder."""
        self._poll_after_id = None
        if self._stopped:
            return
        self.refresh(force=False)
        self._schedule_next_poll()

    def stop(self) -> None:
        """İzleme zamanlayıcısını durdurur ve açık pano içerik penceresini kapatır."""
        self._stopped = True
        if self._poll_after_id is not None:
            try:
                self.app.after_cancel(self._poll_after_id)
            except Exception:
                pass
            self._poll_after_id = None
        win = getattr(self.app, "_clipboard_queue_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            self.app._clipboard_queue_win = None
