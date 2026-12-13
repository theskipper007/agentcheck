import importlib

from fastapi.testclient import TestClient

from agentcheck.runner import run_suite
from agentcheck.spec import AgentRef, load_suite
from agentcheck.store import SQLiteStore


async def test_api_serves_runs_read_only(tmp_path, suite_path, monkeypatch):
    db = tmp_path / "runs.db"
    store = SQLiteStore(db)
    base = load_suite(suite_path)
    for v in ("v2.0", "v2.1"):
        s = load_suite(suite_path, AgentRef(adapter="python", target=base.agent.target, version=v))
        await run_suite(s, store, runs=2, only=["edge"])
    monkeypatch.setenv("AGENTCHECK_DB", str(db))
    monkeypatch.setenv("AGENTCHECK_WEB", str(tmp_path / "noweb"))
    import agentcheck.api as api
    importlib.reload(api)
    c = TestClient(api.app)

    suites = c.get("/api/suites").json()
    assert suites[0]["suite"] == "invoice-checker" and suites[0]["runs"] == 2
    assert suites[0]["history"][0]["agent_version"] == "v2.1"
    head = suites[0]["latest"]["id"]
    detail = c.get(f"/api/runs/{head}").json()
    assert len(detail["scenarios"]) == 4
    sc = c.get(f"/api/runs/{head}/scenarios/e03-po-timeout").json()
    assert len(sc["runs"]) == 2 and sc["runs"][0]["trace"]["steps"]
    cmp = c.get(f"/api/compare?head={head}").json()
    assert cmp["gate"]["diffs"][0]["scenario_id"] == "e03-po-timeout"
    r = c.get("/api/health")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert c.get("/api/runs/nope").status_code == 404
    assert c.post("/api/runs").status_code == 405
