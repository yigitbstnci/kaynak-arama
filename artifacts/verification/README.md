# E04 · Yerel kanıt doğrulama

14 Aralık 2026 · [Proje raporu](../../docs/PROJE.md) · [Soru bazında karşılaştırma](comparison.csv)

**Tek sorguda mevcut yanıt seçimini koruduk.** Aynı 60 soruda her iki yöntem de
etiketli kaynağı ilk beşte buldu. Mevcut sistem 38, ek kontrol 26 yanıtı doğru
dosyada, aynı metin ve başlangıç konumuyla seçti. Fark 20 yüzde puanı.
Yanıt vermeyen sistem o sorudan puan almadı.

| Ölçüm | Mevcut sistem | Ek kontrol |
|---|---:|---:|
| Türkçe birebir eşleşme | 17/30 | 13/30 |
| İngilizce birebir eşleşme | 21/30 | 13/30 |
| Toplam birebir eşleşme | 38/60 | 26/60 |
| Ek anlam incelemesiyle doğru kabul edilen | 48/60 | 35/60 |
| Anlam incelemesine göre yanlış yanıt | 9 | 9 |
| Yanıtsız soru | 3 | 16 |

Birincil ölçüt birebir eşleşmedir. Ek incelemede yöntem adlarını gizledik.
Tek bir yapay zekâ inceleyicisi, birebir eşleşmeyen 26 farklı yanıt adayını
soru, kaynak kesiti ve iki dildeki referanslarla karşılaştırdı. 11 adayı
kabul etti. Bazı adayları iki yöntem de verdi. Bu ek puanlama yoruma açıktır.

## CSV nasıl okunur?

Her satır bir soru ve arşiv koşulunu gösterir. Puan sütunlarında 1 başarı,
0 başarısızlık, boş hücre ise o ölçütün uygulanmadığı anlamına gelir.
Yanıt sütununda boş hücre, modelin o bilgi için bir değer seçmediğini gösterir.

- **1–60, `queries`**. [XQuAD sorularında](../../evaluation/queries-final.jsonl)
  `isabet` birebir eşleşmeyi, `anlam` ek incelemeyi de içeren sonucu gösterir.
  Dudley Simpson örneği 40. kayıttadır. Veriyi geliştirmede daha önce gördük.
- **61–120, `controlled-absence`**. [Aynı soruların](../../evaluation/controlled-absence-final.jsonl)
  ilgili makalelerini her iki dilde de çıkardık. Yanıt vermemek başarı sayıldı.
  İki yöntem de 59/60 aldı. Arşivin kalanında eşdeğer bilgi bulunabilir.
- **121–144, `full`, `partial`, `none`**. İki, bir veya sıfır yanıtı olan
  sekizer yapay soru kullandık. Tek sorgu 12/24, ek kontrol 14/24, mevcut
  sisteme iki alt soruyu ayrı sormak 17/24 aldı. Tek sorguda bilinen değerleri
  içermek yeterliydi. Diğer iki yöntemde her bilgi doğru alt soruyla eşleşmeli
  ve eksik değer boş kalmalıydı. Ayrı sorma sonradan eklenen bir kontroldür.

## Kaynak kayıtlar

Mevcut sistem, yerel optimizasyonları içeren `c8c1fc0` sürümünün tek aramadaki
`best_answer` çıktısıdır. Deney kodu `6d2fee2` sürümündedir. Her ikisi aynı
E5 ve XLM-R modellerini kullandı. Deneysel yöntem 144 koşulda 65 kez ikinci
arama yaptı. Bu aramalardan ek yanıt kabul etmedi. Bir ajanın kendi yönettiği
iki turlu arama bu karşılaştırmanın dışında kaldı.

Tam rapor ve denetim dosyaları `codex/evidence-verification` dalında,
`62275c8` kaydındadır. CSV, o kayıttaki `artifacts/verification/` altında
`predictions.jsonl`, `review.jsonl` ve `split-control.jsonl` dosyalarını
birleştirir. Deney kaydının bulunduğu depoda dal değiştirmeden okumak için

```sh
git show 62275c8:experiments/verification/RESULTS.md
git show 62275c8:experiments/verification/PROTOCOL.md
```
