# E03 0.3.0 kurulum doğrulaması

Bu kayıt yeni kurulumu ve çoklu kaynak çıktısının taşınmasını doğrular.
Eski E03 kalite deneyinin tekrarı veya yeni kişisel arşiv başarısı değildir.

| Gereksinim | Mevcut kanıt |
|---|---|
| Bağımsız kurulum | Gerçek `kurulum.py` yeni `.venv-e03` oluşturdu; paket non-editable olarak kendi site-packages alanından açıldı. `include-system-site-packages=false`; eski main venv/PYTHONPATH bağı yok. |
| İşleyen arama ve MCP | Mac ARM64/Python 3.13.2 üzerinde kurulu paketin gerçek CLI ve MCP çıktıları eşleşti; dört public kaynak, literal alıntı/ofset/hash, ayrı best_answer ve arama öncesi/sonrası kaynak okuma geçti. |
| Ajan kullanımı | Dağıtılan skill doğrulandı. Bağımsız ajan CLI fallback ile gerçek arama ve iki kaynak okuma yapıp kaynaklı cevap verdi; QA reddindeki tamamlayıcı metni de değerlendirdi. |
| Kaynak ve regresyon testleri | Yeni bağımsız ortamın bağımlılıklarıyla kaynak checkout'ta 191 test geçti. Freeze testleri özellikle checkout importunu doğrular; kurulu wheel ayrı uçtan uca kontrol edildi. |
| Windows/Linux yeni kurulum | Python 3.12/3.13 gerçek kurucu ve CLI/MCP CI matrisi hazırlanmıştır; sonuçları bu kayıt tamamlanırken eklenecek. Mac sonucu Windows/Linux geçişi sayılmaz. |
| Geçmişin korunması | Yerel hub 28 doğru bağlantı, 541 rapor SHA'sı ve 484 kalıcı corpus kopyası içerir. 1310 tarihi kayıt hash'i değişmedi. Main/E01/E02 checkout ve ortamları taşınmadı. |

[Mac kurulu paket sonucu](../artifacts/onboarding/installed-macos-arm64.json)
taşınabilir bir yayın kopyasıdır. [Katalog](../artifacts/onboarding/catalog.json)
özgün ve yayın SHA değerlerini ayırır; bu dosyalar çalıştırılabilir freeze değildir.
[Tam aşama ve sıcak arama kaydı](../artifacts/onboarding/installed-macos-arm64-diagnostics.json)
CLI çıkış kodunu, her MCP cevabını ve süreleri saklar. Son yerel paketin 26
runtime/resource dosyası kaynak checkout ile birebir karşılaştırılır; kesin
dosya listesi ve SHA değerleri katalogdadır.

Yerel teknik denetimde config JSON türü, skill symlink/junction hedefi ve mevcut
kurulumun model dizinlerini koruması ayrıca kontrol edildi. Hatalar düzeltildi;
bozuk config kurtarması [sorun giderme](KOLAY_KURULUM.md) rehberindedir.

İlk [CI koşusunda](https://github.com/yigitbstnci/kaynak-arama/actions/runs/48729270556)
Ubuntu'nun iki Python kurulumu geçti. Windows'ta kurulum adımı geçti; test
yardımcılarının UTF-8 varsayımı, açık kalan test SQLite bağlantıları ve metadata
yol ayraçları başarısızlığa yol açtı. Test karşılaştırmaları ve ham kayıtlar
korunarak açık UTF-8, doğru bağlantı kapatma ve yalnız etiketli metadata
yollarında POSIX ayraçları eklendi. Son Windows sonucu ayrıca doğrulanacaktır;
ilk başarısızlık kaydı başarılı örnekle değiştirilmedi.

İkinci koşuda Windows 3.12 kurulum/test/gerçek araması geçti. Windows 3.13'te
187 test geçti; kurulu CLI ilk araması 120 saniyelik gözlem sınırında kesildi.
İç aşama kaydı olmadığından neden belirlenmedi. E5/QA aşama günlükleri,
kısmi stdout/stderr ve MCP cevaplarını koruyan tanı kaydı eklendi. CI bekleme
sınırı açıkça 600 saniye olarak kaydedilir; işlevsel kaynak/şema/hash/cevap
kontrolleri korunur. İlk ve sıcak MCP araması ayrı ölçülür; süreler tek koşunun
gözlemidir, evrensel hız veya eski QA-only maliyet ölçümü değildir.

E03 MCP oturumu iki modeli çıkışa kadar tutar. Main 0.2.0'ın 300 saniye idle
işçi davranışının bu endpoint'te doğrulandığı iddia edilmez. QA kararları
semantik doğruluk garantisi değildir; adayları ilişkilendirmek host LLM'nin işidir.
