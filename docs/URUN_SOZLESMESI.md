# Ürün ve araç sözleşmesi

**Sürüm:** 1.0 · **Durum:** Çekirdek arayüz sözleşmesi.
Tarihsel yol haritası, kapsam ve kabul matrisi kayıtları [`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketinde saklanır.

## 1. Ortak çekirdek

CLI ve MCP aynı çekirdeği çağırır. MCP'nin ilk taşıması yerel `stdio` olur.
Arşiv kökü ve indeks konumu kurulumda/başlatmada yapılandırılır; araç çağrısı
arşiv dışında bir dosya seçemez. Bir indeks tek arşiv kökünün snapshot'ını tutar.
Başlangıç ürünü `.md` ve `.txt` dosyalarının UTF-8 metnini okur. İçerik
normalleştirilmeden kaynak kesiti ve SHA256 doğrulanır. Desteklenmeyen kodlama,
okunamayan dosya veya bozuk indeks sessizce geçerli başarıya dönüştürülmez.
Hariç tutulan dosyalar ve indeksleme hataları özette görünür olur.

Arama varsayılanı bütün karışık TR/EN arşividir; hedef dil filtresi uygulanmaz.
Sıralama kaynak dosyası düzeyindedir. Bir dosyanın en yüksek puanlı parçası
dosya puanı ve aday kesiti olur; eşit parça puanında küçük başlangıç ofseti
seçilir. Eşit dosya puanında POSIX göreli yolun Unicode sırası kullanılır.
Boş dosya okuma işleminde geçerli olabilir, aramada parçası olmadığı için aday olmaz.

## 2. Kaynak kimliği ve kanıt

- `relative_path`: Arşiv köküne göre POSIX biçiminde yol; `..`, mutlak yol ve
  symlink üzerinden kök dışına çıkış yoktur. Windows'ta da serileştirme `/` kullanır.
- `source_id`: `sha256(relative_path.encode('utf-8')).hexdigest()`. Aynı göreli
  yol içerik değişse de kimliğini korur. Yeniden adlandırma eski kimliğin silinip
  yeni kimliğin eklenmesidir; değişmeyen içeriğin vektörleri yeniden kullanılabilir.
  Kimlikler bağlı oldukları arşiv/indeks bağlamında kullanılır.
- `path`: Çağıranın dosya okuyucusunda kullanabileceği, yapılandırılmış kökün
  altındaki mutlak yol. İndeks başka köke taşınırsa eski makine yolu döndürülmez;
  açık kök yeniden bağlama veya yeniden indeksleme gerekir.
- `content_sha256`: İndekslenmiş dosyanın **ham baytlarının** SHA256 değeri.
  Metin `raw_bytes.decode('utf-8')` ile elde edilir; satır sonları dönüştürülmez.
- Kesit ve birebir eşleşme ofsetleri bu metindeki sıfır tabanlı **Unicode kod
  noktası** indisleridir; başlangıç dahil, bitiş hariçtir. Bayt veya UTF-16
  indisleri değildir. `text[start:end] == excerpt` sağlanır.

Gizli dizinler, symlink dosya/dizinler, indeks ve aracın kendi çalışma çıktıları
varsayılan taramadan çıkarılır. Dışlanan yollar raporlanır. Tarama politikası,
parçalama ve temsil ayarları indeks kimliğinde yer alır; sessizce değişmez.

## 3. `search_sources(query)`

Girdi yalnız `query` metnidir. Boş veya yalnız boşluk içeren metin geçersizdir.
Özgün sorgu döndürülür; embedding için kullanılan kırpma/uzunluk sınırı kaydedilir.
Arama mevcut indeks snapshot'ında yapılır; kaynak değişikliklerini yansıtmak için
kullanıcı `update` çalıştırır. Her aramada bütün kaynakların güncel olduğu iddia edilmez.

Çıktı alanları:

| Alan | Anlam |
|---|---|
| `schema_version` | `1.0`. CLI ve MCP'nin ortak veri sürümü. |
| `status` | `ok` veya `empty_archive`. Sıfırdan az/uydurma kaynak yoktur. |
| `query` | Kullanıcının sorgusu. |
| `snapshot_id` | Aramanın kullandığı değişmez indeks sürümünün kimliği. |
| `results` | En çok beş farklı dosya; mevcut aday sayısı beşten azsa hepsi. |
| `warnings` | Örneğin sorgu kırpılması veya henüz kalibre edilmemiş durum kuralı. |

Her sonuç `source_id`, `relative_path`, `path`, 1'den başlayan kesintisiz `rank`,
sonlu sayısal `score`, `content_sha256`, `excerpt`, `start`, `end`,
`match_status` ve `exact_matches` taşır. Kaynak kimlikleri tekrarlanmaz.
`exact_matches`, kaynakta gerçekten bulunan sorgu terimlerinin `text/start/end`
kanıtlarını taşır; bulunmuyorsa boş liste olur. Bu liste sonuç vermenin şartı değildir.
Anlamsal aday kesit `excerpt` alanındadır; modelin sözcük düzeyinde gerekçesi
veya LLM tarafından üretilmiş açıklama değildir.

`match_status`: `candidate`, `weak` veya `uncalibrated` olabilir. `candidate`
doğru cevap garantisi değildir; `weak` aday listeden çıkarılmaz. Geliştirmede
seçilen durum kuralı ve varsa puan eşiği ayar kimliğiyle kaydedilir, finalden önce
sabitlenir. Eşik seçilene kadar `uncalibrated` kullanılır. Bu durumlar ve skorlar
doğruluk yüzdesi olarak gösterilmez. Araç doğal cevapsızlığı kesin saptadığını
iddia etmez. Boş olmayan aday listesi yalnız düşük puan nedeniyle boşaltılamaz.

`empty_archive`, indeksin aranabilir parçası olmaması demektir. İndeksin
hiç bulunmaması ayrı `INDEX_NOT_FOUND` hatasıdır.

## 4. `read_source(source_id)`

Girdi, bağlı indeksin bildiği kaynak kimliğidir; keyfi dosya yolu değildir.
İşlem modeli yüklemeden kaynak metnini doğrudan okur. Dönen alanlar:
`schema_version`, `status`, `source_id`, `relative_path`, `path`,
`indexed_sha256`, `current_sha256`, `text`.

| `status` | Davranış |
|---|---|
| `current` | Mevcut dosya hash'i indeks kaydıyla aynı; güncel dosya metni döner. |
| `changed` | Mevcut dosya hash'i farklı; **mevcut** metin ve iki hash döner. Eski arama kesiti bu yeni metnin kanıtı sayılmaz; `update` gerektiği bildirilir. |
| `missing` | İndekste bilinen dosya artık yok; `text` ve `current_sha256` null. Eski önbellek metni güncel kaynak gibi verilmez. |

İndekste bilinmeyen kimlik `SOURCE_NOT_FOUND` hatasıdır. Kök dışına çözülme,
symlink veya izin/kodlama sorunu hata olarak döner; dosya okunmuş gösterilmez.
Arama kesiti ile okunan metin yalnız hash'ler aynıysa doğrudan karşılaştırılır.

## 5. Hata ve adaptör davranışı

Alan doğrulaması dışında ortak hata gövdesi
`{schema_version, status: 'error', error: {code, message, retryable}}` biçimindedir.
Kodlar en az şunları kapsar: `INVALID_QUERY`, `INVALID_SOURCE_ID`,
`SOURCE_NOT_FOUND`, `SOURCE_UNREADABLE`, `ARCHIVE_NOT_FOUND`,
`INDEX_NOT_FOUND`, `INDEX_INCOMPATIBLE`, `INDEX_CORRUPT`, `INDEX_BUSY`,
`MODEL_NOT_FOUND`, `MODEL_LOAD_FAILED`, `UPDATE_FAILED`,
`INVALID_ARGUMENTS` (CLI girdi biçimi) ve `INTERNAL_ERROR` (beklenmeyen çalışma hatası).
İç hata/başarısız doğrulama için sahte başarılı sonuç üretilmez.

CLI'nin `index`, `update`, `search` komutları JSON çıktı sunar. İnsan okunabilir
sunum eklenirse ortak JSON alanlarının anlamını değiştirmez. Normal işlem için
çıkış kodu 0, geçersiz girdi için 2, çalışma hatası için 3 kullanılır; loglar
stderr'e gider. MCP, aynı çekirdek gövdesini araç sonucunda sunar; çalışma hatası
`isError` ile belirtilir. `stdio` stdout'una log veya model indirme ilerlemesi yazılmaz.
Protokol düzeyindeki geçersiz istek ile araç çalışma hatası ayrı ele alınır.
Kesin MCP SDK/protokol sürümü adaptör uygulamasında kaydedilir ve gerçek
istemciyle doğrulanır; bu sözleşme bir SDK'nin desteklemediği sürümü destekli saymaz.

## 6. İndeks ve işçi sözleşmesi

İndeks manifesti model adı/revision, backend, dtype, 768 boyutlu E5-base temsili,
normalizasyon, önek sahipliği (`query: ` / `passage: `), parçalama/tarama ayarları,
kaynak hash'leri ve şema sürümünü taşır. Temsil uyumsuzluğunda açık hata ve
yeniden indeksleme gerekir; iki vektör uzayı karıştırılmaz. Başlangıç referansı
CPU/FP32, maskeli mean pooling ve L2 normalizasyondur; tarihsel aktarım kayıtları
[`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketinde bulunur.

Güncelleme tamamlanmadan yeni snapshot etkinleşmez. Kesilen/başarısız güncelleme
önceki geçerli snapshot'ı korur. Bir indeks için aynı anda tek yazar bulunur;
eşzamanlı arama eski veya yeni **tamamlanmış** snapshot'tan birini görür,
yarım güncellemeyi göremez. Yeni yazara açık `INDEX_BUSY` dönüşü verilebilir.
Artımlı ve taze indeks aynı kaynak durumunda aynı sıralama/yol/kesitleri verir;
sayısal skor toleransı final öncesi kaydedilir. Değişmeyen parçalar için
kaynak embedding'leri yeniden üretilmez.

Ağır model işçisi ilk aramada yüklenir, aynı oturumun sonraki aramalarında
yeniden kullanılır. Ayarlanabilir boşta kapanma varsayılanı **300 saniyedir**.
Aktif istek varken kapanmaz. Kapanınca hafif MCP süreci açık kalır; sonraki
aramada işçi yeniden yüklenir. `read_source` bu zamanlayıcıyı modele ihtiyaç
varmış gibi uyandırmaz. Tek seferlik CLI ile oturum içi sıcak arama ayrı ölçülür.

## 7. Değişiklik yönetimi

Bu sözleşmede teknik bir ayrıntı değişirse gerekçe, etkilediği şema, test ve
ayar sürümleri birlikte kaydedilir. Onaylı model, kapsam ve kabul hedefleri
ekip tarafından tek taraflı değiştirilemez. Şema dosyaları `schemas/` altında,
etiketler ve veri kökeni `evaluation/` altında tutulur. Sözleşme–şema tutarlılığı
bağımsız denetimden geçmeden geliştirme işi kabul edilmez.
