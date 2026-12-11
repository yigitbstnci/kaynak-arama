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

## Çoklu kaynak çıktısı — E03 dalına özel

Kullanıcının yeni isteğiyle eklenen bu katman, E5'in getirdiği en fazla beş
farklı adayı birlikte döndürür. `results` sırası E5 sırasıdır. Her öğe tam
`path`, arşive göre `relative_path`, kaynak hash'i, gerçek `quotes` alıntıları
ve kaynak başına `qa` değerlendirmesi içerir. QA eşiğinin altında kalan
adaylar da korunur: tek başına cevap vermeyen bir kaynak diğerini tamamlayabilir.
İlişkilendirme, çelişki değerlendirmesi ve nihai cevap host LLM'ye aittir.

`best_answer`, mevcut E03 skorlayıcısının seçtiği **tek en iyi cevap adayını**
ayrı gösterir: metin, kaynak kimliği, tam/göreli yol, Unicode başlangıç/bitiş
ofseti ve QA skoru. Mevcut `margin > 0` kuralı geçilmezse bu alan `null` olur;
`results` yine korunur. Bu cevap adayı ve kaynak başına QA kararı semantik
doğruluk garantisi değildir. `decision` yalnız adayları ayrı ayrı değerlendiren
E03 kararıdır; kaynakların birlikte yeterliliği veya bütün arşivde yokluk değildir.

Alıntılar `snapshot_id` ve `content_sha256` ile **indeksteki metne** bağlıdır.
`quotes` ilk E5 kesitini korur; QA parçası bunun dışındaysa en fazla 600
karakterlik ek bağlam da verir (cevap parçası daha uzunsa tamamı korunur).
Her alıntıda `text`, `start`, `end`, `kind` bulunur. Ofsetler Python Unicode
kod noktalarıdır; satır sonları değiştirilmez. İndeks işlem sırasında değişirse
`SNAPSHOT_CHANGED` hatası döner; farklı sürümlerin kanıtları karıştırılmaz.
Güncel dosya için `read_source` kullanılabilir; `changed`/`missing` dikkate alınır.
Dosya yolları yalnız çıktı metaverisidir; QA modeline soru ve kaynak metni gider.
QA dosyaları ilk yüklemede mevcut model edinme manifestinin boyut/SHA değerleriyle doğrulanır.

E03 worktree kökünden JSON CLI:

```sh
PYTHONPATH="$PWD/src:$PWD" .runtime/qa-venv/bin/python -B -m experiments.decision_model.multi_source \
  --index "/arsiv-indeksi" --query "Sorunuz" --model-dir "/yerel-e5-base" \
  --qa-model-dir .models/xlmr-qa-a5fab9908c8d856e8c583fd41ba6d92444e46477
```

Host LLM için ayrı, isteğe bağlı MCP girişi:

```sh
PYTHONPATH="$PWD/src:$PWD" .runtime/qa-venv/bin/python -B -m experiments.decision_model.multi_source_mcp \
  --index "/arsiv-indeksi" --model-dir "/yerel-e5-base" \
  --qa-model-dir .models/xlmr-qa-a5fab9908c8d856e8c583fd41ba6d92444e46477
```

Bu MCP girişi `search_sources` ve mevcut modelsiz `read_source` araçlarını
sunar; `search_sources` yeni `e03-multi-source-1` şemasını ilan eder.
Aynı oturumda modeller tembel yüklenir ve yeniden kullanılır; istekler seri
işlenir. **Deneysel oturum iki modeli süreç bitene kadar tutar; ürünün 300
saniye boşta kapanan işçi politikası bu girişe taşınmadı.** Mevcut ürün
CLI/MCP girişleri, `src/`, ürün şemaları ve main değiştirilmedi.

Eski `local.py`, `run_local.py`, freeze, protokol ve deney sonuçları korunur.
Yeni çıktı doğrulaması eski deneyin tekrarı veya yeni kalite başarısı sayılmaz.
Kontrollü modellerle çoklu kaynak, null cevap, path/alıntı-ofset eşleşmesi,
snapshot değişimi, gerçek stdio araç çıktısı ve hata taşıması testleri:

```sh
PYTHONPATH="$PWD/src:$PWD" .runtime/qa-venv/bin/python -B -m unittest discover \
  -s tests -p test_local_multi_source.py -v
```

Bu değişikliğin doğrulaması: 14 yeni test ve tüm paketle 173/173 test geçti;
yazardan bağımsız incelemede kabulü engelleyen bulgu bulunmadı. Mevcut dört
belgeli public demo indeksinin ayrı kopyasında, gerçek pinned E5 + QA ile CLI
ve MCP aynı dört kaynağı/yolu/alıntıyı ve ayrı `best_answer: "rahibi"` sonucunu
üretti (`John Wesley kimdir?`). Alıntı-ofset/hash eşleşmeleri doğrulandı.
Bu, yeni çıktı ve taşıma kontrolüdür; yeni bir kalite deneyi veya kişisel
arşiv doğrulaması değildir. Ham doğrulama kayıtları bu sohbetin OS temp çalışma
dizinindedir; önceki bilimsel deney kayıtları değiştirilmedi.
