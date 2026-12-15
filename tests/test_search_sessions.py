"""Workflow, persistence and provenance checks; fixture scores are not quality evidence."""
from copy import deepcopy
import json
import sqlite3
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, ValidationError
from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.evidence.contracts import contracts
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.sessions import SearchSessions
from test_local_multi_source import FixtureQA


class Encoder:
    spec = {"repo": "fixture/session-not-e5", "revision": "1", "dimension": 2}
    def encode(self, texts, role="document"):
        return [[0., 1.] if ("kuruluş" in text if role == "query" else "groupB" in text) else [1., 0.] for text in texts]


class SearchSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bounded-search-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        for i in range(5):
            (self.archive / f"a{i}.md").write_text("# Person\nAyşe Mira şirketinde çalışıyor. groupA", encoding="utf-8")
            (self.archive / f"b{i}.md").write_text("# History\nMira 2010 yılında kuruldu. groupB", encoding="utf-8")
        self.index = self.base / "index"
        self.encoder, self.qa = Encoder(), FixtureQA()
        service.build_index(self.archive, self.index, encoder=self.encoder)
        self.engine = E03Search(self.index, "unused", encoder=self.encoder, scorer=self.qa)
        self.sessions = SearchSessions(self.engine, self.base / "sessions")
        self.schema = contracts()
        for schema in self.schema["outputs"].values():
            Draft202012Validator.check_schema(schema)

    def start(self, **kwargs):
        body = self.sessions.start("Ayşe'nin çalıştığı şirket ne zaman kuruldu?", as_of="2026-12-12", **kwargs)
        self.valid(body)
        return body

    def valid(self, body):
        Draft202012Validator(self.schema["session"]).validate(body)

    def bridge(self, body, **changes):
        source = body["results"][0]
        quote = source["quotes"][0]
        start = quote["start"] + quote["text"].index("Mira")
        return {"entity": "Mira", "missing_information": "kuruluş yılı", "reason": "İlk kaynak işvereni doğruluyor; kuruluş tarihi eksik.",
            "source_id": source["source_id"], "content_sha256": source["content_sha256"],
            "quote": {"text": "Mira", "start": start, "end": start + 4}} | changes

    def error(self, code, action):
        with self.assertRaises(SourceSearchError) as caught:
            action()
        self.assertEqual(caught.exception.code, code)

    def test_host_sufficient_stops_after_one_and_records_own_answer(self):
        body = self.start()
        self.assertEqual(body["session"]["status"], "awaiting_assessment")
        sid = body["session"]["id"]
        final = self.sessions.finish(sid, decision="sufficient", reason="Sorulan işveren bilgisi alıntıda var.",
            answer="Mira.", source_ids=[body["results"][0]["source_id"]])
        self.valid(final)
        self.assertEqual(final["session"]["stop_reason"], "host_satisfied")
        self.assertEqual(final["session"]["search_count"], 1)
        self.assertEqual(len(self.qa.calls), 1)
        self.assertTrue(final["trace"]["assessment"]["host_supplied"])
        self.assertFalse(final["trace"]["assessment"]["semantic_evidence_verified"])
        self.assertEqual(self.sessions.finish(sid, decision="sufficient", reason="Sorulan işveren bilgisi alıntıda var.", answer="Mira.",
            source_ids=[body["results"][0]["source_id"]]), final)
        self.error("SESSION_FINISHED", lambda: self.sessions.continue_search(sid, self.bridge(body)))

    def test_followup_short_query_two_hop_provenance_and_per_query_best(self):
        original = {p: p.read_bytes() for p in self.archive.iterdir()}
        body = self.start()
        follow = self.sessions.continue_search(body["session"]["id"], self.bridge(body))
        self.valid(follow)
        self.assertEqual([call[0] for call in self.qa.calls], [body["session"]["original_question"], "Mira kuruluş yılı"])
        self.assertTrue(all(len(call[1]) <= 5 for call in self.qa.calls))
        self.assertEqual(follow["session"]["search_count"], 2)
        self.assertEqual(follow["session"]["stop_reason"], "search_budget_exhausted")
        self.assertEqual(follow["answer_query"], "Mira kuruluş yılı")
        self.assertEqual(follow["trace"]["steps"][0]["response"]["best_answer"]["text"], "Mira")
        self.assertEqual(follow["best_answer"]["text"], "2010")
        self.assertEqual(len(follow["evidence_sources"]), 10)
        proof = follow["trace"]["steps"][1]["bridge"]
        self.assertTrue(proof["literal_verified"])
        self.assertFalse(proof["semantic_relation_verified"])
        self.assertEqual(proof["quote"]["text"], "Mira")
        for source in follow["evidence_sources"]:
            text = Path(source["path"]).read_bytes().decode("utf-8")
            for quote in source["quotes"]:
                self.assertEqual(text[quote["start"]:quote["end"]], quote["text"])
        restarted = SearchSessions(self.engine, self.base / "sessions")
        self.assertEqual(restarted.get(body["session"]["id"]), follow)
        self.error("SESSION_FINISHED", lambda: restarted.continue_search(body["session"]["id"], self.bridge(body)))
        self.assertEqual(len(self.qa.calls), 2)
        self.assertEqual({p: p.read_bytes() for p in original}, original)

    def test_bridge_rejects_fabricated_text_hash_entity_and_full_answer_before_model(self):
        body = self.start()
        for changes in ({"content_sha256": "0" * 64}, {"entity": "Invented"},
                        {"quote": {"text": "fake", "start": 0, "end": 4}},
                        {"missing_information": "word " * 30}, {"entity": "word " * 13}):
            self.error("INVALID_BRIDGE", lambda: self.sessions.continue_search(body["session"]["id"], self.bridge(body, **changes)))
        self.assertEqual(len(self.qa.calls), 1)
        self.assertEqual(self.sessions.get(body["session"]["id"])["session"]["search_count"], 1)

    def test_bridge_outside_returned_excerpt_requires_session_read(self):
        path = self.archive / "a0.md"
        path.write_text("# Person\nMira " + "word " * 300 + "HiddenEntity groupA", encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.start()
        source = next(s for s in body["results"] if s["relative_path"] == "a0.md")
        text = path.read_bytes().decode("utf-8")
        start = text.index("HiddenEntity")
        bridge = self.bridge(body, entity="HiddenEntity", source_id=source["source_id"], content_sha256=source["content_sha256"],
            quote={"text": "HiddenEntity", "start": start, "end": start + len("HiddenEntity")})
        self.error("INVALID_BRIDGE", lambda: self.sessions.continue_search(body["session"]["id"], bridge))
        self.sessions.read_source(source["source_id"])  # Untracked reads cannot establish observation.
        self.error("INVALID_BRIDGE", lambda: self.sessions.continue_search(body["session"]["id"], bridge))
        self.sessions.read_source(source["source_id"], body["session"]["id"])
        result = self.sessions.continue_search(body["session"]["id"], bridge)
        self.valid(result)
        self.assertEqual(result["trace"]["reads"][0]["length"], len(text))

    def test_entity_proof_keeps_meaningful_punctuation(self):
        path = self.archive / "a0.md"
        path.write_text("# Person\nMira C dilinde yazıldı. groupA", encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.start()
        source = next(s for s in body["results"] if s["relative_path"] == "a0.md")
        text = path.read_bytes().decode("utf-8")
        start = text.index("C dilinde")
        bridge = self.bridge(body, entity="C++", source_id=source["source_id"], content_sha256=source["content_sha256"],
            quote={"text": "C dilinde yazıldı.", "start": start, "end": start + len("C dilinde yazıldı.")})
        self.error("INVALID_BRIDGE", lambda: self.sessions.continue_search(body["session"]["id"], bridge))
        self.assertEqual(len(self.qa.calls), 1)

    def test_different_source_with_identical_evidence_stops_as_no_new_information(self):
        initial = self.engine.search("Q", as_of="2026-12-12")
        def one_source(source):
            response = deepcopy(initial)
            source = deepcopy(source)
            source["rank"] = 1
            response["results"] = [source]
            response["best_answer"] = {**source["qa"]["best_span"], **{key: source[key] for key in
                ("path", "relative_path", "content_sha256", "validity", "source_status")},
                "score": source["qa"]["score"], "semantic_evidence_verified": False}
            return response
        first, second = one_source(initial["results"][0]), one_source(initial["results"][1])
        def respond(query, **kwargs):
            return deepcopy(second if "kuruluş" in query else first) | {"query": query}
        with patch.object(self.engine, "search", side_effect=respond):
            body = self.start()
            result = self.sessions.continue_search(body["session"]["id"], self.bridge(body))
        self.valid(result)
        self.assertEqual(result["session"]["stop_reason"], "no_new_information")

    def test_pending_reservation_survives_restart_and_get_does_not_write(self):
        body = self.start()
        sid = body["session"]["id"]
        with self.sessions.store.edit(sid) as stored:
            self.sessions._reserve(stored, "Mira kuruluş yılı", "Interrupted process fixture", None)
        journal = self.base / "sessions" / "sessions.sqlite3"
        before = (journal.read_bytes(), journal.stat().st_mtime_ns)
        restarted = SearchSessions(self.engine, self.base / "sessions")
        pending = restarted.get(sid)
        self.valid(pending)
        self.assertEqual((journal.read_bytes(), journal.stat().st_mtime_ns), before)
        self.assertEqual(pending["session"]["search_count"], 2)
        recent = restarted.list()
        Draft202012Validator(self.schema["recent"]).validate(recent)
        self.assertEqual(recent["sessions"][0]["id"], sid)
        self.assertEqual(recent["sessions"][0]["status"], "pending")
        self.error("SESSION_BUSY", lambda: restarted.continue_search(sid, self.bridge(body)))
        self.assertEqual(len(self.qa.calls), 1)

    def test_distinct_punctuation_queries_are_not_repetition(self):
        path = self.archive / "a0.md"
        path.write_text("# Person\nMira C++ güvenliği groupA", encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.sessions.start("C güvenliği", as_of="2026-12-12")
        source = next(s for s in body["results"] if s["relative_path"] == "a0.md")
        start = path.read_bytes().decode("utf-8").index("C++")
        bridge = self.bridge(body, entity="C++", missing_information="güvenliği", source_id=source["source_id"],
            content_sha256=source["content_sha256"], quote={"text": "C++", "start": start, "end": start + 3})
        result = self.sessions.continue_search(body["session"]["id"], bridge)
        self.assertEqual(result["session"]["search_count"], 2)

    def test_changed_or_missing_bridge_is_not_reused(self):
        for missing in (False, True):
            body = self.start()
            source = body["results"][0]
            path = Path(source["path"])
            original = path.read_bytes()
            if missing: path.unlink()
            else: path.write_text("Changed", encoding="utf-8")
            self.error("STALE_BRIDGE", lambda: self.sessions.continue_search(body["session"]["id"], self.bridge(body)))
            path.write_bytes(original)
        self.assertEqual(len(self.qa.calls), 2)

    def test_index_update_prevents_mixed_snapshot_continuation(self):
        body = self.start()
        (self.archive / "added.md").write_text("Another source", encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        self.error("SNAPSHOT_CHANGED", lambda: self.sessions.continue_search(body["session"]["id"], self.bridge(body)))
        self.assertEqual(len(self.qa.calls), 1)

    def test_repeated_query_stops_without_second_model_call(self):
        body = self.sessions.start("Mira kuruluş yılı", as_of="2026-12-12")
        result = self.sessions.continue_search(body["session"]["id"], self.bridge(body))
        self.valid(result)
        self.assertEqual(result["session"]["stop_reason"], "repeated_query")
        self.assertEqual(result["session"]["search_count"], 1)
        self.assertEqual(len(self.qa.calls), 1)

    def test_repeated_query_still_detects_corrupt_vectors(self):
        body = self.sessions.start("Mira kuruluş yılı", as_of="2026-12-12")
        connection = sqlite3.connect(self.index / "index.sqlite3")
        try:
            with connection:
                connection.execute("UPDATE vectors SET value = zeroblob(length(value))")
        finally:
            connection.close()
        sid = body["session"]["id"]
        self.error("INDEX_CORRUPT", lambda: self.sessions.continue_search(sid, self.bridge(body)))
        self.assertEqual(self.sessions.get(sid)["session"]["search_count"], 1)
        self.assertEqual(len(self.qa.calls), 1)

    def test_repeated_source_stop_preserves_both_query_records(self):
        body = self.start()
        bridge = self.bridge(body, missing_information="başka bilgi")
        result = self.sessions.continue_search(body["session"]["id"], bridge)
        self.valid(result)
        self.assertEqual(result["session"]["stop_reason"], "repeated_sources")
        self.assertEqual(len(result["evidence_sources"]), 5)
        self.assertTrue(all(len(s["observations"]) == 2 for s in result["evidence_sources"]))

    def test_aggregate_keeps_each_query_qa_and_live_file_status_separate(self):
        body = self.start()
        changed_source = body["results"][1]
        Path(changed_source["path"]).write_text("Live file changed after the first search.", encoding="utf-8")
        self.qa.margin = -1.
        result = self.sessions.continue_search(body["session"]["id"], self.bridge(body, missing_information="başka bilgi"))
        self.valid(result)
        aggregate = next(s for s in result["evidence_sources"] if s["source_id"] == changed_source["source_id"])
        first, second = [item["result"] for item in aggregate["observations"]]
        self.assertEqual(first["qa"]["status"], "sufficient_evidence")
        self.assertEqual(second["qa"]["status"], "insufficient_evidence")
        self.assertEqual(first["source_status"], "current")
        self.assertEqual(second["source_status"], "changed")
        self.assertNotIn("qa", aggregate)
        self.assertNotIn("source_status", aggregate)
        self.assertIsNotNone(result["trace"]["steps"][0]["response"]["best_answer"])
        self.assertIsNone(result["best_answer"])

    def test_single_search_budget_and_invalid_budget(self):
        body = self.start(max_searches=1)
        self.assertEqual(body["session"]["stop_reason"], "search_budget_exhausted")
        for value in (0, 3, True, "2"):
            self.error("INVALID_ARGUMENTS", lambda: self.start(max_searches=value))

    def test_failed_and_interrupted_attempts_remain_counted(self):
        for failure in (SourceSearchError("MODEL_LOAD_FAILED", "Fixture failed"), TimeoutError("Fixture timeout"), KeyboardInterrupt()):
            body = self.start()
            sid = body["session"]["id"]
            with patch.object(self.engine, "search", side_effect=failure):
                if isinstance(failure, KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        self.sessions.continue_search(sid, self.bridge(body))
                    result = self.sessions.get(sid)
                else:
                    result = self.sessions.continue_search(sid, self.bridge(body))
            self.valid(result)
            self.assertEqual(result["session"]["search_count"], 2)
            self.assertEqual(result["session"]["status"], "failed")
            self.assertEqual(result["trace"]["steps"][1]["status"], "failed")
            self.assertIsNone(result["trace"]["steps"][1]["response"])
            self.assertEqual(result["answer_query"], body["answer_query"])
            self.error("SESSION_FINISHED", lambda: self.sessions.continue_search(sid, self.bridge(body)))

    def test_concurrent_followups_reserve_only_one_attempt(self):
        body = self.start()
        sid, bridge = body["session"]["id"], self.bridge(body)
        entered, release = threading.Event(), threading.Event()
        original = self.engine.search
        def blocking(*args, **kwargs):
            entered.set()
            if not release.wait(10): raise TimeoutError("test gate")
            return original(*args, **kwargs)
        results = []
        with patch.object(self.engine, "search", side_effect=blocking):
            worker = threading.Thread(target=lambda: results.append(self.sessions.continue_search(sid, bridge)))
            worker.start()
            try:
                self.assertTrue(entered.wait(5))
                pending = self.sessions.get(sid)
                self.valid(pending)
                self.assertEqual(pending["session"]["search_count"], 2)
                self.assertEqual(pending["session"]["status"], "pending")
                self.error("SESSION_BUSY", lambda: self.sessions.continue_search(sid, bridge))
                self.error("SESSION_BUSY", lambda: self.sessions.finish(sid, decision="sufficient", reason="Premature"))
            finally:
                release.set()
                worker.join(10)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(self.qa.calls), 2)
        self.valid(results[0])

    def test_physical_freshness_and_declared_validity_are_separate(self):
        sidecar = {"schema_version": 1, "documents": {"a0.md": {"document_date": "2026-01-01", "valid_from": "2027-01-01"}}}
        (self.archive / ".kaynak-arama-metadata.json").write_text(json.dumps(sidecar), encoding="utf-8")
        service.update_index(self.archive, self.index, encoder=self.encoder)
        body = self.engine.search("Ayşe?", as_of="2026-12-12")
        Draft202012Validator(self.schema["search"]).validate(body)
        source = body["results"][0]
        self.assertEqual(source["source_status"], "current")
        self.assertEqual(source["validity"]["status"], "future")
        Path(source["path"]).write_text("Changed", encoding="utf-8")
        live = self.engine.search("Ayşe?", as_of="2026-12-12")
        self.assertEqual(live["results"][0]["source_status"], "changed")
        self.assertEqual(live["results"][0]["validity"]["status"], "future")
        Path(source["path"]).unlink()
        self.assertEqual(self.engine.search("Ayşe?", as_of="2026-12-12")["results"][0]["source_status"], "missing")
        (self.archive / ".kaynak-arama-metadata.json").unlink()
        self.assertEqual(self.engine.search("Ayşe?", as_of="2026-12-12")["index_metadata"]["status"], "changed")
        historical = self.engine.search("Ayşe?", as_of="2027-01-01")
        self.assertEqual(historical["results"][0]["validity"]["status"], "active")

    def test_invalid_date_is_rejected_before_encoder_or_qa(self):
        for value in ("2026-02-30", "yesterday", True):
            self.error("INVALID_ARGUMENTS", lambda: self.engine.search("Q", as_of=value))
            self.error("INVALID_ARGUMENTS", lambda: self.sessions.start("Q", as_of=value))
        self.assertEqual(self.qa.calls, [])

    def test_strict_nested_contracts_and_unknown_assessment_citation(self):
        body = self.start()
        for mutate in (lambda b: b["results"][0]["validity"].pop("as_of"),
                       lambda b: b["trace"]["steps"][0].update(query=17)):
            broken = deepcopy(body)
            mutate(broken)
            with self.assertRaises(ValidationError): self.valid(broken)
        self.error("INVALID_ARGUMENTS", lambda: self.sessions.finish(body["session"]["id"], decision="sufficient", reason="Claim", source_ids=["0" * 64]))

    def test_import_and_read_have_no_model_or_numpy_dependency(self):
        script = "import sys; from kaynak_arama.evidence.sessions import SearchSessions; from kaynak_arama.evidence.search import E03Search; " \
                 "s=SearchSessions(E03Search(sys.argv[1], 'missing')); s.read_source(sys.argv[2]); assert not {'torch','transformers','numpy'} & sys.modules.keys()"
        source = self.engine.search("Q")["results"][0]["source_id"]
        done = subprocess.run([sys.executable, "-B", "-c", script, str(self.index), source], capture_output=True, text=True, timeout=15)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((self.index.parent / "search-sessions").exists())


if __name__ == "__main__":
    unittest.main()
