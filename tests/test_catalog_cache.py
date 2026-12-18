"""Tests for model-free CatalogCache and cached read_source integrity."""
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

import anyio
from mcp import Client

from kaynak_arama import index, mcp_server, service
from kaynak_arama.errors import SourceSearchError


class DummyEncoder:
    spec = {
        "repo": "fixture/encoder",
        "revision": "1",
        "backend": "fixture",
        "dimension": 3,
        "native_max_tokens": 128,
        "pooling": "mean",
        "normalize_embeddings": True,
        "device": "cpu",
        "weights_dtype": "float32",
        "trust_remote_code": False,
        "query_prefix": "query: ",
        "document_prefix": "passage: ",
    }

    def encode(self, texts, role="document"):
        return [[1.0, 0.0, 0.0] for _ in texts]


class IdleWorker:
    def __init__(self):
        self.search_calls = 0
        self.closed = False

    def search(self, query):
        self.search_calls += 1
        raise AssertionError("read_source must not call worker.search")

    def close(self):
        self.closed = True


class CatalogCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kaynak-catalog-cache-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        (self.archive / "note.md").write_text("# Baslik\nIlk icerik.\n", encoding="utf-8", newline="\n")
        (self.archive / "other.txt").write_text("Ikinci belge.\n", encoding="utf-8", newline="\n")
        self.index_dir = self.base / "index"
        self.encoder = DummyEncoder()
        service.build_index(self.archive, self.index_dir, encoder=self.encoder)
        self.note_id = hashlib.sha256(b"note.md").hexdigest()
        self.other_id = hashlib.sha256(b"other.txt").hexdigest()

    def test_catalog_cache_reuses_verified_snapshot_across_reads(self):
        cache = service.CatalogCache()
        real_read_snapshot = service.read_snapshot
        with patch.object(service, "read_snapshot", wraps=real_read_snapshot) as spy:
            first = service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
            second = service.read_source(self.index_dir, self.other_id, catalog_cache=cache)
            third = service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
        self.assertEqual(spy.call_count, 1)
        self.assertEqual(first["status"], "current")
        self.assertEqual(second["status"], "current")
        self.assertEqual(third["status"], "current")
        self.assertEqual(first["text"], "# Baslik\nIlk icerik.\n")

    def test_read_source_accepts_explicit_snapshot_without_rereading(self):
        snap = index.read_snapshot(self.index_dir, with_vectors=False)
        with patch.object(service, "read_snapshot", side_effect=AssertionError("should not reread")):
            body = service.read_source(self.index_dir, self.note_id, snapshot=snap)
        self.assertEqual(body["status"], "current")
        self.assertEqual(body["relative_path"], "note.md")

    def test_catalog_cache_invalidates_after_update_index(self):
        cache = service.CatalogCache()
        first = service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
        self.assertEqual(first["status"], "current")

        added_text = "# Yeni\r\nEklenen not.\r\n"
        (self.archive / "added.md").write_bytes(added_text.encode("utf-8"))
        (self.archive / "note.md").write_text("# Baslik\nGuncellenmis icerik.\n", encoding="utf-8", newline="\n")
        service.update_index(self.archive, self.index_dir, encoder=self.encoder)

        added_id = hashlib.sha256(b"added.md").hexdigest()
        added = service.read_source(self.index_dir, added_id, catalog_cache=cache)
        updated = service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
        self.assertEqual(added["status"], "current")
        self.assertEqual(added["text"], added_text)
        self.assertEqual(updated["status"], "current")
        self.assertNotEqual(updated["indexed_sha256"], first["indexed_sha256"])

    def test_damaged_vectors_after_cached_read_are_detected(self):
        cache = service.CatalogCache()
        first = service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
        self.assertEqual(first["status"], "current")

        conn = sqlite3.connect(self.index_dir / "index.sqlite3")
        try:
            conn.execute("UPDATE vectors SET value=?", (b"damaged",))
            conn.commit()
        finally:
            conn.close()

        with self.assertRaises(SourceSearchError) as ctx:
            service.read_source(self.index_dir, self.note_id, catalog_cache=cache)
        self.assertEqual(ctx.exception.code, "INDEX_CORRUPT")

    def test_catalog_cache_never_imports_numpy_or_torch(self):
        probe = """
import json, sys
from kaynak_arama import service
index_dir, source_id = sys.argv[1], sys.argv[2]
cache = service.CatalogCache()
a = service.read_source(index_dir, source_id, catalog_cache=cache)
b = service.read_source(index_dir, source_id, catalog_cache=cache)
heavy = sorted(m for m in ("numpy", "torch", "transformers", "tokenizers", "safetensors") if m in sys.modules)
print(json.dumps({"statuses": [a["status"], b["status"]], "heavy": heavy}))
"""
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        proc = subprocess.run(
            [sys.executable, "-B", "-c", probe, str(self.index_dir), self.note_id],
            capture_output=True, text=True, check=True, env=env,
        )
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["statuses"], ["current", "current"])
        self.assertEqual(payload["heavy"], [])

    def test_snapshot_cache_reuses_verified_snapshot_across_consecutive_loads(self):
        cache = service.SnapshotCache()
        real_read_snapshot = service.read_snapshot
        with patch.object(service, "read_snapshot", wraps=real_read_snapshot) as spy:
            first = cache.get_or_load(self.index_dir)
            second = cache.get_or_load(self.index_dir)
        self.assertIs(first, second)
        self.assertEqual(spy.call_count, 1)

    def test_mcp_server_uses_catalog_cache_and_detects_update_and_corruption(self):
        async def run():
            worker = IdleWorker()
            server = mcp_server.get_server(self.index_dir, worker=worker)
            real_read_snapshot = service.read_snapshot
            with patch.object(service, "read_snapshot", wraps=real_read_snapshot) as spy:
                async with Client(server) as client:
                    r1 = await client.call_tool("read_source", {"source_id": self.note_id})
                    r2 = await client.call_tool("read_source", {"source_id": self.other_id})
                    self.assertFalse(r1.is_error)
                    self.assertFalse(r2.is_error)
                    self.assertEqual(spy.call_count, 1)

                    (self.archive / "added.md").write_text("Yeni MCP belgesi.\n", encoding="utf-8")
                    service.update_index(self.archive, self.index_dir, encoder=self.encoder)
                    calls_after_update = spy.call_count
                    added_id = hashlib.sha256(b"added.md").hexdigest()
                    r3 = await client.call_tool("read_source", {"source_id": added_id})
                    self.assertFalse(r3.is_error)
                    self.assertEqual(spy.call_count, calls_after_update + 1)

                    conn = sqlite3.connect(self.index_dir / "index.sqlite3")
                    try:
                        conn.execute("UPDATE vectors SET value=?", (b"corrupt",))
                        conn.commit()
                    finally:
                        conn.close()
                    r4 = await client.call_tool("read_source", {"source_id": self.note_id})
                    self.assertTrue(r4.is_error)
                    self.assertEqual(r4.structured_content["error"]["code"], "INDEX_CORRUPT")
            self.assertEqual(worker.search_calls, 0)
            self.assertTrue(worker.closed)

        anyio.run(run)


if __name__ == "__main__":
    unittest.main()
