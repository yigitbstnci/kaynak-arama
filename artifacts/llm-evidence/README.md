# E02 — gerçek host LLM deney kanıtı

35 sabit native oturumun tamamı terminal:29completed/6timeout. Ana24, diagnostic3, withheld-snippet mekanizma2 ve answer-only maliyet6 ayrı paneldir. `summary.json`, `cases.json` ve `semantic-review.json` ayrı mekanik/anlamsal değerlendirmeyi taşır. Timeout audit=null/unavailable; modelin alıntısı reddedilmiş veya token maliyeti sıfır sayılmaz.

Her `runs/` dizininde native olaylar, gerçek MCP wire, invocation/config/model/usage içeren run kaydı ve varsa native/adapted JSON bulunur. Answer-only karar enumu model tarafından üretilmemiş, null/cevap gövdesinden açıkça türetilmiştir. İlk denemeler tekrar edilmedi. Altı timeoutta keşif sonrasında tools/call veya son cevap yok; sağlayıcı stream kaydı olmadığından neden ispatlanmadı. Küçük sabit JSON transport probe ayrı ve kalite paydasına dahil değildir.

77 izinli okuma67currentmetin+10INDEX_BUSY. `readonly-concurrency-probe.json` taze kopyalarda uygulama yazarı olmadan50paralelokumada14INDEX_BUSY bulmuştur; bu test doğal hata oranı veya LLM timeoutlarının nedeni sayılmaz. Kaynaklar ve orijinal indeks değiştirilmemiştir.

Export kataloğu raw/published SHA ve baytları eşler. Yalnız metadata makine yolları yer tutucuya çevrilmiştir; kaynak/soru/alıntı metni, dizi/satır/sonuç sırası ve sayısal bitler aynıdır. JSON boşlukları ve nesne anahtar sırası kanonikleştirilir. Ham kayıtlardaki wire SHA ve freeze referansları özgün baytları tanımlar. Özel Codex launcher/scopeproxy,auth,model ve DB yayımlanmaz. Yayın freeze'i çalıştırılabilir operasyonel girdi değildir.
