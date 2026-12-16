# Mimari ve sınırlar — 0.4.0

Kaynak Arama, yerel Türkçe/İngilizce `.md` ve `.txt` arşivlerinde anlam benzerliğine
göre ilgili en çok beş farklı dosyayı bulur, XLM-RoBERTa QA modeliyle kısa yanıt adayı
seçer, isteğe bağlı geçerlilik tarihlerini değerlendirir ve dil modeli (host LLM) ile
sınırlı ikinci arama oturumları yürütür. İsteğe bağlı `preserve-search` aracı, Türkçe
sorgularda özgün ret kararını koruyarak yerel Marian çevirisiyle çift dilli arama yapar.

Hızlı kurulum için [README.md](../README.md), teknik paket/CLI ayrıntıları için
[KURULUM.md](KURULUM.md), MCP bağlantısı için [MCP.md](MCP.md) ve
[AGENT_KURULUM.md](../AGENT_KURULUM.md), bağlam/tarih kuralları için
[BAGLAMLI_ARAMA.md](BAGLAMLI_ARAMA.md), temel çekirdek sözleşmesi için
[URUN_SOZLESMESI.md](URUN_SOZLESMESI.md) kullanılır.

## Akış ve modüller

```mermaid
flowchart LR
    USER[CLI / calistir.py] --> APP[evidence/app.py]
    HOST[Ajan / host LLM] -->|yerel stdio MCP| EMCP[evidence/mcp.py — 8 araç]
    APP --> E03[evidence/search.py]
    EMCP --> E03
    EMCP --> SESS[evidence/sessions.py]
    EMCP --> PRES[evidence/preserve.py]
    APP --> SESS
    APP --> PRES
    E03 --> SVC[service.py — çekirdek arama]
    E03 --> QA[evidence/qa.py — XLM-R QA]
    PRES --> E03
    PRES --> TR[evidence/translation.py — Marian TR->EN]
    SVC --> IDX[(SQLite snapshot — index.py)]
    SVC --> E5[encoder.py — E5-base CPU]
    SESS --> SDB[(sessions.sqlite3)]
    CORECLI[kaynak-arama / mcp_server.py] --> SVC
```

### Çekirdek katmanı (`src/kaynak_arama/`)

| Modül | Sorumluluk |
|---|---|
| [service.py](../src/kaynak_arama/service.py) | Ortak `build_index`, `update_index`, `search_sources`, `search_with_snapshot`, `read_source` API'si; vektörleştirilmiş kosinüs skorlaması ve dosya sıralaması. |
| [index.py](../src/kaynak_arama/index.py) | Biçim 2 SQLite snapshot'ı, temsil/bağlam/metadata bütünlüğü, atomik güncelleme, parça vektör önbelleği ve doğrulanmış bellek içi snapshot önbelleği. |
| [sources.py](../src/kaynak_arama/sources.py), [chunking.py](../src/kaynak_arama/chunking.py), [source_metadata.py](../src/kaynak_arama/source_metadata.py) | Arşiv sınırı, ham UTF-8 okuma/SHA256, 60/12 sözcük + Markdown başlık/paragraf parçalama, YAML frontmatter ve `.kaynak-arama-metadata.json` geçerlilik kuralları. |
| [encoder.py](../src/kaynak_arama/encoder.py), [assets.py](../src/kaynak_arama/assets.py), [runtime.py](../src/kaynak_arama/runtime.py) | Sabit dosya hash doğrulamalı E5-base CPU kodlayıcı, ortak model indirme/doğrulama motoru (`e5`, `qa`, `translation`) ve merkezi CPU thread yapılandırması. |
| [cli.py](../src/kaynak_arama/cli.py), [mcp_server.py](../src/kaynak_arama/mcp_server.py), [worker.py](../src/kaynak_arama/worker.py) | Yalnız E5 çekirdek CLI'si (`v1.0` sözleşme) ve 2 araçlı boşta kapanan işçili çekirdek MCP sunucusu. |

### Kanıt, oturum ve Preserve katmanı (`src/kaynak_arama/evidence/`)

| Modül | Sorumluluk |
|---|---|
| [app.py](../src/kaynak_arama/evidence/app.py), [config.py](../src/kaynak_arama/evidence/config.py), [formatting.py](../src/kaynak_arama/evidence/formatting.py), [integrations.py](../src/kaynak_arama/evidence/integrations.py) | `calistir.py` / `kaynak-arama-e03` CLI akışı, `setup`/`doctor`, terminal çıktısı, `agent-config` ve proje içi skill kurulumu. |
| [search.py](../src/kaynak_arama/evidence/search.py), [qa.py](../src/kaynak_arama/evidence/qa.py) | `E03Search` (E5 sıralama + XLM-R tam metin örtüşen pencere QA yanıt seçimi), alıntı/ofset/hash doğrulaması ve tarihsel geçerlilik işaretlemesi. |
| [sessions.py](../src/kaynak_arama/evidence/sessions.py) | Host LLM güdümlü en fazla 2 aramalı oturumlar, literal alıntılı `bridge` doğrulaması ve kalıcı `sessions.sqlite3` günlüğü. |
| [preserve.py](../src/kaynak_arama/evidence/preserve.py), [translation.py](../src/kaynak_arama/evidence/translation.py), [fetch_translation.py](../src/kaynak_arama/evidence/fetch_translation.py) | Özgün ret kararını koruyan çift dilli `preserve-search`, yerel Marian (`Helsinki-NLP/opus-mt-tr-en`) çevirisi ve sıra cezalı aday yeniden sıralaması. |
| [mcp.py](../src/kaynak_arama/evidence/mcp.py), [contracts.py](../src/kaynak_arama/evidence/contracts.py) | 8 araçlı `0.4.0` stdio MCP sunucusu, boşta model bırakma (`--idle-timeout-seconds`) ve JSON Schema Draft 2020-12 sözleşmeleri. |

Parçalar varsayılan olarak **60 sözcük / 12 örtüşme** ile oluşturulur; Markdown
başlık zinciri arama temsiline eklenir ama alıntı metnine katılmaz. Dosyanın en yüksek
parça puanı dosya puanıdır; eşit parçada küçük başlangıç ofseti, eşit dosya puanında
POSIX göreli yolun Unicode sırası seçilir. Kesit en fazla **600 Unicode kod noktasıdır**.
Çekirdek tasarım gerekçeleri [ADR 001](arsiv/ADR_001_CEKIRDEK.md) ve
[ADR 002](arsiv/ADR_002_ISCI.md), `0.4.0` bağlam/oturum kuralları
[BAGLAMLI_ARAMA.md](BAGLAMLI_ARAMA.md), Preserve tasarımı [PRESERVE.md](PRESERVE.md)
içindedir.

## Ortak API örneği

Örnek, daha önce `kurulum.py` veya `build_index` ile oluşturulmuş bir indeks ve
hazırlanmış yerel modelleri kullanır. Yollar örnektir.

```python
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.service import read_source

engine = E03Search(
    "/tam/yol/indeks",
    "/tam/yol/sabit-qa-modeli",
    model_dir="/tam/yol/sabit-e5-base",
)
found = engine.search("Yerel depolama için hangi veritabanı seçildi?")
if found["results"]:
    source = read_source("/tam/yol/indeks", found["results"][0]["source_id"])
    print(source["status"], found["best_answer"])
```

Yalnız E5 çekirdek araması için `from kaynak_arama.service import search_sources`
doğrudan kullanılabilir.

## Yerel çalışma, güncellik ve sınırlar

Bağımlılıklar ve sabit model dosyaları hazır olduğunda indeksleme, güncelleme, arama,
kısa yanıt seçimi, çeviri ve kaynak okuma tamamen yerel CPU üzerinde çalışır; arama
sırasında ağa bağlanılmaz. Host LLM kullanılıyorsa araçtan dönen alıntıların ve
dosya yollarının hangi sağlayıcıya gönderileceği seçilen host'a bağlıdır.

- **Kaynak sınırı:** Yalnız UTF-8 `.md` ve `.txt` dosyaları taranır. PDF, Word,
  web sayfası, OCR ve arka planda dosya izleme yoktur. Gizli yollar, symlink/junction
  ve indeks dizini dışlanır; kök dışına okuma engellenir.
- **Manuel güncelleme:** Dosya eklendiğinde, değiştiğinde, silindiğinde veya yeniden
  adlandırıldığında `update` çalıştırılır. `read_source` modeli yüklemeden mevcut
  dosyayı okur ve indeks hash'ine göre `current`, `changed` veya `missing` döndürür.
- **Geçerlilik metadata'sı:** `validity.status` (`active`, `future`, `expired`,
  `superseded`, `unknown`) belgede veya `.kaynak-arama-metadata.json` yan dosyasında
  beyan edilen tarihlere dayanır; `semantic_validity_verified` daima `false`'tur.
  Tarih seçimi (`--as-of`) eski dosya sürümlerini geri getirmez; çelişen notlarda
  otomatik doğruluk kararı vermez.
- **Token ve bellek sınırları:** E5 girdisi önek dahil 512 token, XLM-R QA penceresi
  384 token (stride 128, max answer 30 token), Marian çeviri girdisi 512 token ile
  sınırlıdır. `0.4.0` MCP sunucusu modelleri ilk aramada tembel yükler;
  `--idle-timeout-seconds` (varsayılan `300` sn) boyunca model kullanan çağrı gelmezse
  yüklü modellerin bellek referansları serbest bırakılır.
- **CPU thread ayarı:** `KAYNAK_ARAMA_THREADS` ortam değişkeni (varsayılan `4`) E5,
  QA ve Marian çıkarımında ortak PyTorch thread sayısını belirler.

## Skor, kalite ve platform kapsamı

- **E5 dosya sıralaması ([KALITE_SONUCLARI.md](arsiv/KALITE_SONUCLARI.md)):** 480 karışık
  XQuAD dosyasında 60 final sorusunun **60/60'ında (%100)** bilinen kaynak ilk 5'te
  bulundu (hedef ≥54/60); 240/235 kaynaklı 4 yönlü tarihsel panelde **120/120 (%100)**.
  Yeni indekste `weak_threshold=None` (`match_status: uncalibrated`) varsayılandır;
  puanlar doğruluk olasılığı değildir ve düşük puanlı adaylar gizlenmez.
- **XLM-R kısa yanıt ve Preserve ([PROJE.md](PROJE.md), [PRESERVE.md](PRESERVE.md)):**
  Aynı 60 final sorusunda standart E03 birebir eşleşme **38/60 (%63,3)** (ek anlam
  incelemesi **48/60**), Preserve **39/60 (%65,0)**; ek 60 Türkçe soruda Preserve
  birebir eşleşmeyi **14 → 20/60**'a taşıdı. Tüm XQuAD verisi önceden görülmüştür;
  kişisel arşiv başarısına doğrudan genellenmez.
- **Platform ve maliyet:** `0.2.0` E5 çekirdek maliyeti
  [MALIYET_SONUCLARI.md](arsiv/MALIYET_SONUCLARI.md) içinde; `0.4.0` kurulum/işlev
  doğrulaması Mac ARM64 ile Ubuntu/Windows Python 3.12 ve 3.13 CI matrisinde
  ([BAGLAMLI_ARAMA_DOGRULAMA.md](BAGLAMLI_ARAMA_DOGRULAMA.md)) kayıtlıdır.
  `0.4.0` sonrası sıcak arama süresi optimizasyonu [ARAMA_OPTIMIZASYONU.md](ARAMA_OPTIMIZASYONU.md)
  raporundadır.

## Köken, lisans ve atıf

- **E5 arama modeli:** [model_spec.json](../src/kaynak_arama/model_spec.json) ve
  [provenance/e5-base.json](../provenance/e5-base.json) (`intfloat/multilingual-e5-base`, MIT).
- **QA modeli:** [qa_model_spec.json](../src/kaynak_arama/evidence/qa_model_spec.json)
  (`deepset/xlm-roberta-base-squad2`, CC BY 4.0).
- **Çeviri modeli:** [translation.json](../src/kaynak_arama/evidence/translation.json)
  (`Helsinki-NLP/opus-mt-tr-en`, Apache 2.0).
- **Veri:** [XQuAD kökeni](../fixtures/xquad/provenance.json),
  [atıf/dönüşüm notu](../fixtures/xquad/corpus_license.txt),
  [upstream LICENSE](../fixtures/xquad/raw/xquad/LICENSE) ve
  [CC BY-SA 4.0 metni](../fixtures/xquad/raw/xquad/CC-BY-SA4.0.txt).
- **Kod:** [TEKNIK_DEVIR.md](arsiv/TEKNIK_DEVIR.md) ve
  [provenance/import-manifest.json](../provenance/import-manifest.json). Veri lisansı
  kod lisansı olarak uygulanmaz. `experiments/decision_model/` altındaki dosyalar
  dondurulmuş tarihsel deney kanıtı olarak korunur; aktif ürün kodu `src/kaynak_arama/`
  altındadır.
