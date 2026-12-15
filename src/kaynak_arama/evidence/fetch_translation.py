"""Explicit opt-in download of the pinned TR->EN translation assets. No text is transmitted."""
from __future__ import annotations

import argparse
from pathlib import Path

from kaynak_arama.assets import PreparationError, prepare_model


def download(directory, *, offline: bool = False) -> dict:
    """Verify or atomically download pinned Marian translation assets via shared assets engine."""
    directory = Path(directory)
    try:
        return prepare_model(directory, model="translation", download=not offline)
    except PreparationError as exc:
        raise ValueError(str(exc)) from exc


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--offline", action="store_true")
    parsed = parser.parse_args()
    download(parsed.directory, offline=parsed.offline)
