"""Opt-in E03 MCP endpoint; the installed product entry point is unchanged."""
from __future__ import annotations

import argparse
from copy import deepcopy
import logging
import sys

import anyio
from jsonschema import Draft202012Validator
from mcp import MCPError
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import INVALID_PARAMS, ListToolsResult, Tool, ToolAnnotations

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.mcp_server import _argument_error, _result, load_tool_schemas

from .qa import LocalDecisionError
from .search import E03Search, error_response
from kaynak_arama import __version__


def search_output_schema(schemas):
    original = schemas["search_sources.output"]["properties"]["results"]["items"]["properties"]

    def record(properties):
        return {"type": "object", "additionalProperties": False,
                "required": list(properties), "properties": properties}

    offset = {"type": "integer", "minimum": 0}
    text = {"type": "string", "minLength": 1}
    number = {"type": "number"}
    span = record({"source_id": original["source_id"], "text": text, "start": offset, "end": offset})
    quote = record({"kind": {"enum": ["retrieval", "qa_context"]}, "text": text, "start": offset, "end": offset})
    qa = record({"status": {"enum": ["sufficient_evidence", "insufficient_evidence"]},
                 "score": number, "threshold": number, "best_span": {"anyOf": [span, {"type": "null"}]},
                 "reason_code": {"enum": ["span_above_null_threshold", "span_not_above_null_threshold"]},
                 "semantic_evidence_verified": {"const": False}})
    best = record({**span["properties"], "path": original["path"], "relative_path": original["relative_path"],
                   "score": number, "semantic_evidence_verified": {"const": False}})
    source = record({**{key: original[key] for key in ("source_id", "path", "relative_path", "content_sha256", "rank", "match_status")},
                     "retrieval_score": number, "quotes": {"type": "array", "minItems": 1, "maxItems": 2, "items": quote}, "qa": qa})
    return record({"schema_version": {"const": "e03-multi-source-1"}, "status": {"enum": ["ok", "empty_archive"]},
                   "query": text, "snapshot_id": schemas["search_sources.output"]["properties"]["snapshot_id"],
                   "decision": qa["properties"]["status"], "threshold": number,
                   "best_answer": {"anyOf": [best, {"type": "null"}]},
                   "results": {"type": "array", "maxItems": 5, "items": source},
                   "evidence_scope": {"const": "retrieved_sources_individually"},
                   "semantic_evidence_verified": {"const": False},
                   "warnings": {"type": "array", "items": {"type": "string"}}})


def get_server(engine):
    schemas = load_tool_schemas()
    search_output = search_output_schema(schemas)
    errors = deepcopy(schemas["error"])
    errors["properties"]["error"]["properties"]["code"]["enum"].extend([
        "SNAPSHOT_CHANGED", "INVALID_EVIDENCE", "QA_SCORING_FAILED", "INVALID_SOURCES",
        "INVALID_RECORD", "INVALID_NUMBER", "INVALID_LOGITS", "INVALID_OFFSETS",
        "INVALID_TOKENIZER", "TOKENIZER_NOT_FAST", "NO_CONTEXT_TOKENS"])
    names = ("search_sources", "read_source")
    inputs = {name: schemas[f"{name}.input"] for name in names}
    outputs = {"search_sources": {"type": "object", "anyOf": [search_output, errors]},
               "read_source": {"type": "object", "anyOf": [schemas["read_source.output"], schemas["error"]]}}
    validators = {name: Draft202012Validator(schema) for name, schema in inputs.items()}
    output_validators = {name: Draft202012Validator(schema) for name, schema in outputs.items()}
    descriptions = {
        "search_sources": "En fazla beş adayın dosya yolunu, gerçek alıntılarını ve E03 kararını getirir; best_answer E03'ün ayrı en iyi cevap adayıdır. Kaynaklar arasındaki bağlantıyı sen kur; QA reddi adayları gizlemez, puan doğruluk değildir.",
        "read_source": "Kaynak kimliğiyle mevcut dosyayı modeli yüklemeden oku. Arama alıntıları indeks snapshot'ına aittir; changed/missing durumunu dikkate al."}
    tools = [Tool(name=name, description=descriptions[name], input_schema=deepcopy(inputs[name]),
                  output_schema=deepcopy(outputs[name]), annotations=ToolAnnotations(
                    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False))
             for name in names]
    lock = anyio.Lock()

    async def list_tools(ctx, params):
        return ListToolsResult(tools=tools)

    async def call_tool(ctx, params):
        if params.name not in inputs:
            raise MCPError(code=INVALID_PARAMS, message="Unknown E03 tool.")
        arguments = params.arguments if params.arguments is not None else {}
        invalid = _argument_error(params.name, arguments, validators[params.name])
        if invalid is not None:
            return _result(invalid.to_dict(), output_validators[params.name])
        try:
            # One session uses each model and SQLite reader serially.
            async with lock:
                if params.name == "search_sources":
                    body = await anyio.to_thread.run_sync(engine.search, arguments["query"])
                else:
                    body = await anyio.to_thread.run_sync(service.read_source, engine.index_dir, arguments["source_id"])
        except (SourceSearchError, LocalDecisionError) as error:
            body = error_response(error)
        except Exception:
            logging.exception("E03 tool failed")
            body = SourceSearchError("INTERNAL_ERROR", "E03 execution failed; see stderr.").to_dict()
        return _result(body, output_validators[params.name])

    return Server("kaynak-arama-e03", version=__version__,
        instructions="Tüm results adaylarını birlikte değerlendir. best_answer doğrulanmış cevap değildir; E03 önerisidir. Kaynaklar arasındaki bağlantıyı ve nihai cevabı sen oluştur. Yetersiz tekil QA kararı birleşik kanıtın yetersizliğini ispatlamaz.",
        on_list_tools=list_tools, on_call_tool=call_tool,
        get_tool_input_schema=lambda name: inputs.get(name))


async def serve(engine):
    server = get_server(engine)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main(argv=None):
    parser = argparse.ArgumentParser(description="E03 çoklu kaynak için deneysel stdio MCP sunucusu.")
    parser.add_argument("--index", required=True)
    parser.add_argument("--qa-model-dir", required=True)
    parser.add_argument("--model-dir")
    args = parser.parse_args(argv)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    anyio.run(serve, E03Search(args.index, args.qa_model_dir, model_dir=args.model_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
