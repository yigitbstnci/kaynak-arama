# Ortak araç şemaları

Şema dili JSON Schema Draft 2020-12; veri sürümü `1.0`.
[Ürün sözleşmesi](../docs/URUN_SOZLESMESI.md) alanların anlamı için esas alınır.

- `search_sources.input.schema.json` ve `search_sources.output.schema.json`.
- `read_source.input.schema.json` ve `read_source.output.schema.json`.
- `error.schema.json`: Ortak çalışma hatası gövdesi.
- `examples/`: Tamamen açıklayıcı örnekler; ürün çalıştırma kanıtı değildir.

JSON şemaları alan türlerini, zorunluluğu ve temel durumları doğrular.
Farklı kaynak kimlikleri, kesintisiz sıra, sonlu skor, hash–kaynak eşitliği,
`text[start:end] == excerpt`, kök sınırı, `current/changed` hash ilişkisi ve
adayların düşük puanda gizlenmemesi ayrıca işlevsel kontrol gerektirir.
Şemadan geçmek ürün kabulünden geçmek değildir. `path` örneğindeki
`/example/archive/` açıklayıcıdır; gerçek makinede doğrulanmış yol değildir.

Bağlamlı arama, oturum ve Preserve sözleşmeleri [e03/tools.json](e03/tools.json) içindedir:
`e03-context-1`, `e03-search-session-1`, `preserve-1`, oturum listesi ve sekiz aracın giriş/çıkış
şemaları. Çalışan sunucu bunları `evidence/contracts.py` üzerinden üretir;
testler dışa aktarılan kopyayla eşitliğini denetler. Paket ortak `$defs` kullanır;
örneğin köke `$ref: "#/outputs/start_search"` eklenerek o araç doğrulanabilir.
Sunucu araç başına kendi başına çözümlenen şemayı sunar. Üstteki beş 1.0 şeması
klasik arama/okuma sözleşmesi olarak korunur. Yeni alanların anlamları için
[bağlamlı arama kılavuzu](../docs/BAGLAMLI_ARAMA.md) esas alınır.
