# Çalıştırılmış ürün kanıtları

Her kayıt kendi ürün/sürüm/ortam ve ham hash kimliğini korur. Kanıtın varlığı
tek başına bütün ürünü kabul ettirmez; [güncel sonuç matrisi](../docs/NIHAI_SONUCLAR.md)
ve aynı PR'daki bağımsız inceleme esas alınır.

| Dizin | Gerçek kapsam |
|---|---|
| `iteration-1/` | İlk CLI dilimi; 52 test ve 6 gerçek E5 işlem, tarihsel 0.1.0. |
| `iteration-2/` | MCP/worker; gerçek E5 stdio, 300 saniye idle ve yeniden yükleme. |
| `platform/mac-arm64/`, `platform/windows-x64/` | Gerçek 0.2.0 wheel temiz kurulumları; 114'er kontrol. |
| `quality-export/` | Seen XQuAD dev/seçim/final/tarihsel koşularının portable 520 satırlık ham sonuçları ve katalog. |
| `quality-preparation/` | Kalite test kaydı ve tarihsel 240 satır/1.200 sonuç/32 görünüm bağımsız denetimi. |
| `cost-export/` | Gerçek 48/240/480 dosya maliyet ölçümü, freeze ve 108 etiketli kestirim; 26 dosyalık katalog. |
| `iteration-3/` | 134 test/handoff kaydı ve araç yazarından bağımsız maliyet/SQL/portable denetimi. |
| `agent-demo/` | GPT-6.1 Sol/high native ajan olayları ve gerçek MCP arama→okuma protokolü; dört açık XQuAD belgesi. |
| `delivery/` | Son paket kontrolü ve sürüm/hash bağları; bağımsız nihai kabulden ayrıdır. |
| [`verification/`](verification/README.md) | E04, 0.4.0 sonrası yanıt seçimi karşılaştırması. 60 cevaplanabilir soru, aynı soruların kaynak çıkarma kontrolü ve 24 iki parçalı yapay soru. |

Kalite/maliyet/demo portable dosyaları okuma kopyalarıdır. Metadata makine
yolları yer tutucuya çevrilir; iç hash referansları özgün ham dosyaları
tanımlamaya devam eder. Her katalog ham/yayın SHA ve bayt değerlerini eşler.
İndeks DB/WAL/SHM, model ağırlığı, corpus çalışma kopyaları, auth ve özel
agent/harness ayarları yayımlanmaz. Yeniden üretim yeni operasyonel kayıt
oluşturur; portable freeze yürütme girdisi diye kullanılmaz.
