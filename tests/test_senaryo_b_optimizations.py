"""Tests for Senaryo B optimizations (caching, diff updates, QA decode, Preserve, sessions, worker)."""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path
import unittest

import numpy as np

from kaynak_arama import index as index_mod, service
from kaynak_arama.chunking import contextual_chunks
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.evidence.preserve import detect_query_language
from kaynak_arama.evidence.qa import LocalDecisionError, decode_window
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.sessions import SearchSessions
from kaynak_arama.evidence.worker import E03WorkerEngine


class _DeterministicEncoder:
    def __init__(self, dim: int = 8):
        self.spec = {
            "repo": "fake/e5",
            "revision": "rev1",
            "backend": "fake",
            "dimension": dim,
            "native_max_tokens": 512,
            "pooling": "mean",
            "normalize_embeddings": True,
            "device": "cpu",
            "weights_dtype": "float32",
            "trust_remote_code": False,
            "query_prefix": "query: ",
            "document_prefix": "passage: ",
        }
        self.last_truncated = 0

    def encode(self, texts, role="document"):
        dim = self.spec["dimension"]
        rows = []
        for text in texts:
            vec = np.zeros(dim, dtype=np.float32)
            for idx, ch in enumerate(text.encode("utf-8")):
                vec[idx % dim] += (ch % 13) + 1.0
            norm = float(np.linalg.norm(vec))
            rows.append(vec / (norm if norm > 0 else 1.0))
        return np.asarray(rows, dtype=np.float32)


class _RecordingScorer:
    def __init__(self):
        self.seen_contexts = []

    def score(self, question, sources):
        self.seen_contexts.append(sources)
        windows = []
        for idx, src in enumerate(sources):
            text = src["text"]
            end = min(len(text), 10)
            windows.append({
                "source_id": src["source_id"],
                "window_index": idx,
                "best_span": {
                    "source_id": src["source_id"],
                    "text": text[:end],
                    "start": src.get("start", 0),
                    "end": src.get("start", 0) + end,
                },
                "span_score": 2.0,
                "null_score": 0.0,
                "margin": 2.0 - idx * 0.1,
            })
        best = windows[0]
        return {
            "status": "scored",
            "question": question,
            "source_count": len(sources),
            "feature_count": len(windows),
            "score": best["margin"],
            "best_span": dict(best["best_span"]),
            "windows": windows,
            "sources": windows,
        }


class SenaryoBOptimizationTests(unittest.TestCase):
    def test_published_snapshot_id_fast_row_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "archive"
            root.mkdir()
            (root / "a.md").write_text("# Baslik\n\nBirinci paragraf.\n", encoding="utf-8")
            idx_dir = Path(tmp) / "index"
            enc = _DeterministicEncoder()
            built = service.build_index(root, idx_dir, encoder=enc)
            self.assertEqual(index_mod.published_snapshot_id(idx_dir), built["snapshot_id"])

            # Removing the fast-path row must cleanly fall back to metadata.state
            conn = sqlite3.connect(str(index_mod.database_path(idx_dir)))
            try:
                conn.execute("DELETE FROM metadata WHERE key='snapshot_id'")
                conn.commit()
            finally:
                conn.close()
            self.assertEqual(index_mod.published_snapshot_id(idx_dir), built["snapshot_id"])

    def test_diff_update_add_modify_delete_preserves_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "archive"
            root.mkdir()
            (root / "a.md").write_text("Alpha document text.", encoding="utf-8")
            (root / "b.md").write_text("Beta document text.", encoding="utf-8")
            idx_dir = Path(tmp) / "index"
            enc = _DeterministicEncoder()
            service.build_index(root, idx_dir, encoder=enc)

            (root / "b.md").write_text("Beta document updated text.", encoding="utf-8")
            (root / "c.md").write_text("Gamma new document.", encoding="utf-8")
            (root / "a.md").unlink()
            upd = service.update_index(root, idx_dir, encoder=enc)
            self.assertEqual(upd["added_documents"], 1)
            self.assertEqual(upd["removed_documents"], 1)
            self.assertEqual(upd["modified_documents"], 1)
            snap = index_mod.read_snapshot(idx_dir, with_vectors=True)
            self.assertEqual([d["relative_path"] for d in snap["documents"]], ["b.md", "c.md"])

    def test_update_missing_index_does_not_create_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "archive"
            root.mkdir()
            idx_dir = Path(tmp) / "missing_index"
            with self.assertRaises(SourceSearchError) as ctx:
                service.update_index(root, idx_dir, encoder=_DeterministicEncoder())
            self.assertEqual(ctx.exception.code, "INDEX_NOT_FOUND")
            self.assertFalse(idx_dir.exists())

    def test_vectorized_decode_window_tie_breaking_and_errors(self):
        text = "alpha beta gamma"
        # Two spans with identical score 5.0: (0,5) and (6,10) -> smaller (left, right) wins
        result = decode_window(
            [0.0, 2.0, 2.0, 1.0],
            [0.0, 3.0, 3.0, 1.0],
            [(0, 0), (0, 5), (6, 10), (11, 16)],
            [False, True, True, True],
            null_index=0,
            source_id="s1",
            source_text=text,
            max_answer_tokens=2,
        )
        self.assertEqual(result["best_span"]["text"], "alpha")
        self.assertEqual((result["best_span"]["start"], result["best_span"]["end"]), (0, 5))

        with self.assertRaises(LocalDecisionError) as ctx:
            decode_window(
                [0.0, 1.0, 1.0],
                [0.0, 1.0, 1.0],
                [(0, 0), (6, 10), (0, 5)],
                [False, True, True],
                null_index=0,
                source_id="s1",
                source_text=text,
            )
        self.assertEqual(ctx.exception.code, "INVALID_OFFSETS")

    def test_frontmatter_body_start_skipped_for_qa(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "archive"
                root.mkdir()
                content = "---\ntitle: Test Note\nvalid_from: 2026-01-01\n---\nGerçek gövde metni burada."
                content = content.replace("\n", newline)
                (root / "note.md").write_bytes(content.encode("utf-8"))
                idx_dir = Path(tmp) / "index"
                enc = _DeterministicEncoder()
                service.build_index(root, idx_dir, encoder=enc)
                scorer = _RecordingScorer()
                engine = E03Search(idx_dir, Path(tmp), encoder=enc, scorer=scorer)
                resp = engine.search("gövde metni")
                ctx = scorer.seen_contexts[0][0]
                self.assertFalse(ctx["text"].startswith("---"))
                self.assertEqual(ctx["start"], content.index("Gerçek"))
                ba = resp["best_answer"]
                self.assertEqual(content[ba["start"]:ba["end"]], ba["text"])

    def test_detect_query_language_mixed_proper_nouns(self):
        self.assertEqual(detect_query_language("What happened in İzmir in 1922?"), "en")
        self.assertEqual(detect_query_language("When did Atatürk establish the republic?"), "en")
        self.assertEqual(detect_query_language("Where is Boğaziçi University located?"), "en")
        self.assertEqual(detect_query_language("Why was İstanbul renamed?"), "en")
        self.assertEqual(detect_query_language("İstanbul nüfusu kaçtır?"), "tr")
        self.assertEqual(detect_query_language("The Beatles grubu hangi yıl kuruldu?"), "tr")
        self.assertEqual(detect_query_language("Chivas USA hangi sezonun ardından uzaklaştırıldı?"), "tr")

    def test_turkish_agglutinative_bridge_entity_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "archive"
            root.mkdir()
            text = "Kütüphanede yeni arşiv sistemi kuruldu. C++ sürümü güncellendi."
            (root / "doc.md").write_text(text, encoding="utf-8")
            idx_dir = Path(tmp) / "index"
            enc = _DeterministicEncoder()
            service.build_index(root, idx_dir, encoder=enc)
            engine = E03Search(idx_dir, Path(tmp), encoder=enc, scorer=_RecordingScorer())
            sessions = SearchSessions(engine, Path(tmp) / "sessions")
            started = sessions.start("arşiv sistemi")
            res = started["results"][0]
            quote = res["quotes"][0]
            # "Kütüphane" appears as "Kütüphanede" -> should succeed
            bridge = {
                "entity": "Kütüphane",
                "missing_information": "kurulum tarihi",
                "reason": "Kütüphane sisteminin kurulum tarihini doğrula.",
                "source_id": res["source_id"],
                "content_sha256": res["content_sha256"],
                "quote": {"text": quote["text"], "start": quote["start"], "end": quote["end"]},
            }
            continued = sessions.continue_search(started["session"]["id"], bridge)
            self.assertEqual(continued["status"], "ok")

            # Short entity "kur" (< 4 chars) must NOT match "kuruldu"
            started2 = sessions.start("arşiv sistemi")
            res2 = started2["results"][0]
            quote2 = res2["quotes"][0]
            bad_bridge = {
                "entity": "kur",
                "missing_information": "sürümü",
                "reason": "Test strict boundary for short entities.",
                "source_id": res2["source_id"],
                "content_sha256": res2["content_sha256"],
                "quote": {"text": quote2["text"], "start": quote2["start"], "end": quote2["end"]},
            }
            with self.assertRaises(SourceSearchError) as ctx:
                sessions.continue_search(started2["session"]["id"], bad_bridge)
            self.assertEqual(ctx.exception.code, "INVALID_BRIDGE")

    def test_chunking_bisect_produces_valid_spans(self):
        text = "# Title\n\n" + "\n\n".join(f"Paragraf {i} " + ("kelime " * 15) for i in range(10))
        chunks = contextual_chunks(text, relative_path="notes.md", metadata={})
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertEqual(text[chunk["start"]:chunk["end"]], chunk["text"])

    def test_e03_worker_engine_lifecycle_stats(self):
        engine = E03WorkerEngine(Path("/tmp/idx"), Path("/tmp/qa"))
        try:
            self.assertEqual(engine.stats()["alive"], False)
            self.assertEqual(engine.stats()["generation"], 0)
            engine.unload()
            self.assertEqual(engine.stats()["alive"], False)
        finally:
            engine.close()
            self.assertEqual(engine.stats()["closed"], True)


if __name__ == "__main__":
    unittest.main()
