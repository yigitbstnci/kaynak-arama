# Kaynak Arama

**Kolay kurulum ve çoklu kaynak çıktısı:** [E03 sürümünün hızlı başlangıcını](https://github.com/yigitbstnci/kaynak-arama/blob/codex/decision-model-experiment/README.md) ve [ajan kurulum kılavuzunu](https://github.com/yigitbstnci/kaynak-arama/blob/codex/decision-model-experiment/AGENT_KURULUM.md) kullanın.

Bu `main` dalı kabul edilmiş 0.2.0 temel sürümünü korur.

Türkçe ve İngilizce yerel metin arşivlerinde ilgili kaynak dosyalarını bulan,
ajan ve LLM sağlayıcısından bağımsız yerel bir araçtır.

İlk sürüm E5-base/CPU, kalıcı indeks, kullanıcı tarafından başlatılan güncelleme,
CLI ve yerel MCP araçlarını kapsar. Kaynakları bulur; nihai cevabı kaynakları
okuyan LLM üretir. Mac ARM64 ve Windows x64 temiz kurulumları gerçek çalıştırmayla doğrulandı.

**Durum:** 0.2.0 için K01–K22 teknik kabulü bağımsız incelemeden geçti.
[134 davranış testi](artifacts/iteration-3/unit-tests.json), gerçek E5
[MCP/300 saniye işçi ömrü](docs/DOGRULAMA_MCP.md),
[temiz Mac/Windows kurulumları](docs/PLATFORM_DOGRULAMA.md),
[480 dosyada 60/60 Hit@5](docs/KALITE_SONUCLARI.md),
[maliyet araştırması](docs/MALIYET_SONUCLARI.md) ve
[gerçek ajan arama→okuma demosu](docs/AJAN_DEMOSU.md) kayıtlıdır.
XQuAD sonucu önceden görülmüş örnek arşivle sınırlıdır.

Başlamak için [kurulum/CLI](docs/KURULUM.md) ve [MCP](docs/MCP.md) rehberini;
kanıt ve sınırlar için [güncel sonuç tablosunu](docs/NIHAI_SONUCLAR.md) ve
[mimari açıklamasını](docs/MIMARI_VE_SINIRLAR.md) kullanın.
Son birleştirme ve inceleme kaydı [PR #14](https://github.com/yigitbstnci/kaynak-arama/pull/14) içindedir.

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
