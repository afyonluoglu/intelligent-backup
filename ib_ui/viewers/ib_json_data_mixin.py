"""JSON Editör Faz 3: Etkileşimli ağaç düğümü düzenleme, Hızlı Onarım, JSONPath filtresi, Tablo Görünümü ve CSV dışa aktarma Mixin'i."""

import json
import os
import tkinter as tk
from tkinter import Menu, filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Any, cast
import customtkinter as ctk
from ib_ui.explorer.ib_theme import apply_treeview_heading_style
from ib_ui.explorer.ib_window_utils import attach_tooltip, bind_treeview_sort
from ib_ui.viewers.ib_json_engine import (
    export_table_to_csv_text,
    extract_table_dataset,
    format_jsonpath,
    mutate_json_node,
    parse_typed_json_value,
    query_json_nodes,
    repair_json_text,
    validate_json_text,
)

JSON_INDENT_SETTING_KEY = "json_editor_indent"
JSON_NODE_TYPES = ("string", "number", "boolean", "null", "object", "array")


def _detect_value_type_name(val):
    """Python değerinin JSON düğüm tip adını döndürür."""
    if isinstance(val, bool):
        return "boolean"
    if val is None:
        return "null"
    if isinstance(val, (int, float)):
        return "number"
    if isinstance(val, dict):
        return "object"
    if isinstance(val, list):
        return "array"
    return "string"


def _value_to_edit_string(val):
    """Mevcut JSON değerini düzenleme kutusunda gösterilecek metne çevirir."""
    if val is None:
        return ""
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return str(val)


def _format_table_cell(val):
    """Tablo hücresi için tek satırlık okunaklı metin veya kompakt nesne/dizi rozeti üretir."""
    if isinstance(val, dict):
        return f"{{{len(val)} anahtar}}"
    if isinstance(val, list):
        return f"[{len(val)} öğe]"
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return "null"
    s = str(val).replace("\n", " ")
    return s if len(s) <= 120 else s[:117] + "..."


class JsonDataOpsMixin:
    """Etkileşimli düğüm ekle/düzenle/sil, hızlı JSON onarım, JSONPath sorgu, Tablo Görünümü ve CSV dışa aktarma sağlar."""

    if TYPE_CHECKING:
        def __getattr__(self, name: str) -> Any: ...

    def _init_json_data_ops_state(self):
        """Faz 3 girinti tercihi, JSONPath filtre çubuğu ve Tablo Görünümü durumlarını başlatır."""
        saved_ind = self.db.get_setting(JSON_INDENT_SETTING_KEY, "2") if getattr(self, "db", None) else "2"
        self.json_indent = 4 if str(saved_ind).strip() == "4" else 2
        self.jsonpath_bar_visible = False
        self.jsonpath_query_var = ctk.StringVar()
        self._jsonpath_results = []
        self._table_dataset = None
        self._table_row_paths = {}
        self._table_filter_var = ctk.StringVar()
        self._table_tree = None

    def set_json_indent(self, spaces):
        """Pretty Print ve Tab girintisini 2 veya 4 boşluk olarak ayarlayıp SQLite veritabanına kaydeder."""
        val = 4 if int(spaces) == 4 else 2
        self.json_indent = val
        if getattr(self, "db", None):
            try:
                self.db.set_setting(JSON_INDENT_SETTING_KEY, str(val))
            except Exception:
                pass
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"✨ JSON girinti genişliği: {val} boşluk")

    # --- Hızlı JSON Onarım (F3.2) ---

    def repair_current_json(self):
        """Yorumları, tek tırnakları ve sondaki fazla virgülleri temizleyip standart JSON'a dönüştürür."""
        if getattr(self, "read_only", False):
            return False
        raw = self.code_text.get("1.0", "end-1c")
        repaired, summary, err = repair_json_text(raw, indent=self.json_indent)
        if err is not None or repaired is None:
            self.run_json_validation(interactive=True)
            messagebox.showwarning(
                "JSON Onarılamadı",
                f"Otomatik temizleme sonrası hâlâ sözdizimi hatası var (Satır {err.get('line', 1)}):\n"
                f"{err.get('msg_tr', 'Geçersiz JSON')}",
                parent=cast(Any, self),
            )
            return False
        self._minified_banner_dismissed = False
        self._replace_full_code_atomic(repaired)
        parts = []
        if summary["comments_removed"]:
            parts.append(f"{summary['comments_removed']} yorum")
        if summary["trailing_commas_removed"]:
            parts.append(f"{summary['trailing_commas_removed']} fazla virgül")
        if summary["single_quotes_fixed"]:
            parts.append(f"{summary['single_quotes_fixed']} tek tırnak")
        detail = ", ".join(parts) if parts else "biçim standartlaştırıldı"
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"🩹 JSON onarıldı ({detail})")
        return True

    # --- Etkileşimli Ağaç Düzenleme (F3.1) ---

    def _apply_tree_mutation(self, path_tuple, action, *, key=None, value=None, new_key=None):
        """Geçerli JSON verisi üzerinde düğüm ekleme/düzenleme/silme uygulayıp kodu atomik günceller."""
        if getattr(self, "read_only", False):
            return False, "Salt-okunur modda düzenlenemez."
        res = validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res["valid"]:
            self.run_json_validation(interactive=True)
            return False, "Önce mevcut JSON sözdizimi hatasını düzeltin."
        new_data, target_path, err = mutate_json_node(
            res["data"], path_tuple, action, key=key, value=value, new_key=new_key
        )
        if err is not None:
            return False, err
        formatted = json.dumps(new_data, indent=self.json_indent, ensure_ascii=False) + "\n"
        self._replace_full_code_atomic(formatted)
        self.select_tree_node_by_path(target_path)
        return True, None

    def _open_node_editor_dialog(self, title, *, show_key=True, init_key="", init_type="string", init_val=""):
        """Koyu temalı düğüm ekleme/düzenleme diyalogunu açar; onayda (key, parsed_val), iptalde None döndürür."""
        dlg = ctk.CTkToplevel(cast(Any, self))
        dlg.title(title)
        dlg.resizable(False, False)
        dlg.transient(cast(Any, self))
        w, h = 440, 270 if show_key else 225
        try:
            self.update_idletasks()
            x = self.winfo_rootx() + max((self.winfo_width() - w) // 2, 0)
            y = self.winfo_rooty() + max((self.winfo_height() - h) // 2, 0)
            dlg.geometry(f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            dlg.geometry(f"{w}x{h}")

        result: dict[str, Any] = {"out": None}
        key_var = ctk.StringVar(value=init_key)
        type_var = ctk.StringVar(value=init_type)
        val_var = ctk.StringVar(value=init_val)

        if show_key:
            ctk.CTkLabel(dlg, text="Anahtar Adı:", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", padx=16, pady=(12, 2))
            key_entry = ctk.CTkEntry(dlg, textvariable=key_var, height=30, font=ctk.CTkFont(family="Consolas", size=12))
            key_entry.pack(fill="x", padx=16, pady=(0, 6))
        else:
            key_entry = None

        ctk.CTkLabel(dlg, text="Değer Tipi:", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", padx=16, pady=(6, 2))
        type_combo = ctk.CTkComboBox(dlg, values=list(JSON_NODE_TYPES), variable=type_var, state="readonly", height=28)
        type_combo.pack(fill="x", padx=16, pady=(0, 6))

        ctk.CTkLabel(dlg, text="Değer:", font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x", padx=16, pady=(4, 2))
        val_entry = ctk.CTkEntry(dlg, textvariable=val_var, height=30, font=ctk.CTkFont(family="Consolas", size=12))
        val_entry.pack(fill="x", padx=16, pady=(0, 4))

        err_lbl = ctk.CTkLabel(dlg, text="", font=ctk.CTkFont(size=11), text_color="#ef5350", anchor="w")
        err_lbl.pack(fill="x", padx=16, pady=(2, 4))

        def _sync_val_state(_choice=None):
            if type_var.get() == "null":
                val_var.set("null")
                val_entry.configure(state="disabled")
            else:
                val_entry.configure(state="normal")
                if type_var.get() == "object" and not val_var.get().strip():
                    val_var.set("{}")
                elif type_var.get() == "array" and not val_var.get().strip():
                    val_var.set("[]")
                elif type_var.get() == "boolean" and val_var.get().strip().lower() not in ("true", "false"):
                    val_var.set("true")

        type_combo.configure(command=_sync_val_state)
        _sync_val_state()

        def _on_ok(_e=None):
            k = key_var.get().strip() if show_key else None
            if show_key and not k:
                err_lbl.configure(text="Anahtar adı boş bırakılamaz.")
                return
            ok, parsed_v, p_err = parse_typed_json_value(type_var.get(), val_var.get())
            if not ok:
                err_lbl.configure(text=p_err or "Geçersiz değer.")
                return
            result["out"] = (k, parsed_v)
            dlg.destroy()

        btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(6, 12))
        ctk.CTkButton(btn_row, text="Kaydet", width=96, fg_color="#1f538d", command=_on_ok).pack(side="right", padx=(6, 0))
        ctk.CTkButton(btn_row, text="İptal", width=84, fg_color="#455a64", command=dlg.destroy).pack(side="right")

        dlg.bind("<Return>", _on_ok)
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        dlg.grab_set()
        (key_entry or val_entry).focus_set()
        self.wait_window(dlg)
        return result["out"]

    def add_tree_node_action(self):
        """Seçili konteynere (yaprak seçiliyse ebeveynine) yeni JSON anahtarı veya dizi öğesi ekler."""
        if getattr(self, "read_only", False):
            return False
        res = validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res["valid"]:
            self.run_json_validation(interactive=True)
            return False
        target_path = tuple(getattr(self, "_selected_node_path", ()) or ())
        cur_val = res["data"]
        for p in target_path:
            cur_val = cur_val[p]
        if not isinstance(cur_val, (dict, list)) and target_path:
            target_path = target_path[:-1]
            cur_val = res["data"]
            for p in target_path:
                cur_val = cur_val[p]
        if not isinstance(cur_val, (dict, list)):
            messagebox.showinfo("Ekleme Yapılamaz", "Öğe eklemek için kök veya seçili düğüm nesne/dizi olmalıdır.", parent=cast(Any, self))
            return False
        is_dict = isinstance(cur_val, dict)
        chosen = self._open_node_editor_dialog(
            "➕ Yeni Anahtar Ekle" if is_dict else "➕ Dizi Öğesi Ekle",
            show_key=is_dict,
        )
        if chosen is None:
            return False
        ok, err = self._apply_tree_mutation(target_path, "add", key=chosen[0], value=chosen[1])
        if not ok and err:
            messagebox.showwarning("Ekleme Hatası", err, parent=cast(Any, self))
        return ok

    def edit_tree_node_action(self, _event=None):
        """Ağaçta seçili düğümün değerini (ve nesne içindeyse anahtar adını) düzenler."""
        if getattr(self, "read_only", False):
            return False
        res = validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res["valid"]:
            self.run_json_validation(interactive=True)
            return False
        path = tuple(getattr(self, "_selected_node_path", ()) or ())
        cur_val = res["data"]
        for p in path:
            cur_val = cur_val[p]
        parent_is_dict = bool(path and isinstance(path[-1], str))
        init_key = str(path[-1]) if parent_is_dict else ""
        chosen = self._open_node_editor_dialog(
            f"✏️ Düğümü Düzenle ({format_jsonpath(path)})",
            show_key=parent_is_dict,
            init_key=init_key,
            init_type=_detect_value_type_name(cur_val),
            init_val=_value_to_edit_string(cur_val),
        )
        if chosen is None:
            return False
        ok, err = self._apply_tree_mutation(path, "edit", value=chosen[1], new_key=chosen[0])
        if not ok and err:
            messagebox.showwarning("Düzenleme Hatası", err, parent=cast(Any, self))
        return ok

    def delete_tree_node_action(self):
        """Ağaçta seçili anahtarı veya dizi öğesini kullanıcı onayıyla siler."""
        if getattr(self, "read_only", False):
            return False
        path = tuple(getattr(self, "_selected_node_path", ()) or ())
        if not path:
            messagebox.showinfo("Silinemez", "Kök (root) düğüm silinemez.", parent=cast(Any, self))
            return False
        jpath = format_jsonpath(path)
        if not messagebox.askyesno("Düğümü Sil", f"'{jpath}' düğümünü silmek istiyor musunuz?", parent=cast(Any, self)):
            return False
        ok, err = self._apply_tree_mutation(path, "delete")
        if not ok and err:
            messagebox.showwarning("Silme Hatası", err, parent=cast(Any, self))
        return ok

    def _show_tree_context_menu(self, event):
        """JSON ağacında sağ tıklandığında aktif moda göre düğüm bağlam menüsünü açar."""
        row = self.json_tree.identify_row(event.y)
        if row:
            self.json_tree.selection_set(row)
            self._on_tree_node_select()
        menu = Menu(
            cast(Any, self), tearoff=0, background="#232730", foreground="#e6edf3",
            activebackground="#1f538d", activeforeground="#ffffff", font=("Segoe UI", 11),
        )
        if not getattr(self, "read_only", False):
            menu.add_command(label="➕ Düğüm / Anahtar Ekle...", command=self.add_tree_node_action)
            menu.add_command(label="✏️ Değeri Düzenle...", command=self.edit_tree_node_action)
            menu.add_command(label="🗑 Düğümü Sil", command=self.delete_tree_node_action)
            menu.add_separator()
        menu.add_command(label="📋 JSONPath Kopyala", command=self.copy_selected_jsonpath)
        menu.add_command(label="🧬 Alt Ağacı JSON Kopyala", command=self.copy_selected_subtree_json)
        menu.add_command(label="📊 Tabloda Göster", command=lambda: self.set_view_mode("table"))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # --- JSONPath / Anahtar Filtreleme Çubuğu (F3.3) ---

    def _build_jsonpath_filter_bar(self):
        """Başlangıçta gizli, 🎯 ile açılan JSONPath/anahtar sorgu ve sonuç listesi panelini oluşturur."""
        self.jsonpath_bar = ctk.CTkFrame(cast(Any, self), fg_color="#1f2530", corner_radius=6)
        top_row = ctk.CTkFrame(self.jsonpath_bar, fg_color="transparent")
        top_row.pack(fill="x", padx=6, pady=4)

        ctk.CTkLabel(top_row, text="🎯 JSONPath / Filtre:", font=ctk.CTkFont(size=11, weight="bold"), text_color="#90caf9").pack(side="left", padx=(4, 6))
        self.jsonpath_entry = ctk.CTkEntry(
            top_row,
            textvariable=self.jsonpath_query_var,
            placeholder_text="Örn: *.target_dir, profiles[0], ..enabled veya kelime...",
            width=320,
            height=26,
            font=ctk.CTkFont(family="Consolas", size=11),
        )
        self.jsonpath_entry.pack(side="left", padx=(0, 6))
        self.jsonpath_entry.bind("<KeyRelease>", lambda _e: self.run_jsonpath_filter())
        self.jsonpath_entry.bind("<Return>", lambda _e: self._select_first_jsonpath_result())
        self.jsonpath_entry.bind("<Escape>", lambda _e: (self.toggle_jsonpath_filter_bar(show=False), "break")[1])

        self.jsonpath_count_lbl = ctk.CTkLabel(top_row, text="", font=ctk.CTkFont(size=11), text_color="#b0bec5")
        self.jsonpath_count_lbl.pack(side="left", padx=6)

        ctk.CTkButton(
            top_row, text="×", width=24, height=22, fg_color="transparent", hover_color="#b71c1c",
            font=ctk.CTkFont(size=13, weight="bold"), command=lambda: self.toggle_jsonpath_filter_bar(show=False),
        ).pack(side="right", padx=2)

        self.jsonpath_listbox = tk.Listbox(
            self.jsonpath_bar,
            bg="#151921",
            fg="#e6edf3",
            selectbackground="#1f538d",
            selectforeground="#ffffff",
            font=("Consolas", 10),
            height=4,
            bd=0,
            highlightthickness=0,
            activestyle="none",
        )
        self.jsonpath_listbox.pack(fill="x", padx=8, pady=(0, 6))
        self.jsonpath_listbox.bind("<<ListboxSelect>>", self._on_jsonpath_result_select)

    def open_jsonpath_filter_action(self):
        """🎯 düğmesine basıldığında JSONPath filtre çubuğunu açar veya kapatır."""
        return self.toggle_jsonpath_filter_bar()

    def toggle_jsonpath_filter_bar(self, show=None):
        """JSONPath/anahtar filtre çubuğunu açar veya kapatır."""
        target = (not self.jsonpath_bar_visible) if show is None else bool(show)
        anchor = getattr(self, "breadcrumb_bar", None) or self.workspace_frame
        self.jsonpath_bar_visible = target
        if target:
            self.jsonpath_bar.pack(fill="x", padx=10, pady=(0, 4), before=anchor)
            self.jsonpath_entry.focus_set()
            self.run_jsonpath_filter()
        else:
            self.jsonpath_bar.pack_forget()
            self.code_text.focus_set()
        if hasattr(self, "_sync_toolbar_toggle_states"):
            self._sync_toolbar_toggle_states()
        return "break"

    def run_jsonpath_filter(self):
        """Girilen JSONPath veya anahtar filtresini aktif JSON üzerinde çalıştırıp sonuç listesini doldurur."""
        q = self.jsonpath_query_var.get().strip()
        self._jsonpath_results = []
        self.jsonpath_listbox.delete(0, "end")
        if not q:
            self.jsonpath_count_lbl.configure(text="")
            return []
        res = getattr(self, "_last_validation", None) or validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res or not res.get("valid"):
            self.jsonpath_count_lbl.configure(text="⚠️ Geçersiz JSON", text_color="#ef5350")
            return []
        hits = query_json_nodes(res["data"], q, line_map=getattr(self, "_json_line_map", None))
        self._jsonpath_results = hits
        self.jsonpath_count_lbl.configure(
            text=f"{len(hits)} eşleşme",
            text_color="#81c784" if hits else "#ef5350",
        )
        for h in hits:
            self.jsonpath_listbox.insert("end", f"{h['jpath']}  →  {h['value_preview']}  (Satır {h['line']})")
        return hits

    def _select_first_jsonpath_result(self):
        """Sorgu kutusunda Enter basıldığında ilk eşleşen düğüme zıplar."""
        if self._jsonpath_results:
            self.jsonpath_listbox.selection_clear(0, "end")
            self.jsonpath_listbox.selection_set(0)
            self._on_jsonpath_result_select()

    def _on_jsonpath_result_select(self, _event=None):
        """Filtre listesinden seçilen düğüme hem ağaçta hem kodda atlar."""
        sel = self.jsonpath_listbox.curselection()
        if not sel:
            return
        idx = int(sel[0])
        if not (0 <= idx < len(self._jsonpath_results)):
            return
        hit = self._jsonpath_results[idx]
        if self.view_mode == "table":
            self.set_view_mode("split")
        self.select_tree_node_by_path(hit["path"])
        if hit.get("line"):
            self._jump_code_to_line_and_flash(hit["line"])

    # --- Tablo Görünümü & CSV Dışa Aktarma (F3.4, F3.5) ---

    def _build_table_view_ui(self, parent_frame):
        """Nesne dizileri için sıralanabilir/filtrelenebilir Tablo Görünümü ve CSV dışa aktarma panelini oluşturur."""
        top = ctk.CTkFrame(parent_frame, fg_color="#232730", height=34, corner_radius=6)
        top.pack(fill="x", padx=4, pady=(4, 4))
        top.pack_propagate(False)

        self._table_info_lbl = ctk.CTkLabel(top, text="📊 Tablo", font=ctk.CTkFont(size=12, weight="bold"), text_color="#90caf9")
        self._table_info_lbl.pack(side="left", padx=(10, 8))

        self._table_filter_entry = ctk.CTkEntry(
            top, textvariable=self._table_filter_var, placeholder_text="🔎 Tabloda filtrele...",
            width=210, height=24, font=ctk.CTkFont(size=11),
        )
        self._table_filter_entry.pack(side="left", padx=4)
        self._table_filter_entry.bind("<KeyRelease>", lambda _e: self._render_table_rows())

        self._table_csv_btn = ctk.CTkButton(
            top, text="📥 CSV Dışa Aktar", width=124, height=24, fg_color="#2e7d32", hover_color="#1b5e20",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.export_table_to_csv_file,
        )
        self._table_csv_btn.pack(side="right", padx=(4, 8))
        attach_tooltip(self._table_csv_btn, "CSV Dışa Aktar", "Tablodaki nesne dizisini Excel uyumlu (UTF-8 BOM) CSV dosyasına kaydeder.", "tablo.csv")

        self._table_body = tk.Frame(parent_frame, bg="#181c23", bd=0)
        self._table_body.pack(fill="both", expand=True, padx=4, pady=(0, 4))

    def refresh_table_view(self):
        """Aktif veya seçili nesne dizisinden sıralanabilir Tablo Görünümünü yeniden oluşturur."""
        if not hasattr(self, "_table_body"):
            return
        for child in self._table_body.winfo_children():
            child.destroy()
        self._table_tree = None
        self._table_row_paths = {}

        res = getattr(self, "_last_validation", None) or validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res or not res.get("valid"):
            self._table_dataset = None
            self._table_info_lbl.configure(text="⚠️ Geçersiz JSON — tablo oluşturulamadı")
            ctk.CTkLabel(self._table_body, text="Tablo görünümü için önce JSON sözdizimini düzeltin.", text_color="#ef9a9a").pack(expand=True)
            return

        ds = extract_table_dataset(res["data"], selected_path=getattr(self, "_selected_node_path", ()))
        self._table_dataset = ds
        if not ds["ok"]:
            self._table_info_lbl.configure(text=f"📊 {ds['jpath']} (Nesne dizisi değil)")
            msg_box = ctk.CTkFrame(self._table_body, fg_color="#232730", corner_radius=8)
            msg_box.pack(expand=True, padx=24, pady=24)
            ctk.CTkLabel(
                msg_box,
                text=f"Seçili düğüm ({ds['jpath']}) nesne dizisi ([{{...}}, ...]) değil.",
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#e6edf3",
            ).pack(padx=18, pady=(16, 8))
            if ds["suggestion_path"] is not None:
                ctk.CTkButton(
                    msg_box,
                    text=f"🎯 En Yakın Tabloya Git ({ds['suggestion_jpath']})",
                    fg_color="#1f538d",
                    hover_color="#2a67ad",
                    command=lambda p=ds["suggestion_path"]: (self.select_tree_node_by_path(p), self.refresh_table_view()),
                ).pack(padx=18, pady=(4, 16))
            return

        cols = ds["columns"]
        self._table_info_lbl.configure(text=f"📊 {ds['jpath']}  ({len(ds['rows'])} satır · {len(cols)} sütun)")
        style = ttk.Style()
        sname = "IBJsonTable.Treeview"
        style.configure(sname, background="#181c23", foreground="#e6edf3", fieldbackground="#181c23", rowheight=26, font=("Segoe UI", 11))
        style.map(sname, background=[("selected", "#1f538d")], foreground=[("selected", "#ffffff")])
        apply_treeview_heading_style(style, f"{sname}.Heading", font=("Segoe UI", 11, "bold"), background="#232730", foreground="#90caf9")

        col_ids = [f"c_{i}" for i in range(len(cols))]
        tree = ttk.Treeview(self._table_body, columns=col_ids, show="headings", selectmode="browse", style=sname)
        col_titles = {}
        for cid, cname in zip(col_ids, cols):
            col_titles[cid] = cname
            tree.heading(cid, text=cname, anchor="w")
            tree.column(cid, width=max(100, min(240, len(cname) * 10 + 40)), minwidth=70, stretch=True)

        vsb = ttk.Scrollbar(self._table_body, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(self._table_body, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(side="left", fill="both", expand=True)

        bind_treeview_sort(tree, col_titles)
        tree.bind("<Double-1>", self._on_table_row_double_click)
        self._table_tree = tree
        self._render_table_rows()

    def _render_table_rows(self):
        """Tablo satırlarını canlı filtre metnine göre süzerek Treeview içine doldurur."""
        tree = self._table_tree
        ds = self._table_dataset
        if tree is None or not ds or not ds.get("ok"):
            return
        tree.delete(*tree.get_children())
        self._table_row_paths.clear()
        flt = self._table_filter_var.get().strip().lower()
        cols = ds["columns"]
        for _idx, row_dict, row_path in ds["rows"]:
            vals = [_format_table_cell(row_dict.get(c)) for c in cols]
            if flt and not any(flt in v.lower() for v in vals):
                continue
            iid = tree.insert("", "end", values=vals)
            self._table_row_paths[iid] = row_path

    def _on_table_row_double_click(self, _event=None):
        """Tablo satırına çift tıklandığında Bölünmüş Moda geçip ilgili JSON öğesine zıplar."""
        if not self._table_tree:
            return
        sel = self._table_tree.selection()
        if not sel:
            return
        path = self._table_row_paths.get(sel[0])
        if path is not None:
            self.set_view_mode("split")
            self.select_tree_node_by_path(path)

    def export_table_to_csv_file(self, target_path=None):
        """Aktif nesne dizisini Excel uyumlu UTF-8 BOM'lu CSV dosyası olarak dışa aktarır."""
        res = getattr(self, "_last_validation", None) or validate_json_text(self.code_text.get("1.0", "end-1c"))
        if not res or not res.get("valid"):
            self.run_json_validation(interactive=True)
            return False
        ds = extract_table_dataset(res["data"], selected_path=getattr(self, "_selected_node_path", ()))
        if not ds["ok"] and ds["suggestion_path"] is not None:
            ds = extract_table_dataset(res["data"], selected_path=ds["suggestion_path"])
        if not ds["ok"]:
            messagebox.showinfo("CSV İçin Uygun Veri Yok", "Bu JSON belgesinde tabloya çevrilebilecek nesne dizisi bulunamadı.", parent=cast(Any, self))
            return False

        chosen = target_path
        if not chosen:
            init_dir = os.path.dirname(os.path.abspath(self.file_path)) if self.file_path else os.getcwd()
            base = os.path.splitext(os.path.basename(self.file_path))[0] if self.file_path else "tablo"
            chosen = filedialog.asksaveasfilename(
                parent=cast(Any, self),
                title="Tabloyu CSV Olarak Dışa Aktar",
                initialdir=init_dir if os.path.isdir(init_dir) else None,
                initialfile=f"{base}.csv",
                defaultextension=".csv",
                filetypes=[("CSV Dosyaları", "*.csv"), ("Tüm Dosyalar", "*.*")],
            )
        if not chosen:
            return False
        csv_text = export_table_to_csv_text(ds["columns"], ds["rows"])
        with open(chosen, "w", encoding="utf-8-sig", newline="") as fh:
            fh.write(csv_text)
        if hasattr(self, "status_lbl"):
            self.status_lbl.configure(text=f"📊 CSV dışa aktarıldı: {os.path.basename(chosen)}")
        return True
