"""Real SDK stdio adapter tests with an explicitly synthetic encoder.

These exercise protocol transport and the shared service, not real E5 quality,
model memory release, or acceptance on a second operating system.
"""
from __future__ import annotations

from contextlib import asynccontextmanager, redirect_stdout
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import tomllib
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator
from mcp import Client, MCPError, StdioServerParameters, stdio_client
from packaging.requirements import Requirement

from kaynak_arama import __version__, service
from kaynak_arama.cli import main as cli_main
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.mcp_server import get_server, load_tool_schemas

PROJECT = Path(__file__).resolve().parents[1]


class FixtureEncoder:
    spec = {"repo": "test/mcp-fixture-not-e5", "revision": "1",
            "backend": "fixture", "dimension": 2}

    def encode(self, texts, role="document"):
        return [[1.0, 0.0] for _ in texts]


class FixtureWorker:
    """Available only through this test module's subprocess launcher."""

    def __init__(self, index_dir):
        self.index_dir = index_dir
        self.encoder = FixtureEncoder()
        self.active = False

    def search(self, query):
        if query == "__model_missing__":
            raise SourceSearchError("MODEL_NOT_FOUND", "Pinned model directory not found; prepare it first.")
        if query == "__unexpected__":
            raise RuntimeError("private fixture implementation detail")
        if query == "__bad_result__":
            return {"status": "invented-success"}
        self.active = True
        try:
            if query == "__slow__":
                print("fixture_started", file=sys.stderr, flush=True)
                time.sleep(0.3)
                print("fixture_finished", file=sys.stderr, flush=True)
            if query == "__noise__":
                print("fixture Python stdout noise", flush=True)
                os.write(1, b"fixture native stdout noise\n")
            body = service.search_sources(self.index_dir, query, encoder=self.encoder)
            if query == "__non_finite__":
                body["results"][0]["score"] = float("nan")
            return body
        finally:
            self.active = False

    def close(self):
        print(f"fixture_closed_active={self.active}", file=sys.stderr, flush=True)


FIXTURE_SERVER = """
import anyio
import sys
from test_mcp import FixtureWorker
from kaynak_arama.mcp_server import serve
async def run():
    await serve(sys.argv[1], worker=FixtureWorker(sys.argv[1]))
anyio.run(run)
"""

MODEL_FREE_SERVER = """
import importlib.abc
import json
import sys
class ForbidHeavyImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'numpy', 'torch', 'transformers', 'sentence_transformers'} or fullname == 'kaynak_arama.encoder':
            raise AssertionError('Heavy import forbidden during MCP read_source: ' + fullname)
sys.meta_path.insert(0, ForbidHeavyImports())
import anyio
from kaynak_arama.worker import WorkerManager
from kaynak_arama.mcp_server import serve
manager = WorkerManager(sys.argv[1], model_dir='nonexistent-model-must-not-load', idle_timeout=0.1)
async def run():
    try:
        await serve(sys.argv[1], worker=manager)
    finally:
        print('MCP_DIAGNOSTIC:' + json.dumps(manager.stats()), file=sys.stderr, flush=True)
anyio.run(run)
"""


class McpDependencyTests(unittest.TestCase):
    def test_installed_sdk_satisfies_project_requirement(self):
        with (PROJECT / "pyproject.toml").open("rb") as source:
            dependencies = tomllib.load(source)["project"]["dependencies"]
        requirements = map(Requirement, dependencies)
        sdk = next(req for req in requirements if req.name == "mcp")
        self.assertIn(importlib.metadata.version("mcp"), sdk.specifier)


class McpTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="kaynak-mcp-")
        self.addCleanup(self.folder.cleanup)
        self.base = Path(self.folder.name)
        self.archive = self.base / "archive"
        self.archive.mkdir()
        self.index = self.base / "index"
        self.original = "Türkçe kaynak 🚀\r\nİkinci satır SQLite."
        self.source = self.archive / "kaynak.md"
        self.source.write_bytes(self.original.encode("utf-8"))
        (self.archive / "other.txt").write_text("Another source in English.", encoding="utf-8")
        service.build_index(self.archive, self.index, encoder=FixtureEncoder())
        self.source_id = hashlib.sha256(b"kaynak.md").hexdigest()
        self.schemas = load_tool_schemas()

    @asynccontextmanager
    async def client(self, *, script=FIXTURE_SERVER, mode="auto", index=None):
        log = tempfile.TemporaryFile(mode="w+", encoding="utf-8")
        self.addCleanup(log.close)
        self.server_log = log
        params = StdioServerParameters(
            command=sys.executable,
            args=["-B", "-c", script, str(index or self.index)],
            cwd=str(PROJECT),
            env={"PYTHONPATH": os.pathsep.join((str(PROJECT / "src"), str(PROJECT / "tests"))),
                 "PYTHONDONTWRITEBYTECODE": "1"},
        )
        async with Client(stdio_client(params, errlog=log), mode=mode, read_timeout_seconds=20) as client:
            yield client

    def log_text(self):
        self.server_log.seek(0)
        return self.server_log.read()

    def body(self, result, *, error=False):
        self.assertEqual(result.is_error, error)
        self.assertEqual(len(result.content), 1)
        self.assertEqual(result.content[0].type, "text")
        rendered = json.loads(result.content[0].text)
        self.assertEqual(rendered, result.structured_content)
        if error:
            Draft202012Validator(self.schemas["error"]).validate(rendered)
        return rendered

    async def test_packaged_schemas_equal_canonical_contracts(self):
        for name, schema in self.schemas.items():
            with self.subTest(name=name):
                canonical = json.loads((PROJECT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8"))
                self.assertEqual(schema, canonical)
                Draft202012Validator.check_schema(schema)

    async def test_real_stdio_discovery_search_read_and_cli_parity(self):
        query = "Türkçe kaynak"
        captured = io.StringIO()
        with patch("kaynak_arama.encoder.get_encoder", return_value=FixtureEncoder()):
            with redirect_stdout(captured):
                self.assertEqual(cli_main(["search", "--index", str(self.index), "--query", query]), 0)
        cli_body = json.loads(captured.getvalue())
        async with self.client() as client:
            self.assertEqual(client.protocol_version, "2026-07-28")
            self.assertEqual(client.server_info.name, "kaynak-arama")
            self.assertEqual(client.server_info.version, __version__)
            discovered = (await client.list_tools()).tools
            self.assertEqual([tool.name for tool in discovered], ["search_sources", "read_source"])
            for tool in discovered:
                self.assertEqual(tool.input_schema, self.schemas[f"{tool.name}.input"])
                self.assertEqual(tool.output_schema["anyOf"],
                                 [self.schemas[f"{tool.name}.output"], self.schemas["error"]])
            found = self.body(await client.call_tool("search_sources", {"query": query}))
            self.assertEqual(found, cli_body)
            Draft202012Validator(self.schemas["search_sources.output"]).validate(found)
            selected = found["results"][0]
            read = self.body(await client.call_tool("read_source", {"source_id": selected["source_id"]}))
            Draft202012Validator(self.schemas["read_source.output"]).validate(read)
            self.assertEqual(read["status"], "current")
            self.assertEqual(read["current_sha256"], selected["content_sha256"])
            self.assertEqual(read["text"][selected["start"]:selected["end"]], selected["excerpt"])
        self.assertIn("fixture_closed_active=False", self.log_text())

    async def test_real_stdio_legacy_protocol(self):
        async with self.client(mode="legacy") as client:
            self.assertEqual(client.protocol_version, "2025-11-25")
            self.assertEqual(len((await client.list_tools()).tools), 2)
            body = self.body(await client.call_tool("search_sources", {"query": "kaynak"}))
            self.assertEqual(body["status"], "ok")

    async def test_real_stdio_argument_errors_do_not_execute_worker(self):
        cases = [
            ("search_sources", {}, "INVALID_QUERY"),
            ("search_sources", {"query": " \t\n"}, "INVALID_QUERY"),
            ("search_sources", {"query": 7}, "INVALID_QUERY"),
            ("search_sources", {"query": "kaynak", "index": "/outside"}, "INVALID_ARGUMENTS"),
            ("read_source", {}, "INVALID_SOURCE_ID"),
            ("read_source", {"source_id": 7}, "INVALID_SOURCE_ID"),
            ("read_source", {"source_id": "A" * 64}, "INVALID_SOURCE_ID"),
            ("read_source", {"source_id": self.source_id, "path": "/outside"}, "INVALID_ARGUMENTS"),
        ]
        async with self.client() as client:
            await client.list_tools()
            for name, arguments, expected in cases:
                with self.subTest(name=name, arguments=arguments):
                    body = self.body(await client.call_tool(name, arguments), error=True)
                    self.assertEqual(body["error"]["code"], expected)

    async def test_unknown_tool_is_protocol_error(self):
        async with self.client() as client:
            with self.assertRaises(MCPError) as raised:
                await client.call_tool("not_a_tool", {})
            self.assertEqual(raised.exception.code, -32602)

    async def test_execution_and_invalid_result_errors_are_structured(self):
        async with self.client() as client:
            for query, expected in [("__model_missing__", "MODEL_NOT_FOUND"),
                                    ("__unexpected__", "INTERNAL_ERROR"),
                                    ("__bad_result__", "INTERNAL_ERROR"),
                                    ("__non_finite__", "INTERNAL_ERROR")]:
                with self.subTest(query=query):
                    body = self.body(await client.call_tool("search_sources", {"query": query}), error=True)
                    self.assertEqual(body["error"]["code"], expected)
                    self.assertNotIn("private fixture", json.dumps(body))
            unknown = self.body(await client.call_tool("read_source", {"source_id": "0" * 64}), error=True)
            self.assertEqual(unknown["error"]["code"], "SOURCE_NOT_FOUND")

    async def test_empty_archive_and_missing_index(self):
        empty_archive = self.base / "empty"
        empty_archive.mkdir()
        empty_index = self.base / "empty-index"
        service.build_index(empty_archive, empty_index, encoder=FixtureEncoder())
        async with self.client(index=empty_index) as client:
            body = self.body(await client.call_tool("search_sources", {"query": "kaynak"}))
            self.assertEqual((body["status"], body["results"]), ("empty_archive", []))
        async with self.client(index=self.base / "absent-index") as client:
            body = self.body(await client.call_tool("search_sources", {"query": "kaynak"}), error=True)
            self.assertEqual(body["error"]["code"], "INDEX_NOT_FOUND")

    async def test_python_and_native_noise_go_to_stderr(self):
        async with self.client() as client:
            body = self.body(await client.call_tool("search_sources", {"query": "__noise__"}))
            self.assertEqual(body["status"], "ok")
        text = self.log_text()
        self.assertIn("fixture Python stdout noise", text)
        self.assertIn("fixture native stdout noise", text)

    async def test_cancelled_call_finishes_thread_work_before_server_cleanup(self):
        async with self.client() as client:
            await client.list_tools()
            with self.assertRaises(MCPError):
                await client.call_tool("search_sources", {"query": "__slow__"}, read_timeout_seconds=0.05)
        text = self.log_text()
        self.assertIn("fixture_started", text)
        self.assertIn("fixture_finished", text)
        self.assertIn("fixture_closed_active=False", text)
        self.assertLess(text.index("fixture_finished"), text.index("fixture_closed_active=False"))

    async def test_real_stdio_read_source_never_imports_model_or_starts_worker(self):
        async with self.client(script=MODEL_FREE_SERVER) as client:
            await client.list_tools()
            for status in ("current", "changed", "missing"):
                with self.subTest(status=status):
                    if status == "changed":
                        self.source.write_bytes("Güncel 🚀\r\n".encode("utf-8"))
                    elif status == "missing":
                        self.source.unlink()
                    body = self.body(await client.call_tool("read_source", {"source_id": self.source_id}))
                    self.assertEqual(body["status"], status)
                    self.assertEqual(body["text"], self.original if status == "current" else
                                     "Güncel 🚀\r\n" if status == "changed" else None)
        diagnostics = [line.split(":", 1)[1] for line in self.log_text().splitlines()
                       if line.startswith("MCP_DIAGNOSTIC:")]
        self.assertEqual(len(diagnostics), 1, self.log_text())
        state = json.loads(diagnostics[0])
        self.assertEqual(state["generation"], 0)
        self.assertFalse(state["alive"])
        self.assertIsNone(state["pid"])
        self.assertTrue(state["closed"])

    async def test_invalid_idle_configuration_rejected_before_worker(self):
        for value in (0, -1, float("nan"), float("inf"), True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    get_server(self.index, idle_timeout=value, worker=FixtureWorker(self.index))


if __name__ == "__main__":
    unittest.main()
