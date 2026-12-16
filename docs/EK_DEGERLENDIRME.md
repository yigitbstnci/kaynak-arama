# Ek Değerlendirme Raporu (0.4.0)

**Tarih:** 16 Aralık 2026  
**Ürün sürümü / commit:** Kaynak Arama 0.4.0 (`93a8208d32b7110bcbf59b21fe01a2c33a881432`)  
**Model:** `intfloat/multilingual-e5-base` (CPU, FP32, `.runtime/mac-e5-fresh-20261208`)  
**Ortam:** Apple M3 (8 çekirdek), macOS 27.2.1 (arm64), Python 3.13.0, PyTorch 2.15.0 (4 iş parçacığı)

Bu rapor 0.4.0 sürümünün dil yönü başarısını, alan dışı ekip geliştirme kontrolünü, büyüyen arşivlerdeki ölçek davranışını ve önceki karşılaştırma kayıtlarına dayanan yöntem kararlarını özetler.

---

## 1. Yöntem ve Sınırlar

- **Sabit ürün ayarları:** 60 sözcüklük parçalar, 12 sözcüklük örtüşme, 600 karakterlik kesit. Dosya puanı en yüksek parça kosinüs benzerliğidir.
- **Zayıflık eşiği:** Yalnız `dev` bölümünde (40 cevaplanabilir, 40 kontrollü çıkarma) dengeli doğrulukla belirlendi (`0.809906393289566`, `balanced_accuracy = 0.925`, `artifacts/quality/freeze-20261216.json`). `final`, `gelistirme-v1` veya ölçek deneyinde eşik yeniden ayarlanmadı.
- **Veri sınırları:**
  - XQuAD sorguları geliştirme sürecinde daha önce görüldü. Bu koşu bağımsız veya kör doğrulama değildir.
  - `gelistirme-v1` ekip tarafından hazırlanmış küçük bir geliştirme setidir (16 belge, 17 sorgu). Bağımsız doğrulama olarak sunulmaz.
  - Ölçek deneyinde eklenen 5.000 Vikipedi makalesi insan yargısıyla etiketlenmedi. Bu makalelerden biri XQuAD sorusuna yanıt verecek bilgi içerse bile ilk beşte öne geçmesi kayıp (miss) sayılır.
- **İndeks ve klasör yolu sınırı:** İndeks, arşiv klasörünün tam yolunu (`archive_root`) saklar. Arşiv klasörü taşınırsa veya yeniden adlandırılırsa mevcut indeks kullanılmaz; `index` komutuyla yeniden indeksleme gerekir.

---

## 2. 0.4.0 Kalite Koşusu ve Dil Yönleri

`tools/evaluate_product.py` ile `calibrate → freeze → evaluate` sırası çalıştırıldı. Ham satırlar `tools/analyze_quality.py` ile incelendi (`artifacts/quality-analysis/20261216/analysis.json`, taşınabilir kopyalar `artifacts/quality-export/20261216/`).

### Genel ve Panel Özeti

| Kapsam | Cevaplanabilir (n) | Kontrollü Çıkarma | Hit@1 | Hit@5 | MRR@5 | Çapraz Dil Hit@5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Karışık panel (`mixed`) | 60 | 60 | 58/60 (0.9667) | 60/60 (1.0000) | 0.9806 | 39/60 (0.6500) |
| Tarihsel panel (`historical`) | 120 | 120 | 109/120 (0.9083) | 120/120 (1.0000) | 0.9458 | 60/120 (0.5000) |

Karışık panelde `Hit@5` kapısı (en az 54/60) **60/60** ile geçti. Sorgu diline göre karışık panelde hem `en` hem `tr` sorguları 29/30 (`0.9667`) Hit@1 ve 30/30 (`1.0000`) Hit@5 aldı (`en` MRR@5 `0.9833`, çapraz dil Hit@5 22/30 `0.7333`; `tr` MRR@5 `0.9778`, çapraz dil Hit@5 17/30 `0.5667`).

### Dil Yönlerine Göre Sonuçlar (`historical` paneli)

| Yön | Cevaplanabilir (n) | Kontrollü Çıkarma | Hit@1 | Hit@5 | MRR@5 | Pozitif Top-1 `weak` | Çıkarma Top-1 `weak` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `en-en` | 30 | 30 | 29/30 (0.9667) | 30/30 (1.0000) | 0.9833 | 2 | 29 |
| `en-tr` | 30 | 30 | 27/30 (0.9000) | 30/30 (1.0000) | 0.9361 | 23 | 30 |
| `tr-en` | 30 | 30 | 24/30 (0.8000) | 30/30 (1.0000) | 0.8861 | 22 | 30 |
| `tr-tr` | 30 | 30 | 29/30 (0.9667) | 30/30 (1.0000) | 0.9778 | 3 | 23 |

Dört yönde de doğru belge ilk beşte bulundu (`Hit@5 = 1.0000`). İlk sıra başarısında (`Hit@1`) aynı dil yönleri (`en-en` ve `tr-tr`, `0.9667`) çapraz dil yönlerinden belirgin biçimde yüksektir. En düşük ilk sıra başarısı `tr-en` yönündedir (`24/30 = 0.8000`, `MRR@5 = 0.8861`). Çapraz dil puanları aynı dil puanlarına göre daha düşük kaldığı için, sabit dev eşiğinde `en-tr` (23/30) ve `tr-en` (22/30) pozitif sorgularının çoğu `weak` etiketi aldı.

---

## 3. `gelistirme-v1` Alan Dışı Kontrolü

`fixtures/gelistirme-v1/` (16 belge, 70 parça; kaynak depo `yigitbstnci/nlp-bellek-arama`, commit `9824f079e4524fc749262353dd2247c4f79fe4bf`) üzerinde gerçek E5 modeliyle tarama yapıldı (`artifacts/gelistirme-v1/20261216/results.json`). Bu set ekip geliştirme verisidir; bağımsız doğrulama değildir ve eşik ayarı yapılmadı.

### Cevaplanabilir Sorgular (n = 15)

| Kapsam | n | Hit@1 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| Genel | 15 | 11/15 (0.7333) | 14/15 (0.9333) | 0.8333 |
| `en-en` | 3 | 3/3 (1.0000) | 3/3 (1.0000) | 1.0000 |
| `en-tr` | 5 | 5/5 (1.0000) | 5/5 (1.0000) | 1.0000 |
| `tr-en` | 4 | 1/4 (0.2500) | 3/4 (0.7500) | 0.5000 |
| `tr-tr` | 3 | 2/3 (0.6667) | 3/3 (1.0000) | 0.8333 |

İlk beşte bulunamayan tek sorgu `Q009` (`tr-en`) oldu. İlgili bilgi 1.520 sözcüklük İngilizce saha notunun (`en/reed-field-notebook.md`) son bölümünde (%95,1 derinlikte) yer alıyor. Çelişkili iki saat kaydını isteyen `Q010` (`en-tr`) her iki belgeyi de (`tr/kavsak-toplanti-ilk.md` ve `tr/kavsak-toplanti-sonra.txt`) ilk beşe getirdi.

### Cevapsız Sorgular (n = 2)

| Sorgu | Dil | Top-1 Belge | Top-1 Skor | Sabit Eşik Altında mı? (`< 0.8099`) | `match_status` |
| --- | --- | --- | ---: | --- | --- |
| `Q011` | `tr` | `en/upload-reset.txt` | 0.8039 | Evet | `weak` |
| `Q012` | `en` | `en/cedar-expense-receipts.txt` | 0.8553 | Hayır | `candidate` |

`Q012` aynı konuyla ilgili (`Cedar` fiş teslim süresi) ancak sorulan avro üst sınırını içermeyen belgeye yüksek skor (`0.8553`) verdi. Bu durum tek bir kosinüs eşiğinin konu yakınlığı ile cevapsızlığı ayırmaya yetmediğini gösterir.

### Güncelleme Senaryoları (`scenarios/steps.json`)

Beş adımın tamamı (`S01` ekleme, `S02` gövde değişimi, `S03` özet değişimi, `S04` silme, `S05` yeniden adlandırma) `update_index` ile **5/5 geçti**. Yeniden kodlanan / tekrar kullanılan parça sayıları sırasıyla `1/70`, `1/70`, `0/71`, `0/69` ve `0/69` oldu.

---

## 4. Ölçek Deneyi (480 / 1.480 / 5.480 Belge)

480 XQuAD belgesine ek olarak HuggingFace `wikimedia/wikipedia` (`20231101.tr` ve `20231101.en`, tohum `20261216`) veri kümesinden 80 sözcükten uzun, XQuAD başlıklarıyla çakışmayan ve paragraf sınırında ~300 sözcükte kesilen 2.500 Türkçe + 2.500 İngilizce makale eklendi (`artifacts/scale/20261216/corpus-manifest.json`). Her boyutta tek `E5Encoder` ile taze `build_index` ve 60 cevaplanabilir final sorgusu (5 ısınma sonrası) ölçüldü (`artifacts/scale/20261216/scale-results.json`).

| Arşiv Boyutu | Parça | İndeks Süresi | SQLite Boyutu | Tepe RAM (RSS) | `search_sources` p50 / p95 | Önbellekli `search` p50 / p95 | `read_source` p50 / p95 | Hit@1 | Hit@5 | MRR@5 | Çapraz Dil Hit@5 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 480 | 1.243 | 30,67 s | 5,86 MiB | 1.857,3 MiB | 43,55 / 45,50 ms | 33,38 / 46,24 ms | 24,41 / 24,83 ms | 58/60 (0.9667) | 60/60 (1.0000) | 0.9806 | 39/60 (0.6500) |
| 1.480 | 6.814 | 175,01 s | 31,27 MiB | 2.710,4 MiB | 207,74 / 271,48 ms | 118,41 / 276,58 ms | 183,35 / 251,43 ms | 57/60 (0.9500) | 59/60 (0.9833) | 0.9639 | 32/60 (0.5333) |
| 5.480 | 28.477 | 753,52 s | 130,18 MiB | 2.778,5 MiB | 907,00 / 952,40 ms | 452,92 / 973,07 ms | 824,51 / 914,09 ms | 57/60 (0.9500) | 59/60 (0.9833) | 0.9639 | 25/60 (0.4167) |

**Temel gözlemler:**

1. **Kaynak bulma dayanıklılığı:** 5.000 çeldirici makale eklendiğinde genel Hit@5 yalnızca `1.0000` düzeyinden `0.9833` (59/60) düzeyine, Hit@1 ise `0.9667` düzeyinden `0.9500` (57/60) düzeyine indi. Buna karşın karışık arşivde çapraz dil Hit@5 oranı `0.6500` düzeyinden `0.4167` düzeyine geriledi (`en`: 16/30 `0.5333`, `tr`: 9/30 `0.3000`).
2. **Gecikme darboğazı:** 5.480 belgede tek dosya okuyan `read_source` çağrısı p50 **824,51 ms** (p95 **914,09 ms**) sürdü. Bunun nedeni `read_source` işleminin her çağrıda `read_snapshot` ile tüm belge ve parça katalogunu okuyup doğrulamasıdır. Aynı nedenle tek seferlik `search_sources` p50 **907,00 ms** olurken, sıcak `SnapshotCache` ile arama p50 **452,92 ms** seviyesine indi. *(Sonraki güncelleme: bu iki darboğaz [`READ_SOURCE_ONBELLEK.md`](READ_SOURCE_ONBELLEK.md) kaydındaki `CatalogCache` ve `-shm` imza düzeltmesiyle giderilmiştir; düzeltme sonrası `read_source` (`CatalogCache`) p50 **8,53 ms**, `SnapshotCache` arama p50 **37,54 ms** ölçüldü.)*

---

## 5. Önceki Karşılaştırmalar: BM25+RRF ve Model Seçenekleri

Aşağıdaki sayılar ana depodaki `arastirma/ortak-karsilastirma-1/results/` kayıtlarından ve [nihai model tablosundan](arsiv/NIHAI_MODEL_TABLOSU.md) doğrudan alınmıştır.

### Neden BM25+RRF eklemedik?

80 sorguluk `selection` bölümünde (yön başına 20 sorgu) ve 120 sorguluk `final` bölümünde (yön başına 30 sorgu) `a-e5-bm25-rrf.json` (`e5-small + BM25 + RRF`) ile `a-e5-ce5.json` (`e5-small + Cross-Encoder`) karşılaştırması:

| Koşul | Bölüm | n | Hit@1 | Hit@5 | MRR@5 | `en-tr` Hit@1 | `tr-en` Hit@1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `a-e5-ce5` | `selection` | 80 | 72/80 (0.9000) | 80/80 (1.0000) | 0.9479 | 0.8000 | 0.9500 |
| `a-e5-bm25-rrf` | `selection` | 80 | 66/80 (0.8250) | 79/80 (0.9875) | 0.8958 | 0.6000 | 0.8500 |
| `a-e5-ce5` | `final` | 120 | 98/120 (0.8167) | 115/120 (0.9583) | 0.8753 | 0.7667 | 0.6667 |
| `a-e5-bm25-rrf` | `final` | 120 | 84/120 (0.7000) | 111/120 (0.9250) | 0.7943 | 0.4000 | 0.6000 |

BM25+RRF, sözcük örtüşmesinin az olduğu çapraz dil yönlerinde (`en-tr` ve `tr-en`) sıralamayı belirgin biçimde bozdu. Bu nedenle hibrit BM25+RRF katmanı eklenmedi.

### Sonraki Adım Olarak Model Seçenekleri (Uygulanmadı)

120 sorguluk `final` bölümünde (yön başına 30 sorgu) daha büyük çok dilli modellerin yön bazlı Hit@1 ve kaynak maliyetleri (`a-bge-m3.json`, `a-e5-large.json`, [NIHAI_MODEL_TABLOSU.md](arsiv/NIHAI_MODEL_TABLOSU.md)):

| Model | Genel Hit@1 | `en-en` | `en-tr` | `tr-en` | `tr-tr` | Hit@5 | MRR@5 | p95 | Tepe RAM | Doğru / Yanlış Kabul |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E5-base (mevcut 0.4.0) | 109/120 (0.9083) | 0.9667 | 0.9000 | 0.8000 | 0.9667 | 1.0000 | 0.9458 | 19,24 ms | 1.706 MiB | 79/120 / 13/120 |
| BGE-M3 (`a-bge-m3`) | 113/120 (0.9417) | 0.9667 | 0.9333 | 0.8667 | 1.0000 | 1.0000 | 0.9681 | 56,88 ms | 2.582 MiB | 107/120 / 9/120 |
| E5-large (`a-e5-large`) | 118/120 (0.9833) | 1.0000 | 0.9667 | 0.9667 | 1.0000 | 1.0000 | 0.9882 | 60,38 ms | 2.642 MiB | 92/120 / 13/120 |

*(Not: E5-base satırındaki p95, RAM ve kabul/ret sütunları [NIHAI_MODEL_TABLOSU.md](arsiv/NIHAI_MODEL_TABLOSU.md) kaydından, Hit@1/Hit@5/MRR@5 değerleri 0.4.0 tarihsel final koşusundan alınmıştır.)*

BGE-M3 ve E5-large özellikle `tr-en` ve `en-tr` ilk sıra başarısını yükseltir; ancak sorgu gecikmesini yaklaşık 3 katına çıkarır ve ~2,6 GiB bellek gerektirir. Bu modeller ürüne uygulanmamıştır; geçiş kararı kullanıcı onayına bağlıdır.

---

## 6. Yeniden Üretim Komutları

```sh
# 1. 0.4.0 kalite koşusu (calibrate -> freeze -> evaluate -> analiz)
PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py calibrate \
  --model-dir .runtime/mac-e5-fresh-20261208 \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --product-commit 93a8208d32b7110bcbf59b21fe01a2c33a881432 \
  --output artifacts/quality/dev-20261216

PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py freeze \
  --model-dir .runtime/mac-e5-fresh-20261208 \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --product-commit 93a8208d32b7110bcbf59b21fe01a2c33a881432 \
  --calibration artifacts/quality/dev-20261216/calibration.json \
  --output artifacts/quality/freeze-20261216.json

PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py evaluate \
  --model-dir .runtime/mac-e5-fresh-20261208 \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --product-commit 93a8208d32b7110bcbf59b21fe01a2c33a881432 \
  --freeze artifacts/quality/freeze-20261216.json \
  --split final --panel mixed \
  --reuse-index artifacts/quality/dev-20261216/views/base/index \
  --output artifacts/quality/final-mixed-20261216

PYTHONPATH=src .venv/bin/python -B tools/evaluate_product.py evaluate \
  --model-dir .runtime/mac-e5-fresh-20261208 \
  --dependency-lock provenance/runtime-constraints-py313.txt \
  --product-commit 93a8208d32b7110bcbf59b21fe01a2c33a881432 \
  --freeze artifacts/quality/freeze-20261216.json \
  --split final --panel historical \
  --reuse-index artifacts/quality/dev-20261216/views/base/index \
  --output artifacts/quality/final-historical-20261216

.venv/bin/python -B tools/analyze_quality.py \
  artifacts/quality/final-mixed-20261216/rows.jsonl \
  artifacts/quality/final-historical-20261216/rows.jsonl \
  --output-dir artifacts/quality-analysis/20261216

# 2. gelistirme-v1 alan dışı kontrolü
PYTHONPATH=src .venv/bin/python -B tools/evaluate_gelistirme_v1.py

# 3. Ölçek deneyi (çeldirici derlemi + 480 / 1480 / 5480 ölçümü)
.venv/bin/python -B tools/build_scale_corpus.py
PYTHONPATH=src .venv/bin/python -B tools/scale_experiment.py --sizes 480,1480,5480

# 4. Tüm birim testleri
PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests
```
