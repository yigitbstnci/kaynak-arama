# E03 — Özel karar modeli hazırlığı

**Durum: sadece adapter ve offline testler hazır; gerçek API deneyi çalışmadı.**
Main/E01/E02 değişmez; dal `codex/decision-model-experiment`.

OpenAI Decisions API (`POST /v1/decisions`) / `gpt-6-luna` seçildi.
Soru ve E5'in beş adayı → typed choice: supported / unsupported / uncertain.
Bu, genel LLM'den cevap+alıntı üretmesini isteyen E02'den farklı bir ölçümdür.
Konu ilgililiği yerine sorulan belirli bilginin kaynak metninde desteklenmesi
sorulur. Dönen olasılık/choice doğru kanıt garantisi değildir; model alıntı
üretmez, kaynaklı cevap doğrulamasının tamamını tek başına sağlamaz.

## Sonraki gerçek deney protokolü

- E02'nin aynı 24 ana sorusu ve üç diagnostic kontrolü sabit karşılaştırma
  paneli olarak kullanılır; bu tekrar yeni kör test diye sunulmaz.
- İki ayrı koşul: aynı top5 kesitler; aynı adayların yerelde önceden okunan
  tam metinleri. Böylece SQLite/MCP okuma yarışları model kararına karışmaz.
- Her soru/koşul için bir API çağrısı, otomatik retry yok. Çağrı öncesi
  veri/prompt/model/ayar/hash ve para/istek bütçesi sabitlenir. Sadece public
  XQuAD metinleri; skor/gold gönderilmez. Main'e merge yapılmaz.
- Cevaplı yanlış ret, cevapsız supported, uncertain/refusal/HTTP/timeout ayrı;
  gecikme ve gerçek usage kaydı raporlanır. Güven skoru başarı yüzdesi değildir.
- İlk API çağrısı erişim/billing kapısıdır; gerçek erişim sağlanmadan
  mock test sonucu model başarısı olarak gösterilmez.

## Erişim

`OPENAI_API_KEY` ortam değişkeni gerekir. ChatGPT/Codex girişinin tokenları
API anahtarı yerine kullanılmaz. Anahtar repoya, loga veya sohbete yazılmaz.
Bu çalışma sırasında environment anahtarı tanımlı bulunmadı. Gerçek çağrıdan
önce deney için para/istek bütçesi kullanıcıyla netleştirilmelidir.

Resmi kaynaklar (10 Aralık 2026'da kontrol edildi):
- https://developers.openai.com/api/docs/guides/decisions
- https://developers.openai.com/api/reference/resources/decisions/methods/create

Decisions uç noktası için belge uncached input $0.10/1M token ve output için
ücret alınmadığını söylüyor; cache write/read, bölgesel/uzun context koşulları
ayrıdır. Bu tahmin veya fiyat beyanı gerçekleşmiş API maliyeti değildir.
