# ADR 001 — İlk kalıcı arama çekirdeği

**Durum:** İterasyon 1 uygulama kararı, 7 Aralık 2026. Kalite sonucu değildir.

E5-base/CPU ve ürün sözleşmesi sabittir. Bu karar, ilk ürün indeksinden önce
parçalama, kalıcılık ve sayısal karşılaştırmayı kayıt altına alır.

- Başlangıç parçalama politikası araştırmadaki **60 sözcük / 12 sözcük örtüşme**
  referansıdır. Sözcükler Unicode boşluk dışı aralıklardır; orijinal metin ve
  ofsetler dönüştürülmez. Kesit seçilen parçanın başlangıcından en fazla
  **600 Unicode kod noktası** içerir. Parça–dosya puanı maksimumdur; eşitlikte
  küçük başlangıç ofseti ve sonra POSIX göreli yol sırası kullanılır.
- E5'nin 512 token sınırı korunur. Tek çok uzun sözcük veya çok sayıda subtoken
  içeren parça/sorgu model tarafından bu sınırda kırpılabilir. Gerçek encoder
  kırpılma sayısını bildirir; arama uyarısı ve indeks özeti bunu görünür kılar.
  Bu sınırlama gizlenmez; son test sonucuna bakılarak parça ayarı değiştirilmez.
- Artımlı–taze indeks skor karşılaştırmasının mutlak toleransı **1e-6**'dır.
  Sıra, kaynak kimliği, yol ve kesitler birebir karşılaştırılır. Vektörler CPU'da
  float32 ve L2 normalleştirilmiş olarak saklanır.
- İndeks `index_dir/index.sqlite3` dosyasında tutulur. SQLite **WAL**, tam
  senkronizasyon ve tek `BEGIN IMMEDIATE` yazma transaction'ı kaynakları,
  parçaları, vektörleri ve snapshot metaverisini birlikte yayınlar. Başarısız
  işlem rollback olur; önceki tamamlanmış snapshot korunur. Okuyucu tek read
  transaction'ı içinde tutarlı bir snapshot alır. Başka yazar bekletilmeden
  `INDEX_BUSY` hatası alır. İndeks dosyası/üst dizini symlink olamaz.
- Vektör önbellek anahtarı temsil kimliği ve **parçanın tam özgün metni** ile
  hesaplanır. Değişmeyen veya yeniden adlandırılan kaynak parçaları yeniden
  kodlanmaz. Model, tarama, parça veya normalizasyon uyumsuzluğu açık hatadır.
- Tarama `.md/.txt` uzantılarını büyük/küçük harften bağımsız kabul eder.
  Gizli dosya/dizinler, symlink/junction ve yapılandırılmış indeks alt ağacı
  dışlanır; dışlanan yol ve gerekçe işlem özetindedir. Sıradan `results` veya
  `output` adlı kullanıcı dizinleri isimleri nedeniyle dışlanmaz.
  Tarama politikası `scan_policy` alanında sürüm, uzantılar, gizli yol/bağlantı/
  indeks alt ağacı dışlama ve UTF-8/satır sonu politikasıyla saklanır; ortak
  `schema_version` ile birlikte snapshot hash'ine girer. Yüklemede farklı
  politika sessizce uygulanmaz; `INDEX_INCOMPATIBLE` ve yeniden indeksleme gerekir.
  Açık `build_index` çağrısı tanınan uyumsuz şema sürümü, tarama politikası veya
  format metaverisi bulunan indeksin `metadata`, `documents` ve `vectors`
  tablolarını aynı atomik transaction içinde yeniden kurar; eski sütun düzeni
  korunmak zorunda değildir ve eski vektörler yeniden kullanılmaz. Sorgu/okuma
  ve `update` bu uyumsuzluğu `INDEX_INCOMPATIBLE` ile reddeder. İşlem başarısız
  olursa eski tablo düzeni, metaveri ve vektörler de rollback ile korunur.
  Geçerli bir indekste yalnız model/temsil değiştiğinde açık `build_index`
  yeni vektörleri üretir; başarısız üretim önceki geçerli snapshot'ı korur.
  Modelden bağımsız `read_source`, geçerli indeksin kaynağını okumaya devam eder.
  Tanınamayan/bozuk metaveri otomatik onarılmaz; açık hata olarak kalır.
- Ham dosya baytları UTF-8 çözülür; CRLF ve BOM dahil metin korunur. UTF-8
  çözülemeyen/okunamayan dahil kaynak tüm yazma işlemini başarısız yapar;
  sessiz kısmi indeks başarı gibi sunulmaz.
- İlk zayıflık durumu `uncalibrated`'dır. Geliştirmede seçilip kayıt altına
  alınmış `weak_threshold` verilirse skor altındaki aday `weak`, diğer aday
  `candidate` olur. Aday hiçbir durumda düşük puan nedeniyle gizlenmez.

Gerçek E5 dosyaları paket içindeki pinned model manifestine göre doğrulanır.
Model edinimi ayrı kurulum işlemidir; sorgu veya `read_source` internetten model
indirmez. `read_source` ve indeks katalog okuması encoder/torch import etmez.
Fake encoder testleri E5 kalite veya platform desteği kanıtı olarak sunulmaz.

Ortak API `build_index`, `update_index`, `search_sources`, `read_source` olarak
`service.py` içindedir. Arama özgün sorguyu döndürür; embedding girdisinde yalnız
baş/son boşluklarını kırpar. Bu işlem, model token sınırı ve gerçek encoder'ın
bildirdiği token kesilmesi `warnings` alanında görünür olur. Sonuçlar kalıcı
snapshot'ın metninden çıkarılır; kaynakların aramadan önce değişip değişmediği
iddia edilmez. `read_source` mevcut baytları ayrıca doğrular.

İndeks katalog okuması kaynak/hash ve vektör BLOB hash/boyut tutarlılığını
stdlib ile denetler; numpy ve model importu gerekmez. Arama ayrıca kaydedilmiş
vektörlerin sonlu ve L2 normalleştirilmiş olduğunu kontrol eder. Güncelleme
sırasında encoder hatası `UPDATE_FAILED` ile önceki snapshot korunarak döner;
modelin bulunmaması ve kaynak okuma hataları kendi açık kodlarını korur.
