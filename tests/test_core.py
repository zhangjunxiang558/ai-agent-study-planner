import copy
from datetime import date
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from study_agent.agent import StudyAgent,Tools,Trace
from study_agent.providers import RuleProvider
from study_agent.demo import demo_project
from study_agent.domain import DomainError,validate_plan,validate_project
from study_agent.storage import Store
from study_agent.planning import constraint_search
spec=importlib.util.spec_from_file_location('evaluation',ROOT/'scripts/evaluate.py')
evaluation=importlib.util.module_from_spec(spec);spec.loader.exec_module(evaluation)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'study.sqlite3';self.store=Store(self.path)
        self.project=demo_project(date(2026,12,7));self.store.replace_project(self.project)

    def test_project_rejects_negative_time(self):
        raw=copy.deepcopy(self.project);raw['tasks'][0]['minutes']=-1
        with self.assertRaises(DomainError):validate_project(raw)

    def test_project_rejects_missing_deadline(self):
        raw=copy.deepcopy(self.project);del raw['tasks'][0]['deadline']
        with self.assertRaises(DomainError):validate_project(raw)

    def test_project_rejects_boolean_capacity(self):
        raw=copy.deepcopy(self.project);raw['capacities']['2026-12-07']=True
        with self.assertRaises(DomainError):validate_project(raw)

    def test_project_rejects_cyclic_dependencies(self):
        raw=copy.deepcopy(self.project);raw['tasks'][0]['prerequisites']=['os-2']
        with self.assertRaisesRegex(DomainError,'循環'):validate_project(raw)

    def test_project_rejects_unknown_dependency(self):
        raw=copy.deepcopy(self.project);raw['tasks'][0]['prerequisites']=['missing']
        with self.assertRaises(DomainError):validate_project(raw)

    def test_project_rejects_duplicate_and_unknown_completed(self):
        for done in (['os-1','os-1'],['missing']):
            with self.subTest(done=done):
                with self.assertRaises(DomainError):validate_project({**self.project,'completed':done})

    def test_enhanced_preserves_completed_and_saves(self):
        self.store.update_progress('os-1',True,1)
        result=StudyAgent(self.store,provider=RuleProvider()).run()
        self.assertEqual(result['status'],'draft')
        self.assertNotIn('os-1',[x['task_id'] for x in result['items']])
        self.assertTrue(evaluation.independent_oracle(self.store.get_state(),result['items']))
        saved=self.store.save_plan(result['items'],result['revision'])
        self.assertEqual(saved['items'],Store(self.path).get_active_plan()['items'])
        self.assertIn('os-1',Store(self.path).get_state()['completed'])

    def test_repeat_completion_is_idempotent(self):
        first=self.store.update_progress('os-1',True,1)
        second=self.store.update_progress('os-1',True,first['revision'])
        self.assertEqual(first['revision'],second['revision'])
        self.assertEqual(second['progress']['completed'],1)

    def test_unknown_progress_task_is_rejected(self):
        with self.assertRaises(DomainError):self.store.update_progress('absent',True,1)
        self.assertEqual(self.store.get_state()['revision'],1)

    def test_stale_save_does_not_overwrite_plan(self):
        result=StudyAgent(self.store,provider=RuleProvider()).run();self.store.save_plan(result['items'],result['revision'])
        original=self.store.get_active_plan()['id']
        with self.assertRaisesRegex(DomainError,'變動'):self.store.save_plan(result['items'],result['revision'])
        self.assertEqual(original,self.store.get_active_plan()['id'])

    def test_invalid_plan_does_not_destroy_saved_plan(self):
        result=StudyAgent(self.store,provider=RuleProvider()).run();saved=self.store.save_plan(result['items'],result['revision'])
        state=self.store.get_state()
        with self.assertRaises(DomainError):self.store.save_plan([],state['revision'])
        self.assertEqual(saved['plan_id'],self.store.get_active_plan()['id'])

    def test_concurrent_writers_only_one_accepts_revision(self):
        result=StudyAgent(self.store,provider=RuleProvider()).run()
        def save():
            try:
                Store(self.path).save_plan(result['items'],result['revision'])
                return 'saved'
            except DomainError as exc:return exc.code
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(lambda _:save(),range(2)))
        self.assertEqual(sorted(outcomes),['VERSION_CONFLICT','saved'])

    def test_duplicate_missing_wrong_date_and_forged_duration(self):
        state=self.store.get_state();items=StudyAgent(self.store,provider=RuleProvider()).run()['items']
        mutations=[items+items[:1],items[:-1],[{**items[0],'date':'2026-01-01'}]+items[1:],
                   [{**items[0],'minutes':0}]+items[1:]]
        for x in mutations:
            with self.subTest(x=x):self.assertFalse(validate_plan(state,x)['valid'])

    def test_tool_whitelist_and_adoption_gate(self):
        tool=Tools(self.store,Trace('test','rule'))
        with self.assertRaises(DomainError):tool.call('execute_shell',command='anything')
        with self.assertRaises(DomainError):tool.call('save_plan',items=[],expected_revision=1,accepted=False)

    def test_bounded_tool_loop(self):
        result=StudyAgent(self.store,provider=RuleProvider(),max_tools=1).run()
        self.assertEqual(result['status'],'limit_reached')
        self.assertEqual(result['trace']['tool_calls'],1)
        self.assertIsNone(self.store.get_active_plan())

    def test_search_limit_is_not_infeasible_proof(self):
        state=self.store.get_state()
        result=constraint_search(state,max_nodes=1)
        self.assertEqual(result['status'],'limit_reached')

    def test_all_done_and_zero_capacity(self):
        raw={**self.project,'completed':[t['id'] for t in self.project['tasks']],
             'capacities':{'2026-12-07':0}}
        self.store.replace_project(raw,1)
        result=StudyAgent(self.store,provider=RuleProvider()).run()
        self.assertEqual(result['status'],'draft');self.assertEqual(result['items'],[])

    def test_success_trace_contains_full_workflow(self):
        result=StudyAgent(self.store,provider=RuleProvider()).run();kinds=[e['type'] for e in result['trace']['events']]
        for kind in ('UserInput','Decision','ToolCall','Observation','Final'):self.assertIn(kind,kinds)
        self.assertEqual(self.store.latest_traces()[0]['run_id'],result['trace']['run_id'])

    def test_every_fixture_oracle_and_enhancement(self):
        cases=json.loads((ROOT/'examples/cases.json').read_text(encoding='utf-8'))
        for case in cases:
            with self.subTest(case=case['id']):
                self.assertEqual(evaluation.brute_feasible(case['project']),case['expected_status']=='draft')
                store=Store(Path(self.tmp.name)/(case['id']+'.sqlite3'));store.replace_project(case['project'])
                result=StudyAgent(store,provider=RuleProvider()).run()
                self.assertEqual(case['expected_status'],result['status'])
                if result['status']=='draft':self.assertTrue(evaluation.independent_oracle(case['project'],result['items']))

    def test_baseline_and_enhanced_use_same_guard(self):
        case=json.loads((ROOT/'examples/cases.json').read_text(encoding='utf-8'))[6]
        self.store.replace_project(case['project'],1)
        before=StudyAgent(self.store,provider=RuleProvider(),version='baseline').run();after=StudyAgent(self.store,provider=RuleProvider()).run()
        self.assertEqual(before['status'],'failed');self.assertEqual(after['status'],'draft')
        self.assertIsNone(self.store.get_active_plan())


if __name__=='__main__':unittest.main()
