"""Five offline runner checks; no model load, scoring, download or network."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.decision_model.local import LocalDecisionError
from experiments.decision_model import run_local as runner


def raw(score=2, source_id='known'):
    return {'status': 'scored', 'score': score, 'best_span': {
        'source_id': source_id, 'text': 'literal', 'start': 0, 'end': 7}}


def fixture():
    positives = [3] * 38 + [1, 0]
    negatives = [-1] * 38 + [0, 1]
    return [{'input': {'id': str(i), 'split': 'dev', 'answerable': i < 40},
             'status': 'ok', 'raw': raw(score)} for i, score in enumerate(positives + negatives)]


class LocalExperimentTests(unittest.TestCase):
    def test_strict_cutoff_retention_and_highest_threshold_tie(self):
        records = fixture()
        original = deepcopy(records)
        result = runner.calibrate(records)
        self.assertEqual(result['chosen'], {'threshold': 1, 'positive_retained': 38,
                         'negative_rejected': 40, 'balanced_accuracy': .975})
        at_zero = next(item for item in result['candidates'] if item['threshold'] == 0)
        self.assertEqual(at_zero['positive_retained'], 39)
        self.assertEqual(at_zero['negative_rejected'], 39)
        self.assertEqual(at_zero['balanced_accuracy'], result['chosen']['balanced_accuracy'])
        self.assertEqual(records, original)

    def test_only_dev_and_successful_complete_finite_records_can_calibrate(self):
        for split in ('test', 'final', 'selection'):
            records = fixture()
            records[0]['input']['split'] = split
            with self.subTest(split=split), self.assertRaises(ValueError): runner.calibrate(records)
        records = fixture()
        records[0]['status'] = 'error'
        with self.assertRaisesRegex(ValueError, 'dev scoring error'): runner.calibrate(records)
        records = fixture()
        records[0]['raw']['score'] = float('nan')
        with self.assertRaises(ValueError): runner.calibrate(records)
        with self.assertRaises(ValueError): runner.calibrate(fixture()[:-1])

    def test_no_clobber_and_frozen_file_drift(self):
        with tempfile.TemporaryDirectory(prefix='e03-local-unit-') as folder:
            source = Path(folder) / 'source.txt'
            source.write_text('frozen', encoding='utf8')
            frozen = {'files': {str(source): runner.digest(source)}, 'environment': {'fake': True},
                      'worktree_head': 'head', 'baseline_root': folder, 'source_proof': {'same': True}}
            with patch.object(runner, 'environment', return_value={'fake': True}), \
                    patch.object(runner, 'git', return_value='head'), \
                    patch.object(runner, 'source_proof', return_value={'same': True}):
                runner.verify(frozen)
                source.write_text('changed', encoding='utf8')
                with self.assertRaisesRegex(ValueError, 'input drift'): runner.verify(frozen)
            output = Path(folder) / 'new.json'
            runner.write_new(output, {'original': True})
            before = output.read_bytes()
            with self.assertRaises(FileExistsError): runner.write_new(output, {'original': False})
            self.assertEqual(output.read_bytes(), before)
            # An existing run directory is refused before any freeze/model read.
            with self.assertRaises(FileExistsError): runner.run('missing-freeze.json', folder)

    def test_metrics_keep_errors_separate_from_rejections_and_span_proxy(self):
        def item(identifier, positive, source, status='ok'):
            row = {'id': identifier, 'split': 'test', 'language': 'tr', 'panel': 'main',
                   'kind': 'answerable' if positive else 'absent', 'answerable': positive,
                   'relevant_source_ids': ['known'] if positive else []}
            record = {'input': row, 'status': status, 'raw': raw(2, source)}
            return runner.decisions(record, 1)
        records = [item('p-good', True, 'known'), item('p-wrong-source', True, 'other'),
                   item('n-error', False, 'other', 'error')]
        summary = runner.aggregate(records)['all']['primary']
        self.assertEqual(summary['n'], 3)
        self.assertEqual(summary['positive_accepted'], 2)
        self.assertEqual(summary['positive_accepted_known_source'], 1)
        self.assertEqual(summary['errors'], 1)
        self.assertEqual(summary['negative_rejected'], 0)
        self.assertEqual(summary['negative_accepted'], 0)
        self.assertEqual(runner.aggregate(records)['kind:absent|language:tr']['primary']['errors'], 1)

    def test_only_question_and_contexts_reach_model_and_errors_remain_errors(self):
        contexts = [{'source_id': 'known', 'text': 'literal', 'start': 0}]
        row = {'id': 'x', 'split': 'test', 'panel': 'main', 'language': 'en', 'kind': 'answerable',
               'question': 'Question?', 'answerable': True, 'relevant_source_ids': ['known'],
               'contexts': {'snippet': contexts, 'fulltext': contexts}, 'gold_secret': 'MUST NOT BE PASSED'}
        calls = []
        class Fake:
            def score(self, *args, **kwargs):
                calls.append((args, kwargs))
                return raw()
        with patch.object(runner, 'rss_kib', return_value=100):
            record = runner.attempt(Fake(), row, 'snippet')
        self.assertEqual(calls, [(('Question?', contexts), {})])
        before = deepcopy(record['raw'])
        record = runner.decisions(record, 3)
        self.assertEqual(record['decisions']['primary']['status'], 'sufficient_evidence')
        self.assertEqual(record['decisions']['secondary']['status'], 'insufficient_evidence')
        self.assertEqual(record['raw'], before)
        class Error:
            def score(self, *args): raise LocalDecisionError('NO_CONTEXT_TOKENS', 'no tokens')
        with patch.object(runner, 'rss_kib', return_value=100):
            error = runner.attempt(Error(), row, 'fulltext')
        self.assertEqual(error['status'], 'error')
        self.assertEqual(error['error']['code'], 'NO_CONTEXT_TOKENS')
        self.assertNotIn('decisions', runner.decisions(error, 0))


if __name__ == '__main__':
    unittest.main()
