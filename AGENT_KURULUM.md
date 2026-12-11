# AI ajan için kurulum ve yönlendirme

Bu rehber, E03 tabanlı 0.4.0 bağlamlı arama ve ayrı `best_answer` çıktısını yeni bir bilgisayarda
kurmak içindir. Özel API anahtarı gerekmez; arama ve QA modeli yerelde çalışır.
Model dosyaları ilk kurulumda Hugging Face'ten indirilir. Kaynak metinleri modele
yerelde verilir; host LLM'nin nerede çalıştığı kendi sağlayıcısına bağlıdır.

## 1. Doğru checkout ve Python

Kullanıcının verdiği depoda çalış. Bu teslim `codex/context-retrieval-improvements`
dalındadır; `main`, E01, E02 ve E03 teslimlerini koru, onları birleştirme.
Mevcut değişiklikleri koru. Python 3.12/3.13 gerekir:

```sh
python3 kurulum.py --check
```

Windows'ta `py -3.13 kurulum.py --check` kullanılabilir. Python eksik veya
uyumsuzsa [resmi indirme sayfasını](https://www.python.org/downloads/) göster;
paket kuruluymuş gibi ilerleme. Sistem Python'una paket kurma.

## 2. Kurulum

Kullanıcı arşiv konumunu vermemişse örneklerle kur:

```sh
python3 kurulum.py --demo --yes
```

Gerçek arşiv verilmişse:

```sh
python3 kurulum.py --archive "/tam/yol/metin-arsivi" --yes
```

Windows'ta başlangıç `py -3.13` olarak değiştirilir. Yol ve soruları subprocess
argüman listesinde ayrı öğeler olarak geçir. Kullanıcının home'unu topluca
indeksleme; seçilen arşivdeki `.md/.txt` dosyaları kapsamdır.
Kurucu `.venv-e03` ortamını ve `.kaynak-arama` yerel verilerini üretir;
`.codex/config.toml`, global skill veya diğer venv'leri değiştirmez.
Model/paket indirmesi zaman alabilir; aynı süreci izle, timeout gözlemiyle ikinci
bir kurucu başlatma. Hata ayrıntısı `.kaynak-arama/kurulum.log` içindedir.

## 3. Gerçek son kontrol

```sh
python3 calistir.py --json doctor
python3 calistir.py --json search "John Wesley kimdir?"
```

İlk komutun `status` alanı `ready` olmalı. İkinci komut gerçek yerel model
çıktısı üretmeli; demo için birden fazla `results`, dosya yolları ve alıntılar
görülür. `best_answer` ayrı alandır; eşiği geçen tekil cevap yoksa `null` olabilir.
Kurulum başarı kaydını model kalitesi veya kişisel arşiv doğrulaması diye sunma.

Arşivi sonradan değiştirmek için `calistir.py setup --archive ... --reconfigure`
kullan; gerekiyorsa mevcut modelleri `--e5-model-dir` ve `--qa-model-dir` ile
göster. Eski indeks ve önceki config korunur. Aynı arşivin dosya değişiklikleri
için `calistir.py update` yeterlidir.

Bu dal eski biçim 1 indeksini otomatik değiştirmez. Kendi yeni kurulumunda
`INDEX_INCOMPATIBLE` varsa `calistir.py index` ile açık yeniden indeksle;
eski E03 indeksini hedef gösterme. Metadata, tarihsel `as_of` ve sınırlı ikinci
arama için [akış kılavuzunu](docs/BAGLAMLI_ARAMA.md) oku. Host önce
`start_search` kullanır, yeterliyse `finish_search` ile durur; eksikse kanıtlı
ara varlıkla yalnız bir `continue_search` çağırır.

## 4. Host bağlantısı ve skill

```sh
python3 calistir.py --json agent-config
python3 calistir.py install-skill --project "/ajanin-calisacagi-proje"
```

İlk komut gerçek Python/config yollarıyla bir `mcpServers` JSON bloğu üretir.
Bunu host'un proje için kullandığı MCP ayarına ekle. Üretilen `command` ve
`args` değerlerini koru; terminalde tırnak birleştirmesiyle yeniden kurma.
İkinci komut skill'i yalnız seçilen projenin `.agents/skills/kaynak-arama/`
klasörüne kopyalar. Mevcut farklı skill'in üzerine izinsiz yazmaz.
Dağıtılan kaynak [SKILL.md](src/kaynak_arama/agent_skill/SKILL.md) dosyasıdır.
Skill kurulumu, host'ta MCP bağlantısının kurulmuş olduğu anlamına gelmez.

Codex için doğrudan TOML çıktısı alınabilir:

```sh
python3 calistir.py agent-config --format codex
```

Üretilen `[mcp_servers.kaynak-arama]` bloğunu, mevcut ayarları koruyarak
kullanıcının seçtiği projenin `.codex/config.toml` dosyasına UTF-8 olarak ekle.
Bu proje kapsamı Codex'te güvenilen projeler içindir. Üretici dosya yazmaz;
global `~/.codex/config.toml` otomatik değiştirilmez. Blok, ilk model yüklemesi
için `tool_timeout_sec = 600.0` içerir; bu bir hız garantisi değildir.
[Resmi MCP rehberi](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
ve [skill keşfi](https://learn.chatgpt.com/docs/build-skills) ayrıntıları açıklar.

Bağlantıdan sonra araç keşfinde `search_sources`, `read_source`, `start_search`,
`continue_search`, `finish_search`, `get_search_session`, `list_search_sessions`
göründüğünü doğrula. Gerçek bir start_search, dönen kimlikle modelsiz okuma ve
yeterliyse finish_search yap. Yalnız config üretimini
bağlantı başarısı diye raporlama. Yeni bir oturumda `$kaynak-arama` ile skill
çağrılabilir; host'a göre otomatik keşif veya yeniden yükleme gerekebilir.

Eski skill kuruluysa içeriği inceleyip `install-skill --project ... --replace`
ile güncelle. Eski skill'in `e03-multi-source-1` beklentisi bu dalın
`e03-context-1` çıktısına uygun değildir. Timeout'ta yeni arama açmadan
list_search_sessions ile kaydı bul. Yerel günlük config yanında
`search-sessions/sessions.sqlite3` içindedir; özel sorgu/alıntı içerebilir.

## Kurulum bittiğinde bildirilecekler

Kullanılan sürüm, kurulu Python/config yolu, indekslenen arşiv, doctor sonucu,
gerçek arama/okuma sonucu ve MCP'nin gerçekten bağlanıp bağlanmadığı kısa ve
açık biçimde belirtilir. `main/e01/e02/e03` korunur; eski rapor/deney/env/model
alanları yeni kurulumun bağımlılığı yapılmaz.
