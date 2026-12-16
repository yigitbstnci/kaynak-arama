# İterasyon 1 bağımsız kabul incelemesi

Koordinatör, çekirdek/CLI yazarlarından ayrı olarak son uygulama ve test
mantığını inceledi. Son kaynak kimlikleri
[`unit-tests.json`](../../artifacts/iteration-1/unit-tests.json) ve
[`real-cli-smoke.json`](../../artifacts/iteration-1/real-cli-smoke.json) ile sabittir.
Bu kayıt P01–P03 diliminin yerel incelemesidir; nihai K01–K22 kabulü değildir.

| İş | Kriter bazında sonuç ve dayanak |
|---|---|
| P01 / #1 | Sabit E5 CPU/FP32 temsili ve 60/12 parçalama, tolerans, SQLite snapshot/cache kararı ADR 001'de kayıtlı. Dört ortak API, hash/Unicode kesit ve maksimum parça skorlu tekil sıralama incelendi. Ekleme/değiştirme/silme/yeniden adlandırma ve vektör reuse kontrollü testlerde geçti. Kesilen transaction, tek yazar/eşzamanlı okuyucu ve uyumsuz eski tablo biçiminden atomik explicit rebuild kanıtları incelendi. Hariç tutulan bağlantılar ve düşük adayın korunması uygun. |
| P02 / #2 | Paket sürümü ve bağımlılıklar pyproject'te sabit; model ağırlığı/yerel agent config'i Git dışında. CLI dört ortak servise yönleniyor; JSON, çıkış kodu, stdout/stderr ayrımı ve beklenmeyen hata yolu incelendi. Model hazırlığı açık komut ve sabit revision/hash kullanıyor; offline doğrulama ve atomik dosya aktarımı testli. Modelsiz read-source ayrı süreçlerde current/changed/missing ile doğrulandı. Wheel içeriği kaynakla eşit ve temiz hedef dizinindeki import model kütüphanesi gerektirmiyor. |
| P03 / #3 | Bağımsız 21 kabul senaryosunun fixture, beklenti ve dış API kullanım mantığı incelendi. Tüm paket 52/52 test geçti. Gerçek E5 ile altı CLI işlemi, veri/ayar/ortam ve kaynak hashleriyle kayıtlı; hash/ofset/şema/snapshot/reuse kanıtları bağımsız yeniden kontrol edildi. Fixture encoder ve sentetik E5 smoke sınırları açık. |

İncelemede bulunan scan-policy kimliği ve eski SQLite tablo biçiminde explicit
rebuild sorunları düzeltildi. Son rebuild, tek `BEGIN IMMEDIATE` içinde tekil
DDL işlemleri kullanıyor; kaynak/vektör yazımı sonrasında enjekte edilen hata
eski şema, metaveri ve vektörleri koruyor. Süreç `os._exit` ile commit öncesi
sonlandırıldığında önceki geçerli snapshot yeniden açılabiliyor.

**Yerel inceleme sonucu:** P01–P03 kapsamında açık kabul engeli bulunmadı.
Handoff bütünlüğü ve bağımlılık kontrolü de geçti. GitHub CI/PR durumu ayrıca
uzak depodan doğrulanacak ve PR inceleme kaydına bağlanacak; bu belge uzak
kontrolün yerine geçmez. Issue'lar PR/CI doğrulaması tamamlanmadan kapatılmaz.

MCP, 300 saniyelik işçi yaşam döngüsü, final kalite, gerçek Mac/Windows temiz
kurulumları, maliyet ve gerçek ajan demosu bu dilimde kabul edilmedi. Ayrıntılı
senaryo sınırları [bağımsız raporda](DOGRULAMA_ITERASYON_1.md), kalan zorunlu
kriterler [kabul planında](KABUL_VE_TESLIM.md) bulunur.
