# Sürümler ve sunum için geliştirme haritası

Dört aşama ayrı Git dallarında korunur. Yeni taşınabilir kurulum E03 üzerinde
hazırlanır; önceki sürümlerin kodu ve bilimsel sonuçları yerlerine yazılmaz.

| Görünen ad | Git dalı | Görevi | Ana rapor |
|---|---|---|---|
| main | `main` | E5-base ile kalıcı indeks, CLI/MCP ve kaynak okuma; 0.2.0 kabul edilmiş temel | [Nihai sonuçlar](https://github.com/yigitbstnci/kaynak-arama/blob/main/docs/NIHAI_SONUCLAR.md) |
| e01 | `codex/insufficient-evidence-experiment` | E5 skor/isim eşikleriyle aday eleme araştırması | [E01 sonuçları](https://github.com/yigitbstnci/kaynak-arama/blob/codex/insufficient-evidence-experiment/experiments/insufficient_evidence/RESULTS.md) |
| e02 | `codex/llm-evidence-experiment` | Host LLM ile aday metinlerden cevap/kanıt kontrolü | [E02 sonuçları](https://github.com/yigitbstnci/kaynak-arama/blob/codex/llm-evidence-experiment/experiments/llm_evidence/RESULTS.md) |
| e03 | `codex/decision-model-experiment` | Yerel QA; çoklu kaynak, yollar/alıntılar ve ayrı en iyi cevap adayı; taşınabilir kurulum | [E03 yerel sonuçları](../experiments/decision_model/LOCAL_RESULTS.md), [kurulum](../README.md) |

## Sunumda anlatılabilecek gelişim

Önce ilgili dosyayı getirme problemi çözüldü. Ardından yakın görünen dosyanın
soruya gerçekten cevap verip vermediği incelendi. E01 bazı ilgisiz adayları
kesse de cevaplı soruları da reddedebildi. E02 doğrudan metin kanıtı okumayı
denedi; belirsizlik, okuma erişimi ve host süre/maliyet sınırları kaydedildi.
E03 bunun için yerel extractive QA modelini sınadı. Son çıktı, E03'ün en iyi
tekil cevabını belirtirken tüm aday kaynakları yol ve alıntılarıyla LLM'ye
sunarak kaynakların birlikte değerlendirilmesine olanak verir.

Deneylerin görevleri, panelleri ve ölçüm sınırları aynı değildir. Sonuçları
tek bir ortak doğruluk yarışması gibi sunmayın. QA span'ının gerçekten metinde
bulunması, sorulan bilgiyi desteklediğini tek başına kanıtlamaz. Önceden
görülmüş XQuAD sonuçları bağımsız kişisel arşiv doğrulaması değildir.

## Korunan kayıtlar

`experiments/` protokoller ve deney kodunu, `artifacts/` yayımlanabilir
kanıt kopyalarını tutar. Yerel ham kayıtlar, model/env/indeks alanları Git
dışındadır; portable kataloglar ham dosyaların yerine geçmez. Freeze'lerdeki
eski commit/yol/hash alanları yeni kurulum için yeniden yazılmaz.

Kullanıcının ders klasöründeki temiz `kaynak-arama-calisma/` girişinde
`main/`, `e01/`, `e02/`, `e03/` dört gerçek checkout'a bağlanır. `raporlar/`
sonuçlara; `gecmis/` önceki araştırma, plan, katılımcı kayıtları ve sunuma;
`yerel-varliklar/` ham kanıt/env/model alanlarına erişim verir. Bağlantıların
kendi başına yedek olmadığı yerel koruma manifestinde belirtilir.

Eski checkout'lar taşınmaz: venv ve freeze dosyaları mutlak yollara bağlıdır.
Geçici public corpus'ların kalıcı kopyaları ayrı alınır; bu kopyaların yeni
yolu eski freeze'in archive_root'u gibi gösterilmez. Eski kesin koşuyu tekrar
çalıştırmak gerekiyorsa kendi kaynak commit'i ve özgün koşul gereklidir.
