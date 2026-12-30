"""HTML Editör Faz 5: hazır HTML şablonları, kod parçacıkları (snippet) ve Emmet/Şablon görsel yardımcı ekranı."""

import base64
import mimetypes
import os
import tkinter as tk
from tkinter import filedialog, ttk
from typing import Dict, List, Tuple
import customtkinter as ctk

from ib_editor.ib_html_emmet import expand_emmet_abbreviation
from ib_ui.explorer.ib_window_utils import configure_modal_dialog, release_modal_grab

DEFAULT_HTML5_TEMPLATE = """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Yeni HTML Belgesi</title>
    <style>
        body { font-family: "Segoe UI", sans-serif; background: #0f172a; color: #e2e8f0; padding: 24px; }
        .card { background: #1e293b; border-radius: 10px; padding: 18px; border: 1px solid #334155; }
    </style>
</head>
<body>
    <div class="card">
        <h1>Merhaba HTML!</h1>
        <p>Solda düzenlediğiniz kod sağ tarafta canlı güncellenir.</p>
    </div>
</body>
</html>
"""

HTML_TEMPLATES: Dict[str, str] = {
    "Boş HTML5": """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Yeni Belge</title>
</head>
<body>
    <h1>Başlık</h1>
    <p>İçerik...</p>
</body>
</html>
""",
    "Kılavuz / Dokümantasyon": """<!DOCTYPE html>
<html lang="tr" data-theme="dark">
<head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Kullanım Kılavuzu</title>
    <style>
        :root[data-theme="dark"] { --bg: #0f141c; --card: #1a2332; --text: #ecf2f8; --muted: #94a3b8; --accent: #3b82f6; --border: #2a3950; }
        body { font-family: "Segoe UI", sans-serif; background: var(--bg); color: var(--text); max-width: 960px; margin: 0 auto; padding: 28px; line-height: 1.65; }
        .hero { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; margin-bottom: 18px; }
        section { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 18px 22px; margin-bottom: 14px; }
        h1, h2 { color: var(--accent); margin-bottom: 8px; }
        code { background: #0d121a; padding: 2px 6px; border-radius: 4px; }
    </style>
</head>
<body>
    <div class="hero"><h1>📘 Proje Kılavuzu</h1><p>Adım adım kullanım rehberi.</p></div>
    <section><h2>1. Giriş</h2><p>Açıklama metni ve <code>örnek komut</code>.</p></section>
    <section><h2>2. Kurulum</h2><ul><li>Adım 1</li><li>Adım 2</li></ul></section>
</body>
</html>
""",
    "Kurumsal Rapor": """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8" />
    <title>Kurumsal Rapor</title>
    <style>
        body { font-family: "Segoe UI", sans-serif; background: #f8fafc; color: #0f172a; padding: 32px; }
        .sheet { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 28px; max-width: 900px; margin: 0 auto; }
        h1 { color: #1e3a8a; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; }
        table { width: 100%; border-collapse: collapse; margin-top: 16px; }
        th, td { border: 1px solid #cbd5e1; padding: 10px; text-align: left; }
        th { background: #e2e8f0; }
    </style>
</head>
<body>
    <div class="sheet">
        <h1>Aylık Özet Raporu</h1>
        <p>Tarih: 29.12.2026</p>
        <table>
            <thead><tr><th>Kalem</th><th>Durum</th><th>Not</th></tr></thead>
            <tbody><tr><td>Yedekleme</td><td>Başarılı</td><td>Tüm profiller güncel</td></tr></tbody>
        </table>
    </div>
</body>
</html>
""",
    "E-posta Şablonu": """<!DOCTYPE html>
<html lang="tr">
<head><meta charset="UTF-8" /><title>Bilgilendirme</title></head>
<body style="margin:0;padding:24px;background:#f1f5f9;font-family:'Segoe UI',Arial,sans-serif;">
    <table style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:8px;border:1px solid #cbd5e1;padding:24px;">
        <tr><td>
            <h2 style="color:#1d4ed8;margin-top:0;">Bilgilendirme Mesajı</h2>
            <p style="color:#334155;line-height:1.6;">Merhaba,</p>
            <p style="color:#334155;line-height:1.6;">Bu şablon e-posta istemcileriyle uyumlu satır içi CSS kullanır.</p>
            <a href="#" style="display:inline-block;background:#1d4ed8;color:#ffffff;padding:10px 18px;border-radius:6px;text-decoration:none;">Detayları Gör</a>
        </td></tr>
    </table>
</body>
</html>
""",
    "Kartlı Özet": """<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8" />
    <title>Kartlı Özet</title>
    <style>
        body { font-family: "Segoe UI", sans-serif; background: #0f172a; color: #e2e8f0; padding: 28px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; }
        .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; }
        .kpi { font-size: 28px; font-weight: bold; color: #38bdf8; }
    </style>
</head>
<body>
    <h1>Özet Panel</h1>
    <div class="grid">
        <div class="card"><div>Toplam Dosya</div><div class="kpi">1.248</div></div>
        <div class="card"><div>Yedeklenen</div><div class="kpi">1.248</div></div>
        <div class="card"><div>Hata</div><div class="kpi">0</div></div>
    </div>
</body>
</html>
""",
}

HTML_SNIPPETS: List[Tuple[str, str, str]] = [
    ("Uyarı Kutusu", "Renkli bilgi/uyarı kutusu", '<div style="border-left:4px solid #3b82f6;background:#eff6ff;padding:12px 16px;border-radius:6px;">Bilgi notu...</div>'),
    ("Tablo (3x3)", "Başlıklı 3 sütunlu tablo", "<table>\n    <thead><tr><th>Sütun 1</th><th>Sütun 2</th><th>Sütun 3</th></tr></thead>\n    <tbody><tr><td>A</td><td>B</td><td>C</td></tr><tr><td>D</td><td>E</td><td>F</td></tr></tbody>\n</table>"),
    ("Düğme (Link)", "Modern stilize bağlantı düğmesi", '<a href="#" style="display:inline-block;background:#1d4ed8;color:#fff;padding:8px 16px;border-radius:6px;text-decoration:none;">Tıkla</a>'),
    ("Kart (Card)", "Kenarlıklı içerik kartı", '<div class="card">\n    <h3>Kart Başlığı</h3>\n    <p>Kart açıklaması...</p>\n</div>'),
]

EMMET_CHEATSHEET: List[Tuple[str, str]] = [
    ("!", "Tam HTML5 sayfa iskeleti"),
    ("div.card>h2+p", "Sınıflı kart içinde başlık ve paragraf"),
    ("ul>li*5", "5 maddelik sırasız liste"),
    ("ol>li*3", "3 maddelik numaralı liste"),
    ("table>tr*3>td*4", "3 satırlı, 4 sütunlu tablo"),
    ("section#hero.main>h1+p+a", "ID ve sınıflı bölüm yapısı"),
    (".box*3", "3 adet div.box kutusu"),
    ("img", "Kendi kendine kapanan görsel etiketi"),
]


def build_image_tag_from_file(image_path: str, alt_text: str = "", embed_base64: bool = False) -> str:
    """Yerel görsel dosyasından normal src veya Base64 gömülü <img> etiketi üretir."""
    clean_alt = str(alt_text or os.path.splitext(os.path.basename(image_path))[0])
    if embed_base64 and os.path.isfile(image_path):
        mime = mimetypes.guess_type(image_path)[0] or "image/png"
        with open(image_path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        return f'<img src="data:{mime};base64,{b64}" alt="{clean_alt}" />'
    norm = str(image_path or "").replace("\\", "/")
    return f'<img src="{norm}" alt="{clean_alt}" />'


class HtmlTemplatesAndEmmetDialog(ctk.CTkToplevel):
    """Hazır şablonlar, kod parçacıkları ve Emmet kısaltmaları için görsel yardımcı ve hızlı ekleme ekranı."""

    def __init__(self, parent, on_replace_document=None, on_insert_text=None) -> None:
        """Yardımcı ekranı 3 sekmeli (Şablonlar / Emmet / Parçacıklar) olarak açar."""
        super().__init__(parent)
        self._parent = parent
        self._on_replace_document = on_replace_document
        self._on_insert_text = on_insert_text
        self.title("HTML Şablonlar, Emmet ve Kod Parçacıkları Yardımcısı")
        configure_modal_dialog(self, parent=parent, width=700, height=480, min_width=580, min_height=380, modal=True)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())
        self._build_ui()

    def _build_ui(self) -> None:
        """Üç sekmeli yardımcı arayüzünü oluşturur."""
        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=(8, 6))
        t_tpl = tabs.add("Hazır Şablonlar")
        t_emmet = tabs.add("Emmet Kısaltmaları")
        t_snip = tabs.add("Kod Parçacıkları")

        # 1) Hazır Şablonlar
        tpl_row = ctk.CTkFrame(t_tpl, fg_color="transparent")
        tpl_row.pack(fill="both", expand=True, padx=6, pady=6)
        self.tpl_list = tk.Listbox(tpl_row, width=24, bg="#1e222a", fg="#e6edf3", selectbackground="#1f538d", font=("Segoe UI", 11))
        for name in HTML_TEMPLATES:
            self.tpl_list.insert("end", name)
        self.tpl_list.selection_set(0)
        self.tpl_list.pack(side="left", fill="y", padx=(0, 8))
        self.tpl_preview = tk.Text(tpl_row, bg="#111827", fg="#cbd5e1", font=("Consolas", 10), state="disabled")
        self.tpl_preview.pack(side="left", fill="both", expand=True)
        self.tpl_list.bind("<<ListboxSelect>>", lambda _e: self._refresh_tpl_preview())
        self._refresh_tpl_preview()
        ctk.CTkButton(t_tpl, text="Seçili Şablonu Belgeye Uygula", fg_color="#2e7d32", command=self._apply_selected_template).pack(pady=(0, 6))

        # 2) Emmet Kısaltmaları
        wrap = tk.Frame(t_emmet, bg="#1e222a", relief="solid", bd=1)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.emmet_tree = ttk.Treeview(wrap, columns=("abbr", "desc"), show="headings")
        self.emmet_tree.heading("abbr", text="Kısaltma (yazıp Tab'a basın)")
        self.emmet_tree.heading("desc", text="Açıklama")
        self.emmet_tree.column("abbr", width=220, anchor="w")
        self.emmet_tree.column("desc", width=380, anchor="w")
        self.emmet_tree.pack(fill="both", expand=True)
        for abbr, desc in EMMET_CHEATSHEET:
            self.emmet_tree.insert("", "end", values=(abbr, desc))
        self.emmet_tree.bind("<Double-1>", lambda _e: self._insert_selected_emmet())
        ctk.CTkButton(t_emmet, text="Seçili Kısaltmayı Açıp İmlece Ekle", command=self._insert_selected_emmet).pack(pady=(0, 6))

        # 3) Kod Parçacıkları
        swrap = tk.Frame(t_snip, bg="#1e222a", relief="solid", bd=1)
        swrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.snip_tree = ttk.Treeview(swrap, columns=("name", "desc"), show="headings")
        self.snip_tree.heading("name", text="Parçacık")
        self.snip_tree.heading("desc", text="Açıklama")
        self.snip_tree.column("name", width=180, anchor="w")
        self.snip_tree.column("desc", width=420, anchor="w")
        self.snip_tree.pack(fill="both", expand=True)
        for idx, (s_name, s_desc, _code) in enumerate(HTML_SNIPPETS):
            self.snip_tree.insert("", "end", iid=f"sn_{idx}", values=(s_name, s_desc))
        self.snip_tree.bind("<Double-1>", lambda _e: self._insert_selected_snippet())
        ctk.CTkButton(t_snip, text="Seçili Parçacığı İmlece Ekle", command=self._insert_selected_snippet).pack(pady=(0, 6))

    def _refresh_tpl_preview(self) -> None:
        """Seçili şablonun kod önizlemesini günceller."""
        sel = self.tpl_list.curselection()
        if not sel:
            return
        name = str(self.tpl_list.get(sel[0]))
        self.tpl_preview.configure(state="normal")
        self.tpl_preview.delete("1.0", "end")
        self.tpl_preview.insert("1.0", HTML_TEMPLATES.get(name, ""))
        self.tpl_preview.configure(state="disabled")

    def _apply_selected_template(self) -> None:
        """Seçili hazır şablonu ana editöre uygular."""
        sel = self.tpl_list.curselection()
        if not sel or not callable(self._on_replace_document):
            return
        name = str(self.tpl_list.get(sel[0]))
        self._on_replace_document(HTML_TEMPLATES.get(name, ""))
        self._close()

    def _insert_selected_emmet(self) -> None:
        """Seçili Emmet kısaltmasını HTML'e açıp imlece ekler."""
        sel = self.emmet_tree.selection()
        if not sel or not callable(self._on_insert_text):
            return
        abbr = str(self.emmet_tree.item(sel[0], "values")[0])
        expanded = expand_emmet_abbreviation(abbr)
        if expanded:
            self._on_insert_text(expanded)
            self._close()

    def _insert_selected_snippet(self) -> None:
        """Seçili kod parçacığını imleç konumuna ekler."""
        sel = self.snip_tree.selection()
        if not sel or not callable(self._on_insert_text):
            return
        idx = int(str(sel[0]).replace("sn_", ""))
        self._on_insert_text(HTML_SNIPPETS[idx][2])
        self._close()

    def _close(self) -> None:
        """Yardımcı ekranı kapatır."""
        release_modal_grab(self, self._parent)
        self.destroy()
