# Ürün işleri ve bağımlılıklar

Görevlerin güncel durumu [GitHub Issue listesinde](https://github.com/yigitbstnci/kaynak-arama/issues),
iterasyonlar [milestone görünümünde](https://github.com/yigitbstnci/kaynak-arama/milestones)
tutulur. Bu tablo kapsam/bağımlılık haritasıdır; ikinci bir canlı durum panosu değildir.

| İş | İterasyon | Çıktı | Rol | Ön koşul |
|---|---|---|---|---|
| [P01 / #1](https://github.com/yigitbstnci/kaynak-arama/issues/1) | 1 | E5-base çekirdeği ve kalıcı/artımlı indeks | retrieval_engineer | İncelenmiş ürün sözleşmesi. |
| [P02 / #2](https://github.com/yigitbstnci/kaynak-arama/issues/2) | 1 | Paket, model hazırlığı ve CLI | integration_engineer | P01; adaptör sözleşmeyle paralel hazırlanabilir. |
| [P03 / #3](https://github.com/yigitbstnci/kaynak-arama/issues/3) | 1 | Bağımsız ilk dilim testleri ve gerçek Mac E5 smoke | verification_engineer | P01–P02; senaryolar önceden hazırlanabilir. |
| [P04 / #4](https://github.com/yigitbstnci/kaynak-arama/issues/4) | 2 | MCP ve model işçisi ömrü | integration_engineer | P01–P03. |
| [P05 / #5](https://github.com/yigitbstnci/kaynak-arama/issues/5) | 2 | Karışık kalite kabulü ve ayrı tarihsel regresyon | verification_engineer | P01–P04; ayarlar finalden önce sabit. |
| [P06 / #6](https://github.com/yigitbstnci/kaynak-arama/issues/6) | 2 | İki gerçek platformda temiz kurulum | verification_engineer | P04 ve sabit teslim adayı. |
| [P07 / #7](https://github.com/yigitbstnci/kaynak-arama/issues/7) | 3 | Maliyet ve araştırma hipotezi | verification_engineer | P01–P05 ve önceden tanımlı iş yükleri. |
| [P08 / #8](https://github.com/yigitbstnci/kaynak-arama/issues/8) | 3 | Gerçek ajan demosu ve nihai teslim | koordinatör + doğrulama | P04–P07 ve bütün zorunlu kabul kriterleri. |

Her Issue'nun önceden yazılmış kabul ölçütleri vardır. Yazma sınırları
görevlendirmede somut dosyalara bağlanır. İterasyon 1'in kapanması tam ürün
kabulü değildir; MCP, kalite hedefi, Windows, maliyet ve gerçek ajan demosu
ilgili sonraki işlerde doğrulanır. [Çalışma yöntemi](CALISMA_YONTEMI.md) ve
[kabul kapıları](KABUL_VE_TESLIM.md) birlikte uygulanır.
