"""Independent public-API checks for iteration 1, using a labelled fake encoder.

These tests do not establish E5 quality, MCP behaviour, clean installation,
Windows support, or completion of the full K01-K22 acceptance matrix.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from jsonschema import Draft202012Validator
import numpy as np

from kaynak_arama.errors import SourceSearchError
from kaynak_arama.service import build_index, read_source, search_sources, update_index


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = {
    name: Draft202012Validator(json.loads(
        (ROOT / "schemas" / f"{name}.schema.json").read_text(encoding="utf-8")))
    for name in ("search_sources.output", "read_source.output", "error")
}


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


class FixtureEncoder:
    """Controlled vectors for functional checks; this is NOT an E5 model."""

    def __init__(self):
        self.spec = {"repo": "test/contract-fixture-not-e5", "revision": "v1",
                     "backend": "fixture", "dimension": 4}
        self.calls = []
        self.fail_documents = False

    def encode(self, texts, role="document"):
        texts = list(texts)
        self.calls.append((role, tuple(texts)))
        if role == "document" and self.fail_documents:
            raise RuntimeError("Injected document-encoding failure")
        rows = []
        for text in texts:
            if role == "query" or "strong" in text:
                rows.append([1.0, 0.0, 0.0, 0.0])
            elif "medium" in text:
                rows.append([0.8, 0.6, 0.0, 0.0])
            elif "weak" in text:
                rows.append([0.0, 1.0, 0.0, 0.0])
            else:
                rows.append([0.5, 0.5, 0.5, 0.5])
        return np.asarray(rows, dtype=np.float32).reshape((-1, 4))

    @property
    def documents_encoded(self):
        return sum(len(texts) for role, texts in self.calls if role == "document")


class ContractAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory(prefix="kaynak-contract-")
        self.addCleanup(self.workspace.cleanup)
        self.base = Path(self.workspace.name)
        self.archive = self.base / "archive"
        self.archive.mkdir()
        self.index = self.base / "index"
        self.encoder = FixtureEncoder()

    def write(self, relative, content):
        path = self.archive / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
        return path

    def build(self, **settings):
        return build_index(self.archive, self.index, encoder=self.encoder,
                           settings=settings or None)

    def search(self, query="source"):
        return search_sources(self.index, query, encoder=self.encoder)

    def assert_error(self, expected_code, operation, *args, **kwargs):
        with self.assertRaises(SourceSearchError) as raised:
            operation(*args, **kwargs)
        payload = raised.exception.to_dict()
        SCHEMAS["error"].validate(payload)
        self.assertEqual(payload["schema_version"], "1.0")
        self.assertEqual(payload["status"], "error")
        self.assertEqual(payload["error"]["code"], expected_code)
        self.assertIsInstance(payload["error"]["message"], str)
        self.assertIsInstance(payload["error"]["retryable"], bool)

    def assert_search_contract(self, result):
        SCHEMAS["search_sources.output"].validate(result)
        self.assertEqual(result["schema_version"], "1.0")
        self.assertIn(result["status"], {"ok", "empty_archive"})
        self.assertRegex(result["snapshot_id"], r"^[a-f0-9]{64}$")
        self.assertIsInstance(result["warnings"], list)
        rows = result["results"]
        self.assertLessEqual(len(rows), 5)
        self.assertEqual([row["rank"] for row in rows], list(range(1, len(rows) + 1)))
        self.assertEqual(len({row["source_id"] for row in rows}), len(rows))
        for row in rows:
            relative = row["relative_path"]
            self.assertEqual(row["source_id"], sha256(relative.encode("utf-8")))
            path = Path(row["path"])
            self.assertTrue(path.is_absolute())
            self.assertEqual(path.resolve(), (self.archive / relative).resolve())
            self.assertTrue(path.resolve().is_relative_to(self.archive.resolve()))
            self.assertTrue(math.isfinite(row["score"]))
            self.assertIn(row["match_status"], {"candidate", "weak", "uncalibrated"})
            self.assertRegex(row["content_sha256"], r"^[a-f0-9]{64}$")
            self.assertLess(row["start"], row["end"])
            self.assertIsInstance(row["exact_matches"], list)
        self.assertEqual(result["status"], "ok" if rows else "empty_archive")

    def assert_current_evidence(self, result):
        self.assert_search_contract(result)
        for row in result["results"]:
            payload = Path(row["path"]).read_bytes()
            text = payload.decode("utf-8")
            self.assertEqual(row["content_sha256"], sha256(payload))
            self.assertEqual(text[row["start"]:row["end"]], row["excerpt"])
            for match in row["exact_matches"]:
                self.assertGreaterEqual(match["start"], 0)
                self.assertGreater(match["end"], match["start"])
                self.assertEqual(text[match["start"]:match["end"]], match["text"])

    def child_environment(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        env["PYTHONPATH"] = os.pathsep.join([
            str(ROOT / "src"), str(ROOT / "tests"), env.get("PYTHONPATH", "")])
        return env

    def run_child(self, code, *args):
        completed = subprocess.run([sys.executable, "-B", "-c", code, *map(str, args)],
                                   env=self.child_environment(), capture_output=True,
                                   text=True, timeout=30)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        return json.loads(completed.stdout)

    def test_unicode_crlf_evidence_and_fewer_than_five_sources(self):
        payload = "Başlık 🚀\r\nİstanbul ve ığüşöç.\r\nKarar SQLite.\r\n".encode("utf-8")
        self.write("Türkçe/karar.md", payload)
        self.write("english.txt", "The storage decision is SQLite.\n")
        self.build()
        result = self.search("İstanbul")
        self.assert_current_evidence(result)
        self.assertEqual(len(result["results"]), 2)
        source_id = sha256("Türkçe/karar.md".encode("utf-8"))
        row = next(row for row in result["results"] if row["source_id"] == source_id)
        self.assertTrue(any(match["text"] == "İstanbul" for match in row["exact_matches"]))
        source = read_source(self.index, source_id)
        SCHEMAS["read_source.output"].validate(source)
        self.assertEqual(source["status"], "current")
        self.assertEqual(source["text"].encode("utf-8"), payload)
        self.assertEqual(source["indexed_sha256"], sha256(payload))
        self.assertEqual(source["current_sha256"], sha256(payload))

    def test_unicode_offsets_after_emoji_and_crlf_are_code_points(self):
        text = "🚀 Başlık\r\nİstanbul ve\r\nstrong karar\r\n"
        self.write("kanıt.md", text)
        self.build(chunk_words=2, chunk_overlap=0)
        result = self.search("karar")
        self.assert_current_evidence(result)
        row = result["results"][0]
        self.assertEqual(row["excerpt"], "strong karar")
        self.assertEqual(row["start"], text.index("strong"))
        self.assertEqual(row["end"], text.index("strong") + len("strong karar"))
        self.assertNotEqual(row["start"], len(text[:row["start"]].encode("utf-8")))
        self.assertEqual(row["exact_matches"], [{"text": "karar",
                         "start": text.index("karar"), "end": text.index("karar") + 5}])

    def test_distinct_top_five_sources_and_equal_score_path_order(self):
        self.write("a.md", " ".join(["strong"] * 20))
        for filename in ["f.md", "d.md", "b.md", "e.md", "c.md"]:
            self.write(filename, "strong strong")
        self.build(chunk_words=2, chunk_overlap=0)
        result = self.search()
        self.assert_current_evidence(result)
        self.assertEqual([row["relative_path"] for row in result["results"]],
                         ["a.md", "b.md", "c.md", "d.md", "e.md"])
        self.assertEqual(result["results"][0]["start"], 0)

    def test_equal_scores_follow_unicode_relative_path_order(self):
        paths = ["Ω.md", "z.md", "İ.md", "ä.md", "nested/b.md", "a.md"]
        for path in paths:
            self.write(path, "strong tie")
        self.build()
        result = self.search()
        self.assert_current_evidence(result)
        self.assertEqual([row["relative_path"] for row in result["results"]], sorted(paths)[:5])
        self.assertEqual(self.search(), result)

    def test_maximum_chunk_score_determines_file_rank(self):
        self.write("a.md", "weak weak strong strong")
        self.write("b.md", "medium medium")
        self.write("c.md", "weak weak")
        self.build(chunk_words=2, chunk_overlap=0)
        result = self.search()
        self.assert_current_evidence(result)
        self.assertEqual([row["relative_path"] for row in result["results"]],
                         ["a.md", "b.md", "c.md"])
        self.assertEqual(result["results"][0]["excerpt"], "strong strong")
        self.assertEqual(result["results"][0]["start"], len("weak weak "))
        self.assertAlmostEqual(result["results"][0]["score"], 1.0, places=6)

    def test_weak_score_is_marked_without_hiding_candidate(self):
        self.write("weak.md", "weak weak")
        self.build(weak_threshold=0.5)
        result = self.search()
        self.assert_current_evidence(result)
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["match_status"], "weak")

    def test_persisted_search_is_reproducible_without_source_reencoding(self):
        self.write("a.md", "strong strong")
        self.write("b.txt", "medium medium")
        self.build()
        encoded_at_build = self.encoder.documents_encoded
        first = self.search()
        reloaded_encoder = FixtureEncoder()
        second = search_sources(self.index, "source", encoder=reloaded_encoder)
        self.assertEqual(first, second)
        self.assertEqual(self.encoder.documents_encoded, encoded_at_build)
        self.assertEqual(reloaded_encoder.documents_encoded, 0)
        self.assertEqual([role for role, _ in reloaded_encoder.calls], ["query"])

        # A new interpreter cannot retain an in-memory snapshot or encoder.
        code = """
import json, sys
from test_contract_acceptance import FixtureEncoder
from kaynak_arama.service import search_sources
encoder = FixtureEncoder()
result = search_sources(sys.argv[1], 'source', encoder=encoder)
print(json.dumps({'result': result, 'document_calls': encoder.documents_encoded,
                  'roles': [role for role, texts in encoder.calls]}, ensure_ascii=False))
"""
        child = self.run_child(code, self.index)
        self.assertEqual(child["result"], first)
        self.assertEqual(child["document_calls"], 0)
        self.assertEqual(child["roles"], ["query"])

    def test_empty_archive_and_invalid_requests_are_explicit(self):
        self.build()
        result = self.search()
        self.assert_search_contract(result)
        self.assertEqual(result["status"], "empty_archive")
        self.assertEqual(result["results"], [])
        for invalid in ["", " \t\r\n", None, 12, ["text"]]:
            with self.subTest(query=invalid):
                self.assert_error("INVALID_QUERY", search_sources, self.index,
                                  invalid, encoder=self.encoder)
        self.assert_error("INDEX_NOT_FOUND", search_sources,
                          self.base / "missing-index", "source", encoder=self.encoder)
        self.assert_error("INVALID_SOURCE_ID", read_source, self.index, "../outside.md")
        self.assert_error("SOURCE_NOT_FOUND", read_source, self.index, "0" * 64)

    def test_empty_source_is_readable_but_is_not_a_search_candidate(self):
        self.write("empty.md", b"")
        summary = self.build()
        self.assertEqual((summary["documents"], summary["chunks"]), (1, 0))
        self.assertEqual(self.encoder.documents_encoded, 0)
        with mock.patch("kaynak_arama.encoder.get_encoder",
                        side_effect=AssertionError("Empty archive loaded an encoder")):
            result = search_sources(self.index, "source")
            source = read_source(self.index, sha256(b"empty.md"))
        self.assert_search_contract(result)
        self.assertEqual(result["status"], "empty_archive")
        SCHEMAS["read_source.output"].validate(source)
        self.assertEqual(source["status"], "current")
        self.assertEqual(source["text"], "")
        self.assertEqual(source["indexed_sha256"], sha256(b""))
        self.assertEqual(source["current_sha256"], sha256(b""))

    def test_original_query_and_semantic_candidate_without_literal_match(self):
        self.write("note.md", "strong storage decision")
        self.build()
        self.encoder.calls.clear()
        query = " \t unrelated question \r\n"
        result = self.search(query)
        self.assert_current_evidence(result)
        self.assertEqual(result["query"], query)
        self.assertEqual(self.encoder.calls, [("query", ("unrelated question",))])
        self.assertTrue(any("whitespace" in warning for warning in result["warnings"]))
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["results"][0]["exact_matches"], [])
        self.assertEqual(result["results"][0]["match_status"], "uncalibrated")

    def test_search_uses_last_snapshot_until_manual_update(self):
        path = self.write("note.md", "strong original")
        self.build()
        before = self.search()
        source_id = before["results"][0]["source_id"]
        path.write_bytes(b"medium changed")
        self.assertEqual(self.search(), before)
        current = read_source(self.index, source_id)
        SCHEMAS["read_source.output"].validate(current)
        self.assertEqual(current["status"], "changed")
        self.assertEqual(current["indexed_sha256"], before["results"][0]["content_sha256"])
        self.assertNotEqual(current["current_sha256"], current["indexed_sha256"])
        self.assertEqual(current["text"], "medium changed")
        update_index(self.archive, self.index, encoder=self.encoder)
        after = self.search()
        self.assert_current_evidence(after)
        self.assertNotEqual(after["snapshot_id"], before["snapshot_id"])
        self.assertEqual(after["results"][0]["source_id"], source_id)
        self.assertEqual(after["results"][0]["excerpt"], current["text"])

    def test_active_update_keeps_old_snapshot_and_rejects_second_writer(self):
        self.write("note.md", "strong original")
        self.build()
        before = self.search()
        self.write("note.md", "medium changed")
        entered, release = threading.Event(), threading.Event()
        results, failures = [], []

        class BlockingEncoder(FixtureEncoder):
            def encode(self, texts, role="document"):
                if role == "document":
                    entered.set()
                    if not release.wait(timeout=10):
                        raise AssertionError("Acceptance test did not release the writer")
                return super().encode(texts, role=role)

        def run_update():
            try:
                results.append(update_index(self.archive, self.index, encoder=BlockingEncoder()))
            except BaseException as exc:
                failures.append(exc)

        writer = threading.Thread(target=run_update, daemon=True)
        writer.start()
        try:
            self.assertTrue(entered.wait(timeout=10), "Writer did not reach encoding")
            self.assertEqual(self.search(), before)
            self.assert_error("INDEX_BUSY", update_index, self.archive, self.index,
                              encoder=FixtureEncoder())
            self.assertEqual(self.search(), before)
        finally:
            release.set()
            writer.join(timeout=15)
        self.assertFalse(writer.is_alive(), "Writer did not finish")
        self.assertEqual(failures, [])
        self.assertEqual(len(results), 1)
        after = self.search()
        self.assert_current_evidence(after)
        self.assertNotEqual(after["snapshot_id"], before["snapshot_id"])
        fresh_index = self.base / "fresh-concurrent"
        build_index(self.archive, fresh_index, encoder=FixtureEncoder())
        self.assertEqual(after, search_sources(fresh_index, "source", encoder=FixtureEncoder()))

    def test_corrupt_index_fails_instead_of_returning_a_success(self):
        self.index.mkdir()
        (self.index / "index.sqlite3").write_bytes(b"not a SQLite index\x00\xff")
        self.assert_error("INDEX_CORRUPT", search_sources, self.index, "source",
                          encoder=self.encoder)
        self.assert_error("INDEX_CORRUPT", read_source, self.index, "0" * 64)

    def test_hidden_output_and_outside_symlinks_are_not_indexed_or_read(self):
        self.write("visible.md", "strong strong")
        self.write("ignored.pdf", b"outside format")
        self.write(".hidden/secret.md", "strong secret")
        self.write(".index/generated.md", "strong generated")
        outside = self.base / "outside.md"
        outside.write_text("strong outside", encoding="utf-8")
        outside_folder = self.base / "outside-folder"
        outside_folder.mkdir()
        (outside_folder / "secret.md").write_text("strong secret", encoding="utf-8")
        (self.archive / "linked.md").symlink_to(outside)
        (self.archive / "linked-dir").symlink_to(outside_folder, target_is_directory=True)
        summary = self.build()
        result = self.search()
        self.assertEqual([row["relative_path"] for row in result["results"]], ["visible.md"])
        self.assert_current_evidence(result)
        excluded = {row["relative_path"] for row in summary["excluded"]}
        self.assertTrue({"ignored.pdf", ".hidden", ".index", "linked.md", "linked-dir"} <= excluded)
        self.assert_error("SOURCE_NOT_FOUND", read_source, self.index, sha256(b"linked.md"))

        # Replacing an indexed regular file with an external link must not leak it.
        source_id = result["results"][0]["source_id"]
        (self.archive / "visible.md").unlink()
        (self.archive / "visible.md").symlink_to(outside)
        self.assert_error("SOURCE_UNREADABLE", read_source, self.index, source_id)

    def test_own_visible_index_directory_is_excluded_from_archive(self):
        self.write("source.md", "strong real source")
        self.index = self.archive / "runtime-index"
        self.index.mkdir()
        (self.index / "generated.md").write_text("strong generated output", encoding="utf-8")
        summary = self.build()
        self.assertIn({"relative_path": "runtime-index", "reason": "index"}, summary["excluded"])
        self.assertEqual([row["relative_path"] for row in self.search()["results"]], ["source.md"])
        self.assert_error("SOURCE_NOT_FOUND", read_source, self.index,
                          sha256(b"runtime-index/generated.md"))

    def test_changed_and_missing_source_read_current_bytes_without_factory(self):
        path = self.write("note.md", "strong original\r\n")
        self.build()
        source_id = sha256(b"note.md")
        original_hash = sha256(path.read_bytes())
        changed_bytes = "İstanbul changed 🚀\r\n".encode("utf-8")
        with mock.patch("kaynak_arama.encoder.get_encoder",
                        side_effect=AssertionError("read_source loaded an encoder")):
            current = read_source(self.index, source_id)
            SCHEMAS["read_source.output"].validate(current)
            self.assertEqual(current["status"], "current")
            path.write_bytes(changed_bytes)
            changed = read_source(self.index, source_id)
            SCHEMAS["read_source.output"].validate(changed)
            self.assertEqual(changed["status"], "changed")
            self.assertEqual(changed["text"].encode("utf-8"), changed_bytes)
            self.assertEqual(changed["indexed_sha256"], original_hash)
            self.assertEqual(changed["current_sha256"], sha256(changed_bytes))
            path.unlink()
            missing = read_source(self.index, source_id)
            SCHEMAS["read_source.output"].validate(missing)
            self.assertEqual(missing["status"], "missing")
            self.assertIsNone(missing["text"])
            self.assertIsNone(missing["current_sha256"])
            self.assertEqual(missing["indexed_sha256"], original_hash)

    def test_read_source_in_fresh_process_imports_no_model_library(self):
        self.write("note.md", "strong source")
        self.build()
        code = """
import json, sys
from unittest import mock
from kaynak_arama import encoder
from kaynak_arama.service import read_source
with mock.patch.object(encoder.E5Encoder, '__init__', side_effect=AssertionError('model instantiated')):
    value = read_source(sys.argv[1], sys.argv[2])
assert value['status'] == 'current'
assert not {'torch', 'transformers', 'sentence_transformers'} & set(sys.modules)
print(json.dumps({'status': value['status'], 'text': value['text']}))
"""
        self.assertEqual(self.run_child(code, self.index, sha256(b"note.md")),
                         {"status": "current", "text": "strong source"})

    def test_updates_match_fresh_index_and_reuse_unchanged_vectors(self):
        self.write("keep.md", "strong unchanged")
        self.write("edit.md", "medium initial")
        self.build()
        encoded = self.encoder.documents_encoded
        before = self.search()
        update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(self.encoder.documents_encoded, encoded)
        self.assertEqual(self.search(), before)

        operations = [
            ("add", lambda: self.write("add.txt", "weak added")),
            ("body", lambda: self.write("edit.md", "strong changed body")),
            ("metadata", lambda: self.write("edit.md", "---\ntitle: changed\n---\nstrong changed body")),
            ("rename", lambda: (self.archive / "add.txt").rename(self.archive / "renamed.txt")),
            ("delete", lambda: (self.archive / "edit.md").unlink()),
        ]
        previous_encoded = self.encoder.documents_encoded
        for number, (name, operation) in enumerate(operations):
            with self.subTest(change=name):
                operation()
                update_index(self.archive, self.index, encoder=self.encoder)
                if name in {"rename", "delete"}:
                    self.assertEqual(self.encoder.documents_encoded, previous_encoded)
                else:
                    self.assertEqual(self.encoder.documents_encoded - previous_encoded, 1)
                previous_encoded = self.encoder.documents_encoded
                incremental = self.search()
                self.assert_current_evidence(incremental)
                fresh_index = self.base / f"fresh-{number}"
                fresh_encoder = FixtureEncoder()
                build_index(self.archive, fresh_index, encoder=fresh_encoder)
                fresh = search_sources(fresh_index, "source", encoder=fresh_encoder)
                self.assertEqual(incremental["results"], fresh["results"])
                self.assertEqual(incremental["warnings"], fresh["warnings"])
        self.assertNotIn("edit.md", [row["relative_path"] for row in self.search()["results"]])
        self.assertNotIn("add.txt", [row["relative_path"] for row in self.search()["results"]])

    def test_changed_source_reuses_its_unchanged_chunk(self):
        self.write("note.md", "strong stable medium editable")
        self.write("other.md", "medium separate")
        self.build(chunk_words=2, chunk_overlap=0)
        self.encoder.calls.clear()
        self.write("note.md", "strong stable weak altered")
        update_index(self.archive, self.index, encoder=self.encoder)
        documents = [text for role, texts in self.encoder.calls if role == "document" for text in texts]
        self.assertEqual(documents, ["weak altered"])
        result = self.search()
        self.assert_current_evidence(result)
        self.assertEqual([role for role, _ in self.encoder.calls], ["document", "query"])

    def test_invalid_utf8_is_not_silently_accepted_as_source_text(self):
        path = self.write("note.md", "strong original")
        self.build()
        before = self.search()
        path.write_bytes(b"not UTF-8: \xff\xfe")
        self.assert_error("SOURCE_UNREADABLE", read_source, self.index, sha256(b"note.md"))
        self.assert_error("SOURCE_UNREADABLE", update_index, self.archive, self.index,
                          encoder=self.encoder)
        self.assertEqual(self.search(), before)

    def test_failed_update_preserves_previous_valid_snapshot(self):
        self.write("note.md", "strong original")
        self.build()
        before = self.search()
        self.write("note.md", "medium changed")
        self.encoder.fail_documents = True
        self.assert_error("UPDATE_FAILED", update_index, self.archive, self.index,
                          encoder=self.encoder)
        self.encoder.fail_documents = False
        after = self.search()
        self.assertEqual(before, after)
        stale = read_source(self.index, sha256(b"note.md"))
        self.assertEqual(stale["status"], "changed")
        self.assertEqual(stale["indexed_sha256"], sha256(b"strong original"))
        update_index(self.archive, self.index, encoder=self.encoder)
        self.assert_current_evidence(self.search())
        self.assertEqual(read_source(self.index, sha256(b"note.md"))["status"], "current")


if __name__ == "__main__":
    unittest.main()
