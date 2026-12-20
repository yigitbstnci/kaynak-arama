"""Preserve routing and provenance, using deterministic fixtures."""
import unittest
from contextlib import redirect_stdout
from io import StringIO
from kaynak_arama.evidence.formatting import emit
from unittest.mock import Mock
from jsonschema import Draft202012Validator
import test_context_transport as fixtures
from kaynak_arama.evidence.preserve import PreserveSearch
from kaynak_arama.evidence.contracts import contracts
from kaynak_arama.errors import SourceSearchError

class PreserveTests(unittest.TestCase):
    setUp = fixtures.ContextTransportTests.setUp
    cli = fixtures.ContextTransportTests.cli
    def test_preserve_translation_and_schema(self):
        translator = Mock()
        translator.english.return_value = "When?"
        body = PreserveSearch(self.engine, translator=translator).search("Tarih?", "tr", as_of="2026-12-15")
        Draft202012Validator(contracts()["outputs"]["preserve_search"]).validate(body)
        self.assertEqual(body["search_count"], 2)
        self.assertEqual(body["best_answer"]["route"], "english")
        self.assertEqual(body["best_answer"]["text"], "Mira")
        self.assertEqual(body["query"], "Tarih?")
        self.assertEqual(body["as_of"], "2026-12-15")

    def test_rejection_is_preserved_without_translation(self):
        from fakes import FixtureQA
        self.engine.scorer = FixtureQA(margin=0)
        translator = Mock()
        body = PreserveSearch(self.engine, translator=translator).search("Q", "tr")
        self.assertIsNone(body["best_answer"])
        self.assertTrue(body["original_rejected"])
        self.assertEqual(body["search_count"], 1)
        translator.english.assert_not_called()
        with redirect_stdout(StringIO()) as output:
            emit(body, False)
        self.assertIn("çeviri yapılmadı", output.getvalue())
        self.assertIn(body["searches"]["original"]["results"][0]["quotes"][0]["text"], output.getvalue())

    def test_translation_error_is_not_a_successful_rejection(self):
        translator = Mock()
        translator.english.side_effect = ValueError("Translation failed")
        with self.assertRaises(SourceSearchError):
            PreserveSearch(self.engine, translator=translator).search("Q", "tr")
        with self.assertRaises(SourceSearchError):
            PreserveSearch(self.engine).search("Q", "de")

    def test_source_change_during_translation_is_rejected(self):
        translator = Mock()
        def translate(q):
            (self.archive / "a.md").write_text("Changed")
            return "Q"
        translator.english.side_effect = translate
        with self.assertRaises(SourceSearchError):
            PreserveSearch(self.engine, translator=translator).search("Q", "tr")

    def test_english_one_call_and_cli(self):
        body = PreserveSearch(self.engine).search("Q", "en")
        self.assertEqual(body["search_count"], 1)
        self.assertEqual(self.cli("preserve-search", "Q", "--language", "en")["best_answer"]["text"], body["best_answer"]["text"])

    def test_translation_abstention_uses_reranked_original(self):
        from fakes import FixtureQA
        score = self.engine.scorer.score
        self.engine.scorer.score = lambda q, docs: (FixtureQA(0).score(q, docs) if q == "When?" else score(q, docs))
        translator = Mock()
        translator.english.return_value = "When?"
        result = PreserveSearch(self.engine, translator=translator).search("Ne zaman?", "tr")
        self.assertEqual(result["best_answer"]["route"], "original")
        self.assertIsNone(result["searches"]["english"]["best_answer"])

    def test_index_change_between_queries_is_rejected(self):
        from kaynak_arama import service
        translator = Mock()
        def translate(query):
            (self.archive / "extra.md").write_text("Added", encoding="utf-8")
            service.update_index(self.archive, self.index, encoder=self.engine.encoder)
            return "When?"
        translator.english.side_effect = translate
        with self.assertRaises(SourceSearchError) as error:
            PreserveSearch(self.engine, translator=translator).search("Tarih?", "tr")
        self.assertEqual(error.exception.code, "SNAPSHOT_CHANGED")
