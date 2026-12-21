<div align="center">

# 📱 MTP Cihaz Dosya Gezgini, Akıllı Yedekleme ve Sürüm Takip Yöneticisi

**Windows için Android (MTP), USB Bellek ve Yerel Disk Odaklı Akıllı Artımlı & Kural Bazlı Toplu Yedekleme, Donanım Tabanlı USB Kilidi, Gelişmiş Arama (`.docx` + `.zip` + İçerik), Dosya Versiyonlama (`_ib_versions` & `_deleted`), 3 Sekmeli Zaman Makinesi Geri Dönüş, Oturum Markdown Notları, Dahili Python / Markdown / JSON Editörleri, Zengin Word (`.docx`) Okuyucu & Karşılaştırma ve Analitik Raporlama Platformu**

![Version](https://img.shields.io/badge/Version-v2.2.0-0D47A1?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![UI](https://img.shields.io/badge/UI-CustomTkinter%20%7C%206%20Themes-1F538D?style=for-the-badge)
![Search](https://img.shields.io/badge/Search-Advanced%20(DOCX%20%2B%20ZIP)-00838F?style=for-the-badge)
![Versioning](https://img.shields.io/badge/Versioning-_ib__versions%20%2B%20_deleted-6A1B9A?style=for-the-badge)
![Editors](https://img.shields.io/badge/Editors-Python%20%7C%20Markdown%20%7C%20JSON%20%7C%20DOCX-2E7D32?style=for-the-badge)
![Database](https://img.shields.io/badge/Database-SQLite3%20v9-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Architecture](https://img.shields.io/badge/Modules-228%20Modular%20Files-00695C?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-60%20Test%20Modules-1565C0?style=for-the-badge)

[Kurulum](#-kurulum-ve-çalıştırma) • [Öne Çıkan Özellikler](#-öne-çıkan-özellikler) • [Profil & Analiz](#-adım-adım-kullanım-kılavuzu) • [Gelişmiş Arama](#-gelişmiş-arama-dosya-i̇çerik-word-docx-ve-zip-arama) • [Versiyonlama & Geri Dönüş](#-dosya-versiyonlama-_ib_versions-ve-geri-dönüş-zaman-makinesi) • [Ön İzleme, Editörler & Word](#-hızlı-ön-izleme-python-markdown-json--word-okuyucu) • [Raporlama](#-6-sekmeli-sqlite-raporlama-merkezi) • [Mimari](#-mimari-ve-proje-yapısı)

<br/>

<img src="screenshots/01_main_screen.png" alt="Mobile Explorer & Intelligent Backup Ana Ekran" width="96%" />

</div>

---

## 🎯 Proje Hakkında

**MTP Cihaz Dosya Gezgini & Intelligent Backup (v2.2.0)**; Windows'un yerleşik Shell COM (`Shell.Application`) ve donanım kimliği altyapısını kullanarak Android telefon/tabletlerin (`[MTP]`), çıkarılabilir USB belleklerin (`[USB]`) ve yerel sabit disklerin (`[DISK]`) klasör hiyerarşisini tek bir modern, **6 temalı** masaüstü arayüzünde birleştiren kapsamlı bir veri koruma ve dosya yönetimi platformudur.

Uygulama; **donanım seri numaralı USB kilidi ve çoklu USB yönetimi**, **kural bazlı ve çoklu profil toplu yedekleme**, **`_deleted` ayrımlı akıllı kotalı dosya versiyonlama (`_ib_versions`)**, **Gelişmiş Arama (`Ctrl+Shift+F`: mantıksal maskeler, `.docx` + `.zip` + metin içi arama, Feed to Listbox)**, **çevrimdışı sürüm kataloğu ve Markdown oturum notları**, **proje filtreli etki önizlemeli geri dönüş (Dry-Run)**, **yan yana/birleşik/görsel/zengin Word (`.docx`) sürüm karşılaştırma + çevrimdışı HTML raporu + Microsoft Word Track Changes**, **ortak sağ kenar ön izleme (`.zip` & `.docx` dahil)**, **dahili Python Editör & Çalıştırıcı (`F12` Tanıma Git)**, **7 menülü Canlı Bölünmüş Önizlemeli Markdown Editör**, **4 görünümlü JSON/JSONL IDE** ve **Salt-Okunur Word Belge Okuyucu** yeteneklerini harici sunucu gerektirmeden tek noktada sunar.

> [!NOTE]
> Harici ağır veritabanı veya sunucu bağımlılıkları olmadan **CustomTkinter**, **Tkinter**, **Pillow (PIL)**, **SQLite3** ve **Windows yerleşik COM/WMI API'leri** (`pywin32`) üzerine kurulmuştur. Tüm ayarlar, profiller, benzersiz adlandırılmış kurallar, merkezi USB donanım havuzu (`usb_devices`) ve kural USB bağlamaları, arama geçmişi/şablonları, yer imleri, açık sekmeler, tema tercihleri, yedekleme oturumları, oturum Markdown notları ve dosya versiyon geçmişi (`ib_backup_data.db`, **SQLite Şema v9**) içinde kalıcı olarak saklanır.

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
Uygulama arayüzsüz (headless) komut satırı parametrelerini ve izole birim/entegrasyon test paketini destekler:

```bat
:: Sürüm bilgisini görüntüle
python intelligent_backup_main.py --version

:: Bir profili yalnızca analiz (dry-run) veya gerçek kopyalama ile çalıştır
python intelligent_backup_main.py --run-profile "Profil Adı" --dry-run
python intelligent_backup_main.py --run-profile "Profil Adı"

:: İsteğe bağlı özel SQLite veritabanı yolu ile çalıştır
python intelligent_backup_main.py --run-profile "Profil Adı" --db "D:\ozel_yedek.db"

:: Tüm izole birim ve entegrasyon testlerini çalıştır
python -m unittest discover -s ib_tests -p "ib_*test*.py"
```

> [!TIP]
> **Android Telefon Bağlantısı İçin:** Telefonunuzu USB kablosuyla bilgisayara bağladıktan sonra telefon ekran kilidini açın ve USB bildiriminden **"Dosya Aktarımı (MTP)"** modunu seçin. Ardından programın sol üst köşesindeki **`🔄 Yenile`** düğmesine tıklayın. *(Aktif çalıştığınız disk/USB bağlı kalmaya devam ettiği sürece **`🔄 Yenile`** açık klasörünüzü ve tablolarınızı sıfırlamadan yalnızca cihaz listesini günceller.)*

---

## ✨ Öne Çıkan Özellikler

| Modül / Alan | Sağlanan Yetenekler |
|---|---|
| **🔌 Çoklu Kaynak Gezgini & 6 Tema** | `[MTP]` telefonlar, `[USB]` bellekler ve `[DISK]` yerel sürücüler arasında anında geçiş; **6 hazır tema** (*Koyu, Açık, Solarized Light, Gruvbox, Forest, Rosé Pine*), `Genel/Görünüm/Araçlar/Editörler/Yardım` temiz üst menüsü, `F5` klasör yenileme, açık klasörü koruyan `🔄 Yenile`, tıklanabilir Breadcrumb yol çubuğu, `Ctrl+F` hızlı klasör içi filtreleme, `Ctrl+V` ile panodaki yola atlama, 4 renkli satır vurgusu (`.py` yeşil, `.md` turkuaz, `.json` sarı, `.docx` lila), çift tıkla salt-okunur okuyucu ve sağ tık dosya işlemleri (`Düzenle`, `MD Düzenle`/`MD Göster`, `JSON Düzenle`, `Göster (Word Okuyucu)`, kopyala, taşı, yeniden adlandır, sil, ZIP sıkıştır). |
| **📑 Kalıcı Sekmeli Gezinti & Yer İmleri** | `Ctrl+T` / `Ctrl+W` ile çoklu sekme; her sekmede bağımsız cihaz, yol, filtre ve gezinme geçmişi. Takılı olmayan USB/MTP cihazlar için çevrimdışı uyarı katmanı ve cihaz takıldığında otomatik kurtarma. Sık kullanılan klasörleri özel renk ve adla üst çubuğa sabitleme. |
| **🧠 4 Sekmeli Profil, USB Kilidi & Maske Listesi** | Her kural için **zorunlu ve profil içinde benzersiz `🏷️ Kural Adı`**, **donanım seri numaralı USB kilidi ve çoklu USB yönetimi (`🔌 USB Yönet` / `🔒 Şimdi Bağla`)**, **`📋 Liste` Dosya/Maske Listesi Düzenleyici**, gezgin ve arama sonuçlarından **`Seçilen Dosyaları Profile Ekle`**, geçerli kaynak/hedef olmadan otomatik pasif kalan **`🧪 Kuralı Test Et`**, atomik profil adı değiştirme, `Include`/`Exclude` maskeleri, boyut/tarih/gizli klasör filtreleri, dinamik hedef şablonları (`{USB_NAME}`, `{USB_SERIAL}` dahil), Python kural editörü, `_deleted` destekli 4. sekme, JSON içe/dışa aktarım ve `📋 Profili Kopyala`. |
| **🔎 Gelişmiş Arama (`Ctrl+Shift+F`)** | Çoklu klasör/disk/USB kapsamı; mantıksal maskeler (`AND`/`OR`/`NOT` + Türkçe duyarsızlığı + Regex), **Boyut, Tarih & Öznitelik** filtreleri, **Dosya İçi Metin, Word (`.docx`) & `.zip` İçi Arama**, hazır ve kalıcı **Şablonlar**, ortak zengin ön izleme (`.docx`/`.zip`/JSON/MD/Python dahil) + çift tıkla eşleşen satıra atlama, **`Listeye Aktar`** (ana pencerede sanal `Arama (N)` sekmesi), **`Kopyaları Bul`**, **`Seçilen Dosyaları Profile Ekle`** ve toplu dosya işlemleri (*Tek Klasöre Topla*, *Klasör Yapısını Koruyarak Kopyala*, *Geri Dönüşüm*, *ZIP*). |
| **🔍 Akıllı Analiz, Kural Bazlı & Toplu Yedekleme** | Artımlı karşılaştırma (`NEW`/`UPDATED`/`SKIPPED`/`EXCLUDED`/`DELETED`), tıklanabilir rozetlerde checkbox seçimi, dahili ön izleme, Python & Word (`.docx`) fark özeti + sağ tık `🔍 Değişenler` (**Yan Yana / Birleşik / Görseller / HTML Raporu / Microsoft Word Karşılaştırma**); **`🔍 Analiz Et` sağ tık menüsüyle** aktif profil için **`🎯 Kural Bazında Analiz Yap...`** veya tüm profiller için **5 sütunlu, üç durumlu (tam/kısmi/boş) kural seçimli `📦 Toplu Analiz...`**, kural detaylı **`📊 Toplu Analiz Sonuç Özeti`**, tek pencerede **`🚀 Toplu Yedek`** + **`📊 Toplu Yedekleme Sonuç Özeti`** ve **`📝 Yedek için Açıklama Hazırla`**. |
| **⏪ 3 Sekmeli Versiyonlama & Geri Dönüş (Zaman Makinesi)** | Değişen dosyaları `_ib_versions\<Profil>\<Tarih>_S<id>` altında, kaynakta silinen dosyaları ise ayrı `_ib_versions\<Profil>\_deleted\<Tarih>_S<id>` altında koruma; **1. Dosya Bazlı Versiyon Geçmişi**, **2. Profil Yedekleme Tarih & Saatleri** (*parlak yeşil ilk-satır açıklama bandı, çift tıklamayla MD ön izleme, sağ tık açıklama düzenleme, hedef kapsam seçenekli Tam Ayna, Değişen/Silinenler, Oturumda Arşivlenenler ve Python satır farkı renkli Oturumda İşlenenler*), **3. Versiyon Depolama Yöneticisi**, **Kök Klasör / Proje Seçimli Etki Önizleme (Restore Dry-Run)** ve **üst pencereye hizalı Yan Yana / Birleşik / Görsel / Zengin Word (`.docx`) & Korumalı Editör Diff**. |
| **🐍 Dahili Python Editör & İzole Çalıştırıcı** | Ana tablodan, aramadan veya **`Editörler → Python Editör`** menüsünden açılan tam kapsamlı editör: Salt-Okunur / Düzenleme modu (`Ctrl+E`), `F5` **Temp Run** / `Save & Run`, `F9` seçili kod çalıştırma, etkileşimli `stdin`, tıklanabilir Traceback, canlı AST sözdizimi & tanımsız isim kontrolü (`F7`), AST Outline (`Ctrl+Shift+O`), **`F12` / `Ctrl+Tık` Çoklu Modül/Mixin Tanıma Git**, Otomatik Tamamlama (`Ctrl+Space`), Word/Yazdırma biçimli kopyala (`Ctrl+Shift+C`), `Alt+G` / `Ctrl+Alt+G` kalıcı dikey satır kılavuzu, Canlı Disk Farkı (`Ctrl+Shift+D`), `.bak` kaydı ve `F1` (`ib_edit_yardim.html`). |
| **📘 Dahili Markdown Editör & Canlı Bölünmüş Önizleme** | 7 menülü tam kapsamlı MD IDE (`Editörler → Markdown (MD) Editör`): Ön izleme / Düzenleme geçişi (`Ctrl+E`), **Canlı Bölünmüş Önizleme (`Ctrl+Shift+P`)**, ham MD sözdizimi vurgulama (backtick içi korumalı), satır numaraları (`Gutter`), sol İçindekiler (`Ctrl+Shift+O`), Bul & Değiştir (Regex), GitHub uyarı kutuları, görev listeleri (`Ctrl+Shift+X`), Word/Yazdırma biçimli kopyala (`Ctrl+Shift+C`), tablo/bağlantı/görsel/dipnot/emoji/rozet sihirbazları, tablo hizalama, şablonlar, HTML dışa aktarım, belge istatistikleri, DB & dosya kaydı ve `F1` kopya kağıdı. |
| **🧾 Dahili JSON / JSONL Görüntüleyici & Editör** | Harici kütüphane gerektirmeyen tam kapsamlı JSON IDE (`Editörler → JSON Editör`): **4 Görünüm Modu** (*◫ Bölünmüş Ağaç+Kod, 🌳 Tembel/Lazy Ağaç, 📝 Renkli Ham Kod, 📊 Sıralanabilir Tablo*), tıklanabilir **Breadcrumb & JSONPath**, canlı sözdizimi & tekrarlanan anahtar denetimi, **🩹 Hızlı JSON Onarım**, `🎯` JSONPath/anahtar filtresi, kapsam filtreli Bul/Değiştir (`Tümü`/`Anahtarlar`/`Değerler`), ağaçtan tip-güvenli düğüm ekle/düzenle/sil, `CSV`/`Minify`/`Python dict` dışa aktarma, **`.jsonl`/`.ndjson`** desteği, Canlı Disk Farkı (`Ctrl+Shift+D`), `.bak` kaydı, Sürüm Karşılaştırma (`Ctrl+Shift+V`) ve `F1` (`ib_json_yardim.html`). |
| **📄 Zengin Word (`.docx`) Okuyucu & Fark Raporu** | Ana tablo veya ön izlemeden açılan **7 menülü Salt-Okunur Word Okuyucu**: A4/Akışkan düzen, 3 okuma teması (*Beyaz Kağıt, Sepya, Gece*), `F10` Odak / `F11` Tam Ekran, görsel sayfa ayırıcıları, son konum hatırlama, `Ctrl+B`/`F2` yer imleri, `Ctrl+G` Hızlı Atla, 4 sekmeli sürüklenebilir sol panel (*Başlıklar+Scroll-Spy, Tablolar, Görseller, Notlar*), `Aa`/`\b`/`.*`/Türkçe/kapsam araması + sonuç çekmecesi, `%50–%300` zoom, Görsel Lightbox + toplu medya çıkarma, tablo TSV/MD/CSV aktarımı, tıklanabilir köprü & dipnot/sonnotlar, `Ctrl+Shift+C` (`CF_HTML`) biçimli kopyala, Base64 HTML / `.md` dışa aktarma, `Ctrl+P` yazdırma, Track Changes inceleme, Teknik Denetçi, pencere içi `🕒 X Yedek Sürüm` karşılaştırma ve `F5`/`FocusIn` yenileme; analiz/geri dönüşte ise **Yan Yana / Birleşik / Gömülü Görseller** diff, çevrimdışı **HTML Raporu** ve **Microsoft Word Track Changes** COM karşılaştırması. |
| **🛡️ Güvenlik, Dayanıklılık & Raporlama** | Python kuralları için **AST sandbox**, Windows uzun yol (`MAX_PATH`) & symlink/junction döngü koruması, ~%5 paylı disk alanı denetimi, sürücü kopmasında erken durma, **SQLite Şema v9** (`WAL` + ifade indeksleri + otomatik `.bak` migrasyon yedeği + `usb_devices` + `search_history`/`search_presets`), `AUDIT` işlem günlükleri (`ib_app.log`), SHA-256 çift dosya tespiti, **6 sekmeli SQLite analitik raporları** (HTML/CSV dışa aktarım) ve 3 etkileşimli HTML yardım portalı (`ib_detay_yardim.html`, `ib_edit_yardim.html`, `ib_json_yardim.html`). |

---

## 📖 Adım Adım Kullanım Kılavuzu

### 1️⃣ Cihaz Seçimi ve Dosya Gezgini Kullanımı
1. **Cihaz Seçin:** Üst çubuğun solundaki **`📱 Cihaz Seçin`** açılır listesinden telefonunuzu (`[MTP]`), USB belleğinizi (`[USB]`) veya yerel diskinizi (`[DISK]`) seçin.
2. **Klasörlerde Gezinin:** Sol klasör ağacından bir klasöre tıkladığınızda sağ tabloda içindeki dosya ve klasörler boyut, tür ve tarihleriyle listelenir. Python (`.py`) dosyaları parlak yeşil, Markdown (`.md`) dosyaları turkuaz, JSON (`.json` / `.jsonl`) dosyaları sarı ve Word (`.docx`) dosyaları lila renkle ayırt edilir. `.py`, `.md` ve `.json` dosyalarına çift tıkladığınızda yerleşik salt-okunur okuyucuda açılır; sağ tık menüsü (`Düzenle`, `MD Düzenle`/`MD Göster`, `JSON Düzenle`, `Göster (Word Okuyucu)`) veya üstteki **`Editörler`** menüsü ile doğrudan düzenleme penceresine geçebilirsiniz.
3. **Hızlı Seçim ve Filtreleme:**
   * Sağ tablonun üstündeki **`🔎 Klasörde filtrele...`** (`Ctrl+F`) kutusuna yazarak anlık filtreleme yapabilirsiniz (`Esc` temizler).
   * Tablodaki **İsim, Tür, Boyut veya Tarih sütun başlığına sağ tıklayarak** maskeli seçim penceresini açabilir (Örn: `*.jpg; *.mp4` veya `2026-11*`) ve uyan dosyaları tek seferde seçebilirsiniz.
   * **`Görünüm → Tema`** menüsünden 6 farklı hazır tema arasında canlı geçiş yapabilirsiniz.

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

---

## 🔎 Gelişmiş Arama (Dosya, İçerik, Word `.docx` ve `.zip` Arama)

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
  3. **Dosya İçi Metin & ZIP:** Metin/kod dosyalarının yanı sıra **`.docx`** (paragraf, tablo, üst/alt bilgi) ve **`.zip`** arşivlerinin içindeki dosyalarda mantıksal (`(önceki OR sonraki) AND NOT taslak`), `Regex`, `Tam Kelime` ve ters (`İÇERMEYENLER`) arama; sağ ön izlemede eşleşen satıra/paragrafa çift tıklayarak doğrudan o satıra gitme.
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

---

## 👁️ Hızlı Ön İzleme, Python, Markdown, JSON & Word Okuyucu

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
</table>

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
* **📤 Dışa Aktarma, Revizyonlar, Denetçi & Yedek Sürümler:** **`Ctrl+Shift+C`** (`CF_HTML`) biçimli kopyalama, çevrimdışı Base64 **HTML** ve **Markdown (`.md`)** dışa aktarma, **`Ctrl+P`** yazdırma, **Track Changes** (*Temiz Görünüm ↔ Revizyonları Göster*), **Belge Özellikleri ve Teknik Denetçi** (OOXML meta, SHA-256, OLE/makro, font eşleştirme), **`🕒 X Yedek Sürüm`** rozetiyle pencere içi sürüm karşılaştırma ve Word'de düzenleyip dönünce **`FocusIn` / `F5`** yenileme uyarısı.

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
    <td align="center" width="33%"><img src="screenshots/06_dir_props3.png" width="100%" alt="Alt Klasör Analizi" /><br/><b>Alt Klasör Dağılımı</b></td>
    <td align="center" width="33%"><img src="screenshots/06_dir_props4.png" width="100%" alt="Dağılım Grafikleri" /><br/><b>Görsel Dağılım Grafikleri</b></td>
    <td align="center" width="33%"><img src="screenshots/06_dir_props5.png" width="100%" alt="Çift Dosya Tespiti" /><br/><b>SHA-256 Çift Dosya Tespiti</b></td>
  </tr>
</table>
</details>

---

## 📈 6 Sekmeli SQLite Raporlama Merkezi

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

## ⌨️ Klavye Kısayolları ve Hızlı Yardım

Uygulama içindeyken **`Yardım → Detay Yardım`** ile **`ib_detay_yardim.html`** kılavuzunu, Python Editör içindeyken **`F1`** ile **`ib_edit_yardim.html`** editör kılavuzunu, JSON Editör içindeyken **`F1`** ile **`ib_json_yardim.html`** rehberini, Markdown Editör içindeyken **`F1`** ile **Markdown Sözdizimi Kopya Kağıdı**nı açabilirsiniz.

| Kısayol / Etkileşim | Kapsam | İşlev |
|---|---|---|
| `F1` | Ana Pencere / Python / MD / JSON / Word Okuyucu | Kısayollar rehberi / `ib_edit_yardim.html` / MD Kopya Kağıdı / `ib_json_yardim.html` / Word kısayolları |
| `F5` | Ana Pencere / Python / MD / Word Okuyucu | Klasörü yeniler / Betiği çalıştırır (`Temp Run`) / Tarih-saat ekler / Word belgesini diskten yeniler |
| `Shift + F5` / `F9` | Python Editör | Çalışan betiği durdurur / Seçili kod bloğunu veya aktif satırı çalıştırır |
| `F7` | Python & JSON Editör | Etkileşimli AST sözdizimi denetimi / JSON sözdizimi ve tekrarlanan anahtar doğrulaması |
| `F12` / `Ctrl + Sol Tık` | Python Editör | İmleç/fare altındaki sembolün (proje içi Mixin/MRO dahil) tanımına gider |
| `Ctrl + Q` | Ana Pencere | Sağ Hızlı Ön İzleme bölmesini açar / kapatır |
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

Uygulama, sürdürülebilirlik ve okunabilirlik için **mantıksal paketlere ayrılmış 228 modüler Python dosyası** (60 test modülünde izole birim/entegrasyon testleri ve ortak test yardımcısı dahil) ile 3 etkileşimli HTML yardım portalından oluşan bir **Paket + Mixin + Servis** mimarisi kullanır:


<summary>📁 Modüler Paket ve Dosya Yapısını Görüntüle (228 Modül)</summary>

```text
Intelligent Backup/
├── intelligent_backup_main.py        # Ana giriş noktası, MobileFileExplorer sınıfı, bağlam menüleri, analiz ve kopyalama
├── ib_backup_data.db                 # SQLite3 (Şema v9) kalıcı ayar, profil, USB havuzu, arama, oturum/not ve versiyon veritabanı
├── requirements.txt                  # Sabitlenmiş bağımlılık sürümleri (customtkinter, Pillow, pywin32)
├── pyproject.toml                    # ruff ve mypy statik analiz yapılandırması
├── ib_detay_yardim.html              # Tarayıcıda açılan etkileşimli, ekran görüntülü ve aramalı Detay Yardım portalı
├── ib_edit_yardim.html               # Python Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_json_yardim.html               # JSON / JSONL Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_method_info.md                 # Proje mimari, şema ve metot dokümantasyonu
├── ib_core/                          # Çekirdek yedekleme, arama, Word (.docx) ayrıştırma/fark/COM, USB, MTP ve güvenlik servisleri (35 modül)
│   ├── ib_backup_engine.py           # Include/Exclude maske filtreleme, rule_name damgalama ve analiz motoru
│   ├── ib_backup_filters.py          # Boyut, tarih aralığı ve gizli/sistem klasörü filtreleme yardımcıları
│   ├── ib_backup_scanner.py          # Özyinelemeli hızlı tarama (os.scandir), MTP/yerel gezinti ve görev üretimi
│   ├── ib_batch_engine.py            # Kural/profil bazlı hazırlık denetimi, USB çözümü ve toplu analiz kuyruğu
│   ├── ib_batch_prefs.py             # Toplu analiz sıra, seçim ve sütun genişliği tercih yöneticisi
│   ├── ib_cli_runner.py              # CLI başlatıcı (--version, --run-profile, --dry-run, --db)
│   ├── ib_copy_engine.py             # Yerel shutil.copy2 ve MTP CopyHere kopyalama motoru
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
│   ├── ib_duplicate_finder.py        # Boyut + kısmi/tam SHA-256 hash ile çift dosya tespit motoru
│   ├── ib_format_utils.py            # Boyut, süre ve tarih biçimlendirme yardımcıları
│   ├── ib_logger.py                  # Dönen dosya günlüğü (ib_app.log) ve AUDIT kayıtları
│   ├── ib_models.py                  # Tipli dataclass veri modelleri (ProfileRule, BackupProfile, CopySessionResult)
│   ├── ib_mtp_service.py             # Windows Shell COM/WMI (MTP) ve USB/DISK sürücü/dosya servisi
│   ├── ib_properties_export.py       # Klasör özellikleri CSV / HTML / TXT dışa aktarıcı
│   ├── ib_properties_scanner.py      # Özyinelemeli klasör istatistik tarayıcı
│   ├── ib_safety_utils.py            # Disk alanı, MAX_PATH, symlink/junction, Geri Dönüşüm Kutusu ve geçici dizin korumaları
│   ├── ib_src_content.py             # Dosya içi metin, Word (.docx) XML ve .zip içi arama ile çift dosya tarayıcı
│   ├── ib_src_content_query.py       # Mantıksal (AND/OR/NOT, parantez, tırnak) içerik arama sorgu ayrıştırıcısı
│   ├── ib_src_engine.py              # Gelişmiş Arama çekirdek tarama ve filtreleme motoru
│   ├── ib_src_mask_parser.py         # Çoklu maske, Türkçe duyarsızlık, tür grubu ve çakışma ayrıştırıcı
│   ├── ib_template_engine.py         # Dinamik hedef şablon motoru ({USB_NAME}/{USB_SERIAL}) ve AST sandbox'lı Python kural motoru
│   ├── ib_usb_identity.py            # Windows WMI/IOCTL olmadan USB donanım seri numarası ve birim GUID okuyucu
│   ├── ib_usb_resolver.py            # Kural bazlı tekli/çoklu USB eşleştirme ve harf değişimi çözümleyici
│   ├── ib_version_manager.py         # _ib_versions & _deleted arşivleme, kopyalayarak geri dönüş ve 4 katmanlı akıllı kota temizliği
│   └── ib_word_com_compare.py        # Geçici izole kopyalarla Microsoft Word Track Changes COM karşılaştırması
├── ib_db/                            # SQLite veritabanı ve sorgu katmanı (7 modül)
│   ├── ib_database.py                # SQLite3 bağlantı yönetimi (WAL, synchronous=NORMAL) ve şema v9 migrasyonu
│   ├── ib_db_profiles.py             # Profil kaydetme (rule_name), atomik profil ad değiştirme ve JSON içe/dışa aktarım
│   ├── ib_db_usb.py                  # Merkezi usb_devices havuzu ve kural USB bağlama sorguları
│   ├── ib_report_queries.py          # SQL GROUP BY tabanlı 6 sekmeli rapor sorguları
│   ├── ib_src_db.py                  # Gelişmiş Arama geçmişi, sık kullanılan klasörler ve şablonlar DB katmanı
│   ├── ib_version_queries.py         # Çevrimdışı profil/oturum/not/sürüm sorguları ve Tam Ayna hesaplama
│   └── ib_version_storage_queries.py # Depolama analizi sorguları ve Tam Ayna canlı hedef disk tamamlaması
├── ib_ui/                            # Grafik arayüz paketleri (106 modül)
│   ├── explorer/                     # Ana gezgin, sekmeler, yer imleri, 6 tema, ön izleme, USB/toplu aksiyonlar (13 modül)
│   │   ├── ib_batch_actions_mixin.py # Analiz Et sağ tık menüsü, kural bazlı/toplu analiz başlatma ve özet köprüsü
│   │   ├── ib_bookmarks_bar.py       # Kalıcı hızlı yer imleri çubuğu, sağ tık renk seçimi ve yeniden adlandırma
│   │   ├── ib_explorer_browser.py    # Cihaz yenileme, ağaç/tablo gezintisi, çift tık açma, F5 ve Ctrl+V yola git
│   │   ├── ib_explorer_tabs.py       # Ctrl+T / Ctrl+W çoklu sekme, sanal Arama (N) sekmesi ve çevrimdışı uyarı katmanı
│   │   ├── ib_file_compress_ops.py   # Seçili dosya ve klasörleri ZIP arşivine sıkıştırma işlemleri
│   │   ├── ib_file_operations.py     # Sağ tık yeniden adlandır, sil (Geri Dönüşüm Kutusu), kopyala ve taşı işlemleri
│   │   ├── ib_icons.py               # Ek kütüphanesiz RGBA PNG ikon üretici, önbellek ve Treeview başlık stili
│   │   ├── ib_preview_pane.py        # Ctrl+Q sürgülü sağ kenar Hızlı Ön İzleme bölmesi ve MTP geçici indirme
│   │   ├── ib_theme.py               # Uygulama sürüm bilgisi, 6 hazır tema paleti ve canlı tema geçiş motoru
│   │   ├── ib_ui_actions.py          # Profil seçimi, cihaz uyumluluk denetimi, sütun sıralama, maskeli seçim ve menü aksiyonları
│   │   ├── ib_ui_builder.py          # Ana pencere menü çubuğu, üst bar, gezgin panelleri, rozetler ve kısayol bağlamaları
│   │   ├── ib_usb_actions_mixin.py   # Profil/analiz/kopyalama öncesi USB donanım doğrulama ve çoklu USB seçim akışı
│   │   └── ib_window_utils.py        # Pencere konum eşitleme, tooltip, Debouncer, kalıcı font boyutu ve sütun genişlikleri
│   ├── dialogs/                      # Profil, USB yönetimi, maske listesi, kural testi ve toplu/canlı kopyalama (19 modül)
│   │   ├── ib_analysis_list_dialog.py# Yeni, Güncellenen, Atlanan, Filtrelenen, Silinen rozet detayları, ön izleme ve fark penceresi
│   │   ├── ib_batch_backup_dialog.py # 5 sütunlu, üç durumlu (tam/kısmi/boş) kural ve profil seçim penceresi
│   │   ├── ib_batch_summary_dialog.py# Profil ve kural detaylı Toplu Analiz Sonuç Özeti ağacı ve yedekleme başlatıcı
│   │   ├── ib_copy_batch_mixin.py    # CopyProgressDialog içinde sıralı Toplu Yedekleme ve Toplu Özet tablosu Mixin'i
│   │   ├── ib_copy_dialog.py         # Duraklat/İptal destekli canlı kopyalama ilerleme penceresi ve oturum notu butonu
│   │   ├── ib_mask_list_dialog.py    # Çoklu dosya adı/maske listesi arama, ekleme, sıralama ve tekilleştirme penceresi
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
│   │   ├── ib_shortcuts_dialog.py    # F1 Klavye Kısayolları ve Etkileşim Rehberi penceresi
│   │   ├── ib_template_help_dialog.py# Dinamik hedef şablon değişkenleri ({USB_NAME}, {YYYY} vb.) yardım penceresi
│   │   └── ib_usb_binding_dialog.py  # Kurala çoklu USB tanıtma/yönetme ve çoklu takılı USB seçim pencereleri
│   ├── restore/                      # 3 sekmeli Geri Dön, Etki Önizleme (Dry-Run) ve Metin/Görsel/Word Diff (11 modül)
│   │   ├── ib_restore_actions.py     # Geri Dön penceresinde oturum notu bağlam menüsü, dışa aktarma ve versiyon temizliği
│   │   ├── ib_restore_dialog.py      # 3 sekmeli Geri Dön & Dosya Versiyon Geçmişi (Zaman Makinesi) ana penceresi
│   │   ├── ib_restore_preview_dialog.py # Klasör/proje filtreli ve onay kutulu Etki Önizleme (Restore Dry-Run) penceresi
│   │   ├── ib_restore_tabs.py        # Dosya bazlı ve Tarih bazlı (yeşil not bandı, Tam Ayna) Geri Dön sekmeleri
│   │   ├── ib_version_diff_dialog.py # Metin/kod/ikili dosyalar için Yan Yana ve Birleşik sürüm karşılaştırma penceresi
│   │   ├── ib_version_diff_docx.py   # Word (.docx/.doc) sürümleri için fark sekmeleri, HTML raporu ve Word COM Mixin'i
│   │   ├── ib_version_diff_docx_rich.py # Karşılaştırma penceresi için beyaz kağıt zeminde zengin Word fark çizicisi
│   │   ├── ib_version_diff_docx_rich_styles.py # Zengin Word fark çizicisi için renk, filtre ve metin stil tanımları
│   │   ├── ib_version_diff_helpers.py# Arka plan Python/Word fark özeti hesaplayıcı ve tablo satır renk yardımcıları
│   │   ├── ib_version_diff_media.py  # Görsel dosyalar için yan yana ön izleme ve çözünürlük karşılaştırma Mixin'i
│   │   └── ib_version_storage_tab.py # 3. Sekme: Versiyon Depolama Yöneticisi ve tarih/kota bazlı toplu temizlik
│   ├── reports/                      # 6 sekmeli SQLite Raporlama Merkezi ve Klasör Özellikleri ekranları (6 modül)
│   │   ├── ib_properties_charts.py   # Klasör özellikleri dağılım ve uzantı grafikleri çizicisi
│   │   ├── ib_properties_dialog.py   # Klasör ve seçili öğeler için canlı taramalı Özellikler & Analiz penceresi
│   │   ├── ib_properties_tabs.py     # Özellikler penceresinin alt sekmeleri ve SHA-256 Çift Dosya tablosu
│   │   ├── ib_report_charts.py       # Raporlar için zaman çizelgesi, kategori dağılımı ve hız grafikleri
│   │   ├── ib_report_dialog.py       # 6 sekmeli SQLite Yedekleme Raporlama Merkezi ve HTML/CSV dışa aktarma
│   │   └── ib_report_tables.py       # Rapor sekmeleri için oturum geçmişi, akış matrisi ve en büyük dosya tabloları
│   ├── search/                       # Gelişmiş Arama penceresi, 4 filtre sekmesi, sonuçlar, ön izleme ve aksiyonlar (7 modül)
│   │   ├── ib_src_actions.py         # Arama sonuçları sağ tık menüsü, açma, kopyalama ve toplu dosya işlemleri Mixin'i
│   │   ├── ib_src_dialog.py          # Bağımsız (non-modal) Gelişmiş Arama penceresi ve arka plan tarama koordinatörü
│   │   ├── ib_src_extra_tabs.py      # 'Dosya İçi Metin & ZIP' ve 'Şablonlar' sekmeleri ile Disk/USB kapsam yardımcıları
│   │   ├── ib_src_feed_bridge.py     # Sonuçları Listeye Aktar (sanal sekme), Konuma Git ve Yerleşik Editör köprüsü
│   │   ├── ib_src_filters_panel.py   # Üst arama kartı ve katlanabilir sekmeli gelişmiş filtre paneli
│   │   ├── ib_src_preview_panel.py   # Gömülü Hızlı Ön İzleme ve çift tıkla eşleşen satıra atlama bölmesi
│   │   └── ib_src_results_panel.py   # Sıralanabilir sonuç tablosu, sonuç içi anlık süzgeç ve hızlı aksiyon çubuğu
│   └── viewers/                      # Markdown Editör, JSON/JSONL IDE, Word Okuyucu, ortak ön izleme ve yardımcılar (44 modül)
│       ├── ib_code_viewer_dialog.py  # Geriye dönük uyumluluk sarmalayıcısı (PyEditorDialog yönlendirmesi)
│       ├── ib_docx_bookmark_helpers.py # Word okuyucu geçici yer imleri ve son okuma konumu yardımcıları
│       ├── ib_docx_border_helpers.py # Word okuyucu, ön izleme ve diff için ortak yatay/dikey tablo kenarlık yardımcıları
│       ├── ib_docx_export_mixin.py   # Word okuyucu CF_HTML biçimli kopyalama, Base64 HTML/MD dışa aktarma ve Ctrl+P yazdırma Mixin'i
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
│       ├── ib_json_backup_mixin.py   # JSON Editör Canlı Disk Farkı, .bak kaydı, Sürüm Karşılaştırma, .jsonl ve F1 yardımı
│       ├── ib_json_code_mixin.py     # JSON Editör sözdizimi renkli ham kod alanı, viewport tarama ve canlı doğrulama
│       ├── ib_json_data_mixin.py     # JSON düğüm düzenleme, Hızlı Onarım, JSONPath filtresi, Tablo Görünümü ve CSV aktarımı
│       ├── ib_json_engine.py         # UI'dan bağımsız saf Python JSON/JSONL doğrulama, istatistik, biçimleme ve satır haritası
│       ├── ib_json_file_mixin.py     # JSON Editör atomik kayıt, hatalı JSON kayıt koruması ve dış değişiklik algılama
│       ├── ib_json_findbar_mixin.py  # JSON Editör Tümü/Anahtarlar/Değerler kapsam filtreli Bul & Değiştir çubuğu
│       ├── ib_json_toolbar_mixin.py  # JSON Editör üst menü çubuğu, komut çubuğu ve 6 gruplu ikon araç çubuğu
│       ├── ib_json_tree_mixin.py     # JSON Editör tembel yüklemeli (Lazy) ağaç, Bölünmüş Mod ve tıklanabilir Breadcrumb
│       ├── ib_json_viewer_dialog.py  # 4 görünümlü JSON / JSONL Görüntüleyici & Editör ana penceresi
│       ├── ib_markdown_editor_mixin.py # Markdown Editör dosya/DB kaydı, Dirty State ve bağlam koruması Mixin'i
│       ├── ib_markdown_renderer.py   # Tablo, kod bloğu, uyarı kutusu, görev listesi, dipnot ve görselli Markdown işleyici
│       ├── ib_markdown_viewer_dialog.py # 7 menülü Markdown Görüntüleyici / Editör ana penceresi
│       ├── ib_md_insert_mixin.py     # Uyarı kutusu, görev listesi, dil seçimli kod bloğu, tablo/bağlantı/görsel/dipnot/rozet ekleme
│       ├── ib_md_menu_mixin.py       # Markdown Editör 7 üst menü, yeni/aç ve yedek oturum notları açıcı Mixin
│       ├── ib_md_ops_mixin.py        # Bul & Değiştir (Regex), satır işlemleri, akıllı Enter/Tab ve biçim temizleme Mixin'i
│       ├── ib_md_productivity.py     # Tablo hizalama, numaralı liste sıralama, otomatik TOC, şablonlar ve HTML dışa aktarım
│       ├── ib_md_toolbar_mixin.py    # Markdown Editör başlık özeti, durum çubuğu ve 24 düğmeli biçimlendirme araç çubuğu
│       ├── ib_md_tools_mixin.py      # Ham MD sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme
│       ├── ib_preview_helpers.py     # Ortak ön izleme sabitleri, ZIP arşiv inceleme ve metin içi arama vurgulama yardımcıları
│       ├── ib_preview_renderer.py    # Ana ekran, Analiz ve Gelişmiş Arama için ortak içerik ön izleme çizim motoru
│       ├── ib_rich_clipboard.py      # Word / Yazdırma (Açık Sayfa) uyumlu CF_HTML zengin pano dışa aktarım motoru
│       └── ib_viewer_common.py       # Editör ve okuyucular için ortak ViewerBaseMixin ve metin içi arama yardımcıları
├── ib_editor/                        # Dahili Python Editör & İzole Çalıştırıcı paketi (17 modül)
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
└── ib_tests/                         # İzole birim ve entegrasyon test paketi (60 dosya: ib_*test*.py + __init__.py)
    ├── ib_test_helpers.py            # Ortak Tkinter kök temizliği ve bekleme yardımcıları
    ├── ib_test_suite.py              # Temel veritabanı, analiz, kopyalama, raporlama ve gezgin testleri
    ├── ib_test_profile_rename.py     # Atomik profil yeniden adlandırma, çakışma engeli ve şablon uyarı testleri
    ├── ib_profile_mask_list_test.py  # Çoklu maske liste yöneticisi ve seçilenleri profile ekleme köprüsü testleri
    ├── ib_test_rule_name_batch.py    # Şema rule_name, Kuralı Test Et, kural bazlı toplu/tekil analiz ve özet testleri
    ├── ib_test_batch_backup.py       # Toplu analiz, beklemeli/otomatik toplu yedekleme ve hata izolasyonu testleri
    ├── ib_test_usb_identity.py       # USB donanım seri numarası, birim GUID ve harf değişimi testleri
    ├── ib_test_usb_db.py             # SQLite USB donanım bağlama (usb_devices) kalıcılık testleri
    ├── ib_test_usb_execution.py      # Çoklu USB politikası (ask/all/first) ve CLI/analiz USB doğrulama testleri
    ├── ib_test_usb_ui.py             # USB yönetim penceresi (UsbBindingDialog) ve profil USB arayüz testleri
    ├── ib_src_test_suite.py          # Gelişmiş Arama çekirdek motoru, mantıksal maskeler ve .docx/.zip arama testleri
    ├── ib_src_test_phase2.py         # Gelişmiş Arama Faz 2 (içerik sorgu ayrıştırıcı, öznitelik ve DB geçmişi) testleri
    ├── ib_src_test_conflicts.py      # Gelişmiş Arama maske ve tür grubu çakışma/uyum testleri
    ├── ib_test_feed_preview.py       # Arama sonuçlarını Listeye Aktar (sanal sekme) ve arama ön izleme testleri
    ├── ib_test_unified_preview.py    # Ortak ön izleme motoru (ZIP, Word, JSON, MD, Python) tutarlılık testleri
    ├── ib_test_docx_viewer.py        # Zengin Word (.docx) okuyucu, zoom, font kalıcılığı ve TOC testleri
    ├── ib_test_docx_rich_viewer.py   # Word kenarlık, tablo, gömülü görsel ve parçalı çizim testleri
    ├── ib_test_docx_diff.py          # Word (.docx) yapısal diff özeti ve karşılaştırma testleri
    ├── ib_test_docx_rich_diff.py     # Zengin Word yan yana/birleşik/görsel ve HTML fark raporu testleri
    ├── ib_test_docx_phase3.py        # Analiz Word farkı ve Microsoft Word COM karşılaştırma testleri
    ├── ib_test_json_editor.py        # JSON / JSONL görüntüleyici, ağaç, tablo, onarım ve doğrulama testleri
    ├── ib_test_arch.py               # Mimari, tema, CLI, profil JSON ve kilit/doğrulama testleri
    ├── ib_test_security.py           # AST sandbox, yol güvenliği, disk alanı, SQLite bütünlüğü ve koruma testleri
    ├── ib_test_func_fixes.py         # Fonksiyonel düzeltmeler, performans ve mimari regresyon testleri
    ├── ib_test_type_sort.py          # Sağ tablo dosya türü ve sütun sıralama testleri
    ├── ib_test_properties_files.py   # Klasör özellikleri tarama ve dışa aktarım testleri
    ├── ib_test_ui_actions.py         # Ana pencere eylemleri, kısayollar ve gezinti testleri
    ├── ib_test_version_deleted.py    # _deleted alt klasörü, ayrı saklama süresi ve 4 katmanlı akıllı kota testleri
    ├── ib_restore_diff_test.py       # Tam Ayna canlı tamamlama, Etki Önizleme proje filtresi, diff ve runner testleri
    ├── ib_rich_clipboard_test.py     # Zengin pano kopyalama yardımcıları testleri
    ├── ib_py_test_suite.py           # Python Editör temel düzenleme, konsol, AST Outline ve tamamlama testleri
    ├── ib_py_test_phase3.py          # Python Editör Faz 3 (Temp Run, kılavuz, biçimlendirici, Live Diff, yardım) testleri
    ├── ib_test_py_highlighter.py     # Python sözdizimi vurgulama testleri
    ├── ib_test_py_run_mode.py        # Python Editör çalıştırma modu testleri
    ├── ib_test_py_tabs_goto.py       # Python Editör çoklu sekme ve çok katmanlı Tanıma Git testleri
    ├── ib_test_py_toolbar.py         # Python Editör araç çubuğu ve akıllı Esc testleri
    ├── ib_test_markdown_editor.py    # Markdown Editör çekirdek, DB/dosya kaydı, tablo ve ham vurgu regresyon testleri
    ├── ib_test_md_phase1.py          # Markdown Editör Faz 1 (7 menü, Bul & Değiştir, akıllı Enter/biçim) testleri
    ├── ib_test_md_phase2.py          # Markdown Editör Faz 2 (sözdizimi vurgulama, Gutter, Canlı Split View) testleri
    ├── ib_test_md_phase3.py          # Markdown Editör Faz 3 (uyarı kutuları, görev listesi, tablo/görsel/dipnot/rozet) testleri
    └── ib_test_md_phase4.py          # Markdown Editör Faz 4 (tablo hizalama, TOC, şablonlar, HTML dışa aktarım, oturum notları) testleri
```


