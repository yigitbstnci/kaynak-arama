"""Local stdio MCP adapter over the shared search service and model worker.

Only transport, validation and lifecycle wiring live here. Ranking, source
boundaries and source reading remain owned by ``service``.
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from contextlib import asynccontextmanager
from copy import deepcopy
import functools
from importlib.resources import files
import json
import logging
import math
import sys

import anyio
from jsonschema import Draft202012Validator
from mcp import MCPError
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    INVALID_PARAMS, CallToolResult, ListToolsResult, TextContent, Tool,
    ToolAnnotations,
)

from . import __version__, service
from .errors import SourceSearchError

logger = logging.getLogger(__name__)


def load_tool_schemas():
    """Read the packaged contract, including in a non-editable wheel install."""
    return json.loads(files("kaynak_arama").joinpath("tool_schemas.json").read_text(encoding="utf-8"))


def _argument_error(name, arguments, validator):
    errors = list(validator.iter_errors(arguments))
    if not errors:
        return None
    if not isinstance(arguments, dict) or any(error.validator == "additionalProperties" for error in errors):
        return SourceSearchError("INVALID_ARGUMENTS", "Tool arguments do not match the input schema.")
    if name == "search_sources":
        return SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
    return SourceSearchError("INVALID_SOURCE_ID", "Source identity must be a lowercase SHA256 digest.")


def _result(body, validator):
    try:
        validator.validate(body)
        rendered = json.dumps(body, ensure_ascii=False, allow_nan=False)
    except Exception:
        logger.exception("Shared service returned an invalid tool result")
        body = SourceSearchError("INTERNAL_ERROR", "Unexpected result validation failure.").to_dict()
        rendered = json.dumps(body, ensure_ascii=False, allow_nan=False)
    return CallToolResult(
        content=[TextContent(type="text", text=rendered)],
        structured_content=body,
        is_error=body["status"] == "error",
    )


_DEFAULT_READ_SOURCE = service.read_source


def get_server(index_dir, model_dir=None, idle_timeout=300, *, worker=None):
    """Build a server; an injected worker is for embedding and test harnesses.

    The server owns closing this manager, including an injected manager. Merely
    constructing a server never launches a model subprocess.
    """
    if isinstance(idle_timeout, bool) or not isinstance(idle_timeout, (int, float)) or not math.isfinite(idle_timeout) or idle_timeout <= 0:
        raise ValueError("idle_timeout must be a finite positive number of seconds")
    if worker is None:
        from .worker import WorkerManager
        worker = WorkerManager(index_dir, model_dir=model_dir, idle_timeout=idle_timeout)

    schemas = load_tool_schemas()
    names = ("search_sources", "read_source")
    inputs = {name: schemas[f"{name}.input"] for name in names}
    outputs = {name: {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
                      "anyOf": [schemas[f"{name}.output"], schemas["error"]]} for name in names}
    input_validators = {name: Draft202012Validator(schema) for name, schema in inputs.items()}
    output_validators = {name: Draft202012Validator(schema) for name, schema in outputs.items()}
    descriptions = {
        "search_sources": "Karışık Türkçe/İngilizce arşivin son indeks snapshot'ında en çok beş farklı kaynak dosyasını bul. Puan doğruluk olasılığı değildir; kaynak değişiklikleri için CLI update gerekir.",
        "read_source": "İndekste bilinen kaynak kimliğinin mevcut metnini modeli yüklemeden oku. changed mevcut metni, missing null metni bildirir; değişen metin eski arama kesitini doğrulamaz.",
    }
    tools = [Tool(name=name, description=descriptions[name],
                  input_schema=deepcopy(inputs[name]), output_schema=deepcopy(outputs[name]),
                  annotations=ToolAnnotations(read_only_hint=True, destructive_hint=False,
                                              idempotent_hint=True, open_world_hint=False))
             for name in names]

    catalog_cache = service.CatalogCache()

    @asynccontextmanager
    async def lifespan(server):
        try:
            yield worker
        finally:
            catalog_cache.clear()
            # EOF or request cancellation must not abandon model cleanup.
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(worker.close)

    async def list_tools(ctx, params):
        return ListToolsResult(tools=tools)

    async def call_tool(ctx, params):
        name = params.name
        if name not in inputs:
            raise MCPError(code=INVALID_PARAMS, message=f"Unknown tool: {name}")
        arguments = params.arguments if params.arguments is not None else {}
        invalid = _argument_error(name, arguments, input_validators[name])
        if invalid is not None:
            return _result(invalid.to_dict(), output_validators[name])
        try:
            if name == "search_sources":
                # Default abandon_on_cancel=False keeps the worker's active
                # lease until the synchronous operation has actually finished.
                body = await anyio.to_thread.run_sync(ctx.lifespan_context.search, arguments["query"])
            else:
                if service.read_source is _DEFAULT_READ_SOURCE:
                    body = await anyio.to_thread.run_sync(
                        functools.partial(service.read_source, index_dir, arguments["source_id"], catalog_cache=catalog_cache)
                    )
                else:
                    body = await anyio.to_thread.run_sync(service.read_source, index_dir, arguments["source_id"])
        except SourceSearchError as exc:
            body = exc.to_dict()
        except Exception:
            logger.exception("Unexpected failure executing %s", name)
            body = SourceSearchError("INTERNAL_ERROR", "Unexpected execution failure; see server stderr.").to_dict()
        return _result(body, output_validators[name])

    return Server("kaynak-arama", version=__version__,
                  instructions="Kaynak arama aracı yerel dosyaları bulur; kaynaklardan nihai cevap üretmez. Arama son indeks snapshot'ını, read_source mevcut dosyayı okur.",
                  lifespan=lifespan, on_list_tools=list_tools, on_call_tool=call_tool,
                  get_tool_input_schema=lambda name: inputs.get(name))


async def serve(index_dir, model_dir=None, idle_timeout=300, *, worker=None):
    """Serve one local MCP connection until the client's stdin closes."""
    server = get_server(index_dir, model_dir, idle_timeout, worker=worker)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="kaynak-arama-mcp", description="Yerel kaynak arama MCP stdio sunucusu.")
    parser.add_argument("--index", required=True, help="Arşive bağlı kalıcı indeks dizini.")
    parser.add_argument("--model-dir", help="Önceden hazırlanmış E5-base dizini.")
    parser.add_argument("--idle-timeout-seconds", type=float, default=300,
                        help="Model işçisinin boşta kapanma süresi; varsayılan 300 saniye.")
    args = parser.parse_args(argv)
    if not math.isfinite(args.idle_timeout_seconds) or args.idle_timeout_seconds <= 0:
        parser.error("--idle-timeout-seconds must be a finite positive number")
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        anyio.run(serve, args.index, args.model_dir, args.idle_timeout_seconds)
    except KeyboardInterrupt:
        return 0
    except Exception:
        logger.exception("MCP stdio server failed")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
