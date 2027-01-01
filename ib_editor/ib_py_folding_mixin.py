"""Python Editör için sol oluk (▾/▸) kod katlama, yüzer özet rozeti ve otomatik açılma Mixin'i."""

import tkinter as tk
from typing import TYPE_CHECKING, Any, Dict, Iterable, Optional, Set
from ib_editor.ib_py_folding_engine import (
    FoldRegion,
    extract_python_fold_regions,
    filter_regions_by_kind,
    find_enclosing_fold_start,
    remap_folded_lines,
)

FOLD_MARKER_OPEN = "▼"
FOLD_MARKER_CLOSED = "▶"


class PyEditorFoldingMixin:
    """PyEditorDialog için kod bloklarını katlama/açma, oluk işaretleri ve otomatik açılma işlevlerini sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_folding_state(self) -> None:
        """Kod katlama bölge haritasını, katlı satır kümesini ve rozet önbelleğini başlatır."""
        self._fold_regions: Dict[int, FoldRegion] = {}
        self._folded_lines: Set[int] = set()
        self._fold_badges: Dict[int, tk.Label] = {}
        self._fold_refresh_after_id: Optional[str] = None
        self._folding_gutter_bound = False

    def _bind_folding_gutter_events(self) -> None:
        """Sol satır numarası oluğuna katlama işareti tıklama ve el imleci olaylarını tek seferlik bağlar."""
        if self._folding_gutter_bound or not hasattr(self, "gutter"):
            return
        self._folding_gutter_bound = True
        marker_font = ("Consolas", getattr(self, "font_size", 13), "bold")
        self.gutter.tag_configure("fold_marker_open", foreground="#cfd8dc", font=marker_font)
        self.gutter.tag_configure("fold_marker_closed", foreground="#4fc3f7", font=marker_font)
        self.gutter.bind("<Button-1>", self._on_gutter_fold_click, add="+")
        self.gutter.bind("<Motion>", self._on_gutter_fold_motion, add="+")
        self.gutter.bind("<Leave>", self._on_gutter_fold_leave, add="+")

    def _gutter_line_at_event(self, event) -> Optional[int]:
        """Oluk üzerindeki fare olayının karşılık geldiği gerçek dosya satır numarasını döndürür."""
        try:
            idx = self.gutter.index(f"@{event.x},{event.y}")
            return int(str(idx).split(".")[0])
        except (tk.TclError, ValueError):
            return None

    def _on_gutter_fold_click(self, event):
        """Sol oluktaki katlanabilir bir satıra tıklandığında ilgili bloğu katlar veya açar."""
        line_no = self._gutter_line_at_event(event)
        if line_no is not None and line_no in self._fold_regions:
            self.toggle_fold_at_line(line_no)
            return "break"
        return None

    def _on_gutter_fold_motion(self, event) -> None:
        """Fare katlanabilir bir oluk satırındayken imleci el (hand2) şekline çevirir."""
        line_no = self._gutter_line_at_event(event)
        cursor = "hand2" if (line_no is not None and line_no in self._fold_regions) else "arrow"
        try:
            self.gutter.configure(cursor=cursor)
        except tk.TclError:
            pass

    def _on_gutter_fold_leave(self, _event=None) -> None:
        """Fare oluktan ayrıldığında imleci varsayılan görünüme döndürür."""
        try:
            self.gutter.configure(cursor="arrow")
        except tk.TclError:
            pass

    def _fold_range_tk_indices(self, region: FoldRegion):
        """Verilen bölgenin gizlenecek (elide) Tkinter başlangıç ve bitiş indekslerini döndürür."""
        total = max(1, int(getattr(self, "line_count", 1)))
        start_idx = f"{region.start_line + 1}.0"
        if region.end_line >= total:
            end_idx = f"{region.end_line}.end"
        else:
            end_idx = f"{region.end_line + 1}.0"
        return start_idx, end_idx

    def _apply_fold_tags(self, start_line: int, region: FoldRegion) -> None:
        """Verilen blok aralığı için kod ve oluk metin bileşenlerine `elide=True` etiketlerini uygular."""
        s_idx, e_idx = self._fold_range_tk_indices(region)
        code_tag = f"py_fold_{start_line}"
        gutter_tag = f"gutter_fold_{start_line}"
        try:
            self.code_text.tag_configure(code_tag, elide=True)
            self.code_text.tag_remove(code_tag, "1.0", "end")
            self.code_text.tag_add(code_tag, s_idx, e_idx)
        except tk.TclError:
            pass
        if hasattr(self, "gutter"):
            try:
                self.gutter.configure(state="normal")
                self.gutter.tag_configure(gutter_tag, elide=True)
                self.gutter.tag_remove(gutter_tag, "1.0", "end")
                self.gutter.tag_add(gutter_tag, s_idx, e_idx)
            except tk.TclError:
                pass
            finally:
                try:
                    self.gutter.configure(state="disabled")
                except tk.TclError:
                    pass

    def _remove_fold_tags(self, start_line: int) -> None:
        """Verilen başlangıç satırına ait kod ve oluk katlama etiketlerini kaldırır."""
        code_tag = f"py_fold_{start_line}"
        gutter_tag = f"gutter_fold_{start_line}"
        try:
            self.code_text.tag_delete(code_tag)
        except tk.TclError:
            pass
        if hasattr(self, "gutter"):
            try:
                self.gutter.configure(state="normal")
                self.gutter.tag_delete(gutter_tag)
            except tk.TclError:
                pass
            finally:
                try:
                    self.gutter.configure(state="disabled")
                except tk.TclError:
                    pass

    def _clear_folding_tags_on_widget(self, txt) -> None:
        """Verilen metin bileşeni üzerindeki tüm `py_fold_*` katlama etiketlerini temizler."""
        if txt is None:
            return
        try:
            for tag in list(txt.tag_names()):
                if tag.startswith("py_fold_"):
                    txt.tag_delete(tag)
        except tk.TclError:
            pass

    def _clear_gutter_fold_tags(self) -> None:
        """Sol oluk üzerindeki tüm `gutter_fold_*` etiketlerini temizler."""
        if not hasattr(self, "gutter"):
            return
        try:
            self.gutter.configure(state="normal")
            for tag in list(self.gutter.tag_names()):
                if tag.startswith("gutter_fold_"):
                    self.gutter.tag_delete(tag)
        except tk.TclError:
            pass
        finally:
            try:
                self.gutter.configure(state="disabled")
            except tk.TclError:
                pass

    def _render_gutter_with_folds(self, target_lines: int) -> None:
        """Sol satır numarası oluğunu satır numaraları ve katlama oklarıyla (`▾`/`▸`) yeniden çizer."""
        total = max(1, int(target_lines))
        lines_out = []
        open_lines = []
        closed_lines = []
        for i in range(1, max(2, total + 1)):
            if i in self._fold_regions:
                if i in self._folded_lines:
                    lines_out.append(f"{i} {FOLD_MARKER_CLOSED}")
                    closed_lines.append(i)
                else:
                    lines_out.append(f"{i} {FOLD_MARKER_OPEN}")
                    open_lines.append(i)
            else:
                lines_out.append(f"{i}  ")

        width = max(6, len(str(total)) + 4)
        self.gutter.configure(state="normal", width=width)
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", "\n".join(lines_out))
        self.gutter.tag_configure("right", justify="right")
        self.gutter.tag_add("right", "1.0", "end")
        marker_font = ("Consolas", getattr(self, "font_size", 13), "bold")
        self.gutter.tag_configure("fold_marker_open", foreground="#cfd8dc", font=marker_font)
        self.gutter.tag_configure("fold_marker_closed", foreground="#4fc3f7", font=marker_font)
        for ln in open_lines:
            self.gutter.tag_add("fold_marker_open", f"{ln}.end-1c", f"{ln}.end")
        for ln in closed_lines:
            self.gutter.tag_add("fold_marker_closed", f"{ln}.end-1c", f"{ln}.end")
        for start_ln in sorted(self._folded_lines):
            region = self._fold_regions.get(start_ln)
            if region is not None:
                s_idx, e_idx = self._fold_range_tk_indices(region)
                gutter_tag = f"gutter_fold_{start_ln}"
                self.gutter.tag_configure(gutter_tag, elide=True)
                self.gutter.tag_add(gutter_tag, s_idx, e_idx)
        self.gutter.configure(state="disabled")

    def _is_line_hidden_by_fold(self, line_no: int) -> bool:
        """Verilen satırın başka bir katlı blok tarafından gizlenip gizlenmediğini döndürür."""
        for start_ln in self._folded_lines:
            region = self._fold_regions.get(start_ln)
            if region is not None and start_ln < line_no <= region.end_line:
                return True
        return False

    def _clear_all_fold_badges(self) -> None:
        """Oluşturulmuş tüm yüzer katlama özet rozetlerini yok eder."""
        for lbl in list(self._fold_badges.values()):
            try:
                lbl.destroy()
            except tk.TclError:
                pass
        self._fold_badges.clear()

    def _refresh_fold_badges(self) -> None:
        """Aktif katlı satırlar için kod tamponuna dokunmadan tıklanabilir `... (N satır)` rozetlerini konumlandırır."""
        stale = [ln for ln in self._fold_badges if ln not in self._folded_lines or ln not in self._fold_regions]
        for ln in stale:
            lbl = self._fold_badges.pop(ln)
            try:
                lbl.destroy()
            except tk.TclError:
                pass
        if not self._folded_lines:
            return
        try:
            if not self.code_text.winfo_exists():
                return
        except tk.TclError:
            return

        badge_font = ("Consolas", max(8, int(getattr(self, "font_size", 13)) - 1))
        for start_ln in sorted(self._folded_lines):
            region = self._fold_regions.get(start_ln)
            if region is None:
                continue
            lbl = self._fold_badges.get(start_ln)
            badge_text = f" ... ({region.hidden_count} satır) "
            if lbl is None or not lbl.winfo_exists() or lbl.master is not self.code_text:
                if lbl is not None:
                    try:
                        lbl.destroy()
                    except tk.TclError:
                        pass
                lbl = tk.Label(
                    self.code_text,
                    text=badge_text,
                    bg="#2d333b",
                    fg="#90caf9",
                    font=badge_font,
                    bd=1,
                    relief="solid",
                    highlightthickness=0,
                    cursor="hand2",
                    padx=2,
                    pady=0,
                )
                lbl.bind("<Button-1>", lambda _e, s=start_ln: self.unfold_at_line(s))
                self._fold_badges[start_ln] = lbl
            else:
                lbl.configure(text=badge_text, font=badge_font)

            if self._is_line_hidden_by_fold(start_ln):
                lbl.place_forget()
                continue
            try:
                bbox = self.code_text.bbox(f"{start_ln}.end")
            except tk.TclError:
                bbox = None
            if not bbox:
                lbl.place_forget()
                continue
            x, y, w, _h = bbox
            lbl.place(x=x + w + 8, y=y)

    def refresh_fold_regions(self, preserve_folded: bool = True) -> None:
        """Aktif kod içeriğinden katlanabilir bölgeleri yeniden hesaplar ve oluk ile rozetleri günceller."""
        try:
            source = self.code_text.get("1.0", "end-1c")
        except tk.TclError:
            return
        new_regions = extract_python_fold_regions(source)
        self._fold_regions = new_regions
        if preserve_folded:
            kept = remap_folded_lines(self._folded_lines, new_regions)
            removed = self._folded_lines - kept
            for ln in removed:
                self._remove_fold_tags(ln)
            self._folded_lines = kept
            self._clear_folding_tags_on_widget(self.code_text)
            for ln in sorted(self._folded_lines):
                self._apply_fold_tags(ln, self._fold_regions[ln])
        else:
            self._clear_folding_tags_on_widget(self.code_text)
            self._clear_gutter_fold_tags()
            self._folded_lines.clear()
            self._clear_all_fold_badges()
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()

    def schedule_fold_refresh(self, delay_ms: int = 260) -> None:
        """Düzenleme sırasında katlama bölgelerinin gecikmeli olarak yenilenmesini zamanlar."""
        if self._fold_refresh_after_id is not None:
            try:
                self.after_cancel(self._fold_refresh_after_id)
            except tk.TclError:
                pass
            self._fold_refresh_after_id = None
        try:
            self._fold_refresh_after_id = self.after(delay_ms, self._run_scheduled_fold_refresh)
        except tk.TclError:
            pass

    def _run_scheduled_fold_refresh(self) -> None:
        """Zamanlanmış katlama bölgesi taramasını çalıştırır."""
        self._fold_refresh_after_id = None
        try:
            if self.winfo_exists():
                self.refresh_fold_regions(preserve_folded=True)
        except tk.TclError:
            pass

    def _cancel_fold_refresh(self) -> None:
        """Bekleyen gecikmeli katlama bölgesi tarama zamanlayıcısını iptal eder."""
        if self._fold_refresh_after_id is not None:
            try:
                self.after_cancel(self._fold_refresh_after_id)
            except tk.TclError:
                pass
            self._fold_refresh_after_id = None

    def _move_cursor_if_inside_fold(self, region: FoldRegion) -> None:
        """İmleç yeni katlanan satır aralığının içindeyse blok başlangıç satırına taşır."""
        try:
            cur_ln = int(str(self.code_text.index("insert")).split(".")[0])
            if region.start_line < cur_ln <= region.end_line:
                self.code_text.mark_set("insert", f"{region.start_line}.0")
        except (tk.TclError, ValueError):
            pass

    def fold_at_line(self, start_line: int) -> bool:
        """Belirtilen satırda başlayan katlanabilir bloğu katlar."""
        region = self._fold_regions.get(int(start_line))
        if region is None:
            return False
        if region.start_line in self._folded_lines:
            return False
        self._folded_lines.add(region.start_line)
        self._apply_fold_tags(region.start_line, region)
        self._move_cursor_if_inside_fold(region)
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return True

    def unfold_at_line(self, start_line: int) -> bool:
        """Belirtilen satırdan başlayan katlı bloğu açar."""
        ln = int(start_line)
        if ln not in self._folded_lines:
            return False
        self._folded_lines.discard(ln)
        self._remove_fold_tags(ln)
        lbl = self._fold_badges.pop(ln, None)
        if lbl is not None:
            try:
                lbl.destroy()
            except tk.TclError:
                pass
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return True

    def toggle_fold_at_line(self, start_line: int) -> bool:
        """Belirtilen satırdaki bloğun katlama durumunu tersine çevirir."""
        ln = int(start_line)
        if ln in self._folded_lines:
            return self.unfold_at_line(ln)
        return self.fold_at_line(ln)

    def ensure_line_visible(self, line_no: int) -> bool:
        """Verilen satır katlı bir bloğun içindeyse kapsayan tüm katlı blokları otomatik açar."""
        ln = int(line_no)
        to_open = [
            start_ln
            for start_ln in sorted(self._folded_lines)
            if (region := self._fold_regions.get(start_ln)) is not None and start_ln < ln <= region.end_line
        ]
        if not to_open:
            return False
        for start_ln in to_open:
            self._folded_lines.discard(start_ln)
            self._remove_fold_tags(start_ln)
            lbl = self._fold_badges.pop(start_ln, None)
            if lbl is not None:
                try:
                    lbl.destroy()
                except tk.TclError:
                    pass
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return True

    def _restore_tab_folding_state(self, folded_lines: Iterable[int]) -> None:
        """Sekme geçişi sonrası yeni sekmenin katlama bölgelerini ve kaydedilmiş katlı satırlarını uygular."""
        self._clear_all_fold_badges()
        self._clear_gutter_fold_tags()
        self._folded_lines = {int(ln) for ln in (folded_lines or ())}
        self.refresh_fold_regions(preserve_folded=True)

    def fold_current_block(self, _event=None) -> str:
        """İmlecin bulunduğu satırdaki veya onu kapsayan en içteki bloğu katlar (`Ctrl+Shift+8`)."""
        try:
            cur_ln = int(str(self.code_text.index("insert")).split(".")[0])
        except (tk.TclError, ValueError):
            return "break"
        target = find_enclosing_fold_start(self._fold_regions, cur_ln)
        if target is not None:
            self.fold_at_line(target)
        return "break"

    def unfold_current_block(self, _event=None) -> str:
        """İmlecin bulunduğu veya kapsayan katlı bloğu açar (`Ctrl+Shift+9`)."""
        try:
            cur_ln = int(str(self.code_text.index("insert")).split(".")[0])
        except (tk.TclError, ValueError):
            return "break"
        if cur_ln in self._folded_lines:
            self.unfold_at_line(cur_ln)
            return "break"
        containing = [
            start_ln
            for start_ln in self._folded_lines
            if (r := self._fold_regions.get(start_ln)) is not None and r.start_line <= cur_ln <= r.end_line
        ]
        if containing:
            self.unfold_at_line(max(containing))
        return "break"

    def fold_all_blocks(self, _event=None) -> str:
        """Belgedeki tüm katlanabilir blokları katlar."""
        if not self._fold_regions:
            self.refresh_fold_regions(preserve_folded=True)
        for start_ln, region in sorted(self._fold_regions.items()):
            self._folded_lines.add(start_ln)
            self._apply_fold_tags(start_ln, region)
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return "break"

    def unfold_all_blocks(self, _event=None) -> str:
        """Belgedeki tüm katlı blokları açar."""
        if not self._folded_lines:
            return "break"
        for start_ln in list(self._folded_lines):
            self._remove_fold_tags(start_ln)
        self._folded_lines.clear()
        self._clear_all_fold_badges()
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        return "break"

    def fold_methods_only(self, _event=None) -> str:
        """Sınıf bloklarını açık bırakıp yalnızca fonksiyon/metot (`def`) bloklarını katlar."""
        if not self._fold_regions:
            self.refresh_fold_regions(preserve_folded=True)
        self.unfold_all_blocks()
        for start_ln in filter_regions_by_kind(self._fold_regions, ("def",)):
            self._folded_lines.add(start_ln)
            self._apply_fold_tags(start_ln, self._fold_regions[start_ln])
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return "break"

    def fold_docstrings_and_imports(self, _event=None) -> str:
        """Yalnızca çok satırlı docstring ve import grubu bloklarını katlar."""
        if not self._fold_regions:
            self.refresh_fold_regions(preserve_folded=True)
        for start_ln in filter_regions_by_kind(self._fold_regions, ("docstring", "imports")):
            self._folded_lines.add(start_ln)
            self._apply_fold_tags(start_ln, self._fold_regions[start_ln])
        if hasattr(self, "_update_gutter"):
            self._update_gutter(force=True)
        self._refresh_fold_badges()
        return "break"

    def _handle_fold_keypress(self, event):
        """Türkçe Q ve US QWERTY uyumlu `Ctrl+Shift+8` (katla) / `Ctrl+Shift+9` (aç) tuşlarını yakalar."""
        state = int(getattr(event, "state", 0) or 0)
        if not ((state & 0x4) and (state & 0x1)):
            return None
        kc = getattr(event, "keycode", None)
        keysym = str(getattr(event, "keysym", "") or "").lower()
        mgr = getattr(self, "menu_manager", None)
        if kc == 56 or keysym in ("8", "parenleft", "asterisk"):
            if mgr is not None and hasattr(mgr, "is_enabled") and not mgr.is_enabled("py.view.fold.collapse"):
                return None
            return self.fold_current_block()
        if kc == 57 or keysym in ("9", "parenright"):
            if mgr is not None and hasattr(mgr, "is_enabled") and not mgr.is_enabled("py.view.fold.expand"):
                return None
            return self.unfold_current_block()
        return None

    def _highlight_current_match(self) -> None:
        """Aktif arama eşleşmesi katlı bir bloğun içindeyse önce o bloğu açıp ardından vurgular."""
        matches = getattr(self, "_search_matches", [])
        idx = getattr(self, "_search_idx", -1)
        if matches and 0 <= idx < len(matches):
            try:
                s_pos = str(matches[idx][0])
                line_no = int(s_pos.split(".")[0])
                self.ensure_line_visible(line_no)
            except (ValueError, IndexError):
                pass
        super()._highlight_current_match()
