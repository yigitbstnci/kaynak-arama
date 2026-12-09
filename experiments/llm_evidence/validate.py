"""Validate structure and literal provenance, never semantic entailment.

API: validate_decision(payload, available_sources) -> JSON-serializable audit.
``payload`` is a mapping or strict JSON string. ``available_sources`` maps the
candidate allowlist IDs to {"text": visible_text, "start": global_start}, or a
list/tuple of such visible segments. Include only text actually shown to the
LLM, including successful read_source responses. An empty segment list permits
a candidate ID without pretending its text was seen. Offsets count Unicode
codepoints with an exclusive end, not UTF-8 bytes or UTF-16 code units.

The caller owns source hashes, snapshot integrity, and the visibility manifest.
A structurally valid audit says nothing about factual or semantic correctness.
No network, model, source-file reads, or production module imports occur here.
"""
from __future__ import annotations

from collections.abc import Mapping
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


SCHEMA = json.loads(Path(__file__).with_name("decision.schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(SCHEMA)
_VALIDATOR = Draft202012Validator(SCHEMA)


def _error(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _audit(errors: list[dict[str, str]], evidence: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "valid": not errors,
        "errors": errors,
        "normalized_evidence": [] if errors else (evidence or []),
        "semantic_entailment": "not_evaluated",
    }


def _pointer(parts) -> str:
    return "/" + "/".join(str(part).replace("~", "~0").replace("/", "~1") for part in parts) if parts else ""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Non-JSON numeric constant: {value}")


def _visible_segments(available_sources):
    errors = []
    segments = {}
    if not isinstance(available_sources, Mapping):
        return {}, [_error("invalid_available_sources", "", "Expected a source-ID mapping.")]
    for source_id, value in available_sources.items():
        path = _pointer([str(source_id)])
        if not isinstance(source_id, str) or not source_id.strip():
            errors.append(_error("invalid_available_sources", path, "Source IDs must be nonblank strings."))
            continue
        values = [value] if isinstance(value, Mapping) else value
        if not isinstance(values, (list, tuple)):
            errors.append(_error("invalid_available_sources", path, "Expected a visible segment or list/tuple of segments."))
            continue
        segments[source_id] = []
        for index, segment in enumerate(values):
            segment_path = _pointer([source_id, index])
            if not isinstance(segment, Mapping) or set(segment) != {"text", "start"}:
                errors.append(_error("invalid_available_sources", segment_path, "Each segment requires only text and start."))
                continue
            text, start = segment["text"], segment["start"]
            if not isinstance(text, str) or type(start) is not int or start < 0:
                errors.append(_error("invalid_available_sources", segment_path, "text must be a string and start a nonnegative integer."))
                continue
            segments[source_id].append((text, start))
    return segments, errors


def validate_decision(payload, available_sources) -> dict[str, Any]:
    """Return an audit; invalid input yields errors, with no partial evidence.

    ``valid`` means only schema and visible literal-quote checks passed. The
    original payload is never modified. For repeated literal matches, choose
    the lowest global start among all supplied segments, then the lowest segment
    index. Text is not casefolded, stripped, translated, or Unicode-normalized.
    """
    if isinstance(payload, str):
        try:
            payload = json.loads(payload, object_pairs_hook=_unique_object,
                                 parse_constant=_reject_constant)
        except (ValueError, TypeError, RecursionError) as exc:
            return _audit([_error("invalid_json", "", str(exc))])
    if not isinstance(payload, Mapping):
        return _audit([_error("schema_validation", "", "Expected a JSON object.")])
    payload = dict(payload)
    errors = [
        _error("schema_validation", _pointer(error.absolute_path), error.message)
        for error in sorted(_VALIDATOR.iter_errors(payload),
                            key=lambda error: (_pointer(error.absolute_path), error.message))
    ]
    if errors:
        return _audit(errors)
    # Keep the generation schema within the strict structured-output subset;
    # enforce decision-dependent and nonblank contracts explicitly here.
    if not payload["reason"].strip():
        errors.append(_error("blank_reason", "/reason", "A nonblank reason is required."))
    if payload["decision"] == "sufficient":
        if not isinstance(payload["answer"], str) or not payload["answer"].strip():
            errors.append(_error("missing_answer", "/answer", "sufficient requires a nonblank answer."))
        if not payload["evidence"]:
            errors.append(_error("missing_evidence", "/evidence", "sufficient requires at least one literal quote."))
    else:
        if payload["answer"] is not None:
            errors.append(_error("unexpected_answer", "/answer", "Non-sufficient decisions require answer=null."))
        if payload["evidence"]:
            errors.append(_error("unexpected_evidence", "/evidence", "Non-sufficient decisions require evidence=[]."))
    for index, item in enumerate(payload["evidence"]):
        for field in ("source_id", "quote"):
            if not item[field].strip():
                errors.append(_error("blank_evidence", _pointer(["evidence", index, field]),
                                     "Evidence IDs and literal quotes must not be blank."))
    if errors:
        return _audit(errors)
    segments, errors = _visible_segments(available_sources)
    if errors:
        return _audit(errors)
    normalized_evidence = []
    for index, item in enumerate(payload["evidence"]):
        source_id, quote = item["source_id"], item["quote"]
        if source_id not in segments:
            errors.append(_error("unknown_source_id", _pointer(["evidence", index, "source_id"]),
                                 "Source ID is outside the supplied candidate allowlist."))
            continue
        matches = []
        for segment_index, (text, start) in enumerate(segments[source_id]):
            local_start = text.find(quote)
            if local_start != -1:
                matches.append((start + local_start, segment_index))
        if not matches:
            errors.append(_error("quote_not_visible", _pointer(["evidence", index, "quote"]),
                                 "Literal quote was not found in text actually shown to the LLM."))
            continue
        start, _ = min(matches)
        normalized_evidence.append({"source_id": source_id, "quote": quote,
                                    "start": start, "end": start + len(quote)})
    return _audit(errors, normalized_evidence)
