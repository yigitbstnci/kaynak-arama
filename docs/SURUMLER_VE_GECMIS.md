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

### 0.4.0 sonrası karşılaştırma

[E04 · Yerel kanıt doğrulama](../artifacts/verification/README.md) iki yöntemi aynı 60 soruda karşılaştırdı. Mevcut sistem 38, ek kontrol 26 yanıtı referansla aynı konumda birebir eşleştirdi. [Proje raporu](PROJE.md) bu farkı Dudley Simpson örneğiyle açıklıyor. Deneysel komutlar ve tam kayıtlar `codex/evidence-verification` dalında kaldı.
