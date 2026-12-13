# Path to production

AgentCheck v1 is built so each production concern is an interface swap, not a rewrite. This page lists what changes for a team that runs thousands of scenario runs a day across many agents.

## 1. Platform

| v1 | Production |
|---|---|
| SQLite file | **Postgres** for runs, results and scores; **object storage** (S3 or GCS) for full traces, keyed by run and scenario |
| In-process `asyncio` with a semaphore | **Queue workers** (SQS or Redis streams): the CLI submits a run, workers pull scenario-runs, results stream back |
| One container | **Helm chart on Kubernetes**: API, workers and the web app as separate deployments; workers scale on queue depth |
| Logs | **OpenTelemetry** traces and metrics: one span per scenario-run and per tool call, so a slow run can be followed into the agent's own telemetry |

The `Store` protocol and the `Adapter` protocol are the seams. A `PostgresStore` and a queue-backed runner replace their v1 counterparts without touching scoring or the gate.

## 2. Stale data and drift

- **Frozen and live suites.** The frozen suite (pinned clock, recorded fixtures) gates every pull request. A **live suite** runs against real read-only tool endpoints on a schedule, so drift in the world shows up before it shows up in production.
- **Nightly drift job.** Re-runs the frozen suite on the deployed agent every night. A drop with no code change means the model or a dependency moved.
- **Fixture refresh.** A `record` mode captures new fixtures from the live tools, diffs them against the old ones and opens a PR. Expired fixtures block the gate instead of only warning.

## 3. Measurement

v1 has pass rate, pass^k, pass@k, violations, recovery, cost and latency. Production adds:

- **Tool-call precision and recall** per tool, on the dashboard, not just in the result row.
- **Recovery rate** split by fault type (timeout, error, malformed, stale).
- **Policy-violation rate** by policy, with the trace that broke it.
- **Judge-human agreement.** A sample of judged runs goes to reviewers each week, and Cohen's kappa between judge and humans is tracked per rubric version. A rubric version isn't promoted below an agreed kappa.
- **Trends** for every metric across agent versions, with confidence intervals from the N runs.

## 4. Security

- **STRIDE threat model** for the harness itself: a malicious scenario, a malicious fixture, a compromised agent, and a leaked trace.
- **Allow-listed tool proxy** for live suites. Agents reach real tools only through a proxy that allows read-only methods and records every call.
- **Signed run records.** Each run's meta and results are hashed and signed, so a gate result in CI can be verified later.
- **RBAC** on the API: who can start runs, who can change baselines, and who can read raw traces.
- **Supply chain:** an SBOM for the image, SAST and dependency audit on every PR (v1 already runs bandit, pip-audit and npm audit), and pinned base-image digests.

## 5. Cost

- **Judge caching.** Key the judge result on the trace hash, rubric version and judge version, and skip regrading identical traces.
- **Cheap model first.** Grade with `claude-haiku-5-5`, and escalate to a larger model only when the grade is near the pass threshold or the judges disagree.
- **Budgets.** A cost ceiling per run and per suite, enforced by the runner, with the remaining budget shown in the report.
- **Prompt caching** for the system prompt and tool definitions in the Anthropic adapter.

## Order

1. Postgres store, object storage for traces, OTel.
2. Queue workers and the Helm chart.
3. Live suite and nightly drift job, fixture `record` mode.
4. Judge-human agreement and per-policy metrics.
5. Signed records, RBAC, tool proxy.
