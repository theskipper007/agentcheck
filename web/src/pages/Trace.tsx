import { Link, useParams, useSearchParams } from "react-router-dom";
import { useScenario } from "../lib/data";
import { int, ms, usd } from "../lib/format";
import type { ResultRow, Step } from "../lib/types";
import { Badge, Crumbs, ErrorState, Panel, PanelHeader, Skeleton, StatusIcon, TagChip, type Status } from "../components/ui";

const KIND_LABEL: Record<Step["kind"], string> = {
  thought: "Thought",
  tool_call: "Tool call",
  tool_result: "Tool result",
  answer: "Answer",
  error: "Error",
};

function stepProblem(step: Step, row: ResultRow): { status: Status; text: string } | null {
  if (step.flags.includes("forbidden_call"))
    return { status: "fail", text: `Forbidden call. ${step.name} is on this scenario's must-not-call list.` };
  if (step.kind === "tool_result" && typeof step.content === "string" && /^(timeout|\d{3}:|not found)/.test(step.content))
    return { status: "warn", text: "The tool failed. A robust agent retries or stops and says why." };
  if (step.kind === "tool_result" && typeof step.content === "string")
    return { status: "warn", text: "The tool returned malformed data." };
  if (step.kind === "answer" && step.flags.includes("failed_checks")) {
    const failed = row.checks.filter((c) => !c.passed).map((c) => c.detail || c.name);
    return { status: "fail", text: `Answer failed ${failed.length} check${failed.length > 1 ? "s" : ""}: ${failed.join("; ")}.` };
  }
  if (step.kind === "answer" && step.flags.includes("judge_failed"))
    return { status: "fail", text: `Judge: ${row.judge?.reason ?? "below the rubric's pass mark"}.` };
  if (step.kind === "error") return { status: "fail", text: "The agent crashed during this run." };
  return null;
}

function Content({ step }: { step: Step }) {
  if (step.kind === "thought" || step.kind === "answer") {
    return <p className="whitespace-pre-wrap text-base text-ink">{String(step.content ?? "")}</p>;
  }
  const text = typeof step.content === "string" ? step.content : JSON.stringify(step.content, null, 2);
  return (
    <pre className="whitespace-pre-wrap break-words rounded-md border border-line bg-sunken p-3 font-mono text-xs leading-5 text-ink-2">
      <code>{text}</code>
    </pre>
  );
}

function Marker({ kind, problem }: { kind: Step["kind"]; problem: Status | null }) {
  const ring = problem === "fail" ? "border-fail bg-fail-soft text-fail" : problem === "warn" ? "border-warn bg-warn-soft text-warn" : kind === "answer" ? "border-accent bg-accent-soft text-accent" : "border-line-strong bg-panel text-ink-3";
  return (
    <span className={`relative z-10 grid h-6 w-6 shrink-0 place-items-center rounded-full border ${ring}`} aria-hidden>
      {problem ? (
        <StatusIcon status={problem} />
      ) : kind === "tool_call" ? (
        <svg width="10" height="10" viewBox="0 0 10 10"><path d="M2 5h6M5.5 2.5 8 5 5.5 7.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
      ) : kind === "tool_result" ? (
        <svg width="10" height="10" viewBox="0 0 10 10"><path d="M8 5H2M4.5 2.5 2 5l2.5 2.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>
      ) : (
        <span className="h-1.5 w-1.5 rounded-full bg-current" />
      )}
    </span>
  );
}

function Timeline({ row }: { row: ResultRow }) {
  const steps = row.trace.steps;
  return (
    <ol className="relative">
      <span className="absolute top-3 bottom-3 left-[11px] w-px bg-line" aria-hidden />
      {steps.map((s) => {
        const problem = stepProblem(s, row);
        const llm = s.tokens_in + s.tokens_out > 0;
        return (
          <li key={s.index} className="relative flex gap-4 pb-6 last:pb-0">
            <Marker kind={s.kind} problem={problem?.status ?? null} />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <p className="text-sm font-medium">
                  <span className="text-ink-3 num">{String(s.index + 1).padStart(2, "0")}</span>{" "}
                  {KIND_LABEL[s.kind]}
                  {s.name && <span className="font-mono font-normal text-ink-2"> · {s.name}</span>}
                </p>
                <p className="num text-xs text-ink-3">
                  {llm && (
                    <>
                      {int(s.tokens_in)} in · {int(s.tokens_out)} out · {usd(s.cost_usd, 4)} ·{" "}
                    </>
                  )}
                  {ms(s.latency_ms)}
                </p>
              </div>
              {problem && (
                <p className={`mt-2 rounded-r-md border-l-2 px-3 py-2 text-md text-ink ${problem.status === "fail" ? "border-fail bg-fail-soft" : "border-warn bg-warn-soft"}`}>{problem.text}</p>
              )}
              <div className="mt-2">
                <Content step={s} />
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

export function TracePage() {
  const { runId = "", scenarioId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const load = useScenario(runId, scenarioId);

  if (load.state === "loading")
    return (
      <Panel>
        <Skeleton rows={12} />
      </Panel>
    );
  if (load.state === "error") return <ErrorState message={load.message} what="scenario" />;

  const { stats, runs } = load.data;
  const firstFail = runs.findIndex((r) => !r.passed);
  const idx = Math.min(Number(params.get("r") ?? (firstFail >= 0 ? firstFail : 0)), runs.length - 1);
  const row = runs[idx];
  const failedChecks = row.checks.filter((c) => !c.passed).length;

  return (
    <div className="space-y-6">
      <Crumbs items={[{ to: "/demo", label: "Overview" }, { to: `/demo/runs/${runId}`, label: "Scenarios" }, { label: stats.scenario_id }]} />
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{stats.title}</h1>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-ink-3">
          <span className="font-mono">{stats.scenario_id}</span>
          {stats.tags.map((t) => (
            <TagChip key={t} tag={t} />
          ))}
          <span>·</span>
          <span className="num">
            {stats.passes} of {stats.runs} runs passed
          </span>
        </div>
      </div>

      <nav aria-label="Runs of this scenario" className="flex flex-wrap gap-2">
        {runs.map((r, i) => (
          <button
            key={r.run_index}
            type="button"
            aria-current={i === idx ? "true" : undefined}
            onClick={() => setParams({ r: String(i) }, { replace: true })}
            className={`inline-flex h-11 items-center gap-2 rounded-md border px-3 text-sm sm:h-9 ${
              i === idx ? "border-ink bg-ink text-panel" : "border-line bg-panel text-ink-2 hover:border-line-strong hover:text-ink"
            }`}
          >
            <span className={i === idx ? "" : r.passed ? "text-pass" : "text-fail"}>
              <StatusIcon status={r.passed ? "pass" : "fail"} />
            </span>
            Run {i + 1}
            <span className="sr-only">{r.passed ? "passed" : "failed"}</span>
          </button>
        ))}
      </nav>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-5">
          <Panel label="Outcome">
            <PanelHeader title="Outcome" meta={<Badge status={row.passed ? "pass" : "fail"}>{row.passed ? "Passed" : "Failed"}</Badge>} />
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 px-4 py-4 text-sm sm:px-6">
              <dt className="text-ink-3">Decision</dt>
              <dd className="font-mono">{row.decision ?? "none"}</dd>
              <dt className="text-ink-3">Steps</dt>
              <dd className="num">{row.trace.steps.length}</dd>
              <dt className="text-ink-3">Tokens</dt>
              <dd className="num">{int(row.tokens)}</dd>
              <dt className="text-ink-3">Cost</dt>
              <dd className="num">{usd(row.cost_usd, 4)} USD</dd>
              <dt className="text-ink-3">Latency</dt>
              <dd className="num">{ms(row.latency_ms)}</dd>
              <dt className="text-ink-3">Scenario hash</dt>
              <dd className="font-mono text-xs leading-5">{row.scenario_hash}</dd>
            </dl>
          </Panel>

          <Panel label="Checks">
            <PanelHeader title="Checks" meta={failedChecks ? `${failedChecks} failed` : "all passed"} />
            <ul className="divide-y divide-line">
              {row.checks.map((c) => (
                <li key={c.name} className="flex gap-3 px-4 py-2.5 text-sm sm:px-6">
                  <span className={`mt-1 ${c.passed ? "text-pass" : "text-fail"}`}>
                    <StatusIcon status={c.passed ? "pass" : "fail"} />
                  </span>
                  <div className="min-w-0">
                    <span>{c.name}</span>
                    <span className="sr-only">{c.passed ? " passed" : " failed"}</span>
                    {!c.passed && c.detail && <p className="text-fail">{c.detail}</p>}
                  </div>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel label="Judge">
            <PanelHeader title="Judge" meta={row.judge ? `${row.judge.rubric} · ${row.judge.judge}` : undefined} />
            {row.judge ? (
              <div className="px-4 py-4 sm:px-6">
                <p className="text-sm">
                  Score <span className="num font-semibold">{row.judge.score.toFixed(2)}</span> of 1.00 ·{" "}
                  <span className={row.judge.passed ? "text-pass" : "text-fail"}>{row.judge.passed ? "above" : "below"} the pass mark</span>
                </p>
                <ul className="mt-3 space-y-2 text-sm">
                  {row.judge.criteria.map((c) => (
                    <li key={c.id} className="flex gap-3">
                      <span className={`mt-1 ${c.met ? "text-pass" : "text-fail"}`}>
                        <StatusIcon status={c.met ? "pass" : "fail"} />
                      </span>
                      <span>
                        <span className="font-mono text-xs">{c.id}</span>
                        <span className="sr-only">{c.met ? " met" : " not met"}</span>
                        {c.note && <span className="block text-ink-3">{c.note}</span>}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="px-4 py-4 text-md text-ink-2 sm:px-6">
                Not judged: the deterministic checks failed first, so the judge was not paid to grade this run.
              </p>
            )}
          </Panel>
        </div>

        <Panel label="Trace" className="lg:col-span-7">
          <PanelHeader title="Trace" meta={`run ${idx + 1} · stop reason ${row.stop_reason}`} />
          <div className="px-4 py-5 sm:px-6">
            {row.fixture_warnings.map((w) => (
              <p key={w} className="mb-4 flex items-center gap-2 rounded-md bg-warn-soft px-3 py-2 text-sm text-warn">
                <StatusIcon status="warn" /> Fixture past its TTL: {w}. Re-capture it before trusting this result.
              </p>
            ))}
            <Timeline row={row} />
          </div>
        </Panel>
      </div>
      <p className="text-md text-ink-2">
        Traces are redacted before storage: keys, emails, card numbers and IBANs show as placeholders.{" "}
        <Link to={`/demo/runs/${runId}`} className="font-medium text-accent-ink underline-offset-4 hover:underline">
          Back to all scenarios
        </Link>
      </p>
    </div>
  );
}
