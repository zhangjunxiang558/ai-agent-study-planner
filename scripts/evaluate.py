"""Paired measured experiments. No synthetic LLM scores or hand-entered results."""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime,timezone
import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path
import platform
import statistics
import sys
import tempfile
from contextlib import nullcontext

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from study_agent.agent import StudyAgent
from study_agent.storage import Store
from study_agent.providers import RuleProvider,OpenModelProvider


def independent_oracle(project,items):
    """Separate test oracle: do not invoke production validation or planning."""
    tasks={t['id']:t for t in project['tasks']}
    pending=set(tasks)-set(project.get('completed',[]))
    if not isinstance(items,list) or any(not isinstance(x,dict) or set(x)!={'date','task_id'} for x in items):return False
    if len(items)!=len(pending) or {x['task_id'] for x in items}!=pending:return False
    positions={x['task_id']:(x['date'],i) for i,x in enumerate(items)}
    used=defaultdict(int)
    for item in items:
        t=tasks[item['task_id']];day=item['date']
        if day not in project['capacities'] or not project['start_date']<=day<=t['deadline']:return False
        used[day]+=t['minutes']
        for dep in t.get('prerequisites',[]):
            if dep not in project.get('completed',[]) and (dep not in positions or positions[dep]>=positions[t['id']]):return False
    return all(used[d]<=project['capacities'][d] for d in used)


def brute_feasible(project):
    """Exhaust all date assignments for these small fixtures, without the agent."""
    tasks={t['id']:t for t in project['tasks'] if t['id'] not in project.get('completed',[])}
    remaining=set(tasks);ordered=[]
    while remaining:
        ready=sorted(tid for tid in remaining if not (set(tasks[tid].get('prerequisites',[])) & remaining))
        if not ready:return False
        ordered.extend(ready);remaining-=set(ready)
    options=[[d for d in sorted(project['capacities']) if project['start_date']<=d<=tasks[tid]['deadline']] for tid in ordered]
    for days in itertools.product(*options):
        items=sorted([{'task_id':tid,'date':day} for tid,day in zip(ordered,days)],key=lambda x:x['date'])
        if independent_oracle(project,items):return True
    return False


def run(output,repeat=3,provider_name='open-model',base_url=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    source=ROOT/'examples/cases.json'
    cases=json.loads(source.read_text(encoding='utf-8'))
    for case in cases:
        feasible=brute_feasible(case['project'])
        assert feasible==(case['expected_status']=='draft'),f"Fixture expectation is wrong: {case['id']}"
    rows=[];traces={}
    (output/'traces').mkdir(exist_ok=True)
    journal=(output/'evaluation_runs.jsonl').open('w',encoding='utf-8')
    for case in cases:
        for version in ('baseline','enhanced'):
            for trial in range(1,repeat+1):
                with tempfile.TemporaryDirectory() as temp:
                    store=Store(Path(temp)/'state.sqlite3')
                    store.replace_project(case['project'])
                    provider=OpenModelProvider(base_url=base_url) if provider_name=='open-model' else RuleProvider()
                    result=StudyAgent(store,version=version,provider=provider).run()
                    passed=(result['status']==case['expected_status'] and
                            (result['status']!='draft' or independent_oracle(case['project'],result['items'])))
                    saved_valid=None
                    if result['status']=='draft':
                        store.save_plan(result['items'],result['revision'])
                        saved_valid=independent_oracle(case['project'],store.get_active_plan()['items'])
                    exchange=next((e for e in result['trace']['events'] if e['type']=='ModelObservation'),{})
                    response=exchange.get('response',{});usage=response.get('usage',{})
                    row={'case_id':case['id'],'case_name':case['name'],'version':version,'trial':trial,
                         'expected_status':case['expected_status'],'actual_status':result['status'],'passed':passed,
                         'duration_ms':result['trace']['duration_ms'],'tool_calls':result['trace']['tool_calls'],
                         'llm_calls':result['trace']['llm_calls'],'saved_plan_valid':saved_valid,
                         'prompt_tokens':usage.get('prompt_tokens',0),'completion_tokens':usage.get('completion_tokens',0),
                         'finish_reason':response.get('finish_reason'),'response_id':response.get('id'),
                         'request_sha256':exchange.get('request_sha256'),'error_code':result.get('error_code'),
                         'repaired':any(e['type']=='ToolCall' and e.get('tool')=='repair_plan' for e in result['trace']['events']),
                         'items':result['items'],'message':result['message']}
                    rows.append(row)
                    journal.write(json.dumps(row,ensure_ascii=False)+'\n');journal.flush()
                    (output/'traces'/f"{case['id']}_{version}_{trial}.json").write_text(
                        json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
                    print(f"{len(rows):02d}/{len(cases)*2*repeat} {case['id']} {version} #{trial}: {result['status']} pass={passed} {row['duration_ms']:.0f}ms",flush=True)
                    if trial==1:traces[(case['id'],version)]=result
    journal.close()
    summary={'experiment':'paired planning repair with the same candidate provider','provider':provider_name,'live_llm_tested':provider_name=='open-model',
             'measured_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
             'platform':platform.platform(),'repeats':repeat,'cases':len(cases),
             'case_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
             'source_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'src').rglob('*.py'))},
             'latency_scope':'controller start through Final event, including real model HTTP inference; excludes trace persistence, UI and server startup',
             'generation_notes':'Identical model, prompt, seed and schema for both versions. Temperature 0, seed 42, cache_prompt false; three repeats are reproducibility checks, not independent stochastic samples.',
             'versions':{}}
    for version in ('baseline','enhanced'):
        r=[x for x in rows if x['version']==version]
        feasible=[x for x in r if x['expected_status']=='draft']
        saved=[x for x in r if x['saved_plan_valid'] is not None]
        summary['versions'][version]={
            'passed':sum(x['passed'] for x in r),'total':len(r),'case_pass_rate':sum(x['passed'] for x in r)/len(r),
            'feasible_successes':sum(x['passed'] for x in feasible),'feasible_total':len(feasible),
            'feasible_success_rate':sum(x['passed'] for x in feasible)/len(feasible),
            'saved_plans':len(saved),'saved_compliance_rate':sum(x['saved_plan_valid'] for x in saved)/len(saved) if saved else None,
            'median_ms':round(statistics.median(x['duration_ms'] for x in r),3),
            'max_ms':max(x['duration_ms'] for x in r),'mean_tool_calls':statistics.mean(x['tool_calls'] for x in r),
            'llm_calls':sum(x['llm_calls'] for x in r),
            'model_responses':sum(x['response_id'] is not None for x in r),
            'prompt_tokens':sum(x['prompt_tokens'] for x in r),'completion_tokens':sum(x['completion_tokens'] for x in r),
            'repair_calls':sum(x['repaired'] for x in r)}
    if provider_name=='open-model':summary['model_manifest']=OpenModelProvider().metadata
    (output/'evaluation_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'evaluation_runs.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf-8')
    fields=[k for k in rows[0] if k not in ('items','message')]
    with (output/'evaluation_runs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(rows)
    success=next((c['id'] for c in cases if traces[(c['id'],'baseline')]['status']=='draft' and traces[(c['id'],'baseline')]['items']),None)
    repair=next((c['id'] for c in cases if traces[(c['id'],'baseline')]['status']!='draft' and traces[(c['id'],'enhanced')]['status']=='draft'),'T07')
    for name,key in [('a2_success_trace.json',(success or 'T01','baseline')),('a3_repair_trace.json',(repair,'enhanced')),
                     ('a3_infeasible_trace.json',('T03','enhanced'))]:
        (output/name).write_text(json.dumps(traces[key],ensure_ascii=False,indent=2),encoding='utf-8')
    failure_ids=[c['id'] for c in cases if traces[(c['id'],'baseline')]['status']!='draft'][:2]
    failures=[{'case_id':cid,'problem':next(c['name'] for c in cases if c['id']==cid),
               'before':traces[(cid,'baseline')],'after':traces[(cid,'enhanced')]} for cid in failure_ids]
    (output/'a2_failure_cases.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',default=str(ROOT/'results'))
    parser.add_argument('--repeat',type=int,default=3)
    parser.add_argument('--provider',choices=['open-model','rule'],default='open-model')
    parser.add_argument('--base-url',default=None)
    parser.add_argument('--server-path');parser.add_argument('--model-path')
    parser.add_argument('--managed',action='store_true',help='Download and run pinned model/runtime (Linux x86_64).')
    parser.add_argument('--ui-smoke',action='store_true',help='Also test the UI with actual model inference.')
    parser.add_argument('--threads',type=int,default=8);parser.add_argument('--port',type=int,default=8080)
    args=parser.parse_args()
    if not 1<=args.repeat<=100:parser.error('--repeat must be 1..100')
    if args.managed:
        if args.provider!='open-model':parser.error('--managed requires --provider open-model')
        from download_model import download as download_model
        from download_runtime import download as download_runtime
        args.model_path=args.model_path or str(download_model()[0])
        args.server_path=args.server_path or str(download_runtime())
    if bool(args.server_path)!=bool(args.model_path):parser.error('Supply both --server-path and --model-path.')
    if args.server_path:
        from local_model import local_server
        context=local_server(args.server_path,args.model_path,args.output,args.port,args.threads)
    else:context=nullcontext(args.base_url)
    with context as base_url:
        run(args.output,args.repeat,args.provider,base_url)
        if args.ui_smoke:
            from live_ui_smoke import run as ui_run
            ui_run(Path(args.output)/'live_ui_smoke.json',base_url or 'http://127.0.0.1:8080/v1')
