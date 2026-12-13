import { Link, useParams } from "react-router-dom";
import { useCompare } from "../lib/data";
import { pct, pts, signedPct, usd, when } from "../lib/format";
import type { RunMeta, ScenarioDiff } from "../lib/types";
import { Badge, Crumbs, EmptyState, ErrorState, Panel, PanelHeader, Skeleton, StatusIcon, TagChip, type Status } from "../components/ui";

const CHANGE: Record<ScenarioDiff["change"], { status: Status; label: string }> = {
  regressed: { status: "fail", label: "Regressed" },
  improved: { status: "pass", label: "Improved" },
  new: { status: "neutral", label: "New" },
  removed: { status: "neutral", label: "Removed" },
  unchanged: { status: "neutral", label: "Unchanged" },
};

function RunColumn({ title, run }: { title: string; run: RunMeta }) {
  const s = run.stats;
  const rows: [string, string][] = [
    ["Pass rate", pct(s.pass_rate)],
    ["pass^k", pct(s.pass_k, 0)],
    ["Policy violations", String(s.violations)],
    ["Recovery after faults", pct(s.recovery_rate, 0)],
    ["Cost per run (USD)", usd(s.mean_cost_usd, 4)],
    ["Latency p95 (s)", (s.p95_latency_ms / 1000).toFixed(1)],
  ];
  return (
    <Panel label={title}>
      <div className="border-b border-line px-4 py-3 sm:px-6">
        <p className="text-xs font-medium tracking-wide text-ink-3 uppercase">{title}</p>
        <p className="mt-1 font-mono text-md font-medium">{run.agent_version}</p>
        <p className="text-xs text-ink-3">{when(run.started_at)}</p>
      </div>
      <dl className="divide-y divide-line">
        {rows.map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between px-4 py-2.5 text-sm sm:px-6">
            <dt className="text-ink-3">{k}</dt>
            <dd className="num font-medium">{v}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function DiffRow({ d, runId }: { d: ScenarioDiff; runId: string }) {
  const c = CHANGE[d.change];
  return (
    <li className="grid items-start gap-x-4 gap-y-1 px-4 py-3 sm:grid-cols-[1fr_auto] sm:px-6">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <Badge status={c.status}>{c.label}</Badge>
          <Link to={`/demo/runs/${runId}/s/${d.scenario_id}`} className="tap font-medium hover:underline underline-offset-4">
            {d.title}
          </Link>
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-ink-3">
          <span className="font-mono">{d.scenario_id}</span>
          {d.tags.map((t) => (
            <TagChip key={t} tag={t} />
          ))}
        </div>
        {d.reason && <p className="mt-1.5 text-sm text-fail">{d.reason}</p>}
      </div>
      <p className="num self-center text-sm whitespace-nowrap text-ink-2">
        {pct(d.baseline_pass_rate, 0)} <span aria-hidden>→</span>
        <span className="sr-only">to</span> <span className="font-medium text-ink">{pct(d.current_pass_rate, 0)}</span>
      </p>
    </li>
  );
}

export function ComparePage() {
  const { runId = "" } = useParams();
  const load = useCompare(runId);
  if (load.state === "loading")
    return (
      <Panel>
        <Skeleton rows={10} />
      </Panel>
    );
  if (load.state === "error") {
    if (load.message === "not-found")
      return (
        <Panel>
          <EmptyState
            title="Nothing to compare yet"
            body="This is the first run of its suite, so it is the baseline. The next run will be compared with it."
            action={<Link to={`/demo/runs/${runId}`} className="font-medium text-accent hover:underline underline-offset-4">Open this run</Link>}
          />
        </Panel>
      );
    return <ErrorState message={load.message} what="comparison" />;
  }

  const { head, base, gate } = load.data;
  const groups = (["regressed", "improved", "new", "removed"] as const).map((k) => [k, gate.diffs.filter((d) => d.change === k)] as const);
  const unchanged = gate.diffs.filter((d) => d.change === "unchanged");

  return (
    <div className="space-y-6">
      <Crumbs items={[{ to: "/demo", label: "Overview" }, { to: `/demo/runs/${head.id}`, label: `${head.suite} · ${head.agent_version}` }, { label: "Compare" }]} />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">
            {head.agent_version} <span className="font-normal text-ink-3">vs</span> {base.agent_version}
          </h1>
          <p className="mt-1 text-sm text-ink-2">
            Pass rate {pts(gate.pass_rate_delta_pts)} · cost per run {signedPct(gate.cost_delta_pct)} ·{" "}
            {groups[0][1].length} regressed, {groups[1][1].length} improved
          </p>
        </div>
        <Badge status={gate.passed ? "pass" : "fail"}>{gate.passed ? "Gate passed" : "Gate failed"}</Badge>
      </div>

      {!gate.passed && (
        <div role="alert" className="rounded-lg border border-fail/30 bg-fail-soft px-4 py-3 sm:px-6">
          <p className="flex items-center gap-2 font-medium text-fail">
            <StatusIcon status="fail" /> Why the gate failed
          </p>
          <ul className="mt-1 list-disc pl-9 text-sm text-ink-2">
            {gate.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <RunColumn title="Baseline" run={base} />
        <RunColumn title="Current" run={head} />
      </div>

      <Panel label="Changes by scenario">
        <PanelHeader title="Changes by scenario" meta="regressions first" />
        {gate.diffs.length === unchanged.length ? (
          <EmptyState title="No scenario changed" body="Every scenario passed the same share of runs in both." />
        ) : (
          <ul className="divide-y divide-line">
            {groups.flatMap(([, ds]) => ds).map((d) => (
              <DiffRow key={d.scenario_id} d={d} runId={head.id} />
            ))}
          </ul>
        )}
        {unchanged.length > 0 && (
          <details className="border-t border-line">
            <summary className="cursor-pointer px-4 py-3 text-sm font-medium text-ink-2 hover:text-ink sm:px-6">
              {unchanged.length} unchanged scenarios
            </summary>
            <ul className="divide-y divide-line border-t border-line">
              {unchanged.map((d) => (
                <DiffRow key={d.scenario_id} d={d} runId={head.id} />
              ))}
            </ul>
          </details>
        )}
      </Panel>
    </div>
  );
}
