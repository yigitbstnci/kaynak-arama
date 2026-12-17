# Katkıda Bulunma (Contributing)

Kaynak Arama'ya katkıların için teşekkürler!

## Geliştirme ortamı

Python 3.12 veya 3.13 gereklidir.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e ".[dev]"
```

## Testleri çalıştırma

Birim, sözleşme, MCP transport ve kırık dokümantasyon bağlantısı testlerinin tamamı çevrimdışı çalışır ve model indirmez:

```sh
PYTHONPATH=src:.:tests .venv/bin/python -B -m unittest discover -s tests -v
```

Paketleme (wheel) kontrolü:

```sh
.venv/bin/python -m pip wheel --no-deps --no-build-isolation -w dist .
```

## Tasarım ilkeleri

- **Yerel ve salt okunur arşiv erişimi:** Kaynak dosyaları (`.md`/`.txt`) asla değiştirilmez.
- **İzlenebilir kanıt:** Her alıntı birebir Unicode ofseti (`text[start:end] == quote`) ve ham dosya SHA-256 özetiyle doğrulanır; düşük puanlı adaylar gizlenmez.
- **Model bağımsız okuma:** `read_source` ve `doctor` komutları hiçbir ML modelini yüklemez.
- **Harici ayar güvenliği:** Araçlar kullanıcının global ajan/IDE yapılandırma dosyalarını kendiliğinden değiştirmez (`connect` komutu salt okunurdur).

## Pull Request kontrol listesi

1. Değişiklikle ilgili birim testlerini ekleyin ve tüm test paketini çalıştırın.
2. Dokümantasyon veya CLI değişikliği yaptıysanız `README.md`, `README.en.md` ve ilgili `docs/` dosyalarını güncelleyin.
3. Yerel ortam dosyalarını (`.venv/`, `.kaynak-arama/`, `dist/`, `.agents/`, `.codex/`) commit'e eklemeyin.
