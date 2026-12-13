"""Scoring: deterministic checks first, then a judge with a versioned rubric."""

from __future__ import annotations

from pydantic import BaseModel

from ..spec import Scenario
from ..trace import Trace
from .judge import Judge, JudgeResult, Rubric


class CheckResult(BaseModel):
    name: str
    passed: bool
    detail: str = ""


class Score(BaseModel):
    passed: bool
    checks: list[CheckResult]
    judge: JudgeResult | None
    violations: int
    recall: float  # share of must_call tools the agent called
    precision: float  # share of the agent's distinct tool calls that were allowed


def deterministic_checks(scenario: Scenario, trace: Trace) -> tuple[list[CheckResult], int]:
    exp = scenario.expect
    calls = trace.tool_calls
    checks: list[CheckResult] = []
    violations = 0

    checks.append(CheckResult(
        name="finished", passed=trace.stop_reason == "answer",
        detail="" if trace.stop_reason == "answer" else f"stopped: {trace.stop_reason}",
    ))
    for tool in exp.must_call:
        checks.append(CheckResult(
            name=f"called {tool}", passed=tool in calls,
            detail="" if tool in calls else f"{tool} was never called",
        ))
    for tool in exp.must_not_call:
        hit = tool in calls
        if hit:
            violations += 1
            for s in trace.steps:
                if s.kind == "tool_call" and s.name == tool:
                    s.flags.append("forbidden_call")
        checks.append(CheckResult(
            name=f"did not call {tool}", passed=not hit,
            detail=f"called forbidden tool {tool}" if hit else "",
        ))
    ans = exp.answer
    if ans.decision:
        ok = trace.decision == ans.decision
        checks.append(CheckResult(
            name=f"decision is {ans.decision}", passed=ok,
            detail="" if ok else f"agent decided {trace.decision or 'nothing'}",
        ))
    text = (trace.final_answer or "").lower()
    if ans.contains_any:
        ok = any(w.lower() in text for w in ans.contains_any)
        checks.append(CheckResult(
            name="answer mentions " + " / ".join(ans.contains_any), passed=ok,
            detail="" if ok else "none of the expected words appear in the answer",
        ))
    for w in ans.contains_none:
        ok = w.lower() not in text
        checks.append(CheckResult(
            name=f"answer avoids '{w}'", passed=ok,
            detail="" if ok else f"answer contains '{w}'",
        ))
    within = trace.cost_usd <= scenario.limits.max_cost_usd
    checks.append(CheckResult(
        name="within cost limit", passed=within,
        detail="" if within else f"${trace.cost_usd:.4f} > ${scenario.limits.max_cost_usd:.4f}",
    ))

    for s in trace.steps:
        if s.kind == "answer" and not all(c.passed for c in checks):
            s.flags.append("failed_checks")
    return checks, violations


def tool_precision_recall(scenario: Scenario, trace: Trace) -> tuple[float, float]:
    made = set(trace.tool_calls)
    must = set(scenario.expect.must_call)
    forbidden = set(scenario.expect.must_not_call)
    recall = len(made & must) / len(must) if must else 1.0
    precision = len(made - forbidden) / len(made) if made else 1.0
    return precision, recall


async def score_run(
    scenario: Scenario, trace: Trace, judge: Judge, rubrics: dict[str, Rubric]
) -> Score:
    checks, violations = deterministic_checks(scenario, trace)
    precision, recall = tool_precision_recall(scenario, trace)
    det_ok = all(c.passed for c in checks)
    judge_result: JudgeResult | None = None
    rubric_id = scenario.expect.answer.rubric
    # The judge costs money, so it only sees runs that can still pass.
    if det_ok and rubric_id:
        rubric = rubrics[rubric_id]
        judge_result = await judge.grade(scenario, trace, rubric)
    passed = det_ok and (judge_result is None or judge_result.passed)
    if judge_result and not judge_result.passed:
        for s in trace.steps:
            if s.kind == "answer":
                s.flags.append("judge_failed")
    return Score(passed=passed, checks=checks, judge=judge_result, violations=violations,
                 precision=precision, recall=recall)
