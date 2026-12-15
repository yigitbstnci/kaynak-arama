"""Offline mocks only: no model weights, downloads or real QA inference."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from experiments.decision_model.local import LocalAnswerability, LocalDecisionError, decode_window, decide
from kaynak_arama.evidence import qa


class Tensor:
    def __init__(self, values): self.values = values
    def __getitem__(self, index): return Tensor(self.values[index])
    def tolist(self): return self.values
    def detach(self): return self
    def cpu(self): return self


class Encoding(dict):
    def __init__(self, features):
        super().__init__(input_ids=Tensor([f['ids'] for f in features]),
                         attention_mask=Tensor([f['attention'] for f in features]),
                         offset_mapping=Tensor([f['offsets'] for f in features]),
                         overflow_to_sample_mapping=Tensor([f['sample'] for f in features]))
        self.features = features
    def sequence_ids(self, index): return self.features[index]['sequence']


class Tokenizer:
    is_fast = True
    cls_token_id = 0
    bos_token_id = 0
    model_input_names = ['input_ids', 'attention_mask']
    def __init__(self, features): self.features, self.calls = features, []
    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return Encoding(self.features)


class Model:
    def __init__(self, features): self.features, self.cursor, self.calls = features, 0, 0
    def __call__(self, **inputs):
        count = len(inputs['input_ids'].tolist())
        batch = self.features[self.cursor:self.cursor + count]
        self.cursor += count
        self.calls += 1
        return SimpleNamespace(start_logits=Tensor([f['starts'] for f in batch]),
                               end_logits=Tensor([f['ends'] for f in batch]))


def feature(sample=0, offset=(0, 1), span=4, null=0):
    # Query, padding and separator carry distracting high logits. Only token4
    # belongs to source text. This mocks the real fast-tokenizer sequence map.
    return {'sample': sample, 'ids': [0, 9, 2, 2, 20, 1],
            'attention': [1, 1, 1, 1, 1, 0],
            'offsets': [(0, 0), (0, 999), (0, 0), (0, 0), offset, (0, 1)],
            'sequence': [None, 0, None, None, 1, None],
            'starts': [null / 2, 999, 999, 999, span / 2, 999],
            'ends': [null / 2, 999, 999, 999, span / 2, 999]}


def adapter(features, **options):
    qa = LocalAnswerability('/not-loaded', **options)
    qa.tokenizer, qa.model = Tokenizer(features), Model(features)
    qa._torch, qa.metadata = SimpleNamespace(inference_mode=nullcontext), {'fake': True}
    return qa


def decode(starts, ends, offsets, mask, **kwargs):
    return decode_window(starts, ends, offsets, mask, null_index=0,
                         source_id='source', source_text='abc def ghi', **kwargs)


class LocalDecisionTests(unittest.TestCase):
    def test_product_decoder_matches_original_and_only_slices_winner(self):
        class CountedText(str):
            slices = 0

            def __getitem__(self, key):
                if isinstance(key, slice):
                    self.slices += 1
                return super().__getitem__(key)

        for limit in (1, 2, 30):
            for gap in (True, False):
                text = CountedText("Çay 🚀\r\nİzmir")
                offsets = [(0, 0), (0, 3), (4, 5), (7, 9), (7, 12)]
                args = ([90, 4, 0, 4, 3], [90, 0, 0, 5, 5], offsets, [False, True, not gap, True, True])
                options = dict(null_index=0, source_id="s", source_start=55, max_answer_tokens=limit)
                expected = decode_window(*args, source_text=str(text), **options)
                self.assertEqual(qa.decode_window(*args, source_text=text, **options), expected)
                self.assertEqual(text.slices, 1)

    def test_query_special_padding_and_cls_are_not_answer_spans(self):
        result = decode([100, 1000, 3, 1000], [100, 1000, 4, 1000],
                        [(0, 0), (0, 3), (4, 7), (8, 11)], [False, False, True, False])
        self.assertEqual(result['best_span']['text'], 'def')
        self.assertEqual(result['span_score'], 7)
        self.assertEqual(result['null_score'], 200)
        self.assertEqual(result['margin'], -193)

    def test_exact_maximum_not_top_twenty_start_shortcut(self):
        starts = [0] + [100] * 21 + [1] * 21
        ends = [0] + [-1000] * 21 + [0] * 20 + [10]
        result = decode_window(starts, ends, [(0, 0)] + [(i, i + 1) for i in range(42)],
                               [False] + [True] * 42, null_index=0, source_id='s',
                               source_text='x' * 42, max_answer_tokens=1)
        self.assertEqual(result['span_score'], 11)
        self.assertEqual(result['best_span']['start'], 41)

    def test_pair_length_limit_and_earliest_span_tie(self):
        starts, ends = [0, 10, 1, 1], [0, 1, 1, 10]
        offsets, mask = [(0, 0), (0, 3), (4, 7), (8, 11)], [False, True, True, True]
        limited = decode(starts, ends, offsets, mask, max_answer_tokens=1)
        self.assertEqual(limited['span_score'], 11)
        self.assertEqual(limited['best_span']['text'], 'abc')
        full = decode(starts, ends, offsets, mask, max_answer_tokens=3)
        self.assertEqual(full['span_score'], 20)
        self.assertEqual(full['best_span']['text'], 'abc def ghi')

    def test_invalid_token_gap_cannot_bridge_a_span(self):
        result = decode([0, 10, 0, 1], [0, 1, 0, 10],
                        [(0, 0), (0, 3), (4, 7), (8, 11)], [False, True, False, True])
        self.assertEqual(result['span_score'], 11)
        self.assertEqual(result['best_span']['text'], 'abc')

    def test_unicode_literal_and_global_source_offset(self):
        result = decode_window([0, 3], [0, 4], [(0, 0), (5, 10)], [False, True],
                               null_index=0, source_id='tr', source_text='önce Çağrı sonra', source_start=100)
        self.assertEqual(result['best_span'], {'source_id': 'tr', 'text': 'Çağrı', 'start': 105, 'end': 110})

    def test_nonfinite_logits_or_derived_scores_fail_explicitly(self):
        for value in (float('nan'), float('inf'), -float('inf'), True):
            with self.subTest(value=value), self.assertRaises(LocalDecisionError):
                decode([0, value], [0, 1], [(0, 0), (0, 3)], [False, True])
        with self.assertRaises(LocalDecisionError):
            decode([0, 1e308], [0, 1e308], [(0, 0), (0, 3)], [False, True])

    def test_missing_context_and_invalid_offset_or_shapes_are_errors(self):
        with self.assertRaises(LocalDecisionError) as error:
            decode([0], [0], [(0, 0)], [False])
        self.assertEqual(error.exception.code, 'NO_CONTEXT_TOKENS')
        for offsets, ends in (([(0, 0), (0, 99)], [0, 1]), ([(0, 0), (0, 3)], [0])):
            with self.assertRaises(LocalDecisionError):
                decode([0, 1], ends, offsets, [False, True])

    def test_threshold_boundary_strict_and_raw_immutable(self):
        raw = {'status': 'scored', 'score': 0, 'best_span': {'text': 'literal', 'source_id': 's', 'start': 0, 'end': 7}}
        original = deepcopy(raw)
        self.assertEqual(decide(raw, threshold=0)['status'], 'insufficient_evidence')
        output = decide(raw, threshold=-0.1)
        self.assertEqual(output['status'], 'sufficient_evidence')
        output['best_span']['text'] = 'changed'
        self.assertEqual(raw, original)
        for value in (float('nan'), float('inf'), None, True):
            with self.assertRaises(LocalDecisionError): decide(raw, threshold=value)
        with self.assertRaises(TypeError): decide(raw)
        with self.assertRaises(LocalDecisionError): decide({'status': 'error'}, threshold=0)

    def test_invalid_queries_sources_and_options_before_load(self):
        qa = LocalAnswerability('/not-loaded')
        for question, sources in (('', []), ('Q', []), ('Q', [{'source_id': 's', 'text': ' '}]),
                                  ('Q', [{'source_id': 's', 'text': 'T', 'gold': True}]),
                                  ('Q', [{'source_id': 's', 'text': 'T', 'start': -1}]),
                                  ('Q', [{'source_id': 's', 'text': 'T'}] * 2)):
            with patch.object(qa, 'load') as load, self.assertRaises(LocalDecisionError):
                qa.score(question, sources)
            load.assert_not_called()
        for options in ({'max_length': 0}, {'batch_size': True}, {'stride': -1}, {'stride': 384}, {'max_answer_tokens': 0}):
            with self.assertRaises(LocalDecisionError): LocalAnswerability('/unused', **options)

    def test_every_overflow_window_batch_unicode_and_no_source_mutation(self):
        features = [feature(offset=(0, 4), span=2), feature(offset=(5, 10), span=8)]
        qa = adapter(features, batch_size=1)
        sources = [{'source_id': 'tr', 'text': 'önce Çağrı sonra', 'start': 100}]
        original = deepcopy(sources)
        result = qa.score('Kim?', sources)
        self.assertEqual(result['feature_count'], 2)
        self.assertEqual(result['source_count'], 1)
        self.assertEqual(result['best_span']['text'], 'Çağrı')
        self.assertEqual(result['best_span']['start'], 105)
        self.assertEqual(qa.model.calls, 2)
        self.assertEqual(sources, original)
        args, options = qa.tokenizer.calls[0]
        self.assertEqual(args, (['Kim?'], ['önce Çağrı sonra']))
        self.assertEqual(options['truncation'], 'only_second')
        self.assertTrue(options['return_overflowing_tokens'])
        self.assertTrue(options['return_offsets_mapping'])

    def test_aggregation_uses_margin_and_source_tie_is_input_order_independent(self):
        qa = adapter([feature(sample=0, span=100, null=100), feature(sample=1, span=3)])
        result = qa.score('Q', [{'source_id': 'z', 'text': 'Z'}, {'source_id': 'a', 'text': 'A'}])
        self.assertEqual(result['score'], 3)
        self.assertEqual(result['best_span']['source_id'], 'a')
        for ids in (('z', 'a'), ('a', 'z')):
            qa = adapter([feature(sample=0), feature(sample=1)])
            result = qa.score('Q', [{'source_id': source_id, 'text': source_id} for source_id in ids])
            self.assertEqual(result['best_span']['source_id'], 'a')
            self.assertEqual([r['source_id'] for r in result['sources']], ['a', 'z'])

    def test_window_boundaries_cannot_combine_start_and_end_logits(self):
        first, second = feature(span=0), feature(offset=(2, 3), span=0)
        first['starts'][4], first['ends'][4] = 20, -19
        second['starts'][4], second['ends'][4] = -19, 20
        result = adapter([first, second]).score('Q', [{'source_id': 's', 'text': 'a b'}])
        self.assertEqual(result['score'], 1)
        self.assertEqual(result['best_span']['text'], 'a')

    def test_load_is_offline_cpu_fp32_eval_and_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            model = MagicMock()
            model.to.return_value = model
            model.eval.return_value = model
            tokenizer_factory = MagicMock(return_value=Tokenizer([]))
            model_factory = MagicMock(return_value=model)
            fake_torch = SimpleNamespace(float32='fp32', __version__='fake-torch', inference_mode=nullcontext)
            fake_transformers = SimpleNamespace(__version__='fake-transformers',
                AutoTokenizer=SimpleNamespace(from_pretrained=tokenizer_factory),
                AutoModelForQuestionAnswering=SimpleNamespace(from_pretrained=model_factory))
            qa = LocalAnswerability(folder)
            with patch.dict(sys.modules, {'torch': fake_torch, 'transformers': fake_transformers}):
                metadata = qa.load()
                self.assertEqual(qa.load(), metadata)
            tokenizer_factory.assert_called_once_with(folder, use_fast=True, local_files_only=True, trust_remote_code=False)
            model_factory.assert_called_once_with(folder, local_files_only=True, trust_remote_code=False, dtype='fp32')
            model.to.assert_called_once_with(device='cpu', dtype='fp32')
            model.eval.assert_called_once()
            self.assertFalse(metadata['score_is_probability'])

    def test_nonfast_tokenizer_and_missing_model_fail_clearly(self):
        with self.assertRaises(LocalDecisionError) as missing:
            LocalAnswerability('/no-such-local-model').load()
        self.assertEqual(missing.exception.code, 'MODEL_NOT_FOUND')
        with tempfile.TemporaryDirectory() as folder:
            factory = MagicMock(return_value=SimpleNamespace(is_fast=False))
            model_factory = MagicMock()
            fake_transformers = SimpleNamespace(AutoTokenizer=SimpleNamespace(from_pretrained=factory),
                AutoModelForQuestionAnswering=SimpleNamespace(from_pretrained=model_factory))
            with patch.dict(sys.modules, {'torch': SimpleNamespace(), 'transformers': fake_transformers}), \
                    self.assertRaises(LocalDecisionError) as slow:
                LocalAnswerability(folder).load()
            self.assertEqual(slow.exception.code, 'TOKENIZER_NOT_FAST')
            model_factory.assert_not_called()

    def test_module_import_is_heavy_dependency_free(self):
        result = subprocess.run([sys.executable, '-B', '-c',
            'import sys; import experiments.decision_model.local; '
            'assert not any(m in sys.modules for m in ("torch", "transformers", "numpy"))'],
            capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
