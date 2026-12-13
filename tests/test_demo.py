from pathlib import Path

from agentcheck.demo import DEMO_VERSIONS, build_demo
from agentcheck.store import SQLiteStore


def test_demo_has_stable_ids_and_the_expected_gates(tmp_path: Path) -> None:
    db = tmp_path / "demo.db"
    ids = build_demo(db, runs=2)
    assert ids == [f"demo-{v}" for v in DEMO_VERSIONS]
    assert build_demo(db, runs=2) == ids  # rebuilding keeps the same links
    runs = {m.id: m for m in SQLiteStore(db, read_only=True).list_runs()}
    assert set(runs) == set(ids)
