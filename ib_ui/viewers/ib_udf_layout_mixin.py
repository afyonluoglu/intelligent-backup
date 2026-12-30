"""UDF (.udf) okuyucu için A4 Sayfa Düzeni ↔ Akışkan Düzen geçiş Mixin'i."""

import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk

from ib_ui.dialogs.ib_settings_defaults_tab import (
    CM_TO_PT,
    format_cm_value,
    load_udf_min_left_margin_cm,
)
from ib_ui.viewers.ib_docx_theme_mixin import DOCX_THEMES

UDF_LAYOUT_SETTING_KEY = "udf_viewer_page_layout"


class UdfLayoutMixin:
    """UdfViewerDialog için kalıcı A4/Akışkan sayfa düzeni, ölçeklenebilir kağıt sahnesi ve kenar boşluğu yönetimini sağlar."""

    _A4_PAGE_WIDTH = 800

    def _init_udf_layout_state(self) -> None:
        """Kayıtlı sayfa düzenini veritabanından yükler."""
        val = "a4"
        db = getattr(self, "db", None)
        if db is not None:
            try:
                raw = str(db.get_setting(UDF_LAYOUT_SETTING_KEY, "a4") or "a4").strip().lower()
                if raw in ("a4", "fluid"):
                    val = raw
            except Exception:
                pass
        self._page_layout = val
        self._estimated_pages = 1
        self._table_cell_texts = []
        self.layout_btn = None
        self._doc_stage = None
        self._paper_frame = None
        self._signed_stripe = None
        self._last_stage_size = (0, 0)
        self._last_layout_sig = None
        self._min_margin_prompt_job = None
        self._min_margin_prompted_for_doc = None

    def _build_layout_button(self, toolbar) -> None:
        """Üst araç çubuğuna A4 ↔ Akışkan düzen geçiş düğmesini ekler."""
        self.layout_btn = ctk.CTkButton(
            toolbar,
            text="📄 A4" if self._page_layout == "a4" else "↔ Akışkan",
            width=78,
            height=30,
            fg_color="#2d3748",
            hover_color="#4a5568",
            command=self.toggle_page_layout,
        )
        self.layout_btn.pack(side="left", padx=(0, 4), pady=7)

    def _build_doc_stage(self, parent_paned, theme_palette: dict) -> None:
        """Ortalanmış A4 kağıt çerçevesi (_paper_frame) ve kaydırma destekli doc_text sahnesini oluşturur."""
        self.stage_frame = tk.Frame(parent_paned, bg=theme_palette["stage_bg"], padx=10, pady=6)
        scroll_y = ttk.Scrollbar(self.stage_frame)
        scroll_y.pack(side="right", fill="y")
        self._doc_scroll_y = scroll_y

        self._doc_stage = tk.Frame(self.stage_frame, bg=theme_palette["stage_bg"])
        self._doc_stage.pack(side="left", fill="both", expand=True)
        self._doc_stage.bind("<Configure>", self._sync_page_layout_geometry)
        self._paper_frame = tk.Frame(self._doc_stage, bg=theme_palette["paper_bg"], bd=0, highlightthickness=0)
        self._signed_stripe = tk.Frame(self._doc_stage, bg="#0f8b9c", bd=0, highlightthickness=0)

        self.doc_text = tk.Text(
            self._doc_stage,
            wrap="word",
            relief="flat",
            padx=32,
            pady=0,
            undo=False,
            yscrollcommand=self._on_doc_yscroll,
        )
        scroll_y.config(command=self.doc_text.yview)
        self._doc_stage.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self._paper_frame.bind("<Control-MouseWheel>", self._on_ctrl_mousewheel)
        self._doc_stage.bind("<MouseWheel>", self._on_stage_mousewheel)
        self._paper_frame.bind("<MouseWheel>", self._on_stage_mousewheel)
        parent_paned.add(self.stage_frame, minsize=400)
        self._apply_page_layout(force=True)

    def _on_stage_mousewheel(self, event) -> str:
        """Kağıt kenar boşlukları üzerinde kaydırma yapıldığında belge metnini dikey kaydırır."""
        tb = getattr(self, "doc_text", None)
        delta = int(getattr(event, "delta", 0) or 0)
        if tb is not None and delta:
            step = -max(1, abs(delta) // 120) if delta > 0 else max(1, abs(delta) // 120)
            try:
                tb.yview_scroll(step * 3, "units")
            except tk.TclError:
                pass
        return "break"

    def _effective_a4_width(self) -> int:
        """DPI ölçeği, sayfa yönü ve yakınlaştırma oranına göre A4 kağıt genişliğini piksel olarak hesaplar."""
        scale = 1.0
        if hasattr(self, "_get_widget_scaling"):
            try:
                scale = max(1.0, min(2.0, float(self._get_widget_scaling())))
            except Exception:
                scale = 1.0
        pf = getattr(getattr(self, "_doc", None), "page_format", None)
        base_w = 1040 if (pf is not None and getattr(pf, "orientation", "portrait") == "landscape") else self._A4_PAGE_WIDTH
        zoom_scale = max(0.5, min(3.0, float(getattr(self, "_zoom_percent", 100) or 100) / 100.0))
        return max(320, int(round(base_w * scale * zoom_scale)))

    def _compute_a4_margins_px(self) -> tuple:
        """UDF <pageFormat> kenar boşluklarını aktif A4 genişliğine ölçekleyerek (sol, sağ, üst, alt) piksel olarak döndürür."""
        target_w = self._effective_a4_width()
        doc = getattr(self, "_doc", None)
        pf = getattr(doc, "page_format", None)
        page_w_pt = max(180.0, float(pf.page_width_pt if pf is not None else 595.28))
        px_per_pt = target_w / page_w_pt
        is_signed = bool(getattr(doc, "is_signed", False))

        raw_l = float(pf.left_margin_pt if pf is not None else 56.69)
        raw_r = float(pf.right_margin_pt if pf is not None else 42.55)
        raw_t = float(pf.top_margin_pt if pf is not None else 36.0)
        raw_b = float(pf.bottom_margin_pt if pf is not None else 36.0)

        min_l = 14 if is_signed else 8
        max_side = max(48, int(target_w * 0.35))
        left_px = max(min_l, min(max_side, int(round(raw_l * px_per_pt))))
        right_px = max(8, min(max_side, int(round(raw_r * px_per_pt))))
        max_total_sides = max(0, target_w - 240)
        if left_px + right_px > max_total_sides and (left_px + right_px) > 0:
            ratio = max_total_sides / float(left_px + right_px)
            left_px = max(min_l, int(round(left_px * ratio)))
            right_px = max(8, int(round(right_px * ratio)))

        max_v = max(24, int(round(90.0 * px_per_pt)))
        top_px = max(8, min(max_v, int(round(raw_t * px_per_pt))))
        bottom_px = max(8, min(max_v, int(round(raw_b * px_per_pt))))
        return left_px, right_px, top_px, bottom_px

    def _effective_max_image_width(self) -> int:
        """Aktif kağıt genişliği ve gerçek sol/sağ kenar boşluklarına göre gömülü görsellerin azami genişliğini döndürür."""
        target_w = self._effective_a4_width()
        if self._page_layout == "a4":
            left_px, right_px, _top_px, _bottom_px = self._compute_a4_margins_px()
            return max(160, target_w - left_px - right_px - 8)
        return max(160, target_w - 48 - 16)

    def _effective_justify_width_px(self) -> int:
        """İki yana yaslama boşluk dağıtımı için kullanılabilir metin satır genişliğini piksel cinsinden döndürür."""
        if self._page_layout == "a4":
            target_w = self._effective_a4_width()
            left_px, right_px, _top_px, _bottom_px = self._compute_a4_margins_px()
            return max(240, target_w - left_px - right_px)
        stage = getattr(self, "_doc_stage", None)
        try:
            stage_w = int(stage.winfo_width() or 0) if stage is not None else 0
        except Exception:
            stage_w = 0
        return max(0, stage_w - 48) if stage_w > 260 else 0

    def _schedule_min_left_margin_check(self) -> None:
        """Pencere hazır olduktan sonra sol kenar boşluğu eşik kontrolünü güvenli biçimde planlar."""
        self._cancel_min_left_margin_check()
        try:
            self._min_margin_prompt_job = self.after(120, self._check_and_prompt_min_left_margin)
        except tk.TclError:
            self._min_margin_prompt_job = None

    def _cancel_min_left_margin_check(self) -> None:
        """Bekleyen sol kenar boşluğu onay zamanlayıcısını iptal eder."""
        job_id = getattr(self, "_min_margin_prompt_job", None)
        self._min_margin_prompt_job = None
        if job_id is not None:
            try:
                self.after_cancel(job_id)
            except tk.TclError:
                pass

    def _check_and_prompt_min_left_margin(self) -> bool:
        """Sol kenar boşluğu ön değerden küçükse kullanıcı onayıyla yalnızca bellekte günceller; diske dokunmaz."""
        self._min_margin_prompt_job = None
        try:
            if not self.winfo_exists():
                return False
        except tk.TclError:
            return False

        min_cm = load_udf_min_left_margin_cm(getattr(self, "db", None), getattr(self, "app_ref", None))
        doc = getattr(self, "_doc", None)
        pf = getattr(doc, "page_format", None)
        if min_cm <= 0.0 or doc is None or getattr(doc, "error", "") or pf is None:
            return False

        cur_cm = float(getattr(pf, "left_margin_pt", 0.0) or 0.0) / CM_TO_PT
        if cur_cm >= (min_cm - 0.01) or getattr(self, "_min_margin_prompted_for_doc", None) is doc:
            return False

        self._min_margin_prompted_for_doc = doc
        cur_txt = format_cm_value(cur_cm)
        min_txt = format_cm_value(min_cm)
        # approved = messagebox.askyesno(
        #     "Sol Kenar Boşluğu Ayarı",
        #     f"Bu belgenin sol kenar boşluğu {cur_txt} cm (Ön değer: {min_txt} cm).\n\n"
        #     f"Okuyucu görünümünde (ve PDF çıktısında) sol kenar boşluğunu {min_txt} cm olarak "
        #     "ayarlamak ister misiniz?\n\n"
        #     "Not: Diskteki orijinal .udf dosyası kesinlikle değiştirilmez.",
        #     parent=self,
        # )
        # if not approved:
        #     return False

        pf.left_margin_pt = round(min_cm * CM_TO_PT, 4)
        self._render_document_content()
        if getattr(self, "status_lbl", None) is not None:
            self.status_lbl.configure(
                text=f"📐 Sol kenar boşluğu yalnızca görünümde {min_txt} cm yapıldı (orijinal dosya değiştirilmedi)."
            )
        return True

    def _sync_page_layout_geometry(self, event=None) -> None:
        """Sahne çerçevesi yeniden boyutlandırıldığında A4/Akışkan kağıt yerleşimini günceller."""
        stage = getattr(self, "_doc_stage", None)
        if stage is None:
            return
        try:
            stage_w = int(getattr(event, "width", 0) or stage.winfo_width() or 0)
            stage_h = int(getattr(event, "height", 0) or stage.winfo_height() or 0)
        except Exception:
            stage_w, stage_h = 0, 0
        cur_sz = (stage_w, stage_h)
        if stage_w <= 20 or cur_sz == getattr(self, "_last_stage_size", (0, 0)):
            return
        self._last_stage_size = cur_sz
        self._apply_page_layout(force=False, stage_w=stage_w, stage_h=stage_h)

    def toggle_page_layout(self) -> None:
        """Sayfa düzenini 'a4' ve 'fluid' arasında değiştirir, DB'ye kaydeder ve belgeyi yeniden çizer."""
        self._page_layout = "fluid" if self._page_layout == "a4" else "a4"
        db = getattr(self, "db", None)
        if db is not None:
            try:
                db.set_setting(UDF_LAYOUT_SETTING_KEY, self._page_layout)
            except Exception:
                pass
        if self.layout_btn is not None:
            self.layout_btn.configure(text="📄 A4" if self._page_layout == "a4" else "↔ Akışkan")
        self._render_document_content()

    def _apply_page_layout(self, force: bool = True, stage_w: int = 0, stage_h: int = 0) -> None:
        """Aktif A4 veya Akışkan düzenine göre kağıt çerçevesini ve doc_text yerleşimini Word okuyucuyla eşdeğer biçimde uygular."""
        tb = getattr(self, "doc_text", None)
        stage = getattr(self, "_doc_stage", None)
        outer = getattr(self, "stage_frame", None)
        paper = getattr(self, "_paper_frame", None)
        if tb is None or outer is None:
            return
        palette = DOCX_THEMES.get(getattr(self, "_theme_key", "white"), DOCX_THEMES["white"])
        try:
            outer.configure(bg=palette["stage_bg"])
            if stage is not None:
                stage.configure(bg=palette["stage_bg"])
            if paper is not None:
                paper.configure(bg=palette["paper_bg"])
        except tk.TclError:
            pass
        if stage is None:
            return
        try:
            stage_w = int(stage_w or stage.winfo_width() or 0)
            stage_h = int(stage_h or stage.winfo_height() or 0)
        except Exception:
            stage_w, stage_h = 0, 0

        target_w = self._effective_a4_width()
        doc = getattr(self, "_doc", None)
        is_signed = bool(getattr(doc, "is_signed", False))
        sig_status = str(getattr(getattr(doc, "signature_report", None), "integrity_status", "") or "")
        stripe_color = "#b91c1c" if sig_status == "tampered" else "#0f8b9c"
        use_fluid = (self._page_layout == "fluid") or (stage_w > 20 and stage_w <= target_w)
        if use_fluid:
            left_px = right_px = 24
            top_px = bottom_px = 18
        else:
            left_px, right_px, top_px, bottom_px = self._compute_a4_margins_px()
            if stage_h > 200:
                max_v_stage = max(16, int(stage_h * 0.15))
                top_px = min(top_px, max_v_stage)
                bottom_px = min(bottom_px, max_v_stage)

        doc_h = (stage_h - top_px - bottom_px) if stage_h > (top_px + bottom_px + 60) else 0
        sig = (
            ("fluid", 0, left_px, right_px, top_px, bottom_px, doc_h, is_signed, stripe_color)
            if use_fluid
            else ("a4", target_w, left_px, right_px, top_px, bottom_px, doc_h, is_signed, stripe_color)
        )
        if not force and sig == self._last_layout_sig:
            return
        self._last_layout_sig = sig

        try:
            if paper is not None:
                paper.place_forget()
                if use_fluid:
                    paper.place(relx=0.0, rely=0.0, anchor="nw", width="", relwidth=1.0, relheight=1.0)
                else:
                    paper.place(relx=0.5, rely=0.0, anchor="n", relwidth="", width=target_w, relheight=1.0)
                paper.lower(tb)
            tb.place_forget()
            h_kw = {"height": doc_h, "relheight": ""} if doc_h > 0 else {"height": "", "relheight": 1.0}
            if use_fluid:
                tb.configure(padx=24, pady=0)
                tb.place(relx=0.0, x=0, y=top_px, anchor="nw", width="", relwidth=1.0, **h_kw)
            else:
                body_w = max(240, target_w - left_px - right_px)
                tb.configure(padx=0, pady=0)
                tb.place(relx=0.5, x=-(target_w // 2) + left_px, y=top_px, anchor="nw", relwidth="", width=body_w, **h_kw)
            stripe = getattr(self, "_signed_stripe", None)
            if stripe is not None:
                stripe.place_forget()
                if is_signed:
                    stripe.configure(bg=stripe_color)
                    if use_fluid:
                        stripe.place(relx=0.0, x=0, y=0, width=8, relheight=1.0)
                    else:
                        stripe.place(relx=0.5, x=-(target_w // 2), y=0, width=8, relheight=1.0)
                    stripe.lift(tb)
        except tk.TclError:
            pass
        try:
            tb.xview_moveto(0.0)
        except tk.TclError:
            pass
