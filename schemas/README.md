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
