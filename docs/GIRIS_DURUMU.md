# Giriş adımları ve kanıtları

**Son güncelleme:** 8 Aralık 2026. Bu kayıt ürünün beş uygulama aşamasından
ayrıdır; yalnız kullanıcının sıralı hazırlık talebini izler.

| Sıra | İstenen çıktı | Durum | Kanıt / geçiş koşulu |
|---|---|---|---|
| 1 | Planın devralacak ekip için tamamlanması | Tamamlandı | `YOL_HARITASI.md`: belge önceliği ve §7. İki ayrı inceleme; 60 farklı son test sorgusu ve 54/60 hesabı doğrulandı. Geçmiş araştırma dosyaları korunuyor. |
| 2 | Kapsam ve teslim dosyaları | Tamamlandı | KAPSAM, URUN_SOZLESMESI, KABUL_VE_TESLIM ve TEKNIK_DEVIR; 5 şema/5 örnek doğrulandı. 480 kaynak ve 40/40/60 farklı sorgulu etiket paketi deterministik üretildi; bağımsız belge incelemesi geçti. Ürün kontrolleri çalıştırılmadı. |
| 3 | Yeni dizinde özelleşmiş agent ekibi | Tamamlandı | Ayrı `kaynak-arama/` çalışma alanı; yerelde 4 rol profili ve fiilen görevlendirilmiş 3 uzman alt agent. Devir bütünlüğü kontrolü geçti; henüz ürün geliştirmesi başlamadı. |
| 4 | Temiz GitHub deposu ve Agile takip | Tamamlandı | Private `yigitbstnci/kaynak-arama`; eski geçmişten bağımsız başlangıç commit’i. 3 milestone, kabul kriterli 8 Issue, durum/alan etiketleri ve Issue/PR şablonları. GitHub Handoff integrity #1 başarıyla tamamlandı. |
| 5 | Ekibin somut hedef ve görev tanımı | Tamamlandı | Yeni repodaki `docs/EKIP_HEDEFI.md`: nihai hedef, ilk iterasyon, uzmanlık/yazma sınırları, GitHub görevleri, K01–K22 ve durma/değişiklik kuralları. Bağımsız hedef incelemesi geçti. |
| 6 | Hedef üzerinde çalışmaya başlama | Başladı; uygulama/teslim sürüyor | P01–P07 incelenip main üzerinde birleştirildi. P08 gerçek ajan demosu yürütüldü; final adayın bağımsız incelemesi kullanım kotası nedeniyle açık. Nihai ürün kabulü henüz yok; [güncel sonuç matrisi](NIHAI_SONUCLAR.md). |

Araştırma, kişisel katkı ve geçmiş sonuçlar yeni ekibin tamamlanmış ürünü değildir.
Gerçek ürün kabul durumları [kabul ve teslim belgesinde](KABUL_VE_TESLIM.md)
ayrı tutulur. Çalıştırılmayan kontrol geçmiş sayılmaz.

İlk uygulama diliminde 52 davranış testi ve gerçek E5-base ile altı CLI işlemi
geçti. [Bağımsız doğrulama](DOGRULAMA_ITERASYON_1.md) ve
[kriter bazında inceleme](INCELEME_ITERASYON_1.md) kayıtları ilk iterasyona aittir.
