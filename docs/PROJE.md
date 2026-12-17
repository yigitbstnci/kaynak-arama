# Türkçe ve İngilizce notlarda kaynak arama

**Kaynak Arama — Yöntem, Deney Özeti ve Sınırlar**

*(Bu belge, ürünün geliştirme sürecinde yapılan yöntem seçimlerini ve deneysel ölçümleri özetler. Tam değerlendirme verileri, XQuAD örnekleri ve deney kayıtları Git geçmişinde [`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketinde korunmaktadır.)*

Bir kararın neden alındığını hatırlıyorsunuz ama hangi notta yazdığını bilmiyorsunuz. Üstelik notta “çevrimdışı erişim” yerine “offline access” yazıyor olabilir. Projede iki soruyu ayrı ayrı ele aldık. Hangi dosyalar konuyla ilgili? Bu dosyalarda sorulan bilgiyi destekleyen bir ifade var mı?

## Bir sorgu nasıl işleniyor?

**İndeksleme.** Program her dosyayı parçalara ayırır. Uzun metinlerde 60 sözcüklük pencerenin son 12 sözcüğünü sonraki parçanın başında tekrar kullanır. Markdown dosyalarında uygun bir paragraf sonunda durabilir. Başka bir bölüme geçildiğinde örtüşme yeniden başlar. Örneğin, “İlk hafta kapalı kalacak” cümlesinin neyi anlattığını bulabilmek için “Kütüphane / Okuma salonu” başlıkları arama metnine eklenir. Alıntı ise doğrudan dosyadan alınır.

**Sıralama.** Çok dilli E5 modeli her parçayı 768 sayılık bir vektöre dönüştürür. Program vektörleri SQLite veritabanında saklar. Sorgu geldiğinde aynı model soruyu vektöre çevirir. Vektörler birim uzunluğa getirildiği için iç çarpımları kosinüs benzerliğini verir. Her dosyayı, soruya en çok benzeyen parçasının puanına göre sıralarız. Böylece tek bir uzun belge ilk beş sırayı dolduramaz.

**Yanıt seçimi.** XLM-RoBERTa tabanlı soru yanıtlama modeli, her aday dosyanın tam metnini örtüşen pencerelerle okur. En iyi metin parçasının puanı, yanıt bulunmadığını belirten seçeneğin puanını aşarsa kısa bir yanıt önerir. Aksi durumda `best_answer` boş kalır. Her iki durumda da kullanıcı ilgili dosyaları ve alıntıları görebilir.

**İkinci arama.** Bir dil modeli bağlandığında ilk sonuçların yeterli olup olmadığına o karar verir. Eksik bir ayrıntı varsa kaynakta gördüğü bir varlığı ve aradığı ilişkiyi belirtir. Program alıntıyı, metindeki konumunu ve dosyanın içerik özetini kontrol eder. Ardından yalnızca bu iki kısa ifadeyle yeniden arar. Her sorgunun yanıt adayı kendi kaydında kalır.

## Neden bu yöntemi seçtik?

Başlangıçta kaynakları benzerliğe göre sıraladık. Soruyu yanıtlamak için bu sıralamanın tek başına yeterli olup olmadığını üç deneyle inceledik.

| Deney | Gözlem | Ürüne etkisi |
|---|---|---|
| E01, benzerlik eşiği | Eşik, yanıtı bulunan 24 sorudan ikisini eledi. İkisi de John Wesley hakkında sorulmuştu. | Düşük puanlı kaynakları okuyucudan gizlemiyoruz. |
| E02, dil modelinin kanıtı değerlendirmesi | 24 soruda 11 doğru ve kesin karar çıktı. Model 7 soruda kararsız kaldı, 6 istek zaman aşımına uğradı. | Yerel aramayı bir dil modeline bağlanmadan da kullanabiliyoruz. |
| E03, metinden kısa yanıt seçimi | Tam metinle yapılan denemede model, yanıtı olan 9 sorunun tamamında bir yanıt seçti. Yanıtı olmayan 18 sorunun ikisinde de yanlışlıkla bir ifade seçti. | Kısa yanıtı, alıntısıyla ve diğer kaynaklarla birlikte gösteriyoruz. |

Deneyler farklı soruları ve farklı kararları ölçtü. Bu sayılarla modeller arasında doğrudan bir başarı sıralaması yapamayız. Özellikle bir ifadenin belgede gerçekten geçmesi, doğru soruyu yanıtladığını göstermiyor.

## Örnek bir hata

“Los Angeles’a ikinci MLS takımının dönmesi hangi yıla planlanmıştı ve takımın adı neydi?” sorusunda [kaynak metin](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/fixtures/xquad/corpus/tr/xquad-paragraph-00af272d86fb00fb542d-tr.md) 2018 yılını veriyor. İkinci arama için “Los Angeles 2018 ikinci MLS takımının adı” sorgusunu kullandık. Model **Chivas** ifadesini seçti. Metni okuyunca Chivas’ın uzaklaştırılan takım olduğunu gördük. Dönecek takımın adı bu kaynaklarda yazmıyordu.

Bu örnekte doğru yanıtın sınırı açık. Dönüş 2018 için planlanmıştı. Adını doğrulamak için başka bir kaynak gerekiyor.

## E04 deneyinde neden mevcut yanıt seçimini koruduk?

Chivas örneğinden yola çıkarak ek bir kontrol denedik. Mevcut sistem, her aday dosyanın tam metninden kısa bir yanıt seçiyor. Deneysel yöntemde aynı modele soruyu bu kez seçilen cümle veya yan cümle üzerinden sorduk. Özne ile istenen ilişkiyi kontrol ettik. Destek eksikse bir ek aramaya izin verdik. Bu yöntem Chivas örneğinde 2018 yılını korudu ve takım adını boş bıraktı. Geliştirmede kullandığımız bu örneği başarı hesabına katmadık.

İki yöntemi aynı 480 XQuAD dosyası ve aynı 60 cevaplanabilir soruyla karşılaştırdık. **Mevcut sistemin birebir eşleşme oranı 20 yüzde puanı daha yüksekti.** Modelin etiketli dosyada referans yanıtı tam olarak aynı konumdan seçmesini bir isabet saydık. Yanıtsız bıraktığı soruları da hesaba kattık.

| 60 soruda ölçülen sonuç | Mevcut sistem | Ek kanıt doğrulama |
|---|---:|---:|
| Doğru kaynak ilk beş dosyada | 60/60 | 60/60 |
| Yanıt metni ve başlangıç konumu birebir eşleşti | **38/60 (%63,3)** | **26/60 (%43,3)** |
| Model yanıt seçmedi | 3 | 16 |

**Aynı kaynaktan iki farklı yanıt.** İngilizce sorulardan biri Dudley Simpson’ın hangi bölümde orkestra şefi rolünde göründüğünü soruyordu. Mevcut sistem *The Talons of Weng-Chiang* yanıtını verdi. Ek kontrol *Blake’s 7* ifadesini seçti. [Paragrafın ilk cümlesi](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/fixtures/xquad/corpus/en/xquad-paragraph-3ac5e69d1a4a2b133d51-en.md) Simpson’ın *Blake’s 7* için müzik yaptığını, son cümlesi ise hangi bölümde şef rolünde göründüğünü anlatıyor.

Ek kontrol bir soruda birebir eşleşmeyi sağlarken mevcut sistemin eşleştirdiği 13 soruda bunu başaramadı. İlgili makaleleri iki dilde de çıkarıp aynı soruları yeniden sorduğumuzda iki yöntem de birer kez yanıt verdi. Bu nedenle tek soruda mevcut yanıt seçimini koruduk.

İki bilgi isteyen 24 yapay soruda ise tek sorgu 12, ek doğrulama 14 doğru sonuç verdi. Mevcut sisteme iki alt soruyu ayrı ayrı sorduğumuz ek denemede 17 doğru sonuç aldık. Bu küçük grupta en iyi sonucu soruyu ikiye bölerek elde ettik.

[E04 ölçüm yöntemi, soru bazında sonuçlar ve sınırlamalar](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/artifacts/verification/README.md)

## Preserve ile Türkçe sorguları iyileştirme

E05 deneyinden sonra preserve yöntemini isteğe bağlı ürün komutu olarak ekledik.
Özgün soru yanıt seçmediyse bu kararı koruyoruz. Yanıt varsa sorunun otomatik
İngilizce çevirisini de arıyoruz. Aynı sorgudaki adayları QA marjından
2 × log2(dosya sırası) çıkararak sıralıyoruz. İngilizce sorgu yanıt seçerse
onu, seçmezse özgün sorgunun yeniden sıralanmış adayını gösteriyoruz.

Ek Türkçe 60 soruda birebir eşleşme 14’ten 20’ye, yöntem isimleri gizlenerek
yapılan ek anlam incelemesinde doğru kabul edilen yanıtlar 26’dan 32’ye
çıktı. Makale çıkarma kontrolünde iki yöntem de 14 yanlış kabul üretti.
Bu, 10 yüzde puanlık yerel kazançtır. Eski finalde yalnız bir, ek TR/EN
kümesinde iki net eşleşme kazandık. Sonuçlar aynı XQuAD arşivinin farklı
sorularına dayanıyor. Genel doğruluk artışı garantisi vermiyor.

Bu eklemeyle sorgu dilinden doğan bazı kayıpları azaltıyoruz. Özgün
sorgunun ret kararını korumak, çeviri yolundan yeni kabul oluşmasını önlüyor.
Mevcut yanlış cevapları otomatik düzeltme garantisi yok. Çeviri ve aday
seçimi de hata yapabilir. Kaynakları ve iki sorgunun ham yanıtlarını birlikte
gösteriyoruz. [Gerekçe, ölçümler ve kullanım](PRESERVE.md).

## Neyi doğruladık?

0.2.0 sürümünü XQuAD’dan alınan 480 dosyada denedik. 60 sorunun tamamında bilinen kaynak, 39 soruda ise kaynağın diğer dildeki karşılığı da ilk beş dosya arasındaydı. Bu ölçüt, doğru dosyanın bulunmasını sayar. Soruların yanıtlarının doğruluğunu ölçmez. Veri daha önce geliştirme sırasında görülmüştü.

0.4.0 sürümünde tam depodaki 255 test geçti. macOS’ta ve Windows ile Linux’un Python 3.12 ve 3.13 kurulumlarında gerçek modellerle arama ve dosya okuma denendi. Ayrıca başlıkları değişen parçaların yeniden kodlandığını ve yalnız geçerlilik tarihi değiştiğinde mevcut vektörlerin kullanılabildiğini kontrol ettik. E04 karşılaştırmasını bu sürümün tesliminden sonra, yerel optimizasyonları içeren kodla macOS üzerinde yaptık. Daha önce gördüğümüz 30 sorunun Türkçe ve İngilizce biçimlerini kullandık.

Dağıtım paketindeki [çekirdek testleri](../tests/test_core.py) ile [bağlam ve tarih testleri](../tests/test_context_metadata.py) dahil tüm ürün testlerini kurulumdan sonra macOS ve Linux’ta aşağıdaki komutla çalıştırabilirsiniz.

```sh
PYTHONPATH=src:.:tests .venv/bin/python -B -m unittest discover -s tests
```

Windows’ta aynı komutun başında `.venv\Scripts\python.exe` kullanılır.

## Ek değerlendirmeler ve teknik kararlar

Aşağıdaki özetlerin tam tabloları, sınırlılıkları ve yeniden üretim komutları arşivdeki [ek değerlendirme raporunda](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/docs/EK_DEGERLENDIRME.md) yer alır.

### Dil yönlerine göre sonuçlar

0.4.0 sürümü XQuAD final karışık panelinde (60 cevaplanabilir sorgu) **58/60 Hit@1 (0.9667)**, **60/60 Hit@5 (1.0000)** ve **0.9806 MRR@5** verdi; 39 sorguda diğer dildeki karşılık da ilk beşe girdi. Ayrı tarihsel panelde (yön başına 30 sorgu, toplam 120) bütün yönlerde `Hit@5 = 1.0000` korundu, ancak ilk sıra başarısı dil yönüne göre ayrıştı: `en-en` **0.9667** (MRR@5 `0.9833`), `tr-tr` **0.9667** (`0.9778`), `en-tr` **0.9000** (`0.9361`) ve `tr-en` **0.8000** (`0.8861`). XQuAD verisi daha önce görüldüğü için bu ölçüm bağımsız doğrulama değildir.

### `gelistirme-v1` alan dışı kontrolü

Ekip geliştirme verisi olan 16 belgelik `gelistirme-v1` paketinde (bağımsız doğrulama değildir, eşik ayarı yapılmamıştır) 15 cevaplanabilir sorguda **11/15 Hit@1 (0.7333)**, **14/15 Hit@5 (0.9333)** ve **0.8333 MRR@5** elde edildi (`en-en` 3/3, `en-tr` 5/5, `tr-tr` 2/3 Hit@1 ve 3/3 Hit@5, `tr-en` 1/4 Hit@1 ve 3/4 Hit@5). İlk beşte kaçan tek sorgu (`Q009`, `tr-en`), cevabı 1.520 sözcüklük bir belgenin en sonunda bulunan sorudur. Sabit dev eşiği (`0.8099`) ile iki cevapsız sorgudan `Q011` (`0.8039`) `weak`, konu ortaklığı yüksek olan `Q012` (`0.8553`) `candidate` aldı. Beş güncelleme senaryosunun tamamı (`S01`–`S05`) `update_index` ile geçti.

### Ölçek deneyi (480 / 1.480 / 5.480 belge)

480 XQuAD belgesine Vikipedi’den 1.000 ve 5.000 etiketlenmemiş çeldirici makale eklendiğinde (Apple M3 CPU):

- **480 belge (1.243 parça):** indeksleme **30,67 s**, SQLite **5,86 MiB**, `search_sources` p50 **43,55 ms**, önbellekli arama p50 **33,38 ms**, `read_source` p50 **24,41 ms**, Hit@1 **0.9667**, Hit@5 **1.0000**.
- **1.480 belge (6.814 parça):** indeksleme **175,01 s**, SQLite **31,27 MiB**, `search_sources` p50 **207,74 ms**, önbellekli arama p50 **118,41 ms**, `read_source` p50 **183,35 ms**, Hit@1 **0.9500**, Hit@5 **0.9833**.
- **5.480 belge (28.477 parça):** indeksleme **753,52 s**, SQLite **130,18 MiB**, `search_sources` p50 **907,00 ms**, önbellekli arama p50 **452,92 ms**, `read_source` p50 **824,51 ms**, Hit@1 **0.9500**, Hit@5 **0.9833**.

Genel Hit@5 büyük ölçüde korundu (`1.0000 → 0.9833`), ancak karışık arşivde çapraz dil Hit@5 `0.6500` düzeyinden `0.4167` düzeyine düştü. `read_source` çağrısının 5.480 dosyada 824,51 ms sürmesi, her çağrıda bütün anlık görüntü katalogunun okunmasından kaynaklanır.

### Eşleşme yok davranışı

Başlangıç proje tanımında (`PROJE_TANIMI.md`), ilgili kaynak bulunmadığında sistemin açıkça eşleşme olmadığını bildirmesi hedeflenmişti. Deneylerde tek bir benzerlik eşiğinin doğru kaynakları da elediği görüldü (E01 ve çapraz dil puan düşüşü). Bu nedenle [yol haritasında](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/docs/arsiv/YOL_HARITASI.md) düşük puanlı adayların gizlenmemesi kararlaştırıldı: ürün en fazla beş adayı `candidate` veya `weak` etiketiyle döndürür; nihai karar okuyucuya veya bağlamı kullanan dil modeline bırakılır.

### Neden BM25+RRF eklemedik?

Önceki ortak karşılaştırmanın 80 sorguluk seçim (`selection`) bölümünde `a-e5-bm25-rrf.json` (**66/80 Hit@1 = 0.8250**, **79/80 Hit@5 = 0.9875**, **MRR@5 = 0.8958**; `en-tr` Hit@1 `0.6000`) sonuçları, `a-e5-ce5.json` (**72/80 Hit@1 = 0.9000**, **80/80 Hit@5 = 1.0000**, **MRR@5 = 0.9479**; `en-tr` Hit@1 `0.8000`) sonuçlarının gerisinde kaldı. Aynı düşüş 120 sorguluk final bölümünde de sürdü (`a-e5-bm25-rrf` Hit@1 **0.7000**, Hit@5 **0.9250**, `en-tr` Hit@1 **0.4000**; `a-e5-ce5` Hit@1 **0.8167**, Hit@5 **0.9583**, `en-tr` Hit@1 **0.7667**). Sözcük örtüşmesine dayanan BM25+RRF çapraz dil sıralamasını bozduğu için ürüne eklenmedi.

### Sonraki adım: model seçenekleri

Çapraz dil ilk sıra başarısını artırmak için daha büyük iki model daha önce aynı 120 sorguluk final bölümünde ölçülmüştü ([nihai model tablosu](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/docs/arsiv/NIHAI_MODEL_TABLOSU.md)):

- **BGE-M3 (`a-bge-m3.json`):** Genel Hit@1 **113/120 (0.9417)** (`en-en` `0.9667`, `en-tr` `0.9333`, `tr-en` `0.8667`, `tr-tr` `1.0000`); p95 **56,88 ms**, tepe RAM **2.582 MiB**, doğru kabul 107/120, yanlış kabul 9/120.
- **E5-large (`a-e5-large.json`):** Genel Hit@1 **118/120 (0.9833)** (`en-en` `1.0000`, `en-tr` `0.9667`, `tr-en` `0.9667`, `tr-tr` `1.0000`); p95 **60,38 ms**, tepe RAM **2.642 MiB**, doğru kabul 92/120, yanlış kabul 13/120.

Mevcut varsayılan **E5-base** daha düşük bellek (**1.706 MiB**) ve gecikmeyle (**19,24 ms** p95) çalışır. BGE-M3 veya E5-large geçişi henüz uygulanmamıştır; daha yüksek bellek ve gecikme karşılığında daha yüksek çapraz dil Hit@1 seçimi kullanıcı kararına bağlıdır.

### Sınırlılık: arşiv yolu bağımlılığı

İndeks, oluşturulduğu arşiv klasörünün tam yolunu (`archive_root`) saklar. Arşiv klasörü başka bir konuma taşınır veya yeniden adlandırılırsa mevcut indeks kullanılamaz; yeni konumda yeniden indeksleme gerekir.

## Kaynaklar

- Arama modeli [intfloat/multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) (MIT). Kullanılan sürüm ve dosya özetleri [model kaydında](../src/kaynak_arama/model_spec.json).
- Soru yanıtlama modeli [deepset/xlm-roberta-base-squad2](https://huggingface.co/deepset/xlm-roberta-base-squad2) (CC BY 4.0). [Model kaydı](../src/kaynak_arama/evidence/qa_model_spec.json).
- Özgün demo notları [MIT lisansı](../src/kaynak_arama/examples/LICENSE) ile paketlenir ([köken kaydı](../src/kaynak_arama/examples/provenance.json)). Değerlendirme deneylerinde kullanılan XQuAD veri kümesi [arşiv etiketinde](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0/fixtures/xquad) yer alır.
- Ayrıntılı kayıtlar proje deposunda bulunuyor. Erişim gerektiren bu bağlantılar kurulum için gerekli değildir. [İlk sürüm](https://github.com/yigitbstnci/kaynak-arama/blob/3fae995355457d0d5eb203b9184bb1f4b90776f6/docs/NIHAI_SONUCLAR.md), [E01](https://github.com/yigitbstnci/kaynak-arama/blob/75a1a26c69755f3191e823314fbfe2a8b33611d5/experiments/insufficient_evidence/RESULTS.md), [E02](https://github.com/yigitbstnci/kaynak-arama/blob/ec7ac0c4af5498553f5dd400e98af01eacc48685/experiments/llm_evidence/RESULTS.md), [E03](https://github.com/yigitbstnci/kaynak-arama/blob/d384bc13939a09ed117f8f0b5dace23f59539cf2/experiments/decision_model/LOCAL_RESULTS.md) ve [0.4.0 doğrulaması](https://github.com/yigitbstnci/kaynak-arama/blob/d0771013bea0c8af041b29049e846a418875a606/docs/BAGLAMLI_ARAMA_DOGRULAMA.md).
