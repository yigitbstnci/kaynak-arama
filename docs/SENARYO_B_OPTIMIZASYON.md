# Senaryo B — Önbellek, Çıkarım, İşçi ve Kullanılabilirlik Optimizasyonları

**Tarih:** 17 Aralık 2026  
**Sürüm:** Kaynak Arama 0.4.0 (`codex/senaryo-b-optimizasyon`)  
**Ortam:** macOS ARM64, Python 3.13, PyTorch 2.15.0 (4 CPU iş parçacığı), yerel sabit `E5-base` + `XLM-R QA` modelleri.

## Yapılan değişiklikler

1. **Önbellek ve sıcak yol iyileştirmeleri:**
   - [worker.py](../src/kaynak_arama/worker.py): Çekirdek MCP arama işçisine `SnapshotCache` eklendi; sıcak sorgularda her seferinde tam SQLite/vektör doğrulaması kaldırıldı.
   - [sessions.py](../src/kaynak_arama/evidence/sessions.py) ve [preserve.py](../src/kaynak_arama/evidence/preserve.py): `SearchSessions` ve `PreserveSearch` akışlarına modelsiz `CatalogCache` bağlandı.
   - [index.py](../src/kaynak_arama/index.py): `metadata` tablosuna tek satırlık `('snapshot_id', ...)` anahtarı eklendi (`published_snapshot_id` artık tüm `metadata.state` JSON'ını ayrıştırmıyor; eski v2 indeksler için geriye uyumlu fallback korunuyor). `update_index` tam tablo sil-yaz yerine yalnız değişen/eklenen/silinen satırları işliyor.
   - [service.py](../src/kaynak_arama/service.py) ve [search.py](../src/kaynak_arama/evidence/search.py): `SnapshotCache` iş parçacığı güvenli hâle getirildi; belge/parça/geçerlilik haritaları önbelleklendi; `_validated_matrix` doğrudan `np.empty` tahsis ediyor; `update_index` salt-okunur `_read_state` öndenetimiyle çift tam yüklemeyi kaldırdı.
   - [chunking.py](../src/kaynak_arama/chunking.py): Paragraf sonu eşlemesindeki O(P×W) döngü `bisect_right` ile değiştirildi.
2. **CPU çıkarım ve bellek yönetimi:**
   - [qa.py](../src/kaynak_arama/evidence/qa.py) ve [search.py](../src/kaynak_arama/evidence/search.py): XLM-R QA için uzunluğa göre sıralı dinamik batch padding, vektörel NumPy `decode_window` ve YAML frontmatter'ı `body_start` ile atlama eklendi.
   - [encoder.py](../src/kaynak_arama/encoder.py) ve [runtime.py](../src/kaynak_arama/runtime.py): Tek geçişli tokenization, belge indekslemede uzunluk-sıralı batching ve tek seferlik `torch.set_num_interop_threads(1)` eklendi.
   - [evidence/worker.py](../src/kaynak_arama/evidence/worker.py), [evidence/mcp.py](../src/kaynak_arama/evidence/mcp.py) ve [evidence/app.py](../src/kaynak_arama/evidence/app.py): E03 MCP için `spawn` tabanlı `E03WorkerEngine` eklendi; boşta kalma süresi dolduğunda modeli tutan alt süreç sonlandırılarak RSS işletim sistemine gerçekten iade ediliyor.
3. **Preserve, oturum köprüsü ve CLI/ajan ergonomisi:**
   - [preserve.py](../src/kaynak_arama/evidence/preserve.py): `detect_query_language` Türkçe özel ad içeren İngilizce soruları yanlışlıkla `"tr"` olarak işaretlemeyecek biçimde düzeltildi.
   - [sessions.py](../src/kaynak_arama/evidence/sessions.py): 4+ harfli Türkçe eklemeli varlıklarda (`"Kütüphane"` → `"Kütüphanede"`) köprü doğrulaması desteklendi; kısa/sembol varlıklarda sıkı sınır korundu.
   - [app.py](../src/kaynak_arama/evidence/app.py), [config.py](../src/kaynak_arama/evidence/config.py) ve [SKILL.md](../src/kaynak_arama/agent_skill/SKILL.md): `continue-search --bridge-json`, `doctor --check-staleness` ve skill içinde somut `bridge` JSON şablonu + çok parçalı doğrulama kuralı eklendi.

## Gerçek model önce/sonra ölçümü (480 XQuAD dosyası)

Aynı makinede ve aynı sabit modellerle (`E5-base`, `XLM-R QA`), `main` baz hattı (`acd871e`) ile `codex/senaryo-b-optimizasyon` karşılaştırması:

| Ölçüm | Baz Hat (`main`) | Senaryo B | Değişim |
|---|---:|---:|---|
| `build_index` (480 dosya / 1.243 parça) | `26,393 s` | **`23,976 s`** | **-%9,2** |
| `update_index` (1 dosya değişimi) | `263,023 ms` | **`230,614 ms`** | **-%12,3** |
| `published_snapshot_id` (ort / p50) | `0,511 / 0,495 ms` | **`0,274 / 0,260 ms`** | **-%46,4** |
| Çekirdek MCP `WorkerManager.search` (ort / p50) | `42,909 / 41,930 ms` | **`19,193 / 18,584 ms`** | **-%55,3 (~2,2×)** |
| E03 `SearchSessions.read_source` (ort / p50) | `25,266 / 25,272 ms` | **`1,708 / 1,719 ms`** | **-%93,2 (~14,8×)** |
| E03 `dev` 40 sorgu (p95 / ort) | `742,13 / 366,18 ms` | **`707,61 / 369,98 ms`** | **p95 -%4,7** |
| E03 `dev` 40 sorgu doğruluk & çıktı özeti | Hit@1 `39/40`, Hit@5 `40/40`, MRR@5 `0,9833`, `35` yanıt / `5` ret | **Hit@1 `39/40`, Hit@5 `40/40`, MRR@5 `0,9833`, `35` yanıt / `5` ret** | `answers_digest` SHA-256 birebir aynı (`e7ee96a3...`) |
| Preserve dil tespiti (TR özel adlı EN sorular) | `0/4` (`"tr"`) | **`4/4` (`"en"`)** | **%100 düzeltildi** |
| E03 MCP boşta bellek (RSS) | Yüklü `1.896,8 MiB` → Boşta `1.035,2 MiB` | Yüklü `1.933,7 MiB` *(ana süreç `72,1 MiB`)* → Boşta **`72,05 MiB`** | **-963,2 MiB (-%93,0)** |

## Doğrulama

- `PYTHONPATH=src:.:tests .venv/bin/python -B -m unittest discover -s tests` → **271/271 test geçti** (9 yeni test: [test_senaryo_b_optimizations.py](../tests/test_senaryo_b_optimizations.py)).
- `.venv/bin/python -B tools/check_handoff.py` → **GEÇTİ**.
