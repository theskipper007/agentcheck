"""The demo history: four versions of the bundled invoice agent, each gated
against the one before. Deterministic and offline, so any host can rebuild it
on start instead of shipping a database."""

from __future__ import annotations

import asyncio
from pathlib import Path

from .spec import AgentRef, load_suite
from .store import SQLiteStore

DEMO_VERSIONS = ("v1.0", "v1.1", "v2.0", "v2.1")
DEFAULT_SUITE = Path(__file__).resolve().parents[2] / "examples" / "invoice" / "suite.yaml"


def build_demo(db: Path, suite_path: Path = DEFAULT_SUITE, runs: int = 5) -> list[str]:
    """Write the demo runs to a fresh database and return their run ids.

    Run ids are fixed (`demo-v2.1`), so links into the report stay valid every
    time the demo is rebuilt."""
    from .runner import run_suite

    db.unlink(missing_ok=True)
    db.parent.mkdir(parents=True, exist_ok=True)
    store = SQLiteStore(db)
    base = load_suite(suite_path)
    ids = []
    for version in DEMO_VERSIONS:
        a = base.agent
        suite = load_suite(suite_path, agent_override=AgentRef(
            adapter=a.adapter, target=a.target, version=version, system_prompt=a.system_prompt))
        meta, _ = asyncio.run(run_suite(suite, store, runs=runs, run_id=f"demo-{version}"))
        ids.append(meta.id)
    return ids
