# E01 — Yetersiz kanıt kararının mevcut ürünle karşılaştırması

**Sonuç:** Kullanıcının örneğindeki gereksiz beş aday kesildi. Ek işlem süresi
çok küçük; buna karşılık cevaplı bazı sorular reddedildi ve konuya yakın
cevapsız soruların çoğu ayıklanamadı. **Bu sürümü main'e taşımayı önermiyorum.**
Deney ayrı dalda korunur; ana ürün ecd33dbe commit'inde değişmeden kalır.

## Dondurulmuş yöntem

`codex/insufficient-evidence-experiment`, ayrı worktree. Uygulama alt ajanı
GPT-6.1 Sol/high; kod ve sonuç denetimi koordinatör tarafından yapıldı.
[Protokol](PROTOCOL.md) ve [72 soru](questions.jsonl) skor görülmeden sabitlendi.
Ayar yalnız eski dev40cevaplı+40kontrollü çıkarma sorgusundan, en az38/40
cevaplıyı koruyan eşikler içinde en yüksek balanced accuracy ile seçildi:
**0.8053948879241943**; dev39/40korundu,34/40negatifreddedildi,BA0.9125.
Sonuçlara göre kural/eşik değiştirilmedi. Aynı pinned E5-base/CPU,480dosya,
60sözcük/12örtüşme,aynı ortak sıralayıcı ve aynı raw gövde üç kolda kullanıldı.

Kollar: mevcut ürün; score-only; score+name. Sonuncu yalnız baş harfleri büyük,
2–6kelimelik yalın `X kimdir?` / `Who is/was X?` sorusunda tam normalize isim
dizisinin bütün indeks metinlerinde bulunmasını ek sinyal olarak ister.
Yeni model/LLM/ücretli API yok. Kabul edilen gövde birebir korunur; ret
`insufficient_evidence`, boş results ve neden kodu döndürür. Bu, kesin
“arşivde cevap yok” hükmü değildir. Ürün MCP şemasına entegre edilmedi;
ayrı deneysel CLI/wrapper kullanıldı.

Baseline aday bulma aracıdır; tablodaki cevapsızlarda aday dönmesi, baseline
ürününün cevap doğruluğu iddia ettiği anlamına gelmez. Boşaltma yeni deneyin
karar görevidir.

## Yeni sorularda gerçek sonuç

| Ölçüt | Mevcut ürün | Score-only | Score+name |
|---|---:|---:|---:|
| Cevaplı24sorguda Hit@5 | 24/24 | 22/24 | 22/24 |
| Cevaplı sorguda yanlış ret | 0/24 | 2/24 | 2/24 |
| Tam adı arşivde bulunmayan24sorguda boş sonuç | 0/24 | 24/24 | 24/24 |
| Konuya yakın24cevapsızsorguda boş sonuç | 0/24 | 7/24 | 7/24 |
| Konuya yakın cevapsız sorguda gereksiz aday dönmesi | 24/24 | 17/24 | 17/24 |

Yanlış reddedilen iki soru **“John Wesley kimdir?”** (0.7861657) ve
**“Who is John Wesley?”** (0.7882860). İki sorunun da açık kaynakta cevabı
vardır: Wesley İngiltere Kilisesi rahibidir. Score kuralı isim kontrolünden
önce reddettiği için ek isim sinyali bunu kurtarmadı. Bu veri setinde nameguard
score-only üstüne **hiç ek karar kazancı sağlamadı**; daha düşük maliyetle
aynı sonuç score-only'den alındı. Bu, nameguard'ın her veride faydasızlığı
iddiası değildir. Lowercase/soru işaretsiz sorgular guard dışında kalır.

Kullanıcının tam sorgusu **`yigit bostancı kimdir`**: baseline tepe skoru
**0.7775629758834839**,beşaday; iki deneykolunda **0aday/insufficient_evidence**.
ASCII/büyükharf varyantı da aynı şekilde reddedildi. Bu iki diagnostic ana
72sorgunun paydasına eklenmedi.

Cevapsız48soruda dönen toplam kesit Unicode karakteri **82.699→32.247**
(yaklaşık **%61,0 azalma**); canonicalJSON **257.055→118.853 bayt**
(yaklaşık **%53,8 azalma**). Boş kararda sorgu/snapshot/uyarı/neden metni
kalır, JSON boyutu sıfır olmaz. Bunlar token/TL tasarrufu ölçümü değildir.

## Ek gecikme ve bellek

| İşlem | Gerçek ölçüm |
|---|---:|
| 74 sıcak baseline sorgu p50 / p95 | 40.889 / 43.098 ms |
| score ek karar p50 / p95 (370 çağrı) | 0.0356 / 0.1190 ms |
| score_and_name ek karar p50 / p95 (370 çağrı) | 0.0345 / 0.1188 ms |
| Model-free snapshot okuma / isim envanteri kurma | 18.79 / 31.98 ms |
| Envanter eklenirken gözlenen PID RSS farkı | 8.80 MiB |

Karar ölçümü deep-copy dahil, aynı baseline gövdelerinde5tur×74çağrıdır.
Baseline ve karar süreleri ayrı ölçülür; farklı tekrarların küçük p50 farkları
hız üstünlüğü sayılmaz. Warm model/OS cache sıcak; percentile p95 nearest-rank.
İsim envanteri batch oturumunda bir kez kuruldu. RSS iki `ps` anlık örneğidir;
peak/unique/toplam süreç ağacı veya işletim sistemi tahsisi garantisi değildir.
Envanter probe sürecinde numpy/torch/transformers yüklenmedi.

Cold süreç süreleri aşağıdadır; her hücre yalnız1gerçekçağrı, OS cache
sıcak olabilir. Import/model yükleme dahil olduğundan bu6süreyle ek katmanın
hızlandırdığı sonucu çıkarılmaz. Cold deneyCLI namekolunda envanteri yeniden
kurar; warm batch maliyetiyle karıştırılmaz.

| Sorgu | Baseline s | Score s | Score+name s |
|---|---:|---:|---:|
| yigit bostancı kimdir | 4.207 | 3.562 | 3.640 |
| John Wesley kimdir? | 3.704 | 3.598 | 3.702 |

## Eski panellerde yalnız replay

| Panel | Baseline cevaplı Hit@5 | Score Hit@5 | Cevapsız boş sonuç |
|---|---:|---:|---:|
| Karışık eski final | 60/60 | 57/60 | 48/60 |
| Tarihsel240/235hedef-dil paneli | 120/120 | 73/120 | 108/120 |

Bu satırlar yeniden E5 çalıştırılmadan eski raw gövdelere kural uygulamasıdır;
nameguard kullanıldı sayılmaz. Eski karma final≥54/60hedefi korunsa bile,
tarihsel diller arası kaynak kaybı ciddi olduğundan eşik genellenemez.

## Geçerlilik ve karar

72yeni soru12TR+12EN/tür olarak dengelidir. Cevaplı sorular4önceden bilinen
dev kaynak ailesinden yazıldı; kör/aile bağımsız test değildir. İsim örnekleri
ve eksik özellik soruları sentetiktir. Özellik sözcüklerinin literal olarak
480metinde geçmemesi bütün semantik karşılıkların yokluğunu kanıtlamaz;
annotation scope veri dosyasında açıktır. Kişisel arşiv genellemesi yoktur.
Tek MacCPU koşusudur; Windows performansı veya yeni ürün kabulü sayılmaz.

**Öneri:** Bu prototipi ayrı dalda tut. Düşük ek CPU maliyeti kanıtlandı;
cevaplanabilirlik güvenilirliği henüz yeterli değil. İkinci bir deneyde
cevaplı özel isimleri kurtaran kanıt sinyalleri ve konuya yakın cevapsızları
ayırt eden kontroller ayrı dev/test ayrımıyla ele alınabilir. Bu sonuçları
görüp aynı sorularda eşiği yeniden ayarlamak geçerli yeni test sayılmaz.

## Çalıştırma ve kanıt

```sh
# Ana ürün venv Python'unu kullanın; worktree kökündesiniz.
PYTHONPATH="$PWD/src:$PWD" /path/to/baseline/.venv/bin/python -m experiments.insufficient_evidence.cli --index /path/to/experiment/index --model-dir /path/to/model --query "yigit bostancı kimdir" --threshold 0.8053948879241943 --mode score
```

Orijinal model/veri/kod hash'leri [freeze yayın kopyasında](../../artifacts/insufficient-evidence/freeze.json),
74eşlenmiş gövde [rows.jsonl](../../artifacts/insufficient-evidence/rows.jsonl),
sonuçlar [summary.json](../../artifacts/insufficient-evidence/summary.json),
model-free RSS [inventory-probe.json](../../artifacts/insufficient-evidence/inventory-probe.json),
altı gerçek süreç [cold-cli-summary.json](../../artifacts/insufficient-evidence/cold-cli-summary.json),
yazardan bağımsız [audit](../../artifacts/insufficient-evidence/independent-audit.json)
ve [raw→published katalog](../../artifacts/insufficient-evidence/export-catalog.json) içindedir.
[161testlik regresyon](../../artifacts/insufficient-evidence/full-tests.json) geçti
(134mevcut+23policy/CLI+4runner). Ana src/şema ve
main commit'i değiştirilmedi; deney benimsenmiş ürün sürümü değildir.
