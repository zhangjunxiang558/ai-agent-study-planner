"""Validate uploaded Podman evidence against raw traces and current Agent code."""
import hashlib
import json
from pathlib import Path
import re
import statistics

from evaluate import independent_oracle, brute_feasible

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit_podman():
    folder = ROOT / 'results/podman'
    experiment = folder / 'model'
    receipt = read(folder / 'podman_verification.json')
    summary = read(experiment / 'evaluation_summary.json')
    manifest = read(ROOT / 'models/model_manifest.json')
    cases = {c['id']: c for c in read(ROOT / 'examples/cases.json')}
    rows = [json.loads(line) for line in
            (experiment / 'evaluation_runs.jsonl').read_text(encoding='utf-8').splitlines()]
    assert receipt['status'] == 'passed'
    assert all(receipt[k] for k in ('persistence_verified', 'model_health_passed', 'live_model_verified'))
    expected_steps = {'podman_info', 'build_app', 'unit_and_ui_tests', 'new_container_readback',
                      'build_model', 'start_model', 'live_model_benchmark', 'live_model_ui'}
    assert expected_steps <= {s['name'] for s in receipt['steps']}
    assert all(s['returncode'] == 0 for s in receipt['steps'])
    assert receipt['download']['verified']
    for key in ('repository', 'revision', 'filename', 'sha256', 'size_bytes', 'license'):
        assert receipt['download'][key] == manifest[key]
    assert summary['model_manifest'] == manifest
    assert summary['provider'] == 'open-model' and summary['live_llm_tested']
    assert summary['cases'] == len(cases) == 16 and summary['repeats'] == 3
    assert hashlib.sha256((ROOT / 'examples/cases.json').read_bytes()).hexdigest() == summary['case_sha256']
    for path, digest in summary['source_sha256'].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    for case in cases.values():
        assert brute_feasible(case['project']) == (case['expected_status'] == 'draft')
    expected = {(cid, version, trial) for cid in cases
                for version in ('baseline', 'enhanced') for trial in (1, 2, 3)}
    assert len(rows) == len(expected) == 96
    assert {(r['case_id'], r['version'], r['trial']) for r in rows} == expected
    ids = set()
    for row in rows:
        result = read(experiment / 'traces' / f"{row['case_id']}_{row['version']}_{row['trial']}.json")
        trace = result['trace']
        assert trace['provider'] == result['provider'] == 'open-model'
        assert trace['llm_calls'] == row['llm_calls'] == 1
        assert result['version'] == row['version']
        events = trace['events']
        exchanges = [e for e in events if e['type'] == 'ModelObservation']
        assert len(exchanges) == 1
        exchange = exchanges[0]
        response = exchange['response']
        request = exchange['request']
        digest = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        assert digest == exchange['request_sha256'] == row['request_sha256']
        for key, value in manifest['generation'].items():
            assert request[key] == value
        assert request['model'] == response['model'] == manifest['server_alias']
        assert response['finish_reason'] == row['finish_reason'] == 'stop'
        assert response['id'] == row['response_id'] and response['id'] not in ids
        ids.add(response['id'])
        for key in ('prompt_tokens', 'completion_tokens'):
            assert response['usage'][key] == row[key] > 0
        validation_call = next(e for e in events if e['type'] == 'ToolCall' and e['tool'] == 'validate_plan')
        assert json.loads(response['content'])['items'] == validation_call['arguments']['items']
        assert events[-1]['type'] == 'Final' and events[-2]['type'] == 'Decision'
        assert row['actual_status'] == result['status']
        assert row['expected_status'] == cases[row['case_id']]['expected_status']
        compliant = result['status'] != 'draft' or independent_oracle(cases[row['case_id']]['project'], result['items'])
        assert compliant
        assert row['passed'] == (result['status'] == row['expected_status'] and compliant)
        assert row['items'] == result['items']
        assert row['tool_calls'] == trace['tool_calls']
        assert row['duration_ms'] == trace['duration_ms']
        assert row['repaired'] == any(e['type'] == 'ToolCall' and e['tool'] == 'repair_plan' for e in events)
    for cid in cases:
        assert len({r['request_sha256'] for r in rows if r['case_id'] == cid}) == 1
    for version in ('baseline', 'enhanced'):
        group = [r for r in rows if r['version'] == version]
        feasible = [r for r in group if r['expected_status'] == 'draft']
        saved = [r for r in group if r['saved_plan_valid'] is not None]
        actual = summary['versions'][version]
        recomputed = {
            'passed': sum(r['passed'] for r in group), 'total': len(group),
            'case_pass_rate': sum(r['passed'] for r in group) / len(group),
            'feasible_successes': sum(r['passed'] for r in feasible), 'feasible_total': len(feasible),
            'feasible_success_rate': sum(r['passed'] for r in feasible) / len(feasible),
            'saved_plans': len(saved), 'saved_compliance_rate': sum(r['saved_plan_valid'] for r in saved) / len(saved),
            'median_ms': statistics.median(r['duration_ms'] for r in group),
            'max_ms': max(r['duration_ms'] for r in group),
            'mean_tool_calls': statistics.mean(r['tool_calls'] for r in group),
            'llm_calls': sum(r['llm_calls'] for r in group), 'model_responses': len(group),
            'prompt_tokens': sum(r['prompt_tokens'] for r in group),
            'completion_tokens': sum(r['completion_tokens'] for r in group),
            'repair_calls': sum(r['repaired'] for r in group)}
        for key, value in recomputed.items():
            assert abs(actual[key] - value) < 0.001, (version, key)
    log = (folder / 'podman_verification.log').read_text(encoding='utf-8')
    assert log.startswith('## podman_info\n')
    info, _ = json.JSONDecoder().raw_decode(log[len('## podman_info\n'):])
    unit_log = log.split('## unit_and_ui_tests\n', 1)[1].split('## volume_create\n', 1)[0]
    count = int(re.search(r'Ran (\d+) tests in ', unit_log).group(1))
    assert count == 30 and re.search(r'^OK$', unit_log, re.MULTILINE)
    ui = read(folder / 'live_ui_smoke.json')
    assert ui['status'] == 'passed' and ui['provider'] == 'open-model'
    assert ui['adopted'] and ui['llm_calls'] == 1 and ui['progress_after_restart'] == '1 / 7'
    assert 'n_threads = 4' in log
    output = {
        'status': 'passed', 'evidence_origin': 'user-uploaded results.zip',
        'verification_started_at_utc': receipt['checked_at_utc'],
        'experiment_completed_at_utc': summary['measured_at_utc'],
        'formal_experiment_path': 'results/podman/model',
        'live_model_experiment_runs': len(rows), 'distinct_model_response_ids': len(ids),
        'paired_requests_identical': True, 'agent_source_hashes_match': True,
        'dataset_labels_independently_checked': True, 'metrics_recomputed_from_raw_traces': True,
        'unit_tests_passed': count, 'live_ui_status': ui['status'], 'persistence_verified': True,
        'podman_engine_version': info['version']['Version'],
        'machine': {k: info['host'][k] for k in ('arch', 'cpus', 'memTotal', 'kernel')},
        'model_threads': 4, 'versions': summary['versions']}
    (folder / 'evidence_audit.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return output


if __name__ == '__main__':
    print(json.dumps(audit_podman(), ensure_ascii=False, indent=2))
