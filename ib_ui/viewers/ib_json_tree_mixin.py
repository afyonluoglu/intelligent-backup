"""JSON Editör için tembel yüklemeli (Lazy) ağaç görünümü, Bölünmüş Mod senkronizasyonu ve tıklanabilir Breadcrumb Mixin'i."""

import json
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_ui.explorer.ib_theme import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import attach_tooltip
from ib_ui.viewers.ib_json_engine import build_json_line_map, format_jsonpath

_LAZY_PLACEHOLDER_TAG = "__ib_json_lazy_placeholder__"
_MAX_EXPAND_ALL_NODES = 2500


def _format_tree_node_display(key_label, value):
    """JSON düğümü için ağaç sütun metni (etiket), tip rozeti ve kısa değer ön izlemesini döndürür."""
    if isinstance(value, dict):
        return f"{{}} {key_label}", "Nesne", f"{{{len(value)} anahtar}}"
    if isinstance(value, list):
        return f"[] {key_label}", "Dizi", f"[{len(value)} öğe]"
    if isinstance(value, bool):
        return f"◉ {key_label}", "Bool", "true" if value else "false"
    if value is None:
        return f"∅ {key_label}", "Null", "null"
    if isinstance(value, (int, float)):
        return f"# {key_label}", "Sayı", str(value)
    txt = str(value).replace("\n", "\\n")
    if len(txt) > 90:
        txt = txt[:87] + "..."
    return f'"" {key_label}', "Metin", f'"{txt}"'


class JsonTreeViewMixin:
    """Lazy ttk.Treeview JSON ağacı, Bölünmüş Mod çift yönlü senkronizasyonu ve Breadcrumb yol çubuğu sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_json_tree_state(self):
        """Ağaç görünümü, düğüm eşleme sözlükleri, görünüm modu ve Breadcrumb durumlarını başlatır."""
        self.view_mode = "split"
        self._tree_node_data = {}       # iid -> {"path": tuple, "jpath": str, "value": Any, "loaded": bool}
        self._jpath_to_iid = {}         # jpath -> iid
        self._json_line_map = {}        # jpath -> 1-based line_no
        self._selected_node_path = ()
        self._selected_jpath = "$"
        self._tree_sync_guard = False
        self._goto_flash_after_id = None
        self._table_placeholder_lbl = None

    def _build_breadcrumb_bar(self, parent_frame):
        """Seçili JSON düğümünün tıklanabilir yol kırıntılarını ve JSONPath kopyalama düğmesini oluşturur."""
        self.breadcrumb_bar = ctk.CTkFrame(parent_frame, fg_color="#1b2029", height=28, corner_radius=6)
        self.breadcrumb_bar.pack(fill="x", padx=10, pady=(0, 4))
        self.breadcrumb_bar.pack_propagate(False)

        ctk.CTkLabel(
            self.breadcrumb_bar, text="🧭", font=ctk.CTkFont(size=12), text_color="#90caf9",
        ).pack(side="left", padx=(8, 4))

        self._breadcrumb_crumbs_frame = tk.Frame(self.breadcrumb_bar, bg="#1b2029", bd=0)
        self._breadcrumb_crumbs_frame.pack(side="left", fill="both", expand=True, pady=2)

        self.breadcrumb_copy_btn = ctk.CTkButton(
            self.breadcrumb_bar,
            text="📋 $",
            width=58,
            height=22,
            fg_color="#2a313d",
            hover_color="#1f538d",
            font=ctk.CTkFont(family="Consolas", size=11, weight="bold"),
            command=self.copy_selected_jsonpath,
        )
        self.breadcrumb_copy_btn.pack(side="right", padx=(4, 6), pady=3)
        attach_tooltip(
            self.breadcrumb_copy_btn,
            "JSONPath Kopyala",
            "Seçili düğümün standart JSONPath ifadesini panoya kopyalar.",
            "$.profiles[0].rules[2].target_dir",
        )
        self._render_breadcrumb(())

    def _build_split_workspace(self, parent_frame):
        """Sol Lazy Ağaç + Sağ Ham Kod Bölünmüş Mod alanını ve görünüm çerçevelerini oluşturur."""
        self.workspace_frame = tk.Frame(parent_frame, bg="#1e1e1e", bd=0)
        self.workspace_frame.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        self.split_paned = tk.PanedWindow(
            self.workspace_frame,
            orient="horizontal",
            bg="#232730",
            sashwidth=5,
            sashrelief="flat",
            bd=0,
        )
        self.split_paned.pack(fill="both", expand=True)

        # Sol: Ağaç Paneli
        self.tree_panel_frame = tk.Frame(self.split_paned, bg="#181c23", bd=0)
        self._build_json_tree_widget(self.tree_panel_frame)

        # Sağ: Ham Kod Paneli
        self.code_panel_frame = tk.Frame(self.split_paned, bg="#1e1e1e", bd=0)
        self._create_json_code_area(self.code_panel_frame)

        # Tablo Görünümü Kapsayıcısı (sıralanabilir/filtrelenebilir nesne dizisi tablosu)
        self.table_panel_frame = tk.Frame(self.workspace_frame, bg="#181c23", bd=0)
        if hasattr(self, "_build_table_view_ui"):
            self._build_table_view_ui(self.table_panel_frame)

        self.set_view_mode("split", initial=True)

    def _build_json_tree_widget(self, parent_frame):
        """Koyu temalı, 3 sütunlu (Düğüm, Tip, Değer) Lazy ttk.Treeview bileşenini oluşturur."""
        style = ttk.Style()
        style_name = "IBJsonTree.Treeview"
        tree_font_sz = max(10, int(getattr(self, "font_size", 13)) - 1)
        style.configure(
            style_name,
            background="#181c23",
            foreground="#e6edf3",
            fieldbackground="#181c23",
            rowheight=max(24, tree_font_sz + 13),
            font=("Segoe UI", tree_font_sz),
        )
        style.map(style_name, background=[("selected", "#1f538d")], foreground=[("selected", "#ffffff")])
        apply_treeview_heading_style(
            style,
            f"{style_name}.Heading",
            font=("Segoe UI", max(10, tree_font_sz), "bold"),
            background="#232730",
            foreground="#90caf9",
        )

        self.json_tree = ttk.Treeview(
            parent_frame,
            columns=("type", "value"),
            show="tree headings",
            selectmode="browse",
            style=style_name,
        )
        self.json_tree.heading("#0", text="Anahtar / Öğe", anchor="w")
        self.json_tree.heading("type", text="Tip", anchor="w")
        self.json_tree.heading("value", text="Değer", anchor="w")
        self.json_tree.column("#0", width=190, minwidth=110, stretch=True)
        self.json_tree.column("type", width=68, minwidth=54, stretch=False)
        self.json_tree.column("value", width=180, minwidth=90, stretch=True)

        self.json_tree.tag_configure("t_obj", foreground="#ffd54f")
        self.json_tree.tag_configure("t_arr", foreground="#4dd0e1")
        self.json_tree.tag_configure("t_str", foreground="#a5d6a7")
        self.json_tree.tag_configure("t_num", foreground="#ffb74d")
        self.json_tree.tag_configure("t_bool", foreground="#c792ea")
        self.json_tree.tag_configure("t_null", foreground="#ef9a9a")

        vsb = ttk.Scrollbar(parent_frame, orient="vertical", command=self.json_tree.yview)
        hsb = ttk.Scrollbar(parent_frame, orient="horizontal", command=self.json_tree.xview)
        self.json_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.json_tree.pack(side="left", fill="both", expand=True)

        self.json_tree.bind("<<TreeviewOpen>>", self._on_tree_node_open)
        self.json_tree.bind("<<TreeviewSelect>>", self._on_tree_node_select)
        self.json_tree.bind("<Double-1>", self._on_tree_double_click)
        self.json_tree.bind("<Button-3>", self._show_tree_context_menu)

    def _on_tree_double_click(self, event=None):
        """Ağaçta yaprak düğüme çift tıklandığında (düzenleme modunda) değer düzenleme penceresini açar."""
        if getattr(self, "read_only", False):
            return
        sel = self.json_tree.selection()
        if not sel or sel[0] not in self._tree_node_data:
            return
        val = self._tree_node_data[sel[0]]["value"]
        if not isinstance(val, (dict, list)) and hasattr(self, "edit_tree_node_action"):
            self.edit_tree_node_action()

    def set_view_mode(self, mode, initial=False):
        """Görünüm modunu ('split', 'tree', 'code' veya 'table') uygular ve üst araç çubuğunu günceller."""
        valid = ("split", "tree", "code", "table")
        target = mode if mode in valid else "split"
        self.view_mode = target

        for pane in list(self.split_paned.panes()):
            try:
                self.split_paned.forget(pane)
            except tk.TclError:
                pass
        self.table_panel_frame.pack_forget()

        if target == "table":
            self.split_paned.pack_forget()
            self.table_panel_frame.pack(fill="both", expand=True)
            if hasattr(self, "refresh_table_view"):
                self.refresh_table_view()
        else:
            if not self.split_paned.winfo_ismapped():
                self.split_paned.pack(fill="both", expand=True)
            if target == "split":
                self.split_paned.add(self.tree_panel_frame, minsize=220, width=380, stretch="never")
                self.split_paned.add(self.code_panel_frame, minsize=260, stretch="always")
            elif target == "tree":
                self.split_paned.add(self.tree_panel_frame, minsize=220, stretch="always")
            else:
                self.split_paned.add(self.code_panel_frame, minsize=260, stretch="always")

        if not initial and hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()

    def _capture_open_tree_jpaths(self):
        """Yenileme öncesinde ağaçta açık olan düğümlerin JSONPath kümesini kaydeder."""
        open_paths = set()
        if not hasattr(self, "json_tree"):
            return open_paths
        for iid, meta in self._tree_node_data.items():
            try:
                if self.json_tree.exists(iid) and bool(self.json_tree.item(iid, "open")):
                    open_paths.add(meta["jpath"])
            except tk.TclError:
                pass
        return open_paths

    def refresh_json_tree(self, data, raw_text=None):
        """Geçerli JSON verisinden kök düğümü ve ilk katmanı tembel (Lazy) olarak yükler; açık yolları korur."""
        if not hasattr(self, "json_tree"):
            return
        prev_open = self._capture_open_tree_jpaths()
        prev_sel = getattr(self, "_selected_jpath", "$")
        self._tree_sync_guard = True
        try:
            self.json_tree.delete(*self.json_tree.get_children())
            self._tree_node_data.clear()
            self._jpath_to_iid.clear()
            if raw_text is not None:
                self._json_line_map = build_json_line_map(raw_text)

            root_iid = self._insert_tree_node("", "root", data, ())
            self._populate_tree_children(root_iid)
            self.json_tree.item(root_iid, open=True)

            # Daha önce açık olan alt yolları sıralı derinlikle yeniden aç
            for jp in sorted(prev_open, key=len):
                if jp == "$":
                    continue
                iid = self._jpath_to_iid.get(jp)
                if iid and self.json_tree.exists(iid):
                    self._populate_tree_children(iid)
                    self.json_tree.item(iid, open=True)

            sel_iid = self._jpath_to_iid.get(prev_sel) or root_iid
            if sel_iid and self.json_tree.exists(sel_iid):
                self.json_tree.selection_set(sel_iid)
                self._selected_node_path = self._tree_node_data[sel_iid]["path"]
                self._selected_jpath = self._tree_node_data[sel_iid]["jpath"]
                self._render_breadcrumb(self._selected_node_path)
        finally:
            self._tree_sync_guard = False
        if self.view_mode == "table" and hasattr(self, "refresh_table_view"):
            self.refresh_table_view()

    def _get_value_tree_tag(self, value):
        """Değerin Python tipine göre Treeview renklendirme etiketini döndürür."""
        if isinstance(value, dict):
            return "t_obj"
        if isinstance(value, list):
            return "t_arr"
        if isinstance(value, bool):
            return "t_bool"
        if value is None:
            return "t_null"
        if isinstance(value, (int, float)):
            return "t_num"
        return "t_str"

    def _insert_tree_node(self, parent_iid, key_label, value, path_tuple):
        """Tek bir JSON düğümünü ağaca ekler; konteyner ise tembel yükleme için placeholder koyar."""
        disp, t_lbl, v_lbl = _format_tree_node_display(key_label, value)
        jpath = format_jsonpath(path_tuple)
        iid = self.json_tree.insert(
            parent_iid,
            "end",
            text=disp,
            values=(t_lbl, v_lbl),
            tags=(self._get_value_tree_tag(value),),
        )
        is_container = isinstance(value, (dict, list)) and len(value) > 0
        self._tree_node_data[iid] = {
            "path": path_tuple,
            "jpath": jpath,
            "value": value,
            "loaded": not is_container,
        }
        self._jpath_to_iid[jpath] = iid
        if is_container:
            self.json_tree.insert(iid, "end", text="⏳ Yükleniyor...", tags=(_LAZY_PLACEHOLDER_TAG,))
        return iid

    def _populate_tree_children(self, iid):
        """Tembel yüklenen bir konteyner düğümün gerçek çocuklarını ilk açılışta ağaca ekler."""
        meta = self._tree_node_data.get(iid)
        if not meta or meta["loaded"]:
            return
        meta["loaded"] = True
        for child_id in self.json_tree.get_children(iid):
            if _LAZY_PLACEHOLDER_TAG in (self.json_tree.item(child_id, "tags") or ()):
                self.json_tree.delete(child_id)
        val = meta["value"]
        base_path = meta["path"]
        if isinstance(val, dict):
            for k, v in val.items():
                self._insert_tree_node(iid, str(k), v, base_path + (str(k),))
        elif isinstance(val, list):
            for idx, item in enumerate(val):
                self._insert_tree_node(iid, f"[{idx}]", item, base_path + (idx,))

    def _on_tree_node_open(self, _event=None):
        """Ağaçta bir düğüm açıldığında tembel çocuklarını yükler."""
        focused = self.json_tree.focus()
        if focused:
            self._populate_tree_children(focused)

    def _on_tree_node_select(self, _event=None):
        """Ağaçta bir düğüm seçildiğinde Breadcrumb'ı günceller ve Bölünmüş Modda kod satırına atlar."""
        if self._tree_sync_guard:
            return
        sel = self.json_tree.selection()
        if not sel:
            return
        iid = sel[0]
        meta = self._tree_node_data.get(iid)
        if not meta:
            return
        self._selected_node_path = meta["path"]
        self._selected_jpath = meta["jpath"]
        self._render_breadcrumb(meta["path"])
        if self.view_mode == "split":
            target_line = self._json_line_map.get(meta["jpath"])
            if target_line:
                self._jump_code_to_line_and_flash(target_line)

    def _jump_code_to_line_and_flash(self, line_no):
        """Sağdaki kod editöründe belirtilen satıra zıplar ve kısa süreli mavi vurgu uygular."""
        try:
            target = max(1, min(max(1, int(self.line_count)), int(line_no)))
            idx = f"{target}.0"
            self.code_text.mark_set("insert", idx)
            self.code_text.see(idx)
            self._update_cursor_status()
            self.code_text.tag_remove("goto_flash", "1.0", "end")
            self.code_text.tag_add("goto_flash", f"{target}.0", f"{target}.0 lineend+1c")
            self.code_text.tag_raise("goto_flash", "active_line")
            if self._goto_flash_after_id is not None:
                try:
                    self.after_cancel(self._goto_flash_after_id)
                except tk.TclError:
                    pass
            self._goto_flash_after_id = self.after(750, self._clear_tree_goto_flash)
        except tk.TclError:
            pass

    def _clear_tree_goto_flash(self):
        """Ağaçtan kod satırına atlama sonrası geçici vurguyu temizler."""
        self._goto_flash_after_id = None
        try:
            if self.winfo_exists():
                self.code_text.tag_remove("goto_flash", "1.0", "end")
        except tk.TclError:
            pass

    def _render_breadcrumb(self, path_tuple):
        """Seçili düğümün yol kırıntılarını tıklanabilir butonlar halinde Breadcrumb çubuğuna çizer."""
        if not hasattr(self, "_breadcrumb_crumbs_frame"):
            return
        for child in self._breadcrumb_crumbs_frame.winfo_children():
            child.destroy()

        crumbs = [("root", ())]
        acc = []
        for part in path_tuple:
            acc.append(part)
            label = f"[{part}]" if isinstance(part, int) else str(part)
            crumbs.append((label, tuple(acc)))

        for i, (lbl, target_path) in enumerate(crumbs):
            if i > 0:
                tk.Label(
                    self._breadcrumb_crumbs_frame, text="▸", bg="#1b2029", fg="#6e7681", font=("Segoe UI", 10),
                ).pack(side="left", padx=2)
            is_last = i == len(crumbs) - 1
            btn = tk.Label(
                self._breadcrumb_crumbs_frame,
                text=lbl,
                bg="#1b2029",
                fg="#90caf9" if is_last else "#cbd5e1",
                font=("Consolas", 10, "bold" if is_last else "normal"),
                cursor="hand2",
                padx=3,
            )
            btn.pack(side="left")
            btn.bind("<Button-1>", lambda _e, p=target_path: self.select_tree_node_by_path(p))

        jpath = format_jsonpath(path_tuple)
        if hasattr(self, "breadcrumb_copy_btn"):
            short = jpath if len(jpath) <= 22 else f"…{jpath[-19:]}"
            self.breadcrumb_copy_btn.configure(text=f"📋 {short}", width=max(58, min(190, len(short) * 7 + 30)))

    def select_tree_node_by_path(self, path_tuple):
        """Verilen yol tuple'ına kadar tüm ebeveynleri açıp hedef düğümü seçer ve koda zıplar."""
        if not hasattr(self, "json_tree"):
            return False
        cur_path = ()
        cur_iid = self._jpath_to_iid.get("$")
        if not cur_iid:
            return False
        for part in path_tuple:
            self._populate_tree_children(cur_iid)
            self.json_tree.item(cur_iid, open=True)
            cur_path = cur_path + (part,)
            nxt_iid = self._jpath_to_iid.get(format_jsonpath(cur_path))
            if not nxt_iid:
                break
            cur_iid = nxt_iid
        if cur_iid and self.json_tree.exists(cur_iid):
            self.json_tree.selection_set(cur_iid)
            self.json_tree.see(cur_iid)
            self._on_tree_node_select()
            return True
        return False

    def expand_all_tree_nodes(self, max_nodes=_MAX_EXPAND_ALL_NODES):
        """Ağaçtaki tüm düğümleri güvenli üst sınır dahilinde açar."""
        if not hasattr(self, "json_tree"):
            return 0
        count = 0
        queue = list(self.json_tree.get_children(""))
        while queue and count < max_nodes:
            iid = queue.pop(0)
            self._populate_tree_children(iid)
            self.json_tree.item(iid, open=True)
            count += 1
            queue.extend(self.json_tree.get_children(iid))
        return count

    def collapse_all_tree_nodes(self):
        """Kök düğümü açık bırakarak ağaçtaki tüm alt düğümleri kapatır."""
        if not hasattr(self, "json_tree"):
            return
        roots = self.json_tree.get_children("")
        for root_iid in roots:
            stack = list(self.json_tree.get_children(root_iid))
            while stack:
                iid = stack.pop()
                self.json_tree.item(iid, open=False)
                stack.extend(self.json_tree.get_children(iid))
            self.json_tree.item(root_iid, open=True)

    def copy_selected_jsonpath(self):
        """Seçili ağaç düğümünün JSONPath ifadesini panoya kopyalar."""
        jpath = getattr(self, "_selected_jpath", "$") or "$"
        try:
            self.clipboard_clear()
            self.clipboard_append(jpath)
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text=f"📋 JSONPath kopyalandı: {jpath}")
        except tk.TclError:
            pass
        return jpath

    def copy_selected_subtree_json(self):
        """Seçili ağaç düğümünün (veya tüm belgenin) biçimli JSON karşılığını panoya kopyalar."""
        sel = self.json_tree.selection() if hasattr(self, "json_tree") else ()
        val = None
        if sel and sel[0] in self._tree_node_data:
            val = self._tree_node_data[sel[0]]["value"]
        elif getattr(self, "_last_validation", None) and self._last_validation.get("valid"):
            val = self._last_validation["data"]
        if val is None and not (sel and sel[0] in self._tree_node_data):
            return ""
        text = json.dumps(val, indent=max(1, int(getattr(self, "json_indent", 2))), ensure_ascii=False)
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            if hasattr(self, "status_lbl"):
                self.status_lbl.configure(text="🧬 Seçili alt ağaç JSON olarak panoya kopyalandı")
        except tk.TclError:
            pass
        return text
