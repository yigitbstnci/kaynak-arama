# E03-L — ücretsiz yerel karar deneyi

Kullanıcı API yerine yerel model istedi. [Gerçek sonuçlar](LOCAL_RESULTS.md). Aktif deney `codex/decision-model-experiment`
dalında, [LOCAL_PROTOCOL.md](LOCAL_PROTOCOL.md) kapsamındadır. Main/E01/E02 değişmez.
Önceki OpenAI API adapter taslağı kullanılmadan korunur; gerçek API çağrısı yoktur.
API anahtarı veya harcama bütçesi gerekmiyor. Sorgu/metin inference sırasında
dış servise gönderilmez; ilk model edinimi public Hugging Face indirmesidir.

Tek model: `deepset/xlm-roberta-base-squad2`, revision
`a5fab9908c8d856e8c583fd41ba6d92444e46477`. Bu, SQuAD2 ile eğitilmiş yerel
extractive QA head'idir; OpenAI Decisions API'nin aynısı değildir. Soru+metin
üzerinde cevap span'ı veya null karşılaştırması yaparak istenen karar işinde
sınanır. Türkçe başarısı varsayılmaz. Alıntının gerçek olması cevabı gerçekten
karşıladığı anlamına gelmez; skor olasılık değildir, semantik inceleme ayrıdır.

## Model atfı ve ortam

Model sahibi: deepset. Model kartındaki lisans: CC-BY-4.0.
Model kartı: https://huggingface.co/deepset/xlm-roberta-base-squad2
Lisans: https://creativecommons.org/licenses/by/4.0/
Ağırlıklar değiştirilmedi; paket kodu için kullanıcı adına lisans seçilmedi.
Model kartı/konfigürasyon/tokenizer ve safetensors dosyaları yerel `.models/`
dizininde, SHA/boyut/revision kaydı `artifacts/local/local-model-acquisition.json`
içindedir. Ağırlıklar Git'e eklenmez.

Ana Python3.13/Torch2.15.0/Transformers5.25.1 paketleri deney venv'inden salt
okunur referans alınır. Deney venv'ine yalnız SentencePiece0.2.3/Protobuf7.37.0
ekleri kuruldu; main venv/global ayarlar değişmedi. QA v5'te kaldırılan pipeline
yerine AutoModelForQuestionAnswering ile CPU/FP32/offline kullanılır.

```sh
PYTHONPATH="$PWD/src:$PWD" .runtime/qa-venv/bin/python -B -m experiments.decision_model.run_local freeze --model-dir .models/xlmr-qa-a5fab9908c8d856e8c583fd41ba6d92444e46477 --inputs artifacts/local/local-inputs.jsonl --output artifacts/local/local-freeze.json
# Önce freeze/kod/protokol incelemesi; sonra yeni çıktı dizini:
PYTHONPATH="$PWD/src:$PWD" .runtime/qa-venv/bin/python -B -m experiments.decision_model.run_local run --freeze artifacts/local/local-freeze.json --output artifacts/local/local-run-001
```

Yerel girişler eski dev80 ve E02aynı27sorunun iki koşuldaki tam5aday metnidir.
Kaynak hash/ofsetleri kontrol edildi. Bunlar bilinen/sentetik panellerdir;
yeni kör veya kişisel arşiv testi değildir. Çıktılar gerçek model koşusundan
önce hazırlanmış kod/ayar/veri/model freeze'i ile bağlanır. Model download,
CPU/RAM/disk maliyeti ile API ücreti birbirinden ayrılır; ücretsiz API faturası
CPU/elektrik/diskin sıfır maliyetli olduğu iddiası değildir.
