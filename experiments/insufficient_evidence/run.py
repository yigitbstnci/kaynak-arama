"""Frozen, append-only E01 runner. No inference occurs in the freeze command.

Run with the baseline venv and PYTHONPATH=<worktree>/src:<worktree>. Cold CLI
singletons are deliberately a separate coordinator check, never inferred from
warm timings. Physical I/O, token counts, TL and unique/peak RSS are unmeasured.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

from .policy import CorpusEvidence, apply_policy

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASELINE_COMMIT = "ecd33dbe8f15193d672302a3463e35c81735511b"
ARMS = ("baseline", "score", "score_and_name")
LEGACY_THRESHOLD = 0.8099063634872437


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def digest(path):
    total = 0
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            total += len(block)
            hasher.update(block)
    return {"sha256": hasher.hexdigest(), "bytes": total}


def write_new(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def append_row(stream, value):
    stream.write(canonical(value) + b"\n")
    stream.flush()
    os.fsync(stream.fileno())


def calibrate(dev):
    """Strictly dev/mixed 40+40; count retention, not retrieval correctness.

    Neither selection/final rows nor prospective questions are accepted here.
    Equal BA uses highest threshold. Integer counts avoid rounded score ties.
    """
    if len(dev) != 80 or Counter(row["answerable"] for row in dev) != {True: 40, False: 40}:
        raise ValueError("calibration requires exactly 40 positive + 40 controlled dev rows")
    if any(row.get("split") != "dev" or row.get("panel") != "mixed" for row in dev):
        raise ValueError("calibration permits only mixed/dev rows")
    if len({(row["query_id"], row["answerable"]) for row in dev}) != 80:
        raise ValueError("duplicate calibration rows")
    scores = []
    for row in dev:
        raw = row["response"]
        if raw.get("status") != "ok" or not raw.get("results"):
            raise ValueError("calibration requires nonempty ok responses")
        value = max(result["score"] for result in raw["results"])
        if not math.isfinite(value):
            raise ValueError("non-finite calibration score")
        scores.append(value)
    candidates = sorted({*scores, math.nextafter(min(scores), -math.inf)})
    table = []
    for threshold in candidates:
        retained = sum(row["answerable"] and score >= threshold for row, score in zip(dev, scores))
        rejected_negatives = sum(not row["answerable"] and score < threshold
                                 for row, score in zip(dev, scores))
        table.append({"threshold": threshold, "positive_retained": retained,
                      "negative_rejected": rejected_negatives,
                      "balanced_accuracy": (retained + rejected_negatives) / 80})
    chosen = max((item for item in table if item["positive_retained"] >= 38),
                 key=lambda item: (item["balanced_accuracy"], item["threshold"]))
    return {"chosen": chosen, "positive_count": 40, "negative_count": 40,
            "minimum_retained": 38, "candidates": table,
            "legacy_reference_only": LEGACY_THRESHOLD}


def environment():
    return {"executable": sys.executable, "python": sys.version,
            "platform": platform.platform(), "machine": platform.machine(),
            "packages": {dist.metadata["Name"]: dist.version
                         for dist in importlib.metadata.distributions() if dist.metadata["Name"]}}


def git_head(directory):
    return subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()


def runtime():
    from kaynak_arama import service, index, encoder, sources, errors
    modules = (service, index, encoder, sources, errors)
    for module in modules:
        if not Path(module.__file__).resolve().is_relative_to(ROOT / "src"):
            raise RuntimeError(f"wrong runtime import: {module.__file__}")
    return service, index, encoder, {module.__name__: str(Path(module.__file__).resolve()) for module in modules}


def freeze(destination, baseline_root, model_dir):
    baseline_root, model_dir = Path(baseline_root).resolve(), Path(model_dir).resolve()
    if Path(destination).exists():
        raise FileExistsError(destination)
    if git_head(baseline_root) != BASELINE_COMMIT:
        raise ValueError("baseline HEAD differs from declared main commit")
    _, _, _, imports = runtime()
    dev_path = baseline_root / "artifacts/quality/dev-20261208/rows.jsonl"
    panels = {name: baseline_root / f"artifacts/quality/{name}/rows.jsonl"
              for name in ("final-mixed-20261208", "final-historical-20261208")}
    files = set(HERE.glob("*.py")) | set((ROOT / "src").rglob("*.py")) | set((ROOT / "src").rglob("*.json"))
    files.update([ROOT / "tests/test_insufficient_evidence.py", ROOT / "tests/test_abstention_experiment.py",
                  HERE / "PROTOCOL.md", HERE / "questions.jsonl", HERE / "user-examples.jsonl",
                  ROOT / "pyproject.toml", dev_path, *panels.values()])
    files.update(path for path in (ROOT / "evaluation").iterdir() if path.suffix in {".json", ".jsonl"})
    source_rows = rows(ROOT / "evaluation/sources.jsonl")
    if len(source_rows) != 480:
        raise ValueError("expected 480 corpus sources")
    for source in source_rows:
        path = ROOT / "fixtures/xquad" / source["fixture_path"]
        if digest(path)["sha256"] != source["content_sha256"]:
            raise ValueError(f"fixture mismatch: {path}")
        files.add(path)
    spec = json.loads((ROOT / "src/kaynak_arama/model_spec.json").read_text())
    for item in spec["files"]:
        path = model_dir / item["repository_path"]
        if digest(path)["sha256"] != item["sha256"]:
            raise ValueError(f"model mismatch: {path}")
        files.add(path)
    questions, diagnostics = rows(HERE / "questions.jsonl"), rows(HERE / "user-examples.jsonl")
    if len(questions) != 72 or len(diagnostics) != 2:
        raise ValueError("expected 72 prospective and 2 diagnostic questions")
    result = {"format": "e01-freeze-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "baseline_commit": BASELINE_COMMIT, "worktree_head": git_head(ROOT),
              "baseline_root": str(baseline_root), "worktree_root": str(ROOT),
              "model_dir": str(model_dir), "corpus_root": str(ROOT / "fixtures/xquad/corpus"),
              "calibration": calibrate(rows(dev_path)), "environment": environment(),
              "imports": imports, "replay_panels": {k: str(v) for k, v in panels.items()},
              "files": {str(path.resolve()): digest(path) for path in sorted(files)}}
    write_new(destination, result)
    return result


def verify_frozen(frozen):
    for path, expected in frozen["files"].items():
        if digest(path) != expected:
            raise ValueError(f"frozen input drift: {path}")
    if frozen["environment"] != environment():
        raise ValueError("runtime environment differs from freeze")
    if git_head(frozen["baseline_root"]) != frozen["baseline_commit"]:
        raise ValueError("baseline commit drift")
    if git_head(ROOT) != frozen["worktree_head"]:
        raise ValueError("worktree HEAD drift")
    _, _, _, imports = runtime()
    if imports != frozen["imports"]:
        raise ValueError("runtime import path drift")


def aggregate(paired, arms=ARMS):
    """Separate all/kind/language cells; do not pool replay panels."""
    groups = {}
    for row in paired:
        question = row["question"]
        keys = ("all", f"kind:{question['kind']}", f"language:{question['language']}",
                f"kind:{question['kind']}|language:{question['language']}")
        for arm in arms:
            body = row[arm]
            found = body.get("results", [])
            answerable = question["answerable"]
            valid = set(question.get("relevant_source_ids", []))
            excerpts = [item.get("excerpt", "") for item in found]
            metrics = {"n": 1, "answerable": int(answerable),
                       "hit5": int(answerable and any(item["source_id"] in valid for item in found[:5])),
                       "wrong_reject": int(answerable and not found),
                       "negative": int(not answerable), "negative_returned": int(not answerable and bool(found)),
                       "negative_empty": int(not answerable and not found), "results": len(found),
                       "excerpt_chars": sum(map(len, excerpts)),
                       "excerpt_utf8_bytes": sum(len(text.encode("utf-8")) for text in excerpts),
                       "canonical_json_bytes": len(canonical(body))}
            for key in keys:
                groups.setdefault(key, {}).setdefault(arm, Counter()).update(metrics)
    return groups


def percentiles(values):
    values = sorted(values)
    return {"n": len(values), "p50": statistics.median(values) if values else None,
            "p95": values[max(0, math.ceil(0.95 * len(values)) - 1)] if values else None}


def rss_kib():
    # ps reports current resident size in KiB on the target macOS host. This is
    # not ru_maxrss, unique allocation, or a high-water/peak measure.
    return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())], text=True).strip())


def inventory_probe(index_dir):
    _, index, _, _ = runtime()
    before = rss_kib()
    started = time.perf_counter()
    snapshot = index.read_snapshot(index_dir)
    read_seconds = time.perf_counter() - started
    after_read = rss_kib()
    started = time.perf_counter()
    corpus = CorpusEvidence.from_texts(doc["text"] for doc in snapshot["documents"])
    build_seconds = time.perf_counter() - started
    after_inventory = rss_kib()
    return {"snapshot_read_seconds": read_seconds, "inventory_build_seconds": build_seconds,
            "documents": len(corpus.documents), "rss_before_kib": before,
            "rss_after_snapshot_kib": after_read, "rss_after_inventory_kib": after_inventory,
            "rss_delta_kib": after_inventory - before, "rss_kind": "ps current resident KiB; not peak or unique",
            "model_libraries_loaded": [name for name in ("torch", "transformers", "numpy") if name in sys.modules]}


def measured(call):
    start, cpu = time.perf_counter(), time.process_time()
    value = call()
    return value, {"wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu}


def policies(raw, threshold, corpus):
    before = canonical(raw)
    score, score_timing = measured(lambda: apply_policy(raw, threshold=threshold))
    hybrid, hybrid_timing = measured(lambda: apply_policy(raw, threshold=threshold,
                                                        mode="score_and_name", corpus=corpus))
    if canonical(raw) != before:
        raise AssertionError("raw retrieval response mutated")
    for body in (score, hybrid):
        if body["status"] == "ok" and canonical(body) != before:
            raise AssertionError("accepted body changed")
    return score, hybrid, {"score": score_timing, "score_and_name": hybrid_timing}


def replay(path, threshold):
    paired = []
    for old in rows(path):
        question = {**old, "kind": "answerable" if old["answerable"] else "controlled_absence"}
        raw = old["response"]
        score = apply_policy(raw, threshold=threshold)
        paired.append({"question": question, "baseline": raw, "score": score})
    return paired


def run(freeze_path, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    frozen = json.loads(Path(freeze_path).read_text())
    write_new(destination / "started.json", {"freeze": str(Path(freeze_path).resolve()),
              "freeze_digest": digest(freeze_path), "started_utc": datetime.now(timezone.utc).isoformat()})
    try:
        verify_frozen(frozen)
        service, index, encoder_module, imports = runtime()
        encoder = encoder_module.get_encoder(frozen["model_dir"])
        _, load_timing = measured(encoder._load)
        index_dir = destination / "index"
        state, index_timing = measured(lambda: service.build_index(frozen["corpus_root"], index_dir, encoder=encoder))
        write_new(destination / "index-build.json", {"state": state, "timing": index_timing})
        probe = subprocess.run([sys.executable, "-B", "-m", "experiments.insufficient_evidence.run",
                                "inventory-probe", "--index", str(index_dir)],
                               check=True, capture_output=True, text=True, env=os.environ.copy())
        write_new(destination / "inventory-probe.json", json.loads(probe.stdout))
        snapshot, snapshot_timing = measured(lambda: index.read_snapshot(index_dir))
        corpus, inventory_timing = measured(lambda: CorpusEvidence.from_texts(doc["text"] for doc in snapshot["documents"]))
        if len(corpus.documents) != 480:
            raise ValueError("run inventory is not 480 documents")
        questions = rows(HERE / "questions.jsonl")
        diagnostics = rows(HERE / "user-examples.jsonl")
        threshold = frozen["calibration"]["chosen"]["threshold"]
        warm_start = time.perf_counter()
        for question in questions:
            service.search_sources(index_dir, question["text"], encoder=encoder)
        warmup_seconds = time.perf_counter() - warm_start
        paired = []
        with (destination / "rows.jsonl").open("xb") as stream:
            for question in questions + diagnostics:
                raw, timing = measured(lambda: service.search_sources(index_dir, question["text"], encoder=encoder))
                score, hybrid, decisions = policies(raw, threshold, corpus)
                item = {"question": question, "baseline": raw, "score": score,
                        "score_and_name": hybrid, "timing": {"baseline": timing, **decisions}}
                append_row(stream, item)
                paired.append(item)
        micro = {arm: {"wall_seconds": [], "cpu_seconds": []} for arm in ARMS[1:]}
        with (destination / "decision-microbenchmark.jsonl").open("xb") as stream:
            for round_id in range(5):
                for row in paired:
                    _, _, timings = policies(row["baseline"], threshold, corpus)
                    append_row(stream, {"round": round_id, "query_id": row["question"]["query_id"], "timing": timings})
                    for arm, timing in timings.items():
                        for clock, seconds in timing.items():
                            micro[arm][clock].append(seconds)
        panels = {}
        for name, path in frozen["replay_panels"].items():
            result = replay(path, threshold)
            with (destination / f"replay-{name}.jsonl").open("xb") as stream:
                for item in result:
                    append_row(stream, item)
            panels[name] = {"n": len(result), "arms": ["baseline", "score"],
                            "aggregate": aggregate(result, ("baseline", "score"))}
        summary = {"status": "complete", "threshold": threshold, "imports": imports,
                   "load_timing": load_timing, "index_timing": index_timing,
                   "snapshot_timing": snapshot_timing, "inventory_timing": inventory_timing,
                   "warmup_queries": 72, "warmup_seconds": warmup_seconds,
                   "prospective": aggregate(paired[:72]), "diagnostic": aggregate(paired[72:]),
                   "replay_panels": panels,
                   "warm_baseline": {clock: percentiles([row["timing"]["baseline"][clock] for row in paired])
                                     for clock in ("wall_seconds", "cpu_seconds")},
                   "warm_queries_per_second": len(paired) / sum(row["timing"]["baseline"]["wall_seconds"] for row in paired),
                   "decision_microbenchmark": {arm: {clock: percentiles(values) for clock, values in clocks.items()}
                                               for arm, clocks in micro.items()},
                   "cold_cli": "not_run_separate_required: 2 fixed queries x 3 arms; no p95 for singletons",
                   "unavailable": ["physical_io", "token_count", "TL_cost", "unique_memory", "peak_memory"]}
        verify_frozen(frozen)
        if digest(freeze_path) != json.loads((destination / "started.json").read_text())["freeze_digest"]:
            raise ValueError("freeze file changed during run")
        write_new(destination / "summary.json", summary)
        write_new(destination / "completed.json", {"status": "complete", "hashes_verified_after": True,
                  "completed_utc": datetime.now(timezone.utc).isoformat()})
        return summary
    except BaseException as exc:
        write_new(destination / "failure.json", {"status": "failed", "type": type(exc).__name__, "message": str(exc)})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("freeze")
    prep.add_argument("--output", required=True)
    prep.add_argument("--baseline-root", required=True)
    prep.add_argument("--model-dir", required=True)
    execute = commands.add_parser("run")
    execute.add_argument("--freeze", required=True)
    execute.add_argument("--output", required=True)
    probe = commands.add_parser("inventory-probe")
    probe.add_argument("--index", required=True)
    args = parser.parse_args(argv)
    if args.command == "freeze":
        result = freeze(args.output, args.baseline_root, args.model_dir)
        print(json.dumps({"freeze": args.output, "chosen": result["calibration"]["chosen"]}))
    elif args.command == "run":
        result = run(args.freeze, args.output)
        print(json.dumps({"run": args.output, "status": result["status"]}))
    else:
        print(json.dumps(inventory_probe(args.index)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
