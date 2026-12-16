"""Re-measure read_source (uncached vs CatalogCache) and cached search on the 5,480-file scale index."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from kaynak_arama import index as index_mod  # noqa: E402
from kaynak_arama import service  # noqa: E402
from kaynak_arama.encoder import E5Encoder  # noqa: E402


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def summarize_ms(samples_ms: list[float]) -> dict[str, float]:
    return {
        "n": len(samples_ms),
        "min_ms": round(min(samples_ms), 3),
        "mean_ms": round(sum(samples_ms) / len(samples_ms), 3),
        "p50_ms": round(percentile(samples_ms, 50.0), 3),
        "p95_ms": round(percentile(samples_ms, 95.0), 3),
        "max_ms": round(max(samples_ms), 3),
    }


def git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(PROJECT), "rev-parse", "HEAD"],
            text=True,
        ).strip()
    except Exception:
        return "unknown"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index-dir", default=str(PROJECT / ".runtime/scale-index-5480-20261216"))
    parser.add_argument("--model-dir", default=str(PROJECT / ".runtime/mac-e5-fresh-20261208"))
    parser.add_argument("--queries", default=str(PROJECT / "evaluation/queries-final.jsonl"))
    parser.add_argument("--output", default=str(PROJECT / "artifacts/scale/20261216/read-cache-remeasure.json"))
    parser.add_argument("--warmups", type=int, default=5)
    args = parser.parse_args(argv)

    index_dir = Path(args.index_dir).resolve(strict=True)
    model_dir = Path(args.model_dir).resolve(strict=True)
    queries_path = Path(args.queries).resolve(strict=True)
    output_path = Path(args.output).resolve()

    rows = [json.loads(line) for line in queries_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    queries = [row["text"] for row in rows if row.get("answerable", True)]
    if len(queries) != 60:
        raise SystemExit(f"Expected 60 answerable final queries, got {len(queries)}")

    encoder = E5Encoder(model_dir)
    # Trigger model load outside query timing.
    encoder.encode(["warmup"], role="query")
    import torch

    snapshot_cache = service.SnapshotCache()
    # Warm up SnapshotCache + 5 queries
    for q in queries[: args.warmups]:
        service.search_with_snapshot(index_dir, q, encoder=encoder, snapshot_cache=snapshot_cache)

    cached_search_ms = []
    source_ids = []
    doc_count = 0
    chunk_count = 0
    snapshot_id = ""
    for q in queries:
        t0 = time.perf_counter()
        response, snap = service.search_with_snapshot(index_dir, q, encoder=encoder, snapshot_cache=snapshot_cache)
        cached_search_ms.append((time.perf_counter() - t0) * 1000.0)
        source_ids.append(response["results"][0]["source_id"])
        doc_count = len(snap["documents"])
        chunk_count = len(snap["chunks"])
        snapshot_id = snap["state"]["snapshot_id"]

    catalog_cache = service.CatalogCache()
    for sid in source_ids[: args.warmups]:
        service.read_source(index_dir, sid, catalog_cache=catalog_cache)

    cached_read_ms = []
    for sid in source_ids:
        t0 = time.perf_counter()
        res = service.read_source(index_dir, sid, catalog_cache=catalog_cache)
        cached_read_ms.append((time.perf_counter() - t0) * 1000.0)
        if res["status"] != "current":
            raise SystemExit(f"Unexpected read_source status: {res['status']}")

    for sid in source_ids[: args.warmups]:
        service.read_source(index_dir, sid)

    uncached_read_ms = []
    for sid in source_ids:
        t0 = time.perf_counter()
        res = service.read_source(index_dir, sid)
        uncached_read_ms.append((time.perf_counter() - t0) * 1000.0)
        if res["status"] != "current":
            raise SystemExit(f"Unexpected uncached read_source status: {res['status']}")

    payload = {
        "schema_version": "1.0",
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": git_head(),
        "index_sqlite_bytes": (index_dir / "index.sqlite3").stat().st_size,
        "snapshot_id": snapshot_id,
        "documents": doc_count,
        "chunks": chunk_count,
        "warmups": args.warmups,
        "queries_n": len(queries),
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "torch": torch.__version__,
            "torch_num_threads": torch.get_num_threads(),
        },
        "measurements": {
            "read_source_uncached": summarize_ms(uncached_read_ms),
            "read_source_catalog_cache": summarize_ms(cached_read_ms),
            "search_with_snapshot_cache": summarize_ms(cached_search_ms),
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(payload["measurements"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
