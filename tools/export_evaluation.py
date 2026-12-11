"""Publish path-redacted copies without changing operational evaluation evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import unicodedata


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def path_aliases(project, model_dir=None):
    pairs = []
    projects = (Path(project).absolute(), Path(project).resolve())
    if model_dir is not None:
        for model in (Path(model_dir).absolute(), Path(model_dir).resolve()):
            pairs.append((model, "<MODEL_DIR>"))
    pairs.extend((base, "<PROJECT>") for base in projects)
    aliases = []
    for path, label in pairs:
        values = [str(path), path.as_posix()]
        if path.is_absolute():
            values.append(path.as_uri())
        for value in values:
            for form in ("NFC", "NFD"):
                normalized = unicodedata.normalize(form, value)
                aliases.extend(((normalized, label),
                                (json.dumps(normalized)[1:-1], label)))
    return sorted(set(aliases), key=lambda item: -len(item[0]))


def redact(value, aliases):
    if isinstance(value, dict):
        return {key: item if key in {"query", "excerpt", "text"} and isinstance(item, str)
                else redact(item, aliases) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, aliases) for item in value]
    if isinstance(value, str):
        for original, label in aliases:
            value = value.replace(original, label)
        # Reading-copy paths use POSIX separators on every host. Evidence text
        # above is deliberately excluded, and unrelated strings are untouched.
        if value.startswith(("<PROJECT>\\", "<MODEL_DIR>\\")):
            value = value.replace("\\", "/")
    return value


def export_evidence(input_root, output, project, model_dir=None):
    root, target = (Path(p).resolve() for p in (input_root, output))
    if target.exists() or target.is_relative_to(root) or root.is_relative_to(target):
        raise ValueError("Use a new output directory outside the operational evidence tree")
    aliases = path_aliases(Path(project).absolute(), model_dir)
    candidates = []
    for item in sorted(root.iterdir()):
        if item.is_symlink():
            raise ValueError("Symlink evidence is not supported")
        if item.is_file():
            candidates.append(item)
        elif item.is_dir():
            candidates.extend(sorted(p for p in item.iterdir() if p.is_file()))
    prepared = []
    for path in candidates:
        if path.is_symlink():
            raise ValueError("Symlink evidence is not supported")
        if path.suffix not in {".json", ".jsonl"}:
            continue
        raw = path.read_bytes()
        if path.suffix == ".jsonl":
            values = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
            public = "".join(json.dumps(redact(value, aliases), ensure_ascii=False,
                                        sort_keys=True, allow_nan=False) + "\n" for value in values)
        else:
            public = json.dumps(redact(json.loads(raw), aliases), ensure_ascii=False,
                                sort_keys=True, indent=2, allow_nan=False) + "\n"
        prepared.append((path, raw, public.encode("utf-8")))
    if not prepared:
        raise ValueError("No top-level run JSON/JSONL evidence found")
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for path, raw, public in prepared:
        relative = path.relative_to(root)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(public)
        if path.read_bytes() != raw:
            raise RuntimeError("Operational evidence changed during export")
        records.append({"raw_relative_path": relative.as_posix(), "raw_sha256": sha256(raw),
                        "export_relative_path": relative.as_posix(), "export_sha256": sha256(public)})
    catalog = {"version": "1.0", "created_at_utc": datetime.now(timezone.utc).isoformat(),
               "exporter_sha256": sha256(Path(__file__).read_bytes()), "records": records,
               "raw_evidence_unchanged": True,
               "original_hash_fields_preserved": True,
               "scope": "Portable reading copies; original artifact references retain raw hashes. Resolve them through this catalog. These copies are not operational freeze inputs."}
    (target / "export-catalog.json").write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
    (target / "README.md").write_text(
        "# Portable quality evidence\n\n"
        "JSON/JSONL values and row order are preserved; project/model path prefixes are replaced by labels. "
        "Operational originals remain unchanged in the local `artifacts/quality/` tree. "
        "The `export-catalog.json` maps each original file hash to its published copy hash. "
        "Hash fields inside copied artifacts still identify the ORIGINAL files; they were not silently rewritten.\n\n"
        "These reading copies are not executable freeze inputs. Reproduce with a new operational "
        "calibrate → freeze → evaluate run using the published protocol, data, model and code identities. "
        "SQLite indexes and working corpus copies are excluded.\n", encoding="utf-8")
    return catalog


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-dir")
    args = parser.parse_args()
    catalog = export_evidence(args.input_root, args.output, Path(__file__).resolve().parents[1], args.model_dir)
    print(json.dumps({"status": "exported", "files": len(catalog["records"])}))


if __name__ == "__main__":
    main()
