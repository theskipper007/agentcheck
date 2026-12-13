"""Baseline comparison. Decides whether a run is a regression."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from .metrics import ScenarioStats, SuiteStats
from .spec import GateThresholds


class ScenarioDiff(BaseModel):
    scenario_id: str
    title: str
    tags: list[str]
    change: Literal["regressed", "improved", "unchanged", "new", "removed"]
    baseline_pass_rate: float | None
    current_pass_rate: float | None
    baseline_cost_usd: float | None
    current_cost_usd: float | None
    reason: str | None = None


class GateResult(BaseModel):
    passed: bool
    baseline_run: str | None
    reasons: list[str]
    pass_rate_delta_pts: float | None
    cost_delta_pct: float | None
    diffs: list[ScenarioDiff]


def compare(
    current: SuiteStats, current_sc: list[ScenarioStats],
    baseline: SuiteStats | None, baseline_sc: list[ScenarioStats] | None,
    thresholds: GateThresholds, baseline_run: str | None,
) -> GateResult:
    if baseline is None or baseline_sc is None:
        return GateResult(passed=True, baseline_run=None, reasons=["no baseline: this run becomes it"],
                          pass_rate_delta_pts=None, cost_delta_pct=None, diffs=[])
    reasons: list[str] = []
    delta_pts = (current.pass_rate - baseline.pass_rate) * 100
    if -delta_pts > thresholds.max_pass_rate_drop_pts:
        reasons.append(f"pass rate fell {abs(delta_pts):.1f} pts "
                       f"(limit {thresholds.max_pass_rate_drop_pts:.0f})")
    cost_pct = ((current.mean_cost_usd / baseline.mean_cost_usd) - 1) * 100 if baseline.mean_cost_usd else 0.0
    if cost_pct > thresholds.max_cost_increase_pct:
        reasons.append(f"mean cost rose {cost_pct:.0f}% (limit {thresholds.max_cost_increase_pct:.0f}%)")

    base = {s.scenario_id: s for s in baseline_sc}
    cur = {s.scenario_id: s for s in current_sc}
    diffs: list[ScenarioDiff] = []
    for sid in sorted(set(base) | set(cur)):
        b, c = base.get(sid), cur.get(sid)
        ref = c or b
        assert ref is not None
        if b is None:
            change = "new"
        elif c is None:
            change = "removed"
        elif (b.pass_all and not c.pass_all) or c.pass_rate < b.pass_rate:
            change = "regressed"
        elif c.pass_rate > b.pass_rate:
            change = "improved"
        else:
            change = "unchanged"
        diffs.append(ScenarioDiff(
            scenario_id=sid, title=ref.title, tags=ref.tags, change=change,
            baseline_pass_rate=b.pass_rate if b else None, current_pass_rate=c.pass_rate if c else None,
            baseline_cost_usd=b.mean_cost_usd if b else None, current_cost_usd=c.mean_cost_usd if c else None,
            reason=c.first_failure if c and change == "regressed" else None,
        ))
        if b and c and thresholds.fail_on_lost_pass_k and b.pass_all and not c.pass_all:
            reasons.append(f"{sid} lost pass^k ({c.passes}/{c.runs} runs passed)")
        if b and c and thresholds.fail_on_new_violation and c.violations > b.violations:
            reasons.append(f"{sid} has new policy violations ({b.violations} -> {c.violations})")

    order = {"regressed": 0, "new": 1, "improved": 2, "removed": 3, "unchanged": 4}
    diffs.sort(key=lambda d: (order[d.change], d.scenario_id))
    return GateResult(passed=not reasons, baseline_run=baseline_run, reasons=reasons,
                      pass_rate_delta_pts=round(delta_pts, 2), cost_delta_pct=round(cost_pct, 2),
                      diffs=diffs)
