# P06 — gerçek platformda temiz kurulum doğrulaması

Bu akış [K18–K19](KABUL_VE_TESLIM.md) için kanıt üretir. Helper'ın veya CI
tanımının varlığı bir platformun geçtiği anlamına gelmez. Gerçek sonuç,
aynı teslim adayına bağlı temiz kurulum/model edinme logları ve helper JSON'u
birlikte incelendikten sonra kaydedilir. Windows sonucu Mac koşusundan türetilmez.

## Çalıştırma sözleşmesi

Koordinatör önce kaynak commit'ini sabitler, wheel'i üretir ve hash'ini kaydeder.
Her hedefte Python 3.12/3.13 ile yeni bir venv açılır; ürün wheel'den kurulur.
Kurulum komutları, bağımlılık çözümleme çıktıları, başlangıç/bitiş UTC zamanları,
CI run/job bağlantısı veya yerel ortam kaydı ayrıca saklanır. Düzenlenebilir
kurulum kullanılmaz. Aynı wheel artefaktı helper'a `--wheel` ile verilir.

Model edinme ayrı, açık bir adımdır: yeni hedef dizininde
`tools/prepare_model.py --model-dir HEDEF --download` çalıştırılır; komut ve
stdout/stderr saklanır. Sonrasında `--verify-only` kaydı alınır. Helper model
indirmez veya kurulum yapmaz; verilen yerel modelin dosya boyutlarını ve SHA256
değerlerini **kurulu wheel'in** sabit manifestinden okuyup doğrular.

Mac ARM64 örneği, temiz ortamın Python'ıyla:

```sh
/tam/yol/temiz-venv/bin/python tools/platform_smoke.py \
  --model-dir /tam/yol/yeni-model \
  --wheel /tam/yol/kaynak_arama-0.2.0-py3-none-any.whl \
  --source-commit TAM_40_KARAKTER_COMMIT \
  --expected-system Darwin --expected-machine arm64 \
  --output /tam/yol/platform-macos-arm64.json
```

Windows x64 PowerShell örneği:

```powershell
& C:\temiz-venv\Scripts\python.exe tools/platform_smoke.py `
  --model-dir C:\yeni-model `
  --wheel C:\dist\kaynak_arama-0.2.0-py3-none-any.whl `
  --source-commit TAM_40_KARAKTER_COMMIT `
  --expected-system Windows --expected-machine AMD64 `
  --output C:\kanit\platform-windows-x64.json
```

`--source-commit` gerçek küçük harfli 40 haneli commit ile değiştirilir. Bu
değer çağıranın wheel üretim kaydıdır; helper Git çalıştırmaz. Varsayılan işlem
zaman aşımı 300 saniyedir; gerekirse `--timeout-seconds` ile pozitif, sonlu bir
değer verilir. Bu sınır bir performans kabul eşiği değildir. `--output`,
`--model-dir`, `--wheel` ve `--source-commit` zorunludur. Başarı çıkış kodu 0,
kontrol/ortam hatası 1, geçersiz argüman 2'dir. Çıktı model dizininin dışında
olmalıdır; wheel veya helper'ın üzerine yazılamaz.

## Helper'ın kontrol ettiği davranışlar

- Gerçek işletim sistemi/mimari Darwin ARM64 veya Windows x64'tür. Python
  3.12/3.13 ve ayrı venv zorunludur. İsteğe bağlı `--expected-*` alanları gerçek
  ortamla ayrıca karşılaştırılır. Linux veya Intel Mac sonucu hedef kabul edilmez.
- Kurulu dağıtım venv altında bulunur, editable metadata reddedilir. Wheel'in
  paket dosyaları kurulu dosyalarla bayt hash'i üzerinden karşılaştırılır;
  kurulu `RECORD` içindeki SHA256/boyut alanları da doğrulanır.
  Geçici, depo dışı çalışma dizinindeki `python -I -B` probe'u gerçek import
  konumunu ve modül sürümünü dağıtım sürümüyle karşılaştırır. Ürün komutları da
  bu interpreter ile `-I -B -m` çalışır; `PYTHONPATH`/`PYTHONHOME` kaldırılır.
- Küçük TR/EN arşivinde emoji, Türkçe dizin/dosya adı, LF ve gerçek CRLF baytları
  bulunur. CLI `index`, iki dilde `search`, tüm sonuçlarda `read-source`,
  değişikliksiz ve değişiklikli `update` çalışır. JSON şemaları, farklı kaynaklar,
  sıra, source ID, ham UTF-8 hash'i, gerçek dosya yolu, Unicode kod noktası kesiti
  ve birebir eşleşme ofsetleri doğrulanır. Değişikliksiz update sıfır kodlama ve
  aynı snapshot döndürmelidir; değişmiş dosya yeniden kodlanmalıdır.
- Kaynak değiştirilip silindiğinde eski indeks üzerinden `changed` ve `missing`,
  update sonrasında `current` durumları gerçek metin ve hash'lerle karşılaştırılır.
  Arama satırlarının sözleşmesinde ayrı `source_status` alanı yoktur; rapordaki
  `source_status …` kontrolleri `read_source.status` alanını doğrular.
- Gerçek MCP SDK istemcisi `stdio` oturumu açar, initialize ve araç keşfini
  kaydeder, aynı iki sorguda `search_sources → read_source` çağırır. Metin ve
  structured body eşitliği, kurulu kanonik şemalar ve CLI gövdeleri karşılaştırılır.
  Yalnız skorlar için mutlak `1e-6` toleransı vardır. SDK'nin sabitlenmiş 2.3.0
  satır ayrıştırıcısı gözlemlenerek gelen JSON-RPC satırları yol etiketleriyle saklanır;
  ürün koduna patch uygulanmaz. Sunucu stderr'i ayrı kaydedilir. `ps` veya POSIX
  süreç araçları kullanılmaz; `tools/smoke_mcp.py` çağrılmaz.

## Kanıt dosyası ve yorumlama

`report_schema_version: "1.0"` raporu her adımdan sonra güncellenir. Başarısız
koşuda mevcut işlemler, loglar ve traceback korunur; `status: "failed"` geçer
sonuç sayılmaz. Her kontrolün UTC zamanı ve her ürün komutunun tam argv'si,
çalışma dizini, başlangıç/bitişi, süresi, exit code'u, stdout/stderr ve JSON
gövdesi bulunur. Geçici arşiv/indeks daha sonra silinir; fixture metni ve ham
bayt hash'i raporda kalır. Dosya/import/RECORD kontrolleri bellekteki gerçek
yollarla yapılır; her `save()` öncesi proje, temiz venv, model ve geçici çalışma
kökleri `<PROJECT>`, `<CLEAN_ENV>`, `<MODEL_DIR>` ve `<SMOKE_TEMP>` etiketlerine
dönüştürülür. İç içe gövdeler, stdout/stderr, `file:///` URL'leri, JSON-RPC
satır/metinleri ve traceback dahil tüm string alanları aynı eşlemeyi kullanır.
Windows ters eğik çizgileri, JSON içinde kaçırılmış yollar ve Unicode NFC/NFD
biçimleri kapsanır. Bu dışa aktarma, gerçek yollar üstünde yapılmış kontrol
sonucunu değiştirmez. Kurulum/indirme loglarının yayımlanabilir kopyalarındaki
yol redaksiyonu çağıranın ayrı sorumluluğudur.

Raporda OS, mimari, Python/executable/prefix, tüm kurulu bağımlılık sürümleri,
dağıtım sürümü, izole import modül sürümü/konumu, wheel hash'i, kaynak commit'i,
kurulu paket dosya hash'leri, helper hash'i, model revision/dosya hash'leri,
kanonik şema gövdeleri/hash'i ve MCP initialize/araç/protokol kayıtları bulunur.
Çalışma sonunda kurulu paket dosyalarının değişmediği yeniden kontrol edilir.

Helper ağsız E5 CPU akışını doğrular; offline ortam değişkenleri kullanılır.
Venv'in gerçekten yeni oluşturulduğu, kurulum ve model edinme adımlarının
başarısı dış loglarla kanıtlanır. Yerel cache veya eski venv varlığı temiz kurulum
yerine geçmez. K18 ve K19 her biri kendi gerçek ortam kaydıyla değerlendirilir.

Bu küçük fixture, final 60 sorguluk kalite kabulü, RAM/boşta işçi yaşam döngüsü,
her dosya sistemi/izin senaryosu veya gerçek ajan araç seçimi değildir. P05
ayarları/üretim kodu daha sonra değişirse platform kaydı yeni nihai adayla
ilişkilendirilir; etkilenmiş kontroller aynı adayda yeniden yürütülür.

**Bu belgenin hazırlanma durumu:** Helper geliştirme ve ucuz mantık/sözdizimi
kontrolleri platform kabulünün yerini tutmaz. Gerçek Mac ARM64 ve Windows x64
koşularının sonuçları ayrı artefaktlarla kaydedilecektir.

## Mac ARM64 gerçek koşu kaydı

0.2.0 wheel yeni ve boş bir sanal ortama kuruldu; bağımlılıklar ağdan edinildi
ve `pip check` geçti. Sabit model yeni hedefe açık `--download` ile indirildi,
ayrı `--verify-only` başarılı tamamlandı. Geliştirme/araştırma kurulumu
kullanılmadan `-I` ile gerçek CLI ve MCP koşusunda **114/114 kontrol geçti**.

[Ürün koşusu](../../artifacts/platform/mac-arm64/product-smoke.json),
[temiz kurulum](../../artifacts/platform/mac-arm64/clean-install.json),
[model edinme](../../artifacts/platform/mac-arm64/model-acquisition.json) ve
[yayımlanan dosya hash kataloğu](../../artifacts/platform/mac-arm64/evidence-export.json)
birlikte incelenir. Ham yerel kurulum kayıtları korunur; Git export'unda
makineye bağlı proje/ortam/model yolları etiketlenir. pip metadata'sında
sürüm, bağımlılık ve indirme hash bilgileri tutulur; uzun paket açıklamaları
yayımlanan rapordan çıkarılır.

Windows x64 koşusu da başarılı tamamlandı. [Gerçek Windows koşusu](https://github.com/yigitbstnci/kaynak-arama/actions/runs/47994294983)
ayrı ortamda yürütüldü; ham artifact ayrıca indirildi ve incelendi.

Mac kanıtı yazardan bağımsız high inceleyici tarafından denetlendi: 114
kontrol, wheel→kurulu RECORD/import, bağımlılık sürümleri, yeni modelin 10
dosya/1.134.534.380 bayt hash zinciri ve JSON-RPC/ham metin eşitliği tutarlı
bulundu. Yerel ham ve yayımlanan dokuz dosyanın export katalog hash'leri
eşleşti; Mac koşusunda kabul engeli bulunmadı. Windows kanıtı aşağıda ayrıca kaydedilir.

## Windows x64 gerçek koşu kaydı

Windows Server 2025 / AMD64, Python 3.13.17 üzerinde yeni venv'e wheel kurulumu,
`pip check`, yeni model dizinine açık indirme ve ayrı doğrulama tamamlandı.
Gerçek kurulu CLI/MCP akışında **114/114 kontrol geçti**. Kaynak aday commit'i
`773fc70b418754562de6ad48883eb40c4ba9c6ae`; iş akışı exact head'i checkout etti.

[Ürün koşusu](../../artifacts/platform/windows-x64/product-smoke.json),
[zaman damgalı job logu](../../artifacts/platform/windows-x64/workflow-job.log),
[kurulum raporu](../../artifacts/platform/windows-x64/pip-install-report.json) ve
[artifact/export kimlikleri](../../artifacts/platform/windows-x64/evidence-export.json)
birlikte tutulur. GitHub artifact ZIP SHA256 değeri API kaydıyla eşleşti.
Windows wheel ZIP hash'i farklıdır; içindeki 12 ürün dosyasının baytları Mac
wheel'i ve P04 kaynaklarıyla birebir aynıdır. Dağıtım, modül sürümü,
RECORD/import ve model manifesti bağımsız incelemede tutarlı bulundu.

Bu iki kayıt 0.2.0 ürün kaynakları için Mac ARM64 ve Windows x64 temiz kurulum
kanıtıdır. Python 3.13'ün kaydedilen patch sürümleri çalıştırıldı; bütün Python
sürümlerinin veya işletim sistemi sürümlerinin test edildiği iddia edilmez.
Kalite, maliyet ve gerçek ajan demosu kapıları ayrı kalır.
