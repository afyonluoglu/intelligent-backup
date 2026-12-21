# Intelligent Backup - Metot ve Mimari Dokümantasyonu

## 1. Mimari Genel Bakış

Intelligent Backup (v2.2.0); Android mobil cihazların (`[MTP]`), çıkarılabilir USB bellek/harici disklerin (`[USB]`) ve yerel sabit disk sürücülerinin (`[DISK]`) klasör hiyerarşisini 6 hazır renk teması ve PNG ikonlarla görüntüleyen, kalıcı sekmeli gezinti (sanal arama sekmesi dahil), hızlı yer imleri ve ortak sağ kenar ön izleme sunan; donanım seri numaralı USB kilidi/çoklu USB yönetimi, 4 sekmeli kural bazlı veya çoklu profil toplu yedekleme, `_ib_versions` & `_deleted` versiyonlama ve 3 sekmeli Zaman Makinesi geri dönüşü, `.docx` + `.zip` + metin içi Gelişmiş Arama, dahili Python / Markdown / JSON editörleri ve Salt-Okunur Word (`.docx`) okuyucu/fark karşılaştırması ile 6 sekmeli SQLite raporlama sağlayan modüler bir masaüstü uygulamasıdır.

* **Mimari Desen:** Paket + Servis + Mixin tabanlı modüler masaüstü GUI ve arayüzsüz CLI (`ib_cli_runner.py`) mimarisi.
  * Ana uygulama penceresi `MobileFileExplorer` (`intelligent_backup_main.py`); `MobileExplorerUIMixin` (`MobileExplorerBatchMixin`, `MobileExplorerActionsMixin`, `MobileExplorerUsbMixin`), `MobileExplorerBrowserMixin` ve `MobileExplorerFileOpsMixin` mixin sınıflarını birleştirir.
  * Kalıcı veri katmanı `BackupDatabase` (`ib_database.py`); `DatabaseProfilesMixin`, `DatabaseUsbMixin` ve `DatabaseSearchMixin` mixin'leri üzerinden tekil WAL bağlantılarıyla çalışır.
  * Editör ve okuyucular (`PyEditorDialog`, `MarkdownViewerDialog`, `JsonViewerDialog`, `DocxViewerDialog`, `RestoreVersionDialog`, `VersionDiffPreviewDialog`) ortak altyapı mixin'lerini (`ViewerBaseMixin`, `PreviewContentRenderer`, `DocxRichRenderer`, `VersionDiffDocxMixin`) paylaşır.
* **Kullanılan Kütüphaneler:** `customtkinter`, `tkinter` (`ttk`, `Menu`, `filedialog`, `messagebox`, `simpledialog`, `colorchooser`), `Pillow` (`PIL`), `pywin32` (`win32com.client`, `pythoncom`), `sqlite3`, `ast`, `tokenize`, `keyword`, `zipfile`, `xml.etree.ElementTree`, `threading`, `queue`, `subprocess`, `difflib`, `webbrowser`, `fnmatch`, `hashlib`, `zlib`, `struct`, `ctypes`, `winreg`, `re`, `json`.
* **Bileşenler Arası Veri Akışı ve Temel Yetenekler:**
  * **Çoklu Kaynak Gezgini & 6 Canlı Tema (`ib_mtp_service.py`, `ib_explorer_browser.py`, `ib_ui_builder.py`, `ib_theme.py`, `ib_icons.py`):** MTP telefonları, USB sürücüleri ve yerel diskleri otomatik algılar; üstte ikonlardan arındırılmış `Genel`, `Görünüm`, `Araçlar`, `Editörler` ve `Yardım` menülerini sunar. Sağ tabloda `.py` (yeşil), `.md` (turkuaz), `.json`/`.jsonl` (sarı) ve `.docx` (lila) satırlarını renklendirir; çift tıklandığında `.py`/`.md`/`.json` dosyalarını yerleşik editörde salt-okunur okuyucu modunda, diğer dosyaları güvenlik onaylı varsayılan uygulamada açar.
  * **Kalıcı Sekmeli Gezinti & Hızlı Yer İmleri (`ib_explorer_tabs.py`, `ib_bookmarks_bar.py`):** `Ctrl+T` / `Ctrl+W` ile çoklu klasör sekmesi ve Gelişmiş Arama'dan aktarılan sanal `Arama (N)` sekmesini yönetir; takılı olmayan USB/MTP cihazlar için çevrimdışı uyarı katmanı gösterir ve cihaz takıldığında otomatik kurtarır. Yer imleri çubuğunda sık kullanılan klasörler özel renk ve adla sabitlenir.
  * **Ortak Hızlı Ön İzleme Motoru (`ib_preview_pane.py`, `ib_preview_renderer.py`, `ib_preview_helpers.py`, `ib_src_preview_panel.py`):** Ana pencere sağ bölmesi (`Ctrl+Q`), Analiz Detay penceresi ve Gelişmiş Arama ön izlemesi tek ortak çizim motorunu kullanır. Görsel (Pillow/EXIF), Python (semantik vurgu + renk kutucukları), Markdown, otomatik biçimlendirilen JSON, beyaz kağıt zengin Word (`.docx`) ve çıkarmadan ZIP arşiv ön izlemesi sunar; MTP cihazlarda isteğe bağlı geçici ön izleme indirmesi yapar.
  * **4 Sekmeli Profil, Donanım Tabanlı USB Kilidi & Maske Listesi (`ib_profile_dialog.py`, `ib_profile_tabs.py`, `ib_profile_extra_tabs.py`, `ib_usb_identity.py`, `ib_usb_resolver.py`, `ib_usb_binding_dialog.py`, `ib_mask_list_dialog.py`, `ib_template_engine.py`):** Her kuralda profil içi benzersiz `rule_name` zorunludur. USB aygıtlarının donanım seri numarası ve bölüm bilgisi harf değişiminden bağımsız eşleştirilir; kural başına birden fazla USB bağlanıp `ask` / `all` / `first` politikaları seçilebilir. Çoklu dosya/maske listesi yöneticisi, kural testi, boyut/tarih/öznitelik filtreleri, `{USB_NAME}` / `{USB_SERIAL}` destekli dinamik hedef şablonları, AST sandbox'lı Python kural editörü, atomik profil yeniden adlandırma ve JSON içe/dışa aktarım desteklenir.
  * **Artımlı Analiz, Kural Bazlı & Toplu Yedekleme (`ib_backup_engine.py`, `ib_backup_scanner.py`, `ib_backup_filters.py`, `ib_batch_engine.py`, `ib_batch_backup_dialog.py`, `ib_analysis_list_dialog.py`, `ib_copy_engine.py`, `ib_copy_dialog.py`):** Dosyaları `NEW`, `UPDATED`, `SKIPPED`, `EXCLUDED` ve `DELETED` olarak sınıflandırır; `Analiz Et` sağ tık menüsüyle `Kural Bazında Analiz Yap...` ve çoklu profil `Toplu Analiz...` pencerelerini açar. Güncellenen Python ve Word (`.docx`) dosyalarında arka planda canlı satır/blok fark özeti ve sağ tık `Değişenler` önizlemesi sunar; kopyalama sırasında veya sonrasında oturuma Markdown açıklaması kaydedilebilir.
  * **Versiyonlama (`_ib_versions` & `_deleted`), Akıllı Kota & Zaman Makinesi (`ib_version_manager.py`, `ib_version_queries.py`, `ib_version_storage_queries.py`, `ib_restore_dialog.py`, `ib_restore_tabs.py`, `ib_restore_preview_dialog.py`, `ib_version_storage_tab.py`):** Güncellenen dosyaların eski hallerini tarih-saat damgalı klasörde, kaynakta silinenleri `_deleted` altında saklar ve 4 katmanlı öncelikli kota temizliği uygular. 3 sekmeli Geri Dön penceresinde çevrimdışı veritabanı kataloğu, parlak yeşil ilk-satır oturum notu bandı, canlı hedef disk tamamlamalı Tam Ayna ve proje filtreli Etki Önizleme (Restore Dry-Run) sunar.
  * **Zengin Sürüm Karşılaştırma & Microsoft Word COM (`ib_version_diff_dialog.py`, `ib_version_diff_docx.py`, `ib_version_diff_docx_rich.py`, `ib_docx_html_diff.py`, `ib_word_com_compare.py`):** Metin/kod/görsel farklarının yanı sıra Word (`.docx`/`.doc`) belgeleri için Yan Yana, Birleşik ve Gömülü Görseller sekmeleri, `Sadece Değişenler` ve `S/B Metin` modları, yazdırılabilir çevrimdışı HTML fark raporu ve kuruluysa Microsoft Word Track Changes COM karşılaştırması sağlar.
  * **Bağımsız Gelişmiş Arama (`ib_src_dialog.py`, `ib_src_filters_panel.py`, `ib_src_results_panel.py`, `ib_src_actions.py`, `ib_src_engine.py`, `ib_src_content.py`, `ib_src_content_query.py`, `ib_src_mask_parser.py`, `ib_src_feed_bridge.py`):** Çoklu klasör/diskte mantıksal (`AND`/`OR`/`NOT`), Türkçe duyarsız ve Regex maske araması; boyut/tarih/öznitelik filtreleri; düz metin, `.docx` ve `.zip` içi arama; kayıtlı şablonlar, `Listeye Aktar`, `Kopyaları Bul` ve toplu dosya işlemleri sunar.
  * **Dahili Editörler & Okuyucular (`ib_editor/`, `ib_ui/viewers/`):**
    * **Python Editör (`ib_py_editor_dialog.py` ve alt mixin'ler):** Çoklu sekme, Salt-Okunur/Düzenleme (`Ctrl+E`), `Temp Run` / `Save & Run` (`F5`), `F9` seçili kod, etkileşimli `stdin`, `.venv` keşfi, AST Outline (`Ctrl+Shift+O`), `F12`/`Ctrl+Sol Tık` çok katmanlı Mixin/MRO Tanıma Git (`ib_py_symbol_resolver.py`, `ib_py_module_graph.py`), otomatik tamamlama, dikey kılavuz (`Alt+G`), Canlı Disk Farkı, `.bak` kaydı ve `F1` (`ib_edit_yardim.html`).
    * **Markdown Editör (`ib_markdown_viewer_dialog.py` ve `ib_md_*`):** 7 menülü MD IDE; Canlı Bölünmüş Önizleme (`Ctrl+Shift+P`), satır numaraları, sözdizimi vurgulama, İçindekiler, uyarı kutuları, görev listesi, tablo hizalama, HTML dışa aktarım ve DB/dosya kaydı.
    * **JSON / JSONL Editör (`ib_json_viewer_dialog.py` ve `ib_json_*`):** Bölünmüş Ağaç+Kod, Lazy Ağaç, Renkli Ham Kod ve Sıralanabilir Tablo görünümleri; canlı doğrulama, tekrarlanan anahtar kontrolü, Hızlı Onarım, JSONPath filtresi, `CSV`/`Minify`/`dict` dışa aktarım ve `F1` (`ib_json_yardim.html`).
    * **Word (`.docx`) Okuyucu (`ib_docx_viewer_dialog.py`, `ib_docx_rich_parser.py`, `ib_docx_rich_renderer.py`):** Salt-okunur beyaz kağıt görünümü, başlık/tablo İçindekiler ağacı, arama, `%50–%300` yakınlaştırma ve kalıcı yazı boyutu.
  * **Klasör Özellikleri, Çift Dosya Tespiti, Raporlama & Güvenlik (`ib_properties_*.py`, `ib_duplicate_finder.py`, `ib_report_*.py`, `ib_safety_utils.py`, `ib_logger.py`):** SHA-256 çift dosya analizi, 6 sekmeli SQLite raporlama (HTML/CSV), `MAX_PATH`/symlink/disk alanı/atomik kopyalama korumaları ve dönen `ib_app.log` kaydı.

**Mevcut Modüler Paket ve Dosya Yapısı (179 Modül + 3 HTML Yardım Portalı):**


```text
Intelligent Backup/
├── intelligent_backup_main.py        # Ana giriş noktası, MobileFileExplorer sınıfı, bağlam menüleri, analiz ve kopyalama
├── ib_backup_data.db                 # SQLite3 (Şema v8) kalıcı ayar, profil, USB havuzu, arama, oturum/not ve versiyon veritabanı
├── requirements.txt                  # Sabitlenmiş bağımlılık sürümleri (customtkinter, Pillow, pywin32)
├── pyproject.toml                    # ruff ve mypy statik analiz yapılandırması
├── ib_detay_yardim.html              # Tarayıcıda açılan etkileşimli, ekran görüntülü ve aramalı Detay Yardım portalı
├── ib_edit_yardim.html               # Python Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_json_yardim.html               # JSON / JSONL Editör için F1 ile açılan özel kullanım ve kısayol kılavuzu
├── ib_method_info.md                 # Proje mimari, şema ve metot dokümantasyonu
├── ib_core/                          # Çekirdek yedekleme, arama, Word (.docx) ayrıştırma/fark/COM, USB, MTP ve güvenlik servisleri (30 modül)
│   ├── ib_backup_engine.py           # Include/Exclude maske filtreleme, rule_name damgalama ve analiz motoru
│   ├── ib_backup_filters.py          # Boyut, tarih aralığı ve gizli/sistem klasörü filtreleme yardımcıları
│   ├── ib_backup_scanner.py          # Özyinelemeli hızlı tarama (os.scandir), MTP/yerel gezinti ve görev üretimi
│   ├── ib_batch_engine.py            # Kural/profil bazlı hazırlık denetimi, USB çözümü ve toplu analiz kuyruğu
│   ├── ib_batch_prefs.py             # Toplu analiz sıra, seçim ve sütun genişliği tercih yöneticisi
│   ├── ib_cli_runner.py              # CLI başlatıcı (--version, --run-profile, --dry-run, --db)
│   ├── ib_copy_engine.py             # Yerel shutil.copy2 ve MTP CopyHere kopyalama motoru
│   ├── ib_docx_diff.py               # Word (.docx) metin/blok özet ve fark hesaplayıcı
│   ├── ib_docx_html_diff.py          # Word (.docx) için yazdırılabilir çevrimdışı HTML karşılaştırma raporu üreticisi
│   ├── ib_docx_parser.py             # Harici kütüphanesiz Word (.docx) XML ve gömülü medya ayrıştırıcı
│   ├── ib_docx_rich_diff.py          # Zengin biçim ve gömülü medya fark motoru
│   ├── ib_docx_rich_parser.py        # Paragraf, tablo, kenarlık, liste ve stil ayrıştırıcısı
│   ├── ib_docx_rich_styles.py        # Word tema renkleri, stil hiyerarşisi ve paragraf biçim çözümleyicisi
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
│   ├── ib_database.py                # SQLite3 bağlantı yönetimi (WAL, synchronous=NORMAL) ve şema v8 migrasyonu
│   ├── ib_db_profiles.py             # Profil kaydetme (rule_name), atomik profil ad değiştirme ve JSON içe/dışa aktarım
│   ├── ib_db_usb.py                  # Merkezi usb_devices havuzu ve kural USB bağlama sorguları
│   ├── ib_report_queries.py          # SQL GROUP BY tabanlı 6 sekmeli rapor sorguları
│   ├── ib_src_db.py                  # Gelişmiş Arama geçmişi, sık kullanılan klasörler ve şablonlar DB katmanı
│   ├── ib_version_queries.py         # Çevrimdışı profil/oturum/not/sürüm sorguları ve Tam Ayna hesaplama
│   └── ib_version_storage_queries.py # Depolama analizi sorguları ve Tam Ayna canlı hedef disk tamamlaması
├── ib_ui/                            # Grafik arayüz paketleri (83 modül)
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
│   └── viewers/                      # Markdown Editör, JSON/JSONL IDE, Word Okuyucu, ortak ön izleme ve yardımcılar (27 modül)
│       ├── ib_code_viewer_dialog.py  # Geriye dönük uyumluluk sarmalayıcısı (PyEditorDialog yönlendirmesi)
│       ├── ib_docx_border_helpers.py     # Word okuyucu, ön izleme ve diff için ortak yatay/dikey tablo kenarlık yardımcıları
│       ├── ib_docx_rich_extras_mixin.py  # DOCX zengin çizici için köprü, satır içi/hücre içi görsel ve belge sonu ek bölüm eklentileri
│       ├── ib_docx_rich_renderer.py      # Zengin Word (.docx) belgelerini beyaz kağıtta çizen parçalı çizici
│       ├── ib_docx_table_ops.py          # Çok sütunlu dinamik tablo hizalama ve tablo TSV / Markdown / CSV dışa aktarım eklentisi
│       ├── ib_docx_viewer_dialog.py  # Salt-okunur Word (.docx) Belge Okuyucu (%50-%300 zoom, arama ve İçindekiler)
│       ├── ib_docx_viewer_helpers.py # Word okuyucu düz metin toplama ve gezgin açma köprü fonksiyonları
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
└── ib_tests/                         # İzole birim ve entegrasyon test paketi (41 dosya)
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


## 2. Klavye Kısayolları ve Etkileşimler

| Etkileşim / Kısayol | Kapsam | İşlev |
|---|---|---|
| `F1` | Ana Pencere / Python / MD / JSON Editör | Kısayollar Rehberini / `ib_edit_yardim.html` / MD Kopya Kağıdını / `ib_json_yardim.html` açar. |
| `F5` | Ana Pencere / Python Editör / MD Editör | Aktif klasörü yeniler / Betiği çalıştırır / Tarih-saat damgası ekler. |
| `Shift + F5` / `F9` | Python Editör | Çalışan betiği durdurur / Seçili kod bloğunu veya aktif satırı çalıştırır. |
| `F7` | Python Editör / JSON Editör | Etkileşimli AST sözdizimi denetimi / JSON sözdizimi ve tekrarlanan anahtar doğrulaması yapar. |
| `F12` / `Ctrl + Sol Tık` | Python Editör | İmleç veya fare altındaki sembolün (proje içi Mixin/MRO dahil) tanımına gider. |
| `Ctrl + Q` / `👁️ Ön İzleme` | Ana Pencere | Sağ kenardaki yeniden boyutlandırılabilir Hızlı Ön İzleme bölmesini açar veya kapatır. |
| `Ctrl + F` | Ana Pencere / Editörler / Word Okuyucu | Hızlı klasör içi filtre kutusuna odaklanır / Belge içi arama çubuğunu açar. |
| `Ctrl + Shift + F` | Ana Pencere / Python & JSON Editör | Gelişmiş Arama penceresini açar / Kodu biçimlendirir (Pretty Print). |
| `F3` / `Shift + F3` | Editörler & Word Okuyucu / Gelişmiş Arama | Sonraki/önceki arama eşleşmesine atlar / Gelişmiş Arama'da ön izleme bölmesini açıp kapatır. |
| `Ctrl + L` | Gelişmiş Arama / Python Editör | İsim maskesi kutusuna odaklanır / Çıktı konsolunu temizler. |
| `Ctrl + T` / `Ctrl + W` | Ana Pencere / Editörler & Okuyucular | Yeni gezinti sekmesi açar / Aktif sekmeyi veya editör/okuyucu penceresini kapatır. |
| `Ctrl + A` / `Ctrl + V` | Sağ Tablo & Ağaç | Gerçek dosya ve klasörleri seçer / Panodaki klasör yolu aktif cihazda geçerliyse doğrudan oraya gider. |
| `Enter` / Çift Tıklama (`<Double-1>`) | Ana Pencere Sağ Tablo | Klasörse içine girer; `.py`/`.md`/`.json` ise yerleşik okuyucuda salt-okunur, diğer dosyalarda varsayılan uygulamayla açar. |
| `Backspace` / `Alt + Yukarı` | Ana Pencere Sağ Tablo | Bir üst klasöre çıkar ve çıkılan klasörü odakta tutar. |
| `Alt + Sol` / `Alt + Sağ` | Ana Pencere / Python Editör | Klasör gezinme geçmişinde veya Tanıma Git konum yığınında geri/ileri gider. |
| `ESC` | Filtre / Editörler / Alt Pencereler | Filtreyi veya açık Bul/Değiştir/Filtre şeridini temizler; editörlerde salt-okunurda veya kaydedilmemiş değişiklik yoksa pencereyi kapatır (değişiklik varsa açık kalır); Word okuyucu ve alt pencereleri kapatır. |
| `Ctrl + E` | Python, MD & JSON Editör | Salt-Okunur (Önizleme) ve Düzenleme modları arasında geçiş yapar. |
| `Ctrl + N` / `Ctrl + O` | Python, MD & JSON Editör | Yeni boş belge/sekme oluşturur / Diskten dosya açar. |
| `Ctrl + S` / `Ctrl + Shift + S` | Python, MD & JSON Editör | Dosyayı (veya MD oturum notunu) atomik kaydeder / Farklı Kaydet penceresini açar. |
| `Ctrl + R` | Python, MD & JSON Editör | Açık dosyayı diskten yeniden yükler. |
| `Ctrl + H` / `Ctrl + G` | Python, MD & JSON Editör | Bul & Değiştir (Regex dahil) çubuğunu açar / Satıra Git penceresini açar. |
| `Ctrl + Shift + P` | Markdown Editör | Solda ham yazım, sağda canlı biçimli önizleme sunan Bölünmüş Görünümü açar/kapatır. |
| `Ctrl + Shift + O` | Python, MD Editör & Word Okuyucu | Kod Yapısı (AST Outline) / İçindekiler (Başlıklar) panelini açar veya kapatır. |
| `Ctrl + Shift + C` | Python & Markdown Editör | Seçimi veya belgeyi Word / yazdırma uyumlu açık sayfa biçimli HTML olarak panoya kopyalar. |
| `Ctrl + B` / `I` / `U` / `Ctrl + Shift + U` / `X` | Markdown Editör | Kalın / İtalik / Altı Çizili / Üstü Çizili / Görev Listesi geçişi uygular. |
| `Ctrl + D` / `Ctrl + Shift + K` / `Alt + Yukarı-Aşağı` | Python & Markdown Editör | Satırı çoğaltır / Aktif satırı siler / Satırı yukarı-aşağı taşır. |
| `Ctrl + /` / `Ctrl + Space` | Python Editör | Yorum satırı açıp kapatır / Otomatik Tamamlama önerilerini açar. |
| `Ctrl + J` / `Alt + Z` | Python, MD & JSON Editör | Çıktı Konsolunu açar-kapatır / Satır Kaydırma (Word Wrap) modunu değiştirir. |
| `Alt + G` / `Ctrl + Alt + G` | Python Editör | Dikey satır uzunluğu kılavuzunu (`80/100/120`) veya özel sütun sınırını ayarlar. |
| `Ctrl + Shift + D` / `Ctrl + Shift + V` | Python & JSON Editör | Canlı Disk Farkı vurgusunu açar / Geçmiş yedek sürümleriyle karşılaştırır. |
| `Ctrl + Shift + M` | JSON Editör | JSON içeriğini tek satıra sıkıştırır (Minify). |
| `Ctrl + +` / `Ctrl + -` / `Ctrl + 0` / `Ctrl + Tekerlek` | Editörler & Word Okuyucu | Yazı boyutunu büyütür/küçültür/sıfırlar; Word Okuyucuda `%50–%300` yakınlaştırma ölçeğini değiştirir. |
| `Editörler` Üst Menüsü | Ana Pencere | Boş `Python Editör`, `Markdown (MD) Editör` veya `JSON Editör` penceresini doğrudan düzenleme modunda açar. |
| Sol Ağaç & Sağ Tablo Sağ Tık (`<Button-3>`) | Ana Pencere | Uzantıya göre `Düzenle`, `MD Düzenle` / `MD Göster` (önizleme kapalıysa), `JSON Düzenle`, `Göster (Word Okuyucu)`, `Klasörü Profile Ekle`, `Seçilen Dosyaları Profile Ekle...`, `Yedek Versiyonları / Geri Dön`, `Dosya İşlemleri` ve `Özellikler` menülerini açar. |
| Sütun Başlığı Sol / Sağ Tık | Ana Pencere Sağ Tablo | Sol tık İsim/Tür/Boyut/Tarih sıralar; sağ tık maske veya tarih aralığıyla hızlı seçim penceresini açar. |
| Yer İmi Hapı (Sol / Sağ Tık) | Yer İmleri Çubuğu | Sol tık ilgili cihaza ve klasöre atlar; sağ tık `Yeniden Adlandır`, `Rengini Değiştir` ve `Yer İminden Kaldır` açar. |
| Alt Analiz Rozetleri | Ana Pencere Alt Çubuk | `Yeni`/`Güncellenen`/`Atlanan`/`Filtrelenen`/`Silinen` listelerini açar; Güncellenen'de checkbox, önizleme ve sağ tık `Değişenler` sunar. |
| `🔍 Analiz Et` (Sol / Sağ Tık) & `🚀 Yedekle` | Ana Pencere Alt Çubuk | Sol tık aktif profili veya seçili öğeleri analiz eder; sağ tık `Kural Bazında Analiz Yap...` ve `Toplu Analiz...` açar; `Yedekle` canlı kopyalamayı başlatır. |
| `⏪ Geri Dön` & Oturum Notu Bandı | Ana Pencere / Geri Dön | 3 sekmeli Zaman Makinesini açar; notlu oturumlarda üstte yeşil ilk-satır bandı gösterir, çift tıklamayla MD önizlemede açar. |

## 3. Veritabanı ve Şema Yapısı

Uygulama tüm kalıcı ayarlarını, profillerini, USB donanım kimliklerini, arama geçmişini, yedekleme oturumlarını ve sürüm kayıtlarını `ib_backup_data.db` adlı SQLite3 veritabanında (**Şema v8**, `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`, `PRAGMA foreign_keys = ON` ve şema yükseltmede otomatik `.v<eski>.bak` yedeği) aşağıdaki **12 ilişkisel tabloda** saklar:

* **`app_settings`**:
  * `setting_key` (TEXT, PRIMARY KEY): Uygulama ve editör ayar anahtarları (`last_target_dir`, `last_selected_profile`, `ui_theme`, `main_bookmarks`, `show_bookmarks_bar`, `explorer_tabs`, `batch_backup_selected_profiles`, `batch_backup_wait_after_each`, `batch_profile_col_widths`, `batch_summary_col_widths`, `copy_dialog_col_widths`, `adv_search_results_col_widths`, `code_viewer_font_size`, `markdown_viewer_font_size`, `json_viewer_font_size`, `diff_viewer_font_size`, `docx_viewer_font_size`, `docx_viewer_zoom_percent`, `py_editor_python_exe`, `py_editor_run_mode`, `py_editor_line_guide_limit`, `py_editor_pre_save_backup`, `json_editor_indent`, `json_editor_pre_save_backup`).
  * `setting_value` (TEXT): Ayar değeri (metin, sayı, `"0"`/`"1"` bayrak veya JSON dizisi/nesnesi).
  * `updated_at` (TEXT): Son güncellenme zamanı (ISO 8601).
* **`recent_destinations`**:
  * `id` (INTEGER, PRIMARY KEY): Otomatik artan kayıt kimliği.
  * `target_path` (TEXT, UNIQUE NOT NULL): Bilgisayardaki son kullanılan hedef dizin yolu.
  * `last_used_at` (TEXT NOT NULL): Son kullanım tarihi.
* **`backup_profiles`**:
  * `id` (INTEGER, PRIMARY KEY): Profil kimliği.
  * `profile_name` (TEXT, UNIQUE NOT NULL): Yedekleme profilinin adı.
  * `device_name` (TEXT, DEFAULT `''`), `device_type` (TEXT, DEFAULT `'MTP'`): Bağlı kaynak cihaz adı ve türü (`'MTP'`, `'USB'`, `'DISK'`).
  * `device_usb_key` (TEXT, DEFAULT `''`): Profil kaynak cihazı USB ise donanım tabanlı eşleştirme anahtarı.
  * `options_json` (TEXT, DEFAULT `'{}'`): Gelişmiş boyut/tarih/öznitelik filtreleri, dinamik şablon/Python kuralı, yeniden deneme ve versiyonlama/kota politikası (JSON).
  * `created_at` / `updated_at` (TEXT NOT NULL): Oluşturulma ve güncellenme zamanları.
* **`profile_rules`**:
  * `id` (INTEGER, PRIMARY KEY): Kural kimliği.
  * `profile_id` (INTEGER, FOREIGN KEY): Bağlı olduğu `backup_profiles.id` (`ON DELETE CASCADE`).
  * `rule_name` (TEXT, DEFAULT `''`): Profil içinde benzersiz kural adı.
  * `source_path_json` (TEXT NOT NULL), `source_display` (TEXT NOT NULL), `target_dir` (TEXT NOT NULL): Kaynak klasör segmentleri (JSON), okunabilir kaynak yolu ve hedef dizin.
  * `include_mask` (TEXT, DEFAULT `'*.*'`), `exclude_mask` (TEXT, DEFAULT `''`): Dahil/hariç dosya ve klasör maskeleri.
  * `include_subfolders` (INTEGER, DEFAULT `1`), `is_active` (INTEGER, DEFAULT `1`), `sort_order` (INTEGER, DEFAULT `0`): Alt klasör tarama, aktiflik ve çalışma sırası.
  * `source_usb_bindings_json` (TEXT, DEFAULT `'[]'`), `target_usb_bindings_json` (TEXT, DEFAULT `'[]'`): Kurala tanıtılmış kaynak/hedef USB donanım bağlamaları listesi (JSON).
  * `source_rel_path` (TEXT, DEFAULT `''`), `target_rel_path` (TEXT, DEFAULT `''`), `multi_usb_mode` (TEXT, DEFAULT `'ask'`): USB köküne göre göreli yollar ve çoklu USB politikası (`'ask'`, `'all'`, `'first'`).
  * `created_at` (TEXT NOT NULL): Oluşturulma zamanı.
  * İndeks: `idx_profile_rules_profile_sort(profile_id, sort_order, id)`.
* **`usb_devices`** (Merkezi USB Donanım Kimliği Havuzu):
  * `id` (INTEGER, PRIMARY KEY): Cihaz kayıt kimliği.
  * `usb_key` (TEXT, UNIQUE NOT NULL): Donanım seri numarası ve bölüm bilgisine dayalı tekil USB anahtarı.
  * `alias` (TEXT, DEFAULT `''`), `match_mode` (TEXT, DEFAULT `'HARDWARE_SERIAL'`), `hardware_serial` (TEXT, DEFAULT `''`): Kullanıcı takma adı, eşleştirme modu ve fabrika seri numarası.
  * `vendor`, `product` (TEXT), `partition_number` (INTEGER, DEFAULT `1`), `volume_guid`, `volume_serial` (TEXT), `total_bytes` (INTEGER, DEFAULT `0`), `last_label`, `last_drive_letter` (TEXT): Donanım, bölüm ve son görülen sürücü bilgileri.
  * `created_at` / `last_seen_at` (TEXT NOT NULL): İlk kayıt ve son görülme zamanı.
  * İndeks: `idx_usb_devices_serial(hardware_serial)`.
* **`search_folder_stats`** (Gelişmiş Arama Sık Aranan Klasörler):
  * `id` (INTEGER, PRIMARY KEY), `folder_path` (TEXT, UNIQUE NOT NULL), `search_count` (INTEGER, DEFAULT `1`), `last_used_at` (TEXT NOT NULL), `is_pinned` (INTEGER, DEFAULT `0`).
  * İndeks: `idx_search_folder_rank(is_pinned DESC, search_count DESC, last_used_at DESC)`.
* **`search_mask_history`** ve **`search_exclude_mask_history`** (Gelişmiş Arama Maske Geçmişi):
  * `id` (INTEGER, PRIMARY KEY), `mask_text` (TEXT, UNIQUE NOT NULL), `use_count` (INTEGER, DEFAULT `1`), `last_used_at` (TEXT NOT NULL).
  * İndeksler: `idx_search_mask_recent(last_used_at DESC, id DESC)` ve `idx_search_exclude_mask_recent(last_used_at DESC, id DESC)`.
* **`search_presets`** (Gelişmiş Arama Şablonları):
  * `id` (INTEGER, PRIMARY KEY), `preset_name` (TEXT, UNIQUE NOT NULL), `config_json` (TEXT NOT NULL), `is_builtin` (INTEGER, DEFAULT `0`), `created_at` / `updated_at` (TEXT NOT NULL).
* **`backup_sessions`** (Raporlama ve Oturum Notu Ana Tablosu):
  * `id` (INTEGER, PRIMARY KEY): Yedekleme oturumu kimliği.
  * `session_type` (TEXT NOT NULL): `'PROFILE'` veya `'MANUAL'`.
  * `profile_name`, `device_name` (TEXT), `device_type` (TEXT, DEFAULT `'MTP'`): Profil ve cihaz bilgisi (`'MTP'`, `'USB'`, `'DISK'`, `'HYBRID'`).
  * `started_at` (TEXT NOT NULL), `completed_at` (TEXT), `status` (TEXT NOT NULL): Başlangıç/bitiş zamanı ve durum (`'RUNNING'`, `'COMPLETED'`, `'CANCELLED'`, `'FAILED'`).
  * `new_files_count`, `updated_files_count`, `skipped_files_count`, `excluded_files_count`, `copied_files_count`, `failed_files_count` (INTEGER): Dosya sayaçları.
  * `new_files_bytes`, `updated_files_bytes`, `skipped_files_bytes`, `total_planned_bytes`, `total_copied_bytes` (INTEGER): Bayt sayaçları.
  * `analysis_duration_ms` (INTEGER), `paused_duration_sec` (REAL): Analiz süresi (ms) ve duraklatma süresi (sn).
  * `notes_md` (TEXT, DEFAULT `''`): Yedekleme oturumuna ait Markdown açıklaması.
  * İndeksler: `idx_backup_sessions_profile_start`, `idx_backup_sessions_device_type`, `idx_backup_sessions_prof_lower`.
* **`backup_file_logs`** (Raporlama Detay Tablosu):
  * `id` (INTEGER, PRIMARY KEY): Dosya log kimliği.
  * `session_id` (INTEGER, FOREIGN KEY): Bağlı olduğu `backup_sessions.id` (`ON DELETE CASCADE`).
  * `file_name`, `file_ext`, `file_category`, `relative_path`, `source_folder`, `source_type`, `target_folder`, `rule_target_dir` (TEXT): Dosya, kategori, kaynak türü ve hedef yol bilgileri.
  * `file_size_bytes`, `previous_size_bytes` (INTEGER): Yeni ve (güncellenmişse) önceki boyut.
  * `source_modified_at` (TEXT), `copy_duration_ms` (INTEGER): Kaynak değiştirilme tarihi ve kopyalama süresi (ms).
  * `action_type` (TEXT NOT NULL): `'NEW'` veya `'UPDATED'`.
  * `status` (TEXT NOT NULL): `'SUCCESS'` veya `'ERROR'`.
  * `error_message` (TEXT), `copied_at` (TEXT NOT NULL): Hata detayı ve kopyalanma zamanı.
  * İndeksler: `idx_backup_file_logs_session`, `idx_backup_file_logs_status_size`.
* **`file_versions`** (Versiyonlama ve Zaman Makinesi Geri Dönüş Tablosu):
  * `id` (INTEGER, PRIMARY KEY): Versiyon kaydı kimliği.
  * `session_id` (INTEGER, DEFAULT `0`): İlgili yedekleme oturumu kimliği.
  * `profile_name`, `rule_target_dir`, `target_folder`, `relative_path`, `file_name`, `file_ext` (TEXT): Profil adı, kural hedef kökü ve dosya konum bilgileri.
  * `version_file_path` (TEXT NOT NULL): `_ib_versions` (veya `_deleted`) altındaki fiziksel dosya yolu.
  * `file_size_bytes` (INTEGER, DEFAULT `0`), `file_modified_at` (TEXT), `backup_session_at` (TEXT NOT NULL): Eski sürüm boyutu, değiştirilme tarihi ve arşivlenme oturum zamanı.
  * `archive_reason` (TEXT, DEFAULT `'UPDATED'`): `'UPDATED'`, `'PRE_RESTORE'` veya `'DELETED'`.
  * `is_deleted` (INTEGER, DEFAULT `0`), `deleted_at` (TEXT, DEFAULT `''`): Temizlik sonrası silinme bayrağı ve zamanı.
  * İndeksler: `idx_file_versions_prof_rel`, `idx_file_versions_date`, `idx_file_versions_session_del`, `idx_file_versions_del_prof_date`, `idx_file_versions_prof_rel_lower`.

## MODÜL VE YÖNTEM DETAYLARI

### [__init__.py](__init__.py)

**Modül Tanımı:** Alt paket dizinlerinin (ib_core, ib_db, ib_editor, ib_tests, ib_ui vb.) Python paketi olarak tanınmasını sağlayan paket başlatıcı modülüdür.

---

### [ib_backup_engine.py](ib_backup_engine.py)

**Modül Tanımı:** Include ve Exclude dosya maskelerini işleten, kaynak klasörleri özyinelemeli (recursive) tarayan ve hedef dizinle karşılaştırarak analiz özetini üreten motor modülüdür.

#### `BackupAnalyzer` (Sınıf)

Dosya ve klasörleri Include/Exclude maskelerine göre filtreleyen ve hedef dizinle karşılaştırarak analiz eden sınıftır.

  * **`_safe_fromtimestamp(ts, fallback)`**
    * **İşlevi:** Geçersiz/taşmış epoch zaman damgalarında çökmeden güvenli datetime döndürür.
    * **Parametreler:**
      * `ts`: Güvenli dönüşüm yapılacak Unix zaman damgası sayısal değeri (`float`).
      * `fallback`: Zaman damgası ayrıştırılamadığında döndürülecek yedek değer.

  * **`classify_target_status(cls, source_item, parent_folder, target_file_path)`**
    * **İşlevi:** Kaynak dosyayı hedefteki dosya ile karşılaştırarak ('NEW', 'UPDATED', 'SKIPPED', size_bytes) döndürür.
    * **Parametreler:**
      * `source_item`: Telefondaki veya kaynaktaki COM dosya öğesi.
      * `parent_folder`: Kaynak dosyanın içinde bulunduğu COM klasör nesnesi.
      * `target_file_path`: Dosyanın bilgisayardaki hedef tam dosya yolu.

  * **`create_empty_summary(cls)`**
    * **İşlevi:** Boş analiz sonuç sözlüğü oluşturur.

  * **`register_file_analysis(cls, summary, source_item, parent_folder, file_name, rel_path, source_path_parts, dest_folder, include_mask, exclude_mask, profile_options, template_meta)`**
    * **İşlevi:** Tek bir dosyayı maske ve hedef durumuna göre değerlendirip analiz özetine işler.
    * **Parametreler:**
      * `summary`: Analiz sayaçlarının ve kopyalama görevlerinin toplandığı özet sözlüğü.
      * `source_item`: Kaynak COM dosya nesnesi.
      * `parent_folder`: Kaynak dosyanın üst COM klasör nesnesi.
      * `file_name`: Dosyanın adı.
      * `rel_path`: Dosyanın göreli yolu.
      * `source_path_parts`: Kaynak klasörün yol dizisi.
      * `dest_folder`: Dosyanın kopyalanacağı bilgisayardaki hedef klasör yolu.
      * `include_mask`: Dahil edilecek dosya maskesi.
      * `exclude_mask`: Hariç tutulacak dosya maskesi.
      * `profile_options`: Profilin gelişmiş filtre seçenekleri sözlüğü.
      * `template_meta`: Dinamik hedef şablonu için cihaz, profil ve derlenmiş Python kodu bilgilerini içeren sözlük.

  * **`process_file_queue(cls, file_queue, summary, progress_cb, cancel_check, profile_options, template_meta, queue_rule_names, queue_rule_meta)`**
    * **İşlevi:** Toplanan dosya kuyruğunu sabit toplam sayı üzerinden %0'dan %100'e doğrusal ilerleyerek analiz eder.
    * **Parametreler:**
      * `file_queue`: Taranan kaynak dosyaların eklendiği veya işlendiği görev kuyruğu listesi.
      * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.
      * `progress_cb`: Tarama ve analiz ilerlemesini arayüze veya CLI çıktısına bildiren geri çağırım fonksiyonu.
      * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.
      * `template_meta`: Kuyruktaki dosyalar için hedef şablon ve USB meta verilerini taşıyan sözlük.
      * `queue_rule_names`: Dosya kuyruğundaki görevleri kaynak kural adlarıyla eşleyen liste/sözlük.
      * `queue_rule_meta`: Kuyruktaki her kuralın hedef şablon ve USB meta verilerini tutan sözlük.

  * **`analyze_manual_selection(cls, shell, current_device, current_folder_parts, selected_items, target_dir, include_mask, exclude_mask, progress_cb, cancel_check)`**
    * **İşlevi:** Sağ panelde seçilen dosya ve klasörleri hedef dizine göre analiz eder.
    * **Parametreler:**
      * `shell`: Windows Shell COM nesnesi.
      * `current_device`: Seçili olan mobil cihaz veya disk bilgisi sözlüğü.
      * `current_folder_parts`: Sağ panelde listelenen aktif klasörün yol dizisi.
      * `selected_items`: Sağ panelden seçilen öğelerin listesi.
      * `target_dir`: Bilgisayardaki hedef dizin yolu.
      * `include_mask`: Dahil etme maskesi.
      * `exclude_mask`: Hariç tutma maskesi.
      * `progress_cb`: Durum ve ilerleme çubuğu güncelleme geri bildirim fonksiyonu.
      * `cancel_check`: Analizin yarıda kesilip kesilmediğini kontrol eden fonksiyon.

  * **`analyze_profile_rules(cls, shell, current_device, rules, progress_cb, cancel_check, profile_options, profile_name, usb_selections, connected_usb_snapshot)`**
    * **İşlevi:** Bir yedekleme profilindeki tüm kaynak-hedef kurallarını USB kimlik doğrulamasıyla sırayla analiz eder.
    * **Parametreler:**
      * `shell`: MTP cihazlarına erişim sağlayan Windows Shell COM nesnesi.
      * `current_device`: Aktif seçili kaynak cihazı tanımlayan sözlük (`name`, `path`, `type`, `usb_key`).
      * `rules`: Profilin içerdiği yedekleme kuralları listesi.
      * `progress_cb`: Tarama ve analiz ilerlemesini arayüze veya CLI çıktısına bildiren geri çağırım fonksiyonu.
      * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
      * `usb_selections`: Çoklu USB seçimi sonrası kural anahtarına göre seçilmiş USB cihaz eşleşmeleri sözlüğü.
      * `connected_usb_snapshot`: O an takılı olan USB cihazlarının `by_key` ve `by_letter` indeksli anlık görüntüsü.

  * **`_is_reparse_or_symlink(path)`**
    * **İşlevi:** Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür.
    * **Parametreler:**
      * `path`: Sembolik bağlantı veya reparse point özniteliği denetlenecek dosya/klasör yolu.

  * **`detect_deleted_target_files(cls, rule, seen_target_files_lower, summary, profile_options)`**
    * **İşlevi:** Kaynakta silinmiş olup hedef dizinde hâlâ duran dosyaları tespit eder ve DELETED görevi olarak ekler.
    * **Parametreler:**
      * `rule`: Taranan profil kuralı sözlüğü.
      * `seen_target_files_lower`: Kaynak taramasında eşleşen küçük harfli hedef dosya yolları kümesi.
      * `summary`: Analiz özet sözlüğü.
      * `profile_options`: Profilin versiyonlama ve gelişmiş filtre seçenekleri sözlüğü.

---

### [ib_backup_filters.py](ib_backup_filters.py)

**Modül Tanımı:** Yedekleme analiz motorunun Include/Exclude maske çözümleme, alt klasör segment eşleştirme ve gelişmiş dosya filtreleme metotlarını içeren modüldür.

#### `BackupFilterMixin` (Sınıf)

Include/Exclude maskeleri ve gelişmiş tarih/boyut/öznitelik filtrelerini uygulayan Mixin sınıfıdır.

  * **`_extract_folder_pattern(pat_clean)`**
    * **İşlevi:** Klasör içeriğini kapsayan (`klasor\*.*` veya `klasor\*`) deseninden klasör desenini ayırır.
    * **Parametreler:**
      * `pat_clean`: Normalleştirilmiş tekil maske deseni metni.

  * **`_match_folder_segments(dir_parts, folder_pat)`**
    * **İşlevi:** Klasör parça dizisi içinde verilen klasör deseninin ardışık parça eşleşmesi yapıp yapmadığını döndürür.
    * **Parametreler:**
      * `dir_parts`: Göreli klasör yolunun küçük harfli segment listesi.
      * `folder_pat`: Eşleştirilecek klasör deseni metni.

  * **`is_match_pattern(cls, rel_path, file_name, pattern)`**
    * **İşlevi:** Tek bir maske desenini dosya adı veya göreli yol (alt klasör derinliği dahil) ile karşılaştırır.
    * **Parametreler:**
      * `rel_path`: Kaynak köke göre normalleştirilecek veya şablona aktarılacak göreli dosya yolu.
      * `file_name`: İşlem yapılacak, filtrelenecek veya kopyalanacak dosyanın adı.
      * `pattern`: Dosya veya göreli yolla karşılaştırılacak joker (wildcard) eşleştirme deseni.

  * **`should_include_file(cls, rel_path, file_name, include_mask_str, exclude_mask_str)`**
    * **İşlevi:** Bir dosyanın Include ve Exclude maskelerine göre kopyalanıp kopyalanmayacağını belirler.
    * **Parametreler:**
      * `rel_path`: Dosyanın kaynak klasöre göre göreli yolu.
      * `file_name`: Kontrol edilen dosyanın adı.
      * `include_mask_str`: Kopyalanacak dosyaları belirten dahil etme maskesi.
      * `exclude_mask_str`: Kopyalanmayacak dosyaları belirten hariç tutma maskesi.

  * **`is_folder_excluded(cls, rel_folder_path, folder_name, exclude_mask_str)`**
    * **İşlevi:** Alt klasörün tamamının exclude maskesiyle dışlanıp dışlanmadığını kontrol eder.
    * **Parametreler:**
      * `rel_folder_path`: Alt klasörün kaynak dizine göre göreli yolu.
      * `folder_name`: Kontrol edilen alt klasörün adı.
      * `exclude_mask_str`: Hariç tutulacak desenleri içeren maske metni.

  * **`matches_advanced_filters(cls, source_item, parent_folder, profile_options, size_bytes, mtime_ts)`**
    * **İşlevi:** Dosyanın profildeki gelişmiş boyut, tarih/yaş ve gizli/sistem filtrelerine uyup uymadığını kontrol eder.
    * **Parametreler:**
      * `source_item`: Gelişmiş boyut/tarih filtrelerinden geçirilecek kaynak dosya öğesi.
      * `parent_folder`: Filtre değerlendirmesinde dosyanın içinde bulunduğu üst klasör adı/yolu.
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.
      * `size_bytes`: Bayt cinsinden dosya boyutu (`int`).
      * `mtime_ts`: Dosyanın Unix epoch cinsinden son değiştirilme zaman damgası (`float`).

#### Bağımsız Fonksiyonlar

* **`_parse_mask_tuple_cached(mask_str)`**
  * **İşlevi:** Maske metnini bir kez ayrıştırıp önbelleklenmiş demet olarak döndürür.
  * **Parametreler:**
    * `mask_str`: Önbellekli ayrıştırma için noktalı virgül veya virgülle ayrılmış maske metni.

* **`_parse_date_bound_ts(date_text, end_of_day)`**
  * **İşlevi:** YYYY-AA-GG tarih metnini önbelleklenmiş epoch zaman damgasına dönüştürür.
  * **Parametreler:**
    * `date_text`: Ayrıştırılacak tarih filtre metni (`YYYY-AA-GG` formatında).
    * `end_of_day`: Tarih sınırının gün sonuna (`23:59:59`) mı yoksa gün başına mı hizalanacağını belirler (`bool`).

---

### [ib_backup_scanner.py](ib_backup_scanner.py)

**Modül Tanımı:** Yerel/USB disk ve Shell COM klasör tarama metotlarını barındıran BackupScannerMixin modülü.

#### `BackupScannerMixin` (Sınıf)

BackupAnalyzer için yerel/USB (os.scandir) ve Shell COM özyinelemeli klasör tarama Mixin sınıfı.

---

  * **`scan_local_folder_fast(cls, local_dir, source_path_parts, base_dest_dir, rel_prefix, include_mask, exclude_mask, summary, progress_cb, cancel_check, file_queue, include_subfolders, profile_options)`**
    * **İşlevi:** Yerel/USB disk klasörlerini Shell COM yerine doğrudan os.scandir() ile yüksek hızda tarar.
    * **Parametreler:**
      * `local_dir`: Hızlı yerel tarama yapılacak disk klasörünün tam yolu.
      * `source_path_parts`: Cihaz kökünden taranan klasöre kadar uzanan yol bileşenleri listesi.
      * `base_dest_dir`: Kural hedefinin çözümlenmiş temel klasör yolu.
      * `rel_prefix`: Özyinelemeli tarama sırasında biriken mevcut göreli klasör yolu öneki.
      * `include_mask`: Taramaya dahil edilecek dosya maskeleri dizesi (örn. `*.py;*.md`).
      * `exclude_mask`: Taramada atlanacak dosya/klasör maskeleri dizesi (örn. `*.tmp;*.log`).
      * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.
      * `progress_cb`: Tarama ve analiz ilerlemesini arayüze veya CLI çıktısına bildiren geri çağırım fonksiyonu.
      * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
      * `file_queue`: Taranan kaynak dosyaların eklendiği veya işlendiği görev kuyruğu listesi.
      * `include_subfolders`: Alt klasörlerin özyinelemeli olarak taranıp taranmayacağını belirler (`bool`).
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.

  * **`scan_folder_recursive(cls, folder_obj, source_path_parts, base_dest_dir, rel_prefix, include_mask, exclude_mask, summary, progress_cb, cancel_check, file_queue, include_subfolders, profile_options)`**
    * **İşlevi:** Bir COM klasörünü (yerel diskse os.scandir ile hızlı) ve aktifse alt klasörlerini tarar.
    * **Parametreler:**
      * `folder_obj`: İçeriği taranacak veya alt klasörü aranacak Windows Shell COM klasör nesnesi.
      * `source_path_parts`: Cihaz kökünden taranan klasöre kadar uzanan yol bileşenleri listesi.
      * `base_dest_dir`: Kural hedefinin çözümlenmiş temel klasör yolu.
      * `rel_prefix`: Özyinelemeli tarama sırasında biriken mevcut göreli klasör yolu öneki.
      * `include_mask`: Taramaya dahil edilecek dosya maskeleri dizesi (örn. `*.py;*.md`).
      * `exclude_mask`: Taramada atlanacak dosya/klasör maskeleri dizesi (örn. `*.tmp;*.log`).
      * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.
      * `progress_cb`: Tarama ve analiz ilerlemesini arayüze veya CLI çıktısına bildiren geri çağırım fonksiyonu.
      * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
      * `file_queue`: Taranan kaynak dosyaların eklendiği veya işlendiği görev kuyruğu listesi.
      * `include_subfolders`: Alt klasörlerin özyinelemeli olarak taranıp taranmayacağını belirler (`bool`).
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.

---

### [ib_batch_engine.py](ib_batch_engine.py)

**Modül Tanımı:** Toplu Analiz ve Toplu Yedekleme (Batch Backup) çekirdek kuyruk, ön doğrulama ve kalıcı tercih motoru.

#### `BatchRuleReadiness` (Sınıf)

Tek bir profil kuralının toplu analiz öncesindeki aktiflik, hedef disk ve yol hazırlık durumu.

#### `BatchProfileReadiness` (Sınıf)

Tek bir profilin toplu analiz/yedekleme öncesindeki cihaz, disk, kural ve yol hazırlık durumu.

#### `BatchProfileCopyJob` (Sınıf)

Kopyalama penceresine aktarılacak tek bir profilin süzülmüş görev ve bağlam paketi.

#### `BatchProfileRunResult` (Sınıf)

Toplu yedekleme sonunda her profil için özet tabloya işlenen durum kaydı.

#### Bağımsız Fonksiyonlar

#### Bağımsız Fonksiyonlar

* **`_build_usb_snapshot_from_devices(device_list)`**
  * **İşlevi:** Cihaz listesindeki usb_identity kayıtlarından bağlı USB haritası oluşturur.
  * **Parametreler:**
    * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.

* **`match_device_for_profile(profile, device_list)`**
  * **İşlevi:** Profilin USB donanım anahtarına veya cihaz türü/adına göre sistemdeki bağlı cihaz listesinden eşleşen cihazı döndürür.
  * **Parametreler:**
    * `profile`: Hazırbulunuşluğu, cihazı veya kuralları işlenecek profil sözlüğü.
    * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.

* **`get_offline_drives_for_paths(target_paths, drive_check_fn)`**
  * **İşlevi:** Hedef dizin listesinde sürücüsü bilgisayara takılı/erişilebilir olmayan benzersiz sürücü harflerini döndürür.
  * **Parametreler:**
    * `target_paths`: Sürücü çevrimiçi durumu kontrol edilecek hedef dizin yolları listesi.
    * `drive_check_fn`: Hedef disk sürücüsünün çevrimiçi olup olmadığını kontrol eden çağrılabilir fonksiyon.

* **`evaluate_rule_readiness(rule, rule_key, rule_index, device_ready, missing_device_label, drive_check_fn, connected_usb_snapshot)`**
  * **İşlevi:** Tek bir kuralın aktiflik, kaynak cihaz, USB kimliği, hedef disk çevrimiçi ve döngüsel yol hazırlık durumunu değerlendirir.
  * **Parametreler:**
    * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.
    * `rule_key`: Toplu seçimde kuralı tekil olarak tanımlayan kararlı kural anahtarı.
    * `rule_index`: Kuralın profil kural listesindeki 0-tabanlı sıra indeksi (`int`).
    * `device_ready`: Profil cihazının o an bağlı ve erişilebilir olup olmadığını belirten bayrak (`bool`).
    * `missing_device_label`: Cihaz bağlı değilken kural satırında gösterilecek açıklayıcı uyarı etiketi.
    * `drive_check_fn`: Hedef disk sürücüsünün çevrimiçi olup olmadığını kontrol eden çağrılabilir fonksiyon.
    * `connected_usb_snapshot`: O an takılı olan USB cihazlarının `by_key` ve `by_letter` indeksli anlık görüntüsü.

* **`evaluate_profile_readiness(profile, device_list, drive_check_fn, connected_usb_snapshot)`**
  * **İşlevi:** Profilin ve içindeki her bir kuralın cihaz, USB kimliği, hedef disk ve döngüsel yol hazırlık durumunu değerlendirir.
  * **Parametreler:**
    * `profile`: Hazırbulunuşluğu, cihazı veya kuralları işlenecek profil sözlüğü.
    * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.
    * `drive_check_fn`: Hedef disk sürücüsünün çevrimiçi olup olmadığını kontrol eden çağrılabilir fonksiyon.
    * `connected_usb_snapshot`: O an takılı olan USB cihazlarının `by_key` ve `by_letter` indeksli anlık görüntüsü.

* **`_stamp_profile_name_on_items(summary, profile_name)`**
  * **İşlevi:** Profil analiz özetindeki tüm görev, atlanan ve filtrelenen öğelere profile_name ve varsayılan selected damgası ekler.
  * **Parametreler:**
    * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.
    * `profile_name`: İşlem yapılacak yedekleme profilinin adı.

* **`_merge_profile_summary_into_batch(batch_summary, prof_summary)`**
  * **İşlevi:** Tek bir profilin analiz sayı, boyut ve öğe listelerini ana ekranın birleşik toplu analiz özetine ekler.
  * **Parametreler:**
    * `batch_summary`: Birden fazla profilin analiz sonuçlarını birleştiren toplu özet sözlüğü.
    * `prof_summary`: Toplu analiz özetine birleştirilecek tekil profile ait analiz özeti sözlüğü.

* **`run_batch_analysis(shell, profiles, device_list, wait_after_each, progress_cb, cancel_check, analyzer_cls, drive_check_fn)`**
  * **İşlevi:** Seçili profilleri sırayla analiz eder, her öğeye profile_name ekler ve birleşik toplu analiz özeti döndürür.
  * **Parametreler:**
    * `shell`: MTP cihazlarına erişim sağlayan Windows Shell COM nesnesi.
    * `profiles`: Toplu analiz veya seçim penceresinde işlenecek profil sözlükleri listesi.
    * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.
    * `wait_after_each`: Toplu kopyalamada her profil bittiğinde kullanıcı onayı beklenip beklenmeyeceğini belirler (`bool`).
    * `progress_cb`: Tarama ve analiz ilerlemesini arayüze veya CLI çıktısına bildiren geri çağırım fonksiyonu.
    * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
    * `analyzer_cls`: Toplu analizde kullanılacak analiz motoru sınıfı (varsayılan `BackupAnalyzer`).
    * `drive_check_fn`: Hedef disk sürücüsünün çevrimiçi olup olmadığını kontrol eden çağrılabilir fonksiyon.

* **`_build_filtered_profile_summary(raw_summary, selected_tasks)`**
  * **İşlevi:** Bir profilin yalnızca selected=True kalan görevleriyle güncellenmiş özet kopyasını üretir.
  * **Parametreler:**
    * `raw_summary`: Kullanıcı seçimine göre süzülecek ham profil analiz özeti sözlüğü.
    * `selected_tasks`: Kullanıcının onay kutusuyla kopyalanmak üzere seçtiği görev kayıtları listesi.

* **`prepare_batch_copy_queue(batch_summary)`**
  * **İşlevi:** Birleşik toplu analiz özetinden yalnızca seçili görevi kalan profilleri kopyalama kuyruğuna, 0 dosyalıları Güncel (Atlandı) listesine ayırır.
  * **Parametreler:**
    * `batch_summary`: Birden fazla profilin analiz sonuçlarını birleştiren toplu özet sözlüğü.

---

### [ib_batch_prefs.py](ib_batch_prefs.py)

**Modül Tanımı:** Toplu Yedekleme (Batch Backup) kalıcı profil/kural seçimi, sıralama ve kural anahtarı yardımcı modülü.

#### Bağımsız Fonksiyonlar

* **`get_rule_batch_key(rule, fallback_index)`**
  * **İşlevi:** Bir kural sözlüğünden toplu analiz seçimi ve kalıcılığı için kararlı kural adını/anahtarını üretir.
  * **Parametreler:**
    * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.
    * `fallback_index`: Kural kimliği/adı boşsa otomatik isimlendirmede kullanılacak sıra numarası (`int`).

* **`_get_unique_rule_keys_for_profile(profile)`**
  * **İşlevi:** Profilin tüm kuralları için sırasıyla benzersiz (büyük/küçük harf duyarsız) kural anahtar listesi döndürür.
  * **Parametreler:**
    * `profile`: Hazırbulunuşluğu, cihazı veya kuralları işlenecek profil sözlüğü.

* **`load_batch_preferences(db, available_profiles)`**
  * **İşlevi:** app_settings tablosundan son seçilen toplu yedekleme profillerini, kural seçimlerini, sıralamayı ve bekleme tercihini yükler.
  * **Parametreler:**
    * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
    * `available_profiles`: Mevcut tanımlı yedekleme profillerinin listesi.

* **`save_batch_preferences(db, ordered_names, selected_names, wait_after_each, selected_rules_by_profile)`**
  * **İşlevi:** Toplu yedekleme profil sıralamasını, seçili profilleri, kural seçimlerini ve bekleme tercihini app_settings tablosuna kaydeder.
  * **Parametreler:**
    * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
    * `ordered_names`: Kullanıcının toplu listede belirlediği profil sıralamasını tutan ad listesi.
    * `selected_names`: Toplu yedekleme için kullanıcı tarafından seçilmiş profil adları listesi.
    * `wait_after_each`: Toplu kopyalamada her profil bittiğinde kullanıcı onayı beklenip beklenmeyeceğini belirler (`bool`).
    * `selected_rules_by_profile`: Her profil adı için seçili kural anahtarlarını tutan sözlük.

* **`filter_profile_for_selected_rules(profile, selected_rule_keys)`**
  * **İşlevi:** Profilin yalnızca seçili kural anahtarlarına karşılık gelen aktif kurallarını içeren kopyasını döndürür.
  * **Parametreler:**
    * `profile`: Hazırbulunuşluğu, cihazı veya kuralları işlenecek profil sözlüğü.
    * `selected_rule_keys`: Kullanıcının profil içinde işaretlediği aktif kural anahtarları kümesi.

---

### [ib_cli_runner.py](ib_cli_runner.py)

**Modül Tanımı:** Komut satırı (--run-profile) zamanlanmış yedekleme ve tek örnekli GUI başlatıcı modülü.

#### Bağımsız Fonksiyonlar

* **`parse_cli_args(argv)`**
  * **İşlevi:** Komut satırı argümanlarını (--run-profile, --dry-run, --db, --version) ayrıştırır.
  * **Parametreler:**
    * `argv`: Komut satırı argüman listesi (varsayılan `sys.argv[1:]`).

* **`_resolve_rule_source_path_for_check(rule)`**
  * **İşlevi:** Döngüsel yedekleme kontrolü için kural kaynak yolundan gerçek yerel sürücü yolunu çözümler.
  * **Parametreler:**
    * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

* **`run_profile_headless(profile_name, db_path, dry_run, acquire_lock)`**
  * **İşlevi:** Belirtilen yedekleme profilini GUI açmadan analiz eder ve (dry_run değilse) BackupCopyEngine ile kopyalar.
  * **Parametreler:**
    * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
    * `db_path`: SQLite veritabanı dosyasının mutlak veya göreceli dosya yolu.
    * `dry_run`: Gerçek dosya kopyalaması yapmadan yalnızca analiz aşamasını çalıştıran deneme modu bayrağı (`bool`).
    * `acquire_lock`: Aynı anda tek CLI örneğinin çalışmasını sağlayan dosya kilidinin alınıp alınmayacağını belirler (`bool`).

* **`_resolve_cli_device(prof)`**
  * **İşlevi:** Profildeki USB donanım anahtarına veya cihaz adına/tipine göre bağlı sürücüleri tarayıp gerçek cihazı çözümler.
  * **Parametreler:**
    * `prof`: Cihaz uyumluluğu veya seçimi değerlendirilecek profil sözlüğü.

* **`_parse_cli_int_option(opts, key, default, lo, hi)`**
  * **İşlevi:** Profil seçeneklerinden tam sayı değeri (0 dahil) güvenli aralıkta ayrıştırır.
  * **Parametreler:**
    * `opts`: Profil seçeneklerini (`options`) barındıran sözlük (`dict`).
    * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
    * `default`: Anahtar bulunamadığında döndürülecek varsayılan değer.
    * `lo`: İzin verilen en küçük tam sayı alt sınırı (`int`).
    * `hi`: İzin verilen en büyük tam sayı üst sınırı (`int`).

* **`_run_profile_headless_locked(profile_name, db_path, dry_run)`**
  * **İşlevi:** Tek örnek kilidi altında belirtilen profili analiz eder ve çalıştırır.
  * **Parametreler:**
    * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
    * `db_path`: SQLite veritabanı dosyasının mutlak veya göreceli dosya yolu.
    * `dry_run`: Gerçek dosya kopyalaması yapmadan yalnızca analiz aşamasını çalıştıran deneme modu bayrağı (`bool`).

* **`launch_application(app_cls, argv)`**
  * **İşlevi:** Argümanlara göre CLI zamanlanmış yedekleme modunu veya tek örnekli GUI uygulamasını başlatır.
  * **Parametreler:**
    * `app_cls`: Başlatılacak ana GUI uygulama sınıfı referansı.
    * `argv`: Komut satırı argüman listesi (varsayılan `sys.argv[1:]`).

---

### [ib_copy_engine.py](ib_copy_engine.py)

**Modül Tanımı:** Arayüzden bağımsız (headless) dosya kopyalama, versiyonlama ve yeniden deneme motoru.

#### `BackupCopyEngine` (Sınıf)

Analiz görevlerini yerel/USB (atomik) veya MTP (Shell COM) üzerinden arayüzden bağımsız yürüten motor.

  * **`resolve_local_source_dir(src_parts, get_shell, local_dir_cache, current_device)`**
    * **İşlevi:** Yerel/USB disk görevleri için kaynak klasörün gerçek dosya sistemi yolunu önbellekli döndürür.
    * **Parametreler:**
      * `src_parts`: Kaynak dosyayı içeren klasörün cihaz kökünden itibaren yol parçaları listesi.
      * `get_shell`: İş parçacığına özgü Windows Shell COM nesnesini döndüren çağrılabilir fonksiyon.
      * `local_dir_cache`: Çözümlenmiş yerel kaynak klasör yollarını önbellekte tutan sözlük.
      * `current_device`: Aktif seçili kaynak cihazı tanımlayan sözlük (`name`, `path`, `type`, `usb_key`).

  * **`_resolve_task_source(cls, task, src_parts, file_name, get_shell, local_dir_cache, folder_cache, folder_items_cache, current_device)`**
    * **İşlevi:** Kopyalama görevi için (local_dir, src_file_path, source_item) üçlüsünü çözümler.
    * **Parametreler:**
      * `task`: Göreve ait başlık, durum, kategori vb. alanları içeren veri sözlüğü veya demeti.
      * `src_parts`: Kaynak dosyayı içeren klasörün cihaz kökünden itibaren yol parçaları listesi.
      * `file_name`: İşlem yapılacak, filtrelenecek veya kopyalanacak dosyanın adı.
      * `get_shell`: İş parçacığına özgü Windows Shell COM nesnesini döndüren çağrılabilir fonksiyon.
      * `local_dir_cache`: Çözümlenmiş yerel kaynak klasör yollarını önbellekte tutan sözlük.
      * `folder_cache`: MTP klasör COM nesnelerini yol anahtarıyla önbellekte tutan sözlük.
      * `folder_items_cache`: MTP klasör içi öğe listelerini önbellekte tutan sözlük.
      * `current_device`: Aktif seçili kaynak cihazı tanımlayan sözlük (`name`, `path`, `type`, `usb_key`).

  * **`run(cls, db, current_device, tasks, session_id, profile_name, profile_options, session_dt_str, retry_count, retry_delay_sec, pause_event, cancel_check, paused_seconds_fn, status_cb, row_cb)`**
    * **İşlevi:** Görev listesini sırayla kopyalar, sürümleri arşivler, toplu log yazar ve CopySessionResult döndürür.
    * **Parametreler:**
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
      * `current_device`: Aktif seçili kaynak cihazı tanımlayan sözlük (`name`, `path`, `type`, `usb_key`).
      * `tasks`: Kopyalanacak veya arka plan satır farkı hesaplanacak görevler listesi.
      * `session_id`: Kopyalama günlüklerinin ilişkilendirileceği `backup_sessions` kayıt kimliği (`int`).
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.
      * `session_dt_str`: Oturum ve sürüm arşivleme klasör adlarında kullanılacak zaman damgası dizesi.
      * `retry_count`: Başarısız kopyalama işlemlerinde uygulanacak maksimum yeniden deneme sayısı (`int`).
      * `retry_delay_sec`: Yeniden denemeler arasında beklenecek saniye cinsinden süre (`int`).
      * `pause_event`: Duraklatma/devam etme durumunu kontrol eden `threading.Event` nesnesi.
      * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
      * `paused_seconds_fn`: Duraklatmada geçen toplam süreyi saniye olarak döndüren çağrılabilir fonksiyon.
      * `status_cb`: Genel kopyalama durum mesajlarını arayüze ileten geri çağırım fonksiyonu.
      * `row_cb`: Tekil dosya kopyalama sonucu oluştuğunda arayüz kuyruğunu besleyen geri çağırım fonksiyonu.

---

### [ib_duplicate_finder.py](ib_duplicate_finder.py)

**Modül Tanımı:** ib_duplicate_finder.py modülü işlevsel görevleri yerine getirir.

#### `DuplicateFinder` (Sınıf)

Yerel klasörlerde boyut + kısmi/tam SHA-256 hash ile çift (duplicate) dosyaları tespit eden sınıf.

  * **`_partial_hash(cls, file_path, fsize)`**
    * **İşlevi:** Dosyanın ilk ve son 64 KB bloklarından hızlı kısmi SHA-256 özeti hesaplar.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `fsize`: Dosyanın bayt cinsinden boyutu.

  * **`_full_hash(cls, file_path, cancel_check)`**
    * **İşlevi:** Dosyanın tamamı için SHA-256 özeti hesaplar.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `cancel_check`: İptal durumunu kontrol eden fonksiyon.

  * **`find_duplicates(cls, root_dirs, cancel_check, progress_cb)`**
    * **İşlevi:** Verilen yerel klasör ve/veya dosya yolu listesinde çift dosyaları bulur ve (gruplar, gereksiz_bayt) döndürür.
    * **Parametreler:**
      * `root_dirs`: Çift dosya araması yapılacak yerel klasör yolları listesi.
      * `cancel_check`: İptal durumunu kontrol eden fonksiyon.
      * `progress_cb`: Canlı tarama ilerleme mesajını ileten geri çağırım fonksiyonu.

---

### [ib_format_utils.py](ib_format_utils.py)

**Modül Tanımı:** COM/MTP bağımlılığı olmadan dosya boyutu, sayı, tarih biçimlendirme ve tek kaynak dosya türü haritası.

#### Bağımsız Fonksiyonlar

* **`get_file_type(ext)`**
  * **İşlevi:** Dosya uzantısından standart kategori adını ('Resim', 'Video', 'Belge', 'Dosya' vb.) döndürür.
  * **Parametreler:**
    * `ext`: Uzantı türü veya ikonu belirlenecek noktalı dosya uzantısı (örn. `".py"`).

* **`get_file_icon(ext)`**
  * **İşlevi:** Dosya uzantısından standart kategori emoji ikonunu döndürür.
  * **Parametreler:**
    * `ext`: Uzantı türü veya ikonu belirlenecek noktalı dosya uzantısı (örn. `".py"`).

* **`format_number_tr(value)`**
  * **İşlevi:** Tam sayıyı binlik ayıracı nokta olacak şekilde biçimlendirir (Örn: 1.234.567).
  * **Parametreler:**
    * `value`: Atanacak veya güncellenecek özellik değeri.

* **`format_file_size(size_bytes, turkish_locale)`**
  * **İşlevi:** Bayt cinsinden dosya boyutunu okunabilir metne (B/KB/MB/GB/TB/PB) çevirir.
  * **Parametreler:**
    * `size_bytes`: Bayt cinsinden dosya boyutu (`int`).
    * `turkish_locale`: Boyut metninde ondalık ayıracı olarak virgül kullanılıp kullanılmayacağını belirler (`bool`).

* **`parse_size_string(size_text)`**
  * **İşlevi:** Windows Shell'den dönen '4,82 MB' veya '120 KB' gibi metinleri bayt tam sayısına dönüştürür.
  * **Parametreler:**
    * `size_text`: Bayt sayısına dönüştürülecek okunabilir boyut metni (örn. `"10 MB"`).

* **`parse_datetime_safe(raw_value)`**
  * **İşlevi:** ISO veya boşluklu tarih/zaman metnini güvenli biçimde datetime nesnesine çevirir; geçersizse None döndürür.
  * **Parametreler:**
    * `raw_value`: Güvenli tarih-saat dönüşümü yapılacak ham tarih değeri (`str`, `datetime` vb.).

* **`format_timestamp_short(raw_value, include_seconds)`**
  * **İşlevi:** ISO zaman damgasını okunabilir 'YYYY-AA-GG SS:DD' (veya saniyeli) metnine dönüştürür.
  * **Parametreler:**
    * `raw_value`: Güvenli tarih-saat dönüşümü yapılacak ham tarih değeri (`str`, `datetime` vb.).
    * `include_seconds`: Kısa zaman damgası biçimlendirmesinde saniye bilgisinin gösterilip gösterilmeyeceğini belirler (`bool`).

* **`sort_items_by_type_and_extension(items, get_type, get_name, get_is_folder, reverse)`**
  * **İşlevi:** Öğe listesini önce ana tür, sonra uzantı, aynı uzantı içinde ise daima A'dan Z'ye dosya adına göre yerinde sıralar.
  * **Parametreler:**
    * `items`: Yerinde sıralanacak dosya/klasör öğe listesi (veya Treeview satır kimlikleri).
    * `get_type`: Her öğeden ana tür adını (örn. `'Belge'`, `'Dosya'`, `'Klasör'`) döndüren seçici fonksiyon.
    * `get_name`: Her öğeden dosya veya klasör adını döndüren seçici fonksiyon.
    * `get_is_folder`: Öğenin klasör olup olmadığını (`bool`) döndüren seçici fonksiyon.
    * `reverse`: Tür ve uzantı gruplarının azalan sırada (`True`) mı artan sırada (`False`) mı dizileceğini belirler.

* **`sort_file_list_items(items, col_key, reverse)`**
  * **İşlevi:** Ana sağ dosya listesi öğelerini verilen sütun anahtarına ('name'/'type'/'size'/'date') göre yerinde sıralar.
  * **Parametreler:**
    * `items`: Yerinde sıralanacak dosya ve klasör öğe sözlüklerinin listesi (`name`, `type`, `size_bytes`, `date`, `is_folder` anahtarlarını içerir).
    * `col_key`: Sıralama ölçütünü belirleyen sütun anahtarı (`'size'`, `'type'`, `'date'` veya diğer değerler için ada göre sıralama).
    * `reverse`: Azalan (ters) sırada sıralama yapılıp yapılmayacağını belirten mantıksal bayrak (varsayılan `False`).

---

### [ib_logger.py](ib_logger.py)

**Modül Tanımı:** ib_logger.py modülü işlevsel görevleri yerine getirir.

#### Bağımsız Fonksiyonlar

* **`_is_dir_writable(dir_path)`**
  * **İşlevi:** Belirtilen dizinin yazılabilir olup olmadığını güvenli biçimde test eder.
  * **Parametreler:**
    * `dir_path`: Yazılabilirlik kontrolü yapılacak klasör yolu.

* **`get_app_data_dir(base_dir)`**
  * **İşlevi:** Uygulama log/veri dizinini döndürür; kaynak dizin salt-okunursa %LOCALAPPDATA%\IntelligentBackup kullanır.
  * **Parametreler:**
    * `base_dir`: Uygulama veri veya günlük klasörünün oluşturulacağı temel dizin yolu.

* **`get_log_file_path(base_dir)`**
  * **İşlevi:** Uygulamanın dönen teknik hata günlüğü dosyasının (ib_app.log) tam yolunu döndürür.
  * **Parametreler:**
    * `base_dir`: Uygulama veri veya günlük klasörünün oluşturulacağı temel dizin yolu.

* **`_get_or_create_root_logger(target_path, is_default)`**
  * **İşlevi:** Verilen log dosyası için tek bir RotatingFileHandler'a sahip kök logger nesnesini döndürür.
  * **Parametreler:**
    * `target_path`: Günlük, CSV dışa aktarım veya JSON dosyasının yazılacağı hedef dosya yolu.
    * `is_default`: Açılan günlük dosyasının varsayılan uygulama günlüğü olup olmadığını belirten bayrak (`bool`).

* **`get_logger(name, log_path)`**
  * **İşlevi:** Tekil kök RotatingFileHandler üzerinden kayıt yazan merkezi uygulama logger nesnesini döndürür.
  * **Parametreler:**
    * `name`: Kategori, etiket veya font gibi öğelere atanan tanımlayıcı ad.
    * `log_path`: Oluşturulacak veya işleyicileri kapatılacak günlük (`.log`) dosyasının yolu.

* **`close_logger_handlers(log_path)`**
  * **İşlevi:** Belirtilen log dosyasına bağlı kök RotatingFileHandler tanıtıcılarını güvenle kapatır ve serbest bırakır.
  * **Parametreler:**
    * `log_path`: Oluşturulacak veya işleyicileri kapatılacak günlük (`.log`) dosyasının yolu.

---

### [ib_models.py](ib_models.py)

**Modül Tanımı:** Yedekleme profilleri, kuralları, USB donanım kimlikleri, görevleri ve oturum sonuçları için tipli dataclass modelleri.

#### `UsbIdentity` (Sınıf)

Bir USB sürücü bölümünün donanım seri numarası ve birim bilgilerini taşıyan tipli veri modeli.

  * **`from_dict(cls, data)`**
    * **İşlevi:** Sözlük verisinden UsbIdentity örneği oluşturur.
    * **Parametreler:**
      * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.

  * **`to_dict(self)`**
    * **İşlevi:** UsbIdentity örneğini veritabanı ve JSON uyumlu sözlüğe dönüştürür.

#### `ProfileRule` (Sınıf)

Bir yedekleme profilindeki tekil kaynak-hedef kuralını temsil eden tipli veri modeli.

  * **`from_dict(cls, data)`**
    * **İşlevi:** Sözlük verisinden ProfileRule örneği oluşturur.
    * **Parametreler:**
      * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.

  * **`to_dict(self)`**
    * **İşlevi:** ProfileRule örneğini veritabanı/JSON uyumlu sözlüğe dönüştürür.

#### `BackupProfile` (Sınıf)

Yedekleme profilinin meta verilerini, seçeneklerini ve kurallarını tutan tipli veri modeli.

  * **`from_dict(cls, data)`**
    * **İşlevi:** Sözlük verisinden BackupProfile örneği oluşturur.
    * **Parametreler:**
      * `data`: Profil ve kurallarını içeren sözlük verisi.

  * **`to_dict(self)`**
    * **İşlevi:** BackupProfile örneğini JSON dışa aktarım uyumlu sözlüğe dönüştürür.

#### `CopySessionResult` (Sınıf)

Bir yedekleme kopyalama oturumunun özet sonuç metriklerini tutan tipli veri modeli.

---

---

### [ib_mtp_service.py](ib_mtp_service.py)

**Modül Tanımı:** MTP cihazların tespiti, yerel disklerin taranması, Windows Shell COM klasör çözümlemesi ve MTP dosya boyutlarının güvenilir şekilde okunmasını sağlayan servis modülüdür.

#### `MTPService` (Sınıf)

MTP cihazları, yerel disk sürücüleri ve Windows Shell COM klasör işlemlerini yöneten servis sınıfıdır.

  * **`clear_usb_drive_cache()`**
    * **İşlevi:** Sürücü harfi USB tespit ve donanım kimliği önbelleğini temizler.

  * **`is_usb_drive(drive_letter_or_path)`**
    * **İşlevi:** Verilen sürücü harfinin (Örn: 'D' veya 'D:\') USB bellek veya harici USB disk olup olmadığını tespit eder.
    * **Parametreler:**
      * `drive_letter_or_path`: Kontrol edilecek sürücü harfi, sürücü kök yolu veya etiket metni.

  * **`extract_drive_letter(text)`**
    * **İşlevi:** Verilen sürücü adından veya yolundan ('C:', 'DMAG (C:)') büyük harfli sürücü harfini çıkarır.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

  * **`resolve_local_dir_from_parts(cls, src_parts, shell, current_device)`**
    * **İşlevi:** Yol parçalarından yerel dosya sistemi klasörünü çözer; yerelleştirilmiş adlarda Shell COM kullanır.
    * **Parametreler:**
      * `src_parts`: Kaynak klasörün yol parçalarından oluşan liste veya demet.
      * `shell`: Opsiyonel mevcut `Shell.Application` COM nesnesi.
      * `current_device`: Opsiyonel aktif cihaz sözlüğü.

  * **`detect_source_type_from_parts(cls, source_path_parts, current_device)`**
    * **İşlevi:** Kaynak klasör yolu dizisinden veya aktif cihazdan kaynak türünü ('USB', 'DISK' veya 'MTP') belirler.
    * **Parametreler:**
      * `source_path_parts`: Kaynak klasörün parçalara ayrılmış hiyerarşik yol listesi.
      * `current_device`: Aktif seçili cihaz sözlüğü (isteğe bağlı).

  * **`get_mtp_devices()`**
    * **İşlevi:** MTP (Media Transfer Protocol) cihazlarını PowerShell olmadan Windows COM/WMI ile bul.

  * **`get_available_drives(cls)`**
    * **İşlevi:** Sistemdeki tüm kullanılabilir yerel diskleri (DISK), USB diskleri (USB) ve MTP cihazları listele.

  * **`_find_child_folder(cls, folder_obj, target_name)`**
    * **İşlevi:** Verilen COM klasör nesnesi içinde adı (büyük/küçük harf duyarsız) eşleşen alt klasör nesnesini döndürür.
    * **Parametreler:**
      * `folder_obj`: İçeriği taranacak veya alt klasörü aranacak Windows Shell COM klasör nesnesi.
      * `target_name`: MTP klasöründe kopyalanması beklenen veya aranan hedef dosya/klasör adı.

  * **`_resolve_shell_subpath(shell, root_path, sub_parts)`**
    * **İşlevi:** Yerelleştirilmiş Windows klasör adlarını (ör. Kullanıcılar -> Users) Shell COM üzerinden çözümler.
    * **Parametreler:**
      * `shell`: Windows `Shell.Application` COM nesnesi.
      * `root_path`: Başlangıç sürücü veya kök dizin yolu (ör. `C:\`).
      * `sub_parts`: Çözümlenecek alt klasör adları listesi.

  * **`resolve_folder_object(shell, current_device, path_parts)`**
    * **İşlevi:** Klasör yolundan COM folder objesi alır (Yerel/USB disk yoluysa doğrudan, değilse MTP cihazlardan çözümler).
    * **Parametreler:**
      * `shell`: Windows `Shell.Application` COM nesnesi.
      * `current_device`: Seçili olan cihazın ad, yol ve tür (`MTP`, `USB`, `DISK`) bilgilerini içeren sözlük.
      * `path_parts`: Çözümlenecek klasörün hiyerarşik yol dizisi.

  * **`extract_item_size_bytes(item, parent_folder)`**
    * **İşlevi:** MTP veya disk üzerindeki bir COM dosya öğesinin bayt cinsinden boyutunu çok kademeli olarak okur.
    * **Parametreler:**
      * `item`: Boyutu okunacak olan Windows Shell COM dosya öğesi.
      * `parent_folder`: `GetDetailsOf` yedek sorgusu için dosyanın içinde bulunduğu üst COM klasör nesnesi.

  * **`parse_size_string(size_text)`**
    * **İşlevi:** Windows Shell'den dönen '4,82 MB' veya '120 KB' gibi metinleri bayt tam sayısına dönüştürür.
    * **Parametreler:**
      * `size_text`: Boyut bilgisini içeren biçimlendirilmiş metin dizesi.

  * **`extract_item_mtime(item)`**
    * **İşlevi:** COM öğesinin değiştirilme zamanını (timestamp) okur; okunamazsa None döndürür.
    * **Parametreler:**
      * `item`: Değiştirilme tarihi okunacak olan COM dosya öğesi.

  * **`extract_item_date_str(item, parent_folder)`**
    * **İşlevi:** COM öğesinin değiştirilme tarihini okunabilir 'YYYY-AA-GG SS:DD' biçiminde döndürür.
    * **Parametreler:**
      * `item`: Tarihi okunacak olan Windows Shell COM klasör veya dosya öğesi.
      * `parent_folder`: `GetDetailsOf` yedek sorgusu için öğenin bulunduğu üst COM klasör nesnesi.

  * **`get_file_type(cls, ext)`**
    * **İşlevi:** Dosya uzantısından dosya türünü (Video, Resim, Ses, Dosya) belirler.
    * **Parametreler:**
      * `ext`: Nokta karakteri dahil küçük harfli dosya uzantısı.

  * **`get_file_icon(cls, ext)`**
    * **İşlevi:** Dosya uzantısına uygun görsel emoji ikonunu belirler.
    * **Parametreler:**
      * `ext`: Nokta karakteri dahil küçük harfli dosya uzantısı.

  * **`copy_item_reliable(cls, dest_folder_obj, source_item, dest_dir, file_name, timeout_sec, poll_interval, stable_rounds, expected_size, flags)`**
    * **İşlevi:** MTP/COM öğesini CopyHere ile sessiz kopyalar ve hedef dosyanın boyutu/kilidi sabitlenene kadar bekler.
    * **Parametreler:**
      * `dest_folder_obj`: Windows Shell COM hedef klasör nesnesi (`Folder`).
      * `source_item`: Gelişmiş boyut/tarih filtrelerinden geçirilecek kaynak dosya öğesi.
      * `dest_dir`: Dosyanın kopyalanacağı veya geçici olarak indirileceği yerel hedef klasör yolu.
      * `file_name`: İşlem yapılacak, filtrelenecek veya kopyalanacak dosyanın adı.
      * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).
      * `poll_interval`: Kopyalama/hazırlama kararlılık kontrolü adımları arasındaki saniye cinsinden bekleme süresi (`float`).
      * `stable_rounds`: Dosya boyutunun değişmeden sabit kaldığının doğrulanacağı ardışık kontrol sayısı (`int`).
      * `expected_size`: Kopyalanan dosyanın bayt cinsinden beklenen tam boyutu (`int`).
      * `flags`: Shell COM `CopyHere` çağrısına iletilecek Windows işlem bayrakları (`int`).

  * **`fetch_item_to_temp(cls, device, folder_parts, file_name, dest_dir, timeout_sec, poll_interval)`**
    * **İşlevi:** MTP cihazındaki tekil bir dosyayı verilen geçici klasöre kopyalar ve oluşan yerel dosya yolunu döndürür.
    * **Parametreler:**
      * `device`: İşlem yapılacak cihazı tanımlayan cihaz sözlüğü.
      * `folder_parts`: MTP cihazı kökünden hedef klasöre uzanan klasör adları listesi.
      * `file_name`: İşlem yapılacak, filtrelenecek veya kopyalanacak dosyanın adı.
      * `dest_dir`: Dosyanın kopyalanacağı veya geçici olarak indirileceği yerel hedef klasör yolu.
      * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).
      * `poll_interval`: Kopyalama/hazırlama kararlılık kontrolü adımları arasındaki saniye cinsinden bekleme süresi (`float`).

  * **`format_file_size(size_bytes)`**
    * **İşlevi:** Bayt cinsinden dosya boyutunu okunabilir formata (B, KB, MB, GB) çevirir.
    * **Parametreler:**
      * `size_bytes`: Biçimlendirilecek olan bayt cinsinden sayısal dosya boyutu.

  * **`get_item_real_name(cls, item)`**
    * **İşlevi:** COM öğesinin gerçek adını döndürür; dosya sistemi dosyalarında (`.url`/`.lnk` vb.) gizli uzantıyı `Path` üzerinden korur.
    * **Parametreler:**
      * `item`: Adı okunacak Windows Shell `FolderItem` COM nesnesi.

  * **`is_real_folder(cls, item)`**
    * **İşlevi:** Windows Shell öğesinin gerçekten bir klasör mü yoksa arşiv dosyası mı olduğunu belirler.
    * **Parametreler:**
      * `item`: Denetlenecek Windows Shell `FolderItem` COM nesnesi.

  * **`has_subfolders(cls, item)`**
    * **İşlevi:** Verilen Shell klasör öğesinin ağaçta gösterilecek alt klasörü olup olmadığını kontrol eder.
    * **Parametreler:**
      * `item`: Alt klasörleri kontrol edilecek Windows Shell `FolderItem` COM nesnesi.

#### Bağımsız Fonksiyonlar

* **`_get_typed_kernel32()`**
  * **İşlevi:** Win32 kernel32 fonksiyonları için 64-bit uyumlu argtypes/restype tanımlı güvenli WinDLL örneği döndürür.

* **`com_shell(existing_shell)`**
  * **İşlevi:** Windows Shell.Application COM nesnesini güvenli CoInitialize/CoUninitialize yaşam döngüsüyle sağlar.
  * **Parametreler:**
    * `existing_shell`: Varsa yeniden kullanılacak mevcut Windows Shell COM nesnesi.

---

### [ib_properties_export.py](ib_properties_export.py)

**Modül Tanımı:** ib_properties_export.py modülü işlevsel görevleri yerine getirir.

#### `PropertiesExporter` (Sınıf)

Klasör Özellikleri tarama sonuçlarını Panoya, Excel uyumlu CSV'ye ve modern HTML raporuna aktaran sınıf.

  * **`_sanitize_csv_cell(val)`**
    * **İşlevi:** Excel/Calc formül enjeksiyonuna karşı tehlikeli önek (=, +, -, @, tab, CR) taşıyan hücreleri sterilize eder.
    * **Parametreler:**
      * `val`: CSV hücresine yazılacak ham değer.

  * **`build_clipboard_summary(cls, folder_title, loc_str, stats)`**
    * **İşlevi:** Tarama özetini panoya kopyalanabilir düz metin olarak oluşturur.
    * **Parametreler:**
      * `folder_title`: İncelenen klasör veya seçili öğe grubu başlığı.
      * `loc_str`: Klasörün üst konum yolu metni.
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.

  * **`export_csv(cls, file_path, folder_title, loc_str, stats, duplicate_groups, wasted_bytes)`**
    * **İşlevi:** Tüm istatistik ve tabloları UTF-8 BOM (Excel uyumlu) CSV dosyasına yazar.
    * **Parametreler:**
      * `file_path`: Oluşturulacak CSV dosyasının tam yolu.
      * `folder_title`: İncelenen klasör veya seçili öğe grubu başlığı.
      * `loc_str`: Klasörün üst konum yolu metni.
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.
      * `duplicate_groups`: Varsa bulunan çift dosya grupları listesi.
      * `wasted_bytes`: Çift kopyaların kapladığı gereksiz toplam bayt miktarı.

  * **`export_html(cls, file_path, folder_title, loc_str, stats, duplicate_groups, wasted_bytes)`**
    * **İşlevi:** Koyu/modern CSS tasarımlı tek dosyalık HTML analiz raporu üretir.
    * **Parametreler:**
      * `file_path`: Oluşturulacak HTML dosyasının tam yolu.
      * `folder_title`: İncelenen klasör veya seçili öğe grubu başlığı.
      * `loc_str`: Klasörün üst konum yolu metni.
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.
      * `duplicate_groups`: Varsa bulunan çift dosya grupları listesi.
      * `wasted_bytes`: Çift kopyaların kapladığı gereksiz toplam bayt miktarı.

---

### [ib_properties_scanner.py](ib_properties_scanner.py)

**Modül Tanımı:** ib_properties_scanner.py modülü işlevsel görevleri yerine getirir.

#### `PropertiesScanner` (Sınıf)

Klasör Özellikleri için yerel disk (os.scandir) ve MTP (Shell COM) taramasını tek geçişte yürüten motor.

  * **`create_empty_stats()`**
    * **İşlevi:** Tüm özet, alt klasör, Top-N, uzantı, yaş/boyut grubu, sağlık sayaçları ve hafif scanned_files listesini başlatır.

  * **`is_backup_excluded_folder(folder_name)`**
    * **İşlevi:** Yedekleme analizinde atlanan nokta ile başlayan veya sistem klasörü olup olmadığını kontrol eder.
    * **Parametreler:**
      * `folder_name`: Kontrol edilecek klasör adı.

  * **`is_hidden_or_system_stat(st_obj)`**
    * **İşlevi:** Windows stat bilgisinden Hidden veya System özniteliğini kontrol eder.
    * **Parametreler:**
      * `st_obj`: `os.stat` veya `DirEntry.stat` sonucu dönen stat nesnesi.

  * **`record_file_metrics(cls, stats, name, fsize, mtime_ts, d_str, rel_path, full_path, top_sub, in_excluded, in_hidden, ftype_override, sim_cfg)`**
    * **İşlevi:** Tek bir dosyanın boyut, tür, uzantı, yaş, Top-50, sağlık metriklerini ve TreeMap detay kaydını istatistiklere işler.
    * **Parametreler:**
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.
      * `name`: Dosyanın adı.
      * `fsize`: Dosyanın bayt cinsinden boyutu.
      * `mtime_ts`: Dosyanın Unix epoch değiştirilme zamanı.
      * `d_str`: Biçimlendirilmiş tarih metni (`YYYY-MM-DD HH:MM`).
      * `rel_path`: Dosyanın taranan kök klasöre göre göreli yolu.
      * `full_path`: Yerel diskteki tam dosya yolu (MTP için boş).
      * `top_sub`: Dosyanın bağlı olduğu 1. seviye alt klasör adı.
      * `in_excluded`: Dosyanın `.Klasör` veya sistem klasörü altında olup olmadığı.
      * `in_hidden`: Dosyanın `Hidden` veya `System` özniteliğine sahip olup olmadığı.
      * `ftype_override`: Varsa hazır belirlenmiş dosya türü etiketi.
      * `sim_cfg`: Aktif profil veya manuel maske simülasyon ayarları sözlüğü.

  * **`_matches_sim_cfg(name, rel_path, fsize, mtime_ts, in_excluded, in_hidden, sim_cfg)`**
    * **İşlevi:** Dosyanın aktif profil veya manuel maske simülasyon kurallarına uyup uymadığını kontrol eder.
    * **Parametreler:**
      * `name`: Dosyanın adı.
      * `rel_path`: Dosyanın göreli yolu.
      * `fsize`: Dosyanın bayt cinsinden boyutu.
      * `mtime_ts`: Dosyanın Unix epoch değiştirilme zamanı.
      * `in_excluded`: Dosyanın `.Klasör` veya sistem klasörü altında olup olmadığı.
      * `in_hidden`: Dosyanın `Hidden` veya `System` özniteliğine sahip olup olmadığı.
      * `sim_cfg`: Simülasyon filtre ayarları sözlüğü.

  * **`scan_local_dir(cls, dir_path, stats, initial_excluded, initial_hidden, cancel_check, progress_cb, root_label, sim_cfg)`**
    * **İşlevi:** Yerel veya USB diskteki klasörü ve tüm alt klasörlerini özyinelemeli tarar.
    * **Parametreler:**
      * `dir_path`: Taranacak yerel klasör yolu.
      * `stats`: İstatistiklerin biriktirildiği sözlük.
      * `initial_excluded`: Başlangıç klasörünün `.Klasör` / sistem klasörü olup olmadığı.
      * `initial_hidden`: Başlangıç klasörünün `Hidden` / `System` özniteliğine sahip olup olmadığı.
      * `cancel_check`: İptal durumunu döndüren kontrol fonksiyonu.
      * `progress_cb`: Canlı ilerleme güncelleme geri çağırım fonksiyonu.
      * `root_label`: Çoklu öğe taramasında göreli yol öneki.
      * `sim_cfg`: Aktif profil veya manuel maske simülasyon ayarları sözlüğü.

  * **`scan_com_folder(cls, folder_obj, stats, initial_excluded, cancel_check, progress_cb, root_label, sim_cfg)`**
    * **İşlevi:** MTP (Windows Shell COM) klasörünü ve tüm alt klasörlerini özyinelemeli tarar.
    * **Parametreler:**
      * `folder_obj`: Taranacak Windows Shell COM klasör nesnesi.
      * `stats`: İstatistiklerin biriktirildiği sözlük.
      * `initial_excluded`: Başlangıç klasörünün `.Klasör` / sistem klasörü olup olmadığı.
      * `cancel_check`: İptal durumunu döndüren kontrol fonksiyonu.
      * `progress_cb`: Canlı ilerleme güncelleme geri çağırım fonksiyonu.
      * `root_label`: Çoklu öğe taramasında göreli yol öneki.
      * `sim_cfg`: Aktif profil veya manuel maske simülasyon ayarları sözlüğü.

---

### [ib_safety_utils.py](ib_safety_utils.py)

**Modül Tanımı:** ib_safety_utils.py modülü işlevsel görevleri yerine getirir.

#### `SingleInstanceLock` (Sınıf)

Windows adlandırılmış mutex kullanarak uygulamanın aynı anda birden fazla kez açılmasını engelleyen kilit sınıfı.

  * **`__init__(self, mutex_name)`**
    * **İşlevi:** Tek örnek kilidini verilen Windows mutex adıyla başlatır.
    * **Parametreler:**
      * `mutex_name`: Oluşturulacak adlandırılmış Windows mutex kimliği.

  * **`acquire(self)`**
    * **İşlevi:** Mutex kilidini almayı dener; uygulama zaten açıksa False, ilk örnekse True döndürür.

  * **`release(self)`**
    * **İşlevi:** Alınmış Windows mutex tanıtıcısını serbest bırakır.

#### Bağımsız Fonksiyonlar

* **`safe_normpath(path)`**
  * **İşlevi:** Verilen yolu normalize eder; boş metin verildiğinde '.' yerine boş dize '' döndürür.
  * **Parametreler:**
    * `path`: Normalleştirilecek veya güvenlik/öznitelik kontrolünden geçirilecek dosya/klasör yolu.

* **`resolve_app_local_file_path(app, item_name, device)`**
  * **İşlevi:** Ana pencere bağlamındaki yerel/USB klasörden seçili dosyanın tam yerel yolunu çözümler.
  * **Parametreler:**
    * `item_name`: Yerel dosya yolu çözümlenecek dosya veya klasör adı.
    * `device`: İşlem yapılacak cihazı tanımlayan cihaz sözlüğü.

* **`normalize_rel_path(rel_path)`**
  * **İşlevi:** Göreli dosya/klasör yolunu Windows ayırıcısıyla normalize eder ve başlangıç ayırıcılarını temizler.
  * **Parametreler:**
    * `rel_path`: Kaynak köke göre normalleştirilecek veya şablona aktarılacak göreli dosya yolu.

* **`sanitize_single_filename(name)`**
  * **İşlevi:** COM/MTP kaynaklı tekil dosya/klasör adının yol ayracı, sürücü öneki veya '..' içermediğini doğrular.
  * **Parametreler:**
    * `name`: Kategori, etiket veya font gibi öğelere atanan tanımlayıcı ad.

* **`send_to_recycle_bin(file_path)`**
  * **İşlevi:** Windows üzerinde dosyayı kalıcı silmek yerine SHFileOperationW (FOF_ALLOWUNDO) ile Geri Dönüşüm Kutusu'na gönderir.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

* **`is_reparse_or_symlink(path)`**
  * **İşlevi:** Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür.
  * **Parametreler:**
    * `path`: Normalleştirilecek veya güvenlik/öznitelik kontrolünden geçirilecek dosya/klasör yolu.

* **`is_windows_reserved_name(name)`**
  * **İşlevi:** Verilen dosya veya klasör adının Windows tarafından ayrılmış aygıt adlarından (CON, NUL vb.) biri olup olmadığını döndürür.
  * **Parametreler:**
    * `name`: Denetlenecek dosya veya klasör adı.

* **`is_system_or_excluded_folder(folder_name, skip_dot)`**
  * **İşlevi:** Klasör adının yedekleme/tarama dışında bırakılan nokta veya Windows sistem klasörü olup olmadığını döndürür.
  * **Parametreler:**
    * `folder_name`: Sistem veya gizli/hariç tutulan klasör kontrolü yapılacak klasör adı.
    * `skip_dot`: Nokta (`.`) ile başlayan gizli klasörlerin de hariç tutulup tutulmayacağını belirler (`bool`).

* **`is_hidden_or_system_stat(st_obj)`**
  * **İşlevi:** Windows stat sonucundan Hidden veya System özniteliğinin varlığını döndürür.
  * **Parametreler:**
    * `st_obj`: `os.stat` veya `os.scandir` çağrısından dönen dosya durum (`stat_result`) nesnesi.

* **`is_hidden_or_system_path(path)`**
  * **İşlevi:** Verilen dosya sistemi yolunun Windows Hidden veya System özniteliğine sahip olup olmadığını döndürür.
  * **Parametreler:**
    * `path`: Normalleştirilecek veya güvenlik/öznitelik kontrolünden geçirilecek dosya/klasör yolu.

* **`validate_windows_path_length(path, limit)`**
  * **İşlevi:** Dosya veya klasör tam yolunun Windows MAX_PATH karakter sınırını aşıp aşmadığını doğrular.
  * **Parametreler:**
    * `path`: Uzunluğu denetlenecek tam dosya veya klasör yolu.
    * `limit`: İzin verilen azami karakter sınırı (varsayılan `260`).

* **`is_circular_backup_path(source_dir, target_dir)`**
  * **İşlevi:** Hedef klasörün kaynak klasörle aynı ya da onun alt klasörü olup olmadığını (döngüsel yedekleme) kontrol eder.
  * **Parametreler:**
    * `source_dir`: Kaynak klasör yolu.
    * `target_dir`: Hedef klasör yolu.

* **`_find_existing_ancestor(path_str)`**
  * **İşlevi:** Disk boş alanı sorgusu için verilen yolun veya mevcut en yakın üst dizininin yolunu döndürür.
  * **Parametreler:**
    * `path_str`: Üst dizini aranacak hedef dosya veya klasör yolu.

* **`check_disk_space_for_tasks(dest_size_pairs, safety_margin)`**
  * **İşlevi:** Hedef sürücülerde planlanan kopyalama/geri yükleme için yeterli boş alan olup olmadığını kontrol eder.
  * **Parametreler:**
    * `dest_size_pairs`: `(hedef_dizin, bayt_boyutu)` çiftlerinden oluşan yinelenebilir koleksiyon.
    * `safety_margin`: Toplam gereken alana eklenecek oransal güvenlik payı (varsayılan `0.05`).

* **`atomic_copy_file(src_path, dst_path)`**
  * **İşlevi:** Yerel dosyayı önce geçici '.ib_tmp_' dosyasına kopyalar, boyutunu doğrular ve atomik olarak hedefe taşır.
  * **Parametreler:**
    * `src_path`: Kopyalanacak kaynak yerel dosyanın tam yolu.
    * `dst_path`: Atomik olarak yazılacak hedef dosyanın tam yolu.

* **`get_session_preview_dir()`**
  * **İşlevi:** Bu uygulama oturumuna özel geçici önizleme klasörünü oluşturur ve kapanışta otomatik temizlik kaydeder.

* **`cleanup_session_preview_dir()`**
  * **İşlevi:** Oturum boyunca oluşturulan geçici önizleme klasörünü ve içindeki hassas dosyaları güvenli şekilde temizler.

* **`is_dangerous_executable(file_path)`**
  * **İşlevi:** Verilen dosya yolunun Windows'ta doğrudan kod çalıştırabilen tehlikeli bir uzantıya sahip olup olmadığını döndürür.
  * **Parametreler:**
    * `file_path`: Uzantısı denetlenecek dosya yolu.

* **`confirm_open_executable(file_path, parent)`**
  * **İşlevi:** Çalıştırılabilir uzantılı bir dosya açılmadan önce kullanıcıdan açık güvenlik onayı alır.
  * **Parametreler:**
    * `file_path`: Açılmak istenen dosyanın tam yolu.
    * `parent`: Onay penceresinin bağlı olacağı üst pencere referansı.

* **`safe_open_file(file_path, parent, show_errors)`**
  * **İşlevi:** Dosya veya klasörü çalıştırılabilir güvenlik onayından geçirerek varsayılan Windows uygulamasıyla güvenli biçimde açar.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
    * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
    * `show_errors`: Dosya açılamadığında kullanıcıya hata mesaj penceresi gösterilip gösterilmeyeceğini belirler (`bool`).

* **`reveal_in_explorer(file_path)`**
  * **İşlevi:** Verilen dosya veya klasörü Windows Gezgini içinde seçili olarak gösterir (boşluklu ve özel karakterli yollar dahil).
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

* **`compute_file_sha256(file_path, max_mb, cancel_check, chunk_size)`**
  * **İşlevi:** Belirtilen yerel dosyanın SHA-256 özetini parçalı okuma ile hesaplar; boyut aşımında 'OVERSIZE', iptalde None döndürür.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
    * `max_mb`: SHA-256 hesaplamasının atlanacağı megabayt cinsinden maksimum dosya boyutu sınırı (`int`).
    * `cancel_check`: İşlemin kullanıcı tarafından iptal edilip edilmediğini döndüren çağrılabilir kontrol fonksiyonu.
    * `chunk_size`: SHA-256 özeti hesaplanırken dosyanın okunacağı bayt cinsinden blok boyutu (`int`).

* **`check_sqlite_integrity(db_path)`**
  * **İşlevi:** Verilen SQLite veritabanında PRAGMA integrity_check çalıştırır; (sağlıklı_mı, detay) döndürür.
  * **Parametreler:**
    * `db_path`: SQLite veritabanı dosyasının mutlak veya göreceli dosya yolu.

* **`recover_corrupted_sqlite_db(db_path)`**
  * **İşlevi:** Bozuk SQLite dosyasını .corrupt yedeğine taşır; varsa sağlıklı .bak dosyasından geri yükler.
  * **Parametreler:**
    * `db_path`: SQLite veritabanı dosyasının mutlak veya göreceli dosya yolu.

* **`ensure_sqlite_db_healthy(db_path)`**
  * **İşlevi:** Mevcut SQLite veritabanı bozuksa otomatik karantinaya alır ve sağlıklı .bak yedeğinden kurtarır.
  * **Parametreler:**
    * `db_path`: SQLite veritabanı dosyasının mutlak veya göreceli dosya yolu.

---

### [ib_template_engine.py](ib_template_engine.py)

**Modül Tanımı:** ib_template_engine.py modülü işlevsel görevleri yerine getirir.

#### `_SafeRegexProxy` (Sınıf)

Python hedef kuralları için yalnızca güvenli regex işlemlerini sunan kısıtlı vekil sınıf.

#### Bağımsız Fonksiyonlar

#### `TemplateEngine` (Sınıf)

Hedef klasör için dinamik token şablonlarını ve çok satırlı Python kurallarını değerlendiren motor.

  * **`sanitize_rel_path(rel_path)`**
    * **İşlevi:** Üretilen göreli klasör yolunu Windows için güvenli ve geçerli hale getirir.
    * **Parametreler:**
      * `rel_path`: Temizlenecek göreli hedef klasör yolu metni.

  * **`get_size_bucket(size_bytes)`**
    * **İşlevi:** Dosya boyutuna göre okunabilir boyut grubu etiketi döndürür.
    * **Parametreler:**
      * `size_bytes`: Dosyanın bayt cinsinden boyutu.

  * **`_get_cached_user_and_pc(cls)`**
    * **İşlevi:** İşletim sistemi kullanıcı adı ve bilgisayar adını oturum boyunca tek sefer önbellekler.

  * **`build_context(cls, file_name, size_bytes, dt, device, device_type, profile, src_folder, rel_path, run_dt, usb_name, usb_serial)`**
    * **İşlevi:** Şablon ve Python kodu değerlendirmesi için bağlam sözlüğü oluşturur.
    * **Parametreler:**
      * `file_name`: İşlem yapılacak, filtrelenecek veya kopyalanacak dosyanın adı.
      * `size_bytes`: Bayt cinsinden dosya boyutu (`int`).
      * `dt`: Dosyanın değiştirilme zamanını temsil eden `datetime` nesnesi.
      * `device`: İşlem yapılacak cihazı tanımlayan cihaz sözlüğü.
      * `device_type`: Yedeklenen veya şablon bağlamına aktarılan cihaz türü (`"MTP"`, `"USB"`, `"DISK"`).
      * `profile`: Aktif yedekleme profilinin adı veya profil bağlam bilgisi.
      * `src_folder`: Şablon değişkenlerinde kullanılacak kaynak klasör adı.
      * `rel_path`: Kaynak köke göre normalleştirilecek veya şablona aktarılacak göreli dosya yolu.
      * `run_dt`: Yedekleme oturumunun çalışma zamanını temsil eden `datetime` nesnesi.
      * `usb_name`: Şablon bağlamına aktarılacak takılı USB biriminin etiketi/adı.
      * `usb_serial`: Şablon bağlamına aktarılacak takılı USB aygıtının donanım seri numarası.

  * **`render_tokens(cls, template_str, ctx)`**
    * **İşlevi:** Süslü parantezli dinamik değişkenleri bağlam değerleriyle değiştirir.
    * **Parametreler:**
      * `template_str`: Değişken yer tutucuları çözümlenecek dinamik hedef şablon metni.
      * `ctx`: Şablon yer tutucularının ve Python kurallarının çalıştığı dosya/cihaz bağlam sözlüğü.

  * **`validate_python_rule_ast(code_str, mode)`**
    * **İşlevi:** Python hedef kuralını AST düzeyinde denetleyip güvensiz düğüm, dunder öznitelik ve yasaklı isimleri engeller.
    * **Parametreler:**
      * `code_str`: Doğrulanacak veya derlenecek özel Python kural kodu metni.
      * `mode`: Doğrulama modu (`"filter"` veya `"target"`).

  * **`compile_python_rule(cls, code_str)`**
    * **İşlevi:** Çok satırlı Python kodunu veya tek satırlı ifadeyi AST güvenlik denetiminden geçirip derler.
    * **Parametreler:**
      * `code_str`: Doğrulanacak veya derlenecek özel Python kural kodu metni.

  * **`format_python_rule_error(exc, code_str)`**
    * **İşlevi:** Python kuralı derleme veya çalışma hatalarını teknik traceback olmadan sade Türkçe mesaja dönüştürür.
    * **Parametreler:**
      * `exc`: Yakalanan istisna nesnesi.
      * `code_str`: Kullanıcının düzenlediği Python kural kodu metni.

  * **`run_python_rule(cls, compiled_pair, ctx, capture_output)`**
    * **İşlevi:** AST ile doğrulanmış Python kuralını kısıtlı sandbox ortamında çalıştırır ve (temiz_yol, stdout_metni) döndürür.
    * **Parametreler:**
      * `compiled_pair`: Derlenmiş özel Python kuralına ait `(code_obj, meta)` veya AST/bytecode çifti.
      * `ctx`: Şablon yer tutucularının ve Python kurallarının çalıştığı dosya/cihaz bağlam sözlüğü.
      * `capture_output`: Özel Python kuralı çalışırken `stdout` çıktısının yakalanıp yakalanmayacağını belirler (`bool`).

  * **`resolve_dest_folder(cls, base_dest_dir, rule_target_dir, ctx, profile_options, compiled_py)`**
    * **İşlevi:** Profil şablon moduna göre dosyanın kopyalanacağı hedef klasör yolunu hesaplar.
    * **Parametreler:**
      * `base_dest_dir`: Kaynak yapısına göre hesaplanan varsayılan hedef klasör.
      * `rule_target_dir`: Kuralın kök hedef dizini.
      * `ctx`: Dosya/cihaz bağlam sözlüğü.
      * `profile_options`: Şablon modunu ve desen/kod bilgisini içeren profil seçenekleri sözlüğü.
      * `compiled_py`: Önceden derlenmiş Python kural nesnesi.

#### Bağımsız Fonksiyonlar

* **`_safe_rule_import(name, *args, **kwargs)`**
  * **İşlevi:** Sandbox içinde yalnızca datetime biçimlendirmesinin gerektirdiği dahili time/_strptime modüllerine izin verir.
  * **Parametreler:**
    * `name`: Kategori, etiket veya font gibi öğelere atanan tanımlayıcı ad.
    * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.
    * `kwargs`: Üst sınıfa veya alt bileşene aktarılacak ek anahtar-değer parametreleri.

* **`inspect_profiles_json_python_rules(file_path)`**
  * **İşlevi:** Profil JSON dosyasında Python hedef kuralı içeren profillerin adlarını liste olarak döndürür.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

---

### [ib_usb_identity.py](ib_usb_identity.py)

**Modül Tanımı:** Windows USB/SD/MMC sürücüleri için sürücü harfi ve etiketinden bağımsız katmanlı donanım kimliği modülü.

#### Bağımsız Fonksiyonlar

* **`_get_typed_kernel32()`**
  * **İşlevi:** Win32 USB donanım ve birim sorguları için 64-bit uyumlu argtypes/restype tanımlı kernel32 döndürür.

* **`clear_usb_identity_cache()`**
  * **İşlevi:** USB donanım kimliği TTL önbelleğini temizler.

* **`extract_drive_letter_usb(text)`**
  * **İşlevi:** Verilen sürücü harfi, yol veya cihaz etiketinden ('D:', 'D:\a', '4TB (D:)') büyük harfli sürücü harfini çıkarır.
  * **Parametreler:**
    * `text`: Sürücü harfi çıkarılacak metin veya yol.

* **`_normalize_key_token(text, default)`**
  * **İşlevi:** Anahtar oluşturma için metni büyük harfli ve yalnızca alfasayısal/alt çizgi karakterli forma çevirir.
  * **Parametreler:**
    * `text`: Normalize edilecek ham metin değeri.
    * `default`: Metin temizlendikten sonra boş kalırsa kullanılacak varsayılan etiket.

* **`_normalize_volume_guid(guid_text)`**
  * **İşlevi:** Windows Volume GUID yolundan ('\\?\Volume{...}\') standart büyük harfli GUID kimliğini çıkarır.
  * **Parametreler:**
    * `guid_text`: Ham Windows Volume GUID metni.

* **`is_reliable_hardware_serial(serial)`**
  * **İşlevi:** Donanım seri numarasının sahte, boş, port-tabanlı veya jenerik olmayan güvenilir bir kimlik olup olmadığını doğrular.
  * **Parametreler:**
    * `serial`: Kontrol edilecek ham donanım seri numarası metni.

* **`build_usb_key(vendor, product, hardware_serial, partition_number, volume_guid, volume_serial, total_bytes)`**
  * **İşlevi:** Donanım ve birim alanlarından kanıtlanmış (usb_key, match_mode) çiftini üretir.
  * **Parametreler:**
    * `vendor`: USB üretici adı (ör. `'SanDisk'`).
    * `product`: USB model/ürün adı (ör. `'Extreme 55AE'`).
    * `hardware_serial`: Fabrika donanım seri numarası metni.
    * `partition_number`: Fiziksel disk üzerindeki bölüm (partition) numarası.
    * `volume_guid`: Windows Volume GUID yolu (`\\?\Volume{...}\`).
    * `volume_serial`: Dosya sistemi 8 haneli hex birim seri numarası (VSN).
    * `total_bytes`: Birimin bayt cinsinden toplam kapasitesi.

* **`_decode_descriptor_cstr(raw_bytes, offset)`**
  * **İşlevi:** STORAGE_DEVICE_DESCRIPTOR tamponundan verilen ofsette başlayan NUL-sonlu ASCII metni okur.
  * **Parametreler:**
    * `raw_bytes`: `IOCTL_STORAGE_QUERY_PROPERTY` çıktısından okunan ham bayt dizisi.
    * `offset`: Alan metninin tampon içindeki başlangıç bayt ofseti.

* **`_read_drive_raw_hardware_info(drive_letter)`**
  * **İşlevi:** Verilen sürücü harfinden Win32 IOCTL ve Volume API çağrılarıyla ham donanım/birim bilgilerini okur.
  * **Parametreler:**
    * `drive_letter`: Sorgulanacak sürücü harfi (ör. `'D'`).

* **`get_drive_usb_identity(drive_letter_or_path, fresh)`**
  * **İşlevi:** Verilen sürücünün USB donanım kimlik kartını döndürür; USB/SD/MMC değilse None döner.
  * **Parametreler:**
    * `drive_letter_or_path`: Sürücü harfi, klasör yolu veya cihaz etiketi (ör. `'D:'`, `'D:\\İş'`, `'4TB (D:)'`).
    * `fresh`: `True` ise önbelleği atlayıp Win32 API üzerinden anlık okuma yapar.

* **`scan_connected_usb_identities(fresh)`**
  * **İşlevi:** Sistemdeki tüm takılı USB/SD/MMC sürücüleri tarayıp by_key, by_letter ve list haritasını döndürür.
  * **Parametreler:**
    * `fresh`: `True` ise TTL önbelleğini temizleyerek tüm sürücüleri canlı okur.

* **`create_binding_from_identity(identity, alias)`**
  * **İşlevi:** Canlı USB kimlik sözlüğünden kural/veritabanı kaydına uygun kalıcı bağlama sözlüğü üretir.
  * **Parametreler:**
    * `identity`: `get_drive_usb_identity` tarafından döndürülen canlı USB kimlik sözlüğü.
    * `alias`: Kullanıcının USB için tanımladığı opsiyonel takma ad.

* **`format_usb_display_name(identity_or_binding)`**
  * **İşlevi:** USB kimliğinden kullanıcı arayüzü ve uyarı mesajları için okunabilir ad üretir.
  * **Parametreler:**
    * `identity_or_binding`: Canlı USB kimlik sözlüğü veya kayıtlı bağlama sözlüğü.

* **`_extract_connected_list(connected_snapshot)`**
  * **İşlevi:** Farklı biçimlerde verilen bağlı USB koleksiyonunu (by_key, list) çiftine normalize eder.
  * **Parametreler:**
    * `connected_snapshot`: Bağlı USB sürücü haritası veya kimlik listesi.

* **`match_usb_binding(binding, connected_snapshot)`**
  * **İşlevi:** Kayıtlı bir USB bağlamasını takılı USB havuzunda donanım seri numarası veya birim GUID önceliğiyle eşleştirir.
  * **Parametreler:**
    * `binding`: Kurala kayıtlı USB donanım/birim bağlama sözlüğü.
    * `connected_snapshot`: Takılı USB sürücülerini içeren sözlük veya kimlik listesi.

---

### [ib_usb_resolver.py](ib_usb_resolver.py)

**Modül Tanımı:** Kural bazlı kaynak/hedef USB doğrulama, dinamik sürücü harfi çözümleme ve çoklu USB genişletme motoru.

#### Bağımsız Fonksiyonlar

* **`split_usb_path(path_or_parts)`**
  * **İşlevi:** Yerel/USB yolundan veya parça listesinden (sürücü_harfi, göreli_yol) çiftini ayrıştırır.
  * **Parametreler:**
    * `path_or_parts`: Dizin yolu metni veya klasör yolu parça listesi.

* **`build_path_on_drive(drive_letter, rel_path)`**
  * **İşlevi:** Verilen sürücü harfi ve göreli yoldan normalize edilmiş tam Windows dizin yolunu oluşturur.
  * **Parametreler:**
    * `drive_letter`: Güncel sürücü harfi (ör. `'G'`).
    * `rel_path`: Sürücü köküne göreli klasör yolu.

* **`build_source_parts_on_drive(drive_letter, rel_path)`**
  * **İşlevi:** Verilen sürücü harfi ve göreli yoldan MTPService uyumlu kaynak yol parça listesi üretir.
  * **Parametreler:**
    * `drive_letter`: Güncel sürücü harfi (ör. `'G'`).
    * `rel_path`: Sürücü köküne göreli klasör yolu.

* **`_normalize_bindings_list(raw_bindings)`**
  * **İşlevi:** Kuraldaki USB bağlama listesini geçerli sözlük öğelerinden oluşan temiz listeye dönüştürür.
  * **Parametreler:**
    * `raw_bindings`: Ham USB bağlama listesi.

* **`_normalize_connected_snapshot(connected_snapshot)`**
  * **İşlevi:** Bağlı USB haritasını by_key, by_letter ve list anahtarlı standart yapıya dönüştürür.
  * **Parametreler:**
    * `connected_snapshot`: Harita, liste veya `None` biçimindeki bağlı USB verisi.

* **`_collect_expected_letters(bindings, fallback_letter)`**
  * **İşlevi:** Kural yolundan ve bağlı USB kayıtlarından kontrol edilecek eski sürücü harflerini sırayla toplar.
  * **Parametreler:**
    * `bindings`: Kuraldaki USB bağlama listesi.
    * `fallback_letter`: Kural yolundan ayrıştırılan birincil sürücü harfi.

* **`_enrich_matched_identity(binding, matched_ident)`**
  * **İşlevi:** Canlı eşleşen USB kimliğini kuralda kayıtlı kullanıcı takma adıyla zenginleştirir.
  * **Parametreler:**
    * `binding`: Kurala kayıtlı USB bağlama sözlüğü.
    * `matched_ident`: Sistemde canlı eşleşen USB kimlik sözlüğü.

* **`_resolve_side_bindings(bindings, fallback_letter, connected_snap, multi_usb_mode, selected_keys, side_name)`**
  * **İşlevi:** Tek bir taraf (kaynak veya hedef) için USB bağlama listesini takılı USB'lerle eşleştirir.
  * **Parametreler:**
    * `bindings`: İlgili tarafa ait temizlenmiş USB bağlama listesi.
    * `fallback_letter`: Yanlış USB kontrolünde bakılacak eski sürücü harfi.
    * `connected_snap`: Standart bağlı USB sürücü haritası.
    * `multi_usb_mode`: Çoklu takılı USB çalışma modu (`'ask'`, `'all'`, `'first'`).
    * `selected_keys`: Kullanıcının açıkça seçtiği `usb_key` listesi veya `None`.
    * `side_name`: İşlenen taraf adı (`'source'` veya `'target'`).

* **`_build_expanded_rule(base_rule, src_usb, tgt_usb, src_rel, tgt_rel, orig_src_letter, orig_tgt_letter, add_usb_tag)`**
  * **İşlevi:** Eşleşen kaynak/hedef USB çiftinden dinamik sürücü harfli yürütme kuralı oluşturur ve döngü kontrolü yapar.
  * **Parametreler:**
    * `base_rule`: Genişletilecek temel profil kuralı sözlüğü.
    * `src_usb`: Eşleşen canlı kaynak USB kimliği veya `None`.
    * `tgt_usb`: Eşleşen canlı hedef USB kimliği veya `None`.
    * `src_rel`: Kaynak USB üzerindeki sürücü harfsiz göreli klasör yolu.
    * `tgt_rel`: Hedef USB üzerindeki sürücü harfsiz göreli klasör yolu.
    * `orig_src_letter`: Kuralın orijinal kaynak sürücü harfi.
    * `orig_tgt_letter`: Kuralın orijinal hedef sürücü harfi.
    * `add_usb_tag`: Birden fazla genişletilmiş kural üretildiyse kural adına USB etiketi eklenip eklenmeyeceği.

* **`resolve_rule_usb_endpoints(rule, connected_snapshot, selected_source_keys, selected_target_keys)`**
  * **İşlevi:** Bir kuralın kaynak ve hedef USB bağlamalarını takılı USB'lere göre doğrulayıp dinamik yürütme kurallarına çözer.
  * **Parametreler:**
    * `rule`: USB bağlamalarını (`source_usb_bindings`, `target_usb_bindings`) içerebilen profil kuralı sözlüğü.
    * `connected_snapshot`: Takılı USB sürücü haritası (`None` ise sistemden okunur).
    * `selected_source_keys`: Çoklu kaynak USB seçiminde kullanıcının seçtiği `usb_key` koleksiyonu.
    * `selected_target_keys`: Çoklu hedef USB seçiminde kullanıcının seçtiği `usb_key` koleksiyonu.

* **`verify_task_usb_identities_live(tasks, connected_snapshot)`**
  * **İşlevi:** Kopyalama öncesi veya sırasında görevlerin beklediği USB donanım kimliklerini canlı (önbelleksiz) doğrular.
  * **Parametreler:**
    * `tasks`: `expected_source_usb_key` / `expected_target_usb_key` taşıyabilen kopyalama görev listesi.
    * `connected_snapshot`: Opsiyonel hazır bağlı USB haritası (`None` ise `fresh=True` canlı tarama yapılır).

* **`extract_usb_template_vars(rule)`**
  * **İşlevi:** Çözümlenmiş bir kuraldaki etkin kaynak veya hedef USB bilgisinden (usb_name, usb_serial) çiftini döndürür.
  * **Parametreler:**
    * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

* **`match_device_by_usb_key(profile, device_list)`**
  * **İşlevi:** Profilde device_usb_key tanımlıysa bağlı cihaz listesinde yalnızca donanım kimliği eşleşen USB'yi döndürür.
  * **Parametreler:**
    * `profile`: Hazırbulunuşluğu, cihazı veya kuralları işlenecek profil sözlüğü.
    * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.

* **`prepare_profile_rules_for_analysis(rules, connected_snapshot, usb_selections)`**
  * **İşlevi:** Aktif profil kurallarını USB donanım kimliklerine göre çözer ve (yürütülecek_kurallar, engellenen_kurallar) döndürür.
  * **Parametreler:**
    * `rules`: Profilin içerdiği yedekleme kuralları listesi.
    * `connected_snapshot`: O an bilgisayara bağlı USB birimlerinin kimlik anlık görüntü sözlüğü.
    * `usb_selections`: Çoklu USB seçimi sonrası kural anahtarına göre seçilmiş USB cihaz eşleşmeleri sözlüğü.

* **`collect_session_target_usb_info(tasks, db, connected_snapshot)`**
  * **İşlevi:** Yedekleme görevlerindeki hedef USB donanım ve sürücü bilgilerini tekil özet listesi olarak toplar.
  * **Parametreler:**
    * `tasks`: Hedef USB ve sürücü özetlerinin toplanacağı yedekleme görevi sözlük dizisi (`TARGET_CLEANUP` aksiyonlu görevler atlanır).
    * `db`: Eksik USB donanım bilgilerini `get_usb_device_by_key` ile tamamlamak için kullanılan isteğe bağlı veritabanı nesnesi (varsayılan `None`).
    * `connected_snapshot`: Bağlı USB kimlik haritasını dışarıdan sağlamak için kullanılan isteğe bağlı anlık görüntü nesnesi (varsayılan `None`).

* **`build_session_target_banner(session_dict, db, connected_snapshot)`**
  * **İşlevi:** Seçili yedekleme oturumunun hedef USB/sürücü durumuna göre alt şerit metni ve rengini üretir.
  * **Parametreler:**
    * `session_dict`: `target_usb_info_json` ve `fallback_target_dir` alanlarını içeren isteğe bağlı yedekleme oturumu sözlüğü.
    * `db`: Çevrimdışı hedef USB'lerin kayıtlı ad, seri ve son sürücü bilgisini `get_usb_device_by_key` ile okumak için kullanılan isteğe bağlı veritabanı nesnesi (varsayılan `None`).
    * `connected_snapshot`: Hedef USB'lerin takılı olup olmadığını doğrulamak için kullanılan isteğe bağlı bağlı USB anlık görüntüsü (`None` ise taze tarama yapılır).

---

### [ib_version_manager.py](ib_version_manager.py)

**Modül Tanımı:** Değişen dosyaları `_ib_versions` klasöründe muhafaza eden, veritabanından çevrimdışı sürüm geçmişi sorgulayan, kopyalayarak geri yükleyen ve belirtilen tarihten önceki sürümleri temizleyen modüldür.

#### `VersionManager` (Sınıf)

Değişen dosyaları `_ib_versions` klasöründe saklayan, veritabanından çevrimdışı sorgulayan ve kopyalayarak geri yükleyen sınıftır.

  * **`sanitize_folder_name(name)`**
    * **İşlevi:** Profil adını dosya sistemi için güvenli klasör adına dönüştürür.
    * **Parametreler:**
      * `name`: Temizlenecek profil adı metni.

  * **`is_version_folder_name(cls, folder_name)`**
    * **İşlevi:** Verilen klasör adının versiyon muhafaza klasörü olup olmadığını döndürür.
    * **Parametreler:**
      * `folder_name`: Kontrol edilecek klasör adı.

  * **`_safe_join_under_root(root_dir, *parts)`**
    * **İşlevi:** Göreli yol parçalarını kök dizin altında güvenli şekilde birleştirir; kök dışına kaçışı engeller.
    * **Parametreler:**
      * `root_dir`: Hedef yolun dışına çıkamayacağı izinli kök dizin yolu.
      * `parts`: Güvenli yol birleştirme işleminde kök altına eklenecek alt yol parçaları listesi.

  * **`build_version_file_path(cls, rule_target_dir, profile_name, session_id, session_dt_str, rel_path, file_name, archive_reason)`**
    * **İşlevi:** Değişen veya silinen (`DELETED`) dosyanın `_ib_versions` altında (`DELETED` için `_deleted` alt klasöründe) saklanacağı görünür hedef yolunu üretir.
    * **Parametreler:**
      * `rule_target_dir`: Kuralın ana hedef kök klasörü.
      * `profile_name`: Yedekleme profilinin adı.
      * `session_id`: Aktif yedekleme oturumunun kimliği.
      * `session_dt_str`: Oturumun tarih ve saat damgası metni.
      * `rel_path`: Dosyanın kural içindeki göreli yolu.
      * `file_name`: Dosyanın adı.
      * `archive_reason`: Arşivleme nedeni (`DELETED` verildiğinde `_ib_versions\<Profil>\_deleted\<Tarih>_S<id>` altına yönlendirir; varsayılan `UPDATED`).

  * **`archive_before_overwrite(cls, task, session_id, profile_name, session_dt_str, archive_reason)`**
    * **İşlevi:** Hedefteki mevcut dosyayı üzerine yazılmadan (veya silinme arşivlemesinde) önce `_ib_versions` klasörüne (`DELETED` için `_deleted` alt klasörüne) taşır ve kayıt bilgisini döndürür.
    * **Parametreler:**
      * `task`: Güncellenecek veya silinme nedeniyle arşivlenecek dosyanın görev sözlüğü.
      * `session_id`: Aktif yedekleme oturumunun veritabanı kimliği.
      * `profile_name`: İlgili yedekleme profilinin adı.
      * `session_dt_str`: Klasör adlandırmasında kullanılacak oturum tarih-saat damgası.
      * `archive_reason`: Arşivleme nedeni kodu (`UPDATED`, `DELETED`, `PRE_RESTORE` veya `SNAPSHOT_CLEANUP`).

  * **`rollback_archived_file(cls, version_record)`**
    * **İşlevi:** Yeni kopyalama başarısız olursa `_ib_versions` klasörüne taşınan eski dosyayı ana hedefe geri koyar.
    * **Parametreler:**
      * `version_record`: Arşivlenen dosyaya ait yol ve meta veri sözlüğü.

  * **`check_target_drive_online(cls, path_str)`**
    * **İşlevi:** Verilen hedef yolun bulunduğu sürücünün/diskin o an bilgisayara takılı olup olmadığını kontrol eder.
    * **Parametreler:**
      * `path_str`: Sürücü varlığı kontrol edilecek hedef dosya veya klasör yolu.

  * **`restore_version_entries_by_copy(cls, db, entries, custom_dest_root, protect_current)`**
    * **İşlevi:** Seçilen versiyon dosyalarını `_ib_versions` klasöründen silmeden/taşımadan ana hedefe (veya özel klasöre) KOPYALAR.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `entries`: Geri yüklenecek sürüm kayıtlarının sözlük listesi.
      * `custom_dest_root`: Farklı bir klasöre kopyalanacaksa hedef kök dizin yolu (`None` ise ana hedefe kopyalar).
      * `protect_current`: Üzerine yazılacak güncel dosyanın işlem öncesinde `_ib_versions` içine yedeklenip yedeklenmeyeceği.

  * **`normalize_cutoff_datetime(cls, date_text)`**
    * **İşlevi:** Kullanıcının girdiği `YYYY-AA-GG` veya `YYYY-AA-GG SS:DD` metnini standart ISO karşılaştırma metnine dönüştürür.
    * **Parametreler:**
      * `date_text`: Kullanıcının girdiği kesim tarihi metni.

  * **`preview_versions_before_date(cls, db, profile_name, cutoff_text, reason_scope)`**
    * **İşlevi:** Belirtilen tarihten önceki versiyonların sayısını, toplam boyutunu ve kayıt listesini (opsiyonel arşiv nedeni kapsam filtresiyle) döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Temizlik yapılacak profilin adı.
      * `cutoff_text`: Kendisinden önceki sürümlerin silineceği tarih-saat metni.
      * `reason_scope`: Filtrelenecek arşiv nedeni kapsamı (`ALL`, `NON_DELETED` veya `DELETED`; varsayılan `ALL`).

  * **`_resolve_versions_boundary(cls, version_path, rule_target_dir)`**
    * **İşlevi:** Versiyon dosyasının gerçekten _ib_versions kökü altında olduğunu doğrular ve (geçerli_mi, stop_root) döndürür.
    * **Parametreler:**
      * `version_path`: Sınır kontrolü yapılacak `_ib_versions` altındaki sürüm dosya yolu.
      * `rule_target_dir`: Sürüm klasörünün (`_ib_versions`) ait olduğu kural hedef kök dizini.

  * **`_delete_version_records(cls, db, records, clean_missing_online, chunk_size)`**
    * **İşlevi:** Verilen versiyon kayıtlarını diskten siler, boş klasörleri temizler ve SQLite'ta 500'lük parçalarla işaretler.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `records`: Silinecek versiyon kayıt sözlükleri listesi.
      * `clean_missing_online`: Disk takılıyken fiziksel dosyası zaten bulunmayan kayıtların da veritabanında silinmiş işaretlenip işaretlenmeyeceği.
      * `chunk_size`: SQLite `IN (...)` güncelleme sorgusu için tek seferde işlenecek azami ID adedi (varsayılan `500`).

  * **`delete_versions_before_date(cls, db, profile_name, cutoff_text, reason_scope)`**
    * **İşlevi:** Belirtilen tarihten önceki versiyon dosyalarını (opsiyonel arşiv nedeni kapsam filtresiyle) `_ib_versions` klasöründen siler ve veritabanını günceller.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Temizlik yapılacak profilin adı.
      * `cutoff_text`: Kendisinden önceki sürümlerin silineceği tarih-saat metni.
      * `reason_scope`: Silinecek arşiv nedeni kapsamı (`ALL`, `NON_DELETED` veya `DELETED`; varsayılan `ALL`).

  * **`_cleanup_empty_version_dirs(cls, start_dir, stop_root)`**
    * **İşlevi:** Silinen versiyon dosyalarından sonra boş kalan alt klasörleri yalnızca _ib_versions kök sınırına kadar temizler.
    * **Parametreler:**
      * `start_dir`: Boş sürüm klasörlerinin yukarı doğru temizlenmeye başlanacağı dizin yolu.
      * `stop_root`: Boş klasör temizliğinin duracağı üst sınır kök dizin yolu.

  * **`apply_profile_retention_policy(cls, db, profile_name, profile_options)`**
    * **İşlevi:** Profilde maksimum sürüm sayısı, genel/silinen saklama günü (`version_retention_days`, `version_deleted_retention_days`) veya kota tanımlıysa eski sürümleri otomatik temizler.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Yedekleme profilinin adı.
      * `profile_options`: Profilin saklama politikası ayarlarını içeren sözlük.

  * **`_enforce_max_versions_per_file(cls, db, profile_name, max_versions)`**
    * **İşlevi:** Her dosya için en son N versiyonu koruyup daha eski olan fazlalık versiyonları siler.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Yedekleme profilinin adı.
      * `max_versions`: Dosya başına korunacak maksimum eski sürüm adedi.

  * **`_enforce_max_quota_bytes(cls, db, profile_name, max_quota_bytes)`**
    * **İşlevi:** Profilin `_ib_versions` toplam boyutu kotayı aşarsa önce `UPDATED` ara sürümlerini, sonra diğer ara kopyaları, ardından mükerrer `DELETED` kopyalarını ve en son tek kopyası kalan `DELETED` dosyalarını silerek kotanın altına indirir.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Yedekleme profilinin adı.
      * `max_quota_bytes`: İzin verilen maksimum toplam versiyon klasörü boyutu (bayt).

  * **`_get_active_version_totals(cls, db, profile_name)`**
    * **İşlevi:** Veritabanındaki aktif (silinmemiş) versiyonların toplam sayısını ve toplam baytını döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Toplamı hesaplanacak profil adı (`None` veya `__ALL__` ise tüm profiller).

  * **`run_retention_cleanup_with_report(cls, db, profile_name)`**
    * **İşlevi:** Belirtilen profil veya tüm profiller için kayıtlı saklama politikalarını çalıştırıp temizlenen adet ve boyutu döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Temizliği çalıştırılacak profil adı (`None` veya `__ALL__` ise tüm profiller).

  * **`purge_all_versions_for_profile(cls, db, profile_name)`**
    * **İşlevi:** Seçili profilin (veya `__ALL__` için tümünün) `_ib_versions` altındaki tüm eski sürümlerini güncel yedeğe dokunmadan siler.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Geçmiş sürümleri temizlenecek profil adı.

---

### [ib_database.py](ib_database.py)

**Modül Tanımı:** Yedekleme profillerini, kuralları, son kullanılan hedef dizinleri, yedekleme oturumlarını ve kopyalanan dosya loglarını SQLite veritabanında saklayan veri katmanı modülüdür.

#### `_ClosingConnection` (Sınıf)

Bağlam yöneticisi (with) çıkışında işlemi tamamlayıp SQLite bağlantısını otomatik kapatan bağlantı alt sınıfı.

  * **`__exit__(self, exc_type, exc_val, exc_tb)`**
    * **İşlevi:** İşlemi commit/rollback ettikten sonra dosya tanıtıcısını serbest bırakmak için bağlantıyı kapatır.
    * **Parametreler:**
      * `exc_type`: Bağlam içinde oluşan istisna türü (yoksa `None`).
      * `exc_val`: Oluşan istisna nesnesi (yoksa `None`).
      * `exc_tb`: İstisna izleme (traceback) nesnesi (yoksa `None`).

#### `BackupDatabase` (Sınıf)

Yedekleme profillerini, kuralları, son kullanılan dizinleri ve kopyalama geçmişini SQLite veritabanında yöneten sınıftır.

  * **`__init__(self, db_path)`**
    * **İşlevi:** Veritabanı bağlantısını başlatır ve tabloları oluşturur.
    * **Parametreler:**
      * `db_path`: SQLite veritabanı dosyasının tam yolu (varsayılan `ib_backup_data.db`).

  * **`get_connection(self)`**
    * **İşlevi:** Foreign key desteği aktif edilmiş SQLite veritabanı bağlantısı döndürür.

  * **`backup_database_file(self, suffix)`**
    * **İşlevi:** Mevcut SQLite veritabanının WAL-uyumlu tutarlı bir yedeğini oluşturur ve yedek yolunu döndürür.
    * **Parametreler:**
      * `suffix`: Yedeklenen veritabanı dosya adına eklenecek açıklayıcı sonek.

  * **`optimize_database(self)`**
    * **İşlevi:** SQLite sorgu planlayıcı istatistiklerini PRAGMA optimize ile günceller.

  * **`_ensure_columns(cursor, table_name, migrations)`**
    * **İşlevi:** Belirtilen tabloda eksik olan sütunları tek seferde ALTER TABLE ile ekler.
    * **Parametreler:**
      * `cursor`: Aktif SQLite imleç (`Cursor`) nesnesi.
      * `table_name`: Sütunları denetlenecek tablo adı.
      * `migrations`: `(sutun_adi, sutun_tanimi)` çiftlerinden oluşan migrasyon listesi.

  * **`init_database(self)`**
    * **İşlevi:** Raporlama, profil, kural ve geçmiş tablolarını oluşturur.

  * **`get_setting(self, key, default_value)`**
    * **İşlevi:** Veritabanından belirtilen anahtara ait ayar değerini okur.
    * **Parametreler:**
      * `key`: Okunacak ayarın benzersiz anahtar adı.
      * `default_value`: Anahtar bulunamazsa döndürülecek varsayılan değer.

  * **`set_setting(self, key, value)`**
    * **İşlevi:** Veritabanına belirtilen anahtar-değer ayarını kaydeder.
    * **Parametreler:**
      * `key`: Kaydedilecek ayarın anahtar adı.
      * `value`: Kaydedilecek ayarın metin değeri.

  * **`get_json_setting(self, key, expected_type, default_factory)`**
    * **İşlevi:** Veritabanındaki JSON ayarını doğrulanmış tipte okur; bozuk/eksikse varsayılan değer döndürür.
    * **Parametreler:**
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
      * `expected_type`: Ayar değerinden beklenen Python veri tipi (örn. `list` veya `dict`).
      * `default_factory`: Kayıt bulunamadığında varsayılan değeri üreten çağrılabilir fabrika fonksiyonu.

  * **`set_json_setting(self, key, value, expected_type, default_factory)`**
    * **İşlevi:** Verilen Python nesnesini doğrulayıp veritabanına JSON formatında kaydeder.
    * **Parametreler:**
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
      * `value`: Atanacak veya güncellenecek özellik değeri.
      * `expected_type`: Kaydedilmeden önce doğrulanacak hedef JSON veri tipi (`list` veya `dict`).
      * `default_factory`: Kayıt bulunamadığında varsayılan değeri üreten çağrılabilir fabrika fonksiyonu.

  * **`get_bookmarks(self)`**
    * **İşlevi:** Veritabanında kayıtlı hızlı yer imleri listesini JSON olarak okur.

  * **`save_bookmarks(self, bookmarks)`**
    * **İşlevi:** Hızlı yer imleri listesini veritabanına JSON formatında kaydeder.
    * **Parametreler:**
      * `bookmarks`: Kaydedilecek yer imi sözlüklerinin listesi.

  * **`get_explorer_tabs(self)`**
    * **İşlevi:** Veritabanında kayıtlı gezinti sekmelerini ve aktif sekme indeksini okur.

  * **`save_explorer_tabs(self, tabs_state)`**
    * **İşlevi:** Gezinti sekmelerini ve aktif sekme indeksini veritabanına JSON formatında kaydeder.
    * **Parametreler:**
      * `tabs_state`: Açık sekme listesini ve aktif sekme indeksini içeren sözlük.

  * **`add_recent_destination(self, target_path, max_items)`**
    * **İşlevi:** Son kullanılan hedef dizini kaydeder ve geçmiş sınırını korur.
    * **Parametreler:**
      * `target_path`: Bilgisayarda seçilen hedef klasör yolu.
      * `max_items`: Geçmiş tablosunda tutulacak maksimum dizin sayısı.

  * **`get_recent_destinations(self)`**
    * **İşlevi:** Son kullanılan hedef dizinleri en yeniden eskiye doğru döndürür.

  * **`_parse_rule_row(r)`**
    * **İşlevi:** Veritabanından okunan bir profile_rules satırını standart kural sözlüğüne dönüştürür.
    * **Parametreler:**
      * `r`: SQLite `profile_rules` tablosundan okunan tek kural satırı (`sqlite3.Row`).

  * **`_build_profile_dict(p_row, rules)`**
    * **İşlevi:** Veritabanından okunan backup_profiles satırını ve kurallarını standart profil sözlüğüne dönüştürür.
    * **Parametreler:**
      * `p_row`: SQLite `backup_profiles` tablosundan okunan profil satırı (`sqlite3.Row`).
      * `rules`: Profile bağlı ayrıştırılmış kural sözlüklerinin listesi.

  * **`get_all_profiles(self)`**
    * **İşlevi:** Tüm yedekleme profillerini kurallarıyla birlikte liste olarak döndürür.

  * **`get_profile_by_name(self, profile_name)`**
    * **İşlevi:** Profil adına göre profil detaylarını ve kurallarını döndürür.
    * **Parametreler:**
      * `profile_name`: Aranacak olan yedekleme profilinin adı.

  * **`start_backup_session(self, session_type, profile_name, device_name, summary_stats, device_type, target_usb_info)`**
    * **İşlevi:** Yeni bir yedekleme oturumu başlatır ve session_id döndürür.
    * **Parametreler:**
      * `session_type`: Yedekleme türü (`'PROFILE'` veya `'MANUAL'`).
      * `profile_name`: Kullanılan profilin adı.
      * `device_name`: Kaynak cihazın adı.
      * `summary_stats`: Analiz aşamasında hesaplanan özet istatistik sözlüğü.
      * `device_type`: Oturumun kaynak cihaz türü (`'MTP'`, `'DISK'` veya `'HYBRID'`).
      * `target_usb_info`: Yedeklemenin hedef aldığı USB cihazlarına ait kimlik ve meta veri sözlükleri listesi (JSON olarak `target_usb_info_json` sütununa kaydedilir; varsayılan `None`).

  * **`log_copied_files_batch(self, session_id, log_entries)`**
    * **İşlevi:** Birden fazla kopyalanan veya hata alan dosya logunu tek SQLite işleminde toplu (batch) kaydeder.
    * **Parametreler:**
      * `session_id`: Dosya kayıtlarının bağlanacağı yedekleme oturumu kimliği.
      * `log_entries`: `(file_info, status, error_message)` üçlülerinden oluşan toplu kayıt listesi.

  * **`log_copied_file(self, session_id, file_info, status, error_message)`**
    * **İşlevi:** Kopyalanan (veya hata alan) tekil bir dosyayı tüm meta verileriyle veritabanına kaydeder.
    * **Parametreler:**
      * `session_id`: Aktif yedekleme oturumunun veritabanı kimliği.
      * `file_info`: Kopyalanan dosyanın ad, uzantı, kategori, boyut, kaynak/hedef ve süre bilgilerini içeren sözlük.
      * `status`: İşlem sonucu (`'SUCCESS'` veya `'ERROR'`).
      * `error_message`: Hata oluştuysa hata açıklaması.

  * **`log_file_versions_batch(self, version_records)`**
    * **İşlevi:** Birden fazla arşivlenen dosya sürümünü tek SQLite işleminde toplu (batch) kaydeder.
    * **Parametreler:**
      * `version_records`: Veritabanına toplu olarak eklenecek dosya versiyon kayıtları sözlük listesi.

  * **`log_file_version(self, version_info)`**
    * **İşlevi:** Arşivlenen (`_ib_versions` klasörüne alınan) bir dosya sürümünü veritabanına kaydeder.
    * **Parametreler:**
      * `version_info`: Arşivlenen dosya sürümünün yol, boyut, tarih ve oturum bilgilerini içeren sözlük.

  * **`finish_backup_session(self, session_id, status, copied_count, failed_count, copied_bytes, paused_duration_sec)`**
    * **İşlevi:** Yedekleme oturumunu tamamlandı veya iptal edildi olarak günceller.
    * **Parametreler:**
      * `session_id`: Tamamlanan yedekleme oturumunun kimliği.
      * `status`: Oturumun bitiş durumu (`'COMPLETED'`, `'CANCELLED'`, `'FAILED'`).
      * `copied_count`: Başarıyla kopyalanan toplam dosya adedi.
      * `failed_count`: Kopyalanırken hata alan dosya adedi.
      * `copied_bytes`: Kopyalanan toplam bayt miktarı.
      * `paused_duration_sec`: Oturum boyunca duraklatmada beklenen toplam saniye.

  * **`get_session_notes(self, session_id)`**
    * **İşlevi:** Belirtilen yedekleme oturumuna ait Markdown açıklamasını veritabanından döndürür.
    * **Parametreler:**
      * `session_id`: Açıklaması okunacak yedekleme oturumunun kimliği.

  * **`save_session_notes(self, session_id, notes_md)`**
    * **İşlevi:** Belirtilen yedekleme oturumuna ait Markdown açıklamasını veritabanına kaydeder.
    * **Parametreler:**
      * `session_id`: Açıklaması güncellenecek yedekleme oturumunun kimliği.
      * `notes_md`: Veritabanına kaydedilecek Markdown açıklama metni.

---

### [ib_db_profiles.py](ib_db_profiles.py)

**Modül Tanımı:** ib_db_profiles.py modülü işlevsel görevleri yerine getirir.

#### `DatabaseProfilesMixin` (Sınıf)

Yedekleme profillerinin JSON formatında dışa ve içe aktarılmasını yöneten Mixin sınıfı.

  * **`derive_default_rule_name(source_path, source_display, fallback_index)`**
    * **İşlevi:** Kaynak klasör yolunun son anlamlı parçasından varsayılan kural adı üretir.
    * **Parametreler:**
      * `source_path`: Kural adı üretilecek veya farkı hesaplanacak kaynak dosya/klasör yolu.
      * `source_display`: Kuralın kullanıcı dostu kaynak yolu metni.
      * `fallback_index`: Kural kimliği/adı boşsa otomatik isimlendirmede kullanılacak sıra numarası (`int`).

  * **`_backfill_missing_rule_names(cls, cursor)`**
    * **İşlevi:** Şema geçişinde rule_name alanı boş olan mevcut kurallara kaynak klasör adından benzersiz ad atar.
    * **Parametreler:**
      * `cursor`: İşlemin yürütüleceği aktif SQLite veritabanı imleci (`sqlite3.Cursor`).

  * **`_propagate_profile_rename(cursor, old_name, new_name, now_str)`**
    * **İşlevi:** Profil yeniden adlandırıldığında aynı SQLite işleminde oturum, sürüm ve ayar referanslarını yeni adla senkronlar.
    * **Parametreler:**
      * `cursor`: İşlemin yürütüleceği aktif SQLite veritabanı imleci (`sqlite3.Cursor`).
      * `old_name`: Yeniden adlandırılmadan önceki eski profil adı.
      * `new_name`: Yeniden adlandırılan profil için girilen yeni ad.
      * `now_str`: Veritabanı güncelleme zaman damgası olarak yazılacak ISO tarih-saat dizgisi.

  * **`_clean_rule_usb_bindings(raw_bindings)`**
    * **İşlevi:** Kural sözlüğündeki USB bağlama listesini geçerli ve benzersiz usb_key kayıtlarına normalize eder.
    * **Parametreler:**
      * `raw_bindings`: Doğrulanıp temizlenecek ham USB bağlama kayıtları listesi.

  * **`save_profile(self, profile_name, rules, original_name, device_name, device_type, options, device_usb_key)`**
    * **İşlevi:** Yeni bir profil kaydeder veya mevcut profili cihaz bilgisi, USB bağlamaları, seçenekleri ve kurallarıyla günceller.
    * **Parametreler:**
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
      * `rules`: Profilin içerdiği yedekleme kuralları listesi.
      * `original_name`: Düzenleme açılışındaki özgün profil adı (yeniden adlandırma tespiti için).
      * `device_name`: Profille ilişkilendirilen kaynak cihazın adı.
      * `device_type`: Yedeklenen veya şablon bağlamına aktarılan cihaz türü (`"MTP"`, `"USB"`, `"DISK"`).
      * `options`: Profilin versiyonlama, USB ayrımı ve yeniden deneme tercihlerini içeren sözlük.
      * `device_usb_key`: Profille eşleştirilen USB biriminin benzersiz donanım kimlik anahtarı.

  * **`delete_profile(self, profile_name)`**
    * **İşlevi:** Belirtilen ada sahip yedekleme profilini ve kurallarını siler.
    * **Parametreler:**
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.

  * **`export_profiles_to_json(self, file_path, profile_names)`**
    * **İşlevi:** Kayıtlı yedekleme profillerini, kurallarını ve ilişkili USB donanım kimliklerini taşınabilir JSON v2 dosyasına dışa aktarır.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `profile_names`: JSON dosyasına dışa aktarılacak profil adlarının listesi (boşsa tümü).

  * **`import_profiles_from_json(self, file_path, overwrite, allow_python_rules)`**
    * **İşlevi:** JSON v1/v2 dosyasındaki USB kimliklerini ve yedekleme profillerini doğrulayıp veritabanına içe aktarır; (eklenen, atlanan) döndürür.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `overwrite`: İçe aktarmada aynı ada sahip mevcut profillerin üzerine yazılıp yazılmayacağını belirler (`bool`).
      * `allow_python_rules`: JSON içe aktarmada özel Python filtre/hedef kurallarının yüklenmesine izin verilip verilmeyeceğini belirler (`bool`).

---

### [ib_db_usb.py](ib_db_usb.py)

**Modül Tanımı:** Kayıtlı USB donanım kimliklerini ve kullanıcı takma adlarını SQLite'da yöneten Mixin sınıfı.

#### `DatabaseUsbMixin` (Sınıf)

Merkezi usb_devices tablosu şeması, kayıt, takma ad güncelleme ve silme koruması işlemlerini yöneten Mixin.

  * **`_init_usb_schema(cursor)`**
    * **İşlevi:** usb_devices tablosunu ve donanım seri numarası indeksini oluşturur.
    * **Parametreler:**
      * `cursor`: Açık SQLite veritabanı imleci.

  * **`_row_to_usb_dict(row)`**
    * **İşlevi:** SQLite usb_devices satırını standart USB cihaz sözlüğüne dönüştürür.
    * **Parametreler:**
      * `row`: `usb_devices` sorgusundan dönen `sqlite3.Row` kaydı.

  * **`_upsert_usb_device_cursor(cls, cursor, identity_dict, alias, now_str)`**
    * **İşlevi:** Açık SQLite cursor üzerinde USB cihaz kaydını ekler veya mevcut kaydı günceller; usb_key döndürür.
    * **Parametreler:**
      * `cursor`: İşlem kapsamındaki açık SQLite imleci.
      * `identity_dict`: Kaydedilecek USB donanım kimliği veya bağlama sözlüğü.
      * `alias`: Varsa açıkça atanacak kullanıcı takma adı (`None` ise mevcut takma ad korunur).
      * `now_str`: Kayıt/güncelleme zaman damgası (ISO-8601 metni).

  * **`upsert_usb_device(self, identity_dict, alias)`**
    * **İşlevi:** Bir USB donanım kimliğini merkezi usb_devices tablosuna kaydeder veya son görülme/etiket bilgisini günceller.
    * **Parametreler:**
      * `identity_dict`: Kaydedilecek USB donanım kimliği sözlüğü.
      * `alias`: Opsiyonel kullanıcı takma adı.

  * **`get_all_usb_devices(self)`**
    * **İşlevi:** Merkezi usb_devices tablosunda kayıtlı tüm USB cihazlarını okunabilir ada göre sıralı döndürür.

  * **`get_usb_device_by_key(self, usb_key)`**
    * **İşlevi:** Verilen usb_key değerine sahip kayıtlı USB cihazını döndürür; yoksa None döner.
    * **Parametreler:**
      * `usb_key`: Sorgulanacak benzersiz USB donanım/birim anahtarı.

  * **`get_usb_device_usage(self, usb_key)`**
    * **İşlevi:** Belirtilen usb_key değerinin hangi profil ve kurallarda kullanıldığını listeler.
    * **Parametreler:**
      * `usb_key`: Kullanımı araştırılacak benzersiz USB anahtarı.

  * **`rename_usb_alias(self, usb_key, new_alias)`**
    * **İşlevi:** Kayıtlı USB cihazının kullanıcı takma adını günceller ve profil kurallarındaki bağlama kopyalarını senkronlar.
    * **Parametreler:**
      * `usb_key`: Takma adı değiştirilecek USB anahtarı.
      * `new_alias`: Kullanıcı tarafından belirlenen yeni takma ad.

  * **`delete_usb_device(self, usb_key, force)`**
    * **İşlevi:** USB cihazını merkezi havuzdan siler; aktif kurallarda kullanılıyorsa force=False iken ValueError fırlatır.
    * **Parametreler:**
      * `usb_key`: Silinecek USB anahtarı.
      * `force`: `True` ise kural referans kontrolünü atlayarak kaydı siler.

---

### [ib_report_queries.py](ib_report_queries.py)

**Modül Tanımı:** Veritabanındaki yedekleme oturumları, dosya logları ve profillerden grafiksel ve tablosal rapor verilerini sorgulayan ve hesaplayan servis modülüdür.

#### `ReportQueryService` (Sınıf)

Veritabanındaki yedekleme oturumları, dosya logları ve profillerden tablo ve grafik rapor verilerini üreten servis sınıfı.

  * **`__init__(self, db)`**
    * **İşlevi:** Rapor sorgu servisini veritabanı referansıyla başlatır.
    * **Parametreler:**
      * `db`: `BackupDatabase` veritabanı yönetim nesnesi.

  * **`_normalize_device_filter(cls, device_type_filter)`**
    * **İşlevi:** Cihaz türü filtresini beyaz liste (whitelist) üzerinden güvenli değere normalize eder.
    * **Parametreler:**
      * `device_type_filter`: Rapor sorgusuna uygulanacak cihaz türü filtresi (`"ALL"`, `"MTP"`, `"USB"`, `"DISK"`).

  * **`_parse_iso_dt(dt_str)`**
    * **İşlevi:** ISO 8601 tarih metnini güvenli şekilde datetime nesnesine dönüştürür.
    * **Parametreler:**
      * `dt_str`: Çözümlenecek olan ISO 8601 biçimli tarih metni.

  * **`calc_net_duration_sec(cls, started_at, completed_at, paused_sec)`**
    * **İşlevi:** Başlangıç, bitiş ve duraklatma süresinden net çalışma süresini (saniye) hesaplar.
    * **Parametreler:**
      * `started_at`: Oturum başlangıç zamanı metni.
      * `completed_at`: Oturum bitiş zamanı metni.
      * `paused_sec`: Oturumda duraklatmada beklenen toplam saniye.

  * **`extract_drive_or_root(folder_path, source_type)`**
    * **İşlevi:** Bir klasör yolundan sürücü harfini (Örn: D:) veya MTP kök adını döndürür.
    * **Parametreler:**
      * `folder_path`: İncelenecek kaynak veya hedef klasör yolu.
      * `source_type`: Kaynak ortam türü (`'MTP'` veya `'DISK'`).

  * **`get_kpi_overview(self, device_type_filter)`**
    * **İşlevi:** Üst özet kartları için genel KPI istatistiklerini hesaplar ve döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi (`'ALL'`, `'MTP'`, `'DISK'`, `'HYBRID'`).

  * **`get_volume_over_time(self, group_by, limit, device_type_filter)`**
    * **İşlevi:** Zamana göre (Günlük veya Aylık) yedeklenen toplam bayt ve dosya sayılarını döndürür.
    * **Parametreler:**
      * `group_by`: Gruplama periyodu (`'DAY'` veya `'MONTH'`).
      * `limit`: Döndürülecek maksimum zaman dilimi sayısı.
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_session_outcome_breakdown(self, device_type_filter)`**
    * **İşlevi:** Oturumlardaki Yeni, Güncellenen, Atlanan ve Filtrelenen dosya sayılarını ve boyutlarını döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_session_status_counts(self, device_type_filter)`**
    * **İşlevi:** Oturumların bitiş durumlarına (COMPLETED, CANCELLED, FAILED) göre dağılımını döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_file_category_and_ext_stats(self, device_type_filter)`**
    * **İşlevi:** Kopyalanan dosyaların kategori (Resim, Video, Belge vb.) ve uzantı bazlı dağılımını döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_top_source_folders(self, limit, device_type_filter)`**
    * **İşlevi:** En çok veri yedeklenen ilk N kaynak klasörü döndürür.
    * **Parametreler:**
      * `limit`: Listelenecek maksimum klasör adedi.
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_media_year_timeline(self, device_type_filter)`**
    * **İşlevi:** Dosyaların kaynaktaki orijinal oluşturulma/değiştirilme yılına göre dağılımını döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_device_and_profile_shares(self)`**
    * **İşlevi:** Cihaz bazlı ve profil bazlı toplam yedekleme hacimlerini döndürür.

  * **`get_speed_and_environment_comparison(self)`**
    * **İşlevi:** MTP (Telefon) ile DISK (Yerel Disk/USB) ortamlarının hızlarını ve son oturumların hız trendini döndürür.

  * **`get_sessions_table(self, device_type_filter)`**
    * **İşlevi:** Master-Detail sekmesi için tüm yedekleme oturumlarını detaylı hesaplamalarıyla döndürür.
    * **Parametreler:**
      * `device_type_filter`: Kaynak cihaz türü filtresi.

  * **`get_session_files_detail(self, session_id)`**
    * **İşlevi:** Seçilen oturuma ait kopyalanan dosyaların tam listesini döndürür.
    * **Parametreler:**
      * `session_id`: Dosyaları listelenecek olan yedekleme oturumu kimliği.

  * **`get_source_to_target_flow_matrix(self)`**
    * **İşlevi:** Kaynak (MTP/Yerel Sürücü) -> Hedef Sürücü veri akış matrisini ve net disk artışını döndürür.

  * **`get_target_drive_freshness_and_contribution(self)`**
    * **İşlevi:** Hedef sürücü/klasör doluluk katkısını ve son yedeklemeden bu yana geçen gün sayısını döndürür.

  * **`get_profile_health_summary(self)`**
    * **İşlevi:** Kayıtlı profillerin çalışma geçmişini, toplam yedeklediği veriyi ve güncellik durumunu döndürür.

  * **`get_top_largest_files(self, limit, device_type_filter)`**
    * **İşlevi:** Bugüne kadar yedeklenen en büyük boyutlu ilk N dosyayı döndürür.
    * **Parametreler:**
      * `limit`: Listelenecek maksimum dosya sayısı.
      * `device_type_filter`: Kaynak cihaz türü filtresi.

---

### [ib_version_queries.py](ib_version_queries.py)

**Modül Tanımı:** Profillerin, yedekleme oturumlarının ve dosya versiyonlarının SQLite veritabanından çevrimdışı sorgulanmasını sağlayan Mixin modülüdür.

#### `VersionQueriesMixin` (Sınıf)

Profillerin, yedekleme oturumlarının ve dosya versiyonlarının SQLite veritabanından çevrimdışı sorgulanmasını sağlayan Mixin sınıfıdır.

  * **`_format_archive_reason_label(archive_reason, default_label)`**
    * **İşlevi:** Arşivleme nedenine göre kullanıcı dostu durum etiketi döndürür.
    * **Parametreler:**
      * `archive_reason`: Veritabanındaki arşivleme nedeni kodu (`PRE_RESTORE`, `DELETED`, `SNAPSHOT_CLEANUP`, `UPDATED`).
      * `default_label`: Özel kodlarla eşleşmediğinde kullanılacak varsayılan etiket metni.

  * **`get_profiles_version_overview(cls, db)`**
    * **İşlevi:** Tüm profillerin (ve manuel yedeklerin) veritabanındaki oturum ve versiyon özetlerini çevrimdışı döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.

  * **`get_profile_backup_sessions(cls, db, profile_name)`**
    * **İşlevi:** Seçili profilin yedekleme oturumlarını (tarih-saat listesini) veritabanından çevrimdışı döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Oturumları listelenecek profilin adı.

  * **`get_catalog_files_for_profile(cls, db, profile_name, search_text, only_with_versions)`**
    * **İşlevi:** Hedef klasörü taramadan, profilde yedeklenmiş tüm dosyaları ve sürüm sayılarını veritabanından listeler.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Sorgulanacak yedekleme profilinin adı.
      * `search_text`: Dosya adı veya göreli yol için arama filtresi metni.
      * `only_with_versions`: Yalnızca `_ib_versions` altında sürümü bulunan dosyaların listelenip listelenmeyeceği.

  * **`get_file_version_timeline(cls, db, profile_name, relative_path, target_folder)`**
    * **İşlevi:** Tek bir dosyanın bugüne kadar yedeklendiği tüm tarih-saatleri ve `_ib_versions` sürümlerini veritabanından döndürür.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Dosyanın ait olduğu profil adı.
      * `relative_path`: Dosyanın kural içindeki göreli yolu.
      * `target_folder`: Dosyanın ana hedefteki klasör yolu.

  * **`get_session_restore_items(cls, db, profile_name, session_id, mode, include_later_new_files, include_all_target_folders)`**
    * **İşlevi:** Seçili yedekleme oturumu (tarih-saat) için geri döndürülebilecek dosyaların listesini veritabanından hesaplar.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `profile_name`: Sorgulanacak yedekleme profilinin adı.
      * `session_id`: Hedef zaman noktası oturumunun veritabanı kimliği.
      * `mode`: Hesaplama modu (`point_in_time` veya `session_archived`).
      * `include_later_new_files`: Tam ayna (Exact Snapshot) modunda o tarihten sonra ilk kez eklenen dosyaların da arşive kaldırılmak üzere listelenip listelenmeyeceği.
      * `include_all_target_folders`: `False` ise canlı hedef disk taraması yalnızca bu profilde bugüne kadar yedeklenen veya sürümü alınan üst klasörlerle sınırlandırılır; `True` ise tüm hedef klasörler dahil edilir.

---

### [ib_version_storage_queries.py](ib_version_storage_queries.py)

**Modül Tanımı:** ib_version_storage_queries.py modülü işlevsel görevleri yerine getirir.

#### `VersionStorageQueriesMixin` (Sınıf)

_ib_versions depolama alanı kullanımı ve saklama politikası özet sorgularını sağlayan Mixin.

  * **`_parse_iso_cutoff_timestamp(cutoff_str)`**
    * **İşlevi:** ISO/tarih metnini (YYYY-MM-DD[T ]HH:MM:SS) epoch saniyesine dönüştürür; geçersizse None döndürür.
    * **Parametreler:**
      * `cutoff_str`: Oturum bitiş veya başlangıç tarih-saat metni.

  * **`_build_tracked_top_folders_scope(conn, profile_name, all_logs, session_id)`**
    * **İşlevi:** Seçili oturumda (veya session_id yoksa profil geçmişinde) işlem görmüş üst klasör kapsamını döndürür.
    * **Parametreler:**
      * `conn`: Açık SQLite veritabanı bağlantısı.
      * `profile_name`: Sorgulanacak profil adı.
      * `all_logs`: Profilin başarılı `backup_file_logs` satırları.
      * `session_id`: Takip edilen üst klasör kapsamını yalnızca belirli bir oturumla sınırlandırmak için kullanılan isteğe bağlı oturum kimliği (`None` ise profilin tüm geçmişi taranır).

  * **`_collect_live_target_snapshot_items(cls, db, profile_name, sess_cutoff, earliest_after_map, state_at_target_map, later_new_map, deleted_at_or_before_keys, tracked_scope, allowed_drives, drive_remap)`**
    * **İşlevi:** Tam Ayna modunda veritabanı kaydı bulunmayan (önceden mevcut / SKIPPED) canlı hedef dosyalarını diskten tamamlar.
    * **Parametreler:**
      * `db`: Aktif `BackupDatabase` veritabanı örneği.
      * `profile_name`: Hedef profil adı.
      * `sess_cutoff`: Seçili oturumun kesim tarih-saat metni.
      * `earliest_after_map`: Oturumdan sonra değişmiş/silinmiş dosyaların sözlüğü.
      * `state_at_target_map`: Veritabanına göre oturum anında hedefte mevcut dosyaların sözlüğü.
      * `later_new_map`: Oturumdan sonra yeni eklenen dosyaların sözlüğü.
      * `deleted_at_or_before_keys`: Oturumda veya öncesinde silinmiş dosyaların anahtar kümesi.
      * `tracked_scope`: Verildiğinde taramayı yalnızca profilde işlem görmüş üst klasörlerle sınırlandıran kapsam sözlüğü; `None` ise tüm hedef klasörler taranır.
      * `allowed_drives`: Canlı hedef disk taramasına dahil edilecek izinli sürücü harflerinin (örn. `'D:'`) isteğe bağlı koleksiyonu (varsayılan `None`).
      * `drive_remap`: Değişen USB sürücü harflerini eski sürücüden güncel takılı sürücüye çevirmek için kullanılan isteğe bağlı eşleme sözlüğü (varsayılan `None`).

  * **`_build_policy_summary(options)`**
    * **İşlevi:** Profil seçeneklerinden (ayrı silinen dosya saklama günü `version_deleted_retention_days` dahil) okunabilir saklama politikası özeti üretir.
    * **Parametreler:**
      * `options`: Profilin sürüm saklama ve kota ayarlarını içeren sözlük.

  * **`get_storage_dashboard_rows(cls, db)`**
    * **İşlevi:** Tüm profiller ve manuel yedeklemeler için `_ib_versions` disk kullanımı ve saklama politikası (`version_deleted_retention_days` dahil) özetini döndürür.
    * **Parametreler:**
      * `db`: Sürüm ve oturum istatistiklerinin okunacağı `BackupDatabase` örneği.

  * **`_get_session_target_drives(conn, session_id, target_usb_info_json)`**
    * **İşlevi:** Seçili yedekleme oturumunun hedef sürücü harflerini (örn. {'D:'}) küme olarak döndürür.
    * **Parametreler:**
      * `conn`: Oturuma ait `backup_file_logs` ve `file_versions` hedef yol kayıtlarını sorgulamak için kullanılan SQLite veritabanı bağlantısı.
      * `session_id`: Hedef sürücü harfleri toplanacak yedekleme oturumunun sayısal kimliği.
      * `target_usb_info_json`: Oturumun hedef USB ve dizin bilgilerini taşıyan JSON metni veya sözlük listesi (varsayılan `""`).

  * **`_path_matches_target_drives(path_str, allowed_drives)`**
    * **İşlevi:** Verilen yolun sürücü harfinin izin verilen hedef sürücüler kümesinde olup olmadığını döndürür.
    * **Parametreler:**
      * `path_str`: Sürücü harfi izinli hedeflerle karşılaştırılacak dosya veya klasör yolu metni.
      * `allowed_drives`: İzin verilen büyük harfli sürücü harflerini (örn. `'D:'`) içeren koleksiyon (boşsa tüm sürücülere izin verilir).

  * **`_item_matches_tracked_scope(rel_path, rule_target_dir, target_folder, tracked_scope)`**
    * **İşlevi:** Bir dosyanın tracked_scope içindeki takip edilen üst klasör veya kök dosya kapsamında olup olmadığını döndürür.
    * **Parametreler:**
      * `rel_path`: Takip kapsamıyla karşılaştırılacak dosyanın hedef kök dizine göreli yolu.
      * `rule_target_dir`: Kök anahtarı hesaplamasında öncelikli olarak kullanılan kuralın hedef kök klasör yolu.
      * `target_folder`: `rule_target_dir` boş olduğunda kök anahtarı hesaplamak için kullanılan yedek hedef klasör yolu.
      * `tracked_scope`: `by_root`, `global_dirs`, `root_files_roots` ve `global_root_files` anahtarlarını içeren takip kapsamı sözlüğü (`None` ise tüm öğeler kabul edilir).

  * **`_parse_usb_info_items(target_usb_info_json)`**
    * **İşlevi:** Oturumun target_usb_info_json alanını sözlük listesi olarak ayrıştırır.
    * **Parametreler:**
      * `target_usb_info_json`: Sözlük listesine ayrıştırılacak hedef USB bilgisi JSON metni veya ham liste.

  * **`_extract_session_usb_keys(cls, target_usb_info_json)`**
    * **İşlevi:** Seçili oturumun target_usb_info_json kaydından USB donanım anahtarlarını (usb_key) küme olarak döndürür.
    * **Parametreler:**
      * `target_usb_info_json`: İçinden `usb_key` donanım anahtarlarının çıkarılacağı hedef USB bilgisi JSON metni veya liste.

  * **`_get_profile_sessions_usb_map(cls, conn, profile_name)`**
    * **İşlevi:** Profildeki tüm oturumların usb_key kümelerini ve kayıtlı sürücü harflerini session_id bazında döndürür.
    * **Parametreler:**
      * `conn`: `backup_sessions` tablosunu sorgulamak için kullanılan SQLite veritabanı bağlantısı.
      * `profile_name`: Oturum USB haritası çıkarılacak yedekleme profilinin adı (büyük/küçük harf duyarsız eşleştirilir).

  * **`_session_or_drive_matches(cls, session_id, path_str, allowed_drives, allowed_usb_keys, sess_usb_map)`**
    * **İşlevi:** Kayıtlı oturumun usb_key veya sürücü harfi bazında seçili oturumun hedef diskiyle eşleşip eşleşmediğini döndürür.
    * **Parametreler:**
      * `session_id`: `sess_usb_map` içinde kayıtlı USB anahtarları aranacak karşılaştırılan oturumun kimliği.
      * `path_str`: USB anahtarıyla eşleşme yapılamadığında sürücü harfi kontrolünde kullanılacak hedef yol metni.
      * `allowed_drives`: Sürücü harfi yedek kontrolünde kabul edilen hedef sürücü harfleri kümesi.
      * `allowed_usb_keys`: Seçili oturuma ait izin verilen hedef USB donanım anahtarları (`usb_key`) kümesi.
      * `sess_usb_map`: Oturum kimliklerini (`session_id`) ilgili oturumdaki `usb_key` kümelerine eşleyen sözlük.

  * **`_resolve_live_usb_drive_remap(cls, allowed_usb_keys, usb_recorded_drives)`**
    * **İşlevi:** Takılı USB donanım kimliğine göre değişen sürücü harfleri için eski->yeni sürücü eşleme tablosu döndürür.
    * **Parametreler:**
      * `allowed_usb_keys`: Canlı takılı sürücü harfi çözümlenecek izinli USB donanım anahtarları (`usb_key`) kümesi.
      * `usb_recorded_drives`: Her `usb_key` için geçmiş oturumlarda kaydedilmiş sürücü harfi kümelerini (örn. `{'E:'}`) tutan sözlük.

  * **`_remap_path_drive(path_str, drive_remap)`**
    * **İşlevi:** Verilen yolun sürücü harfini drive_remap sözlüğüne göre güncel takılı sürücü harfine çevirir.
    * **Parametreler:**
      * `path_str`: Sürücü harfi güncel takılı harfle değiştirilecek dosya veya klasör yolu metni.
      * `drive_remap`: Eski sürücü harflerini (örn. `'E:'`) güncel takılı sürücü harflerine (örn. `'F:'`) eşleyen sözlük.

  * **`_resolve_session_scope_context(cls, conn, profile_name, session_id, target_usb_info_json)`**
    * **İşlevi:** Seçili oturumun hedef sürücü, usb_key haritası ve canlı sürücü eşleme bilgilerini döndürür.
    * **Parametreler:**
      * `conn`: Oturum sürücü ve profil USB sorguları için kullanılan SQLite veritabanı bağlantısı.
      * `profile_name`: Profil oturumlarının USB haritasını çıkarmak için kullanılan yedekleme profili adı.
      * `session_id`: Hedef kapsam bağlamı çözümlenecek yedekleme oturumunun sayısal kimliği.
      * `target_usb_info_json`: Seçili oturumun hedef USB bilgilerini içeren JSON metni veya sözlük listesi (varsayılan `""`).

---

### [ib_py_ast_analyzer.py](ib_py_ast_analyzer.py)

**Modül Tanımı:** ib_py_ast_analyzer.py modülü işlevsel görevleri yerine getirir.

#### Bağımsız Fonksiyonlar

* **`_collect_target_names(target, bucket)`**
  * **İşlevi:** Atama, döngü veya with hedeflerinden tanımlanan değişken adlarını toplar.
  * **Parametreler:**
    * `target`: Değişken adları çıkarılacak AST hedef düğümü (`Name`, `Tuple`, `List`, `Starred`).
    * `bucket`: Toplanan tanımlı değişken adlarının ekleneceği küme (`set`).

* **`_find_first_undefined_name(tree)`**
  * **İşlevi:** AST kapsam analizi ile tanımsız değişken/isim kullanımını (NameError) satır ve sütunuyla bulur.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.

* **`check_python_syntax(code, filename)`**
  * **İşlevi:** Verilen Python kodunu ast.parse ve kapsam analiziyle denetler; SyntaxError veya tanımsız isim varsa döndürür.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `filename`: Sözdizimi hatası mesajlarında gösterilecek Python dosya adı.

* **`extract_code_outline(code)`**
  * **İşlevi:** Python kodundaki ClassDef, FunctionDef ve AsyncFunctionDef düğümlerini hiyerarşik ve satır numaralı çıkarır.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.

* **`collect_completion_candidates(code, prefix, max_items)`**
  * **İşlevi:** keyword, builtins, importlar ve AST/yerel tanımlardan önek eşleşen tamamlama adaylarını döndürür.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `prefix`: Otomatik tamamlama veya geçici çalıştırma dosyası adı için kullanılacak ön ek metni.
    * `max_items`: Otomatik tamamlama listesinde veya tek seferlik UI kuyruk boşaltımında işlenecek üst sınır (`int`).

* **`extract_identifier_at_position(line_text, col)`**
  * **İşlevi:** Satır ve 0-tabanlı sütun konumundaki Python sembolünü, sınırlarını ve varsa nokta öncesi niteleyicisini döndürür.
  * **Parametreler:**
    * `line_text`: Üzerinde tanımlayıcı veya Hex renk kodu aranan tekil satır metni.
    * `col`: İmlecin satır içindeki 0-tabanlı karakter sütun indeksi (`int`).

* **`_find_definition_regex_fallback(code, symbol_name)`**
  * **İşlevi:** Geçici sözdizimi hatası durumunda regex ile def/async def/class tanım satırını bulur.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.

* **`_get_enclosing_class_node(tree, cursor_line)`**
  * **İşlevi:** Verilen satır numarasını kapsayan en içteki ast.ClassDef düğümünü döndürür.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
    * `cursor_line`: İmlecin bulunduğu 1-tabanlı satır numarası (`int`).

* **`_get_enclosing_function_nodes(tree, cursor_line)`**
  * **İşlevi:** Verilen satır numarasını kapsayan FunctionDef/AsyncFunctionDef düğümlerini en içten en dışa sıralı döndürür.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
    * `cursor_line`: İmlecin bulunduğu 1-tabanlı satır numarası (`int`).

* **`_find_target_name_in_expr(target_expr, symbol_name)`**
  * **İşlevi:** Atama/döngü hedef ifadesinde (Name, Tuple, List, Starred) aranan değişken adını bulursa AST düğümünü döndürür.
  * **Parametreler:**
    * `target_expr`: İçinde hedef değişken adının arandığı AST ifade düğümü.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.

* **`_collect_bindings_in_stmts(stmts, symbol_name, out)`**
  * **İşlevi:** Deyim listesinde (alt fonksiyon/sınıf gövdelerine girmeden) sembolün yerel/blok tanımlarını toplar.
  * **Parametreler:**
    * `stmts`: İncelenecek AST deyim (`stmt`) düğümleri listesi.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.
    * `out`: Bulunan yerel/blok tanım konumlarının (`(satır, sütun, tür)`) ekleneceği liste.

* **`_find_local_binding_in_function(func_node, symbol_name)`**
  * **İşlevi:** Tek bir fonksiyon/metot kapsamında (parametreler ve yerel/blok atamaları dahil) ilk tanım konumunu döndürür.
  * **Parametreler:**
    * `func_node`: Yerel değişken bağlamının aranacağı `ast.FunctionDef` veya `ast.AsyncFunctionDef` düğümü.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.

* **`_find_self_attr_in_class(cls_node, attr_name)`**
  * **İşlevi:** Sınıf metotlarında (öncelikle __init__ içinde) self.<attr> veya cls.<attr> atamasının tanım satırını bulur.
  * **Parametreler:**
    * `cls_node`: İncelenecek sınıf tanımını temsil eden `ast.ClassDef` düğümü.
    * `attr_name`: İptal edilecek veya aranacak nesne/sınıf öznitelik adı (`str`).

* **`find_definition_in_code(code, symbol_name, cursor_line, qualifier)`**
  * **İşlevi:** Verilen Python kaynak kodunda sembolün (metot, fonksiyon, sınıf, yerel/parametre değişken, sınıf sabiti veya self özniteliği) tanım satırını bulur.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.
    * `cursor_line`: İmlecin bulunduğu 1-tabanlı satır numarası (`int`).
    * `qualifier`: Nitelikli sembol aramasında (`obj.attr`) sol taraftaki nesne/modül ön eki.

* **`_extract_imports_and_bases(code, cursor_line)`**
  * **İşlevi:** Kod içindeki import/from-import eşlemelerini ve aktif sınıfın temel (Mixin) sınıflarını çıkarır.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `cursor_line`: İmlecin bulunduğu 1-tabanlı satır numarası (`int`).

* **`resolve_local_module_file(module_str, current_file_path, level)`**
  * **İşlevi:** Proje içi Python modül adını (örn. ib_core.ib_models) mevcut dosya konumuna göre yerel .py yoluna çözümler.
  * **Parametreler:**
    * `module_str`: Yerel dosya yolu çözümlenecek Python modül adı (örn. `"ib_core.ib_models"`).
    * `current_file_path`: Modül/sembol çözümlemesinin başlatıldığı açık dosyanın tam yolu.
    * `level`: Göreli Python içe aktarmalarındaki üst dizin seviyesi sayısı (`int`).

* **`_read_text_for_goto(file_path)`**
  * **İşlevi:** Tanıma gitme analizi için hedef .py dosyasını güvenli biçimde okur.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

* **`resolve_symbol_definition(code, current_file_path, symbol_name, cursor_line, qualifier)`**
  * **İşlevi:** Sembolün tanımını önce aktif dosyada, bulunamazsa proje içi import edilen .py modüllerinde çözümler.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `current_file_path`: Modül/sembol çözümlemesinin başlatıldığı açık dosyanın tam yolu.
    * `symbol_name`: Kod içinde tanımı aranan fonksiyon, sınıf veya değişken adı.
    * `cursor_line`: İmlecin bulunduğu 1-tabanlı satır numarası (`int`).
    * `qualifier`: Nitelikli sembol aramasında (`obj.attr`) sol taraftaki nesne/modül ön eki.

---

### [ib_py_backup_mixin.py](ib_py_backup_mixin.py)

**Modül Tanımı:** ib_py_backup_mixin.py modülü işlevsel görevleri yerine getirir.

#### `PyBackupIntegrationMixin` (Sınıf)

Intelligent Backup'a özel Canlı Disk Farkı, Kayıt Öncesi Yedek ve Geçmiş Sürüm Karşılaştırma Mixin'i.

  * **`_init_backup_integration_state(self)`**
    * **İşlevi:** Canlı disk farkı, kayıt öncesi yedek tercihi ve geçmiş yedek sürümü durumlarını başlatır.

  * **`toggle_pre_save_backup(self)`**
    * **İşlevi:** Kayıt öncesi otomatik '.bak' anlık yedek alma tercihini değiştirir ve SQLite veritabanına kaydeder.

  * **`create_pre_save_snapshot(self, file_path)`**
    * **İşlevi:** Aktif tercih açıksa dosya kaydedilmeden önce mevcut disk kopyasını '.bak' olarak yedekler.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

  * **`_clear_live_diff_tags(self)`**
    * **İşlevi:** Editördeki tüm canlı diff satır arka plan etiketlerini temizler.

  * **`toggle_live_diff_preview(self, show)`**
    * **İşlevi:** Diskteki dosya ile editördeki mevcut bellek içeriği arasındaki canlı fark vurgusunu açar veya kapatır.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`refresh_live_diff_highlights(self)`**
    * **İşlevi:** Diskteki orijinal dosya ile bellek içeriğini karşılaştırıp DIFF_LINE_BG_COLORS ile vurgular.

  * **`open_backup_version_compare(self)`**
    * **İşlevi:** Düzenlenen dosyanın kayıtlı geçmiş yedek sürümü varsa VersionDiffPreviewDialog penceresini açar.

#### Bağımsız Fonksiyonlar

* **`compute_live_disk_diff_tags(disk_text, buffer_text)`**
  * **İşlevi:** Diskteki orijinal dosya ile bellek içeriği arasındaki satır farklarını (ins/chg/del) ve özetini hesaplar.
  * **Parametreler:**
    * `disk_text`: Diskteki veya yedekteki karşılaştırılacak referans dosya metni.
    * `buffer_text`: Editördeki kaydedilmemiş güncel metin tamponu içeriği.

* **`create_pre_save_snapshot_file(file_path)`**
  * **İşlevi:** Dosya üzerine yazılmadan önce diskteki mevcut kopyasını aynı dizinde '.bak' anlık yedeğine kopyalar.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

* **`find_latest_backup_version_entry(db, file_path)`**
  * **İşlevi:** Verilen dosya yolu için SQLite file_versions tablosundaki en son yedek sürümü kaydını döndürür.
  * **Parametreler:**
    * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

---

### [ib_py_diagnostics.py](ib_py_diagnostics.py)

**Modül Tanımı:** ib_py_diagnostics.py modülü işlevsel görevleri yerine getirir.

#### `PyDiagnosticsMixin` (Sınıf)

Python editörü için canlı ast.parse sözdizimi kontrolü, gelişmiş durum çubuğu ve satır kılavuzu sağlar.

  * **`_init_diagnostics_state(self)`**
    * **İşlevi:** Canlı sözdizimi denetimi ve satır uzunluğu kılavuzu için durum değişkenlerini başlatır.

  * **`_build_diagnostics_status_widgets(self, status_bar)`**
    * **İşlevi:** Alt durum çubuğuna sözdizimi durumu, satır kılavuzu ve kodlama/Python sürüm rozetlerini ekler.
    * **Parametreler:**
      * `status_bar`: Sözdizimi teşhis etiketlerinin yerleştirileceği durum çubuğu çerçevesi.

  * **`_schedule_syntax_check(self, delay_ms)`**
    * **İşlevi:** Kullanıcı yazmayı bıraktıktan 400 ms sonra canlı sözdizimi denetimini zamanlar.
    * **Parametreler:**
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

  * **`run_syntax_check(self, interactive)`**
    * **İşlevi:** Editördeki kodu ast.parse ile denetler; interactive=True ise olumlu/olumsuz açık mesaj penceresi gösterir.
    * **Parametreler:**
      * `interactive`: Doğrulama sonucunun yalnızca durum çubuğunda mı yoksa kullanıcıya açılır pencereyle mi gösterileceğini belirler (`bool`).

  * **`_apply_gutter_error_marker(self)`**
    * **İşlevi:** Sol satır numarası sütununda sözdizimi hatası olan satırın yanına kırmızı '●' işareti koyar.

  * **`jump_to_syntax_error(self, _event)`**
    * **İşlevi:** Durum çubuğundaki hata rozetine tıklandığında imleci hatalı satır ve sütuna taşır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`set_line_length_guide(self, limit, persist)`**
    * **İşlevi:** Satır uzunluğu kılavuz sınırını (0=Kapalı veya 1-500 arası herhangi bir değer) ayarlar ve kaydeder.
    * **Parametreler:**
      * `limit`: Sorgudan döndürülecek maksimum kayıt sayısı (int).
      * `persist`: Yeni satır uzunluğu kılavuzu değerinin veritabanına kalıcı kaydedilip kaydedilmeyeceğini belirler (`bool`).

  * **`cycle_line_length_guide(self, _event)`**
    * **İşlevi:** Satır uzunluğu kılavuzunu ön ayarlar (Kapalı → 80 → 100 → 120 → Kapalı) arasında döngüsel değiştirir.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`prompt_custom_line_length_guide(self, _event)`**
    * **İşlevi:** Kullanıcıdan manuel satır uzunluğu kılavuz değeri (0=Kapalı, 1-500) alır ve kalıcı kaydeder (Ctrl+Alt+G).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_update_line_guide_ruler(self)`**
    * **İşlevi:** Aktif satır uzunluğu sınırına (80/100/120) göre kod alanında dikey kılavuz çizgisini konumlandırır.

  * **`apply_line_length_guide(self)`**
    * **İşlevi:** Aktif karakter sınırını (80/100/120) aşan satır sonlarını vurgular ve dikey kılavuz çizgisini günceller.

  * **`format_cursor_status_text(self, line_no, col_no)`**
    * **İşlevi:** Gelişmiş durum çubuğu için mod, satır/sütun, seçili karakter sayısı ve meta bilgileri günceller.
    * **Parametreler:**
      * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).
      * `col_no`: İmlecin veya hedefin 1-tabanlı sütun numarası (`int`).

  * **`_build_outline_panel(self, editor_wrap)`**
    * **İşlevi:** Kod alanının sağında Ctrl+Shift+O ile açılıp kapanabilen AST Outline yan panelini oluşturur.
    * **Parametreler:**
      * `editor_wrap`: Kod editörü ve anahat (outline) panelini birlikte barındıran kapsayıcı çerçeve.

  * **`toggle_outline_panel(self, show)`**
    * **İşlevi:** AST Kod Yapısı (Outline) yan panelini açar veya kapatır (Ctrl+Shift+O).
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`refresh_outline_panel(self)`**
    * **İşlevi:** Kodun AST yapısını çıkarır; sözdizimi hatası varsa son geçerli outline önbelleğini korur.

  * **`_render_outline_list(self)`**
    * **İşlevi:** Önbellekteki outline sembollerini filtre kutusuna göre süzerek Listbox'a yazar.

  * **`_on_outline_select(self, _event)`**
    * **İşlevi:** Outline panelinden seçilen sembolün tanımlandığı satıra zıplar ve satırı vurgular.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_get_word_prefix_before_cursor(self)`**
    * **İşlevi:** İmleç öncesindeki son tanımlayıcı öneğini ve başlangıç Tkinter indeksini döndürür.

  * **`close_autocomplete_popup(self, _event)`**
    * **İşlevi:** Açık olan otomatik tamamlama öneri penceresini güvenle kapatır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`show_autocomplete_popup(self, _event)`**
    * **İşlevi:** Ctrl+Space ile imleç konumunda klavyeyle gezilebilir hafif tamamlama penceresi açar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_ac_cancel_and_focus(self, _event)`**
    * **İşlevi:** Otomatik tamamlama penceresini Esc ile kapatıp odağı kod alanına geri verir.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_ac_move_selection(self, delta)`**
    * **İşlevi:** Tamamlama listesinde Yukarı/Aşağı ok tuşlarıyla aktif seçimi kaydırır.
    * **Parametreler:**
      * `delta`: Otomatik tamamlama listesinde seçimin kaydırılacağı adım yönü (`+1` veya `-1`).

  * **`apply_autocomplete_selection(self, _event)`**
    * **İşlevi:** Tamamlama listesinde seçili olan öneriyi mevcut önekin üzerine yazar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

---

### [ib_py_editor_dialog.py](ib_py_editor_dialog.py)

**Modül Tanımı:** ib_py_editor_dialog.py modülü işlevsel görevleri yerine getirir.

#### `PyEditorDialog` (Sınıf)

Python dosyalarını satır numaralı, sözdizimi renkli görüntüleyen ve bağlam korumalı düzenleme sunan pencere.

  * **`__init__(self, parent, file_path, item_data, diff_line_tags, read_only, source_context)`**
    * **İşlevi:** Python editör penceresini bağlam koruması ve salt-okunur/düzenleme moduyla başlatır.
    * **Parametreler:**
      * `parent`: Pencereyi açan üst pencere veya uygulama örneği.
      * `file_path`: Açılacak Python dosyasının tam yolu.
      * `item_data`: Dosya boyut ve ad meta verilerini içeren isteğe bağlı sözlük.
      * `diff_line_tags`: Satır bazlı fark vurgulama etiketleri (`ins`, `chg`, `del`).
      * `read_only`: Yerel dosyalarda başlangıç salt-okunur modu (`None` ise otomatik belirlenir).
      * `source_context`: Dosyanın açıldığı kaynak bağlamı (`local`, `mtp_temp`, `backup_version`).

  * **`_update_window_title(self)`**
    * **İşlevi:** Aktif dosya adı ve salt-okunur/korumalı moda göre pencere başlığını günceller.

  * **`build_ui(self)`**
    * **İşlevi:** Üst araç çubuğunu, mod geçiş düğmesini, satır numaralı kod alanını ve durum çubuğunu oluşturur.

  * **`_on_code_key(self, event)`**
    * **İşlevi:** Salt-okunur modda yazma tuşlarını engeller; düzenleme modunda serbest bırakır.
    * **Parametreler:**
      * `event`: Tkinter klavye olayı nesnesi.

  * **`undo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda son metin değişikliğini geri alır (Ctrl+Z).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`redo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda geri alınan son değişikliği yineler (Ctrl+Y / Ctrl+Shift+Z).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`cut_selected_text(self, _event)`**
    * **İşlevi:** Düzenleme modunda seçili metni panoya keser (Ctrl+X).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`paste_from_clipboard(self, _event)`**
    * **İşlevi:** Düzenleme modunda panodaki metni imleç konumuna veya seçimin üzerine yapıştırır (Ctrl+V).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`select_all_text(self, _event)`**
    * **İşlevi:** Kod alanındaki tüm metni seçer (Ctrl+A).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`on_mode_button_click(self)`**
    * **İşlevi:** Mod düğmesine tıklandığında korumalı bağlamda farklı kaydetmeyi, yerel dosyada mod geçişini başlatır.

  * **`set_read_only(self, read_only)`**
    * **İşlevi:** Salt-okunur ve düzenleme modları arasında geçiş yapar ve hex renk kutucuklarını yönetir.
    * **Parametreler:**
      * `read_only`: Etkinleştirilecek salt-okunur durum bayrağı (`True`/`False`).

  * **`_sync_color_swatches(self)`**
    * **İşlevi:** Düzenleme modunda renk kutucuklarını temizler; salt-okunur modda tercih aktifse ekler.

  * **`toggle_readonly_swatches(self)`**
    * **İşlevi:** Salt-okunur modda hex renk kutucuklarının gösterimini isteğe bağlı açar veya kapatır.

  * **`_update_save_button_ui(self)`**
    * **İşlevi:** Kaydet düğmesinin görünüm ve etkinliğini değişiklik durumuna göre günceller.

  * **`_refresh_mode_ui(self)`**
    * **İşlevi:** Mod düğmesi görünümünü, kaydet düğmesini ve pencere başlığını aktif duruma göre günceller.

  * **`_schedule_rehighlight(self, delay_ms)`**
    * **İşlevi:** Sözdizimi renklendirmesini gecikmeli (debounce) olarak zamanlar.
    * **Parametreler:**
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

  * **`_get_visible_line_range(self)`**
    * **İşlevi:** Kod alanında görünür ilk ve son satır numaralarını ±tampon satırla döndürür.

  * **`_run_rehighlight(self)`**
    * **İşlevi:** Dosya boyutuna göre tam veya görünür aralık (viewport) sözdizimi renklendirmesini uygular.

  * **`_update_gutter(self, force)`**
    * **İşlevi:** Toplam satır sayısı değiştiğinde sol satır numarası sütununu kaydırma konumunu koruyarak günceller.
    * **Parametreler:**
      * `force`: Değişiklik olmasa bile satır numarası oluğunun (gutter) zorla yeniden çizilip çizilmeyeceğini belirler (`bool`).

  * **`_populate_code(self)`**
    * **İşlevi:** Dosya içeriğini ve satır numaralarını editöre yükleyip sözdizimi renklerini uygular.

  * **`_on_v_scroll(self, *args)`**
    * **İşlevi:** Dikey kaydırma çubuğu hareket ettiğinde kod ve satır numarası alanlarını birlikte kaydırır.
    * **Parametreler:**
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

  * **`_sync_yscroll(self, first, last)`**
    * **İşlevi:** Kod alanı kaydırıldığında dikey scrollbar ve satır numarası sütununu senkronize eder.
    * **Parametreler:**
      * `first`: Görünür aralığın başlangıç oranı (`0.0–1.0`).
      * `last`: Görünür aralığın bitiş oranı (`0.0–1.0`).

  * **`_sync_xscroll(self, first, last)`**
    * **İşlevi:** Kod alanı yatay kaydırıldığında yatay scrollbar ile dikey satır uzunluğu kılavuz çizgisini senkronize eder.
    * **Parametreler:**
      * `first`: Yatay kaydırma penceresinin başlangıç oranı (`0.0`–`1.0`).
      * `last`: Yatay kaydırma penceresinin bitiş oranı (`0.0`–`1.0`).

  * **`_update_cursor_status(self)`**
    * **İşlevi:** İmleç satır/sütun bilgisini ve aktif modu alt durum çubuğunda günceller.

  * **`goto_line_dialog(self)`**
    * **İşlevi:** Kullanıcıdan satır numarası alarak doğrudan o satıra zıplar (Ctrl+G).

  * **`change_font_size(self, delta)`**
    * **İşlevi:** Kod ve satır numarası yazı tipi boyutunu artırır/azaltır ve tercihi kaydeder.
    * **Parametreler:**
      * `delta`: Yazı tipi boyutundaki artış veya azalış miktarı.

  * **`toggle_wrap(self)`**
    * **İşlevi:** Uzun satırlar için satır kaydırma (word wrap) modunu açar veya kapatır.

  * **`copy_all_code(self)`**
    * **İşlevi:** Editördeki tüm kod içeriğini panoya kopyalar.

  * **`show_context_menu(self, event)`**
    * **İşlevi:** Kod alanında sağ tıklandığında kopyalama, arama, satıra gitme ve görünüm menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tıklama fare olayı nesnesi.

  * **`copy_rich_code_for_word(self, _event)`**
    * **İşlevi:** Seçili Python kodunu (veya tüm dosyayı) beyaz sayfa Light+ sözdizimi renkleriyle Word panosuna kopyalar.
    * **Parametreler:**
      * `_event`: İsteğe bağlı Tkinter klavye kısayol olayı nesnesi.

  * **`destroy(self)`**
    * **İşlevi:** Pencere doğrudan yok edilirken bekleyen renklendirme, sözdizimi ve konsol zamanlayıcılarını iptal eder.

#### Bağımsız Fonksiyonlar

* **`detect_source_context(file_path, source_context)`**
  * **İşlevi:** Dosyanın yerel, MTP geçici önizleme veya yedek sürümü bağlamında açıldığını belirler.
  * **Parametreler:**
    * `file_path`: Bağlamı kontrol edilecek dosyanın tam yolu.
    * `source_context`: Çağıran tarafından açıkça belirtilen bağlam adı (`local`, `mtp_temp`, `backup_version`) veya `None`.

---

### [ib_py_editor_ops.py](ib_py_editor_ops.py)

**Modül Tanımı:** ib_py_editor_ops.py modülü işlevsel görevleri yerine getirir.

#### `PyEditorOpsMixin` (Sınıf)

Python editörü için gelişmiş Bul/Değiştir (Ctrl+H) ve akıllı düzenleme işlemlerini sağlayan Mixin.

  * **`_init_find_replace_state(self)`**
    * **İşlevi:** Bul ve Değiştir çubuğu ile arama seçeneklerinin başlangıç durumlarını tanımlar.

  * **`_build_replace_bar(self)`**
    * **İşlevi:** Arama çubuğunun altında Ctrl+H ile açılıp kapanabilen Değiştir (Replace) çubuğunu oluşturur.

  * **`toggle_replace_bar(self, show)`**
    * **İşlevi:** Değiştir (Ctrl+H) çubuğunu açar veya kapatır.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`toggle_search_option(self, option_name)`**
    * **İşlevi:** Büyük/küçük harf (Aa), tam kelime (\b) veya regex (.*) arama seçeneğini değiştirir.
    * **Parametreler:**
      * `option_name`: Durumu değiştirilecek arama seçeneği anahtarı (`"case"`, `"word"`, `"regex"`).

  * **`perform_search(self)`**
    * **İşlevi:** Metinde aktif seçeneklerle (Aa, \b, Regex) tüm eşleşmeleri bulup vurgular.

  * **`_compute_replacement_text(self, matched_text)`**
    * **İşlevi:** Regex modunda geri referansları da destekleyerek eşleşen parça için yeni metni üretir.
    * **Parametreler:**
      * `matched_text`: Regex veya normal değiştirmede yeni metin üretmek için kullanılan eşleşmiş kaynak metin.

  * **`replace_current_match(self)`**
    * **İşlevi:** Aktif arama eşleşmesini yeni metinle değiştirir ve bir sonraki eşleşmeye geçer.

  * **`replace_all_matches(self)`**
    * **İşlevi:** Tüm eşleşmeleri tek Undo bloğu içinde topluca değiştirir ve değiştirilen adedi bildirir.

  * **`_bind_editor_ops_keys(self)`**
    * **İşlevi:** Akıllı girintileme ve düzenleme yardımcılarının klavye olaylarını kod alanına bağlar.

  * **`_get_selected_line_bounds(self)`**
    * **İşlevi:** Seçim varsa kapsanan başlangıç/bitiş satır numaralarını, yoksa None döndürür.

  * **`_on_smart_return(self, _event)`**
    * **İşlevi:** Enter basıldığında mevcut girintiyi korur; ':' sonrası +4, return/pass/break/continue/raise sonrası -4 uygular.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_smart_tab(self, _event)`**
    * **İşlevi:** Tek imleçte 4 boşluk ekler; çoklu satır seçiminde tüm bloğu 4 boşluk sağa kaydırır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_smart_shift_tab(self, _event)`**
    * **İşlevi:** Aktif satırın veya seçili bloğun başından en fazla 4 boşluk (veya 1 tab) silerek sola kaydırır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_smart_backspace(self, _event)`**
    * **İşlevi:** İmleç satır başındaki salt boşluk bölgesindeyse ve sütun 4'ün katıysa tek seferde 4 boşluk siler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_auto_pair_key(self, event)`**
    * **İşlevi:** Parantez/tırnak basıldığında otomatik kapatma, overtype atlama veya seçili metni sarmalama uygular.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_highlight_matching_bracket(self)`**
    * **İşlevi:** İmleç yanındaki parantezin eşleşen açılış/kapanış çiftini bracket_match etiketiyle vurgular.

  * **`toggle_comment_lines(self, _event)`**
    * **İşlevi:** Aktif satırda veya seçili satırlarda '# ' yorum önekini akıllıca ekler veya kaldırır (Ctrl+/ / Ctrl+K).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`duplicate_selection_or_line(self, _event)`**
    * **İşlevi:** Seçim varsa seçili metni hemen sonrasına, yoksa aktif satırı bir alt satıra çoğaltır (Ctrl+D).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`move_lines_vertical(self, direction, _event)`**
    * **İşlevi:** Aktif satırı veya seçili satır bloğunu bir satır yukarı (-1) veya aşağı (+1) taşır (Alt+Up/Down).
    * **Parametreler:**
      * `direction`: Satır taşıma yönü (`-1` yukarı, `+1` aşağı).
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`delete_current_line(self, _event)`**
    * **İşlevi:** Aktif satırı tek hamlede siler ve imleci aynı sütun hizasında tutar (Ctrl+Shift+K).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

#### Bağımsız Fonksiyonlar

* **`atomic_text_undo(text_widget)`**
  * **İşlevi:** Verilen tk.Text widget'ındaki tüm düzenlemeleri tek bir atomik Geri Al (Undo) bloğu olarak gruplar.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.

* **`find_text_matches(text, query, case_sensitive, whole_word, use_regex)`**
  * **İşlevi:** Verilen metinde büyük/küçük harf, tam kelime ve regex seçeneklerine göre tüm eşleşmeleri bulur.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `query`: Metin veya JSON içeriğinde aranacak kelime ya da regex deseni.
    * `case_sensitive`: Arama eşleştirmesinin büyük/küçük harf duyarlı olup olmayacağını belirler (`bool`).
    * `whole_word`: Aramada yalnızca tam kelime sınırlarıyla eşleşme yapılıp yapılmayacağını belirler (`bool`).
    * `use_regex`: Arama sorgusunun düzenli ifade (Regular Expression) olarak yorumlanıp yorumlanmayacağını belirler (`bool`).

* **`_build_line_starts(text)`**
  * **İşlevi:** Metindeki her satırın başlangıç karakter ofsetlerini artan sırada döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`_offset_to_tk_index(line_starts, offset)`**
  * **İşlevi:** Karakter ofsetini Tkinter 'satır.sütun' indeksine dönüştürür.
  * **Parametreler:**
    * `line_starts`: Karakter ofsetlerini `(satır, sütun)` konumuna çevirmek için kullanılan satır başlangıç ofset listesi.
    * `offset`: Satır/sütun veya Tkinter indeksine çevrilecek 0-tabanlı karakter ofseti (`int`).

* **`find_matching_bracket(text, cursor_offset, max_scan)`**
  * **İşlevi:** İmlecin hemen solundaki veya altındaki parantezin yığın taramasıyla eşleşen konumunu (a, b) döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `cursor_offset`: Eşleşen parantezin aranacağı imleç karakter ofseti (`int`).
    * `max_scan`: Eşleşen parantez aranırken ileri/geri taranacak maksimum karakter mesafesi (`int`).

* **`_strip_inline_comment(line)`**
  * **İşlevi:** Tırnak içindeki '#' karakterlerini koruyarak satır sonundaki Python yorumunu temizler.
  * **Parametreler:**
    * `line`: Satır içi yorum (`# ...`) temizlenecek Python kaynak kodu satırı.

* **`compute_smart_newline_indent(line_before_cursor)`**
  * **İşlevi:** İmleç öncesindeki satıra göre bir sonraki satır için akıllı 4-boşluk girintisini hesaplar.
  * **Parametreler:**
    * `line_before_cursor`: Akıllı yeni satır girintisi hesaplanacak, imlecin solundaki satır metni.

---

### [ib_py_file_mixin.py](ib_py_file_mixin.py)

**Modül Tanımı:** ib_py_file_mixin.py modülü işlevsel görevleri yerine getirir.

#### `PyEditorFileMixin` (Sınıf)

Python editörü için dosya okuma, atomik kaydetme, Dirty State ve dış değişiklik algılama metotlarını sağlar.

  * **`_compute_content_hash(text)`**
    * **İşlevi:** Verilen metin içeriğinin SHA-256 özetini hesaplar.
    * **Parametreler:**
      * `text`: Özeti hesaplanacak kod metni.

  * **`_capture_disk_stat(self)`**
    * **İşlevi:** Diskteki dosyanın son değişiklik zamanını (mtime) ve bayt boyutunu kaydeder.

  * **`_load_file_content(self)`**
    * **İşlevi:** Dosya içeriğini satır sonu biçimini tespit ederek okur; hash ve disk stat bilgisini kaydeder.

  * **`_on_text_modified(self, _event)`**
    * **İşlevi:** Kod metni değiştiğinde Dirty State durumunu, başlığı ve durum çubuğunu günceller.
    * **Parametreler:**
      * `_event`: Tkinter `<<Modified>>` olay nesnesi (isteğe bağlı).

  * **`_on_save_shortcut(self, _event)`**
    * **İşlevi:** Ctrl+S kısayolu ile dosyayı kaydeder.
    * **Parametreler:**
      * `_event`: Tkinter klavye olay nesnesi.

  * **`_on_save_as_shortcut(self, _event)`**
    * **İşlevi:** Ctrl+Shift+S kısayolu ile Farklı Kaydet diyalogunu açar.
    * **Parametreler:**
      * `_event`: Tkinter klavye olay nesnesi.

  * **`_on_reload_shortcut(self, _event)`**
    * **İşlevi:** Ctrl+R kısayolu ile dosyayı diskten yeniden yükler.
    * **Parametreler:**
      * `_event`: Tkinter klavye olay nesnesi.

  * **`_write_text_to_path(self, target_path, content)`**
    * **İşlevi:** Metni mevcut satır sonu biçimini koruyarak geçici dosya üzerinden hedefe atomik yazar.
    * **Parametreler:**
      * `target_path`: Yazılacak hedef dosya yolu.
      * `content`: Diske yazılacak metin içeriği.

  * **`_has_external_disk_change(self)`**
    * **İşlevi:** Diskteki dosyanın mtime veya boyut bilgisinin son bilinen durumdan farklı olup olmadığını döndürür.

  * **`_on_window_focus_in(self, event)`**
    * **İşlevi:** Pencere yeniden odaklandığında dosyada dış değişiklik olup olmadığını denetler.
    * **Parametreler:**
      * `event`: Tkinter `<FocusIn>` olay nesnesi.

  * **`check_external_change(self, for_save)`**
    * **İşlevi:** Diskte dış değişiklik tespit edilirse kullanıcıyı uyarır ve isterse dosyayı yeniden yükler.
    * **Parametreler:**
      * `for_save`: Kontrolün kaydetme öncesinde yapılıp yapılmadığını belirten bayrak.

  * **`save_file(self)`**
    * **İşlevi:** Aktif dosyayı UTF-8 ve mevcut satır sonuyla diske kaydeder; korumalıysa Farklı Kaydet açar.

  * **`save_file_as(self, dialog_title)`**
    * **İşlevi:** Editör içeriğini kullanıcının seçtiği yeni yerel dosya yoluna kaydedip o yola geçer.
    * **Parametreler:**
      * `dialog_title`: Dosya kaydetme diyalogunun başlık metni.

  * **`save_copy_and_edit(self)`**
    * **İşlevi:** Korumalı MTP veya yedek sürümü dosyasını yerel diske kaydedip düzenleme modunda açar.

  * **`reload_from_disk(self, force)`**
    * **İşlevi:** Dosyayı diskten yeniden okur; kaydedilmemiş değişiklik varsa kullanıcıdan onay ister.
    * **Parametreler:**
      * `force`: Onay sormadan zorla yeniden yükleme bayrağı.

  * **`_prompt_save_dirty_current_tab(self)`**
    * **İşlevi:** Aktif sekme kirliyse Kaydet / Kaydetme / İptal onayı sorar; devam edilebilirse True döndürür.

  * **`_on_close(self)`**
    * **İşlevi:** Pencere kapatılırken tüm açık sekmelerdeki kaydedilmemiş değişiklikler için onay ister.

---

### [ib_py_findbar_mixin.py](ib_py_findbar_mixin.py)

**Modül Tanımı:** Python Editör için VS Code tarzı birleşik, açılır-kapanır Bul ve Değiştir (Ctrl+F / Ctrl+H) şeridi Mixin'i.

#### `PyEditorFindBarMixin` (Sınıf)

Python editörü için başlangıçta gizli, seçili kelimeyi otomatik dolduran birleşik Bul/Değiştir şeridini sağlar.

---

  * **`_build_replace_bar(self)`**
    * **İşlevi:** Başlangıçta gizli, Ctrl+F / Ctrl+H ile açılan birleşik Bul ve Değiştir şeridini oluşturur.

  * **`_prefill_search_from_selection(self)`**
    * **İşlevi:** Editörde tek satırlık seçili bir kelime/ifade varsa arama kutusunu otomatik doldurur.

  * **`toggle_find_bar(self, show, prefill_selection)`**
    * **İşlevi:** Birleşik Bul şeridini açar veya kapatır; açılırken seçili kelimeyi otomatik doldurabilir.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).
      * `prefill_selection`: Arama çubuğu açıldığında editördeki seçili metnin arama kutusuna otomatik doldurulup doldurulmayacağı (`bool`).

  * **`_focus_search(self)`**
    * **İşlevi:** Ctrl+F ile birleşik Bul şeridini açıp (varsa seçili kelimeyle) arama kutusuna odaklanır.

  * **`search_selected_text(self)`**
    * **İşlevi:** Bağlam menüsünden seçili metni birleşik Bul şeridinde arar.

  * **`toggle_replace_bar(self, show)`**
    * **İşlevi:** Birleşik şeridin içindeki Değiştir (Ctrl+H) alt satırını açar veya kapatır.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

---

### [ib_py_formatter.py](ib_py_formatter.py)

**Modül Tanımı:** ib_py_formatter.py modülü işlevsel görevleri yerine getirir.

#### `PyFormatterMixin` (Sınıf)

Python editörü için yerleşik kod temizleme ve opsiyonel ruff/black/flake8 biçimlendirme (Ctrl+Shift+F) sağlar.

  * **`_apply_formatted_code_single_undo(self, new_code)`**
    * **İşlevi:** Biçimlendirilmiş kodu tek bir Undo bloğu içinde editöre uygular ve imleç konumunu korur.
    * **Parametreler:**
      * `new_code`: Tek geri alma (undo) adımıyla editöre uygulanacak biçimlendirilmiş yeni Python kodu.

  * **`format_or_clean_code(self, _event)`**
    * **İşlevi:** Ctrl+Shift+F ile sistemde varsa ruff/black/flake8, yoksa yerleşik clean_python_code() çalıştırır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

#### Bağımsız Fonksiyonlar

* **`clean_python_code(code)`**
  * **İşlevi:** Ek paket gerektirmeden satır sonu boşluklarını temizler, satır başı Tab'ı 4 boşluk yapar ve sona tek '\n' ekler.
  * **Parametreler:**
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.

* **`detect_external_formatter()`**
  * **İşlevi:** Sistemde ruff, black veya flake8 araçlarından hangisinin kurulu olduğunu öncelik sırasıyla algılar.

* **`run_external_formatter(tool_name, tool_path, code, timeout_sec)`**
  * **İşlevi:** Kurulu harici biçimlendiriciyi (ruff/black) veya denetleyiciyi (flake8) PowerShell kullanmadan çalıştırır.
  * **Parametreler:**
    * `tool_name`: Çalıştırılacak harici Python kod biçimlendiricinin adı (`"black"`, `"autopep8"` vb.).
    * `tool_path`: Harici Python kod biçimlendirici yürütülebilir dosyasının tam yolu.
    * `code`: Analiz edilecek, biçimlendirilecek veya tamamlanacak Python kaynak kodu metni.
    * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).

---

### [ib_py_goto_mixin.py](ib_py_goto_mixin.py)

**Modül Tanımı:** Python Editör için Ctrl + Tık / F12 Tanıma Git (Go to Definition) ve sekmeler arası Alt+Sol/Sağ gezinti geçmişi Mixin'i.

#### `PyEditorGotoMixin` (Sınıf)

PyEditorGotoMixin sınıfı.

  * **`_init_goto_state(self)`**
    * **İşlevi:** Tanıma gitme vurgu ve geri/ileri gezinti geçmişi yığınlarını başlatır.

  * **`_bind_goto_events(self, txt)`**
    * **İşlevi:** Verilen tk.Text bileşenine Ctrl + Hover link vurgusu ve Ctrl + Tık tanıma gitme olaylarını bağlar.
    * **Parametreler:**
      * `txt`: Go-to-definition fare/klavye olaylarının bağlanacağı `tk.Text` bileşeni.

  * **`_clear_goto_hover(self, _event)`**
    * **İşlevi:** Ctrl + Hover ile eklenen mavi bağlantı alt çizgisini ve el imlecini temizler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_code_mouse_motion(self, event)`**
    * **İşlevi:** Ctrl tuşu basılıyken fare altındaki çözümlenebilir sembolü altı çizili mavi bağlantı gibi vurgular.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_ctrl_click_goto(self, event)`**
    * **İşlevi:** Ctrl + Sol Tık yapıldığında imleç altındaki metodun/sınıfın tanımına atlar.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_get_current_nav_location(self, tk_index)`**
    * **İşlevi:** Aktif sekme, dosya yolu ve verilen (veya imleç) konumunu gezinti geçmişi kaydı olarak döndürür.
    * **Parametreler:**
      * `tk_index`: Tkinter metin indeksi dizgisi (örn. `"12.4"` veya `"insert"`).

  * **`_jump_to_line_and_flash(self, line_no, col_no)`**
    * **İşlevi:** Aktif sekmede belirtilen satıra zıplar, ekranı ortalar ve kısa süreli vurgu gösterir.
    * **Parametreler:**
      * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).
      * `col_no`: İmlecin veya hedefin 1-tabanlı sütun numarası (`int`).

  * **`_clear_goto_flash(self, widget)`**
    * **İşlevi:** Tanıma atlama sonrasında eklenen geçici vurguyu temizler.
    * **Parametreler:**
      * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.

  * **`goto_definition_at_index(self, tk_index)`**
    * **İşlevi:** Verilen (veya aktif imleç) konumdaki metot/fonksiyon/sınıf tanımına aynı veya yeni sekmede atlar (F12 / Ctrl+Tık).
    * **Parametreler:**
      * `tk_index`: Tkinter metin indeksi dizgisi (örn. `"12.4"` veya `"insert"`).

  * **`_navigate_to_history_entry(self, entry)`**
    * **İşlevi:** Gezinti geçmişindeki bir sekme/dosya ve satır konumuna geçiş yapar.
    * **Parametreler:**
      * `entry`: Gezinme geçmişi, sürüm karşılaştırması veya rapor özetine ait tekil kayıt sözlüğü.

  * **`jump_nav_back(self, _event)`**
    * **İşlevi:** Alt + Sol Ok ile tanıma gitmeden önceki satır veya sekmeye geri döner.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`jump_nav_forward(self, _event)`**
    * **İşlevi:** Alt + Sağ Ok ile geri dönülen konumdan sonraki tanıma ileri gider.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

---

### [ib_py_menu_mixin.py](ib_py_menu_mixin.py)

**Modül Tanımı:** ib_py_menu_mixin.py modülü işlevsel görevleri yerine getirir.

#### `PyEditorMenuMixin` (Sınıf)

Python editörü için tam kapsamlı üst menü çubuğunu ve F1 tarayıcı yardım açıcısını sağlayan Mixin.

  * **`_build_editor_menubar(self)`**
    * **İşlevi:** Dosya, Düzen, Görünüm, Çalıştır, Yedekleme ve Yardım menülerini tüm kısayollarla oluşturur.

  * **`_sync_backup_menu_state(self)`**
    * **İşlevi:** Yedekleme menüsündeki onay kutusu ve geçmiş sürüm karşılaştırma durumunu günceller.

  * **`open_editor_help(self, _event)`**
    * **İşlevi:** Python editörü HTML yardım belgesini (ib_edit_yardim.html) varsayılan internet tarayıcısında açar (F1).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_escape_key(self, _event)`**
    * **İşlevi:** Esc basıldığında geçici çubukları/açılır pencereleri kapatır; salt-okunur moddaysa pencereyi kapatır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_console_shortcut(self)`**
    * **İşlevi:** Ctrl+J kısayoluyla alt konsol panelini açar veya kapatır.

  * **`_on_clear_console_shortcut(self)`**
    * **İşlevi:** Ctrl+L kısayoluyla konsol çıktısını temizler.

  * **`_on_wrap_shortcut(self)`**
    * **İşlevi:** Alt+Z kısayoluyla satır kaydırma (Word Wrap) modunu açar/kapatır.

  * **`_on_line_guide_shortcut(self)`**
    * **İşlevi:** Alt+G kısayoluyla satır uzunluğu kılavuzunu (Kapalı/80/100/120) döngüsel olarak değiştirir.

  * **`_on_custom_line_guide_shortcut(self)`**
    * **İşlevi:** Ctrl+Alt+G kısayoluyla manuel satır uzunluğu kılavuzu giriş penceresini açar.

  * **`_on_mode_shortcut(self)`**
    * **İşlevi:** Ctrl+E kısayoluyla Salt-Okunur / Düzenleme modu geçişini tetikler.

  * **`_on_new_tab_shortcut(self)`**
    * **İşlevi:** Ctrl+N kısayoluyla yalnızca düzenleme modunda yeni boş sekme açar.

  * **`_on_open_tab_shortcut(self)`**
    * **İşlevi:** Ctrl+O kısayoluyla yalnızca düzenleme modunda yeni sekmede dosya açar.

  * **`_on_live_diff_shortcut(self)`**
    * **İşlevi:** Ctrl+Shift+D kısayoluyla Canlı Disk Farkı vurgusunu açar/kapatır.

  * **`_on_versions_shortcut(self)`**
    * **İşlevi:** Ctrl+Shift+V kısayoluyla Yedek Sürümleriyle Karşılaştırma penceresini açar.

  * **`_on_syntax_check_shortcut(self)`**
    * **İşlevi:** F7 kısayoluyla etkileşimli sözdizimi denetimini çalıştırır.

  * **`_on_font_shortcut(self, delta)`**
    * **İşlevi:** Ctrl++ / Ctrl+- kısayollarıyla yazı tipi boyutunu büyütür veya küçültür.
    * **Parametreler:**
      * `delta`: Yazı tipi boyutuna eklenecek/çıkarılacak punto değişim miktarı (`int`).

  * **`_on_font_reset_shortcut(self)`**
    * **İşlevi:** Ctrl+0 kısayoluyla yazı tipi boyutunu varsayılan 13pt değerine sıfırlar.

  * **`_on_ctrl_mousewheel(self, event)`**
    * **İşlevi:** Ctrl + Fare tekerleği ile yazı tipi boyutunu büyütür veya küçültür.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_bind_window_shortcuts(self)`**
    * **İşlevi:** Editör penceresi düzeyindeki tüm klavye ve fare kısayollarını bağlar.

  * **`apply_editor_font_size(self)`**
    * **İşlevi:** Kod alanı, satır numaraları, konsol, Outline paneli ve durum çubuğunun yazı tipini tek boyutta eşitler.

#### Bağımsız Fonksiyonlar

* **`_resolve_local_file_path_for_app(app, item_name)`**
  * **İşlevi:** Ana uygulamadaki aktif yerel/USB klasörden seçili dosyanın tam yerel yolunu çözümler.
  * **Parametreler:**
    * `item_name`: Yerel dosya yolu çözümlenecek dosya veya klasör adı.

* **`open_python_item_in_editor(app, item_data, read_only)`**
  * **İşlevi:** Ana pencere sağ tablosundan seçilen Python dosyasını (yerel veya MTP) Python Editöründe (isteğe bağlı salt-okunur/viewer modunda) açar.
  * **Parametreler:**
    * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.
    * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).

---

### [ib_py_run_config.py](ib_py_run_config.py)

**Modül Tanımı:** ib_py_run_config.py modülü işlevsel görevleri yerine getirir.

#### `PyRunConfigBar` (Sınıf)

Alt konsol üstünde Python yorumlayıcı, çalışma dizini (cwd), sys.argv, Temp/Save modu ve F9 seçili çalıştırma çubuğu.

  * **`__init__(self, master, db, file_path, on_run_selection)`**
    * **İşlevi:** Çalıştırma yapılandırma çubuğunu mevcut dosya yolu ve veritabanı tercihleriyle oluşturur.
    * **Parametreler:**
      * `master`: Üst pencere veya çerçeve (frame) bileşeni.
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `on_run_selection`: Konsol veya yapılandırma çubuğundan `Seçili Kodu Çalıştır` tetiklendiğinde çağrılacak fonksiyon.

  * **`_on_interpreter_selected(self, chosen_exe)`**
    * **İşlevi:** Seçilen Python yorumlayıcı yolunu SQLite veritabanı ayarlarına kaydeder.
    * **Parametreler:**
      * `chosen_exe`: Kullanıcının seçtiği Python yorumlayıcı yürütülebilir dosya yolu.

  * **`_on_run_mode_selected(self, chosen_mode)`**
    * **İşlevi:** Seçilen çalıştırma modunu ('Temp Run' / 'Save & Run') SQLite veritabanı ayarlarına kaydeder.
    * **Parametreler:**
      * `chosen_mode`: Kullanıcının seçtiği betik çalıştırma modu (`"in_place"` veya `"temp_copy"`).

  * **`set_run_mode(self, mode)`**
    * **İşlevi:** Çalıştırma modunu ('Temp Run', 'Temp Run (Klasöründe)' veya 'Save & Run') ayarlayıp SQLite veritabanına kaydeder.
    * **Parametreler:**
      * `mode`: Çalıştırma modu (`"in_place"` veya `"temp_copy"`).

  * **`browse_interpreter(self)`**
    * **İşlevi:** Kullanıcının özel bir python.exe yorumlayıcısı seçmesini sağlar ve tercihi kaydeder.

  * **`browse_cwd(self)`**
    * **İşlevi:** Betik çalıştırma çalışma dizinini (cwd) klasör seçici ile günceller.

  * **`get_python_exe(self)`**
    * **İşlevi:** Aktif seçili Python yorumlayıcısının yolunu döndürür (geçersizse sys.executable).

  * **`get_cwd(self, fallback_dir)`**
    * **İşlevi:** Aktif çalışma dizinini (cwd) döndürür (geçersizse dosya klasörüne düşer).
    * **Parametreler:**
      * `fallback_dir`: Betik yolu henüz kaydedilmemişse kullanılacak varsayılan çalışma dizini.

  * **`get_args_text(self)`**
    * **İşlevi:** Komut satırı argüman kutusundaki ham metni döndürür.

  * **`get_run_mode(self)`**
    * **İşlevi:** Aktif çalıştırma modunu ('Temp Run', 'Temp Run (Klasöründe)' veya 'Save & Run') döndürür.

#### Bağımsız Fonksiyonlar

* **`discover_python_interpreters(file_path, saved_custom_exe, max_parent_levels)`**
  * **İşlevi:** Dosya dizini ve üst dizinlerdeki .venv/venv yorumlayıcılarını, kayıtlı özel yolu ve sys.executable'ı listeler.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
    * `saved_custom_exe`: Kullanıcının daha önce seçip kaydettiği özel Python yorumlayıcı yolu.
    * `max_parent_levels`: Python sanal ortamı (`.venv`/`venv`) aranırken çıkılacak en fazla üst klasör sayısı (`int`).

* **`parse_cli_args_safe(args_str)`**
  * **İşlevi:** Komut satırı argüman dizesini shlex.split ile güvenli liste olarak ayrıştırır (PowerShell kullanmadan).
  * **Parametreler:**
    * `args_str`: Kullanıcının girdiği komut satırı argümanları metni.

---

### [ib_py_runner.py](ib_py_runner.py)

**Modül Tanımı:** ib_py_runner.py modülü işlevsel görevleri yerine getirir.

#### `PythonCodeRunner` (Sınıf)

Python betiklerini PowerShell kullanmadan izole alt süreçte çalıştıran ve çıktıları canlı aktaran motor.

  * **`__init__(self)`**
    * **İşlevi:** Çalıştırıcı durumunu ve iş parçacığı güvenli çıktı kuyruğunu başlatır.

  * **`is_running(self)`**
    * **İşlevi:** Alt süreç halen çalışıyorsa True döndürür.

  * **`start(self, script_path, python_exe, cwd, args, temp_script_path)`**
    * **İşlevi:** Verilen Python betiğini izole alt süreçte başlatır ve stdout/stderr okuma iş parçacıklarını açar.
    * **Parametreler:**
      * `script_path`: Çalıştırılacak Python betiğinin tam dosya yolu.
      * `python_exe`: Alt süreçte betiği çalıştıracak Python yorumlayıcı yolu.
      * `cwd`: Alt sürecin çalıştırılacağı çalışma dizini (Current Working Directory) yolu.
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.
      * `temp_script_path`: Varsa çalıştırma bitiminde temizlenecek geçici kopya betik dosyası yolu.

  * **`_read_stream(self, stream, tag, run_id)`**
    * **İşlevi:** Alt sürecin stdout veya stderr akışını satır satır okuyup yalnızca aktif çalışma için kuyruğa ekler.
    * **Parametreler:**
      * `stream`: Satır satır okunacak alt süreç `stdout` veya `stderr` akış nesnesi.
      * `tag`: Çıktının ait olduğu akış etiketi (`"stdout"` veya `"stderr"`).
      * `run_id`: Güncel çalıştırma/işçi kimliğini doğrulayarak eski iş parçacığı çıktısını elemek için kullanılan kimlik (`int`).

  * **`_wait_for_exit(self, proc, t_out, t_err, run_id)`**
    * **İşlevi:** Alt sürecin ve çıktı iş parçacıklarının bitmesini bekleyip çıkış olayını _is_running kapanmadan önce kuyruğa yazar.
    * **Parametreler:**
      * `proc`: Çıkışı beklenecek aktif `subprocess.Popen` alt süreç nesnesi.
      * `t_out`: `stdout` akışını okuyan ve bitişi beklenecek iş parçacığı (`Thread`).
      * `t_err`: `stderr` akışını okuyan ve bitişi beklenecek iş parçacığı (`Thread`).
      * `run_id`: Güncel çalıştırma/işçi kimliğini doğrulayarak eski iş parçacığı çıktısını elemek için kullanılan kimlik (`int`).

  * **`_cleanup_temp_script(self)`**
    * **İşlevi:** Geçici çalıştırma için oluşturulan kopya betik dosyasını güvenle siler.

  * **`send_stdin(self, text)`**
    * **İşlevi:** Çalışan alt sürecin standart girdisine (stdin) canlı metin gönderir.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

  * **`stop(self)`**
    * **İşlevi:** Çalışan alt süreci önce terminate(), yanıt vermezse kısa süre sonra kill() ile sonlandırır.

  * **`drain_events(self)`**
    * **İşlevi:** Kuyrukta birikmiş tüm çıktı ve çıkış olaylarını engellemeden liste olarak döndürür.

#### `PyConsolePanel` (Sınıf)

Python editörü altında yer alan, renkli stdout/stderr çıktıları ve durum rozetleri sunan konsol paneli.

  * **`__init__(self, master, on_run, on_stop, on_close, on_traceback_click, on_stdin_submit, db, file_path, on_run_selection)`**
    * **İşlevi:** Alt konsol başlık çubuğunu, çalıştırma yapılandırmasını, çıktı alanını ve stdin kutusunu oluşturur.
    * **Parametreler:**
      * `master`: Üst pencere veya çerçeve (frame) bileşeni.
      * `on_run`: Konsol panelinden `Çalıştır` tetiklendiğinde çağrılacak geri çağırım fonksiyonu.
      * `on_stop`: Konsol panelinden `Durdur` tetiklendiğinde çağrılacak geri çağırım fonksiyonu.
      * `on_close`: Konsol paneli kapatma düğmesine basıldığında çağrılacak geri çağırım fonksiyonu.
      * `on_traceback_click`: Konsoldaki hata izi (traceback) dosya/satır bağlantısına tıklandığında çağrılacak fonksiyon.
      * `on_stdin_submit`: Konsol alt giriş kutusundan çalışan sürece satır gönderildiğinde çağrılacak fonksiyon.
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `on_run_selection`: Konsol veya yapılandırma çubuğundan `Seçili Kodu Çalıştır` tetiklendiğinde çağrılacak fonksiyon.

  * **`set_font_size(self, size)`**
    * **İşlevi:** Konsol çıktı alanı ve stdin giriş kutusunun yazı tipi boyutunu kod ekranıyla eşitler.
    * **Parametreler:**
      * `size`: Boyut, punto veya piksel büyüklüğü değeri.

  * **`_submit_stdin(self)`**
    * **İşlevi:** Giriş kutusundaki metni konsolda yankılayıp çalışan sürece stdin olarak iletir.

  * **`append_text(self, text, tag)`**
    * **İşlevi:** Konsol metin alanına belirtilen renk etiketiyle metin ekler ve sona kaydırır.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
      * `tag`: Metne uygulanacak konsol renk etiketi (`"stdout"`, `"stderr"` veya `"info"`).

  * **`clear_output(self)`**
    * **İşlevi:** Konsol çıktısını temizler.

  * **`copy_output(self)`**
    * **İşlevi:** Konsoldaki tüm çıktı metnini panoya kopyalar.

  * **`set_running_state(self, running, start_time_str)`**
    * **İşlevi:** Süreç çalışırken veya durduğunda Çalıştır/Durdur butonlarını ve başlangıç rozetini günceller.
    * **Parametreler:**
      * `running`: Konsol panelinde aktif bir betiğin çalışmakta olup olmadığını belirten bayrak (`bool`).
      * `start_time_str`: Konsol başlığında gösterilecek betik başlangıç saati dizesi.

  * **`set_finished_state(self, exit_code, elapsed_sec, stopped)`**
    * **İşlevi:** Süreç tamamlandığında çalışma süresi ve çıkış kodu rozetlerini günceller.
    * **Parametreler:**
      * `exit_code`: Tamamlanan alt sürecin sistem çıkış kodu (`int`).
      * `elapsed_sec`: Betik çalıştırmasının saniye cinsinden toplam süresi (`float`).
      * `stopped`: Çalıştırmanın kullanıcı tarafından durdurulup durdurulmadığını belirten bayrak (`bool`).

#### `PyRunnerControllerMixin` (Sınıf)

Python editörü için alt konsol aç/kapat, betik çalıştırma, durdurma ve canlı kuyruk okuma metotlarını sağlar.

  * **`toggle_console_panel(self, show)`**
    * **İşlevi:** Bölünebilir alt konsol panelini açar veya kapatır (Ctrl+`).
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`_position_console_sash(self)`**
    * **İşlevi:** Konsol ilk açıldığında çıktı alanının rahat okunması için panel yüksekliğini pencerenin ~%38'ine ayarlar.

  * **`_launch_runner_with_config(self, script_path, display_label, temp_script_path)`**
    * **İşlevi:** Çalıştırma yapılandırma çubuğundaki yorumlayıcı, cwd ve sys.argv ayarlarıyla alt süreci başlatır.
    * **Parametreler:**
      * `script_path`: Çalıştırılacak Python betiğinin tam dosya yolu.
      * `display_label`: Konsol başlığında ve durum bilgisinde gösterilecek çalıştırılan betik etiketi.
      * `temp_script_path`: Varsa çalıştırma bitiminde temizlenecek geçici kopya betik dosyası yolu.

  * **`_create_temp_run_script(self, content, prefix, in_place)`**
    * **İşlevi:** Geçici çalıştırma betiğini uygun klasörde oluşturur; klasör korumalı veya yazılamazsa güvenli sistem Temp klasörüne düşer.
    * **Parametreler:**
      * `content`: Dosyaya yazılacak, geçici betiğe aktarılacak veya editöre yüklenecek metin içeriği.
      * `prefix`: Otomatik tamamlama veya geçici çalıştırma dosyası adı için kullanılacak ön ek metni.
      * `in_place`: Betiğin dosya yerinde mi yoksa geçici kopyadan mı çalıştırılacağını belirten bayrak (`bool`).

  * **`run_current_script(self)`**
    * **İşlevi:** Aktif Python kodunu Temp Run, Temp Run (Klasöründe) veya Save & Run modunda çalıştırır (F5).

  * **`run_selected_code(self, _event)`**
    * **İşlevi:** Editörde seçili kod bloğunu (seçim yoksa aktif satırı) aktif geçici modda çalıştırır (F9).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`stop_current_script(self)`**
    * **İşlevi:** Çalışmakta olan Python alt sürecini güvenle durdurur (Shift+F5).

  * **`_schedule_runner_poll(self)`**
    * **İşlevi:** Runner çıktı kuyruğunu 40 ms aralıkla ana UI iş parçacığında okumayı zamanlar.

  * **`_poll_runner_queue(self)`**
    * **İşlevi:** Runner kuyruğundaki stdout/stderr/exit olaylarını tüketip konsola donma olmadan yazar.

  * **`send_console_stdin(self, text)`**
    * **İşlevi:** Alt konsoldan girilen metni satır sonuyla birlikte çalışan alt sürece gönderir.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

  * **`_clear_error_jump_highlight(self)`**
    * **İşlevi:** Traceback zıplamasıyla eklenen geçici kırmızı satır vurgusunu temizler.

  * **`jump_to_error_line(self, line_no)`**
    * **İşlevi:** Editörde belirtilen hata satırına zıplar ve satırı geçici kırmızı arka planla vurgular.
    * **Parametreler:**
      * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).

  * **`_on_traceback_link_click(self, tb_file, line_no)`**
    * **İşlevi:** Tıklanan traceback linki aktif dosyadaysa satıra zıplar; farklı yerel dosyaysa durum bildirip açmayı önerir.
    * **Parametreler:**
      * `tb_file`: Konsoldaki hata izi bağlantısından okunan kaynak dosya yolu.
      * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).

#### Bağımsız Fonksiyonlar

* **`parse_traceback_links(text)`**
  * **İşlevi:** Traceback metnindeki 'File "...", line N' eşleşmelerini (start, end, path, line_no) listesi olarak döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

---

### [ib_py_tabs_mixin.py](ib_py_tabs_mixin.py)

**Modül Tanımı:** Python Editör için VS Code tarzı çoklu sekme (Multi-Tab), Yeni Boş Sekme (Ctrl+N) ve sekme yaşam döngüsü Mixin'i.

#### `PyEditorTabsMixin` (Sınıf)

PyEditorTabsMixin sınıfı.

  * **`_init_tabs_state(self)`**
    * **İşlevi:** Çoklu sekme durumu ve sayaçlarını başlatır.

  * **`get_active_tab_display_name(self)`**
    * **İşlevi:** Aktif sekmenin görünen dosya adını (kaydedilmemişse Adsız-N.py) döndürür.

  * **`_get_tab_by_id(self, tab_id)`**
    * **İşlevi:** Verilen kimliğe sahip sekme kaydını döndürür.
    * **Parametreler:**
      * `tab_id`: İşlem yapılacak veya seçilecek sekmenin benzersiz kimliği (`str`).

  * **`find_tab_by_path(self, file_path)`**
    * **İşlevi:** Aynı yerel dosya yoluna sahip açık bir sekme varsa kaydını döndürür.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

  * **`_build_tab_bar(self)`**
    * **İşlevi:** Üst araç çubuğunun hemen altında VS Code tarzı sekme şeridini oluşturur.

  * **`_create_code_text_widget(self, parent_frame)`**
    * **İşlevi:** Sekme için tüm etiketleri, olay bağlamaları ve Undo geçmişi bağımsız bir tk.Text bileşeni oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`_make_tab_record(self, text_widget, file_path, display_name, read_only, source_context, diff_line_tags, item_data)`**
    * **İşlevi:** Sekmenin tüm bağımsız belge durumlarını tutan kayıt sözlüğünü oluşturur.
    * **Parametreler:**
      * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `display_name`: Sekme başlığında görüntülenecek kısa dosya veya belge adı.
      * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).
      * `source_context`: JSON veya Python dosyasının nereden açıldığını belirten kaynak bağlamı (`"disk"`, `"mtp"` vb.).
      * `diff_line_tags`: Canlı disk/yedek karşılaştırmasında satırlara uygulanacak fark etiketleri sözlüğü.
      * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.

  * **`_register_initial_tab(self)`**
    * **İşlevi:** Editör ilk açıldığında yüklenen ilk dosyayı 1. sekme olarak kaydeder.

  * **`_snapshot_active_tab(self)`**
    * **İşlevi:** Aktif belgenin pencere üzerindeki tüm durum alanlarını sekme kaydına senkronize eder.

  * **`_apply_tab_to_editor(self, tab, focus_editor)`**
    * **İşlevi:** Verilen sekmenin metin bileşenini ve tüm belge alanlarını aktif editöre yükler.
    * **Parametreler:**
      * `tab`: Editör arayüzüne uygulanacak aktif sekme kayıt sözlüğü.
      * `focus_editor`: Sekme geçişinden sonra odağın otomatik olarak kod metin alanına verilip verilmeyeceğini belirler (`bool`).

  * **`switch_to_tab(self, tab_id, focus_editor)`**
    * **İşlevi:** Belirtilen sekme kimliğine geçiş yapar.
    * **Parametreler:**
      * `tab_id`: İşlem yapılacak veya seçilecek sekmenin benzersiz kimliği (`str`).
      * `focus_editor`: Sekme geçişinden sonra odağın otomatik olarak kod metin alanına verilip verilmeyeceğini belirler (`bool`).

  * **`cycle_tab(self, delta)`**
    * **İşlevi:** Ctrl+Tab / Ctrl+Shift+Tab ile açık sekmeler arasında döngüsel geçiş yapar.
    * **Parametreler:**
      * `delta`: Sekme listesinde ileri veya geri geçiş adımı (`+1` veya `-1`).

  * **`new_untitled_tab(self, initial_text)`**
    * **İşlevi:** Dosya → Yeni (Ctrl+N) ile yeni boş bir Python sekmesi açar; ilk kayıtta dosya adı sorar.
    * **Parametreler:**
      * `initial_text`: Yeni oluşturulan adsız Python sekmesine yerleştirilecek başlangıç metni.

  * **`open_file_in_new_tab(self, file_path, read_only, source_context, target_line, item_data)`**
    * **İşlevi:** Belirtilen (veya dosya seçiciden seçilen) Python dosyasını yeni sekmede açar; zaten açıksa o sekmeye geçer.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).
      * `source_context`: JSON veya Python dosyasının nereden açıldığını belirten kaynak bağlamı (`"disk"`, `"mtp"` vb.).
      * `target_line`: Dosya yeni sekmede açıldığında otomatik atlanacak hedef satır numarası (`int`).
      * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.

  * **`close_tab(self, tab_id)`**
    * **İşlevi:** Belirtilen sekmeyi (kirliyse onay alarak) kapatır; son sekme kapanırsa pencereyi kapatır.
    * **Parametreler:**
      * `tab_id`: İşlem yapılacak veya seçilecek sekmenin benzersiz kimliği (`str`).

  * **`_sync_active_tab_metadata(self)`**
    * **İşlevi:** Aktif sekmenin başlık, kirli durum ve dosya yolu bilgisini sekme şeridine anında yansıtır.

  * **`refresh_tab_bar(self)`**
    * **İşlevi:** Sekme şeridindeki tüm açık sekme düğmelerini aktif vurgusu ve kapatma (×) düğmesiyle yeniler.

---

### [ib_py_toolbar_mixin.py](ib_py_toolbar_mixin.py)

**Modül Tanımı:** Python Editör için üst komut çubuğu, 6 gruplu ikonlu kodlama araç çubuğu, kod şablonları ve açılır-kapanır Bul/Değiştir şeridi Mixin'i.

#### `PyEditorToolbarMixin` (Sınıf)

Python editörü için modern üst komut çubuğu, 6 gruplu ikon araç çubuğu ve açılır-kapanır Bul/Değiştir şeridi sağlar.

  * **`_build_top_command_bar(self)`**
    * **İşlevi:** En üstteki ana komut çubuğunu (Mod, Dosya, Çalıştır, Paneller) ve zengin ipuçlarını oluşturur.

  * **`_sync_toolbar_run_mode_binding(self)`**
    * **İşlevi:** Üst araç çubuğu çalıştırma modu seçicisini alt konsol yapılandırma çubuğuyla tek değişkene bağlar.

  * **`_on_toolbar_run_mode_changed(self, chosen_mode)`**
    * **İşlevi:** Üst çubuktan seçilen çalıştırma modunu kalıcı ayarlara ve konsol çubuğuna yansıtır.
    * **Parametreler:**
      * `chosen_mode`: Kullanıcının seçtiği betik çalıştırma modu (`"in_place"` veya `"temp_copy"`).

  * **`_build_coding_toolbar(self)`**
    * **İşlevi:** MD Editör tarzı 6 mantıksal gruplu, ince ayraçlı ve zengin tooltipli 2. satır kodlama araç çubuğunu oluşturur.

  * **`indent_selected_or_current_lines(self, _event)`**
    * **İşlevi:** Araç çubuğundan tetiklendiğinde aktif satırın veya seçili satırların başına 4 boşluk girinti ekler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_show_snippet_menu(self)`**
    * **İşlevi:** { }▾ düğmesinin hemen altında Python kod şablonları açılır menüsünü gösterir.

  * **`insert_python_snippet(self, snippet_key)`**
    * **İşlevi:** Seçilen Python kod şablonunu imlecin mevcut girintisine uyumlu biçimde (seçimi sararak) koda ekler.
    * **Parametreler:**
      * `snippet_key`: Editöre eklenecek hazır Python kod parçacığının anahtar adı.

  * **`_refresh_toolbars_for_mode(self)`**
    * **İşlevi:** Salt-okunur / düzenleme moduna göre üst bar ve 2. satır ikon çubuğundaki düğmelerin görünürlüğünü günceller.

  * **`_sync_toolbar_toggle_states(self)`**
    * **İşlevi:** Açık/kapalı durumlu araç çubuğu düğmelerinin aktif mavi vurgu rengini senkronize eder.

  * **`toggle_console_panel(self, show)`**
    * **İşlevi:** Alt konsolu açıp kapatır ve üst araç çubuğundaki Konsol düğmesi vurgu rengini senkronize eder.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

#### Bağımsız Fonksiyonlar

* **`_indent_block(text, indent)`**
  * **İşlevi:** Çok satırlı bir metindeki boş olmayan her satırın başına verilen girintiyi ekler.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `indent`: Biçimlendirme veya blok girintilemede kullanılacak boşluk sayısı/dizgisi.

* **`build_python_snippet_text(snippet_key, base_indent, selected_text)`**
  * **İşlevi:** Verilen şablon anahtarı, temel girinti ve seçili metne göre hazır Python kod bloğunu üretir.
  * **Parametreler:**
    * `snippet_key`: Editöre eklenecek hazır Python kod parçacığının anahtar adı.
    * `base_indent`: Eklenecek kod şablonunun başına uygulanacak temel girinti boşluğu dizgisi.
    * `selected_text`: Kod şablonunun içine sarmalanacak editördeki seçili metin parçası.

---

### [ib_syntax_highlighter.py](ib_syntax_highlighter.py)

**Modül Tanımı:** ib_syntax_highlighter.py modülü işlevsel görevleri yerine getirir.

#### Bağımsız Fonksiyonlar

* **`setup_python_syntax_tags(textbox)`**
  * **İşlevi:** Verilen CTkTextbox veya Text bileşeni için VS Code Dark+ tarzı sözdizimi renk etiketlerini tanımlar.
  * **Parametreler:**
    * `textbox`: Renk etiketlerinin tanımlanacağı `CTkTextbox` veya `tkinter.Text` bileşeni.

* **`_tokenize_python_resilient(code)`**
  * **İşlevi:** Python kodunu tokenize eder; IndentationError veya TokenError oluşursa kalan satırları satır bazlı güvenli çözümleyiciyle sürdürür.
  * **Parametreler:**
    * `code`: Tokenize edilecek Python kaynak kodu metni.

* **`_get_cached_python_tokens(tb, code)`**
  * **İşlevi:** Metin içeriği değişmediği sürece büyük dosya kaydırmalarında token listesini widget önbelleğinden döndürür.
  * **Parametreler:**
    * `tb`: Token önbelleğinin tutulacağı `tkinter.Text` bileşeni.
    * `code`: Tokenize edilecek tam Python kaynak metni.

* **`_apply_python_tokens(tb, code, line_offset, highlight_context_vars, tokens, min_line, max_line)`**
  * **İşlevi:** Verilen Python kod dilimini veya hazır token listesini satır ofseti ve isteğe bağlı görünür satır sınırlarıyla renklendirir.
  * **Parametreler:**
    * `tb`: Etiketlerin uygulanacağı `tkinter.Text` bileşeni.
    * `code`: `tokens` verilmediğinde tokenize edilecek Python kaynak metni.
    * `line_offset`: Token satır numaralarına eklenecek 0 tabanlı satır kaydırması.
    * `highlight_context_vars`: Bağlam değişkenlerinin vurgulanıp vurgulanmayacağı bayrağı.
    * `tokens`: İsteğe bağlı önceden üretilmiş/önbelleklenmiş token listesi.
    * `min_line`: Etiket uygulanacak 1 tabanlı alt satır sınırı (isteğe bağlı).
    * `max_line`: Etiket uygulanacak 1 tabanlı üst satır sınırı (isteğe bağlı).

* **`highlight_python_syntax(textbox, highlight_context_vars)`**
  * **İşlevi:** Metin kutusundaki Python kodunu tokenize ederek yorum, metin, komut, sayı ve değişkenleri renklendirir.
  * **Parametreler:**
    * `textbox`: Sözdizimi renklendirmesi uygulanacak `CTkTextbox` veya `tkinter.Text` bileşeni.
    * `highlight_context_vars`: Kural editörü bağlam değişkenlerinin (`name`, `ext`, `result` vb.) mavi tonla vurgulanıp vurgulanmayacağı bayrağı.

* **`highlight_python_syntax_range(textbox, start_line, end_line, highlight_context_vars, full_document)`**
  * **İşlevi:** Büyük dosyalarda (full_document=True ile önbellekli tam belge tokenize kullanarak) yalnızca belirtilen satır aralığındaki Python kodunu semantik renklerle boyar.
  * **Parametreler:**
    * `textbox`: Sözdizimi renklendirmesi uygulanacak `CTkTextbox` veya `tkinter.Text` bileşeni.
    * `start_line`: Boyanacak aralığın 1 tabanlı başlangıç satır numarası.
    * `end_line`: Boyanacak aralığın 1 tabanlı bitiş satır numarası.
    * `highlight_context_vars`: Bağlam değişkenlerinin ayrıca vurgulanıp vurgulanmayacağı bayrağı.
    * `full_document`: `True` ise tüm belge önbellekli tokenize edilip yalnızca `[start_line, end_line]` aralığına etiket uygulanır.

* **`_get_or_create_swatch(tb, hex_code)`**
  * **İşlevi:** Verilen hex renk kodu için 11x11 px kenarlıklı kare PhotoImage üretir ve widget üzerinde önbellekler.
  * **Parametreler:**
    * `tb`: İçine görsel önbelleği bağlanacak `tk.Text` bileşeni.
    * `hex_code`: `#RGB` veya `#RRGGBB` formatında hex renk kodu metni.

* **`insert_python_color_swatches(textbox, start_index, end_index, max_swatches)`**
  * **İşlevi:** Salt-okunur Python kod kutusunda hex renk kodlarının hemen soluna renk önizleme kutucuğu ekler.
  * **Parametreler:**
    * `textbox`: Renk kutucuklarının ekleneceği `CTkTextbox` veya `tk.Text` bileşeni.
    * `start_index`: Taranacak metin aralığının başlangıç indeksi (`"1.0"`).
    * `end_index`: Taranacak metin aralığının bitiş indeksi (`"end-1c"`).
    * `max_swatches`: Tek seferde eklenecek maksimum renk kutucuğu sayısı sınırı.

* **`clear_python_color_swatches(textbox)`**
  * **İşlevi:** Python kod kutusuna yerleştirilmiş tüm hex renk önizleme kutucuklarını metne dokunmadan temizler.
  * **Parametreler:**
    * `textbox`: Python renk örnekleri (swatch) temizlenecek `tk.Text` / `CTkTextbox` bileşeni.

---

### [ib_py_test_phase3.py](ib_py_test_phase3.py)

**Modül Tanımı:** ib_py_test_phase3.py modülü işlevsel görevleri yerine getirir.

#### `TestPyEditorPhase3` (Sınıf)

Python Editör Faz 3 (Run Config, Temizleme/Biçimlendirme, Intelligent Backup entegrasyonu) regresyon testleri.

  * **`test_py_run_config_venv_args_temp_run_and_f9_selection(self)`**
    * **İşlevi:** FAZ 3.3: .venv algılama, sys.argv ayrıştırma, Temp Run (diski koruma) ve F9 seçili kod çalıştırmayı doğrular.

  * **`test_py_formatter_builtin_clean_and_optional_external_tool(self)`**
    * **İşlevi:** FAZ 3.4: Yerleşik clean_python_code (trailing space, Tab->4 boşluk, tek newline) ve opsiyonel harici aracı doğrular.

  * **`test_py_backup_live_diff_snapshot_and_version_compare(self)`**
    * **İşlevi:** FAZ 3.5: Canlı Disk Farkı (Live Diff), Kayıt Öncesi .bak Snapshot ve geçmiş yedek sürümü karşılaştırmayı doğrular.

  * **`test_py_editor_menubar_f1_help_and_context_menu_open(self)`**
    * **İşlevi:** Üst menü çubuğu, F1 ile ib_edit_yardim.html açma ve sağ tık Göster/Düzenle akışını doğrular.

  * **`test_py_editor_font_sync_smart_esc_and_interactive_syntax(self)`**
    * **İşlevi:** Font boyutu eşitleme, akıllı Esc (pencereyi kapatmama), Ctrl+J/F7 kısayolları ve etkileşimli sözdizimi mesajını doğrular.

  * **`test_py_editor_preview_readonly_ctrl_e_and_selection_zorder(self)`**
    * **İşlevi:** Ön izleme salt-okunur açılışı, salt-okunurda Ctrl+E geçişi ve çoklu satır seçim z-order'ını doğrular.

  * **`test_analysis_updated_diff_entry_and_comparison(self)`**
    * **İşlevi:** Güncellenen Dosyalar listesindeki herhangi bir dosya için sağ tık Değişenler karşılaştırma kaydı üretilir.

  * **`test_line_length_guide_ruler_and_shortcut(self)`**
    * **İşlevi:** Alt+G kısayolu ve satır uzunluğu kılavuzu dikey çizgi ile taşma vurgusunu günceller.

  * **`test_python_line_diff_summary_and_analysis_dialog(self)`**
    * **İşlevi:** Güncellenen Python dosyaları için satır farkı özeti doğru hesaplanır ve tabloda önbelleklenir.

  * **`test_updated_analysis_dialog_defaults_to_rel_path_sort(self)`**
    * **İşlevi:** Güncellenen Dosyalar penceresinin varsayılan olarak Göreli Yol sütununa göre artan sırada açıldığını doğrular.

  * **`test_temp_run_default_preserves_original_file_and_dirty_state(self)`**
    * **İşlevi:** F5 varsayılan olarak Temp Run ile çalışır: orijinal dosyayı değiştirmez ve is_dirty durumunu korur.

---

### [ib_py_test_suite.py](ib_py_test_suite.py)

**Modül Tanımı:** ib_py_test_suite.py modülü işlevsel görevleri yerine getirir.

#### `TestPyEditorFeatures` (Sınıf)

Python Editör (ib_py_*) modülleri için izole regresyon testleri.

  * **`test_py_editor_undo_redo_clipboard_and_context_menu(self)`**
    * **İşlevi:** FAZ 1.3: Undo/Redo yığını, Kes/Kopyala/Yapıştır/Tümünü Seç ve düzenleme bağlam menüsünü doğrular.

  * **`test_py_editor_debounced_viewport_highlight_and_dynamic_gutter(self)`**
    * **İşlevi:** FAZ 1.4: Debounced renklendirme, 1000+ satır viewport optimizasyonu ve dinamik gutter güncellemesini doğrular.

  * **`test_py_runner_execution_stop_and_console_panel(self)`**
    * **İşlevi:** FAZ 1.5: İzole PythonCodeRunner stdout/stderr/exit, sonsuz döngü stop() ve bölünebilir alt konsolu doğrular.

  * **`test_py_editor_find_and_replace_options_and_single_undo(self)`**
    * **İşlevi:** FAZ 2.1: Bul/Değiştir (Ctrl+H), Aa/\b/Regex seçenekleri, hatalı regex koruması ve tek Undo bloğunda Tümünü Değiştir.

  * **`test_py_editor_smart_indentation(self)`**
    * **İşlevi:** FAZ 2.2: Akıllı Enter (+4/-4), Tab/Shift-Tab blok kaydırma ve akıllı Backspace davranışlarını doğrular.

  * **`test_py_editor_auto_pair_wrap_and_bracket_matching(self)`**
    * **İşlevi:** FAZ 2.3: Otomatik parantez/tırnak kapatma, overtype, seçim sarmalama ve eşleşen parantez vurgulamayı doğrular.

  * **`test_py_editor_line_manipulations(self)`**
    * **İşlevi:** FAZ 2.4: Ctrl+/ yorum aç-kapat, Ctrl+D çoğaltma, Alt+Up/Down satır taşıma ve Ctrl+Shift+K satır silmeyi doğrular.

  * **`test_py_runner_clickable_traceback_and_interactive_stdin(self)`**
    * **İşlevi:** FAZ 2.5: Tıklanabilir Traceback ayrıştırma/satıra zıplama ve etkileşimli input() (stdin) desteğini doğrular.

  * **`test_py_diagnostics_syntax_status_bar_and_line_guide(self)`**
    * **İşlevi:** FAZ 2.6: Canlı ast.parse kontrolü, gutter hata işareti, gelişmiş durum çubuğu ve 80/100/120 kılavuzunu doğrular.

  * **`test_py_diagnostics_ast_outline_panel_and_cache(self)`**
    * **İşlevi:** FAZ 3.1: AST Outline çıkarımı, filtreleme, satıra zıplama ve sözdizimi hatasında son önbellek korumasını doğrular.

  * **`test_py_diagnostics_autocomplete_candidates_and_popup(self)`**
    * **İşlevi:** FAZ 3.2: keyword/builtins/import/AST tamamlama adaylarını ve Ctrl+Space öneri penceresini doğrular.

  * **`test_atomic_text_undo_groups_edits_and_restores_on_error(self)`**
    * **İşlevi:** Merkezi atomic_text_undo bağlam yöneticisinin tek Undo bloğu kurduğunu ve hata halinde autoseparators'ı koruduğunu doğrular.

#### Bağımsız Fonksiyonlar

* **`_destroy_py_test_root(root)`**
  * **İşlevi:** Bekleyen tüm Tcl/Tk after zamanlayıcılarını iptal edip test root penceresini hatasız kapatır.
  * **Parametreler:**
    * `root`: Tkinter ana (root) pencere nesnesi referansı.

---

### [ib_restore_diff_test.py](ib_restore_diff_test.py)

**Modül Tanımı:** ib_restore_diff_test.py modülü işlevsel görevleri yerine getirir.

#### `TestRestoreSessionDiff` (Sınıf)

Geri Dön > Oturumda İşlenenler tablosundaki ortak Python satır farkı motorunu doğrulayan izole testler.

  * **`test_restore_session_processed_python_diff_vs_previous_version(self)`**
    * **İşlevi:** Oturumda İşlenenler tablosunda Python satırı bir önceki versiyona göre hesaplanır ve renklendirilir.

  * **`test_session_processed_does_not_preselect_all_rows(self)`**
    * **İşlevi:** Oturumda İşlenenler modunda satır renklerinin görünmesi için tüm satırlar otomatik seçili gelmez.

  * **`test_exact_snapshot_includes_preexisting_skipped_files_and_excludes_future_files(self)`**
    * **İşlevi:** Tam Ayna modu ilk yedekten önce mevcut SKIPPED dosyaları dahil eder, gelecek/hariç dosyaları eler.

  * **`test_restore_preview_root_folder_filter_and_disk_check(self)`**
    * **İşlevi:** Etki Önizleme penceresi kök klasör filtresiyle yalnızca seçili projeyi işaretler ve disk kontrolünü onayda yapar.

  * **`test_exact_snapshot_renders_single_summary_row_and_collects_all_items(self)`**
    * **İşlevi:** Tam Ayna modunda sağ tabloda yalnızca tek özet satır gösterilir ama geri dönüşte tüm dosyalar iletilir.

  * **`test_version_diff_dialog_syncs_position_to_parent(self)`**
    * **İşlevi:** Yan Yana Karşılaştır penceresi rastgele konumda değil, üst pencereye hizalanarak açılır.

  * **`test_python_code_runner_closes_stdin_pipe_without_resource_warning(self)`**
    * **İşlevi:** PythonCodeRunner alt süreç bittiğinde proc.stdin borusunu kapatır ve ResourceWarning üretmez.

  * **`test_editor_window_shortcut_lambdas_accept_optional_event(self)`**
    * **İşlevi:** PyEditorMenuMixin._bind_window_shortcuts içindeki tüm lambda geri çağrıları argümansız da çağrılabilir.

  * **`test_deleted_analysis_badge_visibility_and_checkbox_dialog(self)`**
    * **İşlevi:** Silinen analiz rozeti yalnızca version_protect_deleted açıkken görünür ve tıklanınca onay kutulu açılır.

  * **`test_exact_snapshot_tracked_scope_checkbox_and_case_insensitive_groups(self)`**
    * **İşlevi:** Tam Ayna varsayılan olarak logs ∪ versions projelerini kapsar, onay kutusu görünürlüğü ve harf duyarsız gruplama çalışır.

  * **`test_restore_dialog_destroy_binding_handles_zero_arg_callback(self)`**
    * **İşlevi:** RestoreVersionDialog açılış ve Destroy bağlamasının argümansız callback dahil TypeError üretmediğini doğrular.

#### Bağımsız Fonksiyonlar

* **`_destroy_restore_test_root(root)`**
  * **İşlevi:** Test penceresindeki bekleyen Tcl after görevlerini temizleyip kökü güvenle kapatır.
  * **Parametreler:**
    * `root`: Tkinter ana (root) pencere nesnesi referansı.

---

### [ib_test_arch.py](ib_test_arch.py)

**Modül Tanımı:** Paket 4B: Tema/sürüm, dataclass modelleri, Profil JSON Export/Import, BackupCopyEngine ve CLI testleri.

#### `TestPaket4BArchitectureAndCLI` (Sınıf)

Paket 4B: Tema, dataclass, profil JSON export/import, headless kopyalama motoru ve CLI regresyon testleri.

  * **`test_theme_and_dataclasses_roundtrip(self)`**
    * **İşlevi:** Merkezi tema paletinin, sürüm numarasının ve BackupProfile dataclass dönüşümlerinin çalıştığını doğrular.

  * **`test_database_profile_json_export_and_import(self)`**
    * **İşlevi:** Profillerin JSON olarak dışa aktarılıp başka bir veritabanına eksiksiz içe aktarıldığını doğrular.

  * **`test_headless_copy_engine_and_cli_dry_run(self)`**
    * **İşlevi:** BackupCopyEngine.run ile arayüzsüz yerel kopyalamanın ve CLI --run-profile --dry-run akışının çalıştığını doğrular.

  * **`test_four_themes_live_switch_and_fallback(self)`**
    * **İşlevi:** 4 hazır temanın (dark, light, nord, dracula) tanımlı olduğunu ve canlı tema geçişinin renkleri güncellediğini doğrular.

  * **`test_treeview_heading_style_accepts_theme_colors(self)`**
    * **İşlevi:** apply_treeview_heading_style fonksiyonunun background, foreground, hover_bg ve pressed_bg parametrelerini uyguladığını doğrular.

#### `TestPaket0BComAndMtpService` (Sınıf)

Paket 0B: com_shell, Win32 ctypes tip güvenliği, _find_child_folder ve copy_item_reliable regresyon testleri.

  * **`test_com_shell_lifecycle_and_existing_shell_passthrough(self)`**
    * **İşlevi:** com_shell bağlam yöneticisinin hata durumunda bile CoUninitialize çağırdığını ve mevcut shell'i yeniden başlatmadığını doğrular.

  * **`test_typed_kernel32_and_find_child_folder(self)`**
    * **İşlevi:** _get_typed_kernel32 64-bit HANDLE dönüş tipini ve _find_child_folder büyük/küçük harf duyarsız eşleşmesini doğrular.

  * **`test_copy_item_reliable_verifies_written_file_and_handles_timeout(self)`**
    * **İşlevi:** copy_item_reliable metodunun sessiz bayraklarla kopyalayıp dosya boyutunu doğruladığını ve zaman aşımında False döndürdüğünü doğrular.

#### `TestPaket0CFormatAndWindowUtils` (Sınıf)

Paket 0C: ib_format_utils ve ib_window_utils merkezi yardımcıları için izole regresyon testleri.

  * **`test_format_utils_sizes_numbers_dates_and_extensions(self)`**
    * **İşlevi:** Boyut, Türkçe sayı, tarih ayrıştırma ve tek kaynak dosya türü/ikon haritasını doğrular.

  * **`test_window_utils_debouncer_and_treeview_helpers(self)`**
    * **İşlevi:** Debouncer iptal/çalıştırma, clear_treeview, create_styled_treeview ve bind_treeview_sort işlevlerini doğrular.

#### `TestPaket1ASecurityHardening` (Sınıf)

Paket 1A: Python hedef kuralı AST sandbox, JSON import koruması ve CLI güvenlik sertleştirmesi testleri.

  * **`test_template_engine_ast_sandbox_blocks_rce_and_allows_safe_rules(self)`**
    * **İşlevi:** TemplateEngine AST sandbox'ının import/os/dunder/eval saldırılarını engelleyip güvenli kurallara izin verdiğini doğrular.

  * **`test_json_profile_import_disables_python_rules_when_not_allowed(self)`**
    * **İşlevi:** inspect_profiles_json_python_rules ve allow_python_rules=False ile içe aktarılan Python kurallarının devre dışı bırakıldığını doğrular.

  * **`test_cli_circular_backup_with_volume_label_and_single_instance_lock(self)`**
    * **İşlevi:** CLI modunun 'Local Disk (C:)\...' biçimli kaynaklarda döngüsel yedeklemeyi ve çift örnek çakışmasını engellediğini doğrular.

#### `TestPaket1BDataSafetyAndBounds` (Sınıf)

Paket 1B: Boş target_dir, kota silme sırası, version_file_path sınırı, realpath ve dosya symlink testleri.

  * **`test_empty_target_dir_does_not_scan_cwd_for_deleted_files(self)`**
    * **İşlevi:** Boş target_dir değerinin '.' olarak çözümlenip çalışma dizinini taramadığını doğrular.

  * **`test_enforce_max_quota_deletes_oldest_versions_first(self)`**
    * **İşlevi:** _enforce_max_quota_bytes metodunun yeni büyük dosyayı değil en eski sürümleri sildiğini doğrular.

  * **`test_delete_version_records_blocks_outside_versions_and_sanitize_reserved_name(self)`**
    * **İşlevi:** _ib_versions dışındaki dosyaların silinmediğini, CON adının sterilize edildiğini ve boş rule_target_dir geri yüklemesinin reddedildiğini doğrular.

  * **`test_scan_local_folder_fast_skips_file_symlinks(self)`**
    * **İşlevi:** scan_local_folder_fast metodunun dosya symlink/reparse öğelerini kuyruğa almadan atladığını doğrular.

#### `TestPaket1CGuardsAndIntegrity` (Sınıf)

Paket 1C: COM dosya adı koruması, Markdown UNC engeli, CSV formül sertleştirmesi, atomik geri yükleme ve editör kodlama testleri.

  * **`test_sanitize_single_filename_and_csv_formula_hardening(self)`**
    * **İşlevi:** sanitize_single_filename yol geçişlerini ve _sanitize_csv_cell boşluk/satır başı formüllerini engeller.

  * **`test_markdown_photo_blocks_unc_and_traversal(self)`**
    * **İşlevi:** _load_md_photo fonksiyonunun UNC yolları, mutlak yolları ve '..' geçişlerini reddettiğini doğrular.

  * **`test_py_file_mixin_forces_readonly_on_oserror_and_handles_utf8_bom(self)`**
    * **İşlevi:** PyEditorFileMixin._load_file_content okuma hatasında read_only=True zorlar ve UTF-8 BOM'u temizler.

#### `TestPaket2AValidationLocksAndCLI` (Sınıf)

Paket 2A: Profil doğrulama, kirli durum, kopyalama izolasyonu, bozuk DB kurtarma ve CLI testleri.

  * **`test_profile_validation_and_dirty_tracking(self)`**
    * **İşlevi:** validate_profile_before_save geçersiz sayı/tarih/aralık/şablonları yakalar; _has_unsaved_changes cihaz/form değişimini algılar.

  * **`test_copy_engine_retention_isolation_and_drive_disconnect(self)`**
    * **İşlevi:** Retention hatası COMPLETED oturumunu FAILED yapmaz; hedef sürücü kopunca yeniden deneme durur.

  * **`test_corrupted_db_recovery_and_zero_schema_backup(self)`**
    * **İşlevi:** user_version==0 eski DB migrasyonda yedeklenir ve bozuk DB .bak yedeğinden kurtarılır.

  * **`test_cli_retry_zero_device_resolve_and_unresolved_exit_code(self)`**
    * **İşlevi:** CLI retry_count=0 değerini korur, cihaz yolunu çözümler ve bulunamayan kaynakta çıkış kodu 1 döner.

  * **`test_copy_dialog_force_close_on_second_cancel(self)`**
    * **İşlevi:** CopyProgressDialog.on_window_close ikinci kapatmada messagebox.askyesno ile zorla kapatmayı destekler.

---

### [ib_test_batch_backup.py](ib_test_batch_backup.py)

**Modül Tanımı:** Toplu Analiz ve Toplu Yedekleme (Batch Backup) izole regresyon test paketi.

#### `TestBatchBackupPhase1Engine` (Sınıf)

Faz 1: Kalıcı tercihler, profil ön doğrulama, sıralı toplu analiz ve 0-dosyalı kuyruk ayrıştırma testleri.

---

  * **`test_load_and_save_batch_preferences_cleans_deleted_and_keeps_order(self)`**
    * **İşlevi:** app_settings üzerinden profil sırası, seçimler ve bekleme bayrağının kaydedilip silinenlerin temizlendiğini doğrular.

  * **`test_evaluate_profile_readiness_checks_rules_device_drive_and_circular(self)`**
    * **İşlevi:** evaluate_profile_readiness kural, cihaz, çevrimdışı disk, döngüsel yol ve hazır durumlarını doğru tespit eder.

  * **`test_run_batch_analysis_and_prepare_copy_queue_with_uncheck_and_fault_isolation(self)`**
    * **İşlevi:** Toplu analizde birleşik toplamlar, profile_name damgası, hata izolasyonu, dosya çıkarma ve 0-dosyalı atlamayı doğrular.

  * **`test_run_batch_analysis_respects_cancel_check(self)`**
    * **İşlevi:** Toplu analiz sırasında cancel_check True olduğunda kalan profiller işlenmeden durdurulur.

#### `TestBatchBackupPhase2UI` (Sınıf)

Faz 2: BatchBackupDialog (parlak turuncu kilitli satırlar, sıralama, kalıcılık), BatchAnalysisSummaryDialog, [Profil Adı] ve Toplu Yedek başlığı testleri.

  * **`test_batch_dialog_locks_not_ready_orange_and_persists_selection_and_order(self)`**
    * **İşlevi:** HAZIR olmayan profillerin parlak turuncu fontla gösterilip işaretlenemediğini, hazırların seçilip sıralanıp DB'ye kaydedildiğini doğrular.

  * **`test_batch_summary_dialog_profile_prefix_in_category_list_and_copy_btn_title(self)`**
    * **İşlevi:** Toplu analiz özet penceresi satırlarını, kategori listesinde [Profil Adı] gösterimini ve '🚀 Toplu Yedek' başlığını doğrular.

  * **`test_analysis_category_dialog_matches_parent_width_and_expands_name_column(self)`**
    * **İşlevi:** AnalysisCategoryDialog penceresinin ana pencere genişliğine eşitlendiğini ve dosya sütununun aynı artış kadar genişlediğini doğrular.

#### `TestBatchBackupPhase3CopyFlow` (Sınıf)

Faz 3: CopyProgressDialog toplu modu, Batch Banner, beklemeli (Sonraki turuncu / açıklama / Bitti), otomatik (Kapat) ve 0-dosyalı atlama testleri.

  * **`_make_batch_summary_for_copy(tmp_dir, wait_after_each)`**
    * **İşlevi:** İki kopyalanacak profil (P1, P3) ve bir güncel 0-dosyalı profil (P2) içeren toplu analiz özeti üretir.
    * **Parametreler:**
      * `tmp_dir`: Test senaryosunda geçici kaynak ve hedef klasörlerin oluşturulacağı kök dizin.
      * `wait_after_each`: Toplu kopyalamada her profil bittiğinde kullanıcı onayı beklenip beklenmeyeceğini belirler (`bool`).

  * **`test_batch_copy_wait_mode_orange_next_notes_isolation_and_done_button(self)`**
    * **İşlevi:** Beklemeli modda 0-dosyalı profilin atlandığını, ara profilde turuncu '⏭️ Sonraki' çıkıp açıklama yazılabildiğini, son profilde '✅ Bitti' olduğunu doğrular.

  * **`test_batch_copy_auto_mode_advances_automatically_and_ends_with_kapat(self)`**
    * **İşlevi:** Otomatik modda (wait_after_each=False) profillerin beklemeden sırayla tamamlanıp sonunda 'Kapat' tuşunda beklediğini doğrular.

  * **`test_batch_fault_isolation_abort_all_bg_op_guard_and_summary_dialog(self)`**
    * **İşlevi:** Faz 4: İlk profil hata verince kuyruğun sürdüğünü, _active_bg_ops korumasını, tümünü iptali ve Toplu Özet tablosunu doğrular.

---

### [ib_test_func_fixes.py](ib_test_func_fixes.py)

**Modül Tanımı:** Paket 2B (Faz 2.4): 10 somut fonksiyonel hata düzeltmesi için izole regresyon testleri.

#### `TestPaket2BFunctionalFixes` (Sınıf)

Faz 2.4 kapsamında düzeltilen 10 fonksiyonel hatayı izole ortamda doğrulayan test paketi.

  * **`test_1_mtp_open_python_editor_uses_correct_fetch_signature(self)`**
    * **İşlevi:** open_python_item_in_editor MTP yolunda MTPService.fetch_item_to_temp(device, parts, name, dir) çağırır.

  * **`test_2_sha256_badge_allows_digest_starting_with_50_and_handles_oversize(self)`**
    * **İşlevi:** SHA-256 özeti '50...' ile başladığında atlanmaz; OVERSIZE sentinel ayrı işlenir.

  * **`test_3_catalog_sort_puts_versioned_files_first(self)`**
    * **İşlevi:** get_catalog_files_for_profile versiyonu olan dosyaları 0 versiyonlu dosyalardan önce sıralar.

  * **`test_4_reports_exclude_deleted_from_new_and_growth(self)`**
    * **İşlevi:** Rapor sorguları DELETED kayıtlarını NEW veya pozitif disk büyümesine eklemez.

  * **`test_5_treeview_open_prefers_focus_over_selection(self)`**
    * **İşlevi:** on_folder_expanded ve on_node_expand odaklanan (focus) düğümü seçili düğüme tercih eder.

  * **`test_6_markdown_toc_packs_before_doc_wrap(self)`**
    * **İşlevi:** MarkdownViewerDialog.toggle_toc paneli doc_wrap öncesine pack eder.

  * **`test_7_csv_duplicate_columns_aligned(self)`**
    * **İşlevi:** export_csv çift dosya başlık ve satır sütunlarını birebir hizalar.

  * **`test_8_altgr_and_triple_quote_auto_pair(self)`**
    * **İşlevi:** _on_auto_pair_key Türkçe Q AltGr (Ctrl+Alt) '[' karakterini ve üçlü tırnak '"""' çiftini doğru işler.

  * **`test_9_zero_byte_truncated_file_is_updated_not_skipped(self)`**
    * **İşlevi:** 0 bayta kesilen yerel dosya classify_target_status tarafından UPDATED olarak işaretlenir.

  * **`test_10_corrupt_timestamp_does_not_crash(self)`**
    * **İşlevi:** _safe_fromtimestamp bozuk/taşmış zaman damgalarında çökmeden fallback döndürür.

#### `TestPaket3APerformanceOptimizations` (Sınıf)

Paket 3A (Faz 3.1): IOCTL önbelleği, tek-geçiş meta veri, şablon önbelleği ve toplu sürüm yazımı testleri.

  * **`test_is_usb_drive_caches_per_letter(self)`**
    * **İşlevi:** MTPService.is_usb_drive aynı sürücü harfi için Win32 çağrısını önbellekler.

  * **`test_local_proxy_fast_metadata_avoids_disk_syscalls(self)`**
    * **İşlevi:** Yerel proxy öğesi için extract_item_size_bytes, extract_item_mtime ve _file_attrs ekstra I/O yapmaz.

  * **`test_template_engine_caches_user_and_hostname(self)`**
    * **İşlevi:** TemplateEngine.build_context getpass.getuser() ve socket.gethostname() değerlerini önbellekler.

  * **`test_log_file_versions_batch_inserts_multiple_records(self)`**
    * **İşlevi:** BackupDatabase.log_file_versions_batch birden fazla sürüm kaydını tek işlemde yazar.

#### `TestFaz32DatabaseAndQueryOptimizations` (Sınıf)

Faz 3.2: PRAGMA synchronous=NORMAL, yeni indeksler, tek-seferlik migrasyon, save_profile ID koruma, LEFT JOIN, GROUP BY ve dirty-check testleri.

  * **`test_db_synchronous_normal_indexes_and_skip_migration_when_current(self)`**
    * **İşlevi:** get_connection synchronous=NORMAL uygular, yeni indeksler oluşur ve güncel şemada migrasyon atlanır.

  * **`test_save_profile_preserves_rule_ids_and_handles_duplicate_name(self)`**
    * **İşlevi:** save_profile mevcut kural kimliklerini (id) korur ve isim çakışmasında açıklayıcı ValueError verir.

  * **`test_left_join_sessions_and_sql_group_by_reports(self)`**
    * **İşlevi:** get_profile_backup_sessions (LEFT JOIN) ve SQL GROUP BY rapor sorguları doğru toplamları döndürür.

  * **`test_treeview_column_widths_dirty_check_skips_unchanged_writes(self)`**
    * **İşlevi:** bind_treeview_column_widths genişlik değişmediyse db.set_setting çağırmaz.

#### `TestPaket3BUIAndViewerOptimizations` (Sınıf)

Paket 3B (Faz 3.3): Markdown doğrudan renklendirme/tag temizliği, sınırlı runner kuyruğu, timeout wait, O(1) arama ve diff paylaşımı.

  * **`test_markdown_renderer_cleans_dynamic_tags_and_highlights_without_temp_text(self)`**
    * **İşlevi:** render_markdown_into_text geçici tk.Text oluşturmadan Python bloğunu boyar ve eski md_dyn/md_box tag'larını temizler.

  * **`test_runner_queue_has_maxsize_and_clear_output_deletes_tb_link_tags(self)`**
    * **İşlevi:** PythonCodeRunner kuyruğu üst sınırlıdır ve clear_output dinamik tb_link_* tag'larını temizler.

  * **`test_formatter_timeout_calls_proc_wait(self)`**
    * **İşlevi:** run_external_formatter zaman aşımında proc.kill() sonrası proc.wait() çağırır.

  * **`test_reverse_id_lookup_o1_in_restore_tabs_and_analysis_dialog(self)`**
    * **İşlevi:** _find_session_row_id_for_item ve _find_row_id_for_item ters sözlükten O(1) satır kimliği döndürür.

#### `TestPaket4ADeduplicationAndCleanup` (Sınıf)

Paket 4A (Faz 4.1 + 4.2): Ortak yardımcılar, JSON ayarları, viewer arama ve ölü kod temizliği testleri.

  * **`test_resolve_app_local_file_path_and_json_settings(self)`**
    * **İşlevi:** resolve_app_local_file_path yerel/USB yolunu çözümler; get/set_json_setting tip güvenli çalışır.

  * **`test_viewer_common_search_and_dead_parse_mask_removed(self)`**
    * **İşlevi:** ib_viewer_common arama eşleşmesi/adım hesaplar ve ölü parse_mask_list kaldırılmıştır.

#### `TestPaket4BAuditThreadAndTheme` (Sınıf)

TestPaket4BAuditThreadAndTheme sınıfı.

  * **`test_copy_dialog_cancel_requested_uses_threading_event(self)`**
    * **İşlevi:** CopyProgressDialog.cancel_requested özelliği threading.Event üzerinde çalışır.

  * **`test_apply_theme_updates_bookmarks_tabs_preview_and_status(self)`**
    * **İşlevi:** apply_theme_to_app bookmarks_bar, tabs_bar, preview_pane ve status_label bileşenlerini günceller.

  * **`test_copy_engine_resolve_task_source_local(self)`**
    * **İşlevi:** BackupCopyEngine._resolve_task_source yerel dosyayı çözümler ve eksik dosyada FileNotFoundError fırlatır.

  * **`test_refresh_drives_preserves_open_folder_when_device_still_available(self)`**
    * **İşlevi:** Yenile sonrası aktif cihaz hâlâ bağlıysa yalnızca cihaz listesi güncellenir; sol/sağ tablo resetlenmez.

  * **`test_python_rule_friendly_error_formatting(self)`**
    * **İşlevi:** Python kural editöründe import, yazım hatası, sözdizimi, eksik result ve sıfıra bölme hatalarının traceback olmadan sade Türkçe formatlandığını doğrular.

  * **`test_sort_file_list_by_type_groups_by_extension_within_category(self)`**
    * **İşlevi:** Tür sütunu sıralamasının aynı kategori içinde önce uzantıya, sonra A→Z dosya adına göre grupladığını ve noktalı klasör adlarını bölmediğini doğrular.

---

### [ib_test_helpers.py](ib_test_helpers.py)

**Modül Tanımı:** Tüm test paketleri için ortak Tkinter temizleme ve olay/koşul tabanlı bekleme yardımcıları.

#### Bağımsız Fonksiyonlar

* **`destroy_tk_root(root)`**
  * **İşlevi:** Test sonunda Tkinter kök penceresindeki bekleyen zamanlayıcıları iptal edip pencereyi güvenle yok eder.
  * **Parametreler:**
    * `root`: Tkinter ana (root) pencere nesnesi referansı.

* **`wait_until(predicate, timeout_sec, interval_sec, on_tick)`**
  * **İşlevi:** Verilen koşul True dönene kadar (isteğe bağlı UI tick ile) güvenli üst sınırla bekler.
  * **Parametreler:**
    * `predicate`: Doğru (`True`) dönene kadar periyodik olarak sınanacak koşul fonksiyonu.
    * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).
    * `interval_sec`: Test koşulunun yeniden yoklanacağı saniye cinsinden bekleme aralığı (`float`).
    * `on_tick`: Bekleme döngüsünün her adımında olay işlemek için çağrılan opsiyonel fonksiyon (örn. `root.update`).

* **`is_benign_ctk_after_error(msg)`**
  * **İşlevi:** Mesajın kapatılmış CustomTkinter penceresine ait zararsız arka plan zamanlayıcı hatası olup olmadığını döndürür.
  * **Parametreler:**
    * `msg`: Tcl/Tk `bgerror` mekanizmasına ulaşan hata mesajı metni.

* **`cancel_tk_after_jobs(root)`**
  * **İşlevi:** Tkinter kök penceresinde bekleyen tüm zamanlayıcı (after) görevlerini iptal eder.
  * **Parametreler:**
    * `root`: Bekleyen zamanlayıcıları temizlenecek Tkinter/CustomTkinter kök penceresi.

* **`install_tk_bgerror_filter(root)`**
  * **İşlevi:** Yalnızca kapatılmış CustomTkinter pencere zamanlayıcılarını bastırıp gerçek bgerror hatalarını koruyan Tcl filtresi kurar.
  * **Parametreler:**
    * `root`: Seçici `bgerror` filtresi kurulacak Tkinter/CustomTkinter kök penceresi.

* **`create_test_ctk_root(withdraw)`**
  * **İşlevi:** Testler için seçici bgerror filtresi kurulmuş izole bir CustomTkinter kök penceresi oluşturur.
  * **Parametreler:**
    * `withdraw`: Oluşturulan test penceresinin başlangıçta gizlenip gizlenmeyeceği (`bool`).

---

### [ib_test_json_editor.py](ib_test_json_editor.py)

**Modül Tanımı:** JSON Görüntüleyici & Editör (Faz 1) saf motor, sözdizimi renklendirme, canlı doğrulama, kayıt ve koruma testleri.

#### `TestJsonEditorPhase1` (Sınıf)

JSON Editör Faz 1 motor, renklendirme, canlı hata/mükerrer anahtar denetimi ve atomik kayıt testleri.

  * **`test_json_engine_validation_duplicates_stats_and_line_map(self)`**
    * **İşlevi:** Motorun istatistik, mükerrer anahtar, satır haritası, pretty/minify/sort ve Türkçe hata çevirisini doğrular.

  * **`test_json_dialog_syntax_highlight_validation_invalid_save_guard_and_atomic_save(self)`**
    * **İşlevi:** Renklendirme, canlı hata/atlama, hatalı JSON kayıt koruması ve CRLF koruyan atomik kaydı doğrular.

  * **`test_json_dialog_protected_context_minified_banner_and_large_viewport(self)`**
    * **İşlevi:** Korumalı MTP bağlamını, uzun tek satır (minified) öneri bandını ve büyük dosya viewport renklendirmesini doğrular.

  * **`test_json_scoped_search_keys_values_and_all(self)`**
    * **İşlevi:** JSON kapsam filtresinin Tümü, yalnızca Anahtarlar ve yalnızca Değerler eşleşmelerini doğru ayırdığını doğrular.

  * **`test_json_phase2_split_view_lazy_tree_breadcrumb_toolbars_and_find_bar(self)`**
    * **İşlevi:** Bölünmüş Mod, Lazy Ağaç, Breadcrumb/JSONPath, 6 gruplu araç çubuğu, salt-okunur filtreleme ve birleşik Bul/Değiştir akışını doğrular.

  * **`test_json_phase3_repair_mutate_query_table_and_csv_export(self)`**
    * **İşlevi:** Faz 3: Hızlı JSON onarım (string içi koruyarak), düğüm ekle/düzenle/sil, JSONPath filtresi, Tablo Görünümü ve CSV/dict dışa aktarmayı doğrular.

  * **`test_json_phase4_backup_diff_bak_version_compare_jsonl_and_help(self)`**
    * **İşlevi:** Faz 4: Canlı Disk Farkı, .bak kaydı, Yedek Sürüm Karşılaştırma, .jsonl satır-bazlı doğrulama/tablo ve F1 yardımını doğrular.

  * **`test_explorer_json_row_color_themes_icon_and_sort_preservation(self)`**
    * **İşlevi:** Ana ekran sağ tablosunda JSON/JSONL/NDJSON satırlarının tüm temalarda ayrı renk, özel ikon ve sıralama sonrası etiket korumasını doğrular.

  * **`test_explorer_double_click_opens_py_md_json_in_viewer_mode(self)`**
    * **İşlevi:** Sağ tabloda Python, Markdown ve JSON dosyalarına çift tıklanınca yerleşik editörlerin salt-okunur (viewer) modda açıldığını doğrular.

  * **`test_close_cancels_tree_goto_flash_timer(self)`**
    * **İşlevi:** JsonViewerDialog kapanırken aktif _goto_flash_after_id zamanlayıcısının iptal edildiğini doğrular.

---

### [ib_test_markdown_editor.py](ib_test_markdown_editor.py)

**Modül Tanımı:** ib_test_markdown_editor.py modülü işlevsel görevleri yerine getirir.

#### `TestMarkdownEditorDialog` (Sınıf)

`MarkdownViewerDialog` düzenleme modu, dosya kaydı, veritabanı içeriği/geri-çağırımı ve korumalı bağlam için izole regresyon testlerini içerir.

  * **`test_file_mode_edit_preview_save_and_line_endings(self)`**
    * **İşlevi:** Yerel `.md` dosyasında düzenleme, MD biçimlendirme, önizlemede kirli durum koruma, CRLF ile kayıt ve dış değişiklik algılamayı doğrular.

  * **`test_database_mode_load_edit_callback_and_export_to_file(self)`**
    * **İşlevi:** Veritabanı içeriğiyle açılan pencerenin düzenleme, dosyaya aktarım ve DB geri-çağırım kaydını doğru yürüttüğünü doğrular.

  * **`test_protected_context_and_dirty_close_prompt(self)`**
    * **İşlevi:** `_ib_versions` ve MTP geçici yollarında korumalı salt-okunur modu, farklı kaydet-düzenle ve kirli kapatma onayını doğrular.

  * **`test_table_with_inline_code_image_syntax_renders_as_grid_table(self)`**
    * **İşlevi:** Tablo hücresinde backtick içi görsel sözdizimi geçse bile normal grid tablonun çizildiğini, saf görsel tablosunun galeri modunu koruduğunu ve ham vurguda backtick içi bağın etkilenmediğini doğrular.

  * **`test_md_toolbar_rich_tooltips_and_group_separators(self)`**
    * **İşlevi:** MD Editör biçimlendirme çubuğundaki 24 düğmenin zengin ipuçlarına ve 5 dikey grup ayırıcısına sahip olduğunu, tooltip açma/kapamanın hatasız çalıştığını doğrular.

---

### [ib_test_md_phase1.py](ib_test_md_phase1.py)

**Modül Tanımı:** ib_test_md_phase1.py modülü işlevsel görevleri yerine getirir.

#### `TestMarkdownEditorPhase1` (Sınıf)

MD Editör Faz 1 kapsamındaki üst menü, yeni belge/dosya açma, Bul/Değiştir, satır işlemleri, akıllı Enter/Tab, biçim toggle ve görünüm testlerini içerir.

  * **`test_menubar_new_document_and_open_markdown_file(self)`**
    * **İşlevi:** Üst menü çubuğunun moda göre güncellendiğini, `Ctrl+N` yeni belge ve `Ctrl+O` dosya açma akışlarını doğrular.

  * **`test_find_replace_options_regex_and_single_undo(self)`**
    * **İşlevi:** Bul/Değiştir çubuğu (`Aa`, `\b`, Regex), hatalı regex koruması, tek Undo bloğunda Tümünü Değiştir ve `Esc` davranışını doğrular.

  * **`test_line_navigation_and_manipulation_ops(self)`**
    * **İşlevi:** Satıra Git (`Ctrl+G`), satır çoğaltma (`Ctrl+D`), yukarı/aşağı taşıma (`Alt+Up`/`Alt+Down`) ve satır silmeyi (`Ctrl+Shift+K`) doğrular.

  * **`test_smart_enter_and_tab_dedent(self)`**
    * **İşlevi:** Akıllı `Enter` (madde/görev/numaralı/alıntı devamı ve sonlandırma) ile `Tab`/`Shift+Tab` girintilemesini doğrular.

  * **`test_smart_wrap_toggle_headings_clear_format_and_view_ops(self)`**
    * **İşlevi:** Akıllı biçim aç/kapat (toggle), `H1`–`H6`/başlık kaldırma, biçim temizleme, Word Wrap ve yazı tipi sıfırlamayı doğrular.

  * **`test_f3_navigation_in_search_entry_does_not_reset_match_index(self)`**
    * **İşlevi:** Arama kutusu odaktayken F3/Shift+F3/Enter bırakıldığında perform_search() ile 1/N konumuna sıfırlanmadığını doğrular.

  * **`test_header_info_label_width_is_capped_and_tooltip_keeps_full_text(self)`**
    * **İşlevi:** header_info_lbl genişliğinin sabit üst sınırda kaldığını, uzun metnin '...' ile kısaltıldığını ve tooltip'te tam bilginin korunduğunu doğrular.

---

### [ib_test_md_phase2.py](ib_test_md_phase2.py)

**Modül Tanımı:** ib_test_md_phase2.py modülü işlevsel görevleri yerine getirir.

#### `TestMarkdownEditorPhase2` (Sınıf)

MD Editör Faz 2 kapsamındaki ham MD sözdizimi vurgulama, satır numaraları (`Gutter`) ve Canlı Bölünmüş Önizleme (`Split View`) regresyon testlerini içerir.

  * **`test_raw_markdown_syntax_highlighting_tags(self)`**
    * **İşlevi:** Düzenleme modunda başlık, kalın, italik, üstü çizili, kod, kod bloğu, alıntı, uyarı, bağlantı ve görev listesi renklerini doğrular.

  * **`test_gutter_line_numbers_visibility_sync_and_toggle(self)`**
    * **İşlevi:** Satır numaralarının salt-okunurda gizli, düzenleme modunda dinamik güncel ve toggle ile açılıp kapanabilir olduğunu doğrular.

  * **`test_split_preview_live_render_and_protected_guard(self)`**
    * **İşlevi:** Bölünmüş Canlı Önizleme (`Split View`) açma/güncelleme/kapatma davranışını ve korumalı bağlam engelini doğrular.

---

### [ib_test_md_phase3.py](ib_test_md_phase3.py)

**Modül Tanımı:** ib_test_md_phase3.py modülü işlevsel görevleri yerine getirir.

#### `TestMarkdownEditorPhase3` (Sınıf)

MD Editör Faz 3 kapsamındaki uyarı kutuları, görev listesi, ek metin biçimleri, renkli metin, dil seçimli kod bloğu, tablo/görsel güvenliği, dipnot, emoji/rozet ve tarih damgası testlerini içerir.

  * **`test_callouts_checklist_and_extended_text_styles(self)`**
    * **İşlevi:** Uyarı kutuları, görev listesi geçişi, üstü/altı çizili, alt/üst simge ve renkli metin işlevlerini doğrular.

  * **`test_code_lang_table_builder_and_image_boundary_security(self)`**
    * **İşlevi:** Dil seçimli kod bloğu, hizalamalı tablo üretici ve `base_dir` görsel yolu güvenliğini doğrular.

  * **`test_footnotes_emoji_badge_and_timestamp(self)`**
    * **İşlevi:** Otomatik artan dipnot, emoji kısayolu, `shields.io` rozet üretimi ve `F5` tarih-saat damgasını doğrular.

  * **`test_smart_hex_color_in_place_update_and_editor_highlighting(self)`**
    * **İşlevi:** Mevcut #hex kodunda imleç/kısmi seçim/tam seçimle renk güncellemeyi ve editörde kendi font rengiyle vurgulamayı doğrular.

  * **`test_wildcard_stars_do_not_break_colored_spans_or_inline_italics(self)`**
    * **İşlevi:** Dosya maskelerindeki yıldızların renkli <span> etiketlerini bölmediğini ve normal italik/kalını koruduğunu doğrular.

---

### [ib_test_md_phase4.py](ib_test_md_phase4.py)

**Modül Tanımı:** ib_test_md_phase4.py modülü işlevsel görevleri yerine getirir.

#### `TestMarkdownEditorPhase4` (Sınıf)

MD Editör Faz 4 kapsamındaki tablo hizalama, numaralı liste sıralama, otomatik TOC, hazır şablonlar, belge istatistikleri, HTML dışa aktarım ve `F1` yardım penceresi regresyon testlerini içerir.

  * **`test_table_alignment_list_renumber_and_auto_toc(self)`**
    * **İşlevi:** Tablo hizalama, iç içe numaralı liste sıralama ve otomatik TOC üretimini hem yardımcı fonksiyonlarda hem editörde doğrular.

  * **`test_templates_document_stats_and_help_dialogs(self)`**
    * **İşlevi:** 4 hazır şablonun eklendiğini, belge istatistiklerinin doğru hesaplandığını ve istatistik/F1 pencerelerinin hatasız açıldığını doğrular.

  * **`test_html_export_self_contained_and_safe(self)`**
    * **İşlevi:** HTML dışa aktarımının başlık, uyarı kutusu, tablo, görev listesi, dipnot ve XSS kaçışını doğru ürettiğini doğrular.

  * **`test_backup_session_notes_db_copy_dialog_and_restore_context_menu(self)`**
    * **İşlevi:** Yedek oturumu MD açıklamasının DB kaydını, kopyalama penceresi düğmesini ve Geri Dön tarih tablosu sağ tık menüsünü doğrular.

  * **`test_main_context_menu_md_show_edit_opens_preview_mode(self)`**
    * **İşlevi:** Ana ekranda `.md` dosyasına sağ tıklanınca 'Göster/Düzenle' menüsünün geldiğini ve MD editörü önizleme modunda açtığını doğrular.

  * **`test_v3_database_migrates_notes_md_column_on_init(self)`**
    * **İşlevi:** `user_version=3` ve `notes_md` sütunu olmayan eski bir SQLite veritabanının açılışta `v4`'e yükselip `get_profile_backup_sessions` sorgusunu hatasız çalıştırdığını doğrular.

  * **`test_restore_session_note_green_banner_and_double_click_preview(self)`**
    * **İşlevi:** Geri Dön tarih tablosunda açıklamalı oturum seçilince parlak yeşil ilk satır şeridini ve çift tıklamayla MD önizleme açılışını doğrular.

  * **`test_renderer_html_blocks_badges_links_alignment_and_nested_code(self)`**
    * **İşlevi:** Gömülü HTML bloklarının (`<div align="center">`, `<p>`, çok satırlı `<img>`, `shields.io` rozetleri, `<a>` bağlantıları) ve kalın metin içi satır içi kodun ham HTML sızdırmadan çizildiğini doğrular.

  * **`test_html_export_embedded_html_sanitization_and_browser_preview(self)`**
    * **İşlevi:** `convert_markdown_to_html` gömülü HTML/görsel çözümlemesini, zararlı öznitelik/betik XSS temizliğini ve `preview_in_browser()` tarayıcı önizleme akışını doğrular.

  * **`test_color_emoji_rendering_in_headings_tables_and_clipboard(self)`**
    * **İşlevi:** Renkli emojilerin başlık, uyarı kutusu ve tablo hücrelerinde görsel olarak çizildiğini, kopyalama ve HTML/Word aktarımında Unicode karakter olarak korunduğunu doğrular.

---

### [ib_test_profile_rename.py](ib_test_profile_rename.py)

**Modül Tanımı:** ib_test_profile_rename.py modülü işlevsel görevleri yerine getirir.

#### `_DummyValidatorHost` (Sınıf)

ProfileValidationMixin onay ve şablon tespit metotlarını GUI açmadan test etmek için hafif taşıyıcı.

  * **`__init__(self, original_name)`**
    * **İşlevi:** Test taşıyıcısını başlangıç profil adıyla oluşturur.
    * **Parametreler:**
      * `original_name`: Düzenleme açılışındaki özgün profil adı (yeniden adlandırma tespiti için).

#### `_DummyStorageHost` (Sınıf)

VersionStorageTabMixin sürüm klasörü tespit metodunu GUI açmadan test etmek için hafif taşıyıcı.

  * **`__init__(self, db)`**
    * **İşlevi:** Test taşıyıcısını izole veritabanı bağlantısıyla oluşturur.
    * **Parametreler:**
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.

#### `TestProfileRenameIntegrity` (Sınıf)

Profil yeniden adlandırma sırasında veritabanı, ayarlar, sürüm yönetimi ve UI uyarı bütünlüğü testleri.

  * **`test_rename_profile_propagates_across_db_tables_and_settings(self)`**
    * **İşlevi:** Profil adı değiştiğinde oturum, sürüm, rapor, ayar ve toplu yedekleme tercihlerinin atomik güncellendiğini doğrular.

  * **`test_rename_profile_case_only_change_syncs_references(self)`**
    * **İşlevi:** Yalnızca büyük/küçük harf değiştiğinde ilişkili tablo ve ayarların yeni yazımla senkronlandığını doğrular.

  * **`test_rename_profile_case_insensitive_collision_raises_and_rolls_back(self)`**
    * **İşlevi:** Başka bir profille yalnızca harf büyüklüğü farklı olan ada yeniden adlandırmanın engellendiğini doğrular.

  * **`test_version_storage_fallback_finds_old_folder_after_rename(self)`**
    * **İşlevi:** Yeniden adlandırma sonrası _ib_versions altındaki eski profil klasörünün fallback ile bulunduğunu doğrular.

  * **`test_template_profile_variable_detection_and_confirm_dialog(self)`**
    * **İşlevi:** Şablonda {PROFILE} / Python profile tespitini ve yeniden adlandırma onay mesajını doğrular.

---

### [ib_test_py_highlighter.py](ib_test_py_highlighter.py)

**Modül Tanımı:** Büyük Python dosyalarında viewport renklendirme, token önbelleği ve hata sonrası toparlanma regresyon testleri.

#### `TestPythonSyntaxHighlighter` (Sınıf)

TestPythonSyntaxHighlighter sınıfı.

  * **`test_large_file_viewport_highlighting_across_dedent_and_multiline_docstring(self)`**
    * **İşlevi:** 1000+ satırlı dosyada metot içi başlangıçtan def satırına geçişte ve çok satırlı docstring içinde renklendirmenin bozulmadığını doğrular.

  * **`test_resilient_highlighting_recovers_after_indentation_or_token_error(self)`**
    * **İşlevi:** Girinti hatası veya kapatılmamış dize sonrası kalan satırların renklendirilmeye devam ettiğini doğrular.

---

### [ib_test_py_run_mode.py](ib_test_py_run_mode.py)

**Modül Tanımı:** Python Editör 'Temp Run (Klasöründe)' çalıştırma modu için izole regresyon testleri.

#### `TestPythonEditorInPlaceTempRun` (Sınıf)

TestPythonEditorInPlaceTempRun sınıfı.

  * **`_wait_for_runner_exit(root, ed, timeout_sec)`**
    * **İşlevi:** Alt sürecin bitip çıkış olayının konsola işlenmesini bekler.
    * **Parametreler:**
      * `root`: Tkinter ana (root) pencere nesnesi referansı.
      * `ed`: Çalıştırma sürecinin bitmesi beklenen `PyEditorDialog` test örneği.
      * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).

  * **`test_temp_run_in_place_dirty_preserves_original_reads_local_settings_and_cleans_up(self)`**
    * **İşlevi:** Kaydedilmemiş değişiklikler varken Temp Run (Klasöründe) modunun kendi klasöründeki ayar dosyasını okuduğunu, orijinal dosyayı değiştirmediğini ve geçici dosyayı sildiğini doğrular.

---

### [ib_test_py_tabs_goto.py](ib_test_py_tabs_goto.py)

**Modül Tanımı:** Python Editör çoklu sekme (Multi-Tab), Yeni Boş Sekme (Ctrl+N) ve Ctrl+Tık / F12 Tanıma Git izole regresyon testleri.

#### `TestPythonEditorTabsAndGoto` (Sınıf)

TestPythonEditorTabsAndGoto sınıfı.

  * **`test_multi_tab_new_untitled_save_prompts_filename_and_close_tab(self)`**
    * **İşlevi:** Dosya -> Yeni (Ctrl+N) boş sekme açar, ilk kayıtta dosya adı sorar, sekmeler arası geçiş ve tek sekme kapatmayı korur.

  * **`test_goto_definition_same_file_and_cross_file_opens_in_tab_with_nav_history(self)`**
    * **İşlevi:** Ctrl+Tık/F12 aynı dosyada sınıf farkındalıklı, farklı proje dosyasında yeni sekmede tanıma atlar ve Alt+Sol/Sağ ile geri döner.

  * **`test_readonly_mode_hides_edit_file_menu_items_plus_button_and_keeps_goto_readonly(self)`**
    * **İşlevi:** Salt-okunur modda Yeni/Yeni Sekmede Aç/Farklı Kaydet menü öğeleri, + düğmesi ve kısayolların kapalı olduğunu, Ctrl+Tık'ın yeni sekmeyi salt-okunur açtığını doğrular.

  * **`test_ctrl_click_constant_from_distant_line_returns_to_clicked_line_on_alt_left(self)`**
    * **İşlevi:** İmleç dosyanın tepesindeyken (1. veya sabit satırında) aşağıdaki sabite Ctrl+Tık yapıldığında Alt+Sol'un tıklanan satıra döndüğünü doğrular.

  * **`test_goto_definition_finds_local_vars_params_class_consts_and_self_attrs(self)`**
    * **İşlevi:** Metot içi yerel değişken (CURRENT_DIR), parametre, sınıf sabiti ve self.öznitelik tanımlarının Ctrl+Tık ve Alt+Sol ile çalıştığını doğrular.

  * **`test_goto_resolves_multilevel_mixin_inheritance_chain(self)`**
    * **İşlevi:** Çok katmanlı Mixin/sınıf kalıtım zincirinde (doğrudan import olmadan) metot tanımını bulduğunu doğrular.

  * **`test_goto_resolves_reexported_symbol_and_handles_cyclic_inheritance(self)`**
    * **İşlevi:** Zincirleme re-export takibini ve döngüsel kalıtımda sonsuz döngüye girmeden güvenli dönüşü doğrular.

---

### [ib_test_py_toolbar.py](ib_test_py_toolbar.py)

**Modül Tanımı:** Python Editör üst komut çubuğu, 6 gruplu ikon araç çubuğu, kod şablonları ve açılır-kapanır Bul/Değiştir testleri.

#### `TestPyEditorToolbarAndFindBar` (Sınıf)

Python Editör yeni araç çubuğu, kod şablonları, salt-okunur filtreleme ve birleşik arama şeridi testleri.

---

  * **`test_build_python_snippet_text_variants_and_selection_wrapping(self)`**
    * **İşlevi:** Tüm Python kod şablonlarının girintiyi koruduğunu ve try/print şablonlarının seçimi akıllıca işlediğini doğrular.

  * **`test_toolbar_groups_tooltips_readonly_hiding_and_unified_find_bar(self)`**
    * **İşlevi:** Üst bar, 6 gruplu 2. satır ikon çubuğu, salt-okunur gizleme, kod şablonu ekleme ve birleşik Bul/Değiştir akışını doğrular.

  * **`test_readonly_escape_closes_all_editors_while_edit_mode_stays_open(self)`**
    * **İşlevi:** Python, JSON, Markdown ve Word editörlerinde salt-okunur modda Esc'in önce geçici şeritleri sonra pencereyi kapattığını doğrular.

---

### [ib_test_rule_name_batch.py](ib_test_rule_name_batch.py)

**Modül Tanımı:** Kural adı (rule_name), Kuralı Test Et doğrulaması ve kural bazlı Toplu Analiz izole regresyon testleri.

#### `_LocalFakeShell` (Sınıf)

Yalnızca geçici test dizinindeki yerel klasörleri çözümleyen izole sahte Shell.

  * **`__init__(self, allowed_root)`**
    * **İşlevi:** Sahte Shell'i geçici kök dizinle sınırlar.
    * **Parametreler:**
      * `allowed_root`: Sahte Shell COM nesnesinin erişimine izin verilen kök test dizini.

  * **`Namespace(self, target)`**
    * **İşlevi:** Yalnızca izinli geçici klasörler için yerel klasör nesnesi döndürür.
    * **Parametreler:**
      * `target`: Sahte Shell COM `Namespace` çağrısında çözümlenecek dizin yolu.

#### `TestRuleNameAndBatchRuleSelection` (Sınıf)

Kural adı şema geçişi, zorunluluk/benzersizlik, Kuralı Test Et pasif/aktif ve kural bazlı toplu analiz testleri.

  * **`test_schema_v4_to_v5_backfills_unique_rule_names(self)`**
    * **İşlevi:** v4 veritabanında rule_name sütunu yokken v5 geçişinin kaynak klasör son adından benzersiz isim ürettiğini doğrular.

  * **`test_save_profile_enforces_unique_rule_names_json_roundtrip_and_rename_sync(self)`**
    * **İşlevi:** Aynı profilde yinelenen kural adının engellendiğini, JSON dışa/içe aktarımın ve profil ad değişikliğinin kural seçimini koruduğunu doğrular.

  * **`test_rule_test_button_validation_logic(self)`**
    * **İşlevi:** Kaynak ve hedef klasör geçerliliğine göre Kuralı Test Et uygunluğunun doğru hesaplandığını doğrular.

  * **`test_profile_dialog_requires_rule_name_and_auto_suggests(self)`**
    * **İşlevi:** ProfileDialog'da Kuralı Test Et'in boşken pasif başladığını, Kural Adı boşsa/tekrarlıysa uyarı verildiğini ve otomatik öneri yapıldığını doğrular.

  * **`test_partial_online_profile_and_rule_level_batch_analysis_and_copy_queue(self)`**
    * **İşlevi:** Toplu Analizde kural bazlı seçim, üç durumlu profil ikonu, pasif/offline kural kilidi ve sadece seçili kuralların analiz+yedeklenmesini doğrular.

  * **`test_batch_dialog_ignores_stale_4col_widths_and_saves_5_columns(self)`**
    * **İşlevi:** Eski 4 sütunlu genişlik kaydının yoksayılıp 5 sütunun tamamının veritabanına kaydedilip geri yüklendiğini doğrular.

  * **`test_batch_summary_dialog_shows_rule_level_breakdown_under_profiles(self)`**
    * **İşlevi:** Toplu Analiz Sonuç Özeti penceresinde her profilin altında analiz edilen kuralların ayrı ayrı istatistiklerle gösterildiğini doğrular.

  * **`test_analyze_context_menu_and_single_profile_rule_analysis_flow(self)`**
    * **İşlevi:** Manuel modda 'Kural Bazında Analiz Yap' seçeneğinin çıkmadığını, aktif profilde çıkıp toplu tercihleri bozmadan çalıştığını ve butonun '🚀 Yedekle' kaldığını doğrular.

  * **`test_analysis_category_dialog_shows_profile_and_rule_name_prefixes(self)`**
    * **İşlevi:** Toplu/Kural bazlı analizde [Profil] [Kural] dosya, normal analizde [Kural] dosya gösterimini ve kural filtresini doğrular.

---

### [ib_test_security.py](ib_test_security.py)

**Modül Tanımı:** ib_test_security.py modülü işlevsel görevleri yerine getirir.

#### `TestPaket1ASecurityAndRaceFixes` (Sınıf)

Paket 1A: Path Traversal, CSV enjeksiyonu, reparse/symlink ve MTP ZIP yarış durumu regresyon testleri.

  * **`test_version_manager_blocks_path_traversal(self)`**
    * **İşlevi:** build_version_file_path ve restore_version_entries_by_copy metotlarının kök dışına kaçışı engellediğini doğrular.

  * **`test_properties_exporter_sanitizes_csv_formula_injection(self)`**
    * **İşlevi:** CSV dışa aktarımında tehlikeli formül öneklerinin tek tırnakla etkisizleştirildiğini doğrular.

  * **`test_reparse_point_skipped_in_deleted_scan(self)`**
    * **İşlevi:** detect_deleted_target_files metodunun symlink/reparse point olarak işaretlenen klasör ve dosyaları atladığını doğrular.

  * **`test_mtp_zip_staging_and_copy_wait_helpers(self)`**
    * **İşlevi:** MTP ZIP staging stabilizasyon ve hedef aktarım tamamlama yardımcılarının beklenen şekilde çalıştığını doğrular.

#### `TestPaket1BSafetyFixes` (Sınıf)

Paket 1B: Döngüsel yedekleme, boş disk alanı, atomik kopyalama, rezerve adlar ve uzun yol regresyon testleri.

  * **`test_circular_backup_path_detection(self)`**
    * **İşlevi:** Aynı dizin ve alt dizin hedeflerinin döngüsel olarak yakalandığını, kardeş/farklı dizinlerin geçtiğini doğrular.

  * **`test_disk_space_check_detects_insufficient_drive(self)`**
    * **İşlevi:** Boş disk alanı planlanan boyut + güvenlik payının altındayken yetersiz sürücünün raporlandığını doğrular.

  * **`test_atomic_copy_file_success_and_cleanup_on_mismatch(self)`**
    * **İşlevi:** atomic_copy_file fonksiyonunun başarılı kopyalamada hedefi oluşturduğunu ve boyut uyuşmazlığında geçici dosyayı sildiğini doğrular.

  * **`test_windows_reserved_names_and_long_path_validation(self)`**
    * **İşlevi:** Windows rezerve adlarının dosya işlemlerinde reddedildiğini, şablonda güvenli hale getirildiğini ve >260 yolun yakalandığını doğrular.

#### `TestPaket1CAppAndPreviewSecurity` (Sınıf)

Paket 1C: Geçici önizleme klasörü temizliği, çalıştırılabilir dosya onayı ve tek örnek kilidi testleri.

  * **`test_session_preview_dir_created_and_cleaned(self)`**
    * **İşlevi:** Oturuma özel önizleme klasörünün oluşturulup cleanup_session_preview_dir ile tamamen silindiğini doğrular.

  * **`test_executable_open_requires_user_confirmation(self)`**
    * **İşlevi:** Tehlikeli uzantıların tespit edilip onay iptalinde engellendiğini, zararsız uzantıların doğrudan geçtiğini doğrular.

  * **`test_single_instance_lock_prevents_second_acquire(self)`**
    * **İşlevi:** Aynı mutex adıyla ikinci SingleInstanceLock örneğinin kilit alamadığını, serbest bırakılınca alabildiğini doğrular.

#### `TestPaket2ADatabaseOptimizations` (Sınıf)

Paket 2A: SQLite WAL modu, indeksler, N+1 profil sorgusu ve toplu dosya log yazımı regresyon testleri.

  * **`test_database_wal_mode_and_indexes_created(self)`**
    * **İşlevi:** Veritabanı başlatıldığında WAL modunun ve performans indekslerinin oluşturulduğunu doğrular.

  * **`test_profiles_batch_load_and_direct_lookup_by_name(self)`**
    * **İşlevi:** get_all_profiles ve get_profile_by_name metotlarının kuralları doğru sırayla döndürdüğünü doğrular.

  * **`test_log_copied_files_batch_inserts_all_rows(self)`**
    * **İşlevi:** log_copied_files_batch metodunun çoklu dosya kaydını tek işlemde eksiksiz yazdığını doğrular.

#### `TestPaket2BVersionManagerFixes` (Sınıf)

Paket 2B: Versiyon silme tekilleştirmesi, SQLite IN parçalama ve sürüm klasörü filtresi testleri.

  * **`test_delete_version_records_chunks_over_1200_ids(self)`**
    * **İşlevi:** 1.200'den fazla versiyon kaydı silindiğinde 500'lük SQLite IN parçalamasıyla hatasız güncellendiğini doğrular.

  * **`test_backup_filter_delegates_version_folder_check(self)`**
    * **İşlevi:** is_folder_excluded metodunun _ib_versions ve .ib_versions klasörlerini VersionManager üzerinden dışladığını doğrular.

#### `TestPaket2CPerformanceAndCleanup` (Sınıf)

Paket 2C: DuplicateFinder <=64KB/seen_paths, ReportQueryService SQL GROUP BY/whitelist ve MTP EXT_METADATA testleri.

  * **`test_duplicate_finder_deduplicates_overlapping_roots_and_skips_small_full_hash(self)`**
    * **İşlevi:** Örtüşen kök klasörlerde aynı dosyanın iki kez sayılmadığını ve <=64KB dosyalarda _full_hash çağrılmadığını doğrular.

  * **`test_report_queries_sql_group_by_and_whitelist(self)`**
    * **İşlevi:** ReportQueryService kategori, uzantı, yıl ve profil sağlık sorgularının SQL GROUP BY ve whitelist ile çalıştığını doğrular.

  * **`test_mtp_ext_metadata_and_fast_local_scan(self)`**
    * **İşlevi:** MTPService EXT_METADATA eşlemesini ve BackupAnalyzer.scan_local_folder_fast taramasını doğrular.

#### `TestPaket3AUISmoothness` (Sınıf)

Paket 3A: CopyProgressDialog kuyruk tabanlı UI güncellemesi, ölü parametre temizliği ve asenkron sürücü yenileme testleri.

  * **`test_copy_dialog_resolve_local_dir_without_folder_cache_param(self)`**
    * **İşlevi:** _resolve_local_source_dir metodunun ölü folder_cache parametresi olmadan yerel yolu önbelleklediğini doğrular.

  * **`test_copy_dialog_drain_ui_queue_batches_rows(self)`**
    * **İşlevi:** _drain_ui_queue metodunun kuyruktaki ROW ve STATUS mesajlarını sayaç ve tabloya topluca işlediğini doğrular.

  * **`test_refresh_drives_async_scan_schedules_apply(self)`**
    * **İşlevi:** refresh_drives(async_scan=True) çağrısının arka plan taraması yapıp sonucu after(0, ...) ile uyguladığını doğrular.

#### `TestPaket3BCommonHelpers` (Sınıf)

Paket 3B: ViewerBaseMixin ortak dosya yükleme ve fmt_num tekilleştirme regresyon testleri.

  * **`test_viewer_base_mixin_loads_file_content_and_counts(self)`**
    * **İşlevi:** ViewerBaseMixin._load_file_content metodunun satır ve kelime sayılarını doğru hesapladığını doğrular.

  * **`test_fmt_num_shared_between_charts_and_exporter(self)`**
    * **İşlevi:** PropertiesChartRenderer.fmt_num ile PropertiesExporter.fmt_num fonksiyonlarının tekilleştirildiğini doğrular.

#### `TestPaket4AObservabilityAndDBVersion` (Sınıf)

Paket 4A: Merkezi RotatingFileHandler loglama ve SQLite user_version otomatik yedekleme testleri.

  * **`test_logger_writes_to_rotating_file(self)`**
    * **İşlevi:** get_logger fonksiyonunun belirtilen geçici log dosyasına standart formatta kayıt yazdığını doğrular.

  * **`test_paket_0a_centralized_safety_and_logger_helpers(self)`**
    * **İşlevi:** Paket 0A: get_app_data_dir, safe_normpath, normalize_rel_path, compute_file_sha256 ve safe_open_file testleri.

  * **`test_database_schema_version_and_auto_backup_on_upgrade(self)`**
    * **İşlevi:** Eski user_version değerine sahip veritabanı yükseltilirken .v1.bak yedeğinin otomatik alındığını doğrular.

---

### [ib_test_suite.py](ib_test_suite.py)

**Modül Tanımı:** `tempfile.TemporaryDirectory()` ve sahte Shell/COM (`_FakeShell`, `_FakeCOMFolder`, `_FakeCOMItem`) nesneleri kullanarak gerçek diske ve canlı veritabanına dokunmadan çalışan izole birim/regresyon test paketidir.

#### `_FakeCOMItem` (Sınıf)

Gerçek Shell COM yerine yalnızca geçici test klasöründeki öğeleri temsil eden sahte öğedir.

  * **`__init__(self, full_path, display_name, is_folder, is_fs)`**
    * **İşlevi:** Sahte COM dosya/klasör öğesini başlatır.
    * **Parametreler:**
      * `full_path`: Geçici test klasöründeki dosya veya klasörün tam yolu.
      * `display_name`: Öğenin görünen adı (belirtilmezse taban adı kullanılır).
      * `is_folder`: Öğenin klasör olup olmadığını belirtir.
      * `is_fs`: Dosya sistemi öğesi olup olmadığını belirtir.

  * **`GetFolder(self)`**
    * **İşlevi:** Klasör öğesi için sahte alt klasör nesnesi döndürür.

#### `_FakeCOMFolder` (Sınıf)

Gerçek Shell COM yerine yalnızca verilen geçici test dizinini okuyan sahte klasör nesnesidir.

  * **`__init__(self, dir_path)`**
    * **İşlevi:** Sahte klasör nesnesini başlatır.
    * **Parametreler:**
      * `dir_path`: Temsil edilecek geçici klasörün yolu.

  * **`Items(self)`**
    * **İşlevi:** Yalnızca geçici test klasörünün doğrudan alt öğelerini döndürür.

#### `_FakeShell` (Sınıf)

Gerçek Windows `Shell.Application` yerine sadece izinli geçici kök altını açan sahte Shell nesnesidir.

  * **`__init__(self, allowed_root)`**
    * **İşlevi:** Sahte Shell nesnesini yalnızca belirli geçici test köküyle sınırlar.
    * **Parametreler:**
      * `allowed_root`: Erişimine izin verilen geçici kök klasör yolu.

  * **`Namespace(self, target)`**
    * **İşlevi:** Yalnızca izinli geçici klasör altındaki dizinler için sahte klasör döndürür; dış yollar için hata yükseltir.
    * **Parametreler:**
      * `target`: Açılmak istenen klasör yolu veya kabuk sabiti.

#### `TestMTPServiceSafety` (Sınıf)

`MTPService` yol çözümleme ve gizli uzantı adı okuma testlerini içeren test sınıfıdır.

  * **`test_resolve_folder_object_unsplit_and_nonexistent_paths(self)`**
    * **İşlevi:** Bölünmemiş tam yolun alt klasörlere açıldığını ve yokken kök sürücüye düşmediğini doğrular.

  * **`test_get_item_real_name_preserves_url_and_lnk_extensions(self)`**
    * **İşlevi:** Dosya sistemi öğelerinde gizli `.url`/`.lnk` uzantılarının `Path` üzerinden korunduğunu doğrular.

#### `TestExcludeMasksAndAnalysis` (Sınıf)

Hariç tutma maskeleri ve analiz motoru için izole birim testlerini içeren sınıftır.

  * **`test_nested_folder_exclude_masks_and_url_analysis(self)`**
    * **İşlevi:** Alt klasörlerdeki `build`/`dist`/`outputs`/`gguf_*`/`venv` desenlerinin atlandığını ve `.url` dosyalarının korunduğunu doğrular.

#### `TestFileOperationsAndUI` (Sınıf)

Dosya işlemleri, sürüm diff ve tablo satır detayları için izole testleri içeren sınıftır.

  * **`test_file_operations_in_temp_dir(self)`**
    * **İşlevi:** Sağ tablo Dosya İşlemleri menü kurallarını, yeniden adlandırma, kopyalama, taşıma, ZIP ve silmeyi doğrular.

  * **`test_diff_dialog_and_row_details_with_temp_db(self)`**
    * **İşlevi:** Sürüm diff font ComboBox/Python renklendirme ile Raporlar/Geri Dön satır detaylarını doğrular.

  * **`test_sort_file_list_preserves_python_and_markdown_tags(self)`**
    * **İşlevi:** Sütun sıralaması sonrası .py ve .md satırlarının renk etiketlerinin korunduğunu doğrular.

  * **`test_offline_target_drive_blocks_profile_and_analysis(self)`**
    * **İşlevi:** Kaynak cihaz takılı olsa bile hedef USB/disk takılı değilken profil seçiminin uyarı verip analizi engellediğini doğrular.

  * **`test_py_editor_context_modes_and_swatches(self)`**
    * **İşlevi:** FAZ 1.1: PyEditorDialog bağlam koruması, mod geçişi, farklı kaydet-düzenle ve renk kutucuğu yönetimini doğrular.

  * **`test_py_editor_lifecycle_dirty_and_external_change(self)`**
    * **İşlevi:** FAZ 1.2: Dirty State, Ctrl+S/Farklı Kaydet/Yeniden Yükle, satır sonu koruma, _on_close ve dış değişiklik algılamayı doğrular.

#### Bağımsız Fonksiyonlar

* **`_destroy_tk_root(root)`**
  * **İşlevi:** Bekleyen tüm Tcl/Tk after zamanlayıcılarını iptal edip test root penceresini hatasız kapatır.
  * **Parametreler:**
    * `root`: Tkinter ana (root) pencere nesnesi referansı.

---

### [ib_test_usb_db.py](ib_test_usb_db.py)

**Modül Tanımı:** Faz 2 SQLite v5→v6 migrasyon, merkezi USB havuzu, çoklu USB kural kaydı ve JSON v1/v2 izole testleri.

#### `TestUsbDatabasePhase2` (Sınıf)

BackupDatabase v5→v6 migrasyon, DatabaseUsbMixin ve JSON v1/v2 taşınabilirlik testleri.

  * **`test_v5_to_v6_migration_creates_backup_and_preserves_legacy_profiles(self)`**
    * **İşlevi:** Eski v5 veritabanı açıldığında .v5.bak yedeği almalı, v6 sütun/tablolarını eklemeli ve eski profili korumalı.

  * **`test_usb_device_registry_crud_alias_propagation_and_delete_protection(self)`**
    * **İşlevi:** Merkezi usb_devices ekleme/güncelleme, takma ad senkronu ve kullanımda silme korumasını doğrular.

  * **`test_multi_usb_profile_save_and_json_v2_and_v1_import_export(self)`**
    * **İşlevi:** Çoklu USB kural kaydı, JSON v2 dışa/içe aktarımı ve eski v1 JSON uyumluluğunu doğrular.

  * **`test_models_usb_identity_and_profile_rule_roundtrip(self)`**
    * **İşlevi:** UsbIdentity, ProfileRule ve BackupProfile dataclass modellerinin sözlük dönüşümünü doğrular.

  * **`test_get_app_data_dir_uses_localappdata_when_frozen(self)`**
    * **İşlevi:** Derlenmiş (frozen `.exe`) çalışma modunda `get_app_data_dir()` fonksiyonunun `LOCALAPPDATA` altındaki `IntelligentBackup` dizinini döndürdüğünü doğrular.

  * **`test_backup_database_default_path_uses_app_data_dir_when_frozen(self)`**
    * **İşlevi:** `db_path=None` ile başlatılan `BackupDatabase()` örneğinin frozen modda veritabanı dosyasını `LOCALAPPDATA` altındaki `IntelligentBackup` dizininde oluşturduğunu doğrular.

#### Bağımsız Fonksiyonlar

* **`_sample_usb(letter, vendor, product, serial, label, alias)`**
  * **İşlevi:** Testler için standart USB kimlik bağlama sözlüğü üretir.
  * **Parametreler:**
    * `letter`: Test USB birimine atanan Windows sürücü harfi (örn. `"D"`).
    * `vendor`: Test USB aygıtının üretici (vendor) adı.
    * `product`: Test USB aygıtının ürün modeli adı.
    * `serial`: Test USB donanım kimliği için belirlenen fabrika seri numarası.
    * `label`: Test USB birimi için oluşturulan sahte disk/birim etiketi.
    * `alias`: Test USB kimliği için atanan kullanıcı tanımlı takma ad.

---

### [ib_test_usb_execution.py](ib_test_usb_execution.py)

**Modül Tanımı:** Faz 3 Analiz, Kopyalama USB Değişim Kilidi, Toplu Yedekleme, Şablon ve CLI izole regresyon testleri.

#### `TestUsbTemplateAndAnalyzerPhase3` (Sınıf)

Faz 3.1 ve 3.2: Şablon {USB_NAME}/{USB_SERIAL} belirteçleri ve BackupAnalyzer USB doğrulaması testleri.

  * **`test_template_engine_usb_tokens_and_python_vars(self)`**
    * **İşlevi:** Dinamik şablonda {USB_NAME}/{USB_SERIAL} ve Python kuralında usb_name/usb_serial çözümlenmeli.

  * **`test_analyze_profile_rules_blocks_wrong_usb_and_stamps_usb_keys_and_template(self)`**
    * **İşlevi:** Yanlış USB engellenmeli; doğru USB dinamik çözümlenip görevlere expected_*_usb_key ve {USB_NAME} basılmalı.

  * **`test_prepare_profile_rules_is_idempotent_for_multi_usb_all_mode(self)`**
    * **İşlevi:** Çoklu USB (all) ile çözümlenmiş kurallar ikinci kez çözümlendiğinde çift genişlememeli.

#### `TestCopyEngineBatchAndCliPhase3` (Sınıf)

Faz 3.3, 3.4 ve 3.5: Kopyalama USB değişim kilidi, Toplu Yedekleme ve CLI testleri.

  * **`test_copy_engine_aborts_before_writing_when_usb_swapped_after_analysis(self)`**
    * **İşlevi:** Analiz sonrası USB-A çıkarılıp USB-B takıldıysa BackupCopyEngine tek dosya bile kopyalamadan FAILED dönmeli.

  * **`test_batch_engine_device_match_and_wrong_usb_lock_and_remapped_ready(self)`**
    * **İşlevi:** Toplu yedekleme device_usb_key ile eşleşmeli, yanlış USB'yi kilitlemeli ve harfi değişmiş doğru USB'yi Hazır göstermeli.

  * **`test_cli_runner_rejects_wrong_usb_with_exit_code_1(self)`**
    * **İşlevi:** CLI --run-profile yanlış USB takılıyken dosya kopyalamadan çıkış kodu 1 ile sonlanmalı.

#### Bağımsız Fonksiyonlar

* **`_usb_ident(letter, vendor, product, serial, label, alias)`**
  * **İşlevi:** Testler için standart USB donanım kimliği sözlüğü üretir.
  * **Parametreler:**
    * `letter`: Test USB birimine atanan Windows sürücü harfi (örn. `"D"`).
    * `vendor`: Test USB aygıtının üretici (vendor) adı.
    * `product`: Test USB aygıtının ürün modeli adı.
    * `serial`: Test USB donanım kimliği için belirlenen fabrika seri numarası.
    * `label`: Test USB birimi için oluşturulan sahte disk/birim etiketi.
    * `alias`: Test USB kimliği için atanan kullanıcı tanımlı takma ad.

* **`_snap(*idents)`**
  * **İşlevi:** Bağlı USB kimliklerinden standart snapshot haritası üretir.
  * **Parametreler:**
    * `idents`: Test anlık görüntüsünde yer alacak USB kimlik sözlüklerinin sıralı koleksiyonu.

---

### [ib_test_usb_identity.py](ib_test_usb_identity.py)

**Modül Tanımı:** Faz 1 USB donanım kimliği okuma ve kural çözümleme motoru için izole birim/regresyon testleri.

#### `TestUsbIdentityCore` (Sınıf)

ib_usb_identity modülünün seri no filtresi, anahtar üretimi, önbellek ve eşleştirme testleri.

  * **`setUp(self)`**
    * **İşlevi:** Her test öncesinde USB kimlik önbelleğini temizler.

  * **`tearDown(self)`**
    * **İşlevi:** Her test sonrasında USB kimlik önbelleğini temizler.

  * **`test_reliable_hardware_serial_filter(self)`**
    * **İşlevi:** Gerçek fabrika seri numaralarını kabul etmeli; boş, kısa, tekrarlı, jenerik ve port ID'leri reddetmeli.

  * **`test_build_usb_key_hardware_and_fallback_and_partitions(self)`**
    * **İşlevi:** Donanım seri no, çok bölümlü ayrım ve GUID/VSN yedek anahtar üretimini doğrular.

  * **`test_extract_drive_letter_and_display_name(self)`**
    * **İşlevi:** Sürücü harfi ayrıştırma ve takma adlı/etiketli görüntüleme adını doğrular.

  * **`test_get_drive_usb_identity_cache_and_fresh_bypass(self)`**
    * **İşlevi:** TTL önbellek kullanımını ve fresh=True ile canlı yeniden okumayı doğrular.

  * **`test_match_usb_binding_across_drive_letter_label_and_format_change(self)`**
    * **İşlevi:** Sürücü harfi, disk adı ve format (GUID/VSN) değişse dahi gerçek seri no ile eşleştiğini doğrular.

  * **`test_match_usb_binding_volume_fallback_for_cheap_usb(self)`**
    * **İşlevi:** Donanım seri numarası sahte olan ucuz USB'nin Volume GUID ile ayırt edildiğini doğrular.

#### `TestUsbRuleResolver` (Sınıf)

ib_usb_resolver modülünün yol ayrıştırma, dinamik harf, yanlış USB ve çoklu USB genişletme testleri.

  * **`test_split_and_build_usb_paths(self)`**
    * **İşlevi:** Sürücü yollarının parça ve metin biçiminde doğru ayrıştırılıp yeniden kurulduğunu doğrular.

  * **`test_legacy_rule_without_bindings_passes_through(self)`**
    * **İşlevi:** USB bağlaması olmayan eski kurallar NO_USB_BINDING ile değiştirilmeden geçmeli.

  * **`test_source_usb_dynamic_drive_letter_remapping(self)`**
    * **İşlevi:** D: olarak kaydedilen kaynak USB-A bugün G: harfiyle takılıysa yol otomatik G: olarak çözülmeli.

  * **`test_wrong_usb_on_same_drive_letter_is_blocked(self)`**
    * **İşlevi:** Eski harfte (D:) farklı bir USB (USB-B) takılıysa WRONG_USB_ON_DRIVE ile kesinlikle engellenmeli.

  * **`test_multi_usb_rule_modes_ask_all_first_and_selection(self)`**
    * **İşlevi:** Aynı kurala 2 USB tanıtıldığında tekil takılma, yanlış 3. USB ve ikili takılma modlarını doğrular.

  * **`test_circular_backup_on_same_usb_blocked(self)`**
    * **İşlevi:** Kaynak ve hedef aynı fiziksel USB üzerinde çakıştığında CIRCULAR_PATH döndürmeli.

  * **`test_verify_task_usb_identities_live_detects_swap_and_disconnect(self)`**
    * **İşlevi:** Analiz sonrası USB değiştirildiğinde veya çıkarıldığında canlı doğrulamanın engellediğini test eder.

#### `TestMtpServiceUsbHook` (Sınıf)

MTPService.get_available_drives ve clear_usb_drive_cache USB kimlik bağlantısı testi.

  * **`test_available_drives_attaches_usb_identity_only_for_usb(self)`**
    * **İşlevi:** USB sürücüye usb_identity/usb_key eklenmeli, DISK sürücüsüne eklenmemeli.

  * **`test_clear_usb_drive_cache_also_clears_identity_cache(self)`**
    * **İşlevi:** MTPService.clear_usb_drive_cache() çağrısı ib_usb_identity önbelleğini de temizlemeli.

#### Bağımsız Fonksiyonlar

* **`_make_usb_identity(letter, vendor, product, serial, partition, volume_guid, volume_serial, label, total_bytes)`**
  * **İşlevi:** Testler için gerçekçi ve standart biçimli sahte USB kimlik sözlüğü üretir.
  * **Parametreler:**
    * `letter`: Test USB birimine atanan Windows sürücü harfi (örn. `"D"`).
    * `vendor`: Test USB aygıtının üretici (vendor) adı.
    * `product`: Test USB aygıtının ürün modeli adı.
    * `serial`: Test USB donanım kimliği için belirlenen fabrika seri numarası.
    * `partition`: Test USB birimine atanacak disk bölüm (partition) tanımlayıcısı.
    * `volume_guid`: Test USB birimine atanacak Windows Volume GUID dizesi.
    * `volume_serial`: Test USB birimine atanacak birim seri numarası.
    * `label`: Test USB birimi için oluşturulan sahte disk/birim etiketi.
    * `total_bytes`: Test USB birimi için tanımlanan toplam kapasite (bayt).

* **`_make_snapshot(*identities)`**
  * **İşlevi:** Verilen sahte USB kimliklerinden scan_connected_usb_identities uyumlu harita oluşturur.
  * **Parametreler:**
    * `identities`: Test anlık görüntüsüne eklenecek USB donanım kimlik sözlükleri listesi.

---

### [ib_test_usb_ui.py](ib_test_usb_ui.py)

**Modül Tanımı:** Faz 4 ProfileDialog USB yakalama, UsbBindingDialog, MultiUsbSelectDialog ve ana ekran USB koruması izole UI testleri.

#### `TestUsbUiPhase4` (Sınıf)

Faz 4 arayüz bileşenleri için tamamen izole (gizli CTk root + mock) regresyon testleri.

  * **`setUpClass(cls)`**
    * **İşlevi:** Test sınıfı için gizli bir CustomTkinter kök penceresi oluşturur.

  * **`tearDownClass(cls)`**
    * **İşlevi:** Test sınıfı tamamlandığında gizli kök penceresini güvenle kapatır.

  * **`test_profile_dialog_auto_captures_usb_and_warns_multi_source_deleted_risk(self)`**
    * **İşlevi:** ProfileDialog USB yolundan donanım kimliğini otomatik yakalamalı ve çoklu kaynak USB + silme koruması uyarısını göstermeli.

  * **`test_usb_binding_dialog_adds_second_usb_and_applies_policy(self)`**
    * **İşlevi:** UsbBindingDialog ikinci USB'yi ekleyip çoklu USB politikasını 'all' olarak döndürmeli.

  * **`test_multi_usb_select_dialog_returns_checked_keys(self)`**
    * **İşlevi:** MultiUsbSelectDialog işaretli USB anahtarlarını döndürmeli.

  * **`test_explorer_usb_mixin_blocks_wrong_usb_and_prompts_multi_usb(self)`**
    * **İşlevi:** MobileExplorerUsbMixin yanlış USB'yi engellemeli, çoklu USB'de seçim sormalı ve swap yakalamalı.

  * **`tearDown(self)`**
    * **İşlevi:** Her test sonrasında paylaşımlı gizli kök penceredeki bekleyen after görevlerini temizler.

#### Bağımsız Fonksiyonlar

* **`_fake_usb(letter, vendor, product, serial, label, alias)`**
  * **İşlevi:** UI testleri için standart sahte USB donanım kimliği sözlüğü üretir.
  * **Parametreler:**
    * `letter`: Test USB birimine atanan Windows sürücü harfi (örn. `"D"`).
    * `vendor`: Test USB aygıtının üretici (vendor) adı.
    * `product`: Test USB aygıtının ürün modeli adı.
    * `serial`: Test USB donanım kimliği için belirlenen fabrika seri numarası.
    * `label`: Test USB birimi için oluşturulan sahte disk/birim etiketi.
    * `alias`: Test USB kimliği için atanan kullanıcı tanımlı takma ad.

* **`_snap(*idents)`**
  * **İşlevi:** Sahte USB kimliklerinden snapshot sözlüğü üretir.
  * **Parametreler:**
    * `idents`: Test anlık görüntüsünde yer alacak USB kimlik sözlüklerinin sıralı koleksiyonu.

---

### [ib_test_version_deleted.py](ib_test_version_deleted.py)

**Modül Tanımı:** ib_test_version_deleted.py modülü işlevsel görevleri yerine getirir.

#### `TestDeletedVersioningAndSmartQuota` (Sınıf)

`_deleted` klasör ayrımı, akıllı kota temizliği, silinen dosya saklama günü ve eski veritabanı kayıtlarıyla geriye dönük uyumluluk için izole regresyon testlerini içerir.

  * **`test_deleted_archive_stored_under_deleted_subfolder(self)`**
    * **İşlevi:** `archive_reason="DELETED"` dosyalarının `_ib_versions\<Profil>\_deleted` altına, `UPDATED` dosyalarının normal oturum klasörüne yazıldığını doğrular.

  * **`test_smart_quota_prioritizes_updated_before_deleted_and_protects_sole_deleted(self)`**
    * **İşlevi:** `_enforce_max_quota_bytes` metodunun önce `UPDATED` ara sürümlerini, sonra diğer ara kopyaları, sonra mükerrer `DELETED` kopyalarını ve en son tek kopyası kalan `DELETED` dosyalarını sildiğini doğrular.

  * **`test_separate_deleted_retention_days_and_legacy_fallback(self)`**
    * **İşlevi:** `version_deleted_retention_days` seçeneğinin `DELETED` kayıtları için ayrı süre uyguladığını ve tanımsızken genel süreye düştüğünü doğrular.

  * **`test_legacy_db_records_backward_compatibility(self)`**
    * **İşlevi:** Eski yol düzenindeki ve boş/NULL `archive_reason` değerine sahip DB kayıtlarının kota, zaman çizelgesi, geri yükleme ve tarih temizliğinde sorunsuz çalıştığını doğrular.

---

### [ib_analysis_list_dialog.py](ib_analysis_list_dialog.py)

**Modül Tanımı:** Analiz sonucundaki Yeni, Güncellenen, Atlanan veya Filtrelenen dosyaları boyut ve neden bilgileriyle listeleyen pencere modülüdür.

#### `AnalysisCategoryDialog` (Sınıf)

Analiz sonucundaki Yeni, Güncellenen, Atlanan veya Filtrelenen dosyaları listeleyen pencere.

  * **`__init__(self, parent, title, items, category_key, on_selection_changed)`**
    * **İşlevi:** Kategori detay penceresini başlatır ve dosya listesini tabloya yükler.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.
      * `items`: Listelenecek veya arka plan fark hesaplamasına alınacak dosya/sürüm öğeleri listesi.
      * `category_key`: Açılan liste penceresinin temsil ettiği analiz kategorisi anahtarı (`"new"`, `"updated"`, `"skipped"`, `"filtered"`).
      * `on_selection_changed`: Kullanıcı tablodaki onay işaretlerini değiştirdiğinde çağrılacak geri bildirim fonksiyonu.

  * **`_on_dialog_destroy(self, event)`**
    * **İşlevi:** Pencere kapatılırken arka plandaki Python satır farkı hesaplamasını durdurur.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_find_row_id_for_item(self, item)`**
    * **İşlevi:** Verilen analiz öğesinin tablodaki Treeview satır kimliğini döndürür.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_start_python_diff_summary_worker(self)`**
    * **İşlevi:** Güncellenen Python dosyaları için satır farkı özetini UI'yi dondurmadan arka planda hesaplar.

  * **`_get_item_row_tags(item)`**
    * **İşlevi:** Python/Word satır farkı durumuna ve dosya türüne göre Treeview satır renk etiketini döndürür.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_resolve_parent_db(parent)`**
    * **İşlevi:** Üst pencere zincirinden (db / app_ref / app / master) veritabanı örneğini bulur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`build_ui(self, title)`**
    * **İşlevi:** Başlık, arama kutusu, Ön izleme seçimi, sıralanabilir tablo ve ön izleme panelini oluşturur.
    * **Parametreler:**
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.

  * **`_close_preview_from_pane(self)`**
    * **İşlevi:** Ön izleme panelindeki kapat düğmesine basıldığında checkbox'ı kapatıp tabloyu tam sütuna döndürür.

  * **`toggle_preview(self)`**
    * **İşlevi:** Ön izleme checkbox'ına göre tablo sütunlarını daraltır ve sağ ön izleme panelini açar/kapatır.

  * **`_resolve_item_source_and_backup_paths(self, item)`**
    * **İşlevi:** Güncellenen analiz öğesi için (güncel_kaynak_yolu, mevcut_yedek_yolu) ikilisini çözümler.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_build_diff_entry_for_item(self, item)`**
    * **İşlevi:** Analiz öğesinden VersionDiffPreviewDialog için sürüm karşılaştırma kaydı üretir.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_on_tree_right_click(self, event)`**
    * **İşlevi:** Güncellenen dosyalar tablosunda sağ tıklanan satır için bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_restore_modal_grab(self)`**
    * **İşlevi:** Karşılaştırma penceresi kapandığında modal odağı analiz listesi penceresine geri verir.

  * **`_open_item_diff_dialog(self, item)`**
    * **İşlevi:** Seçili güncel dosya ile hedefteki mevcut yedek sürümünü karşılaştırma penceresinde açar.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_resolve_item_local_path(self, item)`**
    * **İşlevi:** Seçili analiz öğesinin yerel disk üzerindeki tam dosya yolunu çözümler.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_update_preview_for_selection(self)`**
    * **İşlevi:** Ön izleme açıksa tabloda seçili satırdaki dosyanın ön izlemesini günceller.

  * **`_refresh_selected_summary(self)`**
    * **İşlevi:** İşaretli öğe sayısı ve boyut özetini günceller ve ana ekranı bilgilendirir.

  * **`_toggle_row_check(self, row_id)`**
    * **İşlevi:** Tek bir satırın checkbox işaretini tersine çevirir ve tabloyu günceller.
    * **Parametreler:**
      * `row_id`: Seçim işareti değiştirilecek Treeview satır kimliği.

  * **`set_all_visible(self, target_state)`**
    * **İşlevi:** Tabloda görünen tüm satırların checkbox işaretini verilen duruma (True/False) ayarlar.
    * **Parametreler:**
      * `target_state`: Görünür satırlara uygulanacak işaretlilik durumu (`True` / `False`).

  * **`toggle_all_visible(self)`**
    * **İşlevi:** Tabloda görünen tüm satırların checkbox işaretini toplu olarak açar veya kapatır.

  * **`sort_by(self, col)`**
    * **İşlevi:** Tabloyu tıklanan sütuna göre artan veya azalan sırada yeniden sıralar.
    * **Parametreler:**
      * `col`: Sıralanacak sütun anahtarı (`'name'`, `'rel_path'`, `'size'`, `'reason'`).

  * **`_format_item_display_name(item)`**
    * **İşlevi:** Dosya / Klasör sütunu için profil ve kural önekiyle görüntüleme metnini oluşturur.
    * **Parametreler:**
      * `item`: `name`, opsiyonel `profile_name` ve opsiyonel `rule_name` alanlarını taşıyan analiz öğesi sözlüğü.

  * **`render_rows(self)`**
    * **İşlevi:** Arama filtresini ve sıralamayı uygulayarak öğeleri tabloya yerleştirir.

  * **`_compute_item_diff_summary(source_path, backup_path)`**
    * **İşlevi:** Güncellenen Python veya Word (.docx) dosyaları için satır/blok fark özetini hesaplar.
    * **Parametreler:**
      * `source_path`: Canlı kaynak veya yeni sürüm dosya yolu.
      * `backup_path`: Hedefteki mevcut yedek dosya yolu.

  * **`_refresh_diff_totals_bar(self)`**
    * **İşlevi:** Güncellenen Dosyalar penceresinin altında Python ve DOCX toplam satır değişimi çubuğunu günceller.

---

### [ib_batch_backup_dialog.py](ib_batch_backup_dialog.py)

**Modül Tanımı:** Toplu Analiz profil ve kural seçim penceresi (BatchBackupDialog).

#### `BatchBackupDialog` (Sınıf)

Kayıtlı yedekleme profillerini canlı hazırlık ön denetimi, sıralama ve kalıcı seçimle sunan Toplu Analiz seçim penceresi.

  * **`__init__(self, parent, db, profiles, device_list, on_start_callback, refresh_devices_fn, drive_check_fn, single_profile_mode)`**
    * **İşlevi:** Toplu analiz veya tek profil kural bazlı analiz seçim penceresini başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
      * `profiles`: Toplu analiz veya seçim penceresinde işlenecek profil sözlükleri listesi.
      * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.
      * `on_start_callback`: Toplu yedekleme penceresinde `Başlat` tıklandığında seçili profillerle çağrılacak fonksiyon.
      * `refresh_devices_fn`: Bağlı cihaz listesini güncelleyen geri çağırım fonksiyonu.
      * `drive_check_fn`: Hedef disk sürücüsünün çevrimiçi olup olmadığını kontrol eden çağrılabilir fonksiyon.
      * `single_profile_mode`: Toplu analiz akışının tek profil moduyla mı başlatıldığını belirten bayrak (`bool`).

  * **`_build_ui(self)`**
    * **İşlevi:** Başlık, üst kontrol çubuğu, hiyerarşik profil/kural ağacı, bekleme seçeneği ve alt aksiyon çubuğunu oluşturur.

  * **`_format_rule_source_path(rule)`**
    * **İşlevi:** Kuralın kaynak klasör yolunu tablo sütunu için okunabilir biçimde döndürür.
    * **Parametreler:**
      * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

  * **`_format_rule_target_path(rule)`**
    * **İşlevi:** Kuralın hedef klasör yolunu tablo sütunu için okunabilir biçimde döndürür.
    * **Parametreler:**
      * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

  * **`_format_profile_target_devices(self, rules)`**
    * **İşlevi:** Profil kurallarının hedef sürücülerini bağlı cihaz listesiyle eşleştirerek hedef cihaz özetini döndürür.
    * **Parametreler:**
      * `rules`: Profilin içerdiği yedekleme kuralları listesi.

  * **`_capture_expanded_states(self)`**
    * **İşlevi:** Yeniden doldurma öncesinde her profilin ağaçta açık/kapalı durumunu saklar.

  * **`_compute_profile_visual_state(self, pname)`**
    * **İşlevi:** Bir profilin seçili hazır kural sayısına göre (any_checked, icon_key, sel_cnt, ready_cnt) döndürür.
    * **Parametreler:**
      * `pname`: Görsel durumu hesaplanacak veya satırı güncellenecek profilin adı.

  * **`_update_profile_row_visual(self, pname)`**
    * **İşlevi:** Profil satırının üç durumlu ikonunu, _checked_map değerini ve kural sayacını günceller.
    * **Parametreler:**
      * `pname`: Görsel durumu hesaplanacak veya satırı güncellenecek profilin adı.

  * **`_evaluate_and_populate(self, use_saved_selection, preserve_focus_name)`**
    * **İşlevi:** Tüm profil ve kurallar için canlı hazırlık durumunu hesaplar ve hiyerarşik ağacı doldurur.
    * **Parametreler:**
      * `use_saved_selection`: Pencere açılışında veritabanındaki kayıtlı profil/kural seçimlerinin geri yüklenip yüklenmeyeceğini belirler (`bool`).
      * `preserve_focus_name`: Tablo yenilendikten sonra odağın korunacağı profil adı.

  * **`_refresh_footer_state(self)`**
    * **İşlevi:** Alt durum özetini (seçili profil ve kural sayısı) ve Başla düğmesinin aktiflik/metin durumunu günceller.

  * **`toggle_profile_check(self, profile_name)`**
    * **İşlevi:** Hazır statüdeki bir profilin altındaki tüm hazır kuralları topluca işaretler veya kaldırır.
    * **Parametreler:**
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.

  * **`toggle_rule_check(self, profile_name, rule_key)`**
    * **İşlevi:** Hazır statüdeki tek bir kuralın seçim işaretini değiştirir ve üst profilin üç durumlu ikonunu günceller.
    * **Parametreler:**
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
      * `rule_key`: Toplu seçimde kuralı tekil olarak tanımlayan kararlı kural anahtarı.

  * **`toggle_expand_all(self)`**
    * **İşlevi:** Tüm profil satırlarını ağaçta topluca genişletir veya daraltır.

  * **`_on_tree_click(self, event)`**
    * **İşlevi:** Ağaç okuna basılmadıysa satırın profil veya kural onay kutusunu tersine çevirir.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_tree_double_click(self, event)`**
    * **İşlevi:** Satıra çift tıklandığında (hazırsa) ilgili profil veya kuralın işaretini tersine çevirir.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_tree_space(self, _event)`**
    * **İşlevi:** Space tuşuyla odaktaki hazır profil veya kuralın işaret durumunu değiştirir.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`set_all_ready(self, state)`**
    * **İşlevi:** Yalnızca HAZIR statüdeki tüm profil ve kuralları topluca işaretler veya tüm işaretleri temizler.
    * **Parametreler:**
      * `state`: Tüm hazır profillere uygulanacak toplu seçim durumu (`True` seç, `False` kaldır).

  * **`move_selected_row(self, delta)`**
    * **İşlevi:** Seçili profili (veya seçili kuralın ait olduğu profili) sırada bir basamak yukarı (-1) veya aşağı (+1) taşır.
    * **Parametreler:**
      * `delta`: Seçili profil satırının listede taşınacağı yön (`-1` yukarı, `+1` aşağı).

  * **`refresh_readiness(self)`**
    * **İşlevi:** Bağlı cihaz listesini isteğe bağlı yenileyip tüm profil ve kuralların hazırlık statüsünü yeniden denetler.

  * **`get_selected_rules_by_profile(self)`**
    * **İşlevi:** Tablo sırasına göre her profil için işaretli ve HAZIR olan kural anahtarlarını sözlük olarak döndürür.

  * **`get_selected_ready_profiles(self)`**
    * **İşlevi:** Tablo sırasına göre yalnızca işaretli ve HAZIR kurallarını içeren profil sözlüklerini döndürür.

  * **`on_start_clicked(self)`**
    * **İşlevi:** Son an kural/cihaz/disk hazırlık denetimini yapıp tercihleri kaydeder ve toplu analiz geri-çağırımını tetikler.

---

### [ib_batch_summary_dialog.py](ib_batch_summary_dialog.py)

**Modül Tanımı:** Toplu analiz tamamlandığında profil ve kural bazlı özet tablosunu gösteren pencere (BatchAnalysisSummaryDialog).

#### `BatchAnalysisSummaryDialog` (Sınıf)

Toplu analiz tamamlandığında her profil için yeni, güncellenen, atlanan, filtrelenen ve silinen sayılarını tablo halinde gösteren özet penceresi.

  * **`__init__(self, parent, batch_summary)`**
    * **İşlevi:** Toplu analiz sonuç özet penceresini profil ve kural bazlı istatistik ağacıyla açar.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `batch_summary`: Birden fazla profilin analiz sonuçlarını birleştiren toplu özet sözlüğü.

  * **`build_rule_summary_rows(entry)`**
    * **İşlevi:** Bir profil özet girdisindeki görev, atlanan ve filtrelenen öğelerden kural bazlı istatistik listesi üretir.
    * **Parametreler:**
      * `entry`: Gezinme geçmişi, sürüm karşılaştırması veya rapor özetine ait tekil kayıt sözlüğü.

  * **`_build_ui(self)`**
    * **İşlevi:** Üst bilgi başlığını, genişlet/daralt düğmesini, profil+kural istatistik ağacını ve alt kapatma çubuğunu oluşturur.

  * **`toggle_expand_all(self)`**
    * **İşlevi:** Tüm profil satırlarının altındaki kural detaylarını topluca genişletir veya daraltır.

  * **`_populate_rows(self)`**
    * **İşlevi:** Her analiz edilen profilin satırını, altında kural detay satırlarını ve en alta genel TOPLAM satırını yazar.

---

### [ib_copy_batch_mixin.py](ib_copy_batch_mixin.py)

**Modül Tanımı:** CopyProgressDialog için tek pencerede kesintisiz Toplu Yedekleme (Batch Mode) Mixin'i ve Toplu Özet penceresi.

#### `BatchCopySummaryDialog` (Sınıf)

Toplu yedekleme sürecindeki tüm profillerin durum, kopyalanan/hatalı dosya, boyut ve süre özetini tablo halinde gösterir.

---

  * **`__init__(self, parent, results)`**
    * **İşlevi:** Toplu yedekleme sonuç özet penceresini başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `results`: Toplu kopyalama tamamlandıktan sonra her profil için oluşan sonuç özetleri listesi.

  * **`_build_ui(self)`**
    * **İşlevi:** Başlık, özet tablo ve alt kapatma çubuğunu oluşturur.

  * **`_populate_rows(self)`**
    * **İşlevi:** Tüm profil sonuçlarını ve en alta TOPLAM satırını yazar.

#### `CopyBatchMixin` (Sınıf)

CopyProgressDialog penceresine çoklu profil kuyruğu, üst Toplu Şerit ve Sonraki/Bitti/Kapat durum makinesini kazandırır.

  * **`_init_batch_state(self, batch_config)`**
    * **İşlevi:** batch_config verilmişse toplu yedekleme kuyruk durum değişkenlerini ve ana pencere kapatma korumasını başlatır.
    * **Parametreler:**
      * `batch_config`: Toplu yedekleme kuyruğu ve profil geçiş davranışını tanımlayan yapılandırma sözlüğü.

  * **`_acquire_batch_bg_op(self)`**
    * **İşlevi:** Toplu yedekleme sürerken ana pencerenin yanlışlıkla kapatılmasını önlemek için _active_bg_ops sayacını artırır.

  * **`_release_batch_bg_op(self)`**
    * **İşlevi:** Toplu yedekleme bittiğinde veya pencere kapandığında _active_bg_ops sayacını güvenli biçimde geri azaltır.

  * **`_on_batch_dialog_destroy(self, event)`**
    * **İşlevi:** Pencere yok edilirken bekleyen zamanlayıcıyı ve _active_bg_ops kilidini temizler.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_build_batch_banner(self)`**
    * **İşlevi:** Yalnızca toplu modda pencerenin en üstünde aktif profil, özet düğmesi ve genel kuyruk ilerleme şeridini oluşturur.

  * **`get_all_batch_summary_results(self)`**
    * **İşlevi:** Atlanan/güncel profiller, tamamlananlar ve henüz bekleyen profillerin birleşik sonuç listesini döndürür.

  * **`open_batch_copy_summary_dialog(self)`**
    * **İşlevi:** Toplu yedekleme sonuç özeti penceresini açar.

  * **`_update_batch_banner(self)`**
    * **İşlevi:** Aktif profil sırası, pencere başlığı, kuyruk ilerleme çubuğu ve özet sayaçlarını günceller.

  * **`_configure_batch_primary_button_running(self)`**
    * **İşlevi:** Toplu modda aktif profil çalışırken sağ alt aksiyon düğmesini pasif duruma getirir.

  * **`_handle_batch_cancel_request(self)`**
    * **İşlevi:** Toplu modda İptal Et tıklandığında yalnızca aktif profili atlama veya tüm kuyruğu durdurma seçeneği sunar.

  * **`_handle_batch_window_close(self)`**
    * **İşlevi:** Toplu modda pencere çarpı (X) ile kapatılmak istendiğinde bekleyen profiller için onay ister.

  * **`_on_batch_primary_action(self)`**
    * **İşlevi:** Toplu moddaki sağ alt aksiyon düğmesine (Sonraki / Bitti / Kapat) tıklandığında ilgili geçişi yürütür.

  * **`_finalize_all_batch_done(self)`**
    * **İşlevi:** Toplu kuyruk tamamen bittiğinde (veya tümü iptal edildiğinde) son düğmeyi, özeti ve ana ekranı günceller.

  * **`_handle_batch_profile_finished(self, final_status, error_msg)`**
    * **İşlevi:** Toplu modda bir profil tamamlandığında sonucu kaydeder ve beklemeli/otomatik geçişi uygular.
    * **Parametreler:**
      * `final_status`: Toplu oturumdaki tekil profilin bitiş durumu (`"SUCCESS"`, `"FAILED"`, `"CANCELLED"`).
      * `error_msg`: İşlem başarısız olduğunda veya hata oluştuğunda iletilen hata açıklaması.

  * **`advance_to_next_batch_profile(self)`**
    * **İşlevi:** Kuyruktaki bir sonraki profile geçer, tablo/sayaç/açıklama durumunu sıfırlar ve kopyalamayı başlatır.

---

### [ib_copy_dialog.py](ib_copy_dialog.py)

**Modül Tanımı:** Analiz aşamasında tespit edilen dosyaları hedef klasörlere kopyalarken canlı ilerleme çubuğu, kopyalanan dosya tablosu, toplam sayı ve boyut sayaçları ile Duraklat/İptal kontrollerini sunan pencere modülüdür.

#### `CopyProgressDialog` (Sınıf)

Analizde tespit edilen dosyaları canlı ilerleme, toplam sayı/boyut sayaçları ve Duraklat/İptal desteğiyle kopyalayan penceredir.

  * **`__init__(self, parent, db, current_device, analysis_summary, session_type, profile_name, profile_options, batch_config)`**
    * **İşlevi:** Kopyalama ilerleme penceresini (tekil veya toplu modda) başlatır ve kopyalama iş parçacığını tetikler.
    * **Parametreler:**
      * `parent`: Ana uygulama penceresi referansı.
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `current_device`: Yedeklemenin yapılacağı kaynak cihaz sözlüğü.
      * `analysis_summary`: Analiz motorundan dönen kopyalama görevleri ve toplam istatistik özeti sözlüğü.
      * `session_type`: Oturum türü (`MANUAL` veya `PROFILE`).
      * `profile_name`: Profil tabanlı oturumlarda aktif profil adı.
      * `profile_options`: Profilin versiyonlama ve yeniden deneme seçeneklerini içeren sözlük.
      * `batch_config`: Toplu yedekleme kuyruğu ve profil geçiş davranışını tanımlayan yapılandırma sözlüğü.

  * **`cancel_requested(self, value)`**
    * **İşlevi:** İş parçacığı güvenli iptal bayrağının (threading.Event) durumunu okur veya günceller.
    * **Parametreler:**
      * `value`: İptal bayrağına atanacak mantıksal durum (`True` iptal ister, `False` temizler).

  * **`build_ui(self)`**
    * **İşlevi:** Kopyalama penceresinin sayaç kartlarını, ilerleme çubuğunu, canlı listeyi ve kontrol butonlarını oluşturur.

  * **`toggle_pause(self)`**
    * **İşlevi:** Kopyalama işlemini duraklatır veya kaldığı yerden devam ettirir.

  * **`request_cancel(self)`**
    * **İşlevi:** Kopyalama işlemini güvenli şekilde iptal etmek için işaretler.

  * **`on_window_close(self)`**
    * **İşlevi:** Pencere çarpı tuşuyla kapatılmak istendiğinde çalışır.

  * **`start_copy_process(self)`**
    * **İşlevi:** Veritabanında yedekleme oturumu açar ve arka plan kopyalama iş parçacığını başlatır.

  * **`_resolve_local_source_dir(self, src_parts, get_shell, local_dir_cache)`**
    * **İşlevi:** Yerel/USB disk görevleri için kaynak klasörün gerçek dosya sistemi yolunu döndürür; MTP ise None döner.
    * **Parametreler:**
      * `src_parts`: Kaynak dosyayı içeren klasörün cihaz kökünden itibaren yol parçaları listesi.
      * `get_shell`: İş parçacığına özgü Windows Shell COM nesnesini döndüren çağrılabilir fonksiyon.
      * `local_dir_cache`: Çözümlenmiş yerel kaynak klasör yollarını önbellekte tutan sözlük.

  * **`copy_worker_thread(self)`**
    * **İşlevi:** Arka planda dosyaları yerel diskte shutil.copy2 ile, MTP kaynağında ise COM/Shell üzerinden kopyalar.

  * **`_schedule_ui_drain(self)`**
    * **İşlevi:** Kopyalama kuyruğundaki arayüz güncellemelerini 60 ms aralıklarla toplu işler.

  * **`_drain_ui_queue(self, max_items, drain_all)`**
    * **İşlevi:** Arka plan kopyalama kuyruğundan gelen durum ve satır kayıtlarını arayüze topluca yansıtır.
    * **Parametreler:**
      * `max_items`: Otomatik tamamlama listesinde veya tek seferlik UI kuyruk boşaltımında işlenecek üst sınır (`int`).
      * `drain_all`: Kuyruktaki tüm bekleyen UI güncellemelerinin tek seferde boşaltılıp boşaltılmayacağını belirler (`bool`).

  * **`_finalize_action_buttons(self)`**
    * **İşlevi:** İşlem sonlandığında Duraklat/İptal Et butonlarını griye çevirir ve yalnızca Kapat butonunu aktif yeşil bırakır.

  * **`on_copy_all_finished(self, final_status)`**
    * **İşlevi:** Tüm kopyalama işlemi tamamlandığında arayüzü günceller ve hedef klasörü Windows Gezgini'nde açar.
    * **Parametreler:**
      * `final_status`: İşlemin bitiş durumu (`'COMPLETED'` veya `'CANCELLED'`).

  * **`on_copy_fatal_error(self, err_text)`**
    * **İşlevi:** Beklenmeyen genel bir hata oluştuğunda kullanıcıyı bilgilendirir.
    * **Parametreler:**
      * `err_text`: Oluşan kritik hatanın açıklama metni.

  * **`open_session_notes_dialog(self)`**
    * **İşlevi:** Aktif yedekleme oturumu için MD Editör üzerinden açıklama hazırlama/görüntüleme penceresini açar.

  * **`open_target_in_explorer(self)`**
    * **İşlevi:** Kopyalama yapılan hedef klasörü (veya klasörleri) Windows Gezgini'nde açar.

---

### [ib_phone_picker_dialog.py](ib_phone_picker_dialog.py)

**Modül Tanımı:** Bağlı MTP telefon cihazından doğrudan kaynak klasör seçmek için kullanılan diyalog modülüdür.

#### `PhoneFolderPickerDialog` (Sınıf)

Bağlı mobil cihazın klasör ağacından kaynak klasör seçmek için kullanılan yardımcı penceredir.

  * **`__init__(self, parent, app_ref, on_select_callback, mtp_device)`**
    * **İşlevi:** Klasör seçici penceresini başlatır ve doğrudan bağlı MTP cihazının klasör ağacını yükler.
    * **Parametreler:**
      * `parent`: Bu pencereyi açan üst pencere nesnesi.
      * `app_ref`: Ana `MobileFileExplorer` uygulama referansı.
      * `on_select_callback`: Klasör seçildiğinde yol dizisini alacak geri bildirim fonksiyonu.
      * `mtp_device`: Seçili MTP cihaz bilgilerini içeren sözlük (opsiyonel).

  * **`build_ui(self)`**
    * **İşlevi:** Pencere bileşenlerini oluşturur.

  * **`populate_initial_tree(self)`**
    * **İşlevi:** Ana ekrandan bağımsız olarak bağlı MTP cihazının kök klasörlerini doğrudan yükler.

  * **`get_node_path_parts(self, item_id)`**
    * **İşlevi:** Seçili ağaç düğümünden tam klasör yolu listesini oluşturur.
    * **Parametreler:**
      * `item_id`: Yolu hesaplanacak ağaç düğümü kimliği.

  * **`on_node_expand(self, event)`**
    * **İşlevi:** Alt klasör genişletildiğinde dummy düğüm varsa gerçek alt klasörleri yükler.
    * **Parametreler:**
      * `event`: Ağaç açılma olayını temsil eden Tkinter olay nesnesi.

  * **`load_picker_subfolders(self, folder_obj, parent_id)`**
    * **İşlevi:** COM klasörünün alt klasörlerini seçici ağaca yükler.
    * **Parametreler:**
      * `folder_obj`: Alt klasörleri okunacak COM klasör nesnesi.
      * `parent_id`: Eklenecek üst düğüm kimliği.

  * **`confirm_selection(self)`**
    * **İşlevi:** Seçilen klasör yolunu geri bildirim fonksiyonuna gönderir ve pencereyi kapatır.

---

### [ib_profile_dialog.py](ib_profile_dialog.py)

**Modül Tanımı:** Çoklu Kaynak-Hedef ve Include/Exclude maske kurallarına sahip yedekleme profillerini tanımlamak ve düzenlemek için kullanılan diyalog pencerelerini içeren modüldür.

#### `ProfileDialog` (Sınıf)

Yedekleme profillerini ve çoklu Kaynak-Hedef + Maske kurallarını oluşturma/düzenleme penceresidir.

  * **`__init__(self, parent, db, existing_profile, initial_source_parts, initial_target_dir, on_saved_callback, initial_include_mask, initial_include_subfolders, initial_rules)`**
    * **İşlevi:** Profil yönetim penceresini başlatır.
    * **Parametreler:**
      * `parent`: Ana uygulama penceresi referansı.
      * `db`: `BackupDatabase` veritabanı nesnesi.
      * `existing_profile`: Düzenleme modunda açıldıysa mevcut profilin veri sözlüğü.
      * `initial_source_parts`: Varsayılan olarak doldurulacak telefon kaynak klasör dizisi.
      * `initial_target_dir`: Varsayılan olarak doldurulacak bilgisayar hedef dizin yolu.
      * `on_saved_callback`: Profil kaydedildiğinde çağrılacak geri bildirim fonksiyonu.
      * `initial_include_mask`: Kural formundaki 'Kopyalanacak' maske alanına ön dolum yapılacak başlangıç maskesi.
      * `initial_include_subfolders`: Formdaki 'Alt Klasörler' onay kutusunun başlangıç değeri.
      * `initial_rules`: Çoklu klasör seçimi sonrası profil listesine otomatik eklenecek hazır kural sözlükleri listesi.

  * **`build_ui(self)`**
    * **İşlevi:** Profil düzenleme penceresinin tüm arayüz bileşenlerini oluşturur.

  * **`populate_device_combo(self)`**
    * **İşlevi:** Ana ekrandaki cihaz listesini ve varsa profilin kayıtlı cihazını açılır listeye doldurur.

  * **`extract_selected_device_info(self)`**
    * **İşlevi:** Cihaz ComboBox'ında seçili olan etiketten (device_name, device_type) çiftini döndürür.

  * **`_auto_suggest_rule_name_if_empty(self, source_path)`**
    * **İşlevi:** Kural adı kutusu boşsa seçilen kaynak klasörün son adından benzersiz bir varsayılan ad önerir.
    * **Parametreler:**
      * `source_path`: Kural adı üretilecek veya farkı hesaplanacak kaynak dosya/klasör yolu.

  * **`set_source_path_parts(self, path_parts)`**
    * **İşlevi:** Kaynak klasör giriş kutusuna klasör yolu dizisini yazar.
    * **Parametreler:**
      * `path_parts`: Telefon klasör yolunu oluşturan dizin adları listesi.

  * **`browse_source_folder(self)`**
    * **İşlevi:** Bilgisayardaki yerel disk veya USB bellekten kaynak klasör seçme penceresini açar.

  * **`open_phone_folder_picker(self)`**
    * **İşlevi:** Kaynak Cihaz kutusunda seçili olan MTP telefon cihazından klasör seçme penceresini açar.

  * **`browse_target_folder(self)`**
    * **İşlevi:** Bilgisayardan hedef klasör seçme penceresini açar.

  * **`read_rule_from_inputs(self, require_name, exclude_index)`**
    * **İşlevi:** Formdaki giriş kutularını doğrulayarak (zorunlu ve benzersiz kural adı dahil) kural sözlüğü döndürür.
    * **Parametreler:**
      * `require_name`: Kural adı boş bırakıldığında doğrulama hatası verilip verilmeyeceğini belirler (`bool`).
      * `exclude_index`: Çakışma kontrolünde hariç tutulacak mevcut kuralın listedeki indeksi (`int`).

  * **`add_rule_to_list(self)`**
    * **İşlevi:** Formdaki bilgileri yeni bir kural olarak tabloya ekler.

  * **`update_selected_rule(self)`**
    * **İşlevi:** Tabloda seçili olan kuralı formdaki yeni bilgilerle günceller.

  * **`delete_selected_rule(self)`**
    * **İşlevi:** Tabloda seçili olan kuralı listeden kaldırır.

  * **`_refresh_placeholders(self)`**
    * **İşlevi:** Boş olan giriş kutularında placeholder metinlerini görünür hale getirir.

  * **`clear_rule_inputs(self)`**
    * **İşlevi:** Kural giriş kutularını varsayılan değerlere sıfırlar.

  * **`refresh_rules_table(self)`**
    * **İşlevi:** Profildeki kurallar tablosunu yeniden doldurur.

  * **`on_rule_row_selected(self, event)`**
    * **İşlevi:** Tablodan bir kural seçildiğinde bilgileri düzenleme kutularına doldurur.
    * **Parametreler:**
      * `event`: Tablo satır seçimi olay nesnesi.

  * **`collect_profile_options(self)`**
    * **İşlevi:** Profil seçenekleri sözlüğünü döndürür.

  * **`_form_matches_any_rule(self)`**
    * **İşlevi:** Form kutularındaki değerlerin mevcut kurallardan biriyle birebir eşleşip eşleşmediğini döndürür.

  * **`save_profile_and_close(self)`**
    * **İşlevi:** Profili ve kurallarını SQLite veritabanına kaydeder ve pencereyi kapatır.

---

### [ib_profile_extra_tabs.py](ib_profile_extra_tabs.py)

**Modül Tanımı:** ib_profile_extra_tabs.py modülü işlevsel görevleri yerine getirir.

#### `ProfileExtraTabsMixin` (Sınıf)

Profil penceresinin Dinamik Hedef, Versiyonlama sekmelerini ve Profil Kopyalama diyalogunu yöneten Mixin.

---

  * **`_build_templates_tab(self, parent)`**
    * **İşlevi:** 3. Sekme: Dinamik Hedef Şablonu, Çok Satırlı Python Editörü, Canlı Önizleme ve Yardım.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_build_versioning_tab(self, parent)`**
    * **İşlevi:** 4. Sekme: Profil Bazlı Dosya Versiyonlama ve Saklama Politikası (Retention Policy) ayarlarını oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_insert_template_token(self, token)`**
    * **İşlevi:** Seçili şablon token'ını şablon giriş kutusunun sonuna ekler.
    * **Parametreler:**
      * `token`: Hedef şablon giriş alanına imleç konumundan eklenecek değişken etiketi (örn. `"{YYYY}"`).

  * **`_on_template_inputs_changed(self)`**
    * **İşlevi:** Şablon modu veya metni değiştiğinde önizlemeyi ve form durumunu günceller.

  * **`_update_template_preview(self)`**
    * **İşlevi:** Örnek dosya üzerinden dinamik hedef klasör canlı önizlemesini günceller.

  * **`open_python_rule_editor(self)`**
    * **İşlevi:** Çok satırlı Python kural editörünü ve canlı test penceresini açar.

  * **`open_template_help_dialog(self)`**
    * **İşlevi:** Dinamik değişkenler ve Python kuralı yardım penceresini açar.

  * **`open_clone_profile_dialog(self)`**
    * **İşlevi:** Mevcut profili yeni bir ad ve yeni hedef kök klasörle kopyalayıp kaydeder.

---

### [ib_profile_tabs.py](ib_profile_tabs.py)

**Modül Tanımı:** ib_profile_tabs.py modülü işlevsel görevleri yerine getirir.

#### `ProfileTabsMixin` (Sınıf)

Profil penceresinin 3 sekmeli arayüz iskeletini, kural aktif/pasif, test ve profil kopyalama işlevlerini yöneten Mixin.

  * **`_build_profile_tabs(self)`**
    * **İşlevi:** 3 sekmeli CTkTabview yapısını oluşturur ve ilgili sekmeleri doldurur.

  * **`_build_rules_tab(self, parent)`**
    * **İşlevi:** 1. Sekme: Kaynak-Hedef kural formu ve kurallar tablosunu oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_build_filters_tab(self, parent)`**
    * **İşlevi:** 2. Sekme: Gelişmiş Boyut, Tarih/Yaş ve Gizli/Nokta Klasör filtrelerini oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`toggle_selected_rule_active(self)`**
    * **İşlevi:** Tabloda seçili kuralın aktif/pasif durumunu tek tıkla tersine çevirir.

  * **`open_rule_test_dialog(self)`**
    * **İşlevi:** Formdaki veya seçili kuraldaki maskeyi kaynak klasörde örnek dosyalarla test eder.

  * **`_update_mask_list_buttons(self)`**
    * **İşlevi:** Kopyalanacak ve Hariç Tutulan liste butonlarının öğe sayısını ve vurgusunu günceller.

  * **`open_mask_list_editor(self, target_kind)`**
    * **İşlevi:** Kopyalanacak veya Hariç Tutulan maske için satır satır liste yönetim penceresini açar.
    * **Parametreler:**
      * `target_kind`: Düzenlenecek maske hedefini belirleyen tür ('include' veya 'exclude').

  * **`_on_rules_tree_double_click(self, event)`**
    * **İşlevi:** Kurallar tablosunda Kopyalanacak (#5) veya Hariç Tutulacak (#6) hücresine çift tıkta liste düzenleyiciyi açar.
    * **Parametreler:**
      * `event`: Tkinter çift tıklama fare olayı nesnesi.

  * **`_match_device_combo_to_path(self, path_str)`**
    * **İşlevi:** Verilen yerel klasör yolunun sürücü harfi device_combo'da varsa o cihazı seçer.
    * **Parametreler:**
      * `path_str`: Sürücü harfi çözümlenecek yerel klasör yolu metni.

  * **`_generate_unique_rule_name(self, source_path, exclude_index)`**
    * **İşlevi:** Kaynak yoldan profil kuralları arasında benzersiz bir varsayılan kural adı üretir.
    * **Parametreler:**
      * `source_path`: Varsayılan ad türetilecek kaynak klasör yolu veya parça listesi.
      * `exclude_index`: Güncelleme sırasında ad çakışması kontrolünden hariç tutulacak mevcut kural indeksi.

  * **`_append_initial_rules(self, initial_rules)`**
    * **İşlevi:** Çoklu klasör seçiminden gelen hazır kuralları profil listesine ekler ve ilkini formda seçer.
    * **Parametreler:**
      * `initial_rules`: Profile eklenecek ön hazırlanmış kural sözlükleri listesi.

---

### [ib_profile_usb_mixin.py](ib_profile_usb_mixin.py)

**Modül Tanımı:** Profil düzenleme penceresinde kaynak/hedef USB otomatik yakalama, rozet güncelleme ve güvenlik kontrolleri Mixin'i.

#### `ProfileUsbMixin` (Sınıf)

ProfileDialog için kural formundaki kaynak/hedef USB donanım kimliği yönetimi ve uyarı kontrolleri.

  * **`_init_usb_form_state(self)`**
    * **İşlevi:** Kural formunun aktif kaynak/hedef USB bağlama listelerini ve çoklu USB modunu başlatır.

  * **`_get_side_bindings(self, side)`**
    * **İşlevi:** Belirtilen taraf ('source' veya 'target') için aktif form USB bağlama listesini döndürür.
    * **Parametreler:**
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).

  * **`_set_side_bindings(self, side, bindings)`**
    * **İşlevi:** Belirtilen taraf ('source' veya 'target') için form USB bağlama listesini günceller.
    * **Parametreler:**
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).
      * `bindings`: USB bağlama kurallarını veya kaynak/hedef eşleştirmelerini tutan sözlük/liste.

  * **`_auto_capture_usb_for_path(self, side, path_str)`**
    * **İşlevi:** Seçilen kaynak/hedef klasör bir USB sürücüdeyse donanım kimliğini otomatik yakalayıp forma bağlar.
    * **Parametreler:**
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).
      * `path_str`: USB kimliği çözümlenecek veya SHA-256 özeti hesaplanacak dosya/klasör yolu.

  * **`bind_current_side_usb_now(self, side)`**
    * **İşlevi:** Eski/bağlanmamış bir USB kuralında giriş kutusundaki sürücüyü tek tıkla donanım kimliğine bağlar.
    * **Parametreler:**
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).

  * **`open_usb_binding_manager(self, side)`**
    * **İşlevi:** Kaynak veya hedef tarafı için çoklu USB tanıtma ve yönetim penceresini (UsbBindingDialog) açar.
    * **Parametreler:**
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).

  * **`_refresh_usb_form_badges(self)`**
    * **İşlevi:** Kaynak ve hedef satırlarının altındaki kompakt USB kimlik şeritlerini güncel durumla yeniler.

  * **`_load_rule_usb_into_form(self, rule)`**
    * **İşlevi:** Tablodan seçilen kuralın USB bağlamalarını form durumuna yükler ve rozetleri yeniler.
    * **Parametreler:**
      * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

  * **`_attach_form_usb_fields_to_rule(self, rule_dict)`**
    * **İşlevi:** read_rule_from_inputs ile üretilen kural sözlüğüne kaynak/hedef USB bağlamalarını ve göreli yolları ekler.
    * **Parametreler:**
      * `rule_dict`: Formdaki USB bağlama alanlarının ekleneceği hedef kural sözlüğü.

  * **`_format_rule_usb_badge(rule)`**
    * **İşlevi:** Kurallar tablosundaki USB sütunu için kompakt kilit/adet rozet metni döndürür.
    * **Parametreler:**
      * `rule`: Değerlendirilecek veya görüntülenecek yedekleme kuralı sözlüğü.

  * **`_resolve_profile_device_usb_key(self, dev_name, dev_type)`**
    * **İşlevi:** Seçili profil cihazı bir USB ise bağlı cihaz listesinden veya mevcut profilden device_usb_key döndürür.
    * **Parametreler:**
      * `dev_name`: Profilde tanımlı kaynak cihazın görünen adı.
      * `dev_type`: Cihaz türü (`"MTP"`, `"USB"` veya `"DISK"`).

  * **`_template_separates_by_usb(options)`**
    * **İşlevi:** Dinamik hedef şablonunda veya Python kuralında USB ayrımı ({USB_NAME}/{USB_SERIAL}) kullanılıp kullanılmadığını döndürür.
    * **Parametreler:**
      * `options`: Profilin versiyonlama, USB ayrımı ve yeniden deneme tercihlerini içeren sözlük.

  * **`_confirm_multi_source_usb_deleted_risk(self, profile_options)`**
    * **İşlevi:** Çoklu kaynak USB + Silinen Dosya Koruması birlikte kullanılıyor ve USB şablon ayrımı yoksa kullanıcıdan onay alır.
    * **Parametreler:**
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.

---

### [ib_profile_validators.py](ib_profile_validators.py)

**Modül Tanımı:** Profil düzenleme penceresi için kural doğrulama, buton aktiflik/renk durumu ve kaydedilmemiş değişiklik kontrollerini içeren yardımcı mixin modülüdür.

#### `ProfileValidationMixin` (Sınıf)

Profil düzenleme penceresi için kural doğrulama, buton durumu ve kaydedilmemiş değişiklik kontrolleridir.

  * **`_normalize_rule_for_compare(rule)`**
    * **İşlevi:** Kural sözlüğünü değişiklik karşılaştırması için standart demete dönüştürür.
    * **Parametreler:**
      * `rule`: Karşılaştırılacak kural sözlüğü.

  * **`_capture_initial_state(self)`**
    * **İşlevi:** Pencere ilk açıldığında kaydedilmemiş değişiklik kontrolü için başlangıç durumunu saklar.

  * **`_is_selected_rule_modified(self)`**
    * **İşlevi:** Tabloda seçili kuralın form alanlarında değiştirilmiş olup olmadığını döndürür.

  * **`_has_unsaved_changes(self)`**
    * **İşlevi:** Profil adı, kurallar veya seçili kural formunda kaydedilmemiş değişiklik olup olmadığını kontrol eder.

  * **`validate_profile_before_save(self)`**
    * **İşlevi:** Kaydetmeden önce sayısal, tarih, maske ve şablon alanlarını doğrular; hata varsa açıklayıcı mesaj döndürür.

  * **`_uses_profile_name_in_template(options)`**
    * **İşlevi:** Profilin dinamik hedef şablonunda {PROFILE} veya Python kuralında profile değişkeni kullanılıp kullanılmadığını döndürür.
    * **Parametreler:**
      * `options`: Profilin versiyonlama, USB ayrımı ve yeniden deneme tercihlerini içeren sözlük.

  * **`_confirm_profile_rename_if_needed(self, new_name, options)`**
    * **İşlevi:** Mevcut profilin adı değiştiriliyorsa veri aktarımı ve şablon/CLI etkileri hakkında kullanıcıdan onay alır.
    * **Parametreler:**
      * `new_name`: Yeniden adlandırılan profil için girilen yeni ad.
      * `options`: Profilin versiyonlama, USB ayrımı ve yeniden deneme tercihlerini içeren sözlük.

  * **`on_cancel_close(self)`**
    * **İşlevi:** Kaydedilmemiş değişiklik varsa onay aldıktan sonra pencereyi kapatır.

  * **`_is_source_path_valid_for_test(src_text, dev_type)`**
    * **İşlevi:** Kaynak klasör yolunun test için geçerli olup olmadığını (yerelde varlık, MTP'de geçerli yol) döndürür.
    * **Parametreler:**
      * `src_text`: Kural test uygunluğu için değerlendirilen ham kaynak yolu metni.
      * `dev_type`: Cihaz türü (`"MTP"`, `"USB"` veya `"DISK"`).

  * **`_is_target_path_valid_for_test(target_text)`**
    * **İşlevi:** Hedef klasör yolunun sürücüsü takılı ve geçerli Windows yol formatında olup olmadığını döndürür.
    * **Parametreler:**
      * `target_text`: Kural test uygunluğu için değerlendirilen ham hedef klasör yolu metni.

  * **`_evaluate_rule_test_readiness(cls, src_text, target_text, dev_type, inc_mask, exc_mask)`**
    * **İşlevi:** Kaynak, hedef, maske ve döngüsel yol kontrollerine göre 'Kuralı Test Et' düğmesinin aktif olabilirliğini döndürür.
    * **Parametreler:**
      * `src_text`: Kural test uygunluğu için değerlendirilen ham kaynak yolu metni.
      * `target_text`: Kural test uygunluğu için değerlendirilen ham hedef klasör yolu metni.
      * `dev_type`: Cihaz türü (`"MTP"`, `"USB"` veya `"DISK"`).
      * `inc_mask`: Kural test hazırbulunuşluk denetiminde doğrulanan dahil etme (Include) maske metni.
      * `exc_mask`: Kural test hazırbulunuşluk denetiminde doğrulanan hariç tutma (Exclude) maske metni.

  * **`_set_test_rule_btn_state(self, enabled)`**
    * **İşlevi:** 'Kuralı Test Et' düğmesinin aktif/pasif durumunu ve rengini günceller.
    * **Parametreler:**
      * `enabled`: Hedef arayüz düğmesinin etkinleştirilip etkinleştirilmeyeceğini belirten bayrak (`bool`).

  * **`_schedule_dir_existence_check(self, src_path, tgt_path, raw_src, dev_type, masks_ok)`**
    * **İşlevi:** Kaynak/hedef klasör varlığını ve Kuralı Test Et uygunluğunu UI thread'ini bloklamadan arka planda doğrular.
    * **Parametreler:**
      * `src_path`: Varlığı arka planda doğrulanacak çözümlenmiş kaynak klasör yolu.
      * `tgt_path`: Varlığı arka planda doğrulanacak çözümlenmiş hedef klasör yolu.
      * `raw_src`: Kullanıcı arayüzünde girilen ham kaynak yolu veya MTP yol metni.
      * `dev_type`: Cihaz türü (`"MTP"`, `"USB"` veya `"DISK"`).
      * `masks_ok`: Kuraldaki Include/Exclude maskelerinin sözdizimsel olarak geçerli olup olmadığını belirten bayrak (`bool`).

  * **`_is_valid_mask_text(mask_text)`**
    * **İşlevi:** Maske metninin BackupAnalyzer tarafından anlaşılabilir geçerli bir desen olup olmadığını doğrular.
    * **Parametreler:**
      * `mask_text`: Doğrulanacak Kopyalanacak/Hariç Tutulan maske metni.

  * **`_refresh_all_control_states(self)`**
    * **İşlevi:** Buton aktiflik/renk durumlarını ve giriş kutusu doğrulama renklerini günceller.

---

### [ib_python_rule_dialog.py](ib_python_rule_dialog.py)

**Modül Tanımı:** ib_python_rule_dialog.py modülü işlevsel görevleri yerine getirir.

#### `PythonRuleEditorDialog` (Sınıf)

Çok satırlı, kısıtsız Python hedef klasör kodu yazma ve örnek dosya üzerinde canlı test penceresi.

  * **`__init__(self, parent, initial_code, on_apply_callback)`**
    * **İşlevi:** Python kural editörü penceresini başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `initial_code`: Editörde başlangıçta gösterilecek Python kodu metni.
      * `on_apply_callback`: Kod uygulandığında yeni kodu alan geri çağırım fonksiyonu.

  * **`build_ui(self, initial_code)`**
    * **İşlevi:** Örnek bağlam alanlarını, çok satırlı kod editörünü ve test çıktı alanını oluşturur.
    * **Parametreler:**
      * `initial_code`: Editör kutusuna yüklenecek başlangıç Python kodu.

  * **`run_test(self)`**
    * **İşlevi:** Editördeki Python kodunu örnek dosya bağlamı üzerinde çalıştırıp sonucu gösterir.

  * **`_insert_var_at_cursor(self, var_name)`**
    * **İşlevi:** Seçili hazır değişken adını kod editöründeki imleç konumuna ekler.
    * **Parametreler:**
      * `var_name`: Kod editörüne eklenecek hazır bağlam değişkeni adı.

  * **`_setup_syntax_tags(self)`**
    * **İşlevi:** Kod editörü için VS Code Dark+ tarzı sözdizimi renklendirme etiketlerini tanımlar.

  * **`_schedule_highlight(self)`**
    * **İşlevi:** Yazma sırasında performansı korumak için 80 ms gecikmeyle renklendirmeyi tetikler.

  * **`_highlight_syntax(self)`**
    * **İşlevi:** Editördeki Python kodunu tokenize ederek yorum, metin, komut, sayı ve değişkenleri renklendirir.

  * **`on_cancel_close(self)`**
    * **İşlevi:** Kaydedilmemiş Python kural değişikliği varsa onay aldıktan sonra pencereyi kapatır.

  * **`apply_and_close(self)`**
    * **İşlevi:** Kodu doğrulayıp çağıran pencereye aktarır.

---

### [ib_row_detail_dialog.py](ib_row_detail_dialog.py)

**Modül Tanımı:** Raporlar ve Geri Dön pencerelerindeki tablolarda satıra çift tıklandığında ilgili satırın tüm sütun bilgilerini `Başlık: Değer` biçiminde gösteren ortak detay penceresi modülüdür.

#### `RowDetailDialog` (Sınıf)

Bir tablo satırındaki tüm alanları okunabilir şekilde `Başlık: Değer` biçiminde satır satır gösteren penceredir.

  * **`__init__(self, parent, pairs, title)`**
    * **İşlevi:** Satır detayı penceresini başlatır ve alan-değer çiftlerini ekrana yerleştirir.
    * **Parametreler:**
      * `parent`: Pencerenin bağlı olacağı üst modal pencere.
      * `pairs`: Görüntülenecek `(Başlık, Değer)` demetleri listesi.
      * `title`: Diyalog başlık çubuğu ve üst etiket metni.

  * **`_build_ui(self, title)`**
    * **İşlevi:** Başlık, kaydırılabilir 'Başlık: Değer' metin alanı ve kopyala/kapat butonlarını oluşturur.
    * **Parametreler:**
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.

  * **`_copy_all_to_clipboard(self)`**
    * **İşlevi:** Görüntülenen tüm `Başlık: Değer` satırlarını panoya kopyalar.

  * **`on_close(self)`**
    * **İşlevi:** Pencereyi kapatır ve varsa üst modal pencerenin odağını güvenli biçimde geri verir.

#### Bağımsız Fonksiyonlar

* **`extract_treeview_row_pairs(tree, row_id)`**
  * **İşlevi:** Verilen Treeview satırının tüm sütun başlıklarını ve hücre değerlerini `(Başlık, Değer)` listesi olarak döndürür.
  * **Parametreler:**
    * `tree`: Kaynak `ttk.Treeview` tablosu.
    * `row_id`: Okunacak satır kimliği (`iid`).

* **`show_treeview_row_details(parent_window, tree, row_id, title)`**
  * **İşlevi:** Seçili Treeview satırının tüm sütun başlık ve değerlerini detay penceresinde gösterir.
  * **Parametreler:**
    * `parent_window`: Detay penceresinin üst penceresi.
    * `tree`: Kaynak `ttk.Treeview` tablosu.
    * `row_id`: Gösterilecek satır kimliği (`iid`).
    * `title`: Açılacak pencere başlığı.

* **`bind_treeview_row_details(tree, parent_window, title)`**
  * **İşlevi:** Bir Treeview tablosunun veri satırlarına çift tıklandığında satır detay penceresini açar.
  * **Parametreler:**
    * `tree`: Çift tıklama olayı bağlanacak `ttk.Treeview` tablosu.
    * `parent_window`: Detay penceresinin üst penceresi.
    * `title`: Açılacak pencere başlığı.

---

### [ib_rule_test_dialog.py](ib_rule_test_dialog.py)

**Modül Tanımı:** ib_rule_test_dialog.py modülü işlevsel görevleri yerine getirir.

#### `RuleTestDialog` (Sınıf)

Seçili kuralın kaynak klasöründe maskeye uyan örnek dosyaları hızlıca test eden pencere.

  * **`__init__(self, parent, rule, current_device, max_samples)`**
    * **İşlevi:** Kural test penceresini başlatır ve arka plan örnek taramasını tetikler.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `rule`: Test edilecek kaynak-hedef ve maske kuralı sözlüğü.
      * `current_device`: Aktif veya seçili kaynak cihaz bilgi sözlüğü.
      * `max_samples`: İncelenecek en fazla örnek dosya sayısı.

  * **`build_ui(self)`**
    * **İşlevi:** Pencere başlığı, özet bilgisi ve örnek dosya tablosunu oluşturur.

  * **`on_close(self)`**
    * **İşlevi:** Pencere kapanırken taramayı durdurup pencereyi kapatır.

  * **`_scan_samples_worker(self)`**
    * **İşlevi:** Seçili kuralın kaynak klasöründen örnek dosyaları toplayıp maske sonucunu hesaplar.

  * **`_populate_results(self, rows, inc_count, exc_count, err_msg)`**
    * **İşlevi:** Taranan örnek sonuçları tabloya ve özet etiketine yazar.
    * **Parametreler:**
      * `rows`: Tabloya eklenecek `(durum, göreli_yol, boyut)` demetleri listesi.
      * `inc_count`: Maskeye uyan (dahil edilen) örnek dosya sayısı.
      * `exc_count`: Maske dışında kalan (hariç tutulan) örnek dosya sayısı.
      * `err_msg`: Tarama sırasında hata oluştuysa hata mesajı metni.

---

### [ib_shortcuts_dialog.py](ib_shortcuts_dialog.py)

**Modül Tanımı:** ib_shortcuts_dialog.py modülü işlevsel görevleri yerine getirir.

#### `ShortcutsDialog` (Sınıf)

Uygulamadaki tüm klavye kısayollarını ve fare etkileşimlerini listeleyen yardım penceresi.

  * **`__init__(self, parent)`**
    * **İşlevi:** Klavye kısayolları rehberi penceresini başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`build_ui(self)`**
    * **İşlevi:** Kısayol tablosunu ve kapatma butonunu oluşturur.

---

### [ib_template_help_dialog.py](ib_template_help_dialog.py)

**Modül Tanımı:** ib_template_help_dialog.py modülü işlevsel görevleri yerine getirir.

#### `TemplateHelpDialog` (Sınıf)

Dinamik klasör değişkenleri ve çok satırlı Python kodu yazımı için kapsamlı yardım penceresi.

  * **`__init__(self, parent)`**
    * **İşlevi:** Yardım penceresini oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

---

### [ib_usb_binding_dialog.py](ib_usb_binding_dialog.py)

**Modül Tanımı:** Kurala çoklu USB tanıtma/yönetme (UsbBindingDialog) ve çoklu takılı USB seçim (MultiUsbSelectDialog) pencereleri.

#### `UsbBindingDialog` (Sınıf)

Bir profil kuralının kaynak veya hedef tarafına tekil/çoklu USB donanım kimliği tanıtma ve yönetme penceresi.

  * **`__init__(self, parent, db, side, bindings, rel_path, multi_usb_mode, on_applied_callback)`**
    * **İşlevi:** USB bağlama yönetim penceresini belirtilen taraf (source/target) ve mevcut bağlamalarla başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
      * `side`: Kural tarafını belirten anahtar (`"source"` veya `"target"`).
      * `bindings`: USB bağlama kurallarını veya kaynak/hedef eşleştirmelerini tutan sözlük/liste.
      * `rel_path`: Kaynak köke göre normalleştirilecek veya şablona aktarılacak göreli dosya yolu.
      * `multi_usb_mode`: Aynı kuralda birden fazla USB kaynağı/hedefi bağlanmasına izin verilip verilmeyeceğini belirler (`bool`).
      * `on_applied_callback`: USB bağlama değişiklikleri onaylandığında çağrılacak geri bildirim fonksiyonu.

  * **`_build_ui(self)`**
    * **İşlevi:** Tanıtılmış USB tablosu, takılı USB tarama tablosu ve çoklu USB politika kontrollerini oluşturur.

  * **`refresh_connected_usbs(self, fresh)`**
    * **İşlevi:** Sistemdeki takılı USB sürücüleri tarar ve her iki tabloyu güncel durumla yeniler.
    * **Parametreler:**
      * `fresh`: Bağlı USB aygıtlarının önbellek yerine sistemden taze olarak yeniden taranıp taranmayacağını belirler (`bool`).

  * **`_refresh_tables(self)`**
    * **İşlevi:** Tanıtılmış USB ve takılı USB tablolarını son verilere göre yeniden doldurur.

  * **`add_selected_connected_usb(self)`**
    * **İşlevi:** Alt tablodan seçilen takılı USB'yi klasör yapısı kontrolüyle kuralın tanıtılmış USB listesine ekler.

  * **`rename_selected_binding(self)`**
    * **İşlevi:** Üst tabloda seçili USB için kullanıcı dostu takma ad tanımlar ve veritabanıyla senkronlar.

  * **`remove_selected_binding(self)`**
    * **İşlevi:** Üst tabloda seçili USB'yi kuralın tanıtılmış USB listesinden çıkarır.

  * **`_apply_and_close(self)`**
    * **İşlevi:** Değişiklikleri sonuç sözlüğüne yazar, geri çağırımı tetikler ve pencereyi kapatır.

#### `MultiUsbSelectDialog` (Sınıf)

Aynı kural için birden fazla tanıtılmış USB takılıyken çalışılacak USB'leri seçtiren pencere.

  * **`__init__(self, parent, rule_name, side_label, candidates)`**
    * **İşlevi:** Çoklu USB seçim penceresini aday USB listesiyle başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `rule_name`: Çoklu USB seçim penceresinde başlık/bağlam olarak gösterilen kural adı.
      * `side_label`: Çoklu USB seçim penceresinde görüntülenecek taraf etiketi (`"Kaynak"` veya `"Hedef"`).
      * `candidates`: Kullanıcı seçimine sunulan eşleşen USB cihaz kimlikleri veya aday kayıt listesi.

  * **`_confirm(self)`**
    * **İşlevi:** En az bir USB işaretli olduğunu doğrulayıp seçili usb_key listesini kaydeder.

---

### [ib_batch_actions_mixin.py](ib_batch_actions_mixin.py)

**Modül Tanımı:** Ana ekran için Toplu Analiz sağ tık menüsü, profil seçim penceresi, arka plan toplu analiz ve sonuç özeti Mixin'i.

#### `MobileExplorerBatchMixin` (Sınıf)

Ana ekrandaki Analiz Et sağ tık menüsü ve çoklu profil Toplu Analiz iş akışını yöneten Mixin sınıfı.

  * **`show_analyze_btn_context_menu(self, event)`**
    * **İşlevi:** Analiz Et düğmesine sağ tıklandığında aktif profil varsa 'Kural Bazında Analiz Yap' ve 'Toplu Analiz' menüsünü açar.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`open_rule_based_analysis_dialog(self)`**
    * **İşlevi:** Yalnızca aktif seçili profili kural detayında seçtirip analiz eden pencereyi açar.

  * **`open_batch_analysis_dialog(self)`**
    * **İşlevi:** Kayıtlı tüm profilleri listeleyen Toplu Analiz seçim penceresini açar.

  * **`start_batch_analysis(self, selected_profiles, wait_after_each, single_profile_mode)`**
    * **İşlevi:** Seçili profilleri (veya tek profil kural bazlı seçimini) arka planda sırayla analiz eden iş parçacığını başlatır.
    * **Parametreler:**
      * `selected_profiles`: Toplu analize alınacak seçili profil sözlükleri listesi.
      * `wait_after_each`: Toplu kopyalamada her profil bittiğinde kullanıcı onayı beklenip beklenmeyeceğini belirler (`bool`).
      * `single_profile_mode`: Toplu analiz akışının tek profil moduyla mı başlatıldığını belirten bayrak (`bool`).

  * **`run_batch_analysis_thread(self, selected_profiles, devices_snapshot, wait_after_each, single_profile_mode)`**
    * **İşlevi:** COM bağlamında seçili profillerin toplu/kural bazlı analizini yürütür ve sonucu ana UI iş parçacığına iletir.
    * **Parametreler:**
      * `selected_profiles`: Toplu analize alınacak seçili profil sözlükleri listesi.
      * `devices_snapshot`: Arka plan toplu analiz iş parçacığına aktarılan cihaz listesi kopyası.
      * `wait_after_each`: Toplu kopyalamada her profil bittiğinde kullanıcı onayı beklenip beklenmeyeceğini belirler (`bool`).
      * `single_profile_mode`: Toplu analiz akışının tek profil moduyla mı başlatıldığını belirten bayrak (`bool`).

  * **`_apply_batch_analysis_ui_state(self, summary)`**
    * **İşlevi:** Toplu veya kural bazlı analiz tamamlandığında Yedekle tuşu metnini ve durum çubuğunu günceller, özet penceresini açar.
    * **Parametreler:**
      * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.

  * **`open_batch_analysis_summary_dialog(self, summary)`**
    * **İşlevi:** Toplu analiz sonrası profil bazlı özet tablo penceresini açar.
    * **Parametreler:**
      * `summary`: Analiz sonuçlarını (yeni, güncellenen, atlanan, filtrelenen ve görevler) tutan özet sözlüğü.

  * **`start_batch_copy_from_analysis(self)`**
    * **İşlevi:** Toplu analiz sonucundaki işaretli görevler için 0-dosyalı profilleri atlayıp CopyProgressDialog'u toplu modda başlatır.

---

### [ib_bookmarks_bar.py](ib_bookmarks_bar.py)

**Modül Tanımı:** Sık kullanılan MTP ve disk klasörlerine tek tıkla erişim sağlayan hızlı yer imleri çubuğu bileşenidir.

#### `BookmarksBar` (Sınıf)

Sık kullanılan MTP ve disk klasörlerine tek tıkla erişim sağlayan hızlı yer imleri çubuğu.

  * **`__init__(self, master, app, **kwargs)`**
    * **İşlevi:** Yer imleri çubuğunu, hap buton alanını ve sağ tık bağlam menüsünü oluşturur.
    * **Parametreler:**
      * `master`: Çubuğun yerleştirileceği üst çerçeve.
      * `kwargs`: Üst `CTkFrame` sınıfına iletilen ek çerçeve yapılandırma parametreleri.

  * **`reload_bookmarks(self)`**
    * **İşlevi:** Veritabanından yer imlerini yeniden yükler ve çubuğu günceller.

  * **`render_bookmarks(self)`**
    * **İşlevi:** Mevcut yer imi listesini tıklanabilir hap butonlar olarak çizer.

  * **`_on_pill_press(self, event, idx)`**
    * **İşlevi:** Yer imi düğmesine basıldığında sürükleme başlangıç konumunu ve indeksini kaydeder.
    * **Parametreler:**
      * `event`: Düğmeye basma koordinatlarını (`x_root`) taşıyan Tkinter fare olayı nesnesi.
      * `idx`: Sürüklenmeye başlanan yer imi hap düğmesinin liste indeksi.

  * **`_on_pill_motion(self, event)`**
    * **İşlevi:** Fare sürüklendikçe imlecin üzerindeki yer imi düğmesinin sırasını canlı olarak kaydırır.
    * **Parametreler:**
      * `event`: Güncel yatay imleç konumunu (`x_root`) taşıyan Tkinter fare hareket olayı nesnesi.

  * **`_on_pill_release(self, _event)`**
    * **İşlevi:** Sürükleme bittiğinde yeni yer imi sırasını veritabanına kaydeder ve düğme indekslerini yeniler.
    * **Parametreler:**
      * `_event`: Fare bırakma olayı nesnesi (isteğe bağlı, varsayılan `None`).

  * **`pin_current_folder(self)`**
    * **İşlevi:** O an açık olan cihaz ve klasör yolunu hızlı yer imlerine sabitler.

  * **`on_bookmark_click(self, bookmark)`**
    * **İşlevi:** Yer imi butonuna tıklandığında ilgili cihaza geçer ve kayıtlı klasörü açar.
    * **Parametreler:**
      * `bookmark`: Tıklanan yer imine ait etiket, cihaz ve yol bilgilerini içeren sözlük.

  * **`show_bookmark_menu(self, event, idx)`**
    * **İşlevi:** Yer imi hapına sağ tıklandığında yeniden adlandır ve kaldır menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tık fare olayı nesnesi.
      * `idx`: Yer imi listesindeki öğe indeksi.

  * **`rename_bookmark(self, idx)`**
    * **İşlevi:** Seçili yer iminin görünen adını kullanıcıdan alarak günceller.
    * **Parametreler:**
      * `idx`: Yeniden adlandırılacak yer imi indeksi.

  * **`change_bookmark_color(self, idx)`**
    * **İşlevi:** Seçili yer imi kutusunun arka plan rengini renk seçim penceresiyle günceller.
    * **Parametreler:**
      * `idx`: Rengi değiştirilecek yer imi indeksi.

  * **`remove_bookmark(self, idx)`**
    * **İşlevi:** Seçili yer imini listeden ve veritabanından kalıcı olarak siler.
    * **Parametreler:**
      * `idx`: Kaldırılacak yer imi indeksi.

#### Bağımsız Fonksiyonlar

* **`_contrast_text_color(hex_color)`**
  * **İşlevi:** Verilen hex arka plan rengine göre okunaklı metin rengi döndürür.
  * **Parametreler:**
    * `hex_color`: Hex formatındaki arka plan renk kodu.

---

### [ib_explorer_browser.py](ib_explorer_browser.py)

**Modül Tanımı:** Ana ekrandaki cihaz listesi, sol klasör ağacı ve sağ içerik tablosu gezinme işlemlerini yöneten Mixin modülüdür.

#### `MobileExplorerBrowserMixin` (Sınıf)

Ana ekrandaki cihaz listesi, sol klasör ağacı ve sağ içerik tablosu gezinme işlemlerini yöneten Mixin sınıfıdır.

  * **`refresh_drives(self, async_scan)`**
    * **İşlevi:** Sistemdeki MTP, USB ve yerel Disk cihaz listesini (isteğe bağlı arka planda) yeniler.
    * **Parametreler:**
      * `async_scan`: Cihazların arayüzü dondurmadan arka plan iş parçacığında taranıp taranmayacağını belirler (`bool`).

  * **`_apply_refreshed_drives(self, devices)`**
    * **İşlevi:** Taranan cihaz listesini açılır kutuya uygular ve aktif sekme/profil durumunu günceller.
    * **Parametreler:**
      * `devices`: Tarama sonucunda elde edilen güncel cihaz sözlükleri listesi.

  * **`on_device_selected(self, choice, skip_root_contents)`**
    * **İşlevi:** Cihaz seçildiğinde sol klasör ağacını (TreeView) doldurur.
    * **Parametreler:**
      * `choice`: Cihaz açılır listesinden seçilen cihazın görünen adı.
      * `skip_root_contents`: Doğrudan alt klasöre geçilecekse kök klasör içeriğinin yüklenmesini atlama bayrağı.

  * **`load_subfolders(self, folder, parent_id)`**
    * **İşlevi:** Bir klasörün alt klasörlerini sol TreeView ağacına ekler.
    * **Parametreler:**
      * `folder`: Alt klasörleri okunacak olan Windows Shell COM klasör nesnesi.
      * `parent_id`: Ağaç yapısında alt klasörlerin ekleneceği üst düğüm kimliği.

  * **`on_folder_expanded(self, event, target_item_id)`**
    * **İşlevi:** Klasör genişletildiğinde (ok tıklandığında) alt klasörleri yükler.
    * **Parametreler:**
      * `event`: Treeview düğüm genişletme olay nesnesi.
      * `target_item_id`: Programatik genişletme sırasında `focus()` yerine doğrudan açılacak hedef TreeView düğüm kimliği.

  * **`on_folder_selected(self, event)`**
    * **İşlevi:** Sol TreeView'de klasör seçildiğinde sağ panelde klasör içeriğini ve dosya boyutlarını listeler.
    * **Parametreler:**
      * `event`: Treeview klasör seçimi olay nesnesi.

  * **`get_folder_path_from_tree(self, item_id)`**
    * **İşlevi:** TreeView düğümünden tam klasör yolunu liste olarak oluşturur.
    * **Parametreler:**
      * `item_id`: Klasör yolu çıkarılacak olan ağaç düğümünün kimliği.

  * **`get_folder_object(self, path_parts)`**
    * **İşlevi:** Klasör yolundan COM folder objesi alır.
    * **Parametreler:**
      * `path_parts`: Klasör yolunu oluşturan dizin isimleri listesi.

  * **`load_folder_contents(self, folder)`**
    * **İşlevi:** Klasör içeriğini ve her dosyanın boyutunu sağ paneldeki tabloda gösterir.
    * **Parametreler:**
      * `folder`: İçeriği listelenecek olan Windows Shell COM klasör nesnesi.

  * **`_insert_file_list_row(self, item)`**
    * **İşlevi:** Tek bir dosya/klasör öğesini ikon ve renk etiketiyle sağ tabloya ekler.
    * **Parametreler:**
      * `item`: Sağ tabloya eklenecek dosya/klasör meta veri sözlüğü.

  * **`_render_file_list_items(self)`**
    * **İşlevi:** Mevcut klasör öğelerini filtre ve 'Üst Klasör' satırıyla sağ tabloya basar.

  * **`apply_file_list_filter(self)`**
    * **İşlevi:** Sağ tablo arama kutusundaki metne göre listeyi anlık filtreler.

  * **`clear_file_list_filter(self)`**
    * **İşlevi:** Sağ tablo arama filtresini temizler ve odağı tabloya döndürür.

  * **`_load_folder_by_parts(self, folder_path, folder_obj, success_status)`**
    * **İşlevi:** Verilen klasör yolu listesini sağ tabloya yükler, gezinme geçmişini ve yol çubuğunu günceller.
    * **Parametreler:**
      * `folder_path`: Sağ tabloya yüklenecek hedef klasörün kök sürücüden itibaren yol parçalarını içeren liste veya yinelenebilir.
      * `folder_obj`: Önceden çözümlenmiş isteğe bağlı Windows Shell COM klasör nesnesi (`None` ise `get_folder_object` ile alınır).
      * `success_status`: Klasör içeriği başarıyla yüklendiğinde durum çubuğunda gösterilecek metin (varsayılan `"İçerik yüklendi"`).

---

### [ib_explorer_navigation.py](ib_explorer_navigation.py)

**Modül Tanımı:** Klasör gezinme geçmişi, üst klasöre çıkış, breadcrumb/yol gezintisi, gizli klasörlere doğrudan giriş ve dosya/klasör açma işlemlerini yöneten Mixin modülüdür.

#### `MobileExplorerNavigationMixin` (Sınıf)

Klasör gezinme geçmişi, üst klasöre çıkış, breadcrumb/yol gezintisi ve dosya/klasör açma işlemlerini yöneten Mixin sınıfıdır.

  * **`_update_nav_buttons_state(self)`**
    * **İşlevi:** Geri, İleri ve Yukarı gezinme butonlarının aktiflik durumunu günceller.

  * **`navigate_up_folder(self, keep_focus)`**
    * **İşlevi:** Soldaki ağaçta ve sağdaki tabloda bir üst klasöre çıkar ve çıkılan klasörü odakta tutar.
    * **Parametreler:**
      * `keep_focus`: İşlem sonrasında klavye odağının sağ tabloda tutulup tutulmayacağı.

  * **`navigate_to_breadcrumb_depth(self, depth_idx)`**
    * **İşlevi:** Breadcrumb yol çubuğunda tıklanan klasör seviyesine doğrudan geçiş yapar.
    * **Parametreler:**
      * `depth_idx`: Hedef klasör parçasının yol dizisindeki sıfır tabanlı indeksi.

  * **`navigate_to_path_parts(self, target_parts)`**
    * **İşlevi:** Verilen klasör yolu dizisine sol TreeView üzerinden (gerekirse gizli alt yolu doğrudan açarak) geçiş yapar.
    * **Parametreler:**
      * `target_parts`: Hedef klasörün kök cihazdan başlayan parça adları listesi.

  * **`_navigate_history_step(self, delta, keep_focus)`**
    * **İşlevi:** Klasör gezinme geçmişinde belirtilen yönde (-1 geri, +1 ileri) adım atar.
    * **Parametreler:**
      * `delta`: Gezinme geçmişinde geri veya ileri atlanacak adım sayısı (`-1` veya `+1`).
      * `keep_focus`: Gezinme adımı sonrasında odak ve seçim durumunun korunup korunmayacağını belirler (`bool`).

  * **`navigate_history_back(self, keep_focus)`**
    * **İşlevi:** Klasör gezinme geçmişinde bir önceki klasöre döner.
    * **Parametreler:**
      * `keep_focus`: İşlem sonrasında klavye odağının sağ tabloda tutulup tutulmayacağı.

  * **`navigate_history_forward(self, keep_focus)`**
    * **İşlevi:** Klasör gezinme geçmişinde bir sonraki klasöre gider.
    * **Parametreler:**
      * `keep_focus`: İşlem sonrasında klavye odağının sağ tabloda tutulup tutulmayacağı.

  * **`_open_file_in_builtin_viewer(self, info)`**
    * **İşlevi:** Python, Markdown ve JSON dosyalarını programın kendi editöründe salt-okunur (viewer) modda açar.
    * **Parametreler:**
      * `info`: Seçilen dosya satırından alınan dosya adı, yolu ve tür bilgilerini içeren sözlük.

  * **`on_file_double_click(self, event)`**
    * **İşlevi:** Sağ dosya listesinde klasöre girer; Python/MD/JSON dosyalarını yerleşik viewer modunda, diğerlerini varsayılan programla açar.
    * **Parametreler:**
      * `event`: Fare çift tıklama olay nesnesi.

  * **`_launch_local_file(self, file_path, display_name)`**
    * **İşlevi:** Verilen yerel dosya yolunu Windows'ta tanımlı varsayılan programla açar.
    * **Parametreler:**
      * `file_path`: Varsayılan programla açılacak dosyanın tam yerel yolu.
      * `display_name`: Durum çubuğunda gösterilecek dosya adı.

  * **`open_file_with_default_app(self, file_name)`**
    * **İşlevi:** Seçilen dosyayı yerel diskte doğrudan, MTP cihazda ise geçici klasöre alarak varsayılan göstericiyle açar.
    * **Parametreler:**
      * `file_name`: Çift tıklanan dosyanın adı.

  * **`refresh_current_folder(self)`**
    * **İşlevi:** Sağ tabloda açık olan aktif klasör içeriğini yeniler (F5).

  * **`paste_path_from_clipboard(self, event)`**
    * **İşlevi:** Panodaki klasör yolu seçili cihazda geçerliyse ağacı ve tabloyu o konuma taşır (Ctrl+V).
    * **Parametreler:**
      * `event`: Klavye olayı (`Ctrl+V`) nesnesi veya menü çağrısı için `None`.

  * **`on_folder_tree_click(self, event)`**
    * **İşlevi:** Sol ağaçta zaten seçili olan üst düğüme tekrar tıklandığında gizli alt klasörden o düğüme geri döner.
    * **Parametreler:**
      * `event`: Sol klasör ağacında tıklanan öğe ve satırı `x` ve `y` koordinatlarıyla belirlemek için kullanılan Tkinter fare tıklama olayı.

---

### [ib_explorer_tabs.py](ib_explorer_tabs.py)

**Modül Tanımı:** Sağ dosya gezgini alanında birden fazla klasör sekmesini yöneten sekme çubuğu bileşenidir.

#### `ExplorerTabsBar` (Sınıf)

Sağ dosya gezgini alanında birden fazla klasör sekmesini yöneten sekme çubuğu.

  * **`__init__(self, master, app, **kwargs)`**
    * **İşlevi:** Sekme çubuğunu ve ilk varsayılan sekmeyi oluşturur.
    * **Parametreler:**
      * `master`: Çubuğun yerleştirileceği üst çerçeve.
      * `kwargs`: Üst `CTkFrame` sınıfına iletilen ek çerçeve yapılandırma parametreleri.

  * **`sync_active_tab(self)`**
    * **İşlevi:** Aktif sekmenin cihaz, klasör yolu, filtre ve gezinme geçmişi durumunu kaydeder.

  * **`render_tabs(self)`**
    * **İşlevi:** Açık sekmeleri ve yeni sekme (+) butonunu çubuk üzerinde çizer.

  * **`add_tab(self)`**
    * **İşlevi:** Mevcut klasörü yeni bir sekmede açar (Ctrl+T).

  * **`switch_tab(self, idx)`**
    * **İşlevi:** Tıklanan sekmeye geçer, klasör ağacını ve dosya listesini senkronize eder.
    * **Parametreler:**
      * `idx`: Geçiş yapılacak sekme indeksi.

  * **`close_tab(self, idx)`**
    * **İşlevi:** Belirtilen veya aktif sekmeyi kapatır; son kalan tek sekme kapatılmaz (Ctrl+W).
    * **Parametreler:**
      * `idx`: Öğenin veya sayfanın liste içerisindeki sıra indeksi (int).

  * **`_save_tabs_to_db(self)`**
    * **İşlevi:** Açık sekmeleri ve aktif sekme indeksini veritabanına kaydeder.

  * **`is_active_tab_offline(self)`**
    * **İşlevi:** Aktif sekmenin erişilemeyen bir cihaza ait olup olmadığını döndürür.

  * **`refresh_active_tab_after_drive_scan(self)`**
    * **İşlevi:** Cihaz listesi yenilendikten sonra aktif sekmeyi (gerekirse çevrimdışı moddan çıkararak) yükler.

  * **`show_offline_overlay(self, device_label)`**
    * **İşlevi:** Sağ tablo alanında cihazın erişilemediğini bildiren büyük uyarı katmanını gösterir.
    * **Parametreler:**
      * `device_label`: Erişilemeyen cihazın `[TÜP] Ad` biçimindeki görünen etiketi.

  * **`hide_offline_overlay(self)`**
    * **İşlevi:** Cihaz erişilebilir hale geldiğinde çevrimdışı uyarı katmanını gizler.

  * **`load_saved_tabs(self)`**
    * **İşlevi:** Program başlangıcında veritabanından kayıtlı sekmeleri geri yükler.

  * **`_restore_tab_state(self, tab)`**
    * **İşlevi:** Verilen sekme sözlüğündeki cihaz, klasör yolu, filtre ve geçmiş durumunu yükler.
    * **Parametreler:**
      * `tab`: Geri yüklenecek sekme durum sözlüğü.

---

### [ib_file_compress_ops.py](ib_file_compress_ops.py)

**Modül Tanımı:** ib_file_compress_ops.py modülü işlevsel görevleri yerine getirir.

#### `MobileExplorerCompressOpsMixin` (Sınıf)

Sağ tablodaki seçili dosya/klasörler için yerel ve MTP ZIP sıkıştırma işlemlerini yöneten Mixin sınıfı.

---

  * **`_wait_for_staging_stable(cls, stage_dir, expected_count, timeout_sec, poll_interval, stable_rounds)`**
    * **İşlevi:** MTP'den geçici klasöre kopyalanan öğelerin tamamlanıp dosya boyutlarının/kilitlerinin sabitlenmesini bekler.
    * **Parametreler:**
      * `stage_dir`: MTP arşivleme öncesi dosyaların geçici olarak indirildiği hazırlama klasörü yolu.
      * `expected_count`: Hazırlama klasöründe tamamlanması beklenen toplam öğe sayısı (`int`).
      * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).
      * `poll_interval`: Kopyalama/hazırlama kararlılık kontrolü adımları arasındaki saniye cinsinden bekleme süresi (`float`).
      * `stable_rounds`: Dosya boyutunun değişmeden sabit kaldığının doğrulanacağı ardışık kontrol sayısı (`int`).

  * **`_wait_for_mtp_copy_complete(folder_obj, target_name, expected_size, timeout_sec, poll_interval)`**
    * **İşlevi:** MTP hedef klasörüne gönderilen ZIP dosyasının aktarımının tamamlanmasını boyut kontrolüyle bekler.
    * **Parametreler:**
      * `folder_obj`: İçeriği taranacak veya alt klasörü aranacak Windows Shell COM klasör nesnesi.
      * `target_name`: MTP klasöründe kopyalanması beklenen veya aranan hedef dosya/klasör adı.
      * `expected_size`: Kopyalanan dosyanın bayt cinsinden beklenen tam boyutu (`int`).
      * `timeout_sec`: İşlemin zaman aşımına uğrayacağı saniye cinsinden maksimum bekleme süresi (`float`).
      * `poll_interval`: Kopyalama/hazırlama kararlılık kontrolü adımları arasındaki saniye cinsinden bekleme süresi (`float`).

  * **`compress_selected_items(self)`**
    * **İşlevi:** Sağ tabloda birden fazla dosya/klasör seçildiğinde bulundukları klasörde ZIP arşivi oluşturur.

  * **`_on_compress_finished(self, zip_name, added_count, error_msg)`**
    * **İşlevi:** ZIP sıkıştırma tamamlandığında sağ tabloyu yeniler ve sonucu kullanıcıya bildirir.
    * **Parametreler:**
      * `zip_name`: Oluşturulan ZIP arşiv dosyasının adı.
      * `added_count`: Arşiv dosyasına başarıyla eklenen öğe sayısı (`int`).
      * `error_msg`: İşlem başarısız olduğunda veya hata oluştuğunda iletilen hata açıklaması.

---

### [ib_file_operations.py](ib_file_operations.py)

**Modül Tanımı:** Ana ekrandaki sağ tablo bağlam menüsünden erişilen Yeniden Adlandır, Sil, Kopyala, Taşı ve ZIP Sıkıştırma dosya işlemlerini yerel diskler ve MTP cihazları için yöneten modüldür.

#### `MobileExplorerFileOpsMixin` (Sınıf)

Sağ tablodaki dosya ve klasörler için Yeniden Adlandır, Sil, Kopyala, Taşı ve Sıkıştır işlemlerini yöneten Mixin sınıfıdır.

  * **`_get_current_local_dir(self)`**
    * **İşlevi:** Aktif klasör yerel veya USB disk üzerindeyse normalize edilmiş dizin yolunu, MTP ise `None` döndürür.

  * **`_validate_entry_name(name)`**
    * **İşlevi:** Windows dosya/klasör adı kurallarına göre girilen ismi doğrular.
    * **Parametreler:**
      * `name`: Doğrulanacak yeni dosya veya klasör adı metni.

  * **`_ask_text_input(self, title, prompt, initial_value, select_stem)`**
    * **İşlevi:** Koyu temalı tek satır metin giriş penceresi açar ve girilen metni veya iptalde `None` döndürür.
    * **Parametreler:**
      * `title`: Diyalog penceresi başlık metni.
      * `prompt`: Kullanıcıya gösterilecek yönlendirme etiketi metni.
      * `initial_value`: Giriş kutusunda ön değer olarak gösterilecek başlangıç metni.
      * `select_stem`: Dosya uzantısı dışındaki kök adın seçili gelip gelmeyeceğini belirler.

  * **`_select_right_item_by_name(self, target_name)`**
    * **İşlevi:** Sağ tabloda verilen ada sahip gerçek öğeyi seçili ve görünür hale getirir.
    * **Parametreler:**
      * `target_name`: Seçilecek dosya veya klasörün adı.

  * **`_update_tree_renamed_folder(self, old_name, new_name)`**
    * **İşlevi:** Sol klasör ağacında yeniden adlandırılan alt klasör düğümünün görünen adını günceller.
    * **Parametreler:**
      * `old_name`: Klasörün eski adı.
      * `new_name`: Klasörün yeni adı.

  * **`_refresh_after_file_op(self, focus_item_name, renamed_folder_pair)`**
    * **İşlevi:** Dosya işlemi sonrası sol ağacı, sağ tabloyu ve analiz durumunu günceller.
    * **Parametreler:**
      * `focus_item_name`: Yenileme sonrasında sağ tabloda odaklanılacak öğe adı.
      * `renamed_folder_pair`: Klasör yeniden adlandırıldıysa `(eski_ad, yeni_ad)` demeti.

  * **`rename_selected_item(self)`**
    * **İşlevi:** Sağ tabloda seçili tek dosya veya klasörü kullanıcıdan alınan yeni adla yeniden adlandırır.

  * **`delete_selected_files(self)`**
    * **İşlevi:** Sağ tabloda seçili dosyaları kullanıcı onayı aldıktan sonra siler.

  * **`_ask_target_directory(self, title)`**
    * **İşlevi:** Kopyala ve Taşı işlemleri için ön değeri aktif klasör olan klasör seçim penceresini açar.
    * **Parametreler:**
      * `title`: Klasör seçim penceresi başlığı.

  * **`_build_unique_copy_path(dest_dir, file_name)`**
    * **İşlevi:** Aynı klasöre kopyalamada çakışmayan `dosya - Kopya.ext` hedef yolu üretir.
    * **Parametreler:**
      * `dest_dir`: Hedef klasör yolu.
      * `file_name`: Kaynak dosyanın adı.

  * **`copy_selected_files(self)`**
    * **İşlevi:** Sağ tabloda seçili dosyaları kullanıcının seçtiği hedef klasöre kopyalar.

  * **`move_selected_files(self)`**
    * **İşlevi:** Sağ tabloda seçili dosyaları kullanıcının seçtiği hedef klasöre taşır.

  * **`_transfer_selected_files(self, is_move)`**
    * **İşlevi:** Seçili dosyalar için hedef klasörü sorar ve arka planda kopyalama veya taşıma işlemini yürütür.
    * **Parametreler:**
      * `is_move`: `True` ise taşıma, `False` ise kopyalama işlemi uygular.

  * **`_on_transfer_finished(self, is_move, dest_dir, ok_count, errors, should_refresh, moved_feed_paths)`**
    * **İşlevi:** Arka plan kopyalama veya taşıma tamamlandığında arayüzü yeniler ve kullanıcıyı bilgilendirir.
    * **Parametreler:**
      * `is_move`: İşlemin taşıma mı kopyalama mı olduğunu belirtir.
      * `dest_dir`: Dosyaların aktarıldığı hedef klasör.
      * `ok_count`: Başarıyla aktarılan dosya sayısı.
      * `errors`: İşlem sırasında oluşan hata mesajları listesi.
      * `should_refresh`: Sağ tablonun yenilenip yenilenmeyeceğini belirtir.
      * `moved_feed_paths`: Sanal arama sekmesinden taşınan ve listeden çıkarılacak dosya yolları listesi.

  * **`_is_reparse_or_symlink(path)`**
    * **İşlevi:** Verilen yolun sembolik bağlantı (symlink) veya Windows NTFS Junction (reparse point) olup olmadığını döndürür.
    * **Parametreler:**
      * `path`: Sembolik bağlantı veya reparse point özniteliği denetlenecek dosya/klasör yolu.

  * **`_resolve_local_item_path(item, local_dir)`**
    * **İşlevi:** Sağ tablo öğesinin (normal veya Feed to Listbox sanal sekme) tam yerel yolunu döndürür.
    * **Parametreler:**
      * `item`: Tam yerel yolu çözümlenecek sağ tablo öğe sözlüğü.
      * `local_dir`: Normal klasör modundaki aktif yerel dizin yolu.

---

### [ib_icons.py](ib_icons.py)

**Modül Tanımı:** Treeview bileşenleri için ek kütüphanesiz renkli PNG ikonları üreten ve önbellekleyen yardımcı modüldür.

#### `IconProvider` (Sınıf)

Treeview bileşenleri için ek kütüphanesiz renkli PNG ikonları üreten ve önbellekleyen yardımcı sınıftır.

  * **`get_icon_key_for_filename(cls, filename)`**
    * **İşlevi:** Dosya adının uzantısına göre renkli ikon anahtarını döndürür.
    * **Parametreler:**
      * `filename`: Uzantısı çözümlenecek dosya adı.

  * **`get_icon(cls, master, kind)`**
    * **İşlevi:** Verilen widget/pencere için istenen türde önbellekli tk.PhotoImage ikonu döndürür.
    * **Parametreler:**
      * `master`: İkon önbelleğinin bağlanacağı Tkinter/CTk pencere veya widget nesnesi.
      * `kind`: İstenen ikon türü anahtarı.

#### Bağımsız Fonksiyonlar

* **`apply_treeview_heading_style(style, heading_style, font, foreground, background, hover_bg, pressed_bg)`**
  * **İşlevi:** Treeview sütun başlıkları için aktif tema ve okunabilir fare üzeri (hover) rengini uygular.
  * **Parametreler:**
    * `style`: Güncellenecek `ttk.Style` örneği.
    * `heading_style`: Uygulanacak Treeview başlık stil adı (varsayılan `"Treeview.Heading"`).
    * `font`: Sütun başlıkları için isteğe bağlı yazı tipi tanımı.
    * `foreground`: Sütun başlığı metin rengi (belirtilmezse varsayılan `TREEVIEW_HEADING_FG` kullanılır).
    * `background`: Sütun başlığı arka plan rengi (belirtilmezse varsayılan `TREEVIEW_HEADING_BG` kullanılır).
    * `hover_bg`: Fare başlık üzerindeyken kullanılacak arka plan rengi.
    * `pressed_bg`: Başlığa tıklandığında kullanılacak arka plan rengi.

* **`_encode_rgba_png(width, height, pixels)`**
  * **İşlevi:** Verilen RGBA piksel matrisinden (width x height) sıkıştırılmış PNG bayt dizisi üretir.
  * **Parametreler:**
    * `width`: PNG görselinin piksel cinsinden genişliği.
    * `height`: PNG görselinin piksel cinsinden yüksekliği.
    * `pixels`: Her satırda `(r, g, b, a)` demetleri içeren 2 boyutlu piksel matrisi.

* **`_new_canvas(size)`**
  * **İşlevi:** Şeffaf arka planlı boş RGBA piksel matrisi döndürür.
  * **Parametreler:**
    * `size`: Kare piksel matrisinin kenar uzunluğu.

* **`_fill_rect(canvas, x1, y1, x2, y2, color)`**
  * **İşlevi:** Belirtilen dikdörtgen alanı verilen RGBA rengiyle doldurur.
  * **Parametreler:**
    * `canvas`: Çizim yapılacak 2 boyutlu RGBA piksel matrisi.
    * `x1`: Dikdörtgenin sol X koordinatı.
    * `y1`: Dikdörtgenin üst Y koordinatı.
    * `x2`: Dikdörtgenin sağ X koordinatı.
    * `y2`: Dikdörtgenin alt Y koordinatı.
    * `color`: Uygulanacak `(r, g, b, a)` renk demeti.

* **`_draw_border_rect(canvas, x1, y1, x2, y2, fill, border)`**
  * **İşlevi:** Kenarlıklı dikdörtgen çizer.
  * **Parametreler:**
    * `canvas`: Çizim yapılacak 2 boyutlu RGBA piksel matrisi.
    * `x1`: Dikdörtgenin sol X koordinatı.
    * `y1`: Dikdörtgenin üst Y koordinatı.
    * `x2`: Dikdörtgenin sağ X koordinatı.
    * `y2`: Dikdörtgenin alt Y koordinatı.
    * `fill`: İç dolgu RGBA rengi.
    * `border`: Dış kenarlık RGBA rengi.

* **`_build_icon_pixels(kind)`**
  * **İşlevi:** İkon türüne göre 18x18 RGBA piksel matrisi oluşturur.
  * **Parametreler:**
    * `kind`: Oluşturulacak ikon anahtarı (`folder`, `phone`, `disk`, `usb`, `image`, `video`, `audio`, `doc`, `archive`, `file`).

---

### [ib_preview_pane.py](ib_preview_pane.py)

**Modül Tanımı:** Sağ kenarda açılıp kapanabilen (`Ctrl+Q`), seçili dosya ve klasörlerin görsel, metin veya özet bilgi ön izlemesini sunan panel modülüdür.

#### `PreviewPane` (Sınıf)

Seçili dosya veya klasörün içeriğini harici uygulama açmadan gösteren sağ ön izleme bölmesi.

  * **`__init__(self, master, app, close_callback, **kwargs)`**
    * **İşlevi:** Hızlı ön izleme panelini, başlık çubuğunu ve ortak içerik çizim motorunu oluşturur.
    * **Parametreler:**
      * `master`: Panelin yerleştirileceği üst çerçeve.
      * `close_callback`: Panel kapatma (`×`) butonuna basıldığında çalıştırılacak opsiyonel geri çağırma fonksiyonu.
      * `kwargs`: Üst `CTkFrame` sınıfına iletilen ek çerçeve yapılandırma parametreleri.

  * **`close_pane(self)`**
    * **İşlevi:** Paneli kapatır ve Görünüm menüsündeki onay kutusunu günceller.

  * **`_on_sash_press(self, event)`**
    * **İşlevi:** Sol kenar sürgüsüne basıldığında başlangıç X konumunu ve panel genişliğini kaydeder.
    * **Parametreler:**
      * `event`: Fare basma olayı nesnesi (`x_root` içerir).

  * **`_on_sash_drag(self, event)`**
    * **İşlevi:** Sol kenar sürgüsü sürüklendikçe ön izleme paneli genişliğini dinamik günceller.
    * **Parametreler:**
      * `event`: Fare sürükleme olayı nesnesi (`x_root` içerir).

  * **`_on_sash_release(self, _event)`**
    * **İşlevi:** Sürükleme bittiğinde ön izleme içeriğini yeni panel boyutuna göre yeniden ölçekler.
    * **Parametreler:**
      * `_event`: Fare bırakma olayı nesnesi.

  * **`schedule_update(self, delay_ms)`**
    * **İşlevi:** Tablo seçimi değiştiğinde 120 ms gecikmeyle (debounce) ön izlemeyi günceller.
    * **Parametreler:**
      * `delay_ms`: Ön izleme yenilemesini geciktirme süresi (milisaniye).

  * **`preview_file(self, file_path, item_data, mtp_fetch_callback)`**
    * **İşlevi:** Verilen yerel dosya yolu ve meta veri sözlüğüne göre ön izleme içeriğini genel olarak çizer.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `item_data`: Seçili dosya veya klasörün ad, tür, boyut ve tarih bilgilerini içeren sözlük.
      * `mtp_fetch_callback`: MTP cihazındaki dosyayı geçici klasöre çekmek için kullanılan opsiyonel geri çağırma fonksiyonu.

  * **`update_preview_now(self)`**
    * **İşlevi:** Sağ listedeki aktif seçili öğeye göre ön izleme içeriğini hemen yeniler.

  * **`_resolve_local_path(self, device, item_name, item_data)`**
    * **İşlevi:** Öğe sözlüğündeki tam yerel yolu (örn. sanal arama sekmesi) veya aktif yerel/USB klasördeki dosya yolunu döndürür.
    * **Parametreler:**
      * `device`: Aktif cihaz sözlüğü.
      * `item_name`: Seçili dosya veya klasör adı.
      * `item_data`: Seçili öğeye ait tam yol (`full_path`) ve meta verileri taşıyan opsiyonel sözlük.

  * **`_clear_content(self)`**
    * **İşlevi:** İçerik alanındaki mevcut widget'ları ortak motor üzerinden temizler.

  * **`_show_placeholder(self, msg)`**
    * **İşlevi:** Seçim olmadığında ortalanmış bilgilendirme metni gösterir.
    * **Parametreler:**
      * `msg`: Gösterilecek bilgilendirme metni.

  * **`_render_info_card(self, item_data, extra_note, fetch_callback, full_view_callback)`**
    * **İşlevi:** Dosya veya klasör için ad, tür, boyut ve tarih özet kartını çizer.
    * **Parametreler:**
      * `item_data`: Seçili öğeye ait ad, tür, boyut ve tarih bilgilerini içeren sözlük.
      * `extra_note`: Kart altında gösterilecek isteğe bağlı ek durum notu.
      * `fetch_callback`: MTP dosyaları için ön izleme indirmeyi başlatan isteğe bağlı geri çağırım.
      * `full_view_callback`: Python dosyaları için tam kod görüntüleyiciyi açan isteğe bağlı geri çağırım.

  * **`_render_text_preview(self, file_path, item_data)`**
    * **İşlevi:** Metin, kod, JSON veya Markdown dosyasını ortak ön izleme motoruyla biçimli gösterir.
    * **Parametreler:**
      * `file_path`: Okunacak yerel metin dosyasının tam yolu.
      * `item_data`: Dosyaya ait özet meta veri sözlüğü.

  * **`_load_local_image_async(self, file_path, item_data, req_id)`**
    * **İşlevi:** Yerel görseli ortak motor üzerinden Pillow ile arka planda ölçekleyip gösterir.
    * **Parametreler:**
      * `file_path`: Ön izlemesi hazırlanacak yerel görsel dosyasının tam yolu.
      * `item_data`: Seçili öğeye ait ad, boyut ve tür bilgilerini içeren sözlük.
      * `req_id`: Eski asenkron isteklerin sonucu ezmesini önleyen istek kimliği.

  * **`_req_id(self, value)`**
    * **İşlevi:** Ortak ön izleme motorundaki güncel istek kimliğini döndürür veya günceller.
    * **Parametreler:**
      * `value`: Atanacak yeni ön izleme istek kimliği tam sayısı.

  * **`_photo_ref(self)`**
    * **İşlevi:** Aktif görsel ön izlemesinin Tk PhotoImage referansını döndürür.

  * **`_docx_photo_refs(self)`**
    * **İşlevi:** Zengin Word ön izlemesinde oluşturulan görsel referanslarını döndürür.

  * **`_docx_rich_renderer(self)`**
    * **İşlevi:** Aktif zengin Word çizici örneğini döndürür.

  * **`_docx_preview_text(self)`**
    * **İşlevi:** Zengin Word ön izlemesi için kullanılan tk.Text bileşenini döndürür.

  * **`_build_full_view_callback(self, file_path, item_data)`**
    * **İşlevi:** Dosya uzantısına göre Tamamını Göster düğmesi için uygun görüntüleyici çağrısını oluşturur.
    * **Parametreler:**
      * `file_path`: Görüntüleyicide açılacak yerel dosyanın tam yolu.
      * `item_data`: Seçili öğeye ait ad, boyut ve tarih meta veri sözlüğü.

  * **`_render_zip_preview(self, file_path, item_data, req_id)`**
    * **İşlevi:** ZIP arşivinin içerik listesini ve özet istatistiklerini ortak ön izleme motoruyla gösterir.
    * **Parametreler:**
      * `file_path`: İncelenecek `.zip` arşivinin yerel disk yolu.
      * `item_data`: Seçili arşive ait özet meta veri sözlüğü.
      * `req_id`: Eski arka plan sonuçlarını elemek için kullanılan ön izleme istek kimliği.

  * **`_fetch_mtp_preview_async(self, item_data, req_id)`**
    * **İşlevi:** MTP cihazındaki seçili dosyayı geçici klasöre kopyalayıp ön izlemesini gösterir.
    * **Parametreler:**
      * `item_data`: MTP cihazından getirilecek dosyaya ait meta veri sözlüğü.
      * `req_id`: Güncel ön izleme isteği kimliği.

  * **`_render_docx_preview(self, file_path, item_data, req_id)`**
    * **İşlevi:** Word (.docx) belgesini ortak motor üzerinden senkron veya arka planda zengin beyaz kağıt olarak çizer.
    * **Parametreler:**
      * `file_path`: Ön izlenecek yerel `.docx` dosya yolu.
      * `item_data`: Seçili öğeye ait özet meta veri sözlüğü.
      * `req_id`: Eski arka plan sonuçlarını elemek için kullanılan ön izleme istek numarası.

---

### [ib_theme.py](ib_theme.py)

**Modül Tanımı:** Uygulama sürüm bilgisi, 6 farklı hazır tema paleti ve canlı tema geçiş motoru.

#### Bağımsız Fonksiyonlar

* **`normalize_theme_key(theme_key)`**
  * **İşlevi:** Verilen tema anahtarını geçerli 4 temadan birine (varsayılan 'dark') normalize eder.
  * **Parametreler:**
    * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).

* **`get_active_theme_key()`**
  * **İşlevi:** Aktif olarak seçili tema anahtarını döndürür.

* **`get_theme(theme_key)`**
  * **İşlevi:** İstenen veya aktif tema palet sözlüğünü döndürür.
  * **Parametreler:**
    * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).

* **`set_active_theme(theme_key)`**
  * **İşlevi:** Aktif tema anahtarını günceller ve CustomTkinter görünüm modunu (dark/light) ayarlar.
  * **Parametreler:**
    * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).

* **`get_color(key, default, theme_key)`**
  * **İşlevi:** Aktif veya belirtilen tema paletinden renk değerini döndürür.
  * **Parametreler:**
    * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
    * `default`: Anahtar bulunamadığında döndürülecek varsayılan değer.
    * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).

* **`apply_theme_to_app(app, theme_key)`**
  * **İşlevi:** Seçilen temayı ana penceredeki CTk, ttk.Treeview, Menu ve kapsayıcı bileşenlere canlı olarak uygular.
  * **Parametreler:**
    * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).

---

### [ib_ui_actions.py](ib_ui_actions.py)

**Modül Tanımı:** Ana ekranın profil, hedef dizin, maskeli seçim ve tablo sıralama etkileşimlerini yöneten Mixin modülüdür.

#### `MobileExplorerActionsMixin` (Sınıf)

Ana ekranın profil, hedef dizin, maskeli seçim ve tablo sıralama etkileşimlerini yöneten Mixin sınıfıdır.

  * **`load_saved_state(self)`**
    * **İşlevi:** Veritabanındaki son kullanılan hedef dizinleri ve profilleri arayüze yükler.

  * **`apply_ui_theme(self, theme_key, save)`**
    * **İşlevi:** Seçilen temayı (dark, light, nord, dracula) canlı uygular ve isteğe bağlı veritabanına kaydeder.
    * **Parametreler:**
      * `theme_key`: Uygulanacak veya sorgulanacak tema tanımlayıcı anahtarı (`"dark"`, `"light"` vb.).
      * `save`: Uygulanan tema değişikliğinin veritabanına kalıcı olarak kaydedilip kaydedilmeyeceğini belirler (`bool`).

  * **`open_python_editor_dialog(self)`**
    * **İşlevi:** Boş bir Python editör penceresini düzenleme modunda ve alt konsol paneli açık olarak başlatır.

  * **`open_markdown_editor_dialog(self)`**
    * **İşlevi:** Boş bir Markdown editör penceresini düzenleme modunda açar.

  * **`open_json_editor_dialog(self)`**
    * **İşlevi:** Boş bir JSON editör penceresini düzenleme modunda açar.

  * **`refresh_profiles_combo(self, select_profile_name, show_warning)`**
    * **İşlevi:** Yedekleme profilleri açılır listesini SQLite veritabanından günceller.
    * **Parametreler:**
      * `select_profile_name`: Liste yenilendikten sonra otomatik seçilecek profil adı (opsiyonel).
      * `show_warning`: Profilin kaynak cihazı bağlı değilse uyarı penceresi gösterilip gösterilmeyeceği.

  * **`get_active_profile_object(self)`**
    * **İşlevi:** ComboBox'ta seçili olan profili döndürür; Anlık Seçim Modu ise None döndürür.

  * **`update_deleted_badge_visibility(self, prof, force_show)`**
    * **İşlevi:** Silinen sürüm koruması açık profilde veya silinen dosya bulunduğunda 5. rozeti gösterir, aksi halde gizler.
    * **Parametreler:**
      * `prof`: Aktif profil sözlüğü (None ise aktif profilden okunur).
      * `force_show`: Analiz sonucunda silinen dosya çıktığında rozeti zorunlu gösterme bayrağı.

  * **`on_profile_changed(self, choice, show_warning)`**
    * **İşlevi:** Kullanıcı üst bardan profil değiştirdiğinde ilgili cihazı seçer, bağlı değilse yerel diske geçip analizi kapatır.
    * **Parametreler:**
      * `choice`: Profil açılır listesinde seçilen etiket metni.
      * `show_warning`: Kaynak cihaz bağlı değilse uyarı penceresi gösterilip gösterilmeyeceği.

  * **`ensure_profile_device_selected(self, prof)`**
    * **İşlevi:** Profilde kayıtlı cihazı (USB ise donanım kimliğiyle) seçer; bağlı değilse yerel diske geçip False döndürür.
    * **Parametreler:**
      * `prof`: Cihaz uyumluluğu veya seçimi değerlendirilecek profil sözlüğü.

  * **`get_offline_target_drives(target_paths)`**
    * **İşlevi:** Verilen hedef dizinler arasında sürücüsü bilgisayara takılı olmayan benzersiz sürücü harflerini döndürür.
    * **Parametreler:**
      * `target_paths`: Sürücü çevrimiçi durumu kontrol edilecek hedef dizin yolları listesi.

  * **`ensure_target_drives_online(self, target_paths, show_warning)`**
    * **İşlevi:** Hedef sürücülerden herhangi biri takılı değilse uyarı gösterir ve False döndürür.
    * **Parametreler:**
      * `target_paths`: Sürücü çevrimiçi durumu kontrol edilecek hedef dizin yolları listesi.
      * `show_warning`: Çevrimdışı sürücü veya USB uyuşmazlığı durumunda uyarı penceresi gösterilip gösterilmeyeceğini belirler (`bool`).

  * **`open_reports_dialog(self)`**
    * **İşlevi:** Üst menüdeki Genel -> Rapor seçeneği tıklandığında kapsamlı raporlama penceresini açar.

  * **`open_restore_dialog(self, initial_file_filter)`**
    * **İşlevi:** Yedeklenen profillerin ve dosyaların sürüm geçmişini listeleyen Geri Dön penceresini açar.
    * **Parametreler:**
      * `initial_file_filter`: Pencere açıldığında dosya arama kutusuna otomatik yazılacak başlangıç filtre metni.

  * **`open_selected_file_versions(self)`**
    * **İşlevi:** Sağ listede seçili olan dosya veya klasör adıyla Geri Dön / Versiyon Geçmişi penceresini açar.

  * **`open_new_profile_dialog(self)`**
    * **İşlevi:** Yeni yedekleme profili oluşturma penceresini açar.

  * **`open_edit_profile_dialog(self)`**
    * **İşlevi:** Seçili yedekleme profilini düzenleme penceresini açar.

  * **`delete_current_profile(self)`**
    * **İşlevi:** Seçili olan yedekleme profilini onay alarak veritabanından siler.

  * **`add_selected_folder_to_profile(self, override_parts)`**
    * **İşlevi:** Gezginde veya sanal arama sekmesinde seçili olan klasörü mevcut veya yeni bir profile kural olarak ekler.
    * **Parametreler:**
      * `override_parts`: Soldaki klasör ağacından doğrudan sağ tıklandığında kullanılan klasör yol dizisi.

  * **`open_column_mask_dialog(self, col_id)`**
    * **İşlevi:** Sağ listedeki bir sütun başlığına sağ tıklandığında o sütuna göre maskeli seçim penceresini açar.
    * **Parametreler:**
      * `col_id`: Sağ tıklanan Treeview sütununun kimliği (`#0`, `#1`, `#2`, `#3`).

  * **`apply_column_mask_selection(self, field_key, col_title, mask_str)`**
    * **İşlevi:** Girilen maske desenine göre sağ listedeki ilgili sütunda eşleşen kayıtları seçili hale getirir.
    * **Parametreler:**
      * `field_key`: Eşleştirilecek veri sözlüğü anahtarı (`name`, `type`, `size`, `date`).
      * `col_title`: Kullanıcıya gösterilecek sütun başlığı adı.
      * `mask_str`: Kullanıcının girdiği joker karakterli arama maskesi metni.

  * **`update_selected_count_label(self)`**
    * **İşlevi:** Sağ listede seçili öğe sayısını, klasördeki toplam öğe sayısını ve seçilenlerin toplam boyutunu etikette günceller.

  * **`set_content_path_label(self, path_str)`**
    * **İşlevi:** Sağ panelin üstündeki klasör içerik yolunu kaydeder ve kalan alana sığacak şekilde günceller.
    * **Parametreler:**
      * `path_str`: Gösterilecek olan tam klasör yolu metni.

  * **`refresh_content_path_label(self)`**
    * **İşlevi:** Klasör yolunu DPI uyumlu akıllı kısaltma ve tıklanabilir '...' açılır menüsüyle çubuğa çizer.

  * **`show_full_content_path_dialog(self, event)`**
    * **İşlevi:** İçerik başlığına tıklandığında klasörün tam yolunu bir diyalog penceresinde gösterir.
    * **Parametreler:**
      * `event`: Tıklama olayını tetikleyen Tkinter fare olayı nesnesi.

  * **`sort_file_list_by_column(self, col_key)`**
    * **İşlevi:** Sağdaki dosya listesini tıklanan sütun başlığına göre artan veya azalan sırada yeniden sıralar (Tür sütununda kategori içi uzantı ve ada göre).
    * **Parametreler:**
      * `col_key`: Sıralama yapılacak sütun anahtarı (`name`, `type`, `size` veya `date`).

  * **`open_shortcuts_dialog(self)`**
    * **İşlevi:** Klavye kısayolları ve etkileşim rehberi penceresini açar (F1).

  * **`open_detailed_help_html(self)`**
    * **İşlevi:** Kapsamlı kullanım kılavuzu HTML dosyasını (ib_detay_yardim.html) varsayılan internet tarayıcısında açar.

  * **`open_app_log_file(self)`**
    * **İşlevi:** Uygulamanın teknik hata günlüğü dosyasını (ib_app.log) varsayılan metin düzenleyicide açar.

  * **`show_about_dialog(self)`**
    * **İşlevi:** Program hakkında kısa bilgi penceresini gösterir.

  * **`export_profiles_json_action(self)`**
    * **İşlevi:** Kayıtlı yedekleme profillerini kullanıcının seçtiği JSON dosyasına dışa aktarır.

  * **`import_profiles_json_action(self)`**
    * **İşlevi:** JSON dosyasındaki yedekleme profillerini onay alarak veritabanına içe aktarır.

  * **`toggle_bookmarks_bar(self)`**
    * **İşlevi:** Hızlı Yer İmleri çubuğunu gösterir veya gizler.

  * **`_toggle_preview_shortcut(self)`**
    * **İşlevi:** Ctrl+Q kısayolu ile ön izleme onay değişkenini tersine çevirip paneli açar/kapatır.

  * **`toggle_preview_pane(self)`**
    * **İşlevi:** Sağ kenardaki Hızlı Ön İzleme bölmesini açar veya kapatır (Ctrl+Q).

  * **`open_analysis_category_dialog(self, category_key)`**
    * **İşlevi:** Alt bardaki Yeni, Güncellenen, Atlanan veya Filtrelenen rozetine tıklandığında dosya listesini açar.
    * **Parametreler:**
      * `category_key`: Açılacak kategori anahtarı (`'NEW'`, `'UPDATED'`, `'SKIPPED'` veya `'EXCLUDED'`).

  * **`open_advanced_search_dialog(self)`**
    * **İşlevi:** Disk ve USB ortamları için bağımsız Gelişmiş Arama penceresini açar veya öne getirir.

  * **`add_selected_items_to_profile(self)`**
    * **İşlevi:** Sağ listede seçili olan dosya veya klasörleri klasör bazlı kurallarla profile ekler.

---

### [ib_ui_builder.py](ib_ui_builder.py)

**Modül Tanımı:** Ana uygulama penceresinin 4 katmanlı arayüz bileşenlerini oluşturan Mixin modülüdür.

#### `MobileExplorerUIMixin` (Sınıf)

MobileFileExplorer ana ekranının 4 katmanlı arayüz bileşenlerini oluşturan Mixin sınıfıdır.

  * **`build_main_ui(self)`**
    * **İşlevi:** Ana ekranın 4 katmanlı modern kullanıcı arayüzünü oluşturur.

  * **`build_menu_bar(self)`**
    * **İşlevi:** Ana pencerenin üst kısmında Genel -> Rapor seçeneklerini içeren menü çubuğunu oluşturur.

  * **`build_top_bar(self)`**
    * **İşlevi:** Üst bardaki Cihaz Seçimi (sol) ve Yedekleme Profili Yönetimi (sağ) panellerini oluşturur.

  * **`set_status_text(self, text, max_chars)`**
    * **İşlevi:** Üstteki yeşil durum kutusunun genişliği değişmeden (kırpışma olmadan) metnini günceller.
    * **Parametreler:**
      * `text`: Durum kutusuna yazılacak metin.
      * `max_chars`: Kırpışma olmaması için izin verilen maksimum karakter uzunluğu.

  * **`_schedule_breadcrumb_refresh(self)`**
    * **İşlevi:** Pencere yeniden boyutlandırılırken yol çubuğunun kırpışmasını önlemek için 60 ms gecikmeli yeniler.

  * **`build_bookmarks_bar(self)`**
    * **İşlevi:** Üst barın hemen altında Hızlı Yer İmleri çubuğunu oluşturur.

  * **`build_explorer_area(self)`**
    * **İşlevi:** Orta alandaki Klasör Ağacı (sol) ve Dosya/Klasör Tablosu (sağ) panellerini oluşturur.

  * **`build_action_bar(self)`**
    * **İşlevi:** En alt bardaki Analiz Sonuç Rozetleri ve Analiz Et / Kopyala butonlarını oluşturur.

  * **`create_context_menu(self)`**
    * **İşlevi:** Sağ tıklama context menüsünü ve 'Dosya İşlemleri' alt menüsünü oluşturur.

  * **`focus_file_filter_entry(self, event)`**
    * **İşlevi:** Ctrl+F kısayolunda odağı sağ tablodaki hızlı klasör içi filtre kutusuna taşır.
    * **Parametreler:**
      * `event`: Tkinter klavye kısayol olayı (Shift değiştirici bayrağını kontrol etmek için kullanılır).

---

### [ib_usb_actions_mixin.py](ib_usb_actions_mixin.py)

**Modül Tanımı:** Ana ekranda profil seçimi, analiz ve kopyalama öncesinde USB donanım doğrulama ve çoklu USB seçim akışı Mixin'i.

#### `MobileExplorerUsbMixin` (Sınıf)

Ana pencere için profil USB kimlik kontrolü, çoklu USB seçim diyaloğu ve kopyalama öncesi canlı USB koruması.

  * **`_match_profile_device_by_usb_or_name(prof, device_list)`**
    * **İşlevi:** Profil cihazını varsa device_usb_key ile kesin eşleştirir, yoksa mevcut tür/ad eşleştirmesini kullanır.
    * **Parametreler:**
      * `prof`: Cihaz uyumluluğu veya seçimi değerlendirilecek profil sözlüğü.
      * `device_list`: Sistemde o an algılanmış tüm cihazların (`DISK`, `USB`, `MTP`) listesi.

  * **`_evaluate_profile_usb_for_selection(self, prof, show_warning)`**
    * **İşlevi:** Profil seçildiğinde kuralların USB donanım durumunu kontrol eder; (ok, hedef_listesi, remapped_notlar) döndürür.
    * **Parametreler:**
      * `prof`: Cihaz uyumluluğu veya seçimi değerlendirilecek profil sözlüğü.
      * `show_warning`: Çevrimdışı sürücü veya USB uyuşmazlığı durumunda uyarı penceresi gösterilip gösterilmeyeceğini belirler (`bool`).

  * **`_prompt_multi_usb_selection(self, rule_name, side_label, candidates)`**
    * **İşlevi:** Çoklu takılı USB durumunda kullanıcıdan seçim penceresiyle usb_key listesi alır.
    * **Parametreler:**
      * `rule_name`: Çoklu USB seçim penceresinde başlık/bağlam olarak gösterilen kural adı.
      * `side_label`: Çoklu USB seçim penceresinde görüntülenecek taraf etiketi (`"Kaynak"` veya `"Hedef"`).
      * `candidates`: Kullanıcı seçimine sunulan eşleşen USB cihaz kimlikleri veya aday kayıt listesi.

  * **`_prepare_profile_rules_for_ui_analysis(self, active_profile)`**
    * **İşlevi:** Analiz Et öncesinde profilin kurallarını USB donanım doğrulaması, çoklu USB seçimi ve yol güvenliğinden geçirir.
    * **Parametreler:**
      * `active_profile`: İşleme alınacak aktif yedekleme profilinin sözlük verisi.

  * **`_verify_copy_tasks_usb_live_ui(self, selected_tasks)`**
    * **İşlevi:** Yedekle tıklandığında kopyalama penceresi açılmadan önce görevlerin beklediği USB'leri canlı doğrular.
    * **Parametreler:**
      * `selected_tasks`: Kullanıcının onay kutusuyla kopyalanmak üzere seçtiği görev kayıtları listesi.

---

### [ib_window_utils.py](ib_window_utils.py)

**Modül Tanımı:** ib_window_utils.py modülü işlevsel görevleri yerine getirir.

#### `Debouncer` (Sınıf)

Widget üzerindeki tekrarlayan olaylar (arama, boyutlandırma vb.) için merkezi debounce zamanlayıcı yöneticisi.

  * **`__init__(self, widget)`**
    * **İşlevi:** Belirtilen Tk widget'ına bağlı debounce yöneticisini başlatır.
    * **Parametreler:**
      * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.

  * **`schedule(self, key, delay_ms, callback, *args)`**
    * **İşlevi:** Aynı anahtarla bekleyen önceki zamanlayıcıyı iptal eder ve yeni gecikmeli çağrı planlar.
    * **Parametreler:**
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).
      * `callback`: İşlem tamamlandığında tetiklenecek geri çağırım fonksiyonu.
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

  * **`_fire(self, key, callback, args)`**
    * **İşlevi:** Zamanlayıcı tetiklendiğinde kaydı temizler ve hedef fonksiyonu çalıştırır.
    * **Parametreler:**
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
      * `callback`: İşlem tamamlandığında tetiklenecek geri çağırım fonksiyonu.
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

  * **`cancel(self, key)`**
    * **İşlevi:** Belirtilen anahtara ait bekleyen zamanlayıcıyı iptal eder.
    * **Parametreler:**
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.

  * **`cancel_all(self)`**
    * **İşlevi:** Yönetilen tüm bekleyen zamanlayıcıları iptal eder.

#### `WidgetTooltip` (Sınıf)

CustomTkinter ve Tkinter düğmeleri için başlık, kısayol, açıklama ve kod örneği gösteren koyu tema ipucu baloncuğu.

  * **`hide_all(cls)`**
    * **İşlevi:** Uygulama genelinde açık veya zamanlanmış tüm ipucu baloncuklarını kapatır.

  * **`__init__(self, widget, title, description, example, shortcut, delay_ms)`**
    * **İşlevi:** Belirtilen widget'a (ve CTk alt bileşenlerine) gecikmeli zengin hover ipucu bağlar.
    * **Parametreler:**
      * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.
      * `description`: Kategori, görev veya öğenin ayrıntılı açıklama metni.
      * `example`: Araç ipucunda (tooltip) gösterilecek opsiyonel örnek kullanım metni.
      * `shortcut`: Araç ipucu (tooltip) metninin yanında gösterilecek klavye kısayolu etiketi.
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

  * **`_bind_targets(self)`**
    * **İşlevi:** CTkButton gibi bileşik widget'larda iç kanvas/etiket geçişlerinde kırpışmayı önlemek için tüm alt öğeleri bağlar.

  * **`_cancel_timer_attr(self, attr_name)`**
    * **İşlevi:** Verilen özellikteki bekleyen Tk zamanlayıcısını güvenli biçimde iptal eder.
    * **Parametreler:**
      * `attr_name`: İptal edilecek veya aranacak nesne/sınıf öznitelik adı (`str`).

  * **`_cancel_timers(self)`**
    * **İşlevi:** Bekleyen gösterim, çıkış doğrulama ve izleme zamanlayıcılarının tümünü iptal eder.

  * **`_on_enter(self, _event)`**
    * **İşlevi:** Fare widget üzerine geldiğinde varsa başka açık/bekleyen ipuçlarını kapatıp yenisini zamanlar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_is_pointer_inside_widget(self)`**
    * **İşlevi:** Fare imlecinin gerçekte bu widget (veya alt bileşeni) üzerinde olup olmadığını doğrular.

  * **`_show_if_hovered(self)`**
    * **İşlevi:** Gecikme dolduğunda imleç hâlâ bu düğme üzerindeyse ipucunu gösterir.

  * **`_verify_still_inside(self)`**
    * **İşlevi:** Belirsiz çıkış olayından kısa süre sonra imlecin hâlâ düğmede olup olmadığını kontrol eder.

  * **`_watch_pointer(self)`**
    * **İşlevi:** İpucu açıkken kaçırılan Leave olaylarına karşı imleci hafif aralıklı olarak denetler.

  * **`_on_leave(self, _event)`**
    * **İşlevi:** Fare widget dışına çıktığında anında gizler; sınır geçişiyse kısa doğrulama zamanlar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_press(self, _event)`**
    * **İşlevi:** Düğmeye tıklandığında baloncuğu anında kapatır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_destroy(self, event)`**
    * **İşlevi:** Bağlı widget yok edilirken baloncuğu ve zamanlayıcıyı temizler.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`show_now(self, start_watchdog)`**
    * **İşlevi:** Varsa diğer açık ipucunu kapatır ve bu ipucu penceresini widget'ın altında açar.
    * **Parametreler:**
      * `start_watchdog`: Araç ipucunun fare widget dışına çıktığında otomatik kapanması için izleyici başlatılıp başlatılmayacağı (`bool`).

  * **`hide(self)`**
    * **İşlevi:** Açık olan ipucu penceresini kapatır ve bekleyen zamanlayıcıyı temizler.

#### `EntryPlaceholderVar` (Sınıf)

CustomTkinter CTkEntry'de placeholder_text görünürlüğünü bozmadan StringVar uyumlu get/set arayüzü sağlar.

  * **`__init__(self, entry, on_change)`**
    * **İşlevi:** Sarmalanacak CTkEntry nesnesini ve isteğe bağlı değer değişimi geri çağrısını kaydeder.
    * **Parametreler:**
      * `entry`: Yer tutucu davranışı korunarak sarmalanacak CTkEntry bileşeni.
      * `on_change`: set() çağrısıyla değer programatik değiştiğinde tetiklenecek isteğe bağlı geri bildirim fonksiyonu.

  * **`_is_focused(self)`**
    * **İşlevi:** Odağın bu giriş kutusunda veya içindeki yerel tk.Entry bileşeninde olup olmadığını döndürür.

  * **`get(self)`**
    * **İşlevi:** Aktif yer tutucu metnini döndürmeden giriş kutusundaki gerçek kullanıcı metnini okur.

  * **`set(self, value)`**
    * **İşlevi:** Giriş kutusunun içeriğini programatik olarak günceller ve boşsa uygun durumda placeholder'ı yeniden etkinleştirir.
    * **Parametreler:**
      * `value`: Giriş kutusuna yazılacak veya kutuyu temizleyecek yeni metin değeri.


#### Bağımsız Fonksiyonlar

* **`enable_maximize_button(window)`**
  * **İşlevi:** Windows üzerinde transient pencere başlık çubuğunda standart tam ekran (Maximize) düğmesini etkinleştirir.
  * **Parametreler:**
    * `window`: Açık olan pencere veya Toplevel diyalog nesnesi.

* **`configure_modal_dialog(window, parent, width, height, min_width, min_height, modal)`**
  * **İşlevi:** Alt pencereyi ekran sınırlarına göre kısıtlar, üst pencereye ortalar ve isteğe bağlı modal grab uygular.
  * **Parametreler:**
    * `window`: Açık olan pencere veya Toplevel diyalog nesnesi.
    * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
    * `width`: Bileşenin piksel cinsinden genişlik değeri.
    * `height`: Bileşenin piksel cinsinden yükseklik değeri.
    * `min_width`: Modal pencere için izin verilen minimum genişlik (piksel).
    * `min_height`: Modal pencere için izin verilen minimum yükseklik (piksel).
    * `modal`: Pencerenin `grab_set` ile modal (üst pencereyi kilitleyen) açılıp açılmayacağını belirler (`bool`).

* **`release_modal_grab(window, parent)`**
  * **İşlevi:** Modal pencere kapatılırken grab kilidini serbest bırakır ve üst pencere modal ise kilidi geri yükler.
  * **Parametreler:**
    * `window`: Açık olan pencere veya Toplevel diyalog nesnesi.
    * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

* **`safe_after(widget, delay_ms, callback, *args)`**
  * **İşlevi:** Widget hâlâ yaşıyorsa güvenli biçimde after zamanlayıcısı planlar; TclError/RuntimeError yakalar.
  * **Parametreler:**
    * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.
    * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).
    * `callback`: İşlem tamamlandığında tetiklenecek geri çağırım fonksiyonu.
    * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

* **`clear_treeview(tree)`**
  * **İşlevi:** Treeview içindeki tüm satırları tek Tcl çağrısıyla hızlı biçimde temizler.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.

* **`populate_mtp_subfolders_in_tree(tree, parent_id, folder_obj, folder_icon, is_real_folder_fn, has_subfolders_fn, is_excluded_fn)`**
  * **İşlevi:** COM klasör nesnesinin alt klasörlerini lazy dummy düğümlerle ortak biçimde Treeview'e yükler.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
    * `parent_id`: Alt klasör düğümlerinin ekleneceği üst Treeview düğüm kimliği.
    * `folder_obj`: İçeriği taranacak veya alt klasörü aranacak Windows Shell COM klasör nesnesi.
    * `folder_icon`: Ağaç düğümlerine atanacak klasör simgesi görseli.
    * `is_real_folder_fn`: Shell COM öğesinin gerçek bir klasör olup olmadığını doğrulayan fonksiyon.
    * `has_subfolders_fn`: Bir MTP klasörünün alt klasör içerip içermediğini kontrol eden fonksiyon.
    * `is_excluded_fn`: Bir klasörün sistem veya hariç tutulan klasör olup olmadığını kontrol eden fonksiyon.

* **`create_styled_treeview(parent, columns, style_name, font_size, heading_font_size, rowheight, show, selectmode, bg, fg, heading_bg, heading_fg, xscroll)`**
  * **İşlevi:** Stilli, kaydırma çubuklu bir ttk.Treeview bileşeni ve kapsayıcı çerçevesini oluşturur.
  * **Parametreler:**
    * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
    * `columns`: Treeview içinde oluşturulacak sütun tanımları listesi veya demeti.
    * `style_name`: Oluşturulacak Treeview bileşenine atanacak `ttk.Style` stil adı.
    * `font_size`: Bileşende veya sözdizimi etiketinde kullanılacak yazı tipi punto boyutu (`int`).
    * `heading_font_size`: Treeview sütun başlığı yazı tipi punto boyutu (`int`).
    * `rowheight`: Treeview tablo satırlarının piksel cinsinden yüksekliği (`int`).
    * `show`: Treeview başlık/ağaç sütun görünürlük seçeneği (`"headings"` veya `"tree headings"`).
    * `selectmode`: Treeview seçim modu (`"extended"`, `"browse"` vb.).
    * `bg`: Treeview satırları ve gövdesi için arka plan renk kodu (Hex).
    * `fg`: Treeview hücre metinleri için ön plan renk kodu (Hex).
    * `heading_bg`: Treeview sütun başlıklarının arka plan renk kodu (Hex).
    * `heading_fg`: Treeview sütun başlıklarının metin renk kodu (Hex).
    * `xscroll`: Treeview bileşenine bağlanacak yatay kaydırma çubuğu (`Scrollbar`) referansı.

* **`bind_treeview_sort(tree, col_titles, sort_key_fn)`**
  * **İşlevi:** Treeview sütun başlıklarına tıklanınca ▲/▼ göstergeli sıralama bağlar.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
    * `col_titles`: Sütun anahtarlarını görünen başlık metinlerine eşleyen sözlük.
    * `sort_key_fn`: Treeview sütun sıralamasında hücre metnini sıralama anahtarına dönüştüren fonksiyon.

* **`_match_windows_outer_rect(window, parent)`**
  * **İşlevi:** Windows üzerinde alt pencerenin dış çerçevesini (menü/başlık dahil) ana pencereyle piksel piksel eşitler.
  * **Parametreler:**
    * `window`: Boyut ve konumu eşitlenecek alt pencere (`CTkToplevel`) nesnesi.
    * `parent`: Referans alınacak ana pencere nesnesi.

* **`sync_window_to_parent(window, parent, fallback_geometry)`**
  * **İşlevi:** Alt pencereyi ana pencereyle aynı koordinat, genişlik, yükseklik ve tam ekran durumuna hizalar.
  * **Parametreler:**
    * `window`: Açık olan pencere veya Toplevel diyalog nesnesi.
    * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
    * `fallback_geometry`: Ana pencere geometrisi alınamadığında kullanılacak varsayılan `WxH+X+Y` pencere boyutu.

* **`load_saved_font_size(db, setting_key, default, min_size, max_size)`**
  * **İşlevi:** Veritabanındaki kayıtlı yazı tipi boyutunu güvenli sınırlar içinde okur.
  * **Parametreler:**
    * `db`: Ayarın okunacağı `BackupDatabase` örneği.
    * `setting_key`: Veritabanı ayarlar tablosundaki anahtar adı.
    * `default`: Anahtar bulunamadığında döndürülecek varsayılan değer.
    * `min_size`: İzin verilen minimum yazı tipi boyutu.
    * `max_size`: İzin verilen maksimum yazı tipi boyutu.

* **`save_font_size(db, setting_key, size)`**
  * **İşlevi:** Seçilen yazı tipi boyutunu veritabanı ayarlarına kalıcı olarak kaydeder.
  * **Parametreler:**
    * `db`: Ayarın yazılacağı `BackupDatabase` örneği.
    * `setting_key`: Veritabanı ayarlar tablosundaki anahtar adı.
    * `size`: Boyut, punto veya piksel büyüklüğü değeri.

* **`bind_treeview_checkboxes(tree, on_toggle_row, check_col)`**
  * **İşlevi:** Treeview satırlarına tıklama ve Space tuşu ile checkbox değiştirme olaylarını bağlar.
  * **Parametreler:**
    * `tree`: Checkbox olaylarının bağlanacağı `ttk.Treeview` bileşeni.
    * `on_toggle_row`: Satır kimliği (`row_id`) alarak seçimi tersine çeviren geri çağırma fonksiyonu.
    * `check_col`: Yalnızca belirli bir sütuna tıklandığında tetiklenmesi istenirse sütun kimliği (ör. `"#1"`).

* **`bind_treeview_column_widths(tree, db, setting_key)`**
  * **İşlevi:** Treeview sütun genişliklerini veritabanından yükler (sütun kümesi birebir eşleşiyorsa) ve kullanıcı değiştirdiğinde tüm sütunları kaydeder.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
    * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.
    * `setting_key`: Treeview sütun genişliklerinin veritabanında saklanacağı ayar anahtarı.

* **`attach_tooltip(widget, title, description, example, shortcut, delay_ms)`**
  * **İşlevi:** Verilen widget'a zengin koyu tema hover ipucu (WidgetTooltip) bağlar ve nesnesini döndürür.
  * **Parametreler:**
    * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.
    * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.
    * `description`: Kategori, görev veya öğenin ayrıntılı açıklama metni.
    * `example`: Araç ipucunda (tooltip) gösterilecek opsiyonel örnek kullanım metni.
    * `shortcut`: Araç ipucu (tooltip) metninin yanında gösterilecek klavye kısayolu etiketi.
    * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

---

### [ib_properties_charts.py](ib_properties_charts.py)

**Modül Tanımı:** ib_properties_charts.py modülü işlevsel görevleri yerine getirir.

#### `PropertiesChartRenderer` (Sınıf)

Klasör Özellikleri için Tkinter Canvas üzerinde koyu temalı Halka, Yatay Bar, Yaş ve İnteraktif Treemap çizer.

  * **`_draw_empty(canvas, title, msg)`**
    * **İşlevi:** Veri olmadığında grafik alanında bilgilendirici boş durum metni çizer.
    * **Parametreler:**
      * `canvas`: Çizim ve render işlemlerinin yapıldığı Canvas bileşeni.
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.
      * `msg`: Gösterilecek hata veya bilgilendirme mesajı.

  * **`draw_type_donut(cls, canvas, type_bytes, total_bytes)`**
    * **İşlevi:** İçerik türlerinin bayt bazlı dağılımını halka grafik ve lejand olarak çizer.
    * **Parametreler:**
      * `canvas`: Çizim ve render işlemlerinin yapıldığı Canvas bileşeni.
      * `type_bytes`: İçerik türü bazlı toplam bayt sözlüğü.
      * `total_bytes`: Klasörün toplam bayt boyutu.

  * **`draw_subfolders_bar(cls, canvas, subfolders_map, total_bytes)`**
    * **İşlevi:** En çok yer kaplayan ilk 7 alt klasörü yatay bar grafik olarak çizer.
    * **Parametreler:**
      * `canvas`: Çizim ve render işlemlerinin yapıldığı Canvas bileşeni.
      * `subfolders_map`: 1. seviye alt klasörlerin dosya sayısı ve bayt sözlüğü.
      * `total_bytes`: Klasörün toplam bayt boyutu.

  * **`draw_age_bar(cls, canvas, age_buckets)`**
    * **İşlevi:** Dosya yaşı dağılımını sütun grafik olarak çizer.
    * **Parametreler:**
      * `canvas`: Çizim ve render işlemlerinin yapıldığı Canvas bileşeni.
      * `age_buckets`: Yaş dilimlerine göre `[dosya_sayısı, toplam_bayt]` sözlüğü.

  * **`draw_treemap(cls, canvas, stats, hover_cb, click_cb)`**
    * **İşlevi:** En büyük alt klasörleri ve dosya gruplarını etkileşimli ve tıklanabilir Treemap dikdörtgenleri olarak çizer.
    * **Parametreler:**
      * `canvas`: Çizim ve render işlemlerinin yapıldığı Canvas bileşeni.
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.
      * `hover_cb`: Fare Treemap kutusu üzerine geldiğinde bilgi metni güncelleyen geri çağırım fonksiyonu.
      * `click_cb`: Bir Treemap kutusuna sol tıklandığında `node_info` sözlüğüyle çağrılacak isteğe bağlı geri çağırım fonksiyonu (varsayılan `None`).

  * **`_slice_treemap(cls, items, x, y, w, h, out_rects)`**
    * **İşlevi:** Özyinelemeli ikiye bölme (Binary/Slice) ile orantılı Treemap dikdörtgenleri hesaplar.
    * **Parametreler:**
      * `items`: `(etiket, bayt, dosya_sayısı)` demetleri listesi.
      * `x`: Yatay eksendeki piksel veya nokta koordinatı.
      * `y`: Düşey eksendeki piksel veya nokta koordinatı.
      * `w`: Dikdörtgen alanın piksel genişliği.
      * `h`: Dikdörtgen alanın piksel yüksekliği.
      * `out_rects`: Hesaplanan Treemap dikdörtgenlerinin eklendiği çıktı listesi.

---

### [ib_properties_dialog.py](ib_properties_dialog.py)

**Modül Tanımı:** Seçili klasör(ler) ve tüm alt klasörleri için canlı ilerleme göstergeli toplam dosya sayısı, boyut, tür ve tarih özeti penceresini içeren modüldür.

#### `FolderPropertiesDialog` (Sınıf)

Seçili klasör(ler) ve tüm alt klasörleri için canlı ilerlemeli toplam özellikler penceresidir.

  * **`__init__(self, parent, app_ref, selected_items, parent_parts_override, base_local_path_override)`**
    * **İşlevi:** Klasör özellikleri penceresini başlatır ve arka plan taramasını tetikler.
    * **Parametreler:**
      * `parent`: Bu pencereyi açan üst pencere nesnesi.
      * `app_ref`: Ana `MobileFileExplorer` uygulama referansı.
      * `selected_items`: Sağ listeden veya ağaçtan seçilen öğelerin bilgi sözlükleri listesi.
      * `parent_parts_override`: Soldaki ağaçtan açıldığında üst klasör yol dizisini geçersiz kılar.
      * `base_local_path_override`: Soldaki ağaçtan açıldığında yerel üst klasör yolunu geçersiz kılar.

  * **`build_ui(self)`**
    * **İşlevi:** Pencere başlığı, ilerleme çubuğu, 4 sekmeli gövde ve kapat butonunu oluşturur.

  * **`on_close(self)`**
    * **İşlevi:** Pencere kapatılırken devam eden taramayı durdurur ve pencereyi kapatır.

  * **`start_scan(self)`**
    * **İşlevi:** Klasör taramasını arka plan iş parçacığında başlatır.

  * **`_maybe_post_progress(self, stats, force)`**
    * **İşlevi:** Arayüzü yormadan belirli aralıklarla canlı istatistik (ve tamamlanınca scanned_files) güncellemesi gönderir.
    * **Parametreler:**
      * `stats`: Anlık tarama sayaçlarını tutan sözlük.
      * `force`: Zaman aralığına bakmadan son güncellemeyi zorunlu gönderip göndermeyeceği.

  * **`_build_simulation_config(self)`**
    * **İşlevi:** Ana ekrandaki aktif profil veya manuel maskeden simülasyon ayar sözlüğü oluşturur.

  * **`_scan_worker(self)`**
    * **İşlevi:** Seçili klasör ve dosyaları tarayıp sonuçları arayüze gönderir.

  * **`_fmt_num(val)`**
    * **İşlevi:** Sayıyı binlik ayıracı nokta olacak şekilde biçimlendirir.
    * **Parametreler:**
      * `val`: Atanacak sayısal veya metinsel değer.

  * **`_apply_stats_to_ui(self, stats, finished)`**
    * **İşlevi:** Hesaplanan istatistikleri penceredeki etiketlere ve ilerleme çubuğuna yazar.
    * **Parametreler:**
      * `stats`: Arayüze yazılacak anlık veya nihai istatistik sözlüğü.
      * `finished`: Tarama işleminin tamamlanıp tamamlanmadığı.

  * **`_get_export_meta(self)`**
    * **İşlevi:** Dışa aktarım için klasör başlığı ve konum metnini döndürür.

  * **`_copy_summary_to_clipboard(self)`**
    * **İşlevi:** Tarama özetini Windows panosuna kopyalar.

  * **`_export_properties_csv(self)`**
    * **İşlevi:** Tarama sonuçlarını CSV dosyasına kaydeder.

  * **`_export_properties_html(self)`**
    * **İşlevi:** Tarama sonuçlarını HTML raporuna kaydeder ve kullanıcı isterse tarayıcıda açar.

  * **`_parse_item_date(raw_date, mtime_ts)`**
    * **İşlevi:** Öğe zaman damgasını veya tarih metnini (mtime_ts, 'YYYY-AA-GG SS:DD') çiftine dönüştürür.
    * **Parametreler:**
      * `raw_date`: Öğeye ait ham tarih metni (`YYYY-AA-GG SS:DD`, `GG.AA.YYYY SS:DD` vb.).
      * `mtime_ts`: Öğenin varsa Unix zaman damgası (saniye cinsinden).

  * **`_resolve_file_item_metadata(cls, item, base_local_path)`**
    * **İşlevi:** Tekil dosya öğesinin boyut, tarih, tür, gizlilik ve yol bilgilerini yerel disk (os.stat) öncelikli çözümler.
    * **Parametreler:**
      * `item`: Özellikleri çözümlenecek dosya öğesi sözlüğü (`name`, `full_path`, `size_bytes`, `date`, `type` vb.).
      * `base_local_path`: Öğenin bulunduğu yerel klasör yolu (öğe `full_path` taşımıyorsa kullanılır).

---

### [ib_properties_tabs.py](ib_properties_tabs.py)

**Modül Tanımı:** ib_properties_tabs.py modülü işlevsel görevleri yerine getirir.

#### `PropertiesTabsMixin` (Sınıf)

Klasör Özellikleri penceresinin 4 sekmeli arayüzünü oluşturan ve güncelleyen Mixin sınıfı.

  * **`_build_properties_tabs(self)`**
    * **İşlevi:** 4 sekmeli CTkTabview yapısını oluşturur ve sekmeleri yerleştirir.

  * **`_build_summary_tab(self, parent)`**
    * **İşlevi:** 1. Sekme: Temel istatistik kartı, yaş/boyut grupları ve sağlık sayaçları.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_build_charts_tab(self, parent)`**
    * **İşlevi:** 2. Sekme: Halka, Yatay Bar, Dosya Yaşı grafikleri ve İnteraktif Treemap görünümünü oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_on_chart_mode_changed(self, value)`**
    * **İşlevi:** Grafik alt görünümünü (Özet Grafikler / Treemap) değiştirir ve yeniden çizer.
    * **Parametreler:**
      * `value`: Atanacak veya güncellenecek özellik değeri.

  * **`_schedule_chart_redraw(self)`**
    * **İşlevi:** Pencere yeniden boyutlandırmasında grafik çizimini kısa gecikmeyle tek seferde tetikler.

  * **`_redraw_active_charts(self)`**
    * **İşlevi:** Son tarama verisi mevcutsa aktif grafik sekmesini yeniden çizer.

  * **`_render_properties_charts(self, stats)`**
    * **İşlevi:** Tarama istatistiklerini 2. sekmedeki tüm Canvas grafiklerine çizer.
    * **Parametreler:**
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.

  * **`_create_prop_treeview(self, parent, cols_spec, height)`**
    * **İşlevi:** Klasör özellikleri sekmeleri için koyu temalı kaydırılabilir Treeview üretir.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `cols_spec`: `(id, başlık, genişlik, hizalama)` sütun tanımları listesi.
      * `height`: Bileşenin piksel cinsinden yükseklik değeri.

  * **`_build_largest_tab(self, parent)`**
    * **İşlevi:** 3. Sekme: Doğrudan alt klasörler ve Top 50 En Büyük Dosya tablolarını oluşturur.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_build_extensions_tab(self, parent)`**
    * **İşlevi:** 4. Sekme: Uzantı kırılımı tablosu ve sağlık/çift dosya alanı.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.

  * **`_on_ext_sub_changed(self, value)`**
    * **İşlevi:** 4. sekmedeki alt görünümü (Uzantılar / Sağlık / Çift Dosyalar) değiştirir.
    * **Parametreler:**
      * `value`: Atanacak veya güncellenecek özellik değeri.

  * **`_refresh_health_table(self)`**
    * **İşlevi:** Sağlık detayları tablosunu seçili filtreye göre doldurur.

  * **`_start_duplicate_scan(self)`**
    * **İşlevi:** Seçili yerel klasör ve dosyalarda çift dosya taramasını arka planda başlatır.

  * **`_fmt_size_tr(size_bytes)`**
    * **İşlevi:** Bayt boyutunu binlik (.) ve 2 basamak ondalık (,) ayracıyla biçimlendirir.
    * **Parametreler:**
      * `size_bytes`: Biçimlendirilecek bayt cinsinden boyut değeri.

  * **`_fmt_pct_tr(pct)`**
    * **İşlevi:** Yüzde değerini 2 basamak kuruş ayracıyla biçimlendirir.
    * **Parametreler:**
      * `pct`: Biçimlendirilecek yüzde oranı (`0.0 - 100.0`).

  * **`_populate_duplicate_results(self, groups, wasted_bytes)`**
    * **İşlevi:** Bulunan çift dosya gruplarını tabloya ve durum etiketine yazar.
    * **Parametreler:**
      * `groups`: `(kısa_hash, bayt_boyutu, dosya_yolları)` demetlerinden oluşan çift dosya grupları listesi.
      * `wasted_bytes`: Çift kopyaların kapladığı gereksiz toplam bayt miktarı.

  * **`_on_top_file_double_click(self, _event)`**
    * **İşlevi:** En büyük dosyalar tablosunda yerel bir dosyaya çift tıklandığında varsayılan uygulamayla açar.
    * **Parametreler:**
      * `_event`: Tkinter çift tıklama olay nesnesi.

  * **`_populate_detail_tables(self, stats)`**
    * **İşlevi:** Tarama tamamlandığında Alt Klasörler, Top 50 Dosya ve Uzantılar tablolarını doldurur.
    * **Parametreler:**
      * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.

  * **`_on_treemap_box_clicked(self, node_info)`**
    * **İşlevi:** İnteraktif TreeMap kutusuna tıklandığında o kutunun dosyalarını gösteren detay penceresini açar.
    * **Parametreler:**
      * `node_info`: Tıklanan Treemap kutusunun etiket, boyut, dosya sayısı ve kapsam bilgilerini taşıyan ve `TreeMapDetailDialog` penceresine aktarılan sözlük.

---

### [ib_report_charts.py](ib_report_charts.py)

**Modül Tanımı:** Tkinter Canvas üzerinde koyu temaya uyumlu sütun, halka (donut), yığılmış bar, yatay bar ve ortam hız karşılaştırma grafiklerini çizen modüldür.

#### `ReportChartRenderer` (Sınıf)

Tkinter Canvas üzerinde koyu temaya uyumlu sütun, halka, yığılmış bar ve yatay bar grafiklerini çizen sınıf.

  * **`_draw_empty_state(canvas, width, height, title, msg)`**
    * **İşlevi:** Veri olmadığında grafik alanında bilgilendirici boş durum mesajı çizer.
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `width`: Tuval genişliği (piksel).
      * `height`: Tuval yüksekliği (piksel).
      * `title`: Grafik başlığı metni.
      * `msg`: Gösterilecek boş durum bilgi mesajı.

  * **`draw_vertical_bar_chart(cls, canvas, items, title, value_key, label_key, sub_key, value_formatter, bar_color)`**
    * **İşlevi:** Dikey sütun/trend grafiği çizer (Zaman serisi, yıllık medya tüneli ve hız trendi için).
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `items`: Grafik sütun verilerini içeren sözlük listesi.
      * `title`: Grafik başlığı metni.
      * `value_key`: Sayısal değerin okunacağı sözlük anahtarı.
      * `label_key`: Alt eksen etiketinin okunacağı sözlük anahtarı.
      * `sub_key`: Sütun üstü ek bilgi anahtarı.
      * `value_formatter`: Sayısal değeri metne dönüştüren biçimlendirme fonksiyonu.
      * `bar_color`: Varsayılan sütun rengi (hex).

  * **`draw_donut_chart(cls, canvas, slices, title, center_title, value_formatter)`**
    * **İşlevi:** Sağ tarafında açıklamalı lejandı olan halka (donut) grafiği çizer.
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `slices`: Dilim verilerini içeren sözlük listesi.
      * `title`: Grafik başlığı metni.
      * `center_title`: Halka ortasında gösterilecek özet metin.
      * `value_formatter`: Dilim değerlerini biçimlendiren fonksiyon.

  * **`draw_horizontal_bar_chart(cls, canvas, items, title, value_key, label_key, count_key, value_formatter)`**
    * **İşlevi:** Yatay orantısal çubuk grafiği çizer (En aktif klasörler, uzantılar, cihaz ve profil payları için).
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `items`: Yatay çubuk verilerini içeren sözlük listesi.
      * `title`: Grafik başlığı metni.
      * `value_key`: Çubuk uzunluğunu belirleyen sayısal anahtar.
      * `label_key`: Sol etiket metni anahtarı.
      * `count_key`: Dosya adedi bilgisini içeren anahtar.
      * `value_formatter`: Boyut/değer biçimlendirme fonksiyonu.

  * **`draw_stacked_savings_chart(cls, canvas, outcome, title)`**
    * **İşlevi:** Yeni, Güncellenen, Atlanan (Tasarruf) ve Filtrelenen dosya dağılımını hem Adet hem Boyut olarak yığılmış çubukla çizer.
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `outcome`: Oturum sonuç toplamlarını içeren veri sözlüğü.
      * `title`: Grafik başlığı metni.

  * **`draw_environment_comparison_chart(cls, canvas, env_map, title)`**
    * **İşlevi:** MTP (Telefon) ile DISK (Yerel Disk / USB) ortamlarının aktarım hızını ve dosya başı süresini karşılaştırır.
    * **Parametreler:**
      * `canvas`: Çizim yapılacak Tkinter Canvas nesnesi.
      * `env_map`: `'MTP'` ve `'DISK'` ortamlarının hız istatistiklerini içeren sözlük.
      * `title`: Grafik başlığı metni.

---

### [ib_report_dialog.py](ib_report_dialog.py)

**Modül Tanımı:** Ana ekrandaki `Genel -> Rapor` menüsünden açılan, 6 sekmeli grafiksel ve tablosal raporlama merkezini yöneten pencere modülüdür.

#### `ReportsDialog` (Sınıf)

Veritabanındaki yedekleme geçmişinden grafiksel ve tablosal analiz raporları sunan pencere.

  * **`__init__(self, parent, db)`**
    * **İşlevi:** Rapor penceresini başlatır ve verileri yükler.
    * **Parametreler:**
      * `parent`: Ana uygulama penceresi referansı.
      * `db`: `BackupDatabase` veritabanı nesnesi.

  * **`get_active_device_filter_code(self)`**
    * **İşlevi:** Filtre açılır listesindeki seçimi veritabanı sorgu koduna ('ALL', 'MTP', 'DISK', 'HYBRID') çevirir.

  * **`build_ui(self)`**
    * **İşlevi:** Üst filtre/KPI barını ve 6 rapor sekmesini oluşturur.

  * **`_create_kpi_card(self, parent, title, default_val, bg_color, title_color)`**
    * **İşlevi:** Üst barda tek bir KPI özet kartı oluşturur ve değer etiketini döndürür.
    * **Parametreler:**
      * `parent`: Kartın yerleştirileceği üst çerçeve.
      * `title`: Kart başlığı metni.
      * `default_val`: Başlangıçta gösterilecek varsayılan değer metni.
      * `bg_color`: Kartın arka plan rengi.
      * `title_color`: Başlık metninin rengi.

  * **`_create_canvas_card(self, parent, row, col, columnspan)`**
    * **İşlevi:** Grid yerleşimi içinde koyu temalı bir Tkinter Canvas grafik kartı oluşturur.
    * **Parametreler:**
      * `parent`: Grafik kartının ekleneceği sekme çerçevesi.
      * `row`: Grid satır indeksi.
      * `col`: Grid sütun indeksi.
      * `columnspan`: Yatayda kaplayacağı sütun sayısı.

  * **`_build_tab_time_charts(self)`**
    * **İşlevi:** Sekme 1: Zamana göre hacim, işlem başarı oranı ve akıllı yedekleme tasarrufu grafiklerini oluşturur.

  * **`_build_tab_category_charts(self)`**
    * **İşlevi:** Sekme 2: Dosya kategorisi, uzantı, en aktif kaynak klasörler ve medya yılı grafiklerini oluşturur.

  * **`_build_tab_speed_charts(self)`**
    * **İşlevi:** Sekme 3: MTP vs Disk hız karşılaştırması, oturum hız trendi, cihaz ve profil payı grafiklerini oluşturur.

  * **`refresh_all_reports(self)`**
    * **İşlevi:** Tüm KPI kartlarını, grafikleri ve tabloları güncel veritabanı verileriyle yeniler.

  * **`_on_report_tab_changed(self)`**
    * **İşlevi:** Kullanıcı başka bir rapor sekmesine geçtiğinde sekme verisini tembel (lazy) olarak yükler.

  * **`_ensure_tab_loaded(self, tab_name)`**
    * **İşlevi:** Belirtilen rapor sekmesi henüz yüklenmediyse ilgili grafik veya tabloyu doldurur.
    * **Parametreler:**
      * `tab_name`: İlk kez görüntülendiğinde içeriği tembel yüklenecek rapor sekmesi adı.

  * **`_redraw_tab_time_charts(self, use_cache)`**
    * **İşlevi:** Sekme 1'deki zaman ve oturum sonuç grafiklerini (boyutlandırmada önbellekten) yeniden çizer.
    * **Parametreler:**
      * `use_cache`: Yeniden boyutlandırma sırasında sorgu yerine önbellekteki grafik verisinin kullanılıp kullanılmayacağını belirler (`bool`).

  * **`_redraw_tab_category_charts(self, use_cache)`**
    * **İşlevi:** Sekme 2'deki kategori, uzantı, kaynak klasör ve medya yılı grafiklerini (boyutlandırmada önbellekten) çizer.
    * **Parametreler:**
      * `use_cache`: Yeniden boyutlandırma sırasında sorgu yerine önbellekteki grafik verisinin kullanılıp kullanılmayacağını belirler (`bool`).

  * **`_redraw_tab_speed_charts(self, use_cache)`**
    * **İşlevi:** Sekme 3'teki MTP vs USB vs Disk hız karşılaştırması, oturum hız trendi, cihaz ve profil payı grafiklerini çizer.
    * **Parametreler:**
      * `use_cache`: Yeniden boyutlandırma sırasında sorgu yerine önbellekteki grafik verisinin kullanılıp kullanılmayacağını belirler (`bool`).

---

### [ib_report_tables.py](ib_report_tables.py)

**Modül Tanımı:** Rapor penceresindeki tablosal rapor sekmelerini (Oturum Geçmişi Master-Detail, Veri Akış Matrisi, Hedef Disk Güncellik, Profil Sağlığı ve En Büyük 100 Dosya) oluşturan ve dolduran Mixin modülüdür.

#### `ReportTablesMixin` (Sınıf)

Rapor penceresinin tablosal rapor sekmelerini oluşturan ve verilerle dolduran Mixin sınıfı.

  * **`_create_styled_treeview(self, parent, columns_spec, height)`**
    * **İşlevi:** Verilen sütun tanımlarına göre kaydırma çubuklu bir Treeview tablosu oluşturur.
    * **Parametreler:**
      * `parent`: Tablonun yerleştirileceği üst çerçeve.
      * `columns_spec`: Sütun kimliği, başlığı, genişliği ve hizalamasını içeren demet listesi.
      * `height`: Tablonun görünür satır yüksekliği.

  * **`_build_tab_sessions_table(self)`**
    * **İşlevi:** Sekme 4: Yedekleme oturumları geçmişini ve seçilen oturumun dosya detaylarını (Master-Detail) oluşturur.

  * **`_build_tab_matrix_and_health(self)`**
    * **İşlevi:** Sekme 5: Kaynak->Hedef Veri Akış Matrisi, Hedef Disk Güncellik/Doluluk ve Profil Sağlığı tablolarını oluşturur.

  * **`_build_tab_largest_files(self)`**
    * **İşlevi:** Sekme 6: Bugüne kadar yedeklenen en büyük 100 dosyanın tablosunu oluşturur.

  * **`_populate_sessions_table(self, dev_code)`**
    * **İşlevi:** Sekme 4'teki oturumlar tablosunu doldurur ve ilk oturumu otomatik seçer.
    * **Parametreler:**
      * `dev_code`: Seçili kaynak cihaz türü filtre kodu.

  * **`on_session_row_selected(self, event)`**
    * **İşlevi:** Oturum tablosundan bir satır seçildiğinde alt tabloda o oturumun dosyalarını listeler.
    * **Parametreler:**
      * `event`: Treeview seçim olayı nesnesi.

  * **`_populate_matrix_and_health_tables(self)`**
    * **İşlevi:** Sekme 5'teki Veri Akış Matrisi, Hedef Sürücü Güncellik ve Profil Sağlığı tablolarını doldurur.

  * **`_populate_largest_files_table(self, dev_code)`**
    * **İşlevi:** Sekme 6'daki En Büyük 100 Dosya tablosunu doldurur.
    * **Parametreler:**
      * `dev_code`: Seçili kaynak cihaz türü filtre kodu.

---

### [ib_restore_actions.py](ib_restore_actions.py)

**Modül Tanımı:** ib_restore_actions.py modülü işlevsel görevleri yerine getirir.

#### `RestoreActionsMixin` (Sınıf)

Geri Dön penceresinde eski versiyon silme, geri yükleme ve oturum açıklaması aksiyonlarını yöneten Mixin sınıfı.

  * **`show_sessions_context_menu(self, event)`**
    * **İşlevi:** Geri Dön tarih tablosunda sağ tıklandığında 'Yedek için Açıklama Hazırla' menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tık fare olayı nesnesi.

  * **`_extract_session_note_first_line(notes_md)`**
    * **İşlevi:** Yedek oturumu Markdown açıklamasının ilk boş olmayan satırını başlık işaretlerinden arındırarak döndürür.
    * **Parametreler:**
      * `notes_md`: Oturumun kayıtlı Markdown açıklama metni.

  * **`_update_session_note_banner(self, session_dict)`**
    * **İşlevi:** Seçili yedek oturumunun açıklaması varsa ilk satırını sağ tablo başlığının üzerinde parlak yeşil şeritte gösterir.
    * **Parametreler:**
      * `session_dict`: Seçili yedekleme oturumu sözlüğü (`None` ise şerit gizlenir).

  * **`on_session_row_double_click(self, event)`**
    * **İşlevi:** Tarih tablosu satırına çift tıklandığında kayıtlı açıklama varsa MD önizlemesini, yoksa satır detayını açar.
    * **Parametreler:**
      * `event`: Çift tık fare olayı nesnesi.

  * **`open_selected_session_notes_dialog(self, rid, force_preview)`**
    * **İşlevi:** Tarih tablosundaki seçili yedekleme oturumu için MD açıklama editörünü açar ve kayıt sonrası satır ile yeşil şeridi günceller.
    * **Parametreler:**
      * `rid`: Tarih tablosundaki hedef satır kimliği (`None` ise mevcut seçili satır kullanılır).
      * `force_preview`: `True` ise MD penceresini zorunlu olarak önizleme (`read_only=True`) modunda açar.

  * **`delete_versions_before_cutoff_action(self)`**
    * **İşlevi:** Belirtilen tarihten önceki versiyonları önizleme ve onay sonrasında _ib_versions klasöründen siler.

  * **`_on_versions_deleted_ui(self, deleted_count, freed_bytes, error_msg)`**
    * **İşlevi:** Arka planda yürütülen eski versiyon silme işlemi tamamlandığında arayüzü yeniler.
    * **Parametreler:**
      * `deleted_count`: Başarıyla silinen eski dosya sürümü sayısı (`int`).
      * `freed_bytes`: Eski sürümlerin temizlenmesiyle kazanılan bayt cinsinden disk alanı (`int`).
      * `error_msg`: İşlem başarısız olduğunda veya hata oluştuğunda iletilen hata açıklaması.

  * **`_collect_selected_restore_entries(self)`**
    * **İşlevi:** Aktif sekmeye göre kullanıcının geri yüklemek üzere seçtiği sürüm kayıtlarını döndürür.

  * **`_get_active_restore_context_label(self)`**
    * **İşlevi:** Etki önizleme başlığı için aktif sekmeden seçili dosya veya oturum bilgisini döndürür.

  * **`execute_restore_action(self, to_custom_folder)`**
    * **İşlevi:** Seçilen versiyon dosyaları için hedef doğrulaması yapar ve Etki Önizleme (Dry-Run) penceresini açar.
    * **Parametreler:**
      * `to_custom_folder`: Geri dönüşün orijinal hedef yerine kullanıcının seçtiği özel klasöre yapılıp yapılmayacağını belirler (`bool`).

  * **`_check_restore_target_online(self, entries)`**
    * **İşlevi:** Seçili yedekleme oturumunun hedef diskinin takılı olup olmadığını kontrol eder ve erişilebilir kayıtları döndürür.
    * **Parametreler:**
      * `entries`: Hedef disk veya USB erişilebilirliği denetlenecek ve çevrimiçi olanları filtrelenecek geri yükleme sürüm kaydı sözlüklerinin listesi.

---

### [ib_restore_dialog.py](ib_restore_dialog.py)

**Modül Tanımı:** Profillerin ve dosyaların yedeklendiği tarih-saatleri veritabanından çevrimdışı listeleyen, seçilen sürümü ana hedefe kopyalayarak geri döndüren ve belirtilen tarihten önceki versiyonları silen pencere modülüdür.

#### `RestoreVersionDialog` (Sınıf)

Profillerin ve dosyaların yedeklendiği tarih-saatleri veritabanından listeleyen, kopyalayarak geri döndüren ve eski sürümleri temizleyen penceredir.

  * **`__init__(self, parent, db, initial_profile_name, initial_file_filter)`**
    * **İşlevi:** Geri Dön / Versiyon Yönetimi penceresini başlatır.
    * **Parametreler:**
      * `parent`: Ana uygulama penceresi referansı.
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `initial_profile_name`: Açılışta seçili gelecek profil adı.
      * `initial_file_filter`: Açılışta dosya arama kutusuna yazılacak filtre metni.

  * **`build_ui(self)`**
    * **İşlevi:** Üst profil/durum çubuğunu, Çift Modlu (Dosya & Tarih-Saat) sekmeleri ve alt Tarih Bazlı Silme / Geri Dönüş barını oluşturur.

  * **`get_selected_profile_name(self)`**
    * **İşlevi:** ComboBox'ta seçili olan profil adını döndürür (Manuel mod ise boş dize).

  * **`reload_profiles_and_data(self)`**
    * **İşlevi:** Profilleri ve versiyon özetlerini veritabanından çevrimdışı yükler.

  * **`on_profile_selection_changed(self)`**
    * **İşlevi:** Profil seçimi değiştiğinde disk durum rozetini, dosya kataloğunu ve oturum listesini günceller.

  * **`refresh_catalog_files_table(self)`**
    * **İşlevi:** Soldaki yedeklenmiş dosyalar tablosunu veritabanından filtreleyerek doldurur.

  * **`clear_timeline_table(self)`**
    * **İşlevi:** Sağdaki dosya zaman çizelgesi tablosunu temizler.

  * **`on_catalog_file_selected(self, _event)`**
    * **İşlevi:** Soldan bir dosya seçildiğinde o dosyanın bugüne kadar yedeklendiği tüm tarih ve saatleri listeler.
    * **Parametreler:**
      * `_event`: Treeview satır seçimi olay nesnesi.

  * **`on_timeline_row_selected(self, _event)`**
    * **İşlevi:** Dosya sürüm satırı seçildiğinde tarih bilgisini isterse kolay silme için hazır tutar.
    * **Parametreler:**
      * `_event`: Treeview satır seçimi olay nesnesi.

  * **`refresh_sessions_table(self)`**
    * **İşlevi:** 2. sekmedeki profil yedekleme oturumlarını (tarih ve saatleri) veritabanından doldurur.

  * **`_populate_session_items_tree(self, items, dt_str, pit_mode)`**
    * **İşlevi:** Hesaplanan oturum dosya listesini sağdaki tabloya doldurur ve uygun satırları seçer.
    * **Parametreler:**
      * `items`: Tabloya yerleştirilecek oturum dosya sözlükleri listesi.
      * `dt_str`: Oturum başlığında gösterilecek biçimlendirilmiş tarih-saat metni.
      * `pit_mode`: Aktif görünüm modu (`exact_snapshot`, `safe`, `session_archived`, `session_processed`).

  * **`_update_snapshot_scope_bar_visibility(self, pit_mode)`**
    * **İşlevi:** Tam Ayna kapsam onay kutusunu yalnızca `exact_snapshot` görünüm modunda görünür yapar.
    * **Parametreler:**
      * `pit_mode`: Aktif görünüm modu (`exact_snapshot`, `safe`, `session_archived`, `session_processed`).

  * **`on_session_selected(self, _event)`**
    * **İşlevi:** Bir yedekleme oturumu (tarih ve saat) seçildiğinde o tarihe geri döndürülebilecek dosyaları listeler (`exact_snapshot` modunda arka plan iş parçacığında hesaplar).
    * **Parametreler:**
      * `_event`: Treeview satır seçimi olay nesnesi.

  * **`on_session_item_row_selected(self, _event)`**
    * **İşlevi:** Oturum detay tablosunda bir satır seçildiğinde karşılaştırma özetini günceller.
    * **Parametreler:**
      * `_event`: Treeview satır seçimi olay nesnesi.

  * **`on_restore_tab_changed(self)`**
    * **İşlevi:** Sekme değiştiğinde alt karşılaştırma özet çubuğunu aktif sekmeye göre yeniler.

  * **`_get_focused_version_entry(self)`**
    * **İşlevi:** Aktif sekmede odaklanılan veya seçili ilk sürüm kaydını döndürür.

  * **`_get_selected_session_dict(self)`**
    * **İşlevi:** Aktif sekmede soldaki listeden seçili oturum veya dosya hedef bilgisini döndürür.

  * **`_apply_target_usb_banner(self, session_dict)`**
    * **İşlevi:** Alt şeride seçili oturumun hedef USB/sürücü bilgisini ve çevrimiçi durum rengini uygular.
    * **Parametreler:**
      * `session_dict`: Hedef USB veya yedek klasörü bilgilerini içeren seçili oturum ya da yedek hedef sözlüğü.

  * **`update_diff_summary_bar(self)`**
    * **İşlevi:** Alt bardaki karşılaştırma özetini veya soldaki seçim için hedef USB/sürücü şeridini günceller.

  * **`open_selected_version_diff_dialog(self)`**
    * **İşlevi:** Seçili eski sürüm ile ana hedefteki güncel sürüm için yan yana karşılaştırma ve önizleme penceresini açar.

  * **`open_selected_version_file_external(self)`**
    * **İşlevi:** Seçili sürüm dosyasını Windows varsayılan uygulamasıyla tek tıkla açar.

  * **`on_restore_dest_mode_changed(self)`**
    * **İşlevi:** Geri yükleme hedef modu (orijinal veya başka klasör) değiştiğinde ilgili kontrolleri günceller.

  * **`browse_custom_restore_dir(self)`**
    * **İşlevi:** Farklı konuma geri yükleme için hedef klasör seçtirir ve modu otomatik özel konuma geçirir.

  * **`select_all_session_items(self)`**
    * **İşlevi:** Oturum detay tablosundaki tüm dosyaları seçer.

  * **`fill_cutoff_from_selection(self)`**
    * **İşlevi:** Seçili olan sürüm veya yedekleme oturumu satırındaki tarih-saati silme kutusuna otomatik yazar.

---

### [ib_restore_preview_dialog.py](ib_restore_preview_dialog.py)

**Modül Tanımı:** Geri dönüş işlemi başlamadan önce etkilenecek dosyaları ve boyut değişimlerini onay kutularıyla önizletip kısmi veya tam geri dönüşü onaylatan Etki Önizleme (Restore Dry-Run) pencere modülüdür.

#### `RestorePreviewDialog` (Sınıf)

Geri dönüş işlemi başlamadan önce etkilenecek dosyaları ve boyut değişimlerini onay kutularıyla önizleten penceredir.

  * **`__init__(self, parent, db, entries, restore_mode, custom_dest_root, protect_current, session_label, on_confirm_callback)`**
    * **İşlevi:** Etki önizleme penceresini başlatır ve her satır için kuru çalışma (dry-run) analizini hazırlar.
    * **Parametreler:**
      * `parent`: Üst Geri Dön penceresi referansı.
      * `db`: Aktif `BackupDatabase` veritabanı nesnesi.
      * `entries`: Önizlenecek ve geri yüklenecek sürüm kayıtları listesi.
      * `restore_mode`: Hedef modu (`original` veya `custom`).
      * `custom_dest_root`: Özel klasöre çıkarma seçildiyse hedef kök dizin yolu.
      * `protect_current`: Orijinal hedefe dönerken mevcut dosyanın `PRE_RESTORE` olarak korunup korunmayacağı.
      * `session_label`: Önizleme başlığında gösterilecek oturum veya dosya etiketi.
      * `on_confirm_callback`: Geri yükleme onaylanıp tamamlandığında çağrılacak geri bildirim fonksiyonu.

  * **`_extract_item_root_group(rel_path, rule_target_dir, multi_rule_roots)`**
    * **İşlevi:** Dosyanın göreli yolundan 1. seviye kök klasör anahtarını ve görüntü etiketini döndürür.
    * **Parametreler:**
      * `rel_path`: Dosyanın hedef köke göre göreli yolu.
      * `rule_target_dir`: İlgili yedekleme kuralının hedef kök dizini.
      * `multi_rule_roots`: Önizleme listesinde birden fazla farklı hedef kök dizini bulunup bulunmadığı.

  * **`_is_entry_actionable_fast(self, ent)`**
    * **İşlevi:** Disk I/O yapmadan girişin mevcut geri yükleme modunda işlenebilir olup olmadığını tahmin eder.
    * **Parametreler:**
      * `ent`: Sürüm veya dosya kaydı sözlüğü.

  * **`_build_root_folder_groups(self)`**
    * **İşlevi:** Gelen kayıtlardan disk taraması yapmadan kök klasör / proje ComboBox seçeneklerini ve dosya sayılarını oluşturur.

  * **`_get_visible_row_indices(self)`**
    * **İşlevi:** Seçili kök klasör filtresine göre tabloda gösterilecek satır indekslerini döndürür.

  * **`_on_root_folder_changed(self, selected_label)`**
    * **İşlevi:** Klasör/Proje ComboBox seçimi değiştiğinde yalnızca seçilen klasörün dry-run analizini ve tablosunu yükler.
    * **Parametreler:**
      * `selected_label`: ComboBox'ta seçilen klasör etiketi.

  * **`_prepare_dry_run_items(self, entries)`**
    * **İşlevi:** Seçilen sürümlerin hedef üzerindeki gerçek etkisini ve boyut farkını hesaplar.
    * **Parametreler:**
      * `entries`: Analiz edilecek sürüm kayıtlarının sözlük listesi.

  * **`build_ui(self)`**
    * **İşlevi:** Üst özet kartını, kök klasör ComboBox'lı araç çubuğunu, onay kutulu etki tablosunu ve alt işlem butonlarını oluşturur.

  * **`_populate_tree(self)`**
    * **İşlevi:** Kuru çalışma satırlarını seçili kök klasör filtresine göre tabloya yerleştirir.

  * **`_toggle_row_index(self, idx)`**
    * **İşlevi:** Verilen indeksteki satırın onay kutusu durumunu tersine çevirir.
    * **Parametreler:**
      * `idx`: `row_items` listesindeki satır indeksi.

  * **`_set_all_checked(self, state)`**
    * **İşlevi:** Görünür (seçili klasördeki) değiştirilebilir satırları işaretler veya işaretini kaldırır.
    * **Parametreler:**
      * `state`: Görünür satırlara uygulanacak işaretlilik durumu (`True` / `False`).

  * **`_update_summary_and_button(self)`**
    * **İşlevi:** İşaretli dosya sayısını ve toplam boyutu üst özet ile onay düğmesinde günceller.

  * **`_execute_confirmed_restore(self)`**
    * **İşlevi:** Kullanıcının işaretlediği dosyalar için disk alanını doğrular, arka plan iş parçacığında geri yükler ve geri çağırma fonksiyonunu tetikler.

---

### [ib_restore_tabs.py](ib_restore_tabs.py)

**Modül Tanımı:** `RestoreVersionDialog` penceresinin sekmelerini ve alt aksiyon çubuklarını oluşturan Mixin modülüdür.

#### `RestoreTabsMixin` (Sınıf)

`RestoreVersionDialog` penceresinin sekmelerini ve alt aksiyon çubuklarını oluşturan Mixin sınıfıdır.

  * **`_build_files_tab(self, parent)`**
    * **İşlevi:** 1. Sekme: Solda yedeklenmiş dosyalar kataloğu, sağda seçili dosyanın tüm yedeklenme tarih-saatleri.
    * **Parametreler:**
      * `parent`: Sekme bileşenlerinin yerleştirileceği üst çerçeve.

  * **`_build_sessions_tab(self, parent)`**
    * **İşlevi:** 2. Sekme: Solda profilin yedeklendiği tarih ve saat oturumları, sağda o tarihteki geri dönülebilir dosyalar.
    * **Parametreler:**
      * `parent`: Sekme bileşenlerinin yerleştirileceği üst çerçeve.

  * **`_get_session_item_initial_tags(item, pit_mode)`**
    * **İşlevi:** Oturum tablosunda yeni eklenen ve Word (.docx/.doc) satırları için yazı rengi etiketini döndürür.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.
      * `pit_mode`: Seçilen zaman noktasına göre geri dönüş (Point-in-Time) modunun etkin olup olmadığını belirten bayrak (`bool`).

  * **`_find_session_row_id_for_item(self, item)`**
    * **İşlevi:** Oturum detay tablosunda verilen öğenin Treeview satır kimliğini döndürür.
    * **Parametreler:**
      * `item`: Analiz, sürüm veya geri dönüş tablosundaki tekil dosya/kayıt sözlüğü.

  * **`_start_session_python_diff_worker(self, items, pit_mode)`**
    * **İşlevi:** Oturumda İşlenenler modunda güncellenen Python dosyalarının bir önceki versiyona göre satır farkını hesaplar.
    * **Parametreler:**
      * `items`: Listelenecek veya arka plan fark hesaplamasına alınacak dosya/sürüm öğeleri listesi.
      * `pit_mode`: Seçilen zaman noktasına göre geri dönüş (Point-in-Time) modunun etkin olup olmadığını belirten bayrak (`bool`).

  * **`_build_bottom_bars(self)`**
    * **İşlevi:** Alt kısımda Tarihten Önceki Versiyonları Silme ve Kopyalayarak Geri Dön butonlarını oluşturur.

  * **`_refresh_session_diff_totals_bar(self, pit_mode)`**
    * **İşlevi:** Oturumda İşlenenler sekmesinde tablo altında Python ve DOCX toplam satır değişimi çubuğunu günceller.
    * **Parametreler:**
      * `pit_mode`: Toplam satır değişimi çubuğunun görünürlüğünü belirleyen isteğe bağlı görünüm modu anahtarı (`None` ise `self.pit_mode_var` okunur, yalnızca `'session_processed'` modunda özet üretilir).

---

### [ib_version_diff_dialog.py](ib_version_diff_dialog.py)

**Modül Tanımı:** ib_version_diff_dialog.py modülü işlevsel görevleri yerine getirir.

#### `VersionDiffPreviewDialog` (Sınıf)

Seçili eski sürüm ile ana hedefteki güncel sürümü yan yana karşılaştıran ve içeriğini önizleyen penceredir.

  * **`__init__(self, parent, version_entry)`**
    * **İşlevi:** Karşılaştırma ve önizleme penceresini başlatır.
    * **Parametreler:**
      * `parent`: Üst Geri Dön penceresi referansı.
      * `version_entry`: Karşılaştırılacak sürüm kaydı sözlüğü.

  * **`_enable_maximize_button(self)`**
    * **İşlevi:** Windows üzerinde transient pencere başlık çubuğunda standart tam ekran (Maximize) düğmesini etkinleştirir.

  * **`build_ui(self, fname)`**
    * **İşlevi:** Üst yan yana meta veri kartlarını, orta karşılaştırma alanını ve alt kapatma barını oluşturur.
    * **Parametreler:**
      * `fname`: Pencere ve özet kartlarında gösterilecek dosya adı.

  * **`_build_side_info_card(self, parent, col, title, title_color, path_str, exists, size_str, mtime_str, extra_line)`**
    * **İşlevi:** Sol (eski) veya sağ (güncel) sürüm için dosya bilgi ve açma butonları kartını oluşturur.
    * **Parametreler:**
      * `parent`: Kartın yerleştirileceği ızgara çerçevesi.
      * `col`: Kartın ızgara sütun indeksi (`0` veya `2`).
      * `title`: Kart başlık metni.
      * `title_color`: Başlık rengi kodu.
      * `path_str`: Gösterilecek ve açılacak dosya yolu.
      * `exists`: Dosyanın diskte mevcut olup olmadığını belirten mantıksal değer.
      * `size_str`: Formatlanmış dosya boyutu metni.
      * `mtime_str`: Dosya değiştirilme tarihi metni.
      * `extra_line`: Arşivlenme veya güncel durum ek bilgi satırı.

  * **`_bind_clickable_header(self, label_widget, path_str, base_color)`**
    * **İşlevi:** Başlık etiketini el imleciyle tıklanabilir yapar ve uygun görüntüleyicide dosyayı açar.
    * **Parametreler:**
      * `label_widget`: Tıklanabilir hale getirilecek başlık `CTkLabel` bileşeni.
      * `path_str`: Tıklandığında açılacak sürüm dosyasının tam yolu.
      * `base_color`: Fare ayrıldığında geri dönülecek varsayılan başlık metin rengi.

  * **`_get_diff_tags_for_path(self, path_str)`**
    * **İşlevi:** Karşılaştırılan her iki sürüm de mevcutsa verilen dosya yolu için satır farkı etiketlerini döndürür.
    * **Parametreler:**
      * `path_str`: Açılacak eski veya güncel dosyanın tam yolu.

  * **`_open_version_file_smart(self, path_str)`**
    * **İşlevi:** Python/Markdown dosyalarını dahili görüntüleyicide, diğerlerini Windows varsayılan uygulamasıyla açar.
    * **Parametreler:**
      * `path_str`: Açılacak sürüm dosyasının tam yolu.

  * **`_open_external_file(self, path_str)`**
    * **İşlevi:** Belirtilen sürüm dosyasını Windows varsayılan uygulamasıyla açar.
    * **Parametreler:**
      * `path_str`: Açılacak dosyanın tam yolu.

  * **`_reveal_in_explorer(self, path_str)`**
    * **İşlevi:** Belirtilen sürüm dosyasını Windows Gezgini içinde seçili olarak gösterir.
    * **Parametreler:**
      * `path_str`: Gezginde seçili olarak gösterilecek dosyanın tam yolu.

  * **`_load_content_comparison(self, fname)`**
    * **İşlevi:** Dosya uzantısına göre metin diff, görsel önizleme veya ikili öznitelik karşılaştırmasını yükler.
    * **Parametreler:**
      * `fname`: Tür tespiti için kullanılacak dosya adı.

  * **`_compute_file_sha256(self, path_str, max_mb)`**
    * **İşlevi:** Küçük ve orta boyutlu dosyalar için (sha256_ozeti, atlama_nedeni) demeti döndürür.
    * **Parametreler:**
      * `path_str`: USB kimliği çözümlenecek veya SHA-256 özeti hesaplanacak dosya/klasör yolu.
      * `max_mb`: SHA-256 hesaplamasının atlanacağı megabayt cinsinden maksimum dosya boyutu sınırı (`int`).

  * **`_apply_hash_badge_result(self, d_old, skip_old, d_new, skip_new)`**
    * **İşlevi:** Hesaplanan SHA-256 sonuçlarını orta özet kartındaki rozete yansıtır.
    * **Parametreler:**
      * `d_old`: Eski sürüm dosyasının hesaplanan SHA-256 özeti (veya `None`).
      * `skip_old`: Eski sürümde boyut limiti nedeniyle özetleme atlandıysa durum etiketi (veya `None`).
      * `d_new`: Güncel dosyanın hesaplanan SHA-256 özeti (veya `None`).
      * `skip_new`: Güncel dosyada boyut limiti nedeniyle özetleme atlandıysa durum etiketi (veya `None`).

  * **`_update_hash_badge(self)`**
    * **İşlevi:** İki sürümün içerik eşitliğini SHA-256 üzerinden hesaplayıp orta kartta gösterir.

  * **`_read_text_lines_safe(path_str)`**
    * **İşlevi:** Metin dosyasını boyut limitiyle güvenli şekilde satır listesi olarak okur.
    * **Parametreler:**
      * `path_str`: Okunacak metin dosyasının yolu.

  * **`_load_saved_font_size(self)`**
    * **İşlevi:** Veritabanında kayıtlı kod font boyutunu (`9`-`16`) okur; yoksa varsayılan `10` döndürür.

  * **`_on_font_size_changed(self, choice)`**
    * **İşlevi:** ComboBox ile seçilen font boyutunu 3 metin kutusuna uygular ve veritabanına kaydeder.
    * **Parametreler:**
      * `choice`: ComboBox üzerinden seçilen yeni font boyutu değeri.

  * **`_extract_python_line_tags(self, lines)`**
    * **İşlevi:** Standart Python renklendiricisiyle saf kod satırlarının sözdizimi etiket aralıklarını çıkarır.
    * **Parametreler:**
      * `lines`: Sözdizimi etiketleri çıkarılacak saf kod satırları listesi.

  * **`_insert_highlighted_line(widget, row_idx, prefix, code_text, diff_tag, py_tags)`**
    * **İşlevi:** Metin kutusuna önekiyle satırı ekler ve varsa Python sözdizimi etiketlerini uygular.
    * **Parametreler:**
      * `widget`: Satırın ekleneceği Tkinter `Text` bileşeni.
      * `row_idx`: Metin kutusundaki 1 tabanlı satır numarası.
      * `prefix`: Satır başına eklenecek satır numarası veya diff işaret öneki.
      * `code_text`: Önekten sonra eklenecek dosya satır metni.
      * `diff_tag`: Satıra uygulanacak fark vurgu etiketi (`del`, `ins`, `chg`, `add`, `rem` vb.).
      * `py_tags`: Satıra uygulanacak `(etiket, başlangıç_sütunu, bitiş_sütunu)` demetleri listesi.

  * **`_build_text_diff_view(self)`**
    * **İşlevi:** Metin/kod dosyaları için yan yana hizalı ve birleşik diff görünümünü oluşturur.

  * **`_on_diff_mode_switch(self, choice)`**
    * **İşlevi:** Yan yana görünüm ile birleşik diff görünümü arasında geçiş yapar.
    * **Parametreler:**
      * `choice`: Seçilen görünüm modu başlığı.

  * **`_jump_to_change(self, step)`**
    * **İşlevi:** Yan yana karşılaştırma görünümünde bir önceki (-1) veya sonraki (+1) değişiklik bloğuna kaydırır.
    * **Parametreler:**
      * `step`: Atlama yönü (`-1`: önceki değişiklik, `+1`: sonraki değişiklik).

  * **`_render_side_by_side_text(self)`**
    * **İşlevi:** İki senkronize metin kutusu içinde eski ve güncel sürümleri renkli vurgularla yan yana çizer.

  * **`_render_unified_text(self)`**
    * **İşlevi:** Unified diff formatındaki satır farklarını renkli tek bir metin alanında gösterir.

---

### [ib_version_diff_helpers.py](ib_version_diff_helpers.py)

**Modül Tanımı:** ib_version_diff_helpers.py modülü işlevsel görevleri yerine getirir.

#### `TreeviewPythonDiffRunner` (Sınıf)

Treeview tablolarındaki Python satır farkı özetlerini UI'yi dondurmadan arka planda hesaplayıp renklendirir.

  * **`__init__(self, widget, tree, col_name, on_update)`**
    * **İşlevi:** Ortak arka plan satır farkı yöneticisini hedef pencere, Treeview ve sütun adıyla başlatır.
    * **Parametreler:**
      * `widget`: Zamanlayıcı, araç ipucu veya flaş efektinin bağlanacağı Tkinter arayüz bileşeni.
      * `tree`: İşlem yapılacak `ast.AST` sözdizimi ağacı veya `ttk.Treeview` tablo bileşeni.
      * `col_name`: Sonuç metninin yazılacağı Treeview sütun kimliği.
      * `on_update`: Satır farkı sonuçları tabloya uygulandığında veya arka plan hesaplaması tamamlandığında çağrılacak isteğe bağlı parametresiz geri çağırım fonksiyonu (varsayılan `None`).

  * **`cancel(self)`**
    * **İşlevi:** Devam eden arka plan hesaplamasını ve zamanlanmış kuyruk yoklamasını güvenle iptal eder.

  * **`cleanup_pending_items(items)`**
    * **İşlevi:** Pencere erken kapatıldığında 'Hesaplanıyor...' aşamasında kalan öğelerin geçici işaretini temizler.
    * **Parametreler:**
      * `items`: Listelenecek veya arka plan fark hesaplamasına alınacak dosya/sürüm öğeleri listesi.

  * **`_apply_row(self, rid, text, tags)`**
    * **İşlevi:** Belirtilen Treeview satırının hedef sütun metnini ve renk etiketlerini günceller.
    * **Parametreler:**
      * `rid`: Güncellenecek Treeview satırının benzersiz öğe kimliği (`iid`).
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
      * `tags`: Satıra uygulanacak Treeview renk/stil etiketleri demeti.

  * **`start(self, tasks, get_row_id_fn, compute_fn)`**
    * **İşlevi:** Verilen (item, new_path, old_path, fallback_text) görevleri için arka plan satır farkı hesaplamasını başlatır.
    * **Parametreler:**
      * `tasks`: Kopyalanacak veya arka plan satır farkı hesaplanacak görevler listesi.
      * `get_row_id_fn`: Verilen öğe için Treeview satır kimliğini (`iid`) döndüren yardımcı fonksiyon.
      * `compute_fn`: Her görev için satır farkı sonucunu hesaplayan işçi fonksiyonu.

  * **`_poll(self, run_id, get_row_id_fn)`**
    * **İşlevi:** Arka plan kuyruğundan gelen sonuçları ana iş parçacığında tabloya uygular.
    * **Parametreler:**
      * `run_id`: Güncel çalıştırma/işçi kimliğini doğrulayarak eski iş parçacığı çıktısını elemek için kullanılan kimlik (`int`).
      * `get_row_id_fn`: Verilen öğe için Treeview satır kimliğini (`iid`) döndüren yardımcı fonksiyon.

#### Bağımsız Fonksiyonlar

* **`_parse_datetime_safe(dt_text)`**
  * **İşlevi:** Metin formatındaki tarih-saati datetime nesnesine dönüştürür; başarısız olursa None döndürür.
  * **Parametreler:**
    * `dt_text`: Ayrıştırılacak tarih-saat metni.

* **`format_time_delta_tr(newer_dt, older_dt)`**
  * **İşlevi:** İki tarih arasındaki farkı okunabilir Türkçe metne çevirir.
  * **Parametreler:**
    * `newer_dt`: Karşılaştırmadaki yeni tarih (`datetime`) nesnesi.
    * `older_dt`: Karşılaştırmadaki eski tarih (`datetime`) nesnesi.

* **`_resolve_local_dir_from_parts(src_parts)`**
  * **İşlevi:** Yol parçalarından yerel dosya sistemi klasörünü merkezi MTPService yardımcısıyla çözer.
  * **Parametreler:**
    * `src_parts`: Kaynak klasörün yol parçalarından oluşan liste veya demet.

* **`_resolve_live_source_file(entry, db)`**
  * **İşlevi:** Profil kuralından orijinal canlı kaynak dosya yolunu çözümler; bulunamazsa None döndürür.
  * **Parametreler:**
    * `entry`: Seçili sürüm kaydına ait profil, göreli yol ve hedef klasör bilgilerini içeren sözlük.
    * `db`: Profil kurallarını sorgulamak için kullanılan `BackupDatabase` örneği.

* **`compute_version_comparison_summary(entry, db)`**
  * **İşlevi:** Seçili sürüm kaydı ile canlı kaynak (yoksa ana hedef) dosyanın boyut, tarih ve fark özetini hesaplar.
  * **Parametreler:**
    * `entry`: Gezinme geçmişi, sürüm karşılaştırması veya rapor özetine ait tekil kayıt sözlüğü.
    * `db`: Ayarları, profilleri ve oturum kayıtlarını yöneten `BackupDatabase` örneği.

* **`compute_diff_line_tags(old_lines, new_lines)`**
  * **İşlevi:** İki satır listesi arasındaki farkları hesaplayıp `(eski_etiketler, yeni_etiketler)` sözlüklerini döndürür.
  * **Parametreler:**
    * `old_lines`: Eski sürüme ait metin satırları.
    * `new_lines`: Güncel sürüme ait metin satırları.

* **`compute_python_line_diff_summary(source_path, backup_path, max_bytes)`**
  * **İşlevi:** İki Python dosyası arasındaki satır farkını karşılaştırma penceresiyle aynı formülde (+eklendi, -silindi/değişti) hesaplar.
  * **Parametreler:**
    * `source_path`: Kural adı üretilecek veya farkı hesaplanacak kaynak dosya/klasör yolu.
    * `backup_path`: Hedefte bulunan mevcut yedek Python dosyasının tam yolu.
    * `max_bytes`: Satır farkı veya özet hesaplamasında işlenecek maksimum dosya boyutu sınırı (bayt).

* **`configure_py_diff_treeview_tags(tree, theme)`**
  * **İşlevi:** Treeview üzerinde Python ve Word satır farkı ile dosya türü renk etiketlerini tanımlar.
  * **Parametreler:**
    * `tree`: İşlem yapılacak `ttk.Treeview` tablo bileşeni.
    * `theme`: Satır renk paletinin okunacağı tema sözlüğü (isteğe bağlı, varsayılan koyu tema).

* **`get_py_diff_row_tags(summary_text, file_name)`**
  * **İşlevi:** Python/Word satır farkı özeti ve dosya adına göre Treeview satır renk etiketini döndürür.
  * **Parametreler:**
    * `summary_text`: Satır farkı özetinden renk etiketi belirlemek için kullanılan durum metni.
    * `file_name`: Python ve Word dosyalarını ayırt etmek için kullanılan dosya adı.

* **`compute_file_diff_summary(source_path, backup_path)`**
  * **İşlevi:** Python (.py/.pyw) veya Word (.docx) dosyaları için tablo sütununda gösterilecek fark özetini döndürür.
  * **Parametreler:**
    * `source_path`: Canlı kaynak veya yeni sürüm dosya yolu.
    * `backup_path`: Yedekteki eski sürüm dosya yolu.

* **`is_word_filename(file_name)`**
  * **İşlevi:** Dosya adının Word belgesi (.docx veya .doc) uzantılı olup olmadığını döndürür.
  * **Parametreler:**
    * `file_name`: Uzantısı kontrol edilecek dosya adı veya yolu.

* **`get_file_type_row_tags(file_name)`**
  * **İşlevi:** Dosya uzantısına göre Treeview satır renk etiketini (row_python/markdown/json/word) döndürür.
  * **Parametreler:**
    * `file_name`: Renk etiketi belirlenecek dosya adı.

* **`configure_file_type_treeview_tags(tree, theme)`**
  * **İşlevi:** Treeview üzerinde Python, Markdown, JSON ve Word satır renk etiketlerini tanımlar.
  * **Parametreler:**
    * `tree`: Renk etiketlerinin tanımlanacağı `ttk.Treeview` tablo bileşeni.
    * `theme`: `row_*_fg` anahtarlarını içeren tema paleti sözlüğü (isteğe bağlı).

* **`parse_diff_summary_line_counts(summary_text)`**
  * **İşlevi:** Tek bir Python/DOCX fark özeti metninden (eklenen, çıkarılan) satır/blok sayılarını çıkarır.
  * **Parametreler:**
    * `summary_text`: Eklenen ve çıkarılan satır veya blok sayılarının ayıklanacağı tekil Python ya da DOCX fark özeti metni.

* **`format_total_diff_lines_summary(items)`**
  * **İşlevi:** Verilen öğelerdeki hesaplanmış Python ve DOCX farklarını 'Toplam Satırlar > ...' biçiminde özetler.
  * **Parametreler:**
    * `items`: `_py_diff_summary` ve dosya adı (`name` veya `file_name`) alanları üzerinden toplam Python ve DOCX satır farkı özeti üretilecek öğe sözlüklerinin koleksiyonu.

---

### [ib_version_diff_media.py](ib_version_diff_media.py)

**Modül Tanımı:** Yan yana sürüm karşılaştırma penceresinin görsel ve ikili/belge karşılaştırma görünümlerini yöneten yardımcı Mixin modülüdür.

#### `VersionDiffMediaMixin` (Sınıf)

Sürüm karşılaştırma penceresinin görsel ve ikili/belge karşılaştırma görünümlerini yöneten Mixin sınıfıdır.

  * **`_build_image_diff_view(self)`**
    * **İşlevi:** Görsel dosyaları için sol (eski) ve sağ (güncel) sürüm resimlerini yan yana ölçekleyip gösterir.

  * **`_create_image_panel(self, parent, col, title, title_color, file_path)`**
    * **İşlevi:** Görsel karşılaştırma panellerinden birini oluşturur.
    * **Parametreler:**
      * `parent`: Panelin yerleştirileceği ızgara çerçevesi.
      * `col`: Izgara sütun indeksi.
      * `title`: Panel başlık metni.
      * `title_color`: Başlık metni rengi.
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

  * **`_load_thumb_async(self, src_path, side, max_w, max_h)`**
    * **İşlevi:** Pillow (PIL) kullanarak yan yana görsel küçük resmini arka planda hazırlar.
    * **Parametreler:**
      * `src_path`: Küçük resmi oluşturulacak görsel dosyasının tam yolu.
      * `side`: Görselin yerleştirileceği panel tarafı (`"old"` veya `"new"`).
      * `max_w`: Hedef önizleme alanı için maksimum genişlik (piksel).
      * `max_h`: Hedef önizleme alanı için maksimum yükseklik (piksel).

  * **`_apply_thumb_result(self, side, pil_img, dims)`**
    * **İşlevi:** Hazırlanan PIL görsel küçük resmini ilgili panel etiketine yerleştirir.
    * **Parametreler:**
      * `side`: Görselin yerleştirileceği panel tarafı (`"old"` veya `"new"`).
      * `pil_img`: Ölçeklenmiş ve RGB/RGBA formatına hazırlanmış `PIL.Image.Image` nesnesi.
      * `dims`: Görselin orijinal genişlik x yükseklik bilgisini içeren metin.

  * **`_build_binary_diff_view(self)`**
    * **İşlevi:** Metin ve görsel dışındaki ikili dosyalar için yan yana detaylı öznitelik karşılaştırma kartı çizer.

---

### [ib_version_storage_tab.py](ib_version_storage_tab.py)

**Modül Tanımı:** `RestoreVersionDialog` penceresinin Versiyon Depolama Yöneticisi sekmesini, profil bazlı `_ib_versions` alan analizini ve toplu temizlik aksiyonlarını sağlayan Mixin modülüdür.

#### `VersionStorageTabMixin` (Sınıf)

`RestoreVersionDialog` penceresinin 'Versiyon Depolama Yöneticisi' sekmesini ve toplu temizlik aksiyonlarını yöneten Mixin sınıfıdır.

  * **`_build_storage_tab(self, parent)`**
    * **İşlevi:** 3. Sekme: Tüm profillerdeki `_ib_versions` disk kullanımını ve saklama politikası temizliğini oluşturur.
    * **Parametreler:**
      * `parent`: Sekme bileşenlerinin yerleştirileceği üst çerçeve.

  * **`_create_storage_stat_card(parent, title, initial_val, bg_color, title_color)`**
    * **İşlevi:** Depolama yöneticisi üst özet kartlarından birini oluşturur ve değer etiketini döndürür.
    * **Parametreler:**
      * `parent`: Kartın yerleştirileceği üst çerçeve.
      * `title`: Kart başlık metni.
      * `initial_val`: Başlangıçta gösterilecek özet değer metni.
      * `bg_color`: Kartın arka plan renk kodu.
      * `title_color`: Başlık metninin renk kodu.

  * **`refresh_storage_dashboard(self)`**
    * **İşlevi:** Depolama yöneticisi sekmesindeki özet kartları ve profil tablosunu günceller.

  * **`_get_selected_storage_row(self)`**
    * **İşlevi:** Depolama yöneticisi tablosunda seçili olan profil özet satırını döndürür.

  * **`on_storage_row_selected(self, _event)`**
    * **İşlevi:** Depolama tablosunda seçim değiştiğinde alt butonların durumunu günceller.
    * **Parametreler:**
      * `_event`: Treeview satır seçimi olay nesnesi.

  * **`cleanup_selected_profile_by_policy_action(self)`**
    * **İşlevi:** Seçili profilin tanımlı saklama politikasına (maks. sürüm, gün, kota) göre eski sürümleri temizler.

  * **`cleanup_all_profiles_by_policy_action(self)`**
    * **İşlevi:** Tüm profillerde tanımlı saklama politikalarını çalıştırarak eski sürümleri temizler.

  * **`purge_selected_profile_versions_action(self)`**
    * **İşlevi:** Seçili profilin tüm geçmiş versiyonlarını (ana hedefteki güncel yedeği koruyarak) kalıcı olarak temizler.

  * **`_run_storage_cleanup_async(self, busy_text, worker_fn, done_title, done_msg_fn)`**
    * **İşlevi:** Toplu sürüm temizliği işlemlerini UI thread'ini bloklamadan arka plan iş parçacığında yürütür.
    * **Parametreler:**
      * `busy_text`: Arka plan temizlik işlemi sürerken durum etiketinde gösterilecek bilgilendirme metni.
      * `worker_fn`: Arka plan temizlik iş parçacığında yürütülecek görev fonksiyonu.
      * `done_title`: Temizlik tamamlandığında açılacak bilgilendirme penceresinin başlığı.
      * `done_msg_fn`: Temizlik tamamlandığında gösterilecek sonuç mesajını üreten fonksiyon.

  * **`_find_existing_version_profile_dirs(self, profile_name)`**
    * **İşlevi:** Yeniden adlandırılmış profillerde eski _ib_versions alt klasörlerini aktif file_versions kayıtlarından tespit eder.
    * **Parametreler:**
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.

  * **`open_selected_profile_versions_folder(self)`**
    * **İşlevi:** Seçili profile ait fiziksel `_ib_versions` klasörünü Windows Gezgini'nde açar.

---

### [ib_code_viewer_dialog.py](ib_code_viewer_dialog.py)

**Modül Tanımı:** Python dosyalarının tamamını ana pencere boyutunda, satır numaraları, arama, satıra gitme, yakınlaştırma ve sağ tık bağlam menüsüyle gösteren tam kod görüntüleyici penceresidir.

---

### [ib_json_backup_mixin.py](ib_json_backup_mixin.py)

**Modül Tanımı:** JSON Editör Faz 4: Canlı Disk Farkı, Kayıt Öncesi .bak, Yedek Sürüm Karşılaştırma, JSON Lines (.jsonl) ve F1 Yardım Mixin'i.

#### `JsonBackupAndHelpMixin` (Sınıf)

JSON editörü için Canlı Disk Farkı, Kayıt Öncesi .bak, Yedek Sürüm Karşılaştırma ve F1 Yardım sağlar.

---

  * **`_init_json_backup_state(self)`**
    * **İşlevi:** Canlı disk farkı, kayıt öncesi .bak tercihi ve geçmiş yedek sürümü durumlarını başlatır.

  * **`toggle_json_pre_save_backup(self)`**
    * **İşlevi:** Kayıt öncesi otomatik '.bak' anlık yedek alma tercihini değiştirir ve SQLite'a kaydeder.

  * **`create_json_pre_save_snapshot(self, file_path)`**
    * **İşlevi:** Kayıt öncesi .bak tercihi açıksa mevcut disk kopyasını aynı klasörde '.bak' olarak yedekler.
    * **Parametreler:**
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.

  * **`_clear_json_live_diff_tags(self)`**
    * **İşlevi:** Kod alanındaki tüm canlı disk farkı arka plan etiketlerini temizler.

  * **`toggle_json_live_diff(self, show)`**
    * **İşlevi:** Diskteki orijinal JSON ile bellek içeriği arasındaki canlı satır farkı vurgusunu açar/kapatır (Ctrl+Shift+D).
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`refresh_json_live_diff(self)`**
    * **İşlevi:** Diskteki kayıtlı JSON dosyası ile editör içeriğini karşılaştırıp satır farklarını renkli vurgular.

  * **`open_json_version_compare(self)`**
    * **İşlevi:** Aktif JSON dosyasının kayıtlı geçmiş yedek sürümü varsa VersionDiffPreviewDialog penceresini açar (Ctrl+Shift+V).

  * **`open_json_help(self, _event)`**
    * **İşlevi:** JSON Editör HTML yardım kılavuzunu (ib_json_yardim.html) varsayılan tarayıcıda açar (F1).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

#### Bağımsız Fonksiyonlar

* **`is_jsonl_document(file_path, text)`**
  * **İşlevi:** Dosya uzantısı (.jsonl/.ndjson) veya çok satırlı bağımsız JSON kayıt yapısına göre JSON Lines belgesini tanır.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`validate_jsonl_text(text)`**
  * **İşlevi:** JSON Lines (.jsonl/.ndjson) metnini satır-bazlı doğrular; kayıt listesi ve satır haritasını döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`format_jsonl_text(text, sort_keys)`**
  * **İşlevi:** Geçerli JSON Lines içeriğini her satıra tek kompakt JSON kaydı olacak biçimde standartlaştırır.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `sort_keys`: JSON biçimlendirmede sözlük anahtarlarının alfabetik sıralanıp sıralanmayacağını belirler (`bool`).

---

### [ib_json_code_mixin.py](ib_json_code_mixin.py)

**Modül Tanımı:** JSON Editör için sözdizimi renklendirmeli ham kod alanı, viewport tarama, parantez eşleştirme ve canlı doğrulama Mixin'i.

#### `JsonCodeEditorMixin` (Sınıf)

Ham JSON kod editörü, satır numarası sütunu, canlı doğrulama ve biçimlendirme işlemlerini sağlar.

---

  * **`_init_json_code_state(self)`**
    * **İşlevi:** Kod editörü, canlı doğrulama, gutter ve büyük dosya renklendirme durumlarını başlatır.

  * **`_create_json_code_area(self, parent_frame)`**
    * **İşlevi:** Sıkıştırılmış bilgi bandı, satır numarası sütunu, kod alanı ve kaydırma çubuklarını oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`_bind_json_code_events(self)`**
    * **İşlevi:** JSON kod alanı için klavye, parantez tamamlama, akıllı girinti ve değişiklik olaylarını bağlar.

  * **`_dismiss_minified_banner(self)`**
    * **İşlevi:** Tek satır (minified) öneri bandını kullanıcı kapattığında gizler.

  * **`_sync_minified_banner(self, is_minified)`**
    * **İşlevi:** Sıkıştırılmış tek satırlı JSON algılandığında (ve kapatılmadıysa) hızlı biçimlendirme bandını gösterir.
    * **Parametreler:**
      * `is_minified`: Yüklü JSON içeriğinin tek satır/sıkıştırılmış (minified) yapıda olup olmadığını belirten bayrak (`bool`).

  * **`_get_visible_line_range(self)`**
    * **İşlevi:** Büyük JSON dosyaları için görünür ilk ve son satır aralığını ±tampon satırla döndürür.

  * **`_schedule_rehighlight(self, delay_ms)`**
    * **İşlevi:** JSON sözdizimi renklendirmesini gecikmeli (debounce) olarak zamanlar.
    * **Parametreler:**
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

  * **`_run_rehighlight(self)`**
    * **İşlevi:** Dosya boyutuna göre tam veya görünür alan (viewport) JSON renklendirmesini uygular.

  * **`_on_v_scroll(self, *args)`**
    * **İşlevi:** Dikey kaydırmada kod alanı ve satır numaralarını birlikte hareket ettirir.
    * **Parametreler:**
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

  * **`_sync_yscroll(self, first, last)`**
    * **İşlevi:** Kod kaydırıldığında scrollbar, gutter ve büyük dosya viewport renklendirmesini senkronlar.
    * **Parametreler:**
      * `first`: Dikey kaydırma penceresinin başlangıç oranı (`0.0`–`1.0`).
      * `last`: Dikey kaydırma penceresinin bitiş oranı (`0.0`–`1.0`).

  * **`_sync_xscroll(self, first, last)`**
    * **İşlevi:** Yatay kaydırma çubuğunu günceller.
    * **Parametreler:**
      * `first`: Yatay kaydırma penceresinin başlangıç oranı (`0.0`–`1.0`).
      * `last`: Yatay kaydırma penceresinin bitiş oranı (`0.0`–`1.0`).

  * **`_update_gutter(self, force)`**
    * **İşlevi:** Satır sayısı değiştiğinde sol satır numarası sütununu kaydırma konumunu koruyarak yeniler.
    * **Parametreler:**
      * `force`: Değişiklik olmasa bile satır numarası oluğunun (gutter) zorla yeniden çizilip çizilmeyeceğini belirler (`bool`).

  * **`_apply_gutter_error_marker(self)`**
    * **İşlevi:** Hata veya tekrarlanan anahtar satırına sol gutter'da kırmızı/sarı nokta işareti koyar.

  * **`_highlight_matching_bracket(self)`**
    * **İşlevi:** İmlecin yanındaki eşleşen {} veya [] parantez çiftini vurgular.

  * **`_schedule_json_validation(self, delay_ms)`**
    * **İşlevi:** Canlı JSON doğrulama ve tekrarlanan anahtar taramasını 250 ms gecikmeyle zamanlar.
    * **Parametreler:**
      * `delay_ms`: Zamanlanmış geri çağırım veya debounce için milisaniye cinsinden gecikme süresi (`int`).

  * **`run_json_validation(self, interactive)`**
    * **İşlevi:** Mevcut içeriği doğrular; hata/mükerrer anahtar vurgularını, durum rozetini ve minified bandını günceller.
    * **Parametreler:**
      * `interactive`: Doğrulama sonucunun yalnızca durum çubuğunda mı yoksa kullanıcıya açılır pencereyle mi gösterileceğini belirler (`bool`).

  * **`jump_to_validation_issue(self, _event)`**
    * **İşlevi:** Durum çubuğundaki hata veya mükerrer anahtar rozetine tıklanınca ilgili satır ve sütuna atlar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_replace_full_code_atomic(self, new_text)`**
    * **İşlevi:** Tüm JSON metnini tek bir Undo adımında günceller ve renklendirme/doğrulamayı yeniler.
    * **Parametreler:**
      * `new_text`: Editör tamponunun tamamının atomik olarak değiştirileceği yeni metin içeriği.

  * **`format_pretty_json(self, indent, sort_keys)`**
    * **İşlevi:** Geçerli JSON içeriğini seçilen girintiyle (JSONL ise satır-bazlı) okunaklı biçimlendirir (Ctrl+Shift+F).
    * **Parametreler:**
      * `indent`: Biçimlendirme veya blok girintilemede kullanılacak boşluk sayısı/dizgisi.
      * `sort_keys`: JSON biçimlendirmede sözlük anahtarlarının alfabetik sıralanıp sıralanmayacağını belirler (`bool`).

  * **`minify_current_json(self)`**
    * **İşlevi:** Geçerli JSON içeriğini gereksiz boşlukları kaldırarak tek satıra sıkıştırır (Ctrl+Shift+M).

  * **`_on_json_return(self, _event)`**
    * **İşlevi:** Enter basıldığında '{' veya '[' sonrası otomatik girinti ekler; '{|}' içinde bloğu iki satıra açar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_json_tab(self, _event)`**
    * **İşlevi:** Tab basıldığında aktif JSON girinti adımı kadar (2 veya 4) boşluk ekler veya seçili satırları kaydırır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_json_shift_tab(self, _event)`**
    * **İşlevi:** Shift+Tab basıldığında aktif satırın veya seçili satırların başından girinti adımını geri çeker.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_json_backspace(self, _event)`**
    * **İşlevi:** Boş parantez/tırnak çiftini ({}, [], "") veya satır başı girintisini akıllı siler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_json_auto_pair(self, event)`**
    * **İşlevi:** JSON parantezleri ve çift tırnak için otomatik kapatma, sarmalama ve kapanış üzerinden atlama uygular.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

#### Bağımsız Fonksiyonlar

* **`setup_json_syntax_tags(text_widget)`**
  * **İşlevi:** Verilen tk.Text veya CTkTextbox bileşeninde JSON sözdizimi renk etiketlerini yapılandırır.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.

* **`highlight_json_syntax_range(text_widget, start_line, end_line)`**
  * **İşlevi:** Belirtilen satır aralığında (veya tüm belgede) JSON sözdizimi renklendirmesi uygular.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.
    * `start_line`: Sözdizimi renklendirmesinin başlayacağı 1-tabanlı satır numarası (`int`).
    * `end_line`: Sözdizimi renklendirmesinin biteceği 1-tabanlı satır numarası (`int`).

---

### [ib_json_data_mixin.py](ib_json_data_mixin.py)

**Modül Tanımı:** JSON Editör Faz 3: Etkileşimli ağaç düğümü düzenleme, Hızlı Onarım, JSONPath filtresi, Tablo Görünümü ve CSV dışa aktarma Mixin'i.

#### `JsonDataOpsMixin` (Sınıf)

Etkileşimli düğüm ekle/düzenle/sil, hızlı JSON onarım, JSONPath sorgu, Tablo Görünümü ve CSV dışa aktarma sağlar.

---

  * **`_init_json_data_ops_state(self)`**
    * **İşlevi:** Faz 3 girinti tercihi, JSONPath filtre çubuğu ve Tablo Görünümü durumlarını başlatır.

  * **`set_json_indent(self, spaces)`**
    * **İşlevi:** Pretty Print ve Tab girintisini 2 veya 4 boşluk olarak ayarlayıp SQLite veritabanına kaydeder.
    * **Parametreler:**
      * `spaces`: JSON girintilemede kullanılacak boşluk sayısı (`2` veya `4`).

  * **`repair_current_json(self)`**
    * **İşlevi:** Yorumları, tek tırnakları ve sondaki fazla virgülleri temizleyip standart JSON'a dönüştürür.

  * **`_apply_tree_mutation(self, path_tuple, action, key, value, new_key)`**
    * **İşlevi:** Geçerli JSON verisi üzerinde düğüm ekleme/düzenleme/silme uygulayıp kodu atomik günceller.
    * **Parametreler:**
      * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.
      * `action`: Uygulanacak düğüm düzenleme eylemi (`"add"`, `"edit"` veya `"delete"`).
      * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
      * `value`: Atanacak veya güncellenecek özellik değeri.
      * `new_key`: Düğüm yeniden adlandırılırken veya yeni anahtar eklenirken kullanılacak anahtar adı.

  * **`_open_node_editor_dialog(self, title, show_key, init_key, init_type, init_val)`**
    * **İşlevi:** Koyu temalı düğüm ekleme/düzenleme diyalogunu açar; onayda (key, parsed_val), iptalde None döndürür.
    * **Parametreler:**
      * `title`: İstatistik kartında veya pencere başlığında görüntülenecek başlık metni.
      * `show_key`: Düğüm düzenleme penceresinde anahtar giriş alanının gösterilip gösterilmeyeceğini belirler (`bool`).
      * `init_key`: Düğüm düzenleme penceresinde başlangıçta gösterilecek JSON anahtar adı.
      * `init_type`: Düğüm düzenleme penceresinde başlangıçta seçili JSON değer türü (`"string"`, `"number"`, `"bool"`, `"null"` vb.).
      * `init_val`: Düğüm düzenleme penceresinde başlangıçta doldurulacak değer metni.

  * **`add_tree_node_action(self)`**
    * **İşlevi:** Seçili konteynere (yaprak seçiliyse ebeveynine) yeni JSON anahtarı veya dizi öğesi ekler.

  * **`edit_tree_node_action(self, _event)`**
    * **İşlevi:** Ağaçta seçili düğümün değerini (ve nesne içindeyse anahtar adını) düzenler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`delete_tree_node_action(self)`**
    * **İşlevi:** Ağaçta seçili anahtarı veya dizi öğesini kullanıcı onayıyla siler.

  * **`_show_tree_context_menu(self, event)`**
    * **İşlevi:** JSON ağacında sağ tıklandığında aktif moda göre düğüm bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_build_jsonpath_filter_bar(self)`**
    * **İşlevi:** Başlangıçta gizli, 🎯 ile açılan JSONPath/anahtar sorgu ve sonuç listesi panelini oluşturur.

  * **`open_jsonpath_filter_action(self)`**
    * **İşlevi:** 🎯 düğmesine basıldığında JSONPath filtre çubuğunu açar veya kapatır.

  * **`toggle_jsonpath_filter_bar(self, show)`**
    * **İşlevi:** JSONPath/anahtar filtre çubuğunu açar veya kapatır.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`run_jsonpath_filter(self)`**
    * **İşlevi:** Girilen JSONPath veya anahtar filtresini aktif JSON üzerinde çalıştırıp sonuç listesini doldurur.

  * **`_select_first_jsonpath_result(self)`**
    * **İşlevi:** Sorgu kutusunda Enter basıldığında ilk eşleşen düğüme zıplar.

  * **`_on_jsonpath_result_select(self, _event)`**
    * **İşlevi:** Filtre listesinden seçilen düğüme hem ağaçta hem kodda atlar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_build_table_view_ui(self, parent_frame)`**
    * **İşlevi:** Nesne dizileri için sıralanabilir/filtrelenebilir Tablo Görünümü ve CSV dışa aktarma panelini oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`refresh_table_view(self)`**
    * **İşlevi:** Aktif veya seçili nesne dizisinden sıralanabilir Tablo Görünümünü yeniden oluşturur.

  * **`_render_table_rows(self)`**
    * **İşlevi:** Tablo satırlarını canlı filtre metnine göre süzerek Treeview içine doldurur.

  * **`_on_table_row_double_click(self, _event)`**
    * **İşlevi:** Tablo satırına çift tıklandığında Bölünmüş Moda geçip ilgili JSON öğesine zıplar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`export_table_to_csv_file(self, target_path)`**
    * **İşlevi:** Aktif nesne dizisini Excel uyumlu UTF-8 BOM'lu CSV dosyası olarak dışa aktarır.
    * **Parametreler:**
      * `target_path`: Günlük, CSV dışa aktarım veya JSON dosyasının yazılacağı hedef dosya yolu.

#### Bağımsız Fonksiyonlar

* **`_detect_value_type_name(val)`**
  * **İşlevi:** Python değerinin JSON düğüm tip adını döndürür.
  * **Parametreler:**
    * `val`: Atanacak sayısal veya metinsel değer.

* **`_value_to_edit_string(val)`**
  * **İşlevi:** Mevcut JSON değerini düzenleme kutusunda gösterilecek metne çevirir.
  * **Parametreler:**
    * `val`: Atanacak sayısal veya metinsel değer.

* **`_format_table_cell(val)`**
  * **İşlevi:** Tablo hücresi için tek satırlık okunaklı metin veya kompakt nesne/dizi rozeti üretir.
  * **Parametreler:**
    * `val`: Atanacak sayısal veya metinsel değer.

---

### [ib_json_engine.py](ib_json_engine.py)

**Modül Tanımı:** JSON Görüntüleyici ve Editör için UI'dan bağımsız saf Python doğrulama, istatistik, biçimlendirme ve satır eşleme motoru.

#### Bağımsız Fonksiyonlar

* **`detect_json_source_context(file_path, source_context)`**
  * **İşlevi:** JSON dosyasının yerel, MTP geçici önizleme veya yedek sürümü bağlamında açıldığını belirler.
  * **Parametreler:**
    * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
    * `source_context`: JSON veya Python dosyasının nereden açıldığını belirten kaynak bağlamı (`"disk"`, `"mtp"` vb.).

* **`translate_json_error(raw_msg)`**
  * **İşlevi:** Standart json.JSONDecodeError mesajını kullanıcı dostu Türkçe açıklamaya çevirir.
  * **Parametreler:**
    * `raw_msg`: Türkçe kullanıcı dostu mesaja çevrilecek ham `json.JSONDecodeError` hata iletisi.

* **`format_jsonpath(path_parts)`**
  * **İşlevi:** Düğüm yolu parçalarından (str/int) standart JSONPath ifadesi (örn. $.profiles[0].name) üretir.
  * **Parametreler:**
    * `path_parts`: JSONPath formatlı dizeye dönüştürülecek yol bileşenleri (`str` veya `int` indeks) dizisi.

* **`compute_json_stats(data)`**
  * **İşlevi:** Ayrıştırılmış JSON verisinin anahtar, nesne, dizi sayısı ve maksimum derinliğini yığınla hesaplar.
  * **Parametreler:**
    * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.

* **`is_minified_json_text(text, stats)`**
  * **İşlevi:** Geçerli bir JSON metninin sıkıştırılmış (uzun tek/iki satırlı) olup olmadığını belirler.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `stats`: Tamamlanma oranları ve kategori dağılımlarını barındıran istatistik veri sözlüğü.

* **`_offset_to_line_col(text, offset)`**
  * **İşlevi:** 0-tabanlı karakter konumunu 1-tabanlı (satır, sütun) çiftine dönüştürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `offset`: Satır/sütun veya Tkinter indeksine çevrilecek 0-tabanlı karakter ofseti (`int`).

* **`_scan_json_structure(text)`**
  * **İşlevi:** Tek geçişli JSON belirteç taramasıyla her düğüm yolunun satır haritasını ve tekrarlanan anahtarları çıkarır.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`build_json_line_map(text)`**
  * **İşlevi:** JSON metnindeki her düğüm yolunu (JSONPath -> 1-tabanlı satır no) sözlük olarak döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`validate_json_text(text)`**
  * **İşlevi:** JSON metnini doğrular; ayrıştırılmış veriyi, hata konumunu, mükerrer anahtarları ve istatistikleri döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`format_json_text(text, indent, sort_keys)`**
  * **İşlevi:** Geçerli JSON metnini seçilen girinti ve isteğe bağlı alfabetik anahtar sıralamasıyla biçimlendirir.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `indent`: Biçimlendirme veya blok girintilemede kullanılacak boşluk sayısı/dizgisi.
    * `sort_keys`: JSON biçimlendirmede sözlük anahtarlarının alfabetik sıralanıp sıralanmayacağını belirler (`bool`).

* **`minify_json_text(text)`**
  * **İşlevi:** Geçerli JSON metnini gereksiz tüm boşluk ve satır sonlarını kaldırarak tek satıra sıkıştırır.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`repair_json_text(text, indent)`**
  * **İşlevi:** String içlerini koruyarak // ve /* */ yorumlarını, tek tırnakları ve sondaki fazla virgülleri temizleyip standart JSON üretir.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `indent`: Biçimlendirme veya blok girintilemede kullanılacak boşluk sayısı/dizgisi.

* **`parse_typed_json_value(type_name, raw_text)`**
  * **İşlevi:** Düğüm düzenleme/ekleme diyalogundan gelen metni seçilen JSON tipine dönüştürür; (ok, deger, hata_mesaji) döndürür.
  * **Parametreler:**
    * `type_name`: Kullanıcı metninin dönüştürüleceği JSON veri türü (`"string"`, `"number"`, `"bool"`, `"null"`, `"json"`).
    * `raw_text`: Ayrıştırılacak ham JSON veya tipli değer metni.

* **`_resolve_node_by_path(root, path_tuple)`**
  * **İşlevi:** Kök JSON verisinde verilen yol tuple'ındaki hedef düğümü döndürür.
  * **Parametreler:**
    * `root`: Tkinter ana (root) pencere nesnesi referansı.
    * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.

* **`mutate_json_node(data, path_tuple, action, key, value, new_key)`**
  * **İşlevi:** JSON veri ağacında ekleme/düzenleme/silme işlemini kopya üzerinde gerçekleştirir; (yeni_veri, hedef_yol, hata) döndürür.
  * **Parametreler:**
    * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.
    * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.
    * `action`: JSON veri ağacına uygulanacak mutasyon türü (`"add"`, `"edit"` veya `"delete"`).
    * `key`: Ayar, sözlük veya yapılandırma anahtarı adı.
    * `value`: Atanacak veya güncellenecek özellik değeri.
    * `new_key`: Düğüm yeniden adlandırılırken veya yeni anahtar eklenirken kullanılacak anahtar adı.

* **`_jsonpath_pattern_to_regex(query_str)`**
  * **İşlevi:** Basit JSONPath kalıbını (örn. *.target_dir, profiles[*].name, ..enabled) düzenli ifadeye çevirir.
  * **Parametreler:**
    * `query_str`: Değerlendirilecek JSONPath filtre ifadesi.

* **`_preview_json_val(val)`**
  * **İşlevi:** Sorgu sonuç listesi ve tablo hücreleri için kısa değer özeti üretir.
  * **Parametreler:**
    * `val`: Atanacak sayısal veya metinsel değer.

* **`query_json_nodes(data, query_str, line_map, max_results)`**
  * **İşlevi:** JSONPath kalıbı (*.key, profiles[0], ..enabled) veya anahtar/değer metniyle eşleşen düğümleri döndürür.
  * **Parametreler:**
    * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.
    * `query_str`: Değerlendirilecek JSONPath filtre ifadesi.
    * `line_map`: JSONPath yollarını kaynak kod satır numaralarına eşleyen sözlük.
    * `max_results`: JSONPath sorgusunda döndürülecek en fazla eşleşme sayısı (`int`).

* **`_is_object_array(val)`**
  * **İşlevi:** Değerin boş olmayan ve en az bir sözlük (object) içeren liste olup olmadığını döndürür.
  * **Parametreler:**
    * `val`: Atanacak sayısal veya metinsel değer.

* **`extract_table_dataset(data, selected_path)`**
  * **İşlevi:** Seçili düğüm nesne dizisiyse sütun/satır veri setini; değilse belgedeki en yakın uygun diziyi önerir.
  * **Parametreler:**
    * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.
    * `selected_path`: Tablo görünümüne dönüştürülecek seçili JSON düğüm yolu demeti.

* **`export_table_to_csv_text(columns, rows)`**
  * **İşlevi:** Tablo sütun ve satırlarından Excel uyumlu (UTF-8) CSV metni üretir.
  * **Parametreler:**
    * `columns`: CSV başlık satırını oluşturan sütun adları listesi.
    * `rows`: CSV çıktısına dönüştürülecek tablo satır verileri listesi.

---

### [ib_json_file_mixin.py](ib_json_file_mixin.py)

**Modül Tanımı:** JSON Editör için dosya okuma, atomik kaydetme, hatalı JSON kayıt koruması, yeni/aç ve dış değişiklik algılama Mixin'i.

#### `JsonFileOpsMixin` (Sınıf)

JSON editörü için dosya yaşam döngüsü, atomik yazma ve dış değişiklik algılama metotlarını sağlar.

---

  * **`_compute_hash(text)`**
    * **İşlevi:** Metin içeriğinin SHA-256 özetini döndürür.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

  * **`_capture_disk_stat(self)`**
    * **İşlevi:** Diskteki dosyanın son değişiklik zamanını ve boyutunu kaydeder.

  * **`_load_initial_content(self, explicit_content)`**
    * **İşlevi:** Dosya içeriğini UTF-8 (BOM dahil) öncelikli okur veya verilen bellek içeriğini yükler.
    * **Parametreler:**
      * `explicit_content`: Dosya sisteminden okumak yerine doğrudan editöre yüklenecek açık metin içeriği.

  * **`new_json_document(self)`**
    * **İşlevi:** Yeni boş bir JSON belgesi başlatır; kaydedilmemiş değişiklik varsa onay ister (Ctrl+N).

  * **`open_json_file_dialog(self)`**
    * **İşlevi:** Diskten başka bir JSON/JSONL dosyası seçip bu pencerede açar (Ctrl+O).

  * **`_write_text_to_path(self, target_path, content)`**
    * **İşlevi:** JSON içeriğini satır sonunu koruyarak geçici dosya üzerinden hedefe atomik yazar.
    * **Parametreler:**
      * `target_path`: Günlük, CSV dışa aktarım veya JSON dosyasının yazılacağı hedef dosya yolu.
      * `content`: Dosyaya yazılacak, geçici betiğe aktarılacak veya editöre yüklenecek metin içeriği.

  * **`_confirm_invalid_json_save(self, text)`**
    * **İşlevi:** JSON/JSONL sözdizimi hatalıysa kaydetmeden önce kullanıcıdan açık onay ister.
    * **Parametreler:**
      * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

  * **`save_file(self)`**
    * **İşlevi:** Aktif JSON belgesini hatalı JSON koruması, isteğe bağlı .bak yedeği ve atomik yazma ile diske kaydeder (Ctrl+S).

  * **`save_file_as(self)`**
    * **İşlevi:** JSON içeriğini yeni bir yerel dosya yoluna atomik olarak kaydeder (Ctrl+Shift+S).

  * **`save_copy_and_edit(self)`**
    * **İşlevi:** Korumalı MTP veya yedek sürümünü yerel kopya olarak kaydedip düzenleme moduna geçirir.

  * **`reload_from_disk(self)`**
    * **İşlevi:** Dosyayı diskten yeniden yükler; kaydedilmemiş değişiklik varsa onay ister (Ctrl+R).

  * **`_on_window_focus_in(self, event)`**
    * **İşlevi:** Pencere odaklandığında yerel dosyanın dışarıdan değişip değişmediğini kontrol eder.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

---

### [ib_json_findbar_mixin.py](ib_json_findbar_mixin.py)

**Modül Tanımı:** JSON Editör için açılır-kapanır birleşik Bul ve Değiştir şeridi (Tümü / Anahtarlar / Değerler kapsam filtreli) Mixin'i.

#### `JsonFindBarMixin` (Sınıf)

JSON editörü için Ctrl+F / Ctrl+H ile açılan, Esc ile kapanan kapsam filtreli Bul/Değiştir şeridi sağlar.

---

  * **`_init_json_find_state(self)`**
    * **İşlevi:** Bul/Değiştir şeridi ve arama seçeneklerinin başlangıç durumlarını tanımlar.

  * **`_build_json_find_bar(self)`**
    * **İşlevi:** Başlangıçta gizli, Ctrl+F / Ctrl+H ile açılan JSON kapsam filtreli Bul ve Değiştir şeridini oluşturur.

  * **`_prefill_search_from_selection(self)`**
    * **İşlevi:** Kod alanında tek satırlık seçili bir metin varsa arama kutusuna otomatik doldurur.

  * **`toggle_find_bar(self, show, prefill_selection)`**
    * **İşlevi:** Birleşik Bul şeridini açar veya kapatır; açılırken seçili kelimeyi otomatik doldurabilir.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).
      * `prefill_selection`: Arama çubuğu açıldığında editördeki seçili metnin arama kutusuna otomatik doldurulup doldurulmayacağı (`bool`).

  * **`_focus_search(self)`**
    * **İşlevi:** Ctrl+F ile birleşik Bul şeridini açıp arama kutusuna odaklanır.

  * **`toggle_replace_bar(self, show)`**
    * **İşlevi:** Birleşik şerit içinde Değiştir (Ctrl+H) alt satırını açar veya kapatır.
    * **Parametreler:**
      * `show`: İlgili panelin/çubuğun açık mı (`True`) kapalı mı (`False`) olacağını belirler (`None` ise tersine çevirir).

  * **`toggle_search_option(self, option_name)`**
    * **İşlevi:** Büyük/küçük harf (Aa), tam kelime (\b) veya regex (.*) arama seçeneğini değiştirir.
    * **Parametreler:**
      * `option_name`: Durumu değiştirilecek arama seçeneği anahtarı (`"case"`, `"word"`, `"regex"`).

  * **`perform_search(self)`**
    * **İşlevi:** Aktif kapsam (Tümü/Anahtarlar/Değerler) ve seçeneklerle tüm JSON eşleşmelerini bulup vurgular.

  * **`_highlight_current_match(self)`**
    * **İşlevi:** Aktif arama eşleşmesini öne çıkarır ve görünür alana kaydırır.

  * **`replace_current_match(self)`**
    * **İşlevi:** Aktif eşleşmeyi yeni metinle değiştirir (salt-okunur modda engellenir).

  * **`replace_all_matches(self)`**
    * **İşlevi:** Aktif kapsamdaki tüm eşleşmeleri tek Undo bloğunda topluca değiştirir.

#### Bağımsız Fonksiyonlar

* **`_build_line_starts(text)`**
  * **İşlevi:** Metindeki her satırın 0-tabanlı başlangıç karakter indekslerini döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.

* **`_offset_to_tk_index(line_starts, offset)`**
  * **İşlevi:** 0-tabanlı karakter ofsetini Tkinter 'satır.sütun' indeksine çevirir.
  * **Parametreler:**
    * `line_starts`: Karakter ofsetlerini `(satır, sütun)` konumuna çevirmek için kullanılan satır başlangıç ofset listesi.
    * `offset`: Satır/sütun veya Tkinter indeksine çevrilecek 0-tabanlı karakter ofseti (`int`).

* **`find_json_scoped_matches(text, query, scope, case_sensitive, whole_word, use_regex)`**
  * **İşlevi:** JSON metninde Tümü, yalnızca Anahtarlar veya yalnızca Değerler kapsamında arama eşleşmelerini döndürür.
  * **Parametreler:**
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `query`: Metin veya JSON içeriğinde aranacak kelime ya da regex deseni.
    * `scope`: JSON arama kapsamı (`"all"`, `"keys"`, `"values"`).
    * `case_sensitive`: Arama eşleştirmesinin büyük/küçük harf duyarlı olup olmayacağını belirler (`bool`).
    * `whole_word`: Aramada yalnızca tam kelime sınırlarıyla eşleşme yapılıp yapılmayacağını belirler (`bool`).
    * `use_regex`: Arama sorgusunun düzenli ifade (Regular Expression) olarak yorumlanıp yorumlanmayacağını belirler (`bool`).

---

### [ib_json_toolbar_mixin.py](ib_json_toolbar_mixin.py)

**Modül Tanımı:** JSON Editör için üst menü çubuğu, 1. satır komut çubuğu ve 2. satır 6 gruplu ikonlu araç çubuğu Mixin'i.

#### `JsonToolbarMixin` (Sınıf)

JSON editörü için üst menü, komut çubuğu, 6 gruplu ikon çubuğu ve salt-okunur mod filtrelemesi sağlar.

---

  * **`_build_json_menubar(self)`**
    * **İşlevi:** Aktif moda göre (salt-okunurda düzenleme öğeleri gizli) JSON Editör üst menü çubuğunu oluşturur.

  * **`_build_top_command_bar(self)`**
    * **İşlevi:** 1. satır üst komut çubuğunu (Mod, Dosya, 4 Görünüm Modu, Bul/Fark/Yardım) ve tooltiplerini oluşturur.

  * **`_build_coding_toolbar(self)`**
    * **İşlevi:** 2. satır 6 mantıksal gruplu, 5 dikey ayraçlı ve zengin tooltipli ikon araç çubuğunu oluşturur.

  * **`_refresh_toolbars_for_mode(self)`**
    * **İşlevi:** Salt-okunur / düzenleme moduna göre üst komut barı, 2. satır ikonları ve Bul şeridini filtreler.

  * **`_sync_toolbar_toggle_states(self)`**
    * **İşlevi:** Aktif görünüm modu, Bul şeridi ve toggle düğmelerinin mavi vurgu rengini senkronlar.

  * **`_show_export_menu(self)`**
    * **İşlevi:** ⇄ düğmesinin altında dışa aktarma ve dönüştürme açılır menüsünü gösterir.

  * **`copy_as_python_dict(self)`**
    * **İşlevi:** Geçerli JSON verisini Python dict/list biçiminde (True/False/None) panoya kopyalar.

  * **`export_minified_json_file(self)`**
    * **İşlevi:** Geçerli JSON içeriğini tek satırlık sıkıştırılmış .json dosyası olarak kaydeder.

  * **`_notify_upcoming_phase(self, feature_name, phase_no)`**
    * **İşlevi:** Henüz uygulanmamış Faz 3/4 düğmeleri için kullanıcıya net bilgi mesajı gösterir.
    * **Parametreler:**
      * `feature_name`: Kullanıcıya yakında ekleneceği bildirilen JSON editör özelliğinin adı.
      * `phase_no`: Yakında ekleneceği bildirilen JSON editör geliştirme fazı numarası (`int`).

  * **`repair_current_json(self)`**
    * **İşlevi:** Hızlı JSON onarım kancası (Faz 3'te uygulanacaktır).

  * **`add_tree_node_action(self)`**
    * **İşlevi:** Ağaç düğümü ekleme kancası (Faz 3'te uygulanacaktır).

  * **`edit_tree_node_action(self)`**
    * **İşlevi:** Ağaç düğümü düzenleme kancası (Faz 3'te uygulanacaktır).

  * **`delete_tree_node_action(self)`**
    * **İşlevi:** Ağaç düğümü silme kancası (Faz 3'te uygulanacaktır).

  * **`open_jsonpath_filter_action(self)`**
    * **İşlevi:** JSONPath/anahtar filtresi kancası (Faz 3'te uygulanacaktır).

  * **`toggle_json_live_diff(self)`**
    * **İşlevi:** Canlı disk farkı kancası (Faz 4'te uygulanacaktır).

  * **`toggle_json_pre_save_backup(self)`**
    * **İşlevi:** Kayıt öncesi .bak yedeği kancası (Faz 4'te uygulanacaktır).

  * **`open_json_version_compare(self)`**
    * **İşlevi:** Yedek sürüm karşılaştırma kancası (Faz 4'te uygulanacaktır).

  * **`open_json_help(self)`**
    * **İşlevi:** JSON Editör yardımı kancası (Faz 4'te ib_json_yardim.html ile bağlanacaktır).

---

### [ib_json_tree_mixin.py](ib_json_tree_mixin.py)

**Modül Tanımı:** JSON Editör için tembel yüklemeli (Lazy) ağaç görünümü, Bölünmüş Mod senkronizasyonu ve tıklanabilir Breadcrumb Mixin'i.

#### `JsonTreeViewMixin` (Sınıf)

Lazy ttk.Treeview JSON ağacı, Bölünmüş Mod çift yönlü senkronizasyonu ve Breadcrumb yol çubuğu sağlar.

---

  * **`_init_json_tree_state(self)`**
    * **İşlevi:** Ağaç görünümü, düğüm eşleme sözlükleri, görünüm modu ve Breadcrumb durumlarını başlatır.

  * **`_build_breadcrumb_bar(self, parent_frame)`**
    * **İşlevi:** Seçili JSON düğümünün tıklanabilir yol kırıntılarını ve JSONPath kopyalama düğmesini oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`_build_split_workspace(self, parent_frame)`**
    * **İşlevi:** Sol Lazy Ağaç + Sağ Ham Kod Bölünmüş Mod alanını ve görünüm çerçevelerini oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`_build_json_tree_widget(self, parent_frame)`**
    * **İşlevi:** Koyu temalı, 3 sütunlu (Düğüm, Tip, Değer) Lazy ttk.Treeview bileşenini oluşturur.
    * **Parametreler:**
      * `parent_frame`: Alt arayüz bileşeninin yerleştirileceği üst Tkinter/CTk çerçeve bileşeni.

  * **`_on_tree_double_click(self, event)`**
    * **İşlevi:** Ağaçta yaprak düğüme çift tıklandığında (düzenleme modunda) değer düzenleme penceresini açar.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`set_view_mode(self, mode, initial)`**
    * **İşlevi:** Görünüm modunu ('split', 'tree', 'code' veya 'table') uygular ve üst araç çubuğunu günceller.
    * **Parametreler:**
      * `mode`: Görüntüleme modu (`"split"`, `"code"` veya `"tree"`).
      * `initial`: İlk pencere açılışında arayüz güncellemesinin zorlanıp zorlanmayacağını belirten bayrak (`bool`).

  * **`_capture_open_tree_jpaths(self)`**
    * **İşlevi:** Yenileme öncesinde ağaçta açık olan düğümlerin JSONPath kümesini kaydeder.

  * **`refresh_json_tree(self, data, raw_text)`**
    * **İşlevi:** Geçerli JSON verisinden kök düğümü ve ilk katmanı tembel (Lazy) olarak yükler; açık yolları korur.
    * **Parametreler:**
      * `data`: İşlenecek veya analiz edilecek veri kümesi veya nesnesi.
      * `raw_text`: Ayrıştırılacak ham JSON veya tipli değer metni.

  * **`_get_value_tree_tag(self, value)`**
    * **İşlevi:** Değerin Python tipine göre Treeview renklendirme etiketini döndürür.
    * **Parametreler:**
      * `value`: Atanacak veya güncellenecek özellik değeri.

  * **`_insert_tree_node(self, parent_iid, key_label, value, path_tuple)`**
    * **İşlevi:** Tek bir JSON düğümünü ağaca ekler; konteyner ise tembel yükleme için placeholder koyar.
    * **Parametreler:**
      * `parent_iid`: Yeni JSON düğümünün ekleneceği üst Treeview düğüm kimliği (`""` ise kök).
      * `key_label`: JSON ağacında görüntülenecek düğüm anahtarı veya dizi indeks etiketi.
      * `value`: Atanacak veya güncellenecek özellik değeri.
      * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.

  * **`_populate_tree_children(self, iid)`**
    * **İşlevi:** Tembel yüklenen bir konteyner düğümün gerçek çocuklarını ilk açılışta ağaca ekler.
    * **Parametreler:**
      * `iid`: Alt öğeleri yüklenecek Treeview ağaç düğümü kimliği (`iid`).

  * **`_on_tree_node_open(self, _event)`**
    * **İşlevi:** Ağaçta bir düğüm açıldığında tembel çocuklarını yükler.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_on_tree_node_select(self, _event)`**
    * **İşlevi:** Ağaçta bir düğüm seçildiğinde Breadcrumb'ı günceller ve Bölünmüş Modda kod satırına atlar.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_jump_code_to_line_and_flash(self, line_no)`**
    * **İşlevi:** Sağdaki kod editöründe belirtilen satıra zıplar ve kısa süreli mavi vurgu uygular.
    * **Parametreler:**
      * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).

  * **`_clear_tree_goto_flash(self)`**
    * **İşlevi:** Ağaçtan kod satırına atlama sonrası geçici vurguyu temizler.

  * **`_render_breadcrumb(self, path_tuple)`**
    * **İşlevi:** Seçili düğümün yol kırıntılarını tıklanabilir butonlar halinde Breadcrumb çubuğuna çizer.
    * **Parametreler:**
      * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.

  * **`select_tree_node_by_path(self, path_tuple)`**
    * **İşlevi:** Verilen yol tuple'ına kadar tüm ebeveynleri açıp hedef düğümü seçer ve koda zıplar.
    * **Parametreler:**
      * `path_tuple`: JSON veri ağacındaki hedef düğümü kök düğümden itibaren tanımlayan anahtar/indeks demeti.

  * **`expand_all_tree_nodes(self, max_nodes)`**
    * **İşlevi:** Ağaçtaki tüm düğümleri güvenli üst sınır dahilinde açar.
    * **Parametreler:**
      * `max_nodes`: JSON ağacında tek seferde toplu genişletilecek maksimum düğüm sayısı (`int`).

  * **`collapse_all_tree_nodes(self)`**
    * **İşlevi:** Kök düğümü açık bırakarak ağaçtaki tüm alt düğümleri kapatır.

  * **`copy_selected_jsonpath(self)`**
    * **İşlevi:** Seçili ağaç düğümünün JSONPath ifadesini panoya kopyalar.

  * **`copy_selected_subtree_json(self)`**
    * **İşlevi:** Seçili ağaç düğümünün (veya tüm belgenin) biçimli JSON karşılığını panoya kopyalar.

#### Bağımsız Fonksiyonlar

* **`_format_tree_node_display(key_label, value)`**
  * **İşlevi:** JSON düğümü için ağaç sütun metni (etiket), tip rozeti ve kısa değer ön izlemesini döndürür.
  * **Parametreler:**
    * `key_label`: JSON ağacında görüntülenecek düğüm anahtarı veya dizi indeks etiketi.
    * `value`: Atanacak veya güncellenecek özellik değeri.

---

### [ib_json_viewer_dialog.py](ib_json_viewer_dialog.py)

**Modül Tanımı:** JSON dosyalarını sözdizimi renkli, canlı doğrulamalı ve bağlam korumalı görüntüleyen/düzenleyen pencere modülü.

#### `JsonViewerDialog` (Sınıf)

JSON dosyalarını canlı doğrulama, sözdizimi renklendirme ve bağlam korumasıyla görüntüleyip düzenleyen pencere.

---

  * **`__init__(self, parent, file_path, item_data, diff_line_tags, read_only, source_context, content)`**
    * **İşlevi:** JSON Görüntüleyici/Editör penceresini bağlam koruması, atomik kayıt ve canlı doğrulamayla başlatır.
    * **Parametreler:**
      * `parent`: Üst pencere veya taşıyıcı arayüz bileşeni referansı.
      * `file_path`: İşlem yapılacak veya açılacak dosyanın mutlak dosya yolu.
      * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.
      * `diff_line_tags`: Canlı disk/yedek karşılaştırmasında satırlara uygulanacak fark etiketleri sözlüğü.
      * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).
      * `source_context`: JSON veya Python dosyasının nereden açıldığını belirten kaynak bağlamı (`"disk"`, `"mtp"` vb.).
      * `content`: Dosyaya yazılacak, geçici betiğe aktarılacak veya editöre yüklenecek metin içeriği.

  * **`_update_window_title(self)`**
    * **İşlevi:** Dosya adı, kirli durum (*) ve bağlam bilgisine göre pencere başlığını günceller.

  * **`build_ui(self)`**
    * **İşlevi:** Üst komut çubuğu, 2. satır 6 gruplu ikon çubuğu, Bul/Değiştir, Filtre, Breadcrumb ve Bölünmüş Modu oluşturur.

  * **`_on_escape_key(self, _event)`**
    * **İşlevi:** Esc basıldığında geçici çubukları kapatır; salt-okunur moddaysa pencereyi kapatır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_bind_window_shortcuts(self)`**
    * **İşlevi:** JSON editörü pencere düzeyindeki tüm klavye kısayollarını bağlar.

  * **`_populate_code(self)`**
    * **İşlevi:** Başlangıç JSON metnini kod alanına yükler, renklendirir ve doğrular.

  * **`_update_meta_status(self)`**
    * **İşlevi:** Sağ durum çubuğunda dosya kodlaması, satır sonu ve bayt boyutunu günceller.

  * **`_on_code_key(self, event)`**
    * **İşlevi:** Salt-okunur modda yazma tuşlarını engeller; izinli kısayollara izin verir.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_text_modified(self, _event)`**
    * **İşlevi:** Kod metni değiştiğinde kirli durumu, satır numaralarını, renklendirmeyi ve doğrulamayı günceller.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`_update_cursor_status(self)`**
    * **İşlevi:** İmleç satır/sütun bilgisini, aktif satır vurgusunu ve parantez eşleştirmesini günceller.

  * **`_update_save_button_ui(self)`**
    * **İşlevi:** Kaydet düğmesinin kirli (*) görünümünü günceller.

  * **`_refresh_mode_ui(self)`**
    * **İşlevi:** Aktif Salt-Okunur / Düzenleme moduna göre başlık, üst menü ve iki araç çubuğunu yeniler.

  * **`on_mode_button_click(self)`**
    * **İşlevi:** Korumalı bağlamda Farklı Kaydet & Düzenle akışını, yerel dosyada mod geçişini başlatır.

  * **`set_read_only(self, read_only)`**
    * **İşlevi:** Salt-okunur ve düzenleme modları arasında güvenli geçiş yapar; salt-okunurda Değiştir ve Disk Farkını kapatır.
    * **Parametreler:**
      * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).

  * **`undo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda son değişikliği geri alır (Ctrl+Z).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`redo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda geri alınan değişikliği yineler (Ctrl+Y).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`cut_selected_text(self, _event)`**
    * **İşlevi:** Seçili metni panoya keser (Ctrl+X).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`paste_from_clipboard(self, _event)`**
    * **İşlevi:** Panodaki metni imleç konumuna yapıştırır (Ctrl+V).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`select_all_text(self, _event)`**
    * **İşlevi:** Kod alanındaki tüm JSON metnini seçer (Ctrl+A).
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`goto_line_dialog(self)`**
    * **İşlevi:** Kullanıcıdan satır numarası alıp doğrudan o satıra zıplar (Ctrl+G).

  * **`apply_editor_font_size(self)`**
    * **İşlevi:** Kod alanı ve satır numaralarının yazı tipi boyutunu günceller.

  * **`change_font_size(self, delta)`**
    * **İşlevi:** Yazı tipi boyutunu büyütür/küçültür ve SQLite ayarlarına kaydeder.
    * **Parametreler:**
      * `delta`: JSON editör yazı tipi boyutuna uygulanacak punto artışı/azalışı (`int`).

  * **`toggle_wrap(self)`**
    * **İşlevi:** Uzun satırlar için satır kaydırma (Word Wrap) modunu açar veya kapatır (Alt+Z).

  * **`copy_all_json(self)`**
    * **İşlevi:** Editördeki tüm JSON içeriğini panoya kopyalar.

  * **`show_context_menu(self, event)`**
    * **İşlevi:** Kod alanında sağ tık bağlam menüsünü aktif moda göre gösterir.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_close(self)`**
    * **İşlevi:** Kaydedilmemiş değişiklik varsa kullanıcıya Kaydet/Kaydetme/İptal sorarak pencereyi kapatır.

  * **`_cancel_pending_timers(self)`**
    * **İşlevi:** Pencere kapanırken debouncer ve ağaç atlama vurgusu zamanlayıcılarını iptal eder.

  * **`destroy(self)`**
    * **İşlevi:** Pencere yok edilmeden önce bekleyen Tkinter zamanlayıcılarını temizler.

#### Bağımsız Fonksiyonlar

* **`open_json_item_in_editor(app, item_data, read_only)`**
  * **İşlevi:** Ana pencere sağ tablosundan seçilen JSON/JSONL dosyasını (yerel veya MTP) JSON Editöründe (isteğe bağlı salt-okunur/viewer modunda) açar.
  * **Parametreler:**
    * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.
    * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).

* **`_format_byte_size(num_bytes)`**
  * **İşlevi:** Bayt cinsinden dosya boyutunu okunabilir (B / KB / MB) metnine çevirir.
  * **Parametreler:**
    * `num_bytes`: Okunabilir boyut metnine (KB/MB/GB) dönüştürülecek bayt miktarı (`int`).

---

### [ib_markdown_editor_mixin.py](ib_markdown_editor_mixin.py)

**Modül Tanımı:** Markdown Görüntüleyici/Editör penceresi için dosya/DB kaydı, Dirty State, bağlam koruması ve MD biçimlendirme yardımcıları.

#### `MarkdownEditorMixin` (Sınıf)

Markdown editörü için dosya/DB içerik yönetimi, atomik kayıt, Dirty State ve MD biçimlendirme metotlarını sağlayan Mixin sınıfıdır.

  * **`_compute_content_hash(text)`**
    * **İşlevi:** Verilen Markdown metninin SHA-256 özetini hesaplar.
    * **Parametreler:**
      * `text`: Özeti hesaplanacak Markdown metni.

  * **`_extract_raw_toc_entries(text)`**
    * **İşlevi:** Ham Markdown metnindeki başlıkları (`#..######`) kod bloklarını atlayarak `(seviye, başlık, satır indeksi)` listesi olarak çıkarır.
    * **Parametreler:**
      * `text`: Taranacak ham Markdown metni.

  * **`_capture_disk_stat(self)`**
    * **İşlevi:** Diskteki Markdown dosyasının `mtime` ve boyut bilgisini kaydeder.

  * **`_load_initial_content(self, initial_content)`**
    * **İşlevi:** Belge içeriğini bellekten/veritabanından veya diskteki dosyadan UTF-8 öncelikli olarak yükler.
    * **Parametreler:**
      * `initial_content`: Bellekten/veritabanından doğrudan verilen Markdown metni (`None` ise dosyadan okunur).

  * **`_recompute_text_stats(self, text)`**
    * **İşlevi:** Verilen metne göre satır ve kelime sayacı değerlerini günceller.
    * **Parametreler:**
      * `text`: İstatistikleri hesaplanacak metin.

  * **`get_content(self)`**
    * **İşlevi:** Aktif Markdown içeriğini (düzenleme modundaysa canlı metin alanından) döndürür.

  * **`set_content(self, text, mark_clean)`**
    * **İşlevi:** Program tarafından (örneğin veritabanından) yeni Markdown içeriğini pencereye yükler.
    * **Parametreler:**
      * `text`: Yüklenecek Markdown metni.
      * `mark_clean`: Yükleme sonrası değişiklik durumunun temiz (`False`) işaretlenip işaretlenmeyeceği.

  * **`_on_text_modified(self, _event)`**
    * **İşlevi:** Düzenleme modunda metin değiştikçe Dirty State, sayaçlar ve İçindekiler listesini günceller.
    * **Parametreler:**
      * `_event`: Tk `<<Modified>>` olayı nesnesi.

  * **`_refresh_raw_toc_live(self)`**
    * **İşlevi:** Düzenleme modundayken İçindekiler başlık listesini canlı metinden günceller.

  * **`_write_text_to_path(self, target_path, content)`**
    * **İşlevi:** Markdown metnini mevcut satır sonu biçimini koruyarak geçici dosya üzerinden hedefe atomik yazar.
    * **Parametreler:**
      * `target_path`: Yazılacak hedef dosya yolu.
      * `content`: Diske yazılacak Markdown içeriği.

  * **`_has_external_disk_change(self)`**
    * **İşlevi:** Diskteki dosyanın `mtime` veya boyut bilgisinin son bilinen durumdan farklı olup olmadığını döndürür.

  * **`check_external_change(self, for_save)`**
    * **İşlevi:** Diskte dış değişiklik tespit edilirse kullanıcıyı uyarır ve isterse dosyayı yeniden yükler.
    * **Parametreler:**
      * `for_save`: Kontrolün kaydetme öncesinde yapılıp yapılmadığı.

  * **`save_document(self)`**
    * **İşlevi:** Mevcut içeriği bağlama göre veritabanı geri-çağırımına sunar veya yerel dosyaya atomik kaydeder.

  * **`save_file(self)`**
    * **İşlevi:** `save_document` metodunun `PyEditorDialog` uyumlu takma adıdır.

  * **`_suggest_md_filename(self)`**
    * **İşlevi:** Farklı Kaydet / Dosyaya Kaydet diyaloğu için varsayılan `.md` dosya adı önerir.

  * **`export_to_file(self, target_path, dialog_title)`**
    * **İşlevi:** Mevcut Markdown içeriğini (veritabanı bağlamını bozmadan) seçilen `.md` dosyasına kaydeder.
    * **Parametreler:**
      * `target_path`: Doğrudan yazılacak hedef dosya yolu (`None` ise dosya seçme diyaloğu açılır).
      * `dialog_title`: Dosya kaydetme diyaloğu başlığı.

  * **`save_file_as(self, dialog_title)`**
    * **İşlevi:** İçeriği yeni bir `.md` dosyasına kaydeder; veritabanı modundaysa dışa aktarır, dosya modundaysa yeni yola geçer.
    * **Parametreler:**
      * `dialog_title`: Dosya kaydetme diyaloğu başlığı.

  * **`save_copy_and_edit(self)`**
    * **İşlevi:** Korumalı MTP veya yedek sürümü Markdown dosyasını yerel diske kaydedip düzenleme modunda açar.

  * **`reload_from_disk(self, force)`**
    * **İşlevi:** Yerel Markdown dosyasını diskten yeniden okur; kaydedilmemiş değişiklik varsa onay ister.
    * **Parametreler:**
      * `force`: `True` ise kullanıcı onayı sormadan yeniden yükler.

  * **`undo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda son metin değişikliğini geri alır (`Ctrl+Z`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`redo_edit(self, _event)`**
    * **İşlevi:** Düzenleme modunda geri alınan değişikliği yineler (`Ctrl+Y` / `Ctrl+Shift+Z`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`cut_selected_text(self, _event)`**
    * **İşlevi:** Düzenleme modunda seçili metni panoya keser (`Ctrl+X`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`paste_from_clipboard(self, _event)`**
    * **İşlevi:** Düzenleme modunda panodaki metni imleç konumuna veya seçimin üzerine yapıştırır (`Ctrl+V`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`select_all_text(self, _event)`**
    * **İşlevi:** Belge alanındaki tüm metni seçer (`Ctrl+A`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`md_wrap_selection(self, prefix, suffix, placeholder)`**
    * **İşlevi:** Düzenleme modunda seçili metni Markdown işaretleriyle akıllıca sarar; zaten aynı işaretlerle sarılıysa işaretleri kaldırır (toggle), seçim yoksa yer tutucu ekler.
    * **Parametreler:**
      * `prefix`: Başa eklenecek Markdown işareti.
      * `suffix`: Sona eklenecek Markdown işareti.
      * `placeholder`: Seçim yoksa eklenecek varsayılan yer tutucu metin.

  * **`md_prefix_lines(self, prefix)`**
    * **İşlevi:** Düzenleme modunda seçili satırların (veya aktif satırın) başına Markdown öneki ekler.
    * **Parametreler:**
      * `prefix`: Satır başına eklenecek Markdown öneki (ör. `# `, `- `, `> `).

  * **`md_insert_code_block(self)`**
    * **İşlevi:** Düzenleme modunda çok satırlı kod bloğu şablonu ekler.

  * **`md_insert_link(self)`**
    * **İşlevi:** Düzenleme modunda Markdown bağlantı şablonu ekler.

  * **`md_insert_table(self)`**
    * **İşlevi:** Düzenleme modunda örnek Markdown tablo şablonu ekler.

  * **`md_insert_hr(self)`**
    * **İşlevi:** Düzenleme modunda yatay ayırıcı çizgi (`---`) ekler.

  * **`_on_close(self)`**
    * **İşlevi:** Pencere kapatılırken kaydedilmemiş değişiklik varsa Kaydet / Kaydetme / İptal onayı ister.

#### Bağımsız Fonksiyonlar

* **`detect_md_source_context(file_path, source_context, has_memory_content)`**
  * **İşlevi:** Markdown belgesinin yerel dosya, veritabanı, MTP önizleme veya yedek sürümü bağlamında açıldığını belirler.
  * **Parametreler:**
    * `file_path`: Açılan Markdown dosyasının yolu (yoksa `None`).
    * `source_context`: Açıkça belirtilen kaynak bağlamı adı.
    * `has_memory_content`: Belgenin bellekten/veritabanından doğrudan metin içeriğiyle açılıp açılmadığı.

---

### [ib_markdown_renderer.py](ib_markdown_renderer.py)

**Modül Tanımı:** ib_markdown_renderer.py modülü işlevsel görevleri yerine getirir.

#### Bağımsız Fonksiyonlar

* **`_slugify(text)`**
  * **İşlevi:** Başlık metnini Markdown iç bağlantı (`#anchor`) kimliğine dönüştürür.
  * **Parametreler:**
    * `text`: Dönüştürülecek başlık metni.

* **`_setup_markdown_tags(tb, base_size)`**
  * **İşlevi:** Tkinter Text bileşeni için tüm Markdown tipografi ve renk etiketlerini tanımlar.
  * **Parametreler:**
    * `tb`: Etiketlerin tanımlanacağı `tkinter.Text` bileşeni.
    * `base_size`: Temel gövde metni yazı tipi boyutu.

* **`_extract_refs_and_footnotes(lines)`**
  * **İşlevi:** Referans link tanımları (`[id]: url`) ile dipnot tanımlarını (`[^id]: metin`) ayırır.
  * **Parametreler:**
    * `lines`: Markdown belgesinin ham satır listesi.

* **`_bind_link(tb, tag_name, target, anchors)`**
  * **İşlevi:** Tıklanabilir iç (#anchor) veya dış (http/https) bağlantı etiketi bağlar.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `tag_name`: Bağlantı için oluşturulan benzersiz etiket adı.
    * `target`: Hedef URL veya `#anchor` kimliği.
    * `anchors`: Belge içi çapa konumlarını tutan sözlük.

* **`_apply_span_style(tb, text, style_str, base_tags, dyn_counter)`**
  * **İşlevi:** HTML `<span style="...">` içindeki `color` ve `font-size` stillerini uygular.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `text`: Eklenecek metin içeriği.
    * `style_str`: CSS `style` öznitelik metni.
    * `base_tags`: Temel metin etiketleri listesi.
    * `dyn_counter`: Dinamik etiket sayacı listesi.

* **`_insert_inline(tb, text, base_tags, refs, anchors, dyn_counter, base_dir, img_max_w, _depth)`**
  * **İşlevi:** Satır içi Markdown biçimlerini (kalın, italik, kod, link, emoji, HTML) ekler.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `text`: İşlenecek satır metni.
    * `base_tags`: Satıra uygulanacak temel etiketler.
    * `refs`: Referans stili bağlantı sözlüğü.
    * `anchors`: Belge içi çapa konumları sözlüğü.
    * `dyn_counter`: Dinamik etiket sayacı listesi.
    * `base_dir`: Satır içi HTML <img> etiketlerindeki göreli yerel görsel yollarını çözümlemek için kullanılan temel dizin yoludur (varsayılan None).
    * `img_max_w`: Satır içi yerel görsellerin ölçeklenmesinde kullanılan piksel cinsinden azami genişlik sınırıdır (varsayılan 420).
    * `_depth`: İç içe geçmiş satır içi biçimlendirmeler için özyineleme derinliğini takip eden ve en fazla 3 düzeyle sınırlanan tamsayı sayaçtır (varsayılan 0).

* **`_load_md_photo(tb, src, base_dir, max_w, max_h)`**
  * **İşlevi:** Yerel görsel dosyasını Pillow ile ölçekleyip `ImageTk.PhotoImage` olarak döndürür.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `src`: Görsel dosyasının göreli veya mutlak yolu.
    * `base_dir`: Markdown dosyasının bulunduğu klasör yolu.
    * `max_w`: Görselin ölçekleneceği maksimum genişlik (piksel).
    * `max_h`: Görselin ölçekleneceği maksimum yükseklik (piksel).

* **`_render_image_gallery_row(tb, cells, base_dir, max_cell_w)`**
  * **İşlevi:** Görsel içeren HTML veya Markdown tablo satırını yan yana görsel kartları olarak çizer.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `cells`: `(src, caption, req_w)` demetlerinden oluşan hücre listesi.
    * `base_dir`: Markdown dosyasının bulunduğu klasör yolu.
    * `max_cell_w`: Her görsel hücresinin maksimum genişliği (piksel).

* **`_render_html_table(tb, html_block, base_dir, img_max_w)`**
  * **İşlevi:** HTML `<table>` bloğundaki satırları ve `<img>` hücrelerini yan yana görsel veya metin olarak çizer.
  * **Parametreler:**
    * `tb`: Hedef `tkinter.Text` bileşeni.
    * `html_block`: Ham HTML tablo metni.
    * `base_dir`: Markdown dosyasının bulunduğu klasör yolu.
    * `img_max_w`: Tablo görselleri için referans maksimum genişlik.

* **`_render_table(tb, table_lines, base_dir, img_max_w)`**
  * **İşlevi:** Markdown tablosunu grid tabanlı koyu tema tablosu veya tüm veri hücreleri bağımsız görsellerden oluşuyorsa yan yana görsel galerisi olarak çizer.
  * **Parametreler:**
    * `tb`: Çizimin yapılacağı Tk `Text` bileşeni.
    * `table_lines`: Markdown tablosunu oluşturan ham satır listesi.
    * `base_dir`: Göreli görsel yollarının çözümleneceği temel klasör yolu (isteğe bağlı).
    * `img_max_w`: Tablo ve görsel hücreleri için azami piksel genişliği.

* **`render_markdown_to_text(textbox, md_text, base_size, toc_out, base_dir, img_max_w)`**
  * **İşlevi:** Verilen Markdown metnini CTkTextbox veya tk.Text bileşenine zengin biçimlendirme ile çizer.
  * **Parametreler:**
    * `textbox`: İçeriğin çizileceği `CTkTextbox` veya `tkinter.Text` bileşeni.
    * `md_text`: İşlenecek tam Markdown metni.
    * `base_size`: Temel gövde metni yazı tipi boyutu.
    * `toc_out`: Çıkarılan `(seviye, başlık, indeks)` kayıtlarının ekleneceği isteğe bağlı liste.
    * `base_dir`: Göreli yerel görsel yollarının çözümleneceği klasör yolu.
    * `img_max_w`: Gömülü görsellerin maksimum genişliği (piksel).

---

### [ib_markdown_viewer_dialog.py](ib_markdown_viewer_dialog.py)

**Modül Tanımı:** Markdown dosyalarının tamamını ana pencere konum ve boyutunda, İçindekiler kenar çubuğu, ham/biçimli görünüm geçişi, arama ve sağ tık menüsüyle gösteren penceredir.

#### `MarkdownViewerDialog` (Sınıf)

Markdown belgelerini dosya veya veritabanı içeriğinden biçimli görüntüleyen, düzenleyen ve dosyaya/veritabanına kaydedebilen penceredir.

  * **`__init__(self, parent, file_path, item_data, diff_line_tags, content, document_title, read_only, source_context, on_save_callback, base_dir)`**
    * **İşlevi:** Markdown görüntüleyici/editör penceresini dosya veya veritabanı içeriğiyle başlatır.
    * **Parametreler:**
      * `parent`: Pencereyi açan ana uygulama penceresi referansı.
      * `file_path`: İçeriği gösterilecek veya düzenlenecek Markdown dosyasının tam yolu (veritabanı modunda `None`).
      * `item_data`: Dosyaya ait özet meta veri sözlüğü.
      * `diff_line_tags`: Karşılaştırmadan gelen satır numarası -> fark etiketi eşleşmesi; doluysa ham kaynak salt-okunur modunda açılır.
      * `content`: Programın veritabanından veya bellekten doğrudan sunduğu Markdown metni.
      * `document_title`: Veritabanı veya yeni belge modunda başlıkta gösterilecek belge adı.
      * `read_only`: Pencerenin salt-okunur (`True`) veya doğrudan düzenleme (`False`) modunda açılmasını belirler.
      * `source_context`: Kaynak bağlamı (`local`, `database`, `mtp_temp`, `backup_version`).
      * `on_save_callback`: Veritabanı/bellek modunda kaydetme sırasında düzenlenen Markdown içeriğini programa ileten geri-çağırım fonksiyonu.
      * `base_dir`: Belge içindeki göreli görsellerin çözümleneceği taban klasör yolu.

  * **`_bind_window_shortcuts(self)`**
    * **İşlevi:** Pencere düzeyindeki arama, kaydetme, mod geçişi ve kapatma kısayollarını bağlar.

  * **`_on_ctrl_mousewheel(self, event)`**
    * **İşlevi:** Ctrl + Fare tekerleği ile Markdown yazı tipi boyutunu büyütür veya küçültür.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_on_save_shortcut(self, _event)`**
    * **İşlevi:** `Ctrl+S` kısayolu ile belgeyi dosyaya veya veritabanı geri-çağırımına kaydeder.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_save_as_shortcut(self, _event)`**
    * **İşlevi:** `Ctrl+Shift+S` kısayolu ile mevcut içeriği bir `.md` dosyasına kaydeder.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_toggle_edit_shortcut(self, _event)`**
    * **İşlevi:** `Ctrl+E` kısayolu ile salt-okunur önizleme ve düzenleme modu arasında geçiş yapar.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_reload_shortcut(self, _event)`**
    * **İşlevi:** `Ctrl+R` kısayolu ile yerel dosyayı diskten yeniden yükler.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_window_focus_in(self, event)`**
    * **İşlevi:** Pencere odaklandığında yerel dosyada dış değişiklik olup olmadığını denetler.
    * **Parametreler:**
      * `event`: Odaklanma olayı nesnesi.

  * **`build_ui(self)`**
    * **İşlevi:** Üst araç çubuğunu, düzenleme biçimlendirme çubuğunu, İçindekiler panelini, belge alanını ve durum çubuğunu oluşturur.

  * **`_on_doc_key(self, event)`**
    * **İşlevi:** Salt-okunur modda yazma tuşlarını engeller; düzenleme modunda serbest bırakır.
    * **Parametreler:**
      * `event`: Metin alanı klavye olayı nesnesi.

  * **`_on_doc_copy_shortcut(self, _event)`**
    * **İşlevi:** Biçimli salt-okunur modda gömülü renkli emojileri gerçek Unicode karakter olarak panoya kopyalar.
    * **Parametreler:**
      * `_event`: `Ctrl+C` kısayolunu tetikleyen Tkinter klavye olayı nesnesi (varsayılan `None`).

  * **`on_edit_mode_button_click(self)`**
    * **İşlevi:** Düzenle/Önizleme düğmesine tıklandığında korumalı bağlamda farklı kaydetmeyi, aksi halde mod geçişini yürütür.

  * **`set_read_only(self, read_only)`**
    * **İşlevi:** Salt-okunur görüntüleme ve Markdown düzenleme modları arasında kaydedilmemiş içeriği koruyarak geçiş yapar.
    * **Parametreler:**
      * `read_only`: Hedef salt-okunur durumu (`True` önizleme, `False` düzenleme).

  * **`render_document(self)`**
    * **İşlevi:** Belgeyi aktif moda (Düzenleme, Ham Kaynak veya Biçimli Markdown) göre çizer ve İçindekiler listesini günceller.

  * **`_rebuild_toc(self)`**
    * **İşlevi:** Belgeden çıkarılan başlıkları sol İçindekiler paneline yerleştirir.

  * **`_jump_to_toc_index(self, target_index)`**
    * **İşlevi:** İçindekiler başlığına tıklandığında belgeyi ilgili satıra kaydırır ve düzenleme modunda imleci taşır.
    * **Parametreler:**
      * `target_index`: Atlanacak Tk metin indeksi (ör. `"12.0"`).

  * **`toggle_toc(self)`**
    * **İşlevi:** Sol İçindekiler panelini gösterir veya gizler.

  * **`toggle_raw_mode(self)`**
    * **İşlevi:** Salt-okunur modda Biçimli Markdown görünümü ile ham kaynak metin görünümü arasında geçiş yapar.

  * **`change_font_size(self, delta)`**
    * **İşlevi:** Belge yazı tipi boyutunu artırır/azaltır ve tercihi veritabanına kaydeder.
    * **Parametreler:**
      * `delta`: Yazı tipi boyutu değişim miktarı (+1 veya -1).

  * **`copy_all_markdown(self)`**
    * **İşlevi:** Markdown belgesinin güncel ham kaynak içeriğini panoya kopyalar.

  * **`show_context_menu(self, event)`**
    * **İşlevi:** Belge alanında sağ tıklandığında düzenleme, kaydetme, görünüm ve kopyalama bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tık fare olayı nesnesi.

---

### [ib_md_insert_mixin.py](ib_md_insert_mixin.py)

**Modül Tanımı:** Markdown Editör için uyarı kutuları, görev listesi, ek biçimler, renkli metin, dil seçimli kod bloğu, tablo/bağlantı/görsel/dipnot ve emoji/rozet araçları.

#### `MarkdownInsertMixin` (Sınıf)

Markdown Editör için zengin MD ekleme komutları, biçim çubuğu düğmeleri ve etkileşimli sihirbazları sağlayan Mixin sınıfıdır.

  * **`_bind_md_insert_shortcuts(self)`**
    * **İşlevi:** Faz 3 zengin biçimlendirme, görev listesi ve tarih/saat kısayollarını (`Ctrl+Shift+X`, `Ctrl+Shift+U`, `Ctrl+U`, `F5`) bağlar.

  * **`_build_md_format_bar_buttons(self)`**
    * **İşlevi:** Düzenleme modu Markdown biçimlendirme çubuğundaki tüm hızlı erişim düğmelerini oluşturur.

  * **`_popup_menu_under_widget(self, menu, widget)`**
    * **İşlevi:** Açılır menüyü belirtilen araç çubuğu düğmesinin hemen altında gösterir.
    * **Parametreler:**
      * `menu`: Gösterilecek Tk `Menu` nesnesi.
      * `widget`: Menünün hizalanacağı araç çubuğu düğmesi.

  * **`_show_callout_popup(self)`**
    * **İşlevi:** GitHub uyarı kutusu türlerini (`NOTE`/`TIP`/`IMPORTANT`/`WARNING`/`CAUTION`) açılır menüde gösterir.

  * **`_show_code_lang_popup(self)`**
    * **İşlevi:** Kod bloğu dil seçeneklerini açılır menüde gösterir.

  * **`md_insert_callout(self, kind)`**
    * **İşlevi:** Seçili metni veya yeni bloğu GitHub uyarı kutusu (`> [!NOTE/TIP/IMPORTANT/WARNING/CAUTION]`) olarak ekler.
    * **Parametreler:**
      * `kind`: Uyarı kutusu türü (`NOTE`, `TIP`, `IMPORTANT`, `WARNING` veya `CAUTION`).

  * **`md_toggle_checklist(self, _event)`**
    * **İşlevi:** Aktif veya seçili satırlarda görev kutusunu `- [ ]` ↔ `- [x]` olarak değiştirir (`Ctrl+Shift+X`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_detect_hex_color_target_in_doc(self)`**
    * **İşlevi:** Düzenleme alanında imlecin içinde olduğu veya seçimin kısmen/tamamen kapsadığı #hex rengini (satır, baş, son, hex) döndürür.

  * **`md_insert_colored_text(self, color_hex)`**
    * **İşlevi:** İmleç/seçim mevcut bir #hex renk kodundaysa o rengi yerinde günceller; değilse seçili metni <span style="color:#..."> ile sarar.
    * **Parametreler:**
      * `color_hex`: Onaltılık (Hex) renk kodu dizesi.

  * **`md_insert_code_block_lang(self, lang)`**
    * **İşlevi:** Seçili metni veya yer tutucuyu belirtilen dil etiketiyle (` ```lang `) kod bloğu olarak ekler.
    * **Parametreler:**
      * `lang`: Kod bloğu dil etiketi (`python`, `sql`, `json`, `bash`, `yaml`, `html`, `css`, `text`).

  * **`open_table_wizard(self)`**
    * **İşlevi:** Satır sayısı, sütun sayısı ve sütun hizalaması seçilebilen etkileşimli Tablo Sihirbazı penceresini açar.

  * **`open_link_wizard(self)`**
    * **İşlevi:** Görünen metin ve URL alanlarıyla (panodaki URL'yi otomatik algılayan) Bağlantı Sihirbazını açar.

  * **`md_insert_image(self, image_path)`**
    * **İşlevi:** Yerel görsel seçip `base_dir` altında güvenli göreli yol ile `![alt](yol)` Markdown etiketi ekler.
    * **Parametreler:**
      * `image_path`: Doğrudan eklenecek görsel yolu (`None` ise dosya seçici açılır).

  * **`md_insert_footnote(self, note_text)`**
    * **İşlevi:** Otomatik artan numarayla imlece `[^n]` referansı, belge sonuna `[^n]: açıklama` tanımı ekler.
    * **Parametreler:**
      * `note_text`: Dipnot açıklama metni (`None` ise kullanıcıdan sorulur).

  * **`md_insert_emoji(self, shortcode)`**
    * **İşlevi:** Seçilen emoji kısayolunu (ör. `:rocket:`) imleç konumuna ekler.
    * **Parametreler:**
      * `shortcode`: Eklenecek emoji kısayol metni.

  * **`md_insert_badge(self, label, message, color_hex)`**
    * **İşlevi:** `shields.io` renkli rozet Markdown etiketini imleç konumuna ekler.
    * **Parametreler:**
      * `label`: Rozetin sol etiket metni.
      * `message`: Rozetin sağ değer metni.
      * `color_hex`: 6 haneli hex arka plan rengi.

  * **`open_emoji_badge_picker(self)`**
    * **İşlevi:** `EMOJI_MAP` hızlı seçim ızgarası ve `shields.io` rozet oluşturucusunu içeren pencereyi açar.

  * **`md_insert_timestamp(self, _event)`**
    * **İşlevi:** Düzenleme modunda imleç konumuna güncel tarih-saat damgasını (`YYYY-AA-GG SS:DD`) ekler (`F5`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

#### Bağımsız Fonksiyonlar

* **`normalize_hex_color_for_picker(raw_hex)`**
  * **İşlevi:** 3 veya 6 haneli #hex renk kodunu standart 6 haneli küçük harf #rrggbb biçimine çevirir.
  * **Parametreler:**
    * `raw_hex`: Renk seçici için `#RRGGBB` formatına normalize edilecek ham Hex renk metni.

* **`find_hex_color_at_cursor_or_selection(line_text, cursor_col, sel_start_col, sel_end_col)`**
  * **İşlevi:** Satırda imlecin içinde bulunduğu veya seçimin kısmen/tamamen kapsadığı #hex renk kodunu (start, end, hex) döndürür.
  * **Parametreler:**
    * `line_text`: Üzerinde tanımlayıcı veya Hex renk kodu aranan tekil satır metni.
    * `cursor_col`: İmlecin bulunduğu satırdaki 0-tabanlı karakter sütun konumu (`int`).
    * `sel_start_col`: Aktif satırdaki metin seçiminin başlangıç sütun indeksi (`int`).
    * `sel_end_col`: Aktif satırdaki metin seçiminin bitiş sütun indeksi (`int`).

* **`toggle_checklist_line(line)`**
  * **İşlevi:** Tek bir Markdown satırında görev kutusu durumunu `- [ ]` ↔ `- [x]` olarak değiştirir; yoksa `- [ ] ` ekler.
  * **Parametreler:**
    * `line`: İşlenecek tek satırlık metin.

* **`build_markdown_table(rows, cols, alignment)`**
  * **İşlevi:** Belirtilen satır, sütun ve hizalama (`left`/`center`/`right`) ile Markdown tablo şablonu üretir.
  * **Parametreler:**
    * `rows`: Veri satırı sayısı.
    * `cols`: Sütun sayısı.
    * `alignment`: Sütun hizalama türü (`left`, `center` veya `right`).

* **`compute_next_footnote_number(text)`**
  * **İşlevi:** Belgedeki mevcut sayısal dipnotları (`[^1]`, `[^2]`...) tarayıp bir sonraki dipnot numarasını döndürür.
  * **Parametreler:**
    * `text`: Taranacak Markdown metni.

* **`resolve_safe_relative_image_path(image_path, base_dir)`**
  * **İşlevi:** Seçilen görselin `base_dir` altında güvenli göreli yolunu `(posix_yol, güvenli_mi)` olarak döndürür.
  * **Parametreler:**
    * `image_path`: Seçilen görselin tam disk yolu.
    * `base_dir`: İzin verilen belge taban klasörü.

* **`build_shields_badge_markdown(label, message, color_hex)`**
  * **İşlevi:** Renderer'ın renkli rozet olarak çizdiği `shields.io` Markdown rozet kodunu üretir.
  * **Parametreler:**
    * `label`: Rozetin sol etiket metni.
    * `message`: Rozetin sağ değer metni.
    * `color_hex`: 6 haneli hex arka plan rengi.

---

### [ib_md_menu_mixin.py](ib_md_menu_mixin.py)

**Modül Tanımı:** Markdown Görüntüleyici/Editör penceresi için üst menü çubuğu, yeni belge/dosya açma ve kısayol yardım Mixin'i.

#### `MarkdownMenuMixin` (Sınıf)

`MarkdownViewerDialog` için Python Editör uyumlu üst menü çubuğu (`Dosya`, `Düzen`, `Biçim`, `Ekle`, `Görünüm`, `Araçlar`, `Yardım`) ve yeni belge/dosya açma akışlarını sağlayan Mixin sınıfıdır.

  * **`_build_md_menubar(self)`**
    * **İşlevi:** Aktif moda (salt-okunur / düzenleme) ve kaynak bağlamına göre üst menü çubuğunu oluşturur.

  * **`_confirm_discard_or_save_changes(self, action_title)`**
    * **İşlevi:** Kaydedilmemiş değişiklik varsa kullanıcıya Kaydet / Kaydetme / İptal onayı sorar.
    * **Parametreler:**
      * `action_title`: Onay penceresi başlığı.

  * **`new_document(self, _event)`**
    * **İşlevi:** Yeni boş bir yerel Markdown belgesi oluşturup düzenleme modunda açar (Ctrl+N); veritabanı oturumunda kapalıdır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`load_file_from_path(self, target_path)`**
    * **İşlevi:** Verilen yerel Markdown dosyasını pencereye yükler ve bağlamını günceller.
    * **Parametreler:**
      * `target_path`: Yüklenecek Markdown dosyasının tam yolu.

  * **`open_markdown_file(self, _event)`**
    * **İşlevi:** Dosya seçme diyaloğuyla diskten bir Markdown dosyasını açar (Ctrl+O); veritabanı oturumunda kapalıdır.
    * **Parametreler:**
      * `_event`: Tkinter olay bağlamından gelen isteğe bağlı olay nesnesi (kullanılmayabilir).

  * **`show_md_shortcuts_info(self, _event)`**
    * **İşlevi:** Markdown Editör klavye kısayolları özetini bilgi penceresinde gösterir (`F1`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`copy_rich_for_word(self, _event)`**
    * **İşlevi:** Biçimli Markdown görünümündeki seçimi (veya tüm belgeyi) Word uyumlu açık sayfa HTML'i olarak panoya kopyalar.
    * **Parametreler:**
      * `_event`: İsteğe bağlı Tkinter klavye kısayol olayı nesnesi.

#### Bağımsız Fonksiyonlar

* **`open_markdown_item_in_editor(app, item_data, read_only)`**
  * **İşlevi:** Ana pencere sağ tablosundan seçilen Markdown dosyasını (yerel veya MTP) MD Editöründe önizleme/viewer modunda açar.
  * **Parametreler:**
    * `item_data`: Görüntüleyicide veya editörde açılacak öğenin dosya/MTP meta verilerini taşıyan sözlük.
    * `read_only`: Editörün/görüntüleyicinin salt okunur (değişikliklere kapalı) açılıp açılmayacağını belirler (`bool`).

* **`open_session_notes_editor(parent, db, session_id, profile_name, session_dt, on_saved_cb, force_preview)`**
  * **İşlevi:** Belirtilen yedekleme oturumu için veritabanı tabanlı Markdown açıklama penceresini (önizleme/düzenleme) açar.
  * **Parametreler:**
    * `parent`: Diyalogun açılacağı üst pencere.
    * `db`: Aktif `BackupDatabase` örneği.
    * `session_id`: Açıklamanın bağlanacağı yedekleme oturumu kimliği.
    * `profile_name`: Başlıkta gösterilecek profil adı.
    * `session_dt`: Başlıkta gösterilecek oturum tarih-saati.
    * `on_saved_cb`: Açıklama veritabanına kaydedildiğinde çağrılacak isteğe bağlı geri-çağırım fonksiyonu.
    * `force_preview`: `True` ise MD editörünü her durumda önizleme (`read_only=True`) modunda açar.

---

### [ib_md_ops_mixin.py](ib_md_ops_mixin.py)

**Modül Tanımı:** Markdown Editör için Bul & Değiştir (Ctrl+H), satır işlemleri, akıllı Enter/Tab, başlık/biçim temizleme ve görünüm yardımcıları.

#### `MarkdownOpsMixin` (Sınıf)

Markdown editörü için Bul/Değiştir (`Ctrl+H`), satır taşıma/çoğaltma/silme, akıllı Enter/Tab, başlık seviyesi, biçim temizleme ve görünüm kısayollarını sağlayan Mixin sınıfıdır.

  * **`_init_md_ops_state(self)`**
    * **İşlevi:** Bul/Değiştir çubuğu ve satır kaydırma ayarlarının başlangıç durumlarını tanımlar.

  * **`_build_replace_bar(self)`**
    * **İşlevi:** Üst araç çubuğunun altında `Ctrl+H` ile açılıp kapanabilen Bul ve Değiştir çubuğunu oluşturur.

  * **`toggle_replace_bar(self, show)`**
    * **İşlevi:** Bul ve Değiştir (`Ctrl+H`) çubuğunu düzenleme modunda açar veya kapatır.
    * **Parametreler:**
      * `show`: Açıkça `True`/`False` verilirse o duruma geçirir; `None` ise mevcut durumu tersine çevirir.

  * **`toggle_search_option(self, option_name)`**
    * **İşlevi:** Büyük/küçük harf (`Aa`), tam kelime (`\b`) veya regex (`.*`) arama seçeneğini değiştirir.
    * **Parametreler:**
      * `option_name`: Değiştirilecek arama seçeneği adı (`case_sensitive`, `whole_word`, `use_regex`).

  * **`perform_search(self)`**
    * **İşlevi:** Belgede aktif seçeneklerle (`Aa`, `\b`, Regex) tüm eşleşmeleri bulup vurgular.

  * **`replace_current_match(self)`**
    * **İşlevi:** Aktif arama eşleşmesini yeni metinle değiştirir ve bir sonraki eşleşmeye geçer.

  * **`replace_all_matches(self)`**
    * **İşlevi:** Tüm arama eşleşmelerini tek bir atomik Geri Al (`Undo`) bloğu içinde değiştirir.

  * **`_get_selected_line_bounds(self)`**
    * **İşlevi:** Seçili metnin kapsadığı `(başlangıç_satırı, bitiş_satırı)` tam sayı aralığını döndürür.

  * **`goto_line_dialog(self, _event)`**
    * **İşlevi:** Kullanıcıdan satır numarası isteyerek ilgili satıra atlar (`Ctrl+G`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`duplicate_selection_or_line(self, _event)`**
    * **İşlevi:** Seçili metni veya aktif satır bloğunu hemen arkasına çoğaltır (`Ctrl+D`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`move_lines_vertical(self, direction)`**
    * **İşlevi:** Aktif satırı veya seçili satır bloğunu bir satır yukarı (`-1`) veya aşağı (`+1`) taşır.
    * **Parametreler:**
      * `direction`: Taşıma yönü (`-1` yukarı, `+1` aşağı).

  * **`delete_current_line(self, _event)`**
    * **İşlevi:** Aktif satırı veya seçimin kapsadığı tüm satırları siler (`Ctrl+Shift+K`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_smart_enter(self, _event)`**
    * **İşlevi:** Liste, görev kutusu veya alıntı satırında `Enter` ile otomatik devam eder; boş maddede listeyi sonlandırır.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`indent_selection_or_line(self, _event)`**
    * **İşlevi:** Düzenleme modunda seçili satırlara `+2` boşluk girinti ekler; seçim yoksa imlece 2 boşluk yazar (`Tab`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`dedent_selection_or_line(self, _event)`**
    * **İşlevi:** Düzenleme modunda aktif veya seçili satırların başından en fazla 2 boşluk (veya 1 sekme) kaldırır (`Shift+Tab`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`md_set_heading_level(self, level)`**
    * **İşlevi:** Aktif veya seçili satırlara `H1`–`H6` başlık seviyesi uygular; aynı seviyedeyse veya `level=0` ise başlığı kaldırır.
    * **Parametreler:**
      * `level`: Hedef başlık seviyesi (`0` kaldırır, `1`–`6` ilgili başlığı uygular).

  * **`md_clear_formatting(self)`**
    * **İşlevi:** Seçili metindeki (seçim yoksa aktif satırdaki) satır içi Markdown/HTML biçim işaretlerini temizler.

  * **`toggle_wrap(self, _event)`**
    * **İşlevi:** Belge alanında satır kaydırma (`Word Wrap`) modunu açar veya kapatır (`Alt+Z`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`reset_font_size(self, _event)`**
    * **İşlevi:** Belge yazı tipi boyutunu varsayılan `12` değerine sıfırlar (`Ctrl+0`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`_on_escape_key(self, _event)`**
    * **İşlevi:** Esc basıldığında önce Değiştir çubuğunu veya aktif aramayı kapatır; salt-okunur moddaysa pencereyi kapatır.
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

#### Bağımsız Fonksiyonlar

* **`compute_md_smart_enter(line_before_cursor)`**
  * **İşlevi:** İmleç öncesindeki Markdown satırına göre akıllı Enter aksiyonunu (`continue`, `clear_line` veya `normal`) ve devam önekini döndürür.
  * **Parametreler:**
    * `line_before_cursor`: Aktif satırda imlece kadar olan metin parçası.

* **`strip_markdown_inline_formatting(text)`**
  * **İşlevi:** Verilen metindeki satır içi Markdown ve HTML biçim işaretlerini (`**`, `*`, `~~`, `` ` ``, `<u>`, `<sub>`, `<sup>`, `<span>`) temizler.
  * **Parametreler:**
    * `text`: Biçim işaretlerinden arındırılacak metin.

---

### [ib_md_productivity.py](ib_md_productivity.py)

**Modül Tanımı:** Markdown Editör Faz 4: Tablo hizalama, numaralı liste sıralama, otomatik TOC, şablonlar, belge istatistikleri ve HTML dışa aktarım.

#### Bağımsız Fonksiyonlar

* **`_split_table_cells(line)`**
  * **İşlevi:** Tek bir Markdown tablo satırını hücre metinleri listesine böler.
  * **Parametreler:**
    * `line`: İşlenecek tablo satırı metni.

* **`_is_table_separator_line(line)`**
  * **İşlevi:** Satırın geçerli bir Markdown tablo ayırıcı satırı (`| --- | :---: |`) olup olmadığını döndürür.
  * **Parametreler:**
    * `line`: Kontrol edilecek satır metni.

* **`_format_table_block(table_lines)`**
  * **İşlevi:** Bir Markdown tablo bloğundaki tüm sütunları maksimum hücre genişliğine göre hizalar.
  * **Parametreler:**
    * `table_lines`: Aynı tabloya ait satırların listesi.

* **`align_markdown_tables(text)`**
  * **İşlevi:** Metindeki tüm Markdown tablolarını (kod bloklarını atlayarak) sütun genişliğine göre hizalar ve `(hizalı_metin, tablo_sayısı)` döndürür.
  * **Parametreler:**
    * `text`: Hizalanacak Markdown metni.

* **`renumber_ordered_lists(text)`**
  * **İşlevi:** Metindeki numaralı listeleri girinti düzeyine göre `1., 2., 3.` şeklinde yeniden sıralar ve `(güncel_metin, değişen_satır)` döndürür.
  * **Parametreler:**
    * `text`: Sıralanacak Markdown metni.

* **`generate_markdown_toc(text)`**
  * **İşlevi:** Belgedeki `#`–`######` başlıklarından çakışmasız anchor bağlantılı Markdown İçindekiler (`TOC`) bloğu üretir.
  * **Parametreler:**
    * `text`: Başlıkları taranacak Markdown metni.

* **`get_markdown_template(template_key)`**
  * **İşlevi:** Seçilen hazır belge şablonu (`meeting`, `technical`, `changelog`, `checklist`) için güncel tarihli Markdown metni döndürür.
  * **Parametreler:**
    * `template_key`: Şablon anahtar adı.

* **`compute_markdown_stats(text)`**
  * **İşlevi:** Markdown belgesinin kelime, karakter, satır, başlık, tablo, görsel, kod bloğu, görev oranı ve tahmini okuma süresi istatistiklerini hesaplar.
  * **Parametreler:**
    * `text`: Analiz edilecek Markdown metni.

* **`_render_inline_html(text, base_dir)`**
  * **İşlevi:** Tek bir Markdown satırındaki satır içi biçimleri güvenli kaçışla HTML parçasına dönüştürür.
  * **Parametreler:**
    * `text`: Dönüştürülecek satır içi metin.
    * `base_dir`: Satır içi Markdown ve HTML görsel/bağlantılarındaki göreli görsel yollarını file:/// URI'sine çözümlemek için kullanılan temel dizin yoludur (varsayılan "").

* **`convert_markdown_to_html(md_text, title, base_dir)`**
  * **İşlevi:** Markdown metnini harici kütüphane kullanmadan kendi içinde CSS stilli, tek dosya HTML5 belgesine dönüştürür.
  * **Parametreler:**
    * `md_text`: HTML'e dönüştürülecek Markdown içeriği.
    * `title`: HTML `<title>` başlığı.
    * `base_dir`: HTML dışa aktarımında gömülü ve satır içi göreli görsel yollarını file:/// URI'sine dönüştürmek için kullanılan temel dizin yoludur (varsayılan "").

---

### [ib_md_toolbar_mixin.py](ib_md_toolbar_mixin.py)

**Modül Tanımı:** Markdown Görüntüleyici/Editör penceresi için başlık özeti, pencere başlığı, durum çubuğu ve mod düğmeleri güncelleme metotlarını sağlayan Mixin modülüdür.

#### `MarkdownToolbarMixin` (Sınıf)

MarkdownViewerDialog için üst başlık özeti, durum çubuğu ve mod düğmesi güncelleme metotlarını sağlar.

  * **`_get_document_display_name(self)`**
    * **İşlevi:** Pencere başlığı ve üst bilgi çubuğunda gösterilecek belge adını döndürür.

  * **`_update_window_title(self)`**
    * **İşlevi:** Belge adı, değişiklik durumu (*) ve kaynak/düzenleme moduna göre pencere başlığını günceller.

  * **`_format_header_info(self)`**
    * **İşlevi:** Üst araç çubuğundaki belge adı, satır sayısı ve boyut özetini oluşturur.

  * **`_fit_header_info_text(self, text, max_px)`**
    * **İşlevi:** Başlık özet metnini belirtilen piksel genişliğine sığacak şekilde gerekirse '...' ile kısaltır.
    * **Parametreler:**
      * `text`: Üst araç çubuğu özet etiketinde gösterilecek ham metin.
      * `max_px`: Metnin sığdırılacağı maksimum piksel genişliği (varsayılan `HEADER_INFO_MAX_WIDTH - 4`).

  * **`_set_status_notice(self, message)`**
    * **İşlevi:** Durum çubuğunda kısa süreli işlem bildirim metni gösterir.
    * **Parametreler:**
      * `message`: Durum çubuğunun sağında gösterilecek kısa işlem bildirimi.

  * **`_update_header_and_status(self)`**
    * **İşlevi:** Üst bilgi etiketini ve alt durum çubuğunu güncel kelime, satır, imleç ve kaynak bilgisiyle yeniler.

  * **`_update_save_button_ui(self)`**
    * **İşlevi:** Kaydet düğmesinin görünürlüğünü ve metnini düzenleme/değişiklik durumuna göre günceller.

  * **`_refresh_mode_ui(self)`**
    * **İşlevi:** Mod düğmeleri, biçimlendirme çubuğu, dosya düğmesi ve pencere başlığını aktif duruma göre yeniler.

---

### [ib_md_tools_mixin.py](ib_md_tools_mixin.py)

**Modül Tanımı:** Markdown Editör için hafif MD sözdizimi vurgulama, satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme (Split View) Mixin'i.

#### `MarkdownToolsMixin` (Sınıf)

Markdown Editör için sözdizimi vurgulama, açılır/kapanır satır numaraları (Gutter) ve Canlı Bölünmüş Önizleme (Split View) araçlarını sağlayan Mixin sınıfıdır.

  * **`_init_md_visual_state(self)`**
    * **İşlevi:** Sözdizimi vurgulama, satır numaraları (`Gutter`) ve Canlı Bölünmüş Önizleme durumlarını başlatır.

  * **`_build_md_gutter(self, parent_frame)`**
    * **İşlevi:** Düzenleme modu için sol satır numaraları (`Gutter`) bileşenini oluşturur.
    * **Parametreler:**
      * `parent_frame`: Satır numaralarının yerleştirileceği üst çerçeve.

  * **`_build_split_preview_panel(self, paned_parent)`**
    * **İşlevi:** Bölünmüş görünüm (`Split View`) için sağ tarafta açılacak canlı biçimli önizleme panelini oluşturur.
    * **Parametreler:**
      * `paned_parent`: Panelin ekleneceği yatay `tk.PanedWindow` kapsayıcısı.

  * **`_sync_doc_yscroll(self, first, last)`**
    * **İşlevi:** Editör dikey kaydırıldığında kaydırma çubuğunu, Gutter'ı ve açıksa Bölünmüş Önizlemeyi senkronize eder.
    * **Parametreler:**
      * `first`: Görünür alanın üst oransal konumu.
      * `last`: Görünür alanın alt oransal konumu.

  * **`_on_doc_v_scroll(self, *args)`**
    * **İşlevi:** Dikey kaydırma çubuğu sürüklendiğinde editörü, Gutter'ı ve Bölünmüş Önizlemeyi birlikte kaydırır.
    * **Parametreler:**
      * `args`: Fonksiyona aktarılan ek konfigürasyon argümanları demeti.

  * **`_sync_split_preview_scroll(self, first_frac)`**
    * **İşlevi:** Bölünmüş önizleme panelini editörün oransal dikey kaydırma konumuna hizalar.
    * **Parametreler:**
      * `first_frac`: Hedef dikey kaydırma oranı (`0.0`–`1.0`).

  * **`_refresh_gutter_visibility_and_numbers(self, force)`**
    * **İşlevi:** Satır numaraları (`Gutter`) panelinin görünürlüğünü moda göre ayarlar ve satır numaralarını günceller.
    * **Parametreler:**
      * `force`: `True` ise satır sayısı değişmese de numaraları yeniden yazar.

  * **`toggle_md_gutter(self, show)`**
    * **İşlevi:** Düzenleme modunda satır numaraları (`Gutter`) görünümünü açar veya kapatır.
    * **Parametreler:**
      * `show`: Açıkça `True`/`False` verilirse o duruma geçirir; `None` ise mevcut durumu tersine çevirir.

  * **`_apply_raw_md_highlight_now(self)`**
    * **İşlevi:** Düzenleme veya ham kaynak modunda Markdown sözdizimi vurgulamayı hemen uygular.

  * **`_schedule_raw_md_highlight(self, delay_ms)`**
    * **İşlevi:** Ham Markdown sözdizimi vurgulamayı yazma sırasında gecikmeli (`debounce`) olarak zamanlar.
    * **Parametreler:**
      * `delay_ms`: Gecikme süresi (milisaniye).

  * **`_schedule_split_preview_refresh(self, delay_ms)`**
    * **İşlevi:** Canlı Bölünmüş Önizleme açıksa metin değiştikten kısa süre sonra sağ paneli yeniden çizer.
    * **Parametreler:**
      * `delay_ms`: Gecikme süresi (milisaniye).

  * **`refresh_split_preview_now(self)`**
    * **İşlevi:** Sağ taraftaki Canlı Bölünmüş Önizleme panelini güncel ham Markdown metninden hemen çizer.

  * **`toggle_split_preview(self, show)`**
    * **İşlevi:** Sol editör + sağ canlı biçimli önizleme (`Split View`) görünümünü açar veya kapatır (`Ctrl+Shift+P`).
    * **Parametreler:**
      * `show`: Açıkça `True`/`False` verilirse o duruma geçirir; `None` ise mevcut durumu tersine çevirir.

  * **`_on_md_visual_content_changed(self)`**
    * **İşlevi:** Düzenleme sırasında metin değiştiğinde Gutter, MD sözdizimi vurgulama ve Canlı Önizlemeyi tetikler.

  * **`md_align_tables(self)`**
    * **İşlevi:** Seçili alandaki veya tüm belgedeki Markdown tablolarını tek Undo bloğunda sütun genişliğine göre hizalar.

  * **`md_renumber_lists(self)`**
    * **İşlevi:** Seçili alandaki veya tüm belgedeki numaralı listeleri `1., 2., 3.` şeklinde tek Undo bloğunda yeniden sıralar.

  * **`md_insert_auto_toc(self)`**
    * **İşlevi:** Belgedeki başlıkları tarayıp anchor bağlantılı Markdown İçindekiler (`TOC`) bloğunu imlece ekler.

  * **`md_insert_template(self, template_key)`**
    * **İşlevi:** Seçilen hazır belge şablonunu (`meeting`, `technical`, `changelog`, `checklist`) düzenleme alanına ekler.
    * **Parametreler:**
      * `template_key`: Eklenecek hazır şablon anahtarı.

  * **`open_document_stats_dialog(self)`**
    * **İşlevi:** Belgenin kelime, karakter, satır, başlık, tablo, görsel, görev tamamlanma oranı ve okuma süresi penceresini açar.

  * **`export_to_html(self, target_path)`**
    * **İşlevi:** Mevcut Markdown belgesini kendi içinde CSS stilli, tarayıcıda açılabilir tek HTML dosyası olarak dışa aktarır.
    * **Parametreler:**
      * `target_path`: Hedef HTML dosya yolu (`None` ise dosya kaydetme diyaloğu açılır).

  * **`open_md_cheatsheet_dialog(self, _event)`**
    * **İşlevi:** Markdown sözdizimi kopya kağıdını ve tüm klavye kısayollarını iki sekmeli yardım penceresinde gösterir (`F1`).
    * **Parametreler:**
      * `_event`: Klavye olayı nesnesi.

  * **`preview_in_browser(self, _event)`**
    * **İşlevi:** Belgeyi tam HTML5 + CSS çıktısına dönüştürüp geçici dosyada varsayılan web tarayıcısında açar.
    * **Parametreler:**
      * `_event`: Klavye kısayolu veya olay bağlantısından gelebilecek isteğe bağlı Tkinter olay nesnesidir ve metot içinde kullanılmaz (varsayılan None).

#### Bağımsız Fonksiyonlar

* **`setup_raw_md_syntax_tags(text_widget, base_size)`**
  * **İşlevi:** Ham Markdown düzenleme alanı için koyu tema sözdizimi renklendirme etiketlerini yapılandırır.
  * **Parametreler:**
    * `text_widget`: Etiketlerin tanımlanacağı Tk `Text` bileşeni.
    * `base_size`: Monospace yazı tipi boyutu.

* **`_is_dark_hex_color(norm_hex)`**
  * **İşlevi:** 6 haneli #rrggbb renginin koyu editör arka planında okunamayacak kadar koyu olup olmadığını hesaplar.
  * **Parametreler:**
    * `norm_hex`: Koyuluk/parlaklık analizi yapılacak normalleştirilmiş 6 haneli Hex renk kodu.

* **`_apply_hex_color_tags_to_line(text_widget, line_no, line, font_size, hex_tags_set, configured_hex_tags)`**
  * **İşlevi:** Bir Markdown satırındaki #hex renk kodlarını kendi gerçek font renkleriyle (çok koyu renklerde açık zeminle) vurgular.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.
    * `line_no`: Atlanacak, vurgulanacak veya durum metninde gösterilecek 1-tabanlı satır numarası (`int`).
    * `line`: Hex renk kodları taranacak tekil metin satırı.
    * `font_size`: Bileşende veya sözdizimi etiketinde kullanılacak yazı tipi punto boyutu (`int`).
    * `hex_tags_set`: Satır bazlı oluşturulan dinamik Hex renk etiketi adlarını izleyen küme (`set`).
    * `configured_hex_tags`: Renk etiketi zaten yapılandırılmış Hex renk kodlarının kümesi (`set`).

* **`apply_raw_markdown_syntax_highlighting(text_widget, text, base_size)`**
  * **İşlevi:** Ham Markdown metnine başlık, kalın, italik, kod, kod bloğu, alıntı, bağlantı, görev listesi ve #hex renk kodları vurgusunu uygular.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.
    * `text`: İşlenecek, gösterilecek veya aranacak metin içeriği.
    * `base_size`: Markdown sözdizimi renklendirmesinde kullanılacak temel yazı tipi punto boyutu (`int`).

---

### [ib_viewer_common.py](ib_viewer_common.py)

**Modül Tanımı:** ib_viewer_common.py modülü işlevsel görevleri yerine getirir.

#### `ViewerBaseMixin` (Sınıf)

Tam ekran Python ve Markdown görüntüleyicileri için ortak arama, kopyalama ve klasör açma metotlarını sağlayan Mixin.

  * **`DEPR_enable_window_maximize(self, bind_f11)`**
    * **İşlevi:** Windows transient alt pencerelerinde başlık çubuğu maksimize düğmesini ve isteğe bağlı F11 kısayolunu etkinleştiren eski (kullanımdan kaldırılmış) yardımcı metottur.
    * **Parametreler:**
      * `bind_f11`: `F11` tam ekran geçiş kısayolunun pencereye bağlanıp bağlanmayacağını belirler (varsayılan `True`).

  * **`enable_window_maximize(self, bind_f11, start_maximized)`**
    * **İşlevi:** Windows transient alt pencerelerinde başlık çubuğu maksimize düğmesini, isteğe bağlı başlangıçta ekranı kaplamayı ve `F11` kısayolunu zamanlayıcı temizliğiyle birlikte etkinleştirir.
    * **Parametreler:**
      * `bind_f11`: `F11` tam ekran geçiş kısayolunun pencereye bağlanıp bağlanmayacağını belirler (varsayılan `True`).
      * `start_maximized`: Pencere açıldığında otomatik olarak `zoomed` (ekranı kapla) durumuna geçirilip geçirilmeyeceğini belirler (varsayılan `True`).

  * **`toggle_maximize(self, _event)`**
    * **İşlevi:** Pencereyi ekranı kapla (`zoomed`) ve normal boyut arasında değiştirir.
    * **Parametreler:**
      * `_event`: `F11` tuşunu tetikleyen Tkinter klavye olayı nesnesi (varsayılan `None`).

  * **`_get_viewer_text(self)`**
    * **İşlevi:** Alt sınıftaki aktif metin widget'ını döndürür.

  * **`_on_readonly_key(self, event)`**
    * **İşlevi:** Salt okunur alanda yalnızca izin verilen kısayol ve gezinme tuşlarına izin verir.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`_focus_search(self)`**
    * **İşlevi:** Arama kutusuna odaklanır ve mevcut metni seçer.

  * **`_on_search_entry_key_release(self, event, schedule_fn)`**
    * **İşlevi:** Arama kutusunda yalnızca sorgu metni değiştiğinde (F3, Shift+F3, Enter vb. tuşları yoksayarak) aramayı tetikler.
    * **Parametreler:**
      * `event`: Arama kutusunda bırakılan tuşa ait Tkinter `<KeyRelease>` olay nesnesi.
      * `schedule_fn`: Aramayı gecikmeli (debounce) çalıştırmak için isteğe bağlı zamanlayıcı çağrısı.

  * **`_prepare_search_navigation(self)`**
    * **İşlevi:** Eşleşme gezintisi öncesi bekleyen gecikmeli aramayı iptal eder ve sorgu değiştiyse aramayı hemen yeniler.

  * **`perform_search(self)`**
    * **İşlevi:** Metinde aktif seçeneklerle (Aa, \b, Regex) tüm eşleşmeleri bulup vurgular.

  * **`_highlight_current_match(self)`**
    * **İşlevi:** Aktif arama eşleşmesini öne çıkarır ve görünür alana kaydırır.

  * **`find_next(self)`**
    * **İşlevi:** Bir sonraki arama eşleşmesine atlar.

  * **`find_prev(self)`**
    * **İşlevi:** Bir önceki arama eşleşmesine atlar.

  * **`copy_selected_text(self)`**
    * **İşlevi:** Görüntüleyicide seçili olan metni panoya kopyalar.

  * **`search_selected_text(self)`**
    * **İşlevi:** Seçili metni arama kutusuna aktararak belgede arar.

  * **`open_containing_folder(self)`**
    * **İşlevi:** Dosyanın bulunduğu klasörü Windows Gezgini'nde açar.

  * **`_popup_context_menu(self, event)`**
    * **İşlevi:** Hazırlanan bağlam menüsünü fare konumunda açar ve serbest bırakır.
    * **Parametreler:**
      * `event`: Tkinter fare veya klavye olay nesnesi (Event).

  * **`apply_diff_line_tags(self, text_widget, diff_line_tags)`**
    * **İşlevi:** Karşılaştırmadan gelen satır farkı arka plan renklerini (eklenen/silinen/değişen) uygular.
    * **Parametreler:**
      * `text_widget`: Renklendirilecek Tkinter metin bileşeni.
      * `diff_line_tags`: Satır numarası -> fark etiketi (`del`, `ins`, `chg`) eşleşmesi.

  * **`_load_file_content(self)`**
    * **İşlevi:** Dosyanın tüm içeriğini UTF-8 (gerekirse replace) olarak okur; satır ve kelime sayısını hesaplar.

  * **`_copy_full_text_to_clipboard(self, done_msg)`**
    * **İşlevi:** Dosyanın tüm metin içeriğini panoya kopyalar ve kullanıcıyı bilgilendirir.
    * **Parametreler:**
      * `done_msg`: Kopyalama tamamlandığında kullanıcıya gösterilecek bilgi mesajı.

  * **`_show_standard_context_menu(self, event, copy_all_label, copy_all_cmd, extra_commands)`**
    * **İşlevi:** Seçim kopyalama, arama, ek komutlar ve klasör açma içeren ortak sağ tık menüsünü gösterir.
    * **Parametreler:**
      * `event`: Sağ tıklama Tkinter olay nesnesi.
      * `copy_all_label`: Tüm içeriği kopyalama menü öğesinin etiketi.
      * `copy_all_cmd`: Tüm içeriği kopyalama komutu.
      * `extra_commands`: Menüye eklenecek `(etiket, komut)` çiftleri listesi.

#### Bağımsız Fonksiyonlar

* **`highlight_text_search_matches(text_widget, query, match_tag, active_tag, nocase)`**
  * **İşlevi:** Verilen Tk Text bileşeninde aranan metnin tüm eşleşmelerini vurgular ve (start, end) aralığını döndürür.
  * **Parametreler:**
    * `text_widget`: Sözdizimi renklendirmesi, arama vurgusu veya atomik düzenleme uygulanacak `tk.Text` bileşeni.
    * `query`: Metin veya JSON içeriğinde aranacak kelime ya da regex deseni.
    * `match_tag`: Tüm arama eşleşmelerini vurgulamak için kullanılan Tkinter metin etiketi.
    * `active_tag`: Aktif seçili arama eşleşmesini vurgulamak için kullanılan Tkinter metin etiketi.
    * `nocase`: Arama vurgulamada büyük/küçük harf duyarsız eşleştirme yapılıp yapılmayacağını belirler (`bool`).

* **`step_search_match_index(current_idx, total_count, step)`**
  * **İşlevi:** Arama eşleşme listesinde ileri (+1) veya geri (-1) döngüsel indeks hesaplar.
  * **Parametreler:**
    * `current_idx`: Arama eşleşme listesindeki mevcut konum indeksi (`int`).
    * `total_count`: Arama sonucunda bulunan toplam eşleşme sayısı (`int`).
    * `step`: Eşleşmeler arasında ilerleme veya gerileme yönü (`+1` sonraki, `-1` önceki).

---

### [intelligent_backup_main.py](intelligent_backup_main.py)

**Modül Tanımı:** Ana uygulama penceresini, cihaz ve klasör gezinme olaylarını, analiz iş parçacıklarını ve kopyalama tetikleyicilerini barındıran ana başlangıç modülüdür.

#### `MobileFileExplorer` (Sınıf)

Mobil cihazları (MTP) ve yerel diskleri görüntüleyen, analiz eden ve yedekleyen ana uygulama sınıfıdır.

  * **`__init__(self)`**
    * **İşlevi:** Uygulama penceresini, veritabanı bağlantısını ve tüm arayüz bileşenlerini başlatır.

  * **`on_app_close(self)`**
    * **İşlevi:** Ana pencere kapatılırken aktif analiz veya arka plan işlemi varsa onay alır ve geçici önizlemeleri temizler.

  * **`show_context_menu(self, event)`**
    * **İşlevi:** Sağ tıklama menüsünü aktif moda göre dinamik olarak günceller veya sütun başlığında maskeli seçim açar.
    * **Parametreler:**
      * `event`: Sağ tıklama koordinatlarını içeren Tkinter fare olayı nesnesi.

  * **`_populate_file_ops_menu(self, selected_items)`**
    * **İşlevi:** Sağ tablo seçimine göre 'Dosya İşlemleri' alt menüsünü dinamik olarak doldurur.
    * **Parametreler:**
      * `selected_items`: Sağ tabloda seçili olan dosya ve klasör bilgilerinin sözlük listesi.

  * **`show_tree_context_menu(self, event)`**
    * **İşlevi:** Soldaki klasör ağacında sağ tıklanan klasör için Özellikler ve Profile Ekle menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tık fare olayı nesnesi.

  * **`show_tree_folder_properties(self, folder_parts)`**
    * **İşlevi:** Soldaki klasör ağacından seçilen klasör için canlı özellikler penceresini açar.
    * **Parametreler:**
      * `folder_parts`: Özellikleri görüntülenecek klasörün yol dizisi.

  * **`select_all_in_file_list(self, event)`**
    * **İşlevi:** Sağ paneldeki tüm gerçek dosya ve klasörleri seçer (`Üst Klasör` satırı hariç).
    * **Parametreler:**
      * `event`: İsteğe bağlı klavye (`Ctrl+A`) olay nesnesi.

  * **`on_file_selection_changed(self, event)`**
    * **İşlevi:** Sağ listedeki dosya/klasör seçimi değiştiğinde seçili sayısını günceller ve manuel moddaysa analizi sıfırlar.
    * **Parametreler:**
      * `event`: Treeview seçim değişimi olay nesnesi.

  * **`invalidate_analysis(self)`**
    * **İşlevi:** Analiz parametreleri değiştiğinde veya yedekleme bittiğinde Kopyala düğmesini, ilerleme çubuğunu ve sayaç rozetlerini sıfırlar.

  * **`get_current_selected_folder_parts(self)`**
    * **İşlevi:** Soldaki klasör ağacında seçili olan klasörün yol dizisini döndürür.

  * **`get_selected_or_current_folder_parts(self)`**
    * **İşlevi:** Sağ listede bir klasör seçiliyse onun yolunu, değilse soldaki aktif klasörün yolunu döndürür.

  * **`get_selected_right_panel_items(self)`**
    * **İşlevi:** Sağdaki listede seçili olan gerçek dosya ve klasörlerin temizlenmiş bilgilerini döndürür.

  * **`start_analysis(self)`**
    * **İşlevi:** Seçili profil veya sağ panelde seçilen öğeler için analizi başlatır; analiz çalışıyorsa durdurur.

  * **`set_analyzing_ui_state(self, running)`**
    * **İşlevi:** Analiz çalışırken butonları, ilerleme çubuğunu ve durum etiketlerini günceller.
    * **Parametreler:**
      * `running`: Analiz işleminin devam edip etmediğini belirten mantıksal değer.

  * **`handle_analysis_progress(self, msg, current_count, total_count)`**
    * **İşlevi:** Arka plan analiz iş parçacığından gelen ilerleme bilgisini kırpışma olmadan arayüze yansıtır.
    * **Parametreler:**
      * `msg`: O an taranan dosya veya klasörün durum mesajı.
      * `current_count`: O ana kadar incelenen öğe sayısı.
      * `total_count`: Taranacak tahmini toplam öğe sayısı.

  * **`update_analysis_progress_ui(self, msg, current_count, total_count)`**
    * **İşlevi:** Ana iş parçacığında sabit genişlikli durum kutusunu ve alt ilerleme çubuğunu günceller.
    * **Parametreler:**
      * `msg`: Üst durum kutusunda gösterilecek bilgi metni.
      * `current_count`: Tamamlanan öğe adedi.
      * `total_count`: Toplam öğe adedi.

  * **`run_manual_analysis_thread(self, folder_parts, selected_items, target_dir, inc_mask, exc_mask)`**
    * **İşlevi:** Arka planda sağ listedeki seçili öğelerin analizini gerçekleştirir.
    * **Parametreler:**
      * `folder_parts`: Kaynak klasörün hiyerarşik yol listesi.
      * `selected_items`: Sağ panelden seçilen dosya ve klasörlerin sözlük listesi.
      * `target_dir`: Bilgisayardaki hedef dizin yolu.
      * `inc_mask`: Kopyalanacak dosyalar için dahil etme maskesi.
      * `exc_mask`: Hariç tutulacak dosya ve klasörler için dışlama maskesi.

  * **`run_profile_analysis_thread(self, rules, profile_options, profile_name, connected_usb_snapshot)`**
    * **İşlevi:** Arka planda seçili profilin tüm kurallarının analizini gerçekleştirir.
    * **Parametreler:**
      * `rules`: Profilin içerdiği yedekleme kuralları listesi.
      * `profile_options`: Profilin filtreleme, versiyonlama ve yeniden deneme ayarlarını içeren sözlük.
      * `profile_name`: İşlem yapılacak yedekleme profilinin adı.
      * `connected_usb_snapshot`: O an takılı olan USB cihazlarının `by_key` ve `by_letter` indeksli anlık görüntüsü.

  * **`on_analysis_completed(self, summary)`**
    * **İşlevi:** Analiz tamamlandığında (veya durdurulduğunda) alt bardaki rozetleri ve ilerleme çubuğunu günceller.
    * **Parametreler:**
      * `summary`: Analiz sonucunda hesaplanan dosya sayılarını, boyutlarını ve görev listesini içeren sözlük.

  * **`on_analysis_failed(self, error_msg)`**
    * **İşlevi:** Analiz sırasında hata oluştuğunda kullanıcıyı bilgilendirir.
    * **Parametreler:**
      * `error_msg`: Oluşan hatanın açıklama metni.

  * **`_refresh_analysis_selection_counts(self)`**
    * **İşlevi:** Analiz listesi pencerelerinde checkbox seçimi değiştiğinde rozetleri ve Yedekle butonunu günceller.

  * **`start_copy_from_analysis(self)`**
    * **İşlevi:** Analiz aşamasında tespit edilen dosyaları kopyalamak üzere canlı ilerleme penceresini açar.

  * **`on_backup_completed_callback(self, copied_count, copied_bytes)`**
    * **İşlevi:** Kopyalama penceresi işlemi bitirdiğinde ana ekran durumunu günceller.
    * **Parametreler:**
      * `copied_count`: Başarıyla kopyalanan toplam dosya sayısı.
      * `copied_bytes`: Başarıyla kopyalanan toplam bayt miktarı.

  * **`show_file_properties(self)`**
    * **İşlevi:** Seçili öğeler arasında klasör varsa özyinelemeli canlı tarama penceresini, yoksa dosya özetini gösterir.

---

### [ib_src_mask_parser.py](ib_src_mask_parser.py)

**Modül Tanımı:** Mantıksal ifade (AND, OR, NOT, parantez), Wildcard, Regex ve Türkçe duyarsız dosya maske ayrıştırıcısı.

#### `_AstNode` (Sınıf)

Mantıksal maske soyut sözdizimi ağacının taban düğüm sınıfı.

  * **`evaluate(self, evaluator)`**
    * **İşlevi:** Alt sınıflar tarafından uygulanacak düğüm değerlendirme arayüzü.
    * **Parametreler:**
      * `evaluator`: Yaprak desenleri değerlendiren geri çağırma fonksiyonu.

#### `_PatternNode` (Sınıf)

Tek bir dosya adı veya yol desenini temsil eden yaprak düğüm.

  * **`evaluate(self, evaluator)`**
    * **İşlevi:** Yaprak deseni verilen eşleştirici bağlamında değerlendirir.
    * **Parametreler:**
      * `evaluator`: Yaprak desenleri değerlendiren geri çağırma fonksiyonu.

#### `_NotNode` (Sınıf)

Mantıksal NOT (değil) düğümü.

  * **`evaluate(self, evaluator)`**
    * **İşlevi:** Alt düğümün mantıksal tersini döndürür.
    * **Parametreler:**
      * `evaluator`: Yaprak desenleri değerlendiren geri çağırma fonksiyonu.

#### `_BinaryNode` (Sınıf)

Mantıksal AND / OR ikili işlem düğümü.

  * **`evaluate(self, evaluator)`**
    * **İşlevi:** Kısa devre değerlendirme ile AND veya OR sonucunu döndürür.
    * **Parametreler:**
      * `evaluator`: Yaprak desenleri değerlendiren geri çağırma fonksiyonu.

#### `_ExpressionParser` (Sınıf)

Öncelik sırası NOT > AND > OR olan recursive-descent mantıksal maske ayrıştırıcısı.

  * **`__init__(self, tokens, use_regex, case_sensitive, turkish_insensitive)`**
    * **İşlevi:** Ayrıştırıcıyı jeton listesi ve desen derleme seçenekleriyle başlatır.
    * **Parametreler:**
      * `tokens`: Ayrıştırılacak mantıksal maske jeton listesi.
      * `use_regex`: Desenlerin düzenli ifade (Regex) olarak derlenip derlenmeyeceği.
      * `case_sensitive`: Büyük/küçük harf duyarlılığı uygulanıp uygulanmayacağı.
      * `turkish_insensitive`: Türkçe özel karakterlerin ASCII karşılıklarına normalize edilip edilmeyeceği.

  * **`_peek(self)`**
    * **İşlevi:** Mevcut jetonu ilerlemeden döndürür.

  * **`_consume(self)`**
    * **İşlevi:** Mevcut jetonu tüketir ve döndürür.

  * **`parse(self)`**
    * **İşlevi:** Tüm ifadeyi ayrıştırıp kök AST düğümünü döndürür.

  * **`_parse_or(self)`**
    * **İşlevi:** OR operatörünü ayrıştırır (en düşük öncelik).

  * **`_parse_and(self)`**
    * **İşlevi:** AND operatörünü ayrıştırır (orta öncelik).

  * **`_parse_not(self)`**
    * **İşlevi:** NOT tekli operatörünü ayrıştırır (en yüksek öncelik).

  * **`_parse_primary(self)`**
    * **İşlevi:** Parantez içi grup veya tekil desen yaprağını ayrıştırır.

  * **`_build_pattern_node(self, raw_pattern)`**
    * **İşlevi:** Tek bir desenden (gerekirse derlenmiş Regex ile) yaprak düğüm üretir.
    * **Parametreler:**
      * `raw_pattern`: Ham dosya adı veya yol deseni metni.

#### `CompiledMaskExpression` (Sınıf)

Derlenmiş tek bir mantıksal maske ifadesini dosya adı/göreli yol üzerinde değerlendirir.

  * **`__init__(self, expr_text, use_regex, case_sensitive, turkish_insensitive, auto_contains, match_full_path, empty_means_true)`**
    * **İşlevi:** Maske ifadesini derler; geçersiz ifadede MaskSyntaxError fırlatır.
    * **Parametreler:**
      * `expr_text`: Ayrıştırılacak mantıksal maske ifadesi metni.
      * `use_regex`: Düzenli ifade (Regex) modu etkin mi.
      * `case_sensitive`: Büyük/küçük harf duyarlılığı etkin mi.
      * `turkish_insensitive`: Türkçe karakter duyarsız eşleştirme etkin mi.
      * `auto_contains`: Joker içermeyen kelimelerin alt-metin (*kelime*) olarak eşleştirilip eşleştirilmeyeceği.
      * `match_full_path`: Eşleşmenin göreli tam klasör yolu üzerinde de denenip denenmeyeceği.
      * `empty_means_true`: İfade boş olduğunda döndürülecek varsayılan mantıksal değer.

  * **`_prep_text(self, value)`**
    * **İşlevi:** Karşılaştırma seçeneklerine göre metni normalize eder.
    * **Parametreler:**
      * `value`: Normalize edilecek ham metin.

  * **`_match_leaf(self, node, file_name, rel_path)`**
    * **İşlevi:** Tek bir desen yaprağını dosya adı veya göreli yol üzerinde sınar.
    * **Parametreler:**
      * `node`: Değerlendirilecek yaprak desen düğümü.
      * `file_name`: Sınanan dosya veya klasörün adı.
      * `rel_path`: Arama köküne göre öğenin göreli yolu.

  * **`matches(self, file_name, rel_path)`**
    * **İşlevi:** Dosya adı ve göreli yolun derlenmiş mantıksal maskeye uyup uymadığını döndürür.
    * **Parametreler:**
      * `file_name`: Sınanan dosya veya klasör adı.
      * `rel_path`: Arama köküne göre öğenin göreli yolu.

#### `MaskMatcher` (Sınıf)

Include maske, Exclude maske ve hızlı dosya türü grubunu birlikte değerlendiren yardımcı sınıf.

  * **`__init__(self, include_mask, exclude_mask, file_type_group, use_regex, case_sensitive, turkish_insensitive, auto_contains, match_full_path)`**
    * **İşlevi:** Dahil etme, hariç tutma ve tür grubu kurallarını derleyerek başlatır.
    * **Parametreler:**
      * `include_mask`: Dahil edilecek dosyalar için maske ifadesi.
      * `exclude_mask`: Hariç tutulacak dosyalar için maske ifadesi.
      * `file_type_group`: Seçili hızlı dosya türü grubunun anahtarı (all, code, image vb.).
      * `use_regex`: Düzenli ifade (Regex) modu etkin mi.
      * `case_sensitive`: Büyük/küçük harf duyarlılığı etkin mi.
      * `turkish_insensitive`: Türkçe karakter duyarsız eşleştirme etkin mi.
      * `auto_contains`: Joker içermeyen yalın desenlerde içeren eşleştirme etkin mi.
      * `match_full_path`: Eşleşmenin göreli tam yol üzerinde de denenip denenmeyeceği.

  * **`matches_type_group(self, file_name, is_folder)`**
    * **İşlevi:** Öğenin seçili hızlı dosya türü grubuna uyup uymadığını kontrol eder.
    * **Parametreler:**
      * `file_name`: Uzantısı kontrol edilecek öğe adı.
      * `is_folder`: Öğenin klasör olup olmadığı.

  * **`matches(self, file_name, rel_path, is_folder)`**
    * **İşlevi:** Öğenin tür grubu, Exclude ve Include kurallarına göre eşleşip eşleşmediğini döndürür.
    * **Parametreler:**
      * `file_name`: Sınanan öğenin adı.
      * `rel_path`: Arama köküne göre öğenin göreli yolu.
      * `is_folder`: Öğenin klasör olup olmadığı.

#### `_MaskToken` (Sınıf)

Mantıksal maske sözdizimi ayrıştırması için tek bir jetonu (token) temsil eder.

#### `MaskSyntaxError` (Sınıf)

Kullanıcının girdiği maske veya Regex ifadesi geçersiz olduğunda fırlatılan hata.










#### Bağımsız Fonksiyonlar

* **`normalize_turkish_text(text)`**
  * **İşlevi:** Türkçe aksanlı ve özel harfleri (ğ, ü, ş, ı, İ, ö, ç) ASCII karşılıklarına indirger.
  * **Parametreler:**
    * `text`: Türkçe karakter dönüşümü uygulanacak metin.

* **`_tokenize_mask_expression(raw_expr)`**
  * **İşlevi:** Maske metnini AND/OR/NOT, parantez, ';' veya ',' ve tırnaklı desen jetonlarına ayırır.
  * **Parametreler:**
    * `raw_expr`: Jetonlara ayrılacak ham maske ifadesi.

* **`validate_mask_expression(expr_text, use_regex)`**
  * **İşlevi:** Maske veya Regex ifadesinin geçerli olup olmadığını (geçerli_mi, hata_mesajı) olarak döndürür.
  * **Parametreler:**
    * `expr_text`: Doğrulanacak maske ifadesi metni.
    * `use_regex`: İfadenin Regex kurallarına göre doğrulanıp doğrulanmayacağı.

* **`_extract_leaf_extension(raw_pattern, auto_contains)`**
  * **İşlevi:** Tek bir maske yaprağı açıkça dosya uzantısı kısıtlıyorsa küçük harfli uzantıyı, aksi halde None döndürür.
  * **Parametreler:**
    * `raw_pattern`: İncelenecek ham maske yaprağı metni.
    * `auto_contains`: Joker karakter içermeyen terimlerin içerir araması sayılıp sayılmadığı.

* **`_extract_possible_extensions(node, auto_contains)`**
  * **İşlevi:** AST düğümünün izin verebileceği uzantı kümesini çıkarır; uzantı kısıtı yoksa None döndürür.
  * **Parametreler:**
    * `node`: Değerlendirilecek maske sözdizimi ağacı (AST) düğümü.
    * `auto_contains`: Yaprak desenlerde otomatik içerir kipinin etkin olup olmadığı.

* **`detect_mask_type_conflict(include_mask, file_type_group, target_kind, use_regex, auto_contains)`**
  * **İşlevi:** Maske ifadesi, seçili dosya türü çipi ve hedef türü arasında çelişki varsa açıklama sözlüğü döndürür.
  * **Parametreler:**
    * `include_mask`: Kullanıcının girdiği dahil etme maske ifadesi.
    * `file_type_group`: Seçili hızlı dosya türü grubu anahtarı (`all`, `code`, `folder` vb.).
    * `target_kind`: Arama hedef türü (`files`, `folders`, `both`, `empty_only`).
    * `use_regex`: Maske ifadesinin Regex kipinde değerlendirilip değerlendirilmediği.
    * `auto_contains`: Joker içermeyen maske desenlerinin otomatik içerir olarak yorumlanıp yorumlanmadığı.

* **`_adapt_leaf_pattern(raw_pattern, file_type_group, group_exts, auto_contains)`**
  * **İşlevi:** Tek bir maske yaprağının isim koşulunu koruyup çelişen uzantısını hedef türe göre uyarlar.
  * **Parametreler:**
    * `raw_pattern`: Uyarlanacak tekil maske yaprağı deseni.
    * `file_type_group`: Hedef dosya türü grubu anahtarı (`code`, `folder` vb.).
    * `group_exts`: Hedef dosya türü grubunun geçerli uzantılar kümesi.
    * `auto_contains`: Joker içermeyen desenlerin otomatik içerir sayılıp sayılmadığı.

* **`_adapt_mask_ast(node, file_type_group, group_exts, auto_contains)`**
  * **İşlevi:** Maske AST ağacını dolaşarak NOT dışlamalarına dokunmadan çelişen yaprakları uyarlar.
  * **Parametreler:**
    * `node`: Uyarlanacak maske sözdizimi ağacı (AST) düğümü.
    * `file_type_group`: Hedef dosya türü grubu anahtarı.
    * `group_exts`: Hedef dosya türü grubunun geçerli uzantılar kümesi.
    * `auto_contains`: Yaprak desenlerde otomatik içerir kipinin etkin olup olmadığı.

* **`_format_mask_ast(node, use_semicolon_or)`**
  * **İşlevi:** Uyarlanmış maske AST ağacını okunabilir ve geçerli maske metnine dönüştürür.
  * **Parametreler:**
    * `node`: Metne çevrilecek maske AST düğümü.
    * `use_semicolon_or`: Saf OR yapraklarının `; ` ayırıcısıyla birleştirilip birleştirilmeyeceği.

* **`adapt_mask_for_type_group(include_mask, file_type_group, use_regex, auto_contains)`**
  * **İşlevi:** Çelişen maskeyi isim kısıtını koruyarak seçili dosya türü veya klasör için en yakın geçerli maskeye uyarlar.
  * **Parametreler:**
    * `include_mask`: Uyarlanacak mevcut dahil etme maske ifadesi.
    * `file_type_group`: Hedef hızlı dosya türü grubu anahtarı.
    * `use_regex`: Maskenin Regex kipinde değerlendirilip değerlendirilmediği.
    * `auto_contains`: Joker içermeyen maske desenlerinin otomatik içerir olarak yorumlanıp yorumlanmadığı.


---

### [ib_src_engine.py](ib_src_engine.py)

**Modül Tanımı:** Yerel Disk ve USB ortamlarında yüksek hızlı os.scandir() dosya/klasör tarama motoru.

#### `AdvancedSearchEngine` (Sınıf)

Arka plan iş parçacığında çalışan, duraklatılabilir ve iptal edilebilir dosya arama motoru.

  * **`_parse_exclude_folders(exclude_folders_str)`**
    * **İşlevi:** Hariç tutulacak klasör desenlerini normalize edilmiş küçük harf kümesine ayırır.
    * **Parametreler:**
      * `exclude_folders_str`: Noktalı virgül veya virgülle ayrılmış dışlanan klasör desenleri.

  * **`_should_prune_folder(folder_name, rel_folder, custom_patterns, skip_noise)`**
    * **İşlevi:** Alt klasörün erken budama ile atlanıp atlanmayacağını döndürür.
    * **Parametreler:**
      * `folder_name`: Kontrol edilen klasörün adı.
      * `rel_folder`: Kök dizine göre klasörün göreli yolu.
      * `custom_patterns`: Kullanıcının tanımladığı hariç tutma klasör desenleri.
      * `skip_noise`: Bilinen gürültü klasörlerinin (.git, node_modules vb.) atlanıp atlanmayacağı.

  * **`_matches_attr_flag(attrs, flag_mask, mode)`**
    * **İşlevi:** Tek bir Windows dosya özniteliğini üç durumlu (any/only/exclude) kurala göre sınar.
    * **Parametreler:**
      * `attrs`: Dosya veya klasörün Windows öznitelik bit maskesi.
      * `flag_mask`: Sınanacak öznitelik bayrağı değeri.
      * `mode`: Üç durumlu filtre modu (any, only, exclude).

  * **`_matches_attributes(cls, st, config)`**
    * **İşlevi:** Dosya veya klasör stat sonucunu Windows öznitelik filtrelerine göre değerlendirir.
    * **Parametreler:**
      * `st`: İşletim sisteminden alınan os.stat_result nesnesi.
      * `config`: Arama öznitelik ayarlarını içeren SearchConfig nesnesi.

  * **`_matches_date(st, config)`**
    * **İşlevi:** Seçili tarih alanını (mtime/ctime/atime) zaman aralığına göre değerlendirir.
    * **Parametreler:**
      * `st`: Dosyanın tarih bilgilerini içeren stat sonucu.
      * `config`: Tarih alanı ve zaman sınırlarını içeren SearchConfig nesnesi.

  * **`_matches_size(fsize, is_folder, config)`**
    * **İşlevi:** Dosya boyutunu min/maks sınırlarına göre değerlendirir (klasörlerde boyut sınırı yoksa geçer).
    * **Parametreler:**
      * `fsize`: Dosyanın bayt cinsinden boyutu.
      * `is_folder`: Öğenin klasör olup olmadığı.
      * `config`: Boyut aralığı ve hedef türü ayarlarını içeren SearchConfig nesnesi.

  * **`_is_dir_empty(dir_path)`**
    * **İşlevi:** Klasörün tamamen boş olup olmadığını ilk öğeye bakarak hızlıca belirler.
    * **Parametreler:**
      * `dir_path`: Boşluk kontrolü yapılacak klasörün tam yolu.

  * **`_wait_if_paused(pause_event, cancel_event)`**
    * **İşlevi:** Duraklatma aktifken CPU harcamadan devam veya iptal sinyali bekler.
    * **Parametreler:**
      * `pause_event`: Arama duraklatma durumunu tutan threading.Event.
      * `cancel_event`: Arama iptal durumunu tutan threading.Event.

  * **`run(cls, config, result_queue, pause_event, cancel_event, progress_cb)`**
    * **İşlevi:** Verilen SearchConfig'e göre yerel Disk/USB klasörlerini tarar ve SearchStats döndürür.
    * **Parametreler:**
      * `config`: Arama köklerini ve filtreleri tanımlayan SearchConfig nesnesi.
      * `result_queue`: Eşleşen SearchResultItem nesnelerinin aktarıldığı kuyruk.
      * `pause_event`: Taramayı geçici duraklatmak için kullanılan olay nesnesi.
      * `cancel_event`: Taramayı iptal etmek için kullanılan olay nesnesi.
      * `progress_cb`: Taranan klasör ve canlı istatistikleri bildiren geri çağırma fonksiyonu.

  * **`_build_result_item(name, full_path, parent_dir, rel_dir, rel_path, is_folder, fsize, st)`**
    * **İşlevi:** Eşleşen dosya veya klasörden SearchResultItem veri nesnesi oluşturur.
    * **Parametreler:**
      * `name`: Dosya veya klasör adı.
      * `full_path`: Öğenin tam yerel yolu.
      * `parent_dir`: Öğenin bulunduğu üst klasör yolu.
      * `rel_dir`: Arama köküne göre üst klasörün göreli yolu.
      * `rel_path`: Arama köküne göre öğenin göreli yolu.
      * `is_folder`: Öğenin klasör olup olmadığı.
      * `fsize`: Öğenin bayt cinsinden boyutu.
      * `st`: Öğenin stat bilgisi nesnesi.

#### `SearchConfig` (Sınıf)

Gelişmiş Arama çalıştırma parametrelerini tutan yapılandırma nesnesi.

#### `SearchResultItem` (Sınıf)

Arama sonuç tablosundaki tek bir eşleşen dosya veya klasörü temsil eder.

#### `SearchStats` (Sınıf)

Tarama oturumunun canlı ve final istatistiklerini tutar.





#### Bağımsız Fonksiyonlar

* **`is_valid_local_search_dir(path)`**
  * **İşlevi:** Yolun MTP/sanal shell yolu olmadığını ve erişilebilir yerel Disk/USB klasörü olduğunu doğrular.
  * **Parametreler:**
    * `path`: Geçerliliği kontrol edilecek yerel klasör yolu.

* **`get_local_non_mtp_drives(device_list)`**
  * **İşlevi:** Cihaz listesinden MTP cihazları hariç tutarak yalnızca yerel DISK ve USB sürücüleri döndürür.
  * **Parametreler:**
    * `device_list`: Uygulamanın tespit ettiği cihaz ve sürücü sözlükleri listesi.

* **`parse_size_to_bytes(value_text, unit_text)`**
  * **İşlevi:** Kullanıcı boyut metnini ve birimini tam bayt değerine çevirir; boşsa None döndürür.
  * **Parametreler:**
    * `value_text`: Sayısal boyut giriş metni.
    * `unit_text`: Boyut birimi (B, KB, MB, GB).

* **`compute_relative_date_range(preset_key, older_than_days, custom_from, custom_to)`**
  * **İşlevi:** Göreli zaman seçimi veya özel YYYY-AA-GG tarih aralığından (from_ts, to_ts) üretir.
  * **Parametreler:**
    * `preset_key`: Göreli tarih ön ayar anahtarı (today, last_7d, custom vb.).
    * `older_than_days`: X günden eski seçeneği için gün sayısı.
    * `custom_from`: Özel aralık başlangıç tarihi (YYYY-AA-GG).
    * `custom_to`: Özel aralık bitiş tarihi (YYYY-AA-GG).


---

### [ib_src_db.py](ib_src_db.py)

**Modül Tanımı:** Gelişmiş Arama için sık kullanılan klasörler, maske geçmişi ve kayıtlı arama şablonları veritabanı Mixin'i.

#### `DatabaseSearchMixin` (Sınıf)

BackupDatabase için Gelişmiş Arama klasör istatistikleri, maske geçmişi ve şablon işlemlerini sağlar.

  * **`_init_search_schema(cursor)`**
    * **İşlevi:** Gelişmiş Arama için gerekli SQLite tablolarını ve indekslerini oluşturur.
    * **Parametreler:**
      * `cursor`: Etkin SQLite veritabanı imleci.

  * **`_normalize_search_folder(folder_path)`**
    * **İşlevi:** Arama klasörü yolunu tutarlı depolama için normalize eder; geçersiz/MTP yolları eler.
    * **Parametreler:**
      * `folder_path`: Normalize edilecek klasör yolu.

  * **`record_search_folder_usage(self, folder_path)`**
    * **İşlevi:** Arama başlatıldığında yerel/USB klasörün kullanım sayısını artırır ve son kullanım tarihini günceller.
    * **Parametreler:**
      * `folder_path`: Arama yapılan yerel klasör yolu.

  * **`get_frequent_search_folders(self, limit)`**
    * **İşlevi:** Sabitlenmiş ve en sık arama yapılan klasörleri sıralı sözlük listesi olarak döndürür.
    * **Parametreler:**
      * `limit`: Döndürülecek en fazla klasör sayısı.

  * **`toggle_pin_search_folder(self, folder_path)`**
    * **İşlevi:** Belirtilen klasörün sık kullanılanlar listesinde sabitlenme durumunu değiştirir; yeni durumu döndürür.
    * **Parametreler:**
      * `folder_path`: Sabitleme durumu değiştirilecek klasör yolu.

  * **`remove_frequent_search_folder(self, folder_path)`**
    * **İşlevi:** Belirtilen klasörü sık aranan klasörler istatistiğinden siler.
    * **Parametreler:**
      * `folder_path`: Geçmişten silinecek klasör yolu.

  * **`record_search_mask_usage(self, mask_text, max_items)`**
    * **İşlevi:** Kullanılan maskeyi geçmişe ekler veya günceller; en fazla max_items (15) kayıt tutar.
    * **Parametreler:**
      * `mask_text`: Kaydedilecek arama maskesi metni.
      * `max_items`: Geçmişte tutulacak en fazla maske kaydı sayısı.

  * **`get_recent_search_masks(self, limit)`**
    * **İşlevi:** Son kullanılan arama maskelerini en yeniden eskiye doğru liste olarak döndürür.
    * **Parametreler:**
      * `limit`: Döndürülecek en fazla maske sayısı.

  * **`get_search_presets(self)`**
    * **İşlevi:** Kayıtlı Gelişmiş Arama şablonlarını listeler.

  * **`save_search_preset(self, preset_name, config_dict, is_builtin)`**
    * **İşlevi:** Verilen isimle bir Gelişmiş Arama şablonunu kaydeder veya günceller.
    * **Parametreler:**
      * `preset_name`: Şablonun benzersiz adı.
      * `config_dict`: Arama ayarlarını içeren sözlük.
      * `is_builtin`: Şablonun yerleşik olup olmadığı.

  * **`delete_search_preset(self, preset_name)`**
    * **İşlevi:** Yerleşik olmayan kullanıcı arama şablonunu siler.
    * **Parametreler:**
      * `preset_name`: Silinecek şablonun adı.

  * **`_record_mask_history_row(self, table_name, mask_text, max_items)`**
    * **İşlevi:** Belirtilen maske geçmişi tablosuna maske kullanımını ekler/günceller ve en fazla max_items kayıt tutar.
    * **Parametreler:**
      * `table_name`: Geçmişin yazılacağı izinli SQLite tablo adı (`search_mask_history` veya `search_exclude_mask_history`).
      * `mask_text`: Kaydedilecek veya güncellenecek maske ifadesi.
      * `max_items`: Tabloda tutulacak azami son kayıt sayısı.

  * **`_get_recent_mask_history_rows(self, table_name, limit)`**
    * **İşlevi:** Belirtilen maske geçmişi tablosundan son kullanılan maskeleri en yeniden eskiye sıralı döndürür.
    * **Parametreler:**
      * `table_name`: Geçmişin okunacağı izinli SQLite tablo adı.
      * `limit`: Döndürülecek azami kayıt sayısı.

  * **`record_search_exclude_mask_usage(self, mask_text, max_items)`**
    * **İşlevi:** Kullanılan hariç tutma maskesini geçmişe ekler veya günceller; en fazla max_items (15) kayıt tutar.
    * **Parametreler:**
      * `mask_text`: Geçmişe eklenecek hariç tutma maskesi ifadesi.
      * `max_items`: Geçmişte tutulacak azami kayıt sayısı.

  * **`get_recent_search_exclude_masks(self, limit)`**
    * **İşlevi:** Son kullanılan hariç tutma maskelerini en yeniden eskiye doğru liste olarak döndürür.
    * **Parametreler:**
      * `limit`: Döndürülecek azami hariç tutma maskesi sayısı.

  * **`_run_with_search_schema_retry(self, conn, op)`**
    * **İşlevi:** Arama geçmişi sorgusunu çalıştırır; eski veritabanında eksik tablo varsa oluşturup tek sefer yineler.
    * **Parametreler:**
      * `conn`: Açık SQLite veritabanı bağlantısı.
      * `op`: Yürütülecek veritabanı işlemini gerçekleştiren çağrılabilir fonksiyon.


---

### [ib_src_feed_bridge.py](ib_src_feed_bridge.py)

**Modül Tanımı:** Arama penceresi ile ana gezgin penceresi arasındaki Feed to Listbox, Konuma Git ve Yerleşik Editör köprüsü.

#### Bağımsız Fonksiyonlar

* **`_find_matching_local_device(app, target_dir)`**
  * **İşlevi:** Hedef yerel klasörün ait olduğu DISK veya USB cihaz kaydını döndürür.
  * **Parametreler:**
    * `target_dir`: Sürücüsü eşleştirilecek yerel klasör yolu.

* **`_build_device_path_parts(app, dev, norm_dir)`**
  * **İşlevi:** Yerel klasör yolunu ana pencere klasör ağacının beklediği parça dizisine dönüştürür.
  * **Parametreler:**
    * `dev`: Hedef DISK veya USB cihaz sözlüğü.
    * `norm_dir`: Normalize edilmiş yerel klasör yolu.

* **`navigate_main_to_local_path(app, target_path, open_new_tab, select_file_name)`**
  * **İşlevi:** Ana pencereyi verilen yerel dosya veya klasörün konumuna götürür ve gerekirse öğeyi seçer.
  * **Parametreler:**
    * `target_path`: Ana pencerede açılacak dosya veya klasörün tam yolu.
    * `open_new_tab`: Konumun yeni bir sekmede açılıp açılmayacağı.
    * `select_file_name`: Açılan klasörde odaklanılacak dosya adı.

* **`build_explorer_item_from_search_result(res_item)`**
  * **İşlevi:** SearchResultItem (veya sözlük) nesnesini ana sağ tablo öğesi sözlüğüne dönüştürür.
  * **Parametreler:**
    * `res_item`: Dönüştürülecek SearchResultItem nesnesi veya sözlüğü.

* **`feed_results_to_main_listbox(app, result_items, root_label, mask_label)`**
  * **İşlevi:** Arama sonuçlarını ana penceredeki ExplorerTabsBar + file_list içine sanal sekme olarak aktarır.
  * **Parametreler:**
    * `result_items`: Ana pencereye aktarılacak arama sonuçları listesi.
    * `root_label`: Sekme özet başlığında gösterilecek arama kökü etiketi.
    * `mask_label`: Sekme bilgisinde kullanılacak maske etiketi.

* **`render_search_feed_tab(app, tab)`**
  * **İşlevi:** Sanal Feed to Listbox sekmesinin içeriğini ana pencere sağ dosya tablosuna basar.
  * **Parametreler:**
    * `tab`: Sanal sonuç öğelerini taşıyan sekme sözlüğü.

* **`is_active_search_feed_tab(app)`**
  * **İşlevi:** Ana pencerede şu an aktif olan sekmenin Feed to Listbox sanal sekmesi olup olmadığını döndürür.

* **`refresh_search_feed_tab(app, removed_paths, renamed_map)`**
  * **İşlevi:** Sanal sonuç sekmesinde yapılan dosya işlemleri sonrası liste ve sekme durumunu günceller.
  * **Parametreler:**
    * `removed_paths`: Silinen veya taşınan ve sanal sekmeden düşülecek yollar listesi.
    * `renamed_map`: Eski yoldan yeni yola yeniden adlandırma eşleme sözlüğü.

* **`open_local_item_in_builtin_editor(parent_win, full_path, item_data, read_only, line_no, search_opts)`**
  * **İşlevi:** Yerel dosyayı uzantısına uygun yerleşik editörde (.py/.md/.json) açar; aranan kelimeyi vurgular ve hedef satıra atlar.
  * **Parametreler:**
    * `parent_win`: Editör penceresinin bağlanacağı üst pencere.
    * `full_path`: Açılacak dosyanın tam yerel yolu.
    * `item_data`: Editöre aktarılacak öğe meta veri sözlüğü.
    * `read_only`: Editörün salt-okunur açılıp açılmayacağı.
    * `line_no`: Açılışta odaklanılacak hedef satır numarası (isteğe bağlı).
    * `search_opts`: Editörde kalıcı olarak vurgulanacak içerik arama ayarları (`ContentSearchOptions` veya `dict`, isteğe bağlı).

* **`open_local_file_with_os(parent_win, full_path)`**
  * **İşlevi:** Yerel dosyayı çalıştırılabilir dosya güvenlik onayı sonrasında Windows varsayılan uygulamasıyla açar.
  * **Parametreler:**
    * `parent_win`: Uyarı/hata mesajlarının gösterileceği üst pencere.
    * `full_path`: Varsayılan uygulamayla açılacak dosyanın tam yolu.

* **`_jump_editor_to_line(editor_dlg, line_no)`**
  * **İşlevi:** Açılan editör penceresinde belirtilen satır numarasına kaydırıp kısa süreli vurgu yapar.
  * **Parametreler:**
    * `editor_dlg`: Satır atlaması yapılacak açık editör penceresi.
    * `line_no`: Odaklanılacak hedef satır numarası.

* **`apply_search_highlight_to_editor(editor_dlg, search_opts, line_no)`**
  * **İşlevi:** Editörün kendi Bul şeridini/vurgusunu aranan kelimeyle açarak tüm eşleşmeleri kalıcı boyar ve hedef satıra odaklanır.
  * **Parametreler:**
    * `editor_dlg`: Arama vurgusu ve satır odaklaması uygulanacak editör penceresi.
    * `search_opts`: Aranacak metin ve eşleşme bayraklarını (`query`, `case_sensitive`, `whole_word`, `use_regex`, `invert_match`) taşıyan seçenek nesnesi/sözlüğü.
    * `line_no`: Eşleşmeler arasından öncelikle odaklanılacak hedef satır numarası (isteğe bağlı).


---

### [ib_src_filters_panel.py](ib_src_filters_panel.py)

**Modül Tanımı:** Gelişmiş Arama penceresinin üst arama kartı ve katlanabilir sekmeli gelişmiş filtre paneli.

#### `SearchFiltersPanel` (Sınıf)

Klasör seçimi, maske geçmişi, hızlı tür çipleri ve gelişmiş filtre sekmelerini yöneten bileşen.

  * **`__init__(self, master, app, on_start, on_pause, on_stop, on_clear, on_filter_notice, **kwargs)`**
    * **İşlevi:** Arama filtre panelini ve tüm giriş değişkenlerini başlatır.
    * **Parametreler:**
      * `master`: Panelin yerleştirileceği üst CustomTkinter çerçevesi.
      * `on_start`: Arama başlatma düğmesine bağlanacak geri çağırma fonksiyonu.
      * `on_pause`: Aramayı duraklatma veya devam ettirme geri çağırma fonksiyonu.
      * `on_stop`: Aramayı durdurma geri çağırma fonksiyonu.
      * `on_clear`: Sonuçları temizleme geri çağırma fonksiyonu.
      * `on_filter_notice`: Otomatik filtre hizalama bildirimini pencereye ileten isteğe bağlı geri çağırma fonksiyonu.
      * `kwargs`: Üst CTkFrame kurucusuna iletilen ek parametreler.

  * **`_init_vars(self)`**
    * **İşlevi:** Tüm Tkinter kontrol değişkenlerini varsayılan değerleriyle oluşturur.

  * **`_build_top_card(self)`**
    * **İşlevi:** Üstteki 2 satırlı ana arama kartını (Klasör + Maske + Eylem Düğmeleri) oluşturur.

  * **`_build_advanced_card(self)`**
    * **İşlevi:** Katlanabilir sekmeli Gelişmiş Filtreler kartını oluşturur (başlangıçta gizlidir).

  * **`_on_date_preset_changed(self, choice)`**
    * **İşlevi:** Göreli tarih veya özel tarih aralığı seçildiğinde ek giriş kutularını günceller.
    * **Parametreler:**
      * `choice`: Kullanıcının seçtiği tarih ön ayar etiketi.

  * **`_set_size_preset(self, min_v, min_u, max_v, max_u)`**
    * **İşlevi:** Hızlı boyut aralığı çiplerinden değerleri doldurur.
    * **Parametreler:**
      * `min_v`: En az boyut değeri metni.
      * `min_u`: En az boyut birimi (B, KB, MB, GB).
      * `max_v`: En çok boyut değeri metni.
      * `max_u`: En çok boyut birimi (B, KB, MB, GB).

  * **`_on_subfolders_toggle(self)`**
    * **İşlevi:** Alt klasörler onay kutusuna göre derinlik giriş kutusunu etkinleştirir/devre dışı bırakır.

  * **`toggle_advanced_panel(self)`**
    * **İşlevi:** Katlanabilir Gelişmiş Filtreler panelini açar veya kapatır.

  * **`select_type_group(self, group_key)`**
    * **İşlevi:** Tek tıkla dosya türü hızlı filtre çipini seçer.
    * **Parametreler:**
      * `group_key`: Seçilen hızlı dosya türü grubunun anahtarı.

  * **`_clean_folder_display(self, text)`**
    * **İşlevi:** Combobox içinde gösterilen sabit/çevrimdışı etiketli metinden ham klasör yolunu çözer.
    * **Parametreler:**
      * `text`: Combobox içindeki görünen klasör metni.

  * **`_on_folder_combo_pick(self, choice)`**
    * **İşlevi:** Sık kullanılan klasörler combobox'undan seçim yapıldığında temiz yolu yazar.
    * **Parametreler:**
      * `choice`: Combobox'tan seçilen görünen klasör metni.

  * **`_get_app_active_local_dir(self)`**
    * **İşlevi:** Ana penceredeki aktif klasör yerel/USB ise yolunu, MTP ise None döndürür.

  * **`load_initial_values(self)`**
    * **İşlevi:** Aktif klasör, sık aranan 10 klasör ve son 15 maske geçmişini combobox'lara yükler.

  * **`refresh_folder_dropdown(self, preferred_path)`**
    * **İşlevi:** Aktif klasörü ve DB'deki en sık aranan 10 klasörü combobox içine doldurur.
    * **Parametreler:**
      * `preferred_path`: Listenin başına alınacak ve seçili yapılacak yerel klasör yolu.

  * **`refresh_mask_dropdown(self)`**
    * **İşlevi:** Veritabanındaki son kullanılan en fazla 15 maskeyi combobox'a yükler.

  * **`_browse_folder(self)`**
    * **İşlevi:** Klasör seçme iletişim kutusunu açar ve yerel Disk/USB yolunu atar.

  * **`_toggle_pin_current_folder(self)`**
    * **İşlevi:** Seçili klasörün sık kullanılan 10 klasör içinde sabitlenme durumunu değiştirir.

  * **`_remove_current_folder_stat(self)`**
    * **İşlevi:** Seçili klasörü sık kullanılanlar geçmişinden siler.

  * **`build_search_config(self)`**
    * **İşlevi:** Formdaki değerleri doğrular ve (SearchConfig, hata_mesajı) döndürür.

  * **`set_running_state(self, running, paused)`**
    * **İşlevi:** Arama durumuna göre Ara / Duraklat / Durdur düğmelerinin etkinliğini günceller.
    * **Parametreler:**
      * `running`: Aramanın şu an çalışıp çalışmadığı.
      * `paused`: Aramanın duraklatılmış durumda olup olmadığı.

  * **`select_advanced_tab(self, tab_name)`**
    * **İşlevi:** Gelişmiş Filtreler içindeki aktif sekmeyi seçip diğer sekmelerin alanını gizler.
    * **Parametreler:**
      * `tab_name`: Aktif hale getirilecek gelişmiş filtre sekmesinin görünen adı.

  * **`refresh_exclude_mask_dropdown(self)`**
    * **İşlevi:** Veritabanındaki son kullanılan en fazla 15 hariç tutma maskesini combobox'a yükler.


---

### [ib_src_results_panel.py](ib_src_results_panel.py)

**Modül Tanımı:** Gelişmiş Arama sonuç tablosu, sonuç içi anlık süzgeç, sütun sıralama ve hızlı aksiyon çubuğu.

#### `SearchResultsPanel` (Sınıf)

Arama sonuçlarını listeleyen, filtreleyen ve sıralayan panel bileşeni.

  * **`__init__(self, master, app, on_feed_listbox, on_go_location, on_copy_paths, on_toggle_preview, on_find_duplicates, on_selection_changed, **kwargs)`**
    * **İşlevi:** Sonuç araç çubuğunu ve Treeview sonuç tablosunu oluşturur.
    * **Parametreler:**
      * `master`: Panelin yerleştirileceği üst çerçeve.
      * `on_feed_listbox`: Listeye Aktar (Feed to Listbox) düğmesi geri çağırma fonksiyonu.
      * `on_go_location`: Konuma Git düğmesi geri çağırma fonksiyonu.
      * `on_copy_paths`: Yol Kopyala düğmesi geri çağırma fonksiyonu.
      * `on_toggle_preview`: Ön izleme bölmesini açıp kapatan geri çağırma fonksiyonu.
      * `on_find_duplicates`: Sonuçlarda kopya analizi başlatan geri çağırma fonksiyonu.
      * `on_selection_changed`: Tablo seçimi değiştiğinde tetiklenen geri çağırma fonksiyonu.
      * `kwargs`: Üst CTkFrame kurucusuna iletilen ek parametreler.

  * **`_build_toolbar(self, on_feed_listbox, on_go_location, on_copy_paths, on_toggle_preview, on_find_duplicates)`**
    * **İşlevi:** Tablo üstündeki sonuç içi süzgeç kutusunu ve hızlı aksiyon düğmelerini oluşturur.
    * **Parametreler:**
      * `on_feed_listbox`: Listeye Aktar düğmesine bağlanacak fonksiyon.
      * `on_go_location`: Konuma Git düğmesine bağlanacak fonksiyon.
      * `on_copy_paths`: Yol Kopyala düğmesine bağlanacak fonksiyon.
      * `on_toggle_preview`: Ön İzleme düğmesine bağlanacak fonksiyon.
      * `on_find_duplicates`: Kopyaları Bul düğmesine bağlanacak fonksiyon.

  * **`_build_table(self)`**
    * **İşlevi:** Sonuçları gösteren Treeview tablosunu ve kaydırma çubuklarını oluşturur.

  * **`apply_theme(self, theme_dict)`**
    * **İşlevi:** Tablo ve sarmalayıcı renklerini aktif uygulama temasıyla günceller.
    * **Parametreler:**
      * `theme_dict`: Uygulanacak tema renk paleti sözlüğü.

  * **`clear(self)`**
    * **İşlevi:** Tüm arama sonuçlarını ve tablo satırlarını temizler.

  * **`clear_quick_filter(self)`**
    * **İşlevi:** Sonuç içi anlık süzgeci temizler ve odağı tabloya taşır.

  * **`_matches_quick_filter(self, item)`**
    * **İşlevi:** Öğenin sonuç tablosu üzerindeki anlık metin ve kopya filtresine uyup uymadığını döndürür.
    * **Parametreler:**
      * `item`: Kontrol edilecek SearchResultItem nesnesi.

  * **`_insert_row(self, item)`**
    * **İşlevi:** Tek bir SearchResultItem nesnesini ikonu ve renk etiketiyle Treeview'a ekler.
    * **Parametreler:**
      * `item`: Tabloya eklenecek SearchResultItem nesnesi.

  * **`add_results_batch(self, items)`**
    * **İşlevi:** Arka plan kuyruğundan gelen sonuç kümesini topluca kaydeder ve görünürse tabloya ekler.
    * **Parametreler:**
      * `items`: Eklenecek SearchResultItem nesneleri listesi.

  * **`_rerender_filtered(self)`**
    * **İşlevi:** Mevcut sonuç listesini aktif süzgeç ve sıralamayla yeniden çizer.

  * **`sort_by_column(self, col_id)`**
    * **İşlevi:** Seçili sütuna göre sayısal/tarihsel/alfabetik sıralama uygular (Tür sütununda kategori içi uzantı ve ada göre).
    * **Parametreler:**
      * `col_id`: Sıralanacak Treeview sütun kimliği.

  * **`_apply_current_sort(self)`**
    * **İşlevi:** Aktif sıralama sütununa ve yönüne göre tablo satırlarını yeniden sıralar.

  * **`_update_selection_label(self)`**
    * **İşlevi:** Seçili satır sayısını araç çubuğu etiketinde günceller ve ön izleme geri çağırmasını tetikler.

  * **`get_selected_items(self)`**
    * **İşlevi:** Seçili satırlara karşılık gelen SearchResultItem listesini döndürür.

  * **`get_all_items(self)`**
    * **İşlevi:** Şu an tabloda görünür (süzülmüş) SearchResultItem listesini döndürür.

  * **`remove_paths(self, full_paths)`**
    * **İşlevi:** Silinen veya taşınan dosya yollarını sonuç önbelleğinden ve tablodan çıkarır.
    * **Parametreler:**
      * `full_paths`: Tablodan kaldırılacak tam dosya yolları listesi.

  * **`update_renamed_path(self, old_path, new_path)`**
    * **İşlevi:** Yeniden adlandırılan bir öğenin sonuç kaydını ve tablo satırını günceller.
    * **Parametreler:**
      * `old_path`: Öğenin eski tam yolu.
      * `new_path`: Öğenin yeni tam yolu.

  * **`apply_duplicate_groups(self, dup_groups)`**
    * **İşlevi:** Bulunan kopya dosya gruplarını sonuç öğelerine işler ve 'Yalnız Kopyalar' filtresini görünür kılar.
    * **Parametreler:**
      * `dup_groups`: Her biri (boyut, dosya_yolları) içeren kopya grupları listesi.


---

### [ib_src_actions.py](ib_src_actions.py)

**Modül Tanımı:** Gelişmiş Arama sonuçları için sağ tık menüsü, açma, konuma gitme ve güvenli dosya işlemleri Mixin'i.

#### `SearchActionsMixin` (Sınıf)

AdvancedSearchDialog için sonuç açma, bağlam menüsü ve toplu dosya işlemlerini sağlayan Mixin.

  * **`_init_context_menu(self)`**
    * **İşlevi:** Sağ tık bağlam menüsünü ve alt menülerini oluşturur.

  * **`_on_result_double_click(self, _event)`**
    * **İşlevi:** Seçili satırı yerleşik editörle veya Windows varsayılan uygulamasıyla açar; klasörse konuma gider.
    * **Parametreler:**
      * `_event`: Tkinter çift tıklama veya Enter tuş olayı.

  * **`_show_results_context_menu(self, event)`**
    * **İşlevi:** Sonuç tablosunda sağ tıklanan satır(lar)a göre dinamik bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tıklama fare koordinatlarını taşıyan Tkinter olayı.

  * **`_populate_file_ops_submenu(self, selected)`**
    * **İşlevi:** Seçili öğelere göre Dosya İşlemleri alt menüsünü doldurur.
    * **Parametreler:**
      * `selected`: Tabloda seçili SearchResultItem nesneleri listesi.

  * **`_open_in_code_viewer(self, item, line_no, search_opts)`**
    * **İşlevi:** Düz metin/kod dosyasını yerleşik PyEditorDialog salt-okunur görünümünde açar ve arama kelimesini vurgular.
    * **Parametreler:**
      * `item`: Kod görüntüleyicide açılacak SearchResultItem nesnesi.
      * `line_no`: Açılışta odaklanılacak satır numarası.
      * `search_opts`: Kod görüntüleyicide kalıcı olarak vurgulanacak içerik arama ayarları (isteğe bağlı).

  * **`action_go_to_location(self, new_tab)`**
    * **İşlevi:** Seçili ilk sonucun klasörüne ana pencerede (mevcut veya yeni sekmede) gider.
    * **Parametreler:**
      * `new_tab`: Konumun ana gezginde yeni sekmede açılıp açılmayacağı.

  * **`action_reveal_in_explorer(self)`**
    * **İşlevi:** Seçili öğeyi Windows Dosya Gezgini'nde seçili olarak gösterir.

  * **`action_feed_to_listbox(self, selected_only)`**
    * **İşlevi:** Arama sonuçlarını ana penceredeki gezgin listesine sanal sekme (Feed to Listbox) olarak aktarır.
    * **Parametreler:**
      * `selected_only`: Yalnızca seçili öğelerin mi yoksa tüm görünür sonuçların mı aktarılacağı.

  * **`action_copy_to_clipboard(self, mode)`**
    * **İşlevi:** Seçili (veya odaklı) öğelerin tam yolunu, adını veya klasör yolunu panoya kopyalar.
    * **Parametreler:**
      * `mode`: Panoya kopyalanacak bilgi türü (full, name, dir).

  * **`_validate_new_name(name)`**
    * **İşlevi:** Windows kurallarına göre yeni dosya/klasör adını doğrular.
    * **Parametreler:**
      * `name`: Doğrulanacak yeni dosya veya klasör adı.

  * **`action_rename_selected(self)`**
    * **İşlevi:** Seçili tek dosya veya klasörü yeniden adlandırır ve sonuç listesini günceller.

  * **`action_copy_or_move(self, move)`**
    * **İşlevi:** Seçili dosyaları kullanıcının seçtiği hedef klasöre güvenli biçimde kopyalar veya taşır.
    * **Parametreler:**
      * `move`: True ise taşıma, False ise kopyalama işlemi yapılacağını belirtir.

  * **`action_delete_selected(self)`**
    * **İşlevi:** Seçili dosyaları kullanıcı onayıyla Geri Dönüşüm Kutusu'na gönderir.

  * **`action_compress_selected(self)`**
    * **İşlevi:** Seçili dosya ve klasörleri tek bir ZIP arşivine sıkıştırır.

  * **`action_show_properties(self)`**
    * **İşlevi:** Seçili sonuç öğeleri için boyut, tarih, tür ve tam yol bilgileriyle canlı FolderPropertiesDialog penceresini açar.

  * **`action_open_at_line(self, item, line_no)`**
    * **İşlevi:** Seçili dosyayı uzantısına uygun editörde (varsa belirtilen satırda) açar.
    * **Parametreler:**
      * `item`: Editörde açılacak SearchResultItem nesnesi.
      * `line_no`: Odaklanılacak satır numarası.

  * **`action_preview_item(self, item)`**
    * **İşlevi:** Ön izleme bölmesini açar ve verilen öğeyi ön izlemeye yükler.
    * **Parametreler:**
      * `item`: Ön izleme bölmesinde gösterilecek SearchResultItem nesnesi.

  * **`action_extract_zip_member(self, item)`**
    * **İşlevi:** Seçili ZIP arşiv üyesini kullanıcının seçtiği hedef klasöre çıkarır.
    * **Parametreler:**
      * `item`: Çıkarılacak ZIP üyesini temsil eden SearchResultItem nesnesi.

  * **`action_show_backup_versions(self, item)`**
    * **İşlevi:** Seçili dosya için Intelligent Backup Yedek Versiyonları penceresini açar.
    * **Parametreler:**
      * `item`: Yedek geçmişi sorgulanacak SearchResultItem nesnesi.

  * **`action_collect_to_folder(self, preserve_tree)`**
    * **İşlevi:** Seçili arama sonuçlarını hedef klasöre düz veya klasör yapısını koruyarak kopyalar.
    * **Parametreler:**
      * `preserve_tree`: True ise göreli alt klasör yapısını korur, False ise düz kopyalar.

  * **`action_find_duplicates(self)`**
    * **İşlevi:** Mevcut arama sonuçlarındaki yerel dosyalar arasında SHA-256 ile kopya (duplicate) analizi yapar.

  * **`action_add_selected_to_profile(self)`**
    * **İşlevi:** Gelişmiş Arama sonuçlarında seçili öğeleri klasör bazlı kurallarla yedekleme profiline ekler.


---

### [ib_src_dialog.py](ib_src_dialog.py)

**Modül Tanımı:** Bağımsız (non-modal) Gelişmiş Arama penceresi ve arka plan tarama koordinatörü.

#### `AdvancedSearchDialog` (Sınıf)

Ana pencereden bağımsız çalışan, aynı başlangıç geometrisine sahip Gelişmiş Arama penceresi.

  * **`__init__(self, app)`**
    * **İşlevi:** Gelişmiş Arama penceresini ana ekranla aynı koordinat ve boyutlarda başlatır.

  * **`_build_ui(self)`**
    * **İşlevi:** Üst filtre kartı, orta sonuç tablosu ve alt durum çubuğunu yerleştirir.

  * **`_build_footer_bar(self)`**
    * **İşlevi:** Alt kısımdaki özet hap rozetlerini ve pencere eylem düğmelerini oluşturur.

  * **`_bind_shortcuts(self)`**
    * **İşlevi:** Pencere içi klavye kısayollarını bağlar.

  * **`_on_escape_pressed(self, _event)`**
    * **İşlevi:** Arama sürüyorsa durdurur, aksi halde pencereyi kapatır.
    * **Parametreler:**
      * `_event`: ESC tuşuna basıldığında gelen Tkinter olayı.

  * **`apply_theme(self, theme_key)`**
    * **İşlevi:** Pencerenin tüm panellerine ve alt rozetlerine seçili temayı uygular.
    * **Parametreler:**
      * `theme_key`: Uygulanacak tema anahtarı (dark, light vb.).

  * **`set_footer_status(self, text)`**
    * **İşlevi:** Alt durum rozetindeki mesajı günceller.
    * **Parametreler:**
      * `text`: Durum rozetinde gösterilecek kısa metin.

  * **`start_search(self)`**
    * **İşlevi:** Girdileri doğrular, geçmişi kaydeder ve arka plan tarama iş parçacığını başlatır.

  * **`toggle_pause(self)`**
    * **İşlevi:** Çalışan aramayı duraklatır veya kaldığı yerden devam ettirir.

  * **`stop_search(self)`**
    * **İşlevi:** Arka plan taramasını güvenli şekilde durdurur.

  * **`clear_results(self)`**
    * **İşlevi:** Arama durgunken sonuç listesini ve istatistikleri sıfırlar.

  * **`_drain_queue(self)`**
    * **İşlevi:** Kuyruktaki sonuçları 60 ms aralıklarla UI donması olmadan tabloya aktarır.

  * **`_show_errors_dialog(self)`**
    * **İşlevi:** Erişim hatası veya boyut sınırından atlanan dosya varsa özet bilgi kutusunda gösterir.

  * **`on_close(self)`**
    * **İşlevi:** Pencere kapatılırken aktif taramayı iptal eder ve referansı temizler.

  * **`toggle_preview_panel(self)`**
    * **İşlevi:** Sağdaki gömülü Hızlı Ön İzleme bölmesini açar veya kapatır (F3).

  * **`_on_result_selection_changed(self)`**
    * **İşlevi:** Sonuç tablosunda seçim değiştiğinde ön izleme bölmesi açıksa günceller.

  * **`_build_size_limit_banner(self)`**
    * **İşlevi:** Boyut sınırını aşan dosyalar atlandığında gösterilecek gizli uyarı bandını oluşturur.

  * **`_format_size_limit_mb(self)`**
    * **İşlevi:** Etkin içerik aramasındaki Maks MB sınırını okunabilir metin olarak döndürür.

  * **`_show_size_limit_banner(self, skipped_count)`**
    * **İşlevi:** Boyut sınırı nedeniyle taranmayan dosya sayısını gösteren uyarı bandını görünür yapar.
    * **Parametreler:**
      * `skipped_count`: Boyut sınırını aştığı için taranmayan dosya sayısı.

  * **`_hide_size_limit_banner(self)`**
    * **İşlevi:** Boyut sınırı uyarı bandını ekrandan gizler.

  * **`_build_skipped_large_warning_text(self, stats, max_preview)`**
    * **İşlevi:** Boyut sınırından atlanan dosyalar için uyarı iletişim kutusu metnini oluşturur.
    * **Parametreler:**
      * `stats`: Atlanan dosya sayısı ve dosya listesini içeren SearchStats istatistik nesnesi.
      * `max_preview`: Uyarı metninde listelenecek azami örnek dosya sayısı.

  * **`_show_skipped_large_dialog(self)`**
    * **İşlevi:** Boyut sınırını aştığı için taranmayan dosyaların tam özetini gösterir.

  * **`_on_filter_notice(self, message)`**
    * **İşlevi:** Tür çipi otomatik hizalama bilgisini üst şerit ve alt durum rozetinde gösterir.
    * **Parametreler:**
      * `message`: Kullanıcıya gösterilecek otomatik filtre hizalama bilgi metni.

  * **`_resolve_pre_search_conflict(self, cfg)`**
    * **İşlevi:** Arama başlamadan önce maske, dosya türü ve hedef arasındaki çelişkileri kullanıcıya sorarak çözer.
    * **Parametreler:**
      * `cfg`: Doğrulanmış arama yapılandırmasını taşıyan SearchConfig nesnesi.


---

### [ib_src_test_suite.py](ib_src_test_suite.py)

**Modül Tanımı:** Gelişmiş Arama (Faz 1) modülleri için izole birim ve entegrasyon test paketi.

#### `TestMaskParser` (Sınıf)

Mantıksal maske ifadeleri, Türkçe duyarsızlık ve Regex doğrulama testleri.

  * **`test_max_recent_masks_constant(self)`**
    * **İşlevi:** MAX_RECENT_MASKS sabitinin 15 olduğunu doğrular.

  * **`test_boolean_and_or_not_with_parentheses(self)`**
    * **İşlevi:** AND, OR, NOT ve parantezli mantıksal maskelerin doğru değerlendirildiğini test eder.

  * **`test_semicolon_backward_compatibility(self)`**
    * **İşlevi:** Klasik noktalı virgül ve virgül ayırıcılarının OR olarak çalıştığını doğrular.

  * **`test_turkish_diacritic_insensitive(self)`**
    * **İşlevi:** Türkçe karakter duyarsız modda ş/ğ/ı/ö/ü/ç dönüşümünü doğrular.

  * **`test_regex_and_syntax_validation(self)`**
    * **İşlevi:** Regex eşleşmesini ve hatalı parantez/regex sözdizimi uyarılarını test eder.

  * **`test_mask_matcher_with_type_group_and_exclude(self)`**
    * **İşlevi:** MaskMatcher'ın tür grubu ve hariç tutma maskesini birlikte uyguladığını doğrular.

#### `TestSearchDatabase` (Sınıf)

BackupDatabase Gelişmiş Arama şeması ve geçmiş sınırları testleri.

  * **`test_schema_version_frequent_folders_and_15_masks(self)`**
    * **İşlevi:** SCHEMA_VERSION=7, en sık 10 klasör sıralama/pinleme ve 15 maske kırpmasını test eder.

  * **`test_exclude_mask_history_15_cap_and_combobox_recall(self)`**
    * **İşlevi:** Hariç tut maske geçmişinin MAX_RECENT_MASKS (15) sınırıyla kaydedilip combobox'ta hatırlandığını doğrular.

#### `TestSearchEngine` (Sınıf)

os.scandir() tarama motoru, derinlik 0 sınırsız ve MTP dışlama testleri.

  * **`test_mtp_exclusion_and_valid_local_paths(self)`**
    * **İşlevi:** MTP cihazların ve shell yollarının kapsam dışı bırakıldığını doğrular.

  * **`test_unlimited_depth_zero_and_fixed_depth(self)`**
    * **İşlevi:** max_depth=0 değerinin sınırsız derinlik, max_depth=2 değerinin 2 seviye sınırı uyguladığını doğrular.

  * **`test_size_date_empty_and_cancel(self)`**
    * **İşlevi:** Boyut, tarih, boş klasör/0 byte dosya filtreleri ve iptal mekanizmasını doğrular.

#### `TestFeedBridge` (Sınıf)

Feed to Listbox sanal sekme köprüsü ve DB kalıcılık koruması testleri.

  * **`test_feed_to_listbox_and_refresh(self)`**
    * **İşlevi:** Arama sonuçlarının sanal sekme olarak aktarıldığını ve DB'ye kalıcı yazılmadığını doğrular.

#### `TestDialogGeometryAndShortcut` (Sınıf)

Kısayol rehberi, non-modal pencere ve ana ekran geometri senkronizasyonu testleri.

  * **`test_shortcut_dialog_contains_ctrl_shift_f(self)`**
    * **İşlevi:** ShortcutsDialog tablosunda Ctrl + Shift + F kısayolunun yer aldığını doğrular.

  * **`test_advanced_search_dialog_non_modal_and_geometry_sync(self)`**
    * **İşlevi:** AdvancedSearchDialog açılışında grab_set çağrılmadığını ve ana ekran koordinat/boyutuna hizalandığını doğrular.

  * **`test_reveal_in_explorer_spaces_and_fallback_quoting(self)`**
    * **İşlevi:** reveal_in_explorer'ın boşluklu/virgüllü yollarda SHOpenFolderAndSelectItems ve doğru /select,"..." yedeğini kullandığını doğrular.

#### `TestDocxContentSearch` (Sınıf)

Faz 3: Kütüphanesiz .docx paragraf/tablo/üst-alt bilgi çıkarımı, motor, UI ve ön izleme testleri.

  * **`_write_synthetic_docx(path, body_paragraphs, table_rows, header_text, footer_text)`**
    * **İşlevi:** Python stdlib zipfile kullanarak geçerli sentetik .docx arşivi oluşturur.
    * **Parametreler:**
      * `path`: Oluşturulacak sentetik .docx dosyasının geçici disk yolu.
      * `body_paragraphs`: Ana belge gövdesine yazılacak paragraf metinleri listesi.
      * `table_rows`: İsteğe bağlı tablo satırlarını temsil eden hücre metni listeleri.
      * `header_text`: Üst bilgi (`word/header1.xml`) içine eklenecek metin.
      * `footer_text`: Alt bilgi (`word/footer1.xml`) içine eklenecek metin.

  * **`test_docx_extract_body_table_header_footer_and_corrupt_skip(self)`**
    * **İşlevi:** Gövde, tablo, üst/alt bilgi Türkçe metin çıkarımını ve bozuk/eksik XML .docx atlamasını doğrular.

  * **`test_docx_content_search_engine_toggle_invert_and_zip_member(self)`**
    * **İşlevi:** Motorun search_in_docx açık/kapalı, ters eşleşme ve .zip içi .docx taramasını doğrular.

  * **`test_docx_ui_checkbox_preset_and_preview_panel(self)`**
    * **İşlevi:** Arayüzdeki '.docx içinde ara' kutusunu, şablon durumunu ve ön izleme panelinde .docx metin gösterimini doğrular.

  * **`test_preset_green_tab_highlight_reset_and_dirty_clear(self)`**
    * **İşlevi:** Şablon yüklendiğinde Şablonlar sekmesi yeşil olur; ayar değişince veya sıfırlanınca normal rengine döner.







---

### [ib_src_content.py](ib_src_content.py)

**Modül Tanımı:** Dosya içi metin (Grep) arama, kodlama algılama, .zip arşivi içi arama ve kopya gruplama yardımcıları.

#### `ContentMatchLine` (Sınıf)

Dosya içi metin aramasında eşleşen tek bir satırı ve karakter aralıklarını tutar.

#### `ContentSearchResult` (Sınıf)

Tek bir dosya veya arşiv üyesi için içerik arama sonucunu temsil eder.

#### `ContentSearchOptions` (Sınıf)

Dosya içi metin arama seçeneklerini taşır.

#### Bağımsız Fonksiyonlar

* **`is_binary_bytes(sample)`**
  * **İşlevi:** Örnek bayt dizisinin ikili (binary) dosya içeriği olup olmadığını null-byte kontrolüyle belirler.
  * **Parametreler:**
    * `sample`: İkili içerik kontrolü yapılacak başlangıç bayt bloğu.

* **`decode_text_bytes(raw)`**
  * **İşlevi:** Ham bayt dizisini Türkçe Windows (CP1254) ve UTF kodlamalarıyla güvenli biçimde çözer.
  * **Parametreler:**
    * `raw`: Metne dönüştürülecek ham bayt dizisi.

* **`search_text_content(text, pattern, invert_match, max_snippet_lines)`**
  * **İşlevi:** Çözülmüş metin içinde satır bazlı eşleşmeleri bulur ve ContentSearchResult döndürür.
  * **Parametreler:**
    * `text`: İçinde arama yapılacak çözülmüş metin.
    * `pattern`: Derlenmiş re.Pattern eşleştirme nesnesi.
    * `invert_match`: True ise aranan deseni içermeyen dosyaları eşleşmiş sayar.
    * `max_snippet_lines`: Saklanacak en fazla bağlam satırı sayısı.

* **`search_file_content(file_path, options, pattern, cancel_event)`**
  * **İşlevi:** Yerel dosyayı boyut ve ikili dosya korumalarıyla okuyup düz metin veya .docx içi metin araması yapar.
  * **Parametreler:**
    * `file_path`: İçeriği taranacak yerel dosyanın tam yolu.
    * `options`: Boyut sınırı ve arama seçeneklerini taşıyan ContentSearchOptions nesnesi.
    * `pattern`: Önceden derlenmiş re.Pattern nesnesi (isteğe bağlı).
    * `cancel_event`: İşlemi yarıda kesmek için kullanılan threading.Event.

* **`_matches_archive_member_filters(zinfo, config)`**
  * **İşlevi:** ZIP arşiv üyesinin boyut ve değiştirme tarihi filtrelerine uyup uymadığını kontrol eder.
  * **Parametreler:**
    * `zinfo`: ZIP üyesinin ZipInfo üst veri nesnesi.
    * `config`: Boyut, hedef türü ve tarih sınırlarını içeren SearchConfig nesnesi.

* **`search_zip_archive(zip_path, root_dir, matcher, config, content_options, pattern, cancel_event, skipped_large_out)`**
  * **İşlevi:** Tek bir .zip arşivinin içindeki dosyaları maske, metadata ve isteğe bağlı metin içeriğine göre tarar.
  * **Parametreler:**
    * `zip_path`: Taranacak .zip arşiv dosyasının tam yolu.
    * `root_dir`: Göreli konum hesabı için ana arama kök klasörü.
    * `matcher`: Dosya adı/yol maskelerini değerlendiren MaskMatcher nesnesi.
    * `config`: Genel arama yapılandırmasını içeren SearchConfig nesnesi.
    * `content_options`: Arşiv içi metin arama seçenekleri (isteğe bağlı).
    * `pattern`: Önceden derlenmiş içerik Regex nesnesi (isteğe bağlı).
    * `cancel_event`: İşlemi iptal etmek için kullanılan olay nesnesi.
    * `skipped_large_out`: Boyut sınırını aştığı için atlanan arşiv üyelerinin `(yol, boyut)` demetlerinin ekleneceği isteğe bağlı liste.

* **`read_zip_member_bytes(zip_path, member_name, max_bytes)`**
  * **İşlevi:** Ön izleme veya çıkarma için bir ZIP arşiv üyesinin ham baytlarını güvenli sınırla okur.
  * **Parametreler:**
    * `zip_path`: Kaynak .zip arşivinin tam yolu.
    * `member_name`: Okunacak arşiv içi dosya yolu.
    * `max_bytes`: İzin verilen maksimum okuma bayt sınırı.

* **`find_duplicates_in_paths(file_paths, cancel_check)`**
  * **İşlevi:** Verilen yerel dosya yolu listesinde DuplicateFinder hash motoruyla kopya gruplarını ve tasarruf baytını bulur.
  * **Parametreler:**
    * `file_paths`: Kopya kontrolü yapılacak yerel dosya yolları listesi.
    * `cancel_check`: İptal durumunu sorgulayan geri çağırma fonksiyonu.

* **`_collect_docx_xml_paragraphs(xml_bytes)`**
  * **İşlevi:** Word XML baytlarından (<w:p> düğümleri üzerinden) temiz paragraf metinlerini sırayla çıkarır.
  * **Parametreler:**
    * `xml_bytes`: Ayrıştırılacak `word/*.xml` içeriğinin ham bayt dizisi.

* **`extract_docx_paragraphs(source, max_xml_bytes)`**
  * **İşlevi:** Kütüphanesiz stdlib zipfile + ElementTree ile .docx gövde, tablo, üst/alt bilgi paragraflarını okur.
  * **Parametreler:**
    * `source`: Okunacak .docx dosya yolu veya bellek içi bayt akışı.
    * `max_xml_bytes`: Tek bir XML alt dosyası için okunacak azami bayt sınırı.

* **`extract_docx_text(source, max_xml_bytes)`**
  * **İşlevi:** Verilen .docx dosya yolu veya bayt içeriğinden birleştirilmiş düz metin döndürür; bozuksa None verir.
  * **Parametreler:**
    * `source`: Okunacak .docx dosya yolu veya bellek içi bayt akışı.
    * `max_xml_bytes`: Tek bir XML alt dosyası için okunacak azami bayt sınırı.





---

### [ib_src_extra_tabs.py](ib_src_extra_tabs.py)

**Modül Tanımı:** Gelişmiş Arama için 'Dosya İçi Metin & ZIP', 'Şablonlar' sekmeleri ve çoklu Disk/USB kapsam yardımcıları.

#### `SearchExtraTabsMixin` (Sınıf)

SearchFiltersPanel için içerik arama, ZIP içi tarama, şablonlar ve çoklu sürücü seçimi Mixin'i.

  * **`_init_extra_vars(self)`**
    * **İşlevi:** Dosya içi metin arama, ZIP tarama ve şablon seçimi değişkenlerini başlatır.

  * **`_build_content_zip_tab(self, tab_frame)`**
    * **İşlevi:** 'Dosya İçi Metin & ZIP' sekmesinin giriş kutularını ve seçeneklerini oluşturur.
    * **Parametreler:**
      * `tab_frame`: Sekme bileşenlerinin yerleştirileceği çerçeve.

  * **`_build_presets_tab(self, tab_frame)`**
    * **İşlevi:** 'Şablonlar' sekmesinin şablon yükleme, kaydetme ve silme arayüzünü oluşturur.
    * **Parametreler:**
      * `tab_frame`: Sekme bileşenlerinin yerleştirileceği çerçeve.

  * **`refresh_presets_dropdown(self)`**
    * **İşlevi:** Yerleşik şablonları ve DB'deki kullanıcı şablonlarını açılır kutuya doldurur.

  * **`export_filter_state(self)`**
    * **İşlevi:** Mevcut formdaki tüm arama ayarlarını şablon olarak kaydedilebilir sözlüğe dönüştürür.

  * **`apply_filter_state(self, cfg)`**
    * **İşlevi:** Verilen şablon sözlüğündeki tüm filtre değerlerini arayüz kontrollerine uygular.
    * **Parametreler:**
      * `cfg`: Arayüze yüklenecek filtre ayarları sözlüğü.

  * **`load_selected_preset(self)`**
    * **İşlevi:** Seçili şablonun ayarlarını forma yükler.

  * **`save_current_as_preset(self)`**
    * **İşlevi:** Mevcut arama ayarlarını kullanıcıdan isim alarak veritabanına şablon olarak kaydeder.

  * **`delete_selected_preset(self)`**
    * **İşlevi:** Seçili kullanıcı şablonunu veritabanından siler (yerleşik şablonlar korunur).

  * **`_fill_scope_drives(self, target_type)`**
    * **İşlevi:** MTP hariç tüm yerel DISK veya takılı USB sürücü yollarını ';' ile birleştirip klasör kutusuna yazar.
    * **Parametreler:**
      * `target_type`: Doldurulacak sürücü türü (DISK veya USB).

  * **`_attach_preset_dirty_traces(self)`**
    * **İşlevi:** Yüklü şablonun sonradan değiştirildiğini algılamak için filtre değişkenlerine izleyici bağlar.

  * **`_on_filter_value_changed(self)`**
    * **İşlevi:** Herhangi bir filtre değiştiğinde yüklü şablon artık birebir geçerli değilse yeşil vurguyu kaldırır.

  * **`_update_preset_tab_highlight(self)`**
    * **İşlevi:** Aktif şablon geçerliyken 'Şablonlar' sekme başlığını yeşil yapar; aksi durumda normal rengine döndürür.

  * **`reset_filters_to_defaults(self)`**
    * **İşlevi:** Seçili klasör yolunu koruyarak tüm arama filtrelerini açılış ayarlarına sıfırlar.

  * **`_resolve_type_group_change(self, group_key)`**
    * **İşlevi:** Tür çipi seçildiğinde çelişen uzantı maskesini veya hedef türünü otomatik düzeltip bilgi notu üretir.
    * **Parametreler:**
      * `group_key`: Seçilen dosya türü grubunun anahtar adı (`all`, `code`, `folder` vb.).


---

### [ib_src_preview_panel.py](ib_src_preview_panel.py)

**Modül Tanımı:** Gelişmiş Arama penceresi için gömülü Hızlı Ön İzleme ve Eşleşen Satır Bağlam bölmesi.

#### `SearchPreviewPanel` (Sınıf)

Seçili arama sonucunun ön izlemesini ve metin araması eşleşme satırlarını gösteren yan bölme.

  * **`__init__(self, master, on_close, on_open_editor, on_open_new_tab, **kwargs)`**
    * **İşlevi:** Ön izleme bölmesini, sürüklenebilir genişlik çubuğunu ve ortak çizim motorunu başlatır.
    * **Parametreler:**
      * `master`: Panelin yerleştirileceği üst çalışma alanı çerçevesi.
      * `on_close`: Kapatma düğmesine bağlanacak geri çağırma fonksiyonu.
      * `on_open_editor`: Editörde (veya belirli satırda) açma geri çağırma fonksiyonu.
      * `on_open_new_tab`: Yeni sekmede konuma gitme geri çağırma fonksiyonu.
      * `kwargs`: Üst CTkFrame kurucusuna iletilen ek parametreler.

  * **`_build_sash(self)`**
    * **İşlevi:** Sol kenarda panel genişliğini sürükleyerek değiştirmeyi sağlayan ayırıcı çubuğu oluşturur.

  * **`_on_sash_press(self, event)`**
    * **İşlevi:** Sürükleme başlangıç koordinatını ve genişliği kaydeder.
    * **Parametreler:**
      * `event`: Fare basma olayını taşıyan Tkinter nesnesi.

  * **`_on_sash_drag(self, event)`**
    * **İşlevi:** Fare sürüklendikçe panel genişliğini sınırlar içinde günceller.
    * **Parametreler:**
      * `event`: Fare sürükleme olayını taşıyan Tkinter nesnesi.

  * **`_on_sash_release(self, _event)`**
    * **İşlevi:** Sürükleme bittiğinde güncel görsel/metin ön izlemesini boyutlandırır.
    * **Parametreler:**
      * `_event`: Fare bırakma olayını taşıyan Tkinter nesnesi.

  * **`_build_header(self)`**
    * **İşlevi:** Üst başlık çubuğunu ve kapatma düğmesini oluşturur.

  * **`_build_body(self)`**
    * **İşlevi:** Eşleşen satırlar kutusunu ve ana içerik ön izleme alanını oluşturur.

  * **`_build_footer(self)`**
    * **İşlevi:** Alt bölümde Editörde Aç ve Yeni Sekmede Aç düğmelerini oluşturur.

  * **`apply_theme(self, theme_dict)`**
    * **İşlevi:** Panel renklerini aktif uygulama temasıyla ve ortak çizim motoruyla günceller.
    * **Parametreler:**
      * `theme_dict`: Uygulanacak tema renk paleti sözlüğü.

  * **`clear(self)`**
    * **İşlevi:** Ön izleme alanını ve aktif arka plan çizimlerini sıfırlar, yer tutucu mesajı gösterir.

  * **`schedule_update(self, item, pattern)`**
    * **İşlevi:** Seçim değiştiğinde 120 ms gecikmeyle ön izleme yenilemesi planlar.
    * **Parametreler:**
      * `item`: Ön izlemesi hazırlanacak SearchResultItem nesnesi.
      * `pattern`: Metinde vurgulanacak içerik arama deseni (isteğe bağlı).

  * **`_clear_content_wrap(self)`**
    * **İşlevi:** İçerik kutusundaki önceki widget'ları ortak motor üzerinden temizler.

  * **`_show_message(self, msg)`**
    * **İşlevi:** İçerik alanında sade bir bilgi veya uyarı mesajı gösterir.
    * **Parametreler:**
      * `msg`: Gösterilecek bilgi veya uyarı metni.

  * **`_render_matches_box(self, item)`**
    * **İşlevi:** SearchResultItem içindeki eşleşen satırları satır numarası ve sarı vurguyla listeler.
    * **Parametreler:**
      * `item`: Eşleşen satırları içeren SearchResultItem nesnesi.

  * **`_on_snippet_double_click(self, event)`**
    * **İşlevi:** Eşleşen satır kutusunda çift tıklanan satır numarasına editörü atlatır.
    * **Parametreler:**
      * `event`: Çift tıklama koordinatlarını taşıyan Tkinter olayı.

  * **`_open_selected_at_line(self, line_no)`**
    * **İşlevi:** Seçili öğeyi (varsa belirtilen satır numarasına odaklayarak) editörde açar.
    * **Parametreler:**
      * `line_no`: Açılışta atlanacak satır numarası veya None.

  * **`_render_item(self, item, pattern)`**
    * **İşlevi:** Seçili SearchResultItem öğesinin türüne göre ortak motorla görsel, Word, ZIP veya kod ön izlemesi çizer.
    * **Parametreler:**
      * `item`: Ön izlenecek SearchResultItem nesnesi.
      * `pattern`: Metinde vurgulanacak derlenmiş Regex deseni (isteğe bağlı).

  * **`_photo_ref(self)`**
    * **İşlevi:** Aktif görsel ön izlemesinin Tk PhotoImage referansını döndürür.

  * **`_docx_preview_text(self)`**
    * **İşlevi:** Zengin Word ön izlemesi için kullanılan tk.Text bileşenini döndürür.

  * **`_docx_photo_refs(self)`**
    * **İşlevi:** Zengin Word ön izlemesinde oluşturulan görsel referanslarını döndürür.

  * **`_docx_rich_renderer(self)`**
    * **İşlevi:** Aktif zengin Word çizici örneğini döndürür.

  * **`_get_effective_width(self)`**
    * **İşlevi:** Ön izleme içerik genişliği için güncel mantıksal piksel değerini döndürür.

  * **`_build_item_meta(item)`**
    * **İşlevi:** SearchResultItem nesnesinden ortak çiziciye aktarılacak meta veri sözlüğünü üretir.
    * **Parametreler:**
      * `item`: Meta verisi çıkarılacak `SearchResultItem` arama sonucu nesnesi.


---

### [ib_src_test_phase2.py](ib_src_test_phase2.py)

**Modül Tanımı:** Gelişmiş Arama Faz-2 (Grep, ZIP içi arama, Ön İzleme, Şablonlar, Çoklu Klasör, Duplicate) izole test paketi.

#### `TestContentAndZipSearch` (Sınıf)

Dosya içi metin (Grep), kodlama, ters eşleşme, ikili atlama ve .zip içi arama testleri.

  * **`test_grep_utf8_cp1254_whole_word_invert_and_binary_skip(self)`**
    * **İşlevi:** UTF-8, CP1254 Türkçe metin arama, tam kelime, ters eşleşme, boyut sınırı ve ikili dosya atlamayı doğrular.

  * **`test_zip_archive_member_and_content_search(self)`**
    * **İşlevi:** Stdlib zipfile ile .zip içindeki dosya adı/içerik aramasını ve bozuk zip korumasını doğrular.

  * **`test_content_boolean_and_or_not_parens_quotes_and_turkish_ci_in_docx_and_txt(self)`**
    * **İşlevi:** Word (.docx) ve metin dosyalarında belge geneli AND/OR/NOT, parantez, tırnaklı ifade ve Türkçe İ/i eşleşmesini doğrular.

#### `TestPresetsMultiRootPreviewAndDuplicates` (Sınıf)

Şablonlar, çoklu klasör tarama, sonuç içi duplicate analizi ve ön izleme paneli testleri.

  * **`test_multi_root_and_duplicate_grouping(self)`**
    * **İşlevi:** Çoklu ';' klasör taramasını ve DuplicateFinder tabanlı kopya dosya gruplamasını doğrular.

  * **`test_dialog_presets_multi_root_preview_and_collect(self)`**
    * **İşlevi:** Şablon kaydet/yükle/sil, F3 ön izleme bölmesi, eşleşme satırı gösterimi ve klasör yapılı toplamayı doğrular.

  * **`test_toolbar_search_button_packed_before_left_controls_and_visible(self)`**
    * **İşlevi:** Araç çubuğunda sağ eylem düğmelerinin (Ara dahil) en önce yerleştiğini ve dar pencerede kesilmediğini doğrular.

  * **`test_advanced_filter_tabs_compact_custom_bar(self)`**
    * **İşlevi:** Gelişmiş filtre sekme çubuğunun yalnızca aktif sekmeyi gösterdiğini ve kompakt kaldığını doğrular.

  * **`test_apply_search_highlight_to_editor_opens_findbar_and_jumps_to_line(self)`**
    * **İşlevi:** Arama kelimesinin Find Bar destekli ve araç çubuğu aramalı editörlerde tüm eşleşmeleri vurguladığını doğrular.

  * **`test_editor_opened_from_search_dialog_remembers_font_size(self)`**
    * **İşlevi:** Gelişmiş Arama penceresinden açılan PyEditorDialog'un kayıtlı yazı tipi boyutunu yükleyip koruduğunu doğrular.

  * **`test_results_table_persists_and_restores_column_widths(self)`**
    * **İşlevi:** Arama sonuç tablosunun kullanıcı tarafından düzenlenen sütun genişliklerini DB'ye kaydedip sonraki açılışta geri yüklediğini doğrular.

  * **`test_preview_panel_stays_visible_with_wide_saved_columns(self)`**
    * **İşlevi:** Geniş sütun genişlikleri kayıtlıyken bile F3 ön izleme bölmesinin sıkışmadan görünür kaldığını doğrular.

  * **`test_skipped_large_files_stats_and_dialog_warning(self)`**
    * **İşlevi:** Boyut sınırını aşan dosyalarda motorun sayaç tuttuğunu ve arayüzde uyarı gösterildiğini doğrular.



---

### [ib_src_content_query.py](ib_src_content_query.py)

**Modül Tanımı:** Dosya içi metin aramasında AND/OR/NOT, parantez, tırnaklı tam ifade ve Türkçe İ/i-I/ı duyarsız sorgu derleyici.

#### `_ContentTermNode` (Sınıf)

Belge metninde tek bir terimi arayan yaprak AST düğümü.

  * **`evaluate(self, text)`**
    * **İşlevi:** Belge metninde bu terimin geçip geçmediğini döndürür.
    * **Parametreler:**
      * `text`: İçinde arama yapılacak tam belge metni.

  * **`__init__(self, term, pattern)`**
    * **İşlevi:** Yaprak terim düğümünü aranan metin ve derlenmiş desenle başlatır.
    * **Parametreler:**
      * `term`: Düğümün temsil ettiği arama kelimesi veya ifadesi.
      * `pattern`: Terimi eşleştirmek için derlenmiş `re.Pattern` nesnesi.

#### `_ContentNotNode` (Sınıf)

Mantıksal NOT tekli işlem AST düğümü.

  * **`evaluate(self, text)`**
    * **İşlevi:** Alt düğüm sonucunun mantıksal değilini döndürür.
    * **Parametreler:**
      * `text`: Değerlendirilecek tam belge metni.

  * **`__init__(self, child)`**
    * **İşlevi:** Alt AST düğümünü tersleme sarmalayıcısına bağlar.
    * **Parametreler:**
      * `child`: Sonucu terslenecek alt AST düğümü.

#### `_ContentBinaryNode` (Sınıf)

Mantıksal AND / OR ikili işlem AST düğümü.

  * **`evaluate(self, text)`**
    * **İşlevi:** Sol ve sağ alt dalları AND veya OR mantığıyla değerlendirir.
    * **Parametreler:**
      * `text`: Değerlendirilecek tam belge metni.

  * **`__init__(self, op, left, right)`**
    * **İşlevi:** İkili mantıksal düğümü operatör ve sol/sağ alt dallarla başlatır.
    * **Parametreler:**
      * `op`: İkili mantıksal operatör adı (`"AND"` veya `"OR"`).
      * `left`: Sol alt AST düğümü.
      * `right`: Sağ alt AST düğümü.

#### `CompiledContentQuery` (Sınıf)

İçerik arama sorgusunu (mantıksal ifade veya Regex) temsil eden ve vurgu deseni sağlayan nesne.

  * **`evaluate_text(self, text)`**
    * **İşlevi:** Verilen tam belge metninin sorguyu karşılayıp karşılamadığını döndürür.
    * **Parametreler:**
      * `text`: Tamamı üzerinden değerlendirilecek belge metni.

  * **`finditer(self, line)`**
    * **İşlevi:** Tek satır/paragraf içinde vurgulanacak tüm pozitif eşleşme aralıklarını döndürür.
    * **Parametreler:**
      * `line`: Vurgu aralıkları bulunacak tek satır veya paragraf metni.

  * **`build_editor_search_params(self)`**
    * **İşlevi:** Editör Bul çubuğu için (arama_ifadesi, use_regex) ikilisi üretir; çoklu pozitif terimi OR regex ile birleştirir.

  * **`__init__(self, raw_query, is_boolean, use_regex, case_sensitive, whole_word, positive_terms, highlight_pattern, ast)`**
    * **İşlevi:** Derlenmiş içerik arama sorgu nesnesini başlatır.
    * **Parametreler:**
      * `raw_query`: Kullanıcının girdiği özgün içerik arama metni.
      * `is_boolean`: Sorgunun mantıksal operatör (`AND`/`OR`/`NOT`) içerip içermediği.
      * `use_regex`: Sorgunun doğrudan düzenli ifade olarak derlenip derlenmediği.
      * `case_sensitive`: Büyük/küçük harf duyarlılığı bayrağı.
      * `whole_word`: Tam kelime sınırlarıyla eşleşme bayrağı.
      * `positive_terms`: Ön izleme ve editörde vurgulanacak olumlu terimler listesi.
      * `highlight_pattern`: Vurgu için birleştirilmiş `re.Pattern` nesnesi.
      * `ast`: Belge geneli değerlendirme için ayrıştırılmış kök AST düğümü.





#### Bağımsız Fonksiyonlar

* **`_term_pattern_str(term, case_sensitive, whole_word)`**
  * **İşlevi:** Tek bir arama terimi için Türkçe İ/i ve I/ı uyumlu düzenli ifade metni üretir.
  * **Parametreler:**
    * `term`: Düzenli ifade desenine çevrilecek ham terim.
    * `case_sensitive`: Büyük/küçük harf duyarlılığı uygulanıp uygulanmayacağı.
    * `whole_word`: Kelime sınırı (`\b`) eklenip eklenmeyeceği.

* **`_build_term_regex(term, case_sensitive, whole_word)`**
  * **İşlevi:** Tek bir arama teriminden derlenmiş re.Pattern nesnesi üretir.
  * **Parametreler:**
    * `term`: Derlenecek ham arama terimi.
    * `case_sensitive`: Büyük/küçük harf duyarlılığı bayrağı.
    * `whole_word`: Tam kelime eşleşmesi bayrağı.

* **`_tokenize_content_boolean(raw_query)`**
  * **İşlevi:** İçerik arama metnini AND/OR/NOT, parantez ve tırnaklı/çok kelimeli terim jetonlarına ayırır.
  * **Parametreler:**
    * `raw_query`: Ayrıştırılacak içerik arama ifadesi.

* **`_parse_content_boolean_ast(raw_query, case_sensitive, whole_word)`**
  * **İşlevi:** İçerik sorgusunu ayrıştırıp (ast_kökü, pozitif_terimler, mantıksal_mı) döndürür.
  * **Parametreler:**
    * `raw_query`: AST'ye dönüştürülecek içerik arama metni.
    * `case_sensitive`: Terim desenlerinde büyük/küçük harf duyarlılığı bayrağı.
    * `whole_word`: Terim desenlerinde tam kelime bayrağı.

* **`validate_content_query(query, use_regex)`**
  * **İşlevi:** İçerik arama sorgusunun (Regex veya mantıksal ifade) geçerli olup olmadığını döndürür.
  * **Parametreler:**
    * `query`: Doğrulanacak içerik arama metni veya Regex deseni.
    * `use_regex`: Sorgunun düzenli ifade (Regex) olarak doğrulanıp doğrulanmayacağı.

* **`compile_content_pattern(options)`**
  * **İşlevi:** ContentSearchOptions ayarlarından mantıksal veya Regex içerik arama nesnesi (CompiledContentQuery) üretir.
  * **Parametreler:**
    * `options`: İçerik arama ayarlarını ve bayraklarını taşıyan seçenek nesnesi.


---

### [ib_mask_list_dialog.py](ib_mask_list_dialog.py)

**Modül Tanımı:** Yedekleme kuralları için çoklu dosya adı/maske listesi yönetim penceresi ve yardımcı fonksiyonları.

#### `MaskListEditorDialog` (Sınıf)

Kopyalanacak veya hariç tutulacak dosya/maske listesini satır satır yönetme penceresi.

  * **`__init__(self, parent, title, initial_mask, source_dir, default_if_empty, on_apply)`**
    * **İşlevi:** Liste düzenleme penceresini başlangıç maskesi ve kaynak klasör bilgisiyle oluşturur.
    * **Parametreler:**
      * `parent`: Modal pencerenin bağlanacağı üst pencere referansı.
      * `title`: Pencere başlık çubuğunda gösterilecek metin.
      * `initial_mask`: Düzenlenmeye başlanacak ham noktalı virgüllü/virgüllü maske metni.
      * `source_dir`: Disk varlık kontrolü ve dosya seçici için kullanılacak kaynak klasör yolu.
      * `default_if_empty`: Liste tamamen boşaltılıp uygulandığında döndürülecek varsayılan maske değeri.
      * `on_apply`: 'Uygula' tıklandığında birleştirilmiş yeni maske metniyle çağrılacak geri bildirim fonksiyonu.

  * **`_build_ui(self)`**
    * **İşlevi:** Pencerenin arama, tablo, hızlı ekleme ve aksiyon çubuğu bileşenlerini oluşturur.

  * **`_refresh_tree(self)`**
    * **İşlevi:** Arama filtresini uygulayarak listedeki satırları ve sayaç etiketini yeniler.

  * **`_on_add_entry(self)`**
    * **İşlevi:** Hızlı ekleme kutusundaki öğeleri listeye ekler ve kutuyu temizler.

  * **`add_items(self, new_items)`**
    * **İşlevi:** Verilen öğeleri büyük/küçük harf duyarsız tekillikle listeye ekler ve eklenen sayıyı döndürür.
    * **Parametreler:**
      * `new_items`: Listeye eklenecek dosya adı veya maske dizisi.

  * **`browse_and_add_files(self)`**
    * **İşlevi:** Dosya seçme penceresi açıp seçilen dosyaları (mümkünse kaynak göreli yol olarak) listeye ekler.

  * **`remove_selected_items(self)`**
    * **İşlevi:** Tabloda seçili satırlara karşılık gelen öğeleri listeden çıkarır.

  * **`sort_items(self)`**
    * **İşlevi:** Liste öğelerini büyük/küçük harf duyarsız olarak A-Z sıralar.

  * **`deduplicate_items(self)`**
    * **İşlevi:** Listedeki yinelenen öğeleri sırasını koruyarak temizler.

  * **`apply_and_close(self)`**
    * **İşlevi:** Güncel listeyi maske metnine birleştirir, geri çağrıyı tetikler ve pencereyi kapatır.


#### Bağımsız Fonksiyonlar

* **`parse_mask_items(mask_str)`**
  * **İşlevi:** Maske metnini ';' öncelikli (yoksa ',') ayırıp boşluklardan arındırılmış öğe listesi döndürür.
  * **Parametreler:**
    * `mask_str`: Öğelerine ayrılacak ham maske veya dosya listesi metni.

* **`join_mask_items(items, default_if_empty)`**
  * **İşlevi:** Öğe listesini büyük/küçük harf duyarsız yinelenenlerden arındırıp maske metnine birleştirir.
  * **Parametreler:**
    * `items`: Birleştirilecek dosya adı veya maske öğeleri listesi.
    * `default_if_empty`: Liste boş kaldığında döndürülecek varsayılan metin.

* **`format_mask_summary(mask_str, max_inline)`**
  * **İşlevi:** Kurallar tablosunda uzun dosya/maske listelerini okunaklı kısa özet biçiminde döndürür.
  * **Parametreler:**
    * `mask_str`: Tablo hücresinde gösterilecek veya özetlenecek ham maske metni.
    * `max_inline`: Özetlenmeden doğrudan metin olarak gösterilecek en fazla öğe sayısı.

* **`format_mask_btn_label(mask_str)`**
  * **İşlevi:** Maske liste yöneticisi butonunda gösterilecek dinamik etiketi döndürür.
  * **Parametreler:**
    * `mask_str`: Öğe sayısı hesaplanacak mevcut maske metni.

* **`classify_mask_item_status(item, source_dir)`**
  * **İşlevi:** Öğe türünü ve yerel kaynak klasörü geçerliyse disk üzerindeki varlık durumunu döndürür.
  * **Parametreler:**
    * `item`: Türü ve varlığı kontrol edilecek tekil dosya adı veya maske.
    * `source_dir`: Yerel diskte varlık kontrolünün yapılacağı kaynak klasör yolu.


---

### [ib_profile_selection_bridge.py](ib_profile_selection_bridge.py)

**Modül Tanımı:** Gezgin veya Gelişmiş Arama'dan seçilen dosya/klasörleri yedekleme profili kurallarına dönüştüren köprü modülü.

#### Bağımsız Fonksiyonlar

* **`_read_attr_or_key(item, key, default)`**
  * **İşlevi:** Sözlük veya SearchResultItem nesnesinden güvenli alan değeri okur.
  * **Parametreler:**
    * `item`: Alanı okunacak sözlük veya nesne.
    * `key`: Okunacak alan veya anahtar adı.
    * `default`: Alan bulunamazsa döndürülecek varsayılan değer.

* **`extract_item_records_for_profile(raw_items, app)`**
  * **İşlevi:** Ham seçim öğelerini profil kuralı üretimine uygun tekilleştirilmiş yerel/MTP kayıt listesine dönüştürür.
  * **Parametreler:**
    * `raw_items`: Gezgin tablosundan veya Gelişmiş Arama sonuçlarından gelen seçili öğeler listesi.

* **`build_folder_grouped_rules(records, target_dir)`**
  * **İşlevi:** Seçilen dosya/klasör kayıtlarını klasör bazında ayrı kurallara (Seçenek A) dönüştürür.
  * **Parametreler:**
    * `records`: `extract_item_records_for_profile` tarafından üretilen normalize edilmiş kayıt listesi.
    * `target_dir`: Üretilecek kural taslaklarına atanacak ortak hedef dizin yolu.

* **`resolve_selected_folder_for_profile(app, override_parts)`**
  * **İşlevi:** 'Klasörü Profile Ekle' için sanal arama sekmesi dahil gerçek kaynak klasör parçalarını çözer.
  * **Parametreler:**
    * `override_parts`: Doğrudan ağaç sağ tıkı gibi dışarıdan verilen açık klasör yolu parçaları listesi.

* **`open_profile_dialog_for_selected_items(app, raw_items, dialog_parent)`**
  * **İşlevi:** Seçili arama/gezgin öğelerini klasör bazında gruplayıp Profil Penceresini hazır kurallarla açar.
  * **Parametreler:**
    * `raw_items`: Profile aktarılacak seçili öğeler listesi.
    * `dialog_parent`: Uyarı ve klasör seçici diyaloglarının bağlanacağı üst pencere referansı.


---

### [ib_profile_mask_list_test.py](ib_profile_mask_list_test.py)

**Modül Tanımı:** Profil maske liste yöneticisi ve arama/gezgin seçimlerini profile ekleme test paketi.

#### `ProfileMaskListTests` (Sınıf)

Maske ayrıştırma, özetleme, klasör bazlı kural gruplama ve sanal sekme çözümlerini test eder.

  * **`test_mask_parsing_joining_and_summary_helpers(self)`**
    * **İşlevi:** Virgüllü dosya adlarını bozmadan noktalı virgül öncelikli ayrıştırma ve özetlemeyi doğrular.

  * **`test_backup_filters_and_validator_with_comma_and_bracket_filenames(self)`**
    * **İşlevi:** Yedekleme filtresi ve doğrulayıcı virgül ve köşeli parantez içeren birebir dosya adlarını desteklemelidir.

  * **`test_classify_mask_item_status_in_temp_dir(self)`**
    * **İşlevi:** Kaynak klasörde mevcut/eksik dosya ve joker maske durumlarını doğru sınıflandırmalıdır.

  * **`test_extract_records_and_build_folder_grouped_rules_option_a(self)`**
    * **İşlevi:** Farklı alt klasörlerden seçilen öğeler her klasör için ayrı kural (Seçenek A) üretmelidir.

  * **`test_resolve_selected_folder_for_profile_uses_search_feed_item_not_stale_tree(self)`**
    * **İşlevi:** Sanal arama sekmesinde 'Klasörü Profile Ekle' eski sol ağaç yerine seçili öğenin klasörünü almalıdır.

  * **`test_open_profile_dialog_for_single_and_multi_folder_selections(self)`**
    * **İşlevi:** Tek klasör seçimi form alanlarıyla, çoklu klasör seçimi ise hedef seçimi + initial_rules ile açılmalıdır.

  * **`test_mask_list_editor_dialog_crud_and_apply(self)`**
    * **İşlevi:** MaskListEditorDialog ekleme, sıralama, filtreleme, silme ve Uygula akışını doğru çalıştırmalıdır.

  * **`test_navigate_to_path_parts_expands_collapsed_ancestors_even_when_focus_is_elsewhere(self)`**
    * **İşlevi:** navigate_to_path_parts başka düğümde takılı focus() olsa bile kapalı ata klasörleri doğru açmalıdır.

  * **`test_on_file_double_click_expands_collapsed_current_node_despite_stale_focus(self)`**
    * **İşlevi:** Sağ listede klasöre çift tıkta focus() başka düğümde takılı olsa da aktif klasör açılmalıdır.

  * **`test_bookmark_click_from_search_feed_tab_opens_normal_tab_before_navigating(self)`**
    * **İşlevi:** Sanal arama sekmesindeyken yer imine tıklanırsa önce normal sekme açılıp ardından konuma gidilmelidir.

  * **`test_ctrl_f_focuses_file_filter_entry_and_ignores_shift_modifier(self)`**
    * **İşlevi:** Ctrl+F dosya filtre kutusuna odaklanıp seçmeli, Shift tuşu basılıyken Ctrl+Shift+F akışını engellememelidir.

  * **`test_entry_placeholder_var_keeps_placeholder_visible_and_syncs_value(self)`**
    * **İşlevi:** EntryPlaceholderVar kullanıldığında placeholder_text aktif kalmalı ve get/set çağrıları senkron çalışmalıdır.


---

### [ib_rich_clipboard.py](ib_rich_clipboard.py)

**Modül Tanımı:** Markdown Önizleyici ve Python Editör için Word / Yazdırma (Açık Sayfa) uyumlu CF_HTML pano dışa aktarım motoru.

#### Bağımsız Fonksiyonlar

* **`build_cf_html_bytes(fragment_html)`**
  * **İşlevi:** HTML parçasını Windows CF_HTML başlığındaki UTF-8 bayt ofsetleriyle paketler.
  * **Parametreler:**
    * `fragment_html`: StartFragment ile EndFragment işaretleri arasına sarılacak HTML gövde parçası.

* **`copy_rich_html_to_clipboard(fragment_html, plain_text, tk_widget)`**
  * **İşlevi:** Windows panosuna aynı anda CF_HTML (Word/HTML) ve CF_UNICODETEXT (düz metin) yazar.
  * **Parametreler:**
    * `fragment_html`: CF_HTML biçiminde panoya yazılacak inline stilli HTML parçası.
    * `plain_text`: Düz metin yapıştırma hedefleri için CF_UNICODETEXT olarak yazılacak metin.
    * `tk_widget`: Windows panosu başarısız olursa düz metin yedeği için kullanılacak Tkinter bileşeni.

* **`_local_path_to_file_uri(path_str)`**
  * **İşlevi:** Yerel dosya yolunu Word'ün gömebileceği geçerli bir file:/// URI'sine dönüştürür.
  * **Parametreler:**
    * `path_str`: URI biçimine çevrilecek yerel dosya yolu veya mevcut URL.

* **`_render_python_runs_html(tb, start_idx, end_idx, font_size)`**
  * **İşlevi:** Tkinter Text içindeki Python kod aralığını Light+ inline span HTML ve düz metne çevirir.
  * **Parametreler:**
    * `tb`: Sözdizimi etiketlerini taşıyan yerel `tk.Text` bileşeni.
    * `start_idx`: Dönüşümün başlayacağı Tkinter metin indeksi.
    * `end_idx`: Dönüşümün biteceği Tkinter metin indeksi.
    * `font_size`: Kaynak aralıktaki geçerli yazı tipi punto boyutu.

* **`build_python_selection_rich_html(text_widget, font_size, use_selection)`**
  * **İşlevi:** Python editöründeki seçili kodu (yoksa tüm dosyayı) beyaz sayfa Light+ uyumlu HTML'e çevirir.
  * **Parametreler:**
    * `text_widget`: `PyEditorDialog` içindeki kod `CTkTextbox` / `tk.Text` bileşeni.
    * `font_size`: `<pre>` kapsayıcısında kullanılacak Consolas yazı tipi boyutu (pt).
    * `use_selection`: Aktif fare/klavye seçimi varsa yalnızca seçimi dönüştürüp dönüştürmeyeceğini belirler.

* **`_render_table_meta_to_light_html(meta, base_size)`**
  * **İşlevi:** _md_export_meta içindeki tablo sözlüğünü Word uyumlu açık tema HTML tablosuna çevirir.
  * **Parametreler:**
    * `meta`: Tablo başlığı (`header`) ve satır (`rows`) dizilerini içeren meta sözlüğü.
    * `base_size`: Tablo hücre metinleri için temel yazı tipi boyutu.

* **`_render_gallery_meta_to_light_html(meta, base_size)`**
  * **İşlevi:** _md_export_meta içindeki yan yana görsel satırını Word uyumlu HTML tablosuna çevirir.
  * **Parametreler:**
    * `meta`: Görsel yolu, altyazı ve genişlik üçlülerinden oluşan hücre listesini içeren meta sözlüğü.
    * `base_size`: Görsel altyazıları için temel yazı tipi boyutu.

* **`_format_md_span_html(tb, raw_text, tags, base_size)`**
  * **İşlevi:** Tek bir Markdown metin parçasını aktif Tkinter etiketlerine göre açık sayfa HTML span'ına çevirir.
  * **Parametreler:**
    * `tb`: Etiket stillerini ve bağlantı meta sözlüğünü tutan `tk.Text` bileşeni.
    * `raw_text`: Biçimlendirilecek tekil metin parçası.
    * `tags`: O metin parçası üzerinde aktif olan Tkinter etiket kümesi.
    * `base_size`: Satır içi kod ve stiller için temel punto boyutu.

* **`_wrap_md_line_block(tb, line_tags, inner_html, plain_line, base_size)`**
  * **İşlevi:** Tek bir Markdown satırının blok düzeyindeki HTML etiketini (<h1..6>, <blockquote>, <hr>, <p>) üretir.
  * **Parametreler:**
    * `tb`: Uyarı kutusu tür meta verilerini (`_md_alert_meta`) tutan `tk.Text` bileşeni.
    * `line_tags`: İlgili satırda görülen tüm Tkinter etiketlerinin kümesi.
    * `inner_html`: Satır içi biçimlendirilmiş HTML içeriği.
    * `plain_line`: Satırın boş olup olmadığını belirleyen ham metin içeriği.
    * `base_size`: Başlık ve paragraf boyutları için temel punto değeri.

* **`build_markdown_preview_rich_html(text_widget, base_size, use_selection)`**
  * **İşlevi:** Biçimli Markdown görünümündeki seçimi (yoksa tüm belgeyi) Word uyumlu açık sayfa HTML'e çevirir.
  * **Parametreler:**
    * `text_widget`: Biçimli Markdown çizilmiş `CTkTextbox` / `tk.Text` bileşeni.
    * `base_size`: Belgenin geçerli taban yazı tipi boyutu (pt).
    * `use_selection`: Seçim varsa yalnızca seçili bölümü dışa aktarıp aktarmayacağını belirler.

* **`_adapt_color_for_white_bg(color_str, tk_widget)`**
  * **İşlevi:** Verilen rengi beyaz Word sayfasında okunaklı hale getirir; renkli tonları koruyarak koyulaştırır.
  * **Parametreler:**
    * `color_str`: Uyarlanacak hex (`#RGB` / `#RRGGBB`) veya Tk renk adı dizgisi.
    * `tk_widget`: İsimli renkleri RGB değerine çözümlemek için kullanılan opsiyonel Tkinter bileşeni.


---

### [ib_rich_clipboard_test.py](ib_rich_clipboard_test.py)

**Modül Tanımı:** Word / Yazdırma (Açık Sayfa) CF_HTML pano dışa aktarımı için izole regresyon test paketi.

#### `RichClipboardTests` (Sınıf)

CF_HTML bayt ofsetleri, Light+ Python kodu ve Biçimli Markdown Word çıktısını doğrular.

  * **`test_cf_html_header_byte_offsets_with_turkish_and_emoji(self)`**
    * **İşlevi:** UTF-8 çok baytlı Türkçe karakter ve emojilerde CF_HTML bayt ofsetleri birebir dilimi göstermelidir.

  * **`test_python_selection_and_full_rich_html_light_palette(self)`**
    * **İşlevi:** Python editöründen tam veya kısmi seçim açık sayfa Light+ renkleri ve font boyutuyla HTML üretmelidir.

  * **`test_markdown_preview_rich_html_partial_and_full_with_table_image_code(self)`**
    * **İşlevi:** Biçimli MD önizlemesi başlık, tablo, callout, yerel görsel ve Python bloğunu Word HTML olarak üretmelidir.

  * **`test_copy_rich_html_to_clipboard_writes_cf_html_and_unicode_via_mock(self)`**
    * **İşlevi:** copy_rich_html_to_clipboard win32clipboard panosuna hem HTML Format hem CF_UNICODETEXT yazmalıdır.

  * **`test_adapt_color_for_white_bg_preserves_yellow_green_and_darkens_white(self)`**
    * **İşlevi:** Parlak renkler (sarı/yeşil/isimli) tonunu koruyarak beyaz kağıda koyulaştırılmalı, beyaz koyu mürekkebe dönmelidir.


---

### [ib_test_properties_files.py](ib_test_properties_files.py)

**Modül Tanımı:** Gelişmiş Arama ve FolderPropertiesDialog tekil dosya boyut/tarih/tür çözümleme testleri.

#### `_DummySearchActionsHost` (Sınıf)

SearchActionsMixin.action_show_properties metodunu izole test etmek için sahte pencere.

  * **`__init__(self, items)`**
    * **İşlevi:** Sahte sonuç paneli ve uygulama referansıyla host örneğini başlatır.
    * **Parametreler:**
      * `items`: Sahte sonuç panelinin döndüreceği seçili `SearchResultItem` öğe listesi.

#### `TestPropertiesDialogFiles` (Sınıf)

Gelişmiş Arama'dan açılan Özellikler penceresinin tekil dosya metriklerini doğrulayan testler.

  * **`test_search_action_show_properties_passes_full_file_metadata_and_scans_accurately(self)`**
    * **İşlevi:** 5 dosyadan 3'ü 0 byte iken sadece 3 dosyanın 0 B sayıldığını ve toplam boyut/tarih/türün doğru hesaplandığını doğrular.

  * **`test_scan_worker_reads_local_stat_even_when_item_dict_lacks_size_and_date(self)`**
    * **İşlevi:** Sözlükte size/date/type yoksa bile yerel diskteki gerçek boyut, tarih ve uzantı türünün okunduğunu doğrular.

  * **`test_resolve_file_metadata_multi_dir_and_turkish_date_fallback(self)`**
    * **İşlevi:** Farklı klasörlerden seçilen tüm dosyaların aktarıldığını ve diskte olmayan öğede boyut/tarih fallback'inin çalıştığını doğrular.

  * **`test_duplicate_scan_supports_selected_local_files_and_mixed_selection(self)`**
    * **İşlevi:** Seçili tekil yerel dosyaların ve karma klasör+dosya seçimlerinin çift dosya taramasında çalıştığını doğrular.

  * **`test_start_duplicate_scan_handles_empty_and_single_file_roots(self)`**
    * **İşlevi:** Yerel kök yokken veya tek dosya seçiliyken tarama başlatılmayıp bilgilendirici mesaj yazıldığını doğrular.


#### Bağımsız Fonksiyonlar

* **`_run_worker_in_memory(selected_items, base_local_path)`**
  * **İşlevi:** Pencere oluşturmadan FolderPropertiesDialog._scan_worker metodunu izole çalıştırır.
  * **Parametreler:**
    * `selected_items`: Özellikler tarama işçisine verilecek seçili dosya/klasör öğe sözlükleri listesi.
    * `base_local_path`: Yerel öğeler için temel klasör yolu.



---

### [ib_test_type_sort.py](ib_test_type_sort.py)

**Modül Tanımı:** Ortak Tür -> Uzantı -> A-Z Ad sıralama algoritması ve Gelişmiş Arama sonuç tablosu testleri.

#### `TestSharedTypeSorting` (Sınıf)

Ortak tür/uzantı/harf sıralaması ve SearchResultsPanel entegrasyonu testleri.

  * **`test_shared_sort_items_by_type_and_extension_asc_and_desc(self)`**
    * **İşlevi:** Ortak sıralama fonksiyonunun artan ve azalan yönde tür -> uzantı -> A-Z ad sırasını koruduğunu doğrular.

  * **`test_search_results_panel_sorts_type_by_extension_and_az_name(self)`**
    * **İşlevi:** Gelişmiş Arama sonuç tablosunda Tür başlığına tıklanınca uzantıların gruplanıp A-Z sıralandığını doğrular.


---

### [ib_test_feed_preview.py](ib_test_feed_preview.py)

**Modül Tanımı:** Sanal arama sekmesi (Feed to Listbox) öğeleri için ana pencere Hızlı Ön İzleme testleri.

#### `TestSearchFeedPreview` (Sınıf)

Listeye Aktar ile aktarılan dosyaların PreviewPane içinde doğru açıldığını doğrulayan testler.

  * **`test_preview_pane_resolves_search_feed_item_full_path_even_with_empty_folder_context(self)`**
    * **İşlevi:** current_folder_object=None ve current_folder_parts=[] iken full_path üzerinden ön izlemenin çalıştığını doğrular.

  * **`test_preview_pane_search_feed_item_does_not_fallback_to_mtp_when_mtp_device_active(self)`**
    * **İşlevi:** Ana pencerede MTP cihazı seçiliyken bile sanal arama öğesinin MTP indirme akışına düşmediğini doğrular.


#### Bağımsız Fonksiyonlar

* **`_collect_textbox_texts(widget)`**
  * **İşlevi:** Ön izleme içerik çerçevesi altındaki tüm CTkTextbox metinlerini toplar.
  * **Parametreler:**
    * `widget`: İçindeki `CTkTextbox` bileşenlerinin taranacağı üst Tkinter/CustomTkinter kapsayıcı widget'ı.


---

### [ib_src_test_conflicts.py](ib_src_test_conflicts.py)

**Modül Tanımı:** Maske, dosya türü çipi ve hedef türü arasındaki çelişki önleme mekanizmasının izole test paketi.

#### `TestMaskTypeConflictPrevention` (Sınıf)

Maske-tür çelişkisi algılama, çip otomatik düzeltme ve arama öncesi onay akışı testleri.

  * **`test_detect_mask_type_conflict_cases(self)`**
    * **İşlevi:** Çelişen uzantı/hedef kombinasyonlarını yakalayıp isim tabanlı ve uyumlu maskelere izin verdiğini doğrular.

  * **`test_chip_selection_auto_resets_conflicting_mask_and_preserves_name_mask(self)`**
    * **İşlevi:** Tür çipi seçildiğinde çelişen uzantı maskesinin sıfırlandığını, isim/uyumlu maskenin korunduğunu doğrular.

  * **`test_pre_search_conflict_dialog_yes_no_cancel(self)`**
    * **İşlevi:** Sonradan oluşturulan çelişkide arama öncesi Evet/Hayır/İptal seçeneklerinin doğru işlediğini doğrular.

  * **`test_adapt_mask_for_type_group_preserves_name_parts(self)`**
    * **İşlevi:** Karma maskelerde çelişen uzantı uyarlanırken isim kısmının ve NOT dışlamalarının korunduğunu doğrular.

  * **`test_tk_bgerror_filter_ignores_benign_and_preserves_real_errors(self)`**
    * **İşlevi:** Seçici bgerror filtresinin zararsız CTk after gürültüsünü bastırıp gerçek hataları stderr'a yazmaya devam ettiğini doğrular.



---

### [ib_test_ui_actions.py](ib_test_ui_actions.py)

**Modül Tanımı:** ib_ui_actions iletişim kutuları için izole regresyon testleri.

#### `TestUiActionsDialogs` (Sınıf)

MobileExplorerActionsMixin iletişim kutusu yardımcıları için izole regresyon test sınıfı.

  * **`test_show_about_dialog_uses_app_name_once_with_version(self)`**
    * **İşlevi:** Program Hakkında penceresinin NameError vermeden APP_NAME ve sürüm bilgisini tekil gösterdiğini doğrular.

  * **`test_window_maximize_and_py_editor_destroy_cancel_pending_after_timers(self)`**
    * **İşlevi:** `PyEditorDialog.destroy()` ve pencere büyütme zamanlayıcılarının pencere kapatıldıktan sonra gerçek Tcl/Tk `bgerror` hatası üretmeden iptal edildiğini doğrular.


---

### [ib_docx_parser.py](ib_docx_parser.py)

**Modül Tanımı:** Kütüphanesiz (stdlib zipfile + ElementTree) yapısal Word (.docx) OOXML ayrıştırıcısı.

#### `DocxBlock` (Sınıf)

Word belgesi içindeki tek bir yapısal metin bloğunu (başlık, paragraf, tablo satırı vb.) temsil eder.

#### `DocxMediaItem` (Sınıf)

Word belgesi içine gömülü tek bir medya dosyasının kimlik ve SHA-256 bilgisini taşır.

#### `DocxMetadata` (Sınıf)

Word belgesinin yazar, başlık, kelime/paragraf/tablo sayıları, sayfa kutusu ölçüleri ve revizyon özetini tutar.

#### `DocxDocument` (Sınıf)

Ayrıştırılmış Word (.docx) belgesinin bloklarını, medya listesini, meta verisini ve varsa hatasını taşır.

#### Bağımsız Fonksiyonlar

* **`_local_tag(tag)`**
  * **İşlevi:** XML etiketinden ad alanı (namespace) önekini temizleyerek kısa etiket adını döndürür.
  * **Parametreler:**
    * `tag`: Temizlenecek tam XML etiket adı.

* **`is_encrypted_ole_docx(source)`**
  * **İşlevi:** Dosya yolu veya bayt başlığında OLE2 şifreli/eski Word imzası bulunup bulunmadığını kontrol eder.
  * **Parametreler:**
    * `source`: Kontrol edilecek dosya yolu veya ham bayt dizisi.

* **`_detect_heading_level(style_val)`**
  * **İşlevi:** Paragraf stil adından (Heading1, Title, Baslik2 vb.) 1-6 arası başlık düzeyini algılar.
  * **Parametreler:**
    * `style_val`: XML stil öznitelik metni.

* **`_read_attr(elem, attr_local)`**
  * **İşlevi:** Namespace bağımsız olarak XML öğesinden belirtilen niteliğin değerini okur.
  * **Parametreler:**
    * `elem`: Niteliği okunacak XML düğümü.
    * `attr_local`: Aranacak yerel nitelik adı.

* **`_extract_paragraph_info(p_elem)`**
  * **İşlevi:** Paragraftan temiz metin, stil özeti, başlık düzeyi ve tracked-change durumunu çıkarır.
  * **Parametreler:**
    * `p_elem`: İşlenecek `<w:p>` paragraf XML öğesi.

* **`_iter_body_container_children(container)`**
  * **İşlevi:** Belge gövdesi ve içerik denetimleri (<w:sdt>) altındaki paragraf ve tabloları sırayla üretir.
  * **Parametreler:**
    * `container`: Üzerinde gezinilecek kapsayıcı XML düğümü.

* **`_extract_table_rows(tbl_elem, table_index)`**
  * **İşlevi:** Tek bir Word tablosundaki satırları hücre ayıracı (' | ') ile DocxBlock listesine çevirir.
  * **Parametreler:**
    * `tbl_elem`: İşlenecek `<w:tbl>` tablo XML düğümü.
    * `table_index`: Belgedeki sıra tablo numarası.

* **`_parse_body_blocks(xml_bytes)`**
  * **İşlevi:** Ana document.xml içeriğinden başlık, paragraf, liste ve tablo satır bloklarını sırayla çıkarır.
  * **Parametreler:**
    * `xml_bytes`: Ham `word/document.xml` bayt içeriği.

* **`_parse_aux_xml_blocks(xml_bytes, kind, section_label)`**
  * **İşlevi:** Üstbilgi, altbilgi, dipnot, sonnot veya yorum XML parçasından okunabilir bloklar üretir.
  * **Parametreler:**
    * `xml_bytes`: Yardımcı OOXML parçasının ham bayt içeriği.
    * `kind`: Üretilecek blok türü (`header`, `footer`, `footnote`, `comment`).
    * `section_label`: Kullanıcıya gösterilecek bölüm etiketi.

* **`_read_zip_member_limited(zf, name, max_bytes)`**
  * **İşlevi:** ZIP üyesini boyut sınırını aşmadan güvenli biçimde okur; büyükse None döndürür.
  * **Parametreler:**
    * `zf`: Açık `ZipFile` arşivi örneği.
    * `name`: Okunacak arşiv üyesi yolu.
    * `max_bytes`: İzin verilen maksimum bayt sınırı.

* **`_parse_metadata(zf, names, blocks, table_count, media_items, has_tracked_changes)`**
  * **İşlevi:** Belgenin docProps/core.xml ve docProps/app.xml dosyalarından meta verileri okur.
  * **Parametreler:**
    * `zf`: Açık `ZipFile` arşivi örneği.
    * `names`: Arşivdeki tüm dosya yolları kümesi.
    * `blocks`: Belgeden çıkarılan yapısal blok listesi.
    * `table_count`: Belgedeki toplam tablo sayısı.
    * `media_items`: Çıkarılan gömülü medya öğeleri listesi.
    * `has_tracked_changes`: Belgede tracked-change revizyon düğümü bulunup bulunmadığı.

* **`_extract_media_items(zf, names)`**
  * **İşlevi:** Word belgesi içindeki word/media/* gömülü görsellerini SHA-256 özetleriyle toplar.
  * **Parametreler:**
    * `zf`: Açık `ZipFile` arşivi örneği.
    * `names`: Arşivdeki tüm dosya yolları kümesi.

* **`read_docx_media_bytes(source, media_path, max_bytes)`**
  * **İşlevi:** Verilen .docx kaynağı içinden belirtilen word/media/... dosyasının ham baytlarını döndürür.
  * **Parametreler:**
    * `source`: Word belge yolu veya ham bayt dizisi.
    * `media_path`: Arşiv içindeki medya dosya yolu.
    * `max_bytes`: Okunacak maksimum bayt sınırı.

* **`parse_docx_document(source, include_media, max_file_bytes, max_xml_bytes)`**
  * **İşlevi:** Verilen .docx dosya yolunu veya bayt içeriğini yapısal bloklar, medya ve meta veriler halinde ayrıştırır.
  * **Parametreler:**
    * `source`: Ayrıştırılacak `.docx` dosya yolu veya ham bayt içeriği.
    * `include_media`: Gömülü medya SHA-256 taramasının yapılıp yapılmayacağı.
    * `max_file_bytes`: İşlenecek maksimum `.docx` dosya boyutu (bayt).
    * `max_xml_bytes`: Tek bir XML parçası için maksimum bayt sınırı.






---

### [ib_docx_diff.py](ib_docx_diff.py)

**Modül Tanımı:** İki Word (.docx) sürümü için yapısal blok, kelime içi ve medya tabanlı fark motoru.

#### `DocxDiffRow` (Sınıf)

Karşılaştırma sonucunda tek bir eşleşmiş, eklenmiş, silinmiş veya değişmiş blok satırını temsil eder.

#### `DocxMediaDiffItem` (Sınıf)

İki Word belgesi arasındaki tek bir gömülü görsel/medya fark kaydını taşır.

#### `DocxDiffResult` (Sınıf)

İki Word (.docx) sürümü arasındaki tüm yapısal, kelime ve medya fark özetini taşır.

#### Bağımsız Fonksiyonlar

* **`_merge_spans(spans)`**
  * **İşlevi:** Bitişik veya çakışan karakter aralıklarını tek bir temiz aralık listesinde birleştirir.
  * **Parametreler:**
    * `spans`: Birleştirilecek `(start, end)` karakter aralığı listesi.

* **`compute_word_level_spans(old_text, new_text)`**
  * **İşlevi:** İki metin arasında yalnızca değişen/eklenen/silinen kelimelerin karakter aralıklarını döndürür.
  * **Parametreler:**
    * `old_text`: Eski sürüm blok metni.
    * `new_text`: Yeni sürüm blok metni.

* **`compute_media_diff(old_media, new_media)`**
  * **İşlevi:** İki Word belgesindeki gömülü görselleri önce SHA-256 içerik özetiyle, kalanları dosya adıyla eşleştirir.
  * **Parametreler:**
    * `old_media`: Eski sürümden çıkarılan `DocxMediaItem` listesi.
    * `new_media`: Yeni sürümden çıkarılan `DocxMediaItem` listesi.

* **`_single_side_docx_diff(doc, is_old)`**
  * **İşlevi:** Yalnızca tek taraflı (yeni eklenmiş veya eski sürümü kayıp) Word belgesi için diff sonucu üretir.
  * **Parametreler:**
    * `doc`: Ayrıştırılmış `DocxDocument` nesnesi.
    * `is_old`: Belgenin eski tarafa ait olup olmadığı.

* **`compute_docx_diff(old_path, new_path, include_media)`**
  * **İşlevi:** İki Word (.docx) dosyasını yapısal blok, kelime içi değişim ve gömülü medya bazında karşılaştırır.
  * **Parametreler:**
    * `old_path`: Eski sürüm `.docx` dosya yolu.
    * `new_path`: Güncel sürüm `.docx` dosya yolu.
    * `include_media`: Gömülü görsel farklarının hesaplanıp hesaplanmayacağı.

* **`format_docx_diff_summary_text(diff_res)`**
  * **İşlevi:** Analiz ve Geri Dön tablolarında gösterilecek kısa Türkçe Word fark özetini biçimlendirir.
  * **Parametreler:**
    * `diff_res`: Özet metnine dönüştürülecek `DocxDiffResult` sonucu.

* **`compute_docx_diff_summary(source_path, backup_path, max_bytes)`**
  * **İşlevi:** İki Word (.docx) dosyası arasındaki özet fark metnini tablolarda gösterilmek üzere hesaplar.
  * **Parametreler:**
    * `source_path`: Yeni/canlı Word dosya yolu.
    * `backup_path`: Eski/yedek Word dosya yolu.
    * `max_bytes`: Özet hesabı için izin verilen maksimum dosya boyutu.





---

### [ib_version_diff_docx.py](ib_version_diff_docx.py)

**Modül Tanımı:** Word (.docx) sürümleri için yan yana, kelime bazlı, birleşik ve gömülü görsel karşılaştırma Mixin'i.

#### `VersionDiffDocxMixin` (Sınıf)

VersionDiffPreviewDialog penceresine yapısal Word (.docx) fark ve görsel karşılaştırma ekleyen Mixin.

  * **`_build_docx_diff_view(self)`**
    * **İşlevi:** Word (.docx) belgeleri için meta özet, kelime içi vurgulu fark ve görsel sekmesini oluşturur.

  * **`_format_docx_header_stats(self)`**
    * **İşlevi:** Word karşılaştırma üst çubuğu için okunaklı özet istatistik metni ve rengini döndürür.

  * **`_build_docx_meta_strip(self)`**
    * **İşlevi:** Yazar, kelime, paragraf, tablo ve medya sayılarıyla HTML/Word dışa aktarma düğmelerini yerleştirir.

  * **`_on_docx_mode_switch(self, choice)`**
    * **İşlevi:** Word karşılaştırma sekmeleri (Yan Yana / Birleşik / Görseller) arasında geçiş yapar.
    * **Parametreler:**
      * `choice`: Seçilen görünüm sekmesi adı.
    * **İşlevi:** 'Sadece Değişenler' filtresi açılıp kapandığında aktif görünümü yeniler.

  * **`_on_docx_filter_toggled(self)`**
    * **İşlevi:** 'Sadece Değişenler' filtresi açılıp kapandığında aktif görünümü yeniler.

  * **`_on_docx_font_size_changed(self, choice)`**
    * **İşlevi:** Yazı boyutu değiştiğinde tercihi veritabanına kaydeder ve Word diff görünümünü günceller.
    * **Parametreler:**
      * `choice`: Seçilen yeni yazı tipi boyutu.

  * **`_render_docx_active_view(self)`**
    * **İşlevi:** Seçili Word görünüm moduna göre diff container içeriğini yeniden çizer.

  * **`_jump_to_docx_change(self, step)`**
    * **İşlevi:** Yan yana Word karşılaştırmasında mark noktaları üzerinden önceki/sonraki değişikliğe atlar.
    * **Parametreler:**
      * `step`: Atlama yönü (`-1` önceki, `+1` sonraki).

  * **`_render_docx_side_by_side(self)`**
    * **İşlevi:** Word belgelerini beyaz kağıt üzerinde gerçek renk, kutu ve kelime farklarıyla yan yana çizer.

  * **`_render_docx_unified(self)`**
    * **İşlevi:** Word sürüm farklarını beyaz kağıt tek akışlı (Birleşik) görünümde kelime içi vurgularla çizer.

  * **`_load_docx_thumb_photo(self, docx_path, media_path, max_w, max_h)`**
    * **İşlevi:** Word arşivi içindeki gömülü görseli Pillow ile ölçekleyip PhotoImage nesnesi döndürür.
    * **Parametreler:**
      * `docx_path`: Görseli içeren `.docx` dosya yolu.
      * `media_path`: Arşiv içindeki görsel yolu.
      * `max_w`: Maksimum ön izleme genişliği (piksel).
      * `max_h`: Maksimum ön izleme yüksekliği (piksel).

  * **`_render_docx_media_tab(self)`**
    * **İşlevi:** Word belgesindeki eklenen, silinen, değişen ve korunan gömülü görselleri kartlar halinde listeler.

  * **`_open_docx_html_report(self)`**
    * **İşlevi:** Geçerli Word fark sonucunu çevrimdışı HTML raporu olarak dışa aktarır ve tarayıcıda açar.

  * **`_open_docx_in_ms_word(self)`**
    * **İşlevi:** Eski ve güncel Word dosyalarını arka planda Microsoft Word Track Changes görünümünde karşılaştırır.

  * **`_build_legacy_doc_diff_view(self)`**
    * **İşlevi:** Eski ikili Word (.doc) biçimi için bilgi banner'ı, isteğe bağlı Word COM butonu ve öznitelik farkı çizer.

  * **`_cancel_pending_docx_diff(self, event)`**
    * **İşlevi:** Pencere kapatıldığında bekleyen arka plan Word fark hesaplamasını geçersiz kılar.
    * **Parametreler:**
      * `event`: Tk `<Destroy>` olay nesnesi (doğrudan çağrıda `None`).

  * **`_render_docx_loading_placeholder(self, old_path, new_path)`**
    * **İşlevi:** Büyük Word belgeleri arka planda çözümlenirken arayüzü kilitlemeyen yükleme göstergesi çizer.
    * **Parametreler:**
      * `old_path`: Karşılaştırılacak eski `.docx` dosyasının yolu.
      * `new_path`: Karşılaştırılacak güncel `.docx` dosyasının yolu.

  * **`_finish_docx_diff_build(self, diff_res, req_id)`**
    * **İşlevi:** Arka plan veya senkron Word fark sonucu hazır olduğunda karşılaştırma arayüzünü kurar.
    * **Parametreler:**
      * `diff_res`: `compute_docx_rich_diff` tarafından üretilen fark sonucu nesnesi.
      * `req_id`: Geç kalınmış arka plan yanıtlarını elemek için kullanılan istek kimliği.

  * **`_on_docx_zoom_step(self, step)`**
    * **İşlevi:** Ctrl+Scroll veya Ctrl+/-/0 ile yazı boyutunu güncelleyip ComboBox ve veritabanıyla senkronlar.
    * **Parametreler:**
      * `step`: Yakınlaştırma yönü (`+1` büyüt, `-1` küçült, `0` varsayılan `10` pt).

  * **`_on_docx_bw_toggled(self)`**
    * **İşlevi:** 'S/B Metin' modunu açıp kapatarak belge metin renklerini siyah-beyaza çevirir.

#### Bağımsız Fonksiyonlar

* **`_should_use_async_docx_diff(old_path, new_path)`**
  * **İşlevi:** Word dosyalarından biri 2 MB sınırını aşıyorsa arka plan fark hesabını etkinleştirir.
  * **Parametreler:**
    * `old_path`: Eski `.docx` dosyasının disk yolu.
    * `new_path`: Güncel `.docx` dosyasının disk yolu.



---

### [ib_test_docx_diff.py](ib_test_docx_diff.py)

**Modül Tanımı:** Word (.docx) yapısal ayrıştırıcı, kelime bazlı diff, medya farkı ve arayüz entegrasyonu için izole test paketi.

#### `TestDocxParserAndDiff` (Sınıf)

Word (.docx) yapısal ayrıştırıcı ve kelime/tablo/medya diff birim testleri.

  * **`test_parse_docx_structure_tables_media_metadata_and_tracked_changes(self)`**
    * **İşlevi:** Başlık, tablo, üst/alt bilgi, dipnot, yorum, tracked changes filtresi ve medya SHA-256 çıkarımını doğrular.

  * **`test_parse_docx_encrypted_ole_and_corrupted_files(self)`**
    * **İşlevi:** OLE2 şifreli, bozuk ZIP, eksik XML ve bulunamayan dosyaların hata vermeden raporlandığını doğrular.

  * **`test_word_level_spans_turkish_text(self)`**
    * **İşlevi:** Uzun Türkçe cümlede yalnızca değişen kelimelerin karakter aralıklarının işaretlendiğini doğrular.

  * **`test_media_diff_sha256_avoids_renumbering_false_positive(self)`**
    * **İşlevi:** Başa yeni görsel eklenip eskisi image2.png olarak kaydığında SHA-256 eşleşmesinin korunduğunu doğrular.

  * **`test_compute_docx_diff_and_summary_text(self)`**
    * **İşlevi:** Paragraf, tablo, görsel fark özetini, aynı içerik durumunu ve compute_file_diff_summary yönlendirmesini test eder.

#### `TestDocxDiffUI` (Sınıf)

Word sürüm karşılaştırma penceresi ve Güncellenen Dosyalar UI entegrasyonu testleri.

  * **`test_version_diff_dialog_and_analysis_dialog_docx_ui(self)`**
    * **İşlevi:** VersionDiffPreviewDialog'da .docx görünümleri ve AnalysisCategoryDialog arka plan özeti test edilir.



#### Bağımsız Fonksiyonlar

* **`_make_png_bytes(color_rgb)`**
  * **İşlevi:** Testlerde gerçek görsel baytı üretmek için 12x12 tek renkli PNG baytı oluşturur.
  * **Parametreler:**
    * `color_rgb`: Üretilecek PNG görselinin `(R, G, B)` renk demeti.

* **`_create_test_docx(path, headings, paragraphs, tables, headers, footers, footnotes, comments, tracked_del_text, tracked_ins_text, media_files, author, last_modified_by)`**
  * **İşlevi:** Geçici dizinde gerçek OOXML yapısına sahip bir .docx dosyası oluşturur.
  * **Parametreler:**
    * `path`: Oluşturulacak `.docx` dosyasının hedef yolu.
    * `headings`: `(seviye, metin)` demetlerinden oluşan başlık listesi.
    * `paragraphs`: Düz paragraf metinleri listesi.
    * `tables`: Satır ve hücre matrislerinden oluşan tablo listesi.
    * `headers`: Üstbilgi metinleri listesi.
    * `footers`: Altbilgi metinleri listesi.
    * `footnotes`: Dipnot metinleri listesi.
    * `comments`: `(yazar, yorum)` ikililerinden oluşan yorum listesi.
    * `tracked_del_text`: `<w:del>` revizyon düğümünde saklanacak silinmiş metin.
    * `tracked_ins_text`: `<w:ins>` revizyon düğümünde saklanacak eklenmiş metin.
    * `media_files`: `{dosya_adi: bayt}` biçiminde gömülü medya sözlüğü.
    * `author`: Belge yazarı meta verisi.
    * `last_modified_by`: Belgeyi son düzenleyen kullanıcı adı.


---

### [ib_docx_viewer_dialog.py](ib_docx_viewer_dialog.py)

**Modül Tanımı:** Word (.docx) belgeleri için salt-okunur tam ekran okuyucu, İçindekiler ağacı ve paylaşımlı ön izleme çizici.

#### `DocxViewerDialog` (Sınıf)

Word (.docx) dosyaları için İçindekiler ağacı, arama ve görselli tam ekran salt-okunur okuyucu.

  * **`_build_ui(self)`**
    * **İşlevi:** Üst araç çubuğu, meta şerit, sol İçindekiler ağacı ve sağ metin okuyucusunu oluşturur.

  * **`_bind_shortcuts(self)`**
    * **İşlevi:** Pencere içi arama, TOC, yenileme, yardım, fare/klavye yakınlaştırma ve kapatma kısayollarını bağlar.

  * **`_render_document_content(self, scroll_anchor)`**
    * **İşlevi:** Word belgesini beyaz kağıt üzerinde zengin biçim, renk ve yerinde görsellerle çizer.
    * **Parametreler:**
      * `scroll_anchor`: Çizim öncesi yakalanan dikey kaydırma oranı ve satır çapası sözlüğü (`None` ise konuma dokunulmaz).

  * **`_on_toc_selected(self, _event)`**
    * **İşlevi:** Sol İçindekiler ağacından seçilen başlık veya bölüme belgeyi kaydırır.
    * **Parametreler:**
      * `_event`: Tkinter Treeview seçim olayı.

  * **`_toggle_toc_sidebar(self)`**
    * **İşlevi:** Sol İçindekiler panelini açar veya gizler.

  * **`_on_font_size_changed(self, choice)`**
    * **İşlevi:** Yazı boyutu değiştirildiğinde belge görünümünü yeni boyuta göre yeniden çizer.
    * **Parametreler:**
      * `choice`: Seçilen yeni yazı tipi boyutu metni.

  * **`__init__(self, parent, file_path, item_data)`**
    * **İşlevi:** Word okuyucu penceresini belirtilen .docx dosya yoluyla başlatır ve konum/boyutunu ana pencereyle eşitler.
    * **Parametreler:**
      * `parent`: Pencereyi açan üst pencere referansı.
      * `file_path`: Okunacak yerel `.docx` dosya yolu.
      * `item_data`: Seçili dosyaya ait meta veri sözlüğü.

  * **`_on_ctrl_mousewheel(self, event)`**
    * **İşlevi:** Ctrl + Fare tekerleği ile Word belgesini gecikmeli (debounced) olarak yakınlaştırır veya uzaklaştırır.
    * **Parametreler:**
      * `event`: Tekerlek yönü (`delta`) bilgisini taşıyan Tkinter fare olayı.

  * **`_apply_font_size(self, target_size)`**
    * **İşlevi:** Yazı boyutunu güvenli sınırlar içinde uygular, kaydeder ve kaydırma konumunu koruyarak çizer.
    * **Parametreler:**
      * `target_size`: Uygulanacak hedef yazı boyutu (punto cinsinden tam sayı).

  * **`change_font_size(self, delta)`**
    * **İşlevi:** Belge yazı boyutunu belirtilen adım kadar artırır veya azaltır.
    * **Parametreler:**
      * `delta`: Mevcut yazı boyutuna eklenecek pozitif veya negatif artış miktarı.

  * **`reset_font_size(self, _event)`**
    * **İşlevi:** Ctrl+0 ile belge yazı boyutunu varsayılan 11 pt değerine sıfırlar.
    * **Parametreler:**
      * `_event`: Klavye kısayolu tarafından iletilen isteğe bağlı Tkinter olay nesnesi.

  * **`destroy(self)`**
    * **İşlevi:** Pencere kapatılırken son okuma konumunu kaydeder, zamanlayıcıları ve çizimi durdurur.

  * **`_refresh_toc_tree(self, toc_entries, hide_if_empty)`**
    * **İşlevi:** Sol İçindekiler ağacını güncel başlık/tablo işaretleriyle yeniler.
    * **Parametreler:**
      * `toc_entries`: Sol ağaçta listelenecek `(başlık_etiketi, seviye, mark_adı)` demetleri.
      * `hide_if_empty`: Liste boşsa İçindekiler kenar çubuğunun gizlenip gizlenmeyeceği.

  * **`_resolve_parent_db(parent)`**
    * **İşlevi:** Üst pencere zincirinden (db / app_ref.db / app.db / master) veritabanı örneğini bulur.
    * **Parametreler:**
      * `parent`: Veritabanı referansı aranacak üst pencere veya uygulama nesnesi.

  * **`_load_saved_font_size(self)`**
    * **İşlevi:** Veritabanında kayıtlı Word okuyucu yazı boyutunu okur; yoksa varsayılan boyutu döndürür.

  * **`_save_font_size(self, size)`**
    * **İşlevi:** Seçilen Word okuyucu yazı boyutunu kalıcı ayar olarak veritabanına kaydeder.
    * **Parametreler:**
      * `size`: Veritabanına kaydedilecek punto cinsinden yazı boyutu.

  * **`_apply_zoom(self, target_percent, debounce_render)`**
    * **İşlevi:** Yakınlaştırma oranını güvenli sınırlar içinde uygular; isteğe bağlı gecikmeyle ve konum koruyarak çizer.
    * **Parametreler:**
      * `target_percent`: Uygulanacak hedef yakınlaştırma yüzdesi (`50`–`300`).
      * `debounce_render`: Yeniden çizimin 120 ms gecikmeli (debounced) planlanıp planlanmayacağı.

  * **`change_zoom(self, delta_percent, debounce_render)`**
    * **İşlevi:** Belge yakınlaştırma oranını belirtilen yüzde adımı kadar artırır veya azaltır.
    * **Parametreler:**
      * `delta_percent`: Mevcut yakınlaştırma oranına eklenecek artış veya azalış yüzdesi.
      * `debounce_render`: Yeniden çizimin 120 ms gecikmeli (debounced) planlanıp planlanmayacağı.

  * **`zoom_in(self, _event)`**
    * **İşlevi:** Belgeyi bir adım (%10) yakınlaştırır.
    * **Parametreler:**
      * `_event`: Klavye kısayolu veya menü tarafından iletilen isteğe bağlı Tkinter olayı.

  * **`zoom_out(self, _event)`**
    * **İşlevi:** Belgeyi bir adım (%10) uzaklaştırır.
    * **Parametreler:**
      * `_event`: Klavye kısayolu veya menü tarafından iletilen isteğe bağlı Tkinter olayı.

  * **`reset_zoom(self, _event)`**
    * **İşlevi:** Yakınlaştırmayı varsayılan %100 ölçeğine sıfırlar.
    * **Parametreler:**
      * `_event`: Klavye kısayolu veya menü tarafından iletilen isteğe bağlı Tkinter olayı.

  * **`_on_doc_context_menu(self, event, media_path_override)`**
    * **İşlevi:** Sağ tık konumundaki köprü (varsa) ve yakınlaştırma seçenekleriyle bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Sağ tık koordinatlarını (`x`, `y`, `x_root`, `y_root`) taşıyan Tkinter fare olayı.
      * `media_path_override`: Sağ tıklanan konumdan medya araması yapmak yerine bağlam menüsünde görsel seçeneklerini doğrudan gösterecek isteğe bağlı medya arşiv yoludur (str, varsayılan "").

  * **`_on_hyperlink_hover(self, url)`**
    * **İşlevi:** Fare köprü üzerindeyken durum çubuğunda URL önizlemesi gösterir; ayrılınca temel durumu geri yükler.
    * **Parametreler:**
      * `url`: İmlecin üzerinde bulunduğu köprünün URL adresi (ayrılınca boş metin).

  * **`_on_hyperlink_clicked(self, url)`**
    * **İşlevi:** Tıklanan Word köprüsünü güvenli şema denetimiyle açar ve durumu günceller.
    * **Parametreler:**
      * `url`: Tıklanan köprünün hedef URL adresi.

  * **`_copy_hyperlink_url(self, url)`**
    * **İşlevi:** Bağlantının hedef URL adresini panoya kopyalar.
    * **Parametreler:**
      * `url`: Panoya kopyalanacak köprü URL adresi.

  * **`_capture_scroll_anchor(self)`**
    * **İşlevi:** Yeniden çizim öncesi mevcut dikey kaydırma oranını ve üst satır çapasını yakalar.

  * **`_restore_scroll_anchor(self, anchor)`**
    * **İşlevi:** Asenkron çizim tamamlandığında kaydedilen dikey kaydırma konumunu güvenli biçimde geri yükler.
    * **Parametreler:**
      * `anchor`: `_capture_scroll_anchor()` tarafından üretilen dikey kaydırma konumu sözlüğü.

  * **`_flush_debounced_zoom_render(self)`**
    * **İşlevi:** Gecikmeli yakınlaştırma zamanlayıcısı dolduğunda saklanan konumu koruyarak belgeyi yeniden çizer.

  * **`_load_saved_zoom_percent(self)`**
    * **İşlevi:** Veritabanında kayıtlı Word okuyucu zoom yüzdesini okur; yoksa varsayılanı döndürür.

  * **`_save_zoom_percent(self, percent)`**
    * **İşlevi:** Seçilen Word okuyucu zoom yüzdesini kalıcı ayar olarak veritabanına kaydeder.
    * **Parametreler:**
      * `percent`: Veritabanına kaydedilecek yüzde cinsinden yakınlaştırma oranı (`50`–`300`).

  * **`_jump_to_match_near_line(self, target_ln)`**
    * **İşlevi:** Asenkron çizim bitiminde Gelişmiş Arama köprüsünden gelen hedef satıra en yakın eşleşmeye odaklanır.
    * **Parametreler:**
      * `target_ln`: Gelişmiş Arama köprüsü tarafından iletilen 1-tabanlı hedef satır numarası.

  * **`_on_note_ref_hover(self, preview)`**
    * **İşlevi:** Fare dipnot/sonnot referansı üzerindeyken durum çubuğunda kısa not önizlemesini gösterir.
    * **Parametreler:**
      * `preview`: Durum çubuğunda gösterilecek kısa dipnot/sonnot önizleme metni (boş ise varsayılan metne döner).

  * **`_on_note_ref_clicked(self, kind, note_id, mark_name)`**
    * **İşlevi:** Tıklanan dipnot veya sonnot referansına ait belge sonu not bölümüne kaydırır.
    * **Parametreler:**
      * `kind`: Referans türü (`footnote` veya `endnote`).
      * `note_id`: İlgili dipnot/sonnot kimlik numarası.
      * `mark_name`: Belge içindeki hedef Tk metin işareti adı.

  * **`_open_in_external_word(self)`**
    * **İşlevi:** Açık belgeyi dış Microsoft Word veya varsayılan ilişkili uygulamada açar.

  * **`_persist_sidebar_width(self)`**
    * **İşlevi:** Sol gezinme panelinin mevcut genişliğini ölçüp veritabanına kaydeder.

  * **`_on_sidebar_sash_release(self, _event)`**
    * **İşlevi:** Bölme çizgisi bırakıldığında sol panelin yeni genişliğini kalıcı olarak kaydeder.
    * **Parametreler:**
      * `_event`: Bölme çizgisi bırakıldığında Tkinter tarafından iletilen ancak metot gövdesinde kullanılmayan isteğe bağlı fare olayı nesnesidir (varsayılan None).


---

### [ib_test_docx_viewer.py](ib_test_docx_viewer.py)

**Modül Tanımı:** Word (.docx) Hızlı Ön İzleme ve Salt-Okunur Dahili Word Okuyucu için izole regresyon test paketi.

#### `TestDocxViewerAndPreview` (Sınıf)

DocxViewerDialog, PreviewPane (.docx) ve Gelişmiş Arama okuyucu köprüsü testleri.

  * **`test_docx_viewer_renders_toc_tables_images_and_search(self)`**
    * **İşlevi:** Word okuyucunun başlık TOC ağacını, tabloları, görselleri, aramayı ve font değişimini çalıştırdığını doğrular.

  * **`test_docx_viewer_handles_encrypted_file_gracefully(self)`**
    * **İşlevi:** Şifreli OLE2 .docx dosyasının okuyucuda çökmeden uyarı metni gösterdiğini doğrular.

  * **`test_preview_pane_renders_docx_with_full_view_button(self)`**
    * **İşlevi:** Sağ kenar PreviewPane bileşeninin .docx dosyasını metin, görsel ve Tamamını Göster düğmesiyle çizdiğini doğrular.

  * **`test_builtin_editor_bridge_opens_docx_viewer(self)`**
    * **İşlevi:** open_local_item_in_builtin_editor köprüsünün .docx dosyasında DocxViewerDialog açtığını doğrular.

  * **`test_docx_viewer_ctrl_mousewheel_and_keyboard_font_zoom(self)`**
    * **İşlevi:** Word okuyucuda Ctrl+Fare tekerleği, Ctrl+/- ve Ctrl+0 ile yazı boyutu değişimini test eder.

  * **`test_docx_viewer_persists_font_size_in_db(self)`**
    * **İşlevi:** Word okuyucuda seçilen yazı boyutunun veritabanında saklanıp sonraki açılışta hatırlandığını test eder.

  * **`test_docx_viewer_zoom_scales_inline_image_and_restores_on_reset(self)`**
    * **İşlevi:** Word okuyucuda %200 yakınlaştırmanın metinle birlikte gömülü görseli büyüttüğünü ve sıfırlamada geri döndürdüğünü doğrular.

  * **`test_docx_viewer_applies_installed_and_theme_fonts_with_fallback(self)`**
    * **İşlevi:** Word okuyucunun tema fontlarını ve Windows'ta kurulu yazı tiplerini uygulayıp olmayanlarda yedek seçtiğini doğrular.

  * **`test_ppr_rpr_does_not_leak_font_or_color_to_other_runs(self)`**
    * **İşlevi:** Paragraf işareti (<w:pPr>/<w:rPr>) biçiminin aynı satırdaki diğer koşulara sızmadığını doğrular.

  * **`test_resolve_docx_font_family_loads_office_cloud_font_on_demand(self)`**
    * **İşlevi:** Office CloudFonts klasöründeki yazı tipinin izole GDI çağrısıyla isteğe bağlı yüklendiğini doğrular.

  * **`test_normal_style_zero_after_spacing_overrides_doc_defaults_and_renders_zero_gap(self)`**
    * **İşlevi:** Normal stilindeki w:after='0' ayarının docDefaults varsayılanını ezip sıfır satır arası boşluk ürettiğini doğrular.


---

### [ib_docx_html_diff.py](ib_docx_html_diff.py)

**Modül Tanımı:** İki Word (.docx) sürümü için kendi kendine yeten, yazdırılabilir çevrimdışı HTML fark raporu üreticisi.

#### Bağımsız Fonksiyonlar

* **`_render_span_html(text, spans, tag_name)`**
  * **İşlevi:** Metin içindeki karakter span aralıklarını güvenli biçimde HTML <del>/<ins> etiketleriyle vurgular.
  * **Parametreler:**
    * `text`: HTML çıktısına dönüştürülecek ham blok metni.
    * `spans`: Vurgulanacak `(başlangıç, bitiş)` karakter indeks aralıkları listesi.
    * `tag_name`: Kullanılacak HTML değişiklik etiketi (`del` veya `ins`).

* **`_render_block_html(block, spans, tag_name)`**
  * **İşlevi:** Tek bir Word bloğunu bölüm rozeti, başlık düzeyi veya tablo yapısıyla HTML parçasına dönüştürür.
  * **Parametreler:**
    * `block`: HTML olarak işlenecek `DocxBlock` nesnesi veya boş hücre için `None`.
    * `spans`: Blok metni içinde vurgulanacak kelime farkı karakter aralıkları.
    * `tag_name`: Kelime içi değişiklikte uygulanacak HTML etiketi (`del` veya `ins`).

* **`_encode_media_img_html(file_path, media_item)`**
  * **İşlevi:** Word belgesindeki tek bir görseli base64 data URI <img> kartı veya bilgi notu olarak HTML'e çevirir.
  * **Parametreler:**
    * `file_path`: Görsel baytlarının okunacağı kaynak `.docx` dosyasının tam yolu.
    * `media_item`: Dosya adı, boyut ve medya arşiv yolunu taşıyan `DocxMediaItem` nesnesi.

* **`_build_media_section_html(diff_res, old_path, new_path)`**
  * **İşlevi:** Word belgeleri arasındaki gömülü görsel farklarını base64 kartları halinde HTML bölümüne dönüştürür.
  * **Parametreler:**
    * `diff_res`: Görsel fark listesini (`media_diffs`) içeren `DocxDiffResult` nesnesi.
    * `old_path`: Eski sürüm `.docx` dosyasının disk yolu.
    * `new_path`: Güncel sürüm `.docx` dosyasının disk yolu.

* **`build_docx_diff_html(diff_res, old_path, new_path, file_name, meta_info)`**
  * **İşlevi:** Word (.docx) fark sonucundan kendi kendine yeten, koyu/açık temalı HTML5 karşılaştırma raporu üretir.
  * **Parametreler:**
    * `diff_res`: Yapısal satır, kelime ve medya farklarını içeren `DocxDiffResult` nesnesi.
    * `old_path`: Eski sürüm `.docx` dosyasının yolu (isteğe bağlı).
    * `new_path`: Güncel sürüm `.docx` dosyasının yolu (isteğe bağlı).
    * `file_name`: Rapor başlığında gösterilecek belge adı (isteğe bağlı).
    * `meta_info`: Eski/güncel sürüm etiketlerini taşıyan ek bilgi sözlüğü (isteğe bağlı).

* **`export_docx_diff_html_report(diff_res, old_path, new_path, output_path, file_name, meta_info)`**
  * **İşlevi:** Word fark HTML raporunu belirtilen yola veya oturum önizleme klasörüne kaydedip dosya yolunu döndürür.
  * **Parametreler:**
    * `diff_res`: Dışa aktarılacak `DocxDiffResult` fark sonucu nesnesi.
    * `old_path`: Eski sürüm `.docx` dosyasının disk yolu (isteğe bağlı).
    * `new_path`: Güncel sürüm `.docx` dosyasının disk yolu (isteğe bağlı).
    * `output_path`: Kaydedilecek hedef `.html` dosya yolu; boşsa oturum geçici klasöründe üretilir.
    * `file_name`: Dosya adı ve rapor başlığı için kullanılacak belge adı (isteğe bağlı).
    * `meta_info`: Eski/güncel etiketleri içeren ek meta veri sözlüğü (isteğe bağlı).

* **`_is_valid_css_hex(color)`**
  * **İşlevi:** Renk dizisinin güvenli #RRGGBB hex biçiminde olup olmadığını doğrular.
  * **Parametreler:**
    * `color`: CSS içine yerleştirilecek renk dizisi (`#RRGGBB`).

* **`_wrap_rich_segment(text, run, is_changed, tag_name, is_diff_row)`**
  * **İşlevi:** Tek bir alt metin parçasını biçim etiketleri ve gerekirse <del>/<ins> ile sarar.
  * **Parametreler:**
    * `text`: HTML'e dönüştürülecek alt metin parçası.
    * `run`: Biçim niteliklerini sağlayan `DocxRichRun` nesnesi.
    * `is_changed`: Bu alt metnin kelime farkı aralığına denk gelip gelmediği.
    * `tag_name`: Kelime farkı durumunda kullanılacak etiket türü (`del` veya `ins`).
    * `is_diff_row`: Satırın değişen bir diff satırı olup olmadığı.

* **`_render_rich_runs_html(runs, spans, tag_name, is_diff_row)`**
  * **İşlevi:** DocxRichRun listesini karakter ofsetlerine göre <del>/<ins> ve biçim etiketleriyle HTML'e dönüştürür.
  * **Parametreler:**
    * `runs`: Paragrafa ait `DocxRichRun` nesnelerinin listesi.
    * `spans`: Değişen/eklenen/silinen kelime karakter aralıkları listesi.
    * `tag_name`: Kelime farkı vurgusunda kullanılacak etiket adı (`del` veya `ins`).
    * `is_diff_row`: Satırın fark satırı olup olmadığını belirten bayrak.

* **`_render_rich_item_html(item, spans, tag_name, is_diff_row)`**
  * **İşlevi:** Tek bir zengin Word paragraf/kutu satırını renk, kenarlık ve kelime vurgularıyla HTML'e çevirir.
  * **Parametreler:**
    * `item`: HTML hücresine çizilecek `RichDiffItem` öğesi (veya `None`).
    * `spans`: Kelime içi fark aralıkları listesi.
    * `tag_name`: Kelime farkı etiketi (`del` veya `ins`).
    * `is_diff_row`: Satırın değişen/eklenen/silinen fark satırı olup olmadığı.


---

### [ib_word_com_compare.py](ib_word_com_compare.py)

**Modül Tanımı:** Microsoft Word COM arayüzü üzerinden izole geçici kopyalarla yerel Track Changes karşılaştırması açar.

#### Bağımsız Fonksiyonlar

* **`is_microsoft_word_installed()`**
  * **İşlevi:** Windows kayıt defterinde Word.Application COM kaydının bulunup bulunmadığını döndürür.

* **`_copy_pair_to_temp_compare_dir(old_path, new_path, display_name)`**
  * **İşlevi:** Orijinal ve yedek dosyaları kilitlememek için ikisini oturum geçici klasörüne kopyalar.
  * **Parametreler:**
    * `old_path`: Eski sürüm Word dosyasının kaynak tam yolu.
    * `new_path`: Güncel sürüm Word dosyasının kaynak tam yolu.
    * `display_name`: Geçici kopya dosya adında kullanılacak okunaklı belge adı (isteğe bağlı).

* **`_safe_close_word_doc(doc)`**
  * **İşlevi:** Açık Word belgesini değişiklikleri kaydetmeden güvenli biçimde kapatır.
  * **Parametreler:**
    * `doc`: Kapatılacak Word COM belge nesnesi (`Document`).

* **`open_word_com_comparison(old_path, new_path, display_name)`**
  * **İşlevi:** Eski ve güncel Word dosyalarının izole kopyalarını Microsoft Word CompareDocuments ile karşılaştırır.
  * **Parametreler:**
    * `old_path`: Karşılaştırılacak eski sürüm `.docx` veya `.doc` dosyasının yolu.
    * `new_path`: Karşılaştırılacak güncel sürüm `.docx` veya `.doc` dosyasının yolu.
    * `display_name`: Geçici kopyalar için kullanılacak belge adı (isteğe bağlı).


---

### [ib_test_docx_phase3.py](ib_test_docx_phase3.py)

**Modül Tanımı:** Word (.docx/.doc) Faz-3 HTML Fark Raporu, Word COM Karşılaştırma ve .doc Desteği İzole Testleri.

#### `TestDocxPhase3HtmlAndWordCom` (Sınıf)

Faz-3 çevrimdışı HTML raporu, Microsoft Word COM otomasyonu ve .doc görünümü testleri.

  * **`test_html_diff_report_generation_tables_media_and_xss(self)`**
    * **İşlevi:** HTML raporunun kelime vurgusunu, tabloyu, base64 görseli ve XSS kaçışını doğru ürettiğini test eder.

  * **`test_is_microsoft_word_installed_mocked_registry(self)`**
    * **İşlevi:** Windows kayıt defteri sorgusunun kurulu ve kurulu değil durumlarını doğru döndürdüğünü test eder.

  * **`test_open_word_com_comparison_success_and_cleanup(self)`**
    * **İşlevi:** Word COM karşılaştırmasının izole geçici kopyalar kullandığını ve hata anında Word'ü kapattığını doğrular.

  * **`test_version_diff_dialog_docx_html_and_word_buttons(self)`**
    * **İşlevi:** VersionDiffPreviewDialog'da .docx için HTML Raporu ve Word'de Karşılaştır düğmelerini test eder.

  * **`test_version_diff_dialog_legacy_doc_view(self)`**
    * **İşlevi:** Eski .doc dosyaları için açıklayıcı banner ve Microsoft Word karşılaştırma düğmesini test eder.

  * **`test_word_row_color_constants_and_tables(self)`**
    * **İşlevi:** Word dosyası renk sabitinin 6 temada, ikonda, Güncellenen Dosyalar ve Geri Dön tablolarında uygulandığını doğrular.


---

### [ib_docx_rich_styles.py](ib_docx_rich_styles.py)

**Modül Tanımı:** Zengin Word (.docx) okuyucu için tema renkleri, stil mirası, liste numaralandırma ve XML öznitelik çıkarıcıları.

#### Bağımsız Fonksiyonlar

* **`_normalize_hex(val)`**
  * **İşlevi:** 6 haneli OOXML hex rengini '#rrggbb' biçimine çevirir; auto/none değerlerinde '' döndürür.
  * **Parametreler:**
    * `val`: Normalize edilecek ham OOXML renk değeri.

* **`_apply_tint_shade(hex_color, tint_hex, shade_hex)`**
  * **İşlevi:** OOXML tema rengine (varsa) themeTint beyazlatma veya themeShade koyulaştırma uygular.
  * **Parametreler:**
    * `hex_color`: Temel `#rrggbb` renk değeri.
    * `tint_hex`: Beyaza yaklaştırma katsayısını taşıyan onaltılık değer (isteğe bağlı).
    * `shade_hex`: Siyaha yaklaştırma katsayısını taşıyan onaltılık değer (isteğe bağlı).

* **`_resolve_theme_color(theme_colors, key, tint, shade)`**
  * **İşlevi:** Tema renk adını ('accent1', 'text1' vb.) çözümleyip ton/gölge düzeltmesiyle hex renk döndürür.
  * **Parametreler:**
    * `theme_colors`: Tema renk anahtarlarını hex kodlara eşleyen sözlük.
    * `key`: OOXML `themeColor` veya `themeFill` anahtar adı.
    * `tint`: Uygulanacak `themeTint` değeri (isteğe bağlı).
    * `shade`: Uygulanacak `themeShade` değeri (isteğe bağlı).

* **`_parse_theme_colors(zf, names)`**
  * **İşlevi:** word/theme/theme1.xml içindeki renk şemasını okur; yoksa Office varsayılanlarını döndürür.
  * **Parametreler:**
    * `zf`: Açık `.docx` `ZipFile` arşivi.
    * `names`: Arşiv içindeki dosya yolları kümesi.

* **`_parse_relationships(zf, names, rels_path)`**
  * **İşlevi:** OOXML .rels dosyasından rId -> (normalize_yol_veya_url, tür) eşleşmelerini çıkarır.
  * **Parametreler:**
    * `zf`: Açık `.docx` `ZipFile` arşivi.
    * `names`: Arşiv içindeki dosya yolları kümesi.
    * `rels_path`: Okunacak ilişki XML dosya yolu.

* **`_format_list_counter(num_fmt, count, level)`**
  * **İşlevi:** Liste numara biçimi ve sayaca göre görsel liste öneki ('• ', '1. ', 'a) ') üretir.
  * **Parametreler:**
    * `num_fmt`: OOXML numaralandırma biçimi (`bullet`, `decimal`, `lowerLetter` vb.).
    * `count`: Mevcut liste öğesinin 1 tabanlı sıra sayısı.
    * `level`: 0 tabanlı liste girinti düzeyi (`ilvl`).

* **`_parse_numbering_map(zf, names)`**
  * **İşlevi:** word/numbering.xml dosyasından numId -> seviye düzeyi liste biçim haritasını okur.
  * **Parametreler:**
    * `zf`: Açık `.docx` `ZipFile` arşivi.
    * `names`: Arşiv içindeki dosya yolları kümesi.

* **`_bool_attr_enabled(elem)`**
  * **İşlevi:** <w:b/> veya <w:i w:val="0"/> gibi açma/kapama XML öğesinin aktif olup olmadığını döndürür.
  * **Parametreler:**
    * `elem`: `val` özniteliği denetlenecek XML öğesi.

* **`_extract_rpr_dict(rpr_elem, theme_colors, theme_fonts)`**
  * **İşlevi:** Bir <w:rPr> XML düğümünden yazı tipi (tema fontları dahil), boyut, renk, vurgu ve biçim niteliklerini çıkarır.
  * **Parametreler:**
    * `rpr_elem`: İşlenecek `<w:rPr>` XML öğesi (veya `None`).
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk sözlüğü.
    * `theme_fonts`: `word/theme/theme1.xml` içinden okunan `major`/`minor` yazı tipi haritası.

* **`_extract_shd_hex(shd_elem, theme_colors)`**
  * **İşlevi:** <w:shd> XML düğümünden arka plan dolgu rengini çözer.
  * **Parametreler:**
    * `shd_elem`: Gölgelendirme bilgisini taşıyan `<w:shd>` XML öğesi.
    * `theme_colors`: Tema dolgu renklerini çözmek için kullanılan renk sözlüğü.

* **`_extract_border_hex(bdr_container, theme_colors, side_name)`**
  * **İşlevi:** <w:pBdr>/<w:tblBorders>/<w:tcBorders> içinden kenarlık rengini döndürür.
  * **Parametreler:**
    * `bdr_container`: Kenarlık alt öğelerini barındıran XML düğümü.
    * `theme_colors`: Tema renklerini çözmek için kullanılan sözlük.
    * `side_name`: Yalnızca belirli bir kenar (`bottom`, `top` vb.) aranıyorsa adı.

* **`_extract_ppr_dict(ppr_elem, theme_colors, theme_fonts)`**
  * **İşlevi:** Bir <w:pPr> düğümünden stil, hizalama, gölgelendirme, alt kenarlık, sayfa/bölüm kırılımı, girinti ve liste bilgisini çıkarır.
  * **Parametreler:**
    * `ppr_elem`: İşlenecek `<w:pPr>` XML öğesi (veya `None`).
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk sözlüğü.
    * `theme_fonts`: Paragraf içi tema yazı tiplerini çözmek için kullanılan `major`/`minor` haritası.

* **`_parse_styles_map(zf, names, theme_colors, theme_fonts)`**
  * **İşlevi:** word/styles.xml içinden docDefaults, tablo kenarlıkları ve basedOn miras zinciri çözülmüş stil sözlüklerini döndürür.
  * **Parametreler:**
    * `zf`: Açık `.docx` `ZipFile` arşivi.
    * `names`: Arşiv içindeki dosya yolları kümesi.
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk sözlüğü.
    * `theme_fonts`: Stil tanımlarındaki tema yazı tiplerini çözmek için kullanılan `major`/`minor` haritası.

* **`_extract_borders_map(bdr_container, theme_colors)`**
  * **İşlevi:** <w:tblBorders>/<w:tcBorders> içinden her kenar (top/bottom/left/right/insideh/insidev) için renk haritası döndürür.
  * **Parametreler:**
    * `bdr_container`: Taranacak `<w:tblBorders>` veya `<w:tcBorders>` XML öğesi.
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk haritası sözlüğü.

* **`_parse_theme_fonts(zf, names)`**
  * **İşlevi:** word/theme/theme1.xml içindeki majorFont/minorFont Latin yazı tiplerini okur.
  * **Parametreler:**
    * `zf`: Açık `.docx` `ZipFile` arşivi.
    * `names`: Arşiv içindeki dosya yolları kümesi.

* **`_border_sz_to_px(sz_val)`**
  * **İşlevi:** OOXML w:sz (1/8 punto) değerini güvenli ekran piksel kalınlığına (1..8 px) dönüştürür.
  * **Parametreler:**
    * `sz_val`: OOXML kenarlık `w:sz` öznitelik metni (`1/8 pt`).

* **`_extract_borders_spec_map(bdr_container, theme_colors)`**
  * **İşlevi:** <w:tblBorders>/<w:tcBorders>/<w:pBdr> içinden her kenar için (hex_renk, kalınlık_px) haritası döndürür.
  * **Parametreler:**
    * `bdr_container`: Taranacak `<w:tblBorders>`, `<w:tcBorders>` veya `<w:pBdr>` XML öğesi.
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk haritası sözlüğü.

* **`_extract_drawing_align(node, w_px)`**
  * **İşlevi:** <w:drawing> veya <w:pict> içindeki konum/hizalama (<wp:anchor>/<v:shape>) bilgisinden 'center'/'right'/'left' veya '' döndürür.
  * **Parametreler:**
    * `node`: İncelenecek `<w:drawing>` veya `<w:pict>` XML öğesi.
    * `w_px`: Görselin piksel cinsinden genişliği (`posOffset` hizalama hesabında kullanılır).

* **`_extract_section_page_box_px(body_elem)`**
  * **İşlevi:** Belge gövdesindeki <w:sectPr> sayfa boyutu ve kenar boşluklarından yazdırılabilir (genişlik, yükseklik) px döndürür.
  * **Parametreler:**
    * `body_elem`: Belge gövdesine ait `<w:body>` XML öğesi.

* **`_extract_drawing_float_info(node, w_px)`**
  * **İşlevi:** <w:drawing> içindeki <wp:anchor> ve wrap/konum düğümlerinden (is_floating, align, pos_h_px, pos_v_px) döndürür.
  * **Parametreler:**
    * `node`: İçindeki anchor, kaydırma (wrap) ve yatay/dikey konum bilgilerinin çıkarılacağı OOXML drawing (ElementTree) XML düğümüdür.
    * `w_px`: Yatay konum ofsetinden sağ veya orta hizalamayı kestirmek üzere hizalama çıkarıcısına iletilen piksel cinsinden görsel genişliğidir (int, varsayılan 0).


---

### [ib_docx_rich_parser.py](ib_docx_rich_parser.py)

**Modül Tanımı:** Zengin biçimli Word (.docx) okuyucu için tema, stil, liste, tablo, renk ve yerinde görsel OOXML ayrıştırıcısı.

#### Bağımsız Fonksiyonlar

* **`_extract_drawing_info(node, rels)`**
  * **İşlevi:** <w:drawing> veya <w:pict> içindeki ilk görsel arşiv yolunu ve piksel boyutlarını çıkarır.
  * **Parametreler:**
    * `node`: Görsel referansını taşıyan XML öğesi (`drawing` veya `pict`).
    * `rels`: `rId -> (yol, tür)` ilişki haritası sözlüğü.

* **`_merge_run_style(base_rpr, override_rpr)`**
  * **İşlevi:** Temel paragraf/stil rPr ayarlarıyla parça düzeyi rPr ayarlarını birleştirir.
  * **Parametreler:**
    * `base_rpr`: Paragraf veya stilden gelen temel biçim sözlüğü.
    * `override_rpr`: Parçanın kendi `<w:rPr>` ayarlarını taşıyan sözlük.

* **`_build_rich_run(text, rpr, hyperlink_url, rev_info)`**
  * **İşlevi:** Birleştirilmiş rPr sözlüğünden ve revizyon bilgisinden DocxRichRun nesnesi kurar.
  * **Parametreler:**
    * `text`: Parça metni.
    * `rpr`: Birleştirilmiş biçim nitelikleri sözlüğü.
    * `hyperlink_url`: Varsa parçanın bağlı olduğu köprü adresi.
    * `rev_info`: Track Changes türü, yazar ve tarih bilgisini içeren `(tür, yazar, tarih)` demeti.

* **`_parse_rich_paragraph(p_elem, ctx, in_table)`**
  * **İşlevi:** Tek bir <w:p> düğümünü stil mirası, renkli run'lar, liste öneki ve görsellerle ayrıştırır.
  * **Parametreler:**
    * `p_elem`: Ayrıştırılacak `<w:p>` XML öğesi.
    * `ctx`: Tema, stil, numaralandırma, ilişki ve sayaç bağlam sözlüğü.
    * `in_table`: Paragrafın tablo veya ek bölüm içinde olup olmadığı.

* **`_parse_rich_table(tbl_elem, table_index, ctx, depth)`**
  * **İşlevi:** <w:tbl> düğümünü arka plan renkleri, kenarlık ve çok-paragraflı/iç-içe-tablolu hücrelerle DocxRichTable'a dönüştürür.
  * **Parametreler:**
    * `tbl_elem`: Ayrıştırılacak `<w:tbl>` XML öğesi.
    * `table_index`: Belge içi 1 tabanlı tablo sıra numarası.
    * `ctx`: Tema, stil ve ilişki bağlam sözlüğü.
    * `depth`: İç içe tablo özyineleme derinliği (0 = üst düzey tablo).

* **`_iter_body_elements(container)`**
  * **İşlevi:** Belge gövdesindeki <w:p>, <w:tbl> ve <w:sdt> içi öğeleri sırayla döndürür.
  * **Parametreler:**
    * `container`: Öğeleri taranacak `<w:body>` veya `<w:sdtContent>` öğesi.

* **`parse_docx_rich_document(source, include_media, max_file_bytes, max_xml_bytes, max_elements, include_revisions)`**
  * **İşlevi:** Word (.docx) belgesini tüm run renkleri, paragraf dolguları, boş satır araları, listeler, tablolar ve görselleriyle ayrıştırır.
  * **Parametreler:**
    * `source`: Yerel `.docx` dosya yolu veya bellek içi bayt dizisi.
    * `include_media`: Gömülü görsel envanterinin çıkarılıp çıkarılmayacağı.
    * `max_file_bytes`: İşlenecek maksimum `.docx` dosya boyutu sınırı (bayt).
    * `max_xml_bytes`: İşlenecek maksimum XML parça boyutu sınırı (bayt).
    * `max_elements`: Hızlı ön izleme için ayrıştırılacak üst paragraf/tablo öğe sınırı (`None` ise tamamı).
    * `include_revisions`: Track Changes (`<w:ins>` / `<w:del>`) düğümlerinin inceleme modunda korunup korunmayacağı.

* **`_iter_cell_children(tc_elem)`**
  * **İşlevi:** Tablo hücresi (<w:tc>) altındaki <w:p> ve iç içe <w:tbl> düğümlerini (sdt dahil) sırayla üretir.
  * **Parametreler:**
    * `tc_elem`: Alt öğeleri taranacak `<w:tc>` tablo hücresi XML öğesi.

* **`_count_table_words(tbl)`**
  * **İşlevi:** Tablo ve iç içe alt tablolardaki toplam kelime sayısını özyinelemeli olarak hesaplar.
  * **Parametreler:**
    * `tbl`: Kelime sayısı hesaplanacak `DocxRichTable` nesnesi.

* **`_select_alternate_content_branch(ac_node, rels, inline_media_paths)`**
  * **İşlevi:** <mc:AlternateContent> düğümünden ilk <mc:Choice> (yoksa <mc:Fallback>) dalını seçer ve atlanan yedek medyaları tüketilmiş işaretler.
  * **Parametreler:**
    * `ac_node`: İlk Choice (yoksa Fallback) alt dalının seçileceği OOXML AlternateContent XML düğümüdür.
    * `rels`: Atlanan Fallback dalındaki görsel ilişki kimliklerini (rId) hedef yollarına çözümlemek için kullanılan isteğe bağlı ilişki sözlüğüdür (Optional[Dict[str, Tuple[str, str]]], varsayılan None).
    * `inline_media_paths`: Atlanan Fallback dalındaki yedek medya arşiv yollarının tüketilmiş olarak ekleneceği isteğe bağlı kümedir (Optional[set], varsayılan None).

* **`_extract_drawing_images(node, rels)`**
  * **İşlevi:** <w:drawing> veya <w:pict> içindeki tüm tekil görsel arşiv yollarını ve piksel boyutlarını çıkarır.
  * **Parametreler:**
    * `node`: İçindeki görsel arşiv yolları ve piksel boyutlarının taranacağı OOXML drawing veya pict XML düğümüdür.
    * `rels`: Görsel düğümlerindeki rId ilişki kimliklerini hedef arşiv yolu ve ilişki türü demetine eşleyen sözlüktür (Dict[str, Tuple[str, str]]).








---

### [ib_docx_rich_renderer.py](ib_docx_rich_renderer.py)

**Modül Tanımı:** Zengin biçimli Word (.docx) belgelerini her zaman beyaz kağıt zeminde tk.Text üzerine çizen yüksek performanslı çizici.

#### `DocxRichRenderer` (Sınıf)

DocxRichDocument nesnesini beyaz kağıt görünümü, renkli şeritler, kutu tablolar ve parçalı yüklemeyle çizer.

  * **`__init__(self, owner, text_widget, docx_path, on_link_click, on_link_hover, on_note_click, on_note_hover, on_rev_hover)`**
    * **İşlevi:** Çiziciyi sahip pencere, hedef Text bileşeni, kaynak .docx yolu ve etkileşim geri-çağırımlarıyla başlatır.
    * **Parametreler:**
      * `owner`: Parçalı zamanlayıcıların bağlanacağı üst Tkinter penceresi.
      * `text_widget`: İçeriğin çizileceği hedef `tk.Text` bileşeni.
      * `docx_path`: Gömülü görsellerin okunacağı `.docx` dosya yolu.
      * `on_link_click`: Köprü tıklandığında çağrılacak isteğe bağlı geri-çağırım fonksiyonu.
      * `on_link_hover`: Fare köprü üzerine geldiğinde veya ayrıldığında çağrılacak geri-çağırım.
      * `on_note_click`: Dipnot veya sonnot referansına tıklandığında çağrılacak isteğe bağlı atlama geri-çağırımı.
      * `on_note_hover`: Fare dipnot/sonnot referansı üzerine geldiğinde çağrılacak önizleme geri-çağırımı.
      * `on_rev_hover`: Fare Track Changes revizyonu üzerine geldiğinde çağrılacak yazar/tarih önizleme geri-çağırımı.

  * **`cancel(self)`**
    * **İşlevi:** Devam eden arka plan parçalı çizim döngüsünü ve kenarlık zamanlayıcısını iptal eder.

  * **`_reset_caches(self, base_size, max_img_w, max_images, compact, zoom_scale, theme_key)`**
    * **İşlevi:** Yazı boyutu, yakınlaştırma ölçeği, görsel sınırı ve tema etiketlerini sıfırlar.
    * **Parametreler:**
      * `base_size`: Temel yazı tipi boyutu (punto).
      * `max_img_w`: Gömülü görseller için maksimum piksel genişliği.
      * `max_images`: Çizilecek en fazla görsel sayısı (`None` ise sınırsız).
      * `compact`: Dar ön izleme bölmeleri için kenar boşluklarını daraltma bayrağı.
      * `zoom_scale`: Metin, boşluk ve görsellere uygulanacak yakınlaştırma çarpanı (`1.0` = `%100`).
      * `theme_key`: Aktif okuma teması anahtarı (`white`, `sepia` veya `dark`).

  * **`_pick_font_family(self, raw_family)`**
    * **İşlevi:** Belgeden gelen yazı tipini sistemde kurulu gerçek fontla veya uyumlu yedeğiyle eşleştirir.
    * **Parametreler:**
      * `raw_family`: Belgeden okunan yazı tipi ailesi adı.

  * **`_get_para_tag(self, justify, lmargin1, lmargin2, rmargin, sp1, sp3, bg_hex, tabs)`**
    * **İşlevi:** Paragraf hizalama, girinti, boşluk, hizalı tab durakları ve arka plan dolgusunu önbellekli tag olarak döndürür.
    * **Parametreler:**
      * `justify`: Yatay metin hizalama biçimi (`left`, `center`, `right`).
      * `lmargin1`: Paragrafın ilk satır sol boşluğu (piksel).
      * `lmargin2`: Sonraki satırların sol girintisi (piksel).
      * `rmargin`: Sağ kenar boşluğu (piksel).
      * `sp1`: Paragraf üst boşluğu (piksel).
      * `sp3`: Paragraf alt boşluğu (piksel).
      * `bg_hex`: Paragraf veya kutu arka plan rengi.
      * `tabs`: Çok sütunlu tablo satırları için piksel tab durakları demeti.

  * **`_get_run_tag(self, run, heading_level, is_visual_heading, base_bg)`**
    * **İşlevi:** Tek bir metin parçasının font, boyut, kalın/italik/alt çizgi ve renk/vurgu tag'ini döndürür.
    * **Parametreler:**
      * `run`: Biçim bilgileri okunacak `DocxRichRun` nesnesi.
      * `heading_level`: Paragrafın yapısal başlık düzeyi (`0–6`).
      * `is_visual_heading`: Paragrafın görsel başlık olarak tespit edilip edilmediği.
      * `base_bg`: Hücre veya paragraftan devralınan arka plan rengi.

  * **`_raise_search_tags(self)`**
    * **İşlevi:** Arama vurgulama etiketlerinin her zaman metin ve hücre arka planı üzerinde görünmesini sağlar.

  * **`_insert_rule_line(self, color_hex, lmargin, rmargin, sp1, sp3, thickness_px, align)`**
    * **İşlevi:** Ortak kenarlık yöneticisi üzerinden tam genişlikte net piksel kalınlıklı yatay çizgi ekler.
    * **Parametreler:**
      * `color_hex`: Yatay ayırıcı çizginin hex rengi.
      * `lmargin`: Çizginin sol kenar boşluğu (piksel).
      * `rmargin`: Çizginin sağ kenar boşluğu (piksel).
      * `sp1`: Çizgi üst boşluğu (piksel).
      * `sp3`: Çizgi alt boşluğu (piksel).
      * `thickness_px`: Çizginin piksel kalınlığı (`None` ise `TABLE_BORDER_THICKNESS_PX` kullanılır).
      * `align`: Satır içi pencere dikey hizalaması (`top`, `center`, `bottom`).

  * **`_render_paragraph(self, para, elem_idx, box_bg, extra_left, extra_right, record_toc, allow_page_breaks)`**
    * **İşlevi:** Tek bir zengin paragrafı arka plan dolgusu, listeler, hizalı inline görseller, sayfa kırılımları ve alt kenarlıkla çizer.
    * **Parametreler:**
      * `para`: Çizilecek `DocxRichParagraph` nesnesi.
      * `elem_idx`: Belge öğesi sıra numarası.
      * `box_bg`: Varsa içinde bulunduğu kutu/hücre arka plan rengi.
      * `extra_left`: Kutu içi ilave sol boşluk (piksel).
      * `extra_right`: Kutu içi ilave sağ boşluk (piksel).
      * `record_toc`: Başlık algılandığında İçindekiler ağacına eklenip eklenmeyeceği.
      * `allow_page_breaks`: Paragraf içi ve sonrası sayfa kırılımı etiketlerinin işlenip işlenmeyeceği.

  * **`render(self, doc, font_size, max_img_w, on_toc_update, on_progress, on_done, max_elements, max_images, compact, zoom_scale, theme_key)`**
    * **İşlevi:** Zengin belgeyi aktif okuma temasına ve sayfa ölçülerine göre parçalı çizer.
    * **Parametreler:**
      * `doc`: Çizilecek `DocxRichDocument` nesnesi.
      * `font_size`: Temel yazı boyutu (punto).
      * `max_img_w`: Görseller için maksimum genişlik (piksel).
      * `on_toc_update`: İçindekiler listesi her güncellendiğinde çağrılacak geri bildirim.
      * `on_progress`: Parçalı yükleme ilerlemesinde `(işlenen, toplam)` ile çağrılan fonksiyon.
      * `on_done`: Çizim tamamen bittiğinde çağrılacak geri bildirim.
      * `max_elements`: Hızlı ön izleme için çizilecek maksimum paragraf/tablo sayısı (`None` ise tamamı).
      * `max_images`: Ön izlemede çizilecek maksimum gömülü görsel sayısı (`None` ise sınırsız).
      * `compact`: Dar ön izleme kutuları için sıkıştırılmış iç boşluk kullanımı.
      * `zoom_scale`: Metin, boşluk ve görsellere uygulanacak yakınlaştırma çarpanı (`1.0` = `%100`).
      * `theme_key`: Aktif okuma teması anahtarı (`white`, `sepia` veya `dark`).

  * **`_draw_slice(self, elements, start_idx, end_idx)`**
    * **İşlevi:** Belirtilen aralıktaki paragraf ve tablo öğelerini sırayla metin bileşenine yazar.
    * **Parametreler:**
      * `elements`: Belge paragraf ve tablo öğeleri listesi.
      * `start_idx`: Çizime başlanacak kapsayıcı dizin.
      * `end_idx`: Çizimin duracağı hariç dizin.

  * **`_scaled_border_px(self, raw_px, default_px)`**
    * **İşlevi:** Word kenarlık kalınlığını (veya varsayılan değeri) aktif yakınlaştırma oranıyla ölçekler.
    * **Parametreler:**
      * `raw_px`: Belgeden okunan ham piksel kalınlığı (`0` ise `default_px` kullanılır).
      * `default_px`: Belgede kalınlık belirtilmediğinde kullanılacak varsayılan piksel kalınlığı.

  * **`clear_media_cache(self)`**
    * **İşlevi:** Bellekte tutulan .docx medya bayt önbelleğini temizler.

  * **`_get_media_bytes(self, media_path)`**
    * **İşlevi:** Belge içi görsel baytlarını ilk okumada ZIP arşivinden yükleyip sonraki çizimlerde önbellekten döndürür.
    * **Parametreler:**
      * `media_path`: `.docx` arşivi içindeki `word/media/...` görsel yolu.

  * **`_rule_frames(self)`**
    * **İşlevi:** Ortak kenarlık yöneticisindeki yatay çerçeve çizgilerini döndürür.

  * **`_side_borders(self)`**
    * **İşlevi:** Ortak kenarlık yöneticisindeki dikey sol/sağ çerçeve çizgilerini döndürür.

  * **`page_marks(self)`**
    * **İşlevi:** Sayfa numaralarını belge içi Tk metin işaretleriyle eşleyen sözlüğü döndürür.

  * **`_build_run_tags(self, p_tag, r_tag, run)`**
    * **İşlevi:** Paragraf, run, varsa köprü ve varsa dipnot/sonnot etiketlerini tek demette toplar.
    * **Parametreler:**
      * `p_tag`: Paragraf düzeni ve arka plan etiket adı.
      * `r_tag`: Karakter biçimlendirmesi ve üst/alt simge etiket adı.
      * `run`: Bağlantı veya dipnot/sonnot referansı denetlenecek `DocxRichRun` nesnesi.

  * **`_sync_table_grids(self, base_w)`**
    * **İşlevi:** Gömülü çok sütunlu görsel tablo ızgaralarının genişlik ve satır yüksekliğini eşitler.
    * **Parametreler:**
      * `base_w`: Metin alanının güncel piksel genişliği (`0` ise `calc_rule_width` kullanılır).

  * **`highlight_grid_search(self, query, **opts)`**
    * **İşlevi:** Görsel tablo hücreleri içindeki arama eşleşmelerini aktif tema paletiyle vurgular.
    * **Parametreler:**
      * `query`: Aranacak metin veya Regex deseni (boşsa vurgular temizlenir).
      * `opts`: `case_sensitive`, `whole_word`, `use_regex`, `turkish_insensitive` arama seçenekleri.


---

### [ib_test_docx_rich_viewer.py](ib_test_docx_rich_viewer.py)

**Modül Tanımı:** Zengin OOXML ayrıştırıcısı ve her zaman beyaz kağıt görünümlü Word Okuyucu Faz-W1 izole testleri.

#### `TestDocxRichViewerPhaseW1` (Sınıf)

Zengin OOXML ayrıştırma, beyaz kağıt çizimi ve parçalı yükleme izole testleri.

  * **`test_rich_parser_runs_shading_borders_numbering_tables_and_inline_image(self)`**
    * **İşlevi:** Ayrıştırıcının şerit, run rengi, alt çizgi, mavi kutu tablo ve yerinde görseli koruduğunu doğrular.

  * **`test_docx_viewer_white_paper_background_and_rich_tags(self)`**
    * **İşlevi:** Word okuyucunun beyaz kağıt zemin, renkli run tag'leri, akıllı TOC ve aramayı uyguladığını test eder.

  * **`test_rich_renderer_chunked_large_document_and_cancel(self)`**
    * **İşlevi:** 120 blok üstü belgelerde parçalı yüklemenin kalan satırları çizdiğini ve cancel() durdurmasını doğrular.

  * **`test_preview_pane_renders_white_paper_rich_docx_and_truncation(self)`**
    * **İşlevi:** Sağ ön izleme panelinin beyaz kağıt zemin, renkli şerit/kutu, görsel ve kırpılma uyarısı ürettiğini doğrular.

  * **`test_empty_paragraphs_preserved_between_blocks_and_trimmed_at_end(self)`**
    * **İşlevi:** ENTER ile bırakılan boş satırların gövde ve tablo hücresinde korunup sondaki artık boşlukların temizlendiğini doğrular.

  * **`test_table_border_rule_line_uses_thin_configurable_pixel_thickness(self)`**
    * **İşlevi:** Tablo çerçeve çizgilerinin ince (1 px) ve TABLE_BORDER_THICKNESS_PX ile yapılandırılabilir olduğunu doğrular.

  * **`test_left_only_table_border_renders_left_vertical_bar_without_top_bottom_rules(self)`**
    * **İşlevi:** Yalnızca sol kırmızı kenarlıklı tablonun alt/üst yatay çizgi yerine sol dikey çizgiyle çizildiğini doğrular.

  * **`test_comparison_renderer_shares_thin_borders_left_only_border_and_blank_lines(self)`**
    * **İşlevi:** Karşılaştırma penceresinin ortak ince çizgi, yön bazlı sol kenarlık ve ENTER boş satırlarını koruduğunu doğrular.

  * **`test_border_sz_thickness_applied_to_table_and_paragraph_in_viewer_and_diff(self)`**
    * **İşlevi:** Word w:sz kenarlık kalınlıklarının Okuyucu ve Karşılaştırma pencerelerine piksel olarak yansıdığını doğrular.

  * **`test_alternate_content_and_grouped_multi_pic_drawings_rendered_inline(self)`**
    * **İşlevi:** `<mc:AlternateContent>` (`<mc:Choice>`) ve tek `<w:drawing>` içindeki çoklu `<pic:pic>` görsellerinin yerinde çizilip 'Gömülü Görseller' bölümü oluşturmadığını doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_rich_sample_docx(out_path)`**
  * **İşlevi:** Renkli şerit başlık, run içi kırmızı kelime, mor alt çizgi, mavi kutu tablo ve yerinde görsel içeren .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici test `.docx` dosyasının tam yolu.


---

### [ib_docx_rich_diff.py](ib_docx_rich_diff.py)

**Modül Tanımı:** Zengin Word (.docx) karşılaştırma penceresi için yapısal blok, tablo içi paragraf ve kelime fark motoru.

#### `RichDiffItem` (Sınıf)

Düzleştirilmiş zengin Word paragrafını yön bazlı tablo kenarlıkları, boş satır sayısı ve bölüm bağlamıyla taşır.

#### `DocxRichDiffRow` (Sınıf)

İki zengin Word belgesi arasında eşleşmiş, eklenmiş, silinmiş veya değişmiş tek paragraf satırını tutar.

#### `DocxRichDiffResult` (Sınıf)

Zengin Word karşılaştırmasının tüm satırlarını, medya farklarını ve özet istatistiklerini taşır.

#### Bağımsız Fonksiyonlar

* **`_paragraph_has_content(para)`**
  * **İşlevi:** Paragrafın görüntülenebilir metin veya satır içi görsel içerip içermediğini kontrol eder.
  * **Parametreler:**
    * `para`: İçerik kontrolü yapılacak `DocxRichParagraph` paragraf nesnesi.

* **`_paragraph_display_text(para)`**
  * **İşlevi:** Paragraf run metinlerini karakter ofsetlerini koruyacak biçimde birebir birleştirir.
  * **Parametreler:**
    * `para`: Run metinleri birleştirilecek `DocxRichParagraph` paragraf nesnesi.

* **`flatten_rich_document(doc)`**
  * **İşlevi:** Zengin belge öğelerini yön bazlı kenarlık renk/kalınlıkları ve görsel boş satır bilgisiyle düz listeye çevirir.
  * **Parametreler:**
    * `doc`: Düzleştirilecek `DocxRichDocument` nesnesi (veya `None`).

* **`_build_media_hash_map(doc)`**
  * **İşlevi:** Belge içi arşiv görsel yollarını SHA-256 içerik özetleriyle eşler.
  * **Parametreler:**
    * `doc`: Medya özetleri çıkarılacak `DocxRichDocument` nesnesi.

* **`_build_item_match_key(item, media_hash_map)`**
  * **İşlevi:** Düzleştirilmiş öğe için kaymalara dayanıklı yapısal + içerik eşleştirme anahtarı üretir.
  * **Parametreler:**
    * `item`: Anahtarı üretilecek `RichDiffItem` öğesi.
    * `media_hash_map`: Arşiv görsel yolu ile SHA-256 özetini eşleştiren sözlük.

* **`_pair_similarity(old_item, new_item)`**
  * **İşlevi:** İki düzleştirilmiş paragraf arasındaki metin ve yapısal bağlam benzerliğini [0, 1] aralığında ölçer.
  * **Parametreler:**
    * `old_item`: Eski sürümden gelen `RichDiffItem` paragraf öğesi.
    * `new_item`: Yeni sürümden gelen `RichDiffItem` paragraf öğesi.

* **`_emit_gap_pairs(old_items, new_items, o_start, o_end, n_start, n_end, out)`**
  * **İşlevi:** Eşleştirilmiş dayanak noktaları arasındaki küçük boşlukları sırayla replace/delete/insert olarak doldurur.
  * **Parametreler:**
    * `old_items`: Eski belgeye ait düzleştirilmiş `RichDiffItem` listesi.
    * `new_items`: Yeni belgeye ait düzleştirilmiş `RichDiffItem` listesi.
    * `o_start`: Eski liste boşluk başlangıç indeksi.
    * `o_end`: Eski liste boşluk bitiş indeksi (hariç).
    * `n_start`: Yeni liste boşluk başlangıç indeksi.
    * `n_end`: Yeni liste boşluk bitiş indeksi (hariç).
    * `out`: Üretilen `(op, old_idx, new_idx)` demetlerinin ekleneceği çıktı listesi.

* **`_align_replace_hunk(old_items, new_items, i1, i2, j1, j2)`**
  * **İşlevi:** SequenceMatcher replace bloğundaki paragrafları benzerlik odaklı olarak hizalar.
  * **Parametreler:**
    * `old_items`: Eski belgeye ait düzleştirilmiş `RichDiffItem` listesi.
    * `new_items`: Yeni belgeye ait düzleştirilmiş `RichDiffItem` listesi.
    * `i1`: Eski belge hunk başlangıç indeksi.
    * `i2`: Eski belge hunk bitiş indeksi (hariç).
    * `j1`: Yeni belge hunk başlangıç indeksi.
    * `j2`: Yeni belge hunk bitiş indeksi (hariç).

* **`_single_side_rich_diff(doc, is_old, include_media)`**
  * **İşlevi:** Yalnızca tek sürümü bulunan zengin Word belgesi için tümü silindi/eklendi fark sonucu üretir.
  * **Parametreler:**
    * `doc`: Ayrıştırılmış tek taraflı `DocxRichDocument` belgesi.
    * `is_old`: Belgenin silinmiş eski sürüm (`True`) ya da yeni sürüm (`False`) olduğunu belirten bayrak.
    * `include_media`: Gömülü medya farklarının sonuca dahil edilip edilmeyeceği.

* **`compute_docx_rich_diff(old_path, new_path, include_media)`**
  * **İşlevi:** İki Word (.docx) sürümünü zengin paragraf, tablo hücresi, kelime span'i ve medya bazında karşılaştırır.
  * **Parametreler:**
    * `old_path`: Karşılaştırılacak eski `.docx` dosyasının tam yolu.
    * `new_path`: Karşılaştırılacak güncel `.docx` dosyasının tam yolu.
    * `include_media`: Gömülü görsel ve medya farklarının hesaplanıp hesaplanmayacağı.





---

### [ib_test_docx_rich_diff.py](ib_test_docx_rich_diff.py)

**Modül Tanımı:** Zengin yapısal Word (.docx) fark motoru (Faz-C1) için izole birim testleri.

#### `TestDocxRichDiffPhaseC1` (Sınıf)

Zengin Word fark motoru Faz-C1 için izole birim ve regresyon testleri.

  * **`test_flatten_rich_document_preserves_cell_paragraphs_box_and_aux(self)`**
    * **İşlevi:** Tablo içi paragrafların ' / ' ile birleştirilmediğini ve kutu/tablo/üstbilgi bağlamının korunduğunu doğrular.

  * **`test_single_bullet_edit_in_blue_box_isolates_change_and_word_spans(self)`**
    * **İşlevi:** Mavi kutu içindeki 4 paragraftan yalnızca değişen maddenin replace işaretlendiğini doğrular.

  * **`test_table_insertion_above_multi_col_table_preserves_alignment(self)`**
    * **İşlevi:** Çok sütunlu tablonun üstüne yeni kutu eklendiğinde alttaki değişmeyen hücrelerin equal kaldığını doğrular.

  * **`test_smart_replace_hunk_handles_insert_before_edited_bullet(self)`**
    * **İşlevi:** Değiştirilen bir maddenin hemen üstüne yeni madde eklendiğinde kayma olmadan eşleşme yapıldığını doğrular.

  * **`test_media_diff_sha256_rename_unchanged_and_changed_media(self)`**
    * **İşlevi:** Aynı SHA-256 görselin isim kaymasında unchanged, içerik değişiminde ise changed raporlandığını doğrular.

  * **`test_identical_single_side_missing_corrupt_zip_and_encrypted_ole2(self)`**
    * **İşlevi:** Aynı belge, tek taraflı, eksik dosya, bozuk ZIP ve şifreli OLE2 hata durumlarını doğrular.

#### `TestDocxRichDiffRendererPhaseC2` (Sınıf)

Beyaz kağıt zengin Yan Yana ve Birleşik fark çizicisi Faz-C2 testleri.

  * **`test_slice_runs_with_spans_splits_formatted_runs_accurately(self)`**
    * **İşlevi:** Biçimli run parçalarının kelime içi span aralıklarında karakter kaybı olmadan bölündüğünü doğrular.

  * **`test_iter_filtered_rich_rows_collapses_equals_and_emits_table_ctx_hint(self)`**
    * **İşlevi:** Sadece Değişenler akışının değişmeyenleri daraltıp tablo bağlam ipucunu çıkardığını doğrular.

  * **`test_renderer_side_by_side_white_paper_color_priority_marks_and_pad(self)`**
    * **İşlevi:** Yan Yana çizicide beyaz kağıt, diff/belge renk önceliği, kelime vurgusu, pad ve markları doğrular.

  * **`test_renderer_unified_only_changed_context_and_zoom_callback(self)`**
    * **İşlevi:** Birleşik çizicide Sadece Değişenler bağlam başlığını, kelime etiketlerini ve Ctrl+Scroll zoom'u doğrular.

#### `TestDocxRichDiffIntegrationPhaseC3` (Sınıf)

VersionDiffPreviewDialog zengin entegrasyon, 2 MB+ arka plan yükleme ve HTML raporu testleri.

  * **`test_version_diff_dialog_rich_white_paper_zoom_and_modes(self)`**
    * **İşlevi:** Karşılaştırma penceresinin beyaz kağıt zengin görünümü, zoom ve sekme geçişlerini doğrular.

  * **`test_version_diff_dialog_async_large_docx_and_early_cancel(self)`**
    * **İşlevi:** 2 MB üstü Word belgelerinde arka plan hesaplamasını ve erken pencere kapatmada güvenli iptali doğrular.

  * **`test_html_diff_report_with_rich_diff_result_preserves_box_and_xss(self)`**
    * **İşlevi:** HTML raporunun DocxRichDiffResult ile kutu renklerini, kelime vurgusunu ve XSS kaçışını koruduğunu doğrular.

  * **`test_version_diff_dialog_encrypted_offline_and_zoom_reset(self)`**
    * **İşlevi:** Şifreli .docx, çevrimdışı eksik dosya, zoom sıfırlama ve değişiklik atlama döngüsünü doğrular.

  * **`test_version_diff_dialog_bw_monochrome_toggle_side_by_side_and_unified(self)`**
    * **İşlevi:** 'S/B Metin' düğmesinin Yan Yana ve Birleşik görünümlerde belge renklerini siyah-beyaza çevirip diff vurgularını koruduğunu doğrular.




#### Bağımsız Fonksiyonlar

* **`_write_rich_docx(out_path, body_xml, headers, media_files)`**
  * **İşlevi:** Geçici dizinde tema, stil, numaralandırma, tablo, üstbilgi ve medya içeren gerçek .docx üretir.
  * **Parametreler:**
    * `out_path`: Üretilecek geçici `.docx` dosyasının yolu.
    * `body_xml`: `<w:body>` içine yerleştirilecek OOXML içerik dizesi.
    * `headers`: Üstbilgi olarak eklenecek metinlerin isteğe bağlı listesi.
    * `media_files`: Dosya adı -> bayt içeriği biçimindeki medya sözlüğü.

* **`_blue_box_xml(bullets, title)`**
  * **İşlevi:** Tek sütunlu açık mavi kutu tablo ve içinde çoklu madde paragrafları üretir.
  * **Parametreler:**
    * `bullets`: Kutu içine eklenecek madde metinleri listesi.
    * `title`: Kutu üst başlık paragrafı metni.

* **`_table_2x2_xml(rows_data)`**
  * **İşlevi:** Çok sütunlu 2x2 tablo XML'i üretir.
  * **Parametreler:**
    * `rows_data`: Satır ve hücre metinlerini tutan iki boyutlu liste.

* **`_inline_image_xml(rel_id)`**
  * **İşlevi:** Belge içi <w:drawing> görsel paragrafı üretir.
  * **Parametreler:**
    * `rel_id`: Görseli belge ilişkisine bağlayan `rId` kimliği.


---

### [ib_version_diff_docx_rich_styles.py](ib_version_diff_docx_rich_styles.py)

**Modül Tanımı:** Beyaz kağıt zengin Word karşılaştırma çizicisi için renk sabitleri, filtre yardımcıları ve tk.Text stil etiketleri.

#### Bağımsız Fonksiyonlar

* **`pick_safe_font_family(raw_family, widget)`**
  * **İşlevi:** Belgeden gelen yazı tipini sistemde kurulu gerçek fontla veya uyumlu yedeğiyle eşleştirir.
  * **Parametreler:**
    * `raw_family`: Belgeden okunan ham yazı tipi aile adı.
    * `widget`: Kurulu fontları sorgulamak için kullanılan isteğe bağlı Tkinter bileşeni.

* **`clamp_diff_font_size(font_size)`**
  * **İşlevi:** Yazı boyutunu okunaklı beyaz kağıt aralığında (9..22 pt) sınırlar.
  * **Parametreler:**
    * `font_size`: Sınırlandırılacak temel punto cinsinden yazı boyutu.

* **`iter_filtered_rich_rows(rows, only_changed)`**
  * **İşlevi:** Sadece Değişenler modunda değişmeyen satırları daraltır ve tablo bağlam başlıklarını ekler.
  * **Parametreler:**
    * `rows`: Karşılaştırma sonucunda elde edilen `DocxRichDiffRow` listesi.
    * `only_changed`: `True` ise ardışık değişmeyen satırları gizleyip tablo bağlam başlıklarını ekler.

* **`slice_runs_with_spans(runs, word_spans)`**
  * **İşlevi:** Paragraf run parçalarını karakter ofsetleri boyunca kelime fark aralıklarına göre alt parçalara böler.
  * **Parametreler:**
    * `runs`: Paragrafa ait `DocxRichRun` parçalarının listesi.
    * `word_spans`: Değişen/eklenen/silinen kelimelerin `(başlangıç, bitiş)` karakter aralıkları.

* **`estimate_visual_lines(item, chars_per_line)`**
  * **İşlevi:** Eksik taraf dolgusunun karşı blok yüksekliğini yakalaması için yaklaşık satır sayısını hesaplar.
  * **Parametreler:**
    * `item`: Yüksekliği tahmin edilecek `RichDiffItem` öğesi (veya `None`).
    * `chars_per_line`: Satır kaydırma tahmini için satır başına ortalama karakter sayısı.

* **`init_diff_widget_state(tb, font_size, owner)`**
  * **İşlevi:** Hedef tk.Text bileşeninin beyaz kağıt ayarlarını, önbelleğini ve ortak kenarlık yöneticisini hazırlar.
  * **Parametreler:**
    * `tb`: Stil ve anlamsal etiketlerin uygulanacağı `tk.Text` bileşeni.
    * `font_size`: Uygulanacak temel yazı boyutu (pt).
    * `owner`: Kenarlık eşitleme zamanlayıcılarının bağlanacağı sahip pencere (isteğe bağlı).

* **`get_para_tag(tb, cache, justify, lmargin1, lmargin2, rmargin, sp1, sp3, bg_hex)`**
  * **İşlevi:** Paragraf hizalama, girinti, boşluk ve arka plan rengi etiketini önbellekten döndürür.
  * **Parametreler:**
    * `tb`: Etiketin yapılandırılacağı `tk.Text` bileşeni.
    * `cache`: Bileşene ait stil etiket önbelleği sözlüğü.
    * `justify`: Paragraf metin hizalaması (`left`, `center`, `right`).
    * `lmargin1`: İlk satır sol kenar boşluğu (piksel).
    * `lmargin2`: Kaydırılan sonraki satırların sol kenar boşluğu (piksel).
    * `rmargin`: Paragraf sağ kenar boşluğu (piksel).
    * `sp1`: Paragraf öncesi dikey boşluk (piksel).
    * `sp3`: Paragraf sonrası dikey boşluk (piksel).
    * `bg_hex`: Paragraf veya kutu/fark arka plan rengi (`#rrggbb`).

* **`get_run_tag(tb, cache, run, base_size, heading_level, is_visual_heading, base_bg, suppress_highlight, monochrome_text)`**
  * **İşlevi:** Tek bir metin parçasının font, boyut, biçim ve belge/fark arka plan rengi etiketini döndürür.
  * **Parametreler:**
    * `tb`: Etiketin yapılandırılacağı `tk.Text` bileşeni.
    * `cache`: Bileşene ait stil etiket önbelleği sözlüğü.
    * `run`: Biçimlendirilecek `DocxRichRun` parçası.
    * `base_size`: Çizicinin temel yazı boyutu (pt).
    * `heading_level`: Varsa belgedeki yapısal başlık seviyesi (0..6).
    * `is_visual_heading`: Görsel özelliklerle başlık sayılıp sayılmadığı.
    * `base_bg`: Paragraf veya fark satırından devralınan arka plan rengi.
    * `suppress_highlight`: Fark satırlarında belgenin kendi metin vurgusunu bastırma bayrağı.
    * `monochrome_text`: `True` ise belge metin renklerini ve metin vurgu dolgularını siyah-beyaza indirger.

* **`get_word_diff_tag(tb, cache, run, word_mode, base_size, heading_level, is_visual_heading)`**
  * **İşlevi:** Kelime içi silme (koyu kırmızı + üstü çizili) veya ekleme (koyu yeşil + kalın) etiketini döndürür.
  * **Parametreler:**
    * `tb`: Etiketin yapılandırılacağı `tk.Text` bileşeni.
    * `cache`: Bileşene ait stil etiket önbelleği sözlüğü.
    * `run`: Üzerine kelime vurgusu uygulanacak `DocxRichRun` parçası.
    * `word_mode`: Vurgu türü (`del` veya `ins`).
    * `base_size`: Çizicinin temel yazı boyutu (pt).
    * `heading_level`: Varsa yapısal başlık seviyesi.
    * `is_visual_heading`: Görsel başlık bayrağı.

* **`insert_rule_line(tb, cache, color_hex, lmargin, rmargin, sp1, sp3, thickness_px, align)`**
  * **İşlevi:** Paylaşımlı kenarlık yöneticisi üzerinden paragraf alt çizgisi veya tablo kenarlığı ekler.
  * **Parametreler:**
    * `tb`: Yatay çizginin ekleneceği `tk.Text` bileşeni.
    * `cache`: Bileşene ait stil etiket önbelleği sözlüğü.
    * `color_hex`: Yatay çizgi rengi (`#rrggbb`).
    * `lmargin`: Çizginin sol girintisi (piksel).
    * `rmargin`: Çizginin sağ girintisi (piksel).
    * `sp1`: Çizgi öncesi boşluk (piksel).
    * `sp3`: Çizgi sonrası boşluk (piksel).
    * `thickness_px`: Çizginin piksel kalınlığı (`None` ise `TABLE_BORDER_THICKNESS_PX` kullanılır).
    * `align`: Satır içi pencere dikey hizalaması (`top`, `center`, `bottom`).


---

### [ib_version_diff_docx_rich.py](ib_version_diff_docx_rich.py)

**Modül Tanımı:** Karşılaştırma penceresi için her zaman beyaz kağıt zeminde zengin Word (.docx) Yan Yana ve Birleşik fark çizicisi.

#### `DocxRichDiffRenderer` (Sınıf)

Zengin Word karşılaştırmalarını koyu çerçeve içinde beyaz kağıt zeminle tk.Text'e çizer.

  * **`__init__(self, owner)`**
    * **İşlevi:** Çiziciyi sahip pencere ve görsel/etiket önbellekleriyle başlatır.
    * **Parametreler:**
      * `owner`: Çiziciyi oluşturan üst pencere veya sahip bileşen.

  * **`create_side_by_side_widgets(self, parent_frame, font_size, on_zoom)`**
    * **İşlevi:** Yan yana beyaz kağıt metin panellerini, senkron kaydırmayı ve Ctrl+Scroll zoom'u kurar.
    * **Parametreler:**
      * `parent_frame`: Metin panellerinin yerleştirileceği üst çerçeve.
      * `font_size`: Başlangıç yazı boyutu (pt).
      * `on_zoom`: `Ctrl+MouseWheel` veya `Ctrl+/-/0` tetiklendiğinde çağrılacak yön fonksiyonu.

  * **`create_unified_widget(self, parent_frame, font_size, on_zoom)`**
    * **İşlevi:** Birleşik beyaz kağıt metin panelini, dikey kaydırmayı ve Ctrl+Scroll zoom'u kurar.
    * **Parametreler:**
      * `parent_frame`: Metin panelinin yerleştirileceği üst çerçeve.
      * `font_size`: Başlangıç yazı boyutu (pt).
      * `on_zoom`: `Ctrl+MouseWheel` veya `Ctrl+/-/0` tetiklendiğinde çağrılacak yön fonksiyonu.

  * **`_bind_zoom_events(self, widget, on_zoom)`**
    * **İşlevi:** Ctrl+Fare tekerleği ve Ctrl+/-/0 yakınlaştırma kısayollarını metin paneline bağlar.
    * **Parametreler:**
      * `widget`: Kısayolların bağlanacağı hedef `tk.Text` bileşeni.
      * `on_zoom`: Yakınlaştırma yönü (`+1`, `-1`, `0`) alan geri çağrı.

  * **`_handle_zoom_event(event, on_zoom)`**
    * **İşlevi:** Fare tekerleği yönüne göre yazı boyutu büyütme veya küçültme geri çağrısını tetikler.
    * **Parametreler:**
      * `event`: Fare tekerleği Tkinter olay nesnesi (`delta` içerir).
      * `on_zoom`: Yakınlaştırma yönü alan geri çağrı.

  * **`_init_widget(self, tb, font_size)`**
    * **İşlevi:** Hedef tk.Text bileşeninin stil ve önbelleklerini hazırlayıp widget haritasına kaydeder.
    * **Parametreler:**
      * `tb`: Hazırlanacak hedef `tk.Text` bileşeni.
      * `font_size`: Uygulanacak yazı boyutu (pt).

  * **`_insert_inline_image(self, tb, docx_path, media_path, target_w, max_w)`**
    * **İşlevi:** Belge içi görseli kaynak .docx arşivinden okuyup uygun ölçekle satıra yerleştirir.
    * **Parametreler:**
      * `tb`: Görselin gömüleceği hedef `tk.Text` bileşeni.
      * `docx_path`: Görseli barındıran kaynak `.docx` dosyasının yolu.
      * `media_path`: `.docx` arşivi içindeki medya yolu (örn. `word/media/image1.png`).
      * `target_w`: Belgedeki hedef görsel genişliği (piksel).
      * `max_w`: Panele göre izin verilen azami görsel genişliği (piksel).

  * **`_insert_rich_item(self, tb, cache, item, row_mode, word_spans, mark_name, badge_text, docx_path, max_img_w, monochrome_text)`**
    * **İşlevi:** Tek bir zengin paragrafı/kutu maddesini belge renkleri vs. diff vurgusu önceliğiyle çizer.
    * **Parametreler:**
      * `tb`: Çizimin yapılacağı hedef `tk.Text` bileşeni.
      * `cache`: Bileşene ait stil etiket önbelleği.
      * `item`: Çizilecek düzleştirilmiş `RichDiffItem` öğesi.
      * `row_mode`: Satır durumu (`equal`, `delete`, `insert`, `replace_old`, `replace_new`).
      * `word_spans`: Değişen kelimelerin karakter aralıkları listesi.
      * `mark_name`: Gezinme atlamaları için isteğe bağlı Tk mark adı.
      * `badge_text`: Satır başı fark rozeti metni (`− `, `+ `, `~ `).
      * `docx_path`: Satır içi görsellerin okunacağı `.docx` dosya yolu.
      * `max_img_w`: Satır içi görseller için azami genişlik sınırı (piksel).
      * `monochrome_text`: `True` ise S/B Metin modunda belge renklerini ve kutu/başlık şeritlerini kaldırır.

  * **`_insert_pad_block(self, tb, opposite_item, mark_name)`**
    * **İşlevi:** Diğer tarafta eklenen veya silinen paragrafın yüksekliğini dengeleyen boşluk bloğu yazar.
    * **Parametreler:**
      * `tb`: Dolgu bloğunun ekleneceği `tk.Text` bileşeni.
      * `opposite_item`: Yüksekliği eşleştirilecek karşı taraftaki `RichDiffItem` öğesi.
      * `mark_name`: Değişiklik atlaması için isteğe bağlı Tk mark adı.

  * **`render_side_by_side(self, left_txt, right_txt, diff_result, font_size, only_changed, old_path, new_path, monochrome_text)`**
    * **İşlevi:** Zengin fark sonucunu beyaz kağıt iki panelde yan yana çizer ve atlama işaretlerini döndürür.
    * **Parametreler:**
      * `left_txt`: Eski sürümün çizileceği sol `tk.Text` bileşeni.
      * `right_txt`: Güncel sürümün çizileceği sağ `tk.Text` bileşeni.
      * `diff_result`: Karşılaştırma motorunun ürettiği `DocxRichDiffResult` nesnesi.
      * `font_size`: Uygulanacak yazı boyutu (pt).
      * `only_changed`: `True` ise değişmeyen blokları özet satırına daraltır.
      * `old_path`: Eski `.docx` dosyasının disk yolu.
      * `new_path`: Güncel `.docx` dosyasının disk yolu.
      * `monochrome_text`: `True` ise belge metinlerini siyah-beyaz çizip yalnızca fark renklerini öne çıkarır.

  * **`render_unified(self, txt, diff_result, font_size, only_changed, old_path, new_path, monochrome_text)`**
    * **İşlevi:** Zengin fark sonucunu beyaz kağıt üzerinde tek akışlı (Birleşik) görünümde çizer.
    * **Parametreler:**
      * `txt`: Birleşik akışın çizileceği hedef `tk.Text` bileşeni.
      * `diff_result`: Karşılaştırma motorunun ürettiği `DocxRichDiffResult` nesnesi.
      * `font_size`: Uygulanacak yazı boyutu (pt).
      * `only_changed`: `True` ise değişmeyen blokları özet satırına daraltır.
      * `old_path`: Eski `.docx` dosyasının disk yolu.
      * `new_path`: Güncel `.docx` dosyasının disk yolu.
      * `monochrome_text`: `True` ise belge metinlerini siyah-beyaz çizip yalnızca fark renklerini öne çıkarır.

  * **`_insert_blank_lines(self, tb, cache, count, bg_hex)`**
    * **İşlevi:** Word'de ENTER ile bırakılan boş satır aralarını aktif yazı boyutuna göre ölçekli biçimde çizer.
    * **Parametreler:**
      * `tb`: Boş satırların ekleneceği hedef `tk.Text` bileşeni.
      * `cache`: Bileşene ait stil etiket önbelleği sözlüğü.
      * `count`: Eklenecek boş satır sayısı.
      * `bg_hex`: Kutu içindeyse devralınacak arka plan rengi.


---

### [ib_docx_border_helpers.py](ib_docx_border_helpers.py)

**Modül Tanımı:** Word okuyucu, ön izleme paneli ve karşılaştırma penceresi için ortak yatay ve dikey tablo kenarlığı yöneticisi.

#### `DocxBorderManager` (Sınıf)

tk.Text üzerinde ince piksel kalınlıklı yatay çizgileri ve kaydırmaya duyarlı sol/sağ dikey kenarlıkları yönetir.

  * **`__init__(self, owner, text_widget, fallback_width)`**
    * **İşlevi:** Kenarlık yöneticisini sahip pencere, hedef Text bileşeni ve varsayılan genişlikle başlatır.
    * **Parametreler:**
      * `owner`: Zamanlayıcıların bağlanacağı sahip Tkinter penceresi.
      * `text_widget`: Kenarlıkların yerleştirileceği hedef `tk.Text` bileşeni.
      * `fallback_width`: Pencere henüz ölçülmemişken kullanılacak yedek piksel genişliği.

  * **`ensure_hooks(self)`**
    * **İşlevi:** Pencere yeniden boyutlandırma ve dikey kaydırma olaylarına bir defalık kanca kurar.

  * **`cancel(self)`**
    * **İşlevi:** Bekleyen zamanlanmış kenarlık eşitleme çağrısını iptal eder.

  * **`clear(self)`**
    * **İşlevi:** Tüm yatay/dikey kenarlık çerçevelerini, işaretleri ve etiket önbelleğini temizler.

  * **`calc_rule_width(self, lmargin, rmargin)`**
    * **İşlevi:** Metin bileşeninin iç genişliğine ve kenar boşluklarına göre yatay çizgi genişliğini (px) hesaplar.
    * **Parametreler:**
      * `lmargin`: Çizginin sol kenar boşluğu (piksel).
      * `rmargin`: Çizginin sağ kenar boşluğu (piksel).

  * **`insert_rule_line(self, color_hex, lmargin, rmargin, sp1, sp3, thickness_px, align)`**
    * **İşlevi:** Tam genişlikte net piksel kalınlıklı yatay renkli çizgi ekler ve oluşturulan çerçeveyi döndürür.
    * **Parametreler:**
      * `color_hex`: Çizgi renginin hex kodu.
      * `lmargin`: Çizginin sol kenar boşluğu (piksel).
      * `rmargin`: Çizginin sağ kenar boşluğu (piksel).
      * `sp1`: Çizgi üst dikey boşluğu (piksel).
      * `sp3`: Çizgi alt dikey boşluğu (piksel).
      * `thickness_px`: Çizginin piksel kalınlığı (`None` ise `TABLE_BORDER_THICKNESS_PX` kullanılır).
      * `align`: Satır içi pencere dikey hizalaması (`top`, `center`, `bottom`).

  * **`begin_side_border_span(self)`**
    * **İşlevi:** Sol veya sağ dikey kenarlık için metin başlangıç işaretini yerleştirip adını döndürür.

  * **`end_side_border_span(self, start_mark, left_hex, right_hex, thickness_px, left_px, right_px)`**
    * **İşlevi:** Başlangıç işareti ile mevcut son satır arasına sol ve/veya sağ dikey kenarlık çizgisini kenar kalınlığıyla ekler.
    * **Parametreler:**
      * `start_mark`: Başlangıç satırına bırakılmış Tkinter mark adı.
      * `left_hex`: Sol dikey kenarlık rengi (yoksa boş metin).
      * `right_hex`: Sağ dikey kenarlık rengi (yoksa boş metin).
      * `thickness_px`: Dikey kenarlığın piksel kalınlığı (`None` ise `TABLE_SIDE_BORDER_THICKNESS_PX` kullanılır).
      * `left_px`: Sol dikey kenarlık için yön bazlı piksel kalınlığı (isteğe bağlı).
      * `right_px`: Sağ dikey kenarlık için yön bazlı piksel kalınlığı (isteğe bağlı).

  * **`sync_rule_widths(self)`**
    * **İşlevi:** Mevcut yatay çizgi çerçevelerinin genişliğini metin alanı genişliğine göre günceller.

  * **`sync_side_borders(self)`**
    * **İşlevi:** Dikey sol/sağ kenarlık çerçevelerini görünür satır konumlarına göre yeniden konumlandırır.

  * **`sync_all(self, _event)`**
    * **İşlevi:** Yatay çizgi genişliklerini ve dikey kenarlık konumlarını birlikte günceller.
    * **Parametreler:**
      * `_event`: Tkinter `<Configure>` olayı (isteğe bağlı).

  * **`schedule_sync(self, delay_ms)`**
    * **İşlevi:** İlk yerleşim sonrası kenarlık boyut ve konumlarını güvenli biçimde zamanlar.
    * **Parametreler:**
      * `delay_ms`: Eşitleme çağrısının milisaniye cinsinden gecikmesi.

  * **`register_width_sync_callback(self, cb)`**
    * **İşlevi:** Genişlik eşitlemesi sırasında çağrılacak harici geri bildirim fonksiyonunu kaydeder.
    * **Parametreler:**
      * `cb`: Güncel `base_w` (px) parametresiyle çağrılacak geri bildirim fonksiyonu.

  * **`add_floating_overlay(self, widget, anchor_mark, align, w_px, h_px, pos_h_px, pos_v_px)`**
    * **İşlevi:** Çapa metin işaretine göre kaydırmayla senkronize yüzen görsel katmanı kaydeder.
    * **Parametreler:**
      * `widget`: Metin alanı üzerinde kaydırmayla senkronize biçimde konumlandırılacak yüzen Tkinter görsel bileşenidir (tk.Widget).
      * `anchor_mark`: Yüzen bileşenin dikey konumunun dlineinfo ile izleneceği tk.Text çapa işaretinin adıdır (str).
      * `align`: Bileşenin yatay yerleşimini belirleyen hizalama değeridir ('right', 'center' veya diğer değerlerde sol/ofset, str).
      * `w_px`: Yüzen bileşenin en az 1 piksele sabitlenerek yerleştirileceği piksel cinsinden genişliğidir (int).
      * `h_px`: Yüzen bileşenin en az 1 piksele sabitlenerek yerleştirileceği piksel cinsinden yüksekliğidir (int).
      * `pos_h_px`: Sağ veya orta hizalama seçili değilken pozitif değerlerde x konumu olarak uygulanan yatay piksel ofsetidir (int, varsayılan 0).
      * `pos_v_px`: Çapa satırının üst y konumuna eklenerek dikey yerleşimi kaydıran piksel cinsinden ofsettir (int, varsayılan 0).

  * **`sync_floating_overlays(self)`**
    * **İşlevi:** Yüzen görsel katmanlarını çapa paragraflarının görünür konumuna göre yerleştirir.


#### Bağımsız Fonksiyonlar

* **`_read_widget_px_opt(widget, name)`**
  * **İşlevi:** Tkinter bileşeninden piksel tabanlı bir yapılandırma seçeneğini güvenli biçimde okur.
  * **Parametreler:**
    * `widget`: Seçeneği okunacak Tkinter bileşeni.
    * `name`: Okunacak yapılandırma anahtarı (`padx`, `borderwidth`, `highlightthickness`).

* **`get_or_create_border_manager(owner, text_widget, fallback_width)`**
  * **İşlevi:** Aynı tk.Text bileşenine ikinci kez olay kancası takmadan paylaşımlı DocxBorderManager döndürür.
  * **Parametreler:**
    * `owner`: Zamanlayıcıların bağlanacağı sahip Tkinter penceresi.
    * `text_widget`: Paylaşımlı kenarlık yöneticisi atanacak `tk.Text` bileşeni.
    * `fallback_width`: Pencere henüz ölçülmemişken kullanılacak yedek piksel genişliği.

* **`_get_installed_font_map(widget)`**
  * **İşlevi:** Sistemde kurulu yazı tipi ailelerini küçük harf -> gerçek ad sözlüğü olarak önbellekli döndürür.
  * **Parametreler:**
    * `widget`: Kurulu font listesini sorgulamak için isteğe bağlı Tkinter kök/alt bileşeni.

* **`resolve_docx_font_family(raw_family, widget)`**
  * **İşlevi:** Belgeden gelen yazı tipini sistem fontları, Office CloudFonts veya uyumlu yedeklerle eşleştirir.
  * **Parametreler:**
    * `raw_family`: Belgeden okunan ham yazı tipi aile adı.
    * `widget`: Kurulu font listesini sorgulamak için isteğe bağlı Tkinter kök/alt bileşeni.

* **`_get_office_cloud_font_dirs()`**
  * **İşlevi:** Windows üzerinde Office CloudFonts önbellek klasöründeki font ailelerini döndürür.

* **`_add_private_font_file(font_path)`**
  * **İşlevi:** Bir font dosyasını yalnızca mevcut uygulama sürecine özel (diske dokunmadan) GDI ile yükler.
  * **Parametreler:**
    * `font_path`: Sürece özel yüklenecek `.ttf` veya `.otf` yazı tipi dosyasının tam yolu.

* **`_try_load_office_cloud_font(family_lower, widget)`**
  * **İşlevi:** İstenen font Office CloudFonts içinde varsa sürece yükleyip Tkinter ailesini döndürür.
  * **Parametreler:**
    * `family_lower`: Küçük harfe çevrilmiş hedef yazı tipi aile adı.
    * `widget`: Kurulu font listesini sorgulamak için isteğe bağlı Tkinter kök/alt bileşeni.

* **`inspect_docx_font_resolution(raw_family, widget)`**
  * **İşlevi:** Belgeden gelen yazı tipini çözümleyip (eşlenen_font_adı, eşleşme_kaynağı) demeti döndürür.
  * **Parametreler:**
    * `raw_family`: Belgeden okunan ham yazı tipi ailesi adı.
    * `widget`: Kurulu fontları sorgulamak için isteğe bağlı Tkinter bileşeni.

* **`apply_grid_cell_borders(cell_frame, cell, tbl, local_r, col_start, eff_bg, zoom_scale, theme_key, pal, prev_row_bottom_hex, prev_col_right_hex)`**
  * **İşlevi:** Görsel tablo hücresinin 4 kenarına kendi renk ve piksel kalınlığında kenarlık şeritleri yerleştirir.
  * **Parametreler:**
    * `cell_frame`: Dört kenarlık şeridinin ve iç içerik çerçevesinin paketleneceği ana hücre Tkinter çerçevesidir (tk.Frame).
    * `cell`: Kenarlık renkleri, piksel kalınlıkları ve açık kenarlık bayrağı okunacak tablo hücresi (DocxRichCell) nesnesidir.
    * `tbl`: Hücrede kenarlık rengi boşken varsayılan kenarlığın uygulanıp uygulanmayacağını belirlemek için açık kenarlık bayrağı okunan tablo (DocxRichTable) nesnesidir.
    * `local_r`: Çizilen tablo dilimindeki 0-tabanlı yerel satır dizinidir ve sıfırdan büyükken üst kenarlık tekrarını engellemek için kullanılır (int).
    * `col_start`: Hücrenin 0-tabanlı başlangıç sütun dizinidir ve sıfırdan büyükken sol kenarlık tekrarını engellemek için kullanılır (int).
    * `eff_bg`: Kenarlık şeritlerinin içine oluşturulan içerik çerçevesine uygulanacak etkin arka plan renk kodudur (str).
    * `zoom_scale`: Her kenarın piksel kalınlığını 1 ile 10 piksel aralığında ölçeklemek için kullanılan yakınlaştırma katsayısıdır (float).
    * `theme_key`: Kenarlık renklerinin kontrastını aktif okuma temasına göre uyarlamak için kullanılan tema anahtarıdır (str).
    * `pal`: Varsayılan tablo kenarlığı ('tbl_border') ve kağıt arka planı ('paper_bg') renklerini içeren tema paleti sözlüğüdür (dict).
    * `prev_row_bottom_hex`: Bir üst satırın ham alt kenarlık renk kodudur ve bu hücrenin üst kenarlığıyla eşleştiğinde çift çizgiyi önler (str, varsayılan "").
    * `prev_col_right_hex`: Bir sol sütunun ham sağ kenarlık renk kodudur ve bu hücrenin sol kenarlığıyla eşleştiğinde çift çizgiyi önler (str, varsayılan "").

* **`detect_uniform_grid_border(tbl, row_indices, zoom_scale, theme_key, pal)`**
  * **İşlevi:** Tablo dilimindeki tüm kenarlıklar tek renk/kalınlıktaysa (renk, px, üst, alt, sol, sağ) döndürür; değilse None verir.
  * **Parametreler:**
    * `tbl`: Kenarlık tekdüzeliği denetlenecek satırları ve açık kenarlık bayrağını barındıran tablo (DocxRichTable) nesnesidir.
    * `row_indices`: Tablo içinde kenarlık tutarlılığı denetlenecek satır diliminin 0-tabanlı satır dizinleri listesidir (List[int]).
    * `zoom_scale`: Karşılaştırma öncesinde kenarlık kalınlıklarını 1 ile 10 piksel aralığında ölçekleyen yakınlaştırma katsayısıdır (float).
    * `theme_key`: Kenarlık renklerini karşılaştırma öncesinde aktif okuma temasına uyarlamak için kullanılan tema anahtarıdır (str).
    * `pal`: Kağıt arka planı ('paper_bg') ve varsayılan tablo kenarlığı ('tbl_border') renklerini sağlayan tema paleti sözlüğüdür (dict).


---

### [ib_docx_viewer_helpers.py](ib_docx_viewer_helpers.py)

**Modül Tanımı:** Word (.docx) okuyucu yardımcı metin toplama, çizim ve dosya açma köprü fonksiyonları.

#### Bağımsız Fonksiyonlar

* **`_collect_rich_plain_text(rich_doc)`**
  * **İşlevi:** Zengin Word belgesindeki paragraf ve çok-paragraflı tablo hücrelerinden temiz düz metin çıkarır.
  * **Parametreler:**
    * `rich_doc`: Düz metin çıkarılacak `DocxRichDocument` nesnesi.

* **`render_docx_to_text(text_widget, doc, docx_path, font_size, max_blocks, max_images, img_max_w, photo_refs)`**
  * **İşlevi:** Ayrıştırılmış Word belgesini başlık, liste, tablo, ek bölüm ve gömülü görsellerle metin alanına çizer.
  * **Parametreler:**
    * `text_widget`: İçeriğin çizileceği `tk.Text` veya `CTkTextbox` bileşeni.
    * `doc`: Ayrıştırılmış `DocxDocument` nesnesi.
    * `docx_path`: Gömülü görsellerin okunacağı `.docx` dosya yolu.
    * `font_size`: Metin ve başlıklar için temel yazı tipi boyutu.
    * `max_blocks`: Ön izleme için çizilecek maksimum blok sınırı (`None` ise tamamı).
    * `max_images`: Metin sonuna eklenecek maksimum görsel sayısı.
    * `img_max_w`: Gömülü görsellerin ölçekleneceği maksimum piksel genişliği.
    * `photo_refs`: `PhotoImage` referanslarının çöp toplamadan korunması için liste.

* **`open_docx_item_in_viewer(app, item_info)`**
  * **İşlevi:** Ana tabloda seçilen yerel veya MTP cihazındaki Word (.docx) dosyasını dahili okuyucuda açar.
  * **Parametreler:**
    * `item_info`: Seçili dosya öğesinin ad/yol meta veri sözlüğü.

* **`is_safe_hyperlink_url(url)`**
  * **İşlevi:** Verilen köprü URL'sinin yalnızca güvenli (http, https, mailto) şemada ve kontrol karaktersiz olduğunu doğrular.
  * **Parametreler:**
    * `url`: Güvenlik denetiminden geçirilecek köprü URL metni.

* **`open_safe_hyperlink(url, parent)`**
  * **İşlevi:** Güvenli şema doğrulamasından geçen Word belgesi köprüsünü varsayılan tarayıcı veya posta istemcisinde açar.
  * **Parametreler:**
    * `url`: Açılacak hedef köprü URL adresi.
    * `parent`: Güvenli olmayan URL uyarısının bağlanacağı üst pencere (`None` ise uyarı penceresi açılmaz).

* **`_append_table_plain_text(tbl, lines)`**
  * **İşlevi:** Tablo ve iç içe alt tablolardaki tüm metinleri belge sırasıyla düz metin listesine ekler.
  * **Parametreler:**
    * `tbl`: Metinleri çıkarılacak `DocxRichTable` nesnesi.
    * `lines`: Çıkarılan satırların ekleneceği hedef metin listesi.

* **`load_docx_sidebar_width(db, min_width, default_width, max_width)`**
  * **İşlevi:** Veritabanından kayıtlı Word okuyucu sol panel genişliğini güvenli sınırlar içinde okur.
  * **Parametreler:**
    * `db`: Kayıtlı sol panel genişliği ayarının okunacağı veritabanı nesnesidir ve boşsa varsayılan genişlik döndürülür.
    * `min_width`: Okunan sol panel genişliğinin altına düşemeyeceği piksel cinsinden alt sınırdır (int, varsayılan 180).
    * `default_width`: Veritabanı yokken veya kayıtlı ayar okunamadığında döndürülecek piksel cinsinden varsayılan sol panel genişliğidir (int, varsayılan 270).
    * `max_width`: Okunan sol panel genişliğinin aşamayacağı piksel cinsinden üst sınırdır (int, varsayılan 620).

* **`save_docx_sidebar_width(db, width, min_width, max_width)`**
  * **İşlevi:** Word okuyucu sol panel genişliğini güvenli sınırlar içinde veritabanına kalıcı olarak kaydeder.
  * **Parametreler:**
    * `db`: Sınırlandırılmış sol panel genişliğinin kalıcı ayar olarak yazılacağı veritabanı nesnesidir.
    * `width`: Alt ve üst sınırlar arasına sıkıştırılıp veritabanına kaydedilecek piksel cinsinden hedef sol panel genişliğidir (int).
    * `min_width`: Kaydedilecek sol panel genişliği için piksel cinsinden izin verilen alt sınırdır (int, varsayılan 180).
    * `max_width`: Kaydedilecek sol panel genişliği için piksel cinsinden izin verilen üst sınırdır (int, varsayılan 620).

* **`measure_docx_sidebar_width(paned, toc_frame, min_width, max_width)`**
  * **İşlevi:** PanedWindow sash konumundan veya panel genişliğinden geçerli sol panel genişliğini ölçer.
  * **Parametreler:**
    * `paned`: Bölme çizgisi (sash) konumu üzerinden sol panel genişliğini ölçmek için kullanılan tk.PanedWindow bileşenidir.
    * `toc_frame`: PanedWindow içinde varlığı doğrulanan ve yedek olarak winfo_width() ile genişliği ölçülen sol İçindekiler paneli çerçevesidir.
    * `min_width`: Ölçülen sol panel genişliğinin geçerli kabul edilmesi için gereken piksel cinsinden alt sınırdır (int, varsayılan 180).
    * `max_width`: Ölçülen sol panel genişliğinin üstten sınırlandırılacağı piksel cinsinden azami değerdir (int, varsayılan 620).


---

### [ib_py_symbol_resolver.py](ib_py_symbol_resolver.py)

**Modül Tanımı:** Python editörü için tek dosya içi AST sembol konumu, yerel kapsam ve modül yolu çözümleyicisi.

#### Bağımsız Fonksiyonlar

* **`extract_identifier_at_position(line_text, col)`**
  * **İşlevi:** Satır ve 0-tabanlı sütun konumundaki Python sembolünü, sınırlarını ve varsa nokta öncesi niteleyicisini döndürür.
  * **Parametreler:**
    * `line_text`: Çözümlenecek kaynak kod satırının metni.
    * `col`: İmlecin satır içindeki 0-tabanlı sütun konumu.

* **`_find_definition_regex_fallback(code, symbol_name)`**
  * **İşlevi:** Geçici sözdizimi hatası durumunda regex ile def/async def/class tanım satırını bulur.
  * **Parametreler:**
    * `code`: Arama yapılacak Python kaynak kod metni.
    * `symbol_name`: Tanımı aranan fonksiyon veya sınıf adı.

* **`_get_enclosing_class_node(tree, cursor_line)`**
  * **İşlevi:** Verilen satır numarasını kapsayan en içteki ast.ClassDef düğümünü döndürür.
  * **Parametreler:**
    * `tree`: Ayrıştırılmış AST sözdizimi ağacı.
    * `cursor_line`: 1-tabanlı imleç satır numarası.

* **`_get_enclosing_function_nodes(tree, cursor_line)`**
  * **İşlevi:** Verilen satır numarasını kapsayan FunctionDef/AsyncFunctionDef düğümlerini en içten en dışa sıralı döndürür.
  * **Parametreler:**
    * `tree`: Ayrıştırılmış AST sözdizimi ağacı.
    * `cursor_line`: 1-tabanlı imleç satır numarası.

* **`_find_target_name_in_expr(target_expr, symbol_name)`**
  * **İşlevi:** Atama/döngü hedef ifadesinde (Name, Tuple, List, Starred) aranan değişken adını bulursa AST düğümünü döndürür.
  * **Parametreler:**
    * `target_expr`: İncelenecek AST hedef ifade düğümü.
    * `symbol_name`: Aranan değişken sembol adı.

* **`_collect_bindings_in_stmts(stmts, symbol_name, out)`**
  * **İşlevi:** Deyim listesinde (alt fonksiyon/sınıf gövdelerine girmeden) sembolün yerel/blok tanımlarını toplar.
  * **Parametreler:**
    * `stmts`: İncelenecek AST deyim düğümleri listesi.
    * `symbol_name`: Aranan sembol adı.
    * `out`: Bulunan `(satır, sütun, tür)` kayıtlarının ekleneceği liste.

* **`_find_local_binding_in_function(func_node, symbol_name)`**
  * **İşlevi:** Tek bir fonksiyon/metot kapsamında (parametreler ve yerel/blok atamaları dahil) ilk tanım konumunu döndürür.
  * **Parametreler:**
    * `func_node`: Kapsamı incelenecek AST fonksiyon düğümü.
    * `symbol_name`: Aranan yerel değişken veya parametre adı.

* **`_find_self_attr_in_class(cls_node, attr_name)`**
  * **İşlevi:** Sınıf metotlarında (öncelikle __init__ içinde) self.<attr> veya cls.<attr> atamasının tanım satırını bulur.
  * **Parametreler:**
    * `cls_node`: İncelenecek AST sınıf düğümü.
    * `attr_name`: Aranan `self`/`cls` öznitelik adı.

* **`find_definition_in_code(code, symbol_name, cursor_line, qualifier)`**
  * **İşlevi:** Verilen Python kaynak kodunda sembolün (metot, fonksiyon, sınıf, yerel/parametre değişken, sınıf sabiti veya self özniteliği) tanım satırını bulur.
  * **Parametreler:**
    * `code`: Arama yapılacak Python kaynak kod metni.
    * `symbol_name`: Tanımı aranan sembol adı.
    * `cursor_line`: Kapsam çözümü için 1-tabanlı imleç satır numarası.
    * `qualifier`: Nokta öncesi niteleyici ad (`self`, sınıf veya modül adı).

* **`_extract_imports_and_bases(code, cursor_line)`**
  * **İşlevi:** Kod içindeki import/from-import eşlemelerini ve aktif sınıfın temel (Mixin) sınıflarını çıkarır.
  * **Parametreler:**
    * `code`: İncelenecek Python kaynak kod metni.
    * `cursor_line`: Aktif sınıfı belirlemek için 1-tabanlı imleç satır numarası.

* **`resolve_local_module_file(module_str, current_file_path, level)`**
  * **İşlevi:** Proje içi Python modül adını (örn. ib_core.ib_models) mevcut dosya konumuna göre yerel .py yoluna çözümler.
  * **Parametreler:**
    * `module_str`: Noktalı Python modül yolu metni.
    * `current_file_path`: Referans alınan aktif `.py` dosya yolu.
    * `level`: Göreceli import nokta düzeyi (`0` = mutlak).

* **`_read_text_for_goto(file_path)`**
  * **İşlevi:** Tanıma gitme analizi için hedef .py dosyasını güvenli biçimde okur.
  * **Parametreler:**
    * `file_path`: İçeriği okunacak `.py` dosyasının tam yolu.


---

### [ib_py_module_graph.py](ib_py_module_graph.py)

**Modül Tanımı:** Python editörü için çok katmanlı kalıtım (Mixin/MRO), re-export ve geçişli modül grafiği çözümleyicisi.

#### Bağımsız Fonksiyonlar

* **`_extract_module_graph_info(code)`**
  * **İşlevi:** Kod içindeki import haritalarını ve tüm sınıfların taban (Mixin) listelerini tek geçişte çıkarır.
  * **Parametreler:**
    * `code`: Analiz edilecek Python kaynak kod metni.

* **`_find_member_in_class_def(code, class_name, symbol_name)`**
  * **İşlevi:** Yalnızca belirtilen sınıf tanımı gövdesi ve self/cls öznitelikleri içinde sembolü arar.
  * **Parametreler:**
    * `code`: Sınıfın tanımlı olduğu kaynak kod metni.
    * `class_name`: Üyesi aranacak hedef sınıf adı.
    * `symbol_name`: Sınıf gövdesinde aranan metot, sabit veya öznitelik adı.

* **`_is_same_file_path(path_a, path_b)`**
  * **İşlevi:** İki dosya yolunun aynı dosyayı gösterip göstermediğini işletim sistemi kurallarına göre karşılaştırır.
  * **Parametreler:**
    * `path_a`: Karşılaştırılacak ilk dosya yolu.
    * `path_b`: Karşılaştırılacak ikinci dosya yolu.

* **`_resolve_class_member_recursive(class_name, file_path, code, symbol_name, origin_file_path, visited_classes, max_depth)`**
  * **İşlevi:** Çok katmanlı sınıf ve Mixin kalıtım zinciri (MRO) üzerinde metot/üye tanımını döngü korumalı arar.
  * **Parametreler:**
    * `class_name`: Kalıtım zinciri takip edilecek mevcut sınıf adı.
    * `file_path`: Sınıfın incelendiği Python dosya yolu.
    * `code`: İlgili dosyanın kaynak kod içeriği.
    * `symbol_name`: Aranan metot veya sınıf üyesi adı.
    * `origin_file_path`: Kullanıcının aramayı başlattığı asıl dosya yolu.
    * `visited_classes`: Döngüsel kalıtımı önlemek için ziyaret edilmiş `(dosya, sınıf)` kümesi.
    * `max_depth`: Kalan maksimum özyineleme derinliği.

* **`_resolve_imported_symbol_recursive(mod_str, orig_name, from_file_path, origin_file_path, level, sub_qualifier, visited, max_depth)`**
  * **İşlevi:** İmport edilen sembolü doğrudan hedef modülde veya zincirleme re-export/kalıtım üzerinden çözümler.
  * **Parametreler:**
    * `mod_str`: Hedef modülün noktalı import adı.
    * `orig_name`: Modülde aranan sembol veya sınıf üyesi adı.
    * `from_file_path`: İlgili import deyiminin bulunduğu dosya yolu.
    * `origin_file_path`: Aramayı başlatan ilk aktif dosya yolu.
    * `level`: Göreceli import düzeyi.
    * `sub_qualifier`: İçe aktarılan hedef sınıf/alt sembol niteleyicisi.
    * `visited`: Tekrarlanan ziyaretleri önleyen `(dosya, sembol, niteleyici)` kümesi.
    * `max_depth`: Kalan maksimum modül atlama derinliği.

* **`_search_transitive_local_imports(from_imports, module_imports, current_file_path, symbol_name, max_depth, max_files)`**
  * **İşlevi:** Doğrudan importlardan başlayarak sınırlı derinlikte (BFS) yerel proje modüllerinde sembol arar.
  * **Parametreler:**
    * `from_imports`: Başlangıç dosyasındaki `from ... import ...` sözlüğü.
    * `module_imports`: Başlangıç dosyasındaki `import ...` sözlüğü.
    * `current_file_path`: Aramanın başladığı aktif dosya yolu.
    * `symbol_name`: Aranan sembol adı.
    * `max_depth`: En fazla gezilecek modül atlama derinliği.
    * `max_files`: Performans için taranacak maksimum modül sayısı.

* **`resolve_symbol_definition(code, current_file_path, symbol_name, cursor_line, qualifier)`**
  * **İşlevi:** Sembolün tanımını aktif dosyada, çok katmanlı kalıtım/Mixin zincirinde veya proje içi modüllerde çözümler.
  * **Parametreler:**
    * `code`: Aktif dosyanın kaynak kod metni.
    * `current_file_path`: Aktif editör sekmesinin dosya yolu.
    * `symbol_name`: Tanımı aranan sembol adı.
    * `cursor_line`: 1-tabanlı imleç satır numarası.
    * `qualifier`: Nokta öncesi niteleyici ad (`self`, sınıf veya modül adı).


---

### [ib_preview_helpers.py](ib_preview_helpers.py)

**Modül Tanımı:** Ortak ön izleme motoru için sabitler, ZIP arşiv inceleme ve metin içi arama vurgulama yardımcıları.

#### Bağımsız Fonksiyonlar

* **`inspect_zip_archive(source, max_entries)`**
  * **İşlevi:** ZIP arşivinin merkez dizinini içerik açmadan okuyup özet istatistikleri ve sıralı öğe listesini döndürür.
  * **Parametreler:**
    * `source`: İncelenecek `.zip` dosya yolu (`str`) veya bellek içi bayt verisi (`bytes`/`bytearray`).
    * `max_entries`: Döndürülecek maksimum arşiv öğesi sayısı sınırı.

* **`format_zip_summary_note(info)`**
  * **İşlevi:** ZIP analiz sözlüğünden özet bilgi satırı üretir.
  * **Parametreler:**
    * `info`: `inspect_zip_archive` tarafından döndürülen özet sözlük.

* **`apply_pattern_highlight_to_text_widget(text_widget, pattern, tag_name, is_light_bg, max_hits)`**
  * **İşlevi:** Çizilmiş Text/CTkTextbox içeriğinde aranan deseni vurgular, ilk eşleşmeye kaydırır ve sayısını döndürür.
  * **Parametreler:**
    * `text_widget`: Vurgulama uygulanacak `tk.Text` veya `CTkTextbox` bileşeni.
    * `pattern`: Eşleşmeleri bulunacak derlenmiş Regex veya sorgu deseni.
    * `tag_name`: Eşleşen aralıklara atanacak Tkinter metin etiketi adı.
    * `is_light_bg`: Açık renk (beyaz kağıt) zemin için kontrast vurgu renklerini seçen bayrak.
    * `max_hits`: Performans için işaretlenecek en fazla eşleşme sayısı.


---

### [ib_preview_renderer.py](ib_preview_renderer.py)

**Modül Tanımı:** Ana ekran, Güncellenen Dosyalar ve Gelişmiş Arama ön izleme panelleri için ortak içerik çizim motoru.

#### `PreviewContentRenderer` (Sınıf)

Tüm ön izleme pencereleri için Word, JSON, Python, Markdown, Görsel, ZIP ve Metin çizimini merkezileştirir.

  * **`__init__(self, owner, container, get_width_fn, on_before_render, require_mapped, text_bg, text_fg, image_bg)`**
    * **İşlevi:** Ortak içerik çiziciyi sahip widget, hedef kapsayıcı ve isteğe bağlı başlık/tema kancalarıyla başlatır.
    * **Parametreler:**
      * `owner`: Ön izleme panelinin sahip Tkinter/CustomTkinter bileşeni.
      * `container`: İçerik widget'larının yerleştirileceği hedef kapsayıcı çerçeve.
      * `get_width_fn`: Güncel mantıksal genişliği döndüren isteğe bağlı geri çağırma fonksiyonu.
      * `on_before_render`: Çizim öncesinde bilgi kartı/başlık oluşturan isteğe bağlı geri çağırma.
      * `require_mapped`: Arka plan sonuçlarını çizerken `winfo_ismapped()` şartı arayan bayrak.
      * `text_bg`: Metin ön izleme kutusu için isteğe bağlı arka plan rengi.
      * `text_fg`: Metin ön izleme kutusu için isteğe bağlı yazı rengi.
      * `image_bg`: Görsel ön izleme çerçevesi için arka plan rengi.

  * **`next_request_id(self)`**
    * **İşlevi:** Eşzamanlı arka plan ön izleme yarışlarını önlemek için yeni bir istek kimliği üretir.

  * **`apply_theme(self, theme_dict)`**
    * **İşlevi:** Metin ve görsel kutusu zemin renklerini aktif tema sözlüğüyle günceller.
    * **Parametreler:**
      * `theme_dict`: Aktif tema renk anahtarlarını içeren sözlük.

  * **`is_active(self, req_id)`**
    * **İşlevi:** İsteğin hâlâ güncel olduğunu ve sahip/kapsayıcı bileşenlerin ekranda geçerli kaldığını denetler.
    * **Parametreler:**
      * `req_id`: Geçerliliği kontrol edilecek ön izleme istek kimliği.

  * **`cancel_active(self)`**
    * **İşlevi:** Devam eden arka plan çizimlerini geçersiz kılar ve tutulan görsel/renderer referanslarını temizler.

  * **`clear_container(self)`**
    * **İşlevi:** Aktif zengin çizimi iptal edip içerik kapsayıcısındaki tüm alt widget'ları yok eder.

  * **`_logical_width(self)`**
    * **İşlevi:** İçerik genişliği hesaplamalarında kullanılacak güncel mantıksal genişliği döndürür.

  * **`_prepare_header(self, item_data, extra_note, fetch_callback, full_view_callback)`**
    * **İşlevi:** Ana panel bilgi kartını çağırır veya gömülü modda içerik alanını temizleyip kompakt bilgi şeridi gösterir.
    * **Parametreler:**
      * `item_data`: Özet başlıkta kullanılacak dosya meta veri sözlüğü.
      * `extra_note`: Başlık altında gösterilecek ek bilgi veya durum notu.
      * `fetch_callback`: MTP dosyaları için ön izleme getirme geri çağırması.
      * `full_view_callback`: Tam görüntüleyiciyi açan isteğe bağlı geri çağırma.

  * **`show_message(self, msg)`**
    * **İşlevi:** Kapsayıcı içinde ortalanmış sade bilgilendirme veya hata mesajı gösterir.
    * **Parametreler:**
      * `msg`: Ekranda ortalanarak gösterilecek bilgi veya hata metni.

  * **`_create_textbox(self, font_family)`**
    * **İşlevi:** Metin, kod, Markdown ve ZIP listeleri için ortak stil ayarlı salt-okunur CTkTextbox oluşturur.
    * **Parametreler:**
      * `font_family`: Metin kutusunda kullanılacak yazı tipi ailesi adı.

  * **`render_text_content(self, snippet, ext, item_data, base_dir, highlight_pattern, full_view_callback, is_truncated)`**
    * **İşlevi:** Metin, Python, Markdown veya JSON içeriğini tek ortak akışla renklendirip isteğe bağlı arama vurgusu uygular.
    * **Parametreler:**
      * `snippet`: Ön izleme alanına çizilecek çözülmüş metin parçası.
      * `ext`: Dosya uzantısı (`.py`, `.md`, `.json` vb.).
      * `item_data`: Dosyaya ait özet meta veri sözlüğü.
      * `base_dir`: Markdown içindeki göreli görsellerin çözümleneceği klasör yolu.
      * `highlight_pattern`: Ekranda vurgulanacak isteğe bağlı arama deseni.
      * `full_view_callback`: Tam görüntüleyiciyi açan isteğe bağlı geri çağırma.
      * `is_truncated`: İçeriğin okuma sınırı nedeniyle kırpılıp kırpılmadığını belirten bayrak.

  * **`render_text_file(self, file_path, item_data, ext, highlight_pattern, full_view_callback)`**
    * **İşlevi:** Yerel diskteki metin, kod, Markdown veya JSON dosyasını güvenli sınırla okuyup ön izleme olarak çizer.
    * **Parametreler:**
      * `file_path`: Okunacak yerel dosyanın tam yolu.
      * `item_data`: Dosyaya ait özet meta veri sözlüğü.
      * `ext`: İsteğe bağlı uzantı geçersiz kılma değeri.
      * `highlight_pattern`: Ekranda vurgulanacak isteğe bağlı arama deseni.
      * `full_view_callback`: Tam görüntüleyiciyi açan isteğe bağlı geri çağırma.

  * **`render_docx(self, source, item_data, highlight_pattern, full_view_callback, req_id)`**
    * **İşlevi:** Word (.docx) dosya yolunu veya ham baytlarını boyutuna göre senkron veya arka planda zengin beyaz kağıt çizer.
    * **Parametreler:**
      * `source`: `.docx` dosya yolu (`str`) veya bellek içi bayt dizisi (`bytes`).
      * `item_data`: Belgeye ait özet meta veri sözlüğü.
      * `highlight_pattern`: Belge çizimi tamamlandığında vurgulanacak arama deseni.
      * `full_view_callback`: Tam Word okuyucusunu açan isteğe bağlı geri çağırma.
      * `req_id`: Eşzamanlı istekleri ayırt eden ön izleme istek kimliği.

  * **`_display_rich_docx(self, doc, source, item_data, req_id, highlight_pattern, full_view_callback)`**
    * **İşlevi:** Ayrıştırılmış zengin Word belgesini beyaz kağıt zeminde çizer ve varsa arama terimini vurgular.
    * **Parametreler:**
      * `doc`: Ayrıştırılmış `DocxRichDocument` nesnesi.
      * `source`: Gömülü görsellerin okunacağı `.docx` yolu veya ham baytları.
      * `item_data`: Belgeye ait özet meta veri sözlüğü.
      * `req_id`: Geçerliliği kontrol edilen istek kimliği.
      * `highlight_pattern`: Çizim sonrası vurgulanacak isteğe bağlı arama deseni.
      * `full_view_callback`: Tam Word okuyucusunu açan isteğe bağlı geri çağırma.

  * **`render_zip_preview(self, source, item_data, highlight_pattern, req_id)`**
    * **İşlevi:** ZIP arşivinin klasör/dosya yapısını ve sıkıştırma özetini çıkarmadan ön izleme paneline çizer.
    * **Parametreler:**
      * `source`: `.zip` dosya yolu (`str`) veya bellek içi bayt dizisi (`bytes`).
      * `item_data`: Arşive ait özet meta veri sözlüğü.
      * `highlight_pattern`: Arşiv listesi içinde vurgulanacak isteğe bağlı arama deseni.
      * `req_id`: İstek geçerliliğini doğrulayan istek kimliği.

  * **`render_image_source(self, source, item_data, req_id)`**
    * **İşlevi:** Yerel görsel yolunu veya bellek baytlarını Pillow (PIL) ile ölçekleyip arka planda ön izleme hazırlar.
    * **Parametreler:**
      * `source`: Görsel dosya yolu (`str`) veya ham görsel baytları (`bytes`).
      * `item_data`: Görsel dosyaya ait özet meta veri sözlüğü.
      * `req_id`: İstek yarışlarını önleyen güncel istek kimliği.

  * **`_show_image_result(self, pil_img, dims, item_data, req_id)`**
    * **İşlevi:** Arka planda hazırlanan PIL görselini ve çözünürlük bilgisini kapsayıcıya çizer.
    * **Parametreler:**
      * `pil_img`: Ölçeklenmiş ve RGB/RGBA biçimine dönüştürülmüş PIL görseli.
      * `dims`: Görselin orijinal genişlik x yükseklik metni.
      * `item_data`: Görsel dosyaya ait özet meta veri sözlüğü.
      * `req_id`: İstek geçerliliğini doğrulayan istek kimliği.

  * **`_show_image_error(self, item_data, req_id)`**
    * **İşlevi:** Görsel ön izleme oluşturulamazsa kullanıcıya hata bilgisini gösterir.
    * **Parametreler:**
      * `item_data`: Görsel dosyaya ait özet meta veri sözlüğü.
      * `req_id`: İstek geçerliliğini doğrulayan istek kimliği.

  * **`render_bytes(self, raw_bytes, ext, item_data, highlight_pattern, binary_message, req_id)`**
    * **İşlevi:** Bellek içi ham baytları (ör. ZIP arşivi üyesi) uzantısına göre ilgili ortak ön izleyiciye yönlendirir.
    * **Parametreler:**
      * `raw_bytes`: Bellek içinden okunan dosya ham bayt dizisi.
      * `ext`: İçerik türünü belirleyen dosya uzantısı.
      * `item_data`: Öğeye ait özet meta veri sözlüğü.
      * `highlight_pattern`: Ekranda vurgulanacak isteğe bağlı arama deseni.
      * `binary_message`: İçerik ikili (binary) ise gösterilecek özel uyarı metni.
      * `req_id`: İstek geçerliliğini doğrulayan istek kimliği.

  * **`render_file(self, file_path, item_data, ext_override, highlight_pattern, full_view_callback, allow_text_sniff, binary_message, req_id)`**
    * **İşlevi:** Yerel diskteki dosyayı uzantısına göre ortak görsel, Word, ZIP veya metin ön izlemesine yönlendirir.
    * **Parametreler:**
      * `file_path`: Ön izlenecek yerel dosyanın tam yolu.
      * `item_data`: Dosyaya ait özet meta veri sözlüğü.
      * `ext_override`: Uzantıyı açıkça geçersiz kılmak için isteğe bağlı değer.
      * `highlight_pattern`: Ekranda vurgulanacak isteğe bağlı arama deseni.
      * `full_view_callback`: Tam görüntüleyiciyi açan isteğe bağlı geri çağırma.
      * `allow_text_sniff`: Bilinmeyen uzantıların baş baytlarını metin/ikili olarak yoklama bayrağı.
      * `binary_message`: İkili dosya algılandığında gösterilecek özel bilgilendirme metni.
      * `req_id`: İstek geçerliliğini doğrulayan istek kimliği.


---

### [ib_test_unified_preview.py](ib_test_unified_preview.py)

**Modül Tanımı:** Ortak ön izleme motoru, Gelişmiş Arama JSON/Word/Markdown/Python uyumu ve .zip içerik ön izleme testleri.

#### `TestZipInspection` (Sınıf)

inspect_zip_archive fonksiyonunun normal, boş, bozuk ve sınırlandırılmış arşiv davranışlarını doğrular.

  * **`test_inspect_zip_archive_normal_implicit_dirs_and_bytes(self)`**
    * **İşlevi:** Örtük alt klasörler içeren ZIP dosyasını ve bellek içi baytları hatasız çözümler.

  * **`test_inspect_zip_archive_empty_corrupt_and_limit(self)`**
    * **İşlevi:** Boş arşiv, bozuk arşiv ve max_entries kesme sınırını güvenli biçimde yönetir.

#### `TestUnifiedPreviewPanels` (Sınıf)

PreviewPane ve SearchPreviewPanel pencerelerinin ortak motor üzerinden tutarlı çalıştığını doğrular.

  * **`test_search_preview_json_formats_highlights_and_disables(self)`**
    * **İşlevi:** Gelişmiş Arama ön izlemesi tek satırlık JSON dosyasını biçimlendirir, renklendirir ve aramayı vurgular.

  * **`test_search_preview_docx_local_and_zip_member_render_rich_white_paper(self)`**
    * **İşlevi:** Gelişmiş Arama hem yerel hem ZIP içi .docx dosyalarını zengin beyaz kağıtta çizer ve eşleşmeyi vurgular.

  * **`test_zip_preview_works_in_both_main_and_search_panels(self)`**
    * **İşlevi:** Hem PreviewPane hem SearchPreviewPanel .zip dosyası seçildiğinde içerik listesini ve özeti gösterir.

  * **`test_search_preview_markdown_and_python_highlights(self)`**
    * **İşlevi:** Gelişmiş Arama ön izlemesinin Markdown ve Python dosyalarını biçimlendirip arama terimini vurguladığını doğrular.



#### Bağımsız Fonksiyonlar

* **`_collect_textboxes(widget)`**
  * **İşlevi:** Verilen kapsayıcı altındaki tüm CTkTextbox bileşenlerini özyinelemeli olarak döndürür.
  * **Parametreler:**
    * `widget`: Alt bileşenleri taranacak kök widget.

* **`_collect_labels_text(widget)`**
  * **İşlevi:** Verilen kapsayıcı altındaki tüm CTkLabel metinlerini özyinelemeli olarak toplar.
  * **Parametreler:**
    * `widget`: Etiketleri taranacak kök widget.

* **`_build_minimal_rich_docx_bytes(paragraph_text, color_hex)`**
  * **İşlevi:** Belirtilen metin ve yazı rengiyle geçerli bir .docx arşivi bayt dizisi üretir.
  * **Parametreler:**
    * `paragraph_text`: Örnek Word paragrafına yazılacak metin.
    * `color_hex`: Metin run'ına uygulanacak 6 haneli RGB hex renk kodu.

* **`_make_search_item(full_path, name, ext, is_archive_member, archive_path, member_name)`**
  * **İşlevi:** Testler için yalın SearchResultItem nesnesi üretir.
  * **Parametreler:**
    * `full_path`: Öğenin disk üzerindeki tam yolu.
    * `name`: İsteğe bağlı dosya adı geçersiz kılma değeri.
    * `ext`: İsteğe bağlı dosya uzantısı.
    * `is_archive_member`: Öğenin ZIP arşiv üyesi olup olmadığını belirten bayrak.
    * `archive_path`: Arşiv üyesi ise ana `.zip` dosyasının yolu.
    * `member_name`: Arşiv içindeki göreli üye yolu.


---

### [ib_test_docx_viewer_p1a.py](ib_test_docx_viewer_p1a.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-1A (ZIP medya önbelleği, zoom debounce, konum koruma ve tıklanabilir köprüler) izole testleri.

#### `TestDocxViewerPaket1A` (Sınıf)

Paket-1A ZIP medya önbelleği, zoom debounce, konum koruma ve köprü testleri.

  * **`test_media_bytes_cache_avoids_reopening_zip_on_zoom(self)`**
    * **İşlevi:** Yakınlaştırma ve yazı boyutu değişimlerinde gömülü görsellerin ZIP arşivinden tekrar okunmadığını doğrular.

  * **`test_ctrl_mousewheel_zoom_debounces_renders_and_updates_label_immediately(self)`**
    * **İşlevi:** Hızlı Ctrl+Fare tekerleği olaylarının etiketi anında güncelleyip çizimi tek seferde gecikmeli çalıştırdığını doğrular.

  * **`test_async_zoom_restores_scroll_position_after_chunked_render(self)`**
    * **İşlevi:** Parçalı asenkron çizim kullanan uzun belgede yakınlaştırma sonrası kaydırma konumunun korunduğunu doğrular.

  * **`test_hyperlinks_safe_validation_hover_click_table_and_context_menu(self)`**
    * **İşlevi:** Köprü URL doğrulaması, paragraf/tablo içi bağlantı çözümleme, hover, tıklama ve sağ tık menüsünü doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_p1a_docx(out_path, para_count, with_media)`**
  * **İşlevi:** Paragraf ve çok sütunlu tablo içinde köprüler, isteğe bağlı medya ve çok sayıda paragraf içeren .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` test dosyasının yolu.
    * `para_count`: Gövdeye eklenecek örnek paragraf sayısı.
    * `with_media`: Test belgesine gömülü örnek PNG görseli eklenip eklenmeyeceği.


---

### [ib_docx_search_mixin.py](ib_docx_search_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için gelişmiş arama seçenekleri (Aa, \b, .*, İ/ı, kapsam) ve sonuç çekmecesi Mixin'i.

#### `DocxSearchMixin` (Sınıf)

DocxViewerDialog için Aa, \b, Regex, Türkçe aksan, kapsam filtresi ve sonuç çekmecesi sağlar.

  * **`_init_docx_search_state(self)`**
    * **İşlevi:** Gelişmiş arama seçenekleri, sonuç çekmecesi ve köprü senkronizasyon durumunu başlatır.

  * **`_build_docx_search_bar(self, parent_container)`**
    * **İşlevi:** Araç çubuğunun altında Aa, \b, .*, İ/ı, kapsam seçici ve sonuç çekmecesi düğmeli arama şeridi kurar.
    * **Parametreler:**
      * `parent_container`: Arama şeridinin yerleştirileceği üst pencere veya çerçeve bileşeni.

  * **`_build_search_results_drawer(self, parent_container)`**
    * **İşlevi:** Eşleşme başlıklarını ve bağlam özetlerini gösteren açılır-kapanır alt sonuç çekmecesini kurar.
    * **Parametreler:**
      * `parent_container`: Sonuç çekmecesinin yerleştirileceği üst pencere veya çerçeve bileşeni.

  * **`_refresh_search_option_buttons(self)`**
    * **İşlevi:** Arama seçenek düğmelerinin aktif/pasif renklerini mevcut bayraklara göre eşitler.

  * **`toggle_search_option(self, opt_name)`**
    * **İşlevi:** Belirtilen arama bayrağını (case_sensitive, whole_word, use_regex, turkish_insensitive) değiştirip aramayı yeniler.
    * **Parametreler:**
      * `opt_name`: Değiştirilecek arama bayrağının kısa adı (`case_sensitive`, `whole_word`, `use_regex`, `turkish_insensitive`).

  * **`toggle_find_bar(self, show, prefill_selection)`**
    * **İşlevi:** Gelişmiş Arama köprüsü uyumu için arama seçeneklerini senkronlar, kutuya odaklanır ve aramayı çalıştırır.
    * **Parametreler:**
      * `show`: Arama kutusuna odaklanılıp odaklanılmayacağı.
      * `prefill_selection`: Belgede seçili metin varsa arama kutusuna önceden doldurulup doldurulmayacağı.

  * **`toggle_search_drawer(self, show)`**
    * **İşlevi:** Arama sonuç çekmecesini açar veya kapatır.
    * **Parametreler:**
      * `show`: Çekmecenin zorunlu görünürlük durumu (`None` ise mevcut durumu tersine çevirir).

  * **`_resolve_heading_index(self, tb)`**
    * **İşlevi:** Belgedeki başlık işaretlerinin satır numaralarını ve adlarını sıralı döndürür.
    * **Parametreler:**
      * `tb`: Başlık işaretlerinin (`toc_h_*`) okunacağı Tkinter Text bileşeni.

  * **`_get_scope_ranges(self, tb, scope_name)`**
    * **İşlevi:** Seçili kapsam filtresine karşılık gelen Tk (başlangıç, bitiş) satır-sütun aralıklarını döndürür.
    * **Parametreler:**
      * `tb`: Kapsam etiketlerinin okunacağı Tkinter Text bileşeni.
      * `scope_name`: Seçili kapsam adı (`Başlıklar`, `Tablolar`, `Dipnot & Yorumlar`).

  * **`_is_match_in_scope(s_pair, e_pair, scope_ranges, scope_starts)`**
    * **İşlevi:** Eşleşme aralığının aktif kapsam etiketlerinden biri içinde kalıp kalmadığını kontrol eder.
    * **Parametreler:**
      * `s_pair`: Eşleşmenin `(satır, sütun)` başlangıç konumu.
      * `e_pair`: Eşleşmenin `(satır, sütun)` bitiş konumu.
      * `scope_ranges`: Sıralı `((başlangıç), (bitiş))` kapsam aralıkları listesi.
      * `scope_starts`: İkili arama için kapsam başlangıç konumları listesi.

  * **`perform_search(self)`**
    * **İşlevi:** Belgede aktif seçenekler ve kapsam filtresiyle arama yapıp vurguları ve sonuç çekmecesini günceller.

  * **`_highlight_current_match(self, sync_drawer)`**
    * **İşlevi:** Aktif eşleşmeyi vurgular, metni konumlandırır ve isteğe bağlı olarak sonuç çekmecesindeki satırı seçer.
    * **Parametreler:**
      * `sync_drawer`: Çekmece satırı seçiminin aktif eşleşmeyle eşitlenip eşitlenmeyeceği (`False` çekmece tıklamasından gelen geri döngüyü önler).

  * **`_refresh_search_drawer(self)`**
    * **İşlevi:** Sonuç çekmecesindeki ağaç listesini güncel eşleşme başlık ve bağlam özetleriyle doldurur.

  * **`_sync_drawer_selection(self)`**
    * **İşlevi:** Sonuç çekmecesinde aktif eşleşme satırını vurgulu ve görünür tutar.

  * **`_on_drawer_match_selected(self, _event)`**
    * **İşlevi:** Sonuç çekmecesinden seçilen eşleşmeye belgede doğrudan atlar.
    * **Parametreler:**
      * `_event`: Treeview seçim olayı.

  * **`_on_search_escape(self)`**
    * **İşlevi:** Esc ile önce odak modunu veya aktif arama/çekmeceyi temizler, zaten temizse pencereyi kapatır.


#### Bağımsız Fonksiyonlar

* **`fold_turkish_text(text, case_sensitive)`**
  * **İşlevi:** Türkçe aksanlı ve noktalı/noktasız harfleri birebir 1-1 uzunlukta ASCII karşılıklarına katlar.
  * **Parametreler:**
    * `text`: Türkçe karakterleri katlanacak kaynak metin.
    * `case_sensitive`: Büyük/küçük harf ayrımının korunup korunmayacağı.

* **`_fold_regex_query_turkish(query, case_sensitive)`**
  * **İşlevi:** Regex kaçış dizilerini (\b, \d vb.) bozmadan sorgu içindeki Türkçe harfleri katlar.
  * **Parametreler:**
    * `query`: Katlanacak düzenli ifade sorgu metni.
    * `case_sensitive`: Büyük/küçük harf ayrımının korunup korunmayacağı.

* **`find_docx_text_matches(text, query, case_sensitive, whole_word, use_regex, turkish_insensitive)`**
  * **İşlevi:** Verilen metinde Aa, \b, Regex ve Türkçe aksan duyarsız seçenekleriyle eşleşmeleri döndürür.
  * **Parametreler:**
    * `text`: Arama yapılacak tam düz metin.
    * `query`: Aranan kelime veya düzenli ifade deseni.
    * `case_sensitive`: Büyük/küçük harf duyarlılığı (`Aa`).
    * `whole_word`: Yalnızca tam kelime sınırlarıyla (`\b`) eşleştirme bayrağı.
    * `use_regex`: Sorguyu Python düzenli ifadesi olarak değerlendirme bayrağı.
    * `turkish_insensitive`: Türkçe aksan ve `İ/ı` farklarını yoksayma bayrağı.

* **`build_match_snippet(text, start_off, end_off, radius)`**
  * **İşlevi:** Eşleşme etrafındaki metni tek satırlık okunaklı «eşleşme» bağlam özetine dönüştürür.
  * **Parametreler:**
    * `text`: Eşleşmenin alındığı tam belge metni.
    * `start_off`: Eşleşmenin 0-tabanlı başlangıç karakter ofseti.
    * `end_off`: Eşleşmenin 0-tabanlı bitiş karakter ofseti.
    * `radius`: Eşleşmenin sol ve sağından alınacak bağlam karakter sayısı.

* **`_parse_tk_index(idx_str)`**
  * **İşlevi:** Tkinter 'satır.sütun' metnini (satır, sütun) tamsayı demetine dönüştürür.
  * **Parametreler:**
    * `idx_str`: Ayrıştırılacak `'satır.sütun'` biçimli Tk konum dizisi.

* **`_build_line_starts(text)`**
  * **İşlevi:** Metindeki her satırın 0-tabanlı başlangıç karakter ofsetini döndürür.
  * **Parametreler:**
    * `text`: Satır başlangıçları hesaplanacak kaynak metin.

* **`_offset_to_safe_tk_index(tb, line_starts, lines, offset, line_dump_cache)`**
  * **İşlevi:** Gömülü görsel veya çizgi çerçevesi içeren satırlarda da doğru Tk 'satır.sütun' indeksi üretir.
  * **Parametreler:**
    * `tb`: Hedef Tkinter Text bileşeni.
    * `line_starts`: Her satırın başlangıç karakter ofseti listesi.
    * `lines`: Satır dizisi (`raw_text.split('\n')`).
    * `offset`: Dönüştürülecek 0-tabanlı metin karakter ofseti.
    * `line_dump_cache`: Görsel/pencere içeren satırların sütun eşleme önbelleği.


---

### [ib_test_docx_viewer_p1b.py](ib_test_docx_viewer_p1b.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-1B (Aa, \b, .*, İ/ı, kapsam filtresi, sonuç çekmecesi ve arama köprüsü) izole testleri.

#### `TestDocxViewerPaket1B` (Sınıf)

Paket-1B gelişmiş arama seçenekleri, kapsam filtresi, sonuç çekmecesi ve köprü uyumu testleri.

  * **`test_fold_turkish_text_preserves_exact_length_and_matches(self)`**
    * **İşlevi:** Türkçe karakter katlamanın uzunluğu 1-1 koruduğunu ve Aa/\b/Regex/İ-ı eşleşmelerini doğrular.

  * **`test_search_options_scope_filter_and_shift_return_navigation(self)`**
    * **İşlevi:** Arama seçenekleri (Aa, \b, .*, İ/ı), kapsam filtresi ve debouncer iptalli geri gezinmeyi doğrular.

  * **`test_results_drawer_lists_headings_snippets_and_jumps_on_select(self)`**
    * **İşlevi:** Sonuç çekmecesinin başlık/bağlam özetlerini gösterdiğini, satır seçimiyle atladığını ve Esc ile kapandığını doğrular.

  * **`test_src_feed_bridge_transfers_regex_case_whole_word_to_docx_viewer(self)`**
    * **İşlevi:** Gelişmiş Arama köprüsünün Aa/\b/Regex ve Boolean seçeneklerini Word okuyucuya eksiksiz aktardığını doğrular.

  * **`test_turkish_search_and_drawer_sync_do_not_freeze_event_loop(self)`**
    * **İşlevi:** Türkçe İ/ı araması ve sonuç çekmecesi seçim senkronizasyonunun olay döngüsünü kilitlemediğini doğrular.


---

### [ib_docx_ux_mixin.py](ib_docx_ux_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için zengin meta şerit, canlı durum çubuğu, dış değişiklik yenileme, tooltipler ve F1 kısayol yardımı Mixin'i.

#### `DocxUxMixin` (Sınıf)

DocxViewerDialog için zengin meta şerit, canlı okuma istatistikleri, yenileme ve kısayol yardımı sağlar.

  * **`_init_docx_ux_state(self)`**
    * **İşlevi:** Meta şerit, canlı durum çubuğu, dosya değişiklik izleme ve yardım penceresi durumlarını başlatır.

  * **`_build_meta_bar(self)`**
    * **İşlevi:** Dosya boyutu, başlık, yazar, sayfa, okuma süresi, revizyon ve öğe sayılarını gösteren şeridi çizer.

  * **`_refresh_meta_bar(self)`**
    * **İşlevi:** Belge yeniden yüklendikten sonra üst meta şeridindeki metni günceller.

  * **`_build_external_change_banner(self, parent_container)`**
    * **İşlevi:** Diskte dış değişiklik algılandığında açılan yenileme uyarı şeridini oluşturur (başlangıçta gizli).
    * **Parametreler:**
      * `parent_container`: Uyarı şeridinin oluşturulacağı üst pencere veya çerçeve bileşeni.

  * **`_show_external_change_banner(self)`**
    * **İşlevi:** Dış değişiklik uyarı şeridini ana gövde alanının hemen üstünde görünür kılar.

  * **`_hide_external_change_banner(self)`**
    * **İşlevi:** Dış değişiklik uyarı şeridini gizler.

  * **`check_external_file_change(self)`**
    * **İşlevi:** Diskteki .docx dosyasının değişim imzasını denetler; güncellenmişse tek seferlik uyarı şeridi gösterir.

  * **`_on_window_focus_in(self, event)`**
    * **İşlevi:** Okuyucu penceresine dönüldüğünde harici Word düzenlemesi olup olmadığını kontrol eder.
    * **Parametreler:**
      * `event`: Odaklanan pencere bilgisini taşıyan Tkinter `FocusIn` olayı.

  * **`reload_document_from_disk(self, _event)`**
    * **İşlevi:** Word belgesini diskten yeniden okuyup önbelleği temizler ve okuma konumunu koruyarak çizer.
    * **Parametreler:**
      * `_event`: `F5` veya `Ctrl+R` kısayolundan gelen isteğe bağlı Tkinter olayı.

  * **`_build_live_status_widgets(self, footer)`**
    * **İşlevi:** Alt durum çubuğunda canlı okuma yüzdesi, aktif başlık yolu ve seçim istatistik etiketini kurar.
    * **Parametreler:**
      * `footer`: Canlı okuma etiketi yerleştirilecek alt durum çubuğu çerçevesi.

  * **`_on_doc_yscroll(self, first, last)`**
    * **İşlevi:** Dikey kaydırma çubuğunu günceller ve canlı okuma yüzdesi ile başlık yolunu yeniler.
    * **Parametreler:**
      * `first`: Görünür pencerenin üst kaydırma kesri (`0.0`–`1.0`).
      * `last`: Görünür pencerenin alt kaydırma kesri (`0.0`–`1.0`).

  * **`_on_doc_selection_changed(self, _event)`**
    * **İşlevi:** Metin seçimi değiştiğinde seçili kelime ve karakter sayısını hesaplayıp durum çubuğunu günceller.
    * **Parametreler:**
      * `_event`: Tkinter `<<Selection>>` olay nesnesi.

  * **`_refresh_live_reading_info(self)`**
    * **İşlevi:** Canlı okuma yüzdesini, en üstteki görünür satıra göre aktif başlık yolunu ve seçim bilgisini günceller.

  * **`_attach_docx_toolbar_tooltips(self)`**
    * **İşlevi:** Araç ve alt çubuktaki tüm düğmelere açıklayıcı WidgetTooltip ipuçları bağlar.

  * **`show_docx_shortcuts_info(self, _event)`**
    * **İşlevi:** F1 kısayolu veya ❓ düğmesiyle tüm Word okuyucu kısayollarını gösteren yardım penceresini açar.
    * **Parametreler:**
      * `_event`: `F1` kısayolundan gelen isteğe bağlı Tkinter olayı.

  * **`toggle_revisions_mode(self)`**
    * **İşlevi:** İzlenen Değişiklikleri (Track Changes) Temiz Görünüm ile Revizyonları Göster arasında değiştirir.

  * **`open_docx_inspector(self, _event)`**
    * **İşlevi:** Belge Özellikleri, Güvenlik (SHA-256, OLE, Makro) ve Font Denetçisi penceresini açar.
    * **Parametreler:**
      * `_event`: Meta şerit tıklamasından gelen isteğe bağlı Tkinter olayı.

  * **`_destroy_ux_windows(self)`**
    * **İşlevi:** UX katmanına ait yardımcı pencereleri (Kısayollar ve Teknik Denetçi) güvenli biçimde kapatır.


#### Bağımsız Fonksiyonlar

* **`estimate_reading_minutes(word_count, wpm)`**
  * **İşlevi:** Kelime sayısına göre dakikada ortalama okuma hızından tahmini okuma süresini (dk) hesaplar.
  * **Parametreler:**
    * `word_count`: Belgedeki toplam kelime sayısı.
    * `wpm`: Dakika başına ortalama okuma kelime hızı (varsayılan `200`).

* **`compute_reading_progress_percent(first, last)`**
  * **İşlevi:** Tk Text yview (first, last) oranlarından 0-100 arası gerçekçi okuma ilerleme yüzdesini döndürür.
  * **Parametreler:**
    * `first`: Görünür metnin üst kesir konumu (`0.0`–`1.0`).
    * `last`: Görünür metnin alt kesir konumu (`0.0`–`1.0`).

* **`get_file_disk_signature(file_path)`**
  * **İşlevi:** Dosyanın diskteki (mtime_ns, boyut) imzasını güvenli biçimde döndürür; dosya yoksa None verir.
  * **Parametreler:**
    * `file_path`: İmzası okunacak yerel dosya yolu.

* **`format_docx_meta_text(file_path, metadata, show_revisions)`**
  * **İşlevi:** Word belgesi meta verilerini sayfa, başlık, revizyon ve tahmini okuma süresi dahil biçimler.
  * **Parametreler:**
    * `file_path`: Dosya boyutunu okumak için kullanılacak `.docx` dosya yolu.
    * `metadata`: Ayrıştırılmış `DocxMetadata` nesnesi.
    * `show_revisions`: Revizyon inceleme modunun etkin olup olmadığı.


---

### [ib_test_docx_viewer_p1c.py](ib_test_docx_viewer_p1c.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-1C (zengin meta şerit, canlı durum çubuğu, dış değişiklik yenileme ve F1 yardımı) testleri.

#### `TestDocxViewerPaket1C` (Sınıf)

Paket-1C meta şerit, canlı okuma bilgisi, dış değişiklik yenileme, tooltip ve F1 yardımı testleri.

  * **`test_meta_bar_displays_pages_title_revision_and_reading_time(self)`**
    * **İşlevi:** Meta şeridin sayfa sayısı, belge başlığı, revizyon numarası ve tahmini okuma süresini gösterdiğini doğrular.

  * **`test_live_status_bar_updates_reading_percent_breadcrumb_and_selection_stats(self)`**
    * **İşlevi:** Alt durum çubuğunun canlı okuma yüzdesi, aktif başlık yolu ve seçili metin istatistiklerini güncellediğini doğrular.

  * **`test_external_file_change_detection_banner_and_reload_preserves_scroll(self)`**
    * **İşlevi:** Diskte değişen Word dosyası için uyarı şeridinin açıldığını ve F5 yenilemenin güncel içeriği yüklediğini doğrular.

  * **`test_toolbar_tooltips_and_f1_shortcuts_dialog(self)`**
    * **İşlevi:** Araç çubuğu yenileme/yardım düğmelerinin bulunduğunu ve F1 kısayol penceresinin tekil açılıp kapandığını doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_p1c_docx(out_path, title, revision, pages, words, paragraphs)`**
  * **İşlevi:** Meta verili (docProps/core.xml ve app.xml) ve çok başlıklı örnek .docx dosyası üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` test dosyasının yolu.
    * `title`: `core.xml` içine yazılacak belge başlığı.
    * `revision`: `core.xml` içine yazılacak revizyon numarası metni.
    * `pages`: `app.xml` içine yazılacak sayfa sayısı.
    * `words`: `app.xml` içine yazılacak kelime sayısı.
    * `paragraphs`: Gövdeye yazılacak özel paragraf listesi (`None` ise 90 satırlık çok başlıklı metin üretir).


---

### [ib_docx_theme_mixin.py](ib_docx_theme_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için sayfa düzeni (A4/Akışkan), okuma temaları (Kağıt/Sepya/Koyu), kontrast uyarlama ve Odak modu yardımcılarını sağlar.

#### `DocxThemeMixin` (Sınıf)

DocxViewerDialog için sayfa düzeni (A4/Akışkan), okuma teması ve odak modu davranışlarını sağlar.

  * **`_init_docx_theme_state(self)`**
    * **İşlevi:** Veritabanı ayarlarından tema ve sayfa genişliği tercihlerini yükler.

  * **`_build_docx_theme_controls(self, toolbar)`**
    * **İşlevi:** Araç çubuğuna A4/Akışkan düzen, okuma teması ve Odak modu düğmelerini ekler.
    * **Parametreler:**
      * `toolbar`: Tema, düzen ve odak düğmelerinin yerleştirileceği üst araç çubuğu çerçevesi.

  * **`_build_focus_exit_bar(self, parent)`**
    * **İşlevi:** Odak modu etkinken ekranın üstünde görünecek ince çıkış şeridini oluşturur.
    * **Parametreler:**
      * `parent`: Odak çıkış şeridinin oluşturulacağı üst pencere/kapsayıcı bileşen.

  * **`_update_theme_controls_ui(self)`**
    * **İşlevi:** Tema, sayfa genişliği ve odak düğme etiketlerini mevcut duruma göre günceller.

  * **`_apply_theme_to_doc_widgets(self)`**
    * **İşlevi:** Aktif temanın renklerini doc_text, sahne çerçevesi ve odak çubuğuna uygular.

  * **`set_reading_theme(self, theme_key, persist, rerender)`**
    * **İşlevi:** Okuma temasını değiştirir, tercihi kaydeder ve belgeyi yeniden çizer.
    * **Parametreler:**
      * `theme_key`: Uygulanacak okuma teması anahtarı (`white`, `sepia`, `dark`).
      * `persist`: Tema seçiminin veritabanına kaydedilip kaydedilmeyeceği.
      * `rerender`: Tema değişimi sonrası belge içeriğinin yeniden çizilip çizilmeyeceği.

  * **`cycle_reading_theme(self)`**
    * **İşlevi:** Açık Kağıt, Sepya ve Koyu okuma temaları arasında sırayla geçiş yapar.

  * **`set_page_layout(self, mode, persist)`**
    * **İşlevi:** Sayfa düzenini A4 (ortalanmış 800px) veya Akışkan moda geçirir.
    * **Parametreler:**
      * `mode`: Sayfa genişliği modu (`a4` veya `fluid`).
      * `persist`: Düzen seçiminin veritabanına kaydedilip kaydedilmeyeceği.

  * **`toggle_page_layout(self)`**
    * **İşlevi:** A4 sayfa ve Akışkan sayfa düzenleri arasında geçiş yapar.

  * **`_sync_page_layout_geometry(self, event)`**
    * **İşlevi:** Sahne çerçevesinin boyutu değiştiğinde doc_text yerleşimini günceller.
    * **Parametreler:**
      * `event`: Sahne çerçevesinin `<Configure>` olay nesnesi (opsiyonel).

  * **`_apply_page_layout_geometry(self, force, stage_w, stage_h)`**
    * **İşlevi:** Aktif sayfa düzenine göre self.doc_text bileşenini sahne içinde konumlandırır.
    * **Parametreler:**
      * `force`: Boyut imzası değişmemiş olsa bile yerleşimi zorla yenileme bayrağı.
      * `stage_w`: Sahne çerçevesinin piksel cinsinden genişliğidir ve 0 verilirse _doc_stage.winfo_width() değerinden okunur (int, varsayılan 0).
      * `stage_h`: Sahne çerçevesinin piksel cinsinden yüksekliğidir ve 0 verilirse _doc_stage.winfo_height() değerinden okunur (int, varsayılan 0).

  * **`toggle_focus_mode(self, enable)`**
    * **İşlevi:** Odak (tam ekran) okuma modunu açar veya kapatır, çevre panelleri gizleyip geri yükler.
    * **Parametreler:**
      * `enable`: Odak modunun açık (`True`), kapalı (`False`) veya mevcut durumun tersine (`None`) geçirilmesini belirler.

  * **`_effective_a4_width(self)`**
    * **İşlevi:** DPI ölçeğine göre A4 sayfa genişliğini piksel cinsinden hesaplar.


#### Bağımsız Fonksiyonlar

* **`normalize_hex_color(hex_str)`**
  * **İşlevi:** Onaltılık renk kodunu '#rrggbb' biçimine normalize eder, geçersizse boş dize döndürür.
  * **Parametreler:**
    * `hex_str`: Normalize edilecek `#rgb` veya `#rrggbb` onaltılık renk metni.

* **`_hex_to_rgb(hex_str)`**
  * **İşlevi:** Normalize edilmiş '#rrggbb' rengini (r, g, b) tam sayı üçlüsüne çevirir.
  * **Parametreler:**
    * `hex_str`: Dönüştürülecek onaltılık renk kodu.

* **`_rgb_to_hex(r, g, b)`**
  * **İşlevi:** 0-1 aralığındaki RGB bileşenlerini '#rrggbb' dizesine dönüştürür.
  * **Parametreler:**
    * `r`: Kırmızı renk bileşeni (`0.0–1.0`).
    * `g`: Yeşil renk bileşeni (`0.0–1.0`).
    * `b`: Mavi renk bileşeni (`0.0–1.0`).

* **`_relative_luminance(rgb)`**
  * **İşlevi:** WCAG 2.1 bağıl parlaklık değerini 0.0-1.0 aralığında hesaplar.
  * **Parametreler:**
    * `rgb`: `(r, g, b)` tam sayı renk üçlüsü (`0–255`).

* **`_contrast_ratio(rgb1, rgb2)`**
  * **İşlevi:** İki RGB renk arasındaki WCAG kontrast oranını döndürür.
  * **Parametreler:**
    * `rgb1`: Birinci `(r, g, b)` renk üçlüsü.
    * `rgb2`: İkinci `(r, g, b)` renk üçlüsü.

* **`get_docx_theme_palette(theme_key)`**
  * **İşlevi:** Verilen tema anahtarı için DOCX okuma teması renk sözlüğünü döndürür.
  * **Parametreler:**
    * `theme_key`: Okuma teması anahtarı (`white`, `sepia` veya `dark`).

* **`adapt_docx_bg_for_theme(hex_str, theme_key)`**
  * **İşlevi:** Belge içi arka plan/gölgeleme rengini aktif okuma temasına göre uyarlar.
  * **Parametreler:**
    * `hex_str`: Orijinal arka plan veya gölgeleme hex rengi.
    * `theme_key`: Hedef okuma teması anahtarı (`white`, `sepia`, `dark`).

* **`adapt_docx_fg_for_theme(hex_str, theme_key, bg_hex)`**
  * **İşlevi:** Belge içi yazı rengini arka plan kontrastını koruyacak şekilde aktif temaya uyarlar.
  * **Parametreler:**
    * `hex_str`: Orijinal yazı hex rengi.
    * `theme_key`: Hedef okuma teması anahtarı (`white`, `sepia`, `dark`).
    * `bg_hex`: Karşıtlık hesaplanacak hücre/sayfa arka plan hex rengi (boşsa tema kağıt rengi).

* **`reset_docx_page_state(tb, page_state, elements, meta_pages, compact)`**
  * **İşlevi:** Belge çizimi başında sayfa işaret haritasını sıfırlar ve açık kırılım yoksa tahmini sayfa sınırlarını hesaplar.
  * **Parametreler:**
    * `tb`: Hedef Tk `Text` bileşeni.
    * `page_state`: Sayfa sayacı ve işaret haritasını tutan çizim durum sözlüğü.
    * `elements`: Belge gövdesindeki `DocxRichParagraph` ve `DocxRichTable` öğeleri listesi.
    * `meta_pages`: `docProps/app.xml` içinden okunan belge sayfa sayısı.
    * `compact`: Dar ön izleme modunda sayfa ayırıcı çizimini atlama bayrağı.

* **`emit_docx_page_break(tb, page_state, compact)`**
  * **İşlevi:** Ardışık tekrarı önleyerek görsel sayfa numarası ayırıcısı (Sayfa N) ve atlama işareti ekler.
  * **Parametreler:**
    * `tb`: Hedef Tk `Text` bileşeni.
    * `page_state`: Sayfa sayacı ve işaret haritasını tutan çizim durum sözlüğü.
    * `compact`: Dar ön izleme modunda sayfa ayırıcı çizimini atlama bayrağı.

* **`_estimate_docx_element_weight(el)`**
  * **İşlevi:** Paragraf veya tablo öğesi için yaklaşık dikey görünüm yüksekliği ağırlığını döndürür.
  * **Parametreler:**
    * `el`: Yüksekliği tahmin edilecek `DocxRichParagraph` veya `DocxRichTable` öğesi.

* **`maybe_emit_estimated_page_break(tb, page_state, elem_idx, compact)`**
  * **İşlevi:** Açık XML sayfa sonu içermeyen belgelerde hesaplanan öğe sınırında tahmini sayfa ayırıcısı ekler.
  * **Parametreler:**
    * `tb`: Hedef Tk `Text` bileşeni.
    * `page_state`: Sayfa sayacı, işaret haritası ve tahmini kırılım eşlemini tutan sözlük.
    * `elem_idx`: Çizilmek üzere olan gövde öğesinin sıfır tabanlı sıra numarası.
    * `compact`: Dar ön izleme modunda sayfa ayırıcı çizimini atlama bayrağı.


---

### [ib_test_docx_viewer_p2a.py](ib_test_docx_viewer_p2a.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-2A (A4/Akışkan düzen, okuma temaları ve F10/F11 odak modu) testleri.

#### `_FakeSettingsDB` (Sınıf)

Testlerde tema ve sayfa düzeni tercihlerini bellekte tutan sahte veritabanı.

  * **`__init__(self, initial)`**
    * **İşlevi:** Başlangıç ayar sözlüğü ile sahte veritabanını başlatır.
    * **Parametreler:**
      * `initial`: Başlangıç anahtar-değer sözlüğü (opsiyonel).

  * **`get_setting(self, key, default)`**
    * **İşlevi:** Verilen ayar anahtarını veya yoksa varsayılan değeri döndürür.
    * **Parametreler:**
      * `key`: Okunacak ayar anahtarı.
      * `default`: Anahtar bulunamazsa döndürülecek varsayılan değer.

  * **`set_setting(self, key, val)`**
    * **İşlevi:** Verilen ayar anahtarını bellekte saklar.
    * **Parametreler:**
      * `key`: Kaydedilecek ayar anahtarı.
      * `val`: Saklanacak ayar değeri.

#### `TestDocxViewerPaket2A` (Sınıf)

Paket-2A A4/Akışkan düzen, okuma temaları ve Odak modu testleri.

  * **`test_theme_color_contrast_adaptation(self)`**
    * **İşlevi:** Açık kağıt temasında renklerin korunduğunu, koyu/sepya temalarda kontrastın >= 4.5 olduğunu doğrular.

  * **`test_reading_theme_switch_and_db_persistence(self)`**
    * **İşlevi:** Okuma temaları arası geçişin widget renklerini güncellediğini ve DB'de kalıcı olduğunu doğrular.

  * **`test_page_layout_a4_and_fluid_persistence(self)`**
    * **İşlevi:** A4 ortalanmış (800px) ve Akışkan sayfa düzenleri arası geçişin DB ile korunduğunu doğrular.

  * **`test_focus_mode_f10_and_esc_exit_without_closing(self)`**
    * **İşlevi:** `F10`/`F11` odak modunun araç çubuklarını ve panelleri gizlediğini, `Esc` tuşunun pencereyi kapatmadan moddan çıkıp tüm bileşenleri geri yüklediğini doğrular.

  * **`test_paper_frame_preserves_vertical_margins_with_zero_text_pady(self)`**
    * **İşlevi:** Üst/alt sayfa boşluklarının `_paper_frame` yerleşimiyle sağlandığını, `doc_text` `pady` değerinin `0` olduğunu ve koyu temada kağıt çerçevesi renginin güncellendiğini doğrular.



#### Bağımsız Fonksiyonlar

* **`_build_p2a_docx(out_path)`**
  * **İşlevi:** Başlıklı, renkli yazılı ve tablolu örnek .docx dosyası oluşturur.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosyasının hedef yolu.


---

### [ib_docx_nav_mixin.py](ib_docx_nav_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için dosya bazlı son konum hatırlama, geçici yer imleri (`Ctrl+B`, `F2`/`Shift+F2`) ve Hızlı Atla paleti (`Ctrl+G`) davranışlarını sağlar.

#### `DocxNavMixin` (Sınıf)

Word okuyucu için son konum hatırlama, geçici yer imleri (Ctrl+B, F2) ve Hızlı Atla paleti (Ctrl+G) sağlar.

  * **`_init_docx_nav_state(self)`**
    * **İşlevi:** Yer imleri, Hızlı Atla penceresi ve gezinme düğmesi durumlarını başlatır.

  * **`_normalize_pos_path(self)`**
    * **İşlevi:** Veritabanı konum haritasında anahtar olarak kullanılacak normalize dosya yolunu döndürür.

  * **`_read_positions_map(self)`**
    * **İşlevi:** Veritabanından kayıtlı dosya-konum sözlüğünü güvenli biçimde okur.

  * **`_load_saved_reading_position(self)`**
    * **İşlevi:** Geçerli dosya için kayıtlı son kaydırma çapasını döndürür; yoksa None döner.

  * **`save_reading_position(self)`**
    * **İşlevi:** Geçerli dosyanın son okuma kaydırma konumunu self.db içine kalıcı olarak kaydeder.

  * **`_build_docx_nav_controls(self, container)`**
    * **İşlevi:** Arama şeridinin sağ tarafına Hızlı Atla (Ctrl+G) ve Yer İmi (Ctrl+B) düğmelerini ekler.
    * **Parametreler:**
      * `container`: Gezinme düğmelerinin yerleştirileceği üst çerçeve bileşeni.

  * **`_update_bookmark_button_ui(self)`**
    * **İşlevi:** Yer imi düğmesi etiketini ve vurgu rengini mevcut yer imi sayısına göre günceller.

  * **`_configure_bookmark_tag(self)`**
    * **İşlevi:** Aktif okuma temasına uygun yer imi satır vurgulama rengini doc_text üzerinde görünür katmanda ayarlar.

  * **`_resolve_current_bookmark_line(self)`**
    * **İşlevi:** Seçim, son tıklanan satır, görünür imleç veya en üst satırdan yer imi satırını belirler.

  * **`_line_preview_label(self, line_no, start_idx, end_idx)`**
    * **İşlevi:** Belirtilen satır veya görsel satır aralığındaki metinden kısa yer imi etiketi üretir.
    * **Parametreler:**
      * `line_no`: Önizlemesi alınacak 1-tabanlı metin satır numarası.
      * `start_idx`: Önizleme metninin okunacağı başlangıç Tk metin indeksidir ve verilmezse '{line_no}.0' kullanılır (Optional[str], varsayılan None).
      * `end_idx`: Önizleme metninin okunacağı bitiş Tk metin indeksidir ve verilmezse '{line_no}.end' kullanılır (Optional[str], varsayılan None).

  * **`toggle_bookmark_at_current_line(self, _event)`**
    * **İşlevi:** Geçerli satırda geçici yer imi ekler veya mevcutsa kaldırır.
    * **Parametreler:**
      * `_event`: Klavye kısayolundan gelen opsiyonel Tkinter olay nesnesi.

  * **`_reapply_bookmarks_after_render(self)`**
    * **İşlevi:** Yakınlaştırma, tema veya yenileme sonrası yer imlerini ve vurgularını belgede yeniden işaretler.

  * **`_jump_to_bookmark_index(self, idx)`**
    * **İşlevi:** Listeden belirtilen sıradaki yer imine belgede atlar.
    * **Parametreler:**
      * `idx`: `self._bookmarks` listesindeki sıfır tabanlı yer imi sırası.

  * **`jump_to_next_bookmark(self, _event)`**
    * **İşlevi:** Bir sonraki geçici yer imine (F2) atlar.
    * **Parametreler:**
      * `_event`: Klavye kısayolundan gelen opsiyonel Tkinter olay nesnesi.

  * **`jump_to_prev_bookmark(self, _event)`**
    * **İşlevi:** Bir önceki geçici yer imine (Shift+F2) döner.
    * **Parametreler:**
      * `_event`: Klavye kısayolundan gelen opsiyonel Tkinter olay nesnesi.

  * **`jump_to_page_number(self, page_num)`**
    * **İşlevi:** Belirtilen sayfa numarasına sayfa işaretinden veya oransal konumdan atlar.
    * **Parametreler:**
      * `page_num`: Atlanacak 1-tabanlı hedef sayfa numarası.

  * **`jump_to_table_number(self, table_num)`**
    * **İşlevi:** Belirtilen sıra numaralı tabloya (T1, T2, ...) belgede doğrudan atlar.
    * **Parametreler:**
      * `table_num`: Atlanacak 1-tabanlı hedef tablo numarası.

  * **`_collect_quick_jump_items(self)`**
    * **İşlevi:** Hızlı Atla paletinde listelenecek sayfa, yer imi, başlık ve tablo hedeflerini toplar.

  * **`_filter_quick_jump_items(self, query)`**
    * **İşlevi:** Hızlı Atla sorgusuna (S12, T3, Y1 veya metin) göre hedef öğeleri süzer.
    * **Parametreler:**
      * `query`: Kullanıcının girdiği hızlı atla filtresi veya kısa kodu.

  * **`_execute_quick_jump_item(self, item)`**
    * **İşlevi:** Seçilen Hızlı Atla hedef öğesine belgeyi konumlandırır.
    * **Parametreler:**
      * `item`: Hedef türü ve konum bilgisini taşıyan öğe sözlüğü.

  * **`_refresh_quick_jump_tree(self)`**
    * **İşlevi:** Hızlı Atla paleti sonuç ağacını mevcut arama sorgusuna göre doldurur.

  * **`open_quick_jump_palette(self, _event)`**
    * **İşlevi:** Tekil Hızlı Atla paleti penceresini (Ctrl+G) açar veya öne getirir.
    * **Parametreler:**
      * `_event`: Klavye kısayolundan gelen opsiyonel Tkinter olay nesnesi.

  * **`_destroy_nav_windows(self)`**
    * **İşlevi:** Açık Hızlı Atla penceresini güvenli biçimde kapatır.

  * **`_on_doc_click_position(self, event)`**
    * **İşlevi:** Belgede sol tıklandığında imleci ve son tıklanan satır bilgisini yer imi için günceller.
    * **Parametreler:**
      * `event`: Sol tıklama (`<Button-1>`) fare konumunu taşıyan Tkinter olay nesnesi.

  * **`_refresh_page_indicator(self, explicit_page)`**
    * **İşlevi:** Araç çubuğundaki '< cur / total >' sayfa göstergesini ve düğme durumlarını günceller.
    * **Parametreler:**
      * `explicit_page`: Göstergeyi doğrudan belirtilen sayfa numarasına sabitleyip 0.35 saniyelik kaydırma kilidi kuran isteğe bağlı sayfa numarasıdır (Optional[int], varsayılan None).

  * **`jump_to_prev_page(self, _event)`**
    * **İşlevi:** Belgede bir önceki sayfaya geçer.
    * **Parametreler:**
      * `_event`: Klavye veya fare olayı bağlandığında Tkinter tarafından iletilen ancak gövdede kullanılmayan isteğe bağlı olay nesnesidir (varsayılan None).

  * **`jump_to_next_page(self, _event)`**
    * **İşlevi:** Belgede bir sonraki sayfaya geçer.
    * **Parametreler:**
      * `_event`: Klavye veya fare olayı bağlandığında Tkinter tarafından iletilen ancak gövdede kullanılmayan isteğe bağlı olay nesnesidir (varsayılan None).

  * **`_resolve_current_bookmark_index(self)`**
    * **İşlevi:** Seçim, görünür imleç, son tıklanan konum veya en üst satırdan tam Tk indeksini döndürür.

  * **`_reapply_table_bookmarks_visual(self)`**
    * **İşlevi:** Tablo satırı yer imlerinin hücre vurgularını aktif yer imi durumuna göre yeniler.


#### Bağımsız Fonksiyonlar

* **`parse_quick_jump_query(query)`**
  * **İşlevi:** Hızlı Atla sorgusunu sayfa (S12), tablo (T3), yer imi (Y1) veya metin araması olarak çözümler.
  * **Parametreler:**
    * `query`: Çözümlenecek kullanıcı arama/komut metni.

* **`_fold_jump_text(text)`**
  * **İşlevi:** Başlık/öğe filtreleme için Türkçe duyarlı küçük harf normalizasyonu uygular.
  * **Parametreler:**
    * `text`: Normalleştirilecek metin dizesi.


---

### [ib_test_docx_viewer_p2b.py](ib_test_docx_viewer_p2b.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-2B (görsel sayfa ayırıcıları, son konum hatırlama, yer imleri ve Hızlı Atla) testleri.

#### `_FakeNavDB` (Sınıf)

Testlerde son okuma konumu ve pencere tercihlerini bellekte tutan sahte veritabanı.

  * **`__init__(self, initial)`**
    * **İşlevi:** Başlangıç ayar sözlüğü ile sahte veritabanını başlatır.
    * **Parametreler:**
      * `initial`: Başlangıç anahtar-değer sözlüğü (opsiyonel).

  * **`get_setting(self, key, default)`**
    * **İşlevi:** Verilen ayar anahtarını veya yoksa varsayılan değeri döndürür.
    * **Parametreler:**
      * `key`: Okunacak ayar anahtarı.
      * `default`: Anahtar bulunamazsa döndürülecek varsayılan değer.

  * **`set_setting(self, key, val)`**
    * **İşlevi:** Verilen ayar anahtarını bellekte saklar.
    * **Parametreler:**
      * `key`: Kaydedilecek ayar anahtarı.
      * `val`: Saklanacak ayar değeri.

#### `TestDocxViewerPaket2B` (Sınıf)

Paket-2B sayfa ayırıcıları, son okuma konumu, yer imleri ve Hızlı Atla paleti testleri.

  * **`test_page_breaks_parsed_and_rendered_with_separators(self)`**
    * **İşlevi:** Sayfa kırılımlarının ayrıştırılıp ardışık tekrarsız Sayfa N ayırıcısı olarak çizildiğini doğrular.

  * **`test_last_reading_position_persisted_and_restored(self)`**
    * **İşlevi:** Kapanışta kaydedilen dikey okuma konumunun aynı dosya yeniden açıldığında geri yüklendiğini doğrular.

  * **`test_bookmarks_toggle_navigation_and_survive_rerender(self)`**
    * **İşlevi:** Yer imlerinin eklendiğini, F2/Shift+F2 ile gezildiğini, yeniden çizimde korunduğunu ve kaldırıldığını doğrular.

  * **`test_quick_jump_palette_queries_and_navigation(self)`**
    * **İşlevi:** Hızlı Atla sorgu ayrıştırıcısını (S/T/Y/metin) ve tekil palet penceresi atlamalarını doğrular.

  * **`test_estimated_page_breaks_when_xml_has_no_explicit_breaks(self)`**
    * **İşlevi:** Açık XML sayfa sonu olmayan belgelerde app.xml Pages değerine göre tahmini sayfa ayırıcısı çizildiğini doğrular.

  * **`test_readonly_key_allows_f2_and_ctrl_b_and_bookmark_tag_above_runs(self)`**
    * **İşlevi:** doc_text odaklıyken F2/Ctrl+B tuşlarının yutulmadığını ve yer imi vurgusunun metin üstünde göründüğünü doğrular.

  * **`test_toolbar_page_navigation_controls_and_indicator(self)`**
    * **İşlevi:** Araç çubuğundaki `< cur / total >` sayfa gezinti düğmelerinin, Yer İmi düğmesinin solundaki konumunun ve ileri/geri sayfa geçiş durumlarının doğru çalıştığını doğrular.

  * **`test_table_row_bookmark_toggle_highlight_and_jump(self)`**
    * **İşlevi:** Çok sütunlu tablo satırında yer imi eklenip kaldırıldığında yalnızca ilgili satırın vurgulandığını ve yer imine atlamanın ekstra kaydırma üretmeden çalıştığını doğrular.

  * **`test_wrapped_paragraph_bookmark_highlights_only_single_display_line(self)`**
    * **İşlevi:** Uzun sarılmış paragrafta yer imi eklendiğinde tüm paragraf yerine yalnızca imlecin bulunduğu tek görsel satırın (`display line`) vurgulandığını doğrular.



#### Bağımsız Fonksiyonlar

* **`_build_p2b_docx(out_path, long_body)`**
  * **İşlevi:** Sayfa kırılımları (<w:br>, lastRenderedPageBreak, pageBreakBefore), başlıklar ve tablo içeren .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosyasının yolu.
    * `long_body`: Kaydırma testi için çok paragraflı uzun gövde üretme bayrağı.


---

### [ib_docx_sidebar_mixin.py](ib_docx_sidebar_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için yeniden boyutlandırılabilir `PanedWindow` ve 4 sekmeli (`Başlıklar`, `Tablolar`, `Görseller`, `Notlar`) Scroll-Spy gezinme panelini sağlar.

#### `DocxSidebarMixin` (Sınıf)

Word okuyucu için yeniden boyutlandırılabilir PanedWindow ve 4 sekmeli Scroll-Spy gezinme paneli sağlar.

  * **`_init_docx_sidebar_state(self)`**
    * **İşlevi:** Çok sekmeli sol gezinme panelinin durum, eşleme ve TOC tıklama kilidi yapılarını başlatır.

  * **`_build_docx_sidebar(self, paned_parent)`**
    * **İşlevi:** PanedWindow sol bölmesinde 4 sekmeli, anlık filtreli gezinme panelini oluşturur.
    * **Parametreler:**
      * `paned_parent`: Sol gezinme panelinin ekleneceği yatay `tk.PanedWindow` kapsayıcısı.

  * **`switch_sidebar_tab(self, tab_key)`**
    * **İşlevi:** Sol gezinme panelinde aktif sekmeyi (Başlıklar, Tablolar, Görseller, Notlar) değiştirir.
    * **Parametreler:**
      * `tab_key`: Etkinleştirilecek sekme anahtarı (`headings`, `tables`, `media`, `notes`).

  * **`_update_sidebar_tab_badges(self)`**
    * **İşlevi:** Sekme düğmelerindeki öğe sayılarını ve boş durum metnini günceller.

  * **`_update_sidebar_empty_status(self)`**
    * **İşlevi:** Etkin sekmede hiç öğe veya filtre sonucu yoksa kullanıcıya bilgilendirici not gösterir.

  * **`_show_sidebar_pane(self)`**
    * **İşlevi:** Sol gezinme panelini önceki genişliği koruyarak PanedWindow içine ekler.

  * **`_hide_sidebar_pane(self)`**
    * **İşlevi:** Sol gezinme panelini mevcut genişliğini saklayarak PanedWindow içinden gizler.

  * **`_toggle_toc_sidebar(self)`**
    * **İşlevi:** Sol gezinme panelini PanedWindow üzerinden açar veya gizler.

  * **`_refresh_toc_tree(self, toc_entries, hide_if_empty)`**
    * **İşlevi:** Başlıklar, Tablolar, Görseller ve Yorumlar/Dipnotlar sekmelerinin içeriğini yeniler.
    * **Parametreler:**
      * `toc_entries`: Çiziciden gelen `(etiket, düzey, işaret_adı)` demetleri listesi.
      * `hide_if_empty`: Tüm sekmeler boşsa sol panelin otomatik gizlenip gizlenmeyeceği.

  * **`_populate_headings_tree(self, filter_text)`**
    * **İşlevi:** Hiyerarşik (H1→H2→H3) başlık ağacını veya düz filtrelenmiş eşleşmeleri oluşturur.
    * **Parametreler:**
      * `filter_text`: Başlıklarda aranacak anlık filtre metni.

  * **`_populate_tables_tree(self, filter_text)`**
    * **İşlevi:** Tablo listesini satır×sütun boyutu ve ilk satır özetiyle doldurur.
    * **Parametreler:**
      * `filter_text`: Tablo listesinde aranacak filtre metni.

  * **`_populate_media_tree(self, filter_text)`**
    * **İşlevi:** Gömülü görselleri ad, çözünürlük ve boyut bilgisiyle doldurup belge konumuna bağlar.
    * **Parametreler:**
      * `filter_text`: Görsel listesinde aranacak filtre metni.

  * **`_populate_notes_tree(self, filter_text)`**
    * **İşlevi:** Yorum, dipnot ve ek bölüm öğelerini yazar/tarih/özet kartı olarak listeler.
    * **Parametreler:**
      * `filter_text`: Not ve yorum listesinde aranacak filtre metni.

  * **`_apply_sidebar_filter(self, _event)`**
    * **İşlevi:** Filtre kutusu değiştikçe etkin sol panel sekmesindeki öğeleri anında süzer.
    * **Parametreler:**
      * `_event`: Filtre kutusunun `<KeyRelease>` Tkinter olay nesnesi.

  * **`_on_toc_selected(self, event)`**
    * **İşlevi:** Başlıklar ağacından seçilen başlığı belge görünümünün üst kısmına kaydırır ve Scroll-Spy kilidini başlatır.
    * **Parametreler:**
      * `event`: Ağaç seçiminden (`<<TreeviewSelect>>`) gelen opsiyonel Tkinter olay nesnesi.

  * **`_on_table_sidebar_selected(self, _event)`**
    * **İşlevi:** Tablolar sekmesinden seçilen tabloyu belge görünümünün üstüne hizalayarak açar.
    * **Parametreler:**
      * `_event`: Tablo ağacı seçiminden gelen opsiyonel Tkinter olay nesnesi.

  * **`_on_media_sidebar_selected(self, _event)`**
    * **İşlevi:** Görseller sekmesinden seçilen görselin belgedeki konumuna atlar.
    * **Parametreler:**
      * `_event`: Görsel ağacı seçiminden gelen opsiyonel Tkinter olay nesnesi.

  * **`_on_note_sidebar_selected(self, _event)`**
    * **İşlevi:** Yorum/Dipnot sekmesinden seçilen notun belgedeki konumuna atlar.
    * **Parametreler:**
      * `_event`: Not ağacı seçiminden gelen opsiyonel Tkinter olay nesnesi.

  * **`_sync_toc_scroll_spy(self, top_line)`**
    * **İşlevi:** Belge kaydırıldıkça aktif başlığı Başlıklar ağacında vurgular; tıklama kilidi aktifken seçimi korur.
    * **Parametreler:**
      * `top_line`: Belge görünümünün üst kenarındaki güncel 1-tabanlı satır numarası.

  * **`_clear_spy_pending(self, iid)`**
    * **İşlevi:** Scroll-Spy kaynaklı geçici olay bastırma işaretini güvenli biçimde temizler.
    * **Parametreler:**
      * `iid`: Olay bastırma kilidi temizlenecek ağaç öğesi kimliği (opsiyonel).

  * **`_on_media_sidebar_double_click(self, _event)`**
    * **İşlevi:** Görseller sekmesinde çift tıklanan görseli tam boyut Lightbox penceresinde açar.
    * **Parametreler:**
      * `_event`: Görsel ağacından gelen `<Double-1>` opsiyonel Tkinter olay nesnesi.

  * **`_on_media_sidebar_context_menu(self, event)`**
    * **İşlevi:** Görseller sekmesinde sağ tıklanan görsel için kaydet/kopyala/aç menüsünü gösterir.
    * **Parametreler:**
      * `event`: Sağ tıklanan öğe koordinatını taşıyan `<Button-3>` Tkinter olay nesnesi.

  * **`_on_table_sidebar_context_menu(self, event)`**
    * **İşlevi:** Tablolar sekmesinde sağ tıklanan tablo için Excel/Markdown/CSV dışa aktarım menüsünü gösterir.
    * **Parametreler:**
      * `event`: Sağ tıklanan öğe koordinatını taşıyan `<Button-3>` Tkinter olay nesnesi.

  * **`_capture_toc_scroll_lock(self)`**
    * **İşlevi:** Başlık tıklaması sonrası mevcut dikey kaydırma oranını kilit referansı olarak kaydeder.


#### Bağımsız Fonksiyonlar

* **`_fold_sidebar_text(text)`**
  * **İşlevi:** Sol panel filtresi için Türkçe duyarlı küçük harf normalizasyonu uygular.
  * **Parametreler:**
    * `text`: Küçük harfe indirgenecek filtre veya etiket metni.

* **`build_heading_hierarchy_items(toc_entries)`**
  * **İşlevi:** Düz başlık girdilerinden düzey yığını (H1→H2→H3) ile üst-alt ebeveyn ilişkili ağaç listesi kurar.
  * **Parametreler:**
    * `toc_entries`: Çiziciden toplanan `(etiket, düzey, işaret_adı)` demetleri listesi.

* **`summarize_docx_table_item(tbl, mark_name)`**
  * **İşlevi:** DocxRichTable nesnesinden satır×sütun boyutu ve ilk satır özeti üretir.
  * **Parametreler:**
    * `tbl`: Özetlenecek `DocxRichTable` tablo nesnesi.
    * `mark_name`: Tablonun belgedeki Tk başlangıç işareti adı.

* **`scroll_text_index_to_top(text_widget, target_index, top_pad_lines)`**
  * **İşlevi:** Belge içi hedef konumu (başlık/tablo/görsel/not) görünümün üst kısmına hizalayarak kaydırır.
  * **Parametreler:**
    * `text_widget`: Kaydırmanın uygulanacağı `tk.Text` belge bileşeni.
    * `target_index`: Atlanacak hedef Tk metin konumu veya işaret adı.
    * `top_pad_lines`: Üst kenarda bırakılacak güvenlik satırı payı.


---

### [ib_test_docx_viewer_p2c.py](ib_test_docx_viewer_p2c.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-2C (PanedWindow, 4 sekmeli gezinme paneli, hiyerarşik başlıklar ve Scroll-Spy) testleri.

#### `TestDocxViewerPaket2C` (Sınıf)

Paket-2C PanedWindow, hiyerarşik başlıklar, filtre, Scroll-Spy ve 4 sekmeli panel testleri.

  * **`test_paned_window_sidebar_toggle_and_focus_mode_compatibility(self)`**
    * **İşlevi:** Sol panelin tk.PanedWindow içinde açılıp kapandığını ve odak moduyla uyumlu çalıştığını doğrular.

  * **`test_hierarchical_headings_tree_and_live_filter(self)`**
    * **İşlevi:** H1→H2→H3 iç içe başlık yapısını ve anlık arama filtresini doğrular.

  * **`test_scroll_spy_and_top_aligned_heading_jump(self)`**
    * **İşlevi:** Belge kaydırınca Scroll-Spy'ın aktif başlığı vurguladığını ve tıklamanın başlığı üste hizaladığını doğrular.

  * **`test_tables_media_and_notes_sidebar_tabs(self)`**
    * **İşlevi:** Tablolar, Görseller ve Yorumlar/Dipnotlar sekmelerinin öğeleri listeleyip atlama yaptığını doğrular.

  * **`test_empty_sidebar_auto_hides_only_when_all_tabs_empty(self)`**
    * **İşlevi:** Başlık olmasa bile tablo varsa panelin açık kaldığını, tüm sekmeler boşsa gizlendiğini doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_p2c_docx(out_path, mode)`**
  * **İşlevi:** Test senaryolarına göre çok düzeyli başlık, tablo, görsel, dipnot/yorum veya düz .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosyasının yolu.
    * `mode`: Belge içeriği şablon modu (`rich`, `full`, `long`, `empty`, `table_only`).


---

### [ib_docx_media_mixin.py](ib_docx_media_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için çift tıkla görsel Lightbox (`%25–%400`, 90° döndürme), görsel sağ tık kaydet/`CF_DIB` panoya kopyalama ve toplu medya çıkarma işlemlerini sağlar.

#### `DocxImageLightbox` (Sınıf)

Belge içi görseller için yakınlaştırma (%25-%400), 90° döndürme ve kaydet/kopyala penceresi.

  * **`__init__(self, parent, filename, raw_bytes, owner_mixin, media_path)`**
    * **İşlevi:** Lightbox inceleme penceresini görsel baytları ve yakınlaştırma/döndürme araç çubuğuyla açar.
    * **Parametreler:**
      * `parent`: İnceleme penceresinin bağlanacağı üst pencere.
      * `filename`: Pencere başlığı ve bilgi şeridinde gösterilecek görsel dosya adı.
      * `raw_bytes`: Belgeden okunan ham görsel baytları.
      * `owner_mixin`: Kaydet/kopyala işlemlerini yönlendirebilecek üst `DocxMediaMixin` örneği.
      * `media_path`: `.docx` arşivi içindeki görsel yolu (`word/media/...`).

  * **`_build_ui(self)`**
    * **İşlevi:** Üst kontrol çubuğunu, kaydırılabilir görsel tuvalini ve alt bilgi şeridini oluşturur.

  * **`_bind_events(self)`**
    * **İşlevi:** Klavye kısayolları ve fare sürükleme/yakınlaştırma olaylarını bağlar.

  * **`_on_mousewheel(self, event)`**
    * **İşlevi:** Fare tekerleği ile %25 adımlı yakınlaştırma veya uzaklaştırma uygular.
    * **Parametreler:**
      * `event`: Tuval üzerinden gelen fare tekerleği olay nesnesi.

  * **`set_zoom(self, pct)`**
    * **İşlevi:** Yakınlaştırma yüzdesini %25-%400 sınırları içinde ayarlayıp görseli yeniler.
    * **Parametreler:**
      * `pct`: Uygulanacak hedef yakınlaştırma yüzdesi.

  * **`zoom_in(self)`**
    * **İşlevi:** Görseli %25 yakınlaştırır.

  * **`zoom_out(self)`**
    * **İşlevi:** Görseli %25 uzaklaştırır.

  * **`reset_zoom(self)`**
    * **İşlevi:** Yakınlaştırmayı varsayılan %100 ölçeğine döndürür.

  * **`set_rotation(self, deg)`**
    * **İşlevi:** Döndürme açısını 90 derece modunda ayarlar ve tuvali yeniler.
    * **Parametreler:**
      * `deg`: Saat yönünde uygulanacak derece cinsinden döndürme açısı.

  * **`rotate_cw(self)`**
    * **İşlevi:** Görseli saat yönünde 90° döndürür.

  * **`rotate_ccw(self)`**
    * **İşlevi:** Görseli saat yönünün tersine 90° döndürür.

  * **`_render_canvas_image(self)`**
    * **İşlevi:** Mevcut yakınlaştırma ve döndürme değerleriyle görseli tuvalde çizer.

  * **`_on_copy_clicked(self)`**
    * **İşlevi:** Görseli aktif döndürme haliyle panoya kopyalar ve bilgi etiketini günceller.

  * **`_on_save_clicked(self)`**
    * **İşlevi:** Kullanıcıya kaydetme yolu sorup görseli diske kaydeder.

#### `DocxMediaMixin` (Sınıf)

DocxViewerDialog için çift tıkla görsel Lightbox, görsel sağ tık menüsü ve toplu medya dışa aktarma sağlar.

  * **`_init_docx_media_state(self)`**
    * **İşlevi:** Görsel inceleme penceresi durumunu başlatır.

  * **`_build_ordered_media_paths(self)`**
    * **İşlevi:** Belge içine yerleştirilmiş ve sondaki galeri görsellerinin çizim sırasındaki yol listesini döndürür.

  * **`get_media_path_at_text_index(self, tk_index)`**
    * **İşlevi:** Verilen Tk metin konumunda veya aynı satırın bitişiğinde gömülü görsel varsa arşiv yolunu döndürür.
    * **Parametreler:**
      * `tk_index`: Tıklanan veya incelenen Tk `Text` dizini (`satır.sütun` veya `@x,y`).

  * **`_get_media_item_info(self, media_path)`**
    * **İşlevi:** Belge içi görselin dosya adını ve ham baytlarını döndürür.
    * **Parametreler:**
      * `media_path`: `.docx` arşivi içindeki medya dosyası yolu.

  * **`open_image_lightbox(self, media_path)`**
    * **İşlevi:** Seçilen gömülü görseli yakınlaştırma/döndürme destekli bağımsız Lightbox penceresinde açar.
    * **Parametreler:**
      * `media_path`: İncelenecek görselin `.docx` arşiv yolu.

  * **`save_media_item_as(self, media_path, dest_path)`**
    * **İşlevi:** Tekil gömülü görseli kullanıcının seçeceği konuma farklı kaydeder.
    * **Parametreler:**
      * `media_path`: Kaydedilecek görselin `.docx` arşiv yolu.
      * `dest_path`: Hedef dosya yolu (`None` ise kaydetme iletişim kutusu açılır).

  * **`copy_media_item_to_clipboard(self, media_path)`**
    * **İşlevi:** Gömülü görseli CF_DIB bitmap olarak sistem panosuna kopyalar.
    * **Parametreler:**
      * `media_path`: Panoya kopyalanacak görselin `.docx` arşiv yolu.

  * **`extract_all_embedded_media(self, dest_dir)`**
    * **İşlevi:** Belgedeki tüm gömülü medya dosyalarını seçilen klasöre topluca çıkarır.
    * **Parametreler:**
      * `dest_dir`: Medyaların çıkarılacağı hedef klasör yolu (`None` ise klasör seçici açılır).

  * **`_on_doc_double_click(self, event)`**
    * **İşlevi:** Belgede gömülü bir görsele çift tıklandığında Lightbox penceresini açar.
    * **Parametreler:**
      * `event`: Belge alanında gerçekleşen `<Double-Button-1>` Tkinter olay nesnesi.

  * **`_show_media_context_menu(self, event, media_path)`**
    * **İşlevi:** Sol panel Görseller sekmesi için görsel odaklı sağ tık bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Menü konumunu belirleyen `<Button-3>` Tkinter olay nesnesi.
      * `media_path`: Bağlam menüsünün işlem yapacağı görsel arşiv yolu.

  * **`_destroy_media_windows(self)`**
    * **İşlevi:** Açık Lightbox görsel inceleme penceresini güvenli biçimde kapatır.



#### Bağımsız Fonksiyonlar

* **`pil_image_to_cf_dib_bytes(pil_img)`**
  * **İşlevi:** PIL Image nesnesini Windows CF_DIB pano biçimi için BMP dosya başlığı atılmış bayt dizisine çevirir.
  * **Parametreler:**
    * `pil_img`: `CF_DIB` baytlarına dönüştürülecek kaynak `PIL.Image.Image` nesnesi.

* **`copy_image_bytes_to_clipboard(raw_bytes)`**
  * **İşlevi:** Ham görsel baytlarını CF_DIB (Windows uyumlu bitmap) biçiminde sistem panosuna kopyalar.
  * **Parametreler:**
    * `raw_bytes`: Panoya kopyalanacak ham görsel dosya baytları.

* **`save_image_bytes_to_path(raw_bytes, dest_path)`**
  * **İşlevi:** Görsel baytlarını hedef uzantıya uygun biçimde (gerektiğinde dönüştürerek) diske kaydeder.
  * **Parametreler:**
    * `raw_bytes`: Kaydedilecek ham görsel baytları.
    * `dest_path`: Oluşturulacak hedef dosya yolu.

* **`extract_all_docx_media_to_dir(docx_path, dest_dir)`**
  * **İşlevi:** Word (.docx) arşivindeki tüm word/media/* dosyalarını çakışmasız adlarla hedef klasöre çıkarır.
  * **Parametreler:**
    * `docx_path`: Medyaları çıkarılacak `.docx` dosyasının tam yolu.
    * `dest_dir`: Çıkarılan medya dosyalarının yazılacağı hedef klasör.


---

### [ib_test_docx_viewer_p3a.py](ib_test_docx_viewer_p3a.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-3A (görsel Lightbox, CF_DIB pano kopyalama, kaydetme ve toplu medya çıkarma) testleri.

#### `TestDocxViewerPaket3A` (Sınıf)

Paket-3A Lightbox, CF_DIB pano kopyalama, kaydetme ve toplu medya çıkarma testleri.

  * **`test_cf_dib_conversion_and_mocked_clipboard_copy(self)`**
    * **İşlevi:** RGBA görselin CF_DIB başlığına dönüştürüldüğünü ve win32clipboard çağrılarını doğrular.

  * **`test_extract_all_docx_media_to_dir_and_save_single_image(self)`**
    * **İşlevi:** Tekil görsel kaydetmeyi (PNG→JPG dönüşümü dahil) ve toplu medya çıkarmayı doğrular.

  * **`test_get_media_path_at_text_index_and_double_click_lightbox(self)`**
    * **İşlevi:** Görsel konum tespitini ve çift tıkla Lightbox açılmasını (düz metinde açılmadığını) doğrular.

  * **`test_lightbox_zoom_bounds_rotation_and_info_label(self)`**
    * **İşlevi:** Lightbox penceresinin %25-%400 yakınlaştırma, 90° döndürme ve bilgi şeridini doğrular.

  * **`test_sidebar_media_tab_double_click_and_bulk_extract(self)`**
    * **İşlevi:** Sol Görseller sekmesinden çift tıkla Lightbox açılmasını ve toplu medya çıkarmayı doğrular.


#### Bağımsız Fonksiyonlar

* **`_make_sample_png_bytes(width, height, rgba)`**
  * **İşlevi:** Testler için bellekte örnek PNG görsel baytları üretir.
  * **Parametreler:**
    * `width`: Oluşturulacak test PNG görselinin piksel genişliği.
    * `height`: Oluşturulacak test PNG görselinin piksel yüksekliği.
    * `rgba`: Saydam alfa kanalı (`RGBA`) veya düz `RGB` üretim bayrağı.

* **`_build_p3a_docx(out_path)`**
  * **İşlevi:** Satır içi PNG ve ek medya görselleri içeren örnek .docx oluşturur.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosyasının hedef yolu.


---

### [ib_docx_rich_extras_mixin.py](ib_docx_rich_extras_mixin.py)

**Modül Tanımı:** DOCX zengin görüntüleyici için köprü etkileşimi, satır içi görsel ve belge sonu ek bölüm çizim eklentileri.

#### `DocxRichExtrasMixin` (Sınıf)

DocxRichRenderer için bağlantı etkileşimi, görsel çizimi ve belge sonu ek bölüm yardımcılarını sağlar.

  * **`_has_active_selection(self)`**
    * **İşlevi:** Metin bileşeninde aktif bir kullanıcı seçimi bulunup bulunmadığını döndürür.

  * **`_trigger_link_click(self, url)`**
    * **İşlevi:** Tıklanan köprüyü tanımlı geri-çağırım veya güvenli tarayıcı açıcı üzerinden yürütür.
    * **Parametreler:**
      * `url`: Açılacak köprünün hedef URL adresi.

  * **`_get_link_tag(self, url)`**
    * **İşlevi:** Verilen URL için üzerine gelme imleci ve tıklama olayları bağlı ortak bağlantı etiketini döndürür.
    * **Parametreler:**
      * `url`: Etikete bağlanacak hedef köprü URL adresi.

  * **`get_hyperlink_at_index(self, tk_index)`**
    * **İşlevi:** Belirtilen Tk metin konumunda varsa köprü URL adresini, yoksa boş metin döndürür.
    * **Parametreler:**
      * `tk_index`: İncelenecek Tkinter Text konum dizisi (ör. `'@x,y'` veya `'1.5'`).

  * **`_insert_inline_image(self, media_path, target_w, target_h, para_tag)`**
    * **İşlevi:** Belge içindeki görseli tam bulunduğu noktaya ölçekli ve paragraf hizalamasıyla yerleştirir.
    * **Parametreler:**
      * `media_path`: `.docx` arşivi içindeki görsel dosya yolu.
      * `target_w`: Belgeden okunan hedef piksel genişliği (0 ise otomatik).
      * `target_h`: Belgeden okunan hedef piksel yüksekliği (0 ise otomatik).
      * `para_tag`: Görsele ve satır sonuna uygulanacak paragraf hizalama/kenar boşluğu etiketi.

  * **`_insert_cell_inline_image(self, media_path, target_w, target_h, max_box_w, para_tag)`**
    * **İşlevi:** Tablo hücresi içindeki gömülü görseli sütun genişliğine sığacak biçimde satır içi ve dikey ortalı yerleştirir.
    * **Parametreler:**
      * `media_path`: `.docx` arşivi içindeki görsel dosya yolu.
      * `target_w`: Belgeden okunan hedef piksel genişliği (0 ise otomatik).
      * `target_h`: Belgeden okunan hedef piksel yüksekliği (0 ise otomatik).
      * `max_box_w`: Görselin sığdırılacağı maksimum hücre içi piksel genişliği.
      * `para_tag`: Hücre arka planı ve hizalaması için görsel karakterine eklenecek paragraf tag'i.

  * **`_render_tail(self, doc, truncated_cnt)`**
    * **İşlevi:** Belge sonundaki ek bölümleri, satır içi çizilmemiş görselleri ve kırpılma notunu ekler.
    * **Parametreler:**
      * `doc`: Ek bölüm ve medya listesi okunacak `DocxRichDocument` nesnesi.
      * `truncated_cnt`: Ön izleme sınırı nedeniyle gösterilmeyen kalan paragraf/tablo sayısı.

  * **`_build_note_previews(self, doc)`**
    * **İşlevi:** Belgedeki dipnot ve sonnot öğelerinden durum çubuğu kısa önizleme metinlerini hazırlar.
    * **Parametreler:**
      * `doc`: Ek not öğeleri taranacak `DocxRichDocument` nesnesi.

  * **`_get_note_ref_tag(self, kind, note_id)`**
    * **İşlevi:** Dipnot veya sonnot numarası için üzerine gelme önizlemesi ve tıklamayla atlama etiketi döndürür.
    * **Parametreler:**
      * `kind`: Referans türü (`footnote` veya `endnote`).
      * `note_id`: İlgili dipnot/sonnot kimlik numarası.

  * **`get_note_ref_at_index(self, tk_index)`**
    * **İşlevi:** Belirtilen Tk metin konumunda dipnot/sonnot referansı varsa (kind, note_id) döndürür.
    * **Parametreler:**
      * `tk_index`: İncelenecek Tkinter Text konum dizisi (ör. `'@x,y'` veya `'1.5'`).

  * **`jump_to_note(self, kind, note_id)`**
    * **İşlevi:** Tıklanan referansın karşılık geldiği dipnot/sonnot bölümüne kaydırır.
    * **Parametreler:**
      * `kind`: Referans türü (`footnote` veya `endnote`).
      * `note_id`: Hedef dipnot/sonnot kimlik numarası.

  * **`_get_rev_tag(self, rev_type, author, date)`**
    * **İşlevi:** İzlenen revizyon (ekleme/silme) parçası için fare üzerine gelmede yazar/tarih bilgisi gösteren tag döndürür.
    * **Parametreler:**
      * `rev_type`: Revizyon türü (`ins` veya `del`).
      * `author`: Değişikliği yapan yazar adı.
      * `date`: Değişiklik tarihi.

  * **`get_revision_at_index(self, tk_index)`**
    * **İşlevi:** Belirtilen Tk metin konumunda Track Changes revizyonu varsa (rev_type, author, date) döndürür.
    * **Parametreler:**
      * `tk_index`: İncelenecek Tkinter Text konum dizisi (ör. `'@x,y'` veya `'1.5'`).

  * **`_insert_floating_image(self, media_path, target_w, target_h, align, pos_h_px, pos_v_px)`**
    * **İşlevi:** Yüzen (<wp:anchor>) görseli metin akışını itmeden çapa paragrafı üzerinde overlay olarak yerleştirir.
    * **Parametreler:**
      * `media_path`: DOCX arşivi içinden baytları okunacak ve fare etkileşimlerine iletilecek gömülü görselin medya yoludur (str).
      * `target_w`: Görselin piksel cinsinden hedeflenen genişliğidir ve 0 verilirse özgün genişlik yakınlaştırma katsayısıyla ölçeklenir (int, varsayılan 0).
      * `target_h`: İmza uyumluluğu için alınan piksel cinsinden hedef yükseklik parametresidir ancak gerçek yükseklik görselin özgün en-boy oranından hesaplanır (int, varsayılan 0).
      * `align`: Yüzen görselin yatay hizalamasını belirleyen metin değeridir ve boş verilirse 'right' uygulanır (str, varsayılan "right").
      * `pos_h_px`: Yazı boyutu ve yakınlaştırma ölçeğiyle çarpılarak katman yöneticisine iletilen yatay piksel ofsetidir (int, varsayılan 0).
      * `pos_v_px`: Yazı boyutu ve yakınlaştırma ölçeğiyle çarpılarak katman yöneticisine iletilen dikey piksel ofsetidir (int, varsayılan 0).


---

### [ib_docx_table_ops.py](ib_docx_table_ops.py)

**Modül Tanımı:** DOCX çok sütunlu tablo dinamik hizalama yardımcıları ve tablo dışa aktarım (TSV / Markdown / CSV) eklentisi.

#### `DocxTableOpsMixin` (Sınıf)

DocxViewerDialog için belge ve yan panel üzerinden tablo kopyalama/dışa aktarma işlemleri sağlar.

  * **`_get_table_by_index(self, table_index)`**
    * **İşlevi:** Belge öğeleri içinden verilen 1-tabanlı table_index değerine karşılık gelen tabloyu döndürür.
    * **Parametreler:**
      * `table_index`: Aranan tablonun 1-tabanlı sıra numarası.

  * **`get_table_at_text_index(self, tk_index)`**
    * **İşlevi:** Verilen Tk metin konumunda yer alan en içteki tablo nesnesini (varsa) döndürür.
    * **Parametreler:**
      * `tk_index`: İncelenecek Tkinter Text konum dizisi (ör. `'@x,y'`).

  * **`_copy_table_payload(self, payload, status_ok)`**
    * **İşlevi:** Tablo çıktısını panoya kopyalar ve durum çubuğunu günceller.
    * **Parametreler:**
      * `payload`: Panoya yazılacak TSV veya Markdown metni.
      * `status_ok`: Başarılı kopyalama sonrası durum çubuğuna yazılacak ileti.

  * **`copy_table_as_tsv(self, table_index)`**
    * **İşlevi:** Seçili tabloyu Excel'e yapıştırılabilir TSV biçiminde panoya kopyalar.
    * **Parametreler:**
      * `table_index`: Kopyalanacak tablonun 1-tabanlı sıra numarası.

  * **`copy_table_as_markdown(self, table_index)`**
    * **İşlevi:** Seçili tabloyu Markdown biçiminde panoya kopyalar.
    * **Parametreler:**
      * `table_index`: Kopyalanacak tablonun 1-tabanlı sıra numarası.

  * **`export_table_as_csv(self, table_index, dest_path)`**
    * **İşlevi:** Seçili tabloyu CSV dosyasına kaydeder; yol verilmezse kayıt penceresi açar.
    * **Parametreler:**
      * `table_index`: Dışa aktarılacak tablonun 1-tabanlı sıra numarası.
      * `dest_path`: Doğrudan kayıt hedefi (`None` ise kullanıcıya kaydetme penceresi açılır).

  * **`_show_table_context_menu(self, event, table_index)`**
    * **İşlevi:** Belge veya yan panelde sağ tıklanan tablo için TSV/Markdown/CSV bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Menünün açılacağı ekran koordinatını taşıyan `<Button-3>` olayı.
      * `table_index`: Sağ tıklanan tablonun 1-tabanlı sıra numarası.

  * **`_iter_doc_tables(self)`**
    * **İşlevi:** Belgedeki tüm üst düzey ve iç içe tabloları sırayla döndürür.

  * **`_get_table_cell_selection_text(self)`**
    * **İşlevi:** Görsel tablo ızgarasında seçili hücre/aralık metnini döndürür.

  * **`select_table_in_document(self, table_index)`**
    * **İşlevi:** Tek sütunlu kutu veya belge içi tablonun tüm metnini doc_text üzerinde seçer.
    * **Parametreler:**
      * `table_index`: doc_text üzerindeki 'docx_tbl_idx_<n>' etiketi aracılığıyla tüm metni seçilecek tablonun 1-tabanlı sıra numarasıdır (int).

  * **`_select_active_grid_cell(self)`**
    * **İşlevi:** Sağ tıklanan görsel tablo hücresinin tüm metnini seçer.


#### Bağımsız Fonksiyonlar

* **`_cell_plain_text(cell)`**
  * **İşlevi:** Tablo hücresi içindeki paragraf ve run metinlerini tek satırlık temiz metne dönüştürür.
  * **Parametreler:**
    * `cell`: Metni çıkarılacak `DocxRichCell` nesnesi.

* **`_cell_visual_score(cell)`**
  * **İşlevi:** Hücrenin metin ve satır içi görsel genişliğine göre tahmini karakter ağırlığını hesaplar.
  * **Parametreler:**
    * `cell`: Ağırlığı hesaplanacak `DocxRichCell` nesnesi.

* **`compute_table_column_widths(tbl, avail_px, min_col_px, max_col_px, zoom_scale)`**
  * **İşlevi:** Tablodaki tüm satırlar ve grid_span değerleri için piksel cinsinden dengeli sütun genişliklerini hesaplar.
  * **Parametreler:**
    * `tbl`: Sütun genişlikleri hesaplanacak `DocxRichTable` nesnesi.
    * `avail_px`: Kullanılabilir toplam tablo piksel genişliği.
    * `min_col_px`: Tek bir sütuna verilebilecek en küçük piksel genişliği.
    * `max_col_px`: Tek bir sütuna verilebilecek en büyük piksel genişliği.
    * `zoom_scale`: Tablonun açık DXA sütun genişliklerini piksele dönüştürürken 0.5 ile 3.0 aralığına sınırlandırılarak uygulanan yakınlaştırma ölçeğidir (float, varsayılan 1.0).

* **`compute_row_tabstops(row_cells, col_widths, base_left_px)`**
  * **İşlevi:** Satır içindeki her hücrenin grid_span değerine göre Tk Text tab duraklarını üretir.
  * **Parametreler:**
    * `row_cells`: Satırı oluşturan `DocxRichCell` nesneleri listesi.
    * `col_widths`: Tablo geneli için hesaplanan mantıksal sütun genişlikleri (piksel).
    * `base_left_px`: İlk sütunun sol başlangıç piksel girintisi.

* **`docx_table_to_matrix(tbl)`**
  * **İşlevi:** Tabloyu birleşik hücreleri (grid_span) hizalayarak 2 boyutlu metin matrisine dönüştürür.
  * **Parametreler:**
    * `tbl`: Matrise dönüştürülecek `DocxRichTable` nesnesi.

* **`format_docx_table_as_tsv(tbl)`**
  * **İşlevi:** Tabloyu Excel ve hesap tablolarına doğrudan yapıştırılabilir TSV metnine çevirir.
  * **Parametreler:**
    * `tbl`: TSV biçimine çevrilecek `DocxRichTable` nesnesi.

* **`format_docx_table_as_markdown(tbl)`**
  * **İşlevi:** Tabloyu GitHub Flavored Markdown tablo biçimine dönüştürür.
  * **Parametreler:**
    * `tbl`: Markdown biçimine çevrilecek `DocxRichTable` nesnesi.

* **`export_docx_table_to_csv(tbl, dest_path)`**
  * **İşlevi:** Tablo içeriğini Excel Türkçe uyumlu UTF-8 BOM kodlamalı CSV dosyasına yazar.
  * **Parametreler:**
    * `tbl`: Dışa aktarılacak `DocxRichTable` nesnesi.
    * `dest_path`: Yazılacak hedef `.csv` dosya yolu.

* **`get_cell_alignment(cell)`**
  * **İşlevi:** Tablo hücresinin ilk içerikli paragrafından veya görsel konumundan etkin hizalamayı ('left'/'center'/'right') döndürür.
  * **Parametreler:**
    * `cell`: Hizalama bilgisi okunacak `DocxRichCell` nesnesi.

* **`compute_aligned_row_tabstops(row_cells, col_widths, base_left_px)`**
  * **İşlevi:** Hücre hizalamalarına göre kesin artan Tk Text tab duraklarını, hizalama listesini ve hizalı mod bayrağını döndürür.
  * **Parametreler:**
    * `row_cells`: Satır içindeki `DocxRichCell` hücre listesi.
    * `col_widths`: Sütunların piksel cinsinden genişlik listesi.
    * `base_left_px`: Satırın soldan başlangıç girintisi (piksel).

* **`iter_all_docx_tables(elements)`**
  * **İşlevi:** Belge öğeleri içindeki tüm üst düzey ve iç içe tabloları sırayla düz liste olarak döndürür.
  * **Parametreler:**
    * `elements`: Belge gövdesindeki `DocxRichParagraph` ve `DocxRichTable` öğeleri listesi.


---

### [ib_test_docx_viewer_p3b.py](ib_test_docx_viewer_p3b.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-3B (akıllı çok sütunlu tablo hizalama, hücre içi görsel, grid_span, tablo TSV/Markdown/CSV ve medya düğmesi yerleşimi) testleri.

#### `TestDocxViewerPaket3B` (Sınıf)

Paket-3B tablo hizalama, hücre içi görsel, birleşik hücre ve dışa aktarım testleri.

  * **`test_dynamic_column_tabstops_and_grid_span(self)`**
    * **İşlevi:** Dinamik sütun genişliklerinin ve grid_span tab duraklarının hizalandığını doğrular.

  * **`test_table_export_tsv_markdown_and_csv(self)`**
    * **İşlevi:** grid_span uyumlu TSV, Markdown ve UTF-8 BOM CSV dışa aktarımını doğrular.

  * **`test_multicolumn_cell_inline_image_tabstops_and_button_layout(self)`**
    * **İşlevi:** Çok sütunlu tabloda hücre görseli, tab durakları, tablo etiketi ve medya çıkarma düğmesi yerleşimini doğrular.

  * **`test_viewer_table_clipboard_csv_and_sidebar_menu(self)`**
    * **İşlevi:** TSV/Markdown pano kopyalama, CSV dışa aktarma ve Tablolar yan panel sağ tık menüsünü doğrular.


#### Bağımsız Fonksiyonlar

* **`_make_png_bytes(width, height)`**
  * **İşlevi:** Bellekte örnek PNG baytları üretir.
  * **Parametreler:**
    * `width`: Üretilecek görselin piksel genişliği.
    * `height`: Üretilecek görselin piksel yüksekliği.

* **`_cell(text, span, img_path, img_w, img_h)`**
  * **İşlevi:** Testler için tek paragraflı örnek tablo hücresi üretir.
  * **Parametreler:**
    * `text`: Hücre içi düz metin değeri.
    * `span`: Hücrenin yatayda kapladığı sütun sayısı (`grid_span`).
    * `img_path`: Varsa hücre içi görsel arşiv yolu.
    * `img_w`: Görsel piksel genişliği.
    * `img_h`: Görsel piksel yüksekliği.

* **`_build_p3b_docx(out_path)`**
  * **İşlevi:** Çok sütunlu, hücre içi görselli ve gridSpan birleşik hücreli örnek .docx oluşturur.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.


---

### [ib_test_docx_viewer_p3c.py](ib_test_docx_viewer_p3c.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-3C (endnotes.xml, yorum yazar/tarih, w:vertAlign üst/alt simge ve tıklanabilir dipnot/sonnot referansları) testleri.

#### `TestDocxViewerPaket3C` (Sınıf)

Paket-3C endnotes.xml, yorum yazar/tarih, üst/alt simge ve tıklanabilir referans testleri.

  * **`test_parse_endnotes_comments_vertalign_and_note_refs(self)`**
    * **İşlevi:** endnotes.xml, yazar/tarihli yorum, w:vertAlign ve dipnot/sonnot referans ayrıştırmasını doğrular.

  * **`test_vertalign_rendering_badges_scope_search_and_sidebar_notes(self)`**
    * **İşlevi:** Üst/alt simge offset çizimini, yorum yazar/tarih rozetini, sonnot kapsam aramasını ve Notlar sekmesini doğrular.

  * **`test_clickable_footnote_and_endnote_hover_and_jump(self)`**
    * **İşlevi:** Dipnot/sonnot referanslarına üzerine gelmede önizleme ve tıklandığında atlama davranışını doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_p3c_docx(out_path)`**
  * **İşlevi:** Üst/alt simge, dipnot/sonnot referansı, endnotes.xml ve yazarlı/tarihli yorum içeren geçici .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici test `.docx` dosyasının hedef yolu.


---

### [ib_docx_export.py](ib_docx_export.py)

**Modül Tanımı:** Word (.docx) belgeleri için kendi kendine yeten HTML (base64 + @media print), Markdown ve MS Word COM yazdırma motoru.

#### Bağımsız Fonksiyonlar

* **`_guess_media_mime(media_path)`**
  * **İşlevi:** Görsel dosya uzantısına göre HTML data-URI için uygun MIME türünü döndürür.
  * **Parametreler:**
    * `media_path`: Uzantısından MIME türü çıkarılacak gömülü medya yolu.

* **`_safe_link_href(url)`**
  * **İşlevi:** Yalnızca güvenli http/https/mailto bağlantı şemalarına izin verir.
  * **Parametreler:**
    * `url`: Doğrulanacak hedef köprü adresi.

* **`_valid_css_hex(raw)`**
  * **İşlevi:** Geçerli #RRGGBB renk kodunu döndürür, geçersizse boş string verir.
  * **Parametreler:**
    * `raw`: Denetlenecek hex renk kodu metni.

* **`_render_rich_run_html(run, docx_path, embed_images, max_img_bytes)`**
  * **İşlevi:** Tek bir DocxRichRun öğesini inline stilli güvenli HTML parçasına dönüştürür.
  * **Parametreler:**
    * `run`: HTML'e çevrilecek `DocxRichRun` nesnesi.
    * `docx_path`: Satır içi görsellerin okunacağı kaynak `.docx` dosya yolu.
    * `embed_images`: Görsellerin base64 data-URI olarak gömülüp gömülmeyeceği.
    * `max_img_bytes`: Base64 olarak gömülecek görsel başına maksimum bayt sınırı.

* **`_render_rich_para_html(para, docx_path, embed_images, max_img_bytes)`**
  * **İşlevi:** Tek bir DocxRichParagraph öğesini başlık, liste öneki ve paragraf biçimiyle HTML'e çevirir.
  * **Parametreler:**
    * `para`: Dönüştürülecek `DocxRichParagraph` nesnesi.
    * `docx_path`: Paragraf içi görsellerin okunacağı kaynak `.docx` yolu.
    * `embed_images`: Görsellerin base64 olarak gömülüp gömülmeyeceği.
    * `max_img_bytes`: Görsel başına maksimum bayt sınırı.

* **`_render_rich_table_html(tbl, docx_path, embed_images, max_img_bytes)`**
  * **İşlevi:** DocxRichTable öğesini colspan ve hücre stilleri korunmuş HTML tablosuna çevirir.
  * **Parametreler:**
    * `tbl`: Dönüştürülecek `DocxRichTable` nesnesi.
    * `docx_path`: Hücre içi görsellerin okunacağı kaynak `.docx` yolu.
    * `embed_images`: Görsellerin base64 olarak gömülüp gömülmeyeceği.
    * `max_img_bytes`: Görsel başına maksimum bayt sınırı.

* **`docx_rich_to_html_fragment(doc, docx_path, embed_images, max_img_bytes)`**
  * **İşlevi:** DocxRichDocument içeriğini belge gövdesi, dipnot/sonnot/yorum ve medyasıyla HTML parçasına çevirir.
  * **Parametreler:**
    * `doc`: HTML'e dönüştürülecek `DocxRichDocument` nesnesi.
    * `docx_path`: Gömülü medyaların okunacağı `.docx` dosya yolu.
    * `embed_images`: Görsellerin base64 data-URI olarak gömülüp gömülmeyeceği.
    * `max_img_bytes`: Görsel başına maksimum bayt sınırı.

* **`docx_rich_to_standalone_html(doc, title, docx_path, embed_images, auto_print)`**
  * **İşlevi:** Çevrimdışı ve yazdırılabilir A4 sayfa düzeninde tam HTML belgesi üretir.
  * **Parametreler:**
    * `doc`: Dönüştürülecek `DocxRichDocument` nesnesi.
    * `title`: HTML belge başlığı ve üst yazdırma şeridi adı.
    * `docx_path`: Gömülü görsellerin okunacağı kaynak `.docx` yolu.
    * `embed_images`: Görsellerin base64 data-URI olarak gömülüp gömülmeyeceği.
    * `auto_print`: Açılışta otomatik `window.print()` betiği eklenip eklenmeyeceği.

* **`export_docx_to_html_file(doc, dest_path, title, docx_path, auto_print)`**
  * **İşlevi:** Zengin Word belgesini çevrimdışı base64 görselli HTML dosyasına UTF-8 olarak kaydeder.
  * **Parametreler:**
    * `doc`: Kaydedilecek `DocxRichDocument` nesnesi.
    * `dest_path`: Yazılacak hedef `.html` dosya yolu.
    * `title`: İsteğe bağlı sayfa başlığı (boşsa dosya adı kullanılır).
    * `docx_path`: Medyaların okunacağı kaynak `.docx` yolu.
    * `auto_print`: Açılışta yazdırma penceresini tetikleyen betiğin eklenip eklenmeyeceği.

* **`_run_to_markdown(run)`**
  * **İşlevi:** Tek bir DocxRichRun öğesini Markdown sözdizimine çevirir.
  * **Parametreler:**
    * `run`: Markdown'a dönüştürülecek `DocxRichRun` nesnesi.

* **`_table_to_markdown(tbl)`**
  * **İşlevi:** DocxRichTable nesnesini grid_span uyumlu GitHub Flavored Markdown tablosuna dönüştürür.
  * **Parametreler:**
    * `tbl`: Markdown'a çevrilecek `DocxRichTable` nesnesi.

* **`docx_rich_to_markdown(doc)`**
  * **İşlevi:** DocxRichDocument nesnesini başlıklar, listeler, tablolar, dipnot/sonnot ve yorumlarla Markdown'a çevirir.
  * **Parametreler:**
    * `doc`: Dönüştürülecek `DocxRichDocument` nesnesi.

* **`export_docx_to_markdown_file(doc, dest_path)`**
  * **İşlevi:** DocxRichDocument içeriğini UTF-8 kodlamalı .md dosyasına kaydeder.
  * **Parametreler:**
    * `doc`: Kaydedilecek `DocxRichDocument` nesnesi.
    * `dest_path`: Yazılacak hedef `.md` dosya yolu.

* **`print_docx_via_word_com(docx_path)`**
  * **İşlevi:** Microsoft Word COM üzerinden belgeyi salt-okunur açarak yerel Yazdır iletişim kutusunu başlatır.
  * **Parametreler:**
    * `docx_path`: Microsoft Word üzerinden yazdırılacak yerel `.docx` dosya yolu.


---

### [ib_docx_export_mixin.py](ib_docx_export_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için biçimli CF_HTML kopyalama, HTML/Markdown dışa aktarma ve yazdırma Mixin'i.

#### `DocxExportMixin` (Sınıf)

DocxViewerDialog için CF_HTML biçimli kopyalama, HTML/MD dışa aktarma ve yazdırma işlemleri sağlar.

  * **`_build_docx_export_controls(self, toolbar)`**
    * **İşlevi:** Üst araç çubuğuna Dışa Aktar ve Yazdır açılır menü düğmesini ekler.
    * **Parametreler:**
      * `toolbar`: Düğmenin yerleştirileceği üst araç çubuğu çerçevesi.

  * **`_open_export_menu(self)`**
    * **İşlevi:** Biçimli kopyala, HTML/Markdown dışa aktarma ve yazdırma seçeneklerini menü olarak açar.

  * **`_bind_docx_export_shortcuts(self)`**
    * **İşlevi:** Biçimli kopyala (Ctrl+Shift+C) ve Yazdır (Ctrl+P) kısayollarını pencereye bağlar.

  * **`_default_export_stem(self)`**
    * **İşlevi:** Dışa aktarma kayıt penceresi için dosya uzantısız güvenli temel adı döndürür.

  * **`copy_rich_html(self, _event)`**
    * **İşlevi:** Seçili alanı veya tüm belgeyi Word/Outlook uyumlu CF_HTML biçiminde panoya kopyalar.
    * **Parametreler:**
      * `_event`: İsteğe bağlı Tkinter klavye/menü olayı.

  * **`export_document_as_html(self, dest_path)`**
    * **İşlevi:** Belgeyi tüm stilleri ve görselleri gömülü tek HTML dosyasına aktarır.
    * **Parametreler:**
      * `dest_path`: Hedef `.html` dosya yolu (`None` ise kaydetme penceresi açılır).

  * **`export_document_as_markdown(self, dest_path, ask_preview)`**
    * **İşlevi:** Belgeyi Markdown (.md) olarak kaydeder; istenirse Markdown Önizleyici'de açar.
    * **Parametreler:**
      * `dest_path`: Hedef `.md` dosya yolu (`None` ise kaydetme penceresi açılır).
      * `ask_preview`: Etkileşimli kayıt sonrası Markdown Önizleyici ile açma sorusu sorulup sorulmayacağı.

  * **`open_markdown_preview(self, md_path)`**
    * **İşlevi:** Kaydedilen .md dosyasını uygulamanın salt-okunur MarkdownViewerDialog penceresinde açar.
    * **Parametreler:**
      * `md_path`: Görüntülenecek `.md` dosyasının yolu.

  * **`print_document(self, _event, mode)`**
    * **İşlevi:** Microsoft Word COM veya tarayıcıda yazdırılabilir A4 HTML üzerinden belgeyi yazdırır.
    * **Parametreler:**
      * `_event`: İsteğe bağlı Tkinter olayı.
      * `mode`: Zorunlu yazdırma kipi (`"word"`, `"browser"` veya `None` ise otomatik seçim).


#### Bağımsız Fonksiyonlar

* **`_build_span_css(tb, tag_set, link_urls, orig_pt_map)`**
  * **İşlevi:** Aktif Tkinter Text etiketlerinden inline CSS stili, sup/sub etiketi ve bağlantı URL'si üretir.
  * **Parametreler:**
    * `tb`: Etiket özellikleri okunacak `tk.Text` bileşeni.
    * `tag_set`: Geçerli karakter üzerinde aktif Tkinter Text etiket adları kümesi.
    * `link_urls`: Köprü etiket adlarını hedef URL'lerle eşleyen sözlük.
    * `orig_pt_map`: Tkinter run etiket adlarını orijinal punto yazı tipi boyutlarına (float) eşleyen ve CSS font-size üretiminde öncelikli kullanılan isteğe bağlı sözlük (varsayılan None).

* **`_tk_selection_to_html_and_plain(text_widget, start_idx, end_idx, link_tag_urls, run_tag_orig_pt)`**
  * **İşlevi:** Tk Text üzerindeki seçili aralığı Word/Outlook uyumlu HTML parçasına ve düz metne dönüştürür.
  * **Parametreler:**
    * `text_widget`: Seçimin alınacağı Tkinter/CTk `Text` bileşeni.
    * `start_idx`: Seçim başlangıç metin konumu.
    * `end_idx`: Seçim bitiş metin konumu.
    * `link_tag_urls`: Köprü etiket-URL eşleme sözlüğü.
    * `run_tag_orig_pt`: Run etiket adlarını orijinal punto boyutlarına (float) eşleyen ve HTML span stil üretiminde _build_span_css fonksiyonuna aktarılan isteğe bağlı sözlük (varsayılan None).


---

### [ib_test_docx_viewer_p4a.py](ib_test_docx_viewer_p4a.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-4A (CF_HTML biçimli kopyala, base64 görselli HTML + @media print, Markdown .md ve yazdırma) testleri.

#### `TestDocxViewerPaket4A` (Sınıf)

Paket-4A biçimli kopyala, HTML/Markdown dışa aktarma ve yazdırma testleri.

  * **`test_docx_to_standalone_html_and_base64_images(self)`**
    * **İşlevi:** Başlık, tablo, üst simge, köprü, yorum, dipnot ve base64 görsel gömülü HTML çıktısını doğrular.

  * **`test_docx_to_markdown_conversion_and_export(self)`**
    * **İşlevi:** Başlık, run biçimleri, grid_span GFM tablosu, dipnot ve yorumların Markdown dönüşümünü doğrular.

  * **`test_viewer_rich_copy_full_and_selection(self)`**
    * **İşlevi:** Tam belge ve seçili aralık için CF_HTML biçimli kopyalamanın HTML ve düz metin ürettiğini doğrular.

  * **`test_viewer_html_md_export_and_print_flows(self)`**
    * **İşlevi:** UI üzerinden HTML, Markdown (.md + önizleme) ve Word COM / Tarayıcı yazdırma akışlarını doğrular.

  * **`test_viewer_selection_rich_copy_preserves_original_font_size_under_zoom(self)`**
    * **İşlevi:** Okuyucu yazı boyutu ve yakınlaştırma artırıldığında bile seçimli `CF_HTML` biçimli kopyalamanın belgedeki orijinal punto boyutunu koruduğunu doğrular.


#### Bağımsız Fonksiyonlar

* **`_make_sample_png()`**
  * **İşlevi:** Testler için bellekte küçük PNG görseli üretir.

* **`_build_p4a_docx(out_path)`**
  * **İşlevi:** Başlık, liste, kalın/italik/üstü çizili/üst-alt simge, köprü, birleşik tablo, görsel ve notlar içeren .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici test `.docx` dosyasının hedef yolu.


---

### [ib_docx_inspector.py](ib_docx_inspector.py)

**Modül Tanımı:** Word (.docx/.docm) belgeleri için OOXML meta verisi, SHA-256, güvenlik ve font denetim motoru.

#### `DocxInspectionReport` (Sınıf)

Belge Özellikleri ve Teknik Denetçi penceresinin tüm OOXML, güvenlik ve font verilerini taşır.

#### Bağımsız Fonksiyonlar

* **`_compute_file_sha256(file_path)`**
  * **İşlevi:** Dosyanın SHA-256 özetini 64 KB parçalar halinde belleği yormadan hesaplar.
  * **Parametreler:**
    * `file_path`: SHA-256 özeti hesaplanacak yerel dosya yolu.

* **`_safe_int(val)`**
  * **İşlevi:** Sayısal XML metnini güvenli biçimde pozitif tam sayıya dönüştürür.
  * **Parametreler:**
    * `val`: Dönüştürülecek XML tam sayı metni.

* **`_format_iso_date(raw)`**
  * **İşlevi:** ISO tarih-saat dizesini okunabilir YYYY-AA-GG SS:DD biçimine kısaltır.
  * **Parametreler:**
    * `raw`: OOXML meta verisinden okunan ISO tarih dizesi.

* **`_parse_ooxml_extended_props(zf, names)`**
  * **İşlevi:** docProps/core.xml ve docProps/app.xml dosyalarından ayrıntılı meta verileri okur.
  * **Parametreler:**
    * `zf`: Açık `zipfile.ZipFile` Word arşivi nesnesi.
    * `names`: Arşiv içindeki üye dosya adları kümesi.

* **`_collect_doc_fonts(doc, zf, names)`**
  * **İşlevi:** Belge run'larından ve OOXML fontTable.xml/styles.xml kaynaklarından benzersiz yazı tipi adlarını toplar.
  * **Parametreler:**
    * `doc`: Run yazı tipleri okunacak `DocxRichDocument` nesnesi.
    * `zf`: Açık `zipfile.ZipFile` arşivi (varsa `fontTable.xml` okunur).
    * `names`: Arşiv üye adları kümesi.

* **`_fallback_text_counts(doc)`**
  * **İşlevi:** app.xml eksikse belge gövdesinden kelime, boşluksuz/boşluklu karakter ve paragraf sayılarını hesaplar.
  * **Parametreler:**
    * `doc`: Metin istatistikleri çıkarılacak `DocxRichDocument` nesnesi.

* **`inspect_docx_file(file_path, doc)`**
  * **İşlevi:** Belirtilen .docx/.docm dosyası için kapsamlı OOXML, SHA-256, güvenlik ve font raporu üretir.
  * **Parametreler:**
    * `file_path`: Denetlenecek `.docx`/`.docm` dosya yolu.
    * `doc`: Varsa önceden ayrıştırılmış `DocxRichDocument` nesnesi.



---

### [ib_docx_inspector_dialog.py](ib_docx_inspector_dialog.py)

**Modül Tanımı:** Word (.docx/.docm) Belgeleri için OOXML Meta Veri, Güvenlik ve Font Eşleştirme Denetçi Penceresi.

#### `DocxInspectorDialog` (Sınıf)

Açık Word belgesinin OOXML meta verilerini, SHA-256 güvenlik özetini ve font eşleştirmesini gösterir.

  * **`__init__(self, parent, file_path, doc)`**
    * **İşlevi:** Belge Özellikleri ve Teknik Denetçi penceresini oluşturur ve verileri doldurur.
    * **Parametreler:**
      * `parent`: Denetçi penceresinin bağlanacağı üst Word okuyucu penceresi.
      * `file_path`: Denetlenen `.docx`/`.docm` dosya yolu.
      * `doc`: Varsa açık `DocxRichDocument` nesnesi.

  * **`_build_kv_rows(self, container, rows)`**
    * **İşlevi:** Verilen (alan_adı, değer) çiftlerini okunaklı kart satırları olarak çizer.
    * **Parametreler:**
      * `container`: Satır kartlarının ekleneceği scrollable çerçeve.
      * `rows`: `(alan_etiketi, değer_metni)` çiftlerinden oluşan liste.

  * **`_copy_sha256(self)`**
    * **İşlevi:** SHA-256 özet değerini panoya kopyalar.

  * **`_build_ui(self)`**
    * **İşlevi:** Üç sekmeli (OOXML Meta, Dosya & Güvenlik, Font Eşleştirme) denetçi arayüzünü oluşturur.


---

### [ib_test_docx_viewer_p4b.py](ib_test_docx_viewer_p4b.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-4B (Track Changes revizyon inceleme modu ve Belge Özellikleri / Teknik Denetçi) testleri.

#### `TestDocxViewerPaket4B` (Sınıf)

Paket-4B Track Changes inceleme modu ve Belge Özellikleri / Teknik Denetçi testleri.

  * **`test_parse_revisions_clean_vs_include_revisions(self)`**
    * **İşlevi:** include_revisions=False temiz son halini, True ise ins/del yazar/tarih bilgilerini korur.

  * **`test_inspector_report_metadata_sha256_security_and_fonts(self)`**
    * **İşlevi:** inspect_docx_file raporunun OOXML, SHA-256, OLE, makro ve font listesini doğru çıkardığını doğrular.

  * **`test_viewer_toggle_revisions_rendering_and_hover(self)`**
    * **İşlevi:** DocxViewerDialog üzerinde Temiz <-> Revizyon geçişini, ins/del stilini ve hover bilgisini doğrular.

  * **`test_inspector_dialog_opens_and_populates_font_table(self)`**
    * **İşlevi:** Belge Özellikleri & Teknik Denetçi penceresinin SHA-256 ve font eşleştirme tablosunu doldurduğunu doğrular.


#### Bağımsız Fonksiyonlar

* **`_build_p4b_docx(out_path)`**
  * **İşlevi:** Track Changes, OOXML core/app meta, yorum, OLE nesnesi, VBA makrosu ve fontTable içeren .docx üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici test `.docx` dosyasının hedef yolu.


---

### [ib_docx_version_mixin.py](ib_docx_version_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için veritabanı tabanlı yedek sürüm geçmişi ve tek tıkla karşılaştırma Mixin'i.

#### `DocxVersionMixin` (Sınıf)

DocxViewerDialog için pencere içi yedek sürüm rozeti ve yan yana/Word COM karşılaştırma sağlar.

  * **`_init_docx_version_state(self)`**
    * **İşlevi:** Sürüm geçmişi listesi ve seçim penceresi durum alanlarını başlatır.

  * **`_build_version_badge_control(self, strip)`**
    * **İşlevi:** Üst meta şeridine veritabanında bulunan yedek sürüm rozeti düğmesini ekler.
    * **Parametreler:**
      * `strip`: Rozet düğmesinin yerleştirileceği üst meta şerit çerçevesi.

  * **`_refresh_backup_versions(self)`**
    * **İşlevi:** Veritabanından güncel yedek sürüm sayısını sorgular ve meta şeritteki rozeti günceller.

  * **`compare_with_backup_version(self, ver_item, use_word_com)`**
    * **İşlevi:** Seçili önceki yedek sürümle dahili yan yana fark penceresini veya MS Word karşılaştırmasını açar.
    * **Parametreler:**
      * `ver_item`: Seçilen yedek sürümün yol ve meta bilgilerini taşıyan sözlük.
      * `use_word_com`: `True` ise Microsoft Word COM karşılaştırması, değilse dahili fark penceresi açılır.

  * **`compare_with_disk_docx(self, other_path, use_word_com)`**
    * **İşlevi:** Diskten seçilen başka bir .docx/.doc dosyasıyla mevcut belgeyi karşılaştırır.
    * **Parametreler:**
      * `other_path`: Karşılaştırılacak dosya yolu (`None` ise kullanıcıya seçim penceresi açılır).
      * `use_word_com`: Microsoft Word COM veya dahili fark penceresi seçim bayrağı.

  * **`open_version_history_picker(self, _event)`**
    * **İşlevi:** Yedek sürümleri listeleyen ve tek tıkla karşılaştırma başlatan pencereyi açar.
    * **Parametreler:**
      * `_event`: Menü veya düğme tıklamasından gelen isteğe bağlı Tkinter olayı.

  * **`_destroy_version_windows(self)`**
    * **İşlevi:** Açık yedek sürüm seçici penceresini güvenli biçimde kapatır.

  * **`compare_two_backup_versions(self, item_a, item_b, use_word_com)`**
    * **İşlevi:** Seçilen iki geçmiş yedek sürümü kronolojik (eski → yeni) sırayla kendi aralarında karşılaştırır.
    * **Parametreler:**
      * `item_a`: Kendi aralarında karşılaştırılacak ilk geçmiş yedek sürüme ait dosya yolu, tarih ve kimlik meta verilerini içeren sözlük.
      * `item_b`: Kendi aralarında karşılaştırılacak ikinci geçmiş yedek sürüme ait dosya yolu, tarih ve kimlik meta verilerini içeren sözlük.
      * `use_word_com`: Karşılaştırmanın dahili VersionDiffPreviewDialog yerine Microsoft Word COM üzerinden açılıp açılmayacağını belirleyen mantıksal bayrak (varsayılan False).


#### Bağımsız Fonksiyonlar

* **`query_docx_backup_versions(db, file_path)`**
  * **İşlevi:** Açık Word belgesinin SQLite veritabanındaki önceki yedek sürümlerini en yeniden eskiye döndürür.
  * **Parametreler:**
    * `db`: `file_versions` ve profil kurallarının okunacağı veritabanı yöneticisi.
    * `file_path`: Geçmişi sorgulanacak açık `.docx` dosya yolu.

* **`build_version_diff_entry(old_path, current_path, meta, right_meta)`**
  * **İşlevi:** VersionDiffPreviewDialog penceresine geçirilecek standart sürüm karşılaştırma kaydı üretir.
  * **Parametreler:**
    * `old_path`: Eski/referans Word dosyasının yolu.
    * `current_path`: Açık güncel Word dosyasının yolu.
    * `meta`: Tarih, boyut ve arşiv nedenini taşıyan isteğe bağlı sürüm sözlüğü.
    * `right_meta`: Sağ panelde gösterilecek yeni yedek sürüme ait tarih meta verilerini (backup_at/file_modified_at) sağlayarak özel panel başlıkları ve arşivlenme satırı ekleyen isteğe bağlı sözlük (varsayılan None).

* **`_sort_versions_chronologically(item_a, item_b)`**
  * **İşlevi:** İki yedek sürüm kaydını tarih ve kimliğe göre (eski, yeni) sırasına dizer.
  * **Parametreler:**
    * `item_a`: Kronolojik sıralamada backup_at/file_modified_at tarihi ve version_id değeri üzerinden karşılaştırılacak ilk yedek sürüm kaydı sözlüğü.
    * `item_b`: Kronolojik sıralamada backup_at/file_modified_at tarihi ve version_id değeri üzerinden karşılaştırılacak ikinci yedek sürüm kaydı sözlüğü.


---

### [ib_docx_menu_mixin.py](ib_docx_menu_mixin.py)

**Modül Tanımı:** Word (.docx) okuyucu için 7 başlıklı düzenli üst menü çubuğu (Dosya | Düzen | Görünüm | Git | Araçlar | Dışa Aktar | Yardım) Mixin'i.

#### `DocxMenuMixin` (Sınıf)

DocxViewerDialog için MarkdownViewerDialog deseninde düzenli üst menü çubuğu kurar.

  * **`_select_all_doc_text(self, _event)`**
    * **İşlevi:** Belge metin alanındaki tüm içeriği seçer.
    * **Parametreler:**
      * `_event`: Menü/klavye çağrısından gelen isteğe bağlı Tkinter olayı.

  * **`_copy_selected_doc_text(self, _event)`**
    * **İşlevi:** Seçili metni (yoksa tüm belgeyi) düz metin olarak panoya kopyalar.
    * **Parametreler:**
      * `_event`: Menü/klavye çağrısından gelen isteğe bağlı Tkinter olayı.

  * **`_build_docx_menubar(self)`**
    * **İşlevi:** 7 düzenli üst menüyü oluşturur ve pencereye bağlar.


---

### [ib_test_docx_viewer_p5a.py](ib_test_docx_viewer_p5a.py)

**Modül Tanımı:** Word (.docx) Okuyucu Paket-5A (yedek sürüm geçmişi, karşılaştırma, 7 başlıklı üst menü ve sade araç çubuğu) testleri.

#### `_FakeVersionDb` (Sınıf)

Sürüm geçmişi sorguları için geçici SQLite veritabanı sarmalayıcısı.

  * **`__init__(self, db_path, profiles)`**
    * **İşlevi:** Test veritabanı dosyasını ve örnek `file_versions` şemasını oluşturur.
    * **Parametreler:**
      * `db_path`: Oluşturulacak geçici SQLite veritabanı yolu.
      * `profiles`: Profil ve kural eşleme sözlükleri listesi.

  * **`get_connection(self)`**
    * **İşlevi:** Geçici SQLite veritabanına satır erişimli bağlantı bağlamı açar.

  * **`get_all_profiles(self)`**
    * **İşlevi:** Sahte profil ve kural listesini döndürür.

  * **`get_setting(self, key, default)`**
    * **İşlevi:** Bellekte tutulan ayar değerini döndürür.
    * **Parametreler:**
      * `key`: Okunacak ayar anahtarı.
      * `default`: Anahtar bulunamadığında döndürülecek varsayılan değer.

  * **`set_setting(self, key, val)`**
    * **İşlevi:** Ayar değerini bellek sözlüğüne kaydeder.
    * **Parametreler:**
      * `key`: Kaydedilecek ayar anahtarı.
      * `val`: Saklanacak metin değeri.

#### `TestDocxViewerPaket5A` (Sınıf)

Paket-5A sürüm geçmişi, karşılaştırma, üst menü çubuğu ve sade araç çubuğu testleri.

  * **`test_query_docx_backup_versions_and_diff_entry(self)`**
    * **İşlevi:** file_versions sorgusunun önceki sürümleri en yeniden eskiye döndürdüğünü ve self-match elediğini doğrular.

  * **`test_viewer_version_badge_and_comparison_dispatch(self)`**
    * **İşlevi:** Meta şeritte yedek sürüm rozetini, seçici penceresini ve dahili / MS Word karşılaştırmasını doğrular.

  * **`test_docx_menubar_structure_and_exclusions(self)`**
    * **İşlevi:** 7 düzenli üst menüyü ve kullanıcı kararıyla hariç tutulan öğelerin yokluğunu doğrular.

  * **`test_simplified_toolbar_preserves_controls(self)`**
    * **İşlevi:** Sadeleştirilmiş araç çubuğunda tüm düğme özniteliklerinin kompakt genişlikle korunduğunu doğrular.

  * **`test_compare_two_past_backup_versions_internal_and_word_com(self)`**
    * **İşlevi:** Sürüm seçicide iki geçmiş yedek sürüm seçildiğinde kronolojik sırayla hem dahili fark penceresinde hem Word COM üzerinden karşılaştırıldığını doğrular.

  * **`test_viewer_remembers_sidebar_width_in_db(self)`**
    * **İşlevi:** Word okuyucunun sol kenar çubuğu genişliğini ayarlardan yüklediğini, sürükleme (`sash`) bırakıldığında veritabanına kaydettiğini ve sonraki açılışta hatırladığını doğrular.



#### Bağımsız Fonksiyonlar

* **`_write_minimal_docx(out_path, text)`**
  * **İşlevi:** Testler için en az boyutlu geçerli .docx dosyası üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.
    * `text`: Belge gövdesine yazılacak örnek metin.

* **`_seed_versions(db, src_root, tgt_root, ver1, ver2, live_doc)`**
  * **İşlevi:** Örnek iki yedek sürüm ve bir kendisiyle çakışan satırı veritabanına ekler.
  * **Parametreler:**
    * `db`: Kayıtların ekleneceği `_FakeVersionDb` örneği.
    * `src_root`: Örnek kaynak kök klasörü.
    * `tgt_root`: Örnek yedek hedef kök klasörü.
    * `ver1`: Birinci eski yedek sürüm dosya yolu.
    * `ver2`: İkinci eski yedek sürüm dosya yolu.
    * `live_doc`: Kendisiyle çakışma filtresini test eden canlı dosya yolu.

* **`_collect_menu_labels(menu)`**
  * **İşlevi:** Tkinter Menu altındaki tüm komut/altmenü etiketlerini düz liste olarak toplar.
  * **Parametreler:**
    * `menu`: Etiketleri okunacak Tkinter `Menu` nesnesi.


---

### [ib_test_docx_viewer_fixes.py](ib_test_docx_viewer_fixes.py)

**Modül Tanımı:** Word (.docx) Okuyucu 4 hata düzeltmesi (TOC Scroll-Spy kilidi, pencere geometrisi eşitleme, tablo ve görsel hizalama) için izole regresyon testleri.

#### `TestDocxViewerFixes` (Sınıf)

Word Viewer için bildirilen 4 hata düzeltmesinin kalıcı regresyon testleri.

  * **`test_toc_click_selection_stays_on_clicked_heading(self)`**
    * **İşlevi:** Başlıklar ağacında tıklama sonrası Scroll-Spy seçiminin üst başlığa sıçramadığını doğrular.

  * **`test_docx_viewer_syncs_geometry_to_parent_window(self)`**
    * **İşlevi:** Word Viewer penceresinin konum ve boyutunun ana pencereye eşitlendiğini doğrular.

  * **`test_multicolumn_table_cell_text_and_image_alignment(self)`**
    * **İşlevi:** Çok sütunlu tabloda orta/sağ hizalı metin ve görsel hücrelerinin hizalı tab durakları aldığını doğrular.

  * **`test_body_inline_and_anchored_image_alignment(self)`**
    * **İşlevi:** Belge içi ortalı/sağa dayalı (w:jc ve wp:anchor) görsellerin doğru justify etiketiyle çizildiğini doğrular.

  * **`test_centered_table_aligns_grid_frame_center(self)`**
    * **İşlevi:** `<w:jc w:val="center"/>` ve `<w:tblGrid>` içeren çok sütunlu tablonun Word okuyucuda ortalanarak çizildiğini doğrular.

  * **`test_grid_cell_image_height_not_clipped_after_sync(self)`**
    * **İşlevi:** Görsel tablo hücresindeki resmin `sync_visual_table_grids` çağrısı sonrasında 1 satıra sıkışıp yüksekliğinin kesilmediğini doğrular.

  * **`test_single_column_table_preserves_leading_and_trailing_empty_paragraphs(self)`**
    * **İşlevi:** Tek sütunlu kutu tablosunun başındaki ve sonundaki boş paragrafların (üst/alt boşluk) ayrıştırma ve çizim sırasında korunduğunu doğrular.

  * **`test_floating_wrap_none_image_renders_as_overlay_without_pushing_text(self)`**
    * **İşlevi:** `<wp:wrapNone/>` yüzen görselin metin akışını itmeden floating overlay olarak yerleştiğini, sağ tık menüsünü ve çift tıkla tam boyut açılışını desteklediğini doğrular.

  * **`test_a4_mode_zoom_scales_paper_width_and_margins(self)`**
    * **İşlevi:** A4 modunda yakınlaştırma değiştiğinde kağıt genişliği ve iç kenar boşluklarının orantılı ölçeklendiğini ve akışkan modda tam genişliğe döndüğünü doğrular.


#### Bağımsız Fonksiyonlar

* **`_make_png_bytes(width, height)`**
  * **İşlevi:** Bellekte örnek PNG baytları üretir.
  * **Parametreler:**
    * `width`: Üretilecek örnek PNG görselinin piksel genişliği.
    * `height`: Üretilecek örnek PNG görselinin piksel yüksekliği.

* **`_write_minimal_docx(out_path, body_xml, with_media)`**
  * **İşlevi:** Testler için geçici dizinde izole .docx dosyası oluşturur.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.
    * `body_xml`: Belge `<w:body>` içine yazılacak ham OOXML içeriği.
    * `with_media`: Örnek PNG medya dosyasının ve ilişki kaydının eklenip eklenmeyeceği.

* **`_inline_drawing_xml(rid, cx, cy)`**
  * **İşlevi:** Test belgesi için inline görsel XML düğümü üretir.
  * **Parametreler:**
    * `rid`: Görsel ilişki kimliği (`rId`).
    * `cx`: EMU biriminden görsel genişliği.
    * `cy`: EMU biriminden görsel yüksekliği.


---

### [ib_docx_rich_models.py](ib_docx_rich_models.py)

**Modül Tanımı:** Zengin biçimli Word (.docx) ayrıştırıcı veri modelleri.

#### `DocxRichRun` (Sınıf)

Paragraf içindeki tek bir metin veya satır içi görsel parçasının biçim, görsel hizalama, sayfa kırılımı ve içerik bilgisini taşır.

#### `DocxRichParagraph` (Sınıf)

Biçimli metin parçaları, arka plan dolgusu, alt kenar çizgisi, liste öneki, başlık düzeyi ve sayfa kırılım bayraklarını içeren paragraf.

#### `DocxRichCell` (Sınıf)

Tablo hücresi içindeki tüm paragrafları, iç içe blokları, arka plan rengini ve yön bazlı kenarlık renklerini taşır.

#### `DocxRichTable` (Sınıf)

Gerçek çok-paragraflı hücreleri, başlık satırı bayrağını ve yön bazlı tablo kenarlık/arka plan bilgisini taşıyan tablo nesnesi.

#### `DocxRichAuxItem` (Sınıf)

Üstbilgi, altbilgi, dipnot veya yorum bölümünden çözümlenmiş zengin paragrafları taşır.

#### `DocxRichDocument` (Sınıf)

Zengin OOXML ayrıştırma sonucunda elde edilen belge öğeleri, görseller ve meta veriyi tutar.







---

### [ib_docx_pagination.py](ib_docx_pagination.py)

**Modül Tanımı:** Word (.docx) okuyucu için gerçek A4 yüksekliği, hibrit kırılım ve tablo içi bölme destekli sayfalama motoru.

#### Bağımsız Fonksiyonlar

* **`_paragraph_break_flags(para)`**
  * **İşlevi:** Paragraftaki işlenmiş sayfa sonu, açık sayfa sonu ve bölüm sonu bayraklarını (rendered, manual, after) döndürür.
  * **Parametreler:**
    * `para`: Sayfa kırılımı bayrakları incelenecek `DocxRichParagraph` nesnesi.

* **`_estimate_para_height_px(para, avail_w_px, page_h_px)`**
  * **İşlevi:** Paragrafın yazı tipi boyutu, satır kaydırması, boşlukları ve görsellerine göre tahmini piksel yüksekliğini hesaplar.
  * **Parametreler:**
    * `para`: Yüksekliği tahmin edilecek `DocxRichParagraph` nesnesi.
    * `avail_w_px`: Paragrafın yerleştirileceği kullanılabilir piksel genişliği.
    * `page_h_px`: Tek sayfanın yazdırılabilir piksel yüksekliği.

* **`_flatten_pagination_units(elements, page_w_px, page_h_px)`**
  * **İşlevi:** Belge öğelerini ve çok satırlı/paragraflı tabloları sayfa kırılımına uygun ince birimlere böler.
  * **Parametreler:**
    * `elements`: Belge gövdesindeki paragraf ve tablo öğelerinin listesi.
    * `page_w_px`: Sayfanın yazdırılabilir piksel genişliği.
    * `page_h_px`: Sayfanın yazdırılabilir piksel yüksekliği.

* **`plan_docx_pagination(elements, meta_pages, page_w_px, page_h_px)`**
  * **İşlevi:** Belge için tam XML veya hibrit/tahmini sayfa geçiş planını ('mode', 'planned_breaks', 'est_total') üretir.
  * **Parametreler:**
    * `elements`: Belge gövdesindeki öğe listesi.
    * `meta_pages`: `docProps/app.xml` içinden okunan sayfa sayısı (yoksa 0).
    * `page_w_px`: Sayfanın yazdırılabilir piksel genişliği.
    * `page_h_px`: Sayfanın yazdırılabilir piksel yüksekliği.

* **`reset_docx_page_state(tb, page_state, elements, meta_pages, compact, page_w_px, page_h_px)`**
  * **İşlevi:** Belge çizimi başında sayfa işaret haritasını sıfırlar ve yeni sayfalama planını oluşturur.
  * **Parametreler:**
    * `tb`: Belgenin çizildiği Tkinter `Text` bileşeni.
    * `page_state`: Sayfalama durum sözlüğü (`marks`, `num`, `mode`, `planned_breaks`).
    * `elements`: Belge gövdesi öğe listesi.
    * `meta_pages`: Meta verideki sayfa sayısı.
    * `compact`: Küçük önizleme modu aktifse `True` (sayfa ayıracı eklenmez).
    * `page_w_px`: Sayfanın yazdırılabilir piksel genişliği.
    * `page_h_px`: Sayfanın yazdırılabilir piksel yüksekliği.

* **`_insert_page_banner(tb, page_state, p_num, estimated)`**
  * **İşlevi:** Metin bileşenine tekil sayfa numarası ayırıcısını ve atlama işaretini ekler.
  * **Parametreler:**
    * `tb`: Hedef Tkinter `Text` bileşeni.
    * `page_state`: Sayfalama durum sözlüğü.
    * `p_num`: Eklenecek sayfa numarası.
    * `estimated`: Tahmini sayfa ayıracı etiketi (`~Sayfa N / M`) kullanılıp kullanılmayacağı.

* **`maybe_emit_unit_page_break(tb, page_state, unit_key, compact)`**
  * **İşlevi:** Planlı modda veya tam moddaki atlanmış aralık (gap-fill) katmanında sayfa ayırıcısını ekler.
  * **Parametreler:**
    * `tb`: Hedef Tkinter `Text` bileşeni.
    * `page_state`: Sayfalama durum sözlüğü.
    * `unit_key`: `(tür, öğe_indeksi, satır_indeksi, paragraf_indeksi)` birim anahtarı.
    * `compact`: Küçük önizleme modu bayrağı.

* **`maybe_emit_estimated_page_break(tb, page_state, elem_idx, compact)`**
  * **İşlevi:** Üst düzey paragraf öğesi için planlı mod sayfa ayırıcısı ekler.
  * **Parametreler:**
    * `tb`: Hedef Tkinter `Text` bileşeni.
    * `page_state`: Sayfalama durum sözlüğü.
    * `elem_idx`: Belge öğesinin 0-tabanlı sıra numarası.
    * `compact`: Küçük önizleme modu bayrağı.

* **`emit_docx_page_break(tb, page_state, compact)`**
  * **İşlevi:** Tam modda ardışık tekrarı önleyerek görsel sayfa numarası ayırıcısı (Sayfa N) ekler.
  * **Parametreler:**
    * `tb`: Hedef Tkinter `Text` bileşeni.
    * `page_state`: Sayfalama durum sözlüğü.
    * `compact`: Küçük önizleme modu bayrağı.

* **`_append_table_units(tbl, elem_idx, units, safe_w, safe_h, prefix)`**
  * **İşlevi:** Tek sütunlu, çok sütunlu ve iç içe tabloları özyinelemeli olarak sayfa kırılımı birimlerine ekler.
  * **Parametreler:**
    * `tbl`: Birimlere ayrılacak `DocxRichTable` nesnesi.
    * `elem_idx`: Üst düzey belge öğesinin 0-tabanlı sıra numarası.
    * `units`: Üretilen sayfalama birimlerinin ekleneceği hedef liste.
    * `safe_w`: Kullanılabilir yazdırılabilir sayfa genişliği (piksel).
    * `safe_h`: Kullanılabilir yazdırılabilir sayfa yüksekliği (piksel).
    * `prefix`: İç içe tablo birim anahtarları için benzersiz önek.

* **`_is_empty_para(para)`**
  * **İşlevi:** Paragrafın metin ve görsel içermeyen boş bir satır olup olmadığını döndürür.
  * **Parametreler:**
    * `para`: Düz metin (plain_text) ve run öğelerindeki metin/görsel varlığı denetlenerek boş satır olup olmadığı belirlenen paragraf nesnesi.

* **`_plan_exact_with_gap_fills(units, safe_page_h, meta_pages)`**
  * **İşlevi:** Tam XML modunu koruyarak yalnızca aşırı uzun atlanmış aralıklara tahmini kırılım (gap_breaks) ekler.
  * **Parametreler:**
    * `units`: Her biri key, h_px, kırılım bayrakları ve is_empty alanlarını barındıran düzleştirilmiş sayfalama birim sözlüklerinin listesi.
    * `safe_page_h`: Aşırı uzun kırılımsız aralıkların (gap) tespitinde referans sayfa yüksekliği eşiği olarak kullanılan piksel cinsinden ondalıklı yükseklik değeri.
    * `meta_pages`: Tahmini toplam sayfa sayısı (est_total) hesaplanırken alt sınır olarak değerlendirilen belge meta veri sayfa sayısı (varsayılan 0).

* **`resolve_current_and_total_pages(doc_text, renderer, doc)`**
  * **İşlevi:** Görünür satıra ve belge sayfa işaretlerine göre (mevcut_sayfa, toplam_sayfa) ikilisini döndürür.
  * **Parametreler:**
    * `doc_text`: Görünür satır konumunu (index) ve dikey kaydırma oranını (yview) okumak için kullanılan Tkinter metin bileşeni (None olabilir).
    * `renderer`: Sayfa işaret haritasını (page_marks) ve tahmini toplam sayfa bilgisini (_page_state) sağlayan isteğe bağlı belge çizici nesnesi (varsayılan None).
    * `doc`: Toplam sayfa hesabında belge üst verisindeki sayfa sayısını (metadata.pages) sağlamak için kullanılan isteğe bağlı belge modeli (varsayılan None).


---

### [ib_test_docx_pagination.py](ib_test_docx_pagination.py)

**Modül Tanımı:** Word (.docx) Okuyucu sayfalama motoru (tablo içi bölme, A4 tahmini, hibrit kırılım ve sectPr) regresyon testleri.

#### `TestDocxPagination` (Sınıf)

Word Okuyucu sayfa tahmini ve sayfa geçiş ayırıcılarının regresyon testleri.

  * **`test_no_consecutive_estimated_page_breaks_after_tall_table(self)`**
    * **İşlevi:** Çok paragraflı 1 sütunlu kutu tablosu sonrası arka arkaya boş sayfa ayırıcılarının yığılmadığını doğrular.

  * **`test_long_doc_with_missing_or_one_meta_pages_still_estimates_a4_pages(self)`**
    * **İşlevi:** app.xml <Pages>1</Pages> içeren uzun belgede ve diskten yenilemede A4 tahmininin çalıştığını doğrular.

  * **`test_hybrid_mode_single_late_break_in_long_doc_not_labeled_page_2(self)`**
    * **İşlevi:** Uzun belgenin sonuna yakın tek bir açık kırılımın Sayfa 2 diye etiketlenmediğini doğrular.

  * **`test_exact_breaks_inside_tables_and_section_breaks_preserved(self)`**
    * **İşlevi:** Tek/çok sütunlu tablo içindeki lastRenderedPageBreak ve paragraf sectPr kırılımlarının korunduğunu doğrular.

  * **`test_short_single_page_doc_emits_no_spurious_breaks(self)`**
    * **İşlevi:** Gerçek tek sayfalık kısa belgede hiç sayfa ayıracı üretilmediğini doğrular.

  * **`test_gap_fill_inserts_estimated_break_on_empty_para_when_word_omits_last_rendered_break(self)`**
    * **İşlevi:** Word'ün boş paragrafa `lastRenderedPageBreak` yazmadığı aralıkta araya tahmini sayfa kırılımı eklendiğini ve paragraf ortası XML kırılımlarının korunduğunu doğrular.


#### Bağımsız Fonksiyonlar

* **`_write_paginated_docx(out_path, body_xml, pages_meta)`**
  * **İşlevi:** Testler için isteğe bağlı docProps/app.xml <Pages> değeriyle izole .docx dosyası üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.
    * `body_xml`: Belge `<w:body>` içine yazılacak ham OOXML içeriği.
    * `pages_meta`: `docProps/app.xml` içine yazılacak sayfa sayısı (`0` ise yazılmaz).


---

### [ib_docx_rich_table_mixin.py](ib_docx_rich_table_mixin.py)

**Modül Tanımı:** DOCX zengin okuyucu için tek sütunlu kutu, çok sütunlu grid ve iç içe tablo çizim Mixin'i.

#### `DocxRichTableMixin` (Sınıf)

DocxRichRenderer için tek sütunlu, çok sütunlu ve iç içe tablo çizimi sağlar.

  * **`_render_table(self, tbl, elem_idx, nest_depth, extra_pad, unit_prefix)`**
    * **İşlevi:** Tabloyu tek sütunlu renkli kutu, çok sütunlu düzenli grid veya iç içe tablo olarak çizer.
    * **Parametreler:**
      * `tbl`: Çizilecek `DocxRichTable` nesnesi.
      * `elem_idx`: Üst düzey belge öğesi sıra numarası.
      * `nest_depth`: İç içe tablo çizim derinliği (0 = dış tablo).
      * `extra_pad`: İç içe girinti için ilave sol/sağ boşluk (piksel).
      * `unit_prefix`: Sayfalama planı birim anahtarları için tablo öneki.

  * **`_emit_multicolumn_row(self, tbl, row_cells, r_idx, col_widths, base_left, box_pad, pal, shadow)`**
    * **İşlevi:** Çok sütunlu tablonun tek bir satırını (veya elided arama gölgesini) Text üzerine yazar.
    * **Parametreler:**
      * `tbl`: Satırı çizilen `DocxRichTable` nesnesi.
      * `row_cells`: Satır içindeki `DocxRichCell` listesi.
      * `r_idx`: 0-tabanlı satır sıra numarası.
      * `col_widths`: Piksel cinsinden sütun genişlikleri listesi.
      * `base_left`: Satırın soldan başlangıç girintisi (piksel).
      * `box_pad`: İçerik kenar boşluğu (piksel).
      * `pal`: Aktif okuma teması renk sözlüğü.
      * `shadow`: `True` ise satır `docx_tbl_shadow` (`elide=True`) arama gölgesi olarak eklenir.


#### Bağımsız Fonksiyonlar

* **`_flatten_nested_table_inline_text(tbl)`**
  * **İşlevi:** Çok sütunlu tablo hücresi içindeki alt tabloyu tek satırlık okunabilir özet metne düzleştirir.
  * **Parametreler:**
    * `tbl`: Düz metne dönüştürülecek iç içe `DocxRichTable` nesnesi.


---

### [ib_test_docx_nested_tables.py](ib_test_docx_nested_tables.py)

**Modül Tanımı:** Word (.docx) Okuyucu iç içe tablo (tablo içinde tablo) ayrıştırma, çizim, sayfalama ve dışa aktarım testleri.

#### `TestDocxNestedTables` (Sınıf)

Tablo içinde tablo yapılarının görünürlük, sayfalama ve etkileşim testleri.

  * **`test_nested_multicolumn_table_inside_single_column_box_rendered_and_searchable(self)`**
    * **İşlevi:** Tek sütunlu kutu içindeki 3 sütunlu iç tablonun çizildiğini, arandığını ve yan panelde listelendiğini doğrular.

  * **`test_nested_table_pagination_height_and_mid_table_page_break(self)`**
    * **İşlevi:** İç tablo satırlarının sayfa yüksekliği hesabına katıldığını ve iç tablo içi sayfa kırılımının korunduğunu doğrular.

  * **`test_nested_table_inside_multicolumn_cell_not_dropped(self)`**
    * **İşlevi:** Çok sütunlu bir tablo hücresinin içindeki alt tablonun metninin kaybolmadığını doğrular.


#### Bağımsız Fonksiyonlar

* **`_write_nested_docx(out_path, body_xml, pages_meta)`**
  * **İşlevi:** Testler için geçici dizinde iç içe tablolu izole .docx dosyası üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.
    * `body_xml`: Belge `<w:body>` içine yazılacak ham OOXML içeriği.
    * `pages_meta`: `docProps/app.xml` içine yazılacak sayfa sayısı (`0` ise yazılmaz).


---

### [ib_docx_table_styles.py](ib_docx_table_styles.py)

**Modül Tanımı:** OOXML Word tablo stilleri (<w:tblStylePr> ve <w:tblLook>) koşullu biçim çözümleyicisi.

#### Bağımsız Fonksiyonlar

* **`extract_tbl_style_conditionals(style_elem, theme_colors, theme_fonts, extract_shd_fn, extract_rpr_fn, extract_borders_fn)`**
  * **İşlevi:** <w:style w:type='table'> düğümünden taban gölgelemeyi ve <w:tblStylePr> koşullu stil haritasını çıkarır.
  * **Parametreler:**
    * `style_elem`: İncelenecek `<w:style>` XML öğesi.
    * `theme_colors`: Tema renklerini çözmek için kullanılan renk haritası sözlüğü.
    * `theme_fonts`: Tema yazı tiplerini çözmek için kullanılan font sözlüğü.
    * `extract_shd_fn`: `<w:shd>` öğesinden hex renk çıkaran yardımcı fonksiyon.
    * `extract_rpr_fn`: `<w:rPr>` öğesinden biçim sözlüğü çıkaran yardımcı fonksiyon.
    * `extract_borders_fn`: Kenarlık düğümünden kenarlık haritası çıkaran yardımcı fonksiyon.

* **`parse_tbl_look(tbl_look_elem)`**
  * **İşlevi:** <w:tblLook> özniteliklerinden veya bit maskesinden aktif tablo görünüm bayraklarını çözer.
  * **Parametreler:**
    * `tbl_look_elem`: `<w:tblLook>` XML öğesi (`None` ise varsayılan bayraklar döner).

* **`resolve_table_cell_conditional_style(style_info, tbl_look, r_idx, c_idx, row_count, col_count)`**
  * **İşlevi:** OOXML öncelik sırasıyla bir tablo hücresi için etkin arka plan, yazı biçimi ve kenarlıkları birleştirir.
  * **Parametreler:**
    * `style_info`: Çözümlenmiş tablo stili sözlüğü (`tbl_shd`, `tbl_conds`).
    * `tbl_look`: `parse_tbl_look` tarafından üretilen görünüm bayrakları sözlüğü.
    * `r_idx`: Hücrenin 0-tabanlı satır indeksi.
    * `c_idx`: Hücrenin 0-tabanlı sütun indeksi.
    * `row_count`: Tablodaki toplam satır sayısı.
    * `col_count`: Satırdaki toplam sütun sayısı.

* **`extract_table_align_and_grid(tbl_elem)`**
  * **İşlevi:** <w:tbl> içinden tablo hizalamasını ('left'/'center'/'right') ve <w:tblGrid> sütun genişliklerini (dxa) çıkarır.
  * **Parametreler:**
    * `tbl_elem`: Hizalama (<w:jc>) ve sütun genişliklerinin (<w:tblGrid>/<w:gridCol>) okunacağı OOXML <w:tbl> düğümü (None ise varsayılan değerler döner).


---

### [ib_docx_table_grid.py](ib_docx_table_grid.py)

**Modül Tanımı:** Word (.docx) okuyucu için gerçek çok satırlı, renkli ve kenarlıklı görsel tablo ızgarası (tk.Frame) oluşturucu.

#### Bağımsız Fonksiyonlar

* **`_resolve_cell_info_at(widget, x_root, y_root, entry)`**
  * **İşlevi:** Verilen ekran koordinatındaki hücre bilgisini aynı tablo dilimi içindeyse döndürür.
  * **Parametreler:**
    * `widget`: Koordinat çözümlemesi (`winfo_containing`) için kullanılan kaynak Tkinter bileşeni.
    * `x_root`: Fare imlecinin ekran tabanlı yatay piksel koordinatı.
    * `y_root`: Fare imlecinin ekran tabanlı dikey piksel koordinatı.
    * `entry`: Aynı tablo eşleşmesini doğrulamak için kullanılan referans görsel tablo dilimi sözlüğü.

* **`_bind_grid_interactions(widget, tb, owner, table_index, cell_info, grid_entry)`**
  * **İşlevi:** Tablo hücresi widget'larına belge kaydırma, Zoom, sağ tık ve çoklu hücre seçimini bağlar.
  * **Parametreler:**
    * `widget`: Etkileşim bağlanacak hücre widget'ı (`tk.Frame`, `tk.Label` veya `tk.Text`).
    * `tb`: Ana belge `tk.Text` bileşeni.
    * `owner`: Yakınlaştırma, sağ tık menüsü ve çoklu hücre seçimini yöneten pencere nesnesi.
    * `table_index`: Belge içi 1-tabanlı tablo sıra numarası.
    * `cell_info`: Çoklu hücre seçimi ve kopyalama için bağlanan hücrenin satır/sütun meta veri sözlüğü (varsayılan `None`).
    * `grid_entry`: Hücrenin ait olduğu görsel tablo dilimi kayıt sözlüğü (varsayılan `None`).

* **`_compute_cell_text_height(cell_tb, fallback_lines)`**
  * **İşlevi:** Hücre içi tk.Text bileşeninin güncel sütun genişliğinde sarılmış gerçek satır sayısını döndürür.
  * **Parametreler:**
    * `cell_tb`: Yüksekliği ölçülecek hücre içi `tk.Text` bileşeni.
    * `fallback_lines`: Ölçüm yapılamadığında kullanılacak varsayılan satır sayısı.

* **`_resolve_cell_run_font(renderer, run, default_bold)`**
  * **İşlevi:** Hücre içi run için aktif zoom ölçekli Tkinter yazı tipi demetini oluşturur.
  * **Parametreler:**
    * `renderer`: Aktif `DocxRichRenderer` örneği.
    * `run`: Biçimi çözülecek `DocxRichRun` nesnesi.
    * `default_bold`: Başlık satırı için varsayılan kalın yazı tipi bayrağı.

* **`_is_simple_text_cell(cell_blocks)`**
  * **İşlevi:** Hücrenin tek paragraflı, görselsiz, köprüsüz ve tek biçimli sade metin hücresi olup olmadığını döndürür.
  * **Parametreler:**
    * `cell_blocks`: Hücre içindeki `DocxRichParagraph` / `DocxRichTable` blok listesi.

* **`_insert_grid_cell_image(renderer, cell_tb, media_path, target_w, max_box_w)`**
  * **İşlevi:** Görsel tablo hücresinin içine orantılı küçültülmüş gömülü görsel yerleştirir ve yüksekliğini (px) döndürür.
  * **Parametreler:**
    * `renderer`: `photo_refs` ve `docx_path` bilgisini taşıyan `DocxRichRenderer` örneği.
    * `cell_tb`: Görselin yerleştirileceği hücre içi `tk.Text` bileşeni.
    * `media_path`: `.docx` arşivi içindeki görsel dosya yolu.
    * `target_w`: Belgeden okunan hedef piksel genişliği.
    * `max_box_w`: Hücre içi izin verilen maksimum görsel genişliği (piksel).

* **`_populate_rich_cell_text(renderer, cell_tb, cell_blocks, eff_bg, pal, cell_w, is_hdr)`**
  * **İşlevi:** Zengin çoklu-run/paragraflı veya görselli hücreyi salt-okunur iç tk.Text içine yazar ve tahmini satır döndürür.
  * **Parametreler:**
    * `renderer`: Aktif `DocxRichRenderer` örneği.
    * `cell_tb`: Hedef hücre içi `tk.Text` bileşeni.
    * `cell_blocks`: Hücre içindeki blokların listesi.
    * `eff_bg`: Aktif tema için uyarlanmış hücre arka plan rengi.
    * `pal`: Aktif okuma teması renk sözlüğü.
    * `cell_w`: Hücrenin tahmini piksel genişliği.
    * `is_hdr`: Başlık satırı kalın yazı tipi bayrağı.

* **`build_visual_table_chunk(renderer, tbl, row_indices, col_widths, avail_w, rule_pad, pal, suppress_top_border)`**
  * **İşlevi:** Çok sütunlu tablonun belirtilen satır dilimini gerçek sütunlu, renkli ve kenarlıklı tk.Frame ızgarası olarak oluşturur.
  * **Parametreler:**
    * `renderer`: Aktif `DocxRichRenderer` örneği.
    * `tbl`: Çizilecek `DocxRichTable` nesnesi.
    * `row_indices`: Bu parçada yer alacak 0-tabanlı satır indeksleri listesi.
    * `col_widths`: Piksel cinsinden sütun genişlikleri listesi.
    * `avail_w`: Tablonun kullanılabilir toplam piksel genişliği.
    * `rule_pad`: Soldan/sağdan dış girinti boşluğu (piksel).
    * `pal`: Aktif okuma teması renk sözlüğü.
    * `suppress_top_border`: Tekdüze kenarlıklı tablo diliminin ilk satırındaki üst kenarlık boşluğunun (pady) bastırılıp bastırılmayacağını belirleyen mantıksal bayrak (varsayılan False).

* **`sync_visual_table_grids(grid_entries, base_w)`**
  * **İşlevi:** Pencere/A4 genişliği değiştiğinde gömülü tablo ızgaralarının genişlik, wraplength ve satır yüksekliğini günceller.
  * **Parametreler:**
    * `grid_entries`: Takip edilen görsel ızgara kayıtları listesi.
    * `base_w`: Belge alanının güncel piksel genişliği.

* **`highlight_visual_table_search(grid_entries, query, case_sensitive, whole_word, use_regex, turkish_insensitive, match_bg, match_fg)`**
  * **İşlevi:** Görsel tablo ızgarası hücreleri içindeki arama eşleşmelerini vurgular veya vurguları temizler.
  * **Parametreler:**
    * `grid_entries`: Takip edilen görsel ızgara kayıtları listesi.
    * `query`: Aranacak metin veya Regex deseni.
    * `case_sensitive`: Büyük/küçük harf duyarlılığı bayrağı.
    * `whole_word`: Tam kelime eşleştirme bayrağı.
    * `use_regex`: Düzenli ifade (Regex) modu bayrağı.
    * `turkish_insensitive`: Türkçe İ/ı ve aksan duyarsız arama bayrağı.
    * `match_bg`: Eşleşme arka plan rengi.
    * `match_fg`: Eşleşme yazı rengi.

* **`clear_table_cell_selection(owner)`**
  * **İşlevi:** Görsel tablodaki aktif çoklu hücre seçim vurgusunu temizler.
  * **Parametreler:**
    * `owner`: Aktif tablo seçim durumu (_active_table_selection) temizlenecek ve varsa yer imi vurguları yeniden uygulanacak belge görüntüleyici sahip nesnesi.

* **`apply_table_cell_selection(owner, entry, r1, c1, r2, c2)`**
  * **İşlevi:** Belirtilen satır ve sütun aralığındaki hücreleri vurgular ve TSV metnini döndürür.
  * **Parametreler:**
    * `owner`: Aktif tema bilgisini sağlayan ve oluşturulan çoklu hücre seçim durumunun (_active_table_selection) kaydedileceği görüntüleyici sahip nesnesi.
    * `entry`: Seçimin uygulandığı görsel tablo dilimini ve hücre meta verilerini barındıran sözlük kaydı.
    * `r1`: Seçim dikdörtgeninin başlangıç (çapa) satır indeksini belirten tam sayı.
    * `c1`: Seçim dikdörtgeninin başlangıç (çapa) sütun indeksini belirten tam sayı.
    * `r2`: Seçim dikdörtgeninin bitiş satır indeksini belirten tam sayı.
    * `c2`: Seçim dikdörtgeninin bitiş sütun indeksini belirten tam sayı.

* **`get_selected_table_text(owner)`**
  * **İşlevi:** Tablo içinde seçili hücre metnini (tekil tk.Text veya çoklu hücre TSV) döndürür.
  * **Parametreler:**
    * `owner`: Odaktaki hücre metin seçimi (focus_get) veya çoklu hücre TSV seçimi (_active_table_selection) sorgulanacak görüntüleyici sahip nesnesi.

* **`_get_text_line_height_px(cell_tb)`**
  * **İşlevi:** Hücre içi tk.Text yazı tipinin tek satır piksel yüksekliğini (linespace) döndürür.
  * **Parametreler:**
    * `cell_tb`: Yazı tipi metriği (linespace) üzerinden tek satır piksel yüksekliği hesaplanacak hücre içi tk.Text bileşeni.

* **`_resolve_grid_col_widths(entry, avail_w)`**
  * **İşlevi:** Görsel tablo dilimi için aktif sayfa genişliğine göre kesin sütun piksel genişliklerini hesaplar.
  * **Parametreler:**
    * `entry`: Sütun genişliklerini (col_widths), ham dxa değerlerini (dxa_cols) ve zoom_scale bilgisini içeren görsel tablo dilimi sözlüğü.
    * `avail_w`: Tablo sütunlarının piksel cinsinden sığdırılacağı kullanılabilir azami toplam genişlik tam sayısı.

* **`_entries_for_table(owner, entry)`**
  * **İşlevi:** Aynı table_index değerine sahip tüm görsel tablo dilimlerini döndürür.
  * **Parametreler:**
    * `owner`: Tüm görsel tablo dilimlerini (_rich_renderer._grid_entries) barındıran belge görüntüleyici sahip nesnesi.
    * `entry`: Aynı table_index değerine sahip kardeş dilimleri bulunacak referans görsel tablo dilimi sözlüğü (None olabilir).


---

### [ib_test_docx_table_visual.py](ib_test_docx_table_visual.py)

**Modül Tanımı:** Word (.docx) Okuyucu tablo stili (tblStylePr/tblLook) ve gerçek çok sütunlu görsel tablo ızgarası testleri.

#### `TestDocxTableVisual` (Sınıf)

Word tablo stilleri ve görsel çok sütunlu tablo ızgarası testleri.

  * **`test_tbl_style_pr_and_tbl_look_resolve_orange_header_first_col_and_zebra_bands(self)`**
    * **İşlevi:** tblStylePr ve tblLook ile turuncu başlık, ilk sütun ve zebra satır renklerinin çözümlendiğini doğrular.

  * **`test_visual_grid_embedded_with_colors_borders_and_page_break_split(self)`**
    * **İşlevi:** İç içe turuncu tablonun gerçek görsel ızgarayla çizildiğini ve sayfa kırılımında bölündüğünü doğrular.

  * **`test_visual_grid_rich_cell_formatting_and_search_highlighting(self)`**
    * **İşlevi:** Zengin run içeren görsel tablo hücrelerinde arama vurgulamasının çalıştığını ve temizlendiğini doğrular.

  * **`test_visual_grid_adapts_colors_for_dark_reading_theme(self)`**
    * **İşlevi:** Koyu okuma temasında görsel tablo hücresi arka planlarının koyu temaya uyarlandığını doğrular.

  * **`test_visual_grid_multi_cell_range_selection_and_ctrl_c_copy(self)`**
    * **İşlevi:** Görsel tabloda seçilen alt satır/sütun aralığının vurgulandığını, yalnızca seçili hücrelerin TSV biçiminde kopyalandığını ve seçimin temizlendiğini doğrular.

  * **`test_select_single_column_box_table_and_multi_para_grid_cell(self)`**
    * **İşlevi:** Tek sütunlu büyük kutu tablosunun ve çok paragraflı görsel tablo hücresinin tek komutla seçilip panoya kopyalandığını doğrular.

  * **`test_split_table_chunks_keep_exact_tblgrid_widths_and_fit_page(self)`**
    * **İşlevi:** Sayfa kırılımıyla bölünen tabloda iki parçanın da `<w:tblGrid>` sütun genişlik oranlarını koruyup sayfaya sığdığını ve dar tabloların gereksiz genişlemediğini doğrular.

  * **`test_single_cell_narrow_centered_table_uses_defined_width(self)`**
    * **İşlevi:** Tek hücreli ve dar genişlikli ortalı tablonun sayfa genişliğine yayılmadan tanımlı genişlikte ve ortalanarak çizildiğini doğrular.

  * **`test_empty_shaded_bordered_table_is_parsed_and_rendered(self)`**
    * **İşlevi:** İçinde hiç metin bulunmayan ancak dolgu rengi veya kenarlığı olan tablonun ayrıştırılıp görsel ızgara olarak çizildiğini doğrular.

  * **`test_grid_per_cell_colored_and_thick_borders(self)`**
    * **İşlevi:** Izgara tablosunda kalın üst mavi kenarlığın ve hücre bazlı kırmızı iç/alt kenarlıkların kendi renk ve kalınlığında çizildiğini doğrular.

  * **`test_grid_multiline_cell_with_trailing_empty_para_not_clipped(self)`**
    * **İşlevi:** Çok satırlı ve sonunda boş paragraf bulunan dar hücrenin yüksekliğinin yakınlaştırma altında tüm satırları kesmeden gösterecek biçimde ayarlandığını doğrular.

  * **`test_large_uniform_table_uses_lightweight_cells_and_seamless_chunks(self)`**
    * **İşlevi:** Tek tip kenarlıklı büyük tabloların 12 satırlık bitişik dilimlere bölündüğünü, hafif tek widget hücreleri kullandığını ve dilimler arası çoklu hücre seçimini koruduğunu doğrular.

  * **`test_asymmetric_border_table_preserves_strip_borders(self)`**
    * **İşlevi:** Farklı renkli veya kalınlıklı asimetrik kenarlıklara sahip tablolarda şerit kenarlık çizim yolunun korunduğunu doğrular.


#### Bağımsız Fonksiyonlar

* **`_write_styled_table_docx(out_path, body_xml)`**
  * **İşlevi:** GridTable4-Accent2 stili içeren izole .docx test belgesi üretir.
  * **Parametreler:**
    * `out_path`: Oluşturulacak geçici `.docx` dosya yolu.
    * `body_xml`: Belge `<w:body>` içine yazılacak ham OOXML içeriği.

* **`_sample_orange_table_xml(with_page_break)`**
  * **İşlevi:** Turuncu başlıklı, turuncu ilk sütunlu ve zebra satırlı 3 sütunlu örnek tablo XML'i döndürür.
  * **Parametreler:**
    * `with_page_break`: Tablonun son satırına örnek sayfa kırılımı (`<w:lastRenderedPageBreak/>`) eklenip eklenmeyeceği.


---

### [ib_docx_bookmark_helpers.py](ib_docx_bookmark_helpers.py)

**Modül Tanımı:** Word (.docx) okuyucu için tablo satırı ve tek görsel satır (display line) yer imi yardımcıları.

#### Bağımsız Fonksiyonlar

* **`resolve_display_line_span(doc_text, anchor_idx)`**
  * **İşlevi:** Verilen Tk Text konumu için yalnızca o görsel satırın (display line) başlangıç/bitiş indeksini döndürür.
  * **Parametreler:**
    * `doc_text`: Görsel satır (display line) başlangıç ve bitiş indekslerinin hesaplanacağı Tkinter metin bileşeni.
    * `anchor_idx`: Görsel satır aralığı çözümlenecek başlangıç Tk Text konum dizesi (boşsa '1.0' kabul edilir).

* **`_build_table_row_preview(entry, row_index)`**
  * **İşlevi:** Belirtilen tablo satırındaki hücre metinlerinden kısa bir yer imi etiketi üretir.
  * **Parametreler:**
    * `entry`: Satır hücre listesini (`cells`) barındıran görsel tablo dilimi sözlüğü.
    * `row_index`: Önizleme etiketi üretilecek 0-tabanlı tablo satırı indeksi.

* **`resolve_active_table_row_context(owner)`**
  * **İşlevi:** Kullanıcının aktif olarak seçtiği veya odaklandığı tablo satırı bilgisini döndürür.
  * **Parametreler:**
    * `owner`: Aktif tablo seçimi, odaklanan hücre veya sürükleme çapası üzerinden etkin tablo satırı bağlamı çözümlenecek görüntüleyici sahip nesnesi.

* **`find_table_row_cells(owner, table_index, row_index)`**
  * **İşlevi:** Belirtilen tablo ve satır numarasına ait görsel tablo dilimini ve hücre listesini döndürür.
  * **Parametreler:**
    * `owner`: Görsel tablo dilimlerinin (_rich_renderer._grid_entries) taranacağı belge görüntüleyici sahip nesnesi.
    * `table_index`: Hücreleri aranacak tablonun belge içindeki tablo sıra numarası (tam sayı).
    * `row_index`: Belirtilen tabloda eşleştirilecek sıfır tabanlı satır indeksi (tam sayı).

* **`apply_table_row_bookmark_highlight(owner, table_index, row_index, active)`**
  * **İşlevi:** Belirtilen tablo satırındaki tüm hücreleri tema uyumlu yer imi rengiyle vurgular.
  * **Parametreler:**
    * `owner`: Tablo hücrelerinin bulunacağı ve okuma temasına (_reading_theme) göre yer imi renginin seçileceği görüntüleyici sahip nesnesi.
    * `table_index`: Yer imi vurgusu uygulanacak tablonun belge içindeki tablo sıra numarası (tam sayı).
    * `row_index`: Yer imi vurgusu uygulanacak sıfır tabanlı tablo satırı indeksi (tam sayı).
    * `active`: Satırın standart yer imi rengi yerine aktif (seçili) yer imi vurgusu rengiyle boyanıp boyanmayacağını belirleyen mantıksal bayrak (varsayılan False).

* **`clear_table_row_bookmark_highlight(owner, table_index, row_index)`**
  * **İşlevi:** Belirtilen tablo satırındaki hücrelerin orijinal arka plan rengini geri yükler.
  * **Parametreler:**
    * `owner`: Yer imi vurgusu temizlenecek tablo dilimlerine erişim sağlayan belge görüntüleyici sahip nesnesi.
    * `table_index`: Vurgusu kaldırılacak tablonun belge içindeki tablo sıra numarası (tam sayı).
    * `row_index`: Hücrelerinin orijinal arka plan rengi geri yüklenecek sıfır tabanlı satır indeksi (tam sayı).

* **`reapply_table_row_bookmarks(owner, bookmarks, active_id)`**
  * **İşlevi:** Tüm tablo satırı yer imlerinin görsel vurgularını aktif yer imi durumuna göre yeniden uygular.
  * **Parametreler:**
    * `owner`: Tablo satırı yer imi vurgularının yeniden uygulanacağı belge görüntüleyici sahip nesnesi.
    * `bookmarks`: İçindeki kind='table_row' kayıtları taranarak vurgulanacak yer imi sözlüklerinin listesi.
    * `active_id`: Aktif yer imi rengiyle vurgulanacak kaydın kimlik (id) numarası (varsayılan None).

* **`scroll_to_table_row_bookmark(owner, doc_text, table_index, row_index)`**
  * **İşlevi:** Belge görünümünü belirtilen tablo satırı yer iminin bulunduğu konuma kaydırır.
  * **Parametreler:**
    * `owner`: Hedef tablo dilimini (frame) bulmak için kullanılan belge görüntüleyici sahip nesnesi.
    * `doc_text`: Tablo çerçevesinin konumuna kaydırılacak (see/yview) Tkinter metin bileşeni (None ise False döner).
    * `table_index`: Görünümün kaydırılacağı hedef tablonun belge içindeki tablo sıra numarası (tam sayı).
    * `row_index`: Görünümün kaydırılacağı tablo dilimini belirleyen sıfır tabanlı satır indeksi (tam sayı).


---

### [ib_md_html_helpers.py](ib_md_html_helpers.py)

**Modül Tanımı:** Markdown önizleyici ve HTML dışa aktarım için güvenli HTML yardımcı fonksiyonları.

#### `_SafeHTMLFragmentSanitizer` (Sınıf)

Gömülü HTML parçalarını XSS'e karşı temizleyen stdlib tabanlı HTMLParser alt sınıfı.

  * **`__init__(self, base_dir)`**
    * **İşlevi:** Sanitizer'ı isteğe bağlı göreli görsel çözümleme diziniyle başlatır.
    * **Parametreler:**
      * `base_dir`: Göreli `<img>` `src` yollarının `file:///` URI'sine çözümleneceği temel klasör yolu (varsayılan `""`).

  * **`_build_start_tag(self, tag, attrs, self_closing)`**
    * **İşlevi:** Açılış veya kendinden kapanan HTML etiketini beyaz liste kurallarına göre temizleyip güvenli biçimde yeniden oluşturur; izin verilmeyen etiketleri kaçışlar.
    * **Parametreler:**
      * `tag`: İşlenecek HTML etiket adı.
      * `attrs`: Ayrıştırıcının ilettiği `(özellik_adı, değer)` çiftlerinden oluşan liste.
      * `self_closing`: Etiketin kendinden kapanan (`<... />`) biçimde üretilip üretilmeyeceğini belirleyen bayrak (varsayılan `False`).

  * **`handle_starttag(self, tag, attrs)`**
    * **İşlevi:** Ayrıştırılan HTML açılış etiketini temizleyerek çıktı parçaları listesine ekler.
    * **Parametreler:**
      * `tag`: Açılan HTML etiket adı.
      * `attrs`: Etikete ait `(özellik_adı, değer)` çiftleri listesi.

  * **`handle_startendtag(self, tag, attrs)`**
    * **İşlevi:** Ayrıştırılan kendinden kapanan HTML etiketini temizleyerek çıktı parçaları listesine ekler.
    * **Parametreler:**
      * `tag`: Kendinden kapanan HTML etiket adı.
      * `attrs`: Etikete ait `(özellik_adı, değer)` çiftleri listesi.

  * **`handle_endtag(self, tag)`**
    * **İşlevi:** Güvenli kapanış etiketini ekler; izin verilmeyen kapanış etiketlerini HTML kaçış karakterleriyle etkisizleştirir.
    * **Parametreler:**
      * `tag`: Kapanan HTML etiket adı.

  * **`handle_data(self, data)`**
    * **İşlevi:** Etiketler arasındaki düz metin içeriğini HTML özel karakterlerinden kaçışlayarak çıktıya ekler.
    * **Parametreler:**
      * `data`: HTML ayrıştırıcısının okuduğu ham metin parçası.

  * **`handle_entityref(self, name)`**
    * **İşlevi:** Adlandırılmış HTML varlık referansını (`&name;`) olduğu gibi çıktı parçalarına ekler.
    * **Parametreler:**
      * `name`: HTML varlık referansı adı (örn. `nbsp`, `amp`).

  * **`handle_charref(self, name)`**
    * **İşlevi:** Sayısal HTML karakter referansını (`&#name;`) olduğu gibi çıktı parçalarına ekler.
    * **Parametreler:**
      * `name`: Ondalık veya onaltılık karakter kodu dizesi.

#### Bağımsız Fonksiyonlar

* **`normalize_anchor_key(key)`**
  * **İşlevi:** Başlık/bağlantı anchor anahtarını küçük harfe indirip ardışık ve uç tireleri sadeleştirir.
  * **Parametreler:**
    * `key`: Küçük harfe indirgenip ardışık ve uç tireleri sadeleştirilecek ham başlık veya bağlantı anchor anahtarıdır.

* **`resolve_md_anchor(anchors, target_key)`**
  * **İşlevi:** Önce birebir anchor arar; bulunamazsa baştaki/ardışık tire farklarını tolere ederek eşleştirir.
  * **Parametreler:**
    * `anchors`: Anchor anahtarlarını Tkinter metin indekslerine eşleyen sözlüktür.
    * `target_key`: Sözlük içinde önce birebir, bulunamazsa normalize edilerek aranacak hedef bağlantı anchor anahtarıdır.

* **`github_slugify(text)`**
  * **İşlevi:** Emoji ve noktalama içeren başlıkları GitHub uyumlu (uç/ardışık tireleri koruyan) anchor kimliğine dönüştürür.
  * **Parametreler:**
    * `text`: GitHub uyumlu anchor kimliğine dönüştürülecek ham başlık metnidir.

* **`parse_html_attrs(attr_str)`**
  * **İşlevi:** Bir HTML etiketinin özellik metnini küçük harf anahtarlı sözlüğe ayrıştırır.
  * **Parametreler:**
    * `attr_str`: Küçük harf anahtarlı sözlüğe ayrıştırılacak ham HTML etiket özellik metnidir.

* **`extract_html_alignment(tag_line)`**
  * **İşlevi:** <div ...> veya <p ...> etiketindeki align veya text-align değerini döndürür.
  * **Parametreler:**
    * `tag_line`: İçindeki align özelliği veya text-align CSS stili taranacak HTML açılış etiketi satırıdır.

* **`merge_multiline_html_lines(lines)`**
  * **İşlevi:** Kod blokları dışındaki çok satıra bölünmüş açık HTML etiketlerini (<img, <a, <div, <p vb.) tek satırda birleştirir.
  * **Parametreler:**
    * `lines`: Kod blokları dışındaki çok satıra bölünmüş açık HTML etiketlerinin tek satırda birleştirileceği metin satırları listesidir.

* **`collect_html_p_block(lines, start_idx)`**
  * **İşlevi:** start_idx konumundaki <p>...</p> bloğunu toplar ve (iç_metin, hizalama, sonraki_indeks) döndürür.
  * **Parametreler:**
    * `lines`: İçinden <p>...</p> bloğunun çıkarılacağı belge satırları listesidir.
    * `start_idx`: Toplanacak <p> açılış etiketinin lines listesindeki başlangıç satır indeksidir.

* **`_resolve_badge_color(raw_color, fallback)`**
  * **İşlevi:** Shields.io renk adını veya 6/3 haneli hex kodunu #RRGGBB biçimine çevirir.
  * **Parametreler:**
    * `raw_color`: #RRGGBB biçimine dönüştürülecek Shields.io renk adı veya 3/6 haneli hex renk kodudur.
    * `fallback`: Verilen renk adı veya hex kodu tanınmadığında döndürülecek yedek hex renk değeridir (varsayılan "#1f538d").

* **`parse_shields_badge(url, alt_text)`**
  * **İşlevi:** img.shields.io/badge URL'sini (sol_etiket, sağ_mesaj, sol_renk, sağ_renk, tam_metin) olarak ayrıştırır.
  * **Parametreler:**
    * `url`: Etiket, mesaj, renk ve stil bilgileri ayrıştırılacak img.shields.io/badge URL'sidir.
    * `alt_text`: Rozet URL yolundaki mesaj bölümü boş olduğunda yedek metin olarak kullanılan alternatif metindir (varsayılan "").

* **`create_shields_badge_widget(tb, url, alt_text)`**
  * **İşlevi:** Shields.io rozet URL'sini Tkinter Frame/Label rozet widget'ına dönüştürür.
  * **Parametreler:**
    * `tb`: Oluşturulacak rozet tk.Frame bileşeninin üst kapsayıcısı olan Tkinter Text bileşenidir.
    * `url`: Tkinter rozet bileşenine dönüştürülecek Shields.io rozet URL'sidir.
    * `alt_text`: Rozet mesajı boş kaldığında yedek etiket olarak kullanılacak alternatif görsel metnidir (varsayılan "").

* **`render_html_img_inline(tb, raw_img_tag, base_tags, anchors, dyn_counter, base_dir, img_max_w, load_photo_fn, bind_link_fn, standalone)`**
  * **İşlevi:** HTML <img> etiketini rozet widget'ına, yerel görsele veya okunaklı yer tutucuya dönüştürüp ekler.
  * **Parametreler:**
    * `tb`: Rozet widget'ı, yerel görsel veya yer tutucu metnin ekleneceği hedef Tkinter Text bileşenidir.
    * `raw_img_tag`: src ve alt özellikleri ayrıştırılacak ham HTML <img> etiketi metnidir.
    * `base_tags`: Eklenen metin, yer tutucu ve satır sonlarına uygulanacak temel Tkinter etiketleri koleksiyonudur.
    * `anchors`: Uzak görsel yer tutucu bağlantıları bağlanırken bind_link_fn çağrısına iletilen anchor sözlüğüdür.
    * `dyn_counter`: Benzersiz dinamik bağlantı etiketi adları (md_lnk_*) üretmek için artırılan tek elemanlı tamsayı sayaç listesidir.
    * `base_dir`: Yerel görsel dosyalarını çözümlemek için load_photo_fn fonksiyonuna iletilen temel dizin yoludur.
    * `img_max_w`: Yerel görsel ölçeklenirken load_photo_fn fonksiyonuna max_w olarak aktarılan piksel cinsinden azami genişliktir.
    * `load_photo_fn`: Yerel görsel dosyasını ölçekleyip PhotoImage nesnesi olarak yükleyen geri çağırma fonksiyonudur.
    * `bind_link_fn`: Uzak http/https görsel yer tutucularını tıklanabilir bağlantıya dönüştüren geri çağırma fonksiyonudur.
    * `standalone`: True olduğunda eklenen rozet, görsel veya yer tutucudan sonra satır sonu karakteri eklenmesini sağlayan bayraktır (varsayılan False).

* **`resolve_relative_img_uri(src, base_dir)`**
  * **İşlevi:** Göreli görsel yolunu base_dir üzerinden tarayıcıda açılabilir file:/// URI'sine çevirir.
  * **Parametreler:**
    * `src`: Göreli yerel dosya yoluysa file:/// URI'sine dönüştürülecek görsel kaynak yoludur.
    * `base_dir`: Göreli görsel yolunun dışına çıkılmayacak şekilde çözümleneceği temel kök dizin yoludur.

* **`_sanitize_css_style(style_val)`**
  * **İşlevi:** Inline style özelliğinden yalnızca güvenli CSS bildirimlerini bırakır.
  * **Parametreler:**
    * `style_val`: Zararlı ifadelerden arındırılıp yalnızca güvenli CSS özellikleri bırakılacak satır içi style özniteliği değeridir.

* **`_is_safe_url(url_val, is_src)`**
  * **İşlevi:** href veya src değerinin javascript:/vbscript: veya tehlikeli data: şeması içermediğini doğrular.
  * **Parametreler:**
    * `url_val`: Güvenli şema kontrolünden geçirilecek href veya src URL değeridir.
    * `is_src`: True olduğunda src özniteliği için güvenli data:image/png, jpeg, gif ve webp URI'lerine izin veren bayraktır (varsayılan False).

* **`sanitize_html_fragment_for_export(raw_html, base_dir)`**
  * **İşlevi:** Gömülü HTML bloğunu güvenli etiket/özellik beyaz listesiyle temizler; unsafe etiketleri kaçışlar.
  * **Parametreler:**
    * `raw_html`: Güvenli etiket ve özellik beyaz listesiyle XSS'e karşı temizlenecek ham HTML parçasıdır.
    * `base_dir`: Temizleme sırasında <img> etiketlerindeki göreli src yollarını file:/// URI'sine çözümlemek için kullanılan temel dizin yoludur (varsayılan "").

* **`write_browser_preview_html(html_doc, doc_name, preview_dir)`**
  * **İşlevi:** Üretilen HTML belgesini güvenli geçici bir dosyaya yazar ve dosya yolunu döndürür.
  * **Parametreler:**
    * `html_doc`: Geçici önizleme dosyasına UTF-8 kodlamasıyla yazılacak tam HTML belge içeriğidir.
    * `doc_name`: Oluşturulacak önizleme dosyasının adını (md_preview_<ad>.html) belirlemek için temizlenecek belge adıdır (varsayılan "preview").
    * `preview_dir`: Önizleme HTML dosyasının yazılacağı hedef dizindir ve None verildiğinde oturum geçici önizleme dizini kullanılır (varsayılan None).


---

### [ib_md_render_utils.py](ib_md_render_utils.py)

**Modül Tanımı:** Markdown görüntüleyici için tipografi etiketi, referans/dipnot ayrıştırma, span stil ve görsel yükleme yardımcıları.

#### Bağımsız Fonksiyonlar

* **`_setup_markdown_tags(tb, base_size)`**
  * **İşlevi:** Tkinter Text bileşeni için tüm Markdown tipografi ve renk etiketlerini tanımlar.
  * **Parametreler:**
    * `tb`: Tüm Markdown tipografi, renk, başlık, tablo ve kod etiketlerinin yapılandırılacağı Tkinter Text bileşenidir.
    * `base_size`: 9 ile 22 arasına sınırlandırılarak gövde, kod ve başlık yazı tipi boyutlarının hesaplanmasında kullanılan temel punto boyutudur (varsayılan 11).

* **`_extract_refs_and_footnotes(lines)`**
  * **İşlevi:** Referans link tanımları ([id]: url) ile dipnot tanımlarını ([^id]: metin) ayırır.
  * **Parametreler:**
    * `lines`: İçinden referans bağlantı ([id]: url) ve dipnot ([^id]: metin) tanımları ayrıştırılacak ham Markdown satırları listesidir.

* **`_apply_span_style(tb, text, style_str, base_tags, dyn_counter)`**
  * **İşlevi:** HTML <span style="..."> içindeki color ve font-size stillerini uygular.
  * **Parametreler:**
    * `tb`: Dinamik stil etiketinin tanımlanacağı ve biçimli span metninin ekleneceği Tkinter Text bileşenidir.
    * `text`: HTML <span> etiketi içinden çıkarılıp bileşene eklenecek metin içeriğidir.
    * `style_str`: color ve font-size kuralları ayrıştırılacak satır içi CSS stil metnidir.
    * `base_tags`: Eklenen metne dinamik stil etiketiyle birlikte uygulanacak temel Tkinter etiketleri koleksiyonudur.
    * `dyn_counter`: Her yeni span stili için benzersiz md_dyn_* etiket adı üretmekte kullanılan tek elemanlı tamsayı sayaç listesidir.

* **`_load_md_photo(tb, src, base_dir, max_w, max_h)`**
  * **İşlevi:** Yerel görsel dosyasını yalnızca base_dir sınırları içinden Pillow ile ölçekleyip ImageTk.PhotoImage olarak döndürür.
  * **Parametreler:**
    * `tb`: ImageTk.PhotoImage için master olarak kullanılan ve görsel referanslarını _md_images listesinde saklayan Tkinter Text bileşenidir.
    * `src`: Yalnızca yerel ve göreli yol kabul edilerek yüklenecek görselin kaynak yoludur.
    * `base_dir`: Görsel yolunun dışına çıkılmayacak şekilde çözümlendiği temel kök dizin yoludur.
    * `max_w`: Görselin en-boy oranı korunarak küçültülmesinde kullanılan piksel cinsinden azami genişliktir (varsayılan 420).
    * `max_h`: Görselin en-boy oranı korunarak küçültülmesinde kullanılan piksel cinsinden azami yüksekliktir (varsayılan 300).


---

### [ib_md_emoji_renderer.py](ib_md_emoji_renderer.py)

**Modül Tanımı:** Markdown önizleyici için Pillow + Windows Segoe UI Emoji tabanlı renkli emoji çizim ve önbellek yardımcıları.

#### Bağımsız Fonksiyonlar

* **`_get_emoji_font(px_size)`**
  * **İşlevi:** Windows Segoe UI Emoji (seguiemj.ttf) yazı tipini belirtilen piksel boyutunda önbellekli yükler.
  * **Parametreler:**
    * `px_size`: 12 ile 48 arasına sınırlandırılarak Windows Segoe UI Emoji yazı tipinin yükleneceği piksel boyutudur.

* **`render_emoji_pil_image(emoji_str, px_size)`**
  * **İşlevi:** Tek bir Unicode emojiyi şeffaf RGBA PIL Image olarak renk katmanlarıyla çizer ve önbellekler.
  * **Parametreler:**
    * `emoji_str`: Şeffaf RGBA PIL görüntüsü olarak renkli çizilecek tekil Unicode emoji karakter dizisidir.
    * `px_size`: 12 ile 40 arasına sınırlandırılan hedef kare emoji görselinin piksel boyutudur (varsayılan 16).

* **`get_emoji_photo(tb, emoji_str, px_size)`**
  * **İşlevi:** Belirtilen Tkinter metin bileşeni için önbellekli ImageTk.PhotoImage renkli emoji nesnesi döndürür.
  * **Parametreler:**
    * `tb`: Oluşturulan emoji PhotoImage nesnesini master olarak sahiplenen ve önbellekleyen Tkinter Text bileşenidir.
    * `emoji_str`: Önbellekten alınacak veya yeniden çizilecek Unicode emoji karakter dizisidir.
    * `px_size`: 12 ile 40 arasına sınırlandırılarak önbellek anahtarı ve görsel boyutu olarak kullanılan piksel değeridir (varsayılan 16).

* **`resolve_emoji_px_size(tags, base_size)`**
  * **İşlevi:** Aktif Tkinter başlık/gövde etiketlerine göre uygun renkli emoji piksel boyutunu hesaplar.
  * **Parametreler:**
    * `tags`: Başlık düzeyine (md_h1–md_h4) göre uygun emoji boyutunu belirlemek için incelenen aktif Tkinter etiketleri koleksiyonudur.
    * `base_size`: 9 ile 22 arasına sınırlandırılarak emoji piksel boyutunun hesaplanmasında temel alınan metin punto boyutudur (varsayılan 11).

* **`_get_fallback_tag(tb, emoji_str)`**
  * **İşlevi:** seguiemj.ttf yoksa kullanılan tek renkli emoji vurgu etiketini oluşturup döndürür.
  * **Parametreler:**
    * `tb`: Tek renkli yedek emoji vurgu etiketinin (md_em_*) yapılandırılacağı Tkinter Text bileşenidir.
    * `emoji_str`: _EMOJI_FALLBACK_COLORS sözlüğünde yedek ön plan rengi aranacak Unicode emoji karakteridir.

* **`insert_text_with_color_emojis(tb, text, tags, base_size)`**
  * **İşlevi:** Metni Tkinter Text bileşenine eklerken içindeki Unicode emojileri renkli görsel olarak yerleştirir.
  * **Parametreler:**
    * `tb`: Metin parçalarının ve gömülü renkli emoji görsellerinin ekleneceği hedef Tkinter Text bileşenidir.
    * `text`: İçindeki Unicode emojiler taranarak bileşene eklenecek metin içeriğidir.
    * `tags`: Eklenen metin parçalarına ve gömülü emoji konumlarına uygulanacak Tkinter etiketleri koleksiyonudur.
    * `base_size`: Emoji görsel boyutunu hesaplamak için resolve_emoji_px_size fonksiyonuna aktarılan temel yazı tipi punto boyutudur (varsayılan 11).

* **`extract_text_with_emojis(tb, start_idx, end_idx)`**
  * **İşlevi:** Tkinter Text aralığındaki metni çıkarırken gömülü renkli emoji görsellerini gerçek Unicode karakterine çevirir.
  * **Parametreler:**
    * `tb`: Metin ve gömülü emoji görsellerinin okunacağı kaynak Tkinter Text bileşenidir.
    * `start_idx`: Metin çıkarımının başlayacağı Tkinter metin indeksidir (varsayılan "1.0").
    * `end_idx`: Metin çıkarımının sona ereceği Tkinter metin indeksidir (varsayılan "end-1c").

* **`build_emoji_table_cell(parent, tb, text, bg, fg, font, wraplength, padx, pady, emoji_px)`**
  * **İşlevi:** Markdown tablo hücresini emoji varsa renkli görsel destekli Label veya mini Frame olarak oluşturur.
  * **Parametreler:**
    * `parent`: Oluşturulacak tablo hücresi Label veya Frame bileşeninin üst kapsayıcı widget'ıdır.
    * `tb`: Emoji PhotoImage nesnelerinin üretilmesi ve önbelleklenmesi için get_emoji_photo fonksiyonuna iletilen ana Tkinter Text bileşenidir.
    * `text`: Hücre içinde gösterilecek ve renkli emoji eşleşmeleri için taranacak ham metindir.
    * `bg`: Tablo hücresi bileşenlerine uygulanacak arka plan rengidir.
    * `fg`: Hücre metin etiketlerine ve yedek emojilere uygulanacak ön plan yazı rengidir.
    * `font`: Hücre içindeki tüm metin etiketlerine uygulanacak Tkinter yazı tipi tanımıdır.
    * `wraplength`: Hücre metninin alt satıra kaydırılacağı piksel cinsinden satır sarma genişliğidir.
    * `padx`: Tablo hücresinin yatay iç boşluğunu piksel cinsinden belirleyen değerdir (varsayılan 8).
    * `pady`: Tablo hücresinin dikey iç boşluğunu piksel cinsinden belirleyen değerdir (varsayılan 4).
    * `emoji_px`: Tablo hücresi içindeki renkli emoji görsellerinin piksel boyutudur (varsayılan 16).


---

### [ib_breadcrumb_bar.py](ib_breadcrumb_bar.py)

**Modül Tanımı:** Breadcrumb çubuğu için DPI uyumlu akıllı kısaltma ve tıklanabilir '...' açılır menü modülü.

#### `BreadcrumbItem` (Sınıf)

Breadcrumb çubuğunda çizilecek tek bir klasör segmentini veya '...' açılır butonunu temsil eder.

#### `BreadcrumbLayout` (Sınıf)

Hesaplanan breadcrumb öğelerini, gizlenen klasör indekslerini ve toplam fiziksel genişliği tutar.

#### Bağımsız Fonksiyonlar

* **`truncate_segment_label(text, max_chars)`**
  * **İşlevi:** Klasör adını verilen karakter sınırını aşıyorsa sonuna '…' ekleyerek kısaltır.
  * **Parametreler:**
    * `text`: Kısaltma kontrolüne tabi tutulacak klasör segmenti metnini (`str`) belirtir.
    * `max_chars`: Segment etiketi için izin verilen ve en az 5 olarak uygulanan maksimum karakter sınırını (`int`) belirtir.

* **`calc_button_widths(text, is_bold, measure_text, scaling, min_logical)`**
  * **İşlevi:** Metin piksel genişliği ve DPI ölçeğine göre CTkButton mantıksal ve fiziksel genişliğini döndürür.
  * **Parametreler:**
    * `text`: Genişliği hesaplanacak breadcrumb buton metnini (`str`) belirtir.
    * `is_bold`: Metin genişliği ölçülürken kalın yazı tipi kullanılıp kullanılmayacağını (`bool`) belirtir.
    * `measure_text`: Metni ve kalınlık bayrağını alıp piksel genişliği döndüren ölçüm fonksiyonunu (`Callable[[str, bool], int]`) belirtir.
    * `scaling`: Mantıksal ve fiziksel buton genişliği dönüşümünde kullanılan DPI ölçekleme katsayısını (`float`) belirtir.
    * `min_logical`: Buton için izin verilen en küçük mantıksal genişliği (`int`, varsayılan `BTN_MIN_LOGICAL_W` = `24`) belirtir.

* **`fit_label_to_phys_width(text, max_phys_w, is_bold, measure_text, scaling)`**
  * **İşlevi:** Etiketi verilen fiziksel genişliğe sığacak şekilde korur veya ikili arama ile '…' ekleyerek kısaltır.
  * **Parametreler:**
    * `text`: Verilen fiziksel genişliğe sığdırılacak veya ikili arama ile sonuna `'…'` eklenerek kısaltılacak etiket metnini (`str`) belirtir.
    * `max_phys_w`: Buton etiketinin aşmaması gereken azami fiziksel piksel genişliğini (`int`) belirtir.
    * `is_bold`: Aday etiket genişlikleri ölçülürken kalın yazı tipi kullanılıp kullanılmayacağını (`bool`) belirtir.
    * `measure_text`: Aday metinlerin piksel genişliğini hesaplayan ölçüm fonksiyonunu (`Callable[[str, bool], int]`) belirtir.
    * `scaling`: Piksel ölçümlerinden mantıksal ve fiziksel genişlik hesabı yapılırken kullanılan DPI ölçeğini (`float`) belirtir.

* **`_make_segment_item(idx, full_text, display_text, is_last, is_truncated, logical_w, phys_w)`**
  * **İşlevi:** Klasör segmenti için standart BreadcrumbItem nesnesi oluşturur.
  * **Parametreler:**
    * `idx`: Oluşturulan klasör segmentinin yol dizisindeki sıfır tabanlı derinlik indeksini (`int`) belirtir.
    * `full_text`: Segmentin kısaltılmamış tam klasör adını (`str`) belirtir.
    * `display_text`: Breadcrumb butonunda görüntülenecek (gerekirse kısaltılmış) etiket metnini (`str`) belirtir.
    * `is_last`: Bu segmentin aktif ve en sondaki klasör olup olmadığını (`bool`) belirtir.
    * `is_truncated`: Etiketin karakter sınırı veya genişlik nedeniyle kısaltılıp kısaltılmadığını (`bool`) belirtir.
    * `logical_w`: Segment butonuna atanacak mantıksal genişlik değerini (`int`) belirtir.
    * `phys_w`: Segment butonunun yerleşim hesabında kullanılan toplam fiziksel piksel genişliğini (`int`) belirtir.

* **`_calc_total_phys_width(items, sep_phys_w)`**
  * **İşlevi:** Görünür öğeler ve aralarındaki ayırıcıların toplam fiziksel genişliğini hesaplar.
  * **Parametreler:**
    * `items`: Toplam fiziksel genişliği hesaplanacak görünür `BreadcrumbItem` öğeleri dizisini (`Sequence[BreadcrumbItem]`) belirtir.
    * `sep_phys_w`: Ardışık breadcrumb öğeleri arasındaki her bir ayırıcının fiziksel piksel genişliğini (`int`) belirtir.

* **`compute_breadcrumb_layout(parts, avail_width, measure_text, scaling, max_seg_chars)`**
  * **İşlevi:** Klasör yolu parçalarını verilen genişliğe göre akıllı kısaltma ve orta '...' ile yerleştirir.
  * **Parametreler:**
    * `parts`: Kökten aktif klasöre doğru sıralanmış klasör yolu parçalarını (`Sequence[str]`) belirtir.
    * `avail_width`: Breadcrumb çubuğunun kullanabileceği mevcut toplam piksel genişliğini (`int`) belirtir.
    * `measure_text`: Segment ve `'...'` metinlerinin piksel genişliğini ölçen çağrılabilir fonksiyonu (`Callable[[str, bool], int]`) belirtir.
    * `scaling`: Kenar boşluğu, ayırıcı ve buton genişliklerini ölçeklendiren DPI katsayısını (`float`, varsayılan `1.0`, en az `0.5`) belirtir.
    * `max_seg_chars`: Aktif olmayan segmentlerin ilk kısaltma aşamasında tabi tutulduğu karakter üst sınırını (`int`, varsayılan `DEFAULT_MAX_SEG_CHARS` = `22`) belirtir.

* **`_get_measure_func(frame, scaling)`**
  * **İşlevi:** Önbellekli piksel tabanlı Tk font ölçüm fonksiyonu döndürür; hata halinde güvenli yedek kullanır.
  * **Parametreler:**
    * `frame`: `tkfont.Font` nesnelerinin kökü olarak kullanılan ve `_bc_measure_cache` önbelleğinin tutulduğu Tkinter/CTk çerçevesini belirtir.
    * `scaling`: Ölçümde kullanılacak piksel font boyutunu ve yedek karakter genişliği tahminini belirleyen DPI ölçeğini (`float`, en az `0.5`) belirtir.

* **`_destroy_overflow_menu(app)`**
  * **İşlevi:** Açık veya önceki breadcrumb açılır menüsünü güvenli biçimde yok eder.

* **`show_breadcrumb_overflow_menu(app, anchor_widget, parts, hidden_indices)`**
  * **İşlevi:** Gizlenen ara klasörleri tema uyumlu açılır menüde listeler ve tek tıkla geçiş sağlar.
  * **Parametreler:**
    * `anchor_widget`: Açılır menünün tam altında konumlandırılacağı `'...'` buton widget'ını belirtir (`None` ise menü açılmaz).
    * `parts`: Gizlenen klasör adlarını çözmek için kullanılan tam klasör yolu parçaları dizisini (`Sequence[str]`) belirtir.
    * `hidden_indices`: Açılır menüde listelenip tıklandığında ilgili derinliğe gidilecek gizli klasör indekslerini (`Sequence[int]`) belirtir.

* **`render_breadcrumb_bar(app)`**
  * **İşlevi:** Breadcrumb çubuğunu gerçek piksel ölçümü, akıllı kısaltma ve tıklanabilir '...' menüsüyle yeniden çizer.




---

### [ib_treemap_detail_dialog.py](ib_treemap_detail_dialog.py)

**Modül Tanımı:** İnteraktif TreeMap kutusu detay penceresi ve saf veri hazırlama/filtreleme/sıralama yardımcıları.

#### `TreeMapDetailDialog` (Sınıf)

Seçilen İnteraktif TreeMap kutusundaki dosyaları KPI özeti, filtreleme ve sıralamayla gösteren pencere.

  * **`__init__(self, parent, node_info, stats)`**
    * **İşlevi:** Detay penceresini başlatır, seçili TreeMap kutusunun dosyalarını çıkarır ve tabloyu doldurur.
    * **Parametreler:**
      * `parent`: Pencereyi açan üst pencere referansı.
      * `node_info`: Tıklanan TreeMap kutusunun etiket, boyut, pay ve alt düğüm bilgilerini içeren sözlük.
      * `stats`: Taranan dosya listesini ve tarama özetini barındıran istatistik sözlüğü.

  * **`_create_kpi_card(self, parent, title, default_val, bg_color, title_color)`**
    * **İşlevi:** Üst özet şeridinde tek bir KPI kartı oluşturur ve değer etiketini döndürür.
    * **Parametreler:**
      * `parent`: KPI kartının yerleştirileceği üst çerçeve.
      * `title`: Kartın üst kısmında gösterilecek başlık metni.
      * `default_val`: Kartın başlangıç değer metni.
      * `bg_color`: Kart çerçevesinin hex arka plan rengi.
      * `title_color`: Kart başlık etiketinin hex metin rengi.

  * **`_build_ui(self)`**
    * **İşlevi:** Başlık, canlı KPI şeridi, görünüm modu anahtarı, arama/uzantı filtresi, sıralanabilir tablo ve alt barı oluşturur.

  * **`_on_escape(self, _event)`**
    * **İşlevi:** Arama kutusu doluysa önce filtreyi temizler; aksi halde pencereyi kapatır.
    * **Parametreler:**
      * `_event`: Escape tuşu Tkinter klavye olayı nesnesi (varsayılan `None`).

  * **`clear_filters(self)`**
    * **İşlevi:** Arama metnini ve uzantı filtresini sıfırlayıp tabloyu yeniden doldurur.

  * **`_on_view_mode_changed(self, value)`**
    * **İşlevi:** Görünüm modunu (Dosyalar / Alt Klasörler / Uzantılar) değiştirip tabloyu yeniden kurar.
    * **Parametreler:**
      * `value`: Segmented button üzerinden seçilen yeni görünüm modu etiketi.

  * **`_apply_view_columns(self)`**
    * **İşlevi:** Aktif görünüm moduna göre tablo sütunlarını, genişliklerini ve hizalamalarını günceller.

  * **`_on_tree_double_click(self, _event)`**
    * **İşlevi:** Dosyalar görünümünde dosyayı açar; alt klasör veya uzantı görünümünde seçili grubun dosyalarına iner.
    * **Parametreler:**
      * `_event`: Çift tıklama Tkinter fare olayı nesnesi (varsayılan `None`).

  * **`sort_by_column(self, col_key)`**
    * **İşlevi:** Tıklanan sütun başlığına göre artan/azalan sıralama yönünü değiştirip tabloyu yeniler.
    * **Parametreler:**
      * `col_key`: Sıralama ölçütü olarak seçilen Treeview sütun kimliği.

  * **`_update_heading_arrows(self)`**
    * **İşlevi:** Aktif sıralama sütununun başlığına yön oku (`▲`/`▼`) ekler.

  * **`_show_all_rows(self)`**
    * **İşlevi:** Performans satır sınırını kaldırıp filtrelenmiş tüm satırları tabloda gösterir.

  * **`_get_box_denom_bytes(self)`**
    * **İşlevi:** Pay yüzdesi hesabı için kutu toplam bayt değerini döndürür.

  * **`_refresh_table(self)`**
    * **İşlevi:** Aktif görünüm, arama, uzantı filtresi ve sıralamayı uygulayarak tabloyu ve KPI kartlarını günceller.

  * **`_update_kpis(self, visible_count)`**
    * **İşlevi:** Kutu toplamı, en büyük uzantı, filtrelenen ve seçili özet kartlarını ve alt bilgi barını günceller.
    * **Parametreler:**
      * `visible_count`: Performans limiti dahilinde tabloda fiilen listelenen satır adedi.

  * **`_get_selected_records(self)`**
    * **İşlevi:** Tabloda seçili satırlara karşılık gelen aktif görünüm kayıtlarını döndürür.

  * **`_update_selection_kpi(self)`**
    * **İşlevi:** Tablo seçimi değiştikçe 'Seçilen Öğeler' KPI kartını mükerrer saymadan canlı günceller.

#### Bağımsız Fonksiyonlar

* **`compute_folder_recursive_totals(file_tuples)`**
  * **İşlevi:** Her göreli klasör için alt klasörleri dahil toplam dosya boyutunu (bayt) hesaplar.
  * **Parametreler:**
    * `file_tuples`: Her biri `(göreli_klasör_yolu, bayt_boyutu)` biçiminde dosya bilgilerini içeren ikili demetler dizisini (`Sequence[Tuple[str, int]]`) belirtir.

* **`extract_treemap_box_files(stats, node_info)`**
  * **İşlevi:** Tarama istatistiklerinden seçili TreeMap kutusunun kapsamındaki dosya kayıtlarını üretir.
  * **Parametreler:**
    * `stats`: `scanned_files` dosya listesini barındıran tarama istatistikleri sözlüğünü (`Dict[str, Any]`) belirtir.
    * `node_info`: Seçili TreeMap kutusunun `label`, `is_other`, `top_sub_names` ve `bytes` bilgilerini içeren düğüm sözlüğünü (`Dict[str, Any]`) belirtir.

* **`build_extension_filter_options(records)`**
  * **İşlevi:** Kutu içindeki uzantıları toplam boyuta göre sıralayıp ComboBox seçenek listesi ve eşleşme sözlüğü üretir.
  * **Parametreler:**
    * `records`: Uzantı bazlı adet ve toplam boyut istatistikleri çıkarılacak kutu dosya kayıtları dizisini (`Sequence[Dict[str, Any]]`) belirtir.

* **`filter_and_sort_box_files(records, query, ext_filter, sort_col, sort_reverse)`**
  * **İşlevi:** Dosya kayıtlarını uzantı filtresi ve arama sorgusuna göre süzüp belirtilen sütuna göre sıralar.
  * **Parametreler:**
    * `records`: Süzülecek ve sıralanacak kutu dosya kayıtları dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `query`: Dosya adı, klasör, göreli yol ve uzantıda aranan düz metin terimlerini veya `*`/`?` içeren glob desenini (`str`, varsayılan `""`) belirtir.
    * `ext_filter`: Sadece eşleşen uzantıdaki kayıtları bırakmak için kullanılan uzantı kodunu (`str`, varsayılan `"ALL"` ile filtresiz) belirtir.
    * `sort_col`: Sıralama anahtarını belirleyen sütun kimliğini (`str`, varsayılan `"size_bytes"`; `name`, `folder`, `ext`, `box_pct`, `date`, `sim_status` desteklenir) belirtir.
    * `sort_reverse`: Sıralamanın azalan (`True`) veya artan (`False`) yönde yapılacağını (`bool`, varsayılan `True`) belirtir.

* **`summarize_box_records(all_records, filtered_records, selected_records, box_total_bytes)`**
  * **İşlevi:** Kutu geneli, filtrelenmiş ve seçili dosya kayıtları için KPI özet metriklerini hesaplar.
  * **Parametreler:**
    * `all_records`: Kutu toplamı, dosya sayısı ve en büyük uzantı metriklerinin hesaplandığı tüm dosya kayıtlarını (`Sequence[Dict[str, Any]]`) belirtir.
    * `filtered_records`: Aktif arama ve uzantı filtresinden geçen dosya kayıtları dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `selected_records`: Tabloda seçili durumda olan dosya kayıtları dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `box_total_bytes`: Kayıtların toplam boyutu sıfır olduğunda yüzde hesabı paydası olarak kullanılan yedek kutu bayt değerini (`int`, varsayılan `0`) belirtir.


---

### [ib_treemap_detail_views.py](ib_treemap_detail_views.py)

**Modül Tanımı:** İnteraktif TreeMap detay penceresi için görünüm sabitleri, gruplama, sıralama ve seçim özeti yardımcıları.

#### Bağımsız Fonksiyonlar

* **`get_columns_spec(view_mode)`**
  * **İşlevi:** Seçili görünüm moduna ait sütun tanım demetini döndürür.
  * **Parametreler:**
    * `view_mode`: Sütun tanımları döndürülecek görünüm modunu (`str`; `VIEW_FOLDERS`, `VIEW_EXTENSIONS` veya varsayılan olarak dosya görünümü) belirtir.

* **`group_records_by_folder(records, box_total_bytes, query)`**
  * **İşlevi:** Dosya kayıtlarını alt klasörler dahil özyinelemeli toplam boyut, adet ve baskın uzantıyla gruplar.
  * **Parametreler:**
    * `records`: Üst ve alt klasör düzeyinde özyinelemeli olarak gruplanacak dosya kayıtları dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `box_total_bytes`: Klasör pay yüzdesi hesabında payda olarak kullanılan kutu toplam baytını (`int`, varsayılan `0`; sıfırsa kayıtların toplamı kullanılır) belirtir.
    * `query`: Joker karakter içermeyen arama terimleriyle eşleşen klasör satırlarını öne süzmek için kullanılan metni (`str`, varsayılan `""`) belirtir.

* **`sort_folder_groups(rows, sort_col, sort_reverse)`**
  * **İşlevi:** Alt klasör özet satırlarını belirtilen sütun ve yöne göre sıralar.
  * **Parametreler:**
    * `rows`: Sıralanacak klasör grup özeti sözlükleri dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `sort_col`: Klasör satırlarının sıralanacağı sütun anahtarını (`str`, varsayılan `"size_bytes"`; `folder`, `file_count`, `direct_count`, `box_pct`, `top_ext` desteklenir) belirtir.
    * `sort_reverse`: Klasör gruplarının azalan (`True`) veya artan (`False`) sırada dizileceğini (`bool`, varsayılan `True`) belirtir.

* **`group_records_by_extension(records, box_total_bytes)`**
  * **İşlevi:** Dosya kayıtlarını uzantıya göre toplam boyut, adet, ortalama boyut ve en büyük dosyayla gruplar.
  * **Parametreler:**
    * `records`: Uzantı bazında dosya adedi, toplam/ortalama boyut ve en büyük dosya bilgisine göre gruplanacak kayıtları (`Sequence[Dict[str, Any]]`) belirtir.
    * `box_total_bytes`: Uzantı pay yüzdesi hesabında payda olarak kullanılan kutu toplam bayt değerini (`int`, varsayılan `0`; sıfırsa kayıtların toplamı kullanılır) belirtir.

* **`sort_extension_groups(rows, sort_col, sort_reverse)`**
  * **İşlevi:** Uzantı özet satırlarını belirtilen sütun ve yöne göre sıralar.
  * **Parametreler:**
    * `rows`: Sıralanacak uzantı grup özeti sözlükleri dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `sort_col`: Uzantı satırlarının sıralanacağı sütun anahtarını (`str`, varsayılan `"size_bytes"`; `ext`, `file_count`, `avg_bytes`, `box_pct`, `max_file` desteklenir) belirtir.
    * `sort_reverse`: Uzantı gruplarının azalan (`True`) veya artan (`False`) sırada dizileceğini (`bool`, varsayılan `True`) belirtir.

* **`summarize_selected_view_rows(view_mode, selected_rows, denom_bytes)`**
  * **İşlevi:** Aktif görünümde seçili satırların (mükerrer sayım olmadan) dosya adedini, boyutunu ve payını döndürür.
  * **Parametreler:**
    * `view_mode`: Toplama mantığını belirleyen aktif görünüm modunu (`str`; klasör görünümünde üst klasör kapsamındaki alt klasörler mükerrer sayılmaz) belirtir.
    * `selected_rows`: Toplam dosya sayısı, boyut ve pay yüzdesi hesaplanacak seçili görünüm satırlarını (`Sequence[Dict[str, Any]]`) belirtir.
    * `denom_bytes`: Seçili satırların yüzde payını hesaplamak için kullanılan toplam bayt paydasını (`int`, varsayılan `0`) belirtir.


---

### [ib_treemap_detail_actions.py](ib_treemap_detail_actions.py)

**Modül Tanımı:** İnteraktif TreeMap detay penceresi için dosya açma, sağ tık menüsü ve CSV dışa aktarım modülü.

#### `TreeMapDetailActionsMixin` (Sınıf)

TreeMapDetailDialog için dosya açma, konuma gitme, sağ tık menüsü ve CSV dışa aktarım aksiyonları.

  * **`_open_file_record(self, rec, force_os)`**
    * **İşlevi:** Yerel dosyayı yerleşik görüntüleyicide veya güvenlik onaylı Windows varsayılan uygulamasıyla açar.
    * **Parametreler:**
      * `rec`: Açılacak dosyanın `full_path` ve `name` alanlarını içeren kayıt sözlüğü.
      * `force_os`: Yerleşik editörü atlayıp doğrudan işletim sisteminin varsayılan uygulamasıyla açma bayrağı (varsayılan `False`).

  * **`_navigate_to_record(self, rec, open_new_tab)`**
    * **İşlevi:** Seçili dosya veya klasörün konumuna ana gezgin penceresinde gider.
    * **Parametreler:**
      * `rec`: Hedef konumun çözümleneceği dosya veya klasör kayıt sözlüğü.
      * `open_new_tab`: Hedef klasörün ana gezginde yeni bir sekmede açılıp açılmayacağını belirler (varsayılan `False`).

  * **`_reveal_record_in_explorer(self, rec)`**
    * **İşlevi:** Seçili dosya veya klasörü Windows Gezgini'nde seçili olarak gösterir.
    * **Parametreler:**
      * `rec`: Yerel yolu çözümlenip Windows Gezgini'nde gösterilecek dosya veya klasör kayıt sözlüğü.

  * **`_copy_text_to_clipboard(self, text, status_msg)`**
    * **İşlevi:** Verilen metni panoya kopyalar ve alt bilgi çubuğunda onay mesajı gösterir.
    * **Parametreler:**
      * `text`: Panoya aktarılacak metin içeriği.
      * `status_msg`: Kopyalama sonrasında alt bilgi etiketinde gösterilecek durum mesajı.

  * **`_destroy_context_menu(self)`**
    * **İşlevi:** Açık veya önceki sağ tık bağlam menüsünü güvenli biçimde yok eder.

  * **`_on_tree_right_click(self, event)`**
    * **İşlevi:** Aktif görünüme ve seçime göre tema uyumlu sağ tık bağlam menüsünü açar.
    * **Parametreler:**
      * `event`: Tıklanan satırı ve menü açılış konumunu (`y`, `x_root`, `y_root`) taşıyan Tkinter fare olayı nesnesi.

  * **`_export_current_view_csv(self, only_selected)`**
    * **İşlevi:** Aktif görünümdeki tüm filtrelenmiş veya seçili satırları CSV dosyasına aktarır.
    * **Parametreler:**
      * `only_selected`: `True` ise yalnızca seçili satırları, `False` ise görünümdeki tüm satırları dışa aktarır (varsayılan `False`).

#### Bağımsız Fonksiyonlar

* **`format_sim_status(sim_matched)`**
  * **İşlevi:** Yedekleme simülasyon eşleşme değerini tabloda gösterilecek kısa durum metnine çevirir.
  * **Parametreler:**
    * `sim_matched`: Yedekleme simülasyon eşleşme sonucunu (`Any`; `True` için `"✅ Dahil"`, `False` için `"⛔ Hariç"`, diğer durumlarda `"-"`) belirtir.

* **`build_exclude_mask_for_row(view_mode, rec)`**
  * **İşlevi:** Aktif görünümdeki satır için yedekleme hariç tutma maskesi örneği üretir.
  * **Parametreler:**
    * `view_mode`: Maske biçimini (`klasör\*`, `*.uzantı` veya dosya adı) belirleyen aktif görünüm modunu (`str`) belirtir.
    * `rec`: Hariç tutma maskesi üretilecek satıra ait `folder`, `ext` veya `name` alanlarını içeren kayıt sözlüğünü (`Dict[str, Any]`) belirtir.

* **`resolve_folder_local_path(all_records, folder_rel)`**
  * **İşlevi:** Göreli klasör yoluna karşılık gelen gerçek yerel disk klasör yolunu (varsa) çözümler.
  * **Parametreler:**
    * `all_records`: `full_path` ve `folder` alanlarından yerel disk klasör yolunu çözümlemek için taranan tüm dosya kayıtlarını (`Sequence[Dict[str, Any]]`) belirtir.
    * `folder_rel`: Gerçek yerel disk karşılığı aranan göreli klasör yolunu veya `"(Kök)"` etiketini (`str`) belirtir.

* **`export_rows_to_csv(file_path, view_mode, rows, box_label)`**
  * **İşlevi:** Aktif görünüm satırlarını UTF-8 BOM (Excel uyumlu) ve formül enjeksiyonu korumalı CSV'ye yazar.
  * **Parametreler:**
    * `file_path`: UTF-8 BOM (`utf-8-sig`) ve noktalı virgül ayırıcıyla yazılacak hedef CSV dosya yolunu (`str`) belirtir.
    * `view_mode`: CSV başlıklarını ve satır sütunlarını belirleyen aktif görünüm modunu (`str`; `VIEW_FOLDERS`, `VIEW_EXTENSIONS` veya dosya görünümü) belirtir.
    * `rows`: Formül enjeksiyonuna karşı temizlenerek CSV dosyasına yazılacak satır sözlükleri dizisini (`Sequence[Dict[str, Any]]`) belirtir.
    * `box_label`: Çağrı uyumluluğu için kabul edilen ancak fonksiyon gövdesinde `del` ile kullanılmadan atlanan kutu etiketini (`str`, varsayılan `""`) belirtir.


---

### [ib_test_breadcrumb_bar.py](ib_test_breadcrumb_bar.py)

**Modül Tanımı:** Breadcrumb akıllı kısaltma ve tıklanabilir '...' açılır menüsü için izole regresyon testleri.

#### `TestBreadcrumbLayout` (Sınıf)

compute_breadcrumb_layout saf yerleşim algoritması için birim testleri.

  * **`test_empty_parts_returns_empty_layout(self)`**
    * **İşlevi:** Boş klasör listesinde boş yerleşim döndürüldüğünü doğrular.

  * **`test_short_path_keeps_all_segments_without_ellipsis(self)`**
    * **İşlevi:** Geniş alana sığan kısa klasör yolunda '...' öğesinin oluşturulmadığını doğrular.

  * **`test_deep_path_collapses_middle_and_never_overflows_across_dpi_scales(self)`**
    * **İşlevi:** 9 kademeli derin yolda kökün ve aktif klasörün korunup ara klasörlerin gizlendiğini ve farklı DPI ölçeklerinde taşmadığını doğrular.

  * **`test_very_narrow_width_hides_root_and_truncates_current_safely(self)`**
    * **İşlevi:** Çok dar genişlikte kökün gizlenip ultra dar genişlikte aktif klasör adının kısaltılarak sığdırıldığını doğrular.

  * **`test_long_parent_name_is_truncated_with_flag(self)`**
    * **İşlevi:** Çok uzun bir ara klasör adının karakter sınırına göre kısaltılıp işaretlendiğini doğrular.

  * **`test_single_short_hidden_folder_is_not_hidden_behind_ellipsis(self)`**
    * **İşlevi:** Tek bir kısa ara klasörün '...' arkasına gizlenmeyip doğrudan gösterildiğini doğrular.

#### `TestBreadcrumbWidgetAndMenu` (Sınıf)

render_breadcrumb_bar ve '...' açılır menüsü için gerçek CTk widget testleri.

  * **`_make_dummy_app(self, frame, parts)`**
    * **İşlevi:** Breadcrumb çizimi ve menü etkileşimi için hafif sahte uygulama nesnesi oluşturur.
    * **Parametreler:**
      * `frame`: Breadcrumb öğelerinin içine çizileceği `CTkFrame` kapsayıcı bileşeni.
      * `parts`: Sahte uygulama örneğinin `current_folder_parts` alanına atanacak klasör yolu parçaları listesi.

  * **`test_render_deep_path_creates_clickable_ellipsis_and_overflow_menu(self)`**
    * **İşlevi:** Dar CTkFrame içinde '...' butonunun oluştuğunu ve açılır menüden tıklamanın doğru gezinme derinliğine veya tam yol penceresine gittiğini doğrular.

  * **`test_render_caches_signature_and_rebuilds_when_cleared(self)`**
    * **İşlevi:** Aynı imza için yeniden çizim yapılmadığını, `_last_breadcrumb_sig=None` sonrası yeniden çizildiğini doğrular.

  * **`test_render_empty_parts_shows_default_label(self)`**
    * **İşlevi:** Klasör yolu boşken varsayılan 'Dosyalar ve Klasörler' etiketinin çizildiğini doğrular.

#### Bağımsız Fonksiyonlar

* **`_fake_measure(scale)`**
  * **İşlevi:** Testler için deterministik ve DPI ölçekli metin genişliği ölçüm fonksiyonu döndürür.
  * **Parametreler:**
    * `scale`: Ölçülen karakter genişliklerine uygulanacak DPI ölçek katsayısı (`float`, varsayılan `1.0`).

---

### [ib_test_diff_totals_bar.py](ib_test_diff_totals_bar.py)

**Modül Tanımı:** Güncellenen Dosyalar ve Geri Dön -> Oturumda İşlenenler toplam Python/DOCX satır çubuğu izole testleri.

#### `TestDiffTotalsBar` (Sınıf)

Python ve DOCX toplam satır değişimi özet hesaplama ve arayüz çubuğu testleri.

  * **`test_parse_and_format_total_diff_lines_summary(self)`**
    * **İşlevi:** Fark özet metinlerinin ayrıştırılmasını ve 'Toplam Satırlar > Python: + xxx – xxx   DOCX: + xxx – xxx' biçimini doğrular.

  * **`test_analysis_updated_dialog_displays_total_diff_lines_bar(self)`**
    * **İşlevi:** Güncellenen Dosyalar penceresinde Python ve DOCX toplam satır çubuğunun göründüğünü, Yeni Dosyalar penceresinde gizlendiğini doğrular.

  * **`test_restore_session_processed_displays_and_hides_total_diff_lines_bar(self)`**
    * **İşlevi:** Geri Dön penceresindeki Oturumda İşlenenler modunda toplam satır çubuğunun gösterilip diğer modlarda gizlendiğini doğrular.

#### Bağımsız Fonksiyonlar

* **`_create_minimal_docx(path, paragraphs)`**
  * **İşlevi:** Test için verilen paragraflarla izole ve geçerli bir `.docx` arşivi üretir.
  * **Parametreler:**
    * `path`: Oluşturulacak geçici `.docx` dosyasının hedef dosya yolu (`str`).
    * `paragraphs`: Belge gövdesine `<w:p>` düğümleri olarak yazılacak paragraf metinleri dizisi (`Sequence[str]`).

---

### [ib_test_file_list_sort_filter.py](ib_test_file_list_sort_filter.py)

**Modül Tanımı:** Ana ekran sağ dosya listesi tablosunda sütun sıralamasının filtreleme sırasında korunmasını doğrulayan izole testler.

#### `_DummySortFilterApp` (Sınıf)

Disk, veritabanı ve COM bağlantısı olmadan sağ tablo sıralama ve filtrelemeyi sınayan sahte ana ekran.

  * **`__init__(self, root)`**
    * **İşlevi:** Sahte ana ekranın ağaç/liste `Treeview` bileşenlerini, filtre değişkenini ve sıralama durum alanlarını başlatır.
    * **Parametreler:**
      * `root`: Test `Treeview` bileşenlerinin bağlanacağı Tkinter/CustomTkinter kök penceresi.

  * **`update_selected_count_label(self)`**
    * **İşlevi:** Mixin çağrıları için seçili öğe sayacı güncellemesini no-op olarak karşılar.

#### `TestFileListSortWithFilter` (Sınıf)

Ana ekran sağ tabloda aktif sütun sıralamasının filtre uygulandığında ve temizlendiğinde korunduğunu doğrular.

  * **`_build_sample_items(self)`**
    * **İşlevi:** Farklı tür, boyut ve tarih değerlerine sahip örnek dosya kayıtları listesi üretir.

  * **`test_filter_preserves_active_size_and_date_sort(self)`**
    * **İşlevi:** Boyut ve Tarih sütunlarına göre sıralıyken filtre uygulanınca ve temizlenince sıralamanın bozulmadığını doğrular.

  * **`test_filter_preserves_type_sort(self)`**
    * **İşlevi:** Tür sütununa göre sıralıyken filtre uygulandığında tür, uzantı ve ad sırasının korunduğunu doğrular.

---

### [ib_test_hidden_folder_nav.py](ib_test_hidden_folder_nav.py)

**Modül Tanımı:** Sol ağaçta gizli (nokta ile başlayan) klasörlere sağ tablodan gezinmeyi doğrulayan izole regresyon testleri.

#### `_FakeNavButton` (Sınıf)

Gezinme butonu aktiflik durumunu izole ortamda kaydeden sahte düğme.

  * **`__init__(self)`**
    * **İşlevi:** Sahte gezinme butonunu başlangıçta `"disabled"` durumunda başlatır.

  * **`configure(self, **kwargs)`**
    * **İşlevi:** Düğmeye iletilen yapılandırma argümanları içindeki `state` değerini kaydeder.
    * **Parametreler:**
      * `kwargs`: Widget `configure` çağrısını taklit eden anahtar-değer yapılandırma argümanları (özellikle `state`).

#### `_DummyHiddenFolderApp` (Sınıf)

Gerçek disk, DB ve COM kullanmadan ağaçta gizli klasör gezinmesini sınayan sahte ana ekran.

  * **`__init__(self, root, folders_fs)`**
    * **İşlevi:** Bellek içi klasör haritası, sol/sağ `Treeview` bileşenleri ve sahte gezinme düğmeleriyle test uygulamasını kurar.
    * **Parametreler:**
      * `root`: Test bileşenlerinin ekleneceği Tkinter/CustomTkinter kök penceresi.
      * `folders_fs`: Klasör yolu demetlerini alt klasör adı listelerine eşleyen bellek içi sanal dosya sistemi sözlüğü.

  * **`after(self, _ms, cb)`**
    * **İşlevi:** Zamanlayıcı geri çağrısını test ortamında beklemeden senkron olarak çalıştırır.
    * **Parametreler:**
      * `_ms`: Tk `after` imzasıyla uyumluluk için kabul edilen ancak testte yoksayılan milisaniye gecikmesi.
      * `cb`: Çağrılabilir ise hemen yürütülecek geri çağrı fonksiyonu (varsayılan `None`).

  * **`set_status_text(self, text, max_chars)`**
    * **İşlevi:** Durum çubuğuna gönderilen mesajı doğrulama için `status_messages` listesine kaydeder.
    * **Parametreler:**
      * `text`: Durum çubuğuna yazılmak istenen bildirim metni.
      * `max_chars`: Gerçek ana ekran imzasıyla uyumluluk için kabul edilen maksimum karakter sınırı (`int`, varsayılan `36`).

  * **`set_content_path_label(self, path_str)`**
    * **İşlevi:** İçerik yolu etiketine gönderilen metni doğrulama için `path_labels` listesine kaydeder.
    * **Parametreler:**
      * `path_str`: Gösterilmek üzere iletilen klasör yolu metni.

  * **`invalidate_analysis(self)`**
    * **İşlevi:** Mixin çağrıları için analiz geçersizleştirme işlemini no-op olarak karşılar.

  * **`update_selected_count_label(self)`**
    * **İşlevi:** Mixin çağrıları için seçili öğe sayacı güncellemesini no-op olarak karşılar.

  * **`update_idletasks(self)`**
    * **İşlevi:** Mixin çağrıları için arayüz yenileme isteğini no-op olarak karşılar.

  * **`get_folder_object(self, path_parts)`**
    * **İşlevi:** Verilen yol parçaları sanal dosya sisteminde mevcutsa ilgili klasör anahtarını döndürür.
    * **Parametreler:**
      * `path_parts`: Çözümlenecek klasör yolu segmentleri listesi veya demeti.

  * **`load_folder_contents(self, folder_obj)`**
    * **İşlevi:** Sanal dosya sistemindeki alt klasörleri sağ dosya listesi modeline yükleyip tabloyu yeniden çizer.
    * **Parametreler:**
      * `folder_obj`: İçeriği yüklenecek sanal klasör yolu demeti.

  * **`load_subfolders(self, folder_obj, parent_id)`**
    * **İşlevi:** Nokta ile başlamayan görünür alt klasörleri sol ağaçta ilgili üst düğüm altına ekler.
    * **Parametreler:**
      * `folder_obj`: Alt klasörleri okunacak sanal klasör yolu demeti.
      * `parent_id`: Yeni çocuk düğümlerin ekleneceği sol ağaç (`folder_tree`) üst düğüm kimliği.

  * **`_select_right_row_by_name(self, name)`**
    * **İşlevi:** Sağ dosya listesinde verilen ada sahip satırı seçip odaklayarak satır kimliğini döndürür.
    * **Parametreler:**
      * `name`: Sağ `file_list` tablosunda bulunup seçilecek öğe adı (`str`).

#### `TestHiddenFolderNavigation` (Sınıf)

Sol ağaçta görünmeyen noktalı klasörlerde sağ tablodan gezinme ve koruma davranışlarını doğrular.

  * **`_create_app_with_tree(self, root)`**
    * **İşlevi:** Gizli ve görünür klasörlerden oluşan örnek sanal dosya sistemi ile başlangıç ağaç düğümlerini oluşturur.
    * **Parametreler:**
      * `root`: Sahte test uygulamasının bağlanacağı Tkinter/CustomTkinter kök penceresi.

  * **`test_enter_hidden_folder_from_root_and_project_updates_nav_and_parent_row(self)`**
    * **İşlevi:** Sürücü kökündeki noktalı klasöre çift tıkla girilince Üst Klasör satırının ve `nav_up_btn` düğmesinin aktif kaldığını doğrular.

  * **`test_nested_hidden_subfolder_with_same_name_as_visible_sibling_and_step_up(self)`**
    * **İşlevi:** Gizli klasör içindeki kardeşle aynı adlı alt klasöre girilirken görünür kardeşe sıçranmadığını ve yukarı çıkışta odağın doğru klasöre döndüğünü doğrular.

  * **`test_history_breadcrumb_and_suppressed_async_tree_select(self)`**
    * **İşlevi:** Geri/İleri, breadcrumb ve `navigate_to_path_parts` işlemlerinin gizli yollarda asenkron `TreeviewSelect` olayını bir kez yoksaydığını doğrular.

  * **`test_on_folder_tree_click_returns_to_selected_parent_only_when_needed(self)`**
    * **İşlevi:** Gizli klasördeyken seçili üst düğüme tıklanınca geri dönüldüğünü; ok tıklamasının veya zaten aynı düğümdeyken tıklamanın yoksayıldığını doğrular.

  * **`test_rename_in_hidden_folder_does_not_rename_same_named_visible_sibling_in_tree(self)`**
    * **İşlevi:** Gizli alt klasörde yeniden adlandırmanın sol ağaçtaki aynı adlı görünür düğümü değiştirmediğini doğrular.

---

### [ib_test_treemap_detail.py](ib_test_treemap_detail.py)

**Modül Tanımı:** İnteraktif TreeMap kutusu detay penceresi (Faz 1-3) için saf mantık, görünüm geçişi, aksiyon ve arayüz izole regresyon testleri.

#### `TestTreeMapDetailLogic` (Sınıf)

Saf dosya çıkarma, klasör toplam boyutu, filtreleme, sıralama ve KPI testleri.

  * **`test_scanner_and_extract_box_files_with_recursive_folder_totals(self)`**
    * **İşlevi:** Tarama kayıtlarından seçili kutu dosyalarının ve özyinelemeli klasör toplamlarının doğru üretildiğini doğrular.

  * **`test_compute_folder_recursive_totals_accumulates_ancestors(self)`**
    * **İşlevi:** Alt klasör boyutlarının tüm üst klasörlere eksiksiz eklendiğini doğrular.

  * **`test_filter_sort_extensions_and_summary(self)`**
    * **İşlevi:** Arama (alt metin ve glob), uzantı filtresi, sütun sıralaması ve KPI özet hesaplarını doğrular.

#### `TestTreeMapClickAndDialogUI` (Sınıf)

draw_treemap tek tıklama bağlantısı ve TreeMapDetailDialog CTk arayüz testleri.

  * **`test_draw_treemap_binds_single_click_callback(self)`**
    * **İşlevi:** `draw_treemap` ile çizilen kutulara `<Button-1>` olayının bağlandığını ve doğru `node_info` bilgisinin döndüğünü doğrular.

  * **`test_detail_dialog_populates_sorts_filters_and_updates_kpis(self)`**
    * **İşlevi:** `TreeMapDetailDialog` penceresinin tabloyu sıralı doldurduğunu, klasör toplamını gösterdiğini ve canlı filtrelemeyle KPI'ları güncellediğini doğrular.

  * **`test_detail_dialog_view_switching_and_drill_down(self)`**
    * **İşlevi:** Alt Klasörler / Uzantılar görünüm geçişini ve çift tıklamayla Dosyalar görünümüne inişi (drill-down) doğrular.

#### `TestTreeMapDetailViewsLogic` (Sınıf)

Alt klasör/uzantı gruplama, sıralama ve mükerrer sayım korumalı seçim özeti testleri.

  * **`test_folder_grouping_sorting_and_deduped_selection(self)`**
    * **İşlevi:** `group_records_by_folder` ve `summarize_selected_view_rows` fonksiyonlarının üst ve alt klasör birlikte seçildiğinde mükerrer sayımı önlediğini doğrular.

  * **`test_extension_grouping_and_sorting(self)`**
    * **İşlevi:** `group_records_by_extension` ve `sort_extension_groups` metriklerinin doğru hesaplanıp sıralandığını doğrular.

#### `TestTreeMapDetailActionsLogic` (Sınıf)

Faz 3 saf aksiyon, maske, yerel klasör çözümleme ve CSV dışa aktarım testleri.

  * **`test_format_sim_status_and_exclude_mask(self)`**
    * **İşlevi:** Yedekleme durum rozeti ve görünüm bazlı hariç tutma maskesi üretimini doğrular.

  * **`test_resolve_folder_local_path_for_direct_and_parent_folders(self)`**
    * **İşlevi:** Doğrudan dosya içeren ve yalnızca alt klasörü bulunan klasörlerde yerel yolun doğru çözümlendiğini doğrular.

  * **`test_export_rows_to_csv_all_views_and_formula_sanitization(self)`**
    * **İşlevi:** 3 görünüm için UTF-8 BOM, ';' ayırıcı ve formül enjeksiyonu korumalı CSV üretimini doğrular.

  * **`test_detail_dialog_double_click_right_click_and_csv_export(self)`**
    * **İşlevi:** Dosya çift tıkla açma, sağ tık menüsü, Yedekleme sütunu ve CSV aktarımını CTk penceresinde doğrular.

#### Bağımsız Fonksiyonlar

* **`_scan_sample_tree(tmpdir)`**
  * **İşlevi:** İç içe klasörlerden oluşan geçici bir dizin ağacı kurar ve `PropertiesScanner` ile tarayarak istatistik sözlüğünü döndürür.
  * **Parametreler:**
    * `tmpdir`: Örnek klasör ve dosyaların oluşturulup taranacağı geçici kök dizin yolu (`str`).

---

### [ib_test_usb_session_banner.py](ib_test_usb_session_banner.py)

**Modül Tanımı:** Yedekleme oturumu hedef USB bilgisi kaydı ve Geri Dön alt bilgi şeridi regresyon testleri.

#### `TestUsbSessionBanner` (Sınıf)

Oturum bazlı USB kaydı ve Geri Dön ekranındaki alt şerit renk/metin davranışını doğrular.

  * **`test_collect_and_persist_session_target_usb_info(self)`**
    * **İşlevi:** `start_backup_session` ve `get_profile_backup_sessions` üzerinden hedef USB bilgisinin veritabanında saklandığını doğrular.

  * **`test_build_session_target_banner_colors_for_disconnected_connected_and_local(self)`**
    * **İşlevi:** USB takılı değilken parlak kırmızı (`#dc2626`), takılıyken (`#1b4332`) ve yerel diskte koyu yeşil (`#14532d`) şerit renk/metninin döndüğünü doğrular.

  * **`test_restore_dialog_shows_usb_banner_on_session_select(self)`**
    * **İşlevi:** Geri Dön penceresinde oturum seçildiğinde alt şeridin parlak kırmızı USB uyarısı gösterdiğini doğrular.

  * **`test_v8_database_migrates_to_v9_with_target_usb_info_json(self)`**
    * **İşlevi:** Mevcut v8 veritabanı açıldığında `target_usb_info_json` sütununun otomatik eklendiğini ve şemanın güncellendiğini doğrular.

  * **`test_point_in_time_snapshot_scopes_to_selected_session_drive(self)`**
    * **İşlevi:** Tam Ayna sorgusunun yalnızca seçili oturumun hedef sürücüsündeki kayıtları getirdiğini doğrular.

  * **`test_execute_restore_action_ignores_stale_offline_entries_when_session_drive_online(self)`**
    * **İşlevi:** Seçili oturumun hedef USB diski takılıyken eski çevrimdışı kayıtların Etki Önizleme penceresinin açılışını engellemediğini doğrular.

  * **`test_execute_restore_action_warns_when_selected_session_usb_disconnected(self)`**
    * **İşlevi:** Seçili oturumun kendi hedef USB diski takılı değilse 'Hedef Disk Takılı Değil' uyarısı verildiğini doğrular.

  * **`test_point_in_time_default_scope_excludes_other_sessions_projects(self)`**
    * **İşlevi:** Varsayılan Tam Ayna modunun yalnızca seçili oturumdaki projelerin dosyalarını kapsayıp diğer oturum projelerini dışladığını doğrular.

  * **`test_point_in_time_snapshot_isolates_same_drive_letter_by_usb_key(self)`**
    * **İşlevi:** Aynı sürücü harfini paylaşan farklı USB belleklerde Tam Ayna sorgusunun `usb_key` ile doğru USB oturumlarını ayırdığını doğrular.

  * **`test_point_in_time_snapshot_remaps_drive_letter_when_usb_key_moves(self)`**
    * **İşlevi:** USB belleğin sürücü harfi değiştiğinde Tam Ayna yollarının `usb_key` üzerinden güncel sürücü harfine çevrildiğini doğrular.

---
