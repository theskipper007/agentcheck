from agentcheck.gate import compare
from agentcheck.metrics import ResultRow, percentile, scenario_stats, suite_stats
from agentcheck.spec import GateThresholds


def row(sid, i, passed, cost=0.01, violations=0):
    return ResultRow(scenario_id=sid, title=sid, tags=["happy"], run_index=i, scenario_hash="h",
                     rubric=None, passed=passed, decision=None, cost_usd=cost, latency_ms=1000 + i,
                     tokens=10, violations=violations, precision=1, recall=1, stop_reason="answer",
                     fixture_warnings=[], checks=[{"name": "c", "passed": passed, "detail": "d"}],
                     judge=None, trace={})


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3
    assert percentile([], 0.95) == 0.0


def test_pass_k_is_stricter_than_pass_rate():
    rows = [row("a", i, True) for i in range(5)] + [row("b", i, i != 2) for i in range(5)]
    st = suite_stats(rows, faulted={"b"})
    assert st.pass_rate == 0.9
    assert st.pass_k == 0.5
    assert st.pass_at_k == 1.0
    assert st.recovery_rate == 0.8


def test_gate_catches_lost_pass_k_and_regressions_sort_first():
    base = [row("a", i, True) for i in range(5)] + [row("b", i, False) for i in range(5)]
    cur = [row("a", i, i != 0) for i in range(5)] + [row("b", i, True) for i in range(5)]
    g = compare(suite_stats(cur, set()), scenario_stats(cur), suite_stats(base, set()),
                scenario_stats(base), GateThresholds(), "base")
    assert not g.passed
    assert g.diffs[0].scenario_id == "a" and g.diffs[0].change == "regressed"
    assert any("lost pass^k" in r for r in g.reasons)


def test_gate_catches_cost_increase():
    base = [row("a", i, True, cost=0.010) for i in range(5)]
    cur = [row("a", i, True, cost=0.013) for i in range(5)]
    g = compare(suite_stats(cur, set()), scenario_stats(cur), suite_stats(base, set()),
                scenario_stats(base), GateThresholds(), "base")
    assert not g.passed and "cost rose 30%" in g.reasons[0]


def test_first_run_passes_and_becomes_baseline():
    cur = [row("a", 0, False)]
    g = compare(suite_stats(cur, set()), scenario_stats(cur), None, None, GateThresholds(), None)
    assert g.passed and g.baseline_run is None
