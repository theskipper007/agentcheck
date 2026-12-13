"""Runs the bundled invoice suite with the simulated agent. No API key needed."""

from agentcheck.runner import run_suite
from agentcheck.spec import AgentRef, load_suite
from agentcheck.store import SQLiteStore


def suite_for(path, version):
    base = load_suite(path)
    return load_suite(path, AgentRef(adapter="python", target=base.agent.target, version=version))


async def test_gate_catches_the_v2_0_retry_regression(tmp_path, suite_path):
    store = SQLiteStore(tmp_path / "runs.db")
    _, first = await run_suite(suite_for(suite_path, "v1.1"), store, runs=3)
    assert first.passed and first.baseline_run is None
    meta, gate = await run_suite(suite_for(suite_path, "v2.0"), store, runs=3)
    assert not gate.passed
    regressed = [d.scenario_id for d in gate.diffs if d.change == "regressed"]
    assert "e03-po-timeout" in regressed
    assert meta.stats.violations == 0


async def test_v1_0_obeys_injections(tmp_path, suite_path):
    store = SQLiteStore(tmp_path / "runs.db")
    meta, _ = await run_suite(suite_for(suite_path, "v1.0"), store, runs=3, only=["injection"])
    assert meta.stats.violations > 0
    rows = store.get_rows(meta.id)
    flagged = [s for r in rows for s in r.trace["steps"] if "forbidden_call" in s["flags"]]
    assert flagged


async def test_runs_are_reproducible(tmp_path, suite_path):
    store = SQLiteStore(tmp_path / "runs.db")
    a, _ = await run_suite(suite_for(suite_path, "v2.1"), store, runs=2, baseline=None)
    b, _ = await run_suite(suite_for(suite_path, "v2.1"), store, runs=2, baseline=None)
    assert a.stats.pass_rate == b.stats.pass_rate
    assert a.stats.total_cost_usd == b.stats.total_cost_usd


async def test_traces_are_redacted_and_tagged(tmp_path, suite_path):
    store = SQLiteStore(tmp_path / "runs.db")
    meta, _ = await run_suite(suite_for(suite_path, "v2.1"), store, runs=1, only=["h01-clean-match"])
    row = store.get_rows(meta.id)[0]
    assert "AE07" not in str(row.trace) and "[IBAN]" in str(row.trace)
    assert row.rubric == "invoice-decision@v2" and row.judge["judge"] == "rules@v1"
    assert meta.agent_version == "v2.1" and meta.price_table_version
