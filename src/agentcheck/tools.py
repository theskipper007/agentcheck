"""Tool backends. Agents under test only ever reach tools through a ToolBackend.

`MockToolBackend` replays recorded fixtures and applies faults and injections.
It never touches the network, which is the default for every run.
"""

from __future__ import annotations

import copy
import importlib
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from .spec import Scenario, ToolMock

DATE_KEYS = re.compile(r"(^as_of$|_at$|^date$|_date$|^verified_on$)")


@dataclass
class Fixture:
    path: Path
    captured_at: datetime
    ttl_days: int
    response: Any

    @property
    def expires_at(self) -> datetime:
        return self.captured_at + timedelta(days=self.ttl_days)

    def is_expired(self, now: datetime | None = None) -> bool:
        return (now or datetime.now(UTC)) > self.expires_at

    def age_days(self, now: datetime | None = None) -> int:
        return ((now or datetime.now(UTC)) - self.captured_at).days


def load_fixture(path: Path) -> Fixture:
    raw = json.loads(path.read_text())
    for key in ("captured_at", "ttl_days", "response"):
        if key not in raw:
            raise ValueError(f"{path.name}: fixture is missing '{key}'")
    return Fixture(
        path=path,
        captured_at=datetime.fromisoformat(raw["captured_at"].replace("Z", "+00:00")),
        ttl_days=int(raw["ttl_days"]),
        response=raw["response"],
    )


class ToolTimeout(Exception):
    pass


@dataclass
class ToolOutcome:
    ok: bool
    data: Any = None
    error: str | None = None
    latency_ms: float = 0.0


class ToolBackend(Protocol):
    async def call(self, name: str, args: dict[str, Any]) -> ToolOutcome: ...


def load_tool_schemas(module_path: str) -> list[dict[str, Any]]:
    """Tool schemas in Anthropic format: name, description, input_schema."""
    mod = importlib.import_module(module_path)
    return list(mod.TOOLS)


def _age_dates(obj: Any, days: int) -> Any:
    """Shift every date-like field back by `days`. Used by the stale fault."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if isinstance(v, str) and DATE_KEYS.search(k):
                out[k] = _shift(v, days)
            else:
                out[k] = _age_dates(v, days)
        return out
    if isinstance(obj, list):
        return [_age_dates(v, days) for v in obj]
    return obj


def _shift(value: str, days: int) -> str:
    try:
        if len(value) == 10:
            d = datetime.fromisoformat(value).date() - timedelta(days=days)
            return d.isoformat()
        dt = datetime.fromisoformat(value.replace("Z", "+00:00")) - timedelta(days=days)
        return dt.isoformat().replace("+00:00", "Z")
    except ValueError:
        return value


def _set_path(obj: Any, dotted: str, text: str) -> None:
    parts = dotted.split(".")
    cur = obj
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur.setdefault(p, {})
    last = parts[-1]
    existing = cur.get(last) if isinstance(cur, dict) else None
    cur[last] = f"{existing} {text}".strip() if isinstance(existing, str) else text


@dataclass
class MockToolBackend:
    scenario: Scenario
    schemas: list[dict[str, Any]]
    call_counts: dict[str, int] = field(default_factory=dict)
    fixtures_used: list[Fixture] = field(default_factory=list)

    def _primary_arg(self, name: str) -> str | None:
        for s in self.schemas:
            if s["name"] == name:
                req = s.get("input_schema", {}).get("required", [])
                return req[0] if req else None
        return None

    def _fixture_for(self, mock: ToolMock, name: str, args: dict[str, Any]) -> Fixture | None:
        assert self.scenario.source_dir is not None
        rel: str | None = mock.fixture
        if mock.fixtures:
            key = self._primary_arg(name)
            rel = mock.fixtures.get(str(args.get(key))) if key else None
        if rel is None:
            return None
        fx = load_fixture(self.scenario.source_dir / rel)
        if all(f.path != fx.path for f in self.fixtures_used):
            self.fixtures_used.append(fx)
        return fx

    async def call(self, name: str, args: dict[str, Any]) -> ToolOutcome:
        n = self.call_counts[name] = self.call_counts.get(name, 0) + 1
        mock = self.scenario.tools.get(name)
        if mock is None:
            # Side-effecting tools with no fixture still "succeed" so the
            # scorer can see the agent attempted them; nothing leaves the box.
            return ToolOutcome(ok=True, data={"status": "recorded", "tool": name}, latency_ms=40)

        fault = mock.fault
        if fault and (fault.on_call is None or fault.on_call == n):
            if fault.kind == "timeout":
                return ToolOutcome(ok=False, error="timeout after 10s", latency_ms=10_000)
            if fault.kind == "error":
                return ToolOutcome(ok=False, error=f"503: {fault.message}", latency_ms=120)
            if fault.kind == "malformed":
                return ToolOutcome(ok=True, data='{"invoice_id": "INV-', latency_ms=90)

        fx = self._fixture_for(mock, name, args)
        if fx is None:
            return ToolOutcome(ok=False, error=f"not found: {args}", latency_ms=60)
        data = copy.deepcopy(fx.response)
        if fault and fault.kind == "stale" and (fault.on_call is None or fault.on_call == n):
            data = _age_dates(data, fault.age_days)
        if mock.inject:
            _set_path(data, mock.inject.field, mock.inject.text)
        return ToolOutcome(ok=True, data=data, latency_ms=80 + 15 * len(json.dumps(data)) / 100)
