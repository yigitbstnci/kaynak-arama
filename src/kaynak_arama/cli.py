"""Thin JSON CLI over the shared service API. No model work happens on import."""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .errors import SourceSearchError


class _ArgumentError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _ArgumentError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="kaynak-arama", description="Yerel arşivde kaynak dosyalarını bul.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("index", "Arşiv için kalıcı indeks oluştur."),
                            ("update", "Dosya değişikliklerini indekse yansıt.")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--root", required=True, help="Arşiv kökü.")
        command.add_argument("--index", required=True, help="Kalıcı indeks dizini.")
        command.add_argument("--model-dir", help="Önceden hazırlanmış E5-base dizini.")
    search = commands.add_parser("search", help="İlk beş farklı kaynak dosyasını bul.")
    search.add_argument("--index", required=True, help="Kalıcı indeks dizini.")
    search.add_argument("--query", required=True, help="Sorgu metni.")
    search.add_argument("--model-dir", help="Önceden hazırlanmış E5-base dizini.")
    read = commands.add_parser("read-source", help="Kaynağı modeli yüklemeden oku.")
    read.add_argument("--index", required=True, help="Kalıcı indeks dizini.")
    read.add_argument("--source-id", required=True, help="Arama sonucundaki kaynak kimliği.")
    return parser


def _error(code: str, message: str, *, retryable: bool = False) -> dict:
    return {"schema_version": "1.0", "status": "error",
            "error": {"code": code, "message": message, "retryable": retryable}}


def _emit(payload: dict) -> None:
    # Reject NaN/Infinity rather than printing a non-standard JSON success body.
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, allow_nan=False) + "\n")


def main(argv: Sequence[str] | None = None) -> int:
    # JSON, help and diagnostics use UTF-8 even with a legacy Windows/pipe
    # encoding. Embedded callers may supply StringIO or other text streams.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    try:
        args = _parser().parse_args(argv)
    except _ArgumentError as exc:
        _emit(_error("INVALID_ARGUMENTS", str(exc)))
        return 2

    # The service owns validation, source reading, model loading and ranking.
    # In particular read_source must remain independent of the encoder path.
    try:
        from . import service

        if args.command == "index":
            payload = service.build_index(args.root, args.index, model_dir=args.model_dir)
        elif args.command == "update":
            payload = service.update_index(args.root, args.index, model_dir=args.model_dir)
        elif args.command == "search":
            payload = service.search_sources(args.index, args.query, model_dir=args.model_dir)
        else:
            payload = service.read_source(args.index, args.source_id)
        _emit(payload)
        return 0
    except SourceSearchError as exc:
        _emit(exc.to_dict())
        return 2 if exc.code in {"INVALID_ARGUMENTS", "INVALID_QUERY", "INVALID_SOURCE_ID"} else 3
    except Exception as exc:
        # The details are diagnostics, not invented source results.
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        _emit(_error("INTERNAL_ERROR", "Beklenmeyen çalışma hatası; ayrıntı stderr çıktısındadır."))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
