import time
from datetime import datetime
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from ib_core.ib_template_engine import TemplateEngine, DEFAULT_PYTHON_RULE_CODE
from ib_ui.dialogs.ib_template_help_dialog import TemplateHelpDialog
from ib_editor.ib_syntax_highlighter import setup_python_syntax_tags, highlight_python_syntax


class PythonRuleEditorDialog(ctk.CTkToplevel):
    """Çok satırlı, sandbox korumalı Python hedef klasör kodu yazma ve örnek dosya üzerinde canlı test penceresi."""

    def __init__(self, parent, initial_code="", on_apply_callback=None):
        """Python kural editörü penceresini başlatır."""
        super().__init__(parent)
        self.on_apply_callback = on_apply_callback
        self.title("🐍 Çok Satırlı Python Kural Editörü & Canlı Test")
        self.geometry("1100x950+200+10")
        self.minsize(740, 560)
        self.transient(parent)
        self.grab_set()

        self._initial_code = (initial_code or DEFAULT_PYTHON_RULE_CODE).strip()
        self.build_ui(initial_code or DEFAULT_PYTHON_RULE_CODE)
        self.protocol("WM_DELETE_WINDOW", self.on_cancel_close)
        self.bind("<F5>", lambda _e: self.run_test())
        self.bind("<Control-Return>", lambda _e: self.run_test())
        if hasattr(self, "result_label"):
            self.result_label.configure(
                text="ℹ️ Kodu güvenli sandbox ortamında test etmek için '▶️ Test Et (F5)' düğmesine basın.",
                text_color="#b0bec5",
            )

    def build_ui(self, initial_code):
        """Örnek bağlam alanlarını, çok satırlı kod editörünü ve test çıktı alanını oluşturur."""
        sample_card = ctk.CTkFrame(self)
        sample_card.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(
            sample_card, text="🧪 Test İçin Örnek Dosya Değerleri", font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=0, column=0, columnspan=6, sticky="w", padx=12, pady=(8, 4))

        ctk.CTkLabel(sample_card, text="Dosya Adı:", font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w", padx=(12, 4), pady=4)
        self.sample_name_ent = ctk.CTkEntry(sample_card, width=210, font=ctk.CTkFont(size=12))
        self.sample_name_ent.grid(row=1, column=1, padx=(0, 12), pady=4)
        self.sample_name_ent.insert(0, "IMG_20261116_142011.jpg")

        ctk.CTkLabel(sample_card, text="Boyut (MB):", font=ctk.CTkFont(size=12)).grid(row=1, column=2, sticky="w", padx=4, pady=4)
        self.sample_mb_ent = ctk.CTkEntry(sample_card, width=80, font=ctk.CTkFont(size=12))
        self.sample_mb_ent.grid(row=1, column=3, padx=(0, 12), pady=4)
        self.sample_mb_ent.insert(0, "4.25")

        ctk.CTkLabel(sample_card, text="Tarih:", font=ctk.CTkFont(size=12)).grid(row=1, column=4, sticky="w", padx=4, pady=4)
        self.sample_dt_ent = ctk.CTkEntry(sample_card, width=145, font=ctk.CTkFont(size=12))
        self.sample_dt_ent.grid(row=1, column=5, padx=(0, 12), pady=4)
        self.sample_dt_ent.insert(0, "2026-12-16 14:20")

        ctk.CTkLabel(sample_card, text="Cihaz:", font=ctk.CTkFont(size=12)).grid(row=2, column=0, sticky="w", padx=(12, 4), pady=(2, 8))
        self.sample_dev_ent = ctk.CTkEntry(sample_card, width=210, font=ctk.CTkFont(size=12))
        self.sample_dev_ent.grid(row=2, column=1, padx=(0, 12), pady=(2, 8))
        self.sample_dev_ent.insert(0, "Galaxy S26 Ultra")

        ctk.CTkLabel(sample_card, text="Göreli Yol:", font=ctk.CTkFont(size=12)).grid(row=2, column=2, sticky="w", padx=4, pady=(2, 8))
        self.sample_rel_ent = ctk.CTkEntry(sample_card, width=240, font=ctk.CTkFont(size=12))
        self.sample_rel_ent.grid(row=2, column=3, columnspan=3, sticky="ew", padx=(0, 12), pady=(2, 8))
        self.sample_rel_ent.insert(0, "DCIM\\Camera\\IMG_20261216_142011.jpg")

        code_card = ctk.CTkFrame(self)
        code_card.pack(fill="both", expand=True, padx=14, pady=4)
        ctk.CTkLabel(
            code_card,
            text="Python Kodu (Değişkenler, 're' ve 'datetime' kullanabilir; sonunda 'result = ...' atayabilirsiniz):",
            font=ctk.CTkFont(size=12, weight="bold")
        ).pack(anchor="w", padx=12, pady=(8, 4))

        vars_bar = ctk.CTkFrame(code_card, fg_color="transparent")
        vars_bar.pack(fill="x", padx=12, pady=(0, 4))
        ctk.CTkLabel(
            vars_bar, text="Hazır Değişkenler (Tıkla Ekle):",
            font=ctk.CTkFont(size=13), text_color="#b0bec5"
        ).pack(side="left", padx=(0, 6))
        for var_name in ("name", "stem", "ext", "category", "size_mb", "dt", "device", "src_folder", "rel_path", "size_bucket"):
            ctk.CTkButton(
                vars_bar, text=var_name, width=54, height=22, fg_color="#2c3e50", hover_color="#3b5166",
                font=ctk.CTkFont(family="Consolas", size=13),
                command=lambda v=var_name: self._insert_var_at_cursor(v)
            ).pack(side="left", padx=2)

        self.code_box = ctk.CTkTextbox(code_card, font=ctk.CTkFont(family="Consolas", size=13), height=210)
        self.code_box.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.code_box.insert("1.0", initial_code)
        self._highlight_after_id = None
        self._setup_syntax_tags()
        self._highlight_syntax()
        self.code_box.bind("<KeyRelease>", lambda _e: self._schedule_highlight())

        out_card = ctk.CTkFrame(self)
        out_card.pack(fill="x", padx=14, pady=4)
        out_hdr = ctk.CTkFrame(out_card, fg_color="transparent")
        out_hdr.pack(fill="x", padx=12, pady=(6, 2))
        ctk.CTkLabel(
            out_hdr, text="Test Sonucu & Konsol Çıktısı", font=ctk.CTkFont(size=12, weight="bold")
        ).pack(side="left")
        self.test_status_label = ctk.CTkLabel(
            out_hdr, text="", font=ctk.CTkFont(size=12, weight="bold"), text_color="#a5d6a7"
        )
        self.test_status_label.pack(side="right")

        self.output_box = ctk.CTkTextbox(out_card, font=ctk.CTkFont(family="Consolas", size=12), height=115)
        self.output_box.pack(fill="x", padx=12, pady=(0, 8))

        btn_bar = ctk.CTkFrame(self, fg_color="transparent")
        btn_bar.pack(fill="x", padx=14, pady=(4, 12))

        ctk.CTkButton(
            btn_bar, text="▶️ Kodu Test Et (F5)", fg_color="#1f538d", hover_color="#14375e",
            width=170, command=self.run_test
        ).pack(side="left")

        ctk.CTkButton(
            btn_bar, text="❓ Değişkenler & Yardım", fg_color="#37474f", hover_color="#455a64",
            width=185, command=lambda: TemplateHelpDialog(self)
        ).pack(side="left", padx=(8, 0))

        ctk.CTkButton(
            btn_bar, text="💾 Kodu Uygula ve Kapat", fg_color="#2e7d32", hover_color="#1b5e20",
            width=190, command=self.apply_and_close
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            btn_bar, text="İptal", fg_color="#555555", width=95, command=self.on_cancel_close
        ).pack(side="right")

    def run_test(self):
        """Editördeki Python kodunu örnek dosya bağlamı üzerinde çalıştırıp sonucu gösterir."""
        code_str = self.code_box.get("1.0", "end").strip()
        try:
            # Örnek dosya boyutu değeri
            mb_val = float(self.sample_mb_ent.get().strip().replace(",", ".") or 0)  
        except ValueError:
            mb_val = 1.0
        try:
            # Örnek tarih değeri
            dt_val = datetime.strptime(self.sample_dt_ent.get().strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            dt_val = datetime.now()

        ctx = TemplateEngine.build_context(
            file_name=self.sample_name_ent.get().strip() or "ornek.jpg", # Dosya Adı
            size_bytes=int(mb_val * 1024 * 1024),
            dt=dt_val,
            device=self.sample_dev_ent.get().strip() or "Cihaz", # Cihaz adı
            src_folder="Camera",
            rel_path=self.sample_rel_ent.get().strip(),
        )

        self.output_box.configure(state="normal")
        self.output_box.delete("1.0", "end") # Çıktı penceresini temizle
        t0 = time.perf_counter()
        try:
            comp = TemplateEngine.compile_python_rule(code_str)
            rel_out, stdout_txt = TemplateEngine.run_python_rule(comp, ctx, capture_output=True)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            lines = [f"✅ Üretilen Alt Klasör: {rel_out or '(Kök Hedef Klasör)'}"]
            # Hesaplanan dosya adını ekrana yaz
            lines.append(f"📁 Örnek Tam Yol: D:\\Yedekler\\{rel_out}\\{ctx['name']}" if rel_out else f"📁 Örnek Tam Yol: D:\\Yedekler\\{ctx['name']}")
            if stdout_txt.strip():
                lines.append(f"\n--- print() Çıktısı ---\n{stdout_txt.strip()}")
            self.output_box.insert("1.0", "\n".join(lines))
            self.test_status_label.configure(
                text=f"✅ Çalıştırıldı — {datetime.now():%H:%M:%S} ({elapsed_ms:.2f} ms)",
                text_color="#a5d6a7"
            )
        except Exception as exc:
            friendly_msg = TemplateEngine.format_python_rule_error(exc, code_str=code_str)
            self.output_box.insert("1.0", friendly_msg)
            self.test_status_label.configure(
                text=f"❌ Hata oluştu — {datetime.now():%H:%M:%S}",
                text_color="#ef9a9a"
            )
        self.output_box.configure(state="disabled")

    def _insert_var_at_cursor(self, var_name):
        """Seçili hazır değişken adını kod editöründeki imleç konumuna ekler."""
        self.code_box.insert("insert", var_name)
        self.code_box.focus_set()
        self._highlight_syntax()

    def _setup_syntax_tags(self):
        """Kod editörü için VS Code Dark+ tarzı sözdizimi renklendirme etiketlerini tanımlar."""
        setup_python_syntax_tags(self.code_box)

    def _schedule_highlight(self):
        """Yazma sırasında performansı korumak için 80 ms gecikmeyle renklendirmeyi tetikler."""
        if self._highlight_after_id is not None:
            try:
                self.after_cancel(self._highlight_after_id)
            except tk.TclError:
                pass
        self._highlight_after_id = self.after(80, self._highlight_syntax)

    def _highlight_syntax(self):
        """Editördeki Python kodunu ortak sözdizimi renklendirici ile renklendirir."""
        self._highlight_after_id = None
        highlight_python_syntax(self.code_box, highlight_context_vars=True)

    def on_cancel_close(self):
        """Kaydedilmemiş Python kural değişikliği varsa onay aldıktan sonra pencereyi kapatır."""
        cur_code = self.code_box.get("1.0", "end").strip()
        if cur_code != getattr(self, "_initial_code", ""):
            if not messagebox.askyesno(
                "Kaydedilmemiş Değişiklikler",
                "Python kural kodunda kaydedilmemiş değişiklikler var.\nKaydetmeden çıkmak istediğinize emin misiniz?",
                parent=self
            ):
                return
        self.destroy()

    def apply_and_close(self):
        """Kodu doğrulayıp çağıran pencereye aktarır."""
        code_str = self.code_box.get("1.0", "end").strip()
        if self.on_apply_callback:
            self.on_apply_callback(code_str)
        self.destroy()
