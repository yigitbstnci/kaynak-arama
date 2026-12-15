"""Lightweight runtime configuration helpers; no heavy imports."""
from __future__ import annotations

import os


def torch_num_threads(default: int = 4) -> int:
    """Return configured CPU thread count from KAYNAK_ARAMA_THREADS or default."""
    raw = os.environ.get("KAYNAK_ARAMA_THREADS", "").strip()
    if raw:
        try:
            value = int(raw)
            if value >= 1:
                return value
        except ValueError:
            pass
    return default


def configure_torch_threads(torch_module, default: int = 4) -> int:
    """Apply consistent CPU thread count across E5, QA and Marian models."""
    threads = torch_num_threads(default)
    torch_module.set_num_threads(threads)
    return threads
