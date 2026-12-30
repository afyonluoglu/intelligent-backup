"""Kullanım İşlemleri penceresinin sol paneli: tri-state checkbox ağacı, arama, filtre ve sağ tık anahtarı."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Set, Tuple
import customtkinter as ctk

from ib_core.ib_menu_catalog import MenuItemSpec, fold_turkish_search, strip_menu_icon
from ib_ui.explorer.ib_icons import IconProvider
from ib_ui.explorer.ib_window_utils import attach_tooltip

CHK_ON = "☑"
CHK_OFF = "☐"
CHK_PARTIAL = "⊟"
LOCK_BADGE = "[Kilitli]"


class MenuEditorTreeMixin:
    """MenuEditorDialog için sol paneldeki üç durumlu checkbox ağacını, arama ve filtreleri yöneten Mixin."""

    def _build_left_tree_panel(self, parent: Any) -> None:
        """Sol panelde arama kutusu, sağ tık özelleştirme anahtarı, hızlı düğmeler ve Treeview ağacını oluşturur."""
        left = ctk.CTkFrame(parent, corner_radius=8)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        # Arama kutusu
        search_row = ctk.CTkFrame(left, fg_color="transparent")
        search_row.pack(fill="x", padx=10, pady=(10, 4))
        self.search_var = tk.StringVar(value="")
        self.search_entry = ctk.CTkEntry(
            search_row,
            textvariable=self.search_var,
            placeholder_text="🔍 Menü veya kısayol ara... (İ/i, Ctrl+P, OCR)",
            height=30,
        )
        self.search_entry.pack(fill="x", side="left", expand=True)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._rebuild_tree(preserve_open=False))

        # Sağ tıklama menülerini de özelleştir anahtarı
        self.customize_ctx_var = tk.BooleanVar(value=False)
        self.customize_ctx_chk = ctk.CTkCheckBox(
            left,
            text="Sağ tıklama menülerini de özelleştir",
            variable=self.customize_ctx_var,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_context_toggle_changed,
        )
        self.customize_ctx_chk.pack(anchor="w", padx=12, pady=(4, 4))

        # Hızlı düğmeler
        self._tree_tooltips = []
        btn_row = ctk.CTkFrame(left, fg_color="transparent")
        btn_row.pack(fill="x", padx=10, pady=(0, 4))
        self.btn_select_all = ctk.CTkButton(btn_row, text="Tümünü Seç", width=92, height=26, command=self._select_all_visible)
        self.btn_select_all.pack(side="left", padx=(0, 4))
        self.btn_deselect_all = ctk.CTkButton(btn_row, text="Kaldır", width=70, height=26, fg_color="#455a64", hover_color="#546e7a", command=self._deselect_all_visible)
        self.btn_deselect_all.pack(side="left", padx=(0, 4))
        self.btn_expand_all = ctk.CTkButton(btn_row, text="Aç", width=50, height=26, fg_color="#37474f", hover_color="#455a64", command=self._expand_all)
        self.btn_expand_all.pack(side="left", padx=(0, 4))
        self.btn_collapse_all = ctk.CTkButton(btn_row, text="Kapat", width=60, height=26, fg_color="#37474f", hover_color="#455a64", command=self._collapse_all)
        self.btn_collapse_all.pack(side="left")
        for w, title, desc in (
            (self.btn_select_all, "Tümünü Seç", "Görünen tüm menü seçeneklerini işaretleyerek aktif hale getirir."),
            (self.btn_deselect_all, "Seçimleri Kaldır", "Kilitli olmayan tüm görünen menü seçeneklerinin işaretini kaldırır (kapatır)."),
            (self.btn_expand_all, "Dalları Aç", "Ağaçtaki tüm ekran ve menü dallarını tek tıkla genişletir."),
            (self.btn_collapse_all, "Dalları Kapat", "Ağaçtaki tüm ekran ve menü dallarını tek tıkla daraltır."),
        ):
            self._tree_tooltips.append(attach_tooltip(w, title=title, description=desc))

        # Filtre radyo düğmeleri
        flt_row = ctk.CTkFrame(left, fg_color="transparent")
        flt_row.pack(fill="x", padx=12, pady=(0, 6))
        ctk.CTkLabel(flt_row, text="Filtre:", font=ctk.CTkFont(size=12)).pack(side="left", padx=(0, 8))
        self.filter_mode_var = tk.StringVar(value="all")
        for val, lbl in (("all", "Tümü"), ("enabled", "Açık"), ("disabled", "Kapalı")):
            ctk.CTkRadioButton(
                flt_row,
                text=lbl,
                variable=self.filter_mode_var,
                value=val,
                command=lambda: self._rebuild_tree(preserve_open=True),
            ).pack(side="left", padx=(0, 12))

        # Treeview kapsayıcı
        tree_wrap = tk.Frame(left, bg="#222222")
        tree_wrap.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        scroll_y = ttk.Scrollbar(tree_wrap)
        scroll_y.pack(side="right", fill="y")

        style = ttk.Style()
        style.configure("MenuEditor.Treeview", font=("Segoe UI", 13), rowheight=32)

        self.menu_tree = ttk.Treeview(
            tree_wrap,
            show="tree",
            selectmode="browse",
            style="MenuEditor.Treeview",
            yscrollcommand=scroll_y.set,
        )
        self.menu_tree.pack(side="left", fill="both", expand=True)
        scroll_y.config(command=self.menu_tree.yview)

        self.menu_tree.tag_configure("group_node", foreground="#e6edf3")
        self.menu_tree.tag_configure("disabled_item", foreground="#9e9e9e")
        self.menu_tree.tag_configure("locked_item", foreground="#81c784")
        self.menu_tree.tag_configure("info_node", foreground="#90caf9")

        self.menu_tree.bind("<Button-1>", self._on_tree_click)
        self.menu_tree.bind("<space>", self._on_tree_space)
        self.menu_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

    def _on_context_toggle_changed(self) -> None:
        """Sağ tıklama özelleştirme checkbox'ı değiştiğinde seçimleri koruyarak ağacı yeniler."""
        self._set_dirty(True)
        self._rebuild_tree(preserve_open=True)
        self._update_context_toggle_label()

    def _update_context_toggle_label(self) -> None:
        """Kapalı sağ tık öğesi varsa checkbox etiketine '(N kapalı)' bilgisini ekler."""
        ctx_ids = {
            it.item_id
            for it in self.catalog.get_items(surface="context", selectable_only=True)
            if not it.locked
        }
        closed_cnt = sum(1 for i in ctx_ids if i in self._disabled_ids)
        base_txt = "Sağ tıklama menülerini de özelleştir"
        if closed_cnt > 0:
            self.customize_ctx_chk.configure(text=f"{base_txt} ({closed_cnt} kapalı)")
        else:
            self.customize_ctx_chk.configure(text=base_txt)

    def _compute_group_state(self, item_ids: List[str]) -> Tuple[str, int, int]:
        """Öğe kimliği listesi için (tri-state simgesi, açık sayı, toplam sayı) döndürür."""
        total = len(item_ids)
        if total == 0:
            return CHK_ON, 0, 0
        enabled = sum(1 for i in item_ids if not self._is_item_disabled(i))
        if enabled == total:
            return CHK_ON, enabled, total
        if enabled == 0:
            return CHK_OFF, 0, total
        return CHK_PARTIAL, enabled, total

    def _is_item_disabled(self, item_id: str) -> bool:
        """Öğenin çalışma kopyasında kapalı olup olmadığını (kilitli öğeler daima açık) döndürür."""
        spec = self.catalog.get_item(item_id)
        if spec is not None and spec.locked:
            return False
        return item_id in self._disabled_ids

    def _item_matches_filters(self, spec: MenuItemSpec, query_folded: str, flt_mode: str) -> bool:
        """Öğenin Türkçe arama ve Tümü/Açık/Kapalı filtresine uyup uymadığını döndürür."""
        if query_folded and not spec.matches_query(query_folded):
            return False
        is_dis = self._is_item_disabled(spec.item_id)
        if flt_mode == "enabled" and is_dis:
            return False
        if flt_mode == "disabled" and not is_dis:
            return False
        return True

    def _get_checkbox_icon(self, state_sym: str) -> Any:
        """Üç durumlu checkbox simgesini projedeki dolgun 18x18 PNG ikonuna (chk_on/chk_off/chk_partial) eşler."""
        icon_key = "chk_on" if state_sym == CHK_ON else ("chk_off" if state_sym == CHK_OFF else "chk_partial")
        return IconProvider.get_icon(self, icon_key)

    def _format_leaf_text(self, spec: MenuItemSpec) -> str:
        """Tek bir menü öğesi için ikonsuz etiket, tekrarsız kısayol ve kilit rozetli ağaç satır metni üretir."""
        clean_lbl = strip_menu_icon(spec.label or spec.item_id)
        parts = [f" {clean_lbl}"]
        if spec.accelerator and f"({spec.accelerator})".lower() not in clean_lbl.lower():
            parts.append(f"({spec.accelerator})")
        if spec.locked:
            parts.append(f"  {LOCK_BADGE}")
        return " ".join(parts)

    def _rebuild_tree(self, preserve_open: bool = True) -> None:
        """Katalog, arama, filtre ve sağ tık checkbox'ına göre Treeview ağacını yeniden çizer."""
        open_states: Dict[str, bool] = {}
        if preserve_open:
            def _save_open(node_id: str) -> None:
                open_states[node_id] = bool(self.menu_tree.item(node_id, "open"))
                for ch in self.menu_tree.get_children(node_id):
                    _save_open(ch)
            for root_id in self.menu_tree.get_children():
                _save_open(root_id)

        self.menu_tree.delete(*self.menu_tree.get_children())
        self._node_item_map: Dict[str, str] = {}
        self._node_group_ids: Dict[str, List[str]] = {}

        include_ctx = bool(self.customize_ctx_var.get())
        query_folded = fold_turkish_search(self.search_var.get())
        flt_mode = str(self.filter_mode_var.get() or "all")

        screens = self.catalog.list_screens(include_context_only=include_ctx)
        if not screens:
            self.menu_tree.insert(
                "",
                "end",
                iid="__empty__",
                text="Ekran menüleri Paket 3A/3B/4A/4B ile bu ağaca otomatik dolacaktır.",
                tags=("info_node",),
            )
            self._update_context_toggle_label()
            self._update_status_summary()
            return

        for screen in screens:
            raw_items = self.catalog.get_items(screen_id=screen.screen_id, selectable_only=True)
            if not include_ctx:
                raw_items = [it for it in raw_items if it.surface == "menubar"]
            filtered = [it for it in raw_items if self._item_matches_filters(it, query_folded, flt_mode)]
            if not filtered:
                continue

            scr_ids = [it.item_id for it in filtered]
            scr_mark, scr_on, scr_tot = self._compute_group_state(scr_ids)
            scr_iid = f"scr::{screen.screen_id}"
            self.menu_tree.insert(
                "",
                "end",
                iid=scr_iid,
                text=f" {screen.title} ({scr_on}/{scr_tot})",
                image=self._get_checkbox_icon(scr_mark),
                open=open_states.get(scr_iid, True if query_folded else screen.screen_id == screens[0].screen_id),
                tags=("group_node",),
            )
            self._node_group_ids[scr_iid] = scr_ids

            menubar_items = [it for it in filtered if it.surface == "menubar"]
            ctx_items = [it for it in filtered if it.surface == "context"]

            if include_ctx and menubar_items and ctx_items:
                mb_parent = self._insert_group_node(scr_iid, f"surf::{screen.screen_id}::mb", "Üst Menü", menubar_items, open_states, bool(query_folded))
                self._populate_grouped_items(mb_parent, menubar_items, open_states, bool(query_folded), f"mb::{screen.screen_id}")
                cx_parent = self._insert_group_node(scr_iid, f"surf::{screen.screen_id}::ctx", "Sağ Tık Menüleri", ctx_items, open_states, bool(query_folded))
                self._populate_grouped_items(cx_parent, ctx_items, open_states, bool(query_folded), f"ctx::{screen.screen_id}")
            else:
                if menubar_items:
                    self._populate_grouped_items(scr_iid, menubar_items, open_states, bool(query_folded), f"mb::{screen.screen_id}")
                if ctx_items:
                    cx_parent = (
                        self._insert_group_node(scr_iid, f"surf::{screen.screen_id}::ctx", "Sağ Tık Menüleri", ctx_items, open_states, bool(query_folded))
                        if screen.has_menubar
                        else scr_iid
                    )
                    self._populate_grouped_items(cx_parent, ctx_items, open_states, bool(query_folded), f"ctx::{screen.screen_id}")

        self._update_context_toggle_label()
        self._update_status_summary()

    def _insert_group_node(
        self,
        parent_iid: str,
        node_iid: str,
        title: str,
        items: List[MenuItemSpec],
        open_states: Dict[str, bool],
        force_open: bool,
    ) -> str:
        """Tri-state ve canlı sayaçlı ara grup düğümü ekler."""
        ids = [it.item_id for it in items]
        mark, on_c, tot_c = self._compute_group_state(ids)
        self.menu_tree.insert(
            parent_iid,
            "end",
            iid=node_iid,
            text=f" {title} ({on_c}/{tot_c})",
            image=self._get_checkbox_icon(mark),
            open=open_states.get(node_iid, True if force_open else True),
            tags=("group_node",),
        )
        self._node_group_ids[node_iid] = ids
        return node_iid

    def _populate_grouped_items(
        self,
        parent_iid: str,
        items: List[MenuItemSpec],
        open_states: Dict[str, bool],
        force_open: bool,
        prefix: str,
    ) -> None:
        """Öğe listesini menu_group başlıkları altında ağaca yerleştirir."""
        groups: Dict[str, List[MenuItemSpec]] = {}
        for it in items:
            grp = it.menu_group or "Genel"
            groups.setdefault(grp, []).append(it)
        for grp_name, grp_items in groups.items():
            grp_iid = f"grp::{prefix}::{grp_name}"
            self._insert_group_node(parent_iid, grp_iid, grp_name, grp_items, open_states, force_open)
            for spec in grp_items:
                leaf_iid = f"item::{spec.item_id}"
                is_dis = self._is_item_disabled(spec.item_id)
                tag = "locked_item" if spec.locked else ("disabled_item" if is_dis else "group_node")
                self.menu_tree.insert(
                    grp_iid,
                    "end",
                    iid=leaf_iid,
                    text=self._format_leaf_text(spec),
                    image=self._get_checkbox_icon(CHK_OFF if is_dis else CHK_ON),
                    tags=(tag,),
                )
                self._node_item_map[leaf_iid] = spec.item_id

    def _on_tree_click(self, event: Any) -> Any:
        """Satırın metin/checkbox alanına tıklandığında (aç/kapa oku hariç) seçim durumunu tersine çevirir."""
        elem = self.menu_tree.identify_element(event.x, event.y)
        if "indicator" in str(elem):
            return None
        row_id = self.menu_tree.identify_row(event.y)
        if not row_id or row_id == "__empty__":
            return None
        self.menu_tree.selection_set(row_id)
        self._toggle_node(row_id)
        self._update_detail_card(row_id)
        return "break"

    def _on_tree_space(self, _event: Any = None) -> str:
        """Seçili ağaç satırını Space tuşuyla açar/kapatır."""
        sel = self.menu_tree.selection()
        if sel:
            self._toggle_node(sel[0])
            self._update_detail_card(sel[0])
        return "break"

    def _on_tree_select(self, _event: Any = None) -> None:
        """Ağaç seçimi değiştiğinde sağ alttaki detay kartını günceller."""
        sel = self.menu_tree.selection()
        if sel:
            self._update_detail_card(sel[0])

    def _toggle_node(self, iid: str) -> bool:
        """Tek bir öğenin veya bir üst grubun işaret durumunu (kilitlileri koruyarak) değiştirir."""
        locked_ids = self.catalog.get_locked_item_ids()
        if iid in self._node_item_map:
            item_id = self._node_item_map[iid]
            if item_id in locked_ids:
                self._set_status_notice(f"🔒 '{item_id}' zorunlu bir seçenektir, kapatılamaz.")
                return False
            if item_id in self._disabled_ids:
                self._disabled_ids.discard(item_id)
            else:
                self._disabled_ids.add(item_id)
            self._set_dirty(True)
            self._rebuild_tree(preserve_open=True)
            return True

        group_ids = self._node_group_ids.get(iid)
        if not group_ids:
            return False
        mutable = [i for i in group_ids if i not in locked_ids]
        if not mutable:
            self._set_status_notice("🔒 Bu gruptaki tüm öğeler zorunludur, kapatılamaz.")
            return False
        any_disabled = any(i in self._disabled_ids for i in mutable)
        if any_disabled:
            for i in mutable:
                self._disabled_ids.discard(i)
        else:
            for i in mutable:
                self._disabled_ids.add(i)
        self._set_dirty(True)
        self._rebuild_tree(preserve_open=True)
        return True

    def _select_all_visible(self) -> None:
        """Mevcut görünümdeki tüm öğeleri işaretler (açar)."""
        target_ids: Set[str] = set()
        for item_id in self._node_item_map.values():
            target_ids.add(item_id)
        for i in target_ids:
            self._disabled_ids.discard(i)
        self._set_dirty(True)
        self._rebuild_tree(preserve_open=True)

    def _deselect_all_visible(self) -> None:
        """Mevcut görünümdeki kilitli olmayan tüm öğelerin işaretini kaldırır (kapatır)."""
        locked_ids = self.catalog.get_locked_item_ids()
        for item_id in self._node_item_map.values():
            if item_id not in locked_ids:
                self._disabled_ids.add(item_id)
        self._set_dirty(True)
        self._rebuild_tree(preserve_open=True)

    def _expand_all(self) -> None:
        """Ağaçtaki tüm düğümleri açar."""
        def _open_rec(nid: str) -> None:
            self.menu_tree.item(nid, open=True)
            for ch in self.menu_tree.get_children(nid):
                _open_rec(ch)
        for rid in self.menu_tree.get_children():
            _open_rec(rid)

    def _collapse_all(self) -> None:
        """Ağaçtaki tüm düğümleri kapatır."""
        def _close_rec(nid: str) -> None:
            self.menu_tree.item(nid, open=False)
            for ch in self.menu_tree.get_children(nid):
                _close_rec(ch)
        for rid in self.menu_tree.get_children():
            _close_rec(rid)
