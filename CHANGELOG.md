# Değişiklik Günlüğü (Changelog)

Bu dosya Kaynak Arama'nın genel sürümlerini özetler.

## [1.0.0] - 2026-12-17

İlk genel ürün sürümü.

### Eklenenler
- **Tek temiz CLI ve MCP arayüzü:** `kaynak-arama` ve `kaynak-arama-mcp` komutları doğrudan tam bağlamlı arama, oturum ve Preserve işlevlerini sunar.
- **Salt okunur MCP bağlantı yardımcısı:** `kaynak-arama connect <claude-desktop|cursor|codex|vscode>` (isteğe bağlı `--project` ve `--json`) harici hiçbir dosyaya dokunmadan işletim sistemine özel hedef yolu ve kopyala-yapıştır yapılandırma bloğunu gösterir.
- **Hibrit kurulum dizini:** `pipx`/`uv`/`pip` kurulumları varsayılan olarak `~/.kaynak-arama/` dizinini kullanır; taşınabilir `kurulum.py`/`calistir.py` akışı klasör içi `.kaynak-arama/` yalıtımını korur.
- **Paket içi mini demo arşivi:** `src/kaynak_arama/examples/` altında 8 özgün, MIT lisanslı TR/EN örnek not; `--demo` hem repo hem wheel/pipx kurulumlarında aynı şekilde çalışır.
- **Model indirme ilerleme göstergesi:** İndirme sırasında `stderr` üzerinde canlı MB ve yüzde ilerlemesi.
- **Açık kaynak paketi ve dağıtım:** MIT `LICENSE`, üçüncü parti model atıfları (`NOTICE`), `README.en.md`, `CONTRIBUTING.md`, esnek bağımlılık aralıkları ve GitHub Releases + isteğe bağlı PyPI yayın iş akışı.

### Değiştirilenler ve Kaldırılanlar
- Kullanıcıyı ilgilendirmeyen araştırma, deney, kanıt, XQuAD fixture ve akademik süreç dosyaları `main` dalından ayrıldı. Tüm 0.4.0 akademik/araştırma kayıtları Git geçmişinde [`archive/academic-0.4.0`](https://github.com/yigitbstnci/kaynak-arama/tree/archive/academic-0.4.0) etiketiyle korunmaktadır.
- Eski `kaynak-arama-e03` / `kaynak-arama-e03-mcp` komut adları ve `.venv-e03` varsayılan ortam adı kaldırılarak `kaynak-arama` / `kaynak-arama-mcp` ve `.venv` standartlaştırıldı.

## [0.4.0] — Arşiv (`archive/academic-0.4.0`)
- Bağlamlı arama (heading path), tarihli geçerlilik (`--as-of`), en fazla iki aramalı host güdümlü oturumlar, Preserve çift dilli araması, Senaryo B bellek/önbellek optimizasyonları ve akademik değerlendirme kanıtları.
