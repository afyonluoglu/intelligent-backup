import json
import os
import tkinter as tk
from tkinter import ttk
from typing import Any
from ib_ui.explorer.ib_theme import apply_treeview_heading_style

# Araç çubuğu ipucu baloncuğu (WidgetTooltip) görünüm sabitleri
TOOLTIP_FONT_FAMILY = "Segoe UI"
TOOLTIP_CODE_FONT_FAMILY = "Consolas"
TOOLTIP_FONT_SIZE = 13
TOOLTIP_BG_COLOR = "#1E3156"
TOOLTIP_BORDER_COLOR = "#3b82f6"
TOOLTIP_EXAMPLE_BG_COLOR = "#0d1117"


def enable_maximize_button(window):
    """Windows üzerinde transient pencere başlık çubuğunda standart tam ekran (Maximize) düğmesini etkinleştirir."""
    if os.name != "nt" or window is None:
        return
    try:
        if not window.winfo_exists():
            return
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(window.winfo_id()) or window.winfo_id()
        gwl_style = -16
        ws_maximizebox = 0x00010000
        style = user32.GetWindowLongW(hwnd, gwl_style)
        if not (style & ws_maximizebox):
            user32.SetWindowLongW(hwnd, gwl_style, style | ws_maximizebox)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0037)
    except Exception:
        pass


def configure_modal_dialog(window, parent=None, width=None, height=None, min_width=None, min_height=None, modal=True):
    """Alt pencereyi ekran sınırlarına göre kısıtlar, üst pencereye ortalar ve isteğe bağlı modal grab uygular."""
    try:
        scr_w = max(800, int(window.winfo_screenwidth()))
        scr_h = max(600, int(window.winfo_screenheight()))
        max_w = int(scr_w * 0.92)
        max_h = int(scr_h * 0.90)
        w = min(int(width), max_w) if width else None
        h = min(int(height), max_h) if height else None
        if min_width and min_height:
            window.minsize(min(int(min_width), max_w), min(int(min_height), max_h))
        if w and h:
            if parent is not None and parent.winfo_exists():
                parent.update_idletasks()
                px = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
                py = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
            else:
                px = max(0, (scr_w - w) // 2)
                py = max(0, (scr_h - h) // 2)
            px = max(10, min(px, max(10, scr_w - w - 10)))
            py = max(10, min(py, max(10, scr_h - h - 40)))
            window.geometry(f"{w}x{h}+{px}+{py}")
        if parent is not None and parent.winfo_exists():
            window.transient(parent)
        if modal:
            window.grab_set()
    except tk.TclError:
        pass


def release_modal_grab(window, parent=None):
    """Modal pencere kapatılırken grab kilidini serbest bırakır ve üst pencere modal ise kilidi geri yükler."""
    try:
        if window is not None and window.winfo_exists():
            window.grab_release()
    except tk.TclError:
        pass
    try:
        if parent is not None and parent.winfo_exists() and isinstance(parent, tk.Toplevel):
            parent.grab_set()
    except tk.TclError:
        pass


def safe_after(widget, delay_ms, callback, *args):
    """Widget hâlâ yaşıyorsa güvenli biçimde after zamanlayıcısı planlar; TclError/RuntimeError yakalar."""
    if widget is None:
        return None
    try:
        def _guarded():
            try:
                if widget.winfo_exists():
                    callback(*args)
            except (tk.TclError, RuntimeError):
                pass

        return widget.after(int(delay_ms), _guarded)
    except (tk.TclError, RuntimeError):
        return None


class Debouncer:
    """Widget üzerindeki tekrarlayan olaylar (arama, boyutlandırma vb.) için merkezi debounce zamanlayıcı yöneticisi."""

    def __init__(self, widget):
        """Belirtilen Tk widget'ına bağlı debounce yöneticisini başlatır."""
        self._widget = widget
        self._jobs = {}

    def schedule(self, key, delay_ms, callback, *args):
        """Aynı anahtarla bekleyen önceki zamanlayıcıyı iptal eder ve yeni gecikmeli çağrı planlar."""
        self.cancel(key)
        job_id = safe_after(self._widget, delay_ms, self._fire, key, callback, args)
        if job_id is not None:
            self._jobs[key] = job_id
        return job_id

    def _fire(self, key, callback, args):
        """Zamanlayıcı tetiklendiğinde kaydı temizler ve hedef fonksiyonu çalıştırır."""
        self._jobs.pop(key, None)
        callback(*args)

    def cancel(self, key):
        """Belirtilen anahtara ait bekleyen zamanlayıcıyı iptal eder."""
        job_id = self._jobs.pop(key, None)
        if job_id is not None and self._widget is not None:
            try:
                self._widget.after_cancel(job_id)
            except (tk.TclError, RuntimeError):
                pass

    def cancel_all(self):
        """Yönetilen tüm bekleyen zamanlayıcıları iptal eder."""
        for key in list(self._jobs.keys()):
            self.cancel(key)


def clear_treeview(tree):
    """Treeview içindeki tüm satırları tek Tcl çağrısıyla hızlı biçimde temizler."""
    if tree is None:
        return
    try:
        children = tree.get_children()
        if children:
            tree.delete(*children)
    except tk.TclError:
        pass


def populate_mtp_subfolders_in_tree(tree, parent_id, folder_obj, folder_icon, is_real_folder_fn, has_subfolders_fn, is_excluded_fn):
    """COM klasör nesnesinin alt klasörlerini lazy dummy düğümlerle ortak biçimde Treeview'e yükler."""
    for item in folder_obj.Items():
        try:
            if is_real_folder_fn(item):
                folder_name = item.Name
                if not is_excluded_fn(folder_name):
                    node_id = tree.insert(
                        parent_id, "end", text=f" {folder_name}",
                        image=folder_icon, values=(folder_name,)
                    )
                    if has_subfolders_fn(item):
                        tree.insert(node_id, "end", text="...", tags=("dummy",))
        except Exception:
            continue


def create_styled_treeview(
    parent,
    columns,
    style_name,
    font_size=13,
    heading_font_size=13,
    rowheight=28,
    show: Any = "headings",
    selectmode: Any = "extended",
    bg="#2b2b2b",
    fg="#ffffff",
    heading_bg="#333333",
    heading_fg="#ffffff",
    xscroll=False,
):
    """Stilli, kaydırma çubuklu bir ttk.Treeview bileşeni ve kapsayıcı çerçevesini oluşturur."""
    frame = tk.Frame(parent, bg=bg)
    style = ttk.Style()
    style.configure(
        style_name,
        background=bg,
        foreground=fg,
        fieldbackground=bg,
        rowheight=rowheight,
        font=("Segoe UI", font_size),
    )
    apply_treeview_heading_style(
        style,
        f"{style_name}.Heading",
        font=("Segoe UI", heading_font_size, "bold"),
        background=heading_bg,
        foreground=heading_fg,
    )
    col_ids = [c[0] for c in columns]
    tree = ttk.Treeview(frame, columns=col_ids, show=show, selectmode=selectmode, style=style_name)
    for col_spec in columns:
        cid, title, width = col_spec[0], col_spec[1], col_spec[2]
        anchor = col_spec[3] if len(col_spec) > 3 else "w"
        stretch = col_spec[4] if len(col_spec) > 4 else True
        tree.heading(cid, text=title, anchor=anchor)
        tree.column(cid, width=width, anchor=anchor, stretch=stretch)

    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y")
    if xscroll:
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(xscrollcommand=hsb.set)
        hsb.pack(side="bottom", fill="x")
    tree.pack(side="left", fill="both", expand=True)
    return frame, tree


def bind_treeview_sort(tree, col_titles, sort_key_fn=None):
    """Treeview sütun başlıklarına tıklanınca ▲/▼ göstergeli sıralama bağlar."""
    state = {"col": None, "desc": False}

    def _sort_by(col_id):
        if state["col"] == col_id:
            state["desc"] = not state["desc"]
        else:
            state["col"] = col_id
            state["desc"] = False

        rows = []
        for iid in tree.get_children(""):
            val = tree.set(iid, col_id)
            key = sort_key_fn(col_id, val, iid) if sort_key_fn else str(val).lower()
            rows.append((key, iid))
        rows.sort(key=lambda x: x[0], reverse=state["desc"])
        for idx, (_k, iid) in enumerate(rows):
            tree.move(iid, "", idx)

        for cid, base_title in col_titles.items():
            arrow = (" ▼" if state["desc"] else " ▲") if cid == col_id else ""
            tree.heading(cid, text=f"{base_title}{arrow}")

    for cid in col_titles:
        tree.heading(cid, command=lambda c=cid: _sort_by(c))
    return _sort_by


def _match_windows_outer_rect(window, parent):
    """Windows üzerinde alt pencerenin dış çerçevesini (menü/başlık dahil) ana pencereyle piksel piksel eşitler."""
    if os.name != "nt":
        return
    try:
        if not window.winfo_exists() or not parent.winfo_exists():
            return
        import ctypes
        import ctypes.wintypes
        u32 = ctypes.windll.user32
        p_hwnd = u32.GetParent(parent.winfo_id()) or parent.winfo_id()
        w_hwnd = u32.GetParent(window.winfo_id()) or window.winfo_id()
        rect = ctypes.wintypes.RECT()
        if u32.GetWindowRect(p_hwnd, ctypes.byref(rect)):
            u32.SetWindowPos(
                w_hwnd, 0,
                rect.left, rect.top,
                rect.right - rect.left, rect.bottom - rect.top,
                0x0014,  # SWP_NOZORDER | SWP_NOACTIVATE
            )
    except Exception:
        pass


def sync_window_to_parent(window, parent, fallback_geometry="1200x800+150+50"):
    """Alt pencereyi ana pencereyle aynı koordinat, genişlik, yükseklik ve tam ekran durumuna hizalar."""
    try:
        if parent is not None:
            parent.update_idletasks()
            if parent.state() == "zoomed":
                window.after(10, lambda: window.state("zoomed") if window.winfo_exists() else None)
            else:
                tk.Toplevel.geometry(window, parent.winfo_geometry())
                window.update_idletasks()
                _match_windows_outer_rect(window, parent)
                window.after(15, lambda: _match_windows_outer_rect(window, parent))
            return
    except tk.TclError:
        pass
    window.geometry(fallback_geometry)


def load_saved_font_size(db, setting_key, default=12, min_size=9, max_size=24):
    """Veritabanındaki kayıtlı yazı tipi boyutunu güvenli sınırlar içinde okur."""
    raw_val = str(default)
    if db is not None:
        try:
            raw_val = db.get_setting(setting_key, str(default))
        except Exception:
            raw_val = str(default)
    try:
        return max(min_size, min(max_size, int(raw_val)))
    except (TypeError, ValueError):
        return default


def save_font_size(db, setting_key, size):
    """Seçilen yazı tipi boyutunu veritabanı ayarlarına kalıcı olarak kaydeder."""
    if db is None:
        return
    try:
        db.set_setting(setting_key, str(int(size)))
    except Exception:
        pass


def bind_treeview_checkboxes(tree, on_toggle_row, check_col=None):
    """Treeview satırlarına tıklama ve Space tuşu ile checkbox değiştirme olaylarını bağlar."""
    def _on_click(event):
        if tree.identify_region(event.x, event.y) not in ("cell", "tree"):
            return
        if check_col and tree.identify_column(event.x) != check_col:
            return
        row_id = tree.identify_row(event.y)
        if row_id:
            on_toggle_row(row_id)

    def _on_space(_event):
        for row_id in tree.selection():
            on_toggle_row(row_id)
        return "break"

    tree.bind("<Button-1>", _on_click)
    tree.bind("<space>", _on_space)


def bind_treeview_column_widths(tree, db, setting_key):
    """Treeview sütun genişliklerini veritabanından yükler (sütun kümesi birebir eşleşiyorsa) ve kullanıcı değiştirdiğinde tüm sütunları kaydeder."""
    last_saved: list[Any] = [None]

    def _get_current_cols():
        cols = list(tree.cget("columns") or ())
        if "tree" in str(tree.cget("show")):
            cols = ["#0"] + cols
        return cols

    if db is not None:
        try:
            raw = db.get_setting(setting_key, "")
            if raw:
                saved = json.loads(raw)
                current_cols = _get_current_cols()
                if isinstance(saved, dict) and set(saved.keys()) == set(current_cols):
                    last_saved[0] = json.dumps(saved, sort_keys=True)
                    for col_id, w in saved.items():
                        if isinstance(w, int) and w >= 24:
                            try:
                                tree.column(col_id, width=w)
                            except tk.TclError:
                                pass
        except Exception:
            pass

    def _save_widths(_event=None):
        if db is None:
            return
        try:
            cols = _get_current_cols()
            widths = {cid: int(tree.column(cid, "width")) for cid in cols}
            payload = json.dumps(widths, sort_keys=True)
            if payload == last_saved[0]:
                return
            db.set_setting(setting_key, payload)
            last_saved[0] = payload
        except Exception:
            pass

    tree.bind("<ButtonRelease-1>", _save_widths, add="+")


class WidgetTooltip:
    """CustomTkinter ve Tkinter düğmeleri için başlık, kısayol, açıklama ve kod örneği gösteren koyu tema ipucu baloncuğu."""

    _active_tooltip = None
    _pending_tooltip = None

    @classmethod
    def hide_all(cls):
        """Uygulama genelinde açık veya zamanlanmış tüm ipucu baloncuklarını kapatır."""
        for inst in (cls._pending_tooltip, cls._active_tooltip):
            if inst is not None:
                inst.hide()
        cls._pending_tooltip = None
        cls._active_tooltip = None

    def __init__(self, widget, title, description="", example="", shortcut="", delay_ms=300):
        """Belirtilen widget'a (ve CTk alt bileşenlerine) gecikmeli zengin hover ipucu bağlar."""
        self.widget = widget
        self.title = str(title or "").strip()
        self.description = str(description or "").strip()
        self.example = str(example or "").strip()
        self.shortcut = str(shortcut or "").strip()
        self.delay_ms = max(0, int(delay_ms))
        self._after_id = None
        self._leave_check_id = None
        self._watch_id = None
        self._tip_win = None
        self._bind_targets()
        try:
            widget._ib_tooltip = self
        except Exception:
            pass

    def _bind_targets(self):
        """CTkButton gibi bileşik widget'larda iç kanvas/etiket geçişlerinde kırpışmayı önlemek için tüm alt öğeleri bağlar."""
        targets = [self.widget]
        try:
            targets.extend(self.widget.winfo_children())
        except tk.TclError:
            pass
        for t in targets:
            try:
                t.bind("<Enter>", self._on_enter, add="+")
                t.bind("<Leave>", self._on_leave, add="+")
                t.bind("<ButtonPress>", self._on_press, add="+")
            except tk.TclError:
                pass
        try:
            self.widget.bind("<Destroy>", self._on_destroy, add="+")
        except tk.TclError:
            pass

    def _cancel_timer_attr(self, attr_name):
        """Verilen özellikteki bekleyen Tk zamanlayıcısını güvenli biçimde iptal eder."""
        tid = getattr(self, attr_name, None)
        if tid is not None:
            try:
                self.widget.after_cancel(tid)
            except (tk.TclError, RuntimeError):
                pass
            setattr(self, attr_name, None)

    def _cancel_timers(self):
        """Bekleyen gösterim, çıkış doğrulama ve izleme zamanlayıcılarının tümünü iptal eder."""
        self._cancel_timer_attr("_after_id")
        self._cancel_timer_attr("_leave_check_id")
        self._cancel_timer_attr("_watch_id")
        if WidgetTooltip._pending_tooltip is self:
            WidgetTooltip._pending_tooltip = None

    def _on_enter(self, _event=None):
        """Fare widget üzerine geldiğinde varsa başka açık/bekleyen ipuçlarını kapatıp yenisini zamanlar."""
        dd = getattr(self.widget, "_dropdown_menu", None)
        if dd is not None and dd.winfo_exists() and dd.winfo_ismapped():
            return
        pending = WidgetTooltip._pending_tooltip
        if pending is not None and pending is not self:
            pending._cancel_timers()
        active = WidgetTooltip._active_tooltip
        if active is not None and active is not self:
            active.hide()
        self._cancel_timer_attr("_leave_check_id")
        if self._tip_win is not None:
            return
        self._cancel_timer_attr("_after_id")
        WidgetTooltip._pending_tooltip = self
        self._after_id = safe_after(self.widget, self.delay_ms, self._show_if_hovered)

    def _is_pointer_inside_widget(self):
        """Fare imlecinin gerçekte bu widget (veya alt bileşeni) üzerinde olup olmadığını doğrular."""
        try:
            if not self.widget.winfo_exists() or not self.widget.winfo_ismapped():
                return False
            px = self.widget.winfo_pointerx()
            py = self.widget.winfo_pointery()
            x0 = self.widget.winfo_rootx()
            y0 = self.widget.winfo_rooty()
            w = self.widget.winfo_width()
            h = self.widget.winfo_height()
            if not ((x0 <= px < x0 + w) and (y0 <= py < y0 + h)):
                return False
            containing = self.widget.winfo_containing(px, py)
            if containing is None:
                return False
            cur = containing
            while cur is not None:
                if cur is self.widget:
                    return True
                cur = getattr(cur, "master", None)
            return False
        except (tk.TclError, KeyError):
            return False

    def _show_if_hovered(self):
        """Gecikme dolduğunda imleç hâlâ bu düğme üzerindeyse ipucunu gösterir."""
        self._after_id = None
        if WidgetTooltip._pending_tooltip is self:
            WidgetTooltip._pending_tooltip = None
        dd = getattr(self.widget, "_dropdown_menu", None)
        if dd is not None and dd.winfo_exists() and dd.winfo_ismapped():
            return
        if not self._is_pointer_inside_widget():
            return
        self.show_now(start_watchdog=True)

    def _verify_still_inside(self):
        """Belirsiz çıkış olayından kısa süre sonra imlecin hâlâ düğmede olup olmadığını kontrol eder."""
        self._leave_check_id = None
        if not self._is_pointer_inside_widget():
            self.hide()

    def _watch_pointer(self):
        """İpucu açıkken kaçırılan Leave olaylarına karşı imleci hafif aralıklı olarak denetler."""
        self._watch_id = None
        if self._tip_win is None:
            return
        if not self._is_pointer_inside_widget():
            self.hide()
            return
        self._watch_id = safe_after(self.widget, 120, self._watch_pointer)

    def _on_leave(self, _event=None):
        """Fare widget dışına çıktığında anında gizler; sınır geçişiyse kısa doğrulama zamanlar."""
        if not self._is_pointer_inside_widget():
            self.hide()
            return
        self._cancel_timer_attr("_leave_check_id")
        self._leave_check_id = safe_after(self.widget, 40, self._verify_still_inside)

    def _on_press(self, _event=None):
        """Düğmeye tıklandığında baloncuğu anında kapatır."""
        self.hide()

    def _on_destroy(self, event=None):
        """Bağlı widget yok edilirken baloncuğu ve zamanlayıcıyı temizler."""
        if event is None or event.widget is self.widget:
            self.hide()

    def show_now(self, start_watchdog=False):
        """Varsa diğer açık ipucunu kapatır ve bu ipucu penceresini widget'ın altında açar."""
        self._cancel_timer_attr("_after_id")
        if WidgetTooltip._pending_tooltip is self:
            WidgetTooltip._pending_tooltip = None
        active = WidgetTooltip._active_tooltip
        if active is not None and active is not self:
            active.hide()
        if self._tip_win is not None:
            return self._tip_win
        try:
            if not self.widget.winfo_exists():
                return None
            tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            try:
                tw.wm_attributes("-topmost", True)
            except tk.TclError:
                pass
            tw.configure(bg=TOOLTIP_BORDER_COLOR)
            tw.bind("<Enter>", lambda _e: self.hide(), add="+")
            tw.bind("<ButtonPress>", lambda _e: self.hide(), add="+")

            card = tk.Frame(tw, bg=TOOLTIP_BG_COLOR, padx=10, pady=7)
            card.pack(padx=1, pady=1)

            hdr = tk.Frame(card, bg=TOOLTIP_BG_COLOR)
            hdr.pack(fill="x", anchor="w")
            tk.Label(
                hdr, text=self.title, bg=TOOLTIP_BG_COLOR, fg="#90caf9",
                font=(TOOLTIP_FONT_FAMILY, TOOLTIP_FONT_SIZE, "bold"), anchor="w",
            ).pack(side="left")
            if self.shortcut:
                tk.Label(
                    hdr, text=f"  {self.shortcut}", bg=TOOLTIP_BG_COLOR, fg="#ffd54f",
                    font=(TOOLTIP_CODE_FONT_FAMILY, TOOLTIP_FONT_SIZE, "bold"), anchor="e",
                ).pack(side="right", padx=(10, 0))

            if self.description:
                tk.Label(
                    card, text=self.description, bg=TOOLTIP_BG_COLOR, fg="#e6edf3",
                    font=(TOOLTIP_FONT_FAMILY, TOOLTIP_FONT_SIZE), justify="left", anchor="w",
                    wraplength=max(280, int(TOOLTIP_FONT_SIZE * 30)),
                ).pack(fill="x", anchor="w", pady=(4, 0))

            if self.example:
                tk.Label(
                    card, text=self.example, bg=TOOLTIP_EXAMPLE_BG_COLOR, fg="#7ee787",
                    font=(TOOLTIP_CODE_FONT_FAMILY, TOOLTIP_FONT_SIZE), justify="left", anchor="w",
                    padx=6, pady=3,
                ).pack(fill="x", anchor="w", pady=(5, 0))

            tw.update_idletasks()
            tip_w = tw.winfo_reqwidth()
            tip_h = tw.winfo_reqheight()
            scr_w = max(800, int(self.widget.winfo_screenwidth()))
            scr_h = max(600, int(self.widget.winfo_screenheight()))
            x = self.widget.winfo_rootx()
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            if x + tip_w > scr_w - 10:
                x = max(10, scr_w - tip_w - 10)
            if y + tip_h > scr_h - 36:
                y = max(10, self.widget.winfo_rooty() - tip_h - 6)
            tw.geometry(f"+{x}+{y}")
            self._tip_win = tw
            WidgetTooltip._active_tooltip = self
            if start_watchdog:
                self._watch_id = safe_after(self.widget, 120, self._watch_pointer)
            return tw
        except tk.TclError:
            self._tip_win = None
            return None

    def hide(self):
        """Açık olan ipucu penceresini kapatır ve bekleyen tüm zamanlayıcıları temizler."""
        self._cancel_timers()
        if WidgetTooltip._active_tooltip is self:
            WidgetTooltip._active_tooltip = None
        tw = self._tip_win
        self._tip_win = None
        if tw is not None:
            try:
                if tw.winfo_exists():
                    tw.destroy()
            except tk.TclError:
                pass


def attach_tooltip(widget, title, description="", example="", shortcut="", delay_ms=300):
    """Verilen widget'a zengin koyu tema hover ipucu (WidgetTooltip) bağlar ve nesnesini döndürür."""
    return WidgetTooltip(widget, title=title, description=description, example=example, shortcut=shortcut, delay_ms=delay_ms)


class EntryPlaceholderVar:
    """CustomTkinter CTkEntry'de placeholder_text görünürlüğünü bozmadan StringVar uyumlu get/set arayüzü sağlar."""

    def __init__(self, entry, on_change=None):
        """Sarmalanacak CTkEntry nesnesini ve isteğe bağlı değer değişimi geri çağrısını kaydeder."""
        self._entry = entry
        self._on_change = on_change

    def _is_focused(self):
        """Odağın bu giriş kutusunda veya içindeki yerel tk.Entry bileşeninde olup olmadığını döndürür."""
        try:
            focused = self._entry.focus_get()
        except Exception:
            return False
        inner = getattr(self._entry, "_entry", None)
        return focused is not None and (focused is self._entry or (inner is not None and focused is inner))

    def get(self):
        """Aktif yer tutucu metnini döndürmeden giriş kutusundaki gerçek kullanıcı metnini okur."""
        try:
            return str(self._entry.get() or "")
        except Exception:
            return ""

    def set(self, value):
        """Giriş kutusunun içeriğini programatik olarak günceller ve boşsa uygun durumda placeholder'ı yeniden etkinleştirir."""
        text = str(value or "")
        if getattr(self._entry, "_placeholder_text_active", False) and hasattr(self._entry, "_deactivate_placeholder"):
            self._entry._deactivate_placeholder()
        self._entry.delete(0, "end")
        if text:
            self._entry.insert(0, text)
        elif hasattr(self._entry, "_activate_placeholder") and not self._is_focused():
            self._entry._activate_placeholder()
        if callable(self._on_change):
            self._on_change()
