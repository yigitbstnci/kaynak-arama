# E01 — insufficient_evidence prospektif karşılaştırma

Bu deney kullanıcı talebiyle ayrı worktree ve `codex/insufficient-evidence-experiment`
dalındadır. Ana ürün `main` / `ecd33dbe8f15193d672302a3463e35c81735511b`
korunur. `src/`, ana JSON şemaları ve ürün varsayılanları değiştirilmez.
Bu dosya gerçek yeni E5 sorgu skorlarından önce yazılmıştır.

## Kollar ve seçim kuralı

1. Mevcut ürün: aynı E5-base/CPU ile normal `service.search_sources`, en çok5aday.
2. Score: tepe skor eşik altındaysa `insufficient_evidence`, `results=[]`.
3. Score+name: aynı eşik; ek olarak yalnız tanınan yalın 2–6 kelimelik,
   baş harfleri büyük `X kimdir?` / `Who is/was X?` sorgularında tam isim
   normalize token dizisi bütün indeks metinlerinde yoksa sonuçları boşaltır.
   Normalizasyon TR harf/aksan/case toleranslıdır. Alias/implicit identity,
   değişmiş ad dizilişi ve lowercase/soru işaretsiz sorgular guard kapsamı dışıdır.

Aynı eşik yalnız mevcut `dev-20261208/rows.jsonl` içindeki 40 pozitif+40
kontrollü çıkarma kaydından seçilir. En az38/40 (%95) pozitif sorguyu kabul
eden eşikler içinde balanced accuracy en yüksek olan seçilir; eşitlikte
büyük eşik. Bu bir deney seçim kısıtıdır, ürün kabul hedefi değişikliği değildir.
Aday eşikler benzersiz dev tepe skorları ve hepsini kabul eden alt sınırdır.
Kod/protokol/veri/model/ayar hash'leri `freeze.json` ile dondurulur. Sonraki
sorular veya eski selection/final sonuçları ayar seçimine girmez. Sonuç kötü
çıkarsa eşik/kural yeniden ayarlanmaz; yeni sürüm ayrıca deney gerektirir.
Eski0.8099063634872437 eşiği sadece tarihsel referanstır.

## Veri ve etiketler

`questions.jsonl`: yeni yazılmış **72** sorgu, her türde12TR+12EN:
24 cevaplı paraphrase (alıntı+ofset ve iki bilinen EN/TR kaynak kimliği),
24 arşivde tam adı geçmeyen kişi,24 konuya yakın sentetik eksik-özellik sorusu.
İsim testlerinin yarısı lowercase'tir. İsimlerin tam normalize dizisi ve
eksik özelliklerin literal sözcük dizisi bütün480dokümanda yokluk denetiminden
geçer. Literal yokluk tek başına bütün semantik eşdeğerlerin yokluğunu ispatlamaz.
Cevaplı sorular4bilinen dev kaynak ailesinden gelir; aile bağımsızlığı/kör test
iddiası yoktur. Cevapsız sorular sentetiktir; doğal gerçek arşiv yargısı değildir.
İlk veri kurma denemesinde genel `cep telefonu` terimi başka bir paragrafta
bulunduğundan yapılandırma reddedildi; skor görülmeden daha özgül sorular
hazırlandı. Kullanıcının noktalamasız/ASCII isim örneği ayrı diagnostic kayıttır.

Ek panel: eski karışık final60pozitif+60kontrollü çıkarma ve tarihsel
120pozitif+120kontrollü çıkarma sonuçları **yeniden inference yapmadan**
score-only kuralıyla replay edilir. Panel paydaları birleştirilmez. Tarihsel
240/235dil filtresiyle480yeni karma deney eşdeğer veri sayılmaz; lexical corpus
farkı yaratmamak için o replay paneline nameguard uygulanmaz.

## Gerçek koşu ve maliyet sınırı

Yeni indeks yalnız bu worktree'de480fixture dosyasından ve aynı pinned E5-base
revision'ından üretilir. Model mevcut doğrulanmış dizinden read-only kullanılır;
ağ/LLM/yeni model/ücretli API yok. Tek encoder oturumunda yeni sorgular için
baseline bir kez ölçülür; score ve score+name aynı baseline JSON'una uygulanır.
Aynı encoding/ranking kullanıldığı için A/B farkı karar katmanıdır. Ham baseline
mutate edilmez. Her kolun ham gövdesi,ret nedeni ve sonuçlar saklanır.

72sorguluk bir ısınma turu sonrası her sorgu için1baseline retrieval+her karar
çağrısı zamanlanır. Karar microbenchmark'ında önceden kaydedilmiş aynı gövdeler
5tur tekrarlanır; deep-copy dahil elapsed CPU zamanı p50/p95 raporlanır.
Bütün sıcak pipeline modeli/OS cache'i sıcaktır. İndeks/model yükleme ayrı
kayıttır. İsim envanteri bir kez kurulup warm çağrılarda yeniden kullanılır.
Model-free ayrı süreçte snapshot okuma,inventory kurma ve tek PID `ps` RSS
öncesi/sonrası ölçülür; RSS farkı tam peak veya unique memory değildir.

Cold CLI iki sabit sorguda (`yigit bostancı kimdir`, `John Wesley kimdir?`)
üçkol×bir çağrı ölçülür; süreç/import/model+tek çağrılık inventory maliyeti
varsa dahildir. OS cache temizlenmez; bu6tekilölçümün p95'i türetilmez.

## Karşılaştırma ve kanıt

Her panel/tür/dil için cevaplı Hit@5 ve yanlış ret; cevapsız sorguda boş
sonuç/yanlış kabul; dönen dosya sayısı,kesit Unicode karakteri/UTF8 baytı,
canonicalJSON byte,baseline/ekkarar/inventory/coldCLI süreleri ayrılır.
Token veya TL ölçülmüş sayılmaz. “Cevap kesin yok” garantisi verilmez.
Eşlenmiş body/rank/hash/excerpt/ofset korunması, immutable raw sonuçlar,
source/model/data/freezehash ve gerçek import dosyaları denetlenir.

Çıktı her zaman yeni `artifacts/local/e01-run-*` dizinine append-only yazılır;
başarısız/yarım deneme başarılı veya sıfır maliyet olarak sunulmaz. Model/index
ve özel makine yolları Git'e eklenmez. Portable kopyalar yalnız metadata yolu
redaksiyonu ve raw→published SHA/bayt kataloğuyla yayımlanır. Sonuç raporunun
başarısız koşulları saklanmaz; deney main'e birleştirilmez.
