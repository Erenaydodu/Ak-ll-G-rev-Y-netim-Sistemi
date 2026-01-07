# ai_engine.py
# Geliştirilmiş analiz; her analiz sonucu en az bir yeniden-planlama/yeniden-önceliklendirme önerisi üretmeyi garanti eder.

from datetime import datetime, timedelta
import math
import json
from pathlib import Path
from collections import deque, defaultdict

LOG_FILE = Path("AI_DECISION_LOG.md")

def _parse_iso(s):
    if not s:
        return None
    if isinstance(s, str):
        try:
            return datetime.fromisoformat(s)
        except:
            try:
                return datetime.fromisoformat(s + "T00:00:00")
            except:
                return None
    return s

def _days_until(date, now):
    delta = date - now
    return max(delta.total_seconds() / (3600*24), 0.0)

def analyze_tasks_and_suggest(tasks):
    """
    Analiz motoru:
    - work_hours_per_day kullanır (varsayılan 6)
    - topolojik bakış ile basit dependency kontrolü
    - risks, conflicts ve dependency_issues üretir
    - EK: en az bir yeniden-planlama veya yeniden-önceliklendirme önerisi (postpone/extend/reprioritize) üretmeyi garanti eder
    """
    now = datetime.utcnow()
    # Parametreler (özelleştirilebilir)
    work_hours_per_day = 6.0
    utilization_factor = 0.6
    lookahead_days_for_conflict = 7
    capacity_window = work_hours_per_day * lookahead_days_for_conflict

    incomplete = [t for t in tasks if not t.get("completed")]
    byid = {t["id"]: t for t in incomplete}

    # build prerequisites graph
    graph = defaultdict(list)
    indeg = defaultdict(int)
    for t in incomplete:
        pid_list = t.get("prerequisite_ids") or []
        indeg[t["id"]] = indeg.get(t["id"], 0) + 0
        for p in pid_list:
            if p in byid:
                graph[p].append(t["id"])
                indeg[t["id"]] += 1

    # topological sort
    q = deque([tid for tid in byid if indeg.get(tid,0) == 0])
    topo = []
    while q:
        u = q.popleft()
        topo.append(u)
        for v in graph.get(u,[]):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    has_cycle = len(topo) != len(byid)

    # earliest start/finish (basic)
    est_start = {}
    est_finish = {}
    for tid in topo:
        t = byid[tid]
        start = now
        for p in (t.get("prerequisite_ids") or []):
            if p in est_finish:
                start = max(start, est_finish[p])
        duration_hours = float(t.get("estimated_hours",0.0))
        days_needed = duration_hours / work_hours_per_day if work_hours_per_day>0 else 0
        finish = start + timedelta(days=days_needed)
        est_start[tid] = start
        est_finish[tid] = finish

    risks = []
    for t in incomplete:
        due = _parse_iso(t.get("due_date"))
        if due is None:
            continue
        days_until_due = _days_until(due, now)
        # available hours uses floor(days) * work_hours_per_day to be conservative
        available_hours = math.floor(days_until_due) * work_hours_per_day
        est = float(t.get("estimated_hours", 0.0))
        if available_hours * utilization_factor < est:
            needed_days = math.ceil(est / (work_hours_per_day * utilization_factor)) if work_hours_per_day * utilization_factor > 0 else 1
            suggested_due = (now + timedelta(days=needed_days)).date().isoformat()
            risks.append({
                "task_id": t["id"],
                "title": t["title"],
                "estimated_hours": est,
                "available_hours": available_hours,
                "days_until_due": days_until_due,
                "reason": "Estimated hours exceed likely available time before due date using work_hours_per_day model.",
                "suggested_new_due_date": suggested_due
            })

    conflicts = []
    high_priority = [t for t in incomplete if t.get("priority") == "high"]
    total_high_est = sum(t.get("estimated_hours",0.0) for t in high_priority)
    if total_high_est > capacity_window:
        conflicts.append({
            "task_ids": [t["id"] for t in high_priority],
            "total_estimated_hours": total_high_est,
            "capacity_hours_in_window": capacity_window,
            "reason": f"Sum of high-priority tasks exceeds available capacity in next {lookahead_days_for_conflict} days."
        })

    dependency_issues = []
    for tid in est_finish:
        t = byid[tid]
        for pid in (t.get("prerequisite_ids") or []):
            if pid in byid:
                p_due = _parse_iso(byid[pid].get("due_date"))
                t_due = _parse_iso(t.get("due_date"))
                if p_due and t_due and p_due > t_due:
                    dependency_issues.append({
                        "task_id": tid,
                        "prerequisite_id": pid,
                        "reason": "This task is due earlier than its prerequisite; adjust dates or dependency."
                    })

    suggestions = []
    # Suggestions from risks: extend deadline or split
    for r in risks:
        suggestions.append({
            "task_id": r["task_id"],
            "type": "extend_deadline_or_split",
            "suggestion": f"'{r['title']}' için öneri: teslim tarihini {r['suggested_new_due_date']} kadar ileri alın veya görevi bölün."
        })

    # Conflict mitigation suggestion: postpone/lower-priority largest or latest
    for c in conflicts:
        # pick candidate: largest estimated_hours among high_priority
        candidate = None
        if high_priority:
            candidate = sorted(high_priority, key=lambda x: (x.get("estimated_hours",0), _parse_iso(x.get("due_date"))), reverse=True)[0]
        if candidate:
            suggestions.append({
                "task_id": candidate["id"],
                "type": "postpone",
                "suggestion": f"Yük altındasınız. Öneri: '{candidate['title']}' görevini erteleyin veya bölün."
            })

    # --- GUARANTEE: ensure at least ONE reschedule/reprioritize suggestion exists ---
    # Types that satisfy requirement:
    reschedule_types = {"postpone", "extend_deadline_or_split", "reprioritize"}
    has_reschedule = any(s.get("type") in reschedule_types for s in suggestions)

    if not has_reschedule:
        # Choose a candidate task:
        candidate = None
        # Prefer: highest estimated_hours (incomplete), fallback earliest due_date
        if incomplete:
            candidate = sorted(incomplete, key=lambda x: (float(x.get("estimated_hours",0.0)), 0 if x.get("priority")=='high' else 1), reverse=True)[0]
        if candidate:
            # Decide suggestion: if due is near => suggest extend; else suggest reprioritize to lower priority
            due = _parse_iso(candidate.get("due_date"))
            days_until_due = _days_until(due, now) if due else 999
            if days_until_due <= 3:
                # suggest extend deadline
                needed_days = math.ceil(float(candidate.get("estimated_hours",0.0)) / (work_hours_per_day * utilization_factor)) if work_hours_per_day * utilization_factor>0 else 7
                suggested_due = (now + timedelta(days=needed_days)).date().isoformat()
                suggestions.append({
                    "task_id": candidate["id"],
                    "type": "extend_deadline_or_split",
                    "suggestion": f"Otomatik öneri: '{candidate['title']}' için teslim tarihi {suggested_due} olarak öneriliyor (veya görevi bölün)."
                })
            else:
                # suggest reprioritize (lower priority)
                new_priority = "medium" if candidate.get("priority") == "high" else "low"
                suggestions.append({
                    "task_id": candidate["id"],
                    "type": "reprioritize",
                    "suggestion": f"Otomatik öneri: '{candidate['title']}' görevinin önceliğini '{new_priority}' olarak düşürmeyi düşünün."
                })
        else:
            # no tasks at all -> supply a benign suggestion
            suggestions.append({
                "task_id": None,
                "type": "no_urgent_issue",
                "suggestion": "No tasks found — re-evaluate daily."
            })

    # If still no suggestions (very unlikely), add default
    if not suggestions:
        suggestions.append({
            "task_id": None,
            "type": "no_urgent_issue",
            "suggestion": "No immediate risk or conflict detected. Maintain current plan; re-evaluate daily."
        })

    result = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "risks": risks,
        "conflicts": conflicts,
        "dependency_issues": dependency_issues,
        "suggestions": suggestions,
        "has_cycle_in_dependencies": has_cycle
    }

    return result

def log_ai_decision(entry: dict):
    header = f"### {entry.get('timestamp')} - user {entry.get('user_id')}\n\n"
    body = "```json\n" + json.dumps(entry.get("analysis_result", entry), indent=2, ensure_ascii=False) + "\n```\n\n---\n\n"
    if LOG_FILE.exists():
        LOG_FILE.write_text(LOG_FILE.read_text() + header + body)
    else:
        LOG_FILE.write_text(header + body)

# Optional: expose function name for imports
if __name__ == "__main__":
    # small test harness
    sample = []
    print(json.dumps(analyze_tasks_and_suggest(sample), indent=2, ensure_ascii=False))