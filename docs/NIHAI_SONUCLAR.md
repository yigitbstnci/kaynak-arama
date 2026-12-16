# 0.2.0 teslim adayı — güncel sonuç ve eksikler

**Durum: K01–K22 teknik kabulü geçti.** P01–P07 main üzerinde incelenip
birleştirildi. P08 gerçek ajan ve teslim paketinin yazardan bağımsız
[son incelemesi](../artifacts/delivery/independent-review.json) tamamlandı;
kabulü engelleyen açık bulgu yok. Önceki kullanım kotası hatası ve ilk
checker hatası geçmiş kayıtlarda korunur. Son head CI ve gerçek birleştirme
[PR #14](https://github.com/yigitbstnci/kaynak-arama/pull/14) üzerinden izlenir.

Yetkili kriterlerin başlangıç tanımı [KABUL_VE_TESLIM.md](arsiv/KABUL_VE_TESLIM.md)
içindedir. Aşağıdaki tablo güncel kanıt ve kabul durumunu ayırır. Tam ürünün
başarısı ilk CLI diliminin veya hazırlık dosyalarının tamamlanması değildir.

## Ürün ve kanıt kimliği

Kurulabilir ürün **kaynak-arama 0.2.0**, pinned E5-base/CPU'dur. Paket aralığı
Python `>=3.12,<3.14`; gerçek temiz platform koşuları Mac ARM64/Python 3.13.0
ve Windows x64/Python 3.13.17'dir. Kalite, maliyet ve demo aynı 12 runtime
kaynak/resource dosyasını kullanır; farklı dokümantasyon/araç commit'leri,
farklı runtime olarak sunulmaz. 12 dosyanın hash'leri iki kurulu platform
paketiyle birebir karşılaştırıldı. Paket/kanıt bağları
[son paket manifestinde](../artifacts/delivery/final-manifest.json), son
kurulum örneği kontrolleri [paket kaydında](../artifacts/delivery/package-check.json)
tutulur. Manifest kendi kendisini veya henüz oluşmamış final kabul commit'ini
hash'lemez.

| Kanıt grubu | Kaynak kimliği / kapsam |
|---|---|
| İlk dilim | Tarihsel 0.1.0; PR #9. 52 test, 6 gerçek E5 CLI işlemi. Sonraki aynı davranışlar güncel 134 testte yeniden kontrol edildi. |
| MCP/worker | 0.2.0; PR #10. Gerçek stdio, 59 kontrol, varsayılan 300 saniye idle ve generation 2 yeniden yükleme. Ham dağıtım metadata ayrılığı raporda korunur. |
| İki platform | PR #11. Mac ve gerçek Windows CI: 114'er kontrol; wheel ZIP hash'i farklı, içindeki 12 paket dosyası aynı. |
| Kalite | PR #12. Raw commit `20d6b735743afcca41394a6f029dd3d5a1264fc5`; freeze ve runtime hash bağı raporda. Seen XQuAD final 60/60; tarihsel panel ayrı 120/120. |
| Maliyet | PR #13; main squash `d02243532b122617d07b995da1368c7c6bf7cdaf`. Operational commit `d4de0e5839687e6bef3f178de7d2c0dc87f9b0cb`; 48/240/480 gerçek arşiv. |
| Gerçek ajan | Aynı operational commit/runtime. Codex CLI 0.174.0, GPT-6.1 Sol/high, 4 açık XQuAD belgesi, gerçek native search→read, exit 0. Bağımsız son inceleme geçti. |

Eski ham commit/sürüm/ölçüm dosyaları geriye dönük yeniden yazılmadı.
Portable kataloglar ham SHA'ları yayın SHA'larına eşler; yayın kopyaları
operasyonel freeze veya yeni inference kaydı değildir.

## K01–K22 matrisi

| Kriter | Güncel durum | Somut kanıt ve kapsam |
|---|---|---|
| K01 — Kaynak sınırı | Geçti | [Bağımsız davranış matrisi](arsiv/DOGRULAMA_ITERASYON_1.md), [kabul testleri](../tests/test_contract_acceptance.py), [güncel 134 test](../artifacts/iteration-3/unit-tests.json): uzantı, gizli yol, indeks alt ağacı ve kök dışı bağlantı. Kontrollü senaryolardır. |
| K02 — Model/temsil | Geçti | [Sabit model manifesti](../src/kaynak_arama/model_spec.json), [ADR 001](arsiv/ADR_001_CEKIRDEK.md), güncel çekirdek testleri ve [gerçek platform kanıtı](arsiv/PLATFORM_DOGRULAMA.md). Uyumsuz encoder/format/policy açık hata/rebuild. |
| K03 — Kalıcılık | Geçti | Bağımsız ayrı-process indeks yükleme, aynı sonuç ve vektör reuse testi; gerçek CLI/MCP aynı disk indeksinden çalışır. [Test kaydı](../artifacts/iteration-3/unit-tests.txt). |
| K04 — Dosya sıralaması | Geçti | Max parça skoru, eşit ofset/Unicode POSIX yol sırası, en fazla 5 farklı dosya ve az kaynak: [kabul testleri](../tests/test_contract_acceptance.py). Gerçek P07 1.860 sonuç da sıra/tekilleştirme denetiminden geçti. |
| K05 — Kaynak doğruluğu | Geçti | Unicode/CRLF/ham bayt hash'i, kesit/ofset, exact alanları kontrollü testlerde; [tarihsel denetim](../artifacts/quality-preparation/historical-audit.json), [maliyet denetimi](../artifacts/iteration-3/cost-audit.json) ve gerçek iki platform sonuçlarıyla bağlı. |
| K06 — Zayıf eşleşme | Geçti | [Dev-only kalibrasyon ve sınırlar](arsiv/KALITE_SONUCLARI.md). Düşük puan adayları gizlenmez, score olasılık değildir. Yeni indeks varsayılanı uncalibrated; tarihsel cross pozitiflerde 45/60 weak sınırlaması korunur. |
| K07 — Boş/hatalı istek | Geçti | [Çekirdek/CLI kabul](../tests/test_contract_acceptance.py), [gerçek stdio kabul](../tests/test_mcp_acceptance.py), [MCP kanıtı](arsiv/DOGRULAMA_MCP.md): boş arşiv, tür/kimlik, eksik/bozuk indeks ve hata taşıması. |
| K08 — Update doğruluğu | Geçti | Kontrollü ekle/değiştir/sil/rename/parite testleri ve gerçek E5 iki platform güncellemeleri. P07 üç N×üç mutasyon×on sorguda artımlı–taze eşitliği ek gerçek kanıttır. |
| K09 — Vektör reuse | Geçti | Çağrı sayaçlı testler; gerçek P07 değişikliksiz update kaynak encoding 0, tek gövde 1; sıcak sorguda kaynak encoding 0. Reuse sıfır kaynak okuma/yazma anlamına gelmez. |
| K10 — İndeks bütünlüğü | Geçti | [Çekirdek testleri](../tests/test_core.py), [bağımsız ilk inceleme](arsiv/INCELEME_ITERASYON_1.md): rollback, commit öncesi kesilme, ikinci yazar, snapshot ve bozuk/uyumsuz indeks. Bütün güç kesintileri denenmiş sayılmaz. |
| K11 — Modelsiz okuma | Geçti | [MCP raporu](arsiv/DOGRULAMA_MCP.md): current/changed/missing; parent ağır importları engelli; worker'ı uyandırmadan okuma. Keyfi arşiv dışı yol kabul edilmez. |
| K12 — CLI/MCP tutarlılığı | Geçti | Gerçek aynı indeks/sorgu gövdeleri [iki platformda](arsiv/PLATFORM_DOGRULAMA.md) ve P04'te karşılaştırıldı. Sıra/alanlar aynı; sayısal tolerans 1e-6. |
| K13 — Gerçek test istemcisi | Geçti | [MCP ham kaydı](../artifacts/iteration-2/mcp-default-300.json), iki platform stdio initialize/discovery/şema/search/read/hata kontrolleri. Bu test istemcisi K21 ajan seçimi yerine sayılmadı. |
| K14 — İşçi ömrü | Geçti | [Gerçek 300.56049 saniye idle](arsiv/DOGRULAMA_MCP.md), sıcak PID reuse, eski PID çıkışı ve generation 2. Etkin/kuyrukta isteğin korunması [kontrollü worker testlerinde](../tests/test_worker.py) ayrıca doğrulandı. |
| K15 — Veri/etiket | Geçti | [Hazırlık incelemesi](arsiv/HAZIRLIK_DOGRULAMA.md), [etiket manifesti](../evaluation/manifest.json): 240 EN+240 TR; ayrık dev40/seçim40/final60; 560 özgün kayıt kimliği; hash ve aile eşlemesi. |
| K16 — Kalite | Geçti | [Dondurulmuş ürün finali](arsiv/KALITE_SONUCLARI.md): 60/60 farklı sorguda Hit@5, hedef ≥54/60. Seen XQuAD; kör veya kişisel arşiv doğrulaması değildir. |
| K17 — Dil/tarihsel regresyon | Geçti | Aynı dil ve cross dil sonuçları raporlandı; tarihsel 240/235 adaylı dört yön toplam120/120 ayrı panel. 60 sorgunun paydasına eklenmedi. |
| K18 — Mac ARM64 | Geçti | [Gerçek temiz kurulum](arsiv/PLATFORM_DOGRULAMA.md): yeni model edinme, non-editable wheel, 114/114; Python 3.13.0. |
| K19 — Windows x64 | Geçti | [Gerçek Windows CI](arsiv/PLATFORM_DOGRULAMA.md): run47994294983, 114/114; Python 3.13.17. Mac/mock sonucu yerine kullanılmadı. |
| K20 — Maliyet | Geçti | [Gerçek sonuç](arsiv/MALIYET_SONUCLARI.md), [araç yazarından bağımsız audit](../artifacts/iteration-3/cost-audit.json), [PR #13 incelemesi](https://github.com/yigitbstnci/kaynak-arama/pull/13). Gerçek süre/bayt/RSS ve kestirim ayrımı; Q=1 dezavantajı dahil. |
| K21 — Gerçek ajan | Geçti | [Gerçek ajan demo kaydı](arsiv/AJAN_DEMOSU.md), native olay/protokol ve [bağımsız son inceleme](../artifacts/delivery/independent-review.json): gerçek search→dönen kimlikle read→kaynağa bağlı cevap. |
| K22 — Teslim paketi | Geçti | Non-editable wheel/rehber/CLI/MCP/mimari/sınır/köken/sonuç kayıtlarının [bağımsız incelemesi](../artifacts/delivery/independent-review.json) geçti. Final wheel runtime eşitliği ve metadata/hash bağları [son manifestte](../artifacts/delivery/final-manifest.json). |

## Kurulum, sınırlar ve izlenebilirlik

[KURULUM.md](KURULUM.md) depo erişimi, non-editable wheel üretimi/kurulumu,
model hazırlığı ve CLI örneklerini içerir. [MCP.md](MCP.md) iki aracın stdio
bağlantısını açıklar. [Mimari ve sınırlar](MIMARI_VE_SINIRLAR.md) ortak
servis/worker/SQLite akışını, manual update'i, 512 token/UTF-8 davranışını,
model/veri/kod köken ve lisans bağlantılarını bir araya getirir. Kod için
kullanıcı adına yeni lisans seçilmedi; veri CC-BY-SA lisansı kod lisansı
sayılmadı. Ürün/model/indeks yereldir; host LLM'nin yerel çalışması garanti
edilmez.

Bağımsız inceleme `6b7240a` adayı üzerinde tamamlandı. Ondan sonra yalnız
kabul durumunu açıklayan belgeler ve wheel README metadata'sı güncellendi;
son wheel'in 12 runtime dosyası onaylı aday ve Mac/Windows paketleriyle aynı
olmalıdır. [Final manifest](../artifacts/delivery/final-manifest.json) bu bağı
ve metadata kontrolünü kaydeder. Önceki [aday manifesti](../artifacts/delivery/candidate-manifest.json)
kendi commit'indeki tarihsel belge hash'lerini korur; güncel belge hash'i
olarak kullanılmaz. Bilimsel kalite/maliyet veya native ajan koşusu tekrarlanmadı.

Kullanıcının altı giriş adımının kaydı [GIRIS_DURUMU.md](arsiv/GIRIS_DURUMU.md),
ekibe verilen görev [EKIP_HEDEFI.md](arsiv/EKIP_HEDEFI.md) ve gerçek Issue/PR
kapanışları GitHub'dadır.
