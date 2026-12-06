"""Input and plan validation. Model output never decides task duration or identity."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Any


class DomainError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def iso_date(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise DomainError("INPUT_INVALID", f"{field} 必須為 YYYY-MM-DD。")
    try:
        result = date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise DomainError("INPUT_INVALID", f"{field} 日期無效。") from exc
    if result != value:
        raise DomainError("INPUT_INVALID", f"{field} 必須為 YYYY-MM-DD。")
    return result


def validate_project(raw: Any) -> dict:
    if not isinstance(raw, dict):
        raise DomainError("INPUT_INVALID", "專案必須是 JSON 物件。")
    capacities = raw.get("capacities")
    tasks = raw.get("tasks")
    if not isinstance(capacities, dict) or not capacities or len(capacities) > 90:
        raise DomainError("INPUT_INVALID", "請提供 1 至 90 天的每日可用分鐘數。")
    caps = {}
    for day, minutes in capacities.items():
        iso_date(day, "capacities")
        if type(minutes) is not int or not 0 <= minutes <= 1440:
            raise DomainError("INPUT_INVALID", "每日可用時間須為 0 至 1440 的整數。")
        caps[day] = minutes
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 60:
        raise DomainError("INPUT_INVALID", "請提供 1 至 60 個讀書單元。")
    cleaned = []
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise DomainError("INPUT_INVALID", "每個單元必須是 JSON 物件。")
        tid = task.get("id")
        if not isinstance(tid, str) or not tid.strip() or len(tid) > 60 or tid in seen:
            raise DomainError("INPUT_INVALID", "單元 id 必須非空、唯一且不超過 60 字。")
        seen.add(tid)
        for field in ("subject", "title"):
            if not isinstance(task.get(field), str) or not task[field].strip() or len(task[field]) > 180:
                raise DomainError("INPUT_INVALID", f"單元 {tid} 的 {field} 必填且不超過 180 字。")
        minutes = task.get("minutes")
        if type(minutes) is not int or not 1 <= minutes <= 1440:
            raise DomainError("INPUT_INVALID", f"單元 {tid} 時間須為 1 至 1440 的整數。")
        deadline = iso_date(task.get("deadline"), f"{tid}.deadline")
        deps = task.get("prerequisites", [])
        if not isinstance(deps, list) or any(not isinstance(d, str) for d in deps):
            raise DomainError("INPUT_INVALID", "prerequisites 必須是單元 id 陣列。")
        if len(set(deps)) != len(deps) or tid in deps:
            raise DomainError("INPUT_INVALID", "先修單元不可重複或包含自己。")
        cleaned.append({"id": tid, "subject": task["subject"].strip(), "title": task["title"].strip(),
                        "minutes": minutes, "deadline": deadline, "prerequisites": deps[:]})
    by_id = {t["id"]: t for t in cleaned}
    visited, visiting = set(), set()

    def visit(tid: str):
        if tid in visiting:
            raise DomainError("INPUT_INVALID", "先修關係包含循環，請先修正。")
        if tid in visited:
            return
        visiting.add(tid)
        for dep in by_id[tid]["prerequisites"]:
            if dep not in by_id:
                raise DomainError("INPUT_INVALID", f"先修單元 {dep} 不存在。")
            visit(dep)
        visiting.remove(tid)
        visited.add(tid)

    for tid in by_id:
        visit(tid)
    completed = raw.get("completed", [])
    if not isinstance(completed, list) or any(not isinstance(x, str) for x in completed):
        raise DomainError("INPUT_INVALID", "completed 必須是單元 id 陣列。")
    if len(set(completed)) != len(completed) or not set(completed) <= set(by_id):
        raise DomainError("INPUT_INVALID", "完成紀錄不可重複或指向未知單元。")
    start = iso_date(raw.get("start_date", min(caps)), "start_date")
    if not any(d >= start for d in caps):
        raise DomainError("INPUT_INVALID", "開始日期後沒有可規劃的日期。")
    return {"name": str(raw.get("name", "我的考研計畫"))[:120], "start_date": start,
            "capacities": dict(sorted(caps.items())), "tasks": cleaned, "completed": completed[:]}


def validate_plan(state: dict, items: Any) -> dict:
    errors = []
    if not isinstance(items, list) or len(items) > 120:
        return {"valid": False, "errors": [{"code": "PLAN_SCHEMA", "message": "items 必須為陣列且不超過 120 項。"}]}
    tasks = {t["id"]: t for t in state["tasks"]}
    completed = set(state["completed"])
    pending = set(tasks) - completed
    counts = Counter()
    daily = defaultdict(int)
    positions = {}

    def error(code, message):
        errors.append({"code": code, "message": message})

    for index, item in enumerate(items):
        if not isinstance(item, dict) or set(item) != {"task_id", "date"}:
            error("PLAN_SCHEMA", "每項只能包含 task_id 與 date；時間由原始單元讀取。")
            continue
        tid, day = item["task_id"], item["date"]
        if not isinstance(tid, str) or tid not in tasks:
            error("UNKNOWN_TASK", "計畫包含未知單元。")
            continue
        counts[tid] += 1
        if tid in completed:
            error("COMPLETED_TASK", f"{tid} 已完成，不應重新安排。")
        try:
            iso_date(day, "date")
        except DomainError:
            error("PLAN_DATE", f"{tid} 的日期格式無效。")
            continue
        positions[tid] = (day, index)
        if day not in state["capacities"] or day < state["start_date"]:
            error("PLAN_DATE", f"{tid} 位於可規劃日期之外。")
        if day > tasks[tid]["deadline"]:
            error("DEADLINE", f"{tid} 超過截止日期。")
        daily[day] += tasks[tid]["minutes"]
    for tid, count in counts.items():
        if count > 1:
            error("DUPLICATE_TASK", f"{tid} 被重複安排。")
    missing = sorted(pending - set(counts))
    if missing:
        error("MISSING_TASK", "遺漏單元：" + ", ".join(missing))
    for day, used in daily.items():
        capacity = state["capacities"].get(day, 0)
        if used > capacity:
            error("CAPACITY", f"{day} 超時 {used-capacity} 分鐘。")
    for tid, position in positions.items():
        for dep in tasks[tid]["prerequisites"]:
            if dep not in completed and (dep not in positions or positions[dep] >= position):
                error("PREREQUISITE", f"{tid} 必須在 {dep} 之後。")
    return {"valid": not errors, "errors": errors, "daily_minutes": dict(sorted(daily.items())),
            "coverage": {"scheduled": len(set(counts) & pending), "pending": len(pending)}}


def progress(state: dict) -> dict:
    completed = set(state["completed"])
    total_minutes = sum(t["minutes"] for t in state["tasks"])
    done_minutes = sum(t["minutes"] for t in state["tasks"] if t["id"] in completed)
    total = len(state["tasks"])
    return {"total": total, "completed": len(completed), "pending": total-len(completed),
            "unit_percent": round(100*len(completed)/total, 1) if total else 0,
            "minute_percent": round(100*done_minutes/total_minutes, 1) if total_minutes else 0,
            "remaining_minutes": total_minutes-done_minutes}
