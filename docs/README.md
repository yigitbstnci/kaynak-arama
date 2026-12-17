# Kaynak Arama belgeleri

Bu dizin **Kaynak Arama 0.4.0** için güncel kullanım, mimari, değerlendirme ve optimizasyon belgelerini içerir. Önceki sürümlere (0.2.0 / 0.3.0) ait plan, devir ve iterasyon kayıtları [`arsiv/`](arsiv/) altında tutulur.

## Başlangıç ve kullanım (0.4.0)

- [Hızlı başlangıç ve ilk arama](../README.md)
- [Proje raporu](PROJE.md) — yöntem, deneyler ve sınırlar
- [Kurulum ve CLI referansı](KURULUM.md) — standart kurulum, geliştirici wheel kurulumu ve çekirdek CLI
- [Arşivle çalışma ve tarih bilgisi](KULLANIM.md) — günlük kullanım, metadata ve temel sorun giderme
- [Kurulum sorun giderme](KOLAY_KURULUM.md) — çevrimdışı/özel kurulum ve tanı komutları
- [MCP bağlantı kılavuzu](../AGENT_KURULUM.md) ve [yerel stdio MCP ayrıntıları](MCP.md)
- [Preserve çift dilli araması](PRESERVE.md) — Türkçe sorguda İngilizce yedek arama ve ret koruması

## Mimari, doğrulama ve 0.4.0 raporları

- [Mimari ve sınırlar](MIMARI_VE_SINIRLAR.md)
- [Bağlamlı arama tasarımı](BAGLAMLI_ARAMA.md) ve [doğrulama sonuçları](BAGLAMLI_ARAMA_DOGRULAMA.md)
- [Arama optimizasyonu (13 Aralık 2026)](ARAMA_OPTIMIZASYONU.md) — 40 geliştirme sorusunda sıcak arama iyileştirmesi
- [Ek değerlendirme raporu (16 Aralık 2026)](EK_DEGERLENDIRME.md) — yön bazlı kalite analizi, `gelistirme-v1` ve 5.480 dosyalık ölçek deneyi
- [`read_source` katalog önbelleği ve `-shm` düzeltmesi (16 Aralık 2026)](READ_SOURCE_ONBELLEK.md) — 5.480 dosyalık ölçekte önbellekli okuma ve arama düzeltmesi
- [Senaryo B optimizasyon raporu (17 Aralık 2026)](SENARYO_B_OPTIMIZASYON.md) — MCP/oturum önbellekleri, dinamik QA padding, fark bazlı güncelleme ve `spawn` tabanlı E03 işçi bellek iadesi
- [Sürümler ve deney geçmişi](SURUMLER_VE_GECMIS.md)

## Çekirdek sözleşme, protokoller ve veri kaynakları

- [Ürün ve araç sözleşmesi (v1.0)](URUN_SOZLESMESI.md) — çekirdek CLI/MCP arayüzü, kaynak kimliği ve hata kodları
- [JSON şemaları](../schemas/README.md) ve [etiket paketi](../evaluation/README.md)
- [Kalite ölçüm protokolü](KALITE_PROTOKOLU.md) ve [maliyet ölçüm protokolü](MALIYET_PROTOKOLU.md) — değerlendirme ve maliyet araçlarının referans protokolleri
- [0.2.0 nihai sonuç matrisi](NIHAI_SONUCLAR.md) ve [kanıt dizini](../artifacts/README.md)
- [XQuAD CC-BY-SA 4.0 lisansı](CC-BY-SA-4.0.txt)

## Tarihsel kayıtlar (`arsiv/`)

İlk sürüm (0.2.0) hazırlık, devir, mimari karar ve kabul kayıtları ile 0.3.0 kurulum doğrulaması [arsiv/](arsiv/) altındadır:

- **Plan ve devir:** [Yol haritası](arsiv/YOL_HARITASI.md), [Kapsam](arsiv/KAPSAM.md), [Kabul ve teslim](arsiv/KABUL_VE_TESLIM.md), [Teknik devir](arsiv/TEKNIK_DEVIR.md), [Nihai model tablosu](arsiv/NIHAI_MODEL_TABLOSU.md)
- **Hazırlık ve süreç:** [Giriş durumu](arsiv/GIRIS_DURUMU.md), [Hazırlık doğrulaması](arsiv/HAZIRLIK_DOGRULAMA.md), [Ekip hedefi](arsiv/EKIP_HEDEFI.md), [İş listesi](arsiv/IS_LISTESI.md), [Çalışma yöntemi](arsiv/CALISMA_YONTEMI.md)
- **Mimari kararlar:** [ADR 001 (çekirdek)](arsiv/ADR_001_CEKIRDEK.md), [ADR 002 (işçi)](arsiv/ADR_002_ISCI.md)
- **0.2.0 / 0.3.0 doğrulama raporları:** [İterasyon 1 doğrulama](arsiv/DOGRULAMA_ITERASYON_1.md), [İterasyon 1 inceleme](arsiv/INCELEME_ITERASYON_1.md), [MCP doğrulama](arsiv/DOGRULAMA_MCP.md), [Kalite sonuçları](arsiv/KALITE_SONUCLARI.md), [Maliyet sonuçları](arsiv/MALIYET_SONUCLARI.md), [Platform doğrulama](arsiv/PLATFORM_DOGRULAMA.md), [Ajan demosu](arsiv/AJAN_DEMOSU.md), [0.3.0 taşınabilir kurulum doğrulaması](arsiv/TASINABILIR_KURULUM_DOGRULAMA.md)
