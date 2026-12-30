"""PDF aktif kod / JavaScript tespiti için güvenlik uyarı penceresi ve okuyucu üst şeridi."""

import re
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

from ib_core.ib_pdf_script_extractor import (
    extract_pdf_scripts,
    format_pdf_scripts_report,
)


class PdfScriptDetailsDialog(ctk.CTkToplevel):
    """PDF içindeki JavaScript ve aktif eylem metinlerini çalıştırmadan gösteren ortak salt-okunur inceleme penceresi."""

    def __init__(self, parent, file_name: str, findings=None, source=None, engine=None, password: str = ""):
        """Script detay penceresini verilen bulgu listesi veya PDF kaynağıyla başlatır."""
        super().__init__(parent)
        self._parent_ref = parent
        self.file_name = str(file_name or "PDF Belgesi")
        self.findings = (
            list(findings)
            if findings is not None
            else extract_pdf_scripts(source=source, engine=engine, password=password)
        )
        self._restore_parent_grab = False
        try:
            self._restore_parent_grab = bool(parent is not None and parent.grab_current() is parent)
        except Exception:
            self._restore_parent_grab = False

        self.title(f"📜 PDF Script / Kod İnceleyici — {self.file_name}")
        anchor = parent.winfo_toplevel() if (parent is not None and hasattr(parent, "winfo_toplevel")) else parent
        try:
            if anchor is not None and anchor.winfo_exists():
                self.transient(anchor)
        except Exception:
            pass

        w, h = 760, 540
        try:
            scale = float(self._get_window_scaling())
            if scale <= 0:
                scale = 1.0
        except Exception:
            scale = 1.0

        try:
            scr_w = max(640, int(self.winfo_screenwidth()))
            scr_h = max(480, int(self.winfo_screenheight()))
            phys_w = min(int(round(w * scale)), max(600, scr_w - 24))
            phys_h = min(int(round(h * scale)), max(400, scr_h - 64))
            min_w = min(int(round(600 * scale)), phys_w)
            min_h = min(int(round(400 * scale)), phys_h)
            try:
                tk.Toplevel.minsize(self, min_w, min_h)
            except Exception:
                self.minsize(600, 400)

            if anchor is not None and anchor.winfo_exists():
                anchor.update_idletasks()
                if anchor.winfo_viewable():
                    raw_x = int(anchor.winfo_x())
                    raw_y = int(anchor.winfo_y())
                else:
                    gm = re.search(r"([+-]\d+)([+-]\d+)$", str(anchor.wm_geometry() or ""))
                    if gm:
                        raw_x, raw_y = int(gm.group(1)), int(gm.group(2))
                    else:
                        raw_x = int(anchor.winfo_x())
                        raw_y = int(anchor.winfo_y())
            else:
                raw_x = max(0, (scr_w - phys_w) // 2)
                raw_y = max(0, (scr_h - phys_h) // 2)

            if -32 <= raw_x < scr_w and -32 <= raw_y < scr_h:
                x = max(0, min(raw_x, max(0, scr_w - phys_w - 8)))
                y = max(0, min(raw_y, max(0, scr_h - phys_h - 48)))
            else:
                x, y = raw_x, raw_y

            tk.Toplevel.geometry(self, f"{phys_w}x{phys_h}+{x}+{y}")
        except Exception:
            self.minsize(600, 400)
            self.geometry(f"{w}x{h}")

        self._build_ui()
        self.bind("<Escape>", lambda _e: (self._close(), "break")[1])
        self.protocol("WM_DELETE_WINDOW", self._close)
        if self._restore_parent_grab:
            try:
                self.grab_set()
            except Exception:
                pass
        try:
            self.after(40, lambda: self.focus_set() if self.winfo_exists() else None)
        except Exception:
            pass

    def _build_ui(self) -> None:
        """Üst güvenlik şeridi, bulgular tablosu, salt-okunur kod alanı ve alt düğme çubuğunu kurar."""
        hdr = ctk.CTkFrame(self, fg_color="#3b181c", corner_radius=0, height=54)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(
            hdr,
            text=f"📜 PDF Script / Aktif Kod İnceleyici (Salt-Okunur)  •  {len(self.findings)} bulgu",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#fecaca",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(8, 0))
        ctk.CTkLabel(
            hdr,
            text=f"Dosya: {self.file_name}  •  🛡️ Salt-okunur metin incelemesi — hiçbir kod çalıştırılmaz.",
            font=ctk.CTkFont(size=11),
            text_color="#fde68a",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(0, 6))

        tbl_wrap = tk.Frame(self, bg="#1e2430")
        tbl_wrap.pack(fill="x", padx=12, pady=(10, 6))
        scroll_y = ttk.Scrollbar(tbl_wrap, orient="vertical")
        scroll_y.pack(side="right", fill="y")

        from ib_ui.explorer.ib_table_style import (
            compute_table_rowheight, get_table_body_font, get_table_heading_font, register_treeview_style,
        )
        register_treeview_style("PdfScript.Treeview")
        style = ttk.Style()
        style.configure("PdfScript.Treeview", font=get_table_body_font(), rowheight=compute_table_rowheight())
        style.configure("PdfScript.Treeview.Heading", font=get_table_heading_font())

        self.tree = ttk.Treeview(
            tbl_wrap,
            columns=("xref", "severity", "kind", "summary"),
            show="headings",
            height=min(6, max(3, len(self.findings))),
            style="PdfScript.Treeview",
            yscrollcommand=scroll_y.set,
        )
        self.tree.pack(side="left", fill="x", expand=True)
        scroll_y.config(command=self.tree.yview)
        self.tree.heading("xref", text="Nesne")
        self.tree.heading("severity", text="Risk")
        self.tree.heading("kind", text="Tür")
        self.tree.heading("summary", text="Özet")
        self.tree.column("xref", width=72, anchor="center")
        self.tree.column("severity", width=76, anchor="center")
        self.tree.column("kind", width=190, anchor="w")
        self.tree.column("summary", width=360, anchor="w")
        self.tree.bind("<<TreeviewSelect>>", self._on_finding_selected)

        for idx, f in enumerate(self.findings):
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(f"#{f.xref}", f.severity, f.kind, f.summary),
            )

        self.detail_lbl = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#1d4ed8", "#93c5fd"),
            anchor="w",
        )
        self.detail_lbl.pack(fill="x", padx=14, pady=(4, 2))

        self.code_box = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            fg_color="#161b22",
            text_color="#e6edf3",
            wrap="word",
        )
        self.code_box.pack(fill="both", expand=True, padx=12, pady=(2, 8))

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=12, pady=(0, 12))
        self.copy_btn = ctk.CTkButton(
            btn_bar,
            text="📋 Tümünü Kopyala",
            width=150,
            height=32,
            fg_color="#1f538d",
            hover_color="#14375e",
            command=self._copy_all,
        )
        self.copy_btn.pack(side="left")
        ctk.CTkButton(
            btn_bar,
            text="Kapat (Esc)",
            width=116,
            height=32,
            fg_color="#455a64",
            hover_color="#546e7a",
            command=self._close,
        ).pack(side="right")

        if self.findings:
            self.tree.selection_set("0")
            self.tree.focus("0")
            self._show_finding(0)
        else:
            self.detail_lbl.configure(text="Bilgi")
            self._set_code_text("Bu PDF dosyasında çıkarılabilir aktif kod veya script metni bulunamadı.")

    def _set_code_text(self, text: str) -> None:
        """Salt-okunur kod kutusunun içeriğini güvenle günceller."""
        self.code_box.configure(state="normal")
        self.code_box.delete("1.0", "end")
        self.code_box.insert("1.0", text)
        self.code_box.configure(state="disabled")

    def _show_finding(self, idx: int) -> None:
        """Seçili bulgunun özetini, çözülmüş kod metnini ve varsa ham PDF sözlüğünü gösterir."""
        if idx < 0 or idx >= len(self.findings):
            return
        f = self.findings[idx]
        self.detail_lbl.configure(
            text=f"{f.kind}  •  Risk: {f.severity}  •  PDF Nesne #{f.xref}  •  {f.summary}"
        )
        parts = [f.code_text]
        if f.raw_object and f.raw_object.strip() != f.code_text.strip():
            parts.append("\n\n--- Ham PDF Nesne Sözlüğü ---\n" + f.raw_object)
        self._set_code_text("".join(parts))

    def _on_finding_selected(self, _event=None) -> None:
        """Tablo satırı değiştiğinde alt kod alanını günceller."""
        sel = self.tree.selection()
        if not sel:
            return
        try:
            self._show_finding(int(sel[0]))
        except (TypeError, ValueError):
            pass

    def _copy_all(self) -> None:
        """Tüm script bulgularını biçimli metin olarak panoya kopyalar."""
        report = format_pdf_scripts_report(self.file_name, self.findings)
        try:
            self.clipboard_clear()
            self.clipboard_append(report)
            self.copy_btn.configure(text="✅ Kopyalandı")
            self.after(1400, lambda: self.copy_btn.configure(text="📋 Tümünü Kopyala") if self.winfo_exists() else None)
        except tk.TclError:
            pass

    def _close(self) -> None:
        """Varsa grab kilidini üst pencereye iade edip inceleme penceresini kapatır."""
        try:
            self.grab_release()
        except Exception:
            pass
        if self._restore_parent_grab and self._parent_ref is not None:
            try:
                if self._parent_ref.winfo_exists():
                    self._parent_ref.grab_set()
            except Exception:
                pass
        try:
            self.destroy()
        except Exception:
            pass


def open_pdf_script_inspector_dialog(
    parent,
    file_name: str,
    source=None,
    engine=None,
    password: str = "",
    findings=None,
):
    """Ön izleme ve PDF Okuyucu tarafından ortak kullanılan salt-okunur script detay penceresini açar."""
    return PdfScriptDetailsDialog(
        parent,
        file_name=file_name,
        findings=findings,
        source=source,
        engine=engine,
        password=password,
    )


def confirm_open_risky_pdf_dialog(
    parent,
    file_name: str,
    risks,
    mode: str = "viewer",
    source=None,
    engine=None,
    password: str = "",
) -> bool:
    """Riskli PDF açılmadan veya harici uygulamaya gönderilmeden önce dikkat çekici güvenlik uyarısı gösterir."""
    is_external = str(mode or "viewer").strip().lower() == "external"
    risk_list = list(risks or [])

    dlg = ctk.CTkToplevel(parent)
    dlg.title(
        "🚨 KRİTİK GÜVENLİK UYARISI — Harici PDF Açılışı"
        if is_external
        else "⚠️ GÜVENLİK UYARISI — PDF Aktif Kod Tespiti"
    )
    dlg.resizable(False, False)
    dlg.transient(parent)

    w = 540
    h = min(460, 290 + min(len(risk_list), 5) * 34)
    try:
        parent.update_idletasks()
        x = parent.winfo_rootx() + max((parent.winfo_width() - w) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - h) // 2, 0)
        dlg.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        dlg.geometry(f"{w}x{h}")

    try:
        parent.bell()
    except Exception:
        pass

    result = {"confirmed": False}

    banner_bg = "#b71c1c" if is_external else "#991b1b"
    banner = ctk.CTkFrame(dlg, fg_color=banner_bg, corner_radius=0, height=46)
    banner.pack(fill="x")
    banner.pack_propagate(False)
    banner_txt = (
        "🚨 KRİTİK UYARI — RİSKLİ PDF HARİCİ UYGULAMADA AÇILACAK"
        if is_external
        else "⚠️ GÜVENLİK UYARISI — PDF'TE AKTİF KOD TESPİT EDİLDİ"
    )
    ctk.CTkLabel(
        banner,
        text=banner_txt,
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color="#ffffff",
        anchor="w",
    ).pack(side="left", padx=16, pady=8)

    card = ctk.CTkFrame(
        dlg,
        fg_color="#2a1618",
        border_width=1,
        border_color="#ef5350",
        corner_radius=8,
    )
    card.pack(fill="both", expand=True, padx=16, pady=(12, 10))

    ctk.CTkLabel(
        card,
        text=f"Dosya: {file_name or 'PDF Belgesi'}",
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color="#ffffff",
        anchor="w",
        wraplength=470,
        justify="left",
    ).pack(fill="x", padx=14, pady=(12, 6))

    for r in risk_list[:6]:
        sev = str(getattr(r, "severity", "Orta") or "Orta")
        kind = str(getattr(r, "kind", "Risk") or "Risk")
        detail = str(getattr(r, "detail", "") or "")
        tag_color = "#ff8a80" if sev == "Yüksek" else "#ffcc80"
        ctk.CTkLabel(
            card,
            text=f"• [{sev}] {kind}: {detail}",
            font=ctk.CTkFont(size=12),
            text_color=tag_color,
            anchor="w",
            wraplength=470,
            justify="left",
        ).pack(fill="x", padx=14, pady=2)

    if len(risk_list) > 6:
        ctk.CTkLabel(
            card,
            text=f"... ve {len(risk_list) - 6} bulgu daha",
            font=ctk.CTkFont(size=11),
            text_color="#e0c2c4",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(2, 6))

    note_txt = (
        "🚨 DİKKAT: Adobe Acrobat veya tarayıcı gibi harici uygulamalar bu PDF içindeki\n"
        "script/otomatik eylemleri ÇALIŞTIRABİLİR! Yalnızca güvendiğiniz dosyaları harici açın."
        if is_external
        else "🛡️ Bilgi: Yerleşik PDF Okuyucu, JavaScript veya harici komutları\n"
        "KESİNLİKLE ÇALIŞTIRMAZ. Ancak harici uygulamalarda açarken dikkatli olmalısınız."
    )
    ctk.CTkLabel(
        dlg,
        text=note_txt,
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color=("#b71c1c", "#ff8a80") if is_external else ("#92400e", "#fde68a"),
        anchor="w",
        justify="left",
    ).pack(fill="x", padx=18, pady=(0, 10))

    def _close(confirmed_val: bool) -> None:
        result["confirmed"] = bool(confirmed_val)
        try:
            dlg.grab_release()
        except Exception:
            pass
        try:
            dlg.destroy()
        except Exception:
            pass

    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(fill="x", padx=16, pady=(0, 14))
    if source is not None or engine is not None:
        ctk.CTkButton(
            btn_row,
            text="📜 Script / Kod İçeriğini Gör",
            width=190,
            height=34,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#334155",
            hover_color="#475569",
            command=lambda: open_pdf_script_inspector_dialog(
                dlg, file_name, source=source, engine=engine, password=password
            ),
        ).pack(side="left")
    confirm_btn = ctk.CTkButton(
        btn_row,
        text="⚠️ Yine de Harici Aç" if is_external else "🛡️ Güvenli Okuyucuda Aç",
        width=185,
        height=34,
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="#c62828" if is_external else "#b45309",
        hover_color="#8e0000" if is_external else "#92400e",
        command=lambda: _close(True),
    )
    confirm_btn.pack(side="right", padx=(8, 0))
    cancel_btn = ctk.CTkButton(
        btn_row,
        text="Vazgeç (Esc)",
        width=120,
        height=34,
        font=ctk.CTkFont(size=13),
        fg_color="#455a64",
        hover_color="#546e7a",
        command=lambda: _close(False),
    )
    cancel_btn.pack(side="right")

    dlg.bind("<Escape>", lambda _e: (_close(False), "break")[1])
    dlg.protocol("WM_DELETE_WINDOW", lambda: _close(False))
    dlg.grab_set()
    dlg.after(50, lambda: cancel_btn.focus_set() if cancel_btn.winfo_exists() else None)
    parent.wait_window(dlg)
    return bool(result["confirmed"])


def build_pdf_security_banner(viewer) -> None:
    """PDF Okuyucu üst alanında kapatılabilir aktif kod / script güvenlik uyarı şeridini oluşturur."""
    banner = ctk.CTkFrame(
        viewer,
        fg_color="#451a1d",
        border_width=1,
        border_color="#ef5350",
        corner_radius=6,
        height=34,
    )
    banner.pack_propagate(False)
    viewer._security_banner = banner
    viewer._security_banner_lbl = ctk.CTkLabel(
        banner,
        text="",
        font=ctk.CTkFont(size=11, weight="bold"),
        text_color="#fecaca",
        anchor="w",
    )
    viewer._security_banner_lbl.pack(side="left", fill="x", expand=True, padx=(10, 8))

    def _dismiss() -> None:
        viewer._security_banner_dismissed = True
        refresh_pdf_security_banner(viewer)

    ctk.CTkButton(
        banner,
        text="✕",
        width=28,
        height=24,
        fg_color="transparent",
        hover_color="#7f1d1d",
        text_color="#fecaca",
        command=_dismiss,
    ).pack(side="right", padx=(2, 6), pady=4)
    ctk.CTkButton(
        banner,
        text="🔍 Teknik Denetçi",
        width=124,
        height=24,
        font=ctk.CTkFont(size=11, weight="bold"),
        fg_color="#991b1b",
        hover_color="#7f1d1d",
        command=viewer.open_technical_inspector,
    ).pack(side="right", padx=4, pady=4)
    if hasattr(viewer, "open_script_inspector"):
        ctk.CTkButton(
            banner,
            text="📜 Script / Kod İçeriğini Gör",
            width=182,
            height=24,
            font=ctk.CTkFont(size=11, weight="bold"),
            fg_color="#334155",
            hover_color="#475569",
            command=viewer.open_script_inspector,
        ).pack(side="right", padx=4, pady=4)


def refresh_pdf_security_banner(viewer) -> None:
    """Tespit edilen risk listesine göre PDF güvenlik uyarı şeridini gösterir veya gizler."""
    banner = getattr(viewer, "_security_banner", None)
    if banner is None:
        return
    try:
        if not viewer.winfo_exists():
            return
    except tk.TclError:
        return
    risks = list(getattr(viewer, "_security_risks", None) or [])
    dismissed = bool(getattr(viewer, "_security_banner_dismissed", False))
    if not risks or dismissed:
        if banner.winfo_manager():
            banner.pack_forget()
        return
    kinds = ", ".join(dict.fromkeys(str(getattr(r, "kind", "")) for r in risks if getattr(r, "kind", "")))
    viewer._security_banner_lbl.configure(
        text=f"⚠️ Aktif kod/eylem tespit edildi ({kinds}) — Yerleşik okuyucu script çalıştırmaz."
    )
    if not banner.winfo_manager():
        anchor = getattr(viewer, "paned", None)
        if anchor is not None:
            banner.pack(fill="x", padx=12, pady=(0, 6), before=anchor)
        else:
            banner.pack(fill="x", padx=12, pady=(0, 6))
