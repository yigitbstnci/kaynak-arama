# P07 — Prospektif maliyet protokolü

**Durum:** Ölçümden önce tanımlanmıştır; gerçek E5 maliyet koşusu henüz
çalıştırılmadı. Araç ve sentetik test sonucu K20'nin geçtiği anlamına gelmez.
Koordinatör kaynak dondurmasını ve bu protokolü inceledikten sonra `run`
çalıştırılabilir. K20 ve [kabul planı §4](arsiv/KABUL_VE_TESLIM.md#4-maliyet-ve-araştırma-protokolü)
esastır. Sonuçlara göre iş yükü veya kabul hedefi değiştirilmeyecek.

## İş yükü ve eşitlik

| Boyut | Ölçümden önce sabit kural |
|---|---|
| Arşivler | N=48, 240, 480. Gerçek XQuAD kaynakları her dilde POSIX göreli yol sırasındaki ilk N/2 dosya; çoğaltma yok. |
| Sorgular | Yalnız `evaluation/queries-dev.jsonl`. Her dilde query_id sırasındaki ilk 5; diller EN/TR iç içe geçirilir. Aynı 10 metin her N için kullanılır. Final/selection sorgu metinleri okunmaz. |
| Sıcak indeksli | Önce 10 sorgunun birer ısınma çağrısı kaydedilir ve p50/p95'e katılmaz. Ardından aynı sırada 5 tur: 50 ölçüm; kaynak kodlama sıfır, her çağrıda yalnız bir sorgu kodlanır. |
| Tam tarama | İlk 3 sabit sorgu (EN, TR, EN), her N'de birer kez: toplam 9 gerçek tam tarama. Her çağrı dosyaları okur, yeniden parçalar, bütün farklı parça metinlerini yeniden kodlar, sonra sorguyu kodlar ve ürünün aynı top-5 sıralayıcısını çağırır. Önceki çağrının kaynak embedding'i kullanılmaz. Model ağırlıkları sıcak kalır. |
| Güncelleme | Aynı başlangıç durumundan üç bağımsız senaryo: değişikliksiz, ilk 1 dosyanın gövdesine sabit satır ekleme, EN/TR yol sıralarını iç içe geçirip ilk ceil(N/10) dosyaya aynı satırı ekleme (%10, N=48 için 5/48). Sonuncusunda gerçek oran da kaydedilir. Her senaryonun snapshot kopyası ölçüm dışında hazırlanır. |
| Dönem | Q=1, 10, 100, 1000; her üç güncelleme türü için U=0, 1, 10. Bunlar ölçülmüş işlem sürelerine bağlı kestirimlerdir; tüm dönemler gerçekten çalıştırılmış sayılmaz. |

Her tam tarama sorgusunun sonucu aynı kaynak durumundaki indeksli sonuçla;
her güncelleme sonrası sonuçlar da aynı durumdan tamamen taze üretilmiş
indeksle karşılaştırılır. Tüm 10 sorguda sıra, kaynak kimliği, yol, ham içerik
hash'i, kesit, Unicode ofseti, literal eşleşmeler ve durum aynı olmalı;
skorların mutlak farkı ≤1e-6 olmalı. Ham yanıtlar saklanır. Bu eşitlik kalite
koşulunun korunmasıdır; küçük alt arşivlerin Hit@5'i veya kişisel arşiv
kalitesi için yeni kabul iddiası değildir.

E5-base pinned revision, CPU/float32/normalize, `query: `/`passage: ` önekleri,
60 kelime/12 örtüşme/600 karakter kesit ürünle aynıdır. Zayıf işareti eşiği
P05 `--quality-freeze` belgesinden alınır; maliyet koşusunda ayar seçilmez.

## Ölçüm sınırı

Model edinme, mevcut Mac temiz kurulum kanıtındaki fresh 1.134.534.380 bayt
indirme kaydı ve başlangıç/bitiş zamanlarından ayrı raporlanır:
[model-acquisition.json](../artifacts/platform/mac-arm64/model-acquisition.json),
[model-preparation.json](../artifacts/platform/mac-arm64/model-preparation.json).
Bu geçmiş platform işlemi P07 koşusunda tekrar indirilmez ve yeni ölçüm gibi
sunulmaz. Model yükleme ayrı taze worker'da `E5Encoder._load()` ile ölçülür;
dosya hash doğrulaması, ağır importlar, tokenizer ve CPU model yüklemesi dahildir.

Her N için taze ayrı süreçte model yüklenir; ilk indeks süresi bu yüklemeyi
içermez. İlk indeks, değişikliksiz/1 dosya/%10 gövde değişimi, sıcak sorgular,
gerçek tam taramalar ve taze indeks eşitlik kontrolleri ayrı kayıtlar üretir.
Soğuk CLI süresi taze `python -m kaynak_arama search` sürecinin başlatılmasından
JSON alınıp süreç çıkışına kadardır: import, model doğrulama/yükleme ve sorgu
dahildir. Sayaç `communicate()` dönüşünde durur; son RSS örneklemesi ve sampler
thread join süresi buna eklenmez. Her N'nin ağır worker'ı çıktıktan sonra,
model runtime'ını import etmemiş dış kontrol süreci CLI'yi başlatır. Başlangıç
indeksi ve kaynakların ilk gövdeleri korunur; aynı snapshot yanıtıyla eşitlik
denetlenir. İşletim sistemi dosya önbelleği temizlenmez; bu bir soğuk süreç
ölçümüdür. Kaynak/indeks/model OS önbelleği sıcak olabilir. Süreler monotonic
`perf_counter`, başlangıçlar UTC ile kaydedilir. İndeksleme ve tam tarama
birbirini izler; sıra etkisi ve termal/diğer süreç etkisi sınırlama olarak kalır.

RAM: `ps -o rss= -p PID` ile her operasyonun başı/sonu ve yaklaşık 100 ms
aralıklarla aynı PID'nin mevcut RSS'i KiB'den bayta çevrilerek örneklenir.
Bu sampled process peak'tir; çok kısa tepeleri kaçırabilir. Süreç ağacı,
paylaşılan sayfaların benzersiz toplamı ve fiziksel bellek basıncı ölçülmez.
`ps` çağrıları ölçümü etkileyebilir. CLI için child PID izlenir; model yüklememiş
kontrol süreci ve `ps` alt süreci sayılmaz. Ağır N worker'ı bu sırada çalışmaz.
Kullanılamayan her örnekte hata türü ve mesajı kaydedilir. Model referansı
bırakılıp `gc.collect()` sonrasında gözlenen RSS ayrı yazılır; allocator/OS
belleği bırakmayabilir. Worker çıkışı doğrulanır; `ru_maxrss` düşüş kanıtı
olarak kullanılmaz. K14'ün boşta model bırakma kanıtı bu ölçümün yerine geçmez.

Baytlar ayrı alanlardır: gerçekten okunan kaynak ham UTF-8 baytları; SQLite
okumalarında yüklenen state/documents/vectors sütun payload'larının mantıksal
baytları, gerçek SQLite cursor `fetchone`/iteration dönüşünde sayılır. Böylece
güncellemenin snapshot okumalarına ek `existing` state sorgusu da dahildir.
Yazılan aynı sütun payload'ları; işlem sonunda indeks dizininin
diskteki dosya boyutları; dönen yanıtın canonical JSON UTF-8 boyutu ve kesit
UTF-8 boyutu. SQLite sayfa/WAL tekrar yazımı, filesystem blokları ve OS cache
isabetleri bu mantıksal sayaçlara dahil değildir. Fiziksel disk I/O sayaçları
**unavailable** olarak açıkça kaydedilir. Soğuk CLI'nin stdout/stderr baytları
gerçek taşıma baytlarıdır; child içinde mantıksal kaynak/indeks sayacı yoktur.

## Aynı sıralayıcı ve ölçüm adaptörü

`tools/measure_costs.py` ürün kodunu değiştirmez. Tam tarama, ürün
`scan_sources`, `index._chunks`, `encode_vectors`, `_snapshot_manifest`
yardımcılarıyla tek sorguluk fresh bellek snapshot'ı üretir. Yalnız o benchmark
sürecinde `service.read_snapshot` geçici olarak bu snapshot'ı verir ve gerçek
`service.search_sources` çağrılır. Puanlama veya top-5 seçimi kopyalanmaz;
SQLite yazımı yapılmaz. `_chunks`/`_snapshot_manifest`
özel API kullanımı ürünün tam aynı parçalama/kimlik ve mantıksal okuma sınırını
korumak içindir; kaynak hash'leri değişirse freeze geçersizdir. Sıcak indeksli
yol normal SQLite okuma/validasyonunu içerir; tam tarama bu disk indeks okuma
maliyetini içermez. Aynı çağrı içindeki aynı parça metinlerinin tek kodlanması
ürünün unique vector key kuralıdır; sorgular arasında kaynak vektör cache'i yoktur.

## Dondurma, komutlar ve kanıt

Arayüz iki adımdır. `freeze` inference yapmaz; gerçek model dosyalarını hash
doğrular, dev sorgularını ve kaynak listelerini seçer, protokol/kod/test,
gerçek import dosyaları, model ağırlıkları, dependency lock ve kurulu paket
sürümlerini bağlar. Kaynak product commit'i koordinatör doğrular; araç Git'e
yazmaz. Kilitteki kurulu paket sürümleri tek tek doğrulanır. P05 freeze'in
runtime/model/veri kimliği mevcut çalışma alanıyla tutarlı olmalıdır.

```sh
PYTHONPATH=src .venv/bin/python tools/measure_costs.py freeze \
  --model-dir <MODEL_DIR> \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --product-commit <FULL_SHA> \
  --quality-freeze artifacts/quality/freeze-20261208.json \
  --output artifacts/local/p07-freeze.json

# Yalnız koordinatörün kaynak freeze + protokol incelemesinden sonra:
PYTHONPATH=src .venv/bin/python tools/measure_costs.py run \
  --freeze artifacts/local/p07-freeze.json \
  --output artifacts/local/p07-run-001
```

Çalışma dizini yeni olmalı ve `.runtime/` veya `artifacts/local/` altında
olmalıdır; orijinal fixture/etiket/model dizinine yazılmaz. Her operasyon
append-only `rows.jsonl` kaydına fsync edilir; süreç komutu/stdout/stderr,
başlangıç/bitiş, sayaçlar ve ham yanıtlar saklanır. Mevcut çıktı değiştirilmez.
Hata `failure.json` üretir; kısmi sonuç başarılı veya sıfır maliyet sayılmaz.
Başlangıç/son identity eşitliği ve her child'ın freeze hash'i denetlenir.

Dönem kestirimleri, yükleme/ilk indeks/güncelleme/ortalama sıcak sorgu
sürelerini aynı saniye biriminde toplar:
`T_indexed = load + first_index + U * update_type + Q * mean_matched_warm`;
`T_fullscan = load + Q * mean_fullscan`. Tam tarama kalıcı indeks tutmadığından
ayrıca update işlemi yoktur; ölçülen fullscan örnekleri başlangıç gövdelerinden
olduğu için değişmiş durumların sorgu maliyeti kestiriminde durağanlık varsayımı
açıkça belirtilir. Edinme her iki stratejiye ortak geçmiş tek seferlik kalemdir,
bu toplamlara eklenmez. Sıcak p50/p95 yalnız 50 ölçümden linear interpolation
ile; 3 tam taramanın ortalaması ve ham değerleri ayrıca raporlanır. İşlem
ortalamaları temsili dönem maliyeti varsayımıdır; güven aralığı iddiası yoktur.
Dönem kıyasındaki `mean_matched_warm`, tam taramadaki aynı 3 sorgunun 5 turdaki
15 sıcak ölçümüdür; fullscan ortalaması bu aynı 3 sorgunun birer ölçümüdür.
50 sıcak ölçümün ortalaması ve p50/p95'i ayrıca gösterilir; farklı sorgu
karmalarının ortalamaları dönem karşılaştırmasında birbirine eşlenmez.
RAM/gecikme için yeni geçme sınırı yoktur. Hipotezin desteklenmesi zorunlu
değildir; destekleyen ve desteklemeyen sonuçlar aynı kanıtla raporlanır.
