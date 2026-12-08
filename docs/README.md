# Yeni ürünün devir dosyaları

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
