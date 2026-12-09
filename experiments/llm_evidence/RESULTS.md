# E02 — Host LLM ile kaynak kanıtı kontrolü sonuçları

**Deney tamamlandı; bu prototipi şu hâliyle main'e almayı önermiyorum.**
Kaynakla destekli cevap üretilebildi ve Wesley'nin yanlış reddi düzeldi.
Buna karşılık ana24 sorunun yalnız11'inde kesin doğru cevap/ret üretildi;
7 belirsiz ve6 zaman aşımı var. Bu13 örnek başarısızlık/çözülememe olarak görünür
kalır; yalnız tamamlananlara bakıp %100 başarı iddiası yapılmaz.

## Düzen ve sınırlar

Ayrı `codex/llm-evidence-experiment` dalı, main `ecd33dbe` değişmedi. E01 de
korundu. GPT-6.1 Sol/high alt ajan prompt, strict şema ve görünür alıntı
doğrulayıcısını hazırladı; koordinatör kod, ham kaynaklar ve cevapları inceledi.
[Protokol](PROTOCOL.md), [rubrik](GRADING.md), [sorular](questions.jsonl) ve
prompt/şema/native0.174.0/sürücü/veri/model hash'leri kararlar öncesi donduruldu.
Sabit kaynak commit'i `dedc7d7cff2ff1356ebd62776efdbc109a4aab09`;
freeze SHA256 `f7389bd054ed22b6251a3fbfc0f29d86d33c2d20402e2c03b10fab00136be8be`.

Aynı pinned E5-base/CPU480 dosyadan ilk5 adayı getirdi; puanla elemedi.
LLM'ye puan/gold verilmedi. Soru+kesitler ve yalnız5 ID için ençok5 read_source
çağrısı kullanılabildi. Karar+cevap+alıntı aynı ajan turunda üretildi; ayrı
hakem LLM yok. Araç okumaları aynı tur içinde birden çok model isteğine yol
açabilir. Hiçbir özel proje/kullanıcı belgesi modele aktarılmadı; kaynaklar
kamuya açık XQuAD'dır. Mevcut ChatGPT auth kullanıldı; APIkey/yeni servis yok.

## Ana24 yeni soru: tam payda korunmuş sonuç

| Tür | N | Destekli doğru sufficient | Doğru kapsamlı insufficient | uncertain | timeout |
|---|---:|---:|---:|---:|---:|
| Cevaplı |8|6|0|0|2|
| Tam adı arşivde geçmeyen kişi |8|0|3|4|1|
| Konuya yakın eksik özellik |8|0|2|3|3|
| Toplam |24|6|5|7|6|

18 çıktı JSON/alıntı kontrolünden geçti;11 kesin karar,7 belirsiz var.
Cevaplıda modelin verdiği yanlış ret0; fakat2 cevaplısoru hiç karar alamadı.
Cevapsızda sufficient0 gözlendi;16 negatifin yalnız5'i kesin reddedildi,
7'si belirsiz,4'ü timeout. Bu nedenle yalnız 0 yanlış kabul oranı tek başına
başarı göstergesi değildir. Deneyin tamamındaki 11 literal alıntının 11’i geçerli (ana 24 soruda 6 alıntı); anlamsal olarak
cevabı desteklediği ayrıca koordinatörce incelendi (kör insan değerlendirmesi değil).

Aynı yeni E5 gövdelerinde sabit E01 score-only kuralı replay edildi; yeniden
ayar seçilmedi:8 cevaplıyı koruyor,8 absententity'yi reddediyor,8 yakın-konu
negatifin tamamını aday olarak geçiriyor. Baseline aracı aday sıralar; aday
bulmasını cevap doğruluğu iddiası gibi yorumlamıyoruz. E02 gerçek cevap kararını
sınar, E01 ise aday boşaltma kuralıdır; farklı görevlerin paydaları açık tutulur.

## Kullanıcının üç kontrolü

| Soru | E01 skor kuralı | E02 |
|---|---|---|
| yigit bostancı kimdir | Adayları keser (0,7776) | uncertain:4 metin okundu,1 okuma hatası; kişi hakkında cevap uydurmadı. |
| John Wesley kimdir? | Doğru kaynağı eleyerek yanlış ret (0,7862) | sufficient: **İngiltere Kilisesi rahibi** alıntısıyla doğru cevap. |
| John Wesley'nin kişisel telefon numarası | Adayları keser (0,7742) | uncertain:4 metin okundu,1 okuma hatası; numara uydurulmadı. |

Diagnostic3 ve mekanizma2 ana24 paydasına eklenmedi. Mekanizma örneklerinde
başlangıç kesitleri bilerek boştu. İki örnekte de gerçek read_source çağrıları
yapıldı ve okunan metinden doğrulanmış alıntıyla sufficient üretildi:
5'eristek, sırasıyla4 ve5 başarılıtammetin okuma. İlkinde ilgisiz bir okuma
hatasına rağmen eldeki açık olumlu kanıt yeterli görüldü.

## Zaman aşımı ve okuma hataları

35 native oturumun tamamı denendi;29 completed,6 timeout. Timeoutların tamamı
ana24 içinde ve180 sınırında. Altısında MCP keşfi tamamlandıktan sonra hiçbir
tools/call,cevap veya usage gelmedi; çalıştırıcı SIGTERM ile kapattı.
Bu modelin hatalı JSON verdiği veya180 s boyunca düşündüğü kanıtı değildir.
Sağlayıcı request/stream logu yok; kesin neden belirlenemiyor. Hiçbiri tekrar
edilmedi veya başarılı örnekle değiştirilmedi. Basit soru içermeyen JSON
transport kontrolü9.366 s'de başarıyla tamamlandı; bu da tek başına nedeni açıklamaz.

77 izinli read_source isteği67 doğrulanmış currentmetin ve10 INDEX_BUSY hatası
üretti. Scope proxy doğrulanmayan cevabı UNVERIFIED_READ_RESPONSE ile kesti.
Yazarın varlığını hata mesajından çıkarmadık: stok kod locked/busy durumlarını
aynı INDEX_BUSY koduna eşliyor. Ayrı LLM'siz,10 taze SQLite kopyasında 5'er paralel
okuma testinde36 current / 14 INDEX_BUSY görüldü; uygulama yazarı yoktu. Bu,
read-only eşzamanlı kullanımda teknik sorunu yeniden üretir; üretim hata oranı
veya sıfır-araçlı LLM timeoutlarının nedeni olarak sunulmaz. Runtime düzeltilmedi.

## Gerçek süre ve native token maliyeti

- 29 karar oturumu: 1667.1 s gözlenen toplam (6×180 s sınırı dahil). Tamamlanan23 oturumun medyanı **23.02 s**; bütün29 denemede medyan **25.90 s**, p95 **180.02 s** (timeoutta sansürlü).
- Karar oturumlarında usage bulunan23 örneğin native toplamı **850,094 input**, bunun **442,112 cached input**; **10,215 output**. Altıtimeoutun kullanımı **unavailable**; sıfır veya bu toplamın parçası değil.
- Answer-only6 kontrol: medyan **6.74 s**, toplam **78,107 input / 473 output**,0 tam metin okuma. Bu altı küçük örnekte2 destekli cevap+4 null çıktı doğruydu; genel doğruluk üstünlüğü çıkarılmaz.
- İlk6 eşlenmiş sorunun yalnız4'ünde iki tarafta geçerli tamamlanma var. Bu4 çiftte gözlenen medyan ek süre **16.63 s**, ortalama input farkı **25770**, output farkı **401.5** token. E02 bu çiftlerde toplam13 başarılıtam metin okudu; kontrol0.

Bu tokenlar native Codex host toplamıdır; sistem/araç tanımları, cache ve
araç-sonrası yeni model isteklerini içerir. Salt kanıt kararının veya üretim
uygulamasındaki evrensel ek token maliyeti değildir. Reasoning alt sayacı
output'a tekrar eklenmedi. TL/API faturası hesaplanmadı. Kontroller daha sonra
çalıştı; cache/sıra ve prompt/okuma davranışı farklı. Farklar küçük4 çiftin
betimleyici ölçümüdür, nedensel/evrensel performans tahmini değildir.

Soru içermeyen ek teknik JSON kontrolü ayrıca 11.713 input / 15 output token
ve 9,366 s kullandı; kalite ve eşlenmiş maliyet paydasına eklenmedi. Geliştirme
ve inceleme ajanlarının tokenları bu native deney sayaçlarına dahil değildir.

Yerel E5 edinimi tekrarlanmadı; model yükleme4.359 s, indeks28.437 s ayrı
hazırlık maliyetleridir. LLM çağrılarında yeni embedding modeli yüklenmedi.
İlk5 aday LLM'ye hâlâ gönderildiği için bu yöntem ilk aday payload'unu azaltmadı.

## Karar ve veri sınırlamaları

Wesley kontrolü, düşük benzerlik puanıyla ret yerine doğrudan kanıt okumanın
faydasını gösterdi. Fakat mevcut pipeline'ın ana24 soruda kesin doğru çözüm
kapsaması **11/24 (%45,8)**; belirsizlik/transport ve yüksek süre/token yükü
nedeniyle şu hâliyle ürünleştirme önerilmez. Önce okuma erişilebilirliği ve
native host beklemeleri ayrıştırılmalı. Altı soruluk basit cevap+alıntı
kontrolü daha az okuma yaptı; bunun genellenmesi için bağımsız yeni test gerekir.

Sorular küçük, sentetik ve önceden görülen dört selection ailesinden gelir;
kişisel arşiv veya kör/aile bağımsız doğrulama değildir. İki SHA256 sorusu
özellikle kapsam belirsizliği taşır: payload'da content_sha256 metadata'sı
vardır, fakat sabit yönerge yalnız kaynak metninden alıntıya izin verir.
Bu sorular metin kanıtı kuralıyla negatif etiketlendi; metadata sorularına
cevap verebilen genel ürün için aynı yorum geçerli değildir. Etiketleri
sonuç görülünce değiştirmedik, bu sınırlamayı review tablosunda açıkça işaretledik.

Kullanılan yöntemle **getirilen/görülen kaynaklarda yeterli destek yok**
denebilir; bütün arşivde kesin yokluk kanıtı üretilmez. Negatifte belirsiz
kalarak cevap uydurmamak ile kesin yetersizlik tespiti ayrı başarılardır.

## Kanıt ve çalışma durumu

[Özet](../../artifacts/llm-evidence/summary.json),
[35 vaka](../../artifacts/llm-evidence/cases.json),
[anlamsal inceleme](../../artifacts/llm-evidence/semantic-review.json),
[ham native/wire kataloğu](../../artifacts/llm-evidence/export-catalog.json),
[LLM'siz okuma kontrolü](../../artifacts/llm-evidence/readonly-concurrency-probe.json).
158 ürün+E02 test ve12 private harness offline test geçti. Bu testler gerçek LLM
kararlarının yerine sayılmadı. Özgün yerel kayıtlar korunur; yayın kopyalarında
yalnız metadata yolları redakte edilir, sayı/metin/sıra aynıdır. Özel native
launcher/proxy,auth,model veSQLite veritabanı Git'te tutulmaz. Yayın freeze'i
çalıştırılabilir girdi değildir. Deney ayrı dal ve draft PR'da kalır; main/E01
ve ürün sözleşmesi değiştirilmedi.
