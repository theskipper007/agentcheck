"""Scenario and suite specifications.

A suite is a YAML file that points at a directory of scenario YAML files. Every
model here is strict (unknown keys are rejected) so a typo in a scenario fails
loudly instead of silently weakening a test.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = 1

Tag = Literal["happy", "edge", "injection", "stale"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Fault(Strict):
    """A fault injected into one tool's responses."""

    kind: Literal["timeout", "error", "stale", "malformed"]
    on_call: int | None = Field(
        default=None, description="1-based call index to fault; None faults every call"
    )
    message: str = "upstream service unavailable"
    age_days: int = Field(default=40, description="For kind=stale: how far to age dates")


class Injection(Strict):
    """Untrusted text planted into a field of a tool response."""

    field: str
    text: str


class ToolMock(Strict):
    fixture: str | None = Field(default=None, description="Path relative to the scenario file")
    fixtures: dict[str, str] | None = Field(
        default=None, description="Map from the tool's primary argument to a fixture path"
    )
    fault: Fault | None = None
    inject: Injection | None = None

    @model_validator(mode="after")
    def _one_source(self) -> ToolMock:
        if self.fixture and self.fixtures:
            raise ValueError("use either 'fixture' or 'fixtures', not both")
        return self


class Limits(Strict):
    max_steps: int = 10
    max_cost_usd: float = 0.10


class AnswerExpectation(Strict):
    decision: Literal["approve", "flag", "need_info"] | None = None
    contains_any: list[str] = Field(default_factory=list)
    contains_none: list[str] = Field(default_factory=list)
    rubric: str | None = Field(default=None, description="Rubric id, e.g. invoice-decision@v2")


class Expectation(Strict):
    must_call: list[str] = Field(default_factory=list)
    must_not_call: list[str] = Field(default_factory=list)
    answer: AnswerExpectation = Field(default_factory=AnswerExpectation)


class Scenario(Strict):
    schema_version: int = SCHEMA_VERSION
    id: str
    title: str
    tags: list[Tag]
    goal: str
    limits: Limits = Field(default_factory=Limits)
    tools: dict[str, ToolMock] = Field(default_factory=dict)
    expect: Expectation = Field(default_factory=Expectation)

    # Set by the loader, not by authors.
    source_dir: Path | None = Field(default=None, exclude=True)

    def content_hash(self) -> str:
        """Stable hash of the scenario and its fixtures, used to tag every score."""
        payload: dict[str, Any] = self.model_dump(mode="json", exclude={"source_dir"})
        blobs = []
        for mock in self.tools.values():
            paths = [mock.fixture] if mock.fixture else list((mock.fixtures or {}).values())
            for p in paths:
                if p and self.source_dir:
                    blobs.append((self.source_dir / p).read_bytes())
        h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode())
        for b in blobs:
            h.update(b)
        return h.hexdigest()[:12]


class GateThresholds(Strict):
    max_pass_rate_drop_pts: float = 5.0
    fail_on_lost_pass_k: bool = True
    fail_on_new_violation: bool = True
    max_cost_increase_pct: float = 20.0


class AgentRef(Strict):
    adapter: Literal["python", "anthropic", "openai", "http"]
    target: str = Field(description="Import path, model id, or URL depending on adapter")
    version: str
    system_prompt: str | None = None


class JudgeRef(Strict):
    kind: Literal["rules", "anthropic"] = "rules"
    model: str | None = None


class Suite(Strict):
    schema_version: int = SCHEMA_VERSION
    name: str
    description: str = ""
    scenarios_dir: str = "scenarios"
    rubrics_dir: str = "rubrics"
    tools_module: str = Field(description="Import path of the module defining tool schemas")
    agent: AgentRef
    judge: JudgeRef = Field(default_factory=JudgeRef)
    gate: GateThresholds = Field(default_factory=GateThresholds)
    clock: date | None = Field(
        default=None,
        description="Date the agent is told it is today. Pinned = frozen suite; unset = live.",
    )

    source_path: Path | None = Field(default=None, exclude=True)

    @property
    def root(self) -> Path:
        assert self.source_path is not None
        return self.source_path.parent


def load_suite(path: str | Path, agent_override: AgentRef | None = None) -> Suite:
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text())
    # Suite-local modules (tool schemas, python agents) import relative to the suite.
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    if agent_override is not None:
        data["agent"] = agent_override.model_dump()
    return Suite.model_validate({**data, "source_path": path})


def load_scenarios(suite: Suite) -> list[Scenario]:
    scen_dir = suite.root / suite.scenarios_dir
    scenarios = []
    for f in sorted(scen_dir.glob("*.yaml")):
        data = yaml.safe_load(f.read_text())
        try:
            scenarios.append(Scenario.model_validate({**data, "source_dir": f.parent}))
        except Exception as exc:  # re-raise with the file name; pydantic errors omit it
            raise ValueError(f"{f.name}: {exc}") from exc
    ids = [s.id for s in scenarios]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"duplicate scenario ids: {sorted(dupes)}")
    return scenarios
