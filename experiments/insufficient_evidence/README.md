# Yetersiz kanıt deneyi

Bu bağımsız deney `codex/insufficient-evidence-experiment` dalındadır;
ana ürünün src/CLI/MCP/şema ve varsayılanlarına müdahale etmez.
[Sonuç karşılaştırması](RESULTS.md), [önceden tanımlı protokol](PROTOCOL.md)
ve [ham kanıtların yayın kopyaları](../../artifacts/insufficient-evidence/README.md).

Worktree kökünde, mevcut baseline sanal ortamı ve modeliyle:

```sh
BASELINE=/path/to/baseline
PYTHONPATH="$PWD/src:$PWD" "$BASELINE/.venv/bin/python" -m experiments.insufficient_evidence.cli --index /path/to/experiment/index --model-dir /path/to/e5-base --query "yigit bostancı kimdir" --threshold 0.8053948879241943 --mode score
```

`--mode score_and_name` ek sınırlı isim kontrolünü açar. Eşik zorunludur;
üretim için önerilen genel eşik değildir. JSON deney arayüzüdür; ürün MCP
şemasında `insufficient_evidence` desteği varmış gibi kullanılmaz.

Yeni koşu için `python -m experiments.insufficient_evidence.run freeze --help`
ve `run --help` seçenekleri kullanılır. Freeze, baseline commit `ecd33dbe`
ve baseline'ın yerel `artifacts/quality/` operasyonel dev/final kayıtlarını
bekler; model ve kaynak dosyalarını değiştirmez. Bu yerel kayıtlar Git'te yoktur.
Yayımlanan portable kayıtlar okuma/denetim içindir; çalıştırılabilir freeze
veya eksiksiz temiz-makine yeniden üretim paketi sayılmaz.
