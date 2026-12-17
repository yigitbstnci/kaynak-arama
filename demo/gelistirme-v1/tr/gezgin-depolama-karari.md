---
{
  "title": "Gezgin defterinin yerel deposu",
  "summary": "Gezgin prototipinde bağlantısız kullanım için seçilen veri deposu ve ertelenen sunucu seçeneği."
}
---

# Karar kaydı — Gezgin

Gezgin, saha gezilerinde tutulan gözlem defterinin kurgu prototipidir. Kayıtlar tek dizüstü bilgisayarda düzenlenir; ekip aynı kayda eşzamanlı yazmaz. İnternet yalnız akşam konaklama yerinde bulunabilir.

İlk sürümde SQLite kullanacağız; çevrimdışı çalışması ve ayrı sunucu gerektirmemesi seçim gerekçemiz. PostgreSQL, çok kullanıcılı ortak yazma ihtiyacı doğana kadar ertelendi. Bu karar veri güvenliğinin kendiliğinden sağlandığı anlamına gelmez.

Dosyanın yedeği bilgisayar dışında tutulmalı. Yedekleme takvimi bu kararın konusu değil; işletim yönergesinde yer alacak. Veritabanı dosyasının adı gezgin.db olacak. Kurulum ekranının tasarımı ve kayıt sayısı sınırı henüz kararlaştırılmadı.
