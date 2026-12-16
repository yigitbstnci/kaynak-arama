# Geliştirme etiketlerinin dayanağı

İlgili kaynak, sorgunun istediği bilgiye gövdesinde doğrudan dayanak veren
belgedir. Yalnız aynı proje/konu adını veya hata kodunu taşımak yetmez.
Birden fazla dosya gerçekten dayanak veriyorsa hepsi etiketlenir; bir dosya
daha yeni diye eski çelişkili kayıt dışlanmaz. Bu bir kaynak bulma görevidir;
kaynakları birleştirip nihai cevap üretme veya geçerli saati seçme görevi değil.

Hazırlama sırasında her niyet aşağıdaki sınırla **16 belgenin tüm gövdeleri**
üzerinden karşılaştırıldı. Bu tablo sorgu alıntılarının varlığından daha geniş
olan etiket kapsamı incelemesini görünür kılar. `queries.json` her ilgili
dosyadan birebir alıntıyı ve en yakın yanlış adayların ayrıntılı gerekçesini
verir. Ayrı bir katılımcı tarafından yapılmış kör etiketleme veya uzlaşma
ölçümü bu teslimde yoktur; etiketler PR denetiminde incelenebilir.

| Niyet / sorgular | Bütün ilgili dosyalar | Kapsam ve kalan dosyaların neden yetersiz olduğu |
| --- | --- | --- |
| I001 / Q001, Q002 | D001 | Gezgin'in veri deposu ve seçim gerekçesi yalnız burada. D002 aynı defterin yedeğidir; seçim gerekçesi vermez. D003 başka defterin dışa aktarımıdır. Kalan gövdeler bu seçimi ele almaz. |
| I002 / Q003, Q004 | D010 | Dokuma ses cihazının iade masası ve saati yalnız burada. D008 saha kayıt cihazının paketlenmesidir. D005 ödünç bilgisayardan söz eder; nesne/teslim bilgisi farklıdır. Diğerleri Dokuma iadesi değil. |
| I003 / Q005, Q006 | D003 | Harbor'ın JSON Lines kararı ve gözlem/satır düzeni yalnız burada. D004 Harbor yüklemesiyle ilgilidir, dışa aktarım biçimi söylemez. D008 dosya kopyalamayı anlatır. Kalan belgelerde bu biçim kararı yok. |
| I004 / Q007, Q008 | D013 | Orbit kurtarma ifadesinin mavi zarf ve ev masası konumu burada. D002 yedek diski, D008 saha ekipmanını saklar; kurtarma ifadesi değil. Başka gövdede Orbit saklama bilgisi yok. |
| I005 / Q009 | D008 | Gelgit kaydedicisinin yeşil Kestrel-C7 adaptörü ve J4 çekmecesi son bölümde. D010 farklı ses cihazının iadesi; D016 karton kutusu. Diğer belgeler bu aletin adaptörünü anmaz. Başlık/özet cevabı taşımıyor. |
| I006 / Q010 | D006, D007 | Aynı Kavşak oturumu için 10.00 ve 14.00 kayıtları. D007 ilk saati de anar; D006 yine bağımsız ilgili kaynaktır. Çelişki giderilmedi; ikisi de getirilmelidir. D010 iade saati, D005 farklı gösterim; diğerleri bu toplantıyı anlatmaz. |
| I007 / Q011 | Yok | Hiçbir belge Harbor ağ geçidi yönetici parolasını içermez. D004 açıkça saklamadığını söyler, D009 sınıf simülasyonudur; D012 başka yerel ağ olayıdır. D013'ün parola saklama yönergesi de Harbor parolasını vermez. |
| I008 / Q012 | Yok | D011 Cedar fişleri için süreyi söyler, onay tavanı ve para birimi vermez. D016 onaylı sipariş/tutar içermiyor; D010 farklı atölye ve tutar yok. Diğer gövdelerde Cedar harcama tavanı bulunmuyor. |
| I009 / Q013 | D005 | Fener/Beacon eşadlılığı ve filtre düğmesinin sonuç listesinden önce odaklanması aynı gövdede. Dayanak cümlesi İngilizce. D015 görüntü izinleri; başka belgede bu arayüz sırası yok. |
| I010 / Q014 | D016 | Kıyı/Shore eşadlılığı ile kartonların pencere altındaki kutuda saklanması burada. Dayanak Türkçe. D008'in saha kâğıtları başka nesne/ortam; diğer belgelerde Shore karton saklama bilgisi yok. |
| I011 / Q015 | D002 | Gezgin yedeğini ayın ilk yedeğinde açma ve asıl defterle karşılaştırma yönergesi. D001 yalnız yedek bilgisayar dışında olsun der; sıklık/kontrol vermez. D008 başka dosyaların kopyalarını kontrol eder; kalanlar bu yedeğe dair değil. |
| I012 / Q016 | D012 | Masa'da kablo ışığı yanarken uygulamayı yeniden açma ve adresin açılışta okunması. D004 başka HTTP yükleme arızası; D009 başka simülasyon. Diğer gövdelerde bu koşul yok. |
| I013 / Q017 | D004 | Harbor yüklemesinde keep-alive tekrarını kapatma ve aynı parti kimliğiyle tek tekrar. D009 aynı hata kodunu bilerek üreten sınıf alıştırması; gerçek çözüm değil. D012 kablo/çizim aracı; D003 dışa aktarım biçimi. Kalanlar bu olayı çözmüyor. |

I001–I004'ün iki dildeki soruları aynı niyet ve aynı kaynak kimlikleriyle
eşlenmiştir. Dil yönü sorgu diliyle değişir, ilgili kaynak listesi değişmez.
Çelişen notlar tek belgeye indirgenmedi; belgenin tüm içeriği ve kullanım
bağlamı dikkate alındı. Q011/Q012 için “cevap yok” yalnız 1.0.0 başlangıç
koleksiyonu kapsamındadır; sonraki eklemelerden sonra bu sonuç yeniden
incelenmeden doğru varsayılmamalıdır.

D014/D015 geliştirme sorgularının hiçbirine dayanak vermez. Kendi başlarına
anlamlı notlar olarak tutulurlar; ileride yeni niyetlerle kullanılmaları
ayrı veri/bölme işi kapsamındadır. Uzun D008'in diğer bölümleri de Q009'a
cevap diye topluca etiketlenmez: sonuç dosya düzeyindedir, ilgiyi kanıtlayan
yer ise yalnız son bölümdeki cümledir.
