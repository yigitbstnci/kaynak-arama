# Kurulum ve CLI kullanımı — 0.4.0

Bu belge `kaynak-arama` deposundaki iki kurulum ve kullanım yolunu açıklar:

1. **Standart kurulum (`0.4.0`, önerilen):** `kurulum.py` + `calistir.py` (E5 arama +
   XLM-R kısa yanıt + tarih/bağlam + oturumlar + isteğe bağlı Preserve çeviri).
2. **Geliştirici / wheel kurulumu ve yalnız E5 çekirdek CLI'si:** `python -m kaynak_arama`
   (`v1.0` sözleşme; yalnızca E5 dosya sıralaması ve kaynak okuma).

Python **3.12 veya 3.13** gerekir (sabitlenmiş NumPy 2.5.5 alt sınırı 3.12'dir).
Desteklenen yerel ortamlar macOS ARM64, Linux x64 ve Windows x64 CPU'dur.

## 1. Standart proje-içi kurulum (`kurulum.py` — önerilen)

Depo kökünde aşağıdaki komutu çalıştırın. Kurulum yalnızca bu klasörün içinde
`.venv-e03` ve `.kaynak-arama/` oluşturur; sistem paketlerine veya global ajan
ayarlarına dokunmaz.

**macOS / Linux:**

```sh
python3 kurulum.py --demo --yes
python3 calistir.py --json doctor --verify-models
python3 calistir.py search "Chivas USA hangi sezonun ardından uzaklaştırıldı?"
```

**Windows PowerShell:**

```powershell
py -3.13 kurulum.py --demo --yes
py -3.13 calistir.py --json doctor --verify-models
py -3.13 calistir.py search "Chivas USA hangi sezonun ardından uzaklaştırıldı?"
```

- Türkçe sorgularda çift dilli [Preserve aramasını](PRESERVE.md) etkinleştirmek için
  kuruluma `--preserve` ekleyin (ek ~310 MB Marian çeviri dosyası indirir).
- Önceden indirilmiş sabit model dosyalarını yeniden kullanmak için
  `--e5-model-dir`, `--qa-model-dir` ve `--no-download-models` seçeneklerini kullanın.
- Kendi arşivinizle kurmak için `--demo` yerine `--archive "/tam/yol/notlar"` verin.
- Sorun giderme için [KOLAY_KURULUM.md](KOLAY_KURULUM.md), günlük kullanım için
  [KULLANIM.md](KULLANIM.md) rehberine bakın.

## 2. Wheel üretimi ve geliştirici kurulumu

Dağıtım paketi (non-editable wheel) üretmek veya geliştirici ortamı kurmak için:

**macOS / Linux:**

```sh
python3.13 -m venv .venv-e03
.venv-e03/bin/python -m pip install setuptools==84.2.1
.venv-e03/bin/python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.venv-e03/bin/python -m pip install dist/kaynak_arama-0.4.0-py3-none-any.whl
.venv-e03/bin/python -m pip check
.venv-e03/bin/python -m kaynak_arama.evidence.app --help
```

**Windows PowerShell:**

```powershell
py -3.13 -m venv .venv-e03
.\.venv-e03\Scripts\python.exe -m pip install setuptools==84.2.1
.\.venv-e03\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.\.venv-e03\Scripts\python.exe -m pip install dist\kaynak_arama-0.4.0-py3-none-any.whl
.\.venv-e03\Scripts\python.exe -m pip check
.\.venv-e03\Scripts\python.exe -m kaynak_arama.evidence.app --help
```

Geliştirme için `-m pip install -r requirements-dev.txt` depoyu editable kurar.
Kurulu ortam dört konsol giriş noktası sunar:

| Giriş noktası | Modül | Kullanım |
|---|---|---|
| `kaynak-arama-e03` / `calistir.py` | `kaynak_arama.evidence.app` | Güncel `0.4.0` tam CLI (`setup`, `doctor`, `search`, `preserve-search`, oturumlar, `read-source`, `mcp`). |
| `kaynak-arama-e03-mcp` | `kaynak_arama.evidence.mcp` | 8 araçlı `0.4.0` stdio MCP sunucusu. |
| `kaynak-arama` | `kaynak_arama.cli` | Yalnız E5 çekirdek CLI'si (`index`, `update`, `search`, `read-source`, şema `1.0`). |
| `kaynak-arama-mcp` | `kaynak_arama.mcp_server` | Yalnız E5 2 araçlı çekirdek stdio MCP sunucusu. |

## 3. Sabit modelleri ayrı hazırlama veya doğrulama

Tüm sabit modeller (`e5`, `qa`, `translation`) ortak [assets.py](../src/kaynak_arama/assets.py)
veya [tools/prepare_model.py](../tools/prepare_model.py) ile indirilebilir veya
yalnız yerel SHA256 doğrulamasından geçirilebilir:

```sh
MODEL_DIR="$HOME/.cache/kaynak-arama/models/d128750597153bb5987e10b1c3493a34e5a4502a"
.venv-e03/bin/python -m kaynak_arama.assets --model e5 --model-dir "$MODEL_DIR" --download
.venv-e03/bin/python -m kaynak_arama.assets --model e5 --model-dir "$MODEL_DIR" --verify-only
```

`--verify-only` (varsayılan davranış) ağa bağlanmaz, model kütüphanelerini yüklemez
ve eksik dizin oluşturmaz; uyumsuz/eksik dosyada çıkış kodu `3` döner.

## 4. Temel CLI komutları

### Tam uygulama (`calistir.py` / `0.4.0`)

```sh
python3 calistir.py index
python3 calistir.py update
python3 calistir.py --json search "Bu arşivde kaynak doğrulama nasıl yapılır?" --as-of 2026-12-15
python3 calistir.py --json preserve-search "Chivas USA hangi sezonun ardından uzaklaştırıldı?" --language tr
python3 calistir.py --json read-source KAYNAK_ID
```

### Yalnız E5 çekirdek CLI'si (`python -m kaynak_arama` / şema `1.0`)

```sh
.venv-e03/bin/python -m kaynak_arama index --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
.venv-e03/bin/python -m kaynak_arama search --index "/tam/yol/indeks" --query "Bu arşivde kaynak doğrulama nasıl yapılır?" --model-dir "$MODEL_DIR"
.venv-e03/bin/python -m kaynak_arama update --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
.venv-e03/bin/python -m kaynak_arama read-source --index "/tam/yol/indeks" --source-id "64_KARAKTERLIK_KIMLIK"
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
PYTHONPATH=src:.:tests .venv-e03/bin/python -B -m unittest discover -s tests
.venv-e03/bin/python -B tools/check_handoff.py
```

Kurulu paket üzerinde gerçek CLI/MCP ve bağlam bütünlüğü smoke testleri için
[BAGLAMLI_ARAMA_DOGRULAMA.md](BAGLAMLI_ARAMA_DOGRULAMA.md), MCP ayrıntıları için
[MCP.md](MCP.md) ve [AGENT_KURULUM.md](../AGENT_KURULUM.md) belgelerine bakın.
