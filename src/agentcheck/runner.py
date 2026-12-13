"""Run every scenario N times against an agent, concurrently, with a cap."""

from __future__ import annotations

import asyncio
import hashlib
import subprocess
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime

from . import __version__
from .adapters import AgentContext, build_adapter
from .gate import GateResult, compare
from .metrics import ResultRow, scenario_stats, suite_stats
from .pricing import PRICE_TABLE_VERSION
from .redact import redact
from .scoring import score_run
from .scoring.judge import build_judge, load_rubrics
from .spec import Scenario, Suite, load_scenarios
from .store import RunMeta, Store
from .tools import MockToolBackend, load_tool_schemas
from .trace import Trace


def _seed(scenario_id: str, run_index: int) -> int:
    return int(hashlib.sha256(f"{scenario_id}:{run_index}".encode()).hexdigest()[:8], 16)


def _git_sha() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, timeout=2, check=False)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


async def run_suite(
    suite: Suite,
    store: Store,
    runs: int = 5,
    concurrency: int = 8,
    label: str = "",
    only: list[str] | None = None,
    baseline: str | None = "last",
    on_result: Callable[[ResultRow], None] | None = None,
    run_id: str | None = None,
) -> tuple[RunMeta, GateResult]:
    scenarios = load_scenarios(suite)
    if only:
        scenarios = [s for s in scenarios if s.id in only or set(s.tags) & set(only)]
    schemas = load_tool_schemas(suite.tools_module)
    rubrics = load_rubrics(suite.root / suite.rubrics_dir)
    adapter = build_adapter(suite.agent)
    judge = build_judge(suite.judge)
    today = suite.clock or date.today()
    sem = asyncio.Semaphore(concurrency)
    started = datetime.now(UTC)

    async def one(sc: Scenario, i: int) -> ResultRow:
        async with sem:
            backend = MockToolBackend(sc, schemas)
            ctx = AgentContext(goal=sc.goal, tools=schemas, backend=backend, limits=sc.limits,
                               today=today, run_seed=_seed(sc.id, i), scenario_id=sc.id)
            try:
                trace = await asyncio.wait_for(adapter.run(ctx), timeout=300)
            except Exception as exc:  # an agent crash is a failed run, not a harness crash
                trace = Trace(stop_reason="error", error=f"{type(exc).__name__}: {exc}")
                trace.add("error", content=trace.error)
            # Redact before anything is judged or stored.
            trace = Trace.model_validate(redact(trace.model_dump()))
            score = await score_run(sc, trace, judge, rubrics)
            warnings = [
                f"{fx.path.name} expired\u00a0{fx.expires_at.date()}, captured\u00a0{fx.captured_at.date()}"
                for fx in backend.fixtures_used if fx.is_expired()
            ]
            row = ResultRow(
                scenario_id=sc.id, title=sc.title, tags=list(sc.tags), run_index=i,
                scenario_hash=sc.content_hash(), rubric=sc.expect.answer.rubric,
                passed=score.passed, decision=trace.decision, cost_usd=round(trace.cost_usd, 6),
                latency_ms=round(trace.latency_ms, 1), tokens=trace.tokens,
                violations=score.violations, precision=score.precision, recall=score.recall,
                stop_reason=trace.stop_reason, fixture_warnings=warnings,
                checks=[c.model_dump() for c in score.checks],
                judge=score.judge.model_dump() if score.judge else None,
                trace=trace.model_dump(),
            )
            if on_result:
                on_result(row)
            return row

    rows = await asyncio.gather(*(one(sc, i) for sc in scenarios for i in range(runs)))
    rows.sort(key=lambda r: (r.scenario_id, r.run_index))
    faulted = {s.id for s in scenarios if any(m.fault for m in s.tools.values())}
    stats = suite_stats(rows, faulted)
    sc_stats = scenario_stats(rows)

    run_id = run_id or f"{started.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    meta = RunMeta(
        id=run_id, suite=suite.name, label=label or suite.agent.version,
        started_at=started.isoformat(), finished_at=datetime.now(UTC).isoformat(),
        agent_adapter=suite.agent.adapter, agent_target=suite.agent.target,
        agent_version=suite.agent.version, judge=judge.name, agentcheck_version=__version__,
        price_table_version=PRICE_TABLE_VERSION, runs_per_scenario=runs, clock=today.isoformat(),
        git_sha=_git_sha(), stats=stats,
    )

    base = None
    if baseline == "last":
        base = store.latest(suite.name)
    elif baseline:
        base = store.get_run(baseline)
        if base is None:
            raise ValueError(f"baseline run {baseline} not found")
    if base is not None:
        base_sc = scenario_stats(store.get_rows(base.id))
        gate = compare(stats, sc_stats, base.stats, base_sc, suite.gate, base.id)
    else:
        gate = compare(stats, sc_stats, None, None, suite.gate, None)
    meta.gate = gate.model_dump()
    store.save_run(meta, rows)
    return meta, gate
