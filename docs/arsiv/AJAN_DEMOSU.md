# Gerçek ajan arama → okuma demosu — 0.2.0

8 Aralık 2026, **11:43:05–11:43:26 UTC** arasında Codex CLI **0.174.0**, açıkça
`gpt-6.1-sol` ve `model_reasoning_effort="high"` ayarıyla gerçek MCP araçlarını
kullandı. Süreç çıkışı **0**, timeout yok. Ürün commit'i
`d4de0e5839687e6bef3f178de7d2c0dc87f9b0cb`; sunucu **kaynak-arama 0.2.0**,
protokol **2026-07-28**. Ayar kanıtı CLI invocation kaydıdır; model kimliği
cevabın üslubundan çıkarılmamıştır.

## Soru ve gözlenen davranış

Soru: **“Din adamları genellikle yerel cemaatlerde ne olarak hizmet eder?”**

Yönerge; önce kendi sorgusuyla `search_sources`, ardından dönen kimlikle
`read_source` kullanmasını, cevabı okuduğu kaynağa dayandırmasını ve göreli
kaynak yolunu belirtmesini istedi. Prompt kaynağın kimliğini veya cevabı
vermedi. Tam metni [invocation.json](../../artifacts/agent-demo/invocation.json)
içindeki son `args` öğesindedir.

| Sıra | Gerçek çağrı / sonuç |
|---|---|
| Keşif | Native istemci `server/discover` ve `tools/list` gönderdi; sunucu 0.2.0 ve iki araç şeması döndü. Bu istemcide keşif yöntemi `initialize` olarak yeniden adlandırılmamıştır. |
| 1 — Arama | Ajanın seçtiği sorgu: `Din adamları yerel cemaatlerde ne olarak hizmet eder clergy local congregations`. MCP request id **2**; `isError: false`, dört kaynak döndü. |
| 2 — Okuma | Ajan aramada birinci dönen gerçek `source_id` **2aad534c75e94a17770b9409181f216ad65d49559f2c302dd21353f03c1af6f9** ile okudu. Request id **3**; `isError: false`, `status: current`, iki içerik hash'i eşit. |
| Cevap | Yerel cemaatlerde papaz olarak hizmet ettiklerini belirtti; `tr/xquad-paragraph-c29105085870907c7e80-tr.md` dosyasını kaynak gösterdi. [Tam son cevap](../../artifacts/agent-demo/last-message.txt). |

[Native istemci olayları](../../artifacts/agent-demo/events.jsonl) hem başlayan hem
başarıyla tamamlanan iki MCP çağrısını içerir. [Stdio kaydı](../../artifacts/agent-demo/wire.jsonl)
aynı query/source_id ve id'lerle gerçek istek–yanıt çiftlerini gösterir.
Kaydeden yerel proxy satır baytlarını değiştirmeden iletir; araç çağrısı veya
cevap üretmez. Yalnız istek kaydı başarı sayılmadı: tamamlanan native olay,
eşleşen yanıt, sonuç şeması, kaynak hash'i ve literal kesit/ofset denetlendi.
Başka araç kullanım olayı yok; nihai olay `turn.completed`.

## Arşiv, temsil ve sınırlar

Yalnız [kamuya açık XQuAD](https://github.com/google-deepmind/xquad) verisinden
iki EN + iki TR paragraf kullanıldı. Dört dosyanın baytları pinned upstream
JSON context'leriyle doğrulandı; CC-BY-SA-4.0 köken URL'leri, fixture hash'leri
ve sorgu kimliği [korpus manifestindedir](../../artifacts/agent-demo/corpus-manifest.json).
İndeks **4 dosya / 9 parça** içerir. Demo öncesinde arşiv kökü, tam dört kimlik,
yol, metin ve hash eşleşmesi kontrol edildi; özel proje belgeleri indekse veya
model bağlamına verilmedi. [İndeks kimliği](../../artifacts/agent-demo/index-state.json),
[oluşturma özeti](../../artifacts/agent-demo/index-build.json) ve
[denetim özeti](../../artifacts/agent-demo/audit.json) erişilebilirdir.

İndeks gerçek pinned E5-base/CPU ile üretildi; model hazırlığı ve ilk indeks
ajan çağrısı dışında yapıldı. Varsayılan `uncalibrated` durumu korundu;
benzerlik puanı doğruluk olasılığı sayılmadı. Bu dört belgeli gösterim bir
kalite kabul koşusu değildir; K16'nın 480 dosya / 60 sorgu sonucu ayrıdır.

İstemci boş bir geçici dizinde, `--ephemeral --ignore-user-config`, açık
`--sandbox read-only` ve yalnız bu iki MCP aracının allowlist'iyle çalıştı.
`project_doc_max_bytes=0`, kapalı web/shell/apps/plugins/çoklu ajan ve ilgili
araç ayarları invocation kaydında bulunur. Ortam allowlist'i, üst sohbetin
routing/context değişkenlerini ve API key/provider override'larını taşımaz;
mevcut ChatGPT oturumu kullanıldı. Global Codex ayarı değiştirilmedi. Kullanılan
seçeneklerin anlamı [resmi CLI](https://learn.chatgpt.com/docs/developer-commands?surface=cli)
ve [yapılandırma başvurusunda](https://learn.chatgpt.com/docs/config-file/config-reference)
açıklanır. Başlangıçtaki deneysel özellik uyarısı ham kayıtta korunmuştur;
çağrı hatası veya başarısız tur olarak gizlenmemiştir. Noninteractive approval
uyarısı da stderr kaydında korunur; bu koşuda bir onay isteği oluşmadı.

Bu kayıt, bu istemci ve yönergeyle **gerçek ajan araç seçimini** gösterir.
MCP'nin bütün host'ları arama yapmaya zorladığı, host LLM'nin yerel çalıştığı
veya başka arşivlerde cevap doğruluğunun garanti olduğu ileri sürülmez.

## Kanıtların yayımlanması

[Kanıt kataloğu](../../artifacts/agent-demo/export-catalog.json), özgün yerel
kayıtların SHA256/bayt değerlerini yayın kopyalarıyla eşler. Yalnız özel makine
yolu metaverileri yer tutucuya çevrildi; açık geçici arşiv yolları ve araç
metinleri korundu. Auth, global config, proxy/harness kodu, model ve SQLite
veritabanı depoya eklenmedi. [Koşu kaydı](../../artifacts/agent-demo/run.json)
zaman/exit/istemci ayarını taşır. Bağımsız kriter incelemesi son teslim kaydında
ayrıca belirtilir; bu belge kendi başına K22 onayı değildir.
