#!/usr/bin/env python3
"""Real installed E03 CLI/MCP delivery check; public demo, no quality experiment."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import anyio
from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import kaynak_arama
from kaynak_arama.evidence import app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Output exists; choose a new path to preserve earlier evidence.")
    assert sys.prefix != sys.base_prefix, "Use the installed virtual environment"
    assert Path(kaynak_arama.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    config = app.load_config(args.config)
    doctor = app.doctor(args.config, verify_models=True)
    assert doctor["status"] == "ready", doctor
    connection = app.agent_config(args.config)["mcpServers"]["kaynak-arama"]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    report = {"scope": "installation and output transport, existing public four-document demo; not quality evaluation",
              "created_utc": datetime.now(timezone.utc).isoformat(), "system": platform.system(),
              "machine": platform.machine(), "python": sys.version, "product_version": kaynak_arama.__version__,
              "installed_package": kaynak_arama.__file__, "python_executable": sys.executable,
              "doctor": doctor}
    with tempfile.TemporaryDirectory(prefix="e03-installed-smoke-") as temporary:
        work = Path(temporary).resolve()
        query = "John Wesley kimdir?"
        command = [sys.executable, "-B", "-m", "kaynak_arama.evidence.app", "--config", str(args.config.resolve()), "--json", "search", query]
        completed = subprocess.run(command, cwd=work, env=env, capture_output=True, encoding="utf-8", timeout=120)
        assert completed.returncode == 0, completed.stderr + completed.stdout
        cli = json.loads(completed.stdout)
        assert cli["status"] == "ok" and len(cli["results"]) == 4
        assert cli["best_answer"] is not None
        for source in cli["results"]:
            raw = Path(source["path"]).read_bytes()
            text = raw.decode("utf-8")
            assert hashlib.sha256(raw).hexdigest() == source["content_sha256"]
            for quote in source["quotes"]:
                assert text[quote["start"]:quote["end"]] == quote["text"]
        best = cli["best_answer"]
        assert Path(best["path"]).read_bytes().decode("utf-8")[best["start"]:best["end"]] == best["text"]
        report["cli"] = cli
        report["all_quotes_literal"] = True

        async def scenario():
            parameters = StdioServerParameters(command=connection["command"], args=connection["args"], env=env, cwd=str(work))
            with (work / "mcp.stderr.txt").open("w", encoding="utf-8") as stderr:
                async with stdio_client(parameters, errlog=stderr) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=120) as client:
                        initialization = await client.initialize()
                        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                        assert set(tools) == {"search_sources", "read_source"}
                        before = await client.call_tool("read_source", {"source_id": best["source_id"]})
                        assert not before.is_error and before.structured_content["status"] == "current"
                        result = await client.call_tool("search_sources", {"query": query})
                        assert not result.is_error
                        body = result.structured_content
                        Draft202012Validator(tools["search_sources"].output_schema).validate(body)
                        assert json.loads(result.content[0].text) == body
                        assert body == cli
                        after = await client.call_tool("read_source", {"source_id": body["best_answer"]["source_id"]})
                        assert after.structured_content == before.structured_content
                        report["mcp"] = {"server": initialization.server_info.model_dump(),
                                         "cli_equal": True, "read_before_and_after_search": True,
                                         "tool_names": sorted(tools)}
        anyio.run(scenario)
        project = work / "agent project"
        project.mkdir()
        skill = app.install_skill(project, args.config)
        assert Path(skill["skill"]).is_file()
        assert app.install_skill(project, args.config)["status"] == "already_installed"
        report["skill_install"] = "passed; project scoped and idempotent"
    report["status"] = "passed"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(args.output), "sources": len(cli["results"]),
                      "best_answer": best["text"], "cli_mcp_equal": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
