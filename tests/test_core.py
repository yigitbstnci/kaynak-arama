"""Focused persistence and failure tests with an explicitly synthetic encoder.

No E5 inference, quality claim, model download, or platform acceptance happens
here. A subprocess exits during an uncommitted write to exercise crash recovery.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot
from kaynak_arama.service import build_index, read_source, search_sources, update_index


class RecordingEncoder:
    def __init__(self):
        self.spec = {"repo": "test/core-not-e5", "revision": "1", "dimension": 3,
                     "native_max_tokens": 512}
        self.calls = []
        self.last_truncated = 0
        self.on_documents = None

    def encode(self, texts, role="document"):
        texts = list(texts)
        self.calls.append((role, texts))
        if role == "document" and self.on_documents:
            self.on_documents()
        return [[1.0, 0.0, 0.0] for _ in texts]


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="kaynak-core-")
        self.addCleanup(self.folder.cleanup)
        self.base = Path(self.folder.name)
        self.archive = self.base / "archive"
        self.archive.mkdir()
        self.index = self.base / "index"
        self.encoder = RecordingEncoder()
        (self.archive / "note.md").write_bytes("Eski kaynak 🚀\r\n".encode("utf-8"))
        build_index(self.archive, self.index, encoder=self.encoder)

    def search(self):
        return search_sources(self.index, "kaynak", encoder=self.encoder)

    def assert_code(self, code, operation, *args, **kwargs):
        with self.assertRaises(SourceSearchError) as error:
            operation(*args, **kwargs)
        self.assertEqual(error.exception.code, code)

    def store_state(self, state):
        connection = sqlite3.connect(self.index / "index.sqlite3")
        try:
            connection.execute("UPDATE metadata SET value=? WHERE key='state'", (json.dumps(state),))
            connection.commit()
        finally:
            connection.close()

    def database_dump(self):
        connection = sqlite3.connect(self.index / "index.sqlite3")
        try:
            return list(connection.iterdump())
        finally:
            connection.close()

    def install_legacy_tables(self):
        state = read_snapshot(self.index)["state"]
        state["format_version"] = 0
        self.store_state(state)
        connection = sqlite3.connect(self.index / "index.sqlite3")
        try:
            connection.execute("DROP TABLE documents")
            connection.execute("CREATE TABLE documents (legacy_text TEXT NOT NULL)")
            connection.execute("INSERT INTO documents VALUES('legacy source')")
            connection.execute("DROP TABLE vectors")
            connection.execute("CREATE TABLE vectors (legacy_vector BLOB NOT NULL)")
            connection.execute("INSERT INTO vectors VALUES(?)", (b"legacy vector",))
            connection.commit()
        finally:
            connection.close()

    def test_writer_lock_preserves_available_reader_and_rejects_second_writer(self):
        before = self.search()
        connection = sqlite3.connect(self.index / "index.sqlite3", timeout=0)
        self.addCleanup(connection.close)
        connection.execute("BEGIN IMMEDIATE")
        self.assertEqual(self.search(), before)
        self.assert_code("INDEX_BUSY", update_index, self.archive, self.index, encoder=self.encoder)
        connection.rollback()
        self.assertEqual(self.search(), before)

    def test_reader_during_update_sees_previous_completed_snapshot(self):
        before = self.search()
        (self.archive / "note.md").write_text("Yeni kaynak", encoding="utf-8")
        observed = []
        self.encoder.on_documents = lambda: observed.append(self.search())
        update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(observed, [before])
        after = self.search()
        self.assertNotEqual(after["snapshot_id"], before["snapshot_id"])
        self.assertEqual(after["results"][0]["excerpt"], "Yeni kaynak")

    def test_process_exit_after_database_mutations_keeps_old_snapshot(self):
        before = self.search()
        (self.archive / "note.md").write_text("Yeni kaynak", encoding="utf-8")
        code = r'''
import json, os, sqlite3, sys
from kaynak_arama.service import update_index
real_connect = sqlite3.connect
class Connection:
    def __init__(self, wrapped):
        self.wrapped = wrapped
    def __getattr__(self, name):
        return getattr(self.wrapped, name)
    def execute(self, sql, *args, **kwargs):
        result = self.wrapped.execute(sql, *args, **kwargs)
        if sql.startswith("INSERT OR REPLACE INTO metadata"):
            os._exit(19)
        return result
sqlite3.connect = lambda *a, **kw: Connection(real_connect(*a, **kw))
class Encoder:
    spec = json.loads(sys.argv[3])
    def encode(self, texts, role="document"):
        return [[1.0, 0.0, 0.0] for _ in texts]
update_index(sys.argv[1], sys.argv[2], encoder=Encoder())
'''
        completed = subprocess.run(
            [sys.executable, "-B", "-c", code, str(self.archive), str(self.index),
             json.dumps(self.encoder.spec)], capture_output=True, text=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}, timeout=30)
        self.assertEqual(completed.returncode, 19, completed.stdout + completed.stderr)
        self.assertEqual(self.search(), before)
        self.assertEqual(read_source(self.index, hashlib.sha256(b"note.md").hexdigest())["status"], "changed")
        update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(self.search()["results"][0]["excerpt"], "Yeni kaynak")

    def test_unreadable_utf8_update_rolls_back_whole_snapshot(self):
        before = self.search()
        (self.archive / "good.txt").write_text("Yeni kaynak", encoding="utf-8")
        (self.archive / "bad.txt").write_bytes(b"\xff\xfe")
        self.assert_code("SOURCE_UNREADABLE", update_index, self.archive, self.index, encoder=self.encoder)
        self.assertEqual(self.search(), before)

    def test_invalid_embedding_update_rolls_back(self):
        before = self.search()
        (self.archive / "new.txt").write_text("New source", encoding="utf-8")
        self.encoder.encode = lambda texts, role="document": [[float("nan"), 0, 0] for _ in texts]
        self.assert_code("UPDATE_FAILED", update_index, self.archive, self.index, encoder=self.encoder)
        self.assertEqual(search_sources(self.index, "kaynak", encoder=RecordingEncoder()), before)

    def test_incompatible_encoder_does_not_reencode_sources_or_query(self):
        other = RecordingEncoder()
        other.spec["revision"] = "2"
        self.assert_code("INDEX_INCOMPATIBLE", search_sources, self.index, "kaynak", encoder=other)
        self.assert_code("INDEX_INCOMPATIBLE", update_index, self.archive, self.index, encoder=other)
        self.assertEqual(other.calls, [])

    def test_scan_policy_identity_is_persisted_and_validated(self):
        state = read_snapshot(self.index)["state"]
        self.assertEqual(state["schema_version"], "1.0")
        self.assertTrue(state["scan_policy"]["exclude_links_and_junctions"])
        state["scan_policy"]["version"] += 1
        connection = sqlite3.connect(self.index / "index.sqlite3")
        self.addCleanup(connection.close)
        connection.execute("UPDATE metadata SET value=? WHERE key='state'", (json.dumps(state),))
        connection.commit()
        self.assert_code("INDEX_INCOMPATIBLE", self.search)

    def test_incompatible_metadata_requires_explicit_rebuild_without_cache_reuse(self):
        for field, value in (("format_version", 0), ("schema_version", "0.9"),
                             ("scan_policy", None), ("scan_policy", {"version": 0})):
            with self.subTest(field=field, value=value):
                state = read_snapshot(self.index)["state"]
                if value is None:
                    del state[field]
                else:
                    state[field] = value
                self.store_state(state)
                self.encoder.calls.clear()
                self.assert_code("INDEX_INCOMPATIBLE", self.search)
                self.assert_code("INDEX_INCOMPATIBLE", read_source, self.index,
                                 hashlib.sha256(b"note.md").hexdigest())
                self.assert_code("INDEX_INCOMPATIBLE", update_index, self.archive, self.index,
                                 encoder=self.encoder)
                self.assertEqual(self.encoder.calls, [])
                result = build_index(self.archive, self.index, encoder=self.encoder)
                self.assertEqual(result["encoded_chunks"], 1)
                self.assertEqual(result["reused_chunks"], 0)
                self.assertEqual(self.search()["status"], "ok")

    def test_explicit_rebuild_recreates_legacy_tables_before_atomic_publication(self):
        self.install_legacy_tables()
        before = self.database_dump()
        observed = []
        self.encoder.on_documents = lambda: observed.append(self.database_dump())
        result = build_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(observed, [before])
        self.assertEqual(result["encoded_chunks"], 1)
        self.assertEqual(result["reused_chunks"], 0)
        self.assertEqual(self.search()["status"], "ok")
        self.assertEqual(read_source(self.index, hashlib.sha256(b"note.md").hexdigest())["status"], "current")
        self.assertNotEqual(self.database_dump(), before)

    def test_failed_rebuild_restores_legacy_schema_metadata_and_vectors(self):
        self.install_legacy_tables()
        before = self.database_dump()
        before_bytes = (self.index / "index.sqlite3").read_bytes()
        real_connect = sqlite3.connect
        late_write_attempts = []

        class FailingConnection:
            def __init__(self, wrapped):
                self.wrapped = wrapped

            def __getattr__(self, name):
                return getattr(self.wrapped, name)

            def execute(self, sql, *args, **kwargs):
                if sql.startswith("INSERT OR REPLACE INTO metadata"):
                    late_write_attempts.append(True)
                    raise sqlite3.OperationalError("synthetic failure after source/vector writes")
                return self.wrapped.execute(sql, *args, **kwargs)

        with patch("kaynak_arama.index.sqlite3.connect",
                   side_effect=lambda *a, **kw: FailingConnection(real_connect(*a, **kw))):
            self.assert_code("UPDATE_FAILED", build_index, self.archive, self.index,
                             encoder=self.encoder)
        self.assertEqual(late_write_attempts, [True])
        self.assertEqual(self.database_dump(), before)
        self.assertEqual((self.index / "index.sqlite3").read_bytes(), before_bytes)
        self.assert_code("INDEX_INCOMPATIBLE", self.search)

    def test_explicit_build_changes_encoder_without_reusing_old_representation(self):
        before = self.search()
        other = RecordingEncoder()
        other.spec["revision"] = "2"
        other.encode = lambda texts, role="document": [[float("nan"), 0, 0] for _ in texts]
        self.assert_code("MODEL_LOAD_FAILED", build_index, self.archive, self.index, encoder=other)
        self.assertEqual(self.search(), before)
        other.encode = RecordingEncoder.encode.__get__(other)
        result = build_index(self.archive, self.index, encoder=other)
        self.assertEqual(result["encoded_chunks"], 1)
        self.assertEqual(result["reused_chunks"], 0)
        self.assertEqual(read_snapshot(self.index)["state"]["encoder_spec"], other.spec)
        self.assert_code("INDEX_INCOMPATIBLE", self.search)
        self.assertEqual(search_sources(self.index, "kaynak", encoder=other)["status"], "ok")
        self.assertEqual(read_source(self.index, hashlib.sha256(b"note.md").hexdigest())["status"], "current")

    def test_damaged_vectors_are_rejected_by_model_free_reader(self):
        connection = sqlite3.connect(self.index / "index.sqlite3")
        self.addCleanup(connection.close)
        connection.execute("UPDATE vectors SET value=?", (b"damaged",))
        connection.commit()
        self.assert_code("INDEX_CORRUPT", read_source, self.index, hashlib.sha256(b"note.md").hexdigest())

    def test_query_preserves_original_and_records_trimming_and_limit(self):
        query = " \t kaynak \r\n"
        result = search_sources(self.index, query, encoder=self.encoder)
        self.assertEqual(result["query"], query)
        self.assertEqual(self.encoder.calls[-1], ("query", ["kaynak"]))
        self.assertTrue(any("whitespace" in warning for warning in result["warnings"]))
        self.assertTrue(any("512" in warning for warning in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
