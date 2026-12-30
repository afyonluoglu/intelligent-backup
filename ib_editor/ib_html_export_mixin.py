"""HTML Editör Faz 5: tek dosya Base64 paketleme, MD↔HTML dönüşümü, görsel ekleme ve şablon yardımcısı Mixin'i."""

import base64
import mimetypes
import os
import re
from tkinter import filedialog, messagebox

from ib_editor.ib_html_templates import HtmlTemplatesAndEmmetDialog, build_image_tag_from_file

_LINK_CSS_RE = re.compile(r'<link\b[^>]*rel=["\']stylesheet["\'][^>]*href=["\']([^"\']+)["\'][^>]*>', re.IGNORECASE)
_SCRIPT_SRC_RE = re.compile(r'<script\b[^>]*src=["\']([^"\']+)["\'][^>]*>\s*</script\s*>', re.IGNORECASE)
_IMG_SRC_RE = re.compile(r'(<img\b[^>]*src=["\'])([^"\']+)(["\'][^>]*>)', re.IGNORECASE)


def _is_local_ref(ref: str) -> bool:
    """Referansın yerel diskte okunabilir göreli/mutlak bir yol olup olmadığını döndürür."""
    low = str(ref or "").strip().lower()
    return bool(low) and not low.startswith(("http://", "https://", "data:", "//", "#"))


def bundle_html_inline(source: str, base_dir: str) -> str:
    """Harici CSS, JS ve yerel görselleri Base64 data URI ile tek bir taşınabilir HTML dosyasına gömer."""
    text = str(source or "")
    if not base_dir or not os.path.isdir(base_dir):
        return text

    def _inline_css(match: re.Match) -> str:
        href = match.group(1)
        if not _is_local_ref(href):
            return match.group(0)
        full = os.path.normpath(os.path.join(base_dir, href))
        if not os.path.isfile(full):
            return match.group(0)
        with open(full, "r", encoding="utf-8", errors="replace") as fh:
            return f"<style>\n{fh.read()}\n</style>"

    def _inline_js(match: re.Match) -> str:
        src = match.group(1)
        if not _is_local_ref(src):
            return match.group(0)
        full = os.path.normpath(os.path.join(base_dir, src))
        if not os.path.isfile(full):
            return match.group(0)
        with open(full, "r", encoding="utf-8", errors="replace") as fh:
            return f"<script>\n{fh.read()}\n</script>"

    def _inline_img(match: re.Match) -> str:
        src = match.group(2)
        if not _is_local_ref(src):
            return match.group(0)
        full = os.path.normpath(os.path.join(base_dir, src))
        if not os.path.isfile(full):
            return match.group(0)
        mime = mimetypes.guess_type(full)[0] or "image/png"
        with open(full, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        return f"{match.group(1)}data:{mime};base64,{b64}{match.group(3)}"

    text = _LINK_CSS_RE.sub(_inline_css, text)
    text = _SCRIPT_SRC_RE.sub(_inline_js, text)
    text = _IMG_SRC_RE.sub(_inline_img, text)
    return text


def simple_markdown_to_html(md_text: str) -> str:
    """Basit Markdown metnini HTML belgesine dönüştürür."""
    lines = str(md_text or "").splitlines()
    body = []
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        if s.startswith("### "):
            body.append(f"<h3>{s[4:]}</h3>")
        elif s.startswith("## "):
            body.append(f"<h2>{s[3:]}</h2>")
        elif s.startswith("# "):
            body.append(f"<h1>{s[2:]}</h1>")
        elif s.startswith(("- ", "* ")):
            body.append(f"<li>{s[2:]}</li>")
        else:
            conv = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
            conv = re.sub(r"`(.+?)`", r"<code>\1</code>", conv)
            body.append(f"<p>{conv}</p>")
    inner = "\n    ".join(body)
    return (
        '<!DOCTYPE html>\n<html lang="tr">\n<head><meta charset="UTF-8" /><title>MD Dönüşümü</title></head>\n'
        f"<body>\n    {inner}\n</body>\n</html>\n"
    )


def simple_html_to_markdown(html_text: str) -> str:
    """HTML metnindeki başlık, paragraf, liste ve vurgu etiketlerini basit Markdown'a dönüştürür."""
    text = str(html_text or "")
    text = re.sub(r"<style[\s\S]*?</style>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<script[\s\S]*?</script>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<h1[^>]*>([\s\S]*?)</h1>", r"\n# \1\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<h2[^>]*>([\s\S]*?)</h2>", r"\n## \1\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<h3[^>]*>([\s\S]*?)</h3>", r"\n### \1\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<strong[^>]*>([\s\S]*?)</strong>", r"**\1**", text, flags=re.IGNORECASE)
    text = re.sub(r"<code[^>]*>([\s\S]*?)</code>", r"`\1`", text, flags=re.IGNORECASE)
    text = re.sub(r"<li[^>]*>([\s\S]*?)</li>", r"- \1\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<p[^>]*>([\s\S]*?)</p>", r"\1\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


class HtmlExportMixin:
    """HtmlEditorDialog için şablon/Emmet yardımcısı, görsel ekleme, tek dosya paketleme ve MD↔HTML eylemleri."""

    def open_templates_helper(self) -> None:
        """Hazır şablonlar, Emmet kısaltmaları ve kod parçacıkları yardımcı penceresini açar."""
        def _apply_doc(html: str) -> None:
            if not self.read_only:
                self._set_editor_content(html, mark_dirty=True)
                self.refresh_preview_now()

        def _insert_txt(snippet: str) -> None:
            if not self.read_only:
                self.code_text.insert("insert", snippet)
                self._on_content_changed()

        HtmlTemplatesAndEmmetDialog(self, on_replace_document=_apply_doc, on_insert_text=_insert_txt)

    def insert_local_image_wizard(self) -> None:
        """Seçilen yerel görseli normal yol veya Base64 gömülü <img> etiketi olarak imlece ekler."""
        if self.read_only:
            return
        path = filedialog.askopenfilename(
            parent=self,
            title="Görsel Seç",
            filetypes=[("Görseller", "*.png *.jpg *.jpeg *.gif *.webp *.svg *.bmp"), ("Tüm Dosyalar", "*.*")],
        )
        if not path:
            return
        embed = messagebox.askyesno(
            "Görsel Ekleme",
            "Görsel Base64 olarak doğrudan HTML içine gömülsün mü?\n\n"
            "(Evet: tek dosya taşınır • Hayır: dosya yolu bağlanır)",
            parent=self,
        )
        tag = build_image_tag_from_file(path, embed_base64=embed)
        self.code_text.insert("insert", tag)
        self._on_content_changed()

    def export_bundled_single_html(self) -> None:
        """Harici CSS/JS ve yerel görselleri gömerek tek taşınabilir HTML dosyası kaydeder."""
        base_dir = os.path.dirname(self.file_path) if self.file_path else os.getcwd()
        bundled = bundle_html_inline(self.code_text.get("1.0", "end-1c"), base_dir)
        out_path = filedialog.asksaveasfilename(
            parent=self,
            title="Tek Dosya Olarak Paketle (.html)",
            defaultextension=".html",
            filetypes=[("HTML Dosyası", "*.html")],
        )
        if not out_path:
            return
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(bundled)
        self.status_lbl.configure(text=f"Tek dosya paketlendi: {os.path.basename(out_path)}")

    def import_markdown_to_html(self) -> None:
        """Bir Markdown (.md) dosyasını okuyup HTML'e çevirerek editörde açar."""
        if self.read_only:
            return
        path = filedialog.askopenfilename(
            parent=self,
            title="Markdown Dosyasını HTML'e Dönüştür",
            filetypes=[("Markdown Dosyası", "*.md *.markdown"), ("Tüm Dosyalar", "*.*")],
        )
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            html_out = simple_markdown_to_html(fh.read())
        self._set_editor_content(html_out, mark_dirty=True)
        self.refresh_preview_now()

    def export_html_to_markdown(self) -> None:
        """Açık HTML belgesini basit Markdown (.md) dosyasına dönüştürüp kaydeder."""
        md_out = simple_html_to_markdown(self.code_text.get("1.0", "end-1c"))
        out_path = filedialog.asksaveasfilename(
            parent=self,
            title="Markdown Olarak Kaydet (.md)",
            defaultextension=".md",
            filetypes=[("Markdown Dosyası", "*.md")],
        )
        if not out_path:
            return
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(md_out)
        self.status_lbl.configure(text=f"Markdown kaydedildi: {os.path.basename(out_path)}")
