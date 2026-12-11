"""P07 synthetic checks. No E5 load, inference, network or final-query reads."""
from __future__ import annotations

import copy
import importlib.util
import io
from pathlib import Path
import random
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
import contextlib

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("_cost_tests", ROOT / "tools/measure_costs.py")
cost = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cost
SPEC.loader.exec_module(cost)


class FakeEncoder:
    spec = {"name": "synthetic-cost-test", "dimension": 8, "normalize_embeddings": True}
    last_truncated = 0

    def _load(self):
        pass

    def encode(self, texts, role="document"):
        rows = []
        for text in texts:
            payload = bytes.fromhex(cost.q.digest(text.encode()))
            row = np.array([value + 1 for value in payload[:8]], dtype=np.float32)
            rows.append(row / np.linalg.norm(row))
        return np.array(rows, dtype=np.float32).reshape(len(rows), 8)


def catalog():
    rows = []
    for lang in ("en", "tr"):
        for number in range(240):
            relative = f"{lang}/{number:03d}.md"
            rows.append({"relative_path": relative, "fixture_path": "corpus/" + relative,
                         "language": lang, "content_sha256": "0" * 64})
    return {row["relative_path"]: row for row in reversed(rows)}


def queries():
    return [{"query_id": f"{lang}-{number:02d}", "language": lang, "text": f"find {lang} {number}",
             "split": "dev", "answerable": True} for lang in ("en", "tr") for number in range(20)]


class WorkloadTests(unittest.TestCase):
    def test_selection_deterministic_nested_balanced_and_dev_only(self):
        rows = queries()
        expected = cost.choose_workload(catalog(), rows)
        random.Random(7).shuffle(rows)
        self.assertEqual(cost.choose_workload(catalog(), rows), expected)
        for size in cost.SIZES:
            chosen = expected["sizes"][str(size)]
            self.assertEqual(len(chosen), size)
            self.assertEqual(sum(row["language"] == "tr" for row in chosen), size // 2)
        self.assertEqual([row["language"] for row in expected["queries"]], ["en", "tr"] * 5)
        self.assertEqual(expected["fullscan_query_ids"], ["en-00", "tr-00", "en-01"])
        self.assertEqual(expected["period_queries"], [1, 10, 100, 1000])
        self.assertEqual(expected["warm_rounds"] * len(expected["queries"]), 50)
        rows[0]["split"] = "final"
        with self.assertRaisesRegex(ValueError, "Dev only"):
            cost.choose_workload(catalog(), rows)

    def test_duplicate_queries_and_missing_language_fail(self):
        rows = queries()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cost.choose_workload(catalog(), rows + rows[:1])
        with self.assertRaisesRegex(ValueError, "five queries"):
            cost.choose_workload(catalog(), [row for row in rows if row["language"] == "en"])

    def test_percentiles_and_projection_are_estimations(self):
        self.assertEqual(cost.percentile([4, 1, 3, 2], .5), 2.5)
        self.assertAlmostEqual(cost.percentile([4, 1, 3, 2], .95), 3.85)
        rows = cost.projections(2, 10, {"unchanged": 1, "one_body": 3}, .1, 8)
        target = next(row for row in rows if row["query_count"] == 10 and row["update_count"] == 1
                      and row["update_type"] == "one_body")
        self.assertEqual(target["indexed_seconds"], 16)
        self.assertEqual(target["fullscan_seconds"], 82)
        self.assertEqual(target["kind"], "estimate_from_measured_operations")
        with self.assertRaises(ValueError):
            cost.percentile([], .5)

    def test_mutation_counts_independent_and_rounded_explicitly(self):
        workload = cost.choose_workload(catalog(), queries())
        for size, count in ((48, 5), (240, 24), (480, 48)):
            selected = workload["sizes"][str(size)]
            self.assertEqual(cost.changed_sources(selected, "unchanged"), [])
            self.assertEqual(cost.changed_sources(selected, "one_body"), selected[:1])
            changed = cost.changed_sources(selected, "ten_percent_body")
            self.assertEqual(len(changed), count)
            self.assertEqual([row["language"] for row in changed[:4]], ["en", "tr", "en", "tr"])


class CoreCostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.corpus = self.base / "corpus"
        self.corpus.mkdir()
        self.payloads = {"a.md": "Türkçe needle\r\n" + "word " * 85,
                         "b.txt": "English source with needle.\n",
                         "c.md": "third unrelated document\n"}
        for name, text in self.payloads.items():
            (self.corpus / name).write_bytes(text.encode())
        self.encoder = cost.CountEncoder(FakeEncoder())
        from kaynak_arama import service, index
        self.service, self.index = service, index
        self.saved = self.base / "index"
        service.build_index(self.corpus, self.saved, encoder=self.encoder)
        self.sampling = mock.patch.object(cost, "rss", return_value={"rss_bytes": 123 * 1024, "error": None})
        self.sampling.start()
        self.addCleanup(self.sampling.stop)

    def test_fullscan_reencodes_each_call_same_product_scorer_without_sqlite_write(self):
        indexed = self.service.search_sources(self.saved, "needle", encoder=self.encoder)
        before = self.encoder.rows["document"]
        with mock.patch.object(self.service, "search_sources", wraps=self.service.search_sources) as scorer:
            with mock.patch.object(cost.sqlite3, "connect", side_effect=AssertionError("Fullscan wrote/read SQLite")):
                first = cost.fullscan(self.corpus, "needle", self.encoder, self.index.settings_dict())
                middle = self.encoder.rows["document"]
                second = cost.fullscan(self.corpus, "needle", self.encoder, self.index.settings_dict())
        self.assertEqual(scorer.call_count, 2)
        self.assertGreater(middle, before)
        self.assertEqual(middle - before, self.encoder.rows["document"] - middle)
        cost.assert_parity(indexed, first)
        cost.assert_parity(first, second)
        self.assertFalse((self.corpus / "index.sqlite3").exists())

    def test_logical_counts_distinguish_source_index_write_return_and_disk(self):
        warm = cost.measure("warm", lambda: self.service.search_sources(self.saved, "needle", encoder=self.encoder), self.encoder)
        self.assertEqual(warm["encoded_rows"], {"document": 0, "query": 1})
        self.assertEqual(warm["bytes"]["source_read_bytes"], 0)
        # Independent oracle from raw SQLite columns, including the writer's extra state probe.
        with contextlib.closing(sqlite3.connect(self.saved / "index.sqlite3")) as connection:
            state = connection.execute("SELECT value FROM metadata WHERE key='state'").fetchone()[0]
            documents = connection.execute("SELECT source_id,relative_path,text,content_sha256,metadata_json FROM documents").fetchall()
            vectors = connection.execute("SELECT key,value FROM vectors").fetchall()
        expected = len(state.encode()) + sum(len(cell.encode()) if isinstance(cell, str) else len(cell)
                                            for row in documents + vectors for cell in row)
        self.assertEqual(warm["bytes"]["index_read_column_payload_bytes"], expected)
        self.assertEqual(warm["bytes"]["index_write_column_payload_bytes"], 0)
        self.assertEqual(warm["bytes"]["physical_disk_io"], "unavailable")
        self.assertEqual(warm["returned_canonical_json_utf8_bytes"], len(cost.q.canonical(warm["result"])))
        self.assertEqual(warm["rss"]["sampled_peak_bytes"], 123 * 1024)
        scan = cost.measure("fullscan", lambda: cost.fullscan(self.corpus, "needle", self.encoder, self.index.settings_dict()), self.encoder)
        self.assertEqual(scan["bytes"]["source_read_bytes"], sum(len(text.encode()) for text in self.payloads.values()))
        self.assertEqual(scan["bytes"]["index_read_column_payload_bytes"], 0)
        self.assertEqual(scan["bytes"]["index_write_column_payload_bytes"], 0)
        self.assertGreater(scan["encoded_rows"]["document"], 0)
        updated = cost.measure("unchanged", lambda: self.service.update_index(self.corpus, self.saved, encoder=self.encoder),
                               self.encoder, writes=self.saved)
        self.assertEqual(updated["encoded_rows"]["document"], 0)
        # Preflight snapshot, existing-state probe, and writer snapshot: the probe must not vanish.
        self.assertEqual(updated["bytes"]["index_read_column_payload_bytes"], 2 * expected + len(state.encode()))
        self.assertEqual(updated["bytes"]["index_write_column_payload_bytes"], expected)
        self.assertGreater(updated["index_disk_bytes"], 0)
        self.assertNotEqual(updated["index_disk_bytes"], updated["bytes"]["index_write_column_payload_bytes"])

    def test_actual_cursor_state_fetch_is_counted_without_snapshot_loader(self):
        def state_probe():
            with contextlib.closing(sqlite3.connect(self.saved / "index.sqlite3")) as connection:
                state = connection.execute("SELECT value FROM metadata WHERE key='state'").fetchone()[0]
            return {"state": state}
        with mock.patch.object(self.index, "_load_connection", side_effect=AssertionError("No snapshot load")):
            row = cost.measure("state_probe", state_probe)
        self.assertEqual(row["bytes"]["index_read_column_payload_bytes"], len(row["result"]["state"].encode()))

    def test_body_change_update_matches_same_state_fresh_index(self):
        (self.corpus / "a.md").write_bytes(self.payloads["a.md"].encode() + cost.MUTATION)
        cloned = self.base / "cloned"
        cost.copy_index(self.saved, cloned)
        self.service.update_index(self.corpus, cloned, encoder=self.encoder)
        fresh = self.base / "fresh"
        self.service.build_index(self.corpus, fresh, encoder=self.encoder)
        a = self.service.search_sources(cloned, "needle", encoder=self.encoder)
        b = self.service.search_sources(fresh, "needle", encoder=self.encoder)
        cost.assert_parity(a, b)
        cost.assert_parity(a, cost.fullscan(self.corpus, "needle", self.encoder, self.index.settings_dict()))

    def test_parity_rejects_order_hash_excerpt_offset_and_score_drift(self):
        result = self.service.search_sources(self.saved, "needle", encoder=self.encoder)
        for key, value in (("rank", 99), ("content_sha256", "x"), ("excerpt", "fabricated"),
                           ("start", 999), ("relative_path", "elsewhere"), ("score", float("nan")),
                           ("score", result["results"][0]["score"] + 2e-6)):
            changed = copy.deepcopy(result)
            changed["results"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                cost.assert_parity(result, changed)
        close = copy.deepcopy(result)
        close["results"][0]["score"] += 5e-7
        cost.assert_parity(result, close)

    def test_complete_worker_synthetic_stages_and_same_state_parity(self):
        fixture = self.base / "fixtures"
        selected = []
        for language in ("en", "tr"):
            for number in range(24):
                relative = f"{language}/{number:02d}.md"
                payload = f"needle {language} {number}\r\nsource document".encode()
                path = fixture / "corpus" / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
                selected.append({"relative_path": relative, "fixture_path": "corpus/" + relative,
                                 "language": language, "content_sha256": cost.q.digest(payload)})
        chosen = cost.choose_workload(catalog(), queries())["queries"]
        ids = [row["query_id"] for row in chosen[:3]]
        frozen = {"context": {"model_dir": "unused", "fixtures": str(fixture)}, "settings": self.index.settings_dict(),
                  "workload": {"sizes": {"48": selected}, "queries": chosen, "warm_rounds": 5, "fullscan_query_ids": ids}}
        directory = self.base / "worker"
        actual_measure = cost.measure
        def discriminating_measure(name, *args, **kwargs):
            row = actual_measure(name, *args, **kwargs)
            if name == "indexed_warm":
                row["seconds"] = 1 if row["query_id"] in ids else 100
            return row
        with mock.patch.object(cost, "measure", side_effect=discriminating_measure), mock.patch.object(cost, "cold_cli") as cold:
            summary = cost.worker(frozen, 48, directory, encoder=FakeEncoder())
        cold.assert_not_called()  # Heavy worker never launches another model-bearing process.
        rows = cost.q.read_jsonl(directory / "rows.jsonl")
        self.assertEqual(summary["warm_count"], 50)
        self.assertEqual(summary["fullscan_count"], 3)
        self.assertEqual(summary["matched_query_ids"], ids)
        self.assertEqual(summary["matched_warm_count"], 15)
        self.assertEqual(summary["matched_warm_mean_seconds"], 1)
        self.assertEqual(summary["warm_mean_seconds"], 70.3)
        self.assertEqual(summary["warm_p50_seconds"], 100)
        low = next(row for row in summary["projections"] if row["query_count"] == 1 and row["update_count"] == 0)
        high = next(row for row in summary["projections"] if row["query_count"] == 10 and row["update_count"] == 0)
        self.assertAlmostEqual(high["indexed_seconds"] - low["indexed_seconds"], 9)
        self.assertEqual(len([row for row in rows if row["stage"] == "indexed_warmup"]), 10)
        self.assertEqual(len([row for row in rows if row["stage"].startswith("parity_passed_")]), 3)
        changed = next(row for row in rows if row["stage"] == "parity_passed_ten_percent_body")
        self.assertEqual(changed["changed_sources"], 5)
        for row in selected:
            path = fixture / row["fixture_path"]
            self.assertEqual(cost.q.file_hash(path), row["content_sha256"])


class EvidenceTests(unittest.TestCase):
    def test_lock_checks_actual_installed_versions(self):
        with tempfile.TemporaryDirectory() as temp:
            lock = Path(temp) / "lock.txt"
            lock.write_text("# exact\nnumpy==1\n", encoding="utf-8")
            with mock.patch.object(cost.importlib.metadata, "version", return_value="2"):
                with self.assertRaisesRegex(ValueError, "differs from lock"):
                    cost.lock_versions(lock)
            with mock.patch.object(cost.importlib.metadata, "version", return_value="1"):
                self.assertEqual(cost.lock_versions(lock), {"numpy": "1"})

    def test_freeze_binds_actual_runtime_weights_dependencies_and_prospective_files(self):
        context = cost.q.Context(ROOT, ROOT, ROOT, ROOT, ROOT / "pyproject.toml", "a" * 40)
        with mock.patch.object(cost.q, "capture_identity", return_value={"actual": "verified by P05"}) as capture:
            with mock.patch.object(cost, "lock_versions", return_value={"package": "1"}):
                result = cost.identity(context)
        capture.assert_called_once_with(context)
        self.assertEqual(result["actual"], "verified by P05")
        self.assertEqual(result["installed_lock_versions"], {"package": "1"})
        self.assertEqual(set(result["cost_files"]), {"tools/measure_costs.py", "tests/test_costs.py", "docs/MALIYET_PROTOKOLU.md"})

    def test_modified_frozen_workload_reference_and_identity_fail_before_inference(self):
        workload = cost.choose_workload(catalog(), queries())
        frozen = {"version": cost.VERSION, "kind": "prospective-cost-freeze",
                  "context": {"project": str(ROOT), "evaluation": str(ROOT), "fixtures": str(ROOT),
                              "model_dir": str(ROOT), "dependency_lock": str(ROOT / "pyproject.toml"),
                              "product_commit": "a" * 40},
                  "identity": {"x": 1}, "references": {}, "workload": workload}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "freeze.json"
            authority = Path(temp) / "authority.json"
            cost.q.write_new(authority, {"settings": {"weak_threshold": .5}})
            frozen["settings"] = {"weak_threshold": .5}
            frozen["references"] = {"quality_settings": cost.q.artifact(authority)}
            cost.q.write_new(path, frozen)
            with mock.patch.object(cost, "identity", return_value={"x": 2}):
                with self.assertRaisesRegex(ValueError, "changed"):
                    cost.read_freeze(path)
            with mock.patch.object(cost, "identity", return_value={"x": 1}), mock.patch.object(cost.q, "load_catalog", return_value=catalog()), mock.patch.object(cost.q, "read_jsonl", return_value=queries()):
                self.assertEqual(cost.read_freeze(path)["workload"], workload)
                changed = copy.deepcopy(frozen)
                changed["workload"]["warm_rounds"] = 9
                path.unlink()
                cost.q.write_new(path, changed)
                with self.assertRaisesRegex(ValueError, "workload changed"):
                    cost.read_freeze(path)
                changed = copy.deepcopy(frozen)
                changed["references"] = {"x": {"path": str(path), "sha256": "wrong"}}
                path.unlink()
                cost.q.write_new(path, changed)
                with self.assertRaisesRegex(ValueError, "evidence changed"):
                    cost.read_freeze(path)

    def test_new_output_only_and_failure_preserves_invocation(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            with mock.patch.object(cost, "ROOT", base):
                allowed = base / "artifacts/local/new"
                self.assertEqual(cost.allowed_output(allowed), allowed.resolve())
                with self.assertRaisesRegex(ValueError, "below"):
                    cost.allowed_output(base / "fixtures/new")
                args = argparse_stub(output=str(allowed), freeze="unused")
                with mock.patch.object(cost, "read_freeze", side_effect=ValueError("identity drift")):
                    with self.assertRaisesRegex(ValueError, "identity drift"):
                        cost.run(args)
                self.assertEqual(cost.q.read_json(allowed / "failure.json")["status"], "failed")
                original = (allowed / "failure.json").read_bytes()
                with self.assertRaisesRegex(ValueError, "never overwrite"):
                    cost.run(args)
                self.assertEqual((allowed / "failure.json").read_bytes(), original)
            immutable = base / "immutable.json"
            cost.q.write_new(immutable, {"first": 1})
            with self.assertRaises(FileExistsError):
                cost.q.write_new(immutable, {"second": 2})

    def test_sampler_marks_missing_rss_unavailable(self):
        with mock.patch.object(cost, "rss", return_value={"rss_bytes": None, "error": "OSError: ps unavailable"}):
            with cost.Sampler(123) as sampling:
                pass
        self.assertEqual(sampling.result()["status"], "unavailable")
        self.assertIsNone(sampling.result()["sampled_peak_bytes"])
        self.assertEqual(sampling.result()["samples"][0]["error"], "OSError: ps unavailable")

    def test_rss_preserves_real_failure_cause(self):
        with mock.patch.object(cost.subprocess, "run", side_effect=FileNotFoundError("ps binary missing")):
            value = cost.rss(123)
        self.assertIsNone(value["rss_bytes"])
        self.assertIn("FileNotFoundError", value["error"])
        self.assertIn("ps binary missing", value["error"])

    def test_cold_cli_timer_stops_before_final_sampler_join_and_probe(self):
        clock = {"value": 10}
        process = mock.Mock(pid=456, returncode=0)
        def communicate():
            clock["value"] = 20
            return b'{"results":[]}', b''
        process.communicate.side_effect = communicate
        class SlowFinalProbe:
            def __init__(self, pid):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                clock["value"] = 120
            def result(self):
                return {"samples": []}
        with tempfile.TemporaryDirectory() as temp:
            with mock.patch.object(cost.subprocess, "Popen", return_value=process), mock.patch.object(cost, "Sampler", SlowFinalProbe), mock.patch.object(cost.time, "perf_counter", side_effect=lambda: clock["value"]):
                row = cost.cold_cli("index", "query", "model", Path(temp))
        self.assertEqual(row["seconds"], 10)
        self.assertFalse(row["controller_model_runtime_imported"])

    def test_outer_driver_runs_cold_cli_only_after_heavy_worker_exited(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            output = base / "artifacts/local/run"
            freeze = base / "freeze.json"
            cost.q.write_new(freeze, {"synthetic": True})
            response = {"status": "ok", "query": "needle", "results": []}
            frozen = {"context": {"fixtures": str(base / "fixtures"), "evaluation": str(base / "labels"),
                                   "model_dir": str(base / "model")}, "historical_acquisition": {},
                      "workload": {"queries": [{"query_id": "q0", "text": "needle"}]}}
            events = []
            def exited(command, **kwargs):
                size = int(command[command.index("--size") + 1])
                directory = Path(command[command.index("--output") + 1])
                directory.mkdir()
                cost.q.write_new(directory / "summary.json", {"synthetic": True})
                cost.append_row(directory / "rows.jsonl", {"stage": "indexed_warmup", "query_id": "q0", "result": response})
                events.append(f"exited-{size}")
                return cost.subprocess.CompletedProcess(command, 0, b"synthetic", b"")
            def cold(index, query, model, directory):
                self.assertEqual(events, ["exited-0", "exited-48"])
                records = cost.q.read_jsonl(output / "processes.jsonl")
                self.assertEqual(records[-1]["stage"], "worker_exited")
                self.assertEqual(records[-1]["size"], 48)
                events.append("cold")
                return {"stage": "cold_cli", "result": response, "seconds": 7}
            with mock.patch.object(cost, "ROOT", base), mock.patch.object(cost, "SIZES", (48,)), mock.patch.object(cost, "read_freeze", return_value=frozen), mock.patch.object(cost.subprocess, "run", side_effect=exited), mock.patch.object(cost, "cold_cli", side_effect=cold):
                report = cost.run(argparse_stub(output=str(output), freeze=str(freeze)))
            self.assertEqual(events, ["exited-0", "exited-48", "cold"])
            self.assertEqual(report["workers"]["48"]["cold_cli_seconds"], 7)
            self.assertEqual(cost.q.read_jsonl(output / "48/rows.jsonl")[-1]["stage"], "cold_cli")

    def test_worker_rejects_freeze_drift_before_loading_model(self):
        with mock.patch.object(cost.q, "file_hash", return_value="changed"):
            with mock.patch.object(cost, "worker", side_effect=AssertionError("must not load")):
                with contextlib.redirect_stderr(io.StringIO()):
                    status = cost.main(["_worker", "--freeze", "unused", "--output", "unused", "--size", "48",
                                        "--expected-freeze-hash", "original"])
        self.assertEqual(status, 2)


def argparse_stub(**values):
    from argparse import Namespace
    return Namespace(**values)


if __name__ == "__main__":
    unittest.main()
