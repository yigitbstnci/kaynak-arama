# Sürümler ve deneyler

[Güncel kurulum](../README.md) için `main` dalını kullanın. 0.4.0 ile birlikte arama, belgenin bölüm başlıklarını ve varsa kararların geçerlilik tarihlerini de dikkate alıyor. Bir dil modeli, ilk sonuçlarda eksik kalan ayrıntı için ikinci bir arama yapabiliyor.

## Sürümler

| Sürüm | Dal | İçerik |
|---|---|---|
| 0.4.0 | [v0.4.0](https://github.com/yigitbstnci/kaynak-arama/tree/v0.4.0) | [Proje raporu](PROJE.md), [kullanım](KULLANIM.md) ve [doğrulama sonuçları](BAGLAMLI_ARAMA_DOGRULAMA.md) |
| 0.3.0 | [e03-yerel-yanit](https://github.com/yigitbstnci/kaynak-arama/tree/e03-yerel-yanit) | [Yerel yanıt seçimi, alıntılar ve kurulum](https://github.com/yigitbstnci/kaynak-arama/blob/e03-yerel-yanit/README.md) |
| 0.2.0 | [v0.2.0](https://github.com/yigitbstnci/kaynak-arama/tree/v0.2.0) | [İlk dosya arama sürümü ve ölçümleri](https://github.com/yigitbstnci/kaynak-arama/blob/v0.2.0/docs/NIHAI_SONUCLAR.md) |

## Yanıt seçimi deneyleri

İlk sürüm ilgili dosyaları sıralıyordu. Bir sonraki adımda bu dosyalarda sorunun yanıtının gerçekten bulunup bulunmadığını araştırdık.

- [E01 · Benzerlik eşiği](https://github.com/yigitbstnci/kaynak-arama/blob/e01-benzerlik-esigi/experiments/insufficient_evidence/RESULTS.md) düşük puanlı dosyaları eledi. John Wesley hakkında biri Türkçe, biri İngilizce iki soruda doğru kaynağı da eledi.
- [E02 · Kanıt kontrolü](https://github.com/yigitbstnci/kaynak-arama/blob/e02-kanit-kontrolu/experiments/llm_evidence/RESULTS.md) alıntıları bir dil modeline okuttu. Bazı sorularda model kararsız kaldı veya istek zaman aşımına uğradı.
- [E03 · Yerel yanıt seçimi](https://github.com/yigitbstnci/kaynak-arama/blob/e03-yerel-yanit/experiments/decision_model/LOCAL_RESULTS.md) kısa bir ifadeyi doğrudan metinden seçti. İfade yanlış olaya ait olabildiği için alıntıları ve diğer dosyaları da gösteriyoruz.

İlk üç deney farklı soru grupları ve ölçütler kullandı. Her deneyin sonuçları kendi raporunda, kullanılan veri ve yöntemle birlikte yer alıyor.

### 0.4.0 sonrası geliştirmeler ve deneyler

- [Arama optimizasyonu](ARAMA_OPTIMIZASYONU.md): `0.4.0` teslimi sonrasında indeks okuma, oturum sürüm denetimi ve QA pencere çözümlemesi iyileştirildi; 40 geliştirme sorusunda sıcak arama süresi %7,2 azaldı ve çıktılar birebir korundu.
- [E04 · Yerel kanıt doğrulama](../artifacts/verification/README.md): İki yöntemi aynı 60 soruda karşılaştırdı. Mevcut sistem 38, ek kontrol 26 yanıtı referansla aynı konumda birebir eşleştirdi. [Proje raporu](PROJE.md) bu farkı Dudley Simpson örneğiyle açıklıyor. Deneysel komutlar ve tam kayıtlar `codex/evidence-verification` dalında kaldı.
- [E05 · Preserve çift dilli arama](PRESERVE.md): Özgün sorgunun ret kararını koruyarak Türkçe sorguları yerel Marian modeliyle İngilizce de arayan `preserve-search` / `preserve_search` aracı `main` dalına entegre edildi. Ek Türkçe 60 soruda birebir eşleşme 14'ten 20'ye, eski TR/EN finalde 38'den 39'a çıktı; kaynak çıkarmada yanlış kabul artmadı. Tam deney kayıtları `codex/e05-query-strategies` dalında duruyor.
- [Ek değerlendirme raporu (16 Aralık 2026)](EK_DEGERLENDIRME.md): 0.4.0 üzerinde yön bazlı (`en-en`, `en-tr`, `tr-en`, `tr-tr`) kalite analizi, `gelistirme-v1` alan dışı kontrolü ve 480 / 1.480 / 5.480 dosyalık ölçek deneyi.
- [`read_source` katalog önbelleği ve `-shm` düzeltmesi (16 Aralık 2026)](READ_SOURCE_ONBELLEK.md): 5.480 dosyalık ölçek indeksinde modelsiz `CatalogCache` ile `read_source` p50 8,53 ms'ye, `-shm` imza düzeltmesiyle `SnapshotCache` arama p50 37,54 ms'ye indirildi.
- [Senaryo B optimizasyonları (17 Aralık 2026)](SENARYO_B_OPTIMIZASYON.md): Çekirdek MCP `SnapshotCache` (-%55,3), E03 `SearchSessions` `CatalogCache` (-%93,2), `spawn` tabanlı E03 işçiyle boşta gerçek RSS iadesi (`1.035 MiB → 72 MiB`), dinamik QA padding, fark bazlı `update_index` ve Preserve/köprü düzeltmeleri; 40 `dev` sorusunda birebir çıktı korundu.
- **Birleşik `demo/` arşivi (17 Aralık 2026):** Eski 4 dosyalık `examples/` kopyası ve `.kaynak-arama/demo/` tekrarları kaldırıldı; `setup --demo` doğrudan tek üst düzey `demo/` dizinini (520 dosya: 480 XQuAD + 16 `gelistirme-v1` + 24 tarihli/çapraz dilli/iki adımlı 0.4.0 senaryo notu) indeksleyecek biçimde sadeleştirildi.
