# MCP ve işçi doğrulaması

Bu kayıt P04 bağımsız doğrulama kapsamını açıklar. Bütün K01–K22 kapılarının,
temiz kurulumun, Windows x64 desteğinin veya bir ajanın araç kullanım demosunun
geçtiği anlamına gelmez. Kabul ölçütleri
[KABUL_VE_TESLIM.md](KABUL_VE_TESLIM.md), davranış sözleşmesi
[URUN_SOZLESMESI.md](../URUN_SOZLESMESI.md) içindedir.

## Kontrollü fixture testleri

```sh
PYTHONPATH=src:tests PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B -m unittest discover -s tests -p test_mcp_acceptance.py -v
```

`tests/test_mcp_acceptance.py` kendi açıkça **E5 olmayan** dört boyutlu
encoder'ını kullanır. Gerçek kurulu `mcp==2.3.0`, `mcp-types==2.3.0` istemcisi
alt süreçle `stdio` bağlantısı kurar; doğrudan handler çağrısı bu kanıtın yerine
geçmez. Ürüne test ortam değişkeni veya test protokol aracı eklenmez. Fixture
launcher'ı mevcut `worker=` ve `encoder_factory=` injection noktalarını kullanır.

Son uzman koşusunda üç bağımsız test **3/3 geçti; 5.584 saniye**. Bu ilk çıktı
ayrı bir UTC başlangıç kaydı taşımadığı için tek başına nihai kabul koşu kaydı
olarak sunulmaz; koordinatörün sürüm/hash ve UTC içeren üst koşu kaydı esastır.

| Kontrol | Çalıştırılan davranış | Kanıtın sınırı |
|---|---|---|
| K11 | İlk MCP işlemi işçi yokken `read_source`; CRLF/Unicode metni ve `current` hash'i; değiştirme/silmede `changed`/`missing`; keyfi yol ve bilinmeyen kimlik hataları. | Taze süreçte ve stdio launcher'ında `numpy`, `torch`, `transformers`, `sentence_transformers`, `kaynak_arama.encoder` importları boş; generation 0/PID null. Fixture indeksidir. |
| K12 | Aynı fixture indeks/sorgu için CLI ve MCP anlamlı JSON gövdeleri birebir; değiştirilmiş/silinmiş kaynak okuması da eşit. | Model kalitesi veya gerçek E5 sayısal kararlılığı sonucu değildir. |
| K13 | Gerçek SDK ile initialize, araç keşfi, canonical input/output+error şemaları, arama→dönen kimlikle okuma, geçersiz alan/tür/kimlik ve unknown-tool protokol hatası. | SDK stdout satırları gerçek JSON-RPC olarak ayrıştırılır. Belirli bir LLM uygulamasının aracı seçeceği kanıtlanmaz. |
| K14 | Aynı PID ile sıcak tekrar; marker ile başladığı görülen 1 sn kodlama sırasında 0.2 sn idle sınırını aşma; işçinin kapanması ve generation/PID değişimiyle yeniden arama. Açık MCP bağlantısında idle sonrası okuma ve yeniden arama da çalışır. | Kısa ayarlı süreyle işlevsel fixture kanıtıdır; gerçek varsayılan 300 sn veya E5 RAM ölçümü değildir. |

## Gerçek E5 ve varsayılan beş dakika

`tools/smoke_mcp.py` aşağıdaki akışı gerçek yerel E5-base/CPU ile çalıştırır:

1. Dört TR/EN sentetik kaynağı gerçek CLI alt sürecinde indeksler ve arar;
   kaynak kimliği, ham UTF-8 hash'i, Unicode kesit ve birebir eşleşme ofsetlerini
   dosyadaki gerçek metne karşı denetler.
2. Taze parent süreçte model/ağır modül yüklemeden okur. Gerçek üretim MCP
   başlangıcıyla SDK `stdio` oturumu kurar; şemaları, arama→okumayı, hata
   kanallarını ve CLI/MCP anlamlı gövdelerini karşılaştırır. Puanlar için önceden
   belirlenmiş mutlak tolerans `1e-6`; diğer alanlar aynıdır.
3. Ayrı gerçek `WorkerManager` üzerinde soğuk/sıcak süreyi ve PID reuse'u ölçer.
   Varsayılan kipte `idle_timeout` argümanını **vermez**; gerçek monotonic süreyle
   300 saniye bekler. Idle penceresindeki okuma tamamlanma zamanını değiştirmez.
4. macOS/POSIX `ps` ile parent/child PID ve RSS KiB değerlerini kaydeder;
   kapanan eski PID'nin artık bulunmadığını doğrular. Bu, tüm makinenin RAM'inin
   tam aynı miktarda azalacağı iddiası değildir. Sonraki sorgu yeni PID ve
   generation 2 ile aynı anlamlı sonucu vermelidir.

Varsayılan gerçek bekleme komutu, proje kökünde:

```sh
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -B tools/smoke_mcp.py \
  --model-dir "<MODEL_DIR>" \
  --output "<EVIDENCE_DIR>/mcp-default-300.json"
```

`<MODEL_DIR>` önceden hazırlanmış salt okunur E5-base dizinidir. Ağ erişimi ve
model indirme kapalıdır. `ps` erişimi sandbox tarafından engellenirse ön kontrol
açıkça başarısız olur; aynı salt okunur komut süreç ölçümüne izin veren ortamda
çalıştırılır. Eksik ölçüm geçmiş sayılmaz.

Kısa ayarlı smoke için ayrıca `--idle-seconds 3` verilebilir. Rapor
`configured_short_timeout_not_default_evidence` ve
`default_300_seconds_verified: false` yazar; gerçek beş dakika kanıtı olarak
kullanılamaz. Koordinatörün varsayılan 300 sn koşusu tamamlandı; sonuç kaydı aşağıdadır.

Tek hazırlık kısa koşusu gerçek E5 CLI/MCP bölümündeki 48 kontrolü geçtikten
sonra sandbox'ın `ps` çalıştırmayı engellemesiyle durdu; genel sonucu
**başarısızdır**. Bu sonuç işçi/RAM veya varsayılan süre kabulü sayılmaz. Bu
çevre engelinden sonra harness'e masraflı işlerden önce `ps` ön kontrolü
eklendi. Nihai gerçek koşu kanıtını koordinatör kaydeder.

## Ham kanıt ve tekrar üretme

JSON çıktı her evrede güncellenir; hata olursa `failed`, hata türü ve traceback
korunur. UTC başlangıç/bitiş, tam komutlar, ürün ve harness
dosya SHA256'ları, gerçek model dosya SHA256'ları ve revision'ı, paket sürümleri,
taşınabilir ortam kimliği/hash'i, fixture hash'leri, gerçek SDK initialize/tool
şemaları, alınan JSON-RPC satırları, CLI stdout/stderr, MCP stderr, gövdeler,
karşılaştırmalar ve PID/RSS gözlemleri bulunur. Geçici kaynak/indeks ve yerel
model/proje yolları etiketlenir. Ortam hash'i yayımlanan taşınabilir değerlerden
yeniden hesaplanabilir. Kaynaklar koşu boyunca değişirse koşu başarısız olur.

Uzun etkin isteğin idle tarafından korunması fixture testinin ayrı kanıtıdır;
gerçek E5 smoke'unda istek süresi yapay olarak uzatılmaz. Gerçek model koşusu
ve fixture sonuçları birbirinin yerine geçmez. Sonuçlar kalite kabulüne,
başka platforma, temiz kuruluma veya nihai teslim kararına genellenmez.

## Son gerçek koşu sonucu — 0.2.0

[Ham JSON kanıtı](../../artifacts/iteration-2/mcp-default-300.json) üzerinde
59 kontrolün tamamı geçti. Kaynak dosyaları koşu başı/sonunda aynı SHA256
değerlerindeydi.

| Alan | Gerçek sonuç |
|---|---|
| UTC başlangıç | `2026-12-07T22:04:47.452752+00:00` |
| UTC bitiş | `2026-12-07T22:10:08.177891+00:00` |
| Ortam | `macOS-27.2.1-arm64-arm-64bit-Mach-O` |
| Model revision | `d128750597153bb5987e10b1c3493a34e5a4502a` |
| Gerçek boşta süre (sn) | `300.56049041601364` |
| Soğuk / sıcak sorgu (sn) | `3.097417 / 0.017494` |
| Sıcak işçi PID / RSS (KiB) | `51307 / 1170176` |
| Eski PID kapanış sonrası | `False` |
| Yeni işçi PID / generation | `51544 / 2` |
| Parent ağır importlar | `[]` |

Varsayılan constructor kullanıldı; saat simüle edilmedi. Eski PID artık
`ps` çıktısında yoktu; sonraki sorgu yeni işçiyle aynı anlamlı sonucu verdi.
Süreler dört sentetik kaynaklı bu koşuya aittir; p50/p95 maliyet raporu değildir.

[Üst test kaydı](../../artifacts/iteration-2/unit-tests.json) ve
[ham test çıktısı](../../artifacts/iteration-2/unit-tests.txt) aynı ürün dosyalarında
**86/86** testi doğrular. Kontrollü aktif istek, kuyruk ve açık MCP oturumu
koruması bu testlerde; gerçek modelin 300 saniye kapanması yukarıdaki ayrı
koşuda kanıtlandı.

### Dağıtım metaverisi ayrılığı

Gerçek E5 koşusunun `packages.kaynak-arama` alanı `0.1.0`, MCP
`serverInfo.version` alanı `0.2.0` kaydetmiştir. Ham kayıt düzeltilmeden
korunur. Koşudaki 15 kaynak/tool/config hash'i güncel 0.2.0 kaynaklarıyla
birebir eşleşir; koşu sırasında kaynak değişmemiştir. Dağıtım metaverisi
alanı tek başına çalıştırılan kodun kimliği olarak kullanılmaz. Ayrılığın
kesin nedeni geriye dönük doğrulanmamıştır.

Sonraki paketleme kontrolünde hem yerel egg-info hem kurulu dist-info
0.2.0 olarak gözlendi. [Wheel kanıtı](../../artifacts/iteration-2/wheel-verification.json)
0.2.0 paketinin kaynak baytlarını ve ayrı hedefte MCP şema/importunu doğrular.
Bu sonuçlar yine temiz platform kurulumu olarak sunulmaz.

## Yazardan bağımsız inceleme

`p04_review_high`, test/harness yazarı dışında salt okunur inceleme yaptı.
K11 kaynak okuma, K12 anlamlı CLI/MCP eşitliği, K13 gerçek stdio protokolü
ve K14 yaşam döngüsü için P04 kapsamında kabul engeli bulunmadı. Kaynak ve
kanıt hashleri, JSON-RPC, Unicode kesit/hash/ofsetleri ve portable ortam kimliği
bağımsız yeniden hesaplandı. Dağıtım metaverisi ayrılığı yukarıda açıklanır;
nihai kalite/platform/ajan teslimi bu incelemenin kapsamı değildir. Uzak CI
ve birleştirme sonucu ayrıca PR'da doğrulanır.
