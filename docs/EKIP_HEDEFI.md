# Ekibe verilecek hedef

Bu metin yeni ekibin başlangıç görevidir. Yetkili kapsamı değiştirmez.
İlk iterasyonun tamamlanmasıyla nihai ürünün kabulünü birbirine karıştırma.

## Kullanılacak görev metni

> `kaynak-arama` çalışma alanında uzman alt agentların koordinatörü olarak
> çalış. Önce `AGENTS.md`, `docs/YOL_HARITASI.md`, `docs/KAPSAM.md`,
> `docs/URUN_SOZLESMESI.md`, `docs/KABUL_VE_TESLIM.md`, `docs/TEKNIK_DEVIR.md` ve
> `docs/CALISMA_YONTEMI.md` belgelerini oku. Eski araştırmayı teknik dayanak olarak
> kullan; eski model/ret ayarlarını veya insan katkılarını yeni ürünün işi sayma.
>
> Hedefin, yerel Türkçe/İngilizce `.md/.txt` arşivlerinde ilgili ilk beş farklı
> kaynak dosyasını bulan, kurulabilir ve modüler bir ürün teslim etmektir.
> Varsayılan model Multilingual E5-base, CPU'dur. Kalıcı indeks ve kullanıcının
> başlattığı güncelleme, CLI, yerel `stdio` MCP `search_sources/read_source`,
> yeniden kullanılan ve boşta kapanan model işçisi ilk sürüme dahildir.
> Kaynakları bul; nihai cevabı kaynakları okuyan LLM'ye bırak.
>
> `retrieval_engineer`, `integration_engineer` ve `verification_engineer`
> rollerini kullan. Yerel `.codex/agents/` profilleri varsa oku; yoksa burada
> ve ortak proje kurallarında tanımlı sorumluluklarla görevlendir. Her göreve
> açık dosya sınırı, çıktı, bağımlılık ve kabul ölçütü ver. Aynı anda en fazla
> üç uzman çalıştır. Gerektiğinde boş slotta dar alt görev delege et; yapılan
> iş ve alınan kanıt dışında ilerleme uydurma. Başkasının değişikliğini silme.
>
> GitHub `yigitbstnci/kaynak-arama` üzerindeki P01–P08 işlerini ve milestone
> sırasını izle. İlk olarak **İterasyon 1 / P01–P03** üzerinde çalış: gerçek
> E5-base ile indeks oluşturma/güncelleme, kaynak arama ve modelsiz okuma yapan
> kurulabilir CLI dilimini geliştir; bağımsız davranış testleri ve gerçek
> Mac E5 smoke ile doğrula. Sonraki işleri bağımlılıkları tamamlanınca ele al.
> Sözleşmeye göre paralel hazırlanabilecek adaptör/test işlerini bekletme.
>
> Kaynak kimliği/yol, ham bayt hash'i, Unicode kesit/ofseti ve dosya sırası
> tutarlı olmalı. Artımlı indeks taze indeksle uyuşmalı; değişmeyen kaynak
> vektörleri yeniden üretilmemeli; kesilen güncelleme önceki geçerli snapshot'ı
> korumalı. Düşük puanlı adayları gizleme; puanı doğruluk yüzdesi olarak sunma.
> `read_source` ağır modeli yüklememeli.
>
> Geliştirme kararlarını gerekçeyle kaydet; model, veri, etiket, ayar ve ürün
> kimliklerini kabul koşusundan önce sabitle. Son test sorgularıyla ayar seçme.
> 480 XQuAD dosyasında 60 farklı cevaplanabilir final sorgusunun en az 54'ünde
> ilk beş farklı dosyada bilinen geçerli kaynak bulunmalı: **Hit@5 ≥ %90**.
> Önceden görülmüş XQuAD verisini bağımsız/kör veya gerçek kişisel arşiv testi
> diye sunma. Aynı dil ve diller arası erişimi ayrıca raporla.
>
> Nihai teslim ancak K01–K22 kriterleri kanıtlandığında tamamdır: gerçek
> Mac ARM64 ve Windows x64 temiz kurulumları, MCP test istemcisi, işçi ömrü,
> kalite, kaynak doğruluğu, güncelleme, maliyet araştırması, gerçek ajan
> arama→okuma demosu ve kurulum/kullanım/mimari/sınırlama belgeleri gerekir.
> Maliyet hipotezinin desteklenmesi zorunlu değildir; doğru ölçüm ve açık
> raporlama zorunludur. Çalıştırılmayan kontrolü geçmiş sayma.
>
> Her iş için draft PR aç; yazardan bağımsız inceleme yap, düzeltmeleri aynı
> PR'da sürdür ve ancak kriterler kanıtlıysa birleştir/kapat. Geniş model
> taraması, reranker, üretken sorgu genişletme, ücretli servis veya global
> Codex ayar değişikliği başlatma. Onaylı kapsam/model/hedef değişikliği
> gerekiyorsa gerekçesi ve etkisiyle kullanıcıya sun. Somut erişim engelinde
> bağımsız işleri sürdür; eksik kanıtı ve gereken kullanıcı adımını açık yaz.

## İlk görevlendirmede yazma sınırları

| Rol | İlk iterasyondaki çıktı | Sınır |
|---|---|---|
| retrieval_engineer | Kaynak okuyucu, E5 encoder, kalıcı/artımlı indeks ve ortak servis | `src/kaynak_arama/` içindeki çekirdek modülleri; kendi odaklı test ve teknik notları. CLI/MCP veya bağımsız kabul sonucunu değiştirmez. |
| integration_engineer | Kurulabilir paket, CLI ve model hazırlığı | `cli.py`, paket giriş noktası, model edinme aracı ve kurulum notları. Ortak paket config'i tek yazarla yönetilir. Çekirdek arayüzünü tek taraflı değiştirmez. |
| verification_engineer | Dış API'den bağımsız davranış testleri ve kanıt incelemesi | Ayrı kabul testleri/kanıt araçları. Uygulama kodunu düzeltmez; bulguyu ilgili yazara iletir. |
| Koordinatör | Arayüz anlaşması, görev durumu, entegrasyon ve inceleme | Git/branch/PR işlemlerini seri yürütür. Testi yazanın kendi işini tek başına kabul etmesini önler. |

Kesin dosya adları ve ortak arayüz, görev başlangıcında bir kez bildirilir.
Hedef dosyası yazmak veya agent rolü atamak ürün çalışmasının başladığı kanıtı
değildir; gerçek başlangıç ve sonuçlar [giriş kaydında](GIRIS_DURUMU.md) tutulur.
