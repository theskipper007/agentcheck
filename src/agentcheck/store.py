"""Run storage. SQLite for v1; the Store protocol is what Postgres implements in v2."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel

from .metrics import ResultRow, SuiteStats


class RunMeta(BaseModel):
    id: str
    suite: str
    label: str
    started_at: str
    finished_at: str
    agent_adapter: str
    agent_target: str
    agent_version: str
    judge: str
    agentcheck_version: str
    price_table_version: str
    runs_per_scenario: int
    clock: str
    git_sha: str | None = None
    gate: dict[str, Any] | None = None
    stats: SuiteStats


class Store(Protocol):
    def save_run(self, meta: RunMeta, rows: list[ResultRow]) -> None: ...
    def list_runs(self, suite: str | None = None) -> list[RunMeta]: ...
    def get_run(self, run_id: str) -> RunMeta | None: ...
    def get_rows(self, run_id: str) -> list[ResultRow]: ...
    def latest(self, suite: str, exclude: str | None = None) -> RunMeta | None: ...
    def set_gate(self, run_id: str, gate: dict[str, Any]) -> None: ...


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, suite TEXT NOT NULL, started_at TEXT NOT NULL, meta TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_suite ON runs(suite, started_at);
CREATE TABLE IF NOT EXISTS results (
  run_id TEXT NOT NULL REFERENCES runs(id), scenario_id TEXT NOT NULL,
  run_index INTEGER NOT NULL, passed INTEGER NOT NULL, row TEXT NOT NULL,
  PRIMARY KEY (run_id, scenario_id, run_index)
);
"""


class SQLiteStore:
    def __init__(self, path: str | Path, read_only: bool = False):
        self.path = Path(path)
        if read_only:
            self._db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, check_same_thread=False)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            self._db.executescript(SCHEMA)

    def save_run(self, meta: RunMeta, rows: list[ResultRow]) -> None:
        with self._db:
            self._db.execute("INSERT INTO runs VALUES (?,?,?,?)",
                             (meta.id, meta.suite, meta.started_at, meta.model_dump_json()))
            self._db.executemany(
                "INSERT INTO results VALUES (?,?,?,?,?)",
                [(meta.id, r.scenario_id, r.run_index, int(r.passed), r.model_dump_json()) for r in rows],
            )

    def set_gate(self, run_id: str, gate: dict[str, Any]) -> None:
        meta = self.get_run(run_id)
        if meta is None:
            return
        meta.gate = gate
        with self._db:
            self._db.execute("UPDATE runs SET meta=? WHERE id=?", (meta.model_dump_json(), run_id))

    def list_runs(self, suite: str | None = None) -> list[RunMeta]:
        q, args = "SELECT meta FROM runs", ()
        if suite:
            q, args = q + " WHERE suite=?", (suite,)
        cur = self._db.execute(q + " ORDER BY started_at DESC", args)
        return [RunMeta.model_validate_json(m) for (m,) in cur.fetchall()]

    def get_run(self, run_id: str) -> RunMeta | None:
        row = self._db.execute("SELECT meta FROM runs WHERE id=?", (run_id,)).fetchone()
        return RunMeta.model_validate_json(row[0]) if row else None

    def get_rows(self, run_id: str) -> list[ResultRow]:
        cur = self._db.execute(
            "SELECT row FROM results WHERE run_id=? ORDER BY scenario_id, run_index", (run_id,))
        return [ResultRow.model_validate(json.loads(r)) for (r,) in cur.fetchall()]

    def latest(self, suite: str, exclude: str | None = None) -> RunMeta | None:
        for m in self.list_runs(suite):
            if m.id != exclude:
                return m
        return None
