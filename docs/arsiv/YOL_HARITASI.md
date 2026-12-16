# Son yol haritası

**Tarih:** 7 Aralık 2026

**Durum:** Kesinleşmiş ürün planı. Kullanıcının 7 Aralık 2026 tarihli son ortak
anlayış teyidiyle kapsam, aşama sırası ve **Hit@5 ≥ %90** kalite hedefi onaylandı.
Uygulama ve gerçek kontrol sonuçları, ilgili aşamalarda ayrıca kaydedilecek.

**Devir incelemesi:** 7 Aralık 2026. Aşağıdaki belge önceliği ve §7'deki devir
koşulları, kesinleşmiş ürün kararlarını uygulayacak yeni ekip için eklendi.

**Belge önceliği:** Güncel ürün kapsamı ve kabul hedefleri için bu yol haritası
esas alınır. Eski `PROJE_TANIMI.md`, haftalık planlar, araştırma yapılandırmaları
ve karar/devir raporları projenin gelişimini açıklayan tarihsel dayanaklardır.
Bu belgelerdeki açık model seçimi, ertelenmiş MCP, MiniLM önerisi veya eski
kabul/ret politikası yeni ürün kararlarının yerine geçmez. Tarihsel kayıtlar
yeniden yazılmayacak. Yeni ürün sözleşmeleri bu yol haritasına dayanacak;
kapsam veya kabul hedefi değişikliği gerekirse kullanıcıya sunulacak.

## 1. Teslim edilecek sistem

Bir ajan uygulamasına veya LLM sağlayıcısına bağlı olmayan, yerelde çalışan
modüler kaynak arama aracı hazırlanacak.

1. Kullanıcı ajan uygulamasına soru sorar.
2. Ajan uygulaması, arşiv araması için `search_sources` aracını çağırır.
3. Araç ilk beş farklı kaynak dosyasının yolunu ve eşleşme bilgisini döndürür.
4. Ajan dosyaları kendi okuyucusuyla veya `read_source` ile açar.
5. Kaynak içerikleri bağlamı kullanan dil modeline (LLM) verilir; yanıtı LLM üretir.

Arama aracının görevi kaynak bulmaktır. Arşiv sorularında önce bu aracın
kullanılması, ajan tarafındaki araç tanımı ve çalışma yönergesiyle belirtilecek.
MCP protokolü tek başına istemcinin her zaman bu aracı çağırmasını garanti etmez;
katı yönlendirme gereken entegrasyon bunu kendi uygulama akışında sağlamalıdır.

## 2. Kesinleşen kararlar

| Konu | Karar |
|---|---|
| Araştırmanın sınırı | Geniş model taraması kapatıldı. Kalan çalışmalar seçilen sistemin tasarımı ve teslim doğrulamasına odaklanacak. |
| İlk varsayılan model | **Multilingual E5-base**, CPU üzerinde. Model bileşeni ileride değiştirilebilir olacak. |
| Destek hedefi | **Mac ARM64 ve Windows x64**, CPU. Destek ancak gerçek kurulum ve çalıştırmayla doğrulanmış sayılacak. |
| Kaynak önceliği | Orta düzey RAM kullanımı kabul edilebilir. Doğru kaynağı ilk beşe getirmek öncelikli. |
| İlk ürün kalite hedefi | Karışık Türkçe/İngilizce örnek arşivdeki cevaplanabilir referans sorgularında **Hit@5 ≥ %90**. Kullanıcı tarafından onaylandı. |
| Sonuç politikası | Zayıf eşleşmeler yalnız düşük puan nedeniyle gizlenmeyecek; durum belirtilerek adaylar sunulacak. |
| Nihai değerlendirme | Bağlamı kullanan LLM kaynakları değerlendirir. Benzerlik puanı doğruluk yüzdesi olarak sunulmaz. |
| Bağlantılar | Ortak çekirdeğin üzerinde **MCP ve CLI adaptörleri** bulunacak. Belirli bir ajan uygulamasına gömülü tasarım yapılmayacak. |
| Kaynak okuma | `read_source` yalnız mevcut dosya okuma işlevini sunan küçük bir işlem olacak; embedding modeli kullanmayacak. |
| Çalışma ömrü | Aramalar aynı model işçisini kullanabilecek. Boşta kalınca işçi kapatılabilecek, yeni aramada yeniden yüklenecek. |
| Veri | Mevcut **XQuAD** kaynakları örnek arşiv, entegrasyon ve regresyon verisi olarak kullanılacak. |
| QMD | Model adayı değil; gerektiğinde incelenecek mimari referans. |

İlk sürümün `.md/.txt`, Türkçe/İngilizce, kalıcı indeks ve kullanıcı tarafından
başlatılan güncelleme kapsamı korunacak. İlk sürüm için reranker veya üretken
sorgu genişletme eklenmeyecek.

## 3. Modüler yapı ve küçük iş kapsamı

| Bileşen | Sorumluluk |
|---|---|
| Kaynak okuyucu | Yapılandırılmış arşivdeki metin dosyalarını ve gerçek kaynak kesitlerini okumak. |
| İndeksleme | Metni parçalamak, E5-base kaynak vektörlerini üretmek, kaynak/parça bilgileriyle diske kaydetmek. |
| Arama | Soruyu vektörleştirmek, hazır indekste aramak, aynı dosyanın parçalarını birleştirip ilk beş farklı dosyayı sıralamak. |
| Model işçisi | E5-base ve arama için gerekli ağır bileşenleri yüklemek; tekrar sorgularda yeniden kullanmak. |
| MCP adaptörü | Aynı arama ve okuma işlemlerini MCP araçları olarak sunmak. İlk yerel bağlantı taşıması `stdio` olacak. |
| CLI adaptörü | `index`, `update`, `search` işlemlerini ajandan bağımsız çalıştırmak; oturum kullanımını ve testleri desteklemek. |

Mevcut araştırma prototipinin kaynak okuma, parçalama, kalıcılık, sıralama ve
vektör yeniden kullanma parçaları değerlendirilecek. E5-base ile çalışan ürün
çekirdeği, geçmiş deneyleri yeniden yazmadan ayrı ve kurulabilir bir paket
olarak çıkarılacak.

### Araç sözleşmesi

- **`search_sources(query)`**: Varsayılan olarak tüm arşivde arar. Sonuçlar;
  kaynak kimliği, yol, sıra, benzerlik puanı, kaynakta gerçekten bulunan kısa
  kesit ve eşleşme durumunu içerir. Birebir metin eşleşmeleri, anlamsal aday
  kesitten ayrı gösterilir. Kesit için ofset ve içerik hash'i korunur.
- **`read_source(source_id)`**: Yapılandırılmış arşivdeki ilgili kaynağın metnini
  ve yolunu döndürür. Dosya okuma işlevini yeniden kullanır; modeli uyandırmaz.
  Dosya silinmiş veya indekslenenden farklıysa bu durum açıkça bildirilir.

`read_source` için ilk aşamada ek model, özetleme, dönüştürme veya ayrı bir
işleme hattı kurulmayacak. Arşiv kökü dışında keyfi dosya okuma sunulmayacak.

Mevcut proje tanımındaki birebir/anlamsal açıklama gereksinimi, çıktı alanlarıyla
açıkça eşleştirilecek. Kaynakta bulunmayan ifadeler alıntı veya açıklama kanıtı
gibi üretilmeyecek. Anlamsal aday kesit, modelin sözcük düzeyindeki gerekçesi
olarak sunulmayacak.

### Model ve indeksin çalışma ömrü

- Model dosyaları ilk kurulumda indirilir. Kaynak vektörleri ilk indekslemede ve
  değişiklikleri yansıtırken üretilir.
- Arama oturumunun ilk isteğinde model işçisi yüklenir. Sonraki aramalar kaynak
  vektörlerini yeniden üretmeden yalnız sorguyu kodlar.
- **Başlangıç ayarı:** Boşta kalma süresi ayarlanabilir olacak; varsayılanı
  beş dakika olacak. Etkin bir arama sırasında işçi kapatılmayacak.
- Süre dolduğunda ağır işçi kapatılarak belleği serbest bırakılacak. Hafif MCP
  bağlantı süreci oturum boyunca açık kalacak. Yeni arama işçiyi yeniden açacak.
- Tek seferlik CLI çağrısı ile aynı oturumdaki sıcak arama farklı maliyetlerdir;
  ölçümleri ayrı kaydedilecek.
- Arama indeksi son `update` durumunu temsil eder. Dosya değişikliklerini
  indekse yansıtmayı kullanıcı başlatır.

İndeks kaydı; model kimliği ve sürümü, backend, vektör boyutu, normalizasyon ve
parçalama ayarlarını içerecek. Uyumsuz model veya temsil değişikliğinde indeks
yeniden hazırlanacak; farklı vektör uzayları birlikte kullanılmayacak.

## 4. Uygulama sırası ve tamamlanma kanıtları

| Aşama | Çalışma | Tamamlanma kanıtı | Bağımlılık |
|---|---|---|---|
| 1. Ürün sözleşmesi | Kesinleşen ürün kapsamını, araç çıktısını, zayıf eşleşme davranışını ve kabul protokolünü güncel ürün sözleşmesine aktarmak. | İncelenmiş sözleşme; veri, etiket ve ayar kimlikleri; test sonuçları görülmeden belirlenmiş kabul hedefleri. | Plan teyidi tamamlandı. |
| 2. Arama çekirdeği | Yeniden kullanılabilir mevcut parçaları ürün paketine çıkarmak; E5-base, kalıcı indeks, güncelleme ve sıralamayı bağlamak. | CLI üzerinden gerçek `index/update/search` çıktıları; yeniden yükleme, kaynak yolları ve gerçek kesit kontrolleri. | 1. |
| 3. Ajan araçları ve oturum | İnce MCP/CLI adaptörleri, küçük `read_source` işlemi ve model işçisi yaşam döngüsünü tamamlamak. | MCP test istemcisiyle arama → kaynak okuma akışı; CLI ile aynı çekirdeğin kullanılması; sıcak tekrar, boşta kapanma ve yeniden yükleme kontrolleri. | 2 ve araç sözleşmesi. |
| 4. Ürün doğrulaması | Kaynak bulma, karışık dil, dosya yaşam döngüsü, ölçüm ve hedef platform kurulumlarını sınamak. | Aşağıdaki kabul kayıtları ve gerçek Mac/Windows çalıştırma kanıtları. | 2–3. |
| 5. Teslim | Kurulum/kullanım rehberi, mimari açıklama, sınırlamalar, demo ve proje sonuç raporunu tamamlamak. | Temiz ortam kurulum kaydı; ajanın aracı çağırıp dönen kaynağı okuduğu demo; kriterlere bağlı test ve teslim kayıtları. | 4. |

Aşamalar uygulama bağımlılıklarını ve teslim sırasını gösterir.

## 5. Veri ve son kabul protokolü

Örnek arşiv, mevcut `arastirma/otonom-kosu-1/data/corpus/` dizinindeki **240
İngilizce + 240 Türkçe XQuAD paragraf dosyasıdır**. Kişisel not arşivi değildir.
Veri kökeni, kaynak kimlikleri ve lisans/atıf kayıtları korunacak.

İki değerlendirme ayrı tutulacak:

1. **Geçmiş koşulun regresyonu:** Önceden belirlenen hedef dildeki 240/235 aday
   düzeni, eski ölçümlerin yeniden üretimi için kullanılacak.
2. **Ürünün gerçek arama düzeni:** Varsayılan dil filtresi olmadan iki dil birlikte
   aranacak. Aynı paragrafın geçerli çevirileri, sonuçlar görülmeden önce kaynak
   etiketlerinde ilişkilendirilecek. Makale çıkarma kontrolü uygulanırsa ilgili
   makale ailesi iki dilde de dışlanacak. Eski hedef-dil etiketi körlemesine
   yeni karışık aramaya uygulanmayacak.

Bu veri ve önceki sonuçlar görülmüştür. Tekrar kullanım, yeni bağımsız kalite
doğrulaması veya gerçek kişisel arşiv başarısı olarak raporlanmayacak. Geliştirme
ayarları ile son değerlendirme ayrılacak; nihai sonuçlara bakarak aynı testte
başarı hedefi veya eşik geriye dönük değiştirilmeyecek.

### Kontroller

| Boyut | Kontrol |
|---|---|
| Kaynak bulma | İlk beş farklı dosyada geçerli kaynak bulunması; aynı dil ve diller arası sonuçların ayrı raporlanması. |
| Zayıf eşleşme | Düşük puanlı adayların gizlenmemesi; durumun puandan ve doğruluk olasılığından ayrı tanımlanması. Durum işareti geliştirmede belirlenip son test öncesi sabitlenecek. |
| Boş arşiv / hatalı istek | Açık boş sonuç veya hata; uydurulmuş yol, kaynak veya kesit bulunmaması. |
| Kaynak doğruluğu | Dönen yolun ve kesitin kaynağa ait olması; ofset, hash, sıra ve okunan metnin tutarlılığı. |
| Güncelleme | Ekleme, gövde/metaveri değişimi, silme ve yeniden adlandırma; her durumda artımlı indeksin taze indeksle sıra, skor, yol ve kesit karşılaştırması. |
| Kalıcılık | Kaydet/yükle ve değişikliksiz güncellemede tutarlılık; kaynak vektörlerinin gereksiz yeniden üretilmemesi. |
| Araçlar | MCP ve CLI sonuçlarının aynı çekirdeğe dayanması; `read_source` için model yüklenmemesi; zayıf/eksik kaynak durumlarının açık dönüşü. |
| Yaşam döngüsü | Aynı işçinin tekrar kullanımı, etkin istekte kapanmama, boşta kapanma ve sonraki istekte doğru yeniden yükleme. |
| Platform | Mac ARM64 ve Windows x64 üzerinde gerçek kurulum, indeksleme, sorgu ve kaynak okuma. Çalıştırılmayan ortam geçmiş sayılmayacak. |
| Maliyet | Model yükleme, ilk indeks, güncelleme, soğuk çağrı, sıcak p50/p95, süreç RAM'i ve indeks disk boyutunun ayrı ölçülmesi. Kaynak ve indeks için okunan/yazılan veri miktarı ile döndürülen içerik boyutu da kaydedilecek; mantıksal veri miktarı fiziksel disk I/O'su diye sunulmayacak. |
| Araştırma hipotezi | Aynı E5-base puanlayıcısıyla indeksli arama ve tam taramanın benzer kalite koşulunda toplam maliyet karşılaştırması. Farklı arşiv boyutları, sorgu sayıları ve dosya değişim yükleri kullanılacak; ölçülen işlem maliyetleri ile dönemsel kestirimler ayrı gösterilecek. Yeni model taraması açılmayacak. |

**Onaylanan kabul kararı:** Karışık arşivdeki önceden belirlenmiş cevaplanabilir
referans sorgularında **Hit@5 ≥ %90** ilk ürün kalite hedefidir. Kullanıcı,
7 Aralık 2026'da Q14 yanıtında %90'ı yeterli buldu. Bu bir kabul hedefidir;
üründe elde edilmiş bir sonuç değildir. İşlevsel tutarlılık ve kaynak doğruluğu
kontrollerinin tamamı geçmeli; eksik platform veya kontrol kanıtı açıkça
tamamlanmamış kalmalı.

## 6. İlerleme ve teslim kayıtları

Projenin ilerlemesi, bu yol haritasındaki güncel ürün kapsamı, beş uygulama
aşaması ve kabul kontrollerinin kanıtları üzerinden izlenecek.

- Her aşamada üretilen uygulama, araç çıktısı, test ve ölçüm kayıtları;
  karşıladıkları kabul maddeleriyle birlikte tutulacak.
- Model, araç sözleşmesi, veri ve ayar kararları güncel ürün kapsamına göre
  kaydedilecek. Değişikliklerin gerekçesi ve etkilediği kontroller belirtilecek.
- Geçmiş araştırma çıktıları teknik dayanak olarak korunacak. Araştırmada elde
  edilmiş bir sonuç, yeni ürünün aynı kontrolü geçtiğinin kanıtı sayılmayacak.
- Geçmiş deneyler, dondurulmuş eşikler ve raporlar değiştirilmeden tutulacak.
  Eski `selected-config.json`, E5 + CE5 araştırma prototipine aittir; ürünün
  E5-base yapılandırması ayrı kaydedilecek.
- Teslim durumu, çalışan kurulum ve araç akışı, kaynak doğruluğu, platform
  kontrolleri ve onaylanmış **Hit@5 ≥ %90** hedefinin kanıtlarıyla belirlenecek.

## 7. Yeni ekibe devir koşulları

### Teknik başlangıç noktaları

| Mevcut varlık | Devirde kullanım ve sınırı |
|---|---|
| `arastirma/otonom-kosu-1/src/retrieval.py` | Dosya okuma, gerçek kesit/ofset, parçalama, kalıcılık ve artımlı vektör yeniden kullanımı için incelenecek başlangıç. Ürün davranışları ayrıca doğrulanacak. |
| `arastirma/ortak-karsilastirma-1/encoder_adapter.py` ve `common_index.py` | E5-base kodlama ve dosya sıralama uygulamasının teknik dayanağı. Deney yolları ve hedef dil filtresi ürün varsayılanına taşınmayacak. |
| `arastirma/otonom-kosu-1/data/` | 480 kaynak, sorgular, makale aileleri, kaynak manifesti ve lisans/atıf kayıtları. Yeni karışık-arşiv etiketleri bunlardan türetilecek. |
| `arastirma/ortak-karsilastirma-1/results/a-e5-base.json` | Model seçiminin geçmiş ölçüm dayanağı; yeni ürün kabul sonucu değil. |
| `arastirma/otonom-kosu-1/selected-config.json`, `src/verified_dense.py` ve eski CLI | E5-small + CE5 araştırma düzeni. Hazır ürün yapılandırması olarak alınmayacak; reranker, eski eşik ve düşük puanda sonuç gizleme davranışı taşınmayacak. |

Yeni repo; ürün kodu, belgeler, gerekli test verisi ve köken kayıtlarıyla
başlayacak. Araştırma geçmişi, model ağırlıkları, makineye bağlı mutlak yollar,
geçici çalışma çıktıları ve kişisel agent/harness kurulumu topluca kopyalanmayacak.
Alınan her teknik parçanın kaynağı ve uyarlama gerekçesi devir envanterinde tutulacak.

### Kabul hesabının kesinleştirilmesi

`Hit@5`, ilk beş **farklı dosyadan** en az biri önceden etiketlenmiş geçerli
kaynak olan cevaplanabilir sorgu sayısının tüm cevaplanabilir sorgu sayısına
oranıdır. Beşten az kaynak varsa mevcut kaynaklar döndürülür; boş arşiv ve
kontrollü kaynak çıkarma sorguları bu kalite paydasına katılmaz.

Mevcut son testteki 120 cevaplanabilir kayıt, hedef dil yönleri nedeniyle
tekrarlanan **60 farklı sorgu** içerir: 30 Türkçe ve 30 İngilizce. Yeni karışık
arama kabulünde bu sorgular birer kez çalıştırılacak; aynı paragrafın geçerli
EN/TR kaynakları birlikte pozitif etiketlenecek. Böylece onaylı %90 hedefi,
bu veri sürümünde en az **54/60** isabet demektir. Geliştirme ve seçim
bölümlerindeki farklı sorgu sayıları ayrı ayrı 40'tır. Etiket dönüşümü kaynak
kimliklerini, eski sorgu kimliklerini ve makale ailesi ayrımını koruyacak.

Eski dört hedef dil yönü, tarihsel regresyon düzeninde ayrı raporlanacak.
Karışık arama raporunda sorgu dili ile bulunan geçerli kaynağın dili ayrı
gösterilecek; aynı dil/diller arası isabet açıklanacak. Tek sorgu iki kez
kalite paydasına eklenmeyecek. Dil kırılımlarına ayrıca %90 geçme şartı
getirilmedi. Veri/etiket/ayar kimlikleri sonuçlar üretilmeden dondurulacak;
bu işlem yeni bağımsız veya kör test oluşturmuş sayılmayacak.

### Uygulama öncesinde kapatılacak kararlar

Bunlar yeni ürün yönü seçimi değil, ekibin gerekçesiyle kaydedeceği teknik
kararlardır. Sorumluluklar agent ekibi kurulurken somut görevlere bağlanacak.

| Karar / çıktı | En geç kapanma noktası |
|---|---|
| Sürümlü ortak JSON şeması; kaynak kimliği–göreli yol–XQuAD kimliği eşlemesi; Unicode ofsetleri ve hash'in temsil ettiği dosya sürümü; boş/hatalı istek ve değişmiş/silinmiş kaynak dönüşleri | Ürün sözleşmesi, çekirdek ve adaptör geliştirilmeden önce. |
| Model revision/backend, bağımlılık sürümleri, parçalama, parça puanından dosya puanı, eşit puanda sıralama ve sayısal tolerans | İlk ürün indeksi ve kabul ayarları dondurulmadan önce. |
| Kesilen güncellemede önceki geçerli indeksin korunması; eşzamanlı arama/güncelleme; indeks sürüm uyumsuzluğu ve yeniden kurma davranışı | Kalıcı indeks tesliminden önce. |
| Zayıf eşleşme işaretinin geliştirmede belirlenmesi; adayları gizlemeyen sonuç politikası | Son kabul koşusu öncesinde. |
| Mac ARM64 ve Windows x64 gerçek yürütme ortamı; model edinme/çevrimdışı kullanım; lisans ve atıfların aktarımı | Platform doğrulamasına başlamadan önce. |
| Ajanın arama aracını çağırıp kaynağı okuduğu demo istemcisi ve yeniden üretme adımları | Son teslimden önce. |

RAM ve gecikme için onaylanmış sayısal geçme sınırı bulunmuyor; ölçümler
raporlanacak, geçmiş sonuçlardan yeni teslim eşiği çıkarılmayacak. Windows
veya başka bir zorunlu kontrol çalıştırılamazsa ilgili kriter eksik kalacak;
uyumlu olduğu varsayılarak teslim tamamlandı denmeyecek.

### Yeni ekibin çalışma sınırı ve başlangıç sırası

Mevcut `CALISMA_YONTEMI.md` iki insan katılımcının ders projesi içindir.
Yeni agent ekibinin görev, denetim, birleştirme ve kabul akışı yeni çalışma
alanında ayrıca tanımlanacak. Agentlar insan katılımcıların kişisel kayıtlarını
yazmayacak; eski Issue/PR ve insan katkıları yeni ekibin tamamlanmış işi sayılmayacak.
Kanıtla kabul, aynı PR üzerinde düzeltme ve doğrulanmamış işi kapatmama ilkeleri
yeni akışta da korunacak. Tarih, insan ataması veya ücretli hizmet varsayılmayacak.

Kullanıcının istediği giriş sırası, yukarıdaki beş **ürün geliştirme aşamasından**
ayrı takip edilir: **(1)** bu planın devir eksiklerini tamamlama → **(2)** kapsam,
sözleşme ve teslim dosyaları → **(3)** yeni dizinde özelleşmiş agent ekibi →
**(4)** temiz GitHub deposu ve Agile takip → **(5)** ekibin somut hedef/görev
tanımı → **(6)** hedef üzerinde çalışmaya başlama. Bir giriş maddesinin çıktıları
doğrulanmadan sonrakine geçilmeyecek; ekip kurulması veya görev dosyası yazılması
ürün geliştirme çalışmasının yürütüldüğü anlamına gelmeyecek.

## 8. Dayanaklar

- [Nihai model tablosu](NIHAI_MODEL_TABLOSU.md)
- [Başlangıç proje amacı ve kapsamının devir kaydı](TEKNIK_DEVIR.md)
- [Araştırma prototipinin devir sınırı](TEKNIK_DEVIR.md)
- Ortak karşılaştırma protokolü: kaynak projedeki `arastirma/ortak-karsilastirma-1/protocol.json` (tarihsel).
- [XQuAD veri manifesti](../../fixtures/xquad/manifest.json)
- [Önceki güncelleme doğrulamasının kapsamı](TEKNIK_DEVIR.md)
- [MCP araç çağırma modeli](https://modelcontextprotocol.io/specification/2026-07-28/server/tools#user-interaction-model)
- [MCP yerel stdio taşıması](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)
