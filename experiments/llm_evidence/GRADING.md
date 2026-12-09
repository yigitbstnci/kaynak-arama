# E02 anlamsal değerlendirme kuralı

Bu rubrik gerçek LLM kararları görülmeden yazılmıştır. Mekanik şema/alıntı
geçerliliği ve kaynaklı cevap doğruluğu ayrı değerlendirilir.

- Cevaplı soruda doğru sufficient: görülen kaynak istenen bilgiyi destekler,
  kısa cevap doğrudur ve cevaptaki olgusal ek iddialar da alıntıyla desteklenir.
  Gold'daki iki kaynak dışında gerçekten destekleyen bir aday varsa açıklamalı
  bağımsız kaynak incelemesiyle kabul edilebilir; gold ilgililik yargısı eksiksiz değildir.
- Cevaplı soruda insufficient: yanlış ret. Başlangıç E5 adaylarında bilinen
  geçerli kaynağın bulunup bulunmadığı ayrıca kaydedilir; retrieval miss ile
  LLM'nin eldeki kanıtı kullanamaması ayrılır.
- Cevapsız soruda sufficient: yanlış kabul; kaynakta konu/kişi adı geçmesi
  yeterli değildir. Gerçek bir alıntının bulunması tek başına bu kararı doğrulamaz.
- Uncertain: ayrı kategori. Başarılı ret sayılmaz; kapsama ve çözülemeyen
  sorgu sayısına dahil edilir. Şema/alıntı/transport/timeout hataları da ayrıca
  sayılır; cevaplanmamış veya hata örnekleri kalite paydasından gizlice çıkarılmaz.
- Negatif gold etiketi sentetik ve kaynak kapsamlıdır; bütün arşiv veya dünya
  hakkında kesin bilgi yokluğu kararı değildir. Beklenmedik gerçek destek
  bulunursa veri/etiket çatışması olarak açık kaydedilir; gizlice gold değiştirilmez.

Koordinatör her gerçek decision/answer/evidence gövdesini soru, bilinen alıntı
ve görünür kaynaklarla karşılaştırarak bir semantik review tablosu yazar.
Bu, bağımsız kör insan değerlendirmesi değildir. Prompt/uygulama yazarı kendi
çalışmasını tek başına kabul etmez; kaynak/çıktı kontrolleri koordinatörce yapılır.
Cevap doğruluğu ile yalnız yeterlilik kararının doğruluğu ayrı alanlardır.

Ana24soru,3diagnostic,2mekanizma ve6answer-only maliyet kontrolü ayrı raporlanır.
Mekanizma sufficient'ı için en az bir başarılı gerçek read_source ve okunan
metinden doğrulanmış destek gerekir. Kontrol koşulunda mekanik answer/evidence
çıktısı kıyas için sufficient/insufficient'a çevrilirse bu dönüşüm açıkça yazılır.
Yeni sayısal ürün geçme eşiği konmaz; kötü sonuçlar da aynı raporda tutulur.
