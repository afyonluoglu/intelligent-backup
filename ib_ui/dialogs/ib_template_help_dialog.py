import customtkinter as ctk

TEMPLATE_HELP_FONT_SIZE = 13


class TemplateHelpDialog(ctk.CTkToplevel):
    """Dinamik klasör değişkenleri ve çok satırlı Python kodu yazımı için kapsamlı yardım penceresi."""

    HELP_TEXT = """=== 1. DİNAMİK DEĞİŞKEN ŞABLONLARI ===
Hedef klasör altında otomatik alt klasörler oluşturmak için aşağıdaki değişkenleri kullanabilirsiniz:

  • {YYYY}        : Dosya yılı (Örn: 2026)
  • {YY}          : İki haneli yıl (Örn: 26)
  • {MM}          : Dosya ayı (Örn: 11)
  • {MMM}         : Kısa ay adı (Örn: Kas)
  • {DD}          : Dosya günü (Örn: 16)
  • {YYYY-MM}     : Yıl-Ay (Örn: 2026-11)
  • {YYYY-MM-DD}  : Yıl-Ay-Gün (Örn: 2026-11-16)
  • {RUN_DATE}    : Yedeklemenin çalıştırıldığı tarih (2026-11-16)
  • {RUN_TIME}    : Yedeklemenin çalıştırıldığı saat (15-45)
  • {RUN_YYYY}    : Çalıştırma yılı
  • {RUN_MM}      : Çalıştırma ayı
  • {DEVICE}      : Kaynak cihaz adı (Örn: Galaxy S26 Ultra)
  • {DEVICE_TYPE} : Cihaz türü (MTP / USB / DISK)
  • {PROFILE}     : Profil adı
  • {USER}        : Windows kullanıcı adı
  • {PC}          : Bilgisayar adı
  • {CATEGORY}    : Dosya kategorisi (Resim, Video, Belge, Ses, Arşiv, Dosya)
  • {EXT}         : Dosya uzantısı (Örn: jpg, mp4, pdf)
  • {SRC_FOLDER}  : Kuraldaki ana kaynak klasör adı (Örn: Camera)
  • {REL_PATH}    : Kaynak altındaki mevcut göreli alt klasör yolu
  • {SIZE_BUCKET} : Boyut grubu (Kucuk_0-1MB / Orta_1-50MB / Buyuk_50MB+)

Örnek Şablonlar:
  • {DEVICE}\\{YYYY}\\{YYYY-MM}\\{CATEGORY}
  • {RUN_DATE}\\{SRC_FOLDER}\\{REL_PATH}
  • {CATEGORY}\\{SIZE_BUCKET}

{CATEGORY} / category Değerleri ve Uzantı Eşleşmeleri:
  +----------+-----------------------------------------------------------------------+
  | Değer    | Eşleşen Dosya Uzantıları                                              |
  +----------+-----------------------------------------------------------------------+
  | Video    | .mp4, .avi, .mkv, .mov, .wmv, .flv, .webm, .m4v, .3gp                 |
  | Resim    | .jpg, .jpeg, .png, .gif, .bmp, .webp, .heic, .raw, .svg               |
  | Ses      | .mp3, .wav, .flac, .aac, .ogg, .m4a, .wma                             |
  | Belge    | .pdf, .doc, .docx, .xls, .xlsx, .ppt, .pptx, .txt, .md, .csv, .rtf    |
  | Arşiv    | .zip, .rar, .7z, .tar, .gz, .iso                                      |
  | Dosya    | Yukarıdakilerin dışındaki tüm uzantılar ve uzantısız dosyalar         |
  +----------+-----------------------------------------------------------------------+

=== 2. ÇOK SATIRLI PYTHON KODU (ALGORİTMİK HEDEF) ===
'Çok Satırlı Python Kodu' modunda değişkenler tanımlayabilir, if/else, döngü,
re, datetime, os gibi tüm Python modüllerini kullanabilirsiniz.
Çok satırlı kodda son üretilen alt klasör yolunu 'result' değişkenine atayın.

Hazır Gelen Değişkenler (ve ctx sözlüğü):
  • name        : Dosya adı (Örn: 'IMG_20261116_142011.jpg')
  • stem        : Uzantısız dosya adı ('IMG_20261116_142011')
  • ext         : Küçük harf uzantı ('jpg')
  • category    : Dosya kategorisi ('Resim', 'Video' vb.)
  • size_bytes  : Boyut (bayt)
  • size_mb     : Boyut (MB, float)
  • dt          : Dosyanın datetime nesnesi (dt.year, dt.month, dt.day...)
  • run_dt      : Yedekleme anı datetime nesnesi
  • device      : Kaynak cihaz adı
  • device_type : 'MTP', 'USB' veya 'DISK'
  • profile     : Profil adı
  • src_folder  : Kaynak klasör adı
  • rel_path    : Göreli alt klasör yolu

Örnek 1 (Tek Satır İfade):
  f"{dt.year}/{'Yaz' if dt.month in (6,7,8) else 'Diger'}/{category}"

Örnek 2 (Çok Satırlı Değişkenli Kod):
  import re
  m = re.match(r"IMG_(\\d{4})(\\d{2})", name)
  if m: # Dosya adı IMG_YYYYAA... ile başlıyorsa yil_ay = "2026-11" yapar
      yil_ay = f"{m.group(1)}-{m.group(2)}"
  else:
      yil_ay = f"{dt:%Y-%m}"   # Başlamıyorsa yil_ay = "2026-11" yapar
  boyut_klasoru = "Buyuk" if size_mb > 50 else "Normal"
  result = f"{device}/{yil_ay}/{boyut_klasoru}/{category}"

Örnek 3 (dosya uzantısı MD ise dosyalar klasörüne kopyalar)
    if ext == "md":
        result = "dosyalar"
    else:
        result = rel_path  
    
"""

    def __init__(self, parent):
        """Yardım penceresini oluşturur."""
        super().__init__(parent)
        self.title("❓ Dinamik Hedef Şablonu ve Python Kodu Yardımı")
        self.geometry("760x900+200+10")
        self.minsize(640, 480)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(50, self.focus_set)

        txt = ctk.CTkTextbox(self, font=ctk.CTkFont(family="Consolas", size=TEMPLATE_HELP_FONT_SIZE))
        txt.pack(fill="both", expand=True, padx=14, pady=(14, 8))
        txt.insert("1.0", self.HELP_TEXT)
        txt.configure(state="disabled")

        ctk.CTkButton(self, text="Kapat", width=110, fg_color="#1f538d", command=self.destroy).pack(
            side="right", padx=14, pady=(0, 12)
        )
