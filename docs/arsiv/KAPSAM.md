# Ürün kapsamı

**Durum:** Kesinleşmiş yol haritasından türetilen devir belgesi. Ürünün
uygulandığını veya kabul kontrollerinin geçtiğini göstermez.

Yetkili ürün planı [YOL_HARITASI.md](YOL_HARITASI.md) dosyasıdır. Bu belge,
planın sınırlarını devralacak ekip için somutlaştırır. Araçların ayrıntılı
davranışı [URUN_SOZLESMESI.md](../URUN_SOZLESMESI.md), tamamlanma kanıtları
[KABUL_VE_TESLIM.md](KABUL_VE_TESLIM.md), mevcut varlıkların köken ve aktarım
bilgileri [TEKNIK_DEVIR.md](TEKNIK_DEVIR.md) üzerinden izlenir.

## 1. Amaç ve kullanıcı akışı

Yereldeki Türkçe ve İngilizce metin arşivinde, bir soruyla ilgili kaynak
dosyalarını bulan; ajan uygulamasından ve LLM sağlayıcısından bağımsız,
kurulabilir ve modüler bir araç teslim edilecek.

1. Kullanıcı, kurulum sırasında model dosyalarını edinir ve aranacak arşiv
   kökünü yapılandırır. Ürün, `.md` ve `.txt` kaynaklarından kalıcı indeks üretir.
2. Kullanıcı ajan uygulamasına arşiviyle ilgili bir soru sorar. Ajan,
   `search_sources(query)` çağrısıyla kaynak arar. Aynı çekirdek CLI ile de
   ajandan bağımsız kullanılabilir.
3. Araç, tüm arşivde arayıp en fazla beş farklı kaynak dosyasını sıralar.
   Yol, kaynak kimliği, puan, kaynakta bulunan kısa kesit ve eşleşme durumu
   döndürür. Kaynak sayısı beşten azsa mevcut adaylar sunulur.
4. Ajan gerekli kaynakları kendi okuyucusuyla veya `read_source(source_id)`
   ile açar. `read_source`, yapılandırılmış arşiv sınırında dosya okur;
   embedding modeli yüklemez.
5. Kaynaklardan cevap üretme ve hangi içeriğe güvenileceğini değerlendirme
   işi bağlamı kullanan LLM'ye aittir. Kaynak arama aracı nihai cevap üretmez.
6. Kullanıcı dosya ekledikten, değiştirdikten, sildikten veya yeniden
   adlandırdıktan sonra `update` işlemini başlatır. Aramalar son başarılı
   indeks durumunu kullanır; güncelleme yapılmadan arşivin tüm değişikliklerini
   içerdiği ileri sürülmez.

Arşiv sorularında arama aracının önce kullanılması, ajan yönergesi ve araç
tanımında açıklanacak. MCP'nin tek başına her istemcinin bu çağrıyı yapmasını
garanti etmediği belgelenecek. Katı yönlendirme gerekiyorsa çağıran uygulama
bunu kendi akışında uygular.

## 2. İlk sürüme dahil işler

| Alan | Teslim edilecek davranış |
|---|---|
| Kaynaklar | Yapılandırılmış arşiv kökü ve izin verilen alt dizinlerdeki `.md` / `.txt` metinleri; aracın kendi indeks ve çıktıları aramaya katılmaz. Dahil/hariç tutma ayrıntıları ürün sözleşmesinde tanımlanır. |
| Diller | Türkçe, İngilizce ve karışık dil içeriği; varsayılan arama hedef dil filtresi olmadan yapılır. |
| Arama | E5-base ile anlamsal kaynak bulma; gerçek kaynak parçalarından dosya sıralaması; en fazla beş farklı dosya. |
| Sonuç açıklaması | Gerçek kısa kaynak kesiti, ofset ve içerik hash'i; varsa birebir metin eşleşmeleri anlamsal aday kesitten ayrı gösterilir. |
| Sonuç politikası | Düşük puan adayları tek başına gizlemez; zayıf eşleşme durumu açıkça belirtilir. Boş arşiv ve hatalı istek açık sonuç/hata verir. |
| Kalıcılık | İndeks diske kaydedilir ve tekrar yüklenir; model ve temsil ayarları indeks kaydıyla ilişkilendirilir. |
| Güncelleme | Kullanıcının başlattığı ekleme, içerik/metaveri değişimi, silme ve yeniden adlandırma; değişmeyen kaynak vektörlerini yeniden kullanma. |
| Model ömrü | Oturum içinde aynı model işçisini kullanma; ayarlanabilir, varsayılan beş dakikalık boşta kalma süresinden sonra kapatma; sonraki aramada yeniden yükleme. |
| Adaptörler | Ortak çekirdeğe dayanan CLI `index`, `update`, `search` işlemleri; yerel `stdio` üzerinden MCP `search_sources` ve `read_source` araçları. |
| Çalışma ortamı | CPU üzerinde Mac ARM64 ve Windows x64; her iki platformda gerçek kurulum ve çalıştırma kanıtı. |
| Doğrulama | XQuAD örnek arşivi, işlevsel kontroller, kalite kabulü, maliyet ölçümleri, gerçek MCP istemcisi testi ve ajan araç kullanım demosu. |
| Teslim | Kurulabilir paket, kurulum/kullanım rehberi, mimari, sınırlamalar, köken/lisans kayıtları ve kriterlere bağlı sonuç raporu. |

## 3. İlk sürümün dışında kalan işler

- Kaynaklardan nihai doğal dil cevabı üretmek, not yazmak/birleştirmek/silmek,
  çelişen kayıtların hangisinin geçerli olduğuna otomatik karar vermek.
- PDF, web veya başka kaynak biçimlerini doğrudan almak; arşiv dışındaki keyfi
  dosyaları okumak; dosya değişikliklerini arka planda otomatik izlemek.
- Reranker, üretken sorgu genişletme, yeni geniş model taraması veya model
  eğitimi. QMD yalnız gerektiğinde başvurulacak mimari referanstır.
- Belirli bir ajan/LLM sağlayıcısına gömülü uygulama, sağlayıcıya özel eklenti,
  ayrı kullanıcı arayüzü veya uzaktan barındırılan arama hizmeti.
- XQuAD başarısından gerçek kişisel arşiv başarısı, diğer dillerde destek veya
  ölçülmemiş donanım/platform uyumluluğu sonucu çıkarmak.

## 4. Kullanıcı kararı olmadan değiştirilmeyecek sınırlar

| Karar | Korunacak sınır |
|---|---|
| Model ve donanım | İlk varsayılan Multilingual E5-base, CPU. Modül ileride değiştirilebilir tasarlanır; bu esneklik ilk sürümde başka modele geçme kararı değildir. |
| Ürün biçimi | Yerel, sağlayıcıdan bağımsız arama çekirdeği; CLI ve MCP birlikte. |
| Kalite hedefi | Karışık arşivde önceden belirlenmiş cevaplanabilir sorgularda Hit@5 ≥ %90. Mevcut veri sürümünde en az 54/60 farklı sorguda isabet. |
| Sonuç güvenilirliği | Kaynakta bulunmayan metin alıntı olarak üretilemez. Benzerlik puanı doğruluk yüzdesi değildir; anlamsal kesit modelin sözcük düzeyindeki gerekçesi sayılmaz. |
| Zayıf eşleşme | Adaylar yalnız düşük puan yüzünden gizlenmez; eski araştırma kabul/ret eşiği ürün politikası olarak alınmaz. |
| Platform kabulü | Mac ARM64 ve Windows x64 gerçek kanıt gerektirir. Eksik platform, tamamlanmış teslim sayılmaz. |
| Araştırma geçmişi | Eski deney, eşik, rapor ve insan katkıları korunur; yeni ürünün çalıştığının kanıtı gibi kullanılamaz. |

Kapsam veya kabul hedefi değişikliği, etkisi ve gerekçesiyle kullanıcıya
sunulacak. Başarısız kontrolü tamamlanmış göstermek için kriter değiştirilmeyecek.

## 5. Modüller ve sorumluluk sınırları

| Modül | Sorumluluk | Sınır |
|---|---|---|
| Kaynak okuyucu | İzin verilen metinleri okumak; gerçek metin, yol ve sürüm bilgisini sağlamak. | Arşiv dışı keyfi okuma veya modelle içerik üretme sunmaz. |
| İndeksleme ve kalıcılık | Parçalama, kaynak vektörleri, dosya/parça eşlemesi, kaydetme/yükleme ve kullanıcı güncellemesi. | Farklı model/temsil uzaylarını aynı indeksmiş gibi kullanmaz; yarım güncellemeyi geçerli indeks diye sunmaz. |
| Arama | Sorguyu kodlamak, hazır kaynak vektörleriyle puanlamak, parçalardan dosya sırası ve gerçek kesit seçmek. | Kaynak vektörlerini her sorguda yeniden üretmez; nihai cevap veya doğruluk olasılığı üretmez. |
| Model işçisi | Ağır modeli yüklemek, tekrar kullanmak, boşta kapatmak ve gerektiğinde yeniden açmak. | Etkin isteği boşta sayıp kapatmaz; yalnız kaynak okumak için yüklenmez. |
| MCP adaptörü | Ortak işlemleri `stdio` araç sözleşmesiyle sunmak. | Ayrı sıralama/kabul algoritması uygulamaz; istemcinin araç seçimini protokol garantisi saymaz. |
| CLI adaptörü | İndeksleme, güncelleme ve sorguyu ajansız çalıştırmak; ortak çıktı sözleşmesini sunmak. | MCP'den farklı ürün mantığı üretmez; tek seferlik çağrıyı sıcak oturum maliyeti gibi ölçmez. |
| Değerlendirme ve teslim | Veri/ayar kimliklerini sabitlemek, kontrolleri çalıştırmak ve kanıtları raporlamak. | Test sonucundan sonra aynı kabul kümesinde hedef/eşik ayarlamaz; çalıştırılmamış kontrolü geçmiş göstermez. |

Ürün sözleşmesindeki maksimum parça puanı, eşit puanda ofset/göreli yol sırası,
ham bayt hash'i ve tamamlanmış snapshot kuralları bu sürümün teknik
başlangıcıdır; yeniden açık karar gibi ele alınmaz. Parça boyutu/örtüşme,
bağımlılık kilidi, sayısal tolerans ve uygulama ayrıntıları yol haritasındaki
kapanma noktalarına kadar gerekçeleri ve etkiledikleri kontrollerle
kaydedilecek. Teknik değişiklik sözleşme ve ayar sürümüyle izlenecek;
onaylanmış ürün yönü ekip tarafından tek taraflı değiştirilmeyecek.

## 6. Başarı ve sınırların yorumu

Kalite kabulü, XQuAD'ın karışık 480 dosyalı örnek arşivindeki kayıtlı sorgularla
sınırlıdır. Bu veri önceden görülmüştür; sonuç yeni bağımsız veya kör doğrulama
olarak sunulmayacak. Aynı dil/diller arası erişim ayrı açıklanacak; dil
kırılımlarına ek %90 geçme şartı konmayacak.

RAM ve gecikme için onaylanmış sayısal geçme sınırı yoktur; ölçüm ve açık
raporlama gereklidir. İndeksli aramanın her kullanım yükünde tam taramadan daha
ucuz çıkması şart değildir. Aynı E5-base puanlayıcısıyla yapılan karşılaştırma,
hipotezin desteklenen ve desteklenmeyen koşullarını doğru gösterecek.

Bu belge yalnız kapsamı tanımlar. Ekibi kurmak, yeni GitHub deposunu açmak,
Agile görevlerini başlatmak ve ürün geliştirmeye geçmek kullanıcının sonraki
giriş maddeleridir; burada gerçekleşmiş sayılmaz.
