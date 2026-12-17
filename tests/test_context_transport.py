"""Actual stdio transport plus CLI orchestration, using controlled model fixtures."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import anyio
from jsonschema import Draft202012Validator
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from kaynak_arama import index, service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.evidence import app
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.contracts import contracts
from fakes import FixtureEncoder, FixtureQA

ROOT = Path(__file__).resolve().parents[1]
SERVER = """
import anyio, sys
from fakes import FixtureEncoder, FixtureQA
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.mcp import serve
anyio.run(serve, E03Search(sys.argv[1], 'missing', encoder=FixtureEncoder(), scorer=FixtureQA()), sys.argv[2])
"""


class ContextTransportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="context-transport-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        (self.archive / "a.md").write_text("# Person\nAyşe Mira şirketinde çalışıyor.", encoding="utf-8")
        (self.archive / "b.md").write_text("# History\nMira 2010 yılında kuruldu.", encoding="utf-8")
        self.index = self.base / "index"
        service.build_index(self.archive, self.index, encoder=FixtureEncoder())
        self.engine = E03Search(self.index, "missing", encoder=FixtureEncoder(), scorer=FixtureQA())
        self.config = self.base / "data" / "config.json"
        app.save_config(self.config, {"schema_version": 1, "archive_root": str(self.archive), "index_dir": str(self.index),
            "e5_model_dir": str(self.base / "missing-e5"), "qa_model_dir": str(self.base / "missing-qa")})

    @staticmethod
    def bridge(body):
        source = body["results"][0]
        quote = source["quotes"][0]
        start = quote["start"] + quote["text"].index("Mira")
        return {"entity": "Mira", "missing_information": "kuruluş yılı", "reason": "İşvereni biliyoruz; kuruluş ilişkisi soruluyor.",
            "source_id": source["source_id"], "content_sha256": source["content_sha256"],
            "quote": {"text": "Mira", "start": start, "end": start + 4}}

    def test_six_tools_real_stdio_schemas_trace_and_typed_errors(self):
        async def scenario():
            params = StdioServerParameters(command=sys.executable,
                args=["-B", "-c", SERVER, str(self.index), str(self.base / "sessions")], cwd=str(ROOT),
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join([str(ROOT / "src"), str(ROOT), str(ROOT / "tests")])})
            with (self.base / "stderr.log").open("w", encoding="utf-8") as stderr:
                async with stdio_client(params, errlog=stderr) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=20) as client:
                        init = await client.initialize()
                        self.assertEqual(init.server_info.name, "kaynak-arama")
                        tools = {t.name: t for t in (await client.list_tools()).tools}
                        self.assertEqual(set(tools), {"preserve_search", "search_sources", "read_source", "start_search", "continue_search", "finish_search", "get_search_session", "list_search_sessions"})
                        self.assertFalse(tools["start_search"].annotations.idempotent_hint)
                        async def call(name, arguments, error=False):
                            result = await client.call_tool(name, arguments)
                            body = result.structured_content
                            self.assertEqual(result.is_error, error, body)
                            self.assertEqual(json.loads(result.content[0].text), body)
                            Draft202012Validator(tools[name].output_schema).validate(body)
                            return body
                        preserved = await call("preserve_search", {"query": "Q", "language": "en"})
                        self.assertEqual(preserved["search_count"], 1)
                        self.assertEqual(preserved["schema_version"], "preserve-1")
                        body = await call("start_search", {"query": "Ayşe'nin işvereni?", "as_of": "2026-12-12"})
                        sid = body["session"]["id"]
                        source = body["results"][0]
                        read = await call("read_source", {"source_id": source["source_id"], "session_id": sid})
                        self.assertEqual(read["status"], "current")
                        history = await call("get_search_session", {"session_id": sid})
                        listed = await call("list_search_sessions", {})
                        self.assertEqual(listed["sessions"][0]["id"], sid)
                        self.assertEqual(len(history["trace"]["reads"]), 1)
                        bad = self.bridge(body) | {"content_sha256": "0" * 64}
                        error = await call("continue_search", {"session_id": sid, "bridge": bad}, True)
                        self.assertEqual(error["error"]["code"], "INVALID_BRIDGE")
                        follow = await call("continue_search", {"session_id": sid, "bridge": self.bridge(body)})
                        self.assertEqual(follow["answer_query"], "Mira kuruluş yılı")
                        self.assertEqual(follow["session"]["search_count"], 2)
                        self.assertEqual(follow["session"]["stop_reason"], "repeated_sources")
                        final = await call("finish_search", {"session_id": sid, "decision": "sufficient", "reason": "İki alıntı birleştirildi.",
                            "answer": "Mira 2010 yılında kurulmuş.", "source_ids": [s["source_id"] for s in follow["evidence_sources"]]})
                        self.assertTrue(final["trace"]["assessment"]["host_supplied"])
                        self.assertEqual((await call("continue_search", {"session_id": sid, "bridge": self.bridge(body)}, True))["error"]["code"], "SESSION_FINISHED")
                        sufficient = await call("start_search", {"query": "Mira?"})
                        stopped = await call("finish_search", {"session_id": sufficient["session"]["id"], "decision": "sufficient", "reason": "İlk alıntı yeterli."})
                        self.assertEqual(stopped["session"]["search_count"], 1)
                        self.assertEqual(stopped["session"]["stop_reason"], "host_satisfied")
                        failed = await call("start_search", {"query": "__error__"}, True)
                        self.assertEqual(failed["error"]["code"], "QA_SCORING_FAILED")
                        self.assertEqual(failed["session"]["search_count"], 1)
                        await call("search_sources", {"query": "Q", "as_of": "2026-02-30"}, True)
                        await call("get_search_session", {"session_id": sid, "extra": True}, True)
                        plain = await call("search_sources", {"query": "Q", "as_of": "2026-12-12"})
                        self.assertEqual(plain["schema_version"], "e03-context-1")
        anyio.run(scenario)

    def cli(self, *arguments, code=0):
        output = io.StringIO()
        with patch.object(app, "E03Search", return_value=self.engine), redirect_stdout(output):
            actual = app.main(["--config", str(self.config), "--json", *arguments])
        body = json.loads(output.getvalue())
        self.assertEqual(actual, code, body)
        return body

    def test_ranking_and_qa_share_one_verified_catalog_per_search(self):
        with patch.object(index, "_load_connection", wraps=index._load_connection) as load:
            first = self.engine.search("Tarih?")
            self.assertEqual(load.call_count, 1)
            (self.archive / "b.md").write_text("Mira", encoding="utf-8")
            service.update_index(self.archive, self.index, encoder=FixtureEncoder())
            load.reset_mock()
            second = self.engine.search("Tarih?")
            self.assertEqual(load.call_count, 1)
        self.assertNotEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual(first["best_answer"]["text"], "2010")
        self.assertEqual(second["best_answer"]["text"], "Mira")

    def test_index_publication_during_encoding_stops_before_qa(self):
        def publish(texts, role):
            (self.archive / "new.md").write_text("Yeni", encoding="utf-8")
            service.update_index(self.archive, self.index, encoder=FixtureEncoder())
            return FixtureEncoder().encode(texts, role)

        with patch.object(self.engine.encoder, "encode", side_effect=publish):
            with self.assertRaises(SourceSearchError) as error:
                self.engine.search("Tarih?")
        self.assertEqual(error.exception.code, "SNAPSHOT_CHANGED")
        self.assertTrue(error.exception.retryable)
        self.assertFalse(self.engine.scorer.calls)

    def test_session_read_rechecks_binding_after_concurrent_publication(self):
        body = self.cli("start-search", "Mira?")
        original = service.read_source

        def publish(*args, **kwargs):
            (self.archive / "new.md").write_text("Yeni", encoding="utf-8")
            service.update_index(self.archive, self.index, encoder=FixtureEncoder())
            return original(*args, **kwargs)

        sid = body["session"]["id"]
        with patch.object(service, "read_source", side_effect=publish):
            failure = self.cli("read-source", body["results"][0]["source_id"], "--session", sid, code=3)
        self.assertEqual(failure["error"]["code"], "SNAPSHOT_CHANGED")
        self.assertEqual(self.cli("search-session", sid)["trace"]["reads"], [])

    def test_text_summary_links_answer_to_its_source_and_warns_about_stale_data(self):
        (self.archive / ".kaynak-arama-metadata.json").write_text('{"schema_version":1,"documents":{}}')
        for status in ("değişti", "bulunamadı"):
            path = self.archive / "b.md"
            if status == "değişti":
                path.write_text("Yeni", encoding="utf-8")
            else:
                path.unlink()
            output = io.StringIO()
            with redirect_stdout(output):
                app._emit(self.engine.search("Tarih?"), False)
            summary = output.getvalue().split("\n\n")[0]
            self.assertIn("2010", summary)
            self.assertIn("Kaynak: b.md", summary)
            self.assertIn("Dosya " + status, summary)
            self.assertIn("metadata dosyası değişti", summary)

    def test_text_summary_shows_assessment_and_failure_separately_from_candidate(self):
        body = self.cli("start-search", "Mira?")
        final = self.cli("finish-search", body["session"]["id"], "--decision", "insufficient",
                         "--reason", "İsim belirtilmemiş.")
        failed = self.cli("start-search", "__error__", code=3)
        output = io.StringIO()
        with redirect_stdout(output):
            app._emit(final, False)
            app._emit(failed, False)
        text = output.getvalue()
        self.assertIn("insufficient — İsim belirtilmemiş.", text)
        self.assertEqual(text.count("Modelin yanıt adayı"), 1)
        self.assertIn("QA_SCORING_FAILED", text)

    def test_cli_durable_start_bridge_file_read_finish_and_get(self):
        body = self.cli("start-search", "Ayşe'nin işvereni?", "--as-of", "2026-12-12")
        sid = body["session"]["id"]
        source_id = body["results"][0]["source_id"]
        self.cli("read-source", source_id, "--session", sid)
        bridge = self.base / "bridge.json"
        bridge.write_text(json.dumps(self.bridge(body), ensure_ascii=False), encoding="utf-8")
        follow = self.cli("continue-search", sid, "--bridge-file", str(bridge))
        final = self.cli("finish-search", sid, "--decision", "sufficient", "--reason", "İki kaynak yeterli.", "--source-id", source_id)
        self.assertEqual(final["session"]["search_count"], 2)
        self.assertEqual(self.cli("search-session", sid), final)
        self.assertEqual(self.cli("search-sessions")["sessions"][0]["id"], sid)
        self.assertEqual(self.cli("continue-search", sid, "--bridge-file", str(bridge), code=3)["error"]["code"], "SESSION_FINISHED")
        self.assertEqual(self.cli("search", "Q", "--as-of", "2026-12-12")["as_of"], "2026-12-12")
        self.assertEqual(follow["trace"]["steps"][1]["bridge"]["quote"]["text"], "Mira")

    def test_exported_schema_matches_active_contract(self):
        exported = json.loads((ROOT / "schemas/e03/tools.json").read_text(encoding="utf-8"))
        self.assertEqual(exported, contracts(bundle=True))
        # The portable bundle resolves local definitions from its own root.
        Draft202012Validator({**exported, "$ref": "#/outputs/search_sources"}).validate(self.engine.search("Q"))
