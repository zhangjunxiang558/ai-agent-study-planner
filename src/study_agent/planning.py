"""A2 input-order first-fit; A3 bounded constraint search after validation feedback."""
from __future__ import annotations

import time


def greedy_proposal(state):
    remaining = {d: m for d, m in state['capacities'].items() if d >= state['start_date']}
    result = []
    done = set(state['completed'])
    for task in state['tasks']:
        if task['id'] in done:
            continue
        for day in sorted(remaining):
            if day <= task['deadline'] and remaining[day] >= task['minutes']:
                result.append({'task_id': task['id'], 'date': day})
                remaining[day] -= task['minutes']
                break
    return result


def constraint_search(state, *, max_nodes=20000, timeout_seconds=2.0):
    started = time.monotonic()
    capacities = {d: m for d, m in state['capacities'].items() if d >= state['start_date']}
    done = set(state['completed'])
    pending = {t['id']: t for t in state['tasks'] if t['id'] not in done}
    needed = sum(t['minutes'] for t in pending.values())
    available = sum(capacities.values())
    if needed > available:
        return {'status': 'infeasible', 'items': [], 'nodes': 0,
                'reason': f'剩餘任務需 {needed} 分鐘，可用 {available} 分鐘，至少缺 {needed-available} 分鐘。',
                'gap_minutes': needed-available}
    placed, path = {}, []
    nodes, limited = 0, False

    def search():
        nonlocal nodes, limited
        if nodes >= max_nodes or time.monotonic()-started >= timeout_seconds:
            limited = True
            return False
        nodes += 1
        if len(placed) == len(pending):
            return True
        ready = [t for tid,t in pending.items() if tid not in placed and
                 all(dep in done or dep in placed for dep in t['prerequisites'])]
        if not ready:
            return False
        # Choosing a fixed topological order is complete: any feasible assignment
        # has nondecreasing predecessor dates; same-day execution uses this order.
        task = min(ready, key=lambda t: (t['deadline'], -t['minutes'], t['id']))
        earliest = max([state['start_date']] + [placed[d] for d in task['prerequisites'] if d in placed])
        for day in sorted(capacities):
            if not earliest <= day <= task['deadline'] or capacities[day] < task['minutes']:
                continue
            # Do not merge dates: deadline and prerequisite constraints differ.
            placed[task['id']] = day
            capacities[day] -= task['minutes']
            path.append({'task_id': task['id'], 'date': day})
            if search():
                return True
            path.pop()
            capacities[day] += task['minutes']
            del placed[task['id']]
            if limited:
                return False
        return False

    solved = search()
    if solved:
        return {'status': 'solved', 'items': sorted(path, key=lambda x:x['date']), 'nodes':nodes,
                'reason': '依期限、單元時間與先修關係搜尋到通過限制的安排。'}
    if limited:
        return {'status':'limit_reached', 'items':[], 'nodes':nodes,
                'reason':'搜尋達到時間或節點上限；尚不能判定沒有可行計畫。'}
    return {'status':'infeasible', 'items':[], 'nodes':nodes,
            'reason':'在目前單元不可拆分、期限與先修限制下沒有可行安排；可拆小單元或調整可用時間。'}
