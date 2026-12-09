# E02 — Mevcut host LLM ile kanıt kontrolü

Prospektif deney; gerçek LLM kararları görülmeden bu protokol, prompt, veri,
şema, doğrulayıcı, çalışma sürücüsü ve model ayarları dondurulur.
Ana ürün ecd33dbe ve E01 korunur; yeni dal `codex/llm-evidence-experiment`.

## Akış ve kapsam

Mevcut pinned E5-base/CPU aynı480XQuADdosyasında adayları bulur; skorla aday
elenmez. Host GPT-6.1 Sol/high aynı turda karar+cevap+literal alıntı üretir.
LLM'ye soru ve ilk5kaynağın normal kesitleri verilir; skorlar gösterilmez.
Yalnız bu5source_id için read_source açılır. Gerektiğinde tammetin okunur;
enfazla5okuma çağrısı. Başka arama/dosya/shell/web/agent aracı kapalıdır.
Alıntı yalnız gerçekten görülen kesit veya başarılı okuma metninde varsa
geçerlidir; kod Unicode ofsetini hesaplar. Literal doğrulama semantik
entailment garantisi değildir; karar/cevap ayrıca gold ve kaynakla incelenir.

24yeni soru (8cevaplı+8absententity+8konuyayakınsentetikeksiközellik,
her tür4TR+4EN) ana paneldir. Dört kaynak ailesi eski selection verisinden
gelir; sorular yeni yazılmıştır, kaynak-aile bağımsız/kör test değildir.
Yiğit/Wesley/telefon3regresyon kontrolü ayrı diagnostic paneldir. İki ayrı
mekanizma örneğinde bütün kesitler bilerek boş verilir, böylece read_source
kullanımı zorunlu hale gelir; bunlar kalite paydasına eklenmez.
Gold/etiket/örnekcevap hiçbir model girdisine verilmez.

Yakın-konu negatifler istenen ücret,adres,checksum,DOI gibi alanların belirtilen
kaynaklarda desteklenmemesi üzerine yazılmıştır. Literal ya da ad yokluğu
bütün arşivde semantik yokluk kanıtı değildir. Yeni doğal cevapsız benchmark
ve kişisel arşiv başarısı iddia edilmez. Kaynak alıntıları/dosyaları kamuya açık
XQuAD'dır; özel proje veya kullanıcı belgeleri modele gönderilmez.

## Karar ve karşılaştırma

Sufficient: cevap+enaz1gerçek destek alıntısı. Insufficient: getirilen
kaynaklarda soruya yeterli destek yok. Uncertain: okuma bütçesi/erişim/
çelişki/yorum nedeniyle karar verilemiyor. Uncertain veya transport/şema/
alıntı hatası ret başarısı sayılmaz. Soru dışı gerçek bir alıntı yeterli
kanıt sayılmaz. Arşivin tamamında kesin cevap yok hükmü yoktur.

Karşılaştırma: aynı aday gövdelerinde mevcut retrieval (aday sayısı/Hit@5),
E01'in frozen0.8053948879241943 score-only kararı ve E02 host LLM kararı.
E01 yeni veriyle ayarlanmaz. Baseline aday döndürmesi cevap doğruluğu
iddiası değildir. İki panelin false-accept/false-reject terimleri yalnız
bu karar görevinin etiketleri kapsamındadır.

Ek maliyet kontrolü: ana panelin ilk6sorusu (her tür1TR+1EN) aynı LLM,
aynı adaylar/araç bütçesiyle ayrıca answer-only promptunda çalıştırılır.
Bu kontrol kısa kaynaklı cevap ve alıntı ister; ayrı üçlü karar/açıklama
istemez. Gerçek üretim host promptu bilinmediği için evrensel ek LLM maliyeti
diğer uygulamalara genellenmez. Karşılaştırma bu6eşlenmişörnekte tanımlıdır.

## Protokol/işletim

Model gpt-6.1-sol, effort high; mevcut ChatGPT oturumu, native Codex CLI0.174.0.
Her soru yeni ephemeral boş çalışma dizininde, user config olmadan çalışır;
user/project AGENTS byte bütçesi0; auth mevcut HOME'dan, provider/APIkey ve
parent-harness env override'ları aktarılmaz. Global ayarlar değişmez. Özel
Codex launcher/scope proxy yerel ignored .runtime altında kalır.

Sıra:24interleaved yeni soru,3diagnostic,2mekanizma; son olarak6answer-only
kontrol. Tek çağrı/case; otomatik sonuç tekrar seçimi veya prompt ayarı yok.
Her process timeout180s; sonlandırılan/failedattempt korunur, başka modelle
sessiz tekrar yoktur. Teknik retry gerekirse yeniattempt dizini ve sebebi
kaydedilir. Tamamlanan süreç/case asla gözlem timeout'u nedeniyle yeniden
başlatılmaz. Kota her küçük batch sonrasında kontrol edilir; kalan%15'te
uygun checkpointte goal duraklatılır ve model işleri yeni başlatılmaz.

Ham native olaylar, MCP request/response wire, son JSON, command/model/config,
exit/timeout, UTC+monotonic süre, başarılı tammetin okuma sayısı/byte,
validator sonucu ve native turn.completed token usage saklanır. Usage yoksa
unavailable; sıfır sayılmaz. Tokenlar native host toplamıdır, system/tools/
cache/okuma turlarını içerebilir; salt karar promptunun maliyeti değildir.
Input, cached input ve output ayrı; TL veya API faturası hesaplanmaz.
E5 indeks/model hazırlığı ve yerel retrieval süresi ayrıca kaydedilir.

Sufficient kararların cevabı ve alıntının soruyu desteklemesi bağımsız
kaynak/gold incelemesinden geçer. Literal geçerlilik ve anlamsal doğruluk
ayrıdır. Her tür/dil/panel için yanlış ret/kabul,belirsiz,geçersiz; okuma/
süre/tokenlar raporlanır. Tekrun,küçüksentetikset,knownpublicsource ve model
bilgisi sınırları açıkça korunur. Sonuç görülünce aynı veride ayar seçilmez.
