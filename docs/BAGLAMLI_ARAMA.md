# E03 tabanlı bağlamlı arama — 0.4.0

Bağlamlı arama, tarihli geçerlilik ve en fazla iki aramalı oturum tasarımı bu belgede özetlenir. Önceki deney sürümlerinin geçmişi [`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketindedir.

## Parçalama ve indeks geçişi

Başlangıç penceresi 60 sözcük, örtüşme 12 sözcüktür. Markdown ATX/Setext
başlıkları bölüm sınırı oluşturur; kod bloğu içindeki başlıklar sayılmaz.
Pencere içinde uygun paragraf sonu varsa orada bitirilir. Bölüm değişince
örtüşme sıfırlanır; uzun paragrafta 60/12 sürer. TXT düz pencere kullanır.
Bu, tam bir Markdown yorumlayıcısı veya anlamsal bölümleme değildir.

Belge başlığı metadata `title`, yoksa ilk dolu H1'dir. Başlık zinciri her
parçada tutulur. `embedding_text`, özgün parça + belge/bölüm bağlamıdır;
bağlam en çok 512 karakterdir (uzunsa başlangıç ve en özel bölüm sonu tutulur).
Özgün metin önce gelir; sentetik bağlam `quotes` içine eklenmez. E5'in mevcut
512 token sınırı korunur; kodlama kırpılması indeks özetinde bildirilir.
`context.prefix_truncated` yalnız bağlamın karakter sınırını anlatır.

İndeks biçimi 2; bağlam ve metadata politikaları snapshot'a katılır. Vektör
anahtarı temsil politikası + gerçek `embedding_text` ile hesaplanır;
kodlayıcıya aynı metin gider. Başlık değişimi ilgili vektörleri yeniler.
Yalnız geçerlilik tarihi değişirse snapshot yenilenir, aynı temsil yeniden
kodlanmaz. Yan metadata hash'i de izlenir. Mtime temsil girdisi değildir.

Biçim 1 indeks otomatik çevrilmez; `update`/okuma `INDEX_INCOMPATIBLE` verir.
Yeni dalın kendi kurulumunda açık yeniden indeksleme:

```sh
python3 calistir.py index
python3 calistir.py --json doctor
```

0.2.0 veya 0.3.0 kurulumunun indeksini hedef göstermeyin. `index` seçili yeni indeksi
işlem içinde yeniden kurar; hata olursa önceki snapshot korunur. Kaynak metni
yazmaz. Yeni checkout'ta normal kurulum ayrı yerel indeks oluşturur.

## İsteğe bağlı metadata

Markdown/TXT başındaki YAML frontmatter örneği:

```yaml
---
title: Mira depolama kararı
kaynak_arama:
  subject: depolama
  document_date: 2026-11-01
  valid_from: 2027-01-01
  valid_until: 2028-01-01
  supersedes:
    - kararlar/eski.md
---
```

Aynı alanlar üst seviyede de kabul edilir. `kaynak_arama` varsa bu ad alanı
esas alınır; dış `title` içte başlık yoksa kullanılır. Frontmatter dosyada
korunur; parçalar gövdeden üretilir. Ham alıntı ve QA ofsetleri BOM/CRLF dahil
özgün Unicode metne aittir.

Kaynakları değiştirmeden açıklama eklemek için arşiv kökündeki isteğe bağlı
`.kaynak-arama-metadata.json` kullanılabilir. Araç bu dosyayı oluşturmaz:

```json
{
  "schema_version": 1,
  "documents": {
    "kararlar/yeni.md": {
      "title": "Mira depolama kararı",
      "document_date": "2026-11-01",
      "valid_from": "2027-01-01",
      "valid_until": "2028-01-01",
      "supersedes": ["kararlar/eski.md"]
    }
  }
}
```

Yan dosyada verilen alan frontmatter'ın aynı alanını ezer; verilmeyenler
korunur. `null` alanı açıkça temizler; supersedes için `[]` kullanılır.
`metadata_source` kökeni gösterir. Yollar arşiv içi POSIX bağıl yollardır;
mutlak yol ve `..` kabul edilmez. Mevcut belgeye eşleşmeyen yollar indeks
özetinde gösterilir. Bozuk tarih/şema ve döngülü supersedes ilişkisi
`INVALID_METADATA` ile işlemi durdurur; önceki indeks korunur.

`document_date` belge tarihidir, geçerlilik başlangıcı sayılmaz. `valid_from`
dahil, `valid_until` hariçtir; ikisi varsa bitiş daha sonra olmalı. `supersedes`
yalnız açık başlangıç tarihi geldiğinde önceki kaydı geçersiz kılar.
Gelecekteki kayıt eskisini erkenden devreden çıkarmaz. Yeni kaydın süresi
dolunca eski kendiliğinden dirilmez. Tarihsiz successor belirsizliği korur;
eksik hedef `unresolved_supersedes` olarak bildirilir. Çelişen kaynaklar tutulur;
sistem anlamsal çelişki çözümü yapmaz.

## Dosya durumu ve bilgi geçerliliği

| Alan | Anlamı |
|---|---|
| `source_status`, `read_source.status` | İndeks hash'ine göre current/changed/missing fiziksel dosya durumu |
| `validity.status` | `as_of` tarihinde beyana göre active/future/expired/superseded/unknown |
| `validity.temporal_status` | Supersession'dan bağımsız kendi tarih aralığı |
| `index_metadata.status` | Yan metadata dosyasının hash'i indeksle aynı mı? |
| `semantic_validity_verified` | Daima false; metadata doğruluk/otorite kanıtı değildir |

Tarih yoksa unknown. Yalnız belge tarihi veya mtime ile active üretilmez.
`search ... --as-of 2025-06-01` ve MCP `as_of` tarihsel bağlamı belirtir;
varsayılan sunucunun yerel takvim günüdür ve cevapta döner. Bu eski dosya
sürümlerini saklayan bir depo değildir; değiştirilmiş/silinmiş belgeyi geçmişten
kurtarmaz. Arşivde ayrı korunan eski ve yeni belgeler değerlendirilir.

Tarih açıklaması sıralamayı veya QA eşiğini değiştirmez. Future bir kaynak
"ne zaman yürürlüğe girecek?" sorusunu yanıtlayabilir. `best_answer`
future/expired olabilir; host tarih alanlarına bakarak bunu güncel karar
saymamalıdır. Kaynaklar arasında bağ ve nihai cevap mevcut host LLM'ye aittir.

## Host LLM ile sınırlı ikinci arama

`start_search` bir arama yapar ve `awaiting_assessment` döner. Varsayılan toplam
bütçe iki; yalnız 1 veya 2 seçilebilir. İlk sonuç yeterliyse `finish_search`
çağrılır, ikinci arama yapılmaz. Eksik ilişki varsa host bridge hazırlar;
backend başka bir üretken model çağırmaz:

```json
{
  "entity": "Mira",
  "missing_information": "kuruluş yılı",
  "reason": "İlk kaynak işvereni doğruluyor; kuruluş tarihi eksik.",
  "source_id": "<dönen kaynak kimliği>",
  "content_sha256": "<dönen dosya hash'i>",
  "quote": {"text": "Mira", "start": 12, "end": 16}
}
```

Bu ofsetler örnektir; gerçek çıktıyı kullanın. Varlık en çok 80 karakter/12
sözcük; eksik bilgi 128 karakter/16 sözcüktür. Backend sorguyu `Mira kuruluş
yılı` olarak kurar. Alıntı oturumun döndürdüğü parçada veya
`read_source(..., session_id)` ile okunmuş metinde olmalı; güncel hash ve
gerçek metin/ofset doğrulanır. Bütün cevap yeniden vektörleştirilmez.
Kaynakta varlık geçmesi, host'un kurduğu ilişkinin doğruluğunu kanıtlamaz;
kayıtta `semantic_relation_verified: false` kalır.

```sh
python3 calistir.py --json start-search "Ayşe'nin çalıştığı şirket ne zaman kuruldu?"
python3 calistir.py --json read-source KAYNAK_ID --session OTURUM_ID
python3 calistir.py --json continue-search OTURUM_ID --bridge-file bridge.json
python3 calistir.py --json finish-search OTURUM_ID --decision sufficient --reason "İki alıntı ilişkiyi destekliyor."
python3 calistir.py --json search-session OTURUM_ID
python3 calistir.py --json search-sessions
```

Otomasyonlar `--json` kullanmalıdır; metin gösterimi kısa özettir. MCP'de aynı
akış start_search, continue_search, finish_search, get_search_session,
list_search_sessions ile sunulur. Korunan search_sources stateless'tir;
otomatik ikinci arama veya oturum günlüğü üretmez. Host paketli
[kullanım skill'ini](../src/kaynak_arama/agent_skill/SKILL.md) uygular.
Yeterlilik otomatik bir QA eşiğine devredilmez.

Her hop en fazla beş kaynakla QA çalıştırır. Son başarılı `results/best_answer`
`answer_query` sorusuna aittir. İki hopun skorları global kazanan seçmek için
karşılaştırılmaz. `trace.steps` her sorunun yanıtını korur; `evidence_sources`
en çok on kaynak sürümünü, alıntıları ve ayrı sorgu `observations` kayıtlarını
taşır. Host cevabı `trace.assessment` içinde host_supplied olarak kaydedilir.

## Durma ve kurtarma

| `stop_reason` | Davranış |
|---|---|
| host_satisfied / host_stopped | Host ilk sonuçtan sonra tamamladı veya devam istemedi |
| repeated_query | NFC, case ve whitespace normalizasyonunda aynı sorgu; yeni model çağrısı yok, noktalama korunur |
| repeated_sources | İkinci sorgu yalnız önceden görülen kaynak sürümlerini döndürdü |
| no_new_information | Yeni kaynak olsa da dönen alıntılar aynı veya ikinci sonuç boş |
| search_budget_exhausted | İzin verilen bir/iki arama tamamlandı |
| empty_archive / search_failed | Boş arşiv veya çalışma hatası; birbirinden ayrı |

Tekrar/yenilik kontrolü yapısaldır; semantik tamlık/yokluk ölçütü değildir.
İkinci aramadan sonra her durumda durulur. Başarısız, timeout veren veya
kesilen deneme de bütçeyi tüketir. SQLite rezervasyonu model çağrısından önce
commit edilir. Eşzamanlı ikinci talep `SESSION_BUSY` alır. Zorla öldürülen
süreçte kayıt pending kalabilir; başarılı sonuç saymayın. İlk çağrı ID dönmeden
kesilirse `list_search_sessions`/`search-sessions` ile kaydı bulun.

Günlük config yanında `search-sessions/sessions.sqlite3` içindedir; bağımsız
MCP girişinde varsayılan indeksin kardeş `search-sessions` dizinidir. Yollar,
sorgular, hash'ler ve alıntılar içerir. Otomatik dışarı gönderilmez, Git'e
eklenmez. get/list/read_source modelleri yüklemez. Mevcut iki model ve eşikler
değişmez; yeni ücretli API/global Codex ayarı gerekmez.
