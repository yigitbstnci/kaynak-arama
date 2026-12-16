# İterasyon 1 bağımsız davranış doğrulaması

**Son kanıt:** 8 Aralık 2026 (Türkiye saati; aşağıdaki koşu zamanları UTC).
Son ürün kaynakları sabitlendikten sonra bağımsız kabul paketindeki **21/21**
test geçti. Koordinatörün aynı kaynaklarla yürüttüğü bütün paket **52/52**,
gerçek E5 CLI smoke **6/6 işlem** geçti. Bunlar ilk CLI diliminin kanıtıdır;
K01–K22 veya nihai ürün teslimi tamamlanmış sayılmaz.

Bu çalışma P03/#3 içindir. Ortak servis API'si dışarıdan çağrılır; bağımsız
doğrulama rolü uygulama kodunu değiştirmedi. Dört boyutlu
`test/contract-fixture-not-e5` encoder kontrollü davranış örneğidir;
E5-base, kaynak bulma kalitesi veya platform kabulü değildir.

## Bağımsız davranış koşusu

Son ürün kaynakları sabitlendikten sonra repo kökünden gerçekten çalıştırılan
komut:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m unittest discover \
  -s tests -p test_contract_acceptance.py -v
```

| Alan | Gerçek bağımsız koşu kaydı |
|---|---|
| Başlangıç / bitiş (UTC) | `2026-12-07T21:43:22.017195+00:00` / `2026-12-07T21:43:22.442413+00:00` |
| Ortam | `macOS-27.2.1-arm64-arm-64bit-Mach-O`; CPU mimarisi `arm64` |
| Python / bağımlılıklar | Python `3.13.0`, NumPy `2.5.5`, jsonschema `4.23.0` |
| Ürün sürümü | `0.1.0` geliştirme çalışma alanı; commit yerine aşağıdaki tam kaynak hash'leriyle sabitlenmiştir. |
| Encoder | `test/contract-fixture-not-e5`, revision `v1`, backend `fixture`, boyut `4` |
| Veri / etiket | Gerçek geçici `.md/.txt` dosyaları; baytlar ve değişim adımları test dosyasında tanımlı. XQuAD veya kalite etiketi kullanılmadı. |
| Ayarlar | Varsayılan `chunk_words=60`, `chunk_overlap=12`, `excerpt_chars=600`, `weak_threshold=null`; ilgili testlerde `2/0` parçalama veya yalnız kontrollü `weak_threshold=0.5`. Bu eşik ürün kalibrasyonu değildir. |
| Skor karşılaştırması | Artımlı/taze, yeniden yükleme ve eşzamanlı güncelleme fixture sonuçlarında tam eşitlik; kontrollü maksimum skorda `assertAlmostEqual(..., places=6)`. Gerçek E5 final toleransı değildir. |
| Sonuç | Çıkış kodu `0`; `Ran 21 tests in 0.283s`, `OK` |

Test dosyasının SHA256 değeri fixture verisini, senaryo adımlarını ve ayarlarını
birlikte tanımlar. İndeksler diske yazılır ve ayrı Python yorumlayıcısında
tekrar açılır. Geçici arşiv/indeksler koşu sonunda temizlenir; kalıcı örnek
indeks teslimi değildir. Arama, okuma ve hata gövdeleri sürümlü JSON şemalarıyla
doğrulanır. `tools/check_handoff.py` şema/örnek hazırlığı ayrı kontroldür.

### Son kaynak ve test kimlikleri

Aşağıdaki dosyalar son test kaydıyla ve E5 smoke kaydının dokuz ürün dosyasıyla
bağımsız karşılaştırıldı; hash uyuşmazlığı yoktu.

| Dosya | SHA256 |
|---|---|
| `src/kaynak_arama/__init__.py` | `1b69edb0d689ee0650051c9ac83eea1ac1a20b47ca878eeb85c5710f58ba3f53` |
| `src/kaynak_arama/__main__.py` | `935a1c1166b0c1ea35a82256345000bf2c73ded718d77773bc27a71ecce28f7d` |
| `src/kaynak_arama/cli.py` | `49a80abaeeceeb7534e7c8e50bb6e37959678f8b440514e7751f1426e7d41247` |
| `src/kaynak_arama/encoder.py` | `24c5955bb41d1738af98451614bcd6eae75b0a9d2109ccdf339ad7538b108389` |
| `src/kaynak_arama/errors.py` | `a56b35331456ad653ae8a140ab221e8528780cf64232fcc5e8e2b44bc6b3b997` |
| `src/kaynak_arama/index.py` | `c960f985279984a89a0c1f409bfe12178d4b51f907a38c40d83ac8b0ffb893ac` |
| `src/kaynak_arama/model_spec.json` | `285a5b0c8efee4d557fc4cd52de79600cfcb66c609069b5f7dab607bbeb8225c` |
| `src/kaynak_arama/service.py` | `ff063401c96f7eae5959016946b1a9fd913fd53faa81b5f152aacdd375e770f7` |
| `src/kaynak_arama/sources.py` | `2689c4aea6c11f7655cb6ea6566c39f961b799d7617fe0df2ab12440a602d403` |
| `pyproject.toml` | `9bc3e6b66756732c9aa9f9ee34527e7c1d225186bb4f22d75ae416c291e68571` |
| `tests/test_contract_acceptance.py` | `36ad5e854e397ff636360f02c2e5aa929447681782978dcea1db02a876780b60` |
| `tests/test_core.py` | `f778b0306ef12dfced038acda1e115c53b6273c1e2bb25482a6db8508a44229c` |
| `tests/test_cli.py` | `e7247945e38f1313cb9a568a398bd253c9bcff2c5708ffe8bae96c0f6a3b200a` |
| `tools/smoke_real_cli.py` | `0bb6ef18eb2a73695eda22007ef7aa7e144d9ea8567ecfb8ba74440fff7df2d3` |
| `schemas/search_sources.output.schema.json` | `56b4f30a16bda29f5c06149e6aa02beed4c3bc05a3ff08ce1a7c7cef55c7363a` |
| `schemas/read_source.output.schema.json` | `8f023bfb5dec12599a97a885445429a47c799917b0595272e1c5d02c9a5c44e3` |
| `schemas/error.schema.json` | `0bd29d3a1b678cc4dc1891cedb07a620467afd14786ad86012ae9872ae8da380` |

Dokuz ürün dosyasının `yol -> SHA256` eşlemesinin `sort_keys=True` ve
`separators=(',', ':')` ile JSON serileştirilip hash'lenmiş kimliği:
`704c34f610e65cf8f758dd68494ed78855a9ebb92a50c10cdfdd68e1d4c208c9`.

### Ham bağımsız unittest çıktısı

```text
test_active_update_keeps_old_snapshot_and_rejects_second_writer ... ok
test_changed_and_missing_source_read_current_bytes_without_factory ... ok
test_changed_source_reuses_its_unchanged_chunk ... ok
test_corrupt_index_fails_instead_of_returning_a_success ... ok
test_distinct_top_five_sources_and_equal_score_path_order ... ok
test_empty_archive_and_invalid_requests_are_explicit ... ok
test_empty_source_is_readable_but_is_not_a_search_candidate ... ok
test_equal_scores_follow_unicode_relative_path_order ... ok
test_failed_update_preserves_previous_valid_snapshot ... ok
test_hidden_output_and_outside_symlinks_are_not_indexed_or_read ... ok
test_invalid_utf8_is_not_silently_accepted_as_source_text ... ok
test_maximum_chunk_score_determines_file_rank ... ok
test_original_query_and_semantic_candidate_without_literal_match ... ok
test_own_visible_index_directory_is_excluded_from_archive ... ok
test_persisted_search_is_reproducible_without_source_reencoding ... ok
test_read_source_in_fresh_process_imports_no_model_library ... ok
test_search_uses_last_snapshot_until_manual_update ... ok
test_unicode_crlf_evidence_and_fewer_than_five_sources ... ok
test_unicode_offsets_after_emoji_and_crlf_are_code_points ... ok
test_updates_match_fresh_index_and_reuse_unchanged_vectors ... ok
test_weak_score_is_marked_without_hiding_candidate ... ok

----------------------------------------------------------------------
Ran 21 tests in 0.283s

OK
```

Her satırdaki `test_contract_acceptance.ContractAcceptanceTests` sınıf adı
okunabilirlik için kısaltılmıştır. Aynı 21 testin tam adları, koordinatörün
son 52 test koşusunun [ham çıktısında](../../artifacts/iteration-1/unit-tests.txt)
da bulunur.

## Bağımsız kriter matrisi

Bu tablodaki sonuç, yalnız tanımlı kontrollü senaryolar için **Geçti** anlamına
gelir. Bütün ürün ve platform kapsamındaki kriterler otomatik olarak geçmez.

| Kriter | İlk dilimde doğrulanan senaryo | Kanıtın sınırı |
|---|---|---|
| K01 | `.md/.txt`; gizli dosya/dizin, kapsam dışı uzantı ve kendi görünür indeks dizininin hariç tutulup raporlanması; kök dışı symlink'in indekslenmemesi/okunmaması | Bütün platform/izin koşulları ve ileride eklenecek bütün çıktı türleri denenmedi. |
| K03 | Aynı kalıcı indeksin yeni API çağrısı, yeni encoder ve ayrı Python sürecinde aynı sonucu vermesi | Gerçek E5 temiz kurulum veya kalıcı örnek indeks teslimi değildir. |
| K04 | Beşten az kaynak ve ilk beş farklı dosya; maksimum parça puanı; eşit dosya puanında Unicode POSIX göreli yol, eşit parçada küçük ofset; boş dosyanın aday olmaması | E5 kaynak bulma kalitesi ölçülmedi. |
| K05 | TR/EN, emoji, CRLF ham bayt hash'i; emoji/CRLF sonrasında başlayan kesitin Unicode ofsetleri; gerçek birebir eşleşme; birebir eşleşme bulunmadan anlamsal aday sunulması | LLM'nin nihai cevap doğruluğu ölçülmedi. |
| K06 kısmi | Kontrollü düşük puanın `weak` işaretiyle korunması; varsayılan `uncalibrated`; puanın olasılık olmadığı uyarısı | Geliştirme verisinde durum kuralı kalibrasyonu yapılmadı. |
| K07 | Boş arşiv ve boş dosya; geçersiz sorgu/kimlik, eksik/bozuk indeks, bilinmeyen kaynak ve geçersiz UTF-8; özgün sorgunun korunup embedding kırpmasının bildirilmesi | MCP taşıması ve bütün hata koşulları denenmedi. |
| K08 | Ekleme, gövde/metaveri değişimi, silme ve yeniden adlandırmada artımlı/taze sıra-skor-yol-kesit eşitliği; manuel `update` öncesi aramanın eski snapshot'ı kullanması | Ölçek ve gerçek E5 sayısal tolerans ölçülmedi. |
| K09 | Değişikliksiz güncelleme ve sorguda kaynak kodlanmaması; yeniden adlandırma/silmede ve değişen dosyanın değişmeyen parçasında vektör yeniden kullanımı | Gerçek model maliyet ölçümü değildir. |
| K10 kısmi | Encoder hatasında önceki snapshot; aktif güncelleme sırasında aramanın önceki tamamlanmış snapshot'ı görmesi; ikinci yazara `INDEX_BUSY`; ilk yazar tamamlandıktan sonra taze indeksle eşit sonuç | Kontrollü eşzamanlılık senaryosudur; bütün zamanlama/işletim sistemi/güç kesilmesi durumları değildir. |
| K11 | Boş dosya dahil `current/changed/missing`; mevcut metin/iki hash ilişkisi; encoder fabrikasının çağrılmaması; yeni süreçte E5 nesnesi oluşturulmaması ve model kütüphanelerinin yüklenmemesi | MCP adaptörü ve ağır işçinin boşta kapanma davranışı değildir. |

Önceki 17 teste dört dar dış API kontrolü eklendi: boş dosya, özgün/kırpılmış
sorgu ve birebir eşleşmesiz aday, manuel güncelleme öncesi snapshot ve aktif
yazar sırasında okuma/ikinci yazarı reddetme. Eşzamanlılık testinde encoder
`Event` ile tutulur; aramalar eski snapshot'a eşittir. `finally` bloğu yazarı
serbest bırakıp birleştirir; tamamlanan yeni snapshot taze indeksle karşılaştırılır.

## Çekirdek ve CLI kanıtlarının ayrı incelemesi

`sources.py`, `index.py`, `service.py`, `encoder.py` ve CLI salt okunur olarak
sözleşmeye göre incelendi. Ham bayt hash'i, Unicode ofsetleri, maksimum parça
sıralaması, eşitlik sırası, model/temsil uyumsuzluğu ve SQLite işlemiyle tam
snapshot yayımlama yolları incelendi. `read_source` katalog ve dosya okuma
yolunda encoder edinmez.

Önceki tarama politikası kimliği eksikliği `SCAN_POLICY` ve `schema_version`
alanlarıyla giderilmişti. Son incelemede tanınan eski uyumsuz indekslerin
farklı tablo düzeni için explicit rebuild yolu ayrıca düzeltildi: şema ve
satırlar aynı SQLite transaction'ında yenileniyor; uyumsuz eski vektörler
kullanılmıyor. `update/search/read_source` uyumsuz kaydı kullanmıyor. Geçerli
indekste encoder değişimi de eski temsilleri yeniden kullanmıyor.

Bunlar ayrı `test_core.py` destekleyici regresyonlarıdır; bağımsız API
paketindeki 21 teste eklenmiş gibi sayılmaz. Son genel koşuda şu kontroller
geçti: uyumsuz format/şema/politika için açık hata ve rebuild; eski farklı
şemanın atomik yeniden kurulması; geç yazma hatasında eski şema/metaveri/vektör
ve veritabanı baytlarının korunması; encoder değişiminde yeniden kodlama;
commit öncesi kontrollü süreç çıkışında önceki snapshot'ın korunması. Fiziksel
güç kesilmesi veya tüm olası eski şemaların geçiş desteği kanıtlanmış değildir.

Koordinatörün son genel test komutu:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -v
```

Son [koşu kaydı](../../artifacts/iteration-1/unit-tests.json):
`2026-12-07T21:41:08.870498+00:00`–`2026-12-07T21:41:09.760287+00:00`;
çıkış `0`, `Ran 52 tests in 0.739s`, `OK`.
18 CLI/model hazırlığı + 13 çekirdek + 21 bağımsız davranış testi bulunur.
Ham çıktının SHA256 değeri ve 14 kaynak/test/araç hash'i bağımsız eşleştirildi.

## Gerçek E5 CLI smoke kaydının bağımsız incelemesi

Koordinatörün [son gerçek E5 CLI kaydı](../../artifacts/iteration-1/real-cli-smoke.json)
salt okunur incelendi; bağımsız doğrulayıcı E5 inference koşusunu tekrar etmedi.

| Alan | İncelenen gerçek kayıt |
|---|---|
| Başlangıç (UTC) | `2026-12-07T21:41:09.823760+00:00` |
| Model | `intfloat/multilingual-e5-base`, revision `d128750597153bb5987e10b1c3493a34e5a4502a`; CPU/FP32, 768 boyut, maskeli mean pooling, L2 normalizasyon, 512 token sınırı |
| Ayarlar | `chunk_words=60`, `chunk_overlap=12`, `excerpt_chars=600`, `weak_threshold=null`; sorgu/kaynak önekleri encoder'a ait |
| Ortam | macOS `27.2.1`, ARM64; Python `3.13.0`; ürün `0.1.0`, NumPy `2.5.5`, torch `2.15.0`, transformers `5.25.1`, sentence-transformers `6.3.0` |
| Veri | Dört sentetik gerçek dosya; ilk bayt hash'leri `fixture_sha256` alanında; XQuAD/kalite etiketi yok |
| Çalıştırma | Her işlem ayrı `sys.executable -B -m kaynak_arama` süreci; `PYTHONPATH=<PROJECT>/src` zorlanmış, yerel hazırlanmış model ve çevrimdışı HF ayarları kullanılmış |
| Sonuç | `index`, `search`, `read-source`, değişikliksiz `update`, değişen kaynakla `update`, `search`: altısında da çıkış `0` |

Yeniden üretme biçimi; `MODEL_DIR` önceden hazırlanmış pinli model dizinidir:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B tools/smoke_real_cli.py \
  --model-dir "$MODEL_DIR" --output artifacts/iteration-1/real-cli-smoke.json
```

İki aramada da TR depolama kaynağı birinci, EN depolama kaynağı ikinci geldi;
dört farklı dosya döndü. İlk ve son aramadaki sekiz satırın kaynak kimliği,
ham hash'i, Unicode kesiti ve birebir eşleşme ofsetleri betikteki fixture
baytlarından bağımsız hesaplandı. Arama/okuma gövdeleri JSON şemalarına uydu.
Değişikliksiz güncelleme `encoded_chunks=0/reused_chunks=4` ile aynı snapshot'ı,
değişen tek kaynak `encoded_chunks=1/reused_chunks=3` ile yeni snapshot'ı verdi.

Dört fixture hash'i, dokuz ürün dosyası hash'i ve model revision'ı eşleşti.
Taşınabilir yollar artık `<SMOKE_ARCHIVE>/dosya` biçiminde; eski
`/private<SMOKE_ARCHIVE>` kalıntısı yoktur. Bunlar açılabilir gerçek yol değil,
geçici kökün yer tutucularıdır. Gerçek yol/ham hash/kesit kontrolleri smoke
betiğinde arşiv silinmeden önce yürütülür. Bu tek sentetik sorgu Hit@5 kabulü,
sıcak oturum/işçi ömrü veya temiz platform kurulumu değildir.

## Wheel paketinin bağımsız kontrolü

[Wheel doğrulama kaydı](../../artifacts/iteration-1/wheel-verification.json)
`2026-12-07T21:41:31.697410+00:00` zamanına aittir. Paket:
`kaynak_arama-0.1.0-py3-none-any.whl`; SHA256:
`a694159e7fcd4ec76daab3ddedef6039bba97d90147658e229051069004e0b9d`.

Bağımsız doğrulayıcı `2026-12-07T21:42:52.639278+00:00` UTC kontrolünde wheel
hash'ini ve içindeki dokuz ürün dosyasının kaynak baytlarıyla eşitliğini tekrar
hesapladı. Wheel geçici dizine açılıp ayrı `.venv/bin/python -I -S -B` sürecinde
`kaynak_arama.cli` ve `kaynak_arama.encoder` içe aktarıldı; NumPy/torch/
transformers/sentence-transformers yüklenmedi ve `isolated wheel import passed`
çıktısı alındı. Bu kontrol paketleme ve hafif import kanıtıdır; bağımlılıkları
sıfırdan edinilmiş temiz Mac/Windows kurulumu değildir.

## Kanıt dosyalarının kimlikleri

| Kanıt | SHA256 |
|---|---|
| [unit-tests.json](../../artifacts/iteration-1/unit-tests.json) | `5f5b69358249d6076d8a76c3284e608129d9abe9c80de4cd22a6b858beeb65f2` |
| [unit-tests.txt](../../artifacts/iteration-1/unit-tests.txt) | `e5a4a753d71579400a4631db941c9613f0b6a4f7167e3276885e3423eb947977` |
| [real-cli-smoke.json](../../artifacts/iteration-1/real-cli-smoke.json) | `e9c24306e7b8e1254c63ac6fc74916d1f7bb466c58189d18381cba3a3ff27ebe` |
| [wheel-verification.json](../../artifacts/iteration-1/wheel-verification.json) | `86dbb2bc275e11c84366e1a3a9ccf95a9a5d95dd91138894942ce76caa6526d4` |

## İş kapsamı ve kalan kabul kapıları

| İş | Bu belgede ilişkilendirilen kanıt | Kalan sınır |
|---|---|---|
| P01 — Çekirdek | Kalıcı/artımlı indeks, sıralama, gerçek kaynak kanıtı, modelsiz okuma; uyumsuzluk/rebuild ve kontrollü bütünlük regresyonları | Tam K01–K11 ürün/platform kabulü ilan edilmez. |
| P02 — CLI/paket | Gerçek E5 ile altı CLI işlemi; JSON adaptör/hata testleri; final wheel dosya/import kontrolü | Tam temiz kurulum, MCP ve işçi ömrü kapsamı değildir. |
| P03 — Bağımsız doğrulama | 21 dış API testi; kriter matrisi; son 52 test/E5/wheel kanıtlarının bağımsız hash/çıktı incelemesi | Test/rapor yazarının kendi kaydı tek başına nihai kabul değildir; koordinatörün ayrı inceleme kaydı gerekir. |

K01–K22 nihai matrisinin tamamı bu kayıtlarla geçmiş sayılmaz. K02'nin bütün
E5 temsil/uyumsuzluk senaryoları, K06 durum kuralı kalibrasyonu, K10'un bütün
bütünlük/zamanlama koşulları, K12–K14 MCP ve işçi ömrü, K15–K17 dondurulmuş
XQuAD kalite/dil koşuları, K18–K19 gerçek temiz Mac ARM64/Windows x64 kurulumları,
K20 maliyet araştırması, K21 gerçek ajan demosu ve K22 nihai teslim ayrı kanıt
gerektirir. Windows bu çalışmada çalıştırılmadı; fixture sonucu E5 veya kalite
sonucu yerine kullanılmaz.
