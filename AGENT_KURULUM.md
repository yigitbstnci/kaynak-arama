# Bir dil modelinden arama yapmak

Terminalden arama yapmak için [normal kurulum](README.md) yeterli. Model Context Protocol (MCP) destekleyen bir uygulama kullanıyorsanız aynı arşivi sohbet içinden de arayabilirsiniz.

## Bağlantıyı kurma

```sh
python3 calistir.py --json doctor
python3 calistir.py --json agent-config
```

Windows’ta `python3` yerine `py -3.13` veya `py -3.12` yazın. İlk komut `ready` döndürdüğünde ikinci komutun ürettiği `mcpServers` kaydını uygulamanızın MCP ayarlarına ekleyin. Kayıtta Python ve yapılandırma dosyasının bu bilgisayardaki yolları bulunur. Kurulumu taşırsanız bağlantıyı yeniden oluşturun.

Codex kullanıyorsanız `python3 calistir.py agent-config --format codex` komutu proje ayarlarına eklenebilecek TOML metnini gösterir. İsterseniz kullanım yönergesini de çalışacağınız projeye kopyalayabilirsiniz.

```sh
python3 calistir.py install-skill --project "/tam/yol/proje"
```

Bu komut [kullanım yönergesini](src/kaynak_arama/agent_skill/SKILL.md) yalnızca seçilen projeye kurar. Mevcut bir yönergeyi değiştirmek istiyorsanız önce farkları inceleyin, ardından komuta `--replace` ekleyin.

Arama modelleri yerel çalışır. Bağladığınız uygulama, araçlardan dönen alıntıları, dosya yollarını ve okuduğu metinleri kendi dil modeli sağlayıcısına iletebilir.

## İlk deneme

Örnek arşiv seçiliyken uygulamanıza şu soruyu yöneltin.

> Chivas USA hangi sezonun ardından uzaklaştırıldı? Kaynak Arama ile bulduğun cümleyi ve dosyanın yolunu göster.

Uygulama `start_search` ile bir oturum açar. İlk sonuç soruyu yanıtlıyorsa `finish_search` ile gerekçesini kaydeder. Bu örnekte kaynakta “2014 MLS sezonunun ardından” ifadesi geçer.

İkinci denemede “Los Angeles’a ikinci MLS takımının dönmesi hangi yıla planlanmıştı ve takımın adı neydi?” diye sorun. İlk kaynak yıl bilgisini veriyor, takımın adını vermiyor. Uygulama gerekirse `read_source` ile kaynağı açıp alıntıdaki “Los Angeles” ifadesiyle eksik olan takım adını birleştirir. `continue_search` yalnızca bu kısa sorguyu arar. Aynı kaynaklar tekrar gelirse oturum durur. Dil modeli son yanıtta hangi kısmın eksik kaldığını açıklar.

## Hangi çağrı ne yapar?

| MCP aracı | Terminal karşılığı | İşlev |
|---|---|---|
| `preserve_search` | `preserve-search` | [Preserve](docs/PRESERVE.md) ile özgün ret kararını korur. Türkçe sorguda en fazla iki arama kullanır. |
| `search_sources` | `search` | Tek sorguyla dosyaları ve kısa yanıt adayını getirir. |
| `read_source` | `read-source` | Kimliği verilen kaynağın güncel metnini okur. |
| `start_search` | `start-search` | Birinci aramayı yapar ve oturum kimliği verir. |
| `continue_search` | `continue-search` | Alıntıyı ve dosya sürümünü doğrulayıp ikinci aramayı yapar. |
| `finish_search` | `finish-search` | Dil modelinin değerlendirmesini ve gerekçesini kaydeder. |
| `get_search_session` | `search-session` | Oturumun sorgularını, alıntılarını ve durma nedenini gösterir. |
| `list_search_sessions` | `search-sessions` | Yanıt yarıda kaldığında son oturumları bulur. |

Bir oturumda en fazla iki arama yapılır. Tek başına `search` komutu ikinci aramayı başlatmaz. Her sorgunun ayrı bir `best_answer` değeri vardır. Dil modelinin son değerlendirmesi `trace.assessment` içinde yer alır.

Sorgular ve kaynak alıntıları yerel `.kaynak-arama/search-sessions/sessions.sqlite3` dosyasında kalır. İlk çağrı zaman aşımına uğrarsa yeni bir oturum açmadan önce `search-sessions` ile durumunu kontrol edin. Bir deneme hata verirse de arama sayısına dahildir.

[JSON şemaları](schemas/e03/tools.json) · [Dosyalar ve tarihler](docs/KULLANIM.md)
