"""Synthetic checks only: no E5 run, network, quality or platform claim.

The lexical rule deliberately skips lowercase queries and aliases/translations
need not match; a missing name does not prove an answer is absent.
"""
from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.insufficient_evidence import CorpusEvidence, apply_policy, extract_name
from experiments.insufficient_evidence import cli
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.service import build_index, search_sources


def response(query="Who is Ada Lovelace?", score=0.8):
    return {"schema_version": "1.0", "status": "ok", "query": query,
            "snapshot_id": "snapshot", "warnings": ["Scores are not probabilities"],
            "results": [{"source_id": "abc", "path": "/archive/note.md",
                         "relative_path": "note.md", "rank": 1, "score": score,
                         "content_sha256": "hash", "excerpt": "real evidence",
                         "start": 0, "end": 13, "match_status": "uncalibrated",
                         "exact_matches": [{"start": 0, "end": 4}]}]}


class PolicyTests(unittest.TestCase):
    def test_boundary_accepted_full_body_and_nested_values_independent(self):
        raw = response(score=0.8)
        before = deepcopy(raw)
        output = apply_policy(raw, threshold=0.8)
        self.assertEqual(output, raw)
        output["results"][0]["exact_matches"][0]["start"] = 99
        output["warnings"].append("new")
        self.assertEqual(raw, before)

    def test_below_threshold_rejects_without_mutating_raw(self):
        raw = response(score=0.799999)
        before = deepcopy(raw)
        output = apply_policy(raw, threshold=0.8)
        self.assertEqual(output["status"], "insufficient_evidence")
        self.assertEqual(output["reason_code"], "score_below_threshold")
        self.assertEqual(output["results"], [])
        self.assertIn("deney", output["message"])
        self.assertEqual(raw, before)
        self.assertEqual(output["snapshot_id"], raw["snapshot_id"])

    def test_maximum_result_score_used(self):
        raw = response(score=-0.9)
        raw["results"].append({**raw["results"][0], "score": 0.5, "rank": 2})
        self.assertEqual(apply_policy(raw, threshold=0.5), raw)

    def test_threshold_explicit_and_finite(self):
        with self.assertRaises(TypeError):
            apply_policy(response())
        for threshold in (float("nan"), float("inf"), -float("inf"), True, None, "0.8"):
            with self.subTest(threshold=threshold), self.assertRaises(ValueError):
                apply_policy(response(), threshold=threshold)

    def test_score_is_not_restricted_to_probabilities(self):
        raw = response(score=-0.3)
        self.assertEqual(apply_policy(raw, threshold=-0.3), raw)
        self.assertEqual(apply_policy(raw, threshold=1.1)["reason_code"], "score_below_threshold")

    def test_non_ok_semantics_and_independent_copy(self):
        empty = {"status": "empty_archive", "results": [], "warnings": []}
        error = SourceSearchError("INDEX_BUSY", "busy", True).to_dict()
        for raw in (empty, error):
            output = apply_policy(raw, threshold=0.8)
            self.assertEqual(output, raw)
            self.assertIsNot(output, raw)
        output["error"]["retryable"] = False
        self.assertTrue(error["error"]["retryable"])

    def test_invalid_config_and_malformed_scores_raise(self):
        with self.assertRaises(ValueError):
            apply_policy(response(), threshold=0.8, mode="unknown")
        with self.assertRaises(ValueError):
            apply_policy(response(), threshold=0.8, mode="score_and_name")
        for score in (float("nan"), float("inf"), None, True, "0.9"):
            with self.subTest(score=score), self.assertRaises(ValueError):
                apply_policy(response(score=score), threshold=0.8)
        raw = response()
        raw["results"] = []
        with self.assertRaises(ValueError):
            apply_policy(raw, threshold=0.8)

    def test_absent_name_only_in_name_mode(self):
        corpus = CorpusEvidence.from_texts(["a different document"])
        raw = response(score=0.99)
        self.assertEqual(apply_policy(raw, threshold=0.8), raw)
        output = apply_policy(raw, threshold=0.8, mode="score_and_name", corpus=corpus)
        self.assertEqual(output["reason_code"], "name_absent")
        self.assertEqual(raw["status"], "ok")
        self.assertEqual(raw["results"][0]["score"], 0.99)

    def test_present_name_preserves_all_fields(self):
        corpus = CorpusEvidence.from_texts(["Computing: ADA LOVELACE, biography"])
        raw = response()
        self.assertEqual(apply_policy(raw, threshold=0.8, mode="score_and_name", corpus=corpus), raw)

    def test_score_rule_precedes_name_rule(self):
        output = apply_policy(response(score=0.1), threshold=0.8, mode="score_and_name",
                              corpus=CorpusEvidence.from_texts([]))
        self.assertEqual(output["reason_code"], "score_below_threshold")


class NameEvidenceTests(unittest.TestCase):
    def test_turkish_accents_case_and_decomposed_unicode(self):
        corpus = CorpusEvidence.from_texts(["YİĞİT BOSTANCI ve José García"])
        for name in ("yiğit bostancı", "Yigit Bostanci", "Yig\u0306it Bostancı",
                     "jose garcia", "JOSÉ GARCÍA"):
            with self.subTest(name=name):
                self.assertTrue(corpus.contains_name(name))

    def test_exact_adjacent_tokens_and_document_boundaries(self):
        corpus = CorpusEvidence.from_texts(["Ann Leeuwen", "Joanne Lee", "Ada middle Lovelace",
                                           "Ada", "Lovelace", "Alan—Turing"])
        for name in ("Ann Lee", "Ada Lovelace", "Alan Turin", "Joann Lee"):
            self.assertFalse(corpus.contains_name(name))
        self.assertTrue(corpus.contains_name("Alan Turing"))
        self.assertFalse(corpus.contains_name(""))

    def test_narrow_name_patterns(self):
        for query, expected in (("Yiğit Bostancı kimdir?", "Yiğit Bostancı"),
                                ("Who is Ada Lovelace?", "Ada Lovelace"),
                                ("WHO WAS Alan Turing?", "Alan Turing"),
                                ("Who is Jean-Paul Sartre?", "Jean-Paul Sartre")):
            self.assertEqual(extract_name(query), expected)

    def test_generic_clauses_and_unsupported_forms_skip_guard(self):
        for query in ("Who is responsible for safety?", "Who is Responsible For Safety?",
                      "Who is The President?", "Who was First To Discover This?",
                      "Who is Ada?", "Who is 123 Turing?", "Ada Lovelace hakkında bilgi",
                      "Who is Ada Lovelace and why?", "Proje Sorumlusu kimdir?"):
            self.assertIsNone(extract_name(query), query)

    def test_lowercase_user_example_and_casing_variants_are_known_limit(self):
        for query in ("yigit bostancı kimdir", "yigit bostancı kimdir?",
                      "Who is ada lovelace?", "who is ada Lovelace?"):
            self.assertIsNone(extract_name(query), query)
            raw = response(query=query, score=0.99)
            self.assertEqual(apply_policy(raw, threshold=0.8, mode="score_and_name",
                                          corpus=CorpusEvidence.from_texts([])), raw)
        self.assertEqual(extract_name("who is ADA LOVELACE?"), "ADA LOVELACE")

    def test_alias_and_cross_language_may_falsely_reject(self):
        corpus = CorpusEvidence.from_texts(["Samuel Clemens wrote novels. Lev Tolstoy was an author."])
        for query in ("Who is Mark Twain?", "Who was Leo Tolstoy?"):
            output = apply_policy(response(query=query), threshold=0.8,
                                  mode="score_and_name", corpus=corpus)
            self.assertEqual(output["reason_code"], "name_absent")

    def test_inventory_consumes_generator_once_and_is_reused(self):
        seen = []
        def texts():
            seen.append("read")
            yield "Alan Turing"
        corpus = CorpusEvidence.from_texts(texts())
        for _ in range(3):
            self.assertTrue(corpus.contains_name("Alan Turing"))
        self.assertEqual(seen, ["read"])
        with self.assertRaises(TypeError):
            corpus.positions["alan"] = ()
        with self.assertRaises(ValueError):
            CorpusEvidence.from_texts("not document rows")
        with self.assertRaises(ValueError):
            CorpusEvidence.from_texts([None])


class FakeEncoder:
    spec = {"repo": "test/abstention-not-e5", "revision": "1", "dimension": 2}

    def __init__(self):
        self.calls = []

    def encode(self, texts, role="document"):
        texts = list(texts)
        self.calls.append((role, texts))
        return [[1.0, 0.0] for _ in texts]


class CLITests(unittest.TestCase):
    def call(self, args):
        stream = io.StringIO()
        with redirect_stdout(stream):
            exit_code = cli.main(args)
        return exit_code, json.loads(stream.getvalue())

    def test_real_shared_search_fake_encoder_and_all_snapshot_documents(self):
        with tempfile.TemporaryDirectory(prefix="abstention-test-") as folder:
            base = Path(folder)
            archive = base / "archive"
            archive.mkdir()
            index = base / "index"
            for number in range(5):
                (archive / f"a{number}.txt").write_text("unrelated text", encoding="utf-8")
            # This document is outside the top five tied results. Corpus must
            # use the full index, never only returned excerpts or a language cut.
            (archive / "z.txt").write_text("Ada Lovelace biography", encoding="utf-8")
            encoder = FakeEncoder()
            build_index(archive, index, encoder=encoder)
            raw = search_sources(index, "Who is Ada Lovelace?", encoder=encoder)
            original_search = search_sources
            with patch.object(cli.service, "search_sources", side_effect=lambda i, q, **kw:
                              original_search(i, q, encoder=encoder)):
                exit_code, output = self.call(["--index", str(index), "--query", raw["query"],
                                               "--threshold", "1", "--mode", "score_and_name"])
            self.assertEqual(exit_code, 0)
            self.assertEqual(output, raw)
            self.assertFalse(any(row["relative_path"] == "z.txt" for row in raw["results"]))
            self.assertEqual([role for role, _ in encoder.calls], ["document", "query", "query"])

    def test_score_mode_no_extra_snapshot_and_model_dir_forwarded(self):
        raw = response(score=0.3)
        with patch.object(cli.service, "search_sources", return_value=raw) as search, \
                patch.object(cli, "read_snapshot", side_effect=AssertionError("must not read")):
            code, output = self.call(["--index", "idx", "--model-dir", "local-model",
                                      "--query", "query", "--threshold", "0.8"])
        self.assertEqual(code, 0)
        self.assertEqual(output["reason_code"], "score_below_threshold")
        search.assert_called_once_with("idx", "query", model_dir="local-model")

    def test_bad_or_missing_threshold_no_search(self):
        for threshold_args in ([], ["--threshold", "nan"], ["--threshold", "inf"]):
            with patch.object(cli.service, "search_sources") as search:
                code, output = self.call(["--index", "idx", "--query", "query", *threshold_args])
                search.assert_not_called()
            self.assertEqual(code, 2)
            self.assertEqual(output["error"]["code"], "INVALID_ARGUMENTS")

    def test_core_error_code_and_retryable_preserved(self):
        error = SourceSearchError("INDEX_BUSY", "busy", True)
        with patch.object(cli.service, "search_sources", side_effect=error):
            code, output = self.call(["--index", "idx", "--query", "q", "--threshold", "0.8"])
        self.assertEqual(code, 3)
        self.assertEqual(output, error.to_dict())

    def test_snapshot_race_does_not_mix_evidence(self):
        with patch.object(cli.service, "search_sources", return_value=response()), \
                patch.object(cli, "read_snapshot", return_value={"state": {"snapshot_id": "new"}}):
            code, output = self.call(["--index", "idx", "--query", "q", "--threshold", "0.8",
                                      "--mode", "score_and_name"])
        self.assertEqual(code, 3)
        self.assertEqual(output["error"]["code"], "INDEX_BUSY")
        self.assertTrue(output["error"]["retryable"])

    def test_real_empty_index_without_loading_encoder(self):
        with tempfile.TemporaryDirectory(prefix="abstention-empty-") as folder:
            base = Path(folder)
            archive = base / "archive"
            archive.mkdir()
            index = base / "index"
            build_index(archive, index, encoder=FakeEncoder())
            with patch("kaynak_arama.encoder.get_encoder", side_effect=AssertionError("no model")):
                code, output = self.call(["--index", str(index), "--query", "Who is Ada Lovelace?",
                                          "--threshold", "0.8", "--mode", "score_and_name"])
            self.assertEqual(code, 0)
            self.assertEqual(output["status"], "empty_archive")
            self.assertEqual(output["results"], [])
            self.assertNotIn("reason_code", output)


if __name__ == "__main__":
    unittest.main()
