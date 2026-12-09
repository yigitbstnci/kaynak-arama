# E02 — Mevcut LLM ile kanıt kontrolü deneyi

Bu senaryo `codex/llm-evidence-experiment` dalında, main ve E01'den bağımsızdır.
**[Sonuç raporu](RESULTS.md)** · [Protokol](PROTOCOL.md) ·
[Değerlendirme rubriği](GRADING.md) · [Kanıt dizini](../../artifacts/llm-evidence/README.md).

E5 adayları elemeden getirir. Mevcut host LLM, [sabit prompt](prompt.txt) ile
soruyu ve kesitleri okur; gerekirse yalnız aday kimlikleri için `read_source`
kullanır. Aynı turda karar, cevap ve destekleyici alıntı döndürür.
[Şema](decision.schema.json) üç kararı tanımlar: sufficient, insufficient, uncertain.
Native araç çağrıları, aynı ajan turunda ek model istekleri oluşturabilir.

## Bağımsız bileşen

`validate_decision(payload, available_sources)` yalnız JSON yapısı ve gerçekten
modele gösterilen metindeki birebir alıntıyı denetler. Semantik doğruluk ayrı
incelemedir; `valid: true` doğru cevap veya arşivde yokluk garantisi değildir.

```python
from experiments.llm_evidence.validate import validate_decision

payload = {
    "decision": "sufficient",
    "answer": "Kaynakta verilen kısa cevap.",
    "evidence": [{"source_id": "aday-kimliği", "quote": "Kaynakta verilen kısa cevap."}],
    "reason": "Görülen cümle istenen bilgiyi doğrudan içeriyor."
}
visible = {"aday-kimliği": [{"text": "Kaynakta verilen kısa cevap.", "start": 0}]}
audit = validate_decision(payload, visible)
```

Gerçek kullanımda `source_id` aramadan gelir; görünürlük listesine sadece
LLM'ye gerçekten verilen kesitler ve başarılı/hash doğrulanmış okuma dönüşleri
eklenir. Tam metinde bulunması, LLM o metni görmediyse yeterli değildir.

## Test ve çalışma kapsamı

Depo kökünde kurulu Python ortamıyla:

```sh
PYTHONPATH="$PWD/src:$PWD" python -B -m unittest discover -s tests -p test_llm_evidence.py -v
```

24 odaklı test ve toplam 158 ürün/E02 testi geçti. Gerçek deney mevcut ChatGPT
oturumuyla Codex CLI 0.174.0, GPT-6.1 Sol/high üzerinden yapıldı. Özel native
launcher/scope proxy yerel `.runtime` içinde kalır; bu bir sağlayıcıya gömülü
ürün bileşeni veya global Codex kurulumu değildir. API key ve yeni servis yok.

35 planlı oturumun 29'u tamamlandı, altısı 180 saniyelik sınıra ulaştı; bunlar
başarılı ret veya sıfır token maliyeti sayılmaz. İlk denemeler değiştirilmedi
ve tekrarlanmadı. Kamuya açık 480 XQuAD dosyası kullanıldı; deneydeki yeni
sorular küçük ve sentetiktir. Kaynaklar önceden görüldüğü için kör doğrulama
ve kişisel arşiv başarısı iddia edilmez. Main'in src/şema/varsayılanları aynıdır.

Yayın kopyaları, metadata yolları redakte edilmiş okuma kanıtlarıdır; tek
başına çalıştırılabilir freeze veya eksiksiz temiz-makine benchmark kurulumu
sayılmaz. Yeni oturumlar yeni operasyonel kayıt ve geçerli oturum erişimi
ister. Bu deney ürüne birleştirilmez; sonuçların sınırları raporda belirtilir.
