# Karışık arşiv değerlendirme etiketleri

Bu dizin, mevcut XQuAD araştırma verisinden türetilen `mixed-xquad-v1`
etiketlerini içerir. Ürün çalıştırılmadı ve **Hit@5 kabul sonucu üretilmedi**.
Final sorguları ve önceki sonuçlar daha önce görülmüştür; bu dönüşüm yeni,
bağımsız veya kör test oluşturmaz. Kaynak metinler bu dizine kopyalanmaz.

## Yeniden üretme

Python 3.10 veya üzeri ve standart kütüphane yeterlidir. Herhangi bir çalışma
dizininden, bu yolların yerine ilgili yerel dizinleri yazarak çalıştır:

```sh
python3 tools/prepare_evaluation.py \
  --source-data fixtures/xquad \
  --output evaluation
```

Kaynak dizin salt okunur kullanılır. Önce orijinal manifestin tüm dosya
hash'leri ve boyutları, ardından gerçek UTF-8 dosya içeriği, insan yanıt
ofsetleri ve EN/TR soru–paragraf–makale paralelliği doğrulanır. Sürümlü
girdiler değişmedikçe üretilen dosyalar bayt düzeyinde aynıdır; zaman damgası
ve makineye bağlı mutlak yol yazılmaz. Scriptin içeriği değişirse manifestteki
`generator_sha256` de değişir. Script kendi dosyalarını yeniden yazar;
README dosyasına dokunmaz. Çıktı dizini kaynak veri dizininin içinde olamaz.

## Dosyalar ve şema

| Dosya | İçerik |
|---|---|
| `sources.jsonl` | 480 kaynağın ürün kimliği, yolu, eski belge kimliği, makale ailesi, dili, içerik hash'i ve kaynak URL'si. |
| `queries-dev.jsonl`, `queries-selection.jsonl`, `queries-final.jsonl` | Sırasıyla 40, 40 ve 60 farklı cevaplanabilir sorgu. |
| `controlled-absence-dev.jsonl`, `controlled-absence-selection.jsonl`, `controlled-absence-final.jsonl` | Sırasıyla 40, 40 ve 60 eşlenmiş kontrollü makale çıkarma sorgusu. Kalite paydasına girmez. |
| `manifest.json` | Şema/generator/girdi/çıktı hash'leri, sayımlar, veri kökeni, lisans referansları, doğrulanan kontroller ve sınırlar. Kendi hash'ini içermez. |

`sources.jsonl` içinde `relative_path`, **corpus köküne göre POSIX yoludur**:
örneğin `en/xquad-paragraph-…-en.md`. `source_id`, bu yolun UTF-8 baytlarının
tam SHA256 hex değeridir; önek eklenmez. `fixture_path` aynı dosyanın kaynak
veri dizinine göre `corpus/en/…` yoludur. `original_document_id` eski XQuAD
etiketlerindeki belge kimliğini korur. `content_sha256`, son LF dahil dosyanın
tam baytlarını temsil eder. İsim/yol değişikliği kaynak kimliğini değiştirir;
metin değişikliği aynı yolda kimliği korur, içerik hash'ini değiştirir.

Sorgular **aynı split ve cevaplanabilirlik sınıfı içinde `(language, text)`**
ile birleştirilir. İki eski `target_language` kaydı tek sorguya dönüşür;
iki kimlik `origin_query_ids` içinde, özgün kanıtlar
`evidence_by_target_language.en/tr` içinde korunur. `relevant_document_ids`
iki dildeki geçerli kaynakları, `relevant_source_ids` bunların ürün
kimliklerini içerir. Ürünün aramasına eski hedef dil filtresi uygulanmaz.
`query_family_id`, `paragraph_family_id` ve `group_id` sırasıyla soru,
paragraf ve makale ailesini korur. Makale ve soru aileleri split'ler arasında
ayrıdır. Bir sorunun EN/TR biçimleri bağımsız iki niyet gibi yorumlanmaz.

Kontrollü çıkarma dosyalarında `relevant_source_ids` boştur.
`exclude_group_ids` ve `excluded_source_ids`, ilgili makalenin **iki dildeki
bütün dosyalarını aramadan önce** çıkarmayı tanımlar. `removed_positive_*`
çıkarılan iki bilinen pozitif kaynağı saklar. `eligible_source_count`, bu
çıkarma sonrasındaki gerçek aday sayısıdır. Bu sentetik kontrol, doğal
cevapsız soruda ilgili hiçbir kaynak bulunmadığını kanıtlamaz.

## Kabul hesabı ve veri kökeni

Finalde 30 Türkçe ve 30 İngilizce farklı cevaplanabilir sorgu bulunur.
İlk beş **farklı dosyadan** en az birinin ilgili sorgunun
`relevant_source_ids` kümesinde bulunması isabettir. Onaylı `Hit@5 ≥ %90`
hedefi en az **54/60** isabet gerektirir. Aynı dil ve diller arası isabetler,
sorgu dili ve bulunan kaynağın dili üzerinden ayrıca raporlanır; bir sorgu
kalite paydasına bir kez katılır. Kontrollü çıkarma, boş arşiv ve hatalı
istek kontrolleri bu paydaya katılmaz. Manifestteki `quality_gate.result`
gerçek ürün koşusu yapılmadığı için `null` değerindedir.

Veri kökeni, kaynak veri dizinindeki `provenance.json`, `corpus_license.txt`,
`raw/xquad/source-manifest.json`, `raw/xquad/LICENSE` ve
`raw/xquad/CC-BY-SA4.0.txt` kayıtlarıdır. Bunların hash'leri manifestte
tutulur. Kaynak XQuAD commit'i
`7d30520c717524000f0d9d2f9c10a069acd9d285`, veri lisansı CC BY-SA 4.0'dır.
Veri başka bir depoya aktarılırken bu atıf/lisans dosyaları da korunmalıdır.
Etiketler bilinen kaynak pozitiflerini gösterir; diğer paragrafların ilgisiz
olduğuna dair eksiksiz insan değerlendirmesi içermez. Gerçek kişisel arşiv
başarısı veya platform desteği sonucu çıkarılmaz.
