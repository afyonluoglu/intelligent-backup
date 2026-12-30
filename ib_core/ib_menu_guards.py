"""Kapatılan menü öğelerinin araç çubuğu düğmelerini ve klavye kısayollarını yöneten koruyucu modül."""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Sequence, Tuple, Union
import weakref

BLOCKED_SHORTCUT_NOTICE = "🔒 Bu kısayol aktif kullanım modunda kapalı"


@dataclass
class _BoundToolbarEntry:
    """Bir penceredeki tek bir araç çubuğu düğmesinin yerleşim ve grup bilgilerini tutar."""

    item_id: str
    widget: Any
    manager_kind: str = ""
    layout_info: Dict[str, Any] = None  # type: ignore[assignment]
    hidden: bool = False
    group_widget: Any = None
    separator_widget: Any = None


def _capture_widget_layout(widget: Any) -> Tuple[str, Dict[str, Any]]:
    """Tkinter/CTk widget'ının mevcut yerleşim yöneticisini (pack/grid/place) ve seçeneklerini yakalar."""
    try:
        mgr = str(widget.winfo_manager() or "")
    except Exception:
        mgr = ""
    if mgr == "pack":
        try:
            return "pack", dict(widget.pack_info())
        except Exception:
            return "pack", {}
    if mgr == "grid":
        try:
            return "grid", dict(widget.grid_info())
        except Exception:
            return "grid", {}
    if mgr == "place":
        try:
            return "place", dict(widget.place_info())
        except Exception:
            return "place", {}
    return "", {}


def _hide_layout_widget(widget: Any, manager_kind: str) -> None:
    """Widget'ı orijinal yerleşim yöneticisine uygun biçimde gizler."""
    if manager_kind == "pack" and hasattr(widget, "pack_forget"):
        widget.pack_forget()
    elif manager_kind == "grid":
        if hasattr(widget, "grid_remove"):
            widget.grid_remove()
        elif hasattr(widget, "grid_forget"):
            widget.grid_forget()
    elif manager_kind == "place" and hasattr(widget, "place_forget"):
        widget.place_forget()
    elif hasattr(widget, "configure"):
        try:
            widget.configure(state="disabled")
        except Exception:
            pass


def _restore_layout_widget(widget: Any, manager_kind: str, layout_info: Dict[str, Any]) -> None:
    """Gizlenmiş widget'ı yakalanan yerleşim seçenekleriyle yeniden görünür yapar."""
    if manager_kind == "pack" and hasattr(widget, "pack"):
        opts = {k: v for k, v in layout_info.items() if k != "in"}
        widget.pack(**opts)
    elif manager_kind == "grid" and hasattr(widget, "grid"):
        opts = {k: v for k, v in layout_info.items() if k != "in"}
        widget.grid(**opts)
    elif manager_kind == "place" and hasattr(widget, "place"):
        opts = {k: v for k, v in layout_info.items() if k != "in"}
        widget.place(**opts)
    elif hasattr(widget, "configure"):
        try:
            widget.configure(state="normal")
        except Exception:
            pass


class ToolbarBinder:
    """Kapatılan menü öğelerine bağlı araç çubuğu düğmelerini ve boş kalan grupları gizleyip geri getiren yardımcı."""

    def __init__(self) -> None:
        """Pencere bazlı zayıf referanslı araç çubuğu kayıt deposunu başlatır."""
        self._window_entries: "weakref.WeakKeyDictionary[Any, List[_BoundToolbarEntry]]" = weakref.WeakKeyDictionary()
        self._container_layouts: "weakref.WeakKeyDictionary[Any, Tuple[str, Dict[str, Any], bool]]" = weakref.WeakKeyDictionary()

    def _remember_container(self, container: Any) -> None:
        """Grup veya ayırıcı widget'ın ilk yerleşim bilgisini bir kez saklar."""
        if container is None or container in self._container_layouts:
            return
        mgr, info = _capture_widget_layout(container)
        self._container_layouts[container] = (mgr, info, False)

    def register_widget(
        self,
        window: Any,
        item_id: str,
        widget: Any,
        *,
        group_widget: Any = None,
        separator_widget: Any = None,
    ) -> None:
        """Bir araç çubuğu düğmesini belirtilen menu item_id ile pencere bazında ilişkilendirir."""
        if window is None or widget is None or not item_id:
            return
        mgr, info = _capture_widget_layout(widget)
        self._remember_container(group_widget)
        self._remember_container(separator_widget)
        entries = self._window_entries.setdefault(window, [])
        for existing in entries:
            if existing.widget is widget and existing.item_id == item_id:
                existing.group_widget = group_widget
                existing.separator_widget = separator_widget
                return
        entries.append(
            _BoundToolbarEntry(
                item_id=item_id,
                widget=widget,
                manager_kind=mgr,
                layout_info=info,
                hidden=False,
                group_widget=group_widget,
                separator_widget=separator_widget,
            )
        )

    def unregister_window(self, window: Any) -> None:
        """Belirtilen pencerenin kayıtlı araç çubuğu bağlantılarını temizler."""
        self._window_entries.pop(window, None)

    def apply_to_window(self, window: Any, is_enabled_fn: Callable[[str], bool]) -> Tuple[int, int]:
        """Penceredeki kayıtlı toolbar düğmelerini yetkiye göre gizler/gösterir; (gösterilen, gizlenen) sayısını döndürür."""
        entries = self._window_entries.get(window)
        if not entries:
            return 0, 0
        shown_count = 0
        hidden_count = 0
        container_visible: Dict[int, Tuple[Any, bool]] = {}

        for entry in entries:
            enabled = bool(is_enabled_fn(entry.item_id))
            if enabled:
                shown_count += 1
                if entry.hidden:
                    _restore_layout_widget(entry.widget, entry.manager_kind, entry.layout_info or {})
                    entry.hidden = False
            else:
                hidden_count += 1
                if not entry.hidden:
                    _hide_layout_widget(entry.widget, entry.manager_kind)
                    entry.hidden = True
            for container in (entry.group_widget, entry.separator_widget):
                if container is not None:
                    prev = container_visible.get(id(container), (container, False))[1]
                    container_visible[id(container)] = (container, prev or enabled)

        for container, any_visible in container_visible.values():
            state = self._container_layouts.get(container)
            if state is None:
                continue
            mgr, info, is_hidden = state
            if any_visible and is_hidden:
                _restore_layout_widget(container, mgr, info)
                self._container_layouts[container] = (mgr, info, False)
            elif not any_visible and not is_hidden:
                _hide_layout_widget(container, mgr)
                self._container_layouts[container] = (mgr, info, True)

        return shown_count, hidden_count


class ShortcutGuard:
    """Kapatılan menü öğelerinin klavye kısayollarını gerçek anlamda engelleyen koruyucu sınıf."""

    def __init__(self, manager: Any) -> None:
        """ShortcutGuard örneğini bağlı MenuManager ile başlatır."""
        self._manager = manager
        self._restore_jobs: "weakref.WeakKeyDictionary[Any, Tuple[str, Any]]" = weakref.WeakKeyDictionary()

    def bind_guarded(
        self,
        window: Any,
        sequence: Union[str, Sequence[str]],
        item_id: str,
        callback: Callable[..., Any],
        *,
        widget: Any = None,
        add: str = "",
        blocked_message: str = BLOCKED_SHORTCUT_NOTICE,
    ) -> Callable[..., Any]:
        """Bir veya birden fazla kısayol dizisini aktif kullanım modu kontrolüyle bağlar."""
        target = widget if widget is not None else window
        sequences = (sequence,) if isinstance(sequence, str) else tuple(sequence)

        def _guarded_handler(event: Any = None) -> Any:
            if not self._manager.is_enabled(item_id):
                self.notify_shortcut_blocked(window, message=blocked_message)
                return "break"
            return callback(event)

        for seq in sequences:
            if not seq:
                continue
            if add:
                target.bind(seq, _guarded_handler, add=add)
            else:
                target.bind(seq, _guarded_handler)
        return _guarded_handler

    def notify_shortcut_blocked(
        self,
        window: Any,
        message: str = BLOCKED_SHORTCUT_NOTICE,
        duration_ms: int = 2000,
    ) -> None:
        """Kısayol engellendiğinde pencerenin durum çubuğunda kısa süreli zarif bir bildirim gösterir."""
        if window is None:
            return
        status_setter = getattr(window, "set_status_text", None)
        status_lbl = getattr(window, "status_label", None) or getattr(window, "status_lbl", None)

        prev_text = ""
        if status_lbl is not None and hasattr(status_lbl, "cget"):
            try:
                prev_text = str(status_lbl.cget("text") or "")
            except Exception:
                prev_text = ""

        if callable(status_setter):
            status_setter(message)
        elif status_lbl is not None and hasattr(status_lbl, "configure"):
            try:
                status_lbl.configure(text=message)
            except Exception:
                return
        else:
            return

        if not hasattr(window, "after"):
            return
        old_entry = self._restore_jobs.get(window)
        if old_entry is not None:
            prev_text, old_job = old_entry
            if old_job is not None and hasattr(window, "after_cancel"):
                try:
                    window.after_cancel(old_job)
                except Exception:
                    pass

        def _restore() -> None:
            self._restore_jobs.pop(window, None)
            if callable(status_setter):
                status_setter(prev_text)
            elif status_lbl is not None and hasattr(status_lbl, "configure"):
                try:
                    status_lbl.configure(text=prev_text)
                except Exception:
                    pass

        try:
            job = window.after(int(duration_ms), _restore)
            self._restore_jobs[window] = (prev_text, job)
        except Exception:
            pass
