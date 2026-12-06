import json
from pathlib import Path
import sys
import tempfile
import unittest
import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study_agent.agent import StudyAgent
from study_agent.providers import LLMProvider,OpenModelProvider
from study_agent.storage import Store


class LLMContractTests(unittest.TestCase):
    """HTTP contract and failure injection, not live model-quality experiments."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/'db.sqlite3')
        self.store.replace_project({'name':'LLM contract','capacities':{'2026-12-07':60},
            'tasks':[{'id':'A','title':'任務','subject':'OS','minutes':60,'deadline':'2026-12-07'}]})

    def provider(self,handler):
        client=httpx.Client(transport=httpx.MockTransport(handler));self.addCleanup(client.close)
        return LLMProvider(base_url='https://example.test/v1',model='test-contract-model',api_key='test-key-not-a-secret',client=client)

    def test_json_plan_contract(self):
        def respond(req):
            payload=json.loads(req.content)
            self.assertEqual(payload['model'],'test-contract-model')
            self.assertEqual(req.url.path,'/v1/chat/completions')
            return httpx.Response(200,json={'choices':[{'message':{'content':'{"items":[{"task_id":"A","date":"2026-12-07"}]}'}}]})
        result=StudyAgent(self.store,provider=self.provider(respond)).run()
        self.assertEqual(result['status'],'draft');self.assertEqual(result['trace']['llm_calls'],1)
        self.assertNotIn('test-key-not-a-secret',json.dumps(result))

    def test_timeout_does_not_change_memory(self):
        def fail(req):raise httpx.ReadTimeout('injected',request=req)
        result=StudyAgent(self.store,provider=self.provider(fail)).run()
        self.assertEqual(result['error_code'],'LLM_TIMEOUT')
        self.assertEqual(self.store.get_state()['revision'],1)

    def test_invalid_json_and_http_error(self):
        responses=[httpx.Response(200,json={'choices':[{'message':{'content':'not JSON'}}]}),httpx.Response(401,json={'error':'injected'})]
        for response,code in zip(responses,('LLM_OUTPUT','LLM_UNAVAILABLE')):
            with self.subTest(code=code):
                result=StudyAgent(self.store,provider=self.provider(lambda req:response)).run()
                self.assertEqual(result['error_code'],code);self.assertIsNone(self.store.get_active_plan())

    def test_llm_candidate_invalid_then_constraint_repair(self):
        provider=self.provider(lambda req:httpx.Response(200,json={'choices':[{'message':{'content':'{"items":[]}'}}]}))
        result=StudyAgent(self.store,provider=provider).run()
        self.assertEqual(result['status'],'draft')
        self.assertTrue(any(e.get('tool')=='repair_plan' for e in result['trace']['events']))

    def test_missing_config_fails_without_fake_local_llm(self):
        result=StudyAgent(self.store,provider=LLMProvider(base_url='invalid',model='x')).run()
        self.assertEqual(result['error_code'],'LLM_CONFIG')

    def test_open_model_pins_model_and_schema_but_not_the_answer(self):
        def respond(req):
            payload=json.loads(req.content)
            self.assertEqual(payload['model'],'qwen3-0.6b-q8_0')
            self.assertEqual(payload['seed'],42)
            self.assertFalse(payload['chat_template_kwargs']['enable_thinking'])
            schema=payload['response_format']['json_schema']['schema']
            self.assertNotIn('enum',json.dumps(schema))
            self.assertNotIn('authorization',req.headers)
            return httpx.Response(200,json={'id':'contract-only','model':payload['model'],'choices':[{
                'finish_reason':'stop','message':{'content':'{"items":[{"task_id":"A","date":"2026-12-07"}]}'}}],
                'usage':{'prompt_tokens':1,'completion_tokens':1}})
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            provider=OpenModelProvider(client=client)
            result=StudyAgent(self.store,provider=provider).run()
        self.assertEqual(result['status'],'draft')
        self.assertEqual(result['trace']['model_manifest']['license'],'Apache-2.0')
        self.assertEqual(next(e for e in result['trace']['events'] if e['type']=='ModelObservation')['response']['id'],'contract-only')

    def test_open_model_failure_stops_without_rule_fallback(self):
        def fail(req):raise httpx.ConnectError('injected',request=req)
        with httpx.Client(transport=httpx.MockTransport(fail)) as client:
            result=StudyAgent(self.store,provider=OpenModelProvider(client=client)).run()
        self.assertEqual(result['error_code'],'LLM_UNAVAILABLE')
        self.assertEqual(result['provider'],'open-model')
        self.assertFalse(any(e.get('tool')=='repair_plan' for e in result['trace']['events']))


if __name__=='__main__':unittest.main()
