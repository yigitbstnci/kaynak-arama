# `gelistirme-v1` Alan Dışı Kontrol Sonuçları

> **Not:** `gelistirme-v1`, ekip tarafından hazırlanmış geliştirme verisidir; bağımsız veya kör doğrulama seti değildir. Bu veri üzerinde eşik veya parametre ayarı yapılmamıştır.

- **Tarih (UTC):** `2026-12-16T09:28:36.438200+00:00`
- **Kullanılan sabit zayıflık eşiği (`weak_threshold`):** `0.8099063932895660` (`artifacts/quality/freeze-20261216.json`)
- **Belge / Parça sayısı:** 16 belge, 70 parça

## Cevaplanabilir Sorgular Özeti (n = 15)

| Kapsam | n | Hit@1 | Hit@5 | MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| Genel | 15 | 11/15 (0.7333) | 14/15 (0.9333) | 0.8333 |
| `en-en` | 3 | 3/3 (1.0000) | 3/3 (1.0000) | 1.0000 |
| `en-tr` | 5 | 5/5 (1.0000) | 5/5 (1.0000) | 1.0000 |
| `tr-en` | 4 | 1/4 (0.2500) | 3/4 (0.7500) | 0.5000 |
| `tr-tr` | 3 | 2/3 (0.6667) | 3/3 (1.0000) | 0.8333 |

## Cevapsız Sorgular (Sabit Dev-Freeze Eşiği İle)

| Sorgu | Dil | Top-1 Belge | Top-1 Skor | Eşik Altında mı? | `match_status` |
| --- | --- | --- | ---: | --- | --- |
| `Q011` | `tr` | `en/upload-reset.txt` | 0.8039 | Evet | `weak` |
| `Q012` | `en` | `en/cedar-expense-receipts.txt` | 0.8553 | Hayır | `candidate` |

## Sorgu Bazlı Ayrıntı (Cevaplanabilir)

| Sorgu | Yön | İlgili Belge(ler) | İlk İlgili Sıra | Tümü Top-5'te mi? | Top-1 Skor | `match_status` |
| --- | --- | --- | ---: | --- | ---: | --- |
| `Q001` | `tr-tr` | `tr/gezgin-depolama-karari.md` | 1 | Evet | 0.8739 | `candidate` |
| `Q002` | `en-tr` | `tr/gezgin-depolama-karari.md` | 1 | Evet | 0.8314 | `candidate` |
| `Q003` | `tr-tr` | `tr/dokuma-atolye-iade.md` | 1 | Evet | 0.9128 | `candidate` |
| `Q004` | `en-tr` | `tr/dokuma-atolye-iade.md` | 1 | Evet | 0.8430 | `candidate` |
| `Q005` | `en-en` | `en/harbor-export.md` | 1 | Evet | 0.8745 | `candidate` |
| `Q006` | `tr-en` | `en/harbor-export.md` | 2 | Evet | 0.8049 | `weak` |
| `Q007` | `en-en` | `en/orbit-notebook-lock.md` | 1 | Evet | 0.8989 | `candidate` |
| `Q008` | `tr-en` | `en/orbit-notebook-lock.md` | 2 | Evet | 0.8314 | `candidate` |
| `Q009` | `tr-en` | `en/reed-field-notebook.md` | - | Hayır | 0.8166 | `candidate` |
| `Q010` | `en-tr` | `tr/kavsak-toplanti-ilk.md, tr/kavsak-toplanti-sonra.txt` | 1 | Evet | 0.8583 | `candidate` |
| `Q013` | `tr-en` | `mixed/release-handoff.md` | 1 | Evet | 0.8376 | `candidate` |
| `Q014` | `en-tr` | `mixed/kiyi-materials.txt` | 1 | Evet | 0.8064 | `weak` |
| `Q015` | `tr-tr` | `tr/yedek-isletimi.txt` | 2 | Evet | 0.8493 | `candidate` |
| `Q016` | `en-tr` | `tr/masa-ag-baglanti.txt` | 1 | Evet | 0.8385 | `candidate` |
| `Q017` | `en-en` | `en/upload-reset.txt` | 1 | Evet | 0.8993 | `candidate` |

## Güncelleme Senaryoları (`scenarios/steps.json` + `update_index`)

| Adım | İşlem | Belge | Durum | Yeniden Kodlanan / Tekrar Kullanılan Parça |
| --- | --- | --- | --- | --- |
| `S01` | `add` | `D017` | GEÇTİ | 1 / 70 |
| `S02` | `replace_body` | `D002` | GEÇTİ | 1 / 70 |
| `S03` | `replace_metadata` | `D004` | GEÇTİ | 0 / 71 |
| `S04` | `delete` | `D009` | GEÇTİ | 0 / 69 |
| `S05` | `rename` | `D010` | GEÇTİ | 0 / 69 |
