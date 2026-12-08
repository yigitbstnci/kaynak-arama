# Kurulum ve CLI kullanımı

Bu komutlar `kaynak-arama/` depo kökünde çalıştırılır. Python **3.12 veya
3.13** gerekir; sabitlenmiş NumPy 2.5.5, Python 3.12'yi alt sınır olarak ister.
İlk ürünün hedefleri Mac ARM64 ve Windows x64 üzerinde CPU kullanımıdır.
0.2.0 için gerçek temiz Mac ARM64 ve Windows x64 kurulumu
[platform kayıtlarında](PLATFORM_DOGRULAMA.md) doğrulandı. Ölçülen ortamlar
Python 3.13 patch sürümleridir; Python 3.12 desteği paket aralığıdır, ayrı
gerçek platform koşusu değildir.

## 1. Depodan kurulabilir wheel üretme

[Özel depoyu](https://github.com/yigitbstnci/kaynak-arama) erişiminiz olan GitHub
hesabıyla klonlayın; komutları depo kökünde çalıştırın. Paket PyPI'ye yayımlanmış
sayılmaz. `tools/prepare_model.py` aşağıdaki model hazırlığı için bu depodan
çalıştırılır; wheel içine kopyalanmış bir komut değildir.

Mac terminalinde:

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install setuptools==84.2.1
.venv/bin/python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.venv/bin/python -m pip install -c provenance/runtime-constraints-py313.txt dist/kaynak_arama-0.2.0-py3-none-any.whl
.venv/bin/python -m pip check
.venv/bin/python -m kaynak_arama --help
```

Windows PowerShell'de:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install setuptools==84.2.1
.\.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
.\.venv\Scripts\python.exe -m pip install -c provenance/runtime-constraints-py313.txt dist/kaynak_arama-0.2.0-py3-none-any.whl
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m kaynak_arama --help
```

Bu kurulum non-editable'dır; ürün kodu sanal ortamın site-packages dizinine
kurulur. ZIP/wheel hash'i üretim zamanına veya metadata'ya göre değişebilir;
kanıtla aynı runtime için paket içindeki dosya hash'leri karşılaştırılır.
Ölçülen bağımlılık kısıtları Python 3.13 içindir; evrensel bir platform kilidi
olarak sunulmaz. Python 3.12 kullanılırsa Python komutu değiştirilir ve
uyumluluk ayrıca doğrulanır.

Geliştirme için aynı ortamda `-m pip install -r requirements-dev.txt` depoyu
editable kurar ve şema testlerini sağlar. Model dosyaları pip kurulumuyla
indirilmez. Kurulu ortamın `kaynak-arama` komutu, `python -m kaynak_arama` ile
aynı CLI'yi çalıştırır; sanal ortamı etkinleştirmek zorunlu değildir.

## 2. Sabit modeli hazırlama

Model `intfloat/multilingual-e5-base`, revision
`d128750597153bb5987e10b1c3493a34e5a4502a` kullanılır. Paket içindeki
[`model_spec.json`](../src/kaynak_arama/model_spec.json) her dosyanın sabit
boyutunu ve SHA256 değerini içerir. Hazırlama aracı `main` dalını izlemez;
verilen manifestteki tam commit'ten dosya edinir. Yeni modele/revision'a geçmek
indeks uyumluluğu ve ürün sözleşmesi bakımından ayrı bir değişikliktir.

Mac örneği:

```sh
MODEL_DIR="$HOME/.cache/kaynak-arama/models/d128750597153bb5987e10b1c3493a34e5a4502a"
.venv/bin/python tools/prepare_model.py --model-dir "$MODEL_DIR" --download
.venv/bin/python tools/prepare_model.py --model-dir "$MODEL_DIR" --verify-only
```

Windows PowerShell örneği:

```powershell
$ModelDir = Join-Path $HOME ".cache/kaynak-arama/models/d128750597153bb5987e10b1c3493a34e5a4502a"
.\.venv\Scripts\python.exe tools/prepare_model.py --model-dir $ModelDir --download
.\.venv\Scripts\python.exe tools/prepare_model.py --model-dir $ModelDir --verify-only
```

`--download` ağ erişimini açıkça başlatır. Uyumlu yerel dosya yeniden
indirilmez; yeni veri önce geçici dosyaya alınır, boyut/hash doğrulandıktan
sonra hedefe taşınır. Başarısız doğrulamada mevcut hedef dosya korunur.
İlerleme stderr'e, sonuç JSON olarak stdout'a yazılır.

`--verify-only` ve seçenek verilmeden çalışma yalnız yerel dosyaları okur;
ağa bağlanmaz, model kütüphanelerini yüklemez, eksik dizin/dosya oluşturmaz.
Başarı JSON'unda `status: "verified"` ve `model_loaded: false` bulunur.
Eksik veya uyumsuz dosyada çıkış kodu 3 olur. Var olan model kopyası bu sabit
manifestle doğrulanarak kullanılabilir; araştırma modelinin varlığı ürün
kurulumu veya arama başarısı kanıtı değildir.

## 3. İndeksleme, arama ve güncelleme

Arşiv `.md` / `.txt` UTF-8 dosyalarından oluşur. `--root`, aranacak arşiv
köküdür; `--index`, bu arşivin kalıcı indeks dizinidir. Örnek yolları kendi
arşivinizle değiştirin. Mac örneğinde yukarıdaki `MODEL_DIR` kullanılır:

```sh
.venv/bin/python -m kaynak_arama index --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
.venv/bin/python -m kaynak_arama search --index "/tam/yol/indeks" --query "Bu arşivde kaynak doğrulama nasıl yapılır?" --model-dir "$MODEL_DIR"
.venv/bin/python -m kaynak_arama update --root "/tam/yol/arsiv" --index "/tam/yol/indeks" --model-dir "$MODEL_DIR"
```

Windows PowerShell'de aynı seçenekler kullanılır:

```powershell
.\.venv\Scripts\python.exe -m kaynak_arama index --root "C:\Arsiv" --index "C:\KaynakIndeksi" --model-dir $ModelDir
.\.venv\Scripts\python.exe -m kaynak_arama search --index "C:\KaynakIndeksi" --query "Bu arşivde kaynak doğrulama nasıl yapılır?" --model-dir $ModelDir
.\.venv\Scripts\python.exe -m kaynak_arama update --root "C:\Arsiv" --index "C:\KaynakIndeksi" --model-dir $ModelDir
```

`--model-dir` verilmezse `KAYNAK_ARAMA_MODEL_DIR` ortam değişkeni, o da
yoksa kullanıcının `~/.cache/kaynak-arama/models/<revision>` dizini seçilir.
Arama sırasında otomatik model indirme yapılmaz. Kaynak ekleme, değiştirme,
silme veya yeniden adlandırma sonrasında kullanıcı `update` çalıştırır;
aramalar son başarılı indeks snapshot'ını kullanır.

## 4. Kaynağı modelsiz okuma ve çıktı

Arama sonucundaki `source_id` değerini kullanın:

```sh
.venv/bin/python -m kaynak_arama read-source --index "/tam/yol/indeks" --source-id "ARAMADAN_GELEN_64_KARAKTERLIK_KIMLIK"
```

PowerShell'de Python yolu `.\.venv\Scripts\python.exe` olur. Bu komut model
yolu almaz ve embedding modeli yüklemez; keyfi dosya yolu yerine indeksteki
kaynak kimliğiyle okur. `current` güncel metni, `changed` mevcut metni ve iki
farklı hash'i, `missing` ise null metni/güncel hash'i bildirir. Değişmiş kaynak
metni eski arama kesitini doğrulamak için kullanılamaz; `update` gerekir.

Komutlar bir JSON gövdesini stdout'a, tanı kayıtlarını stderr'e yazar:

| Çıkış kodu | Anlam |
|---|---|
| `0` | İşlem tamamlandı; boş arşiv ve bilinen eksik kaynağın `missing` durumu da buna dahildir. |
| `2` | Eksik/yanlış CLI seçeneği, geçersiz sorgu veya geçersiz kaynak kimliği. |
| `3` | İndeks/model/dosya erişimi veya beklenmeyen çalışma hatası. |

Hata gövdesi `{schema_version, status: "error", error: {code, message,
retryable}}` biçimindedir. Arama en çok beş farklı dosya döndürür. `score`
doğruluk yüzdesi değildir; düşük puanlı adaylar gizlenmez. `excerpt`, kaynaktan
alınmış kesittir; kaynaklardan nihai yanıt üretme işi çağıran uygulamadadır.

## 5. Doğrulama kapsamı

CLI ve ağsız hazırlama kontrolleri:

```sh
.venv/bin/python -m unittest discover -s tests -p test_cli.py -v
```

Windows'ta aynı komutu `.\.venv\Scripts\python.exe` ile çalıştırın.
CLI, standart çıktı ve hata kanallarını destekleyen akışlarda UTF-8'e ayarlar;
Türkçe ve emoji içeren kaynak JSON'u terminalin yerel kodlamasına bağlı kalmaz.

Bu testler adaptör yönlendirmesini, JSON/çıkış kodlarını, ağır kütüphanelerden
bağımsız importu, yerel hash doğrulamayı ve taklit edilmiş aktarımın atomikliğini
kontrol eder. Gerçek indirme, E5 çıkarımı, Windows kurulumu, MCP istemcisi,
işçi yaşam döngüsü veya kalite hedefini geçmiş saymaz. Kabul ölçütleri
[`KABUL_VE_TESLIM.md`](KABUL_VE_TESLIM.md), gerçekleşmiş kalite ve platform
sonuçları [kalite](KALITE_SONUCLARI.md) ve [platform](PLATFORM_DOGRULAMA.md)
kayıtları üzerinden izlenir. MCP ve oturum
yapılandırması için [MCP kullanım rehberini](MCP.md) okuyun. İşçi tasarımı
[ADR 002](ADR_002_ISCI.md) içinde açıklanır; ilk iterasyonun tarihsel kanıtı
0.1.0 sürümüne, MCP dilimi 0.2.0 sürümüne aittir.
