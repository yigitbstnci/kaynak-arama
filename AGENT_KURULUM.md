# Bir dil modelinden arama yapmak (MCP)

Terminalden arama yapmak için [normal kurulum](README.md) yeterli. Model Context Protocol (MCP) destekleyen bir uygulama (Claude Desktop, Cursor, Codex, VS Code vb.) kullanıyorsanız aynı arşivi sohbet içinden de arayabilirsiniz.

## Bağlantıyı kurma

Önce kurulumun hazır olduğunu doğrulayın, ardından kullandığınız istemci için salt okunur bağlantı komutunu çalıştırın:

```sh
kaynak-arama --json doctor
kaynak-arama connect claude-desktop
```

Desteklenen istemciler: `claude-desktop`, `cursor`, `codex`, `vscode`. Proje düzeyinde yapılandırma için `cursor`, `codex` ve `vscode` ile `--project "/tam/yol/proje"` verebilirsiniz:

```sh
kaynak-arama connect cursor --project "/tam/yol/proje"
kaynak-arama connect codex --project "/tam/yol/proje"
kaynak-arama connect vscode --project "/tam/yol/proje"
```

`connect` komutu **harici hiçbir dosyaya yazmaz**; işletim sisteminize göre hedef dosya yolunu ve kopyala-yapıştır JSON/TOML bloğunu gösterir. Makine-okunur çıktı için `--json`, ham genel JSON için `kaynak-arama --json agent-config` kullanabilirsiniz.

*(Taşınabilir kurulumda `kaynak-arama` yerine `python3 calistir.py` veya Windows'ta `py -3.13 calistir.py` yazın.)*

İsterseniz kullanım yönergesini (agent skill) de çalışacağınız projeye kopyalayabilirsiniz:

```sh
kaynak-arama install-skill --project "/tam/yol/proje"
```

Bu komut [kullanım yönergesini](src/kaynak_arama/agent_skill/SKILL.md) yalnızca seçilen projeye kurar. Mevcut bir yönergeyi değiştirmek istiyorsanız önce farkları inceleyin, ardından komuta `--replace` ekleyin.

Arama modelleri yerel çalışır. Bağladığınız uygulama, araçlardan dönen alıntıları, dosya yollarını ve okuduğu metinleri kendi dil modeli sağlayıcısına iletebilir.

## İlk deneme

Demo arşivi seçiliyken uygulamanıza şu soruyu yöneltin:

> Atlas projesi 2025'te hangi veritabanını seçti? Kaynak Arama ile bulduğun cümleyi ve dosyanın yolunu göster.

Uygulama `start_search` ile bir oturum açar. İlk sonuç soruyu yanıtlıyorsa `finish_search` ile gerekçesini kaydeder.

İki adımlı bir deneme için şu soruyu sorun:

> Atlas projesini yürüten araştırma grubu hangi yılda kuruldu?

İlk kaynak (`proje-atlas-ozet.md`) grubun adının **Poyraz** olduğunu gösterir ancak kuruluş yılını vermez. Uygulama `continue_search` ile doğrulanan `"Poyraz"` alıntısını kullanarak ikinci aramayı yapar ve `poyraz-grubu-notu.md` içinden 2021 bilgisini bulur.

## Hangi çağrı ne yapar?

| MCP aracı | Terminal karşılığı | İşlev |
|---|---|---|
| `preserve_search` | `preserve-search` | [Preserve](docs/PRESERVE.md) ile özgün ret kararını korur. Türkçe sorguda en fazla iki arama kullanır. |
| `search_sources` | `search` | Tek sorguyla dosyaları ve kısa yanıt adayını getirir. |
| `read_source` | `read-source` | Kimliği verilen kaynağın güncel metnini modelsiz okur. |
| `start_search` | `start-search` | Birinci aramayı yapar ve oturum kimliği verir. |
| `continue_search` | `continue-search` | Alıntıyı ve dosya sürümünü doğrulayıp ikinci aramayı yapar. |
| `finish_search` | `finish-search` | Dil modelinin değerlendirmesini ve gerekçesini kaydeder. |
| `get_search_session` | `search-session` | Oturumun sorgularını, alıntılarını ve durma nedenini gösterir. |
| `list_search_sessions` | `search-sessions` | Yanıt yarıda kaldığında son oturumları bulur. |

Bir oturumda en fazla iki arama yapılır. Tek başına `search` komutu ikinci aramayı başlatmaz. Her sorgunun ayrı bir `best_answer` değeri vardır. Dil modelinin son değerlendirmesi `trace.assessment` içinde yer alır.

Sorgular ve kaynak alıntıları yapılandırma klasörünün yanındaki `search-sessions/sessions.sqlite3` dosyasında kalır. İlk çağrı zaman aşımına uğrarsa yeni bir oturum açmadan önce `search-sessions` ile durumunu kontrol edin.

[JSON şemaları](schemas/e03/tools.json) · [Dosyalar ve tarihler](docs/KULLANIM.md) · [MCP teknik ayrıntıları](docs/MCP.md)
