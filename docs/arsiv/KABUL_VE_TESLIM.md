# Kabul ve teslim planı

**Durum:** Çalıştırılacak kontrollerin ve teslim kapılarının tanımı.
Bu belgenin hazırlanması ürünün geliştirildiği veya aşağıdaki kontrollerin
geçtiği anlamına gelmez. Bütün ürün kontrollerinin başlangıç durumu
**Çalıştırılmadı** olarak kaydedilmiştir. Bu tarihsel başlangıç matrisi
korunur; **güncel gerçekleşmiş sonuçlar [NIHAI_SONUCLAR.md](../NIHAI_SONUCLAR.md)**
üzerinden izlenir.

Yetkili plan [YOL_HARITASI.md](YOL_HARITASI.md), kapsam
[KAPSAM.md](KAPSAM.md), araç davranışları
[URUN_SOZLESMESI.md](../URUN_SOZLESMESI.md) içindedir. Teknik köken, veri ve
aktarılacak varlıklar [TEKNIK_DEVIR.md](TEKNIK_DEVIR.md) üzerinden izlenir.

## 1. Kanıt ve durum kuralları

Her kontrol kaydı; kriter kimliği, ürün commit/sürümü, ortam ve CPU mimarisi,
bağımlılık/model revision'ı, veri/etiket/ayar hash'leri, çalıştırma komutu,
gerçek başlangıç zamanı, beklenen ve gerçekleşen davranış ile ham çıktı
bağlantısını içerecek. Yalnız ölçümle ilişkili alanlar kaydedilecek; örneğin
saf dosya okuma kontrolünde modelin yüklenmediği süreç/çağrı kanıtı gösterilecek.

| Durum | Anlamı |
|---|---|
| Çalıştırılmadı | Ürün üzerinde bu kontrol henüz yürütülmedi. Belge veya test kodunun varlığı sonucu değiştirmez. |
| Geçti | Tanımlı senaryo çalıştırıldı ve tüm geçme ölçütleri incelenen kanıtla sağlandı. |
| Düzeltme gerekli | Kontrol çalıştırıldı; en az bir zorunlu davranış karşılanmadı. |
| Doğrulanamadı | Ortam/erişim/kanıt eksikliği nedeniyle sonuç belirlenemiyor. Başarılı kabul edilmez. |

Ürün değişikliği bir kriterin kanıtını geçersiz kılıyorsa ilgili kontrol
yeniden çalıştırılacak. İlgisiz kontroller gerekçesiz tekrar edilmeyecek.
Kabul hedefi veya kapsam değişikliği kullanıcıya sunulacak; başarısız sonucu
geçirmek için kriter geriye dönük değiştirilmeyecek.

## 2. Gereksinim ve kontrol matrisi

| Kimlik | Somut senaryo | Beklenen kanıt ve geçme ölçütü | Başlangıç durumu |
|---|---|---|---|
| K01 — Kaynak sınırı | Arşivde `.md`/`.txt`, kapsam dışı dosya, kendi indeks/çıktı dizini ve kök dışına çıkan yol/bağlantı örnekleriyle indeksleme ve okuma. | İzin verilen kaynaklar sözleşmeye göre dahil; hariç tutulan ve kök dışı içerik okunmamış. Envanter ve okuma testi kayıtlı. | Çalıştırılmadı |
| K02 — Model ve temsil | E5-base CPU ile indeks/sorgu; ardından uyumsuz model veya parçalama/temsil kaydıyla yükleme. | Kullanılan model revision/backend/boyut/normalizasyon/parçalama kayıtlı; uyumsuz temsil sessizce kullanılmıyor, sözleşmedeki yeniden kurma/hata davranışı uygulanıyor. | Çalıştırılmadı |
| K03 — Kalıcılık | İndeks oluştur, süreci kapat, indeksi yeniden yükle ve aynı sorguları çalıştır. | Aynı sürüm ve ayarlarda sıra, yol, kesit ve kaydedilmiş tolerans içindeki skorlar tutarlı; disk indeksi ve yükleme çıktısı erişilebilir. | Çalıştırılmadı |
| K04 — Dosya sıralaması | Aynı dosyanın birden fazla güçlü parçası, eşit skorlu adaylar ve beşten az kaynak bulunan arşivlerde tekrar sorgula. | En fazla beş farklı dosya; yinelenen dosya yok. Dosya puanı maksimum parça puanı; eşit parçada küçük başlangıç ofseti, eşit dosya puanında POSIX göreli yolun Unicode sırası uygulanıyor. Tekrar sırası tutarlı; az adayda uydurulmuş sonuç yok. | Çalıştırılmadı |
| K05 — Kaynak doğruluğu | TR/EN, Unicode karakter ve CRLF dahil farklı satır sonları içeren kaynaklarda sonuç kesiti, ofset, hash, yol ve birebir/anlamsal alanları karşılaştır. | Ham UTF-8 baytlarının SHA256 değeri ve satır sonları dönüştürülmemiş metnin Unicode kod noktası ofsetleri doğru; `text[start:end] == excerpt`. Kesit belirtilen kaynak sürümünde mevcut. Birebir alanlar gerçek eşleşmeleri gösteriyor; anlamsal kesit model gerekçesi veya uydurma alıntı diye sunulmuyor. | Çalıştırılmadı |
| K06 — Zayıf eşleşme | Geliştirmede zayıf olarak belirlenen sorguları, güçlü sorguları ve kontrollü kaynak çıkarma örneklerini çalıştır. | Düşük puan tek başına adayları gizlemiyor; durum işareti kayıtlı geliştirme kuralına uyuyor. Puan doğruluk yüzdesi diye sunulmuyor; eski araştırma eşiği sessizce uygulanmıyor. | Çalıştırılmadı |
| K07 — Boş/hatalı istek | Boş arşiv, boş sorgu, yanlış tür, eksik/bozuk indeks ve bilinmeyen kaynak kimliği ile araçları çağır. | Sözleşmedeki açık boş sonuç veya hata dönüyor; uydurulmuş kaynak/yol/kesit yok. MCP/CLI hata biçimleri kendi taşımasına uygun ve anlamca tutarlı. | Çalıştırılmadı |
| K08 — Güncelleme doğruluğu | Ayrı örneklerde dosya ekle; gövde/metaveri değiştir; sil; yeniden adlandır. Her adımda `update` ile taze indeks üretimini karşılaştır. | Her senaryoda artımlı ve taze indeksin sırası, skoru, yolu ve kesiti kayıtlı toleransla aynı. Silinmiş yol kalmıyor; yeniden adlandırma ve değişmiş kaynak bilgisi doğru. | Çalıştırılmadı |
| K09 — Vektör yeniden kullanımı | Değişikliksiz `update`; sonra yalnız bir kaynak/parça değişikliği; ardından sıcak sorgu tekrarı. | Çağrı/sayaç kanıtı, değişmeyen kaynak vektörlerinin yeniden üretilmediğini gösteriyor. Değişen temsiller yenileniyor; normal sorgu yalnız sorguyu kodluyor. | Çalıştırılmadı |
| K10 — İndeks bütünlüğü | Güncellemeyi kaydetme sırasında kes; arama/güncelleme isteklerini çakıştır; bozuk/yeni sürüm indeksle yeniden aç. | Başarısız güncellemede önceki geçerli snapshot korunuyor; arama yalnız eski veya yeni tamamlanmış snapshot'ı görüyor. Yarım indeks başarıyla sunulmuyor; tek yazar ve açık hata/sürüm politikası uygulanıyor. | Çalıştırılmadı |
| K11 — Kaynak okuma | İşçi kapalıyken `read_source`; ardından dosyayı değiştir/sil ve tekrar oku. | Hash'ler eşitse `current`; farklıysa mevcut metin ve iki hash ile `changed`; silinmişse null metin/güncel hash ile `missing` dönüyor. Eski arama kesiti değişmiş metnin kanıtı sayılmıyor. İşçi/model yüklenmediği ölçülebilir kanıtla görülüyor; arşiv dışı keyfi erişim yok. | Çalıştırılmadı |
| K12 — Adaptör tutarlılığı | Aynı sorgu, indeks ve ayarlarla CLI ve MCP üzerinden arama/okuma; ortak çekirdek çağrılarını izle. | Taşıma alanları dışında aynı anlamlı sonuç; aynı sıralama/politika ve kaynak bilgisi. Ayrı adaptör algoritması yok; karşılaştırma çıktısı kayıtlı. | Çalıştırılmadı |
| K13 — Gerçek MCP istemcisi | Gerçek test istemcisiyle `stdio` oturumu başlat; araç keşfi, `search_sources`, dönen kimlikle `read_source` ve hata senaryosu çalıştır. | İstemci/sunucu sürümü ve protokol alışverişi kayıtlı; araç şemaları doğrulanıyor ve arama → okuma uçtan uca başarılı. Fonksiyonun doğrudan birim çağrısı tek başına bu kriteri geçirmez. | Çalıştırılmadı |
| K14 — İşçi yaşam döngüsü | İlk sorgu, sıcak tekrar, etkin uzun istek sırasında boşta süre kontrolü, boşta kapanma ve sonraki sorguyu izle. | Aynı işçi sıcak çağrılarda kullanılıyor; etkin istekte kapanmıyor; ayarlı boşta süre sonunda kapanıp belleği bırakıyor; sonraki sorgu yeniden yüklenip doğru sonuç veriyor. Varsayılan beş dakika ayrıca doğrulanıyor. | Çalıştırılmadı |
| K15 — Veri ve etiket hazırlığı | XQuAD korpusunu doğrula; eski sorgu yönlerini karışık-arşiv etiketlerine dönüştür; geliştirme/seçim/final ayrımını kontrol et. | 240 EN + 240 TR kaynak; finalde 60, geliştirme ve seçimde ayrı ayrı 40 farklı cevaplanabilir sorgu. Eski kimlikler, geçerli EN/TR kaynakları ve makale aileleri eşlenmiş; veri/etiket/ayar kimlikleri sonuçtan önce dondurulmuş. | Çalıştırılmadı |
| K16 — Ürün kalite kabulü | Dondurulan 60 farklı final sorgusunu hedef dil filtresi olmadan 480 dosyalı arşivde birer kez çalıştır. | İlk beş farklı dosyada geçerli kaynak bulunan sorgu sayısı en az 54: Hit@5 ≥ %90. Ham sorgu sonuçları, etiketler ve hesap erişilebilir; tekrar eden hedef dil kayıtları paydayı şişirmiyor. | Çalıştırılmadı |
| K17 — Dil ve tarihsel regresyon | Karışık sonuçlarda sorgu/kaynak dilini incele; seçilen modelin eski hedef dil 240/235 aday düzenindeki regresyonunu ayrı çalıştır/raporla. | Aynı dil ve diller arası erişim açık; eski dört yön ile yeni karışık kabul sonuçları ayrılmış. Dil kırılımlarına ek %90 şartı yok; eski sonuç yeni ürün kanıtı sayılmıyor. | Çalıştırılmadı |
| K18 — Mac ARM64 | Gerçek Mac ARM64 üzerinde temiz ürün kurulumu, model edinme, indeksleme, arama ve kaynak okuma. | İşletim sistemi/mimari, ortam, komutlar ve çıktılar kayıtlı; CPU üzerinde uçtan uca çalışıyor. Yerel geliştirme ortamının varlığı temiz kurulum kanıtı yerine geçmiyor. | Çalıştırılmadı |
| K19 — Windows x64 | Gerçek Windows x64 üzerinde temiz ürün kurulumu, model edinme, indeksleme, arama ve kaynak okuma. | Windows/mimari ve ortam kaydıyla uçtan uca gerçek çalışma kanıtı. Windows üzerinde gerçekten yürütülen CI/uzak ortam kullanılabilir; yalnız mock veya Mac sonucu bu kriteri geçirmez. | Çalıştırılmadı |
| K20 — Maliyet ve araştırma | Model yükleme, indeks/güncelleme, soğuk/sıcak sorgu ve aynı E5-base ile tam tarama–indeksli arama yüklerini ölç. | Aşağıdaki maliyet protokolünün ölçümleri ve sınırlamaları tam; aynı kalite/iş yükü koşulları açık; hipotezi destekleyen ve desteklemeyen sonuçlar doğru raporlanmış. Onaylanmamış RAM/gecikme geçme eşiği uygulanmıyor. | Çalıştırılmadı |
| K21 — Gerçek ajan demosu | Seçilen bir ajan istemcisine arşiv sorusu sor; arama aracını çağırmasını ve dönen kaynağı okumasını gözle. | İstemci/yönerge/ayar ve araç çağrıları kayıtlı; ajan gerçekten arama → kaynak okuma akışını kullanıyor. K13 test istemcisi kaydı tek başına ajan davranışı kanıtı değildir; MCP'nin her istemciyi zorladığı iddia edilmiyor. | Çalıştırılmadı |
| K22 — Teslim paketi | Ürün paketini rehberle temiz ortamda kur; CLI ve MCP örneklerini yeniden yürüt; belge/köken/sonuç kayıtlarını denetle. | Paket sürümü, kurulum/kullanım rehberi, mimari, sınırlamalar, model/veri/kod köken ve lisans/atıfları, demo ve kriter sonuç raporu erişilebilir ve aynı sürümle tutarlı. Bütün zorunlu kriterler kanıtlı; açık engel yok. | Çalıştırılmadı |

## 3. Kalite kabul hesabı

Bir cevaplanabilir sorgu için ilk beş farklı dosyadan en az biri önceden
belirlenmiş geçerli kaynak kümesindeyse bir isabet sayılır:

`Hit@5 = isabet eden farklı cevaplanabilir sorgu sayısı / farklı cevaplanabilir sorgu sayısı`

Mevcut final bölümündeki 120 pozitif kayıt, 30 Türkçe + 30 İngilizce olmak
üzere 60 farklı sorguyu iki hedef dil yönünde içerir. Karışık aramada her
sorgu bir kez çalıştırılır; aynı paragrafın geçerli EN/TR dosyaları birlikte
pozitif etiketlenir. Geçme ölçütü **en az 54/60**, yani **%90**'dır.

Boş arşiv ve kontrollü kaynak çıkarma sorguları bu paydaya girmez; davranışları
K06/K07 ile incelenir. Çeviri dosyaları sonuç listesinde farklı dosya olarak
bulunabilir; aynı sorgu kalite paydasına tekrar eklenmez. Eski sorgu ve kaynak
kimlikleri yeni etiketlerle eşlenir; makale ailesi ayrımı korunur. Kontrollü
makale çıkarma karışık düzende uygulanırsa aynı makale ailesi iki dilde de
adaylardan çıkarılır.

Geliştirme, seçim ve final görevleri ayrıdır. Zayıf eşleşme işareti ve diğer
ayarlar geliştirme verisinde belirlenir, final öncesinde dondurulur. Başarısız
finalden sonra ayar değişirse aynı veri üzerindeki yeni koşu, önceki sonucun
yerine gizlice yazılmaz; değişiklik ve tekrar kullanım açık raporlanır. Bu
veri önceden görüldüğünden yeni bağımsız veya kör test iddiası yapılmaz.

## 4. Maliyet ve araştırma protokolü

- Model indirme/edinme, model yükleme, ilk indeks, artımlı güncelleme, tek
  seferlik soğuk CLI çağrısı ve aynı oturumdaki sıcak sorgu süreleri ayrılır.
  Sıcak p50/p95 için tekrar sayısı, ısınma ve önbellek politikası kaydedilir.
- CPU ortamı, iş parçacığı ayarları, süreç/süreç ağacı RAM ölçüm sınırı ve
  indeks disk boyutu açıklanır. RAM veya gecikme için yeni sayısal geçme
  sınırı konmaz; tarihsel ölçüm ürünün asgari donanım gereksinimi sayılmaz.
- Kaynak ve indeks için okunan/yazılan veri ile döndürülen içerik boyutu
  ayrı kaydedilir. Mantıksal bayt sayısı fiziksel disk I/O'su diye sunulmaz.
  Ölçülemeyen fiziksel sayaçlar ölçülmüş gibi yazılmaz.
- Tam tarama ile indeksli arama aynı E5-base puanlayıcısı, temsil ve kalite
  koşullarıyla karşılaştırılır. Farklı arşiv boyutları, sorgu sayıları ve
  değişim yükleri sonuçlar görülmeden tanımlanır. Çoğaltılmış/sentetik yükler
  gerçek kişisel arşiv kalitesi olarak sunulmaz.
- Dönem toplamı aynı ölçü birimindeki ilk hazırlık, güncelleme ve sorgu
  maliyetlerinden hesaplanır. Gerçek ölçümler ile sorgu/değişim sayılarına
  dayalı dönemsel kestirimler ayrılır. Hipotezin desteklenmesi zorunlu değil;
  doğru karşılaştırma, kanıt ve sınırların açık raporlanması zorunludur.

## 5. Ürün aşamalarının teslim kapıları

Bu kapılar yol haritasındaki beş **ürün geliştirme aşamasına** aittir.
Kullanıcının altı giriş maddesinin veya bu belgelerin hazırlanmasının
tamamlandığını tek başına göstermez. Aşağıdaki bütün kapılar başlangıçta
**doğrulanmamıştır**.

| Ürün aşaması | Kapının açılması için gerekli çıktı ve kanıt | Sonraki aşamaya etkisi |
|---|---|---|
| 1 — Ürün sözleşmesi | Kapsam, araç çıktı/hata şeması, zayıf eşleşme yaklaşımı, kabul hesabı ve veri dönüşüm planı incelenmiş; uygulanacak veri/etiket/ayar kimliklerini dondurma işlemi tanımlanmış. K15 hazırlığının doğrulama kaydı bulunuyor; henüz oluşmamış sonuç başarılı gösterilmiyor. | Çekirdek ve adaptörler ortak sözleşmeye göre geliştirilebilir. İlk indeks öncesi model/temsil kararları yol haritasındaki kapanma noktasında kaydedilir. |
| 2 — Arama çekirdeği | Kurulabilir çekirdekte gerçek CLI `index/update/search`; K01–K10 için kriterlere bağlı kontrol kayıtları ve açık hataların çözümü. Kalıcılık, gerçek kesit ve artımlı/taze indeks tutarlılığı gösterilmiş. | Araçlar ve oturum, doğrulanmış ortak çekirdeğe bağlanabilir. |
| 3 — Ajan araçları ve oturum | K11–K14 geçmiş; gerçek MCP test istemcisi, CLI/MCP tutarlılığı, modelsiz okuma ve işçi yaşam döngüsü kanıtlı. | Ürün doğrulama koşuları tamamlanabilir. Gerçek ajan demosu K21 son teslimde ayrıca aranır. |
| 4 — Ürün doğrulaması | Nihai sürümde K01–K20 zorunlu kontrolleri geçmiş; K16 en az 54/60; iki platform kanıtı, kaynak doğruluğu ve maliyet raporu tamam. | Son teslim paketine geçilir. Başarısız veya çalıştırılmamış zorunlu kriter kapıyı açık bırakır. |
| 5 — Teslim | K21–K22 ve önceki zorunlu kriterler geçmiş; gerçek ajan demosu, temiz kurulum, dokümantasyon, köken/lisans kayıtları ve sonuç raporu aynı ürün sürümüne bağlı. | Ürün teslim edilmiş sayılabilir; yalnız paket/rapor dosyasının varlığı yeterli değildir. |

Windows ortamının başlangıçta hazır olmaması ilk geliştirme sprintini veya
bağımsız çekirdek işlerini engellemez. Erişim ve yürütme yolu platform
doğrulaması öncesinde somutlaştırılır. Windows kanıtı olmadan K19, dolayısıyla
nihai ürün doğrulama ve teslim kapıları geçmiş sayılamaz.

## 6. Ortak tamamlanma koşulu — Definition of Done

Bir ürün işi veya teslim kapısı ancak aşağıdakilerin tamamı sağlandığında
kapanır:

1. İlişkili kabul kriterleri önceden belirlenmiş; değişiklik çıktısı ve ürün
   sürümü erişilebilir; çalışma kapsamla uyumlu.
2. Gerekli kontroller gerçekten çalıştırılmış; her kriter için ham kanıt,
   değerlendirme ve varsa eksik açıkça kaydedilmiş.
3. İncelemede bulunan düzeltmeler aynı çalışma/PR üzerinden ele alınmış;
   kabulü engelleyen açık problem kalmamış.
4. Kurulum, kullanım, sözleşme veya kökeni etkileyen değişiklikler ilgili
   belgelere yansımış; kullanıcıya ait olmayan insan katkısı uydurulmamış.
5. Kriterlere göre bağımsız inceleme kaydı bulunmuş; birleştirme gerekiyorsa
   gerçek birleştirme ve sonuç durumu doğrulanmış.

Gelecekteki agent/Agile çalışma düzeni bu koşulu somut rollere bağlayacak.
Bu belge agentları görevlendirmez, Issue açmaz ve geliştirme başlatmaz.
