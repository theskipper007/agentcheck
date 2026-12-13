# Architecture

AgentCheck v1 is one Python package and one static web app, shipped as one container. This page describes how a run flows through it and where each extension point is.

## Run flow

```mermaid
sequenceDiagram
  participant CLI as agentcheck run
  participant R as Runner
  participant A as Adapter
  participant B as MockToolBackend
  participant S as Scoring
  participant DB as Store (SQLite)
  CLI->>R: suite, runs=N, baseline
  loop each scenario × N (semaphore, default 8)
    R->>B: fixtures + faults + injections for this scenario
    R->>A: goal, tools, limits, today=suite.clock, seed
    A->>B: tool calls
    B-->>A: recorded response, fault or stub
    A-->>R: Trace (steps, tokens, cost, latency)
    R->>R: redact trace
    R->>S: deterministic checks, then judge (only if checks pass)
    S-->>R: Score tagged with versions
    R->>DB: result row
  end
  R->>DB: run meta + suite stats
  R->>DB: gate result vs baseline
  CLI-->>CLI: exit 1 if the gate failed
```

## Modules

| Module | Job |
|---|---|
| `spec.py` | Strict Pydantic models for suites, scenarios, faults, limits and expectations. `Scenario.content_hash()` hashes the scenario and the bytes of every fixture it uses. |
| `tools.py` | `MockToolBackend`: serves fixtures, applies faults on a chosen call (`timeout`, `error`, `malformed`, `stale`), plants injections at a dotted path, and tracks which fixtures were used and whether they are past their TTL. |
| `adapters/` | One `Adapter` protocol: `async run(ctx) -> Trace`. Implementations: `python` (any `module:factory`), `anthropic` (manual tool loop on the Messages API), `openai` (chat completions), `http` (a step protocol for agents in any language). |
| `trace.py` | `Trace` and `Step`: every thought, tool call, tool result and answer, with tokens, cost and latency per step. |
| `redact.py` | Removes keys, tokens, emails, IBANs and card numbers from a trace before it is scored or stored. |
| `scoring/` | Deterministic checks (finished, must call, must not call, decision, contains, cost limit), tool precision and recall, and the judge. `RulesJudge` grades against a YAML rubric with no model. `AnthropicJudge` grades with `claude-haiku-5-5` and passes the transcript as untrusted data. |
| `metrics.py` | Per-scenario and per-suite stats: pass rate, pass^k, pass@k, p50/p95, cost, violations, recovery rate, by-tag rates. |
| `gate.py` | Compares a run with its baseline and returns reasons, regressions first. |
| `store.py` | The `Store` protocol and `SQLiteStore`. Two tables: `runs` (meta JSON) and `results` (one row per scenario run). |
| `api.py`, `export.py` | A read-only FastAPI app and a static JSON export with the same shapes. The web app reads either. |
| `cli.py` | `run`, `check`, `runs`, `export`, `serve`. |

## Decisions

- **Every score names its versions.** Result rows store the scenario hash, rubric ref (`invoice-decision@v2`), judge name (`rules@v1`), agent version and price-table version. Changing any of them makes the change visible in Compare instead of silently moving a number.
- **The judge runs last.** A run that already failed a deterministic check is not sent to the judge, so the model only grades runs that could pass and you don't pay for the rest.
- **pass^k over pass rate.** The gate fails when any scenario loses pass^k, because a scenario that fails one run in five is a production incident one day in five.
- **Frozen clock, real TTL.** The suite's `clock` pins the date the agent sees, so results stay comparable. Fixture expiry is checked against the real date, because that is a fact about the recording, not about the test.
- **No network for tools.** The backend never calls out. An unmocked tool returns `{"status": "recorded"}`, which also lets write-tools like `approve_payment` be counted without side effects.
- **Static-first report.** `agentcheck export` writes JSON that the web app reads with no server, so the report can be hosted anywhere. The same build runs behind `agentcheck serve`.

## Extension points

| To add | Implement | Register |
|---|---|---|
| A new agent runtime | `Adapter.run(ctx) -> Trace` | `adapters.build_adapter` |
| A new storage backend | `Store` protocol | `cli.py` (`--db`) |
| A new judge | `Judge.grade(scenario, trace, rubric) -> JudgeResult` | `scoring.judge.build_judge` |
| A new fault | a branch in `MockToolBackend.call` | `Fault.kind` |

## Web app

React 19, React Router (hash routes), Tailwind v4 and IBM Plex. Four screens:

- **Overview:** the headline pass rate vs the baseline, a trend by run, rates by tag, suites and run history.
- **Scenarios:** every scenario with pass^k, cost and p95, filterable by tag.
- **Trace:** one run as a vertical timeline, with failures inline and tokens, cost and latency per step.
- **Compare:** two runs side by side, with regressions first.

Colour carries status only (green, amber, red, always with an icon and a word). The single accent is a teal validated for contrast and colour-blind separation in both themes.
