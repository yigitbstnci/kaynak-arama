#!/usr/bin/env python3
"""Real installed E03 CLI/MCP delivery check; public demo, no quality experiment."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time


@contextmanager
def preserve_failure(report, save):
    try:
        yield
    except Exception as error:
        report.update(status="failed", error={"type": type(error).__name__, "message": str(error)})
        save()
        raise


async def tracked_call(client, name, arguments, label, report, save):
    record = {"tool": name, "arguments": arguments, "status": "running"}
    report.setdefault("mcp_calls", []).append(record)
    save()
    started = time.perf_counter()
    try:
        result = await client.call_tool(name, arguments)
        record.update(status="error_response" if result.is_error else "received",
                      response=result.model_dump(mode="json", by_alias=True))
        return result
    except Exception as error:
        record.update(status="failed", error={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        elapsed = time.perf_counter() - started
        record["elapsed_seconds"] = elapsed
        report["timings"][label] = elapsed
        save()


def text_output(value):
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=120,
                        help="Gözlem sınırı; model gecikmesi için kabul hedefi değildir.")
    parser.add_argument("--check-preserve", action="store_true",
                        help="Preserve çeviri kuruluysa preserve-search CLI/MCP eşitliğini de doğrula.")
    args = parser.parse_args()
    if args.timeout_seconds <= 0:
        raise ValueError("Timeout must be positive")
    if args.output.exists():
        raise ValueError("Output exists; choose a new path to preserve earlier evidence.")
    report = {"scope": "installation and output transport, unified public demo; not quality evaluation",
              "created_utc": datetime.now(timezone.utc).isoformat(), "system": platform.system(),
              "machine": platform.machine(), "python": sys.version, "product_version": None,
              "installed_package": None, "python_executable": sys.executable,
              "status": "running", "phase": "preflight", "timings": {},
              "observation_timeout_seconds": args.timeout_seconds}

    def save():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    save()
    with preserve_failure(report, save):
        started = time.perf_counter()
        import anyio
        from jsonschema import Draft202012Validator
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        import kaynak_arama
        from kaynak_arama.evidence import app
        report.update(product_version=kaynak_arama.__version__, installed_package=kaynak_arama.__file__)
        assert sys.prefix != sys.base_prefix, "Use the installed virtual environment"
        assert Path(kaynak_arama.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
        app.load_config(args.config)
        report["doctor"] = app.doctor(args.config, verify_models=True)
        assert report["doctor"]["status"] == "ready", report["doctor"]
        connection = app.agent_config(args.config)["mcpServers"]["kaynak-arama"]
        report["timings"]["preflight_seconds"] = time.perf_counter() - started
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "TOKENIZERS_PARALLELISM": "false"}
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    report["phase"] = "cli"
    save()
    with preserve_failure(report, save), tempfile.TemporaryDirectory(prefix="e03-installed-smoke-") as temporary:
        work = Path(temporary).resolve()
        query = "Atlas projesi 2025'te hangi veritabanını seçti?"
        command = [sys.executable, "-B", "-m", "kaynak_arama.evidence.app", "--config", str(args.config.resolve()),
                   "--diagnostics", "--json", "search", query]
        started = time.perf_counter()
        try:
            completed = subprocess.run(command, cwd=work, env=env, capture_output=True,
                                       encoding="utf-8", timeout=args.timeout_seconds)
        except subprocess.TimeoutExpired as error:
            report.update(cli_stdout=text_output(error.stdout), cli_diagnostics=text_output(error.stderr))
            raise
        finally:
            report["timings"]["cli_process_seconds"] = time.perf_counter() - started
            save()
        report.update(cli_returncode=completed.returncode, cli_stdout=completed.stdout, cli_diagnostics=completed.stderr)
        assert completed.returncode == 0, completed.stderr + completed.stdout
        cli = json.loads(completed.stdout)
        report["cli"] = cli
        assert cli["status"] == "ok" and len(cli["results"]) == 5
        assert cli["best_answer"] is not None
        for source in cli["results"]:
            raw = Path(source["path"]).read_bytes()
            text = raw.decode("utf-8")
            assert hashlib.sha256(raw).hexdigest() == source["content_sha256"]
            for quote in source["quotes"]:
                assert text[quote["start"]:quote["end"]] == quote["text"]
        best = cli["best_answer"]
        assert Path(best["path"]).read_bytes().decode("utf-8")[best["start"]:best["end"]] == best["text"]
        preserve_cli = None
        preserve_query = "Atlas 2.0 ne zaman yayınlandı?"
        policy_query = "Atlas uygulaması çevrimdışı erişimde telemetri gönderiyor mu?"
        if args.check_preserve:
            preserve_cmd = [sys.executable, "-B", "-m", "kaynak_arama.evidence.app", "--config", str(args.config.resolve()),
                            "--diagnostics", "--json", "preserve-search", preserve_query, "--language", "auto"]
            started = time.perf_counter()
            preserve_done = subprocess.run(preserve_cmd, cwd=work, env=env, capture_output=True,
                                           encoding="utf-8", timeout=args.timeout_seconds)
            report["timings"]["cli_preserve_seconds"] = time.perf_counter() - started
            assert preserve_done.returncode == 0, preserve_done.stderr + preserve_done.stdout
            preserve_cli = json.loads(preserve_done.stdout)
            assert preserve_cli["status"] == "ok" and preserve_cli["language"] == "tr"
            report["preserve_cli"] = preserve_cli
            assert preserve_cli["search_count"] == 2 and "english" in preserve_cli["searches"]
            pbest = preserve_cli["best_answer"]
            assert pbest and pbest["relative_path"] == "en-release-schedule.md"
            assert "March 2026" in pbest["text"] and pbest["route"] == "english"
            assert Path(pbest["path"]).read_bytes().decode("utf-8")[pbest["start"]:pbest["end"]] == pbest["text"]
            # The policy is evidence, even when no short answer clears the QA threshold.
            policy_cmd = [*preserve_cmd[:-3], policy_query, "--language", "auto"]
            policy_done = subprocess.run(policy_cmd, cwd=work, env=env, capture_output=True,
                                         encoding="utf-8", timeout=args.timeout_seconds)
            assert policy_done.returncode == 0, policy_done.stderr + policy_done.stdout
            policy = json.loads(policy_done.stdout)
            report["policy_cli"] = policy
            assert policy["status"] == "ok" and policy["language"] == "tr"
            original = policy["searches"]["original"]
            assert policy["original_rejected"] == (original["best_answer"] is None)
            first = original["results"][0]
            assert first["relative_path"] == "en-offline-access-policy.md"
            raw = Path(first["path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == first["content_sha256"]
            text = raw.decode("utf-8")
            clause = "does **not** send telemetry"
            assert any(clause in q["text"] and text[q["start"]:q["end"]] == q["text"]
                       for q in first["quotes"])
            if policy["original_rejected"]:
                assert policy["best_answer"] is None
                assert policy["search_count"] == 1 and set(policy["searches"]) == {"original"}
            else:
                answer = policy["best_answer"]
                assert answer["relative_path"] == first["relative_path"]
                assert clause in answer["text"] == text[answer["start"]:answer["end"]]
        report.update(all_quotes_literal=True, phase="mcp")
        save()

        async def scenario():
            server_args = [*connection["args"][:-1], "--diagnostics", connection["args"][-1]]
            parameters = StdioServerParameters(command=connection["command"], args=server_args, env=env, cwd=str(work))
            with (work / "mcp.stderr.txt").open("w", encoding="utf-8") as stderr:
                async with stdio_client(parameters, errlog=stderr) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=args.timeout_seconds) as client:
                        initialization = await client.initialize()
                        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                        assert set(tools) == {"preserve_search", "search_sources", "read_source", "start_search", "continue_search", "finish_search", "get_search_session", "list_search_sessions"}
                        before = await tracked_call(client, "read_source", {"source_id": best["source_id"]},
                                                    "mcp_read_before_seconds", report, save)
                        assert not before.is_error and before.structured_content["status"] == "current"
                        result = await tracked_call(client, "search_sources", {"query": query},
                                                    "mcp_first_search_seconds", report, save)
                        assert not result.is_error
                        body = result.structured_content
                        Draft202012Validator(tools["search_sources"].output_schema).validate(body)
                        assert json.loads(result.content[0].text) == body
                        assert body == cli
                        warm = await tracked_call(client, "search_sources", {"query": query},
                                                  "mcp_warm_search_seconds", report, save)
                        assert not warm.is_error and warm.structured_content == body
                        after = await tracked_call(client, "read_source", {"source_id": best["source_id"]},
                                                   "mcp_read_after_seconds", report, save)
                        assert after.structured_content == before.structured_content
                        sufficient = await tracked_call(client, "start_search", {"query": query}, "mcp_sufficient_start_seconds", report, save)
                        assert not sufficient.is_error
                        first = sufficient.structured_content
                        finished = await tracked_call(client, "finish_search", {"session_id": first["session"]["id"],
                            "decision": "sufficient", "reason": "Kaynak Atlas projesinin 2025'te PostgreSQL seçtiğini belirtiyor.",
                            "source_ids": [s["source_id"] for s in first["results"] if "PostgreSQL" in " ".join(q["text"] for q in s["quotes"])]},
                            "mcp_sufficient_finish_seconds", report, save)
                        assert not finished.is_error
                        assert finished.structured_content["session"]["search_count"] == 1
                        assert finished.structured_content["session"]["stop_reason"] == "host_satisfied"
                        # Genuine missing relation in the packaged public demo:
                        # Atlas is run by the Poyraz group; its annual budget is not stated.
                        missing = await tracked_call(client, "start_search", {
                            "query": "Atlas projesini yürüten grubun yıllık bütçesi ne kadar?"},
                            "mcp_missing_start_seconds", report, save)
                        assert not missing.is_error
                        first = missing.structured_content
                        candidate = next(s for s in first["results"]
                            if any("Poyraz" in q["text"] for q in s["quotes"]))
                        literal = await tracked_call(client, "read_source", {"source_id": candidate["source_id"], "session_id": first["session"]["id"]},
                            "mcp_bridge_read_seconds", report, save)
                        assert not literal.is_error and literal.structured_content["status"] == "current"
                        entity = "Poyraz"
                        offset = literal.structured_content["text"].index(entity)
                        bridge = {"entity": entity, "missing_information": "yıllık bütçe tutarı",
                            "reason": "Kaynak Atlas projesini Poyraz grubunun yürüttüğünü belirtiyor; yıllık bütçe bu kaynaklarda yok.",
                            "source_id": candidate["source_id"], "content_sha256": candidate["content_sha256"],
                            "quote": {"text": entity, "start": offset, "end": offset + len(entity)}}
                        continued = await tracked_call(client, "continue_search", {"session_id": first["session"]["id"], "bridge": bridge},
                            "mcp_missing_continue_seconds", report, save)
                        assert not continued.is_error
                        second = continued.structured_content
                        Draft202012Validator(tools["continue_search"].output_schema).validate(second)
                        assert second["session"]["search_count"] == 2
                        assert second["session"]["stop_reason"] in {"repeated_sources", "no_new_information", "search_budget_exhausted"}
                        assert second["answer_query"] == entity + " " + bridge["missing_information"]
                        final = await tracked_call(client, "finish_search", {"session_id": first["session"]["id"],
                            "decision": "insufficient", "reason": "İki aramada da Poyraz grubunun yıllık bütçesi kaynaklarda yer almadı."},
                            "mcp_missing_finish_seconds", report, save)
                        assert not final.is_error
                        history = await tracked_call(client, "get_search_session", {"session_id": first["session"]["id"]},
                            "mcp_history_seconds", report, save)
                        assert history.structured_content == final.structured_content
                        recent = await tracked_call(client, "list_search_sessions", {}, "mcp_recent_seconds", report, save)
                        assert not recent.is_error and first["session"]["id"] in {s["id"] for s in recent.structured_content["sessions"]}
                        for source in second["evidence_sources"]:
                            text = Path(source["path"]).read_bytes().decode("utf-8")
                            assert all(text[q["start"]:q["end"]] == q["text"] for q in source["quotes"])
                        report["bounded_workflow"] = {"sufficient_search_count": 1, "missing_search_count": 2,
                            "missing_stop_reason": second["session"]["stop_reason"], "bridge_query": second["answer_query"],
                            "assessment": final.structured_content["trace"]["assessment"], "all_quotes_literal": True}
                        report["mcp"] = {"server": initialization.server_info.model_dump(),
                                         "cli_equal": True, "warm_equal": True,
                                         "read_before_and_after_search": True, "tool_names": sorted(tools)}
                        if args.check_preserve:
                            pres_mcp = await tracked_call(client, "preserve_search",
                                                          {"query": preserve_query, "language": "auto"},
                                                          "mcp_preserve_seconds", report, save)
                            assert not pres_mcp.is_error
                            pres_body = pres_mcp.structured_content
                            Draft202012Validator(tools["preserve_search"].output_schema).validate(pres_body)
                            assert json.loads(pres_mcp.content[0].text) == pres_body
                            assert pres_body == preserve_cli
                            report["mcp"]["preserve_cli_equal"] = True
                            policy_mcp = await tracked_call(client, "preserve_search",
                                                            {"query": policy_query, "language": "auto"},
                                                            "mcp_policy_seconds", report, save)
                            assert not policy_mcp.is_error and policy_mcp.structured_content == policy
                            Draft202012Validator(tools["preserve_search"].output_schema).validate(policy)
                            report["mcp"]["policy_cli_equal"] = True
        try:
            anyio.run(scenario)
        finally:
            stderr = work / "mcp.stderr.txt"
            report["mcp_diagnostics"] = stderr.read_text(encoding="utf-8") if stderr.exists() else None
            save()
        project = work / "agent project"
        project.mkdir()
        skill = app.install_skill(project, args.config)
        assert Path(skill["skill"]).is_file()
        assert app.install_skill(project, args.config)["status"] == "already_installed"
        report["skill_install"] = "passed; project scoped and idempotent"
    report.update(status="passed", phase="complete")
    save()
    print(json.dumps({"status": "passed", "output": str(args.output), "sources": len(cli["results"]),
                      "best_answer": best["text"], "cli_mcp_equal": True, "timings": report["timings"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
