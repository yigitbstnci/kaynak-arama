# Mimari ve sınırlar — 0.2.0

Kaynak Arama, yerel Türkçe/İngilizce `.md` ve `.txt` arşivinde ilgili en çok
beş farklı dosyayı bulur. Kalıcı indeksi, gerçek kaynak kesitini ve kaynak
okumayı sağlar. Kaynaklardan nihai cevap üretme işi çağıran ajan/LLM'dedir.
Kurulum için [KURULUM.md](KURULUM.md), MCP bağlantısı için [MCP.md](MCP.md),
alanların kesin anlamı için [ürün sözleşmesi](URUN_SOZLESMESI.md) kullanılır.

## Akış ve modüller

```mermaid
flowchart LR
    CLI[CLI] --> S[Ortak servis]
    HOST[Ajan / host LLM] -->|yerel stdio| MCP[Hafif MCP süreci]
    MCP -->|search_sources| W[Ayrı arama işçisi]
    W -->|search_sources| S
    MCP -->|read_source| S
    S --> DB[(SQLite snapshot)]
    S --> A[Yerel arşiv]
    S -->|index / update / search için gerektiğinde| E[E5-base CPU]
```

Şema çağrı yönlerini gösterir. Aynı servis kodu CLI sürecinde, arama işçisinde
ve modelsiz okuma yapan MCP sürecinde kullanılır; adaptörler ayrı sıralayıcı
uygulamaz. `read_source` model yoluna girmez.

| Modül | Sorumluluk |
|---|---|
| [cli.py](../src/kaynak_arama/cli.py), [mcp_server.py](../src/kaynak_arama/mcp_server.py) | Komut/araç girdisi, JSON ve hata taşıması; MCP stdout'unu protokol için temiz tutma. |
| [service.py](../src/kaynak_arama/service.py) | Ortak `build_index`, `update_index`, `search_sources`, `read_source` API'si; dosya düzeyinde sıralama ve kaynak okuma. |
| [sources.py](../src/kaynak_arama/sources.py) | Arşiv sınırı, UTF-8 ham bayt okuma, SHA256, Unicode kesit ve parçalama. |
| [index.py](../src/kaynak_arama/index.py) | SQLite snapshot'ı, temsil/şema bütünlüğü, tek yazarlı atomik güncelleme ve parça vektörü cache'i. |
| [encoder.py](../src/kaynak_arama/encoder.py) | Sabit dosya hash'leri doğrulanan E5-base; CPU/FP32, 768 boyut, maskeli mean pooling ve L2 normalizasyon. Sorguya `query: `, parçaya `passage: ` öneki bir kez eklenir. |
| [worker.py](../src/kaynak_arama/worker.py) | MCP aramaları için tembel model yükleme, aynı işçiyi yeniden kullanma, seri istekler ve boşta kapanma. |

Parçalar varsayılan olarak **60 sözcük / 12 örtüşme** ile oluşturulur.
Dosyanın en yüksek parça puanı dosya puanıdır; eşit parçada küçük başlangıç
ofseti, eşit dosya puanında POSIX göreli yolun Unicode sırası seçilir.
Kesit en fazla **600 Unicode kod noktasıdır**. Tasarım gerekçeleri
[ADR 001](ADR_001_CEKIRDEK.md) ve [ADR 002](ADR_002_ISCI.md) içindedir.

## Ortak API örneği

Örnek, daha önce CLI veya `build_index` ile oluşturulmuş bir indeks ve
önceden hazırlanmış yerel model kullanır. Yollar örnektir; bu kod
çalıştırılmış demo kaydı değildir.

```python
from kaynak_arama.service import search_sources, read_source

found = search_sources(
    "/tam/yol/indeks",
    "Yerel depolama için hangi veritabanı seçildi?",
    model_dir="/tam/yol/sabit-e5-base",
)
if found["results"]:
    source = read_source("/tam/yol/indeks", found["results"][0]["source_id"])
    print(source["status"], source["text"])
```

Doğrudan Python `search_sources` çağrısı kendi başına MCP işçi yaşam döngüsü
kurmaz. MCP oturumundaki model yeniden kullanımı `WorkerManager` tarafından
sağlanır. İstemcinin araç yapılandırması [MCP rehberindedir](MCP.md); ajanın
hangi aracı seçeceği host'un yönergesine ve akışına bağlıdır.

## Yerel çalışma ve güncelleme

Bağımlılıklar ve sabit model dosyaları hazır olduğunda indeksleme, güncelleme,
arama ve okuma yerel CPU üzerinde çalışır; arama sırasında model indirilmez.
Paket kurulumu ve `tools/prepare_model.py --download` ayrı edinme adımlarıdır;
indirme açıkça ağ kullanır. `--verify-only` yerel dosyaları doğrular.
LLM'nin çalıştığı yer ve kaynağı başka bir sağlayıcıya gönderip göndermemesi
seçilen host'a bağlıdır; yerel retrieval host LLM'nin de çevrimdışı çalıştığını
garanti etmez.

Bir indeks tek yapılandırılmış arşiv köküne bağlıdır. Yalnız UTF-8 `.md/.txt`
dosyaları taranır; PDF/web alımı, otomatik OCR ve dosya izleyicisi yoktur.
Gizli yollar, symlink/junction ve yapılandırılmış indeks ağacı dışlanır;
kök dışına okuma engellenir. Desteklenmeyen kodlama/okuma hatası açık hata
üretir. Kaynak baytları, CRLF ve BOM dahil dönüştürülmez; ofsetler sıfır
tabanlı Unicode kod noktalarıdır: `text[start:end] == excerpt`.

Kullanıcı dosya ekledikten, değiştirdikten, sildikten veya yeniden
adlandırdıktan sonra **`update` çalıştırır**. Arama son tamamlanmış
snapshot'ı kullanır; her aramada bütün kaynakların güncelliğini taramaz.
Güncelleme tek transaction ile yayımlanır; hata/kesilme önceki geçerli
snapshot'ı korur. Aynı indeksin ikinci yazarı `INDEX_BUSY` alabilir.
Arşiv kökü/model/temsil uyumsuzluğu açık yeniden indeksleme gerektirir.

`source_id`, göreli yolun UTF-8 SHA256'sıdır. Aynı yoldaki içerik değişikliği
kimliği korur; yeniden adlandırma yeni kimlik üretir. `read_source` mevcut
dosyayı modeli yüklemeden okur: hash eşitse `current`, farklıysa **mevcut
metin ve iki hash ile `changed`**, silinmişse null metin/güncel hash ile
`missing` döner. Değişmiş metin eski arama kesitini doğrulamaz; güncel arama
sonucu için `update` gerekir.

## Model, işçi ve cache maliyeti

E5 girdisinin üst sınırı önek ve özel token'lar dahil **512 token**dır.
60 sözcük her metinde 512 token'ın altında kalma garantisi vermez; uzun
sorgu/parça kırpılabilir. Gerçek kırpılma sayısı indeks özetinde, sorgu
kırpılması yanıttaki uyarılarda görünür olur.

Her MCP sunucusu kendi tek arama işçisini oluşturur; aramalar kilitle
sıralanır. İlk gerekli arama modeli yükler, sıcak aramalar aynı çocuğu
kullanır. Etkin/kuyrukta kabul edilmiş istek varken boşta kapanmaz.
Varsayılan **300 saniye** boşta kalınca ağır çocuk kapanır, hafif MCP süreci
açık kalır; sonraki arama modeli yeniden yükler. `read_source` bu işçiyi
başlatmaz veya boşta süresini uzatmaz. Birden fazla MCP sunucusu açılması
birden fazla model süreci oluşturabilir; süreçler arasında global model
paylaşımı uygulanmaz. Gerçek 300 saniye kanıtı [MCP doğrulamasındadır](DOGRULAMA_MCP.md).

SQLite indeksi kaynak metnini, parça eşlemesini, model/ayar kimliğini ve
vektörleri tutar. Cache anahtarı temsil ve parçanın tam özgün metnine
bağlıdır; değişmeyen parçalar yeniden kodlanmaz. Tek 768 boyutlu float32
vektörün ham payload'u **3.072 bayttır**; SQLite, kaynak metni ve metaveri
boyutu buna eklenir. Arama her çağrıda snapshot'ı okur/doğrular ve bütün
indeksli parçaları puanlar. Modelsiz `read_source` da indeks bütünlüğü için
vektör BLOB checksum'larını denetler; model yüklenmemesi sıfır dosya/CPU
maliyeti anlamına gelmez. Soğuk CLI süreçleri MCP'nin sıcak işçisini kullanmaz.

Bu tasarım açıklaması RAM/gecikme veya ekonomik üstünlük ölçümü değildir.
[Gerçek maliyet sonucu](MALIYET_SONUCLARI.md) ve
[gerçek ajan demosu](AJAN_DEMOSU.md) ayrı kanıtlarla raporlanır;
[maliyet protokolü](MALIYET_PROTOKOLU.md) sonuçların yerine geçmez.

## Skor, kalite ve platform kapsamı

Varsayılan `weak_threshold=None` olduğundan yeni indekste `match_status`
**`uncalibrated`** olur. Kaydedilmiş bir eşik verilirse `score < t` → `weak`,
diğer sonuçlar `candidate` olur; düşük puan tek başına adayı gizlemez.
Puan doğruluk olasılığı/yüzdesi, `candidate` de doğru cevap garantisi değildir.
P05'in dev'de seçilmiş eşiği standart kurulumun varsayılanına otomatik taşınmaz.

[Kalite koşusunda](KALITE_SONUCLARI.md) 480 karışık XQuAD dosyasında 60 farklı
pozitif sorgunun 60'ında ilk beşte bilinen geçerli kaynak bulundu; hedef en az
54/60'tı. Aynı dil/diller arası isabetler ve 240/235 kaynaklı tarihsel panel
ayrı raporlanır. Veri ve eski sonuçlar önceden görülmüştür; yeni kör/bağımsız
test veya kişisel arşiv başarısı iddiası yoktur. Çeviriler aynı soru ailelerini
paylaşır, bilinen pozitifler eksiksiz ilgililik yargısı değildir. Karışık dev
eşiği tarihsel diller arası pozitiflerin 45/60'ını weak işaretlemiştir; adaylar
korundu. Kontrollü makale çıkarma doğal cevapsızlığın kanıtı değildir.

[Gerçek temiz kurulumlar](PLATFORM_DOGRULAMA.md), **Mac ARM64 / Python 3.13.0**
ve **Windows x64 / Python 3.13.17** üzerinde 114'er kontrolle kaydedilmiştir.
Python paket aralığı [pyproject.toml](../pyproject.toml) içinde `>=3.12,<3.14`
olarak tanımlıdır; **Python 3.12 için gerçek temiz kurulum kanıtı yoktur**.
Linux için gerçek ürün/platform kabulü yapılmış sayılmaz; ilk sürüm hedefleri
Mac ARM64 ve Windows x64'tür. Kalite ve platform kayıtları K20/K21 veya tüm
[K01–K22 teslim kapılarının](KABUL_VE_TESLIM.md) tamamlandığı anlamına gelmez.

## Köken, lisans ve atıf

- **Model:** [sabit model manifesti](../src/kaynak_arama/model_spec.json) ve
  [köken/rights kaydı](../provenance/e5-base.json), E5-base revision'ını,
  dosya hash'lerini ve upstream MIT beyanını taşır. Ayrı upstream lisans
  dosyası bulunmadığı kayıtta açıkça belirtilir; yeni bir lisans dosyası
  uydurulmaz. Model ağırlıkları ürün deposuna dahil değildir.
- **Veri:** [XQuAD kökeni](../fixtures/xquad/provenance.json),
  [atıf/dönüşüm notu](../fixtures/xquad/corpus_license.txt),
  [upstream LICENSE](../fixtures/xquad/raw/xquad/LICENSE) ve
  [CC BY-SA 4.0 metni](../fixtures/xquad/raw/xquad/CC-BY-SA4.0.txt) korunur.
  [Değerlendirme etiketi açıklaması](../evaluation/README.md) dönüşümün
  kimlik/aile ve hash eşlemesini gösterir.
- **Kod:** [teknik devir](TEKNIK_DEVIR.md) ve
  [içe aktarım manifesti](../provenance/import-manifest.json) önceki
  araştırmadan gelen parçaların kökenini izler. [Ana README](../README.md)
  kod için yeni lisans seçilmediğini açıklar; veri lisansı kod lisansı olarak
  uygulanmaz. Bu belge yeni bir kod lisansı seçmez.
