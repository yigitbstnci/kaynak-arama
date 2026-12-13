"""Structural/metadata correctness checks; no quality benchmark or model inference."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from kaynak_arama import service
from kaynak_arama.chunking import contextual_chunks
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import read_snapshot
from kaynak_arama.source_metadata import document_metadata, normalize_metadata, validity_catalog


class Encoder:
    spec = {"repo": "test/context-fixture-not-e5", "revision": "1", "dimension": 2}
    def __init__(self): self.calls = []
    def encode(self, texts, role="document"):
        texts = list(texts)
        self.calls.append((role, texts))
        return [[1., 0.] for _ in texts]


class ContextMetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="context-meta-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        self.index = self.base / "index"
        self.encoder = Encoder()

    def chunks(self, text, path="note.md"):
        metadata, start, origins = document_metadata(text)
        return contextual_chunks(text, relative_path=path, metadata=metadata, body_start=start)

    def test_text_fallback_keeps_sixty_twelve_and_literal_offsets(self):
        text = " ".join(str(i) for i in range(1, 157))
        chunks = self.chunks(text, "note.txt")
        self.assertEqual([(c["text"].split()[0], c["text"].split()[-1]) for c in chunks], [("1", "60"), ("49", "108"), ("97", "156")])
        self.assertTrue(all(c["embedding_text"] == c["text"] for c in chunks))

    def test_heading_chain_follows_later_chunks_without_fabricating_quotes(self):
        text = "# Mira\r\n\r\n## Depolama\r\n\r\n" + " ".join("Türkçe🚀" + str(i) for i in range(140))
        chunks = self.chunks(text)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertEqual(chunk["context"]["heading_path"], ["Mira", "Depolama"] if chunk["start"] >= text.index("##") else ["Mira"])
            self.assertEqual(text[chunk["start"]:chunk["end"]], chunk["text"])
            self.assertTrue(chunk["embedding_text"].startswith(chunk["text"]))
        self.assertNotIn("# Mira", chunks[-1]["text"])
        self.assertIn("Mira", chunks[-1]["embedding_text"])

    def test_fenced_headings_ignored_and_setext_supported(self):
        text = "Project\n=======\n\n```python\n# not a heading\n```\n\nSection\n-------\nBody words.\n"
        values = self.chunks(text)
        self.assertTrue(any(c["context"]["heading_path"] == ["Project", "Section"] for c in values))
        self.assertFalse(any("not a heading" in c["context"]["heading_path"] for c in values))

    def test_crlf_is_not_mistaken_for_a_blank_paragraph(self):
        text = "\r\n".join(" ".join(str(i) for i in range(start, start + 10)) for start in range(0, 130, 10))
        chunks = self.chunks(text)
        self.assertEqual(len(chunks[0]["text"].split()), 60)
        self.assertEqual(chunks[1]["text"].split()[0], "48")

    def test_fence_with_trailing_code_does_not_close_or_invent_heading(self):
        text = "# Real\n```python\n```not a closing fence\n# Fake heading inside code\n```\nEnd."
        chunks = self.chunks(text)
        self.assertTrue(chunks)
        self.assertTrue(all(c["context"]["heading_path"] == ["Real"] for c in chunks))

    def test_empty_markdown_headings_do_not_invent_empty_context_labels(self):
        for marker in ("#", "#  ", "# ###"):
            chunks = self.chunks(marker + "\n\nMira hakkında bilgi.")
            self.assertTrue(chunks)
            self.assertTrue(all(c["context"]["document_title"] is None and c["context"]["heading_path"] == [] for c in chunks))

    def test_metadata_only_document_keeps_metadata_without_inventing_body_chunks(self):
        text = "---\ntitle: Yalnız metadata\nvalid_from: 2027-01-01\n---\n"
        self.assertEqual(self.chunks(text), [])
        source = self.archive / "note.md"
        source.write_bytes(text.encode("utf-8"))
        result = service.build_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(result["documents"], 1)
        self.assertEqual(result["chunks"], 0)
        snapshot = read_snapshot(self.index)
        self.assertEqual(snapshot["documents"][0]["metadata"]["valid_from"], "2027-01-01")
        self.assertEqual(service.read_source(self.index, snapshot["documents"][0]["source_id"])["text"], text)

    def test_heading_only_change_invalidates_later_body_vectors(self):
        source = self.archive / "note.md"
        source.write_text("# Before\n" + "word " * 150, encoding="utf-8")
        service.build_index(self.archive, self.index, encoder=self.encoder)
        first = read_snapshot(self.index)
        source.write_text("# After\n" + "word " * 150, encoding="utf-8")
        update = service.update_index(self.archive, self.index, encoder=self.encoder)
        second = read_snapshot(self.index)
        self.assertGreater(update["encoded_chunks"], 0)
        self.assertNotEqual(first["chunks"][-1]["vector_key"], second["chunks"][-1]["vector_key"])
        self.assertTrue(all("After" in text for role, values in self.encoder.calls[-1:] for text in values))

    def test_sidecar_dates_change_snapshot_but_reuse_vectors_and_leave_source_untouched(self):
        source = self.archive / "note.md"
        payload = b"# Project\nDatabase choice.\n"
        source.write_bytes(payload)
        service.build_index(self.archive, self.index, encoder=self.encoder)
        first = read_snapshot(self.index)
        sidecar = {"schema_version": 1, "documents": {"note.md": {"valid_from": "2024-01-01"}}}
        (self.archive / ".kaynak-arama-metadata.json").write_text(json.dumps(sidecar), encoding="utf-8")
        result = service.update_index(self.archive, self.index, encoder=self.encoder)
        second = read_snapshot(self.index)
        self.assertEqual(result["encoded_chunks"], 0)
        self.assertNotEqual(first["state"]["snapshot_id"], second["state"]["snapshot_id"])
        self.assertEqual(source.read_bytes(), payload)
        self.assertEqual(second["documents"][0]["metadata_source"]["valid_from"], "sidecar")
        unchanged = service.update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(unchanged["snapshot_id"], second["state"]["snapshot_id"])
        self.assertEqual(unchanged["encoded_chunks"], 0)

    def test_mtime_is_not_validity_or_snapshot_content(self):
        source = self.archive / "note.txt"
        source.write_text("Old decision", encoding="utf-8")
        before = service.build_index(self.archive, self.index, encoder=self.encoder)
        os.utime(source, (1_000_000, 1_000_000))
        after = service.update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(before["snapshot_id"], after["snapshot_id"])
        doc = read_snapshot(self.index)["documents"][0]
        self.assertEqual(validity_catalog([doc], "2026-01-01")[doc["source_id"]]["status"], "unknown")

    def test_frontmatter_precedence_and_original_body_offsets(self):
        text = '\ufeff---\r\ntitle: Project\r\nkaynak_arama:\r\n  valid_from: 2024-01-01\r\n---\r\n# Bölüm\r\nBody 🚀\r\n'
        metadata, start, origins = document_metadata(text, {"valid_from": "2025-01-01"})
        self.assertEqual(metadata["valid_from"], "2025-01-01")
        self.assertEqual(origins["valid_from"], "sidecar")
        self.assertTrue(text[start:].startswith("# Bölüm"))
        for chunk in contextual_chunks(text, relative_path="note.md", metadata=metadata, body_start=start):
            self.assertEqual(text[chunk["start"]:chunk["end"]], chunk["text"])

    def documents(self, new_start="2026-01-01", new_end=None):
        return [
            {"source_id": "a" * 64, "relative_path": "old.md", "content_sha256": "1" * 64,
             "metadata": normalize_metadata({"valid_from": "2024-01-01"})},
            {"source_id": "b" * 64, "relative_path": "new.md", "content_sha256": "2" * 64,
             "metadata": normalize_metadata({"valid_from": new_start, "valid_until": new_end, "supersedes": ["old.md"]})}]

    def test_future_replacement_does_not_override_historical_date(self):
        docs = self.documents()
        before = validity_catalog(docs, "2025-12-31")
        after = validity_catalog(docs, "2026-01-01")
        self.assertEqual(before["a" * 64]["status"], "active")
        self.assertEqual(before["b" * 64]["status"], "future")
        self.assertEqual(after["a" * 64]["status"], "superseded")
        self.assertEqual(after["b" * 64]["status"], "active")

    def test_expiring_replacement_does_not_resurrect_old_decision(self):
        statuses = validity_catalog(self.documents(new_end="2026-02-01"), "2026-02-01")
        self.assertEqual(statuses["a" * 64]["status"], "superseded")
        self.assertEqual(statuses["b" * 64]["status"], "expired")

    def test_undated_or_unresolved_replacement_is_not_claimed_effective(self):
        docs = self.documents(new_start=None)
        result = validity_catalog(docs, "2026-01-01")
        self.assertEqual(result["a" * 64]["status"], "unknown")
        docs[1]["metadata"]["supersedes"] = ["missing.md"]
        result = validity_catalog(docs, "2026-01-01")
        self.assertEqual(result["b" * 64]["unresolved_supersedes"], ["missing.md"])

    def test_cycles_invalid_dates_and_escaping_paths_fail_explicitly(self):
        docs = self.documents()
        docs[0]["metadata"]["supersedes"] = ["new.md"]
        with self.assertRaises(SourceSearchError): validity_catalog(docs, "2026-01-01")
        for value in ({"valid_from": "2025-02-30"}, {"supersedes": ["../outside.md"]}, {"valid_from": "2026-01-01", "valid_until": "2026-01-01"}):
            with self.subTest(value=value), self.assertRaises(SourceSearchError): normalize_metadata(value)

    def test_legacy_index_requires_explicit_rebuild_and_failed_update_keeps_bytes(self):
        (self.archive / "note.txt").write_text("Source stays intact", encoding="utf-8")
        self.index.mkdir()
        database = self.index / "index.sqlite3"
        connection = sqlite3.connect(database)
        try:
            connection.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            connection.execute("CREATE TABLE documents(source_id TEXT,relative_path TEXT,text TEXT,content_sha256 TEXT)")
            connection.execute("CREATE TABLE vectors(key TEXT,value BLOB)")
            connection.execute("INSERT INTO metadata VALUES('state',?)", (json.dumps({"format_version": 1}),))
            connection.commit()
        finally: connection.close()
        raw = database.read_bytes()
        with self.assertRaises(SourceSearchError) as caught: read_snapshot(self.index)
        self.assertEqual(caught.exception.code, "INDEX_INCOMPATIBLE")
        with self.assertRaises(SourceSearchError): service.update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(database.read_bytes(), raw)
        service.build_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(read_snapshot(self.index)["state"]["format_version"], 2)

    def test_bad_metadata_update_rolls_back_previous_snapshot(self):
        source = self.archive / "note.md"
        source.write_text("Original", encoding="utf-8")
        service.build_index(self.archive, self.index, encoder=self.encoder)
        before = read_snapshot(self.index)
        (self.archive / ".kaynak-arama-metadata.json").write_text('{"schema_version":1,"documents":{"note.md":{"valid_from":"not-date"}}}', encoding="utf-8")
        with self.assertRaises(SourceSearchError): service.update_index(self.archive, self.index, encoder=self.encoder)
        self.assertEqual(read_snapshot(self.index), before)


if __name__ == "__main__": unittest.main()
