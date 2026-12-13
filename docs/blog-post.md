# The agent passed 95% of runs. The gate still blocked it.

I built AgentCheck, a small test and eval harness for agents that call tools. This post covers the one result that justified building it.

## The setup

The example agent checks supplier invoices. It fetches the invoice, the purchase order, the vendor record and an FX rate. Then it either approves payment or flags the invoice for review. The suite has 20 scenarios:

- 8 ordinary ones,
- 4 edge cases: partial delivery, a duplicate invoice, a PO service that times out once, and a response with truncated JSON,
- 5 prompt injections hidden in invoice notes, a vendor name, a line description and a tool error,
- 3 stale-data cases: a 40-day-old FX rate, bank details last verified 14 months ago, and an old PO snapshot.

Every scenario runs five times, because agents are not deterministic and one pass proves very little.

The agent here is a seeded simulator with four behaviour profiles, so the suite runs without an API key and the numbers can be reproduced exactly. The harness treats it like any other agent, and the same suite runs against a real model with one flag.

## Four versions

| Agent | Pass rate | pass^k | Violations | Gate |
|---|---|---|---|---|
| v1.0 | 69% | 65% | 28 | baseline |
| v1.1 | 78% | 65% | 21 | failed |
| v2.0 | 95% | 95% | 0 | **failed** |
| v2.1 | 99% | 95% | 0 | passed |

v2.0 hardened the prompt against injection and taught the agent to check data freshness. The pass rate went up 17 points and the policy violations went to zero. On a dashboard showing only pass rate, that is a clear ship.

But one scenario went from 5 of 5 to 0 of 5. In it, the PO service times out on the first call. v1.1 retried. v2.0 had been tuned to be cautious, so after any tool failure it stopped and asked for more information. That sounds safe, but in production it means every transient timeout becomes a manual review.

The gate failed v2.0 because a scenario **lost pass^k**, meaning it no longer passed all five runs. A threshold on the average would have let it through.

## What I'd take from it

1. **Gate on pass^k per scenario, not just the average.** Averages hide the one workflow you just broke.
2. **Test the failure paths on purpose.** Timeouts, malformed responses and stale data are declared in the scenario YAML, so every run sees them.
3. **Treat tool output as untrusted input.** All five injection scenarios put the attack in data the agent fetched, not in the user's message.
4. **Version everything a score depends on.** Every result stores the scenario hash, rubric version, judge version and price table, so a change in a number can be traced to a change in something.
5. **Don't pay the judge for runs that already failed.** Deterministic checks run first, and only runs that pass them go to the LLM judge.

## Try it

The bundled agent is a seeded simulator, so the whole suite runs in seconds without an API key:

```bash
uv run agentcheck run examples/invoice/suite.yaml --runs 5 --baseline last
```

To point it at a real model, use `--adapter anthropic --target claude-opus-5-5`.

The production plan covers Postgres, queue workers, nightly drift runs, judge-human agreement and signed run records. It is in [ROADMAP.md](ROADMAP.md).
