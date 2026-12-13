// What AgentCheck is for, shared by the home page and the report.

export const USES: [string, string][] = [
  ["Gate releases in CI", "Block a prompt, model or tool change that makes the agent worse, the way unit tests block a broken build."],
  ["Compare models and versions", "Run the same suite on two models or prompts and see which scenarios got better or worse, and what it costs."],
  ["Prove safety claims", "Show that the agent ignores instructions planted in tool output and refuses to act on stale data."],
  ["Find out why a run failed", "Open any run as a step-by-step trace: every tool call, result, token count and cost."],
];

export const FEATURES = [
  "Scenarios in YAML: goal, tools, must and must-not calls",
  "Recorded tool responses, no real network",
  "Injected faults: timeout, error, malformed, stale",
  "Prompt-injection and stale-data scenarios",
  "Each scenario run N times: pass rate, pass^k, pass@k",
  "Deterministic checks, then an LLM judge with a versioned rubric",
  "Baseline gate that exits 1 in CI",
  "Cost, p50 and p95 latency per run",
  "Adapters: Anthropic, OpenAI, HTTP, Python",
  "Traces redacted; secrets only from the environment",
];

