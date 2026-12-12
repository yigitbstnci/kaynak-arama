# Kaynak Arama

Türkçe ve İngilizce `.md/.txt` arşivlerinde ilgili kaynakları bulur. **E03 tabanlı 0.4.0 sürümü**
birden fazla dosyayı tam yol ve gerçek alıntılarıyla döndürür; seçtiği en iyi
cevap adayını `best_answer` alanında ayrıca gösterir. Kaynaklar arasındaki
bağlantıyı ve nihai cevabı kullandığınız LLM oluşturur.

Başlık/bölüm bağlamını arama temsiline ekler. Host LLM ilk sonucu yeterli
bulursa durur; eksik ilişki için doğrulanmış kısa bir ara bilgiyle en fazla
bir ikinci arama yapabilir. Dosya hash güncelliği ile bildirilen bilgi
geçerliliği ayrı alanlarda döner. [Akış, metadata ve indeks geçişi](docs/BAGLAMLI_ARAMA.md).

## Hızlı başlangıç

Python **3.12 veya 3.13** kurulu olmalı. [Python indir](https://www.python.org/downloads/).
Kurulum hedefleri macOS 14+ Apple Silicon, Windows x64 ve Linux x64'tür.
Bu deponun `codex/context-retrieval-improvements` dalını indirin veya klonlayın:

```sh
git clone --branch codex/context-retrieval-improvements https://github.com/yigitbstnci/kaynak-arama.git
cd kaynak-arama
```

Depo özeldir; GitHub erişiminiz bulunmalıdır. Terminal yerine GitHub'daki
**Code → Download ZIP** seçeneği de kullanılabilir; önce doğru dalı seçin.

| Sistem | Kurulum | Sonraki kullanımlar |
|---|---|---|
| macOS Apple Silicon | `Kur.command` veya `python3 kurulum.py` | `Calistir.command` veya `python3 calistir.py` |
| Windows x64 PowerShell | `powershell -ExecutionPolicy Bypass -File .\Kur.ps1` | `powershell -ExecutionPolicy Bypass -File .\Calistir.ps1` |
| Linux x64 | `python3 kurulum.py` | `python3 calistir.py` |

PowerShell seçeneği yalnız o süreç için geçerlidir; kalıcı execution policy
değişikliği gerekmez. macOS dosya izin vermiyorsa Terminal'de Python komutunu
kullanın. Kurucu metin arşivinizin konumunu sorar; **Enter ile dört örnek
kaynakla** başlayabilirsiniz. Paketleri ayrı `.venv-e03` ortamına kurar,
iki sabit modeli doğrulayarak indirir ve indeksi oluşturur.
Model dosyaları yaklaşık **2,25 GB**; Python paketleri ve indeks ek alan kullanır.
İlk kurulum internet ister. Sonraki arama ve QA yereldir; API anahtarı gerekmez.

Sorularsız örnek kurulum ve ilk arama:

```sh
python3 kurulum.py --demo --yes
python3 calistir.py search "John Wesley kimdir?"
```

Windows'ta `python3` yerine `py -3.13` kullanılabilir.

## Kendi arşiviniz ve ajan bağlantısı

```sh
python3 kurulum.py --archive "/metin-arsivinizin/tam/yolu" --yes --reconfigure
python3 calistir.py --json doctor
python3 calistir.py --json search "Sorunuz"
python3 calistir.py --json start-search "Sorunuz" --as-of 2026-12-12
python3 calistir.py update
python3 calistir.py --json agent-config
python3 calistir.py agent-config --format codex
python3 calistir.py install-skill --project "/ajan-projeniz"
```

`update` dosya değişikliklerini indekse işler. Var olan kurulumdan farklı bir
arşive geçerken `--reconfigure` ekleyin; eski indeks korunur.
`agent-config` gerçek yollarla hazır MCP yapılandırması üretir. Kullanım
skill'i yalnız seçtiğiniz projeye kurulur. Ayrıntılı, adım adım
[ajan kurulum kılavuzunu](AGENT_KURULUM.md) takip edebilirsiniz.
Hata durumunda [sorun giderme](docs/KOLAY_KURULUM.md) rehberini ve
`.kaynak-arama/kurulum.log` dosyasını kullanın.

## Çıktıyı doğru okuyun

- `results`: en fazla beş farklı kaynak; `path`, `relative_path`, alıntılar ve
  kaynak başına QA değerlendirmesi. Tamamlayıcı adaylar QA eşiğinin altında
  kalsa da korunur.
- `best_answer`: E03'ün seçtiği kısa cevap adayı ve kaynağı; eşik geçilmezse `null`.
- Alıntılar indeks snapshot'ına aittir. `read_source`, güncel dosyanın
  `current/changed/missing` durumunu verir. Puanlar doğruluk yüzdesi değildir.
- `validity`, isteğe bağlı tarih/yerine-geçme beyanını seçilen `as_of` tarihinde
  açıklar; tarih yoksa unknown. Dosyanın current olması bilginin geçerli
  olduğunu kanıtlamaz. Gelecekteki plan bugün geçerli karar değildir.
- Oturumda `answer_query`, son başarılı `best_answer` adayının sorusudur;
  `trace.steps` her hopu, `evidence_sources` ayrı gözlemleri korur.

E03 QA yanlış kabul/ret verebilir. Nihai cevap kaynaklarla doğrulanmalıdır;
yalnız getirilen kaynaklarda destek olmaması bütün arşivde yokluk değildir.
Bu sürümün MCP oturumu modelleri çıkışa kadar tutar; main'deki 300 saniye
boşta kapanan işçi politikası E03 girişine taşınmamıştır.

## Sürümler ve geliştirme geçmişi

`main`, E01, E02 ve E03 ayrı dallarda korunur. Bu dal **0.4.0 bağlam ve arama
akışı** içindir; E03 0.3.0 tabanı ve main'deki kabul edilmiş 0.2.0 aynı kalır.
[Sürüm ve sunum haritası](docs/SURUMLER_VE_GECMIS.md) dört aşamayı, raporları
ve eski deney kayıtlarını gösterir. [E03 deney raporu](experiments/decision_model/LOCAL_RESULTS.md)
önceki ölçümlerin kapsam ve sınırlarını korur; yeni paket bu sonuçların yeni
bir kalite deneyi olduğunu iddia etmez.
[Yeni kurulum doğrulamaları](docs/TASINABILIR_KURULUM_DOGRULAMA.md) ayrı kayıtlıdır.
[0.4.0 doğrulama kaydı](docs/BAGLAMLI_ARAMA_DOGRULAMA.md) bağlam, sınırlı
ikinci arama, tarih metadata'sı ve yeni platform kontrollerini içerir.

Kod ve testler `src/` ve `tests/` altında; önceki belgeler, protokoller ve
kanıtlar `docs/`, `experiments/`, `artifacts/` alanlarında saklanır. Eski
[teknik kurulum](docs/KURULUM.md) ve [0.2.0 kabul sonuçları](docs/NIHAI_SONUCLAR.md)
tarihsel sürüme aittir. Ortak kurallar [AGENTS.md](AGENTS.md) içindedir.

E5-base lisansı MIT, QA modeli CC-BY-4.0, örnek XQuAD verisi CC-BY-SA-4.0'dır;
paket bu atıf/köken kayıtlarını içerir. Veri/model lisansları ürün koduna
otomatik uygulanmaz; kullanıcı adına yeni kod lisansı seçilmemiştir.
