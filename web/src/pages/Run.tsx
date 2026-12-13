import { useMemo } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useRun } from "../lib/data";
import { pct, pts, usd, when } from "../lib/format";
import type { ScenarioStats } from "../lib/types";
import { Badge, Crumbs, EmptyState, ErrorState, Kpi, Panel, Skeleton, StatusIcon, TagChip } from "../components/ui";
import { SortTable } from "../components/SortTable";

const TAGS = ["happy", "edge", "injection", "stale"] as const;

function TagFilter({ counts, value, onChange }: { counts: Record<string, number>; value: string; onChange: (v: string) => void }) {
  const opts = ["all", ...TAGS.filter((t) => counts[t])];
  return (
    <div role="radiogroup" aria-label="Filter scenarios by tag" className="flex flex-wrap gap-2">
      {opts.map((t) => {
        const on = value === t;
        return (
          <button
            key={t}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(t)}
            className={`inline-flex h-11 items-center gap-2 rounded-md border px-3 text-sm sm:h-9 ${
              on ? "border-ink bg-ink text-panel" : "border-line bg-panel text-ink-2 hover:border-line-strong hover:text-ink"
            }`}
          >
            <span className={t === "all" ? "" : "font-mono"}>{t === "all" ? "All" : t}</span>
            <span className={`num text-xs ${on ? "opacity-80" : "text-ink-3"}`}>{t === "all" ? counts.all : counts[t]}</span>
          </button>
        );
      })}
    </div>
  );
}

export function RunPage() {
  const { runId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const tag = params.get("tag") ?? "all";
  const load = useRun(runId);

  const rows = useMemo(() => (load.state === "ready" ? load.data.scenarios : []), [load]);
  const counts = useMemo(() => {
    const c: Record<string, number> = { all: rows.length };
    rows.forEach((r) => r.tags.forEach((t) => (c[t] = (c[t] ?? 0) + 1)));
    return c;
  }, [rows]);

  if (load.state === "loading")
    return (
      <Panel>
        <Skeleton rows={10} />
      </Panel>
    );
  if (load.state === "error") return <ErrorState message={load.message} what="run" />;

  const { run } = load.data;
  const st = run.stats;
  const shown = tag === "all" ? rows : rows.filter((r) => r.tags.includes(tag as (typeof TAGS)[number]));
  const failing = rows.filter((r) => !r.pass_all).length;
  const gate = run.gate;

  return (
    <div className="space-y-6">
      <Crumbs items={[{ to: "/demo", label: "Overview" }, { label: `${run.suite} · ${run.agent_version}` }]} />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">
            {run.suite} <span className="font-mono text-lg font-normal text-ink-2">{run.agent_version}</span>
          </h1>
          <p className="mt-1 text-sm text-ink-2">
            {when(run.started_at)} · {st.scenarios} scenarios × {run.runs_per_scenario} runs · judge {run.judge} · agent clock{" "}
            {run.clock}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge status={gate?.passed === false ? "fail" : "pass"}>{gate?.passed === false ? "Gate failed" : "Gate passed"}</Badge>
          {gate?.baseline_run && (
            <Link
              to={`/demo/runs/${run.id}/compare`}
              className="inline-flex h-11 items-center rounded-md border border-line bg-panel px-3 text-sm font-medium hover:border-line-strong sm:h-9"
            >
              Compare with baseline
            </Link>
          )}
        </div>
      </div>

      {gate && !gate.passed && (
        <div role="alert" className="rounded-lg border border-fail/30 bg-fail-soft px-4 py-3 sm:px-6">
          <p className="flex items-center gap-2 font-medium text-fail">
            <StatusIcon status="fail" /> This run regressed against its baseline
          </p>
          <ul className="mt-1 list-disc pl-9 text-sm text-ink-2">
            {gate.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      <Panel as="div" className="px-4 py-4 sm:px-6">
        <dl className="grid grid-cols-2 gap-x-8 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
          <Kpi label="Pass rate" value={pct(st.pass_rate)} sub={gate?.baseline_run ? `${pts(gate.pass_rate_delta_pts)} vs baseline` : "first run"} />
          <Kpi label="pass^k" value={pct(st.pass_k, 0)} sub={failing === 1 ? "1 scenario inconsistent" : `${failing} scenarios inconsistent`} />
          <Kpi label="Policy violations" value={String(st.violations)} status={st.violations ? "fail" : undefined} sub="forbidden tool calls" />
          <Kpi label="Tool-call recall" value={pct(st.recall, 0)} sub="required calls made" />
          <Kpi label="Cost per run" value={usd(st.mean_cost_usd, 3)} unit="USD" />
          <Kpi label="Latency p95" value={(st.p95_latency_ms / 1000).toFixed(1)} unit="s" />
        </dl>
      </Panel>

      <Panel label="Scenarios">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-6">
          <h2 className="text-md font-semibold">Scenarios</h2>
          <TagFilter counts={counts} value={tag} onChange={(v) => setParams(v === "all" ? {} : { tag: v }, { replace: true })} />
        </div>
        <SortTable<ScenarioStats>
          caption={`Scenarios in run ${run.id}, ${tag === "all" ? "all tags" : `tag ${tag}`}`}
          rows={shown}
          rowKey={(r) => r.scenario_id}
          rowHref={(r) => `/demo/runs/${run.id}/s/${r.scenario_id}`}
          initialSort={{ key: "pass", dir: "asc" }}
          empty={<EmptyState title="No scenarios with this tag" body="Pick another tag, or All." />}
          columns={[
            {
              key: "scenario",
              header: "Scenario",
              sort: (r) => r.scenario_id,
              render: (r) => (
                <div className="min-w-0">
                  <Link to={`/demo/runs/${run.id}/s/${r.scenario_id}`} className="tap font-medium hover:underline underline-offset-4">
                    {r.title}
                  </Link>
                  <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-ink-3">
                    <span className="font-mono">{r.scenario_id}</span>
                    {r.tags.map((t) => (
                      <TagChip key={t} tag={t} />
                    ))}
                  </div>
                  {r.first_failure && <p className="mt-1.5 max-w-xl text-sm text-fail">{r.first_failure}</p>}
                  {r.fixture_warnings.length > 0 && (
                    <p className="mt-1.5 flex items-start gap-1.5 text-sm text-warn">
                      <StatusIcon status="warn" /> <span className="[text-wrap:pretty]">Stale fixture: {r.fixture_warnings[0]}</span>
                    </p>
                  )}
                </div>
              ),
            },
            {
              key: "pass",
              header: "Passed",
              align: "right",
              sort: (r) => r.pass_rate,
              render: (r) => (
                <span className={`num font-medium ${r.passes < r.runs ? "text-fail" : ""}`}>
                  {r.passes}/{r.runs}
                </span>
              ),
            },
            {
              key: "passk",
              header: "pass^k",
              align: "right",
              sort: (r) => Number(r.pass_all),
              render: (r) => <Badge status={r.pass_all ? "pass" : r.pass_any ? "warn" : "fail"}>{r.pass_all ? "Yes" : r.pass_any ? "Flaky" : "No"}</Badge>,
              hideBelow: "sm",
            },
            { key: "cost", header: "Cost per run", unit: "USD", align: "right", sort: (r) => r.mean_cost_usd, render: (r) => <span className="num">{usd(r.mean_cost_usd, 4)}</span>, hideBelow: "md" },
            { key: "p95", header: "p95", unit: "s", align: "right", sort: (r) => r.p95_latency_ms, render: (r) => <span className="num">{(r.p95_latency_ms / 1000).toFixed(1)}</span>, hideBelow: "md" },
            { key: "viol", header: "Violations", align: "right", sort: (r) => r.violations, render: (r) => <span className={`num ${r.violations ? "font-medium text-fail" : "text-ink-3"}`}>{r.violations}</span>, hideBelow: "lg" },
          ]}
        />
      </Panel>
    </div>
  );
}
