# Bellek kaynakları — geliştirme veri paketi 1.0.0

[Issue #8](https://github.com/yigitbstnci/nlp-bellek-arama/issues/8) için
16 belge ve 17 etiketli **geliştirme** sorgusu. Bu paket bir arama aracı,
deney protokolü veya nihai test kümesi değildir. Başlangıç koleksiyonunun
tek kaynak dizini `corpus/`; aşağıdaki yollar bu README'ye göredir.

## İçerik ve köken

| Dosya/dizin | İşlev |
| --- | --- |
| `corpus/` | İndekslenecek 16 UTF-8, LF satır sonlu `.md` / `.txt` belge |
| `manifest.json` | Sabit belge kimliği → corpus'a göre mevcut yol, dil, kaynak, kullanım izni ve SHA-256 |
| `queries.json` | Geliştirme sorguları, niyet grupları, beklenen kimlikler, gövde dayanakları, yakın yanlış adaylar |
| [ANNOTASYON.md](ANNOTASYON.md) | Etiketleme sınırı ve niyet başına tüm koleksiyon değerlendirmesi |
| [GUNCELLEME.md](GUNCELLEME.md), `scenarios/` | Başlangıçtan sıralı ekleme, gövde/metaveri değişimi, silme, yol değişimi |
| `validate.py`, `SHA256SUMS` | Yalnız bu veri paketinin doğrulaması ve dondurulmuş dosya özetleri |

Belgelerin tamamı bu paket için **üretilmiş özgün kurgu** örneklerdir;
dış belgeden uyarlama yoktur. Karar, olay, cihaz, yer ve proje adları kurgu;
gerçek kişi kaydı, parola, bağlantılı özel veri veya dışarıdan alınmış metin
yoktur. Her belge için bu durum ve kullanım izni manifestte tekrarlanır.
Belgeler örnek veri olarak kopyalanabilir, değiştirilebilir ve yeniden
dağıtılabilir; gerçek olay kaydı olarak sunulmamalıdır.

Küçük ve kurgu bir koleksiyon geliştirmeye başlangıç sağlar. Gerçek bir bellek
deposunun çeşitliliğini, büyük ölçek davranışını veya herhangi bir modelin
başarısını kanıtlamaz. Daha önceki kısa paragraf pilotunun verisi bu teslimin
parçası değildir. Uzun not özgün bölümlerden oluşur; ölçek göstermek için
aynı notlar çoğaltılmamıştır.

| Örnek | Manifest kimlikleri |
| --- | --- |
| Türkçe `.md` ve `.txt` | D001/D002; ayrıca D006/D007, D010/D012/D014 |
| İngilizce `.md` ve `.txt` | D003/D004; ayrıca D008/D009/D011/D013/D015 |
| Karışık dilli iki biçim | D005 `.md`, D016 `.txt` |
| Uzun gövdenin sonunda özet dışı ayrıntı | D008, bölüm 14; Q009 |
| Aynı hata kodlu yanlış konu | D009 ders simülasyonu; Q017'de D004'ün yerine geçemez |
| Birbiriyle çelişen iki kaynak | D006/D007; Q010 ikisini de ister |

## Metaveri sözleşmesi

İki uzantı da aynı baştaki bloğu kullanır: ilk satır `---`, ardından bir
JSON nesnesi, kapanış satırı `---`, boş satır ve korunmuş belge gövdesi.
JSON, bu paketin açık ve standart kütüphaneyle okunabilen metaveri biçimidir;
herhangi bir YAML ayrıştırıcısı gerektirmez.

`.md` örneği (`corpus/en/harbor-export.md`):

```text
---
{
  "title": "Harbor notebook export decision",
  "summary": "The selected line-oriented export format and the separation of binary attachments from notebook records."
}
---

# Harbor notebook — export decision
...
```

`.txt` örneği (`corpus/en/upload-reset.txt`):

```text
---
{
  "title": "Harbor field upload incident",
  "summary": "A connection-reset incident in the field uploader, its idle-connection cause and the bounded retry workaround.",
  "tags": ["ERR_CONNECTION_RESET", "keep-alive"]
}
---

Harbor field uploader — incident log
...
```

`title` ve `summary` boş olmayan dizge olmalı (en çok 160 / 400 karakter).
`tags` isteğe bağlıdır; yokluğu hata değildir. Varsa benzersiz, boş olmayan
dizgelerden oluşan, en çok 8 elemanlı listedir; her etiket en çok 60 karakter.
Etiket yalnız gövdedeki ayırt edici kavramı/kodu taşır. Bunların dışında alan
kullanılmaz. Açılış/kapanış çizgisi yoksa, JSON çözümlenemiyorsa, zorunlu alan
boşsa, tür/uzunluk yanlışsa veya gövde boşsa metaveri geçersizdir. Doğrulayıcı
hata ile çıkar; böyle belge sessizce geçerli kabul edilmez.

Önce gövdeler, ardından yalnız bu gövdelerden başlık ve özetler hazırlandı;
sorgular ve ilgili dosya etiketleri sonra yazıldı. Başlık ve özetler beklenen
sorgu yanıtlarını dosyaya doldurmak için genişletilmedi. Özellikle D008'in
sonundaki adaptör adı ve çekmece özet/etikette **yoktur**. Meta doğruluğu,
özetin gövdeyi desteklemesi ve ilgili dosyaların tamlığı anlamsal inceleme
konusudur; yalnız alıntının bulunması bunları kanıtlamaz.

## JSON kayıtları

Her JSON kökünde `schema_version: 1` bulunur. `manifest.json` ve
`queries.json` aynı `collection_id: "bellek-gelistirme-v1"` ve
`collection_version: "1.0.0"` taşır. Şema aşağıdaki alan sözleşmesidir;
JSON Schema paketi veya ek bağımlılık gerekmez.

`manifest.json` kökündeki `corpus_root` değeri `corpus` ve `documents` bir
listedir. Her belge:

| Alan | Anlamı |
| --- | --- |
| `id` | `D001` gibi benzersiz, kalıcı kimlik. Yol veya içerik değişince değişmez; silinen kimlik yeniden kullanılmaz. |
| `path` | `corpus/` köküne göre var olan POSIX yolu; mutlak yol, `..`, ters eğik çizgi veya sembolik bağ yok. |
| `language` | Gövde dili: `tr`, `en`, `mul` (Türkçe ve İngilizce cümleler). Teknik kod/ürün adı tek başına dili değiştirmez. |
| `source` | `kind: generated_original` ve kurgu/uyarlama durumunu açıklayan `description`. |
| `usage` | Belgeyi paylaşma/kopyalama/değiştirme koşulları. |
| `sha256` | Metaveri dahil dosyanın bütün baytlarının SHA-256 özeti. |
| `features` | Örnekleri bulmaya yardım eden liste: `decision`, `procedure`, `incident`, `mixed`, `long_tail`, `distractor`, `contradiction`, `update_target`, `rename_target`, `unqueried_topic` (ekleme fikstüründe ayrıca `update_only`). İlgililik etiketi değildir. |

`queries.json` kökünde `split: "development"` ve `queries` listesi vardır.
Örneğin Q017'nin kısaltılmış okuma görünümü:

```json
{
  "id": "Q017",
  "language": "en",
  "intent_id": "I013",
  "text": "How did we work around ERR_CONNECTION_RESET in the Harbor field uploader without duplicating a batch?",
  "relevant_document_ids": ["D004"],
  "directions": ["EN→EN"]
}
```

Gerçek kayıt ayrıca `relevance_criterion`, `evidence` ve
`excluded_candidates` alanlarını taşır. `evidence` listesinde **her ilgili
belge için** `document_id`, dayanak cümlesinin `language` değeri (`tr`/`en`),
bulma yardımcısı `section`, gövdeden birebir `quote` ve ilgiyi açıklayan
`reason` bulunur. Alıntı yalnız metaveride bulunuyorsa yeterli değildir.
`excluded_candidates` en yakın yanlış adayların `document_id` ve `reason`
alanlarını taşır; tüm ilgisiz belgelerin listesi olarak yorumlanmaz.

Cevapsız sorgularda `relevant_document_ids`, `evidence`, `directions` boş
listedir; ek `unanswerable_reason` açıklaması ve yakın adayların neden
cevap vermediği bulunur. Sorgu kimliği benzersizdir. Çeviri ve farklı
söyleniş aynı `intent_id` altında kalır. Q001/Q002, Q003/Q004, Q005/Q006,
Q007/Q008 bu grupları örnekler; grupta ilgili kimlikler aynıdır.

### Dil yönü sayımı

Yön sorgu dili → **ilgili gövde dayanağının dili** olarak tanımlıdır.
Çok kaynaklı sorguda her ilgili belgenin dayanak dilinden farklı yönler
üretilir; `directions` bu yönlerin benzersiz sıralı listesidir. Bir sorgu
aynı yön içinde bir kez sayılır; kaynak sayısı kadar çoğaltılmaz. İlgili
kaynaklarda iki dil varsa sorgu her iki yönü de kapsayabilir; iki bağımsız
sorgu yerine geçmez. Bu sürümde böyle iki yönlü bir sorgu yoktur.

Karışık dilli dosyanın tamamına rastgele bir dil atanmaz: Q013, D005'in
İngilizce cümlesi nedeniyle TR→EN; Q014, D016'nın Türkçe cümlesi nedeniyle
EN→TR. Belge düzeyinde ikisi de `mul`. Bu iki sorgu aşağıdaki **asgari yön
sayımına eklenmez**; asgari sayı bütünüyle tek dilli kaynaklarla sağlanır.
Cevapsız sorgu yön sayımına alınmaz.

| Yön | Tek dilli kaynaklı sorgular | Sayı |
| --- | --- | --- |
| TR→TR | Q001, Q003, Q015 | 3 |
| EN→EN | Q005, Q007, Q017 | 3 |
| TR→EN | Q006, Q008, Q009 | 3 |
| EN→TR | Q002, Q004, Q010, Q016 | 4 |
| Cevapsız | Q011 (TR), Q012 (EN) | 2 |
| Karışık belge dayanağı | Q013, Q014 | 2 |

## Sabit sürümü doğrulama ve sonraki işlere aktarım

Depo kökünden, Python 3 standart kütüphanesiyle:

```sh
python3 veri/gelistirme-v1/validate.py
shasum -a 256 veri/gelistirme-v1/SHA256SUMS
```

İlk komut dosyaları, zorunlu alanları, kimlik/yol çözümünü, özetleri,
gövde alıntılarını, yön asgarilerini, niyet gruplarını ve beş güncelleme
adımının bütün dosya durumunu geçici kopyada kontrol eder. İkinci komut
bir sonraki çalışmanın sabitleyebileceği **paket parmak izini** verir.
`SHA256SUMS`, kendisi dışında paketteki tüm teslim dosyalarını içerir;
manifestteki özetler yalnız corpus belgelerine aittir. Doğrulama çıkış kodu
başarıda 0, hatada 1'dir; ana corpus veya fikstürleri değiştirmez.

Bu kontrol arama kalitesini, indeks güncellemeyi, model davranışını veya
etiketlerin anlamsal tamlığını otomatik doğrulamaz. Başarı/eşik/k deneyleri
burada yapılmadı. Sorgu etiketleri arama metaverisinin girdisi değildir.
`README`, sorgular, manifest, fikstürler ve bu doğrulayıcı corpus'a dahil
edilmemeli; tüm depoyu kaynak diye taramak yanıt/etiket sızıntısı yaratır.

#9 deney düzenini, #10 ise bu girdiden bağımsız nihai test niyetlerini ve
ayrımı kendi kapsamlarında belirler. Burada test sorgusu veya bölme kararı
yoktur. I001–I013 geliştirmeye açılmış niyetlerdir; bunların çevirileri ve
farklı söylenişleri yeni test niyeti sayılmamalıdır. D014/D015'te geliştirme
sorgusu olmayan konu alanları bırakıldı; bu, onların otomatik olarak test
kümesi seçildiği anlamına gelmez. Gelecekteki veri/etiket düzeltmeleri için
yeni koleksiyon sürümü ve yeni parmak izi yayımlanmalıdır; 1.0.0 sessizce
aynı isimle değiştirilmemelidir. Güncelleme fikstürleri ayrı deneme durumlarıdır,
başlangıç 1.0.0 koleksiyonuna veya mevcut geliştirme etiketlerine uygulanmaz.
