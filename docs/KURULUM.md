# Kurulum ve CLI kullanımı — 1.0.0

Bu belge `kaynak-arama` ürününün kurulum ve CLI kullanım yollarını açıklar:

1. **Paket kurulumu (`pipx` / `uv` / `pip`, önerilen):** Doğrudan `kaynak-arama` ve `kaynak-arama-mcp` komutları (varsayılan ayar dizini `~/.kaynak-arama/`).
2. **Klasör içi taşınabilir kurulum (`kurulum.py` + `calistir.py`):** Yalnız proje klasörü içine `.venv` ve `.kaynak-arama/` kuran tek komutlu kurulum.
3. **Yalnız E5 çekirdek CLI'si:** `python -m kaynak_arama` (`v1.0` sözleşme; yalnızca E5 dosya sıralaması ve kaynak okuma).

Python **3.12 veya 3.13** gerekir. Desteklenen yerel ortamlar macOS ARM64, Linux x64 ve Windows x64 CPU'dur.

## 1. Klasör içi taşınabilir kurulum (`kurulum.py`)

Depo kökünde aşağıdaki komutu çalıştırın. Kurulum yalnızca bu klasörün içinde
`.venv` ve `.kaynak-arama/` oluşturur; sistem paketlerine veya global ajan
ayarlarına dokunmaz.

**macOS / Linux:**

```sh
python3 kurulum.py --demo --yes
python3 calistir.py --json doctor --verify-models
python3 calistir.py search "Atlas projesi 2025'te hangi veritabanını seçti?"
```

**Windows PowerShell:**

```powershell
py -3.13 kurulum.py --demo --yes
py -3.13 calistir.py --json doctor --verify-models
py -3.13 calistir.py search "Atlas projesi 2025'te hangi veritabanını seçti?"
```

- Türkçe sorgularda çift dilli [Preserve aramasını](PRESERVE.md) etkinleştirmek için
  kuruluma `--preserve` ekleyin (ek ~310 MB Marian çeviri dosyası indirir).
- Önceden indirilmiş sabit model dosyalarını yeniden kullanmak için
  `--e5-model-dir`, `--qa-model-dir` ve `--no-download-models` seçeneklerini kullanın.
- Kendi arşivinizle kurmak için `--demo` yerine `--archive "/tam/yol/notlar"` verin.
- Sorun giderme için [KOLAY_KURULUM.md](KOLAY_KURULUM.md), günlük kullanım için
  [KULLANIM.md](KULLANIM.md) rehberine bakın.

### Eski taşınabilir demodan geçiş

Önce `python3 calistir.py doctor` ile kayıtlı arşiv yolunu kontrol edin.
0.4.0 sürümünün kaldırılmış `fixtures/` demosunu kullanıyorsanız ve yeni
sekiz dosyalık demoya geçmek istiyorsanız aşağıdaki komut eski sanal
ortamı yerinde bırakır. Windows'ta `python3` yerine `py -3.13` kullanın.

```sh
python3 kurulum.py --venv .kaynak-arama/yeni-ortam --demo --yes --preserve --reconfigure
python3 calistir.py doctor --verify-models
```

Yeni kurulum tamamlandığında `calistir.py` yeni ortamı kullanır.
Önceki yapılandırma `.kaynak-arama/previous-configs/` altında saklanır,
eski indeks korunur. Kendi arşiviniz varsa `--demo` yerine
`--archive "/tam/yol/notlar"` kullanın. Geçici olarak erişilemeyen
arşivinizi değiştirmeden önce bağlantısını kontrol edin.

Paket kurulumunda Preserve için `kaynak-arama[preserve]` bağımlılıklarını
kurun. Sabit Marian modeli eski biçimli ağırlık dosyası kullanıyor.
PyTorch 2.16 ile güvenli yükleme başarısız olduğundan Preserve için
`torch>=2.6,<2.16` kullanılır. `doctor` model dosyalarını ve paket
sürümlerini kontrol eder. Gerçek çeviriyi sınamak için
[Preserve örneğini](PRESERVE.md) çalıştırın.

## 2. Wheel üretimi ve geliştirici kurulumu

Dağıtım paketi (non-editable wheel) üretmek veya geliştirici ortamı kurmak için:

**macOS / Linux:**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install --upgrade setuptools
.venv/bin/python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.venv/bin/python -m pip install dist/kaynak_arama-1.0.0-py3-none-any.whl
.venv/bin/python -m pip check
.venv/bin/kaynak-arama --help
```

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade setuptools
.\.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.\.venv\Scripts\python.exe -m pip install dist\kaynak_arama-1.0.0-py3-none-any.whl
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\kaynak-arama.exe --help
```

Geliştirme için `-m pip install -e ".[dev]"` depoyu editable kurar.
Kurulu ortam iki ana konsol giriş noktası sunar:

| Giriş noktası | Modül | Kullanım |
|---|---|---|
| `kaynak-arama` / `calistir.py` | `kaynak_arama.evidence.app` | Tam CLI (`setup`, `doctor`, `search`, `preserve-search`, oturumlar, `read-source`, `connect`, `mcp`). |
| `kaynak-arama-mcp` | `kaynak_arama.evidence.mcp` | 8 araçlı stdio MCP sunucusu (`--config` veya `--index`/`--qa-model-dir`). |

Yalnız E5 çekirdek arayüzü gerektiğinde `python -m kaynak_arama` (CLI) ve `python -m kaynak_arama.mcp_server` (2 araçlı MCP) modülleri doğrudan çağrılabilir.

## 3. Sabit modelleri ayrı hazırlama veya doğrulama

Tüm sabit modeller (`e5`, `qa`, `translation`) ortak [assets.py](../src/kaynak_arama/assets.py)
modülü ile indirilebilir veya yalnız yerel SHA256 doğrulamasından geçirilebilir:

```sh
MODEL_DIR="$HOME/.cache/kaynak-arama/models/d128750597153bb5987e10b1c3493a34e5a4502a"
.venv/bin/python -m kaynak_arama.assets --model e5 --model-dir "$MODEL_DIR" --download
.venv/bin/python -m kaynak_arama.assets --model e5 --model-dir "$MODEL_DIR" --verify-only
```

`--verify-only` (varsayılan davranış) ağa bağlanmaz, model kütüphanelerini yüklemez
ve eksik dizin oluşturmaz; uyumsuz/eksik dosyada çıkış kodu `3` döner.

## 4. Temel CLI komutları

### Tam uygulama (`kaynak-arama` / `calistir.py`)

```sh
kaynak-arama index
kaynak-arama update
kaynak-arama --json search "Atlas projesi 2025'te hangi veritabanını seçti?" --as-of 2026-12-15
kaynak-arama --json preserve-search "Atlas 2.0 ne zaman yayınlandı?" --language tr
kaynak-arama --json read-source KAYNAK_ID
kaynak-arama connect claude-desktop
```

### Yalnız E5 çekirdek CLI'si (`python -m kaynak_arama` / şema `1.0`)

```sh
.venv/bin/python -m kaynak_arama index --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
.venv/bin/python -m kaynak_arama search --index "/tam/yol/indeks" --query "Bu arşivde kaynak doğrulama nasıl yapılır?" --model-dir "$MODEL_DIR"
.venv/bin/python -m kaynak_arama update --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
.venv/bin/python -m kaynak_arama read-source --index "/tam/yol/indeks" --source-id "64_KARAKTERLIK_KIMLIK"
```

`--model-dir` verilmezse `KAYNAK_ARAMA_MODEL_DIR`, o da yoksa
`~/.cache/kaynak-arama/models/<revision>` kullanılır. CPU thread sayısı gerektiğinde
`KAYNAK_ARAMA_THREADS` (varsayılan `4`) ile ayarlanabilir.

| Çıkış kodu | Anlam |
|---|---|
| `0` | İşlem tamamlandı (`empty_archive` ve bilinen eksik kaynağın `missing` durumu dahil). |
| `2` | Eksik/yanlış CLI seçeneği, geçersiz argüman veya `doctor` için `setup_required`. |
| `3` | İndeks/model/dosya erişimi veya beklenmeyen çalışma hatası. |

## 5. Doğrulama komutları

```sh
PYTHONPATH=src:.:tests .venv/bin/python -B -m unittest discover -s tests -v
```

MCP ayrıntıları için [MCP.md](MCP.md) ve [AGENT_KURULUM.md](../AGENT_KURULUM.md) belgelerine bakın.
