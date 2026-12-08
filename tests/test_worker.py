"""Spawn/lifecycle behavior with a synthetic encoder, never E5 inference.

These tests prove process isolation and cleanup, not model quality, real-model
RAM use, or acceptance on a platform on which they have not been executed.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from kaynak_arama.errors import SourceSearchError
from kaynak_arama.service import build_index, read_source, search_sources
from kaynak_arama.worker import WorkerManager


class FixtureEncoder:
    """Picklable fixture: unit vectors plus explicit child-only diagnostics."""

    spec = {"repo": "test/worker-not-e5", "revision": "1", "dimension": 3}

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else None
        self._record("constructed")

    def _record(self, event):
        if self.folder:
            with (self.folder / "calls.txt").open("a", encoding="utf-8") as stream:
                stream.write(f"{event}:{os.getpid()}\n")

    def encode(self, texts, role="document"):
        texts = list(texts)
        self._record(role)
        if role == "query" and texts == ["block"]:
            (self.folder / "active").touch()
            while not (self.folder / "release").exists():
                time.sleep(0.01)
        if role == "query" and texts == ["crash"]:
            os._exit(17)
        if role == "query" and texts == ["core-error"]:
            raise SourceSearchError("MODEL_LOAD_FAILED", "Synthetic encoder failure.", True)
        return [[1.0, 0.0, 0.0] for _ in texts]


def failing_factory():
    raise SourceSearchError("MODEL_NOT_FOUND", "Synthetic missing model.", False)


def unexpected_factory():
    raise RuntimeError("Synthetic unexpected factory failure")


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="kaynak-worker-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.archive, self.index = self.base / "archive", self.base / "index"
        self.archive.mkdir()
        self.source = self.archive / "note.md"
        self.source.write_bytes("Kaynak 🚀\r\nsource".encode("utf-8"))
        self.source_id = hashlib.sha256(b"note.md").hexdigest()
        build_index(self.archive, self.index, encoder=FixtureEncoder())

    def manager(self, **kwargs):
        kwargs.setdefault("encoder_factory", partial(FixtureEncoder, str(self.base)))
        manager = WorkerManager(self.index, **kwargs)
        self.addCleanup(manager.close)
        return manager

    def wait_for(self, predicate, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.01)
        self.fail("Timed out waiting for fixture process state")

    def assert_error(self, code, operation, *args, retryable=None):
        with self.assertRaises(SourceSearchError) as error:
            operation(*args)
        self.assertEqual(error.exception.code, code)
        if retryable is not None:
            self.assertEqual(error.exception.retryable, retryable)
        return error.exception

    def events(self):
        return (self.base / "calls.txt").read_text(encoding="utf-8").splitlines()

    def test_default_300_and_unstarted_close_are_model_free(self):
        manager = self.manager()
        initial = manager.stats()
        self.assertEqual(initial["idle_timeout"], 300)
        self.assertEqual((initial["pid"], initial["generation"], initial["last_completion"]),
                         (None, 0, None))
        self.assertFalse(initial["active"] or initial["alive"] or initial["closed"])
        manager.close()
        manager.close()
        self.assertTrue(manager.stats()["closed"])
        self.assertEqual(manager.stats()["generation"], 0)
        self.assert_error("INTERNAL_ERROR", manager.search, "source", retryable=False)
        self.assertFalse((self.base / "calls.txt").exists())

    def test_invalid_idle_configuration_is_rejected(self):
        for value in (0, -1, float("inf"), float("nan"), True, "300", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                WorkerManager(self.index, idle_timeout=value)

    def test_invalid_query_does_not_start_worker_even_for_unpicklable_input(self):
        manager = self.manager()
        for query in ("", " \n", 1, None, lambda: None):
            with self.subTest(query=query):
                self.assert_error("INVALID_QUERY", manager.search, query, retryable=False)
        self.assertEqual(manager.stats()["generation"], 0)

    def test_warm_queries_reuse_pid_encoder_and_exact_shared_service_output(self):
        expected = search_sources(self.index, " source ", encoder=FixtureEncoder())
        manager = self.manager()
        self.assertEqual(manager.search(" source "), expected)
        first = manager.stats()
        self.assertNotEqual(first["pid"], os.getpid())
        self.assertTrue(first["alive"])
        self.assertEqual(manager.search(" source "), expected)
        second = manager.stats()
        self.assertEqual((second["pid"], second["generation"]), (first["pid"], 1))
        self.assertGreaterEqual(second["last_completion"], first["last_completion"])
        self.assertEqual(self.events(), [f"constructed:{first['pid']}",
                                        f"query:{first['pid']}", f"query:{first['pid']}"])

    def test_idle_exit_reaps_process_and_next_query_restarts(self):
        manager = self.manager(idle_timeout=0.15)
        expected = manager.search("source")
        first_pid = manager.stats()["pid"]
        self.wait_for(lambda: manager.stats()["pid"] is None)
        self.assertFalse(manager.stats()["alive"])
        if os.name == "posix":
            with self.assertRaises(ProcessLookupError):
                os.kill(first_pid, 0)
        self.assertEqual(manager.search("source"), expected)
        restarted = manager.stats()
        self.assertEqual(restarted["generation"], 2)
        self.assertNotEqual(first_pid, restarted["pid"])
        self.assertEqual(sum(event.startswith("constructed:") for event in self.events()), 2)

    def test_active_long_request_and_accepted_queue_survive_idle_limit(self):
        manager = self.manager(idle_timeout=0.15)
        with ThreadPoolExecutor(max_workers=2) as pool:
            active = pool.submit(manager.search, "block")
            try:
                self.wait_for(lambda: (self.base / "active").exists())
                first_pid = manager.stats()["pid"]
                queued = pool.submit(manager.search, "source")
                self.wait_for(lambda: manager.stats()["pending_requests"] == 2)
                time.sleep(0.35)
                state = manager.stats()
                self.assertEqual(state["pid"], first_pid)
                self.assertTrue(state["active"] and state["alive"])
                self.assertFalse(active.done() or queued.done())
            finally:
                (self.base / "release").touch()
            self.assertEqual(active.result(timeout=10)["status"], "ok")
            self.assertEqual(queued.result(timeout=10)["status"], "ok")
        self.assertEqual(manager.stats()["generation"], 1)
        self.assertEqual(manager.stats()["pending_requests"], 0)

    def test_read_current_changed_missing_never_starts_or_refreshes_worker(self):
        manager = self.manager(encoder_factory=failing_factory)
        before = manager.stats()
        self.assertEqual(read_source(self.index, self.source_id)["status"], "current")
        self.source.write_text("Güncel kaynak", encoding="utf-8")
        self.assertEqual(read_source(self.index, self.source_id)["status"], "changed")
        self.source.unlink()
        self.assertEqual(read_source(self.index, self.source_id)["status"], "missing")
        self.assertEqual(manager.stats(), before)

    def test_read_and_stats_do_not_reset_completed_search_idle_deadline(self):
        manager = self.manager(idle_timeout=0.15)
        manager.search("source")
        last_completion = manager.stats()["last_completion"]
        while manager.stats()["pid"] is not None:
            self.assertEqual(read_source(self.index, self.source_id)["status"], "current")
            self.assertEqual(manager.stats()["last_completion"], last_completion)
            if time.monotonic() - last_completion > 5:
                self.fail("Reading source unexpectedly kept the worker alive")
            time.sleep(0.02)

    def test_core_errors_keep_code_message_retryability_and_live_worker(self):
        manager = self.manager()
        error = self.assert_error("MODEL_LOAD_FAILED", manager.search, "core-error", retryable=True)
        self.assertEqual(error.message, "Synthetic encoder failure.")
        pid = manager.stats()["pid"]
        self.assertEqual(manager.search("source")["status"], "ok")
        self.assertEqual(manager.stats()["pid"], pid)

    def test_missing_index_and_empty_archive_do_not_obtain_encoder(self):
        manager = WorkerManager(self.base / "missing", encoder_factory=failing_factory)
        self.addCleanup(manager.close)
        self.assert_error("INDEX_NOT_FOUND", manager.search, "source", retryable=False)
        self.source.unlink()
        build_index(self.archive, self.index, encoder=FixtureEncoder())
        empty = self.manager(encoder_factory=failing_factory)
        self.assertEqual(empty.search("source")["status"], "empty_archive")

    def test_factory_public_error_is_preserved(self):
        manager = self.manager(encoder_factory=failing_factory)
        error = self.assert_error("MODEL_NOT_FOUND", manager.search, "source", retryable=False)
        self.assertEqual(error.message, "Synthetic missing model.")

    def test_unexpected_child_error_becomes_retryable_internal_error(self):
        manager = self.manager(encoder_factory=unexpected_factory)
        self.assert_error("INTERNAL_ERROR", manager.search, "source", retryable=True)

    def test_child_crash_fails_request_without_replay_and_allows_later_restart(self):
        manager = self.manager()
        self.assert_error("INTERNAL_ERROR", manager.search, "crash", retryable=True)
        self.assertFalse(manager.stats()["alive"])
        self.assertIsNone(manager.stats()["pid"])
        self.assertEqual(manager.search("source")["status"], "ok")
        self.assertEqual(manager.stats()["generation"], 2)

    def test_child_death_between_requests_is_reported_then_restart_is_available(self):
        manager = self.manager()
        manager.search("source")
        os.kill(manager.stats()["pid"], signal.SIGTERM)
        self.wait_for(lambda: not manager.stats()["alive"])
        self.assert_error("INTERNAL_ERROR", manager.search, "source", retryable=True)
        self.assertEqual(manager.search("source")["status"], "ok")
        self.assertEqual(manager.stats()["generation"], 2)

    def test_spawn_and_pipe_open_errors_are_retryable_and_leave_no_worker(self):
        manager = self.manager(encoder_factory=lambda: FixtureEncoder())
        self.assert_error("INTERNAL_ERROR", manager.search, "source", retryable=True)
        self.assertEqual(manager.stats()["generation"], 0)
        self.assertIsNone(manager.stats()["pid"])
        other = self.manager()
        with patch.object(other._context, "Pipe", side_effect=OSError("Synthetic pipe open failure")):
            self.assert_error("INTERNAL_ERROR", other.search, "source", retryable=True)
        self.assertEqual(other.search("source")["status"], "ok")

    def test_close_stops_active_and_queued_requests_and_reaps_child(self):
        manager = self.manager()
        with ThreadPoolExecutor(max_workers=2) as pool:
            active = pool.submit(manager.search, "block")
            self.wait_for(lambda: (self.base / "active").exists())
            queued = pool.submit(manager.search, "source")
            self.wait_for(lambda: manager.stats()["pending_requests"] == 2)
            pid = manager.stats()["pid"]
            manager.close()
            self.assert_error("INTERNAL_ERROR", active.result, 10, retryable=True)
            self.assert_error("INTERNAL_ERROR", queued.result, 10, retryable=False)
        self.assertEqual(manager.stats()["pending_requests"], 0)
        self.assertFalse(manager.stats()["alive"] or manager.stats()["active"])
        if os.name == "posix":
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_subprocess_parent_stays_heavy_import_free_and_child_stdout_is_stderr(self):
        script = self.base / "parent_isolation.py"
        script.write_text(r'''
import importlib.abc
import json
import os
import sys

class FixtureEncoder:
    spec = {"repo": "test/worker-not-e5", "revision": "1", "dimension": 3}
    def __init__(self):
        print("fixture Python stdout")
        os.write(1, b"fixture native stdout\n")
    def encode(self, texts, role="document"):
        return [[1.0, 0.0, 0.0] for _ in texts]

def main():
    class ForbidHeavy(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if (fullname.split('.')[0] in {"numpy", "torch", "transformers", "sentence_transformers"}
                    or fullname == "kaynak_arama.encoder"):
                raise AssertionError("Heavy parent import: " + fullname)
    sys.meta_path.insert(0, ForbidHeavy())
    from kaynak_arama.worker import WorkerManager
    from kaynak_arama.service import read_source
    with WorkerManager(sys.argv[1], encoder_factory=FixtureEncoder) as manager:
        assert read_source(sys.argv[1], sys.argv[2])["status"] == "current"
        assert manager.stats()["generation"] == 0
        assert manager.search("source")["status"] == "ok"
        assert manager.stats()["pid"] != os.getpid()
        assert read_source(sys.argv[1], sys.argv[2])["status"] == "current"
        forbidden = {"numpy", "torch", "transformers", "sentence_transformers", "kaynak_arama.encoder"}
        assert not forbidden.intersection(sys.modules)
    print(json.dumps({"parent_model_free": True}))

if __name__ == "__main__":
    main()
''', encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, "-B", str(script), str(self.index), self.source_id],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), {"parent_model_free": True})
        self.assertIn("fixture Python stdout", completed.stderr)
        self.assertIn("fixture native stdout", completed.stderr)


if __name__ == "__main__":
    unittest.main()
