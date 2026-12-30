"""HTML Editör Faz 4: kapsamlı HTML/CSS, kırık yerel kaynak, erişilebilirlik (a11y) ve SEO/Meta denetim motoru."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Optional
import customtkinter as ctk

from ib_core.ib_menu_manager import compute_contrast_ratio
from ib_editor.ib_html_css_parser import extract_document_color_palette, validate_css_blocks
from ib_editor.ib_html_dom_parser import (
    HtmlNode,
    HtmlValidationIssue,
    parse_html_dom,
    validate_html_document,
)
from ib_ui.explorer.ib_window_utils import configure_modal_dialog, release_modal_grab

_EXTERNAL_SCHEMES = ("http://", "https://", "data:", "mailto:", "tel:", "javascript:", "#", "//")


def _is_local_asset_path(raw_url: str) -> bool:
    """Bağlantının disk üzerinde kontrol edilebilir bir yerel yol olup olmadığını döndürür."""
    val = str(raw_url or "").strip()
    if not val:
        return False
    low = val.lower()
    return not any(low.startswith(prefix) for prefix in _EXTERNAL_SCHEMES)


def check_broken_local_links(source: str, base_dir: str = "") -> List[HtmlValidationIssue]:
    """<img src>, <link href> ve <script src> içindeki yerel dosya yollarının varlığını kontrol eder."""
    if not base_dir or not os.path.isdir(base_dir):
        return []
    root, _issues, _dt = parse_html_dom(source)
    findings: List[HtmlValidationIssue] = []

    def _walk(node: HtmlNode) -> None:
        attr_name = ""
        if node.tag in ("img", "script"):
            attr_name = "src"
        elif node.tag == "link":
            attr_name = "href"
        if attr_name:
            raw_ref = str(node.attrs.get(attr_name) or "").strip()
            if _is_local_asset_path(raw_ref):
                clean_ref = raw_ref.split("?", 1)[0].split("#", 1)[0]
                full_path = os.path.normpath(os.path.join(base_dir, clean_ref))
                if clean_ref and not os.path.exists(full_path):
                    findings.append(
                        HtmlValidationIssue(
                            "error",
                            "broken_link",
                            f"Eksik yerel dosya ({node.tag} {attr_name}='{raw_ref}').",
                            line=node.line,
                        )
                    )
        for ch in node.children:
            _walk(ch)

    _walk(root)
    return findings


def check_accessibility_issues(source: str) -> List[HtmlValidationIssue]:
    """Başlık seviyesi atlamaları ve düşük kontrastlı renk kullanımlarını denetler."""
    root, _issues, _dt = parse_html_dom(source)
    findings: List[HtmlValidationIssue] = []
    heading_levels: List[tuple] = []

    def _walk(node: HtmlNode) -> None:
        if node.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            heading_levels.append((int(node.tag[1]), node.line))
        for ch in node.children:
            _walk(ch)

    _walk(root)
    prev_lv = 0
    for lv, line_no in heading_levels:
        if prev_lv and lv > prev_lv + 1:
            findings.append(
                HtmlValidationIssue(
                    "warning",
                    "heading_skip",
                    f"Başlık seviyesi atlandı: <h{prev_lv}> sonrasında <h{lv}> kullanıldı.",
                    line=line_no,
                )
            )
        prev_lv = lv

    # Düşük kontrast uyarısı (koyu/açık zemin tahminiyle)
    palette = extract_document_color_palette(source)
    low_contrast = []
    for item in palette:
        col = str(item["color"])
        if col.startswith("#"):
            ratio_dark = compute_contrast_ratio("#0f172a", col)
            ratio_light = compute_contrast_ratio("#ffffff", col)
            if max(ratio_dark, ratio_light) < 3.0:
                low_contrast.append(col)
    if low_contrast:
        sample = ", ".join(low_contrast[:4])
        findings.append(
            HtmlValidationIssue(
                "info",
                "low_contrast",
                f"Düşük kontrastlı olabilecek renk(ler): {sample}",
                line=1,
            )
        )
    return findings


def extract_seo_meta(source: str) -> Dict[str, str]:
    """Belgedeki <title>, <meta name='description'> ve OpenGraph etiketlerini çıkarır."""
    root, _issues, _dt = parse_html_dom(source)
    seo: Dict[str, str] = {
        "title": "",
        "description": "",
        "og_title": "",
        "og_description": "",
        "og_image": "",
        "lang": "",
    }

    def _collect_text(node: HtmlNode) -> str:
        if node.tag == "#text":
            return node.text
        return "".join(_collect_text(c) for c in node.children if not c.is_comment).strip()

    def _walk(node: HtmlNode) -> None:
        if node.tag == "html" and node.attrs.get("lang"):
            seo["lang"] = node.attrs["lang"].strip()
        elif node.tag == "title" and not seo["title"]:
            seo["title"] = _collect_text(node)
        elif node.tag == "meta":
            name = node.attrs.get("name", "").lower()
            prop = node.attrs.get("property", "").lower()
            content = node.attrs.get("content", "").strip()
            if name == "description":
                seo["description"] = content
            elif prop == "og:title":
                seo["og_title"] = content
            elif prop == "og:description":
                seo["og_description"] = content
            elif prop == "og:image":
                seo["og_image"] = content
        for ch in node.children:
            _walk(ch)

    _walk(root)
    return seo


def run_full_html_audit(source: str, base_dir: str = "") -> Dict[str, Any]:
    """Tüm HTML/CSS, kırık kaynak, erişilebilirlik ve SEO denetimlerini tek seferde çalıştırır."""
    issues = list(validate_html_document(source))
    for css_err in validate_css_blocks(source):
        issues.append(
            HtmlValidationIssue(
                str(css_err.get("severity", "error")),
                str(css_err.get("code", "css_error")),
                str(css_err.get("message", "")),
                line=int(css_err.get("line", 1)),
            )
        )
    issues.extend(check_broken_local_links(source, base_dir=base_dir))
    issues.extend(check_accessibility_issues(source))

    seo = extract_seo_meta(source)
    if str(source or "").strip() and not seo["title"]:
        issues.append(HtmlValidationIssue("info", "missing_title", "<title> etiketi eksik veya boş.", line=1))
    if str(source or "").strip() and not seo["description"]:
        issues.append(HtmlValidationIssue("info", "missing_description", "<meta name=\"description\"> etiketi eksik.", line=1))

    issues.sort(key=lambda i: (0 if i.severity == "error" else (1 if i.severity == "warning" else 2), i.line))
    return {"issues": issues, "seo": seo}


class HtmlValidationDialog(ctk.CTkToplevel):
    """HTML/CSS/a11y bulgularını ve SEO önizleme kartını gösteren denetim penceresi."""

    def __init__(self, parent, source: str, base_dir: str = "", on_jump_line=None) -> None:
        """Denetim raporunu çalıştırıp sekmeli sonuç penceresini açar."""
        super().__init__(parent)
        self._parent = parent
        self._on_jump_line = on_jump_line
        self._audit = run_full_html_audit(source, base_dir=base_dir)
        self.title("HTML / CSS / Erişilebilirlik ve SEO Denetimi")
        configure_modal_dialog(self, parent=parent, width=680, height=460, min_width=560, min_height=360, modal=True)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())
        self._build_ui()

    def _build_ui(self) -> None:
        """Bulgular tablosunu ve SEO/OpenGraph önizleme kartını oluşturur."""
        issues: List[HtmlValidationIssue] = self._audit["issues"]
        seo: Dict[str, str] = self._audit["seo"]

        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=(8, 6))
        t_issues = tabs.add(f"Bulgular ({len(issues)})")
        t_seo = tabs.add("SEO & Meta Önizleme")

        # Bulgular sekmesi
        wrap = tk.Frame(t_issues, bg="#1e222a", relief="solid", bd=1)
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        scroll = ttk.Scrollbar(wrap, orient="vertical")
        scroll.pack(side="right", fill="y")
        self.tree = ttk.Treeview(wrap, columns=("line", "level", "code", "msg"), show="headings", yscrollcommand=scroll.set)
        self.tree.heading("line", text="Satır")
        self.tree.heading("level", text="Seviye")
        self.tree.heading("code", text="Kod")
        self.tree.heading("msg", text="Açıklama")
        self.tree.column("line", width=60, anchor="center")
        self.tree.column("level", width=80, anchor="center")
        self.tree.column("code", width=130, anchor="w")
        self.tree.column("msg", width=340, anchor="w")
        self.tree.tag_configure("error", foreground="#f87171")
        self.tree.tag_configure("warning", foreground="#fbbf24")
        self.tree.tag_configure("info", foreground="#93c5fd")
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.tree.yview)
        for idx, it in enumerate(issues):
            self.tree.insert("", "end", iid=f"iss_{idx}", values=(it.line, it.severity, it.code, it.message), tags=(it.severity,))
        if not issues:
            self.tree.insert("", "end", values=("-", "ok", "-", "Herhangi bir sorun tespit edilmedi."), tags=("info",))
        self.tree.bind("<Double-1>", self._jump_selected)

        # SEO sekmesi
        card = ctk.CTkFrame(t_seo, fg_color="#111827", corner_radius=10, border_width=1, border_color="#334155")
        card.pack(fill="x", padx=12, pady=16)
        display_title = seo["og_title"] or seo["title"] or "(Başlık tanımlı değil)"
        display_desc = seo["og_description"] or seo["description"] or "(Açıklama tanımlı değil — <meta name=\"description\">)"
        ctk.CTkLabel(card, text=display_title, font=ctk.CTkFont(size=18, weight="bold"), text_color="#60a5fa", anchor="w").pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(card, text=display_desc, font=ctk.CTkFont(size=13), text_color="#cbd5e1", anchor="w", justify="left", wraplength=560).pack(fill="x", padx=16, pady=(0, 8))
        meta_line = f"lang: {seo['lang'] or '-'}   •   og:image: {seo['og_image'] or '-'}"
        ctk.CTkLabel(card, text=meta_line, font=ctk.CTkFont(size=11), text_color="#94a3b8", anchor="w").pack(fill="x", padx=16, pady=(0, 14))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=(0, 10))
        ctk.CTkButton(bar, text="Seçili Satıra Git", width=130, command=self._jump_selected).pack(side="left")
        ctk.CTkButton(bar, text="Kapat", width=90, fg_color="#455a64", command=self._close).pack(side="right")

    def _jump_selected(self, _event=None) -> None:
        """Seçili bulgunun kaynak satırına atlar."""
        sel = self.tree.selection()
        if not sel or not callable(self._on_jump_line):
            return
        vals = self.tree.item(sel[0], "values")
        if vals and str(vals[0]).isdigit():
            self._on_jump_line(int(vals[0]))
            self._close()

    def _close(self) -> None:
        """Denetim penceresini güvenli biçimde kapatır."""
        release_modal_grab(self, self._parent)
        self.destroy()
