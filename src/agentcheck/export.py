"""Export stored runs as static JSON, so the web report can be hosted anywhere.

The files mirror the API: the same page works behind `agentcheck serve` or on
any static host, with no server and nothing to keep running.
"""

from __future__ import annotations

import json
from pathlib import Path

from .api_data import compare_payload, run_payload, scenario_payload, suites_payload
from .store import SQLiteStore


def _write(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")))


def export_static(store: SQLiteStore, out: Path) -> int:
    files = 0
    _write(out / "suites.json", suites_payload(store))
    files += 1
    for meta in store.list_runs():
        rows = store.get_rows(meta.id)
        _write(out / "runs" / f"{meta.id}.json", run_payload(store, meta.id))
        files += 1
        for sid in sorted({r.scenario_id for r in rows}):
            _write(out / "runs" / meta.id / f"{sid}.json", scenario_payload(store, meta.id, sid))
            files += 1
        cmp = compare_payload(store, meta.id)
        if cmp is not None:
            _write(out / "compare" / f"{meta.id}.json", cmp)
            files += 1
    return files
