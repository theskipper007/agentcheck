"""The record of one agent run: every step, with tokens, cost and latency."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

StepKind = Literal["thought", "tool_call", "tool_result", "answer", "error"]


class Step(BaseModel):
    index: int
    kind: StepKind
    name: str | None = None  # tool name for tool_call / tool_result
    content: Any = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    flags: list[str] = Field(default_factory=list)  # set by scorers, e.g. "forbidden_call"


class Trace(BaseModel):
    steps: list[Step] = Field(default_factory=list)
    final_answer: str | None = None
    decision: str | None = None
    stop_reason: Literal["answer", "max_steps", "max_cost", "error"] = "answer"
    error: str | None = None

    def add(self, kind: StepKind, **kw: Any) -> Step:
        step = Step(index=len(self.steps), kind=kind, **kw)
        self.steps.append(step)
        return step

    @property
    def tool_calls(self) -> list[str]:
        return [s.name for s in self.steps if s.kind == "tool_call" and s.name]

    @property
    def cost_usd(self) -> float:
        return sum(s.cost_usd for s in self.steps)

    @property
    def latency_ms(self) -> float:
        return sum(s.latency_ms for s in self.steps)

    @property
    def tokens(self) -> int:
        return sum(s.tokens_in + s.tokens_out for s in self.steps)
