#!/usr/bin/env python3
"""P07 prospective, frozen CPU cost experiment. See docs/MALIYET_PROTOKOLU.md.

freeze does no inference. run is for coordinator-reviewed freezes only.
No Git operations, network calls, production mutations or final-query parsing.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime
import gc
import importlib.metadata
import importlib.util
import math
import os
from pathlib import Path
import platform
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
from unittest.mock import patch

_spec = importlib.util.spec_from_file_location("_cost_quality", Path(__file__).with_name("evaluate_product.py"))
q = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = q
_spec.loader.exec_module(q)
ROOT = Path(__file__).resolve().parents[1]
VERSION = "product-cost-v1"
SIZES = (48, 240, 480)
PERIOD_QUERIES = (1, 10, 100, 1000)
MUTATION = b"\nP07 deterministic body change: maliyet cost benchmark.\n"


def lock_versions(path):
    versions = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        q.require(line.count("==") == 1, "Lock must contain exact package==version rows")
        name, version = line.split("==")
        actual = importlib.metadata.version(name)
        q.require(actual == version, f"Installed dependency differs from lock: {name}")
        versions[name] = actual
    q.require(versions, "Empty dependency lock")
    return versions


def identity(context):
    result = q.capture_identity(context)
    result["installed_lock_versions"] = lock_versions(context.dependency_lock)
    result["cost_files"] = {name: q.file_hash(ROOT / name) for name in
                            ("tools/measure_costs.py", "tests/test_costs.py", "docs/MALIYET_PROTOKOLU.md")}
    result["cpu"] = {"processor": platform.processor(), "logical_cpus": os.cpu_count(),
                     "thread_environment": {name: os.environ.get(name) for name in
                                            ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}}
    return result


def choose_workload(catalog, queries):
    q.require(len({row["query_id"] for row in queries}) == len(queries), "Duplicate dev query")
    q.require(all(row["split"] == "dev" and row["answerable"] is True for row in queries), "Dev only")
    selected = [sorted((row for row in queries if row["language"] == language),
                       key=lambda row: row["query_id"])[:5] for language in ("en", "tr")]
    q.require(all(len(rows) == 5 for rows in selected), "Need five queries per language")
    warm = [{key: row[key] for key in ("query_id", "language", "text")}
            for pair in zip(*selected) for row in pair]
    sizes = {}
    for size in SIZES:
        rows = [row for language in ("en", "tr") for row in sorted(
            (row for row in catalog.values() if row["language"] == language),
            key=lambda row: row["relative_path"])[:size // 2]]
        q.require(len(rows) == size, "Insufficient real fixture sources")
        sizes[str(size)] = [{key: row[key] for key in
                            ("relative_path", "fixture_path", "content_sha256", "language")} for row in rows]
    return {"sizes": sizes, "queries": warm, "fullscan_query_ids": [row["query_id"] for row in warm[:3]],
            "warmup_rounds": 1, "warm_rounds": 5, "period_queries": list(PERIOD_QUERIES),
            "period_updates": [0, 1, 10], "mutation_utf8": MUTATION.decode()}


def context_from(value):
    return q.Context(**{key: Path(item) if key != "product_commit" else item for key, item in value.items()})


def read_freeze(path, *, verify=True):
    frozen = q.read_json(path)
    q.require(frozen["version"] == VERSION and frozen["kind"] == "prospective-cost-freeze", "Invalid cost freeze")
    if verify:
        context = context_from(frozen["context"])
        q.assert_identity(frozen["identity"], identity(context))
        for entry in frozen["references"].values():
            q.require(q.file_hash(entry["path"]) == entry["sha256"], "Referenced evidence changed")
        authority = q.read_json(frozen["references"]["quality_settings"]["path"])
        q.require(frozen["settings"] == authority["settings"], "Cost settings differ from P05 authority")
        workload = choose_workload(q.load_catalog(context.evaluation, context.fixtures),
                                   q.read_jsonl(context.evaluation / "queries-dev.jsonl"))
        q.require(q.canonical(workload) == q.canonical(frozen["workload"]), "Frozen workload changed")
    return frozen


def freeze(args):
    context = q.Context(ROOT, ROOT / "evaluation", ROOT / "fixtures/xquad",
                        Path(args.model_dir).resolve(strict=True), Path(args.dependency_lock).resolve(strict=True),
                        args.product_commit)
    observed = identity(context)
    quality = q.read_json(args.quality_freeze)
    q.require(quality["kind"] == "final-settings-freeze", "Need P05 settings freeze")
    # A subsequent documentation commit may differ; measured runtime/data/model may not.
    for key in ("code_sha256", "imported_runtime", "dependency_lock_sha256", "model_files",
                "model_spec_sha256", "model_revision", "sources_sha256", "evaluation_files", "environment"):
        q.require(quality["identity"][key] == observed[key], f"P05 source/settings authority drift: {key}")
    settings = quality["settings"]
    q.require(all(settings[name] == value for name, value in q.FIXED_SETTINGS.items()), "Non-product settings")
    from kaynak_arama.index import settings_dict
    settings = settings_dict(settings)
    acquisition, details = q.read_json(args.acquisition_evidence), q.read_json(args.acquisition_details)
    q.require(acquisition["exit_code"] == 0 and acquisition["fresh_destination"] is True
              and acquisition["network_download_explicit"] is True, "Invalid historical acquisition")
    q.require(details["revision"] == observed["model_revision"] and details["model_loaded"] is False
              and details["downloaded_bytes"] == sum(row["bytes"] for row in observed["model_files"].values()),
              "Historical acquired model identity/bytes differ")
    elapsed = (datetime.fromisoformat(acquisition["finished_at_utc"])
               - datetime.fromisoformat(acquisition["started_at_utc"])).total_seconds()
    q.require(elapsed > 0, "Invalid acquisition duration")
    workload = choose_workload(q.load_catalog(context.evaluation, context.fixtures),
                               q.read_jsonl(context.evaluation / "queries-dev.jsonl"))
    return {"version": VERSION, "kind": "prospective-cost-freeze", "created_at_utc": q.utc_now(),
            "context": {name: str(value) for name, value in vars(context).items()}, "identity": observed,
            "settings": settings, "workload": workload,
            "references": {"quality_settings": q.artifact(args.quality_freeze),
                           "acquisition": q.artifact(args.acquisition_evidence),
                           "acquisition_details": q.artifact(args.acquisition_details)},
            "historical_acquisition": {"seconds": elapsed, "bytes": details["downloaded_bytes"],
                                       "measured_in_this_run": False, "record": acquisition}}


def rss(pid):
    try:
        output = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True,
                                text=True, timeout=2, check=True).stdout.strip()
        return {"rss_bytes": int(output) * 1024, "error": None}
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return {"rss_bytes": None, "error": f"{type(error).__name__}: {error}"}


class Sampler:
    def __init__(self, pid):
        self.pid, self.samples, self.stop = pid, [], threading.Event()

    def sample(self):
        self.samples.append({"at_utc": q.utc_now(), **rss(self.pid)})

    def __enter__(self):
        self.sample()
        def loop():
            while not self.stop.wait(.1):
                self.sample()
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        self.sample()

    def result(self):
        values = [row["rss_bytes"] for row in self.samples if row["rss_bytes"] is not None]
        return {"pid": self.pid, "scope": "single PID; excludes process tree", "interval_seconds": .1,
                "status": "sampled" if values else "unavailable", "sampled_peak_bytes": max(values) if values else None,
                "samples": self.samples}


class CountEncoder:
    def __init__(self, encoder):
        self.encoder, self.spec = encoder, encoder.spec
        self.rows = {"document": 0, "query": 0}
        self.calls = {"document": 0, "query": 0}

    @property
    def last_truncated(self):
        return getattr(self.encoder, "last_truncated", 0)

    def encode(self, texts, role="document"):
        texts = list(texts)
        self.rows[role] += len(texts)
        self.calls[role] += 1
        return self.encoder.encode(texts, role=role)


def snapshot_bytes(snapshot):
    state = snapshot["state"]
    docs = sum(len(doc[key].encode("utf-8")) for doc in snapshot["documents"]
               for key in ("source_id", "relative_path", "text", "content_sha256"))
    docs += sum(len(q.canonical({key: doc[key] for key in ("metadata", "metadata_source", "body_start")}))
                for doc in snapshot["documents"])
    vectors = sum(len(key.encode()) + state["encoder_spec"]["dimension"] * 4 for key in state["vector_hashes"])
    return len(q.canonical(state)) + docs + vectors


def disk_bytes(index):
    return sum(path.stat().st_size for path in Path(index).iterdir() if path.is_file())


def measure(name, call, encoder=None, *, writes=None, query_id=None):
    from kaynak_arama import index, sources
    counters = {"source_read_bytes": 0, "index_read_column_payload_bytes": 0,
                "index_write_column_payload_bytes": 0, "physical_disk_io": "unavailable"}
    original_read, original_connect = sources.read_bytes, sqlite3.connect
    def read(*args, **kwargs):
        value = original_read(*args, **kwargs)
        counters["source_read_bytes"] += len(value)
        return value
    def fetched(row):
        if row is not None:
            counters["index_read_column_payload_bytes"] += sum(
                len(value.encode("utf-8")) if isinstance(value, str) else len(value)
                for value in row if isinstance(value, (str, bytes)))
        return row
    class ReadCursor(sqlite3.Cursor):
        def fetchone(self):
            return fetched(super().fetchone())

        def fetchall(self):
            return [fetched(row) for row in super().fetchall()]

        def __next__(self):
            return fetched(super().__next__())
    class ReadConnection(sqlite3.Connection):
        def execute(self, *args, **kwargs):
            return self.cursor(factory=ReadCursor).execute(*args, **kwargs)
    def connect(*args, **kwargs):
        return original_connect(*args, factory=ReadConnection, **kwargs)
    before_rows = dict(encoder.rows) if encoder else {}
    before_calls = dict(encoder.calls) if encoder else {}
    started = q.utc_now()
    with patch.object(sources, "read_bytes", read), patch.object(sqlite3, "connect", connect):
        with Sampler(os.getpid()) as sampling:
            begin = time.perf_counter()
            value = call()
            elapsed = time.perf_counter() - begin
    # Accounting reads happen outside the operation/timer and outside read counters.
    if writes is not None:
        counters["index_write_column_payload_bytes"] = snapshot_bytes(index.read_snapshot(writes, with_vectors=True))
    result = {"stage": name, "query_id": query_id, "started_at_utc": started, "finished_at_utc": q.utc_now(),
              "seconds": elapsed, "rss": sampling.result(), "bytes": counters, "result": value,
              "returned_canonical_json_utf8_bytes": len(q.canonical(value)),
              "returned_excerpt_utf8_bytes": sum(len(row["excerpt"].encode("utf-8")) for row in value.get("results", [])),
              "encoded_rows": {key: encoder.rows[key] - before_rows[key] for key in before_rows},
              "encode_calls": {key: encoder.calls[key] - before_calls[key] for key in before_calls}}
    if writes is not None:
        result["index_disk_bytes"] = disk_bytes(writes)
    return result


def fresh_snapshot(root, encoder, settings):
    from kaynak_arama import index, sources
    root = sources.archive_root(root)
    documents, _, metadata_state = sources.scan_sources(root, Path(root).parent / "excluded-index", include_metadata_state=True)
    spec = index.encoder_spec(encoder)
    representation = index.representation_identity(spec)
    chunks = index._chunks(documents, settings, representation)
    texts = {row["vector_key"]: row["embedding_text"] for row in chunks}
    values = index.encode_vectors(encoder, list(texts.values()), "document")
    vectors = {key: value.tobytes() for key, value in zip(texts, values)}
    hashes = {key: q.digest(value) for key, value in sorted(vectors.items())}
    manifest = index._snapshot_manifest(root, documents, chunks, settings, spec, hashes, metadata_state)
    state = {key: manifest[key] for key in ("format_version", "schema_version", "scan_policy", "context_policy", "metadata_policy", "metadata_state",
                                            "archive_root", "settings", "encoder_spec", "vector_hashes")}
    state.update(representation_id=representation, snapshot_id=q.digest(q.canonical(manifest)))
    return {"state": state, "documents": documents, "chunks": chunks, "vectors": vectors}


def fullscan(root, query, encoder, settings):
    from kaynak_arama import service
    snapshot = fresh_snapshot(root, encoder, settings)
    with patch.object(service, "read_snapshot", return_value=snapshot):
        return service.search_sources(None, query, encoder=encoder)


def assert_parity(left, right):
    q.require(left["status"] == right["status"] and left["query"] == right["query"], "Response status/query differ")
    q.require(len(left["results"]) == len(right["results"]), "Result count differs")
    for a, b in zip(left["results"], right["results"]):
        q.require(math.isfinite(a["score"]) and math.isfinite(b["score"])
                  and abs(a["score"] - b["score"]) <= 1e-6, "Score parity failed")
        q.require({key: value for key, value in a.items() if key != "score"}
                  == {key: value for key, value in b.items() if key != "score"}, "Rank/path/hash/excerpt parity failed")


def percentile(values, fraction):
    ordered = sorted(values)
    q.require(ordered and 0 <= fraction <= 1, "Invalid percentile")
    pos = (len(ordered) - 1) * fraction
    low = math.floor(pos)
    return ordered[low] + (ordered[math.ceil(pos)] - ordered[low]) * (pos - low)


def projections(load, first, updates, warm, scan):
    return [{"query_count": count, "update_count": changes, "update_type": kind,
             "indexed_seconds": load + first + changes * cost + count * warm,
             "fullscan_seconds": load + count * scan, "kind": "estimate_from_measured_operations",
             "assumption": "Query cost stationary after body changes; acquisition excluded"}
            for count in PERIOD_QUERIES for changes in (0, 1, 10) for kind, cost in updates.items()]


def changed_sources(selected, kind):
    if kind == "unchanged":
        return []
    if kind == "one_body":
        return selected[:1]
    q.require(kind == "ten_percent_body", "Unknown mutation scenario")
    by_language = [[row for row in selected if row["language"] == language] for language in ("en", "tr")]
    return [row for pair in zip(*by_language) for row in pair][:math.ceil(len(selected) / 10)]


def append_row(path, row):
    with Path(path).open("ab") as stream:
        stream.write(q.canonical(row) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def copy_index(source, destination):
    destination.mkdir()
    # SQLite backup copies a coherent database without encoding or rebuilding it.
    from urllib.parse import quote
    uri = "file:" + quote((Path(source) / "index.sqlite3").as_posix(), safe="/:") + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as old:
        with closing(sqlite3.connect(destination / "index.sqlite3")) as new:
            old.backup(new)


def cold_cli(index, query, model_dir, directory):
    q.require("torch" not in sys.modules, "Cold CLI controller must not import the model runtime")
    command = [sys.executable, "-m", "kaynak_arama", "search", "--index", str(index),
               "--query", query, "--model-dir", model_dir]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    started, begin = q.utc_now(), time.perf_counter()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    with Sampler(process.pid) as sampling:
        stdout, stderr = process.communicate()
        elapsed = time.perf_counter() - begin
    (directory / "cold-cli.stdout").write_bytes(stdout)
    (directory / "cold-cli.stderr").write_bytes(stderr)
    q.require(process.returncode == 0, "Cold CLI failed; see preserved stdout/stderr")
    response = q.json.loads(stdout)
    return {"stage": "cold_cli", "command": command, "started_at_utc": started, "seconds": elapsed,
            "controller_pid": os.getpid(), "controller_model_runtime_imported": False,
            "exit_code": process.returncode, "rss": sampling.result(), "result": response,
            "stdout_bytes": len(stdout), "stderr_bytes": len(stderr), "physical_disk_io": "unavailable",
            "logical_source_and_index_bytes": "unavailable in uninstrumented real CLI child"}


def worker(frozen, size, directory, encoder=None):
    from kaynak_arama import service
    from kaynak_arama.encoder import get_encoder
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    rowfile = directory / "rows.jsonl"
    active = encoder or get_encoder(frozen["context"]["model_dir"])
    counted = CountEncoder(active)
    def record(name, call, **kwargs):
        row = measure(name, call, counted, **kwargs)
        append_row(rowfile, row)
        return row
    def load_model():
        active._load()
        if encoder is not None:  # Synthetic test adapter; never product measurement.
            return {"loaded": True, "synthetic": True}
        import torch
        return {"loaded": True, "torch_num_threads": torch.get_num_threads(),
                "torch_num_interop_threads": torch.get_num_interop_threads()}
    loaded = record("model_load", load_model)
    if size == 0:
        del counted, active, encoder
        gc.collect()
        release = {"stage": "after_model_reference_release", **rss(os.getpid()),
                   "claim": "Observed RSS only; allocator/OS release is not guaranteed"}
        append_row(rowfile, release)
        return {"model_load_seconds": loaded["seconds"], "release": release}
    selected = frozen["workload"]["sizes"][str(size)]
    corpus = directory / "corpus"
    corpus.mkdir()
    original = {}
    for row in selected:
        payload = q.safe_file(frozen["context"]["fixtures"], row["fixture_path"]).read_bytes()
        q.require(q.digest(payload) == row["content_sha256"], "Fixture changed before copy")
        target = corpus / row["relative_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        original[target] = payload
    settings, queries = frozen["settings"], frozen["workload"]["queries"]
    index = directory / "initial-index"
    first = record("first_index", lambda: service.build_index(corpus, index, encoder=counted, settings=settings), writes=index)
    baseline = {}
    for query in queries:
        row = record("indexed_warmup", lambda: service.search_sources(index, query["text"], encoder=counted),
                     query_id=query["query_id"])
        baseline[query["query_id"]] = row["result"]
        q.require(row["encoded_rows"] == {"document": 0, "query": 1}, "Warmup encoded source rows")
    warm, matched_warm = [], []
    for _ in range(frozen["workload"]["warm_rounds"]):
        for query in queries:
            row = record("indexed_warm", lambda: service.search_sources(index, query["text"], encoder=counted),
                         query_id=query["query_id"])
            q.require(row["encoded_rows"] == {"document": 0, "query": 1}, "Warm query encoded source rows")
            assert_parity(row["result"], baseline[query["query_id"]])
            warm.append(row["seconds"])
            if query["query_id"] in frozen["workload"]["fullscan_query_ids"]:
                matched_warm.append(row["seconds"])
    scan = []
    for query in queries[:3]:
        row = record("fullscan", lambda: fullscan(corpus, query["text"], counted, settings), query_id=query["query_id"])
        q.require(row["encoded_rows"]["document"] > 0 and row["encoded_rows"]["query"] == 1, "Fullscan did not recode")
        assert_parity(row["result"], baseline[query["query_id"]])
        scan.append(row["seconds"])
    update_costs = {}
    for kind in ("unchanged", "one_body", "ten_percent_body"):
        for target, payload in original.items():
            target.write_bytes(payload)
        changed = changed_sources(selected, kind)
        for row in changed:
            target = corpus / row["relative_path"]
            target.write_bytes(original[target] + MUTATION)
        updated, fresh = directory / (kind + "-index"), directory / (kind + "-fresh")
        copy_index(index, updated)
        row = record("update_" + kind, lambda: service.update_index(corpus, updated, encoder=counted), writes=updated)
        row["changed_sources"] = len(changed)  # Also include in independent summary below.
        if not changed:
            q.require(row["encoded_rows"]["document"] == 0, "Unchanged update encoded documents")
        update_costs[kind] = row["seconds"]
        record("fresh_for_" + kind, lambda: service.build_index(corpus, fresh, encoder=counted, settings=settings), writes=fresh)
        for query in queries:
            a = record("parity_updated_" + kind, lambda: service.search_sources(updated, query["text"], encoder=counted),
                       query_id=query["query_id"])
            b = record("parity_fresh_" + kind, lambda: service.search_sources(fresh, query["text"], encoder=counted),
                       query_id=query["query_id"])
            assert_parity(a["result"], b["result"])
        append_row(rowfile, {"stage": "parity_passed_" + kind, "query_count": len(queries),
                             "changed_sources": len(changed), "changed_fraction": len(changed) / size})
    for target, payload in original.items():
        target.write_bytes(payload)
    return {"source_count": size, "initial_source_utf8_bytes": sum(map(len, original.values())),
            "warm_count": len(warm), "warm_mean_seconds": statistics.mean(warm),
            "matched_warm_count": len(matched_warm), "matched_warm_mean_seconds": statistics.mean(matched_warm),
            "matched_query_ids": frozen["workload"]["fullscan_query_ids"],
            "warm_p50_seconds": percentile(warm, .5), "warm_p95_seconds": percentile(warm, .95),
            "fullscan_count": len(scan), "fullscan_mean_seconds": statistics.mean(scan),
            "update_seconds": update_costs, "initial_index_disk_bytes": disk_bytes(index),
            "projections": projections(loaded["seconds"], first["seconds"], update_costs,
                                       statistics.mean(matched_warm), statistics.mean(scan))}


def allowed_output(path):
    destination = Path(path).resolve()
    q.require(any(destination.is_relative_to((ROOT / name).resolve()) for name in (".runtime", "artifacts/local")),
              "Outputs must live below .runtime/ or artifacts/local/")
    q.require(not destination.exists(), "Output exists; never overwrite or rerun it")
    return destination


def protect_inputs(destination, frozen):
    q.require(not any(destination.is_relative_to(Path(frozen["context"][name]).resolve())
                      for name in ("fixtures", "evaluation", "model_dir")), "Output overlaps read-only inputs")


def run(args):
    destination = allowed_output(args.output)
    destination.mkdir(parents=True, exist_ok=False)
    started = q.utc_now()
    try:
        frozen = read_freeze(args.freeze)
        protect_inputs(destination, frozen)
        freeze_hash = q.file_hash(args.freeze)
        q.write_new(destination / "invocation.json", {"started_at_utc": started, "argv": sys.argv,
                                                    "freeze": q.artifact(args.freeze)})
        summaries = {}
        for size in (0, *SIZES):
            command = [sys.executable, str(Path(__file__).resolve()), "_worker", "--freeze", str(Path(args.freeze).resolve()),
                       "--output", str(destination / str(size)), "--size", str(size), "--expected-freeze-hash", freeze_hash]
            append_row(destination / "processes.jsonl", {"stage": "worker_start", "size": size,
                                                        "at_utc": q.utc_now(), "command": command})
            result = subprocess.run(command, capture_output=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
            (destination / f"{size}.stdout").write_bytes(result.stdout)
            (destination / f"{size}.stderr").write_bytes(result.stderr)
            append_row(destination / "processes.jsonl", {"stage": "worker_exited", "size": size,
                                                        "at_utc": q.utc_now(), "returncode": result.returncode,
                                                        "stdout": q.artifact(destination / f"{size}.stdout"),
                                                        "stderr": q.artifact(destination / f"{size}.stderr")})
            q.require(result.returncode == 0, f"Worker {size} failed; preserved raw output")
            summaries[str(size)] = q.read_json(destination / str(size) / "summary.json")
            if size:
                directory = destination / str(size)
                query = frozen["workload"]["queries"][0]
                cold = cold_cli(directory / "initial-index", query["text"], frozen["context"]["model_dir"], directory)
                baseline = next(row["result"] for row in q.read_jsonl(directory / "rows.jsonl")
                                if row["stage"] == "indexed_warmup" and row["query_id"] == query["query_id"])
                assert_parity(cold["result"], baseline)
                append_row(directory / "rows.jsonl", cold)
                summaries[str(size)]["cold_cli_seconds"] = cold["seconds"]
        read_freeze(args.freeze)
        q.require(q.file_hash(args.freeze) == freeze_hash, "Freeze changed during run")
        report = {"version": VERSION, "status": "complete", "started_at_utc": started, "finished_at_utc": q.utc_now(),
                  "freeze": q.artifact(args.freeze), "historical_acquisition": frozen["historical_acquisition"],
                  "workers": summaries, "physical_disk_io": "unavailable",
                  "limitations": ["Single-host CPU run; OS file cache not flushed; sampled PID RSS only.",
                                  "Observed XQuAD dev sources/queries; not personal archive or blind quality evidence.",
                                  "Period totals are projections, not executed Q-query workloads.",
                                  "No new RAM/latency pass threshold; hypothesis may be unsupported."]}
        q.write_new(destination / "summary.json", report)
        return report
    except Exception as error:
        q.write_new(destination / "failure.json", {"status": "failed", "started_at_utc": started,
                                                 "failed_at_utc": q.utc_now(), "error": str(error), "argv": sys.argv})
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pre = commands.add_parser("freeze")
    for name in ("model-dir", "dependency-lock", "product-commit", "quality-freeze", "output"):
        pre.add_argument("--" + name, required=True)
    pre.add_argument("--acquisition-evidence", default=str(ROOT / "artifacts/platform/mac-arm64/model-acquisition.json"))
    pre.add_argument("--acquisition-details", default=str(ROOT / "artifacts/platform/mac-arm64/model-preparation.json"))
    for name in ("run", "_worker"):
        command = commands.add_parser(name)
        command.add_argument("--freeze", required=True)
        command.add_argument("--output", required=True)
        if name == "_worker":
            command.add_argument("--size", required=True, type=int, choices=(0, *SIZES))
            command.add_argument("--expected-freeze-hash", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            destination = allowed_output(args.output)
            value = freeze(args)
            protect_inputs(destination, value)
            destination.parent.mkdir(parents=True, exist_ok=True)
            q.write_new(destination, value)
        elif args.command == "_worker":
            q.require(q.file_hash(args.freeze) == args.expected_freeze_hash, "Worker received a changed freeze")
            frozen = read_freeze(args.freeze)
            destination = allowed_output(args.output)
            protect_inputs(destination, frozen)
            value = worker(frozen, args.size, destination)
            read_freeze(args.freeze)
            q.require(q.file_hash(args.freeze) == args.expected_freeze_hash, "Freeze changed inside worker")
            q.write_new(destination / "summary.json", value)
        else:
            value = run(args)
        print(q.canonical({"status": "complete", "output": args.output}).decode())
        return 0
    except Exception as error:
        print(f"Cost experiment failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
