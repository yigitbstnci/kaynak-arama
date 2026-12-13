"""Append-only E03-L freeze/run; freeze never loads or scores the QA model."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import argparse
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
import tomllib

from .local import LocalAnswerability, decide

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CONDITIONS = ("snippet", "fulltext")
REVISION = "a5fab9908c8d856e8c583fd41ba6d92444e46477"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]


def digest(path):
    hasher, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            hasher.update(block)
            size += len(block)
    return {"sha256": hasher.hexdigest(), "bytes": size}


def emit(stream, payload):
    stream.write(canonical(payload) + b"\n")
    stream.flush()
    os.fsync(stream.fileno())


def write_new(path, payload):
    with Path(path).open("xb") as stream:
        emit(stream, payload)


def git(directory, *args):
    return subprocess.check_output(["git", "-C", str(directory), *args], text=True).strip()


def environment():
    return {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
            "packages": {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()
                         if dist.metadata["Name"]}, "declared_torch_threads": 4}


def source_proof(baseline):
    from kaynak_arama import service, index, encoder, sources, errors
    imports = {module.__name__: str(Path(module.__file__).resolve())
               for module in (service, index, encoder, sources, errors)}
    if any(not Path(path).is_relative_to(ROOT / "src") for path in imports.values()):
        raise ValueError("actual product runtime imports are outside worktree/src")
    own = {str(path.relative_to(ROOT)): digest(path) for path in (ROOT / "src").rglob("*")
           if path.is_file() and path.suffix in {".py", ".json"}}
    other = {str(path.relative_to(baseline)): digest(path) for path in (baseline / "src").rglob("*")
             if path.is_file() and path.suffix in {".py", ".json"}}
    if own != other:
        raise ValueError("product runtime differs from baseline")
    return {"imports": imports, "source_files": own,
            "baseline_head": git(baseline, "rev-parse", "HEAD"),
            "baseline_version": tomllib.loads((baseline / "pyproject.toml").read_text())["project"]["version"]}


def validate_inputs(inputs):
    if len(inputs) != 107 or Counter(row["split"] for row in inputs) != {"dev": 80, "test": 27}:
        raise ValueError("expected exactly dev80 + test27 input rows")
    if len({row["id"] for row in inputs}) != 107:
        raise ValueError("input ids must be unique")
    if Counter(row["answerable"] for row in inputs if row["split"] == "dev") != {True: 40, False: 40}:
        raise ValueError("dev requires positive40 + controlled40")
    for row in inputs:
        if set(row["contexts"]) != set(CONDITIONS):
            raise ValueError("each input requires snippet and fulltext contexts")
        for condition in CONDITIONS:
            contexts = row["contexts"][condition]
            if not isinstance(contexts, list) or not 1 <= len(contexts) <= 5:
                raise ValueError("each condition requires 1-5 separate sources")
            if any(set(source) != {"source_id", "text", "start"} for source in contexts):
                raise ValueError("model contexts must contain only source_id/text/start")


def calibrate(records):
    """Strict > cutoff; exactly 40+40 dev records, never test/final rows."""
    if len(records) != 80 or any(row["input"]["split"] != "dev" for row in records):
        raise ValueError("calibration permits only exactly 80 dev records")
    if any(row["status"] != "ok" for row in records):
        raise ValueError("dev scoring error prevents calibration")
    if Counter(row["input"]["answerable"] for row in records) != {True: 40, False: 40}:
        raise ValueError("calibration requires 40 positive + 40 controlled")
    if len({row["input"]["id"] for row in records}) != 80:
        raise ValueError("duplicate dev ids")
    scores = [row["raw"]["score"] for row in records]
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in scores):
        raise ValueError("calibration scores must be finite")
    candidates = sorted({*scores, math.nextafter(min(scores), -math.inf)})
    table = []
    for cutoff in candidates:
        retained = sum(row["input"]["answerable"] and score > cutoff for row, score in zip(records, scores))
        rejected = sum(not row["input"]["answerable"] and score <= cutoff for row, score in zip(records, scores))
        table.append({"threshold": cutoff, "positive_retained": retained, "negative_rejected": rejected,
                      "balanced_accuracy": (retained + rejected) / 80})
    return {"chosen": max((item for item in table if item["positive_retained"] >= 38),
                           key=lambda item: (item["balanced_accuracy"], item["threshold"])),
            "minimum_retained": 38, "candidates": table, "strict_greater_than": True}


def freeze(model_dir, inputs_path, output):
    if Path(output).exists():
        raise FileExistsError(output)
    model_dir, inputs_path = Path(model_dir).resolve(), Path(inputs_path).resolve()
    inputs = read_rows(inputs_path)
    validate_inputs(inputs)
    baseline = Path(git(ROOT, "rev-parse", "--git-common-dir")).resolve().parent
    acquisition = ROOT / "artifacts/local/local-model-acquisition.json"
    manifest = json.loads(acquisition.read_text())
    required = {"README.md", "config.json", "tokenizer_config.json", "special_tokens_map.json",
                "sentencepiece.bpe.model", "model.safetensors"}
    if (manifest["revision"] != REVISION or manifest["repo"] != "deepset/xlm-roberta-base-squad2"
            or {item["name"] for item in manifest["files"]} != required):
        raise ValueError("unexpected model acquisition identity/files")
    files = {acquisition, inputs_path, HERE / "local.py", HERE / "run_local.py", HERE / "LOCAL_PROTOCOL.md",
             ROOT / "tests/test_local_decision.py", ROOT / "tests/test_local_experiment.py",
             ROOT / "artifacts/local/local-model-upstream.json", ROOT / "pyproject.toml"}
    for item in manifest["files"]:
        path = model_dir / item["name"]
        if digest(path) != {"sha256": item["sha256"], "bytes": item["bytes"]}:
            raise ValueError(f"model acquisition hash mismatch: {item['name']}")
        files.add(path)
    proof = source_proof(baseline)
    files.update(ROOT / relative for relative in proof["source_files"])
    record = {"format": "e03-local-freeze-v1", "created_utc": datetime.now(timezone.utc).isoformat(),
              "model_dir": str(model_dir), "inputs": str(inputs_path), "baseline_root": str(baseline),
              "worktree_head": git(ROOT, "rev-parse", "HEAD"), "source_proof": proof,
              "environment": environment(), "threads": 4,
              "settings": {"max_length": 384, "stride": 128, "max_answer_tokens": 30, "batch_size": 8},
              "primary_threshold": 0, "secondary_selection": "dev only: retention>=38/40, max BA, highest cutoff tie",
              "files": {str(path.resolve()): digest(path) for path in sorted(files)}}
    write_new(output, record)
    return record


def verify(frozen):
    for path, expected in frozen["files"].items():
        if digest(path) != expected:
            raise ValueError(f"frozen input drift: {path}")
    if environment() != frozen["environment"] or git(ROOT, "rev-parse", "HEAD") != frozen["worktree_head"]:
        raise ValueError("environment or worktree HEAD drift")
    if source_proof(Path(frozen["baseline_root"])) != frozen["source_proof"]:
        raise ValueError("baseline/source/import drift")


def rss_kib():
    return int(subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())], text=True).strip())


def attempt(model, row, condition):
    before, started = rss_kib(), time.perf_counter()
    try:
        # Only the two allowed arguments reach the scorer. Gold, kind, language,
        # relevant ids and E5 scores cannot become model input features.
        raw = model.score(row["question"], row["contexts"][condition])
        result = {"status": "ok", "raw": raw}
    except Exception as error:
        result = {"status": "error", "error": {"type": type(error).__name__,
                  "code": getattr(error, "code", "SCORING_ERROR"), "message": str(error)}}
    return {"input": row, "condition": condition, **result,
            "timing": {"seconds": time.perf_counter() - started},
            "rss": {"before_kib": before, "after_kib": rss_kib(), "kind": "sampled ps current resident; not peak/unique"}}


def decisions(record, secondary):
    if record["status"] == "ok":
        record["decisions"] = {"primary": decide(record["raw"], threshold=0),
                               "secondary": decide(record["raw"], threshold=secondary)}
    return record


def aggregate(records):
    result = {}
    for record in records:
        item = record["input"]
        groups = ("all", f"language:{item['language']}", f"kind:{item.get('kind', item['panel'])}",
                  f"kind:{item.get('kind', item['panel'])}|language:{item['language']}")
        for policy in ("primary", "secondary"):
            positive = item["answerable"]
            error = record["status"] != "ok"
            accepted = not error and record["decisions"][policy]["status"] == "sufficient_evidence"
            rejected = not error and not accepted
            good_source = accepted and record["raw"]["best_span"]["source_id"] in item["relevant_source_ids"]
            counts = {"n": 1, "positive": int(positive), "negative": int(not positive), "errors": int(error),
                      "positive_accepted": int(positive and accepted), "positive_rejected": int(positive and rejected),
                      "positive_accepted_known_source": int(positive and good_source),
                      "negative_accepted": int(not positive and accepted), "negative_rejected": int(not positive and rejected)}
            for group in groups:
                result.setdefault(group, {}).setdefault(policy, Counter()).update(counts)
    return result


def latency(records):
    values = sorted(record["timing"]["seconds"] for record in records)
    return {"n": len(values), "p50_seconds": statistics.median(values),
            "p95_seconds_nearest_rank": values[math.ceil(len(values) * .95) - 1],
            "scope": "27 test attempts including errors; model load excluded"}


def run(freeze_path, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    try:
        frozen = json.loads(Path(freeze_path).read_text())
        frozen_digest = digest(freeze_path)
        write_new(output / "started.json", {"freeze_digest": frozen_digest, "started_utc": datetime.now(timezone.utc).isoformat()})
        verify(frozen)
        inputs = read_rows(frozen["inputs"])
        validate_inputs(inputs)
        import torch
        torch.set_num_threads(frozen["threads"])
        model = LocalAnswerability(frozen["model_dir"], **frozen["settings"])
        before, started = rss_kib(), time.perf_counter()
        metadata = model.load()
        write_new(output / "model-load.json", {"metadata": metadata, "seconds": time.perf_counter() - started,
                  "rss_before_kib": before, "rss_after_kib": rss_kib(), "torch_threads": torch.get_num_threads(),
                  "rss_kind": "sampled ps current resident; not absolute peak or unique"})
        summaries = {}
        for condition in CONDITIONS:
            dev = []
            with (output / f"{condition}-dev.jsonl").open("xb") as stream:
                for item in inputs:
                    if item["split"] == "dev":
                        record = attempt(model, item, condition)
                        emit(stream, record)
                        dev.append(record)
            selected = calibrate(dev)
            write_new(output / f"{condition}-calibration.json", selected)
            cutoff = selected["chosen"]["threshold"]
            dev_decided = [decisions(record, cutoff) for record in dev]
            test = []
            with (output / f"{condition}-test.jsonl").open("xb") as stream:
                for item in inputs:
                    if item["split"] == "test":
                        record = decisions(attempt(model, item, condition), cutoff)
                        emit(stream, record)
                        test.append(record)
            summaries[condition] = {"calibration": selected["chosen"], "dev": aggregate(dev_decided),
                                    "test": aggregate(test), "test_latency": latency(test),
                                    "dev_attempts": len(dev), "test_attempts": len(test),
                                    "dev_errors": sum(record["status"] != "ok" for record in dev),
                                    "test_errors": sum(record["status"] != "ok" for record in test)}
        verify(frozen)
        if digest(freeze_path) != frozen_digest:
            raise ValueError("freeze JSON changed during run")
        summary = {"status": "complete", "conditions": summaries, "primary_threshold": 0,
                   "span_semantic_truth_verified": False, "known_source_hit_is_proxy": True,
                   "hashes_verified_after": True, "errors_are_not_negatives": True,
                   "raw_scope": "all decoded windows: span/null logits and margin; not every token logit"}
        write_new(output / "summary.json", summary)
        write_new(output / "completed.json", {"status": "complete", "finished_utc": datetime.now(timezone.utc).isoformat()})
        return summary
    except BaseException as error:
        write_new(output / "failure.json", {"status": "failed", "type": type(error).__name__, "message": str(error)})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("freeze")
    for name in ("model-dir", "inputs", "output"):
        prep.add_argument(f"--{name}", required=True)
    execute = commands.add_parser("run")
    execute.add_argument("--freeze", required=True)
    execute.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    if args.command == "freeze":
        result = freeze(args.model_dir, args.inputs, args.output)
        print(json.dumps({"freeze": args.output, "files": len(result["files"])}))
    else:
        result = run(args.freeze, args.output)
        print(json.dumps({"run": args.output, "status": result["status"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
