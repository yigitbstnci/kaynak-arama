# Yerel MCP stdio kullanımı — 0.4.0

Kaynak Arama, Model Context Protocol (MCP) üzerinden yerel stdio sunucusu sunar.
Güncel **`0.4.0`** sunucusu ([evidence/mcp.py](../src/kaynak_arama/evidence/mcp.py))
sekiz araçla arama, kısa yanıt adayı, geçerlilik tarihi, iki aramalı oturum ve
Preserve çift dilli aramasını sağlar. Hızlı ajan bağlantısı için
[AGENT_KURULUM.md](../AGENT_KURULUM.md) rehberini izleyin.

## 1. Sunucuyu başlatma (`0.4.0` — önerilen)

Önce [kurulum](KURULUM.md) ile arşivi indeksleyip `doctor` kontrolünü geçin:

```sh
python3 calistir.py --json doctor
python3 calistir.py --json agent-config
```

`agent-config` komutu host'un MCP ayarlarına doğrudan eklenebilecek yapılandırmayı üretir:

```json
{
  "mcpServers": {
    "kaynak-arama": {
      "command": "/tam/yol/kaynak-arama/.venv-e03/bin/python",
      "args": [
        "-B", "-m", "kaynak_arama.evidence.app",
        "--config", "/tam/yol/kaynak-arama/.kaynak-arama/config.json",
        "mcp"
      ]
    }
  }
}
```

Bağımsız giriş noktası olarak `kaynak-arama-e03-mcp` / `python -m kaynak_arama.evidence.mcp`
de kullanılabilir:

```sh
.venv-e03/bin/python -m kaynak_arama.evidence.mcp \
  --index "/tam/yol/indeks" \
  --qa-model-dir "/tam/yol/qa-model" \
  --model-dir "/tam/yol/e5-model" \
  --translation-model-dir "/tam/yol/tr-en-model" \
  --idle-timeout-seconds 300
```

| Başlangıç seçeneği | Davranış |
|---|---|
| `--index` | Zorunlu kalıcı indeks dizini (`app mcp` bunu `config.json`'dan okur). |
| `--qa-model-dir` | Sabit XLM-R QA modeli dizini. |
| `--model-dir` | Sabit E5-base dizini (verilmezse `KAYNAK_ARAMA_MODEL_DIR` veya varsayılan önbellek). |
| `--translation-model-dir` | İsteğe bağlı Preserve Marian çeviri modeli dizini. |
| `--idle-timeout-seconds` | Son model çağrısından sonra yüklü E5/QA/Marian modellerinin bellek referanslarını boşaltma süresi (varsayılan `300` sn; `0` ile kapatılır). |

Tanı mesajları `stderr`'e, MCP JSON-RPC mesajları `stdout`'a yazılır. `stdin`
kapanınca sunucu temiz şekilde çıkar.

## 2. Sekiz MCP aracı (`0.4.0`)

Tüm giriş/çıkış JSON Schema Draft 2020-12 tanımları [schemas/e03/tools.json](../schemas/e03/tools.json)
içindedir.

| Araç | Model yükler mi? | İşlev |
|---|---|---|
| `start_search` | Evet (E5 + QA) | Standart aramada başlangıç noktası; en fazla 2 aramalı oturum açar, `as_of` tarihini değerlendirir. |
| `continue_search` | Evet (E5 + QA) | Doğrulanmış literal alıntılı `bridge` (`entity` + `missing_information`) ile en fazla tek ek arama yapar. |
| `finish_search` | Hayır | Host LLM değerlendirmesini (`sufficient`/`insufficient`/`uncertain`) ve gerekçesini oturuma kaydeder. |
| `get_search_session` | Hayır | Oturumun sorgularını, alıntılarını, okumalarını ve durma nedenini okur. |
| `list_search_sessions` | Hayır | Timeout veya kesinti sonrası son oturumları ve `pending`/`failed` durumlarını listeler. |
| `search_sources` | Evet (E5 + QA) | Oturumsuz tek arama yapar; ilk 5 dosya, alıntılar, geçerlilik ve `best_answer` döndürür. |
| `preserve_search` | Evet (E5 + QA + Marian) | [Preserve](PRESERVE.md): özgün ret kararını korur; `language` (`tr`, `en` veya `auto`) ile çift dilli yeniden sıralama yapar. |
| `read_source` | Hayır | Bilinen `source_id` için güncel dosyayı okur (`current`/`changed`/`missing`); `session_id` verilirse kanıt günlüğüne işler. |

Araç çağrıları model erişimini seri kilitle yürütür; modelsiz okuma/günlük araçları
(`read_source`, `get_search_session`, `list_search_sessions`) model yüklemez ve
boşta kalma zamanlayıcısını sıfırlamaz.

## 3. Hata ve boşta bellek davranışı

Geçerli bir araç çağrısının çalışma hatasında `isError: true` ve ortak hata gövdesi
döner (`INVALID_ARGUMENTS`, `INVALID_QUERY`, `INVALID_SOURCE_ID`, `SOURCE_NOT_FOUND`,
`INDEX_NOT_FOUND`, `SNAPSHOT_CHANGED`, `INVALID_BRIDGE`, `SESSION_FINISHED`,
`MODEL_NOT_FOUND` vb.). Çıktılar hem `structuredContent` hem de metin `content`
bloğunda birebir aynı JSON olarak sunulur.

İlk model çağrısı E5 ve QA'yı (ve Preserve'de gerekirse Marian'ı) tembel yükler;
ardışık sıcak aramalar aynı yüklü modelleri kullanır. `--idle-timeout-seconds`
süresi boyunca yeni model çağrısı gelmezse sunucu modellerin bellek referanslarını
serbest bırakır ve hafif MCP süreci açık kalır; sonraki arama modelleri yeniden yükler.

## 4. Çekirdek 2 araçlı MCP sunucusu (`v1.0` sözleşme)

Yalnızca E5 dosya sıralaması (`search_sources`) ve `read_source` gerektiren hafif
entegrasyonlar için `0.2.0` çekirdek sunucusu (`kaynak-arama-mcp` /
`python -m kaynak_arama.mcp_server`) ayrı bir işçi süreci ([worker.py](../src/kaynak_arama/worker.py))
ve `1.0` şemalarıyla ([schemas/README.md](../schemas/README.md)) korunur:

```sh
.venv-e03/bin/python -m kaynak_arama.mcp_server --index "/tam/yol/indeks" --model-dir "/tam/yol/e5-model" --idle-timeout-seconds 300
```

## 5. SDK, protokol ve doğrulama

Adaptörler resmi Python SDK **`mcp==2.3.0`** (modern `2026-07-28` ve `2025-11-25`
el sıkışmaları) üzerine kuruludur. MCP testleri:

```sh
PYTHONPATH=src:.:tests .venv-e03/bin/python -B -m unittest discover -s tests -p "test_*mcp*.py" -v
PYTHONPATH=src:.:tests .venv-e03/bin/python -B -m unittest discover -s tests -p "test_context_transport.py" -v
```

Gerçek kurulu CLI/MCP eşitlik doğrulaması [BAGLAMLI_ARAMA_DOGRULAMA.md](BAGLAMLI_ARAMA_DOGRULAMA.md)
ve [DOGRULAMA_MCP.md](arsiv/DOGRULAMA_MCP.md) kayıtlarındadır.
