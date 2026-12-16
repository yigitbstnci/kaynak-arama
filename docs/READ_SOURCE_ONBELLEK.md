# `read_source` Katalog Önbelleği ve `-shm` İmza Düzeltmesi

**Tarih:** 16 Aralık 2026  
**Kapsam:** 5.480 dosya (28.477 parça, 136.507.392 bayt SQLite) ölçek indeksinde `read_source` ve önbellekli arama gecikmesinin iyileştirilmesi.

## Sorun

`codex/degerlendirme-genisletme` dalındaki 5.480 dosyalık ölçek ölçümünde (`artifacts/scale/20261216/scale-results.json`) şu gecikmeler ölçüldü (60 final sorgusu, 5 ısınma sonrası):

- `read_source` (önbelleksiz): **p50 824,505 ms**, **p95 914,086 ms** (ortalama 860,097 ms).
- `search_with_snapshot` (`SnapshotCache` ile): **p50 452,920 ms**, **p95 973,066 ms** (ortalama 480,460 ms).

İki ayrı neden belirlendi:

1. `read_source` her çağrıda `read_snapshot` çalıştırarak bütün belgeleri yeniden parçalıyor ve bütün vektörlerin SHA-256 özetini yeniden doğruluyordu.
2. `index_file_signature` fonksiyonu SQLite WAL yan dosyası olan `-shm` dosyasının `st_mtime_ns` değerini imzaya katıyordu. macOS WAL kipinde salt okunur `published_snapshot_id` açılışı bile `-shm` değişiklik zamanını güncellediği için önbellek her iki çağrıdan birinde geçersiz sayılıyordu.

## Yapılan değişiklik

1. **`src/kaynak_arama/index.py` (`index_file_signature`):** `-shm` bileşeni imzadan çıkarıldı. İmzada veritabanı dosya istatistikleri, SQLite başlık değişiklik sayacı (`change_counter`) ve `-wal` dosya istatistik/baş-son baytları korundu.
2. **`src/kaynak_arama/service.py` (`CatalogCache` ve `read_source`):** Modelsiz (`numpy` ve `torch` yüklemeyen), iş parçacığı güvenli `CatalogCache` eklendi. Önbellek anahtarı `(index_file_signature, published_snapshot_id)` çiftidir. `read_source` isteğe bağlı `snapshot` ve `catalog_cache` parametrelerini kabul eder.
3. **`src/kaynak_arama/mcp_server.py`:** Sunucu ömrü boyunca tek bir `CatalogCache` tutulur, `read_source` çağrılarında kullanılır ve sunucu kapanırken temizlenir.
4. **`tests/test_catalog_cache.py`:** Önbellek yeniden kullanımı, `update_index` sonrası geçersiz kılma, önbellekli okuma sonrasında bozulan vektörlerin `INDEX_CORRUPT` ile yakalanması, `numpy`/`torch` içe aktarılmaması, `SnapshotCache` ardışık yeniden kullanımı ve MCP entegrasyonu için 7 test eklendi.

## Düzeltme sonrası ölçüm

Aynı 5.480 dosyalık indekste (`.runtime/scale-index-5480-20261216`, `snapshot_id`: `909446ae...88cc`, macOS arm64, Python 3.13.0, PyTorch 2.15.0, 4 iş parçacığı, 60 final sorgusu, 5 ısınma sonrası) `tools/measure_read_cache.py` ile alınan ham sonuçlar `artifacts/scale/20261216/read-cache-remeasure.json` dosyasındadır:

| İşlem | Önce p50 (ms) | Önce p95 (ms) | Sonra p50 (ms) | Sonra p95 (ms) | Sonra ort. (ms) |
|---|---:|---:|---:|---:|---:|
| `read_source` (önbelleksiz) | 824,505 | 914,086 | 906,852 | 1229,907 | 906,840 |
| `read_source` (`CatalogCache`) | — | — | **8,532** | **9,166** | **8,609** |
| `search_with_snapshot` (`SnapshotCache`) | 452,920 | 973,066 | **37,535** | **43,504** | **40,789** |

**Önemli not:** `codex/degerlendirme-genisletme` dalındaki `docs/EK_DEGERLENDIRME.md` belgesinde yer alan önbellekli arama (`SnapshotCache`) süreleri bu `-shm` düzeltmesinden önce ölçülmüştür; her iki çağrıdan birindeki önbellek kaçırması nedeniyle o daldaki p50/p95 değerleri yapay olarak yüksektir.

## Yeniden çalıştırma

```sh
.venv/bin/python -B -m unittest tests/test_catalog_cache.py -v
.venv/bin/python -B -m unittest discover -s tests
.venv/bin/python tools/check_handoff.py
.venv/bin/python -B tools/measure_read_cache.py
```
