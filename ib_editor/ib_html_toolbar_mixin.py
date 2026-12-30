"""HTML Editör üst araç çubuğu, görünüm modu anahtarları ve dikkat çekici JavaScript onay şeridi Mixin'i."""

import customtkinter as ctk

from ib_ui.explorer.ib_window_utils import attach_tooltip


class HtmlToolbarMixin:
    """HtmlEditorDialog için iki satırlı araç çubuğu, tooltipler ve JS güvenlik uyarı şeridi bileşenleri."""

    def _build_toolbar(self) -> None:
        """İki satırlı ferah araç çubuğunu (dosya, biçim, görünüm ve cihaz/tema/konsol) oluşturur."""
        tb_wrap = ctk.CTkFrame(self, corner_radius=6)
        tb_wrap.pack(fill="x", padx=8, pady=(6, 4))
        self.toolbar_frame = tb_wrap

        tb = ctk.CTkFrame(tb_wrap, fg_color="transparent", height=36)
        tb.pack(fill="x", padx=4, pady=(4, 2))
        tb.pack_propagate(False)

        tb2 = ctk.CTkFrame(tb_wrap, fg_color="transparent", height=32)
        tb2.pack(fill="x", padx=4, pady=(0, 4))
        tb2.pack_propagate(False)
        self.toolbar_row2 = tb2

        open_btn = ctk.CTkButton(tb, text="Aç", width=50, height=28, command=self.open_file_dialog)
        open_btn.pack(side="left", padx=(2, 2), pady=4)
        attach_tooltip(open_btn, "HTML Dosyası Aç", "Diskten bir .html / .htm dosyasını yeni sekmede açar.", shortcut="Ctrl+O")

        self.save_btn = ctk.CTkButton(
            tb, text="Kaydet", width=64, height=28, fg_color="#2e7d32", hover_color="#1b5e20", command=self.save_file
        )
        if not self.read_only:
            self.save_btn.pack(side="left", padx=2, pady=4)
            attach_tooltip(self.save_btn, "Kaydet", "Açık HTML belgesini (isteğe bağlı .bak yedeğiyle) kaydeder.", shortcut="Ctrl+S")

        color_btn = ctk.CTkButton(tb, text="Renk", width=54, height=28, fg_color="#455a64", command=self.open_color_picker_at_cursor)
        color_btn.pack(side="left", padx=(8, 2), pady=4)
        attach_tooltip(color_btn, "Renk Seçici", "İmleçteki CSS rengini renk penceresiyle değiştirir veya yeni renk ekler.")

        palette_btn = ctk.CTkButton(tb, text="Palet", width=54, height=28, fg_color="#455a64", command=self.open_color_palette_panel)
        palette_btn.pack(side="left", padx=2, pady=4)
        attach_tooltip(palette_btn, "Belge Renk Paleti", "Belgedeki tüm renkleri listeler, WCAG kontrastını gösterir ve toplu değiştirir.")

        pretty_btn = ctk.CTkButton(tb, text="Güzelleştir", width=80, height=28, fg_color="#455a64", command=self.format_pretty_html)
        pretty_btn.pack(side="left", padx=(8, 2), pady=4)
        attach_tooltip(pretty_btn, "Kodu Güzelleştir (Pretty Print)", "HTML kodunu düzenli girintili biçime dönüştürür.", shortcut="Ctrl+Shift+F")

        minify_btn = ctk.CTkButton(tb, text="Küçült", width=56, height=28, fg_color="#455a64", command=self.minify_current_html)
        minify_btn.pack(side="left", padx=2, pady=4)
        attach_tooltip(minify_btn, "Kodu Küçült (Minify)", "Yorumları ve gereksiz boşlukları temizleyerek dosya boyutunu azaltır.", shortcut="Ctrl+Shift+M")

        outline_btn = ctk.CTkButton(tb, text="Anahat", width=60, height=28, fg_color="#455a64", command=self.toggle_outline_panel)
        outline_btn.pack(side="left", padx=2, pady=4)
        attach_tooltip(outline_btn, "Belge Yapısı (Anahat)", "Sol tarafta tıklanabilir DOM ağacı panelini açar veya kapatır.", shortcut="Ctrl+Shift+O")

        fold_btn = ctk.CTkButton(tb, text="Katla", width=48, height=28, fg_color="#455a64", command=self.toggle_fold_current_block)
        fold_btn.pack(side="left", padx=2, pady=4)
        attach_tooltip(fold_btn, "Bloğu Katla / Aç", "İmleçteki <style>, <div>, <table> vb. bloğu katlar veya tekrar açar.", shortcut="Ctrl+Shift+[")

        validate_btn = ctk.CTkButton(tb, text="Denetle", width=62, height=28, fg_color="#455a64", command=self.run_html_validation)
        validate_btn.pack(side="left", padx=2, pady=4)
        attach_tooltip(validate_btn, "HTML / CSS / SEO Denetimi", "Kapatılmamış etiketleri, kırık yolları, erişilebilirlik ve SEO etiketlerini denetler.", shortcut="F7")

        self.view_mode_seg = ctk.CTkSegmentedButton(
            tb,
            values=["Kod", "Bölünmüş", "Önizleme"],
            command=self._on_view_mode_segment,
            height=28,
        )
        self.view_mode_seg.set("Bölünmüş")
        self.view_mode_seg.pack(side="right", padx=(6, 4), pady=4)
        for seg_btn in getattr(self.view_mode_seg, "_buttons_dict", {}).values():
            attach_tooltip(seg_btn, "Görünüm Modu", "Sadece kod, iki bölmeli canlı önizleme veya sadece önizleme arasında geçiş yapar.")

        self.pause_preview_btn = ctk.CTkButton(
            tb, text="⏸ Duraklat", width=86, height=28, fg_color="#37474f", command=self.toggle_pause_preview
        )
        self.pause_preview_btn.pack(side="right", padx=2, pady=4)
        attach_tooltip(self.pause_preview_btn, "Canlı Önizlemeyi Duraklat / Devam", "Çok büyük dosyalarda yazarken otomatik önizleme yenilemesini geçici olarak durdurur.")

        self.webview_btn = ctk.CTkButton(
            tb, text="Edge Önizleme", width=106, height=28, fg_color="#1f538d", hover_color="#14375e", command=self.open_webview_preview
        )
        self.webview_btn.pack(side="right", padx=2, pady=4)
        attach_tooltip(self.webview_btn, "Ayrı Edge Penceresinde Aç", "Sayfayı tam ekran/ayrı bir Microsoft Edge WebView2 penceresinde görüntüler.")

        self.ext_browser_btn = ctk.CTkButton(
            tb, text="Tarayıcıda Aç", width=98, height=28, fg_color="#37474f", command=self.open_in_external_browser
        )
        self.ext_browser_btn.pack(side="right", padx=2, pady=4)
        attach_tooltip(self.ext_browser_btn, "Varsayılan Tarayıcıda Aç", "Güncel HTML çıktısını sistemin varsayılan tarayıcısında açar.")

        if hasattr(self, "_build_phase3_toolbar_controls"):
            self._build_phase3_toolbar_controls(tb2)

        tpl_btn = ctk.CTkButton(tb2, text="Şablon / Emmet", width=116, height=26, fg_color="#1f538d", hover_color="#14375e", command=self.open_templates_helper)
        tpl_btn.pack(side="right", padx=(6, 4), pady=3)
        attach_tooltip(tpl_btn, "Şablonlar ve Emmet Yardımcısı", "Hazır HTML5 şablonları, Emmet kısaltma rehberi ve kod parçacıklarını açar.")

        img_btn = ctk.CTkButton(tb2, text="Görsel", width=62, height=26, fg_color="#37474f", command=self.insert_local_image_wizard)
        img_btn.pack(side="right", padx=2, pady=3)
        attach_tooltip(img_btn, "Yerel Görsel Ekle", "Seçilen görseli dosya yolu veya Base64 gömülü <img> etiketi olarak imlece ekler.")

    def _on_view_mode_segment(self, label: str) -> None:
        """SegmentedButton görünüm seçimini editör moduna çevirir."""
        mapping = {"Kod": "code", "Bölünmüş": "split", "Önizleme": "preview"}
        self.set_view_mode(mapping.get(label, "split"))

    def _build_js_security_banner(self, parent) -> None:
        """HTML içinde JavaScript algılandığında gösterilecek tıklanabilir güvenlik şeridini oluşturur."""
        self.js_banner_frame = ctk.CTkFrame(parent, fg_color="#78350f", corner_radius=6)
        self.js_banner_btn = ctk.CTkButton(
            self.js_banner_frame,
            text="",
            fg_color="transparent",
            hover_color="#92400e",
            text_color="#fef3c7",
            anchor="w",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._on_js_banner_click,
        )
        self.js_banner_btn.pack(fill="x", padx=6, pady=4)
        self._bind_js_banner_right_click()
        attach_tooltip(
            self.js_banner_btn,
            "JavaScript Güvenlik Şeridi",
            "Sol tık: JavaScript iznini açar/kapatır.\nSağ tık: HTML kodundaki JS/script satırlarına atlayıp 2 saniye vurgular.",
        )

    def _bind_js_banner_right_click(self) -> None:
        """Banner çerçevesi, düğme, iç tuval ve sonradan oluşan yazı etiketine sağ tık bağlar."""
        if getattr(self, "_js_banner_rc_bound_targets", None) is None:
            self._js_banner_rc_bound_targets = set()
        candidates = [
            getattr(self, "js_banner_frame", None),
            getattr(self, "js_banner_btn", None),
        ]
        btn = getattr(self, "js_banner_btn", None)
        if btn is not None:
            candidates.append(getattr(btn, "_canvas", None))
            candidates.append(getattr(btn, "_text_label", None))
            candidates.extend(btn.winfo_children())
        for target in candidates:
            if target is None or id(target) in self._js_banner_rc_bound_targets:
                continue
            try:
                target.bind("<Button-3>", lambda e: self._on_js_banner_right_click(e), add="+")
                self._js_banner_rc_bound_targets.add(id(target))
            except Exception:
                pass

    def _update_js_security_banner(self, js_info: dict) -> None:
        """Algılanan JS durumuna göre uyarı şeridini gösterir, günceller veya gizler."""
        if not hasattr(self, "js_banner_frame"):
            return
        if not js_info.get("has_js"):
            self.js_banner_frame.pack_forget()
            return

        if self.js_allowed_var.get():
            self.js_banner_frame.configure(fg_color="#14532d")
            self.js_banner_btn.configure(
                hover_color="#166534",
                text_color="#dcfce7",
                text=f"🟢 JavaScript bu dosya için onaylandı ({js_info.get('summary', '')}) — Kapatmak için tıklayın.",
            )
        else:
            self.js_banner_frame.configure(fg_color="#92400e")
            self.js_banner_btn.configure(
                hover_color="#b45309",
                text_color="#fef3c7",
                text=f"⚠️ JavaScript algılandı ({js_info.get('summary', '')}) — Güvenlik için kapalı. Etkinleştirmek için tıklayın.",
            )
        self._bind_js_banner_right_click()
        if self.js_banner_frame.winfo_manager() != "pack":
            self.js_banner_frame.pack(fill="x", padx=4, pady=(4, 2), before=self.preview_container)
