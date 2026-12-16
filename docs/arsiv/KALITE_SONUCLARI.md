# P05 — Kalite sonuçları

8 Aralık 2026'da dondurulmuş ayarlarla yapılan karışık final koşusunda,
**60 farklı cevaplanabilir sorgunun 60'ında** ilk beş farklı dosya içinde
bilinen geçerli kaynak bulundu: **Hit@5 = %100**. Önceden tanımlanmış
**en az 54/60** kalite kapısı geçildi. Bu sonuç, aşağıdaki XQuAD paneline
aittir; bütün ürün teslim kapılarının tamamlandığı anlamına gelmez.

## Ölçülen ürün ve yöntem

Ürün sürümü **0.2.0**, model `intfloat/multilingual-e5-base`, revision
`d128750597153bb5987e10b1c3493a34e5a4502a`dır. CPU/FP32, 60 sözcük parça,
12 sözcük örtüşme ve 600 Unicode karakter kesit ayarları kullanıldı. Dosya
puanı en yüksek parça puanıdır. Karışık aramada hedef dil filtresi olmadan
**240 İngilizce + 240 Türkçe kaynak** birlikte arandı.

Koşular Mac ARM64 üzerinde Python 3.13.0 ile çalıştı. Model dosyaları,
runtime kaynakları ve gerçekten import edilen modüller, bağımlılık sürümleri,
veri/etiket dosyaları, kaynak vektörleri ve ayarlar
[dondurma kaydına](../../artifacts/quality-export/freeze-20261208.json) bağlıdır.
Yöntem [kalite protokolünde](../KALITE_PROTOKOLU.md), kabul hesabı
[K16 ölçütünde](KABUL_VE_TESLIM.md) tanımlıdır.

Ham freeze'in `product_commit` değeri
`20d6b735743afcca41394a6f029dd3d5a1264fc5`tir; bu, PR #11 başıdır.
Koordinatörün doğruladığı entegrasyon eşlemesi, `main` üzerindeki P06 squash
commit'i **`66b91ca`** ile aynı runtime paket dosyası hash'lerini gösterir.
Ham commit kaydı bu sonraki Git kimliğiyle değiştirilmedi. Kalite koşuları
arasında runtime, değerlendirme aracı, protokol veya retrieval ayarı
değiştirilmedi; final sonucuna göre eşik seçilmedi.

## Geliştirme ve seçim

Yalnız geliştirme bölümünün **40 cevaplanabilir + 40 kontrollü çıkarma**
sorgusunda, ilk dosya puanına göre balanced accuracy en yüksek olacak eşik
seçildi. Eşitlikte daha yüksek eşik kullanıldı:

- `weak_threshold = 0.8099063634872437`
- Pozitif sınıfta `candidate`: **37/40**; kontrollü çıkarmada `weak`: **37/40**.
- `balanced accuracy = (37/40 + 37/40) / 2 = 0.925`.

Eşik yalnız durum işaretidir: her sonuç için `score >= t` → `candidate`,
`score < t` → `weak`. Adaylar korunur; bu puan doğruluk olasılığı değildir.
Seçim ve final bölümleri eşik seçimine katılmadı.

| Panel | Cevaplanabilir sorgu | Hit@5 isabeti | Aynı dil isabeti | Diğer dil isabeti |
|---|---:|---:|---:|---:|
| Geliştirme / karışık | 40 | 40/40 | — | — |
| Seçim / karışık | 40 | 40/40 | 40/40 | 28/40 |
| Final / karışık | 60 | **60/60** | **60/60** | **39/60** |

Geliştirme [ham satırları](../../artifacts/quality-export/dev-20261208/rows.jsonl)
ve [kalibrasyon kaydı](../../artifacts/quality-export/dev-20261208/calibration.json),
seçim [özeti](../../artifacts/quality-export/selection-mixed-20261208/summary.json)
ve [ham satırları](../../artifacts/quality-export/selection-mixed-20261208/rows.jsonl)
ayrı tutulur. Seçimde ilk sıradaki pozitiflerin 2/40'ı `weak` işaretlendi;
kontrollü çıkarma sorgularının 38/40'ı `weak`, 2/40'ı `candidate` oldu.

## Karışık final ve zayıflık işareti

Finalin 30 İngilizce ve 30 Türkçe sorgusu birer kez sayıldı. Aynı sorgunun
geçerli iki çeviri kaynağının da bulunması ikinci isabet eklemez. İlk beşte
diğer dilde bilinen pozitif bulunan sorgular İngilizce sorgularda **22/30**,
Türkçe sorgularda **17/30**, toplam **39/60** oldu. Aynı dil ve diğer dil
kırılımları örtüşür; genel kalite paydası 60'tır.

İlk sıradaki pozitif sonuçların **5/60'ı `weak`** olmasına rağmen adaylar
gizlenmedi ve bu sorgular da Hit@5 isabeti sağladı. Ayrı çalıştırılan
**60 kontrollü makale çıkarma** sorgusunda ilk sonuç **52 kez `weak`, 8 kez
`candidate`** oldu. Bu kontrolde ilgili makalenin iki dildeki bütün dosyaları
indeksleme öncesinde çıkarıldı. Kontrollü çıkarma sorguları 60 sorguluk kalite
paydasına katılmadı; bu kontrol doğal cevapsızlığın kesin saptanması değildir.

Kanıt: final [özeti](../../artifacts/quality-export/final-mixed-20261208/summary.json)
ve [60 pozitif + 60 kontrollü çıkarma ham satırı](../../artifacts/quality-export/final-mixed-20261208/rows.jsonl).

## Ayrı tarihsel regresyon

Tarihsel panel, yeni ürünün aynı E5 temsili ve skorer'i ile yeniden
çalıştırıldı. Pozitif sorguda yalnız hedef dilin **240 dosyası**, kontrollü
çıkarmada ilgili makalenin beş dosyası çıkarılmış **235 dosya** indekslendi.
Bu uygunluk arama öncesinde uygulandı. Her yönde 30 pozitif ve 30 kontrollü
çıkarma sorgusu bulunur.

| Sorgu → hedef kaynak dili | Pozitif Hit@5 | Pozitif top1 `weak` | Kontrollü çıkarma top1 `weak` |
|---|---:|---:|---:|
| EN → EN | 30/30 | 2/30 | 29/30 |
| EN → TR | 30/30 | **23/30** | 30/30 |
| TR → EN | 30/30 | **22/30** | 30/30 |
| TR → TR | 30/30 | 3/30 | 23/30 |
| Toplam | **120/120** | **50/120** | **112/120** |

Bu panelin **120 pozitif + 120 kontrollü çıkarma** kaydı, karışık panelin
60 farklı sorguluk kabul hesabından ayrıdır. Eski iki hedef dil kaydı burada
ayrı yönler olarak korunur; tarihsel 120 pozitif, karışık paydaya eklenmez.

Zayıflık işaretinin önemli sınırı bu panelde görülür: karışık geliştirmede
seçilip sabitlenen eşik, diller arası pozitiflerin **45/60'ını** `weak`
işaretledi; bu sorguların tamamında bilinen geçerli kaynak ilk beşteydi.
Eşik, hedef dil ile sınırlandırılmış diller arası erişimde genel bir ilgililik
veya doğruluk sınırı olarak yorumlanamaz. Tarihsel panelde `weak` işaretlenen
50 pozitif sorgunun adayları da korundu; gözlemden sonra eşik yeniden seçilmedi.

Tarihsel [özet](../../artifacts/quality-export/final-historical-20261208/summary.json)
ve [ham satırlar](../../artifacts/quality-export/final-historical-20261208/rows.jsonl)
yeni koşunun kanıtıdır. Koordinatörün
[bağımsız tarihsel denetimi](../../artifacts/quality-preparation/historical-audit.json)
240 satırı, 1.200 sonuç kanıtını ve 32 gerçek SQLite görünüm kataloğunu
inceleyerek `passed` kaydetti. Denetim yeni çıkarım çalıştırmadı.

## Yayın kopyaları, hash'ler ve yeniden üretim

Bu rapordaki `artifacts/quality-export/` bağlantıları özel kök yolları
etiketlenmiş taşınabilir JSON/JSONL kopyalarıdır. Yayın kopyaları
**operasyonel freeze olarak kullanılamaz**. Ham kayıtların içindeki dosya
hash referansları ham operasyonel baytlara ait anlamlarını korur; bu alanlar
yayın dosyalarının hash'leriyle değiştirilmez.

[İhracat kataloğu](../../artifacts/quality-export/export-catalog.json), her dosyanın
mantıksal ham göreli yolunu ve SHA256'sını yayın göreli yolu ve SHA256'sına
eşler. Yol etiketlemesi dosya baytlarını değiştirebilir; ham ve yayın hash'leri
ayrı kimliklerdir. İhracat aracının hash'i de katalogda kaydedilir.

Tam ham dosyalar, çalışma indeksleri ve vektörler yerel `artifacts/quality/`
altında değişmeden korunur; bu operasyonel ağaç Git yayınına alınmaz. Yeniden
üretim, protokoldeki `calibrate → freeze → evaluate` sırasıyla yeni operasyonel
çıktılar ve yeni freeze oluşturur. Yayın biçiminin sınırları
[ihracat açıklamasında](../../artifacts/quality-export/README.md) bulunur.

## Sonucun geçerlilik sınırı

XQuAD sorguları ve önceki sonuçları daha önce görülmüştür. Bu çalışma yeni
bağımsız veya kör doğrulama değildir. Veri, gerçek kişisel arşiv yerine
kamuya açık QA paragraflarıdır; sonuç kişisel arşiv başarısına genellenmez.
EN/TR çeviriler aynı soru ailelerini paylaşır. Etiketler bilinen pozitifleri
gösterir; diğer kaynakların eksiksiz insan ilgililik değerlendirmesi yoktur.
Kalite sonucu, platform kurulumu, maliyet veya nihai teslimin diğer kabul
kapıları için ayrıca gereken kanıtların yerine geçmez.
