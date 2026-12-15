# Arama optimizasyonu ve yanıtın kaynağı

13 Aralık 2026 · Kaynak Arama 0.4.0 · Karşılaştırma tabanı [4d81fdd](https://github.com/yigitbstnci/kaynak-arama/commit/4d81fdd253d34256ac06d95d441a6a415d963556)

**Aynı 40 geliştirme sorusunda ortalama sıcak arama süresi %7,2 azaldı.**
Her sorunun dört çalıştırmasında da JSON yanıtı birebir aynı kaldı. Bu çalışma
yanıt doğruluğunda bir artış göstermiyor. Dağıtılmış 0.4.0 paketi korunuyor.

## En önemli eksik

Bir kaynağı bulmak, o kaynaktaki kişi, tarih veya eylemi soruyla doğru
ilişkilendirmeye yetmiyor. [Geliştirme sorularında](../evaluation/queries-dev.jsonl)
elde edilen sonuçlar her iki sürümde de aynıydı.

| Soru dili | Soru | İlk beşte geçerli kaynak | Model bir yanıt seçti | Etiketli metin ve konum eşleşti |
|---|---:|---:|---:|---:|
| Türkçe | 20 | 20 | 17 | 10 |
| İngilizce | 20 | 20 | 18 | 10 |
| Toplam | 40 | 40 | 35 | 20 |

Örneğin aynı soruda Türkçe ve İngilizce dosyalardan biri ilk beşe girdiyse
tek isabet saydık. Son sütunda seçilen dosyanın etiketli olması, yanıtın
o dildeki referans metinle ve başlangıç konumuyla aynı olması gerekiyor.
15 farklı seçimin bir bölümü aynı bilgiyi başka uzunlukta ifade edebilir.
5 soruda model yanıt seçmedi. Bu sayılar anlamsal doğruluk oranı vermez.

**Önerilen tasarım.** Mevcut iki arama sınırında ajan, çok parçalı soruda
her istenen bilgi için özne, ilişki ve değeri aynı alıntı üzerinden kontrol
etsin. İlk turda desteklenen bilgiyi kaydetsin. İkinci aramayı yalnız eksik
ilişki için kullansın. Destek bulamazsa doğrulayabildiği kısmı ve açık kalan
bilgiyi ayrı sunsun. Bunu mevcut `finish_search` alanlarıyla yapabilir.
Yeni bir model gerekmiyor. Bu yaklaşımın katkısını sınamak için ayrı, elle
etiketlenmiş tam, kısmi ve yanıtsız sorularda yanlış kabul ile gereksiz ret
sayısını karşılaştırmak gerekir. Burada otomatik anlam denetimi eklenmedi.

**Gerçek örnek.** Dört demo metninde ikinci MLS takımının dönüş yılı ve
adı soruldu. İkinci arama `Los Angeles 2018 ikinci MLS takımının adı`
oldu. Model İngilizce metinden `Chivas` seçti. [Paragrafta](../src/kaynak_arama/examples/xquad-paragraph-00af272d86fb00fb542d-en.md)
Chivas uzaklaştırılan takım. Dönüş 2018 için planlanmış, dönecek takımın adı
bu kaynaklarda belirtilmemiş. İkinci arama aynı dosyaları getirdi.
Oturuma bu gerekçeyle elle `insufficient` ve desteklenen yıl kaydedildi.
Terminal artık ajanın değerlendirmesini ve modelin adayını ayrı gösteriyor.

## Uygulanan değişiklikler

- **İndeks.** [Sıralama](../src/kaynak_arama/service.py) ve
  [yanıt seçimi](../src/kaynak_arama/evidence/search.py) aynı doğrulanmış
  indeks görüntüsünü kullanıyor. Tek aramada iki tam yükleme yerine bir tam
  yükleme ve yayımlanan sürüm kimliğinin kontrolü var. Vektörler sıralamadan
  sonra bırakılıyor. Sorgular arasında belge önbelleği tutulmuyor.
- **Oturum.** Kaynak okuma, gerçekten okuduğu indeksin kimliğini oturumla
  karşılaştırıyor. Arada güncelleme olursa iki sürümü birleştirmeden
  `SNAPSHOT_CHANGED` veriyor. Aynı sorgu tekrarlandığında yeni arama
  yapılmasa da bozuk vektör kontrolü korunuyor.
- **Yanıt.** [Pencere çözümlemesi](../src/kaynak_arama/evidence/qa.py)
  tüm geçerli aralıkları puanlıyor. Yalnızca kazanan aralığın metnini
  kopyalıyor. Puanlar, eşitlik kuralı, Unicode konumları ve eşik aynı.
- **Terminal.** Adayın kaynak yolu ve seçilen tarihteki geçerliliği yanında
  görünüyor. Değişmiş veya eksik kaynak, değişmiş metadata ve arama hatası
  ayrı belirtiliyor. Geçmiş oturumlarda gösterilen durum arama anına ait.
  JSON ve MCP şemaları değişmedi.

## Ölçüm ve doğrulama

| Sıcak arama | 0.4.0 | Optimize edilmiş | Azalma |
|---|---:|---:|---:|
| Ortalama | 454,3 ms | 421,8 ms | %7,2 |
| Medyan | 394,6 ms | 371,1 ms | %5,9 |
| 95. yüzdelik | 870,9 ms | 803,8 ms | %7,7 |

[Sorgu bazında süreler ve çıktı özetleri](../artifacts/context-retrieval/search-optimization.csv)
iki turu içeriyor. Önce eski ve yeni sürüm, sonra yeni ve eski sürüm
çalıştırıldı. Aynı turdaki 80 eşleştirmenin 72’sinde yeni sürüm daha hızlıydı.
İkinci turun medyanı 383,7 ms’den 386,6 ms’ye çıktı. Her sorguda veya her
turda hızlanma garantisi yok.

1. macOS 27.2.1 ARM64, Python 3.13.2, CPU, dört PyTorch iş parçacığı.
   İki sürüm aynı yerel E5-base ve XLM-R QA dosyalarını kullandı. 480 XQuAD
   dosyasının hash’leri doğrulandı. Taban sürümle oluşturulan 1.243 parçalı
   aynı SQLite indeksi kullanıldı.
2. Her koşuda yeni süreç ve aynı süreç içinde tek `E03Search` nesnesi
   kullanıldı. İlk iki geliştirme sorusuyla ısındıktan sonra 40 sorunun
   tamamı dosya sırasıyla `search(text, as_of="2026-12-13")` ile çalıştırıldı.
   `time.perf_counter()` yalnız çağrının süresini ölçtü. Model yükleme, ilk
   indeksleme, terminal biçimlendirmesi ve MCP taşıması bu sürenin dışında.
3. Her çıktının `sha256(index.canonical(body))` değeri karşılaştırıldı.
   Mutlak yollar ve indeks kimliği de karşılaştırmaya dahil. Farklı bir
   dizinde aynı hash beklenmez. Her sürümdeki 80 sürenin sıralı 76. değeri
   95. yüzdelik olarak alındı. Örneklem 40 farklı soru, önceden görülmüş
   geliştirme verisi. Final 60 üzerinde ayar veya yeni kabul ölçümü yapılmadı.

`python -B -m unittest discover -s tests -v` ile 238 test geçti
(`PYTHONPATH` içinde src, depo kökü ve tests). Bağımsız incelemede 3.000
rastgele pencerede eski ve yeni çözümleme eşleşti. Tekrar sorgusunda bozuk
vektörün atlanması düzeltildi ve yeniden kontrol edildi. İnceleme K03–05,
K07 ve K10–12 kapsamındaydı.

Yerel bağımlılıkları yeniden kullanan ayrı bir geçici ortamda güncel paket
kuruldu. Kurulu Python kaynakları ile çalışma dizini birebir karşılaştırıldı.
`tools/onboarding_smoke.py` gerçek CLI ve MCP eşitliğini, yedi aracı ve
iki aramalı oturumu doğruladı. `tools/context_integrity_smoke.py` alıntı,
tarih, başlık değişikliği ve vektörlerin yeniden kullanımı kontrollerini geçti.
Windows ve Linux bu değişiklikler için çalıştırılmadı.
