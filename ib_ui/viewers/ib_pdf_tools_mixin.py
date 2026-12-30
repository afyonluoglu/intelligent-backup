"""PdfViewerDialog için tablo çıkarımı, sayfa bölme/birleştirme, yüksek DPI/TXT/MD dışa aktarma ve yazdırma Mixin'i."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, List, Optional, Tuple
import customtkinter as ctk

from ib_core.ib_pdf_ops import (
    PdfExtractedTable,
    PdfRedactionReport,
    analyze_pdf_kvkk_matches,
    export_pdf_pages_to_images,
    export_pdf_to_markdown,
    export_pdf_to_text,
    export_table_to_csv,
    extract_pdf_page_tables,
    format_table_as_markdown,
    format_table_as_tsv,
    merge_pdf_files,
    parse_pdf_page_ranges,
    redact_pdf_to_file,
    split_pdf_pages_to_file,
)
from ib_core.ib_safety_utils import safe_open_file
from ib_core.ib_udf_redactor import RedactionOptions
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_ui.viewers.ib_kvkk_redaction_dialog import KvkkRedactionDialog
from ib_ui.viewers.ib_viewer_common import focus_child_dialog


class PdfToolsMixin:
    """Tablo çıkarımı, PDF sayfa ayırma/birleştirme, yüksek DPI/TXT/MD dışa aktarma ve Ctrl+P yazdırma araçları."""

    def _init_pdf_tools_state(self) -> None:
        """PDF araç alt pencereleri, çıkarılan tablo önbelleği ve KVKK seçeneklerini başlatır."""
        self._tools_windows: List[Any] = []
        self._last_extracted_tables: List[PdfExtractedTable] = []
        self._redaction_options = RedactionOptions()

    def _track_tools_window(self, win) -> None:
        """Açılan araç alt penceresini takip listesine ekler ve kapanışında temizler."""
        self._tools_windows.append(win)

        def _on_destroy(event=None):
            if event is not None and event.widget is not win:
                return
            try:
                self._tools_windows.remove(win)
            except ValueError:
                pass

        try:
            win.bind("<Destroy>", _on_destroy, add="+")
        except tk.TclError:
            pass

    def _destroy_tools_windows(self) -> None:
        """Açık tüm PDF araç alt pencerelerini güvenli biçimde kapatır."""
        for win in list(getattr(self, "_tools_windows", [])):
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
        self._tools_windows = []

    def _default_pdf_stem(self) -> str:
        """Açık PDF dosyasının uzantısız temel adını döndürür."""
        base = os.path.basename(str(getattr(self, "file_path", "") or "belge.pdf"))
        return os.path.splitext(base)[0] or "belge"

    def _set_tools_status(self, message: str) -> None:
        """Okuyucu durum çubuğu varsa verilen bilgi metnini gösterir."""
        lbl = getattr(self, "status_lbl", None)
        if lbl is not None:
            try:
                lbl.configure(text=message)
            except tk.TclError:
                pass

    # ---------- F5.3: Akıllı Tablo Çıkarımı ----------

    def copy_extracted_table_tsv(self, table: PdfExtractedTable) -> str:
        """Çıkarılan tabloyu Excel'e yapıştırılabilir TSV biçiminde panoya kopyalar."""
        tsv = format_table_as_tsv(table.rows)
        if tsv:
            self.clipboard_clear()
            self.clipboard_append(tsv)
            self.update_idletasks()
            self._set_tools_status(f"📋 Tablo TSV olarak panoya kopyalandı ({table.row_count}×{table.col_count}).")
        return tsv

    def copy_extracted_table_markdown(self, table: PdfExtractedTable) -> str:
        """Çıkarılan tabloyu Markdown biçiminde panoya kopyalar."""
        md = format_table_as_markdown(table.rows)
        if md:
            self.clipboard_clear()
            self.clipboard_append(md)
            self.update_idletasks()
            self._set_tools_status(f"📋 Tablo Markdown olarak panoya kopyalandı ({table.row_count}×{table.col_count}).")
        return md

    def save_extracted_table_csv(self, table: PdfExtractedTable, dest_path: Optional[str] = None) -> bool:
        """Çıkarılan tabloyu UTF-8 BOM CSV dosyası olarak kaydeder."""
        target = dest_path
        if not target:
            default_name = f"{self._default_pdf_stem()}_s{table.page_index + 1}_tablo{table.table_index + 1}.csv"
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Tabloyu CSV Olarak Kaydet (UTF-8 BOM)",
                initialfile=default_name,
                defaultextension=".csv",
                filetypes=[("CSV Dosyası", "*.csv"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = export_table_to_csv(table.rows, target)
        if ok:
            self._set_tools_status(f"💾 Tablo CSV olarak kaydedildi: {os.path.basename(target)}")
        else:
            messagebox.showerror("CSV Hatası", "Tablo CSV dosyası olarak kaydedilemedi.", parent=self)
        return ok

    def save_extracted_table_markdown(self, table: PdfExtractedTable, dest_path: Optional[str] = None) -> bool:
        """Çıkarılan tabloyu Markdown (.md) dosyası olarak kaydeder."""
        md = format_table_as_markdown(table.rows)
        if not md:
            return False
        target = dest_path
        if not target:
            default_name = f"{self._default_pdf_stem()}_s{table.page_index + 1}_tablo{table.table_index + 1}.md"
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Tabloyu Markdown Olarak Kaydet",
                initialfile=default_name,
                defaultextension=".md",
                filetypes=[("Markdown Dosyası", "*.md"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        try:
            with open(target, "w", encoding="utf-8") as fp:
                fp.write(md + "\n")
            self._set_tools_status(f"💾 Tablo Markdown olarak kaydedildi: {os.path.basename(target)}")
            return True
        except OSError:
            messagebox.showerror("Kaydetme Hatası", "Tablo Markdown dosyası olarak kaydedilemedi.", parent=self)
            return False

    def open_table_extractor_dialog(self, page_index: Optional[int] = None):
        """Aktif sayfadaki tabloları otomatik algılayıp TSV/CSV/Markdown aktarım penceresini açar."""
        if self._engine is None or self._page_count <= 0:
            return None
        target_idx = self._current_page if page_index is None else int(page_index)
        tables = extract_pdf_page_tables(self._engine, target_idx)
        self._last_extracted_tables = tables
        if not tables:
            msg = f"Sayfa {target_idx + 1} üzerinde otomatik algılanan tablo bulunamadı."
            self._set_tools_status(f"ℹ️ {msg}")
            messagebox.showinfo("Tablo Çıkarımı", msg, parent=self)
            return None

        win = ctk.CTkToplevel(self)
        win.title(f"📊 Tablo Çıkarımı — Sayfa {target_idx + 1}")
        win.geometry("780x500+200+100")
        win.minsize(600, 380)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._track_tools_window(win)

        selected_idx = {"val": 0}
        labels = [f"Tablo {t.table_index + 1} ({t.row_count}×{t.col_count})" for t in tables]

        top_bar = ctk.CTkFrame(win, fg_color="#232730", corner_radius=6)
        top_bar.pack(fill="x", padx=12, pady=(10, 6))
        ctk.CTkLabel(
            top_bar,
            text=f"Sayfa {target_idx + 1} • {len(tables)} tablo bulundu:",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(side="left", padx=10, pady=8)

        tree_host = tk.Frame(win, bg="#151921")
        tree_host.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        style = ttk.Style()
        style.configure(
            "PdfTbl.Treeview",
            font=("Segoe UI", 10),
            rowheight=24,
            background="#151921",
            fieldbackground="#151921",
            foreground="#e2e8f0",
        )
        apply_treeview_heading_style(style, "PdfTbl.Treeview.Heading", font=("Segoe UI", 10, "bold"))

        tree_ref = {"widget": None}

        def _render_table(tbl: PdfExtractedTable) -> None:
            for child in tree_host.winfo_children():
                child.destroy()
            col_cnt = max(1, tbl.col_count)
            col_ids = [f"c{i}" for i in range(col_cnt)]
            tv = ttk.Treeview(tree_host, columns=col_ids, show="headings", style="PdfTbl.Treeview")
            sy = ttk.Scrollbar(tree_host, orient="vertical", command=tv.yview)
            sx = ttk.Scrollbar(tree_host, orient="horizontal", command=tv.xview)
            tv.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
            headers = tbl.rows[0] if tbl.rows else [f"Sütun {i + 1}" for i in range(col_cnt)]
            for i, cid in enumerate(col_ids):
                h_txt = headers[i] if i < len(headers) and headers[i] else f"Sütun {i + 1}"
                tv.heading(cid, text=h_txt)
                tv.column(cid, width=140, anchor="w")
            for row in tbl.rows[1:]:
                tv.insert("", "end", values=row)
            tv.grid(row=0, column=0, sticky="nsew")
            sy.grid(row=0, column=1, sticky="ns")
            sx.grid(row=1, column=0, sticky="ew")
            tree_host.grid_rowconfigure(0, weight=1)
            tree_host.grid_columnconfigure(0, weight=1)
            tree_ref["widget"] = tv

        def _on_select(choice: str) -> None:
            try:
                pos = labels.index(choice)
            except ValueError:
                pos = 0
            selected_idx["val"] = pos
            _render_table(tables[pos])

        picker = ctk.CTkOptionMenu(top_bar, values=labels, width=190, command=_on_select)
        picker.set(labels[0])
        picker.pack(side="left", padx=6, pady=6)
        _render_table(tables[0])

        btn_bar = ctk.CTkFrame(win, fg_color="#1e222a", corner_radius=6)
        btn_bar.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkButton(
            btn_bar,
            text="Excel'e Kopyala (TSV)",
            width=155,
            fg_color="#1f538d",
            command=lambda: self.copy_extracted_table_tsv(tables[selected_idx["val"]]),
        ).pack(side="left", padx=6, pady=8)
        ctk.CTkButton(
            btn_bar,
            text="CSV Kaydet (UTF-8 BOM)",
            width=165,
            command=lambda: self.save_extracted_table_csv(tables[selected_idx["val"]]),
        ).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(
            btn_bar,
            text="Markdown Kopyala",
            width=140,
            fg_color="#2d3748",
            command=lambda: self.copy_extracted_table_markdown(tables[selected_idx["val"]]),
        ).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(
            btn_bar,
            text="Markdown Kaydet...",
            width=138,
            fg_color="#2d3748",
            command=lambda: self.save_extracted_table_markdown(tables[selected_idx["val"]]),
        ).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(
            btn_bar, text="Kapat (ESC)", width=96, fg_color="#37474f", command=win.destroy
        ).pack(side="right", padx=8, pady=8)

        focus_child_dialog(win)
        return win

    # ---------- F5.4: Sayfa Ayırma (Split) ve PDF Birleştirme (Merge) ----------

    def split_pages_range_to_path(self, range_spec: str, dest_path: str) -> Tuple[bool, int, str]:
        """Sayfa aralığı dizgesini ayrıştırıp seçili sayfaları yeni PDF dosyasına kaydeder."""
        if self._engine is None or self._page_count <= 0:
            return False, 0, "Açık PDF belgesi bulunamadı."
        try:
            indices = parse_pdf_page_ranges(range_spec, self._page_count)
        except ValueError as exc:
            return False, 0, str(exc)
        ok, count = split_pdf_pages_to_file(self._engine, indices, dest_path)
        if not ok:
            return False, 0, "Seçili sayfalar kaydedilemedi. Hedef dosya açık orijinal PDF ile aynı olamaz."
        self._set_tools_status(f"✂️ {count} sayfa yeni PDF dosyasına ayrıldı: {os.path.basename(dest_path)}")
        return True, count, ""

    def open_split_pages_dialog(self):
        """Sayfa aralığı seçerek yeni PDF dosyası oluşturma penceresini açar."""
        if self._engine is None or self._page_count <= 0:
            return None
        win = ctk.CTkToplevel(self)
        win.title("✂️ Sayfa Ayır / Aralık Çıkar (Split)")
        win.geometry("460x210+260+180")
        win.resizable(False, False)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._track_tools_window(win)

        ctk.CTkLabel(
            win,
            text=f"Toplam {self._page_count} sayfa. Yeni PDF'e ayrılacak aralık (ör. 1-3, 7, 12-15):",
            font=ctk.CTkFont(size=12, weight="bold"),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", padx=16, pady=(16, 6))

        range_var = tk.StringVar(value=str(self._current_page + 1))
        entry = ctk.CTkEntry(win, textvariable=range_var, width=420, height=34)
        entry.pack(padx=16, pady=6)

        err_lbl = ctk.CTkLabel(win, text="Orijinal dosya değiştirilmez; sonuç yeni PDF olarak kaydedilir.", font=ctk.CTkFont(size=11), text_color="#94a3b8")
        err_lbl.pack(anchor="w", padx=16, pady=(2, 8))

        def _do_split() -> None:
            spec = range_var.get().strip()
            try:
                parse_pdf_page_ranges(spec, self._page_count)
            except ValueError as exc:
                err_lbl.configure(text=f"⚠️ {exc}", text_color="#fca5a5")
                return
            dest = filedialog.asksaveasfilename(
                parent=win,
                title="Ayrılan Sayfaları Kaydet",
                initialfile=f"{self._default_pdf_stem()}_secili.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Dosyası", "*.pdf")],
            )
            if not dest:
                return
            ok, cnt, err = self.split_pages_range_to_path(spec, dest)
            if ok:
                messagebox.showinfo("Sayfa Ayırma", f"{cnt} sayfa başarıyla kaydedildi:\n{dest}", parent=win)
                win.destroy()
            else:
                err_lbl.configure(text=f"⚠️ {err}", text_color="#fca5a5")

        btn_row = ctk.CTkFrame(win, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(4, 14))
        ctk.CTkButton(btn_row, text="Ayır ve Kaydet...", fg_color="#1f538d", command=_do_split).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="Kapat (ESC)", width=104, fg_color="#37474f", command=win.destroy).pack(side="right")

        focus_child_dialog(win)
        try:
            entry.focus_set()
        except tk.TclError:
            pass
        return win

    def merge_with_pdfs_to_path(self, source_paths: List[str], dest_path: str) -> Tuple[bool, int, str]:
        """Verilen PDF dosyalarını sırayla yeni bir hedef PDF dosyasında birleştirir."""
        ok, total, err = merge_pdf_files(source_paths, dest_path)
        if ok:
            self._set_tools_status(f"🧩 {len(source_paths)} PDF birleştirildi ({total} sayfa): {os.path.basename(dest_path)}")
        return ok, total, err

    def open_merge_pdfs_dialog(self):
        """Açık PDF ve ek disk PDF dosyalarını sıralayıp birleştirme penceresini açar."""
        win = ctk.CTkToplevel(self)
        win.title("🧩 PDF Birleştir (Merge)")
        win.geometry("600x390+240+140")
        win.minsize(500, 320)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._track_tools_window(win)

        ctk.CTkLabel(
            win,
            text="Birleştirilecek PDF dosyaları (sıralama üstten alta uygulanır):",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=14, pady=(12, 6))

        body = tk.Frame(win, bg="#151921")
        body.pack(fill="both", expand=True, padx=14, pady=(0, 6))

        items: List[str] = []
        listbox = tk.Listbox(
            body,
            bg="#151921",
            fg="#e2e8f0",
            selectbackground="#1f538d",
            selectforeground="#ffffff",
            font=("Segoe UI", 10),
            activestyle="none",
        )
        listbox.pack(side="left", fill="both", expand=True)

        def _refresh_list(select_idx: Optional[int] = None) -> None:
            listbox.delete(0, tk.END)
            for idx, p in enumerate(items, start=1):
                listbox.insert(tk.END, f"{idx}. {os.path.basename(p)}  —  {p}")
            if select_idx is not None and 0 <= select_idx < len(items):
                listbox.selection_set(select_idx)

        if self.file_path and os.path.isfile(self.file_path):
            items.append(self.file_path)
            _refresh_list(0)

        side_btns = ctk.CTkFrame(body, fg_color="transparent")
        side_btns.pack(side="right", fill="y", padx=(8, 0))

        def _add_pdfs() -> None:
            paths = filedialog.askopenfilenames(
                parent=win,
                title="Eklenecek PDF Dosyalarını Seç",
                filetypes=[("PDF Dosyaları", "*.pdf")],
            )
            if not paths:
                return
            for p in paths:
                items.append(os.path.normpath(p))
            _refresh_list(len(items) - 1)

        def _move(delta: int) -> None:
            sel = listbox.curselection()
            if not sel:
                return
            i = int(sel[0])
            j = i + delta
            if 0 <= j < len(items):
                items[i], items[j] = items[j], items[i]
                _refresh_list(j)

        def _remove() -> None:
            sel = listbox.curselection()
            if not sel:
                return
            i = int(sel[0])
            items.pop(i)
            _refresh_list(min(i, len(items) - 1) if items else None)

        ctk.CTkButton(side_btns, text="+ PDF Ekle...", width=124, command=_add_pdfs).pack(pady=(0, 6))
        ctk.CTkButton(side_btns, text="▲ Yukarı", width=124, fg_color="#2d3748", command=lambda: _move(-1)).pack(pady=3)
        ctk.CTkButton(side_btns, text="▼ Aşağı", width=124, fg_color="#2d3748", command=lambda: _move(1)).pack(pady=3)
        ctk.CTkButton(side_btns, text="Listeden Kaldır", width=124, fg_color="#5c1616", command=_remove).pack(pady=(8, 0))

        def _do_merge() -> None:
            if len(items) < 2:
                messagebox.showwarning("PDF Birleştir", "Birleştirme için en az 2 PDF dosyası ekleyin.", parent=win)
                return
            dest = filedialog.asksaveasfilename(
                parent=win,
                title="Birleştirilmiş PDF'i Kaydet",
                initialfile=f"{self._default_pdf_stem()}_birlesik.pdf",
                defaultextension=".pdf",
                filetypes=[("PDF Dosyası", "*.pdf")],
            )
            if not dest:
                return
            ok, total, err = self.merge_with_pdfs_to_path(list(items), dest)
            if ok:
                messagebox.showinfo("PDF Birleştir", f"{len(items)} PDF dosyası ({total} sayfa) kaydedildi:\n{dest}", parent=win)
                win.destroy()
            else:
                messagebox.showerror("Birleştirme Hatası", err, parent=win)

        foot = ctk.CTkFrame(win, fg_color="transparent")
        foot.pack(fill="x", padx=14, pady=(4, 12))
        ctk.CTkButton(foot, text="Birleştir ve Kaydet...", fg_color="#1f538d", command=_do_merge).pack(side="left")
        ctk.CTkButton(foot, text="Kapat (ESC)", width=104, fg_color="#37474f", command=win.destroy).pack(side="right")

        focus_child_dialog(win)
        return win

    # ---------- F5.5: Yüksek DPI Görsel, TXT, MD Dışa Aktarma ve Yazdırma ----------

    def open_high_dpi_image_export_dialog(self):
        """Sayfa aralığını 150/300 DPI PNG veya JPEG olarak kaydetme penceresini açar."""
        if self._engine is None or self._page_count <= 0:
            return None
        win = ctk.CTkToplevel(self)
        win.title("🖼️ Yüksek DPI Görsel Kaydet (PNG / JPEG)")
        win.geometry("460x250+260+170")
        win.resizable(False, False)
        win.transient(self)
        win.bind("<Escape>", lambda _e: (win.destroy(), "break")[1])
        self._track_tools_window(win)

        ctk.CTkLabel(
            win,
            text=f"Sayfa aralığı (1–{self._page_count} veya boş = tümü):",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=16, pady=(14, 4))

        range_var = tk.StringVar(value=str(self._current_page + 1))
        ctk.CTkEntry(win, textvariable=range_var, width=420, height=32).pack(padx=16, pady=(0, 10))

        opts_row = ctk.CTkFrame(win, fg_color="transparent")
        opts_row.pack(fill="x", padx=16, pady=(0, 10))
        ctk.CTkLabel(opts_row, text="Çözünürlük:", font=ctk.CTkFont(size=11)).pack(side="left")
        dpi_var = tk.StringVar(value="150 DPI")
        ctk.CTkOptionMenu(opts_row, values=["150 DPI", "300 DPI"], variable=dpi_var, width=110).pack(side="left", padx=(6, 18))
        ctk.CTkLabel(opts_row, text="Format:", font=ctk.CTkFont(size=11)).pack(side="left")
        fmt_var = tk.StringVar(value="PNG")
        ctk.CTkOptionMenu(opts_row, values=["PNG", "JPEG"], variable=fmt_var, width=96).pack(side="left", padx=6)

        info_lbl = ctk.CTkLabel(win, text="Görseller seçilen klasöre {belge}_s001.png/jpg olarak kaydedilir.", font=ctk.CTkFont(size=11), text_color="#94a3b8")
        info_lbl.pack(anchor="w", padx=16, pady=(0, 10))

        def _do_export() -> None:
            try:
                indices = parse_pdf_page_ranges(range_var.get().strip(), self._page_count)
            except ValueError as exc:
                info_lbl.configure(text=f"⚠️ {exc}", text_color="#fca5a5")
                return
            dest_dir = filedialog.askdirectory(parent=win, title="Görsellerin Kaydedileceği Klasörü Seç")
            if not dest_dir:
                return
            dpi_num = 300 if "300" in dpi_var.get() else 150
            fmt_val = fmt_var.get().strip().upper()
            rot_fn = getattr(self, "_effective_rotation", None)
            cnt, _paths = export_pdf_pages_to_images(
                self._engine,
                indices,
                dest_dir,
                dpi=dpi_num,
                fmt=fmt_val,
                base_name=self._default_pdf_stem(),
                rotation_fn=rot_fn,
                theme_key=getattr(self, "_theme_key", "white"),
            )
            self._set_tools_status(f"🖼️ {cnt} sayfa {dpi_num} DPI {fmt_val} olarak kaydedildi.")
            messagebox.showinfo("Görsel Dışa Aktarma", f"{cnt} sayfa ({dpi_num} DPI {fmt_val}) kaydedildi:\n{dest_dir}", parent=win)
            win.destroy()

        btn_row = ctk.CTkFrame(win, fg_color="transparent")
        btn_row.pack(fill="x", padx=16, pady=(2, 12))
        ctk.CTkButton(btn_row, text="Klasör Seç ve Kaydet...", fg_color="#1f538d", command=_do_export).pack(side="left")
        ctk.CTkButton(btn_row, text="Kapat (ESC)", width=104, fg_color="#37474f", command=win.destroy).pack(side="right")

        focus_child_dialog(win)
        return win

    def export_document_as_txt(self, dest_path: Optional[str] = None) -> bool:
        """PDF belgesinin tüm metnini sayfa başlıklarıyla UTF-8 .txt dosyasına kaydeder."""
        if self._engine is None:
            return False
        target = dest_path
        if not target:
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Düz Metin (.txt) Olarak Kaydet",
                initialfile=f"{self._default_pdf_stem()}.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = export_pdf_to_text(self._engine, target)
        if ok:
            self._set_tools_status(f"💾 PDF metni kaydedildi: {os.path.basename(target)}")
        else:
            messagebox.showerror("Dışa Aktarma Hatası", "PDF metni .txt olarak kaydedilemedi.", parent=self)
        return ok

    def export_document_as_markdown(self, dest_path: Optional[str] = None) -> bool:
        """PDF içeriğini başlık ve paragraf yapısını koruyarak UTF-8 .md dosyasına kaydeder."""
        if self._engine is None:
            return False
        target = dest_path
        if not target:
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Markdown (.md) Olarak Kaydet",
                initialfile=f"{self._default_pdf_stem()}.md",
                defaultextension=".md",
                filetypes=[("Markdown Dosyası", "*.md"), ("Tüm Dosyalar", "*.*")],
            )
        if not target:
            return False
        ok = export_pdf_to_markdown(self._engine, target)
        if ok:
            self._set_tools_status(f"💾 Markdown dosyası kaydedildi: {os.path.basename(target)}")
        else:
            messagebox.showerror("Dışa Aktarma Hatası", "PDF içeriği .md olarak kaydedilemedi.", parent=self)
        return ok

    def print_document(self, _event=None) -> bool:
        """PDF dosyasını Windows varsayılan yazdırma işleyicisine gönderir (Ctrl+P, PowerShell yok)."""
        path = str(getattr(self, "file_path", "") or "")
        if not path or not os.path.isfile(path):
            self._set_tools_status("⚠️ Yazdırılacak PDF dosyası diskte bulunamadı.")
            return False
        try:
            os.startfile(path, "print")
            self._set_tools_status("🖨️ Yazdırma isteği Windows varsayılan PDF yazıcısına gönderildi.")
            return True
        except (OSError, AttributeError):
            safe_open_file(path, parent=self)
            self._set_tools_status("ℹ️ Doğrudan yazdırma ilişkilendirilmedi; belge varsayılan uygulamada açıldı.")
            return False

    # ---------- F5.6 / F5.7: Ortak KVKK Maskeleme (True Redaction) ----------

    def analyze_pdf_kvkk(self, options: Optional[RedactionOptions] = None) -> PdfRedactionReport:
        """Açık PDF üzerinde diske yazmadan KVKK hassas veri taraması yapar."""
        if options is not None:
            self._redaction_options = options
        return analyze_pdf_kvkk_matches(self._engine, self._redaction_options)

    def redact_pdf_with_options(
        self,
        dest_path: str,
        options: Optional[RedactionOptions] = None,
        show_labels: bool = True,
    ) -> PdfRedactionReport:
        """Hassas verileri PDF akışından fiziksel olarak silerek yeni *_maskeli.pdf üretir."""
        if options is not None:
            self._redaction_options = options
        rep = redact_pdf_to_file(
            self._engine,
            dest_path,
            options=self._redaction_options,
            show_labels=show_labels,
        )
        if rep.ok:
            self._set_tools_status(f"🛡️ Maskeli PDF kaydedildi: {os.path.basename(dest_path)} ({rep.summary_text})")
        return rep

    def copy_redacted_text(self, options: Optional[RedactionOptions] = None) -> str:
        """Ortak KVKK diyaloğu için PDF'in maskeli metnini panoya kopyalar."""
        rep = self.analyze_pdf_kvkk(options)
        if rep.ok and rep.redacted_text:
            try:
                self.clipboard_clear()
                self.clipboard_append(rep.redacted_text)
                self.update_idletasks()
            except tk.TclError:
                pass
            self._set_tools_status(f"📋 Maskeli metin kopyalandı ({rep.total_replacements} eşleşme).")
        return rep.redacted_text

    def export_redacted_txt(self, options: Optional[RedactionOptions] = None, dest_path: str = "") -> str:
        """Ortak KVKK diyaloğu için PDF'in maskeli metnini UTF-8 .txt olarak kaydeder."""
        target = dest_path
        if not target:
            target = filedialog.asksaveasfilename(
                parent=self,
                title="Maskeli TXT Olarak Kaydet",
                initialfile=f"{self._default_pdf_stem()}_maskeli.txt",
                defaultextension=".txt",
                filetypes=[("Metin Dosyası", "*.txt")],
            )
        if not target:
            return ""
        rep = self.analyze_pdf_kvkk(options)
        if not rep.ok:
            return ""
        try:
            with open(target, "w", encoding="utf-8") as fp:
                fp.write(rep.redacted_text + ("\n" if rep.redacted_text else ""))
            self._set_tools_status(f"💾 Maskeli TXT kaydedildi: {os.path.basename(target)}")
            return target
        except OSError as exc:
            messagebox.showerror("Dışa Aktarma Hatası", str(exc), parent=self)
            return ""

    def open_kvkk_redaction_dialog(self) -> KvkkRedactionDialog:
        """Ortak KVKK maskeleme / anonimleştirme penceresini PDF (True Redaction) modunda açar."""
        win = KvkkRedactionDialog(self, mode="pdf")
        self._track_tools_window(win)
        return win
