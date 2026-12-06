"""Check actual submission evidence without turning blocked requirements into passes."""
import hashlib
import json
from pathlib import Path
from evaluate import independent_oracle
from audit_podman_evidence import audit_podman

ROOT=Path(__file__).resolve().parents[1]

def audit():
    results=ROOT/'results'
    summary=json.loads((results/'evaluation_summary.json').read_text(encoding='utf-8'))
    rows=[json.loads(line) for line in (results/'evaluation_runs.jsonl').read_text(encoding='utf-8').splitlines()]
    manifest=json.loads((ROOT/'models/model_manifest.json').read_text(encoding='utf-8'))
    download=json.loads((results/'model_download.json').read_text(encoding='utf-8'))
    runtime=json.loads((results/'model_runtime.json').read_text(encoding='utf-8'))
    cases={x['id']:x for x in json.loads((ROOT/'examples/cases.json').read_text(encoding='utf-8'))}
    assert summary['provider']=='open-model' and summary['live_llm_tested']
    assert len(rows)==len(cases)*2*summary['repeats']==96
    assert download['verified'] and runtime['status']=='ready'
    assert download['sha256']==runtime['model_sha256']==manifest['sha256']
    assert manifest['license']=='Apache-2.0'
    assert hashlib.sha256((ROOT/'examples/cases.json').read_bytes()).hexdigest()==summary['case_sha256']
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest for p,digest in summary['source_sha256'].items())
    ids=set()
    for row in rows:
        trace=json.loads((results/'traces'/f"{row['case_id']}_{row['version']}_{row['trial']}.json").read_text(encoding='utf-8'))
        events=trace['trace']['events']
        exchange=next(e for e in events if e['type']=='ModelObservation')
        assert row['llm_calls']==1 and exchange['response']['model']==manifest['server_alias']
        assert exchange['response']['finish_reason']=='stop'
        assert exchange['response']['usage']['prompt_tokens']>0 and exchange['response']['usage']['completion_tokens']>0
        assert row['response_id']==exchange['response']['id'] and row['response_id'] not in ids
        ids.add(row['response_id'])
        assert events[-1]['type']=='Final' and events[-2]['type']=='Decision'
        if trace['status']=='draft':assert independent_oracle(cases[row['case_id']]['project'],trace['items'])
    for cid in cases:
        assert len({r['request_sha256'] for r in rows if r['case_id']==cid})==1
    assert len(json.loads((results/'a2_failure_cases.json').read_text(encoding='utf-8')))>=2
    tests=json.loads((results/'unit_tests.json').read_text())
    ui=json.loads((results/'live_ui_smoke.json').read_text())
    assert tests['successful'] and ui['status']=='passed'
    podman=json.loads((results/'podman/podman_verification.json').read_text())
    repository=ROOT/'results/github_repository.json'
    github=json.loads(repository.read_text()) if repository.exists() else {'status':'not_created','url':None,'teacher_access_status':'not_configured'}
    podman_audit=audit_podman() if podman['status']=='passed' else None
    student=json.loads((ROOT/'documents/student_info.json').read_text(encoding='utf-8'))
    student_complete=all(student.get(k) for k in ('name','student_id','class'))
    receipt={'open_source_model_requirement':'completed','model':manifest['repository'],'license':manifest['license'],
             'weight_sha256':manifest['sha256'],'live_model_experiment_runs':len(rows),
             'distinct_model_response_ids':len(ids),'identical_paired_requests_verified':True,
             'source_hashes_match':True,'unit_tests_passed':tests['tests_run'],'live_ui':ui['status'],
             'podman_status':podman['status'],'formal_experiment_path':'results/podman/model',
             'podman_evidence_audit':podman_audit,'cover_information_completed':student_complete,'github':github,
             'all_teacher_requirements_completed':bool(podman_audit) and student_complete and github['status']=='uploaded'
                and github.get('teacher_access_status') in ('public','confirmed')}
    (results/'requirements_audit.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(receipt,ensure_ascii=False,indent=2))
    return receipt

if __name__=='__main__':audit()
