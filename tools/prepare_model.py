#!/usr/bin/env python3
"""Verify pinned model files, or explicitly download missing/invalid files.

Thin CLI wrapper around kaynak_arama.assets; importing it does not load any model.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from urllib.request import urlopen

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from kaynak_arama import assets  # noqa: E402
from kaynak_arama.assets import PreparationError  # noqa: E402


def _manifest_path() -> Path:
    root = Path(__file__).resolve().parents[1]
    packaged = root / "src" / "kaynak_arama" / "model_spec.json"
    return packaged if packaged.is_file() else root / "provenance" / "e5-base.json"


def prepare_model(model_dir: str | Path, *, manifest: str | Path | None = None,
                  download: bool = False, model: str = "e5") -> dict:
    resolved_manifest = manifest if manifest is not None else (_manifest_path() if model == "e5" else None)
    allowed = {"intfloat/multilingual-e5-base"} if model == "e5" else None
    return assets.prepare_model(
        model_dir, manifest=resolved_manifest, download=download,
        model=model, opener=urlopen, allowed_repos=allowed,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True, help="Hazırlanacak/doğrulanacak model dizini.")
    parser.add_argument("--manifest", type=Path, help="Sabit model dosya manifesti; varsayılan ürün manifesti.")
    parser.add_argument("--model", choices=["e5", "qa", "translation"], default="e5")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--download", action="store_true", help="Eksik/bozuk dosyaları sabit revision'dan edin.")
    mode.add_argument("--verify-only", action="store_true", help="Yalnız yerel doğrulama; varsayılan davranış.")
    args = parser.parse_args(argv)
    try:
        result = prepare_model(args.model_dir, manifest=args.manifest, download=args.download, model=args.model)
    except (PreparationError, OSError, ValueError) as exc:
        print(json.dumps({"status": "error", "message": str(exc), "model_loaded": False},
                         ensure_ascii=False))
        return 3
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
