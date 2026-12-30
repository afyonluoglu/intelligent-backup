<div align="center">

# Dosya Yönetici, Akıllı Yedekleme ve Sürüm Takip Sistemi

**Windows için Android (MTP), USB Bellek ve Yerel Disk Odaklı Akıllı Artımlı & Kural Bazlı Toplu Yedekleme, Donanım Tabanlı USB Kilidi, Gelişmiş Arama (`.docx` + `.zip` + İçerik), Dosya Versiyonlama (`_ib_versions` & `_deleted`), 3 Sekmeli Zaman Makinesi Geri Dönüş, Oturum Markdown Notları, Dahili Python / Markdown / JSON / HTML Editörleri, Zengin Word (`.docx`) / UDF (`.udf`) / PDF Okuyucu & Karşılaştırma, Görsel İnceleyici, Ses Oynatıcı, Analitik Raporlama ve Kapsamlı Dosya Format Çevirici Platformu**

![Version](https://img.shields.io/badge/Version-v2.2.0-0D47A1?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![UI](https://img.shields.io/badge/UI-CustomTkinter%20%7C%206%20Themes-1F538D?style=for-the-badge)
![Search](https://img.shields.io/badge/Search-Advanced%20(DOCX%20%2B%20PDF%20%2B%20UDF%20%2B%20ZIP)-00838F?style=for-the-badge)
![Versioning](https://img.shields.io/badge/Versioning-_ib__versions%20%2B%20_deleted-6A1B9A?style=for-the-badge)
![Editors](https://img.shields.io/badge/Editors-Python%20%7C%20Markdown%20%7C%20JSON%20%7C%20HTML%20%7C%20DOCX%20%7C%20PDF%20%7C%20UDF-2E7D32?style=for-the-badge)
![Database](https://img.shields.io/badge/Database-SQLite3%20v10-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-AGPL--3.0-blue?style=for-the-badge)
![Architecture](https://img.shields.io/badge/Modules-375%20Modular%20Files-00695C?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-104%20Test%20Modules-1565C0?style=for-the-badge)

[Kurulum](#-kurulum-ve-çalıştırma) • [Öne Çıkan Özellikler](#-öne-çıkan-özellikler) • [Profil & Analiz](#-adım-adım-kullanım-kılavuzu) • [Gelişmiş Arama](#-gelişmiş-arama-dosya-i̇çerik-word-docx-pdf-udf-ve-zip-arama) • [Versiyonlama & Geri Dönüş](#-dosya-versiyonlama-_ib_versions-ve-geri-dönüş-zaman-makinesi) • [Ön İzleme, Editörler & Okuyucular](#️-hızlı-ön-izleme-editörler-okuyucular-ve-ses-oynatıcı) • [Ayarlar & Modlar](#️-ayarlar-kullanım-modları-ve-menü-özelleştirme) • [Raporlama](#-6-sekmeli-sqlite-raporlama-merkezi) • [Mimari](#-mimari-ve-proje-yapısı) • [CLI](#-komut-satırı-cli-ve-test-çalıştırma)

<br/>

<img src="screenshots/01_main_screen.png" alt="Mobile Explorer & Intelligent Backup Ana Ekran" width="96%" />

</div>

---

## 🎯 Proje Hakkında

**MTP Cihaz Dosya Gezgini & Intelligent Backup (v2.2.0)**; Windows'un yerleşik Shell COM (`Shell.Application`) ve donanım kimliği altyapısını kullanarak Android telefon/tabletlerin (`[MTP]`), çıkarılabilir USB belleklerin (`[USB]`) ve yerel sabit disklerin (`[DISK]`) klasör hiyerarşisini tek bir modern, **6 temalı** masaüstü arayüzünde birleştiren, buradaki dosya türlerine ilişkin editör ve göstericiler içeren kapsamlı bir veri koruma ve dosya yönetimi platformudur.

Uygulama; **donanım seri numaralı USB kilidi ve çoklu USB yönetimi**, **kural bazlı ve çoklu profil toplu yedekleme**, **`_deleted` ayrımlı akıllı kotalı dosya versiyonlama (`_ib_versions`)**, **Gelişmiş Arama (`Ctrl+Shift+F`: mantıksal maskeler, `.docx` + `.pdf` + `.udf` + `.zip` + metin içi arama, Feed to Listbox)**, **çevrimdışı sürüm kataloğu ve Markdown oturum notları**, **proje filtreli etki önizlemeli geri dönüş (Dry-Run)**, **yan yana/birleşik/görsel/zengin Word (`.docx`), PDF (`.pdf`) ve UDF Belge (`.udf`) dahil bir çok format için sürüm karşılaştırma + çevrimdışı HTML raporu + Microsoft Word Track Changes**, **ortak sağ kenar ön izleme ve Geniş Ön İzleme (`Ctrl+Shift+Q`) (`.zip`, A4 zengin `.udf`, `.pdf`, `.py`, `.md`, `.docx`, çok sayfalı `.tif/.tiff`, ses ve en yaygın görüntü formatları dahil)**, **PDF aktif kod/JavaScript güvenlik ön taraması ve salt-okunur Script İnceleyici**, **dahili Python Editör & Çalıştırıcı (`F12` Tanıma Git)**, **ortak KVKK Maskeleme / Anonimleştirme (True Redaction dahil)**, **Görsel İnceleyici & Dahili Ses Oynatıcı**, **arayüz ve CLI üzerinden bütün formatları birbirine çevirme altyapısı**, **kişiselleştirilebilir Kullanım Modları (374 üst menü / sağ tık dahil toplam 598 öğe) ve yerleşik `ib_presets/` hazır paketleri**, **Ayarlar → Ön Değerler (UDF minimum sol kenar boşluğu)**, **4 görünümlü JSON/JSONL IDE** ve **Salt-Okunur Word, UDF, PDF Belge Okuyucu** yeteneklerini harici sunucu gerektirmeden tek noktada sunar.

> [!NOTE]
> Harici ağır veritabanı veya sunucu bağımlılıkları olmadan **CustomTkinter**, **Tkinter**, **Pillow (PIL)**, **SQLite3** ve **Windows yerleşik COM/WMI API'leri** (`pywin32`) üzerine kurulmuştur. Tüm ayarlar, profiller, benzersiz adlandırılmış kurallar, merkezi USB donanım havuzu (`usb_devices`) ve kural USB bağlamaları, kullanım modları/menü tercihleri, arama geçmişi/şablonları, yer imleri, açık sekmeler, tema tercihleri, yedekleme oturumları, oturum Markdown notları ve dosya versiyon geçmişi (`ib_backup_data.db`, **SQLite Şema v10**) içinde kalıcı olarak saklanır.

---

## 🛠️ Kurulum ve Çalıştırma

### 1. Ön Gereksinimler
* **İşletim Sistemi:** Windows 10 veya Windows 11 *(Windows Shell COM / WMI ile MTP telefon tarama, USB donanım seri numarası eşleme ve dosya aktarımı için)*
* **Python Sürümü:** Python 3.10 veya üzeri

### 2. Adım Adım Kurulum
Komut istemini (Terminal / CMD) açarak aşağıdaki komutları sırasıyla çalıştırın:

```bat
:: 1. Proje klasörüne gidin
cd "Intelligent Backup"

:: 2. (Önerilen) Sanal ortam oluşturun ve etkinleştirin
python -m venv .venv
.venv\Scripts\activate

:: 3. Gerekli Python paketlerini yükleyin
pip install -r requirements.txt

:: 4. Uygulamayı başlatın
python intelligent_backup_main.py
```

### 3. Komut Satırı (CLI) ve Test Çalıştırma
Uygulama; arayüzsüz (headless) yedekleme, kurtarma, akıllı tekli/toplu dosya dönüştürme (`convert` / kısa `ibc` komutu) ve izole test çalıştırma yeteneklerine sahiptir. Tüm komutlar ve örnekler için belgenin sonundaki [Komut Satırı (CLI) ve Test Çalıştırma](#-komut-satırı-cli-ve-test-çalıştırma) bölümüne bakabilirsiniz.

```bat
:: Hızlı örnekler
python intelligent_backup_main.py --version
python intelligent_backup_main.py --first-run
python intelligent_backup_main.py --reset-menu-mode
python intelligent_backup_main.py --run-profile "Profil Adı" --dry-run
ibc dilekce.docx dilekce.pdf
```

> [!TIP]
> **Android Telefon Bağlantısı İçin:** Telefonunuzu USB kablosuyla bilgisayara bağladıktan sonra telefon ekran kilidini açın ve USB bildiriminden **"Dosya Aktarımı (MTP)"** modunu seçin. Ardından programın sol üst köşesindeki **`🔄 Yenile`** düğmesine tıklayın. *(Aktif çalıştığınız disk/USB bağlı kalmaya devam ettiği sürece **`🔄 Yenile`** güncel cihaz listesini günceller.)*

---

## ✨ Öne Çıkan Özellikler

| Modül / Alan | Sağlanan Yetenekler |
|---|---|
| **🔌 Çoklu Kaynak Gezgini & 6 Tema** | `[MTP]` telefonlar, `[USB]` bellekler ve `[DISK]` yerel sürücüler arasında anında geçiş; **6 hazır tema** (*Koyu, Açık, Solarized Light, Gruvbox, Forest, Rosé Pine*), `Genel/Görünüm/Araçlar/Editörler/Ayarlar/Yardım` temiz üst menüsü, `Ctrl+Q` Hızlı ve `Ctrl+Shift+Q` Geniş Ön İzleme, `F5` klasör yenileme, açık klasörü koruyan `🔄 Yenile`, tıklanabilir Breadcrumb yol çubuğu, `Ctrl+F` hızlı klasör içi filtreleme, `Ctrl+V` ile panodaki yola atlama, **Windows `.lnk` kısayol navigasyonu**, **gizli (`.noktalı`) klasör gezinmesi**, **kırmızı başlıklı güvenli dosya silme onay penceresi**, **Ayarlar → Dosya Türleri** ile özelleştirilebilir tablo satır renkleri (`.py`, `.md`, `.json`, `.docx`, `.pdf`, görseller, `.mp3`, `.udf` dahil), **Ayarlar → Kullanım** üzerinden seçilebilir çift tıkla açma davranışı ve sağ tık dosya/dönüştürme işlemleri. |
| **📑 Kalıcı Sekmeli Gezinti & Yer İmleri** | `Ctrl+T` / `Ctrl+W` ile çoklu sekme; her sekmede bağımsız cihaz, yol, filtre ve gezinme geçmişi. Takılı olmayan USB/MTP cihazlar için çevrimdışı uyarı katmanı ve cihaz takıldığında otomatik kurtarma. Sık kullanılan klasörleri özel renk ve adla üst çubuğa sabitleme. |
| **🧠 4 Sekmeli Profil, USB Kilidi & Maske Listesi** | Her kural için **zorunlu ve profil içinde benzersiz `🏷️ Kural Adı`**, **donanım seri numaralı USB kilidi ve çoklu USB yönetimi (`🔌 USB Yönet` / `🔒 Şimdi Bağla`)**, **`📋 Liste` Dosya/Maske Listesi Düzenleyici**, gezgin ve arama sonuçlarından **`Seçilen Dosyaları Profile Ekle`**, geçerli kaynak/hedef olmadan otomatik pasif kalan **`🧪 Kuralı Test Et`**, atomik profil adı değiştirme, `Include`/`Exclude` maskeleri, boyut/tarih/gizli klasör filtreleri, dinamik hedef şablonları (`{USB_NAME}`, `{USB_SERIAL}` dahil), Python kural editörü, `_deleted` destekli 4. sekme, JSON içe/dışa aktarım ve `📋 Profili Kopyala`. |
| **🔎 Gelişmiş Arama (`Ctrl+Shift+F`)** | Çoklu klasör/disk/USB kapsamı; mantıksal maskeler (`AND`/`OR`/`NOT` + Türkçe duyarsızlığı + Regex), **Boyut, Tarih & Öznitelik** filtreleri, **Dosya İçi Metin, Word (`.docx`), PDF (`.pdf`), UDF (`.udf`) & `.zip` İçi Arama**, hazır ve kalıcı **Şablonlar**, A4 zengin `.udf` ön izleme + çift tıkla eşleşen sayfa/satıra atlama, tek yerel `.udf` için sağ tık **`PDF Olarak Kaydet`**, **`Listeye Aktar`** (ana pencerede sanal `Arama (N)` sekmesi), **`Kopyaları Bul`**, **`Seçilen Dosyaları Profile Ekle`** ve toplu dosya işlemleri (*Tek Klasöre Topla*, *Klasör Yapısını Koruyarak Kopyala*, *Geri Dönüşüm*, *ZIP*). |
| **🔍 Akıllı Analiz, Kural Bazlı & Toplu Yedekleme** | Artımlı karşılaştırma (`NEW`/`UPDATED`/`SKIPPED`/`EXCLUDED`/`DELETED`), tıklanabilir rozetlerde checkbox seçimi, dahili ön izleme, Python & Word (`.docx`) fark özeti + sağ tık `🔍 Değişenler` (**Yan Yana / Birleşik / Görseller / HTML Raporu / Microsoft Word Karşılaştırma**); **`🔍 Analiz Et` sağ tık menüsüyle** aktif profil için **`🎯 Kural Bazında Analiz Yap...`** veya tüm profiller için **5 sütunlu, üç durumlu (tam/kısmi/boş) kural seçimli `📦 Toplu Analiz...`**, kural detaylı **`📊 Toplu Analiz Sonuç Özeti`**, tek pencerede **`🚀 Toplu Yedek`** + **`📊 Toplu Yedekleme Sonuç Özeti`** ve **`📝 Yedek için Açıklama Hazırla`**. |
| **⏪ 3 Sekmeli Versiyonlama & Geri Dönüş (Zaman Makinesi)** | Değişen dosyaları `_ib_versions\<Profil>\<Tarih>_S<id>` altında, kaynakta silinen dosyaları ise ayrı `_ib_versions\<Profil>\_deleted\<Tarih>_S<id>` altında koruma; **1. Dosya Bazlı Versiyon Geçmişi**, **2. Profil Yedekleme Tarih & Saatleri** (*parlak yeşil ilk-satır açıklama bandı, çift tıklamayla MD ön izleme, sağ tık açıklama düzenleme, hedef kapsam seçenekli Tam Ayna, Değişen/Silinenler, Oturumda Arşivlenenler ve Python satır farkı renkli Oturumda İşlenenler*), **3. Versiyon Depolama Yöneticisi**, **Kök Klasör / Proje Seçimli Etki Önizleme (Restore Dry-Run)** ve **üst pencereye hizalı Yan Yana / Birleşik / Görsel / Zengin Word (`.docx`) / PDF (Metin+Görsel) / UDF (`.udf`) & Korumalı Editör Diff**. |
| **🐍 Dahili Python Editör & İzole Çalıştırıcı** | Ana tablodan, aramadan veya **`Editörler → Python Editör`** menüsünden açılan tam kapsamlı editör: Salt-Okunur / Düzenleme modu (`Ctrl+E`), `F5` **Temp Run** / `Save & Run`, `F9` seçili kod çalıştırma, etkileşimli `stdin`, tıklanabilir Traceback, canlı AST sözdizimi & tanımsız isim kontrolü (`F7`), AST Outline (`Ctrl+Shift+O`), **`F12` / `Ctrl+Tık` Çoklu Modül/Mixin Tanıma Git**, Otomatik Tamamlama (`Ctrl+Space`), Word/Yazdırma biçimli kopyala (`Ctrl+Shift+C`), `Alt+G` / `Ctrl+Alt+G` kalıcı dikey satır kılavuzu, Canlı Disk Farkı (`Ctrl+Shift+D`), `.bak` kaydı ve `F1` (`ib_edit_yardim.html`). |
| **📘 Dahili Markdown Editör & Canlı Bölünmüş Önizleme** | 7 menülü tam kapsamlı MD IDE (`Editörler → Markdown (MD) Editör`): Ön izleme / Düzenleme geçişi (`Ctrl+E`), **Canlı Bölünmüş Önizleme (`Ctrl+Shift+P`)**, ham MD sözdizimi vurgulama (backtick içi korumalı), satır numaraları (`Gutter`), sol İçindekiler (`Ctrl+Shift+O`), Bul & Değiştir (Regex), GitHub uyarı kutuları, görev listeleri (`Ctrl+Shift+X`), Word/Yazdırma biçimli kopyala (`Ctrl+Shift+C`), tablo/bağlantı/görsel/dipnot/emoji/rozet sihirbazları, tablo hizalama, şablonlar, HTML dışa aktarım, belge istatistikleri, DB & dosya kaydı ve `F1` kopya kağıdı. |
| **🧾 Dahili JSON / JSONL Görüntüleyici & Editör** | Harici kütüphane gerektirmeyen tam kapsamlı JSON IDE (`Editörler → JSON Editör`): **4 Görünüm Modu** (*◫ Bölünmüş Ağaç+Kod, 🌳 Tembel/Lazy Ağaç, 📝 Renkli Ham Kod, 📊 Sıralanabilir Tablo*), tıklanabilir **Breadcrumb & JSONPath**, canlı sözdizimi & tekrarlanan anahtar denetimi, **🩹 Hızlı JSON Onarım**, `🎯` JSONPath/anahtar filtresi, kapsam filtreli Bul/Değiştir (`Tümü`/`Anahtarlar`/`Değerler`), ağaçtan tip-güvenli düğüm ekle/düzenle/sil, `CSV`/`Minify`/`Python dict` dışa aktarma, **`.jsonl`/`.ndjson`** desteği, Canlı Disk Farkı (`Ctrl+Shift+D`), `.bak` kaydı, Sürüm Karşılaştırma (`Ctrl+Shift+V`) ve `F1` (`ib_json_yardim.html`). |
| **🌐 Dahili HTML Editör & Canlı Önizleme** | Çoklu sekmeli, satır numaralı sözdizimi renkli **HTML / CSS / JS IDE**: 3 görünüm (*Kod / Bölünmüş / Önizleme*), gömülü **Edge WebView2** canlı önizleme (`tkinterweb` yedekli), **JavaScript güvenlik uyarısı şeridi** ve önizleme konsolu, `Renk`/`Palet`, `Güzelleştir` (`Ctrl+Shift+F`), `Küçült` (`Ctrl+Shift+M`), `Anahat` (`Ctrl+Shift+O`), `Katla` (`Ctrl+Shift+[`), `Denetle` (`F7`), Emmet (`Tab`), `Tarayıcıda Aç` / `Edge Önizleme`, `PDF` ve tek dosya `.html` paketleme, `MD ↔ HTML` dönüşümü. |
| **📄 Zengin Word (`.docx`) Okuyucu & Fark Raporu** | Ana tablo veya ön izlemeden açılan **7 menülü Salt-Okunur Word Okuyucu**: A4/Akışkan düzen, 3 okuma teması (*Beyaz Kağıt, Sepya, Gece*), `F10` Odak / `F11` Tam Ekran, görsel sayfa ayırıcıları, son konum hatırlama, `Ctrl+B`/`F2` yer imleri, `Ctrl+G` Hızlı Atla, 4 sekmeli sürüklenebilir sol panel (*Başlıklar+Scroll-Spy, Tablolar, Görseller, Notlar*), `Aa`/`\b`/`.*`/Türkçe/kapsam araması + sonuç çekmecesi, `%50–%300` zoom, Görsel Lightbox + toplu medya çıkarma, tablo TSV/MD/CSV aktarımı, iç içe tablo desteği, tıklanabilir köprü & dipnot/sonnotlar, `Ctrl+Shift+C` (`CF_HTML`) biçimli kopyala, **PDF / Base64 HTML / `.md` dışa aktarma**, `Ctrl+P` yazdırma, Track Changes inceleme, Teknik Denetçi, pencere içi `🕒 X Yedek Sürüm` karşılaştırma ve `F5`/`FocusIn` yenileme; analiz/geri dönüşte ise **Yan Yana / Birleşik / Gömülü Görseller** diff, çevrimdışı **HTML Raporu** ve **Microsoft Word Track Changes** COM karşılaştırması. |
| **📕 Profesyonel PDF Belge Okuyucu (`PdfViewerDialog`)** | `PyMuPDF` (`fitz`) tabanlı salt-okunur PDF okuyucu: **Lazy Render + LRU önbellek + `±2` prefetch**, **aktif kod / JavaScript güvenlik ön taraması, uyarı penceresi ve salt-okunur Script İnceleyici**, şifreli PDF açma, 3 düzen (*Sürekli / Tek / Çift Sayfa*), `%25–%400` zoom & `90°` döndürme, 3 okuma teması, sayfa üzeri metin seçimi (`Ctrl+C`) / El (`Space`) / Bölge Yakalama (`CF_DIB`/PNG), `Aa`/`\b`/`.*`/`İ-ı` koordinatlı arama + sonuç çekmecesi, tıklanabilir link + `Alt+←/→` geçmişi, **5 sekmeli ikonsuz sol panel** (*Sayfalar, İçindekiler, Notlar, Ekler, Künye*), `Ctrl+G` / `F10` / `F11` / son konum, disk/USB/`.zip` içi PDF arama, **iki modlu Metin + Görsel Fark**, **4 sekmeli Teknik Denetçi** (`Ctrl+I`, PAdES/SHA-256/JS), tablo çıkarımı (TSV/CSV/MD), split/merge, 150/300 DPI PNG/JPEG & `.txt`/`.md`, `Ctrl+P`, **ortak KVKK True Redaction**, taralı/bozuk PDF algılama + **Windows yerleşik Türkçe OCR** (koordinatlı satır birleştirme) ve **UDF'ten doğrudan aranabilir PDF üretimi**. |
| **⚖️ UDF (`.udf`) Okuyucu & Ortak KVKK Maskeleme** | Harici yazılım kurulumu gerektirmeden `.udf` belgelerini açma, **A4 kağıt düzeninde zengin ön izleme**, **iki yana yaslı (`justify`) metin + şeffaf arama**, **Ayarlar → Ön Değerler** minimum sol kenar boşluğu kontrolü, **`E-İmzalı`** rozeti ve sertifika inceleme, 3 sekmeli sol panel (*Bölümler, Görseller, Hukuk*), A4/Akışkan düzen, 3 okuma teması, doğrudan aranabilir A4 PDF / HTML / TXT / DOCX dışa aktarım; **ortak KVKK Maskeleme / Anonimleştirme** penceresi (TCKN, IBAN, telefon, e-posta, plaka, otomatik Ad-Soyad, özel kelimeler; UDF'te maskeli önizleme ve dışa aktarım, PDF'te fiziksel *True Redaction*). |
| **🖼️ Görsel İnceleyici, OCR & Tek Tık Format Dönüştürme** | EXIF uyumlu tam ekran Görsel İnceleyici (2 satırlı kompakt araç çubuğu, klasör içi *Önceki/Sonraki*, **çok sayfalı TIFF (`.tif`/`.tiff`) sayfa gezintisi**, zoom/pan, *Sığdır*/*%100*, `90°` döndürme, *Ayna/Dikey*, GIF/WebP oynatma); arayüz sağ tık menüsünden tek tıkla **DOCX/UDF/MD/HTML → PDF**, **DOCX → UDF**, **Görsel / Çok Sayfalı TIFF → Görsel / PDF Albüm / Çok Sayfalı Türkçe OCR `.txt`** ve **Çoklu PDF Birleştirme**. |
| **🎵 Dahili Ses Oynatıcı & Kuyruk Yönetimi** | Sağ kenar ön izlemede zengin ses kartı (*Albüm, Süre, Format, `Arka Planda Çal` / `Oynatıcıda Aç`*); tam oynatıcıda hız (`1x`), `A-B` döngü, uyku zamanlayıcısı, ses/denge, `X ile durdur`, *Tekrar/Karıştır*, sürükle-bırak kuyruk yönetimi, `↓ Arka Plana Al` ve ana pencere durum çubuğunda aktif oynatma göstergesi. |
| **⚙️ Ayarlar, Kullanım Modları & Menü Özelleştirme** | **4 sekmeli Ayarlar penceresi:** **Arayüz** (aktif Kullanım Modu, menü fontu/renkleri, 8 hazır palet, canlı önizleme & kontrast oranı), **Dosya Türleri** (uzantıya göre tablo satır renkleri, kalın/italik stil, WCAG kontrast kontrolü, JSON içe/dışa aktarma), **Kullanım** (`Çift tıklama kendi göstericisini açsın`) ve **Ön Değerler** (UDF minimum sol kenar boşluğu — cm); **374 üst menü (sağ tık dahil toplam 598) öğelik Kullanım İşlemleri ağacı**, **yerleşik `ib_presets/` hazır paketleri** (*Sade Kullanım*, ilk açılışta *"Diğer Kullanımlar"* combobox'ı, `menu_tasarim_kılavuz.HTML`), imzalı JSON içe/dışa aktarım ve `Ctrl+Alt+Shift+R` / `--reset-menu-mode` acil kurtarma. |
| **🛡️ Güvenlik, Dayanıklılık & Raporlama** | Python kuralları için **AST sandbox**, Windows uzun yol (`MAX_PATH`) & symlink/junction döngü koruması, ~%5 paylı disk alanı denetimi, sürücü kopmasında erken durma, **SQLite Şema v10** (`WAL` + ifade indeksleri + otomatik `.bak` migrasyon yedeği + `usb_devices` + `search_history`/`search_presets`), `AUDIT` işlem günlükleri (`ib_app.log`), SHA-256 çift dosya tespiti, **6 sekmeli SQLite analitik raporları** (HTML/CSV dışa aktarım) ve **3 etkileşimli HTML yardım ve tasarım rehberi** (`ib_detay_yardim.html`, `ib_edit_yardim.html`, `ib_json_yardim.html`). |

---

## 📖 Adım Adım Kullanım Kılavuzu

### 1️⃣ Cihaz Seçimi ve Dosya Gezgini Kullanımı
1. **Cihaz Seçin:** Üst çubuğun solundaki **`📱 Cihaz Seçin`** açılır listesinden telefonunuzu (`[MTP]`), USB belleğinizi (`[USB]`) veya yerel diskinizi (`[DISK]`) seçin.
2. **Klasörlerde Gezinin:** Sol klasör ağacından bir klasöre tıkladığınızda sağ tabloda içindeki dosya ve klasörler boyut, tür ve tarihleriyle listelenir. Python (`.py`) dosyaları parlak yeşil, Markdown (`.md`) dosyaları turkuaz, JSON (`.json` / `.jsonl`) dosyaları sarı ve Word (`.docx`) dosyaları lila renkle ayırt edilir. **Ayarlar → Kullanım** sekmesindeki *Çift tıklama kendi göstericisini açsın* seçeneği açıksa `.py`, `.md`, `.json`, `.docx`, `.pdf`, `.udf`, görsel ve ses dosyaları doğrudan yerleşik göstericisinde açılır; kapalıysa Windows varsayılan uygulamasıyla açılır. Sağ tık menüsü veya üstteki **`Editörler`** menüsü ile de istediğiniz okuyucu/düzenleyiciye geçebilirsiniz.
3. **Hızlı Seçim, Filtreleme ve Ön İzleme:**
   * Sağ tablonun üstündeki **`🔎 Klasörde filtrele...`** (`Ctrl+F`) kutusuna yazarak anlık filtreleme yapabilirsiniz (`Esc` temizler).
   * Tablodaki **İsim, Tür, Boyut veya Tarih sütun başlığına sağ tıklayarak** maskeli seçim penceresini açabilir (Örn: `*.jpg; *.mp4` veya `2026-11*`) ve uyan dosyaları tek seferde seçebilirsiniz.
   * **`Ctrl+Q`** ile Hızlı Ön İzleme, **`Ctrl+Shift+Q`** ile tüm yan panelleri gizleyen **Geniş Ön İzleme** modunu açabilirsiniz.
   * **`Görünüm → Tema`** menüsünden 6 farklı hazır tema arasında canlı geçiş yapabilirsiniz.
4. **Windows Kısayolları (`.lnk`), Gizli Klasör Gezinmesi ve Güvenli Dosya Silme Onayı:**
   > **Ne işe yarar?** Windows kısayol dosyalarının (`.lnk`) gösterdiği klasör veya dosyalara doğrudan geçmenizi, `.git`/`.venv` gibi gizli (nokta ile başlayan) klasörlerde takılmadan gezinmenizi ve dosya silerken yanlışlıkla veri kaybetmenizi önleyen dikkat çekici bir onay penceresi görmenizi sağlar. *Örnek:* Masaüstündeki bir proje `.lnk` kısayoluna çift tıkladığınızda program doğrudan hedef klasörü açar; bir dosyayı silmek istediğinizde ise kırmızı başlıklı **`⚠️ DİKKAT — Dosya Silme Onayı`** penceresi dosya adlarını, sayısını ve toplam boyutunu gösterip güvenli varsayılan olarak **`Vazgeç`** düğmesine odaklanır.
   * **Adım Adım Kullanım:** Klasör kısayolu (`.lnk`) üzerinde çift tıklayarak hedefe atlayın; sol ağaçta görünmeyen noktalı klasörlere sağ tablodan çift tıklayarak girin; dosya silmek için sağ tık **`Sil`** seçip açılan kırmızı başlıklı pencerede listeyi doğruladıktan sonra onaylayın.

---

### 2️⃣ Adım Adım Yedekleme Profili Oluşturma (4 Sekme + Yardımcı Araçlar)

Sağ üstteki Profil kartından **`➕ Yeni`** butonuna tıklayarak (veya bir klasöre/seçili dosyalara sağ tıklayıp **`Klasörü Profile Ekle`** / **`Seçilen Dosyaları Profile Ekle...`** diyerek) **Yedekleme Profili Oluştur / Düzenle** penceresini açın:

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/07_01_profile_rules.png" width="100%" alt="Profil Kuralları Sekmesi" /><br/>
      <b>1. Sekme (📋 Kurallar): Kural Adı, USB Kilidi, Maske Liste & 8 Sütunlu Tablo</b>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/07_02_profile_filters.png" width="100%" alt="Gelişmiş Filtreler Sekmesi" /><br/>
      <b>2. Sekme (🎯 Gelişmiş Filtreler): Boyut, Tarih & Öznitelik</b>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/07_03_profile_dynamic_dest.png" width="100%" alt="Dinamik Hedef Şablonları" /><br/>
      <b>3. Sekme (🧩 Dinamik Hedef & Dayanıklılık)</b>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/07_04_profile_versioning.png" width="100%" alt="Versiyonlama ve Saklama Politikası" /><br/>
      <b>4. Sekme (⏪ Versiyonlama, Silinen Saklama Süresi & Kota)</b>
    </td>
  </tr>
</table>

<br/>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/07_05_profile_usb_management.png" width="100%" alt="USB Yönetimi ve Çoklu USB Tanıtma" /><br/>
      <b>🔌 Hedef / Kaynak USB Yönetimi & Çoklu USB Tanıtma</b><br/>
      <sub>Fabrika donanım seri numarası eşleme, takma ad ve çoklu USB politikası</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/07_06_profile_mask_list.png" width="100%" alt="Dosya ve Maske Listesi Düzenleyici" /><br/>
      <b>📋 Dosya / Maske Listesi Düzenleyici (<code>📋 Liste</code>)</b><br/>
      <sub>Çoklu dosya ve maskeleri arama, sıralama, disk varlık kontrolü ve tekilleştirme</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/07_07_profile_rule_test.png" width="100%" alt="Kural Maske Testi" /><br/>
      <b>🧪 Kural Maske Testi (Örnek Dosyalar)</b><br/>
      <sub>Kuralı kaydetmeden önce gerçek dosyalar üzerinde <i>Dahil / Hariç</i> önizlemesi</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/07_profile_python_coding.png" width="100%" alt="Python Kural Editörü" /><br/>
      <b>🐍 Sözdizimi Renkli Python Kural Editörü & Canlı Test</b><br/>
      <sub><code>get_subfolder(ctx)</code> ile AST sandbox altında akıllı alt klasörleme</sub>
    </td>
  </tr>
</table>

1. **📋 Kurallar Sekmesi & 🔒 USB Donanım Kimliği:** Her kural için **zorunlu ve profil içinde benzersiz `🏷️ Kural Adı`** girin *(kaynak klasör seçildiğinde son klasör adından otomatik öneri doldurulur)*. Telefondan (`🌲 Telefondan Seç`) veya bilgisayardan (`📂 Bilgisayardan Gözat`) kaynak/hedef klasör seçin. Seçilen klasör bir USB bellek veya harici USB SSD üzerindeyse program **fabrika donanım seri numarasını + bölüm numarasını** *(yönetici izni ve PowerShell olmadan)* otomatik olarak kurala bağlar; **`🔌 USB Yönet`** penceresinden aynı kurala 2. veya 3. bir USB tanıtabilir, takma ad verebilir ve çoklu USB çalışma politikasını (*Bana sor / Takılı tümünde uygula / İlk tanıtılanı kullan*) seçebilirsiniz. Doğru USB farklı bir harfle (`D:` → `G:`) takılsa bile otomatik tanınır; farklı bir USB aynı harfi alsa dahi yanlış işlem kesinlikle engellenir.
2. **📋 Dosya / Maske Listesi & 🧪 Kuralı Test Et:** `🎯 Kopyalanacak` ve `🚫 Hariç Tutulan` alanlarının yanındaki **`📋 Liste`** (`📋 N öğe`) düğmesiyle satır satır liste yöneticisini açabilir, doğrudan dosya ekleyip A-Z sıralayabilir ve yinelenenleri temizleyebilirsiniz. Geçerli kaynak ve hedef tanımlandığında aktifleşen **`🧪 Kuralı Test Et`** butonu örnek dosyalar üzerinde anında Dahil/Hariç sonucunu gösterir.
3. **🎯 Gelişmiş Filtreler Sekmesi:** Min/Maks dosya boyutu (MB), `Son X Gün` veya tarih aralığı (`YYYY-AA-GG`), `.git` / `.venv` nokta klasörleri ve gizli/sistem dosyası filtrelerini tanımlayın.
4. **🧩 Dinamik Hedef & Dayanıklılık Sekmesi:** `{DEVICE}\{USB_NAME}\{YYYY}\{YYYY-MM}\{CATEGORY}` gibi şablonlarla (çoklu kaynak USB ayrımı için `{USB_NAME}` / `{USB_SERIAL}` destekli) veya özel `get_subfolder(ctx)` Python koduyla otomatik alt klasörleme ve `0–10` yeniden deneme dayanıklılığı ayarlayın.
5. **⏪ Versiyonlama & Saklama Politikası Sekmesi:** Değişen (`UPDATED`) ve isteğe bağlı olarak kaynakta silinen (`DELETED`) dosyaları `_ib_versions` altında (silinenler ayrı `_deleted` alt klasöründe) muhafaza edin; **Dosya Başına Maks. Sürüm**, **Maks. Saklama Süresi (Gün)**, bağımsız **Silinen Dosya Saklama Süresi (Gün)**, **Maks. Tekil Dosya Boyutu (MB)** ve 4 katmanlı akıllı öncelikli **Maks. Versiyon Klasörü Kotası (GB)** kurallarını belirleyin.
6. **Profil Yeniden Adlandırma, Kopyalama & JSON Taşıma:** **`✏️ Düzenle`** ile bir profilin adını değiştirdiğinizde geçmiş oturumlar (`backup_sessions`), sürüm kayıtları (`file_versions`) ve toplu analiz tercihleri aynı SQLite işleminde yeni ada aktarılır *(diskteki eski `_ib_versions` klasörlerine dokunulmaz, şablonda `{PROFILE}` varsa onay uyarısı verilir)*. **`📋 Profili Kopyala`** ile aynı profili farklı bir diske/USB'ye uyarlayabilir, **`Araçlar → Profilleri Dışa/İçe Aktar (JSON)`** ile kural adlarıyla birlikte yedekleyebilirsiniz.

---

### 3️⃣ Analiz, Kural Bazlı & Toplu Yedekleme, Canlı İlerleme ve Oturum Notu

<table>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/04_03_02_analysis_result1.png" width="100%" alt="Analiz Sonuçları" /><br/>
      <b>🔍 Artımlı Analiz Özeti & Tıklanabilir Rozetler</b><br/>
      <sub><i>Yeni</i>, <i>Güncellenen</i>, <i>Atlanan</i>, <i>Filtrelenen</i> ve <i>Silinen</i> özetleri</sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/04_03_01_analysis_result_preview.png" width="100%" alt="Analiz Penceresinde Ön İzleme" /><br/>
      <b>👁️ Analiz Listesinde Ön İzleme & Kısmi Seçim</b><br/>
      <sub>Checkbox ile dosya seçme, sağ ön izleme ve Python satır farkı</sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/05_01_backup_progress.png" width="100%" alt="Canlı Yedekleme İlerlemesi ve Açıklama Hazırlama" /><br/>
      <b>🚀 Canlı Yedekleme & Oturum Açıklaması</b><br/>
      <sub>Yeni, Güncellenen, Silinen (<code>_ib_versions</code>) koruması ve <i>Yedek Açıklaması</i></sub>
    </td>
  </tr>
</table>

<br/>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/04_01_analysis_multi%20profile.png" width="100%" alt="Toplu Analiz Profil ve Kural Seçimi" /><br/>
      <b>📦 Toplu Analiz — Profil ve Kural Seçimi (5 Sütunlu Ağaç)</b><br/>
      <sub>Kaynak ve Hedef cihaz/kural yolları, üç durumlu (tam/kısmi/boş) seçim, kısmi çevrimiçi kural desteği ve turuncu kilitli satırlar</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/04_02_analysis_multi%20profile_summary.png" width="100%" alt="Toplu Analiz Sonuç Özeti" /><br/>
      <b>📊 Toplu Analiz Sonuç Özeti (Kural Detaylı Ağaç)</b><br/>
      <sub>Her profilin altında analiz edilen her kuralın ayrı Yeni/Güncellenen/Atlanan/Filtrelenen/Silinen ve boyut özeti</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/05_02_01_backup_multibackup.png" width="100%" alt="Toplu Yedekleme Canlı İlerleme" /><br/>
      <b>🚀 Toplu Yedekleme — Sıralı Çoklu Profil İlerlemesi</b><br/>
      <sub>Üstte turuncu toplu ilerleme çubuğu, profil sayacı, <i>Toplu Özet</i>, oturum açıklaması ve <i>✅ Bitti</i></sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/05_02_02_backup_multibackup-summary.png" width="100%" alt="Toplu Yedekleme Sonuç Özeti" /><br/>
      <b>📋 Toplu Yedekleme Sonuç Özeti Tablosu</b><br/>
      <sub>Her profilin tamamlanma durumu, kopyalanan/hatalı dosya sayısı, boyutu ve süresi tek tabloda</sub>
    </td>
  </tr>
</table>

1. **Adım 1 — `🔍 Analiz Et`:** Dosyalar `🟢 Yeni`, `🟡 Güncellenen`, `⚪ Atlanan`, `🚫 Filtrelenen` ve (aktifse) `🗑️ Silinen` olarak ayrılır. Rozetlere tıkladığınızda açılan detay penceresinde checkbox ile kısmi seçim yapabilir, **`👁️ Ön izleme`** ile dosyaları inceleyebilir ve güncellenen Python ile Word (`.docx`) dosyalarında canlı değişim özeti + sağ tık **`🔍 Değişenler`** karşılaştırmasını kullanabilirsiniz.

#### 📄 Word (`.docx`) Değişiklik Karşılaştırma — Dahili Önizleme, HTML Raporu & Microsoft Word

<table>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/04_03_03_01_analysis_diff_preview.png" width="100%" alt="Dahili Zengin Word Fark Karşılaştırma" /><br/>
      <b>⚖️ Dahili Zengin Word (<code>.docx</code>) Farkı</b><br/>
      <sub>Yan Yana / Birleşik / Görseller sekmeleri, kelime içi vurgu, <i>Sadece Değişenler</i> ve <i>S/B Metin</i></sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/04_03_03_02_analysis_diff_HTML_review.png" width="100%" alt="Çevrimdışı HTML Fark Raporu" /><br/>
      <b>🌐 Çevrimdışı HTML Karşılaştırma Raporu</b><br/>
      <sub>Tarayıcıda <i>Tema Değiştir</i>, <i>Sadece Değişenleri Göster</i> ve <i>Yazdır / PDF Kaydet</i></sub>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/04_03_03_03_analysis_diff_MSWord_review.png" width="100%" alt="Microsoft Word Track Changes Karşılaştırması" /><br/>
      <b>📝 Microsoft Word Track Changes (COM)</b><br/>
      <sub>Orijinal dosyaları kilitlemeden geçici kopyalarla Word'ün kendi <i>Düzeltmeler</i> panelinde inceleyin</sub>
    </td>
  </tr>
</table>
2. **Adım 2 — `🚀 Yedekle` & Oturum Notu:** Güncellenen dosyaların hedefteki önceki şekilleri üzerine yazılmadan önce `_ib_versions` altına, kaynakta silinenler `_deleted` alt klasörüne alınır. Sol alttaki **`📝 Yedek için Açıklama Hazırla`** ile dahili Markdown Editör üzerinden bu oturuma zengin sürüm notu kaydedebilirsiniz.
3. **🎯 Kural Bazında Analiz Yap (Tek Profil — Sağ Tık):**
   * Ana ekranda bir yedekleme profili seçiliyken **`🔍 Analiz Et`** düğmesine **sağ tıklayıp `🎯 Kural Bazında Analiz Yap...`** seçtiğinizde *(Anlık Seçim / Manuel modda bu seçenek görünmez)*, yalnızca aktif profilin kuralları sadeleştirilmiş seçim penceresinde açılır.
   * Yalnızca seçtiğiniz alt kurallar analiz edilir, bitiminde **kural detaylı Sonuç Özeti** açılır, yedekle düğmesi **`🚀 Yedekle`** olarak kalır ve Toplu Analiz'in kayıtlı çoklu-profil tercihleri hiç bozulmaz.
4. **📦 Toplu Analiz ve Toplu Yedekleme (Çoklu Profil + Kural Bazlı):**
   * **`🔍 Analiz Et`** düğmesine **sağ tıklayıp `📦 Toplu Analiz...`** (veya `Araçlar → 📦 Toplu Analiz...`) seçtiğinizde tüm profiller ve altındaki kurallar 5 sütunlu (`Profil / Kural Adı`, `Kaynak Cihaz / Kural Yolu`, `Hedef Cihaz / Kural Yolu`, `Kurallar`, `Hazırlık Durumu`) açık ağaçta listelenir.
   * **Üç durumlu (Tri-State)** profil onay kutusu (`☑` tam / `⊟` kısmi / `☐` boş) ile profil veya tek tek kural seçebilir, **kısmi çevrimiçi profillerde** (hedef diski takılı olmayan tek bir kural varken) yalnızca çevrimdışı veya pasif kural kilitlenip diğer hazır kuralları çalıştırabilirsiniz.
   * Profil sırası (`▲`/`▼`), profil/kural seçimleri, 5 sütun genişliği ve **`⏸️ Her yedeklemeden sonra bekle`** tercihi SQLite veritabanında hatırlanır.
   * Analiz bitince **kural detaylı `📊 Toplu Analiz Sonuç Özeti`** açılır; **`🚀 Toplu Yedek`** ile 0 dosyalı profiller atlanarak tüm seçili kurallar tek pencerede yedeklenir ve sonunda **`📋 Toplu Yedekleme Sonuç Özeti`** ile raporlanır.

#### 🔌 Birden Fazla Tanıtılmış USB Takılıyken Hedef / Kaynak USB Seçimi

> **Ne işe yarar?** Aynı yedekleme kuralına birden fazla yedek USB disk tanıttığınızda ve bu disklerin hepsi aynı anda bilgisayara takılı olduğunda, program yanlış diske yedek atmak yerine size hangi disklere işlem yapılacağını sorar. *Örnek:* Ofis için kullandığınız **4TB Extreme** ve evde sakladığınız **DMAG-4TB-Pro** disklerinin ikisi de takılıyken *"Bana sor"* politikası aktifse, yalnızca seçtiğiniz disk(ler) için analiz ve yedekleme yapılır.

<div align="center">
  <img src="screenshots/04_04_analysis_USB_selection.png" width="58%" alt="Birden Fazla Tanıtılmış USB Takılı Seçim Penceresi" /><br/>
  <b>🔌 Birden Fazla Tanıtılmış USB Takılı — Hedef / Kaynak USB Seçimi</b><br/>
  <sub>Sürücü harfi, donanım adı, takma ad ve seri numarası özetiyle yalnızca seçili disklerde devam edin</sub>
</div>

1. Profil kuralındaki **`🔌 USB Yönet`** penceresinde çoklu USB çalışma politikasını **`Bana sor`** olarak bırakın.
2. Analiz veya yedekleme başlattığınızda birden fazla tanıtılmış USB takılıysa seçim penceresi otomatik açılır.
3. İşlem yapılmasını istediğiniz USB sürücülerini işaretleyip **`✅ Seçilenlerle Devam Et`** düğmesine tıklayın.

---

## 🔎 Gelişmiş Arama (Dosya, İçerik, Word `.docx`, PDF, UDF `.udf` ve `.zip` Arama)

Ana pencereden **`Araçlar → Gelişmiş Arama...`** menüsüyle veya **`Ctrl + Shift + F`** kısayoluyla açılan Gelişmiş Arama penceresi, yerel diskler ve USB sürücülerde yüksek hızlı dosya ve içerik araması sunar:

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/10_advanced_search-1.png" width="100%" alt="Gelişmiş Arama İsim ve Dışlama Sekmesi" /><br/>
      <b>1. İsim &amp; Dışlama Sekmesi, Sağ Tık Menüsü &amp; MD Ön İzleme</b><br/>
      <sub>Türkçe duyarsız arama, mantıksal maskeler (<code>AND/OR/NOT</code>) ve sağ panelde zengin Markdown ön izleme</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/10_advanced_search-2.png" width="100%" alt="Gelişmiş Arama Boyut Tarih Öznitelik ve Dosya İşlemleri" /><br/>
      <b>2. Boyut, Tarih &amp; Öznitelik Sekmesi + Toplu Dosya İşlemleri</b><br/>
      <sub>Boyut/tarih ön ayarları, öznitelik filtreleri ve <i>Tek Klasöre Topla / Klasör Yapısını Koru / ZIP</i> aksiyonları</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/10_advanced_search-3A.png" width="100%" alt="Gelişmiş Arama Kod İçeriği Arama" /><br/>
      <b>3. Dosya İçi Metin Arama — Kod Dosyaları (<code>.py</code>)</b><br/>
      <sub>Eşleşen satırlar listesi, sarı vurgu ve çift tıkla ilgili satıra doğrudan atlama</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/10_advanced_search-3B.png" width="100%" alt="Gelişmiş Arama Word docx İçeriği Arama" /><br/>
      <b>4. Word (<code>.docx</code>) İçi Paragraf &amp; Tablo Arama</b><br/>
      <sub>Harici kütüphane gerektirmeden <code>.docx</code> içi metin tarama ve eşleşen paragraf ön izlemesi</sub>
    </td>
  </tr>
</table>

* **4 Özel Filtre Sekmesi:**
  1. **İsim & Dışlama:** `;` ile çoklu klasör ve maske arama, `AND / OR / NOT` mantıksal ifadeler, **Türkçe Duyarsız (`ş=s, ğ=g...`)**, `Regex`, gürültü klasörlerini (`.git`, `node_modules`, `__pycache__`) tek tıkla atlama, `Derinlik` sınırı ve hızlı dosya türü rozetleri (*Tümü, Görsel, Belge, Kod, Arşiv, Video, Ses, Klasör*).
  2. **Boyut, Tarih & Öznitelik:** `0 B`, `< 1 MB`, `1–100 MB`, `> 100 MB`, `> 1 GB` ön ayarları, Oluşturma/Değiştirme tarihi aralıkları ve `Gizli / Sistem / Salt Okunur / Arşiv` öznitelik filtreleri.
  3. **Dosya İçi Metin, PDF, Word, UDF & ZIP:** Metin/kod dosyalarının yanı sıra **`.docx`** (paragraf, tablo, üst/alt bilgi), **`.pdf`** (diskte ve `.zip` arşivlerinde), **`.udf`** (UDF belgeleri) ve **`.zip`** arşivlerinin içindeki dosyalarda mantıksal (`(önceki OR sonraki) AND NOT taslak`), `Regex`, `Tam Kelime` ve ters (`İÇERMEYENLER`) arama; sağ ön izlemede eşleşen sayfa/satıra/paragrafa çift tıklayarak doğrudan o konuma gitme.
  4. **Şablonlar:** 4 yerleşik arama şablonu (*Son 7 Günde Değişen Python Dosyaları*, *100 MB Üzeri Büyük Dosyalar*, *Boş Klasörler ve 0 Byte Dosyalar*, *Son 30 Günün Belgeleri*) + kendi arama ayarlarınızı SQLite veritabanına kaydetme.
* **Sonuçlar Üzerinde Güçlü Eylemler:** **`Listeye Aktar`** ile arama sonuçlarını ana penceredeki sekmeler çubuğuna **`Arama (N)`** sanal sekmesi olarak aktarma, **`Kopyaları Bul`** ile sonuçlar içindeki aynı dosyaları tespit etme, **`Seçilen Dosyaları Profile Ekle...`** ile bulunan dosyaları tek tıkla yedekleme profiline kural yapma, **`Yedek Versiyonlarını Göster`** ve toplu dosya işlemleri (*Tek Klasöre Topla (Düz)*, *Klasör Yapısını Koruyarak Kopyala*, *Geri Dönüşüm*, *ZIP Sıkıştır*).

---

## ⏪ Dosya Versiyonlama (`_ib_versions`) ve Geri Dönüş (Zaman Makinesi)

### Klasör Yapısını Bozmayan Görünür `_ib_versions` ve `_deleted` Mimarisi
Ana hedef klasörünüzdeki dosya ve klasör hiyerarşisi **asla bozulmaz** ve her zaman en güncel dosyaları içerir. Değişen (`UPDATED`) dosyaların önceki sürümleri oturum tarih-saat damgasıyla, kaynakta silinen (`DELETED`) dosyalar ise karışıklığı önlemek için ayrı **`_deleted`** alt klasöründe saklanır:

```text
D:\Telefon_Yedekleri\                                    <-- Kuralın Ana Hedef Klasörü (Yapısı Bozulmaz)
├── DCIM\Camera\IMG_001.jpg                              <-- Her zaman EN GÜNCEL dosya (orijinal adıyla)
├── Belgeler\Rapor.docx                                  <-- Her zaman EN GÜNCEL dosya (orijinal adıyla)
└── _ib_versions\                                        <-- Görünür Versiyon Muhafaza Klasörü (Gizli Değildir)
    └── Aylik_Telefon_Yedegim\                           <-- Profil Adı
        ├── 2026-11-10_14-20-00_S1\                      <-- Güncellenen (UPDATED) dosyaların eski halleri
        │   └── Belgeler\Rapor.docx
        ├── 2026-11-18_09-15-30_S2\
        │   ├── DCIM\Camera\IMG_001.jpg
        │   └── Belgeler\Rapor.docx
        └── _deleted\                                    <-- Kaynakta Silinen (DELETED) Dosyalar Ayrı Klasörde
            └── 2026-11-27_14-07-31_S92\
                └── Belgeler\Eski_Taslak.docx            <-- Ayrı saklama süresi ve akıllı kota koruması altında
```

> [!TIP]
> **4 Katmanlı Akıllı Kota Politikası:** Profilde toplam versiyon klasörü kotası (GB) tanımlandığında ve kota aşıldığında sistem rastgele silme yapmaz; sırasıyla önce **(1)** güncellenen (`UPDATED`) en eski sürümleri, **(2)** diğer normal sürümleri, **(3)** aynı silinen dosyanın daha eski kopyalarını ve **en son çare olarak (4)** silinen bir dosyanın tek kalan kopyasını temizler.

### 3 Sekmeli "Geri Dön" Penceresi, Oturum Notu Bandı ve Etki Önizleme (Restore Dry-Run)

<div align="center">
  <img src="screenshots/09_00_restore_file_tab.png" width="90%" alt="1. Sekme Dosya Bazlı Versiyon Geçmişi" /><br/>
  <b>📄 1. Sekme: Dosya Bazlı Versiyon Geçmişi &amp; Çevrimdışı Veritabanı Kataloğu</b><br/>
  <sub>Hedef disk takılı olmasa bile dosyanın bugüne kadar yedeklendiği tüm tarih-saatleri ve korunan eski sürümleri listeler</sub>
</div>

<br/>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/09_02_restore_project.png" width="100%" alt="Profil Yedekleme Tarih ve Saatlerine Göre - Oturumda İşlenenler" /><br/>
      <b>📅 2. Sekme: Oturumda İşlenenler &amp; Parlak Yeşil Oturum Notu Bandı</b><br/>
      <sub>Sol tabloda <code>📝</code> not simgeleri, üstte yeşil ilk-satır özet bandı, Python satır farkları ve yeni dosya renkleri</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/09_01_restore_file.png" width="100%" alt="Tam Ayna Modu ve Hedef Kapsam Seçeneği" /><br/>
      <b>📸 2. Sekme: Tam Ayna Modu &amp; Tek Satır Proje Özeti</b><br/>
      <sub>Hedef klasör kapsam seçeneği (<i>Tüm hedef klasörleri dahil et</i>) ve tek satırlık hızlı Tam Ayna özeti</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/09_03_restore_version.png" width="100%" alt="Versiyon Depolama Yöneticisi" /><br/>
      <b>📊 3. Sekme: Versiyon Depolama Yöneticisi</b><br/>
      <sub>Profil/oturum bazlı sürüm boyut analizi ve toplu/tarih bazlı disk temizliği</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/09_restore-preview.png" width="100%" alt="Geri Dönüş Öncesi Etki Önizleme" /><br/>
      <b>📋 Geri Dönüş Öncesi Etki Önizleme (Restore Dry-Run)</b><br/>
      <sub><code>📁 Klasör / Proje</code> filtresi ve checkbox ile geri yüklenecek dosyaları önceden onaylayın</sub>
    </td>
  </tr>
</table>

### Yan Yana, Birleşik (Unified), Görsel ve Korumalı Editör Sürüm Karşılaştırma

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/09_04_1_restore_compare_side_by_side.png" width="100%" alt="Yan Yana Sürüm Karşılaştırma" /><br/>
      <b>⚖️ Yan Yana Sürüm Karşılaştırma (Side-by-Side Diff)</b><br/>
      <sub>Python sözdizimi renkli fark, SHA-256 içerik durumu, önceki/sonraki fark atlama ve kalıcı yazı boyutu</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/09_restore_compare_unified.png" width="100%" alt="Birleşik Fark Görünümü" /><br/>
      <b>🧾 Birleşik Fark (Unified Diff) Görünümü</b><br/>
      <sub>Eklenen ve silinen satırları tek akışta <code>+</code> / <code>-</code> işaretleriyle inceleyin</sub>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/09_04_2_restore_compare_side_by_side_image.png" width="100%" alt="Yan Yana Görsel Karşılaştırma" /><br/>
      <b>🖼️ Yan Yana Görsel (Resim) Sürüm Karşılaştırma</b><br/>
      <sub>Fotoğraf ve grafik sürümlerini boyut, çözünürlük ve yan yana ön izlemeyle kıyaslayın</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/09_04_3_restore_compare_detailed.png" width="100%" alt="Korumalı Editörde Detaylı Sürüm Farkı" /><br/>
      <b>🔒 Korumalı Editörde Tam Ekran Sürüm Farkı</b><br/>
      <sub>Yedek sürümleri salt-okunur korumada açılır; eklenen/değişen satırlar renkli ve <i>Farklı Kaydet &amp; Düzenle</i> güvenlidir</sub>
    </td>
  </tr>
</table>

* **📄 1. Sekme — Dosya Bazlı Versiyon Geçmişi:** Herhangi bir dosyanın bugüne kadar yedeklendiği tüm tarih-saatleri çevrimdışı SQLite kataloğundan listeler; tek tıkla karşılaştırma veya geri dönüş sağlar.
* **📝 Yedek Oturumu Markdown Notları:** Sol tarih tablosunda herhangi bir yedek oturumuna **sağ tıklayıp `📝 Yedek için Açıklama Hazırla`** diyerek MD editörde zengin not ekleyebilirsiniz. Notu olan oturum seçildiğinde ilk satır sağ tablo başlığının üzerinde **parlak yeşil bantta** görünür; oturum satırına veya yeşil banda **çift tıkladığınızda** açıklamanın tamamı **MD Editör ön izleme modunda** açılır.
* **📸 Canlı Hedef Disk Tamamlamalı & Kapsam Seçimli Tam Ayna:** `Tam Ayna (Tüm proje)` modu ilk yedeklemeden önce hedef diskte zaten mevcut olup değişmeyen (`SKIPPED`) dosyaları da tarih kesimine (`mtime <= oturum_bitiş_saati`) göre tamamlar; isteğe bağlı **`Tüm hedef klasörleri dahil et`** kutucuğuyla kapsamı genişletebilir ve arayüzü kilitlemeden **tek satır özet** gösterir.
* **📁 Proje / Kök Klasör Seçimli Etki Önizleme (Restore Dry-Run):** Birden fazla projeyi içeren yedeklerde **Etki Önizleme** penceresindeki `📁 Klasör / Proje:` açılır listesinden yalnızca geri almak istediğiniz projeyi (veya `HEPSİ`ni) seçerek anında dry-run analizi yapabilirsiniz.
* **🛡️ Kopyalayarak Geri Dönüş (Taşımaz / Silmez):** Seçilen sürüm `_ib_versions` altından ana hedefe veya seçtiğiniz ayrı bir klasöre kopyalanır; mevcut güncel kopya da `PRE_RESTORE` olarak otomatik korunur.
* **⚖️ Gelişmiş Sürüm Karşılaştırma Formatları:** Metin/kod, görsel ve zengin Word (`.docx`) belgelerinin yanı sıra **PDF** (iki modlu *Metin Farkı + Piksel Tabanlı Görsel Sayfa Farkı*) ve **UDF (`.udf`)** belgelerinin eski ve güncel sürümleri de doğrudan Geri Dön penceresinden karşılaştırılabilir.

---

## 👁️ Hızlı Ön İzleme, Editörler, Okuyucular ve Ses Oynatıcı

### Sağ Kenar Hızlı Ön İzleme (`Ctrl+Q`)
Tablodaki dosya seçimi değiştikçe sağ kenardaki sürgülü bölme ortak ön izleme motoruyla anında güncellenir:

<table>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_image.png" width="100%" alt="Görsel Ön İzleme" /><br/>
      <b>🖼️ Görsel Ön İzleme &amp; Çözünürlük</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_python.png" width="100%" alt="Python Ön İzleme" /><br/>
      <b>🐍 Semantik Python Kod Ön İzleme</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_md.png" width="100%" alt="Markdown Ön İzleme" /><br/>
      <b>📝 Zengin Markdown Ön İzleme</b>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_json.png" width="100%" alt="JSON Ön İzleme" /><br/>
      <b>🧾 Biçimli JSON Ön İzleme</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_word.png" width="100%" alt="Word Belge Ön İzleme" /><br/>
      <b>📄 Zengin Word (<code>.docx</code>) Ön İzleme</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_zip.png" width="100%" alt="ZIP Arşiv İçerik Ön İzleme" /><br/>
      <b>🗜️ Çıkarmadan ZIP Arşiv Ön İzleme</b>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_pdf.png" width="100%" alt="PDF Sayfa Gezintili Ön İzleme" /><br/>
      <b>📕 Sayfa Gezintili PDF Ön İzleme</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_udf.png" width="100%" alt="UDF Ön İzleme" /><br/>
      <b>⚖️ E-İmzalı UDF Belge (<code>.udf</code>) Ön İzleme</b>
    </td>
    <td align="center" width="33%">
      <img src="screenshots/02_preview_player.png" width="100%" alt="Ses Dosyası Ön İzleme Kartı" /><br/>
      <b>🎵 Medya Oynatıcı Ön İzleme</b>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="3">
      <img src="screenshots/02_preview_html.png" width="52%" alt="HTML Belge Ön İzleme" /><br/>
      <b>🌐 HTML Sayfa &amp; Doküman Ön İzleme (<code>.html</code> / <code>.htm</code>)</b><br/>
      <sub>Yerleşik zengin ön izleme; sağ üstteki <i>Tamamını Göster</i> düğmesiyle HTML Editörde açabilirsiniz</sub>
    </td>
  </tr>
</table>

### 🔭 Geniş Ön İzleme Modu (`Ctrl+Shift+Q`)

> **Ne işe yarar?** Uzun kod, belge veya raporları hızla gözden geçirirken sol klasör ağacı, yer imleri çubuğu, filtre kutusu ve alt özet rozetlerini geçici olarak gizleyip ekranın büyük bölümünü dosya listesi + geniş okuma alanına ayırır. *Örnek:* Bir proje klasöründeki 15 farklı `.py` veya `.pdf` dosyasını tek tek ayrı pencerede açmadan, ok tuşlarıyla aşağı inip `Space` ile sağdaki metni sayfa sayfa kaydırarak hızlıca kontrol edebilirsiniz.

<div align="center">
  <img src="screenshots/02_01_wide_preview.png" width="92%" alt="Geniş Ön İzleme Modu" /><br/>
  <b>🔭 Geniş Ön İzleme Modu (<code>Ctrl+Shift+Q</code>)</b><br/>
  <sub>Sade dosya listesi + geniş okuma bölmesi; normal ön izleme genişliğinden bağımsız olarak hatırlanır</sub>
</div>

1. **`Ctrl+Shift+Q`** tuşlarına basın veya üst menüden **`Görünüm → Geniş Ön İzleme`** seçeneğini açın.
2. Dosya listesinden çıkmadan **`Space` / `Shift+Space`** (veya `Shift+PgUp/PgDn`) ile sağdaki içeriği sayfa sayfa kaydırın.
3. Gerekirse sağ üstteki **`Tamamını Göster`** düğmesiyle dosyayı kendi okuyucusunda açın; normal düzene dönmek için **`Esc`** veya tekrar **`Ctrl+Shift+Q`** tuşlarına basın.

### 📘 Dahili Markdown Editör & Canlı Bölünmüş Önizleme (7 Menü • Tam MD IDE)

Ana tablodaki herhangi bir `.md` / `.markdown` dosyasına sağ tıklayıp **`MD Düzenle`** (veya ön izleme kapalıyken **`MD Göster`**) dediğinizde, ya da üstten **`Editörler → Markdown (MD) Editör`** ile boş belge açtığınızda kullanılan **Markdown Editör** penceresi:

<div align="center">
  <img src="screenshots/03_editor_md.png" width="94%" alt="Dahili Markdown Editör ve Canlı Bölünmüş Önizleme" /><br/>
  <b>📘 Dahili Markdown Editör — Canlı Bölünmüş Önizleme (Split View)</b><br/>
  <sub>7 üst menü (<i>Dosya, Düzen, Biçim, Ekle, Görünüm, Araçlar, Yardım</i>), zengin biçimlendirme araç çubuğu, sol <i>İçindekiler</i> başlık ağacı, satır numaralı ham MD sözdizimi vurgulama, sağda senkronize <i>Canlı Biçimli Önizleme</i>, HTML dışa aktarım, belge istatistikleri ve <code>F1</code> sözdizimi kopya kağıdı</sub>
</div>

<br/>

* **🔒 Güvenli Başlangıç & Akıllı Mod Geçişi:** Yerel `.md` dosyaları ön izleme modunda açılır, **`Ctrl+E`** (veya **✏️ Düzenle**) ile tam editöre geçilir; `_ib_versions` ve MTP geçici dosyaları salt-okunur korumada açılır (*Farklı Kaydet ve Düzenle* ile yerel kopyada düzenlenebilir).
* **⚡ Üretkenlik & Zengin Ekleme Araçları:** GitHub uyarı kutuları (`NOTE`/`TIP`/`IMPORTANT`/`WARNING`/`CAUTION`), görev listesi (`Ctrl+Shift+X`), üstü/altı çizili, alt/üst simge, renkli metin seçici, dil seçimli kod bloğu, tablo & bağlantı sihirbazı, `base_dir` güvenlikli görsel ekleme, otomatik artan dipnot, emoji & Shields.io rozet seçici, tarih damgası (`F5`), tablo hizalama, numaralı liste sıralama, otomatik TOC bloğu, 4 hazır belge şablonu ve **HTML Olarak Dışa Aktar**.
* **🗄️ Çift Kalıcılık (Dosya + Veritabanı):** Hem yerel `.md` dosyalarını (CRLF/LF satır sonunu koruyarak atomik kayıt + dış değişiklik algılama) hem de yedek oturum notlarını (`backup_sessions.notes_md`) aynı editör arayüzünden kaydeder.

### 🐍 Dahili Python Editör & İzole Çalıştırıcı ve Tam Ekran Okuyucular

Ana tablodaki bir `.py` dosyasına sağ tıklayıp **`Düzenle`** diyerek, çift tıklayıp salt-okunur okuyucuda açarak (veya **`Editörler → Python Editör`** menüsünden boş editör açarak) kullanılan **Python Editör & Çalıştırıcı** penceresi:

<div align="center">
  <img src="screenshots/03_editor_python.png" width="92%" alt="Dahili Python Editör ve Çalıştırıcı" /><br/>
  <b>🐍 Python Editör &amp; Çalıştırıcı</b><br/>
  <sub>6 üst menü, Salt-Okunur/Düzenleme geçişi (<code>Ctrl+E</code>), <code>F5</code> Temp Run / Save &amp; Run, <code>F9</code> seçili kod, etkileşimli <code>stdin</code>, tıklanabilir Traceback, canlı AST sözdizimi &amp; tanımsız isim kontrolü (<code>F7</code>), <code>F12</code> / <code>Ctrl+Tık</code> Çoklu Modül/Mixin Tanıma Git, Otomatik Tamamlama (<code>Ctrl+Space</code>), AST Outline (<code>Ctrl+Shift+O</code>), kalıcı dikey satır kılavuzu (<code>Alt+G</code> / <code>Ctrl+Alt+G</code>), Canlı Disk Farkı (<code>Ctrl+Shift+D</code>) ve <code>F1</code> Yardım (<code>ib_edit_yardim.html</code>)</sub>
</div>

<br/>

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/03_viewer_python.png" width="100%" alt="Salt-Okunur Python Görüntüleyici" /><br/>
      <b>🔒 Salt-Okunur Python Görüntüleyici Modu</b><br/>
      <sub>Ön izlemeden <i>Tamamını Göster</i> ile açıldığında salt-okunur başlar; <code>Ctrl+E</code> ile düzenlemeye geçilebilir</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/03_viewer_md.png" width="100%" alt="Tam Ekran Markdown Ön İzleme Modu" /><br/>
      <b>📖 Tam Ekran Markdown Ön İzleme Modu</b><br/>
      <sub>Sol <i>İçindekiler</i> başlık ağacı, belge içi arama, tablolar, uyarı kutuları, gömülü görseller ve kod blokları</sub>
    </td>
  </tr>
</table>

### 🧾 Dahili JSON / JSONL Görüntüleyici & Editör (4 Görünüm Modu • JSON IDE)

Ana tablodaki veya Gelişmiş Arama'daki `.json` / `.jsonl` / `.ndjson` dosyalarına sağ tıklayıp **`JSON Düzenle`** dediğinizde, çift tıklayıp salt-okunur açtığınızda (veya **`Editörler → JSON Editör`** menüsünden) harici kütüphane gerektirmeyen **JSON Editör** penceresi açılır:

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/03_editor_JSON.png" width="100%" alt="Dahili JSON Editör Bölünmüş Görünüm" /><br/>
      <b>◫ Bölünmüş Mod: Hiyerarşik Ağaç + Renkli Ham Kod</b><br/>
      <sub>Tıklanabilir Breadcrumb &amp; JSONPath, canlı sözdizimi/duplicate-key doğrulama, 🩹 Hızlı Onarım ve Sürüm Farkı (<code>Ctrl+Shift+V</code>)</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/03_editor_JSON_table.png" width="100%" alt="Dahili JSON Editör Tablo Görünümü" /><br/>
      <b>📊 Sıralanabilir Tablo Görünümü &amp; CSV Dışa Aktar</b><br/>
      <sub>Nesne dizilerini ve <code>.jsonl</code> satırlarını Excel benzeri tabloda filtreleyin, sıralayın ve tek tıkla <code>CSV</code> indirin</sub>
    </td>
  </tr>
</table>

* **4 Görünüm Modu:** *◫ Bölünmüş (Ağaç+Kod)*, *🌳 Tembel (Lazy) Ağaç*, *📝 Renkli Ham Kod* ve *📊 Sıralanabilir Tablo*.
* **Akıllı Doğrulama & Düzenleme:** Canlı JSON sözdizimi ve tekrarlanan anahtar (duplicate-key) kontrolü, yorum/fazla virgül temizleyen **🩹 Hızlı Onarım**, ağaç üzerinden tip-güvenli düğüm ekleme/düzenleme/silme, kapsam filtreli Bul & Değiştir (`Tümü`/`Anahtarlar`/`Değerler`), `Minify`/`Python dict`/`CSV` dışa aktarma, Canlı Disk Farkı (`Ctrl+Shift+D`), `.bak` yedeği ve **`F1`** özel yardımı (`ib_json_yardim.html`).

### 🌐 Dahili HTML Editör & Canlı Önizleme IDE (`Edge WebView2` • 5 Menü)

> **Ne işe yarar?** `.html` / `.htm` sayfalarını veya yardım belgelerini harici bir kod editörü açmadan doğrudan program içinde sözdizimi renkleriyle düzenlemenizi, sağ tarafta canlı önizlemesini görmenizi ve içindeki JavaScript kodunu varsayılan olarak güvenlik için kapalı tutup yalnızca onay verdiğinizde çalıştırmanızı sağlar. *Örnek:* `ib_edit_yardim.html` dosyasını **`Bölünmüş`** modda açıp sol tarafta bir rengi veya başlığı değiştirdiğinizde sağ panelde anında güncel halini görür, alttaki **JavaScript / Önizleme Konsolu** ile çıktıları takip edebilir ve tek tıkla **PDF** ya da tek dosyalık `.html` paketi oluşturabilirsiniz.

<div align="center">
  <img src="screenshots/03_editor_html.png" width="94%" alt="Dahili HTML Editör ve Canlı Bölünmüş Önizleme" /><br/>
  <b>🌐 Dahili HTML Editör — Canlı Bölünmüş Önizleme, JS Güvenlik Şeridi &amp; Konsol</b><br/>
  <sub>5 üst menü (<i>Dosya, Dışa Aktar, Düzen, Biçim, Görünüm</i>), çoklu sekme, <i>Kod / Bölünmüş / Önizleme</i>, <i>Renk / Palet / Güzelleştir / Küçült / Anahat / Katla / Denetle</i>, <i>Cihaz</i> ve <i>Tema</i> seçimi, JavaScript güvenlik uyarısı ve alt konsol</sub>
</div>

1. Ana listedeki bir `.html` / `.htm` dosyasına sağ tıklayıp düzenleyiciyi açın, ön izlemedeki **`Tamamını Göster`** düğmesine basın veya üst menüden **`Editörler`** altından yeni HTML5 belgesi oluşturun.
2. Üst araç çubuğundan **`Kod`**, **`Bölünmüş`** veya **`Önizleme`** modunu seçin; canlı önizlemeyi geçici durdurmak için **`Duraklat`**, tarayıcıda görmek için **`Tarayıcıda Aç`** / **`Edge Önizleme`** düğmelerini kullanın.
3. Sayfada `<script>` bloğu algılandığında sağ üstte sarı **JavaScript güvenlik şeridi** çıkar; yalnızca güvendiğiniz dosyalarda şeride tıklayarak etkinleştirin ve **`Konsol`** düğmesiyle alt günlük panelini açın.
4. **`Renk` / `Palet`** ile renk seçin, **`Güzelleştir` (`Ctrl+Shift+F`)**, **`Küçült` (`Ctrl+Shift+M`)**, **`Anahat` (`Ctrl+Shift+O`)**, **`Katla` (`Ctrl+Shift+[`)**, **`Denetle` (`F7`)** ve **`Şablon / Emmet` (`Tab`)** araçlarından yararlanın.
5. **`Dışa Aktar`** menüsünden **`PDF Olarak Kaydet...`**, **`Tek Dosya Olarak Paketle (.html)...`**, **`Markdown → HTML Dönüştür...`** veya **`HTML → Markdown Olarak Kaydet...`** işlemlerini çalıştırın.

### 📄 Dahili Word (`.docx`) Belge Okuyucu (7 Menü • Temalar • Denetçi & Sürüm Karşılaştırma)

Ana tablodaki bir `.docx` dosyasına sağ tıklayıp **`Göster (Word Okuyucu)`** dediğinizde (veya ön izlemedeki **`Tamamını Göster`** düğmesiyle) Microsoft Word gerektirmeden açılan **Word Belge Okuyucu** penceresi:

<div align="center">
  <img src="screenshots/03_editor_word.png" width="92%" alt="Dahili Word Belge Okuyucu" /><br/>
  <b>📄 Word (<code>.docx</code>) Belge Okuyucu — 7 Menü, Okuma Temaları &amp; Çok Sekmeli Gezinme</b><br/>
  <sub>7 üst menü (<i>Dosya, Düzen, Görünüm, Git, Araçlar, Dışa Aktar, Yardım</i>), A4/Akışkan düzen, Beyaz/Sepya/Gece temaları, 4 sekmeli sol panel, Lightbox, Teknik Denetçi ve pencere içi <i>Yedek Sürüm</i> karşılaştırması</sub>
</div>

<br/>

* **🎨 Okuma Konforu, Düzen & Akıllı Gezinme:** *A4 Kağıt* veya *Akışkan* sayfa düzeni, *Beyaz Kağıt / Sepya / Gece Modu* okuma temaları, **`F10` Odak Modu**, **`F11` Tam Ekran**, görsel sayfa ayırıcıları (`── Sayfa N ──`), dosya bazlı **son okuma konumu hatırlama**, geçici yer imleri (**`Ctrl+B`**, **`F2`/`Shift+F2`**), **`Ctrl+G` Hızlı Atla** (başlık, sayfa `S12`, tablo `T3`, yer imi) ve `%50–%300` konum korumalı yakınlaştırma. *(Örnek: Uzun bir raporda 18. sayfada kapatıp ertesi gün açtığınızda doğrudan kaldığınız satırdan devam edersiniz.)*
* **📑 4 Sekmeli Sol Panel & Gelişmiş Arama:** Sürüklenebilir `PanedWindow` kenar çubuğunda **Başlıklar** (`H1→H3` + filtre + Scroll-Spy), **Tablolar**, **Görseller** ve **Notlar** (yorum/dipnot/sonnot) sekmeleri; `Ctrl+F` şeridinde `Aa`, `\b`, `.*`, Türkçe duyarsız arama, **Kapsam** filtresi (*Tümü / Başlıklar / Tablolar / Dipnot & Yorumlar*) ve çoklu eşleşmelerde açılır **Sonuç Çekmecesi**.
* **🖼️ Etkileşimli Görseller, Tablolar & Bağlantılar:** Görsellere çift tıkla **Lightbox** (`%25–%400`, `90°` döndürme), sağ tık kaydet/`CF_DIB` kopyala ve **`Araçlar → Tüm Gömülü Görselleri Klasöre Çıkar...`**; tablolara sağ tıkla **Excel (TSV) / Markdown / CSV** dışa aktarma, birleşik hücre (`grid_span`) ve hücre içi görsel çizimi; tıklanabilir `http/https/mailto` köprüler ve dipnot/sonnot referansları.
* **📤 Dışa Aktarma, Revizyonlar, Denetçi & Yedek Sürümler:** **`Ctrl+Shift+C`** (`CF_HTML`) biçimli kopyalama, doğrudan **`PDF Olarak Dışa Aktar (.pdf)...`**, çevrimdışı Base64 **HTML** ve **Markdown (`.md`)** dışa aktarma, **`Ctrl+P`** yazdırma, iç içe tablo desteği ve sayfa ayırıcıları, **Track Changes** (*Temiz Görünüm ↔ Revizyonları Göster*), **Belge Özellikleri ve Teknik Denetçi** (OOXML meta, SHA-256, OLE/makro, font eşleştirme), **`🕒 X Yedek Sürüm`** rozetiyle pencere içi sürüm karşılaştırma ve Word'de düzenleyip dönünce **`FocusIn` / `F5`** yenileme uyarısı.

### 📕 Dahili PDF Belge Okuyucu (5 Sekmeli Panel, OCR, Denetçi & KVKK Fiziksel Silme)

> **Ne işe yarar?** Harici bir PDF programı açmadan belgeleri hızlıca okumanızı, metin veya resim olarak kopyalamanızı, taralı PDF'lerde Türkçe OCR ile arama yapmanızı, güvenlik/imza bilgilerini denetlemenizi ve KVKK kapsamında hassas verileri PDF akışından kalıcı olarak silmenizi (*True Redaction*) sağlar. *Örnek:* 28 sayfalık bir raporu **Çift Sayfa + Kapak** düzeninde okuyabilir, sağ üstteki **`Aa` / `\b` / `.*` / `İ/ı`** şeridinden aradığınız tüm satırları tek listede görüp doğrudan ilgili sayfaya atlayabilirsiniz.

<div align="center">
  <img src="screenshots/03_viewer_pdf.png" width="92%" alt="PDF Belge Okuyucu Salt Okunur" /><br/>
  <b>📕 PDF Belge Okuyucu (Salt-Okunur) — 7 Menü, Çift Sayfa &amp; 5 Sekmeli Sol Panel</b><br/>
  <sub><i>Sayfalar / İçindekiler / Notlar / Ekler / Künye</i> sol paneli, gelişmiş arama sonuç çekmecesi, zoom/döndürme, şifreli PDF ve <code>Harici</code> açma</sub>
</div>

1. Ana listedeki bir `.pdf` dosyasına sağ tıklayıp **`Göster (PDF Okuyucu)`** deyin (veya ön izlemeden **`Tamamını Göster`** basın).
2. Üst araç çubuğundan **Sürekli / Tek / Çift Sayfa** düzenini, **Kağıt / Sepya / Gece** okuma temasını, `%25–%400` yakınlaştırmayı veya **`Ctrl+R`** ile `90°` döndürmeyi seçin.
3. Sayfada sürükleyerek metin seçip **`Ctrl+C`** ile kopyalayın; **`Space + Sürükle`** ile El aracını kullanın veya Bölge Yakalama ile ekran parçası alın.
4. Sol paneldeki **5 sekmeden** (*Sayfalar, İçindekiler, Notlar, Ekler, Künye*) belge içinde hızla gezinin; **`Ctrl+G`** ile doğrudan sayfaya (`S12`) veya yer imine (`Y2`) atlayın.
5. **`Ctrl+I`** ile 4 sekmeli **Teknik Denetçi**yi (PAdES imza, SHA-256, izin/JS riskleri) açın; **`Araçlar`** menüsünden tablo çıkarımı (TSV/CSV/MD), sayfa bölme/birleştirme, **Türkçe OCR** veya orijinal dosyaya dokunmadan **`*_maskeli.pdf`** üreten **KVKK True Redaction** çalıştırın.

#### 🛡️ PDF Aktif Kod / JavaScript Güvenlik Taraması & Salt-Okunur Script İnceleyici

> **Ne işe yarar?** Bilmediğiniz bir kaynaktan gelen PDF dosyasının içinde gizli **JavaScript** veya otomatik çalışan riskli eylem (`/OpenAction`) bulunuyorsa, dosyayı ön izlemede otomatik açmak yerine sizi önceden uyarır ve içindeki kodu **hiç çalıştırmadan** güvenle incelemenizi sağlar. *Örnek:* E-postayla gelen şüpheli bir `fatura.pdf` dosyasına tıkladığınızda sağ ön izleme güvenlik nedeniyle durdurulur; dilerseniz **`📜 Script / Kod İncele`** ile içindeki kodu salt-okunur okuyabilir ya da dosyayı yalnızca güvenli biçimde açabilirsiniz.

1. Riskli PDF seçildiğinde sağ ön izlemede güvenlik uyarısı görünür; PDF otomatik işlenmez.
2. Dosyayı açmak istediğinizde uyarı penceresinden **`Script / Kod İncele`** ile kodu çalıştırmadan görebilir, **`Yine de Aç`** veya **`Vazgeç`** diyebilirsiniz.
3. PDF Okuyucu içinde üstteki güvenlik şeridinden aynı inceleyici penceresine her an tekrar ulaşabilirsiniz.

### ⚖️ Dahili UDF (`.udf`) Belge Okuyucu, E-İmza İnceleme & Ortak KVKK Maskeleme

> **Ne işe yarar?** Harici UDF editörü kurulu olmasa bile `.udf` dosyalarını zengin biçimleriyle okumanızı, elektronik imza sertifikalarını doğrulamanızı, hukuki künyeyi incelemenizi ve belgeyi paylaşmadan önce hassas kişisel verileri otomatik maskelemenizi sağlar. *Örnek:* Bir mahkeme kararındaki T.C. Kimlik No, IBAN, telefon, plaka ve ad-soyad bilgilerini **`Maskeli`** penceresinden tek tıkla `[TCKN-1]`, `[AD-SOYAD-1]` biçimine dönüştürüp **Maskeli PDF / HTML / TXT** olarak kaydedebilirsiniz; orijinal `.udf` dosyanız kesinlikle değişmez.

<div align="center">
  <img src="screenshots/03_viewer_udf.png" width="92%" alt="UDF Belge Okuyucu ve KVKK Maskeleme Penceresi" /><br/>
  <b>⚖️ UDF (<code>.udf</code>) Belge Okuyucu &amp; Ortak KVKK Maskeleme / Anonimleştirme</b><br/>
  <sub><i>Bölümler / Görseller / Hukuk</i> sol paneli, yeşil <code>E-İmzalı</code> rozeti ve TCKN/IBAN/tel/e-posta/plaka/ad-soyad maskeleme penceresi</sub>
</div>

1. Ana listedeki bir `.udf` dosyasına sağ tıklayıp **`Göster (UDF Okuyucu)`** deyin (veya ön izlemeden **`Tamamını Göster`** tıklayın).
2. Sağ üstteki yeşil **`E-İmzalı`** rozetine tıklayarak imza ve sertifika detaylarını görüntüleyin; sol panelde **Bölümler**, **Görseller** ve **Hukuk** sekmeleri arasında gezinin.
3. Kişisel verileri gizlemek için araç çubuğundaki **`Maskeli`** düğmesine basın; otomatik kutuları ve gerekirse `ifade:ETİKET` özel kelimelerini girip **`Maskeli Önizlemeyi Uygula`** deyin.
4. Sonucu **`Maskeli Kopyala`**, **`Maskeli HTML`**, **`Maskeli TXT`** veya doğrudan aranabilir **`Maskeli PDF`** olarak dışa aktarın. *(Aynı ortak KVKK penceresi PDF Okuyucu içinde de fiziksel True Redaction modunda çalışır.)*
5. **A4 Zengin Ön İzleme, İki Yana Yaslı (`justify`) Metin ve Sol Kenar Boşluğu:** Ana ekran ve Gelişmiş Aramada `.udf` dosyaları A4 kağıt görünümünde zengin olarak ön izlenir; iki yana yaslı paragraflar yaslama boşluklarını etkilemeden şeffaf biçimde aranır/kopyalanır. Bir `.udf` belgesinin sol kenar boşluğu **Ayarlar → Ön Değerler** sekmesindeki eşikten (varsayılan `2.5 cm`) küçükse, orijinal dosyaya dokunmadan okuyucu/PDF görünümünde düzeltmek için onay sorulur.

### 🖼️ Dahili Görsel İnceleyici, Biçim Dönüştürme, PDF Albüm & Türkçe OCR

> **Ne işe yarar?** Fotoğraf ve tarama görsellerini klasör içinde hızla gezerek incelemenizi, döndürüp aynalamanızı ve ek program kurmadan başka görsel biçimlerine, PDF albüme veya düzenlenebilir metne (Türkçe OCR) çevirmenizi sağlar. *Örnek:* Yan çekilmiş bir kimlik/evrak fotoğrafını **`↻ 90°`** ile düzeltip **`Dönüştür`** menüsünden tek tıkla PDF'e veya Türkçe OCR ile `.txt` dosyasına dönüştürebilirsiniz.

<div align="center">
  <img src="screenshots/03_viewer_image.png" width="90%" alt="Dahili Görsel İnceleyici" /><br/>
  <b>🖼️ Dahili Görsel İnceleyici</b><br/>
  <sub>Klasör içi <i>Önceki / Sonraki</i> gezinme, <i>Sığdır / %100</i>, <code>90°</code> döndürme, <i>Ayna / Dikey</i> çevirme, <i>Sıfırla</i> ve <i>Dönüştür</i> menüsü</sub>
</div>

1. Ana listedeki bir görüntü dosyasına sağ tıklayıp **`Göster (Görsel İnceleyici)`** seçeneğine basın.
2. Üst çubuktaki **`Önceki` / `Sonraki`** düğmeleriyle klasördeki diğer görseller arasında dolaşın (`1 / N`).
3. **`Sığdır`**, **`%100`**, **`-` / `+`** ile yakınlaştırın; **`↺ 90°` / `↻ 90°`**, **`⇄ Ayna`**, **`⇅ Dikey`** ve **`Sıfırla`** ile görünümü ayarlayın.
4. **`Dönüştür`** düğmesinden farklı görsel biçimine kaydetme, PDF oluşturma veya Türkçe OCR `.txt` çıkarma işlemini seçin.

#### 📑 Çok Sayfalı TIFF (`.tif` / `.tiff`) Evrak İnceleme, PDF ve Çok Sayfalı Türkçe OCR

> **Ne işe yarar?** Tarayıcıdan tek dosya olarak kaydedilmiş çok sayfalı `.tif` / `.tiff` evraklarda her sayfayı ayrı ayrı ön izlemenizi, Görsel İnceleyici'deki 2 satırlı araç çubuğuyla sayfalar arasında gezmenizi ve tüm sayfaları tek seferde çok sayfalı PDF'e veya Türkçe OCR metnine çevirmenizi sağlar. *Örnek:* 4 sayfalı bir `evrak_tarama.tif` dosyasını sağ ön izlemede veya Görsel İnceleyici'de `Sayfa 1 / 4` şeridiyle gezip tek tıkla 4 sayfalık bir PDF dosyasına dönüştürebilirsiniz.

1. Çok sayfalı bir `.tif` / `.tiff` dosyasını ana tabloda seçip sağ ön izlemede sayfa oklarıyla gezin.
2. Tam ekran incelemek için sağ tık **`Göster (Görsel İnceleyici)`** açın ve üst araç çubuğundaki sayfa şeridini kullanın.
3. **`Dönüştür`** menüsünden tüm sayfaları ayrı PDF sayfası olarak dışa aktarabilir veya çok sayfalı Türkçe OCR `.txt` çıktısı alabilirsiniz.

### 🎵 Dahili Ses Oynatıcı, Kuyruk Yönetimi & Arka Plan Oynatma

> **Ne işe yarar?** Klasörünüzdeki müzik veya ses kayıtlarını dosya gezgininden ayrılmadan dinlemenizi, oynatma kuyruğu oluşturmanızı ve pencereyi arka plana küçülterek yedekleme/dosya inceleme işlerinize kesintisiz devam etmenizi sağlar. *Örnek:* Bir röportaj kaydını dinlerken hızı değiştirip önemli bir bölümü **`A` / `B`** aralığında döngüye alabilir, ardından **`↓ Arka Plana Al`** diyerek durum çubuğundaki küçük göstergeden takip edebilirsiniz.

<div align="center">
  <img src="screenshots/12_01_player.png" width="52%" alt="Dahili Ses Oynatıcı" /><br/>
  <b>🎵 Dahili Ses Oynatıcı</b><br/>
  <sub>Kapak kartı, hız, <i>A-B</i> döngü, uyku zamanlayıcısı, ses/denge, <i>X ile durdur</i>, <i>Tekrar/Karıştır</i> ve sürükle-bırak <i>Sıradaki Kuyruk</i></sub>
</div>

1. Bir ses dosyasına sağ tıklayıp **`Oynat (Ses Oynatıcı)`** seçin veya sağ kenar ön izleme kartındaki **`Arka Planda Çal`** / **`Oynatıcıda Aç`** düğmelerine basın.
2. Birden fazla parçayı sıraya almak için sağ tıkla **`Şarkı Kuyruğuna Ekle`** veya **`Bütün Ses Dosyalarını Kuyruğa Al`** seçin; kuyruk listesinde parçaları sürükle-bırakla yeniden sıralayın.
3. Hız (`1x`), **`A / B / X`** döngü, **`Uyku`** zamanlayıcısı, denge veya **`Tekrar / Karıştır`** ayarlarını kullanın; pencereyi gizleyip dinlemeye devam etmek için **`↓ Arka Plana Al`** (`Esc`) düğmesine tıklayın.

### 🔄 Arayüzden Tek Tıkla Dosya Format Dönüştürme ve PDF Birleştirme

> **Ne işe yarar?** Komut satırı kullanmadan, doğrudan dosya tablosundan sağ tıklayarak belgeleri ve görselleri en sık ihtiyaç duyulan formatlara çevirmenizi ve birden fazla dosyayı tek PDF'te birleştirmenizi sağlar. *Örnek:* Bir klasörde seçtiğiniz 5 tarama fotoğrafını sağ tıklayıp **`Görsellerden PDF Oluştur (5)...`** dediğinizde saniyeler içinde tek bir A4 PDF albüm oluşur.

| Seçili Dosya Türü | Sağ Tık Dönüştürme Seçeneği |
|---|---|
| Word (`.docx`) | **`PDF Olarak Kaydet`** • **`UDF (.udf) Olarak Dönüştür...`** |
| UDF (`.udf`) | **`PDF olarak Kaydet`** |
| Markdown (`.md`) / HTML (`.html`, `.htm`) | **`PDF Olarak Kaydet`** |
| Tek Görsel | **`Farklı Biçime Dönüştür...`** • **`Metne Çevir (OCR .txt)...`** |
| Birden Fazla Görsel | **`Görsellerden PDF Oluştur (N)...`** |
| Birden Fazla PDF | **`PDF'leri Birleştir (N)...`** |

1. Ana dosya listesinde dönüştürmek istediğiniz tek veya birden fazla dosyayı seçin.
2. Seçimin üzerine **sağ tıklayıp** ilgili dönüştürme/birleştirme komutunu seçin ve hedef konumu onaylayın.

---

## 📂 Klasör Özellikleri & SHA-256 Çift Dosya Analizi

Sağ dosya tablosundan veya sol klasör ağacından sağ tık **`Özellikler`** ile seçili klasörler özyinelemeli taranır; kategori/uzantı grafikleri, boyut dağılımı, **SHA-256 tabanlı Çift Dosya (Duplicate) Tespiti** ve CSV/HTML/TXT dışa aktarım sunulur.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/06_dir_props1.png" width="100%" alt="Klasör Özellikleri Genel" /><br/>
      <b>Genel Özet &amp; İstatistik Kartları</b>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/06_dir_props2.png" width="100%" alt="Uzantı Dağılımı" /><br/>
      <b>Uzantı &amp; Kategori Kırılımı</b>
    </td>
  </tr>
</table>

<details>
<summary>📸 Diğer Klasör Özellikleri ve SHA-256 Çift Dosya Ekran Görüntülerini Göster (3 Görsel)</summary>
<br/>
<table>
  <tr>
    <td align="center" width="33%"><img src="screenshots/06_dir_props3.png" width="100%" alt="İnteraktif Treemap Görünümü" /><br/><b>İnteraktif Treemap (Orantılı Kutu Haritası)</b></td>
    <td align="center" width="33%"><img src="screenshots/06_dir_props4.png" width="100%" alt="Dağılım Grafikleri" /><br/><b>Görsel Dağılım Grafikleri</b></td>
    <td align="center" width="33%"><img src="screenshots/06_dir_props5.png" width="100%" alt="Çift Dosya Tespiti" /><br/><b>SHA-256 Çift Dosya Tespiti</b></td>
  </tr>
</table>
</details>

<br/>

> **TreeMap Detayı ne işe yarar?** `Grafikler → İnteraktif Treemap` sekmesindeki herhangi bir renkli kutuya tıkladığınızda o klasörün içindeki en büyük dosyaları, uzantıları ve yedeklemeye dahil/hariç durumlarını tek pencerede filtrelemenizi sağlar. *Örnek:* `ib_core` kutusuna tıklayıp `.py` uzantısını seçebilir, sağ tıkla **`Hariç Tutma Maskesi Kopyala (*.py)`** diyerek profil kuralınıza doğrudan yapıştırabilirsiniz.

<div align="center">
  <img src="screenshots/06_dir_props3_2.png" width="84%" alt="TreeMap Detayı Penceresi" /><br/>
  <b>🗺️ TreeMap Detayı Penceresi</b><br/>
  <sub><i>Tüm Dosyalar / Alt Klasörlere Göre / Uzantılara Göre</i> sekmeleri, arama/uzantı filtresi, sağ tık maske kopyalama ve CSV dışa aktarma</sub>
</div>

1. Bir klasöre sağ tıklayıp **`Özellikler`** penceresini açın ve **`Grafikler → İnteraktif Treemap`** sekmesine geçin.
2. İncelemek istediğiniz renkli klasör kutusuna tıklayarak **`TreeMap Detayı`** penceresini açın.
3. Üstteki sekmeler ve **`Uzantı`** filtresiyle dosyaları süzün; sağ tık menüsüyle dosyayı açın, konumuna gidin, hariç tutma maskesini kopyalayın veya **`CSV Dışa Aktar`** yapın.

---

## 📈 6 Sekmeli Raporlama Merkezi

Üst menüden **`Genel → Rapor`** ile açılan raporlama merkezi, tüm yedekleme oturumlarını ve dosya günlüklerini 6 özel sekmede analiz eder ve **HTML / CSV** olarak dışa aktarır:

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/08_01_reports_general.png" width="100%" alt="Genel Rapor" /><br/>
      <b>1. Genel Özet &amp; Zaman Çizelgesi</b>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/08_04_reports_sessions.png" width="100%" alt="Oturum Geçmişi" /><br/>
      <b>4. Oturum Geçmişi &amp; Seçili Oturum Dosya Logları</b>
    </td>
  </tr>
</table>

<details>
<summary>📸 Diğer Rapor Sekmelerini Göster (Kategori, Cihaz, Veri Akış Matrisi, Dosya İstatistikleri)</summary>
<br/>
<table>
  <tr>
    <td align="center" width="50%"><img src="screenshots/08_02_reports_category.png" width="100%" alt="Kategori Analizi" /><br/><b>2. Kategori &amp; Uzantı Dağılımı</b></td>
    <td align="center" width="50%"><img src="screenshots/08_03_reports_device.png" width="100%" alt="Cihaz Dağılımı" /><br/><b>3. Cihaz &amp; Performans Analizi</b></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="screenshots/08_05_reports_data_flow.png" width="100%" alt="Veri Akış Matrisi" /><br/><b>5. Kaynak → Hedef Veri Akış Matrisi</b></td>
    <td align="center" width="50%"><img src="screenshots/08_06_reports_file_stats.png" width="100%" alt="Dosya İstatistikleri" /><br/><b>6. En Büyük Dosyalar &amp; İstatistikler</b></td>
  </tr>
</table>
</details>

---

## ⚙️ Ayarlar, Kullanım Modları ve Menü Özelleştirme

> **Ne işe yarar?** Programın üst ve sağ tık menülerini okunaklı renk/fontlarla özelleştirmenizi, yalnızca ihtiyacınız olan menü öğelerini açık bırakarak sade **Kullanım Modları** oluşturmanızı ve çift tıklama davranışını belirlemenizi sağlar. *Örnek:* Sadece yedekleme ve raporlama yapan bir kullanıcı için *"Sadece Yedekleme"* modu oluşturup diğer editör/araç öğelerini gizleyebilirsiniz; dilediğiniz an **`Ctrl+Alt+Shift+R`** ile tüm menüleri geri açabilirsiniz.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="screenshots/11_01_01_ayarlar.png" width="100%" alt="Ayarlar Arayüz Sekmesi" /><br/>
      <b>🎨 Ayarlar → Arayüz Sekmesi</b><br/>
      <sub>Kullanım Modu, menü font boyutu, 8 hazır renk paleti, canlı menü önizlemesi ve kontrast oranı</sub>
    </td>
    <td align="center" width="50%">
      <img src="screenshots/11_01_02_ayarlar.png" width="100%" alt="Kullanım İşlemleri Menü Özelleştirme" /><br/>
      <b>🧩 Kullanım İşlemleri (374 Üst Menü / 598 Toplam Öğe)</b><br/>
      <sub>Ekran bazlı menü ağacı, sağ tık özelleştirme, hazır paket şablonları ve imzalı JSON içe/dışa aktarma</sub>
    </td>
  </tr>
</table>

<div align="center">
  <img src="screenshots/11_01_04_ayarlar.png" width="76%" alt="Ayarlar Kullanım Sekmesi" /><br/>
  <b>🖱️ Ayarlar → Kullanım Sekmesi: Dosya Açma Davranışı (4 Sekmeli Güncel Görünüm)</b><br/>
  <sub><i>Çift tıklama kendi göstericisini açsın</i> tercihiyle yerleşik okuyucu ↔ Windows varsayılan uygulaması arasında seçim yapın</sub>
</div>

1. Üst menüden **`Ayarlar`** penceresini açın; **`Arayüz`** sekmesinden menü yazı boyutunu, tema veya özel menü renklerini seçip **Canlı Menü Önizlemesi** ve kontrast oranını kontrol edin.
2. Özel bir mod hazırlamak için **`Kullanım İşlemleri`** düğmesine basın; 374 üst menü (sağ tık dahil toplam 598) öğelik ağaçta açık/kapalı menüleri ve isterseniz **`Sağ tıklama menülerini de özelleştir`** kutusunu ayarlayıp mod adıyla **`Kaydet`** deyin *(imzalı JSON olarak dışa/içe aktarılabilir)*.
3. **`Dosya Türleri`** sekmesinden (aşağıda anlatıldığı gibi) uzantı bazlı tablo satır renklerini özelleştirin; **`Kullanım`** sekmesinden **`Çift tıklama kendi göstericisini açsın`** kutusunu açarak `.md`, `.py`, `.json/.jsonl`, `.docx`, `.pdf`, `.udf`, görsel ve ses dosyalarının çift tıkla nerede açılacağını belirleyin.
4. Çok fazla menüyü yanlışlıkla kapattıysanız **`Ctrl+Alt+Shift+R`** tuşlarıyla (veya `--reset-menu-mode` komutuyla) anında **Gelişmiş Kullanım** moduna dönebilirsiniz.

### 🎨 Ayarlar → Dosya Türleri Sekmesi (Uzantıya Göre Tablo Satır Renkleri)

> **Ne işe yarar?** Ana dosya tablosundaki `.py`, `.md`, `.json`, `.docx`, `.pdf`, görsel, `.mp3` ve `.udf` gibi dosya türlerini tek bakışta ayırt edebilmeniz için her uzantı grubuna özel yazı rengi, isteğe bağlı arka plan rengi ve kalın/italik stil atamanızı sağlar. *Örnek:* Kendi çalışma akışınızda `.mp3` dosyalarını koyu kırmızı arka planda beyaz yazıyla vurgulayıp `.udf` dosyalarına gri arka plan verebilir, sağdaki **Kontrast** göstergesinin (`11.94:1 (Okunabilir)`) onayladığı ayarları JSON olarak başka bir bilgisayara taşıyabilirsiniz.

<div align="center">
  <img src="screenshots/11_01_03_ayarlar.png" width="76%" alt="Ayarlar Dosya Türleri Sekmesi" /><br/>
  <b>🎨 Ayarlar → Dosya Türleri Sekmesi: Tablo Satır Renkleri &amp; WCAG Kontrast Kontrolü</b><br/>
  <sub><i>Ekle / Değiştir / Sil / Aktif-Pasif / Varsayılanlara Sıfırla</i>, JSON <i>Dışa/İçe Aktar</i> ve canlı <i>Seçili Kural Önizlemesi</i></sub>
</div>

1. **`Ayarlar`** penceresinden 2. sekme olan **`Dosya Türleri`** sekmesine geçin.
2. Yeni bir uzantı grubu tanımlamak için **`Ekle`** (mevcut bir kuralı düzenlemek için satırı seçip **`Değiştir`** veya çift tıklama) düğmesine basın; uzantıları `.jpg; .jpeg; .png` gibi `;` ile ayırıp yazı/arka plan rengini ve *Kalın/İtalik* stilini seçin.
3. Sağ alttaki **`Seçili Kural Önizlemesi`** ve **`Kontrast`** oranını kontrol edin; isterseniz **`Aktif / Pasif`** ile bir kuralı geçici kapatın veya **`Varsayılanlara Sıfırla`** ile ilk ayarlara dönün.
4. Kurallarınızı paylaşmak/yedeklemek için **`Dışa Aktar`** ve **`İçe Aktar`** (JSON) düğmelerini kullanın; değişiklikleri uygulamak için **`Uygula`** veya **`Tamam`**'a basın. 

### 📦 Yerleşik Kullanım Paketleri (`ib_presets/`), Sade Kullanım ve "Diğer Kullanımlar"

> **Ne işe yarar?** Program ilk kez kurulduğunda henüz veritabanı oluşmadan önce **Sade Kullanım** ve istediğiniz kadar özel meslek paketini (*Hukuk Kullanıcısı*, *Yazılım Kullanıcısı* vb.) kurulum paketiyle birlikte dağıtmanızı sağlar. *Örnek:* Kullanıcı programı ilk açtığında **Gelişmiş Kullanım**, **Sade Kullanım** ve **Diğer Kullanımlar** açılır listesinden kendine uygun düzeni tek tıkla seçer; yeni bir paket eklemek için tek satır kod değiştirmenize gerek kalmaz.

1. **`Ayarlar → Arayüz → Kullanım İşlemleri`** penceresinde istediğiniz menüleri kapatıp **Açıklama** yazın ve **`Dışa Aktar (JSON)`** ile kaydedin.
2. Sade Kullanım için dosyayı **`ib_presets/ib_preset_sade.json`** adıyla; diğer meslek paketleri için **`ib_preset_hukuk.json`**, **`ib_preset_yazilim.json`** gibi adlarla proje kökündeki **`ib_presets/`** klasörüne bırakın *(kurulumda hem EXE yanı hem `_internal` desteklenir; Inno Setup dosyası klasörü otomatik paketler)*.
3. Mevcut bir hazır paketi güncellemek için **`Kullanım İşlemleri`** kayıtlı modlar kutusundan **`📦`** simgeli paketi şablon olarak açıp yeniden dışa aktarın. Tüm ayrıntılar ve örnekler için **[menu_tasarim_kılavuz.HTML](menu_tasarim_kılavuz.HTML)** rehberine bakın.

### 📐 Ayarlar → Ön Değerler Sekmesi (UDF Minimum Sol Kenar Boşluğu)

> **Ne işe yarar?** Sol kenar boşluğu çok dar hazırlanmış `.udf` belgelerini rahat okumak ve daha düzgün PDF çıktısı almak için minimum sol kenar boşluğu eşiğini (varsayılan `2.5 cm`, geçerli aralık `0–6 cm`) belirlemenizi sağlar. *Örnek:* `1.0 cm` sol boşluklu bir dilekçe açıldığında program onay sorar; onaylarsanız **orijinal `.udf` dosyasına hiç dokunmadan** yalnızca okuyucu görünümünde ve o pencereden alınan PDF çıktısında `2.5 cm` olarak gösterir.

<div align="center">
  <img src="screenshots/11_01_05_ayarlar.png" width="76%" alt="Ayarlar Ön Değerler Sekmesi" /><br/>
  <b>📐 Ayarlar → Ön Değerler Sekmesi: UDF Minimum Sol Kenar Boşluğu (cm)</b><br/>
  <sub><i>− / +</i> düğmeleriyle eşik belirleyin; <code>0</code> girerek kontrolü kapatabilir veya <i>Varsayılan (2.5 cm)</i> ile sıfırlayabilirsiniz</sub>
</div>

1. **`Ayarlar`** penceresinden 4. sekme olan **`Ön Değerler`** sekmesine geçin.
2. **`−` / `+`** düğmeleriyle veya kutuya değer yazarak minimum sol kenar boşluğunu (`0–6 cm`) ayarlayın *(kontrolü kapatmak için `0` girin; `Varsayılan (2.5 cm)` düğmesi sıfırlar)*.
3. **`Tamam`**'a basarak kaydedin.

---

## ⌨️ Klavye Kısayolları ve Hızlı Yardım

Uygulama içindeyken **`Yardım → Detay Yardım`** ile **`ib_detay_yardim.html`** kılavuzunu, Python Editör içindeyken **`F1`** ile **`ib_edit_yardim.html`** editör kılavuzunu, JSON Editör içindeyken **`F1`** ile **`ib_json_yardim.html`** rehberini, Markdown Editör içindeyken **`F1`** ile **Markdown Sözdizimi Kopya Kağıdı**nı açabilirsiniz.

| Kısayol / Etkileşim | Kapsam | İşlev |
|---|---|---|
| `F1` | Ana Pencere / Python / MD / JSON / Word Okuyucu | Kısayollar rehberi / `ib_edit_yardim.html` / MD Kopya Kağıdı / `ib_json_yardim.html` / Word kısayolları |
| `F5` | Ana Pencere / Python / MD / Word Okuyucu | Klasörü yeniler / Betiği çalıştırır (`Temp Run`) / Tarih-saat ekler / Word belgesini diskten yeniler |
| `Shift + F5` / `F9` | Python Editör | Çalışan betiği durdurur / Seçili kod bloğunu veya aktif satırı çalıştırır |
| `F7` | Python, JSON & HTML Editör | Etkileşimli AST sözdizimi denetimi / JSON sözdizimi ve tekrarlanan anahtar doğrulaması / HTML-CSS denetimi |
| `Ctrl + Shift + F` / `Ctrl + Shift + M` | HTML Editör | Kodu güzelleştir (*Pretty Print*) / Kodu küçült (*Minify*) |
| `Ctrl + Shift + [` / `Tab` | HTML Editör | Geçerli HTML bloğunu katla-aç / Emmet kısaltmasını genişlet |
| `F11` | HTML Editör & Word/PDF Okuyucu | Pencereyi tam ekran moduna alır / çıkarır |
| `F12` / `Ctrl + Sol Tık` | Python Editör | İmleç/fare altındaki sembolün (proje içi Mixin/MRO dahil) tanımına gider |
| `Ctrl + Q` / `Ctrl + Shift + Q` | Ana Pencere | Sağ Hızlı Ön İzleme bölmesini / tüm yan panelleri gizleyen **Geniş Ön İzleme** modunu açar-kapatır |
| `Space / Shift + Space` • `Shift + PgUp/PgDn` | Geniş Ön İzleme / Sağ Tablo | Odağı dosya listesinden çıkarmadan açık ön izleme içeriğini sayfa sayfa kaydırır |
| `Ctrl + Alt + Shift + R` | Ana Pencere | Acil kurtarma: aktif kullanım modunu **Gelişmiş Kullanım**'a sıfırlar |
| `Ctrl + R` / `Ctrl + Shift + R` | PDF Okuyucu | Orijinali bozmadan tüm belge görünümünü `90°` sağa / sola döndürür |
| `Ctrl + I` / `Space + Sürükle` | PDF Okuyucu | 4 sekmeli **Teknik Denetçi** penceresini açar / geçici El aracıyla sayfayı kaydırır |
| `Space` / `S` | Ses Oynatıcı | Oynat / Duraklat veya oynatmayı ve kuyruğu tamamen durdurur |
| `← / →` • `Ctrl + ← / →` | Ses Oynatıcı | `5` saniye (`Ctrl` ile `30` saniye) geri veya ileri sarar |
| `↑ / ↓` • `M` | Ses Oynatıcı | Ses seviyesini `±%5` ayarlar veya sessize alır/açar |
| `P / N` • `R` • `H` | Ses Oynatıcı | Önceki/Sonraki parça, Tekrar modu (*Kapalı/Tek/Liste*) ve Karıştır (*Shuffle*) |
| `[ / ]` • `T` • `I` • `Esc` | Ses Oynatıcı | Hız azalt/artır, Her Zaman Üstte (*Pin*), Bilgi Kartı ve Arka Plana Al |
| `Ctrl + F` / `Ctrl + Shift + F` | Ana Pencere | Hızlı klasör içi filtre kutusuna odaklanır / **Gelişmiş Arama** penceresini açar |
| `Ctrl + T` / `Ctrl + W` | Ana Pencere / Editörler & Okuyucu | Yeni gezinti sekmesi açar / aktif sekmeyi veya editör/okuyucu penceresini kapatır |
| `Ctrl + V` / `Ctrl + A` | Ağaç / Sağ Tablo | Panodaki klasör yoluna atlar / Listedeki tüm gerçek öğeleri seçer |
| `Backspace` / `Alt + ↑` | Sağ Tablo | Bir üst klasöre çıkar ve çıkılan klasörü odakta tutar |
| `Alt + ←` / `Alt + →` | Sağ Tablo / Python Editör | Gezinme geçmişinde veya Tanıma Git konum yığınında geri / ileri gider |
| `Ctrl + E` / `Ctrl + S` | Python, MD & JSON Editör | Salt-Okunur ↔ Düzenleme modu geçişi / Kaydet (`Ctrl+Shift+S` Farklı Kaydet) |
| `Ctrl + F` / `Ctrl + H` / `Ctrl + G` | Python, MD & JSON Editör / Word | Bul (`F3`/`Shift+F3`) / Bul & Değiştir (Regex dahil) / Satıra Git |
| `Ctrl + Shift + P` | Markdown Editör | Canlı Bölünmüş Önizleme (Split View) açar / kapatır |
| `Ctrl + B` / `Ctrl + I` / `Ctrl + U` | Markdown Editör | Kalın / İtalik / Altı Çizili (`Ctrl+Shift+U` Üstü Çizili, `Ctrl+Shift+X` Görev Listesi) |
| `Ctrl + D` / `Alt + ↑↓` / `Ctrl + Shift + K` | Python & Markdown Editör | Satırı çoğaltır / satırı yukarı-aşağı taşır / aktif satırı siler |
| `Ctrl + Space` / `Ctrl + Shift + O` | Python, MD & Word Okuyucu | Otomatik Tamamlama (Python) / AST Outline (Python) veya İçindekiler Paneli (MD / Word) |
| `Ctrl + Shift + C` | Python, Markdown & Word Okuyucu | Seçimi veya belgeyi Word / yazdırma uyumlu biçimli HTML olarak panoya kopyalar |
| `Ctrl + G` / `Ctrl + P` | Word Okuyucu | Hızlı Atla paletini açar (başlık, sayfa `S12`, tablo `T3`, yer imi) / Belgeyi yazdırır |
| `Ctrl + B` / `F2` / `Shift + F2` | Word Okuyucu | Geçerli satıra geçici yer imi ekler-kaldırır / Sonraki ve önceki yer imine atlar |
| `F10` / `F11` | Word Okuyucu | Odak okuma modunu açar-kapatır / Pencereyi tam ekran yapar |
| `Alt + G` / `Ctrl + Alt + G` | Python Editör | Dikey Satır Kılavuzu (`80/100/120`) / Özel manuel kılavuz sütunu (kalıcı) |
| `Ctrl + Shift + D` / `Ctrl + Shift + V` | Python & JSON Editör | Canlı Disk Farkı vurgusu / Geçmiş Yedek Sürümleriyle Karşılaştır |
| `Ctrl + +` / `-` / `0` / `Ctrl + Tekerlek` | Editörler & Word Okuyucu | Yazı boyutunu değiştirir / Word Okuyucuda `%50–%300` yakınlaştırma ölçeğini ayarlar |
| `Ctrl + J` / `Ctrl + L` / `Alt + Z` | Python & MD Editör | Çıktı Konsolu aç-kapat / Konsolu temizle / Word Wrap aç-kapat |
| `Esc` | Tüm Pencereler & Editörler | Filtre/arama şeridini temizler; editörlerde salt-okunurda veya değişiklik yoksa kapatır, değişiklik varsa açık kalır |

---

## 🧩 Mimari ve Proje Yapısı

Uygulama, sürdürülebilirlik ve okunabilirlik için **mantıksal paketlere ayrılmış 375 modüler Python dosyası** (2 kök giriş dosyası + 104 test modülü/yardımcısı dahil; `__init__.py` hariç) ile 4 etkileşimli HTML yardım ve tasarım rehberinden oluşan bir **Paket + Mixin + Servis** mimarisi kullanır:


<summary>📁 Modüler Paket ve Dosya Yapısını Görüntüle (375 Modül)</summary>

```text
Intelligent Backup/
├── intelligent_backup_main.py        # Ana giriş noktası, MobileFileExplorer sınıfı, bağlam menüleri, analiz ve kopyalama
├── intelligent_backup_main.spec      # Masaüstü GUI (intelligent_backup_main.exe) PyInstaller paketleme tanımı
├── intelligent_backup_setup.iss      # Inno Setup kurulum paketi betiği (ib_presets\* otomatik dahil)
├── ib_build_installer.bat            # Sanal ortam + PyInstaller + kaynak kopyalama + Inno Setup derleme betiği
├── ib_cli_main.py                    # GUI'siz dosya dönüştürme CLI giriş noktası (ibc.bat / ibc.exe için)
├── ibc.bat                           # Saf CMD kısa komut sarmalayıcısı (ibc kaynak hedef)
├── ibc.spec                          # GUI'siz konsol (console=True) PyInstaller paketleme tanımı
├── ibackup.ico                       # Uygulama ve kurulum paketi simgesi
├── ibackup.spec                      # Masaüstü GUI (console=False) PyInstaller paketleme tanımı
├── ib_backup_data.db                 # SQLite3 (Şema v10) kalıcı ayar, profil, USB havuzu, arama, oturum/not ve versiyon veritabanı
├── LICENSE                           # GNU Affero General Public License v3.0 (AGPL-3.0) lisans metni
├── requirements.txt                  # Sabitlenmiş bağımlılık sürümleri (customtkinter, Pillow, pywin32, PyMuPDF)
├── pyproject.toml                    # ruff ve mypy statik analiz yapılandırması
├── ib_detay_yardim.html              # Tarayıcıda açılan etkileşimli, ekran görüntülü ve aramalı Detay Yardım portalı
├── ib_edit_yardim.html               # Python Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_json_yardim.html               # JSON / JSONL Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_method_info.md                 # Proje mimari, şema ve metot dokümantasyonu
├── ib_presets/                  # Kurulumla dağıtılan imzalı menü kullanım paketleri klasörü
│   └── ib_presets_bilgi.txt          # Hazır kullanım paketleri yerleşim ve adlandırma notu
├── ib_core/                          # Çekirdek yedekleme, CLI dönüştürme, arama, PDF/UDF/Word/medya/menü motorları (79 modül)
│   ├── ib_backup_engine.py           # Include/Exclude maske filtreleme, rule_name damgalama ve analiz motoru
│   ├── ib_backup_filters.py          # Boyut, tarih aralığı ve gizli/sistem klasörü filtreleme yardımcıları
│   ├── ib_backup_scanner.py          # Özyinelemeli hızlı tarama (os.scandir), MTP/yerel gezinti ve görev üretimi
│   ├── ib_batch_engine.py            # Kural/profil bazlı hazırlık denetimi, USB çözümü ve toplu analiz kuyruğu
│   ├── ib_batch_prefs.py             # Toplu analiz sıra, seçim ve sütun genişliği tercih yöneticisi
│   ├── ib_cli_runner.py              # CLI başlatıcı (--version, --run-profile, --dry-run, --db, convert erken yönlendirme)
│   ├── ib_converter_batch.py         # Wildcard/klasör tarama, --recursive, çoktan-teke, çakışma ve --workers yürütücüsü
│   ├── ib_converter_cli.py           # 'convert' alt komutu argüman ayrıştırıcı, ilerleme, --json-report ve --list-formats
│   ├── ib_converter_handlers_data.py # JSON/JSONL ve Görsel ailesi için UI'sız saf Python dönüştürücü sarmalayıcıları
│   ├── ib_converter_handlers_doc.py  # DOCX, UDF, PDF, MD, HTML ve KVKK/bölme için UI'sız dönüştürücü sarmalayıcıları
│   ├── ib_converter_models.py        # CLI dönüşüm veri modelleri ve çıkış kodu sabitleri (0/1/2)
│   ├── ib_converter_registry.py      # Merkezi uzantı kayıt defteri, BFS zincirli rota çözücü ve format kataloğu
│   ├── ib_copy_engine.py             # Yerel shutil.copy2 ve MTP CopyHere kopyalama motoru
│   ├── ib_doc_pdf_export.py          # MS Word gerektirmeden DOCX/HTML/Markdown -> aranabilir Türkçe A4 PDF motoru
│   ├── ib_docx_diff.py               # Word (.docx) metin/blok özet ve fark hesaplayıcı
│   ├── ib_docx_export.py             # Word (.docx) için kendi kendine yeten Base64 HTML ve Markdown dönüştürücüsü
│   ├── ib_docx_html_diff.py          # Word (.docx) için yazdırılabilir çevrimdışı HTML karşılaştırma raporu üreticisi
│   ├── ib_docx_inspector.py          # Word (.docx) OOXML meta veri, SHA-256, OLE/makro ve font eşleştirme denetçisi
│   ├── ib_docx_parser.py             # Harici kütüphanesiz Word (.docx) XML ve gömülü medya ayrıştırıcı
│   ├── ib_docx_rich_diff.py          # Zengin biçim ve gömülü medya fark motoru
│   ├── ib_docx_rich_models.py        # Zengin Word (.docx) belge, paragraf, tablo, revizyon ve yorum veri modelleri
│   ├── ib_docx_rich_parser.py        # Paragraf, tablo, kenarlık, liste, dipnot/sonnot ve Track Changes ayrıştırıcısı
│   ├── ib_docx_rich_styles.py        # Word tema renkleri, stil hiyerarşisi ve paragraf biçim çözümleyicisi
│   ├── ib_docx_table_styles.py       # Word (.docx) tablo kenarlık ve hücre stili çözümleyicisi
│   ├── ib_docx_to_udf.py             # Word (.docx) belgelerini UDF (.udf) biçimine dönüştürücü
│   ├── ib_duplicate_finder.py        # Boyut + kısmi/tam SHA-256 hash ile çift dosya tespit motoru
│   ├── ib_format_utils.py            # Boyut, süre ve tarih biçimlendirme yardımcıları
│   ├── ib_image_converter.py         # Görsel <-> görsel, EXIF düzeltme, tek/çoklu -> PDF ve OCR TXT dönüştürücü
│   ├── ib_logger.py                  # Dönen dosya günlüğü (ib_app.log) ve AUDIT kayıtları
│   ├── ib_md_constants.py            # UI'dan bağımsız ortak Markdown tema ve sabit tanımları
│   ├── ib_media_backends.py          # Ses/video oynatıcı arka uç (backend) arayüzü ve seçici
│   ├── ib_media_engine.py            # Dahili ses/video oynatma motoru ve durum yöneticisi
│   ├── ib_media_mci_backend.py       # Windows MCI tabanlı hafif ses oynatma arka ucu
│   ├── ib_media_metadata.py          # Ses/video meta veri, süre ve kapak bilgisi okuyucu
│   ├── ib_media_playlist.py          # Çalma listesi yönetimi, sıralama ve kalıcılık motoru
│   ├── ib_media_prefs.py             # Medya oynatıcı ses, tekrar ve görünüm tercihleri
│   ├── ib_media_queue_mixin.py       # Medya oynatıcı sıradaki parça ve kuyruk yönetimi Mixin'i
│   ├── ib_media_types.py             # Desteklenen ses/video uzantıları ve veri modelleri
│   ├── ib_media_wmp_backend.py       # Windows Media Player COM arka ucu
│   ├── ib_menu_catalog.py            # Tüm ekranlar için merkezi dinamik menü kataloğu
│   ├── ib_menu_catalog_editors.py    # Python/MD/JSON editörleri için menü kataloğu tanımları
│   ├── ib_menu_catalog_html.py       # HTML Editör üst ve sağ tık bağlam menü kataloğu tanımları
│   ├── ib_menu_catalog_main.py       # Ana pencere üst ve bağlam menü kataloğu tanımları
│   ├── ib_menu_catalog_subscreens.py # Alt pencereler (Arama/Geri Dön/Rapor) menü kataloğu
│   ├── ib_menu_catalog_viewers.py    # Word/PDF/UDF/Görsel okuyucular menü kataloğu tanımları
│   ├── ib_menu_guards.py             # Kullanım modu menü görünürlük ve güvenlik kuralları
│   ├── ib_menu_io.py                 # Özelleştirilmiş menü profilleri JSON içe/dışa aktarım
│   ├── ib_menu_manager.py            # Aktif kullanım modu ve dinamik menü yöneticisi
│   ├── ib_presets.py            # Yerleşik kullanım paketlerini (ib_presets/) tarayan ve doğrulayan kayıt yöneticisi
│   ├── ib_models.py                  # Tipli dataclass veri modelleri (ProfileRule, BackupProfile, CopySessionResult)
│   ├── ib_mtp_service.py             # Windows Shell COM/WMI (MTP) ve USB/DISK sürücü/dosya servisi
│   ├── ib_pdf_assets.py              # PDF küçük resim (thumbnail), tek sayfa PNG/PDF çıkarma, notlar ve gömülü ekler
│   ├── ib_pdf_diff.py                # İki modlu PDF metin farkı (PDF/DOCX/UDF) ve piksel tabanlı görsel sayfa farkı
│   ├── ib_pdf_engine.py              # PyMuPDF lazy açılış, şifreli PDF, LRU önbellek, prefetch ve koordinatlı arama
│   ├── ib_pdf_inspector.py           # PDF meta veri, SHA-256, izin/JS riskleri, PAdES imza ve font denetçisi
│   ├── ib_pdf_legal.py               # Hukuki ve UDF kaynaklı PDF künye ve sayfa eşlemeli referans analiz adaptörü
│   ├── ib_pdf_ocr.py                 # Taralı/bozuk PDF tespiti ve saf ctypes Windows 10/11 Türkçe OCR motoru
│   ├── ib_pdf_ops.py                 # Tablo çıkarımı (TSV/CSV/MD), split/merge, DPI/TXT/MD aktarım ve KVKK true redaction
│   ├── ib_pdf_script_extractor.py    # PDF içindeki JavaScript/aktif eylemleri çalıştırmadan salt-okunur çıkaran modül
│   ├── ib_properties_export.py       # Klasör özellikleri CSV / HTML / TXT dışa aktarıcı
│   ├── ib_properties_scanner.py      # Özyinelemeli klasör istatistik tarayıcı
│   ├── ib_safety_utils.py            # Disk alanı, MAX_PATH, symlink/junction, Geri Dönüşüm Kutusu ve SingleInstanceLock
│   ├── ib_src_content.py             # Dosya içi metin, PDF/DOCX/UDF ve .zip içi arama ile çift dosya tarayıcı
│   ├── ib_src_content_query.py       # Mantıksal (AND/OR/NOT, parantez, tırnak) içerik arama sorgu ayrıştırıcısı
│   ├── ib_src_engine.py              # Gelişmiş Arama çekirdek tarama ve filtreleme motoru
│   ├── ib_src_mask_parser.py         # Çoklu maske, Türkçe duyarsızlık, tür grubu ve çakışma ayrıştırıcı
│   ├── ib_template_engine.py         # Dinamik hedef şablon motoru ({USB_NAME}/{USB_SERIAL}) ve AST sandbox'lı Python kural motoru
│   ├── ib_udf_data_binder.py         # UDF şablon veri bağlama ve HTML imza tablosu ayrıştırıcısı
│   ├── ib_udf_diff.py                # UDF (.udf) belge fark hesaplama motoru
│   ├── ib_udf_export.py              # UDF (.udf) için CF_HTML, A4 baskı HTML ve tablo (TSV/CSV/MD) dışa aktarım motoru
│   ├── ib_udf_legal_analyzer.py      # UDF ve hukuki belgeler için künye ve referans analiz motoru
│   ├── ib_udf_parser.py              # Harici kütüphanesiz UDF (.udf) ZIP/XML ayrıştırıcı
│   ├── ib_udf_pdf_export.py          # PyMuPDF Story ile UDF'ten doğrudan seçilebilir/aranabilir Türkçe A4 PDF üretici
│   ├── ib_udf_redactor.py            # KVKK uyumlu, doğrulamalı (TCKN/IBAN/tel/plaka/ad-soyad) maskeleme motoru
│   ├── ib_udf_signature.py           # UDF elektronik imza ve ASN.1 sertifika ayrıştırıcısı
│   ├── ib_udf_styles.py              # UDF sayfa biçimi, paragraf ve metin stili çözümleyicisi
│   ├── ib_usb_identity.py            # Windows WMI/IOCTL olmadan USB donanım seri numarası ve birim GUID okuyucu
│   ├── ib_usb_resolver.py            # Kural bazlı tekli/çoklu USB eşleştirme ve harf değişimi çözümleyici
│   ├── ib_version_manager.py         # _ib_versions & _deleted arşivleme, kopyalayarak geri dönüş ve 4 katmanlı akıllı kota temizliği
│   └── ib_word_com_compare.py        # Geçici izole kopyalarla Microsoft Word Track Changes COM karşılaştırması
├── ib_db/                            # SQLite veritabanı ve sorgu katmanı (8 modül)
│   ├── ib_database.py                # SQLite3 bağlantı yönetimi (WAL, synchronous=NORMAL) ve şema v10 migrasyonu
│   ├── ib_db_menu_modes.py           # Kullanım modu ve özelleştirilmiş menü düzeni DB kalıcılığı
│   ├── ib_db_profiles.py             # Profil kaydetme (rule_name), atomik profil ad değiştirme ve JSON içe/dışa aktarım
│   ├── ib_db_usb.py                  # Merkezi usb_devices havuzu ve kural USB bağlama sorguları
│   ├── ib_report_queries.py          # SQL GROUP BY tabanlı 6 sekmeli rapor sorguları
│   ├── ib_src_db.py                  # Gelişmiş Arama geçmişi, sık kullanılan klasörler ve şablonlar DB katmanı
│   ├── ib_version_queries.py         # Çevrimdışı profil/oturum/not/sürüm sorguları ve Tam Ayna hesaplama
│   └── ib_version_storage_queries.py # Depolama analizi sorguları ve Tam Ayna canlı hedef disk tamamlaması
├── ib_ui/                            # Grafik arayüz paketleri (165 modül)
│   ├── explorer/                     # Ana gezgin, sekmeler, yer imleri, 6 tema, ön izleme, medya/menü/USB aksiyonları (21 modül)
│   │   ├── ib_batch_actions_mixin.py # Analiz Et sağ tık menüsü, kural bazlı/toplu analiz başlatma ve özet köprüsü
│   │   ├── ib_bookmarks_bar.py       # Kalıcı hızlı yer imleri çubuğu, sağ tık renk seçimi ve yeniden adlandırma
│   │   ├── ib_breadcrumb_bar.py      # Tıklanabilir Breadcrumb yol çubuğu ve hızlı klasör geçişi
│   │   ├── ib_explorer_browser.py    # Cihaz yenileme, ağaç/tablo gezintisi, çift tık açma, F5 ve Ctrl+V yola git
│   │   ├── ib_explorer_navigation.py # Geri/ileri gezinti geçmişi ve üst klasöre çıkış yardımcıları
│   │   ├── ib_explorer_tabs.py       # Ctrl+T / Ctrl+W çoklu sekme, sanal Arama (N) sekmesi ve çevrimdışı uyarı katmanı
│   │   ├── ib_file_compress_ops.py   # Seçili dosya ve klasörleri ZIP arşivine sıkıştırma işlemleri
│   │   ├── ib_file_delete_dialog.py  # Kırmızı başlıklı, güvenli varsayılanlı ('Vazgeç') dosya silme onay penceresi
│   │   ├── ib_file_operations.py     # Sağ tık yeniden adlandır, sil (Geri Dönüşüm Kutusu), kopyala ve taşı işlemleri
│   │   ├── ib_icons.py               # Ek kütüphanesiz RGBA PNG ikon üretici, önbellek ve Treeview başlık stili
│   │   ├── ib_media_host_mixin.py    # Ana pencerede medya oynatıcı başlatma ve oynatma kontrol köprüsü
│   │   ├── ib_media_indicator.py     # Durum çubuğunda aktif ses/video oynatma göstergesi
│   │   ├── ib_menu_actions_mixin.py  # Dinamik menü ve kullanım modu geçiş aksiyonları Mixin'i
│   │   ├── ib_menu_builder.py        # Katalog tabanlı üst ve bağlam menüsü oluşturucu
│   │   ├── ib_preview_pane.py        # Ctrl+Q sürgülü sağ kenar Hızlı Ön İzleme bölmesi ve MTP geçici indirme
│   │   ├── ib_theme.py               # Uygulama sürüm bilgisi, 6 hazır tema paleti ve canlı tema geçiş motoru
│   │   ├── ib_ui_actions.py          # Profil seçimi, cihaz uyumluluk denetimi, sütun sıralama, maskeli seçim ve menü aksiyonları
│   │   ├── ib_ui_builder.py          # Ana pencere menü çubuğu, üst bar, gezgin panelleri, rozetler ve kısayol bağlamaları
│   │   ├── ib_usb_actions_mixin.py   # Profil/analiz/kopyalama öncesi USB donanım doğrulama ve çoklu USB seçim akışı
│   │   ├── ib_wide_preview_mixin.py  # Ctrl+Shift+Q Geniş Ön İzleme modu ve ayrı genişlik hatırlama Mixin'i
│   │   └── ib_window_utils.py        # Pencere konum eşitleme, tooltip, Debouncer, kalıcı font boyutu ve sütun genişlikleri
│   ├── dialogs/                      # Profil, ayarlar, menü düzenleyici, USB yönetimi, maske listesi ve kopyalama (24 modül)
│   │   ├── ib_analysis_list_dialog.py# Yeni, Güncellenen, Atlanan, Filtrelenen, Silinen rozet detayları, ön izleme ve fark penceresi
│   │   ├── ib_batch_backup_dialog.py # 5 sütunlu, üç durumlu (tam/kısmi/boş) kural ve profil seçim penceresi
│   │   ├── ib_batch_summary_dialog.py# Profil ve kural detaylı Toplu Analiz Sonuç Özeti ağacı ve yedekleme başlatıcı
│   │   ├── ib_copy_batch_mixin.py    # CopyProgressDialog içinde sıralı Toplu Yedekleme ve Toplu Özet tablosu Mixin'i
│   │   ├── ib_copy_dialog.py         # Duraklat/İptal destekli canlı kopyalama ilerleme penceresi ve oturum notu butonu
│   │   ├── ib_first_run_mode_dialog.py # İlk açılış kullanım modu seçimi (Gelişmiş / Sade / Diğer Kullanımlar) penceresi
│   │   ├── ib_mask_list_dialog.py    # Çoklu dosya adı/maske listesi arama, ekleme, sıralama ve tekilleştirme penceresi
│   │   ├── ib_menu_editor_dialog.py  # Kullanım moduna göre menü öğesi özelleştirme penceresi
│   │   ├── ib_menu_editor_tree.py    # Menü düzenleyici ağacı ve sürükle/işaret mantığı
│   │   ├── ib_phone_picker_dialog.py # Seçili MTP telefondan klasör seçme penceresi
│   │   ├── ib_profile_dialog.py      # 4 sekmeli Profil Oluştur/Düzenle penceresi, kural koruma ve Profili Kopyala
│   │   ├── ib_profile_extra_tabs.py  # Profil penceresinde 3. (Dinamik Hedef/Python) ve 4. (Versiyonlama/Kota) sekmeleri
│   │   ├── ib_profile_selection_bridge.py # Gezgin veya Gelişmiş Arama'dan seçilen öğeleri profil kurallarına ekleyen köprü
│   │   ├── ib_profile_tabs.py        # Profil penceresinde 1. (Kurallar) ve 2. (Gelişmiş Filtreler) sekmeleri
│   │   ├── ib_profile_usb_mixin.py   # Profilde kaynak/hedef USB otomatik yakalama, rozet ve güvenlik kontrolleri Mixin'i
│   │   ├── ib_profile_validators.py  # Profil adı, kural adı, kaynak/hedef ve gelişmiş filtre doğrulama yardımcıları
│   │   ├── ib_python_rule_dialog.py  # Sözdizimi renkli özel get_subfolder(ctx) Python kural editörü ve canlı test
│   │   ├── ib_row_detail_dialog.py   # Tablo satırlarının tüm alanlarını kopyalanabilir gösteren detay penceresi
│   │   ├── ib_rule_test_dialog.py    # Profil kuralını gerçek dosyalar üzerinde Dahil/Hariç olarak test etme penceresi
│   │   ├── ib_settings_defaults_tab.py # Ayarlar 'Ön Değerler' sekmesi ve UDF minimum sol kenar boşluğu yardımcıları
│   │   ├── ib_settings_file_types_tab.py # Ayarlar 'Dosya Türleri' sekmesi, renk kuralı düzenleyici ve WCAG kontrast kontrolü
│   │   ├── ib_settings_dialog.py     # Genel ayarlar, tema, kullanım modu, dosya türleri, ön değerler ve menü yönetimi penceresi
│   │   ├── ib_shortcuts_dialog.py    # F1 Klavye Kısayolları ve Etkileşim Rehberi penceresi (PDF kısayolları dahil)
│   │   ├── ib_template_help_dialog.py# Dinamik hedef şablon değişkenleri ({USB_NAME}, {YYYY} vb.) yardım penceresi
│   │   └── ib_usb_binding_dialog.py  # Kurala çoklu USB tanıtma/yönetme ve çoklu takılı USB seçim pencereleri
│   ├── restore/                      # 3 sekmeli Geri Dön, Etki Önizleme (Dry-Run) ve Metin/Görsel/Word/PDF/UDF Diff (13 modül)
│   │   ├── ib_restore_actions.py     # Geri Dön penceresinde oturum notu bağlam menüsü, dışa aktarma ve versiyon temizliği
│   │   ├── ib_restore_dialog.py      # 3 sekmeli Geri Dön & Dosya Versiyon Geçmişi (Zaman Makinesi) ana penceresi
│   │   ├── ib_restore_preview_dialog.py # Klasör/proje filtreli ve onay kutulu Etki Önizleme (Restore Dry-Run) penceresi
│   │   ├── ib_restore_tabs.py        # Dosya bazlı ve Tarih bazlı (yeşil not bandı, Tam Ayna) Geri Dön sekmeleri
│   │   ├── ib_version_diff_dialog.py # Metin/kod/ikili/PDF/UDF dosyalar için sürüm karşılaştırma ana penceresi
│   │   ├── ib_version_diff_docx.py   # Word (.docx/.doc) sürümleri için fark sekmeleri, HTML raporu ve Word COM Mixin'i
│   │   ├── ib_version_diff_docx_rich.py # Karşılaştırma penceresi için beyaz kağıt zeminde zengin Word fark çizicisi
│   │   ├── ib_version_diff_docx_rich_styles.py # Zengin Word fark çizicisi için renk, filtre ve metin stil tanımları
│   │   ├── ib_version_diff_helpers.py# Arka plan Python/Word fark özeti hesaplayıcı ve tablo satır renk yardımcıları
│   │   ├── ib_version_diff_media.py  # Görsel dosyalar için yan yana ön izleme ve çözünürlük karşılaştırma Mixin'i
│   │   ├── ib_version_diff_pdf.py    # PDF sürümleri için metin ve piksel tabanlı görsel sayfa farkı Mixin'i
│   │   ├── ib_version_diff_udf.py    # UDF (.udf) sürümleri için fark karşılaştırma görünümü Mixin'i
│   │   └── ib_version_storage_tab.py # 3. Sekme: Versiyon Depolama Yöneticisi ve tarih/kota bazlı toplu temizlik
│   ├── reports/                      # 6 sekmeli SQLite Raporlama Merkezi ve Klasör Özellikleri ekranları (9 modül)
│   │   ├── ib_properties_charts.py   # Klasör özellikleri dağılım ve uzantı grafikleri çizicisi
│   │   ├── ib_properties_dialog.py   # Klasör ve seçili öğeler için canlı taramalı Özellikler & Analiz penceresi
│   │   ├── ib_properties_tabs.py     # Özellikler penceresinin alt sekmeleri ve SHA-256 Çift Dosya tablosu
│   │   ├── ib_report_charts.py       # Raporlar için zaman çizelgesi, kategori dağılımı ve hız grafikleri
│   │   ├── ib_report_dialog.py       # 6 sekmeli SQLite Yedekleme Raporlama Merkezi ve HTML/CSV dışa aktarma
│   │   ├── ib_report_tables.py       # Rapor sekmeleri için oturum geçmişi, akış matrisi ve en büyük dosya tabloları
│   │   ├── ib_treemap_detail_actions.py # Treemap detay penceresi sağ tık ve dosya işlemleri Mixin'i
│   │   ├── ib_treemap_detail_dialog.py  # Etkileşimli Treemap klasör/dosya detay penceresi
│   │   └── ib_treemap_detail_views.py   # Treemap detay penceresi görünüm ve tablo bileşenleri
│   ├── search/                       # Gelişmiş Arama penceresi, 4 filtre sekmesi, sonuçlar, ön izleme ve aksiyonlar (7 modül)
│   │   ├── ib_src_actions.py         # Arama sonuçları sağ tık menüsü, açma, kopyalama ve toplu dosya işlemleri Mixin'i
│   │   ├── ib_src_dialog.py          # Bağımsız (non-modal) Gelişmiş Arama penceresi ve arka plan tarama koordinatörü
│   │   ├── ib_src_extra_tabs.py      # 'Dosya İçi Metin & ZIP' (PDF/DOCX/UDF dahil) ve 'Şablonlar' sekmeleri
│   │   ├── ib_src_feed_bridge.py     # Sonuçları Listeye Aktar (sanal sekme), Konuma Git ve PDF/UDF/Editör köprüsü
│   │   ├── ib_src_filters_panel.py   # Üst arama kartı ve katlanabilir sekmeli gelişmiş filtre paneli
│   │   ├── ib_src_preview_panel.py   # Gömülü Hızlı Ön İzleme ve çift tıkla eşleşen sayfa/satıra atlama bölmesi
│   │   └── ib_src_results_panel.py   # Sıralanabilir sonuç tablosu, sonuç içi anlık süzgeç ve hızlı aksiyon çubuğu
│   └── viewers/                      # Markdown, JSON, Word, PDF, UDF, Görsel, Medya ve ortak ön izleme (91 modül)
│       ├── ib_code_viewer_dialog.py  # Geriye dönük uyumluluk sarmalayıcısı (PyEditorDialog yönlendirmesi)
│       ├── ib_convert_ui_helpers.py  # DOCX/MD/HTML->PDF, görsel dönüştürme/OCR/albüm ve PDF birleştirme UI yardımcıları
│       ├── ib_docx_bookmark_helpers.py # Word okuyucu geçici yer imleri ve son okuma konumu yardımcıları
│       ├── ib_docx_border_helpers.py # Word okuyucu, ön izleme ve diff için ortak yatay/dikey tablo kenarlık yardımcıları
│       ├── ib_docx_export_mixin.py   # Word okuyucu CF_HTML, Base64 HTML/MD, PDF dışa aktarım ve Ctrl+P Mixin'i
│       ├── ib_docx_inspector_dialog.py # Word Belge Özellikleri ve Teknik Denetçi (OOXML, SHA-256, makro, font) penceresi
│       ├── ib_docx_media_mixin.py    # Word okuyucu Görsel Lightbox (%25-%400, döndürme), CF_DIB kopyalama ve toplu medya çıkarma
│       ├── ib_docx_menu_mixin.py     # Word okuyucu 7 başlıklı düzenli üst menü çubuğu Mixin'i
│       ├── ib_docx_nav_mixin.py      # Word okuyucu Ctrl+G Hızlı Atla paleti ve yer imi gezinti Mixin'i
│       ├── ib_docx_pagination.py     # Word (.docx) sayfa kırılımı algılama ve görsel sayfa ayırıcı yardımcıları
│       ├── ib_docx_rich_extras_mixin.py # Word okuyucu dipnot, sonnot, yorum ve üst/alt simge çizim Mixin'i
│       ├── ib_docx_rich_renderer.py  # Zengin Word (.docx) belgelerini beyaz kağıtta çizen parçalı çizici
│       ├── ib_docx_rich_table_mixin.py # Word okuyucu çok sütunlu tablo, birleşik hücre ve hücre içi görsel çizim Mixin'i
│       ├── ib_docx_search_mixin.py   # Word okuyucu Aa/\b/.*/Türkçe/kapsam araması ve sonuç çekmecesi Mixin'i
│       ├── ib_docx_sidebar_mixin.py  # Word okuyucu 4 sekmeli PanedWindow sol panel ve Scroll-Spy Mixin'i
│       ├── ib_docx_table_grid.py     # Word (.docx) tablo sütun genişliği ve grid hesaplama yardımcıları
│       ├── ib_docx_table_ops.py      # Word tablo sağ tık Excel (TSV), Markdown ve CSV dışa aktarma Mixin'i
│       ├── ib_docx_theme_mixin.py    # Word okuyucu A4/Akışkan düzen, Beyaz/Sepya/Gece temaları ve F10/F11 Odak/Tam Ekran
│       ├── ib_docx_ux_mixin.py       # Word okuyucu meta şerit, canlı durum çubuğu, F5/FocusIn yenileme ve F1 yardımı
│       ├── ib_docx_version_mixin.py  # Word okuyucu pencere içi '🕒 X Yedek Sürüm' geçmişi ve karşılaştırma Mixin'i
│       ├── ib_docx_viewer_dialog.py  # 7 menülü Word (.docx) Belge Okuyucu ana penceresi (%50-%300 zoom, temalar, denetçi)
│       ├── ib_docx_viewer_helpers.py # Word okuyucu düz metin toplama, güvenli köprü açma ve gezgin köprü fonksiyonları
│       ├── ib_image_preview_helper.py# Çok sayfalı TIFF destekli görsel ön izleme ölçekleme ve sayfa yardımcısı
│       ├── ib_image_viewer_dialog.py # Görsel görüntüleyici, 'Dönüştür' menüsü (görsel/PDF/OCR TXT) ana penceresi
│       ├── ib_image_viewer_ops_mixin.py # Görsel görüntüleyici gezinti, zoom, döndürme, çevirme ve pan Mixin'i
│       ├── ib_image_viewer_toolbar.py# Görsel İnceleyici 2 satırlı kompakt araç çubuğu ve çok sayfalı TIFF sayfa şeridi
│       ├── ib_json_backup_mixin.py   # JSON Editör Canlı Disk Farkı, .bak kaydı, Sürüm Karşılaştırma, .jsonl ve F1 yardımı
│       ├── ib_json_code_mixin.py     # JSON Editör sözdizimi renkli ham kod alanı, viewport tarama ve canlı doğrulama
│       ├── ib_json_data_mixin.py     # JSON düğüm düzenleme, Hızlı Onarım, JSONPath filtresi, Tablo Görünümü ve CSV aktarımı
│       ├── ib_json_engine.py         # UI'dan bağımsız saf Python JSON/JSONL doğrulama, istatistik, biçimleme ve satır haritası
│       ├── ib_json_file_mixin.py     # JSON Editör atomik kayıt, hatalı JSON kayıt koruması ve dış değişiklik algılama
│       ├── ib_json_findbar_mixin.py  # JSON Editör Tümü/Anahtarlar/Değerler kapsam filtreli Bul & Değiştir çubuğu
│       ├── ib_json_toolbar_mixin.py  # JSON Editör üst menü çubuğu, komut çubuğu ve 6 gruplu ikon araç çubuğu
│       ├── ib_json_tree_mixin.py     # JSON Editör tembel yüklemeli (Lazy) ağaç, Bölünmüş Mod ve tıklanabilir Breadcrumb
│       ├── ib_json_viewer_dialog.py  # 4 görünümlü JSON / JSONL Görüntüleyici & Editör ana penceresi
│       ├── ib_kvkk_redaction_dialog.py # PDF ve UDF okuyucuları için ortak KVKK maskeleme / anonimleştirme penceresi
│       ├── ib_markdown_editor_mixin.py # Markdown Editör dosya/DB kaydı, Dirty State ve bağlam koruması Mixin'i
│       ├── ib_markdown_renderer.py   # Tablo, kod bloğu, uyarı kutusu, görev listesi, dipnot ve görselli Markdown işleyici
│       ├── ib_markdown_viewer_dialog.py # 7 menülü Markdown Görüntüleyici / Editör ana penceresi
│       ├── ib_md_emoji_renderer.py   # Markdown ön izleme için emoji çizim yardımcısı
│       ├── ib_md_html_helpers.py     # Markdown HTML dönüştürme ve dışa aktarım yardımcıları
│       ├── ib_md_insert_mixin.py     # Uyarı kutusu, görev listesi, dil seçimli kod bloğu, tablo/bağlantı/görsel/dipnot/rozet ekleme
│       ├── ib_md_menu_mixin.py       # Markdown Editör 7 üst menü, yeni/aç ve yedek oturum notları açıcı Mixin
│       ├── ib_md_ops_mixin.py        # Bul & Değiştir (Regex), satır işlemleri, akıllı Enter/Tab ve biçim temizleme Mixin'i
│       ├── ib_md_productivity.py     # Tablo hizalama, numaralı liste sıralama, otomatik TOC, şablonlar ve HTML dışa aktarım
│       ├── ib_md_render_utils.py     # Markdown çizim ve biçimlendirme ortak yardımcıları
│       ├── ib_md_toolbar_mixin.py    # Markdown Editör başlık özeti, durum çubuğu ve 24 düğmeli biçimlendirme araç çubuğu
│       ├── ib_md_tools_mixin.py      # Ham MD sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme
│       ├── ib_media_controls_mixin.py # Medya oynatıcı oynat/duraklat/sar/ses kontrolleri Mixin'i
│       ├── ib_media_extras_mixin.py  # Medya oynatıcı hız, tekrar, karıştırma ve ek özellikler Mixin'i
│       ├── ib_media_info_dialog.py   # Ses/video dosya meta veri ve teknik bilgi penceresi
│       ├── ib_media_player_dialog.py # Dahili ses/video medya oynatıcı ana penceresi
│       ├── ib_media_playlist_mixin.py # Medya oynatıcı çalma listesi paneli ve yönetimi Mixin'i
│       ├── ib_media_preview_card.py  # Sağ kenar ön izlemede ses/video ön izleme kartı
│       ├── ib_pdf_inspector_dialog.py# 4 sekmeli PDF Teknik Denetçi ve Belge Özellikleri penceresi (Ctrl+I)
│       ├── ib_pdf_interact_mixin.py  # PDF metin seçimi (Ctrl+C), piksel tabanlı El (Space) ve Bölge Yakalama (Snapshot)
│       ├── ib_pdf_layout_mixin.py    # PDF 3 sayfa düzeni, tembel çizim, zoom/sığdır, döndürme ve okuma temaları Mixin'i
│       ├── ib_pdf_legal_mixin.py     # PDF sol panel 'Künye' sekmesi, filtre, kopyalama ve sayfa atlama Mixin'i
│       ├── ib_pdf_links_mixin.py     # PDF tıklanabilir iç/dış bağlantılar, şema güvenliği ve Alt+←/→ geçmişi Mixin'i
│       ├── ib_pdf_menu_mixin.py      # PDF okuyucu 7 üst menü, kısayollar, ESC koruması ve zengin tooltip Mixin'i
│       ├── ib_pdf_nav_mixin.py       # PDF Ctrl+G Hızlı Atla, son konum hatırlama, F10 Odak ve dış değişiklik uyarısı
│       ├── ib_pdf_ocr_mixin.py       # Taralı PDF bilgilendirme şeridi ve geçici Türkçe aramalı Windows OCR penceresi
│       ├── ib_pdf_password_dialog.py # Şifreli PDF parola giriş penceresi (PdfPasswordDialog)
│       ├── ib_pdf_preview_helper.py  # Ana ekran ön izleme ve Geniş Ön İzleme PDF çizim yardımcıları
│       ├── ib_pdf_search_mixin.py    # PDF Aa/\b/.*/Türkçe (İ/ı) arama, koordinatlı vurgu ve sonuç çekmecesi Mixin'i
│       ├── ib_pdf_security_dialog.py # PDF aktif kod/JavaScript güvenlik uyarı penceresi ve salt-okunur Script İnceleyici
│       ├── ib_pdf_sidebar_mixin.py   # PDF 5 sekmeli ikonsuz sol panel (Sayfalar/İçindekiler/Notlar/Ekler/Künye) + Scroll-Spy
│       ├── ib_pdf_sidebar_tabs_mixin.py # PDF yer imleri (Ctrl+B/F2), açıklamalar ve gömülü ek/görsel Lightbox sekmesi
│       ├── ib_pdf_tools_mixin.py     # PDF tablo çıkarımı, split/merge, DPI/TXT/MD aktarım, Ctrl+P ve ortak KVKK bağlantısı
│       ├── ib_pdf_version_mixin.py   # PDF '🕒 N Yedek Sürüm' rozeti, sürüm seçici ve disk karşılaştırma Mixin'i
│       ├── ib_pdf_viewer_dialog.py   # Profesyonel salt-okunur PDF Belge Okuyucu ana penceresi
│       ├── ib_preview_helpers.py     # Ortak ön izleme sabitleri, ZIP arşiv inceleme ve metin içi arama vurgulama yardımcıları
│       ├── ib_preview_renderer.py    # Ana ekran, Analiz ve Gelişmiş Arama için ortak içerik ön izleme çizim motoru
│       ├── ib_rich_clipboard.py      # Word / Yazdırma (Açık Sayfa) uyumlu CF_HTML zengin pano dışa aktarım motoru
│       ├── ib_udf_export_mixin.py    # UDF CF_HTML kopyalama, tablo aktarımı, tarayıcı baskı ve doğrudan PDF oluşturma Mixin'i
│       ├── ib_udf_inspector_dialog.py# UDF Belge Özellikleri ve Teknik Denetçi penceresi
│       ├── ib_udf_justify.py         # UDF iki yana yaslı (justify) metin hizalama ve şeffaf arama yardımcıları
│       ├── ib_udf_layout_mixin.py    # UDF A4/Akışkan düzen, zoom ve okuma temaları Mixin'i
│       ├── ib_udf_legal_mixin.py     # UDF hukuki künye ve referans atlama paneli Mixin'i
│       ├── ib_udf_media_mixin.py     # UDF gömülü görsel Lightbox ve toplu görsel çıkarma Mixin'i
│       ├── ib_udf_nav_mixin.py       # UDF yer imleri, Hızlı Atla ve son okuma konumu Mixin'i
│       ├── ib_udf_preview_helper.py  # Ana ekran ve Gelişmiş Arama için A4 kağıt düzeninde zengin UDF ön izleme yardımcısı
│       ├── ib_udf_redaction_mixin.py # UDF ortak KVKK maskeleme önizleme, HTML/TXT/PDF dışa aktarım Mixin'i
│       ├── ib_udf_rich_renderer.py   # UDF belgelerini zengin biçimleriyle çizen renderer
│       ├── ib_udf_search_drawer_mixin.py # UDF arama sonuç çekmecesi Mixin'i
│       ├── ib_udf_signature_dialog.py# UDF Elektronik İmza ve sertifika detayları penceresi
│       ├── ib_udf_version_mixin.py   # UDF yedek sürüm geçmişi ve karşılaştırma Mixin'i
│       ├── ib_udf_viewer_dialog.py   # Salt-okunur UDF (.udf) Belge Okuyucu ana penceresi
│       ├── ib_udf_viewer_helpers.py  # UDF HTML/TXT dışa aktarma ve metin yardımcıları
│       ├── ib_udf_viewer_menu_mixin.py # UDF okuyucu üst menü çubuğu ve kısayollar Mixin'i
│       └── ib_viewer_common.py       # Editör ve okuyucular için ortak ViewerBaseMixin, ESC/odak ve arama yardımcıları
├── ib_editor/                        # Dahili Python Editör & İzole Çalıştırıcı ve Dahili HTML Editör paketi (35 modül)
│   ├── ib_html_autocomplete.py       # HTML/CSS otomatik tamamlama açılır penceresi
│   ├── ib_html_color_tools.py        # Belge renk paleti ve imleçte renk seçici araçları
│   ├── ib_html_console_mixin.py      # JavaScript güvenlik şeridi ve önizleme konsolu Mixin'i
│   ├── ib_html_css_parser.py         # CSS blok ayrıştırma ve doğrulama yardımcısı
│   ├── ib_html_dom_parser.py         # HTML doğrulama, JS tespiti, güzelleştirme ve küçültme motoru
│   ├── ib_html_editor_dialog.py      # İki bölmeli canlı önizlemeli HTML Editör ana penceresi
│   ├── ib_html_embedded_webview.py   # Gömülü Edge WebView2 önizleme bileşeni
│   ├── ib_html_emmet.py              # Emmet kısaltma çıkarıcı ve genişletici
│   ├── ib_html_export_mixin.py       # PDF, tek dosya .html paketleme ve MD <-> HTML dışa aktarım Mixin'i
│   ├── ib_html_highlighter.py        # HTML/CSS/JS sözdizimi renklendirici
│   ├── ib_html_menu_mixin.py         # HTML Editör merkezi MenuBuilder üst ve sağ tık menüsü Mixin'i
│   ├── ib_html_outline_mixin.py      # HTML belge yapısı (Anahat) ve blok katlama Mixin'i
│   ├── ib_html_preview_engine.py     # Önizleme HTML hazırlama ve tkinterweb yedek motoru
│   ├── ib_html_preview_enhancer.py   # Önizleme kaynak satır eşleme ve iyileştirme yardımcısı
│   ├── ib_html_tabs_mixin.py         # HTML Editör çoklu dosya sekmesi yönetimi Mixin'i
│   ├── ib_html_templates.py          # Varsayılan HTML5 belge şablonları
│   ├── ib_html_toolbar_mixin.py      # HTML Editör 2 satırlı araç çubuğu ve görünüm geçiş Mixin'i
│   ├── ib_html_validator.py          # HTML/CSS denetim raporu yardımcısı
│   ├── ib_py_editor_dialog.py        # Ana editör penceresi, çoklu sekme, salt-okunur/düzenleme ve bağlam koruması
│   ├── ib_py_tabs_mixin.py           # Editör içi çoklu dosya sekmesi yönetimi
│   ├── ib_py_toolbar_mixin.py        # Üst hızlı araç çubuğu ve çalıştırma kontrolleri
│   ├── ib_py_findbar_mixin.py        # Bul & Değiştir (Regex) arayüz çubuğu
│   ├── ib_py_goto_mixin.py           # Ctrl+Tık / F12 Tanıma Git ve Alt+Sol/Sağ sekmeler arası gezinti yığını
│   ├── ib_py_symbol_resolver.py      # AST tabanlı tek dosya içi sembol ve yerel kapsam çözümleyici
│   ├── ib_py_module_graph.py         # Çok katmanlı Mixin/MRO kalıtım ve proje içi modül grafiği çözümleyici
│   ├── ib_py_editor_ops.py           # Akıllı girintileme, otomatik çiftleme ve satır işlemleri
│   ├── ib_py_file_mixin.py           # Atomik kayıt, CRLF/LF koruma, Dirty State ve dış değişiklik algılama
│   ├── ib_py_menu_mixin.py           # 6 üst menü, kısayol bağlamaları ve F1 yardım açıcı
│   ├── ib_py_backup_mixin.py         # Canlı Disk Farkı, kayıt öncesi .bak anlık yedek ve geçmiş sürüm karşılaştırma
│   ├── ib_py_diagnostics.py          # Canlı sözdizimi/NameError kontrolü, dikey satır kılavuzu, Outline ve Tamamlama
│   ├── ib_py_ast_analyzer.py         # Saf AST analiz ve Outline yardımcıları
│   ├── ib_py_formatter.py            # Yerleşik kod temizleyici ve arka plan ruff/black/flake8 entegrasyonu
│   ├── ib_py_runner.py               # İzole alt süreç çalıştırıcı (Temp Run / Save & Run), konsol, stdin ve Traceback
│   ├── ib_py_run_config.py           # .venv/venv yorumlayıcı keşfi, CWD, sys.argv ve kalıcı çalıştırma çubuğu
│   └── ib_syntax_highlighter.py      # VS Code Dark+ semantik Python sözdizimi renklendirici
└── ib_tests/                         # İzole birim ve entegrasyon test paketi (104 dosya + __init__.py)
    ├── ib_media_test_engine.py       # Medya oynatma motoru birim testleri
    ├── ib_media_test_extras.py       # Medya oynatıcı ek özellik testleri
    ├── ib_media_test_indicator.py    # Medya oynatma göstergesi testleri
    ├── ib_media_test_integration.py  # Medya oynatıcı entegrasyon testleri
    ├── ib_media_test_player.py       # Medya oynatıcı arayüz testleri
    ├── ib_media_test_playlist.py     # Çalma listesi yönetim testleri
    ├── ib_profile_mask_list_test.py  # Çoklu maske liste yöneticisi ve profile ekleme köprüsü testleri
    ├── ib_py_test_phase3.py          # Python Editör Faz 3 (Temp Run, kılavuz, Live Diff, yardım) testleri
    ├── ib_py_test_suite.py           # Python Editör temel düzenleme, konsol, AST Outline ve tamamlama testleri
    ├── ib_restore_diff_test.py       # Tam Ayna canlı tamamlama, Dry-Run proje filtresi ve diff testleri
    ├── ib_rich_clipboard_test.py     # Zengin pano kopyalama (CF_HTML) yardımcıları testleri
    ├── ib_src_test_conflicts.py      # Gelişmiş Arama maske ve tür grubu çakışma testleri
    ├── ib_src_test_phase2.py         # Gelişmiş Arama Faz 2 (sorgu ayrıştırıcı, öznitelik, DB geçmişi) testleri
    ├── ib_src_test_suite.py          # Gelişmiş Arama çekirdek motoru, mantıksal maskeler ve .docx/.zip arama testleri
    ├── ib_test_arch.py               # Mimari, tema, CLI, profil JSON ve kilit/doğrulama testleri
    ├── ib_test_batch_backup.py       # Toplu analiz, toplu yedekleme ve hata izolasyonu testleri
    ├── ib_test_breadcrumb_bar.py     # Tıklanabilir Breadcrumb yol çubuğu testleri
    ├── ib_test_cli_convert_phase1.py # CLI Faz 1 (UI'sız çekirdek, kayıt defteri, tekli çevrim, soğuk başlangıç) testleri
    ├── ib_test_cli_convert_phase2.py # CLI Faz 2 (wildcard, toplu, --recursive, çoktan-teke, çakışma, --dry-run) testleri
    ├── ib_test_cli_convert_phase3.py # CLI Faz 3 (BFS zincirleme ve PDF/Görsel/JSON/Tablo parametreleri) testleri
    ├── ib_test_cli_convert_phase4.py # CLI Faz 4 (KVKK maskeleme, PDF True Redaction, DOCX zinciri, sayfa bölme) testleri
    ├── ib_test_cli_convert_phase5.py # CLI Faz 5 (--workers paralel, OCR kilidi, ilerleme, --json-report, --list-formats) testleri
    ├── ib_test_cli_convert_phase6.py # CLI Faz 6 (SingleInstanceLock paralelliği, ibc.bat, Türkçe yollar, ibc.spec) testleri
    ├── ib_test_diff_totals_bar.py    # Fark karşılaştırma toplam çubuğu testleri
    ├── ib_test_doc_img_convert.py    # Bölüm 1-B DOCX/MD/HTML->PDF ve görsel dönüştürme/OCR/albüm testleri
    ├── ib_test_docx_diff.py          # Word (.docx) yapısal diff özeti ve karşılaştırma testleri
    ├── ib_test_docx_nested_tables.py # Word (.docx) iç içe tablo ayrıştırma ve çizim testleri
    ├── ib_test_docx_pagination.py    # Word (.docx) sayfa kırılımı ve sayfa ayırıcı testleri
    ├── ib_test_docx_phase3.py        # Analiz Word farkı ve Microsoft Word COM karşılaştırma testleri
    ├── ib_test_docx_rich_diff.py     # Zengin Word yan yana/birleşik/görsel ve HTML fark raporu testleri
    ├── ib_test_docx_rich_viewer.py   # Word kenarlık, tablo, gömülü görsel ve parçalı çizim testleri
    ├── ib_test_docx_table_visual.py  # Word (.docx) tablo görsel hizalama ve kenarlık testleri
    ├── ib_test_docx_viewer.py        # Zengin Word (.docx) okuyucu, zoom, font kalıcılığı ve TOC testleri
    ├── ib_test_docx_viewer_fixes.py  # Word okuyucu regresyon düzeltme testleri
    ├── ib_test_docx_viewer_p1a.py    # Word okuyucu Paket 1A testleri
    ├── ib_test_docx_viewer_p1b.py    # Word okuyucu Paket 1B testleri
    ├── ib_test_docx_viewer_p1c.py    # Word okuyucu Paket 1C testleri
    ├── ib_test_docx_viewer_p2a.py    # Word okuyucu Paket 2A testleri
    ├── ib_test_docx_viewer_p2b.py    # Word okuyucu Paket 2B testleri
    ├── ib_test_docx_viewer_p2c.py    # Word okuyucu Paket 2C testleri
    ├── ib_test_docx_viewer_p3a.py    # Word okuyucu Paket 3A testleri
    ├── ib_test_docx_viewer_p3b.py    # Word okuyucu Paket 3B testleri
    ├── ib_test_docx_viewer_p3c.py    # Word okuyucu Paket 3C testleri
    ├── ib_test_docx_viewer_p4a.py    # Word okuyucu Paket 4A testleri
    ├── ib_test_docx_viewer_p4b.py    # Word okuyucu Paket 4B testleri
    ├── ib_test_docx_viewer_p5a.py    # Word okuyucu Paket 5A testleri
    ├── ib_test_feed_preview.py       # Arama sonuçlarını Listeye Aktar (sanal sekme) ve arama ön izleme testleri
    ├── ib_test_file_list_sort_filter.py # Dosya listesi sıralama ve filtreleme testleri
    ├── ib_test_func_fixes.py         # Fonksiyonel düzeltmeler, performans ve mimari regresyon testleri
    ├── ib_test_helpers.py            # Ortak Tkinter kök temizliği ve bekleme yardımcıları
    ├── ib_test_hidden_folder_nav.py  # Gizli klasör gezinme testleri
    ├── ib_test_json_editor.py        # JSON / JSONL görüntüleyici, ağaç, tablo, onarım ve doğrulama testleri
    ├── ib_test_lnk_navigation.py     # Windows .lnk kısayol çözümleme ve gezinme testleri
    ├── ib_test_markdown_editor.py    # Markdown Editör çekirdek, DB/dosya kaydı, tablo ve ham vurgu testleri
    ├── ib_test_md_phase1.py          # Markdown Editör Faz 1 (7 menü, Bul & Değiştir, akıllı Enter/biçim) testleri
    ├── ib_test_md_phase2.py          # Markdown Editör Faz 2 (sözdizimi vurgulama, Gutter, Canlı Split View) testleri
    ├── ib_test_md_phase3.py          # Markdown Editör Faz 3 (uyarı kutuları, görev listesi, tablo/görsel/dipnot) testleri
    ├── ib_test_md_phase4.py          # Markdown Editör Faz 4 (tablo hizalama, TOC, şablonlar, HTML dışa aktarım) testleri
    ├── ib_test_menu_phase1.py        # Dinamik menü ve kullanım modu Faz 1 testleri
    ├── ib_test_menu_phase2.py        # Dinamik menü ve kullanım modu Faz 2 testleri
    ├── ib_test_menu_phase3.py        # Dinamik menü ve kullanım modu Faz 3 testleri
    ├── ib_test_menu_phase4.py        # Dinamik menü ve kullanım modu Faz 4 testleri
    ├── ib_test_menu_phase5.py        # Dinamik menü ve kullanım modu Faz 5 testleri
    ├── ib_test_menu_presets.py       # Yerleşik ib_presets/, Sade ve Diğer Kullanımlar regresyon testleri
    ├── ib_test_multipage_tiff.py     # Çok sayfalı TIFF ön izleme, Görsel İnceleyici ve PDF/OCR testleri
    ├── ib_test_pdf_phase1.py         # PDF Faz 1 (lazy motor, LRU, şifreli PDF, düzen/zoom/tema, ön izleme) testleri
    ├── ib_test_pdf_phase2.py         # PDF Faz 2 (metin seçimi, Space pan, snapshot, gelişmiş arama, linkler) testleri
    ├── ib_test_pdf_phase3.py         # PDF Faz 3 (5 ikonsuz sekme, TOC, yer imi, Ctrl+G, F10, dış değişiklik) testleri
    ├── ib_test_pdf_phase4.py         # PDF Faz 4 (disk/ZIP PDF arama, yedek sürüm rozeti, metin+görsel fark) testleri
    ├── ib_test_pdf_phase5.py         # PDF Faz 5 (denetçi, tablo/split/merge, DPI/TXT/MD, true redaction, UDF→PDF) testleri
    ├── ib_test_pdf_phase6.py         # PDF Faz 6 (taralı/bozuk PDF, Windows Türkçe OCR satır birleştirme, Künye) testleri
    ├── ib_test_pdf_security_warning.py # PDF aktif kod/JavaScript ön tarama ve salt-okunur inceleyici testleri
    ├── ib_test_profile_rename.py     # Atomik profil yeniden adlandırma, çakışma engeli ve şablon uyarı testleri
    ├── ib_test_properties_files.py   # Klasör özellikleri tarama ve dışa aktarım testleri
    ├── ib_test_py_highlighter.py     # Python sözdizimi vurgulama testleri
    ├── ib_test_py_run_mode.py        # Python Editör çalıştırma modu testleri
    ├── ib_test_py_tabs_goto.py       # Python Editör çoklu sekme ve çok katmanlı Tanıma Git testleri
    ├── ib_test_py_toolbar.py         # Python Editör araç çubuğu ve akıllı Esc testleri
    ├── ib_test_rule_name_batch.py    # Şema rule_name, Kuralı Test Et, kural bazlı toplu/tekil analiz testleri
    ├── ib_test_security.py           # AST sandbox, yol güvenliği, disk alanı, SQLite bütünlüğü testleri
    ├── ib_test_suite.py              # Temel veritabanı, analiz, kopyalama, raporlama ve gezgin testleri
    ├── ib_test_treemap_detail.py     # Treemap detay penceresi ve etkileşim testleri
    ├── ib_test_type_sort.py          # Sağ tablo dosya türü ve sütun sıralama testleri
    ├── ib_test_udf_phase1_convert.py # UDF (.udf) dönüştürme Faz 1 testleri
    ├── ib_test_udf_phase1_sig.py     # UDF elektronik imza ve sertifika ayrıştırıcı testleri
    ├── ib_test_udf_phase2_media.py   # UDF gömülü görsel ve medya çıkarma testleri
    ├── ib_test_udf_phase2_rich.py    # UDF zengin metin ve tablo çizim testleri
    ├── ib_test_udf_phase3_legal.py   # UDF hukuki künye ve KVKK maskeleme testleri
    ├── ib_test_udf_phase4_diff.py    # UDF sürüm fark karşılaştırma testleri
    ├── ib_test_udf_phase5_export.py  # UDF HTML/TXT/DOCX/TSV/CSV/MD dışa aktarma testleri
    ├── ib_test_udf_phase6_ux.py      # UDF okuyucu UX, klavye ve panel kalıcılık testleri
    ├── ib_test_udf_search_preview.py # UDF arama ve ön izleme testleri
    ├── ib_test_udf_template_data.py  # UDF şablon veri bağlama testleri
    ├── ib_test_udf_viewer.py         # UDF okuyucu temel yükleme ve görünüm testleri
    ├── ib_test_ui_actions.py         # Ana pencere eylemleri, kısayollar ve gezinti testleri
    ├── ib_test_unified_preview.py    # Ortak ön izleme motoru (ZIP, PDF, UDF, Word, JSON, MD, Python) testleri
    ├── ib_test_usage_and_image_viewer.py # Kullanım modu ve görsel görüntüleyici testleri
    ├── ib_test_usb_db.py             # SQLite USB donanım bağlama (usb_devices) kalıcılık testleri
    ├── ib_test_usb_execution.py      # Çoklu USB politikası (ask/all/first) ve CLI/analiz USB doğrulama testleri
    ├── ib_test_usb_identity.py       # USB donanım seri numarası, birim GUID ve harf değişimi testleri
    ├── ib_test_usb_session_banner.py # USB oturum uyarı şeridi testleri
    ├── ib_test_usb_ui.py             # USB yönetim penceresi (UsbBindingDialog) ve profil USB arayüz testleri
    ├── ib_test_version_deleted.py    # _deleted alt klasörü, ayrı saklama süresi ve akıllı kota testleri
    └── ib_test_wide_preview.py       # Ctrl+Shift+Q Geniş Ön İzleme modu ve genişlik kalıcılık testleri
```

---

## 💻 Komut Satırı (CLI) ve Test Çalıştırma

Intelligent Backup, masaüstü arayüzü açıkken bile **tek örnek kilidine takılmadan ve arayüz yüklemeden** terminalden çalıştırılabilir. Tüm dönüştürme komutları hem `python intelligent_backup_main.py convert ...` hem de kısa **`ibc ...`** komutuyla çalışır.

### 1. Uygulama, Profil Yedekleme ve Kurtarma Komutları
```bat
:: Sürüm bilgisini görüntüle
python intelligent_backup_main.py --version

:: Bir profili yalnızca analiz (dry-run) veya gerçek kopyalama ile çalıştır
python intelligent_backup_main.py --run-profile "Profil Adı" --dry-run
python intelligent_backup_main.py --run-profile "Profil Adı"

:: İsteğe bağlı özel SQLite veritabanı yolu ile çalıştır
python intelligent_backup_main.py --run-profile "Profil Adı" --db "D:\ozel_yedek.db"

:: Acil kurtarma: aktif kullanım modunu Gelişmiş Kullanım'a sıfırla
python intelligent_backup_main.py --reset-menu-mode

:: Açılışta kullanım modu seçim penceresini tekrar aç
python intelligent_backup_main.py --first-run
```

### 2. Desteklenen CLI Dosya Dönüşüm Tablosu

| Kaynak Tür | Desteklenen Hedef Türler | Öne Çıkan CLI Özellikleri |
| :--- | :--- | :--- |
| **DOCX** (`.docx`) | `.pdf`, `.udf`, `.html`, `.md`, `.txt`, `.csv` *(tablolar)* | MS Word gerektirmez; `--kvkk-mask` ile `DOCX → UDF → Maskeli PDF` zinciri |
| **UDF** (`.udf`) | `.pdf`, `.docx`, `.html`, `.md`, `.txt`, `.csv` *(tablolar)* | Doğrudan aranabilir A4 PDF; `--kvkk-mask` ile maskeli çıktılar |
| **PDF** (`.pdf`) | `.txt`, `.md`, `.png`, `.jpg`/`.jpeg`, `.csv` *(tablolar)*, `.pdf` *(bölme / birleştirme / KVKK maskeleme)* | `--pages "1-3, 7"`, `--dpi`, `--ocr` / `--ocr-auto`, fiziksel True Redaction |
| **Markdown** (`.md`, `.markdown`) | `.pdf`, `.html`, `.txt` | Açık tema baskı CSS'li A4 PDF, biçim temizleyerek düz `.txt` |
| **HTML** (`.html`, `.htm`) | `.pdf`, `.txt` | Gömülü/yerel görselli A4 PDF ve temiz düz metin |
| **JSON** (`.json`, `.jsonl`, `.ndjson`) | `.csv` *(nesne dizisi)*, `.json` *(biçimlendir / sıkıştır / onar)* | `--pretty`, `--minify`, `--repair`, `--indent`, `--sort-keys`, `--json-path` |
| **Görseller** (`.jpg`, `.jpeg`, `.png`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.gif`, `.ico`) | Tüm görsel türleri, `.pdf` *(tek/çoklu)*, `.txt` *(OCR)*, `.md` *(OCR)* | EXIF düzeltme, `--quality`, `--resize WxH`, `--fit-page a4\|original`, albüm PDF |

### 3. Tekli, Toplu, Zincirleme ve Format-Özel Dönüşüm Örnekleri
```bat
:: Desteklenen tüm formatları, zincirleri ve bayrakları listele
ibc --list-formats
ibc --list-formats --from udf

:: Tekli çevrim (açık hedef veya aynı klasöre otomatik adlı --to)
python intelligent_backup_main.py convert dilekce.docx dilekce.udf
ibc dilekce.docx --to pdf

:: Toplu (batch), wildcard, alt klasör hiyerarşisi koruma ve önizleme (--dry-run)
ibc "C:\Davalar\*.docx" -o "C:\PDF_Ciktilari" --to pdf
ibc "C:\Arsiv" "C:\Arsiv_PDF" --from udf --to pdf --recursive --on-conflict skip
ibc "C:\Davalar\*.udf" -o "C:\PDF_Ciktilari" --to pdf --dry-run

:: Çoktan-teke (Many-to-One): görsel albüm PDF ve çoklu PDF birleştirme
ibc "C:\Taramalar\*.jpg" "C:\Taramalar\tumu.pdf"
ibc kapak.pdf bolum1.pdf bolum2.pdf kitap_tam.pdf

:: Zincirleme (Multi-Hop) ve PDF/Görsel/JSON/Tablo özel bayrakları
ibc tarama.png sonuc.md
ibc rapor.pdf secili.pdf --pages "1-3, 7"
ibc tarali.pdf cikti.md --ocr-auto --ocr-lang tr-TR --dpi 200
ibc foto.png foto.jpg --resize 1920x1080 --quality 85
ibc bozuk.json temiz.json --repair --pretty --indent 2 --sort-keys
ibc veri.json liste.csv --json-path "items"
ibc tablo.docx cikti.csv --table-index 1

:: KVKK maskeleme (UDF, PDF fiziksel True Redaction ve DOCX -> UDF -> PDF)
ibc dava.udf --to pdf --kvkk-mask --redact-custom "Gizli Holding"
ibc dava.pdf dava_maskeli.pdf --kvkk-mask --redact-no-labels
ibc dilekce.docx dilekce_maskeli.pdf --kvkk-mask

:: Paralel işleme, sessiz/ayrıntılı çıktı ve otomasyon JSON raporu
ibc "C:\Davalar\*.docx" -o "C:\PDF" --to pdf --workers 4 --verbose
ibc "C:\Davalar\*.udf" -o "C:\PDF" --to pdf --workers 4 --json-report rapor.json
ibc dilekce.docx --to pdf --json-report
```

> [!TIP]
> **Standart Çıkış Kodları:** Tüm `convert` / `ibc` komutları otomasyon ve betik uyumu için **`0`** (tam başarı), **`1`** (en az bir dosya hatalı) ve **`2`** (geçersiz argüman veya desteklenmeyen dönüşüm rotası) kodlarını döndürür. Bağımsız konsol `.exe` paketi üretmek için `pyinstaller ibc.spec` komutunu kullanabilirsiniz *(mevcut `ibackup.spec` masaüstü derlemesi etkilenmez)*.

### 4. İzole Test Paketini Çalıştırma
```bat
:: Tüm izole birim ve entegrasyon testlerini çalıştır
python -m unittest discover -s ib_tests -p "ib_*test*.py"

:: Yalnızca CLI dönüştürme test paketini (Faz 1-6) çalıştır
python -m unittest ib_tests.ib_test_cli_convert_phase1 ib_tests.ib_test_cli_convert_phase2 ib_tests.ib_test_cli_convert_phase3 ib_tests.ib_test_cli_convert_phase4 ib_tests.ib_test_cli_convert_phase5 ib_tests.ib_test_cli_convert_phase6
```

---

## 📄 Lisans ve Üçüncü Taraf Atıflar

Bu proje **GNU Affero General Public License v3.0 (AGPL-3.0)** lisansı altında ücretsiz ve açık kaynak olarak sunulmaktadır. Lisansın tam metni için [LICENSE](LICENSE) dosyasına bakınız.

> Telif Hakkı © 2026 **Dr. Mustafa Afyonluoğlu**

### Üçüncü Taraf Kütüphaneler
- **PyMuPDF / MuPDF** — Artifex Software, Inc. (**AGPL-3.0**): Yerleşik PDF görüntüleme, metin çıkarma ve sayfa işleme motoru.
- **CustomTkinter** — Tom Schimansky (**MIT**)
- **Pillow (PIL)** — Jeffrey A. Clark ve katkıcılar (**MIT-CMU**)
- **pywin32** — Mark Hammond ve katkıcılar (**PSF**)
