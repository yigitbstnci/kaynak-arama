# Yerel MCP stdio kullanımı

MCP adaptörü, CLI ile aynı kaynak arama servisini kullanır. Kurulum ve sabit
E5-base model hazırlığı için [KURULUM.md](KURULUM.md) uygulanır; arşiv önce
CLI `index` komutuyla indekslenir. MCP çağrısı model indirmez veya indeksi
güncellemez. Kaynak değişiklikleri CLI `update` çalıştırıldığında aramaya yansır.

## 1. Sunucuyu başlatma

Python 3.12 veya 3.13 ortamında kurulu `kaynak-arama-mcp` giriş noktası ile
`python -m kaynak_arama.mcp_server` aynı adaptörü başlatır. MCP istemcisi bu
komutu bir alt süreç olarak çalıştırır; sunucu stdin üzerinden istek bekler.

Mac terminalinde, yollar kendi kurulumunuzla değiştirilerek:

```sh
.venv/bin/python -m kaynak_arama.mcp_server --index "/tam/yol/indeks" --model-dir "/tam/yol/sabit-model" --idle-timeout-seconds 300
```

Windows PowerShell'de:

```powershell
.\.venv\Scripts\python.exe -m kaynak_arama.mcp_server --index "C:\KaynakIndeksi" --model-dir "C:\Modeller\sabit-e5-base" --idle-timeout-seconds 300
```

Bu komutun tek başına beklemesi normaldir; bir MCP istemcisi bağlanmalıdır.
Tanı mesajları stderr'e, MCP JSON-RPC mesajları stdout'a gider. Sunucu
stdout'una başka çıktı yazılmamalıdır. stdin kapanınca sunucu işçiyi kapatıp
çıkar. Bu kanal ve kapanış düzeni [resmi stdio şartnamesinde](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)
tanımlanır.

| Başlangıç seçeneği | Davranış |
|---|---|
| `--index` | Zorunlu kalıcı indeks dizini. İndeksin bağlı olduğu arşiv kökü kullanılır. |
| `--model-dir` | Hazırlanmış sabit E5-base dizini. Verilmezse CLI ile aynı model yolu seçimi uygulanır. |
| `--idle-timeout-seconds` | Son model işi tamamlandıktan sonra boşta kapanma süresi. Sonlu ve sıfırdan büyük olmalıdır; varsayılan 300 saniye. |

İstemci çalışma dizini farklı olabileceğinden Python, indeks ve model yollarını
mutlak vermek uygundur. Bir istemcinin yaygın `mcpServers` yapılandırmasına
eklenecek örnek aşağıdadır; dosya yeri ve alan desteği istemciye bağlıdır.
Bu belge veya uygulama herhangi bir global istemci ayarını değiştirmez.

```json
{
  "mcpServers": {
    "kaynak-arama": {
      "command": "/tam/yol/kaynak-arama/.venv/bin/python",
      "args": [
        "-m", "kaynak_arama.mcp_server",
        "--index", "/tam/yol/indeks",
        "--model-dir", "/tam/yol/sabit-model"
      ]
    }
  }
}
```

SDK'nin stdio istemcisi ortam değişkenlerinin tamamını miras almaz.
`KAYNAK_ARAMA_MODEL_DIR` kullanılacaksa istemci yapılandırmasının açık `env`
alanıyla aktarılmalıdır. Mutlak `--model-dir` bu aktarımı gerektirmez.
[Resmi istemci taşıma belgesi](https://py.sdk.modelcontextprotocol.io/client/transports/)
bu davranışı açıklar.

## 2. İki araç

| Araç | Girdi | Sonuç |
|---|---|---|
| `search_sources` | Yalnız boş olmayan `query` metni. | Son indeks snapshot'ından en çok beş farklı dosya; sıra, puan, kaynak kimliği, gerçek kesit, Unicode ofsetleri ve ham bayt hash'i. |
| `read_source` | Yalnız indekste bilinen `source_id`. | Mevcut kaynak metni ve hash'ler; `current`, `changed` veya `missing` durumu. Model yüklenmez. |

Örnek araç girdileri:

```json
{"query": "Yerel depolama için hangi veritabanı seçildi?"}
```

Arama sonucundan alınan gerçek kimlikle:

```json
{"source_id": "ARAMADAN_GELEN_64_KARAKTERLIK_KIMLIK"}
```

İkinci örnekteki yer tutucu gerçek bir kaynak kimliği değildir. Araçlar keyfi
dosya yolu, arşiv kökü, indeks veya model seçeneği kabul etmez. Sunucunun
bağlı olduğu indeks dışındaki bir kaynağı kimliği biliniyormuş gibi okuyamaz.

`score` doğruluk yüzdesi değildir. Zayıf adaylar yalnız düşük puan nedeniyle
gizlenmez; arama yanıt üretmez. Kaynak metni değiştiğinde `read_source`, eski
kesiti doğrulanmış saymak yerine mevcut metni `changed` ile döndürür.
Silinmiş bilinen dosyada `missing`, null metin ve null güncel hash döner.
Alanların tam anlamı [ürün sözleşmesinde](URUN_SOZLESMESI.md) tanımlıdır.

Ortak gövde `structuredContent` içinde ve aynı JSON'un `content` metin
bloğunda bulunur. CLI'nin alan anlamları korunur. Başarı ve ortak hata şemaları
araçların `outputSchema` birleşiminde yayımlanır. Paket içindeki
`tool_schemas.json`, `schemas/` altındaki iki girdi, iki çıktı ve hata
şemasının kopyalarını içerir; şema eşitliği testte denetlenir.

## 3. Hata ve işçi davranışı

Geçerli bir araç çağrısının çalışma hatasında `isError: true` ve şu ortak
gövde döner:

```json
{
  "schema_version": "1.0",
  "status": "error",
  "error": {
    "code": "INDEX_NOT_FOUND",
    "message": "Index not found; run index first.",
    "retryable": false
  }
}
```

Boş/yanlış türde sorgu `INVALID_QUERY`, biçimsiz kimlik `INVALID_SOURCE_ID`,
fazladan araç alanı `INVALID_ARGUMENTS`, indekste olmayan biçimce geçerli kimlik
`SOURCE_NOT_FOUND` üretir. Eksik model/indeks ve servis hataları da ortak hata
gövdesini korur. Beklenmeyen hata başarı gibi sunulmaz; ayrıntı stderr'e yazılır.
Bilinmeyen araç veya bozuk JSON-RPC istek zarfı protokol hatasıdır; araç
sonucuyla karıştırılmaz. [MCP araç şartnamesi](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
bu iki hata yolunu ayırır.

İlk arama ayrı süreçteki işçiyi başlatır. E5 modeli yalnız gerekli olduğunda
bu süreçte yüklenir; sıcak aramalar aynı işçiyi kullanır. Aktif model isteği
varken boşta kapanma uygulanmaz. Son model işi tamamlandıktan sonra varsayılan
300 saniye boşta kalınca işçi kapanır; hafif MCP sunucusu açık kalır. Sonraki
arama yeni işçi başlatır. `read_source` işçi başlatmaz ve modelin boşta
zamanlayıcısını uzatmaz.

İşçi sürecinin sonlanması CPU model belleğinin süreçle birlikte bırakılmasını
sağlar. Gerçek bellek ve yaşam döngüsü kabulü, test kodunun varlığına değil
süreç/RSS ölçümüne dayanır; kayıtlar [kabul ve teslim planında](KABUL_VE_TESLIM.md)
izlenir.

## 4. SDK, protokol ve doğrulama

Adaptör resmi Python SDK **`mcp==2.3.0`** üzerine kuruludur; PyPI bu sürümü
2 Ekim 2026 tarihli kararlı yayın olarak gösterir.
[Sabit PyPI sürümü](https://pypi.org/project/mcp/2.3.0/)

SDK'nin aynı sürümündeki protokol kaydı modern **2026-07-28** ve önceki
handshake sürümlerini içerir. Gerçek test istemcisi varsayılan `auto` modunda
`server/discover` üzerinden 2026-07-28'i, ayrı `legacy` oturumunda
`initialize` üzerinden 2025-11-25'i doğrular. Gerçek istemcinin seçtiği sürüm
kayıt ve doğrulama konusudur; farklı bir host'un aynı sürümü kullanacağı
varsayılmaz. [SDK v2.3.0 protokol kaydı](https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/v2.3.0/src/mcp-types/mcp_types/version.py),
[resmi sürüm davranışı](https://py.sdk.modelcontextprotocol.io/protocol-versions/)

Depo kökünde:

```sh
.venv/bin/python -B -m unittest discover -s tests -p test_mcp.py -v
```

Windows'ta Python yolu `.\.venv\Scripts\python.exe` olarak değiştirilir.
Testler gerçek SDK stdio istemcisiyle araç keşfi, şema ilanı, arama → okuma,
CLI ile ortak gövde, hata bayrağı, stdout disiplini ve modelsiz kaynak okuma
akışlarını çalıştırır. Arama fixture encoder kullanır; gerçek E5 kalitesi,
modelin RAM ölçümü, beş dakikalık gerçek boşta kapanma veya Windows kurulumu
bu test komutuyla geçmiş sayılmaz. Ayrı ürün kabul kanıtları gerekir.
