# Preserve hangi sorularda kısa yanıt seçemiyor?

18 Aralık 2026 · Paket içindeki 8 demo notu · 24 Türkçe ve İngilizce soru

**Kaynak sıralaması ile kısa yanıt seçimi farklı sonuç verdi.** Önceden hedef
dosya belirlediğimiz 20 sorunun tamamında o dosya ilk sıraya geldi. Model
bunların 11'inde bir metin parçası seçti. Geriye kalan 9 soruda ilk arama
ret verdi. [Preserve](PRESERVE.md) bu kararı korudu.

| Soru grubu | Soru | Hedef ilk sırada | Aday seçildi | Aday yok |
|---|---:|---:|---:|---:|
| Evet/hayır | 8 | 8 | 2 | 6 |
| Tarih, kişi, algoritma gibi kısa yanıtlar | 12 | 12 | 9 | 3 |
| Arşivde yanıtı bulunmayan kontroller | 4 | — | 0 | 4 |

Dosyanın birinci gelmesi, o dosyanın sorudaki her koşulu karşıladığını
göstermez. Aday seçimi de tek başına doğruluk ölçüsü değildir. Bu küçük
deneme aynı konunun farklı ifadelerini içeriyor. Sonuçlar kullanıcı
arşivlerine veya tüm soru türlerine genellenemez.

## Telemetri sorusundaki ret

E5 ilk sıraya [çevrimdışı erişim notunu](../src/kaynak_arama/examples/en-offline-access-policy.md)
getirdi. Not, **yerel arama sırasında** harici sunuculara telemetri
gönderilmediğini belirtiyor. Çevrimiçi eşitlemeye dair bir güvence vermiyor.

XLM-R kısa yanıt modelinin en iyi metin parçasına verdiği puandan boş yanıt
puanını çıkardığımızda yaklaşık −3,58 elde ettik. Kabul için farkın 0'dan
büyük olması gerekiyor. İlk arama bu nedenle durdu. Türkçe sorunun bağımsız
İngilizce çevirisi de kısa yanıt üretmedi. Doğrudan İngilizce sorulan
yerel arama sorusu da aynı sonucu verdi.

## İlk retten sonra ayrıca çeviri denersek

Ret alan 7 Türkçe hedef sorusunu ve 2 Türkçe kontrolü ayrı bir deneyde
Marian ile çevirip yeniden aradık. Bu ikinci deneme ürünün kararını değiştirmedi.

- Üç faydalı alıntı elde ettik. Günlük yedekler şifreleniyor, anahtarlar 90
  günde bir değişiyor ve şifreleme algoritması AES-256-GCM.
- İki eksik parça çıktı. Biri yalnızca `**not` ifadesiydi. Diğeri
  PostgreSQL sorusunda `SQLite yerine` ile bitiyor ve seçilen veritabanını
  içermiyordu.
- Diğer iki hedef sorgu ve iki kontrol yine sonuç vermedi.

Bu nedenle tüm retleri otomatik çeviriyle geçersiz kılmadık. Alıntının
olumsuzlamayı ve işlemin hangi koşulda gerçekleştiğini koruması önemli.
Özellikle evet/hayır sorularında ilgili cümleyi kaynakta inceleyin.

## Tekrar çalıştırma

macOS ARM64, Python 3.13, PyTorch 2.15.0, Transformers 5.27.1 ile kurulu
pakette test edildi. Model dosyaları mevcut yerel önbellekten doğrulandı.
Standart taşınabilir demo kurulumunda aşağıdaki komutu kullanın. Farklı bir
`--venv` seçtiyseniz o ortamdaki Python'u kullanın.

```sh
.venv/bin/python tools/preserve_probe.py .kaynak-arama/config.json
```

[Araç](../tools/preserve_probe.py) her soru için bir JSON satırı yazar.
`rank` hedef dosyanın ilk aramadaki sırası, `score` en yüksek ilk arama
puan farkı, `answer` Preserve'in seçimi, `alternative` yalnız deney amaçlı
çevirinin adayıdır. Kaynak alıntıları dosyanın UTF-8 metnindeki başlangıç
ve bitiş konumlarıyla kontrol edilir. Tarih 2026-12-18 olarak sabitlenmiştir.

## Soru bazında sonuçlar

Aşağıda okunabilirlik için Markdown kalın yazı işaretleri kaldırıldı.
Çizgi kısa aday seçilmediğini gösterir. Son sütundaki “denenmedi”,
sorgunun zaten İngilizce olduğu veya özgün aramanın kabul edildiği anlamına gelir.

| No | Soru | Preserve | Retten sonra ayrı çeviri |
|---:|---|---|---|
| 1 | Atlas uygulaması çevrimdışı erişimde telemetri gönderiyor mu? | — | — |
| 2 | Atlas yerel arama sırasında dış sunuculara telemetri gönderir mi? | — | not |
| 3 | Does Atlas send telemetry during local search? | — | denenmedi |
| 4 | Does Atlas send search queries to external servers during local search? | — | denenmedi |
| 5 | Günlük yedekler şifreleniyor mu? | — | All daily archive backups are encrypted |
| 6 | Are daily archive backups encrypted? | All daily archive backups are encrypted | denenmedi |
| 7 | Atlas projesi 2025 yılında PostgreSQL seçti mi? | — | 2025 yılında yerel ve ekip içi depolama için SQLite yerine |
| 8 | Was Atlas 2.0 released in March 2026? | was released in March 2026 with updated cross-lingual indexing and incremental cache reuse | denenmedi |
| 9 | Atlas hangi verileri dış sunuculara göndermez? | — | — |
| 10 | What does Atlas not send to external servers during local search? | telemetry, search queries, or document snippets | denenmedi |
| 11 | Şifreleme anahtarları kaç günde bir değiştiriliyor? | — | 90 days |
| 12 | How often are encryption keys rotated? | every 90 days | denenmedi |
| 13 | Günlük yedekler hangi algoritmayla şifreleniyor? | — | AES-256-GCM |
| 14 | Atlas 2.0 ne zaman yayınlandı? | March 2026 | denenmedi |
| 15 | When was Atlas 2.0 released? | March 2026 | denenmedi |
| 16 | Atlas 2.0 performans testleri nerede yapıldı? | Ankara laboratory | denenmedi |
| 17 | Atlas projesi 2025'te hangi veritabanını seçti? | PostgreSQL | denenmedi |
| 18 | Atlas veritabanı kararının teknik incelemesini kim yürüttü? | Deniz Kaya | denenmedi |
| 19 | Poyraz araştırma grubu hangi yıl kuruldu? | 2021 | denenmedi |
| 20 | Atlas projesini hangi araştırma grubu yürütüyor? | Poyraz | denenmedi |
| 21 | Atlas projesinin yıllık bütçesi kaç liradır? | — | — |
| 22 | How many employees work at the Ankara laboratory? | — | denenmedi |
| 23 | Atlas bulut sürümünün aylık ücreti nedir? | — | — |
| 24 | Does Atlas send telemetry during online synchronization? | — | denenmedi |
