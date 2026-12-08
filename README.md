# Kaynak Arama

Türkçe ve İngilizce yerel metin arşivlerinde ilgili kaynak dosyalarını bulan,
ajan ve LLM sağlayıcısından bağımsız bir araç geliştiriliyor.

İlk sürüm E5-base/CPU, kalıcı indeks, kullanıcı tarafından başlatılan güncelleme,
CLI ve yerel MCP araçlarını kapsar. Kaynakları bulur; nihai cevabı kaynakları
okuyan LLM üretir. Mac ARM64 ve Windows x64 desteği gerçek çalıştırmayla doğrulanacak.

**Durum:** İlk CLI dilimi geliştirildi; bağımsız test ve gerçek E5-base smoke
kayıtları [doğrulama belgesinde](docs/DOGRULAMA_ITERASYON_1.md). İndeks oluşturma,
güncelleme, arama ve modelsiz kaynak okuma için [kurulum rehberini](docs/KURULUM.md)
izle. 0.2.0 [MCP adaptörü ve işçi ömrü](docs/MCP.md), gerçek istemci ve 300 saniyelik
E5 koşusuyla [doğrulandı](docs/DOGRULAMA_MCP.md).
[Kalite koşusu](docs/KALITE_SONUCLARI.md) 480 dosyada 60/60 Hit@5 ile geçti;
[temiz Mac/Windows kurulumları](docs/PLATFORM_DOGRULAMA.md) doğrulandı.
Maliyet araştırması ve gerçek ajan demosu dahil nihai teslim henüz tamamlanmadı.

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
| `tools/` | Veri/etiket hazırlama araçları. |
| `src/` | Ortak arama çekirdeği ve CLI. |
| `tests/` | Çekirdek, CLI ve bağımsız davranış kontrolleri. |
| `artifacts/` | Çalıştırılmış doğrulamalara ait küçük kanıt kayıtları. |
| `provenance/` | Eski projeden gelen dosyaların hash'leri ve taşınabilir E5-base referansı. |

Model ağırlıkları bu depoya dahil edilmez. Kaynak veri lisansı ürün koduna
otomatik uygulanmaz; kullanıcı adına yeni kod lisansı seçilmemiştir.
