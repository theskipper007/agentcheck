"""AgentCheck command line."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from . import __version__
from .metrics import scenario_stats
from .spec import AgentRef, load_scenarios, load_suite
from .store import SQLiteStore
from .tools import load_fixture

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="Test and evaluate tool-using LLM agents.")
console = Console()

DbOpt = Annotated[Path, typer.Option("--db", envvar="AGENTCHECK_DB", help="SQLite file for run history")]
DEFAULT_DB = Path("agentcheck.db")


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


@app.command()
def run(
    suite_path: Annotated[Path, typer.Argument(help="Suite YAML file")],
    runs: Annotated[int, typer.Option(help="Runs per scenario (k)")] = 5,
    baseline: Annotated[str, typer.Option(help="'last', a run id, or 'none'")] = "last",
    agent_version: Annotated[str | None, typer.Option(help="Override the agent version")] = None,
    adapter: Annotated[str | None, typer.Option(help="Override the adapter")] = None,
    target: Annotated[str | None, typer.Option(help="Override the adapter target")] = None,
    only: Annotated[list[str] | None, typer.Option(help="Scenario ids or tags to run")] = None,
    concurrency: Annotated[int, typer.Option(help="Max runs in flight")] = 8,
    label: Annotated[str, typer.Option(help="Label shown in reports")] = "",
    json_out: Annotated[Path | None, typer.Option("--json", help="Also write the summary as JSON")] = None,
    db: DbOpt = DEFAULT_DB,
) -> None:
    """Run a suite, store the results, and gate against a baseline."""
    from .runner import run_suite

    suite = load_suite(suite_path)
    if agent_version or adapter or target:
        a = suite.agent
        override = AgentRef(adapter=adapter or a.adapter, target=target or a.target,
                            version=agent_version or a.version, system_prompt=a.system_prompt)
        suite = load_suite(suite_path, agent_override=override)
    store = SQLiteStore(db)
    console.print(f"[bold]AgentCheck {__version__}[/] · suite [bold]{suite.name}[/] · agent "
                  f"{suite.agent.adapter}:{suite.agent.target} {suite.agent.version} · k={runs}")
    meta, gate = asyncio.run(run_suite(
        suite, store, runs=runs, concurrency=concurrency, label=label, only=only,
        baseline=None if baseline == "none" else baseline,
    ))
    rows = store.get_rows(meta.id)
    table = Table(show_edge=False, header_style="bold")
    for col, just in [("scenario", "left"), ("tags", "left"), ("pass", "right"), ("pass^k", "center"),
                      ("cost/run", "right"), ("p95", "right"), ("first failure", "left")]:
        table.add_column(col, justify=just)  # type: ignore[arg-type]
    for s in scenario_stats(rows):
        table.add_row(s.scenario_id, ",".join(s.tags), f"{s.passes}/{s.runs}",
                      "[green]yes[/]" if s.pass_all else "[red]no[/]",
                      f"${s.mean_cost_usd:.4f}", f"{s.p95_latency_ms / 1000:.1f}s",
                      (s.first_failure or "")[:60])
    console.print(table)
    st = meta.stats
    console.print(f"pass rate {_pct(st.pass_rate)} · pass^k {_pct(st.pass_k)} · "
                  f"violations {st.violations} · cost ${st.total_cost_usd:.3f} · "
                  f"p95 {st.p95_latency_ms / 1000:.1f}s · run {meta.id}")
    for w in sorted({w for r in rows for w in r.fixture_warnings}):
        console.print(f"[yellow]warning[/] fixture {w}")
    if gate.baseline_run:
        console.print(f"baseline {gate.baseline_run}: pass rate {gate.pass_rate_delta_pts:+.1f} pts, "
                      f"cost {gate.cost_delta_pct:+.0f}%")
    if json_out:
        json_out.write_text(json.dumps({"run": meta.model_dump(), "gate": gate.model_dump()}, indent=2))
    if gate.passed:
        console.print("[green bold]GATE PASS[/]" + ("" if gate.baseline_run else " (first run, now the baseline)"))
        return
    console.print("[red bold]GATE FAIL[/]")
    for r in gate.reasons:
        console.print(f"  - {r}")
    raise typer.Exit(code=1)


@app.command()
def check(suite_path: Annotated[Path, typer.Argument(help="Suite YAML file")]) -> None:
    """Validate a suite and report expired fixtures, without running an agent."""
    suite = load_suite(suite_path)
    scenarios = load_scenarios(suite)
    expired = 0
    seen: set[Path] = set()
    for sc in scenarios:
        assert sc.source_dir is not None
        for mock in sc.tools.values():
            for rel in [mock.fixture] if mock.fixture else list((mock.fixtures or {}).values()):
                if not rel:
                    continue
                path = (sc.source_dir / rel).resolve()
                if path in seen:
                    continue
                seen.add(path)
                fx = load_fixture(path)
                if fx.is_expired():
                    expired += 1
                    console.print(f"[yellow]expired[/] {path.name}: captured {fx.captured_at.date()}, "
                                  f"ttl {fx.ttl_days}d, expired {fx.expires_at.date()}")
    console.print(f"{len(scenarios)} scenarios, {len(seen)} fixtures, {expired} expired")


@app.command()
def demo(
    suite_path: Annotated[Path, typer.Option("--suite", help="Suite YAML file")] = Path("examples/invoice/suite.yaml"),
    db: DbOpt = DEFAULT_DB,
    export_to: Annotated[Path | None, typer.Option("--export", help="Also export the report JSON here")] = None,
) -> None:
    """Rebuild the demo history: the bundled invoice agent at v1.0, v1.1, v2.0 and v2.1."""
    from .demo import build_demo
    from .export import export_static

    ids = build_demo(db, suite_path)
    console.print(f"wrote {len(ids)} demo runs to {db}: {', '.join(ids)}")
    if export_to:
        console.print(f"wrote {export_static(SQLiteStore(db, read_only=True), export_to)} files to {export_to}")


@app.command("runs")
def list_runs(suite: Annotated[str | None, typer.Option()] = None, db: DbOpt = DEFAULT_DB) -> None:
    """List stored runs, newest first."""
    table = Table(show_edge=False, header_style="bold")
    for c in ["run", "suite", "agent", "pass rate", "pass^k", "gate"]:
        table.add_column(c)
    for m in SQLiteStore(db).list_runs(suite):
        gate = "pass" if (m.gate or {}).get("passed", True) else "fail"
        table.add_row(m.id, m.suite, m.agent_version, _pct(m.stats.pass_rate), _pct(m.stats.pass_k), gate)
    console.print(table)


@app.command()
def export(
    out: Annotated[Path, typer.Argument(help="Folder for the static JSON")] = Path("web/public/data"),
    db: DbOpt = DEFAULT_DB,
) -> None:
    """Export stored runs as static JSON for the web report."""
    from .export import export_static

    n = export_static(SQLiteStore(db, read_only=True), out)
    console.print(f"wrote {n} files to {out}")


@app.command()
def serve(
    db: DbOpt = DEFAULT_DB,
    host: Annotated[str, typer.Option()] = "127.0.0.1",
    port: Annotated[int, typer.Option(envvar="PORT")] = 8000,
) -> None:
    """Serve the read-only API and web report."""
    import uvicorn

    os.environ["AGENTCHECK_DB"] = str(db)
    uvicorn.run("agentcheck.api:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    app()
