#!/usr/bin/env python3
"""Offline real-E5 CLI/MCP smoke of an installed wheel on a target platform.

Run with the clean environment's Python after installing the wheel and explicitly
preparing the pinned model. This helper never installs or downloads anything.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
from email.parser import Parser
import hashlib
import importlib.metadata as metadata
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import subprocess
import sys
import tempfile
import time
import traceback
import unicodedata
from urllib.parse import quote
import zipfile


FIXTURES = {
    "notlar/depola_şimdi.txt": "🚀 Depolama kararı SQLite oldu. Yerel işlemler ve kalıcı indeks için SQLite seçildi.\r\nİkinci satır: İstanbul, ığüşöç.\r\n",
    "notes/storage.md": "The storage decision is SQLite. We chose SQLite for local transactions and a persistent index.\r\nUnicode marker: 🧭.\r\n",
    "garden.md": "The garden has roses and apple trees. It needs water in summer.\n",
    "hava.txt": "Bugün hava güneşli, yarın yağmur bekleniyor. ☀️\n",
}
QUERIES = ("Yerel depolama için hangi veritabanı seçildi?", "Which database was chosen for local storage?")
SCORE_TOLERANCE = 1e-6


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def comparable(left, right):
    """Compare every body field, allowing only recorded score roundoff."""
    left, right = json.loads(json.dumps(left)), json.loads(json.dumps(right))
    deltas = []
    if "results" in left and "results" in right:
        if len(left["results"]) != len(right["results"]):
            raise AssertionError("CLI/MCP result counts differ")
        for a, b in zip(left["results"], right["results"]):
            delta = abs(a.pop("score") - b.pop("score"))
            if not math.isfinite(delta) or delta > SCORE_TOLERANCE:
                raise AssertionError(f"CLI/MCP score delta exceeds {SCORE_TOLERANCE}: {delta}")
            deltas.append(delta)
    if left != right:
        raise AssertionError("CLI/MCP meaningful bodies differ")
    return {"equal": True, "score_absolute_tolerance": SCORE_TOLERANCE,
            "maximum_score_delta": max(deltas, default=0.0)}


def offline_environment():
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               HF_DATASETS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    return env


def path_substitutions(roots):
    """Include native, URI, Unicode and nested JSON spellings of each root."""
    substitutions = {}
    for root, label in roots:
        raw = str(root)
        forms = {raw, raw.replace("\\", "/")}
        forward = raw.replace("\\", "/")
        if re.match(r"^[A-Za-z]:/", forward):
            forms.add("file:///" + quote(forward, safe="/:"))
        elif forward.startswith("/"):
            forms.add("file://" + quote(forward, safe="/"))
        for form in list(forms):
            forms.update(unicodedata.normalize(style, form) for style in ("NFC", "NFD"))
        for form in list(forms):
            forward_form = form.replace("\\", "/")
            if re.match(r"^[A-Za-z]:/", forward_form):
                forms.add("file:///" + quote(forward_form, safe="/:"))
            elif forward_form.startswith("/"):
                forms.add("file://" + quote(forward_form, safe="/"))
        for form in forms:
            aliases = {form}
            for _ in range(4):
                aliases |= {json.dumps(alias, ensure_ascii=ascii_only)[1:-1]
                            for alias in list(aliases) for ascii_only in (False, True)}
            for alias in aliases:
                substitutions[alias] = label
    return sorted(substitutions.items(), key=lambda item: len(item[0]), reverse=True)


def portable(value, substitutions):
    if isinstance(value, dict):
        return {portable(key, substitutions): portable(item, substitutions) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [portable(item, substitutions) for item in value]
    if isinstance(value, str):
        for alias, label in substitutions:
            if re.match(r"^(?:file:///)?[A-Za-z]:", alias):
                value = re.sub(re.escape(alias), lambda _: label, value, flags=re.IGNORECASE)
            else:
                value = value.replace(alias, label)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True, help="Exact installed wheel artifact.")
    parser.add_argument("--source-commit", required=True, help="Caller-recorded full source commit of the wheel.")
    parser.add_argument("--expected-system", choices=("Darwin", "Windows"))
    parser.add_argument("--expected-machine", help="Case-insensitive platform.machine() expectation.")
    parser.add_argument("--timeout-seconds", type=float, default=300)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[a-f0-9]{40}", args.source_commit):
        parser.error("--source-commit must be a full lowercase 40-character commit")
    if not math.isfinite(args.timeout_seconds) or args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be finite and positive")
    output, wheel, model = args.output.resolve(), args.wheel.resolve(), args.model_dir.resolve()
    if output.is_relative_to(model) or output in {wheel, Path(__file__).resolve()}:
        parser.error("--output must be outside the read-only model and must not overwrite the wheel/helper")
    output.parent.mkdir(parents=True, exist_ok=True)
    redaction_roots = [(Path(__file__).resolve().parents[1], "<PROJECT>"),
                       (Path(sys.prefix), "<CLEAN_ENV>"), (model, "<MODEL_DIR>")]
    substitutions = path_substitutions(redaction_roots)
    report = {
        "report_schema_version": "1.0", "status": "running", "started_at_utc": utc_now(),
        "scope": "installed-wheel real-E5 CPU target-platform CLI/MCP smoke; not quality or idle-lifecycle acceptance",
        "source_commit": args.source_commit, "source_commit_origin": "caller; helper does not invoke Git",
        "invocation": [sys.executable, *sys.argv], "helper_sha256": sha256_file(__file__),
        "environment": {"system": platform.system(), "platform": platform.platform(),
                        "machine": platform.machine(), "python": sys.version,
                        "executable": sys.executable, "prefix": sys.prefix,
                        "base_prefix": sys.base_prefix, "cwd": str(Path.cwd()),
                        "offline": True, "pythonpath_removed": True, "isolated_child_python": True},
        "wheel": {"path": str(wheel)}, "model": {"path": str(model), "downloaded_by_helper": False},
        "fixtures": {name: {"text": text, "bytes": len(text.encode("utf-8")),
                              "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
                     for name, text in FIXTURES.items()},
        "checks": [], "operations": [],
        "path_export": "PROJECT/CLEAN_ENV/MODEL_DIR/SMOKE_TEMP labels; actual-path checks occur before export",
        "limitations": ["Clean environment creation, dependency installation and explicit model acquisition require separate caller logs.",
                        "No RAM/idle lifecycle, frozen quality, or autonomous agent demo claim.",
                        "Only the recorded real operating system/architecture is evidenced."],
    }

    def save():
        output.write_text(json.dumps(portable(report, substitutions), ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    def check(name, condition, detail=None):
        report["checks"].append({"name": name, "passed": bool(condition), "at_utc": utc_now(), "detail": detail})
        save()
        if not condition:
            raise AssertionError(name)

    env = offline_environment()
    save()
    try:
        actual_target = (platform.system() == "Darwin" and platform.machine().lower() == "arm64"
                         or platform.system() == "Windows" and platform.machine().lower() in {"amd64", "x86_64"})
        check("real supported platform", actual_target)
        check("expected operating system", not args.expected_system or platform.system() == args.expected_system)
        check("expected CPU architecture", not args.expected_machine or platform.machine().lower() == args.expected_machine.lower())
        check("dedicated virtual environment", sys.prefix != sys.base_prefix)
        check("supported Python", (3, 12) <= sys.version_info[:2] < (3, 14))
        distribution = metadata.distribution("kaynak-arama")
        package = Path(distribution.locate_file("kaynak_arama")).resolve()
        direct_url = distribution.read_text("direct_url.json")
        report["distribution"] = {"name": distribution.metadata["Name"], "version": distribution.version,
                                  "package_path": str(package), "requires": distribution.requires,
                                  "direct_url": json.loads(direct_url) if direct_url else None}
        check("package installed inside environment", package.is_relative_to(Path(sys.prefix).resolve()))
        check("non-editable distribution", not direct_url or not json.loads(direct_url).get("dir_info", {}).get("editable", False))
        report["dependencies"] = sorted(
            ({"name": item.metadata["Name"], "version": item.version} for item in metadata.distributions()),
            key=lambda item: (item["name"] or "").lower())
        report["wheel"]["sha256"] = sha256_file(wheel)
        installed_hashes = {}
        records = {str(item).replace("\\", "/"): item for item in distribution.files or []}
        installed_record = distribution.read_text("RECORD")
        report["distribution"]["record_sha256"] = hashlib.sha256(installed_record.encode("utf-8")).hexdigest() if installed_record else None
        check("installed wheel RECORD exists", bool(installed_record))
        with zipfile.ZipFile(wheel) as archive:
            metadata_names = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
            check("one wheel distribution metadata", len(metadata_names) == 1)
            wheel_metadata = Parser().parsestr(archive.read(metadata_names[0]).decode("utf-8"))
            report["wheel"].update(name=wheel_metadata["Name"], version=wheel_metadata["Version"])
            check("wheel and installed distribution identity", wheel_metadata["Name"] == distribution.metadata["Name"]
                  and wheel_metadata["Version"] == distribution.version)
            for name in sorted(archive.namelist()):
                if name.startswith("kaynak_arama/") and not name.endswith("/"):
                    installed = Path(distribution.locate_file(name)).resolve()
                    expected = hashlib.sha256(archive.read(name)).hexdigest()
                    actual = sha256_file(installed)
                    installed_hashes[name] = actual
                    check(f"installed wheel bytes {name}", installed.is_relative_to(package) and actual == expected)
                    record = records.get(name)
                    encoded_hash = base64.urlsafe_b64encode(bytes.fromhex(actual)).rstrip(b"=").decode("ascii")
                    check(f"installed RECORD {name}", record is not None and record.hash is not None
                          and record.hash.mode == "sha256" and record.hash.value == encoded_hash
                          and record.size == installed.stat().st_size)
        check("wheel contains product and resource files", all(f"kaynak_arama/{name}" in installed_hashes
              for name in ("__init__.py", "__main__.py", "model_spec.json", "tool_schemas.json")))
        report["distribution"]["installed_package_sha256"] = installed_hashes
        report["distribution"]["installed_package_manifest_sha256"] = canonical_hash(installed_hashes)
        schemas = json.loads((package / "tool_schemas.json").read_text(encoding="utf-8"))
        spec = json.loads((package / "model_spec.json").read_text(encoding="utf-8"))
        report["schemas"] = {"sha256": sha256_file(package / "tool_schemas.json"), "body": schemas}
        report["model"].update(repo=spec["repo"], revision=spec["revision"], device=spec["device"],
                               spec_sha256=sha256_file(package / "model_spec.json"), files=[])
        check("pinned CPU E5 model", spec["repo"] == "intfloat/multilingual-e5-base" and spec["device"] == "cpu")
        for item in spec["files"]:
            name = item["repository_path"]
            path = model.joinpath(*PurePosixPath(name).parts).resolve()
            check(f"model path inside root {name}", path.is_relative_to(model))
            row = {"path": name, "bytes": path.stat().st_size, "sha256": sha256_file(path)}
            report["model"]["files"].append(row)
            check(f"verified local model {name}", row["bytes"] == item.get("bytes", item.get("expected_bytes")) and row["sha256"] == item["sha256"])
        report["model"]["files_manifest_sha256"] = canonical_hash(report["model"]["files"])
        from jsonschema import Draft202012Validator
        for name, schema in schemas.items():
            Draft202012Validator.check_schema(schema)
        with tempfile.TemporaryDirectory(prefix="kaynak-platform-") as temporary:
            work = Path(temporary)
            substitutions = path_substitutions([*redaction_roots, (work, "<SMOKE_TEMP>")])
            root, index = work / "arşiv_🚀", work / "index"
            root.mkdir()
            report["work_paths"] = {"cwd": str(work), "archive": str(root), "index": str(index), "temporary": True}

            def run(command, label):
                operation = {"transport": "process", "label": label, "command": command,
                             "cwd": str(work), "started_at_utc": utc_now()}
                report["operations"].append(operation)
                save()
                start = time.perf_counter()
                try:
                    result = subprocess.run(command, cwd=work, env=env, capture_output=True,
                                            encoding="utf-8", errors="strict", timeout=args.timeout_seconds)
                except subprocess.TimeoutExpired as exc:
                    operation.update(timed_out=True, stdout=exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else exc.stdout,
                                     stderr=exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else exc.stderr)
                    raise
                finally:
                    operation.update(finished_at_utc=utc_now(), elapsed_seconds=time.perf_counter() - start)
                    save()
                operation.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
                save()
                check(f"{label} exit", result.returncode == 0)
                body = json.loads(result.stdout)
                operation["body"] = body
                save()
                return body

            def cli(command, *arguments):
                return run([sys.executable, "-I", "-B", "-m", "kaynak_arama", command, "--index", str(index), *arguments], f"CLI {command}")

            probe = run([sys.executable, "-I", "-B", "-c",
                         "import json, pathlib, kaynak_arama; print(json.dumps({'file': str(pathlib.Path(kaynak_arama.__file__).resolve()), 'version': kaynak_arama.__version__}))"], "isolated installed import")
            check("isolated child imports recorded wheel", Path(probe["file"]).parent == package and probe["version"] == distribution.version)
            for name, text in FIXTURES.items():
                path = root.joinpath(*PurePosixPath(name).parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode("utf-8"))

            def evidence(found, expected_names):
                Draft202012Validator(schemas["search_sources.output"]).validate(found)
                rows = found["results"]
                check("all distinct fixture sources returned", len(rows) == len(expected_names) and {r["relative_path"] for r in rows} == set(expected_names)
                      and len({r["source_id"] for r in rows}) == len(rows))
                for rank, row in enumerate(rows, 1):
                    path = root.joinpath(*PurePosixPath(row["relative_path"]).parts)
                    raw = path.read_bytes()
                    text = raw.decode("utf-8")
                    check(f"source evidence {row['relative_path']}", row["rank"] == rank and math.isfinite(row["score"])
                          and Path(row["path"]).resolve() == path.resolve()
                          and row["source_id"] == hashlib.sha256(row["relative_path"].encode("utf-8")).hexdigest()
                          and row["content_sha256"] == hashlib.sha256(raw).hexdigest()
                          and 0 <= row["start"] < row["end"] <= len(text)
                          and text[row["start"]:row["end"]] == row["excerpt"]
                          and all(0 <= m["start"] < m["end"] <= len(text) and text[m["start"]:m["end"]] == m["text"] for m in row["exact_matches"]))

            def read(source_id, expected_status, expected_text, indexed_hash=None):
                body = cli("read-source", "--source-id", source_id)
                Draft202012Validator(schemas["read_source.output"]).validate(body)
                expected_hash = hashlib.sha256(expected_text.encode("utf-8")).hexdigest() if expected_text is not None else None
                check(f"source_status {expected_status}", body["status"] == expected_status and body["text"] == expected_text
                      and body["current_sha256"] == expected_hash and (indexed_hash is None or body["indexed_sha256"] == indexed_hash))
                return body

            built = cli("index", "--root", str(root), "--model-dir", str(model))
            check("index fixture count", built["documents"] == len(FIXTURES))
            initial = []
            for query in QUERIES:
                found = cli("search", "--query", query, "--model-dir", str(model))
                evidence(found, FIXTURES)
                check("search uses built snapshot", found["snapshot_id"] == built["snapshot_id"])
                check("storage source ranks first", found["results"][0]["relative_path"] in {"notes/storage.md", "notlar/depola_şimdi.txt"})
                initial.append(found)
            reads = {row["source_id"]: read(row["source_id"], "current", FIXTURES[row["relative_path"]], row["content_sha256"])
                     for row in initial[0]["results"]}
            unchanged = cli("update", "--root", str(root), "--model-dir", str(model))
            check("unchanged update reuses vectors and snapshot", unchanged["encoded_chunks"] == 0 and unchanged["snapshot_id"] == built["snapshot_id"])

            # Only transport parsing is observed; product code is never patched.
            import anyio
            from mcp import ClientSession, StdioServerParameters
            import mcp.client.stdio as sdk_stdio
            wire = report["mcp_server_stdout_jsonrpc"] = []
            original_parser = sdk_stdio._parse_line

            def observe_line(line):
                parsed = json.loads(line)
                if parsed.get("jsonrpc") != "2.0":
                    raise AssertionError("Non-protocol data on MCP stdout")
                wire.append({"at_utc": utc_now(), "line": line, "parsed": parsed})
                save()
                return original_parser(line)

            async def mcp_scenario():
                command = ["-I", "-B", "-m", "kaynak_arama.mcp_server", "--index", str(index), "--model-dir", str(model)]
                report["mcp_server_command"] = [sys.executable, *command]
                parameters = StdioServerParameters(command=sys.executable, args=command, cwd=str(work), env=env)
                stderr_path = work / "mcp-stderr.txt"
                try:
                    with stderr_path.open("w", encoding="utf-8") as errlog:
                        async with sdk_stdio.stdio_client(parameters, errlog=errlog) as (incoming, outgoing):
                            async with ClientSession(incoming, outgoing, read_timeout_seconds=args.timeout_seconds) as client:
                                report["mcp_initialize"] = (await client.initialize()).model_dump(mode="json", by_alias=True)
                                tools = (await client.list_tools()).tools
                                report["mcp_tools"] = [tool.model_dump(mode="json", by_alias=True) for tool in tools]
                                check("real SDK tool discovery", {tool.name for tool in tools} == {"search_sources", "read_source"})
                                for tool in tools:
                                    check(f"MCP canonical schemas {tool.name}", tool.input_schema == schemas[f"{tool.name}.input"]
                                          and tool.output_schema["anyOf"] == [schemas[f"{tool.name}.output"], schemas["error"]])

                                async def call(name, arguments):
                                    operation = {"transport": "MCP stdio SDK", "tool": name, "arguments": arguments, "started_at_utc": utc_now()}
                                    report["operations"].append(operation)
                                    save()
                                    start = time.perf_counter()
                                    result = await client.call_tool(name, arguments)
                                    body = result.structured_content
                                    operation.update(finished_at_utc=utc_now(), elapsed_seconds=time.perf_counter() - start,
                                                     is_error=result.is_error, body=body, result=result.model_dump(mode="json", by_alias=True))
                                    save()
                                    texts = [part.text for part in result.content if part.type == "text"]
                                    check(f"MCP {name} successful JSON body", not result.is_error and body is not None
                                          and len(texts) == 1 and json.loads(texts[0]) == body)
                                    Draft202012Validator(schemas[f"{name}.output"]).validate(body)
                                    return body

                                for query, expected in zip(QUERIES, initial):
                                    found = await call("search_sources", {"query": query})
                                    check("CLI/MCP search comparison", True, comparable(found, expected))
                                    selected = found["results"][0]["source_id"]
                                    read_back = await call("read_source", {"source_id": selected})
                                    check("real SDK search to read comparison", True, comparable(read_back, reads[selected]))
                finally:
                    report["mcp_stderr"] = stderr_path.read_text(encoding="utf-8", errors="replace") if stderr_path.exists() else ""
                    save()

            sdk_stdio._parse_line = observe_line
            try:
                anyio.run(mcp_scenario)
            finally:
                sdk_stdio._parse_line = original_parser
            check("MCP stdout protocol responses captured", len(wire) >= 6)

            changed_id = hashlib.sha256(b"garden.md").hexdigest()
            original_hash = hashlib.sha256(FIXTURES["garden.md"].encode("utf-8")).hexdigest()
            changed_text = "🌱 The garden now grows tomatoes.\r\nDeğişti.\r\n"
            (root / "garden.md").write_bytes(changed_text.encode("utf-8"))
            read(changed_id, "changed", changed_text, original_hash)
            (root / "garden.md").unlink()
            read(changed_id, "missing", None, original_hash)
            (root / "garden.md").write_bytes(changed_text.encode("utf-8"))
            updated = cli("update", "--root", str(root), "--model-dir", str(model))
            check("changed update encodes one changed document", updated["modified_documents"] == 1 and updated["encoded_chunks"] > 0
                  and updated["snapshot_id"] != built["snapshot_id"])
            read(changed_id, "current", changed_text, hashlib.sha256(changed_text.encode("utf-8")).hexdigest())
            final_search = cli("search", "--query", QUERIES[0], "--model-dir", str(model))
            evidence(final_search, FIXTURES)
            check("search uses updated snapshot", final_search["snapshot_id"] == updated["snapshot_id"])
        check("installed package unchanged during run", all(sha256_file(distribution.locate_file(name)) == digest for name, digest in installed_hashes.items()))
        report["status"] = "passed"
    except BaseException as exc:
        report["status"] = "failed"
        report["failure"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        report["finished_at_utc"] = utc_now()
        save()
        print(json.dumps({"status": report["status"], "output": str(output), "checks": len(report["checks"])}, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
