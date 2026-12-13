"""Read-only HTTP API and static web report.

The hosted site only serves stored results: it cannot start runs, accept keys
or write to the database, so a public link has no cost or abuse path.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api_data import compare_payload, run_payload, scenario_payload, suites_payload
from .store import SQLiteStore

DB_PATH = Path(os.environ.get("AGENTCHECK_DB", "agentcheck.db"))
WEB_DIR = Path(os.environ.get("AGENTCHECK_WEB", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="AgentCheck", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=1024)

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
    return suites_payload(_store())


@app.get("/api/runs")
def runs(suite: str | None = None) -> list[dict[str, Any]]:
    return [m.model_dump() for m in _store().list_runs(suite)]


@app.get("/api/runs/{run_id}")
def run(run_id: str) -> dict[str, Any]:
    data = run_payload(_store(), run_id)
    if data is None:
        raise HTTPException(404, "run not found")
    return data


@app.get("/api/runs/{run_id}/scenarios/{scenario_id}")
def scenario(run_id: str, scenario_id: str) -> dict[str, Any]:
    data = scenario_payload(_store(), run_id, scenario_id)
    if data is None:
        raise HTTPException(404, "scenario not found in run")
    return data


@app.get("/api/compare")
def compare_runs(head: str, base: str | None = None) -> dict[str, Any]:
    data = compare_payload(_store(), head, base)
    if data is None:
        raise HTTPException(404, "run or baseline not found")
    return data


@app.exception_handler(404)
async def not_found(request: Request, exc: Exception) -> Any:
    # Unknown non-API paths fall back to the single-page app.
    if not request.url.path.startswith("/api/") and (WEB_DIR / "index.html").exists():
        return FileResponse(WEB_DIR / "index.html")
    detail = getattr(exc, "detail", "not found")
    return JSONResponse({"detail": detail}, status_code=404)


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
