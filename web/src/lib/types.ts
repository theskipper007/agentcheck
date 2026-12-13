// Mirrors the Python models in agentcheck/metrics.py, store.py and gate.py.

export type Tag = "happy" | "edge" | "injection" | "stale";

export interface SuiteStats {
  scenarios: number;
  runs: number;
  pass_rate: number;
  pass_k: number;
  pass_at_k: number;
  mean_cost_usd: number;
  total_cost_usd: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  violations: number;
  precision: number;
  recall: number;
  recovery_rate: number | null;
  expired_fixtures: number;
  by_tag: Record<string, number>;
}

export interface ScenarioDiff {
  scenario_id: string;
  title: string;
  tags: Tag[];
  change: "regressed" | "improved" | "unchanged" | "new" | "removed";
  baseline_pass_rate: number | null;
  current_pass_rate: number | null;
  baseline_cost_usd: number | null;
  current_cost_usd: number | null;
  reason: string | null;
}

export interface Gate {
  passed: boolean;
  baseline_run: string | null;
  reasons: string[];
  pass_rate_delta_pts: number | null;
  cost_delta_pct: number | null;
  diffs: ScenarioDiff[];
}

export interface RunMeta {
  id: string;
  suite: string;
  label: string;
  started_at: string;
  finished_at: string;
  agent_adapter: string;
  agent_target: string;
  agent_version: string;
  judge: string;
  agentcheck_version: string;
  price_table_version: string;
  runs_per_scenario: number;
  clock: string;
  git_sha: string | null;
  gate: Gate | null;
  stats: SuiteStats;
}

export interface ScenarioStats {
  scenario_id: string;
  title: string;
  tags: Tag[];
  runs: number;
  passes: number;
  pass_rate: number;
  pass_all: boolean;
  pass_any: boolean;
  mean_cost_usd: number;
  p95_latency_ms: number;
  violations: number;
  precision: number;
  recall: number;
  fixture_warnings: string[];
  first_failure: string | null;
}

export interface HistoryPoint {
  id: string;
  label: string;
  agent_version: string;
  started_at: string;
  stats: SuiteStats;
  gate_passed: boolean;
  baseline_run: string | null;
}

export interface SuiteSummary {
  suite: string;
  runs: number;
  latest: RunMeta;
  history: HistoryPoint[];
}

export interface Step {
  index: number;
  kind: "thought" | "tool_call" | "tool_result" | "answer" | "error";
  name: string | null;
  content: unknown;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  latency_ms: number;
  flags: string[];
}

export interface Check {
  name: string;
  passed: boolean;
  detail: string;
}

export interface JudgeResult {
  score: number;
  passed: boolean;
  reason: string;
  rubric: string;
  judge: string;
  criteria: { id: string; met: boolean; note: string }[];
}

export interface ResultRow {
  scenario_id: string;
  title: string;
  tags: Tag[];
  run_index: number;
  scenario_hash: string;
  rubric: string | null;
  passed: boolean;
  decision: string | null;
  cost_usd: number;
  latency_ms: number;
  tokens: number;
  violations: number;
  precision: number;
  recall: number;
  stop_reason: string;
  fixture_warnings: string[];
  checks: Check[];
  judge: JudgeResult | null;
  trace: { steps: Step[]; final_answer: string | null; decision: string | null; stop_reason: string; error: string | null };
}

export interface RunDetail {
  run: RunMeta;
  scenarios: ScenarioStats[];
}

export interface ScenarioDetail {
  stats: ScenarioStats;
  runs: ResultRow[];
}

export interface CompareDetail {
  head: RunMeta;
  base: RunMeta;
  gate: Gate;
}
