# E03 0.3.0 kurulum doğrulaması

Bu kayıt yeni kurulumu ve çoklu kaynak çıktısının taşınmasını doğrular.
Eski E03 kalite deneyinin tekrarı veya yeni kişisel arşiv başarısı değildir.

| Gereksinim | Mevcut kanıt |
|---|---|
| Bağımsız kurulum | Gerçek `kurulum.py` yeni `.venv-e03` oluşturdu; paket non-editable olarak kendi site-packages alanından açıldı. `include-system-site-packages=false`; eski main venv/PYTHONPATH bağı yok. |
| İşleyen arama ve MCP | Mac ARM64/Python 3.13.2 üzerinde kurulu paketin gerçek CLI ve MCP çıktıları eşleşti; dört public kaynak, literal alıntı/ofset/hash, ayrı best_answer ve arama öncesi/sonrası kaynak okuma geçti. |
| Ajan kullanımı | Dağıtılan skill doğrulandı. Bağımsız ajan CLI fallback ile gerçek arama ve iki kaynak okuma yapıp kaynaklı cevap verdi; QA reddindeki tamamlayıcı metni de değerlendirdi. |
| Kaynak ve regresyon testleri | Yeni bağımsız ortamın bağımlılıklarıyla kaynak checkout'ta 191 test geçti. Freeze testleri özellikle checkout importunu doğrular; kurulu wheel ayrı uçtan uca kontrol edildi. |
| Windows/Linux yeni kurulum | [Son CI koşusunda](https://github.com/yigitbstnci/kaynak-arama/actions/runs/48800270681) dört kombinasyonun tamamı geçti: Ubuntu/Windows x64 × Python 3.12/3.13. Her birinde temiz kurucu, 191 test, gerçek CLI/MCP ve sıcak tekrar doğrulandı. [Kalıcı özet](../../artifacts/onboarding/ci-summary.json). |
| Repo başlangıcı | Varsayılan main README'sine kullanıcının onayıyla E03 hızlı başlangıç ve ajan kılavuzu bağlantıları eklendi. `3fae995` commit'inde değişen tek dosya README.md; main kodu ve 0.2.0 sürümü korundu. |
| Geçmişin korunması | Yerel hub 28 doğru bağlantı, 541 rapor SHA'sı ve 484 kalıcı corpus kopyası içerir. 1310 tarihi kayıt hash'i değişmedi. Main/E01/E02 checkout ve ortamları taşınmadı. |

[Mac kurulu paket sonucu](../../artifacts/onboarding/installed-macos-arm64.json)
taşınabilir bir yayın kopyasıdır. [Katalog](../../artifacts/onboarding/catalog.json)
özgün ve yayın SHA değerlerini ayırır; bu dosyalar çalıştırılabilir freeze değildir.
[Tam aşama ve sıcak arama kaydı](../../artifacts/onboarding/installed-macos-arm64-diagnostics.json)
CLI çıkış kodunu, her MCP cevabını ve süreleri saklar. Son yerel paketin 26
runtime/resource dosyası kaynak checkout ile birebir karşılaştırılır; kesin
dosya listesi ve SHA değerleri katalogdadır.

Yerel teknik denetimde config JSON türü, skill symlink/junction hedefi ve mevcut
kurulumun model dizinlerini koruması ayrıca kontrol edildi. Hatalar düzeltildi;
bozuk config kurtarması [sorun giderme](../KOLAY_KURULUM.md) rehberindedir.

İlk [CI koşusunda](https://github.com/yigitbstnci/kaynak-arama/actions/runs/48729270556)
Ubuntu'nun iki Python kurulumu geçti. Windows'ta kurulum adımı geçti; test
yardımcılarının UTF-8 varsayımı, açık kalan test SQLite bağlantıları ve metadata
yol ayraçları başarısızlığa yol açtı. Test karşılaştırmaları ve ham kayıtlar
korunarak açık UTF-8, doğru bağlantı kapatma ve yalnız etiketli metadata
yollarında POSIX ayraçları eklendi. İlk başarısızlık kaydı başarılı örnekle
değiştirilmedi; son Windows kontrolleri ayrı kaynak commit'inde doğrulandı.

İkinci [koşuda](https://github.com/yigitbstnci/kaynak-arama/actions/runs/48731154413) Windows 3.12 kurulum/test/gerçek araması geçti. Windows 3.13'te
187 test geçti; kurulu CLI ilk araması 120 saniyelik gözlem sınırında kesildi.
İç aşama kaydı olmadığından neden belirlenmedi. E5/QA aşama günlükleri,
kısmi stdout/stderr ve MCP cevaplarını koruyan tanı kaydı eklendi. CI bekleme
sınırı açıkça 600 saniye olarak kaydedilir; işlevsel kaynak/şema/hash/cevap
kontrolleri korunur. İlk ve sıcak MCP araması ayrı ölçülür; süreler tek koşunun
gözlemidir, evrensel hız veya eski QA-only maliyet ölçümü değildir.

Son koşunun kaynak commit'i `3d1c8faa0c3c6c1c90bd890a5f011558ed4e371c`.
Gözlenen süreler saniye cinsindedir:

| Ortam | Python | CLI süreci | İlk MCP araması | Aynı oturumda sıcak arama |
|---|---:|---:|---:|---:|
| Ubuntu x64 | 3.12 | 10.37 | 9.24 | 2.11 |
| Ubuntu x64 | 3.13 | 11.54 | 10.44 | 2.42 |
| Windows x64 | 3.12 | 17.35 | 21.68 | 3.08 |
| Windows x64 | 3.13 | 17.76 | 21.80 | 2.73 |

CLI süreci import, dosya doğrulama/yükleme, E5 ve QA işini içerir; ilk MCP
arama da model başlangıcını içerir. Sıcak arama aynı sunucu oturumundadır.
Bu dört tekil gözlem makine/Python sürümlerini genel hız sıralamasına sokmaz.
Son Windows 3.13 araması eski 120 saniyelik sınırın içinde tamamlandı;
önceki aşımın kesin nedeni mevcut ilk kayıttan belirlenemiyor. İlk hata
saklandı, son başarı onun yerine yazılmadı.

GitHub artifact'ları süreli tutulur. İş/kurulum sonuçlarının kalıcı özeti ve
dosya digest'leri repodadır; özgün log metinleri yerel hub'ın
`yerel-varliklar/kurulum-dogrulama/` alanında da korunur.

E03 MCP oturumu iki modeli çıkışa kadar tutar. Main 0.2.0'ın 300 saniye idle
işçi davranışının bu endpoint'te doğrulandığı iddia edilmez. QA kararları
semantik doğruluk garantisi değildir; adayları ilişkilendirmek host LLM'nin işidir.
