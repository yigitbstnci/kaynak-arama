"""Small real-E5 MCP/worker evidence; not final quality/platform acceptance.

The default invocation really waits for WorkerManager's 300-second default.
Use --idle-seconds 3 for a separate short configurable-timeout smoke. Neither
mode simulates time or establishes protection of a long active request; the
independent fixture tests establish that functional case separately.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback
from unittest import mock

import anyio
from jsonschema import Draft202012Validator
from mcp import ClientSession, MCPError, StdioServerParameters
import mcp.client.stdio as sdk_stdio


PROJECT = Path(__file__).resolve().parents[1]
HEAVY = {"numpy", "torch", "transformers", "sentence_transformers", "kaynak_arama.encoder"}
QUERY = "Yerel depolama için hangi veritabanı seçildi?"
FIXTURES = {
    "storage.md": "The storage decision is SQLite. We chose SQLite for local transactions and a persistent index.\r\n",
    "depolama.txt": "🚀 Depolama kararı SQLite oldu. Yerel işlemler ve kalıcı indeks için SQLite seçildi.\r\n",
    "garden.md": "The garden has roses and apple trees. It needs water in summer.\n",
    "weather.txt": "Bugün hava güneşli, yarın yağmur bekleniyor.\n",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def file_sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def source_hashes():
    paths = [p for p in (PROJECT / "src/kaynak_arama").glob("*") if p.is_file()]
    paths += [PROJECT / "pyproject.toml", PROJECT / "requirements-dev.txt", Path(__file__)]
    return {str(p.relative_to(PROJECT)): file_sha256(p) for p in sorted(paths)}


def comparable(left, right, *, score_tolerance=1e-6):
    """All meaningful fields must match; only floats in score get tolerance."""
    left = json.loads(json.dumps(left))
    right = json.loads(json.dumps(right))
    deltas = []
    if "results" in left and "results" in right:
        if len(left["results"]) != len(right["results"]):
            raise AssertionError("Different result counts")
        for a, b in zip(left["results"], right["results"]):
            delta = abs(a.pop("score") - b.pop("score"))
            if not math.isfinite(delta) or delta > score_tolerance:
                raise AssertionError(f"Score delta {delta} exceeds {score_tolerance}")
            deltas.append(delta)
    if left != right:
        raise AssertionError("Meaningful CLI/MCP/worker bodies differ")
    return {"equal": True, "score_absolute_tolerance": score_tolerance,
            "maximum_score_delta": max(deltas, default=0.)}


def process_observation(pid):
    """macOS/POSIX ps RSS is KiB. A missing PID has no resident process."""
    if pid is None:
        return {"pid": None, "exists": False, "rss_kib": None,
                "method": "no worker PID reported"}
    command = ["ps", "-p", str(pid), "-o", "pid=,ppid=,rss=,comm="]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"pid": pid, "exists": None, "rss_kib": None, "method": "ps",
                "command": command, "measurement_error": type(exc).__name__, "message": str(exc)}
    row = {"pid": pid, "exists": bool(result.stdout.strip()), "method": "ps",
           "command": ["ps", "-p", str(pid), "-o", "pid=,ppid=,rss=,comm="],
           "returncode": result.returncode, "stdout": result.stdout.strip(),
           "stderr": result.stderr.strip(), "rss_kib": None}
    if row["exists"]:
        fields = result.stdout.strip().split(maxsplit=3)
        row.update(observed_pid=int(fields[0]), ppid=int(fields[1]), rss_kib=int(fields[2]))
    return row


def sdk_body(result):
    body = result.structured_content
    texts = [part.text for part in result.content if part.type == "text"]
    if body is None or len(texts) != 1 or json.loads(texts[0]) != body:
        raise AssertionError("MCP text and structured bodies must be identical")
    return body


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--idle-seconds", type=float, default=300,
                        help="300 observes the real constructor default; other values are a short configured smoke.")
    args = parser.parse_args(argv)
    if not math.isfinite(args.idle_seconds) or args.idle_seconds <= 0:
        parser.error("--idle-seconds must be finite and positive")
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    model = Path(args.model_dir).resolve()
    use_default = args.idle_seconds == 300
    environment = {**os.environ, "PYTHONPATH": str(PROJECT / "src"),
                   "PYTHONDONTWRITEBYTECODE": "1", "HF_HUB_OFFLINE": "1",
                   "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
    source_start = source_hashes()
    schemas = json.loads((PROJECT / "src/kaynak_arama/tool_schemas.json").read_text())
    model_spec = json.loads((PROJECT / "src/kaynak_arama/model_spec.json").read_text())
    packages = {name: importlib.metadata.version(name) for name in
                ["kaynak-arama", "mcp", "mcp-types", "jsonschema", "numpy", "torch",
                 "transformers", "sentence-transformers", "tokenizers", "safetensors", "huggingface-hub"]}
    report = {"status": "running", "started_at_utc": utc_now(),
              "scope": "Four synthetic sources; real local E5 CPU, SDK stdio and worker lifecycle. Not final K01-K22, clean installation, Windows, agent demo or retrieval-quality acceptance.",
              "idle_mode": "production_default_300_seconds" if use_default else "configured_short_timeout_not_default_evidence",
              "requested_idle_seconds": args.idle_seconds, "source_sha256": source_start,
              "command": [sys.executable, "-B", str(Path(__file__).resolve()), *(argv if argv is not None else sys.argv[1:])],
              "python": platform.python_version(), "executable": sys.executable,
              "platform": platform.platform(), "machine": platform.machine(), "processor": platform.processor(),
              "packages": packages,
              "environment": {key: environment[key] for key in ["PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM"]},
              "model": {"directory": str(model), "revision": model_spec["revision"], "files": []},
              "fixture_sha256": {name: hashlib.sha256(text.encode()).hexdigest() for name, text in FIXTURES.items()},
              "checks": [], "operations": [], "worker_observations": []}
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT,
                              capture_output=True, text=True, timeout=10)
    report["git_base_commit"] = revision.stdout.strip() if revision.returncode == 0 else None
    report["source_manifest_sha256"] = hashlib.sha256(json.dumps(source_start, sort_keys=True).encode()).hexdigest()
    report["packages_sha256"] = hashlib.sha256(json.dumps(packages, sort_keys=True).encode()).hexdigest()
    substitutions = [(model.resolve(), "<MODEL_DIR>"), (Path(args.model_dir).absolute(), "<MODEL_DIR>"),
                     (PROJECT.resolve(), "<PROJECT>"), (PROJECT, "<PROJECT>")]

    def portable(value):
        if isinstance(value, dict):
            return {key: portable(item) for key, item in value.items()}
        if isinstance(value, list):
            return [portable(item) for item in value]
        if isinstance(value, str):
            for path, label in substitutions:
                value = value.replace(str(path), label)
        return value

    environment_identity = {key: report[key] for key in ["python", "executable", "platform", "machine", "packages", "environment"]}
    report["environment_sha256"] = hashlib.sha256(json.dumps(portable(environment_identity), sort_keys=True).encode()).hexdigest()

    def save():
        output.write_text(json.dumps(portable(report), ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    def check(name, condition, detail=None):
        report["checks"].append({"name": name, "passed": bool(condition), "at_utc": utc_now(), "detail": detail})
        save()
        if not condition:
            raise AssertionError(name)

    def cli(*arguments, expected_exit=0):
        command = [sys.executable, "-B", "-m", "kaynak_arama", *arguments]
        started = time.perf_counter()
        completed = subprocess.run(command, env=environment, cwd=PROJECT,
            capture_output=True, text=True, timeout=240)
        operation = {"transport": "CLI", "command": command, "finished_at_utc": utc_now(),
                     "elapsed_seconds": time.perf_counter() - started,
                     "exit_code": completed.returncode, "stderr": completed.stderr,
                     "stdout": completed.stdout}
        report["operations"].append(operation)
        body = json.loads(completed.stdout)
        operation["body"] = body
        check(f"CLI {arguments[0]} exit", completed.returncode == expected_exit)
        return body

    save()
    try:
        preflight = process_observation(os.getpid())
        report["process_measurement_preflight"] = preflight
        check("ps process observation available", preflight["exists"] is True and preflight["rss_kib"] is not None,
              "The sandbox may block ps. Run this read-only harness with ps access; a missing measurement is not a pass.")
        # Read and hash actual pinned local artifacts; never download or mutate them.
        for item in model_spec["files"]:
            path = model / item["repository_path"]
            actual = file_sha256(path)
            report["model"]["files"].append({"path": item["repository_path"],
                "bytes": path.stat().st_size, "sha256": actual})
            check(f"model artifact {item['repository_path']}", actual == item["sha256"])
        report["model"]["manifest_sha256"] = hashlib.sha256(json.dumps(report["model"]["files"], sort_keys=True).encode()).hexdigest()

        with tempfile.TemporaryDirectory(prefix="kaynak-mcp-real-") as temporary:
            archive = Path(temporary) / "archive"
            index = Path(temporary) / "index"
            archive.mkdir()
            substitutions.extend([(archive.resolve(), "<SMOKE_ARCHIVE>"), (archive, "<SMOKE_ARCHIVE>"),
                                  (index.resolve(), "<SMOKE_INDEX>"), (index, "<SMOKE_INDEX>")])
            for name, text in FIXTURES.items():
                (archive / name).write_bytes(text.encode("utf-8"))
            built = cli("index", "--root", str(archive), "--index", str(index), "--model-dir", str(model))
            check("four indexed documents", built["documents"] == 4)
            cli_search = cli("search", "--index", str(index), "--query", QUERY, "--model-dir", str(model))
            Draft202012Validator(schemas["search_sources.output"]).validate(cli_search)
            check("four distinct real-model results", len(cli_search["results"]) == 4 and
                  len({row["source_id"] for row in cli_search["results"]}) == 4)
            check("storage source ranks first", cli_search["results"][0]["relative_path"] in {"storage.md", "depolama.txt"})
            selected = cli_search["results"][0]
            cli_read = cli("read-source", "--index", str(index), "--source-id", selected["source_id"])
            for row in cli_search["results"]:
                raw = Path(row["path"]).read_bytes()
                text = raw.decode("utf-8")
                check(f"source evidence {row['relative_path']}",
                      hashlib.sha256(raw).hexdigest() == row["content_sha256"] and
                      row["source_id"] == hashlib.sha256(row["relative_path"].encode("utf-8")).hexdigest() and
                      text[row["start"]:row["end"]] == row["excerpt"] and
                      all(text[match["start"]:match["end"]] == match["text"] for match in row["exact_matches"]))

            # The probe is a new interpreter: it cannot inherit the encoder used
            # while indexing, and imports the actual production adapter.
            probe_code = """
import json, sys
from kaynak_arama import mcp_server, service
from kaynak_arama.worker import WorkerManager
manager = WorkerManager(sys.argv[1])
body = service.read_source(sys.argv[1], sys.argv[2])
print(json.dumps({'body': body, 'stats': manager.stats(),
 'heavy_imports': sorted(set(sys.modules) & {'numpy', 'torch', 'transformers',
 'sentence_transformers', 'kaynak_arama.encoder'})}))
manager.close()
"""
            command = [sys.executable, "-B", "-c", probe_code, str(index), selected["source_id"]]
            completed = subprocess.run(command, env=environment, cwd=PROJECT,
                                       capture_output=True, text=True, timeout=30)
            probe = json.loads(completed.stdout)
            report["fresh_parent_probe"] = {"command": command, "exit_code": completed.returncode,
                                             "stderr": completed.stderr, **probe}
            check("fresh parent read is model-free", completed.returncode == 0 and not probe["heavy_imports"] and
                  probe["stats"]["pid"] is None and probe["stats"]["generation"] == 0,
                  comparable(probe["body"], cli_read))

            # Observe the actual SDK parser's complete inbound stdout lines.
            # The pinned SDK's private parser is patched only in this harness,
            # never in the product, to retain raw JSON-RPC evidence.
            wire = []
            report["mcp_server_stdout_jsonrpc"] = wire
            original_parse = sdk_stdio._parse_line
            def observe_line(line):
                value = json.loads(line)
                if value.get("jsonrpc") != "2.0":
                    raise AssertionError("Non-protocol data on MCP stdout")
                wire.append({"at_utc": utc_now(), "line": line, "parsed": value})
                return original_parse(line)

            async def mcp_scenario():
                command = ["-B", "-m", "kaynak_arama.mcp_server", "--index", str(index), "--model-dir", str(model)]
                if not use_default:
                    command += ["--idle-timeout-seconds", str(args.idle_seconds)]
                report["mcp_server_command"] = [sys.executable, *command]
                parameters = StdioServerParameters(command=sys.executable, args=command,
                    cwd=str(PROJECT), env=environment)
                stderr_file = Path(temporary) / "mcp-stderr.txt"
                try:
                    with stderr_file.open("w") as errlog:
                        async with sdk_stdio.stdio_client(parameters, errlog=errlog) as (read, write):
                            async with ClientSession(read, write, read_timeout_seconds=240) as client:
                                initialized = await client.initialize()
                                report["mcp_initialize"] = initialized.model_dump(mode="json", by_alias=True)
                                tools = (await client.list_tools()).tools
                                report["mcp_tools"] = [tool.model_dump(mode="json", by_alias=True) for tool in tools]
                                check("real SDK tool discovery", {tool.name for tool in tools} == {"search_sources", "read_source"})
                                for tool in tools:
                                    Draft202012Validator.check_schema(tool.input_schema)
                                    Draft202012Validator.check_schema(tool.output_schema)
                                    check(f"canonical schemas {tool.name}", tool.input_schema == schemas[f"{tool.name}.input"] and
                                          tool.output_schema["anyOf"] == [schemas[f"{tool.name}.output"], schemas["error"]])

                                async def call(name, arguments, expected_error=None):
                                    started = time.perf_counter()
                                    result = await client.call_tool(name, arguments)
                                    body = sdk_body(result)
                                    report["operations"].append({"transport": "MCP", "tool": name,
                                        "arguments": arguments, "finished_at_utc": utc_now(),
                                        "elapsed_seconds": time.perf_counter() - started,
                                        "isError": result.is_error, "body": body})
                                    Draft202012Validator(schemas["error" if expected_error else f"{name}.output"]).validate(body)
                                    check(f"MCP {name} result", result.is_error == (expected_error is not None) and
                                          (not expected_error or body["error"]["code"] == expected_error))
                                    return body

                                # read precedes the first search in this new session.
                                initial_read = await call("read_source", {"source_id": selected["source_id"]})
                                check("CLI/MCP initial read", True, comparable(initial_read, cli_read))
                                for invalid in ({}, {"query": "  "}, {"query": 7}):
                                    await call("search_sources", invalid, "INVALID_QUERY")
                                await call("search_sources", {"query": "x", "extra": True}, "INVALID_ARGUMENTS")
                                await call("read_source", {"source_id": "../outside.txt"}, "INVALID_SOURCE_ID")
                                await call("read_source", {"source_id": "0" * 64}, "SOURCE_NOT_FOUND")
                                try:
                                    await client.call_tool("unknown_tool", {})
                                except MCPError as exc:
                                    check("unknown tool is a protocol error", exc.code == -32602,
                                          {"code": exc.code, "message": str(exc)})
                                else:
                                    check("unknown tool is a protocol error", False)
                                found = await call("search_sources", {"query": QUERY})
                                check("CLI/MCP real-model search", True, comparable(found, cli_search))
                                read_back = await call("read_source", {"source_id": found["results"][0]["source_id"]})
                                check("MCP search to source read", True, comparable(read_back, cli_read))
                                warm = await call("search_sources", {"query": QUERY})
                                check("MCP warm result stability", True, comparable(warm, found))
                                # Change and delete a different source without an update.
                                garden_id = hashlib.sha256(b"garden.md").hexdigest()
                                (archive / "garden.md").write_bytes(b"The garden changed.\r\n")
                                changed = await call("read_source", {"source_id": garden_id})
                                check("MCP changed current text", changed["status"] == "changed" and
                                      changed["text"] == "The garden changed.\r\n" and changed["current_sha256"] != changed["indexed_sha256"])
                                check("CLI/MCP changed read", True, comparable(changed,
                                      cli("read-source", "--index", str(index), "--source-id", garden_id)))
                                (archive / "garden.md").unlink()
                                missing = await call("read_source", {"source_id": garden_id})
                                check("MCP missing source", missing["status"] == "missing" and missing["text"] is None and missing["current_sha256"] is None)
                                check("CLI/MCP missing read", True, comparable(missing,
                                      cli("read-source", "--index", str(index), "--source-id", garden_id)))
                                # Restore exact bytes for the next real worker comparison.
                                (archive / "garden.md").write_bytes(FIXTURES["garden.md"].encode())
                finally:
                    report["mcp_stderr"] = stderr_file.read_text() if stderr_file.exists() else ""

            with mock.patch.object(sdk_stdio, "_parse_line", observe_line):
                anyio.run(mcp_scenario)
            check("MCP stdout contains only observed JSON-RPC", len(wire) >= 15)

            # Measure an independent real E5 worker directly; this is distinct
            # from the adapter round-trip and from the labelled fixture tests.
            from kaynak_arama.worker import WorkerManager
            from kaynak_arama.service import read_source
            manager = WorkerManager(index, model_dir=str(model)) if use_default else WorkerManager(
                index, model_dir=str(model), idle_timeout=args.idle_seconds)
            report["real_worker_parent_pid"] = os.getpid()
            def observe(label):
                state = manager.stats()
                row = {"label": label, "at_utc": utc_now(), "monotonic": time.monotonic(),
                       "stats": state, "parent": process_observation(os.getpid()),
                       "child": process_observation(state["pid"]),
                       "parent_heavy_imports": sorted(HEAVY.intersection(sys.modules))}
                report["worker_observations"].append(row)
                save()
                return row
            try:
                initial = observe("before first search")
                check("real worker lazy construction", initial["stats"]["pid"] is None and
                      not initial["parent_heavy_imports"] and initial["stats"]["idle_timeout"] == args.idle_seconds)
                started = time.perf_counter()
                cold = manager.search(QUERY)
                report["real_worker_cold_seconds"] = time.perf_counter() - started
                cold_state = observe("after cold search")
                check("CLI/real worker search", True, comparable(cold, cli_search))
                started = time.perf_counter()
                warm = manager.search(QUERY)
                report["real_worker_warm_seconds"] = time.perf_counter() - started
                warm_state = observe("after warm search")
                check("real worker reuses PID", cold_state["stats"]["pid"] == warm_state["stats"]["pid"] and
                      warm_state["stats"]["generation"] == 1, comparable(cold, warm))
                check("real worker resident memory measured", warm_state["child"]["exists"] and
                      warm_state["child"]["rss_kib"] > 0)
                old_pid = warm_state["stats"]["pid"]
                last_completion = warm_state["stats"]["last_completion"]
                idle_started = utc_now()
                # A read in the idle window must neither create nor refresh the
                # worker. No fake clock or test-only production seam is used.
                read_source(index, selected["source_id"])
                after_read = manager.stats()
                check("source read leaves worker clock unchanged", after_read["last_completion"] == last_completion and
                      after_read["generation"] == 1)
                deadline = time.monotonic() + args.idle_seconds + 15
                next_sample = time.monotonic() + min(30, args.idle_seconds / 2)
                while manager.stats()["alive"]:
                    if time.monotonic() > deadline:
                        raise AssertionError("Worker did not exit within timeout plus shutdown allowance")
                    if time.monotonic() >= next_sample:
                        observe("idle observation")
                        next_sample = time.monotonic() + min(30, args.idle_seconds / 2)
                    time.sleep(min(.25, args.idle_seconds / 10))
                retired = observe("after idle retirement")
                old_process = process_observation(old_pid)
                elapsed = retired["monotonic"] - last_completion
                report["real_idle_wait"] = {"started_at_utc": idle_started, "ended_at_utc": utc_now(),
                    "since_last_completion_seconds": elapsed, "old_pid_after_exit": old_process,
                    "default_constructor_used": use_default, "clock_simulated": False}
                check("real idle retirement and RAM release", elapsed >= args.idle_seconds and
                      retired["stats"]["pid"] is None and old_process["exists"] is False and
                      not retired["parent_heavy_imports"],
                      "Old child PID absent in ps; no claim about whole-machine RAM accounting.")
                read_source(index, selected["source_id"])
                check("read after idle does not revive model", manager.stats()["pid"] is None and
                      manager.stats()["generation"] == 1)
                reloaded = manager.search(QUERY)
                reload_state = observe("after reload search")
                check("real worker reloads after idle", reload_state["stats"]["pid"] != old_pid and
                      reload_state["stats"]["generation"] == 2 and reload_state["stats"]["alive"],
                      comparable(reloaded, cold))
                check("real parent remained model-free", not reload_state["parent_heavy_imports"])
            finally:
                manager.close()
                observe("after explicit close")

        report["source_sha256_after"] = source_hashes()
        check("source freeze preserved during run", report["source_sha256_after"] == source_start)
        report["status"] = "passed"
        report["default_300_seconds_verified"] = use_default
        report["active_request_fixture_evidence_required_separately"] = True
    except BaseException as exc:
        report["status"] = "failed"
        report["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        raise
    finally:
        report["finished_at_utc"] = utc_now()
        save()
        print(json.dumps({"status": report["status"], "output": str(output),
                          "idle_mode": report["idle_mode"], "checks": len(report["checks"])}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
