# E03-L — ücretsiz yerel karar modeli sonuçları

**Yerel ve API ücreti olmadan çalıştırıldı.** Bu küçük karşılaştırmada umut
verici; yine de iki yanlış kabul nedeniyle doğrudan üretime alma kararı değildir.
Main/E01/E02 değişmedi, deney ayrı dalda kalır. API hazırlık taslağı kullanılmadı.

## Ne çalıştı?

Tek model: **deepset/xlm-roberta-base-squad2**, revision
`a5fab9908c8d856e8c583fd41ba6d92444e46477`, model kartı lisansı CC-BY-4.0.
Bu OpenAI Decisions API'nin aynısı değil; SQuAD2 ile eğitilmiş extractive QA
head'i. Soru/metinden en iyi literal cevap span'ını seçer veya null'ı tercih
eder. Genel LLM/generation/harici API yok. Türkçe başarısı varsayılmadı.

[Prospektif protokol](LOCAL_PROTOCOL.md) ve kod/model/veri/ortam hash'leri
skorlar öncesi donduruldu; kaynak commit'i
`f70958a350776e2675b9d03f4fd4674bd5254f21`, freezeSHA
`a903a2e30648309fc1d9a30f8b3971485fe0db8b68303ae464b1a4352ce9612c`.
CPU/FP32,4 thread,384 token/128 stride,30 token span,batch8. Tüm overflowpencereleri
kullanıldı. Primary karar önceden sabit **span-null margin>0**; skor olasılık
değildir. Secondary cutoff yalnız eski dev80'den seçildi, testte ayarlanmadı.

## Aynı 27 soruda karar başarısı

27=E02 ana24+diagnostic3; iki panel ayrıca aşağıda ayrılır. Her koşul aynı
E5 top5 kaynağı kullanır: normal600 karakterkesit veya seri önceden okunmuş tam
metin. Model yalnız soru+metin alır; E5 score/gold/APIkey verilmez.

| Koşul / kural | Cevaplı kabul | Cevaplı yanlış ret | Cevapsız doğru ret | Cevapsız yanlış kabul |
|---|---:|---:|---:|---:|
| Kesit,primary0 |8/9|1/9|17/18|1/18|
| Tam metin,primary0 |9/9|0/9|16/18|2/18|
| Kesit,devcutoff |9/9|0/9|14/18|4/18|
| Tam metin,devcutoff |9/9|0/9|14/18|4/18|

Ana24 tekbaşına: kesitprimary TP7/FN1/TN15/FP1;tam metinprimary TP8/FN0/TN14/FP2.
İkisi de22/24 ikilikarar doğru;diagnostic3 primaryherkoşulda3/3. Genel27 doğruluk
25/27 diyehesaplanabilir;bilinen/sentetikbu küçük set bağımsızgenelleme değildir.
Yerelmodelin native uncertain sınıfı yok;214 skorun tamamıhatasız. Error'lar
ret başarısı sayılacak biçimde sınıf atanmadı.

### Kullanıcının üç kontrolü (primary0)

- **yigit bostancı kimdir:** iki koşulda da reddedildi; tam metin margin≈-0.197.
  Skor küçüknegatif; farklıisim/yazım/soruya dayanıklılık garantisi yoktur.
- **John Wesley kimdir?:** iki koşulda kabul; model `rahibi` parçasını seçti.
  Çevresindeki metin bunu İngiltere Kilisesi rahibi John Wesley'ye bağlar.
  Bu minimalspan düzgün tam cümle yanıt değildir; başkaLLM cevabı üretmedi.
- **Telefon numarası:** iki koşulda reddedildi; metinde numara yokken
  biyografideki rolü telefon kanıtı olarak kabul etmedi.

### Hatalar gizlenmedi

Kesitprimary, ABC2001–02 TRsorusunda doğru `Troika Design Group` span'ı bulduğu
hâlde margin-2.009 olduğu için yanlış ret verdi; tam metinde bu kabul edildi.
Tam metinprimary iki negatifte yanlış kabul verdi:

1. `Who is Zeynep Arvion?` → `Israeli Prime Minister` (kişiyi tanımlamıyor).
2. Taraklı deneyinin laboratuvar sokak adresi → `Elverişli koşullarda`
   (adres değil). Kesitprimary de ikinci örneği yanlış kabul etti.

Dolayısıyla literal kaynak span'ı seçmek **istenen bilgiyi içerme garantisi
sağlamıyor**. Pozitif acceptedspan'lar soru+kaynak bağlamıyla koordinatörce
incelendi:Troika, on/ten,40,Dallas vepriestrolü doğru; bazıları sözcük
parçası (`Dallas operas`) veya tek sayı, doğrudan cilalı cevap sayılmaz.
Bu semantik inceleme kör insan değerlendirmesi değildir.

## Kalibrasyon sınırı

Dev80 yalnız40 pozitif+40 kontrollüçıkarma; enaz38 pozitifretention içinde maxBA,
eşitlikte yüksekstrict>cutoff. Kesitte **-5.04582217335701** (TP38/TN30,BA.85),
tam metinde **-1.9466227293014526** (TP38/TN31,BA.8625). Cutofflar dondurulduktan
sonra test27 çalıştı; sonuçlara göre yeni eşik seçilmedi.

Bu daha gevşek eşikler testte4 yanlışkabul verdi. Özellikle **Yiğit sorusu iki
koşulda da yanlış kabul edildi** (`Ban Ki-moon`);kesitte telefon sorusu da
`papaz` ile yanlış kabul edildi. SecondaryRen-SHA256 örneğini de yanlış kabul
etti. Dev'de yüksek retention, yeni sorularda güvenilir ret garantisi olmadı.
Primary0 deneyde önceden tanımlıydı; sonuç gördükten sonra kazanan seçilip
üretim eşiği diye sunulmaz. API olasılıklarıyla bu logitmarginler aynı ölçüdeğildir.


Primary0 geliştirme paneli de saklandı: snippet TP31/40, TN37/40; fulltext TP35/40, TN36/40; bu nedenle yalnız yeni27sorudaki primary başarısından genel üretim eşiği çıkarılmaz.

## Gerçek yerel maliyet

| Ölçüm | Kesit | Tam metin |
|---|---:|---:|
| 27 testwarm p50 | 0.163 s | 0.351 s |
| 27 testwarm p95 nearest-rank | 0.300 s | 0.567 s |

Model edinimi **1,114,922,704 bayt / 84.95 s**, model yükleme
**2.252 s** (run'da Torchimport/threadsetting sonrası); ilkloadgate
importlar dahil2.691 s idi. Yeni venv yalnız SentencePiece0.2.3/Protobuf7.37.0
eklerini içerir; ana paketler readonly referanstır, main venv değişmedi.
Ölçülen operasyon sınırı RSSmaksimumu **1433.16 MiB**;peak/unique/toplam
sistemRAM veya asgari gereksinim değildir. Model disk boyutu ile RSS aynı şey değildir.

Warm süreler tokenizer+forward+decoder içindir; modelyükleme,önceden kaynak
okuma,E5 retrieval ve `ps`spawn maliyetini içermez. TekMacARMCPU seri koşu,
OS cache/diğer süreç etkileri ve batch/padding seçimi sınırlamadır. APIfaturası0;
CPUelektrik/RAM/disk bedelsiz kaynak değildir; TL/enerji ölçülmedi. İlk public
model/paket indirmesi dışında inference offlineflags+local_files_only ile yapıldı.

E02 native host'ta tamamlanan23 kararoturumunun medyanı23.02 s idi; fakat bu
process/network/system/tools/generation ve seçmeli okuma içerir. Buradaki
0.351 s saf yerel QA süreyle evrensel model-hızı oranı çıkarılmaz. Tam metinleri
önceden seri vermek E02'dekiMCP/SQLiteyarışını da kaldırıyor; farkın tamamı
model zekâsına atfedilemez. Kesitkoşulu kaynakmetinleriaynı olsa da E02 metadata
veüçlükarar+cevap üretimi, burada yalnızbinaryhead/span var.

## Geçerlilik, öneri ve kanıt

Bu sınırlı veriyle **yerel yol teknik olarak uygulanabilir ve düşük gecikmeli**.
Tam metinprimary doğru9 pozitifi korudu ama2 yanlışkabul var; üretim güvenilirliği
kanıtlanmış değildir. Dahaçeşitli, gerçektenayrıTR/EN soruları ve namedentity/
eksik özellik negatifleriyle yeni önceden sabitlenmiş değerlendirme gerekir.
Sadece bu27'ye bakıp guard/threshold ayarlayıp aynıseti yeniden başarı diye
sunmuyoruz. Geniş model taraması/eğitim veya main entegrasyonu yapılmadı.

Kaynaklar/QAmodeliSQuAD2-XQuADkökenlidir ve önceden görülmüştür; model kartı
multilingualencoder ve SQuAD2 train/GermanXQuAD değerlendirmesinden
söz eder; Türkçealan başarısı veya körgerçek arşiv iddiası yok. İkiSHA256 sorusu
metin-kanıtıscope'unda sentetiknegatiftir;E02 metadata'sındaki hash değeriyle
kapsam belirsizliği öncekiraporda açıklanmıştı. YerelQAmetadata okumaz.

[Ham özet](../../artifacts/local-decision/run/summary.json),
[kalibrasyon/kesit](../../artifacts/local-decision/run/snippet-calibration.json),
[kalibrasyon/tam metin](../../artifacts/local-decision/run/fulltext-calibration.json),
[semantik inceleme](../../artifacts/local-decision/semantic-review.json),
[bağımsız audit](../../artifacts/local-decision/audit.json),
[model kimliği](../../artifacts/local-decision/model-acquisition.json),
[raw/publishedkatalog](../../artifacts/local-decision/export-catalog.json).
214 soru-koşul/1124 decoded window/1070 source context denetlendi. Tam token logits
saklanmadığı için her penceredeki tüm start/end optimumu ham çıktıdan tekrar
kanıtlanamaz; exactdecoder frozen kod ve15 unittestle doğrulandı. 20 local ve
159 toplamoffline test geçti; bu mock/regression sonuçları modelkalitesi değildir.
Weights/venv/DB paylaşılmaz, model kartıatfı README'de. Portablefreeze yalnız
okuma kopyasıdır. Tekrarsız orijinal koşu yerelde korunur; bu dal main'e alınmaz.
