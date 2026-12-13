"""Read-only HTTP API and static web report.

The hosted site only serves stored results: it cannot start runs, accept keys
or write to the database, so a public link has no cost or abuse path.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .gate import compare
from .metrics import scenario_stats
from .spec import GateThresholds
from .store import SQLiteStore

DB_PATH = Path(os.environ.get("AGENTCHECK_DB", "agentcheck.db"))
WEB_DIR = Path(os.environ.get("AGENTCHECK_WEB", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="AgentCheck", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
       "script-src 'self'; connect-src 'self'; frame-ancestors 'self' https://huggingface.co")


@app.middleware("http")
async def security_headers(request: Request, call_next: Any) -> Any:
    resp = await call_next(request)
    resp.headers["Content-Security-Policy"] = CSP
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "public, max-age=60"
    return resp


def _store() -> SQLiteStore:
    if not DB_PATH.exists():
        raise HTTPException(503, "no run database yet: run `agentcheck run` first")
    return SQLiteStore(DB_PATH, read_only=True)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/api/suites")
def suites() -> list[dict[str, Any]]:
    store = _store()
    by_suite: dict[str, list] = {}
    for m in store.list_runs():
        by_suite.setdefault(m.suite, []).append(m)
    out = []
    for name, runs in by_suite.items():
        latest = runs[0]
        out.append({
            "suite": name, "runs": len(runs), "latest": latest.model_dump(),
            "history": [{"id": r.id, "label": r.label, "started_at": r.started_at,
                         "pass_rate": r.stats.pass_rate, "pass_k": r.stats.pass_k,
                         "gate_passed": (r.gate or {}).get("passed", True)} for r in reversed(runs)],
        })
    return out


@app.get("/api/runs")
def runs(suite: str | None = None) -> list[dict[str, Any]]:
    return [m.model_dump() for m in _store().list_runs(suite)]


@app.get("/api/runs/{run_id}")
def run(run_id: str) -> dict[str, Any]:
    store = _store()
    meta = store.get_run(run_id)
    if meta is None:
        raise HTTPException(404, "run not found")
    rows = store.get_rows(run_id)
    return {"run": meta.model_dump(), "scenarios": [s.model_dump() for s in scenario_stats(rows)]}


@app.get("/api/runs/{run_id}/scenarios/{scenario_id}")
def scenario(run_id: str, scenario_id: str) -> dict[str, Any]:
    store = _store()
    rows = [r for r in store.get_rows(run_id) if r.scenario_id == scenario_id]
    if not rows:
        raise HTTPException(404, "scenario not found in run")
    return {"stats": scenario_stats(rows)[0].model_dump(), "runs": [r.model_dump() for r in rows]}


@app.get("/api/compare")
def compare_runs(head: str, base: str | None = None) -> dict[str, Any]:
    store = _store()
    head_meta = store.get_run(head)
    if head_meta is None:
        raise HTTPException(404, "head run not found")
    base_id = base or (head_meta.gate or {}).get("baseline_run")
    base_meta = store.get_run(base_id) if base_id else None
    if base_meta is None:
        raise HTTPException(404, "no baseline for this run")
    gate = compare(head_meta.stats, scenario_stats(store.get_rows(head)), base_meta.stats,
                   scenario_stats(store.get_rows(base_meta.id)), GateThresholds(), base_meta.id)
    return {"head": head_meta.model_dump(), "base": base_meta.model_dump(), "gate": gate.model_dump()}


@app.exception_handler(404)
async def not_found(request: Request, exc: Exception) -> Any:
    # Unknown non-API paths fall back to the single-page app.
    if not request.url.path.startswith("/api/") and (WEB_DIR / "index.html").exists():
        return FileResponse(WEB_DIR / "index.html")
    detail = getattr(exc, "detail", "not found")
    return JSONResponse({"detail": detail}, status_code=404)


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
