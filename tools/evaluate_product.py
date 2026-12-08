#!/usr/bin/env python3
"""Frozen product evaluation; no network, Git operations or private scorer.

calibrate reads dev only; freeze adds its dev-fitted threshold without inference;
evaluate explicitly runs selection/final and a separate mixed/historical panel.
See docs/KALITE_PROTOKOLU.md. Synthetic tests do not establish E5 quality.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
import sys
import time


VERSION = "product-quality-v1"
SPLITS = {"dev": 40, "selection": 40, "final": 60}
FIXED_SETTINGS = {"chunk_words": 60, "chunk_overlap": 12, "excerpt_chars": 600}
CALIBRATION_RULE = {
    "fit_split": "dev", "score": "top1 file maximum chunk cosine score",
    "objective": "maximum balanced accuracy: answerable candidate and controlled-absence weak",
    "candidates": "observed-score midpoints plus finite all-candidate/all-weak boundaries",
    "tie_break": "highest threshold", "candidate_rule": "score >= threshold",
    "effect": "match_status only; never hide or reject candidates",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def file_hash(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def _invalid_constant(value):
    raise ValueError(f"Non-finite JSON constant: {value}")


def read_json(path):
    return json.loads(Path(path).read_bytes().decode("utf-8"), parse_constant=_invalid_constant)


def read_jsonl(path):
    return [json.loads(line, parse_constant=_invalid_constant)
            for line in Path(path).read_bytes().decode("utf-8").splitlines() if line.strip()]


def write_new(path, value):
    """Serialize first, then reserve a new file; never replace an existing run."""
    payload = canonical(value) + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def finite_score(value):
    require(not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value), "Score must be a finite number")
    return float(value)


def threshold_candidates(scores):
    values = sorted({finite_score(value) for value in scores})
    require(bool(values), "Calibration needs observed scores")
    upper = math.nextafter(values[-1], math.inf)
    require(math.isfinite(upper), "No finite all-weak threshold boundary")
    thresholds = {values[0], upper}
    for lower, higher in zip(values, values[1:]):
        midpoint = lower / 2 + higher / 2
        # Adjacent floats have no representable interior point. The upper
        # endpoint still expresses the same split under score >= threshold.
        thresholds.add(midpoint if lower < midpoint < higher else higher)
    return sorted(thresholds)


def calibrate_threshold(rows):
    require(bool(rows), "Calibration needs dev rows")
    require(all(row.get("split") == "dev" for row in rows), "Calibration is dev-only")
    require(len({row["query_id"] for row in rows}) == len(rows), "Duplicate calibration query ID")
    require(all(type(row.get("answerable")) is bool for row in rows), "Invalid calibration class")
    positive = [finite_score(row["top_score"]) for row in rows if row["answerable"]]
    negative = [finite_score(row["top_score"]) for row in rows if not row["answerable"]]
    require(positive and negative, "Calibration needs both dev classes")
    candidates = threshold_candidates(positive + negative)
    choices = []
    for threshold in candidates:
        tp = sum(score >= threshold for score in positive)
        tn = sum(score < threshold for score in negative)
        # Denominator is identical for every candidate: exact integer tie test.
        numerator = tp * len(negative) + tn * len(positive)
        choices.append((numerator, threshold, tp, tn))
    numerator, threshold, tp, tn = max(choices)
    return {"rule": CALIBRATION_RULE, "threshold": threshold,
            "balanced_accuracy": numerator / (2 * len(positive) * len(negative)),
            "positive_count": len(positive), "negative_count": len(negative),
            "positive_candidate": tp, "negative_weak": tn,
            "candidate_thresholds": candidates}


def safe_file(root, relative):
    root = Path(root).resolve(strict=True)
    value = PurePosixPath(relative)
    require(isinstance(relative, str) and value.as_posix() == relative
            and not value.is_absolute() and ".." not in value.parts and "\\" not in relative,
            "Invalid POSIX relative path")
    target = root.joinpath(*value.parts)
    require(target.resolve(strict=True).is_relative_to(root), "Input escapes its root")
    require(not any(part.is_symlink() for part in (target, *target.parents)
                    if part.is_relative_to(root)), "Symlink input is not allowed")
    require(target.is_file(), f"Missing input file: {relative}")
    return target


def verify_records(root, records):
    for relative, expected in sorted(records.items()):
        path = safe_file(root, relative)
        require(path.stat().st_size == expected["bytes"] and file_hash(path) == expected["sha256"],
                f"Input hash/size mismatch: {relative}")


def load_catalog(evaluation, fixtures):
    sources = read_jsonl(Path(evaluation) / "sources.jsonl")
    catalog, paths = {}, set()
    for source in sources:
        identity, relative = source["source_id"], source["relative_path"]
        require(identity == digest(relative.encode("utf-8")), "Source ID/path mismatch")
        require(identity not in catalog and relative not in paths, "Duplicate source ID/path")
        require(source["language"] in {"en", "tr"}, "Unknown source language")
        require(source["fixture_path"] == "corpus/" + relative, "Fixture/source path mismatch")
        payload = safe_file(fixtures, source["fixture_path"]).read_bytes()
        require(digest(payload) == source["content_sha256"], "Source content hash mismatch")
        catalog[identity] = {**source, "_bytes": payload, "_text": payload.decode("utf-8")}
        paths.add(relative)
    return catalog


@dataclass(frozen=True)
class Context:
    project: Path
    evaluation: Path
    fixtures: Path
    model_dir: Path
    dependency_lock: Path
    product_commit: str


def environment():
    names = ("numpy", "torch", "transformers", "sentence-transformers", "tokenizers",
             "safetensors", "huggingface-hub", "mcp", "jsonschema")
    packages = {}
    for name in names:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "platform": platform.platform(),
            "machine": platform.machine(), "packages": packages}


def runtime_binding(project):
    """Bind actual imports to the checkout whose bytes are being frozen.

    A wheel or another PYTHONPATH may expose an API with the same names. It
    must not run while this report claims to measure checkout/src.
    Importing these modules does not load the E5 model.
    """
    records = {}
    for name in ("kaynak_arama", "kaynak_arama.errors", "kaynak_arama.sources",
                 "kaynak_arama.index", "kaynak_arama.service", "kaynak_arama.encoder"):
        module = importlib.import_module(name)
        filename = "__init__.py" if name == "kaynak_arama" else name.rsplit(".", 1)[1] + ".py"
        relative = "src/kaynak_arama/" + filename
        expected = (Path(project) / relative).resolve(strict=True)
        imported = Path(module.__file__).resolve(strict=True)
        require(imported == expected, f"Imported runtime differs from checkout: {name}")
        records[name] = {"file": relative, "sha256": file_hash(imported)}
    return records


def capture_identity(context):
    """Hash final files as bytes here; do not parse their query contents."""
    imported_runtime = runtime_binding(context.project)
    require(re.fullmatch(r"[0-9a-f]{40}", context.product_commit) is not None,
            "product-commit must be the coordinator-verified full SHA")
    manifest = read_json(context.evaluation / "manifest.json")
    require(manifest["schema_version"] == "mixed-xquad-v1", "Unexpected label schema")
    require(manifest["sources"] == {"total": 480, "by_language": {"en": 240, "tr": 240}},
            "Expected the frozen 480-source XQuAD fixture")
    for split, count in SPLITS.items():
        require(manifest["splits"][split]["answerable_queries"] == count
                and manifest["splits"][split]["controlled_absence_queries"] == count,
                f"Unexpected split count: {split}")
    verify_records(context.evaluation, manifest["output_files"])
    verify_records(context.fixtures, manifest["input_files"])
    original = read_json(context.fixtures / "manifest.json")
    verify_records(context.fixtures, original["files"])
    catalog = load_catalog(context.evaluation, context.fixtures)
    require(len(catalog) == 480 and sum(s["language"] == "en" for s in catalog.values()) == 240,
            "Actual catalog language/count mismatch")
    require(len({s["original_document_id"] for s in catalog.values()}) == 480,
            "Duplicate original document ID")
    spec_path = context.project / "src/kaynak_arama/model_spec.json"
    spec = read_json(spec_path)
    model_files = {}
    for entry in spec["files"]:
        name = entry["repository_path"]
        require(name not in model_files, "Duplicate model file")
        model_files[name] = {"bytes": entry.get("bytes", entry.get("expected_bytes")),
                             "sha256": entry["sha256"]}
    verify_records(context.model_dir, model_files)
    code_files = [path for path in (context.project / "src/kaynak_arama").rglob("*")
                  if path.is_file() and path.suffix in {".py", ".json"}]
    code_files += list((context.project / "schemas").glob("*.json"))
    code_files += [context.project / name for name in (
        "pyproject.toml", "tools/evaluate_product.py", "tools/prepare_evaluation.py",
        "docs/KALITE_PROTOKOLU.md")]
    code_hashes = {path.relative_to(context.project).as_posix(): file_hash(path)
                   for path in sorted(code_files)}
    require(all(code_hashes[entry["file"]] == entry["sha256"] for entry in imported_runtime.values()),
            "Imported runtime files changed while capturing their identity")
    require(file_hash(context.project / "tools/prepare_evaluation.py") == manifest["generator_sha256"],
            "Label generator differs from its manifest")
    return {"version": VERSION, "product_commit": context.product_commit,
            "code_sha256": code_hashes, "imported_runtime": imported_runtime,
            "dependency_lock_sha256": file_hash(context.dependency_lock),
            "model_spec_sha256": file_hash(spec_path), "model_revision": spec["revision"],
            "model_files": model_files, "fixture_manifest_sha256": file_hash(context.fixtures / "manifest.json"),
            "evaluation_manifest_sha256": file_hash(context.evaluation / "manifest.json"),
            "evaluation_files": manifest["output_files"],
            "sources_sha256": file_hash(context.evaluation / "sources.jsonl"),
            "settings": FIXED_SETTINGS, "calibration_rule": CALIBRATION_RULE,
            "environment": environment()}


def assert_identity(expected, observed):
    require(canonical(expected) == canonical(observed), "Frozen inputs/configuration/environment changed")


def eligible_sources(catalog, query):
    excluded = set(query.get("exclude_group_ids", []))
    target = query.get("target_language")
    return {key: source for key, source in catalog.items()
            if (target is None or source["language"] == target) and source["group_id"] not in excluded}


def validate_queries(rows, catalog, split, panel, *, expected_count=None):
    require(panel in {"mixed", "historical"}, "Unknown evaluation panel")
    require(len({row["query_id"] for row in rows}) == len(rows), "Duplicate query ID")
    if expected_count is not None:
        require(len(rows) == expected_count, "Unexpected query count")
    require(len({(row["answerable"], row["language"], row["text"], row.get("target_language"))
                 for row in rows}) == len(rows), "Duplicate query text/language/class")
    for row in rows:
        require(row["split"] == split and type(row["answerable"]) is bool, "Wrong split/class")
        require(row["language"] in {"en", "tr"} and isinstance(row["text"], str)
                and bool(row["text"].strip()), "Invalid query language/text")
        relevant = row["relevant_source_ids"]
        require(len(relevant) == len(set(relevant)) and set(relevant) <= catalog.keys(),
                "Invalid relevant source IDs")
        eligible = eligible_sources(catalog, row)
        if row["answerable"]:
            require(bool(relevant) and not row["exclude_group_ids"] and set(relevant) <= eligible.keys(),
                    "Invalid answerable labels")
            require(all(catalog[s]["group_id"] == row["group_id"] for s in relevant),
                    "Relevant source article mismatch")
            if panel == "mixed":
                require(len(relevant) == 2 and {catalog[s]["language"] for s in relevant} == {"en", "tr"},
                        "Mixed query needs parallel EN/TR positive labels")
        else:
            require(not relevant and row["exclude_group_ids"] == [row["group_id"]],
                    "Invalid controlled-absence labels")
            if panel == "mixed":
                removed = set(catalog) - set(eligible)
                require(removed == set(row["excluded_source_ids"])
                        and len(eligible) == row["eligible_source_count"], "Removal view/label mismatch")
                require(set(row["removed_positive_source_ids"]) <= removed,
                        "Removed positives were not removed")
        if panel == "historical":
            require(row.get("target_language") in {"en", "tr"}, "Missing historical target language")
            require(all(catalog[s]["language"] == row["target_language"] for s in relevant),
                    "Historical relevance/target-language mismatch")
    # Family leakage and pairing checks use metadata, never retrieval outcomes.
    by_class = {value: [row for row in rows if row["answerable"] == value] for value in (True, False)}
    pairing = lambda subset: {(row["language"], row["text"], row["group_id"], row.get("target_language"))
                              for row in subset}
    require(pairing(by_class[True]) == pairing(by_class[False]), "Positive/removal queries are not paired")
    require(len(pairing(rows)) * 2 == len(rows), "Duplicate query language/text/target records")
    return rows


def load_queries(context, catalog, split, panel):
    count = SPLITS[split]
    if panel == "mixed":
        rows = read_jsonl(context.evaluation / f"queries-{split}.jsonl")
        rows += read_jsonl(context.evaluation / f"controlled-absence-{split}.jsonl")
    else:
        original = {source["original_document_id"]: key for key, source in catalog.items()}
        rows = []
        for query in read_jsonl(context.fixtures / f"queries-{split}.jsonl"):
            rows.append({**query, "query_id": query["id"], "split": split,
                         "query_family_id": query["evidence"]["query_family_id"],
                         "paragraph_family_id": query["evidence"]["paragraph_family_id"],
                         "relevant_source_ids": [original[key] for key in query["relevant_ids"]]})
    validate_queries(rows, catalog, split, panel, expected_count=count * (2 if panel == "mixed" else 4))
    for answerable in (True, False):
        selected = [row for row in rows if row["answerable"] == answerable]
        if panel == "mixed":
            require(all(sum(q["language"] == lang for q in selected) == count // 2
                        for lang in ("en", "tr")), "Unbalanced mixed query languages")
        else:
            require(all(sum(q["language"] == lang and q["target_language"] == target for q in selected)
                        == count // 2 for lang in ("en", "tr") for target in ("en", "tr")),
                    "Unbalanced historical directions")
    # Compare only family identifiers from the other splits; do not inspect
    # their texts. In final, every other split was already frozen as raw bytes.
    groups = {row["group_id"] for row in rows}
    families = {row["query_family_id"] for row in rows}
    for other in SPLITS.keys() - {split}:
        for line in (context.evaluation / f"queries-{other}.jsonl").read_bytes().splitlines():
            metadata = json.loads(line, parse_constant=_invalid_constant)
            require(metadata["group_id"] not in groups and metadata["query_family_id"] not in families,
                    "Article/question families overlap splits")
    return sorted(rows, key=lambda row: row["query_id"])


def backup_index(source, destination):
    """SQLite backup includes committed WAL state; plain DB-file copying does not."""
    source = Path(source).resolve(strict=True) / "index.sqlite3"
    require(source.is_file() and not source.is_symlink(), "Invalid reusable index")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    reader = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    writer = sqlite3.connect(destination / "index.sqlite3")
    try:
        reader.backup(writer)
    finally:
        writer.close()
        reader.close()


def vector_fingerprint(index):
    """Root/SQLite-layout independent digest of verified source vector inputs."""
    from kaynak_arama.index import read_snapshot
    snapshot = read_snapshot(index)
    value = {"encoder_spec": snapshot["state"]["encoder_spec"],
             "vector_hashes": snapshot["state"]["vector_hashes"],
             "documents": sorted(({name: doc[name] for name in
                                   ("source_id", "relative_path", "content_sha256")}
                                  for doc in snapshot["documents"]), key=lambda row: row["source_id"])}
    return digest(canonical(value))


class ProductViews:
    """Materialize eligibility before calling the unchanged public scorer."""

    def __init__(self, catalog, workdir, encoder, threshold, *, reuse_index=None):
        self.catalog = catalog
        self.workdir = Path(workdir).resolve()
        self.workdir.mkdir(parents=True, exist_ok=False)
        self.encoder = encoder
        self.settings = {**FIXED_SETTINGS, "weak_threshold": threshold}
        self.cache = {}
        self.records = []
        self.base = self._build("base", catalog, reuse_index, require_reuse=False)

    def _build(self, name, sources, reusable, *, require_reuse):
        from kaynak_arama.service import build_index
        root = self.workdir / name / "corpus"
        root.mkdir(parents=True, exist_ok=False)
        for source in sources.values():
            target = root.joinpath(*PurePosixPath(source["relative_path"]).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source["_bytes"])
        index = root.parent / "index"
        if reusable is not None:
            backup_index(reusable, index)
        summary = build_index(root, index, encoder=self.encoder, settings=self.settings)
        require(summary["documents"] == len(sources), "Index view source count mismatch")
        if require_reuse:
            require(summary["encoded_chunks"] == 0, "Subset view unexpectedly re-encoded source chunks")
        # The product validates snapshot integrity on read. Also compare the
        # actual catalog, so a wrong cache/root cannot become eligibility proof.
        from kaynak_arama.index import read_snapshot
        snapshot = read_snapshot(index)
        actual = {doc["source_id"]: (doc["relative_path"], doc["content_sha256"])
                  for doc in snapshot["documents"]}
        expected = {key: (source["relative_path"], source["content_sha256"])
                    for key, source in sources.items()}
        require(actual == expected and snapshot["state"]["settings"] == self.settings,
                "Built snapshot does not match the intended source view/settings")
        self.records.append({"view": name, "source_ids_sha256": digest(canonical(sorted(sources))),
                             "source_count": len(sources), "build": summary})
        return root, index, sources

    def view(self, query):
        key = (query.get("target_language"), tuple(sorted(query["exclude_group_ids"])))
        if key == (None, ()):
            return self.base
        if key not in self.cache:
            sources = eligible_sources(self.catalog, query)
            name = "view-" + digest(canonical(key))[:24]
            self.cache[key] = self._build(name, sources, self.base[1], require_reuse=True)
        return self.cache[key]

    def search(self, query):
        from kaynak_arama.service import search_sources
        root, index, sources = self.view(query)
        response = search_sources(index, query["text"], encoder=self.encoder)
        return response, root, sources


def score_response(query, response, sources, root, threshold, panel):
    require(response.get("schema_version") == "1.0" and response.get("query") == query["text"],
            "Unexpected search response schema/query")
    require(re.fullmatch(r"[a-f0-9]{64}", response.get("snapshot_id", "")) is not None,
            "Missing snapshot identity")
    results = response["results"]
    require(isinstance(results, list) and len(results) <= 5, "Invalid top-five results")
    require(len({row["source_id"] for row in results}) == len(results), "Duplicate ranked source")
    searchable = sum(bool(re.search(r"\S", source["_text"])) for source in sources.values())
    require(len(results) == min(5, searchable), "Search hid or omitted eligible candidates")
    require(response["status"] == ("ok" if searchable else "empty_archive"), "Wrong search status")
    previous = None
    for rank, result in enumerate(results, 1):
        require(result["source_id"] in sources and result["rank"] == rank, "Unknown source/rank")
        source = sources[result["source_id"]]
        require(result["relative_path"] == source["relative_path"]
                and Path(result["path"]) == Path(root) / source["relative_path"]
                and result["content_sha256"] == source["content_sha256"], "Result source evidence mismatch")
        score = finite_score(result["score"])
        order = (-score, result["relative_path"])
        require(previous is None or order >= previous, "Non-deterministic result ordering")
        previous = order
        start, end = result["start"], result["end"]
        require(type(start) is int and type(end) is int and 0 <= start < end <= len(source["_text"])
                and source["_text"][start:end] == result["excerpt"], "Invalid literal source excerpt")
        expected = "uncalibrated" if threshold is None else "weak" if score < threshold else "candidate"
        require(result["match_status"] == expected, "Match status differs from frozen threshold")
        for exact in result["exact_matches"]:
            begin, finish = exact["start"], exact["end"]
            require(type(begin) is int and type(finish) is int
                    and 0 <= begin < finish <= len(source["_text"])
                    and source["_text"][begin:finish] == exact["text"], "Invalid exact-match excerpt")
    relevant = set(query["relevant_source_ids"])
    ranks = [row["rank"] for row in results if row["source_id"] in relevant]
    hit = bool(ranks) if query["answerable"] else None
    def language_hit(same):
        return any(row["source_id"] in relevant
                   and (sources[row["source_id"]]["language"] == query["language"]) == same
                   for row in results) if query["answerable"] else None
    return {"query_id": query["query_id"], "split": query["split"], "panel": panel,
            "language": query["language"], "target_language": query.get("target_language"),
            "direction": (f"{query['language']}-{query['target_language']}" if panel == "historical" else None),
            "answerable": query["answerable"], "group_id": query["group_id"],
            "query_family_id": query["query_family_id"],
            "paragraph_family_id": query["paragraph_family_id"],
            "eligible_source_count": len(sources), "relevant_source_ids": sorted(relevant),
            "response": response, "top_score": results[0]["score"] if results else None,
            "top_status": results[0]["match_status"] if results else None,
            "hit5": hit, "first_relevant_rank": min(ranks) if ranks else None,
            "same_language_hit5": language_hit(True), "cross_language_hit5": language_hit(False)}


def summarize(rows, *, split, panel, expected_positive=None, apply_gate=True):
    require(len({row["query_id"] for row in rows}) == len(rows), "Duplicate measured query ID")
    require(all(row["split"] == split and row["panel"] == panel for row in rows), "Mixed panels/splits")
    positive = [row for row in rows if row["answerable"]]
    negative = [row for row in rows if not row["answerable"]]
    require(bool(positive), "No positive queries measured")
    if expected_positive is not None:
        require(len(positive) == expected_positive and len(negative) == expected_positive,
                "Incomplete positive/controlled-absence run")
    hits = sum(row["hit5"] is True for row in positive)
    result = {"positive_queries": len(positive), "controlled_absence_queries": len(negative),
              "hits": hits, "hit5": hits / len(positive),
              "same_language_hits": sum(row["same_language_hit5"] is True for row in positive),
              "cross_language_hits": sum(row["cross_language_hit5"] is True for row in positive),
              "positive_top1_weak": sum(row["top_status"] == "weak" for row in positive),
              "absence_top1_weak": sum(row["top_status"] == "weak" for row in negative),
              "absence_top1_candidate": sum(row["top_status"] == "candidate" for row in negative)}
    if panel == "mixed":
        result["by_query_language"] = {}
        for language in ("en", "tr"):
            subset = [row for row in positive if row["language"] == language]
            result["by_query_language"][language] = {
                "queries": len(subset), "hits": sum(row["hit5"] is True for row in subset),
                "same_language_hits": sum(row["same_language_hit5"] is True for row in subset),
                "cross_language_hits": sum(row["cross_language_hit5"] is True for row in subset)}
    else:
        result["directions"] = {}
        for direction in ("en-en", "en-tr", "tr-en", "tr-tr"):
            subset = [row for row in rows if row["direction"] == direction]
            if subset:
                result["directions"][direction] = summarize(
                    [{**row, "panel": "mixed"} for row in subset], split=split, panel="mixed", apply_gate=False)
    result["quality_gate"] = None
    if apply_gate and split == "final" and panel == "mixed":
        require(len(positive) == 60, "Final mixed gate needs exactly 60 unique positive queries")
        result["quality_gate"] = {"minimum_hits": 54, "denominator": 60, "passed": hits >= 54}
    return result


def collect(queries, views, output, threshold, panel):
    rows = []
    with Path(output).open("xb") as stream:
        for query in queries:
            started = time.perf_counter()
            response, root, sources = views.search(query)
            if panel == "historical":
                require(len(sources) == (240 if query["answerable"] else 235),
                        "Historical view must contain 240/235 sources before scoring")
            row = score_response(query, response, sources, root, threshold, panel)
            row["search_with_view_elapsed_seconds"] = time.perf_counter() - started
            stream.write(canonical(row) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
            rows.append(row)
    return rows


def model_encoder(context):
    from kaynak_arama.encoder import get_encoder
    return get_encoder(context.model_dir)


def calibration_evidence(path, identity):
    path = Path(path).resolve(strict=True)
    calibration = read_json(path)
    require(calibration["version"] == VERSION and calibration["status"] == "complete",
            "Calibration did not complete")
    artifacts = calibration["artifacts"]
    for entry in artifacts.values():
        require(file_hash(entry["path"]) == entry["sha256"], "Calibration evidence changed")
    source_freeze = read_json(artifacts["source_freeze"]["path"])
    assert_identity(source_freeze["identity"], identity)
    vector_freeze = read_json(artifacts["vector_freeze"]["path"])
    require(vector_fingerprint(vector_freeze["index_path"]) == vector_freeze["source_vectors_sha256"],
            "Dev source-vector cache changed")
    rows = read_jsonl(artifacts["rows"]["path"])
    require(len(rows) == 80 and sum(row["answerable"] for row in rows) == 40,
            "Calibration requires the full 40+40 dev run")
    computed = calibrate_threshold(rows)
    require(canonical(computed) == canonical(calibration["calibration"]), "Calibration calculation mismatch")
    return calibration


def artifact(path):
    return {"path": str(Path(path).resolve(strict=True)), "sha256": file_hash(path)}


def load_freeze(path, context):
    frozen = read_json(path)
    require(frozen["version"] == VERSION and frozen["kind"] == "final-settings-freeze", "Invalid freeze")
    identity = capture_identity(context)
    assert_identity(frozen["identity"], identity)
    require(file_hash(frozen["calibration_artifact"]["path"]) == frozen["calibration_artifact"]["sha256"],
            "Frozen calibration artifact changed")
    calibration = calibration_evidence(frozen["calibration_artifact"]["path"], identity)
    settings = {**FIXED_SETTINGS, "weak_threshold": calibration["calibration"]["threshold"]}
    require(frozen["settings"] == settings and frozen["settings_sha256"] == digest(canonical(settings)),
            "Frozen threshold/settings mismatch")
    vector_freeze = read_json(calibration["artifacts"]["vector_freeze"]["path"])
    require(frozen["source_vectors_sha256"] == vector_freeze["source_vectors_sha256"],
            "Frozen source-vector identity mismatch")
    return frozen


def _context(args):
    project = Path(__file__).resolve().parents[1]
    return Context(project, Path(args.evaluation).resolve(strict=True), Path(args.fixtures).resolve(strict=True),
                   Path(args.model_dir).resolve(strict=True), Path(args.dependency_lock).resolve(strict=True),
                   args.product_commit)


def _parser():
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("calibrate", "freeze", "evaluate"):
        command = commands.add_parser(name)
        command.add_argument("--evaluation", default=str(project / "evaluation"))
        command.add_argument("--fixtures", default=str(project / "fixtures/xquad"))
        command.add_argument("--model-dir", required=True)
        command.add_argument("--dependency-lock", required=True)
        command.add_argument("--product-commit", required=True)
        command.add_argument("--output", required=True,
                             help="New run directory for calibrate/evaluate; new JSON file for freeze")
        if name == "freeze":
            command.add_argument("--calibration", required=True)
        if name == "evaluate":
            command.add_argument("--freeze", required=True)
            command.add_argument("--split", required=True, choices=("selection", "final"))
            command.add_argument("--panel", required=True, choices=("mixed", "historical"))
        if name == "evaluate":
            command.add_argument("--reuse-index", help="Optional read-only source index for SQLite backup/rebuild")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    destination = Path(args.output).resolve()
    run_directory = None
    started = utc_now()
    try:
        # Reserve the output before any inference; an existing run never reruns.
        require(not destination.exists(), "Output already exists; preserve the previous run")
        context = _context(args)
        require(not any(destination.is_relative_to(root) for root in
                        (context.fixtures, context.evaluation, context.model_dir)),
                "Output must be outside the read-only data/labels/model directories")
        if args.command == "freeze":
            identity = capture_identity(context)
            calibration = calibration_evidence(args.calibration, identity)
            vector_freeze = read_json(calibration["artifacts"]["vector_freeze"]["path"])
            settings = {**FIXED_SETTINGS, "weak_threshold": calibration["calibration"]["threshold"]}
            write_new(destination, {"version": VERSION, "kind": "final-settings-freeze",
                                   "created_at_utc": started, "identity": identity,
                                   "calibration_artifact": artifact(args.calibration),
                                   "source_vectors_sha256": vector_freeze["source_vectors_sha256"],
                                   "settings": settings, "settings_sha256": digest(canonical(settings))})
            print(json.dumps({"status": "frozen", "output": str(destination), "sha256": file_hash(destination)}))
            return 0
        if args.command == "evaluate":
            frozen = load_freeze(args.freeze, context)
            frozen_artifact = artifact(args.freeze)
            if args.reuse_index is not None:
                require(vector_fingerprint(args.reuse_index) == frozen["source_vectors_sha256"],
                        "Reusable index differs from the frozen dev source vectors")
            identity = frozen["identity"]
            threshold = frozen["settings"]["weak_threshold"]
            split, panel = args.split, args.panel
        else:
            identity = capture_identity(context)
            threshold, split, panel = None, "dev", "mixed"
        destination.mkdir(parents=True, exist_ok=False)
        run_directory = destination
        source_freeze = destination / "source-freeze.json"
        write_new(source_freeze, {"version": VERSION, "created_at_utc": started, "identity": identity})
        catalog = load_catalog(context.evaluation, context.fixtures)
        queries = load_queries(context, catalog, split, panel)
        encoder = model_encoder(context)
        views = ProductViews(catalog, destination / "views", encoder, threshold,
                             reuse_index=getattr(args, "reuse_index", None))
        source_vectors = vector_fingerprint(views.base[1])
        if args.command == "evaluate":
            require(source_vectors == frozen["source_vectors_sha256"],
                    "Built source vectors differ from the final freeze")
        vector_freeze = destination / "vector-freeze.json"
        write_new(vector_freeze, {"version": VERSION, "created_at_utc": utc_now(),
                                  "index_path": str(views.base[1]), "source_vectors_sha256": source_vectors})
        rows_path = destination / "rows.jsonl"
        rows = collect(queries, views, rows_path, threshold, panel)
        assert_identity(identity, capture_identity(context))
        require(vector_fingerprint(views.base[1]) == source_vectors, "Source vectors changed during evaluation")
        metadata = {"version": VERSION, "status": "complete", "started_at_utc": started,
                    "finished_at_utc": utc_now(), "command": list(sys.argv if argv is None else argv),
                    "source_freeze_sha256": file_hash(source_freeze), "views": views.records,
                    "artifacts": {"source_freeze": artifact(source_freeze), "vector_freeze": artifact(vector_freeze),
                                  "rows": artifact(rows_path)},
                    "limitations": ["Previously seen XQuAD data; not a new independent/blind test.",
                                    "Controlled article removal is not natural unanswerability.",
                                    "Known positives are not exhaustive relevance judgments.",
                                    "EN/TR variants share question families."]}
        if args.command == "calibrate":
            metadata["calibration"] = calibrate_threshold(rows)
            write_new(destination / "calibration.json", metadata)
            result = {"status": "calibrated", "output": str(destination / "calibration.json"),
                      "calibration": metadata["calibration"]}
        else:
            require(file_hash(args.freeze) == frozen_artifact["sha256"], "Freeze changed during evaluation")
            metadata.update(split=split, panel=panel, freeze=artifact(args.freeze),
                            settings=frozen["settings"],
                            summary=summarize(rows, split=split, panel=panel,
                                              expected_positive=SPLITS[split] * (1 if panel == "mixed" else 2)))
            write_new(destination / "summary.json", metadata)
            result = {"status": "evaluated", "output": str(destination / "summary.json"),
                      "summary": metadata["summary"]}
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
        return 0
    except Exception as error:
        # Preserve any committed raw rows; an exception is never a zero-quality
        # or successful run. KeyboardInterrupt also leaves the reserved run.
        if run_directory is not None:
            write_new(run_directory / "failure.json", {"status": "failed", "started_at_utc": started,
                                                       "failed_at_utc": utc_now(), "error": str(error)})
        print(f"Product evaluation failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
