"""Strict, model-free contracts shared by the E03 MCP and contract exports."""
from copy import deepcopy
from kaynak_arama.mcp_server import load_tool_schemas


def record(properties, required=None):
    return {"type": "object", "additionalProperties": False,
            "required": list(properties) if required is None else required, "properties": properties}


def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def contracts(base=None, *, bundle=False):
    base = base or load_tool_schemas()
    original = base["search_sources.output"]["properties"]["results"]["items"]["properties"]
    text = {"type": "string", "minLength": 1}
    offset = {"type": "integer", "minimum": 0}
    digest = original["content_sha256"]
    sid = original["source_id"]
    session_id = {"type": "string", "pattern": "^[a-f0-9]{32}$"}
    date = {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$", "format": "date"}
    number = {"type": "number"}
    strings = {"type": "array", "items": text}
    span = record({"source_id": sid, "text": text, "start": offset, "end": offset})
    literal = record({"text": text, "start": offset, "end": offset})
    quote = record({"kind": {"enum": ["retrieval", "qa_context"]}, **literal["properties"]})
    metadata = record({**{key: nullable(text) for key in ("title", "subject")},
                       **{key: nullable(date) for key in ("document_date", "valid_from", "valid_until")}, "supersedes": strings})
    origins = record({key: {"enum": ["frontmatter", "sidecar"]} for key in metadata["properties"]}, [])
    validity = record({"status": {"enum": ["unknown", "active", "future", "expired", "superseded"]},
        "temporal_status": {"enum": ["unknown", "active", "future", "expired"]}, "as_of": date,
        "basis": {"const": "declared_metadata"}, "semantic_validity_verified": {"const": False},
        **{key: nullable(date) for key in ("document_date", "valid_from", "valid_until")},
        "superseded_by": {"type": "array", "items": record({"source_id": sid, "relative_path": text,
            "content_sha256": digest, "valid_from": nullable(date)})},
        "unresolved_supersedes": strings,
        "reason": {"enum": ["effective_supersession", "undated_supersession", "declared_interval", "no_validity_dates"]}})
    physical = {"enum": ["current", "changed", "missing"]}
    context = record({"document_title": nullable(text), "heading_path": strings,
                      "embedding_context": {"type": "string", "maxLength": 512}, "prefix_truncated": {"type": "boolean"}})
    qa = record({"status": {"enum": ["sufficient_evidence", "insufficient_evidence"]},
        "score": number, "threshold": number, "best_span": nullable(span),
        "reason_code": {"enum": ["span_above_null_threshold", "span_not_above_null_threshold"]},
        "semantic_evidence_verified": {"const": False}})
    best = record({**span["properties"], "path": text, "relative_path": text, "score": number,
        "semantic_evidence_verified": {"const": False}, "validity": validity, "source_status": physical, "content_sha256": digest})
    source = record({**{key: original[key] for key in ("source_id", "path", "relative_path", "content_sha256", "rank", "match_status")},
        "retrieval_score": number, "quotes": {"type": "array", "minItems": 1, "maxItems": 2, "items": quote}, "qa": qa,
        "context": context, "metadata": metadata, "metadata_source": origins, "validity": validity,
        "source_status": physical, "current_sha256": nullable(digest)})
    search = record({"schema_version": {"const": "e03-context-1"}, "status": {"enum": ["ok", "empty_archive"]},
        "query": text, "snapshot_id": digest, "as_of": date,
        "index_metadata": record({"status": {"enum": ["current", "changed"]},
            "indexed_sidecar_sha256": nullable(digest), "current_sidecar_sha256": nullable(digest)}),
        "decision": qa["properties"]["status"], "threshold": number, "best_answer": nullable(best),
        "results": {"type": "array", "maxItems": 5, "items": source},
        "evidence_scope": {"const": "retrieved_sources_individually"}, "semantic_evidence_verified": {"const": False}, "warnings": strings})
    bridge_input = record({"entity": {**text, "maxLength": 80}, "missing_information": {**text, "maxLength": 128},
        "reason": {**text, "maxLength": 2000}, "source_id": sid, "content_sha256": digest, "quote": literal})
    bridge = record({**bridge_input["properties"], "path": text, "relative_path": text,
        "literal_verified": {"const": True}, "semantic_relation_verified": {"const": False}, "verified_at": text})
    errors = deepcopy(base["error"])
    codes = errors["properties"]["error"]["properties"]["code"]["enum"]
    codes[:] = sorted(set(codes) | {"SNAPSHOT_CHANGED", "INVALID_EVIDENCE", "QA_SCORING_FAILED", "INVALID_SOURCES",
        "INVALID_RECORD", "INVALID_NUMBER", "INVALID_LOGITS", "INVALID_OFFSETS", "INVALID_TOKENIZER", "TOKENIZER_NOT_FAST",
        "NO_CONTEXT_TOKENS", "INVALID_METADATA", "SESSION_STORE_ERROR", "SESSION_NOT_FOUND", "SESSION_BUSY",
        "SESSION_FINISHED", "INVALID_BRIDGE", "STALE_BRIDGE", "SEARCH_INTERRUPTED"})
    error_detail = errors["properties"]["error"]
    step = record({"number": {"type": "integer", "minimum": 1, "maximum": 2}, "query": text, "reason": text,
        "bridge": nullable(bridge), "status": {"enum": ["pending", "completed", "failed"]},
        "started_at": text, "finished_at": nullable(text), "response": nullable(search), "error": nullable(error_detail)})
    read = record({"source_id": sid, "path": text, "relative_path": text, "indexed_sha256": digest,
        "current_sha256": nullable(digest), "status": physical, "length": offset, "read_at": text})
    assessment = record({"decision": {"enum": ["sufficient", "insufficient", "uncertain"]}, "reason": text,
        "answer": nullable(text), "source_ids": {"type": "array", "items": sid},
        "host_supplied": {"const": True}, "semantic_evidence_verified": {"const": False}})
    aggregate = record({**{key: original[key] for key in ("source_id", "path", "relative_path", "content_sha256")},
        "quotes": {"type": "array", "minItems": 1, "maxItems": 4, "items": quote},
        "observations": {"type": "array", "minItems": 1, "maxItems": 2, "items": record({
            "search": {"type": "integer", "minimum": 1, "maximum": 2}, "query": text, "result": source})}})
    session = record({"schema_version": {"const": "e03-search-session-1"}, "status": {"enum": ["ok", "error"]},
        "session": record({"id": session_id, "original_question": text, "as_of": date,
            "max_searches": {"enum": [1, 2]}, "search_count": {"type": "integer", "minimum": 1, "maximum": 2},
            "status": {"enum": ["pending", "awaiting_assessment", "stopped", "failed"]},
            "stop_reason": nullable({"enum": ["empty_archive", "no_new_information", "search_budget_exhausted", "repeated_sources",
                "search_failed", "repeated_query", "host_satisfied", "host_stopped"]}), "snapshot_id": digest}),
        "answer_query": nullable(text), "results": search["properties"]["results"], "best_answer": nullable(best),
        "evidence_sources": {"type": "array", "maxItems": 10, "items": aggregate},
        "trace": record({"steps": {"type": "array", "minItems": 1, "maxItems": 2, "items": step},
            "reads": {"type": "array", "items": read}, "assessment": nullable(assessment)}),
        "error": nullable(error_detail), "semantic_evidence_verified": {"const": False}})
    recent = record({"schema_version": {"const": "e03-session-list-1"}, "status": {"const": "ok"},
        "sessions": {"type": "array", "maxItems": 100, "items": record({**session["properties"]["session"]["properties"],
            "index_dir": text, "last_started_at": text})}, "model_loaded": {"const": False}})
    inputs = {
        "search_sources": record({"query": text, "as_of": date}, ["query"]),
        "read_source": record({"source_id": sid, "session_id": session_id}, ["source_id"]),
        "start_search": record({"query": {**text, "maxLength": 4096}, "as_of": date, "max_searches": {"enum": [1, 2], "default": 2}}, ["query"]),
        "continue_search": record({"session_id": session_id, "bridge": bridge_input}),
        "finish_search": record({"session_id": session_id, "decision": assessment["properties"]["decision"],
            "reason": {**text, "maxLength": 2000}, "answer": nullable({**text, "maxLength": 16000}),
            "source_ids": assessment["properties"]["source_ids"]}, ["session_id", "decision", "reason"]),
        "get_search_session": record({"session_id": session_id}),
        "list_search_sessions": record({"limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}}, [])}
    inputs["preserve_search"] = record({"query": text, "language": {"enum": ["tr", "en", "auto"], "default": "auto"}, "as_of": date}, ["query"])
    preserve_best = record({**best["properties"], "route": {"enum": ["original", "english"]}, "rank": original["rank"]},
                          [k for k in best["properties"] if k != "source_status"] + ["route", "rank"])
    preserve = record({"schema_version": {"const": "preserve-1"}, "status": {"const": "ok"},
        "query": text, "language": {"enum": ["tr", "en"]}, "as_of": date, "snapshot_id": digest,
        "best_answer": nullable(preserve_best), "original_rejected": {"type": "boolean"},
        "search_count": {"enum": [1, 2]}, "searches": record({"original": search, "english": search}, ["original"]),
        "semantic_evidence_verified": {"const": False}})
    outputs = {name: {"type": "object", "anyOf": [search if name == "search_sources" else
                preserve if name == "preserve_search" else base["read_source.output"] if name == "read_source" else recent if name == "list_search_sessions" else session, errors]} for name in inputs}
    # Standalone local references keep list_tools small enough for hosts while
    # retaining full nested validation, including persisted per-hop responses.
    components = {"span": span, "literal": literal, "quote": quote, "metadata": metadata,
        "metadata_source": origins, "validity": validity, "context": context, "qa": qa,
        "best_answer": best, "source": source, "search": search, "bridge_input": bridge_input,
        "bridge": bridge, "error_detail": error_detail, "error": errors, "step": step, "read": read,
        "assessment": assessment, "aggregate": aggregate, "session": session, "recent": recent,
        "read_source": base["read_source.output"]}

    def substitute(value, omit=None):
        for name, component in components.items():
            if value is component and name != omit:
                return {"$ref": "#/$defs/" + name}
        if isinstance(value, dict):
            return {key: substitute(item) for key, item in value.items()}
        if isinstance(value, list):
            return [substitute(item) for item in value]
        return value

    definitions = {name: substitute(value, name) for name, value in components.items()}

    def standalone(value):
        result = substitute(value)
        used = set()
        def visit(item):
            if isinstance(item, dict):
                ref = item.get("$ref", "")
                if ref.startswith("#/$defs/") and ref[8:] not in used:
                    used.add(ref[8:])
                    visit(definitions[ref[8:]])
                for child in item.values():
                    visit(child)
            elif isinstance(item, list):
                for child in item:
                    visit(child)
        visit(result)
        return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", **result,
                **({"$defs": {key: definitions[key] for key in sorted(used)}} if used else {})}

    if bundle:
        return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$defs": definitions,
                "inputs": substitute(inputs), "outputs": substitute(outputs),
                **{name: substitute(value) for name, value in {"search": search, "session": session, "recent": recent, "error": errors}.items()}}
    return {"inputs": {name: standalone(value) for name, value in inputs.items()},
            "outputs": {name: standalone(value) for name, value in outputs.items()},
            **{name: standalone(value) for name, value in {"search": search, "session": session, "recent": recent, "error": errors}.items()}}
