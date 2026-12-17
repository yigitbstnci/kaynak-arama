# Kolay kurulum ve sorun giderme

Bu rehber Kaynak Arama 1.0.0 içindir. Önce kökteki
[hızlı başlangıcı](../README.md) uygulayın.

Linux/Windows kurucusu, CPU kullanımı için sabit Torch sürümünü
[PyTorch'un CPU wheel kaynağından](https://download.pytorch.org/whl/cpu/torch/)
kurar; CUDA paketleri gerekmez. macOS normal PyPI paketini kullanır.

| Durum | Yapılacak işlem |
|---|---|
| Python bulunamadı/uyumsuz | Python 3.12 veya 3.13 kurun. Windows'ta `py -3.13`, macOS'ta `python3.13` komutunu deneyin. `kurulum.py --check` kurulum yapmadan sürümü doğrular. |
| Paket/model indirilemiyor | `.kaynak-arama/kurulum.log` dosyasındaki son hatayı kontrol edin. Ağ erişimi veya boş disk alanını düzelttikten sonra aynı kurulum komutunu yeniden çalıştırın. Tamamlanan model dosyaları SHA/boyut doğrulamasıyla yeniden kullanılır. |
| Kurucu mevcut ortamı koruyor | `.venv` başka bir kurucuya aitse silinmez. `--venv "/yeni/ayri/ortam"` ile ayrı konum seçin. |
| Config dosyası bozuk | Dosyayı silmeden `config.eski.json` gibi bir yedek adla yeniden adlandırın; aynı `kurulum.py` komutunu tekrar çalıştırın. Özel `--config` kullandıysanız aynı yolu belirtin. |
| Model dosyaları zaten var | `kurulum.py --e5-model-dir "/e5" --qa-model-dir "/qa" --no-download-models` ile aynı sabit dosyaları doğrulayarak kullanın. Eski bir venv veya PYTHONPATH gerekmiyor. |
| Arşiv farklı uyarısı | Yeni arşivi bilinçli seçiyorsanız `--reconfigure` ekleyin. Eski indeks ve farklı önceki config korunur. |
| Yeni/değişen dosya bulunmuyor | `calistir.py update` çalıştırın. Arama son indeks snapshot'ını kullanır; arka planda dosya izleme yoktur. |
| Ajan araçları görünmüyor | `kaynak-arama connect <istemci>` (veya `agent-config`) çıktısını host'un MCP ayarına ekleyin; [ajan kılavuzundaki](../AGENT_KURULUM.md) sekiz aracı (`preserve_search` dahil) doğrulayın. Skill'i kurmak tek başına MCP bağlantısı kurmaz. |
| INDEX_INCOMPATIBLE | Eski biçim 1 indeks otomatik çevrilmez; `kaynak-arama index` (veya `calistir.py index`) çalıştırın. |
| İlk arama timeout verdi | `kaynak-arama --json search-sessions` ile kimliği bulun; `search-session ID` ile pending/failed ve sayılmış denemeyi kontrol edin. Körlemesine ikinci süreç/oturum açmayın. |
| INVALID_METADATA | Tarih/yan dosya şemasını veya supersedes döngüsünü düzeltin. Araç kaynaklarınızı değiştirmez; önceki indeks korunur. [Metadata rehberi](BAGLAMLI_ARAMA.md). |
| Model kısa yanıt seçmiyor | `results` kaynaklarını yine değerlendirin; `best_answer: null` adayların birlikte yeterli olmadığını ispatlamaz. Model/indeks hatasını yetersiz kanıt kararıyla karıştırmayın. |

Kurulum kontrolü:

```sh
python3 calistir.py --json doctor
python3 calistir.py --json doctor --verify-models
```

İlk aramada uzun bekleme varsa `calistir.py --diagnostics --json search "Sorunuz"`
ile E5/QA aşamalarını stderr'de izleyebilirsiniz; JSON cevabı stdout'ta kalır.
MCP aynı oturumda modelleri yeniden kullanır. CI'nin soğuk başlatma gözlem
sınırı ayarlanabilirdir; bu süre bir ürün gecikme garantisi değildir.

İlk komut bağımlılıkları, konumları, model dosya boyutlarını ve indeksi kontrol
eder; model yüklemez. İkinci komut ek olarak iki modelin dosya SHA256 değerlerini
doğrular. İlk kontrolün `sha256_verified: false` alanı hash doğrulaması yapıldığı
anlamına gelmez. Aramada model yükleyicileri sabit dosyaları doğrular.

Kurucu bir kez çalıştıktan sonra `calistir.py` mevcut kurulumun Python/config
yolunu kullanır. Bulunduğunuz klasörü değiştirmek bağlantıyı bozmaz; kurulum
dizinini sonradan taşımak yeniden kurulum gerektirebilir.

Paket/ortamı koruyup yalnız setup adımını tekrarlamak için `--skip-install`
kullanılabilir. Bu seçenek yalnız bu kurucunun oluşturduğu ortamı kabul eder.
Tamamen çevrimdışı yeni kurulum için uygun platform/Python wheel'leri önceden
hazırlanmış bir klasördeyse `--wheelhouse` ve hazır model dizinleri kullanılabilir.
Wheel klasörünün tam bağımlılıkları içermesi gerekir; kurucu eksik paketi internetten almaz.

Kurulum logu ve yerel config Git'e gönderilmez. Kurucu sistem paketlerini veya
global ajan ayarlarını değiştirmez. MCP sunucusu boşta kalma süresi dolduğunda
yüklü modelleri serbest bırakır; bağlantıyı kapatınca süreç sona erer.
