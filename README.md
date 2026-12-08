# Kaynak Arama

Türkçe ve İngilizce yerel metin arşivlerinde ilgili kaynak dosyalarını bulan,
ajan ve LLM sağlayıcısından bağımsız yerel bir araçtır.

İlk sürüm E5-base/CPU, kalıcı indeks, kullanıcı tarafından başlatılan güncelleme,
CLI ve yerel MCP araçlarını kapsar. Kaynakları bulur; nihai cevabı kaynakları
okuyan LLM üretir. Mac ARM64 ve Windows x64 temiz kurulumları gerçek çalıştırmayla doğrulandı.

**Durum:** İlk CLI dilimi geliştirildi; bağımsız test ve gerçek E5-base smoke
kayıtları [doğrulama belgesinde](docs/DOGRULAMA_ITERASYON_1.md). İndeks oluşturma,
güncelleme, arama ve modelsiz kaynak okuma için [kurulum rehberini](docs/KURULUM.md)
izle. 0.2.0 [MCP adaptörü ve işçi ömrü](docs/MCP.md), gerçek istemci ve 300 saniyelik
E5 koşusuyla [doğrulandı](docs/DOGRULAMA_MCP.md).
[Kalite koşusu](docs/KALITE_SONUCLARI.md) 480 dosyada 60/60 Hit@5 ile geçti;
[temiz Mac/Windows kurulumları](docs/PLATFORM_DOGRULAMA.md) doğrulandı.
[Maliyet araştırması](docs/MALIYET_SONUCLARI.md) tamamlandı;
[gerçek ajan](docs/AJAN_DEMOSU.md) MCP ile arayıp kaynağı okudu.
**Nihai kabul açık:** teslim adayının bağımsız son incelemesi ajan kullanım
kotası nedeniyle tamamlanamadı. [K01–K22 güncel sonuç tablosu](docs/NIHAI_SONUCLAR.md)
ve [mimari/sınırlar](docs/MIMARI_VE_SINIRLAR.md) üzerinden ilerleyin.

Proje bağlamı için [devir dosyalarını](docs/README.md), çalışma kuralları için
[AGENTS.md](AGENTS.md) dosyasını oku.

[GitHub deposu](https://github.com/yigitbstnci/kaynak-arama) ·
[Görevler ve bağımlılıklar](docs/IS_LISTESI.md) ·
[Agile çalışma yöntemi](docs/CALISMA_YONTEMI.md).

| Dizin | İçerik |
|---|---|
| `docs/` | Yetkili yol haritası, kapsam, sözleşme ve kabul/teslim koşulları. |
| `schemas/` | `search_sources` ve `read_source` ortak JSON şemaları. |
| `evaluation/` | Deterministik karışık-arşiv etiketleri; ürün kabul sonucu değildir. |
| `fixtures/xquad/` | Gerekli kaynak veri, köken ve CC-BY-SA-4.0 atıf/lisans kayıtları. |
| `tools/` | Model/veri hazırlama, doğrulama, kalite ve maliyet ölçüm/export araçları. |
| `src/` | Ortak arama çekirdeği, CLI, MCP ve model işçisi. |
| `tests/` | Çekirdek, CLI ve bağımsız davranış kontrolleri. |
| `artifacts/` | Çalıştırılmış doğrulamalara ait küçük kanıt kayıtları. |
| `provenance/` | Eski projeden gelen dosyaların hash'leri ve taşınabilir E5-base referansı. |

Model ağırlıkları bu depoya dahil edilmez. Kaynak veri lisansı ürün koduna
otomatik uygulanmaz; kullanıcı adına yeni kod lisansı seçilmemiştir.
