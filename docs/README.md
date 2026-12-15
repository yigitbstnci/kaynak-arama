# Kaynak Arama belgeleri

**Sürüm 0.4.0** için [kurulum ve ilk arama](../README.md), [proje raporu](PROJE.md), [kullanım](KULLANIM.md) ve [MCP bağlantısı](../AGENT_KURULUM.md) ile başlayabilirsiniz. [Teknik ayrıntılar](BAGLAMLI_ARAMA.md) ve [doğrulama sonuçları](BAGLAMLI_ARAMA_DOGRULAMA.md) ayrı belgelerde yer alıyor.

0.4.0 sonrasında yerelde uygulanan değişiklikler ve aynı 40 sorudaki ölçümler
[arama optimizasyonu raporunda](ARAMA_OPTIMIZASYONU.md) yer alıyor.

[Preserve araması](PRESERVE.md), E05 bulgularını ürün kullanımına taşır.

## İlk sürümün planları ve çalışma kayıtları

Bu dizin araştırmadan kurulabilir kaynak arama ürününe geçişin yetkili planını
ve devir belgelerini tutar. Belgelerin hazır olması, ürünün uygulanmış veya
kabul edilmiş olduğu anlamına gelmez.

| Okuma sırası | Dosya | Kullanım |
|---|---|---|
| 1 | [Yol haritası](YOL_HARITASI.md) | Onaylı ürün kararları, uygulama sırası ve belge önceliği. |
| 2 | [Kapsam](KAPSAM.md) | Teslim edilecek ürün ve sorumluluk sınırları. |
| 3 | [Ürün sözleşmesi](URUN_SOZLESMESI.md) | Ortak çekirdek, kaynak kimliği, araç çıktısı ve hata davranışları. |
| 4 | [Kabul ve teslim](KABUL_VE_TESLIM.md) | Gereksinim bazında senaryo, kanıt ve tamamlanma kapıları. |
| 5 | [Teknik devir](TEKNIK_DEVIR.md) | Yeniden kullanım adayları, veri/model kökeni ve taşınmayacak parçalar. |
| 6 | [Etiket paketi](../evaluation/README.md) | Karışık arşiv sorguları, kaynak eşlemesi ve dondurma manifesti. |
| 7 | [JSON şemaları](../schemas/README.md) | CLI ve MCP için makineyle doğrulanabilir alanlar. |
| 8 | [Giriş durumu](GIRIS_DURUMU.md) | Kullanıcının altı giriş maddesinin somut çıktıları. |
| 9 | [Ekibin hedef metni](EKIP_HEDEFI.md) | Yeniden kullanılabilir koordinatör görevi ve ilk iterasyon sınırı. |

Geliştirilen CLI için [kurulum ve kullanım](KURULUM.md), çekirdek kararları için
[ADR 001](ADR_001_CEKIRDEK.md), ilk dilimin kanıt ve sınırları için
[bağımsız doğrulama kaydı](DOGRULAMA_ITERASYON_1.md) okunur.
MCP bağlantısı için [stdio kullanım rehberi](MCP.md) ve model işçisinin
tasarımı için [ADR 002](ADR_002_ISCI.md) kullanılır.
Kalitenin önceden tanımlanmış yöntemi [protokolde](KALITE_PROTOKOLU.md),
gerçek sonuçlar ve geçerlilik sınırları [kalite raporunda](KALITE_SONUCLARI.md)
bulunur.

[Nihai model tablosu](NIHAI_MODEL_TABLOSU.md) model kararının tarihsel ölçüm
özetidir. Yeni kabul koşusu onun yerine yazılmayacak. İlk ürün; E5-base/CPU,
Mac ARM64 + Windows x64, MCP + CLI, kalıcı indeks ve elle güncelleme kapsamındadır.
İlk beş farklı dosyada Hit@5 hedefi en az %90'dır. Geniş model taraması kapalıdır.

## Gerçek ürün sonuçları ve teslim adayı

- [Güncel K01–K22 sonuçları](NIHAI_SONUCLAR.md): kabul/eksik ve aynı sürüme bağlanan kanıtlar.
- [Kurulum ve CLI](KURULUM.md), [MCP kullanımı](MCP.md), [mimari ve sınırlamalar](MIMARI_VE_SINIRLAR.md).
- [Mac/Windows temiz kurulum](PLATFORM_DOGRULAMA.md), [MCP/300 saniye işçi kanıtı](DOGRULAMA_MCP.md).
- [Kalite sonucu](KALITE_SONUCLARI.md), [maliyet protokolü](MALIYET_PROTOKOLU.md) ve [gerçek maliyet sonucu](MALIYET_SONUCLARI.md).
- [Gerçek ajan demosu](AJAN_DEMOSU.md) ve [kanıt dizini](../artifacts/README.md).

Son teslimin bağımsız incelemesi [kabul kaydında](../artifacts/delivery/independent-review.json),
son paket/metadata/hash bağı [final manifestte](../artifacts/delivery/final-manifest.json) tutulur.
