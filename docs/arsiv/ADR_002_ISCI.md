# ADR 002 — Ayrı süreçte arama işçisi

**Tarih:** 8 Aralık 2026
**Durum:** P04 uygulandı; bağımsız inceleme ve iterasyon kabulü ayrıca gerekir.

## Bağlam

[Ürün sözleşmesi §6](../URUN_SOZLESMESI.md) aynı oturumda modeli yeniden
kullanmayı, varsayılan 300 saniye boşta kaldığında ağır işçiyi kapatmayı ve
etkin isteği korumayı gerektirir. `read_source` modeli yüklememeli ve bu
zamanlayıcıyı yenilememelidir. İlgili kabul kontrolleri
[K11–K14](KABUL_VE_TESLIM.md) içindedir. Model nesnesini silmek, NumPy veya
PyTorch tarafından ayrılmış tüm belleğin işletim sistemine geri döndüğünün
kanıtı değildir.

## Karar

`WorkerManager(index_dir, model_dir=None, idle_timeout=300, *,
encoder_factory=None)` yalnız standart kütüphane ve ortak hata sınıfını
import eder. Oluşturulması ve `stats()` çağrısı çocuk süreç veya zamanlayıcı
başlatmaz. İlk geçerli `search(query)` bir `multiprocessing` **spawn** süreci
açar. Böylece arama için gereken NumPy, encoder ve model kütüphaneleri hafif
MCP sürecine yüklenmez. Mac ile Windows aynı süreç açma yöntemini kullanır;
bu tasarım kararı Windows üzerinde çalıştırma kanıtı değildir.

Çocuk, tam ortak `service.search_sources(index_dir, query,
encoder=persistent_encoder)` işlemini yürütür. İndeks okuma, temsil denetimi,
sorgu kodlama ve sıralama parent süreçte tekrarlanmaz. Tembel encoder vekili,
ortak servis gerçekten encoder'a ihtiyaç duyduğunda çocuk içinde
`get_encoder(model_dir)` çağırır ve aynı nesneyi sonraki aramalarda kullanır.
Eksik indeks veya boş arşiv için encoder oluşturulmaz. Üretim varsayılanı
değişmez; sıfır argümanlı, spawn ile picklable `encoder_factory` yalnız test
enjeksiyonu içindir. Test fixture'ı gerçek E5 gibi sunulmaz.

Parent ve kendi güvenilir çocuğu yalnız `multiprocessing.Pipe` ile haberleşir.
Pickle taşıması MCP istemcisine açılmaz; dışarıdan gelen pickle kabul edilmez.
Çocukta Python stdout ve işletim sistemi stdout dosya tanıtıcısı, servis/model
importundan önce stderr'e yönlendirilir. Model logları ve native stdout
yazımları MCP `stdio` protokol akışını kirletmez.

## Ömür ve eşzamanlılık

- `search` çağrıları tek istek kilidiyle sıralanır. Kabul edilmiş kuyruk dahil
  bekleyen istek sayacı, boşta kapanmayı engeller. Böylece önceki arama ile
  sıradaki kabul edilmiş arama arasındaki kilit geçişi boşta sayılmaz.
- Boşta süre `time.monotonic()` ile son tamamlanan aramadan hesaplanır; ortak
  servis hatası dönen arama da tamamlanmış istektir. Varsayılan **300 saniye**;
  yapılandırılan süre sonlu ve pozitif olmalıdır. Arama/model yükleme için
  yeni bir süre aşımı eklenmemiştir.
- Arka plan izleyicisi yalnız bekleyen/etkin isteği olmayan çocuğu durdurur.
  Önce kapanma mesajı ve `join` uygulanır; bir saniyelik kapanma fırsatından
  sonra gerekirse `terminate`, ardından `kill` ve tam `join` uygulanır.
  Bu süre arama süresi sınırı değildir. Süreç tamamen sonlandırılıp toplanır;
  sonraki arama yeni nesil çocuk ve encoder oluşturur. Hafif parent açık kalır.
- `read_source` doğrudan ortak servisten çağrılır. İşçi yöneticisini başlatmaz,
  arama kuyruğuna girmez ve son tamamlanma zamanını yenilemez.
- `close()` idempotent oturum kapanışıdır. Açıkça kapanış istendiğinde etkin
  çocuk da durdurulur; bekleyen aramalar kapalı yönetici hatasıyla sonlanır.
  Adaptör kendi yaşam döngüsü sonunda `close()` çağırmalıdır. Context manager
  kullanımı da aynı temizliği sağlar.

`stats()` yalnız tanılama içindir: `pid`, `alive`, `active`,
`pending_requests`, `last_completion` (monotonic), `generation`, `closed`,
`idle_timeout`. Süreç başlamadıysa veya toplandıysa PID null'dır. Nesil her
başarılı spawn ile artar. Alanlar arama/okuma ürün JSON'una eklenmez.

## Hatalar

Ortak `SourceSearchError` kodu, mesajı ve `retryable` değeri değişmeden döner.
Beklenmeyen çocuk hatası, Pipe/spawn hatası veya etkin aramada çocuk ölümü
`INTERNAL_ERROR` ve `retryable: true` üretir. Çöken istek sessizce yeniden
oynatılmaz; sonraki çağrı yeni çocuk başlatabilir. Çağrılar arasında çocuğun
öldüğü fark edilirse ilk çağrı bunu bildirip ölü süreci toplar, sonraki çağrı
yeniden açar. Kapatılmış yöneticiyle arama `INTERNAL_ERROR` ve
`retryable: false` döner. Boş/yanlış türde sorgu IPC öncesinde aynı
`INVALID_QUERY` ile reddedilir; böylece picklable olmayan geçersiz girdiler de
aynı alan doğrulama davranışını korur.

## Odaklı uygulama doğrulaması

8 Aralık 2026, yerel Mac ARM64 geliştirme ortamında:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m unittest discover -s tests -p test_worker.py -v
```

Sonuç: **17 test, 2.350 saniye, OK**. Testlerde sentetik üç boyutlu encoder
ve gerçek ortak servis/kalıcı indeks kullanıldı. Sıcak PID/tek encoder,
boşta sonlanma ve POSIX üzerinde artık var olmayan PID, yeniden başlama,
etkin uzun istek ve kabul edilmiş kuyruk, varsayılan 300 saniye, modelsiz
okuma, hata aktarımı, çocuk çöküşü, spawn/Pipe açma hatası ve açık kapanış
kontrol edildi. Ayrı Python subprocess'inde parent'ın NumPy, PyTorch,
Transformers, Sentence Transformers ve `kaynak_arama.encoder` import etmesi
engellenerek arama/okuma çalıştırıldı; çocuk Python/native stdout yazılarının
yalnız stderr'e gittiği doğrulandı.

Bu koşu gerçek E5 model yükleme/RAM ölçümü, gerçek MCP istemcisi, CLI/MCP
eşdeğerliği veya Windows kabulü değildir. K11–K14'ün tüm kabul kapılarının
geçtiği sonucu tek başına bu testlerden çıkarılmaz. Bağımsız doğrulama ve
gerçek model/süreç ölçümleri ilgili iterasyon kaydında ayrıca tutulacaktır.
