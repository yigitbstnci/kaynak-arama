# E03-L — prospektif yerel cevaplanabilirlik deneyi

Kullanıcı API yerine ücretsiz yerel çalışma istedi. API taslağı korunur ama
kullanılmaz. Main/E01/E02 değişmez; yalnız E03 dalı. Gerçek QA logits sonuçları
henüz görülmedi. Tek model deepset/xlm-roberta-base-squad2, revision
`a5fab9908c8d856e8c583fd41ba6d92444e46477`, CC-BY-4.0.

## Sabit model ve decoder

Multilingual XLM-R + SQuAD2 extractive QA, soru/metin→span veya CLS/BOS null.
OpenAI Decisions API'nin yerel eşdeğeri değildir; aynı karar işinde sınanır.
TR başarısı varsayılmaz. Safetensors/local_files_only/trust_remote_code=False;
CPUFP32/eval/inference_mode/4thread; max_length384,stride128,max_answer_tokens30,
batch_size8. Overflow pencerelerinin tamamı işlenir; query/special/padding
span'a girmez. Her pencerede tüm contiguous<=30token adayları arasında gerçek
max(start+end), null=CLS/BOS start+end; margin=span-null, query/source maxmargin.
Eşitlik sourceID/start/end/window sırası. Margin olasılık değildir; çok pencere
falseaccept fırsatını artırabilir. Kaynak literal span ve Unicode ofseti kayıtlıdır.

## Veri ve önceden tanımlı kararlar

E02 aynı27soru (24ana+3diagnostic), iki koşul: aynıtop5kesit ve aynı5adayın
önceden seri okunan tam metni. Model yalnız soru/text/sourceID/start alır;
skor/gold yok. SQLite/MCP/hostLLM yok. E5 aday sırası korunur. Known-source,
sentetik, önceden görülmüş veridir; kör/kişisel arşiv testi değildir.
SHA256metadata sorularının metin-kanıtı kapsam belirsizliği korunur.

Primary: margin>0 sufficient, aksi insufficient. Model-native uncertain yok;
error/eksiktext ayrı sayılır, başarılı ret yapılmaz. Secondary: her koşul için
YALNIZ eski mixeddev80 (40pozitif+40kontrollüçıkarma) margininden en az38/40
pozitifi koruyan cutoff'lar içinde maxBA, eşitlikte yüksek cutoff. Strict>
adayları gözlenen marginler ve minimumun nextafter(-inf) sınırıdır. E02/final
skorlarıyla cutoff seçilmez; sonuç kötü çıkarsa sessiz ayar değişimi yoktur.

Kararın answerability doğruluğu ve seçilen span'ın gerçekten istenen cevabı
vermesi ayrıdır. Pozitifte yanlış source/span seçmek doğru kaynaklı cevap
sayılmaz; koordinatör acceptedpositive span'ları ayrıca inceler. Literal
slice tek başına entailment kanıtı değildir. Tüm hata/ret/kabul paydada görünür,
TR/EN ve soru türü ayrı; bütün arşivde kesin yokluk iddiası yoktur.

## Maliyet, izolasyon, kanıt

Model indirme/yükleme ayrı; warm query p50/p95nearest-rank ve ham süreler,
window/source sayıları; ps tekPID RSSload/inference operasyon sınırı örnekleri
kaydedilir (sampled,unique/absolutepeak değildir). Seri tekMacCPU, OS/cache ve
diğer süreç etkileri sınırlamadır. Ağırlık indirme ağ/disk maliyeti; inference
offline/API faturası0; CPU/elektrik/RAM/disk bedelsiz kaynak sayılmaz.

Model/veri/kod/protokol/dependency kimlikleri actual QA score öncesi freeze;
loadgate soru çalıştırmaz. Ana venv korunur: deney venv'i ana paketleri salt
okunur .pth ile referanslar, yalnız SentencePiece/Protobuf ekleri yereldir.
Her score append-only fsync; yeni çıktı dizini; failure/partial korunur.
Ön/son hash denetimi, tests ve bağımsız inceleme gerekir. Weights/DB/private
harness/env Git'e girmez. Sonuç bu dalda kalır; main'e merge yapılmaz.
