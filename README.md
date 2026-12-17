# Kaynak Arama

Türkçe bir soru sorduğunuzda yanıt İngilizce bir notta kalmış olabilir. Kaynak Arama, seçtiğiniz klasördeki Markdown ve düz metin dosyalarını anlam benzerliğine göre arar. Her sonuçta dosyanın yolunu ve soruyla ilgili bölümü gösterir. Böylece bir bilgiyi hangi belgeden aldığınızı kontrol edebilirsiniz.

Örnek arşivde **“Chivas USA hangi sezonun ardından uzaklaştırıldı?”** diye sorduğumuzda program **2014 MLS** ifadesini seçti. Türkçe kaynaktaki cümleyi de yanıtın yanında gösterdi.

> Ancak Chivas, 2014 MLS sezonunun ardından uzaklaştırıldı ve ikinci bir MLS takımının 2018'de dönmesi programlandı.

Aynı cümlede iki yıl geçiyor. Alıntıyı görebilmek, 2014’ün uzaklaştırma sezonunu, 2018’in ise başka bir takımın planlanan dönüşünü anlattığını ayırt etmeyi sağlıyor.

[Örneğin Türkçe kaynağı](fixtures/xquad/corpus/tr/xquad-paragraph-00af272d86fb00fb542d-tr.md) · [İngilizce kaynağı](fixtures/xquad/corpus/en/xquad-paragraph-00af272d86fb00fb542d-en.md)

[İsteğe bağlı preserve araması](docs/PRESERVE.md), Türkçe soruyu İngilizce de arar ve özgün ret kararını korur.

## İlk arama

Python 3.12 veya 3.13 gerekir. ZIP’i bir klasöre çıkarın ve terminali `kurulum.py` dosyasının bulunduğu klasörde açın. İlk kurulumda paketleri ve iki modeli indirmek için internet bağlantısı gerekir. Model dosyaları yaklaşık 2,25 GB yer tutar. Python paketleri ve arama indeksi için ek alan gerekir.

**macOS veya Linux**

```sh
python3 kurulum.py --demo --yes
python3 calistir.py search "Chivas USA hangi sezonun ardından uzaklaştırıldı?"
```

**Windows PowerShell**

```powershell
py -3.13 kurulum.py --demo --yes
py -3.13 calistir.py search "Chivas USA hangi sezonun ardından uzaklaştırıldı?"
```

Windows’ta Python 3.12 kuruluysa `py -3.12` kullanın. Kurulum doğrudan tek `fixtures/` dizinini (`fixtures/xquad/corpus/` 480 XQuAD, `fixtures/gelistirme-v1/corpus/` 16 proje notu ve `fixtures/senaryolar/` 24 tarihli/çapraz dilli/iki adımlı 0.4.0 senaryosu) indeksler. Daha sonra yalnızca ikinci komutu çalıştırmanız yeterli. Arama ve metinden yanıt seçimi bilgisayarınızda çalışır. API anahtarı gerekmez.

## Kendi dosyalarınızda arama

Örneklerden kendi arşivinize geçmek için ilk komutta notlarınızın bulunduğu klasörü belirtin. Program alt klasörlerdeki UTF-8 kodlu `.md` ve `.txt` dosyalarını da okur. Kaynak dosyalarınızı değiştirmez.

```sh
python3 calistir.py setup --archive "/notlarimin/tam/yolu" --reconfigure
python3 calistir.py search "Veritabanı seçimini neden değiştirdik?"
```

Program arşivi indekslerken oluşturduğu vektörleri sonraki aramalarda yeniden kullanır. Dosya eklediğinizde, sildiğinizde veya bir notu düzenlediğinizde indeksi güncelleyin.

```sh
python3 calistir.py update
```

## Sonuçları okuma

Program en fazla beş farklı dosya gösterir. Bir dosyanın üst sırada yer alması, sorunun yanıtını içerdiği anlamına gelmez. Model kısa bir yanıt seçemediğinde de ilgili alıntıları inceleyebilirsiniz.

Bir notun değişip değişmediğini dosya içeriğinden, bir kararın hangi tarihte geçerli olduğunu ise belgede belirtilen tarihlerden kontrol ederiz. Geçerlilik bilgisi yoksa durum `unknown` görünür. Belirli bir gün için arama yaparken `--as-of` kullanabilirsiniz.

```sh
python3 calistir.py --json search "Hangi veritabanını kullanıyorduk?" --as-of 2026-12-01
```

JSON çıktısında `results` dosyaları ve alıntıları, `best_answer` ise modelin seçtiği metni ve kaynağını içerir. Tarih seçimi arşivde tuttuğunuz belgeleri o güne göre değerlendirir. Silinmiş dosyaların eski hâllerini geri getirmez.

## Yöntem ve kullanım

[Proje raporu](docs/PROJE.md) aramanın nasıl çalıştığını, denediğimiz yöntemleri ve sonuçların sınırlarını anlatıyor. [Kullanım kılavuzunda](docs/KULLANIM.md) tarih bilgisi ekleme, dosya okuma ve kurulum sorunlarını çözme örnekleri var.

Bir dil modeliyle çalışıyorsanız [MCP bağlantı kılavuzunu](AGENT_KURULUM.md) kullanabilirsiniz. Model, ilk aramada eksik kalan bir ayrıntı için kaynakta geçen bir ifadeyle ikinci bir arama yapabilir. Yukarıdaki `search` komutu tek arama yapar.

**Sürüm 0.4.0** · BİL 4129 Doğal Dil İşlemeye Giriş · [Modeller ve örnek verinin kaynakları](docs/PROJE.md#kaynaklar)
