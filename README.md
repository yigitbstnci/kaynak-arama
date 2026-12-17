# Kaynak Arama

[Türkçe](README.md) · [English](README.en.md)

Türkçe bir soru sorduğunuzda yanıt İngilizce bir notta kalmış olabilir. **Kaynak Arama**, bilgisayarınızdaki Markdown (`.md`) ve düz metin (`.txt`) arşivlerinde anlam benzerliğine göre tamamen yerel arama yapar. Her sonuçta dosya yolunu, birebir alıntıyı, geçerlilik durumunu ve modelin seçtiği kısa yanıt adayını gösterir. API anahtarı gerekmez; belgeleriniz bilgisayarınızdan çıkmaz.

## Özellikler

- **Türkçe ve İngilizce çapraz dilli arama:** `multilingual-e5-base` ile yerel kalıcı vektör indeksi (SQLite).
- **Doğrulanabilir alıntılar ve kısa yanıt adayı:** `xlm-roberta-base-squad2` ile yanıt seçimi, ham dosya SHA-256 özeti ve birebir Unicode ofsetleri.
- **Tarihli geçerlilik (`--as-of`):** YAML frontmatter veya yan metadata ile `active`, `future`, `expired`, `superseded`, `unknown` ayrımı.
- **Preserve çift dilli arama (isteğe bağlı):** Özgün ret kararını koruyarak Türkçe sorgularda yerel İngilizce yedek arama ([docs/PRESERVE.md](docs/PRESERVE.md)).
- **MCP sunucusu ve salt okunur bağlantı yardımcısı:** Claude Desktop, Cursor, Codex ve VS Code için hazır yapılandırma üreten `kaynak-arama connect` ([AGENT_KURULUM.md](AGENT_KURULUM.md)).

## Kurulum

Python **3.12** veya **3.13** gerekir. İlk kurulumda iki açık model (toplam ~2,25 GB) Hugging Face üzerinden indirilir ve SHA-256 özetleriyle doğrulanır; sonrasında arama tamamen çevrimdışı çalışır.

### Seçenek 1: Paket olarak kur (`pipx` / `uv` / `pip`)

```sh
pipx install "git+https://github.com/yigitbstnci/kaynak-arama.git"
# veya uv ile:
uv tool install "git+https://github.com/yigitbstnci/kaynak-arama.git"
```

> Linux ve Windows'ta daha küçük CPU-only PyTorch kurulumu için kurulum öncesi `pip install torch --index-url https://download.pytorch.org/whl/cpu` veya aşağıdaki taşınabilir kurucuyu kullanabilirsiniz.

Paket kurulumunda ayarlar, modeller ve indeksler varsayılan olarak `~/.kaynak-arama/` altında tutulur (`--config` veya `KAYNAK_ARAMA_CONFIG` ile değiştirilebilir):

```sh
kaynak-arama setup --demo --download-models
kaynak-arama search "Atlas projesi 2025'te hangi veritabanını seçti?"
```

### Seçenek 2: Tek komutla klasör içi taşınabilir kurulum

Depoyu veya [GitHub Releases](https://github.com/yigitbstnci/kaynak-arama/releases) taşınabilir ZIP paketini açın ve klasörde çalıştırın (yalnız bu klasör içine `.venv` ve `.kaynak-arama` kurar):

**macOS / Linux** (veya macOS'ta `Kur.command` dosyasına çift tıklayın):

```sh
python3 kurulum.py --demo --yes
python3 calistir.py search "Atlas projesi 2025'te hangi veritabanını seçti?"
```

**Windows PowerShell** (veya `Kur.ps1` çalıştırın):

```powershell
py -3.13 kurulum.py --demo --yes
py -3.13 calistir.py search "Atlas projesi 2025'te hangi veritabanını seçti?"
```

## Kendi dosyalarınızda arama

Notlarınızın bulunduğu klasörü vererek kendi arşivinizi indeksleyin. Alt klasörlerdeki UTF-8 `.md` ve `.txt` dosyaları okunur; kaynak dosyalarınız asla değiştirilmez.

```sh
kaynak-arama setup --archive "/notlarimin/tam/yolu" --reconfigure
kaynak-arama search "Veritabanı seçimini neden değiştirdik?"
```

Dosya eklediğinizde, düzenlediğinizde veya sildiğinizde indeksi artımlı olarak güncelleyin:

```sh
kaynak-arama update
```

Belirli bir tarih için geçerlilik değerlendirmesi yapın:

```sh
kaynak-arama --json search "Atlas hangi veritabanını kullanıyor?" --as-of 2027-01-01
```

*(Taşınabilir kurulumda `kaynak-arama` yerine `python3 calistir.py` yazın.)*

## Dil modelleriyle (MCP) kullanım

Claude Desktop, Cursor, Codex veya VS Code için hedef dosya yolunu ve kopyala-yapıştır yapılandırma bloğunu **harici hiçbir dosyaya yazmadan** görebilirsiniz:

```sh
kaynak-arama connect claude-desktop
kaynak-arama connect cursor --project "/proje/yolu"
kaynak-arama connect codex
kaynak-arama connect vscode --project "/proje/yolu"
```

Ayrıntılar için [MCP bağlantı kılavuzu](AGENT_KURULUM.md) ve [docs/MCP.md](docs/MCP.md) belgelerine bakın.

## Belgeler

- [Belgeler dizini](docs/README.md)
- [Kullanım ve tarih bilgisi](docs/KULLANIM.md)
- [Kurulum ve CLI referansı](docs/KURULUM.md) · [Sorun giderme](docs/KOLAY_KURULUM.md)
- [Preserve çift dilli araması](docs/PRESERVE.md)
- [Mimari ve sınırlar](docs/MIMARI_VE_SINIRLAR.md) · [Yöntem ve deney özeti](docs/PROJE.md)
- [Katkıda bulunma](CONTRIBUTING.md) · [Değişiklik günlüğü](CHANGELOG.md)

## Yol haritası (v1.1+)

- `.pdf` ve `.docx` belge formatı desteği
- Yerel Web arayüzü (`127.0.0.1` üzerinde tarayıcıdan arama ve alıntı önizleme)
- Çoklu arşiv / koleksiyon yönetimi ve otomatik dosya izleme (`watch`)
- Apple Silicon (MPS) ve CUDA donanım hızlandırma (CPU geri dönüşüyle)

## Lisans ve model kaynakları

Ürün kodu [MIT Lisansı](LICENSE) ile dağıtılır. Runtime'da indirilen açık modellerin lisans ve kaynak atıfları [NOTICE](NOTICE) dosyasında yer alır. 0.4.0 akademik araştırma ve değerlendirme arşivi Git geçmişinde [`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketiyle korunmaktadır.
