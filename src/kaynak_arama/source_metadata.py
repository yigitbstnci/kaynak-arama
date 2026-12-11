"""Declared document dates and replacement links; never inferred from mtime."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import PurePosixPath
import re

from .errors import SourceSearchError

METADATA_FILE = ".kaynak-arama-metadata.json"
METADATA_POLICY = {"name": "declared-metadata", "version": 1,
                   "frontmatter_limit": 65536, "valid_until": "exclusive"}
FIELDS = ("title", "subject", "document_date", "valid_from", "valid_until", "supersedes")


def invalid(message):
    raise SourceSearchError("INVALID_METADATA", message)


def iso_date(value, field="date"):
    if isinstance(value, datetime):
        invalid(f"{field}: use an explicit YYYY-MM-DD date, not a timestamp.")
    if isinstance(value, date):
        return value.isoformat()
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        invalid(f"{field}: expected YYYY-MM-DD.")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as error:
        raise SourceSearchError("INVALID_METADATA", f"{field}: invalid calendar date.") from error


def as_of_date(value=None):
    try:
        return date.today().isoformat() if value is None else iso_date(value, "as_of")
    except SourceSearchError as error:
        raise SourceSearchError("INVALID_ARGUMENTS", "as_of must be a valid YYYY-MM-DD date.") from error


def relative_reference(value):
    if (not isinstance(value, str) or not value or "\\" in value
            or PurePosixPath(value).is_absolute() or re.match(r"^[A-Za-z]:", value)
            or any(part in {"", ".", ".."} for part in value.split("/"))):
        invalid("supersedes and sidecar keys require an archive-relative POSIX path.")
    return value


def normalize_metadata(value=None):
    value = {} if value is None else value
    if not isinstance(value, dict) or set(value) - set(FIELDS):
        invalid("Document metadata must be an object containing only supported fields.")
    result = {key: None for key in FIELDS if key != "supersedes"}
    result["supersedes"] = []
    for key in ("title", "subject"):
        if value.get(key) is not None:
            if not isinstance(value[key], str) or not value[key].strip() or len(value[key]) > 1024:
                invalid(f"{key}: expected a nonempty string up to 1024 characters.")
            result[key] = value[key].strip()
    for key in ("document_date", "valid_from", "valid_until"):
        if value.get(key) is not None:
            result[key] = iso_date(value[key], key)
    if result["valid_from"] and result["valid_until"] and result["valid_until"] <= result["valid_from"]:
        invalid("valid_until must be after valid_from; the end date is exclusive.")
    links = value.get("supersedes", [])
    if isinstance(links, str):
        links = [links]
    if not isinstance(links, list) or len(links) > 100:
        invalid("supersedes must be a list of at most 100 relative paths.")
    result["supersedes"] = sorted(set(relative_reference(item) for item in links))
    return result


def frontmatter(text):
    """Return declared fields and body offset; preserve raw source bytes/offsets."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].lstrip("\ufeff").strip() != "---":
        return {}, 0
    end = next((i for i in range(1, len(lines)) if lines[i].strip() in {"---", "..."}), None)
    if end is None:
        return {}, 0
    block = "".join(lines[1:end])
    if len(block) > METADATA_POLICY["frontmatter_limit"]:
        invalid("Frontmatter exceeds the supported metadata size.")
    import yaml
    try:
        raw = yaml.safe_load(block)
    except yaml.YAMLError as error:
        if re.search(r"(?m)^(kaynak_arama|title|subject|document_date|valid_from|valid_until|supersedes)\s*:", block):
            raise SourceSearchError("INVALID_METADATA", "Cannot parse declared YAML metadata.") from error
        return {}, 0
    if not isinstance(raw, dict):
        return {}, 0
    scoped = raw.get("kaynak_arama")
    if scoped is not None:
        if not isinstance(scoped, dict):
            invalid("kaynak_arama frontmatter must be an object.")
        value = scoped
        if "title" not in value and isinstance(raw.get("title"), str):
            value = {**value, "title": raw["title"]}
    else:
        value = {key: raw[key] for key in FIELDS if key in raw}
    normalize_metadata(value)
    return value, sum(len(line) for line in lines[:end + 1])


def parse_sidecar(payload):
    if payload is None:
        return {}
    try:
        def unique(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    invalid("Duplicate metadata JSON key.")
                result[key] = item
            return result
        value = json.loads(payload.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, UnicodeError) as error:
        raise SourceSearchError("INVALID_METADATA", "Metadata sidecar is not valid UTF-8 JSON.") from error
    if (not isinstance(value, dict) or set(value) != {"schema_version", "documents"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or not isinstance(value["documents"], dict)):
        invalid("Sidecar requires schema_version: 1 and a documents object.")
    result = {}
    for path, fields in value["documents"].items():
        if not isinstance(fields, dict):
            invalid("Each sidecar document requires a metadata object.")
        result[relative_reference(path)] = fields
        normalize_metadata(fields)
    return result


def document_metadata(text, sidecar=None):
    declared, start = frontmatter(text)
    overrides = sidecar or {}
    origins = {key: "frontmatter" for key in declared}
    origins.update({key: "sidecar" for key in overrides})
    return normalize_metadata({**declared, **overrides}), start, origins


def validate_relationships(documents):
    by_path = {doc["relative_path"]: doc for doc in documents}
    visiting, visited = set(), set()
    for start in by_path:
        stack = [(start, False)]
        while stack:
            path, exiting = stack.pop()
            if exiting:
                visiting.discard(path)
                visited.add(path)
                continue
            if path in visiting:
                invalid("supersedes links must not contain cycles or self references.")
            if path in visited:
                continue
            visiting.add(path)
            stack.append((path, True))
            stack.extend((target, False) for target in by_path[path]["metadata"]["supersedes"] if target in by_path)


def validity_catalog(documents, as_of=None):
    reference = as_of_date(as_of)
    validate_relationships(documents)
    by_path = {doc["relative_path"]: doc for doc in documents}
    superseded_by = {path: [] for path in by_path}
    for doc in documents:
        for target in doc["metadata"]["supersedes"]:
            if target in superseded_by:
                superseded_by[target].append(doc)
    output = {}
    for path, doc in by_path.items():
        meta = doc["metadata"]
        start, end = meta["valid_from"], meta["valid_until"]
        temporal = ("future" if start and reference < start else
                    "expired" if end and reference >= end else "active" if start else "unknown")
        successors = superseded_by[path]
        effective = [item for item in successors if item["metadata"]["valid_from"] and item["metadata"]["valid_from"] <= reference]
        undated = [item for item in successors if item["metadata"]["valid_from"] is None]
        status = "superseded" if effective else "unknown" if undated else temporal
        output[doc["source_id"]] = {
            "status": status, "temporal_status": temporal, "as_of": reference,
            "basis": "declared_metadata", "semantic_validity_verified": False,
            "document_date": meta["document_date"], "valid_from": start, "valid_until": end,
            "superseded_by": [{"source_id": item["source_id"], "relative_path": item["relative_path"],
                               "content_sha256": item["content_sha256"], "valid_from": item["metadata"]["valid_from"]}
                              for item in sorted(successors, key=lambda row: row["relative_path"])],
            "unresolved_supersedes": [target for target in meta["supersedes"] if target not in by_path],
            "reason": "effective_supersession" if effective else "undated_supersession" if undated else "declared_interval" if start or end else "no_validity_dates"}
    return output
