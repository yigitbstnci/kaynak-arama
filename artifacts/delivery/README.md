# 0.2.0 teslim adayı

`candidate-manifest.json` sürüm, 12 runtime hash'i, iki platformla byte eşitliği, yerel wheel ve belge/kanıt hash'lerini bağlar. Bu tarihsel aday manifesti, `6b7240a` inceleme commit'indeki belge kimliklerini korur. Bağımsız kabul `independent-review.json`, güncel final paket kimliği `final-manifest.json` içindedir. Wheel yerelde `dist/delivery-candidate/` altında üretilmiştir; Git'e binary eklenmez, PyPI yayını ileri sürülmez.

`package-check.json`, önceki temiz Mac sanal ortamına yeni wheel'in non-editable yeniden kurulumunu, pip check/help/model verify-only/gerçek CLI search-read ve gerçek MCP search-read kontrollerini kaydeder. Bu yeni temiz bağımlılık/model edinme koşusu değildir. 12 runtime dosyası eski Mac/Windows 114'er kontrolle aynı olduğundan bilimsel/platform koşuları gerekçesiz tekrarlanmadı.

İlk kontrol betiği SDK 2.3 Python alanlarını camelCase kullanınca hata verdi. `checker-failure-001.json` bu başarısız denemeyi korur; API alanları is_error/structured_content düzeltildikten sonraki başarılı koşu ayrıdır. Ürün hatası veya başarılı kontrol diye yeniden etiketlenmedi. `export-catalog.json` ham/yayın hash ve baytlarını eşler; yalnız özel makine yolu metaverileri yer tutucuya çevrilir. Model, SQLite, auth veya özel harness depoya eklenmez.
