# Gerçek E5 CPU maliyet araştırması — P07

Kalıcı indeks, ölçülen tekrarlı sorgu yükünde kaynakları her sorguda yeniden
kodlayan tam taramadan belirgin biçimde ucuz çıktı. **Tek sorgu için ilk indeks
kurmanın maliyeti geri kazanılmadı.** Sonuç bu host ve iş yüküyle sınırlıdır;
hipotezin her arşivde veya her kullanımda doğru olduğu ileri sürülmez.

Koşu **8 Aralık 2026, 11:35:40–11:42:14 UTC**, exit **0**, `status: complete`.
[Önceden tanımlı protokol](../MALIYET_PROTOKOLU.md),
[freeze yayın kopyası](../../artifacts/cost-export/freeze.json) ve
[ham ölçümlerin özeti](../../artifacts/cost-export/run/summary.json) ayrıdır.
Operasyonel freeze SHA256:
`02c03613e9fdad396c7423a3f8040f68f77a5932f03578a75889474e05cb16c8`;
ürün commit'i `d4de0e5839687e6bef3f178de7d2c0dc87f9b0cb`, sürüm **0.2.0**.

## Ortam ve yöntem

Mac ARM64, macOS 27.2.1, Python 3.13.0; sekiz mantıksal CPU. PyTorch fiilen
**4 compute / 8 interop thread** kullandı; OMP/MKL/OpenBLAS ortam değişkenleri
ayarlanmamıştı. Bağımlılıklar ve gerçek import dosyaları freeze'e bağlıdır.
Pinned E5-base revision `d128750597153bb5987e10b1c3493a34e5a4502a`, CPU/FP32,
normalize 768 boyut, 60 sözcük / 12 örtüşme, 600 karakter kesit kullanıldı.
Zayıflık eşiği P05 dev freeze'inden **0.8099063634872437** alındı; sonuçlara
bakılarak ayar seçilmedi. Ürünün yeni indeks varsayılanı yine uncalibrated'dır.

N=48/240/480 arşivleri gerçek XQuAD dosyalarıdır; her biri yarı EN, yarı TR.
Dosyalar çoğaltılmadı. Aynı on dev sorgusu için on ısınma, sonra beş turda
50 sıcak ölçüm yapıldı. Tam taramada önceden belirlenen ilk üç sorgu (EN/TR/EN)
her N'de birer kez gerçek kaynak encoding'i yaptı. Dönem hesabındaki sıcak
ortalama aynı üç sorgunun **15** ölçümüdür; 50 sorgunun p50/p95'iyle karıştırılmaz.
Her tam tarama ürünün aynı sıralayıcısını kullandı; SQLite yazmadı.

## Ayrı gerçek işlem süreleri

Bütün değerler saniyedir. İlk indeks süresi model yüklemesini içermez;
soğuk CLI taze süreç/import/model doğrulama ve yükleme/sorgu/çıkışı içerir.

| Dosya | Model yükle | İlk indeks | Update: değişikliksiz | Update: 1 gövde | Update: yaklaşık %10 gövde | Soğuk CLI |
|---|---:|---:|---:|---:|---:|---:|
| 48 | 2.888 | 2.986 | 0.017 | 0.047 | 0.122 | 3.740 |
| 240 | 2.926 | 15.641 | 0.083 | 0.123 | 0.557 | 4.228 |
| 480 | 3.089 | 29.442 | 0.178 | 0.207 | 1.300 | 4.172 |

Yaklaşık %10 senaryosu sırasıyla **5/48 (%10,42), 24/240 (%10), 48/480 (%10)**
dosya değiştirir. Yeni kodlanan farklı parçalar sırasıyla **5, 25, 52**;
dosya sayısı ile parça sayısı aynı sayaç değildir. Değişikliksiz güncellemede
üç N için de kaynak encoding'i **0**, tek gövde değişiminde **1** oldu.
Bütün dosyalar update sırasında yeniden okunur; vektör reuse'u sıfır dosya
okuması veya sıfır SQLite yazımı demek değildir.

Model edinimi bu koşuda tekrarlanmadı. Önceki
[temiz Mac edinme kaydı](../../artifacts/platform/mac-arm64/model-acquisition.json)
**85,540 saniye / 1.134.534.380 bayt / 10 dosya** gösterir; geçmiş ortak maliyettir.
Ayrı yalnız yükleme worker'ı **3,045 saniye** sürdü. Model referansı bırakılıp
GC sonrasında RSS **761,734 MiB** kaldı; nesne silinmesi RAM'in tamamen
bırakıldığı kanıtı değildir. Dört ağır worker'ın exit 0 ile çıkışı
[processes.jsonl](../../artifacts/cost-export/run/processes.jsonl) kaydındadır.
Her soğuk CLI, ilgili ağır worker çıktıktan sonra model yüklememiş dış sürücüden
başlatıldı; CLI süresine son sampler join zamanı eklenmedi.

## Sıcak sorgu ve gerçek tam tarama

| Dosya | Sıcak 50: ort. ms | p50 ms | p95 ms | Eşlenmiş 15: ort. ms | Tam tarama 3: ort. saniye |
|---|---:|---:|---:|---:|---:|
| 48 | 21.404 | 20.725 | 24.494 | 21.272 | 2.932 |
| 240 | 31.343 | 30.883 | 34.935 | 30.901 | 15.519 |
| 480 | 41.574 | 40.704 | 46.315 | 41.005 | 29.363 |

Tam taramaların ham süreleri (saniye):

- **48:** 2.941032, 2.930575, 2.924694.
- **240:** 15.543375, 15.479327, 15.533148.
- **480:** 29.542822, 29.203434, 29.343911.

Her sıcak sorgu yalnız bir query vektörü üretti; kaynak encoding'i sıfırdı.
Her tam tarama sırasıyla **121, 642, 1.243** farklı parça vektörünü yeniden
üretti. Arşivdeki aynı metinli parçanın aynı çağrı içindeki reuse'u korundu;
çağrılar arasında kaynak vektörü tutulmadı.

## Baytlar, disk ve RAM

Aşağıdaki baytlar ham UTF-8 / SQLite sütun payload'udur; **fiziksel disk I/O
ölçülmedi (`unavailable`)**. İşletim sistemi dosya önbelleği temizlenmedi.

| Dosya | Kaynak bayt | İlk indeks mantıksal yazım | İlk indeks disk boyutu | Sıcak sorgu mantıksal indeks okuma | Update mantıksal indeks okuma |
|---|---:|---:|---:|---:|---:|
| 48 | 38,210 | 443,275 | 647,168 | 443,275 | 903,855 |
| 240 | 202,762 | 2,344,714 | 3,170,304 | 2,344,714 | 4,776,548 |
| 480 | 394,594 | 4,543,336 | 6,066,176 | 4,543,336 | 9,254,326 |

Tam taramada kaynak baytları her çağrıda yeniden okunur, indeks okuma/yazma
sıfırdır. Sıcak sorguda kaynak okuma/yazma ve indeks yazma sıfırdır; snapshot
ve vektör checksum doğrulaması için indeks sütunları okunur. Update okuma
sayacı iki snapshot okumasına ek existing-state sorgusunu da içerir. Artımlı
SQLite transaction'ı korunur; tablo payload yazımı bütün snapshot'ı kapsar.
Üç update'in ayrı okuma/yazma/disk ve kaynak baytları ham satırlardadır.

| Dosya | Sıcak yanıt canonical JSON bayt aralığı | Kesit UTF-8 bayt aralığı | N worker operasyonlarında en yüksek örneklenmiş RSS MiB | Soğuk CLI RSS MiB |
|---|---:|---:|---:|---:|
| 48 | 4,876–9,892 | 1,204–2,546 | 1532.05 | 782.38 |
| 240 | 5,014–9,783 | 1,278–2,323 | 2051.44 | 785.97 |
| 480 | 5,119–12,679 | 1,513–2,326 | 1928.84 | 792.58 |

MiB = 1.048.576 bayt. RSS yaklaşık 100 ms aralıkla **tek PID** için `ps`
ile örneklendi; süreç ağacı/toplam benzersiz bellek veya mutlak peak değildir.
Önceki operasyonların allocator etkisi aynı worker'da kalabilir; örnekleme
kısa tepeleri kaçırabilir. N arttıkça peak'in monoton artması beklenemez.
Satırlarda örnek zamanları ve kullanılamayan her örneğin hata nedeni korunur.
Soğuk CLI taşıma stdout boyutları **10.830 / 10.332 / 11.056 bayt**, her
birinin stderr'i 148 bayttır. Bunlar canonical servis JSON boyutundan ayrıdır.

## Kalite eşitliği ve dönem kestirimleri

Üç boyutun her birinde 3 tam tarama, 50 sıcak tekrar, 3×10 update–taze sorgu
çifti ve 1 soğuk CLI karşılaştırıldı. Toplam **252 yanıt çifti** aynı sıra,
kimlik, yol, hash, kesit/ofset, eşleşme alanları ve durumla uyuştu; score
mutlak toleransı **1e-6**. Koordinatörün araç yazarından bağımsız
[ham kayıt/SQL denetimi](../../artifacts/iteration-3/cost-audit.json) **372 yanıt /
1.860 kaynak sonucunu**, bayt sayaçlarını, percentile hesaplarını, 108 dönem
kestirimini ve 26 yayın dosyasının hash bağını doğruladı. Yeni model çıkarımı
veya final sorgu tekrarı yapılmadı. Bu alt arşivler yeni kalite kabulü değildir.

Dönem formülü:
`T_index = load + first_index + U*update + Q*matched_warm_mean`,
`T_scan = load + Q*fullscan_mean`.
Edinme iki stratejiye ortak geçmiş kalemdir, toplama katılmaz. Aşağıdaki
saniyeler **ölçümlerden hesaplanmış kestirimdir**; Q adet çağrının tamamı
çalıştırılmış değildir. Değişim sonrasındaki sorgu süresinin durağan kaldığı
varsayılır. Tam tarama kalıcı indeks tutmadığından ayrıca update maliyeti yoktur.

| Dosya | Q | U=0 indeks / tarama | U=10 yaklaşık %10 update: indeks / tarama |
|---|---:|---:|---:|
| 48 | 1 | 5.895 / 5.820 | 7.118 / 5.820 |
| 48 | 10 | 6.087 / 32.209 | 7.310 / 32.209 |
| 48 | 100 | 8.001 / 296.098 | 9.224 / 296.098 |
| 48 | 1000 | 27.146 / 2934.988 | 28.369 / 2934.988 |
| 240 | 1 | 18.599 / 18.445 | 24.173 / 18.445 |
| 240 | 10 | 18.877 / 158.113 | 24.451 / 158.113 |
| 240 | 100 | 21.658 / 1554.788 | 27.232 / 1554.788 |
| 240 | 1000 | 49.469 / 15521.543 | 55.043 / 15521.543 |
| 480 | 1 | 32.572 / 32.452 | 45.576 / 32.452 |
| 480 | 10 | 32.941 / 296.723 | 45.945 / 296.723 |
| 480 | 100 | 36.632 / 2939.428 | 49.635 / 2939.428 |
| 480 | 1000 | 73.536 / 29366.478 | 86.539 / 29366.478 |

**Q=1** için üç N'de de ilk indeks maliyeti amorti olmadı. Ölçülen gride göre
**Q≥10**, hatta U=10 ve yaklaşık %10 gövde değişimi varken indeksli strateji
daha ucuz kestirildi. U=1 ve U=10'un değişikliksiz/tek gövde seçenekleri dahil
**N başına 36 / toplam 108** kombinasyonun tamamı
[summary.json](../../artifacts/cost-export/run/summary.json) içindedir. Bu grid
arasında kesin evrensel bir başa baş sorgu sayısı çıkarılmadı.

## Geçerlilik ve kanıt sınırları

Tek Mac host üzerinde, önceden görülmüş XQuAD dev kaynak/sorgularıyla bir
seri koşudur. Windows maliyeti, kişisel arşiv başarısı, güven aralığı veya
asgari RAM gereksinimi ölçülmüş sayılmaz. Model/OS cache sıcak olabilir;
termal durum ve diğer süreç etkileri kontrol grubu değildir. `ps` ve sütun
sayaçlarının instrumentation yükü vardır. Worker çıkışı model referansı
silmekten ayrıdır. Düşük gecikme/RAM için yeni bir geçme eşiği konmadı.

Ham 50/15/3 ölçümler ve update kayıtları
[48](../../artifacts/cost-export/run/48/rows.jsonl),
[240](../../artifacts/cost-export/run/240/rows.jsonl),
[480](../../artifacts/cost-export/run/480/rows.jsonl) dosyalarındadır.
[Yayın kataloğu](../../artifacts/cost-export/export-catalog.json) ham dosya SHA/bayt
kimliklerini metadata yol redaksiyonlu kopyalarla eşler; iç artifact hash'leri
**ham** dosyaları tanımlar. Kopyalar operasyonel freeze girdisi değildir.
SQLite/model/corpus kopyaları depoya eklenmedi; özgün yerel kayıtlar korundu.
Bu raporun son teslim içindeki bağımsız incelemesi K22 kapanışından ayrıdır.
