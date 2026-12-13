import unittest
from copy import deepcopy
from unittest.mock import patch
from experiments.decision_model.api import build_request, parse_response, call_api

class DecisionModelTests(unittest.TestCase):
    def test_build_strips_no_data_and_mutates_nothing(self):
        sources=[{'source_id':'id','text':'A source.'}];original=deepcopy(sources)
        request=build_request('Who?',sources)
        self.assertEqual(sources,original);self.assertEqual(request['model'],'gpt-6-luna')
        self.assertEqual([c['value'] for c in request['questions'][0]['choices']],['supported','unsupported','uncertain'])
    def test_invalid_input(self):
        for question,sources in [('',[]),('Q',[]),('Q',[{'source_id':'x','text':'T','answerable':True}]),('Q',[{'source_id':'x','text':' '}])]:
            with self.subTest(question=question),self.assertRaises(ValueError):build_request(question,sources)
    def test_typed_result_is_not_quote_verification(self):
        raw={'model':'gpt-6-luna','answers':[{'type':'choice','name':'answerability','choice':'supported','probabilities':[{'value':'supported','probability':.9},{'value':'unsupported','probability':.05},{'value':'uncertain','probability':.05}],'confidence':.8}],'usage':{'input_tokens':50}}
        out=parse_response(raw);self.assertEqual(out['decision'],'supported');self.assertFalse(out['semantic_evidence_verified'])
        raw['answers'][0]['probabilities'][0]['probability']=float('nan')
        with self.assertRaises(ValueError):parse_response(raw)
    def test_refusal_and_wrong_model(self):
        self.assertEqual(parse_response({'model':'gpt-6-luna','answers':[{'name':'answerability','type':'refusal'}]})['status'],'refusal')
        with self.assertRaises(ValueError):parse_response({'model':'other'})
    def test_missing_key_never_transmits(self):
        with patch.dict('os.environ',{},clear=True),patch('urllib.request.build_opener') as network:
            with self.assertRaisesRegex(RuntimeError,'no request sent'):call_api(build_request('Q',[{'source_id':'id','text':'T'}]))
            network.assert_not_called()
