"""SQLite memory, optimistic concurrency and atomic validation before write."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .domain import DomainError, progress, validate_plan, validate_project


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS workspace(
                    id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL,
                    revision INTEGER NOT NULL, active_plan_id TEXT);
                CREATE TABLE IF NOT EXISTS plans(
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL,
                    state_revision INTEGER NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS traces(
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL);
            ''')

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _snapshot(self, conn):
        row = conn.execute('SELECT * FROM workspace WHERE id=1').fetchone()
        if row is None:
            raise DomainError("EMPTY_STATE", "請先載入讀書資料。")
        result = json.loads(row['payload'])
        result['revision'] = row['revision']
        result['active_plan_id'] = row['active_plan_id']
        result['progress'] = progress(result)
        return result

    @staticmethod
    def _check_revision(state, expected):
        if type(expected) is not int or expected != state['revision']:
            raise DomainError("VERSION_CONFLICT", "進度已變動，請重新讀取並產生計畫。")

    def get_state(self):
        with self.connection() as conn:
            return self._snapshot(conn)

    def replace_project(self, raw, expected_revision=None):
        project = validate_project(raw)
        with self.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                row = conn.execute('SELECT revision FROM workspace WHERE id=1').fetchone()
                if row:
                    self._check_revision({'revision': row['revision']}, expected_revision)
                elif expected_revision is not None:
                    raise DomainError("VERSION_CONFLICT", "專案尚未建立。")
                revision = row['revision']+1 if row else 1
                conn.execute('INSERT OR REPLACE INTO workspace VALUES(1,?,?,NULL)',
                             (json.dumps(project, ensure_ascii=False), revision))
                conn.commit()
                return self._snapshot(conn)
            except Exception:
                conn.rollback()
                raise

    def update_progress(self, task_id, completed, expected_revision):
        if type(completed) is not bool:
            raise DomainError("INPUT_INVALID", "完成狀態必須為布林值。")
        with self.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                state = self._snapshot(conn)
                self._check_revision(state, expected_revision)
                if task_id not in {t['id'] for t in state['tasks']}:
                    raise DomainError("UNKNOWN_TASK", "找不到這個單元。")
                done = set(state['completed'])
                changed = (task_id in done) != completed
                if completed:
                    done.add(task_id)
                else:
                    done.discard(task_id)
                if changed:
                    clean = validate_project({**state, 'completed': sorted(done)})
                    conn.execute('UPDATE workspace SET payload=?, revision=revision+1 WHERE id=1',
                                 (json.dumps(clean, ensure_ascii=False),))
                conn.commit()
                return self._snapshot(conn)
            except Exception:
                conn.rollback()
                raise

    def save_plan(self, items, expected_revision):
        with self.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            try:
                state = self._snapshot(conn)
                self._check_revision(state, expected_revision)
                check = validate_plan(state, items)
                if not check['valid']:
                    raise DomainError("PLAN_INVALID", "; ".join(e['message'] for e in check['errors']))
                plan_id = uuid4().hex
                conn.execute('INSERT INTO plans VALUES(?,?,?,?)',
                             (plan_id, json.dumps(items, ensure_ascii=False), expected_revision,
                              datetime.now(timezone.utc).isoformat()))
                conn.execute('UPDATE workspace SET active_plan_id=?, revision=revision+1 WHERE id=1', (plan_id,))
                conn.commit()
                return {'plan_id': plan_id, 'revision': expected_revision+1, 'items': items}
            except Exception:
                conn.rollback()
                raise

    def get_active_plan(self):
        with self.connection() as conn:
            row = conn.execute('SELECT p.* FROM plans p JOIN workspace w ON p.id=w.active_plan_id WHERE w.id=1').fetchone()
            return {**dict(row), 'items': json.loads(row['payload'])} if row else None

    def save_trace(self, trace):
        with self.connection() as conn:
            conn.execute('INSERT OR REPLACE INTO traces VALUES(?,?,?)',
                         (trace['run_id'], json.dumps(trace, ensure_ascii=False), datetime.now(timezone.utc).isoformat()))

    def latest_traces(self, limit=10):
        with self.connection() as conn:
            rows = conn.execute('SELECT payload FROM traces ORDER BY created_at DESC LIMIT ?', (limit,)).fetchall()
            return [json.loads(row['payload']) for row in rows]
