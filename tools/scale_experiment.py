#!/usr/bin/env python3
"""Run scale experiment across 480, 1480, and 5480 documents using real E5Encoder."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
TOOLS_DIR = PROJECT_ROOT / "tools"
for p in (str(SRC_DIR), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import torch  # noqa: E402

import analyze_quality  # noqa: E402
from kaynak_arama.encoder import E5Encoder  # noqa: E402
from kaynak_arama.service import (  # noqa: E402
    SnapshotCache,
    build_index,
    read_source,
    search_sources,
    search_with_snapshot,
)


FIXED_SETTINGS = {"chunk_words": 60, "chunk_overlap": 12, "excerpt_chars": 600}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    k = (len(ordered) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    return ordered[f] + (ordered[c] - ordered[f]) * (k - f)


def peak_rss_mib() -> float:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return rss / (1024.0 * 1024.0)
    return rss / 1024.0


def cpu_brand() -> str:
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
            if out:
                return out
        except Exception:
            pass
    return platform.processor() or platform.machine()


def populate_archive(
    target_corpus: Path,
    xquad_corpus: Path,
    distractor_corpus: Path,
    distractors_per_lang: int,
) -> int:
    if target_corpus.exists():
        shutil.rmtree(target_corpus)
    target_corpus.mkdir(parents=True, exist_ok=True)

    count = 0
    for lang in ("en", "tr"):
        src_dir = xquad_corpus / lang
        dst_dir = target_corpus / lang
        dst_dir.mkdir(parents=True, exist_ok=True)
        for f in sorted(src_dir.glob("*.md")):
            shutil.copy2(f, dst_dir / f.name)
            count += 1

    if distractors_per_lang > 0:
        for lang in ("tr", "en"):
            src_dir = distractor_corpus / lang
            dst_dir = target_corpus / f"wiki-{lang}"
            dst_dir.mkdir(parents=True, exist_ok=True)
            files = sorted(src_dir.glob("*.md"))
            if len(files) < distractors_per_lang:
                raise ValueError(f"Need {distractors_per_lang} {lang} distractors, found {len(files)}")
            for f in files[:distractors_per_lang]:
                shutil.copy2(f, dst_dir / f.name)
                count += 1
    return count


def load_eval_queries(eval_dir: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    sources_path = eval_dir / "sources.jsonl"
    source_lang: dict[str, str] = {}
    for line in sources_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            obj = json.loads(line)
            source_lang[obj["source_id"]] = obj["language"]

    queries_path = eval_dir / "queries-final.jsonl"
    queries = [
        json.loads(line)
        for line in queries_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return queries, source_lang


def run_size(
    size: int,
    encoder: E5Encoder,
    xquad_corpus: Path,
    distractor_corpus: Path,
    queries: list[dict[str, Any]],
    source_lang: dict[str, str],
    weak_threshold: float,
    keep_5480_archive: Path | None,
    keep_5480_index: Path | None,
) -> dict[str, Any]:
    if size < 480 or (size - 480) % 2 != 0:
        raise ValueError(f"Unsupported size: {size}")
    distractors_per_lang = (size - 480) // 2

    persist = size == 5480 and keep_5480_archive is not None and keep_5480_index is not None
    tmp_ctx = None if persist else tempfile.TemporaryDirectory()
    try:
        if persist:
            assert keep_5480_archive is not None and keep_5480_index is not None
            corpus_dir = keep_5480_archive
            index_dir = keep_5480_index
            if index_dir.exists():
                shutil.rmtree(index_dir)
        else:
            assert tmp_ctx is not None
            base = Path(tmp_ctx.name)
            corpus_dir = base / "corpus"
            index_dir = base / "index"

        doc_count = populate_archive(corpus_dir, xquad_corpus, distractor_corpus, distractors_per_lang)
        settings = {**FIXED_SETTINGS, "weak_threshold": weak_threshold}

        t0 = time.perf_counter()
        build_res = build_index(corpus_dir, index_dir, encoder=encoder, settings=settings)
        index_elapsed = time.perf_counter() - t0

        sqlite_path = index_dir / "index.sqlite3"
        sqlite_bytes = sqlite_path.stat().st_size if sqlite_path.is_file() else 0

        # Warm-up (5 queries)
        warmup_queries = queries[:5]
        for q in warmup_queries:
            search_sources(index_dir, q["text"], encoder=encoder)

        # 1. One-shot search_sources (60 queries) + collect retrieval quality rows
        oneshot_ms: list[float] = []
        rows: list[dict[str, Any]] = []
        top1_source_ids: list[str] = []

        for q in queries:
            s0 = time.perf_counter()
            resp = search_sources(index_dir, q["text"], encoder=encoder)
            oneshot_ms.append((time.perf_counter() - s0) * 1000.0)

            results = resp["results"]
            rel_ids = set(q["relevant_source_ids"])
            q_lang = q["language"]

            first_rank = None
            same_hit5 = False
            cross_hit5 = False
            for r in results:
                sid = r["source_id"]
                if sid in rel_ids:
                    if first_rank is None:
                        first_rank = int(r["rank"])
                    slang = source_lang.get(sid)
                    if slang == q_lang:
                        same_hit5 = True
                    elif slang is not None:
                        cross_hit5 = True

            top1 = results[0] if results else None
            if top1 is not None:
                top1_source_ids.append(top1["source_id"])

            rows.append({
                "panel": f"scale-{size}",
                "language": q_lang,
                "direction": None,
                "answerable": True,
                "first_relevant_rank": first_rank,
                "hit5": first_rank is not None and first_rank <= 5,
                "same_language_hit5": same_hit5,
                "cross_language_hit5": cross_hit5,
                "top_score": float(top1["score"]) if top1 else None,
                "top_status": top1["match_status"] if top1 else None,
            })

        # 2. Warm SnapshotCache search_with_snapshot (5 warmups + 60 measured)
        cache = SnapshotCache()
        for q in warmup_queries:
            search_with_snapshot(index_dir, q["text"], encoder=encoder, snapshot_cache=cache)
        cached_ms: list[float] = []
        for q in queries:
            s0 = time.perf_counter()
            search_with_snapshot(index_dir, q["text"], encoder=encoder, snapshot_cache=cache)
            cached_ms.append((time.perf_counter() - s0) * 1000.0)

        # 3. read_source latency (5 warmups + 60 measured)
        for sid in top1_source_ids[:5]:
            read_source(index_dir, sid)
        read_ms: list[float] = []
        for sid in top1_source_ids:
            s0 = time.perf_counter()
            read_res = read_source(index_dir, sid)
            read_ms.append((time.perf_counter() - s0) * 1000.0)
            if read_res["status"] != "current":
                raise RuntimeError(f"Unexpected read_source status: {read_res['status']}")

        metrics = analyze_quality.summarize_rows(rows)

        return {
            "archive_size": size,
            "documents_indexed": build_res["documents"],
            "expected_documents": doc_count,
            "distractors_per_lang": distractors_per_lang,
            "chunks": build_res["chunks"],
            "index_seconds": round(index_elapsed, 4),
            "sqlite_bytes": sqlite_bytes,
            "sqlite_mib": round(sqlite_bytes / (1024.0 * 1024.0), 3),
            "peak_rss_mib": round(peak_rss_mib(), 2),
            "latency_ms": {
                "search_oneshot": {
                    "n": len(oneshot_ms),
                    "p50": round(percentile(oneshot_ms, 50), 3),
                    "p95": round(percentile(oneshot_ms, 95), 3),
                    "mean": round(statistics.mean(oneshot_ms), 3),
                },
                "search_cached_snapshot": {
                    "n": len(cached_ms),
                    "p50": round(percentile(cached_ms, 50), 3),
                    "p95": round(percentile(cached_ms, 95), 3),
                    "mean": round(statistics.mean(cached_ms), 3),
                },
                "read_source": {
                    "n": len(read_ms),
                    "p50": round(percentile(read_ms, 50), 3),
                    "p95": round(percentile(read_ms, 95), 3),
                    "mean": round(statistics.mean(read_ms), 3),
                },
            },
            "quality": {
                "overall": metrics["overall"],
                "by_query_language": metrics["panels"][f"scale-{size}"]["by_query_language"],
            },
            "persisted_index_dir": str(index_dir.relative_to(PROJECT_ROOT)) if persist else None,
            "persisted_archive_dir": str(corpus_dir.relative_to(PROJECT_ROOT)) if persist else None,
        }
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", default="480,1480,5480", help="Comma-separated archive sizes")
    parser.add_argument("--model-dir", default=".runtime/mac-e5-fresh-20261208")
    parser.add_argument("--xquad-corpus", default="fixtures/xquad/corpus")
    parser.add_argument("--distractor-corpus", default=".runtime/scale-corpus-20261216")
    parser.add_argument("--eval-dir", default="evaluation")
    parser.add_argument("--freeze", default="artifacts/quality/freeze-20261216.json")
    parser.add_argument("--output", default="artifacts/scale/20261216/scale-results.json")
    parser.add_argument("--keep-5480-archive", default=".runtime/scale-archive-5480-20261216")
    parser.add_argument("--keep-5480-index", default=".runtime/scale-index-5480-20261216")
    parser.add_argument("--merge", action="store_true", help="Merge into existing output JSON by archive_size")
    args = parser.parse_args(argv)

    sizes = [int(s.strip()) for s in args.sizes.split(",") if s.strip()]
    freeze_data = json.loads(Path(args.freeze).read_text(encoding="utf-8"))
    weak_threshold = float(freeze_data["settings"]["weak_threshold"])
    queries, source_lang = load_eval_queries(Path(args.eval_dir))

    t_load0 = time.perf_counter()
    encoder = E5Encoder(model_dir=Path(args.model_dir).resolve())
    model_load_seconds = time.perf_counter() - t_load0

    existing_runs: dict[int, dict[str, Any]] = {}
    out_path = Path(args.output)
    if args.merge and out_path.is_file():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        for r in prev.get("runs", []):
            existing_runs[int(r["archive_size"])] = r

    for size in sizes:
        print(f"Running scale experiment for size={size}...", flush=True)
        res = run_size(
            size=size,
            encoder=encoder,
            xquad_corpus=Path(args.xquad_corpus).resolve(),
            distractor_corpus=Path(args.distractor_corpus).resolve(),
            queries=queries,
            source_lang=source_lang,
            weak_threshold=weak_threshold,
            keep_5480_archive=Path(args.keep_5480_archive).resolve(),
            keep_5480_index=Path(args.keep_5480_index).resolve(),
        )
        existing_runs[size] = res
        print(
            f"Size {size}: index={res['index_seconds']}s, chunks={res['chunks']}, "
            f"sqlite={res['sqlite_mib']} MiB, oneshot_p50={res['latency_ms']['search_oneshot']['p50']}ms, "
            f"cached_p50={res['latency_ms']['search_cached_snapshot']['p50']}ms, "
            f"read_p50={res['latency_ms']['read_source']['p50']}ms, "
            f"Hit@1={res['quality']['overall']['hit1']:.4f}, Hit@5={res['quality']['overall']['hit5']:.4f}",
            flush=True,
        )

    payload = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "product_commit": "93a8208d32b7110bcbf59b21fe01a2c33a881432",
        "weak_threshold": weak_threshold,
        "model_load_seconds": round(model_load_seconds, 4),
        "environment": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu": cpu_brand(),
            "cpu_count": os.cpu_count(),
            "python": platform.python_version(),
            "torch": torch.__version__,
            "torch_num_threads": torch.get_num_threads(),
        },
        "limitations": [
            "XQuAD queries were previously seen during development; not blind validation.",
            "Wikipedia distractor articles are unjudged; a relevant distractor ranked above XQuAD counts as a miss.",
        ],
        "runs": [existing_runs[k] for k in sorted(existing_runs.keys())],
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
