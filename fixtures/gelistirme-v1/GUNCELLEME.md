# Başlangıç koleksiyonu ve güncelleme denemeleri

Başlangıç **1.0.0**, manifestteki 16 belge/yoldan oluşur. `scenarios/steps.json`
aynı `collection_id`, `base_version` ve başlangıçtaki **tam** kimlik → yol +
SHA-256 eşlemesini (`base_documents`) taşır. `steps` listesi sıralıdır;
bağımsız senaryolar gibi tekrar başlangıca uygulanmamalıdır. Her adımın
`expected` alanı o adımdan sonraki bütün aktif dosyaları, yolları ve bayt
özetlerini bildirir. Listelenmeyen belge artık aktif değildir. Dizinler
kaynak sayılmaz; boş kalan alt dizinler dosya beklentisini değiştirmez.

Bunlar gelecekteki güncelleme işlevini sınamak için **veri durumlarıdır**.
Bu teslim bir indeksleyici çalıştırmaz; indeksin süre/okuma/yazma maliyetini
veya sorgu sırasını ölçtüğünü iddia etmez. İndeks güncellendikten sonra
aktif sonuç kimliklerinin mevcut yollara çözülmesi beklenir; doğru dosyanın
sırası ve eşik davranışı ilgili deney/uygulama işinde ölçülecektir.

## Adımlar ve beklenen durum

| Adım | İşlem ve kaynak | Beklenen kimlik/yol durumu |
| --- | --- | --- |
| S00 | `corpus/` başlangıç kopyası | D001–D016; 16 dosya. Manifestteki bütün yollar ve özetler aynı. |
| S01 | `fixtures/add-sogut.md` → `tr/sogut-kapanis.md` | Yeni D017; 17 dosya. Yeni belgenin dil/kaynak/kullanım kaydı S01 `document` alanında. Eski 16 kaydın baytı ve yolu aynı. |
| S02 | `fixtures/yedek-body.txt` → `tr/yedek-isletimi.txt` | D002 aynı kimlik/yol; yalnız gövde değişir. Cuma 18.00 yerine perşembe 17.30. Metaveri birebir aynı; genel özet hâlâ doğru. 17 dosya. |
| S03 | `fixtures/upload-metadata.txt` → `en/upload-reset.txt` | D004 aynı kimlik/yol; yalnız özet alanı değişir, gövde birebir aynı. Yeni özet gövdede zaten olan neden/tekrar adımını anlatır. 17 dosya. |
| S04 | `en/reset-classroom.txt` dosyasını kaldır | D009 aktif kimlik/yol listesinde yok. Eski yoldan kaynak getirilemez; kimlik yeniden verilmez. 16 dosya. |
| S05 | `tr/dokuma-atolye-iade.md` → `tr/atolye/dokuma-cihaz-iade.md` | D010 aynı kimlik ve bayt; yalnız yol değişir. Eski yol yok, yeni yol var. 16 dosya. |

Her adımda tabloda anılmayan aktif kayıtların yolu/baytı önceki adımla
aynıdır. Tam eşlemeler JSON'da bulunduğundan dosya durumunu baştan kurmak
ve beklenen özetle karşılaştırmak mümkündür. D017 yalnız güncelleme
fikstürüdür; başlangıç geliştirme sorgularına veya manifestine eklenmez.

## Geçici kopyada elle uygulama

Depo kökünde başla. Aşağıdaki değişken sadece deneme dizinini tutar:

```sh
veri_deneme=$(mktemp -d)
cp -R veri/gelistirme-v1/corpus "$veri_deneme/corpus"
cp veri/gelistirme-v1/scenarios/fixtures/add-sogut.md "$veri_deneme/corpus/tr/sogut-kapanis.md"
cp veri/gelistirme-v1/scenarios/fixtures/yedek-body.txt "$veri_deneme/corpus/tr/yedek-isletimi.txt"
cp veri/gelistirme-v1/scenarios/fixtures/upload-metadata.txt "$veri_deneme/corpus/en/upload-reset.txt"
rm "$veri_deneme/corpus/en/reset-classroom.txt"
mkdir -p "$veri_deneme/corpus/tr/atolye"
mv "$veri_deneme/corpus/tr/dokuma-atolye-iade.md" "$veri_deneme/corpus/tr/atolye/dokuma-cihaz-iade.md"
```

Her satırdan sonra o adımın `expected` eşlemesi esas alınır. Başlangıç
manifesti bu kopyanın son durumunu temsil etmez; karşılaştırırken son adımın
beklentisini kullan. Aynı adımları yeniden denemek için yeni başlangıç
kopyası oluştur. Gerçek `corpus/` üzerinde uygulama yapma.

Otomatik veri doğrulaması bu sıralı işlemleri kendi geçici kopyasında
uygular, her adımda dosya varlığı/yokluğu, kimlik/yol eşlemesi, meta/gövde
ayrımı ve tüm dosya özetlerini kontrol eder; geçici kopyayı kapatır.

```sh
python3 veri/gelistirme-v1/validate.py
```

## Sorgu kimliklerinin yeni yollara çözümü

Güncelleme adımları mevcut ilgililik etiketlerini değiştirmek amacıyla
hazırlanmadı. Q003/Q004'ün ilgili kimliği D010 kalır; S05 sonrasında
beklenen kaynak yolu `tr/atolye/dokuma-cihaz-iade.md` olur. Q015'in D002
yedek açma kontrolü ve sıklığı cümlesi değişmez; sadece ayrı yedek alma
zamanı değişmiştir. Q017'nin D004 gövde dayanağı S03'te korunur.

D009 hiçbir sorgunun ilgili kaynak listesinde değildir; silinmesi Q017'nin
D004 etiketini etkilemez. Q011'in yakın yanlış aday açıklamasındaki D009,
başlangıç durumunun açıklamasıdır; silme sonrası aktif aday sayılmaz.
Diğer sorguların ilgili kimlik/yol eşlemesi değişmez. Bu açıklama sorguların
nihai sıralamasının değişmeyeceği iddiası değildir; koleksiyon/metaveri
farkı puanları ve sıralamayı etkileyebilir.
