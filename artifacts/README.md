# Doğrulama kayıtları

`iteration-1/` ilk CLI diliminin küçük, yeniden incelenebilir kanıtlarını tutar.

- `unit-tests.json` ve `unit-tests.txt`: bütün davranış testlerinin gerçek koşusu,
  ortamı ve çalıştırılan kaynak/test kimlikleri.
- `real-cli-smoke.json`: sabit E5-base ile dört sentetik kaynakta altı CLI işlemi;
  gerçek geçici yollar `<SMOKE_ARCHIVE>` ile değiştirilir.
- `wheel-verification.json`: üretilen wheel bayt kimliği, kaynak dosyalarının
  wheel ile eşitliği ve bağımlılıksız temiz dizine kurulan paketin modelsiz importu.

Bu kayıtların kapsamları ayrıdır. Wheel importu tam temiz platform kurulumu,
sentetik CLI sorgusu final kalite veya MCP/ajan kabulü sayılmaz. Nihai kriterler
[teslim planında](../docs/KABUL_VE_TESLIM.md) ve ilk dilimin kapsamı
[bağımsız raporda](../docs/DOGRULAMA_ITERASYON_1.md) açıklanır.
