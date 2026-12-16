# Teknik devir envanteri

**Tarih:** 7 Aralık 2026 · Bu kayıt araştırmadan ürüne geçiş içindir.
Yetkili kararlar [yol haritasında](YOL_HARITASI.md), uygulanacak arayüz
[ürün sözleşmesinde](../URUN_SOZLESMESI.md) bulunur.

## 1. Kaynak proje ve koruma sınırı

Kaynak depo `yigitbstnci/nlp-bellek-arama`; inceleme sırasındaki HEAD
`f3833ba0f0b112303967df929237cc398e6b0437`. Araştırma ve `damitilmis-proje/`
dosyalarının bir bölümü bu commit'e dahil olmayan yerel dosyalardır. Bu nedenle
yalnız commit kimliği devir içeriğini yeniden üretmeye yetmez; alınan dosyaların
SHA256 değerleri aktarım manifestinde ayrıca kaydedilecek. Eski dosyaların
üzerine yazılmayacak ve eski deneyler yeniden çalıştırılıp sonuçları değiştirilmeyecek.

## 2. Bileşen bazında inceleme

| Kaynak proje içindeki yol | Alınabilecek bilgi | Uyarlama / alınmayacak kısım |
|---|---|---|
| `arastirma/otonom-kosu-1/src/retrieval.py` | Dosya keşfi, Unicode kesitleri, hash, parçalama, indeks kalıcılığı ve değişmeyen vektörleri yeniden kullanma | Yol temelli kaynak kimliği sözleşmesiyle birleştir; ortak ürün şemasına uyarla; desteklenen paket haline getir. |
| `arastirma/otonom-kosu-1/tests/test_retrieval.py` | Güncelleme, kalıcılık, gerçek kesit ve sıralama senaryoları | Yeni ürün koduna bağlı kontroller yazılacak; eski testin geçmişte geçmesi ürün kabulü sayılmaz. |
| `arastirma/ortak-karsilastirma-1/encoder_adapter.py` | E5 sorgu/kaynak öneklerinin tek yerde eklenmesi, CPU/FP32 ve normalizasyon | Çok modelli deney, yerel mutlak yollar ve diğer modellerin backend'leri taşınmayacak. |
| `arastirma/ortak-karsilastirma-1/common_index.py` | Maksimum parça puanıyla dosya sıralama ve deterministik bağ çözümü | Deneye ait hedef dil/aday filtreleri ve model karşılaştırma kodu ürün varsayılanı olmayacak. |
| `arastirma/ortak-karsilastirma-1/analysis/model-registry.json` | E5-base revision ve dosya hash'leri | Yalnız ilgili model kaydı taşınabilir yapılandırmaya çıkarılacak. |
| `arastirma/otonom-kosu-1/data/` | Gerçek EN/TR kaynaklar, insan QA kökeni, sorgular ve makale aileleri | Yeni karışık arama etiketleri eski hedef dil etiketleriyle karıştırılmayacak. |
| `arastirma/ortak-karsilastirma-1/results/a-e5-base.json` | Geçmiş model seçimi kanıtı | Tarihsel 240/235 aday düzeni; yeni ürün sonucu veya platform kanıtı değildir. |
| `arastirma/ortak-karsilastirma-1/results/legacy-updates-e5-ce5.json` | Artımlı/taze indeks karşılaştırmasının senaryo dayanağı | Eski E5-small + CE5 sonucu; E5-base güncelleme kabulü değildir. |

`selected-config.json`, `verified_dense.py`, `cli_verified.py`, eski ret eşiği,
MiniLM önerili geçmiş devir raporu ve araştırma çalıştırıcıları ürün başlangıç
yapılandırması olarak alınmayacak. Model ağırlıkları/cache ve yerel `.codex/`
ve `.agents/` geçmişi yeni Git geçmişine eklenmeyecek.

## 3. E5-base teknik referansı

Referans kimliği `intfloat/multilingual-e5-base`, revision
`d128750597153bb5987e10b1c3493a34e5a4502a`.
Mevcut deney CPU/PyTorch FP32, 768 boyut, attention-mask mean pooling,
L2 normalizasyon ve 512 token üst sınırı kullanmıştır. Ham sorguya `query: `,
kaynak parçasına `passage: ` tam bir kez eklenir. Bu bilgiler teknik başlangıç
dayanağıdır; kurulabilir ürün ve ayar manifesti geliştirme sırasında doğrulanır.
Kaynak kaydında model lisansı `mit` olarak bulunur; model ediniminde ilgili
revision'ın lisans/atıf dosyaları da korunur. Makineye bağlı cache yolu taşınmaz.

Parça boyutu, örtüşme, skor toleransı, bağımlılık kilidi ve model edinme komutu
ilk ürün indeksinden önce sürümlü teknik kararla sabitlenecek. Mevcut ortak
deneydeki 60 sözcük / 12 örtüşme bir referanstır; körlemesine ürün kabul sonucu
olarak alınmaz. Adayları gizlemeyen zayıflık işareti yalnız geliştirme verisinde
belirlenir. Final sorguları ayar seçmek için kullanılmaz.

## 4. Veri ve lisans

XQuAD upstream commit'i `7d30520c717524000f0d9d2f9c10a069acd9d285`;
köken kaynakları `data/provenance.json`, `data/manifest.json`,
`data/raw/xquad/source-manifest.json` ve `data/corpus_license.txt` içindedir.
Kaynak paketinin CC-BY-SA-4.0 metni ve atıfları korunur; veri lisansı ürün
kodunun lisansı olarak sunulmaz. Kod için kullanıcı adına yeni lisans seçilmez.

7 Aralık devir incelemesinde veri manifestindeki **495 dosyanın hash'i** ve
**240 EN + 240 TR belge** doğrulandı. Bu bir veri bütünlüğü kontrolüdür.
Etiket üretimi `tools/prepare_evaluation.py` ile ayrı `evaluation/` dizinine
yapılır. Kaynak kimliği eşlemesi, girdi/çıktı hash'leri ve dönüştürme kuralı
orada kayıtlıdır; orijinal sorgu/etiket dosyaları değiştirilmez.

## 5. Henüz bulunmayan teslim kanıtları

Yeni E5-base ürün paketi, MCP araçları, küçük modelden bağımsız kaynak okuyucu,
ağır işçi yaşam döngüsü ve temiz ürün kurulumları bu devir incelemesinde mevcut
değildir. Mac M3 araştırma ölçümü ürünün Mac kabulü değildir. Windows x64 gerçek
ürün çalıştırması da gösterilmemiştir. Kabul matrisi bu nedenle başlangıçta
çalıştırılmamış durumdadır. Yeni ekibin kurulması bu durumları kendiliğinden değiştirmez.

Yeni repoya aktarımda bu envanter, ürün belgeleri, gereken veri ve kaynak kökeni
birlikte taşınacak. Her kopyanın kaynak yolu/hash'i kaydedilecek; yeni repo geçmişi
eski araştırma geçmişini içermeyecek. Agent tanımları yerelde kalacak.
