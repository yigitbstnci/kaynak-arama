"""JSON CLI: python -m experiments.insufficient_evidence.cli --help.

This separate experiment does not replace the product CLI. The optional corpus
inventory reads all indexed snapshot texts once and never reads live sources or
loads a second model. Batch callers should construct/reuse CorpusEvidence.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot

from .policy import CorpusEvidence, apply_policy


class _ArgumentError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _ArgumentError(message)


def _threshold(value):
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("threshold must be finite") from exc
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError("threshold must be finite")
    return number


def _emit(payload):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, allow_nan=False) + "\n")


def _error(code, message):
    return {"schema_version": "1.0", "status": "error", "error": {
        "code": code, "message": message, "retryable": False}}


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    parser = _Parser(description="Deneysel kaynak kanıtı kararı; puan olasılık değildir.")
    parser.add_argument("--index", required=True)
    parser.add_argument("--model-dir")
    parser.add_argument("--query", required=True)
    parser.add_argument("--threshold", type=_threshold, required=True)
    parser.add_argument("--mode", choices=("score", "score_and_name"), default="score")
    try:
        args = parser.parse_args(argv)
    except _ArgumentError as exc:
        _emit(_error("INVALID_ARGUMENTS", str(exc)))
        return 2
    try:
        raw = service.search_sources(args.index, args.query, model_dir=args.model_dir)
        corpus = None
        if args.mode == "score_and_name":
            snapshot = read_snapshot(args.index)
            if snapshot["state"]["snapshot_id"] != raw["snapshot_id"]:
                raise SourceSearchError("INDEX_BUSY", "Index changed during experimental search; retry.", True)
            corpus = CorpusEvidence.from_texts(doc["text"] for doc in snapshot["documents"])
        _emit(apply_policy(raw, threshold=args.threshold, mode=args.mode, corpus=corpus))
        return 0
    except SourceSearchError as exc:
        _emit(exc.to_dict())
        return 2 if exc.code in {"INVALID_ARGUMENTS", "INVALID_QUERY"} else 3
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        _emit(_error("INTERNAL_ERROR", "Beklenmeyen çalışma hatası; ayrıntı stderr çıktısındadır."))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
