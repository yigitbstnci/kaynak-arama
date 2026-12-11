#!/usr/bin/env python3
"""Export only complete P07 cost evidence as path-redacted reading copies.

No model/runtime imports, inference, network, Git or operational evidence writes.
Internal artifact hashes continue to identify raw files; use export-catalog.json.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
SIZES = (0, 48, 240, 480)
PROTECTED = {"query", "excerpt", "text"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def parse(payload):
    def constant(value):
        raise ValueError(f"Non-finite JSON constant: {value}")
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    return json.loads(payload, parse_constant=constant, object_pairs_hook=pairs)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")


def aliases_for(pairs):
    aliases = set()
    for path, label in pairs:
        for path in (Path(path).absolute(), Path(path).resolve()):
            for value in (str(path), path.as_uri()):
                for form in ("NFC", "NFD"):
                    value = unicodedata.normalize(form, value)
                    aliases.add((value, label))
                    aliases.add((json.dumps(value)[1:-1], label))
    return sorted(aliases, key=lambda row: (-len(row[0]), row[0], row[1]))


def replace_paths(value, aliases):
    for original, label in aliases:
        value = value.replace(original, label)
    if value.startswith(tuple(label + "\\" for _, label in aliases)):
        value = value.replace("\\", "/")
    return value


def redact(value, aliases):
    if isinstance(value, dict):
        return {key: item if key in PROTECTED else redact(item, aliases) for key, item in value.items()}
    if isinstance(value, list):
        return [item if offset and value[offset - 1] == "--query" else redact(item, aliases)
                for offset, item in enumerate(value)]
    return replace_paths(value, aliases) if isinstance(value, str) else value


def assert_preserved(before, after, aliases):
    """Every value/order survives, except the explicit string prefix substitutions."""
    require(type(before) is type(after), "Export changed a JSON value type")
    if isinstance(before, dict):
        require(list(before) == list(after), "Export changed object fields/order")
        for key, value in before.items():
            if key in PROTECTED:
                require(encode(value) == encode(after[key]), "Protected source/query text changed")
            else:
                assert_preserved(value, after[key], aliases)
    elif isinstance(before, list):
        require(len(before) == len(after), "Export changed row/result counts")
        for offset, (a, b) in enumerate(zip(before, after)):
            if offset and before[offset - 1] == "--query":
                require(encode(a) == encode(b), "CLI query argument changed")
            else:
                assert_preserved(a, b, aliases)
    elif isinstance(before, str):
        require(after == replace_paths(before, aliases), "Unexpected metadata string change")
    elif isinstance(before, float):
        require(math.isfinite(before) and before.hex() == after.hex(), "Export changed numeric measurement bits")
    else:
        require(before == after, "Export changed measurement value")


def metadata_strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key not in PROTECTED:
                yield from metadata_strings(item)
    elif isinstance(value, list):
        for offset, item in enumerate(value):
            if not (offset and value[offset - 1] == "--query"):
                yield from metadata_strings(item)
    elif isinstance(value, str):
        yield value


def check_no_paths(value, aliases):
    for text in metadata_strings(value):
        require(not any(original in text for original, _ in aliases), "Known local path leaked in metadata")
        # URLs and product relative paths are valid; unknown absolute local roots fail closed.
        remainder = re.sub(r"https?://[^\s\"']+", "<URL>", text)
        require(not re.search(r"(?:^|[\s\"'=:(])/(?!/)[^\s<>\"']+|[A-Za-z]:[\\/]|file:///", remainder),
                "Unmapped absolute metadata path; supply --alias PATH=LABEL")


def verify_raw_references(value, raw_hashes):
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and "sha256" in value:
            path = Path(value["path"]).resolve()
            if path in raw_hashes:
                require(value["sha256"] == raw_hashes[path], "Internal reference does not identify the raw file")
        for item in value.values():
            verify_raw_references(item, raw_hashes)
    elif isinstance(value, list):
        for item in value:
            verify_raw_references(item, raw_hashes)


def safe_file(root, relative):
    candidate = root / relative
    require(candidate.is_file(), f"Required completed-run evidence missing: {relative}")
    require(not any(path.is_symlink() for path in (candidate, *candidate.parents) if path.is_relative_to(root)),
            "Symlink evidence is not supported")
    require(candidate.resolve().is_relative_to(root), "Evidence escapes its root")
    return candidate


def allowlist():
    files = ["invocation.json", "processes.jsonl", "summary.json"]
    for size in SIZES:
        files += [f"{size}.stdout", f"{size}.stderr", f"{size}/rows.jsonl", f"{size}/summary.json"]
        if size:
            files += [f"{size}/cold-cli.stdout", f"{size}/cold-cli.stderr"]
    return files


def export_costs(input_root, freeze_path, output, project=ROOT, extra_aliases=()):
    project = Path(project).resolve()
    source, freeze_file, target = (Path(path).absolute() for path in (input_root, freeze_path, output))
    require(not source.is_symlink() and not freeze_file.is_symlink(), "Symlink evidence is not supported")
    source, freeze_file, target = source.resolve(), freeze_file.resolve(), target.resolve()
    require(not target.exists(), "Use a new output directory; never overwrite an export")
    require(not target.is_relative_to(source) and not source.is_relative_to(target)
            and not freeze_file.is_relative_to(target), "Output overlaps operational evidence")
    require(not (source / "failure.json").exists(), "Failed or partial runs cannot be exported as complete")
    summary = parse(safe_file(source, "summary.json").read_bytes())
    require(summary.get("version") == "product-cost-v1" and summary.get("status") == "complete",
            "Only a complete P07 run can be exported")
    require(set(summary["workers"]) == {str(size) for size in SIZES}, "Completed run is missing a worker")
    frozen_raw = freeze_file.read_bytes()
    frozen = parse(frozen_raw)
    require(frozen.get("kind") == "prospective-cost-freeze" and frozen.get("version") == "product-cost-v1",
            "Invalid P07 freeze")
    freeze_hash = sha256(frozen_raw)
    require(summary["freeze"]["sha256"] == freeze_hash, "Run/freeze raw hash mismatch")
    require(Path(summary["freeze"]["path"]).resolve() == freeze_file, "Run identifies a different freeze")
    model_dir = Path(frozen["context"]["model_dir"]).resolve()
    require(not target.is_relative_to(model_dir), "Output overlaps model files")
    processes = [parse(line) for line in safe_file(source, "processes.jsonl").read_bytes().splitlines() if line.strip()]
    exited = [row for row in processes if row["stage"] == "worker_exited"]
    require([row["size"] for row in exited] == list(SIZES) and all(row["returncode"] == 0 for row in exited),
            "Worker completion evidence is missing or unsuccessful")
    python_paths = {row["command"][0] for row in processes if row["stage"] == "worker_start"}
    pairs = [(project, "<PROJECT>"), (frozen["context"]["project"], "<PROJECT>"),
             (model_dir, "<MODEL_DIR>"), (Path.home(), "<HOME>"), (sys.base_prefix, "<PYTHON_BASE>")]
    pairs += [(path, "<PYTHON>") for path in python_paths] + list(extra_aliases)
    aliases = aliases_for(pairs)
    inputs = [(freeze_file, "freeze.json")] + [(safe_file(source, name), "run/" + name) for name in allowlist()]
    prepared, parsed_values = [], []
    counts = {"files": len(inputs), "json": 0, "jsonl": 0, "stdout": 0, "stderr": 0, "jsonl_rows": 0}
    for path, relative in inputs:
        raw = path.read_bytes()
        suffix = path.suffix[1:]
        counts[suffix] += 1
        if suffix == "stderr":
            public = replace_paths(raw.decode("utf-8"), aliases).encode("utf-8")
            check_no_paths(public.decode("utf-8"), aliases)
        else:
            before = ([parse(line) for line in raw.splitlines() if line.strip()] if suffix == "jsonl" else parse(raw))
            parsed_values.append(before)
            after = redact(before, aliases)
            public = b"".join(encode(row) for row in after) if suffix == "jsonl" else encode(after)
            reparsed = ([parse(line) for line in public.splitlines()] if suffix == "jsonl" else parse(public))
            assert_preserved(before, reparsed, aliases)
            check_no_paths(reparsed, aliases)
            if suffix == "jsonl":
                counts["jsonl_rows"] += len(before)
        prepared.append((path, relative, raw, public))
    raw_hashes = {path: sha256(raw) for path, _, raw, _ in prepared}
    for value in parsed_values:
        verify_raw_references(value, raw_hashes)
    require(all(path.read_bytes() == raw for path, _, raw, _ in prepared), "Raw evidence changed during preparation")
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for path, relative, raw, public in prepared:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(public)
        records.append({"raw_relative_path": path.relative_to(project).as_posix() if path.is_relative_to(project)
                        else ("<RAW_FREEZE>" if path == freeze_file else "<RAW_RUN>/" + path.relative_to(source).as_posix()),
                        "raw_bytes": len(raw), "raw_sha256": sha256(raw), "export_relative_path": relative,
                        "export_bytes": len(public), "export_sha256": sha256(public)})
    require(all(path.read_bytes() == raw for path, _, raw, _ in prepared), "Raw evidence changed during export")
    catalog = {"version": "cost-export-v1", "created_at_utc": datetime.now(timezone.utc).isoformat(),
               "exporter_sha256": sha256(Path(__file__).read_bytes()), "raw_freeze_sha256": freeze_hash,
               "product_commit": frozen["identity"]["product_commit"], "counts": counts, "records": records,
               "raw_evidence_unchanged": True, "original_hash_fields_preserved": True,
               "protected_query_excerpt_text_values_unchanged": True,
               "external_raw_references": redact(frozen.get("references", {}), aliases),
               "scope": "Reading copies only. Internal artifact hashes identify raw files, not these portable copies."}
    check_no_paths(catalog, aliases)
    (target / "export-catalog.json").write_bytes(encode(catalog))
    (target / "README.md").write_text(
        "# Portable P07 cost evidence\n\n"
        "Only an operational run marked complete is exported. Metadata local path prefixes become placeholders; "
        "query/excerpt/text fields, CLI --query arguments, numeric values and JSON/JSONL row/result order are preserved. "
        "Raw evidence remains unchanged. SQLite indexes/WAL/SHM, copied corpora and model weights are excluded.\n\n"
        "export-catalog.json maps each raw-relative file and raw SHA256/byte count to its exported relative file "
        "and exported SHA256/byte count. Hash fields INSIDE evidence still identify the ORIGINAL RAW artifacts. "
        "Resolve them through records.raw_sha256; external P05/platform references use their existing public catalogs. "
        "The catalog is not self-hashed. Metadata-only path redaction can make raw/export hashes differ.\n\n"
        "These are reading copies, not executable freeze inputs. Preserve the measured/estimated distinction, "
        "50-query percentiles versus matched 15-query mean, unavailable physical I/O and sampled single-PID RSS limits. "
        "Reproduction requires new operational artifacts from the published product, model, data, dependencies and protocol.\n",
        encoding="utf-8")
    return catalog


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--output", default=str(ROOT / "artifacts/cost-export"))
    parser.add_argument("--alias", action="append", default=[], metavar="PATH=LABEL")
    args = parser.parse_args(argv)
    try:
        aliases = []
        for value in args.alias:
            path, label = value.rsplit("=", 1)
            require(Path(path).is_absolute() and re.fullmatch(r"<[A-Z_]+>", label), "Alias must be absolute PATH=<LABEL>")
            aliases.append((path, label))
        catalog = export_costs(args.input_root, args.freeze, args.output, extra_aliases=aliases)
        print(json.dumps({"status": "exported", "files": catalog["counts"]["files"], "output": args.output}))
        return 0
    except Exception as error:
        print(f"Cost evidence export failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
