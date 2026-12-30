"""HTML Editör için canlı DOM ağacı / anahat yan paneli ve blok kod katlama Mixin'i."""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_editor.ib_html_dom_parser import extract_html_outline, parse_html_dom

FOLDABLE_TAGS = frozenset({
    "head", "style", "script", "main", "aside", "div", "ul", "ol",
    "table", "thead", "tbody", "section", "article", "header", "footer", "nav", "form",
})


class HtmlOutlineMixin:
    """HtmlEditorDialog için canlı anahat çekmecesi ve temel blok kod katlama işlevleri."""

    def _init_outline_and_folding(self) -> None:
        """Anahat paneli görünürlük durumunu ve katlanmış satır kümelerini başlatır."""
        self._outline_visible = False
        self._outline_frame = None
        self._outline_tree = None
        self._folded_ranges = {}

    def _ensure_outline_panel(self) -> None:
        """Anahat (DOM ağacı) yan panelini ilk ihtiyaçta oluşturur."""
        if self._outline_frame is not None:
            return
        frame = ctk.CTkFrame(self.paned, width=230, corner_radius=6)
        hdr = ctk.CTkFrame(frame, fg_color="transparent", height=30)
        hdr.pack(fill="x", padx=6, pady=(6, 2))
        ctk.CTkLabel(hdr, text="Anahat (DOM)", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left")
        ctk.CTkButton(hdr, text="↻", width=28, height=24, fg_color="#37474f", command=self.refresh_outline_panel).pack(side="right")

        wrap = tk.Frame(frame, bg="#1e222a", relief="solid", bd=1)
        wrap.pack(fill="both", expand=True, padx=6, pady=(2, 6))
        scroll = ttk.Scrollbar(wrap, orient="vertical")
        scroll.pack(side="right", fill="y")
        tree = ttk.Treeview(wrap, show="tree", selectmode="browse", yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.config(command=tree.yview)
        tree.column("#0", width=200, anchor="w")
        tree.bind("<<TreeviewSelect>>", self._on_outline_select)
        tree.bind("<Double-1>", self._on_outline_select)

        self._outline_frame = frame
        self._outline_tree = tree

    def toggle_outline_panel(self) -> None:
        """Anahat yan panelini açar veya kapatır."""
        self._ensure_outline_panel()
        self._outline_visible = not self._outline_visible
        self._rebuild_panes()
        if self._outline_visible:
            self.refresh_outline_panel()

    def refresh_outline_panel(self) -> None:
        """Güncel HTML kodundan DOM anahat listesini yeniden doldurur."""
        if self._outline_tree is None or not self._outline_tree.winfo_exists():
            return
        tree = self._outline_tree
        for iid in tree.get_children(""):
            tree.delete(iid)
        items = extract_html_outline(self.code_text.get("1.0", "end-1c"))
        for idx, it in enumerate(items):
            pad = "  " * int(it["depth"])
            tree.insert("", "end", iid=f"ol_{idx}", text=f"{pad}{it['label']}", values=(it["line"],))

    def _on_outline_select(self, _event=None) -> None:
        """Anahat panelinde tıklanan öğenin kaynak satırına atlar."""
        if self._outline_tree is None:
            return
        sel = self._outline_tree.selection()
        if not sel:
            return
        vals = self._outline_tree.item(sel[0], "values")
        if not vals:
            return
        try:
            line_no = int(vals[0])
        except (TypeError, ValueError):
            return
        idx = f"{line_no}.0"
        self.code_text.mark_set("insert", idx)
        self.code_text.see(idx)
        self._update_cursor_label()
        self._focus_code_editor()

    def toggle_fold_current_block(self) -> bool:
        """İmlecin bulunduğu satırdan başlayan katlanabilir HTML bloğunu katlar veya açar."""
        cur_line = int(self.code_text.index("insert").split(".")[0])
        tag_name = f"html_fold_{cur_line}"
        if cur_line in self._folded_ranges:
            self.code_text.tag_delete(tag_name)
            del self._folded_ranges[cur_line]
            self.status_lbl.configure(text=f"Satır {cur_line} bloğu açıldı.")
            return True

        source = self.code_text.get("1.0", "end-1c")
        root, _issues, _dt = parse_html_dom(source)

        def _find_node(node):
            for ch in node.children:
                if ch.tag in FOLDABLE_TAGS and ch.line == cur_line:
                    return ch
                found = _find_node(ch)
                if found is not None:
                    return found
            return None

        target = _find_node(root)
        if target is None:
            return False
        end_line = self._find_closing_line(source, target.tag, cur_line)
        if end_line <= cur_line + 1:
            return False
        self.code_text.tag_configure(tag_name, elide=True)
        self.code_text.tag_add(tag_name, f"{cur_line + 1}.0", f"{end_line}.0")
        self._folded_ranges[cur_line] = end_line
        self.status_lbl.configure(text=f"<{target.tag}> bloğu katlandı (satır {cur_line + 1}–{end_line - 1}).")
        return True

    @staticmethod
    def _find_closing_line(source: str, tag: str, start_line: int) -> int:
        """Açılış satırından sonra iç içe derinliği koruyarak eşleşen kapanış etiketinin satırını döndürür."""
        import re

        lines = source.splitlines()
        t_low = tag.lower()
        open_re = re.compile(rf"<{t_low}(?:\s|>|$)", re.IGNORECASE)
        close_re = re.compile(rf"</{t_low}\s*>", re.IGNORECASE)
        depth = 0
        for idx in range(max(0, start_line - 1), len(lines)):
            line = lines[idx]
            depth += len(open_re.findall(line))
            depth -= len(close_re.findall(line))
            if depth <= 0 and idx >= start_line:
                return idx + 1
        return start_line
