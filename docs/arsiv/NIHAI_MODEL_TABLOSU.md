# Nihai model tablosu

**Tarih:** 7 Aralık 2026

Kendi yerel arama sistemimizde kullanılabilecek embedding modelleri, kullanım
önceliklerine göre aşağıda sınıflandırılmıştır. Her grup için bir aday seçilmiştir.
Bu tablo grupların karşılaştırma özetidir. Sonraki planlama görüşmesinde ilk
sürümün varsayılanı **E5-base** olarak kararlaştırıldı. Ürün kararları ve kalan
işler [kesinleşmiş yol haritasında](YOL_HARITASI.md) tutulur.

| Grup | Seçim | İlk beş başarısı | p95 | RAM | Doğru kabul | Yanlış kabul |
|---|---|---:|---:|---:|---:|---:|
| **Düşük bellekle yüksek başarı** | **MiniLM INT8** | %93,3 | 3,49 ms | 816 MiB | 99/120 | 15/120 |
| **En düşük gecikme** | **Blink 64M** | %93,3 | 0,25 ms | 905 MiB | 79/120 | 11/120 |
| **Orta bellekle yüksek kaynak isabeti** | **MPNet INT8** | %97,5 | 6,55 ms | 1.142 MiB | 107/120 | 25/120 |
| **%100 ilk beş başarısına en düşük maliyet** | **E5-base** | %100 | 19,24 ms | 1.706 MiB | 79/120 | 13/120 |
| **En yüksek ilk sıra başarısı** | **E5-large** | %100 | 60,38 ms | 2.642 MiB | 92/120 | 13/120 |
| **Kaynak bulma ve kabul/ret dengesi** | **BGE-M3** | %100 | 56,88 ms | 2.582 MiB | 107/120 | 9/120 |

## Tablonun okunması

- **İlk beş başarısı:** Doğru kaynak dosyasının ilk beş sonuçta bulunması.
  Payda, XQuAD final bölümündeki 120 cevaplanabilir sorgudur.
- **Doğru kabul:** Doğru kaynağı ilk beşte bulup sorguyu reddetmeden sonucu
  sunmak. Payda aynı 120 cevaplanabilir sorgudur.
- **Yanlış kabul:** Doğru kaynak makalesinin arama öncesinde çıkarıldığı kontrol
  sorgusunda yine sonuç sunmak. Payda 120 kontrol sorgusudur; bu kontroller doğal
  cevapsız kullanıcı sorularıyla eşdeğer değildir.
- **p95:** Ölçülen sıcak sorgu çağrılarının yaklaşık %95'inin tamamlandığı süre
  eşiği. Model yükleme ve ilk indeks hazırlama süresi bu değere dahil değildir.
- **RAM:** Hazırlık ve sorgulama boyunca ölçülen tepe süreç belleği (RSS).
  Model ağırlık dosyasının boyutu veya asgari donanım gereksinimi değildir.

## Seçimlerin sınırları

- E5-large, **118/120 (%98,3)** ile doğru kaynağı ilk sırada bulmada liderdir.
- MPNet INT8, kaynak bulma başarısıyla grubunda öne çıkar; **25/120 yanlış kabul**
  belirgin bir eksiktir.
- Kabul/ret sonuçları, her modele geliştirme verisinde ayarlanmış ayrı eşiklerle
  elde edilmiştir. Skorlar doğruluk olasılığı değildir.
- MiniLM INT8'in süre ve RAM değerleri son gerçek tekrardan, diğer modellerinki
  önceki ortak deneyden alınmıştır. Bütün modeller aynı oturumda yeniden
  zamanlanmış değildir. Ölçümler Apple M3 CPU ortamına aittir.
- Bu XQuAD sonuçları gerçek kişisel arşiv başarısını veya farklı bilgisayarlarda
  aynı performansı kanıtlamaz.
- **QMD model adayı değildir.** Kendi sistemimizi tasarlarken çalışma mantığından
  yararlanılabilecek bir mimari referans olarak tutulur.

## Ölçüm kaynakları

- MiniLM INT8 son tekrarının ham sonuçları — kaynak projede `arastirma/minilm-xquad-dogrulama-1/results/minilm-int8.json`
- Ortak XQuAD karşılaştırmasının ölçüm kayıtları — kaynak projede `arastirma/ortak-karsilastirma-1/analysis/comparison-results.json`
