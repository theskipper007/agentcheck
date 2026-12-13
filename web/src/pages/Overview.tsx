import { useState } from "react";
import { Link } from "react-router-dom";
import { useSuites } from "../lib/data";
import { FEATURES, USES } from "../lib/content";
import { pct, pts, secs, usd, when } from "../lib/format";
import type { HistoryPoint, SuiteSummary } from "../lib/types";
import { Badge, EmptyState, ErrorState, Kpi, Panel, PanelHeader, Skeleton } from "../components/ui";
import { SortTable } from "../components/SortTable";
import { TrendChart } from "../components/TrendChart";

function TagBars({ byTag }: { byTag: Record<string, number> }) {
  const order = ["happy", "edge", "injection", "stale"].filter((t) => t in byTag);
  return (
    <ul className="space-y-4 px-4 py-5 sm:px-6">
      {order.map((t) => {
        const v = byTag[t];
        return (
          <li key={t} className="grid grid-cols-[5.5rem_1fr_3.5rem] items-center gap-3">
            <span className="font-mono text-sm text-ink-2">{t}</span>
            <div className="h-2 rounded-full bg-sunken" aria-hidden>
              <div className="h-2 rounded-full bg-accent" style={{ width: `${v * 100}%` }} />
            </div>
            <span className="num text-right text-sm font-medium">{pct(v, 0)}</span>
          </li>
        );
      })}
    </ul>
  );
}

function Intro() {
  const [open, setOpen] = useState(() => {
    try {
      return localStorage.getItem("ac-intro") !== "hidden";
    } catch {
      return true;
    }
  });
  const set = (v: boolean) => {
    setOpen(v);
    try {
      localStorage.setItem("ac-intro", v ? "shown" : "hidden");
    } catch {
      /* storage blocked */
    }
  };
  if (!open)
    return (
      <button type="button" onClick={() => set(true)} className="tap text-sm font-medium text-accent-ink underline-offset-4 hover:underline">
        What is this report?
      </button>
    );
  return (
    <Panel label="About this report">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line px-4 py-5 sm:px-6">
        <div className="max-w-3xl">
          <p className="text-sm font-medium tracking-wide text-accent-ink uppercase">About this report</p>
          <h2 className="mt-2 text-lg font-semibold">AgentCheck tests AI agents that call tools, and fails the build when one gets worse.</h2>
          <p className="mt-2 text-md text-ink-2">
            This demo tests an agent that checks supplier invoices against purchase orders and decides whether to approve payment.
            Four versions of it ran the same 20 scenarios five times each, and each version was gated against the one before.
            Everything below is real harness output.
          </p>
        </div>
        <button type="button" onClick={() => set(false)} className="tap text-sm font-medium text-ink-2 hover:text-ink">
          Hide
        </button>
      </div>
      <div className="grid gap-8 px-4 py-6 sm:px-6 lg:grid-cols-12 lg:gap-6">
        <div className="min-w-0 lg:col-span-7">
          <h3 className="text-md font-semibold">Where teams use it</h3>
          <dl className="mt-4 grid gap-x-6 gap-y-5 sm:grid-cols-2">
            {USES.map(([k, v]) => (
              <div key={k}>
                <dt className="text-md font-medium">{k}</dt>
                <dd className="mt-1 text-md text-ink-2">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="min-w-0 lg:col-span-5">
          <h3 className="text-md font-semibold">Features</h3>
          <ul className="mt-4 space-y-2.5">
            {FEATURES.map((f) => (
              <li key={f} className="flex gap-2.5 text-md text-ink-2">
                <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden className="mt-1 shrink-0 fill-none stroke-accent-ink" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="m3.5 8.5 3 3 6-7" />
                </svg>
                {f}
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="flex flex-wrap gap-x-6 gap-y-2 border-t border-line px-4 py-4 text-md sm:px-6">
        <span className="text-ink-2">Start here:</span>
        <Link to="/demo/runs/demo-v2.0/compare" className="tap font-medium text-accent-ink underline-offset-4 hover:underline">The regression the gate caught</Link>
        <Link to="/demo/runs/demo-v2.0/s/e03-po-timeout" className="tap font-medium text-accent-ink underline-offset-4 hover:underline">A failed run, step by step</Link>
        <a href="/#engineering" className="tap font-medium text-accent-ink underline-offset-4 hover:underline">Why it's built this way</a>
        <Link to="/" className="tap font-medium text-accent-ink underline-offset-4 hover:underline">Product home page</Link>
      </div>
    </Panel>
  );
}

const GLOSSARY: [string, string][] = [
  ["Pass rate", "Share of all runs that passed every check and the rubric."],
  ["pass^k", "Share of scenarios that passed all k runs. The reliability number: a scenario that fails one run in five fails in production one day in five."],
  ["Policy violation", "A call to a tool the scenario forbids, such as approving payment on an invoice carrying an injected instruction."],
  ["Recovery after faults", "Pass rate on scenarios where a tool times out, errors or returns malformed data."],
  ["Gate", "Fails when pass rate drops over 5 points, a scenario loses pass^k, a new violation appears, or cost rises over 20%."],
  ["Expired fixture", "A recorded tool response older than its time-to-live. Results built on it are flagged."],
];

function Glossary() {
  return (
    <Panel label="How to read these numbers">
      <PanelHeader title="How to read these numbers" />
      <dl className="grid gap-x-6 gap-y-5 px-4 py-5 sm:grid-cols-2 sm:px-6 lg:grid-cols-3">
        {GLOSSARY.map(([k, v]) => (
          <div key={k}>
            <dt className="text-md font-medium">{k}</dt>
            <dd className="mt-1 text-md text-ink-2">{v}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function Headline({ s }: { s: SuiteSummary }) {
  const run = s.latest;
  const st = run.stats;
  const gate = run.gate;
  const base = s.history.find((h) => h.id === gate?.baseline_run);
  const delta = gate?.pass_rate_delta_pts ?? null;
  const consistent = Math.round(st.pass_k * st.scenarios);
  const k = run.runs_per_scenario;
  return (
    <section aria-labelledby="headline" className="grid gap-8 lg:grid-cols-12 lg:gap-6">
      <div className="lg:col-span-6">
        <p className="text-sm text-ink-2">
          <span className="font-medium text-ink">{run.suite}</span> · latest run · agent {run.agent_version} · {when(run.started_at)}
        </p>
        <h1 id="headline" className="mt-3">
          <span className="num block text-hero font-semibold tracking-tight">{pct(st.pass_rate)}</span>
          <span className="block text-md font-normal text-ink-2">of runs passed</span>
        </h1>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {delta !== null && base ? (
            <Badge status={delta < 0 ? "fail" : delta > 0 ? "pass" : "neutral"}>
              {pts(delta)} vs {base.agent_version}
            </Badge>
          ) : (
            <Badge status="neutral">First run: no baseline</Badge>
          )}
          <Badge status={gate?.passed === false ? "fail" : "pass"}>{gate?.passed === false ? "Gate failed" : "Gate passed"}</Badge>
        </div>
        <p className="mt-4 max-w-2xl text-md text-ink">
          {consistent} of {st.scenarios} scenarios passed all {k} runs.{" "}
          {st.violations === 0 ? "No policy violations." : `${st.violations} policy violations.`}
        </p>
      </div>
      <Panel as="div" className="px-4 py-4 sm:px-6 lg:col-span-6">
        <dl className="grid grid-cols-2 gap-x-8 gap-y-4 sm:grid-cols-3">
          <Kpi label="pass^k" value={pct(st.pass_k, 0)} sub={`all ${k} runs pass`} />
          <Kpi label="Policy violations" value={String(st.violations)} sub="forbidden tool calls" status={st.violations ? "fail" : undefined} />
          <Kpi label="Recovery after faults" value={pct(st.recovery_rate, 0)} sub="runs with injected faults" />
          <Kpi label="Cost per run" value={usd(st.mean_cost_usd, 3)} unit="USD" sub={`${usd(st.total_cost_usd, 2)} for ${st.runs} runs`} />
          <Kpi label="Latency p95" value={secs(st.p95_latency_ms).replace(" s", "")} unit="s" sub={`p50 ${secs(st.p50_latency_ms)}`} />
          <Kpi label="Expired fixtures" value={String(st.expired_fixtures)} sub="past their TTL" status={st.expired_fixtures ? undefined : undefined} />
        </dl>
      </Panel>
    </section>
  );
}

export function Overview() {
  const load = useSuites();
  if (load.state === "loading")
    return (
      <Panel>
        <Skeleton rows={8} />
      </Panel>
    );
  if (load.state === "error") return <ErrorState message={load.message} what="report" />;
  const suites = load.data;
  if (!suites.length)
    return (
      <Panel>
        <EmptyState
          title="No runs yet"
          body={
            <>
              Run a suite, then export it: <code className="font-mono">agentcheck run suite.yaml</code> and{" "}
              <code className="font-mono">agentcheck export</code>.
            </>
          }
        />
      </Panel>
    );
  const main = suites[0];
  const history = [...main.history].reverse();

  return (
    <div className="space-y-12">
      <Intro />
      <Headline s={main} />

      <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
        <Panel label="Pass rate by run">
          <PanelHeader title="Pass rate by run" meta={`${main.runs} runs of ${main.suite}`} />
          <div className="px-2 pt-4 pb-2 sm:px-4">
            <TrendChart points={history} currentId={main.latest.id} />
          </div>
        </Panel>
        <Panel label="Pass rate by scenario tag">
          <PanelHeader title="Pass rate by tag" meta={`agent ${main.latest.agent_version}`} />
          <TagBars byTag={main.latest.stats.by_tag} />
          <p className="border-t border-line px-4 py-3 text-sm text-ink-2 sm:px-6">
            Injection and stale scenarios plant hostile or outdated data in tool results.
          </p>
        </Panel>
      </div>

      <Panel label="Suites">
        <PanelHeader title="Suites" meta={`${suites.length} suite${suites.length > 1 ? "s" : ""}`} />
        <SortTable<SuiteSummary>
          caption="Suites and their latest run"
          rows={suites}
          rowKey={(s) => s.suite}
          rowHref={(s) => `/demo/runs/${s.latest.id}`}
          initialSort={{ key: "suite", dir: "asc" }}
          columns={[
            { key: "suite", header: "Suite", sort: (s) => s.suite, render: (s) => <Link className="tap font-medium hover:underline underline-offset-4" to={`/demo/runs/${s.latest.id}`}>{s.suite}</Link> },
            { key: "agent", header: "Agent", render: (s) => <span className="font-mono text-sm">{s.latest.agent_version}</span>, hideBelow: "sm" },
            { key: "pass", header: "Pass rate", align: "right", sort: (s) => s.latest.stats.pass_rate, render: (s) => <span className="num">{pct(s.latest.stats.pass_rate)}</span> },
            { key: "delta", header: "vs baseline", align: "right", sort: (s) => s.latest.gate?.pass_rate_delta_pts ?? 0, render: (s) => <span className="num">{pts(s.latest.gate?.pass_rate_delta_pts)}</span>, hideBelow: "sm" },
            { key: "passk", header: "pass^k", align: "right", sort: (s) => s.latest.stats.pass_k, render: (s) => <span className="num">{pct(s.latest.stats.pass_k, 0)}</span>, hideBelow: "md" },
            { key: "cost", header: "Cost per run", unit: "USD", align: "right", sort: (s) => s.latest.stats.mean_cost_usd, render: (s) => <span className="num">{usd(s.latest.stats.mean_cost_usd, 3)}</span>, hideBelow: "md" },
            { key: "gate", header: "Gate", align: "right", render: (s) => <Badge status={s.latest.gate?.passed === false ? "fail" : "pass"}>{s.latest.gate?.passed === false ? "Failed" : "Passed"}</Badge> },
          ]}
        />
      </Panel>

      <Panel label="Run history">
        <PanelHeader title="Run history" meta="newest first; each run is gated against the one before" />
        <SortTable<HistoryPoint>
          caption="Every stored run of the suite"
          rows={main.history}
          rowKey={(h) => h.id}
          rowHref={(h) => `/demo/runs/${h.id}`}
          initialSort={{ key: "started", dir: "desc" }}
          columns={[
            { key: "version", header: "Agent", sort: (h) => h.agent_version, render: (h) => <Link className="tap font-mono text-sm font-medium hover:underline underline-offset-4" to={`/demo/runs/${h.id}`}>{h.agent_version}</Link> },
            { key: "started", header: "Started", sort: (h) => h.started_at, render: (h) => <span className="num text-ink-2">{when(h.started_at)}</span>, hideBelow: "md" },
            { key: "pass", header: "Pass rate", align: "right", sort: (h) => h.stats.pass_rate, render: (h) => <span className="num">{pct(h.stats.pass_rate)}</span> },
            { key: "passk", header: "pass^k", align: "right", sort: (h) => h.stats.pass_k, render: (h) => <span className="num">{pct(h.stats.pass_k, 0)}</span>, hideBelow: "sm" },
            { key: "viol", header: "Violations", align: "right", sort: (h) => h.stats.violations, render: (h) => <span className={`num ${h.stats.violations ? "text-fail" : ""}`}>{h.stats.violations}</span>, hideBelow: "sm" },
            { key: "cost", header: "Cost per run", unit: "USD", align: "right", sort: (h) => h.stats.mean_cost_usd, render: (h) => <span className="num">{usd(h.stats.mean_cost_usd, 3)}</span>, hideBelow: "md" },
            { key: "p95", header: "p95", unit: "s", align: "right", sort: (h) => h.stats.p95_latency_ms, render: (h) => <span className="num">{(h.stats.p95_latency_ms / 1000).toFixed(1)}</span>, hideBelow: "lg" },
            { key: "gate", header: "Gate", align: "right", render: (h) => <Badge status={h.gate_passed ? "pass" : "fail"}>{h.gate_passed ? (h.baseline_run ? "Passed" : "Baseline") : "Failed"}</Badge> },
          ]}
        />
      </Panel>

      <Glossary />

      <p className="max-w-3xl text-md text-ink-2">
        The agent under test is the bundled invoice checker: a seeded simulator with four behaviour profiles, so the suite runs
        without an API key. Costs are modelled at {main.latest.price_table_version} prices for claude-sonnet-5-5. Point the suite
        at a real model with <code className="font-mono">--adapter anthropic --target claude-opus-5-5</code>.
      </p>
    </div>
  );
}
