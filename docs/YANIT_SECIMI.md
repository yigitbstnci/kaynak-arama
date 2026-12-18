# Yanıt seçiminde kaçırılan yanıtlar ve yanlış kabuller

18 Aralık 2026 · Araştırma dalı

**Öneri.** Preserve’in varsayılan ret kararını şimdilik koruyalım. Yeni
adaylar arasında en iyi dengeyi, çeviriden seçilen ek yanıtı aynı cümlede
kontrol etmek ve açık ay çelişkilerinde yanıtı elemek sağladı. Bu iki
kontrol yalnız sekiz kararı değiştirdi. Yedi yanlış kabulü önledi ve bir
yeni eşleşme sağladı. Tarih dışındaki sorular için kanıt sınırlı.

## Neyi ölçtük?

Her yöntemi aynı 648 durumda karşılaştırdık. Bunlar bağımsız 648 kullanıcı
sorusu değil. Aynı soru farklı dilde veya ilgili makale çıkarıldıktan sonra
tekrar yer alabiliyor.

- **382 cevaplanabilir durumda** birincil ölçü referans eşleşmesi.
  XQuAD'da dosya, metin ve başlangıç konumu aynı olmalı. Demoda ve yeni
  notlarda beklenen dosyada etiketli yanıt parçasının bulunması yeterli.
  Eşleşmeyen seçimi doğrudan yanlış saymıyoruz. Örneğin “1349 ilkbaharı”
  metni “1349” ile birebir eşleşmiyor, oysa kaynak mevsimi de doğruluyor.
- **266 yanıtsız kontrolde** herhangi bir aday seçimini yanlış kabul saydık.
  200 kontrolde ilgili makalenin iki dildeki dosyaları çıkarılmıştı. Kalan
  arşivde başka bir eşdeğer cevap bulunması olası. Diğer 66 kontrolde
  kaynağın belirtmediği bir özelliği veya koşulu sorduk.
- Kabul ölçütümüz, yeni yanlış kabul yaratmadan ve mevcut doğru adayları
  kaybetmeden ek isabet kazanmak. Toplam sayıların yanında değişen tekil
  kararları da denetledik. Bu ölçüm tüm seçilmiş yanıtların anlamsal hata
  oranını belirlemiyor.

| Yöntem | Eşleşme / 382 | Seçilmiş ama eşleşmeyen | Yanıt yok | Yanlış kabul / 266 |
|---|---:|---:|---:|---:|
| Mevcut Preserve | 196 | 133 | 53 | 47 (%17,7) |
| İlk retten sonra serbest çeviri | 208 | 144 | 30 | 57 (%21,4) |
| İki dilde aynı ilk dosya ve yüksek puan | 199 | 134 | 49 | 51 (%19,2) |
| Önceki koşullar ve soru türü kontrolü | 199 | 134 | 49 | 51 (%19,2) |
| Ek aday için aynı cümlede sözcük kontrolü | 197 | 133 | 52 | 47 (%17,7) |
| Cümle kontrolü ve genel sayı/ay şartı | 191 | 133 | 58 | 38 (%14,3) |
| **Cümle kontrolü ve açık ay çelişkisi** | **197** | **133** | **52** | **40 (%15,0)** |

Yanlış kabul farkı 7/266, yaklaşık **2,63 yüzde puanı**. Cevaplanabilir
kümede kazanç 1/382, yaklaşık **0,26 yüzde puanı**. Kümeler farklı
amaçlarla seçildiği için bu oranlar gerçek kullanıcı trafiğini temsil etmez.

## Deney sırası ve kontroller

1. E05’in 260 cevaplanabilir ve 200 kaynak çıkarılmış kaydında adayları
   yeniden puanladık. Final, ek ve Türkçe kontrolünde Preserve için önceki
   39/60, 31/60 ve 20/60 sonuçlarını yeniden ürettik. Ek kümenin kaynak
   çıkarma kaydı yok. Eski skorların yeniden kullanıldığı bu bölüm güncel
   model çalıştırması sayılmaz.
2. 480 dosyayı güncel ürünle yeniden indeksledik. E05'in beş kümesindeki
   soru kimliklerini dışlayarak farklı paragraflardan 80 Türkçe soru seçtik.
   Aynı makaleler tekrar görülebilir. Ayrıca 24 demo sorusu ve 20 yeni
   yanıtsız kontrol çalıştırdık.
3. İlk iki sıkı kural olumlu görününce 12 hedefli karşı örnek ekledik.
   Her ikisi de mevcut iki yanlış kabulü altıya çıkardı. Normal sürümün
   tarihi beta sürümüne, günlük yedek şifrelemesi anahtarların kendisine
   atfedildi. Bu sonuçtan sonra cümle kontrolünü tasarladık.
4. Sekiz yeni sentetik notta 8 destekli ve 16 yanıtsız soru çalıştırdık.
   Mevcut Preserve 7 doğru aday seçti, ayrıca 13 yanlış kabul yaptı.
   Örneğin sensörlerin kalibrasyon süresini değiştirme süresi olarak verdi.
   Yanıtı zaten seçilmiş sorulardaki bu hataları sadece ikinci dilde arama
   yaparak gideremiyoruz.
5. Genel sayı/ay şartını sekiz yeni soru çiftinde sınadık. Dört yanlış
   kabulü önledi ama Nisan yerine 2024-04-09 yazan kaynaktaki doğru yanıtı
   kaybetti. Eski finalde de dört doğru yanıtı eledi. Örneğin 15. yüzyıl
   sorusunun kaynağında 1455–1536 yazması bu kurala yetmedi.
6. Son kuralı belirledikten sonra **altı yeni soru çifti** hazırladık.
   İki yöntemde de 5/6 doğru eşleşme vardı. Yanıtsız altı soruda yanlış
   kabul 4'ten 2'ye düştü. Bu son grup küçük ve özellikle ay uyuşmazlığı
   için tasarlandı. Daha önceki örnekler üzerinde yöntem geliştirildiği
   için toplamlar bağımsız doğrulama sayılmaz.

## Karar nasıl değişti?

**Ek aday.** İlk aramada ret alan Türkçe soruda İngilizce çeviriyle arama
yapıldı. Her iki dilde de aynı dosyanın ilk sıraya gelmesi, çeviri
adayının ilk sırada olması ve kısa yanıt puanının boş yanıt puanını en
az 2 aşması istendi. Bu puan farkı deneysel bir seçim, olasılık değildir.
Basit bir düzenli ifadeyle evet/hayır soruları elendi. Yalnız belirli
tarih, miktar ve algoritma sorularında sayısal karakter içeren yanıtlar
değerlendirildi. Sorudaki sayılar çeviride aynı kalmalı ve kaynakta bulunmalı.
Son olarak çevirideki işlev ve soru sözcüklerini çıkardıktan sonra en az iki
terimin kalması ve bunların tamamının adayın bulunduğu cümlede geçmesi istendi.

Bu yolla yalnızca günlük yedekler için **AES-256-GCM** kazanıldı. “90 gün”
doğru bir adaydı ama puan farkı 0,15 olduğu için elendi. Telemetri sorusu
için kısa yanıt seçilmedi. Yerel arama sırasında telemetri gönderilmediği
kaynak cümlede açıkça yazıyor. Tek başına “not” yeterli bir alıntı değil.

**Mevcut adayı eleme.** Soruda tek bir açık Türkçe ay adı, adayın dosyasında
ise tek ve farklı bir ay varsa yanıt verilmedi. Türkçe ve İngilizce ay
adları ile ISO tarihleri karşılaştırıldı. Birden fazla ayda, bilinmeyen
tarihte ve İngilizce “may” belirsizliğinde kontrol karar vermiyor.
Bu nedenle haziran ayı sorusuna mayıs satışları, temmuz göl sorusuna
mart ölçümü hâlâ gelebiliyor. Ayrıca Türkçede “ocak” ve “ekim” gibi
çok anlamlı kelimeler yanlış ret oluşturabilir.

**Soru bazında sonuç.** Mevcut yöntemin yanıt verdiği 7 yanıtsız durumda
son aday ret verdi. Yeni bir yanlış kabul veya kaybedilen olumlu yanıt
gözlenmedi. Diğer tek değişiklik demo sorusu 13'tü. Yeni 80 Türkçe
XQuAD sorusunda ve eski E05 kayıtlarında bu son yöntem hiçbir seçimi
değiştirmedi. Bu sınırlı kazanç genel bir ürün değişikliğini desteklemiyor.

## Araştırma dayanağı ve sınırlamalar

- [Kamath, Jia ve Liang, 2020](https://aclanthology.org/2020.acl-main.503/)
  alan değiştiğinde model güveninin tek başına yetersiz kalabildiğini
  gösteriyor. Bu nedenle puan eşiğini farklı arşivlerde de sınadık.
- [Rajpurkar ve diğerleri, 2018](https://aclanthology.org/P18-2124/)
  cevaplanabilir sorulara benzeyen yanıtsız örneklerin önemini gösteriyor.
  Aynı konu üzerinde zaman, özne ve işlem değişiklikleri kullandık.
- [Clark ve diğerleri, 2019](https://aclanthology.org/N19-1300/)
  doğal evet/hayır sorularının çıkarım gerektirdiğini gösteriyor.
  İleride bu sorular için tam kaynak cümlesi ile “destekliyor / çelişiyor /
  belirsiz” ayrımını ayrıca ölçmek gerekir. Bu deneyde çıkarım modeli yok.

Serbest çevirinin XQuAD'da eklediği 16 aday, yöntem adları gizlenerek tek
bir yapay zekâ inceleyicisine de gösterildi. 12 kabul, 3 ret, 1 belirsiz
değerlendirmesi ikincil gözlemdir. Tüm sonuçlar insan eliyle etiketlenmedi.
Yeni 124 sorguluk ilk canlı grupta çeviriyle ikinci araması yapılan retlerde
ortanca ek süre yaklaşık 0,39 saniyeydi. Model bellekteydi. Bu süre uçtan
uca CLI gecikmesi değildir.

## Tekrar çalıştırma

[Deney kodu](../experiments/answer_selection/) ve
[küme bazında sonuçlar](../experiments/answer_selection/results.csv)
üründen ayrıdır. CSV'de `hit` eşleşen aday, `other` diğer seçili aday,
`abstain` seçim yapılmayan durumdur. `absent` satırlarında `other` yanlış
kabuldür. Yöntem kodları tablodaki sırayla `preserve`, `free`, `agreed`,
`typed`, `sentence`, `combined` ve `month` olarak geçer.

macOS ARM64, Python 3.13.0, torch 2.15.0 ve transformers 5.27.1 kullanıldı.
Yerel E5, XLM-R ve Marian dosyaları ile paket demosu gerekir. XQuAD
(CC BY-SA 4.0) verisi ve geçmiş adaylar yerel Git nesnesi
`14132012c48e6e9a72e1356be4f2e3cbd6ac7ca4` üzerinden okunur. Bu nesne
sığ klonda bulunmayabilir. [Orijinal veri kaynağı](https://github.com/google-deepmind/xquad/tree/7d30520c717524000f0d9d2f9c10a069acd9d285)
ve lisans bilgileri eski deney ağacındadır. Ham alıntılar yalnız yerel
`build/answer-selection/` altında tutulur.

Preserve kurulu sanal ortamı etkinleştirip depo kökünde çalıştırın.

```sh
PY=python
D=experiments/answer_selection
"$PY" "$D/test_policy.py"
"$PY" "$D/data.py"
"$PY" "$D/live.py"
"$PY" "$D/live.py" --challenge
"$PY" "$D/transfer.py"
"$PY" "$D/score.py"
diff -u "$D/results.csv" build/answer-selection/results.csv
```

`delta.json` son yöntem ile Preserve arasındaki tekil değişiklikleri verir.
`changes.json` serbest çeviriyle eklenen eski ve ilk canlı grup adaylarını içerir.
Bu betikler araştırma içindir. Üretimde gerekli güncel kaynak ve indeks
kontrollerinin yerini almaz.
