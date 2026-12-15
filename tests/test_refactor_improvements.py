"""Regression tests for 0.4.0 revision & refactoring improvements."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

import anyio
from jsonschema import Draft202012Validator

from kaynak_arama import assets, index, runtime, service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.evidence import app
from kaynak_arama.evidence.contracts import contracts
from kaynak_arama.evidence.mcp import get_server
from kaynak_arama.evidence.preserve import PreserveSearch, detect_query_language
from kaynak_arama.evidence.search import E03Search
from test_local_multi_source import FixtureEncoder, FixtureQA


class RuntimeThreadTests(unittest.TestCase):
    def test_torch_num_threads_respects_env_and_fallback(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("KAYNAK_ARAMA_THREADS", None)
            self.assertEqual(runtime.torch_num_threads(), 4)
        with patch.dict(os.environ, {"KAYNAK_ARAMA_THREADS": "2"}):
            self.assertEqual(runtime.torch_num_threads(), 2)
        for bad in ("0", "-3", "abc", ""):
            with patch.dict(os.environ, {"KAYNAK_ARAMA_THREADS": bad}):
                self.assertEqual(runtime.torch_num_threads(default=6), 6)


class TranslationAssetsAndDoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kaynak-refactor-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()

    def _populate_manifest(self, model_name, directory):
        directory.mkdir(parents=True, exist_ok=True)
        spec = assets._load_spec(assets._manifest_path(model_name))
        files = []
        for entry in spec["files"]:
            payload = f"fixture-{model_name}-{entry['repository_path']}".encode("utf-8")
            target = directory / entry["repository_path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            files.append({
                "repository_path": entry["repository_path"],
                "sha256": hashlib.sha256(payload).hexdigest(),
                "bytes": len(payload),
            })
        manifest = self.base / f"{model_name}-manifest.json"
        manifest.write_text(json.dumps({"repo": spec["repo"], "revision": spec["revision"], "files": files}), encoding="utf-8")
        return manifest

    def test_translation_manifest_downloads_atomically_and_rejects_symlinks(self):
        model_dir = self.base / "tr-en"
        payload = b"marian-weights-fixture"
        manifest = self.base / "tr-manifest.json"
        manifest.write_text(json.dumps({
            "model": "Helsinki-NLP/opus-mt-tr-en",
            "revision": "19c65427cc2af5f191337d4899e0348c4af25902",
            "sha256": {"config.json": hashlib.sha256(payload).hexdigest()},
        }), encoding="utf-8")
        result = assets.prepare_model(
            model_dir, manifest=manifest, download=True, model="translation",
            opener=lambda req, timeout=180: io.BytesIO(payload),
        )
        self.assertEqual(result["status"], "verified")
        self.assertEqual((model_dir / "config.json").read_bytes(), payload)
        self.assertEqual(list(model_dir.glob(".download-*")), [])

        outside = self.base / "outside.bin"
        outside.write_bytes(b"original")
        (model_dir / "config.json").unlink()
        (model_dir / "config.json").symlink_to(outside)
        with self.assertRaises(assets.PreparationError):
            assets.prepare_model(model_dir, manifest=manifest, download=False, model="translation")

    def test_doctor_checks_translation_model_when_configured(self):
        archive = self.base / "archive"
        archive.mkdir()
        (archive / "a.md").write_text("Mira 2010 yılında kuruldu.", encoding="utf-8")
        idx = self.base / "index"
        service.build_index(archive, idx, encoder=FixtureEncoder())
        e5_dir, qa_dir, tr_dir = self.base / "e5", self.base / "qa", self.base / "tr"
        tr_dir.mkdir()
        cfg = self.base / "config.json"
        app.save_config(cfg, {
            "schema_version": 1, "archive_root": str(archive), "index_dir": str(idx),
            "e5_model_dir": str(e5_dir), "qa_model_dir": str(qa_dir),
            "translation_model_dir": str(tr_dir),
        })
        with patch("kaynak_arama.evidence.config.check_model_presence",
                   side_effect=lambda d, model="e5": model != "translation"):
            report = app.doctor(cfg, verify_models=False)
        by_name = {item["name"]: item for item in report["checks"]}
        self.assertIn("translation", by_name)
        self.assertEqual(by_name["translation"]["status"], "missing")
        self.assertEqual(report["status"], "setup_required")


class SnapshotCacheAndVectorScoringTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kaynak-cache-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        (self.archive / "a.md").write_text("# Person\nAyşe Mira şirketinde çalışıyor.", encoding="utf-8")
        (self.archive / "b.md").write_text("# History\nMira 2010 yılında kuruldu.", encoding="utf-8")
        self.idx = self.base / "index"
        service.build_index(self.archive, self.idx, encoder=FixtureEncoder())

    def test_snapshot_cache_reuses_unchanged_index_and_detects_corruption(self):
        cache = service.SnapshotCache()
        with patch.object(index, "_load_connection", wraps=index._load_connection) as load:
            first, _ = service.search_with_snapshot(self.idx, "Tarih?", encoder=FixtureEncoder(), snapshot_cache=cache)
            second, _ = service.search_with_snapshot(self.idx, "Mira?", encoder=FixtureEncoder(), snapshot_cache=cache)
            self.assertEqual(load.call_count, 1)
            self.assertEqual(first["status"], "ok")
            self.assertEqual(second["status"], "ok")

        # Direct in-place SQLite corruption must invalidate cache and fail cleanly.
        conn = sqlite3.connect(self.idx / "index.sqlite3")
        try:
            with conn:
                conn.execute("UPDATE vectors SET value = zeroblob(length(value))")
        finally:
            conn.close()
        with self.assertRaises(SourceSearchError) as exc:
            service.search_with_snapshot(self.idx, "Mira?", encoder=FixtureEncoder(), snapshot_cache=cache)
        self.assertEqual(exc.exception.code, "INDEX_CORRUPT")


class PreserveAutoLanguageAndIdleUnloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kaynak-idle-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.archive = self.base / "archive"
        self.archive.mkdir()
        (self.archive / "a.md").write_text("Mira 2010 yılında kuruldu.", encoding="utf-8")
        self.idx = self.base / "index"
        service.build_index(self.archive, self.idx, encoder=FixtureEncoder())

    def test_detect_query_language_and_auto_preserve(self):
        self.assertEqual(detect_query_language("Chivas USA hangi sezonun ardından uzaklaştırıldı?"), "tr")
        self.assertEqual(detect_query_language("Veritabani secimi neden degisti?"), "tr")
        self.assertEqual(detect_query_language("What did Newcastle University win in 2000?"), "en")

        engine = E03Search(self.idx, "missing", encoder=FixtureEncoder(), scorer=FixtureQA())
        translator = Mock()
        translator.english.return_value = "When was Mira founded?"
        preserve = PreserveSearch(engine, translator=translator)
        tr_body = preserve.search("Mira ne zaman kuruldu?", "auto")
        Draft202012Validator(contracts()["outputs"]["preserve_search"]).validate(tr_body)
        self.assertEqual(tr_body["language"], "tr")
        self.assertEqual(tr_body["search_count"], 2)

        en_body = preserve.search("When was Mira founded?", "auto")
        Draft202012Validator(contracts()["outputs"]["preserve_search"]).validate(en_body)
        self.assertEqual(en_body["language"], "en")
        self.assertEqual(en_body["search_count"], 1)

    def test_mcp_idle_state_unloads_models_after_timeout(self):
        encoder = FixtureEncoder()
        encoder.unload = Mock()
        scorer = FixtureQA()
        scorer.unload = Mock()
        engine = E03Search(self.idx, "missing", encoder=encoder, scorer=scorer)
        server = get_server(engine, self.base / "sessions", idle_timeout_seconds=0.02)
        idle = server._idle_state

        async def scenario():
            idle.record_model_start()
            idle.record_model_end()
            self.assertFalse(await idle.maybe_unload())
            await anyio.sleep(0.04)
            self.assertTrue(await idle.maybe_unload())
            self.assertEqual(idle.unload_count, 1)
            # Second check without new activity is a no-op.
            self.assertFalse(await idle.maybe_unload())

        anyio.run(scenario)
        encoder.unload.assert_called_once()
        scorer.unload.assert_called_once()

        for bad in (-1, float("nan"), True):
            with self.assertRaises(ValueError):
                get_server(engine, self.base / "sessions", idle_timeout_seconds=bad)


if __name__ == "__main__":
    unittest.main()
