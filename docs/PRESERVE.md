# Preserve araması

Preserve, özgün sorgunun ret kararını koruyan çift dilli yanıt seçimidir.
E05’te Türkçe soruların İngilizce biçimlerinde farklı doğru yanıtlar
bulabildiğimizi gördük. Özgün retleri koruyarak bu kazanımdan yararlanmak için yöntemi isteğe bağlı ekledik.

Önce özgün sorgu çalışır. Yanıt seçilmezse işlem bir aramada biter.
Yanıt seçilirse Türkçe soru yerel Marian modeliyle İngilizceye çevrilir.
İkinci aramanın adayları kendi içinde yeniden sıralanır. İngilizce yolunda
kabul edilen aday yoksa özgün adaylar arasından seçim yapılır.
İngilizce girişte çeviri yapılmaz ve yalnız yeniden sıralama uygulanır.
Dil kullanıcı veya çağıran ajan tarafından belirtilir.

## Neden tercih ettik?

| 60 soruluk küme | Mevcut | Preserve |
|---|---:|---:|
| Eski TR/EN final | 38 | 39 |
| Ek TR/EN sorular | 29 | 31 |
| Ek Türkçe sorular | 14 | 20 |
| Türkçe kaynak çıkarma kontrolünde yanlış kabul | 14 | 14 |

İlk üç satır aynı dosyada referans metin ve başlangıç konumuyla eşleşmedir.
Türkçe kümede 9 kazanç ve 3 kayıp, net 6 ek isabet elde ettik. İkinci bir
yapay zekâ inceleyicisinin yöntem adlarını görmeden verdiği ek anlam
puanında 26/60’tan 32/60’a çıktık. Bu ikincil ölçüt yoruma açıktır.
Kaynak çıkarma, makalenin iki dildeki bütün dosyalarının kaldırıldığı
yapay bir kontroldür. Aynı 15 makaledeki sorular bağımsız kullanıcı
arşivi başarısı sayılmaz.

Daha serbest çift dilli sıralama Türkçe kümede 21 isabete çıktı ancak
yanlış kabulü 16’ya yükseltti. Preserve’i, özgün retleri koruyarak
elde ettiği kazanım nedeniyle ekledik. Tam deney, kod ve ham kayıtlar
yerel Git’in codex/e05-query-strategies dalında 1413201 kaydındadır.

## Kurulum ve komut

Bu sürümün kök dizininde ilk kurulum için aşağıdaki komutları kullanın.
Windows’ta `python3` yerine `py -3.13` kullanılabilir. Kurulum yaklaşık
310 MB ek [Marian çeviri dosyası](../src/kaynak_arama/evidence/translation.json)
indirir. Kaynak model [Helsinki-NLP opus-mt-tr-en](https://huggingface.co/Helsinki-NLP/opus-mt-tr-en/tree/19c65427cc2af5f191337d4899e0348c4af25902)
Apache 2.0 lisanslıdır. Arama sırasında metinler bilgisayarda kalır.

```sh
python3 kurulum.py --demo --yes --preserve
python3 calistir.py --json preserve-search "Atlas 2.0 ne zaman yayınlandı?" --language tr
```

Demo sürüm takvimindeki `March 2026` ifadesi yanıt adayında yer alır.
`search_count=2` ve `searches.english` çeviri yolunun çalıştığını gösterir.

“Atlas uygulaması çevrimdışı erişimde telemetri gönderiyor mu?” sorusunda
ilk sıradaki `en-offline-access-policy.md` dosyası **yerel arama sırasında**
telemetri gönderilmediğini söylüyor. Model bu olumsuz cümleden kısa yanıt
seçemeyebilir. Bu durumda `best_answer=null` ve `original_rejected=true`
döner. Çeviri yapılmaz. `searches.original.results` içindeki alıntıları
kontrol edin. Bu sonuç arşivde cevap bulunmadığını göstermez.

[24 soruluk demo incelemesi](PRESERVE_DEMO.md) aynı davranışın başka hangi
sorularda görüldüğünü ve bağımsız çeviri denemesini açıklar.

Kendi arşivinizi kullanırken ilk komutta `--demo` yerine `--archive "/notlar"`
verin. Mevcut kurulumda paketi güncelledikten sonra arşivi değiştirmeden
`python3 calistir.py setup --preserve --download-models` komutuyla da
etkinleştirebilirsiniz. Kurulum çeviri klasörünü yapılandırmaya kaydeder.
Tek çağrı için `--translation-model-dir` ile hazır model klasörü seçilebilir.

MCP sunucusunu yeniden başlatıp `preserve_search` aracına
`{"query":"Chivas USA hangi sezonun ardından uzaklaştırıldı?", "language":"tr"}`
verin. Tarih için CLI’da `--as-of`, MCP’de `as_of` kullanılır. Standart
arama ve oturum araçları kendi akışını sürdürür. Preserve kendi içinde
en fazla iki arama yapar.

Üst düzey `best_answer` seçilen adayı, `route` bu adayın hangi sorgudan
geldiğini gösterir. `searches.original` ve varsa `searches.english`
alanlarında her sorgunun adayları ve alıntıları korunur. `source_id`,
`content_sha256` ve Unicode `start/end` konumlarıyla metni kontrol edebilirsiniz.
Yanıt kaynak dilinde kalır. Model yükleme hatası ret sayılmaz.

**Örnek.** 480 dosyalık deney arşivinde “1964 yılında hangi kale inşa edildi?”
sorusuna özgün arama “St. Johns Nehri”, Preserve “Fort Caroline” yanıtını
seçti. [Paragrafın](https://github.com/yigitbstnci/kaynak-arama/blob/archive/academic-0.4.0/fixtures/xquad/corpus/en/xquad-paragraph-50fe07444291e7ac7463-en.md)
son cümlesine göre 1964’te kalenin bir kopyası inşa edildi. Paket içi mini
demoda bu paragraf yoktur.

## Neyi optimize ettik?

Sorgu dilinden dolayı kaçan yanıtları bulmayı ve aday seçimini iyileştirdik.
Dosya sıralamasını değiştirmedik. Dosya başına QA marjından sıra cezası
çıkarıyoruz. Dillerin ham QA puanlarını birbiriyle yarıştırmıyoruz.
İlk ret durumunda çeviriyi atlamak deneydeki sonuç kuralını koruyan bir
uygulama optimizasyonudur.

Türkçe çift dilli sıralamanın deney medyanı 425 ms yerine 873 ms idi.
Bu preserve için ayrı ölçülmüş süre değildir. İlk ret kısa devresi
uygulandıktan sonra gecikme yeniden ölçülmedi. Ek çeviri modeli RAM ve
disk kullanır. Windows/Linux entegrasyonu bu ekleme için doğrulanmadı.

Future, expired veya unknown gibi geçerlilik alanları adayda korunur.
Bunlar anlam doğruluğu kanıtı değildir. best_answer bir adaydır,
semantic_evidence_verified daima false kalır. İki sorguda indeks
sürümü farklıysa işlem hata verir. Son seçilen kaynağın güncel baytları,
hash’i ve alıntı konumu son aşamada tekrar doğrulanır.

## Ürün entegrasyonunun doğrulanması

15 Aralık 2026’da macOS ARM64 ve Python 3.13.2 üzerinde 245 test geçti.
Yeni paketi mevcut bağımlılıkları kullanan ayrı bir ortama kurduk. Hazır
model dosyalarıyla çevrimdışı kurulumu ve yeniden yapılandırmada çeviri
yolunun korunduğunu kontrol ettik. Gerçek stdio MCP istemcisi sekiz araç
buldu. Fort Caroline sorgusunda kurulu paketin CLI ve MCP JSON çıktıları
birebir eşleşti. Üstteki başarı oranları E05 ölçümlerine aittir. Bu
entegrasyon kontrolünde bütün kalite deneyini yeniden çalıştırmadık.
