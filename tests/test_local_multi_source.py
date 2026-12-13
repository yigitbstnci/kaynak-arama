"""Multi-source contract and real stdio transport; fixture models are not QA-quality evidence."""
from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import anyio
from jsonschema import Draft202012Validator, ValidationError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot
from kaynak_arama.mcp_server import load_tool_schemas
from experiments.decision_model import multi_source
from experiments.decision_model.local import LocalDecisionError
from experiments.decision_model.multi_source import E03Search, format_response
from experiments.decision_model.multi_source_mcp import search_output_schema

ROOT = Path(__file__).resolve().parents[1]


class FixtureEncoder:
    spec = {"repo": "test/e03-multi-source-not-e5", "revision": "1", "backend": "fixture", "dimension": 2}

    def encode(self, texts, role="document"):
        return [[1., 0.] for _ in texts]


class FixtureQA:
    def __init__(self, margin=None):
        self.margin, self.calls = margin, []

    def score(self, question, sources):
        self.calls.append(deepcopy((question, sources)))
        if question == "__error__":
            raise LocalDecisionError("QA_SCORING_FAILED", "Fixture QA failed.")
        if question == "__noise__":
            print("fixture Python noise", flush=True)
            os.write(1, b"fixture native noise\n")
        scored = []
        for index, source in enumerate(sources):
            text = source["text"]
            answer, margin = next(((word, value) for word, value in (("2010", 3.), ("Mira", 2.), ("Lale", -1.)) if word in text), (text[:1], -2.))
            start = text.index(answer)
            span = {"source_id": source["source_id"], "text": answer, "start": start, "end": start + len(answer)}
            scored.append({"source_id": source["source_id"], "window_index": index, "best_span": span,
                           "margin": margin if self.margin is None else self.margin, "span_score": margin, "null_score": 0.})
        best = min(scored, key=lambda item: (-item["margin"], item["source_id"], item["best_span"]["start"], item["best_span"]["end"], item["window_index"]))
        return {"status": "scored", "question": question, "source_count": len(sources), "score": best["margin"],
                "best_span": deepcopy(best["best_span"]), "sources": scored, "windows": deepcopy(scored)}


FIXTURE_SERVER = """
import anyio, sys
from test_local_multi_source import FixtureEncoder, FixtureQA
from experiments.decision_model.multi_source import E03Search
from experiments.decision_model.multi_source_mcp import serve
engine = E03Search(sys.argv[1], '/no-real-qa-model', encoder=FixtureEncoder(), scorer=FixtureQA())
anyio.run(serve, engine)
"""


class MultiSourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="e03-multi-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.archive = self.root / "archive"
        self.archive.mkdir()
        (self.archive / "a.md").write_bytes("🚀\r\nAyşe Mira şirketinde çalışıyor.\r\n".encode())
        (self.archive / "b.md").write_bytes("Mira 2010 yılında kuruldu.\r\n".encode())
        (self.archive / "c.txt").write_text("Şirketin eski adı Lale.", encoding="utf-8")
        self.index = self.root / "index"
        self.encoder, self.scorer = FixtureEncoder(), FixtureQA()
        service.build_index(self.archive, self.index, encoder=self.encoder)
        self.engine = E03Search(self.index, "/no-real-qa-model", encoder=self.encoder, scorer=self.scorer)
        self.schema = search_output_schema(load_tool_schemas())
        Draft202012Validator.check_schema(self.schema)

    def inputs(self, question="Şirket ne zaman kuruldu?"):
        retrieval = service.search_sources(self.index, question, encoder=self.encoder)
        snapshot = read_snapshot(self.index)
        documents = {item["source_id"]: item for item in snapshot["documents"]}
        raw = self.scorer.score(question, [{"source_id": item["source_id"], "text": documents[item["source_id"]]["text"], "start": 0} for item in retrieval["results"]])
        return retrieval, snapshot, raw

    def test_all_candidates_paths_quotes_and_separate_best_answer(self):
        body = self.engine.search("Şirket ne zaman kuruldu?")
        Draft202012Validator(self.schema).validate(body)
        self.assertEqual([r["relative_path"] for r in body["results"]], ["a.md", "b.md", "c.txt"])
        self.assertEqual(body["best_answer"]["text"], "2010")
        self.assertEqual(body["best_answer"]["path"], str(self.archive / "b.md"))
        self.assertEqual(body["results"][2]["qa"]["status"], "insufficient_evidence")
        self.assertFalse(body["semantic_evidence_verified"])
        for item in body["results"]:
            self.assertEqual(item["path"], str(self.archive / item["relative_path"]))
            text = (self.archive / item["relative_path"]).read_bytes().decode()
            for quote in item["quotes"]:
                self.assertEqual(text[quote["start"]:quote["end"]], quote["text"])
        for source in self.scorer.calls[0][1]:
            self.assertEqual(set(source), {"source_id", "text", "start"})

    def test_all_rejected_or_equal_threshold_keeps_sources_and_null_best(self):
        for margin in (-1., 0.):
            engine = E03Search(self.index, "unused", encoder=self.encoder, scorer=FixtureQA(margin))
            body = engine.search("Q")
            self.assertEqual(body["decision"], "insufficient_evidence")
            self.assertIsNone(body["best_answer"])
            self.assertEqual(len(body["results"]), 3)
            self.assertTrue(all(source["quotes"] for source in body["results"]))

    def test_multiple_accepted_sources_and_best_tie_are_retained(self):
        (self.archive / "b.md").write_text("Mira şirketi hakkında ikinci kaynak.", encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.engine.search("Mira?")
        accepted = [r for r in body["results"] if r["qa"]["status"] == "sufficient_evidence"]
        self.assertEqual(len(accepted), 2)
        self.assertEqual(body["best_answer"]["source_id"], min(r["source_id"] for r in accepted))

    def test_answer_outside_retrieval_excerpt_adds_literal_context(self):
        text = "🚀\r\n" + "uzun metin " * 100 + "2010 sonunda.\r\n"
        (self.archive / "b.md").write_bytes(text.encode())
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.engine.search("Tarih?")
        item = next(r for r in body["results"] if r["relative_path"] == "b.md")
        self.assertEqual([q["kind"] for q in item["quotes"]], ["retrieval", "qa_context"])
        self.assertLessEqual(len(item["quotes"][1]["text"]), 600)
        self.assertIn("2010", item["quotes"][1]["text"])
        for quote in item["quotes"]:
            self.assertEqual(text[quote["start"]:quote["end"]], quote["text"])

    def test_output_is_bound_to_indexed_text_after_live_file_changes(self):
        (self.archive / "b.md").write_text("Yeni içerik; tarih kaldırıldı.", encoding="utf-8")
        body = self.engine.search("Tarih?")
        best = body["best_answer"]
        self.assertEqual(best["text"], "2010")
        self.assertEqual(service.read_source(self.index, best["source_id"])["status"], "changed")

    def test_empty_archive_does_not_score(self):
        archive = self.root / "empty"
        archive.mkdir()
        index = self.root / "empty-index"
        service.build_index(archive, index, encoder=self.encoder)
        scorer = FixtureQA()
        body = E03Search(index, "unused", encoder=self.encoder, scorer=scorer).search("Q")
        self.assertEqual(body["status"], "empty_archive")
        self.assertEqual(body["results"], [])
        self.assertIsNone(body["best_answer"])
        self.assertEqual(scorer.calls, [])
        Draft202012Validator(self.schema).validate(body)

    def test_formatting_preserves_raw_and_retrieval(self):
        values = self.inputs()
        original = deepcopy(values)
        body = format_response(*values)
        body["best_answer"]["text"] = "modified"
        body["results"][0]["qa"]["score"] = -99
        self.assertEqual(values, original)

    def test_snapshot_drift_fails_instead_of_combining_versions(self):
        retrieval, snapshot, raw = self.inputs()
        snapshot["state"]["snapshot_id"] = "0" * 64
        with self.assertRaises(SourceSearchError) as caught:
            format_response(retrieval, snapshot, raw)
        self.assertEqual(caught.exception.code, "SNAPSHOT_CHANGED")
        self.assertTrue(caught.exception.retryable)
        with patch.object(multi_source, "read_snapshot", return_value=snapshot):
            with self.assertRaises(SourceSearchError):
                self.engine.search("Q")

    def test_mismatched_path_hash_quote_source_and_global_winner_fail(self):
        for field in ("path", "hash", "quote", "span", "global", "sources", "question"):
            with self.subTest(field=field):
                retrieval, snapshot, raw = self.inputs()
                if field == "path": retrieval["results"][0]["path"] = str(self.root / "other.md")
                elif field == "hash": retrieval["results"][0]["content_sha256"] = "0" * 64
                elif field == "quote": retrieval["results"][0]["excerpt"] = "fabricated"
                elif field == "span": raw["sources"][0]["best_span"]["text"] = "fabricated"
                elif field == "global": raw["score"] += 1
                elif field == "sources": raw["sources"].pop()
                else: raw["question"] = "Different question"
                with self.assertRaises(LocalDecisionError):
                    format_response(retrieval, snapshot, raw)

    def test_schema_describes_and_rejects_invalid_nested_output(self):
        for field in ("path", "quote", "best_answer"):
            body = self.engine.search("Q")
            if field == "path": body["results"][0]["path"] = 10
            elif field == "quote": del body["results"][0]["quotes"][0]["start"]
            else: body["best_answer"] = {"text": "no source"}
            with self.assertRaises(ValidationError):
                Draft202012Validator(self.schema).validate(body)

    def test_cli_emits_same_json_and_typed_model_error(self):
        arguments = ["--index", str(self.index), "--query", "Q", "--qa-model-dir", "unused"]
        with patch.object(multi_source, "E03Search", return_value=self.engine):
            output = io.StringIO()
            with redirect_stdout(output): code = multi_source.main(arguments)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output.getvalue()), self.engine.search("Q"))
            arguments[3] = "__error__"
            output = io.StringIO()
            with redirect_stdout(output): code = multi_source.main(arguments)
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(output.getvalue())["error"]["code"], "QA_SCORING_FAILED")

    def test_real_stdio_discovery_multiple_sources_paths_quotes_noise_and_errors(self):
        async def scenario():
            params = StdioServerParameters(command=sys.executable,
                args=["-B", "-c", FIXTURE_SERVER, str(self.index)], cwd=str(ROOT),
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
                     "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "src"), str(ROOT / "tests")])})
            with (self.root / "stderr.txt").open("w") as stderr:
                async with stdio_client(params, errlog=stderr) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=15) as client:
                        self.assertEqual((await client.initialize()).server_info.name, "kaynak-arama-e03")
                        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
                        self.assertEqual(set(tools), {"search_sources", "read_source"})
                        for query in ("Q", "__noise__"):
                            result = await client.call_tool("search_sources", {"query": query})
                            self.assertFalse(result.is_error)
                            body = result.structured_content
                            self.assertEqual(json.loads(result.content[0].text), body)
                            Draft202012Validator(tools["search_sources"].output_schema).validate(body)
                            self.assertEqual(body, self.engine.search("Q") | {"query": query})
                            best = body["best_answer"]
                            read_result = await client.call_tool("read_source", {"source_id": best["source_id"]})
                            self.assertEqual(read_result.structured_content["path"], best["path"])
                            self.assertIn(best["text"], read_result.structured_content["text"])
                        for arguments, code in (({"query": ""}, "INVALID_QUERY"), ({"query": "__error__"}, "QA_SCORING_FAILED")):
                            result = await client.call_tool("search_sources", arguments)
                            self.assertTrue(result.is_error)
                            self.assertEqual(result.structured_content["error"]["code"], code)
        anyio.run(scenario)
        stderr = (self.root / "stderr.txt").read_text()
        self.assertIn("fixture Python noise", stderr)
        self.assertIn("fixture native noise", stderr)

    def test_import_does_not_load_models_or_numpy(self):
        done = subprocess.run([sys.executable, "-B", "-c", "import sys; import experiments.decision_model.multi_source; assert not {'torch', 'transformers', 'numpy'} & sys.modules.keys()"],
                              cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_pinned_qa_rejects_missing_or_tampered_weights_before_model_load(self):
        model = multi_source._PinnedQA(self.root / "missing-model")
        with self.assertRaises(LocalDecisionError) as caught:
            model.load()
        self.assertEqual(caught.exception.code, "MODEL_NOT_FOUND")
        model_dir = self.root / "fake-model"
        model_dir.mkdir()
        (model_dir / "README.md").write_bytes(b"x" * 6187)
        with self.assertRaises(LocalDecisionError) as caught:
            multi_source._PinnedQA(model_dir).load()
        self.assertEqual(caught.exception.code, "MODEL_LOAD_FAILED")


if __name__ == "__main__":
    unittest.main()
