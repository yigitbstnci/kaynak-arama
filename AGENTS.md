# Kaynak Arama — ortak çalışma kuralları

Bu dizin yeni ürünün bağımsız çalışma alanıdır. Üst dizindeki araştırma
dosyaları ve insan katılımcıların kayıtları değiştirilmez. Ürün kapsamı için
`docs/arsiv/YOL_HARITASI.md`, `docs/arsiv/KAPSAM.md`, `docs/URUN_SOZLESMESI.md` ve
`docs/arsiv/KABUL_VE_TESLIM.md` okunur. Eski insan ekibinin hafta/kişisel kayıt
akışı burada agentlara uygulanmaz; insan katkısı veya test sonucu uydurulmaz.

- Kullanıcının altı giriş maddesini sırayla tamamla. `docs/arsiv/GIRIS_DURUMU.md`
  6. maddenin başladığını göstermeden ürün kodu geliştirme.
- İlk sürüm E5-base/CPU, yerel `.md/.txt`, TR/EN, kalıcı indeks, elle güncelleme,
  MCP + CLI ve Mac ARM64/Windows x64 içindir. Yeni model taraması, reranker ve
  üretken sorgu genişletme açma. Kapsam/hedef değişikliğini kullanıcıya sun.
- Ayrı uzmanlar aynı çalışma alanını kullanır. Koordinatör yazma sınırlarını
  görev başında bildirir. Başkasının dosyasını/diff'ini silme; çakışan dosyayı
  yeniden okuyup dar değişiklik yap. Ortak kilit/config/schema çıktısını tek
  yazar değiştirir. Git işlemlerini koordinatör yürütür; açık dosyaları belirterek
  stage eder. Geniş `git add`, branch değiştirme, reset/clean ve force push yapma.
- Bir iş kendi yazarı dışında biri tarafından kriter bazında incelenir.
  Testi yazmak ve çalıştırmak ürünün bütün kabul kapılarını geçirmez. Aynı PR'da
  düzeltme yap; eksik platform/ölçüm için 'doğrulanamadı' veya 'çalıştırılmadı' yaz.
- 480 XQuAD dosyası ve `evaluation/` etiketleri kullanılır. Final 60 farklı
  sorgudan en az 54'ünde ilk beş farklı dosyada bilinen geçerli kaynak gerekir.
  Önceden görülmüş veriyi bağımsız/kör doğrulama diye sunma. Finalde ayar seçme.
- Kesit, Unicode ofseti ve ham bayt hash'i tutarlı olmalı. Puan doğruluk
  yüzdesi değildir; zayıf aday gizlenmez. `read_source` modeli yüklemez.
- Gerekli testleri gerçekten çalıştır, komut/ortam/sonucu kanıta bağla.
  Mac araştırma sonucu Windows veya yeni ürün kurulumu kanıtı sayılmaz.
- Özel agent/harness ve skill dosyaları `.codex/` veya `.agents/` altında
  yerelde kalır. Ürün deposuna ekleme. Global Codex ayarı değiştirme.
  Kullanıcının istediği dağıtılabilir ürün kullanım skill'i bunun ayrı bir
  ürün çıktısıdır: `src/kaynak_arama/agent_skill/SKILL.md` paketlenir;
  kişisel `.agents/` ve `.codex/` kurulumları yine Git dışında kalır.

Yerel agent profilleri `.codex/agents/`, görev sınırları `.codex/team/`
altındadır. Bunlar kendiliğinden çalışan bir servis veya otomasyon değildir.
