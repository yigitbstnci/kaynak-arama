# Agent ekibinin çalışma yöntemi

Yeni ürün için kısa iterasyonlar ve Kanban akışı kullanılacak. Takvim tarihi
uydurulmayacak; iterasyon, kabul edilmiş çalışan çıktı ile kapanacak.
Eski insan ekibinin haftaları ve kişisel kayıtları bu akışa taşınmaz.

## Takip ve yetki

- Tek görev kaydı GitHub Issue; değişiklik ve inceleme kaydı aynı Issue'ya
  bağlı draft PR'dır. İterasyonlar milestone ile gruplanır. Yerel agent
  hazırlık dosyaları GitHub görev durumunun yerine geçmez.
- Akış: `status:todo` → `status:in-progress` → `status:review` →
  `status:done`. Gerçek engelde `status:blocked` ve eksik kanıt/gerekçe yazılır.
  Aynı anda en fazla üç uygulama/doğrulama işi yürütülür.
- Koordinatör bağımlılık ve kabul ölçütünü belirleyip uzmanı görevlendirir.
  Agent rolü Issue gövdesinde gösterilir; insan kullanıcı adıymış gibi atanmaz.
  Uzman yalnız tanımlanmış dosya sınırında çalışır.
- Kapsam/model/kalite hedefini kullanıcı değiştirir. Teknik ayrıntıları ekip
  sözleşme ve ADR ile, etkilenen kontrolleri belirterek karara bağlar.

## Bir işin tamamlanması

Issue başlamadan çıktı, bağımlılık, rol ve test edilebilir kabul ölçütü hazır
olur. Bir rolün kendi yazdığı kod/test için nihai onayı yeterli değildir;
koordinatör veya başka uzman inceler. Düzeltmeler aynı PR üzerinde yapılır.
İnceleme kaydı; kriter, kanıt, sonuç ve açık eksikleri içerir.

Test veya belgenin varlığı başarılı çalıştırma sayılmaz. İlgili kontrollerin
gerçek çıktısı ve ortamı kaydedilir. Draft PR inceleme için görünür olabilir;
zorunlu kanıtlar tamamlanmadan Issue kapanmaz veya değişiklik `main`'e alınmaz.
Birleştirme olduysa gerçek uzak durum doğrulanır. Geri bildirim için ayrı Issue
açılmaz; sonraki kapsam dışı geliştirme ihtiyacı ayrı backlog işi olabilir.

`main` incelenmiş ve birleştirilmiş ürün temelidir. Sürüm dalları `v0.4.0` gibi sürüm numarasını, deney dalları ise
`e01-benzerlik-esigi` gibi deney numarasını ve konusunu taşır. Aynı dalda paralel çalışan uzmanlar branch/worktree değiştirmez;
Git entegrasyonunu koordinatör seri yürütür. Özel agent/skill/harness, model
ağırlığı, indeks, gizli bilgi veya makineye bağlı cache depoya gönderilmez.

## İterasyonlar

| İterasyon | Çalışan çıktı | Kapanış kanıtı |
|---|---|---|
| 1 | E5-base ile kurulabilir CLI: indeks oluştur/güncelle, kaynak ara ve oku | Çekirdek/CLI bağımsız davranış testleri, gerçek E5 Mac smoke, sürümlü teknik karar ve açık sınırlamalar. Tam ürün kabulü değildir. |
| 2 | MCP araçları, model işçisi, kalite kabulü ve iki platform doğrulaması | Gerçek MCP istemcisi, yaşam döngüsü, dondurulmuş kalite koşusu ve gerçek Mac/Windows kayıtları. |
| 3 | Maliyet araştırması, gerçek ajan demosu ve nihai teslim | Karşılaştırma/ölçüm, kurulum/kullanım/mimari ve K01–K22 kanıtları. |

İterasyon kapsamı ancak kanıt ve bağımlılıkla değişir. Hipotezin desteklenmesi
teslim şartı değildir; ölçümün doğru yapılması ve raporlanması şarttır.
Eksik Windows veya demo kanıtı ilk dilimi başlatmayı engellemez, nihai teslimi
engeller. [Kabul ve teslim planı](KABUL_VE_TESLIM.md) esas alınır.
