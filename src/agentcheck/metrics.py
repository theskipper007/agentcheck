"""Aggregate run results into scenario and suite metrics."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from pydantic import BaseModel


class ResultRow(BaseModel):
    """One scored run of one scenario. This is what the store persists."""

    scenario_id: str
    title: str
    tags: list[str]
    run_index: int
    scenario_hash: str
    rubric: str | None
    passed: bool
    decision: str | None
    cost_usd: float
    latency_ms: float
    tokens: int
    violations: int
    precision: float
    recall: float
    stop_reason: str
    fixture_warnings: list[str]
    checks: list[dict[str, Any]]
    judge: dict[str, Any] | None
    trace: dict[str, Any]


class ScenarioStats(BaseModel):
    scenario_id: str
    title: str
    tags: list[str]
    runs: int
    passes: int
    pass_rate: float
    pass_all: bool  # pass^k: every run passed
    pass_any: bool  # pass@k: at least one run passed
    mean_cost_usd: float
    p95_latency_ms: float
    violations: int
    precision: float
    recall: float
    fixture_warnings: list[str]
    first_failure: str | None


class SuiteStats(BaseModel):
    scenarios: int
    runs: int
    pass_rate: float
    pass_k: float  # share of scenarios with pass^k
    pass_at_k: float
    mean_cost_usd: float
    total_cost_usd: float
    p50_latency_ms: float
    p95_latency_ms: float
    violations: int
    precision: float
    recall: float
    recovery_rate: float | None  # pass rate on runs that met an injected fault
    expired_fixtures: int
    by_tag: dict[str, float]


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _first_failure(rows: list[ResultRow]) -> str | None:
    for r in rows:
        if r.passed:
            continue
        for c in r.checks:
            if not c["passed"]:
                return f"{c['name']}: {c['detail']}".rstrip(": ")
        if r.judge and not r.judge["passed"]:
            return f"judge: {r.judge['reason']}"
    return None


def scenario_stats(rows: list[ResultRow]) -> list[ScenarioStats]:
    groups: dict[str, list[ResultRow]] = defaultdict(list)
    for r in rows:
        groups[r.scenario_id].append(r)
    out = []
    for sid, rs in sorted(groups.items()):
        passes = sum(r.passed for r in rs)
        out.append(ScenarioStats(
            scenario_id=sid, title=rs[0].title, tags=rs[0].tags, runs=len(rs), passes=passes,
            pass_rate=passes / len(rs), pass_all=passes == len(rs), pass_any=passes > 0,
            mean_cost_usd=sum(r.cost_usd for r in rs) / len(rs),
            p95_latency_ms=percentile([r.latency_ms for r in rs], 0.95),
            violations=sum(r.violations for r in rs),
            precision=sum(r.precision for r in rs) / len(rs),
            recall=sum(r.recall for r in rs) / len(rs),
            fixture_warnings=sorted({w for r in rs for w in r.fixture_warnings}),
            first_failure=_first_failure(rs),
        ))
    return out


def suite_stats(rows: list[ResultRow], faulted: set[str]) -> SuiteStats:
    sc = scenario_stats(rows)
    n = len(rows) or 1
    tags: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        for t in r.tags:
            tags[t].append(r.passed)
    fault_rows = [r for r in rows if r.scenario_id in faulted]
    return SuiteStats(
        scenarios=len(sc), runs=len(rows),
        pass_rate=sum(r.passed for r in rows) / n,
        pass_k=sum(s.pass_all for s in sc) / (len(sc) or 1),
        pass_at_k=sum(s.pass_any for s in sc) / (len(sc) or 1),
        mean_cost_usd=sum(r.cost_usd for r in rows) / n,
        total_cost_usd=sum(r.cost_usd for r in rows),
        p50_latency_ms=percentile([r.latency_ms for r in rows], 0.5),
        p95_latency_ms=percentile([r.latency_ms for r in rows], 0.95),
        violations=sum(r.violations for r in rows),
        precision=sum(r.precision for r in rows) / n,
        recall=sum(r.recall for r in rows) / n,
        recovery_rate=(sum(r.passed for r in fault_rows) / len(fault_rows)) if fault_rows else None,
        expired_fixtures=len({w for r in rows for w in r.fixture_warnings}),
        by_tag={t: sum(v) / len(v) for t, v in sorted(tags.items())},
    )
