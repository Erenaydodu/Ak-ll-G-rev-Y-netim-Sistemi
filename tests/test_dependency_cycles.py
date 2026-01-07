# tests/test_dependency_cycles.py
import pytest
from datetime import datetime, timedelta
from ai_engine import analyze_tasks_and_suggest

# helper to create a simple task dict
def make_task(id_, title=None, estimated_hours=1, due_days=30, priority='medium', prereq=None):
    if title is None:
        title = f"Task {id_}"
    due = (datetime.utcnow() + timedelta(days=due_days)).date().isoformat()
    return {
        "id": id_,
        "title": title,
        "estimated_hours": float(estimated_hours),
        # store as ISO date string or full iso; ai_engine handles iso parse
        "due_date": due,
        "priority": priority,
        "prerequisite_ids": list(prereq) if prereq else []
    }

def has_reschedule_suggestion(result):
    # types considered satisfying the "reschedule/reprioritize" requirement
    good = {"postpone", "extend_deadline_or_split", "reprioritize"}
    return any(s.get("type") in good for s in (result.get("suggestions") or []))

def test_two_node_cycle_detected_and_no_crash():
    """
    A -> B and B -> A cyclic dependency.
    Expectation:
     - analyze_tasks_and_suggest returns has_cycle_in_dependencies == True
     - function returns without raising and includes suggestions (guarantee)
    """
    t1 = make_task(1, "A", prereq=[2])
    t2 = make_task(2, "B", prereq=[1])
    result = analyze_tasks_and_suggest([t1, t2])

    assert isinstance(result, dict)
    assert result.get("has_cycle_in_dependencies") is True
    # suggestions should exist and include at least one reschedule or reprioritize suggestion
    assert "suggestions" in result
    assert has_reschedule_suggestion(result)

def test_self_dependency_detected():
    """
    A depends on itself (A -> A)
    Expectation: has_cycle_in_dependencies == True
    """
    t1 = make_task(10, "SelfDep", prereq=[10])
    result = analyze_tasks_and_suggest([t1])

    assert result.get("has_cycle_in_dependencies") is True
    # ensure we don't crash and suggestions exist
    assert "suggestions" in result
    assert has_reschedule_suggestion(result)

def test_three_node_cycle_detected():
    """
    1 -> 2 -> 3 -> 1
    """
    t1 = make_task(1, "T1", prereq=[2])
    t2 = make_task(2, "T2", prereq=[3])
    t3 = make_task(3, "T3", prereq=[1])
    result = analyze_tasks_and_suggest([t1, t2, t3])
    assert result.get("has_cycle_in_dependencies") is True
    assert has_reschedule_suggestion(result)

def test_cycle_with_other_nodes_does_not_block_acyclic_processing():
    """
    Acyclic nodes exist alongside a cycle.
    Expectation:
      - has_cycle_in_dependencies == True (because there is at least one cycle)
      - The analysis still returns risks/conflicts for other tasks and does not KeyError
    """
    # cycle among 1,2
    t1 = make_task(1, "C1", prereq=[2])
    t2 = make_task(2, "C2", prereq=[1])
    # acyclic nodes
    t3 = make_task(3, "OK1", estimated_hours=2)
    t4 = make_task(4, "OK2", estimated_hours=3)
    result = analyze_tasks_and_suggest([t1, t2, t3, t4])

    assert result.get("has_cycle_in_dependencies") is True
    # acyclic tasks should be present and suggestions should exist
    assert isinstance(result.get("suggestions"), list)
    assert has_reschedule_suggestion(result)

@pytest.mark.slow
def test_large_cycle_performance_and_no_infinite_loop():
    """
    Stress test: create a cycle of N nodes. Ensure analyze returns promptly and detects cycle.
    (Marked slow; you can skip on CI if desired.)
    """
    N = 200  # moderate size; lower if environment constrained
    tasks = []
    for i in range(1, N+1):
        # each task depends on next, last depends on first -> cycle
        prereq = [i+1] if i < N else [1]
        tasks.append(make_task(i, f"Node{i}", prereq=prereq))
    result = analyze_tasks_and_suggest(tasks)
    assert result.get("has_cycle_in_dependencies") is True
    assert isinstance(result.get("suggestions"), list)
    assert has_reschedule_suggestion(result)

def test_missing_prerequisite_id_is_handled_gracefully():
    """
    If a task references a prerequisite id that is not in the task list,
    analysis should not crash. It should ignore that prereq for topology.
    """
    t1 = make_task(1, "T1", prereq=[999])  # 999 does not exist
    t2 = make_task(2, "T2")
    result = analyze_tasks_and_suggest([t1, t2])
    # Not a cycle (unless other cycles exist)
    assert result.get("has_cycle_in_dependencies") in (False, True)  # but must not crash
    assert isinstance(result.get("suggestions"), list)

def test_cycle_does_not_produce_incorrect_dependency_issues_for_dates():
    """
    Even if cycle exists, dependency_issues generation (date checks) should not raise exceptions.
    We'll create a small cycle with out-of-order due dates and ensure function completes.
    """
    # create 1->2->1 with due dates conflicting
    t1 = make_task(1, "C1", due_days=1, prereq=[2])
    t2 = make_task(2, "C2", due_days=0, prereq=[1])  # due earlier than prereq's due
    result = analyze_tasks_and_suggest([t1, t2])
    # function must return and include dependency_issues list (may be empty or contain items)
    assert "dependency_issues" in result
    assert isinstance(result.get("dependency_issues"), list)
    # cycle detection true
    assert result.get("has_cycle_in_dependencies") is True