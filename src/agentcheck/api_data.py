"""Payload builders shared by the HTTP API and the static export."""

from __future__ import annotations

from typing import Any

from .gate import compare
from .metrics import scenario_stats
from .spec import GateThresholds
from .store import SQLiteStore


def suites_payload(store: SQLiteStore) -> list[dict[str, Any]]:
    by_suite: dict[str, list] = {}
    for m in store.list_runs():
        by_suite.setdefault(m.suite, []).append(m)
    return [{
        "suite": name, "runs": len(runs), "latest": runs[0].model_dump(),
        "history": [{"id": r.id, "label": r.label, "agent_version": r.agent_version,
                     "started_at": r.started_at, "stats": r.stats.model_dump(),
                     "gate_passed": (r.gate or {}).get("passed", True),
                     "baseline_run": (r.gate or {}).get("baseline_run")} for r in runs],
    } for name, runs in by_suite.items()]


def run_payload(store: SQLiteStore, run_id: str) -> dict[str, Any] | None:
    meta = store.get_run(run_id)
    if meta is None:
        return None
    rows = store.get_rows(run_id)
    return {"run": meta.model_dump(), "scenarios": [s.model_dump() for s in scenario_stats(rows)]}


def scenario_payload(store: SQLiteStore, run_id: str, scenario_id: str) -> dict[str, Any] | None:
    rows = [r for r in store.get_rows(run_id) if r.scenario_id == scenario_id]
    if not rows:
        return None
    return {"stats": scenario_stats(rows)[0].model_dump(), "runs": [r.model_dump() for r in rows]}


def compare_payload(store: SQLiteStore, head: str, base: str | None = None) -> dict[str, Any] | None:
    head_meta = store.get_run(head)
    if head_meta is None:
        return None
    base_id = base or (head_meta.gate or {}).get("baseline_run")
    base_meta = store.get_run(base_id) if base_id else None
    if base_meta is None:
        return None
    gate = compare(head_meta.stats, scenario_stats(store.get_rows(head)), base_meta.stats,
                   scenario_stats(store.get_rows(base_meta.id)), GateThresholds(), base_meta.id)
    return {"head": head_meta.model_dump(), "base": base_meta.model_dump(), "gate": gate.model_dump()}
