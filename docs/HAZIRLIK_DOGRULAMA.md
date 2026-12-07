# Hazırlık doğrulaması

7 Aralık 2026 tarihindeki giriş 1–4 çıktıları:

- Onaylı ürün planı, devir sınırları ve 54/60 kabul hesabı bağımsız incelendi.
- 5 JSON şeması ve 5 örnek Draft 2020-12 ile doğrulandı.
- 495 kaynak veri dosyası, 480 kaynak eşlemesi, 40/40/60 farklı sorgu ve
  560 özgün sorgu kimliği kontrol edildi. Etiket üretimi farklı dizinlerde
  bayt düzeyinde aynı çıktı verdi; kalite sonucu henüz yoktur.
- Yeni repo eski Git geçmişinden bağımsız tek kök commit ile başladı:
  `a53cd449e17b392291d8e758fb0cefeed2f9bb54`. Özel agent kurulumları ve
  model ağırlıkları bu commit'te yoktur. Ham fixture baytları Windows'ta da
  korunacak şekilde Git satır sonu dönüşümünden çıkarıldı.
- [GitHub hazırlık kontrolü #1](https://github.com/yigitbstnci/kaynak-arama/actions/runs/47801244376)
  bu commit üzerinde **success** ile tamamlandı. Yerel karşılığı
  `python tools/check_handoff.py` komutudur; `jsonschema==4.23.0` gerektirir.
- [8 ürün işi](https://github.com/yigitbstnci/kaynak-arama/issues) ve
  [3 iterasyon](https://github.com/yigitbstnci/kaynak-arama/milestones) oluşturuldu.

Bu kontroller belge, şema, veri ve repo hazırlığını doğrular. Ürün davranışı,
gerçek E5 araması, MCP, kalite kabulü, platform veya gerçek ajan demosu
kontrolleri olarak kullanılamaz. [Kabul matrisi](KABUL_VE_TESLIM.md) ayrı tutulur.
