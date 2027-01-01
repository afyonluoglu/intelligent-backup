"""Python Editör için VS Code tarzı çoklu sekme (Multi-Tab), Yeni Boş Sekme (Ctrl+N) ve sekme yaşam döngüsü Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog
import customtkinter as ctk
from ib_editor.ib_syntax_highlighter import (
    highlight_python_syntax,
    highlight_python_syntax_range,
    setup_python_syntax_tags,
)

# Sekme şeridi görünüm sabitleri (buradan kolayca değiştirilebilir)
PY_TAB_FONT_FAMILY = "Segoe UI"
PY_TAB_FONT_SIZE = 14
PY_TAB_CLOSE_FONT_SIZE = 11
PY_TAB_BAR_HEIGHT = 34


class PyEditorTabsMixin:
    """Python editörü içinde birden fazla dosyayı bağımsız sekmelerde yönetme, açma, oluşturma ve kapatma sağlar."""

    def _init_tabs_state(self):
        """Çoklu sekme durumu ve sayaçlarını başlatır."""
        self._tabs = []
        self._active_tab_id = None
        self._next_tab_seq = 1
        self._untitled_seq = 0
        self._tab_bar_frame = None
        self._tab_buttons_wrap = None

    def get_active_tab_display_name(self):
        """Aktif sekmenin görünen dosya adını (kaydedilmemişse Adsız-N.py) döndürür."""
        if getattr(self, "file_path", ""):
            return os.path.basename(self.file_path)
        tab = self._get_tab_by_id(getattr(self, "_active_tab_id", None))
        if tab and tab.get("display_name"):
            return tab["display_name"]
        return "Adsız.py"

    def _get_tab_by_id(self, tab_id):
        """Verilen kimliğe sahip sekme kaydını döndürür."""
        for tab in getattr(self, "_tabs", []):
            if tab["id"] == tab_id:
                return tab
        return None

    def find_tab_by_path(self, file_path):
        """Aynı yerel dosya yoluna sahip açık bir sekme varsa kaydını döndürür."""
        if not file_path:
            return None
        target = os.path.normcase(os.path.abspath(file_path))
        for tab in getattr(self, "_tabs", []):
            fp = tab.get("file_path") or ""
            if fp and os.path.normcase(os.path.abspath(fp)) == target:
                return tab
        return None

    def _build_tab_bar(self):
        """Üst araç çubuğunun hemen altında VS Code tarzı sekme şeridini oluşturur."""
        self._tab_bar_frame = ctk.CTkFrame(self, fg_color="#1a1e26", height=PY_TAB_BAR_HEIGHT, corner_radius=6)
        self._tab_bar_frame.pack(fill="x", padx=10, pady=(0, 4))
        self._tab_bar_frame.pack_propagate(False)

        self._tab_buttons_wrap = tk.Frame(self._tab_bar_frame, bg="#1a1e26", bd=0)
        self._tab_buttons_wrap.pack(side="left", fill="both", expand=True, padx=(4, 4), pady=3)

        self._new_tab_btn = ctk.CTkButton(
            self._tab_bar_frame,
            text="+",
            width=26,
            height=24,
            corner_radius=4,
            fg_color="#2a313d",
            hover_color="#1f538d",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.new_untitled_tab,
        )
        self._new_tab_btn.pack(side="right", padx=(2, 6), pady=4)

    def _create_code_text_widget(self, parent_frame):
        """Sekme için tüm etiketleri, olay bağlamaları ve Undo geçmişi bağımsız bir tk.Text bileşeni oluşturur."""
        txt = tk.Text(
            parent_frame,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="#ffffff",
            selectbackground="#264f78",
            font=("Consolas", self.font_size),
            wrap="word" if getattr(self, "wrap_enabled", False) else "none",
            undo=True,
            autoseparators=True,
            maxundo=-1,
            padx=8,
            pady=6,
            bd=0,
            highlightthickness=0,
            yscrollcommand=self._sync_yscroll,
            xscrollcommand=self._sync_xscroll,
        )
        search_bold_font = ("Consolas", self.font_size, "bold")
        txt.tag_configure("search_match", background="#1565c0", foreground="#ffffff", font=search_bold_font)
        txt.tag_configure("search_current", background="#2979ff", foreground="#ffffff", font=search_bold_font)
        txt.tag_configure("search_active", background="#2979ff", foreground="#ffffff", font=search_bold_font)
        txt.tag_configure("active_line", background="#262930")
        txt.tag_configure("syntax_error_line", background="#4d1f24", underline=True)
        txt.tag_configure("line_guide_overflow", background="#2d261c")
        setup_python_syntax_tags(txt)
        txt.tag_lower("active_line")
        txt.tag_raise("line_guide_overflow")
        txt.tag_raise("syntax_error_line")
        txt.tag_raise("search_match")
        txt.tag_raise("search_current")
        txt.tag_raise("search_active")
        txt.tag_raise("sel")

        txt.bind("<Key>", self._on_code_key)
        txt.bind("<<Modified>>", self._on_text_modified)
        txt.bind("<Control-z>", self.undo_edit)
        txt.bind("<Control-Z>", self.undo_edit)
        txt.bind("<Control-y>", self.redo_edit)
        txt.bind("<Control-Y>", self.redo_edit)
        txt.bind("<Control-Shift-z>", self.redo_edit)
        txt.bind("<Control-Shift-Z>", self.redo_edit)
        txt.bind("<Control-a>", self.select_all_text)
        txt.bind("<Control-A>", self.select_all_text)
        txt.bind("<Control-x>", self.cut_selected_text)
        txt.bind("<Control-X>", self.cut_selected_text)
        txt.bind("<Control-v>", self.paste_from_clipboard)
        txt.bind("<Control-V>", self.paste_from_clipboard)
        txt.bind("<Control-space>", self.show_autocomplete_popup)
        txt.bind("<Button-1>", lambda _e: self.after(10, self._update_cursor_status))
        txt.bind("<KeyRelease>", lambda _e: self._update_cursor_status())
        txt.bind("<Button-3>", self.show_context_menu)
        txt.bind("<Configure>", lambda _e: (self._update_line_guide_ruler(), self._refresh_fold_badges() if hasattr(self, "_refresh_fold_badges") else None), add="+")

        prev_code_text = getattr(self, "code_text", None)
        self.code_text = txt
        try:
            self._bind_editor_ops_keys()
        finally:
            if prev_code_text is not None:
                self.code_text = prev_code_text
        if hasattr(self, "_bind_goto_events"):
            self._bind_goto_events(txt)
        return txt

    def _make_tab_record(self, text_widget, file_path="", display_name="", read_only=False, source_context="local", diff_line_tags=None, item_data=None):
        """Sekmenin tüm bağımsız belge durumlarını tutan kayıt sözlüğünü oluşturur."""
        tid = self._next_tab_seq
        self._next_tab_seq += 1
        dname = display_name or (os.path.basename(file_path) if file_path else f"Adsız-{tid}.py")
        return {
            "id": tid,
            "text_widget": text_widget,
            "file_path": file_path or "",
            "display_name": dname,
            "item_data": dict(item_data or {}),
            "diff_line_tags": dict(diff_line_tags or {}),
            "source_context": source_context,
            "is_protected_context": source_context in ("mtp_temp", "backup_version"),
            "read_only": bool(read_only),
            "is_dirty": False,
            "full_text": "",
            "line_count": 1,
            "word_count": 0,
            "_saved_content_hash": self._compute_content_hash(""),
            "_disk_mtime": None,
            "_disk_size": None,
            "_line_ending": "\n",
            "_file_encoding": "utf-8",
            "_encoding_warning": False,
            "_last_prompted_external_sig": None,
            "yview_first": 0.0,
            "xview_first": 0.0,
            "insert_idx": "1.0",
            "live_diff_enabled": False,
            "_backup_version_entry": None,
            "folded_lines": set(),
        }

    def _register_initial_tab(self):
        """Editör ilk açıldığında yüklenen ilk dosyayı 1. sekme olarak kaydeder."""
        tab = self._make_tab_record(
            self.code_text,
            file_path=self.file_path,
            display_name=os.path.basename(self.file_path) if self.file_path else "Adsız-1.py",
            read_only=self.read_only,
            source_context=self.source_context,
            diff_line_tags=self.diff_line_tags,
            item_data=self.item_data,
        )
        self._tabs.append(tab)
        self._active_tab_id = tab["id"]
        self._snapshot_active_tab()
        self.refresh_tab_bar()

    def _snapshot_active_tab(self):
        """Aktif belgenin pencere üzerindeki tüm durum alanlarını sekme kaydına senkronize eder."""
        tab = self._get_tab_by_id(self._active_tab_id)
        if not tab:
            return
        tab["file_path"] = self.file_path or ""
        if self.file_path:
            tab["display_name"] = os.path.basename(self.file_path)
        tab["item_data"] = dict(getattr(self, "item_data", {}) or {})
        tab["diff_line_tags"] = dict(getattr(self, "diff_line_tags", {}) or {})
        tab["source_context"] = getattr(self, "source_context", "local")
        tab["is_protected_context"] = bool(getattr(self, "is_protected_context", False))
        tab["read_only"] = bool(getattr(self, "read_only", False))
        tab["is_dirty"] = bool(getattr(self, "is_dirty", False))
        tab["full_text"] = getattr(self, "full_text", "")
        tab["line_count"] = int(getattr(self, "line_count", 1) or 1)
        tab["word_count"] = int(getattr(self, "word_count", 0) or 0)
        tab["_saved_content_hash"] = getattr(self, "_saved_content_hash", "")
        tab["_disk_mtime"] = getattr(self, "_disk_mtime", None)
        tab["_disk_size"] = getattr(self, "_disk_size", None)
        tab["_line_ending"] = getattr(self, "_line_ending", "\n")
        tab["_file_encoding"] = getattr(self, "_file_encoding", "utf-8")
        tab["_encoding_warning"] = bool(getattr(self, "_encoding_warning", False))
        tab["_last_prompted_external_sig"] = getattr(self, "_last_prompted_external_sig", None)
        tab["live_diff_enabled"] = bool(getattr(self, "live_diff_enabled", False))
        tab["_backup_version_entry"] = getattr(self, "_backup_version_entry", None)
        tab["folded_lines"] = set(getattr(self, "_folded_lines", set()))
        try:
            tab["yview_first"] = float(self.code_text.yview()[0])
            tab["xview_first"] = float(self.code_text.xview()[0])
            tab["insert_idx"] = str(self.code_text.index("insert"))
        except tk.TclError:
            pass

    def _apply_tab_to_editor(self, tab, focus_editor=True):
        """Verilen sekmenin metin bileşenini ve tüm belge alanlarını aktif editöre yükler."""
        old_tab = self._get_tab_by_id(self._active_tab_id)
        if old_tab and old_tab["id"] != tab["id"]:
            try:
                old_tab["text_widget"].pack_forget()
            except tk.TclError:
                pass

        self._active_tab_id = tab["id"]
        self.code_text = tab["text_widget"]
        self.file_path = tab["file_path"]
        self.item_data = dict(tab["item_data"])
        self.diff_line_tags = dict(tab["diff_line_tags"])
        self.source_context = tab["source_context"]
        self.is_protected_context = tab["is_protected_context"]
        self.read_only = tab["read_only"]
        self.is_dirty = tab["is_dirty"]
        self.full_text = tab["full_text"]
        self.line_count = tab["line_count"]
        self.word_count = tab["word_count"]
        self._saved_content_hash = tab["_saved_content_hash"]
        self._disk_mtime = tab["_disk_mtime"]
        self._disk_size = tab["_disk_size"]
        self._line_ending = tab["_line_ending"]
        self._file_encoding = tab["_file_encoding"]
        self._encoding_warning = tab["_encoding_warning"]
        self._last_prompted_external_sig = tab["_last_prompted_external_sig"]
        self.live_diff_enabled = tab["live_diff_enabled"]
        self._backup_version_entry = tab["_backup_version_entry"]

        if not self.code_text.winfo_ismapped():
            self.code_text.pack(fill="both", expand=True)
        self.h_scroll.config(command=self.code_text.xview)
        try:
            self.code_text.mark_set("insert", tab.get("insert_idx", "1.0"))
            self.code_text.yview_moveto(tab.get("yview_first", 0.0))
            self.code_text.xview_moveto(tab.get("xview_first", 0.0))
            self.v_scroll.set(*self.code_text.yview())
            self.h_scroll.set(*self.code_text.xview())
        except tk.TclError:
            pass

        if hasattr(self, "console_panel") and hasattr(self.console_panel, "config_bar") and self.file_path:
            fdir = os.path.dirname(os.path.abspath(self.file_path))
            if os.path.isdir(fdir):
                self.console_panel.config_bar.cwd_var.set(fdir)

        self._update_gutter(force=True)
        if hasattr(self, "_restore_tab_folding_state"):
            self._restore_tab_folding_state(tab.get("folded_lines", set()))
        self._refresh_mode_ui()
        if hasattr(self, "run_syntax_check"):
            self.run_syntax_check()
        if hasattr(self, "apply_line_length_guide"):
            self.apply_line_length_guide()
        if hasattr(self, "refresh_outline_panel") and getattr(self, "outline_visible", False):
            self.refresh_outline_panel()
        if getattr(self, "live_diff_enabled", False) and hasattr(self, "refresh_live_diff_highlights"):
            self.refresh_live_diff_highlights()
        if hasattr(self, "_sync_backup_menu_state"):
            self._sync_backup_menu_state()
        self._update_cursor_status()
        self.refresh_tab_bar()
        if focus_editor:
            try:
                self.code_text.focus_set()
            except tk.TclError:
                pass

    def switch_to_tab(self, tab_id, focus_editor=True):
        """Belirtilen sekme kimliğine geçiş yapar."""
        target = self._get_tab_by_id(tab_id)
        if not target:
            return False
        if target["id"] == self._active_tab_id:
            if focus_editor:
                try:
                    self.code_text.focus_set()
                except tk.TclError:
                    pass
            return True
        if hasattr(self, "close_autocomplete_popup"):
            self.close_autocomplete_popup()
        if hasattr(self, "_clear_goto_hover"):
            self._clear_goto_hover()
        self._snapshot_active_tab()
        self._apply_tab_to_editor(target, focus_editor=focus_editor)
        return True

    def cycle_tab(self, delta=1):
        """Ctrl+Tab / Ctrl+Shift+Tab ile açık sekmeler arasında döngüsel geçiş yapar."""
        if len(self._tabs) <= 1:
            return "break"
        cur_idx = next((i for i, t in enumerate(self._tabs) if t["id"] == self._active_tab_id), 0)
        nxt = self._tabs[(cur_idx + delta) % len(self._tabs)]
        self.switch_to_tab(nxt["id"])
        return "break"

    def new_untitled_tab(self, initial_text=""):
        """Dosya → Yeni (Ctrl+N) ile yeni boş bir Python sekmesi açar; ilk kayıtta dosya adı sorar."""
        self._snapshot_active_tab()
        self._untitled_seq += 1
        dname = f"Adsız-{self._untitled_seq}.py"
        txt = self._create_code_text_widget(self.text_stack_frame)
        tab = self._make_tab_record(
            txt,
            file_path="",
            display_name=dname,
            read_only=False,
            source_context="local",
        )
        tab["full_text"] = initial_text or ""
        tab["line_count"] = tab["full_text"].count("\n") + (1 if tab["full_text"] else 1)
        tab["_saved_content_hash"] = self._compute_content_hash("")
        tab["is_dirty"] = bool(initial_text)
        self._tabs.append(tab)

        self._apply_tab_to_editor(tab, focus_editor=True)
        self._suppress_modified = True
        try:
            self.code_text.delete("1.0", "end")
            if initial_text:
                self.code_text.insert("1.0", initial_text)
                highlight_python_syntax(self.code_text, highlight_context_vars=False)
            self.code_text.edit_reset()
        finally:
            self.code_text.edit_modified(False)
            self._suppress_modified = False
        self._update_gutter(force=True)
        if hasattr(self, "_restore_tab_folding_state"):
            self._restore_tab_folding_state(tab.get("folded_lines", set()))
        self._update_cursor_status()
        self.refresh_tab_bar()
        return tab["id"]

    def open_file_in_new_tab(self, file_path=None, read_only=None, source_context=None, target_line=None, item_data=None):
        """Belirtilen (veya dosya seçiciden seçilen) Python dosyasını yeni sekmede açar; zaten açıksa o sekmeye geçer."""
        if not file_path:
            init_dir = (
                os.path.dirname(os.path.abspath(self.file_path))
                if self.file_path
                else getattr(self, "_initial_dir", "")
            )
            chosen = filedialog.askopenfilename(
                parent=self,
                title="Python Dosyası Aç",
                initialdir=init_dir if init_dir and os.path.isdir(init_dir) else None,
                filetypes=[("Python Dosyaları", "*.py *.pyw"), ("Tüm Dosyalar", "*.*")],
            )
            if not chosen:
                return None
            file_path = chosen

        norm_path = os.path.normpath(os.path.abspath(file_path))
        existing = self.find_tab_by_path(norm_path)
        if existing:
            self.switch_to_tab(existing["id"], focus_editor=True)
            if target_line:
                self._jump_to_line_and_flash(target_line)
            return existing["id"]

        from ib_editor.ib_py_editor_dialog import detect_source_context, PROTECTED_SOURCE_CONTEXTS
        ctx = detect_source_context(norm_path, source_context=source_context)
        is_prot = ctx in PROTECTED_SOURCE_CONTEXTS
        ro = True if is_prot else (bool(read_only) if read_only is not None else False)

        self._snapshot_active_tab()
        # Aktif tab boş ise oraya değilse yeni bir sekmeye seçilen dosyayı açar
        empty_tab = next(
            (
                t for t in self._tabs
                if not t.get("file_path")
                and not t.get("is_dirty")
                and not t["text_widget"].get("1.0", "end-1c")
            ),
            None,
        )
        if empty_tab is not None:
            # Mevcut sekme boş ise, dosya için bu tab'ı kullan
            empty_tab["file_path"] = norm_path
            empty_tab["display_name"] = os.path.basename(norm_path)
            empty_tab["read_only"] = ro
            empty_tab["source_context"] = ctx
            empty_tab["is_protected_context"] = is_prot
            empty_tab["item_data"] = dict(item_data or {"name": os.path.basename(norm_path)})
            empty_tab["diff_line_tags"] = {}
            tab = empty_tab
        else:
            # Değilse Yeni bir sekme aç ve dosya için bu tab'ı kullan
            txt = self._create_code_text_widget(self.text_stack_frame)
            tab = self._make_tab_record(
                txt,
                file_path=norm_path,
                display_name=os.path.basename(norm_path),
                read_only=ro,
                source_context=ctx,
                item_data=item_data or {"name": os.path.basename(norm_path)},
            )
            self._tabs.append(tab)

        self._apply_tab_to_editor(tab, focus_editor=True)
        self._load_file_content()
        self._populate_code()
        if hasattr(self, "_refresh_backup_version_lookup"):
            self._refresh_backup_version_lookup()
        self._snapshot_active_tab()
        self._refresh_mode_ui()
        self.refresh_tab_bar()
        if target_line:
            self._jump_to_line_and_flash(target_line)
        return tab["id"]

    def close_tab(self, tab_id=None):
        """Belirtilen sekmeyi (kirliyse onay alarak) kapatır; son sekme kapanırsa pencereyi kapatır."""
        target_id = self._active_tab_id if tab_id is None else tab_id
        tab = self._get_tab_by_id(target_id)
        if not tab:
            return False

        if len(self._tabs) <= 1:
            self._on_close()
            return True

        self._snapshot_active_tab()
        if tab["is_dirty"]:
            self.switch_to_tab(tab["id"], focus_editor=False)
            if not self._prompt_save_dirty_current_tab():
                return False

        idx = next((i for i, t in enumerate(self._tabs) if t["id"] == tab["id"]), 0)
        was_active = (tab["id"] == self._active_tab_id)
        try:
            tab["text_widget"].pack_forget()
            tab["text_widget"].destroy()
        except tk.TclError:
            pass
        self._tabs.pop(idx)

        if was_active:
            next_tab = self._tabs[min(idx, len(self._tabs) - 1)]
            self._active_tab_id = None
            self._apply_tab_to_editor(next_tab, focus_editor=True)
        else:
            self.refresh_tab_bar()
        return True

    def _sync_active_tab_metadata(self):
        """Aktif sekmenin başlık, kirli durum ve dosya yolu bilgisini sekme şeridine anında yansıtır."""
        self._snapshot_active_tab()
        self.refresh_tab_bar()

    def refresh_tab_bar(self):
        """Sekme şeridindeki tüm açık sekme düğmelerini aktif vurgusu ve kapatma (×) düğmesiyle yeniler."""
        wrap = getattr(self, "_tab_buttons_wrap", None)
        if wrap is None:
            return
        try:
            if not wrap.winfo_exists():
                return
        except tk.TclError:
            return

        for child in list(wrap.winfo_children()):
            try:
                child.destroy()
            except tk.TclError:
                pass

        is_ro = bool(getattr(self, "read_only", False))
        new_btn = getattr(self, "_new_tab_btn", None)
        if new_btn is not None:
            if is_ro:
                if new_btn.winfo_manager():
                    new_btn.pack_forget()
            elif not new_btn.winfo_manager():
                new_btn.pack(side="right", padx=(2, 6), pady=4)

        bar = getattr(self, "_tab_bar_frame", None)
        if bar is not None:
            show_bar = (not is_ro) or (len(self._tabs) > 1)
            if show_bar:
                if not bar.winfo_manager():
                    before_w = (
                        self.replace_bar
                        if getattr(self, "replace_bar_visible", False) and getattr(self, "replace_bar", None)
                        else getattr(self, "main_paned", None)
                    )
                    if before_w is not None and before_w.winfo_manager():
                        bar.pack(fill="x", padx=10, pady=(0, 4), before=before_w)
                    else:
                        bar.pack(fill="x", padx=10, pady=(0, 4))
            elif bar.winfo_manager():
                bar.pack_forget()

        for tab in self._tabs:
            is_act = (tab["id"] == self._active_tab_id)
            bg_c = "#1f538d" if is_act else "#262c36"
            fg_c = "#ffffff" if is_act else "#c9d1d9"
            pill = tk.Frame(wrap, bg=bg_c, bd=0, highlightthickness=1, highlightbackground="#3b4658" if not is_act else "#58a6ff")
            pill.pack(side="left", padx=(0, 4), fill="y")

            dirty_mark = "* " if tab.get("is_dirty") else ""
            ro_mark = "🔒 " if tab.get("read_only") else "🐍 "
            lbl_txt = f"{ro_mark}{dirty_mark}{tab['display_name']}"
            lbl = tk.Label(
                pill,
                text=lbl_txt,
                bg=bg_c,
                fg=fg_c,
                font=(PY_TAB_FONT_FAMILY, PY_TAB_FONT_SIZE, "bold" if is_act else "normal"),
                padx=8,
                pady=2,
                cursor="hand2",
            )
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda _e, tid=tab["id"]: self.switch_to_tab(tid))
            lbl.bind("<Button-2>", lambda _e, tid=tab["id"]: self.close_tab(tid))

            x_btn = tk.Label(
                pill,
                text="×",
                bg=bg_c,
                fg="#d0d7de" if is_act else "#8b949e",
                font=(PY_TAB_FONT_FAMILY, PY_TAB_CLOSE_FONT_SIZE, "bold"),
                padx=5,
                pady=1,
                cursor="hand2",
            )
            x_btn.pack(side="left")
            x_btn.bind("<Button-1>", lambda _e, tid=tab["id"]: self.close_tab(tid))
            x_btn.bind("<Enter>", lambda _e, w=x_btn: w.configure(fg="#ff6b6b"))
            x_btn.bind("<Leave>", lambda _e, w=x_btn, act=is_act: w.configure(fg="#d0d7de" if act else "#8b949e"))
