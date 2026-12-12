# Arşivle çalışma

[İlk kurulum](../README.md) tamamlandıktan sonra komutları proje klasöründe çalıştırın. Windows’ta `python3` yerine kurulu sürümünüze göre `py -3.12` veya `py -3.13` yazın.

## Arşiv seçimi

```sh
python3 calistir.py setup --archive "/tam/yol/notlar" --reconfigure
python3 calistir.py --json doctor
```

`setup` seçtiğiniz klasör için indeks oluşturur. Eski klasörün indeksi yerinde kalır. `doctor` sonucunda `ready` görüyorsanız arama yapabilirsiniz. Örneklere dönmek için `python3 calistir.py setup --demo --reconfigure` çalıştırın.

Arama, gizli dosyaları ve sembolik bağlantıları atlar. PDF, Word ve görselleri doğrudan okumaz. Yerel indeks belgelerin metnini de saklar. Arşivinizi paylaşmak istemiyorsanız kurulumdan sonra oluşan `.kaynak-arama` klasörünü paylaşmayın.

## Bir sonucun kaynağını kontrol etme

```sh
python3 calistir.py --json search "Chivas USA hangi sezonun ardından uzaklaştırıldı?"
```

Her sonucun `relative_path` alanında arşiv içindeki konumunu, `path` alanında tam yolunu bulursunuz. `quotes` içindeki her alıntının `start` konumu dahil, `end` konumu hariçtir. Dosya içeriğini yeniden okumak için sonuçtaki `source_id` değerini aşağıdaki komutta KIMLIK yerine yazın.

```sh
python3 calistir.py --json read-source KIMLIK
```

Bu komut modeli yüklemeden dosyayı okur. `current` dosya içeriğinin indekslendiği hâliyle aynı olduğunu, `changed` değiştiğini, `missing` artık o yolda bulunamadığını gösterir. Arama eski metni gösteriyorsa `python3 calistir.py update` çalıştırın.

## Geçmişte hangi karar geçerliydi?

Diyelim ki `eski.md` dosyasında PostgreSQL kullanma kararı, `yeni.md` dosyasında gelecek yıl SQLite’a geçiş planı var. İki dosyaya da dokunmadan, not klasörünüzün kökünde `.kaynak-arama-metadata.json` adlı bir dosya oluşturabilirsiniz.

```json
{
  "schema_version": 1,
  "documents": {
    "eski.md": {"valid_from": "2025-01-01"},
    "yeni.md": {
      "document_date": "2026-11-01",
      "valid_from": "2027-01-01",
      "supersedes": ["eski.md"]
    }
  }
}
```

```sh
python3 calistir.py update
python3 calistir.py --json search "Hangi veritabanını kullanıyoruz?" --as-of 2026-12-12
python3 calistir.py --json search "Hangi veritabanını kullanıyoruz?" --as-of 2027-01-01
```

| Sorgu tarihi | eski.md | yeni.md |
|---|---|---|
| 12 Aralık 2026 | Geçerli (`active`) | İleride yürürlüğe girecek (`future`) |
| 1 Ocak 2027 | Yerine yeni karar geçti (`superseded`) | Geçerli (`active`) |

Tarih bilgisi sıralamayı değiştirmez. Her iki belge de sonuçlarda görünebilir. `validity.status` alanını, aradığınız günle birlikte okuyun. Birbiriyle çelişen belgelerde program hangi beyanın doğru olduğuna karar vermez.

`document_date` belgenin yazıldığı gündür. Geçerlilik `valid_from` günü başlar. `valid_until` verilmişse o gün itibarıyla sona erer. Başlangıç tarihi olmayan bir notun geçerliliğini dosyanın değiştirilme tarihinden çıkarmayız. `--as-of` verilmezse bilgisayarın yerel tarihi kullanılır.

Aynı alanları Markdown dosyasının başındaki YAML bölümüne de yazabilirsiniz. İki yerde aynı alanı belirtirseniz program arşivin kökündeki JSON değerini kullanır. Dosya adlarını arşiv köküne göre yazın. Alt klasörleri ayırmak için Windows’ta da `/` kullanın.

## Sorun giderme

| Sorun | Ne yapabilirim? |
|---|---|
| İlk kurulum yarıda kaldı | `.kaynak-arama/kurulum.log` dosyasının son satırlarına bakın. İnternet bağlantısını ve boş disk alanını kontrol edip aynı kurulum komutunu tekrar çalıştırın. |
| Model dosyalarım zaten var | `python3 kurulum.py --demo --yes --e5-model-dir "/tam/yol/e5" --qa-model-dir "/tam/yol/qa" --no-download-models` ile mevcut dosyaları doğrulatın. |
| İndeks sürümü uyumsuz | Bu kurulumun seçili arşivini kontrol edip `python3 calistir.py index` ile indeksi yeniden oluşturun. |
| Tarih bilgisi okunamadı | Tarihleri YYYY-AA-GG biçiminde yazın. Birbirinin yerine geçen kayıtların döngü oluşturmadığını kontrol edin. |
| Kısa yanıt boş | İlgili paragrafları okuyun. Birden çok belgenin birlikte yanıtladığı bir soruda model tek bir ifade seçemeyebilir. |

[Ana sayfa](../README.md) · [Dil modeli bağlantısı](../AGENT_KURULUM.md)
