"""Synthetic P05 checks: arithmetic, frozen evidence and pre-scoring eligibility.

No real E5, final query contents, network or platform acceptance is exercised.
"""
from __future__ import annotations

import copy
import contextlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("_product_quality", ROOT / "tools/evaluate_product.py")
quality = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = quality
SPEC.loader.exec_module(quality)


def source(relative, language="en", group="g0", text="A literal source.\n"):
    payload = text.encode("utf-8")
    return {"source_id": quality.digest(relative.encode()), "relative_path": relative,
            "fixture_path": "corpus/" + relative, "original_document_id": relative,
            "language": language, "group_id": group,
            "content_sha256": quality.digest(payload), "source_url": "fixture://synthetic",
            "_bytes": payload, "_text": text}


def catalog480():
    sources = []
    for language in ("en", "tr"):
        for group in range(48):
            for paragraph in range(5):
                relative = f"{language}/{group:02d}-{paragraph}.md"
                marker = "winner" if group == paragraph == 0 else "distractor"
                sources.append(source(relative, language, f"g{group}", f"{marker} {relative}\n"))
    return {row["source_id"]: row for row in sources}


def query(identity, *, answerable=True, language="en", group="g0", relevant=(), target=None):
    row = {"query_id": identity, "split": "dev", "language": language, "text": "find the source",
           "answerable": answerable, "group_id": group, "query_family_id": "qf0",
           "paragraph_family_id": "pf0", "relevant_source_ids": list(relevant),
           "exclude_group_ids": [] if answerable else [group]}
    if target is not None:
        row["target_language"] = target
    return row


def calibration_rows(positive, negative):
    return [{"query_id": f"{label}-{i}", "split": "dev", "answerable": label, "top_score": score}
            for label, scores in ((True, positive), (False, negative)) for i, score in enumerate(scores)]


def measured_rows(hits=54, panel="mixed"):
    rows = []
    directions = [None] if panel == "mixed" else ["en-en", "en-tr", "tr-en", "tr-tr"]
    for direction in directions:
        count = 60 if panel == "mixed" else 30
        for answerable in (True, False):
            for i in range(count):
                hit = i < hits if answerable else None
                rows.append({"query_id": f"{direction}-{answerable}-{i}", "split": "final", "panel": panel,
                             "answerable": answerable, "language": "en" if i % 2 else "tr",
                             "direction": direction, "hit5": hit, "same_language_hit5": hit,
                             "cross_language_hit5": hit, "top_status": "candidate"})
    return rows


class CalibrationTests(unittest.TestCase):
    def test_balanced_accuracy_maximum_and_conservative_tie(self):
        # Both .15 and .75 yield BA=.75. The higher .75 must win.
        result = quality.calibrate_threshold(calibration_rows([.2, .8], [.1, .7]))
        self.assertAlmostEqual(result["threshold"], .75)
        self.assertEqual(result["balanced_accuracy"], .75)
        self.assertEqual((result["positive_candidate"], result["negative_weak"]), (1, 2))

    def test_balanced_accuracy_does_not_turn_into_class_accuracy(self):
        result = quality.calibrate_threshold(calibration_rows([.2], [.1, .3, .4]))
        self.assertAlmostEqual(result["threshold"], .15)
        self.assertAlmostEqual(result["balanced_accuracy"], 2 / 3)

    def test_constant_scores_choose_finite_all_weak_boundary(self):
        result = quality.calibrate_threshold(calibration_rows([.5] * 40, [.5] * 40))
        self.assertEqual(result["threshold"], math.nextafter(.5, math.inf))
        self.assertEqual(result["balanced_accuracy"], .5)
        self.assertEqual((result["positive_candidate"], result["negative_weak"]), (0, 40))

    def test_adjacent_scores_and_all_candidate_boundary(self):
        upper = math.nextafter(.5, math.inf)
        values = quality.threshold_candidates([.5, upper])
        self.assertEqual(values, [.5, upper, math.nextafter(upper, math.inf)])

    def test_non_dev_duplicates_missing_class_and_nonfinite_fail(self):
        valid = calibration_rows([.8], [.2])
        variants = [[], [valid[0]], valid + [valid[0]],
                    [{**valid[0], "split": "selection"}, valid[1]],
                    [{**valid[0], "top_score": float("nan")}, valid[1]],
                    [{**valid[0], "top_score": None}, valid[1]],
                    [{**valid[0], "top_score": True}, valid[1]]]
        for rows in variants:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                quality.calibrate_threshold(rows)


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("/synthetic-quality-corpus")
        self.sources = [source(f"{i}.md", "en" if i % 2 else "tr") for i in range(6)]
        self.catalog = {row["source_id"]: row for row in self.sources}
        self.query = query("q", relevant=[self.sources[5]["source_id"]])

    def response(self, threshold=.7):
        results = []
        for i, row in enumerate(self.sources[:5]):
            score = .9 - i / 10
            results.append({"source_id": row["source_id"], "relative_path": row["relative_path"],
                            "path": str(self.root / row["relative_path"]), "rank": i + 1, "score": score,
                            "content_sha256": row["content_sha256"], "excerpt": row["_text"],
                            "start": 0, "end": len(row["_text"]), "exact_matches": [],
                            "match_status": "weak" if score < threshold else "candidate"})
        return {"schema_version": "1.0", "status": "ok", "query": self.query["text"],
                "snapshot_id": "a" * 64, "results": results, "warnings": []}

    def score(self, response=None, threshold=.7, query_row=None):
        return quality.score_response(query_row or self.query, response or self.response(threshold),
                                      self.catalog, self.root, threshold, "mixed")

    def test_rank_five_counts_rank_six_does_not(self):
        self.assertFalse(self.score()["hit5"])
        rank5 = {**self.query, "relevant_source_ids": [self.sources[4]["source_id"]]}
        result = self.score(query_row=rank5)
        self.assertTrue(result["hit5"])
        self.assertEqual(result["first_relevant_rank"], 5)

    def test_two_translations_are_one_hit_with_overlapping_language_breakdown(self):
        row = {**self.query, "relevant_source_ids": [s["source_id"] for s in self.sources[:2]]}
        result = self.score(query_row=row)
        self.assertTrue(result["hit5"])
        self.assertTrue(result["same_language_hit5"])
        self.assertTrue(result["cross_language_hit5"])
        self.assertEqual(result["first_relevant_rank"], 1)

    def test_all_weak_candidates_stay_visible_and_equality_is_candidate(self):
        result = self.score(threshold=1.1)
        self.assertEqual(len(result["response"]["results"]), 5)
        self.assertTrue(all(r["match_status"] == "weak" for r in result["response"]["results"]))
        equal = self.score(threshold=.9)
        self.assertEqual(equal["response"]["results"][0]["match_status"], "candidate")

    def test_broken_result_evidence_is_not_repaired_into_success(self):
        for field, value in (("source_id", "f" * 64), ("score", float("inf")),
                             ("content_sha256", "f" * 64), ("excerpt", "invented"),
                             ("rank", 3), ("path", "/other/source.md"), ("match_status", "weak")):
            response = self.response()
            response["results"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.score(response)
        duplicate = self.response()
        duplicate["results"][1] = duplicate["results"][0].copy()
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.score(duplicate)
        missing = self.response()
        missing["results"].pop()
        with self.assertRaisesRegex(ValueError, "omitted"):
            self.score(missing)

    def test_exact_53_fail_54_pass_and_negative_denominator(self):
        for hits, passed in ((53, False), (54, True)):
            result = quality.summarize(measured_rows(hits), split="final", panel="mixed", expected_positive=60)
            self.assertEqual(result["quality_gate"], {"minimum_hits": 54, "denominator": 60, "passed": passed})
            self.assertEqual(result["hit5"], hits / 60)
            self.assertEqual(result["controlled_absence_queries"], 60)
            self.assertEqual(result["same_language_hits"], hits)
            self.assertEqual(result["cross_language_hits"], hits)

    def test_historical_directions_have_no_mixed_final_gate(self):
        result = quality.summarize(measured_rows(27, "historical"), split="final", panel="historical",
                                   expected_positive=120)
        self.assertIsNone(result["quality_gate"])
        self.assertEqual(result["positive_queries"], 120)
        for direction in result["directions"].values():
            self.assertEqual((direction["positive_queries"], direction["controlled_absence_queries"]), (30, 30))
            self.assertEqual(direction["hit5"], .9)
            self.assertIsNone(direction["quality_gate"])

    def test_duplicate_and_incomplete_runs_fail(self):
        rows = measured_rows()
        for broken in (rows + [rows[0]], rows[:-1]):
            with self.assertRaises(ValueError):
                quality.summarize(broken, split="final", panel="mixed", expected_positive=60)


class FixtureEncoder:
    spec = {"repo": "fixture/not-e5", "revision": "1", "dimension": 3}

    def __init__(self):
        self.calls = []

    def encode(self, texts, role="document"):
        texts = list(texts)
        self.calls.append((role, texts))
        return [[1., 0., 0.] if role == "query" or "winner" in text else [0., 1., 0.] for text in texts]


class EligibilityTests(unittest.TestCase):
    def test_public_scorer_aggregates_chunks_into_five_distinct_files(self):
        words = ["distractor"] * 60 + ["winner"] * 60
        long = source("many-chunks.md", text=" ".join(words) + "\n")
        others = [source(f"other-{i}.md", text=f"distractor document {i}\n") for i in range(5)]
        catalog = {row["source_id"]: row for row in [long, *others]}
        q = query("multichunk", relevant=[long["source_id"]])
        with tempfile.TemporaryDirectory() as temporary:
            views = quality.ProductViews(catalog, Path(temporary) / "views", FixtureEncoder(), .5)
            response, root, eligible = views.search(q)
            result = quality.score_response(q, response, eligible, root, .5, "mixed")
        self.assertEqual(len({row["source_id"] for row in response["results"]}), 5)
        self.assertEqual(response["results"][0]["source_id"], long["source_id"])
        self.assertEqual(response["results"][0]["score"], 1.)
        self.assertEqual(response["results"][0]["start"], len("distractor ") * 48)
        self.assertTrue(result["hit5"])

    def test_actual_product_mixed_and_historical_views_remove_before_scoring(self):
        catalog = catalog480()
        positive_ids = [key for key, s in catalog.items() if s["relative_path"] in {"en/00-0.md", "tr/00-0.md"}]
        positive = query("positive", relevant=positive_ids)
        negative = query("negative", answerable=False)
        removed = [key for key, s in catalog.items() if s["group_id"] == "g0"]
        negative.update(excluded_source_ids=removed, removed_positive_source_ids=positive_ids,
                        eligible_source_count=470)
        quality.validate_queries([positive, negative], catalog, "dev", "mixed", expected_count=2)
        encoder = FixtureEncoder()
        with tempfile.TemporaryDirectory() as temporary:
            views = quality.ProductViews(catalog, Path(temporary) / "views", encoder, .5)
            main, root, sources = views.search(positive)
            self.assertEqual(len(sources), 480)
            self.assertTrue(quality.score_response(positive, main, sources, root, .5, "mixed")["hit5"])
            response, root, eligible = views.search(negative)
            self.assertEqual(len(eligible), 470)
            self.assertFalse(set(removed) & eligible.keys())
            self.assertEqual(len(response["results"]), 5)
            self.assertFalse(set(removed) & {row["source_id"] for row in response["results"]})
            self.assertTrue(all(row["match_status"] == "weak" for row in response["results"]))
            for answerable, expected in ((True, 240), (False, 235)):
                historical = query(f"historical-{answerable}", answerable=answerable, target="en",
                                   relevant=[key for key in positive_ids if catalog[key]["language"] == "en"]
                                   if answerable else [])
                response, root, eligible = views.search(historical)
                self.assertEqual(len(eligible), expected)
                self.assertTrue(all(s["language"] == "en" for s in eligible.values()))
                quality.score_response(historical, response, eligible, root, .5, "historical")
            self.assertEqual(len([call for call in encoder.calls if call[0] == "document"]), 1)
            self.assertTrue(all(record["build"]["encoded_chunks"] == 0 for record in views.records[1:]))

    def test_backup_includes_committed_wal_rows(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            original = base / "original"
            original.mkdir()
            with contextlib.closing(sqlite3.connect(original / "index.sqlite3")) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("CREATE TABLE probe (value TEXT)")
                connection.execute("INSERT INTO probe VALUES ('committed-in-WAL')")
                connection.commit()
                copied = base / "copied"
                quality.backup_index(original, copied)
                with contextlib.closing(sqlite3.connect(copied / "index.sqlite3")) as result:
                    self.assertEqual(result.execute("SELECT value FROM probe").fetchall(), [("committed-in-WAL",)])

    def test_wrong_removal_labels_and_duplicate_query_text_fail(self):
        catalog = catalog480()
        positives = [key for key, s in catalog.items() if s["relative_path"] in {"en/00-0.md", "tr/00-0.md"}]
        yes = query("yes", relevant=positives)
        no = query("no", answerable=False)
        removed = [key for key, s in catalog.items() if s["group_id"] == "g0"]
        no.update(excluded_source_ids=removed, removed_positive_source_ids=positives, eligible_source_count=470)
        for changed in ({**no, "eligible_source_count": 475},
                        {**no, "excluded_source_ids": removed[:5]}):
            with self.assertRaises(ValueError):
                quality.validate_queries([yes, changed], catalog, "dev", "mixed")
        with self.assertRaisesRegex(ValueError, "Duplicate query text"):
            quality.validate_queries([yes, no, {**yes, "query_id": "different-id"}], catalog, "dev", "mixed")


class FreezeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.identity = {"version": quality.VERSION, "sources_sha256": "source-hash",
                         "settings": quality.FIXED_SETTINGS, "model_revision": "synthetic",
                         "dependency_lock_sha256": "lock-hash"}
        self.source_freeze = self.base / "source-freeze.json"
        quality.write_new(self.source_freeze, {"version": quality.VERSION, "identity": self.identity})
        self.rows_path = self.base / "rows.jsonl"
        self.rows = calibration_rows([.8] * 40, [.2] * 40)
        self.rows_path.write_bytes(b"".join(quality.canonical(row) + b"\n" for row in self.rows))
        self.calibration = self.base / "calibration.json"
        small = [source("en.md"), source("tr.md", "tr")]
        views = quality.ProductViews({s["source_id"]: s for s in small}, self.base / "dev-views", FixtureEncoder(), None)
        self.vector_freeze = self.base / "vector-freeze.json"
        self.vector_hash = quality.vector_fingerprint(views.base[1])
        quality.write_new(self.vector_freeze, {"version": quality.VERSION,
                                               "index_path": str(views.base[1]),
                                               "source_vectors_sha256": self.vector_hash})
        self.calibration_data = {"version": quality.VERSION, "status": "complete",
                                 "calibration": quality.calibrate_threshold(self.rows),
                                 "artifacts": {"source_freeze": quality.artifact(self.source_freeze),
                                               "vector_freeze": quality.artifact(self.vector_freeze),
                                               "rows": quality.artifact(self.rows_path)}}
        quality.write_new(self.calibration, self.calibration_data)
        self.settings = {**quality.FIXED_SETTINGS, "weak_threshold": .5}
        self.frozen_data = {"version": quality.VERSION, "kind": "final-settings-freeze", "identity": self.identity,
                            "calibration_artifact": quality.artifact(self.calibration), "settings": self.settings,
                            "source_vectors_sha256": self.vector_hash,
                            "settings_sha256": quality.digest(quality.canonical(self.settings))}
        self.frozen = self.base / "freeze.json"
        quality.write_new(self.frozen, self.frozen_data)

    def test_freeze_recomputes_dev_threshold_and_accepts_unchanged_evidence(self):
        with mock.patch.object(quality, "capture_identity", return_value=self.identity):
            frozen = quality.load_freeze(self.frozen, object())
        self.assertEqual(frozen["settings"]["weak_threshold"], .5)

    def test_source_model_configuration_and_lock_drift_fail(self):
        for key in ("sources_sha256", "model_revision", "dependency_lock_sha256", "settings"):
            changed = {**self.identity, key: "changed"}
            with self.subTest(key=key), mock.patch.object(quality, "capture_identity", return_value=changed):
                with self.assertRaisesRegex(ValueError, "Frozen inputs"):
                    quality.load_freeze(self.frozen, object())

    def test_modified_threshold_or_raw_calibration_fails(self):
        changed = copy.deepcopy(self.frozen_data)
        changed["settings"]["weak_threshold"] = .9
        changed["settings_sha256"] = quality.digest(quality.canonical(changed["settings"]))
        other = self.base / "modified-freeze.json"
        quality.write_new(other, changed)
        with mock.patch.object(quality, "capture_identity", return_value=self.identity):
            with self.assertRaisesRegex(ValueError, "settings mismatch"):
                quality.load_freeze(other, object())
            self.rows_path.write_bytes(self.rows_path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "evidence changed"):
                quality.load_freeze(self.frozen, object())

    def test_hash_validation_checks_actual_bytes_and_safe_paths(self):
        quality.verify_records(self.base, {"rows.jsonl": {"bytes": self.rows_path.stat().st_size,
                                                         "sha256": quality.file_hash(self.rows_path)}})
        with self.assertRaisesRegex(ValueError, "hash/size"):
            quality.verify_records(self.base, {"rows.jsonl": {"bytes": 0, "sha256": "a" * 64}})
        with self.assertRaises(ValueError):
            quality.safe_file(self.base, "../outside")

    def test_immutable_writes_and_existing_run_prevent_inference(self):
        original = self.frozen.read_bytes()
        with self.assertRaises(FileExistsError):
            quality.write_new(self.frozen, {"changed": True})
        self.assertEqual(self.frozen.read_bytes(), original)
        with mock.patch.object(quality, "model_encoder") as encoder, contextlib.redirect_stderr(io.StringIO()):
            status = quality.main(["evaluate", "--model-dir", str(self.base), "--dependency-lock", str(self.frozen),
                                   "--product-commit", "a" * 40, "--freeze", str(self.frozen),
                                   "--split", "final", "--panel", "mixed", "--output", str(self.base)])
            self.assertEqual(status, 2)
            encoder.assert_not_called()

    def test_freeze_command_does_not_construct_model(self):
        context = quality.Context(self.base, self.base / "labels", self.base / "fixtures",
                                  self.base / "model", self.frozen, "a" * 40)
        destination = self.base / "new-freeze.json"
        with mock.patch.object(quality, "_context", return_value=context), \
                mock.patch.object(quality, "capture_identity", return_value=self.identity), \
                mock.patch.object(quality, "model_encoder") as encoder, contextlib.redirect_stdout(io.StringIO()):
            status = quality.main(["freeze", "--model-dir", str(self.base), "--dependency-lock", str(self.frozen),
                                   "--product-commit", "a" * 40, "--calibration", str(self.calibration),
                                   "--output", str(destination)])
        self.assertEqual(status, 0)
        encoder.assert_not_called()
        self.assertEqual(quality.read_json(destination)["settings"], self.settings)


class RuntimeBindingTests(unittest.TestCase):
    def test_actual_imported_source_paths_and_hashes_are_bound_to_checkout(self):
        records = quality.runtime_binding(ROOT)
        self.assertEqual(len(records), 6)
        for entry in records.values():
            self.assertEqual(entry["sha256"], quality.file_hash(ROOT / entry["file"]))

    def test_identical_package_in_another_pythonpath_is_rejected_before_inference(self):
        with tempfile.TemporaryDirectory() as temporary:
            copy_root = Path(temporary).resolve()
            shutil.copytree(ROOT / "src/kaynak_arama", copy_root / "kaynak_arama",
                            ignore=shutil.ignore_patterns("__pycache__"))
            script = """
import importlib.util,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('_quality_binding',sys.argv[1])
module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
try:
    module.runtime_binding(Path(sys.argv[2]))
except ValueError as error:
    print(str(error));raise SystemExit(0)
raise SystemExit('Wrong PYTHONPATH was accepted')
"""
            result = subprocess.run([sys.executable, "-B", "-c", script,
                                     str(ROOT / "tools/evaluate_product.py"), str(ROOT)],
                                    env={**os.environ, "PYTHONPATH": str(copy_root), "PYTHONDONTWRITEBYTECODE": "1"},
                                    cwd=copy_root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Imported runtime differs from checkout", result.stdout)


class CommandLifecycleTests(unittest.TestCase):
    """Execute the real orchestration against wholly invented data/model bytes."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.project = self.base / "project"
        self.fixtures = self.base / "fixtures"
        self.labels = self.base / "labels"
        self.model = self.base / "not-a-model"
        for path in (self.project, self.fixtures, self.labels, self.model):
            path.mkdir()
        self.lock = self.base / "synthetic-lock.txt"
        self.lock.write_bytes(b"synthetic-test-only==0\n")
        self.context = quality.Context(self.project, self.labels, self.fixtures, self.model, self.lock, "a" * 40)
        model_bytes = b"These are invented model bytes; no model is loaded.\n"
        (self.model / "synthetic.bin").write_bytes(model_bytes)
        spec = {"revision": "synthetic-not-e5", "files": [
            {"repository_path": "synthetic.bin", "bytes": len(model_bytes), "sha256": quality.digest(model_bytes)}]}
        for relative, payload in {
            "src/kaynak_arama/model_spec.json": quality.canonical(spec),
            "src/kaynak_arama/service.py": b"# synthetic identity only\n",
            "pyproject.toml": b"# synthetic identity only\n",
            "tools/evaluate_product.py": b"# synthetic identity only\n",
            "tools/prepare_evaluation.py": b"# synthetic generator identity only\n",
            "docs/KALITE_PROTOKOLU.md": b"Synthetic protocol identity only.\n",
        }.items():
            path = self.project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
        catalog = catalog480()
        for row in catalog.values():
            target = self.fixtures / row["fixture_path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(row["_bytes"])
        source_rows = [{key: value for key, value in row.items() if not key.startswith("_")}
                       for row in catalog.values()]
        self._jsonl(self.labels / "sources.jsonl", source_rows)
        for group, (split, count) in enumerate(quality.SPLITS.items()):
            positives, negatives, originals = [], [], []
            gold = [row for row in catalog.values()
                    if row["relative_path"] in {f"en/{group:02d}-0.md", f"tr/{group:02d}-0.md"}]
            for language in ("en", "tr"):
                for i in range(count // 2):
                    for answerable in (True, False):
                        row = query(f"{split}-{language}-{i}-{answerable}", answerable=answerable,
                                    language=language, group=f"g{group}",
                                    relevant=[g["source_id"] for g in gold] if answerable else [])
                        row.update(split=split, text=f"Invented {language} question {split} {i}",
                                   query_family_id=f"family-{split}-{i}", paragraph_family_id=f"paragraph-{split}")
                        if answerable:
                            positives.append(row)
                        else:
                            row.update(excluded_source_ids=[key for key, s in catalog.items() if s["group_id"] == f"g{group}"],
                                       removed_positive_source_ids=[g["source_id"] for g in gold], eligible_source_count=470)
                            negatives.append(row)
                        for target in ("en", "tr"):
                            source_row = next(g for g in gold if g["language"] == target)
                            originals.append({"id": f"original-{row['query_id']}-{target}", "text": row["text"],
                                              "language": language, "target_language": target, "answerable": answerable,
                                              "group_id": row["group_id"], "exclude_group_ids": row["exclude_group_ids"],
                                              "relevant_ids": [source_row["original_document_id"]] if answerable else [],
                                              "evidence": {"query_family_id": row["query_family_id"],
                                                           "paragraph_family_id": row["paragraph_family_id"]}})
            self._jsonl(self.labels / f"queries-{split}.jsonl", positives)
            self._jsonl(self.labels / f"controlled-absence-{split}.jsonl", negatives)
            self._jsonl(self.fixtures / f"queries-{split}.jsonl", originals)
        original_records = {path.relative_to(self.fixtures).as_posix(): self._record(path)
                            for path in self.fixtures.rglob("*") if path.is_file()}
        quality.write_new(self.fixtures / "manifest.json", {"files": original_records})
        manifest = {"schema_version": "mixed-xquad-v1", "sources": {"total": 480, "by_language": {"en": 240, "tr": 240}},
                    "splits": {name: {"answerable_queries": count, "controlled_absence_queries": count}
                               for name, count in quality.SPLITS.items()},
                    "generator_sha256": quality.file_hash(self.project / "tools/prepare_evaluation.py"),
                    "input_files": {"manifest.json": self._record(self.fixtures / "manifest.json")},
                    "output_files": {path.name: self._record(path) for path in self.labels.iterdir()}}
        quality.write_new(self.labels / "manifest.json", manifest)

    @staticmethod
    def _jsonl(path, rows):
        path.write_bytes(b"".join(quality.canonical(row) + b"\n" for row in rows))

    @staticmethod
    def _record(path):
        return {"sha256": quality.file_hash(path), "bytes": path.stat().st_size}

    def command(self, name, output, *extra):
        args = [name, "--model-dir", str(self.model), "--dependency-lock", str(self.lock),
                "--product-commit", "a" * 40, "--output", str(output), *map(str, extra)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(quality, "_context", return_value=self.context), \
                mock.patch.object(quality, "runtime_binding", return_value={}), \
                mock.patch.object(quality, "model_encoder", side_effect=lambda context: FixtureEncoder()), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = quality.main(args)
        self.assertEqual(result, 0, stderr.getvalue())
        return json.loads(stdout.getvalue())

    def test_calibrate_freeze_selection_final_and_historical_lifecycle(self):
        calibration_dir = self.base / "dev-run"
        calibrated = self.command("calibrate", calibration_dir)
        self.assertEqual(calibrated["calibration"]["threshold"], .5)
        self.assertEqual(calibrated["calibration"]["positive_count"], 40)
        frozen = self.base / "freeze.json"
        self.command("freeze", frozen, "--calibration", calibration_dir / "calibration.json")
        reusable = calibration_dir / "views/base/index"
        for split, panel in (("selection", "mixed"), ("final", "mixed"), ("final", "historical")):
            output = self.base / f"{split}-{panel}"
            result = self.command("evaluate", output, "--freeze", frozen, "--split", split,
                                  "--panel", panel, "--reuse-index", reusable)
            expected = quality.SPLITS[split] * (1 if panel == "mixed" else 2)
            self.assertEqual(result["summary"]["positive_queries"], expected)
            self.assertEqual(result["summary"]["controlled_absence_queries"], expected)
            self.assertEqual(len(quality.read_jsonl(output / "rows.jsonl")), expected * 2)
            metadata = quality.read_json(output / "summary.json")
            self.assertTrue(all(view["build"]["encoded_chunks"] == 0 for view in metadata["views"]))
        # The synthetic final deliberately misses group2; a failed quality gate
        # is recorded as false while the completed run remains inspectable.
        final = quality.read_json(self.base / "final-mixed/summary.json")
        self.assertFalse(final["summary"]["quality_gate"]["passed"])
        original = (self.base / "final-mixed/rows.jsonl").read_bytes()
        with mock.patch.object(quality, "model_encoder") as encoder, contextlib.redirect_stderr(io.StringIO()):
            status = quality.main(["evaluate", "--model-dir", str(self.model), "--dependency-lock", str(self.lock),
                                   "--product-commit", "a" * 40, "--output", str(self.base / "final-mixed"),
                                   "--freeze", str(frozen), "--split", "final", "--panel", "mixed"])
        self.assertEqual(status, 2)
        encoder.assert_not_called()
        self.assertEqual((self.base / "final-mixed/rows.jsonl").read_bytes(), original)
        # Same source bytes/spec/keys, different valid normalized vectors. A
        # foreign cache must fail before final labels or model/query inference.
        class OtherVectors(FixtureEncoder):
            def encode(self, texts, role="document"):
                return [[0., 0., 1.] for text in texts]
        foreign = quality.ProductViews(catalog480(), self.base / "foreign-cache", OtherVectors(), None)
        with mock.patch.object(quality, "_context", return_value=self.context), \
                mock.patch.object(quality, "runtime_binding", return_value={}), \
                mock.patch.object(quality, "model_encoder") as encoder, \
                mock.patch.object(quality, "load_queries") as query_loader, contextlib.redirect_stderr(io.StringIO()):
            status = quality.main(["evaluate", "--model-dir", str(self.model), "--dependency-lock", str(self.lock),
                                   "--product-commit", "a" * 40, "--output", str(self.base / "bad-cache-final"),
                                   "--freeze", str(frozen), "--split", "final", "--panel", "mixed",
                                   "--reuse-index", str(foreign.base[1])])
        self.assertEqual(status, 2)
        encoder.assert_not_called()
        query_loader.assert_not_called()

    def test_real_input_hashes_detect_model_data_labels_code_and_lock_changes(self):
        with mock.patch.object(quality, "runtime_binding", return_value={}):
            before = quality.capture_identity(self.context)
            for path in (self.model / "synthetic.bin", self.fixtures / "corpus/en/00-0.md",
                         self.labels / "queries-final.jsonl", self.project / "src/kaynak_arama/service.py", self.lock):
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.subTest(path=path.name), self.assertRaises(ValueError):
                    quality.assert_identity(before, quality.capture_identity(self.context))
                path.write_bytes(original)
            quality.assert_identity(before, quality.capture_identity(self.context))


if __name__ == "__main__":
    unittest.main()
