# Kaynak Arama Mimari ve İşletim Kılavuzu

## 1. İndeksleme Boru Hattı
Yerel arşivdeki UTF-8 kodlu `.md` ve `.txt` dosyaları taranırken gizli dosyalar ve sembolik bağlantılar atlanır. Her dosya 60 sözcüklük ve 12 sözcük örtüşmeli parçalara ayrılır.

### 1.1 Başlık Bağlamı
Markdown dosyalarında ATX ve Setext başlıkları ayrıştırılır; kod blokları içindeki `#` karakterleri başlık sayılmaz.

```python
# Kod bloğu içindeki yorum başlık olarak algılanmaz
def ornek():
    return "baglam-korundu"
```

### 1.2 Artımlı Güncelleme
`update` komutu yalnız değişen veya yeni eklenen parçaları E5-base ile yeniden kodlar; değişmeyen parçaların vektörleri SQLite tablosunda olduğu gibi korunur.

## 2. Oturum ve Doğrulama Katmanı
Host dil modeli ilk aramadan dönen alıntıları yetersiz görürse `continue_search` ile yalnızca ilk kaynakta doğrulanmış bir varlık üzerinden ikinci bir arama yapabilir.

### 2.1 Kritik Sınır
Toplam arama bütçesi oturum başına en fazla iki sorguyla sınırlıdır. Bu sınır, kontrolsüz döngüleri önlemek için kalıcı oturum günlüğünde (`sessions.sqlite3`) rezervasyonla zorlanır.

## 3. Sorun Giderme Özeti
Arşivde değişiklik yapıldığında arama sonuçları eski metni gösteriyorsa `python3 calistir.py --json doctor --check-staleness` komutuyla indekslenmemiş değişiklik sayısı modelsiz olarak görülebilir ve ardından `python3 calistir.py update` çalıştırılır.
