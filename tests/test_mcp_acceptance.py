"""Independent K11-K14 functional evidence with a labelled non-E5 encoder.

These tests exercise the real installed MCP SDK over subprocess stdio. They do
not establish E5 quality, the real 300-second wait, Windows support, a clean
installation, an agent demo, or completion of the full acceptance matrix.
"""
from __future__ import annotations

from functools import partial
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import anyio
from jsonschema import Draft202012Validator
from mcp import ClientSession, MCPError, StdioServerParameters
import mcp.client.stdio as sdk_stdio

from kaynak_arama.service import build_index
from kaynak_arama.worker import WorkerManager


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = json.loads((ROOT / "src/kaynak_arama/tool_schemas.json").read_text())
HEAVY = {"numpy", "torch", "transformers", "sentence_transformers", "kaynak_arama.encoder"}


class AcceptanceEncoder:
    """Deterministic functional fixture, explicitly NOT an E5 model."""

    spec = {"repo": "test/mcp-acceptance-not-e5", "revision": "fixture-v1",
            "backend": "fixture", "dimension": 4}

    def __init__(self, marker=None):
        self.marker = marker

    def encode(self, texts, role="document"):
        import numpy as np
        texts = list(texts)
        if role == "query" and "__slow__" in texts[0]:
            if self.marker:
                Path(self.marker).write_text(str(os.getpid()))
            time.sleep(1.0)
        return np.asarray([[1., 0., 0., 0.] if role == "query" or "SQLite" in text
                           else [0., 1., 0., 0.] for text in texts], dtype=np.float32)


# This is a test-only launcher, not a product environment variable or API.
# Its audit observes the real manager around the real service read operation.
FIXTURE_SERVER = r"""
import json, sys
from pathlib import Path
import anyio
from test_mcp_acceptance import AcceptanceEncoder, HEAVY
from kaynak_arama import mcp_server, service
from kaynak_arama.worker import WorkerManager
index, audit = sys.argv[1:3]
manager = WorkerManager(index, idle_timeout=.2, encoder_factory=AcceptanceEncoder)
original = service.read_source
def record(event):
    row = {'event': event, 'stats': manager.stats(),
           'heavy_imports': sorted(HEAVY.intersection(sys.modules))}
    with Path(audit).open('a') as stream:
        stream.write(json.dumps(row) + '\n')
def observed_read(*args):
    try:
        return original(*args)
    finally:
        record('read')
service.read_source = observed_read
async def run():
    try:
        await mcp_server.serve(index, worker=manager)
    finally:
        record('shutdown')
anyio.run(run)
"""


def child_environment():
    return {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false",
            "PYTHONPATH": os.pathsep.join([str(ROOT / "src"), str(ROOT / "tests")])}


def result_body(result):
    body = result.structured_content
    if body is None:
        raise AssertionError("MCP result omitted structured content")
    text = [part.text for part in result.content if part.type == "text"]
    if len(text) != 1 or json.loads(text[0]) != body:
        raise AssertionError("Text and structured MCP bodies differ")
    return body


def wait_until(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError("Timed out waiting for observable worker state")
        time.sleep(.02)


class McpAcceptanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="mcp-acceptance-")
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.archive = self.base / "archive"
        self.archive.mkdir()
        self.index = self.base / "index"
        self.text = "🚀 Karar\r\nYerel depolama için SQLite seçildi.\r\n"
        (self.archive / "karar.md").write_bytes(self.text.encode())
        (self.archive / "garden.txt").write_text("Roses grow in the garden.\n")
        build_index(self.archive, self.index, encoder=AcceptanceEncoder())
        self.source_id = hashlib.sha256(b"karar.md").hexdigest()

    def cli(self, *arguments):
        code = """
import sys
from kaynak_arama import cli, service
from test_mcp_acceptance import AcceptanceEncoder
service._encoder = lambda model_dir, encoder: encoder or AcceptanceEncoder()
raise SystemExit(cli.main(sys.argv[1:]))
"""
        completed = subprocess.run([sys.executable, "-B", "-c", code, *arguments],
                                   env=child_environment(), capture_output=True,
                                   encoding="utf-8", timeout=30)
        return completed.returncode, json.loads(completed.stdout)

    def test_real_sdk_stdio_schemas_search_read_errors_and_cli_equivalence(self):
        audit = self.base / "audit.jsonl"
        stderr_path = self.base / "stderr.txt"
        wire = []
        original_parse = sdk_stdio._parse_line

        def observe_line(line):
            parsed = json.loads(line)  # Any non-protocol stdout fails the test.
            self.assertEqual(parsed["jsonrpc"], "2.0")
            wire.append(parsed)
            return original_parse(line)

        async def scenario():
            params = StdioServerParameters(command=sys.executable,
                args=["-B", "-c", FIXTURE_SERVER, str(self.index), str(audit)],
                env=child_environment(), cwd=str(ROOT))
            with stderr_path.open("w") as stderr:
                async with sdk_stdio.stdio_client(params, errlog=stderr) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=20) as client:
                        initialized = await client.initialize()
                        self.assertEqual(initialized.server_info.name, "kaynak-arama")
                        self.assertTrue(initialized.protocol_version)
                        tools = (await client.list_tools()).tools
                        self.assertEqual({tool.name for tool in tools}, {"search_sources", "read_source"})
                        for tool in tools:
                            self.assertEqual(tool.input_schema, SCHEMAS[f"{tool.name}.input"])
                            self.assertEqual(tool.output_schema["anyOf"],
                                [SCHEMAS[f"{tool.name}.output"], SCHEMAS["error"]])
                            Draft202012Validator.check_schema(tool.output_schema)

                        async def call(name, arguments, *, error=None):
                            result = await client.call_tool(name, arguments)
                            body = result_body(result)
                            self.assertEqual(result.is_error, error is not None)
                            Draft202012Validator(SCHEMAS["error" if error else f"{name}.output"]).validate(body)
                            if error:
                                self.assertEqual(body["error"]["code"], error)
                            return body

                        # The first real tool operation reads while no worker exists.
                        current = await call("read_source", {"source_id": self.source_id})
                        self.assertEqual(current["text"], self.text)
                        self.assertEqual(current["status"], "current")
                        code, cli_read = self.cli("read-source", "--index", str(self.index),
                                                  "--source-id", self.source_id)
                        self.assertEqual((code, cli_read), (0, current))

                        for arguments in ({"query": "  "}, {"query": 2}, {}):
                            await call("search_sources", arguments, error="INVALID_QUERY")
                        await call("search_sources", {"query": "q", "extra": True}, error="INVALID_ARGUMENTS")
                        await call("read_source", {"source_id": "../outside.txt"}, error="INVALID_SOURCE_ID")
                        await call("read_source", {"source_id": "0" * 64}, error="SOURCE_NOT_FOUND")
                        with self.assertRaises(MCPError) as unknown:
                            await client.call_tool("unknown_tool", {})
                        self.assertEqual(unknown.exception.code, -32602)

                        query = "SQLite depolama"
                        found = await call("search_sources", {"query": query})
                        code, cli_search = self.cli("search", "--index", str(self.index), "--query", query)
                        self.assertEqual((code, cli_search), (0, found))
                        self.assertEqual(found["results"][0]["source_id"], self.source_id)
                        self.assertEqual(len({row["source_id"] for row in found["results"]}), 2)
                        source = await call("read_source", {"source_id": found["results"][0]["source_id"]})
                        self.assertEqual(source, current)
                        row = found["results"][0]
                        self.assertEqual(source["text"][row["start"]:row["end"]], row["excerpt"])
                        self.assertEqual(source["current_sha256"], row["content_sha256"])

                        # Keep the actual stdio connection open past worker
                        # retirement, read without reviving it, then search again.
                        await anyio.sleep(.4)
                        self.assertEqual(await call("read_source", {"source_id": self.source_id}), current)
                        self.assertEqual(await call("search_sources", {"query": query}), found)

                        (self.archive / "karar.md").write_bytes("Yeni karar: PostgreSQL.\r\n".encode())
                        changed = await call("read_source", {"source_id": self.source_id})
                        self.assertEqual(changed["status"], "changed")
                        self.assertNotEqual(changed["indexed_sha256"], changed["current_sha256"])
                        self.assertEqual(self.cli("read-source", "--index", str(self.index),
                                                "--source-id", self.source_id), (0, changed))
                        (self.archive / "karar.md").unlink()
                        missing = await call("read_source", {"source_id": self.source_id})
                        self.assertEqual(missing["status"], "missing")
                        self.assertIsNone(missing["text"])
                        self.assertIsNone(missing["current_sha256"])
                        self.assertEqual(self.cli("read-source", "--index", str(self.index),
                                                "--source-id", self.source_id), (0, missing))
                        cli_error = self.cli("search", "--index", str(self.index), "--query", " ")
                        self.assertEqual(cli_error[0], 2)
                        self.assertEqual(cli_error[1]["error"]["code"], "INVALID_QUERY")

        with mock.patch.object(sdk_stdio, "_parse_line", observe_line):
            anyio.run(scenario)
        evidence = [json.loads(line) for line in audit.read_text().splitlines()]
        self.assertEqual(evidence[0]["stats"]["generation"], 0)
        self.assertIsNone(evidence[0]["stats"]["pid"])
        self.assertTrue(all(not row["heavy_imports"] for row in evidence))
        self.assertTrue(any(row["stats"]["generation"] == 1 and
                            row["stats"]["pid"] is None for row in evidence))
        self.assertEqual(evidence[-1]["stats"]["generation"], 2)
        self.assertEqual(evidence[-1]["event"], "shutdown")
        self.assertTrue(evidence[-1]["stats"]["closed"])
        self.assertFalse(evidence[-1]["stats"]["alive"])
        self.assertGreater(len(wire), 10)

    def test_worker_reuse_active_lease_idle_exit_and_reload(self):
        marker = self.base / "active-marker"
        manager = WorkerManager(self.index, idle_timeout=.2,
            encoder_factory=partial(AcceptanceEncoder, marker=str(marker)))
        self.addCleanup(manager.close)
        self.assertEqual(manager.stats()["generation"], 0)
        first = manager.search("SQLite")
        cold = manager.stats()
        self.assertTrue(cold["alive"])
        self.assertEqual(manager.search("SQLite"), first)
        self.assertEqual(manager.stats()["pid"], cold["pid"])
        self.assertEqual(manager.stats()["generation"], 1)
        outputs, errors = [], []
        def slow_search():
            try:
                outputs.append(manager.search("__slow__ SQLite"))
            except Exception as exc:
                errors.append(exc)
        thread = threading.Thread(target=slow_search)
        thread.start()
        self.addCleanup(lambda: thread.join(timeout=5))
        wait_until(marker.exists)
        time.sleep(.35)  # Exceeds idle timeout while encode is demonstrably active.
        during = manager.stats()
        self.assertTrue(during["active"])
        self.assertTrue(during["alive"])
        self.assertEqual(during["pid"], cold["pid"])
        thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertFalse(errors)
        self.assertEqual(len(outputs), 1)
        completed = manager.stats()
        self.assertGreater(completed["last_completion"], cold["last_completion"])
        wait_until(lambda: not manager.stats()["alive"])
        idle = manager.stats()
        self.assertIsNone(idle["pid"])
        self.assertGreaterEqual(time.monotonic() - completed["last_completion"], .2)
        self.assertEqual(manager.search("SQLite"), first)
        restarted = manager.stats()
        self.assertNotEqual(restarted["pid"], cold["pid"])
        self.assertEqual(restarted["generation"], 2)

    def test_fresh_parent_imports_and_read_never_load_heavy_modules(self):
        code = """
import json, sys
from kaynak_arama import mcp_server, service
from kaynak_arama.worker import WorkerManager
manager = WorkerManager(sys.argv[1])
body = service.read_source(sys.argv[1], sys.argv[2])
print(json.dumps({'status': body['status'], 'stats': manager.stats(),
 'imports': sorted(set(sys.modules) & {'numpy','torch','transformers',
 'sentence_transformers','kaynak_arama.encoder'})}))
manager.close()
"""
        completed = subprocess.run([sys.executable, "-B", "-c", code, str(self.index), self.source_id],
            env=child_environment(), capture_output=True, text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        evidence = json.loads(completed.stdout)
        self.assertEqual(evidence["status"], "current")
        self.assertEqual(evidence["imports"], [])
        self.assertEqual(evidence["stats"]["generation"], 0)
        self.assertIsNone(evidence["stats"]["pid"])
        self.assertEqual(evidence["stats"]["idle_timeout"], 300)


if __name__ == "__main__":
    unittest.main()
