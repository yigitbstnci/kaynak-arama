# P05 — Kalite ölçüm protokolü

**Durum:** Sonuçlar üretilmeden tanımlanan yöntem. Bu belgenin ve testlerin
varlığı K06/K15–17'nin geçtiği veya gerçek E5 ölçümü yapıldığı anlamına gelmez.
Koordinatörün kod/protokol incelemesinden önce gerçek E5 koşusu başlatılmaz.

## Sabit ürün ve veri

Model, paket içindeki hash'leri doğrulanan Multilingual E5-base revision'ıdır;
CPU/FP32, maskeli mean pooling, L2 normalizasyon ve tek query/passage öneki
korunur. Mevcut 60 sözcük / 12 örtüşme / 600 Unicode karakter kesit ayarı,
maksimum parça puanıyla dosya sıralama ve bağ çözümü değiştirilmez. Değerlendirme
aracı ortak `build_index` ve `search_sources` servisini çağırır; kendi arama
algoritmasını yazmaz. İlk beşten sonra dil veya makale filtresi uygulamaz.

`evaluation/` manifestindeki kaynak/etiket hash'leri ve `fixtures/xquad/`
kaynak baytları doğrulanır. Pozitif geliştirme/seçim/final sayıları 40/40/60;
eşlenmiş kontrollü çıkarma sayıları da 40/40/60'tır. Karışık pozitif görünüm
240 EN + 240 TR dosyanın tamamıdır. Kontrollü çıkarmada ilgili makale ailesinin
iki dildeki bütün dosyaları indekslenmeden önce çıkarılır; gerçek uygun kaynak
sayısı etiketteki `eligible_source_count` ile aynı olmalıdır. Fixture değişmez;
ayrı çalışma dizininde kopyalar ve indeksler oluşturulur.

## Geliştirmede zayıflık eşiği

Yalnız dev'deki 40 cevaplanabilir ve 40 kontrollü çıkarma sorgusunun her birinin
ilk sıradaki dosya puanı kullanılır. Bu puan ürünün en iyi parça puanıdır.
Pozitif sınıf cevaplanabilir sorgu, negatif sınıf kontrollü makale çıkarmadır.
Her iki sınıfın ilk puanı sonlu ve mevcut olmalıdır. Bu sentetik sınıflandırma
doğal cevapsızlık veya diğer kaynakların gerçekten ilgisizliği kanıtı değildir.

Her gözlenen farklı puan çifti arasındaki midpoint, bütün sorguları `candidate`
yapan en küçük gözlenen puan ve bütün sorguları `weak` yapan en büyük puanın
sonraki sonlu float değeri eşik adayıdır. Bitişik float'larda temsil edilebilir
midpoint yoksa üst uç kullanılır; bu aynı ayrımı `score >= t` ile sağlar.
Sonlu bütün-weak sınırı bulunamazsa kalibrasyon açık hatadır.

`balanced_accuracy = (positive_candidate / 40 + negative_weak / 40) / 2`

Bu ölçüyü en yüksek yapan eşik seçilir; eşitlikte **en yüksek eşik** seçilir.
Karşılaştırmada sınıf sayılarıyla çarpılmış tam sayı payı kullanılarak float
yuvarlamasıyla bağ bozulması önlenir. Kalibrasyon bütün dev sorgularını kullanır;
yalnız erişim isabeti olan pozitifler seçilmez. Selection/final eşik seçimine
katılmaz. Eski araştırma kabul/ret eşiği aktarılmaz.

Seçilen `t`, açık `build_index(settings={..., weak_threshold: t})` ile yazılır.
Üründeki her dosya için `score >= t` → `candidate`, `score < t` → `weak`.
Hiçbir aday gizlenmez/reddedilmez; kalite hesabı bu işaretten bağımsızdır.
Puan veya balanced accuracy doğruluk olasılığı olarak sunulmaz. Bu kalibrasyon
ölçüsüne veya dil kırılımlarına yeni bir ürün kabul eşiği getirilmez.

## Sıra, dondurma ve değişmez çıktılar

1. `calibrate`: protokol/kod, ürün commit'i, runtime kaynak dosyaları, paket
   kilidi, gerçek bağımlılık sürümleri, model revision/dosya hash'leri,
   fixture/etiket manifestleri, etiket dosyaları, kaynak hash'leri ve sabit
   ayarlar **dev çıkarımından önce** `source-freeze.json` olarak yazılır.
   Sonra yalnız dev pozitif/çıkarma sorguları çalıştırılır ve eşik hesaplanır.
   Geliştirme temel indeksi taze oluşturulur; bu komutta dış cache kullanılamaz.
   Kaynak vektörleri oluşturulduktan sonra, ilk dev sorgusundan önce mantıksal
   vektör hash'i ve indeks yolu ayrı `vector-freeze.json` dosyasına yazılır.
2. `freeze`: aynı kimlikler yeniden doğrulanır; dev ham satırları ve kalibrasyon
   yeniden hesaplanıp eşik eklenir. Kalibrasyon kanıtlarının hash'leri ve final
   ayar hash'iyle `freeze.json` oluşturulur. Bu komut model çıkarımı yapmaz.
3. `evaluate --split selection|final --panel mixed|historical`: dondurma,
   bağımlılık/model/veri/kod kimlikleri doğrulanmadan sorgu içeriği okunmaz veya
   model çalıştırılmaz. Eşik yeniden seçilmez. Her panel/split için ayrı ve
   daha önce var olmayan çıktı dizini gerekir. Ham yanıtlar JSONL'ye sırayla
   yazılır; kısmi hata başarılı sonuç sayılmaz. Koşu sonunda kimlikler yeniden
   doğrulanır. Var olan çıktı veya dondurma dosyası sessizce ezilemez.

`--dependency-lock` gerçek kilit dosyası yoludur; `--product-commit` koordinatörün
doğruladığı commit SHA'sıdır. Araç Git işlemi veya ağdan model edinimi yapmaz.
Gerçek paket sürümleri kayda eklenir; freeze aşamaları arasında değişemez.
Gerçekte import edilmiş `kaynak_arama` paketi ve service/index/encoder/sources/
errors modüllerinin `__file__` yolları checkout'un `src/kaynak_arama/` dosyaları
olmalıdır; hash'leri de aynı kaynak kaydına bağlanır. Başka PYTHONPATH veya
installed wheel üzerinden aynı API adlarının gelmesi açık hatadır. Bu bağ
çıkarımdan önce ve koşu sonunda doğrulanır; model yüklemesi gerektirmez.
Tek ağır encoder nesnesi aynı koşudaki bütün görünümlerde yeniden kullanılır.
İsteğe bağlı `--reuse-index`, SQLite backup ile bağımsız indeks kopyası alır;
açık rebuild yeni kökü/ayarları/yolları doğrular. Alt küme görünümlerinin
aynı kaynak parçaları için sıfır yeniden encoding yaptığı ayrıca denetlenir.
Bu seçenek yalnız `evaluate` içindir. Yeniden kullanılan indeksin kaynak
kimlik/yol/içerik, encoder spec ve vektör BLOB hash'lerinden oluşturulan
mantıksal fingerprint'i dev'de dondurulan değerle, sorgular okunmadan önce
eşleşmelidir. Final freeze bu değeri ve dev cache kanıtını bağlar. Cache'siz
taze değerlendirme indeksi de sorgu çıkarımından önce aynı fingerprint'e
uymalıdır; farklı vektörler sessizce başka ölçüm girdisi yapılamaz. Dosya/kök
yerleşimi ve yalnız match_status eşiği bu fingerprint'i değiştirmez.
Canlı WAL veritabanı sıradan dosya kopyasıyla çoğaltılmaz.

İnceleme tamamlanınca koordinatör proje kökünden aşağıdaki sırayı kullanabilir.
`<MODEL_DIR>` ve `<PRODUCT_COMMIT>` doğrulanmış değerlerle değiştirilir;
çıktıların üst dizini önceden hazırlanır. Son satır yalnız karışık selection
örneğidir; `--split final` ve ayrı `--panel historical` koşuları açıkça seçilir.

```sh
PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py calibrate \
  --model-dir '<MODEL_DIR>' --product-commit '<PRODUCT_COMMIT>' \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --output artifacts/iteration-2/quality-dev
PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py freeze \
  --model-dir '<MODEL_DIR>' --product-commit '<PRODUCT_COMMIT>' \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --calibration artifacts/iteration-2/quality-dev/calibration.json \
  --output artifacts/iteration-2/quality-freeze.json
PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py evaluate \
  --model-dir '<MODEL_DIR>' --product-commit '<PRODUCT_COMMIT>' \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --freeze artifacts/iteration-2/quality-freeze.json \
  --split selection --panel mixed \
  --reuse-index artifacts/iteration-2/quality-dev/views/base/index \
  --output artifacts/iteration-2/quality-selection
```

Tamamlanan fakat kalite kapısını geçmeyen bir koşu da `summary.json` üretir;
CLI'nin 0 çıkışı ölçümün tamamlandığını, yalnız `quality_gate.passed` kalite
kapısının sonucunu belirtir. Çalışma hatası 2 döner ve varsa kısmi ham satırlar
ile `failure.json` korunur. Sentetik testler:
`PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -p test_evaluation.py -v`.

## Karışık kalite kabulü ve dil raporu

Finalde 30 EN + 30 TR olmak üzere 60 farklı cevaplanabilir sorgu birer kez
çalıştırılır. İlk beş farklı dosyadaki en az bir `source_id`, sorgunun iki
bilinen geçerli EN/TR kaynağı arasındaysa sorgu tek isabettir. İki çevirinin de
bulunması ikinci isabet eklemez. `Hit@5 = hits / 60`; **53 başarısız, 54 geçer**.
Kontrollü çıkarma sorguları bu paydaya girmez. Tekrarlı kimlik, bilinmeyen kaynak,
yanlış hash/kesit/sıra ve eksik sorgu başarılı ölçüm gibi düzeltilmez; hata olur.

Sorgu diliyle aynı dildeki ve diğer dildeki bilinen pozitif isabetler ayrıca
raporlanır. Bir sorgu ikisinde de isabet edebilir; kırılımlar birbirini dışlamaz
ve toplamları genel isabet sayısı diye sunulmaz. Zayıf/candidate işareti ve
kontrollü çıkarma top1 davranışı ayrıca açıklanır; doğal cevapsızlık iddiası yoktur.

## Ayrı tarihsel regresyon

`historical` paneli özgün fixture sorgularını/kimliklerini kullanır. Dört yön
EN→EN, EN→TR, TR→EN, TR→TR ayrı raporlanır. Pozitifte hedef dilin 240 kaynağı,
kontrollü çıkarmada aynı dilde ilgili makalenin beş dosyası çıkarılmış 235
kaynak **puanlamadan önce** ayrı indekse girer. Finalde her yönde 30 pozitif +
30 kontrollü çıkarma kaydı vardır. Ürünün aynı yeni E5 temsili ve servis skorer'i
ile yeni sonuç üretilir; eski JSON sonuçları yeni koşu gibi kullanılmaz.
Karışık 60 sorguluk kalite kapısı tarihsel 120 pozitif kayda uygulanmaz.

## Kanıt ve sınırlar

Ham satır; panel/split/sorgu ve aile kimliklerini, uygun kaynak sayısını,
bilinen pozitif kimlikleri, gerçek servis yanıtını, ilk geçerli rank'i ve dil
isabetlerini taşır. Özet dosyası ham dosya hash'ini, ortamı, komutu, başlangıç/
bitiş zamanını, görünüm oluşturma kayıtlarını, freeze kimliğini ve hesapları
bağlar. Başarısız koşu ve kısmi satırlar korunur. Aynı final verisinde sonraki
ayar değişikliği eski sonucu silmez; veri tekrar kullanımı açık raporlanır.

XQuAD sorguları ve eski sonuçlar daha önce görülmüştür; bu çalışma bağımsız/kör
test veya kişisel arşiv başarısı değildir. EN/TR çeviriler aynı soru ailelerini
paylaşır. Etiketler bilinen pozitifleri içerir; diğer kaynakların eksiksiz insan
ilgililik değerlendirmesi yoktur. Bu ölçüm Windows/temiz kurulum, maliyet veya
nihai teslim kapılarının yerine geçmez. Yetkili ölçütler
`KABUL_VE_TESLIM.md` K06/K15–17 ve `evaluation/README.md` içindedir.
