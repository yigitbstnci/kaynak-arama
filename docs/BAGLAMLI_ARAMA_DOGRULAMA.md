# Bağlamlı arama doğrulaması — 0.4.0

Bu rapor, 0.4.0 sürümü `main` dalına alınmadan önce E03 `d384bc1` tabanında yapılan kontrolleri kapsar. Test edilen kodun commit kimliği `946a5d0dc7394f33f596643451e644f74e45d671`. Sürümün dalı artık `v0.4.0` adını taşıyor. Bu kayıt işlev, regresyon ve veri bütünlüğü içindir; kalite
benchmarkı, kalite A/B'si veya model/eşik seçimi yapılmadı.

## Yerel doğrulama

macOS Apple Silicon, Python 3.13.2, ayrı `.venv-e03` ve editable olmayan 0.4.0
paketi kullanıldı. Mevcut sabit E5 ve XLM-R QA dosyaları SHA/boyut kontrolüyle
yeniden kullanıldı; yeni model/ücretli API eklenmedi. Kaynak ve kurulu paket
dosyalarının SHA256 değerleri eşit doğrulandı. QA ve E5 model manifestleri,
model kodu ve eşikler E03 tabanıyla aynı kaldı.

| Kontrol | Sonuç |
|---|---|
| Tam unittest regresyonu | 231 test geçti |
| Başlık/paragraf, 60/12 örtüşme, BOM/CRLF/Unicode | Özgün alıntı/ofsetler ve bölüm bağlamı korundu |
| Başlık değişimi | İlgili vektör anahtarları değişti ve yeniden kodlandı |
| Yalnız tarih metadata'sı değişimi | Snapshot değişti; 0 parça yeniden kodlandı |
| Eski biçim 1 indeks | Otomatik değiştirilmedi; açık rebuild kontrolü geçti |
| Metadata-only belge | Gövde parçası üretilmedi; metadata ve raw okuma korundu |
| Tarihsel geçerlilik | 2026-12-12: eski active, plan future; 2027-01-01: eski superseded, yeni active; tarihsiz unknown |
| Dosya hash durumu | current/changed/missing geçerlilikten ayrı sınandı |
| Oturum bütçesi | Tek aramada bitirme, iki arama sınırı, eşzamanlı istek ve kesinti/hata sayımı geçti |
| Kanıt sınırı | Sahte alıntı/hash/varlık ve görülmemiş metin reddedildi; oturumlu modelsiz okuma desteklendi |
| Gerçek stdio MCP | Yedi araç keşfedildi; giriş/çıkış şemaları ve CLI eşitliği doğrulandı |
| Paket/rehber/veri | pip check, yerel belge bağlantıları, fixture/hash kontrolü ve git diff --check geçti |

İşlev komutları:

```sh
python -B -m unittest discover -s tests -v
python -B tools/check_handoff.py
python -B tools/onboarding_smoke.py --config .kaynak-arama/config.json --output YENI_KAYIT.json --timeout-seconds 600
python -B tools/context_integrity_smoke.py --config .kaynak-arama/config.json --output YENI_BUTUNLUK_KAYDI.json
```

Unittest komutu kurulu proje ortamında çalıştırılır; testlerin kaynak
checkout'ını kullanması için CI'deki gibi src, depo kökü ve tests PYTHONPATH'e
eklenir. Native smoke'lar PYTHONPATH olmadan kurulu paketi kontrol eder.
Mevcut çıktı dosyaları üzerine yazılmaz; yeni dosya adı gerekir.

## Windows ve Linux

[CI koşusu 48895567426](https://github.com/yigitbstnci/kaynak-arama/actions/runs/48895567426)
aynı uygulama commit'ini dört ortamda doğruladı:

| Ortam | Kurulum | Regresyon | Gerçek CLI/MCP ve bütünlük |
|---|---|---|---|
| Ubuntu / Python 3.12 | Geçti | 231 test geçti | Geçti |
| Ubuntu / Python 3.13 | Geçti | 231 test geçti | Geçti |
| Windows / Python 3.12 | Geçti | 231 test geçti | Geçti |
| Windows / Python 3.13 | Geçti | 231 test geçti | Geçti |

Her ortamda kurulmuş paket kullanıldı; iki sabit modelin dosyaları doğrulandı.
Tek aramada bitirme, hedefli ikinci sorgu/repeated_sources durması, yedi MCP
aracı, literal alıntılar, başlık cache yenilemesi, metadata-only vektör
yeniden kullanımı ve tarihsel durumlar kontrol edildi. Dört ZIP özgün SHA256
değerleriyle doğrulandı; dört tam iş logu ve toplam 20 CI dosyası yerelde
korundu. Bunlar dört örnek kaynak ve geçici sentetik bütünlük arşiviyle
sınırlı işlev kontrolleridir.

## Canlı host ve CLI akışı

Hazır smoke kararlarından ayrı olarak host LLM, CLI sonucunu okuduktan sonra
ara bilgi ve devam/durma kararlarını verdi. Mevcut dört açık demo kaynağı
kullanıldı; kişisel arşiv taranmadı.

- Chivas'ın uzaklaştırılması sonrası planlanan yıl ve gelecek takımın adı
  birlikte soruldu. İlk alıntı yılı 2018 olarak destekledi; takım adı eksikti.
  Host, alıntıda geçen `Los Angeles` ve eksik ilişkiyle
  `Los Angeles 2018 ikinci MLS takımının adı` sorgusunu kurdu. Aynı kaynaklar
  döndüğünde oturum 2 aramada `repeated_sources` ile durdu.
- İkinci sorgunun QA adayı `Chivas` olarak ayrıca korundu. Host bunu gelecek
  takımın adı saymadı; alıntıda uzaklaştırılan takımı anlattığını gördü.
  Son değerlendirme insufficient ve kısmi, kaynaklı cevap olarak kaydedildi.
  Farklı sorguların QA skorları karşılaştırılmadı.
- Ayrı soru, Chivas'ın hangi sezonun ardından uzaklaştırıldığıydı. Host
  alıntılardaki 2014 MLS sezonunu yeterli buldu ve 1 aramada `host_satisfied`
  ile bitirdi. Bitmiş iki aramalı oturumda üçüncü istek SESSION_FINISHED aldı.

Bu iki dar akış host entegrasyonunun çalıştığını gösterir. LLM'nin bütün
arşivlerde doğru bridge seçtiği, QA'nın semantik doğruluğu veya recall artışı
kanıtlanmış değildir. Bunlar kapsam dışındaki kalite değerlendirmesine aittir.

## Bağımsız inceleme

Yazardan ayrı, salt okunur inceleme ve küçük saf fonksiyon kontrolleri yapıldı.
Bulunan ve düzeltilen altı konu: C/C++ noktalamasının varlık/tekrar kimliğinde
korunması; kod fence kapanışı; boş Markdown başlığı; sorguların QA/dosya
durumlarının ayrı observations içinde tutulması; ilk çağrı kesilirse oturum ID
keşfi; yalnız metadata içeren belgede gövde sınırı. Düzeltmeler yeniden
incelendi ve regresyonları geçti. İnceleyen yeni model veya kalite deneyi
çalıştırmadı.

## Koruma ve kayıtlar

Dört eski dalın commit kimlikleri aynı, dört checkout temiz kaldı. Koruma
manifestindeki 541 rapor/belge, 484 kalıcı korpus dosyası ve 28 giriş bağlantısı
doğrulandı. Eski deneyler, raporlar ve ham kayıtlar değiştirilmedi. Kaynak
dosyalarını uygulama değiştirmedi; bütünlük testinin kasıtlı değişiklikleri
yalnız kendi geçici sentetik arşivi içindeydi.

Yeni yerel ham kayıtlar `.kaynak-arama/validation/` ve
`search-sessions/sessions.sqlite3` içinde korunur; sorgu/yol/alıntı içerdiğinden
otomatik Git'e gönderilmez. Ara test başarısızlıkları dahil yerel loglar
`validation/local-regression/` altında hash manifestiyle saklandı.
Taşınabilir özet [validation-summary.json](../artifacts/context-retrieval/validation-summary.json)
içindedir. Kullanım ve geçiş için [akış kılavuzu](BAGLAMLI_ARAMA.md).
