"""Failure evidence must survive protocol errors and interrupted observations."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

import anyio
from mcp.types import CallToolResult, TextContent
from tools.onboarding_smoke import preserve_failure, tracked_call

ROOT = Path(__file__).resolve().parents[1]


class OnboardingEvidenceTests(unittest.TestCase):
    def test_application_error_body_survives_a_failed_success_assertion(self):
        response = CallToolResult(content=[TextContent(type="text", text='{"status":"error"}')],
            structured_content={"status": "error", "error": {"code": "INDEX_BUSY", "message": "Try later"}}, is_error=True)
        class Client:
            async def call_tool(self, name, arguments):
                return response
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "result.json"
            report = {"status": "running", "timings": {}}
            def save():
                target.write_text(json.dumps(report), encoding="utf-8")
            async def scenario():
                with preserve_failure(report, save):
                    result = await tracked_call(Client(), "search_sources", {"query": "Q"}, "search", report, save)
                    assert not result.is_error
            with self.assertRaises(AssertionError):
                anyio.run(scenario)
            stored = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(stored["status"], "failed")
            self.assertEqual(stored["mcp_calls"][0]["status"], "error_response")
            self.assertEqual(stored["mcp_calls"][0]["response"]["structuredContent"]["error"]["code"], "INDEX_BUSY")
            self.assertGreaterEqual(stored["timings"]["search"], 0)

    def test_transport_timeout_keeps_elapsed_and_no_invented_response(self):
        class Client:
            async def call_tool(self, name, arguments):
                raise TimeoutError("Observation ended")
        report = {"status": "running", "timings": {}}
        async def scenario():
            with preserve_failure(report, lambda: None):
                await tracked_call(Client(), "search_sources", {"query": "Q"}, "search", report, lambda: None)
        with self.assertRaises(TimeoutError):
            anyio.run(scenario)
        record = report["mcp_calls"][0]
        self.assertEqual(report["status"], "failed")
        self.assertEqual(record["error"]["type"], "TimeoutError")
        self.assertNotIn("response", record)
        self.assertGreaterEqual(record["elapsed_seconds"], 0)

    def test_preflight_failure_produces_a_failed_json_report(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "preflight.json"
            env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
            env.pop("PYTHONPATH", None)
            env.pop("PYTHONHOME", None)
            done = subprocess.run([sys.executable, "-B", str(ROOT / "tools/onboarding_smoke.py"),
                "--config", str(root / "absent.json"), "--output", str(output)],
                cwd=root, env=env, capture_output=True, encoding="utf-8", timeout=60)
            self.assertNotEqual(done.returncode, 0)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["phase"], "preflight")
            self.assertTrue(report["error"]["type"])


if __name__ == "__main__":
    unittest.main()
